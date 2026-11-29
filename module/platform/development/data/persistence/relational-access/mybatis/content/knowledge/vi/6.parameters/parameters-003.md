# Truyền Map và xác định tên khóa được sử dụng

## 1. Map là một hợp đồng đầu vào của Mapper

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng MyBatis để bind tham số, ánh xạ kết quả về đối tượng một cách nhất quán. Khi truyền `Map` vào Mapper, mỗi khóa là một phần của hợp đồng giữa mã Java và biểu thức tham số trong SQL.

Bài học thuộc chương **Tham số**, tập trung vào câu hỏi: biểu thức như `#{tenantId}`, `#{filters.status}` hoặc `#{filters.customer.id}` thực sự tìm giá trị ở đâu?

Map thuận tiện khi có tập bộ lọc linh hoạt hoặc đầu vào được xây dựng theo điều kiện. Tuy nhiên, nó không có cùng khả năng kiểm tra tên field và kiểu dữ liệu ở thời điểm biên dịch như một lớp tham số chuyên biệt. Đặt sai khóa có thể gây lỗi, tạo giá trị `null` hoặc khiến điều kiện SQL động không được sinh ra.

Sau bài học, bạn cần:

- Phân biệt Map truyền trực tiếp và Map được đặt tên bằng `@Param`.
- Viết biểu thức tham số khớp chính xác cấu trúc đầu vào.
- Phân biệt khóa không tồn tại, giá trị `null` và chuỗi rỗng.
- Kiểm tra kiểu giá trị, tham số bắt buộc và phạm vi dữ liệu trước khi gọi Mapper.
- Giữ an toàn khi Map được dùng cùng SQL động, danh sách và cập nhật từng phần.

Các nguyên tắc này tiếp tục áp dụng khi có TypeHandler, giao dịch, cache, batch hoặc tích hợp Spring Boot; những thành phần đó không tự sửa một hợp đồng khóa Map sai.

## 2. Quy tắc tên quan trọng nhất

Xét một Map:

```java
Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("status", "PAID");
```

Tên biến Java là `filters`, nhưng tên biến không tự trở thành tiền tố trong mọi trường hợp. Cần đọc chữ ký Mapper để biết ngữ cảnh tham số:

| Chữ ký Mapper | Biểu thức điển hình |
| --- | --- |
| `findIds(Map<String, Object> filters)` | `#{tenantId}`, `#{status}` |
| `findIds(@Param("filters") Map<String, Object> filters)` | `#{filters.tenantId}`, `#{filters.status}` |
| `findIds(@Param("tenantId") long tenantId, @Param("filters") Map<String, Object> filters)` | `#{tenantId}` và `#{filters.status}` |

Bảng xét Mapper gọi theo cơ chế thông thường với Map đầu vào như trên. Không lấy các tên tự sinh như `param1` làm hợp đồng chính nếu có thể khai báo tên tường minh bằng `@Param`.

Một câu hỏi hiệu quả khi gặp lỗi bind là:

> Ở gốc của ngữ cảnh tham số, ta đang có chính Map đầu vào hay một cấu trúc chứa Map đó dưới tên đã khai báo?

## 3. Một Map duy nhất không có @Param

### 3.1. Mapper interface

```java
public interface RawOrderMapper {
    List<Long> findIds(Map<String, Object> parameters);
}
```

Các kiểu `List`, `Map` thuộc `java.util`. Giả sử namespace XML khớp tên đầy đủ của interface và Mapper đã được đăng ký.

### 3.2. Giá trị đầu vào

```java
Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 10L);
parameters.put("status", "PAID");
List<Long> ids = mapper.findIds(parameters);
```

### 3.3. SQL tương ứng

```xml
<select id="findIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND status = #{status}
    ORDER BY id
</select>
```

Map được dùng làm đối tượng tham số trực tiếp. Biểu thức `#{status}` tìm giá trị dưới khóa `status`.

Không viết `#{parameters.status}` chỉ vì biến trong interface có tên `parameters`. Trong trường hợp một Map không có `@Param` này, tên biến Java không tự tạo một lớp bao tên `parameters` quanh các entry.

Các thiết lập giữ tên tham số của trình biên dịch hoặc `useActualParamName` không phải lý do để bỏ qua quy tắc cấu trúc đầu vào cụ thể. Khi muốn có tiền tố rõ ràng, khai báo `@Param` và dùng đúng tiền tố đó.

## 4. Map được đặt tên bằng @Param

### 4.1. Mapper interface

```java
package example.mybatis;

import java.util.List;
import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<Long> searchIds(@Param("filters") Map<String, Object> filters);
}
```

### 4.2. Cấu trúc cần hình dung

```text
Ngữ cảnh tham số Mapper
  └─ filters
      ├─ tenantId → 10L
      └─ status   → "PAID"
```

Tên `filters` đến từ `@Param("filters")`, không phải một khóa bạn bắt buộc tự thêm vào Map đầu vào.

### 4.3. SQL phải dùng đường dẫn có tiền tố

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{filters.tenantId}
      AND status = #{filters.status}
    ORDER BY id
</select>
```

Caller vẫn truyền trực tiếp Map có các entry `tenantId` và `status`:

```java
Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("status", "PAID");
List<Long> ids = mapper.searchIds(filters);
```

Không thêm một entry `filters` chứa chính Map đó chỉ để bắt chước tiền tố. Nếu tự tạo thêm một tầng bao, cấu trúc dữ liệu sẽ khác và đường dẫn SQL cũng phải khác theo.

Nếu đổi annotation thành `@Param("criteria")`, phải đổi các biểu thức thành `#{criteria.tenantId}`, `#{criteria.status}` và các biểu thức SQL động tương ứng. Không chỉ đổi phần `#{...}` mà quên phần `test` của `<if>`.

## 5. Nhiều tham số và một Map

Ví dụ đưa tenant bắt buộc ra ngoài Map:

```java
List<Long> searchIds(
        @Param("tenantId") long tenantId,
        @Param("filters") Map<String, Object> filters);
```

SQL:

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    WHERE tenant_id = #{tenantId}
    <if test="filters != null and filters.status != null">
        AND status = #{filters.status}
    </if>
    ORDER BY id
</select>
```

Các entry của `filters` không tự được nhập chung vào gốc ngữ cảnh. Nếu Map cũng có một entry tên `tenantId`, thì:

```text
#{tenantId}          → tham số tenantId bên ngoài
#{filters.tenantId}  → entry tenantId bên trong Map
```

Đây là hai đường dẫn khác nhau. Tránh giữ hai bản của cùng một dữ liệu bắt buộc nếu không có mục đích rõ ràng, vì chúng có thể mâu thuẫn.

Tách tenant khỏi Map bộ lọc cũng giúp thể hiện rằng tenant là đầu vào bắt buộc. Tuy nhiên, giá trị đó vẫn phải đến từ ngữ cảnh và quy tắc truy cập phù hợp, không mặc định tin mọi dữ liệu client gửi lên.

## 6. Tên khóa phải khớp, không được tự chuẩn hóa

Với `HashMap<String, Object>` thông thường, các khóa sau khác nhau:

```text
status
Status
STATUS
orderStatus
order_status
```

Nếu Java dùng:

```java
filters.put("order_status", "PAID");
```

thì biểu thức theo cấu trúc đó phải tham chiếu đúng khóa, chẳng hạn `#{filters.order_status}`. Viết `#{filters.orderStatus}` không tự chuyển khóa snake_case sang camelCase.

Thiết lập như `mapUnderscoreToCamelCase` liên quan đến ánh xạ kết quả theo cơ chế của MyBatis, không phải một bộ đổi tên tự động cho mọi entry của Map đầu vào.

Quy ước thực hành thuận tiện:

- Dùng khóa String có tên đơn giản, nhất quán, chẳng hạn `tenantId`, `minTotal`, `customer`.
- Không dùng khoảng trắng, dấu chấm hoặc dấu ngoặc trong tên khóa nếu không có yêu cầu đặc biệt.
- Dành dấu chấm cho đường dẫn cấu trúc lồng nhau.
- Với hợp đồng được dùng nhiều nơi, cân nhắc hằng số tên khóa hoặc một lớp tham số chuyên biệt.

Không đặt tên khóa phụ thuộc vào thứ tự `put`. MyBatis không quyết định giá trị của `#{status}` bằng entry thứ hai hay thứ ba trong Map.

## 7. Map lồng nhau và đường dẫn thuộc tính

Tạo đầu vào:

```java
Map<String, Object> customer = new HashMap<>();
customer.put("id", 901L);

Map<String, Object> filters = new HashMap<>();
filters.put("tenantId", 10L);
filters.put("customer", customer);
```

Với chữ ký có `@Param("filters")`, đường dẫn:

```xml
#{filters.customer.id}
```

được hiểu theo cấu trúc:

```text
filters → entry customer → entry id → 901L
```

Không tương đương với việc tạo một entry phẳng:

```java
filters.put("customer.id", 901L);
```

Biểu thức có dấu chấm thường thể hiện điều hướng qua cấu trúc; không nên dùng tên khóa phẳng có dấu chấm rồi kỳ vọng mọi cơ chế truy cập sẽ hiểu nó như một khóa literal.

Nếu `customer` có thể vắng mặt, điều kiện động cần phản ánh điều đó:

```xml
<if test="filters.customer != null and filters.customer.id != null">
    AND customer_id = #{filters.customer.id}
</if>
```

Không giả định mọi đường dẫn lồng nhau với phần tử trung gian null đều được xử lý giống nhau trong mọi biểu thức. Kiểm tra cấu trúc và hợp đồng null ngay ở ranh giới đầu vào giúp giảm các tình huống khó đoán.

## 8. Khóa thiếu, null và chuỗi rỗng là ba trạng thái

```java
Map<String, Object> values = new HashMap<>();
// Không có entry phone.

values.put("phone", null);
// Có entry phone, giá trị null.

values.put("phone", "");
// Có entry phone, giá trị chuỗi rỗng.
```

Với Java Map:

```java
values.get("phone");
values.containsKey("phone");
```

`get` có thể trả `null` cho cả trường hợp khóa thiếu và trường hợp khóa tồn tại với giá trị null. `containsKey` giúp phân biệt hai trạng thái đó.

### 8.1. Không phải khóa thiếu nào cũng gây Parameter not found

Cần phân biệt hai tầng:

- Một `HashMap` đầu vào thông thường có thể trả `null` khi truy cập khóa không tồn tại. Khi bind, giá trị có thể thành `NULL` hoặc gây lỗi kiểu theo cấu hình/driver.
- Cấu trúc tham số do MyBatis tạo để quản lý các tên như `@Param` có thể báo lỗi khi tên ở tầng đó không tồn tại.

Ví dụ với `@Param("filters")`:

```text
#{status}          → sai tầng nếu chỉ có tên filters ở gốc
#{filters.status}  → đúng tầng; entry status vẫn có thể thiếu
```

Sai tiền tố có thể gây lỗi rõ ràng, trong khi sai một khóa bên trong Map lại có thể thành null hoặc khiến nhánh `<if>` bị bỏ qua. Không dùng việc “không thấy ngoại lệ” để kết luận tất cả khóa đã đúng.

### 8.2. NULL trong SQL không phải phép so sánh thông thường

```xml
AND status = #{filters.status,jdbcType=VARCHAR}
```

Nếu giá trị là null, bind đúng kiểu JDBC không biến điều kiện trên thành `status IS NULL`. SQL có ngữ nghĩa riêng cho NULL.

Nếu nghiệp vụ cần tìm các dòng có cột NULL, phải thể hiện nhánh `IS NULL` một cách có chủ đích. Nếu null có nghĩa “bỏ bộ lọc”, dùng điều kiện động để bỏ cả mệnh đề đó.

### 8.3. Chuỗi rỗng cần hợp đồng riêng

Quy định rõ chuỗi rỗng có bị từ chối, được chuẩn hóa thành không lọc hay là một giá trị cần tìm. Không để mỗi Mapper tự xử lý một cách khác nhau chỉ vì Map cho phép mọi giá trị.

## 9. Ví dụ đầy đủ: Map bộ lọc tìm mã đơn hàng

Ví dụ dùng PostgreSQL và một bảng `orders` có các cột:

```text
id            BIGINT
 tenant_id    BIGINT
 customer_id  BIGINT
 status       VARCHAR
 total_amount NUMERIC
```

Các tên cột biểu diễn lược đồ cần có trong dự án thực hành; cấu hình kết nối, dữ liệu thử và đăng ký Mapper phải được chuẩn bị trước. Phần dưới tập trung vào hợp đồng Map, không xây dựng lại toàn bộ ứng dụng.

### 9.1. Hợp đồng khóa

| Khóa dưới filters | Kiểu Java dự kiến | Bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `tenantId` | `Long` | Có | Giới hạn phạm vi tenant |
| `limit` | `Integer` | Có | Giới hạn số dòng của một lần đọc |
| `status` | `String` | Không | Một trạng thái được hỗ trợ |
| `minTotal` | `BigDecimal` | Không | Tổng tiền tối thiểu, không âm |
| `customer` | `Map<String, Object>` | Không | Nhóm thông tin khách hàng |
| `customer.id` | `Long` trong Map customer | Khi có customer | Mã khách hàng dương |

Dòng `customer.id` mô tả đường dẫn, không phải một khóa phẳng chứa dấu chấm.

### 9.2. Tạo Map qua một hàm có kiểm tra

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

public final class OrderFilterFactory {
    private OrderFilterFactory() {
    }

    public static Map<String, Object> create(
            long tenantId,
            int limit,
            String status,
            BigDecimal minTotal,
            Long customerId) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId phải dương");
        }
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit phải nằm trong 1..200");
        }
        if (minTotal != null && minTotal.signum() < 0) {
            throw new IllegalArgumentException("minTotal không được âm");
        }
        if (customerId != null && customerId <= 0) {
            throw new IllegalArgumentException("customerId phải dương");
        }

        Map<String, Object> filters = new HashMap<>();
        filters.put("tenantId", tenantId);
        filters.put("limit", limit);
        if (status != null) {
            String normalizedStatus = status.trim();
            if (!"NEW".equals(normalizedStatus)
                    && !"PAID".equals(normalizedStatus)
                    && !"CANCELLED".equals(normalizedStatus)) {
                throw new IllegalArgumentException("Trạng thái không hợp lệ");
            }
            filters.put("status", normalizedStatus);
        }
        if (minTotal != null) {
            filters.put("minTotal", minTotal);
        }
        if (customerId != null) {
            Map<String, Object> customer = new HashMap<>();
            customer.put("id", customerId);
            filters.put("customer", customer);
        }
        return filters;
    }
}
```

Giới hạn `200` là quy ước của bài thực hành, không phải giới hạn mặc định MyBatis. Quy tắc trạng thái cũng thuộc ứng dụng, không phải tính năng tự suy luận từ tên khóa.

Hàm này tạo Map đọc cho truy vấn. Nếu cho các caller khác truyền Map tùy ý vào cùng Mapper, cần giữ các quy tắc kiểm tra tương đương; chỉ có kiểu `Map<String, Object>` không ngăn họ bỏ `tenantId` hoặc thay kiểu giá trị.

### 9.3. Mapper XML

Dùng interface `OrderSearchMapper` có `@Param("filters")` đã khai báo ở phần trước:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.OrderSearchMapper">
    <select id="searchIds" resultType="long">
        SELECT id
        FROM orders
        WHERE tenant_id = #{filters.tenantId,jdbcType=BIGINT}
        <if test="filters.status != null">
            AND status = #{filters.status,jdbcType=VARCHAR}
        </if>
        <if test="filters.minTotal != null">
            AND total_amount &gt;= #{filters.minTotal,jdbcType=NUMERIC}
        </if>
        <if test="filters.customer != null and filters.customer.id != null">
            AND customer_id = #{filters.customer.id,jdbcType=BIGINT}
        </if>
        ORDER BY id
        LIMIT #{filters.limit,jdbcType=INTEGER}
    </select>
</mapper>
```

Điều kiện tenant luôn có trong SQL, không đặt nó trong một `<if>` tự bỏ lọc khi thiếu đầu vào. Đồng thời vẫn phải từ chối Map không hợp lệ trước khi gọi, thay vì coi bind null là một cơ chế kiểm tra nghiệp vụ.

### 9.4. Gọi trong phạm vi phiên

```java
Map<String, Object> filters = OrderFilterFactory.create(
        10L, 50, "PAID", new BigDecimal("100000"), 901L);

try (SqlSession session = factory.openSession()) {
    OrderSearchMapper mapper = session.getMapper(OrderSearchMapper.class);
    List<Long> ids = mapper.searchIds(filters);
    System.out.println(ids);
}
```

Các kiểu `Map`, `List` thuộc `java.util`; `BigDecimal` thuộc `java.math`; `SqlSession` thuộc `org.apache.ibatis.session`. Giả định factory đã được dựng và Mapper XML đã được đăng ký với namespace chính xác.

### 9.5. Thứ tự bind đến từ SQL

SQL sau xử lý phần động có ý nghĩa:

```sql
SELECT id
FROM orders
WHERE tenant_id = ?
  AND status = ?
  AND total_amount >= ?
  AND customer_id = ?
ORDER BY id
LIMIT ?
```

| Vị trí JDBC | Đường dẫn | Giá trị ví dụ |
| --- | --- | --- |
| 1 | `filters.tenantId` | `10L` |
| 2 | `filters.status` | `PAID` |
| 3 | `filters.minTotal` | `BigDecimal("100000")` |
| 4 | `filters.customer.id` | `901L` |
| 5 | `filters.limit` | `50` |

Dù Java thêm `limit` vào Map từ sớm, nó vẫn được bind ở vị trí cuối theo SQL. `HashMap` không cần giữ thứ tự entry để ví dụ này hoạt động đúng. Chuyển sang `LinkedHashMap` có thể giúp đọc log dễ hơn nhưng không thay quy tắc thứ tự tham số.

## 10. Kiểu giá trị trong Map và TypeHandler

`Map<String, Object>` cho phép nhiều kiểu Java khác nhau, nhưng đồng thời làm mất khả năng ràng buộc kiểu cho từng khóa ở compile time.

Ví dụ nên tạo:

```java
filters.put("tenantId", 10L);
filters.put("minTotal", new BigDecimal("100000"));
filters.put("limit", 50);
```

Không mặc định rằng các chuỗi sau sẽ luôn được driver chuyển đúng:

```java
filters.put("tenantId", "10");
filters.put("minTotal", "100000");
```

MyBatis chọn cách chuyển dữ liệu dựa trên thông tin kiểu và TypeHandler thích hợp. Chuỗi và số Java không tự có cùng hợp đồng JDBC trên mọi cơ sở dữ liệu.

Các điểm cần giữ rõ:

- Parse và kiểm tra dữ liệu ở ranh giới nhập trước khi tạo Map dùng cho truy vấn.
- Với số tiền, dùng kiểu biểu diễn phù hợp như BigDecimal.
- Với enum hoặc kiểu nghiệp vụ riêng, dùng TypeHandler đã được thiết kế cho hợp đồng lưu trữ.
- `jdbcType` mô tả kiểu JDBC liên quan, đặc biệt hữu ích cho một số trường hợp null; không phải bộ xác thực tất cả dữ liệu đầu vào.
- `parameterType="map"`, nếu khai báo trong XML, không liệt kê hoặc bắt buộc các khóa của Map và không tự biến chuỗi thành mọi kiểu mong muốn.

Khi cấu hình chuyển kiểu tường minh, phải bảo đảm `javaType`, `jdbcType`, TypeHandler và giá trị thật tương thích. Không thêm thuộc tính tùy ý chỉ để che một lỗi đầu vào sai kiểu.

## 11. Danh sách trong Map và foreach

Map có thể chứa một danh sách:

```java
filters.put("ids", java.util.Arrays.asList(1001L, 1002L));
```

Với Map được đặt tên `filters`, SQL có thể dùng `collection="filters.ids"`:

```xml
<choose>
    <when test="filters.ids != null and filters.ids.size() > 0">
        AND id IN
        <foreach collection="filters.ids"
                 item="orderId"
                 open="(" separator="," close=")">
            #{orderId}
        </foreach>
    </when>
    <otherwise>
        AND 1 = 0
    </otherwise>
</choose>
```

Đây là đoạn điều kiện cho một thao tác có hợp đồng **chỉ tìm trong tập id được cung cấp**. Danh sách null/rỗng trả không có dòng thay vì bỏ điều kiện và đọc phạm vi rộng hơn.

Nếu nghiệp vụ định nghĩa “không gửi danh sách nghĩa là không lọc”, cần thiết kế một hợp đồng khác và kiểm thử rõ trạng thái thiếu/null/rỗng. Không dùng chung ngẫu nhiên hai nghĩa đó.

`orderId` là biến phần tử do `<foreach>` tạo trong ngữ cảnh SQL động, không phải một entry caller cần tự thêm vào Map. Không truyền chuỗi `"1001,1002"` rồi kỳ vọng `#{filters.ids}` tự mở rộng thành nhiều tham số trong `IN`.

Cũng cần giới hạn số phần tử và kiểm tra kiểu từng id theo yêu cầu của hệ quản trị, driver và chức năng.

## 12. Cập nhật từng phần: khi nào cần containsKey?

Trong một lệnh cập nhật hồ sơ, có thể quy định:

| Trạng thái khóa phone | Ý nghĩa nghiệp vụ |
| --- | --- |
| Không có khóa | Không sửa số điện thoại |
| Có khóa, giá trị null | Xóa giá trị số điện thoại |
| Có khóa, giá trị chuỗi | Đặt giá trị mới đã được kiểm tra |

Chỉ kiểm tra `changes.phone != null` sẽ bỏ qua yêu cầu xóa bằng null. Với Map được đặt tên `changes`, có thể biểu diễn sự hiện diện bằng:

```xml
<if test="changes.containsKey('phone')">
    phone = #{changes.phone,jdbcType=VARCHAR},
</if>
```

Đặt đoạn trên trong `<set>` của statement cập nhật phù hợp. Ngoài ra phải kiểm tra:

- Có ít nhất một trường được phép cập nhật, tránh tạo SET rỗng.
- `id` và điều kiện phạm vi dữ liệu bắt buộc có mặt và hợp lệ.
- Tên khóa không thuộc danh sách cho phép bị từ chối hoặc xử lý theo hợp đồng.
- Chuỗi mới đáp ứng quy tắc dữ liệu, không chỉ có kiểu String.

Không dùng Map đầu vào của client làm danh sách cột SQL để tự động cập nhật mọi entry. Tên field được phép sửa phải do ứng dụng xác định.

## 13. An toàn SQL khi Map chứa dữ liệu động

Dùng bind cho giá trị:

```xml
WHERE status = #{filters.status}
```

Không nối giá trị người dùng thành cú pháp:

```xml
WHERE status = '${filters.status}'
```

Cũng không đặt dấu nháy quanh placeholder bind như một string literal:

```xml
WHERE status = '#{filters.status}'
```

Nếu cần chọn cột hoặc hướng sắp xếp, không phải mọi vị trí cú pháp đều bind bằng `#{...}` được theo ý nghĩa tên cột. Chọn từ các nhánh SQL cố định, chẳng hạn:

```xml
<choose>
    <when test="filters.sort == 'CREATED_AT_DESC'">
        ORDER BY created_at DESC, id DESC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

Ở tầng đầu vào, kiểm tra sort thuộc tập giá trị được hỗ trợ và quy định rõ giá trị mặc định. Không sử dụng trực tiếp `${filters.sort}` cho một đoạn SQL do client tùy ý gửi.

## 14. Map đầu vào khác Map kết quả

Hai ý tưởng độc lập:

```text
Tham số Map
    → cách cung cấp giá trị cho SQL

resultType="map" hoặc kết quả có cấu trúc Map
    → cách biểu diễn dữ liệu được đọc về
```

Thay `resultType` không sửa được khóa tham số đầu vào. Tương tự, `@MapKey` liên quan đến tổ chức Map kết quả theo khóa được lựa chọn, không phải cách đặt tên cho Map tham số.

Một phương thức nhận Map và trả List đối tượng vẫn hoàn toàn bình thường; một phương thức nhận DTO và trả Map cũng là một thiết kế riêng. Không dùng cùng tên gọi “Map” để suy ra cùng cấu trúc ở hai phía.

## 15. Vòng đời, thay đổi dữ liệu và tích hợp Spring

Không chia sẻ một Map đang bị sửa đồng thời giữa các request hoặc giữa nhiều tác vụ. MyBatis cần đọc các giá trị đầu vào theo cấu trúc nhất quán trong lần thực thi.

Với bộ lọc đọc, có thể tạo Map mới cho từng công việc hoặc dùng bản sao phù hợp. Nếu muốn dùng Map không thể sửa, cần xét cách sử dụng cụ thể: một số thao tác như gán khóa sinh hoặc xử lý tham số đầu ra có thể cần ghi ngược vào đối tượng tham số.

Không mặc định rằng đổi một Map sau khi truyền vào batch sẽ tạo một bản ghi độc lập đúng ý cho mỗi lần gọi trong mọi khía cạnh. Cần hiểu thời điểm bind, dữ liệu được giữ lại và việc gán kết quả như khóa sinh; thiết kế các đối tượng đầu vào độc lập khi cần.

Khi Mapper được Spring inject, việc quản lý phiên thay đổi theo cơ chế tích hợp, nhưng quy tắc `@Param` và tên khóa vẫn phải khớp SQL. Giao dịch Spring không biến `filters.order_status` thành `filters.orderStatus` hoặc tự bổ sung khóa tenant còn thiếu.

## 16. Chẩn đoán và kiểm thử

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| Không tìm thấy tham số status | Có `@Param("filters")` nhưng SQL dùng `#{status}` không? |
| Bộ lọc không tác dụng | Khóa trong Map có khớp test của `<if>` không? |
| Điều kiện với null không trả dòng | Đang dùng `= NULL` theo bind thay vì nhánh `IS NULL` có chủ đích? |
| Sai kiểu khi bind | Giá trị thật trong Map là String, Long hay BigDecimal? |
| Đường dẫn customer.id không hoạt động | customer là Map/đối tượng lồng nhau hay chỉ có khóa phẳng chứa dấu chấm? |
| Truy vấn trả phạm vi quá rộng | Điều kiện bắt buộc có bị đặt trong nhánh tùy chọn không? |
| Danh sách rỗng sinh SQL lỗi | Hợp đồng rỗng và nhánh foreach đã được xử lý chưa? |
| Yêu cầu xóa giá trị bị bỏ qua | Có dùng containsKey để phân biệt vắng mặt với null không? |

Ma trận kiểm thử tối thiểu cho ví dụ tìm đơn:

- Chỉ có tenantId và limit hợp lệ.
- Có từng bộ lọc riêng và tổ hợp bộ lọc.
- Có customer lồng nhau đúng cấu trúc.
- Khóa viết sai, thiếu khóa bắt buộc hoặc giá trị sai kiểu phải bị phát hiện ở ranh giới kiểm tra.
- Chuỗi trạng thái rỗng hoặc ngoài tập cho phép bị xử lý đúng hợp đồng.
- Tenant khác không đọc được dữ liệu ngoài phạm vi truy vấn đã quy định.
- Kết quả không có dòng là danh sách rỗng theo hợp đồng truy vấn danh sách thông thường.
- Với chức năng danh sách id hoặc cập nhật từng phần, kiểm tra riêng thiếu/null/rỗng và khóa hiện diện với giá trị null.

Mock Mapper không chứng minh tên khóa trong XML đúng. Cần một kiểm thử tích hợp qua MyBatis với dữ liệu thử để xác minh bind và kết quả cụ thể.

Khi quan sát log, che dữ liệu nhạy cảm và ghi thông tin đủ để đối chiếu tên khóa, kiểu cùng điều kiện thực thi. Không cần ghi toàn bộ Map chứa dữ liệu người dùng để chẩn đoán một lỗi tên tham số.

## 17. Khi nào nên đổi Map thành lớp tham số?

Map phù hợp khi tập dữ liệu có tính linh hoạt thực sự và được kiểm soát rõ. Khi hợp đồng ổn định hoặc được nhiều caller dùng lại, một lớp như `OrderSearchCriteria` thường giúp:

- Công khai các field và kiểu dữ liệu bằng Java.
- Đưa quy tắc khởi tạo hoặc validation về một nơi.
- Refactor tên thuộc tính có hỗ trợ từ công cụ.
- Giảm các chuỗi tên khóa rải rác.

Lớp tham số vẫn cần khớp biểu thức SQL và vẫn phải kiểm thử tích hợp. Nó làm hợp đồng rõ hơn, không tự bảo đảm SQL đúng nghiệp vụ.

Nếu tiếp tục dùng Map, duy trì bảng khóa, một nơi xây dựng/kiểm tra đầu vào và quy tắc rõ cho từng trạng thái null. Đừng để Map trở thành nơi mỗi caller tự phát minh một tên khóa mới cho cùng một ý nghĩa.

## 18. Bài thực hành và câu hỏi tự kiểm tra

Trong dự án thử:

1. Viết một phương thức nhận Map trực tiếp và xác minh SQL dùng khóa ở gốc.
2. Chuyển sang `@Param("filters")`, sửa cả placeholder và biểu thức test theo tiền tố.
3. Thử khóa sai chính tả và so sánh lỗi ở tầng alias với khóa thiếu bên trong Map.
4. Thêm Map customer lồng nhau, dùng `filters.customer.id`.
5. Thêm danh sách id có hợp đồng null/rỗng rõ ràng.
6. Với cập nhật thử, phân biệt không có khóa phone và có phone bằng null.

Trước khi hoàn tất, cần trả lời được:

- Vì sao tên biến Java không luôn trở thành tiền tố SQL?
- `#{tenantId}` khác `#{filters.tenantId}` ở cấu trúc nào?
- Vì sao Map thiếu khóa có thể không gây ngoại lệ ngay?
- Thứ tự bind phụ thuộc SQL hay thứ tự entry của Map?
- `jdbcType` có làm điều kiện bằng null trở thành IS NULL không?
- `parameterType="map"` có bắt buộc các khóa phải hiện diện không?
- Khi nào containsKey quan trọng hơn kiểm tra giá trị khác null?
- Quy tắc đầu vào nào nên chuyển sang lớp tham số khi hợp đồng lớn dần?

Hợp đồng Map rõ ràng bắt đầu từ đúng tầng tên tham số, đúng tên khóa và đúng kiểu giá trị. Kết hợp chúng với validation, SQL động có chủ đích và kiểm thử dữ liệu giúp MyBatis bind tham số nhất quán mà vẫn giữ được sự linh hoạt của Map.