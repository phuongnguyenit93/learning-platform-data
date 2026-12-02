# Kiểm thử null, enum, số chính xác và dữ liệu ngày giờ

Một Mapper có thể đọc đúng ID và chuỗi thông thường nhưng vẫn làm mất ý nghĩa của null, đổi sai mã enum, làm tròn số tiền hoặc dịch thời điểm khi timezone thay đổi. Những lỗi này thường nằm ở ranh giới giữa kiểu Java, `ParameterMapping`, `TypeHandler`, JDBC driver và kiểu cột database.

Kiểm thử cần xác định hợp đồng dữ liệu trước, rồi kiểm tra cả chiều ghi và chiều đọc trên database phù hợp. Chỉ kiểm tra một phép round-trip chưa chắc đủ: hai phép chuyển đổi sai theo cách đối xứng vẫn có thể tạo ra giá trị Java giống ban đầu trong khi biểu diễn lưu trữ không đúng quy ước.

## 1. Xác định kiểu dữ liệu và ý nghĩa mong đợi

Ví dụ dùng PostgreSQL với bảng kiểm thử:

```sql
CREATE TABLE type_sample (
    id BIGINT PRIMARY KEY,
    optional_count INTEGER,
    memo TEXT,
    status_code VARCHAR(16),
    amount NUMERIC(19, 4) NOT NULL,
    business_date DATE NOT NULL,
    local_created_at TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL
);
```

Hợp đồng Java:

| Thuộc tính | Kiểu Java | Hợp đồng cần chứng minh |
|---|---|---|
| `optionalCount` | `Integer` | SQL NULL khác số 0 |
| `memo` | `String` | SQL NULL khác chuỗi rỗng theo mô hình đã chọn |
| `status` | `PaymentStatus` | Mã nghiệp vụ ổn định, null có ý nghĩa rõ |
| `amount` | `BigDecimal` | Giá trị chính xác, scale tối đa 4 theo hợp đồng |
| `businessDate` | `LocalDate` | Một ngày lịch, không tự đổi theo timezone |
| `localCreatedAt` | `LocalDateTime` | Ngày giờ địa phương, không tự đại diện một instant |
| `occurredAt` | `OffsetDateTime` | Đại diện thời điểm; kiểm tra theo instant nếu đó là ý nghĩa cần giữ |

Bảng mẫu cố ý cho phép null ở enum để kiểm tra đường đó. Nếu nghiệp vụ yêu cầu trạng thái bắt buộc, schema thật cần constraint tương ứng và test phải xác nhận null bị từ chối ở đúng ranh giới.

Kiểu và cú pháp cụ thể phụ thuộc database. Một engine thay thế không nhất thiết có cùng kiểu, precision hoặc cách driver trả dữ liệu.

## 2. Mapper và mapping cần đủ tường minh

Giả sử `TypeSample` là JavaBean có các thuộc tính trong bảng trên, cùng `id`, với getter/setter tương ứng:

```java
public interface TypeSampleMapper {
    int insert(@Param("sample") TypeSample sample);

    TypeSample findById(@Param("id") long id);
}
```

Namespace XML phải là tên đầy đủ thật của interface. Ví dụ:

```xml
<mapper namespace="com.example.testing.TypeSampleMapper">
  <resultMap id="sample" type="com.example.testing.TypeSample">
    <id property="id" column="id"/>
    <result property="optionalCount" column="optional_count"/>
    <result property="memo" column="memo"/>
    <result property="status" column="status_code"
            typeHandler="com.example.testing.PaymentStatusTypeHandler"/>
    <result property="amount" column="amount"/>
    <result property="businessDate" column="business_date"/>
    <result property="localCreatedAt" column="local_created_at"/>
    <result property="occurredAt" column="occurred_at"/>
  </resultMap>

  <insert id="insert">
    INSERT INTO type_sample (
      id, optional_count, memo, status_code, amount,
      business_date, local_created_at, occurred_at
    ) VALUES (
      #{sample.id},
      #{sample.optionalCount, jdbcType=INTEGER},
      #{sample.memo, jdbcType=VARCHAR},
      #{sample.status, jdbcType=VARCHAR,
        typeHandler=com.example.testing.PaymentStatusTypeHandler},
      #{sample.amount, jdbcType=NUMERIC},
      #{sample.businessDate, jdbcType=DATE},
      #{sample.localCreatedAt, jdbcType=TIMESTAMP},
      #{sample.occurredAt, jdbcType=TIMESTAMP_WITH_TIMEZONE}
    )
  </insert>

  <select id="findById" resultMap="sample">
    SELECT id, optional_count, memo, status_code, amount,
           business_date, local_created_at, occurred_at
    FROM type_sample
    WHERE id = #{id}
  </select>
</mapper>
```

Ví dụ giả định phiên bản MyBatis và JDBC driver hỗ trợ các kiểu Java thời gian được dùng. Không thêm một handler tùy biến chỉ vì thấy ngày giờ; trước hết xác định handler sẵn có và hành vi thực tế của driver.

Các test dưới đây là mẫu kịch bản cho một integration fixture đã nạp mapper thật, chạy schema và cô lập dữ liệu giữa các test. `validSample(id)` biểu diễn helper tạo một hàng hợp lệ với đầy đủ các thuộc tính bắt buộc; mỗi test thay những giá trị đang kiểm tra.

## 3. Null: kiểm tra được phân biệt, không chỉ không ném lỗi

### 3.1. Chiều ghi

```java
@Test
void writesSqlNullInsteadOfAJavaDefaultValue() {
    TypeSample input = validSample(42L);
    input.setOptionalCount(null);
    input.setMemo(null);
    input.setStatus(null);

    mapper.insert(input);

    assertEquals(
        Integer.valueOf(1),
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM type_sample "
                + "WHERE id = ? "
                + "AND optional_count IS NULL "
                + "AND memo IS NULL "
                + "AND status_code IS NULL",
            Integer.class,
            42L
        )
    );
}
```

Kiểm tra trạng thái lưu trữ bằng JDBC giúp chứng minh giá trị thật là SQL NULL, thay vì chỉ nhìn object trả về.

### 3.2. Chiều đọc

Chuẩn bị một hàng có null bằng SQL fixture hoặc JDBC, rồi đọc qua mapper và xác nhận:

```java
assertNull(actual.getOptionalCount());
assertNull(actual.getMemo());
assertNull(actual.getStatus());
```

Đồng thời có test riêng cho `optionalCount = 0` và `memo = ""`. Nếu cả null lẫn 0 đều trở thành 0 ở Java, dữ liệu đã mất một phần ý nghĩa.

Với cột nullable, `Integer` thường phù hợp hơn `int` khi ứng dụng cần giữ sự khác biệt đó. Một primitive không thể biểu diễn null. Cấu hình liên quan tới setter null cũng không làm một primitive có khả năng chứa null.

### 3.3. Kiểu JDBC khi bind null

Một giá trị null không có runtime class để driver suy ra theo cách giống giá trị non-null. MyBatis có quy tắc và cấu hình `jdbcTypeForNull`, nhưng khả năng chấp nhận của driver có thể khác nhau.

Khi cột và ngữ cảnh đã biết, khai báo `jdbcType` tường minh cho tham số có thể null giúp hợp đồng rõ hơn. Test nên chạy trên driver đích để phát hiện lỗi mà một database nhẹ có thể không tái hiện.

### 3.4. Null trong điều kiện không phải phép bằng thông thường

Câu:

```sql
WHERE memo = ?
```

với tham số null không tương đương `memo IS NULL` theo ngữ nghĩa SQL thông thường.

Cần định nghĩa rõ API muốn gì:

- Null nghĩa là không lọc theo memo.
- Null nghĩa là tìm hàng có memo SQL NULL.
- Null là đầu vào không hợp lệ.

Nếu method được định nghĩa là tìm chính xác memo, trong đó null nghĩa là `IS NULL`, có thể dùng nhánh SQL tương ứng. Không dùng cùng một giá trị null để đồng thời biểu diễn cả “không truyền bộ lọc” và “lọc giá trị null” mà không có một cơ chế phân biệt.

### 3.5. Null của cột khác không có hàng

Test nên SELECT cả một ID không null để phân biệt hàng tồn tại nhưng có thuộc tính null với việc query không trả hàng. Nếu mọi cột của một result row đều null, cách MyBatis tạo object có thể còn phụ thuộc cấu hình và kiểu mapping.

Tương tự, aggregate như `SUM` trên tập không có dữ liệu có thể trả null; nó không tự đồng nghĩa tổng bằng 0. Nếu dùng `COALESCE`, hãy kiểm tra chính hợp đồng đó.

## 4. Enum: kiểm tra mã lưu trữ và hành vi với mã lạ

Giả sử mã nghiệp vụ cần lưu là `P`, `S`, `C`:

```java
public enum PaymentStatus {
    PENDING("P"),
    SETTLED("S"),
    CANCELLED("C");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        for (PaymentStatus value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Unsupported payment status code");
    }
}
```

Không mặc định handler enum chuẩn sẽ biết property `code`. Cách ánh xạ enum theo tên và theo ordinal cũng là hai lựa chọn khác nhau; mã nghiệp vụ riêng cần được cấu hình đúng.

Một handler minh họa:

```java
package com.example.testing;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

public class PaymentStatusTypeHandler
        extends BaseTypeHandler<PaymentStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            PaymentStatus value,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, value.getCode());
    }

    @Override
    public PaymentStatus getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public PaymentStatus getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public PaymentStatus getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private PaymentStatus decode(String code) throws SQLException {
        if (code == null) {
            return null;
        }
        try {
            return PaymentStatus.fromCode(code);
        } catch (IllegalArgumentException error) {
            throw new SQLException(
                "Unsupported payment status code",
                "22000",
                error
            );
        }
    }
}
```

XML đã chỉ định handler tường minh cho cả hai chiều. Nếu dùng package scanning hoặc handler mặc định thay vì chỉ định trực tiếp, test cần chứng minh đăng ký đó thực sự có hiệu lực.

### Ma trận enum cần có

| Kịch bản | Điều phải chứng minh |
|---|---|
| Ghi từng giá trị enum | Database nhận đúng `P`, `S`, `C`, không phải tên hoặc ordinal ngoài ý muốn |
| Đọc từng mã hợp lệ từ dữ liệu chuẩn bị bằng JDBC | Java nhận đúng enum |
| Null nếu cột cho phép | Java nhận null, không tự chọn một trạng thái mặc định |
| Mã chưa biết | Thất bại hoặc giá trị UNKNOWN theo chính sách đã chọn |
| Mã rỗng hoặc khác hoa thường | Được xử lý theo hợp đồng, không tự chuẩn hóa ngoài ý muốn |

Test ghi và đọc nên có phần độc lập. Nếu chỉ ghi PENDING bằng một handler rồi đọc lại bằng cùng handler, một quy ước lưu sai vẫn có thể bị che bởi phép chuyển đổi ngược.

Không dùng ordinal chỉ vì tiết kiệm một mapping: đổi thứ tự enum có thể đổi ý nghĩa dữ liệu đã lưu. Nếu hệ thống thực sự chọn ordinal, cần bảo vệ hợp đồng và kiểm chứng nâng cấp tương ứng.

Nếu schema có CHECK hoặc kiểu enum database không cho chèn mã lạ, hãy kiểm tra lỗi constraint ở tầng database và kiểm tra đường mã lạ của handler ở một fixture phù hợp. Không vô hiệu hóa constraint production chỉ để ép một test đọc mã lạ đi qua.

## 5. Số chính xác: BigDecimal và NUMERIC phải có hợp đồng scale

### 5.1. Tạo dữ liệu kiểm thử đúng cách

Dùng:

```java
new BigDecimal("0.1")
```

thay vì tạo từ `double` khi mục tiêu là một giá trị thập phân chính xác. Nếu đầu vào đã chứa sai số nhị phân, test có thể đang kiểm tra một giá trị khác với ý định.

Với `NUMERIC(19, 4)`, cần kiểm tra:

- 0 và số âm nếu nghiệp vụ cho phép.
- Một phần thập phân không biểu diễn chính xác bằng binary floating point.
- Giá trị gần giới hạn precision.
- Giá trị có đúng 4 chữ số thập phân.
- Giá trị có nhiều hơn 4 chữ số thập phân.
- Giá trị vượt số chữ số phần nguyên.

Ví dụ giá trị hữu ích:

```text
0.0000
0.1000
-12.3456
123456789012345.6789
999999999999999.9999
```

Giá trị cuối có 15 chữ số phần nguyên và 4 chữ số phần thập phân, phù hợp giới hạn của ví dụ. `1000000000000000.0000` vượt số chữ số phần nguyên cho kiểu đó.

### 5.2. equals và compareTo kiểm tra hai điều khác nhau

```java
new BigDecimal("10.20").equals(new BigDecimal("10.2000"))
```

trả false vì scale khác. Nếu hợp đồng chỉ quan tâm giá trị số:

```java
assertEquals(0, expected.compareTo(actual));
```

Nếu hợp đồng lưu trữ hoặc API còn yêu cầu scale, kiểm tra scale riêng:

```java
assertEquals(4, actual.scale());
```

Không thay mọi phép so sánh bằng compareTo rồi bỏ qua scale nếu scale chính là một phần của quy ước tiền tệ hoặc định dạng dữ liệu.

### 5.3. Thêm chữ số thập phân: từ chối hay làm tròn?

Trong PostgreSQL, ghi vào một cột NUMERIC có scale khai báo có thể làm tròn giá trị về scale đó. Không nên giả định database luôn ném lỗi khi đầu vào có phần thập phân dài hơn.

Nếu ứng dụng yêu cầu không được mất precision, có thể kiểm tra trước khi gọi mapper:

```java
BigDecimal normalized = value.setScale(4, RoundingMode.UNNECESSARY);
```

Giá trị như `1.23456` sẽ không được chuyển một cách âm thầm theo quy tắc này. Tuy nhiên, đây là kiểm tra Java; một call site đi thẳng tới mapper có thể vẫn nhận hành vi làm tròn của database.

Nếu nghiệp vụ cho phép làm tròn, chọn rounding mode rõ ràng và kiểm tra cả giá trị ở điểm giữa, số âm và số dương. Không để driver hoặc database vô tình trở thành nơi quyết định quy tắc tài chính mà ứng dụng chưa công bố.

### 5.4. Kiểm tra biểu diễn lưu trữ độc lập

Sau khi insert qua mapper, đọc `amount` trực tiếp bằng JDBC `BigDecimal` và so sánh với kỳ vọng. Sau đó có chiều ngược lại: chuẩn bị số bằng JDBC rồi đọc qua mapper.

Một đường sai như chuyển `BigDecimal` qua `double` có thể chỉ lộ ở giá trị lớn hoặc nhiều chữ số. Các fixture chỉ gồm `1.00` và `2.00` dễ bỏ qua lỗi này.

## 6. Ngày giờ: chọn đúng ý nghĩa trước khi chọn assertion

### LocalDate

`LocalDate` mô tả một ngày lịch. Các test hữu ích gồm ngày nhuận, cuối tháng và giao năm. Không biến ngày nghiệp vụ thành midnight UTC nếu hợp đồng không yêu cầu một thời điểm.

### LocalDateTime

`LocalDateTime` không chứa timezone hoặc offset. Nó phù hợp với một giờ địa phương khi nghiệp vụ thực sự muốn giữ đúng các trường ngày/giờ đó.

Không kiểm tra nó bằng cách tự chuyển qua timezone mặc định rồi coi instant là ý nghĩa gốc. Hai lần chạy test trên hai timezone có thể đang tạo ra hai câu hỏi khác nhau.

### Instant hoặc OffsetDateTime

Nếu dữ liệu là một sự kiện xảy ra tại một thời điểm, cần giữ instant. Ví dụ:

```text
2026-11-28T10:00:00+07:00
2026-11-28T03:00:00Z
```

là cùng một instant.

Với PostgreSQL `TIMESTAMP WITH TIME ZONE`, không mặc định offset hoặc tên vùng ban đầu được lưu nguyên như một chuỗi thuộc tính. Nếu cần biết người dùng ban đầu chọn `Asia/Ho_Chi_Minh` hoặc một vùng khác, có thể cần trường dữ liệu riêng theo thiết kế.

Nếu hợp đồng chỉ giữ instant, so sánh:

```java
assertEquals(expected.toInstant(), actual.toInstant());
```

thay vì bắt buộc `OffsetDateTime.equals(...)` phải đúng khi offset trả về có thể đã được chuẩn hóa.

## 7. Precision thời gian là một phần của hợp đồng

Java time có thể biểu diễn nanosecond. Bảng ví dụ dùng precision 6, tức phần giây ở mức microsecond. Driver hoặc database có thể làm tròn/chuyển đổi dữ liệu có precision cao hơn.

Để kiểm tra hợp đồng giữ chính xác đến microsecond, có thể chuẩn hóa đầu vào theo một quy tắc đã chọn:

```java
LocalDateTime local = LocalDateTime
    .parse("2026-11-28T23:59:59.123456")
    .truncatedTo(ChronoUnit.MICROS);

OffsetDateTime instantValue = OffsetDateTime
    .parse("2026-11-28T10:00:00.123456+07:00")
    .truncatedTo(ChronoUnit.MICROS);
```

Sau round-trip, kiểm tra `LocalDateTime` theo các trường thời gian và `OffsetDateTime` theo instant tương ứng.

Cần test riêng khi đưa vào `...123456789` nếu ứng dụng cho phép nanosecond. Kỳ vọng phải phản ánh chính sách làm tròn hoặc cắt của hệ thống, không dùng một tolerance rộng chỉ để mọi sai lệch đều pass.

Các điểm sát ranh giới giây, ngày hoặc năm đặc biệt hữu ích vì làm tròn có thể làm thay đổi cả phần ngày giờ, không chỉ vài chữ số cuối.

## 8. Thử nhiều timezone và các giờ không đơn trị

Một test chỉ chạy khi JVM và database cùng dùng UTC có thể bỏ qua việc một lớp đang dựa vào timezone mặc định.

Nên kiểm tra những cấu hình liên quan đến hợp đồng, chẳng hạn UTC và một vùng có offset khác. Với PostgreSQL, có thể điều khiển timezone session trong một transaction kiểm thử:

```sql
SET LOCAL TIME ZONE 'UTC';
```

hoặc một vùng được hỗ trợ như `Asia/Ho_Chi_Minh`. Cần bảo đảm statement này chạy trên đúng connection mà mapper sử dụng trong kịch bản đó.

`SET LOCAL` có phạm vi transaction trong PostgreSQL; không nên tùy tiện thay trạng thái phiên rồi trả connection có cấu hình khác dự kiến về pool.

Tránh đổi timezone mặc định toàn JVM trong các test chạy song song mà không có cơ chế cô lập và phục hồi. Cách đó có thể tạo lỗi phụ thuộc thứ tự chạy.

Nếu ứng dụng chuyển một `LocalDateTime` cùng `ZoneId` thành thời điểm, cần thử các tình huống chuyển DST:

- Giờ địa phương không tồn tại.
- Giờ địa phương tương ứng với hai offset.

Chính sách có thể là từ chối, yêu cầu offset hoặc chọn quy tắc được công bố. Không để một phép chuyển đổi mặc định quyết định ngoài ý muốn. Test nên dựa vào timezone rules mà môi trường hỗ trợ và kỳ vọng nghiệp vụ đã xác định.

## 9. Một test round-trip kết hợp, nhưng không thay mọi test biên

```java
@Test
void preservesTheDeclaredDataContract() {
    TypeSample input = validSample(42L);
    input.setOptionalCount(null);
    input.setMemo("");
    input.setStatus(PaymentStatus.SETTLED);
    input.setAmount(new BigDecimal("123456789012345.6789"));
    input.setBusinessDate(LocalDate.of(2024, 2, 29));
    input.setLocalCreatedAt(
        LocalDateTime.parse("2026-11-28T23:59:59.123456")
    );
    input.setOccurredAt(
        OffsetDateTime.parse("2026-11-28T10:00:00.123456+07:00")
    );

    mapper.insert(input);
    TypeSample actual = mapper.findById(42L);

    assertNotNull(actual);
    assertNull(actual.getOptionalCount());
    assertEquals("", actual.getMemo());
    assertEquals(PaymentStatus.SETTLED, actual.getStatus());
    assertEquals(0, input.getAmount().compareTo(actual.getAmount()));
    assertEquals(4, actual.getAmount().scale());
    assertEquals(input.getBusinessDate(), actual.getBusinessDate());
    assertEquals(input.getLocalCreatedAt(), actual.getLocalCreatedAt());
    assertEquals(
        input.getOccurredAt().toInstant(),
        actual.getOccurredAt().toInstant()
    );

    assertEquals(
        "S",
        jdbc.queryForObject(
            "SELECT status_code FROM type_sample WHERE id = ?",
            String.class,
            42L
        )
    );
}
```

Test này chạy trên PostgreSQL với hợp đồng kiểu đã nêu; nó không phải một assertion có cùng kỳ vọng trên mọi database tùy ý. Nó cũng không thay cho các test độc lập về mã lạ, overflow, null bị cấm hoặc timezone session.

Khi dùng JDBC để sửa fixture sau một lần mapper đã đọc, cần xem local cache của MyBatis. Cập nhật ngoài MyBatis không tự bảo đảm session sẽ bỏ kết quả đã cache. Có thể chuẩn bị dữ liệu trước lần đọc đầu tiên, dùng session mới hoặc quản lý cache rõ ràng để test thực sự đi qua handler cần kiểm tra.

## 10. Ma trận kiểm thử theo rủi ro

| Nhóm | Giá trị hoặc tình huống | Bằng chứng mong muốn |
|---|---|---|
| Null | SQL NULL, số 0, chuỗi rỗng, không có hàng | Các trường hợp được phân biệt theo hợp đồng |
| Null bị cấm | Cột NOT NULL hoặc validation | Lỗi phát sinh ở ranh giới được chọn |
| Enum | Mọi mã hợp lệ, null, mã lạ | Chuyển đổi đúng và không tự đổi mã lạ thành trạng thái hợp lệ |
| Decimal | 0.1, số âm, số lớn, giới hạn precision | Không đi qua chuyển đổi floating point ngoài ý muốn |
| Decimal scale | Ít hơn, đúng, nhiều hơn số chữ số cho phép | Pad, từ chối hoặc làm tròn đúng chính sách |
| Ngày | Ngày nhuận, cuối tháng, giao năm | Giữ ngày lịch đúng |
| Local datetime | Phần giây, sát ranh giới ngày | Giữ các trường theo precision đã định nghĩa |
| Instant | Hai offset cùng thời điểm | Giữ cùng instant |
| Timezone | JVM/session khác nhau, DST khi liên quan | Không phụ thuộc ngầm vào cấu hình ngoài hợp đồng |
| Database/driver | Đúng loại và phiên bản được hỗ trợ | Phát hiện khác biệt JDBC và kiểu dữ liệu thật |

Không cần nhân mọi giá trị thành tích Descartes của tất cả cấu hình. Chọn các cặp có khả năng phát hiện lỗi thật và bổ sung trường hợp khi hợp đồng hoặc lỗi đã biết yêu cầu.

## 11. Phân chia unit test và integration test

Unit test cho một `TypeHandler` có thể kiểm tra việc gọi đúng setter/getter JDBC hoặc cách xử lý mã enum lạ. Nó hữu ích cho logic giải mã riêng.

Integration test chứng minh handler được đăng ký và được MyBatis chọn, driver truyền kiểu đúng và database lưu dữ liệu theo kỳ vọng. Một handler unit test pass không phát hiện việc XML đang dùng nhầm handler khác.

Database thay thế có thể không tái hiện precision, enum, timezone hoặc cách null được driver xử lý như database đích. Những hợp đồng phụ thuộc các đặc tính đó cần test trên engine phù hợp.

Không so sánh ngày giờ bằng chuỗi định dạng nếu hợp đồng là một kiểu thời gian, trừ khi chính định dạng chuỗi là thứ cần kiểm tra. Format, locale và timezone có thể làm assertion đo một lớp khác với mapping JDBC.

## 12. Tiêu chí hoàn tất một thay đổi kiểu dữ liệu

Khi thêm hoặc đổi một kiểu ánh xạ, cần trả lời:

1. Null có được phép không và khác giá trị mặc định thế nào?
2. Biểu diễn lưu trữ chuẩn là gì?
3. Mã enum chưa biết được xử lý ra sao khi các phiên bản ứng dụng cùng tồn tại?
4. Precision và scale được quyết định ở lớp nào?
5. Dữ liệu thời gian biểu diễn ngày lịch, giờ địa phương hay instant?
6. Timezone, offset và precision nào phải được giữ?
7. Test đã kiểm tra cả dữ liệu lưu trữ và giá trị Java, trên driver/database phù hợp chưa?

Các câu trả lời này biến test từ một phép “ghi rồi đọc không lỗi” thành bằng chứng về hợp đồng dữ liệu. Với MyBatis, SQL, `resultMap`, `TypeHandler`, JDBC và schema cần cùng giữ được ý nghĩa đó ở cả hai chiều.