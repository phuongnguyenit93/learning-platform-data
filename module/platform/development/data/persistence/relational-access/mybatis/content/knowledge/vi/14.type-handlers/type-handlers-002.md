# Các kiểu Java và JDBC cần đối chiếu

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về đối tượng Java. Một giá trị đi từ Java xuống cơ sở dữ liệu hoặc đi theo chiều ngược lại sẽ qua JDBC driver. Vì vậy, việc chọn đúng tên cột chưa đủ: kiểu Java, kiểu JDBC và kiểu cột vật lý phải cùng biểu diễn được giá trị và ý nghĩa mà ứng dụng cần.

Bài học thuộc chương **TypeHandler**, tập trung vào những nhóm kiểu cần đối chiếu trước khi viết hoặc lựa chọn bộ chuyển đổi. Nội dung kết nối Mapper, placeholder, resultMap, giá trị null và kiểm thử tích hợp; các nguyên tắc này vẫn cần được giữ khi dùng SqlSession trực tiếp hoặc tích hợp Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt kiểu Java, `JdbcType` và kiểu cột của hệ quản trị.
- Nhận diện những cặp kiểu thường dùng và những giới hạn cần kiểm tra.
- Giải thích vai trò của TypeHandler khi ghi tham số và đọc kết quả.
- Xử lý null mà không nhầm với 0, false hoặc giá trị mặc định.
- Đánh giá độ chính xác số, thời gian, chuỗi, boolean và dữ liệu nhị phân.
- Thiết kế kiểm thử ghi–đọc lại với các giá trị biên phù hợp.

## 2. Có ba lớp kiểu cần giữ nhất quán

Xét một thuộc tính tiền:

```text
Java:        BigDecimal
JDBC:        DECIMAL hoặc NUMERIC theo hợp đồng truy cập
Cơ sở dữ liệu: DECIMAL(12, 2)
```

Ba lớp có vai trò khác nhau:

| Lớp | Ví dụ | Định nghĩa điều gì? |
| --- | --- | --- |
| Kiểu Java | `Long`, `BigDecimal`, `LocalDate` | Cách biểu diễn và xử lý giá trị trong ứng dụng |
| Kiểu JDBC | `BIGINT`, `DECIMAL`, `DATE` | Hợp đồng kiểu ở ranh giới Java–driver |
| Kiểu cột DB | `BIGINT`, `DECIMAL(12,2)`, kiểu đặc thù | Miền dữ liệu, precision, scale và cách lưu theo hệ quản trị |

Tên kiểu có thể giống nhau nhưng không có nghĩa mọi thuộc tính của cột đã được khai báo ở JDBC. Ví dụ `JdbcType.DECIMAL` không chứa precision 12 hoặc scale 2 của schema.

Trong XML MyBatis, viết:

```xml
#{amount,jdbcType=DECIMAL}
```

không phải:

```xml
#{amount,jdbcType=DECIMAL(12,2)}
```

`jdbcType` dùng tên trong tập `JdbcType` của MyBatis. Precision/scale thuộc schema và quy tắc dữ liệu của ứng dụng, không phải một tên enum JDBC có tham số.

## 3. TypeHandler đứng ở hai chiều chuyển đổi

```text
Ghi:
    Thuộc tính Java
        → TypeHandler
        → PreparedStatement / JDBC
        → cột cơ sở dữ liệu

Đọc:
    Cột trong ResultSet
        → JDBC / TypeHandler
        → thuộc tính Java
```

MyBatis có các TypeHandler cho nhiều kiểu thông dụng. Với một JavaBean có kiểu thuộc tính rõ và các kiểu JDBC được hỗ trợ, thường không cần tự viết handler cho mọi cột.

Những thông tin có thể tham gia việc chọn/xử lý handler gồm kiểu Java, kiểu JDBC được khai báo hoặc nhận diện, cấu hình đăng ký và handler chỉ định trực tiếp tại ánh xạ.

Không nên suy luận rằng chỉ cần Java cho phép ép kiểu thì MyBatis/driver sẽ thực hiện đúng theo mong muốn. Một chuyển đổi có thể bị từ chối, làm mất độ chính xác hoặc thay đổi ý nghĩa dù truy vấn vẫn chạy.

## 4. Bảng đối chiếu các nhóm kiểu thường gặp

Bảng sau là định hướng thiết kế, không phải lời hứa rằng mọi hệ quản trị và driver có cách chuyển đổi giống nhau.

| Kiểu Java | Nhóm kiểu JDBC thường tương ứng | Những điểm cần đối chiếu |
| --- | --- | --- |
| `String` | `VARCHAR`, `CHAR`, các kiểu văn bản | Độ dài, Unicode, padding, collation |
| `Integer` / `int` | `INTEGER` | Miền số, null với primitive |
| `Long` / `long` | `BIGINT` | Miền số, khóa lớn hơn phạm vi int |
| `Short` / `short` | `SMALLINT` | Giới hạn giá trị và chuyển kiểu |
| `Byte` / `byte` | `TINYINT` khi driver/schema phù hợp | Signed/unsigned và ý nghĩa cột theo DB |
| `BigDecimal` | `DECIMAL`, `NUMERIC` | Precision, scale, quy tắc làm tròn |
| `Float`, `Double` | `REAL`, `FLOAT`, `DOUBLE` theo hệ kiểu hỗ trợ | Số gần đúng, không mặc nhiên tương đương số tiền |
| `Boolean` / `boolean` | `BOOLEAN`, `BIT` hoặc cách biểu diễn khác | Quy tắc true/false, null, nhiều bit hay một cờ |
| `LocalDate` | `DATE` | Chỉ ngày, không mang giờ hoặc múi giờ |
| `LocalTime` | `TIME` | Giờ trong ngày, độ chính xác phần lẻ |
| `LocalDateTime` | `TIMESTAMP` không mang offset theo hợp đồng phù hợp | Không tự đại diện một thời điểm toàn cầu |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` hoặc cơ chế driver tương ứng | Khả năng JDBC và ý nghĩa lưu/trả offset của DB |
| `java.sql.Date` | `DATE` | Kiểu JDBC cũ chỉ nên dùng đúng mục đích |
| `java.sql.Time` | `TIME` | Kiểu JDBC cũ cho giờ |
| `java.sql.Timestamp` | `TIMESTAMP` | Phần lẻ giây và tương tác quy ước thời gian |
| `byte[]` | `BINARY`, `VARBINARY`, `BLOB` theo handler | Kích thước, bộ nhớ, cách driver đọc dữ liệu |
| Enum | Thường là chuỗi hoặc số theo handler đã chọn | Hợp đồng lưu tên, mã hoặc thứ tự |

`java.util.Date` cũng có thể được xử lý với các handler ngày/giờ phù hợp, nhưng bản thân nó không công bố rõ hợp đồng “ngày”, “giờ địa phương” hay “thời điểm lưu theo quy ước nào” chỉ bằng tên lớp. Với mã mới, các kiểu `java.time` phù hợp mục đích thường giúp diễn đạt ý nghĩa rõ hơn; vẫn cần đối chiếu handler và driver thực tế.

## 5. Kiểu số nguyên: chú ý miền giá trị và null

### 5.1. BIGINT không nên mặc định nhận bằng Integer

Một khóa có giá trị:

```text
3,000,000,000
```

vượt phạm vi của `Integer`, trong khi `Long` biểu diễn được. Một ca thử chỉ dùng id từ 1 đến 100 có thể không làm lộ lỗi chọn kiểu quá hẹp.

Nếu schema có số nguyên không dấu hoặc kiểu số có miền lớn hơn Java primitive tương ứng, cần xem xét đầy đủ giới hạn. Tên cột giống `BIGINT` chưa bảo đảm mọi giá trị mà DB cho phép đều nằm trong miền `Long` có dấu.

### 5.2. Primitive không biểu diễn SQL NULL

```java
private int retryCount;
```

có giá trị ban đầu 0. Nếu kết quả có thể null, `Integer` giúp biểu diễn được trạng thái đó:

```java
private Integer retryCount;
```

Không mặc định một thuộc tính primitive bằng 0 chứng minh cơ sở dữ liệu thật sự trả 0. Nó còn có thể là giá trị khởi tạo hoặc hậu quả một trường không được điền.

Lựa chọn wrapper không thay cho ràng buộc NOT NULL. Một field `Long` có thể null trong Java dù schema cấm; validation cần giữ hợp đồng trước khi ghi.

## 6. DECIMAL/NUMERIC và BigDecimal

### 6.1. Precision và scale thuộc hợp đồng dữ liệu

Với:

```sql
amount DECIMAL(12, 2)
```

schema quy định tối đa 12 chữ số tổng cộng, trong đó 2 chữ số sau dấu thập phân. Theo dạng thập phân này, phần nguyên có tối đa 10 chữ số.

Các giá trị để kiểm tra:

```text
0.00
1234.56
9999999999.99
10000000000.00  ← vượt số chữ số phần nguyên của ví dụ
1.234          ← nhiều chữ số phần lẻ hơn scale dự kiến
```

Cách DB làm tròn hoặc từ chối một giá trị không phù hợp còn phụ thuộc hệ quản trị và cấu hình. Không dựa vào việc driver sẽ âm thầm làm đúng quy tắc nghiệp vụ.

### 6.2. Không tạo BigDecimal từ double cho dữ liệu tiền có yêu cầu chính xác

Nên chuẩn bị giá trị thập phân từ chuỗi hoặc nguồn thập phân phù hợp:

```java
BigDecimal amount = new BigDecimal("1234.56");
```

Việc đưa dữ liệu qua `double` có thể mang theo sai số biểu diễn nhị phân trước khi TypeHandler nhận giá trị. Khai báo `jdbcType=DECIMAL` không phục hồi một giá trị đã bị làm mất ý nghĩa từ bước trước.

### 6.3. Quy tắc làm tròn cần rõ ràng

Nếu nghiệp vụ yêu cầu tối đa hai chữ số thập phân và không chấp nhận làm tròn ngầm, một bước kiểm tra có thể là:

```java
BigDecimal normalized = amount.setScale(
    2,
    java.math.RoundingMode.UNNECESSARY
);

if (normalized.precision() > 12) {
    throw new IllegalArgumentException("Số tiền vượt miền lưu trữ");
}
```

Đoạn này giả định amount không null và chính sách cụ thể của cột trong ví dụ. `UNNECESSARY` yêu cầu không cần làm tròn; nếu số có phần lẻ không thể giữ đúng ở scale 2, thao tác báo lỗi.

Nếu nghiệp vụ cho phép làm tròn, chọn chế độ phù hợp và kiểm tra kết quả trước khi ghi, thay vì để mỗi driver hoặc câu lệnh áp dụng một hành vi khác nhau.

## 7. Chuỗi: kiểu đúng chưa đủ cho hợp đồng văn bản

`String` và `VARCHAR` thường ghép được, nhưng vẫn cần xem:

- Cột cho bao nhiêu ký tự hoặc byte theo quy tắc DB?
- Encoding từ ứng dụng, kết nối và cơ sở dữ liệu có giữ Unicode không?
- CHAR có padding và quy tắc so sánh khác VARCHAR trong môi trường đó không?
- Collation có phân biệt chữ hoa/thường, dấu và những quy tắc ngôn ngữ cần thiết không?
- Chuỗi rỗng và SQL NULL có được xử lý giống nhau ở mọi hệ quản trị không?

Một giá trị tiếng Việt có thể là ca kiểm thử phù hợp để phát hiện vấn đề encoding. Một chuỗi đúng giới hạn và một chuỗi vượt giới hạn giúp kiểm tra schema/validation, thay vì chỉ dùng vài ký tự ASCII ngắn.

Các kiểu `NCHAR`, `NVARCHAR`, `NCLOB` có mục đích liên quan văn bản quốc gia theo JDBC và hệ quản trị. Không thay mọi cột thành NVARCHAR hoặc chọn một handler chỉ theo tên “Unicode” mà chưa xem cách DB/driver biểu diễn chuỗi.

Với văn bản lớn, cần xét handler, kích thước dữ liệu và bộ nhớ. Một DTO danh sách không nên vô tình tải cả cột lớn chỉ vì dùng SELECT *.

## 8. Boolean và các cách lưu cờ

Một cờ có thể được lưu dưới dạng:

```text
BOOLEAN
một bit
số 0/1
ký tự Y/N
chuỗi ACTIVE/INACTIVE theo một mô hình khác
```

Những cách biểu diễn này không phải một hợp đồng giống hệt chỉ vì ứng dụng muốn dùng `Boolean`.

Với BOOLEAN được driver hỗ trợ phù hợp, có thể dùng `Boolean`. Với Y/N hoặc mã đặc thù, cần một ánh xạ/chuyển đổi rõ; một TypeHandler riêng có thể phù hợp nếu quy tắc ổn định và được kiểm tra.

Cần phân biệt:

```text
true  → giá trị đúng
false → giá trị sai
null  → không có giá trị hoặc trạng thái tùy chọn theo mô hình
```

Không biến null thành false nếu nghiệp vụ cần giữ trạng thái chưa xác định. Ngược lại, nếu schema cấm null, lựa chọn wrapper trong Java vẫn cần được kiểm tra trước khi ghi.

Cột BIT nhiều bit cũng không mặc nhiên là một cờ boolean. Phải đối chiếu cả độ rộng và cách driver cung cấp dữ liệu.

## 9. Ngày giờ: đối chiếu cả ý nghĩa, không chỉ kiểu lớp

### 9.1. Ngày và giờ địa phương

`LocalDate` biểu diễn ngày theo lịch, không có giờ hoặc offset. `LocalTime` biểu diễn giờ trong ngày. `LocalDateTime` biểu diễn một ngày–giờ địa phương, không tự chỉ ra múi giờ.

Các kiểu này phù hợp khi đó là đúng ý nghĩa nghiệp vụ, chẳng hạn ngày hạch toán hoặc giờ hẹn địa phương đã có ngữ cảnh riêng.

Không đổi một `LocalDateTime` thành một thời điểm toàn cầu chỉ bằng cách đặt `jdbcType=TIMESTAMP`.

### 9.2. Thời điểm và offset

Với `Instant` hoặc `OffsetDateTime`, cần xác định chiến lược lưu/đọc thời điểm, kiểu cột và handler cụ thể. Tên kiểu vật lý “có múi giờ” ở các DB không tự bảo đảm giữ nguyên offset hoặc tên vùng ban đầu theo cùng cách.

Các câu hỏi cần trả lời:

1. Có cần giữ thời điểm tuyệt đối, giờ địa phương hay cả thông tin vùng ban đầu?
2. Cột DB lưu và trả lại những gì?
3. Driver sử dụng những phép chuyển đổi nào?
4. Múi giờ của kết nối/session hoặc môi trường Java có tham gia không?
5. Độ chính xác phần lẻ giây có bị rút ngắn không?

Một hệ thống có thể lưu thời điểm chuẩn hóa và lưu zone id riêng nếu cần giữ vùng nghiệp vụ. TypeHandler cần thực hiện đúng chiến lược đã chọn, không tự phát minh chính sách đó.

### 9.3. Độ chính xác thời gian

Java có thể giữ phần lẻ giây tới mức nhỏ hơn độ chính xác của một cột TIMESTAMP cụ thể. Khi ghi–đọc lại, nanosecond có thể không còn giống nguyên giá trị nếu cột/driver chỉ giữ ít chữ số hơn.

Cần chọn fixture đúng độ chính xác đã hỗ trợ và có thêm ca vượt độ chính xác để xác nhận chính sách. Một phép so sánh thời gian khác nhau không nhất thiết do sai tên cột; có thể là hợp đồng precision chưa được thống nhất.

## 10. Ví dụ hoàn chỉnh: bản ghi thanh toán có nhiều nhóm kiểu

### 10.1. Schema

DDL sau dùng cú pháp PostgreSQL để minh họa kiểu boolean và timestamp có sáu chữ số phần lẻ:

```sql
CREATE TABLE payment_record (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    business_date DATE NOT NULL,
    recorded_at TIMESTAMP(6) NOT NULL,
    settled BOOLEAN,
    memo VARCHAR(200)
);
```

`business_date` là ngày nghiệp vụ. `recorded_at` trong ví dụ là ngày–giờ địa phương theo hợp đồng đã chọn, không phải một minh họa hoàn chỉnh cho thời điểm toàn cầu.

### 10.2. JavaBean

```java
package com.example.payment;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

public class PaymentRecord {
    private Long id;
    private BigDecimal amount;
    private String currency;
    private LocalDate businessDate;
    private LocalDateTime recordedAt;
    private Boolean settled;
    private String memo;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }

    public String getCurrency() { return currency; }
    public void setCurrency(String currency) { this.currency = currency; }

    public LocalDate getBusinessDate() { return businessDate; }
    public void setBusinessDate(LocalDate businessDate) {
        this.businessDate = businessDate;
    }

    public LocalDateTime getRecordedAt() { return recordedAt; }
    public void setRecordedAt(LocalDateTime recordedAt) {
        this.recordedAt = recordedAt;
    }

    public Boolean getSettled() { return settled; }
    public void setSettled(Boolean settled) { this.settled = settled; }

    public String getMemo() { return memo; }
    public void setMemo(String memo) { this.memo = memo; }
}
```

### 10.3. Mapper interface

```java
package com.example.payment;

import org.apache.ibatis.annotations.Param;

public interface PaymentMapper {
    int insert(PaymentRecord record);

    PaymentRecord findById(@Param("id") Long id);
}
```

Id do phía gọi cung cấp trong ví dụ; bài này không cấu hình sinh khóa.

### 10.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.payment.PaymentMapper">

    <resultMap id="paymentRecordMap"
               type="com.example.payment.PaymentRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="amount"
                column="amount"
                javaType="java.math.BigDecimal"
                jdbcType="DECIMAL" />
        <result property="currency" column="currency" />
        <result property="businessDate"
                column="business_date"
                javaType="java.time.LocalDate"
                jdbcType="DATE" />
        <result property="recordedAt"
                column="recorded_at"
                javaType="java.time.LocalDateTime"
                jdbcType="TIMESTAMP" />
        <result property="settled"
                column="settled"
                javaType="java.lang.Boolean"
                jdbcType="BOOLEAN" />
        <result property="memo" column="memo" />
    </resultMap>

    <insert id="insert">
        INSERT INTO payment_record (
            id,
            amount,
            currency,
            business_date,
            recorded_at,
            settled,
            memo
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{amount,jdbcType=DECIMAL},
            #{currency,jdbcType=VARCHAR},
            #{businessDate,jdbcType=DATE},
            #{recordedAt,jdbcType=TIMESTAMP},
            #{settled,jdbcType=BOOLEAN},
            #{memo,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="paymentRecordMap">
        SELECT
            id,
            amount,
            currency,
            business_date,
            recorded_at,
            settled,
            memo
        FROM payment_record
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

Ví dụ khai báo nhiều kiểu để dễ đối chiếu. Không có nghĩa mọi Mapper phải viết đủ `javaType` và `jdbcType` cho từng field thông thường. Với JavaBean cụ thể, nhiều kiểu Java có thể được suy ra từ thuộc tính.

`javaType`/`jdbcType` trong resultMap là thông tin ánh xạ, không phải phép CAST trong SQL và không thay đổi schema của cột.

## 11. Giá trị null và kiểu JDBC khi ghi

Khi một giá trị khác null, đối tượng Java thường cung cấp thêm thông tin kiểu. Với null, driver vẫn có thể cần biết kiểu SQL đang được đặt null.

Ví dụ:

```xml
#{memo,jdbcType=VARCHAR}
```

công bố rõ kiểu của tham số nullable. Nếu không có `jdbcType` tại chỗ, cách MyBatis chọn kiểu để gọi JDBC với null còn phụ thuộc cấu hình như `jdbcTypeForNull` và cách driver chấp nhận kiểu đó.

Không đổi toàn cục `jdbcTypeForNull` chỉ để sửa một cột mà chưa xem các Mapper khác. Khai báo đúng kiểu nullable tại điểm cần thiết thường làm vấn đề dễ đối chiếu hơn.

Phân biệt ba trường hợp:

| SQL được tạo | Ý nghĩa |
| --- | --- |
| Không có cột đó trong INSERT | DB áp dụng quy tắc cho cột bị bỏ, có thể gồm default |
| Có cột và giá trị liên kết null | Yêu cầu ghi SQL NULL theo hợp đồng |
| UPDATE động bỏ phép gán | Giữ giá trị cũ, không phải ghi NULL |

TypeHandler không tự chọn một trong ba ý nghĩa này. Cấu trúc statement và mô hình đầu vào quyết định.

Khai báo kiểu null đúng cũng không vượt qua ràng buộc NOT NULL. Nếu amount bắt buộc nhưng Java truyền null, driver có thể truyền null hợp lệ về mặt kỹ thuật, còn DB vẫn phải từ chối dữ liệu theo schema.

## 12. Enum, dữ liệu nhị phân và kiểu đặc thù

### 12.1. Enum cần một hợp đồng lưu ổn định

MyBatis có các cách xử lý enum, gồm lưu tên enum hoặc thứ tự theo handler được chọn. Một mã nghiệp vụ riêng như `P`, `S`, `C` có thể cần handler riêng thay vì mặc định coi tên Java là hợp đồng DB.

Các quyết định cần rõ:

- DB lưu `PAID`, mã `P` hay số thứ tự?
- Đổi tên hoặc đổi thứ tự enum có tác động dữ liệu cũ thế nào?
- Mã không nhận diện được sẽ báo lỗi hay có giá trị dự phòng?
- Null được phép không?

Không chọn ordinal chỉ vì đó là một số nhỏ dễ lưu; thay đổi thứ tự khai báo có thể làm ý nghĩa dữ liệu cũ thay đổi nếu hợp đồng dựa vào vị trí.

### 12.2. Nhị phân không phải chuỗi văn bản

`byte[]` cần kiểu cột nhị phân hoặc chiến lược encoding có chủ đích. Không tự chuyển sang String bằng charset mặc định để lưu dữ liệu tùy ý.

Với dữ liệu lớn, cách dùng BLOB/stream và vòng đời tài nguyên cần được thiết kế. Việc ánh xạ thành một mảng byte có thể làm nạp toàn bộ dữ liệu vào bộ nhớ; đây là một phần của hợp đồng truy vấn, không chỉ tên kiểu.

### 12.3. UUID, JSON, ARRAY và kiểu của nhà cung cấp

Những kiểu này cần đối chiếu riêng giữa mô hình Java, kiểu cột, driver và handler. Một cột JSON không mặc nhiên có nghĩa MyBatis sẽ biến mọi Map Java thành JSON đúng schema; một List cũng không tự thành SQL ARRAY chỉ vì cột nhận dữ liệu tập hợp.

Nếu giá trị JDBC đặc thù đi qua dạng Object hoặc lớp của driver, cần làm rõ cách chuyển đổi trước khi đưa vào mô hình nghiệp vụ.

Không dùng `Object` như một cách bỏ qua việc chọn hợp đồng kiểu. Nó có thể làm lỗi xuất hiện muộn hơn ở lớp gọi khi ép kiểu.

## 13. Map kết quả và kiểu do driver cung cấp

Khi dùng:

```java
List<Map<String, Object>> findRows();
```

kiểu `Object` không hứa rằng một cột số luôn là `Long`, `Integer` hay `BigDecimal` theo mong muốn của phía gọi. Kiểu trả về còn liên quan metadata, driver và cách ánh xạ của statement.

Ví dụ ép kiểu trực tiếp:

```java
Long id = (Long) row.get("id");
```

cần dựa trên hợp đồng đã được kiểm chứng, không chỉ tên cột trong SQL.

Một DTO có `Long id` và `BigDecimal amount` giúp công bố kỳ vọng rõ hơn. Nếu dùng Map cho dữ liệu linh hoạt, cần kiểm tra kiểu, khả năng null và quy tắc chuyển đổi ở ranh giới trước khi xử lý nghiệp vụ.

## 14. Kiểm thử ghi–đọc lại theo từng nhóm kiểu

Các đoạn dưới đây là hướng dẫn thực hành, giả định schema, Mapper, driver và framework kiểm thử đã được chuẩn bị.

### 14.1. Một bản ghi có giá trị phân biệt được

```java
PaymentRecord input = new PaymentRecord();
input.setId(3_000_000_000L);
input.setAmount(new java.math.BigDecimal("1234.56"));
input.setCurrency("VND");
input.setBusinessDate(java.time.LocalDate.of(2026, 1, 15));
input.setRecordedAt(
    java.time.LocalDateTime.of(2026, 1, 15, 9, 30, 0, 123456000)
);
input.setSettled(Boolean.FALSE);
input.setMemo("Thanh toán tiếng Việt");

assertEquals(1, mapper.insert(input));

PaymentRecord actual = mapper.findById(input.getId());
assertNotNull(actual);
assertEquals(input.getId(), actual.getId());
assertEquals(0, input.getAmount().compareTo(actual.getAmount()));
assertEquals(input.getCurrency(), actual.getCurrency());
assertEquals(input.getBusinessDate(), actual.getBusinessDate());
assertEquals(input.getRecordedAt(), actual.getRecordedAt());
assertEquals(Boolean.FALSE, actual.getSettled());
assertEquals("Thanh toán tiếng Việt", actual.getMemo());
```

Id vượt phạm vi Integer làm lộ kiểu số quá hẹp. Thời gian có sáu chữ số phần lẻ phù hợp cột mẫu. Boolean false và chuỗi tiếng Việt kiểm tra những trường hợp mà dữ liệu true/ASCII đơn giản chưa làm rõ.

So sánh BigDecimal bằng `compareTo` ở đây xác nhận giá trị số. Nếu scale cũng là yêu cầu của hợp đồng, kiểm tra scale riêng; `equals` của BigDecimal còn xét scale nên không có cùng ý nghĩa với chỉ so sánh giá trị số.

Khi muốn xác nhận thực sự qua bước đọc JDBC, dùng vòng đời session/cache phù hợp, chẳng hạn đọc ở session xác minh sau commit. Không chỉ nhìn lại đối tượng input còn nguyên giá trị trong bộ nhớ.

### 14.2. Ca nullable

Tạo một bản ghi khác có `settled = null`, `memo = null`, đọc lại và xác nhận đúng null theo mô hình. Đồng thời có ca settled false để không nhập nhằng null với false.

### 14.3. Ma trận giá trị biên

| Nhóm | Các ca nên chọn theo hợp đồng |
| --- | --- |
| Số nguyên | 0, âm nếu được phép, vượt phạm vi int, biên schema |
| Decimal | 0, phần lẻ hợp lệ, tối đa precision, vượt scale/precision |
| Chuỗi | Unicode, rỗng nếu hợp lệ, độ dài biên, vượt giới hạn |
| Boolean | true, false, null nếu được phép |
| Ngày | Ngày cuối tháng, năm nhuận, chỉ ngày không giờ |
| Thời gian | Độ chính xác phần lẻ, quy ước zone/offset nếu có |
| Nhị phân | Rỗng, dữ liệu không phải văn bản, kích thước đại diện |
| Enum/mã | Mọi mã hợp lệ, mã không nhận diện, null |
| Kiểu đặc thù | Giá trị được driver hỗ trợ và trường hợp không phù hợp |

Mock Mapper không kiểm tra khả năng driver chuyển kiểu hoặc schema giữ dữ liệu. Cần kiểm thử tích hợp với hệ quản trị/driver tương thích với nơi ứng dụng chạy; một cơ sở dữ liệu thay thế có thể có cách nhận và trả kiểu khác.

## 15. Quy trình chẩn đoán lỗi kiểu

Khi gặp lỗi ràng buộc hoặc giá trị đọc lại không đúng:

1. Xác định thuộc tính Java, kiểu khai báo và giá trị thực tế, gồm cả null.
2. Xác định kiểu cột thật, precision/scale, nullable và ràng buộc.
3. Xem placeholder hoặc resultMap đang khai báo `javaType`, `jdbcType`, `typeHandler` gì.
4. Xác định handler đã được chọn và driver đang sử dụng.
5. Kiểm tra biểu thức SQL có CAST, tổng hợp, COALESCE hoặc phép tính làm đổi kiểu kết quả không.
6. Dùng một ca ghi–đọc lại nhỏ có giá trị làm lộ khác biệt.
7. Giữ chính sách chuyển đổi ở một nơi có hợp đồng rõ, thay vì thêm các phép ép kiểu rải rác.

Một số triệu chứng thường gặp:

| Hiện tượng | Điểm cần đối chiếu |
| --- | --- |
| Id nhỏ chạy, id lớn lỗi | Miền Java số nguyên và kiểu DB |
| Số tiền sai phần lẻ | Nguồn double, scale, rounding, phép tính SQL |
| Null gây lỗi ở driver | jdbcType tại placeholder, jdbcTypeForNull, schema |
| Đọc null thành trạng thái mặc định | Primitive, DTO khởi tạo sẵn, cách ánh xạ |
| Thời gian lệch hoặc mất phần lẻ | Ý nghĩa zone/offset, kiểu cột, driver, precision |
| Chuỗi bị cắt hoặc mất dấu | Độ dài cột, encoding, cấu hình kết nối |
| Enum đọc ra sai ý nghĩa | Chiến lược tên/mã/ordinal và dữ liệu cũ |
| Map có giá trị không ép được kiểu | Kiểu thực driver trả và hợp đồng phía gọi |

Không sửa một lỗi dữ liệu bằng cách chỉ đổi `jdbcType` cho đến khi exception biến mất. Cần biết giá trị sau chuyển đổi còn đúng miền và đúng ý nghĩa nghiệp vụ hay không.

## 16. Bài tập thực hành

### Bài tập 1: lập bảng hợp đồng kiểu

Cho bảng hóa đơn có id BIGINT, tổng tiền DECIMAL(14,2), ngày phát hành DATE, ghi chú nullable và cờ đã gửi. Chọn kiểu Java, nhóm JDBC và giá trị biên cần kiểm thử cho từng cột.

### Bài tập 2: decimal và dữ liệu nguồn

So sánh cách tạo số tiền từ một chuỗi thập phân với việc đi qua double. Thiết kế quy tắc scale/rounding và kiểm thử giá trị có ba chữ số phần lẻ khi cột chỉ lưu hai.

### Bài tập 3: phân biệt null

Một cột số lượng có thể null và một cột cờ có thể null. Chọn wrapper/primitive phù hợp, rồi viết các kỳ vọng phân biệt null với 0 và false khi đọc kết quả.

### Bài tập 4: ý nghĩa thời gian

Ứng dụng cần lưu ngày sinh, giờ mở cửa và thời điểm thanh toán toàn cầu. Chọn mô hình Java và chiến lược DB cho ba nhu cầu riêng, chỉ ra nơi cần thông tin zone/offset và độ chính xác.

### Bài tập 5: kiểu đặc thù

Một cột lưu mã trạng thái Y/N hoặc dữ liệu JSON. Hãy mô tả hợp đồng chuyển đổi, null và giá trị không hợp lệ trước khi quyết định dùng TypeHandler có sẵn hay viết handler riêng.

## 17. Ghi nhớ

Một ánh xạ kiểu đúng cần thống nhất Java, JDBC và schema về miền giá trị, độ chính xác, null và ý nghĩa nghiệp vụ. Tên kiểu tương ứng chỉ là điểm bắt đầu, không thay thế việc kiểm tra các giới hạn và cách driver xử lý dữ liệu.

Dùng các handler có sẵn khi hợp đồng phù hợp, khai báo kiểu ở nơi cần làm rõ và chỉ bổ sung chuyển đổi riêng khi có quy tắc cụ thể. Kiểm thử ghi–đọc lại với giá trị biên giúp xác nhận dữ liệu được giữ đúng qua toàn bộ đường đi.