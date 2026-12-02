# Ánh xạ giá trị đơn, JavaBean và Map

Một truy vấn có thể chỉ trả một số đếm, một giá bán, một đối tượng sản phẩm hoặc một tập các cột không có lớp Java cố định. Chọn đúng dạng kết quả giúp mapper diễn đạt rõ dữ liệu mà tầng gọi sẽ nhận, đồng thời tránh các phép ép kiểu và giả định về số lượng hàng.

Trong chương **Ánh xạ kết quả** của MYBATIS, ba dạng thường dùng là **giá trị đơn**, **JavaBean** và **Map**. MyBatis hỗ trợ ánh xạ dữ liệu JDBC vào những dạng này trong khi ứng dụng vẫn chủ động viết SQL. Kiểu trả về của mapper và cấu hình ánh xạ phải cùng mô tả một hợp đồng dữ liệu.

Bài học dùng ví dụ đọc sản phẩm với SQL phù hợp PostgreSQL. Những ví dụ chính không cần ánh xạ quan hệ lồng nhau hoặc `TypeHandler` tùy chỉnh; trọng tâm là chọn đúng hình dạng kết quả và hiểu cách MyBatis điền giá trị.

## 1. Trước hết, tách kiểu của một hàng khỏi số lượng hàng

Hai câu hỏi cần trả lời trước khi khai báo mapper:

1. Một hàng kết quả nên được biểu diễn bằng giá trị đơn, bean hay map?
2. Truy vấn có thể trả không hàng, một hàng hay nhiều hàng?

Ví dụ:

| Dữ liệu mỗi hàng | Số lượng hàng mong muốn | Kiểu trả về phù hợp |
|---|---|---|
| Một số đếm | Một hàng | `Long` |
| Một tên sản phẩm | Không hoặc một hàng | `String` |
| Một giá bán | Không hoặc một hàng | `BigDecimal` |
| Một ID | Nhiều hàng | `List<Long>` |
| Nhiều cột sản phẩm ổn định | Không hoặc một hàng | `ProductSummary` |
| Nhiều cột sản phẩm ổn định | Nhiều hàng | `List<ProductSummary>` |
| Các cột của một hàng linh hoạt | Không hoặc một hàng | `Map<String, Object>` |
| Các cột của nhiều hàng linh hoạt | Nhiều hàng | `List<Map<String, Object>>` |
| Nhiều sản phẩm cần truy cập theo ID | Nhiều hàng | `Map<Long, ProductSummary>` với `@MapKey` thích hợp |

`Map<String, Object>` của **một hàng** và `Map<Long, ProductSummary>` dùng để **đánh chỉ mục nhiều hàng** là hai cấu trúc khác nhau. Không suy ra rằng mọi phương thức trả `Map` đều tự tập hợp được nhiều hàng của SQL.

## 2. Dữ liệu thực hành

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(150) NOT NULL,
    unit_price DECIMAL(15, 2),
    is_active BOOLEAN
);

INSERT INTO product (
    product_id, product_name, unit_price, is_active
)
VALUES (101, 'Sổ tay', 45000.00, TRUE);

INSERT INTO product (
    product_id, product_name, unit_price, is_active
)
VALUES (102, 'Bút máy', NULL, NULL);
```

Dữ liệu cố ý có một sản phẩm chưa có giá và chưa có trạng thái hoạt động. Điều này giúp quan sát sự khác nhau giữa một bản ghi có cột `NULL` với một bản ghi không tồn tại.

Khi đọc thành bean hoặc map theo các ví dụ dưới đây, truy vấn dùng những nhãn cột:

```text
id, name, price, active
```

Các alias này làm rõ hợp đồng kết quả, độc lập với tên vật lý như `product_id` hay `unit_price`. Cấu hình thông thường của MyBatis sử dụng nhãn cột do JDBC cung cấp qua `useColumnLabel=true`.

## 3. Ánh xạ một giá trị đơn

### 3.1. Số đếm

Interface:

```java
Long countProducts();
```

XML:

```xml
<select id="countProducts" resultType="java.lang.Long">
    SELECT COUNT(*) FROM product
</select>
```

Truy vấn trả một hàng chứa một giá trị. Không cần một lớp `CountResult` chỉ để có một thuộc tính số lượng nếu tầng gọi chỉ cần số đó.

Với `COUNT(*)` không có `GROUP BY`, bảng rỗng vẫn cho một hàng có giá trị `0`. Không nên suy rộng hành vi này sang mọi hàm tổng hợp: `SUM(...)` trên tập không có giá trị để cộng có thể trả `NULL`.

`Long` phù hợp hơn `Integer` khi số đếm có thể lớn. Việc chọn kiểu phải xét miền dữ liệu, không chỉ dữ liệu ít trong ví dụ.

### 3.2. Một chuỗi hoặc một số thập phân

```java
String findNameById(
    @org.apache.ibatis.annotations.Param("id") Long id
);

java.math.BigDecimal findPriceById(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findNameById" resultType="java.lang.String">
    SELECT product_name
    FROM product
    WHERE product_id = #{id}
</select>

<select id="findPriceById" resultType="java.math.BigDecimal">
    SELECT unit_price
    FROM product
    WHERE product_id = #{id}
</select>
```

Không có thuộc tính bean để đặt tên trong hai truy vấn này. MyBatis dùng kiểu scalar được khai báo để đọc giá trị cột thông qua cơ chế xử lý kiểu.

Chỉ nên chọn cột cần thiết. Nếu truy vấn chọn nhiều cột nhưng `resultType` là một giá trị đơn, không có một cấu trúc Java để lưu tất cả các cột đó. Đừng dựa vào việc đọc một cột nào đó theo thứ tự để che một hợp đồng kết quả không rõ ràng.

### 3.3. Một cột, nhiều hàng

```java
java.util.List<Long> findAllIds();
```

```xml
<select id="findAllIds" resultType="java.lang.Long">
    SELECT product_id
    FROM product
    ORDER BY product_id
</select>
```

`resultType` vẫn là `Long`, vì đó là kiểu của **mỗi phần tử**. `List` được thể hiện trong chữ ký phương thức, không phải là kiểu của một hàng.

### 3.4. Giới hạn của scalar khi có NULL

Gọi `findPriceById(102L)` có thể trả `null` vì sản phẩm tồn tại nhưng `unit_price` là `NULL`. Gọi với một ID không tồn tại cũng trả `null` do không có hàng.

Nếu nghiệp vụ phải phân biệt hai tình huống, chỉ trả một giá trị giá bán là chưa đủ. Có thể trả một DTO gồm cả ID và giá, hoặc dùng một truy vấn/hợp đồng khác biểu diễn rõ sự tồn tại.

Tránh kiểu primitive cho một phương thức có thể không có kết quả. Ví dụ một mapper trả `long` không thể nhận `null`; MyBatis có thể báo lỗi khi phương thức phải trả `null`. Kiểu `Long` biểu diễn được trạng thái đó, nhưng tầng dịch vụ vẫn phải xử lý ý nghĩa của nó.

## 4. Ánh xạ JavaBean cho một cấu trúc ổn định

Một JavaBean cung cấp tên thuộc tính và kiểu dữ liệu rõ ràng cho từng trường.

```java
package example.products;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal price;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

Lớp có constructor không tham số mặc định, các thuộc tính có getter/setter và kiểu đủ biểu diễn dữ liệu nullable. `BigDecimal` thể hiện giá thập phân; `Boolean` phân biệt `true`, `false` và `null`.

### 4.1. resultType và alias khớp thuộc tính

```java
ProductSummary findSummaryById(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findSummaryById"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    WHERE product_id = #{id}
</select>
```

Các nhãn `id`, `name`, `price`, `active` khớp thuộc tính bean. MyBatis có thể tự động điền giá trị theo tên với cấu hình ánh xạ tự động thông thường.

Không cần bật `mapUnderscoreToCamelCase` cho phương án này vì truy vấn đã cung cấp các alias khớp trực tiếp. Bật quy tắc đó cũng không tự biến `unit_price` thành thuộc tính `price`: theo quy tắc hình thức, nó tương ứng `unitPrice`, là một tên khác.

### 4.2. resultMap khi cần khai báo rõ quan hệ tên

Một phương án thay thế cho statement trên là khai báo:

```xml
<resultMap id="productSummaryMap"
           type="example.products.ProductSummary"
           autoMapping="false">
    <id property="id" column="product_id"/>
    <result property="name" column="product_name"/>
    <result property="price" column="unit_price"/>
    <result property="active" column="is_active"/>
</resultMap>
```

Rồi thay cấu hình statement thành:

```xml
<select id="findSummaryById" resultMap="productSummaryMap">
    SELECT product_id, product_name, unit_price, is_active
    FROM product
    WHERE product_id = #{id}
</select>
```

Hai đoạn `findSummaryById` là hai phương án thay thế, không khai báo trùng ID trong cùng mapper. Không đặt đồng thời `resultType` và `resultMap` để mong chúng bổ sung cho nhau.

`<id>` biểu diễn thuộc tính định danh trong ánh xạ. Nó không sinh khóa hay tạo ràng buộc trong cơ sở dữ liệu.

### 4.3. Danh sách bean

```java
java.util.List<ProductSummary> findAllSummaries();
```

```xml
<select id="findAllSummaries"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

Mỗi hàng tạo một `ProductSummary`. Không có hàng thì mapper trả danh sách rỗng. Một bean có trường `price == null` vẫn là một phần tử hợp lệ nếu bản ghi tồn tại và các dữ liệu khác như ID đã được trả về.

## 5. Map của một hàng: tên cột là khóa, giá trị JDBC là dữ liệu

Khi cấu trúc kết quả linh hoạt hoặc không muốn tạo DTO riêng, có thể ánh xạ một hàng thành map:

```java
java.util.Map<String, Object> findRowAsMap(
    @org.apache.ibatis.annotations.Param("id") Long id
);
```

```xml
<select id="findRowAsMap" resultType="map">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    WHERE product_id = #{id}
</select>
```

Với sản phẩm `101`, hình dạng mong muốn là:

```text
{
    "id":     101,
    "name":   "Sổ tay",
    "price":  45000.00,
    "active": true
}
```

Đây là một map chứa các cột của **một bản ghi**. Khóa `"id"` là nhãn cột, không phải giá trị số `101`.

### 5.1. Alias là hợp đồng tên khóa

Nếu SQL đổi `product_name AS name` thành `product_name AS title`, mã đọc `row.get("name")` không tự được cập nhật.

Trong cấu hình thông thường, tên hoặc nhãn cột JDBC quyết định khóa. Cách viết hoa, viết thường cũng có thể chịu ảnh hưởng quy tắc SQL và driver. Ví dụ dùng các alias chữ thường đơn giản để tên kết quả rõ ràng.

`mapUnderscoreToCamelCase` không phải công cụ tự đổi mọi khóa của `Map`. Không dùng thiết lập dành cho việc tìm thuộc tính bean để suy ra chắc chắn rằng một nhãn `unit_price` sẽ trở thành khóa `unitPrice`.

### 5.2. Object không mang hợp đồng kiểu như thuộc tính bean

Khi đọc:

```java
java.util.Map<String, Object> row = mapper.findRowAsMap(101L);
Object rawPrice = row.get("price");
```

Tầng gọi phải hiểu kiểu dữ liệu thực tế. Với `DECIMAL`, giá trị thường được đọc thành `BigDecimal` trong môi trường phù hợp, nhưng `Object` không cho trình biên dịch bảo đảm điều đó ở điểm sử dụng.

Không ép mọi cột số về `Long` hoặc mọi cột thời gian về `String` chỉ vì chúng nằm trong map. Thay biểu thức SQL, dùng một driver khác hoặc đổi kiểu cột có thể thay đổi kiểu giá trị thực tế.

Map phù hợp khi tính linh hoạt là yêu cầu có chủ đích. Nếu một cấu trúc đã ổn định và được nhiều tầng sử dụng, bean hoặc DTO có kiểu giúp việc đọc dữ liệu và thay đổi hợp đồng dễ kiểm soát hơn.

### 5.3. NULL có thể làm một khóa không xuất hiện

Theo cấu hình thông thường, `callSettersOnNulls` không bật. Với kết quả map, một cột có giá trị `NULL` có thể không được thêm thành một entry mang giá trị `null`.

Do đó, với sản phẩm `102`, không nên mặc định map luôn có đầy đủ bốn khóa. `row.get("price") == null` có thể do giá trị SQL là `NULL`, hoặc do không có entry tương ứng.

Nếu hợp đồng cần giữ entry cho các cột có giá trị NULL, có thể xem xét cấu hình:

```xml
<settings>
    <setting name="callSettersOnNulls" value="true"/>
</settings>
```

Đây là thiết lập có phạm vi rộng, cũng ảnh hưởng việc gọi setter cho bean. Cần chọn theo hợp đồng dữ liệu của ứng dụng, không bật chỉ để che một lỗi alias.

Với một hàng mà toàn bộ cột được chọn đều là NULL, còn có quy tắc về việc có tạo đối tượng kết quả rỗng hay không. Các ví dụ map ở đây luôn chọn `product_id` không NULL để tránh đánh đồng trường hợp đó với một bản ghi bình thường có vài cột NULL.

## 6. Nhiều hàng dạng Map cần List ở bên ngoài

Interface:

```java
java.util.List<java.util.Map<String, Object>> findAllRowsAsMaps();
```

XML:

```xml
<select id="findAllRowsAsMaps" resultType="map">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

Hình dạng kết quả:

```text
[
    {"id": 101, "name": "Sổ tay", ...},
    {"id": 102, "name": "Bút máy", ...}
]
```

`resultType="map"` mô tả từng hàng. `List<...>` trong interface mô tả tập các hàng.

Nếu giữ phương thức trả `Map<String, Object>` thông thường nhưng bỏ điều kiện `WHERE` để SQL trả nhiều hàng, MyBatis không tự biến các hàng thành các entry. Phương thức đang nhận một kết quả đơn và có thể báo lỗi vì số hàng lớn hơn một.

Cũng không nên dựa vào thứ tự lặp các entry của một map thông thường để trình bày thứ tự cột trên màn hình. Nếu giao diện cần thứ tự cột, hãy cung cấp một mô hình thứ tự rõ ràng; map không thay thế metadata của báo cáo.

## 7. Map đánh chỉ mục nhiều bean bằng @MapKey

Có tình huống tầng gọi cần tra cứu sản phẩm theo ID mà không quét một danh sách. Khi đó hình dạng mong muốn là:

```text
{
    101: ProductSummary(...),
    102: ProductSummary(...)
}
```

Khóa ngoài là giá trị ID, còn mỗi giá trị là cả một bean. Có thể khai báo:

```java
@org.apache.ibatis.annotations.MapKey("id")
java.util.Map<Long, ProductSummary> findAllSummariesById();
```

XML vẫn ánh xạ **mỗi hàng thành ProductSummary**:

```xml
<select id="findAllSummariesById"
        resultType="example.products.ProductSummary">
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price,
        is_active AS active
    FROM product
    ORDER BY product_id
</select>
```

MyBatis tạo các đối tượng kết quả rồi dùng thuộc tính `id` của từng đối tượng làm khóa map. Giá trị của `@MapKey` là tên thuộc tính trên kết quả đã ánh xạ, không nhất thiết là tên cột vật lý trong bảng.

### 7.1. Generics không tự bật cơ chế đánh chỉ mục

Chỉ viết `Map<Long, ProductSummary>` chưa mô tả được MyBatis phải lấy thuộc tính nào làm khóa. `@MapKey("id")` cung cấp thông tin đó.

Không đổi `resultType` thành `map` chỉ vì phương thức có kiểu trả về ngoài cùng là `Map`. Trong phương án này, kiểu mỗi hàng vẫn là `ProductSummary`.

### 7.2. Khóa phải phù hợp và đủ duy nhất

Nếu nhiều hàng có cùng giá trị dùng làm khóa, chúng không tự trở thành một danh sách trong map. Một giá trị có thể ghi đè giá trị khác cho cùng key.

Ví dụ, dùng trạng thái `active` làm khóa không tạo ra:

```text
true → danh sách mọi sản phẩm đang hoạt động
```

Đó là bài toán nhóm dữ liệu khác. Nếu cần nhiều đối tượng cho một khóa, hãy thiết kế cấu trúc như `Map<K, List<V>>` và bước nhóm dữ liệu rõ ràng, thay vì mong `@MapKey` tự suy ra.

Kiểu key cũng phải khớp. Nếu thuộc tính `id` là `Long`, map khai báo `Map<Long, ProductSummary>` diễn đạt đúng ý định. Generics không tự sửa một thuộc tính đang được ánh xạ sai kiểu.

## 8. Interface hoàn chỉnh cho các ví dụ chính

Interface sau tập hợp các phương án để thực hành; mỗi phương thức cần có một statement cùng ID trong XML mapper:

```java
package example.products;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.apache.ibatis.annotations.MapKey;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Long countProducts();

    String findNameById(@Param("id") Long id);

    BigDecimal findPriceById(@Param("id") Long id);

    List<Long> findAllIds();

    ProductSummary findSummaryById(@Param("id") Long id);

    List<ProductSummary> findAllSummaries();

    Map<String, Object> findRowAsMap(@Param("id") Long id);

    List<Map<String, Object>> findAllRowsAsMaps();

    @MapKey("id")
    Map<Long, ProductSummary> findAllSummariesById();
}
```

Các XML của bài được đặt trong phần tử:

```xml
<mapper namespace="example.products.ProductMapper">
    <!-- Khai báo resultMap nếu dùng, rồi các mapped statement. -->
</mapper>
```

Khi thực hành `findSummaryById`, chọn một trong hai phương án alias với `resultType` hoặc cột gốc với `resultMap`. Không khai báo cả hai statement có cùng ID.

## 9. Gọi mapper và quan sát ba hình dạng

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Long count = mapper.countProducts();
    ProductSummary product = mapper.findSummaryById(101L);
    java.util.Map<String, Object> row = mapper.findRowAsMap(101L);
    java.util.Map<Long, ProductSummary> productsById =
        mapper.findAllSummariesById();

    System.out.println(count);
    System.out.println(product.getName());
    System.out.println(row.get("name"));
    System.out.println(productsById.get(101L).getName());
}
```

Dữ liệu mẫu bảo đảm sản phẩm `101` tồn tại. Trong mã nghiệp vụ, các lời gọi tìm theo ID phải xử lý trường hợp không có bản ghi trước khi gọi getter hoặc truy cập dữ liệu sâu hơn.

Khác biệt tại điểm sử dụng:

```text
Scalar:       price
JavaBean:     product.getPrice()
Map một hàng: row.get("price")
Map theo ID:  productsById.get(101L).getPrice()
```

Đây là các hợp đồng khác nhau. Một tên phương thức tốt và kiểu trả về rõ ràng giúp tầng gọi biết nó đang nhận dạng nào.

## 10. Số lượng hàng và NULL theo từng dạng kết quả

| Dạng trả về | Không có hàng | Một hàng có dữ liệu | Nhiều hàng |
|---|---|---|---|
| Scalar dạng tham chiếu | `null` | Giá trị đã đọc, có thể `null` nếu cột NULL | Lỗi nếu phương thức yêu cầu một kết quả đơn |
| JavaBean đơn | `null` | Một đối tượng được ánh xạ | Lỗi nếu phương thức yêu cầu một kết quả đơn |
| Map của một hàng | `null` | Một map chứa dữ liệu cột theo cấu hình | Lỗi nếu phương thức yêu cầu một kết quả đơn |
| `List<T>` | Danh sách rỗng | Một phần tử | Nhiều phần tử |
| Map đánh chỉ mục với `@MapKey` | Map rỗng | Một entry nếu khóa hợp lệ | Nhiều entry theo khóa; có nguy cơ ghi đè nếu trùng key |

Bảng mô tả các truy vấn thông thường có ít nhất một giá trị nhận diện không NULL cho hàng đối tượng. Những truy vấn chỉ trả một hàng toàn NULL cần được hiểu thêm theo cấu hình tạo đối tượng rỗng.

Không dùng `LIMIT 1` chỉ để loại bỏ lỗi nhiều kết quả nếu nghiệp vụ thực sự kỳ vọng tính duy nhất. Cần xác định vì sao SQL có nhiều hàng, liệu điều kiện hoặc ràng buộc dữ liệu có thiếu hay không, và nếu chọn một hàng thì tiêu chí chọn là gì.

## 11. Lựa chọn dạng kết quả theo mục đích sử dụng

| Nhu cầu | Lựa chọn thường phù hợp | Điều cần giữ rõ |
|---|---|---|
| Một phép kiểm tra, số đếm hoặc một cột | Scalar | Kiểu dữ liệu, NULL và số lượng hàng |
| Màn hình hoặc API có trường ổn định | JavaBean hoặc DTO có kiểu | Tên cột, thuộc tính, kiểu và hợp đồng thay đổi |
| Báo cáo có cột linh hoạt | Map hoặc danh sách map | Nhãn cột, kiểu giá trị thực tế, NULL và metadata |
| Truy cập nhiều đối tượng theo khóa | Map với `@MapKey` | Thuộc tính dùng làm key phải đúng và không trùng ngoài ý muốn |

Không trả toàn bộ bean nếu tầng gọi chỉ cần số lượng. Cũng không chuyển mọi truy vấn sang map chỉ để tránh khai báo lớp Java: các phép ép kiểu và tên khóa chuỗi có thể đẩy sự thiếu rõ ràng sang nhiều nơi khác trong ứng dụng.

Nếu dùng map làm dữ liệu công khai của API, cần kiểm soát những cột được chọn. Một thay đổi từ danh sách cột rõ ràng sang `SELECT *` có thể vô tình thay đổi hình dạng phản hồi hoặc đưa thêm dữ liệu không cần thiết vào kết quả.

## 12. Những lỗi thường gặp

| Cách làm hoặc hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `resultType="java.util.List"` cho danh sách bean | Nhầm kiểu tập kết quả với kiểu mỗi hàng | Dùng kiểu phần tử trong XML, `List<T>` trong interface |
| Map đơn nhận truy vấn nhiều hàng | Nhầm map của một hàng với map đánh chỉ mục | Dùng `List<Map<...>>` hoặc `@MapKey` theo nhu cầu |
| Map theo ID mất một số hàng | Nhiều hàng có cùng thuộc tính dùng làm key | Chọn key duy nhất hoặc dùng cấu trúc nhóm dữ liệu |
| `price` trong bean là `null` dù bảng có giá | Cột chưa có alias/mapping phù hợp | Khớp `unit_price` với thuộc tính `price` |
| `row.get("price")` trả `null` | Cột NULL, khóa không được thêm hoặc alias không khớp | Xem SQL, nhãn cột và cấu hình NULL |
| Primitive không nhận được kết quả | Truy vấn trả không hàng hoặc giá trị NULL | Dùng kiểu tham chiếu và xử lý ý nghĩa NULL |
| Ép kiểu một giá trị trong map bị lỗi | Giả định sai về kiểu JDBC | Chọn DTO có kiểu hoặc kiểm soát, chuyển đổi dữ liệu rõ ràng |
| Dùng `@MapKey("product_id")` khi bean chỉ có `id` | Nhầm tên cột với thuộc tính kết quả | Dùng thuộc tính đã được ánh xạ, ở đây là `id` |

Một mapper không ném lỗi chưa đủ để kết luận kết quả đúng. Những lỗi như thiếu thuộc tính bean hoặc ghi đè key trong map có thể tạo dữ liệu trông hợp lệ nhưng thiếu thông tin. Cần đối chiếu các trường, số phần tử và key cụ thể mà nghiệp vụ cần dùng.

## 13. Bài tập thực hành

Với dữ liệu mẫu, thực hiện lần lượt:

1. Đọc giá của sản phẩm `101`, sản phẩm `102` và một ID không tồn tại. Giải thích hai nguyên nhân khác nhau có thể dẫn đến `null` ở phương thức scalar.
2. Đọc sản phẩm `102` thành bean, xác định ID vẫn có giá trị dù `price` và `active` là NULL.
3. Đọc cùng sản phẩm thành map và quan sát tập key thực tế theo cấu hình `callSettersOnNulls` đang dùng.
4. Đọc toàn bộ dữ liệu bằng `List<ProductSummary>` và `List<Map<String, Object>>`; đối chiếu hình dạng tại điểm sử dụng.
5. Nhận `Map<Long, ProductSummary>` bằng `@MapKey("id")` và tra sản phẩm `101` bằng key `101L`.
6. Phân tích hậu quả nếu chọn một thuộc tính không duy nhất làm `@MapKey`, hoặc nếu bỏ annotation nhưng vẫn giữ kiểu trả về map đánh chỉ mục.

Trước khi hoàn thành một mapper đọc dữ liệu, hãy mô tả được kiểu của mỗi hàng, số lượng hàng hợp lệ, tên và kiểu của từng giá trị cần dùng, cùng cách biểu diễn NULL. Những quyết định này giúp SQL, Mapper và đối tượng Java giữ được cùng một hợp đồng khi ứng dụng phát triển.