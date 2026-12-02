# MappedStatement và thông tin thực thi câu lệnh

## 1. Vai trò trong kiến trúc MyBatis

Trong module MYBATIS, lập trình viên chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về đối tượng Java. Khi ứng dụng gọi một phương thức Mapper, MyBatis cần biết nhiều hơn nội dung SQL: đó là truy vấn hay cập nhật, tham số được ràng buộc thế nào, kết quả dùng ánh xạ nào, có sử dụng cache không và có lấy khóa sinh tự động hay không.

`MappedStatement` là đối tượng tập hợp metadata của một câu lệnh đã được đăng ký. Nó nối cấu hình Mapper ở giai đoạn khởi tạo với các thành phần thực thi ở thời điểm chạy. Đây là điểm quan trọng của chương **Kiến trúc** vì executor, SQL động, `TypeHandler`, ánh xạ kết quả, cache và batch đều sử dụng thông tin xuất phát từ đối tượng này.

Sau bài học, bạn có thể:

- Xác định statement ID từ namespace và tên câu lệnh.
- Phân biệt `MappedStatement`, `SqlSource`, `BoundSql` và JDBC statement.
- Đọc metadata ảnh hưởng đến thực thi, cache và khóa sinh tự động.
- Theo dõi lời gọi Mapper từ tra cứu cấu hình đến JDBC và ánh xạ kết quả.
- Khảo sát SQL động mà chưa cần thực thi truy vấn, đồng thời hiểu giới hạn của thao tác đó.

## 2. MappedStatement là gì?

Với khai báo:

```xml
<mapper namespace="example.mybatis.OrderMapper">
  <select id="findById" resultType="example.mybatis.OrderRow">
    SELECT id, customer_id, status, total_amount
    FROM purchase_order
    WHERE id = #{id}
  </select>
</mapper>
```

MyBatis đăng ký một statement có ID:

```text
example.mybatis.OrderMapper.findById
```

Định danh đầy đủ thường có dạng `<namespace>.<statement-id>`. Khi XML được dùng cùng Mapper interface, namespace thường là tên đầy đủ của interface và ID tương ứng với tên phương thức. Kiểu tham số của chữ ký Java không trở thành một phần của ID. Vì vậy, không thiết kế các phương thức Mapper overload chỉ khác tham số rồi kỳ vọng XML tự phân biệt chúng theo quy tắc overload của Java.

Trong một `Configuration`, một ID đầy đủ phải xác định một khai báo duy nhất. Hai namespace khác nhau có thể cùng có `findById`, nhưng hai khai báo cùng namespace và ID sẽ xung đột.

`MappedStatement` không phải connection, JDBC `PreparedStatement`, kết quả truy vấn hay giao dịch. Nó là metadata có vòng đời gắn với cấu hình, thường được dùng lại cho nhiều lời gọi và nhiều session. Trong cách dùng thông thường, ứng dụng không tạo mới đối tượng này cho từng request.

## 3. Phân biệt bốn thành phần

| Thành phần | Đại diện cho | Thời điểm thường hình thành |
| --- | --- | --- |
| `MappedStatement` | ID, loại lệnh, nguồn SQL, ánh xạ, cache và tùy chọn thực thi | Khi nạp và đăng ký Mapper |
| `SqlSource` | Cách tạo SQL cùng mô tả tham số từ đầu vào | Được gắn với statement khi phân tích cấu hình |
| `BoundSql` | SQL cho lần gọi cụ thể, parameter mappings và ngữ cảnh tham số | Khi cần xác định SQL với một đầu vào |
| JDBC statement | Tài nguyên thực thi SQL trên connection | Khi đường thực thi cần làm việc với database |

```mermaid
flowchart TD
    A[Mapper XML hoặc annotation] --> B[MappedStatement trong Configuration]
    B --> C[SqlSource]
    C --> D[BoundSql theo tham số của lần gọi]
    B --> E[Executor và các handler]
    D --> E
    E --> F[JDBC statement trên connection]
    F --> G[Database]
    G --> H[Ánh xạ kết quả hoặc số dòng tác động]
```

Sơ đồ mô tả đường đi khi cần truy cập database. Nếu cache cung cấp kết quả phù hợp, truy vấn có thể kết thúc trước bước tạo JDBC statement.

### Một statement, nhiều hình dạng SQL

```xml
<select id="findByStatus" resultType="example.mybatis.OrderRow">
  SELECT id, customer_id, status, total_amount
  FROM purchase_order
  <where>
    <if test="status != null">
      status = #{status}
    </if>
  </where>
</select>
```

Khi `status` là `null`, SQL không có điều kiện trạng thái. Khi `status` là `PAID`, SQL có thêm `WHERE status = ?`. Hai lần gọi dùng cùng metadata statement nhưng tạo SQL và parameter mappings khác nhau.

Do đó, chỉ dùng statement ID để tự xây một cache kết quả truy vấn là không đủ: cùng ID có thể có đầu vào, SQL, phân trang và kết quả khác nhau.

## 4. Những metadata quan trọng

### 4.1. Định danh và nguồn

| API tiêu biểu | Ý nghĩa |
| --- | --- |
| `getId()` | Định danh đầy đủ của statement |
| `getResource()` | Thông tin nguồn khai báo để truy vết lỗi |
| `getConfiguration()` | Cấu hình sở hữu statement |
| `getDatabaseId()` | Nhãn biến thể database nếu có; có thể là `null` |
| `getSqlSource()` | Nguồn tạo SQL cho statement |

`databaseId` phục vụ lựa chọn biến thể câu lệnh khi cấu hình có cơ chế nhận diện hệ quản trị. Nó không tự chọn connection khác ở mỗi lần gọi và không thay DataSource.

`resource` không nhất thiết là một đường dẫn file hệ điều hành. Với tài nguyên classpath hoặc annotation, thông tin nguồn có cách biểu diễn tương ứng.

### 4.2. Loại lệnh và tùy chọn JDBC

| Thuộc tính | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| `SqlCommandType` | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Mô tả loại lệnh được đăng ký |
| `StatementType` | `PREPARED`, `STATEMENT`, `CALLABLE` | Chọn loại JDBC statement |
| `ResultSetType` | `FORWARD_ONLY`, `SCROLL_INSENSITIVE` | Yêu cầu kiểu di chuyển result set khi được hỗ trợ |
| `timeout` | Số giây | Thời gian chờ statement, còn phụ thuộc JDBC và giao dịch |
| `fetchSize` | Số dòng gợi ý | Gợi ý cho driver về lấy dữ liệu; không giới hạn tổng số dòng |

`PREPARED` là lựa chọn thông dụng cho SQL có `#{...}`. `STATEMENT` không cung cấp cơ chế ràng buộc tham số của `PreparedStatement`; không đổi sang loại này để né lỗi mapping tham số. `CALLABLE` dùng cho đường thực thi qua `CallableStatement`, thường liên quan thủ tục hoặc hàm của database.

`fetchSize="100"` không có nghĩa chỉ trả tối đa 100 dòng. Giới hạn kết quả phải được diễn đạt bằng SQL hoặc cơ chế phân trang phù hợp. Driver có thể yêu cầu thêm điều kiện để hỗ trợ lấy dữ liệu theo từng phần.

Timeout không đặt trực tiếp có thể nhận giá trị từ cấu hình mặc định. Khi đọc `getTimeout()`, cần chấp nhận `null`; không tự xem đây là lỗi. Timeout giao dịch cũng có thể tác động đến giới hạn được áp dụng ở tầng JDBC.

### 4.3. Tham số và ánh xạ kết quả

| API tiêu biểu | Ý nghĩa |
| --- | --- |
| `getParameterMap()` | Metadata tham số cấp statement |
| `getResultMaps()` | Danh sách metadata ánh xạ kết quả |
| `getBoundSql(parameterObject)` | Lấy biểu diễn SQL và parameter mappings theo đầu vào |

Trong Mapper hiện đại, thường dùng `#{...}`, `parameterType` khi cần và `@Param` ở interface. Không cần khai báo phần tử XML `<parameterMap>` cũ; cách khai báo đó đã lỗi thời.

Với SQL động, danh sách tham số cần ràng buộc cho lần chạy nằm ở `BoundSql.getParameterMappings()`. Không suy luận mọi tham số của từng lần chạy chỉ từ `getParameterMap()`.

Ở đầu ra, `resultType` cho phép MyBatis hình thành metadata ánh xạ thuận tiện. `resultMap` tường minh hữu ích khi tên cột khác thuộc tính, có khóa định danh, quan hệ lồng nhau hoặc quy tắc chuyển kiểu. Một statement có thể chứa nhiều result map; không mặc định luôn có đúng một ánh xạ.

### 4.4. Cache và khóa sinh tự động

| API tiêu biểu | Ý nghĩa |
| --- | --- |
| `getCache()` | Cache namespace gắn với statement nếu có |
| `isUseCache()` | Có cho phép dùng cache cấp hai trên đường xử lý phù hợp không |
| `isFlushCacheRequired()` | Có yêu cầu làm sạch cache theo cơ chế executor không |
| `isResultOrdered()` | Thông tin phục vụ xử lý kết quả lồng nhau với giả định thứ tự phù hợp |
| `getKeyGenerator()` | Chiến lược xử lý khóa, như JDBC generated keys hoặc `selectKey` |
| `getKeyProperties()` / `getKeyColumns()` | Thuộc tính Java nhận khóa và các cột khóa liên quan |

`useCache="true"` không tự tạo cache cấp hai nếu namespace chưa có cache hoặc chưa tham chiếu cache phù hợp. `resultOrdered="true"` cũng không thêm `ORDER BY` vào SQL; ứng dụng phải bảo đảm dữ liệu được nhóm và sắp xếp đúng giả định của ánh xạ lồng nhau.

## 5. Tạo và tra cứu MappedStatement

### Từ XML hoặc annotation

Khi đọc các phần tử `<select>`, `<insert>`, `<update>`, `<delete>`, MyBatis xây dựng nguồn SQL và metadata liên quan rồi đăng ký vào `Configuration`. Các builder nội bộ phối hợp giải quyết tham chiếu result map, cache và thành phần khác trước khi metadata sử dụng được đầy đủ.

Annotation như `@Select` cũng dẫn đến đăng ký statement. Cách khai báo khác nhau nhưng đường thực thi vẫn cần metadata câu lệnh.

Một số tham chiếu phụ thuộc tài nguyên khác có thể cần được hoàn thiện sau khi tài nguyên đó được đọc. Không giả định mọi lỗi tham chiếu đều xuất hiện ngay tại phần tử đầu tiên của lần parse.

### Khi gọi Mapper

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);
}
```

Khi gọi `mapper.findById(42L)`, Mapper proxy xác định statement tương ứng, chuẩn hóa tham số rồi đi vào API session. Trong ví dụ trực tiếp này, ID là `example.mybatis.OrderMapper.findById`.

Nếu statement chưa được đăng ký, lỗi binding có thể xuất hiện dù interface đã biên dịch. Có XML trong source không bảo đảm tài nguyên đã được nạp vào factory đang sử dụng.

Cũng có thể gọi session bằng ID:

```java
OrderRow order = session.selectOne(
        "example.mybatis.OrderMapper.findById",
        java.util.Collections.singletonMap("id", 42L));
```

Cách này cho thấy statement được chọn bằng ID và nhận một đối tượng tham số. Mapper interface thường thuận tiện hơn trong mã nghiệp vụ vì tránh rải chuỗi ID và phép ép kiểu thủ công.

## 6. Ví dụ: tìm đơn hàng bằng SQL động

Ví dụ sử dụng PostgreSQL và cú pháp `LIMIT`. Khi đổi hệ quản trị, cần điều chỉnh phân trang theo cú pháp phù hợp. Ứng dụng thực thi truy vấn cần MyBatis, JDBC driver, DataSource và bảng dữ liệu; phần khảo sát metadata phía sau chỉ cần MyBatis cùng các lớp và tài nguyên liên quan.

### 6.1. Bảng dữ liệu

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, customer_id, status, total_amount)
VALUES
    (101, 7, 'PAID', 250000.00),
    (102, 7, 'NEW', 120000.00),
    (103, 9, 'PAID', 350000.00);
```

### 6.2. Đối tượng kết quả

```java
package example.mybatis;

import java.math.BigDecimal;

public class OrderRow {
    private Long orderId;
    private Long customerId;
    private String status;
    private BigDecimal totalAmount;

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 6.3. Mapper interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<OrderRow> findByCriteria(
            @Param("customerId") Long customerId,
            @Param("statuses") List<String> statuses,
            @Param("minTotal") BigDecimal minTotal,
            @Param("limit") int limit);
}
```

`@Param` cung cấp tên ổn định cho XML, không phụ thuộc việc trình biên dịch có giữ tên tham số Java không. Lớp dịch vụ cần bảo đảm `limit` dương và nằm trong giới hạn nghiệp vụ cho phép.

### 6.4. Mapper XML

Đặt tài nguyên ở `mapper/OrderSearchMapper.xml` trên classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSearchMapper">
  <resultMap id="orderRowMap" type="example.mybatis.OrderRow">
    <id property="orderId" column="id"/>
    <result property="customerId" column="customer_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findByCriteria"
          resultMap="orderRowMap"
          statementType="PREPARED"
          timeout="5"
          fetchSize="100"
          useCache="false">
    SELECT id, customer_id, status, total_amount
    FROM purchase_order
    <where>
      <if test="customerId != null">
        AND customer_id = #{customerId,jdbcType=BIGINT}
      </if>
      <if test="statuses != null and statuses.size() > 0">
        AND status IN
        <foreach collection="statuses" item="state"
                 open="(" separator="," close=")">
          #{state,jdbcType=VARCHAR}
        </foreach>
      </if>
      <if test="minTotal != null">
        AND total_amount &gt;= #{minTotal,jdbcType=DECIMAL}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>
</mapper>
```

`MappedStatement` giữ ID, kiểu `SELECT`, nguồn SQL động, ánh xạ `orderRowMap`, timeout, fetch size và lựa chọn không dùng cache cấp hai.

Ở thiết kế này, `statuses` là `null` hoặc rỗng nghĩa là **không lọc trạng thái**. Nếu nghiệp vụ quy định danh sách rỗng phải trả về không có dòng, cần thay nhánh SQL hoặc xử lý trước ở lớp dịch vụ. Không để ý nghĩa của danh sách rỗng là tác dụng phụ ngoài dự kiến.

`useCache="false"` không tắt local cache của session, không thay việc đóng session và cũng không quản lý giao dịch thay ứng dụng.

### 6.5. Nạp Mapper để khảo sát metadata

Lớp sau nạp duy nhất Mapper của ví dụ. Cấu hình chưa có `Environment` và DataSource, nên chỉ dùng để quan sát metadata; chưa thể mở session để truy vấn database.

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.Configuration;

public final class MapperMetadataLoader {
    private MapperMetadataLoader() {
    }

    public static Configuration load() throws IOException {
        Configuration configuration = new Configuration();
        String resource = "mapper/OrderSearchMapper.xml";

        try (InputStream input = Resources.getResourceAsStream(resource)) {
            XMLMapperBuilder parser = new XMLMapperBuilder(
                    input,
                    configuration,
                    resource,
                    configuration.getSqlFragments());
            parser.parse();
        }

        return configuration;
    }
}
```

`XMLMapperBuilder` thuộc lớp API xây dựng metadata. Việc gọi trực tiếp ở đây phục vụ học kiến trúc. Trong ứng dụng thông thường, nạp Mapper qua cấu hình MyBatis hoặc cơ chế tích hợp đã chọn.

### 6.6. Đọc MappedStatement và BoundSql

```java
package example.mybatis;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;

public final class StatementInspector {
    private StatementInspector() {
    }

    public static void main(String[] args) throws Exception {
        Configuration configuration = MapperMetadataLoader.load();
        String statementId =
                "example.mybatis.OrderSearchMapper.findByCriteria";

        if (!configuration.hasStatement(statementId)) {
            throw new IllegalStateException(
                    "Chưa đăng ký statement: " + statementId);
        }

        MappedStatement statement =
                configuration.getMappedStatement(statementId);

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("customerId", 7L);
        parameters.put("statuses", Arrays.asList("NEW", "PAID"));
        parameters.put("minTotal", null);
        parameters.put("limit", 20);

        BoundSql boundSql = statement.getBoundSql(parameters);

        System.out.println("ID: " + statement.getId());
        System.out.println("Nguồn: " + statement.getResource());
        System.out.println("Loại lệnh: " + statement.getSqlCommandType());
        System.out.println("JDBC statement: " + statement.getStatementType());
        System.out.println("Timeout: " + statement.getTimeout());
        System.out.println("Fetch size: " + statement.getFetchSize());
        System.out.println("Cache cấp hai: " + statement.isUseCache());
        System.out.println("SQL: " + boundSql.getSql());

        int position = 1;
        for (ParameterMapping mapping : boundSql.getParameterMappings()) {
            System.out.println(
                    "Tham số " + position++
                    + ": property=" + mapping.getProperty()
                    + ", jdbcType=" + mapping.getJdbcType());
        }
    }
}
```

Map có các khóa trùng tên `@Param` mà XML sử dụng. Khi gọi Mapper thật, MyBatis tự chuẩn hóa các tham số phương thức, có thể kèm những tên tổng quát. Khi khảo sát trực tiếp như ví dụ, cung cấp các tên XML tham chiếu là đủ; không truyền các đối số rời rạc rồi mong `getBoundSql(...)` tự suy ra tên `statuses`.

Về mặt logic, SQL nhận được là:

```sql
SELECT id, customer_id, status, total_amount
FROM purchase_order
WHERE customer_id = ?
  AND status IN (?, ?)
ORDER BY id
LIMIT ?
```

Khoảng trắng và xuống dòng thực tế có thể khác. Thứ tự giá trị ràng buộc là `7L`, `NEW`, `PAID`, `20`. Điều kiện `minTotal` không xuất hiện vì giá trị là `null`.

Đổi `minTotal` thành một `BigDecimal` sẽ thêm điều kiện và một parameter mapping. Đổi số phần tử `statuses` làm số placeholder trong `IN` thay đổi. Vì thế, không giữ một `BoundSql` duy nhất để tái sử dụng cho mọi đầu vào của statement động.

## 7. Hiểu đúng BoundSql và tham số

### 7.1. SQL và giá trị được xử lý riêng

`BoundSql.getSql()` cung cấp SQL đã xác định nhánh động, thường còn các dấu `?` dành cho JDBC. `getParameterMappings()` mô tả thứ tự và cách xử lý tham số.

Với `#{...}` và `PREPARED`, MyBatis dùng parameter mapping và `TypeHandler` để đưa giá trị vào vị trí JDBC tương ứng. Không cần tạo trước một chuỗi SQL có mọi giá trị được chèn thành literal.

Đếm ký tự `?` bằng thao tác chuỗi không phải cách tổng quát để xác nhận tham số: SQL có thể chứa ký tự đó trong literal hoặc cú pháp đặc thù. Muốn hiểu cơ chế ràng buộc MyBatis, ưu tiên metadata tham số và ngữ cảnh statement.

`${...}` thực hiện thay thế chuỗi, không tương đương `#{...}`. Không dùng phép thay thế chuỗi để đưa trực tiếp đầu vào người dùng vào SQL. Với tên cột hoặc thứ tự sắp xếp không thể truyền như giá trị JDBC, lựa chọn từ tập giá trị được kiểm soát ở ứng dụng thay vì nhận chuỗi tùy ý.

### 7.2. Additional parameters

`BoundSql` có vùng tham số bổ sung dùng cho dữ liệu sinh trong SQL động, chẳng hạn `<foreach>` hoặc `<bind>`. Tên property của phần tử vòng lặp có thể được biểu diễn bằng tên nội bộ; không coi một định dạng tên nội bộ cụ thể là hợp đồng cho mã nghiệp vụ.

Khi khảo sát giá trị, không chỉ tìm getter trên đối tượng gốc rồi kết luận những tên nội bộ bị thiếu. `ParameterHandler` còn xử lý additional parameters, tham số đơn có type handler phù hợp và thuộc tính trong đối tượng hoặc map.

Ví dụ thăm dò một parameter mapping trong vòng lặp:

```java
String property = mapping.getProperty();
if (boundSql.hasAdditionalParameter(property)) {
    Object value = boundSql.getAdditionalParameter(property);
    // Chỉ sử dụng cho chẩn đoán có kiểm soát.
}
```

Đây chỉ là nhánh kiểm tra additional parameter, không phải thuật toán giải giá trị tham số đầy đủ thay cho `DefaultParameterHandler`.

### 7.3. SQL tĩnh và SQL động

Với nguồn SQL tĩnh, cấu trúc SQL và parameter mappings có thể đã được chuẩn bị trước. Với SQL động, chúng được xác định theo đầu vào của từng lần gọi. Cả hai vẫn đi qua vai trò `SqlSource` và `BoundSql`.

Không coi mọi SQL chứa `#{...}` là SQL động. Một câu SQL cố định có placeholder tham số vẫn có thể được chuẩn bị theo đường nguồn SQL tĩnh; sự thay đổi giá trị không đồng nghĩa cấu trúc SQL thay đổi.

Không phụ thuộc cứng vào tên lớp triển khai `SqlSource` trong mã nghiệp vụ. Language driver tùy biến có thể dùng một cách biểu diễn khác nhưng vẫn phải đáp ứng giao diện nguồn SQL tương ứng.

### 7.4. Giới hạn của kiểm tra metadata

Tạo `BoundSql` thành công chỉ cho biết MyBatis xử lý được cấu trúc và biểu thức với đầu vào đang thử. Nó chưa xác nhận:

- Database chấp nhận cú pháp SQL.
- Bảng, cột và quyền truy cập tồn tại.
- Driver hỗ trợ timeout, fetch size và generated keys theo mong muốn.
- Các dòng dữ liệu thực tế ánh xạ đúng.
- Mọi nhánh SQL động khác đều hợp lệ.

Với Mapper SQL thông thường, tạo `BoundSql` không cần connection. Tuy nhiên, không cam kết mọi extension đều không có tác dụng phụ: language driver hoặc biểu thức tùy biến có thể mang hành vi do ứng dụng định nghĩa.

## 8. Từ metadata đến thực thi JDBC

Xét đường truy vấn thông thường, chưa lấy được kết quả từ cache:

1. Mapper proxy xác định statement ID và chuẩn hóa tham số.
2. `SqlSession` tra cứu `MappedStatement` trong `Configuration`.
3. Executor lấy `BoundSql`, tạo cache key và quyết định đường thực thi.
4. Khi cần database, MyBatis tạo `StatementHandler` tương ứng `StatementType`.
5. Handler chuẩn bị JDBC statement trên connection và áp dụng tùy chọn liên quan.
6. `ParameterHandler` phối hợp với `TypeHandler` để ràng buộc tham số.
7. JDBC thực thi; `ResultSetHandler` xử lý kết quả truy vấn theo result map.
8. Executor trả kết quả về session rồi về phương thức Mapper theo kiểu trả về phù hợp.

Đây là mô hình rút gọn. Plugin có thể can thiệp tại các điểm mở rộng, còn executor có thể tái sử dụng hoặc gom statement. `MappedStatement` cung cấp metadata; nó không trực tiếp sở hữu mọi connection và kết quả của các lần gọi.

### Liên hệ với batch

Chế độ `SIMPLE`, `REUSE` hay `BATCH` thường được chọn ở cấu hình hoặc khi mở session, không chỉ từ metadata của một statement.

Với batch, cập nhật có thể được gom và chỉ thực thi đầy đủ khi flush hoặc commit theo cơ chế executor. Không coi mỗi lần gọi Mapper cập nhật là bằng chứng database đã thực thi ngay hoặc generated key đã sẵn sàng ngay.

Batch executor còn xét statement và SQL cụ thể khi gom nhóm. Cùng ID nhưng SQL động có hình dạng khác nhau không bảo đảm được gom vào cùng một JDBC batch.

## 9. MappedStatement và cache

### 9.1. Hai phạm vi cache

Local cache thuộc executor/session thông thường. Cache cấp hai gắn với namespace hoặc cache được namespace tham chiếu và cần cấu hình phù hợp.

Với các khai báo XML thông dụng:

| Loại statement | Mặc định `useCache` | Mặc định `flushCache` |
| --- | --- | --- |
| `<select>` | `true` | `false` |
| `<insert>`, `<update>`, `<delete>` | `false` | `true` |

Có thể khai báo lại thuộc tính, nhưng phải hiểu đường xử lý. Bật `useCache` trên một cập nhật không biến cập nhật thành truy vấn được cache như `SELECT`.

`useCache="false"` chủ yếu điều khiển sử dụng cache cấp hai của truy vấn phù hợp. Local cache còn chịu ảnh hưởng của phạm vi session, `localCacheScope`, cập nhật, commit, rollback, đóng session và các tùy chọn flush liên quan.

### 9.2. Cache key có nhiều thành phần

Trong executor chuẩn, khóa truy vấn được xây từ những yếu tố như:

- Statement ID.
- SQL cụ thể từ `BoundSql`.
- Giá trị đầu vào liên quan đến tham số.
- Offset và limit của `RowBounds` nếu dùng.
- ID environment khi cấu hình có environment.

Hai lần gọi cùng Mapper nhưng khác khách hàng không mặc nhiên cùng một mục cache. Với SQL động, khác cấu trúc SQL cũng làm khóa có thể khác.

Cache cấp hai và invalidation còn tuân theo giao dịch. `flushCache` không bảo đảm mọi tiến trình bên ngoài JVM đã xóa mọi bản sao dữ liệu ngay khi phương thức Mapper được gọi. Nếu ứng dụng khác cũng sửa dữ liệu, cần đánh giá tính nhất quán ở phạm vi hệ thống.

## 10. Metadata của khóa sinh tự động

Một insert có thể được khai báo như sau:

```xml
<insert id="insertOrder"
        parameterType="example.mybatis.OrderRow"
        useGeneratedKeys="true"
        keyProperty="orderId"
        keyColumn="id">
  INSERT INTO purchase_order (customer_id, status, total_amount)
  VALUES (#{customerId}, #{status}, #{totalAmount})
</insert>
```

Đây là đoạn minh họa độc lập. Muốn chạy với bảng ở phần trước, phải chuyển `id` sang cơ chế sinh khóa, chẳng hạn identity của PostgreSQL. Khai báo `BIGINT PRIMARY KEY` ban đầu chưa tự sinh giá trị.

Metadata cho biết đây là `INSERT`, dùng chiến lược lấy generated keys và ghi khóa vào `orderId`, với cột liên quan là `id`. `MappedStatement` giữ chiến lược và đích nhận, không chứa sẵn khóa của từng lần insert.

Nếu đối tượng tham số được bọc dưới `@Param("order")`, đường dẫn nhận khóa có thể cần là `order.orderId`; SQL cũng phải tham chiếu cấu trúc được bọc đó. Không sao chép `keyProperty` của ví dụ một đối tượng không bọc sang mọi phương thức nhiều tham số.

Ngoài JDBC generated keys còn có `selectKey`. Chiến lược trong metadata phản ánh lựa chọn cấu hình; khả năng thực tế vẫn phụ thuộc SQL, driver và database.

## 11. Chẩn đoán dựa trên metadata

### 11.1. Không tìm thấy statement

Kiểm tra theo quan hệ:

```text
Factory/session đang dùng
  → Configuration thực tế
  → Mapper đã được đăng ký
  → Namespace và statement ID
  → MappedStatement có tồn tại không
```

```java
String id = "example.mybatis.OrderSearchMapper.findByCriteria";
boolean registered = factory.getConfiguration().hasStatement(id);
```

Nếu có nhiều factory, phải kiểm tra đúng factory mà Mapper sử dụng. Statement tồn tại trong factory A không bảo đảm có trong factory B.

### 11.2. Có statement nhưng SQL hoặc tham số sai

Tạo `BoundSql` bằng đầu vào đại diện rồi kiểm tra nhánh động, tên `@Param`, danh sách rỗng, thứ tự parameter mappings và cú pháp SQL sau khi ghép.

Nếu metadata đã đăng ký đúng nhưng đầu vào sai hình dạng, lỗi không nằm ở việc tìm statement. Ngược lại, SQL chạy được trên console chưa chứng minh Mapper truyền đúng giá trị và type handler.

### 11.3. Ánh xạ kết quả sai

Đọc `getResultMaps()` và khai báo tương ứng để kiểm tra:

- Cột trả về có trùng `column` trong result map không.
- Thuộc tính Java có đúng tên và kiểu không.
- Alias có thiếu hoặc trùng khi join không.
- Quan hệ lồng nhau có định danh phù hợp không.
- Type handler có đúng với dữ liệu thực tế không.

Không suy ra độ đúng của ánh xạ chỉ từ số result map. Một result map có thể chứa quan hệ lồng nhau; một statement cũng có thể xử lý nhiều tập kết quả trong cấu hình phù hợp.

### 11.4. Log phục vụ chẩn đoán

Statement ID, resource, loại lệnh, SQL có placeholder và tên parameter mapping thường giúp khoanh vùng. Chỉ ghi giá trị tham số khi có kiểm soát phù hợp vì chúng có thể chứa dữ liệu cá nhân hoặc bí mật.

Không thay mọi dấu `?` bằng chuỗi giá trị rồi coi đó là biểu diễn chính xác của JDBC. Việc trích dẫn, chuyển kiểu, thời gian, dữ liệu nhị phân và escape phụ thuộc type handler, driver và database.

## 12. Những hiểu nhầm cần tránh

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| Một Mapper method luôn có một chuỗi SQL cố định | SQL động tạo `BoundSql` theo đầu vào |
| Metadata được tạo mới khi mở session | `MappedStatement` thường được dùng lại từ `Configuration` |
| Mọi đối tượng có chữ statement đều là JDBC statement | `MappedStatement` là metadata, JDBC statement là tài nguyên thực thi |
| `SqlSource` trả chuỗi đã ghép mọi giá trị | Nguồn SQL tạo `BoundSql`; giá trị thường được ràng buộc riêng |
| `fetchSize` là giới hạn kết quả | Đây là gợi ý cho driver, không thay `LIMIT` |
| `useCache=false` tắt mọi cache | Local cache và cache cấp hai có cơ chế khác nhau |
| Có statement là SQL chắc chắn hợp lệ | Cần xác minh trên database và dữ liệu thực tế |
| Sửa metadata giữa các request là cách đổi SQL thông thường | Dùng tham số và SQL động cho biến thể nghiệp vụ |

Mặc dù thường được dùng như metadata ổn định, không suy ra toàn bộ đồ thị đối tượng là bất biến sâu. Statement tham chiếu configuration, cache và thành phần có trạng thái. Hoàn tất cấu hình trước khi công bố dùng chung, không đặt dữ liệu riêng của request vào metadata.

## 13. Liên hệ Spring Boot và các chủ đề tiếp theo

Trong Spring Boot tích hợp MyBatis, Mapper thường được tiêm vào service và session do MyBatis-Spring phối hợp quản lý. Statement vẫn thuộc `Configuration` của factory tương ứng; tên bean Spring không thay thế namespace và statement ID.

Với nhiều factory, gắn Mapper vào đúng factory là điều kiện quan trọng. Lỗi binding có thể xuất phát từ việc XML được nạp vào một cấu hình khác. Khi dùng giao dịch Spring, để cơ chế tích hợp quản lý session và transaction theo cấu hình đang dùng.

Các điểm nối trong module:

- **Mapper/SqlSession:** chọn statement và chuyển đầu vào cho executor.
- **SQL động:** `SqlSource` tạo `BoundSql` theo đầu vào.
- **TypeHandler:** chuyển giữa giá trị Java và JDBC theo metadata.
- **resultMap:** ánh xạ các dòng kết quả về đối tượng.
- **Giao dịch/cache:** quản lý phạm vi sử dụng, làm sạch và công bố dữ liệu cache.
- **Batch:** gom thực thi theo executor với statement và SQL cụ thể.
- **Kiểm thử/tối ưu:** kiểm tra metadata, sau đó xác minh truy vấn và kế hoạch thực thi trên database.

Không có tùy chọn statement nào tự thay việc tối ưu SQL, chọn index hay phân tích kế hoạch thực thi. Metadata giúp MyBatis thực thi nhất quán; hiệu quả vẫn phụ thuộc SQL, dữ liệu và database.

## 14. Bài tập tự kiểm tra

### Bài 1: Một ID, hai đầu vào

Với ví dụ tìm đơn hàng, lần lượt dùng `statuses = ["PAID"]` và `["NEW", "PAID"]`. Đọc SQL và parameter mappings của mỗi đầu vào.

Giải thích vì sao `MappedStatement` giữ nguyên nhưng SQL và số tham số có thể khác.

### Bài 2: Thứ tự ràng buộc

Giữ danh sách trạng thái, lần lượt đặt `minTotal` là `null` và `200000.00`. Xác định vị trí JDBC của `limit` trong mỗi trường hợp.

Giải thích vì sao vị trí ràng buộc xuất phát từ SQL và parameter mappings của lần gọi, không phải thứ tự khai báo tham số phương thức Java.

### Bài 3: Binding và tham số

Trong ứng dụng thử nghiệm riêng, đổi namespace rồi kiểm tra `hasStatement(...)` với ID mong đợi. Khôi phục namespace, sau đó đổi tên một khóa trong map đầu vào.

Phân biệt lỗi thiếu statement với lỗi có statement nhưng không giải quyết được tham số cần dùng.

### Bài 4: Metadata và database

Tạo `BoundSql` thành công, sau đó dùng tên cột không tồn tại trong một bản sao thử nghiệm. Giải thích vì sao khảo sát metadata có thể thành công nhưng thực thi JDBC thất bại.

### Bài 5: Phạm vi cache

Giải thích vì sao `useCache="false"` chưa đủ để bảo đảm hai lần gọi cùng session luôn gửi hai truy vấn xuống database. Liên hệ local cache và các điều kiện làm sạch nó.

Khi lần theo một lời gọi Mapper, hãy xác định statement được chọn, SQL được tạo cho đầu vào và metadata điều khiển thực thi cùng ánh xạ kết quả. Ba thông tin này giúp phân biệt lỗi đăng ký, lỗi tham số, lỗi JDBC và lỗi ánh xạ trước khi đi sâu vào từng cơ chế.