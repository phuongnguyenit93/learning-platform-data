# Kiểm soát hành vi tự động ánh xạ

Ánh xạ tự động giúp MyBatis điền dữ liệu vào đối tượng Java khi nhãn cột và thuộc tính có thể đối chiếu theo quy ước. Cơ chế này làm các truy vấn đơn giản gọn hơn, nhưng cũng tạo ra sự phụ thuộc giữa hình dạng SQL, thiết lập toàn cục và cấu trúc lớp Java.

Trong chương **Ánh xạ kết quả** của MYBATIS, kiểm soát tự động ánh xạ có nghĩa là xác định rõ nơi nào được phép dựa vào quy ước, nơi nào phải khai báo từng cặp cột–thuộc tính, và lỗi nào cần được phát hiện sớm. Điều này phù hợp với cách dùng MyBatis để chủ động viết SQL, đồng thời giữ quá trình chuyển kết quả JDBC về đối tượng Java nhất quán.

Bài học dùng ví dụ một DTO khách hàng, sau đó mở rộng sang kết quả join có đối tượng lồng nhau. Các đoạn cấu hình là XML MyBatis; những cài đặt toàn cục cần đặt trong phần `<settings>` của cấu hình ứng dụng đang dùng.

## 1. Tự động ánh xạ đang tự động làm việc gì?

Với SQL:

```sql
SELECT customer_id AS id, email
FROM customer;
```

và một bean có thuộc tính `id`, `email`, MyBatis có thể tìm đích gán mà không cần khai báo hai phần tử `<result>`.

Quá trình này dựa trên:

- Nhãn hoặc tên cột mà JDBC cung cấp.
- Các thuộc tính có thể nhận giá trị trên lớp đích.
- Quy tắc đối chiếu tên, gồm thiết lập bỏ dấu gạch dưới nếu được bật.
- Kiểu dữ liệu và `TypeHandler` có thể đọc giá trị phù hợp.
- Chính sách tự động ánh xạ của cấu hình và `resultMap` đang được dùng.

Nó không tự suy ra mọi quan hệ nghiệp vụ. Ví dụ `full_name` có thể tương ứng hình thức với `fullName`, nhưng không tự trở thành `displayName` nếu không có alias hoặc mapping chỉ rõ.

Cơ chế cũng không tự tạo một mô hình quan hệ từ câu join. Một bộ cột phẳng cần cấu hình phù hợp nếu muốn tạo đối tượng cha, đối tượng con hoặc collection.

## 2. Những cài đặt chính và giá trị mặc định

| Cài đặt | Vai trò | Giá trị mặc định |
|---|---|---|
| `autoMappingBehavior` | Chọn phạm vi áp dụng ánh xạ tự động | `PARTIAL` |
| `mapUnderscoreToCamelCase` | Đối chiếu tên như `credit_limit` với `creditLimit` | `false` |
| `useColumnLabel` | Dùng nhãn cột JDBC, thường là alias của truy vấn | `true` |
| `autoMappingUnknownColumnBehavior` | Xử lý cột chưa biết hoặc đích kiểu không phù hợp trong quá trình tự động ánh xạ | `NONE` |
| `callSettersOnNulls` | Có gọi setter hoặc đưa entry vào Map khi giá trị là NULL hay không | `false` |
| `returnInstanceForEmptyRow` | Có trả một đối tượng rỗng khi toàn bộ giá trị của hàng là NULL hay không | `false` |

Các cài đặt này không thay thế lẫn nhau. Bật quy tắc camelCase không làm MyBatis tự động ánh xạ ở nơi chính sách đã tắt cơ chế đó. Bật gọi setter cho NULL không sửa một tên cột đang trỏ sai thuộc tính.

Với một `resultMap` cụ thể, thuộc tính `autoMapping="true"` hoặc `autoMapping="false"` còn cho phép chỉ định hành vi cục bộ.

## 3. NONE, PARTIAL và FULL

### 3.1. NONE: không tự tìm các cặp cột–thuộc tính

```xml
<settings>
    <setting name="autoMappingBehavior" value="NONE"/>
</settings>
```

Các mapping tường minh trong `resultMap` vẫn hoạt động. Cài đặt này tắt phần tự tìm mapping, không vô hiệu hóa mọi khả năng đọc kết quả của MyBatis.

Với một bean chỉ khai báo `resultType` và không có mapping cụ thể, không nên mong các thuộc tính tự được điền khi `NONE` có hiệu lực. Tùy hình dạng kết quả và cấu hình tạo đối tượng, có thể không nhận được đối tượng có dữ liệu như kỳ vọng.

Kiểu kết quả đơn có `TypeHandler`, chẳng hạn một giá trị `Long` từ `COUNT(*)`, không nên bị đánh đồng với quá trình tự động tìm nhiều thuộc tính trên bean.

### 3.2. PARTIAL: tự động cho kết quả không có mapping lồng nhau

```xml
<settings>
    <setting name="autoMappingBehavior" value="PARTIAL"/>
</settings>
```

Đây là chế độ mặc định. Nó cho phép dùng quy ước với những kết quả không có nested result mapping, đồng thời hạn chế tự động ánh xạ khi kết quả có cấu trúc lồng nhau.

Một DTO phẳng có nhãn cột trùng thuộc tính thường là tình huống phù hợp để hiểu hành vi này. Một `resultMap` có `association` hoặc `collection` dùng nested result mapping cần được xem xét riêng, không nên suy ra hành vi từ ví dụ một bean phẳng.

### 3.3. FULL: áp dụng tự động cả với kết quả có mapping lồng nhau

```xml
<settings>
    <setting name="autoMappingBehavior" value="FULL"/>
</settings>
```

`FULL` mở rộng phạm vi tự động ánh xạ sang các kết quả lồng nhau. Điều đó cũng mở rộng khả năng một cột của đối tượng cha bị nhận vào thuộc tính cùng tên của đối tượng con nếu không gian tên cột không rõ ràng.

Không hiểu `FULL` là “độ chính xác cao nhất” hoặc một chế độ tự sửa mọi thuộc tính bị thiếu. Nó chỉ thay đổi phạm vi cho phép MyBatis tự tìm mapping.

| Chế độ | Ý nghĩa chính | Điểm cần kiểm soát |
|---|---|---|
| `NONE` | Không dựa vào việc tự tìm mapping | Phải cung cấp các mapping cần thiết |
| `PARTIAL` | Tự động ở kết quả không có nested result mapping | Không suy rộng sang cấu trúc join lồng nhau |
| `FULL` | Tự động cả ở kết quả lồng nhau | Cần tránh nhãn cột có thể khớp nhầm nhiều đối tượng |

## 4. Ví dụ một resultMap trộn mapping rõ ràng và tự động

### 4.1. Bảng thực hành

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    active BOOLEAN
);

INSERT INTO customer (
    customer_id, full_name, email, credit_limit, active
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);
```

### 4.2. Lớp Java

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerView {
    private Long id;
    private String displayName;
    private String email;
    private BigDecimal creditLimit;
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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 4.3. Cấu hình quy ước tên

```xml
<settings>
    <setting name="useColumnLabel" value="true"/>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="autoMappingBehavior" value="PARTIAL"/>
</settings>
```

`credit_limit` có thể đối chiếu với `creditLimit`. `customer_id` và `full_name` vẫn cần mapping rõ vì lớp dùng `id` và `displayName`.

### 4.4. Mapper cục bộ bật tự động ánh xạ

Interface:

```java
package example.customers;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerView findMixed(@Param("id") Long id);

    CustomerView findExplicit(@Param("id") Long id);
}
```

XML:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerMixedMap"
               type="example.customers.CustomerView"
               autoMapping="true">
        <id property="id" column="customer_id"/>
        <result property="displayName" column="full_name"/>
    </resultMap>

    <select id="findMixed" resultMap="customerMixedMap">
        SELECT customer_id, full_name, email, credit_limit, active
        FROM customer
        WHERE customer_id = #{id}
    </select>
</mapper>
```

Trong ví dụ:

| Thuộc tính | Cách được điền |
|---|---|
| `id` | Mapping tường minh từ `customer_id` |
| `displayName` | Mapping tường minh từ `full_name` |
| `email` | Tự động theo tên trùng nhau |
| `creditLimit` | Tự động theo quy tắc dấu gạch dưới |
| `active` | Tự động theo tên trùng nhau |

Các thuộc tính đã khai báo mapping tường minh không cần một mapping tự động thứ hai. Cách trộn này hữu ích khi phần lớn tên đã theo quy ước, chỉ vài trường có tên khác ý nghĩa.

## 5. Thuộc tính autoMapping cục bộ có ưu tiên riêng

Với `autoMapping="true"`, resultMap đó chủ động cho phép phần tự động ngay cả khi thiết lập toàn cục là `NONE`.

Ngược lại, `autoMapping="false"` tắt phần tự động trên resultMap đó ngay cả khi toàn cục là `FULL`.

| Toàn cục | Cục bộ trên resultMap | Hành vi tại resultMap đó |
|---|---|---|
| `NONE` | Không khai báo | Không tự động |
| `NONE` | `true` | Cho phép tự động |
| `PARTIAL` | `false` | Không tự động |
| `FULL` | `false` | Không tự động |
| Bất kỳ | Không khai báo | Dựa vào chính sách toàn cục và ngữ cảnh mapping |

Phạm vi cục bộ cần được đọc ở đúng resultMap đang áp dụng. Nếu đối tượng con dùng một resultMap riêng, hãy kiểm tra chính cấu hình của resultMap con. Không giả định một thuộc tính ở cha mô tả đầy đủ mọi ánh xạ con.

### Một resultMap chỉ nhận các cột đã khai báo

Thêm phần sau bên trong mapper của ví dụ:

```xml
<resultMap id="customerExplicitMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="displayName" column="full_name"/>
    <result property="email" column="email"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="active" column="active"/>
</resultMap>

<select id="findExplicit" resultMap="customerExplicitMap">
    SELECT customer_id, full_name, email, credit_limit, active
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Phương án này không cần `mapUnderscoreToCamelCase` để điền `creditLimit`, vì cặp `credit_limit`–`creditLimit` đã được chỉ rõ.

Nếu chỉ đổi `autoMapping` của `customerMixedMap` thành `false` nhưng vẫn giữ hai mapping ban đầu, chỉ `id` và `displayName` được khai báo để nhận dữ liệu. Những thuộc tính còn lại không tự được bổ sung chỉ vì lớp có setter.

## 6. Kiểm soát nhãn cột và quy tắc camelCase

Một nguồn nhầm lẫn thường gặp là sửa SQL và cấu hình riêng rẽ.

```sql
SELECT customer_id AS id, full_name AS display_name
FROM customer;
```

Với nhãn cột được sử dụng:

- `id` có thể khớp `id`.
- `display_name` có thể khớp `displayName` nếu bật quy tắc dấu gạch dưới.
- Một `resultMap` còn khai báo `column="full_name"` không còn mô tả đúng nhãn đã chọn.

Alias và `resultMap.column` là hai phía của cùng hợp đồng kết quả. Nếu đổi alias, cần xem lại mọi mapping sử dụng truy vấn đó.

`mapUnderscoreToCamelCase` chỉ là quy tắc đối chiếu tên. Nó không:

- Bật tự động ánh xạ khi nơi đó đã tắt.
- Đổi `full_name` thành một tên nghiệp vụ bất kỳ.
- Chuyển mọi khóa `Map` thành camelCase.
- Tạo cấu trúc đối tượng con từ một tên cột có dấu gạch dưới.
- Sửa một kiểu dữ liệu không có cách chuyển đổi phù hợp.

Tên thuộc tính Java cần chính xác theo mô hình. Một lớp không có đường gán thích hợp hoặc một constructor cần mapping riêng vẫn phải được thiết kế theo cơ chế tương ứng.

## 7. Phát hiện cột chưa biết: NONE, WARNING và FAILING

Thiết lập `autoMappingUnknownColumnBehavior` tác động khi MyBatis đang xét tự động ánh xạ và gặp cột không tìm được đích phù hợp, hoặc trường hợp không có cách xử lý kiểu thích hợp cho đích đó.

```xml
<settings>
    <setting name="autoMappingUnknownColumnBehavior" value="WARNING"/>
</settings>
```

Các lựa chọn:

| Giá trị | Hành vi |
|---|---|
| `NONE` | Không có hành động bổ sung theo cơ chế phát hiện cột chưa biết |
| `WARNING` | Ghi cảnh báo |
| `FAILING` | Ném ngoại lệ |

`NONE` ở đây là giá trị của **chính sách cột chưa biết**, khác với `NONE` của **phạm vi tự động ánh xạ**. Tên giống nhau nhưng vai trò khác nhau.

### Ví dụ cột thừa trong kết quả

Giữ `customerMixedMap` với `autoMapping="true"`, rồi chọn thêm:

```sql
SELECT
    customer_id,
    full_name,
    email,
    credit_limit,
    active,
    'migration-v2' AS migration_tag
FROM customer
WHERE customer_id = ?;
```

Lớp `CustomerView` không có thuộc tính tương ứng `migration_tag` hoặc `migrationTag`.

- Với `NONE`, cột này không được điền và không có cảnh báo từ chính sách đó.
- Với `WARNING`, có thể quan sát cảnh báo nếu cấu hình logging cho phép hiển thị.
- Với `FAILING`, quá trình ánh xạ thất bại thay vì âm thầm bỏ qua.

Nếu dùng `WARNING`, cần bảo đảm logger liên quan thực sự hiển thị mức cảnh báo. Một thiết lập có khả năng ghi log nhưng log bị lọc vẫn không cung cấp tín hiệu mà người vận hành mong muốn.

### Chính sách này không kiểm tra mọi loại thiếu dữ liệu

Nó không phải một bộ kiểm tra schema tổng quát. Cần phân biệt:

| Tình huống | Có thể trông cậy chính sách cột chưa biết không? |
|---|---|
| SQL trả một cột không tìm được đích trong quá trình tự động ánh xạ | Đây là trường hợp chính sách có thể phát hiện |
| DTO có một thuộc tính nhưng SQL không chọn cột nào cho nó | Không tự bảo đảm phát hiện |
| `autoMapping="false"` và truy vấn có thêm một cột không được khai báo | Không có bước tự động tương ứng để chính sách này kiểm tra |
| Alias thay đổi làm một mapping tường minh không còn đúng | Không thay thế việc xác minh hợp đồng mapping |
| Kết quả là Map nhận các khóa linh hoạt | Không tạo ra hợp đồng thuộc tính cố định như một bean |
| Giá trị thực tế lỗi chuyển đổi kiểu | Còn phụ thuộc lỗi đọc dữ liệu và TypeHandler, không chỉ chính sách cột chưa biết |

Bật `FAILING` không chứng minh rằng mọi thuộc tính bắt buộc đã được điền. Vẫn cần xác minh các giá trị mà nghiệp vụ thực sự sử dụng.

## 8. Vì sao FULL dễ gây nhầm trong kết quả join?

Giả sử có hai lớp:

```text
PostView:   id, title, author
AuthorView: id, name
```

Một truy vấn chọn:

```sql
SELECT
    p.id AS id,
    p.title AS title,
    a.id AS author_id,
    a.name AS author_name
FROM post p
LEFT JOIN author a ON a.id = p.author_id;
```

Mapping chưa đầy đủ:

```xml
<resultMap id="postLooseMap" type="example.posts.PostView">
    <id property="id" column="id"/>
    <result property="title" column="title"/>

    <association property="author"
                 javaType="example.posts.AuthorView">
        <result property="name" column="author_name"/>
    </association>
</resultMap>
```

`AuthorView` có thuộc tính `id` nhưng chưa có mapping tường minh cho `author_id`. Với chế độ `FULL`, cột kết quả có nhãn `id` của bài viết có thể được tự động điền vào `author.id` vì tên thuộc tính khớp.

Ví dụ bài viết có ID `20`, tác giả có ID `7`, đối tượng có thể nhận nhầm:

```text
post.id        = 20
post.author.id = 20  // Giá trị thuộc bài viết đã đi vào tác giả.
```

Đây là lỗi nguy hiểm vì kiểu dữ liệu vẫn hợp lệ. Không có một lỗi chuyển số sang chuỗi để buộc chương trình dừng.

Nếu bật chính sách cột chưa biết nghiêm ngặt, `FULL` còn có thể sinh cảnh báo hoặc lỗi ở các cột không thuộc đối tượng đang được xét. Cần đọc các tín hiệu trong ngữ cảnh mapping lồng nhau, thay vì coi mọi cột của một hàng join đều phải đi vào mọi lớp.

## 9. Làm rõ join bằng alias, prefix và mapping tường minh

Có thể đặt nhãn riêng cho từng phía:

```sql
SELECT
    p.id AS post_id,
    p.title AS post_title,
    a.id AS author_id,
    a.name AS author_name
FROM post p
LEFT JOIN author a ON a.id = p.author_id;
```

Cấu hình phần tác giả:

```xml
<resultMap id="authorMap"
           type="example.posts.AuthorView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
</resultMap>
```

Cấu hình bài viết:

```xml
<resultMap id="postMap"
           type="example.posts.PostView"
           autoMapping="false">
    <id property="id" column="post_id"/>
    <result property="title" column="post_title"/>

    <association property="author"
                 resultMap="authorMap"
                 columnPrefix="author_"
                 notNullColumn="id"/>
</resultMap>
```

Trong `authorMap`, các tên `id`, `name` được sử dụng với prefix `author_`, nên tương ứng các nhãn `author_id`, `author_name` của truy vấn này. `notNullColumn="id"` cũng được xét với prefix, giúp thể hiện điều kiện tồn tại của phía tác giả theo cột `author_id`.

Cách này làm rõ ba việc:

- Bài viết nhận giá trị từ các cột `post_...` đã chỉ định.
- Tác giả nhận giá trị trong không gian cột `author_...`.
- Không dựa vào việc tự động tìm các thuộc tính còn thiếu ở cả hai resultMap.

`columnPrefix` giúp tái sử dụng một cấu hình con khi nhiều truy vấn đặt prefix khác nhau. Nó không thay thế alias trong SQL: các nhãn cột thực tế vẫn phải khớp với prefix và tên cột đã khai báo.

Các lớp `PostView` và `AuthorView` trong phần này là mô hình minh họa cho cấu trúc join; khi triển khai cần khai báo bean có các thuộc tính và đường gán tương ứng. Điểm cần kiểm soát là nguồn của từng thuộc tính, đặc biệt các tên phổ biến như `id`, `name`, `status`.

## 10. NULL và hàng rỗng là hai lớp hành vi khác

### 10.1. callSettersOnNulls không quyết định cột nào khớp

Nếu `email` đã khớp đúng thuộc tính nhưng giá trị SQL là NULL:

- Với cấu hình thông thường, setter không nhất thiết được gọi với `null`.
- Nếu bean có một giá trị khởi tạo riêng, giá trị đó có thể vẫn còn.
- Khi bật `callSettersOnNulls`, MyBatis có thể gọi setter cho giá trị NULL ở thuộc tính có kiểu tham chiếu; không thể gán NULL cho primitive.

Với map, thiết lập này còn liên quan đến việc entry có giá trị `null` có được thêm vào hay không.

Không dùng một giá trị khởi tạo Java để kết luận SQL đã trả giá trị đó. Ví dụ `active = false` trong đối tượng không tự chứng minh cột SQL là `FALSE` nếu thuộc tính chưa được gán.

### 10.2. returnInstanceForEmptyRow không tạo dữ liệu bị thiếu

Khi mọi cột của một hàng đều là NULL, cấu hình mặc định có thể khiến MyBatis không trả một đối tượng rỗng cho hàng đó. `returnInstanceForEmptyRow` điều khiển hành vi liên quan.

Bật nó không làm một cột chưa chọn xuất hiện trong kết quả, không sửa một mapping sai và không chứng minh rằng một đối tượng con của left join thật sự tồn tại.

Với quan hệ tùy chọn, hãy thiết kế rõ cột định danh phía con, các alias, mapping và điều kiện như `notNullColumn` khi cần. Đừng thay toàn bộ logic tồn tại của quan hệ bằng một thiết lập tạo đối tượng rỗng toàn cục.

## 11. Chọn phạm vi quy ước có chủ đích

Có thể dựa vào các nguyên tắc sau khi thiết kế mapper:

| Loại truy vấn | Cách giữ hợp đồng rõ ràng |
|---|---|
| Một bean phẳng, tên cột thống nhất | `resultType` với alias hoặc quy ước đặt tên đã xác định |
| Một vài tên khác quy ước | Mapping tường minh cho các tên khác, phần còn lại tự động theo chính sách được chọn |
| DTO có hợp đồng cần giới hạn chặt | `resultMap autoMapping="false"` với danh sách mapping rõ ràng |
| Join tạo nhiều đối tượng lồng nhau | Alias không mơ hồ, prefix khi thích hợp, mapping định danh và thuộc tính đầy đủ |
| Cần phát hiện cột phát sinh ngoài ý muốn | Dùng chính sách cột chưa biết ở nơi có tự động ánh xạ và hiểu giới hạn của nó |

Không chuyển sang `FULL` chỉ vì một trường lồng nhau chưa được điền. Trước hết cần xác định cột nguồn, nhãn kết quả, resultMap con và thuộc tính đích. Một mapping còn thiếu thường nên được làm rõ tại chính quan hệ đó.

Cũng không cần tắt tự động trên toàn ứng dụng chỉ vì một truy vấn join phức tạp. Cấu hình cục bộ cho phép giới hạn chính sách tại nơi cần, miễn là phạm vi này được ghi nhận và kiểm chứng nhất quán.

Dù chọn cách nào, nên liệt kê cột cần thiết thay vì dùng `SELECT *` trong các hợp đồng ổn định. Thêm một cột vào bảng có thể vô tình làm thay đổi kết quả tự động nếu lớp Java cũng có thuộc tính trùng tên.

## 12. Xác minh hành vi tại điểm gọi mapper

Đoạn mã sau dùng mapper khách hàng của ví dụ, với `SqlSessionFactory sqlSessionFactory` đã cấu hình:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerView mixed = mapper.findMixed(101L);
    CustomerView explicit = mapper.findExplicit(101L);

    System.out.println(mixed.getCreditLimit());
    System.out.println(explicit.getCreditLimit());
}
```

Với các cấu hình đã trình bày và dữ liệu mẫu, cả hai đều nhận được hạn mức. Nhưng nguồn bảo đảm khác nhau:

```text
mixed.creditLimit
    → phụ thuộc phần tự động và quy tắc credit_limit → creditLimit

explicit.creditLimit
    → phụ thuộc cặp column="credit_limit", property="creditLimit"
```

Nếu tắt quy tắc camelCase, mapping tường minh vẫn mô tả đúng quan hệ tên. Với mapping trộn, kết quả của phần tự động có thể thay đổi hoặc phát sinh cảnh báo/lỗi theo chính sách cột chưa biết.

Không chỉ kiểm tra rằng phương thức trả một đối tượng khác NULL. Cần quan sát từng trường bắt buộc, định danh của đối tượng con và trường hợp không có quan hệ để phát hiện các lỗi ánh xạ vẫn tạo ra đối tượng trông hợp lệ.

## 13. Bài tập thực hành

Thực hiện các thay đổi cấu hình trong từng lượt thực hành riêng để biết rõ yếu tố nào tạo ra hành vi:

1. Đọc `CustomerView` bằng mapping trộn và mapping tường minh; đối chiếu năm thuộc tính.
2. Tắt `mapUnderscoreToCamelCase` và quan sát `creditLimit` ở hai phương án.
3. Đặt toàn cục là `NONE`, giữ `autoMapping="true"` ở mapping trộn, rồi giải thích vì sao cấu hình cục bộ vẫn có tác dụng.
4. Đổi mapping trộn sang `autoMapping="false"` nhưng chưa thêm các phần tử còn thiếu; xác định thuộc tính nào không còn được điền.
5. Thêm cột `migration_tag` trong kết quả và quan sát khác biệt giữa chính sách `NONE`, `WARNING`, `FAILING` khi tự động ánh xạ đang chạy.
6. Phân tích ví dụ bài viết–tác giả: chỉ ra cột `id` có thể đi nhầm vào đâu khi dùng `FULL`, rồi đối chiếu phương án có prefix.
7. Thử dữ liệu có cột NULL và phân biệt lỗi tên mapping với chính sách gọi setter cho NULL.

Một cấu hình tự động ánh xạ có thể kiểm soát được khi người đọc chỉ ra được phạm vi tự động, quy tắc tên, chính sách cột chưa biết và các mapping cục bộ có ưu tiên. Khi có join hoặc thay đổi schema, cần đối chiếu lại hợp đồng này với SQL và mô hình Java đang thực sự được sử dụng.