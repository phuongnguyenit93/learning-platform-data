# Ánh xạ kiểu ngày giờ Java và khác biệt với kiểu lưu trữ

Trong MYBATIS, ứng dụng chủ động viết SQL và cấu hình cách đưa tham số, kết quả về đối tượng Java. Với ngày giờ, việc chọn một TypeHandler chuyển đổi được dữ liệu chưa đủ: ứng dụng còn phải xác định giá trị đang biểu diễn một ngày theo lịch, một giờ địa phương hay một thời điểm tuyệt đối.

Một `LocalDateTime` không có múi giờ, một `Instant` không lưu tên vùng, và một cột có tên `TIMESTAMP` không mang cùng ý nghĩa trên mọi hệ quản trị. Nếu trộn những khái niệm này, dữ liệu có thể đọc lại thành công nhưng lệch giờ, mất offset hoặc thay đổi ý nghĩa khi môi trường triển khai đổi cấu hình.

Bài học thuộc chương **TypeHandler**, tập trung vào hợp đồng giữa kiểu Java, JDBC driver và kiểu lưu trữ. Nội dung cũng kết nối Mapper, resultMap, truy vấn theo khoảng thời gian và kiểm thử trong ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Chọn kiểu Java theo ý nghĩa thời gian của nghiệp vụ.
- Phân biệt ngày, giờ địa phương, offset, zone id và thời điểm tuyệt đối.
- Đối chiếu kiểu JDBC với kiểu cột thực tế của hệ quản trị.
- Viết Mapper giữ rõ khác biệt giữa timestamp có/không có thông tin múi giờ.
- Kiểm tra precision, null và dữ liệu ghi–đọc lại.
- Xây dựng truy vấn cho một ngày nghiệp vụ bằng khoảng đầu bao gồm/cuối không bao gồm.

## 2. Trước tiên xác định ý nghĩa của giá trị

Các yêu cầu sau không cùng một loại dữ liệu:

| Nhu cầu | Ý nghĩa cần giữ |
| --- | --- |
| Ngày sinh | Một ngày theo lịch, không phải một thời điểm lúc nửa đêm |
| Giờ mở cửa 08:30 | Giờ địa phương trong ngày, có ngữ cảnh cửa hàng |
| Lịch hẹn 09:00 tại một vùng | Ngày–giờ địa phương kèm quy tắc vùng phù hợp |
| Thời điểm giao dịch đã xảy ra | Một vị trí xác định trên trục thời gian |
| Dấu thời gian người dùng gửi có +07:00 | Thời điểm và có thể cả offset gốc nếu cần lưu dấu |

Không chọn một kiểu duy nhất cho tất cả chỉ vì nó có tên “date” hoặc “timestamp”. Cần biết thông tin nào bắt buộc được giữ khi chuyển qua cơ sở dữ liệu.

## 3. Các kiểu java.time và thông tin chúng mang theo

| Kiểu Java | Chứa thông tin gì? | Không tự chứa điều gì? |
| --- | --- | --- |
| `LocalDate` | Năm, tháng, ngày | Giờ, offset, zone id |
| `LocalTime` | Giờ trong ngày và phần lẻ giây | Ngày, offset, zone id |
| `LocalDateTime` | Ngày và giờ địa phương | Offset, zone id, một instant duy nhất |
| `Instant` | Một thời điểm trên trục thời gian | Tên vùng hoặc giờ địa phương gốc |
| `OffsetTime` | Giờ trong ngày kèm offset | Ngày và tên vùng |
| `OffsetDateTime` | Ngày–giờ kèm offset, xác định được instant | Tên vùng có bộ quy tắc chuyển giờ |
| `ZonedDateTime` | Ngày–giờ, zone id và offset được giải quyết theo quy tắc vùng | Một hợp đồng lưu trữ SQL tự động giữ mọi thành phần |

### 3.1. Cùng instant có thể có biểu diễn địa phương khác nhau

```java
java.time.OffsetDateTime local = java.time.OffsetDateTime.parse(
    "2026-01-15T09:30:00+07:00"
);

java.time.Instant instant = local.toInstant();
```

Instant tương ứng là:

```text
2026-01-15T02:30:00Z
```

Hai biểu diễn khác giờ địa phương nhưng cùng thời điểm. Nếu cột chỉ giữ instant, đọc lại với offset khác vẫn có thể đáp ứng hợp đồng.

Nếu yêu cầu là giữ chính xác offset người dùng đã gửi, chỉ kiểm tra cùng instant chưa đủ.

### 3.2. Offset không phải zone id

`+07:00` là một độ lệch tại một giá trị thời gian. `Asia/Ho_Chi_Minh` là một mã vùng với bộ quy tắc theo thời gian.

Chỉ lưu offset không tự giữ được quy tắc của một vùng cho lịch hẹn tương lai hoặc cho dữ liệu lịch sử. Nếu nghiệp vụ cần tên vùng, hãy có nơi lưu và sử dụng nó rõ ràng.

## 4. Các nhóm kiểu JDBC cần đối chiếu

Những cặp khái niệm thường gặp:

| Java theo hợp đồng | Nhóm JDBC phù hợp để xem xét | Kiểu lưu trữ cần kiểm tra |
| --- | --- | --- |
| `LocalDate` | `DATE` | Cột thật sự có nghĩa ngày theo lịch |
| `LocalTime` | `TIME` | Giờ không offset, precision |
| `LocalDateTime` | `TIMESTAMP` | Timestamp không mang offset theo hợp đồng DB |
| `OffsetTime` | `TIME_WITH_TIMEZONE` khi được hỗ trợ | Driver và ngữ nghĩa DB tương ứng |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` khi được hỗ trợ | Cột có ngữ nghĩa thời điểm/offset cụ thể |
| `Instant` | Tùy chiến lược và handler được chọn | Cột lưu instant, timestamp theo quy ước hoặc biểu diễn khác |
| `ZonedDateTime` | Cần chiến lược rõ | Có giữ zone id riêng hay chỉ giữ instant? |

JDBC có các tên kiểu chuẩn, nhưng khả năng `setObject`/`getObject` với các lớp ngày giờ còn phụ thuộc driver và cách MyBatis/TypeHandler đang sử dụng chúng.

MyBatis có hỗ trợ các kiểu ngày giờ Java thông dụng thông qua những handler tương ứng. Không vì vậy mà mọi kiểu cột thời gian của nhà cung cấp đều tự có cùng hợp đồng hoặc giữ được mọi thông tin Java đang mang.

`jdbcType` trong Mapper là thông tin phục vụ truy cập JDBC. Nó không sửa DDL, không thêm múi giờ bị thiếu và không biến một cột không offset thành một cột bảo toàn zone id.

## 5. Tên kiểu vật lý không đủ để suy ra ý nghĩa

Một số khác biệt cần nhớ khi chuyển môi trường:

| Hệ quản trị/kiểu | Điểm cần đối chiếu |
| --- | --- |
| PostgreSQL `timestamp without time zone` | Biểu diễn ngày–giờ không kèm thông tin múi giờ |
| PostgreSQL `timestamp with time zone` | Giữ thời điểm; không bảo toàn tên vùng hay offset đầu vào như dữ liệu gốc riêng |
| MySQL `DATETIME` và `TIMESTAMP` | Có khác biệt về ngữ nghĩa lưu/chuyển đổi theo cấu hình múi giờ và giới hạn kiểu |
| Oracle `DATE` | Có cả thành phần giờ, không chỉ một ngày như cách hiểu đơn giản từ tên DATE |
| SQL Server `timestamp` | Là kiểu liên quan rowversion, không phải cột ngày giờ |

Bảng này nhằm làm rõ việc phải đọc đúng schema và hành vi của hệ quản trị. Khi chuyển DB, không chỉ đổi tên JdbcType cho đến khi truy vấn hết exception.

Với PostgreSQL, một `OffsetDateTime` đầu vào có `+07:00` có thể được đọc lại ở offset khác qua driver trong khi vẫn giữ cùng instant. Nếu ứng dụng cần offset gốc hoặc zone id, phải thiết kế thêm dữ liệu tương ứng.

## 6. Ví dụ hoàn chỉnh với ba loại ý nghĩa khác nhau

### 6.1. Schema PostgreSQL

```sql
CREATE TABLE temporal_record (
    id BIGINT PRIMARY KEY,
    business_date DATE NOT NULL,
    local_start TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
    zone_id VARCHAR(64)
);
```

Hợp đồng ví dụ:

```text
business_date: ngày nghiệp vụ theo lịch đã chọn.
local_start: ngày–giờ địa phương cần giữ nguyên các trường ngày/giờ.
occurred_at: thời điểm đã xảy ra, cần giữ instant.
zone_id: tên vùng nếu quy trình nghiệp vụ cần lưu riêng.
```

Những cột này minh họa ba hợp đồng, không bắt buộc mọi bảng phải lưu cả ba dạng cùng lúc. Nếu chúng biểu diễn cùng một sự kiện theo nhiều dạng, ứng dụng cần quy tắc nhất quán giữa các cột, tránh tạo nhiều nguồn chân lý có thể mâu thuẫn.

### 6.2. JavaBean ở lớp truy cập dữ liệu

```java
package com.example.time;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

public class TemporalRecord {
    private Long id;
    private LocalDate businessDate;
    private LocalDateTime localStart;
    private OffsetDateTime occurredAt;
    private String zoneId;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public LocalDate getBusinessDate() { return businessDate; }
    public void setBusinessDate(LocalDate businessDate) {
        this.businessDate = businessDate;
    }

    public LocalDateTime getLocalStart() { return localStart; }
    public void setLocalStart(LocalDateTime localStart) {
        this.localStart = localStart;
    }

    public OffsetDateTime getOccurredAt() { return occurredAt; }
    public void setOccurredAt(OffsetDateTime occurredAt) {
        this.occurredAt = occurredAt;
    }

    public String getZoneId() { return zoneId; }
    public void setZoneId(String zoneId) { this.zoneId = zoneId; }
}
```

Lớp này dùng `OffsetDateTime` ở ranh giới JDBC cho cột PostgreSQL có múi giờ. Nếu mô hình nghiệp vụ chỉ cần Instant, có thể chuyển rõ ràng bằng `getOccurredAt().toInstant()` ở ranh giới phù hợp, hoặc chọn handler/kiểu trực tiếp có hợp đồng tương ứng.

Không ép mọi lớp của hệ thống phải dùng cùng kiểu chỉ vì lớp truy cập dữ liệu đang chọn một biểu diễn phù hợp với driver.

### 6.3. Mapper interface

```java
package com.example.time;

import org.apache.ibatis.annotations.Param;

public interface TemporalMapper {
    int insert(TemporalRecord record);

    TemporalRecord findById(@Param("id") Long id);
}
```

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.time.TemporalMapper">

    <resultMap id="temporalRecordMap"
               type="com.example.time.TemporalRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="businessDate"
                column="business_date"
                javaType="java.time.LocalDate"
                jdbcType="DATE" />
        <result property="localStart"
                column="local_start"
                javaType="java.time.LocalDateTime"
                jdbcType="TIMESTAMP" />
        <result property="occurredAt"
                column="occurred_at"
                javaType="java.time.OffsetDateTime"
                jdbcType="TIMESTAMP_WITH_TIMEZONE" />
        <result property="zoneId" column="zone_id" />
    </resultMap>

    <insert id="insert">
        INSERT INTO temporal_record (
            id,
            business_date,
            local_start,
            occurred_at,
            zone_id
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{businessDate,jdbcType=DATE},
            #{localStart,jdbcType=TIMESTAMP},
            #{occurredAt,jdbcType=TIMESTAMP_WITH_TIMEZONE},
            #{zoneId,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="temporalRecordMap">
        SELECT
            id,
            business_date,
            local_start,
            occurred_at,
            zone_id
        FROM temporal_record
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

Ví dụ cần driver PostgreSQL hỗ trợ các cách truy cập kiểu tương ứng và cấu hình MyBatis có những handler phù hợp. Chọn `TIMESTAMP_WITH_TIMEZONE` trong XML không thay thế yêu cầu đó.

Id được phía gọi cung cấp; bài không cấu hình khóa sinh. Các thuộc tính NOT NULL phải được lớp gọi kiểm tra trước khi ghi.

## 7. Kiểm chứng đúng thứ cần được bảo toàn

Chuẩn bị một giá trị có offset không phải UTC:

```java
TemporalRecord input = new TemporalRecord();
input.setId(10L);
input.setBusinessDate(java.time.LocalDate.of(2026, 1, 15));
input.setLocalStart(
    java.time.LocalDateTime.of(2026, 1, 15, 9, 30, 0, 123456000)
);
input.setOccurredAt(
    java.time.OffsetDateTime.parse("2026-01-15T09:30:00.123456+07:00")
);
input.setZoneId("Asia/Ho_Chi_Minh");
```

Sau thao tác ghi thành công, đọc lại qua Mapper thật trong vòng đời session/giao dịch phù hợp:

```java
TemporalRecord actual = mapper.findById(input.getId());

assertNotNull(actual);
assertEquals(input.getBusinessDate(), actual.getBusinessDate());
assertEquals(input.getLocalStart(), actual.getLocalStart());
assertEquals(
    input.getOccurredAt().toInstant(),
    actual.getOccurredAt().toInstant()
);
assertEquals("Asia/Ho_Chi_Minh", actual.getZoneId());
```

Các hàm assert thuộc framework kiểm thử, giả định schema/fixture đã được chuẩn bị. Để xác nhận thực sự qua khâu đọc JDBC, tránh chỉ nhìn lại đối tượng input hoặc kết quả được cache ngoài ý định của ca thử.

Các phép kiểm tra có ý nghĩa riêng:

- Ngày nghiệp vụ giữ đúng ngày.
- Ngày–giờ địa phương giữ đúng các trường địa phương ở precision được hỗ trợ.
- Thời điểm xảy ra giữ đúng instant, không bắt buộc giữ nguyên offset ở lớp lưu trữ đã chọn.
- Zone id được giữ vì có cột riêng, không phải vì timestamptz tự nhớ nó.

Nếu hợp đồng cần offset gốc, hãy lưu và kiểm tra riêng offset đó. Zone id không nhất thiết thay thế được dấu offset chính xác mà một nguồn ngoài đã cung cấp.

## 8. Precision: Java và cột DB có thể giữ số chữ số khác nhau

Java hỗ trợ phần lẻ giây tới nanosecond. Cột mẫu `TIMESTAMP(6)` chỉ khai báo sáu chữ số phần lẻ, nên giá trị thử `123456000` nanosecond phù hợp với precision này.

Nếu ghi một giá trị có phần lẻ chi tiết hơn:

```text
09:30:00.123456789
```

hệ thống cần quyết định có chấp nhận làm tròn, chuẩn hóa, từ chối hoặc dùng cột có khả năng khác. Hành vi thật phụ thuộc cơ sở dữ liệu/driver, và có thể không chỉ là bỏ phần đuôi một cách đơn giản.

Không dùng một khoảng sai số quá rộng trong mọi assertion chỉ để test vượt qua. Điều đó có thể che một lỗi lệch cả giây hoặc sai múi giờ. Chọn độ chính xác hợp đồng, chuẩn hóa có chủ đích và kiểm tra đúng phần được giữ.

Với các phép so sánh thời gian ở biên truy vấn, một lần làm tròn còn có thể đẩy giá trị sang biên khác. Kiểm thử nên có dữ liệu sát biên theo precision thực tế.

## 9. Múi giờ có thể tham gia ở nhiều lớp

Có những lớp cấu hình khác nhau:

```text
Mô hình nghiệp vụ và ZoneId được chọn
    → quá trình chuyển đổi Java
    → TypeHandler / lời gọi JDBC
    → driver và kết nối
    → múi giờ session DB nếu kiểu/phép tính có dùng
    → cách trả và hiển thị kết quả
```

Không phải mọi phép truy cập đều sử dụng tất cả các lớp trên. Cần xác định kiểu cột và cách driver/handler đang thực hiện chuyển đổi.

Một cấu hình timezone cho JSON không tự thay đổi kiểu cột hoặc hợp đồng JDBC. Tương tự, đổi timezone mặc định của JVM không tự sửa dữ liệu cũ đã được ghi theo một giả định sai.

Ưu tiên chỉ rõ ZoneId khi nghiệp vụ cần chuyển từ local time sang instant:

```java
java.time.ZoneId zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");
java.time.Instant instant = localStart.atZone(zone).toInstant();
```

`localStart` ở đây là một `LocalDateTime` đã được xác nhận thuộc vùng đó. Không lấy zone của máy chạy chỉ vì đó là giá trị dễ truy cập nếu nghiệp vụ thực sự dùng vùng của khách hàng hoặc địa điểm.

## 10. Lịch hẹn và những giờ địa phương có thể mơ hồ

Ở những vùng có thay đổi quy tắc giờ, một LocalDateTime có thể:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Có một offset hợp lệ | Xác định được theo quy tắc vùng tại đó |
| Không có offset hợp lệ | Nằm trong khoảng giờ bị bỏ qua |
| Có hai offset hợp lệ | Một giờ địa phương xuất hiện hai lần |

Có thể quan sát:

```java
java.util.List<java.time.ZoneOffset> validOffsets =
    zone.getRules().getValidOffsets(localStart);
```

Ứng dụng cần chính sách cho trường hợp không có hoặc có hai offset: từ chối, yêu cầu chọn thêm, hoặc điều chỉnh theo quy tắc nghiệp vụ. Không coi một phép `atZone` với hành vi mặc định là quyết định nghiệp vụ luôn đúng cho lịch hẹn.

Nếu lưu lịch lặp “09:00 tại một vùng”, một offset cố định có thể không đủ để tạo những lần xảy ra tương lai. Ngược lại, một sự kiện đã xảy ra thường cần giữ instant ổn định hơn việc tái suy ra nó từ local time và bộ quy tắc vùng có thể được cập nhật.

Thiết kế lưu trữ nên phản ánh đó là lịch địa phương cần được giải quyết hay một thời điểm đã được xác định.

## 11. Truy vấn “trong một ngày” bằng khoảng rõ ràng

Yêu cầu “các sự kiện ngày 15 theo vùng của cửa hàng” không nhất thiết tương đương với một ngày UTC.

Cần tạo hai biên theo ngày và vùng nghiệp vụ:

```java
java.time.LocalDate day = java.time.LocalDate.of(2026, 1, 15);
java.time.ZoneId zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");

java.time.OffsetDateTime fromInclusive =
    day.atStartOfDay(zone).toOffsetDateTime();

java.time.OffsetDateTime toExclusive =
    day.plusDays(1).atStartOfDay(zone).toOffsetDateTime();
```

Với những vùng có chuyển giờ, một ngày theo lịch không luôn tương ứng đúng 24 giờ trên trục thời gian. Tính đầu ngày kế tiếp theo vùng thường thể hiện đúng ý nghĩa hơn việc chỉ cộng một khoảng 24 giờ vào instant đầu ngày.

Một phương thức Mapper mở rộng:

```java
java.util.List<TemporalRecord> findOccurredInRange(
    @org.apache.ibatis.annotations.Param("fromInclusive")
    java.time.OffsetDateTime fromInclusive,

    @org.apache.ibatis.annotations.Param("toExclusive")
    java.time.OffsetDateTime toExclusive
);
```

Statement tương ứng, dùng lại resultMap của ví dụ:

```xml
<select id="findOccurredInRange" resultMap="temporalRecordMap">
    SELECT
        id,
        business_date,
        local_start,
        occurred_at,
        zone_id
    FROM temporal_record
    WHERE occurred_at &gt;= #{fromInclusive,jdbcType=TIMESTAMP_WITH_TIMEZONE}
      AND occurred_at &lt; #{toExclusive,jdbcType=TIMESTAMP_WITH_TIMEZONE}
    ORDER BY occurred_at, id
</select>
```

Đầu bao gồm, cuối không bao gồm giúp những khoảng liên tiếp không cùng lấy một giá trị ở biên. Tránh tự dựng “cuối ngày 23:59:59.999...” vì độ chính xác có thể khác giữa Java và DB.

Nếu truy vấn một cột DATE chứa ngày nghiệp vụ đã xác định, so sánh trực tiếp LocalDate với cột đó có thể là hợp đồng đơn giản hơn. Chọn theo ý nghĩa cột, không áp dụng khoảng instant cho mọi loại ngày giờ.

## 12. Kiểu cũ, epoch và chuỗi không loại bỏ nhu cầu hợp đồng

### 12.1. Các lớp ngày giờ cũ

`java.util.Date` biểu diễn thời gian dựa trên epoch tới độ chính xác millisecond, không lưu một zone id riêng của sự kiện. `java.sql.Date`, `Time`, `Timestamp` là các kiểu JDBC cũ với vai trò khác nhau; `Timestamp` còn có xử lý phần lẻ giây.

Không dựa vào tên lớp hoặc quan hệ kế thừa để coi tất cả đều có cùng hợp đồng nghiệp vụ. Khi chuyển sang `java.time`, cần xác nhận thông tin đã có và thông tin chưa từng được lưu, không chỉ đổi kiểu field.

### 12.2. BIGINT epoch

Lưu epoch vào BIGINT cần công bố đơn vị:

```text
epoch second
epoch millisecond
một biểu diễn khác theo hợp đồng riêng
```

Cùng một số nhưng đọc sai đơn vị tạo thời gian sai rất lớn. Chuyển `Instant` sang millisecond còn có thể làm mất phần nhỏ hơn millisecond.

Tên như `occurred_at_epoch_ms` giúp thể hiện đơn vị hơn một tên quá tổng quát, nhưng vẫn cần kiểm tra miền giá trị và logic chuyển đổi.

### 12.3. Chuỗi ISO

Chuỗi có thể giữ một biểu diễn đầy đủ nếu có format và validation rõ. Tuy nhiên, nó không tự cung cấp hành vi kiểu thời gian của DB, và sắp xếp chuỗi có nhiều offset/format không mặc nhiên tương đương sắp theo instant.

Nếu chọn chuỗi vì một yêu cầu cụ thể, phải xác định format, offset/zone, precision, null và cách so sánh. Không chuyển mọi thời gian sang String chỉ để tránh một lỗi TypeHandler chưa được hiểu.

## 13. Null và nguồn tạo thời gian

### 13.1. Null có ý nghĩa riêng

Một cột `completed_at` nullable có thể biểu diễn chưa hoàn tất. Không tự thay bằng epoch, thời điểm hiện tại hoặc một ngày giả chỉ để tránh null.

Khi ghi null, khai báo JdbcType phù hợp ở placeholder có thể cần thiết cho driver:

```xml
#{completedAt,jdbcType=TIMESTAMP_WITH_TIMEZONE}
```

Ví dụ giả định cột và kiểu Java tương ứng được hỗ trợ. Việc chọn kiểu null không thay đổi ý nghĩa nghiệp vụ hoặc ràng buộc schema.

### 13.2. Java now và thời gian DB không phải cùng một phép đo

`Instant.now()`, một cột DEFAULT và một biểu thức thời gian phía DB có thể dùng nguồn đồng hồ và thời điểm đánh giá khác nhau. Một số biểu thức còn có ngữ nghĩa gắn với transaction hoặc statement theo hệ quản trị.

Không ghi ở DB rồi kiểm tra bằng một lần gọi now mới và kỳ vọng bằng nhau tuyệt đối. Nếu thời gian do ứng dụng cung cấp, giữ giá trị đầu vào để so sánh theo precision. Nếu DB tạo giá trị, kiểm tra theo hợp đồng nguồn tạo và khoảng mong đợi phù hợp.

Dùng `Clock` được truyền vào giúp kiểm soát thời gian ở lớp Java khi kiểm thử, nhưng không tự kiểm soát đồng hồ của cơ sở dữ liệu.

## 14. Ma trận kiểm thử ngày giờ

Đây là các hướng kiểm thử tích hợp trong ứng dụng, không phải một cam kết rằng mọi DB đều hỗ trợ cùng cách ánh xạ.

| Ca | Điều cần xác nhận |
| --- | --- |
| LocalDate thông thường, cuối tháng, năm nhuận | Giữ đúng ngày theo lịch |
| LocalDateTime không có phần lẻ | Không tự thêm chuyển vùng ngoài hợp đồng |
| Có phần lẻ đúng precision | Giữ được giá trị đã công bố |
| Phần lẻ vượt precision | Chính sách chuẩn hóa/làm tròn/từ chối rõ ràng |
| OffsetDateTime khác UTC | Cùng instant sau đọc lại nếu đó là hợp đồng cột |
| Cần offset gốc hoặc zone id | Thông tin đó thật sự được lưu và kiểm tra riêng |
| Null ở cột tùy chọn | Giữ đúng trạng thái chưa có thời gian |
| Truy vấn khoảng | Bao gồm biên đầu, loại biên cuối |
| Ngày theo vùng có chuyển giờ | Hai biên phản ánh đúng ngày nghiệp vụ |
| Môi trường khác timezone | Hành vi đúng theo hợp đồng, không phụ thuộc ngầm vào máy |
| Driver/DB khác | Cách chuyển kiểu và precision được xác nhận riêng |

Kiểm thử theo timezone cần kiểm soát các lớp cấu hình liên quan. Không đổi timezone toàn JVM giữa những ca chạy song song mà không cô lập, vì đó là trạng thái dùng chung và có thể làm ca khác bị nhiễu.

Mock Mapper không xác nhận hành vi JDBC hoặc kiểu lưu trữ. Cần ít nhất những ca đi qua đúng hệ quản trị/driver tương thích với nơi triển khai.

## 15. Quy trình chẩn đoán khi ngày giờ đọc lại khác mong đợi

1. Ghi rõ yêu cầu: giữ local fields, instant, offset gốc hay zone id.
2. Xác định kiểu Java thực tế, gồm cả phần lẻ giây.
3. Kiểm tra DDL cột thật và precision, không chỉ tên thuộc tính Java.
4. Xem TypeHandler, JdbcType và lời gọi driver được dùng.
5. Xác định nơi có chuyển zone/offset, gồm cả Java, session DB và lớp hiển thị.
6. So sánh đúng đại lượng: local equality hay cùng instant.
7. Thử một giá trị cố định có offset khác UTC và phần lẻ rõ ràng.
8. Kiểm tra truy vấn, CAST hoặc hàm thời gian có thay đổi ý nghĩa/kiểu không.

Các dấu hiệu thường gặp:

| Hiện tượng | Điểm cần xem |
| --- | --- |
| Giờ đổi nhưng instant giống nhau | Cách biểu diễn offset/zone có thể đã đổi đúng hợp đồng |
| LocalDate bị lệch một ngày | Đã đi qua chuyển instant/zone ngoài ý nghĩa ngày theo lịch |
| Mất offset gốc | Kiểu lưu chỉ giữ instant hoặc handler không bảo toàn offset |
| Mất zone id | Chưa có chiến lược lưu vùng riêng |
| Khác phần lẻ giây | Precision của cột/driver và quy tắc làm tròn |
| Chỉ lỗi khi chạy trên máy khác | Có phụ thuộc timezone mặc định chưa được công bố |
| Thiếu dữ liệu cuối ngày | Biên truy vấn dựng theo độ chính xác hoặc vùng không đúng |
| SQL nhận kiểu không phù hợp | Driver/handler/cột không cùng hợp đồng |

Không thêm hoặc trừ cố định vài giờ cho tới khi kết quả trông đúng. Cách đó dễ làm sai các giá trị khác và không giải thích được nơi chuyển đổi thực sự xảy ra.

## 16. Bài tập thực hành

### Bài tập 1: chọn đúng kiểu

Thiết kế kiểu Java và cột cho ngày sinh, giờ mở cửa, lịch hẹn theo vùng và thời điểm thanh toán đã xảy ra. Chỉ ra thông tin nào cần giữ riêng nếu có zone id hoặc offset gốc.

### Bài tập 2: kiểm tra cùng instant

Ghi một OffsetDateTime có +07:00 vào cột PostgreSQL timestamp with time zone. Đọc lại và phân biệt phép kiểm tra cùng instant với phép kiểm tra giữ nguyên offset đầu vào.

### Bài tập 3: precision

Với cột TIMESTAMP(6), chuẩn bị một giá trị có sáu chữ số phần lẻ và một giá trị có chín chữ số. Định nghĩa chính sách ứng dụng và các kỳ vọng thay vì mặc nhiên yêu cầu cả hai round-trip giống hệt.

### Bài tập 4: ngày theo vùng

Từ một LocalDate và ZoneId, tạo khoảng [đầu ngày, đầu ngày kế tiếp). Viết truy vấn MyBatis và dữ liệu đúng tại hai biên để kiểm tra cách bao gồm/loại trừ.

### Bài tập 5: dữ liệu cũ không rõ quy ước

Một cột không offset chứa local datetime nhưng không ai biết nó được ghi theo vùng nào. Hãy xác định những bằng chứng cần tìm trước migration và giải thích vì sao không thể suy ra một instant duy nhất chỉ từ các trường ngày/giờ đó.

## 17. Ghi nhớ

Ánh xạ ngày giờ đúng bắt đầu từ ý nghĩa cần giữ: ngày theo lịch, giờ địa phương, instant, offset hay zone id. Kiểu Java, JDBC và cột DB phải cùng đáp ứng hợp đồng đó, gồm cả precision và null.

Kiểm tra đúng đại lượng sau ghi–đọc lại và dùng khoảng thời gian theo vùng nghiệp vụ khi truy vấn. Một TypeHandler chuyển đổi được dữ liệu là điều kiện cần; tính nhất quán về ý nghĩa thời gian mới xác định dữ liệu đã được giữ đúng hay chưa.