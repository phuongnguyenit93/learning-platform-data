# Giữ bất biến của value object khi nhận dữ liệu từ cơ sở dữ liệu

## 1. Đọc được dữ liệu chưa có nghĩa là có đối tượng hợp lệ

Giả sử hệ thống quy định mã sản phẩm phải gồm chữ cái in hoa, chữ số và dấu gạch ngang, dài từ 3 đến 20 ký tự. Cơ sở dữ liệu lưu mã bằng `VARCHAR`, còn Java dùng `String`. Hai kiểu kỹ thuật này đều có thể chứa chuỗi `"abc"`, chuỗi rỗng hoặc chuỗi vượt độ dài mà nghiệp vụ cho phép.

Nếu một Mapper đọc thẳng cột thành `String`, việc chuyển đổi JDBC có thể thành công trong khi dữ liệu vẫn không thỏa quy tắc của ứng dụng. Một value object như `ProductCode` giúp biểu diễn quy tắc đó trong kiểu Java:

```text
Giá trị cột SQL
    → chuyển đổi kiểu kỹ thuật
    → kiểm tra quy tắc của ProductCode
    → tạo đối tượng hợp lệ
    → giữ nguyên giá trị sau khi tạo
```

Trong bài này, cần giữ đồng thời hai thuộc tính:

- **Quy tắc luôn đúng của đối tượng:** mọi `ProductCode` đã tạo đều thỏa định dạng được chọn.
- **Tính bất biến của trạng thái:** mã không bị sửa sau khi đối tượng đã được tạo hợp lệ.

MyBatis hỗ trợ ánh xạ cột và chuyển đổi kiểu, nhưng lớp Java vẫn cần xác định hợp đồng của mình. Constructor mapping và `TypeHandler` phải đi qua hợp đồng đó khi đưa dữ liệu từ cơ sở dữ liệu vào ứng dụng.

## 2. Value object có trách nhiệm gì?

Value object biểu diễn một giá trị có ý nghĩa trong miền bài toán. Hai đối tượng được so sánh theo giá trị thay vì dựa vào một định danh riêng của thực thể.

Ví dụ:

- `ProductCode` biểu diễn mã sản phẩm hợp lệ.
- `Money` biểu diễn số tiền cùng đơn vị tiền tệ.
- `DateRange` biểu diễn khoảng ngày có thứ tự đầu cuối hợp lệ.

Đối với `ProductCode`, các quy tắc của ví dụ được chốt như sau:

| Quy tắc | Ý nghĩa |
| --- | --- |
| Không chấp nhận `null` | Một giá trị mã đã tồn tại phải có nội dung |
| Dài từ 3 đến 20 ký tự | Giới hạn do nghiệp vụ của ví dụ quy định |
| Ký tự đầu là chữ in hoa hoặc chữ số | Không bắt đầu bằng dấu gạch ngang |
| Ký tự sau gồm `A-Z`, `0-9`, `-` | Có một dạng biểu diễn chuẩn được kiểm soát |
| Không đổi sau khi tạo | Mã dùng trong so sánh hoặc làm khóa tập hợp giữ ổn định |

Đây là quy tắc minh họa, không phải chuẩn chung cho mọi hệ thống sản phẩm. Nếu hệ thống thật cho phép chữ thường hoặc ký tự khác, phải thiết kế lại hợp đồng cho đúng nghiệp vụ.

## 3. Đặt quy tắc ở đường tạo đối tượng

Ví dụ dùng Java 17 và một record:

```java
package example.mybatis.domain;

import java.util.Objects;
import java.util.regex.Pattern;

public record ProductCode(String value) {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z0-9][A-Z0-9-]{2,19}");

    public ProductCode {
        Objects.requireNonNull(value, "product code is required");

        if (!FORMAT.matcher(value).matches()) {
            throw new IllegalArgumentException(
                "product code must contain 3..20 canonical characters");
        }
    }
}
```

`ProductCode` không có setter. Giá trị thành phần là `String`, một kiểu bất biến. Constructor chuẩn của record được bổ sung kiểm tra để không có đường tạo công khai thông thường nào bỏ qua quy tắc đó.

```java
ProductCode first = new ProductCode("BOOK-JAVA-01");
ProductCode second = new ProductCode("BOOK-JAVA-01");

System.out.println(first.equals(second)); // true
System.out.println(first.value());        // BOOK-JAVA-01
```

Các trường hợp sau bị từ chối:

```java
new ProductCode(null);
new ProductCode("");
new ProductCode("ab");
new ProductCode("book-java-01");
new ProductCode(" BOOK-JAVA-01 ");
```

Ví dụ chủ động từ chối dữ liệu không đúng dạng chuẩn. Nó không tự cắt khoảng trắng hoặc chuyển chữ hoa trong lúc đọc cơ sở dữ liệu.

### Vì sao không tự sửa chuỗi khi đọc?

Chuẩn hóa có thể là quyết định nghiệp vụ hợp lệ, nhưng phải được lựa chọn rõ ràng. Nếu cơ sở dữ liệu đã chứa hai mã `"abc"` và `"ABC"`, việc tự đổi cả hai thành `"ABC"` khi đọc có thể làm hai giá trị khác nhau trở thành một trong ứng dụng.

Một chính sách an toàn cho ví dụ này là chuẩn hóa ở đường nhận đầu vào có kiểm soát, lưu dạng chuẩn vào cơ sở dữ liệu, và từ chối dữ liệu lưu trữ không thỏa hợp đồng. Nếu cần chuyển đổi dữ liệu lịch sử, thực hiện bằng quy trình sửa dữ liệu riêng có kiểm tra xung đột.

## 4. Kết nối một cột với value object bằng `TypeHandler`

`VARCHAR` là dạng lưu trữ, còn `ProductCode` là kiểu ứng dụng. Một `TypeHandler` làm cầu nối cho một giá trị cột:

```java
package example.mybatis.persistence;

import example.mybatis.domain.ProductCode;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ProductCodeTypeHandler
        extends BaseTypeHandler<ProductCode> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement,
            int index,
            ProductCode parameter,
            JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.value());
    }

    @Override
    public ProductCode getNullableResult(
            ResultSet resultSet,
            String columnName) throws SQLException {
        return createValue(resultSet.getString(columnName));
    }

    @Override
    public ProductCode getNullableResult(
            ResultSet resultSet,
            int columnIndex) throws SQLException {
        return createValue(resultSet.getString(columnIndex));
    }

    @Override
    public ProductCode getNullableResult(
            CallableStatement statement,
            int columnIndex) throws SQLException {
        return createValue(statement.getString(columnIndex));
    }

    private static ProductCode createValue(String raw)
            throws SQLException {
        if (raw == null) {
            return null;
        }

        try {
            return new ProductCode(raw);
        } catch (IllegalArgumentException exception) {
            throw new SQLException(
                "Database returned an invalid product code", exception);
        }
    }
}
```

Điểm quyết định nằm ở `new ProductCode(raw)`: dữ liệu đọc từ cơ sở dữ liệu đi qua cùng constructor kiểm tra hợp đồng như dữ liệu do ứng dụng tự tạo.

Handler không gán thẳng vào trường nội bộ, không tạo một `ProductCode` rỗng rồi điền dần, và không biến chuỗi sai thành một mã mặc định. Ngoại lệ có nguyên nhân gốc để phục vụ chẩn đoán; thông báo trong ví dụ không chép nguyên dữ liệu cột vào log.

Handler trên chưa được đăng ký toàn cục. Phần tiếp theo chỉ định nó tường minh ở ánh xạ cần dùng để làm rõ phạm vi áp dụng.

## 5. Ánh xạ mô hình đọc qua constructor

Giả sử có bảng:

```sql
CREATE TABLE product (
    id           BIGINT       PRIMARY KEY,
    product_code VARCHAR(20)  NOT NULL,
    title        VARCHAR(200) NOT NULL
);
```

Mô hình đọc giữ `ProductCode` thay cho chuỗi thô:

```java
package example.mybatis.readmodel;

import example.mybatis.domain.ProductCode;
import java.util.Objects;

public record ProductCard(Long id, ProductCode code, String title) {
    public ProductCard {
        Objects.requireNonNull(id, "id is required");
        Objects.requireNonNull(code, "code is required");
        Objects.requireNonNull(title, "title is required");

        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        if (title.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
    }
}
```

Mapper XML:

```xml
<resultMap id="productCardMap"
           type="example.mybatis.readmodel.ProductCard"
           autoMapping="false">
    <constructor>
        <idArg column="product_id"
               javaType="java.lang.Long"/>
        <arg column="product_code"
             javaType="example.mybatis.domain.ProductCode"
             typeHandler="example.mybatis.persistence.ProductCodeTypeHandler"/>
        <arg column="product_title"
             javaType="java.lang.String"/>
    </constructor>
</resultMap>

<select id="findCardById" resultMap="productCardMap">
    SELECT id AS product_id,
           product_code,
           title AS product_title
    FROM product
    WHERE id = #{id}
</select>
```

Một phương thức Mapper tương ứng:

```java
ProductCard findCardById(@Param("id") Long id);
```

Phương thức này đặt trong Mapper interface có namespace XML phù hợp và import `org.apache.ibatis.annotations.Param`.

Luồng dựng kết quả là:

```text
product_code = "BOOK-JAVA-01"
    → ProductCodeTypeHandler
    → new ProductCode("BOOK-JAVA-01")
    → ProductCode hợp lệ
    → constructor ProductCard(id, code, title)
    → ProductCard hợp lệ
```

Có hai tầng kiểm tra khác nhau. `ProductCode` bảo đảm quy tắc riêng của mã. `ProductCard` bảo đảm mã là bắt buộc trong mô hình đọc này, cùng các yêu cầu đối với `id` và `title`.

Việc dùng constructor tường minh cũng thể hiện rõ cách MyBatis tạo đối tượng. Chỉ bỏ setter mà không kiểm soát cách ánh xạ chưa phải bằng chứng rằng mọi giá trị đều đã đi qua constructor nghiệp vụ mong muốn.

## 6. Phân biệt SQL `NULL`, dữ liệu sai và không có hàng

Ba trường hợp cần được xử lý riêng:

| Trường hợp | Cách hiểu trong ví dụ |
| --- | --- |
| Không tìm thấy hàng sản phẩm | Phương thức trả một đối tượng có thể trả `null`; không có `ProductCard` được tạo |
| Có hàng nhưng `product_code` là SQL `NULL` | Handler trả `null`; constructor `ProductCard` từ chối vì mã là bắt buộc |
| Có hàng với mã `"book-01"` | Handler gọi constructor `ProductCode`; dữ liệu bị từ chối vì sai hợp đồng |

`ProductCodeTypeHandler` nhận `null` từ `getString` khi cột SQL là `NULL` và trả `null` về cơ chế ánh xạ. Nó không tạo một value object chứa `null`. Mô hình bao ngoài quyết định trường đó có bắt buộc hay không.

Một phép `LEFT JOIN` có thể sinh `NULL` dù cột của bảng gốc được khai báo `NOT NULL`. Vì vậy, hợp đồng mô hình đọc phải phù hợp với kết quả SQL thực tế. Nếu quan hệ là tùy chọn, có thể cần mô hình cho phép vắng mặt hoặc ánh xạ đối tượng con phù hợp.

Không dùng `COALESCE(product_code, 'UNKNOWN')` chỉ để vượt qua constructor nếu `'UNKNOWN'` không có nghĩa được nghiệp vụ chấp nhận. Một giá trị mặc định có thể che việc thiếu dữ liệu và làm ứng dụng coi thông tin suy đoán là dữ liệu thật.

## 7. Quy tắc nhiều cột cần được kiểm tra cùng nhau

Một `TypeHandler` cho `ProductCode` phù hợp với một giá trị cột. Với value object như `Money(amount, currency)` hoặc `DateRange(start, end)`, tính hợp lệ phụ thuộc nhiều giá trị.

Ví dụ:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start is required");
        Objects.requireNonNull(end, "end is required");

        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                "end must not be before start");
        }
    }
}
```

Hai `TypeHandler<LocalDate>` riêng lẻ chỉ chuyển đổi từng ngày. Chúng không tự kiểm tra quan hệ `end >= start`. Cần có một bước dựng `DateRange` nhận cả hai giá trị và áp dụng quy tắc chung.

Tùy mô hình, bước đó có thể nằm trong constructor của một đối tượng được ánh xạ bằng `resultMap`, hoặc một bước chuyển projection sang đối tượng nghiệp vụ. Không nên cố nhét toàn bộ hàng kết quả vào một handler vốn được dùng để xử lý một cột nếu cấu trúc lưu trữ không phù hợp.

## 8. Bảo vệ dữ liệu có thể thay đổi sau khi tạo

Một lớp không có setter vẫn có thể bị thay đổi gián tiếp nếu giữ tham chiếu đến mảng, collection hoặc đối tượng con có thể sửa.

### 8.1. Mảng cần bản sao ở cả hai chiều

Ví dụ một value object biểu diễn nội dung nhị phân:

```java
import java.util.Arrays;
import java.util.Objects;

public final class BinaryValue {
    private final byte[] bytes;

    public BinaryValue(byte[] bytes) {
        Objects.requireNonNull(bytes, "bytes are required");
        this.bytes = bytes.clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BinaryValue that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

Bản sao trong constructor ngăn bên cung cấp mảng sửa trạng thái bên trong sau khi tạo. Bản sao ở phương thức đọc ngăn bên nhận sửa chính mảng nội bộ. So sánh và hash được tính theo nội dung mảng vì đây là giá trị cần biểu diễn.

Nếu chỉ dùng record `BinaryValue(byte[] bytes)` mặc định, record không tự sao chép mảng và cũng không tự chuyển phép so sánh mảng thành so sánh nội dung. Cần thiết kế thêm nếu muốn đạt hợp đồng như ví dụ trên.

### 8.2. Collection cần xét cả phần tử

Với một danh sách chuỗi, có thể tạo bản sao không cho sửa:

```java
this.labels = List.copyOf(labels);
```

Cách này có hợp đồng riêng, trong đó không chấp nhận phần tử `null`. Nó cũng không sao chép sâu các phần tử. Nếu danh sách chứa những đối tượng có thể thay đổi, việc không cho thêm hoặc xóa phần tử chưa đủ bảo đảm trạng thái toàn bộ cấu trúc bất biến.

Khi thiết kế đối tượng nhận từ MyBatis, hãy xem mọi đường đưa tham chiếu vào và trả tham chiếu ra, thay vì chỉ kiểm tra xem lớp có setter hay không.

## 9. Cơ sở dữ liệu và Java cùng bảo vệ hợp đồng

Ràng buộc cơ sở dữ liệu như `NOT NULL`, `UNIQUE`, `CHECK` hoặc khóa ngoại giúp ngăn dữ liệu sai tại nơi lưu trữ. Constructor và value object bảo vệ ứng dụng khi dữ liệu đến từ nhiều nguồn khác nhau.

Không nên suy rằng đã có kiểm tra Java thì cơ sở dữ liệu không cần ràng buộc. Một tác vụ nhập dữ liệu, công cụ quản trị hoặc ứng dụng khác có thể ghi trực tiếp vào bảng. Ngược lại, một ràng buộc SQL chưa chắc diễn đạt toàn bộ quy tắc của mô hình Java.

Với mã sản phẩm, cần đối chiếu thêm:

- Độ dài và tập ký tự mà cột có thể lưu.
- Quy tắc so sánh chữ hoa, chữ thường của cơ sở dữ liệu.
- Ràng buộc duy nhất nếu mã phải là duy nhất theo nghiệp vụ.
- Hợp đồng chuẩn hóa ở các đường ghi.
- Dữ liệu lịch sử trước khi áp dụng value object mới.

Khi phát hiện dữ liệu vi phạm trong lúc đọc, không tự cập nhật cơ sở dữ liệu trong constructor hay `TypeHandler`. Các thành phần này nên tạo và chuyển đổi giá trị một cách có thể dự đoán. Việc sửa dữ liệu cần một thao tác ghi riêng với giao dịch và thẩm quyền phù hợp.

## 10. Bất biến không đồng nghĩa dữ liệu luôn mới

`ProductCode` và `ProductCard` có thể bất biến trong bộ nhớ, nhưng kết quả truy vấn vẫn chịu tác động của thời điểm đọc, mức cô lập giao dịch và cache.

Một bản ghi sản phẩm có thể đổi tên sau khi ứng dụng đã nhận `ProductCard`. Đối tượng hiện có tiếp tục chứa tên cũ theo hợp đồng snapshot của nó. Nếu cần dữ liệu mới, phải xác định khi nào truy vấn lại và cách xử lý cache.

Tính bất biến giúp tránh việc nhiều nơi cùng sửa một đối tượng kết quả. Nó không làm cho `SqlSession` trở thành thành phần có thể chia sẻ giữa các luồng, và không tự giải quyết cập nhật đồng thời trong cơ sở dữ liệu.

Với mô hình cập nhật, ứng dụng có thể dùng lệnh ghi riêng, khóa lạc quan hoặc ranh giới giao dịch phù hợp. Không cần làm đối tượng đọc thay đổi được chỉ để giải quyết những vấn đề thuộc thao tác ghi.

## 11. Các tình huống nên tự kiểm tra

| Tình huống | Kết quả mong đợi theo hợp đồng ví dụ |
| --- | --- |
| Đọc `BOOK-JAVA-01` | Tạo `ProductCode` hợp lệ |
| Đọc mã chữ thường | Thao tác ánh xạ thất bại, giữ nguyên nguyên nhân để chẩn đoán |
| Đọc chuỗi có khoảng trắng thừa | Bị từ chối theo quy tắc dạng chuẩn đã chọn |
| Đọc `NULL` cho mã bắt buộc của `ProductCard` | Không tạo được mô hình đọc hợp lệ |
| Hai `ProductCode` có cùng giá trị | `equals` và `hashCode` nhất quán theo giá trị |
| Ghi `ProductCode` làm tham số SQL | Handler đưa dạng biểu diễn chuẩn vào `PreparedStatement` |
| Sửa mảng gốc sau khi tạo `BinaryValue` | Nội dung đã giữ trong value object không đổi |
| Sửa mảng nhận từ `BinaryValue.bytes()` | Nội dung bên trong value object không đổi |
| Cơ sở dữ liệu cập nhật sau một lần đọc | Đối tượng cũ vẫn là snapshot; cần quyết định đọc mới riêng |

Đây là các tình huống để xây bài thực hành hoặc kiểm thử ở giai đoạn phù hợp. Khi đọc lỗi, cần xác định rõ lỗi nằm ở SQL, chuyển đổi JDBC, quy tắc value object hay mô hình bao ngoài trước khi sửa cấu hình.

## 12. Các câu hỏi khi thiết kế ánh xạ

- Mỗi value object biểu diễn giá trị nghiệp vụ nào, và quy tắc hợp lệ cụ thể là gì?
- Dữ liệu đi qua constructor hoặc factory có kiểm tra hợp đồng khi được đọc từ SQL không?
- Trường hợp `NULL` có được phân biệt với một giá trị sai định dạng không?
- Có bước nào tự sửa dữ liệu mà chưa được nghiệp vụ chấp nhận không?
- Các tham chiếu có thể thay đổi đã được sao chép hoặc bao bọc đúng cách chưa?
- `equals` và `hashCode` có phản ánh giá trị cần biểu diễn không?
- Ràng buộc cơ sở dữ liệu, đường ghi và đường đọc có cùng cách hiểu về dạng chuẩn không?

Giữ hợp đồng ở đường tạo đối tượng và kiểm soát các tham chiếu sau khi tạo giúp value object tiếp tục đáng tin cậy khi nguồn dữ liệu là cơ sở dữ liệu. Trong MyBatis, ánh xạ constructor và `TypeHandler` là hai điểm thích hợp để nối dữ liệu SQL với thiết kế đó.
