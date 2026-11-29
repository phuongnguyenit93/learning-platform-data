# Kết hợp ánh xạ tường minh với autoMapping có kiểm soát

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách đưa kết quả về đối tượng Java. Với một số thuộc tính, tên cột và tên Java đã có quy ước rõ ràng nên ánh xạ tự động giúp giảm khai báo lặp lại. Với những thuộc tính khác, tên khác biệt, kiểu đặc thù hoặc vai trò trong phép join khiến ánh xạ tường minh dễ hiểu hơn.

Bài học thuộc chương **resultMap**, tập trung vào cách kết hợp hai cơ chế trong cùng một hợp đồng đọc. Mục tiêu là biết chính xác thuộc tính nào được khai báo, thuộc tính nào dựa vào quy ước và phạm vi nào được phép tự động, thay vì bật autoMapping rộng rồi chỉ kiểm tra rằng truy vấn không báo lỗi.

Các nguyên tắc này áp dụng khi dùng Mapper, SqlSession, SQL động và tích hợp Spring Boot. Chúng cũng giúp kiểm thử và tối ưu truy vấn dựa trên một mô hình kết quả nhất quán.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt cấu hình toàn cục `autoMappingBehavior` với thuộc tính `autoMapping` trên từng resultMap.
- Viết resultMap có một phần ánh xạ tường minh và phần còn lại theo quy ước.
- Chỉ rõ vai trò của alias, `useColumnLabel`, `mapUnderscoreToCamelCase`.
- Giới hạn ánh xạ tự động trong kết quả join bằng prefix và cấu hình map con.
- Sử dụng cảnh báo/lỗi cột không nhận diện trong đúng phạm vi.
- Kiểm tra đủ trường cần thiết và giá trị nghiệp vụ mà cấu hình tự động chưa bảo đảm.

## 2. Hai cơ chế có thể cùng tham gia một resultMap

Một resultMap kết hợp có thể là:

```xml
<resultMap id="accountViewMap"
           type="com.example.account.AccountView"
           autoMapping="true">
    <id property="id" column="account_id" />
    <result property="accountNumber" column="legacy_code" />
</resultMap>
```

Trong ví dụ:

- `id` nhận dữ liệu từ `account_id` theo khai báo tường minh.
- `accountNumber` nhận dữ liệu từ `legacy_code` theo khai báo tường minh.
- Những cột còn lại có thể được tự động ghép với thuộc tính phù hợp theo cấu hình và quy tắc tên.

Không cần khai báo lại mọi thuộc tính bằng `<result>` mới dùng được một resultMap. Ngược lại, không phải mọi trường xuất hiện trong lớp Java đều được bảo đảm có dữ liệu chỉ vì `autoMapping="true"`.

Cách kết hợp nên có một nguyên tắc đọc được:

```text
Định danh, tên khác quy ước, kiểu đặc thù → khai báo rõ
Thuộc tính đơn giản, tên theo quy ước   → có thể tự động
Quan hệ lồng nhau                      → xác định phạm vi riêng
```

Đây là một chính sách thiết kế phù hợp với nhiều dự án, không phải quy tắc cứng rằng mọi thuộc tính đơn giản đều phải dùng tự động.

## 3. Hiểu đúng các mức cấu hình

### 3.1. autoMappingBehavior toàn cục

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `NONE` | Không áp dụng ánh xạ tự động theo chính sách toàn cục |
| `PARTIAL` | Áp dụng trong phạm vi đơn giản, không tự động rộng khắp các nested result mappings |
| `FULL` | Cho phép tự động cả trong xử lý kết quả có ánh xạ lồng nhau |

`PARTIAL` là một điểm khởi đầu thận trọng cho nhiều cấu hình có cả truy vấn phẳng và join. Điều quan trọng là phân biệt nested result mappings từ cùng ResultSet với một quan hệ lấy bằng nested select; không chỉ nhìn xem XML có chữ `association` hay không rồi suy ra toàn bộ hành vi.

### 3.2. autoMapping trên từng resultMap

```xml
<resultMap ... autoMapping="true">
```

hoặc:

```xml
<resultMap ... autoMapping="false">
```

là quyết định trực tiếp cho resultMap đó. Khi được khai báo, nó có ưu tiên so với chính sách mặc định toàn cục ở phạm vi map này.

| Chính sách toàn cục | Cấu hình trên map | Ý định của map |
| --- | --- | --- |
| `PARTIAL` | Không khai báo | Theo chính sách toàn cục và ngữ cảnh xử lý |
| `FULL` | `autoMapping="false"` | Tắt tự động cho map này |
| `NONE` | `autoMapping="true"` | Bật tự động có chủ đích cho map này |
| Bất kỳ | `autoMapping="false"` | Chỉ dựa vào cấu hình ánh xạ đã khai báo cho phần đó |

Một map cha đặt `false` không nên được hiểu là đã quyết định thay mọi map con được tham chiếu. Hãy đọc cấu hình của từng resultMap trong đồ thị kết quả.

### 3.3. Quy tắc tên là cấu hình khác

```xml
<setting name="mapUnderscoreToCamelCase" value="true" />
```

cho phép quy tắc tên như `display_name` ghép với `displayName` trong auto-mapping. Nó không tự bật auto-mapping tại nơi đã bị tắt, và không đổi tên cột vật lý trong SQL.

Tương tự, `useColumnLabel` liên quan đến việc dùng nhãn do JDBC cung cấp, bao gồm alias. Cần thống nhất cách cấu hình này với hợp đồng SQL của dự án.

## 4. Ví dụ hoàn chỉnh: tự động cho phần tên nhất quán

### 4.1. Schema và dữ liệu

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    legacy_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

```sql
INSERT INTO user_account (id, legacy_code, display_name, email, status)
VALUES (
    10,
    'ACC-010',
    'Nguyễn Minh',
    'minh.nguyen@example.test',
    'ACTIVE'
);
```

`legacy_code` là tên vật lý cũ; phía Java muốn dùng tên có nghĩa là `accountNumber`.

### 4.2. JavaBean

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String accountNumber;
    private String displayName;
    private String email;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 4.3. Mapper interface

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    AccountView findById(@Param("id") Long id);
}
```

### 4.4. Cấu hình quy ước

Fragment dưới đây thuộc cấu hình MyBatis, không đặt bên trong `<mapper>`:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

Ví dụ chọn `FAILING` để tình huống không nhận diện trong nhánh tự động trở thành lỗi rõ ràng. Cấu hình dự án thực tế cần được áp dụng có chủ đích, nhất là khi có nhiều Mapper hiện hữu.

### 4.5. Mapper XML kết hợp hai cơ chế

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountViewMap"
               type="com.example.account.AccountView"
               autoMapping="true">
        <id property="id" column="account_id" />
        <result property="accountNumber" column="legacy_code" />
    </resultMap>

    <select id="findById" resultMap="accountViewMap">
        SELECT
            ua.id AS account_id,
            ua.legacy_code,
            ua.display_name,
            ua.email,
            ua.status
        FROM user_account ua
        WHERE ua.id = #{id}
    </select>

</mapper>
```

Hợp đồng ánh xạ có thể đọc bằng bảng:

| Nhãn cột | Thuộc tính Java | Cách xử lý |
| --- | --- | --- |
| `account_id` | `id` | `<id>` tường minh |
| `legacy_code` | `accountNumber` | `<result>` tường minh |
| `display_name` | `displayName` | Tự động theo quy tắc dấu gạch dưới |
| `email` | `email` | Tự động theo tên |
| `status` | `status` | Tự động theo tên |

Khai báo tường minh công bố những quan hệ không thể suy ra chỉ từ tên, đồng thời giữ định danh đối tượng rõ ràng. Phần tự động được giới hạn vào những thuộc tính có quy ước dễ nhận biết.

## 5. Những thuộc tính đã khai báo không cần tự động lại

Khi một thuộc tính đã có ánh xạ tường minh, MyBatis sử dụng hợp đồng đó thay vì cần tự suy ra cùng thuộc tính từ tên cột khác.

Ví dụ:

```xml
<result property="accountNumber" column="legacy_code" />
```

đã chỉ rõ nguồn của `accountNumber`. Không nên đồng thời trả thêm một cột khác tên `account_number` rồi kỳ vọng auto-mapping quyết định xem giá trị nào là đúng.

Ngay cả khi cơ chế xử lý bỏ qua một ánh xạ tự động trùng thuộc tính đã khai báo, SQL vẫn đang công bố một hợp đồng khó hiểu. Một thuộc tính nên có một nguồn rõ ràng cho mỗi hình dạng kết quả.

Tương tự, `autoMappingUnknownColumnBehavior=FAILING` không phải một bộ kiểm tra rằng tuyệt đối mọi cột dư hoặc mọi đường đi ánh xạ đều bị cấm. Nó phản ứng với những tình huống được đưa đến cơ chế không nhận diện trong nhánh tự động, không thay thế việc đọc thiết kế kết quả.

## 6. Chọn phần nào cần tường minh

Một bảng quyết định thực dụng:

| Tình huống | Hướng cấu hình thường dễ hiểu |
| --- | --- |
| Tên cột và thuộc tính theo cùng quy ước, kiểu đơn giản | Có thể dùng auto-mapping |
| Tên vật lý cũ khác hẳn tên Java | `<result>` tường minh |
| Thuộc tính định danh đối tượng | `<id>` tường minh để công bố vai trò |
| Có TypeHandler riêng mang ý nghĩa nghiệp vụ | Khai báo rõ chỗ dùng TypeHandler |
| Quan hệ lồng nhau trong join | Xác định resultMap, prefix và phạm vi auto riêng |
| DTO dùng cho một hợp đồng cần liệt kê chính xác từng trường | Có thể dùng hoàn toàn tường minh |

Không có yêu cầu phải phối hợp hai cơ chế trong mọi resultMap. Với một map chỉ có ba trường, khai báo hết có thể đơn giản hơn việc tạo ngoại lệ và giải thích quy ước. Với một DTO phẳng có nhiều tên nhất quán, kết hợp có thể giữ XML gọn mà vẫn đọc được.

Tiêu chí là người bảo trì có thể chỉ ra nguồn của từng thuộc tính mà không cần thử nghiệm hoặc dựa vào suy đoán.

## 7. Vì sao cần thận trọng với kết quả join?

Một ResultSet join chứa dữ liệu dành cho nhiều đối tượng. Nếu tự động quá rộng, một cột có tên phù hợp với thuộc tính của đối tượng con có thể bị đọc vào sai phạm vi.

Ví dụ khái quát:

```sql
SELECT
    b.id,
    b.title,
    a.username
FROM blog b
JOIN author a
    ON a.id = b.author_id;
```

Nếu `AuthorView` cũng có thuộc tính `id` nhưng không được phân vùng nhãn và được auto-map trong kết quả lồng nhau, cột `id` của bài viết có thể bị xem là ứng viên cho id tác giả. Truy vấn thậm chí không cần có hai nhãn `id` trùng nhau mới xuất hiện vấn đề phạm vi này.

Một alias như `author_id` và một resultMap con rõ ràng làm quan hệ dễ hiểu hơn. Không dùng `FULL` chỉ để “tự điền hết mọi thứ” trong một đồ thị join rồi suy ra dữ liệu đã đúng.

Cần kiểm soát đồng thời:

1. Nhãn cột theo vai trò.
2. Thuộc tính định danh của từng đối tượng.
3. Map nào được tự động.
4. Prefix nào giới hạn dữ liệu thuộc về đối tượng đó.

## 8. Kiểm soát auto-mapping ở map con bằng prefix

Giả sử một mô hình đọc tài khoản có thuộc tính `DepartmentView department`. `DepartmentView` có `id`, `name`, `status` với getter/setter; mô hình ngoài có `id`, `email`, `department`.

Có thể chọn map ngoài tường minh, map con tự động trong vùng nhãn riêng:

```xml
<resultMap id="departmentMap"
           type="com.example.account.DepartmentView"
           autoMapping="true">
    <id property="id" column="id" />
</resultMap>

<resultMap id="accountWithDepartmentMap"
           type="com.example.account.AccountWithDepartmentView"
           autoMapping="false">
    <id property="id" column="account_id" />
    <result property="email" column="account_email" />

    <association property="department"
                 resultMap="departmentMap"
                 columnPrefix="dept_"
                 notNullColumn="id" />
</resultMap>
```

Một SQL tương thích, giả định schema có bảng và khóa tham chiếu tương ứng:

```sql
SELECT
    ua.id AS account_id,
    ua.email AS account_email,
    d.id AS dept_id,
    d.department_name AS dept_name,
    d.status AS dept_status
FROM user_account ua
LEFT JOIN department d
    ON d.id = ua.department_id
WHERE ua.id = ?;
```

Cách đọc:

```text
Map ngoài autoMapping=false
    account_id    → id, khai báo rõ
    account_email → email, khai báo rõ

Map con autoMapping=true, prefix dept_
    dept_id       → id, khai báo rõ trong map con
    dept_name     → name, tự động trong vùng dept_
    dept_status   → status, tự động trong vùng dept_
```

Đây là một ngoại lệ có chủ đích cho map con, không phải bật tự động trên toàn bộ đồ thị. `notNullColumn="id"` được dùng cùng prefix để nhận biết quan hệ phòng ban có hiện diện không.

Nếu cấu trúc hoặc quy tắc tên của map con không còn đơn giản, có thể chuyển `name`, `status` sang các `<result>` và đặt `autoMapping="false"`. Không cần duy trì auto-mapping bằng mọi giá chỉ vì ban đầu đã chọn nó.

## 9. Cảnh báo và lỗi cột không nhận diện

`autoMappingUnknownColumnBehavior` có các lựa chọn:

| Giá trị | Cách phản ứng trong phạm vi tự động |
| --- | --- |
| `NONE` | Không cảnh báo hoặc ném lỗi theo cơ chế này |
| `WARNING` | Ghi cảnh báo |
| `FAILING` | Ném lỗi |

Với map `AccountView` tự động một phần, thêm vào kết quả một cột không có thuộc tính nhận phù hợp có thể bị phát hiện:

```sql
SELECT
    ua.id AS account_id,
    ua.legacy_code,
    ua.display_name,
    ua.email,
    ua.status,
    'extra' AS unrecognized_marker
FROM user_account ua
WHERE ua.id = ?;
```

Nhưng cần hiểu các giới hạn:

- Map tắt auto-mapping không được cơ chế này biến thành một bộ kiểm tra tất cả cột dư.
- Cột không được SQL trả về không phải một “cột không nhận diện”.
- Thuộc tính có nhãn đúng nhưng nhận dữ liệu từ biểu thức sai vẫn có thể ánh xạ thành công.
- Phạm vi prefix và những khai báo tường minh ảnh hưởng cột nào đi vào nhánh tự động.
- Không phải mọi lỗi chuyển đổi kiểu đều được báo qua cơ chế này.

Nếu chọn `WARNING`, logging cần được cấu hình và quan sát. Nếu chọn `FAILING`, các Mapper dùng cơ chế tự động cần có hợp đồng tương thích, thay vì tắt lỗi mỗi khi một truy vấn bắt đầu báo.

## 10. Bị thiếu trường vẫn cần kiểm tra dữ liệu

Với DTO chính của bài, giả sử câu SQL vô tình bỏ `display_name`:

```sql
SELECT
    ua.id AS account_id,
    ua.legacy_code,
    ua.email,
    ua.status
FROM user_account ua
WHERE ua.id = ?;
```

Không có cột lạ nào trong bốn cột còn lại. `FAILING` không tự biết màn hình bắt buộc cần tên hiển thị, và `displayName` có thể giữ `null`.

Một kiểm thử hợp đồng cần kỳ vọng giá trị cụ thể:

```java
AccountView account = mapper.findById(10L);

assertNotNull(account);
assertEquals(Long.valueOf(10L), account.getId());
assertEquals("ACC-010", account.getAccountNumber());
assertEquals("Nguyễn Minh", account.getDisplayName());
assertEquals("minh.nguyen@example.test", account.getEmail());
assertEquals("ACTIVE", account.getStatus());
```

Các hàm assert thuộc framework kiểm thử của ứng dụng; dữ liệu đã được chuẩn bị như ví dụ.

Ca này xác nhận cả hai cơ chế:

```text
Ánh xạ tường minh đúng:
    id, accountNumber

Ánh xạ tự động đúng:
    displayName, email, status
```

Chỉ kiểm tra đối tượng khác `null` không bảo vệ được phần tự động. Chỉ kiểm tra hai thuộc tính khai báo trong XML cũng bỏ qua phần hợp đồng dựa vào quy ước.

Nếu một trường có thể `NULL` hợp lệ, nên có một ca có dữ liệu và một ca `NULL`. Kiểm tra mọi field luôn khác `null` sẽ không phù hợp với mô hình có thuộc tính tùy chọn.

## 11. Thay đổi cấu hình hoặc schema cần đánh giá những gì?

### 11.1. Đổi quy tắc dấu gạch dưới

Tắt `mapUnderscoreToCamelCase` có thể làm `display_name` không còn ghép với `displayName` trong ví dụ. Các ánh xạ tường minh vẫn thể hiện trực tiếp cặp cột–thuộc tính, nhưng phần tự động phải được xem lại.

Không sửa một Mapper bằng cách đổi quy tắc tên toàn cục mà chưa xác định những Mapper khác đang dựa vào nó.

### 11.2. Đổi alias của cột tự động

Đổi `display_name` thành `label` mà không cập nhật mô hình hay ánh xạ làm mất quy tắc ghép tên. Nếu đây là một thay đổi có chủ đích, khai báo mới cần công bố đúng quan hệ; nếu chỉ để SQL ngắn hơn, hãy giữ hợp đồng ổn định.

### 11.3. Đổi tên thuộc tính Java

Đổi `displayName` thành `name` không tự làm `display_name` biết phải ánh xạ sang `name`. Có thể sửa alias hoặc thêm `<result property="name" column="display_name" />` theo quyết định của dự án.

Các chuỗi `property`, `column` trong XML và những phần tự suy ra đều cần được xem trong lần đổi tên.

### 11.4. Thêm cột vào bảng

Nếu Mapper dùng danh sách cột tường minh, thêm một cột không được chọn không tự làm kết quả có cột mới. Nếu dùng `SELECT *`, hình dạng kết quả có thể đổi và phần auto-mapping có thể nhận thêm dữ liệu hoặc báo cột không nhận diện.

Không dùng `SELECT *` như một cách bảo đảm DTO sẽ tự “đủ trường”. Hãy chọn cột theo mục đích đọc rồi kiểm tra hợp đồng.

## 12. Quy trình chọn mức tự động cho một resultMap

Một quy trình ngắn:

1. Xác định DTO và những trường truy vấn phải cung cấp.
2. Liệt kê các nhãn cột SQL thực sự trả về.
3. Đánh dấu các định danh và trường khác quy tắc tên để khai báo tường minh.
4. Đánh giá phần còn lại có đủ đơn giản và nhất quán để tự động hay không.
5. Với quan hệ lồng nhau, đặt prefix và quyết định riêng cho từng map.
6. Chọn chính sách cảnh báo/lỗi phù hợp cho nhánh tự động.
7. Kiểm thử các giá trị của cả phần khai báo và phần tự động.

Một map tốt có thể mô tả bằng một câu dễ hiểu, chẳng hạn:

```text
“Id và mã tài khoản khai báo rõ; các trường mô tả còn lại theo snake_case.”
```

hoặc:

```text
“Map ngoài hoàn toàn tường minh; map phòng ban tự động trong prefix dept_.”
```

Nếu cần nhiều ngoại lệ khó nhớ để giải thích nguồn của từng field, chuyển thêm phần đó sang ánh xạ tường minh thường dễ bảo trì hơn.

## 13. Những cách kết hợp nên tránh

| Cách làm | Vấn đề |
| --- | --- |
| Bật `FULL` để khỏi khai báo quan hệ rõ ràng | Dễ ánh xạ nhầm phạm vi của dữ liệu join |
| Tắt auto ở map cha rồi cho rằng mọi map con cũng tắt | Bỏ sót quyết định riêng của map được tham chiếu |
| Một thuộc tính có nhiều nguồn cột cạnh tranh | Khó hiểu và khó kiểm tra hợp đồng |
| Thêm giá trị mặc định để che field chưa được điền | Không sửa được thiếu cột hoặc sai tên |
| Dùng `FAILING` như kiểm tra toàn bộ DTO | Không phát hiện mọi trường bị bỏ sót hoặc dữ liệu sai ý nghĩa |
| Chỉ kiểm tra các trường xuất hiện trong XML | Bỏ qua những trường đang dựa vào auto-mapping |
| Sửa chính sách toàn cục cho một truy vấn đơn lẻ | Có thể ảnh hưởng những Mapper không liên quan |

Kết hợp hai cơ chế nên làm hợp đồng gọn và rõ hơn. Nếu nó khiến nguồn dữ liệu trở nên khó suy ra, có thể chọn ánh xạ hoàn toàn tường minh cho phần đó.

## 14. Bài tập thực hành

### Bài tập 1: chia phần khai báo và tự động

Cho DTO có `id`, `accountNumber`, `displayName`, `email`, `status`. SQL trả `account_id`, `legacy_code`, `display_name`, `email`, `status`. Hãy viết resultMap kết hợp, chỉ rõ những thuộc tính nào dựa vào quy tắc tên và những cấu hình nào cần có.

### Bài tập 2: kiểm tra ưu tiên cấu hình

Giải thích hành vi dự kiến của từng cặp:

1. Toàn cục `NONE`, map đặt `autoMapping="true"`.
2. Toàn cục `FULL`, map đặt `autoMapping="false"`.
3. Map ngoài đặt `false`, map con được tham chiếu đặt `true` và có prefix.

Không chỉ trả lời “có” hoặc “không”; hãy xác định phạm vi nào đang được nói đến.

### Bài tập 3: cột lạ và trường thiếu

Với `FAILING`, so sánh:

- Thêm `unrecognized_marker` vào `SELECT` của map tự động.
- Bỏ `display_name` khỏi `SELECT`.

Hãy viết những kiểm tra cần thiết để phát hiện cả hai loại thay đổi theo hợp đồng truy vấn.

### Bài tập 4: map con có kiểm soát

Thiết kế `DepartmentView` có `id`, `name`, `status`. Dùng map ngoài tường minh, map con tự động trong prefix `dept_`, với `<id>` được khai báo rõ. Viết danh sách alias của SQL và dữ liệu thử có id/trạng thái khác tài khoản để phát hiện nhầm phạm vi.

## 15. Ghi nhớ

Ánh xạ tường minh công bố những quan hệ cần nói rõ; autoMapping có thể xử lý phần đơn giản theo quy ước. Hãy quyết định phạm vi cho từng resultMap và giữ alias, prefix, kiểu Java nhất quán.

Cấu hình chẩn đoán hỗ trợ phát hiện một số lỗi trong nhánh tự động. Kiểm thử giá trị của mọi trường thuộc hợp đồng đọc mới xác nhận được rằng phần tường minh và phần tự động cùng tạo ra đúng kết quả.