# Hạn chế của nạp chồng phương thức dùng chung tên statement

## 1. Vấn đề: Java phân biệt chữ ký, MyBatis tra cứu statement theo tên

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL và dùng Mapper để ánh xạ lời gọi phương thức sang thao tác dữ liệu. Mapper trông giống một interface Java thông thường, nhưng việc tìm SQL tương ứng có một quy tắc riêng: với cách ánh xạ Mapper thông thường, statement được định danh bằng **namespace và tên statement**, không bằng toàn bộ chữ ký phương thức Java.

Bài học thuộc chương **Mapper**, tập trung vào giới hạn của việc nạp chồng phương thức khi nhiều phương thức dùng chung tên statement.

Java cho phép:

```java
String findDisplayName(long id);
String findDisplayName(String email);
```

Trình biên dịch phân biệt hai phương thức qua kiểu tham số. Tuy nhiên, nếu cả hai thuộc interface `example.mybatis.AccountMapper`, chúng không tự nhận hai SQL độc lập chỉ nhờ có kiểu đầu vào khác nhau.

Tên statement được tìm theo quy tắc thông thường là:

```text
example.mybatis.AccountMapper.findDisplayName
```

Vì vậy, cần phân biệt hai nhận định:

- Java chấp nhận hai khai báo phương thức overload.
- MyBatis có hai mapped statement độc lập để phục vụ hai phương thức đó.

Nhận định thứ nhất không chứng minh nhận định thứ hai. Đây là lỗi thiết kế có thể dẫn đến khởi tạo thất bại, lỗi bind lúc gọi hoặc kết quả vẫn trả về nhưng không đúng hợp đồng nghiệp vụ.

## 2. Nạp chồng trong Java và định danh statement

### 2.1. Java nhìn vào chữ ký phương thức

Trong Java, phương thức có thể được nạp chồng bằng cách khác số lượng hoặc kiểu tham số. Chỉ thay kiểu trả về không tạo ra một overload hợp lệ.

```java
String findDisplayName(long id);
String findDisplayName(String email);
String findDisplayName(long id, long tenantId);
```

Ba phương thức này khác chữ ký Java. Caller có thể được trình biên dịch chọn đúng overload theo lời gọi.

### 2.2. Mapped statement không dùng danh sách kiểu tham số làm khóa

Trong Mapper XML:

```xml
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>
</mapper>
```

Khóa định danh đầy đủ là namespace cộng id:

```text
example.mybatis.AccountMapper.findDisplayName
```

Nó không tự trở thành:

```text
example.mybatis.AccountMapper.findDisplayName(long)
example.mybatis.AccountMapper.findDisplayName(String)
```

MyBatis có thể giữ thông tin phương thức Java để xử lý tham số và kết quả, nhưng điều đó không biến registry statement thành cơ chế chọn SQL theo mọi chữ ký overload.

| Khía cạnh | Java | Statement MyBatis thông thường |
| --- | --- | --- |
| Phân biệt phương thức | Tên và danh sách kiểu tham số | Namespace và statement id |
| Vai trò của tên tham số | Không tạo overload | Dùng để tìm giá trị bind theo cấu hình |
| Vai trò của kiểu trả về | Không đủ để tạo overload | Phục vụ cách nhận và chuyển kết quả |
| Hệ quả khi trùng tên | Có thể hợp lệ nếu khác tham số | Không tự tạo nhiều statement độc lập |

## 3. Luồng khiến lỗi overload xuất hiện

```mermaid
flowchart TD
    A[Caller chọn một overload Java] --> B[Mapper proxy nhận phương thức]
    B --> C[Tìm statement theo interface và tên phương thức]
    C --> D[Một mapped statement được chọn]
    D --> E[Chuẩn bị ngữ cảnh tham số của overload đã gọi]
    E --> F[Bind theo SQL của statement]
    F --> G[Thực thi và ánh xạ kết quả]
```

Điểm dễ nhầm là bước chọn overload của Java đã thành công, nhưng bước tìm statement vẫn có thể trỏ về cùng một định nghĩa SQL.

Một overload có thể cung cấp `id`, overload khác cung cấp `email`. Nếu statement chung chỉ dùng `#{id}`, việc Java đã chọn overload email không khiến MyBatis tự đổi điều kiện thành `WHERE email = ...`.

## 4. Ví dụ 1: hai overload, một XML, lỗi tên tham số

### 4.1. Interface biên dịch hợp lệ

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    String findDisplayName(@Param("id") long id);
    String findDisplayName(@Param("email") String email);
}
```

### 4.2. Chỉ có một statement

```xml
<mapper namespace="example.mybatis.AccountMapper">
    <select id="findDisplayName" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
    </select>
</mapper>
```

Đây là phần nội dung Mapper XML; khi dùng thực tế, đặt trong tài nguyên XML hợp lệ, đăng ký với cấu hình và bảo đảm interface có trên classpath.

### 4.3. Lời gọi theo mã

```java
String name = mapper.findDisplayName(1001L);
```

Ngữ cảnh tham số có tên `id`, phù hợp với `#{id}`. Lời gọi có thể chạy đúng nếu các điều kiện kết nối và dữ liệu đều hợp lệ.

### 4.4. Lời gọi theo email

```java
String name = mapper.findDisplayName("an@example.test");
```

Java chọn overload có tham số String. Tuy nhiên, statement vẫn là `AccountMapper.findDisplayName`, và SQL vẫn yêu cầu `#{id}`. Ngữ cảnh của overload này cung cấp `email`, không phải `id`.

Kết quả thường là lỗi bind như `Parameter not found`, với danh sách tên tham số khả dụng theo phiên bản/cấu hình. Đây không phải lỗi do email không tồn tại trong bảng; đường SQL đã sai trước khi có thể thực hiện đúng tìm kiếm theo email.

Đổi tên `@Param("email")` thành `@Param("id")` chỉ làm hai overload cùng cung cấp một tên tham số. Nó không đổi SQL từ tìm theo khóa chính sang tìm theo email.

## 5. Ví dụ 2: hai statement XML cùng id không tạo overload

Một cách sửa sai thường gặp:

```xml
<select id="findDisplayName" parameterType="long" resultType="string">
    SELECT display_name FROM accounts WHERE id = #{id}
</select>

<select id="findDisplayName" parameterType="string" resultType="string">
    SELECT display_name FROM accounts WHERE email = #{email}
</select>
```

Hai statement cùng namespace và id không được phân biệt chỉ nhờ `parameterType`. Trong trường hợp đăng ký thông thường này, các định nghĩa trùng có thể làm MyBatis báo lỗi mapped statement đã tồn tại khi dựng cấu hình.

`parameterType` mô tả kiểu đầu vào phục vụ xử lý tham số; nó không tạo một bảng overload để MyBatis chọn statement theo kiểu của đối số.

Tương tự:

- Đổi `resultType` không tạo hai statement độc lập.
- Thêm nhiều `@Param` khác tên không đổi khóa statement.
- Đặt id thành `findDisplayNameLong` nhưng vẫn giữ phương thức tên `findDisplayName` không tự tạo liên kết mới.
- Cơ chế `databaseId` phục vụ phân biệt SQL theo cơ sở dữ liệu đã cấu hình, không phải bộ phân giải overload Java.

Không thiết kế statement id có hậu tố giả lập chữ ký rồi kỳ vọng Mapper tự hiểu cú pháp đó. Chọn tên phương thức và statement id khớp nhau theo hợp đồng rõ ràng.

## 6. Ví dụ 3: hai annotation SQL cùng tên phương thức

```java
public interface AccountMapper {
    @Select("SELECT display_name FROM accounts WHERE id = #{id}")
    String findDisplayName(@Param("id") long id);

    @Select("SELECT display_name FROM accounts WHERE email = #{email}")
    String findDisplayName(@Param("email") String email);
}
```

Đoạn này có thể biên dịch vì Java chấp nhận overload. Khi đăng ký SQL annotation theo cách thông thường, cả hai định nghĩa lại cần tên statement dựa trên cùng interface và tên phương thức.

Vì vậy, annotation không tự khắc phục giới hạn định danh: việc đăng ký có thể thất bại do statement trùng. Lỗi có thể xuất hiện lúc bootstrap thay vì tới lúc gọi phương thức.

Đổi XML sang annotation hoặc đổi sang SQL provider không nên được coi là một cách tự động bật phân giải overload. Provider có cơ chế cung cấp SQL và ngữ cảnh riêng, nhưng không nên dùng sự phức tạp đó để che một hợp đồng Mapper đang thiếu tên thao tác rõ ràng.

## 7. Ví dụ 4: không ném lỗi nhưng bỏ qua điều kiện nghiệp vụ

Một lỗi nghiêm trọng hơn là cả hai overload đều bind được vào cùng SQL:

```java
public interface AccountMapper {
    String findDisplayName(@Param("id") long id);

    String findDisplayName(@Param("id") long id,
                           @Param("tenantId") long tenantId);
}
```

SQL duy nhất:

```xml
<select id="findDisplayName" resultType="string">
    SELECT display_name
    FROM accounts
    WHERE id = #{id}
</select>
```

Caller gọi:

```java
String name = mapper.findDisplayName(1001L, 20L);
```

Lời gọi vẫn cung cấp `id`, nên SQL có thể bind và chạy. Nhưng `tenantId` không xuất hiện trong SQL. Nếu caller kỳ vọng chỉ đọc tài khoản thuộc tenant 20, truy vấn hiện tại không thực hiện điều kiện đó.

| Đầu vào caller | Điều caller có thể kỳ vọng | Điều SQL thực sự làm |
| --- | --- | --- |
| `id=1001`, `tenantId=20` | Tìm tài khoản 1001 thuộc tenant 20 | Tìm tài khoản 1001 bất kể tenant |

Kết quả có thể hợp lệ về kiểu Java nhưng sai hợp đồng dữ liệu hoặc phạm vi truy cập. Thêm tham số không có nghĩa MyBatis tự thêm điều kiện WHERE.

Kiểm thử chỉ xác nhận “không ném ngoại lệ” sẽ bỏ sót lỗi này. Cần dữ liệu khác tenant và kiểm tra đúng trường hợp phải không tìm thấy.

## 8. Không phải mọi overload đều chắc chắn thất bại

Ví dụ:

```java
String findById(@Param("id") long id);
String findById(@Param("id") Long id);
```

Nếu chỉ có một statement `findById`, hai lời gọi có thể cùng dùng SQL đó vì cùng tên tham số và có ngữ nghĩa đầu vào tương thích. Điều này không chứng minh MyBatis đã tạo hai statement hoặc có hai đường SQL theo kiểu primitive/boxed.

Giới hạn cần nhớ là **không thể dựa vào overload để khai báo hai SQL độc lập dưới cùng tên phương thức theo cách ánh xạ thông thường**. Một số trường hợp cùng dùng một SQL có thể chạy, nhưng thường làm API khó hiểu, khó mở rộng và dễ hỏng khi một overload thay đổi hợp đồng.

Nếu thực sự chỉ có một thao tác tìm theo id, một phương thức có kiểu đầu vào rõ ràng thường đủ. Cách xử lý `null`, kiểm tra id và chuyển đổi kiểu có thể đặt ở tầng gọi phù hợp.

## 9. Cách sửa ưu tiên: tên phương thức diễn đạt đúng tiêu chí

Với bài toán tìm theo id hoặc email trong một tenant, dùng hai tên statement độc lập.

### 9.1. Lược đồ thử có ràng buộc rõ

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    UNIQUE (tenant_id, email)
);

INSERT INTO accounts (id, tenant_id, email, display_name)
VALUES
    (1001, 10, 'an@example.test', 'Nguyễn An'),
    (2001, 20, 'an@example.test', 'Trần Bình');
```

Dùng cơ sở dữ liệu thử riêng; script giả định bảng chưa tồn tại. Email được xác định duy nhất trong một tenant, không phải trên toàn bộ bảng.

### 9.2. Interface không overload tên SQL

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface AccountLookupMapper {
    String findDisplayNameById(
            @Param("id") long id,
            @Param("tenantId") long tenantId);

    String findDisplayNameByEmail(
            @Param("email") String email,
            @Param("tenantId") long tenantId);
}
```

### 9.3. Mapper XML tương ứng

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.AccountLookupMapper">
    <select id="findDisplayNameById" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE id = #{id}
          AND tenant_id = #{tenantId}
    </select>

    <select id="findDisplayNameByEmail" resultType="string">
        SELECT display_name
        FROM accounts
        WHERE email = #{email}
          AND tenant_id = #{tenantId}
    </select>
</mapper>
```

Đăng ký tài nguyên XML bằng cơ chế phù hợp, chẳng hạn phần `<mappers>` trong cấu hình MyBatis:

```xml
<mappers>
    <mapper resource="mapper/AccountLookupMapper.xml"/>
</mappers>
```

Tài nguyên đặt trên classpath theo đúng đường đã khai báo. Nếu thay bằng đăng ký interface và tự tìm XML, dùng đường quy ước theo tên interface tương ứng.

Hai tên đầy đủ giờ khác nhau:

```text
example.mybatis.AccountLookupMapper.findDisplayNameById
example.mybatis.AccountLookupMapper.findDisplayNameByEmail
```

### 9.4. Kết quả cần kiểm chứng

| Lời gọi | Kết quả với dữ liệu mẫu |
| --- | --- |
| `findDisplayNameById(1001, 10)` | `Nguyễn An` |
| `findDisplayNameById(1001, 20)` | `null` |
| `findDisplayNameByEmail("an@example.test", 10)` | `Nguyễn An` |
| `findDisplayNameByEmail("an@example.test", 20)` | `Trần Bình` |

Mã tenant ở tầng ứng dụng phải đến từ ngữ cảnh và quy tắc truy cập đáng tin cậy. Truy vấn có điều kiện tenant không thay thế toàn bộ cơ chế phân quyền; ở đây nó giúp minh họa việc hợp đồng phương thức phải được thể hiện trong SQL.

## 10. Phương án một statement: đối tượng truy vấn có hợp đồng rõ

Nếu nghiệp vụ thật sự có một thao tác “tra cứu tài khoản bằng đúng một tiêu chí”, có thể dùng một phương thức với đối tượng đầu vào thay vì overload.

### 10.1. Đối tượng đầu vào

```java
package example.mybatis;

public final class AccountLookup {
    private final long tenantId;
    private final Long id;
    private final String email;

    private AccountLookup(long tenantId, Long id, String email) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId phải dương");
        }
        boolean hasId = id != null;
        boolean hasEmail = email != null && !email.trim().isEmpty();
        if (hasId == hasEmail) {
            throw new IllegalArgumentException(
                    "Phải có đúng một tiêu chí id hoặc email");
        }
        if (hasId && id <= 0) {
            throw new IllegalArgumentException("id phải dương");
        }
        this.tenantId = tenantId;
        this.id = id;
        this.email = hasEmail ? email : null;
    }

    public static AccountLookup byId(long tenantId, long id) {
        return new AccountLookup(tenantId, id, null);
    }

    public static AccountLookup byEmail(long tenantId, String email) {
        return new AccountLookup(tenantId, null, email);
    }

    public long getTenantId() {
        return tenantId;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }
}
```

### 10.2. Một phương thức, một statement

```java
String findDisplayName(@Param("query") AccountLookup query);
```

Giả sử phương thức thuộc namespace của Mapper tương ứng, SQL có thể dùng:

```xml
<select id="findDisplayName" resultType="string">
    SELECT display_name
    FROM accounts
    WHERE tenant_id = #{query.tenantId}
    <choose>
        <when test="query.id != null">
            AND id = #{query.id}
        </when>
        <otherwise>
            AND email = #{query.email}
        </otherwise>
    </choose>
</select>
```

Caller phải cung cấp query không null; factory method của đối tượng bảo đảm một trong hai tiêu chí hợp lệ. Nếu đầu vào đến từ deserialization hoặc một mô hình DTO khác, cần giữ tương đương quy tắc kiểm tra đó ở ranh giới thích hợp.

Cách này hợp lệ vì **một statement có chủ đích dùng SQL động**, không phải MyBatis đang chọn giữa nhiều statement trùng tên. Mỗi nhánh SQL vẫn phải được kiểm thử với dữ liệu biên.

Không gom mọi thao tác đọc và ghi không liên quan vào một đối tượng “chứa mọi field có thể có”. Chỉ dùng cách này khi hợp đồng nghiệp vụ thật sự là một thao tác thống nhất.

## 11. Giữ overload ở tầng Java bao ngoài

Nếu API thuận tiện cho caller cần overload, có thể giữ overload trong service hoặc facade rồi chuyển tới các phương thức Mapper có tên riêng:

```java
public final class AccountLookupService {
    private final AccountLookupMapper mapper;

    public AccountLookupService(AccountLookupMapper mapper) {
        this.mapper = mapper;
    }

    public String displayName(long id, long tenantId) {
        return mapper.findDisplayNameById(id, tenantId);
    }

    public String displayName(String email, long tenantId) {
        return mapper.findDisplayNameByEmail(email, tenantId);
    }
}
```

Service trong ví dụ chỉ minh họa việc điều phối lời gọi. Ở Java thuần, Mapper truyền vào phải còn trong phạm vi phiên hợp lệ. Trong Spring, Mapper cần là đối tượng được cơ chế tích hợp quản lý đúng cách. Kiểm tra đầu vào và phân quyền đặt ở ranh giới phù hợp của ứng dụng.

Java giải quyết overload của service; mỗi nhánh sau đó gọi một Mapper statement có tên khác nhau. Cơ chế này không yêu cầu registry statement phân biệt chữ ký overload.

### Default method là một lựa chọn có chủ đích

Có thể dùng default method để bọc các phương thức SQL đã có tên riêng trong một Mapper hỗ trợ cơ chế default method phù hợp:

```java
public interface AccountLookupMapper {
    String findDisplayNameById(
            @Param("id") long id,
            @Param("tenantId") long tenantId);

    String findDisplayNameByEmail(
            @Param("email") String email,
            @Param("tenantId") long tenantId);

    default String displayName(long id, long tenantId) {
        return findDisplayNameById(id, tenantId);
    }

    default String displayName(String email, long tenantId) {
        return findDisplayNameByEmail(email, tenantId);
    }
}
```

Các import `@Param` thuộc `org.apache.ibatis.annotations.Param`. Hai phương thức SQL vẫn liên kết với hai statement đã khai báo ở phần trước. Hai phương thức `displayName` là wrapper Java, không gắn SQL annotation và không cần thêm hai XML statement trùng id `displayName`.

Cần kiểm tra cả hai wrapper trên bộ MyBatis/JDK mà dự án sử dụng. Không coi ví dụ này là lý do đặt nhiều quy tắc nghiệp vụ phức tạp trong Mapper; service vẫn là nơi tự nhiên để tổ chức ranh giới giao dịch và điều phối nghiệp vụ.

## 12. Cùng tên ở hai namespace không phải cùng một lỗi

Hai Mapper khác nhau có thể cùng có phương thức `findById`:

```text
example.mybatis.CustomerMapper.findById
example.mybatis.ProductMapper.findById
```

Hai tên đầy đủ khác nhau nhờ namespace. Đó không phải hai statement trùng khóa trong cùng namespace.

Tuy nhiên, không nên chia một thao tác đơn giản thành nhiều Mapper chỉ để giữ tên overload bằng mọi giá. Chia Mapper theo trách nhiệm dữ liệu hoặc phạm vi ứng dụng hợp lý.

### Lưu ý với kế thừa Mapper

Interface con có thể kế thừa phương thức từ interface cha. MyBatis có quy tắc tìm statement qua cấu trúc interface, nhưng quy tắc đó không tự biến hai phương thức cùng tên thành hai statement theo chữ ký tham số.

Nếu interface con thêm một overload cùng tên với thao tác cha, cần kiểm tra toàn bộ hợp đồng thừa kế, namespace được dùng và các caller còn gọi phương thức cũ. Generics hoặc việc override kiểu trả về cũng không thay thế một tên statement riêng khi thật sự cần SQL khác.

Một thay đổi thêm `tenantId` qua overload ở interface con có thể để nguyên đường gọi cũ không lọc tenant. Khi yêu cầu truy cập dữ liệu thay đổi, cần rà soát API đang được công bố chứ không chỉ thêm một chữ ký mới.

## 13. Vì sao một số kiểm tra chưa đủ?

### Chỉ biên dịch Java

Chứng minh cú pháp và kiểu lời gọi hợp lệ, chưa chứng minh các statement được đăng ký duy nhất và đúng SQL.

### Chỉ dựng SqlSessionFactory

Có thể phát hiện một số định nghĩa trùng, nhưng không chứng minh mọi phương thức sẽ bind được mọi đầu vào hoặc áp dụng đủ điều kiện nghiệp vụ.

### Chỉ kiểm tra hasStatement

```java
boolean present = configuration.hasStatement(
        "example.mybatis.AccountMapper.findDisplayName");
```

Kết quả `true` chỉ cho thấy có statement với tên đó. Nó không cho thấy có hai statement độc lập cho hai overload và không đối chiếu đủ tham số của mọi đường gọi.

### Chỉ gọi một overload

Có thể kiểm tra đúng nhánh id nhưng bỏ sót nhánh email. Cũng có thể cả hai đều chạy nhưng một nhánh bỏ qua điều kiện tenant.

### Chỉ mock Mapper

Có thể kiểm tra logic điều phối của service. Nó không kiểm tra registry statement, XML, SQL annotation hoặc cơ chế bind thật của MyBatis.

## 14. Ma trận kiểm thử cho thiết kế đã sửa

Dùng dữ liệu thử đã biết, có nhiều tenant và các trường hợp không tồn tại:

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Tìm đúng id và tenant | Trả đúng tài khoản |
| Đúng id nhưng sai tenant | Không trả tài khoản thuộc tenant khác |
| Email giống nhau ở hai tenant | Mỗi tenant nhận đúng dữ liệu của mình |
| Không có id/email phù hợp | Hợp đồng không có kết quả được giữ |
| Query có cả hai tiêu chí | Bị từ chối nếu hợp đồng yêu cầu đúng một tiêu chí |
| Query không có tiêu chí | Bị từ chối thay vì mở rộng truy vấn |
| Gọi mỗi default wrapper | Chuyển tới đúng statement có tên riêng |
| Khởi tạo XML/annotation | Không có định nghĩa statement trùng |

Với phương thức trả một giá trị, cần bảo đảm điều kiện SQL và ràng buộc dữ liệu không vô tình trả nhiều dòng. Nếu tìm email trên toàn bảng trong khi email chỉ duy nhất theo tenant, có thể gặp nhiều kết quả; sửa hợp đồng truy vấn thay vì thêm `LIMIT 1` để che sự mơ hồ.

Khi kiểm tra SQL thực thi lại, kiểm soát phiên và cache để kết quả quan sát không chỉ đến từ local cache. Khi truy vấn có SQL động, kiểm tra từng nhánh và tham số thực tế.

## 15. Quy trình chuyển đổi Mapper đang có overload

1. Liệt kê các phương thức trùng tên trong cùng Mapper, kể cả phương thức kế thừa.
2. Xác định mỗi phương thức thật sự đại diện cho cùng SQL hay cho tiêu chí nghiệp vụ khác nhau.
3. Đọc định nghĩa SQL tương ứng và đặt lại tên để thể hiện tiêu chí, chẳng hạn `findById`, `findByEmail`.
4. Đổi statement id khớp tên phương thức; bảo đảm namespace chính xác.
5. Cập nhật caller Java và mọi chỗ gọi theo chuỗi statement id nếu có.
6. Loại bỏ định nghĩa SQL cũ trùng hoặc không còn được sử dụng theo phạm vi thay đổi.
7. Kiểm thử tất cả đường gọi, đặc biệt điều kiện tenant, `NULL`, đầu vào thiếu và trường hợp không có dữ liệu.
8. Nếu cần giữ API bao ngoài, dùng service/facade hoặc wrapper rõ ràng để chuyển tới các statement có tên riêng.

Khi Mapper là API cho nhiều module hoặc thư viện khác, cần kế hoạch tương thích phù hợp trước khi xóa chữ ký. Không giả định refactor ở một điểm gọi đã cập nhật mọi người sử dụng.

Đổi tên Mapper method ảnh hưởng hợp đồng giữa Java và SQL, nên một kiểm thử tích hợp nhỏ có giá trị hơn việc chỉ sửa tên cho mã biên dịch lại được.

## 16. Bảng tổng hợp những cách không tạo overload SQL

| Thay đổi | Có tự tạo SQL độc lập cho từng overload không? | Lý do |
| --- | --- | --- |
| Đổi kiểu tham số Java | Không | Statement key không tự bao gồm chữ ký đó |
| Đổi số lượng tham số | Không | SQL vẫn có thể là cùng một statement |
| Đổi `@Param` | Không | Chỉ thay hợp đồng tên giá trị bind |
| Đổi `parameterType` | Không | Không phải khóa phân giải overload |
| Đổi `resultType` | Không | Mô tả kết quả, không chọn statement theo overload |
| Chuyển XML sang annotation | Không | Vẫn cần định danh statement không trùng |
| Đặt tên phương thức khác và id khác | Có thể tạo statement độc lập | Tên đầy đủ khác nhau theo hợp đồng ánh xạ |
| Một query object và SQL động | Một statement với nhiều nhánh | Phân nhánh được thiết kế trong SQL, không phải overload registry |
| Wrapper Java gọi phương thức SQL riêng | Wrapper không cần SQL trùng tên | Java điều phối trước khi tới statement có tên riêng |

## 17. Bài thực hành và câu hỏi tự kiểm tra

Trong dự án thử riêng:

1. Tạo hai overload như ví dụ id/email và chỉ một statement tìm theo id.
2. Gọi cả hai để nhận diện lỗi bind của đường email.
3. Chuyển sang hai tên phương thức và statement riêng.
4. Bổ sung hai tenant có cùng email để kiểm tra điều kiện phạm vi dữ liệu.
5. Thử một query object có quy tắc đúng một tiêu chí hoặc một wrapper Java nếu API thật sự cần.

Sau đó trả lời:

- Java và MyBatis dùng hai cách định danh nào trong bài toán này?
- Vì sao hai `parameterType` không giúp hai `<select>` trùng id cùng tồn tại theo kiểu overload?
- Vì sao thêm `tenantId` vào chữ ký có thể không làm truy vấn lọc theo tenant?
- Vì sao overload primitive/boxed chạy được chưa chứng minh có hai SQL?
- Default method wrapper khác phương thức SQL annotation cùng tên ở điểm nào?
- Những kiểm thử nào phát hiện được kết quả sai mà không có ngoại lệ?

Nguyên tắc thiết kế là đặt tên rõ cho từng thao tác SQL độc lập. Nếu nhiều đầu vào thật sự thuộc cùng một thao tác, dùng một hợp đồng đầu vào và SQL động có kiểm soát. Cách này giúp Mapper dễ kiểm thử, giữ nhất quán tham số/kết quả và giảm nhầm lẫn khi mở rộng sang giao dịch, TypeHandler, cache hoặc tích hợp Spring Boot.