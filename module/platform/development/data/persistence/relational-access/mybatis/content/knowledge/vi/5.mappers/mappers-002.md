# Namespace XML và tên đầy đủ của Mapper interface

## Mục tiêu bài học

Một phương thức Mapper và một câu SQL trong XML được liên kết bằng định danh. Nếu định danh không khớp, ứng dụng có thể tạo được factory hoặc lấy được Mapper proxy nhưng vẫn thất bại khi gọi phương thức. Hiểu `namespace` giúp bạn nối đúng hợp đồng Java với câu SQL mà MyBatis cần thực thi.

Trong chương **Mapper** của module **MYBATIS**, bài này giải thích quan hệ giữa namespace XML, tên đầy đủ của interface, ID câu lệnh và tài nguyên trên classpath. Đây là nền để chủ động viết SQL trong Java, truyền tham số và ánh xạ kết quả nhất quán trước khi mở rộng sang `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Viết đúng namespace tương ứng với một Mapper interface.
- Xác định ID đầy đủ của một mapped statement.
- Phân biệt đường dẫn XML, tên interface, ID phương thức và tên tham số.
- Chọn cách đăng ký tài nguyên hoặc interface phù hợp.
- Chẩn đoán lỗi thiếu statement, namespace sai và tài nguyên chưa được đóng gói.
- Đổi package hoặc tên phương thức mà không bỏ sót liên kết XML.

## 1. Namespace là phần định danh của Mapper XML

Một Mapper XML có phần tử gốc `<mapper>` với thuộc tính `namespace`:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
    <select id="findById" resultType="vn.example.catalog.Product">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Trong ví dụ, định danh đầy đủ của câu lệnh là:

```text
vn.example.catalog.ProductMapper.findById
```

Có thể nhớ công thức:

```text
ID mapped statement = namespace + "." + id câu lệnh
```

`namespace` tạo không gian tên để các Mapper có thể sử dụng cùng một tên phương thức mà không đụng ID đầy đủ:

```text
vn.example.catalog.ProductMapper.findById
vn.example.customer.CustomerMapper.findById
```

Hai statement trên khác nhau dù cùng có ID cục bộ `findById`. Ngược lại, hai định nghĩa cùng tạo ra một ID đầy đủ sẽ gây xung đột thay vì trở thành hai câu SQL độc lập.

Namespace không phải tên bảng, schema DB hoặc Java package đơn thuần. Trong mô hình dùng Mapper interface, nó định danh đúng interface mà XML phục vụ.

## 2. Tên đầy đủ của interface được hình thành như thế nào?

Xét interface:

```java
package vn.example.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

Tên đơn giản là `ProductMapper`. Tên đầy đủ, thường gọi FQCN, là:

```text
vn.example.catalog.ProductMapper
```

Namespace tương ứng phải dùng đúng tên đầy đủ đó:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

Những chuỗi sau không thay thế được cho tên interface trong cách liên kết này:

```text
ProductMapper
vn.example.catalog
vn/example/catalog/ProductMapper.xml
product
productMapper
```

Chúng lần lượt có thể là tên lớp ngắn, package, đường dẫn tài nguyên, tên bảng hoặc tên bean. Đó là những loại tên khác nhau.

Khi cần xác nhận tên lớp mà chương trình đang sử dụng, có thể xem:

```java
System.out.println(ProductMapper.class.getName());
```

Với interface top-level trong ví dụ, kết quả là `vn.example.catalog.ProductMapper`. Không rút gọn namespace chỉ vì mã Java đã import interface hoặc vì ứng dụng dùng một tên bean ngắn hơn.

## 3. Phương thức Java được nối với statement ra sao?

Đối với phương thức Mapper thông thường được khai báo trực tiếp trên interface, có thể hình dung:

```mermaid
flowchart TD
    A[mapper.findById với id bằng 101] --> B[Mapper proxy]
    B --> C[Interface: vn.example.catalog.ProductMapper]
    C --> D[Phương thức: findById]
    D --> E[Định danh đầy đủ của statement]
    E --> F[SqlSession tìm mapped statement]
    F --> G[Bind id và thực thi SQL]
    G --> H[Ánh xạ kết quả về Product]
```

Các phần cần khớp:

| Thành phần | Java hoặc XML | Vai trò |
| --- | --- | --- |
| Interface | `vn.example.catalog.ProductMapper` | Định danh hợp đồng Mapper |
| Namespace | `vn.example.catalog.ProductMapper` | Liên kết XML với hợp đồng đó |
| Tên phương thức | `findById` | Tên thao tác cần tìm |
| ID câu lệnh | `findById` | ID cục bộ trong namespace |
| Tên tham số | `id` | Liên kết với `#{id}` trong SQL |
| Kiểu kết quả | `Product` | Hợp đồng kết quả ở phía Java |

Namespace đúng không tự bảo đảm mọi phần còn lại đúng. Có statement nhưng tên tham số không khớp vẫn có thể lỗi bind; SQL thực thi được nhưng ánh xạ sai vẫn có thể tạo đối tượng thiếu dữ liệu.

### 3.1. ID không bao gồm chữ ký phương thức

MyBatis không dùng chuỗi gồm kiểu tham số và kiểu trả về để tạo ID statement cho các phương thức Mapper thông thường. Ví dụ, không có hai ID riêng được tự sinh như sau:

```text
ProductMapper.findById(long)
ProductMapper.findById(String)
```

Vì vậy, không nên thiết kế hai câu SQL khác nhau chỉ dựa vào overload cùng tên:

```java
Product findById(long id);
Product findById(String externalId);
```

Hai phương thức vẫn hướng tới tên statement `findById` trong namespace tương ứng. Nếu nhu cầu truy vấn khác nhau, đặt tên rõ nghĩa:

```java
Product findById(@Param("id") long id);
Product findByExternalId(@Param("externalId") String externalId);
```

Sau đó khai báo hai statement có ID khác nhau. Điều này cũng giúp người đọc phân biệt ý nghĩa đầu vào mà không cần suy luận theo overload.

### 3.2. Không gắn package khác vào ID cục bộ

Trong một Mapper XML, hãy khai báo ID cục bộ rõ ràng:

```xml
<select id="findById" resultType="vn.example.catalog.Product">
```

Không cố tạo namespace khác bằng cách đặt ID kiểu `other.mapper.findById` bên trong XML hiện tại. Namespace của phần tử gốc mới là nơi xác định không gian tên; ID khai báo sai cách có thể bị từ chối khi phân tích Mapper.

## 4. Ví dụ đầy đủ: interface và Mapper XML

### 4.1. Bảng dữ liệu thực hành

Ví dụ dùng bảng tối giản và ID được cấp sẵn:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

INSERT INTO product (id, name) VALUES (101, 'Ban phim');
```

Các SQL này dành cho DB thử nghiệm đã kết nối phù hợp. Không cần có cơ chế sinh khóa để quan sát quan hệ namespace và phương thức.

### 4.2. JavaBean nhận kết quả

```java
package vn.example.catalog;

public class Product {
    private Long id;
    private String name;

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
}
```

### 4.3. Interface có hai phương thức

```java
package vn.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findByName(@Param("name") String name);
}
```

### 4.4. Tài nguyên Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findByName" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE name = #{name}
        ORDER BY id
    </select>
</mapper>
```

Các định danh quan trọng sau khi nạp:

```text
Statement: vn.example.catalog.ProductMapper.findById
Statement: vn.example.catalog.ProductMapper.findByName
ResultMap: vn.example.catalog.ProductMapper.productResult
```

`productResult` là ID của ánh xạ kết quả, không cần có phương thức Java tên `productResult`. Chỉ các statement được gọi qua phương thức Mapper tương ứng mới cần liên kết tên thao tác đó.

### 4.5. Gọi Mapper qua session

Với `SqlSessionFactory factory` đã được cấu hình nguồn dữ liệu và nạp Mapper:

```java
try (SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(101L);
    List<Product> products = mapper.findByName("Ban phim");

    if (product == null) {
        throw new IllegalStateException("Không tìm thấy sản phẩm mẫu");
    }
    System.out.println(product.getName());
    System.out.println(products.size());
}
```

Các kiểu session thuộc `org.apache.ibatis.session`; `List` thuộc `java.util`. Đoạn gọi chỉ đọc dữ liệu, không trình bày bootstrap nguồn dữ liệu hay thao tác ghi.

Mapper lấy từ session thông thường gắn với vòng đời session đó. Không giữ proxy này để gọi sau khi session đã đóng và không chia sẻ session tùy ý giữa nhiều thread.

## 5. Đường dẫn XML và namespace là hai thông tin khác nhau

Một cách đặt tài nguyên phổ biến:

```text
src/main/java/
  vn/example/catalog/Product.java
  vn/example/catalog/ProductMapper.java

src/main/resources/
  vn/example/catalog/ProductMapper.xml
```

Sau khi đóng gói, tài nguyên cần có trên classpath với tên:

```text
vn/example/catalog/ProductMapper.xml
```

Đối chiếu ba cách viết:

| Giá trị | Ví dụ | Dùng ở đâu? |
| --- | --- | --- |
| Tên đầy đủ interface | `vn.example.catalog.ProductMapper` | Namespace, đăng ký theo class, tham chiếu Java |
| Đường dẫn tài nguyên | `vn/example/catalog/ProductMapper.xml` | Thuộc tính `resource` hoặc API đọc tài nguyên |
| ID đầy đủ statement | `vn.example.catalog.ProductMapper.findById` | Tra cứu hoặc gọi bằng API statement ID |

Đường dẫn dùng dấu `/`, tên lớp dùng dấu `.`, còn ID statement thêm tên thao tác sau namespace. Không hoán đổi ba chuỗi này.

### 5.1. XML có thể nằm ở đường dẫn khác

Nếu đăng ký tài nguyên tường minh, XML có thể nằm tại:

```text
sql/catalog-product.xml
```

Namespace bên trong vẫn có thể là:

```xml
<mapper namespace="vn.example.catalog.ProductMapper">
```

Việc đổi vị trí tài nguyên không bắt buộc đổi tên interface. Nhưng cấu hình đăng ký phải trỏ đúng vị trí mới và tài nguyên phải được đóng gói vào runtime classpath.

### 5.2. Đường dẫn theo interface phục vụ cơ chế nạp quy ước

Khi đăng ký một interface, MyBatis có cơ chế tìm Mapper XML đồng vị trí theo tên interface, ví dụ `vn/example/catalog/ProductMapper.xml`.

Nếu dựa vào cơ chế đó mà đổi XML thành `sql/catalog-product.xml`, MyBatis không tự tìm khắp classpath để biết tệp nào là của interface. Phải chuyển sang đăng ký tài nguyên rõ ràng hoặc cấu hình cơ chế nạp thích hợp.

Tên tệp trùng interface là quy ước hữu ích cho cách nạp này; namespace mới là liên kết định danh bên trong XML.

## 6. Đăng ký Mapper theo tài nguyên hoặc interface

### 6.1. Đăng ký XML bằng resource

Trong cấu hình MyBatis đã có environment phù hợp:

```xml
<mappers>
    <mapper resource="vn/example/catalog/ProductMapper.xml" />
</mappers>
```

MyBatis phân tích XML và đăng ký các statement. Khi namespace khớp một Mapper interface có thể nạp được, cơ chế nạp XML có thể đăng ký interface tương ứng để dùng qua `getMapper`.

Điều kiện vẫn là namespace chính xác, lớp interface có trên classpath và nội dung XML hợp lệ. Một namespace tùy ý không tự trở thành interface tồn tại trong Java.

### 6.2. Đăng ký theo class

Lựa chọn khác:

```xml
<mappers>
    <mapper class="vn.example.catalog.ProductMapper" />
</mappers>
```

Cách này đăng ký interface, xử lý SQL annotation nếu có và có thể tìm Mapper XML theo đường dẫn quy ước. Với ví dụ dùng XML, hãy giữ tài nguyên đúng vị trí quy ước hoặc nạp nó qua cấu hình phù hợp.

Đăng ký interface không đồng nghĩa tự sinh SQL. Nếu interface không có SQL annotation và XML tương ứng không được nạp, vẫn có thể thiếu mapped statement khi gọi phương thức.

### 6.3. Quét package hoặc đăng ký bằng Java

```xml
<mappers>
    <package name="vn.example.catalog" />
</mappers>
```

Hoặc trong cấu hình Java:

```java
configuration.addMapper(ProductMapper.class);
```

Các cách này cũng cần những statement tương ứng từ annotation hoặc XML. Quét package interface và quét tài nguyên XML ở một đường dẫn bất kỳ là hai việc khác nhau.

Những đoạn trên là các lựa chọn đăng ký, không phải yêu cầu khai báo tất cả cho cùng Mapper. MyBatis có cơ chế theo dõi một số tài nguyên đã nạp, nhưng không nên dựa vào nó để hợp thức hóa nhiều đường cấu hình chồng chéo. Tài nguyên khác nhau cùng định nghĩa một statement vẫn có thể gây xung đột ID.

## 7. Namespace có bắt buộc luôn là tên interface không?

Cần phân biệt hai kiểu sử dụng.

### 7.1. Dùng Mapper interface

Trong cách dùng chính của bài:

```java
ProductMapper mapper = session.getMapper(ProductMapper.class);
Product product = mapper.findById(101L);
```

Namespace phải khớp tên interface để các phương thức tìm đúng statement theo hợp đồng Mapper.

### 7.2. Gọi statement trực tiếp bằng ID

MyBatis cũng cho phép gọi statement qua API chuỗi:

```java
Product product = session.selectOne(
    "vn.example.catalog.ProductMapper.findById",
    101L
);
```

Với tham số đơn ở ví dụ này, giá trị ID được truyền cho statement đọc theo kiểu đơn giản. Khi có nhiều tham số, cần chuẩn bị cấu trúc tham số phù hợp với những tên mà SQL truy cập; không tự có hợp đồng `@Param` từ một phương thức interface không được gọi.

Trong mô hình gọi theo chuỗi, có thể tồn tại namespace không tương ứng một interface Java, chẳng hạn một namespace tập hợp SQL dùng trực tiếp. Nó vẫn định danh statement nhưng không tự hỗ trợ `getMapper` cho một interface khác tên.

Vì vậy, câu “namespace luôn phải là tên interface trong mọi XML MyBatis” quá rộng. Câu đúng cho mục tiêu bài này là: **nếu dùng interface làm hợp đồng gọi Mapper XML, namespace phải khớp tên đầy đủ của interface tương ứng**.

API chuỗi cũng không phải cách né một namespace sai. Nếu thiết kế ứng dụng chọn Mapper interface, hãy sửa liên kết đúng để tiếp tục có kiểm tra kiểu và hợp đồng phương thức rõ ràng.

## 8. Tham chiếu ID trong và ngoài namespace

### 8.1. Tham chiếu cục bộ

Trong cùng XML:

```xml
<resultMap id="productResult" type="vn.example.catalog.Product">
    <id property="id" column="id" />
    <result property="name" column="name" />
</resultMap>

<select id="findById" resultMap="productResult">
    SELECT id, name FROM product WHERE id = #{id}
</select>
```

`resultMap="productResult"` được hiểu theo namespace hiện tại. Bạn không cần lặp lại FQCN cho mọi tham chiếu cục bộ.

### 8.2. Tham chiếu từ namespace khác

Khi chủ động dùng ánh xạ của namespace khác, dùng định danh đầy đủ:

```xml
<select id="findAll"
        resultMap="vn.example.catalog.ProductMapper.productResult">
    SELECT id, name FROM product ORDER BY id
</select>
```

Đoạn này là ví dụ riêng đặt trong một Mapper XML khác. Result map được tham chiếu phải thực sự được nạp vào cùng cấu hình và đáp ứng cấu trúc kết quả truy vấn.

Các mảnh SQL có thể được tham chiếu tương tự qua `<include refid="...">`; quan hệ cache qua `cache-ref` cũng dùng namespace đích. Điều đó làm namespace trở thành một phần của các liên kết cấu hình, không chỉ là dòng trang trí ở đầu XML.

Khi đổi namespace, cần rà lại những tham chiếu đầy đủ này. Đổi tên interface và namespace nhưng quên một `resultMap`, `include` hoặc `cache-ref` ở Mapper khác vẫn có thể gây lỗi.

### 8.3. Namespace không đồng nghĩa một tệp duy nhất

Về mặt tổ chức, có thể nạp nhiều tài nguyên XML đóng góp những ID khác nhau vào cùng namespace. Tuy nhiên, từng ID đầy đủ phải không xung đột và các thành phần liên quan như cache cần được cấu hình nhất quán.

Với dự án học hoặc Mapper thông thường, đặt một interface cùng một XML chính giúp lần theo dễ hơn. Đây là quy ước tổ chức, không nên biến thành kết luận rằng MyBatis luôn buộc một namespace chỉ được có đúng một tệp.

## 9. Kế thừa interface và phương thức đặc biệt

### 9.1. Không suy diễn theo tên tệp khi có kế thừa

Mapper interface có thể kế thừa phương thức từ interface cha. Cơ chế tìm statement còn xem xét quan hệ khai báo và những interface liên quan, nên không thể mô tả mọi trường hợp chỉ bằng “lấy tên lớp khai báo phương thức rồi ghép ID”.

Ví dụ ý tưởng:

```java
public interface ReadMapper<T> {
    T findById(long id);
}

public interface ProductMapper extends ReadMapper<Product> {
}
```

Với một thiết kế generic như vậy, phải xác định namespace thực sự chứa SQL cho từng kiểu cụ thể, kiểu kết quả và cách statement được tìm. Không cho rằng chỉ cần có interface cha là MyBatis tự sinh truy vấn cho bảng `product`.

Khi mới thiết kế Mapper, phương thức nghiệp vụ khai báo rõ trên interface cụ thể thường dễ học và chẩn đoán hơn. Nếu dùng kế thừa, kiểm thử từng phương thức thừa kế trên Mapper thực tế thay vì chỉ xác nhận interface đã đăng ký.

### 9.2. Không phải mọi phương thức đều cần một select cùng tên

Phương thức default trong interface có thể chứa logic Java gọi những phương thức Mapper khác. Các phương thức của `Object` cũng không được hiểu như các truy vấn dữ liệu thông thường.

Vì vậy, quy tắc khớp tên trong bài áp dụng cho các thao tác được ánh xạ tới mapped statement. Không cần tạo SQL tên `toString` chỉ vì proxy có thể nhận lời gọi đó.

## 10. Spring: tên bean và namespace không thay thế nhau

Khi tích hợp Spring, ứng dụng thường quét Mapper rồi inject proxy vào service. Có thể có tên bean như `productMapper`, nhưng namespace XML vẫn là tên interface đầy đủ:

```text
Tên bean có thể là: productMapper
Interface: vn.example.catalog.ProductMapper
Namespace XML: vn.example.catalog.ProductMapper
```

Đổi tên bean không phải cách sửa namespace XML. Tương tự, annotation đánh dấu hoặc cấu hình quét Mapper không tự sửa một tài nguyên XML có namespace sai.

Trong MyBatis thuần, không cần annotation Spring chỉ để gọi `configuration.addMapper(ProductMapper.class)` hoặc đăng ký Mapper qua XML. Khi dùng Spring, quét interface và nạp tài nguyên XML vẫn cần được cấu hình phối hợp đúng.

Nếu ứng dụng có nhiều `SqlSessionFactory`, hãy kiểm tra proxy được gắn với factory nào. Statement tồn tại trong factory A không giúp một proxy đang dùng factory B tìm được SQL tương ứng.

## 11. Chẩn đoán lỗi namespace và statement

### 11.1. Phân biệt các giai đoạn lỗi

| Giai đoạn | Ví dụ sai lệch | Hệ quả có thể gặp |
| --- | --- | --- |
| Đọc cấu hình | Đường dẫn XML sai hoặc tài nguyên không tồn tại | Lỗi nạp tài nguyên |
| Phân tích XML | Namespace không hợp lệ hoặc không khớp namespace được mong đợi | Lỗi xây dựng Mapper |
| Đăng ký interface | Interface chưa có trong registry | Không lấy được Mapper qua `getMapper` |
| Tìm statement | Namespace hoặc ID không khớp phương thức | Lỗi không tìm thấy bound statement |
| Bind tham số | `@Param("id")` nhưng SQL dùng tên khác | Lỗi tìm tham số hoặc lấy thuộc tính |
| Thực thi và ánh xạ | SQL sai, result map sai | Lỗi DB hoặc kết quả không đúng |

Không phải mọi namespace sai đều đợi đến lúc gọi phương thức mới báo lỗi. Nếu XML được nạp với namespace interface đã được mong đợi, sai lệch có thể bị phát hiện ngay khi bootstrap. Với cách nạp khác, triệu chứng có thể xuất hiện ở bước đăng ký hoặc tìm statement.

### 11.2. Kiểm tra bằng định danh đầy đủ

Trong một bước chẩn đoán cấu hình đã khởi tạo:

```java
Configuration configuration = factory.getConfiguration();

boolean mapperRegistered = configuration.hasMapper(ProductMapper.class);
boolean statementRegistered = configuration.hasStatement(
    "vn.example.catalog.ProductMapper.findById"
);

System.out.println("Mapper registered: " + mapperRegistered);
System.out.println("Statement registered: " + statementRegistered);
```

Các kiểu cấu hình thuộc `org.apache.ibatis.session`. Kiểm tra statement có thể yêu cầu MyBatis hoàn tất những phần cấu hình còn chờ giải quyết, nên lỗi tham chiếu cấu hình cũng có thể bộc lộ ở bước này.

Hai kết quả cần được phân biệt. Có interface không chứng minh mọi phương thức đã có statement. Có statement theo một namespace chuỗi cũng không tự chứng minh proxy interface mong muốn đã được đăng ký.

Ưu tiên dùng ID đầy đủ khi chẩn đoán. ID ngắn như `findById` không đủ phân biệt khi nhiều Mapper có cùng thao tác; các ánh xạ tên ngắn nội bộ không phải hợp đồng nên dựa vào để tổ chức ứng dụng.

### 11.3. Quy trình kiểm tra thực tế

1. Lấy tên đầy đủ của đúng interface mà service đang gọi.
2. Đối chiếu namespace XML, bao gồm chữ hoa/chữ thường.
3. Đối chiếu tên phương thức với ID statement.
4. Kiểm tra cách đăng ký Mapper và vị trí tài nguyên thực tế trên classpath.
5. Kiểm tra đúng factory mà proxy/session đang sử dụng.
6. Sau khi statement được tìm thấy, kiểm tra tiếp tham số, SQL và ánh xạ kết quả.

Không sửa JOIN hoặc thay TypeHandler chỉ vì nhận lỗi không tìm thấy statement. Lỗi liên kết định danh phải được giải quyết trước khi phân tích hành vi thực thi SQL.

## 12. Đổi package hoặc đổi tên Mapper an toàn

Giả sử chuyển interface từ:

```text
vn.example.catalog.ProductMapper
```

sang:

```text
vn.example.inventory.ProductMapper
```

Những điểm cần cập nhật theo thiết kế thực tế:

| Thành phần | Thay đổi cần xem xét |
| --- | --- |
| Khai báo package và import Java | Sử dụng tên interface mới |
| Namespace XML | Khớp tên đầy đủ mới |
| Đường dẫn XML | Di chuyển nếu dựa vào nạp theo quy ước interface |
| Đăng ký resource/class/package | Trỏ đúng tài nguyên hoặc vùng quét mới |
| Tham chiếu ID đầy đủ | Cập nhật result map, include, cache-ref hoặc API statement ID có liên quan |
| Cấu hình Spring nhiều factory | Bảo đảm Mapper vẫn gắn đúng factory |
| Kiểm thử | Gọi được các phương thức với dữ liệu mẫu và kết quả mong đợi |

Đổi `findById` thành `findProductById` cũng cần đổi ID statement tương ứng và những chỗ gọi trực tiếp ID đầy đủ. Công cụ refactor Java không phải lúc nào cũng cập nhật mọi chuỗi trong XML hoặc cấu hình.

Kiểm thử có ý nghĩa là mở session hoặc ngữ cảnh tích hợp, gọi từng thao tác đại diện và xác nhận kết quả. Chỉ biên dịch Java hoặc chỉ nhìn XML đúng cú pháp chưa bảo đảm liên kết hai phía còn nguyên vẹn.

## 13. Bài tập tự kiểm tra

### Bài 1 — Viết ID đầy đủ

Interface là `vn.example.order.OrderMapper`, XML có `<select id="findOpenOrders">`. Viết namespace và định danh đầy đủ của statement.

**Hướng trả lời:** namespace là `vn.example.order.OrderMapper`; statement ID là `vn.example.order.OrderMapper.findOpenOrders`.

### Bài 2 — Tìm nhầm lẫn đường dẫn

Một XML nằm tại `sql/orders.xml`, được đăng ký bằng resource, nhưng bên trong dùng namespace `vn.example.order.OrderMapper`. Có bắt buộc đổi namespace thành `sql.orders` không?

**Hướng trả lời:** không. Đường dẫn tài nguyên và namespace có vai trò khác nhau. Đăng ký đúng resource và giữ namespace khớp interface là thiết kế hợp lệ.

### Bài 3 — Phân biệt interface và statement

`getMapper(ProductMapper.class)` thành công nhưng `findByName` báo không tìm thấy statement. Nêu những điểm cần kiểm tra trước tiên.

**Hướng trả lời:** ID `findByName`, namespace XML, tài nguyên có được nạp vào đúng factory không và SQL annotation/XML của phương thức có thực sự tồn tại không. Việc lấy được proxy chưa chứng minh đã đăng ký mọi statement.

### Bài 4 — Xử lý overload

Một interface có hai phương thức `find(long id)` và `find(String name)`. Nhóm muốn khai báo hai `<select id="find">` trong cùng namespace. Thiết kế nào rõ ràng hơn?

**Hướng trả lời:** dùng tên như `findById` và `findByName`, với hai statement ID khác nhau. Chữ ký Java không tạo thêm phần phân biệt overload trong ID SQL thông thường.

### Bài 5 — Xem xét refactor

Sau khi đổi package interface, ứng dụng vẫn giữ namespace cũ nhưng đã cập nhật import Java. Vì sao Java có thể biên dịch được mà ứng dụng vẫn lỗi?

**Hướng trả lời:** compiler kiểm tra tham chiếu Java, còn chuỗi namespace và đăng ký SQL được xử lý khi MyBatis xây dựng hoặc sử dụng cấu hình. Cần cập nhật liên kết XML, tài nguyên và tham chiếu ID liên quan.

## 14. Điểm cần ghi nhớ

Trong mô hình Mapper interface, namespace XML phải khớp tên đầy đủ của interface. ID cục bộ của statement nối với namespace để tạo định danh mà MyBatis tìm khi xử lý lời gọi phương thức.

Hãy phân biệt **tên lớp, đường dẫn tài nguyên, ID statement và tên tham số**. Khi cả bốn được nối đúng trong cùng cấu hình, bạn có một nền tảng rõ ràng để tiếp tục viết SQL, ánh xạ kết quả và quản lý hành vi truy cập dữ liệu của Mapper.
