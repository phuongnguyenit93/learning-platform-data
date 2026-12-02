# Thêm điều kiện truy vấn bằng if

Trong MYBATIS, ứng dụng chủ động viết SQL và ánh xạ tham số, kết quả về Java. Một chức năng tìm kiếm thường có nhiều bộ lọc tùy chọn: trạng thái, tên, khoảng giá hoặc số lượng tồn. Thay vì tạo một statement riêng cho mọi tổ hợp, phần tử `<if>` cho phép thêm một đoạn SQL khi biểu thức điều kiện của nó đúng.

Bài học thuộc chương **SQL động**, tập trung vào cách thêm điều kiện có chủ đích, xử lý `null`, chuỗi rỗng, giá trị `false` và `0`, đồng thời giữ cấu trúc `WHERE` hợp lệ. Các ví dụ nối Mapper, ánh xạ kết quả và kiểm thử với những yêu cầu thực tế của ứng dụng Java hoặc Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Giải thích khi nào MyBatis đánh giá `<if test="...">`.
- Viết bộ lọc tùy chọn bằng nhiều `<if>` độc lập.
- Giữ `WHERE`, `AND`, dấu ngoặc và tham số nhất quán.
- Phân biệt không cung cấp bộ lọc với lọc theo `false`, `0` hoặc SQL `NULL`.
- Dùng đúng đường dẫn khi có JavaBean và `@Param`.
- Kiểm tra những tổ hợp điều kiện có thể làm sai cú pháp hoặc ý nghĩa truy vấn.

## 2. if lựa chọn đoạn SQL, không kiểm tra từng hàng trong bảng

Cấu trúc cơ bản:

```xml
<if test="status != null">
    AND p.status = #{status}
</if>
```

MyBatis đánh giá biểu thức `test` trên đối tượng tham số để quyết định có đưa phần nội dung vào SQL được tạo hay không.

Luồng khái quát:

```text
Tham số Java
    → đánh giá các test
    → tạo SQL cùng danh sách tham số liên kết
    → JDBC gửi statement tới cơ sở dữ liệu
    → cơ sở dữ liệu lọc các hàng theo SQL
    → MyBatis ánh xạ kết quả về Java
```

Nếu `status = null`, đoạn `AND p.status = ...` không xuất hiện. Nếu `status = "ACTIVE"`, đoạn đó được thêm vào và giá trị được liên kết qua JDBC.

`test` không phải điều kiện SQL được gửi nguyên văn tới cơ sở dữ liệu. `<if>` cũng không phải hàm `IF` hoặc biểu thức `CASE` của một dialect SQL. Cơ sở dữ liệu chưa tham gia kiểm tra từng hàng khi MyBatis quyết định có thêm đoạn SQL hay không.

### 2.1. test và placeholder giải quyết hai vấn đề

| Thành phần | Vai trò |
| --- | --- |
| `test="status != null"` | Quyết định cấu trúc SQL có phần điều kiện đó không |
| `#{status}` | Cung cấp giá trị tham số cho phần SQL đã được chọn |

Không viết `test="#{status} != null"`. Trong `test`, dùng tên thuộc tính và biểu thức OGNL; trong phần SQL, dùng placeholder MyBatis cho giá trị.

## 3. Các if độc lập đều có thể được thêm

```xml
<if test="status != null">
    AND p.status = #{status}
</if>

<if test="minPrice != null">
    AND p.price &gt;= #{minPrice}
</if>
```

Nếu cả hai test đúng, SQL chứa cả hai điều kiện, được nối bằng `AND` trong ví dụ. Không có hành vi “chỉ chạy nhánh đầu tiên” như một chuỗi `if`–`else if`.

| status | minPrice | Phần được thêm |
| --- | --- | --- |
| `null` | `null` | Không có cả hai bộ lọc |
| `ACTIVE` | `null` | Lọc trạng thái |
| `null` | `100000` | Lọc giá tối thiểu |
| `ACTIVE` | `100000` | Lọc cả trạng thái và giá |

Nếu nghiệp vụ yêu cầu chỉ chọn một trong các nhánh, có thể cần `choose` với `when`/`otherwise`, hoặc một thiết kế tham số khác. Đừng dùng nhiều `<if>` độc lập rồi suy ra chúng loại trừ nhau.

## 4. Ví dụ: tìm sản phẩm với nhiều bộ lọc tùy chọn

### 4.1. Schema minh họa

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category_id BIGINT,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    enabled BOOLEAN NOT NULL,
    stock_quantity INTEGER NOT NULL,
    UNIQUE (tenant_id, sku)
);
```

Cú pháp `BOOLEAN` cần được điều chỉnh nếu hệ quản trị của ứng dụng biểu diễn cờ theo cách khác. Nguyên tắc phân biệt `null` và `false` ở đầu vào Java vẫn giữ nguyên.

Giả định hợp đồng tìm kiếm:

- `tenantId` bắt buộc và do ngữ cảnh ứng dụng đáng tin cậy cung cấp.
- `filter` có thể là `null`, nghĩa là không thêm bộ lọc tùy chọn.
- Một thuộc tính bộ lọc là `null` nghĩa là không sử dụng bộ lọc đó.
- Giá tối thiểu/tối đa bao gồm biên.
- `enabled = false` là yêu cầu lọc có ý nghĩa, không phải “không lọc”.
- `minimumStock = 0` cũng là một giá trị hợp lệ.
- `namePattern` là mẫu `LIKE` đã được phía gọi chuẩn bị theo hợp đồng tìm kiếm.

### 4.2. JavaBean chứa bộ lọc

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductFilter {
    private Long categoryId;
    private String status;
    private String namePattern;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;
    private Boolean enabled;
    private Integer minimumStock;

    public Long getCategoryId() { return categoryId; }
    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getNamePattern() { return namePattern; }
    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public BigDecimal getMaxPrice() { return maxPrice; }
    public void setMaxPrice(BigDecimal maxPrice) {
        this.maxPrice = maxPrice;
    }

    public Boolean getEnabled() { return enabled; }
    public void setEnabled(Boolean enabled) { this.enabled = enabled; }

    public Integer getMinimumStock() { return minimumStock; }
    public void setMinimumStock(Integer minimumStock) {
        this.minimumStock = minimumStock;
    }
}
```

Dùng wrapper `Boolean`, `Integer`, `Long` giúp biểu diễn trạng thái chưa cung cấp bằng `null`. Với `boolean` hoặc `int`, giá trị mặc định `false`, `0` không tự phân biệt được với một lựa chọn rõ ràng của người dùng.

### 4.3. Kiểu phần tử kết quả

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Boolean enabled;
    private Integer stockQuantity;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }

    public Boolean getEnabled() { return enabled; }
    public void setEnabled(Boolean enabled) { this.enabled = enabled; }

    public Integer getStockQuantity() { return stockQuantity; }
    public void setStockQuantity(Integer stockQuantity) {
        this.stockQuantity = stockQuantity;
    }
}
```

### 4.4. Mapper interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

Tên trong `@Param` là một phần hợp đồng với XML. Các test và placeholder truy cập `filter.status`, `filter.minPrice`, còn phạm vi bắt buộc dùng `tenantId`.

### 4.5. Mapper XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <resultMap id="productViewMap"
               type="com.example.product.ProductView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="product_name" />
        <result property="price" column="price" />
        <result property="enabled" column="enabled" />
        <result property="stockQuantity" column="stock_quantity" />
    </resultMap>

    <select id="search" resultMap="productViewMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.price,
            p.enabled,
            p.stock_quantity
        FROM product p
        <where>
            p.tenant_id = #{tenantId}

            <if test="filter != null and filter.categoryId != null">
                AND p.category_id = #{filter.categoryId}
            </if>

            <if test="filter != null and filter.status != null and filter.status != ''">
                AND p.status = #{filter.status}
            </if>

            <if test="filter != null and filter.namePattern != null and filter.namePattern != ''">
                AND p.product_name LIKE #{filter.namePattern}
            </if>

            <if test="filter != null and filter.minPrice != null">
                AND p.price &gt;= #{filter.minPrice}
            </if>

            <if test="filter != null and filter.maxPrice != null">
                AND p.price &lt;= #{filter.maxPrice}
            </if>

            <if test="filter != null and filter.enabled != null">
                AND p.enabled = #{filter.enabled}
            </if>

            <if test="filter != null and filter.minimumStock != null">
                AND p.stock_quantity &gt;= #{filter.minimumStock}
            </if>
        </where>
        ORDER BY p.id
    </select>

</mapper>
```

`tenantId` không nằm trong một `<if>` tùy chọn. Lớp dịch vụ cần kiểm tra nó hợp lệ trước lời gọi Mapper; không biến thiếu thông tin tenant thành yêu cầu đọc dữ liệu của mọi tenant.

Ví dụ chưa bổ sung phân trang để tập trung vào cấu trúc điều kiện. Với màn hình có lượng dữ liệu lớn, hợp đồng giới hạn/sắp xếp kết quả cần được thiết kế riêng thay vì bỏ mặc một truy vấn không có bộ lọc tùy chọn.

## 5. Xem SQL được tạo cho một tổ hợp cụ thể

Phía gọi:

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100000.00"));
filter.setEnabled(Boolean.FALSE);
filter.setMinimumStock(0);

List<ProductView> products = mapper.search(7L, filter);
```

SQL về mặt cấu trúc có thể được diễn giải như sau:

```sql
SELECT
    p.id,
    p.sku,
    p.product_name,
    p.price,
    p.enabled,
    p.stock_quantity
FROM product p
WHERE p.tenant_id = ?
  AND p.status = ?
  AND p.price >= ?
  AND p.enabled = ?
  AND p.stock_quantity >= ?
ORDER BY p.id;
```

Danh sách giá trị liên kết tương ứng:

```text
7
ACTIVE
100000.00
false
0
```

`categoryId`, `namePattern`, `maxPrice` chưa được cung cấp nên không có các điều kiện đó. Hai giá trị `false`, `0` vẫn được dùng vì test kiểm tra sự hiện diện bằng `!= null`.

Nếu `mapper.search(7L, null)` được gọi theo hợp đồng ví dụ, SQL vẫn có `WHERE p.tenant_id = ?`. Các bộ lọc tùy chọn không làm biến mất phạm vi bắt buộc.

## 6. Giữ WHERE hợp lệ khi các điều kiện vắng mặt

### 6.1. Cách viết dễ sinh lỗi

```xml
SELECT id, product_name
FROM product
WHERE
<if test="status != null">
    status = #{status}
</if>
```

Nếu `status = null`, SQL còn `WHERE` mà không có điều kiện.

Một lỗi khác:

```xml
WHERE
<if test="status != null">
    AND status = #{status}
</if>
```

Khi test đúng, có thể tạo `WHERE AND ...` nếu không có cơ chế xử lý tiền tố.

### 6.2. where hỗ trợ ghép cấu trúc

```xml
<where>
    <if test="status != null">
        AND status = #{status}
    </if>
    <if test="minPrice != null">
        AND price &gt;= #{minPrice}
    </if>
</where>
```

Đoạn minh họa dùng tham số có các thuộc tính trực tiếp `status`, `minPrice`, khác với đường dẫn `filter.*` trong ví dụ hoàn chỉnh.

`<where>` thêm từ khóa khi có nội dung và loại bỏ tiền tố `AND`/`OR` phù hợp ở đầu nội dung được ghép. Nếu không có điều kiện nào, nó không tạo một mệnh đề `WHERE` rỗng.

Nhưng SQL không có `WHERE` có thể là một truy vấn rộng hơn dự kiến. `<where>` giải quyết cú pháp, không tự quyết định phạm vi dữ liệu nào được phép truy vấn.

### 6.3. Điều kiện cố định cũng là một cách tổ chức

Nếu luôn có tenant bắt buộc, có thể dùng:

```xml
WHERE p.tenant_id = #{tenantId}
<if test="filter != null and filter.status != null">
    AND p.status = #{filter.status}
</if>
```

Hoặc một số dự án dùng `WHERE 1 = 1` để nối các `AND`. Cả hai cách vẫn cần hợp đồng bộ lọc và phạm vi dữ liệu rõ ràng. `<where>` thường hữu ích hơn khi toàn bộ điều kiện là tùy chọn hoặc cần quy ước ghép thống nhất.

Không đồng thời viết `WHERE` bên ngoài rồi bọc `<where>` bên trong, vì có thể tạo hai từ khóa `WHERE`.

## 7. Phân biệt các loại giá trị đầu vào

### 7.1. null và chuỗi rỗng

```xml
<if test="filter != null and filter.status != null and filter.status != ''">
    AND p.status = #{filter.status}
</if>
```

Kiểm tra này bỏ qua `null` và `""`, nhưng không tự coi `"   "` là rỗng.

Nên chuẩn hóa dữ liệu ở ranh giới ứng dụng trước khi gọi Mapper, chẳng hạn:

```java
String normalized = rawStatus == null ? null : rawStatus.trim();
if (normalized != null && normalized.isEmpty()) {
    normalized = null;
}
filter.setStatus(normalized);
```

Đoạn mã giả định `filter` đã được khởi tạo và `rawStatus` là đầu vào. Sau chuẩn hóa, còn cần kiểm tra trạng thái có thuộc tập giá trị hợp lệ hay không. `<if>` không thay thế validation nghiệp vụ.

### 7.2. false là một lựa chọn có dữ liệu

Không nên dùng:

```xml
<if test="filter.enabled">
    AND p.enabled = #{filter.enabled}
</if>
```

nếu cần hỗ trợ cả “chỉ bật” và “chỉ tắt”. Test theo giá trị boolean sẽ không thêm điều kiện khi giá trị là `false`.

Dùng:

```xml
<if test="filter != null and filter.enabled != null">
    AND p.enabled = #{filter.enabled}
</if>
```

Bộ lọc có ba trạng thái:

| enabled | Ý nghĩa |
| --- | --- |
| `null` | Không lọc theo cờ |
| `true` | Chỉ lấy sản phẩm đang bật |
| `false` | Chỉ lấy sản phẩm đang tắt |

### 7.3. 0 khác với không cung cấp

Nếu `minimumStock = 0` hợp lệ, không dùng test dựa vào tính đúng/sai của giá trị số như một cách kiểm tra hiện diện. Dùng `minimumStock != null` và validation cho miền số hợp lệ.

Điều này cũng đúng với giá bằng 0 hoặc các mã số mà 0 có ý nghĩa trong miền dữ liệu. Không ghép điều kiện `number != ''` vào kiểm tra số như một thói quen dành cho chuỗi; biểu thức có thể phát sinh chuyển kiểu không cần thiết và không mô tả đúng hợp đồng.

### 7.4. Bỏ điều kiện khác với tìm SQL NULL

Nếu `categoryId = null` mang nghĩa không lọc, `<if>` bỏ điều kiện category. Nó không có nghĩa “chỉ lấy sản phẩm chưa có danh mục”.

Muốn tìm dữ liệu chưa có danh mục, cần một lựa chọn đầu vào rõ ràng, rồi tạo:

```sql
p.category_id IS NULL
```

Không dùng `p.category_id = #{categoryId}` với giá trị null để thay cho `IS NULL`. So sánh bằng với SQL `NULL` không có cùng ý nghĩa.

Nếu đồng thời có lựa chọn “chưa có danh mục” và một `categoryId` cụ thể, hãy xác thực hoặc dùng cấu trúc nhánh phù hợp để tránh sinh hai điều kiện mâu thuẫn.

## 8. OGNL trong test: rõ tên, đúng kiểu và bảo vệ null

Biểu thức `test` dùng OGNL để truy cập đối tượng tham số.

### 8.1. Bảo vệ đối tượng lồng nhau

```xml
<if test="filter != null and filter.categoryId != null">
```

đặt kiểm tra đối tượng ngoài trước khi truy cập thuộc tính. Với các cấu trúc sâu hơn, cần cùng nguyên tắc:

```xml
<if test="filter != null and filter.owner != null and filter.owner.id != null">
    AND p.owner_id = #{filter.owner.id}
</if>
```

Đây là ví dụ mở rộng, giả định bộ lọc và schema có những thuộc tính/cột tương ứng. Không sao chép vào Mapper chính khi mô hình chưa có chúng.

### 8.2. Tên @Param quyết định đường dẫn

Với `@Param("filter") ProductFilter filter`, dùng `filter.status`. Nếu Mapper chỉ nhận một JavaBean trực tiếp không bọc `@Param`, đường dẫn có thể là `status`.

Tên biến trong chữ ký Java không tự thay cho tên đã công bố bằng `@Param`. Đổi annotation từ `filter` sang `criteria` thì các test và placeholder phải được cập nhật nhất quán.

### 8.3. Chuỗi hằng một ký tự cần rõ kiểu

Khi so sánh chuỗi trạng thái, cách viết sau tránh nhầm một literal một ký tự thành ký tự thay vì chuỗi trong biểu thức OGNL:

```xml
<if test='filter != null and "A".equals(filter.status)'>
    AND p.status = #{filter.status}
</if>
```

Ví dụ này chỉ minh họa so sánh chuỗi trong `test`. Khi chỉ cần kiểm tra có bộ lọc trạng thái, dùng `!= null` như phần chính vẫn rõ hơn việc nhúng nhiều mã nghiệp vụ vào XML.

### 8.4. Đừng biến test thành lớp xử lý nghiệp vụ

Test ngắn phù hợp với việc quyết định có thêm một đoạn SQL. Chuẩn hóa nhiều trường, gọi dịch vụ, kiểm tra quyền hoặc tính giá không nên trở thành một biểu thức OGNL dài khó kiểm tra.

Chuẩn bị một đối tượng bộ lọc hợp lệ trước, rồi để XML mô tả cấu trúc truy vấn.

## 9. Ký tự XML và điều kiện so sánh SQL

Trong Mapper XML, dấu nhỏ hơn phải được biểu diễn hợp lệ:

```xml
AND p.price &lt;= #{filter.maxPrice}
```

Cơ sở dữ liệu nhận toán tử `<=`; chuỗi `&lt;` phục vụ cú pháp XML.

Một lựa chọn khác là chỉ dùng CDATA quanh biểu thức có ký tự đặc biệt:

```xml
<if test="filter != null and filter.maxPrice != null">
    AND p.price <![CDATA[ <= ]]> #{filter.maxPrice}
</if>
```

Không bọc toàn bộ phần có `<if>` trong một CDATA lớn rồi kỳ vọng thẻ đó vẫn được MyBatis xử lý như một phần tử động. Nội dung trong CDATA là văn bản đối với bộ phân tích XML.

Tương tự, nếu cần ký tự đặc biệt ngay trong thuộc tính `test`, phải viết biểu thức và escape theo cú pháp XML thích hợp. Có thể dùng các từ như `and`, `or` để biểu thức dễ đọc thay vì tự tạo một chuỗi ký hiệu khó bảo trì.

## 10. LIKE vẫn cần hợp đồng tìm kiếm riêng

Trong ví dụ:

```xml
AND p.product_name LIKE #{filter.namePattern}
```

giá trị mẫu được truyền bằng placeholder. Phía gọi có thể chuẩn bị:

```java
filter.setNamePattern("%bàn phím%");
```

Điều này mang nghĩa tìm theo mẫu chứa chuỗi đó, tùy quy tắc so sánh chữ hoa/thường và collation của cơ sở dữ liệu.

Cần quyết định người dùng được nhập mẫu hay chỉ nhập văn bản thông thường:

- Nếu đầu vào là mẫu, `%` và `_` là ký tự có nghĩa trong `LIKE`.
- Nếu đầu vào cần tìm đúng các ký tự ấy theo nghĩa đen, phải có quy tắc escape và mệnh đề `ESCAPE` phù hợp với dialect.

Liên kết tham số bằng `#{...}` xử lý giá trị như dữ liệu của statement; nó không tự bỏ ý nghĩa wildcard trong `LIKE`.

Không dùng:

```xml
AND p.product_name LIKE '%${filter.namePattern}%'
```

để ghép chuỗi tùy ý từ yêu cầu vào SQL. `${...}` chèn văn bản vào statement; `<if>` không làm cơ chế chèn văn bản đó trở thành liên kết tham số.

## 11. Nhóm AND/OR phải có dấu ngoặc đúng

Giả sử một tùy chọn muốn tìm theo SKU hoặc tên, nhưng vẫn giới hạn trong tenant:

```sql
WHERE p.tenant_id = ?
  AND p.sku = ?
   OR p.product_name LIKE ?
```

Do ưu tiên toán tử, điều kiện có thể được hiểu theo cách cho phép nhánh tên không còn bị giới hạn bởi tenant như mong muốn.

Cấu trúc đúng cho hợp đồng “trong tenant, khớp SKU hoặc tên” là:

```sql
WHERE p.tenant_id = ?
  AND (
      p.sku = ?
      OR p.product_name LIKE ?
  )
```

Khi tạo nhóm bằng `<if>`, phải bảo đảm dấu ngoặc có nội dung hợp lệ cho mọi tổ hợp. `<where>` chỉ hỗ trợ ghép tiền tố ở phạm vi của nó, không tự suy luận dấu ngoặc và không sửa mọi chuỗi `OR` rời rạc trong nhóm.

Nếu số lựa chọn và nhánh trở nên phức tạp, hãy thiết kế lại nhóm điều kiện bằng các phần tử hỗ trợ như `trim`, `choose` hoặc tách truy vấn theo hợp đồng rõ ràng. Không chỉ thêm nhiều `<if>` rồi hy vọng mọi tổ hợp đều đúng logic.

## 12. Kiểm tra khoảng và điều kiện bắt buộc trước Mapper

Hai test độc lập cho giá tạo được khoảng:

```xml
<if test="filter != null and filter.minPrice != null">
    AND p.price &gt;= #{filter.minPrice}
</if>
<if test="filter != null and filter.maxPrice != null">
    AND p.price &lt;= #{filter.maxPrice}
</if>
```

Nhưng chúng không tự xác nhận `minPrice <= maxPrice`.

Một phần validation ở Java:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Thiếu tenantId");
}

if (filter != null) {
    if (filter.getMinPrice() != null
            && filter.getMaxPrice() != null
            && filter.getMinPrice().compareTo(filter.getMaxPrice()) > 0) {
        throw new IllegalArgumentException("Khoảng giá không hợp lệ");
    }

    if (filter.getMinimumStock() != null
            && filter.getMinimumStock() < 0) {
        throw new IllegalArgumentException("Tồn tối thiểu không hợp lệ");
    }
}
```

Các đoạn này giả định nằm trong lớp dịch vụ hoặc lớp chuẩn bị truy vấn. Các quy tắc giá âm, trạng thái hợp lệ và quyền truy cập tenant cần được bổ sung theo miền nghiệp vụ thực tế.

Một bộ lọc thiếu thông tin bắt buộc không nên được biến thành truy vấn rộng chỉ vì `<if>` thấy giá trị null và bỏ điều kiện. Đặc biệt, không dùng lại nguyên fragment tìm kiếm tùy chọn cho `UPDATE` hoặc `DELETE` rồi để mọi điều kiện có thể cùng biến mất.

## 13. Kiểm thử các tổ hợp có ý nghĩa

Các kiểm tra dưới đây là hướng dẫn thực hành cho ứng dụng, giả định dữ liệu và framework kiểm thử đã được chuẩn bị. Không chỉ kiểm tra XML được nạp; cần đi qua Mapper để xác nhận SQL động và dữ liệu thực tế.

Một bộ dữ liệu phân biệt được các nhánh có thể là:

| id | tenant | status | price | enabled | stock |
| --- | --- | --- | --- | --- | --- |
| 10 | 7 | ACTIVE | 100000 | true | 5 |
| 11 | 7 | ACTIVE | 200000 | false | 0 |
| 12 | 7 | INACTIVE | 300000 | true | 10 |
| 20 | 8 | ACTIVE | 100000 | true | 5 |

Dữ liệu cần có các cột còn lại hợp lệ theo schema, chẳng hạn SKU khác nhau và tên rõ ràng.

### 13.1. null không làm mất phạm vi tenant

```java
List<ProductView> products = mapper.search(7L, null);
assertEquals(3, products.size());
assertEquals(Long.valueOf(10L), products.get(0).getId());
assertEquals(Long.valueOf(12L), products.get(2).getId());
```

Sản phẩm `20` của tenant khác không được xuất hiện dù có cùng trạng thái và giá.

### 13.2. false vẫn thêm điều kiện

```java
ProductFilter filter = new ProductFilter();
filter.setEnabled(Boolean.FALSE);

List<ProductView> products = mapper.search(7L, filter);
assertEquals(1, products.size());
assertEquals(Long.valueOf(11L), products.get(0).getId());
assertEquals(Boolean.FALSE, products.get(0).getEnabled());
```

Ca này phát hiện test dựa vào giá trị boolean thay vì sự hiện diện.

### 13.3. Nhiều if cùng tham gia và giữ biên khoảng

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100000"));
filter.setMaxPrice(new java.math.BigDecimal("100000"));

List<ProductView> products = mapper.search(7L, filter);
assertEquals(1, products.size());
assertEquals(Long.valueOf(10L), products.get(0).getId());
```

Nếu một nhánh giá không được thêm đúng hoặc biên bị viết thành so sánh khác, dữ liệu kỳ vọng có thể thay đổi.

### 13.4. Những ca nên bổ sung theo hợp đồng

| Ca | Điều cần xác nhận |
| --- | --- |
| Filter null và filter rỗng | Không sinh WHERE/AND sai, vẫn giữ điều kiện bắt buộc |
| Mỗi bộ lọc riêng lẻ | Đúng nhánh và đường dẫn tham số |
| Nhiều bộ lọc cùng đúng | Các điều kiện cùng được áp dụng |
| Giá bằng 0, tồn tối thiểu bằng 0 | Giá trị hợp lệ không bị bỏ do test theo tính đúng/sai |
| Chuỗi rỗng, chỉ khoảng trắng | Chính sách chuẩn hóa và validation đúng |
| Khoảng giá ngược | Bị chặn theo hợp đồng trước truy vấn |
| Mẫu LIKE có wildcard | Ngữ nghĩa mẫu hoặc escape đúng quyết định |
| Không có dòng phù hợp | Collection rỗng, không phải lỗi ánh xạ |
| Nhóm OR | Điều kiện bắt buộc vẫn áp dụng cho toàn nhóm |

Không nhất thiết liệt kê mọi tổ hợp của hàng chục cờ nếu chúng không tạo logic khác nhau. Hãy bao phủ các ranh giới, tương tác và tổ hợp có thể làm hỏng cú pháp, phạm vi hoặc ý nghĩa lọc.

Có thể quan sát SQL/BoundSql và các tham số để chẩn đoán phần được thêm, nhưng so sánh chuỗi SQL sau định dạng không thay thế việc kiểm tra dữ liệu đúng. Chú ý dữ liệu nhạy cảm khi cấu hình log trong ứng dụng thực tế.

## 14. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xem |
| --- | --- |
| SQL có WHERE rỗng hoặc WHERE AND | Ghép mệnh đề chưa có cơ chế xử lý tiền tố |
| Truyền false nhưng vẫn nhận cả true | Test kiểm tra giá trị cờ thay vì `!= null` |
| Giá hoặc số lượng 0 bị bỏ | Dùng điều kiện hiện diện không đúng kiểu |
| Thiếu filter gây lỗi truy cập thuộc tính | Chưa bảo vệ đối tượng ngoài hoặc chưa quy định non-null |
| Test không tìm được thuộc tính | Đường dẫn không khớp `@Param`/JavaBean |
| Có nhiều bộ lọc nhưng chỉ muốn một nhánh | Đang dùng nhiều if độc lập cho một yêu cầu loại trừ |
| SQL không lỗi nhưng trả quá rộng | Điều kiện bắt buộc bị bọc trong if tùy chọn hoặc nhóm OR sai |
| Tìm null không có kết quả mong muốn | Dùng so sánh bằng thay cho IS NULL |
| XML không nạp được | Ký tự nhỏ hơn chưa escape hoặc cấu trúc XML sai |
| Thẻ if xuất hiện như văn bản | Đã đặt thẻ động trong CDATA hoặc cấu hình nguồn SQL không phù hợp |

Sửa theo hợp đồng tham số và SQL được tạo. Không đổi `#{...}` thành `${...}` chỉ để tránh một lỗi tên tham số; điều đó làm thay đổi cơ chế liên kết thay vì sửa đúng đường dẫn.

## 15. Bài tập thực hành

### Bài tập 1: viết ba bộ lọc độc lập

Cho bộ lọc sách có `authorId`, `titlePattern`, `minimumPrice`. Viết statement tìm sách bằng `<where>` và các `<if>`, xác định trường nào là tùy chọn và trường nào phải được kiểm tra trước khi gọi Mapper.

### Bài tập 2: ba trạng thái boolean

Thiết kế `Boolean archived` với ý nghĩa null không lọc, true chỉ lấy đã lưu trữ, false chỉ lấy chưa lưu trữ. Viết test và SQL tương ứng, rồi chọn dữ liệu giúp phát hiện trường hợp false bị bỏ qua.

### Bài tập 3: chuỗi và số không cùng quy tắc

Giải thích vì sao kiểm tra `name != null and name != ''` có thể phù hợp cho chuỗi, nhưng không nên sao chép nguyên cách này sang một thuộc tính `Integer quantity`. Viết quy tắc cho `quantity = 0` hợp lệ.

### Bài tập 4: hợp đồng NULL

Bộ lọc có yêu cầu “không lọc danh mục”, “thuộc danh mục 5” và “chưa có danh mục”. Hãy đề xuất đầu vào phân biệt ba trường hợp và viết SQL phù hợp. Nêu cách chặn các lựa chọn mâu thuẫn.

### Bài tập 5: nhóm tìm theo SKU hoặc tên

Trong phạm vi tenant bắt buộc, tìm sản phẩm khớp SKU hoặc tên. Hãy viết dấu ngoặc đúng và dữ liệu có sản phẩm trùng tên ở tenant khác để xác nhận không làm rộng phạm vi.

## 16. Ghi nhớ

`<if>` quyết định một đoạn SQL có được thêm hay không dựa trên tham số Java. Nhiều `<if>` độc lập có thể cùng tham gia; `#{...}` liên kết giá trị cho những đoạn đã được chọn.

Hãy phân biệt null, rỗng, false, 0 và SQL NULL theo hợp đồng đầu vào. Giữ cấu trúc WHERE/AND/OR hợp lệ, không làm điều kiện bắt buộc trở thành tùy chọn và kiểm tra các nhánh bằng dữ liệu đủ khác biệt để phát hiện lọc sai.