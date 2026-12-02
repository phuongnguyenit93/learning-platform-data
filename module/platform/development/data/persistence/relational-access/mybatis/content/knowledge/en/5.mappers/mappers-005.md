# Lựa chọn kiểu trả về cho truy vấn một bản ghi hoặc nhiều bản ghi

## 1. Kiểu trả về là hợp đồng của Mapper

Một phương thức Mapper không chỉ đặt tên cho câu SQL. Kiểu trả về còn cho người gọi biết truy vấn có thể không tìm thấy dữ liệu, có thể trả về nhiều kết quả và cần được xử lý theo cách nào.

Trong chương **Mapper** của module **MYBATIS**, lựa chọn kiểu trả về nối ba quyết định:

1. Nghiệp vụ mong đợi bao nhiêu kết quả: đúng một, không quá một hay nhiều.
2. SQL và ràng buộc cơ sở dữ liệu có bảo đảm số lượng đó không.
3. MyBatis ánh xạ kết quả thành object Java hay tập hợp như thế nào.

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ tham số, kết quả nhất quán. Chính vì ứng dụng sở hữu SQL, việc khai báo `Customer findByName(...)` không tự khiến tên khách hàng trở thành duy nhất trong cơ sở dữ liệu.

```mermaid
flowchart TD
    A[Yêu cầu truy vấn] --> B{Số kết quả theo hợp đồng?}
    B -->|Không quá một| C[Object hoặc Optional]
    B -->|Đúng một| D[Object hoặc Optional và kiểm tra bắt buộc]
    B -->|Nhiều| E[List hoặc cấu trúc tập hợp phù hợp]
    E --> F{Cách sử dụng?}
    F -->|Đọc tuần tự thông thường| G[List]
    F -->|Tra cứu theo khóa| H[Map với MapKey]
    F -->|Đọc dần tập lớn| I[Cursor với vòng đời tài nguyên rõ ràng]
```

## 2. Bảng lựa chọn nhanh

| Nhu cầu | Kiểu trả về thường phù hợp | Khi không có kết quả | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Tìm theo khóa, có thể không tồn tại | `Customer` | `null` | Caller xử lý thiếu dữ liệu |
| Tìm theo khóa và muốn thể hiện rõ khả năng vắng mặt | `Optional<Customer>` | `Optional.empty()` | Không dùng Optional để che kết quả trùng |
| Nghiệp vụ yêu cầu phải tồn tại | Object/Optional rồi chuyển thiếu dữ liệu thành lỗi nghiệp vụ | Lỗi do tầng nghiệp vụ quyết định | SQL và khóa phải giới hạn đúng số kết quả |
| Tìm nhiều khách hàng | `List<Customer>` | Danh sách rỗng trong luồng MyBatis thông thường | Thứ tự, kích thước và nhu cầu phân trang |
| Chỉ lấy một cột của nhiều hàng | `List<Long>`, `List<String>` | Danh sách rỗng | `resultType` là kiểu của từng giá trị |
| Tra cứu kết quả theo ID | `Map<Long, Customer>` với `@MapKey("id")` | Map rỗng trong luồng thông thường | Khóa map thực sự duy nhất |
| Đọc nhiều kết quả dần | `Cursor<Customer>` | Không có phần tử khi duyệt | Giữ tài nguyên hợp lệ và luôn đóng cursor |
| Đếm số hàng | `long` hoặc `Long` | `COUNT` thông thường trả `0` | Kiểu số và cấu trúc SQL tổng hợp |
| Tổng giá trị có thể NULL | `BigDecimal` hoặc lựa chọn mô tả vắng mặt phù hợp | Có thể `null` | Ngữ nghĩa `SUM`, `COALESCE` và hợp đồng nghiệp vụ |

Các hành vi trên xét Mapper truy vấn thông thường của MyBatis 3 có hỗ trợ kiểu tương ứng. Custom plugin, language driver hoặc lớp wrapper của dự án có thể bổ sung hành vi riêng; không suy ra các tiện ích ngoài MyBatis chỉ từ tên kiểu Java.

## 3. Truy vấn một kết quả: object hoặc Optional

### 3.1. Trả về object

```java
Customer findById(@Param("id") long id);
```

Với đường truy vấn một kết quả thông thường:

- Không có object kết quả: trả `null`.
- Có một object kết quả: trả object đó.
- Có nhiều object kết quả: phát sinh lỗi như `TooManyResultsException`.

Cách khai báo này phù hợp khi quy ước của dự án cho phép `null` để diễn đạt không tìm thấy. Caller phải kiểm tra trước khi gọi getter:

```java
Customer customer = mapper.findById(101L);
if (customer == null) {
    throw new IllegalStateException("Không tìm thấy khách hàng 101");
}
```

MyBatis không tự biết thiếu khách hàng là lỗi hay là một kết quả bình thường của nghiệp vụ. Quyết định đó thường nằm ở tầng điều phối sử dụng Mapper.

### 3.2. Trả về Optional

```java
Optional<Customer> findOptionalById(@Param("id") long id);
```

`Optional` làm khả năng vắng mặt xuất hiện ngay trong chữ ký phương thức:

```java
Customer customer = mapper.findOptionalById(101L)
    .orElseThrow(() -> new IllegalStateException("Khách hàng không tồn tại"));
```

Không có kết quả sẽ tạo `Optional.empty()`. Có một object sẽ tạo Optional chứa object đó.

`Optional<Customer>` vẫn là hợp đồng **không quá một**. Nếu SQL trả nhiều object, MyBatis không tự chọn một object để đặt vào Optional. Cần sửa điều kiện SQL, ràng buộc dữ liệu hoặc thay hợp đồng sang tập hợp.

### 3.3. Đúng một là yêu cầu mạnh hơn không quá một

Khóa chính bảo đảm không có hai hàng cùng ID, nhưng vẫn có thể không có hàng nào với ID được truyền vào. Vì vậy, tìm theo khóa chính thường có hợp đồng dữ liệu là 0–1, không tự động là đúng một.

Khi nghiệp vụ yêu cầu phải có dữ liệu, chuyển trường hợp vắng mặt thành một lỗi có ý nghĩa ở tầng phù hợp. Không dựa vào `NullPointerException` phát sinh muộn để diễn đạt yêu cầu bắt buộc.

## 4. Đừng dùng kiểu trả về để che truy vấn sai số lượng

Giả sử nhiều khách hàng có thể cùng tên:

```java
Customer findByName(@Param("name") String name);
```

```xml
<select id="findByName" resultType="com.example.domain.Customer">
  SELECT id, email, display_name, active
  FROM customer
  WHERE display_name = #{name}
</select>
```

Nếu có hai khách hàng cùng tên, chữ ký này mâu thuẫn với dữ liệu có thể trả về. Những hướng xử lý hợp lý tùy yêu cầu gồm:

- Trả `List<Customer>` nếu nghiệp vụ muốn tất cả khách hàng cùng tên.
- Tìm bằng khóa thực sự duy nhất như ID hoặc email có ràng buộc unique.
- Nếu nghiệp vụ thực sự chỉ cần một phần tử đứng đầu theo quy tắc, viết SQL giới hạn với thứ tự xác định.

Ví dụ “khách hàng cùng tên có ID nhỏ nhất”, với cú pháp giới hạn được hệ quản trị hỗ trợ:

```sql
SELECT id, email, display_name, active
FROM customer
WHERE display_name = ?
ORDER BY id
FETCH FIRST 1 ROW ONLY
```

Đây là một hợp đồng khác với “tìm khách hàng duy nhất theo tên”. Không thêm giới hạn một hàng chỉ để làm biến mất lỗi trùng dữ liệu.

Nếu chọn phần tử đầu theo một cột có thể trùng giá trị, cần bổ sung khóa phân xử như ID trong `ORDER BY` để kết quả ổn định theo quy tắc đã định.

## 5. Nhiều kết quả: List là lựa chọn thông thường

```java
List<Customer> findByActive(@Param("active") boolean active);
```

Trong luồng truy vấn danh sách thông thường, không tìm thấy dữ liệu sẽ trả danh sách rỗng. Caller có thể dùng:

```java
List<Customer> customers = mapper.findByActive(true);
if (customers.isEmpty()) {
    System.out.println("Chưa có khách hàng hoạt động");
}
```

Không cần bọc danh sách trong `Optional<List<Customer>>` để biểu diễn trường hợp không có phần tử. Danh sách rỗng đã có ngữ nghĩa đó; kiểu bọc kết hợp còn không phải cách mặc định để yêu cầu MyBatis thực hiện truy vấn nhiều kết quả.

### 5.1. List không tự bảo đảm thứ tự nghiệp vụ

`List` giữ thứ tự các phần tử mà đường truy vấn trả về, nhưng nếu SQL không có `ORDER BY`, không nên coi thứ tự đó là ổn định giữa các lần chạy.

```sql
SELECT id, email, display_name, active
FROM customer
WHERE active = ?
ORDER BY id
```

Khi nghiệp vụ cần sắp xếp, đưa quy tắc vào SQL. Không dựa vào việc quan sát một lần thấy dữ liệu tình cờ theo khóa chính.

### 5.2. List không tự phân trang

Khai báo `List<Customer>` có thể khiến toàn bộ tập kết quả được dựng trong bộ nhớ. Nếu điều kiện có thể khớp hàng triệu hàng, cần thêm giới hạn, phân trang hoặc cơ chế xử lý dần.

MyBatis core không tự cung cấp một kiểu `Page<Customer>` với tổng số phần tử chỉ vì phương thức được đặt tên `findPage`. Một plugin hoặc thư viện tích hợp có thể làm việc đó, nhưng phải được cấu hình và hiểu riêng.

`RowBounds` cũng không tự bảo đảm câu SQL đã có giới hạn ở tầng cơ sở dữ liệu. Cách giảm lượng dữ liệu truyền và chi phí truy vấn phụ thuộc SQL, driver và plugin đang sử dụng.

### 5.3. Chỉ chọn cột cần dùng

Nếu chỉ cần ID để xử lý tiếp:

```java
List<Long> findIdsByActive(@Param("active") boolean active);
```

XML có thể chọn một cột và dùng `resultType="java.lang.Long"`. Không cần tạo một object Customer chỉ có mỗi ID rồi bỏ qua các thuộc tính còn lại, trừ khi hợp đồng dữ liệu thực sự cần dạng object đó.

## 6. Ví dụ xuyên suốt: một Mapper có nhiều hợp đồng trả về

### 6.1. Dữ liệu mẫu

Ví dụ dùng SQL cơ bản phù hợp H2 và nhiều hệ quản trị có kiểu BOOLEAN tương ứng:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO customer (id, email, display_name, active)
VALUES (101, 'lan@example.test', 'Lan Nguyễn', TRUE);

INSERT INTO customer (id, email, display_name, active)
VALUES (102, 'minh@example.test', 'Minh Trần', FALSE);

INSERT INTO customer (id, email, display_name, active)
VALUES (103, 'an@example.test', 'An Phạm', TRUE);
```

### 6.2. Đối tượng kết quả

```java
package com.example.domain;

public class Customer {
    private Long id;
    private String email;
    private String displayName;
    private Boolean active;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
}
```

### 6.3. Mapper interface

```java
package com.example.persistence;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import com.example.domain.Customer;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    Optional<Customer> findOptionalById(@Param("id") long id);

    List<Customer> findByActive(@Param("active") boolean active);

    List<Long> findIdsByActive(@Param("active") boolean active);

    long countByActive(@Param("active") boolean active);

    @MapKey("id")
    Map<Long, Customer> mapByActive(@Param("active") boolean active);

    Cursor<Customer> scanByActive(@Param("active") boolean active);
}
```

Hai phương thức tìm theo ID được đặt cạnh nhau để so sánh object nullable và Optional. Trong một API thực tế, thường chọn một quy ước nhất quán thay vì giữ hai phương thức tương đương chỉ khác cách bọc kết quả.

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.CustomerMapper">
  <resultMap id="customerResult" type="com.example.domain.Customer">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="displayName" column="display_name"/>
    <result property="active" column="active"/>
  </resultMap>

  <sql id="customerColumns">
    id, email, display_name, active
  </sql>

  <select id="findById" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findOptionalById" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE id = #{id}
  </select>

  <select id="findByActive" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="findIdsByActive" resultType="java.lang.Long">
    SELECT id
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="countByActive" resultType="java.lang.Long">
    SELECT COUNT(*)
    FROM customer
    WHERE active = #{active}
  </select>

  <select id="mapByActive" resultMap="customerResult">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>

  <select id="scanByActive" resultMap="customerResult" fetchSize="100">
    SELECT <include refid="customerColumns"/>
    FROM customer
    WHERE active = #{active}
    ORDER BY id
  </select>
</mapper>
```

Giả định XML đã được đăng ký trong cấu hình và factory đã được dựng với data source đúng. Những khai báo trên quyết định cách ánh xạ từng kết quả; cách đóng gói thành object, Optional, List, Map hoặc Cursor còn dựa vào chữ ký Mapper.

### 6.5. Đối chiếu một số kết quả

```java
try (SqlSession session = factory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    Customer lan = mapper.findById(101L);
    Optional<Customer> missing = mapper.findOptionalById(999L);
    List<Customer> active = mapper.findByActive(true);
    List<Long> ids = mapper.findIdsByActive(true);
    long count = mapper.countByActive(true);
    Map<Long, Customer> byId = mapper.mapByActive(true);

    if (lan == null || !"Lan Nguyễn".equals(lan.getDisplayName())) {
        throw new IllegalStateException("Sai kết quả tìm theo ID");
    }
    if (missing.isPresent()) {
        throw new IllegalStateException("ID không tồn tại phải vắng mặt");
    }
    if (active.size() != 2 || count != 2L) {
        throw new IllegalStateException("Sai số khách hàng hoạt động");
    }
    if (!ids.equals(java.util.Arrays.asList(101L, 103L))) {
        throw new IllegalStateException("Sai danh sách ID hoặc thứ tự");
    }
    if (!byId.containsKey(101L) || !byId.containsKey(103L)) {
        throw new IllegalStateException("Sai khóa của map kết quả");
    }
}
```

Đây là mã quan sát hợp đồng của ví dụ, không phải lời khẳng định rằng chương trình đã được chạy trong mọi hệ quản trị. Với dự án thực, đưa các kỳ vọng tương ứng vào kiểm thử tích hợp với fixture được quản lý rõ ràng.

## 7. resultType trong XML là kiểu của từng kết quả

Một lỗi thường gặp là viết:

```xml
<!-- Không dùng để mô tả danh sách Customer. -->
<select id="findByActive" resultType="java.util.List">
  SELECT id, email, display_name, active
  FROM customer
  WHERE active = #{active}
</select>
```

Trong truy vấn danh sách Customer, `resultType` phải mô tả kiểu của mỗi kết quả được ánh xạ, hoặc dùng một `resultMap` thích hợp:

```xml
<select id="findByActive" resultType="com.example.domain.Customer">
  SELECT id, email, display_name AS displayName, active
  FROM customer
  WHERE active = #{active}
  ORDER BY id
</select>
```

Phương thức Java `List<Customer>` cho MyBatis biết caller cần nhiều kết quả. XML không cần đặt resultType thành List.

Tương tự:

- `Optional<Customer>` vẫn dùng ánh xạ Customer, không dùng `resultType="java.util.Optional"`.
- `Cursor<Customer>` vẫn ánh xạ từng Customer.
- `Map<Long, Customer>` với MapKey vẫn cần ánh xạ giá trị Customer, không chuyển resultType thành Map chỉ để khớp lớp chứa.

Khi dùng `resultType` và ánh xạ tự động, bảo đảm tên cột/alias phù hợp thuộc tính. `resultMap` tường minh hữu ích khi muốn kiểm soát rõ các tên và kiểu.

## 8. Hai ý nghĩa khác nhau của Map

### 8.1. Map biểu diễn các cột của một kết quả

```java
Map<String, Object> findSummaryById(@Param("id") long id);
```

Với XML `resultType="map"`, các key có thể là nhãn cột và value là giá trị JDBC tương ứng. Đây là cách biểu diễn **một hàng** dưới dạng map, nếu không có khai báo khác như MapKey làm thay đổi đường xử lý.

Cách này linh hoạt nhưng giảm mức kiểm tra kiểu của Java. Caller phải biết key nào tồn tại và kiểu value thực tế. Cách viết hoa/thường của nhãn còn chịu ảnh hưởng alias, driver và hệ quản trị, nên cần kiểm tra trên môi trường thực tế.

Đừng chọn Map chỉ để tránh tạo một DTO có hợp đồng rõ ràng cho dữ liệu đã ổn định.

### 8.2. Map là chỉ mục cho nhiều object

```java
@MapKey("id")
Map<Long, Customer> mapByActive(@Param("active") boolean active);
```

Ở đây mỗi giá trị là một Customer; `id` là thuộc tính được dùng làm key. Đây không phải map của tên cột.

Các điều kiện cần giữ:

- Thuộc tính key phải được ánh xạ đúng.
- Kiểu key thực tế phải phù hợp generic đã khai báo.
- Các object cần key duy nhất nếu không muốn kết quả bị ghi đè.

Nếu dùng `@MapKey("active")`, nhiều khách hàng có cùng trạng thái sẽ đụng key. Một map một giá trị cho mỗi key không tự gom tất cả khách hàng thành danh sách; các phần tử có thể ghi đè nhau theo quá trình đưa vào map.

Muốn nhóm thành `Map<Boolean, List<Customer>>`, thường lấy `List<Customer>` rồi nhóm ở Java hoặc thiết kế một bước xử lý rõ ràng. Không giả định MapKey tự xây cấu trúc nhóm nhiều tầng từ generic của phương thức.

`ORDER BY` trong SQL cũng không khiến mọi Map trả về mặc nhiên giữ thứ tự chèn. Nếu thứ tự là yêu cầu, chọn cấu trúc và bước chuyển đổi có bảo đảm cụ thể.

## 9. Cursor cho tập kết quả lớn và vòng đời đọc

`Cursor<Customer>` cho phép duyệt kết quả dần qua API của MyBatis. Nó phù hợp khi cần xử lý nhiều kết quả mà không muốn tạo toàn bộ List trước khi bắt đầu xử lý.

```java
try (SqlSession session = factory.openSession();
     Cursor<Customer> cursor = session
         .getMapper(CustomerMapper.class)
         .scanByActive(true)) {
    for (Customer customer : cursor) {
        process(customer);
    }
}
```

`process` đại diện công việc của ứng dụng. Phương thức chứa đoạn mã cần xử lý hoặc khai báo ngoại lệ đóng tài nguyên mà API Cursor yêu cầu.

Tài nguyên được đóng theo thứ tự ngược khai báo: cursor trước, session sau. Không trả một cursor từ helper đã đóng session rồi để caller tiếp tục đọc ngoài phạm vi tài nguyên.

### Giới hạn cần hiểu

- Cursor không tự bảo đảm JDBC driver chỉ dùng một lượng bộ nhớ nhỏ trong mọi cấu hình.
- `fetchSize` là gợi ý cho driver, không phải bảo đảm giới hạn số kết quả của truy vấn.
- Xử lý quá lâu có thể giữ kết nối và giao dịch lâu.
- Nếu đọc thêm quan hệ lazy cho mỗi phần tử, vẫn có thể phát sinh N+1.
- Cần chọn ranh giới khi việc xử lý từng phần tử có tác dụng phụ hoặc có thể thất bại giữa chừng.

Khai báo `Stream<Customer>` không phải cách mặc định để yêu cầu MyBatis core thực hiện streaming giống Cursor. Không suy ra hỗ trợ streaming chỉ vì Java có interface Stream.

## 10. ResultHandler là một cách xử lý nhiều kết quả khác

Khi muốn callback xử lý kết quả, MyBatis có thể dùng `ResultHandler` thay vì trả toàn bộ List:

```java
void scanCustomers(ResultHandler<Customer> handler);
```

Với XML đã khai báo `resultMap` cho Customer, ứng dụng có thể truyền handler để xử lý từng kết quả. Tham số ResultHandler là tham số điều khiển thực thi, không phải một giá trị cần đưa vào WHERE.

Cách này cần hợp đồng rõ về tác dụng phụ, dừng xử lý, lỗi và vòng đời phiên. Nếu dùng nested result mapping phức tạp, cũng phải hiểu object đã được lắp ghép đến mức nào tại thời điểm handler nhận nó.

Đối với tác vụ trả danh sách thông thường của API, List thường đơn giản hơn. Chọn Cursor hoặc ResultHandler khi có nhu cầu xử lý và quản lý tài nguyên phù hợp, không chỉ vì chúng nghe có vẻ tối ưu hơn.

## 11. Kiểu vô hướng, giá trị NULL và truy vấn tổng hợp

### 11.1. Primitive chỉ phù hợp khi kết quả không thể vắng mặt hoặc NULL

```java
int findAgeById(@Param("id") long id);
```

Nếu không có hàng hoặc giá trị được ánh xạ là `null`, kiểu nguyên thủy `int` không biểu diễn được trạng thái đó. Mapper có thể báo lỗi binding do trả null cho kiểu nguyên thủy.

Nếu dữ liệu có thể thiếu, cân nhắc `Integer` hoặc hợp đồng mô tả vắng mặt phù hợp. Tránh dùng số `0` để thay thiếu dữ liệu nếu `0` cũng là một giá trị nghiệp vụ hợp lệ.

MyBatis không tự suy ra `OptionalInt`, `OptionalLong` hay mọi kiểu optional chuyên biệt đều có cùng hỗ trợ với `Optional<T>` của Mapper. Chọn kiểu mà phiên bản và cơ chế ánh xạ đang dùng thực sự hỗ trợ.

### 11.2. COUNT thường có thể dùng long

```java
long countByActive(@Param("active") boolean active);
```

`SELECT COUNT(*) FROM ... WHERE ...` không có GROUP BY thường trả một hàng với giá trị `0` khi không có hàng nguồn phù hợp. Đây là tình huống thích hợp để dùng kiểu không-null như long nếu giới hạn dữ liệu phù hợp.

Dùng long cũng tránh một số giới hạn của int cho bảng lớn. Tuy nhiên, phải xét phạm vi số của hệ quản trị, driver và Java nếu có yêu cầu dữ liệu đặc biệt lớn.

Thêm `GROUP BY` hoặc `HAVING` có thể đổi số hàng kết quả. Không áp dụng kết luận “COUNT luôn trả đúng một hàng” cho mọi cấu trúc SQL chứa COUNT.

### 11.3. SUM có thể trả NULL dù có một hàng tổng hợp

```sql
SELECT SUM(amount)
FROM invoice
WHERE customer_id = ?
```

Nếu không có giá trị phù hợp, SQL có thể trả một hàng với tổng bằng `NULL`. `BigDecimal` biểu diễn được điều này; `Optional<BigDecimal>` nếu được dùng có thể vắng mặt do giá trị tổng là null, dù phía SQL vẫn có một hàng tổng hợp.

Nếu nghiệp vụ định nghĩa tổng rỗng là không, có thể dùng `COALESCE` với kiểu phù hợp:

```sql
SELECT COALESCE(SUM(amount), 0)
FROM invoice
WHERE customer_id = ?
```

Đó là một lựa chọn ngữ nghĩa dữ liệu, không chỉ là thủ thuật tránh null. Với tiền hoặc số chính xác, chọn BigDecimal và kiểm tra scale/precision phù hợp thay vì đổi sang double cho thuận tiện.

## 12. Số hàng SQL và số object gốc có thể khác nhau

Trong truy vấn đơn giản một bảng, một hàng thường tương ứng một object kết quả. Với join và nested resultMap, nhiều hàng SQL có thể cùng mô tả một object gốc có collection con.

Ví dụ một đơn hàng có ba dòng hàng có thể tạo ba hàng join nhưng được MyBatis lắp thành một Order với ba phần tử. Các ánh xạ định danh bằng `<id>` và cấu trúc resultMap có vai trò quan trọng.

Vì thế, khi phân tích hợp đồng trả về một object, phải xét số object gốc được MyBatis tạo ra sau ánh xạ, không chỉ nhìn số hàng thô của ResultSet.

Ngược lại, không dùng `Set` hoặc `DISTINCT` tùy tiện để che một join nhân bản ngoài dự kiến. Cần xác định cardinality và hình dạng kết quả trước, rồi thiết kế SQL và resultMap cho đúng.

## 13. Mảng, Set và các cấu trúc chuyên biệt

MyBatis có thể xử lý một số kiểu tập hợp và mảng trong đường truy vấn nhiều kết quả, chẳng hạn `Customer[]` hoặc `Set<Customer>`, tùy cách tạo và chuyển đổi kết quả được hỗ trợ.

Tuy nhiên, List thường là lựa chọn dễ hiểu cho kết quả truy vấn có thứ tự. Khi chọn cấu trúc khác, cần cân nhắc:

| Cấu trúc | Điều cần làm rõ |
| --- | --- |
| `Customer[]` | Caller thực sự cần mảng hay chỉ cần danh sách có kích thước thay đổi? |
| `Set<Customer>` | `equals`/`hashCode` xác định trùng như thế nào và có mất dữ liệu cần quan sát không? |
| Tập hợp có thứ tự đặc biệt | Cơ chế tạo collection có giữ đúng hợp đồng thứ tự không? |
| Kiểu wrapper riêng như `Page<Customer>` | Có plugin/lớp chuyển đổi được cấu hình thật sự hay chưa? |

Không chọn Set chỉ để làm số phần tử trông nhỏ hơn sau một truy vấn join sai. Một lớp domain không định nghĩa equality theo ID cũng có thể khiến Set không loại trùng như caller tưởng.

## 14. Cách kiểm tra hợp đồng trả về

Với dữ liệu fixture nhỏ và biết trước, kiểm tra các tình huống sau:

1. **Một kết quả có thật:** ID, tên và các thuộc tính quan trọng khớp kỳ vọng.
2. **Không có kết quả:** object là null hoặc Optional rỗng theo hợp đồng đã chọn.
3. **Nhiều kết quả cho truy vấn một object:** lỗi được bộc lộ thay vì chọn ngẫu nhiên.
4. **Danh sách rỗng:** caller xử lý bình thường mà không giả định luôn có phần tử đầu.
5. **Thứ tự:** List khớp ORDER BY, gồm cả quy tắc phân xử khi giá trị sắp xếp trùng.
6. **Map:** số key và kiểu key khớp; có kiểm tra trường hợp đụng key nếu dữ liệu có thể trùng.
7. **Giá trị NULL:** primitive, wrapper và Optional có ngữ nghĩa đúng với SQL.
8. **Cursor:** được duyệt và đóng trong phạm vi phiên hợp lệ, kể cả đường lỗi.

Để kiểm tra lỗi nhiều kết quả, cần một truy vấn với điều kiện có thể khớp nhiều object. Không cố chèn trùng khóa chính vào bảng rồi kỳ vọng lỗi xuất hiện ở bước Mapper; cơ sở dữ liệu có thể chặn ngay từ bước chuẩn bị dữ liệu.

Các kiểm tra tích hợp nên dùng schema và driver gần môi trường thực tế khi có kiểu dữ liệu, phân trang hoặc SQL đặc thù. Mock chỉ chứng minh một object giả được trả về không chứng minh ánh xạ của MyBatis đúng.

Khi dùng Spring Boot, chọn đúng Mapper do cấu hình ứng dụng quản lý. Với Cursor hoặc lazy loading, giữ ranh giới giao dịch/phiên phù hợp; kiểu trả về không tự kéo dài vòng đời tài nguyên.

## 15. Bài tập củng cố

### Bài tập 1: Chọn hợp đồng cho email

Email có unique constraint, nhưng email đầu vào có thể chưa được đăng ký. Chọn `Customer`, `Optional<Customer>` hay `List<Customer>`?

**Gợi ý:** object nullable hoặc Optional đều mô tả được 0–1 theo quy ước dự án. List không cần thiết nếu hợp đồng đã bảo đảm không quá một; yêu cầu bắt buộc tồn tại được kiểm tra ở tầng nghiệp vụ.

### Bài tập 2: Đánh giá Optional

Đổi một phương thức trả Customer sang Optional có khắc phục lỗi TooManyResultsException không?

**Gợi ý:** không. Optional biểu diễn vắng mặt, không biến nhiều object thành một object duy nhất.

### Bài tập 3: Chọn resultType

Phương thức trả `List<Customer>` thì XML nên đặt resultType là List hay Customer?

**Gợi ý:** Customer là kiểu của từng kết quả, hoặc dùng resultMap cho Customer. Chữ ký Mapper xử lý phần tập hợp.

### Bài tập 4: Tìm lỗi MapKey

Một truy vấn trả ba khách hàng, hai người cùng tên. Dùng `@MapKey("displayName")` có bảo đảm map chứa đủ ba khách hàng không?

**Gợi ý:** không. Key trùng có thể làm giá trị ghi đè. Dùng khóa duy nhất hoặc lấy List rồi nhóm thành danh sách theo tên.

### Bài tập 5: COUNT và SUM

Vì sao một phương thức COUNT có thể trả long thuận tiện, còn SUM số tiền thường cần xét BigDecimal và null?

**Gợi ý:** COUNT không nhóm thường trả một giá trị không-null, kể cả bằng không. SUM có thể trả null cho tập giá trị rỗng và cần kiểu số chính xác theo nghiệp vụ.

### Bài tập 6: Cursor thoát khỏi phiên

Một helper mở session trong try-with-resources rồi trả Cursor cho caller. Vì sao chữ ký Cursor chưa đủ khiến thiết kế đúng?

**Gợi ý:** session đã đóng trước khi caller duyệt. Cursor vẫn cần tài nguyên thực thi hợp lệ; phải thiết kế lại quyền sở hữu và thời điểm đóng.

## 16. Nguyên tắc lựa chọn cần giữ

Bắt đầu từ số lượng kết quả mà nghiệp vụ cho phép, sau đó kiểm tra SQL và ràng buộc có bảo đảm hợp đồng đó hay không. Object/Optional phù hợp 0–1, List phù hợp 0–n, còn Map và Cursor phục vụ những cách sử dụng cụ thể cần điều kiện bổ sung.

Trong XML, mô tả kiểu của từng kết quả bằng resultType hoặc resultMap. Trong Java, chọn cấu trúc chứa và quy tắc xử lý vắng mặt rõ ràng. Luôn kiểm tra các trường hợp không có, có một, có nhiều và có NULL thay vì chỉ thử đường thành công duy nhất.