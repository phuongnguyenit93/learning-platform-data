# Đăng ký theo kiểu Java, kiểu JDBC và phạm vi sử dụng

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Một TypeHandler có thể được viết đúng nhưng vẫn không được dùng ở nơi mong muốn nếu thông tin đăng ký không khớp kiểu Java/JDBC của ánh xạ, hoặc nếu nó chưa được đưa vào cấu hình mà Mapper đang sử dụng.

Ngược lại, một handler được đăng ký quá rộng có thể thay đổi cách đọc/ghi của những thuộc tính không liên quan. Vì vậy, cần quyết định không chỉ “chuyển đổi như thế nào” mà còn “áp dụng cho kiểu nào, kiểu JDBC nào và những điểm sử dụng nào”.

Bài học thuộc chương **TypeHandler**, tập trung vào các lựa chọn đăng ký, cơ chế tra cứu khái quát và ranh giới ảnh hưởng. Nội dung kết nối placeholder, resultMap, SqlSessionFactory và kiểm thử, áp dụng cả khi dùng MyBatis trực tiếp lẫn tích hợp Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt viết lớp TypeHandler với đăng ký nó vào cấu hình.
- Dùng `@MappedTypes`, `@MappedJdbcTypes` hoặc đăng ký XML phù hợp.
- Giải thích ý nghĩa của `includeNullJdbcType`.
- Chọn giữa đăng ký theo kiểu và chỉ định tại một placeholder/result mapping.
- Nhận biết xung đột khi nhiều handler cùng xử lý một cặp kiểu.
- Kiểm chứng cả chiều ghi, chiều đọc và các ánh xạ không được phép bị ảnh hưởng.

## 2. Ba quyết định độc lập

Khi thêm một chuyển đổi mới, hãy tách ba câu hỏi:

| Quyết định | Ví dụ |
| --- | --- |
| Quy tắc chuyển đổi | `EmailAddress` được lưu thành chuỗi nguyên giá trị |
| Thông tin tra cứu | Kiểu Java `EmailAddress`, JDBC `VARCHAR` |
| Phạm vi áp dụng | Mọi thuộc tính EmailAddress trong một Configuration hoặc chỉ một ánh xạ cụ thể |

Viết một lớp `EmailAddressTypeHandler` chưa tự tạo đủ hai quyết định còn lại. Annotation trên lớp cũng chỉ cung cấp metadata; lớp vẫn phải được cấu hình MyBatis đăng ký hoặc được chỉ định tại điểm sử dụng.

Không đặt kỳ vọng rằng mọi lớp trên classpath sẽ tự được tìm và dùng cho mọi Mapper.

## 3. MyBatis tra cứu handler dựa trên thông tin kiểu

Một mô hình đọc hiểu hữu ích:

```text
Ánh xạ có chỉ định typeHandler trực tiếp?
    → dùng lựa chọn đó trong hợp đồng ánh xạ

Nếu không:
    kiểu Java + thông tin JdbcType tại điểm ánh xạ
        → tra TypeHandlerRegistry
        → các quy tắc fallback tương ứng
```

Đây là mô tả khái quát, không thay thế toàn bộ thuật toán xử lý từng loại tham số/kết quả.

Các điểm quan trọng:

- Kiểu Java có thể đến từ thuộc tính JavaBean, khai báo `javaType` hoặc thông tin runtime phù hợp.
- JdbcType có thể được chỉ rõ hoặc chưa được chỉ rõ tại thời điểm xây dựng ánh xạ.
- Registry có những quy tắc fallback, gồm đăng ký không gắn JdbcType cụ thể và khả năng chọn một handler duy nhất trong những trường hợp phù hợp.
- Không nên thiết kế nhiều handler cạnh tranh rồi dựa vào fallback để MyBatis đoán ý nghĩa nghiệp vụ của từng cột.

Registry không đọc tên `billing_email`, `shipping_email` rồi tự chọn hai quy tắc khác nhau chỉ vì tên cột có vẻ khác vai trò. Tên cột, kiểu dữ liệu và phạm vi handler phải được kết nối bằng cấu hình rõ.

## 4. Ví dụ một kiểu Java chuyên biệt

Giả sử ứng dụng có một value object `EmailAddress` thay vì dùng String cho mọi giá trị:

```java
package com.example.contact;

public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }
        return new EmailAddress(value);
    }

    public String getValue() {
        return value;
    }
}
```

Ví dụ chỉ kiểm tra null/chuỗi trắng để tập trung vào đăng ký handler. Validation định dạng email, độ dài và quy tắc chuẩn hóa cần được quyết định theo ứng dụng thực tế. Không tự đổi chữ hoa/thường hoặc cắt khoảng trắng trong quá trình lưu nếu hợp đồng chưa yêu cầu điều đó.

Kiểu Java riêng giúp biểu đạt phạm vi: handler cho `EmailAddress` không mặc nhiên là handler của mọi String trong hệ thống.

## 5. TypeHandler có metadata Java/JDBC rõ ràng

```java
package com.example.contact;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(EmailAddress.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class EmailAddressTypeHandler
        extends BaseTypeHandler<EmailAddress> {

    @Override
    public void setNonNullParameter(
        PreparedStatement statement,
        int index,
        EmailAddress parameter,
        JdbcType jdbcType
    ) throws SQLException {
        statement.setString(index, parameter.getValue());
    }

    @Override
    public EmailAddress getNullableResult(
        ResultSet resultSet,
        String columnName
    ) throws SQLException {
        return decode(resultSet.getString(columnName));
    }

    @Override
    public EmailAddress getNullableResult(
        ResultSet resultSet,
        int columnIndex
    ) throws SQLException {
        return decode(resultSet.getString(columnIndex));
    }

    @Override
    public EmailAddress getNullableResult(
        CallableStatement statement,
        int columnIndex
    ) throws SQLException {
        return decode(statement.getString(columnIndex));
    }

    private EmailAddress decode(String value) throws SQLException {
        if (value == null) {
            return null;
        }
        try {
            return EmailAddress.of(value);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Dữ liệu email không phù hợp hợp đồng ứng dụng",
                exception
            );
        }
    }
}
```

Handler có cùng quy tắc ở ba đường đọc: theo tên cột, theo chỉ số và từ CallableStatement. Giá trị SQL NULL được giữ là null, không được biến thành một đối tượng chứa chuỗi giả.

Lớp không giữ trạng thái của một yêu cầu cụ thể. Không thêm các field như email đang xử lý, tenant hiện tại hoặc kết quả đọc gần nhất; handler có thể được cấu hình dùng lại cho nhiều thao tác.

### 5.1. MappedTypes mô tả kiểu Java

```java
@MappedTypes(EmailAddress.class)
```

công bố kiểu Java mà handler xử lý khi được đăng ký theo cơ chế đọc annotation đó.

MyBatis cũng có thể suy ra kiểu trong những cấu trúc generic phù hợp như `BaseTypeHandler<EmailAddress>`, nhưng metadata rõ giúp người đọc và cấu hình đăng ký không phải dựa vào một kiểu chung chung như Object.

### 5.2. MappedJdbcTypes mô tả miền đăng ký JDBC

```java
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
```

nói rằng handler có đăng ký tương ứng VARCHAR và có thêm đăng ký cho trường hợp tra cứu không chỉ rõ JdbcType theo cơ chế annotation.

Annotation không kiểm tra DDL, không thay VARCHAR thành một kiểu khác và không bảo đảm mọi driver sẽ giữ dữ liệu theo cùng cách. Handler vẫn phải phù hợp với cột và lời gọi JDBC thực tế.

## 6. includeNullJdbcType không có nghĩa “cho phép dữ liệu null”

Đây là điểm dễ nhầm nhất.

Có hai ý nghĩa của chữ null:

| Trường hợp | Null đang nói về điều gì? |
| --- | --- |
| `includeNullJdbcType = true` | Thông tin JdbcType không được chỉ rõ trong khóa tra cứu registry |
| Giá trị `contactEmail = null` | Dữ liệu của tham số hoặc cột thực sự là null |

Ở một result mapping, MyBatis có thể biết thuộc tính Java là `EmailAddress` nhưng JdbcType chưa được khai báo. Đăng ký cho cặp khái niệm `(EmailAddress, không chỉ rõ JdbcType)` giúp việc chọn handler theo ý định rõ hơn.

Trong những trường hợp chỉ có một loại handler phù hợp cho Java type, quy tắc fallback của MyBatis cũng có thể chọn handler đó. Vì vậy, không kết luận tuyệt đối rằng thiếu `includeNullJdbcType=true` luôn làm mọi phép đọc thất bại.

Tuy nhiên, khi một kiểu Java có nhiều biểu diễn JDBC hoặc nhiều handler, không nên dựa vào một tình huống “chỉ có một handler” tình cờ. Hãy chỉ rõ đăng ký hoặc ánh xạ cần dùng và kiểm tra đúng cấu hình thực tế.

Để xử lý dữ liệu null khi ghi, vẫn cần hợp đồng nullable, thông tin `jdbcType` phù hợp khi driver cần và cách BaseTypeHandler/cấu hình `jdbcTypeForNull` xử lý tham số null. `includeNullJdbcType` không thay thế các việc đó.

## 7. Các cách đưa handler vào cấu hình

### 7.1. Đăng ký lớp và dùng metadata annotation

Trong phần `<typeHandlers>` của cấu hình MyBatis:

```xml
<typeHandlers>
    <typeHandler handler="com.example.contact.EmailAddressTypeHandler" />
</typeHandlers>
```

Cách này cho phép cơ chế đăng ký đọc metadata đã khai báo trên lớp ví dụ. Cấu hình cần được nạp vào đúng Configuration/SqlSessionFactory mà Mapper đang chạy.

### 7.2. Khai báo cặp Java/JDBC trong XML

Một phương án đăng ký cụ thể:

```xml
<typeHandlers>
    <typeHandler
        javaType="com.example.contact.EmailAddress"
        jdbcType="VARCHAR"
        handler="com.example.contact.EmailAddressTypeHandler" />
</typeHandlers>
```

Đây là một lựa chọn cấu hình khác, không phải yêu cầu đăng ký lặp lại cả hai ví dụ.

Khi khai báo trực tiếp một cặp kiểu, phải hiểu phạm vi đăng ký đó. Không mặc định rằng một đăng ký XML có `jdbcType="VARCHAR"` tự tạo thêm mọi khóa tra cứu không có JdbcType chỉ vì lớp handler cũng có annotation.

Nếu ánh xạ đọc cần một lựa chọn không có JdbcType cụ thể, hãy chọn cơ chế đăng ký phù hợp hoặc khai báo `jdbcType`/`typeHandler` trực tiếp ở ánh xạ. Kiểm thử cần xác nhận đúng nhánh cấu hình bạn thực sự sử dụng.

### 7.3. Quét package

Một lựa chọn khác:

```xml
<typeHandlers>
    <package name="com.example.contact.typehandler" />
</typeHandlers>
```

Ví dụ package này phải chứa các handler thực sự muốn được đăng ký; nếu chuyển lớp ví dụ vào đó, cần cập nhật package/tên đầy đủ tương ứng.

Quét package giúp cấu hình gọn nhưng cũng làm một lớp handler mới được thêm vào package có thể ảnh hưởng registry. Giữ package có chủ đích, tránh quét một vùng quá rộng chỉ để tiện.

Trong ứng dụng Spring Boot dùng tích hợp MyBatis, cơ chế cấu hình/quét của integration phải được nối tới đúng SqlSessionFactory. Chỉ có annotation trên một lớp hoặc một bean Spring không có nghĩa mọi factory trong ứng dụng đều tự nhận cùng đăng ký.

### 7.4. Đăng ký bằng Java

Có thể đăng ký qua Configuration được dùng để xây SqlSessionFactory:

```java
configuration.getTypeHandlerRegistry().register(
    EmailAddressTypeHandler.class
);
```

Ví dụ giả định Configuration đang được chuẩn bị và lớp handler ở trong scope import. Việc đăng ký cần diễn ra trong quy trình khởi tạo phù hợp, trước khi những ánh xạ phụ thuộc được xây dựng/sử dụng theo thiết kế.

Không thay đổi registry theo từng request để chọn tenant hoặc định dạng đầu ra. Đó là trạng thái cấu hình dùng chung, không phải tham số của một lời gọi Mapper.

## 8. Ví dụ sử dụng đăng ký theo kiểu ở cả ghi và đọc

### 8.1. Schema và JavaBean

```sql
CREATE TABLE customer_contact (
    id BIGINT PRIMARY KEY,
    contact_email VARCHAR(255)
);
```

```java
package com.example.contact;

public class ContactRow {
    private Long id;
    private EmailAddress contactEmail;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public EmailAddress getContactEmail() { return contactEmail; }
    public void setContactEmail(EmailAddress contactEmail) {
        this.contactEmail = contactEmail;
    }
}
```

`EmailAddress` không cần được ánh xạ như một association có các cột con. TypeHandler chịu trách nhiệm biến một giá trị cột thành đối tượng giá trị đó.

### 8.2. Mapper interface

```java
package com.example.contact;

import org.apache.ibatis.annotations.Param;

public interface ContactMapper {
    int insert(ContactRow row);

    ContactRow findById(@Param("id") Long id);
}
```

### 8.3. Mapper XML

Ví dụ này giả định handler đã được đăng ký theo cách dùng metadata annotation ở phần trước, gồm `includeNullJdbcType=true`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.contact.ContactMapper">

    <resultMap id="contactRowMap"
               type="com.example.contact.ContactRow"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="contactEmail"
                column="contact_email"
                javaType="com.example.contact.EmailAddress" />
    </resultMap>

    <insert id="insert">
        INSERT INTO customer_contact (id, contact_email)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{contactEmail,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="contactRowMap">
        SELECT id, contact_email
        FROM customer_contact
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

Chiều ghi biết `contactEmail` có kiểu Java cụ thể từ JavaBean và có JdbcType VARCHAR. Chiều đọc trong resultMap công bố EmailAddress nhưng không chỉ rõ JdbcType, minh họa lý do cần quan tâm khóa đăng ký không có JdbcType.

Không nên sao chép cách bỏ JdbcType trong ví dụ sang mọi cấu hình rồi dựa vào suy đoán. Đăng ký, kiểu đích và handler thực tế phải thống nhất ở môi trường đang chạy.

## 9. Chỉ định handler ngay tại một ánh xạ

Nếu một quy tắc chỉ thuộc một cột hoặc một statement, có thể chọn handler cục bộ.

Placeholder:

```xml
#{contactEmail,
  javaType=com.example.contact.EmailAddress,
  jdbcType=VARCHAR,
  typeHandler=com.example.contact.EmailAddressTypeHandler}
```

Result mapping:

```xml
<result property="contactEmail"
        column="contact_email"
        javaType="com.example.contact.EmailAddress"
        jdbcType="VARCHAR"
        typeHandler="com.example.contact.EmailAddressTypeHandler" />
```

Các khai báo trên là những cách thay thế tại điểm sử dụng tương ứng của ví dụ. Không cần vừa đăng ký nhiều đường vừa khai báo mọi nơi nếu không có lý do rõ.

Lựa chọn cục bộ làm ý định nhìn thấy ngay tại Mapper. Nó hữu ích khi:

- Cùng kiểu Java có nhiều cách lưu theo các cột khác nhau.
- Một cột cần chuyển đổi riêng nhưng phần còn lại dùng handler thông thường.
- Muốn giới hạn ảnh hưởng khi chuyển đổi dữ liệu từng phần.

Cần xem cả hai chiều. Chỉ đặt handler ở placeholder ghi không tự bảo đảm một statement đọc với resultType khác sẽ sử dụng cùng hợp đồng chuyển đổi.

## 10. Phạm vi đăng ký nằm ở Configuration

Trong MyBatis, registry thuộc cấu hình được SqlSessionFactory sử dụng. Nhiều session được tạo từ cùng factory thường cùng dùng các ánh xạ/handler đã được cấu hình đó.

```text
Configuration A
    → TypeHandlerRegistry A
    → SqlSessionFactory A
    → các SqlSession của A

Configuration B
    → TypeHandlerRegistry B
    → SqlSessionFactory B
    → các SqlSession của B
```

Đăng ký ở A không tự có nghĩa B cũng được cấu hình giống A. Điều này quan trọng với ứng dụng nhiều datasource/factory hoặc các ngữ cảnh kiểm thử khởi tạo riêng.

Từ “toàn cục” khi nói đăng ký theo kiểu thường nên được hiểu trong Configuration liên quan, không phải một biến tĩnh duy nhất cho toàn JVM hoặc mọi dịch vụ.

Transaction không phải ranh giới đăng ký handler. Bắt đầu một giao dịch mới không tự chọn lại một bộ chuyển đổi theo nghiệp vụ nếu cấu hình vẫn như cũ.

## 11. Nhiều handler cùng một kiểu: cần quyết định rõ nơi dùng

Giả sử ứng dụng có hai cách lưu `Money`:

```text
Money ↔ DECIMAL: giá trị theo đơn vị tiền chính.
Money ↔ BIGINT: số đơn vị nhỏ nhất theo một quy tắc đã định.
```

Hai JdbcType khác nhau có thể giúp phân biệt các đăng ký, nếu mỗi cách thực sự có hợp đồng rõ và được cung cấp đúng thông tin tại điểm dùng.

Nếu resultMap chỉ biết Money mà không có JdbcType hoặc lựa chọn cục bộ, việc có nhiều cách lưu khiến ý định không còn rõ. Không mong MyBatis tự xem tên cột rồi đoán “cột này là cent, cột kia là số thập phân”.

Một trường hợp còn khó hơn:

```text
String ↔ VARCHAR cho email.
String ↔ VARCHAR cho JSON.
String ↔ VARCHAR cho văn bản thông thường.
```

Đó là cùng cặp kiểu nhưng có nhiều ý nghĩa. Registry theo kiểu không tự cung cấp một cơ chế phân biệt từng field bằng tên nghiệp vụ.

Các hướng thiết kế:

| Nhu cầu | Hướng phù hợp để cân nhắc |
| --- | --- |
| Một quy tắc cho một kiểu Java chuyên biệt | Đăng ký theo kiểu Java/JDBC |
| Một cột có quy tắc ngoại lệ | `typeHandler` ngay tại placeholder/result mapping |
| Cùng kiểu Java có nhiều định dạng lưu | Chỉ rõ JdbcType/handler theo từng hợp đồng |
| Nhiều ý nghĩa đang dùng chung String | Cân nhắc value object hoặc khai báo cục bộ |
| Muốn thay handler theo từng request | Thiết kế lại dữ liệu/Mapper, không sửa registry runtime |

Đăng ký nhiều handler cho cùng cặp có thể làm một lựa chọn thay thế lựa chọn trước theo cấu hình nạp. Không coi thứ tự quét package hoặc thứ tự khởi tạo tình cờ là một API lựa chọn nghiệp vụ ổn định.

## 12. Tránh thay handler quá rộng cho kiểu phổ biến

Một handler cho String có thể ảnh hưởng rất nhiều thuộc tính: tên sản phẩm, ghi chú, mã giao dịch, địa chỉ và nội dung khác.

Nếu handler tự cắt khoảng trắng, đổi chữ thường, mã hóa hoặc giải mã mọi String, những cột không thuộc quy tắc đó có thể bị thay đổi dữ liệu ngoài ý muốn.

Trước khi đăng ký cho một kiểu phổ biến, cần xác định:

1. Mọi thuộc tính thuộc cặp kiểu có thật sự cần cùng quy tắc không?
2. Có cột nào yêu cầu giữ nguyên dữ liệu không?
3. Có handler có sẵn hoặc đăng ký khác đang xử lý cùng cặp không?
4. Kết quả đọc từ Map/Object có đi theo đường khác không?
5. Những Mapper nào thuộc cùng Configuration sẽ chịu ảnh hưởng?

Một value object như EmailAddress giúp thu hẹp phạm vi tự nhiên. Một khai báo cục bộ giúp xử lý ngoại lệ mà không thay quy tắc chung của toàn bộ VARCHAR.

Không có nghĩa lúc nào cũng phải tạo value object mới. Quyết định nên cân bằng ý nghĩa mô hình và độ rõ của cấu hình, thay vì chỉ để tránh viết thêm vài thuộc tính XML.

## 13. JavaType không rõ và kết quả dạng Map

Khi dùng một JavaBean cụ thể, getter/setter cho biết thuộc tính có kiểu gì. Với một Map tham số chứa giá trị null, thông tin đó có thể không đủ rõ để chọn handler tùy biến nếu không có khai báo bổ sung.

Ở điểm cần thiết, có thể công bố:

```xml
#{email,
  javaType=com.example.contact.EmailAddress,
  jdbcType=VARCHAR,
  typeHandler=com.example.contact.EmailAddressTypeHandler}
```

Ví dụ này giả định Map có khóa email và hợp đồng giá trị đúng kiểu.

Chiều đọc cũng tương tự: `resultType="java.util.Map"` không công bố rằng cột contact_email phải trở thành EmailAddress. Nếu muốn một thuộc tính có kiểu chuyên biệt, DTO/resultMap rõ ràng thường dễ kiểm soát hơn mong đợi MyBatis suy ra kiểu nghiệp vụ từ tên cột.

Đăng ký handler không thay đổi schema, không tự đổi mọi String lấy từ JDBC thành EmailAddress và không tạo thuộc tính Java bị thiếu trong đối tượng nhận.

## 14. Kiểm chứng đăng ký thực tế

Các đoạn dưới đây là hướng dẫn kiểm thử trong ứng dụng, giả định schema, Mapper và framework kiểm thử đã được chuẩn bị.

### 14.1. Quan sát registry của đúng Configuration

```java
org.apache.ibatis.type.TypeHandler<EmailAddress> forVarchar =
    configuration.getTypeHandlerRegistry().getTypeHandler(
        EmailAddress.class,
        org.apache.ibatis.type.JdbcType.VARCHAR
    );

org.apache.ibatis.type.TypeHandler<EmailAddress> withoutJdbcType =
    configuration.getTypeHandlerRegistry().getTypeHandler(
        EmailAddress.class,
        null
    );

assertInstanceOf(EmailAddressTypeHandler.class, forVarchar);
assertInstanceOf(EmailAddressTypeHandler.class, withoutJdbcType);
```

Ví dụ dựa trên cách đăng ký annotation đã chọn trong bài. Nếu ứng dụng chủ động dùng hợp đồng cục bộ hoặc đăng ký theo cặp khác, kỳ vọng registry phải phản ánh cách cấu hình thực tế đó.

Kiểm tra registry chưa chứng minh statement đang dùng đúng kiểu và đường liên kết, nên vẫn cần kiểm thử qua Mapper.

### 14.2. Ghi–đọc lại một giá trị

```java
ContactRow input = new ContactRow();
input.setId(10L);
input.setContactEmail(EmailAddress.of("an.nguyen@example.test"));

assertEquals(1, mapper.insert(input));

ContactRow actual = mapper.findById(10L);
assertNotNull(actual);
assertNotNull(actual.getContactEmail());
assertEquals(
    "an.nguyen@example.test",
    actual.getContactEmail().getValue()
);
```

Để xác nhận chiều đọc thực sự qua JDBC, dùng vòng đời session/cache phù hợp với ca thử, thay vì chỉ nhìn đối tượng input còn có sẵn giá trị.

### 14.3. Nullable và các ánh xạ lân cận

Nên có thêm các ca:

- contact_email là SQL NULL thì thuộc tính EmailAddress là null.
- Dữ liệu không phù hợp hợp đồng đọc gây phản ứng đã chọn, không bị đổi sang một giá trị giả.
- Một thuộc tính String thông thường vẫn giữ nguyên dữ liệu.
- Những cột có handler riêng cục bộ dùng đúng lựa chọn đó.
- Mọi factory cần dùng handler đều được cấu hình riêng đúng cách.
- Không có hai handler cạnh tranh cùng cặp theo thứ tự nạp ngoài ý muốn.

Nếu chỉ test một handler bằng cách gọi thẳng `setNonNullParameter` với mock JDBC, chưa xác nhận registry hoặc resultMap thực sự chọn nó. Kiểm thử đơn vị hữu ích cho thuật toán chuyển đổi; kiểm thử tích hợp xác nhận đường cấu hình và driver.

## 15. Quy trình chẩn đoán khi handler không được chọn

1. Xác định statement đang chạy qua SqlSessionFactory/Configuration nào.
2. Kiểm tra lớp handler có thực sự được đăng ký hoặc được chỉ định cục bộ không.
3. Xác định kiểu Java mà parameter/result mapping đang nhìn thấy.
4. Xác định JdbcType đang được khai báo hay còn không chỉ rõ.
5. Xem annotation và cách đăng ký cụ thể có tạo đúng khóa mong muốn không.
6. Kiểm tra handler khác cùng cặp hoặc một cấu hình cục bộ khác.
7. Kiểm tra cả chiều ghi và đọc, gồm các statement trả Map/Object.
8. Dùng một ca tích hợp nhỏ để quan sát dữ liệu thực tế.

Một bảng triệu chứng:

| Hiện tượng | Điểm cần xem |
| --- | --- |
| Lớp có annotation nhưng không được gọi | Chưa được đăng ký/quét ở cấu hình thực tế |
| Ghi đúng nhưng đọc sai kiểu | Kiểu đích/resultMap và đăng ký không có JdbcType |
| Chỉ lỗi khi giá trị null | Thiếu thông tin kiểu tham số hoặc chính sách JDBC null không phù hợp |
| Thêm handler mới làm nơi cũ đổi hành vi | Cặp đăng ký bị trùng hoặc phạm vi quá rộng |
| Một datasource đúng, datasource khác sai | Hai factory không cùng đăng ký |
| Có handler EmailAddress nhưng Map vẫn chứa String | Kiểu đích không công bố EmailAddress |
| includeNullJdbcType không sửa lỗi NOT NULL | Đang nhầm khóa tra cứu với giá trị dữ liệu |
| Các field String khác bị biến đổi | Handler đã được đăng ký rộng hơn quy tắc nghiệp vụ |

Không đổi toàn cục một kiểu phổ biến chỉ để làm một ca dùng đặc thù chạy được. Chọn phạm vi khớp hợp đồng và kiểm tra các nơi có thể chịu ảnh hưởng.

## 16. Bài tập thực hành

### Bài tập 1: chọn phạm vi

Một cột lưu mã quốc gia dạng value object CountryCode, mọi cột CountryCode trong ứng dụng dùng cùng biểu diễn VARCHAR. Hãy chọn cách đăng ký và nêu khi nào vẫn cần chỉ định cục bộ.

### Bài tập 2: hai định dạng cho một kiểu

Money được lưu ở một cột DECIMAL và một cột BIGINT theo đơn vị nhỏ nhất. Đề xuất các thông tin kiểu/handler cần chỉ rõ và cách kiểm tra trường hợp resultMap không khai báo JdbcType.

### Bài tập 3: null trong hai nghĩa

Giải thích `includeNullJdbcType=true` khác gì với tham số email null và cột nullable. Viết một ca kiểm tra registry và một ca ghi–đọc SQL NULL để phân biệt hai hợp đồng.

### Bài tập 4: tránh ảnh hưởng String thông thường

Một trường JSON được biểu diễn bằng String, còn nhiều trường khác là văn bản. Chọn một cách áp dụng handler chỉ cho JSON và viết kiểm tra rằng tên/ghi chú thông thường không bị đổi.

### Bài tập 5: nhiều factory

Ứng dụng có hai SqlSessionFactory. Handler chỉ được đăng ký vào một Configuration nhưng cả hai Mapper cần dùng. Hãy xác định nguyên nhân và cách kiểm chứng từng cấu hình mà không sửa registry trong lúc request đang chạy.

## 17. Ghi nhớ

Đăng ký TypeHandler cần khớp kiểu Java, thông tin JdbcType và phạm vi sử dụng. Annotation cung cấp metadata; cấu hình thực tế quyết định handler có mặt trong registry nào, còn ánh xạ cục bộ có thể công bố lựa chọn ngay tại điểm dùng.

Phân biệt null của thông tin tra cứu với SQL NULL, tránh các handler cạnh tranh hoặc quá rộng cho kiểu phổ biến và kiểm chứng cả hai chiều qua đúng Mapper/factory. Một phạm vi rõ giúp quy tắc chuyển đổi được áp dụng đúng nơi mà không lan sang dữ liệu không liên quan.