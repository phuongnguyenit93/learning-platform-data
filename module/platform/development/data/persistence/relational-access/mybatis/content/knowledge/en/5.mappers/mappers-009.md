# Phân biệt lời gọi qua Mapper proxy với statement id dạng chuỗi

## 1. Hai cách gọi, cùng nền tảng thực thi

Trong module MYBATIS, ứng dụng chủ động viết SQL và dùng MyBatis để ánh xạ tham số, kết quả về đối tượng Java. Một câu lệnh đã đăng ký có thể được truy cập qua phương thức Mapper hoặc bằng API của `SqlSession` nhận statement ID dạng chuỗi.

Qua Mapper proxy:

```java
CustomerRow customer = session.getMapper(CustomerMapper.class)
        .findById(10L);
```

Qua statement ID:

```java
CustomerRow customer = session.selectOne(
        "example.mybatis.CustomerMapper.findById",
        java.util.Collections.singletonMap("customerId", 10L));
```

Hai lời gọi có thể chọn cùng một `MappedStatement` và đi vào cùng cơ chế executor, JDBC, TypeHandler, result map và cache. Điểm khác nhau chủ yếu nằm ở lớp hợp đồng trước khi thực thi: ai chọn ID, ai đóng gói tham số và ai quyết định cách chuyển kết quả về kiểu Java mong muốn.

Bài học thuộc chương **Mapper**, giúp bạn phân biệt hai đường gọi để thiết kế mã ứng dụng, đọc lỗi binding và chuyển đổi giữa các API mà không vô tình thay đổi ý nghĩa.

Sau bài học, bạn có thể:

- Xác định điều kiện cần để dùng Mapper proxy hoặc statement ID.
- Giải thích cách MyBatis liên hệ interface với metadata câu lệnh.
- Tạo đúng hình dạng đối tượng tham số khi gọi session trực tiếp.
- Chọn đúng API cho một dòng, nhiều dòng hoặc cập nhật dữ liệu.
- Giữ nguyên ranh giới session, giao dịch và cấu hình khi so sánh hai cách gọi.

## 2. Statement ID là định danh, không phải SQL

Với Mapper XML:

```xml
<mapper namespace="example.mybatis.CustomerMapper">
  <select id="findById" resultType="example.mybatis.CustomerRow">
    SELECT id, display_name, city, active
    FROM customer
    WHERE id = #{customerId}
  </select>
</mapper>
```

ID đầy đủ là:

```text
example.mybatis.CustomerMapper.findById
```

Nó kết hợp namespace với ID khai báo của statement. Khi gọi session trực tiếp, chuỗi này dùng để tra metadata trong `Configuration` của session hiện tại.

Đoạn sau không phải cách truyền SQL thô cho MyBatis:

```java
// Sai mục đích API: đối số đầu được hiểu là statement ID.
session.selectOne("SELECT id FROM customer WHERE id = 10");
```

MyBatis sẽ tìm một statement đã đăng ký mang tên chuỗi đó, không tự phân tích đối số như câu SQL mới.

Trong một số tình huống, registry có thể nhận diện tên rút gọn nếu không mơ hồ. Tuy nhiên, nên dùng ID đầy đủ khi gọi bằng chuỗi. Tên ngắn như `findById` dễ xung đột khi nhiều namespace cùng định nghĩa một câu lệnh có tên đó.

Statement ID cũng không phải type alias, tên file Mapper hoặc tên bean Spring. File tên `CustomerSql.xml` vẫn có thể khai báo namespace `example.mybatis.CustomerMapper`; sau khi nạp, định danh câu lệnh dựa trên namespace và ID bên trong.

## 3. Mapper proxy làm thêm những gì?

Một Mapper interface có thể khai báo:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("customerId") long customerId);
}
```

Ứng dụng không tự viết một lớp triển khai `CustomerMapperImpl` chỉ để chuyển tiếp lời gọi sang MyBatis. Khi interface được đăng ký, `session.getMapper(...)` trả một proxy triển khai interface đó.

Với phương thức ánh xạ SQL thông thường, đường xử lý có thể hiểu như sau:

1. Proxy nhận phương thức Java và các đối số.
2. Metadata Mapper xác định statement tương ứng và loại lệnh.
3. MyBatis chuẩn hóa các đối số thành parameter object, có xét `@Param`.
4. Lớp xử lý phương thức chọn thao tác session phù hợp với câu lệnh và kiểu trả về.
5. `SqlSession` chuyển yêu cầu đến executor và các thành phần thực thi.
6. Kết quả được điều chỉnh về hợp đồng phương thức khi cần, rồi trả cho bên gọi.

```mermaid
flowchart TD
    A[Ứng dụng gọi phương thức Mapper] --> B[Mapper proxy và metadata phương thức]
    B --> C[Chọn statement và chuẩn hóa tham số]
    C --> D[SqlSession]
    E[Ứng dụng truyền statement ID và parameter object] --> D
    D --> F[MappedStatement và Executor]
    F --> G[JDBC hoặc kết quả cache phù hợp]
    G --> H[Ánh xạ kết quả]
```

Không phải mọi phương thức gọi trên proxy đều tương đương một SQL. Ví dụ, default method của interface có thể thực hiện mã Java hoặc gọi các phương thức khác; các phương thức như `toString()` cũng có cách xử lý riêng. Bài học tập trung vào phương thức Mapper ánh xạ statement.

### Namespace, phương thức kế thừa và overload

Trong trường hợp trực tiếp, statement thường có ID là tên đầy đủ interface cộng tên phương thức. Với Mapper kế thừa interface khác, cơ chế tìm metadata có thể xét phương thức ở interface cha; không kết luận mọi phương thức luôn có namespace của interface con mà không xem khai báo thực tế.

Không dùng overload chỉ khác kiểu tham số rồi kỳ vọng XML phân biệt bằng toàn bộ chữ ký Java:

```java
// Không thiết kế hai statement chỉ bằng khác biệt kiểu tham số như vậy.
CustomerRow find(long id);
CustomerRow find(String code);
```

Tên kiểu tham số không tự được thêm vào statement ID. Các tên `findById` và `findByCode` giúp hợp đồng rõ và tránh xung đột định danh.

## 4. Bảng đối chiếu trách nhiệm

| Khía cạnh | Qua Mapper proxy | Qua statement ID |
| --- | --- | --- |
| Cách gọi | Phương thức Java trên interface | `selectOne`, `selectList`, `update`... của session |
| Chọn statement | Dựa trên metadata interface/phương thức | Bên gọi cung cấp chuỗi ID |
| Hợp đồng tham số | Chữ ký phương thức và `@Param` | Một parameter object do bên gọi chuẩn bị |
| Hợp đồng kiểu trả về | Kiểu Java của phương thức | API session và kiểu mà bên gọi tiếp nhận |
| Đổi tên phương thức | Công cụ Java hỗ trợ cập nhật chỗ gọi; XML vẫn phải đồng bộ | Chuỗi ID rải rác cần được kiểm soát riêng |
| Điều kiện đăng ký | Cần Mapper interface và statement phù hợp | Cần statement; không bắt buộc có interface tương ứng |
| Session/giao dịch | Theo session mà proxy sử dụng | Theo session trực tiếp nhận lời gọi |
| SQL, result map, handler | Dùng metadata đã nạp | Dùng metadata đã nạp |
| Khả năng gọi sai ở runtime | Sai namespace, statement, ánh xạ vẫn có thể lỗi | Thêm rủi ro gõ sai ID và truyền sai hình dạng tham số |

Mapper proxy tăng khả năng kiểm tra ở mức Java: không thể gọi phương thức không tồn tại hoặc truyền sai số đối số theo chữ ký mà vẫn biên dịch bình thường. Tuy nhiên, nó không khiến SQL và XML trở thành phần được trình biên dịch Java xác minh đầy đủ.

Đường chuỗi vẫn có generic API, nhưng generic không xác nhận kiểu thực của result map. Một phép gán biên dịch được vẫn có thể dẫn đến lỗi ép kiểu hoặc sử dụng sai cấu trúc kết quả khi chạy.

## 5. Khác biệt quan trọng nhất: parameter object

### 5.1. Nhiều đối số được gộp thành một đầu vào

Xét phương thức:

```java
java.util.List<CustomerRow> search(
        @Param("filter") CustomerFilter filter,
        @Param("limit") int limit);
```

MyBatis nhận hai đối số Java và xây dựng cấu trúc tham số có các tên `filter`, `limit` cùng những tên tổng quát mà cơ chế binding có thể cung cấp. XML có thể dùng:

```xml
<if test="filter.active != null">
  AND active = #{filter.active}
</if>
LIMIT #{limit}
```

Khi gọi bằng statement ID, session không nhận metadata chữ ký phương thức để tự tạo cấu trúc đó. Bên gọi cần chuẩn bị parameter object phù hợp:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("filter", filter);
parameters.put("limit", 20);

java.util.List<CustomerRow> rows = session.selectList(
        "example.mybatis.CustomerMapper.search", parameters);
```

Không cần bắt chước mọi tên tổng quát nếu SQL chỉ tham chiếu `filter` và `limit`. Điều cần giữ là các tên, giá trị và đường dẫn mà metadata SQL thực sự sử dụng.

Nếu truyền trực tiếp `filter` thay vì map, XML đang tìm thuộc tính `filter.active` trong một cấu trúc khác với đầu vào dự kiến. Đó là lỗi hình dạng tham số, không phải bằng chứng statement ID đang chọn câu SQL khác.

### 5.2. Một JavaBean không có @Param

Nếu chữ ký là:

```java
java.util.List<CustomerRow> search(CustomerFilter filter);
```

Với JavaBean đơn thông thường, XML có thể đọc trực tiếp thuộc tính như `#{city}`. Khi chuyển sang session trực tiếp, truyền chính JavaBean đó có thể là đầu vào tương đương.

Nếu sau này thêm `@Param("filter")`, XML và chỗ gọi trực tiếp phải được xem xét đồng bộ. Annotation thay đổi tên bao ngoài của đối tượng trong cơ chế binding, không chỉ làm tài liệu dễ đọc hơn.

### 5.3. Tham số scalar có xử lý riêng

Với kiểu đơn giản có TypeHandler phù hợp, chẳng hạn `Long` hoặc `String`, MyBatis có thể lấy giá trị trực tiếp từ parameter object thay vì truy cập một thuộc tính JavaBean theo tên trong placeholder.

Vì vậy, không khẳng định rằng một lời gọi trực tiếp truyền `10L` sẽ luôn lỗi chỉ vì SQL viết `#{customerId}`. Trong nhiều truy vấn scalar đơn giản, nó vẫn hoạt động. Tuy nhiên, điều đó không chứng minh parameter object giống hoàn toàn cấu trúc `@Param`, đặc biệt khi SQL dùng biểu thức động hoặc tham chiếu thêm thuộc tính.

Muốn so sánh hai đường gọi một cách rõ ràng, dùng đầu vào phù hợp với cấu trúc XML đã thiết kế thay vì dựa vào một truy vấn scalar tình cờ thành công.

### 5.4. Tên ràng buộc không phải phép ghép chuỗi

Cả hai đường gọi đều có thể sử dụng `#{...}` và `PreparedStatement`. Truyền statement ID dạng chuỗi không có nghĩa ghép trực tiếp giá trị vào SQL.

Ngược lại, dùng Mapper proxy không tự làm một đoạn `${...}` với đầu vào không kiểm soát trở nên an toàn. Cách ràng buộc do SQL và metadata quyết định, không phải do bên gọi chọn proxy hay chuỗi ID.

## 6. Khác biệt về cách nhận kết quả

### 6.1. Một dòng và nhiều dòng

Proxy có thể xét kiểu trả về của phương thức để dùng đường chọn một hoặc nhiều kết quả. Khi gọi trực tiếp, bên gọi phải chọn API tương ứng:

```java
CustomerRow one = session.selectOne(statementId, parameters);
java.util.List<CustomerRow> many = session.selectList(statementId, parameters);
```

Không chỉ đổi biến nhận thành `List<CustomerRow>` rồi giữ `selectOne(...)` để mong API tự chuyển sang nhiều dòng. `selectOne` có ngữ nghĩa chọn tối đa một đối tượng; nếu kết quả có nhiều dòng, có thể phát sinh `TooManyResultsException`.

Với đường chọn một, không có dữ liệu thường trả `null`. Kiểu primitive của Mapper không nhận được `null`; cần thiết kế SQL hoặc kiểu trả về phù hợp. Với đường danh sách thông thường, không có dữ liệu được biểu diễn bằng danh sách rỗng.

### 6.2. Optional và Map có thêm quy ước

Mapper trả `Optional<CustomerRow>` có thể được lớp xử lý phương thức bọc kết quả theo hỗ trợ của MyBatis. API `session.selectOne(...)` không tự trả Optional chỉ vì biến bên trái được khai báo như vậy; bên gọi cần tự bọc khi sử dụng API đó.

Một Mapper trả `Map<String, Object>` không mặc nhiên có nghĩa chọn nhiều dòng rồi đánh khóa. Nếu có `@MapKey`, lớp xử lý phương thức có thể dùng đường `selectMap`; gọi trực tiếp cần cung cấp khóa tương ứng:

```java
java.util.Map<Long, CustomerRow> byId = session.selectMap(
        statementId, parameters, "id");
```

Khóa phải phù hợp với thuộc tính kết quả và chính sách dữ liệu; các dòng có khóa trùng có thể ghi đè nhau trong map. Không chuyển đổi giữa `selectList`, `selectOne` và `selectMap` chỉ bằng thay kiểu biến nhận.

### 6.3. Cập nhật dữ liệu

Mapper `int updateName(...)` thường trả số dòng tác động trong chế độ thực thi thông thường. Gọi trực tiếp dùng `session.update(id, parameters)` cũng trả `int`.

Proxy còn có quy tắc chuyển kết quả cập nhật sang một số kiểu trả về được hỗ trợ, chẳng hạn boolean biểu diễn có dòng tác động. Không suy ra rằng session trực tiếp sẽ tự áp dụng quy ước đó chỉ dựa vào tên statement.

Số dòng tác động không phải ID sinh tự động. Khi có generated keys, ID thường được ghi về đối tượng tham số theo `keyProperty`/`keyColumn` và chiến lược khóa đã cấu hình.

## 7. Ví dụ đầy đủ về hai đường gọi

Ví dụ sử dụng PostgreSQL và SQL `LIMIT`. Ứng dụng thực hành cần MyBatis, JDBC driver, DataSource và factory đã được cấu hình; các đoạn dưới tập trung vào interface, XML, đầu vào và lời gọi.

### 7.1. Dữ liệu minh họa

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(200) NOT NULL,
    city VARCHAR(100),
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, display_name, city, active)
VALUES
    (10, 'Nguyễn Minh An', 'Hồ Chí Minh', TRUE),
    (11, 'Trần Thu Hà', 'Hà Nội', TRUE),
    (12, 'Lê Đức Nam', 'Hồ Chí Minh', FALSE);
```

### 7.2. Lớp kết quả

```java
package example.mybatis;

public class CustomerRow {
    private Long id;
    private String displayName;
    private String city;
    private Boolean active;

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

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 7.3. Đối tượng điều kiện

```java
package example.mybatis;

public class CustomerFilter {
    private Boolean active;
    private String city;

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

`active=null` nghĩa là không lọc theo trạng thái, còn `false` nghĩa là lọc khách hàng không hoạt động. `city=null` nghĩa là bỏ qua bộ lọc thành phố.

### 7.4. Mapper interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerRow findById(@Param("customerId") long customerId);

    List<CustomerRow> search(
            @Param("filter") CustomerFilter filter,
            @Param("limit") int limit);

    int rename(
            @Param("customerId") long customerId,
            @Param("displayName") String displayName);
}
```

Hợp đồng `search` yêu cầu filter không `null` và limit dương, có giới hạn phù hợp. `rename` yêu cầu tên hợp lệ theo quy tắc ứng dụng. Kiểm tra đó thuộc lớp tiếp nhận yêu cầu/service trước khi gọi Mapper hoặc session trực tiếp.

### 7.5. Mapper XML

Đặt tài nguyên tại `mapper/CustomerMapper.xml` trên classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerMapper">
  <resultMap id="customerRowMap" type="example.mybatis.CustomerRow">
    <id property="id" column="id"/>
    <result property="displayName" column="display_name"/>
    <result property="city" column="city"/>
    <result property="active" column="active"/>
  </resultMap>

  <select id="findById" resultMap="customerRowMap">
    SELECT id, display_name, city, active
    FROM customer
    WHERE id = #{customerId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="customerRowMap">
    SELECT id, display_name, city, active
    FROM customer
    <where>
      <if test="filter.active != null">
        AND active = #{filter.active,jdbcType=BOOLEAN}
      </if>
      <if test="filter.city != null">
        AND city = #{filter.city,jdbcType=VARCHAR}
      </if>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
  </select>

  <update id="rename">
    UPDATE customer
    SET display_name = #{displayName,jdbcType=VARCHAR}
    WHERE id = #{customerId,jdbcType=BIGINT}
  </update>
</mapper>
```

Ví dụ đầu bài dùng `resultType` để minh họa statement ID ngắn gọn. Ở phiên bản đầy đủ này, result map tường minh ánh xạ `display_name` sang `displayName` mà không phụ thuộc setting tự chuyển tên cột.

Trong cấu hình core đã có environment/DataSource, nạp resource bằng:

```xml
<mappers>
  <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

Namespace khớp interface, nên quá trình nạp XML có thể liên kết interface tương ứng. Không chỉ đặt file trong resources rồi giả định nó đã được nạp.

### 7.6. Gọi truy vấn bằng cả hai cách

```java
package example.mybatis;

import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.session.SqlSession;

public final class CustomerCalls {
    private static final String NAMESPACE = "example.mybatis.CustomerMapper.";

    private CustomerCalls() {
    }

    public static CustomerRow findUsingProxy(SqlSession session, long id) {
        return session.getMapper(CustomerMapper.class).findById(id);
    }

    public static CustomerRow findUsingStatementId(SqlSession session, long id) {
        return session.selectOne(
                NAMESPACE + "findById",
                Collections.singletonMap("customerId", id));
    }

    public static List<CustomerRow> searchUsingProxy(
            SqlSession session, CustomerFilter filter, int limit) {
        return session.getMapper(CustomerMapper.class).search(filter, limit);
    }

    public static List<CustomerRow> searchUsingStatementId(
            SqlSession session, CustomerFilter filter, int limit) {
        Map<String, Object> parameters = new HashMap<>();
        parameters.put("filter", filter);
        parameters.put("limit", limit);
        return session.selectList(NAMESPACE + "search", parameters);
    }
}
```

Các hàm nhận session từ bên ngoài và không tự đóng nó. Bên mở session chịu trách nhiệm vòng đời và giao dịch. Cách tổ chức này giúp so sánh đúng hai lớp gọi mà không vô tình dùng hai factory hoặc hai phạm vi giao dịch khác nhau.

Một điểm sử dụng:

```java
CustomerFilter filter = new CustomerFilter();
filter.setActive(true);
filter.setCity("Hồ Chí Minh");

try (SqlSession session = factory.openSession()) {
    List<CustomerRow> viaProxy = CustomerCalls.searchUsingProxy(
            session, filter, 10);
    List<CustomerRow> viaId = CustomerCalls.searchUsingStatementId(
            session, filter, 10);

    System.out.println(viaProxy.size());
    System.out.println(viaId.size());
}
```

Với dữ liệu mẫu và không có thay đổi đồng thời, cả hai danh sách có khách hàng ID `10`. Không dùng `List.equals(...)` để chứng minh ánh xạ tương đương nếu DTO chưa có quy tắc `equals` phù hợp; có thể đối chiếu ID và các trường cần thiết.

Hai lời gọi nối tiếp trên cùng session có thể dùng cache. Việc nhận cùng dữ liệu không chứng minh đã có hai lần thực thi JDBC; cần kiểm soát cache riêng nếu mục tiêu là quan sát SQL gửi xuống database.

### 7.7. Cập nhật bằng hai cách tương ứng

Qua proxy:

```java
int changed = session.getMapper(CustomerMapper.class)
        .rename(10L, "Nguyễn Minh An mới");
```

Qua ID:

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("customerId", 10L);
parameters.put("displayName", "Nguyễn Minh An mới");

int changed = session.update(
        "example.mybatis.CustomerMapper.rename", parameters);
```

Đây là hai cách thay thế để gọi cùng cập nhật, không phải yêu cầu chạy cả hai liên tiếp. Với session Java thuần có auto-commit tắt, bên điều phối cần commit khi công việc thành công hoặc rollback khi thất bại.

Giá trị `changed` phải được diễn giải trong chế độ executor đang sử dụng. Với batch, việc gom lệnh làm kết quả thực tế chưa nhất thiết có ngay sau lời gọi.

## 8. Điều kiện đăng ký không hoàn toàn giống nhau

### 8.1. Proxy cần interface được MyBatis biết đến

`session.getMapper(CustomerMapper.class)` cần interface có trong Mapper registry của cấu hình hiện tại. Chỉ có file `.class` trên classpath chưa đủ để lấy proxy từ mọi factory.

Sau khi có proxy, một phương thức vẫn có thể lỗi nếu statement tương ứng chưa tồn tại hoặc khai báo không đúng. Hai trạng thái “Mapper đã đăng ký” và “phương thức có statement phù hợp” cần được kiểm tra riêng.

### 8.2. Statement có thể tồn tại mà không có interface

Ví dụ một tài nguyên XML dùng namespace nghiệp vụ:

```xml
<mapper namespace="catalog.customer.read">
  <select id="findActive" resultType="example.mybatis.CustomerRow">
    SELECT id, display_name AS "displayName", city, active
    FROM customer
    WHERE active = TRUE
    ORDER BY id
  </select>
</mapper>
```

Đây là fragment Mapper minh họa; khi tạo file thực tế vẫn cần phần khai báo XML/DTD phù hợp và phải nạp tài nguyên. Namespace này không bắt buộc tương ứng một Java interface.

Sau khi statement đã được đăng ký, có thể gọi:

```java
List<CustomerRow> rows = session.selectList(
        "catalog.customer.read.findActive");
```

Không thể chỉ viết `session.getMapper(...)` cho một interface chưa tồn tại/được đăng ký rồi mong MyBatis suy ra hợp đồng từ namespace chuỗi tùy ý.

### 8.3. Annotation cũng tạo statement

Mapper annotation là một nguồn khác của metadata:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface AnnotatedCustomerMapper {
    @Select("SELECT id, display_name, city, active "
            + "FROM customer WHERE id = #{customerId}")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "city", property = "city"),
        @Result(column = "active", property = "active")
    })
    CustomerRow findById(@Param("customerId") long customerId);
}
```

Sau khi interface annotation được đăng ký, statement như `example.mybatis.AnnotatedCustomerMapper.findById` có thể được gọi bằng API session theo ID. Đường chuỗi không chỉ dành cho XML, còn proxy không chỉ dành cho annotation.

Không giữ hai nguồn khai báo độc lập cùng ID rồi mong proxy và chuỗi mỗi bên tự chọn một nguồn riêng. Trong cùng cấu hình, hai đường gọi đều tra metadata statement đã được đăng ký.

## 9. Những điều không đổi khi đổi cách gọi

### 9.1. Giao dịch và vòng đời session

Proxy gắn với session Java thuần không tự tạo một giao dịch hoàn toàn khác mỗi lần gọi. Gọi bằng ID cũng không mặc định auto-commit chỉ vì bỏ qua interface.

Nếu cả hai đi qua cùng session, chúng dùng cùng cơ chế giao dịch của session đó. Commit/rollback và đóng session thuộc ranh giới công việc do ứng dụng hoặc framework quản lý.

Không lưu Mapper proxy từ session Java thuần vào singleton để dùng sau khi session đã đóng. Không chia sẻ một `DefaultSqlSession` giữa các luồng. Đường gọi bằng chuỗi không loại bỏ các quy tắc tài nguyên này.

### 9.2. Cache

Không có một cache kết quả truy vấn độc lập chỉ vì lời gọi đi qua Mapper proxy. Proxy có thể lưu metadata xử lý phương thức, nhưng cache kết quả SQL thuộc các cơ chế cache của executor/MyBatis.

Trong executor chuẩn, cache key liên quan statement ID, SQL cụ thể, các giá trị tham số, phân trang `RowBounds` và environment khi có. Chỉ khác lớp gọi proxy/chuỗi không tự tạo một khóa cache khác.

Hai đầu vào có hình dạng khác nhau vẫn có thể dẫn tới SQL và giá trị ràng buộc tương đương, nhưng không được giả định điều đó nếu biểu thức động đọc chúng khác nhau. Muốn kết luận về cache, phải xét `BoundSql` và các điều kiện thực tế.

Nếu cần xác minh SQL thực sự chạy khi so sánh, kiểm soát local cache và cache cấp hai. `session.clearCache()` xử lý local cache; nó không tự làm sạch mọi cache cấp hai của ứng dụng.

### 9.3. Executor và batch

Cùng session dùng executor batch thì cả proxy và API cập nhật trực tiếp đều chịu hành vi gom lệnh tương ứng. Chuyển từ `mapper.rename(...)` sang `session.update(...)` không phải cách buộc statement trong session batch thực thi ngay.

Kết quả cập nhật và generated keys phải được xét theo thời điểm flush/commit và hỗ trợ JDBC. Không kiểm tra `rows == 1` như kết quả cuối cùng trước khi hiểu chế độ batch đang dùng.

### 9.4. SQL, TypeHandler và result map

Với cùng statement và đầu vào tương đương, hai cách gọi dùng cùng metadata chuyển đổi dữ liệu. Nếu một kiểu nghiệp vụ cần TypeHandler, việc bỏ qua proxy không tự loại bỏ yêu cầu đó.

Tương tự, SQL thiếu index, join quá nhiều dòng hoặc ánh xạ cột sai vẫn cần được sửa ở đúng lớp. Proxy không tự tối ưu SQL; statement ID cũng không tự làm đường JDBC nhanh hơn một cách có ý nghĩa cho mọi ứng dụng.

## 10. Khi dùng Spring Boot và MyBatis-Spring

Trong ứng dụng Spring, Mapper bean thường được cơ chế tích hợp tạo và phối hợp với `SqlSessionTemplate` để tham gia giao dịch hiện tại. Đây là vòng đời được quản lý, khác việc tự mở session rồi giữ proxy thủ công.

Có thể dùng API nhận ID qua `SqlSessionTemplate` khi thiết kế cần, nhưng vẫn cần giữ đúng cấu hình và giao dịch do Spring quản lý. Không tự gọi `factory.openSession()` trong một service rồi mặc định session mới sẽ cùng giao dịch với Mapper đã được tiêm.

Với API session được Spring quản lý, không sao chép máy móc mẫu `commit()`, `rollback()` hoặc `close()` của session Java thuần; giao dịch và tài nguyên được điều phối theo hợp đồng tích hợp. Ranh giới thường đặt ở service qua cơ chế giao dịch Spring phù hợp.

Nếu có nhiều factory/DataSource, phải xác minh Mapper bean và session/template trực tiếp cùng trỏ đến cấu hình dự kiến. So sánh proxy từ factory A với statement ID trên factory B không còn là so sánh hai cách truy cập cùng một statement trong cùng ngữ cảnh.

## 11. Chọn cách gọi theo bối cảnh

### Ưu tiên Mapper interface trong mã nghiệp vụ ổn định

Interface có tên phương thức, tham số và kiểu trả về rõ ràng, hỗ trợ điều hướng mã và refactor Java. Nó cũng giúp service công bố phụ thuộc vào hợp đồng truy cập dữ liệu cụ thể thay vì tự biết nhiều chuỗi ID.

Tuy nhiên, khi đổi tên interface hoặc phương thức phải cập nhật XML/namespace/ID tương ứng. Công cụ refactor Java không bảo đảm tự sửa mọi chuỗi trong tài nguyên hoặc cấu hình bên ngoài.

### Dùng statement ID khi có nhu cầu trực tiếp rõ ràng

Đường này phù hợp với mã tích hợp cũ, một lớp hạ tầng đã có hợp đồng điều phối riêng hoặc tài nguyên SQL được tổ chức không gắn interface. Khi dùng, nên:

- Tập trung ID đầy đủ vào nơi có thể kiểm soát.
- Định nghĩa rõ cấu trúc parameter object.
- Dùng API session đúng ngữ nghĩa một dòng, danh sách, map hoặc cập nhật.
- Kiểm tra binding và ánh xạ với cấu hình thực tế.

Không cho client bên ngoài tùy ý gửi statement ID rồi gọi trực tiếp. Dù ID không phải SQL thô, việc cho chọn một statement bất kỳ có thể vượt khỏi tập thao tác và phạm vi dữ liệu mà chức năng cho phép.

Không cần tạo thêm một lớp bao tổng quát chỉ để biến mọi phương thức Mapper thành `execute(String, Map)`; cách đó có thể làm mất lợi ích của hợp đồng kiểu dữ liệu đã có.

## 12. Khoanh vùng lỗi khi hai cách gọi cho hành vi khác nhau

| Triệu chứng | Cần kiểm tra |
| --- | --- |
| Lấy proxy thất bại nhưng chuỗi gọi được | Interface đã đăng ký trong đúng Mapper registry chưa |
| Proxy gọi được nhưng chuỗi báo thiếu statement | ID đầy đủ có đúng không, có đang dùng cùng factory không |
| Cả hai báo thiếu statement | Tài nguyên/annotation có được nạp, namespace và ID có khớp không |
| Cùng ID nhưng lỗi thuộc tính tham số ở một đường | Parameter object có cùng các tên và đường dẫn SQL cần không |
| Direct call lỗi nhiều kết quả | Có dùng `selectOne` cho statement trả nhiều dòng không |
| Direct call lỗi ép kiểu | Result map thực sự tạo lớp nào, kiểu nhận có đúng không |
| Optional hoặc map không như Mapper | Có thiếu bước bọc kết quả hoặc API `selectMap`/map key không |
| Cập nhật không được giữ lại | Session/giao dịch có commit theo đúng cơ chế quản lý không |
| Gọi lần hai không thấy SQL trong log | Local cache/cache cấp hai có trả kết quả không |
| Batch chưa có số dòng/khóa ngay | Đã đến thời điểm thực thi/flush tương ứng chưa |

Có thể kiểm tra metadata ở factory đang dùng:

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

System.out.println(configuration.hasMapper(CustomerMapper.class));
System.out.println(configuration.hasStatement(
        "example.mybatis.CustomerMapper.search"));
```

Nếu cần khảo sát sâu hơn, lấy `MappedStatement`, tạo `BoundSql` với đúng đầu vào rồi đối chiếu SQL và parameter mappings. Tạo `BoundSql` thành công chưa chứng minh database chấp nhận SQL hoặc ánh xạ mọi dữ liệu thực tế đều đúng.

Chỉ ghi thông tin cần thiết khi chẩn đoán. Statement ID và tên tham số thường hữu ích; giá trị tham số có thể chứa dữ liệu nhạy cảm. Không tự thay mọi dấu `?` bằng chuỗi giá trị rồi coi đó là biểu diễn chính xác của `PreparedStatement`.

## 13. Bài tập thực hành

1. Với schema và Mapper của ví dụ, gọi `findById` qua proxy và ID đầy đủ. Đối chiếu các trường của DTO, không chỉ số dòng.
2. Gọi `search` bằng map có `filter` và `limit`, sau đó cố ý truyền trực tiếp JavaBean filter. Giải thích sự khác biệt hình dạng tham số thay vì đổi ngẫu nhiên tên placeholder.
3. Dùng `selectOne` cho truy vấn search trả hai khách hàng. Xác định vì sao generic kiểu nhận không thay đổi ngữ nghĩa của API.
4. Tạo một Mapper XML có namespace không gắn interface, nạp nó rồi gọi qua statement ID. Phân biệt việc statement tồn tại với việc interface có proxy.
5. Đăng ký Mapper annotation và gọi statement tương ứng bằng ID. Giải thích vì sao nguồn SQL và lớp gọi là hai quyết định độc lập.
6. So sánh hai cách gọi trên cùng session khi có local cache, rồi thiết kế phép kiểm tra SQL thực thi có kiểm soát cache. Chỉ ra giới hạn của `clearCache()`.
7. Thực hiện cập nhật theo hai cách thay thế trong một ứng dụng thử nghiệm, lần lượt commit và rollback. Xác định hành vi do session/giao dịch quyết định, không do có hay không có proxy.

Bài làm đạt yêu cầu khi bạn xác định được statement thực sự được chọn, parameter object mà SQL nhìn thấy, API nhận kết quả và session/factory đang quản lý lời gọi. Bốn yếu tố này giúp giải thích phần lớn khác biệt quan sát được giữa Mapper proxy và statement ID dạng chuỗi.