# Gọi selectOne và xử lý trường hợp nhiều hàng

`SqlSession.selectOne` dùng khi hợp đồng truy vấn kỳ vọng tối đa một kết quả: không tìm thấy thì trả null, tìm thấy một đối tượng thì trả đối tượng đó, còn tìm thấy nhiều đối tượng thì báo lỗi. Nó không có nghĩa “cứ lấy bản ghi đầu tiên”.

Lựa chọn `selectOne` là một tuyên bố về cardinality của kết quả. Điều kiện SQL, mapping và ràng buộc dữ liệu phải cùng hỗ trợ tuyên bố đó. Khi xuất hiện nhiều kết quả, cần phân biệt truy vấn thiếu điều kiện, dữ liệu vi phạm quy tắc duy nhất, join làm nhân dòng hoặc đơn giản là ca sử dụng vốn cần trả một danh sách.

## 1. Hợp đồng của selectOne

Hai dạng gọi phổ biến:

```java
<T> T selectOne(String statement);
<T> T selectOne(String statement, Object parameter);
```

`statement` là ID đầy đủ của mapped statement, thường có dạng `namespace.id`. `parameter` có thể là giá trị đơn, POJO hoặc Map theo hợp đồng tham số của statement.

| Số phần tử kết quả sau mapping | Hành vi thông thường |
|---|---|
| 0 | Trả null |
| 1 | Trả phần tử duy nhất |
| Lớn hơn 1 | Ném `TooManyResultsException` |

Cách kiểm tra này được thể hiện trong [DefaultSqlSession của MyBatis](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/session/defaults/DefaultSqlSession.html), và hợp đồng được mô tả trong [Java API](https://mybatis.org/mybatis-3/java-api.html#statement-execution-methods).

Tên `selectOne` không làm MyBatis tự thêm `LIMIT 1`, không tạo unique constraint và không tự loại bỏ các dòng trùng theo khóa nghiệp vụ.

## 2. Ví dụ đọc người dùng theo khóa nghiệp vụ

Giả sử trong một tenant, `email_key` là khóa email đã được ứng dụng chuẩn hóa theo quy tắc sản phẩm. Ca sử dụng yêu cầu tối đa một người dùng cho cặp `(tenant_id, email_key)`.

Mô hình nhận kết quả:

```java
package com.example.users;

public class User {
    private Long id;
    private Long tenantId;
    private String emailKey;
    private String displayName;

    public User() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getEmailKey() { return emailKey; }
    public void setEmailKey(String emailKey) { this.emailKey = emailKey; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) { this.displayName = displayName; }
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.users.UserMapper">
    <resultMap id="userMap" type="com.example.users.User" autoMapping="false">
        <id column="id" property="id"/>
        <result column="tenant_id" property="tenantId"/>
        <result column="email_key" property="emailKey"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <select id="findByEmailKey" resultMap="userMap">
        SELECT id, tenant_id, email_key, display_name
        FROM app_user
        WHERE tenant_id = #{tenantId}
          AND email_key = #{emailKey}
    </select>
</mapper>
```

Lời gọi bằng `SqlSession` thuần:

```java
import java.util.HashMap;
import java.util.Map;
import org.apache.ibatis.session.SqlSession;

Map<String, Object> params = new HashMap<>();
params.put("tenantId", 10L);
params.put("emailKey", "an@example.test");

try (SqlSession session = sqlSessionFactory.openSession()) {
    User user = session.selectOne(
            "com.example.users.UserMapper.findByEmailKey", params);

    if (user == null) {
        // Chuyển thành kết quả không tìm thấy theo hợp đồng ứng dụng.
    } else {
        // Sử dụng đúng người dùng tìm được.
    }
}
```

Ví dụ giả định `SqlSessionFactory`, XML và mô hình Java đã được đăng ký đúng. Dữ liệu đầu vào cần được kiểm tra trước khi truy vấn; tên Map phải khớp placeholder.

Dùng ID đầy đủ tránh mơ hồ khi nhiều Mapper đều có statement tên `findByEmailKey`. Kiểu `User` ở phía Java cũng phải phù hợp với mapping của statement; generic của lời gọi không tự đổi kết quả SQL sang một kiểu tùy ý.

## 3. Không tìm thấy là một kết quả, không phải cùng lỗi với nhiều kết quả

Một service có thể biểu diễn trường hợp không có dữ liệu bằng `Optional`:

```java
import java.util.Optional;

User user = session.selectOne(statementId, params);
Optional<User> result = Optional.ofNullable(user);
```

Không viết trực tiếp:

```java
Optional<User> result = session.selectOne(statementId, params);
```

rồi kỳ vọng lời gọi `SqlSession` tự bọc đối tượng `User` thành `Optional`. Với API trực tiếp này, kiểu generic không phải một chỉ thị chuyển đổi kết quả theo ý người gọi.

Khi dùng Mapper proxy của MyBatis với chữ ký hỗ trợ `Optional<User>`, proxy có thể xử lý việc bọc kết quả theo hợp đồng Mapper. Dù dùng cách nào, Optional không biến nhiều đối tượng thành một kết quả hợp lệ.

Tương tự, với truy vấn có thể không có dòng, cần cẩn thận khi Mapper trả kiểu primitive. Một phương thức trả `long` không thể nhận null như `Long`. Đừng chọn primitive chỉ để tránh nghĩ về trạng thái không tìm thấy.

Trường hợp thiếu dữ liệu có thể là lỗi nghiệp vụ “không tìm thấy”, còn nhiều kết quả có thể là lỗi hợp đồng truy vấn hoặc dữ liệu. Hai tình huống không nên bị quy về cùng một giá trị null.

## 4. Khi nào TooManyResultsException xuất hiện?

Dữ liệu minh họa khi chưa có ràng buộc duy nhất:

| tenant_id | id | email_key |
|---|---|---|
| 10 | 1 | an@example.test |
| 10 | 2 | an@example.test |
| 20 | 3 | an@example.test |

Truy vấn tenant `10` cùng email key `an@example.test` trả hai người dùng. `selectOne` báo lỗi, có thể với nội dung:

```text
Expected one result (or null) to be returned by selectOne(), but found: 2
```

Không nên xử lý bằng cách bắt lỗi rồi trả null:

```java
// Làm mất khác biệt giữa không có dữ liệu và dữ liệu không duy nhất.
try {
    return session.selectOne(statementId, params);
} catch (org.apache.ibatis.exceptions.TooManyResultsException e) {
    return null;
}
```

Cũng không tự chọn một người dùng bất kỳ trong hai kết quả nếu hợp đồng yêu cầu một danh tính duy nhất. Với các ca như tra cứu tài khoản hoặc dữ liệu định danh, việc chọn tùy ý có thể làm bước nghiệp vụ phía sau tác động sai bản ghi.

Nếu cần chuyển lỗi kỹ thuật thành lỗi miền ứng dụng, hãy giữ nguyên nguyên nhân:

```java
try {
    return session.selectOne(statementId, params);
} catch (org.apache.ibatis.exceptions.TooManyResultsException e) {
    throw new IllegalStateException(
            "Kết quả người dùng không duy nhất theo khóa đã yêu cầu", e);
}
```

Đoạn trên minh họa cách phân loại lỗi cho MyBatis thuần. Service thực tế có thể dùng một exception nghiệp vụ riêng và chính sách phản hồi phù hợp.

## 5. Điều tra nguyên nhân thay vì chỉ đổi API

Những nguyên nhân thường gặp:

| Nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Thiếu phạm vi tenant | Chỉ lọc `email_key` | Thêm đúng điều kiện tenant và kiểm tra đầu vào |
| Khóa nghiệp vụ không được ràng buộc | Hai user cùng khóa email trong tenant | Xử lý dữ liệu trùng và thiết kế unique constraint |
| SQL động bỏ điều kiện bắt buộc | Id null thì bỏ WHERE id | Từ chối đầu vào, không biến khóa thành bộ lọc tùy chọn |
| Điều kiện AND/OR sai nhóm | Tenant AND điều kiện A OR điều kiện B | Nhóm logic theo đúng nghiệp vụ |
| Join làm nhân dòng | Một user có nhiều vai trò | Chọn projection, EXISTS hoặc mapping phù hợp |
| Ca sử dụng thực sự có nhiều kết quả | Tìm theo displayName | Trả danh sách thay vì cam kết một kết quả |
| Chính sách dữ liệu chưa nhất quán | Bản ghi lưu trữ/xóa mềm cũng cùng thỏa điều kiện | Đồng bộ truy vấn và quy tắc duy nhất theo nghiệp vụ |

Một trình tự chẩn đoán hữu ích:

1. Xác nhận statement ID, SQL sau khi xử lý động và các giá trị/kiểu bind đại diện.
2. Chạy truy vấn tương ứng trong đúng database/schema và kiểm tra các khóa của kết quả.
3. Phân biệt hai bản ghi gốc khác nhau với hai dòng SQL sinh từ cùng bản ghi do join.
4. Kiểm tra constraint hiện có và định nghĩa duy nhất mà sản phẩm thật sự yêu cầu.
5. Sửa hợp đồng hoặc dữ liệu ở đúng tầng rồi kiểm chứng lại cả 0, 1 và nhiều kết quả.

Đổi `selectOne` thành `selectList` có thể giúp quan sát dữ liệu khi chẩn đoán, nhưng không tự giải quyết một quy tắc duy nhất đang bị vi phạm.

## 6. Nhiều dòng SQL không luôn là nhiều đối tượng gốc

`selectOne` kiểm tra kích thước danh sách kết quả sau mapping. Với mapping phẳng thông thường, mỗi dòng thường trở thành một phần tử. Với nested result map, nhiều dòng join có thể được gom thành một đối tượng gốc chứa collection.

Ví dụ:

| order_id | line_id | sku |
|---|---|---|
| 100 | 501 | SKU-A |
| 100 | 502 | SKU-B |
| 100 | 503 | SKU-C |

Nếu chỉ map mỗi dòng thành một DTO phẳng, có ba phần tử và không phù hợp `selectOne`. Nhưng nếu mapping nhận diện một `OrderDetail` có id `100` cùng collection ba dòng hàng, danh sách đối tượng gốc có thể chỉ có một phần tử.

Một result map dạng khái niệm:

```xml
<resultMap id="orderDetailMap" type="com.example.orders.OrderDetail">
    <id column="order_id" property="id"/>
    <collection property="lines" ofType="com.example.orders.OrderLine">
        <id column="line_id" property="id"/>
        <result column="sku" property="sku"/>
    </collection>
</resultMap>
```

Ví dụ giả định các lớp có thuộc tính và getter/setter tương ứng. Mapping phải có định danh cha/con đúng, alias cột rõ và điều kiện truy vấn đúng phạm vi. Với định danh ghép, cần đủ thành phần để không gom nhầm các thực thể khác nhau.

Không sửa `<id>` một cách tùy tiện để ép nhiều người dùng thành một đối tượng rồi làm mất lỗi cardinality. Result mapping phải phản ánh dữ liệu thật. Cơ chế gom nested results được mô tả trong [tài liệu collection của MyBatis](https://mybatis.org/mybatis-3/sqlmap-xml.html#collection).

## 7. Củng cố hợp đồng duy nhất tại cơ sở dữ liệu

Nếu nghiệp vụ yêu cầu một email key duy nhất trong tenant, nên dùng ràng buộc phù hợp, chẳng hạn:

```sql
ALTER TABLE app_user
ADD CONSTRAINT uq_app_user_tenant_email_key
UNIQUE (tenant_id, email_key);
```

Đây là ví dụ thiết kế schema, không phải chỉ thị chạy ngay trên dữ liệu sản xuất. Trước khi thêm constraint, cần xác định các nhóm trùng, cách xử lý dữ liệu và semantics của `email_key`, null, collation cùng chính sách lưu trữ/xóa mềm.

Không giả định mọi sản phẩm đều có cùng quy tắc chuẩn hóa email. Khóa được chuẩn hóa ở đầu vào và cách database so sánh/ràng buộc phải nhất quán với chính sách ứng dụng.

Unique constraint bảo vệ khi hai giao dịch đồng thời tạo dữ liệu. Cách “SELECT trước để kiểm tra chưa có rồi INSERT” vẫn có khoảng tranh chấp nếu không có cơ chế bảo vệ phù hợp ở database.

`selectOne` là kiểm tra ở thời điểm đọc, không phải một khóa chặn các lần ghi sau đó. Ngay cả kết quả đang duy nhất cũng không chứng minh dữ liệu sẽ giữ nguyên trong suốt các bước nghiệp vụ tiếp theo nếu không có ràng buộc và giao dịch thích hợp.

## 8. Khi nào LIMIT 1 là đúng, khi nào nó che lỗi?

Thêm `LIMIT 1` để làm mất `TooManyResultsException` sẽ đổi hợp đồng từ “kết quả phải duy nhất” thành “trả tối đa một trong các kết quả”. Nếu nghiệp vụ yêu cầu duy nhất, cách đó che vấn đề thay vì sửa nó.

Ngược lại, chọn một bản ghi theo thứ tự ưu tiên có thể là yêu cầu hợp lệ. Ví dụ lấy sự kiện đăng nhập mới nhất của một người dùng trên PostgreSQL/MySQL:

```sql
SELECT id, user_id, occurred_at
FROM login_event
WHERE tenant_id = #{tenantId}
  AND user_id = #{userId}
ORDER BY occurred_at DESC, id DESC
LIMIT 1
```

Có nhiều sự kiện là bình thường. Câu SQL chọn sự kiện mới nhất, dùng `id` để phân biệt khi thời điểm bằng nhau. Phương thức nên có tên thể hiện ý định như `findLatestByUser`, không mô tả nó như một khóa vốn duy nhất.

Cú pháp giới hạn khác nhau giữa các database. Không mặc định `LIMIT` dùng được mọi nơi. Với truy vấn join một-nhiều dựng đồ thị, giới hạn một dòng SQL còn có thể làm mất các phần tử con; cần giới hạn đúng đơn vị đối tượng cha.

Nếu chỉ cần biết có dữ liệu hay không, hãy thiết kế truy vấn tồn tại phù hợp với database hoặc một truy vấn đếm. Không tải toàn bộ đối tượng và các quan hệ chỉ để kiểm tra khác null.

## 9. selectOne không bảo đảm chỉ đọc một dòng hoặc dừng ở dòng thứ hai

Trong triển khai mặc định, `selectOne` gọi logic `selectList` rồi kiểm tra số phần tử. Vì thế, không coi nó là một cơ chế giới hạn số dòng phía database hoặc một tối ưu tự động cho dữ liệu trùng rất lớn.

Nếu đang xử lý dữ liệu lịch sử chưa thể ràng buộc ngay và chỉ cần phân biệt 0, 1, nhiều, có thể thiết kế truy vấn phẳng giới hạn tối đa hai dòng để phát hiện vi phạm với chi phí có giới hạn. Ví dụ trên PostgreSQL/MySQL:

```sql
SELECT id, tenant_id, email_key, display_name
FROM app_user
WHERE tenant_id = #{tenantId}
  AND email_key = #{emailKey}
ORDER BY id
LIMIT 2
```

Đọc bằng `selectList` rồi kiểm tra:

```java
List<User> users = session.selectList(statementId, params);
if (users.isEmpty()) {
    return null;
}
if (users.size() == 1) {
    return users.get(0);
}
throw new IllegalStateException("Có ít nhất hai người dùng thỏa khóa yêu cầu");
```

Đây là một chiến lược đọc có chủ đích, không thay thế unique constraint. Số `2` là giới hạn phục vụ phát hiện “nhiều”, không phải tổng số bản ghi trùng. Cách này cũng cần xem lại nếu statement dựng một đồ thị bằng join, vì giới hạn dòng SQL không đồng nghĩa giới hạn số đối tượng gốc.

Không chạy `COUNT` rồi một truy vấn lấy dữ liệu chỉ để né lỗi mà bỏ qua tính đồng thời. Hai statement có thêm chi phí và dữ liệu có thể thay đổi giữa chúng tùy ranh giới giao dịch/mức cô lập.

## 10. COUNT và kết quả null là hai khái niệm khác nhau

Truy vấn:

```sql
SELECT COUNT(*)
FROM app_user
WHERE tenant_id = #{tenantId}
  AND email_key = #{emailKey}
```

thông thường trả một dòng tổng hợp ngay cả khi không có bản ghi phù hợp; giá trị đếm khi đó là `0`. Một statement có `GROUP BY` lại có thể trả nhiều nhóm và không mặc nhiên phù hợp `selectOne`.

Ngoài ra, một truy vấn scalar trả cột SQL NULL có thể dẫn đến kết quả Java null dù SQL có một dòng. Với một số mapping đối tượng, cách xử lý dòng có toàn cột null còn phụ thuộc cấu hình. Vì vậy, “Java null” không phải bằng chứng tổng quát rằng database tuyệt đối không trả dòng nào.

Ở ví dụ `User`, truy vấn chọn cả cột định danh không null, giúp phân biệt bản ghi thật và trường hợp không tìm thấy một cách rõ hơn. Nếu chỉ chọn một thuộc tính nullable, cần thiết kế kết quả để không nhầm “có bản ghi nhưng giá trị null” với “không có bản ghi”.

## 11. Khác biệt khi chạy qua Spring Boot/MyBatis-Spring

Với MyBatis thuần, lỗi cardinality thường được quan sát trực tiếp dưới dạng `TooManyResultsException`. Khi gọi qua Mapper được MyBatis-Spring quản lý, exception có thể được chuyển hoặc bọc thành exception thuộc hệ thống truy cập dữ liệu của Spring.

Không nên bắt duy nhất một kiểu exception ở tầng service rồi giả định nó bao phủ mọi đường gọi, cũng không bắt mọi exception rồi trả “không tìm thấy”. Hãy kiểm tra đường tích hợp thực tế, giữ nguyên cause và chuyển lỗi tại ranh giới phù hợp.

`SqlSessionTemplate` quản lý session theo giao dịch Spring và thực hiện exception translation; xem [tài liệu MyBatis-Spring về SqlSession](https://mybatis.org/spring/sqlsession.html).

Không tự đóng session do Spring quản lý như cách `try-with-resources` trong ví dụ MyBatis thuần. Cũng không chia sẻ một `DefaultSqlSession` qua nhiều thread. Cách sở hữu session và giao dịch cần nhất quán với mô hình tích hợp đang dùng.

## 12. Kiểm chứng đủ ba nhánh cardinality

Các tình huống tối thiểu cho truy vấn phẳng kỳ vọng duy nhất:

| Dữ liệu | Kết quả cần xác nhận |
|---|---|
| Không có bản ghi phù hợp | Trả null hoặc Optional rỗng theo hợp đồng lớp ứng dụng |
| Có đúng một bản ghi | Đúng đối tượng, thuộc tính và tenant |
| Có hai bản ghi phù hợp | Lỗi không duy nhất, không trả tùy ý một bản ghi |
| Cùng email key ở tenant khác | Không bị coi là trùng trong truy vấn đúng tenant |
| Điều kiện động thiếu đầu vào bắt buộc | Bị từ chối hoặc không làm rộng truy vấn |
| Join một cha với nhiều con | Hành vi phù hợp result mapping, không chỉ nhìn số dòng SQL |
| Truy vấn chọn bản ghi mới nhất | Thứ tự đầy đủ và quy tắc giới hạn đúng ý định |
| Gọi qua Spring | Kiểu lỗi/cause được xử lý đúng đường tích hợp |

Nếu schema sản xuất đã có unique constraint, không thể chèn dữ liệu trùng hợp lệ để thử ngay trên bảng đó. Có thể kiểm chứng nhánh lỗi bằng một fixture/mapping thử nghiệm có cardinality nhiều, đồng thời kiểm thử constraint bằng việc xác nhận lần ghi trùng bị từ chối. Không cần gỡ bảo vệ khỏi schema thật chỉ để tạo lỗi đọc.

Nên dùng Mapper hoặc `SqlSession` thật trong kiểm thử tích hợp. Mock trả sẵn một `User` không kiểm chứng được cách `selectOne` phản ứng với nhiều phần tử, các nhánh SQL động hay việc join ảnh hưởng mapping.

Hợp đồng cần giữ là tối đa một đối tượng kết quả theo đúng ý nghĩa truy vấn. Khi có nhiều kết quả, hãy sửa điều kiện, schema, mapping hoặc kiểu kết quả cho phù hợp ca sử dụng; chỉ chọn bản ghi đầu tiên khi đó chính là quy tắc nghiệp vụ đã được xác định rõ.