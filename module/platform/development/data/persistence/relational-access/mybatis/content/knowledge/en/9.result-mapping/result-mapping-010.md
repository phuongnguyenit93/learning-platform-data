# Ánh xạ số chính xác, thời gian và dữ liệu nhị phân

Một giá trị tiền bị đổi thành số thực gần đúng, một thời điểm bị mất offset hoặc một tệp nhị phân bị chuyển qua chuỗi không đúng mã hóa đều có thể làm dữ liệu sai dù câu SQL vẫn chạy thành công.

Trong chương **Ánh xạ kết quả** của MYBATIS, ba nhóm dữ liệu này cần một hợp đồng rõ giữa kiểu SQL, kiểu JDBC và kiểu Java. MyBatis giúp ứng dụng chủ động viết SQL, ánh xạ tham số và kết quả về đối tượng; `TypeHandler` là thành phần thực hiện phần đọc, ghi và chuyển kiểu ở ranh giới JDBC.

Bài học dùng PostgreSQL cùng JDBC driver hỗ trợ các kiểu `java.time` được trình bày. Ví dụ tập trung vào `BigDecimal`, `LocalDate`, `LocalDateTime`, `OffsetDateTime` và `byte[]`. Khi đổi hệ quản trị hoặc driver, cần đối chiếu lại kiểu SQL, kiểu JDBC và khả năng chuyển đổi thay vì giữ nguyên mọi cấu hình theo tên gọi gần giống nhau.

## 1. Hợp đồng dữ liệu có nhiều lớp

Có thể nhìn quá trình ánh xạ theo hai chiều:

```text
Ghi:
Giá trị Java → TypeHandler → tham số JDBC → cột SQL

Đọc:
Cột SQL → giá trị JDBC → TypeHandler → thuộc tính Java
```

Cần xác định thêm **ý nghĩa nghiệp vụ** của giá trị:

- Một số là tiền chính xác hay một phép đo gần đúng?
- Một ngày là ngày kế toán hay một thời điểm cần so sánh trên toàn hệ thống?
- Một chuỗi byte là nội dung tệp hay văn bản cần mã hóa?

Tên thuộc tính trùng tên cột chỉ giúp MyBatis tìm đúng nơi gán. Nó không tự giải quyết các câu hỏi đó.

Ví dụ `created_at AS createdAt` có thể ánh xạ đúng tên nhưng vẫn sai ý nghĩa nếu cột mang một thời điểm tuyệt đối còn thuộc tính Java bỏ mất thông tin offset cần thiết.

## 2. Số thập phân chính xác: NUMERIC/DECIMAL và BigDecimal

### 2.1. Precision và scale

Một cột:

```sql
amount NUMERIC(19, 4)
```

có:

- `precision = 19`: giới hạn tổng số chữ số.
- `scale = 4`: số chữ số sau dấu thập phân.
- Tối đa 15 chữ số ở phần nguyên trong phạm vi thông thường của kiểu khai báo này.

Giá trị `1234.5678` phù hợp. Một giá trị có phần nguyên quá lớn có thể không lưu được dù chỉ có bốn chữ số thập phân.

Nếu ứng dụng gửi nhiều chữ số thập phân hơn cột cho phép, cơ sở dữ liệu có thể làm tròn hoặc xử lý theo quy tắc kiểu dữ liệu. Không nên để việc đó âm thầm quyết định quy tắc nghiệp vụ.

### 2.2. Tạo BigDecimal từ nguồn chính xác

Nên dùng:

```java
java.math.BigDecimal amount =
    new java.math.BigDecimal("1234.5678");
```

Cần tránh với dữ liệu tiền đã có dạng thập phân chính xác:

```java
java.math.BigDecimal amount =
    new java.math.BigDecimal(0.1);
```

Literal `0.1` ở đây là `double` trước khi vào constructor. Giá trị nhị phân gần đúng có thể được đưa nguyên vào `BigDecimal`.

`BigDecimal.valueOf(double)` có hành vi khác constructor nhận `double`, nhưng nếu nguồn dữ liệu vốn là chuỗi thập phân hoặc số thập phân chính xác, nên giữ nguồn đó thay vì đi qua `double` không cần thiết.

### 2.3. Xác định chính sách scale trước khi ghi

Nếu nghiệp vụ chỉ chấp nhận tối đa bốn chữ số thập phân, có thể chuẩn hóa với yêu cầu không được làm tròn:

```java
java.math.BigDecimal normalized = amount.setScale(
    4, java.math.RoundingMode.UNNECESSARY
);
```

Nếu dữ liệu có phần thập phân vượt giới hạn và cần thay đổi giá trị để về scale `4`, thao tác trên sẽ báo lỗi. Nếu nghiệp vụ cho phép làm tròn, cần chọn rõ chế độ như `HALF_UP` hoặc `HALF_EVEN` theo quy tắc được thống nhất.

Đặt scale không tự mở rộng miền giá trị của cột. Với `NUMERIC(19,4)`, vẫn phải bảo đảm tổng số chữ số và phần nguyên nằm trong giới hạn.

### 2.4. So sánh BigDecimal theo mục đích

```java
new java.math.BigDecimal("1.0")
    .equals(new java.math.BigDecimal("1.00")); // false
```

`equals` xét cả biểu diễn scale. Để kiểm tra hai giá trị có cùng độ lớn số học:

```java
boolean numericallyEqual = left.compareTo(right) == 0;
```

Nếu scale cũng là một phần hợp đồng, ví dụ API bắt buộc bốn chữ số thập phân, hãy kiểm tra scale riêng. Không dùng một tiêu chí so sánh duy nhất cho cả giá trị số và hình thức biểu diễn.

## 3. Chọn kiểu Java theo ý nghĩa thời gian

| Ý nghĩa dữ liệu | Kiểu SQL minh họa | Kiểu Java thường phù hợp |
|---|---|---|
| Ngày kế toán hoặc ngày sinh | `DATE` | `LocalDate` |
| Giờ trong ngày, không có ngày hay múi giờ | `TIME WITHOUT TIME ZONE` | `LocalTime` |
| Ngày giờ địa phương chưa gắn offset | `TIMESTAMP WITHOUT TIME ZONE` | `LocalDateTime` |
| Một thời điểm với ngữ nghĩa múi giờ của PostgreSQL | `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` qua hỗ trợ JDBC tương ứng |
| Một thời điểm dùng trong xử lý Java | Tùy thiết kế lưu trữ | `Instant`, với cách ánh xạ đã xác định |

Đây là quan hệ về ý nghĩa, không phải quy tắc đổi tên cơ học. Cần đọc đúng ngữ nghĩa kiểu SQL của hệ quản trị đang sử dụng.

### 3.1. LocalDate không phải một thời điểm UTC

`2026-03-20` là một ngày. Muốn biến nó thành thời điểm phải thêm ít nhất một giờ và một múi giờ theo quy tắc nghiệp vụ.

Không tự đổi ngày kế toán sang “nửa đêm UTC” nếu nghiệp vụ chưa định nghĩa như vậy. Việc đó có thể làm ngày hiển thị đổi khi được diễn giải tại múi giờ khác.

### 3.2. LocalDateTime không chứa múi giờ

```java
java.time.LocalDateTime scheduledAt =
    java.time.LocalDateTime.parse("2026-03-20T09:30:00");
```

Giá trị trên không tự có nghĩa là 09:30 tại Việt Nam, UTC hay một nơi khác. Nếu một lịch hẹn phải được diễn giải theo múi giờ, cần có quy tắc hoặc dữ liệu `ZoneId` tương ứng.

Không dùng `LocalDateTime` làm bằng chứng rằng ứng dụng đã bảo toàn một thời điểm tuyệt đối từ cơ sở dữ liệu.

### 3.3. OffsetDateTime và TIMESTAMP WITH TIME ZONE

Một giá trị:

```java
java.time.OffsetDateTime settledAt =
    java.time.OffsetDateTime.parse(
        "2026-03-20T09:30:00.123456+07:00"
    );
```

biểu diễn cùng thời điểm với:

```text
2026-03-20T02:30:00.123456Z
```

Trong PostgreSQL, `TIMESTAMP WITH TIME ZONE` bảo toàn ý nghĩa thời điểm; nó không lưu nguyên tên múi giờ vùng như `Asia/Ho_Chi_Minh`, cũng không hứa giữ nguyên chuỗi offset người dùng đã nhập.

Giá trị đọc qua driver có thể mang offset đã được chuẩn hóa. Nếu mục tiêu là kiểm tra thời điểm có được giữ nguyên hay không, có thể so sánh:

```java
expected.toInstant().equals(actual.toInstant());
```

Nếu cần giữ tên vùng hoặc offset gốc cho nghiệp vụ, hãy lưu dữ liệu đó theo một thiết kế riêng. Không suy ra nó từ việc cột có chữ `WITH TIME ZONE`.

### 3.4. Không giả định mọi driver nhận Instant như nhau

`Instant` rất phù hợp để biểu diễn thời điểm trong Java. Tuy nhiên, không nên suy ra rằng mọi tổ hợp driver và cột SQL đều hỗ trợ trực tiếp mọi lời gọi JDBC với `Instant`.

MyBatis có các handler thời gian; cách sử dụng vẫn cần phù hợp driver và kiểu cột. Trong ví dụ PostgreSQL của bài, dùng `OffsetDateTime` cho cột `TIMESTAMP WITH TIME ZONE`, rồi có thể chuyển sang `Instant` ở tầng xử lý nếu cần.

## 4. Độ chính xác của thời gian cũng có giới hạn

Java `java.time` có thể biểu diễn phần giây đến nanosecond. Cột SQL hoặc driver có thể chỉ bảo toàn đến millisecond hoặc microsecond.

Ví dụ:

```sql
scheduled_at TIMESTAMP(6) WITHOUT TIME ZONE
```

thể hiện độ chính xác phần giây đến sáu chữ số trong PostgreSQL. Một giá trị Java có chín chữ số phần giây có thể không đi qua vòng ghi–đọc mà giữ nguyên từng nanosecond.

Cần thống nhất:

- Độ chính xác mà nghiệp vụ thật sự cần.
- Khai báo cột và khả năng của driver.
- Cách chuẩn hóa hoặc làm tròn tại ranh giới dữ liệu.
- Tiêu chí so sánh sau khi đọc lại.

Không dùng `toString()` giống nhau làm tiêu chí duy nhất. Hai chuỗi có offset khác nhau có thể biểu diễn cùng thời điểm; ngược lại, một `LocalDateTime` có cùng chữ số không chứng minh đó là cùng thời điểm nếu thiếu múi giờ.

Ví dụ thực hành dưới đây dùng phần giây đúng sáu chữ số để không phải dựa vào một quy tắc làm tròn ngầm.

## 5. Dữ liệu nhị phân: giữ nguyên byte

Với một tệp hoặc payload nhị phân, dạng Java đơn giản là:

```java
byte[] attachment;
```

Trong PostgreSQL, có thể lưu dữ liệu này vào cột `BYTEA`. Các hệ quản trị khác có thể dùng `VARBINARY`, `BLOB` hoặc một cơ chế LOB khác; những tên đó không hoàn toàn đồng nghĩa về cách driver xử lý.

### 5.1. Không chuyển byte tùy ý sang String

Cách làm như:

```java
String text = new String(binaryData);
```

không bảo toàn một tệp nhị phân bất kỳ. Việc giải mã dùng một charset và các byte không hợp lệ có thể bị thay thế hoặc diễn giải khác.

Nếu dữ liệu vốn là văn bản, hãy chọn charset rõ ràng. Nếu dữ liệu là nhị phân, giữ dạng byte khi lưu và đọc. Base64 là một biểu diễn phục vụ một số giao thức văn bản, không phải yêu cầu mặc định để ghi dữ liệu vào cột nhị phân.

### 5.2. NULL khác mảng rỗng

Với `BYTEA` trong ví dụ:

```text
attachment = null          → không có nội dung được cung cấp
attachment = new byte[0]   → nội dung có độ dài 0 byte
```

Cần xác định ứng dụng có phân biệt hai trạng thái không. Không tự chuyển mọi mảng rỗng thành NULL hoặc ngược lại nếu hợp đồng chưa nói như vậy.

### 5.3. So sánh nội dung bằng Arrays.equals

Hai mảng chứa cùng các byte không nhất thiết là cùng một đối tượng Java:

```java
boolean sameContent = java.util.Arrays.equals(expected, actual);
```

`expected.equals(actual)` trên mảng không phải phép so sánh nội dung mong muốn trong trường hợp này.

`byte[]` còn là dữ liệu có thể thay đổi. Nếu một đối tượng được chia sẻ hoặc giữ trong cache rồi mảng bị sửa, các nơi tham chiếu có thể quan sát dữ liệu đã đổi. Tầng nghiệp vụ hoặc ranh giới API có thể cần sao chép phòng vệ, tùy chính sách quản lý đối tượng.

## 6. Ví dụ đầy đủ: một chứng từ thanh toán

### 6.1. Schema PostgreSQL

```sql
CREATE TABLE payment_record (
    record_id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 4) NOT NULL,
    accounting_date DATE NOT NULL,
    scheduled_at TIMESTAMP(6) WITHOUT TIME ZONE,
    settled_at TIMESTAMP(6) WITH TIME ZONE,
    attachment BYTEA
);
```

Ý nghĩa các cột:

- `amount`: giá trị thập phân chính xác, có quy tắc scale của ví dụ.
- `accounting_date`: ngày kế toán, không phải một thời điểm.
- `scheduled_at`: ngày giờ địa phương theo quy ước nghiệp vụ của hệ thống.
- `settled_at`: thời điểm thanh toán thực tế.
- `attachment`: nội dung nhị phân có thể vắng mặt.

Trong hệ thống nhiều tiền tệ, giá trị tiền còn cần mã tiền tệ và quy tắc nghiệp vụ tương ứng. Cột `amount` của ví dụ chỉ tập trung vào hợp đồng độ chính xác.

### 6.2. Lớp Java

```java
package example.payments;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

public class PaymentRecord {
    private Long id;
    private BigDecimal amount;
    private LocalDate accountingDate;
    private LocalDateTime scheduledAt;
    private OffsetDateTime settledAt;
    private byte[] attachment;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }

    public LocalDate getAccountingDate() {
        return accountingDate;
    }

    public void setAccountingDate(LocalDate accountingDate) {
        this.accountingDate = accountingDate;
    }

    public LocalDateTime getScheduledAt() {
        return scheduledAt;
    }

    public void setScheduledAt(LocalDateTime scheduledAt) {
        this.scheduledAt = scheduledAt;
    }

    public OffsetDateTime getSettledAt() {
        return settledAt;
    }

    public void setSettledAt(OffsetDateTime settledAt) {
        this.settledAt = settledAt;
    }

    public byte[] getAttachment() {
        return attachment;
    }

    public void setAttachment(byte[] attachment) {
        this.attachment = attachment;
    }
}
```

Đây là bean minh họa trực tiếp cho MyBatis. Nếu lớp được dùng ở các ranh giới cần tính bất biến, có thể thiết kế DTO hoặc chính sách sao chép mảng thích hợp, thay vì mặc định chia sẻ mảng qua mọi tầng.

### 6.3. Interface mapper

```java
package example.payments;

import org.apache.ibatis.annotations.Param;

public interface PaymentRecordMapper {
    int insert(PaymentRecord record);

    PaymentRecord findById(@Param("id") Long id);
}
```

### 6.4. XML mapper

```xml
<mapper namespace="example.payments.PaymentRecordMapper">
    <resultMap id="paymentRecordMap"
               type="example.payments.PaymentRecord"
               autoMapping="false">
        <id property="id" column="record_id"/>
        <result property="amount" column="amount"/>
        <result property="accountingDate" column="accounting_date"/>
        <result property="scheduledAt" column="scheduled_at"/>
        <result property="settledAt" column="settled_at"/>
        <result property="attachment" column="attachment"/>
    </resultMap>

    <insert id="insert" parameterType="example.payments.PaymentRecord">
        INSERT INTO payment_record (
            record_id,
            amount,
            accounting_date,
            scheduled_at,
            settled_at,
            attachment
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{amount,jdbcType=NUMERIC},
            #{accountingDate,jdbcType=DATE},
            #{scheduledAt,jdbcType=TIMESTAMP},
            #{settledAt,jdbcType=TIMESTAMP_WITH_TIMEZONE},
            #{attachment,jdbcType=VARBINARY}
        )
    </insert>

    <select id="findById" resultMap="paymentRecordMap">
        SELECT
            record_id,
            amount,
            accounting_date,
            scheduled_at,
            settled_at,
            attachment
        FROM payment_record
        WHERE record_id = #{id}
    </select>
</mapper>
```

MyBatis có thể suy ra kiểu Java từ các thuộc tính để chọn handler chuẩn. Không cần tự viết handler cho `BigDecimal`, các kiểu thời gian đã được hỗ trợ hoặc `byte[]` chỉ để đổi tên cột.

Các `jdbcType` trong phần tham số làm rõ kiểu binding, đặc biệt khi một giá trị có thể NULL. Trong ví dụ PostgreSQL, dữ liệu `BYTEA` được binding như dữ liệu nhị phân; không gán `jdbcType=BLOB` chỉ vì nội dung là một tệp.

`jdbcType` là tên kiểu JDBC, không phải tên kiểu SQL có thể thay trực tiếp như `BYTEA`. Nó cũng không tự thêm một cơ chế làm tròn BigDecimal hay một chính sách múi giờ cho ứng dụng.

## 7. Ghi và đọc lại với tiêu chí phù hợp từng kiểu

Đoạn mã dưới đây giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và mapper đã được đăng ký. Dữ liệu dùng ID mới để không trùng bản ghi thực hành trước.

```java
PaymentRecord input = new PaymentRecord();
input.setId(9001L);
input.setAmount(
    new java.math.BigDecimal("1234.5678")
        .setScale(4, java.math.RoundingMode.UNNECESSARY)
);
input.setAccountingDate(java.time.LocalDate.of(2026, 3, 20));
input.setScheduledAt(
    java.time.LocalDateTime.parse("2026-03-20T09:30:00.123456")
);
input.setSettledAt(
    java.time.OffsetDateTime.parse("2026-03-20T09:30:00.123456+07:00")
);
input.setAttachment(new byte[] {0, 1, (byte) 0xFF, 65});

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    PaymentRecordMapper mapper = session.getMapper(PaymentRecordMapper.class);
    int affectedRows = mapper.insert(input);
    if (affectedRows != 1) {
        throw new IllegalStateException("Không ghi được chứng từ");
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    PaymentRecordMapper mapper = session.getMapper(PaymentRecordMapper.class);
    PaymentRecord stored = mapper.findById(input.getId());

    if (stored == null) {
        throw new IllegalStateException("Không tìm thấy chứng từ đã lưu");
    }

    boolean amountMatches =
        input.getAmount().compareTo(stored.getAmount()) == 0;
    boolean dateMatches =
        input.getAccountingDate().equals(stored.getAccountingDate());
    boolean localTimeMatches =
        input.getScheduledAt().equals(stored.getScheduledAt());
    boolean instantMatches =
        input.getSettledAt().toInstant()
            .equals(stored.getSettledAt().toInstant());
    boolean bytesMatch =
        java.util.Arrays.equals(input.getAttachment(), stored.getAttachment());

    if (!(amountMatches && dateMatches && localTimeMatches
            && instantMatches && bytesMatch)) {
        throw new IllegalStateException("Dữ liệu đọc lại không đúng hợp đồng");
    }
}
```

Các phép so sánh cố ý khác nhau:

| Dữ liệu | Tiêu chí trong ví dụ |
|---|---|
| Số thập phân | Cùng giá trị số học |
| Ngày kế toán | Cùng `LocalDate` |
| Ngày giờ địa phương | Cùng `LocalDateTime` trong độ chính xác đã chọn |
| Thời điểm thanh toán | Cùng `Instant`, không đòi giữ nguyên offset biểu diễn |
| Nội dung tệp | Cùng từng byte |

Nếu nghiệp vụ yêu cầu scale cố định, cần kiểm tra thêm `stored.getAmount().scale()`. Nếu cần giữ múi giờ gốc, phải kiểm tra dữ liệu múi giờ riêng; so sánh instant không xác minh điều đó.

## 8. NULL ở tham số và kết quả

Một giá trị Java `null` không cho JDBC biết kiểu SQL chỉ bằng chính giá trị đó. Khai báo `jdbcType` phù hợp có thể giúp driver xử lý tham số NULL đúng cách; ứng dụng cũng có thiết lập toàn cục liên quan đến binding NULL.

Tuy nhiên, khai báo kiểu không biến NULL thành giá trị hợp lệ cho cột `NOT NULL`. Trong schema trên:

- `scheduled_at`, `settled_at`, `attachment` có thể NULL.
- `amount` và `accounting_date` không được NULL.

Ở chiều đọc, các kiểu tham chiếu biểu diễn được NULL. Không đổi `BigDecimal` sang `double` hoặc một trạng thái thời gian tùy ý chỉ để tránh xử lý NULL.

Cần phân biệt “không có tệp” với “chưa chọn cột attachment trong truy vấn”. Nếu một DTO được dùng cho cả truy vấn tóm tắt lẫn truy vấn đầy đủ, hai trạng thái có thể cùng xuất hiện dưới dạng `attachment == null`. Một DTO riêng cho danh sách giúp hợp đồng đó rõ ràng hơn.

## 9. Tệp lớn cần xem xét thêm bộ nhớ và tài nguyên

### 9.1. byte[] đọc toàn bộ nội dung vào bộ nhớ

Ánh xạ vào `byte[]` phù hợp khi kích thước nằm trong giới hạn mà ứng dụng chấp nhận. Một danh sách gồm nhiều bản ghi có attachment lớn có thể làm lượng bộ nhớ tăng mạnh.

Một API liệt kê thường chỉ cần ID, số tiền, ngày và metadata của tệp. Có thể dùng một truy vấn riêng không chọn cột nhị phân, rồi đọc nội dung khi cần.

Dùng cursor hoặc xử lý từng hàng không tự giải quyết mọi vấn đề kích thước tệp. Nếu handler vẫn đọc toàn bộ attachment của một hàng vào `byte[]`, ứng dụng vẫn cần bộ nhớ cho nội dung đó.

### 9.2. Blob hoặc stream có vòng đời riêng

Với một số cơ sở dữ liệu và driver, xử lý LOB có thể liên quan đến `Blob`, locator hoặc stream phụ thuộc connection, statement, result set hay giao dịch.

Không trả một tài nguyên như vậy ra ngoài rồi đóng session trước khi đọc mà mặc định nó luôn còn dùng được. Cần thiết kế nơi đọc, nơi đóng và cách giải phóng tài nguyên theo cơ chế cụ thể của driver.

Một handler tùy chỉnh có thể tham gia vào giải pháp, nhưng không tự xóa các ràng buộc vòng đời JDBC. Nếu chọn streaming, cần kiểm soát toàn bộ đường đi của dữ liệu, không chỉ đổi kiểu thuộc tính từ `byte[]` sang `InputStream`.

### 9.3. Không cần ghi toàn bộ nội dung để chẩn đoán

Khi xác minh tệp đã đi qua đúng đường dữ liệu, có thể quan sát độ dài hoặc giá trị băm phù hợp. Việc in toàn bộ byte hoặc Base64 vào log làm kết quả khó đọc và tăng chi phí xử lý, nhất là khi dữ liệu lớn.

## 10. Khi nào cần TypeHandler tùy chỉnh?

Handler chuẩn là điểm bắt đầu khi kiểu Java, JDBC và SQL đã có quan hệ phù hợp. Có thể cần handler riêng khi xuất hiện một quy ước chuyển đổi cụ thể, chẳng hạn:

- Hệ thống cũ lưu ngày giờ bằng một định dạng chuỗi cố định.
- Cột số lưu giá trị theo một đơn vị khác, ví dụ số nguyên biểu diễn phần đơn vị nhỏ nhất.
- Payload được mã hóa, nén hoặc có một cấu trúc nhị phân riêng.
- Driver hoặc kiểu dữ liệu đặc thù cần cách đọc, ghi ngoài handler chuẩn đang dùng.

Trong mọi trường hợp cần xác định chính xác chiều ghi và chiều đọc, cách xử lý NULL, lỗi chuyển đổi và phạm vi đăng ký handler.

Không đăng ký một handler rộng cho mọi `String`, `BigDecimal` hoặc `byte[]` chỉ để phục vụ một cột đặc biệt nếu điều đó làm thay đổi ngữ nghĩa các mapper khác. Có thể chọn khai báo cục bộ trên mapping hoặc tham số phù hợp với thiết kế.

## 11. Những lỗi dễ bỏ sót

| Hiện tượng | Nguyên nhân cần xem xét | Hướng xử lý |
|---|---|---|
| Giá tiền có sai số lẻ bất ngờ | Giá trị đã đi qua `double` hoặc cột số gần đúng | Giữ nguồn thập phân chính xác và dùng `BigDecimal` với NUMERIC/DECIMAL |
| Lưu thành công nhưng mất chữ số thập phân | Scale của cột nhỏ hơn dữ liệu gửi vào | Chọn quy tắc scale và làm tròn trước khi ghi |
| Hai BigDecimal cùng độ lớn nhưng `equals` trả false | Scale khác nhau | Chọn so sánh số học hoặc kiểm tra scale theo hợp đồng |
| Thời gian lệch vài giờ | Nhầm ngày giờ địa phương với thời điểm hoặc chính sách timezone không rõ | Đối chiếu kiểu SQL, Java, session và ý nghĩa nghiệp vụ |
| Chuỗi offset thay đổi sau khi đọc | Cơ sở dữ liệu/driver chuẩn hóa biểu diễn thời điểm | So sánh instant nếu đó là mục tiêu, lưu offset/zone riêng nếu cần |
| Mất nanosecond | Độ chính xác cột hoặc driver thấp hơn kiểu Java | Chuẩn hóa độ chính xác và tiêu chí so sánh |
| Nội dung nhị phân hỏng | Đã chuyển qua String không đúng quy tắc | Giữ byte hoặc dùng mã hóa văn bản rõ ràng ở nơi thật sự cần |
| Hai mảng có vẻ giống nhưng `equals` trả false | So sánh tham chiếu mảng | Dùng `Arrays.equals` |
| Đọc attachment sau khi đóng session bị lỗi | Tài nguyên LOB/stream phụ thuộc JDBC đã đóng | Đọc và giải phóng trong vòng đời phù hợp |
| Trang danh sách dùng quá nhiều bộ nhớ | Mỗi hàng tải toàn bộ dữ liệu nhị phân | Tách truy vấn metadata và truy vấn nội dung |

Các lỗi này không phải lúc nào cũng làm mapper ném ngoại lệ. Một số tạo ra giá trị có kiểu hợp lệ nhưng sai độ chính xác hoặc sai ý nghĩa, nên cần xác minh bằng tiêu chí phù hợp từng nhóm dữ liệu.

## 12. Bài tập thực hành

Dùng schema và mapper của bài trong các lượt thực hành riêng:

1. Ghi một giá trị có đúng bốn chữ số thập phân và đối chiếu bằng `compareTo`; kiểm tra thêm scale nếu hợp đồng yêu cầu.
2. Thử một giá trị có nhiều hơn bốn chữ số thập phân với `RoundingMode.UNNECESSARY`; xác định lỗi được phát hiện trước SQL như thế nào.
3. Ghi một thời điểm có offset `+07:00` rồi so sánh thời điểm đọc lại qua `toInstant`, đồng thời quan sát biểu diễn offset.
4. Thử dữ liệu thời gian có chín chữ số phần giây và đối chiếu với độ chính xác `(6)` của schema.
5. Ghi ba trạng thái attachment: NULL, mảng rỗng và một mảng có byte `0x00`, `0xFF`; kiểm tra bằng tiêu chí nội dung.
6. Thiết kế truy vấn danh sách không lấy attachment và một truy vấn riêng đọc nội dung; mô tả rõ dữ liệu mà mỗi DTO đại diện.

Với mỗi cột, cần nói được ý nghĩa nghiệp vụ, miền giá trị, độ chính xác, kiểu Java, cách xử lý NULL và tiêu chí xác minh sau khi đọc lại. Những quyết định đó giúp Mapper, resultMap, TypeHandler và giao dịch cùng bảo toàn đúng dữ liệu mà ứng dụng muốn lưu.