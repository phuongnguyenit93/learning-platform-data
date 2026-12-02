# Thiết kế Mapper interface theo nhu cầu truy cập dữ liệu

## 1. Mapper là hợp đồng truy cập dữ liệu

Trong module MYBATIS, lập trình viên chủ động viết SQL, còn MyBatis hỗ trợ ràng buộc tham số, thực thi và ánh xạ kết quả về đối tượng Java. Mapper interface là nơi công bố hợp đồng Java của những thao tác đó: cần đầu vào gì, trả về hình dạng dữ liệu nào và kết quả mang ý nghĩa gì với bên gọi.

Một interface chỉ có các phương thức `insert`, `select`, `update`, `delete` chưa chắc đáp ứng tốt ứng dụng. Màn hình danh sách cần vài cột và giới hạn số dòng; chức năng điều chỉnh giá cần phát hiện phiên bản cũ; giảm tồn kho cần cập nhật nguyên tử theo điều kiện. Thiết kế Mapper nên bắt đầu từ nhu cầu truy cập dữ liệu cụ thể của những tình huống này.

Bài học thuộc chương **Mapper**, tập trung vào thiết kế interface và quan hệ với SQL, tham số, result map, session và giao dịch. Các chủ đề cache, batch, TypeHandler, Spring Boot và kiểm thử được nhắc đến khi chúng ảnh hưởng trực tiếp đến hợp đồng phương thức.

Sau bài học, bạn có thể:

- Chọn phạm vi và tên phương thức Mapper rõ ràng.
- Thiết kế tham số đơn, nhiều tham số hoặc đối tượng điều kiện.
- Chọn kiểu trả về theo số dòng và mục đích sử dụng.
- Thiết kế cập nhật có điều kiện và diễn giải số dòng tác động.
- Giữ ranh giới giữa SQL của Mapper và điều phối nghiệp vụ/giao dịch của service.

## 2. Bắt đầu từ tình huống sử dụng

Giả sử ứng dụng bán hàng có các nhu cầu:

| Nhu cầu | Dữ liệu/thao tác cần thiết | Hợp đồng Mapper phù hợp |
| --- | --- | --- |
| Hiển thị danh sách sản phẩm | ID, tên, giá; có bộ lọc và giới hạn | `search(criteria)` trả danh sách projection |
| Hiển thị một tóm tắt sản phẩm | Tối đa một dòng theo khóa | `findSummaryById(productId)` |
| Kiểm tra SKU tồn tại | Chỉ cần thông tin có/không | `existsBySku(sku)` |
| Đếm số kết quả theo bộ lọc | Một giá trị tổng hợp | `countMatches(criteria)` |
| Điều chỉnh giá khi dữ liệu chưa bị người khác đổi | Cập nhật theo ID và phiên bản | `updatePriceIfVersionMatches(...)` trả số dòng tác động |
| Giảm lượng khả dụng khi đủ hàng | Cập nhật nguyên tử với điều kiện tồn kho | `decreaseAvailableIfEnough(...)` trả số dòng tác động |

Các phương thức này mô tả nhu cầu của tầng ứng dụng tốt hơn một phương thức tổng quát nhận tên bảng, danh sách cột và chuỗi điều kiện SQL.

Không truyền một chuỗi `whereClause` tùy ý từ controller vào Mapper rồi nối bằng `${whereClause}`. Cách đó làm mất hợp đồng kiểu dữ liệu và có nguy cơ chèn SQL. Với điều kiện tùy chọn, dùng đối tượng điều kiện và SQL động có cấu trúc.

### Một trình tự thiết kế thực tế

1. Xác định bên gọi cần dữ liệu hay cần thay đổi trạng thái nào.
2. Xác định số dòng tối đa, dữ liệu không tồn tại được biểu diễn thế nào và phạm vi truy cập.
3. Xác định tham số và hình dạng kết quả.
4. Viết chữ ký phương thức có ý nghĩa rõ ràng.
5. Viết SQL và ánh xạ đáp ứng đúng chữ ký đó.
6. Kiểm tra cả hành vi thành công, không có dữ liệu và xung đột cập nhật.

Không nhất thiết dùng một kiểu dữ liệu khổng lồ cho mọi bước chỉ vì các thao tác cùng liên quan một bảng.

## 3. Chọn phạm vi của Mapper

### 3.1. Theo nhóm dữ liệu và nhu cầu truy cập

Một cách chia nhỏ là:

```text
ProductQueryMapper
  → Truy vấn danh sách, chi tiết, thống kê phục vụ sản phẩm

ProductCommandMapper
  → Cập nhật thuộc tính sản phẩm có điều kiện rõ ràng

InventoryMapper
  → Đọc và thay đổi số lượng khả dụng
```

Đây là một lựa chọn, không phải yêu cầu mọi dự án phải tách đọc/ghi. Với chức năng nhỏ, một `ProductMapper` gọn có thể dễ quản lý hơn nhiều interface rất ít phương thức.

Cần tách khi phạm vi đã khó hiểu, nhóm truy vấn có mục đích khác nhau hoặc có những chính sách cấu hình cần kiểm soát riêng. Tránh một `CommonMapper` chứa SQL cho mọi bảng và cũng tránh tách mỗi câu lệnh thành một interface không có lý do.

### 3.2. Mapper không bắt buộc tương ứng một bảng

Một truy vấn báo cáo có thể join nhiều bảng và trả một DTO phục vụ màn hình. Nó vẫn là một thao tác truy cập dữ liệu hợp lệ. Không cần gọi liên tiếp nhiều Mapper chỉ để tái tạo thủ công một join rõ ràng bằng SQL.

Ngược lại, không dồn toàn bộ quy trình nghiệp vụ vào một Mapper chỉ vì quy trình dùng nhiều bảng. Các quyết định như có được đặt hàng, cách tính giá hay khi nào gửi thông báo thường thuộc tầng ứng dụng/nghiệp vụ.

```mermaid
flowchart TD
    A[Controller hoặc tác vụ nền] --> B[Service: kiểm tra và điều phối nghiệp vụ]
    B --> C[Mapper: hợp đồng truy cập dữ liệu]
    C --> D[SQL và ánh xạ tham số/kết quả]
    D --> E[Database]
    B --> F[Ranh giới giao dịch cho đơn vị công việc]
```

## 4. Đặt tên phương thức theo hành vi

Những tên như `findSummaryById`, `countMatches`, `existsBySku`, `decreaseAvailableIfEnough` cho biết điều kiện và dạng kết quả. Tên `process`, `handleData`, `query1` không giúp bên gọi hiểu hợp đồng.

Nếu phương thức trả một danh sách đã giới hạn hoặc có thứ tự, làm rõ điều đó trong tên, đối tượng điều kiện hoặc tài liệu phương thức. Không gọi một phương thức là `findAll` khi nó âm thầm chỉ trả một trang mà bên gọi không biết.

Trong Mapper thông thường, namespace kết hợp với tên phương thức tạo ID câu lệnh. Ví dụ:

```text
example.shop.product.ProductQueryMapper.findSummaryById
```

Vì chữ ký kiểu tham số không trở thành một phần của ID, tránh overload:

```java
// Không dùng thiết kế này để kỳ vọng XML phân biệt hai statement.
ProductSummary find(long id);
ProductSummary find(String sku);
```

Thay bằng các tên có nghĩa khác nhau:

```java
ProductSummary findById(long id);
ProductSummary findBySku(String sku);
```

Generic interface như `BaseMapper<T>` cũng không tự sinh SQL trong MyBatis core. Muốn tái sử dụng cần có metadata câu lệnh hoặc cơ chế bổ sung thực sự; chỉ khai báo interface generic không tạo ra `insert` và `select` tương ứng.

## 5. Thiết kế tham số

### 5.1. Tham số đơn

Với một khóa đơn giản, có thể dùng:

```java
ProductSummary findSummaryById(@Param("productId") long productId);
```

Trong XML:

```xml
WHERE id = #{productId,jdbcType=BIGINT}
```

`@Param` thuộc `org.apache.ibatis.annotations.Param`. Tên tường minh giúp XML không phụ thuộc việc trình biên dịch có giữ tên tham số Java hay không.

### 5.2. Nhiều tham số độc lập

```java
int updatePriceIfVersionMatches(
        @Param("productId") long productId,
        @Param("expectedVersion") long expectedVersion,
        @Param("unitPrice") BigDecimal unitPrice);
```

Tên tham số là một phần hợp đồng với XML. Tránh dựa vào những tên như `param1`, `param2` khi tên nghiệp vụ có thể được khai báo rõ.

Thay đổi `@Param("unitPrice")` thành tên khác mà không đổi XML là thay đổi không đồng bộ. Java có thể vẫn biên dịch, nhưng binding tham số sẽ lỗi khi chạy.

### 5.3. Đối tượng điều kiện

Khi có nhiều bộ lọc và chúng tạo một khái niệm chung, dùng một đối tượng:

```java
List<ProductSummary> search(ProductSearchCriteria criteria);
```

Với một JavaBean đơn không được bọc bằng `@Param`, XML có thể dùng trực tiếp `#{minPrice}` hoặc `<if test="active != null">`.

Nếu đổi chữ ký thành:

```java
List<ProductSummary> search(@Param("criteria") ProductSearchCriteria criteria);
```

thì XML cần truy cập qua `criteria`, chẳng hạn `#{criteria.minPrice}`. Không xem việc thêm `@Param` chỉ là thay đổi trang trí không ảnh hưởng cấu trúc đầu vào.

### 5.4. Map và đối tượng có kiểu

`Map<String, Object>` linh hoạt nhưng đẩy tên khóa, kiểu giá trị và lỗi chính tả sang runtime. DTO điều kiện giúp IDE và người đọc thấy được hợp đồng.

Map vẫn hữu ích cho báo cáo thực sự động hoặc một lớp hạ tầng có hợp đồng riêng. Không dùng map cho mọi truy vấn chỉ để tránh định nghĩa vài thuộc tính rõ ràng.

### 5.5. Phân biệt không lọc với giá trị false hoặc zero

Nếu `null` nghĩa là bỏ qua điều kiện, chọn wrapper phù hợp:

```java
private Boolean active;
private BigDecimal minPrice;
```

Với `Boolean`, ba trạng thái `null`, `true`, `false` có thể lần lượt mang nghĩa không lọc, chỉ đang hoạt động, chỉ ngừng hoạt động. Dùng primitive `boolean` sẽ không biểu diễn được trạng thái không lọc theo cách này.

Với danh sách ID, phải quy định danh sách rỗng nghĩa là không có kết quả hay bỏ qua điều kiện. Không để một `<if>` vô tình biến tập ID rỗng thành truy vấn toàn bảng.

## 6. Chọn kiểu trả về

| Nhu cầu | Kiểu thường dùng | Ý nghĩa cần làm rõ |
| --- | --- | --- |
| Một dòng hoặc không có | DTO/đối tượng đơn | Thường trả `null` nếu không có; nhiều hơn một dòng là lỗi cho đường chọn một |
| Không có hoặc có một dòng, thể hiện rõ vắng mặt | `Optional<T>` khi dùng hỗ trợ tương ứng của MyBatis | Không biến nhiều dòng thành kết quả hợp lệ |
| Nhiều dòng | `List<T>` | Kết quả rỗng thường là danh sách rỗng |
| Tổng số | `long` | Phù hợp với kết quả đếm lớn hơn miền `int` |
| Có/không | `boolean` | SQL nên trả giá trị biểu diễn sự tồn tại, không tải toàn bộ đối tượng |
| Thay đổi dữ liệu | `int` | Số dòng tác động trong chế độ thực thi thông thường |
| Dữ liệu rất lớn | `Cursor<T>` trong thiết kế phù hợp | Cần quản lý tài nguyên và session trong suốt quá trình đọc |

`List<ProductSummary>` ở Java thường đi với `resultType="...ProductSummary"` hoặc result map của từng phần tử. Không dùng `resultType="list"` chỉ vì phương thức trả danh sách.

Không chọn `Map<String, Object>` cho một dòng có cấu trúc ổn định nếu DTO giúp hợp đồng rõ hơn. Một phương thức trả `Map` cũng không mặc nhiên tạo bản đồ nhiều dòng theo ID; nếu cần kết quả được đánh khóa, phải thiết kế với cơ chế như `@MapKey` và quy tắc khóa duy nhất phù hợp.

Nếu truy vấn một dòng theo SKU, database nên có ràng buộc duy nhất khi nghiệp vụ yêu cầu SKU duy nhất. Không dùng `LIMIT 1` để âm thầm che việc dữ liệu trùng mà đáng lẽ phải được phát hiện.

## 7. Projection thay vì tải mọi cột

Danh sách sản phẩm chỉ cần ID, tên và giá thì có thể trả `ProductSummary`, thay vì đối tượng chứa mô tả dài, dữ liệu quản trị và mọi thuộc tính liên quan.

Projection rõ ràng mang lại ba lợi ích:

- SQL chỉ chọn cột cần cho tình huống sử dụng.
- Result map thể hiện đúng dữ liệu được trả về.
- Bên gọi không nhầm một đối tượng chỉ được nạp một phần với đối tượng đầy đủ.

Không gọi kiểu là `Product` rồi dùng nó cho cả bản đầy đủ và bản chỉ có ID/tên mà không phân biệt. Một thuộc tính `null` khi đó khó biết là database thực sự `NULL` hay truy vấn không chọn cột đó.

Đối với dữ liệu tiền tệ, `BigDecimal` thường phù hợp hơn `double` khi cần biểu diễn số thập phân chính xác. Nếu dùng kiểu nghiệp vụ riêng như `Money`, việc chọn DTO chưa đủ; cần cấu hình chuyển đổi như TypeHandler hoặc ánh xạ phù hợp.

## 8. Ví dụ thiết kế nhóm Mapper sản phẩm

Ví dụ dưới đây dùng PostgreSQL, SQL `LIMIT/OFFSET` và ba Mapper. Các đoạn mã mô tả hợp đồng cùng ánh xạ; để thực thi trong ứng dụng riêng, cần MyBatis, JDBC driver, DataSource và factory được cấu hình phù hợp.

### 8.1. Schema minh họa

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

INSERT INTO product (id, sku, name, unit_price, active)
VALUES
    (1, 'KB-001', 'Bàn phím', 450000.00, TRUE),
    (2, 'MS-001', 'Chuột', 200000.00, TRUE);

INSERT INTO inventory (product_id, available_qty)
VALUES (1, 10), (2, 5);
```

### 8.2. Projection kết quả

```java
package example.shop.product;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal unitPrice;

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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Kiểu này chỉ phục vụ thông tin tóm tắt, không chứa toàn bộ trạng thái để cập nhật sản phẩm.

### 8.3. Đối tượng điều kiện

```java
package example.shop.product;

import java.math.BigDecimal;

public class ProductSearchCriteria {
    private Boolean active;
    private BigDecimal minPrice;
    private int offset;
    private int limit = 20;

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public int getOffset() {
        return offset;
    }

    public void setOffset(int offset) {
        this.offset = offset;
    }

    public int getLimit() {
        return limit;
    }

    public void setLimit(int limit) {
        this.limit = limit;
    }
}
```

Hợp đồng của `search` yêu cầu criteria không `null`, offset không âm, limit dương và không vượt mức ứng dụng cho phép. Việc kiểm tra đặt ở tầng tiếp nhận yêu cầu hoặc service trước khi gọi Mapper.

### 8.4. Mapper truy vấn

```java
package example.shop.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    ProductSummary findSummaryById(@Param("productId") long productId);

    List<ProductSummary> search(ProductSearchCriteria criteria);

    long countMatches(ProductSearchCriteria criteria);

    boolean existsBySku(@Param("sku") String sku);
}
```

`search` và `countMatches` dùng cùng bộ lọc, nhưng count không áp dụng limit/offset. Nếu ứng dụng luôn nhầm những thuộc tính này, có thể tách đối tượng bộ lọc khỏi yêu cầu phân trang. Với ví dụ nhỏ, quy định rõ ý nghĩa của từng phương thức là đủ.

Mapper XML, đặt tại `mapper/ProductQueryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductQueryMapper">
  <resultMap id="productSummaryMap"
             type="example.shop.product.ProductSummary">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
    <result property="unitPrice" column="unit_price"/>
  </resultMap>

  <sql id="criteriaConditions">
    <if test="active != null">
      AND active = #{active,jdbcType=BOOLEAN}
    </if>
    <if test="minPrice != null">
      AND unit_price &gt;= #{minPrice,jdbcType=DECIMAL}
    </if>
  </sql>

  <select id="findSummaryById" resultMap="productSummaryMap">
    SELECT id, name, unit_price
    FROM product
    WHERE id = #{productId,jdbcType=BIGINT}
  </select>

  <select id="search" resultMap="productSummaryMap">
    SELECT id, name, unit_price
    FROM product
    <where>
      <include refid="criteriaConditions"/>
    </where>
    ORDER BY id
    LIMIT #{limit,jdbcType=INTEGER}
    OFFSET #{offset,jdbcType=INTEGER}
  </select>

  <select id="countMatches" resultType="long">
    SELECT COUNT(*)
    FROM product
    <where>
      <include refid="criteriaConditions"/>
    </where>
  </select>

  <select id="existsBySku" resultType="boolean">
    SELECT EXISTS (
      SELECT 1 FROM product WHERE sku = #{sku,jdbcType=VARCHAR}
    )
  </select>
</mapper>
```

Fragment dùng chung giúp search và count giữ cùng điều kiện. Nó không phải cơ chế tự bảo đảm đồng bộ nếu sau này một phương thức được sửa thêm điều kiện bên ngoài fragment.

`existsBySku` hữu ích cho phản hồi sớm, nhưng không thay thế ràng buộc `UNIQUE`. Hai giao dịch vẫn có thể cùng kiểm tra chưa tồn tại rồi cùng thử insert; database phải giữ tính duy nhất.

### 8.5. Mapper cập nhật giá với optimistic locking

```java
package example.shop.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductCommandMapper {
    int updatePriceIfVersionMatches(
            @Param("productId") long productId,
            @Param("expectedVersion") long expectedVersion,
            @Param("unitPrice") BigDecimal unitPrice);
}
```

XML ở `mapper/ProductCommandMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.ProductCommandMapper">
  <update id="updatePriceIfVersionMatches">
    UPDATE product
    SET unit_price = #{unitPrice,jdbcType=DECIMAL},
        version = version + 1
    WHERE id = #{productId,jdbcType=BIGINT}
      AND version = #{expectedVersion,jdbcType=BIGINT}
  </update>
</mapper>
```

Trong chế độ cập nhật trả số dòng thông thường:

- `1`: có dòng khớp ID và phiên bản, cập nhật đã tác động đến dòng đó trong giao dịch hiện tại.
- `0`: không có dòng khớp cả hai điều kiện; có thể sản phẩm không tồn tại hoặc phiên bản đã thay đổi.

Không chỉ từ `0` mà kết luận chắc chắn “người khác đã sửa”. Muốn báo nguyên nhân chi tiết cần thiết kế thêm việc đọc hoặc quy ước lỗi; cũng phải xét khả năng dữ liệu tiếp tục thay đổi giữa các thao tác.

Service kiểm tra giá không `null` và không âm trước khi gọi. Check constraint trong schema là lớp bảo vệ bổ sung, không thay trải nghiệm báo lỗi của ứng dụng.

### 8.6. Mapper giảm tồn khả dụng có điều kiện

```java
package example.shop.product;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseAvailableIfEnough(
            @Param("productId") long productId,
            @Param("quantity") int quantity);
}
```

XML ở `mapper/InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.shop.product.InventoryMapper">
  <update id="decreaseAvailableIfEnough">
    UPDATE inventory
    SET available_qty = available_qty - #{quantity,jdbcType=INTEGER}
    WHERE product_id = #{productId,jdbcType=BIGINT}
      AND available_qty &gt;= #{quantity,jdbcType=INTEGER}
      AND #{quantity,jdbcType=INTEGER} &gt; 0
  </update>
</mapper>
```

Điều kiện kiểm tra đủ hàng và phép trừ nằm trong cùng một statement. Cách này tránh khoảng hở của quy trình đọc tồn kho ở ứng dụng, kiểm tra rồi cập nhật vô điều kiện.

`0` nghĩa là không có dòng đáp ứng toàn bộ điều kiện, bao gồm trường hợp thiếu hàng, thiếu dòng tồn kho hoặc quantity không hợp lệ. Service vẫn phải kiểm tra quantity dương trước khi gọi và diễn giải kết quả phù hợp.

Một câu UPDATE nguyên tử không đồng nghĩa toàn bộ quy trình đặt hàng đã có giao dịch đúng. Nếu còn tạo đơn, ghi chi tiết hoặc trừ nhiều sản phẩm, service cần điều phối chúng trong ranh giới giao dịch phù hợp.

### 8.7. Đăng ký các Mapper

Trong cấu hình Java thuần đã có DataSource và environment, thêm đúng tài nguyên:

```xml
<mappers>
  <mapper resource="mapper/ProductQueryMapper.xml"/>
  <mapper resource="mapper/ProductCommandMapper.xml"/>
  <mapper resource="mapper/InventoryMapper.xml"/>
</mappers>
```

Đặt phần này ở vị trí hợp lệ trong `mybatis-config.xml`. Tài nguyên dưới `src/main/resources/mapper` được tham chiếu bằng tên classpath `mapper/...`, không phải đường dẫn source tree.

Dùng cùng namespace với interface và ID với tên phương thức. Sự tồn tại của interface không tự chứng minh XML đã được nạp vào factory đang sử dụng.

## 9. Đặt ranh giới giao dịch ở đơn vị công việc

Ví dụ Java thuần giảm lượng khả dụng của hai sản phẩm cùng thành công hoặc cùng rollback:

```java
package example.shop.product;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class InventoryService {
    private final SqlSessionFactory factory;

    public InventoryService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void decreaseTwoProducts(
            long firstProductId, int firstQuantity,
            long secondProductId, int secondQuantity) {
        if (firstQuantity <= 0 || secondQuantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
        if (firstProductId == secondProductId) {
            throw new IllegalArgumentException(
                    "Ví dụ này yêu cầu hai sản phẩm khác nhau");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                InventoryMapper mapper = session.getMapper(InventoryMapper.class);

                if (mapper.decreaseAvailableIfEnough(
                        firstProductId, firstQuantity) != 1) {
                    throw new IllegalStateException(
                            "Không giảm được sản phẩm thứ nhất");
                }
                if (mapper.decreaseAvailableIfEnough(
                        secondProductId, secondQuantity) != 1) {
                    throw new IllegalStateException(
                            "Không giảm được sản phẩm thứ hai");
                }

                session.commit();
            } catch (RuntimeException failure) {
                session.rollback();
                throw failure;
            }
        }
    }
}
```

Cả hai lời gọi dùng cùng session và giao dịch. Nếu mỗi Mapper tự mở session riêng và tự commit, service không còn bảo đảm hai cập nhật cùng nguyên tử.

Ví dụ chọn `ExecutorType.SIMPLE` tường minh để diễn giải số dòng ngay ở mỗi lời gọi. Trong quy trình nhiều sản phẩm thực tế, cần thêm chính sách thứ tự cập nhật nhất quán và xử lý xung đột phù hợp với yêu cầu tải; các giao dịch vẫn có thể gặp tranh chấp ở database.

Trong Spring Boot tích hợp MyBatis, thường tiêm Mapper và đặt `@Transactional` tại service qua cơ chế giao dịch Spring. Mapper phải gắn với đúng factory/DataSource và transaction manager. Annotation chỉ có hiệu lực khi lời gọi đi qua cơ chế quản lý giao dịch tương ứng; không tự mở thêm session Java thuần rồi mặc định nó thuộc giao dịch Spring hiện tại.

## 10. Hợp đồng cập nhật, generated keys và batch

### 10.1. Số dòng tác động không phải khóa sinh tự động

Một phương thức insert thường có dạng:

```java
int insert(NewProduct command);
```

Đây là chữ ký minh họa; `NewProduct` là DTO đầu vào của ứng dụng. Nếu SQL bật generated keys với `keyProperty="id"`, DTO đó cần có thuộc tính nhận khóa phù hợp. Giá trị `int` trả về vẫn là kết quả cập nhật theo cơ chế thực thi, không phải ID mới.

Không đặt tên `createAndReturnId` cho một phương thức trả `int` trong khi thực tế nó đang trả số dòng tác động. Nếu tầng ứng dụng muốn một ID, có thể lấy ID đã được gán vào DTO rồi công bố một hợp đồng service riêng.

### 10.2. Không dùng void nếu bên gọi cần phát hiện không cập nhật

Nếu nghiệp vụ cần biết cập nhật có thực sự khớp dòng nào không, kiểu `void` làm mất thông tin quan trọng. Trả số dòng giúp service phát hiện thiếu dữ liệu hoặc điều kiện không còn đúng.

Kiểu `boolean` cho cập nhật có thể chỉ cho biết có tác động hay không theo cơ chế Mapper, nhưng làm mất số lượng cụ thể. Khi cần bảo đảm đúng một dòng, `int` thường diễn đạt tốt hơn.

### 10.3. Batch thay đổi thời điểm có kết quả

Với executor `BATCH`, cập nhật có thể chỉ được xếp hàng. Giá trị trả ngay từ lời gọi Mapper không được diễn giải như số dòng database đã thực thi; kết quả thực tế cần được xử lý ở thời điểm flush/commit qua cơ chế batch.

Vì vậy, phương thức dùng cho kiểm tra optimistic locking hoặc giảm tồn kho rồi quyết định ngay dựa trên `rows == 1` cần một chế độ thực thi hỗ trợ hợp đồng đó. Không chuyển toàn bộ ứng dụng sang BATCH chỉ để tối ưu rồi giữ nguyên mọi nhánh kiểm tra kết quả.

Generated keys trong batch cũng phụ thuộc thời điểm thực thi và hỗ trợ của driver. Không hứa với bên gọi rằng ID chắc chắn sẵn sàng ngay sau mỗi lời gọi insert đã được gom batch.

## 11. Phân trang, sắp xếp và truy vấn lớn

### 11.1. Phân trang phải có giới hạn và thứ tự rõ ràng

Đối tượng criteria của ví dụ có offset và limit, còn SQL sắp xếp theo khóa `id`. Service cần chặn limit quá lớn và offset âm. Không để phương thức tìm kiếm mặc định trả toàn bộ bảng khi đầu vào bị bỏ trống.

`ORDER BY` xác định rõ thứ tự mong đợi; nếu sắp xếp theo cột không duy nhất, thêm khóa phụ ổn định khi cần. Với dữ liệu lớn, có thể thiết kế keyset pagination như `findAfterId(lastSeenId, limit)` thay vì offset lớn, tùy nhu cầu điều hướng.

### 11.2. Không nhận tên cột sắp xếp tùy ý

`ORDER BY #{sortColumn}` ràng buộc một giá trị, không biến nó thành định danh cột. Dùng `${sortColumn}` với chuỗi bên ngoài lại có nguy cơ chèn SQL.

Thiết kế một tập lựa chọn sắp xếp được kiểm soát, dùng enum hoặc mã tiêu chí để chọn các nhánh SQL hợp lệ. Tên cột cuối cùng phải do ứng dụng quyết định từ tập đã biết.

### 11.3. Count và danh sách có thể nhìn dữ liệu ở hai thời điểm

Ngay cả khi cùng session, `countMatches` rồi `search` không tự bảo đảm một ảnh chụp dữ liệu nhất quán ở mọi mức cô lập. Ví dụ ở `READ COMMITTED`, hai statement có thể thấy dữ liệu đã commit khác nhau.

Nếu giao diện chấp nhận thay đổi nhỏ giữa count và trang, có thể ghi rõ điều đó. Nếu nghiệp vụ yêu cầu snapshot nhất quán, cần thiết kế giao dịch hoặc truy vấn phù hợp, không chỉ thay chữ ký Mapper.

### 11.4. Cursor cần ranh giới tài nguyên riêng

Nếu trả `Cursor<T>`, việc đọc có thể kéo dài và cần session/connection còn mở. Không tạo cursor trong try-with-resources của session rồi đóng session trước khi bên gọi đọc hết.

Đây là lý do chọn kiểu trả về không chỉ dựa vào số dòng. Nó còn công bố trách nhiệm về tài nguyên cho bên gọi hoặc lớp điều phối.

## 12. Phạm vi dữ liệu và điều kiện truy cập

Trong ứng dụng nhiều khách hàng hoặc người dùng, nhu cầu truy cập thường có phạm vi sở hữu. Một phương thức như `findOrderById` có thể chưa thể hiện điều kiện bắt buộc đó.

Ví dụ hợp đồng rõ hơn:

```java
OrderView findByIdAndCustomerId(
        @Param("orderId") long orderId,
        @Param("customerId") long customerId);
```

Đây là ví dụ chữ ký cho một DTO `OrderView` của ứng dụng. SQL cần chứa cả hai điều kiện:

```sql
WHERE id = #{orderId}
  AND customer_id = #{customerId}
```

Service xác định customer ID từ ngữ cảnh truy cập đã được kiểm tra; không tin một customer ID do client tự cung cấp mà bỏ qua chính sách quyền. Mapper đưa phạm vi cần thiết vào điều kiện SQL, còn việc quyết định ai được làm gì vẫn thuộc thiết kế của ứng dụng.

Một phương thức trả quá nhiều cột cũng có thể công bố dữ liệu không cần thiết. Projection theo nhu cầu giúp giảm việc đó, nhưng không thay chính sách phân quyền.

## 13. Session, cache và tuổi thọ Mapper proxy

Trong Java thuần, Mapper lấy từ `session.getMapper(...)` gắn với session đó. Không giữ proxy trong singleton sau khi session đã đóng, và không chia sẻ một `DefaultSqlSession` giữa các luồng xử lý.

Chia sẻ factory rồi mở session theo đơn vị công việc là cách thông thường. Trong Spring, Mapper bean phối hợp với cơ chế session do tích hợp quản lý; vòng đời này khác việc tự giữ một proxy từ session Java thuần.

Cache cũng không làm thay đổi ý nghĩa hợp đồng. Hai lời gọi truy vấn giống nhau trong cùng session có thể được phục vụ từ local cache tùy điều kiện. Không suy luận rằng “gọi phương thức Mapper” luôn tương đương “gửi thêm một SQL xuống database”.

Khi tách Mapper đọc và ghi sang các namespace khác nhau, nếu bật cache cấp hai cho truy vấn, cần đánh giá invalidation khi dữ liệu được ghi từ namespace khác. Việc tách interface đẹp không tự tạo sự phối hợp cache; có thể cần cache-ref hoặc một chiến lược nhất quán khác phù hợp.

## 14. Đánh giá thiết kế bằng hành vi

Một interface tốt cần được xác minh bằng dữ liệu và tình huống đại diện, không chỉ biên dịch:

| Hành vi cần xác minh | Ví dụ cụ thể |
| --- | --- |
| Hình dạng kết quả | `unit_price` được ánh xạ đúng sang `unitPrice` |
| Không có dữ liệu | Một bản tóm tắt không tồn tại và danh sách rỗng được xử lý đúng |
| Bộ lọc ba trạng thái | `active=null`, `true`, `false` cho ba ý nghĩa đã quy định |
| Đếm và tìm kiếm | Dùng cùng điều kiện, count không bị giới hạn bởi trang |
| Cập nhật có điều kiện | Phiên bản đúng tác động một dòng; phiên bản cũ không ghi đè |
| Tồn kho | Đủ hàng giảm đúng, thiếu hàng không làm số lượng âm |
| Giao dịch | Cập nhật thứ hai thất bại làm cập nhật thứ nhất rollback |
| Đồng thời | Các yêu cầu cạnh tranh không cùng tiêu thụ lượng hàng ngoài điều kiện SQL |
| Binding | Tên `@Param`, namespace và ID khớp khai báo XML |

Mock Mapper hữu ích khi kiểm tra service diễn giải các kết quả `0`/`1`, nhưng không chứng minh SQL, result map hoặc tính nguyên tử của câu cập nhật là đúng. Những đặc tính đó cần kiểm tra với đường MyBatis và database phù hợp.

Tối ưu sau khi có hợp đồng đúng: chỉ lấy cột cần, giới hạn kết quả, tránh truy vấn lặp theo từng dòng và xem kế hoạch thực thi cho truy vấn quan trọng. Không dùng một phương thức quá tổng quát để đánh đổi khả năng hiểu SQL và kiểm soát đầu vào.

## 15. Bài tập thực hành

1. Từ một màn hình danh sách sản phẩm, liệt kê dữ liệu thật sự cần rồi thiết kế projection và chữ ký Mapper. Giải thích vì sao không cần tải mọi cột.
2. Viết các trường hợp criteria cho `active=null`, `true`, `false`; kiểm tra search và count dùng cùng quy tắc.
3. Thêm phương thức tìm theo SKU với giả định SKU duy nhất. Chỉ ra ràng buộc database cần giữ, thay vì chỉ thêm `LIMIT 1`.
4. Thực hiện hai cập nhật giá cùng expected version trong môi trường thử nghiệm. Giải thích vì sao không phải cả hai đều thành công với cùng phiên bản.
5. Cho hai yêu cầu cùng giảm lượng tồn thấp. Đối chiếu cập nhật có điều kiện với cách đọc rồi cập nhật vô điều kiện.
6. Mô tả những điểm cần đổi nếu muốn chạy một quy trình cập nhật dưới executor BATCH, đặc biệt là việc kiểm tra số dòng và lấy generated keys.
7. Thiết kế một phương thức đọc đơn hàng có điều kiện chủ sở hữu bắt buộc, rồi xác định nơi lấy chủ sở hữu từ ngữ cảnh ứng dụng.

Bài làm đạt yêu cầu khi mỗi phương thức trả lời rõ được: truy cập gì, theo điều kiện nào, trả dữ liệu hay số dòng có ý nghĩa gì và nằm trong phạm vi giao dịch/tài nguyên nào. Hợp đồng đó là cơ sở để SQL, ánh xạ và tầng service phối hợp nhất quán.