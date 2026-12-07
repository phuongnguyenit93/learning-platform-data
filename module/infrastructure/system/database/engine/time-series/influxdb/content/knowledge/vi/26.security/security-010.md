# Truy vấn có tham số, danh sách tài nguyên cho phép và giới hạn đầu vào

> **Chương:** Bảo mật. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học trình bày cách xây dựng truy vấn an toàn khi ứng dụng nhận bộ lọc từ người dùng hoặc thiết bị: giữ cấu trúc query cố định, bind giá trị khi API hỗ trợ, dùng allowlist cho identifier và lựa chọn cấu trúc, kiểm tra giới hạn đầu vào, đồng thời giới hạn quyền truy cập ở database/bucket. Hành vi parameterization khác nhau rõ rệt giữa InfluxDB 1.x, 2.x và 3.x.

## 1. Mục tiêu và phạm vi

Một dashboard có thể cho phép người vận hành chọn host, measurement, field, khoảng thời gian, cách nhóm và thứ tự hiển thị. Nếu backend ghép trực tiếp các chuỗi này vào InfluxQL, Flux hoặc SQL, dữ liệu đầu vào có thể làm thay đổi cấu trúc truy vấn. Hậu quả không chỉ là lỗi cú pháp: query có thể đọc ngoài phạm vi dự kiến, tiêu thụ tài nguyên quá mức hoặc thực thi statement ngoài ý định nếu endpoint và tài khoản cho phép.

Sau bài này, người học có thể:

1. Phân biệt query parameter với query value và identifier.
2. Chọn đúng cơ chế parameterization cho InfluxDB 1.x InfluxQL, InfluxDB 2.x Flux và InfluxDB 3 SQL/InfluxQL.
3. Dùng allowlist cho database, bucket, measurement, field, tag key, hàm tổng hợp và sort direction.
4. Kiểm tra kiểu, độ dài, khoảng thời gian, số lượng bộ lọc và giới hạn kết quả.
5. Thiết kế API ứng dụng nhận bộ lọc có cấu trúc thay vì nhận raw query.
6. Kết hợp parameterization với authorization, tenant isolation và least privilege.
7. Nhận diện regex filter, wildcard, truy vấn không giới hạn và multi-statement như các bề mặt cần kiểm soát.
8. Kiểm thử query builder trước payload độc hại và dữ liệu biên.

**Phạm vi phiên bản:** ví dụ InfluxQL 1.x dùng HTTP /query; Flux 2.x dùng /api/v2/query; SQL/InfluxQL 3.x dùng /api/v3/query_sql hoặc /api/v3/query_influxql và Java client influxdb3-java. Không dùng JDBC PreparedStatement của cơ sở dữ liệu quan hệ như thể nó tự động áp dụng cho mọi InfluxDB API.

## 2. Vì sao ghép chuỗi query nguy hiểm?

Giả sử ứng dụng có query cố định:

~~~sql
SELECT mean("usage_idle")
FROM "cpu"
WHERE "host" = 'api-01'
  AND time >= now() - 1h
~~~

Nếu backend nối trực tiếp giá trị host:

~~~java
String query =
    "SELECT mean(\"usage_idle\") FROM \"cpu\" " +
    "WHERE \"host\" = '" + request.getHost() + "' " +
    "AND time >= now() - 1h";
~~~

Ứng dụng đã để dữ liệu người dùng trở thành một phần cú pháp query. Một giá trị chứa dấu nháy, toán tử, comment hoặc dấu phân cách statement có thể thay đổi điều kiện hoặc chèn thêm cú pháp. Vấn đề không được giải quyết chỉ bằng cách đổi GET thành POST hoặc URL-encode chuỗi.

Ví dụ payload có ý đồ phá vỡ literal:

~~~text
api-01' OR '1'='1
~~~

Hoặc thử chèn statement:

~~~text
api-01'; DROP DATABASE metrics; --
~~~

Khả năng thực thi cụ thể phụ thuộc query language, endpoint, quyền user và parser. Tuy nhiên, nguyên tắc thiết kế không đổi: client chỉ gửi giá trị lọc; backend giữ quyền quyết định cấu trúc truy vấn.

### 2.1. Tách ba lớp

| Lớp | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Cấu trúc query | SELECT, FROM, WHERE, GROUP BY | Template do ứng dụng sở hữu |
| Giá trị dữ liệu | host, room, ngưỡng nhiệt độ, timestamp | Bind parameter khi hỗ trợ; nếu không, kiểm tra theo quy tắc dialect và allowlist |
| Identifier/cấu trúc động | database, bucket, measurement, field, tag key, sort direction | Map lựa chọn công khai sang hằng số/allowlist của ứng dụng |

Parameter binding bảo vệ giá trị dữ liệu khỏi trở thành cú pháp. Nó không tự cấp quyền truy cập và thường không thể thay thế tên bảng, tên cột hoặc từ khóa query.

## 3. Chọn cơ chế theo thế hệ InfluxDB

| Phiên bản | Query language thường gặp | Parameterization | Quy tắc an toàn chính |
| --- | --- | --- | --- |
| InfluxDB 1.x | InfluxQL qua /query | HTTP API chuẩn nhận chuỗi q; không có params binding tương đương trong API v1 | Giữ template cố định; allowlist identifier và giá trị lọc có miền xác định; không nhận raw InfluxQL |
| InfluxDB 2.x | Flux qua /api/v2/query; InfluxQL qua compatibility /query | Flux API hỗ trợ object params trong request body; InfluxQL compatibility không có cơ chế Flux params | Dùng Flux params record cho giá trị; allowlist bucket/measurement/field và lựa chọn cấu trúc |
| InfluxDB 3.x | SQL hoặc InfluxQL qua /api/v3/query_sql, /api/v3/query_influxql | Named parameter $name, nhưng chỉ hỗ trợ trong predicate của WHERE | Bind giá trị trong WHERE; allowlist identifier, SELECT, GROUP BY, hàm và duration |

Không được suy luận rằng một client hỗ trợ query parameter ở phiên bản này thì cùng cú pháp sẽ hoạt động ở phiên bản khác. Kiểm tra đúng server version, endpoint và client version trong dự án.

## 4. InfluxDB 1.x: InfluxQL và HTTP /query

### 4.1. API nhận chuỗi InfluxQL

InfluxDB 1.x thực thi InfluxQL qua HTTP endpoint /query. Request có db và q; q là query text. API v1 không định nghĩa một object params riêng để bind giá trị như Flux v2 hoặc SQL/InfluxQL v3.

Ví dụ request đọc:

~~~bash
curl --get "http://influxdb:8086/query" \
  --data-urlencode "db=metrics" \
  --data-urlencode "q=SELECT mean(\"usage_idle\") FROM \"cpu\" WHERE time > now() - 1h"
~~~

--data-urlencode bảo vệ cách truyền chuỗi qua URL. Nó không tách query syntax khỏi dữ liệu đầu vào. Nếu q đã được ghép từ dữ liệu không tin cậy, URL encoding không ngăn injection.

### 4.2. GET và POST không thay thế parameterization

Với InfluxDB 1.x:

- GET dành cho query đọc như SELECT và SHOW, ngoại trừ SELECT INTO.
- POST được dùng cho thao tác ghi hoặc statement quản trị như CREATE, DROP, ALTER.
- API nhận q là query string; POST form body chỉ thay đổi vị trí truyền chuỗi.

Vì vậy, endpoint ứng dụng cho dashboard nên tự xây dựng các câu SELECT được phép. Không nhận nguyên văn q từ browser rồi gửi tiếp tới /query.

### 4.3. Allowlist cho identifier

InfluxQL phân biệt identifier và string literal:

- Identifier như database, retention policy, measurement, tag key và field key được đặt trong dấu nháy kép khi cần.
- Giá trị chuỗi như tag value được đặt trong dấu nháy đơn.
- Regex có thể xuất hiện ở measurement, field/tag key và string value trong một số vị trí.

Không thể dùng một giá trị bind như một tên measurement hoặc field. Hãy ánh xạ lựa chọn công khai sang identifier cố định:

~~~java
enum MetricView {
    CPU("cpu", "usage_idle"),
    MEMORY("mem", "used_percent");

    private final String measurement;
    private final String field;

    MetricView(String measurement, String field) {
        this.measurement = measurement;
        this.field = field;
    }

    String measurement() { return measurement; }
    String field() { return field; }
}
~~~

Client chỉ gửi mã như CPU hoặc MEMORY. Backend chuyển mã đó thành MetricView; không chấp nhận tên measurement hoặc field tùy ý.

### 4.4. Allowlist giá trị tag trong InfluxDB 1.x

Vì API v1 không có bind parameters, một ứng dụng dashboard nên chọn giá trị tag từ tập giá trị đã biết hoặc danh sách lấy từ catalog được ứng dụng kiểm soát. Ví dụ chỉ cho phép một số host:

~~~java
static String resolveHost(String requestedHost) {
    switch (requestedHost) {
        case "api-01":
            return "api-01";
        case "api-02":
            return "api-02";
        case "worker-01":
            return "worker-01";
        default:
            throw new IllegalArgumentException("Unsupported host");
    }
}
~~~

Sau khi resolve, query builder chỉ nhận giá trị canonical do ứng dụng trả về:

~~~java
MetricView metric = MetricView.CPU;
String host = resolveHost(request.getHost());

String query =
    "SELECT mean(\"" + metric.field() + "\") " +
    "FROM \"" + metric.measurement() + "\" " +
    "WHERE \"host\" = '" + host + "' " +
    "AND time > now() - 1h";
~~~

Đoạn ghép chuỗi trên chỉ an toàn trong giả định measurement/field đến từ enum trong code và host đã được resolve thành một giá trị allowlist có dạng ký tự cố định. Không thay resolveHost() bằng một hàm trả nguyên văn request.

Nếu nghiệp vụ bắt buộc truy vấn các string tag tự do, không có allowlist hữu hạn, InfluxDB 1.x buộc ứng dụng phải xử lý literal theo đúng quy tắc escaping của InfluxQL và kiểm thử theo parser/server version. Cách đó dễ sai hơn parameter binding; nên cân nhắc chuyển endpoint đọc sang Flux v2 hoặc query API v3 có parameter support.

## 5. InfluxDB 2.x: Flux params qua /api/v2/query

### 5.1. params là Flux record

InfluxDB 2.x /api/v2/query nhận JSON body có:

- query: chương trình Flux do ứng dụng sở hữu.
- type: flux.
- params: object các cặp tên/giá trị.

Server đưa object params vào Flux như một record tên params. Query tham chiếu bằng params.bucket, params.host hoặc bracket notation. Đây là cơ chế truyền biến có kiểu vào Flux, không phải nối chuỗi query ở client.

### 5.2. Ví dụ Flux có tham số

Query template:

~~~flux
from(bucket: params.bucket)
    |> range(start: duration(v: params.range))
    |> filter(fn: (r) => r._measurement == params.measurement)
    |> filter(fn: (r) => r.host == params.host)
    |> filter(fn: (r) => r._field == "usage_idle")
~~~

Request body:

~~~json
{
  "type": "flux",
  "query": "from(bucket: params.bucket) |> range(start: duration(v: params.range)) |> filter(fn: (r) => r._measurement == params.measurement) |> filter(fn: (r) => r.host == params.host) |> filter(fn: (r) => r._field == \"usage_idle\")",
  "params": {
    "bucket": "metrics-prod",
    "range": "-1h",
    "measurement": "cpu",
    "host": "api-01"
  }
}
~~~

HTTP:

~~~bash
curl --request POST "http://influxdb:8086/api/v2/query?org=platform" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/csv" \
  --data-binary @query.json
~~~

Trong ví dụ này, bucket, measurement và host là dữ liệu được truyền qua params. Tuy nhiên, ứng dụng vẫn phải allowlist bucket/measurement và kiểm tra host theo user/tenant được phép. Parameterization ngăn giá trị biến thành cú pháp Flux; nó không quyết định người gọi có được xem bucket hay host đó hay không.

### 5.3. Giới hạn của Flux params

- Khi dùng params, request không thể đồng thời dùng extern.
- Flux query phải tham chiếu biến trong record params; không tự nối giá trị vào query text.
- Kiểu dữ liệu và cách chuyển đổi phải phù hợp với Flux function. Ví dụ chuỗi duration cần chuyển bằng duration(v: params.range) trước khi đưa vào range().
- Không dùng params để thay tên hàm, toán tử, từ khóa hoặc một đoạn mã Flux.
- Nếu dùng InfluxQL compatibility endpoint của InfluxDB 2.x, không áp dụng cú pháp Flux params; đây là hai query API khác nhau.

## 6. InfluxDB 3.x: SQL và InfluxQL parameterized queries

### 6.1. Named parameters trong WHERE

InfluxDB 3 hỗ trợ named parameter với cú pháp $name trong predicate expressions của WHERE. Server nhận query text và object parameter riêng, sau đó phân tích query với các giá trị theo kiểu được cho phép.

Ví dụ:

~~~sql
SELECT time, room, temp
FROM home
WHERE time >= $min_time
  AND room = $room
  AND temp >= $min_temp
~~~

Object parameters:

~~~json
{
  "min_time": "2026-12-07T00:00:00Z",
  "room": "Kitchen",
  "min_temp": 22.0
}
~~~

Các kiểu parameter được tài liệu InfluxDB 3 nêu gồm:

| Kiểu | Ví dụ | Lưu ý |
| --- | --- | --- |
| Null | null | Giá trị vắng mặt/null theo ngữ nghĩa query |
| Boolean | true, false | Không truyền chuỗi "true" nếu predicate cần boolean |
| Signed integer | -12 | Int64 |
| Unsigned integer | 1234 | UInt64 |
| Double | 22.5 | Float64 |
| String | "Kitchen" | Dùng cho tag/string predicate |

Để parameter hóa time bound, truyền timestamp literal dưới dạng string theo định dạng thời gian mà server chấp nhận.

### 6.2. Gửi query bằng HTTP API

InfluxDB 3 Core có endpoint /api/v3/query_sql và /api/v3/query_influxql. Request body cho SQL có thể chứa db, q và params:

~~~bash
curl --request POST "http://influxdb3:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary '{
    "db": "sensors",
    "q": "SELECT time, room, temp FROM home WHERE time >= $min_time AND room = $room AND temp >= $min_temp",
    "params": {
      "min_time": "2026-12-07T00:00:00Z",
      "room": "Kitchen",
      "min_temp": 22.0
    }
  }'
~~~

Request dùng Bearer token và database cụ thể. Trong ứng dụng thật, serialize JSON bằng thư viện JSON; không tự ghép request body bằng cách nối chuỗi.

### 6.3. Java client InfluxDB 3

Java client influxdb3-java hỗ trợ overload query nhận map parameter. Ví dụ dưới đây dùng Java 17+:

~~~java
import java.util.Map;
import java.util.stream.Stream;

import com.influxdb.v3.client.InfluxDBClient;

String sql =
    "SELECT time, room, temp " +
    "FROM home " +
    "WHERE room = $room AND temp >= $min_temp";

try (InfluxDBClient client =
         InfluxDBClient.getInstance(host, token.toCharArray(), "sensors")) {
    try (Stream<Object[]> rows = client.query(
        sql,
        Map.of("room", "Kitchen", "min_temp", 22.0)
    )) {
        rows.forEach(row -> {
            // Process the returned row.
        });
    }
}
~~~

Giữ SQL template cố định; truyền room và min_temp riêng. API parameter support của influxdb3-java không có nghĩa mọi client dùng Flight SQL/JDBC đều hỗ trợ cùng tính năng.

### 6.4. Những vị trí không hỗ trợ parameter

InfluxDB 3 chỉ hỗ trợ parameters trong predicate expressions của WHERE. Không dùng parameter để thay:

- Tên database, table/measurement, field hoặc tag key.
- Danh sách cột trong SELECT.
- Identifier trong GROUP BY.
- Tên hàm hoặc function argument như avg($temp).
- Duration literal như INTERVAL $minutes.
- Từ khóa hoặc hướng sắp xếp ASC/DESC.

Ví dụ không hợp lệ về mục đích:

~~~sql
SELECT $field
FROM $measurement
WHERE time > now() - INTERVAL $duration
GROUP BY $tag_key
~~~

Thay vào đó, dùng allowlist để chọn một trong các query template được ứng dụng định nghĩa. Tài liệu InfluxDB 3 cũng nêu rằng parameterized query chưa được hỗ trợ trong Flight SQL hoặc các Flight SQL clients; không giả định mọi client có thể bind parameters.

## 7. Allowlist cho resource và identifier

### 7.1. Những gì nên đưa vào allowlist

Các giá trị sau ảnh hưởng trực tiếp cấu trúc hoặc phạm vi tài nguyên của query:

- Database hoặc bucket.
- Measurement/table.
- Field key và tag key.
- Hàm aggregate/selector như mean, max, min, count.
- Group-by dimensions.
- Sort direction.
- Loại visualization hoặc query mode.
- Tập regex pattern được ứng dụng định nghĩa, nếu thực sự cần regex.

Không cho client gửi chuỗi identifier rồi chèn thẳng vào query. Dùng mã API ổn định, ví dụ cpu, memory, temperature, sau đó map sang identifier nội bộ.

### 7.2. Allowlist bằng enum và map

~~~java
enum MetricDefinition {
    CPU_IDLE("cpu", "usage_idle"),
    CPU_USER("cpu", "usage_user"),
    MEMORY_USED("mem", "used_percent"),
    TEMPERATURE("environment", "temperature");

    final String measurement;
    final String field;

    MetricDefinition(String measurement, String field) {
        this.measurement = measurement;
        this.field = field;
    }
}

enum SortOrder {
    ASC("ASC"),
    DESC("DESC");

    final String sql;

    SortOrder(String sql) {
        this.sql = sql;
    }
}
~~~

Backend parse mã enum; nếu mã không tồn tại thì trả HTTP 400. Không fallback sang giá trị request nguyên văn.

### 7.3. Resource allowlist vẫn cần authorization

Allowlist trả lời câu hỏi “ứng dụng có hỗ trợ loại resource này không?”. Authorization trả lời “người dùng hiện tại có quyền truy cập resource này không?”.

Ví dụ:

- cpu là measurement được phép query trong ứng dụng.
- api-01 là host tồn tại.
- Nhưng user thuộc tenant A không được query host thuộc tenant B.

Hãy lấy tenant identity từ session/JWT đã xác thực, kiểm tra membership ở backend và bind tenant/host vào query. Không tin tenant_id do browser gửi chỉ vì giá trị đó nằm trong allowlist.

## 8. Giới hạn đầu vào theo kiểu dữ liệu

Parameter binding bảo vệ cú pháp, nhưng một giá trị hợp lệ vẫn có thể tạo query rất tốn kém hoặc trả dữ liệu quá lớn. Mỗi filter cần cả kiểm tra kiểu lẫn giới hạn nghiệp vụ.

### 8.1. Time range

- Parse timestamp bằng thư viện date/time; không tự nối chuỗi ngày.
- Kiểm tra start < stop.
- Giới hạn lookback tối đa theo loại báo cáo.
- Không cho phép thời điểm kết thúc vượt quá hiện tại ngoài một clock-skew nhỏ đã định nghĩa.
- Chọn time range preset bằng enum nếu UI chỉ cần các khoảng phổ biến.

Ví dụ policy cho dashboard vận hành (các con số là chính sách ứng dụng, không phải giới hạn mặc định của InfluxDB):

| Chế độ | Khoảng được phép |
| --- | --- |
| Live | 15 phút gần nhất |
| Short | Tối đa 6 giờ |
| Daily | Tối đa 24 giờ |
| Historical | Tối đa 30 ngày, chỉ cho role phù hợp |

### 8.2. Limit và pagination

- Parse limit thành integer.
- Giới hạn tối thiểu và tối đa, ví dụ 1–1.000 rows.
- Không chấp nhận LIMIT -1, số âm hoặc giá trị overflow.
- Không để client điều khiển SLIMIT, SOFFSET hoặc wildcard không giới hạn nếu ứng dụng không cần.
- Ưu tiên pagination/cursor hoặc time-window segmentation phù hợp với query engine.

### 8.3. Numeric threshold

- Parse thành kiểu số đúng (long, double, BigDecimal tùy field).
- Từ chối NaN và Infinity.
- Kiểm tra min/max theo domain, ví dụ nhiệt độ sensor, phần trăm CPU hoặc số byte.
- Không nhận toán tử như >, <, OR từ request; chọn comparator cố định theo API action.

### 8.4. Danh sách bộ lọc

- Giới hạn số host/room/device ID trong một request.
- Loại phần tử trùng và kiểm tra từng phần tử.
- Từ chối danh sách rỗng nếu nó có thể làm query mất filter.
- Không chuyển một danh sách dài tùy ý thành chuỗi IN (...) hoặc regex lớn.

### 8.5. Regex và wildcard

InfluxQL hỗ trợ regex ở một số vị trí như measurement, field/tag key và string value. Regex linh hoạt nhưng có thể tốn tài nguyên hơn so với equality filter. Với dashboard thông thường:

- Ưu tiên host = 'api-01' thay vì regex.
- Không nhận regex raw từ người dùng nếu không có yêu cầu sản phẩm rõ ràng.
- Nếu cần pattern, cung cấp preset do backend định nghĩa.
- Giới hạn độ dài pattern và số pattern được dùng.
- Không cho người dùng mở rộng FROM /.../ hoặc SELECT /.../ tùy ý.

## 9. Thiết kế API ứng dụng: nhận filter, không nhận raw query

### 9.1. Request DTO có cấu trúc

Một API dashboard nên nhận dữ liệu có kiểu:

~~~json
{
  "metric": "CPU_IDLE",
  "host": "api-01",
  "range": "LAST_1_HOUR",
  "aggregation": "MEAN",
  "interval": "30_SECONDS",
  "sort": "DESC",
  "limit": 500
}
~~~

Backend chuyển từng mã thành enum/cấu hình:

- metric → measurement + field allowlist.
- host → host mà user được quyền truy cập.
- range → khoảng thời gian được phép.
- aggregation → một hàm aggregate cố định.
- interval → duration preset.
- sort → ASC hoặc DESC từ enum.
- limit → integer đã clamp.

Client không gửi query, whereClause, groupBy hoặc một đoạn Flux/InfluxQL tự do.

### 9.2. Luồng xử lý ở backend

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Parse typed DTO]
    B --> C[Validate type, length, range]
    C --> D[Resolve metric and dimensions from allowlist]
    D --> E[Authorize tenant and resource access]
    E --> F[Select fixed query template]
    F --> G[Bind supported values]
    G --> H[Execute with read-only credentials]
    H --> I[Apply result/timeout limits]
    I --> J[Return normalized response]
    C -->|invalid| X[400 Bad Request]
    E -->|denied| Y[403 Forbidden]
~~~

Mỗi bước có trách nhiệm riêng. Không bỏ qua authorization chỉ vì DTO đã validate thành công.

## 10. Query builder an toàn cho InfluxDB 1.x

Do InfluxQL v1 không có bind parameter API tương đương, query builder phải dùng template cố định và allowlist nghiêm ngặt. Ví dụ:

~~~java
enum Window {
    FIFTEEN_MINUTES("15m"),
    ONE_HOUR("1h"),
    SIX_HOURS("6h");

    final String influxDuration;

    Window(String influxDuration) {
        this.influxDuration = influxDuration;
    }
}

String buildCpuQuery(
    MetricView metric,
    String requestedHost,
    Window window
) {
    String host = resolveHost(requestedHost);

    return "SELECT mean(\"" + metric.field() + "\") " +
        "FROM \"" + metric.measurement() + "\" " +
        "WHERE \"host\" = '" + host + "' " +
        "AND time > now() - " + window.influxDuration +
        " GROUP BY time(30s), \"host\" fill(null)";
}
~~~

Điều kiện an toàn của builder:

1. MetricView chỉ được tạo từ enum trong code.
2. resolveHost() chỉ trả một trong các giá trị canonical đã allowlist.
3. Window chỉ trả duration literal cố định, không nhận Duration.toString() hoặc raw string từ request.
4. time(30s) là cấu hình ứng dụng, không lấy từ chuỗi tùy ý.
5. Query chỉ là SELECT, không nhận statement từ client.

Nếu cần nhiều interval, thêm enum như TEN_SECONDS, THIRTY_SECONDS, FIVE_MINUTES; không nối một duration string chưa kiểm tra vào query.

## 11. Query builder an toàn cho Flux 2.x

Với Flux params, query template có thể cố định:

~~~flux
from(bucket: params.bucket)
    |> range(start: duration(v: params.range))
    |> filter(fn: (r) => r._measurement == params.measurement)
    |> filter(fn: (r) => r.host == params.host)
    |> filter(fn: (r) => r._field == params.field)
    |> aggregateWindow(every: duration(v: params.window), fn: mean, createEmpty: false)
~~~

Backend:

1. Resolve bucket từ allowlist và authorization.
2. Resolve measurement/field từ enum.
3. Validate host theo tenant.
4. Chọn range/window từ enum hoặc duration parser có giới hạn.
5. Serialize params thành JSON.
6. Gửi query template cố định tới /api/v2/query.

Không tạo Flux source string từ request.getBucket() hoặc request.getMeasurement(). Dù Flux params cho phép truyền giá trị động, danh sách resource và quyền truy cập vẫn do backend kiểm soát.

## 12. Query builder an toàn cho InfluxDB 3

### 12.1. Bind giá trị trong WHERE

Ví dụ SQL:

~~~sql
SELECT time, room, temp
FROM home
WHERE time >= $start_time
  AND time < $stop_time
  AND room = $room
  AND temp >= $min_temp
ORDER BY time DESC
LIMIT 500
~~~

Trong ví dụ:

- start_time, stop_time, room, min_temp là parameter values.
- home, time, room, temp, DESC và 500 thuộc cấu trúc query do backend quyết định.
- Nếu muốn chọn table khác, dùng template/allowlist riêng.
- Nếu muốn chọn sort direction, map từ enum sang literal ASC/DESC; không bind hoặc nối raw request.

### 12.2. Tham số hóa không thay thế query authorization

Một parameterized query vẫn có thể trả dữ liệu nhạy cảm nếu user được phép gọi query trên database rộng và backend bind room/tenant từ request không được kiểm tra. Hãy lấy tenant/resource scope từ principal đã xác thực và thực hiện authorization trước khi execute.

## 13. Authorization và least privilege

### 13.1. InfluxDB 1.x

Khi bật HTTP authentication, user không phải admin có thể được cấp READ, WRITE hoặc ALL theo từng database. Ứng dụng chỉ đọc metrics nên dùng tài khoản chỉ có READ:

~~~sql
CREATE USER "dashboard_reader" WITH PASSWORD 'LOAD_FROM_SECRET'
GRANT READ ON "metrics" TO "dashboard_reader"
SHOW GRANTS FOR "dashboard_reader"
~~~

Không dùng admin user cho API dashboard. Đảm bảo authentication được bật; nếu authentication chưa bật, permission không được thực thi.

### 13.2. InfluxDB 2.x

Tạo token có quyền đọc đúng bucket mà ứng dụng cần. Không dùng All Access token chỉ để đọc dashboard. Tách token theo service và môi trường; thu hồi token khi service không còn cần quyền.

### 13.3. InfluxDB 3.x

InfluxDB 3 Core dùng token authorization và ABAC để quyết định token có được thực hiện action trên resource cụ thể hay không. Dùng database-scoped token với quyền query cần thiết thay vì admin/operator token cho ứng dụng.

### 13.4. Bảo vệ tenant ở tầng ứng dụng

Quyền database/bucket thường rộng hơn quyền một tenant hoặc một host cụ thể. Nếu nhiều tenant cùng lưu trong một measurement:

- Xác định tenant từ identity đã xác thực.
- Kiểm tra tenant membership ở backend.
- Bind tenant ID vào query value.
- Không cho client bỏ filter tenant hoặc thay tag key thành một dimension khác.
- Có test xác minh tenant A không đọc được dữ liệu tenant B.

## 14. Giới hạn tài nguyên và bảo vệ query service

Parameterization không ngăn một query hợp lệ nhưng quá rộng. Cần giới hạn:

| Rủi ro | Biện pháp |
| --- | --- |
| Time range quá dài | Max lookback theo role và use case |
| SELECT * không cần thiết | Projection field tường minh |
| Quá nhiều series | Allowlist group-by dimensions, giới hạn số tag filters |
| Regex/wildcard rộng | Equality filter; preset pattern |
| Result set lớn | LIMIT, streaming/pagination và response size cap |
| Query chậm | Timeout, concurrency cap, rate limit theo user/service |
| Lặp request | Request rate limit và cache cho dashboard phù hợp |
| Query injection qua raw query | Không nhận raw InfluxQL/Flux/SQL từ client |
| Lộ thông tin qua lỗi | Trả lỗi chung cho client; log correlation ID và mã lỗi nội bộ |

Đặt ngưỡng cụ thể theo tải thực tế. Ví dụ dashboard có thể giới hạn lookback 24 giờ và 1.000 rows, trong khi endpoint báo cáo lịch sử có role riêng và quota khác.

### 14.1. Không cho phép statement quản trị

Endpoint dashboard nên chỉ thực hiện query đọc. Không cho client điều khiển:

- CREATE, DROP, ALTER, GRANT, REVOKE.
- SELECT ... INTO nếu API không có mục đích ghi dữ liệu.
- Nhiều statement phân cách bằng dấu chấm phẩy.
- Raw DELETE hoặc thao tác quản trị.

Tài khoản read-only là lớp phòng thủ bổ sung nếu query builder có lỗi.

### 14.2. Giới hạn response và thời gian

- Đặt HTTP client connect/read timeout.
- Giới hạn kích thước response.
- Dùng streaming nếu query trả nhiều điểm.
- Không materialize toàn bộ lịch sử vào heap chỉ để vẽ biểu đồ.
- Dừng hoặc hủy query khi client ngắt kết nối nếu API/client hỗ trợ.
- Ghi nhận duration và row count của query để phát hiện endpoint bị lạm dụng.

## 15. Các lỗi triển khai thường gặp

| Cách làm sai | Vì sao không an toàn | Cách sửa |
| --- | --- | --- |
| Nối request.host vào InfluxQL | Giá trị có thể thay đổi cú pháp | v1 dùng allowlist; v2/v3 bind parameter |
| Nối request.measurement vào FROM | Identifier không phải parameter value | Map mã metric sang identifier cố định |
| Dùng ? JDBC trong InfluxQL | InfluxDB API không tự hiểu JDBC placeholder | Dùng cơ chế riêng của API/version |
| Dùng $host trong InfluxQL v1 | v1 /query không cung cấp bind map cho cú pháp này | Allowlist hoặc chuyển query API |
| Dùng $measurement trong InfluxDB 3 | Parameter không thay identifier | Chọn query template từ allowlist |
| Bind $duration vào INTERVAL | InfluxDB 3 không hỗ trợ parameter tại duration literal | Chọn duration preset và đưa vào template |
| Chỉ URL-encode query | Encoding không tách dữ liệu khỏi query syntax | Parameter binding hoặc template/allowlist |
| Dùng regex do user nhập | Pattern có thể quá rộng và tốn tài nguyên | Equality hoặc preset pattern |
| Chỉ kiểm tra chuỗi không có dấu nháy | Không kiểm soát mọi cú pháp/identifier và encoding | Dùng bind/allowlist, kiểm tra kiểu và độ dài |
| Dùng admin token cho dashboard | Query injection có thể gây tác động lớn hơn | Token/user read-only và scope hẹp |
| Tin tenant_id từ browser | User có thể đổi tenant value | Lấy tenant từ identity và authorize ở backend |
| Cho phép raw query trong API | Client tự điều khiển toàn bộ query structure | API nhận DTO filter có cấu trúc |

## 16. Kiểm thử bảo mật query

### 16.1. Payload cần thử

| Nhóm | Ví dụ | Kết quả mong đợi |
| --- | --- | --- |
| Dấu nháy đơn | api-01' | v1 bị từ chối nếu không allowlist; v2/v3 được bind như dữ liệu |
| Điều kiện luôn đúng | ' OR '1'='1 | Không thay đổi cấu trúc query |
| Statement separator | api-01; DROP DATABASE metrics | Bị từ chối/được bind thành literal; không có statement thứ hai |
| Identifier lạ | cpu;DROP | Allowlist từ chối |
| Sort injection | DESC; DROP ... | Enum parser từ chối |
| Regex rộng | .* | Bị từ chối nếu regex không phải tính năng được cho phép |
| Chuỗi quá dài | Hàng chục KB | Bị chặn trước khi query |
| Newline/control chars | Giá trị chứa CR/LF/NUL | Bị từ chối theo validation |
| Time range đảo ngược | start > stop | HTTP 400 |
| Time range quá lớn | Lookback vượt policy | HTTP 400 hoặc 403 theo chính sách |
| Numeric overflow | Số vượt kiểu/miền field | Bị từ chối |
| Tenant khác | Host thuộc tenant khác | HTTP 403 hoặc kết quả rỗng theo chính sách |

### 16.2. Kiểm thử unit cho allowlist

~~~java
@Test
void rejectsUnknownMeasurement() {
    assertThrows(
        IllegalArgumentException.class,
        () -> MetricView.valueOf("CPU; DROP DATABASE metrics")
    );
}

@Test
void rejectsUnknownHost() {
    assertThrows(
        IllegalArgumentException.class,
        () -> resolveHost("api-01' OR '1'='1")
    );
}
~~~

Test không chỉ xác nhận exception. Cần xác minh query executor không bị gọi khi validation hoặc authorization thất bại.

### 16.3. Kiểm thử integration

- InfluxDB 1.x: chạy query với reader user; xác minh DROP/DELETE không thể thực hiện và giá trị host ngoài allowlist bị từ chối.
- InfluxDB 2.x: gửi Flux params có chuỗi chứa dấu nháy; xác minh chuỗi được so sánh như value, không thay đổi query.
- InfluxDB 3.x: bind string/numeric/timestamp trong WHERE; xác minh identifier parameter bị từ chối và query template vẫn cố định.
- Tất cả phiên bản: kiểm tra token/user không có quyền vượt quá database/bucket cần dùng.

### 16.4. Logging và giám sát

Ghi log:

- Request/correlation ID.
- Principal/service identity và tenant đã được xác thực.
- Mã metric/query template.
- Time range, limit và thời gian thực thi.
- Kết quả validation/authorization và mã lỗi.

Không log token, password, authorization header hoặc raw payload nhạy cảm. Nếu cần log query để debug, log template ID và parameter metadata đã redact thay vì giá trị riêng tư.

## 17. Lab: xây API dashboard an toàn cho metrics

### Bước 1. Xác định contract

Tạo request DTO gồm metric, host, range, aggregation, interval và limit. Không có trường query hoặc whereClause.

### Bước 2. Tạo allowlist

Định nghĩa enum cho measurement/field, range, aggregation, interval và sort order. Tạo danh sách host được phép theo tenant.

### Bước 3. Kiểm tra input

Từ chối metric không tồn tại, host ngoài tenant, range quá lớn, limit âm, interval ngoài danh sách và numeric value vượt miền.

### Bước 4. Chọn query strategy

- Nếu dùng InfluxDB 1.x, build query từ template cố định và allowlist.
- Nếu dùng InfluxDB 2.x, giữ Flux script cố định và gửi giá trị qua params.
- Nếu dùng InfluxDB 3.x, dùng $parameters trong WHERE và allowlist các identifier.

### Bước 5. Cấp quyền read-only

Tạo user/token riêng cho dashboard, chỉ cấp quyền đọc database/bucket tương ứng. Không dùng credential quản trị.

### Bước 6. Thử payload tấn công

Thử chuỗi chứa dấu nháy, semicolon, regex, identifier lạ, time range quá dài và tenant ID khác. Xác minh request bị từ chối hoặc giá trị được bind nguyên dạng.

### Bước 7. Đo giới hạn vận hành

Chạy query trong time range lớn nhất được phép, đo thời gian, số rows và response size. Đặt timeout/rate limit phù hợp.

### Tiêu chí hoàn thành

- Không nhận raw query từ client.
- Identifier chỉ đến từ allowlist.
- Value dùng parameter binding khi API hỗ trợ.
- InfluxDB 1.x fallback chỉ dùng template cố định và giá trị allowlist.
- Input có giới hạn kiểu, độ dài, time range và result count.
- Tenant authorization được kiểm tra server-side.
- Database credential có quyền đọc tối thiểu.
- Bộ test chứng minh payload injection không thay đổi query structure.

## 18. Checklist trước khi đưa vào production

- [ ] Đã xác định InfluxDB version và query endpoint chính xác.
- [ ] InfluxDB 1.x không giả định có bind parameters trong /query.
- [ ] InfluxDB 2.x Flux dùng params record thay vì nối chuỗi.
- [ ] InfluxDB 3.x chỉ dùng $parameters trong WHERE predicates.
- [ ] Không dùng parameter để thay database/table/measurement/field/tag key.
- [ ] Identifier và sort direction lấy từ allowlist.
- [ ] Không nhận raw InfluxQL, Flux hoặc SQL từ browser.
- [ ] Time range, interval, limit và numeric values có giới hạn.
- [ ] Regex/wildcard được tắt hoặc chỉ dùng preset có kiểm soát.
- [ ] Tenant identity lấy từ principal đã xác thực.
- [ ] Authorization kiểm tra resource trước khi execute query.
- [ ] Dùng read-only user/token với scope database/bucket tối thiểu.
- [ ] Authentication được bật trên InfluxDB 1.x.
- [ ] Token/secret không nằm trong source code hoặc log.
- [ ] Query có timeout, concurrency cap và response size limit.
- [ ] Có unit test cho allowlist và integration test theo từng server version.
- [ ] Có test payload dấu nháy, semicolon, regex, identifier injection và tenant escape.
- [ ] Log query template ID/metadata đã redact, không log secret/raw private values.

## 19. Câu hỏi tự kiểm tra

1. **Parameterization giải quyết điều gì?** Tách giá trị dữ liệu khỏi query syntax để input không thể trở thành mã query.
2. **Parameterization có thay thế authorization không?** Không; user vẫn có thể query resource mà token được phép truy cập nếu backend không kiểm tra quyền.
3. **InfluxDB 1.x /query có params object chuẩn không?** Không; API nhận query string q.
4. **URL-encode q có ngăn injection không?** Không; nó chỉ encode cách truyền HTTP.
5. **InfluxDB 2.x Flux truyền params thế nào?** Gửi object params trong body /api/v2/query; Flux truy cập qua record params.
6. **Khi dùng Flux params có dùng extern cùng lúc được không?** Không.
7. **InfluxDB 3 dùng placeholder nào?** Named parameters dạng $name.
8. **InfluxDB 3 cho phép parameter ở đâu?** Trong predicate expressions của WHERE.
9. **Vì sao không chuyển measurement hoặc field bằng parameter?** Chúng là identifier/cấu trúc query, không phải data value.
10. **Vì sao sort direction phải allowlist?** ASC/DESC là query syntax, không phải giá trị dữ liệu.
11. **Regex có rủi ro gì?** Có thể làm query tốn tài nguyên hơn và mở rộng phạm vi match ngoài ý muốn.
12. **Vì sao dashboard user không nên dùng admin token?** Lỗi query builder có thể tác động tới dữ liệu/quản trị rộng hơn.
13. **Tenant ID nên lấy từ đâu?** Từ identity/session đã xác thực, sau khi kiểm tra quyền.
14. **Nếu input đã qua validation thì có thể nối chuỗi không?** Validation bổ sung cho binding/allowlist, không thay thế chúng.
15. **InfluxDB 3 Flight SQL có hỗ trợ parameterized queries không?** Tài liệu hiện hành nêu Flight SQL clients không hỗ trợ tính năng này; kiểm tra client/API cụ thể.

## 20. Tài liệu tham khảo chính thức

- [InfluxDB 1.x — Query API](https://docs.influxdata.com/influxdb/v1/api/query/): endpoint /query, tham số db và q, GET/POST behavior.
- [InfluxDB 1.x — InfluxQL specification](https://docs.influxdata.com/influxdb/v1/query_language/spec/): identifier, string literal, regex và grammar.
- [InfluxDB 1.x — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/): quy tắc single quote/double quote cho value và identifier.
- [InfluxDB 1.x — Authentication and authorization](https://docs.influxdata.com/influxdb/v1/administration/authentication_and_authorization/): READ/WRITE/ALL theo database.
- [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/api/query/): Flux query params object, record access và giới hạn với extern.
- [InfluxDB 2.x — Query with the API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/): request format cho /api/v2/query.
- [InfluxDB 3 Core — Parameterized SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/parameterized-queries/): $parameter, data types, WHERE-only scope và client limitations.
- [InfluxDB 3 Core — Parameterized InfluxQL queries](https://docs.influxdata.com/influxdb3/core/query-data/influxql/parameterized-queries/): parameterized InfluxQL và các vị trí không hỗ trợ.
- [InfluxDB 3 Core — Query data API](https://docs.influxdata.com/influxdb3/core/api/query-data/): /api/v3/query_sql, /api/v3/query_influxql và params.
- [InfluxDB 3 Java client](https://github.com/InfluxCommunity/influxdb3-java): overload query nhận map parameters.
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/): ABAC, token subject, action và resource.
- [InfluxDB 2.x — Manage API tokens](https://docs.influxdata.com/influxdb/v2/security/tokens/): token read/write scope theo bucket.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries, allowlist identifier và input validation.

**Kết quả cần nhớ:** Query an toàn bắt đầu bằng template do ứng dụng kiểm soát. Bind mọi giá trị ở API có hỗ trợ; với identifier và cấu trúc động, dùng allowlist; giới hạn thời gian, kích thước và độ phức tạp; cuối cùng áp dụng authorization và least privilege. InfluxDB 1.x, 2.x và 3.x có cơ chế parameterization khác nhau, nên luôn chọn theo đúng query endpoint và client version.
