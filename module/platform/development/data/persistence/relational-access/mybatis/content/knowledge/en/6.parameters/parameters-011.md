# Xử lý null và kiểu JDBC phù hợp với driver

## 1. Vì sao null cần được thiết kế rõ ràng?

Trong module MYBATIS, ứng dụng chủ động viết SQL, còn MyBatis ràng buộc tham số và ánh xạ kết quả về đối tượng Java. Một câu lệnh có thể chạy bình thường khi tham số có giá trị nhưng lỗi ngay khi cùng tham số đó là `null`. Nguyên nhân có thể nằm ở cách JDBC nhận kiểu dữ liệu, ngữ nghĩa SQL hoặc hợp đồng nghiệp vụ, không nhất thiết do tên tham số sai.

Ví dụ:

```xml
UPDATE customer_profile
SET nickname = #{nickname}
WHERE id = #{id}
```

Khi `nickname` là một String, handler có thể gọi API JDBC dành cho chuỗi. Khi nó là `null`, không còn một giá trị thực tế để dùng như căn cứ suy luận kiểu; đường xử lý null cần kiểu JDBC phù hợp với driver.

Một khai báo rõ hơn cho cột chuỗi là:

```xml
SET nickname = #{nickname,jdbcType=VARCHAR}
```

Điều này giúp mô tả kiểu khi ràng buộc. Nó không quyết định `null` có được phép về nghiệp vụ, không tự biến phép bằng thành `IS NULL` và không tự chọn giá trị mặc định của cột.

Bài học thuộc chương **Tham số**, tập trung vào mối quan hệ giữa Java null, SQL NULL, `jdbcType`, `jdbcTypeForNull`, TypeHandler và JDBC driver. Mục tiêu là viết hợp đồng tham số nhất quán thay vì xử lý lỗi null bằng cách đổi giá trị hoặc cấu hình toàn cục một cách tùy ý.

Sau bài học, bạn có thể:

- Phân biệt thiếu giá trị, gán SQL NULL và bỏ qua một điều kiện.
- Khai báo kiểu JDBC cho tham số có thể null.
- Giải thích vai trò và giới hạn của `jdbcTypeForNull`.
- Nhận ra lỗi binding, lỗi kiểu driver và lỗi ràng buộc dữ liệu.
- Thiết kế kiểm tra có cả đầu vào null và không null trên driver mục tiêu.

## 2. Ba lớp ý nghĩa cần phân biệt

| Lớp | Null có ý nghĩa gì? | Câu hỏi cần trả lời |
| --- | --- | --- |
| Java | Tham chiếu không trỏ đến đối tượng | Đầu vào là tùy chọn hay không hợp lệ? |
| JDBC | Giá trị null được gửi đến một vị trí tham số | Driver cần mã kiểu JDBC nào để ràng buộc? |
| SQL/nghiệp vụ | Giá trị NULL, bỏ qua bộ lọc hoặc một ý định cập nhật | Có phải tìm NULL, lưu NULL hay giữ nguyên dữ liệu? |

Một biến Java null không tự mang đầy đủ những ý định ở hàng cuối. Ứng dụng và SQL phải định nghĩa chúng.

### 2.1. Null không phải chuỗi rỗng hay số zero

Không đổi null thành `""`, `0`, `false` hoặc một ngày giả chỉ để tránh lỗi JDBC, trừ khi đó thật sự là quy ước dữ liệu đã thiết kế. Những giá trị này có thể mang nghĩa khác và làm mất thông tin.

Trong ví dụ PostgreSQL của bài học, chuỗi rỗng và SQL NULL là hai giá trị khác nhau. Không suy rộng quy tắc chuỗi rỗng đó cho mọi hệ quản trị; cần kiểm tra ngữ nghĩa của database mục tiêu.

### 2.2. Kiểu nguyên thủy không biểu diễn null

`int`, `long`, `boolean` không thể chứa Java null. Nếu dữ liệu có thể vắng mặt, dùng wrapper phù hợp như `Integer`, `Long`, `Boolean`.

Ví dụ `Boolean active` có thể biểu diễn ba trạng thái: không cung cấp bộ lọc, lọc true, lọc false. Một trường `boolean` chỉ có true/false không thể tự biểu diễn trạng thái bỏ qua điều kiện.

Khi unbox một wrapper null thành primitive, lỗi có thể xuất hiện ngay trong Java trước khi JDBC được gọi. Thay `jdbcType` không sửa được lỗi unboxing đó.

## 3. MyBatis đi đến setNull như thế nào?

Với đường xử lý tham số JDBC thông thường, có thể hiểu theo mô hình:

1. MyBatis có SQL và danh sách parameter mappings của lần gọi.
2. Mỗi mapping chỉ ra đường dẫn giá trị, handler và kiểu JDBC nếu được khai báo.
3. `ParameterHandler` giải quyết giá trị từ parameter object hoặc tham số bổ sung của SQL động.
4. Nếu giá trị là null và mapping chưa có `jdbcType`, cấu hình `jdbcTypeForNull` được dùng làm kiểu dự phòng.
5. TypeHandler nhận giá trị và kiểu, rồi dùng API JDBC phù hợp.

```mermaid
flowchart TD
    A[Giá trị tham số và ParameterMapping] --> B{Giá trị có null không?}
    B -->|Không| C[TypeHandler xử lý giá trị thực tế]
    B -->|Có| D{Mapping có jdbcType không?}
    D -->|Có| E[Dùng kiểu đã khai báo]
    D -->|Không| F[Dùng jdbcTypeForNull]
    E --> G[TypeHandler và API JDBC setNull phù hợp]
    F --> G
    C --> H[PreparedStatement]
    G --> H
```

Trong cơ chế `BaseTypeHandler` thông thường, giá trị null đi theo nhánh gọi `PreparedStatement.setNull(index, sqlType)`. Giá trị không null đi vào `setNonNullParameter(...)` của handler.

Ở mức JDBC, đối chiếu khái niệm:

```java
// Giá trị chuỗi có dữ liệu.
preparedStatement.setString(1, "An");

// Giá trị null cho vị trí mang kiểu chuỗi.
preparedStatement.setNull(1, java.sql.Types.VARCHAR);
```

Đây là minh họa API JDBC, không phải mã cần chèn thủ công vào Mapper. MyBatis và handler thực hiện việc ràng buộc theo metadata.

### Vì sao non-null chạy được mà null lại lỗi?

Handler có thể dùng `setString`, `setBigDecimal` hoặc một setter tương ứng khi có giá trị. Với null, một mã kiểu tổng quát có thể không được driver chấp nhận trong ngữ cảnh đó. Hai lần gọi đi qua những nhánh JDBC khác nhau dù cùng statement.

Không kết luận rằng driver hỗ trợ mọi null chỉ vì đã kiểm tra một bộ tham số toàn giá trị khác null.

## 4. Khai báo jdbcType tại placeholder

```xml
INSERT INTO customer_profile (id, display_name, nickname, birth_date, credit_limit)
VALUES (
  #{id,jdbcType=BIGINT},
  #{displayName,jdbcType=VARCHAR},
  #{nickname,jdbcType=VARCHAR},
  #{birthDate,jdbcType=DATE},
  #{creditLimit,jdbcType=DECIMAL}
)
```

`jdbcType` dùng tên enum kiểu JDBC mà MyBatis hiểu. Nó không phải tên lớp Java hoặc mọi tên kiểu đặc thù trong DDL.

| Kiểu Java thường gặp | Kiểu JDBC thường dùng | Lưu ý |
| --- | --- | --- |
| `String` | `VARCHAR` | Chọn theo loại cột và API driver |
| `Integer` | `INTEGER` | Null khác số zero |
| `Long` | `BIGINT` | Cần phù hợp miền giá trị cột |
| `BigDecimal` | `DECIMAL` hoặc `NUMERIC` | Precision/scale thuộc thiết kế dữ liệu |
| `Boolean` | `BOOLEAN` hoặc kiểu tương ứng database hỗ trợ | Không mặc định mọi database lưu Boolean giống nhau |
| `LocalDate` | `DATE` | Cần handler/driver hỗ trợ ánh xạ ngày |
| `LocalDateTime` | `TIMESTAMP` | Không tự mang thông tin múi giờ |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` khi được hỗ trợ phù hợp | Xem cả semantics cột, handler và driver |
| `byte[]` | `VARBINARY` hoặc `BLOB` theo thiết kế | Không xem hai cơ chế lưu nhị phân là tương đương ở mọi driver |

Bảng là điểm bắt đầu để đối chiếu, không phải quy tắc đủ cho mọi database. Với kiểu riêng như JSON, UUID, array hoặc kiểu do người dùng định nghĩa, cần xem cách driver và TypeHandler biểu diễn chúng.

### 4.1. javaType và jdbcType giải quyết việc khác nhau

Có thể khai báo thêm kiểu Java khi thật sự cần, chẳng hạn đầu vào map không cung cấp đủ metadata:

```xml
#{nickname,javaType=java.lang.String,jdbcType=VARCHAR}
```

`javaType` hỗ trợ chọn hoặc mô tả kiểu Java. `jdbcType` mô tả kiểu JDBC dùng trong cơ chế binding. Chỉ thêm `javaType` không bảo đảm thay thế được nhu cầu kiểu JDBC cho null ở driver đang dùng.

Với JavaBean có getter rõ kiểu, MyBatis thường đã có thông tin kiểu Java. Không cần thêm mọi thuộc tính vào mọi placeholder chỉ để làm XML dài hơn.

### 4.2. jdbcType không thay đổi DDL hay validation

`jdbcType=VARCHAR` không làm cột `NOT NULL` cho phép null. Nếu null được ràng buộc đúng mà database từ chối vì ràng buộc dữ liệu, đó là một lớp lỗi khác với mã kiểu JDBC không hợp lệ.

Tương tự, `jdbcType=DECIMAL` không tự kiểm tra số tiền không âm hay làm tròn theo nghiệp vụ. Handler và database có thể chuyển đổi hoặc báo lỗi, nhưng ứng dụng vẫn cần hợp đồng dữ liệu phù hợp.

### 4.3. Kiểu chuỗi và Unicode

Không mặc định mọi String phải dùng `NVARCHAR`, hoặc mọi `VARCHAR` đều làm mất tiếng Việt. Khả năng lưu văn bản phụ thuộc database, encoding, loại cột và driver.

Chọn loại cột và kiểu JDBC theo nền tảng thực tế. Kiểm tra dữ liệu có dấu cùng đầu vào null khi xác minh một ánh xạ văn bản.

## 5. jdbcTypeForNull: kiểu dự phòng toàn cục

```xml
<settings>
  <setting name="jdbcTypeForNull" value="OTHER"/>
</settings>
```

`OTHER` là giá trị mặc định thường dùng của cấu hình MyBatis cho thuộc tính này. Nó tương ứng `java.sql.Types.OTHER`, có mã số `1111`.

Setting được dùng trên đường chuẩn khi giá trị null và parameter mapping không có kiểu JDBC cụ thể. Nếu placeholder đã khai báo `jdbcType=VARCHAR`, kiểu tại mapping được ưu tiên cho tham số đó.

### 5.1. OTHER không phải kiểu null phổ quát

Một số driver chấp nhận `OTHER` trong nhiều tình huống, những driver hoặc kiểu cột khác có thể từ chối. Nếu lỗi chỉ xuất hiện với tham số null và thông báo có kiểu `1111`, hãy kiểm tra xem đường xử lý có đang dùng `Types.OTHER` hay không.

Không suy ra rằng `OTHER` lúc nào cũng sai: nó còn có ý nghĩa trong các ánh xạ đặc thù của một số database. Vấn đề là sự phù hợp với tham số và driver cụ thể.

### 5.2. Đổi toàn cục cần xét toàn bộ cấu hình

Một cấu hình thay thế có thể là:

```xml
<settings>
  <setting name="jdbcTypeForNull" value="NULL"/>
</settings>
```

Đây là một lựa chọn cần xác minh với driver mục tiêu, không phải bản sửa đúng cho mọi ứng dụng. `NULL` là mã kiểu JDBC tổng quát; không thay thế đầy đủ việc biết cột là chuỗi, ngày, số hay kiểu riêng.

Đặt toàn cục thành `VARCHAR` có thể giúp một câu lệnh chuỗi nhưng tạo rủi ro ở tham số số, ngày hoặc kiểu đặc thù. Khi một placeholder biết rõ cột và kiểu tương ứng, khai báo cục bộ thường thể hiện hợp đồng rõ hơn.

| Lựa chọn | Phạm vi tác động | Nên dùng khi |
| --- | --- | --- |
| `jdbcType` tại placeholder | Một tham số của một statement | Biết rõ kiểu cần ràng buộc |
| `jdbcTypeForNull` | Mọi tham số null chưa có kiểu cụ thể trong Configuration đó | Có chính sách đã được xác minh cho driver/cấu hình |
| TypeHandler tùy biến | Nhóm kiểu hoặc mapping đã đăng ký | API chuyển đổi tiêu chuẩn chưa đủ |

Setting thuộc `Configuration` của factory. Với nhiều nguồn dữ liệu và driver khác nhau, không giả định một thay đổi trên factory A tự phù hợp hoặc tự áp dụng cho factory B.

## 6. Ba thiết kế khác nhau cho bộ lọc null

### 6.1. Null nghĩa là bỏ qua bộ lọc

```xml
<select id="search" resultMap="profileMap">
  SELECT id, display_name, nickname, birth_date, credit_limit
  FROM customer_profile
  <where>
    <if test="nickname != null">
      nickname = #{nickname,jdbcType=VARCHAR}
    </if>
  </where>
</select>
```

Đây là fragment minh họa giả định đã có result map phù hợp. Truyền nickname null nghĩa là không có điều kiện nickname, không phải chỉ tìm những dòng có nickname NULL. Với truy vấn thực tế, vẫn phải giữ điều kiện phạm vi bắt buộc và giới hạn kết quả theo hợp đồng ứng dụng.

### 6.2. Null nghĩa là tìm các dòng có SQL NULL

```xml
<choose>
  <when test="nickname != null">
    WHERE nickname = #{nickname,jdbcType=VARCHAR}
  </when>
  <otherwise>
    WHERE nickname IS NULL
  </otherwise>
</choose>
```

Đây là hai hình dạng SQL khác nhau. Nhánh null không có placeholder nickname, nên ở vị trí đó không còn vấn đề ràng buộc một giá trị null.

### 6.3. Null là đầu vào không hợp lệ

Nếu tìm theo khóa hoặc một định danh bắt buộc, có thể từ chối null trước khi gọi Mapper. Không âm thầm bỏ điều kiện ID để biến truy vấn một bản ghi thành truy vấn rộng.

Ba thiết kế trên đều có thể đúng ở những API khác nhau. Chọn một ý nghĩa và thể hiện trong hợp đồng; không mong một `jdbcType` tự quyết định ý định nghiệp vụ.

## 7. Ví dụ đầy đủ về tham số nullable

Ví dụ sử dụng PostgreSQL và Java có API `java.time`. Để thực thi trong ứng dụng riêng, cần MyBatis có handler tương ứng, JDBC driver và factory/DataSource phù hợp.

### 7.1. Schema minh họa

```sql
CREATE TABLE customer_profile (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    nickname VARCHAR(100),
    birth_date DATE,
    credit_limit NUMERIC(18, 2) CHECK (credit_limit >= 0),
    note VARCHAR(200) DEFAULT 'Chưa có ghi chú'
);

INSERT INTO customer_profile
    (id, display_name, nickname, birth_date, credit_limit)
VALUES
    (1, 'Nguyễn Minh An', 'An', DATE '2000-05-10', 1000000.00),
    (2, 'Trần Thu Hà', NULL, NULL, NULL);
```

`display_name` bắt buộc, còn nickname, ngày sinh và hạn mức có thể NULL. Cột `note` có mặc định, được dùng để phân biệt bỏ cột với truyền NULL ở phần sau.

### 7.2. JavaBean

```java
package example.mybatis;

import java.math.BigDecimal;
import java.time.LocalDate;

public class CustomerProfile {
    private Long id;
    private String displayName;
    private String nickname;
    private LocalDate birthDate;
    private BigDecimal creditLimit;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getNickname() {
        return nickname;
    }

    public void setNickname(String nickname) {
        this.nickname = nickname;
    }

    public LocalDate getBirthDate() {
        return birthDate;
    }

    public void setBirthDate(LocalDate birthDate) {
        this.birthDate = birthDate;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }
}
```

Các kiểu tham chiếu cho phép biểu diễn dữ liệu không có giá trị. `creditLimit=null` và `creditLimit=BigDecimal.ZERO` là hai trạng thái khác nhau.

### 7.3. Mapper interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerProfileMapper {
    int insert(CustomerProfile profile);

    CustomerProfile findById(@Param("id") long id);

    List<CustomerProfile> findByNickname(@Param("nickname") String nickname);

    int updateOptionalFields(
            @Param("id") long id,
            @Param("nickname") String nickname,
            @Param("birthDate") LocalDate birthDate,
            @Param("creditLimit") BigDecimal creditLimit);
}
```

Hợp đồng `updateOptionalFields` là **thay cả ba giá trị**, trong đó null nghĩa là gán SQL NULL. Đây không phải phương thức PATCH mà null tự mang nghĩa giữ nguyên.

Hợp đồng `findByNickname(null)` là tìm những dòng nickname NULL. Một API muốn bỏ qua bộ lọc khi null cần statement khác hoặc một hợp đồng điều kiện rõ ràng hơn.

### 7.4. Mapper XML

Đặt tài nguyên tại `mapper/CustomerProfileMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerProfileMapper">
  <resultMap id="profileMap" type="example.mybatis.CustomerProfile">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="nickname" column="nickname"/>
    <result property="birthDate" column="birth_date"/>
    <result property="creditLimit" column="credit_limit"/>
  </resultMap>

  <sql id="profileColumns">
    id, display_name, nickname, birth_date, credit_limit
  </sql>

  <insert id="insert">
    INSERT INTO customer_profile
      (id, display_name, nickname, birth_date, credit_limit)
    VALUES
      (#{id,jdbcType=BIGINT},
       #{displayName,jdbcType=VARCHAR},
       #{nickname,jdbcType=VARCHAR},
       #{birthDate,jdbcType=DATE},
       #{creditLimit,jdbcType=DECIMAL})
  </insert>

  <select id="findById" resultMap="profileMap">
    SELECT <include refid="profileColumns"/>
    FROM customer_profile
    WHERE id = #{id,jdbcType=BIGINT}
  </select>

  <select id="findByNickname" resultMap="profileMap">
    SELECT <include refid="profileColumns"/>
    FROM customer_profile
    <choose>
      <when test="nickname != null">
        WHERE nickname = #{nickname,jdbcType=VARCHAR}
      </when>
      <otherwise>
        WHERE nickname IS NULL
      </otherwise>
    </choose>
    ORDER BY id
  </select>

  <update id="updateOptionalFields">
    UPDATE customer_profile
    SET nickname = #{nickname,jdbcType=VARCHAR},
        birth_date = #{birthDate,jdbcType=DATE},
        credit_limit = #{creditLimit,jdbcType=DECIMAL}
    WHERE id = #{id,jdbcType=BIGINT}
  </update>
</mapper>
```

Trong cấu hình core đã có environment/DataSource, đăng ký:

```xml
<mappers>
  <mapper resource="mapper/CustomerProfileMapper.xml"/>
</mappers>
```

Các tham số nullable quan trọng đã có kiểu cục bộ. Không cần đổi toàn cục `jdbcTypeForNull` chỉ để ví dụ này dựa vào một mã kiểu chung cho mọi cột.

### 7.5. Insert có null và đọc lại

```java
CustomerProfile profile = new CustomerProfile();
profile.setId(1001L);
profile.setDisplayName("Lê Minh Anh");
profile.setNickname(null);
profile.setBirthDate(null);
profile.setCreditLimit(null);

try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.SIMPLE, false)) {
    try {
        CustomerProfileMapper mapper =
                session.getMapper(CustomerProfileMapper.class);
        int inserted = mapper.insert(profile);
        if (inserted != 1) {
            throw new IllegalStateException("Không insert đúng một hồ sơ");
        }

        CustomerProfile stored = mapper.findById(1001L);
        if (stored == null || stored.getNickname() != null
                || stored.getBirthDate() != null
                || stored.getCreditLimit() != null) {
            throw new IllegalStateException("Kết quả null không đúng hợp đồng");
        }

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

`factory` là factory đã được ứng dụng tạo. ID `1001` cần chưa tồn tại trong lần thử. Ví dụ đọc trong cùng giao dịch để kiểm tra dữ liệu đã được ghi; khi cần xác minh dữ liệu sau commit từ một kết nối khác, thiết kế thêm bước đọc bằng session mới.

Ví dụ chọn executor SIMPLE để số dòng cập nhật có ý nghĩa ngay tại lời gọi. Với BATCH, cần xác minh ở thời điểm flush/commit thích hợp.

### 7.6. Xóa giá trị tùy chọn bằng null

```java
int changed = mapper.updateOptionalFields(
        1L,
        null,
        java.time.LocalDate.of(2000, 5, 10),
        null);
```

Theo hợp đồng, nickname và credit limit được gán NULL; ngày sinh giữ giá trị được truyền vào. Nếu ý định là chỉ đổi nickname mà giữ nguyên các trường khác, dùng một API chuyên biệt hoặc mô hình PATCH, không truyền null đại diện cho giữ nguyên vào phương thức này.

Lời gọi thay đổi dữ liệu vẫn cần ranh giới giao dịch phù hợp. Binding đúng không đồng nghĩa đã commit hoặc bỏ qua được ràng buộc của database.

## 8. Phân biệt gán NULL, giữ nguyên và giá trị mặc định

### 8.1. Bỏ cột khỏi INSERT khác truyền NULL

Với cột `note` có mặc định ở schema ví dụ:

```sql
-- Không chỉ định note: database có thể áp dụng mặc định đã khai báo.
INSERT INTO customer_profile (id, display_name)
VALUES (2001, 'Hồ sơ A');

-- Chỉ định rõ SQL NULL: đây là một giá trị được gửi cho cột.
INSERT INTO customer_profile (id, display_name, note)
VALUES (2002, 'Hồ sơ B', NULL);
```

Trong PostgreSQL của ví dụ, hồ sơ A nhận mặc định, hồ sơ B có note NULL. Không kỳ vọng `jdbcType=VARCHAR` hoặc `jdbcTypeForNull=NULL` tự kích hoạt default thay cho giá trị NULL được gửi.

Từ khóa SQL `DEFAULT` cũng không phải một String để truyền qua `#{note}`. Ràng buộc chuỗi `"DEFAULT"` là gửi dữ liệu chuỗi; muốn dùng từ khóa phải thiết kế câu SQL tương ứng.

### 8.2. PATCH cần trạng thái hiện diện

Một trường nullable đơn không biểu diễn đầy đủ ba ý định:

| Đầu vào có trường không? | Giá trị | Ý định |
| --- | --- | --- |
| Không | Không áp dụng | Giữ nguyên dữ liệu |
| Có | null | Gán SQL NULL |
| Có | Khác null | Gán giá trị mới |

Có thể dùng DTO chứa cờ như `nicknameSpecified`, `birthDateSpecified`, kèm các giá trị nullable. Lớp đọc request cần giữ được thông tin hiện diện khi chuyển sang DTO.

Một fragment XML thay thế có thể là:

```xml
<update id="patchOptionalFields">
  UPDATE customer_profile
  <set>
    <if test="patch.nicknameSpecified">
      nickname = #{patch.nickname,jdbcType=VARCHAR},
    </if>
    <if test="patch.birthDateSpecified">
      birth_date = #{patch.birthDate,jdbcType=DATE},
    </if>
  </set>
  WHERE id = #{id,jdbcType=BIGINT}
</update>
```

Đoạn này giả định có hợp đồng Mapper với tham số `id`, `patch` và DTO có các getter tương ứng. Trước khi gọi, service phải bảo đảm patch tồn tại và có ít nhất một cờ cập nhật; nếu không, `<set>` không tạo được mệnh đề SET hữu dụng. Có thể từ chối hoặc xử lý no-op ở service theo hợp đồng ứng dụng.

Không dùng điều kiện `patch.nickname != null` nếu API cần khả năng xóa nickname. Điều kiện đó chỉ chọn giá trị khác null và làm mất ý định gán NULL.

### 8.3. COALESCE là quyết định ngữ nghĩa

```sql
SET nickname = COALESCE(?, nickname)
```

Cách viết này mang nghĩa giá trị null thì giữ nickname cũ. Nó phù hợp nếu đó là hợp đồng mong muốn, nhưng không còn biểu diễn thao tác xóa nickname bằng null.

Tương tự, thay NULL bằng một chuỗi giả trong cả hai vế so sánh có thể làm hai trạng thái khác nhau trở thành như nhau. Không dùng `COALESCE` chỉ để che việc chưa quyết định ý nghĩa của null.

## 9. TypeHandler tùy biến và kiểu riêng của database

### 9.1. Null không đi qua setNonNullParameter

Nếu handler kế thừa `BaseTypeHandler`, phần triển khai `setNonNullParameter(...)` chỉ xử lý giá trị khác null theo đường chuẩn. Viết thêm kiểm tra null bên trong phương thức đó không tự sửa nhánh null mà lớp cơ sở đã xử lý trước.

Nếu driver hoặc kiểu dữ liệu cần thao tác đặc biệt khi null, cần xem metadata `jdbcType` và đường xử lý null của handler ở API phù hợp. Không chỉ sửa đoạn chuyển đổi giá trị khác null rồi kết luận đã hỗ trợ cả hai trường hợp.

### 9.2. OTHER không tự mô tả mọi kiểu riêng

Kiểu UUID, JSON, array hoặc kiểu người dùng định nghĩa có thể cần object mang thông tin loại riêng, API JDBC cụ thể hoặc handler do ứng dụng cung cấp.

Chỉ đặt `jdbcType=OTHER` không bảo đảm mọi kiểu đó đều được gửi đúng. Tên kiểu trong DDL, kiểu Java, handler, mã JDBC và hành vi driver phải khớp với nhau.

Với một kiểu đặc thù, xác định rõ cả hai đường:

- Giá trị có dữ liệu được gửi bằng API và biểu diễn nào.
- Giá trị null được gửi bằng kiểu hoặc cơ chế nào mà driver chấp nhận.

Đăng ký handler ở đúng Configuration trước khi sử dụng. Nếu nhiều factory dùng driver khác nhau, đánh giá tính phù hợp cho từng nguồn dữ liệu thay vì coi một handler là giải pháp toàn cục mặc định.

## 10. Đọc SQL NULL về Java

Bài học tập trung vào tham số, nhưng chiều đọc cũng cần hợp đồng nhất quán. Với JDBC, getter kiểu nguyên thủy như `getInt` cần xét `wasNull()` để phân biệt SQL NULL với giá trị zero:

```java
int raw = resultSet.getInt("optional_count");
Integer value = resultSet.wasNull() ? null : raw;
```

Các handler dựng sẵn thích hợp của MyBatis xử lý việc đọc null theo kiểu tương ứng. Khi viết handler riêng, cần kiểm tra chiều đọc bên cạnh chiều ghi.

Chọn wrapper hoặc kiểu tham chiếu cho thuộc tính nullable. Nếu đặt một cột nullable vào primitive, dữ liệu không có giá trị có thể bị che bởi giá trị khởi tạo mặc định hoặc gây vấn đề tùy đường ánh xạ; đó không phải một mô hình giữ nguyên thông tin null.

`callSettersOnNulls` là setting liên quan việc gọi setter/ghi giá trị null khi ánh xạ kết quả. Nó không điều khiển `PreparedStatement.setNull` của tham số đầu vào và không thay thế `jdbcTypeForNull`.

Một kết quả truy vấn không có dòng cũng khác với một dòng tồn tại nhưng một cột là NULL. Trong ví dụ, `findById` có thể trả đối tượng với nickname null; nếu không có ID thì không có hồ sơ để đọc. Đừng gộp hai tình huống đó vào cùng một ý nghĩa nghiệp vụ.

## 11. Chẩn đoán lỗi theo đúng tầng

### 11.1. Bắt đầu từ statement và vị trí tham số

Ghi nhận statement ID, vị trí tham số được báo lỗi, đường dẫn property, kiểu Java đã biết và jdbcType được khai báo. Đối chiếu SQL đã xử lý động vì thứ tự placeholder có thể thay đổi theo đầu vào.

Đừng chỉ nhìn cột thứ ba trong danh sách INSERT rồi mặc định nó luôn tương ứng tham số thứ ba trong mọi statement khác. Một giá trị có thể được dùng nhiều lần; nhánh SQL động cũng có thể thêm/bớt placeholder.

### 11.2. Phân biệt null thật với không tìm được giá trị

Một khóa có tồn tại và mang giá trị null khác với một tên tham số không tồn tại. Ví dụ XML viết `#{profile.nickname}` nhưng đối tượng gốc không có lớp bọc `profile` là lỗi binding.

Đổi `jdbcTypeForNull` không sửa tên `@Param`, getter thiếu hoặc đường dẫn tham số sai. Cần giải quyết được đúng giá trị trước khi chọn kiểu để gửi null.

### 11.3. Bảng khoanh vùng

| Triệu chứng | Cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Chỉ lỗi khi giá trị null | jdbcType tại mapping và kiểu dự phòng | Khai báo kiểu cụ thể, xác minh với driver |
| Thông báo có mã kiểu 1111 | Có đang dùng `Types.OTHER` không | Đối chiếu nhu cầu kiểu cột và handler |
| Parameter hoặc getter không tồn tại | Hình dạng đầu vào, @Param, đường dẫn | Sửa hợp đồng binding |
| Ràng buộc NOT NULL bị vi phạm | Null có được phép ở cột và nghiệp vụ không | Sửa validation hoặc thiết kế dữ liệu |
| Không có kết quả khi truyền null vào dấu bằng | Ngữ nghĩa SQL NULL | Chọn `IS NULL`, bỏ điều kiện hoặc từ chối đầu vào |
| Nhập null nhưng dữ liệu cũ vẫn còn | SQL dùng COALESCE hoặc bỏ trường khi null | Xem hợp đồng cập nhật/PATCH |
| Mong default nhưng nhận NULL | INSERT đã gửi rõ NULL cho cột | Bỏ cột hoặc dùng SQL default theo thiết kế |
| Null số/ngày lỗi sau khi đặt global VARCHAR | Kiểu dự phòng không phù hợp mọi cột | Khai báo kiểu tại từng mapping cần thiết |
| Non-null của kiểu riêng chạy nhưng null lỗi | Handler chỉ xử lý đường non-null | Kiểm tra riêng nhánh null và API driver |
| Đọc null thành zero/false ngoài dự kiến | Thuộc tính primitive hoặc handler đọc | Giữ kiểu nullable và xử lý wasNull phù hợp |

Đọc cả chuỗi nguyên nhân của ngoại lệ. MyBatis có thể bọc lỗi JDBC hoặc lỗi ánh xạ bằng ngoại lệ ở lớp ngoài; thông báo đầu tiên chưa đủ để xác định root cause.

Không ghi thông tin xác thực hoặc toàn bộ hồ sơ vào log để tìm lỗi kiểu null. Metadata statement, tên tham số, kiểu và trạng thái có/không có giá trị thường đủ cho bước khoanh vùng đầu tiên.

## 12. Cấu hình trong Spring Boot và nhiều driver

Với MyBatis starter phù hợp, một thuộc tính tương ứng có thể được biểu diễn như sau:

```properties
mybatis.configuration.jdbc-type-for-null=OTHER
```

Giá trị trên minh họa vị trí cấu hình, không phải đề xuất rằng mọi driver nên dùng OTHER. Khi sử dụng `config-location`, đặt setting trong nguồn cấu hình đã chọn và tránh cấu hình chồng lấn tùy ý với `mybatis.configuration.*`.

Spring quản lý DataSource và giao dịch không xóa yêu cầu về kiểu tham số JDBC. Mapper bean vẫn đi qua handler và driver thực tế.

Với nhiều factory tự cấu hình, cần xác nhận setting cuối cùng trên đúng factory:

```java
System.out.println(factory.getConfiguration().getJdbcTypeForNull());
```

Giá trị này chỉ là kiểu dự phòng. Muốn biết một tham số cụ thể sẽ dùng kiểu nào, còn phải xem parameter mapping của statement và handler tương ứng.

Nếu môi trường kiểm thử dùng một database/driver khác production, việc null chạy được ở kiểm thử chưa chứng minh production cũng chấp nhận cùng kiểu JDBC. Chọn các trường hợp kiểm tra với driver mục tiêu cho những đường dữ liệu quan trọng.

## 13. Ma trận kiểm tra hành vi

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Chuỗi có dữ liệu, có dấu tiếng Việt | Ghi/đọc đúng nội dung |
| Chuỗi null ở cột nullable | Driver chấp nhận và dữ liệu lưu là NULL |
| Chuỗi rỗng | Có hành vi đúng theo database và hợp đồng |
| Ngày có dữ liệu và ngày null | Handler cùng kiểu DATE xử lý cả hai đường |
| Số thập phân có dữ liệu và null | Giữ đúng giá trị, scale mong muốn và thông tin thiếu giá trị |
| Null ở cột NOT NULL | Được từ chối tại lớp phù hợp, không che thành dữ liệu giả |
| Bộ lọc null | Tìm NULL, bỏ qua hoặc báo lỗi đúng hợp đồng |
| PATCH thiếu trường so với trường null | Giữ nguyên và xóa dữ liệu được phân biệt |
| Insert bỏ cột so với truyền NULL | Default và NULL đúng thiết kế |
| Batch có phần tử null xen kẽ | Flush/commit và từng binding hoạt động đúng |
| Kiểu đặc thù | Handler xử lý cả null lẫn non-null trên driver thật |

Với batch, có thể thử cả thứ tự phần tử đầu null và phần tử đầu khác null. Mục tiêu là xác minh handler và đường chuẩn bị statement trong cấu hình thực tế, không suy luận rằng một lần chạy thành công đại diện cho mọi thứ tự dữ liệu.

Mock Mapper có thể xác nhận service truyền null đúng ý định, nhưng không chứng minh JDBC driver nhận mã kiểu đã chọn. Ngược lại, một bài kiểm tra JDBC chỉ chứng minh binding chưa đủ để xác nhận hợp đồng PATCH hay validation của service.

## 14. Bài tập thực hành

1. Áp dụng ví dụ trên database thử nghiệm. Insert một hồ sơ có nickname, birth date, credit limit đều null rồi đọc lại để xác nhận ba giá trị được giữ là null.
2. Thực hiện cùng statement với giá trị khác null, sau đó thay từng trường về null. Giải thích vì sao hai đường handler/JDBC cần được kiểm tra riêng.
3. So sánh `findByNickname(null)` với một truy vấn thiết kế null là bỏ qua bộ lọc. Viết rõ hai SQL và hai tập kết quả mong đợi.
4. Đối chiếu INSERT bỏ cột note với INSERT truyền note NULL. Giải thích vì sao đổi jdbcType không thay đổi quy tắc default.
5. Thiết kế DTO PATCH có trạng thái hiện diện và giá trị nullable. Bảo đảm yêu cầu không có trường cập nhật được xử lý trước khi tạo SET rỗng.
6. Chọn một tham số nullable chưa khai báo jdbcType, xem kiểu dự phòng của factory và xác minh với driver mục tiêu. Sau đó khai báo cục bộ kiểu phù hợp và đối chiếu hành vi.
7. Với handler tùy biến, chỉ ra đường xử lý null nằm ở đâu và vì sao thêm if-null trong `setNonNullParameter` chưa phải giải pháp đầy đủ.

Bài làm đạt yêu cầu khi bạn mô tả được ý nghĩa nghiệp vụ của null, parameter mapping dùng kiểu JDBC nào, driver nhận lệnh ràng buộc gì và dữ liệu được đọc lại ra sao. Bốn điểm đó giúp xử lý null nhất quán khi tiếp tục học SQL động, TypeHandler, giao dịch và batch.