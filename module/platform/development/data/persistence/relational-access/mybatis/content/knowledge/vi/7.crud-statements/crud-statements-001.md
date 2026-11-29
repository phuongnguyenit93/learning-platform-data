# Khai báo select, insert, update và delete trong XML

## Mục tiêu bài học

MyBatis cho phép bạn viết trực tiếp SQL và liên kết mỗi câu lệnh với một phương thức Java. Trong Mapper XML, bốn phần tử cơ bản là `<select>`, `<insert>`, `<update>` và `<delete>`. Chọn đúng phần tử giúp MyBatis xử lý đúng loại thao tác, tham số và kết quả tương ứng.

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, bài này xây dựng một Mapper sản phẩm có đầy đủ thao tác đọc, thêm, sửa và xóa. Bạn sẽ thấy cách chủ động viết SQL trong Java, bind giá trị và ánh xạ kết quả nhất quán. Đây là nền tảng để tiếp tục học SQL động, `TypeHandler`, giao dịch, cache, batch, kiểm thử, tối ưu truy vấn và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Khai báo bốn loại statement trong cùng một Mapper XML.
- Nối namespace và ID statement với interface Java.
- Dùng `resultMap` cho dữ liệu đọc và placeholder cho tham số đầu vào.
- Phân biệt đối tượng kết quả, danh sách kết quả, số dòng tác động và khóa được sinh.
- Quản lý commit/rollback khi thực hiện thao tác ghi.
- Tránh cập nhật hoặc xóa ngoài phạm vi dự định.

## 1. CRUD và hợp đồng của từng loại statement

CRUD gồm Create, Read, Update và Delete. Với thao tác SQL thông thường, chúng tương ứng như sau:

| Nhu cầu | Phần tử XML | SQL thường dùng | Kiểu trả về Java thường gặp |
| --- | --- | --- | --- |
| Đọc dữ liệu | `<select>` | SELECT | Đối tượng, `List<T>`, kiểu giá trị đơn |
| Thêm dữ liệu | `<insert>` | INSERT | `int` là số dòng tác động |
| Sửa dữ liệu | `<update>` | UPDATE | `int` là số dòng tác động |
| Xóa dữ liệu | `<delete>` | DELETE | `int` là số dòng tác động |

Kiểu trả về của một phương thức insert không mặc nhiên là ID bản ghi vừa tạo. Số dòng tác động, khóa được sinh và đối tượng tham số được điền khóa là các khái niệm khác nhau.

Ví dụ này sử dụng thao tác SQL cơ bản và cơ chế thực thi thông thường như `SIMPLE`. Với `BATCH`, kết quả cập nhật tức thời có đặc điểm khác: cần xem kết quả sau flush thay vì coi giá trị trả ngay là số dòng thực tế.

## 2. Liên kết interface với Mapper XML

Giả sử interface có tên đầy đủ:

```text
vn.example.catalog.ProductMapper
```

XML phải có namespace tương ứng:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

Phương thức `findById` liên kết với statement có ID cục bộ `findById`:

```text
vn.example.catalog.ProductMapper.findById
```

Đây là định danh dùng để tìm statement, không phải tên bảng. Một Mapper có thể khai báo nhiều thao tác trên cùng bảng và cũng có thể chứa truy vấn liên quan nhiều bảng nếu thiết kế ứng dụng cần.

```mermaid
flowchart LR
    A[Phương thức ProductMapper] --> B[namespace cộng id statement]
    B --> C[Bind tham số bằng placeholder]
    C --> D[SQL được thực thi qua JDBC]
    D --> E{Loại thao tác}
    E -- select --> F[Ánh xạ kết quả]
    E -- insert/update/delete --> G[Số dòng tác động]
```

Đăng ký interface không tự sinh SQL CRUD. Các statement phải được khai báo trong XML hoặc bằng cơ chế SQL khác đã chọn.

## 3. Dữ liệu thực hành

### 3.1. Bảng product

Ví dụ sử dụng SQL phù hợp với PostgreSQL và chọn ID do ứng dụng cấp sẵn để chưa cần cấu hình sinh khóa:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0)
);
```

Các ràng buộc DB bổ sung cho validation ở ứng dụng. MyBatis không tự suy ra từ JavaBean rằng giá phải không âm hoặc tồn kho không được nhỏ hơn 0.

Với DB khác, kiểm tra kiểu dữ liệu, cú pháp ràng buộc và những khác biệt SQL trước khi áp dụng nguyên ví dụ. Những tối ưu hoặc phần mở rộng SQL sẽ cần kiểm thử trên DB/driver đích.

### 3.2. JavaBean Product

```java
package vn.example.catalog;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal unitPrice;
    private Integer stock;

    public Product() {
    }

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

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }
}
```

`BigDecimal` được dùng cho giá thập phân. Các wrapper như `Long` và `Integer` có thể biểu diễn null trong Java, nhưng schema yêu cầu đầy đủ những giá trị này khi ghi. Tầng gọi cần kiểm tra trạng thái đầu vào trước thao tác insert hoặc update.

### 3.3. Interface Mapper

```java
package vn.example.catalog;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findByMinimumPrice(
        @Param("minimumPrice") BigDecimal minimumPrice
    );

    int insert(Product product);

    int update(Product product);

    int deleteById(@Param("id") long id);
}
```

Các phương thức có `@Param` cung cấp tên tham số tường minh. Hai phương thức nhận một Product không có `@Param` sẽ dùng các thuộc tính của Product làm đầu vào trực tiếp, ví dụ `#{name}` và `#{unitPrice}`.

## 4. Mapper XML đầy đủ

Giả sử tài nguyên `mybatis/catalog/ProductMapper.xml` được đăng ký vào cấu hình MyBatis và có trên runtime classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
        <result property="unitPrice" column="unit_price" />
        <result property="stock" column="stock" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name, unit_price, stock
        FROM product
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

    <select id="findByMinimumPrice" resultMap="productResult">
        SELECT id, name, unit_price, stock
        FROM product
        WHERE unit_price &gt;= #{minimumPrice,jdbcType=DECIMAL}
        ORDER BY unit_price ASC, id ASC
    </select>

    <insert id="insert" parameterType="vn.example.catalog.Product">
        INSERT INTO product (id, name, unit_price, stock)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{name,jdbcType=VARCHAR},
            #{unitPrice,jdbcType=DECIMAL},
            #{stock,jdbcType=INTEGER}
        )
    </insert>

    <update id="update" parameterType="vn.example.catalog.Product">
        UPDATE product
        SET name = #{name,jdbcType=VARCHAR},
            unit_price = #{unitPrice,jdbcType=DECIMAL},
            stock = #{stock,jdbcType=INTEGER}
        WHERE id = #{id,jdbcType=BIGINT}
    </update>

    <delete id="deleteById">
        DELETE FROM product
        WHERE id = #{id,jdbcType=BIGINT}
    </delete>
</mapper>
```

Để đăng ký tài nguyên trong MyBatis thuần, phần mappers của cấu hình có thể chứa:

```xml
<mappers>
    <mapper resource="mybatis/catalog/ProductMapper.xml" />
</mappers>
```

Đây là đoạn bổ sung vào cấu hình đã có DataSource và cơ chế giao dịch phù hợp, không phải tệp cấu hình độc lập đầy đủ.

Các placeholder giữ dữ liệu tách khỏi SQL. Không bọc `#{name}` trong nháy đơn và không đổi thành `${name}` để tự chèn tên sản phẩm vào câu lệnh.

## 5. Khai báo select: hình dạng dữ liệu và số lượng kết quả

### 5.1. Select trả một đối tượng

```java
Product findById(@Param("id") long id);
```

Với mapped select thông thường trả một Product:

- Không có dòng phù hợp: kết quả là null.
- Có một dòng: trả Product được ánh xạ.
- Có nhiều dòng kết quả vượt hợp đồng một đối tượng: MyBatis có thể báo lỗi nhiều kết quả thay vì tự chọn ngẫu nhiên một dòng.

Truy vấn theo khóa chính trong ví dụ giúp bảo đảm tối đa một dòng. Không dùng kiểu trả về một đối tượng để che một truy vấn mà nghiệp vụ thực tế cho phép nhiều dòng.

### 5.2. Select trả danh sách

```java
List<Product> findByMinimumPrice(BigDecimal minimumPrice);
```

Trong XML, kiểu ánh xạ vẫn là **phần tử Product**, được mô tả bằng `productResult`. Không đặt `resultType="java.util.List"` với ý định yêu cầu mỗi dòng trở thành một danh sách Product.

Với luồng trả danh sách thông thường, không có dòng phù hợp cho ra danh sách rỗng. Thứ tự kết quả được khai báo bằng `ORDER BY`, không dựa vào thứ tự hiện có của bản ghi trong bảng.

Ví dụ đọc nhiều sản phẩm phục vụ dữ liệu học tập nhỏ. Với chức năng thực tế, cần giới hạn dữ liệu hoặc phân trang thích hợp; kiểu trả về List không tự giới hạn số dòng DB trả về.

### 5.3. resultMap và resultType

`resultMap` phù hợp khi muốn khai báo tường minh cách cột `unit_price` đi vào thuộc tính `unitPrice`. Một select đơn giản cũng có thể dùng `resultType` nếu alias hoặc cấu hình ánh xạ tên đã đầy đủ.

Ví dụ thay thế:

```xml
<select id="findById" resultType="vn.example.catalog.Product">
    SELECT id, name, unit_price AS "unitPrice", stock
    FROM product
    WHERE id = #{id}
</select>
```

Đây là biến thể thay cho select cùng ID trong Mapper chính, không thêm đồng thời một định nghĩa thứ hai. Alias có quoting trong ví dụ phù hợp ngữ cảnh PostgreSQL đã chọn.

Chọn `resultMap` hoặc `resultType` cho mục đích ánh xạ tương ứng; không khai báo cả hai trên cùng select để mong chúng tự bổ sung cho nhau.

## 6. Khai báo insert: dữ liệu mới và khóa

### 6.1. Chỉ rõ cột và thứ tự giá trị

```xml
INSERT INTO product (id, name, unit_price, stock)
VALUES (#{id}, #{name}, #{unitPrice}, #{stock})
```

Danh sách cột làm ý định rõ ràng và giúp câu SQL không phụ thuộc toàn bộ thứ tự cột của bảng. Placeholder trong VALUES phải tương ứng từng cột về vị trí và kiểu dữ liệu.

Không suy ra thứ tự bind từ thứ tự field trong JavaBean. MyBatis xây dựng parameter mappings từ SQL đã khai báo.

### 6.2. Giá trị trả về không phải khóa chính

Với insert một dòng thông thường và thực thi ngay:

```java
int affected = mapper.insert(product);
```

`affected` là số dòng tác động do đường thực thi cung cấp, thường mong đợi bằng 1 cho câu lệnh minh họa. Nó không tự có giá trị bằng `product.id`.

Trùng khóa chính, vi phạm `NOT NULL` hoặc vi phạm `CHECK` thường làm DB/driver báo lỗi; không phải lúc nào cũng được biểu diễn bằng một số 0 yên lặng.

### 6.3. Nếu chuyển sang khóa do DB sinh

Một biến thể insert có thể dùng:

```xml
<insert id="insert"
        parameterType="vn.example.catalog.Product"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO product (name, unit_price, stock)
    VALUES (#{name}, #{unitPrice}, #{stock})
</insert>
```

Biến thể này cần **schema và driver hỗ trợ cách sinh/lấy khóa tương ứng**. Bảng chính của bài chỉ có `id BIGINT PRIMARY KEY`, chưa tự sinh ID, nên không áp dụng nguyên đoạn thay thế mà giữ nguyên DDL.

Với PostgreSQL, một thiết kế schema khác có thể dùng cột identity hoặc cơ chế phù hợp. Sau insert thành công, MyBatis có thể điền khóa vào thuộc tính được chỉ định; phương thức Java trả int vẫn mang ý nghĩa số dòng tác động.

`keyProperty` là đường dẫn thuộc tính Java, không phải chỉ một tên cột DB. Nếu đối tượng được bọc bằng `@Param`, đường dẫn khóa cần được xem xét theo cấu trúc tham số thực tế. Các chiến lược generated keys và `selectKey` sẽ cần được kiểm tra riêng theo DB.

## 7. Khai báo update: xác định rõ trường được sửa và dòng bị tác động

### 7.1. Update trong ví dụ là ghi lại các trường được liệt kê

```xml
UPDATE product
SET name = #{name},
    unit_price = #{unitPrice},
    stock = #{stock}
WHERE id = #{id}
```

Câu lệnh này ghi cả ba trường từ đối tượng Product. Nó không tự nhận biết field nào vừa bị thay đổi trong Java để chỉ cập nhật field đó.

Nếu gọi setter trên một Product đã đọc mà không gọi Mapper ghi, dữ liệu DB không tự thay đổi. MyBatis không dựa vào cơ chế dirty checking của một persistence context như một số cách dùng ORM.

Do update là ghi đầy đủ các trường đã liệt kê, tầng gọi phải cung cấp các giá trị hợp lệ. Một field null sẽ được bind theo mapping và có thể bị ràng buộc DB từ chối; nó không tự mang nghĩa “bỏ qua trường này”.

Nếu nghiệp vụ cần cập nhật từng phần, hãy thiết kế hợp đồng patch và SQL động riêng, đặc biệt phải phân biệt “không gửi trường” với “chủ động đặt trường thành NULL”.

### 7.2. WHERE phải thể hiện đúng phạm vi

Thiếu WHERE trong UPDATE có thể sửa toàn bảng. WHERE có nhưng sai điều kiện cũng có thể làm nhiều dòng bị sửa ngoài dự định.

Với cập nhật theo khóa chính như ví dụ, kiểm tra số dòng tác động theo hợp đồng. Tuy nhiên, cách đếm dòng khớp hoặc dòng thực sự đổi có thể khác theo DB/driver/cấu hình; với ứng dụng đa DB cần kiểm thử thay vì tự suy ra mọi trường hợp từ một môi trường.

### 7.3. Cập nhật đồng thời cần điều kiện nghiệp vụ phù hợp

Đọc tồn kho ở Java rồi ghi lại một giá trị tính trước có thể ghi đè thay đổi từ giao dịch khác. Với thao tác trừ kho, một statement riêng có thể phù hợp hơn:

```xml
<update id="decreaseStock">
    UPDATE product
    SET stock = stock - #{quantity,jdbcType=INTEGER}
    WHERE id = #{id,jdbcType=BIGINT}
      AND stock &gt;= #{quantity,jdbcType=INTEGER}
</update>
```

Phương thức tương ứng nhận ID và số lượng có tên qua `@Param`; phải kiểm tra quantity dương trước khi chạy. Đây là phần mở rộng tùy chọn, chưa nằm trong interface chính.

Nếu tác động 0 dòng, có thể sản phẩm không tồn tại hoặc không đủ hàng. Nghiệp vụ liên quan vẫn cần giao dịch đúng, xử lý xung đột và chính sách phù hợp; một câu UPDATE có điều kiện không tự hoàn tất cả quy trình đặt hàng.

## 8. Khai báo delete: xóa bản ghi và diễn giải kết quả

```xml
<delete id="deleteById">
    DELETE FROM product
    WHERE id = #{id,jdbcType=BIGINT}
</delete>
```

Với bảng và câu lệnh trong ví dụ:

- ID tồn tại: kỳ vọng xóa một dòng.
- ID không tồn tại: có thể nhận số dòng bằng 0 mà không có lỗi SQL.
- Nếu bảng khác tham chiếu bằng khóa ngoại, việc xóa có thể bị từ chối hoặc gây hành vi theo ràng buộc đã cấu hình.

Số dòng 0 được coi là thành công lặp lại an toàn hay là lỗi “không tìm thấy” phụ thuộc hợp đồng ứng dụng. Đừng để một kiểu int chưa được diễn giải trở thành quyết định nghiệp vụ ngầm.

Với ứng dụng nhiều tenant, WHERE thường phải có cả điều kiện phân vùng dữ liệu được phép, không chỉ khóa bản ghi. Bind tham số đúng không thay thế phân quyền.

Xóa mềm là thiết kế khác, thường dùng UPDATE để thay trạng thái hoặc thời điểm xóa. Đổi tên phương thức thành `delete` không tự biến câu DELETE thành xóa mềm; SQL phải thể hiện cơ chế được chọn.

## 9. Thực hiện thao tác ghi trong giao dịch

### 9.1. Ví dụ thêm rồi đổi giá

Đoạn mã dưới đây dùng MyBatis trực tiếp, với factory đã cấu hình và cơ chế thực thi ngay như `SIMPLE`. ID 101 chưa tồn tại trước khi chạy:

```java
Product product = new Product();
product.setId(101L);
product.setName("Ban phim");
product.setUnitPrice(new BigDecimal("500000.00"));
product.setStock(10);

try (SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);

        if (mapper.insert(product) != 1) {
            throw new IllegalStateException("Không thêm được sản phẩm");
        }

        Product saved = mapper.findById(101L);
        if (saved == null) {
            throw new IllegalStateException("Không đọc được sản phẩm vừa thêm");
        }

        saved.setUnitPrice(new BigDecimal("550000.00"));
        if (mapper.update(saved) != 1) {
            throw new IllegalStateException("Không cập nhật được sản phẩm");
        }

        List<Product> matches = mapper.findByMinimumPrice(
            new BigDecimal("500000.00")
        );
        System.out.println(matches.size());

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Các import cần thiết gồm `java.math.BigDecimal`, `java.util.List`, `org.apache.ibatis.session.SqlSession` và những lớp của ví dụ.

`openSession(false)` chọn không auto-commit. Sau commit thành công, sản phẩm mẫu có giá `550000.00` và tồn kho 10. Nên đọc lại bằng một session mới để kiểm tra dữ liệu sau giao dịch.

Đọc được dữ liệu trong chính giao dịch chưa chứng minh nó đã commit cho giao dịch khác. Đóng session cũng không nên được dùng như một yêu cầu commit.

Đây là mẫu luồng cơ bản. Trong mã hạ tầng hoàn chỉnh, nếu rollback cũng lỗi, cần giữ thông tin lỗi ban đầu cùng lỗi rollback để chẩn đoán.

### 9.2. Xóa trong một đơn vị công việc khác

Sau khi kiểm tra sản phẩm đã tồn tại, có thể thực hành xóa:

```java
try (SqlSession session = factory.openSession(false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        int affected = mapper.deleteById(101L);
        if (affected != 1) {
            throw new IllegalStateException("Không tìm thấy sản phẩm cần xóa");
        }
        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

Ví dụ chọn hợp đồng “không tìm thấy là lỗi” để minh họa kiểm tra số dòng. Nếu ứng dụng muốn xóa lặp lại mà không báo lỗi, phải ghi rõ hành vi đó ở tầng service.

### 9.3. Khi tích hợp Spring

Trong ứng dụng MyBatis–Spring hoặc Spring Boot, Mapper thường được inject và giao dịch do Spring quản lý. Khi đó đặt ranh giới giao dịch ở service theo cơ chế tích hợp, thay vì sao chép mẫu tự mở session và tự commit vào giữa một giao dịch đang được quản lý.

Điều cần bảo đảm không đổi: những câu ghi thuộc cùng một nghiệp vụ phải thực sự tham gia cùng giao dịch phù hợp. Có nhiều Mapper được gọi liên tiếp không tự bảo đảm tính nguyên tử.

## 10. Những thuộc tính nên đọc đúng ngay từ đầu

| Thuộc tính | Ý nghĩa trong phạm vi bài |
| --- | --- |
| `id` | ID statement cục bộ trong namespace |
| `parameterType` | Kiểu đầu vào khi cần khai báo; không tạo alias cho tên biến Java |
| `resultType` | Kiểu kết quả hoặc phần tử kết quả của select đơn giản |
| `resultMap` | Tham chiếu định nghĩa ánh xạ kết quả |
| `statementType` | Lựa chọn cách dùng JDBC statement; thông thường là prepared statement |
| `useGeneratedKeys` | Yêu cầu xử lý khóa do JDBC cung cấp khi phù hợp |
| `keyProperty` | Thuộc tính Java nhận khóa |
| `keyColumn` | Cột khóa liên quan trong kết quả khóa được sinh |

Select thông thường dùng kết quả dữ liệu, còn insert/update/delete thông thường dùng kết quả cập nhật. Không thêm `resultType` vào update chỉ vì muốn nhận `int`; kiểu trả về cập nhật được xử lý theo hợp đồng của phương thức Mapper.

Một số DB có DML trả về dòng dữ liệu, chẳng hạn cú pháp RETURNING. Những trường hợp đó cần cấu hình và cách ánh xạ phù hợp riêng; không suy ra mọi biến thể chỉ bằng cách đổi tùy tiện tên tag của ví dụ CRUD cơ bản.

Các lựa chọn cache như `useCache` và `flushCache` có hành vi mặc định liên quan loại statement. Đừng dùng sai loại statement để né việc vô hiệu hóa cache, và đừng coi cache là nguồn bảo đảm tính nhất quán thay cho giao dịch.

## 11. Lỗi thường gặp khi viết CRUD XML

| Dấu hiệu | Điểm cần kiểm tra |
| --- | --- |
| Không tìm thấy bound statement | Namespace, ID, interface và tài nguyên đã nạp |
| Không tìm thấy tham số | @Param, cấu trúc bean và tên placeholder |
| Giá trị unitPrice không có sau select | resultMap, alias hoặc setting ánh xạ tên |
| Select trả nhiều dòng nhưng phương thức trả một Product | Điều kiện truy vấn và hợp đồng số lượng kết quả |
| Insert báo thiếu ID | Schema chưa sinh khóa nhưng insert bỏ cột ID |
| Insert trả 1 nhưng bị hiểu thành ID 1 | Nhầm số dòng tác động với khóa chính |
| Update làm mất dữ liệu ở field khác | Dùng câu ghi đầy đủ với đối tượng đầu vào không đầy đủ |
| Update/delete tác động quá nhiều dòng | Thiếu hoặc sai WHERE, thiếu điều kiện phạm vi nghiệp vụ |
| SQL không phân tích được từ XML | Ký tự đặc biệt, cấu trúc tag hoặc cú pháp SQL |
| Ghi xong nhưng mở kết nối khác không thấy | Giao dịch chưa commit, rollback hoặc kiểm tra nhầm DB/phạm vi nhìn dữ liệu |

Không coi mọi lỗi ghi là dữ liệu đầu vào sai. Có thể là lỗi cấu hình Mapper, kiểu dữ liệu, ràng buộc DB, deadlock hoặc kết nối. Đọc nguyên nhân gốc của ngoại lệ và SQL cùng tham số cần thiết trên dữ liệu thử nghiệm.

## 12. Kiểm thử CRUD có ý nghĩa

Một bộ trường hợp cơ bản nên bao gồm:

1. **Insert hợp lệ:** số dòng mong đợi và dữ liệu vật lý sau commit đúng.
2. **Select có và không có dữ liệu:** một đối tượng hoặc null đúng hợp đồng.
3. **Select danh sách rỗng và nhiều dòng:** nội dung, thứ tự và điều kiện giá chính xác.
4. **Update một sản phẩm:** đúng trường, đúng ID, các sản phẩm khác không đổi.
5. **Update ID không tồn tại:** số dòng 0 được service diễn giải rõ.
6. **Delete có và không có bản ghi:** hành vi đúng hợp đồng đã chọn.
7. **Vi phạm ràng buộc:** trùng khóa hoặc giá âm làm thao tác thất bại đúng cách.
8. **Rollback:** lỗi sau một câu ghi không để lại những thay đổi chưa được phép commit.

Kiểm thử phải dùng DB/driver phù hợp để xác nhận SQL, kiểu bind và ràng buộc. Mock Mapper có thể kiểm tra luồng service nhưng không chứng minh XML thực sự chạy được.

Sau thao tác ghi, kiểm tra bằng session hoặc kết nối độc lập khi cần xác nhận trạng thái sau commit. Không chỉ nhìn Product đang giữ trong bộ nhớ hoặc kết quả có thể được cache trong cùng ngữ cảnh.

Với cập nhật tồn kho hoặc các thao tác cạnh tranh, bổ sung tình huống đồng thời. Một chuỗi CRUD đúng khi chạy đơn lẻ chưa chứng minh tránh được ghi đè hoặc bán quá tồn kho.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chọn tag và kiểu kết quả

Một phương thức tìm nhiều sản phẩm trả `List<Product>`. XML nên dùng tag gì và kiểu ánh xạ là Product hay List?

**Hướng trả lời:** dùng `<select>`, ánh xạ mỗi phần tử thành Product bằng `resultMap` hoặc `resultType` phù hợp. Không dùng List làm kiểu của một dòng chỉ để biểu diễn danh sách đầu ra.

### Bài 2 — Diễn giải insert

Sản phẩm có ID 101, `mapper.insert(product)` trả 1. Hai con số biểu diễn điều gì?

**Hướng trả lời:** 101 là khóa sản phẩm do ứng dụng cung cấp trong ví dụ; 1 là số dòng tác động. Chúng không thay thế nhau.

### Bài 3 — Phân biệt setter và SQL

Sau khi đọc Product, gọi `setStock(5)` rồi đóng session mà không gọi update. DB có tự đổi tồn kho không?

**Hướng trả lời:** không. Setter thay đổi đối tượng Java. Cần câu ghi phù hợp và quản lý giao dịch để thay đổi DB.

### Bài 4 — Kiểm tra phạm vi xóa

Vì sao `DELETE FROM product` có thể chạy thành công nhưng vẫn là lỗi nghiêm trọng của chức năng xóa theo ID?

**Hướng trả lời:** SQL hợp lệ không đồng nghĩa đúng nghiệp vụ. Thiếu WHERE khiến phạm vi xóa là toàn bảng thay vì một ID được yêu cầu.

### Bài 5 — Kiểm tra giao dịch

Một luồng insert thành công rồi update thất bại do ràng buộc. Nếu hai thao tác cần thành công cùng nhau, ứng dụng phải làm gì?

**Hướng trả lời:** đặt chúng trong cùng giao dịch phù hợp, rollback khi lỗi và không coi câu insert đã thực thi là đã commit độc lập. Nếu đã commit insert trước đó, rollback giao dịch sau không hủy được lần commit trước.

## 14. Điểm cần ghi nhớ

`<select>`, `<insert>`, `<update>` và `<delete>` mô tả những loại thao tác khác nhau trong Mapper XML. Hãy nối đúng namespace/ID với phương thức Java, bind giá trị qua `#{...}`, ánh xạ kết quả đọc và diễn giải số dòng ghi theo hợp đồng.

Với mỗi statement, cần trả lời được **nó nhận dữ liệu gì, tác động những dòng nào, trả về điều gì và thuộc giao dịch nào**. Những câu hỏi này giúp CRUD XML trở thành một lớp truy cập dữ liệu rõ ràng, có thể kiểm thử và mở rộng nhất quán.
