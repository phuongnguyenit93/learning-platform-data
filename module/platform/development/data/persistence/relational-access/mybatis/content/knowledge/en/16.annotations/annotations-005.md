# Tái sử dụng ánh xạ qua @ResultMap

Khi nhiều phương thức Mapper trả về cùng một kiểu đối tượng, phần SQL của chúng có thể khác nhau nhưng quy tắc ánh xạ thường giống nhau. Chẳng hạn tìm tài khoản theo ID, tìm theo email và lấy danh sách tài khoản đang hoạt động đều cần chuyển các cột `account_id`, `account_email`, `display_name` thành các thuộc tính Java tương ứng.

Nếu sao chép `@Results` lên từng phương thức, một thay đổi như đổi alias cột hoặc thêm TypeHandler phải được cập nhật ở nhiều nơi. `@ResultMap` giúp phương thức tham chiếu một result map đã có tên, qua đó dùng chung hợp đồng ánh xạ thay vì lặp lại định nghĩa.

Bài học tập trung vào tên result map, phạm vi namespace, điều kiện để tái sử dụng an toàn, và cách kết hợp SQL bằng annotation với ánh xạ định nghĩa trong XML.

## 1. Phân biệt @Results, @Result và @ResultMap

| Thành phần | Vai trò |
| --- | --- |
| `@Result` | Mô tả một quy tắc ánh xạ, chẳng hạn từ cột `account_id` sang thuộc tính `id` |
| `@Results` | Gom các quy tắc và có thể đặt tên cho result map bằng thuộc tính `id` |
| `@ResultMap` | Tham chiếu result map đã được định nghĩa để dùng cho statement hiện tại |

Ví dụ ý tưởng:

```java
@Results(id = "accountViewMap", value = {
    @Result(column = "account_id", property = "id", id = true),
    @Result(column = "display_name", property = "displayName")
})
```

định nghĩa một map có tên. Một phương thức khác dùng:

```java
@ResultMap("accountViewMap")
```

để tham chiếu map đó.

Tên `accountViewMap` là ID của cấu hình ánh xạ, không phải tên bảng, không phải tên thuộc tính Java và cũng không nhất thiết trùng tên phương thức Mapper.

```mermaid
flowchart LR
    A[SELECT theo ID] --> M[accountViewMap]
    B[SELECT theo email] --> M
    C[SELECT danh sách] --> M
    M --> D[AccountView hoặc List AccountView]
```

MyBatis dùng cùng một quy tắc cho từng hàng. Kiểu chứa kết quả như một object hay một `List` được xác định từ chữ ký phương thức và cách thực thi, không làm thay đổi tên map được tái sử dụng.

## 2. Mô hình ví dụ

Giả sử bảng có các cột:

```sql
CREATE TABLE app_account (
    id           BIGINT PRIMARY KEY,
    email        VARCHAR(320) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    enabled      BOOLEAN NOT NULL
);
```

Cú pháp `BOOLEAN` phù hợp với nhiều hệ quản trị nhưng không phải mọi dialect đều giống nhau. Khi triển khai, chọn kiểu cột và driver tương thích với hệ quản trị đang dùng.

Đối tượng đọc là một JavaBean:

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private Boolean enabled;

    public AccountView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }
}
```

Việc dùng wrapper `Long` và `Boolean` giúp biểu diễn trạng thái chưa được gán khi kết quả ánh xạ thiếu dữ liệu. Điều đó không thay thế kiểm thử; một object có thuộc tính `null` ngoài dự kiến vẫn có thể được trả về nếu cấu hình hoặc SQL không còn phù hợp.

## 3. Định nghĩa một map có tên và dùng lại

Ví dụ sử dụng Java 17 text block để SQL dễ đọc:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface AccountMapper {

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE id = #{id}
        """)
    @Results(id = "accountViewMap", value = {
        @Result(id = true, column = "account_id",
                property = "id", javaType = Long.class),
        @Result(column = "account_email",
                property = "email", javaType = String.class),
        @Result(column = "display_name",
                property = "displayName", javaType = String.class),
        @Result(column = "enabled",
                property = "enabled", javaType = Boolean.class)
    })
    AccountView findById(@Param("id") Long id);

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE email = #{email}
        """)
    @ResultMap("accountViewMap")
    List<AccountView> findByEmail(@Param("email") String email);

    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        WHERE enabled = #{enabled}
        ORDER BY id
        """)
    @ResultMap("accountViewMap")
    List<AccountView> findByEnabled(@Param("enabled") boolean enabled);
}
```

`findById` vừa khai báo SQL vừa định nghĩa map có tên. Hai phương thức còn lại chỉ khai báo SQL và tham chiếu `accountViewMap`.

Ví dụ để `findByEmail` trả về danh sách vì DDL chưa đặt ràng buộc duy nhất cho email. Nếu nghiệp vụ yêu cầu email duy nhất, hãy có ràng buộc phù hợp ở cơ sở dữ liệu; khi đó có thể thiết kế phương thức trả một object hoặc `Optional<AccountView>`. Một phương thức trả một object không có nghĩa MyBatis tự lấy tùy ý hàng đầu nếu SQL trả nhiều hàng; trong cách đọc một kết quả thông thường, nhiều hàng có thể dẫn đến `TooManyResultsException`.

Các phương thức Mapper phải được đăng ký trước khi gọi. Với MyBatis thuần, có thể đăng ký interface bằng cấu hình hoặc `Configuration.addMapper`. Trong MyBatis-Spring Boot, dùng cơ chế quét mapper phù hợp với dự án.

### Ý nghĩa của id = true

`@Result(id = true, ...)` đánh dấu trường định danh trong result map. Thông tin định danh đặc biệt quan trọng cho các cấu trúc nested result mapping, nơi MyBatis cần nhận biết các object khi nhiều hàng JOIN có thể liên quan đến cùng một cha hoặc con.

Nó không tạo khóa chính cho bảng, không tạo ràng buộc `UNIQUE` và không tự biến mọi danh sách phẳng thành tập hợp không trùng. Nếu một SELECT phẳng trả ba hàng giống nhau, chỉ thêm `id = true` không phải một chiến lược tổng quát để khử trùng kết quả.

## 4. Namespace quyết định tên đầy đủ của result map

Với interface:

```text
com.example.account.AccountMapper
```

map được định nghĩa bằng `@Results(id = "accountViewMap", ...)` có định danh đầy đủ:

```text
com.example.account.AccountMapper.accountViewMap
```

Trong cùng mapper, cách viết ngắn thường đủ:

```java
@ResultMap("accountViewMap")
```

Khi tham chiếu từ một mapper khác, hãy dùng định danh đầy đủ:

```java
package com.example.report;

import java.util.List;
import com.example.account.AccountView;
import org.apache.ibatis.annotations.ResultMap;
import org.apache.ibatis.annotations.Select;

public interface AccountReportMapper {
    @Select("""
        SELECT id AS account_id,
               email AS account_email,
               display_name,
               enabled
        FROM app_account
        ORDER BY id
        """)
    @ResultMap("com.example.account.AccountMapper.accountViewMap")
    List<AccountView> findAllAccounts();
}
```

Các điều kiện để tham chiếu này hoạt động:

1. Mapper sở hữu map được đăng ký trong cấu hình MyBatis.
2. Mapper sử dụng map nằm trong cùng một `Configuration` hoặc `SqlSessionFactory` chứa định nghĩa đó.
3. ID đầy đủ đúng chính tả và đúng namespace.
4. SQL của mapper sử dụng map trả về bộ cột phù hợp.

Nếu ứng dụng có nhiều DataSource và nhiều `SqlSessionFactory`, việc map tồn tại ở factory A không làm nó tự xuất hiện ở factory B. Cần cấu hình và đăng ký đúng trong từng phạm vi sử dụng.

Không nên dựa vào thứ tự khai báo phương thức trong file Java như một cơ chế bảo đảm thứ tự tải metadata. Hãy bảo đảm toàn bộ mapper và tài nguyên cần thiết được đăng ký; kiểm thử việc khởi tạo cấu hình và thực thi các statement tham chiếu map.

### Hai mapper có thể có cùng ID ngắn

Hai map sau là hai định nghĩa khác nhau:

```text
com.example.account.AccountMapper.summaryMap
com.example.admin.AdminAccountMapper.summaryMap
```

Cách viết đầy đủ loại bỏ sự mơ hồ giữa các namespace. Khi map được dùng rộng rãi, tên có ý nghĩa và tham chiếu đầy đủ giúp người đọc xác định ngay nguồn định nghĩa.

Trong cùng namespace, không khai báo hai map khác nhau với cùng ID. Thay vì trông chờ một định nghĩa ghi đè định nghĩa kia, hãy đặt tên phân biệt theo hình dạng dữ liệu.

## 5. Tái sử dụng map là tái sử dụng hợp đồng cột

Một result map không chỉ nói rằng “kết quả là AccountView”. Nó còn quy định cột nào cung cấp dữ liệu cho thuộc tính nào, cùng các chi tiết như Java type, JDBC type hoặc TypeHandler khi có.

Với map đang dùng, các nhãn cột cần thiết là:

```text
account_id
account_email
display_name
enabled
```

Hai SELECT có thể truy vấn bảng hoặc view khác nhau, có bộ lọc khác nhau và thứ tự khác nhau, miễn là cung cấp bộ cột có ý nghĩa tương thích.

Ví dụ sau không giữ cùng hợp đồng:

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE enabled = #{enabled}
    """)
@ResultMap("accountViewMap")
List<AccountView> findEnabledBroken(@Param("enabled") boolean enabled);
```

Nó vừa thiếu alias `account_id`, `account_email`, vừa thiếu hai cột còn lại. Tùy cấu hình và kiểu mapping, một số thuộc tính có thể nhận giá trị mặc định hoặc `null`; không nên trông đợi MyBatis luôn phát hiện thiếu cột bằng một lỗi rõ ràng.

### Tránh SELECT * cho hợp đồng dùng chung

`SELECT *` khiến hợp đồng phụ thuộc vào tên cột hiện có trong bảng. Với JOIN, nhiều bảng còn có thể chứa cùng tên `id`, `name` hoặc `enabled`.

Hãy chọn cột rõ ràng và đặt alias nhất quán:

```sql
SELECT a.id AS account_id,
       a.email AS account_email,
       a.display_name AS display_name,
       a.enabled AS enabled
FROM app_account a
```

Nếu đổi alias từ `account_email` thành `email_address`, mọi statement sử dụng map cũ đều cần được xem xét. Việc chỉ sửa map để phục vụ một SELECT có thể vô tình làm các SELECT khác mất dữ liệu.

## 6. Cùng kiểu Java chưa chắc nên dùng cùng result map

Giả sử một màn hình chỉ cần ID và tên hiển thị, còn một màn hình khác cần email và trạng thái. Có hai lựa chọn rõ ràng:

- Cùng trả bộ cột đầy đủ và dùng một map chung nếu chi phí và hợp đồng đó phù hợp.
- Dùng projection riêng với map riêng nếu các hình dạng dữ liệu khác nhau có ý nghĩa độc lập.

Ví dụ một projection tóm tắt:

```java
package com.example.account;

public class AccountSummary {
    private Long id;
    private String displayName;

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
}
```

Và phương thức tương ứng:

```java
@Select("""
    SELECT id AS account_id, display_name
    FROM app_account
    WHERE enabled = #{enabled}
    ORDER BY id
    """)
@Results(id = "accountSummaryMap", value = {
    @Result(id = true, column = "account_id", property = "id"),
    @Result(column = "display_name", property = "displayName")
})
List<AccountSummary> findSummaries(@Param("enabled") boolean enabled);
```

Không gắn `accountViewMap` vào phương thức trả `AccountSummary` chỉ vì hai kiểu cùng có thuộc tính `id`. Result map có kiểu đích được xác định từ nơi định nghĩa; chữ ký phương thức sử dụng lại không tự chuyển kiểu đích đó thành một DTO mới.

Tương tự, một truy vấn `COUNT(*)` trả số không nên dùng result map dành cho `AccountView`:

```java
@Select("SELECT COUNT(*) FROM app_account WHERE enabled = #{enabled}")
long countByEnabled(@Param("enabled") boolean enabled);
```

## 7. @ResultMap không gộp các map thành một object

Thuộc tính `value` của `@ResultMap` có kiểu mảng, nên Java cho phép cú pháp:

```java
@ResultMap({"firstMap", "secondMap"})
```

Không diễn giải đây là yêu cầu “lấy thuộc tính của firstMap cộng với thuộc tính của secondMap để tạo một object”. Danh sách result map được sử dụng trong cơ chế xử lý kết quả của statement, đặc biệt các tình huống có nhiều result set; nó không phải cú pháp kế thừa hoặc trộn các quy tắc ánh xạ cho một hàng.

Nếu muốn định nghĩa một map đầy đủ dựa trên một map nền, Mapper XML có cơ chế `extends`. `@Results` không có thuộc tính `extends` tương đương để khai báo kế thừa theo cùng cách đó.

Cũng không nên gắn đồng thời `@Results` và `@ResultMap` lên một phương thức rồi kỳ vọng MyBatis tự dùng map tham chiếu và bổ sung các dòng `@Result` tại chỗ. Hãy chọn một định nghĩa hoàn chỉnh để dùng, hoặc khai báo map mở rộng trong XML và tham chiếu map đó.

## 8. Dùng @ResultMap để tham chiếu ánh xạ XML

SQL có thể nằm trên annotation trong khi result map nằm trong XML. Cách này hữu ích khi muốn có `autoMapping="false"`, kế thừa map hoặc quản lý cấu trúc lồng nhau rõ ràng trong một tài nguyên ánh xạ.

Giả sử XML có namespace trùng với interface `AccountMapper`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountBaseXmlMap"
               type="com.example.account.AccountView"
               autoMapping="false">
        <id column="account_id" property="id"/>
        <result column="account_email" property="email"/>
        <result column="display_name" property="displayName"/>
        <result column="enabled" property="enabled"/>
    </resultMap>

</mapper>
```

Phương thức Java tham chiếu:

```java
@Select("""
    SELECT id AS account_id,
           email AS account_email,
           display_name,
           enabled
    FROM app_account
    WHERE id = #{id}
    """)
@ResultMap("accountBaseXmlMap")
AccountView findByIdUsingXmlMap(@Param("id") Long id);
```

Nếu XML dùng namespace khác, tham chiếu bằng tên đầy đủ của namespace đó cộng ID map.

### Đảm bảo tài nguyên XML được tải

Có thể đặt tài nguyên tại đường dẫn classpath tương ứng với mapper, chẳng hạn:

```text
com/example/account/AccountMapper.xml
```

Khi mapper interface được đăng ký, MyBatis có cơ chế tìm XML cùng vị trí tên tương ứng. Dự án cũng có thể tải XML qua cấu hình mapper resource hoặc `mapper-locations` của tích hợp Spring Boot.

Điều cần kiểm tra là tài nguyên thật sự nằm trong classpath của ứng dụng đóng gói và được factory đang sử dụng tải vào. Một file XML có mặt trong thư mục mã nguồn nhưng bị bỏ khỏi resources khi build vẫn không cung cấp result map lúc chạy.

Không định nghĩa lại cùng `accountBaseXmlMap` bằng `@Results` trong namespace đó. Cũng không khai báo lại cùng statement ID ở cả XML và annotation. Tách SQL annotation với result map XML là một lựa chọn hợp lệ; khai báo trùng một ID là một vấn đề cấu hình khác.

### Giới hạn của autoMapping trong @Results

`@Results` không có thuộc tính `autoMapping` như phần tử `<resultMap>` trong XML. Các thuộc tính chưa ánh xạ tường minh vẫn có thể chịu ảnh hưởng của cấu hình auto-mapping chung và cách xử lý nested mapping.

Nếu yêu cầu là chỉ ánh xạ đúng những trường đã khai báo, result map XML với `autoMapping="false"` thể hiện hợp đồng đó rõ ràng hơn. Không mặc định cho rằng việc liệt kê một số `@Result` đã tắt mọi hình thức auto-mapping.

## 9. Kế thừa ánh xạ trong XML rồi tham chiếu từ annotation

Ví dụ muốn map nền chỉ chứa ID và tên hiển thị, còn map đầy đủ bổ sung email và trạng thái:

```xml
<resultMap id="accountIdentityMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id column="account_id" property="id"/>
    <result column="display_name" property="displayName"/>
</resultMap>

<resultMap id="accountFullXmlMap"
           type="com.example.account.AccountView"
           extends="accountIdentityMap"
           autoMapping="false">
    <result column="account_email" property="email"/>
    <result column="enabled" property="enabled"/>
</resultMap>
```

Phương thức cần đầy đủ dữ liệu dùng:

```java
@ResultMap("accountFullXmlMap")
```

Đây là kế thừa cấu hình mapping, không phải cơ chế tự chọn SQL hoặc tự lấy thêm cột. Statement tham chiếu `accountFullXmlMap` vẫn phải trả những cột cần thiết.

Không nên dùng map nền với kiểu đầy đủ rồi công khai các object thiếu nhiều trường nếu ứng dụng coi các trường đó là bắt buộc. Một projection riêng vẫn là lựa chọn tốt hơn khi tập thuộc tính tối thiểu có ý nghĩa độc lập trong API.

## 10. Tái sử dụng TypeHandler và ánh xạ lồng nhau

Result map có thể chứa nhiều hành vi hơn một phép đổi tên cột:

- Chọn Java type hoặc JDBC type.
- Dùng một TypeHandler riêng để chuyển giá trị enum, JSON hoặc kiểu đặc thù.
- Dùng association hoặc collection để lấy đối tượng con.
- Dùng nested select và cấu hình fetch phù hợp.
- Với định nghĩa XML, mô tả constructor hoặc các cấu trúc lồng nhau phức tạp.

Khi tham chiếu map, phương thức sử dụng lại toàn bộ cấu hình có trong map đó. Đây là lợi ích về tính nhất quán, đồng thời là một dạng phụ thuộc cần hiểu rõ.

### TypeHandler dùng chung phải giữ cùng ý nghĩa dữ liệu

Giả sử `status` được chuyển qua một TypeHandler dành cho mã `A` và `L`. Một truy vấn khác trả chuỗi `ACTIVE` hoặc `LOCKED` dưới cùng alias `status` không tự trở nên tương thích. Alias giống nhau chưa đủ; miền giá trị và cách giải mã cũng phải đúng với handler.

Thay đổi TypeHandler trong một map dùng chung có thể thay đổi hành vi của mọi phương thức tham chiếu map. Kiểm thử phải bao phủ các nguồn SQL khác nhau, nhất là khi chúng đọc từ bảng, view hoặc biểu thức tính toán không giống nhau.

### Nested select có thể mang theo chi phí N+1

Nếu map chứa một association được tải bằng nested select, một phương thức lấy danh sách sử dụng map đó có thể phát sinh thêm truy vấn cho từng hàng cha. Một map vốn thuận tiện cho `findById` chưa chắc phù hợp cho `findAll`.

Trước khi tái sử dụng map có quan hệ lồng nhau, cần xác định:

1. Có bao nhiêu statement thực thi khi đọc một cha và khi đọc nhiều cha?
2. Association được tải ngay hay tải trì hoãn?
3. Dữ liệu con đã sẵn sàng trong phạm vi session và giao dịch nào?
4. Với JOIN, khóa định danh và alias có phân biệt rõ cha, con không?

Có thể tách map phẳng và map chi tiết thay vì buộc mọi điểm đọc dữ liệu dùng cùng một graph object. Tên như `accountFlatMap` và `accountDetailMap` giúp người đọc nhận ra sự khác biệt về dữ liệu và chi phí.

## 11. @ResultMap không tái sử dụng SQL và không bật cache

Hai hiểu nhầm thường gặp:

### SQL vẫn phải được quản lý riêng

`@ResultMap` dùng lại quy tắc chuyển ResultSet thành object. Nó không tái sử dụng danh sách cột, JOIN hay `WHERE`.

Ví dụ ba phương thức cùng dùng `accountViewMap` vẫn đang chứa ba câu SQL riêng. Khi đổi alias, cần sửa các SELECT tương ứng. Nếu danh sách cột hoặc các đoạn SQL cần dùng chung đáng kể, có thể cân nhắc XML với SQL fragment hoặc SQL provider thích hợp.

Không nhầm result map với một prepared query đã được lưu sẵn. Nó là metadata ánh xạ kết quả, không phải bộ giá trị kết quả của một lần truy vấn.

### Cache vẫn phụ thuộc cấu hình và statement

Hai phương thức dùng cùng result map không vì vậy mà chia sẻ cùng một kết quả cache. MyBatis còn xét statement, SQL, tham số và phạm vi cache tương ứng.

`@ResultMap` không tự bật second-level cache, không bảo đảm hai lời gọi trả cùng tham chiếu object và không làm object trở thành bất biến. Nếu ứng dụng dùng cache, cần đánh giá riêng vòng đời dữ liệu và khả năng bên gọi sửa object trả về.

## 12. Chẩn đoán lỗi khi tham chiếu map

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy result map | Sai ID, namespace hoặc tài nguyên chưa tải | Kiểm tra định danh đầy đủ và cấu hình factory |
| Map hoạt động trong mapper này nhưng không ở mapper khác | Dùng tên ngắn sai phạm vi hoặc hai factory khác nhau | Dùng tên đầy đủ và xác nhận cùng Configuration |
| Một số thuộc tính là null | Alias thiếu, cột không được chọn hoặc tên thuộc tính sai | Đối chiếu SQL với từng dòng mapping |
| Lỗi khi gán thuộc tính | Kiểu Java hoặc cách ghi thuộc tính không phù hợp | Kiểm tra getter, setter, constructor và TypeHandler |
| Lỗi trùng định nghĩa | Cùng ID trong annotation và XML hoặc mapper bị cấu hình trùng theo cách không hợp lệ | Xác định nơi sở hữu từng result map |
| Kiểu kết quả không khớp chữ ký | Dùng map của DTO khác | Tạo map đúng kiểu đích thay vì chỉ đổi generic trả về |
| Số truy vấn tăng mạnh | Map dùng chung có nested select | Đo statement thực thi và cân nhắc map phẳng hoặc đọc theo lô |

Trong một kiểm thử hoặc bước chẩn đoán, có thể xác nhận map đã đăng ký:

```java
String mapId = "com.example.account.AccountMapper.accountViewMap";
boolean registered = sqlSessionFactory.getConfiguration()
        .hasResultMap(mapId);
```

Kiểm tra này chỉ chứng minh metadata tồn tại. Nó không xác nhận alias cột đúng, giá trị được chuyển đúng kiểu hay mọi SQL tham chiếu đều tương thích. Bước tiếp theo vẫn là thực thi từng statement với dữ liệu có chủ đích.

Lỗi result map có thể xuất hiện khi khởi tạo hoặc khi MyBatis hoàn tất việc giải quyết các tham chiếu chưa đầy đủ trước lúc thực thi. Một ứng dụng khởi động được chưa đủ chứng minh tất cả mapper đều dùng được; bài kiểm thử cần gọi những statement quan trọng.

## 13. Kiểm thử hợp đồng tái sử dụng

Nên tạo dữ liệu mà các thuộc tính có giá trị khác biệt, dễ phát hiện ánh xạ nhầm. Ví dụ ID là `42`, email là `map-test@example.com`, tên hiển thị là `Người kiểm thử`, còn `enabled` là `false`.

Với mỗi phương thức dùng map, xác nhận đầy đủ:

```java
AccountView account = mapper.findById(42L);

assertEquals(42L, account.getId());
assertEquals("map-test@example.com", account.getEmail());
assertEquals("Người kiểm thử", account.getDisplayName());
assertEquals(Boolean.FALSE, account.getEnabled());
```

Chỉ kiểm tra `assertNotNull(account)` có thể bỏ qua trường hợp object được tạo nhưng các thuộc tính quan trọng không được gán.

Các nhóm kiểm thử có ích:

| Nhóm | Kỳ vọng |
| --- | --- |
| Cùng map, SELECT theo ID | Từng thuộc tính nhận đúng cột và đúng giá trị |
| Cùng map, SELECT danh sách | Mọi hàng đều được ánh xạ đúng, không mất dữ liệu giữa các hàng |
| Truy vấn không có hàng | Hợp đồng single result hoặc danh sách rỗng đúng thiết kế |
| Tham chiếu map từ mapper khác | Namespace đầy đủ được giải quyết đúng |
| XML trong gói ứng dụng | Tài nguyên được tải khi chạy từ sản phẩm build |
| TypeHandler trong map chung | Tất cả các nguồn SQL trả miền giá trị tương thích |
| Map có nested select | Số truy vấn và phạm vi tải dữ liệu đúng kỳ vọng |
| Thay đổi một alias | Các kiểm thử phụ thuộc map phát hiện sự không tương thích |

Nên kiểm thử trên cấu hình MyBatis thật, không chỉ mock mapper. Mock có thể trả sẵn một `AccountView` đúng dữ liệu ngay cả khi `@ResultMap` đang tham chiếu sai tên.

## 14. Quy tắc thiết kế nên áp dụng

- Đặt `id` tường minh cho map cần tái sử dụng; dùng tên phản ánh kiểu và hình dạng dữ liệu.
- Trong cùng namespace có thể dùng ID ngắn; ngoài namespace nên dùng định danh đầy đủ.
- Tái sử dụng khi SQL trả cùng hợp đồng cột và cùng ý nghĩa dữ liệu.
- Giữ kiểu đích của map phù hợp với kiểu trả về của phương thức.
- Tách projection và map nếu các màn hình hoặc nghiệp vụ cần hình dạng dữ liệu khác nhau.
- Xem TypeHandler và nested mapping là một phần của hợp đồng dùng chung.
- Khi cần kế thừa hoặc kiểm soát auto-mapping rõ ràng, cân nhắc định nghĩa map trong XML rồi tham chiếu bằng annotation.
- Kiểm thử từng statement dùng map, vì một map hợp lệ không làm mọi câu SELECT trở nên tương thích.

`@ResultMap` giúp gom quy tắc ánh xạ về một nơi có tên và phạm vi rõ ràng. Hiệu quả của nó đến từ việc giữ nhất quán giữa metadata đó với các SELECT sử dụng nó, cùng các kiểm thử xác nhận dữ liệu trả về thực sự đúng.