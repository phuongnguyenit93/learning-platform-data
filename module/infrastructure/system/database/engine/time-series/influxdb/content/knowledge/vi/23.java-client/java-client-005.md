# Tạo Point, gán tag, field và serialize Line Protocol

> **Chương:** Java Client. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài này hướng dẫn tạo một time-series point trong Java, gắn tag và field đúng kiểu, đặt timestamp có precision rõ ràng, sau đó serialize thành InfluxDB Line Protocol để kiểm tra hoặc gửi đi. Ví dụ chính dùng Java client cho InfluxDB 2.x; phần cuối phân biệt API Point của client 1.x và 3.x để tránh nhầm package và cách gọi giữa các thế hệ.

Trong ứng dụng Java, không nên xem Point chỉ là một chuỗi để nối thủ công. Point là cấu trúc dữ liệu gồm measurement, tag set, field set và timestamp. Java client giữ các thành phần này ở dạng có kiểu, sau đó serialize chúng theo cú pháp Line Protocol. Cách làm này giúp tránh nhiều lỗi phổ biến: escape sai dấu phẩy hoặc khoảng trắng, ghi số nguyên thành float, quote nhầm boolean, dùng timestamp milliseconds nhưng khai báo nanoseconds, hoặc vô tình tạo series mới do tag thay đổi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cấu trúc một Point và mối quan hệ giữa measurement, tag, field và timestamp.
2. Dùng `Point.measurement()` để tạo point trong Java client InfluxDB 2.x.
3. Dùng `addTag()`, `addTags()`, `addField()` và `addFields()` để thêm metadata và giá trị đo.
4. Chọn kiểu Java tương ứng với float, integer, string và boolean của Line Protocol.
5. Đặt timestamp bằng `Instant` hoặc epoch number cùng `WritePrecision` phù hợp.
6. Dùng `toLineProtocol()` để xem chuỗi được serialize và kiểm tra escape.
7. Phân biệt serialization với thao tác gửi dữ liệu vào bucket/database.
8. Tránh lỗi do field type conflict, cardinality cao, timestamp precision sai và Point mutable dùng chung giữa nhiều thread.
9. Nhận biết API Point khác nhau giữa Java client 2.x và 3.x.

## 2. Một Point gồm những thành phần nào?

Line Protocol biểu diễn một point bằng cấu trúc:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

Ví dụ:

~~~text
air_quality,site=factory-01,sensor_id=aq-17 temperature_c=24.7,co_ppm=0.42,online=true,sample_count=1i 1700000000000000000
~~~

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Measurement | `air_quality` | Nhóm dữ liệu cùng loại, tương tự tên bảng logic |
| Tag set | `site=factory-01,sensor_id=aq-17` | Nhãn phân loại, giá trị dạng chuỗi |
| Field set | `temperature_c=24.7,online=true` | Giá trị quan sát có kiểu |
| Timestamp | `1700000000000000000` | Thời điểm point, theo precision đã chọn |

Một point phải có measurement và ít nhất một field. Tag set có thể rỗng. Timestamp có thể bỏ qua; khi đó server gán thời điểm nhận dữ liệu. Với telemetry, nên gắn timestamp của sự kiện/đo đạc nếu ứng dụng biết thời điểm đó, để dữ liệu không bị lệch khi mạng hoặc agent gửi chậm.

Trong InfluxDB 1.x/2.x, series được phân biệt bởi measurement và tag set. Timestamp xác định point trong series; field set chứa các giá trị tại thời điểm đó. Vì vậy, thay tag `host` từ `api-01` sang `api-02` tạo một series khác, trong khi thay giá trị field `temperature_c` chỉ cập nhật dữ liệu đo.

## 3. Chọn tag và field trước khi tạo Point

### 3.1. Tag là metadata phân loại

Tag key và tag value luôn là chuỗi. Tag thích hợp cho các chiều lọc/group phổ biến, có tập giá trị hữu hạn hoặc tăng trưởng có kiểm soát, chẳng hạn:

- `site`: `factory-01`, `warehouse-02`.
- `host`: `api-01`, `api-02`.
- `device_type`: `thermometer`, `air-quality`.
- `region`: `north`, `south`.
- `sensor_id`: mã cảm biến nếu số lượng thiết bị có giới hạn hợp lý.

Tag thường được index để lọc và group nhanh. Tuy nhiên, mỗi tag value kết hợp với các tag khác tạo ra series riêng. Đừng biến mỗi request, UUID, session hoặc timestamp thành tag nếu chúng có thể tạo số lượng giá trị gần như không giới hạn. Cardinality cao làm tăng chi phí index và bộ nhớ.

### 3.2. Field là giá trị đo

Field lưu dữ liệu thực tế:
- `temperature_c`: số thực.
- `sample_count`: số nguyên.
- `online`: boolean.
- `status`: chuỗi.
- `voltage_v`: số thực.

Field không phải chiều phân loại có index như tag. Nếu thường xuyên lọc theo một thuộc tính có ít giá trị và nó thực sự là dimension của dữ liệu, cân nhắc tag. Nếu giá trị có độ biến thiên lớn hoặc là phép đo, giữ nó làm field.

### 3.3. Tránh ghi cùng một ý nghĩa ở cả tag và field

Nếu vừa có tag `region=north` vừa có field `region="north"` trong cùng measurement, query có thể trở nên khó hiểu và cột kết quả có thể bị đổi tên để phân biệt. Chọn một vai trò duy nhất cho từng thuộc tính trong schema của measurement.

Không dùng key `time` làm tag hoặc field. Tránh các key dành riêng như `_field` và `_measurement`; InfluxDB có thể từ chối hoặc loại bỏ point chứa các key dành riêng này.

## 4. Chọn Java client đúng thế hệ

Các thư viện Java của InfluxDB có package và mô hình Point khác nhau:

| Server mục tiêu | Client | Package Point | Phong cách API |
| --- | --- | --- | --- |
| InfluxDB 1.x | Client Java v1 legacy | `org.influxdb.dto.Point` | Builder kiểu legacy |
| InfluxDB 2.x / Cloud TSM | `influxdb-client-java` | `com.influxdb.client.write.Point` | `measurement()`, `addTag()`, `addField()`, `time()` |
| InfluxDB 3 Core/Enterprise | `influxdb3-java` | `com.influxdb.v3.client.Point` | `measurement()`, `setTag()`, `setField()`, `setTimestamp()` |

Không import nhầm hai lớp cùng tên `Point`. Java client `influxdb-client-java` là client JVM cho InfluxDB 2.x; repository chính thức hướng người dùng InfluxDB 1.x sang client v1 và người dùng 3.x sang thư viện v3 riêng.

### 4.1. Dependency cho Java client 2.x

Ví dụ Maven theo phiên bản 8.0.0 của repository Java client:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Ví dụ Gradle:

~~~kotlin
implementation("com.influxdb:influxdb-client-java:8.0.0")
~~~

Nhánh client 8.x yêu cầu Java 17 trở lên. Nếu ứng dụng còn dùng JDK cũ hơn, repository hướng dẫn dùng nhánh client 6.x. Không nâng version thư viện chỉ bằng cách thay số trong dependency nếu chưa kiểm tra JDK, release notes và compatibility của ứng dụng.

Các import chính trong bài:

~~~java
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.client.write.PointSettings;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
~~~

## 5. Tạo Point và gán tag

### 5.1. Tạo Point bằng measurement

Dùng factory `Point.measurement()`:

~~~java
Point point = Point.measurement("air_quality");
~~~

`measurement` là tên measurement sẽ nhận dữ liệu. Nên dùng tên ổn định, thể hiện loại dữ liệu như `cpu`, `temperature`, `air_quality` hoặc `http_request`.

### 5.2. Thêm một tag

~~~java
point.addTag("site", "factory-01");
point.addTag("sensor_id", "aq-17");
~~~

`addTag(key, value)` nhận cả key và value dạng `String`. Gọi lại cùng một tag key sẽ thay giá trị tag trước đó trong Point hiện tại, không tạo hai tag trùng key.

### 5.3. Thêm nhiều tag bằng Map

~~~java
Map<String, String> tags = new HashMap<>();
tags.put("site", "factory-01");
tags.put("sensor_id", "aq-17");
tags.put("device_type", "air-quality");

point.addTags(tags);
~~~

`addTags()` thuận tiện khi tag được thu thập từ cấu hình hoặc metadata thiết bị. Hãy kiểm tra map trước khi thêm:
- Key không rỗng.
- Value không null hoặc rỗng ngoài ý muốn.
- Không có key trùng mang ý nghĩa khác nhau.
- Không đưa ID duy nhất theo từng request vào tag nếu không cần truy vấn theo ID đó.

### 5.4. Tag mặc định

Java client hỗ trợ cấu hình default tags thông qua `PointSettings` hoặc client options. Default tag phù hợp với thông tin chung cho mọi point của một writer, ví dụ `service`, `environment` hoặc `region`. Tag mặc định không nên ghi đè một dimension riêng của point; hãy thống nhất thứ tự và nguồn sở hữu tag trong ứng dụng.

`Point` là đối tượng mutable và API đánh dấu lớp này `@NotThreadSafe`. Hãy tạo một Point mới cho từng bản ghi; không chia sẻ cùng một instance giữa các thread đang đồng thời thêm tag, field hoặc timestamp. Sau khi chuyển Point cho writer, không tiếp tục mutate nó.

## 6. Gán field và giữ đúng kiểu dữ liệu

### 6.1. Các overload của addField

`Point.addField()` có overload cho các kiểu phổ biến:

| Kiểu Java | Cách gọi | Kiểu Line Protocol |
| --- | --- | --- |
| `double` | `addField("temperature_c", 24.7D)` | Float |
| `long` | `addField("sample_count", 12L)` | Integer có hậu tố `i` |
| `boolean` | `addField("online", true)` | Boolean không quote |
| `String` | `addField("status", "normal")` | String có dấu ngoặc kép |
| `Number` | `addField("value", number)` | Kiểu số do giá trị Number cung cấp |

Ví dụ:

~~~java
point.addField("temperature_c", 24.7D);
point.addField("co_ppm", 0.42D);
point.addField("sample_count", 1L);
point.addField("online", true);
point.addField("status", "normal");
~~~

Trong Line Protocol:
- Float không có hậu tố `i`.
- Integer có hậu tố `i`, ví dụ `1i`.
- Boolean là `true` hoặc `false`, không đặt trong dấu nháy kép.
- String đặt trong dấu nháy kép, ví dụ `"normal"`.

Không dùng chuỗi `"true"` nếu ý nghĩa là boolean. `"true"` là field kiểu string; `true` là boolean. Tương tự, `1.0D` là float, còn `1L` là integer.

### 6.2. Thêm nhiều field bằng Map

~~~java
Map<String, Object> fields = new HashMap<>();
fields.put("temperature_c", 24.7D);
fields.put("sample_count", 1L);
fields.put("online", true);
fields.put("status", "normal");

point.addFields(fields);
~~~

`addFields()` thêm hoặc thay thế field có cùng key. Không nên truyền map chứa `null` hoặc kiểu dữ liệu không được client hỗ trợ. Hãy chuẩn hóa dữ liệu đầu vào trước khi dựng Point.

### 6.3. Giữ kiểu field ổn định

Trong InfluxDB 1.x/2.x TSM, kiểu của một field trong cùng shard không thể thay đổi tùy ý. Ví dụ, nếu `temperature_c` ban đầu được ghi dưới dạng float, sau đó ứng dụng gửi chuỗi `"24.7"` vào cùng field trong cùng shard, write có thể gặp field type conflict.

Quy ước kiểu dữ liệu nên được thống nhất ở cấp ứng dụng:
- Dùng `double` cho phép đo liên tục.
- Dùng `long` cho bộ đếm nguyên.
- Dùng `boolean` cho trạng thái đúng/sai.
- Dùng `String` cho nhãn văn bản ngắn.

Nếu ý nghĩa hoặc kiểu dữ liệu thay đổi, cân nhắc field key mới và migration có kế hoạch thay vì đổi kiểu âm thầm.

### 6.4. Một field key không nên vừa là tag vừa là field

Tag và field có thể cùng tên trong schema nhưng sẽ làm query khó đọc, có thể xuất hiện cột hậu tố `_1` trong kết quả. Chọn một nơi duy nhất cho mỗi thuộc tính, ví dụ `site` là tag còn `temperature_c` là field.

## 7. Đặt timestamp và WritePrecision

### 7.1. Dùng Instant để tránh nhầm đơn vị

Java `Instant` biểu diễn thời điểm tuyệt đối, không phụ thuộc timezone hiển thị. Với Java client 2.x:

~~~java
point.time(
    Instant.parse("2023-11-14T22:13:20Z"),
    WritePrecision.NS
);
~~~

`WritePrecision.NS` cho biết timestamp được serialize ở độ chính xác nanosecond. Nếu nguồn dữ liệu chỉ chính xác đến milliseconds, có thể dùng `WritePrecision.MS` để không giả tạo độ chính xác.

### 7.2. Dùng epoch number phải khai báo đúng precision

Ví dụ một epoch millisecond:

~~~java
long epochMillis = 1700000000000L;

point.time(epochMillis, WritePrecision.MS);
~~~

Không truyền epoch milliseconds nhưng khai báo `NS`. Nếu làm vậy, server hiểu giá trị nhỏ hơn một triệu lần về mặt thời gian và point sẽ rơi vào mốc lịch sử sai.

| Dữ liệu Java | Precision cần dùng |
| --- | --- |
| `Instant` | Chọn `NS`, `US`, `MS` hoặc `S` theo độ chính xác muốn ghi |
| `System.currentTimeMillis()` | `MS` |
| `Instant.toEpochMilli()` | `MS` |
| `Instant.getEpochSecond()` | `S` |
| Epoch nanoseconds tự tính | `NS` |

Nếu chọn precision quá thô, hai sự kiện của cùng series xảy ra trong cùng millisecond hoặc second có thể nhận cùng timestamp và bị coi là duplicate point. Hãy chọn precision thấp nhất vẫn bảo toàn độ phân giải thời gian thực sự cần.

### 7.3. Timestamp có thể bỏ qua

Nếu không gọi `time()`, Line Protocol có thể không chứa timestamp; InfluxDB gán timestamp theo thời điểm server nhận dữ liệu. Cách này phù hợp khi thời điểm ingest chính là thời điểm cần ghi nhận. Với dữ liệu sensor có thể gửi bù hoặc mạng không ổn định, dùng event timestamp từ nguồn để giữ đúng trục thời gian.

Đồng bộ đồng hồ máy phát dữ liệu bằng NTP. Đồng hồ lệch làm point xuất hiện sai thời điểm dù Point được tạo và serialize đúng.

## 8. Serialize Point thành Line Protocol

### 8.1. Dùng toLineProtocol()

Java client 2.x cung cấp:

~~~java
String line = point.toLineProtocol();
~~~

Hoặc chỉ rõ cấu hình mặc định và precision:

~~~java
String line = point.toLineProtocol(null, WritePrecision.NS);
~~~

Hàm trả về chuỗi Line Protocol, không gửi dữ liệu lên server. Đây là điểm quan trọng: serialize là chuyển cấu trúc Point thành văn bản; write là gửi văn bản/Point qua HTTP client tới bucket.

Có thể in chuỗi trong môi trường phát triển để kiểm tra:

~~~java
System.out.println(line);
~~~

Không log dữ liệu nhạy cảm hoặc payload có thông tin định danh cá nhân trong production.

### 8.2. Ví dụ Line Protocol tương đương

Với measurement `air_quality`, tags `site`, `sensor_id`, các field ở ví dụ trước và timestamp nanosecond, một dòng có dạng:

~~~text
air_quality,site=factory-01,sensor_id=aq-17 co_ppm=0.42,online=true,sample_count=1i,status="normal",temperature_c=24.7 1700000000000000000
~~~

Thứ tự tag và field trong chuỗi serialize có thể khác tùy implementation; điều quan trọng là cấu trúc và kiểu dữ liệu đúng. Không viết unit vào giá trị nếu muốn query số học, ví dụ lưu `temperature_c=24.7` và để tên field thể hiện đơn vị thay vì lưu string `"24.7 °C"`.

### 8.3. Serialize với default tags

Khi cần thêm tag mặc định trong lúc serialize, dùng `PointSettings`:

~~~java
PointSettings settings = new PointSettings()
    .addDefaultTag("service", "sensor-gateway")
    .addDefaultTag("environment", "production");

String line = point.toLineProtocol(settings, WritePrecision.NS);
~~~

Default tags được áp dụng khi tạo Line Protocol. Nếu tag đó đã có trên Point, hãy xác định rõ giá trị nào cần được ưu tiên theo hành vi của API đang dùng và kiểm thử output thực tế; không dựa vào thứ tự ngầm định trong nhiều lớp cấu hình.

## 9. Quy tắc escape và kiểu dữ liệu của Line Protocol

### 9.1. Ký tự đặc biệt trong tên và tag

Line Protocol phân biệt khoảng trắng giữa tag set và field set. Trong measurement, cần escape dấu phẩy và khoảng trắng. Trong tag key, tag value và field key, cần escape:
- Dấu phẩy `,`.
- Dấu bằng `=`.
- Khoảng trắng.

Ví dụ chuỗi cần tạo:

~~~java
Point point = Point.measurement("sensor room")
    .addTag("site name", "north,west")
    .addField("door state", "door \"open\"");
~~~

Dạng Line Protocol tương đương:

~~~text
sensor\ room,site\ name=north\,west door\ state="door \"open\""
~~~

Java client serialize Point sẽ xử lý escape theo Line Protocol. Không tự nối chuỗi bằng `+` nếu dữ liệu có thể chứa dấu phẩy, dấu bằng, dấu cách hoặc dấu nháy.

### 9.2. String field value có quy tắc riêng

Giá trị field kiểu string phải đặt trong dấu nháy kép. Trong nội dung string:
- Escape dấu nháy kép bằng `\"`.
- Escape dấu gạch chéo ngược `\\`.
- Không đưa newline `\n` vào tag value hoặc field value.

Ví dụ:

~~~java
point.addField("message", "sensor reported \"overheat\"");
point.addField("path", "C:\\sensors\\zone-a");
~~~

Serializer phải tạo string field hợp lệ, không để dấu nháy trong nội dung đóng chuỗi sớm.

### 9.3. Không quote nhầm numeric và boolean

Đúng:

~~~text
temperature=24.7,attempts=3i,online=true,status="normal"
~~~

Sai kiểu nếu mong muốn dữ liệu số/boolean:

~~~text
temperature="24.7",attempts="3",online="true"
~~~

Dạng sai vẫn là string field, không thể dùng trực tiếp như số hoặc boolean trong phép tổng hợp.

### 9.4. Không quote measurement, tag key, tag value hoặc field key

Không dùng dấu nháy kép quanh tên measurement, key hoặc tag value trong Line Protocol. Dấu nháy có thể trở thành một phần của tên thay vì chỉ là cách bảo vệ khoảng trắng. Hãy để serializer escape ký tự đặc biệt; không tự bọc identifier bằng dấu nháy.

## 10. Gửi Point hoặc chuỗi đã serialize

Sau khi tạo Point, có thể gửi trực tiếp bằng `WriteApiBlocking`:

~~~java
WriteApiBlocking writeApi = client.getWriteApiBlocking();
writeApi.writePoint(point);
~~~

Nếu ứng dụng cần gửi chuỗi Line Protocol đã serialize, Java client cung cấp `writeRecord()`:

~~~java
String line = point.toLineProtocol(null, WritePrecision.NS);
writeApi.writeRecord(WritePrecision.NS, line);
~~~

Chọn một cách ghi cho một point. Không gọi cả `writePoint(point)` và `writeRecord(..., line)` cho cùng một dữ liệu nếu không chủ ý ghi duplicate point. Nếu ghi trùng measurement, tag set và timestamp trong InfluxDB 1.x/2.x, field set có thể được hợp nhất và field key trùng sẽ nhận giá trị mới; field cũ không xuất hiện trong lần ghi mới vẫn có thể còn.

### 10.1. Ví dụ Java 2.x hoàn chỉnh

Ví dụ sau dựng Point, serialize để kiểm tra, rồi ghi Point bằng client. Token lấy từ biến môi trường; không hard-code token vào source hoặc commit lên Git:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;

public class CreatePointExample {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = System.getenv("INFLUX_BUCKET");

        Point point = Point.measurement("air_quality")
            .addTag("site", "factory-01")
            .addTag("sensor_id", "aq-17")
            .addField("temperature_c", 24.7D)
            .addField("co_ppm", 0.42D)
            .addField("sample_count", 1L)
            .addField("online", true)
            .addField("status", "normal")
            .time(
                Instant.parse("2023-11-14T22:13:20Z"),
                WritePrecision.NS
            );

        String lineProtocol =
            point.toLineProtocol(null, WritePrecision.NS);

        System.out.println("Serialized point: " + lineProtocol);

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {

            WriteApiBlocking writeApi = client.getWriteApiBlocking();
            writeApi.writePoint(point);

            System.out.println("Point written.");
        }
    }
}
~~~

Nếu chỉ muốn thử serializer mà không cần server, chạy đến dòng `toLineProtocol()` và in chuỗi. Khi kiểm thử write, xác nhận token có quyền write trên bucket, organization và URL trỏ đúng instance.

## 11. API Point của InfluxDB 3 khác Java client 2.x

InfluxDB 3 có thư viện riêng `influxdb3-java`, artifact Maven `com.influxdb:influxdb3-java`. Package Point là `com.influxdb.v3.client.Point`, không phải `com.influxdb.client.write.Point`.

Ví dụ API 3.x:

~~~java
import com.influxdb.v3.client.Point;

import java.time.Instant;

Point point = Point.measurement("temperature")
    .setTag("location", "London")
    .setField("value", 30.01)
    .setTimestamp(Instant.now());

String lineProtocol = point.toLineProtocol();
~~~

Các tên method khác nhau:

| Tác vụ | Java client 2.x | Java client 3.x |
| --- | --- | --- |
| Tạo point | `Point.measurement("temperature")` | `Point.measurement("temperature")` |
| Gán tag | `addTag(key, value)` | `setTag(key, value)` |
| Gán field | `addField(key, value)` | `setField(key, value)` |
| Gán timestamp | `time(Instant, WritePrecision)` | `setTimestamp(Instant)` |
| Serialize | `toLineProtocol(...)` | `toLineProtocol(...)` |
| Package | `com.influxdb.client.write` | `com.influxdb.v3.client` |

Client v3 có overload `toLineProtocol()` và overload nhận `WritePrecision`, default tags và tag order. Đọc API reference của đúng release trước khi dùng các tùy chọn đó. Không trộn Point 2.x vào `InfluxDBClient` v3 hoặc ngược lại chỉ vì cả hai đều có tên lớp `Point`.

## 12. Lỗi thường gặp khi tạo và serialize Point

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Timestamp nằm ở năm 1970 hoặc thời điểm rất xa | Epoch milliseconds bị khai báo là nanoseconds hoặc ngược lại | Ghép `time()` với đúng `WritePrecision` |
| Field số được query như string | Dùng chuỗi `"24.7"` thay vì `24.7D` | Chọn overload số đúng kiểu |
| Boolean không lọc được như boolean | Gửi `"true"` có dấu nháy | Dùng `true` hoặc `false` |
| Field type conflict | Cùng field key được ghi bằng kiểu khác trong cùng shard | Chuẩn hóa kiểu ở tầng ứng dụng |
| Point bị từ chối | Point không có field hoặc dùng key dành riêng | Bảo đảm có ít nhất một field; tránh `time`, `_field`, `_measurement` làm key |
| Measurement/tag bị tách sai | Tự nối Line Protocol và quên escape | Dùng Point serializer hoặc escape đúng grammar |
| Hai mẫu khác nhau bị gộp | Timestamp precision quá thô tạo timestamp trùng | Chọn precision đủ phân biệt các sự kiện |
| Số lượng series tăng nhanh | Đưa request ID, UUID hoặc giá trị duy nhất vào tag | Chuyển giá trị high-cardinality thành field nếu không cần lọc như tag |
| Không thấy tag mặc định | Serialize không truyền PointSettings hoặc client options chưa cấu hình | Kiểm tra cấu hình default tags và chuỗi output |
| Nhiều thread ghi sai dữ liệu | Chia sẻ một Point mutable giữa các thread | Tạo Point riêng cho mỗi bản ghi; không mutate sau khi gửi |
| Ghi cùng point hai lần | Vừa `writePoint()` vừa `writeRecord()` cùng chuỗi | Chỉ dùng một đường ghi cho mỗi point |
| Chuỗi Line Protocol có newline trong value | Dùng dữ liệu text nhiều dòng trong tag/field | Chuẩn hóa hoặc mã hóa nội dung trước khi tạo point |

## 13. Bài lab: dựng và kiểm tra Point cho cảm biến

### 13.1. Yêu cầu dữ liệu

Một cảm biến không khí gửi:
- Nhiệt độ Celsius.
- Nồng độ CO ppm.
- Số mẫu đã tổng hợp.
- Trạng thái kết nối.
- Nhãn tình trạng đọc được từ thiết bị.

Thiết kế:
- Measurement: `air_quality`.
- Tags: `site`, `sensor_id`, `device_type`.
- Fields: `temperature_c`, `co_ppm`, `sample_count`, `online`, `status`.
- Timestamp: thời điểm đo của cảm biến.

### 13.2. Tạo Point

~~~java
Point point = Point.measurement("air_quality")
    .addTag("site", "factory-01")
    .addTag("sensor_id", "aq-17")
    .addTag("device_type", "air-quality")
    .addField("temperature_c", 24.7D)
    .addField("co_ppm", 0.42D)
    .addField("sample_count", 1L)
    .addField("online", true)
    .addField("status", "normal")
    .time(Instant.parse("2023-11-14T22:13:20Z"), WritePrecision.NS);
~~~

### 13.3. Serialize và kiểm tra

~~~java
String lp = point.toLineProtocol(null, WritePrecision.NS);
System.out.println(lp);
~~~

Đối chiếu:
- Có một measurement `air_quality`.
- Có đủ ba tag.
- Có năm field.
- `sample_count` được serialize như integer.
- `online` được serialize như boolean.
- `status` được quote như string.
- Timestamp là epoch nanoseconds tương ứng với `2023-11-14T22:13:20Z`.

### 13.4. Thử tình huống lỗi

Tạo các biến thể và dự đoán kết quả:
1. Đổi `sample_count` từ `1L` thành `"1"`.
2. Đổi `online` từ `true` thành `"true"`.
3. Bỏ toàn bộ `addField()`.
4. Đổi timestamp epoch millisecond nhưng vẫn khai báo `WritePrecision.NS`.
5. Thêm `request_id` duy nhất cho mỗi point làm tag.
6. Gọi cả `writePoint(point)` và `writeRecord(..., lp)`.

Kết quả mong đợi: ba trường hợp đầu làm thay đổi kiểu hoặc khiến point không hợp lệ; trường hợp timestamp làm sai mốc thời gian; tag request ID làm cardinality tăng; ghi hai lần tạo duplicate write.

## 14. Bài tập tự kiểm tra

### Bài 1 — Phân biệt tag và field

`host=api-01` và `cpu_usage=63.5` nên được biểu diễn thế nào?

**Đáp án:** `host` là tag string; `cpu_usage` là field số thực.

### Bài 2 — Integer hay float

Muốn lưu số lần retry là 4 dưới kiểu integer, nên gọi overload nào?

**Đáp án:** `addField("retry_count", 4L)`. Line Protocol serialize integer với hậu tố `i`.

### Bài 3 — Boolean

`addField("online", "true")` có tạo boolean không?

**Đáp án:** Không. Nó tạo string field. Dùng `addField("online", true)`.

### Bài 4 — Timestamp milliseconds

`System.currentTimeMillis()` phải đi cùng precision nào?

**Đáp án:** `WritePrecision.MS`.

### Bài 5 — Serialize hay write

`point.toLineProtocol()` có gửi dữ liệu đến InfluxDB không?

**Đáp án:** Không. Nó chỉ trả về chuỗi Line Protocol. Dùng `writePoint()` hoặc `writeRecord()` để gửi.

### Bài 6 — Point không có field

Point chỉ có measurement và tag có ghi được không?

**Đáp án:** Không. Một point phải có ít nhất một field.

### Bài 7 — Escape tag

Tag value `north,west` phải được biểu diễn ra sao trong Line Protocol?

**Đáp án:** Dấu phẩy cần escape: `north\,west`. Java Point serializer sẽ tạo escape tương ứng.

### Bài 8 — Field type conflict

Một field ban đầu ghi float, sau đó ứng dụng gửi string vào cùng field trong cùng shard. Rủi ro là gì?

**Đáp án:** InfluxDB 1.x/2.x TSM có thể trả field type conflict. Chuẩn hóa kiểu field trước khi write.

### Bài 9 — Cardinality

Có nên dùng UUID của từng request làm tag cho measurement metrics không?

**Đáp án:** Thường không. UUID tạo cardinality rất cao; nếu cần lưu để tra cứu, cân nhắc field hoặc hệ thống log/tracing phù hợp.

### Bài 10 — Khác biệt 2.x và 3.x

Trong Java client 2.x, method gán tag là `addTag()`. Có thể gọi y nguyên trên `com.influxdb.v3.client.Point` không?

**Đáp án:** Không. Client 3.x dùng `setTag()` và `setField()`; hai thư viện có package và API riêng.

## 15. Ghi nhớ

- Point gồm measurement, tag set, field set và timestamp.
- Measurement và ít nhất một field là bắt buộc; tag và timestamp có thể tùy chọn.
- Tag luôn là string và dùng làm dimension; field chứa giá trị đo có kiểu.
- Dùng `Point.measurement()`, `addTag()`/`addTags()` và `addField()`/`addFields()` trong Java client 2.x.
- Chọn `double`, `long`, `boolean`, `String` đúng ý nghĩa để serializer tạo đúng kiểu Line Protocol.
- Dùng `time(Instant, WritePrecision)` hoặc epoch number cùng precision chính xác.
- `toLineProtocol()` chỉ serialize; `writePoint()` hoặc `writeRecord()` mới gửi dữ liệu.
- Serializer xử lý escape; không tự nối chuỗi khi có ký tự đặc biệt.
- Giữ tag cardinality và field type ổn định; không dùng key dành riêng.
- Java client 1.x, 2.x và 3.x có package/API Point khác nhau. Chọn đúng artifact trước khi viết code.

## Tài liệu tham khảo chính thức

1. [InfluxDB 2.x Java client — Repository, installation, Java version requirements và examples](https://github.com/influxdata/influxdb-client-java)
2. [InfluxDB 2.x Java client — Point API: addTag, addField, time và toLineProtocol](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/write/Point.html)
3. [InfluxDB 2.x Java client — WriteApiBlocking và Line Protocol example](https://github.com/influxdata/influxdb-client-java/blob/master/README.md)
4. [InfluxDB Line Protocol reference — syntax, field types, timestamp và precision](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
5. [InfluxDB 3 Core — Java client library và Point example](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/)
6. [InfluxDB 3 Core — Java Point API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/Point.html)
7. [InfluxDB 3 Core — Write data and line protocol](https://docs.influxdata.com/influxdb3/core/write-data/)

*Tài liệu tập trung vào Point và serialization, không thay thế hướng dẫn cấu hình client, quản lý token, batching hoặc query. Ví dụ dependency và API dựa trên Java client 2.x 8.0.0 và InfluxDB 3 Java client 1.11.0; hãy kiểm tra JDK, artifact và API reference đúng phiên bản khi triển khai. Bài chưa qua vòng Content QA chuyên môn STEP 6 NEW.*
