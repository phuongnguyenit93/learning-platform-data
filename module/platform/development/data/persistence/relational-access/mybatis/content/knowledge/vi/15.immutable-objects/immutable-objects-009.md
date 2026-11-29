# Xử lý SQL NULL khi constructor không chấp nhận giá trị vắng mặt

Đối tượng bất biến thường được tạo qua một constructor duy nhất. Nếu constructor từ chối `null`, MyBatis không thể dựng đối tượng hợp lệ từ một dòng có cột bắt buộc đang là SQL `NULL`. Đây là điểm cần quyết định rõ về ý nghĩa dữ liệu: dữ liệu thiếu là lỗi, là trạng thái hợp lệ hay được phép thay bằng một giá trị mặc định cụ thể?

Bài học này trình bày cách giữ các điều kiện hợp lệ của đối tượng Java trong khi vẫn chủ động kiểm soát SQL và ánh xạ constructor bằng MyBatis. Mục tiêu không phải làm mọi truy vấn đều trả về một đối tượng bằng mọi giá, mà là bảo đảm mỗi đối tượng được tạo ra đều mang đúng ý nghĩa nghiệp vụ.

## 1. Ba trạng thái cần phân biệt

Giả sử ứng dụng đọc một sản phẩm theo mã định danh:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE id = #{id}
```

Có ba kết quả khác nhau:

| Trạng thái | Ý nghĩa | Cách xử lý điển hình |
| --- | --- | --- |
| Không có dòng kết quả | Không tìm thấy sản phẩm | Trả kết quả vắng mặt hoặc báo không tìm thấy ở tầng dịch vụ |
| Có dòng, `unit_price` là SQL `NULL` | Có sản phẩm nhưng giá chưa được xác định | Giữ trạng thái thiếu hoặc từ chối dựng đối tượng yêu cầu phải có giá |
| Có dòng, `unit_price = 0` | Sản phẩm có giá bằng không | Xử lý theo quy tắc dành cho giá bằng không |

Thay SQL `NULL` bằng `0` sẽ nhập hai trạng thái cuối thành một. Nếu hệ thống cần phân biệt “chưa có giá” và “miễn phí”, phép thay thế này làm mất thông tin nghiệp vụ.

Tương tự, `NULL`, chuỗi rỗng và chuỗi chỉ gồm khoảng trắng không mặc nhiên giống nhau. `COALESCE(display_name, sku)` xử lý `NULL`; nó không tự thay một tên chỉ gồm khoảng trắng bằng `sku`.

## 2. Constructor là nơi bảo vệ đối tượng bất biến

Ví dụ sau dùng Java record và Java 17 trở lên:

```java
package example;

import java.math.BigDecimal;
import java.util.Objects;

public record ProductSnapshot(
        Long id,
        String displayName,
        BigDecimal unitPrice) {

    public ProductSnapshot {
        Objects.requireNonNull(id, "ProductSnapshot.id is required");
        Objects.requireNonNull(
                displayName, "ProductSnapshot.displayName is required");
        Objects.requireNonNull(
                unitPrice, "ProductSnapshot.unitPrice is required");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException(
                    "ProductSnapshot.displayName must not be blank");
        }
        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "ProductSnapshot.unitPrice must not be negative");
        }
    }
}
```

Record này biểu diễn một sản phẩm đã có đủ dữ liệu để sử dụng trong nghiệp vụ. Constructor không cho phép một đối tượng “được tạo trước, bổ sung giá sau”. Khi đối tượng đã tồn tại, người dùng nó có thể dựa vào các điều kiện: có mã định danh, có tên và có giá không âm.

Việc dùng `Long` trong ví dụ giúp minh họa rõ giá trị tham chiếu nhận `null` rồi bị constructor từ chối. Trong thiết kế khác, `long` cũng phù hợp cho mã bắt buộc, nhưng nó không biểu diễn được trạng thái thiếu và đòi hỏi ánh xạ constructor đúng kiểu primitive.

## 3. Khai báo constructor mapping rõ ràng

Một ánh xạ tường minh giúp xác định chính xác cột nào đi vào tham số nào:

```xml
<mapper namespace="example.ProductMapper">

  <resultMap id="productSnapshotMap"
             type="example.ProductSnapshot">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="display_name" javaType="java.lang.String"/>
      <arg column="unit_price" javaType="java.math.BigDecimal"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="productSnapshotMap">
    SELECT id, display_name, unit_price
    FROM product
    WHERE id = #{id}
  </select>

</mapper>
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") long id);
}
```

Các phần tử trong `<constructor>` ở đây được khai báo theo thứ tự tham số constructor: `Long`, `String`, `BigDecimal`. Ánh xạ này không dựa vào tên tham số được giữ lại bởi trình biên dịch. `idArg` đánh dấu tham số định danh trong result map; nó không kiểm tra `NOT NULL` và không sinh giá trị thay thế.

Nếu truy vấn trả dòng có `id = 42`, `display_name = 'Bàn phím'`, `unit_price = NULL`, luồng xử lý có thể hình dung như sau:

```text
Dòng ResultSet
    -> TypeHandler đọc từng cột
    -> Bộ tham số: [42L, "Bàn phím", null]
    -> Gọi constructor ProductSnapshot
    -> Constructor từ chối unitPrice = null
    -> Lệnh đọc thất bại
```

MyBatis có thể bọc lỗi khởi tạo trong các ngoại lệ ánh xạ hoặc truy xuất dữ liệu; khi dùng tích hợp Spring, ngoại lệ còn có thể được dịch tiếp. Khi chẩn đoán, cần đọc chuỗi nguyên nhân để tìm lỗi từ constructor, thay vì chỉ nhìn tên ngoại lệ ngoài cùng.

Một cột không xuất hiện trong `SELECT` cũng không đồng nghĩa với cột có SQL `NULL`. Nếu `resultMap` tham chiếu tên cột không tồn tại trong `ResultSet`, việc đọc cột có thể thất bại ngay ở JDBC. Cần kiểm tra danh sách cột và alias trước khi kết luận dữ liệu nghiệp vụ đang thiếu.

## 4. Chọn chính sách trước khi chọn kỹ thuật

Có bốn hướng xử lý chính:

| Tình huống nghiệp vụ | Chính sách phù hợp | Vị trí thường áp dụng |
| --- | --- | --- |
| Giá bắt buộc nhưng dữ liệu hiện tại thiếu giá | Từ chối và sửa dữ liệu hoặc luồng ghi | Constructor, tầng dịch vụ và ràng buộc cơ sở dữ liệu |
| Tên hiển thị thiếu được phép dùng mã sản phẩm | Chuẩn hóa bằng giá trị thay thế có ý nghĩa | SQL projection hoặc bước chuyển đổi dữ liệu |
| Dữ liệu đang ở giai đoạn nháp, giá có thể chưa có | Biểu diễn trạng thái thiếu một cách rõ ràng | Mô hình dữ liệu đọc hoặc kiểu nghiệp vụ khác |
| API chỉ yêu cầu các sản phẩm đã có giá | Chỉ truy vấn những dòng thỏa điều kiện | Mệnh đề `WHERE`, theo đúng hợp đồng API |

Không nên quyết định dựa trên việc kỹ thuật nào ít dòng mã nhất. Chính sách phải trả lời được câu hỏi: sau khi ánh xạ xong, ứng dụng có còn phân biệt được các trạng thái mà nghiệp vụ quan tâm hay không?

## 5. Giữ lỗi khi dữ liệu vi phạm điều kiện bắt buộc

Nếu mọi sản phẩm có thể bán đều phải có giá, constructor từ chối `null` là hành vi đúng. Không cần làm constructor dễ dãi hơn chỉ để truy vấn chạy thành công.

Cách xử lý lâu dài thường gồm:

1. Xác định và sửa các dòng hiện có đang thiếu dữ liệu bắt buộc.
2. Chặn luồng tạo hoặc cập nhật sản phẩm khi chưa đáp ứng điều kiện tương ứng.
3. Thêm ràng buộc cơ sở dữ liệu phù hợp, chẳng hạn `NOT NULL` cho cột thực sự bắt buộc đối với mọi dòng.
4. Giữ kiểm tra trong constructor để bảo vệ cả những đối tượng được tạo ngoài MyBatis.

Ràng buộc `NOT NULL` không giải quyết mọi nguồn `NULL`. Một cột của bảng bên phải trong `LEFT JOIN` vẫn có thể xuất hiện dưới dạng `NULL` khi không có dòng khớp, ngay cả khi cột đó được khai báo `NOT NULL` trong bảng gốc.

Ví dụ:

```sql
SELECT p.id,
       p.display_name,
       price.unit_price
FROM product p
LEFT JOIN product_price price ON price.product_id = p.id
WHERE p.id = #{id}
```

Nếu sản phẩm chưa có bản ghi giá, kết quả vẫn chứa dòng sản phẩm với `price.unit_price = NULL`. Khi ấy cần chọn rõ một trong các hành vi: trả một mô hình sản phẩm chưa có giá, báo dữ liệu chưa đủ để bán hoặc chỉ truy vấn các sản phẩm đã có giá. Không thể chỉ nhìn định nghĩa cột trong bảng `product_price` để khẳng định constructor luôn nhận giá trị khác `null`.

## 6. Dùng COALESCE khi có giá trị thay thế được nghiệp vụ chấp nhận

Giả sử quy tắc hiển thị quy định: nếu `display_name` là `NULL`, dùng `sku` làm tên. Đồng thời, `sku` được bảo đảm có giá trị hợp lệ. Khi đó có thể chuẩn hóa ngay trong projection:

```xml
<select id="findById" resultMap="productSnapshotMap">
  SELECT id,
         COALESCE(display_name, sku) AS display_name,
         unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Alias `display_name` giữ hợp đồng với `resultMap`. Giá trị truyền vào constructor giờ là tên hiển thị hoặc mã sản phẩm theo một quy tắc cụ thể.

Điều kiện cần nhớ:

- Nếu cả `display_name` và `sku` đều là `NULL`, `COALESCE` vẫn trả `NULL`.
- Nếu `display_name` là chuỗi trắng, biểu thức trên vẫn trả chuỗi trắng. Nếu quy tắc coi chuỗi trắng là thiếu, cần bổ sung bước chuẩn hóa phù hợp với hệ quản trị dữ liệu và yêu cầu bảo toàn nội dung.
- Khi các đối số khác kiểu dữ liệu, phải kiểm tra quy tắc suy luận kiểu của hệ quản trị; với biểu thức số, có thể cần `CAST` để giữ kiểu và độ chính xác mong muốn.
- Giá trị mặc định trong projection chỉ ảnh hưởng kết quả đọc, không sửa dữ liệu gốc.

Không nên áp dụng máy móc:

```sql
COALESCE(unit_price, 0) AS unit_price
```

Biểu thức này chỉ đúng nếu nghiệp vụ đã định nghĩa rõ rằng thiếu giá phải được hiểu là giá bằng không. Nếu `NULL` nghĩa là “chưa được định giá”, nó sẽ tạo ra một đối tượng có vẻ hợp lệ nhưng mang thông tin sai.

Tương tự, `DEFAULT` trong định nghĩa cột chủ yếu phục vụ thao tác ghi theo quy tắc của cơ sở dữ liệu. Nó không tự thay mọi `NULL` hiện có trong truy vấn, cũng không ngăn `LEFT JOIN` tạo các giá trị vắng mặt ở phía không khớp.

## 7. Dùng đối tượng dữ liệu trung gian khi cần giữ thông tin thiếu

Nếu bảng lưu cả sản phẩm nháp và sản phẩm có thể bán, một constructor yêu cầu giá cho mọi dòng sẽ quá hẹp đối với nhu cầu đọc dữ liệu thô. Có thể tách hai mô hình:

- `ProductRow`: dữ liệu đọc từ SQL, cho phép biểu diễn trạng thái chưa hoàn thiện.
- `ProductSnapshot`: đối tượng nghiệp vụ chỉ được tạo khi có đủ dữ liệu.

```java
package example;

import java.math.BigDecimal;

public record ProductRow(
        Long id,
        String sku,
        String displayName,
        BigDecimal unitPrice) {
}
```

Record vẫn là bất biến dù cho phép một số thành phần nhận `null`. Tính bất biến nghĩa là trạng thái không được thay đổi sau khi khởi tạo; nó không tự đồng nghĩa với việc mọi thành phần đều bắt buộc có giá trị.

Ánh xạ dữ liệu thô:

```xml
<resultMap id="productRowMap" type="example.ProductRow">
  <constructor>
    <idArg column="id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="display_name" javaType="java.lang.String"/>
    <arg column="unit_price" javaType="java.math.BigDecimal"/>
  </constructor>
</resultMap>

<select id="findRowById" resultMap="productRowMap">
  SELECT id, sku, display_name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface ProductRowMapper {
    ProductRow findRowById(@Param("id") long id);
}
```

Sau đó chuyển đổi tại ranh giới nghiệp vụ:

```java
package example;

import java.util.Optional;

public final class ProductReader {
    private final ProductRowMapper mapper;

    public ProductReader(ProductRowMapper mapper) {
        this.mapper = mapper;
    }

    public Optional<ProductSnapshot> findSellableById(long id) {
        ProductRow row = mapper.findRowById(id);
        if (row == null) {
            return Optional.empty();
        }

        if (row.id() == null) {
            throw new IllegalStateException(
                    "Product query returned a row without an id");
        }
        if (row.unitPrice() == null) {
            throw new IllegalStateException(
                    "Product " + row.id() + " has no price");
        }

        String name = row.displayName();
        if (name == null || name.isBlank()) {
            name = row.sku();
        }
        if (name == null || name.isBlank()) {
            throw new IllegalStateException(
                    "Product " + row.id() + " has no usable name");
        }

        return Optional.of(new ProductSnapshot(
                row.id(), name, row.unitPrice()));
    }
}
```

Ví dụ này quy định rõ: không có sản phẩm thì trả `Optional.empty()`; có sản phẩm nhưng thiếu giá thì báo lỗi; tên thiếu hoặc trắng được phép dùng `sku`. Constructor `ProductSnapshot` vẫn kiểm tra lại điều kiện hợp lệ, bao gồm giá không âm.

Chính sách coi tên trắng là thiếu trong đoạn Java rộng hơn chính sách SQL `COALESCE` ở phần trước. Khi chọn một cách triển khai cho ứng dụng, cần thống nhất chính sách thực tế và kiểm thử các trường hợp tương ứng.

Nếu API cần trả cả sản phẩm nháp, hãy trả mô hình đọc phù hợp với trạng thái nháp hoặc một kiểu kết quả phân biệt trạng thái, thay vì ép mọi dòng thành `ProductSnapshot` có đầy đủ giá.

## 8. Wrapper, primitive và Optional không thay thế quyết định nghiệp vụ

### Wrapper giúp giữ dấu hiệu vắng mặt

`Integer`, `Long`, `Boolean` có thể mang `null`; `int`, `long`, `boolean` thì không. Một kiểu wrapper trong mô hình dữ liệu trung gian cho phép phân biệt `NULL` với `0` hoặc `false` trước khi chuyển sang đối tượng nghiệp vụ.

Không nên đổi tham số từ `Long` sang `long` để hy vọng `NULL` tự trở thành `0`. Constructor nhận primitive không thể nhận tham số `null`; việc dựng đối tượng có thể thất bại. Ngược lại, một số cách đọc JDBC dùng primitive có thể trả `0` cho SQL `NULL`, khiến custom code mất dấu hiệu vắng mặt nếu không kiểm tra đúng.

Khi dùng constructor primitive trong MyBatis, cần chú ý kiểu khai báo của `<arg>`. Ví dụ, alias `_long` biểu diễn primitive `long`, còn alias `long` biểu diễn wrapper `Long`. Khai báo sai kiểu có thể làm MyBatis không tìm được constructor phù hợp, độc lập với vấn đề SQL `NULL`.

### Optional phù hợp ở ranh giới có ý nghĩa

`Optional<ProductSnapshot>` trong ví dụ dịch vụ biểu diễn việc không tìm thấy sản phẩm. Nó không biểu diễn việc một sản phẩm tồn tại nhưng thiếu giá.

Nếu muốn cung cấp `Optional<BigDecimal>` ở API của mô hình đọc, có thể tạo nó từ giá trị nullable trong Java:

```java
public Optional<BigDecimal> priceIfPresent() {
    return Optional.ofNullable(unitPrice);
}
```

Đây có thể là phương thức bổ sung của `ProductRow`, với import `java.util.Optional`. Không nên chỉ đổi tham số constructor thành `Optional<BigDecimal>` rồi kỳ vọng MyBatis tự chuyển mọi cột số thành `Optional`. Việc ánh xạ một giá trị cột vào kiểu `Optional` cần được thiết kế riêng; nó khác với khả năng hỗ trợ `Optional` cho kết quả một phương thức mapper.

## 9. Vai trò và giới hạn của TypeHandler

TypeHandler phù hợp để chuyển biểu diễn giữa JDBC và Java, ví dụ chuyển một mã chuỗi thành value object hoặc chuyển một kiểu thời gian theo quy ước. Một TypeHandler cũng có thể định nghĩa quy tắc đối với SQL `NULL`, nhưng quy tắc đó phải phù hợp với tất cả nơi handler được áp dụng.

Khi viết handler đọc kiểu JDBC primitive, phải giữ dấu hiệu `NULL`:

```java
@Override
public Integer getNullableResult(
        java.sql.ResultSet rs, String columnName)
        throws java.sql.SQLException {
    int value = rs.getInt(columnName);
    return rs.wasNull() ? null : value;
}
```

Đây chỉ là một phương thức trong custom handler cho `Integer`; một handler đầy đủ còn phải triển khai các phương thức đọc theo chỉ số, đọc từ `CallableStatement` và phương thức ghi tham số theo kiểu cơ sở được kế thừa. Với `BaseTypeHandler` của MyBatis hiện hành, phần cài đặt đọc chịu trách nhiệm xử lý SQL `NULL` đúng cách; không được giả định lớp cơ sở luôn tự gọi `wasNull()` sau phương thức custom.

Nếu bỏ `wasNull()`, cả SQL `NULL` và số `0` đều có thể trở thành `Integer.valueOf(0)`. Constructor kiểm tra `null` lúc ấy không phát hiện được dữ liệu thiếu nữa.

Không nên đăng ký một handler toàn cục biến mọi giá trị số `NULL` thành `0` chỉ để sửa một truy vấn. Nó có thể làm sai ý nghĩa các trường tổng tiền, số lượng, tỷ lệ và số liệu thống kê ở những mapper khác. Nếu quy tắc chỉ dành cho một projection cụ thể, thể hiện trực tiếp trong SQL hoặc trong bước chuyển đổi sang domain sẽ dễ đọc và kiểm tra hơn.

## 10. Các cấu hình không tự giải quyết được constructor từ chối null

| Cấu hình hoặc kỹ thuật | Vai trò thực tế | Vì sao không thay thế chính sách xử lý thiếu dữ liệu |
| --- | --- | --- |
| `callSettersOnNulls` | Điều khiển việc gọi setter hoặc đưa giá trị null vào map khi ánh xạ thuộc tính | Không tạo giá trị mặc định cho tham số constructor của đối tượng bất biến |
| `jdbcType` trong `#{...}` | Hỗ trợ bind tham số SQL, đặc biệt khi tham số là null | Không sửa SQL `NULL` đã được trả về từ `SELECT` |
| `javaType` trong `<arg>` | Chọn kiểu tham số và hỗ trợ chọn TypeHandler | Không biến dữ liệu thiếu thành giá trị hợp lệ |
| `returnInstanceForEmptyRow` | Ảnh hưởng việc trả đối tượng cho một dòng mà các giá trị ánh xạ đều null | Không giúp constructor nhận được dữ liệu bắt buộc; có thể khiến việc khởi tạo với toàn null được thực hiện |
| Constructor không tham số và setter | Cho phép ánh xạ theo cách mutable | Không tự duy trì các điều kiện hợp lệ của thiết kế bất biến |

Cần đặc biệt thận trọng với dòng có toàn bộ cột ánh xạ là `NULL`: tùy cấu hình và đường ánh xạ, MyBatis có thể coi kết quả là `null` thay vì tạo một đối tượng. Một projection lấy kèm mã định danh không null thường giúp phân biệt rõ “có dòng thực” với các giá trị vắng mặt do join. Trong mọi trường hợp, cấu hình tạo đối tượng không nên được dùng để che giấu một hợp đồng dữ liệu chưa rõ.

## 11. Lọc NULL chỉ khi hợp đồng truy vấn cho phép

Nếu phương thức được định nghĩa là “tìm sản phẩm đã có giá”, việc thêm điều kiện là hợp lý:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE id = #{id}
  AND unit_price IS NOT NULL
```

Nhưng sau thay đổi này, kết quả không có dòng có thể mang hai nghĩa: sản phẩm không tồn tại hoặc sản phẩm tồn tại nhưng chưa có giá. Nếu ứng dụng cần trả hai thông báo khác nhau, truy vấn này làm mất thông tin cần thiết và nên được thay bằng mô hình đọc hoặc truy vấn trạng thái phù hợp.

Với `LEFT JOIN`, điều kiện `WHERE price.unit_price IS NOT NULL` cũng loại các dòng sản phẩm không có giá ở phía join. Cần đánh giá theo tập kết quả mà API muốn trả, không thêm điều kiện chỉ để tránh lỗi constructor.

## 12. Các tình huống cần kiểm thử

Một bài kiểm thử ánh xạ có giá trị nên chạy với cơ sở dữ liệu dùng trong dự án hoặc môi trường có cùng hành vi kiểu dữ liệu quan trọng. Chỉ kiểm thử `new ProductSnapshot(...)` chưa đủ để xác minh SQL projection, alias, JDBC và `resultMap` phối hợp đúng.

| Dữ liệu hoặc truy vấn | Điều cần xác nhận |
| --- | --- |
| Không có dòng ứng với `id` | Kết quả vắng mặt được phân biệt với lỗi dữ liệu |
| Tất cả trường bắt buộc hợp lệ | MyBatis gọi đúng constructor và giữ nguyên giá trị |
| `unit_price = NULL` | Chính sách từ chối hoặc giữ trạng thái thiếu được thực hiện, không thành `0` ngoài ý muốn |
| `unit_price = 0` | Giá bằng không được xử lý như một giá trị thực |
| `display_name = NULL`, `sku` hợp lệ | Nhận giá trị thay thế đúng nếu chính sách cho phép |
| Tên là chuỗi trắng | Kết quả đúng với quy tắc chuẩn hóa đã chọn |
| Không có dòng khớp trong `LEFT JOIN` | Không giả định ràng buộc `NOT NULL` ở bảng gốc loại được null trong kết quả |
| Có TypeHandler custom | SQL `NULL` vẫn được nhận diện đúng trước khi chuyển đổi |

Nếu kiểm tra ngoại lệ, nên xác nhận nguyên nhân có liên quan tới trường bắt buộc hoặc lỗi domain mong đợi. Việc buộc test phụ thuộc vào nguyên văn mọi lớp bọc ngoại lệ dễ làm test hỏng khi thay tích hợp mà hành vi nghiệp vụ vẫn đúng.

## 13. Quy trình áp dụng vào một mapper hiện có

1. Xác định cột hoặc biểu thức nào có thể trả SQL `NULL`, kể cả do join và biểu thức tính toán.
2. Ghi rõ mỗi giá trị thiếu có ý nghĩa gì đối với đối tượng đang được dựng.
3. Kiểm tra `resultMap`, thứ tự và kiểu tham số constructor; xác nhận tên cột hoặc alias tồn tại.
4. Chọn giữ lỗi, dùng mặc định có nghĩa, giữ trạng thái thiếu qua mô hình trung gian hoặc lọc dòng theo hợp đồng truy vấn.
5. Giữ constructor bảo vệ các điều kiện hợp lệ cuối cùng của đối tượng nghiệp vụ.
6. Kiểm thử ít nhất ba trường hợp: không có dòng, có dòng chứa SQL `NULL` và có dòng chứa giá trị biên hợp lệ như `0`.

Khi constructor từ chối giá trị vắng mặt, lỗi ánh xạ là một tín hiệu cần đối chiếu hợp đồng giữa SQL và domain. Giải pháp đúng làm rõ hợp đồng đó, bảo toàn các trạng thái cần thiết và chỉ tạo đối tượng bất biến khi các điều kiện của nó đã được đáp ứng.