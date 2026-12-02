# Gọi selectList, selectMap và lựa chọn hình dạng kết quả

`SqlSession.selectList` trả một danh sách các đối tượng kết quả. `SqlSession.selectMap` lấy các đối tượng đó rồi tạo một map được đánh chỉ mục theo một thuộc tính được chọn, chẳng hạn mã sản phẩm.

Chọn đúng hình dạng giúp mã gọi dễ sử dụng, nhưng phải xác định rõ số lượng kết quả, tính duy nhất của khóa và nhu cầu giữ thứ tự. Một map không tự biểu diễn được nhiều giá trị độc lập cho cùng một khóa, và `selectMap` không phải phép `GROUP BY` của SQL.

## 1. List và Map trả lời những nhu cầu khác nhau

Giả sử truy vấn trả ba sản phẩm:

| id | category_id | display_name | unit_price |
| --- | --- | --- | --- |
| 101 | 10 | Bàn phím | 300000 |
| 102 | 10 | Chuột | 150000 |
| 103 | 10 | Tai nghe | 500000 |

`selectList` tạo hình dạng:

```text
[
  ProductView(id=101, ...),
  ProductView(id=102, ...),
  ProductView(id=103, ...)
]
```

`selectMap` với `mapKey = "id"` tạo hình dạng:

```text
{
  101 -> ProductView(id=101, ...),
  102 -> ProductView(id=102, ...),
  103 -> ProductView(id=103, ...)
}
```

Giá trị của map là toàn bộ đối tượng kết quả, không chỉ tên hoặc giá. Lựa chọn `mapKey` xác định khóa để tra cứu, không thay projection SQL thành hai cột khóa và giá trị.

## 2. Mô hình và result map dùng trong ví dụ

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private Long categoryId;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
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

XML mapper đã được đăng ký trong cấu hình MyBatis:

```xml
<mapper namespace="example.persistence.ProductMapper">

  <resultMap id="productViewMap" type="example.model.ProductView">
    <id column="id" property="id"/>
    <result column="category_id" property="categoryId"/>
    <result column="display_name" property="displayName"/>
    <result column="unit_price" property="unitPrice"/>
  </resultMap>

  <select id="findByCategoryId" resultMap="productViewMap">
    SELECT id, category_id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
  </select>

</mapper>
```

Định danh statement đầy đủ là:

```text
example.persistence.ProductMapper.findByCategoryId
```

Đây là định danh câu lệnh trong MyBatis, không phải đường dẫn file XML. Result map quy định một dòng được chuyển thành `ProductView` ra sao; `selectList` hoặc `selectMap` quyết định cách tổ chức các đối tượng trả về cho người gọi.

## 3. Gọi selectList

Khi đã có `SqlSession`:

```java
String statementId = "example.persistence.ProductMapper.findByCategoryId";
java.util.Map<String, Object> parameters = java.util.Map.of("categoryId", 10L);

java.util.List<example.model.ProductView> products =
        session.selectList(statementId, parameters);
```

Ví dụ sử dụng `Map.of`, có từ Java 9. Map này chứa tham số đầu vào `categoryId`; nó không phải map kết quả của truy vấn. Nếu cần đưa giá trị null vào map đầu vào, dùng cấu trúc cho phép null như `HashMap`, vì `Map.of` không chấp nhận giá trị null.

Các overload thường gặp:

```java
session.selectList(statementId);
session.selectList(statementId, parameter);
session.selectList(statementId, parameter, rowBounds);
```

Với ánh xạ phẳng thông thường, mỗi dòng SQL trở thành một phần tử danh sách. Nếu không có dòng phù hợp, kết quả thông thường là một danh sách rỗng.

Với result map lồng nhau có collection, MyBatis có thể tổ chức nhiều dòng join thành một đồ thị đối tượng. Khi đó số phần tử gốc trong danh sách không nhất thiết bằng số dòng vật lý của `ResultSet`; cần hiểu cấu trúc result map đang dùng.

## 4. Thứ tự danh sách đến từ truy vấn

`selectList` không tự thêm `ORDER BY`. Nếu API cần thứ tự xác định, SQL phải khai báo thứ tự phù hợp.

Trong ví dụ, `ORDER BY id` cho thứ tự theo mã. Nếu sắp theo giá, có thể cần mã làm tiêu chí phụ:

```sql
ORDER BY unit_price, id
```

Nếu không có tiêu chí phân định khi nhiều dòng cùng giá, thứ tự giữa những dòng đó có thể không ổn định. Điều này đặc biệt quan trọng khi phân trang hoặc khi giao diện cần thứ tự lặp lại được.

List phù hợp khi người gọi cần duyệt theo thứ tự, giữ mọi phần tử hoặc xử lý nhiều dòng có cùng một thuộc tính không duy nhất.

## 5. Gọi selectMap với thuộc tính khóa

Dùng chính statement và tham số ở phần trước:

```java
java.util.Map<Long, example.model.ProductView> byId =
        session.selectMap(statementId, parameters, "id");

example.model.ProductView product = byId.get(102L);
```

Các overload thường gặp:

```java
session.selectMap(statementId, mapKey);
session.selectMap(statementId, parameter, mapKey);
session.selectMap(statementId, parameter, mapKey, rowBounds);
```

`mapKey = "id"` chỉ thuộc tính trên đối tượng kết quả. Với `ProductView`, MyBatis lấy giá trị `id` của từng đối tượng để tạo khóa.

Không truyền `"product.id"` chỉ vì bảng có alias `product`, và không truyền `"category_id"` nếu thuộc tính Java thực sự tên là `categoryId`.

```text
Cột SQL category_id
    -> resultMap ánh xạ sang ProductView.categoryId
    -> selectMap dùng mapKey = "categoryId" nếu muốn lấy thuộc tính đó làm khóa
```

Tuy nhiên, chọn `categoryId` làm khóa có thể làm mất sản phẩm vì nhiều sản phẩm cùng nhóm. Tên đúng về mặt kỹ thuật vẫn cần đúng về tính duy nhất của dữ liệu.

## 6. Khóa trùng không được tự gom thành danh sách

Nếu ba sản phẩm trong ví dụ cùng `categoryId = 10`, lời gọi:

```java
java.util.Map<Long, example.model.ProductView> byCategory =
        session.selectMap(statementId, parameters, "categoryId");
```

không tạo:

```text
10 -> [Product 101, Product 102, Product 103]
```

Map có một giá trị cho mỗi khóa. Trong cách thu thập thông thường của `selectMap`, một giá trị gặp sau được đặt vào cùng khóa sẽ ghi đè giá trị trước.

Vì vậy, map có thể chỉ còn một sản phẩm cho khóa `10`. Không nên dựa vào việc “dòng cuối thắng” như một cách chọn sản phẩm mới nhất nếu truy vấn và hợp đồng chưa định nghĩa rõ điều đó.

Nếu query join tạo nhiều dòng cùng mã sản phẩm, `selectMap` cũng không tự biến các dòng đó thành một collection con. Cần một result map mô tả collection phù hợp hoặc một bước nhóm dữ liệu rõ ràng từ danh sách.

### Muốn nhóm nhiều giá trị theo khóa

Khi một danh sách chứa sản phẩm của nhiều nhóm, có thể nhóm trong Java:

```java
java.util.Map<Long, java.util.List<example.model.ProductView>> byCategory =
        products.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        example.model.ProductView::getCategoryId,
                        java.util.LinkedHashMap::new,
                        java.util.stream.Collectors.toList()));
```

Đoạn này giả định `categoryId` có giá trị hợp lệ và danh sách đã có thứ tự mong muốn. Nó tạo `Map<Long, List<ProductView>>`, một hợp đồng khác với `Map<Long, ProductView>`.

Với statement lọc một nhóm ở ví dụ đầu, chỉ có một khóa nhóm; nếu muốn nhóm nhiều nhóm thì truy vấn đầu vào phải trả tập sản phẩm tương ứng.

## 7. Khóa null và kiểu khóa cần được kiểm tra

Một thuộc tính được dùng làm khóa nên có giá trị khác null và có tính duy nhất theo hợp đồng truy vấn.

Nếu projection bỏ cột `id`, mapping sai hoặc `id` thật sự thiếu, đối tượng có thể không có khóa phù hợp. Một map cho phép khóa null có thể nhận và ghi đè các đối tượng tại cùng khóa null thay vì đưa ra lỗi mà nghiệp vụ mong muốn.

Không xem việc `selectMap` trả map là bằng chứng khóa đã hợp lệ. Nếu yêu cầu kiểm tra nghiêm ngặt khóa null hoặc trùng, lấy list rồi chủ động dựng map với quy tắc từ chối:

```java
java.util.Map<Long, example.model.ProductView> checked =
        new java.util.LinkedHashMap<>();

for (example.model.ProductView item : products) {
    Long key = java.util.Objects.requireNonNull(
            item.getId(), "Product id is required for indexing");
    if (checked.putIfAbsent(key, item) != null) {
        throw new IllegalStateException("Duplicate product id: " + key);
    }
}
```

Generic ở điểm gọi cũng phải khớp kiểu thực tế. `id` của `ProductView` trong bài là `Long`, nên dùng `Map<Long, ProductView>` và `get(102L)`. `Integer.valueOf(102)` và `Long.valueOf(102)` không phải cùng một khóa theo `equals`.

Khai báo generic sai không chuyển kiểu dữ liệu bên trong map. Cần đối chiếu kiểu khóa từ mô hình hoặc TypeHandler thực tế.

## 8. selectMap không cam kết thứ tự duyệt map

SQL có `ORDER BY` không đồng nghĩa map trả về có thứ tự duyệt tương ứng. Implementation map mặc định không phải một cam kết về insertion order cho API của ứng dụng; object factory hoặc cấu hình tùy chỉnh cũng có thể ảnh hưởng loại map.

Nếu cần duyệt theo thứ tự truy vấn và đồng thời tra cứu theo khóa, cách rõ ràng là dùng list đã sắp xếp rồi dựng `LinkedHashMap` như ví dụ kiểm tra khóa ở trên.

Nếu cần thứ tự theo khóa, có thể dùng `TreeMap` với một hợp đồng khóa phù hợp. Không nên đổi cấu trúc chỉ vì tình cờ thấy một lần chạy `selectMap` có thứ tự giống SQL.

Các đối tượng giá trị trong map không tự được sao chép thành snapshot độc lập. MyBatis có thể tái sử dụng đối tượng từ local cache; list và map tạo từ cùng dữ liệu có thể cùng tham chiếu tới các đối tượng mutable. Nếu người gọi cần một bản sao độc lập hoặc bất biến, phải thiết kế bước chuyển đổi tương ứng.

## 9. Phân biệt map chỉ mục với map của một dòng

Có hai hình dạng khác nhau:

| Hình dạng | Ý nghĩa |
| --- | --- |
| `Map<Long, ProductView>` | Nhiều đối tượng được đánh chỉ mục theo mã |
| `Map<String, Object>` | Một dòng được biểu diễn bằng các nhãn cột và giá trị |

Ví dụ XML mở rộng:

```xml
<select id="findProductRow" resultType="map">
  SELECT id, display_name, unit_price
  FROM product
  WHERE id = #{id}
</select>
```

Gọi một dòng dưới dạng map:

```java
java.util.Map<String, Object> row = session.selectOne(
        "example.persistence.ProductMapper.findProductRow",
        java.util.Map.of("id", 102L));
```

Map `row` chứa các khóa gắn với nhãn cột theo kết quả JDBC và cấu hình ánh xạ. Cần kiểm tra quy tắc viết hoa/thường và kiểu giá trị thực tế của driver nếu phụ thuộc vào các khóa đó.

Đây không phải lời gọi `selectMap(..., "id")`. `selectMap` có thể đánh chỉ mục cả những dòng đã được ánh xạ thành map nếu dùng đúng thuộc tính/khóa, nhưng lúc đó hình dạng sẽ là một map bên ngoài chứa các map dòng bên trong.

Không chỉ nhìn từ khóa `Map` trong kiểu Java; hãy xác định mỗi tầng map đại diện cho dòng, cột hay một chỉ mục nhiều đối tượng.

## 10. Dùng mapper interface với @MapKey

Nếu muốn cung cấp hợp đồng map qua mapper interface, có thể dùng `@MapKey`:

```java
package example.persistence;

import example.model.ProductView;
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface IndexedProductMapper {

    @Select("SELECT id, category_id, display_name, unit_price "
            + "FROM product WHERE category_id = #{categoryId} ORDER BY id")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "category_id", property = "categoryId"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    @MapKey("id")
    Map<Long, ProductView> findByCategoryId(
            @Param("categoryId") long categoryId);
}
```

`@MapKey("id")` thể hiện rõ map cần được tạo theo thuộc tính định danh. Các giới hạn khóa trùng, khóa null và thứ tự duyệt vẫn cần được hiểu như khi dùng `SqlSession.selectMap` trực tiếp.

Một method trả `Map` nhưng không có `@MapKey` không mặc nhiên có nghĩa là thu thập nhiều đối tượng theo khóa. Trong cơ chế mapper thông thường, nó có thể được hiểu là lấy một kết quả dạng map, với ngữ nghĩa số dòng khác. Vì vậy, annotation này là một phần quan trọng của hợp đồng map chỉ mục.

## 11. So sánh nhanh với selectOne

| Nhu cầu | API phù hợp điển hình | Khi không có dòng |
| --- | --- | --- |
| Lấy tối đa một đối tượng | `selectOne` | `null` |
| Duyệt nhiều đối tượng | `selectList` | List rỗng |
| Tra cứu nhiều đối tượng theo khóa duy nhất | `selectMap` | Map rỗng |
| Nhóm nhiều đối tượng theo một thuộc tính | `selectList` rồi nhóm hoặc một thiết kế mapping phù hợp | Theo cấu trúc nhóm đã chọn |

`selectOne` không tự thêm giới hạn một dòng. Nếu câu truy vấn trả nhiều kết quả gốc, MyBatis có thể báo `TooManyResultsException`.

`selectMap` cũng không tự tạo tính duy nhất ở SQL. Nó chỉ tổ chức kết quả theo khóa và có thể che dữ liệu trùng bằng ghi đè nếu người gọi chọn khóa sai.

## 12. RowBounds và phân trang

Có thể truyền `RowBounds`:

```java
org.apache.ibatis.session.RowBounds bounds =
        new org.apache.ibatis.session.RowBounds(0, 20);

java.util.List<example.model.ProductView> page =
        session.selectList(statementId, parameters, bounds);
```

Hoặc:

```java
java.util.Map<Long, example.model.ProductView> pageById =
        session.selectMap(statementId, parameters, "id", bounds);
```

Trong MyBatis core, `RowBounds` không tự biến SQL thành cú pháp phân trang vật lý của từng cơ sở dữ liệu. Tùy driver và cách thực thi, có thể vẫn đọc/bỏ qua nhiều dòng hơn số phần tử cuối cùng người gọi nhận được. Plugin phân trang có thể thay đổi cơ chế này nếu được cấu hình riêng.

Với dữ liệu lớn, cần SQL phân trang hoặc cơ chế truy vấn phù hợp và một `ORDER BY` xác định. Khi dùng map với khóa trùng, số khóa nhận được còn có thể nhỏ hơn số kết quả đã lấy để tạo map.

## 13. Bộ nhớ và vòng đời session

`selectList` thông thường vật chất hóa danh sách trước khi trả về. `selectMap` cũng không phải một API streaming: cơ chế thông thường lấy list rồi thu thập các phần tử vào map, nên có thể đồng thời phát sinh chi phí của list, map và các đối tượng kết quả.

Không dùng `selectMap` để tải toàn bộ một bảng lớn chỉ vì tra cứu map ở tầng Java thuận tiện. Nếu chỉ cần một số mã, hãy lọc ở SQL. Nếu cần xử lý lượng lớn theo luồng, cân nhắc `Cursor`, `ResultHandler` hoặc chia trang với hợp đồng vòng đời tài nguyên tương ứng.

Một handler tự tạo map vẫn phải giữ các giá trị trong map nếu cần trả toàn bộ map; nó không làm biến mất chi phí lưu tập kết quả cuối cùng.

Với MyBatis trực tiếp, đóng session sau đơn vị công việc:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    java.util.List<example.model.ProductView> products =
            session.selectList(statementId, parameters);
    // Sử dụng dữ liệu phù hợp với hợp đồng đã chọn.
}
```

Các ví dụ phẳng trong bài không cần giữ session mở để đọc những thuộc tính đã tải. Nếu result map có lazy loading hoặc đối tượng còn phụ thuộc tài nguyên, cần kiểm tra hợp đồng đó riêng.

## 14. Những kiểm thử nên có

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Không có dòng | List/map rỗng theo API |
| Nhiều dòng hợp lệ | Đúng số phần tử list và đúng giá trị từng trường |
| Map theo mã duy nhất | Khóa đúng kiểu, tra cứu được đúng đối tượng |
| Map theo thuộc tính trùng | Phát hiện chính sách ghi đè hoặc chủ động từ chối |
| Thuộc tính khóa thiếu | Không âm thầm coi kết quả là chỉ mục hợp lệ |
| Cần thứ tự | List theo SQL hoặc map có cấu trúc giữ thứ tự được dựng rõ ràng |
| Mapper dùng `@MapKey` | Thực sự nhận map nhiều đối tượng, không nhầm map một dòng |
| Phân trang | Kết quả và phạm vi đọc phù hợp với cơ chế phân trang thực tế |

Đặc biệt, nên có một trường hợp hai đối tượng cùng khóa để xác nhận API của ứng dụng không vô tình làm mất dữ liệu. Một bộ dữ liệu chỉ có khóa duy nhất sẽ không phát hiện được việc chọn `categoryId` thay vì `id`.

## 15. Chọn hình dạng theo hợp đồng sử dụng

Dùng list khi cần giữ mọi phần tử và thứ tự; dùng map chỉ mục khi có khóa duy nhất, khác null và người gọi cần tra cứu theo khóa. Khi một khóa có nhiều giá trị, chọn cấu trúc `Map<K, List<V>>` hoặc một mô hình quan hệ phù hợp thay vì mong `selectMap` tự nhóm.

Hình dạng kết quả là một phần của hợp đồng dữ liệu. Việc xác định rõ kiểu khóa, tính duy nhất, thứ tự và kích thước tập kết quả giúp các lời gọi `selectList` và `selectMap` ngắn gọn mà vẫn giữ được thông tin ứng dụng cần.