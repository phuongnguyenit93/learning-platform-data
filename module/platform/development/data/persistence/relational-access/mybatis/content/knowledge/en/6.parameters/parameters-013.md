# Kiểm chứng tên, thứ tự và kiểu tham số trong SQL thực thi

## 1. Mục tiêu và phạm vi

Trong chương **Tham số** của module **MYBATIS**, một câu lệnh không báo lỗi chưa đủ chứng minh đầu vào đã được truyền đúng. Hai giá trị cùng kiểu có thể bị đặt nhầm vị trí; một bộ lọc có thể biến mất trong SQL động; một giá trị thời gian có thể được chuyển đổi khác với ý nghĩa nghiệp vụ.

MyBatis giúp chủ động viết SQL và ánh xạ tham số Java qua JDBC. Để kiểm chứng cơ chế này, cần theo dõi ba hợp đồng:

1. **Tên:** biểu thức tham số lấy đúng giá trị nào từ đầu vào?
2. **Thứ tự:** giá trị đó được bind vào vị trí JDBC nào trong SQL cuối cùng?
3. **Kiểu:** TypeHandler và JDBC driver xử lý giá trị theo kiểu nào?

Bài học hướng dẫn đối chiếu chữ ký Mapper, SQL động, BoundSql, thông tin quan sát JDBC và dữ liệu kết quả. Đây cũng là nền tảng để kiểm thử truy vấn có TypeHandler, giao dịch, cache, batch hoặc tích hợp Spring Boot.

Phạm vi chính là câu lệnh dùng tham số IN và PreparedStatement trong MyBatis 3. Thủ tục lưu trữ với OUT/INOUT cần kiểm tra thêm mode và cách đăng ký tham số tương ứng.

## 2. Kiểm chứng theo nhiều lớp bằng chứng

```text
Chữ ký Mapper và đối số gọi
    -> Tên truy cập tham số
    -> SQL động tạo ra BoundSql
    -> Danh sách ParameterMapping theo thứ tự
    -> Giá trị/kiểu được bind qua JDBC
    -> Database thực thi trên schema thực tế
    -> Kết quả hoặc thay đổi dữ liệu được kiểm tra
```

Mỗi lớp trả lời một câu hỏi riêng:

| Lớp | Điều có thể xác nhận | Điều chưa thể kết luận chỉ từ lớp đó |
| --- | --- | --- |
| Chữ ký và @Param | Hợp đồng tên mà Mapper khai báo | XML đã dùng đúng tên và SQL đã chạy đúng |
| BoundSql | SQL cuối cùng, thứ tự mapping và thông tin cấu hình kiểu | Driver đã thực sự nhận đúng giá trị |
| Quan sát JDBC | Vị trí và cách thiết lập tham số trên đường thực thi | Ngữ nghĩa lọc phù hợp nghiệp vụ |
| Kiểm thử dữ liệu | Kết quả và tác động đúng trên trường hợp đại diện | Mọi tổ hợp đầu vào hoặc mọi hệ quản trị đều đúng |

Không dùng một dòng log như bằng chứng duy nhất cho toàn bộ chuỗi này.

## 3. Ví dụ xuyên suốt: lọc đơn hàng

Giả sử bảng `purchase_order` có:

```text
id             BIGINT
 tenant_id     BIGINT
 status        VARCHAR
 total_amount  DECIMAL
 created_at    TIMESTAMP
```

Cột `id` là định danh đơn. Thời gian trong ví dụ là thời gian không kèm múi giờ và được ứng dụng thống nhất ý nghĩa trước khi truy vấn.

### 3.1. Mapper interface

```java
package example.persistence;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<Map<String, Object>> search(
        @Param("status") String status,
        @Param("tenantId") Long tenantId,
        @Param("minimumTotal") BigDecimal minimumTotal,
        @Param("fromTime") LocalDateTime fromTime
    );
}
```

Thứ tự Java là `status`, `tenantId`, `minimumTotal`, `fromTime`. Vì mỗi đối số có @Param, SQL có thể tham chiếu theo tên thay vì buộc người đọc suy luận bằng vị trí khai báo.

### 3.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.OrderSearchMapper">
    <select id="search" resultType="map">
        SELECT id, tenant_id, status, total_amount, created_at
        FROM purchase_order
        WHERE tenant_id = #{tenantId,
                            javaType=java.lang.Long,
                            jdbcType=BIGINT}

        <if test="status != null and status.length() &gt; 0">
            AND status = #{status,
                           javaType=java.lang.String,
                           jdbcType=VARCHAR}
        </if>

        <if test="minimumTotal != null">
            AND total_amount &gt;= #{minimumTotal,
                                   javaType=java.math.BigDecimal,
                                   jdbcType=DECIMAL}
        </if>

        <if test="fromTime != null">
            AND created_at &gt;= #{fromTime,
                                 javaType=java.time.LocalDateTime,
                                 jdbcType=TIMESTAMP}
        </if>

        ORDER BY id
    </select>
</mapper>
```

Các kiểu được ghi tường minh để dễ đối chiếu trong bài. Dự án có thể để MyBatis suy luận khi ngữ cảnh đủ rõ, nhưng khi chẩn đoán phải biết thông tin kiểu thực tế đến từ đâu.

`resultType="map"` chỉ là hình dạng kết quả của từng dòng. Nó không ảnh hưởng việc @Param đặt tên đầu vào. Khi kiểm tra key trong Map kết quả, cần chú ý nhãn cột do driver trả; ví dụ kiểm thử bên dưới tập trung vào tập ID về mặt nghiệp vụ, không giả định mọi driver đều viết key cùng hoa thường.

Để chạy truy vấn cần có DataSource, JDBC driver hỗ trợ các kiểu dùng trong ví dụ, schema và Mapper/XML được nạp đúng. `tenantId` là đầu vào bắt buộc và phải được ứng dụng xác nhận theo ngữ cảnh được phép truy cập.

## 4. Kiểm chứng tên trước khi kiểm chứng vị trí

Lời gọi minh họa:

```java
mapper.search(
    "PAID",
    42L,
    new BigDecimal("100.00"),
    LocalDateTime.of(2026, 1, 1, 0, 0)
);
```

Hợp đồng tên:

| Tên SQL dùng | Giá trị mong đợi | Nguồn Java |
| --- | --- | --- |
| `tenantId` | Long 42 | Đối số thứ hai |
| `status` | String PAID | Đối số thứ nhất |
| `minimumTotal` | BigDecimal 100.00 | Đối số thứ ba |
| `fromTime` | LocalDateTime đầu ngày 01/01/2026 | Đối số thứ tư |

Nếu XML viết `#{tenant}` thay vì `#{tenantId}`, vấn đề cần kiểm tra là tên tham số. Đổi thứ tự Java hoặc sửa resultMap không khắc phục tên không tồn tại.

Với DTO trực tiếp, tên tham số thường là đường dẫn thuộc tính. Với DTO có @Param("query"), đường dẫn có thể là `query.tenantId`. Với Map, cần key tương ứng. Không áp dụng một đường dẫn cho mọi hình dạng nguồn đầu vào.

Một scalar trực tiếp có handler phù hợp là trường hợp đặc biệt có thể bind chính giá trị nguồn mà không đọc thuộc tính theo tên placeholder. Vì vậy, một tên placeholder tình cờ hoạt động với scalar không chứng minh tên đó sẽ tiếp tục đúng khi chuyển sang DTO hoặc nhiều đối số.

## 5. Thứ tự bind do SQL cuối cùng quyết định

Với đầy đủ bốn bộ lọc, SQL khái niệm sau khi dựng là:

```sql
SELECT id, tenant_id, status, total_amount, created_at
FROM purchase_order
WHERE tenant_id = ?
  AND status = ?
  AND total_amount >= ?
  AND created_at >= ?
ORDER BY id
```

Bảng bind mong đợi:

| Chỉ số JDBC | Property của mapping | Giá trị | Kiểu Java | JDBC type khai báo |
| --- | --- | --- | --- | --- |
| 1 | `tenantId` | 42 | Long | BIGINT |
| 2 | `status` | PAID | String | VARCHAR |
| 3 | `minimumTotal` | 100.00 | BigDecimal | DECIMAL |
| 4 | `fromTime` | 2026-01-01T00:00 | LocalDateTime | TIMESTAMP |

Chỉ số JDBC bắt đầu từ 1. MyBatis lấy giá trị theo từng mapping và bind theo thứ tự các placeholder trong SQL, không lấy nguyên thứ tự đối số Java rồi gán lần lượt bất kể tên.

Vì vậy, đối số `tenantId` thứ hai ở Java vẫn được bind tại vị trí thứ nhất trong SQL của ví dụ.

### 5.1. SQL động làm thứ tự thay đổi

Nếu status là null nhưng minimumTotal và fromTime vẫn có giá trị:

```sql
WHERE tenant_id = ?
  AND total_amount >= ?
  AND created_at >= ?
```

thì danh sách mapping mong đợi là:

```text
1 -> tenantId
2 -> minimumTotal
3 -> fromTime
```

Không có một placeholder bị bỏ trống dành cho status. Nhánh không xuất hiện trong SQL cuối cùng thì mapping tương ứng cũng không nằm ở vị trí cũ.

### 5.2. Một giá trị có thể xuất hiện nhiều lần

Nếu cùng `#{tenantId}` xuất hiện ở hai chỗ trong một statement, có hai vị trí JDBC cần thiết lập dù chỉ có một giá trị đầu vào mang tên đó.

Do đó, số mapping không nhất thiết bằng số đối số của phương thức Mapper.

Không đếm ký tự `?` bằng cách duyệt chuỗi SQL rồi xem đó là kiểm chứng hoàn chỉnh. Ký tự này có thể xuất hiện trong literal, comment hoặc cú pháp riêng của hệ quản trị. Với câu lệnh MyBatis, danh sách parameter mappings là bằng chứng cấu trúc phù hợp hơn để đối chiếu các placeholder do binding tạo ra.

## 6. Đọc BoundSql để kiểm tra cấu trúc

`BoundSql` mô tả SQL sau khi đánh giá nội dung động cho một đối tượng tham số cụ thể, cùng thông tin mapping và các tham số bổ sung có liên quan.

Có thể kiểm tra:

```java
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.Map;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.ParameterMapping;

String statementId = "example.persistence.OrderSearchMapper.search";

Map<String, Object> parameters = new HashMap<>();
parameters.put("status", "PAID");
parameters.put("tenantId", 42L);
parameters.put("minimumTotal", new BigDecimal("100.00"));
parameters.put("fromTime", LocalDateTime.of(2026, 1, 1, 0, 0));

MappedStatement statement = factory.getConfiguration()
    .getMappedStatement(statementId);

BoundSql boundSql = statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());

int jdbcIndex = 1;
for (ParameterMapping mapping : boundSql.getParameterMappings()) {
    Class<?> javaType = mapping.getJavaType();
    Object handler = mapping.getTypeHandler();

    System.out.printf(
        "%d | property=%s | javaType=%s | jdbcType=%s | handler=%s%n",
        jdbcIndex++,
        mapping.getProperty(),
        javaType == null ? "không xác định" : javaType.getName(),
        mapping.getJdbcType(),
        handler == null ? "không xác định" : handler.getClass().getName()
    );
}
```

Ví dụ giả định `factory` đã được xây dựng và statement đã được nạp. Các giá trị mẫu được tạo riêng để phục vụ kiểm tra cấu trúc.

Map trong đoạn này cung cấp các tên mà XML dùng. Nó không chứng minh Mapper proxy đã phân giải đối số đúng, vì đoạn kiểm tra không gọi phương thức Mapper thật và có thể không có toàn bộ alias tên mà proxy tạo thêm. Cần bổ sung một lời gọi Mapper thực tế trong kiểm thử tích hợp.

Việc gọi `getBoundSql` đánh giá cấu trúc SQL cho đầu vào đã cung cấp; nó không tự gửi truy vấn xuống JDBC và không chứng minh schema tồn tại.

### 6.1. Điều nên đối chiếu

Với đầy đủ bộ lọc:

```text
tenantId, status, minimumTotal, fromTime
```

Với status bị bỏ qua:

```text
tenantId, minimumTotal, fromTime
```

Đồng thời đối chiếu Java type, JDBC type khai báo và lớp handler. Trong một cấu hình suy luận kiểu, có thể gặp thông tin tổng quát như Object hoặc một handler phân giải tiếp lúc chạy. Không tự kết luận rằng metadata tổng quát luôn có nghĩa giá trị bind sai.

### 6.2. Không tạo một bộ phân giải giá trị sơ sài

Cách lấy:

```java
parameters.get(mapping.getProperty());
```

chỉ phù hợp với một số Map phẳng đơn giản. Nó không phải bộ phân giải tổng quát cho mọi tham số MyBatis.

Các trường hợp khác có thể có:

- Đường dẫn thuộc tính như `query.minimumTotal`.
- Scalar trực tiếp có handler riêng.
- Giá trị tạo bởi bind.
- Tham số bổ sung phục vụ foreach.
- Cấu trúc tham số có tên do Mapper tạo.
- Chi tiết lưu giá trị trong mapping thay đổi theo cách xây dựng SQL và phiên bản.

Khi viết công cụ quan sát, phải tuân theo đường phân giải của phiên bản đang dùng hoặc quan sát tại ranh giới JDBC. Không in một bảng giá trị sai rồi dùng nó để kết luận MyBatis bind sai.

## 7. Quan sát JDBC và hiểu log đúng cách

Trong logging MyBatis thường gặp các dòng có ý nghĩa tương tự:

```text
Preparing: ... WHERE tenant_id = ? AND status = ? ...
Parameters: 42(Long), PAID(String), ...
```

Định dạng cụ thể phụ thuộc cơ chế logging và tích hợp. Phần Preparing thể hiện SQL, còn Parameters thể hiện giá trị theo thứ tự quan sát tương ứng.

Đối với câu chuẩn bị sẵn, thường không có một chuỗi SQL duy nhất đã được MyBatis tự nối toàn bộ literal rồi gửi xuống database theo cách log hiển thị. SQL và các giá trị tham số được truyền theo cơ chế JDBC.

Một công cụ proxy DataSource có thể dựng lại chuỗi để hỗ trợ quan sát. Chuỗi đó là biểu diễn chẩn đoán; nó không thay thế hợp đồng bind hoặc ngữ nghĩa driver.

### 7.1. Khi cần xem các lời gọi setter

Với kiểm tra sâu hơn, có thể dùng công cụ quan sát hoặc wrapper JDBC trong môi trường kiểm thử để xác nhận:

```text
Vị trí 1 -> thao tác ghi giá trị Long
Vị trí 2 -> thao tác ghi giá trị String
Vị trí 3 -> thao tác ghi BigDecimal
Vị trí 4 -> thao tác thời gian theo handler và driver tương ứng
```

Không cố định mọi kiểu thời gian vào một phương thức setter duy nhất trong suy luận chung. Một handler có thể dùng `setObject` với đối tượng thời gian hoặc cơ chế phù hợp khác, tùy kiểu và phiên bản.

Nếu viết kiểm thử handler tùy chỉnh, có thể xác nhận chính xác setter mà handler đó được thiết kế để gọi. Nếu kiểm tra tích hợp nhiều driver, hãy ưu tiên kết quả chuyển đổi đúng với hợp đồng dữ liệu thay vì giả định mọi driver có cùng đường triển khai.

### 7.2. Chỉ quan sát dữ liệu cần thiết

Bài dùng đầu vào tổng hợp để có thể đọc trực tiếp giá trị. Với dữ liệu thực, nên chọn trường được phép quan sát và che các giá trị cần bảo vệ theo chính sách dự án, thay vì in toàn bộ đối tượng tham số.

Mục đích chẩn đoán là nối được tên, vị trí, kiểu và giá trị đại diện; không cần biến logging thành bản sao toàn bộ dữ liệu nghiệp vụ.

## 8. Java type, JDBC type và kiểu cột là ba lớp khác nhau

| Lớp | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Java type | BigDecimal | Đối tượng đầu vào thật thuộc lớp nào? |
| JDBC type | DECIMAL | Mapping và driver trao đổi giá trị theo kiểu gì? |
| Kiểu cột | DECIMAL có precision/scale cụ thể | Database lưu và so sánh theo quy tắc nào? |

Các khai báo trong `#{...}` không tự làm thay đổi schema. `jdbcType=DECIMAL` không tự sửa một cột đang lưu chuỗi, cũng không tự chọn scale tiền tệ theo nghiệp vụ.

### 8.1. Số nguyên

Nếu ID là BIGINT và mô hình Java dùng Long, kiểm tra rằng giá trị không bị chuyển qua Integer hoặc chuỗi số ngoài ý muốn. Giá trị nhỏ có thể che lỗi giới hạn kiểu; một trường hợp đại diện nên đủ để phát hiện sự khác biệt mà dự án quan tâm.

### 8.2. Số thập phân

Khởi tạo mẫu bằng:

```java
new BigDecimal("100.00")
```

giữ rõ giá trị thập phân dự định. Không dùng giá trị double trung gian rồi xem mọi sai khác thập phân là lỗi MyBatis.

Cần thống nhất precision, scale, làm tròn và đơn vị tiền tệ. Một ngưỡng 100.00 trong cùng câu SQL không có ý nghĩa đúng nếu các dòng dữ liệu thuộc những loại tiền không được quy đổi hoặc phân biệt.

### 8.3. Thời gian

`LocalDateTime` không mang múi giờ. Bind nó vào TIMESTAMP phù hợp với ví dụ thời gian cục bộ đã thống nhất, nhưng chưa biểu đạt một thời điểm toàn cầu có timezone.

Khi hệ thống dùng Instant, cột có timezone hoặc quy ước UTC, phải kiểm chứng lại kiểu cột, handler, driver và precision. Một phép kiểm tra chỉ ở thời điểm tròn giây có thể không phát hiện việc mất phần lẻ giây.

### 8.4. Enum và kiểu tùy chỉnh

Một enum có thể được lưu bằng tên, ordinal hoặc mã nghiệp vụ. Tên enum trong log không tự chứng minh database nhận đúng mã cần lưu.

Cần kiểm tra handler được chọn và dữ liệu thô trong cột khi hợp đồng yêu cầu mã riêng. Nếu ghi và đọc đều dùng một quy tắc sai tương thích với nhau, kiểm tra round-trip đơn thuần có thể bỏ sót lỗi biểu diễn lưu trữ.

## 9. NULL, thiếu tham số và nhánh bị bỏ là ba trường hợp khác nhau

### 9.1. Tên tham số không tồn tại

Nếu SQL yêu cầu `tenantId` nhưng cấu trúc đầu vào không có tên đó, có thể nhận lỗi phân giải tham số. Đây không phải cùng trường hợp với key tồn tại có giá trị null.

### 9.2. Giá trị null được bind

Với một placeholder vẫn xuất hiện và giá trị null, cần kiểm tra JDBC type dùng cho nhánh `setNull` tương ứng. MyBatis có `jdbcTypeForNull` làm cấu hình chung, nhưng driver có thể cần kiểu cụ thể cho một cột.

Khai báo cục bộ như `jdbcType=VARCHAR` giúp làm rõ hợp đồng của tham số nullable. Nó không làm phép so sánh `column = NULL` thành `column IS NULL`.

### 9.3. Nhánh SQL động không xuất hiện

Trong ví dụ, status null làm mệnh đề status bị bỏ qua. Không có một lần bind SQL NULL cho status ở câu lệnh đó; mapping của status đã không xuất hiện trong SQL cuối.

Nếu yêu cầu là tìm đơn có status NULL, phải viết một nhánh SQL khác với `IS NULL`. Nếu status bắt buộc, cần kiểm tra đầu vào thay vì âm thầm bỏ điều kiện.

Trong các trường hợp có @Param, `_parameter != null` chưa đủ để xác nhận từng giá trị bên trong khác null. Phải kiểm tra đúng tên tham số hoặc đường dẫn.

## 10. Dữ liệu kiểm thử phải làm lộ việc gán nhầm

Giả sử tạo tập dữ liệu:

| ID | tenant_id | status | total_amount | created_at |
| --- | --- | --- | --- | --- |
| 101 | 42 | PAID | 150.00 | 2026-01-10 09:00:00 |
| 102 | 42 | NEW | 200.00 | 2026-01-10 09:00:00 |
| 103 | 7 | PAID | 200.00 | 2026-01-10 09:00:00 |
| 104 | 42 | PAID | 50.00 | 2026-01-10 09:00:00 |
| 105 | 42 | PAID | 150.00 | 2025-12-10 09:00:00 |

Dùng các giá trị đầu vào đã nêu, chỉ ID 101 được trả về.

Các biến thể có ý nghĩa:

| Thay đổi đầu vào | Tập ID mong đợi |
| --- | --- |
| Đủ bốn bộ lọc | 101 |
| status = null, các giá trị khác giữ nguyên | 101, 102 |
| minimumTotal = null, các giá trị khác giữ nguyên | 101, 104 |
| fromTime = null, các giá trị khác giữ nguyên | 101, 105 |

Mỗi dòng bị loại bởi một lý do khác nhau. Nếu mọi dữ liệu mẫu đều cùng tenant, cùng status và cùng ngày, một câu SQL bỏ nhầm điều kiện vẫn có thể trả tập kết quả trông đúng.

Nên dùng các giá trị phân biệt được nhau khi có hai tham số cùng kiểu. Ví dụ, nếu một truy vấn khác nhận tenantId và accountId đều là Long, dùng cùng số 1 cho cả hai có thể che lỗi gán nhầm.

Kiểm tra cả tập ID và các giá trị cần thiết, không chỉ kiểm tra có một dòng. Một dòng sai vẫn có thể làm phép kiểm tra số lượng vượt qua.

## 11. Biến thể bind, foreach và tham số lặp

### 11.1. Giá trị do bind tạo

Ví dụ:

```xml
<bind name="statusPattern" value="'%' + status + '%'" />
AND status LIKE #{statusPattern, jdbcType=VARCHAR}
```

Đoạn này giả định status đã được kiểm tra khác null và nghiệp vụ thực sự muốn LIKE. Giá trị bind nằm trong ngữ cảnh SQL động, không nhất thiết là một field của DTO hoặc key ban đầu của Map.

Cần kiểm chứng giá trị sau biến đổi, không chỉ giá trị status ban đầu. Bind vẫn phải đi qua `#{...}` để truyền như một giá trị JDBC.

### 11.2. Danh sách trong foreach

Với một collection được đặt tên, foreach tạo nhiều placeholder và nhiều mapping tương ứng. Tên nội bộ dùng để giữ từng phần tử có thể mang tính triển khai và thay đổi giữa các phiên bản.

Không viết công cụ chẩn đoán phụ thuộc một mẫu tên nội bộ cố định rồi xem mọi thay đổi tên là lỗi nghiệp vụ. Hãy kiểm tra số phần tử được bind, thứ tự giá trị, kiểu của từng phần tử và ngữ nghĩa SQL.

Danh sách null, rỗng, có phần tử null hoặc quá lớn là các tình huống riêng. Việc SQL có đúng số placeholder chưa chứng minh chính sách cho danh sách rỗng hoặc giới hạn tham số của database đã được đáp ứng.

### 11.3. Cùng một tên được dùng nhiều lần

Trong SQL có hai vị trí dùng cùng một property, danh sách mapping có thể lặp property đó. Đây không mặc nhiên là lỗi trùng tên.

Ngược lại, nếu hai tham số nghiệp vụ đáng lẽ khác nhau nhưng XML vô tình dùng cùng một property ở cả hai vị trí, cấu trúc vẫn có thể hợp lệ và chỉ kiểm tra dữ liệu phân biệt mới phát hiện được.

## 12. Cache, batch và giao dịch ảnh hưởng việc quan sát

**Cache:** một lần gọi SELECT có thể được phục vụ từ cache thích hợp, nên không nhất thiết có lần bind JDBC mới để quan sát. Trong kiểm thử xác nhận đường JDBC, cần thiết lập ngữ cảnh để câu lệnh thực sự đi tới driver, chẳng hạn dùng phiên mới và kiểm soát cache cấp hai nếu có.

**Batch:** giá trị có thể được thiết lập khi lệnh được thêm vào batch, nhưng lỗi thực thi ở database có thể chỉ xuất hiện khi flush hoặc commit. Cần nối thông tin tham số với đúng phần tử lô và thời điểm lỗi.

**Giao dịch:** một UPDATE nhận tham số đúng vẫn chưa chứng minh dữ liệu đã được commit. Muốn xác nhận dữ liệu bền vững, phải kiểm tra ở ngữ cảnh đọc phù hợp sau khi commit thành công.

**Spring Boot/MyBatis-Spring:** Mapper thường đi qua session và giao dịch do tích hợp quản lý. Hãy quan sát đúng DataSource/factory của Mapper đó; kiểm tra một factory thuần được dựng riêng chưa chứng minh ứng dụng Spring dùng cùng đường cấu hình.

Không thay đổi các cơ chế trên tùy tiện chỉ để log hiện nhiều dòng. Trước hết xác định phép kiểm tra đang muốn chứng minh cấu trúc SQL, lời gọi JDBC hay trạng thái dữ liệu.

## 13. Quy trình kiểm chứng có thể lặp lại

1. **Chốt một lời gọi đại diện.** Ghi rõ statement ID, tên tham số, giá trị tổng hợp và kết quả kỳ vọng.
2. **Đối chiếu hợp đồng nguồn.** Xác định scalar, DTO, Map hay cấu trúc @Param; kiểm tra các đường dẫn thuộc tính.
3. **Dựng BoundSql cho cùng hình dạng đầu vào.** Xác nhận nhánh động, thứ tự mapping và thông tin kiểu cấu hình.
4. **Gọi Mapper thực tế.** Xác nhận bước phân giải đối số của proxy, không chỉ lời gọi trực tiếp với Map tự tạo.
5. **Quan sát JDBC khi cần.** Đối chiếu vị trí, giá trị và cơ chế chuyển kiểu trên dữ liệu được phép quan sát.
6. **Kiểm tra dữ liệu kết quả.** Dùng tập dữ liệu có khả năng phân biệt các điều kiện.
7. **Bổ sung biến thể có ý nghĩa.** NULL, biên thời gian, số thập phân, chuỗi đặc biệt và collection nếu truy vấn sử dụng.

Không cần biến mọi phép kiểm tra thành so sánh nguyên văn khoảng trắng của SQL. Hãy kiểm tra những thuộc tính có ý nghĩa: điều kiện nào xuất hiện, mapping nào theo thứ tự nào và dữ liệu nào được trả.

Các bước trên là hướng dẫn áp dụng trong dự án, không phải xác nhận rằng những đoạn mã của bài đã được chạy trong môi trường hiện tại.

## 14. Bảng chẩn đoán nhanh

| Biểu hiện | Hướng điều tra |
| --- | --- |
| SQL đúng nhưng giá trị bind không đúng | Hợp đồng tên, đối tượng nguồn và biểu thức tham số |
| Thứ tự nhìn khác chữ ký Java | So với thứ tự placeholder SQL cuối, không so máy móc với chữ ký |
| Thiếu một mapping so với dự kiến | Nhánh SQL động có bị loại không |
| Mapping đúng nhưng driver lỗi kiểu | TypeHandler, JDBC type, kiểu cột và driver |
| Có null trong log nhưng truy vấn không tìm cột NULL | Kiểm tra `=` và `IS NULL` |
| Không có log JDBC ở lần gọi sau | Cache hoặc đường thực thi khác |
| Lỗi xuất hiện cuối lô ghi | Flush/commit batch và dữ liệu của từng phần tử |
| Kiểm tra Map phẳng thành công nhưng Mapper thật lỗi | Hai đường gọi cung cấp nguồn tham số khác nhau |
| Truy vấn chạy được nhưng trả nhầm dữ liệu | Dữ liệu kiểm thử chưa phân biệt được các tham số hoặc điều kiện |

## 15. Tự kiểm tra

1. Thứ tự bind có bắt buộc giống thứ tự đối số Java không?
2. Khi status bị loại khỏi SQL động, vị trí thứ hai có còn được dành cho status không?
3. BoundSql có chứng minh JDBC driver đã thực thi SQL không?
4. Vì sao không thể dùng `map.get(mapping.getProperty())` làm bộ phân giải tổng quát?
5. Log Parameters hiển thị BigDecimal có đủ chứng minh scale và cột lưu trữ đúng không?
6. Một câu SELECT được trả từ cache có nhất thiết tạo lời gọi bind mới không?
7. Vì sao dữ liệu kiểm thử chỉ có một tenant dễ bỏ sót lỗi?

**Gợi ý trả lời:**

1. Không. Thứ tự do placeholder và parameter mappings của SQL cuối quyết định.
2. Không. Những mapping còn lại được bind theo thứ tự mới.
3. Không. Nó mô tả cấu trúc cho đầu vào đã cung cấp; cần gọi đường thực thi thực tế.
4. Có thể có đường dẫn lồng, scalar, bind, foreach và các tham số bổ sung hoặc cơ chế lưu giá trị khác.
5. Chưa. Phải xét giá trị thực, TypeHandler, schema, precision/scale và hành vi driver/database.
6. Không nhất thiết. Kết quả có thể không cần đi qua JDBC ở lần gọi đó.
7. Bỏ hoặc gán sai điều kiện tenant vẫn có thể trả cùng tập dữ liệu, làm phép kiểm tra vượt qua dù hợp đồng đã sai.

Kiểm chứng tham số có cơ sở khi nối được **tên đầu vào, vị trí placeholder, kiểu chuyển đổi và kết quả dữ liệu** trong cùng một tình huống cụ thể. Bốn bằng chứng này giúp phân biệt lỗi cấu hình với lỗi SQL và tránh kết luận dựa trên một câu lệnh chỉ đơn giản là không ném ngoại lệ.