# Xử lý SQL `NULL` với thuộc tính nguyên thủy và kiểu bao

SQL `NULL` biểu thị trạng thái không có giá trị tại một cột. Trong Java, các kiểu nguyên thủy như `int`, `long`, `boolean` không chứa được `null`, còn các kiểu bao như `Integer`, `Long`, `Boolean` có thể chứa. Khi MyBatis ánh xạ kết quả, lựa chọn kiểu thuộc tính quyết định ứng dụng có giữ được sự khác biệt giữa **không có dữ liệu** và **dữ liệu bằng `0` hoặc `false`** hay không.

Bài này thuộc chương **Ánh xạ kết quả** của module **MYBATIS**. Chúng ta sẽ xét đường đi từ JDBC đến POJO, vai trò của `TypeHandler`, `callSettersOnNulls`, kết quả scalar, hàng toàn `NULL` và các cột có thể trở thành `NULL` sau `LEFT JOIN`. Mục tiêu là viết SQL chủ động đồng thời giữ được ý nghĩa dữ liệu khi ánh xạ về đối tượng Java.

## 1. `NULL`, `0` và `false` là những trạng thái khác nhau

Giả sử bảng có cột tuổi:

```text
age = NULL  chưa có thông tin tuổi
age = 0     đã có thông tin và giá trị là 0
age = 25    đã có thông tin và giá trị là 25
```

Với trạng thái cho phép nhận thông báo:

```text
enabled = NULL   chưa xác định lựa chọn
enabled = false  đã xác định là không bật
enabled = true   đã xác định là bật
```

Nếu ánh xạ cả `NULL` và `0` vào một thuộc tính `int`, ứng dụng không còn nhìn thấy sự khác biệt. Với `boolean`, `NULL` và `false` cũng không thể được biểu diễn bằng hai giá trị riêng.

| Kiểu Java | Chứa được `null`? | Giá trị mặc định của trường khi tạo đối tượng thông thường |
| --- | --- | --- |
| `int` | Không | `0` |
| `long` | Không | `0L` |
| `boolean` | Không | `false` |
| `Integer` | Có | `null` |
| `Long` | Có | `null` |
| `Boolean` | Có | `null` |

Bảng trên nói về các trường không được tự gán giá trị khởi tạo khác. Một constructor hoặc initializer có thể đặt sẵn `age = -1`, và điều đó cũng ảnh hưởng kết quả khi setter không được gọi.

Quy tắc thực tế: nếu hợp đồng kết quả cho phép không có giá trị, nên dùng một kiểu Java có thể biểu diễn trạng thái ấy, hoặc chuyển nó sang một giá trị thay thế có chủ đích ngay trong hợp đồng truy vấn.

## 2. JDBC có thể đọc primitive nhưng vẫn cần nhận biết `NULL`

JDBC có các phương thức như:

```java
int age = resultSet.getInt("age");
boolean ageWasNull = resultSet.wasNull();
```

Khi cột là SQL `NULL`, `getInt` trả giá trị nguyên thủy `0`, còn `wasNull()` cho biết lần đọc vừa rồi thực sự đọc một giá trị `NULL`.

Với boolean:

```java
boolean enabled = resultSet.getBoolean("enabled");
boolean enabledWasNull = resultSet.wasNull();
```

Nếu chỉ lấy `0` hoặc `false` mà bỏ kiểm tra `wasNull`, mã JDBC thủ công có thể làm mất thông tin.

`wasNull()` phải được xét cho lần đọc cột vừa thực hiện. Nếu đọc một cột khác rồi mới gọi, bạn có thể đang kiểm tra trạng thái của cột khác đó.

MyBatis dùng các `TypeHandler` để đọc dữ liệu JDBC. Các handler số và boolean tích hợp xử lý việc nhận biết SQL `NULL` thay vì chỉ coi giá trị nguyên thủy trả từ JDBC là toàn bộ câu trả lời.

Luồng khái niệm:

```text
SQL NULL
   |
   v
TypeHandler nhận biết giá trị NULL từ JDBC
   |
   v
Giá trị Java ở tầng ánh xạ là null
   |
   +--> thuộc tính Integer/Boolean có thể chứa null
   |
   +--> thuộc tính int/boolean không thể chứa null
```

Vì vậy, không nên mô tả chung rằng “MyBatis luôn chuyển `NULL` thành `0`”. Với POJO có trường nguyên thủy, giá trị `0` bạn quan sát thường là giá trị có sẵn của trường khi MyBatis không gán được một giá trị `null` vào kiểu nguyên thủy.

## 3. Ví dụ nền với cột nullable

### 3.1. Schema và dữ liệu

```sql
CREATE TABLE member (
    id BIGINT PRIMARY KEY,
    age INTEGER NULL,
    enabled BOOLEAN NULL,
    credit_limit DECIMAL(12, 2) NULL
);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (101, NULL, NULL, NULL);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (102, 0, FALSE, 0.00);

INSERT INTO member (id, age, enabled, credit_limit)
VALUES (103, 25, TRUE, 1500000.00);
```

Schema dùng cú pháp minh họa phù hợp với các hệ quản trị hỗ trợ `BOOLEAN` và các kiểu tương ứng. Với hệ quản trị khác, điều chỉnh kiểu cột và dữ liệu mẫu theo cơ chế boolean của hệ quản trị đó.

### 3.2. POJO giữ nguyên khả năng không có giá trị

```java
package com.example.member;

import java.math.BigDecimal;

public class MemberView {
    private Long id;
    private Integer age;
    private Boolean enabled;
    private BigDecimal creditLimit;

    public MemberView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }
}
```

### 3.3. Mapper và `resultMap`

```java
package com.example.member;

import org.apache.ibatis.annotations.Param;

public interface MemberMapper {
    MemberView findById(@Param("id") Long id);
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.member.MemberMapper">
    <resultMap id="memberViewResult"
               type="com.example.member.MemberView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="age" property="age"/>
        <result column="enabled" property="enabled"/>
        <result column="credit_limit" property="creditLimit"/>
    </resultMap>

    <select id="findById" resultMap="memberViewResult">
        SELECT id, age, enabled, credit_limit
        FROM member
        WHERE id = #{id}
    </select>
</mapper>
```

Khi đọc dữ liệu mẫu bằng Mapper đã được đăng ký:

| ID | `age` | `enabled` | `creditLimit` |
| --- | --- | --- | --- |
| `101` | `null` | `null` | `null` |
| `102` | `0` | `false` | Giá trị số không |
| `103` | `25` | `true` | `1500000.00` |

Với JavaBean mới có các thuộc tính bao mặc định `null`, cấu hình thông thường giữ được sự khác biệt này. Chúng ta sẽ xét kỹ hơn chuyện setter có được gọi hay không ở phần tiếp theo.

## 4. Điều gì xảy ra nếu dùng kiểu nguyên thủy?

Giả sử cùng kết quả trên được đưa vào một POJO có:

```java
private Long id;
private int age;
private boolean enabled;
```

Với các trường không tự gán giá trị khác, cả hai dòng sau có thể dẫn tới cùng trạng thái quan sát được:

```text
SQL: age = NULL, enabled = NULL
Java: age = 0, enabled = false

SQL: age = 0, enabled = false
Java: age = 0, enabled = false
```

Ứng dụng không còn biết thành viên chưa cung cấp tuổi hay đã có tuổi bằng `0`. Nó cũng không biết lựa chọn thông báo chưa được ghi nhận hay đã chủ động tắt.

Nếu POJO có initializer:

```java
private int age = -1;
```

một cột `age = NULL` có thể để nguyên `-1` vì MyBatis không gán `null` vào thuộc tính nguyên thủy. Vậy nên đừng dựa vào một mô tả cố định rằng `NULL` chắc chắn thành `0` trong mọi POJO.

Giá trị mặc định chỉ an toàn khi nó thật sự là hợp đồng nghiệp vụ. Nếu `0` có nghĩa “không có dữ liệu” trong một tầng nhưng lại có nghĩa số không thật ở tầng khác, dữ liệu đã bị đổi ý nghĩa.

## 5. `callSettersOnNulls`: gọi setter cho giá trị `null`

MyBatis có setting:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

Mặc định nền tảng là `false`. Setting này liên quan tới việc có gọi setter hoặc thao tác gán tương ứng khi giá trị đọc được là `null` hay không.

### 5.1. Khi để mặc định `false`

Với POJO mới:

```java
private Integer age;
```

nếu SQL trả `NULL` và setter bị bỏ qua, thuộc tính vẫn là `null`. Vì vậy, trong nhiều ví dụ đơn giản, bật hay tắt setting không làm thay đổi giá trị quan sát được.

Nhưng với initializer:

```java
private Integer age = 18;
```

khi SQL trả `NULL`, bỏ qua setter có thể giữ nguyên `18`. Ứng dụng sẽ thấy một tuổi mặc định dù cơ sở dữ liệu chưa có tuổi.

### 5.2. Khi đặt `true`

Với thuộc tính kiểu bao có thể nhận `null`, MyBatis có thể gọi setter với giá trị `null`, thay thế giá trị khởi tạo.

```java
public void setAge(Integer age) {
    this.age = age;
}
```

Nếu SQL trả `NULL`, thuộc tính kết quả có thể được đặt lại thành `null` thay vì giữ `18`.

Tuy nhiên, setting này **không cho phép gán `null` vào `int` hoặc `boolean`**. Các kiểu nguyên thủy vẫn không có trạng thái `null`, và việc gán giá trị `null` cho thuộc tính nguyên thủy không được thực hiện theo cách này.

### 5.3. Setting không phải giá trị thay thế

`callSettersOnNulls` không có nghĩa:

```text
NULL -> 0
NULL -> false
NULL -> một đối tượng mặc định
```

Nó cũng không kiểm tra hộ rằng mọi cột bắt buộc đã có giá trị. Nó điều khiển một phần hành vi gán kết quả, không thay đổi ý nghĩa SQL `NULL`.

Nếu setter có logic phụ, việc bật setting còn thay đổi lúc logic đó được gọi. Với DTO dùng cho persistence, setter đơn giản thường giúp hành vi dễ hiểu hơn.

### 5.4. Spring Boot

Khi dùng MyBatis Spring Boot Starter với tuyến cấu hình tương ứng:

```yaml
mybatis:
  configuration:
    call-setters-on-nulls: true
```

Nếu dự án quản lý setting bằng tệp cấu hình MyBatis riêng, đặt cấu hình tại tuyến đang được ứng dụng sử dụng. Điều quan trọng là giá trị phải thuộc `Configuration` của đúng `SqlSessionFactory` thực thi Mapper.

## 6. Đọc kiểu bao đúng cách ở mã nghiệp vụ

Kiểu bao giữ được `null`, nhưng phía sử dụng cũng phải xử lý trạng thái đó.

### 6.1. Tránh unboxing ngoài ý định

```java
Integer age = member.getAge();
int value = age;
```

Nếu `age == null`, phép tự unbox trên gây `NullPointerException`.

Điều kiện này cũng có cùng rủi ro:

```java
if (member.getAge() > 18) {
    // ...
}
```

Hãy biểu diễn chính sách rõ ràng:

```java
Integer age = member.getAge();

if (age == null) {
    showAgeNotProvided();
} else if (age > 18) {
    showAdultInformation();
}
```

### 6.2. Boolean có thể có ba trạng thái

Câu lệnh:

```java
if (member.getEnabled()) {
    // ...
}
```

cũng unbox `Boolean` và có thể ném lỗi nếu giá trị là `null`.

Nếu hợp đồng chỉ cần thực hiện khi giá trị chắc chắn là `true`:

```java
if (Boolean.TRUE.equals(member.getEnabled())) {
    sendNotification();
}
```

Cách này gom `null` và `false` vào nhánh không gửi. Chỉ dùng khi đó là chính sách mong muốn. Nếu phải phân biệt “chưa chọn” với “đã tắt”, hãy viết ba nhánh riêng:

```java
Boolean enabled = member.getEnabled();

if (enabled == null) {
    requestPreference();
} else if (enabled) {
    sendNotification();
} else {
    skipNotification();
}
```

Những phương thức như `showAgeNotProvided` và `requestPreference` là ví dụ hành vi nghiệp vụ, không phải API của MyBatis.

## 7. Kết quả scalar khác với một thuộc tính primitive trong POJO

Xét truy vấn chỉ đọc tuổi:

```java
Integer findAge(@Param("id") Long id);
```

```xml
<select id="findAge" resultType="java.lang.Integer">
    SELECT age
    FROM member
    WHERE id = #{id}
</select>
```

Phương thức có thể trả `null` khi giá trị là SQL `NULL`. Nó cũng có thể trả `null` khi không có hàng nào phù hợp. Nếu nghiệp vụ cần phân biệt hai trường hợp này, hãy trả một DTO có ID không null cùng tuổi nullable, hoặc truy vấn theo một hợp đồng khác có thể biểu diễn sự tồn tại của hàng.

Nếu đổi chữ ký thành:

```java
int findAge(@Param("id") Long id);
```

thì kết quả `null` không thể trở thành một giá trị trả về `int`. Trong MyBatis thuần, đây có thể dẫn tới lỗi binding do Mapper trả giá trị nguyên thủy nhưng kết quả lại là `null`; không nên mong nó tự trả `0`.

Sự khác biệt quan trọng:

| Tình huống | Ý nghĩa |
| --- | --- |
| Trường `int` trong JavaBean không được gán | Trường có thể giữ giá trị mặc định của đối tượng |
| Phương thức Mapper trả `int` nhưng kết quả là `null` | Không có đối tượng chứa trường để giữ mặc định; hợp đồng trả về không nhận được `null` |

Vì vậy, đừng dùng kết quả quan sát từ một POJO để suy ra hành vi của mọi phương thức trả scalar.

## 8. `COUNT`, `SUM` và giá trị mặc định trong SQL

Một truy vấn đếm tổng số thành viên không có `GROUP BY`:

```sql
SELECT COUNT(*)
FROM member
WHERE enabled = TRUE;
```

vẫn trả một hàng với số lượng `0` khi không có thành viên thỏa điều kiện. Trường hợp này phù hợp với một kiểu số có thể chứa giá trị đếm.

Nhưng một tổng có thể trả `NULL` khi không có giá trị để tổng hợp:

```sql
SELECT SUM(credit_limit)
FROM member
WHERE enabled = TRUE;
```

Nếu cần biểu diễn “không có dữ liệu để tính”, có thể nhận kết quả nullable bằng `BigDecimal`.

Nếu hợp đồng nghiệp vụ quy định tổng rỗng bằng số không, hãy thể hiện rõ trong SQL:

```sql
SELECT COALESCE(SUM(credit_limit), 0)
FROM member
WHERE enabled = TRUE;
```

`COALESCE` là quyết định thay đổi kết quả truy vấn. Nó không chỉ là cách làm MyBatis hết `null`.

Cũng không nên dùng máy móc:

```sql
SELECT COALESCE(age, 0) AS age
FROM member;
```

nếu tuổi chưa được cung cấp cần khác tuổi bằng số không. Một phép thay thế dễ đọc ở tầng kỹ thuật vẫn có thể làm sai ý nghĩa nghiệp vụ.

Kiểu kết quả của biểu thức SQL và khả năng chuyển kiểu của driver cũng cần được xét, nhất là với số tiền và các phép tổng hợp.

## 9. Không có hàng khác với một hàng toàn `NULL`

Ba trường hợp sau khác nhau:

```text
A. Không có hàng nào thỏa WHERE
B. Có hàng, nhưng projection chỉ gồm các giá trị NULL
C. Có hàng, ID có giá trị và một số cột nghiệp vụ NULL
```

MyBatis có setting:

```xml
<setting name="returnInstanceForEmptyRow" value="true"/>
```

Setting này liên quan tới việc có trả một instance đối tượng khi các cột được ánh xạ của một hàng đều là `NULL` hay không. Mặc định nền tảng là `false`, nên một hàng không có giá trị nào được ánh xạ có thể dẫn tới kết quả đối tượng `null` trong các tình huống phù hợp.

Cần phân biệt với `callSettersOnNulls`:

| Setting | Câu hỏi nó giải quyết |
| --- | --- |
| `callSettersOnNulls` | Có thực hiện gán giá trị `null` vào thuộc tính tham chiếu hay không? |
| `returnInstanceForEmptyRow` | Có giữ instance của hàng khi không có giá trị được ánh xạ nào hay không? |

`returnInstanceForEmptyRow` không tạo thêm hàng khi SQL không trả hàng. Nó cũng không biến một kết quả scalar `NULL` thành một số nguyên hợp lệ.

Trong truy vấn đối tượng có định danh, chọn cả cột ID không null thường làm hợp đồng tồn tại rõ ràng hơn:

```sql
SELECT id, age, enabled
FROM member
WHERE id = ?;
```

Nếu tìm thấy ID `101`, đối tượng có thể thể hiện một thành viên tồn tại với tuổi và trạng thái chưa có thông tin. Không cần dùng một giá trị tuổi giả để chứng minh đối tượng tồn tại.

## 10. `LEFT JOIN` có thể tạo nullable dù cột gốc là `NOT NULL`

Giả sử bảng `address` có `city NOT NULL`, nhưng thành viên có thể chưa có địa chỉ:

```sql
SELECT m.id AS member_id,
       a.id AS address_id,
       a.city AS address_city
FROM member m
LEFT JOIN address a ON a.member_id = m.id;
```

Nếu thành viên chưa có địa chỉ, các cột phía `a` trong kết quả join là `NULL`. Điều này không mâu thuẫn với `address.city NOT NULL`: không có hàng địa chỉ nào ở phía được join để cung cấp giá trị.

Vì vậy, chọn kiểu Java theo tính nullable của **kết quả truy vấn**, không chỉ theo định nghĩa một cột đứng riêng trong schema.

Nếu dùng projection phẳng, `addressId` nên là `Long` khi có thể không có địa chỉ. Nếu dùng đối tượng lồng nhau, có thể quy định điều kiện hiện diện bằng cột định danh:

```xml
<association property="address"
             javaType="com.example.member.AddressView"
             notNullColumn="address_id"
             autoMapping="false">
    <id column="address_id" property="id"/>
    <result column="address_city" property="city"/>
</association>
```

Đoạn này nằm trong một `resultMap` gốc phù hợp, giả định `AddressView` có `id`, `city` và đối tượng gốc có thuộc tính `address`.

Không dùng `COALESCE(a.id, 0)` chỉ để tránh `NULL` nếu `0` sẽ làm ứng dụng tưởng rằng có một địa chỉ. Việc xác định có đối tượng liên quan là một phần của ánh xạ quan hệ, không chỉ là thay thế giá trị.

## 11. SQL động phải giữ được `false` và `0`

Một DTO lọc có thể dùng:

```java
private Boolean enabled;
private Integer minimumAge;
```

Trong đó `null` có nghĩa không áp dụng điều kiện lọc, còn `false` hoặc `0` là các giá trị lọc thực sự.

Cấu hình đúng theo ý nghĩa đó:

```xml
<where>
    <if test="enabled != null">
        enabled = #{enabled}
    </if>
    <if test="minimumAge != null">
        AND age &gt;= #{minimumAge}
    </if>
</where>
```

Không dùng điều kiện chỉ kiểm tra độ đúng của boolean nếu bạn muốn lọc cả giá trị `false`:

```xml
<if test="enabled">
    enabled = #{enabled}
</if>
```

Nhánh trên có thể bỏ điều kiện khi người dùng chủ động yêu cầu `false`.

Tương tự, đừng quy ước mọi giá trị số không đều là “không nhập” nếu `0` là dữ liệu hợp lệ.

Nếu `null` có nghĩa “tìm những hàng có cột NULL”, đó là hợp đồng khác với “bỏ điều kiện lọc”. Cần biểu diễn rõ bằng điều kiện SQL `IS NULL` và dữ liệu đầu vào phù hợp. Biểu thức:

```sql
age = NULL
```

không phải cách kiểm tra SQL `NULL`. Truyền `null` cho `age = #{age}` cũng không tự đổi toán tử bằng thành `IS NULL`.

## 12. Cấu hình ghi `NULL` không quyết định cách đọc `NULL`

Khi ghi dữ liệu, bạn có thể gặp:

```xml
#{age,jdbcType=INTEGER}
```

hoặc setting `jdbcTypeForNull` trong cấu hình MyBatis. Chúng liên quan tới cách bind một tham số Java `null` vào statement JDBC.

Không suy ra rằng khai báo `jdbcType` sẽ thay SQL `NULL` bằng `0`, hoặc làm `int` có khả năng chứa `null` khi đọc kết quả.

Các nhóm vấn đề cần tách riêng:

| Nhóm | Câu hỏi |
| --- | --- |
| Tham số đầu vào | Driver cần biết kiểu JDBC nào khi bind `null`? |
| Kết quả truy vấn | Kiểu Java nào giữ được giá trị hoặc trạng thái không có giá trị? |
| Cập nhật từng phần | `null` nghĩa là không cập nhật hay chủ động xóa giá trị cột? |

Một DTO cập nhật chỉ có `Integer age` đôi khi không đủ để phân biệt “không gửi trường age” và “gửi age bằng null”. Nếu nghiệp vụ cần cả hai, phải có thêm thông tin hiện diện hoặc một cấu trúc yêu cầu phù hợp. Đây là thiết kế hợp đồng cập nhật, không phải việc bật một setting đọc kết quả.

## 13. Map và sự hiện diện của key `null`

Với kết quả `Map<String, Object>`, cần phân biệt:

```text
Không có key age
Có key age với value null
```

Khi `callSettersOnNulls` là `false`, việc gán một giá trị cột `NULL` vào Map có thể bị bỏ qua. Với `true`, Map có thể được gán key đó với giá trị `null` theo cơ chế ánh xạ tương ứng.

Ví dụ kiểm tra:

```java
boolean hasAgeColumn = row.containsKey("age");
Object ageValue = row.get("age");
```

Chỉ gọi `get("age")` không phân biệt được key vắng mặt và key có giá trị `null`.

Tên key thực tế còn phụ thuộc nhãn cột và hành vi driver. Nếu cần một hợp đồng dữ liệu chặt chẽ, DTO với các thuộc tính rõ ràng thường dễ đọc và kiểm thử hơn một Map tùy ý.

## 14. Chẩn đoán các lỗi liên quan tới `NULL`

| Hiện tượng | Điểm cần kiểm tra |
| --- | --- |
| SQL `NULL` xuất hiện thành `0` ở POJO | Thuộc tính có phải primitive và đang giữ mặc định không? |
| Thuộc tính bao có giá trị mặc định dù SQL là `NULL` | Initializer/constructor và `callSettersOnNulls` |
| `NullPointerException` ở điều kiện nghiệp vụ | Tự unbox `Integer` hoặc `Boolean` nullable |
| Mapper trả primitive nhưng lỗi khi không có dữ liệu | Kết quả scalar `null` không tương thích chữ ký trả về |
| Đối tượng kết quả là `null` dù có hàng | Projection toàn `NULL`, mapping thực tế và `returnInstanceForEmptyRow` |
| Cột `NOT NULL` vẫn thành `null` ở DTO | `LEFT JOIN`, biểu thức SQL hoặc ánh xạ sai |
| Lọc `enabled=false` không có tác dụng | Điều kiện `<if>` có bỏ giá trị `false` không? |
| Map không có key của một cột nullable | Hành vi gán null, nhãn cột và setting liên quan |
| Cột có dữ liệu nhưng thuộc tính vẫn `null` | Alias, `resultMap`, auto mapping và kiểu dữ liệu; không mặc định là SQL `NULL` |

Đừng dùng `COALESCE` để che một lỗi ánh xạ chưa được hiểu. Trước hết hãy xác nhận SQL thật sự trả `NULL`, hay chỉ là MyBatis chưa gán đúng cột vào thuộc tính.

Cache không bổ sung thông tin nullability đã bị mất do chọn kiểu primitive. Một `TypeHandler` tùy chỉnh cũng phải bảo toàn hoặc chuyển đổi `NULL` theo hợp đồng rõ ràng; không tự biến dữ liệu chưa biết thành số không một cách ngầm định.

## 15. Kiểm thử để giữ ý nghĩa dữ liệu

Một kiểm thử tốt cần có dữ liệu cho cả `NULL`, `0`, `false` và giá trị thông thường.

Với fixture của bài, phần xác nhận JUnit có thể là:

```java
MemberView unknown = mapper.findById(101L);
assertNotNull(unknown);
assertNull(unknown.getAge());
assertNull(unknown.getEnabled());
assertNull(unknown.getCreditLimit());

MemberView zero = mapper.findById(102L);
assertEquals(Integer.valueOf(0), zero.getAge());
assertEquals(Boolean.FALSE, zero.getEnabled());
assertEquals(0, zero.getCreditLimit().compareTo(BigDecimal.ZERO));

MemberView known = mapper.findById(103L);
assertEquals(Integer.valueOf(25), known.getAge());
assertEquals(Boolean.TRUE, known.getEnabled());

assertNull(mapper.findById(999L));
```

Đoạn trên cần Mapper thật, fixture và vòng đời `SqlSession` hoặc ngữ cảnh Spring của bộ kiểm thử. Với số thập phân, ví dụ dùng `compareTo` để so giá trị số không mà không phụ thuộc khác biệt scale.

Nếu dự án dựa vào các hành vi đặc biệt, hãy thêm kiểm thử cho:

- Thuộc tính có initializer khi SQL trả `NULL`.
- `callSettersOnNulls` trên đúng factory.
- Kết quả scalar nullable và phương thức trả primitive.
- Projection toàn `NULL` với cấu hình hàng rỗng đang sử dụng.
- `LEFT JOIN` không tìm thấy đối tượng liên quan.
- Lọc bằng `false` và `0` trong SQL động.

Mock Mapper không chứng minh được hành vi đọc `NULL` từ JDBC. Hãy kiểm thử tích hợp khi cần bảo đảm các chi tiết này với driver và hệ quản trị đích.

## 16. Bài thực hành

1. Tạo bảng và ba dòng dữ liệu mẫu.
2. Đọc bằng `MemberView` dùng các kiểu bao và ghi lại sự khác biệt giữa ID `101`, `102`, `103`.
3. Tạo một POJO tương đương dùng `int age`, `boolean enabled`; quan sát thông tin bị mất.
4. Thử initializer `Integer age = 18` khi SQL trả `NULL`, so sánh cấu hình `callSettersOnNulls` phù hợp.
5. Thêm truy vấn scalar tuổi để phân biệt hợp đồng `Integer` và `int`.
6. Viết một truy vấn tổng dùng `SUM`, quyết định rõ khi nào giữ `NULL` và khi nào dùng `COALESCE`.
7. Thêm bộ lọc `Boolean enabled` và xác nhận yêu cầu `false` vẫn xuất hiện trong SQL.

Bạn hoàn thành bài khi giải thích được vì sao chọn kiểu bao mới chỉ là bước đầu: SQL, mapping và mã sử dụng cũng phải cùng bảo toàn ý nghĩa của trạng thái không có giá trị.

## 17. Các điểm cần ghi nhớ

- Kiểu nguyên thủy không biểu diễn được `null`; kiểu bao giữ được sự khác biệt giữa chưa có dữ liệu và `0` hoặc `false`.
- Giá trị mặc định trên POJO không đồng nghĩa cơ sở dữ liệu đã cung cấp giá trị đó.
- `callSettersOnNulls` điều khiển việc gán null cho kiểu có thể nhận null, không làm primitive trở thành nullable.
- Kết quả scalar primitive và thuộc tính primitive trong POJO có hành vi khác nhau khi dữ liệu là `null`.
- `COALESCE` là quyết định về hợp đồng dữ liệu, không chỉ là thủ thuật tránh lỗi.
- Tính nullable cần xét trên projection thực tế, đặc biệt với `LEFT JOIN` và phép tổng hợp.
- Kiểm thử phải có cả `NULL`, số không, boolean false và giá trị thông thường.