# Lựa chọn một nhánh bằng choose, when và otherwise

Một chức năng tìm sản phẩm có thể cho phép nhập ID, SKU hoặc tiền tố tên. Nếu quy tắc là ưu tiên ID, sau đó SKU, rồi mới tên, ứng dụng cần chọn một chiến lược tìm kiếm thay vì ghép mọi điều kiện có dữ liệu vào cùng một câu SQL.

Trong chương **SQL động** của MYBATIS, bộ thẻ `choose`, `when`, `otherwise` biểu đạt lựa chọn đó ngay trong mapper XML. MyBatis đánh giá điều kiện trên tham số Java, tạo câu SQL và bind giá trị để thực thi qua JDBC; dữ liệu kết quả vẫn được ánh xạ về đối tượng theo hợp đồng của mapper.

Bài học sử dụng một truy vấn tìm kiếm có thứ tự ưu tiên, kết hợp các bộ lọc độc lập và chọn cách sắp xếp bằng những đoạn SQL cố định. Ví dụ SQL dùng PostgreSQL với `LIMIT`, `OFFSET` và kiểu `BOOLEAN`.

## 1. Quy tắc cốt lõi: nhánh đúng đầu tiên được chọn

Cấu trúc cơ bản:

```xml
<choose>
    <when test="criteria.id != null">
        AND product_id = #{criteria.id}
    </when>
    <when test="criteria.sku != null and criteria.sku != ''">
        AND sku = #{criteria.sku}
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

MyBatis xử lý các `when` theo thứ tự khai báo:

1. Đánh giá điều kiện của `when` đầu.
2. Nếu đúng, áp dụng nội dung nhánh đó và kết thúc lựa chọn trong `choose` này.
3. Nếu sai, xét nhánh kế tiếp.
4. Nếu không có `when` nào đúng, áp dụng `otherwise` nếu có.

```text
id có giá trị?
    có  → chọn điều kiện theo ID → kết thúc choose
    không
        sku có dữ liệu?
            có  → chọn điều kiện theo SKU → kết thúc choose
            không → chọn nhánh mặc định nếu có
```

Không có cơ chế rơi tiếp xuống nhánh sau như một `switch` thiếu `break`. Khi cả ID và SKU đều được truyền, nhánh ID thắng trong ví dụ này.

`otherwise` không có thuộc tính `test`. Một `choose` có thể không có `otherwise`, hoặc có một nhánh mặc định. Nên đặt nhánh mặc định sau các `when` để cấu trúc thể hiện đúng ý định.

## 2. choose khác nhiều if độc lập như thế nào?

Với hai `if`:

```xml
<if test="criteria.id != null">
    AND product_id = #{criteria.id}
</if>
<if test="criteria.sku != null and criteria.sku != ''">
    AND sku = #{criteria.sku}
</if>
```

nếu cả hai điều kiện đúng, SQL nhận cả hai bộ lọc:

```sql
AND product_id = ?
AND sku = ?
```

Với `choose`, chỉ một chiến lược tìm kiếm được chọn:

```sql
AND product_id = ?
```

Hai cách đều có thể đúng, tùy nghiệp vụ:

| Ý định | Cấu trúc phù hợp |
|---|---|
| Mọi điều kiện đã nhập đều thu hẹp kết quả | Nhiều `if` độc lập |
| Chỉ dùng một điều kiện theo thứ tự ưu tiên | `choose` với nhiều `when` |
| Chọn một cách tìm rồi áp dụng thêm hạn mức giá | `choose` kết hợp `if` bên ngoài |
| Chọn một trong nhiều cách sắp xếp | `choose` trả các đoạn ORDER BY phù hợp |

Không đổi nhiều `if` sang `choose` chỉ để XML ngắn hơn. Thay đổi này có thể làm một số điều kiện người dùng nhập không còn được áp dụng.

## 3. Điều kiện được đánh giá ở Java, trước khi SQL chạy

Biểu thức `test` là OGNL được MyBatis đánh giá trên ngữ cảnh tham số. Nó không phải một điều kiện SQL được cơ sở dữ liệu đánh giá cho từng hàng.

Ví dụ:

```xml
<when test="criteria.id != null">
```

hỏi liệu thuộc tính Java có giá trị hay không. Còn:

```sql
product_id = ?
```

là điều kiện mà cơ sở dữ liệu áp dụng khi truy vấn được thực thi.

Hai hệ quả quan trọng:

- `choose` chọn một đoạn SQL cho lần gọi mapper, không chọn riêng một nhánh cho từng hàng kết quả.
- Nếu cần tính một giá trị theo dữ liệu của từng hàng, có thể cần biểu thức SQL `CASE`, không phải thẻ XML `choose` thay thế trực tiếp.

Một `test` không tự tham chiếu các cột trong bảng chỉ vì tên chúng xuất hiện trong SQL. Các tên trong biểu thức phải thuộc ngữ cảnh tham số hoặc những đối tượng mà OGNL thực sự truy cập được.

## 4. Quy tắc tìm kiếm của ví dụ

Chức năng tìm sản phẩm được định nghĩa như sau:

1. Luôn giới hạn dữ liệu trong tenant do dịch vụ xác định.
2. Nếu có ID, tìm theo ID.
3. Nếu không có ID nhưng có SKU, tìm theo SKU.
4. Nếu không có hai giá trị trên nhưng có tiền tố tên, tìm theo tiền tố tên.
5. Nếu không có tiêu chí tìm, liệt kê sản phẩm đang bán.
6. Giá tối thiểu, nếu có, áp dụng thêm cho mọi chiến lược đã chọn.
7. Cách sắp xếp chỉ được chọn từ các đoạn SQL cố định.
8. Mọi kết quả đều được phân trang với thứ tự ổn định.

Đây là hợp đồng minh họa. Nó cố ý cho phép tìm theo ID hoặc SKU kể cả sản phẩm ngừng bán, còn mặc định chỉ liệt kê sản phẩm đang bán.

Nếu nghiệp vụ chỉ cho phép đọc sản phẩm đang bán trong mọi trường hợp, điều kiện `active = TRUE` cần được đặt bên ngoài `choose` như một điều kiện chung. Không thể suy ra yêu cầu đó chỉ từ sự có mặt của `otherwise`.

## 5. Schema và dữ liệu thực hành

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    UNIQUE (tenant_id, sku)
);

INSERT INTO product (
    product_id, tenant_id, sku, product_name, unit_price, active
)
VALUES
    (101, 1, 'SKU-A', 'Sổ tay', 45000.00, TRUE),
    (102, 1, 'SKU-B', 'Bút máy', 120000.00, FALSE),
    (103, 1, 'SKU-C', 'Sổ kế hoạch', 80000.00, TRUE),
    (201, 2, 'SKU-A', 'Sổ tenant khác', 60000.00, TRUE);
```

SKU chỉ duy nhất trong phạm vi tenant. Một câu tìm theo SKU vì vậy vẫn phải giữ điều kiện tenant, dù SKU là nhánh ưu tiên cao.

Điều kiện chung cần có mặt ở mọi nhánh không nên được sao chép một cách rời rạc vào từng `when`; đặt ngoài `choose` làm hợp đồng đó dễ nhìn hơn.

## 6. Đối tượng tiêu chí và kết quả Java

### 6.1. ProductSearch

```java
package example.products;

import java.math.BigDecimal;

public class ProductSearch {
    private Long id;
    private String sku;
    private String namePrefix;
    private BigDecimal minPrice;
    private String sortBy;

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

    public String getNamePrefix() {
        return namePrefix;
    }

    public void setNamePrefix(String namePrefix) {
        this.namePrefix = namePrefix;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public String getSortBy() {
        return sortBy;
    }

    public void setSortBy(String sortBy) {
        this.sortBy = sortBy;
    }
}
```

`Long id` biểu diễn tiêu chí tùy chọn bằng NULL. Không dùng primitive `long` với giá trị mặc định 0 rồi để mapper tự đoán đó là không nhập hay nhập ID bằng 0.

Getter của đối tượng tiêu chí nên trả dữ liệu ổn định. Không thực hiện truy vấn, thay đổi trạng thái hoặc sinh giá trị mới trong getter được OGNL đánh giá.

### 6.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private Boolean active;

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

## 7. Mapper hoàn chỉnh với hai choose độc lập

### 7.1. Interface

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("criteria") ProductSearch criteria,
        @Param("limit") int limit,
        @Param("offset") int offset
    );
}
```

Ví dụ yêu cầu `criteria` không NULL; dịch vụ tạo một đối tượng tiêu chí rỗng khi người gọi không nhập bộ lọc. `tenantId` được dịch vụ xác định theo phạm vi được phép, không chỉ lấy một giá trị tùy ý rồi coi đó là quyền truy cập hợp lệ.

### 7.2. XML mapper

```xml
<mapper namespace="example.products.ProductMapper">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="sku" column="sku"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
        <result property="active" column="active"/>
    </resultMap>

    <select id="search" resultMap="productViewMap">
        SELECT product_id, sku, product_name, unit_price, active
        FROM product
        <where>
            tenant_id = #{tenantId}

            <choose>
                <when test="criteria.id != null">
                    AND product_id = #{criteria.id}
                </when>
                <when test="criteria.sku != null and criteria.sku != ''">
                    AND sku = #{criteria.sku}
                </when>
                <when test="criteria.namePrefix != null and criteria.namePrefix != ''">
                    AND product_name LIKE CONCAT(#{criteria.namePrefix}, '%')
                </when>
                <otherwise>
                    AND active = TRUE
                </otherwise>
            </choose>

            <if test="criteria.minPrice != null">
                AND unit_price &gt;= #{criteria.minPrice}
            </if>
        </where>

        ORDER BY
        <choose>
            <when test="criteria.sortBy == 'PRICE_ASC'">
                unit_price ASC, product_id ASC
            </when>
            <when test="criteria.sortBy == 'PRICE_DESC'">
                unit_price DESC, product_id ASC
            </when>
            <when test="criteria.sortBy == 'NAME_ASC'">
                product_name ASC, product_id ASC
            </when>
            <otherwise>
                product_id DESC
            </otherwise>
        </choose>

        LIMIT #{limit} OFFSET #{offset}
    </select>
</mapper>
```

Hai `choose` có hai nhiệm vụ riêng:

- Một cái chọn chiến lược tìm kiếm.
- Một cái chọn đoạn sắp xếp.

Việc nhánh ID được chọn không ngăn `choose` sắp xếp hoạt động. Quy tắc “chỉ chọn một nhánh” áp dụng trong từng `choose`, không phải toàn bộ statement.

Giá tối thiểu là `if` bên ngoài, nên vẫn được áp dụng bất kể nhánh tìm kiếm nào thắng. Các điều kiện này được kết hợp bằng AND theo SQL đã viết.

## 8. Xem SQL tạo ra cho các tổ hợp đầu vào

Giả sử `tenantId = 1`, limit bằng 20 và offset bằng 0.

### 8.1. Cả ID và SKU đều có giá trị

```text
id = 101
sku = SKU-B
namePrefix = null
minPrice = null
sortBy = null
```

Dạng SQL chuẩn hóa tương đương:

```sql
SELECT product_id, sku, product_name, unit_price, active
FROM product
WHERE tenant_id = ?
  AND product_id = ?
ORDER BY product_id DESC
LIMIT ? OFFSET ?;
```

Tham số theo thứ tự là `1`, `101`, `20`, `0`. Điều kiện `sku = ?` không có trong SQL vì nhánh ID đã thắng.

Theo hợp đồng, dữ liệu trả về là sản phẩm `101`, không phải tìm đồng thời ID 101 và SKU-B.

### 8.2. Chỉ có SKU

```text
id = null
sku = SKU-B
```

SQL dùng:

```sql
WHERE tenant_id = ?
  AND sku = ?
```

Sản phẩm `102` có thể được trả dù `active = FALSE`, vì quy tắc ví dụ cho phép tìm định danh của sản phẩm ngừng bán. `otherwise` không phải điều kiện được ghép thêm cho mọi nhánh.

### 8.3. Có tiền tố tên và giá tối thiểu

```text
id = null
sku = null
namePrefix = Sổ
minPrice = 50000.00
sortBy = PRICE_ASC
```

SQL dùng:

```sql
WHERE tenant_id = ?
  AND product_name LIKE CONCAT(?, '%')
  AND unit_price >= ?
ORDER BY unit_price ASC, product_id ASC
```

Giá tối thiểu vẫn áp dụng sau khi chiến lược tiền tố tên được chọn. Với dữ liệu mẫu, sản phẩm `103` thỏa điều kiện, còn `101` thấp hơn giá tối thiểu.

### 8.4. Không có tiêu chí tìm kiếm

Khi ID, SKU và tiền tố tên đều không có dữ liệu, nhánh mặc định tạo:

```sql
WHERE tenant_id = ?
  AND active = TRUE
```

Đây là danh sách mặc định đã được định nghĩa, không phải một hành vi tự suy ra từ việc thiếu tham số.

## 9. otherwise không chạy khi truy vấn không tìm thấy hàng

Đây là điểm dễ nhầm nhất của chọn nhánh.

Giả sử:

```text
id = 9999
sku = SKU-A
```

`id != null` đúng nên MyBatis chọn truy vấn theo ID. Nếu cơ sở dữ liệu không có ID 9999, kết quả là danh sách rỗng. MyBatis không quay lại thử SKU-A và cũng không chạy nhánh active mặc định.

```text
choose dựa trên tham số
    → tạo một câu SQL
    → thực thi câu SQL
    → nhận kết quả, có thể không có hàng
```

Nếu nghiệp vụ thật sự yêu cầu “tìm ID, không thấy mới tìm SKU”, đó là một quy trình phụ thuộc kết quả đọc. Có thể cần các bước trong tầng dịch vụ và ranh giới giao dịch phù hợp; nó không phải ý nghĩa của `choose` đang xét.

Tương tự, một ID hợp lệ về kiểu nhưng không thuộc tenant hiện tại không làm MyBatis tự bỏ điều kiện tenant hoặc chuyển sang nhánh khác. Những điều kiện chung vẫn được giữ trong câu SQL đã chọn.

## 10. where sửa hình thức mệnh đề, không sửa ý nghĩa lựa chọn

`choose` chỉ áp dụng nội dung nhánh. Nó không tự thêm WHERE, không tự chèn AND giữa các đoạn SQL và không tự đặt ngoặc cho biểu thức OR.

Phần tử `where` hỗ trợ tạo từ khóa WHERE khi có nội dung và xử lý AND/OR dư ở đầu theo cơ chế của nó. Ví dụ có điều kiện tenant cố định nên mệnh đề WHERE luôn có một nội dung rõ ràng.

Nếu nhánh có OR, cần tự nhóm theo ý nghĩa mong muốn:

```xml
<when test="criteria.namePrefix != null and criteria.namePrefix != ''">
    AND (
        product_name LIKE CONCAT(#{criteria.namePrefix}, '%')
        OR sku LIKE CONCAT(#{criteria.namePrefix}, '%')
    )
</when>
```

Không có ngoặc, ưu tiên toán tử SQL có thể làm một nhánh OR vượt ra ngoài những điều kiện AND mà người viết muốn áp dụng chung.

Nếu bỏ `otherwise` và không có `when` nào đúng, choose không bổ sung SQL. Khi không còn điều kiện cố định khác, một `<where>` có thể không tạo WHERE. Hành vi đó phải phù hợp hợp đồng truy vấn; nó không tự trở thành lỗi validation.

## 11. Nhánh đã khớp không cần tạo ra một bộ lọc hữu ích

Xét cấu hình khó đọc:

```xml
<choose>
    <when test="criteria.id != null">
        <if test="criteria.id &gt; 0">
            AND product_id = #{criteria.id}
        </if>
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

Nếu `id = 0`, điều kiện của `when` vẫn đúng. `if` bên trong không tạo bộ lọc, nhưng MyBatis không vì thế chuyển sang `otherwise`.

Nhánh được chọn theo điều kiện `test` của `when`, không dựa trên việc đoạn SQL bên trong có chọn được hàng hoặc có tạo ra điều kiện mà người viết cho là đủ hay không.

Có hai cách làm rõ tùy hợp đồng:

- Đầu vào ID không hợp lệ bị dịch vụ từ chối trước khi gọi mapper.
- Điều kiện chọn nhánh mô tả đầy đủ điều kiện áp dụng, nếu nghiệp vụ thực sự muốn bỏ qua ID không hợp lệ.

Không dùng cấu trúc lồng nhiều `if` để che một chính sách đầu vào chưa được quyết định.

## 12. Chuẩn hóa đầu vào và viết OGNL đúng ngữ cảnh

### 12.1. Chuỗi trắng khác chuỗi rỗng

Điều kiện:

```xml
criteria.sku != null and criteria.sku != ''
```

không loại chuỗi chỉ chứa khoảng trắng. Dịch vụ có thể chuẩn hóa trước:

```java
private static String normalizeTerm(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.trim();
    return normalized.isEmpty() ? null : normalized;
}
```

Rồi áp dụng cho SKU và tiền tố tên theo quy tắc nghiệp vụ. Không tùy tiện thay đổi khoảng trắng có ý nghĩa trong một loại mã nếu nghiệp vụ không cho phép.

Ví dụ LIKE đang dùng ký hiệu `%` và `_` theo ngữ nghĩa của mẫu SQL. Nếu yêu cầu “tiền tố văn bản nguyên nghĩa” kể cả khi người dùng nhập các ký hiệu đó, cần một quy tắc escape tương ứng; `#{...}` bảo đảm binding giá trị nhưng không tự vô hiệu hóa ký tự đại diện của LIKE.

### 12.2. Tên tham số theo @Param

Mapper đặt tên đối tượng là `criteria`, vì vậy dùng `criteria.id`, `criteria.sku`. Nếu interface đổi thành `@Param("filter")`, các biểu thức OGNL và placeholder tương ứng cần dùng `filter`.

Không sửa riêng `#{...}` mà quên `test`, hoặc ngược lại. Hai phía cùng truy cập dữ liệu tham số của một lời gọi mapper.

### 12.3. Guard trước khi truy cập đối tượng nullable

Ví dụ chính quy định `criteria` không NULL. Nếu một mapper khác cho phép nó NULL, điều kiện cần bảo vệ đối tượng trước khi đọc thuộc tính, chẳng hạn:

```xml
<when test="criteria != null and criteria.id != null">
    AND product_id = #{criteria.id}
</when>
```

Từng nhánh và các `if` bên ngoài cũng phải tuân theo hợp đồng nullable đã chọn. Chỉ guard một `when` không bảo vệ mọi biểu thức khác.

### 12.4. Chuỗi một ký tự và ký tự đặc biệt XML

Với mã một ký tự, cần chú ý OGNL có thể phân biệt literal ký tự và chuỗi. Có thể viết biểu thức dùng chuỗi rõ ràng:

```xml
<when test='"A".equals(criteria.sortBy)'>
    product_name ASC, product_id ASC
</when>
```

Các ký hiệu XML cần được biểu diễn hợp lệ. Ví dụ `&lt;` cho `<`; có thể dùng `and` thay vì viết trực tiếp `&&` trong thuộc tính mà quên escape.

Giữ kiểu dữ liệu đúng trong điều kiện: ID số so với NULL hoặc giá trị số, không so ID với chuỗi rỗng để xác định đã nhập hay chưa.

## 13. Chọn ORDER BY bằng những đoạn SQL cố định

Tên cột và từ khóa sắp xếp không phải giá trị thông thường có thể bind bằng một dấu hỏi JDBC. Viết:

```sql
ORDER BY ?
```

không có nghĩa driver sẽ thay giá trị thành một tên cột để sắp xếp theo ý định.

Trong ví dụ, `sortBy` chỉ được dùng để chọn một đoạn SQL có sẵn:

```text
PRICE_ASC  → unit_price ASC, product_id ASC
PRICE_DESC → unit_price DESC, product_id ASC
NAME_ASC   → product_name ASC, product_id ASC
khác       → product_id DESC
```

Không cần chèn trực tiếp dữ liệu người gọi vào cú pháp bằng `${...}`. Giá trị tìm kiếm và phân trang vẫn được bind bằng `#{...}`.

Nhánh mặc định của sortBy là một chính sách API: mã không được nhận diện sẽ dùng thứ tự mặc định. Nếu ứng dụng muốn từ chối mã sai, dịch vụ phải kiểm tra và báo lỗi trước mapper; otherwise tự nó không phải một cơ chế báo đầu vào không hợp lệ.

Cột `product_id` bổ sung thứ tự khi giá hoặc tên bằng nhau, giúp phân trang có quy tắc rõ hơn. Choose không tự tạo tiêu chí phân xử khi các giá trị sắp xếp chính trùng nhau.

## 14. Gọi mapper với hợp đồng đầu vào rõ ràng

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper:

```java
ProductSearch criteria = new ProductSearch();
criteria.setId(null);
criteria.setSku(normalizeTerm("  SKU-B  "));
criteria.setNamePrefix(null);
criteria.setMinPrice(null);
criteria.setSortBy("PRICE_ASC");

int limit = 20;
int offset = 0;
if (limit < 1 || limit > 100 || offset < 0) {
    throw new IllegalArgumentException("Phân trang không hợp lệ");
}

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products =
        mapper.search(1L, criteria, limit, offset);

    for (ProductView product : products) {
        System.out.println(product.getId() + ": " + product.getName());
    }
}
```

Hàm `normalizeTerm` ở phần trước nằm trong cùng lớp dịch vụ hoặc lớp tiện ích phù hợp khi ghép ví dụ. Phạm vi tenant `1L` là dữ liệu thực hành; trong ứng dụng nó cần đến từ ngữ cảnh truy cập được dịch vụ xác định.

Mức giới hạn trang `100` là lựa chọn minh họa, không phải cấu hình mặc định của MyBatis. Validation, lựa chọn nhánh và mapping kết quả là ba trách nhiệm riêng.

## 15. Ma trận tình huống để quan sát hành vi

| Đầu vào đáng chú ý | Nhánh tìm kiếm | Điều cần quan sát |
|---|---|---|
| Có ID và SKU | ID | SKU không được thêm như điều kiện thứ hai |
| ID không tồn tại, có SKU hợp lệ | ID | Không tự thử lại theo SKU |
| Không ID, có SKU | SKU | Điều kiện tenant vẫn có mặt |
| Chỉ có tiền tố tên | Tên | SQL LIKE được tạo với giá trị bind |
| Không có tiêu chí tìm | Mặc định | Chỉ sản phẩm active theo hợp đồng ví dụ |
| Có ID và minPrice | ID cộng bộ lọc giá | If độc lập vẫn áp dụng |
| Chuỗi SKU chỉ chứa khoảng trắng | Theo dữ liệu đã chuẩn hóa | Không nhầm với chuỗi rỗng trước chuẩn hóa |
| sortBy không được nhận diện | Thứ tự mặc định | Hành vi khác với việc từ chối đầu vào |
| Hai giá sản phẩm bằng nhau | Nhánh sort tương ứng | ID tạo thứ tự phân xử |
| Khi bỏ otherwise và không when nào đúng | Không thêm điều kiện từ choose | Những điều kiện chung còn lại quyết định phạm vi |

Khi xem SQL được tạo, cần đối chiếu cả đoạn văn bản, thứ tự tham số và kết quả nghiệp vụ. Một câu SQL hợp lệ nhưng chọn sai nhánh vẫn là sai hợp đồng tìm kiếm.

Không chỉ kiểm tra từng `when` khi nó là điều kiện đúng duy nhất. Những tổ hợp nhiều điều kiện cùng đúng mới chứng minh thứ tự ưu tiên hoạt động như mong muốn.

## 16. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xem xét |
|---|---|
| Nhiều tiêu chí được nhập nhưng chỉ một tiêu chí có hiệu lực | Choose đang thực hiện đúng lựa chọn một nhánh; cần xác nhận nghiệp vụ có muốn dùng if độc lập không |
| Nhánh cụ thể không bao giờ chạy | Một when tổng quát phía trước luôn đúng trước đó |
| Không có kết quả nhưng otherwise không chạy | Nhầm điều kiện tham số với kết quả truy vấn |
| Thiếu điều kiện sau một when đúng | Nội dung bên trong có thể rỗng hoặc bị if lồng loại bỏ |
| Không tìm thấy thuộc tính trong test | Tên @Param hoặc đường dẫn thuộc tính không khớp |
| Có AND thừa hoặc SQL sai mệnh đề | Choose không tự quản lý WHERE, dấu nối hay dấu phẩy |
| Nhánh OR làm phạm vi dữ liệu rộng ngoài dự kiến | Thiếu ngoặc nhóm với các điều kiện chung |
| Chọn đúng nhánh nhưng tên thuộc tính kết quả NULL | ResultMap hoặc nhãn cột bị sai, là vấn đề ánh xạ kết quả riêng |
| Sort không theo cột mong muốn | Đã bind tên cột như một giá trị hoặc chưa chọn đoạn SQL cố định |
| Sản phẩm inactive xuất hiện khi tìm ID | Điều kiện active chỉ ở otherwise, cần xem lại hợp đồng chung |

Thứ tự các `when` là một phần của quy tắc nghiệp vụ. Việc đổi chỗ hai nhánh có thể thay đổi SQL và dữ liệu trả về dù không sửa nội dung của bất kỳ điều kiện riêng lẻ nào.

## 17. Bài tập thực hành

Với schema và mapper của bài:

1. Gửi đồng thời ID 101 và SKU-B; xác định SQL có những placeholder nào và vì sao sản phẩm 101 được chọn.
2. Đổi ID thành một số không tồn tại trong khi giữ SKU-A; giải thích tại sao kết quả rỗng không kích hoạt nhánh SKU.
3. Tìm SKU-A ở tenant 1 rồi tenant 2; xác nhận bộ lọc chung không phụ thuộc nhánh tìm kiếm.
4. Tìm theo tiền tố Sổ với minPrice 50000; đối chiếu vai trò của choose và if độc lập.
5. Bỏ toàn bộ tiêu chí tìm để quan sát nhánh mặc định, sau đó thiết kế biến thể mà active phải có hiệu lực ở mọi nhánh.
6. Chọn từng mã sắp xếp và một mã không được nhận diện; đối chiếu chính sách mặc định với phương án validation từ chối đầu vào.
7. Phân tích cấu hình when có if lồng tạo nội dung rỗng; đề xuất hợp đồng validation hoặc điều kiện chọn nhánh rõ hơn.
8. Thay choose tìm kiếm bằng các if độc lập trong một lượt thực hành riêng và so sánh hành vi khi nhiều tiêu chí cùng có dữ liệu.

Một choose rõ ràng cần có thứ tự ưu tiên có chủ đích, các nhánh tạo SQL đúng vị trí và hành vi mặc định được định nghĩa. Khi kết hợp với binding tham số, bộ lọc chung và resultMap nhất quán, mapper có thể biểu đạt nhiều chiến lược truy vấn mà vẫn giữ hợp đồng dữ liệu dễ kiểm soát.