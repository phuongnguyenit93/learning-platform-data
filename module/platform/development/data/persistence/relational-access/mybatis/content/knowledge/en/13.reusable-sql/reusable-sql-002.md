# Chèn đoạn SQL bằng include và refid

Một truy vấn danh sách sản phẩm và truy vấn đếm tổng thường phải dùng cùng điều kiện tenant, trạng thái xóa và bộ lọc người dùng. Nếu những phần này được sao chép thủ công, một lần thay đổi có thể làm tổng số khác tập dữ liệu mà màn hình đang hiển thị.

Trong chương **Tái sử dụng SQL** của MYBATIS, `<sql>` định nghĩa một fragment có tên, còn `<include refid="..."/>` chèn fragment vào vị trí sử dụng. Ứng dụng Java vẫn chủ động viết SQL; MyBatis kết hợp các đoạn trong cấu hình rồi xử lý tham số và ánh xạ kết quả theo mapped statement.

Bài học xây dựng mapper sản phẩm có truy vấn tìm kiếm, đếm và tìm theo ID. Ví dụ dùng PostgreSQL, với cùng một alias bảng và các nhãn cột rõ ràng để quan hệ giữa SQL dùng chung và resultMap dễ đối chiếu.

## 1. Cặp sql và include hoạt động thế nào?

Một định nghĩa:

```xml
<sql id="productColumns">
    p.product_id,
    p.product_name,
    p.unit_price,
    p.active
</sql>
```

được dùng tại:

```xml
<select id="findAll" resultMap="productViewMap">
    SELECT <include refid="productColumns"/>
    FROM product p
</select>
```

Mapped statement nhận phần danh sách cột vào vị trí include. Câu SQL tương đương về nội dung:

```sql
SELECT p.product_id, p.product_name, p.unit_price, p.active
FROM product p;
```

`refid` là định danh fragment cần tham chiếu. Nó không phải một đường dẫn file XML, không phải tên bảng và không phải ID bản ghi.

Fragment không tự được gọi qua một phương thức mapper để trả dữ liệu. Nó trở thành một phần của câu SQL thuộc statement đang chứa include.

## 2. Những tên định danh cần phân biệt

```xml
<mapper namespace="example.products.ProductMapper">
    <sql id="productColumns">
        p.product_id, p.product_name
    </sql>

    <select id="findById" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        WHERE p.product_id = #{id}
    </select>
</mapper>
```

| Tên | Vai trò |
|---|---|
| `example.products.ProductMapper` | Namespace chứa các định nghĩa |
| `productColumns` trên sql | ID cục bộ của fragment |
| `productColumns` trong refid | Tham chiếu tới fragment được chèn |
| `findById` | ID mapped statement có thể gắn với phương thức interface |
| `productViewMap` | Định danh cấu hình ánh xạ kết quả |
| `id` trong `#{id}` | Tên giá trị tham số lúc gọi mapper |

Tên đầy đủ của fragment là:

```text
example.products.ProductMapper.productColumns
```

Không tham chiếu một `<select>` bằng include như thể đó là fragment. Các statement thực thi và các định nghĩa `<sql>` có vai trò đăng ký khác nhau.

## 3. Khi nào nội dung được chèn và khi nào tham số được đọc?

Có thể tách hai thời điểm:

```text
Nạp và xây dựng cấu hình mapper
    → phân giải include/refid
    → chèn các cấu trúc fragment vào statement

Gọi mapper với tham số Java
    → đánh giá SQL động như if, choose, foreach
    → tạo câu SQL cho lần gọi
    → bind các giá trị #{...}
    → thực thi JDBC và ánh xạ kết quả
```

Vì vậy, đặt include vào một statement không tạo thêm một chuyến đi tới cơ sở dữ liệu. Một statement có ba fragment vẫn có thể chỉ thực hiện một câu SQL cuối cùng.

Ngược lại, fragment có thể chứa nội dung SQL động. Việc fragment đã được chèn khi dựng mapper không có nghĩa mọi điều kiện bên trong được quyết định ngay khi khởi động ứng dụng.

Ví dụ một `<if test="filter.active != null">` trong fragment vẫn dựa trên đối tượng filter của lần gọi tương ứng.

## 4. Schema và dữ liệu thực hành

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(150) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    deleted BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO product (
    product_id, tenant_id, product_name, unit_price, active, deleted
)
VALUES
    (101, 1, 'Sổ tay', 45000.00, TRUE, FALSE),
    (102, 1, 'Bút máy', 120000.00, FALSE, FALSE),
    (103, 1, 'Sổ đã ngừng lưu hành', 70000.00, FALSE, TRUE),
    (201, 2, 'Sổ tenant khác', 60000.00, TRUE, FALSE);
```

Hợp đồng đọc của ví dụ:

- Chỉ đọc trong tenant được dịch vụ xác định.
- Không trả sản phẩm đã đánh dấu deleted.
- Bộ lọc tên, giá tối thiểu và active là tùy chọn của tìm kiếm.
- Truy vấn đếm phải dùng cùng bộ lọc với truy vấn tìm kiếm.
- Truy vấn theo ID dùng cùng phạm vi tenant và trạng thái deleted, không cần đối tượng filter.

Những yêu cầu này giúp chọn ranh giới fragment có ý nghĩa: danh sách cột, phạm vi đọc chung và bộ lọc tìm kiếm.

## 5. Kiểu Java của filter và kết quả

### 5.1. ProductFilter

```java
package example.products;

import java.math.BigDecimal;

public class ProductFilter {
    private String namePrefix;
    private BigDecimal minPrice;
    private Boolean active;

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

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 5.2. ProductView

```java
package example.products;

import java.math.BigDecimal;

public class ProductView {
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

Filter dùng wrapper và `BigDecimal` để giữ các trạng thái NULL, 0 và FALSE đúng với từng trường. Fragment sẽ truy cập các thuộc tính này qua tên tham số được interface cung cấp.

## 6. Interface và mapper đầy đủ

### 6.1. ProductMapper

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter,
        @Param("limit") int limit,
        @Param("offset") int offset
    );

    Long count(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );

    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );
}
```

Search và count yêu cầu filter không NULL. Nếu người gọi không chọn bộ lọc, dịch vụ có thể tạo một `ProductFilter` rỗng. Cách này làm hợp đồng tham số của fragment rõ ràng.

### 6.2. XML

```xml
<mapper namespace="example.products.ProductMapper">
    <resultMap id="productViewMap"
               type="example.products.ProductView"
               autoMapping="false">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
        <result property="active" column="active"/>
    </resultMap>

    <sql id="productColumns">
        p.product_id AS product_id,
        p.product_name AS product_name,
        p.unit_price AS unit_price,
        p.active AS active
    </sql>

    <sql id="productReadScope">
        p.tenant_id = #{tenantId}
        AND p.deleted = FALSE
    </sql>

    <sql id="productSearchFilters">
        <if test="filter.namePrefix != null and filter.namePrefix != ''">
            AND p.product_name LIKE CONCAT(#{filter.namePrefix}, '%')
        </if>
        <if test="filter.minPrice != null">
            AND p.unit_price &gt;= #{filter.minPrice}
        </if>
        <if test="filter.active != null">
            AND p.active = #{filter.active}
        </if>
    </sql>

    <select id="search" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        <where>
            <include refid="productReadScope"/>
            <include refid="productSearchFilters"/>
        </where>
        ORDER BY p.product_id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="count" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        <where>
            <include refid="productReadScope"/>
            <include refid="productSearchFilters"/>
        </where>
    </select>

    <select id="findById" resultMap="productViewMap">
        SELECT <include refid="productColumns"/>
        FROM product p
        <where>
            <include refid="productReadScope"/>
            AND p.product_id = #{id}
        </where>
    </select>
</mapper>
```

Ba mapped statement dùng những fragment phù hợp, không nhất thiết phải dùng cùng tất cả fragment.

`findById` không include `productSearchFilters`, nên phương thức đó không cần cung cấp filter. Search và count có cùng tên tham số tenantId/filter, nên nội dung động dùng chung được đánh giá nhất quán.

## 7. Fragment có hợp đồng về cú pháp

Mỗi fragment cần có một vai trò rõ:

| Fragment | Nó chứa gì? | Caller cung cấp phần nào? |
|---|---|---|
| `productColumns` | Danh sách cột không có dấu phẩy dư cuối | SELECT và FROM có alias p |
| `productReadScope` | Biểu thức điều kiện đầu, thêm deleted bằng AND | WHERE hoặc phần tử where |
| `productSearchFilters` | Các điều kiện tùy chọn bắt đầu bằng AND | Điều kiện phạm vi đứng trước hoặc cơ chế xử lý đầu mệnh đề |

Những đoạn này không tự biết vị trí được chèn. Ví dụ:

```sql
SELECT ...
FROM product p
p.tenant_id = ?
```

không hợp lệ nếu caller quên WHERE. Include không tự suy ra phải thêm từ khóa đó.

Tương tự, nếu fragment đã chứa dấu phẩy cuối mà caller cũng thêm dấu phẩy trước cột tiếp theo, SQL có thể bị dư dấu phân cách.

Một quy ước dễ giữ là fragment danh sách cột không có dấu phẩy đầu/cuối; caller chủ động đặt dấu phẩy khi ghép với danh sách khác. Với cấu trúc có phần tử tùy chọn phức tạp, có thể cần trim hoặc một cấu trúc nhóm rõ ràng.

## 8. SQL và tham số của một lần tìm kiếm

Giả sử:

```text
 tenantId = 1
 filter.namePrefix = Sổ
 filter.minPrice = 0
 filter.active = true
 limit = 20
 offset = 0
```

Câu SQL cuối tương đương:

```sql
SELECT
    p.product_id AS product_id,
    p.product_name AS product_name,
    p.unit_price AS unit_price,
    p.active AS active
FROM product p
WHERE p.tenant_id = ?
  AND p.deleted = FALSE
  AND p.product_name LIKE CONCAT(?, '%')
  AND p.unit_price >= ?
  AND p.active = ?
ORDER BY p.product_id
LIMIT ? OFFSET ?;
```

Các giá trị vẫn được bind từ lần gọi mapper: tenant, tiền tố tên, giá tối thiểu, active và phân trang. Include không đóng băng những giá trị đó tại lúc khởi tạo ứng dụng.

Truy vấn count dùng cùng phần phạm vi và bộ lọc, nhưng projection là `COUNT(*)` và không có LIMIT/OFFSET. Tổng số phản ánh toàn bộ tập phù hợp, còn search trả một trang của tập ấy.

Việc hai statement có cùng SQL fragment không bảo đảm chúng luôn đọc cùng một snapshot nếu dữ liệu thay đổi giữa hai lần thực thi. Nếu nghiệp vụ yêu cầu một mức nhất quán cụ thể, cần thiết kế ranh giới và mức cô lập giao dịch phù hợp.

## 9. Tham chiếu trong cùng namespace và khác namespace

Trong cùng mapper, có thể dùng tên cục bộ:

```xml
<include refid="productColumns"/>
```

Hoặc tên đầy đủ:

```xml
<include refid="example.products.ProductMapper.productColumns"/>
```

Khi tham chiếu từ mapper khác, dùng tên đầy đủ để biểu đạt đúng định nghĩa.

### Ví dụ mapper báo cáo

Interface:

```java
package example.reports;

import example.products.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductReportMapper {
    List<ProductView> listActive(@Param("tenantId") Long tenantId);
}
```

XML:

```xml
<mapper namespace="example.reports.ProductReportMapper">
    <select id="listActive"
            resultMap="example.products.ProductMapper.productViewMap">
        SELECT
        <include refid="example.products.ProductMapper.productColumns"/>
        FROM product p
        WHERE
        <include refid="example.products.ProductMapper.productReadScope"/>
        AND p.active = TRUE
        ORDER BY p.product_id
    </select>
</mapper>
```

Mapper báo cáo dùng alias p và cung cấp tenantId đúng như các fragment yêu cầu. Nó không include fragment tìm kiếm nên không cần tham số filter.

Cả tài nguyên chứa fragment và mapper sử dụng phải được nạp vào cùng cấu hình MyBatis. Với nhiều `SqlSessionFactory`, một fragment trong cấu hình này không tự có mặt ở cấu hình khác.

`refid` không làm MyBatis tùy ý mở một đường dẫn file chưa được đăng ký. Nếu XML gốc chưa được nạp hoặc định danh sai, cần sửa cấu hình hoặc tham chiếu tương ứng.

## 10. Include lồng nhau và phạm vi tên

Có thể đóng gói nhóm điều kiện:

```xml
<sql id="productSearchConditions">
    <include refid="example.products.ProductMapper.productReadScope"/>
    <include refid="example.products.ProductMapper.productSearchFilters"/>
</sql>
```

Rồi trong statement phù hợp:

```xml
<where>
    <include refid="productSearchConditions"/>
</where>
```

Fragment ngoài chèn hai fragment trong, tạo một cấu trúc điều kiện dùng chung.

Khi một fragment có nested include được chia sẻ qua namespace, nên dùng định danh đầy đủ cho các tham chiếu nội bộ cần trỏ về một nơi cố định. Không suy ra chỉ từ vị trí file rằng mọi refid ngắn bên trong fragment chia sẻ luôn được phân giải theo namespace mà người đọc tưởng là nơi khai báo ban đầu; ngữ cảnh dựng mapper sử dụng cần được giữ rõ.

Không tạo chu trình:

```text
fragmentA include fragmentB
fragmentB include fragmentA
```

Đây là vòng mở rộng cấu hình, không phải truy vấn đệ quy SQL. Nó không cung cấp một điểm dừng theo dữ liệu và có thể khiến cấu hình không xây dựng được.

Chuỗi include quá sâu cũng làm việc đọc SQL cuối khó hơn. Mỗi lớp dùng chung nên đại diện một trách nhiệm có thể đặt tên rõ, không chỉ tách nhỏ vì thấy một dòng xuất hiện hai lần.

## 11. Property của include và alias cấu hình

Khi muốn cùng một danh sách cột dùng được với alias khác nhau, có thể định nghĩa fragment có biến cấu hình:

```xml
<sql id="productColumnsByAlias">
    ${alias}.product_id AS product_id,
    ${alias}.product_name AS product_name,
    ${alias}.unit_price AS unit_price,
    ${alias}.active AS active
</sql>
```

Vị trí sử dụng:

```xml
<select id="findUsingAlias" resultMap="productViewMap">
    SELECT
    <include refid="productColumnsByAlias">
        <property name="alias" value="p"/>
    </include>
    FROM product p
    WHERE p.tenant_id = #{tenantId}
      AND p.deleted = FALSE
      AND p.product_id = #{id}
</select>
```

Nếu triển khai statement minh họa này, cần thêm phương thức `findUsingAlias` với các tham số tenantId/id tương ứng vào interface.

Ở đây `alias` là thuộc tính cấu hình do mapper cung cấp bằng giá trị cố định p. Nó được thay trong quá trình mở rộng include. Tên cột kết quả vẫn ổn định nhờ các alias `AS product_id`, `AS product_name` mà resultMap đang sử dụng.

### Hai loại tham số không nên đánh đồng

| Cú pháp và nguồn | Thời điểm, vai trò |
|---|---|
| Property alias có giá trị p trong include | Cấu hình văn bản của fragment khi dựng mapper |
| `#{tenantId}` | Giá trị runtime được bind vào JDBC |
| `#{id}` | Giá trị runtime được bind vào JDBC |

Không truyền `@Param("alias")` rồi mặc định property include sẽ được quyết định lại theo mỗi lần gọi. Cũng không dùng `#{alias}` để biến một dấu hỏi JDBC thành alias bảng.

Cú pháp `${...}` còn được sử dụng trong những ngữ cảnh thay văn bản khác của MyBatis. Vì vậy, cần xác định rõ nguồn và thời điểm thay thế. Ví dụ property ở đây chỉ dùng giá trị cấu hình do tác giả mapper kiểm soát; nó không yêu cầu chèn một alias tùy ý từ người gọi vào SQL.

Nếu fragment yêu cầu property, các vị trí include phải cung cấp đúng hoặc có cấu hình phù hợp. Bỏ quên biến có thể để lại placeholder hoặc gây lỗi ở những bước sau, không tự làm alias trở thành một giá trị mặc định hợp lệ.

## 12. Dùng chung SQL không dùng chung mọi cấu hình statement

Một fragment điều kiện không mang theo tất cả các thuộc tính của một mapped statement khác.

Ví dụ các câu search và report dùng cùng `productReadScope`, nhưng mỗi statement vẫn tự xác định:

- Kiểu trả về và resultMap.
- Các tham số mà nó yêu cầu.
- Những cấu hình cache hoặc thời gian chờ phù hợp.
- Projection, JOIN, thứ tự và phân trang.
- Hành vi đọc hay ghi theo loại statement.

Include không tự chạy một phương thức mapper khác, không tạo giao dịch riêng và không thêm một tầng cache độc lập cho fragment.

Khi đếm số SQL vật lý, cần nhìn những statement thực thi cuối cùng cùng các quan hệ nested select nếu có. Số include trong XML không phải số truy vấn.

## 13. Hợp đồng dùng chung gồm cả alias, tham số và kiểu kết quả

### Alias bảng

Fragment `productReadScope` dùng p. Một caller viết `FROM product pr` nhưng vẫn include fragment này đã làm SQL thiếu alias p.

Có thể thống nhất alias trong nhóm truy vấn hoặc dùng property cấu hình như phần trên. Không đổi riêng FROM rồi bỏ qua những fragment được chèn.

### Tên tham số runtime

Fragment tìm kiếm dùng `filter.minPrice`. Caller phải có tham số filter với thuộc tính tương ứng. Việc mapper khác có một đối tượng `criteria` chứa dữ liệu giống hệt không tự làm `filter` xuất hiện.

### Nhãn và kiểu cột

Fragment cột cùng resultMap tạo thành một hợp đồng. Nếu đổi nhãn `unit_price` thành `formatted_price` hoặc đổi biểu thức số thành chuỗi đã định dạng, mọi statement dùng cùng resultMap cần được xem lại.

### Ý nghĩa phạm vi

Fragment đọc không deleted thể hiện một chính sách. Một tác vụ quản trị cần cả dữ liệu deleted phải có lựa chọn rõ ràng; không nên âm thầm sửa fragment chung để một caller mới chạy được rồi làm thay đổi các caller cũ.

Tên fragment theo vai trò như `productReadScope` dễ giải thích hơn một tên chung chung `whereSql` chứa nhiều giả định ẩn.

## 14. Gọi search, count và findById

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã cấu hình và đăng ký mapper:

```java
ProductFilter filter = new ProductFilter();
filter.setNamePrefix("Sổ");
filter.setMinPrice(java.math.BigDecimal.ZERO);
filter.setActive(true);

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    java.util.List<ProductView> page = mapper.search(1L, filter, 20, 0);
    Long total = mapper.count(1L, filter);
    ProductView byId = mapper.findById(1L, 101L);

    System.out.println(page.size());
    System.out.println(total);
    System.out.println(byId == null ? "không có" : byId.getName());
}
```

Với dữ liệu mẫu và bộ lọc này, search/count cùng loại sản phẩm deleted và sản phẩm tenant khác. `minPrice = 0` vẫn được đưa vào điều kiện vì kiểm tra khác NULL.

Nếu người dùng gửi tên có khoảng trắng hoặc ký tự đại diện LIKE, quy tắc chuẩn hóa và escape cần được xác định riêng. Include chỉ dùng lại đoạn SQL; nó không tự kiểm tra tính hợp lệ của dữ liệu.

Phân trang cũng cần giá trị hợp lệ theo dịch vụ. Một fragment cột dùng chung không thay thế giới hạn kích thước trang hoặc thứ tự ổn định của statement.

## 15. Khi nào nên tách và khi nào nên giữ gần statement?

| Nội dung | Điều nên cân nhắc |
|---|---|
| Danh sách cột ổn định cùng DTO | Thường có hợp đồng dùng chung rõ |
| Bộ lọc search và count phải khớp | Dùng chung giúp giảm nguy cơ lệch điều kiện |
| Điều kiện rất riêng của một truy vấn | Có thể giữ ngay tại statement để người đọc thấy rõ |
| Fragment chứa quá nhiều JOIN và giả định | Cần cân nhắc mức phụ thuộc của mọi caller |
| Fragment nhận nhiều property để đổi gần như mọi phần SQL | Có thể đã trở thành một hệ mẫu khó kiểm soát |
| SQL chỉ giống hình thức nhưng khác ý nghĩa | Không tách chung chỉ vì cùng một vài từ khóa |

Một thay đổi trong fragment có thể tác động nhiều statement, kể cả ở namespace khác. Giảm lặp XML có giá trị khi những nơi dùng thực sự chia sẻ cùng ý nghĩa và có thể thay đổi cùng nhau.

Không mặc định một fragment có ID “base” sẽ phù hợp mọi truy vấn về sau. Có thể cần một định nghĩa khác cho projection, chính sách phạm vi hoặc mô hình đọc khác.

## 16. Chẩn đoán lỗi include và refid

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không tìm được fragment | ID, namespace, tài nguyên đã được nạp và cấu hình đang sử dụng |
| Refid giống đường dẫn file nhưng không hoạt động | Đang nhầm định danh cấu hình với đường dẫn vật lý |
| Cấu hình bị trùng định nghĩa | Có cùng ID fragment trong cùng namespace ngoài ý định không |
| Include chéo namespace bị sai fragment bên trong | Các nested refid có đủ namespace để giữ đích rõ ràng không |
| SQL báo alias không tồn tại | Fragment và FROM/JOIN có dùng cùng alias không |
| Runtime báo không có filter | Statement dùng fragment yêu cầu một tham số chưa được cung cấp |
| Search và count vẫn lệch số liệu | Có bộ lọc/JOIN ngoài fragment khác nhau hoặc thay đổi dữ liệu giữa các statement không |
| ResultMap không nhận một trường | Nhãn cột của fragment có còn khớp mapping không |
| SQL thừa dấu phẩy hoặc thiếu WHERE | Hợp đồng dấu phân cách và từ khóa giữa caller/fragment có rõ không |
| Mapper không xây dựng xong sau thay đổi | Có vòng include hoặc định danh chưa phân giải được không |

Không chỉ xem fragment độc lập. Cần xem câu SQL cuối ở từng vị trí chèn, vì cùng một đoạn hợp lệ trong statement này có thể thiếu ngữ cảnh ở statement khác.

## 17. Bài tập thực hành

Với schema và mapper của bài:

1. Đọc SQL cuối của search, xác định phần nào đến từ từng fragment.
2. Truyền active bằng FALSE và minPrice bằng 0; đối chiếu các điều kiện có được giữ trong cả search lẫn count không.
3. Tìm ID 103 và ID 201 trong tenant 1, giải thích vai trò của fragment phạm vi đọc chung.
4. Tạo mapper báo cáo dùng refid đầy đủ, cung cấp đúng alias và tham số mà fragment cần.
5. Trong một lượt thay đổi riêng, đổi alias bảng từ p sang pr và xác định toàn bộ các chỗ phụ thuộc.
6. Đóng gói điều kiện bằng nested include, dùng tên đầy đủ cho những tham chiếu chia sẻ cần ổn định.
7. Thực hành fragment có property alias tĩnh và phân biệt nó với giá trị runtime bind bằng `#{...}`.
8. Phân tích tác động của việc đổi nhãn hoặc kiểu cột trong fragment tới resultMap và các statement đang dùng.

Một include dễ tái sử dụng cần có refid rõ ràng và hợp đồng về vị trí SQL, alias, tham số cùng kết quả. Khi những phụ thuộc đó được giữ nhất quán, fragment giúp các truy vấn liên quan cùng phản ánh một quy tắc mà vẫn để từng statement chủ động quyết định câu SQL hoàn chỉnh.