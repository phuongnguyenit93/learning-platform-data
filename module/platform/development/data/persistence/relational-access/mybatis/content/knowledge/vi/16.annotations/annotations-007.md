# Ánh xạ constructor bằng @ConstructorArgs và @Arg

Đối tượng bất biến thường được tạo với đầy đủ dữ liệu ngay trong constructor và không cung cấp setter. Với MyBatis, `@ConstructorArgs` và `@Arg` cho phép mô tả cách đọc các cột SQL để tạo bộ tham số cho constructor đó.

Cách ánh xạ này giúp giữ được thiết kế Java yêu cầu đối tượng hợp lệ ngay từ lúc khởi tạo, đồng thời vẫn chủ động viết SQL và quy định rõ kiểu dữ liệu tại ranh giới JDBC.

## 1. Ánh xạ thuộc tính khác ánh xạ constructor

Với một JavaBean, quá trình ánh xạ có thể được hình dung là:

```text
Tạo đối tượng
    -> Gán id
    -> Gán displayName
    -> Gán unitPrice
```

Với constructor mapping, luồng là:

```text
Đọc id, display_name, unit_price
    -> Chuyển thành Long, String, BigDecimal
    -> Gọi constructor với toàn bộ tham số
    -> Nhận đối tượng đã được khởi tạo
```

`@Result(property = "displayName", ...)` mô tả thuộc tính đích. Ngược lại, `@Arg(column = "display_name", ...)` trong `@ConstructorArgs` mô tả một tham số dùng để gọi constructor. Khi cần làm rõ thứ tự và kiểu của bộ tham số khởi tạo, hãy dùng các annotation dành cho constructor thay vì dựa vào khả năng ánh xạ thuộc tính bằng phản chiếu.

## 2. Một lớp bất biến hoàn chỉnh

Giả sử bảng `product` có các cột `id`, `display_name`, `unit_price`. Mô hình Java là:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String displayName;
    private final BigDecimal unitPrice;

    public ProductSnapshot(
            Long id,
            String displayName,
            BigDecimal unitPrice) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.displayName = Objects.requireNonNull(
                displayName, "displayName is required");
        this.unitPrice = Objects.requireNonNull(
                unitPrice, "unitPrice is required");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must not be negative");
        }
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }
}
```

Lớp không có constructor rỗng và không có setter. Các thành phần `Long`, `String`, `BigDecimal` cũng là những kiểu bất biến, nên người gọi không thể sửa nội dung của chúng để làm thay đổi trạng thái bên trong snapshot.

Nếu mô hình chứa danh sách, mảng hoặc đối tượng mutable, chỉ dùng `final` là chưa đủ. Constructor còn cần kiểm soát tham chiếu được lưu, chẳng hạn sao chép dữ liệu đầu vào thích hợp. Constructor mapping giúp tạo đối tượng; nó không tự làm toàn bộ đồ thị đối tượng trở nên bất biến.

## 3. Khai báo @ConstructorArgs theo thứ tự

Mapper cho lớp trên:

```java
package example.persistence;

import example.model.ProductSnapshot;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE id = #{id}
        """)
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "display_name", javaType = String.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    ProductSnapshot findById(@Param("id") long id);
}
```

Ví dụ dùng text block, có từ Java 15; phần kiểm tra chuỗi trong mô hình dùng `String.isBlank()`, có từ Java 11. Với dự án Java cũ hơn, cần thay cú pháp hoặc API tương ứng.

Các `@Arg` không khai báo `name` trong ví dụ được sắp theo đúng thứ tự của constructor:

| Vị trí | Cột kết quả | Kiểu Java | Tham số constructor |
| --- | --- | --- | --- |
| 1 | `id` | `Long` | `id` |
| 2 | `display_name` | `String` | `displayName` |
| 3 | `unit_price` | `BigDecimal` | `unitPrice` |

Thứ tự các cột trong `SELECT` không bắt buộc giống thứ tự tham số, vì từng `@Arg` đọc theo nhãn cột đã khai báo. Điều cần khớp là thứ tự bộ đối số constructor khi không dùng tên tham số để sắp lại.

Không cần thêm constructor không tham số chỉ để MyBatis tạo được lớp này. Constructor hiện có chính là hợp đồng khởi tạo được mapper sử dụng.

## 4. Hiểu các thuộc tính của @Arg

| Thuộc tính | Vai trò |
| --- | --- |
| `column` | Cột hoặc alias được đọc từ kết quả SQL |
| `javaType` | Kiểu Java của tham số constructor |
| `name` | Tên tham số constructor để ánh xạ theo tên khi có metadata phù hợp |
| `id` | Đánh dấu tham số thuộc thành phần định danh của đối tượng |
| `jdbcType` | Chỉ rõ kiểu JDBC khi cần cho quy tắc xử lý dữ liệu |
| `typeHandler` | Chỉ rõ handler chuyển giá trị JDBC sang kiểu Java |
| `select` | Chỉ định statement đọc một giá trị hoặc đối tượng liên quan |
| `resultMap` | Tham chiếu result map cho nhu cầu ánh xạ lồng nhau phù hợp |

`id = true` ở `@Arg` không phải khai báo khóa chính cho bảng. Nó cũng không làm SQL tự loại trùng hay chỉ trả một dòng. Thông tin này đánh dấu thành phần định danh trong result mapping, có ý nghĩa với cách MyBatis tổ chức các ánh xạ liên quan.

`name` không phải tên cột. Ví dụ, cột `display_name` có thể được dùng cho tham số Java tên `displayName`:

```java
@Arg(
    name = "displayName",
    column = "display_name",
    javaType = String.class
)
```

Hai tên nằm ở hai phía khác nhau của hợp đồng: `column` thuộc kết quả SQL, còn `name` thuộc constructor Java.

## 5. javaType phải khớp constructor thực tế

Hai chữ ký sau khác nhau:

```java
ProductSnapshot(Long id, String displayName, BigDecimal unitPrice)
```

```java
ProductSnapshot(long id, String displayName, BigDecimal unitPrice)
```

Trong annotation Java, khai báo tương ứng cũng khác:

```java
@Arg(column = "id", javaType = Long.class)
```

```java
@Arg(column = "id", javaType = long.class)
```

MyBatis dùng thông tin kiểu để xác định và gọi constructor. Không nên dựa vào việc Java có thể boxing hoặc unboxing trong một lời gọi viết tay để giả định cơ chế phản chiếu sẽ tự chọn một constructor khác kiểu.

Ví dụ ánh xạ khai báo `Long.class` nhưng lớp chỉ có constructor nhận `long` có thể thất bại khi tìm constructor phù hợp. Đây là lỗi chữ ký khởi tạo, khác với lỗi SQL `NULL` không thể đi vào primitive.

Khác XML mapper, `javaType` trong `@Arg` nhận class literal của Java. Viết `long.class` hoặc `Long.class`, không dùng chuỗi alias XML như `_long`.

Với lớp có nhiều constructor overload, việc khai báo rõ bộ kiểu tham số càng quan trọng. Khi mục đích là tạo một đối tượng nghiệp vụ cụ thể, nên chọn một constructor khởi tạo rõ ràng và giữ mapping đồng bộ với nó.

## 6. Sai thứ tự có thể không gây lỗi ngay

Nếu các tham số có kiểu khác nhau, sai thứ tự thường làm MyBatis không tìm được constructor. Nhưng khi nhiều tham số có cùng kiểu, mapping vẫn có thể chạy và tạo dữ liệu sai.

Ví dụ constructor:

```java
public PersonName(String firstName, String lastName) {
    this.firstName = firstName;
    this.lastName = lastName;
}
```

Nếu các `@Arg` được khai báo lần lượt là `last_name`, `first_name`, cả hai vẫn là `String`. Constructor có thể được gọi bình thường nhưng tên và họ bị đảo.

Vì vậy, một kiểm thử chỉ xác nhận “không ném ngoại lệ” chưa đủ. Cần kiểm tra từng giá trị đi đúng vào từng thành phần của đối tượng.

Với ánh xạ theo thứ tự, khi đổi thứ tự tham số constructor, phải cập nhật mapping cùng lúc. Việc tên thuộc tính và getter vẫn giữ nguyên không bảo vệ được bộ đối số đã bị đổi thứ tự.

## 7. Ánh xạ theo tên bằng name

Khi muốn khai báo `@Arg` không phụ thuộc thứ tự viết annotation, có thể dùng tên tham số constructor. Điều kiện là MyBatis phải biết tên thực sự của các tham số.

Hai cách phổ biến cung cấp tên là:

1. Biên dịch Java với tùy chọn `-parameters` và sử dụng cấu hình `useActualParamName` phù hợp.
2. Đặt `@Param` của MyBatis trực tiếp lên các tham số constructor.

Chỉ viết tên biến trong file `.java` chưa bảo đảm tên đó được giữ trong bytecode theo cách MyBatis cần. Đây là điểm dễ bị bỏ sót khi mã chạy ở máy phát triển nhưng hỏng sau khi đổi cấu hình build.

Nếu dùng `-parameters` cho constructor `ProductSnapshot` ban đầu, mapping có thể viết theo thứ tự khác nhưng vẫn chỉ rõ đầy đủ tên:

```java
@ConstructorArgs({
    @Arg(name = "unitPrice", column = "unit_price",
         javaType = BigDecimal.class),
    @Arg(name = "id", id = true, column = "id",
         javaType = Long.class),
    @Arg(name = "displayName", column = "display_name",
         javaType = String.class)
})
```

MyBatis có metadata tên phù hợp để sắp các giá trị về đúng chữ ký constructor. Nên đặt tên cho toàn bộ bộ tham số thay vì trộn một phần có tên, một phần chỉ dựa vào vị trí.

Nếu chọn cách khai báo trực tiếp bằng `@Param`, thay chữ ký constructor trong lớp bằng dạng dưới, đồng thời thêm import `org.apache.ibatis.annotations.Param`:

```java
public ProductSnapshot(
        @Param("id") Long id,
        @Param("displayName") String displayName,
        @Param("unitPrice") BigDecimal unitPrice) {
    this.id = Objects.requireNonNull(id, "id is required");
    this.displayName = Objects.requireNonNull(
            displayName, "displayName is required");
    this.unitPrice = Objects.requireNonNull(
            unitPrice, "unitPrice is required");

    if (displayName.isBlank()) {
        throw new IllegalArgumentException("displayName must not be blank");
    }
    if (unitPrice.signum() < 0) {
        throw new IllegalArgumentException("unitPrice must not be negative");
    }
}
```

Cách này làm mô hình Java phụ thuộc vào annotation MyBatis. Nếu dự án muốn giữ mô hình độc lập với framework, có thể chọn metadata `-parameters` hoặc tiếp tục ánh xạ theo thứ tự với một hợp đồng được kiểm thử rõ ràng.

`@Param` trên tham số phương thức mapper và `@Param` trên tham số constructor phục vụ hai điểm khác nhau: cái đầu đặt tên dữ liệu đầu vào SQL, cái sau hỗ trợ nhận diện đối số khởi tạo khi dùng named constructor mapping.

## 8. SQL NULL và điều kiện hợp lệ của constructor

Giả sử SQL trả dòng:

```text
id = 42
display_name = "Bàn phím"
unit_price = NULL
```

Với mapper ban đầu, bộ tham số trở thành:

```text
[42L, "Bàn phím", null]
```

Constructor `ProductSnapshot` từ chối giá thiếu. Lệnh truy vấn thất bại và lỗi khởi tạo có thể được bọc qua các lớp ngoại lệ của MyBatis hoặc lớp tích hợp Spring. Khi chẩn đoán, cần xem nguyên nhân bên trong để tìm điều kiện nào bị vi phạm.

Không nên xóa kiểm tra trong constructor chỉ để truy vấn đi qua. Hãy quyết định ý nghĩa dữ liệu:

| Ý nghĩa của giá trị thiếu | Cách xử lý phù hợp |
| --- | --- |
| Dữ liệu sai vì sản phẩm bắt buộc có giá | Giữ lỗi, sửa dữ liệu và luồng ghi |
| Giá chưa được xác định ở giai đoạn nháp | Dùng mô hình đọc hoặc kiểu trạng thái biểu diễn được việc chưa có giá |
| Nghiệp vụ có mặc định hợp lệ | Chuẩn hóa bằng SQL hoặc bước chuyển đổi có quy tắc rõ |

`COALESCE(unit_price, 0)` chỉ hợp lý nếu thiếu giá được định nghĩa là giá bằng không. Nếu `NULL` nghĩa là “chưa có giá”, thay bằng `0` tạo một đối tượng hợp lệ về kiểu nhưng sai về thông tin.

`jdbcType` không tạo giá trị mặc định. `callSettersOnNulls` cũng không giải quyết constructor vì nó liên quan tới gán thuộc tính, không làm một tham số bắt buộc tự có dữ liệu.

Cần phân biệt không có dòng và có dòng chứa `NULL`. Với phương thức mapper trả một đối tượng, không có dòng thường cho kết quả `null` mà không gọi constructor. Một dòng có toàn bộ giá trị ánh xạ là null còn có thể được xử lý tùy `returnInstanceForEmptyRow` và đường ánh xạ. Không nên coi kiểm tra trong constructor là bằng chứng rằng mọi dòng SQL luôn được khởi tạo và kiểm tra; truy vấn sản phẩm nên trả cả mã định danh thực sự có giá trị.

## 9. Ánh xạ record

Record phù hợp với constructor mapping vì các thành phần được truyền qua canonical constructor. Ví dụ dùng Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductRecord(
        Long id,
        String displayName,
        BigDecimal unitPrice) {

    public ProductRecord {
        Objects.requireNonNull(id, "id is required");
        Objects.requireNonNull(displayName, "displayName is required");
        Objects.requireNonNull(unitPrice, "unitPrice is required");
    }
}
```

Mapper có thể khai báo tường minh theo thứ tự canonical constructor:

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE id = #{id}
    """)
@ConstructorArgs({
    @Arg(id = true, column = "id", javaType = Long.class),
    @Arg(column = "display_name", javaType = String.class),
    @Arg(column = "unit_price", javaType = BigDecimal.class)
})
example.model.ProductRecord findRecordById(@Param("id") long id);
```

Đoạn phương thức này có thể đặt trong mapper đã có các import của ví dụ đầu. Tên accessor của record là `id()`, `displayName()`, `unitPrice()`; không cần tạo setter hoặc getter theo mẫu JavaBean chỉ để dùng constructor mapping.

MyBatis còn có các cơ chế tự động suy luận constructor trong những cấu hình phù hợp. Khi đã chọn `@ConstructorArgs` tường minh, nên đọc mapping theo chính bộ cột và kiểu đã khai báo, tránh giả định cấu hình auto mapping sẽ sửa một chữ ký sai.

## 10. Constructor có một đối tượng liên quan

`@Arg` có thể nhận đối tượng được tải bởi một statement khác thông qua `select`. Ví dụ dùng hai record, mỗi public record nằm trong file Java riêng:

```java
package example.model;

public record CategorySnapshot(Long id, String name) {
}
```

```java
package example.model;

public record ProductWithCategory(
        Long id,
        String displayName,
        CategorySnapshot category) {
}
```

Mapper đọc nhóm:

```java
package example.persistence;

import example.model.CategorySnapshot;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CategoryMapper {

    @Select("SELECT id, name FROM category WHERE id = #{id}")
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "name", javaType = String.class)
    })
    CategorySnapshot findById(@Param("id") long id);
}
```

Trong mapper sản phẩm:

```java
@Select("""
    SELECT id, display_name, category_id
    FROM product
    WHERE id = #{id}
    """)
@ConstructorArgs({
    @Arg(id = true, column = "id", javaType = Long.class),
    @Arg(column = "display_name", javaType = String.class),
    @Arg(
        column = "category_id",
        javaType = example.model.CategorySnapshot.class,
        select = "example.persistence.CategoryMapper.findById"
    )
})
example.model.ProductWithCategory findWithCategoryById(
        @Param("id") long id);
```

Giá trị `category_id` là đầu vào cho truy vấn nhóm; đối tượng `CategorySnapshot` trả về trở thành đối số thứ ba của constructor `ProductWithCategory`. Vì vậy, `javaType` của `@Arg` này là `CategorySnapshot.class`, không phải `Long.class` chỉ vì cột đầu vào là một khóa số.

Cả hai mapper phải được đăng ký trong cùng cấu hình. Record ví dụ cho phép `category` vắng mặt; nếu mô hình nghiệp vụ không cho phép điều đó, constructor cần kiểm tra và ứng dụng phải xác định cách xử lý khi quan hệ không tồn tại.

Nested select có thể phát sinh thêm truy vấn cho từng khóa quan hệ, đặc biệt khi đọc danh sách. Với nhiều khóa khác nhau, thiết kế có thể dẫn tới N+1. Constructor mapping không loại được chi phí đó; cần cân nhắc projection join, tải theo lô hoặc result map phù hợp với tập dữ liệu cần dùng.

## 11. TypeHandler vẫn tham gia trước khi constructor được gọi

Constructor nhận giá trị Java sau bước chuyển đổi từ JDBC. Nếu một cột cần quy tắc chuyển đổi riêng, có thể chỉ định handler trong `@Arg`:

```java
@Arg(
    column = "status_code",
    javaType = ProductStatus.class,
    typeHandler = ProductStatusTypeHandler.class
)
```

Đoạn cấu hình này minh họa trường hợp ứng dụng đã định nghĩa `ProductStatus`, `ProductStatusTypeHandler` và một constructor có tham số tương ứng. Các lớp đó không phải kiểu có sẵn của MyBatis.

Handler phải giữ đúng ý nghĩa dữ liệu, bao gồm `NULL` và mã không hợp lệ. Ví dụ, nếu handler đọc SQL `NULL` bằng một getter JDBC primitive rồi trả `0` mà không kiểm tra `wasNull()`, constructor sẽ chỉ thấy số `0`. Một kiểm tra `requireNonNull` không thể phát hiện thông tin thiếu đã bị bước chuyển đổi làm mất.

Do đó, hãy xem pipeline đầy đủ:

```text
SQL projection
    -> Giá trị JDBC
    -> TypeHandler
    -> Bộ tham số constructor
    -> Điều kiện hợp lệ của đối tượng
```

Mỗi bước cần bảo toàn thông tin hoặc chuyển đổi theo một quy tắc được chấp nhận, thay vì để constructor gánh trách nhiệm sửa mọi sai lệch từ các bước trước.

## 12. Đăng ký và sử dụng mapper

Các annotation được MyBatis xử lý khi mapper được đăng ký. Có thể đăng ký qua `Configuration.addMapper(ProductMapper.class)` trong ứng dụng dùng MyBatis trực tiếp, hoặc qua cơ chế mapper scanning của tích hợp Spring.

Khi đã có `SqlSessionFactory` được cấu hình, lời gọi với MyBatis trực tiếp có dạng:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductSnapshot product = mapper.findById(42L);

    if (product != null) {
        System.out.println(product.getDisplayName());
    }
}
```

Trong Spring, ứng dụng thường inject mapper để thành phần tích hợp quản lý session và giao dịch. Không cần tự tạo lớp triển khai mapper hoặc tự gọi constructor thay cho MyBatis trong mã truy xuất dữ liệu.

Một bài kiểm thử tự gọi `new ProductSnapshot(...)` giúp kiểm tra constructor nhưng chưa xác minh mapping. Muốn xác minh annotation, phải gọi mapper thật để đi qua SQL, JDBC và quá trình tạo đối tượng.

## 13. Các lỗi thường gặp và cách kiểm tra

| Biểu hiện | Nguyên nhân cần đối chiếu |
| --- | --- |
| Không tìm được constructor phù hợp | Số lượng, thứ tự hoặc kiểu `@Arg` không khớp chữ ký |
| Named mapping không nhận diện được constructor | Sai `name`, thiếu metadata tên hoặc tên không khớp với `@Param` trên constructor |
| Lỗi đọc cột | `column` không có trong kết quả hoặc alias đã thay đổi |
| Đối tượng tạo được nhưng dữ liệu bị đảo | Các tham số cùng kiểu bị ánh xạ sai thứ tự |
| Lỗi từ constructor được bọc trong lỗi truy vấn | Dữ liệu vi phạm điều kiện như `null`, chuỗi trắng hoặc số âm |
| Quan hệ không được tải đúng | Sai statement `select`, sai cột khóa, mapper liên quan chưa được đăng ký |
| Danh sách đọc chậm | Nested select tạo thêm nhiều SQL |

Khi chẩn đoán, lấy chữ ký constructor thực tế làm điểm đối chiếu. Sau đó lập bảng gồm thứ tự, tên nếu dùng, cột, kiểu Java và một giá trị mẫu cho từng `@Arg`.

Ví dụ:

| Vị trí gọi constructor | Cột | Kiểu | Giá trị thực tế |
| --- | --- | --- | --- |
| 1 | `id` | `Long` | `42L` |
| 2 | `display_name` | `String` | `"Bàn phím"` |
| 3 | `unit_price` | `BigDecimal` | `null` |

Bảng này cho thấy constructor đã được xác định đúng nhưng dữ liệu giá vi phạm điều kiện. Nếu cùng bảng đó lại khai báo kiểu đầu là `Integer` trong khi constructor yêu cầu `Long`, cần sửa mapping kiểu trước khi điều tra kiểm tra nghiệp vụ.

## 14. Các kiểm thử có giá trị

Một bộ kiểm thử tích hợp nhỏ nên bao phủ:

1. Một dòng có đầy đủ giá trị, xác nhận từng getter hoặc record accessor nhận đúng dữ liệu.
2. Không có dòng, xác nhận hợp đồng kết quả vắng mặt.
3. Một giá trị bắt buộc là SQL `NULL`, xác nhận chính sách từ chối hoặc biểu diễn thiếu được thực hiện.
4. Giá bằng `0`, xác nhận không bị nhầm với giá thiếu.
5. Nhiều tham số cùng kiểu, xác nhận không đảo vị trí.
6. Nếu dùng `name`, chạy với cấu hình build thực tế để xác nhận metadata tên được cung cấp.
7. Nếu dùng nested select, xác nhận đối tượng liên quan và số SQL phù hợp với thiết kế.

Không chỉ kiểm tra số lượng đối tượng được trả về. Constructor mapping sai giữa hai trường `String` vẫn có thể trả đúng số dòng và không ném lỗi.

Khi kiểm tra lỗi dữ liệu, nên xác nhận nguyên nhân có liên quan tới điều kiện mong đợi, thay vì buộc test phụ thuộc hoàn toàn vào mọi lớp bọc ngoại lệ của một phiên bản tích hợp cụ thể.

## 15. Giữ mapping đồng bộ với mô hình

Một thay đổi constructor là thay đổi hợp đồng khởi tạo, dù public getter hoặc hình dạng JSON bên ngoài chưa đổi. Khi thêm, bớt, đổi kiểu hoặc đổi thứ tự tham số, hãy rà soát các `@ConstructorArgs` sử dụng lớp đó.

Dùng mapping theo thứ tự khi chữ ký ngắn và ổn định; dùng `name` khi cần làm rõ các đối số và đã kiểm soát được metadata tên. Trong cả hai trường hợp, khai báo đúng kiểu, giữ các điều kiện hợp lệ trong constructor và kiểm thử qua mapper thật. Nhờ đó, MyBatis có thể dựng đối tượng bất biến mà không cần một giai đoạn cập nhật trạng thái sau khi khởi tạo.