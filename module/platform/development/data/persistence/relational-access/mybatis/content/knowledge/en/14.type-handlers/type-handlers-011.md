# Xử lý null khi chuyển đổi giá trị tùy biến

Một chính sách thử lại có thể dùng NULL để biểu đạt “kế thừa cấu hình chung”, số 0 để biểu đạt “không thử lại” và số dương để chỉ số lần thử lại tối đa. Nếu handler đọc một số nguyên rồi mặc định coi 0 là NULL, hai hành vi nghiệp vụ khác nhau đã bị gộp.

Trong chương **TypeHandler** của MYBATIS, xử lý NULL đúng cần phối hợp kiểu Java, phương thức JDBC, BaseTypeHandler, cấu hình binding và cách gán kết quả vào đối tượng. MyBatis hỗ trợ ứng dụng Java chủ động viết SQL và ánh xạ dữ liệu nhất quán, nhưng không tự lựa chọn ý nghĩa nghiệp vụ cho một giá trị vắng mặt.

Bài học xây dựng value object `RetryLimit` và handler đọc/ghi cột INTEGER. Ví dụ SQL dùng PostgreSQL; các quy tắc JDBC về getInt và wasNull là trọng tâm để giữ khác biệt giữa SQL NULL và số 0.

## 1. Bắt đầu bằng bảng ý nghĩa dữ liệu

Quy ước của ví dụ:

| Cột SQL retry_limit | Giá trị Java | Ý nghĩa |
|---|---|---|
| NULL | `retryLimit == null` | Kế thừa chính sách chung |
| `0` | `RetryLimit.of(0)` | Không thử lại |
| `3` | `RetryLimit.of(3)` | Cho phép tối đa ba lần thử lại |
| Số âm | Không hợp lệ | Lỗi dữ liệu, không tự đổi thành NULL hoặc 0 |

NULL không phải một value object có số bằng 0. Một đối tượng `RetryLimit` tồn tại luôn mang một số nguyên không âm theo hợp đồng.

Cần giữ được hai chiều:

```text
SQL NULL → Java null → SQL NULL
SQL 0    → RetryLimit(0) → SQL 0
SQL 3    → RetryLimit(3) → SQL 3
```

Nếu nghiệp vụ muốn áp dụng một giá trị mặc định khi NULL, nên xác định riêng thời điểm tính chính sách có hiệu lực. Giá trị lưu trữ và giá trị hiệu lực không nhất thiết là cùng một thông tin.

## 2. Những loại “không có” cần phân biệt

| Trạng thái | Điều nó thực sự biểu đạt |
|---|---|
| Tham số Java là NULL | Giá trị đầu vào vắng mặt hoặc một yêu cầu gán NULL theo hợp đồng |
| Cột SQL là NULL | Ô dữ liệu không có một giá trị thông thường |
| Request không gửi thuộc tính | Chưa chắc giống yêu cầu gửi thuộc tính NULL |
| SQL không chọn cột | Kết quả không cung cấp dữ liệu đó |
| Truy vấn không có hàng | Không có đối tượng kết quả tương ứng trong luồng thông thường |
| Chuyển đổi thất bại | Có vấn đề đọc dữ liệu, không phải trạng thái NULL hợp lệ |

Một handler chỉ quan sát giá trị mà JDBC trả ở một cột hoặc tham số. Nó không tự biết người dùng đã gửi trường nào trong request và không thể phục hồi một cột mà truy vấn không chọn.

Không dùng một giá trị NULL chung để che mọi trường hợp trên nếu tầng nghiệp vụ cần phân biệt chúng.

## 3. Vì sao getInt cần wasNull?

JDBC `getInt` trả kiểu primitive int. Kiểu này không biểu diễn được NULL, nên SQL NULL có thể được quan sát qua giá trị trả về 0 kết hợp trạng thái wasNull.

Cách đọc đúng:

```java
int raw = rs.getInt(columnName);
if (rs.wasNull()) {
    return null;
}
return RetryLimit.of(raw);
```

Cách đọc sai với hợp đồng của bài:

```java
int raw = rs.getInt(columnName);
return raw == 0 ? null : RetryLimit.of(raw);
```

Đoạn sai biến một số 0 thật trong bảng thành Java NULL. Ứng dụng có thể áp dụng cấu hình kế thừa thay vì tôn trọng yêu cầu không thử lại.

### wasNull nói về lần đọc cột gần nhất

Cần kiểm tra ngay sau getter liên quan:

```java
int raw = rs.getInt("retry_limit");
long policyId = rs.getLong("policy_id");
if (rs.wasNull()) {
    return null;
}
```

Trong đoạn trên, wasNull đang phản ánh lần đọc policy_id, không còn là dấu hiệu đáng tin cho retry_limit. Nếu policy_id không NULL, một retry_limit NULL có thể bị hiểu thành số 0.

Mỗi overload đọc theo tên, theo vị trí hoặc từ CallableStatement đều phải giữ cùng nguyên tắc này.

## 4. Giá trị trả về dạng đối tượng có cách nhận biết NULL khác

Một số phương thức JDBC trả kiểu tham chiếu có thể trả trực tiếp NULL, chẳng hạn getString, getBigDecimal hoặc getBytes theo hợp đồng tương ứng.

Ví dụ handler chuỗi có thể kiểm tra:

```java
String raw = rs.getString(columnName);
if (raw == null) {
    return null;
}
```

Điều đó không có nghĩa mọi getter đều có cùng cơ chế. Khi chọn phương thức JDBC, cần biết:

- Getter trả primitive hay kiểu tham chiếu.
- Driver hỗ trợ cách đọc nào cho loại cột.
- Giá trị nào là dữ liệu hợp lệ trong miền nghiệp vụ.
- Cách nhận biết SQL NULL mà không làm mất giá trị 0, FALSE hoặc mảng rỗng.

Một số môi trường hỗ trợ đọc object có kiểu qua JDBC. Dù chọn cách đó, vẫn phải xác định hỗ trợ driver và chính sách chuyển đổi. Ví dụ chính dùng getInt/wasNull để thể hiện rõ việc phân biệt hai trạng thái.

## 5. Value object RetryLimit

```java
package example.jobs;

public final class RetryLimit {
    private final int value;

    private RetryLimit(int value) {
        this.value = value;
    }

    public static RetryLimit of(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Số lần thử lại không được âm");
        }
        return new RetryLimit(value);
    }

    public int getValue() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof RetryLimit)) {
            return false;
        }
        RetryLimit that = (RetryLimit) other;
        return value == that.value;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(value);
    }

    @Override
    public String toString() {
        return "RetryLimit(" + value + ")";
    }
}
```

Value object không chứa một trường Integer nullable bên trong. Sự vắng mặt nằm ở tham chiếu `RetryLimit` của đối tượng chứa, còn một RetryLimit đã tạo có giá trị hợp lệ.

Thiết kế này giữ rõ:

```text
Không có RetryLimit riêng → kế thừa
Có RetryLimit với value 0 → quyết định rõ không thử lại
```

Một kiểu Java khác có thể chọn mô hình khác, nhưng cần giữ được cùng các trạng thái mà nghiệp vụ thật sự phân biệt.

## 6. Handler đầy đủ với ba đường đọc NULL

```java
package example.mybatis;

import example.jobs.RetryLimit;
import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(RetryLimit.class)
@MappedJdbcTypes(value = JdbcType.INTEGER, includeNullJdbcType = true)
public class RetryLimitTypeHandler extends BaseTypeHandler<RetryLimit> {

    @Override
    public void setNonNullParameter(
            PreparedStatement ps,
            int parameterIndex,
            RetryLimit parameter,
            JdbcType jdbcType) throws SQLException {
        ps.setInt(parameterIndex, parameter.getValue());
    }

    @Override
    public RetryLimit getNullableResult(
            ResultSet rs,
            String columnName) throws SQLException {
        int raw = rs.getInt(columnName);
        if (rs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    @Override
    public RetryLimit getNullableResult(
            ResultSet rs,
            int columnIndex) throws SQLException {
        int raw = rs.getInt(columnIndex);
        if (rs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    @Override
    public RetryLimit getNullableResult(
            CallableStatement cs,
            int columnIndex) throws SQLException {
        int raw = cs.getInt(columnIndex);
        if (cs.wasNull()) {
            return null;
        }
        return decode(raw);
    }

    private RetryLimit decode(int raw) throws SQLException {
        try {
            return RetryLimit.of(raw);
        } catch (IllegalArgumentException ex) {
            throw new SQLException(
                "Giá trị retry_limit không hợp lệ: " + raw,
                "22000",
                ex
            );
        }
    }
}
```

Các phương thức đọc kiểm tra NULL trước khi tạo value object. Số 0 hợp lệ được đưa vào RetryLimit.of(0), còn số âm gây lỗi chuyển đổi rõ ràng.

Handler không có field chứa dữ liệu của request, không mở truy vấn phụ và không đóng ResultSet hoặc statement. Vòng đời các tài nguyên JDBC đó do MyBatis và cơ chế giao dịch bao quanh quản lý.

Không dựa vào giả định lớp nền tự gọi wasNull thay cho toàn bộ logic của getNullableResult. Với handler tùy biến, hợp đồng đọc phải được triển khai rõ tại các đường đọc được sử dụng.

## 7. Chiều ghi NULL khác setNonNullParameter

Trong luồng MyBatis thông thường:

```text
Tham số RetryLimit khác NULL
    → setNonNullParameter
    → ps.setInt(...)

Tham số RetryLimit là NULL
    → cơ chế binding NULL của TypeHandler
    → JDBC setNull với loại phù hợp
```

Vì vậy, chỉ thêm một nhánh kiểm tra NULL bên trong setNonNullParameter không phải nơi giải quyết toàn bộ chính sách binding NULL.

Một placeholder rõ ràng:

```xml
#{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
```

cung cấp cả kiểu Java, JdbcType và handler tương ứng. Khi giá trị NULL, JdbcType.INTEGER cho JDBC biết loại tham số cần gán NULL.

Nếu không khai báo JdbcType ở placeholder, MyBatis còn có cấu hình `jdbcTypeForNull`. Giá trị mặc định thường là OTHER, nhưng không nên mặc định mọi driver và loại cột đều chấp nhận cùng một cách binding NULL đó.

Khai báo loại phù hợp tại tham số của cột INTEGER giúp hợp đồng cục bộ rõ hơn. Thay đổi jdbcTypeForNull toàn cục có thể ảnh hưởng nhiều mapper khác và cần được xem theo phạm vi thực tế.

## 8. includeNullJdbcType không có nghĩa là cột nullable

Annotation:

```java
@MappedJdbcTypes(value = JdbcType.INTEGER, includeNullJdbcType = true)
```

liên quan tới việc đăng ký handler và tra cứu khi JdbcType chưa được chỉ định cụ thể.

Nó không:

- Thêm quyền lưu NULL vào một cột NOT NULL.
- Tự gọi setNull đúng cho mọi placeholder thiếu thông tin kiểu.
- Tự kiểm tra wasNull trong handler.
- Biến giá trị 0 thành NULL.
- Làm một handler chưa đăng ký tự xuất hiện trong mọi Configuration.

Có hai thông tin độc lập:

| Thông tin | Ví dụ |
|---|---|
| Loại JDBC trong khóa tra cứu handler | INTEGER hoặc chưa được chỉ định |
| Giá trị dữ liệu của lần gọi | NULL, RetryLimit(0), RetryLimit(3) |

Giữ riêng hai khái niệm giúp tránh cấu hình annotation đúng nhưng xử lý dữ liệu NULL vẫn sai.

## 9. Schema và bean chứa giá trị nullable

### 9.1. Bảng job_policy

```sql
CREATE TABLE job_policy (
    policy_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    retry_limit INTEGER DEFAULT 3,
    CONSTRAINT ck_job_policy_retry_limit
        CHECK (retry_limit >= 0)
);

INSERT INTO job_policy (policy_id, tenant_id, retry_limit)
VALUES
    (1001, 1, NULL),
    (1002, 1, 0),
    (1003, 1, 3);
```

Cột cho phép NULL. CHECK không âm không thay thế NOT NULL trong PostgreSQL. Default 3 dùng khi một INSERT phù hợp bỏ cột hoặc yêu cầu DEFAULT; nó không tự thay một tham số NULL tường minh bằng 3.

### 9.2. JobPolicy

```java
package example.jobs;

public class JobPolicy {
    private Long id;
    private Long tenantId;
    private RetryLimit retryLimit;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public RetryLimit getRetryLimit() {
        return retryLimit;
    }

    public void setRetryLimit(RetryLimit retryLimit) {
        this.retryLimit = retryLimit;
    }
}
```

Thuộc tính retryLimit không tự khởi tạo một giá trị mặc định. Vì vậy, Java NULL có thể tiếp tục biểu diễn trạng thái kế thừa sau khi đọc SQL NULL.

Nếu cần tính số lần thử lại có hiệu lực, dịch vụ có thể kết hợp chính sách riêng và cấu hình chung tại một bước rõ ràng, thay vì thay đổi dữ liệu thô trong setter hoặc handler.

## 10. Mapper giữ chính sách NULL ở cả hai chiều

Interface:

```java
package example.jobs;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface JobPolicyMapper {
    int insert(JobPolicy policy);

    JobPolicy findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    int updateRetryLimit(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id,
        @Param("retryLimit") RetryLimit retryLimit
    );

    List<JobPolicy> findByRetryLimit(
        @Param("tenantId") Long tenantId,
        @Param("retryLimit") RetryLimit retryLimit
    );
}
```

XML:

```xml
<mapper namespace="example.jobs.JobPolicyMapper">
    <resultMap id="jobPolicyMap"
               type="example.jobs.JobPolicy"
               autoMapping="false">
        <id property="id" column="policy_id"/>
        <result property="tenantId" column="tenant_id"/>
        <result property="retryLimit"
                column="retry_limit"
                javaType="example.jobs.RetryLimit"
                jdbcType="INTEGER"
                typeHandler="example.mybatis.RetryLimitTypeHandler"/>
    </resultMap>

    <insert id="insert" parameterType="example.jobs.JobPolicy">
        INSERT INTO job_policy (policy_id, tenant_id, retry_limit)
        VALUES (
            #{id},
            #{tenantId},
            #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
        )
    </insert>

    <select id="findById" resultMap="jobPolicyMap">
        SELECT policy_id, tenant_id, retry_limit
        FROM job_policy
        WHERE tenant_id = #{tenantId}
          AND policy_id = #{id}
    </select>

    <update id="updateRetryLimit">
        UPDATE job_policy
        SET retry_limit = #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
        WHERE tenant_id = #{tenantId}
          AND policy_id = #{id}
    </update>

    <select id="findByRetryLimit" resultMap="jobPolicyMap">
        SELECT policy_id, tenant_id, retry_limit
        FROM job_policy
        WHERE tenant_id = #{tenantId}
        <choose>
            <when test="retryLimit == null">
                AND retry_limit IS NULL
            </when>
            <otherwise>
                AND retry_limit = #{retryLimit,javaType=example.jobs.RetryLimit,jdbcType=INTEGER,typeHandler=example.mybatis.RetryLimitTypeHandler}
            </otherwise>
        </choose>
        ORDER BY policy_id
    </select>
</mapper>
```

Handler được chọn cục bộ ở cả tham số và resultMap. Nếu đăng ký handler theo kiểu ở Configuration, có thể tổ chức khai báo gọn hơn, nhưng vẫn cần xác minh các vị trí sử dụng có cùng quy tắc.

NULL ở updateRetryLimit có nghĩa chủ động đặt về kế thừa. NULL ở findByRetryLimit có nghĩa tìm các hàng đang kế thừa. Hai ý nghĩa được thể hiện trong SQL của từng phương thức.

## 11. callSettersOnNulls và giá trị khởi tạo của bean

Handler trả NULL đúng chưa phải điểm cuối của quá trình ánh xạ. MyBatis còn phải quyết định gán kết quả đó vào đối tượng.

Theo cấu hình thông thường, `callSettersOnNulls` không bật. Một setter không nhất thiết được gọi khi giá trị đọc là NULL.

Xét một biến thể bean có:

```java
private RetryLimit retryLimit = RetryLimit.of(3);
```

Nếu handler đọc SQL NULL và trả NULL nhưng setter không được gọi, thuộc tính có thể vẫn giữ RetryLimit(3). Kết quả Java không còn biểu diễn chính sách kế thừa của dữ liệu nguồn.

Các hướng thiết kế cần được cân nhắc rõ:

- Giữ bean đọc với thuộc tính nullable không có giá trị khởi tạo thay thế, như ví dụ chính.
- Nếu hợp đồng cần gọi setter cho NULL, xem cấu hình `callSettersOnNulls` và ảnh hưởng tới các mapper khác.
- Tính giá trị mặc định có hiệu lực ở tầng xử lý riêng thay vì trộn vào trạng thái dữ liệu thô.

Cấu hình nếu ứng dụng lựa chọn:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

Thiết lập này không cho phép gán NULL vào primitive. Nó cũng không sửa handler đã làm mất sự khác nhau giữa SQL NULL và 0 trước đó.

## 12. Không có hàng khác hàng có cột NULL

Với findById của ví dụ:

```text
Không có policy_id
    → không có JobPolicy kết quả.

Có policy_id, retry_limit NULL
    → có JobPolicy với id và tenantId, retryLimit NULL.
```

Truy vấn chọn ID không NULL giúp sự tồn tại của bản ghi rõ ràng. Nếu chỉ chọn một cột nullable rồi trả một giá trị đơn, không có hàng và có hàng chứa NULL có thể cùng xuất hiện thành Java NULL tại điểm gọi.

Nếu nghiệp vụ cần phân biệt, chọn một cấu trúc kết quả có định danh hoặc thông tin hiện diện tương ứng.

Trong LEFT JOIN, không dùng retry_limit làm cột duy nhất quyết định sự tồn tại của một đối tượng con nếu NULL là trạng thái hợp lệ của chính sách. Một `notNullColumn` thích hợp thường cần dựa trên khóa của bản ghi con trong hợp đồng đó.

## 13. SQL có thể đã biến đổi NULL trước khi handler đọc

Ví dụ:

```sql
SELECT COALESCE(retry_limit, 3) AS retry_limit
FROM job_policy;
```

Handler không còn nhìn thấy SQL NULL cho những hàng đó. JDBC trả số 3 và wasNull là false cho biểu thức kết quả.

Đây có thể là một projection giá trị có hiệu lực hợp lệ, nhưng nó không còn giữ trạng thái dữ liệu thô của retry_limit.

Cần đặt tên và DTO theo ý nghĩa phù hợp, chẳng hạn phân biệt:

```text
configuredRetryLimit → có thể NULL, nghĩa là kế thừa
effectiveRetryLimit  → số đã áp dụng quy tắc kế thừa
```

Không thêm COALESCE chỉ để tránh xử lý NULL rồi kỳ vọng mapper vẫn phân biệt được nguồn ban đầu. Một khi SQL đã gộp trạng thái, handler không tự khôi phục thông tin đó.

Tương tự, INSERT bỏ cột để dùng default và INSERT truyền NULL tường minh không phải cùng thao tác. Mapper chính luôn truyền retry_limit; khi giá trị Java NULL, nó yêu cầu lưu SQL NULL, không yêu cầu default 3.

## 14. Cập nhật từng phần cần giữ ý định NULL

Nếu một API PATCH định nghĩa:

```text
Không gửi retryLimit → giữ nguyên
Gửi retryLimit NULL → trở về kế thừa
Gửi retryLimit 0 → tắt thử lại
```

một DTO chỉ có một thuộc tính RetryLimit nullable chưa chắc giữ đủ thông tin. Cần presence flag, cấu trúc patch có trạng thái hoặc Map được kiểm tra key một cách có chủ đích.

Nếu viết:

```xml
<if test="retryLimit != null">
    retry_limit = #{retryLimit},
</if>
```

thì không tạo được phép gán NULL để trở về kế thừa. Đây là vấn đề chọn đoạn SQL, không phải lỗi của getNullableResult hay setNonNullParameter.

Phương thức updateRetryLimit trong bài tránh mơ hồ bằng hợp đồng riêng: mỗi lần gọi là một yêu cầu gán giá trị này, kể cả NULL. Một phương thức PATCH nhiều trường cần mô hình ý định đầy đủ hơn ở tầng trên.

Không dùng COALESCE(tham_so, cot_cu) nếu cần hỗ trợ xóa giá trị về NULL; biểu thức đó thường giữ giá trị cũ khi tham số NULL, làm mất ý định trở về kế thừa.

## 15. Giá trị không hợp lệ và lỗi JDBC không phải NULL

Handler không nên làm:

```java
try {
    // Đọc và chuyển đổi.
} catch (Exception ex) {
    return null;
}
```

Cách này gộp SQL NULL, số âm không hợp lệ, lỗi driver và lỗi đọc cột vào cùng một trạng thái kế thừa.

Handler của bài trả NULL chỉ khi JDBC xác nhận SQL NULL. Một số âm có dữ liệu thật nhưng không thuộc miền RetryLimit, nên decode báo lỗi và giữ nguyên nguyên nhân.

Ràng buộc CHECK trong bảng ví dụ ngăn dữ liệu âm được ghi trực tiếp. Một projection độc lập có thể phục vụ quan sát lỗi đọc mà không sửa schema:

```sql
SELECT
    9999 AS policy_id,
    1 AS tenant_id,
    -1 AS retry_limit;
```

Khi ánh xạ qua jobPolicyMap, handler cần phát hiện dữ liệu không hợp lệ thay vì biến nó thành NULL hay RetryLimit(0).

Việc tầng dịch vụ xử lý lỗi và rollback giao dịch thế nào thuộc ranh giới giao dịch. Handler chỉ truyền lỗi chuyển đổi, không tự kiểm soát toàn bộ transaction.

## 16. Quan sát vòng ghi–đọc với NULL, 0 và số dương

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và nạp mapper:

```java
RetryLimit[] values = {
    null,
    RetryLimit.of(0),
    RetryLimit.of(5)
};

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    JobPolicyMapper mapper = session.getMapper(JobPolicyMapper.class);

    for (int i = 0; i < values.length; i++) {
        JobPolicy policy = new JobPolicy();
        policy.setId(2001L + i);
        policy.setTenantId(1L);
        policy.setRetryLimit(values[i]);

        if (mapper.insert(policy) != 1) {
            throw new IllegalStateException("Không thêm được chính sách");
        }
    }
    session.commit();
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    JobPolicyMapper mapper = session.getMapper(JobPolicyMapper.class);
    JobPolicy inherited = mapper.findById(1L, 2001L);
    JobPolicy disabled = mapper.findById(1L, 2002L);
    JobPolicy explicit = mapper.findById(1L, 2003L);

    if (inherited == null || disabled == null || explicit == null) {
        throw new IllegalStateException("Thiếu bản ghi thực hành");
    }

    System.out.println(inherited.getRetryLimit() == null);
    System.out.println(RetryLimit.of(0).equals(disabled.getRetryLimit()));
    System.out.println(RetryLimit.of(5).equals(explicit.getRetryLimit()));
}
```

Cả ba phép đối chiếu cần cho true theo hợp đồng. Đọc lại từ session mới giúp quan sát dữ liệu đã lưu, thay vì chỉ xác nhận ba thuộc tính của đối tượng đầu vào vẫn giữ nguyên trong bộ nhớ.

Nếu tích hợp Spring Boot với MyBatis-Spring, có thể tổ chức bước đọc/ghi trong các dịch vụ quản lý giao dịch. Không đưa logic mở session hoặc commit vào handler để thay cho cơ chế đó.

## 17. Những trường hợp cần xác minh riêng

| Trường hợp | Kết quả cần giữ |
|---|---|
| SQL NULL ở đường đọc theo tên | Java NULL |
| SQL NULL ở đường đọc theo vị trí | Java NULL |
| SQL NULL từ CallableStatement | Java NULL |
| SQL 0 | RetryLimit(0), không phải NULL |
| SQL số dương | Đúng giá trị được khai báo |
| SQL số âm ở projection lỗi | Lỗi chuyển đổi, không tự mặc định |
| Tham số Java NULL | Binding NULL bằng loại phù hợp |
| Bean có giá trị khởi tạo | Không che SQL NULL ngoài ý định |
| SQL có COALESCE | Biết rõ đang đọc dữ liệu thô hay giá trị hiệu lực |
| PATCH không gửi trường | Không nhầm với yêu cầu gán NULL |

Ngoài kết quả của hàm decode, cần quan sát việc handler thật sự được chọn trong parameter/result mapping. Một helper đúng chưa chứng minh một mapper đang sử dụng helper đó.

## 18. Lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| NULL và 0 đều thành kế thừa | Handler có đang dùng raw == 0 thay cho wasNull không |
| SQL NULL lại thành RetryLimit(0) | Có quên wasNull hoặc kiểm tra sau một getter khác không |
| Handler trả NULL nhưng bean giữ 3 | Giá trị khởi tạo và callSettersOnNulls |
| Ghi NULL bị driver từ chối kiểu | JdbcType của placeholder và jdbcTypeForNull đang được dùng |
| Annotation có includeNullJdbcType nhưng NULL vẫn sai | Có đang nhầm đăng ký handler với xử lý dữ liệu NULL không |
| Không thể đặt chính sách về kế thừa | Điều kiện SQL động có bỏ qua tham số NULL không |
| Tìm retry_limit bằng NULL không có hàng | Có cần nhánh IS NULL thay vì phép bằng không |
| Số âm thành NULL | Có catch lỗi quá rộng rồi trả NULL không |
| Tưởng NULL được lưu nhưng đọc ra 3 | INSERT có bỏ cột/default hoặc SELECT có COALESCE không |
| Chính sách có thật bị mất trong LEFT JOIN | Cột kiểm tra tồn tại có đang dùng retry_limit nullable không |

Khi chẩn đoán, nên lần theo dữ liệu từ Java, binding, cột thật, biểu thức SELECT, getter JDBC, wasNull và cuối cùng là setter của đối tượng. NULL có thể bị gộp sai ở nhiều điểm khác nhau trên đường đó.

## 19. Bài tập thực hành

Với value object, handler và mapper của bài:

1. Đọc ba bản ghi mẫu và đối chiếu kế thừa, tắt thử lại và số lần thử lại cụ thể.
2. Phân tích điều gì xảy ra nếu bỏ wasNull và chỉ gọi RetryLimit.of(raw).
3. Đặt một getter đọc policy_id giữa getInt và wasNull trong một đoạn minh họa riêng; xác định trạng thái NULL nào đang được kiểm tra.
4. Ghi NULL, 0 và số dương, đọc lại và đối chiếu cả giá trị SQL lẫn value object Java.
5. So sánh bean không có giá trị khởi tạo với bean tự đặt RetryLimit(3), giữ rõ cấu hình callSettersOnNulls.
6. Thêm một projection dùng COALESCE và xác định thông tin nào không còn được giữ lại cho handler.
7. Thiết kế PATCH có presence để phân biệt không sửa và gán NULL về kế thừa.
8. Phân tích một giá trị âm hoặc lỗi JDBC và xác định vì sao không được biến lỗi đó thành Java NULL hợp lệ.

Xử lý NULL đúng cần giữ được trạng thái vắng mặt từ JDBC đến mô hình Java và từ Java trở lại SQL. Handler phải phân biệt NULL với giá trị hợp lệ, cấu hình phải cung cấp loại binding phù hợp, còn SQL và đối tượng chứa phải tránh gộp trạng thái ngoài hợp đồng nghiệp vụ.