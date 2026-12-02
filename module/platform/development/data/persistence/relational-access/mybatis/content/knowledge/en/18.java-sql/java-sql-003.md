# Tạo INSERT, UPDATE và DELETE bằng API Java

Lớp `org.apache.ibatis.jdbc.SQL` của MyBatis cung cấp API Java để tổ chức các mệnh đề SQL. Với thao tác ghi, các phương thức như `INSERT_INTO`, `VALUES`, `UPDATE`, `SET`, `DELETE_FROM`, `WHERE` giúp mô tả câu lệnh mà không phải tự quản lý mọi dấu phẩy và khoảng trắng.

Builder chỉ tạo chuỗi SQL. Khi sử dụng với mapper và SQL Provider, MyBatis tiếp tục bind tham số, thực thi qua JDBC và phối hợp với giao dịch hiện hành. Builder không tự xác thực nghiệp vụ, sinh khóa cơ sở dữ liệu hoặc ngăn một thao tác thiếu điều kiện `WHERE`.

## 1. Ba câu lệnh và API tương ứng

| SQL cần tạo | API chính |
| --- | --- |
| `INSERT INTO ... (...) VALUES (...)` | `INSERT_INTO`, `VALUES` |
| `UPDATE ... SET ... WHERE ...` | `UPDATE`, `SET`, `WHERE` |
| `DELETE FROM ... WHERE ...` | `DELETE_FROM`, `WHERE` |

Ví dụ ngắn:

```java
SQL sql = new SQL();
sql.UPDATE("product");
sql.SET("display_name = #{displayName}");
sql.WHERE("id = #{id}");
return sql.toString();
```

Các chuỗi như `"product"`, `"display_name = #{displayName}"` vẫn là mảnh SQL do developer viết. API hỗ trợ ghép cấu trúc, không tự phân tích một mô hình Java để suy ra bảng và cột.

Các ví dụ đầy đủ dưới đây giả định bảng `product` có `id`, `sku`, `display_name`, `unit_price`, và `id` được cơ sở dữ liệu sinh khi thêm dòng mới. Chi tiết định nghĩa cột sinh khóa phụ thuộc hệ quản trị đang dùng.

## 2. Mô hình đầu vào cho thao tác ghi

Một JavaBean đơn giản giúp nhận khóa sinh tự động qua setter:

```java
package example.model;

import java.math.BigDecimal;

public class ProductWrite {
    private Long id;
    private String sku;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductWrite() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

`ProductWrite` là mô hình đầu vào cho truy xuất dữ liệu, không tự bảo vệ mọi điều kiện nghiệp vụ. Tầng dịch vụ cần kiểm tra các trường bắt buộc, tính hợp lệ của mã sản phẩm và giá theo yêu cầu ứng dụng.

Ví dụ dùng `BigDecimal` cho đơn giá để giữ biểu diễn số thập phân phù hợp. Builder không quyết định kiểu Java của cột; TypeHandler và cấu hình JDBC tiếp tục thực hiện chuyển đổi dữ liệu.

## 3. Tạo INSERT bằng INSERT_INTO và VALUES

Provider:

```java
package example.persistence;

import org.apache.ibatis.jdbc.SQL;

public final class ProductWriteSqlProvider {

    private ProductWriteSqlProvider() {
    }

    public static String insert() {
        SQL sql = new SQL();
        sql.INSERT_INTO("product");
        sql.VALUES("sku", "#{product.sku}");
        sql.VALUES("display_name", "#{product.displayName}");
        sql.VALUES("unit_price", "#{product.unitPrice}");
        return sql.toString();
    }
}
```

SQL có hình dạng:

```sql
INSERT INTO product (sku, display_name, unit_price)
VALUES (#{product.sku}, #{product.displayName}, #{product.unitPrice})
```

Mỗi `VALUES(column, valueExpression)` bổ sung một cặp cột và biểu thức giá trị vào cùng lệnh insert. Ba lời gọi không có nghĩa là thêm ba dòng.

Mapper:

```java
package example.persistence;

import example.model.ProductWrite;
import org.apache.ibatis.annotations.InsertProvider;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;

public interface ProductWriteMapper {

    @InsertProvider(type = ProductWriteSqlProvider.class, method = "insert")
    @Options(
        useGeneratedKeys = true,
        keyProperty = "product.id",
        keyColumn = "id"
    )
    int insert(@Param("product") ProductWrite product);
}
```

Tên `product` xuất phát từ `@Param("product")`. Do đó, placeholder dùng `#{product.sku}` và thuộc tính nhận khóa dùng `keyProperty = "product.id"`.

Provider không cần nhận đối tượng `product` vì cấu trúc insert trong ví dụ luôn giống nhau. MyBatis vẫn có đối tượng tham số của mapper để bind các giá trị sau khi provider trả SQL.

## 4. Hiểu đúng khóa sinh tự động

Cấu hình `useGeneratedKeys` yêu cầu MyBatis phối hợp với JDBC để lấy khóa do cơ sở dữ liệu sinh. Nó không tự tạo một cột identity hoặc sequence trong schema.

Cần đồng thời đáp ứng:

- Bảng thực sự có cơ chế sinh giá trị `id` phù hợp với câu insert.
- Driver và hệ quản trị hỗ trợ cách lấy khóa đang dùng.
- `keyProperty` trỏ đúng thuộc tính có thể nhận khóa.
- `keyColumn` khớp cột khóa cần lấy khi cấu hình yêu cầu chỉ rõ cột.

Sau một insert thành công theo chế độ thực thi thông thường:

```java
int affectedRows = mapper.insert(product);
Long generatedId = product.getId();
```

`affectedRows` là số dòng bị tác động, không phải khóa sinh ra. Khóa được gán vào `product.id` theo cấu hình.

Với cơ sở dữ liệu hoặc cách sinh khóa không phù hợp JDBC generated keys, cần một cơ chế khác như `@SelectKey` theo thiết kế cụ thể. Không sửa SQL bằng cách tự đoán khóa kế tiếp từ `MAX(id)`.

Việc một đối tượng Java đã nhận `id` không chứng minh giao dịch đã commit. Nếu giao dịch rollback sau đó, cần tránh coi đối tượng đó như bằng chứng dòng đã được lưu bền vững.

## 5. Tạo UPDATE đầy đủ bằng UPDATE và SET

Bổ sung method vào `ProductWriteSqlProvider`:

```java
public static String update() {
    SQL sql = new SQL();
    sql.UPDATE("product");
    sql.SET("sku = #{product.sku}");
    sql.SET("display_name = #{product.displayName}");
    sql.SET("unit_price = #{product.unitPrice}");
    sql.WHERE("id = #{product.id}");
    return sql.toString();
}
```

SQL tương ứng:

```sql
UPDATE product
SET sku = #{product.sku},
    display_name = #{product.displayName},
    unit_price = #{product.unitPrice}
WHERE id = #{product.id}
```

Builder quản lý dấu phẩy giữa các phép gán `SET`. Không thêm dấu phẩy cuối vào từng chuỗi `SET` như khi tự nối SQL thủ công.

Bổ sung method vào mapper và import `UpdateProvider`:

```java
@org.apache.ibatis.annotations.UpdateProvider(
    type = ProductWriteSqlProvider.class,
    method = "update"
)
int update(@Param("product") ProductWrite product);
```

Đây là cập nhật đầy đủ ba trường, không phải patch. Nếu một trường là null, placeholder vẫn được bind; kết quả phụ thuộc chính sách null, kiểu JDBC và ràng buộc cột. Nếu nghiệp vụ yêu cầu mọi trường đều có giá trị, cần kiểm tra trước khi gọi mapper.

`product.id` là điều kiện định danh bắt buộc của thao tác này. Tầng dịch vụ nên từ chối `id` thiếu thay vì để một update với điều kiện `id = NULL` lặng lẽ không khớp dòng nào.

## 6. UPDATE động: chỉ cập nhật trường được cung cấp

Đối với patch đơn giản, có thể thêm một provider method nhận map tham số:

```java
public static String patchDetails(java.util.Map<String, Object> parameters) {
    Object displayName = parameters.get("displayName");
    Object unitPrice = parameters.get("unitPrice");

    if (displayName == null && unitPrice == null) {
        throw new IllegalArgumentException(
                "At least one field must be supplied");
    }

    SQL sql = new SQL();
    sql.UPDATE("product");

    if (displayName != null) {
        sql.SET("display_name = #{displayName}");
    }
    if (unitPrice != null) {
        sql.SET("unit_price = #{unitPrice}");
    }

    sql.WHERE("id = #{id}");
    return sql.toString();
}
```

Mapper tương ứng:

```java
@org.apache.ibatis.annotations.UpdateProvider(
    type = ProductWriteSqlProvider.class,
    method = "patchDetails"
)
int patchDetails(
        @Param("id") long id,
        @Param("displayName") String displayName,
        @Param("unitPrice") java.math.BigDecimal unitPrice);
```

Guard đầu method ngăn tạo một lệnh update không có phép gán. Các điều kiện kiểm tra chuỗi trắng hoặc giá âm vẫn thuộc quy tắc đầu vào mà tầng dịch vụ phải áp dụng.

Provider chỉ kiểm tra giá trị để quyết định có thêm một `SET` hay không. Nó không nối `displayName` hay `unitPrice` vào SQL; dữ liệu tiếp tục đi qua placeholder.

### null mang nghĩa gì trong patch?

Trong ví dụ này:

| Giá trị đầu vào | Ý nghĩa |
| --- | --- |
| `displayName = null` | Giữ nguyên tên |
| `displayName` có giá trị | Cập nhật tên |
| Cả hai trường null | Từ chối vì không có thay đổi được yêu cầu |

Nếu API cần “gán cột thành SQL NULL”, mô hình trên chưa đủ. Cần phân biệt sự hiện diện của trường với giá trị của trường, chẳng hạn một cờ cập nhật riêng hoặc kiểu patch có trạng thái rõ.

Khi nghiệp vụ cho phép xóa một nội dung, cấu trúc cố định như:

```java
sql.SET("description = NULL");
```

có thể biểu diễn việc đặt null cho cột `description` của một mô hình mở rộng. Hoặc có thể bind một tham số null với kiểu JDBC thích hợp. Điều quan trọng là thao tác xóa giá trị phải được yêu cầu rõ ràng, không bị nhầm với “không cập nhật trường”.

## 7. Tạo DELETE bằng DELETE_FROM

Provider:

```java
public static String deleteById() {
    SQL sql = new SQL();
    sql.DELETE_FROM("product");
    sql.WHERE("id = #{id}");
    return sql.toString();
}
```

Mapper:

```java
@org.apache.ibatis.annotations.DeleteProvider(
    type = ProductWriteSqlProvider.class,
    method = "deleteById"
)
int deleteById(@Param("id") long id);
```

SQL tương ứng:

```sql
DELETE FROM product
WHERE id = #{id}
```

`DELETE_FROM("product")` không tự thêm điều kiện. Nếu không gọi `WHERE`, builder có thể tạo một câu xóa toàn bảng hợp lệ về cú pháp. Vì vậy, phạm vi thao tác phải được thể hiện trong thiết kế provider.

Với ứng dụng nhiều tenant hoặc có điều kiện phân quyền theo dữ liệu, điều kiện định danh có thể cần thêm phạm vi bắt buộc:

```java
sql.WHERE("tenant_id = #{tenantId}");
sql.WHERE("id = #{id}");
```

Đoạn này dành cho mapper mở rộng có cả `tenantId` và `id`. Các lời gọi `WHERE` thông thường được kết hợp bằng `AND`; cần kiểm tra SQL cuối cùng nếu có thêm nhóm `OR` hoặc điều kiện phức tạp.

Không biến điều kiện bắt buộc thành một nhánh tùy chọn có thể bị bỏ, rồi kỳ vọng builder sẽ nhận ra thao tác quá rộng.

## 8. Giữ cấu trúc SQL tách khỏi dữ liệu

Đúng:

```java
sql.SET("display_name = #{displayName}");
sql.WHERE("id = #{id}");
```

Không nên:

```java
sql.SET("display_name = '" + displayName + "'");
sql.WHERE("id = " + id);
```

Ở dạng đúng, MyBatis tạo placeholder JDBC và bind theo kiểu dữ liệu. Ở dạng nối chuỗi, giá trị trở thành một phần cú pháp SQL, dễ sai với dấu nháy, định dạng hoặc dữ liệu không được kiểm soát.

Builder không tự escape nội dung được nối. `SQL.SET` nhận một mảnh SQL, không phải cặp tên cột và giá trị Java đã được tách kiểu.

Tên bảng, tên cột hoặc toán tử do đầu vào quyết định phải đi qua quy tắc chọn cấu trúc được cho phép. `#{...}` không đại diện cho tên bảng hoặc tên cột. Dùng một tập lựa chọn cố định khi cần hỗ trợ nhiều phương án cấu trúc.

## 9. Quản lý giao dịch khi thực thi

Với MyBatis trực tiếp, có thể dùng session không auto commit và commit sau khi các thao tác nghiệp vụ hoàn tất:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    try {
        ProductWriteMapper mapper = session.getMapper(ProductWriteMapper.class);

        int affectedRows = mapper.insert(product);
        if (affectedRows != 1) {
            throw new IllegalStateException(
                    "Expected one inserted product, got " + affectedRows);
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Ví dụ giả định `factory` đã được cấu hình, mapper đã được đăng ký và `product` đã qua kiểm tra đầu vào. Nó dùng cách thực thi thông thường; builder chỉ tạo SQL, không thực hiện commit.

Trong Spring, tầng dịch vụ thường xác lập giao dịch bằng cơ chế transaction của ứng dụng, còn mapper được inject. Không tự mở thêm session hoặc commit bên trong provider, vì như vậy có thể tách thao tác khỏi giao dịch mà nghiệp vụ đang quản lý.

Nếu một nghiệp vụ gồm nhiều insert/update/delete cần cùng thành công hoặc cùng rollback, hãy giữ chúng trong cùng ranh giới giao dịch thích hợp. Việc các câu SQL được tạo bởi cùng một lớp provider không tự tạo tính nguyên tử.

## 10. Đọc đúng số dòng bị tác động

Với mapper ghi trả `int` và executor thông thường, giá trị trả về là số dòng bị tác động mà JDBC báo cáo.

| Kết quả | Cách diễn giải cần cân nhắc |
| --- | --- |
| `1` | Một dòng được tác động theo hành vi báo cáo của driver |
| `0` | Không có dòng khớp hoặc không có thay đổi được báo cáo, tùy kiểu câu lệnh và driver |
| Lớn hơn dự kiến | Điều kiện có thể không đủ hẹp hoặc hợp đồng cho phép nhiều dòng |

Không dùng `affectedRows` như khóa chính. Cũng không mặc định mọi driver báo update cùng giá trị giống nhau khi gán lại dữ liệu vốn đã có.

Với optimistic locking, một mẫu cập nhật có thể thêm điều kiện phiên bản:

```java
sql.SET("version = version + 1");
sql.WHERE("id = #{id}");
sql.WHERE("version = #{expectedVersion}");
```

Đây là phần mở rộng dành cho bảng và mapper có trường phiên bản tương ứng. Kết quả không khớp dòng cần được tầng dịch vụ diễn giải theo hợp đồng, chẳng hạn xung đột phiên bản hoặc đối tượng không tồn tại; chỉ nhìn số `0` không tự phân biệt được hai nguyên nhân đó.

Nếu dùng `ExecutorType.BATCH`, kết quả trả ngay từ từng lời gọi mapper không mang cùng ý nghĩa như chế độ thực thi đơn lẻ. Cần xem kết quả batch sau khi flush theo cách MyBatis cung cấp. API builder không tự bật chế độ batch.

## 11. Những khác biệt cần nhớ khi bỏ cột hoặc bind null

Trong insert động, không đưa một cột vào câu lệnh khác với đưa cột đó vào rồi bind SQL `NULL`.

| Cách insert | Ý nghĩa thường cần kiểm tra |
| --- | --- |
| Bỏ cột khỏi danh sách insert | Cơ sở dữ liệu có thể áp dụng default theo định nghĩa cột |
| Có cột và bind null | Yêu cầu lưu null, có thể vi phạm `NOT NULL`; không mặc nhiên dùng default |
| Có cột và bind một giá trị | Ghi giá trị đó theo quy tắc kiểu và ràng buộc |

Tương tự, trong update, bỏ một phép gán nghĩa là giữ dữ liệu hiện có; gán null nghĩa là thay dữ liệu bằng trạng thái thiếu.

Nếu cần bind null với kiểu JDBC tường minh, một placeholder có thể viết theo dạng:

```java
sql.VALUES("description", "#{product.description,jdbcType=VARCHAR}");
```

Ví dụ này áp dụng cho mô hình mở rộng có thuộc tính `description`. `jdbcType` hỗ trợ việc bind, không tạo giá trị mặc định và không thay thế quyết định nghiệp vụ về null.

## 12. Kiểm thử SQL builder và mapper

Có thể kiểm tra trực tiếp chuỗi SQL provider trả về để xác nhận bảng, cột và placeholder. Không cần so sánh từng ký tự xuống dòng nếu định dạng không phải yêu cầu; tập trung vào cấu trúc có ý nghĩa.

Sau đó kiểm thử mapper trên cơ sở dữ liệu phù hợp:

| Thao tác | Điều nên xác nhận |
| --- | --- |
| Insert hợp lệ | Thêm đúng một dòng, dữ liệu đúng, khóa được gán nếu dùng generated keys |
| Insert vi phạm ràng buộc | Phát sinh lỗi mong đợi và giao dịch được xử lý đúng |
| Update đầy đủ | Chỉ dòng định danh được cập nhật và mọi trường mang đúng giá trị |
| Patch một trường | Các trường không được yêu cầu giữ nguyên |
| Patch rỗng | Bị từ chối hoặc xử lý theo hợp đồng trước khi tạo SQL thiếu `SET` |
| Delete theo mã | Chỉ dòng mục tiêu bị xóa |
| Mã không tồn tại | Kết quả số dòng phù hợp và dịch vụ diễn giải đúng |
| Rollback | Dữ liệu không được commit sau khi nghiệp vụ thất bại |

Nên có dữ liệu tên chứa dấu nháy đơn để xác nhận giá trị đi qua bind parameter. Với giá, kiểm tra giá trị thập phân và trường hợp `0` nếu nghiệp vụ cho phép.

Một bài kiểm thử chỉ mock `ProductWriteMapper` không kiểm tra được `INSERT_INTO`, `SET`, tên placeholder hay generated keys. Muốn xác minh sự phối hợp giữa SQL builder và MyBatis, cần đi qua provider và mapper thật.

## 13. Các lỗi thường gặp

| Lỗi | Hướng kiểm tra |
| --- | --- |
| `UPDATE` thiếu phần gán | Mọi nhánh động bị loại; cần guard đầu vào |
| Ghi nhầm phạm vi | Thiếu `WHERE` hoặc điều kiện bắt buộc bị làm tùy chọn |
| Không bind được tham số | Sai tiền tố `product` hoặc sai tên `@Param` |
| Insert xong không nhận khóa | Kiểm tra cơ chế sinh khóa, driver và `keyProperty`/`keyColumn` |
| Null không dùng default như mong đợi | Phân biệt bỏ cột với insert một giá trị null |
| Dữ liệu có dấu nháy làm hỏng SQL | Đang nối giá trị vào mảnh SQL thay vì dùng placeholder |
| Tưởng builder đã chạy câu lệnh | `toString()` chỉ trả SQL; việc thực thi thuộc mapper/JDBC |
| Kết quả batch không giống `int` đơn lẻ | Kiểm tra executor và kết quả sau flush |

Khi có lỗi, lấy SQL cuối cùng và tên tham số bind để đối chiếu. Nếu SQL đúng nhưng dữ liệu không được lưu sau khi đóng session, kiểm tra giao dịch và commit; đổi cách ghép SQL không giải quyết được một ranh giới giao dịch chưa đúng.

## 14. Dùng API Java với hợp đồng ghi rõ ràng

`INSERT_INTO` và `VALUES` tổ chức cột cùng biểu thức insert; `UPDATE` và `SET` tổ chức phép gán; `DELETE_FROM` và `WHERE` tổ chức phạm vi xóa. Các API này giảm việc ghép cú pháp thủ công nhưng vẫn giữ SQL dưới sự kiểm soát của developer.

Để thao tác ghi đáng tin cậy, hãy bind giá trị bằng placeholder, giữ điều kiện định danh bắt buộc, xác định chính sách null và patch rỗng, kiểm tra khóa sinh tự động theo driver, rồi thực thi trong giao dịch phù hợp. Khi đó, SQL bằng Java vừa dễ tổ chức vừa có hành vi đủ rõ để kiểm thử trong ứng dụng MyBatis.