# Đọc SQL cùng tham số để tái hiện đúng truy vấn

Một câu SQL có dấu `?` chưa đủ để tái hiện truy vấn MyBatis. Cần biết giá trị được bind theo thứ tự nào, dùng kiểu Java/JDBC gì, có TypeHandler chuyển đổi hay không và truy vấn chạy trong bối cảnh database nào. Cùng một SQL nhưng khác giá trị, kiểu tham số, schema hoặc dữ liệu có thể cho kết quả và thời gian chạy rất khác nhau.

Đọc log đúng giúp trả lời hai câu hỏi riêng: ứng dụng thực sự gửi truy vấn nào và database thực thi truy vấn đó ra sao. Nếu chỉ chép SQL rồi thay tham số bằng các literal trông giống log, bạn có thể đang đo một truy vấn khác với truy vấn của ứng dụng.

Bài này hướng dẫn thu thập SQL và tham số của MyBatis, chạy lại bằng prepared statement và dùng kết quả tái hiện để phân tích hiệu năng.

## 1. Những thành phần tạo nên một lần thực thi

Một bản ghi tái hiện hữu ích gồm:

```text
Mapped statement id
+ SQL cuối cùng được gửi tới JDBC
+ danh sách tham số theo vị trí
+ kiểu và quy tắc chuyển đổi tham số
+ database/schema/session context
+ dữ liệu và thời điểm quan sát
+ cách thực thi và cách đo
```

| Thành phần | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Statement id | `com.example.order.OrderMapper.findPage` | Tìm đúng Mapper và phiên bản SQL |
| SQL sau xử lý động | `... status = ? ... customer_id IN (?, ?)` | Biết nhánh động và số placeholder thực tế |
| Thứ tự bind | Vị trí 1 là tenant, vị trí 2 là trạng thái | Không nhầm thứ tự method argument với thứ tự SQL |
| Kiểu Java/JDBC | `Long/BIGINT`, `String/VARCHAR` | Ảnh hưởng chuyển đổi và cách database xử lý |
| TypeHandler | Handler mặc định hoặc tùy chỉnh | Giá trị Java có thể khác giá trị được bind |
| Bối cảnh session | Schema, timezone, isolation, role | Ảnh hưởng ngữ nghĩa và khả năng nhìn thấy dữ liệu |
| Dữ liệu đại diện | Tenant lớn, khoảng thời gian, độ chọn lọc | Kế hoạch và thời gian phụ thuộc phân bố dữ liệu |
| Phép đo | Thời gian database hay toàn bộ Mapper call | Không so sánh hai đại lượng khác nhau |

Không cần ghi lại toàn bộ đối tượng request chỉ để biết truy vấn. Cần đúng những dữ liệu tham gia vào việc tạo SQL, bind tham số và xác định bối cảnh chạy.

## 2. Ví dụ SQL động và thứ tự bind

Giả sử Mapper nhận một bộ lọc và giới hạn số hàng:

```java
List<OrderRow> findPage(
    @Param("filter") OrderFilter filter,
    @Param("limit") int limit
);
```

`OrderFilter` cung cấp các thuộc tính `tenantId`, `status`, `createdFrom` và `customerIds`. Truy vấn ví dụ dùng cú pháp phân trang của PostgreSQL và kiểu thời gian `timestamp without time zone` tương ứng với `LocalDateTime`:

```xml
<select id="findPage" resultType="com.example.order.OrderRow">
  SELECT id, status, created_at
  FROM orders
  WHERE tenant_id = #{filter.tenantId,jdbcType=BIGINT}

  <if test="filter.status != null">
    AND status = #{filter.status,jdbcType=VARCHAR}
  </if>

  <if test="filter.createdFrom != null">
    AND created_at &gt;=
        #{filter.createdFrom,jdbcType=TIMESTAMP}
  </if>

  <if test="filter.customerIds != null">
    <choose>
      <when test="filter.customerIds.size() > 0">
        AND customer_id IN
        <foreach collection="filter.customerIds"
                 item="customerId"
                 open="(" separator="," close=")">
          #{customerId,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
  </if>

  ORDER BY created_at DESC, id DESC
  LIMIT #{limit,jdbcType=INTEGER}
</select>
```

Trong ví dụ, `customerIds=null` nghĩa là không lọc theo khách hàng; danh sách rỗng nghĩa là không có khách hàng nào phù hợp. Đây là hợp đồng được viết rõ để tránh danh sách rỗng vô tình biến thành truy vấn rộng.

Với đầu vào:

```text
tenantId    = 42L
status      = "PAID"
createdFrom = LocalDateTime: 2026-11-01T00:00
customerIds = [120L, 121L]
limit       = 50
```

SQL sau xử lý động tương đương:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND created_at >= ?
  AND customer_id IN (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?
```

Bảng bind:

| Vị trí JDBC | Ý nghĩa | Giá trị | Kiểu Java | JDBC type đã khai báo |
| --- | --- | --- | --- | --- |
| 1 | Tenant | `42` | `Long` | `BIGINT` |
| 2 | Trạng thái | `PAID` | `String` | `VARCHAR` |
| 3 | Mốc thời gian | `2026-11-01T00:00` | `LocalDateTime` | `TIMESTAMP` |
| 4 | Khách hàng đầu | `120` | `Long` | `BIGINT` |
| 5 | Khách hàng sau | `121` | `Long` | `BIGINT` |
| 6 | Giới hạn | `50` | `Integer` | `INTEGER` |

Chỉ có hai đối số Java ở method Mapper nhưng có sáu vị trí JDBC. Thứ tự bind đi theo các parameter mapping trong SQL sau xử lý động, không đi theo số đối số của method.

Nếu `status=null`, điều kiện trạng thái bị bỏ khỏi SQL và vị trí của các tham số phía sau thay đổi. Không thể lấy SQL của lần gọi này rồi ghép danh sách tham số của lần gọi khác.

## 3. Đọc log MyBatis có mục tiêu

Trong ứng dụng Spring Boot dùng hệ thống log tương ứng, có thể bật mức `DEBUG` cho một statement:

```yaml
logging:
  level:
    com.example.order.OrderMapper.findPage: DEBUG
```

Tên logger thường gắn với statement id; nếu dự án cấu hình tiền tố log hoặc cơ chế log riêng, cần điều chỉnh tương ứng. Bật đúng statement hoặc namespace giúp tránh tạo lượng log quá lớn khi đang phân tích một truy vấn.

Một đoạn log minh họa:

```text
Preparing: SELECT id, status, created_at FROM orders
           WHERE tenant_id = ? AND status = ?
           AND created_at >= ? AND customer_id IN (?, ?)
           ORDER BY created_at DESC, id DESC LIMIT ?

Parameters: 42(Long), PAID(String),
            2026-11-01T00:00(LocalDateTime),
            120(Long), 121(Long), 50(Integer)

Total: 50
```

Định dạng cụ thể phụ thuộc phiên bản và cơ chế log. Cần đọc các phần như sau:

- `Preparing` là SQL chuẩn bị thực thi, thường còn placeholder.
- `Parameters` mô tả các giá trị bind được quan sát ở đường JDBC của MyBatis.
- `Total` thường phản ánh số hàng kết quả đã được đọc qua cơ chế log, không phải thời gian chạy và không phải số hàng database đã quét.

Log tham số là bản biểu diễn để đọc, không phải một định dạng dữ liệu có thể luôn phân tích ngược một cách chính xác. Một chuỗi có dấu phẩy, dấu ngoặc hoặc xuống dòng có thể làm việc tách bằng dấu phẩy sai ngay lập tức. Binary, JSON, mảng và đối tượng driver cũng có thể không được biểu diễn đầy đủ.

Mức `TRACE` có thể ghi thêm nội dung kết quả. Không cần bật mức này chỉ để lấy SQL và tham số, nhất là khi kết quả lớn hoặc có dữ liệu nhạy cảm.

### Ghép đúng các dòng của cùng một lần gọi

Khi nhiều request chạy đồng thời, log SQL và log tham số có thể xen kẽ. Dùng request id, trace id, thread và thời điểm để ghép đúng một lần thực thi. Thread name riêng lẻ chưa đủ trong môi trường tái sử dụng thread hoặc thực thi bất đồng bộ.

Nếu một request có nhiều truy vấn, cần cả statement id và thứ tự sự kiện. Không ghép `Preparing` của một truy vấn con với `Parameters` của truy vấn cha chỉ vì chúng đứng gần nhau trong file log.

## 4. Tham số trước và sau TypeHandler có thể khác nhau

Xét một enum Java:

```java
OrderStatus.PAID
```

Giá trị được JDBC nhận có thể là:

```text
"PAID"   nếu lưu tên enum
2        nếu dùng một quy tắc mã số
"P"      nếu TypeHandler tùy chỉnh chuyển sang mã domain
```

Chạy lại bằng chuỗi `PAID` là sai nếu handler thật bind `P`. Tương tự:

| Đầu vào Java | Chuyển đổi có thể xảy ra |
| --- | --- |
| Kiểu giá trị `OrderCode` | Handler lấy chuỗi nội bộ |
| `Instant` hoặc `OffsetDateTime` | Chuyển biểu diễn thời gian theo handler và driver |
| Đối tượng JSON | Serialize thành chuỗi hoặc một kiểu driver hỗ trợ |
| Enum | Tên, ordinal hoặc mã tùy chỉnh |
| Giá trị mã hóa | Handler tạo biểu diễn lưu trữ khác dữ liệu gốc |

Vì vậy cần phân biệt:

```text
Giá trị trong request
       != luôn luôn
Giá trị Java trong parameter object
       != luôn luôn
Giá trị và kiểu gửi qua JDBC
```

Log tại `Executor` hoặc parameter object có ích để biết đầu vào nghiệp vụ. Quan sát lệnh bind JDBC có ích để biết database thực sự được truyền gì. Không xem hai điểm quan sát đó là tương đương trong mọi ứng dụng.

Với tham số null, giữ lại cả vị trí và thông tin kiểu. `NULL` không giống chuỗi `"null"`, `0` hoặc chuỗi rỗng. Một số driver yêu cầu thông tin JDBC type phù hợp khi đặt null; sao chép duy nhất chữ `null` từ log sẽ làm mất chi tiết này.

## 5. `BoundSql` giúp quan sát điều gì?

`MappedStatement` đại diện cho statement MyBatis; `BoundSql` chứa SQL đã được tạo từ đầu vào cùng danh sách parameter mapping cho lần tạo đó.

Một đoạn kiểm tra metadata minh họa:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

Map<String, Object> parameters = new HashMap<>();
parameters.put("filter", filter);
parameters.put("limit", limit);

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(
        "com.example.order.OrderMapper.findPage"
    );

BoundSql boundSql = statement.getBoundSql(parameters);
List<ParameterMapping> mappings = boundSql.getParameterMappings();

System.out.println(boundSql.getSql());
for (int i = 0; i < mappings.size(); i++) {
    ParameterMapping mapping = mappings.get(i);
    String handlerName = mapping.getTypeHandler() == null
        ? "<none>"
        : mapping.getTypeHandler().getClass().getName();

    System.out.printf(
        "position=%d property=%s javaType=%s jdbcType=%s mode=%s handler=%s%n",
        i + 1,
        mapping.getProperty(),
        mapping.getJavaType(),
        mapping.getJdbcType(),
        mapping.getMode(),
        handlerName
    );
}
```

`factory`, `filter` và `limit` là các đối tượng có sẵn của ngữ cảnh kiểm tra. Map trong ví dụ chứa đúng các tên `@Param` mà XML sử dụng. Một parameter object tự tạo khác cấu trúc thực tế có thể tạo SQL khác hoặc gây lỗi đánh giá biểu thức.

Đoạn mã không thực thi truy vấn và không in giá trị dữ liệu. Trong ứng dụng thật, dùng cơ chế chẩn đoán hoặc logger của dự án thay cho `System.out`.

### Không lấy mọi giá trị chỉ bằng getter trên parameter object

`<foreach>` và `<bind>` có thể tạo giá trị hoặc tên tham số bổ sung. MyBatis duy trì additional parameters trong `BoundSql` để hỗ trợ những trường hợp này.

Tên property trong parameter mapping của một phần tử vòng lặp có thể là tên nội bộ, không phải chuỗi `filter.customerIds[0]`. Tên nội bộ có thể khác theo cách xử lý và phiên bản; không viết bộ thu thập phụ thuộc vào một tiền tố tự đoán.

Nếu viết công cụ chẩn đoán, cần xét cơ chế của `BoundSql.hasAdditionalParameter(...)` và `getAdditionalParameter(...)`, kiểu của parameter object và quy tắc của `ParameterHandler`. Không thể dùng duy nhất:

```java
parameterObject.toString()
```

để suy ra danh sách bind theo vị trí.

Cũng không nên tự viết lại toàn bộ logic bind chỉ để tạo một dòng SQL hoàn chỉnh. Với hệ thống có handler, provider, tham số null và plugin, quan sát tại đúng tầng thường đáng tin cậy hơn một bộ thay thế chuỗi tự xây.

### `BoundSql` được tạo thủ công chưa chắc là SQL cuối cùng

Interceptor phân trang, đa tenant hoặc các plugin khác có thể sửa SQL hoặc parameter mapping trong đường thực thi. Gọi `MappedStatement.getBoundSql(...)` riêng ở ngoài đường đó chỉ cho thấy SQL tại thời điểm tạo BoundSql, chưa bảo đảm phản ánh mọi thay đổi sau đó.

Khi cần chứng minh SQL gửi tới database, quan sát statement chuẩn bị thực thi và lệnh bind thực tế. Nếu dùng interceptor để thu thập, phải hiểu thứ tự plugin và điểm chặn; kiểm chứng bằng một truy vấn đã biết trước kết quả thay vì mặc định một điểm chặn bất kỳ là đủ.

Với callable statement, tham số `OUT` và `INOUT` cần được ghi nhận cùng mode và vị trí. Chúng không thể được xử lý như một danh sách chỉ có tham số đầu vào của `SELECT` thông thường.

## 6. Vì sao không thay từng dấu `?` bằng chuỗi từ log?

Ví dụ dễ đọc:

```sql
WHERE customer_name = 'O''Brien'
```

Chuỗi gốc là `O'Brien`; literal SQL cần escape theo cú pháp của hệ quản trị đang dùng. Các kiểu khác còn có biểu diễn riêng:

- Timestamp có hoặc không có timezone.
- Binary và UUID.
- Boolean, enum, JSON, ARRAY.
- Giá trị decimal có precision/scale.
- SQL `NULL` với hoặc không có kiểu ép tường minh.

Một dấu `?` trong chuỗi literal hoặc comment cũng không nhất thiết là placeholder. Thay bằng biểu thức chính quy trên toàn SQL không biết cấu trúc cú pháp và có thể thay sai vị trí.

Ngay cả khi tạo được SQL literal đúng ngữ nghĩa, database có thể lập kế hoạch khác giữa câu chứa literal và prepared statement với kiểu tham số cụ thể. Điều đó đặc biệt quan trọng khi đang điều tra truy vấn chỉ chậm với một số giá trị.

Có thể tạo bản SQL dễ đọc để trao đổi, nhưng phải giữ bản prepared SQL và bảng bind làm dữ liệu gốc của việc tái hiện. Nếu bản dễ đọc đã che hoặc rút gọn tham số, ghi rõ nó không còn đủ để chạy lại chính xác.

## 7. Tái hiện bằng JDBC prepared statement

Đối với ví dụ ban đầu, cách gần với ứng dụng là chạy lại SQL có placeholder và đặt tham số qua JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

static List<Long> replay(Connection connection) throws SQLException {
    String sql =
        "SELECT id, status, created_at " +
        "FROM orders " +
        "WHERE tenant_id = ? " +
        "AND status = ? " +
        "AND created_at >= ? " +
        "AND customer_id IN (?, ?) " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT ?";

    List<Long> ids = new ArrayList<>();
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, 42L);
        statement.setString(2, "PAID");
        statement.setObject(
            3,
            LocalDateTime.of(2026, 11, 1, 0, 0)
        );
        statement.setLong(4, 120L);
        statement.setLong(5, 121L);
        statement.setInt(6, 50);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                ids.add(resultSet.getLong("id"));
            }
        }
    }
    return ids;
}
```

Ví dụ dùng driver hỗ trợ JDBC 4.2 cho `LocalDateTime`, như đường handler tương ứng trong cấu hình MyBatis thông thường. Nếu handler của dự án dùng cách đặt tham số khác, hãy tái hiện chính cách đó.

Connection được truyền vào phải có bối cảnh phù hợp: database, schema, session setting và trạng thái giao dịch cần thiết. Hàm không tự thay đổi auto-commit hay commit/rollback vì những quyết định đó thuộc bên sở hữu connection.

Hàm đọc hết kết quả để tránh chỉ đo bước gửi truy vấn. Nó chỉ lấy `id`, nên chưa tái hiện chi phí tạo toàn bộ `OrderRow` hay các nested query của MyBatis. Nếu cần đo toàn bộ Mapper call, kiểm tra thêm qua chính Mapper với `resultMap`, plugin và cấu hình thật.

### Đầu vào null

Nếu một placeholder thực sự nhận null, đặt null theo kiểu phù hợp, chẳng hạn:

```java
statement.setNull(position, java.sql.Types.VARCHAR);
```

Nhưng nếu SQL động đã bỏ hẳn điều kiện khi đầu vào null thì không còn placeholder đó để bind. Phải tái hiện SQL đã sinh ra, không chỉ đầu vào request ban đầu.

## 8. Tái hiện bằng công cụ database

Nếu công cụ hỗ trợ bind có kiểu, ưu tiên giữ placeholder và khai báo kiểu tham số. Với PostgreSQL, có thể minh họa bằng prepared statement phía server:

```sql
PREPARE order_lookup(
    bigint,
    varchar,
    timestamp,
    bigint,
    bigint,
    integer
) AS
SELECT id, status, created_at
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3
  AND customer_id IN ($4, $5)
ORDER BY created_at DESC, id DESC
LIMIT $6;

EXECUTE order_lookup(
    42,
    'PAID',
    TIMESTAMP '2026-11-01 00:00:00',
    120,
    121,
    50
);

DEALLOCATE order_lookup;
```

Đây là cú pháp PostgreSQL, không phải cú pháp chung cho mọi database. Kiểu `timestamp` trong ví dụ phù hợp giả định `LocalDateTime` và cột không mang timezone. Nếu ứng dụng dùng dữ liệu có offset hoặc timezone, phải thay kiểu và giá trị theo hợp đồng thực tế.

Prepared statement phía server trong công cụ database là một cách đối chiếu có ích, nhưng chưa tự tái hiện mọi cấu hình driver, cách prepare hoặc lịch sử sử dụng statement của ứng dụng.

Khi xem kế hoạch có đo thực thi, PostgreSQL có thể dùng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE order_lookup(
    42,
    'PAID',
    TIMESTAMP '2026-11-01 00:00:00',
    120,
    121,
    50
);
```

Thực hiện trước khi `DEALLOCATE`. `ANALYZE` thực thi truy vấn để lấy số đo; với câu lệnh có thay đổi dữ liệu, không chạy lại chỉ để xem kế hoạch mà chưa có môi trường kiểm thử và ranh giới giao dịch phù hợp.

Khi đối chiếu kế hoạch, giữ nguyên các kiểu bind và chú ý cơ chế lựa chọn kế hoạch cho prepared statement. Một lần chạy literal trong công cụ không chứng minh ứng dụng sẽ dùng cùng kế hoạch sau nhiều lần thực thi.

## 9. Giữ đúng bối cảnh để kết quả có ý nghĩa

### 9.1. Database, schema và quyền truy cập

Cùng tên bảng `orders` có thể chỉ những bảng khác nhau nếu schema hoặc search path khác. Role, row-level security và cấu hình tenant cũng có thể thay đổi tập dữ liệu nhìn thấy.

Xác nhận đích kết nối và bối cảnh session thay vì chỉ so sánh host database. Tránh đưa credential hoặc URL chứa bí mật vào bản ghi chẩn đoán.

### 9.2. Thời gian và precision

Giữ lại:

- Kiểu Java: `LocalDateTime`, `Instant`, `OffsetDateTime` hay kiểu khác.
- Kiểu SQL của cột và tham số.
- Giá trị timezone/offset nếu dữ liệu có thông tin này.
- Độ chính xác phần giây và quy tắc làm tròn liên quan.

Một mốc hiển thị giống nhau trên hai màn hình chưa chắc là cùng một thời điểm. Đổi literal từ có timezone sang không có timezone có thể làm thay đổi cả tập kết quả lẫn độ chọn lọc của điều kiện thời gian.

### 9.3. Dữ liệu và phân bố tham số

Một tenant có hàng triệu đơn hàng khác tenant có vài trăm đơn. Hai trạng thái có thể có tần suất khác nhau nhiều lần. Danh sách `IN` có 2 phần tử khác danh sách 2.000 phần tử về SQL sinh ra, số bind và chi phí xử lý.

Nếu phải thay dữ liệu nhạy cảm bằng dữ liệu test, giữ những đặc điểm ảnh hưởng đến truy vấn như cardinality, tỷ lệ khớp và độ rộng khoảng thời gian. Thay mọi giá trị bằng một mã ngẫu nhiên không có dữ liệu thường làm truy vấn nhanh giả tạo.

### 9.4. Giao dịch, snapshot và replica

Một truy vấn trong giao dịch dài có thể đọc snapshot khác truy vấn mới mở ở client. Read replica cũng có dữ liệu hoặc tải khác primary.

Để tái hiện lỗi kết quả, đối chiếu isolation và thời điểm dữ liệu. Để phân tích hiệu năng, ghi nhận cả đích đọc và tình trạng tải liên quan; không xem chênh lệch giữa primary và replica là do MyBatis nếu chưa đo riêng.

## 10. Đo cùng một phạm vi

Thời gian một lời gọi Mapper có thể gồm:

```text
Chờ lấy connection
+ chuẩn bị statement
+ bind tham số
+ thực thi database
+ truyền và đọc các hàng
+ TypeHandler
+ tạo đối tượng/resultMap
+ truy vấn bổ sung nếu có
```

Một công cụ database chỉ hiển thị thời gian server thực thi không đo hết các phần đó. Ngược lại, thời gian request API còn có thể gồm nhiều bước ngoài truy vấn.

| Phạm vi | Dùng để xác định |
| --- | --- |
| Kế hoạch và thời gian phía database | Scan, join, sort, lock, ước lượng số hàng |
| Thời gian JDBC gồm đọc hết kết quả | Tác động driver, mạng và fetch |
| Thời gian Mapper | Mapping, TypeHandler, nested query và plugin |
| Thời gian nghiệp vụ/request | Pool, nhiều truy vấn và xử lý ứng dụng |

`fetchSize` không phải `LIMIT`; nó thường là chỉ dẫn về cách lấy dữ liệu qua driver và có hành vi phụ thuộc môi trường. Đọc 50 hàng đầu rồi dừng cũng khác đọc hết một kết quả lớn.

Nếu Mapper lấy dữ liệu từ cache, có thể không có truy vấn JDBC trong lần gọi đang đo. Phân biệt cache hit với một lần truy vấn thật và giữ điều kiện so sánh nhất quán. Không tắt mọi cache trên production chỉ để tạo một phép đo đơn giản.

Nếu database chạy nhanh nhưng Mapper chậm, kiểm tra số truy vấn thực tế, nested select, số đối tượng tạo ra, TypeHandler và thời gian lấy connection. Tối ưu index không giải quyết thời gian đang bị tiêu tốn chủ yếu ngoài database.

## 11. Ghi nhận an toàn mà vẫn đủ để tái hiện

SQL và tham số có thể chứa dữ liệu cá nhân, token hoặc nội dung nghiệp vụ. Nên thu thập có mục tiêu theo statement và khoảng thời gian, kiểm soát nơi lưu và thời hạn lưu theo quy tắc của dự án.

Một bản ghi có cấu trúc nên giữ riêng:

```text
statementId
sqlWithPlaceholders
binds[position, javaType, jdbcType, handler, valueOrReference]
context[database, schema, timezone, isolation, driver]
measurement[scope, duration, rows]
```

Nếu giá trị được che, có thể giữ một tham chiếu tới bộ dữ liệu kiểm thử hoặc một nơi lưu được phép truy cập thay vì in nguyên giá trị vào log chung. Không ghi rằng bản log đã che tham số là đủ để tái hiện chính xác nếu thực tế đã mất các giá trị quyết định.

Không dùng SQL literal đã ghép từ dữ liệu log để xây lại truy vấn trong ứng dụng. Mục tiêu ở đây là chẩn đoán; đường thực thi ứng dụng vẫn cần bind tham số qua prepared statement và quy tắc whitelist cho các phần cấu trúc không thể bind như tên cột sắp xếp.

## 12. Quy trình tái hiện một truy vấn chậm

1. Chọn một statement id và một lần gọi cụ thể, có dấu vết liên kết rõ ràng.
2. Lấy SQL sau xử lý động và sau những thay đổi plugin có liên quan.
3. Lập bảng tham số theo vị trí, kèm null, Java/JDBC type và TypeHandler.
4. Xác nhận câu SQL và bộ tham số đến từ cùng lần thực thi.
5. Chạy lại bằng prepared statement trên bối cảnh database và dữ liệu đại diện.
6. Đối chiếu kết quả trước, gồm thứ tự và số hàng mong đợi.
7. Đo cùng phạm vi; đọc hết kết quả nếu đang so thời gian hoàn tất truy vấn.
8. Xem kế hoạch thực thi và các số đo database nếu phần chậm nằm ở server.
9. Nếu phần chậm nằm ngoài server, kiểm tra fetch, mapping, truy vấn bổ sung và pool.
10. Sau thay đổi, chạy lại cùng bộ tình huống thay vì chỉ chọn một đầu vào thuận lợi.

Một lần tái hiện đáng tin cậy không chỉ làm câu SQL chạy được trong công cụ database. Nó giữ được các yếu tố quyết định hành vi: cấu trúc SQL thực tế, vị trí và kiểu bind, dữ liệu đại diện, bối cảnh session và phạm vi đo đang cần giải thích.