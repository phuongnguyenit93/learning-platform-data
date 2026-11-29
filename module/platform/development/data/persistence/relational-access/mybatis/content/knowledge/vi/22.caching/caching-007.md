# Chia sẻ vùng cache bằng cache-ref

Trong MyBatis, cache cấp hai thường được khai báo theo namespace mapper. Cách tổ chức này dễ hiểu khi một mapper chịu trách nhiệm cho cả đọc và ghi dữ liệu. Tuy nhiên, ứng dụng có thể tách truy vấn đọc sang `ProductReadMapper` và thao tác cập nhật sang `ProductWriteMapper`. Nếu hai mapper có hai cache độc lập, cập nhật qua mapper ghi không tự vô hiệu hóa kết quả đã lưu ở mapper đọc.

`<cache-ref>` cho phép một namespace tham chiếu vùng cache đã được khai báo ở namespace khác. Các mapper liên quan dùng chung vùng lưu trữ và cùng phạm vi vô hiệu hóa. Đây là một công cụ tổ chức cache cấp hai theo quan hệ dữ liệu, đồng thời vẫn giữ cách chia mapper phù hợp với ứng dụng Java.

## 1. Vấn đề: chia mapper không đồng nghĩa chia dữ liệu

Giả sử hệ thống có hai namespace:

```text
example.product.ProductReadMapper
    findById(id)
    findByCategory(categoryId)

example.product.ProductWriteMapper
    updatePrice(id, price)
    deleteById(id)
```

Cả hai thao tác trên bảng `product`. Nếu chỉ mapper đọc có `<cache/>`, trình tự sau có thể trả dữ liệu cũ:

1. Session A gọi `ProductReadMapper.findById(10)` và công bố kết quả vào cache cấp hai.
2. Session B cập nhật giá qua `ProductWriteMapper.updatePrice(10, ...)`, rồi commit.
3. Session C gọi lại `ProductReadMapper.findById(10)`.
4. Cache của namespace đọc vẫn có mục cũ, vì lệnh ghi ở namespace khác không tự biết phải xóa vùng đó.

MyBatis không phân tích SQL để xây dựng đồ thị phụ thuộc giữa bảng và cache. Cùng đọc hoặc ghi một bảng không tự động làm hai mapper chia sẻ cơ chế vô hiệu hóa.

Một cách giải quyết là cho mapper ghi tham chiếu cache của mapper đọc.

## 2. Cú pháp và ý nghĩa

Namespace sở hữu khai báo `<cache/>`:

```xml
<mapper namespace="example.product.ProductReadMapper">
    <cache/>

    <!-- Các statement đọc dữ liệu sản phẩm. -->
</mapper>
```

Namespace tham chiếu khai báo `<cache-ref>`:

```xml
<mapper namespace="example.product.ProductWriteMapper">
    <cache-ref namespace="example.product.ProductReadMapper"/>

    <!-- Các statement ghi dữ liệu sản phẩm. -->
</mapper>
```

Giá trị `namespace` trong `cache-ref` là namespace đầy đủ của mapper sở hữu cache, không phải đường dẫn file XML, tên bảng hoặc tên phương thức.

```text
ProductReadMapper  ---- khai báo ----> Vùng cache R
                                         ^
                                         |
ProductWriteMapper ---- cache-ref --------+
```

Các statement ở mapper tham chiếu được liên kết với cùng đối tượng cache đã cấu hình. Đây không phải thao tác sao chép nội dung từ một cache sang cache khác.

Hệ quả:

- Truy vấn có dùng cache ở các namespace liên quan cùng lưu kết quả vào vùng R.
- Lệnh ghi có yêu cầu `flushCache` ở các namespace liên quan tác động tới vùng R.
- Chính sách kích thước, loại bỏ, thời gian xóa và chế độ đọc/ghi được cấu hình tại namespace sở hữu.
- Các namespace vẫn có ID statement riêng và vẫn được gọi độc lập qua mapper interface.

## 3. Chia sẻ vùng cache không có nghĩa chia sẻ mọi khóa truy vấn

Khóa cache của MyBatis bao gồm ID đầy đủ của mapped statement, SQL thực tế, tham số và các thông tin liên quan như `RowBounds`.

Ví dụ hai statement sau có cùng SQL và cùng tham số:

```text
example.product.ProductReadMapper.findById
example.product.ProductReportMapper.findById
```

Ngay cả khi hai namespace cùng dùng vùng R, chúng vẫn có các khóa khác nhau do ID statement khác nhau. Chạy truy vấn ở mapper thứ nhất không bảo đảm mapper thứ hai lấy ngay kết quả của truy vấn đó từ cache.

Lợi ích quan trọng của `cache-ref` là chia sẻ vùng lưu trữ và phạm vi vô hiệu hóa. Nó không chuẩn hóa các câu SQL giống nhau thành cùng một khóa.

```text
Vùng cache R
  |
  +-- khóa: ProductReadMapper.findById + id=10
  |       -> kết quả truy vấn đọc
  |
  +-- khóa: ProductReportMapper.findById + id=10
          -> kết quả truy vấn báo cáo
```

Khi vùng R bị xóa, cả hai mục đều bị ảnh hưởng, dù chúng đến từ hai statement khác nhau.

## 4. Ví dụ đầy đủ: tách mapper đọc và ghi

### 4.1. Dữ liệu và đối tượng kết quả

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);

INSERT INTO product(id, name, price)
VALUES (20, 'Chuot', 150000.00);
```

Cache XML mặc định dùng chế độ đọc/ghi với cơ chế tuần tự hóa. Bean trong ví dụ triển khai `Serializable`:

```java
package example.product;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private long id;
    private String name;
    private BigDecimal price;

    public long getId() {
        return id;
    }

    public void setId(long id) {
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
}
```

Nếu đối tượng kết quả có bean con hoặc collection chứa đối tượng khác, cần đánh giá cả đồ thị được tuần tự hóa, không chỉ class gốc.

### 4.2. Mapper interface

```java
package example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductReadMapper {
    Product findById(@Param("id") long id);
}
```

```java
package example.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductWriteMapper {
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

### 4.3. XML sở hữu cache

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductReadMapper">
    <cache eviction="LRU"
           size="512"
           readOnly="false"/>

    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById"
            resultMap="productResult"
            useCache="true">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

`size="512"` giới hạn số mục trong vùng cache chung, không phải 512 mục riêng cho mỗi namespace tham chiếu và cũng không phải 512 hàng dữ liệu.

### 4.4. XML tham chiếu cache

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductWriteMapper">
    <cache-ref namespace="example.product.ProductReadMapper"/>

    <update id="updatePrice" flushCache="true">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

`flushCache=true` là mặc định của `update`, nhưng được ghi rõ trong ví dụ để thể hiện ý định. Mapper chỉ có statement ghi vẫn có thể cần `cache-ref`, vì lệnh ghi phải biết vùng cache nào cần vô hiệu hóa.

Không khai báo thêm một cache riêng ở mapper ghi nếu mục tiêu là dùng chung cache của mapper đọc. Chính sách cache được quyết định ở namespace sở hữu, còn mapper ghi chỉ tham chiếu tới đó.

### 4.5. Đăng ký cả hai mapper

Ví dụ phần cấu hình MyBatis:

```xml
<configuration>
    <settings>
        <setting name="cacheEnabled" value="true"/>
    </settings>

    <!-- environments hoặc datasource được cấu hình theo ứng dụng. -->

    <mappers>
        <mapper resource="example/product/ProductReadMapper.xml"/>
        <mapper resource="example/product/ProductWriteMapper.xml"/>
    </mappers>
</configuration>
```

Đây là phần cấu hình minh họa việc đăng ký mapper, cần bổ sung datasource hoặc môi trường theo ứng dụng thực tế. MyBatis có cơ chế giải quyết các tham chiếu cấu hình chưa hoàn tất trong quá trình xây dựng, nhưng mapper sở hữu cuối cùng vẫn phải được nạp và phải có cache hợp lệ. Không nên phụ thuộc vào việc một file tồn tại trên đĩa mà không được đăng ký.

Nếu ứng dụng đặt `cacheEnabled=false`, việc khai báo `cache-ref` không tự bật lại cache cấp hai. Cache cục bộ của session vẫn là một cơ chế riêng.

## 5. Theo dõi vòng đời bằng các session độc lập

Đoạn code sau giả định factory đã được cấu hình với hai mapper trên. Để quan sát rõ, bắt đầu khi cache chưa có dữ liệu, không có tiến trình khác sửa bảng, và dùng các session mới ở từng giai đoạn.

### 5.1. Nạp và công bố kết quả đọc

```java
try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionA.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L); // SELECT từ cơ sở dữ liệu.

    System.out.println(product.getPrice()); // 350000.00
    sessionA.commit(); // Công bố kết quả cache đang chờ.
}
```

Kết quả được đưa vào cache cấp hai theo cơ chế cache giao dịch. Trong ví dụ, gọi `commit()` rõ ràng để tạo ranh giới công bố dễ kiểm tra.

### 5.2. Đọc lại từ session khác

```java
try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionB.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 350000.00
}
```

Nếu mục còn trong cache, B có thể không phát SQL. Vì A và B là hai session khác nhau, B không sử dụng cache cục bộ của A.

### 5.3. Ghi qua mapper tham chiếu

```java
try (SqlSession sessionC = sqlSessionFactory.openSession()) {
    ProductWriteMapper mapper = sessionC.getMapper(ProductWriteMapper.class);

    int affectedRows = mapper.updatePrice(
            10L,
            new BigDecimal("390000.00"));

    if (affectedRows != 1) {
        throw new IllegalStateException("Không cập nhật đúng một sản phẩm");
    }

    sessionC.commit();
}
```

C có lệnh ghi yêu cầu xóa cache và statement đó được liên kết tới vùng R thông qua `cache-ref`. Khi giao dịch cache hoàn tất, vùng dùng chung bị vô hiệu hóa.

Việc xóa ở vùng dùng chung không nên được hiểu là diễn ra tức thì trên toàn bộ hệ thống ngay khi Java vừa gọi `updatePrice`. MyBatis quản lý thao tác cache cùng vòng đời giao dịch; đường commit và rollback phải được xử lý đúng.

### 5.4. Đọc sau khi ghi đã commit

```java
try (SqlSession sessionD = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionD.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 390000.00
}
```

Nếu chưa có truy vấn khác nạp lại mục đó, D phải chạy SQL để lấy kết quả mới. Điểm quan trọng là lệnh ghi thuộc namespace khác vẫn vô hiệu hóa được cache của mapper đọc vì chúng cùng tham chiếu vùng R.

Trong tích hợp Spring, ranh giới commit và rollback do transaction manager quản lý. Không mang các lệnh `commit()` thủ công ở ví dụ `SqlSession` thuần sang `SqlSessionTemplate` do Spring quản lý.

## 6. Vô hiệu hóa theo vùng, không theo từng hàng

Giả sử vùng R đang giữ:

```text
findById(10)
findById(20)
findByCategory(5)
countAvailableProducts()
```

Khi `updatePrice(10, ...)` có `flushCache=true` hoàn tất giao dịch, MyBatis không tự tính rằng chỉ mục `findById(10)` bị ảnh hưởng. Vùng cache liên quan được xóa theo cơ chế chung; các mục cho sản phẩm 20 hoặc thống kê cũng có thể phải nạp lại.

Ưu điểm là cơ chế đơn giản và dễ bảo đảm hơn trong trường hợp nhiều truy vấn phụ thuộc cùng tập dữ liệu. Chi phí là các truy vấn không trực tiếp liên quan tới hàng vừa sửa cũng mất kết quả đã cache.

Vì vậy, việc gom namespace vào cùng vùng cần dựa vào quan hệ dữ liệu và tần suất ghi:

| Cách tổ chức | Lợi ích | Chi phí cần đánh giá |
|---|---|---|
| Một mapper đọc/ghi và một cache | Ít tham chiếu, phạm vi dễ nhìn | Mapper có thể trở nên lớn |
| Nhiều mapper dùng chung một vùng | Vẫn tách trách nhiệm, ghi vô hiệu hóa chung | Một lệnh ghi làm nhiều nhóm truy vấn mất cache |
| Nhiều vùng độc lập | Giảm ảnh hưởng giữa dữ liệu độc lập | Dễ sai nếu các vùng thực sự phụ thuộc cùng dữ liệu |
| Không dùng cache cấp hai ở nhóm truy vấn | Tránh một nguồn dữ liệu cũ trong cache này | Tăng nhu cầu truy vấn cơ sở dữ liệu |

Không gom toàn bộ mapper của ứng dụng vào một vùng chỉ để tránh phân tích phụ thuộc. Một bảng được ghi thường xuyên có thể làm mất phần lớn lợi ích cache của các nhóm dữ liệu ít thay đổi.

## 7. `cache-ref` không thay thế các thuộc tính statement

| Cấu hình | Tác động khi các mapper cùng vùng |
|---|---|
| `useCache=true` trên `select` | Cho phép truy vấn dùng cache cấp hai chung |
| `useCache=false` trên `select` | Bỏ qua đọc/ghi cấp hai cho truy vấn đó; cache cục bộ vẫn có thể hoạt động |
| `flushCache=true` trên `select` | Truy vấn yêu cầu xóa cache liên quan trước đường xử lý tương ứng |
| `flushCache=true` trên lệnh ghi | Yêu cầu vô hiệu hóa vùng chung theo vòng đời giao dịch |
| `flushCache=false` trên lệnh ghi | Bỏ yêu cầu xóa cấp hai của statement, có thể để lại kết quả cũ |

Một lệnh ghi không cần “dùng cache kết quả” để có tác động tới cache. `cache-ref` liên kết statement với vùng cần quản lý; `flushCache` quyết định yêu cầu xóa liên quan.

Không tắt `flushCache` cho lệnh ghi chỉ để giữ tỷ lệ cache hit cao. Nếu statement đó thay đổi dữ liệu mà truy vấn trong vùng đang lưu, kết quả cũ có thể tiếp tục được phục vụ.

## 8. Những phạm vi mà cache-ref không tự xử lý

### 8.1. Cache cục bộ của session khác

Giả sử session A đã đọc một sản phẩm và giữ kết quả trong cache cục bộ. Session B cập nhật qua mapper có `cache-ref` rồi commit.

Việc vùng cấp hai bị xóa không phát thông báo để xóa cache cục bộ của mọi session đang mở. A có thể vẫn dùng lại kết quả cục bộ, tùy luồng gọi và cấu hình. Đồng thời, một truy vấn thực sự đi tới cơ sở dữ liệu còn chịu ảnh hưởng của mức cô lập giao dịch.

Để kiểm tra vô hiệu hóa cấp hai, dùng session đọc mới sau commit. Để thiết kế nghiệp vụ đồng thời, phải xem cả vòng đời session, mức cô lập, khóa hoặc kiểm tra phiên bản khi cần.

### 8.2. SQL chạy ngoài các mapper liên quan

Các nguồn sau không tự được kết nối vào vùng R chỉ nhờ có `cache-ref`:

- JDBC trực tiếp không đi qua mapped statement đã liên kết.
- Ứng dụng khác ghi vào cùng bảng.
- Tác vụ ETL, công cụ quản trị hoặc script vận hành.
- Mapper thứ ba không tham gia vùng chung nhưng vẫn thay đổi dữ liệu liên quan.

Nếu các đường ghi đó tồn tại, cần một chiến lược nhất quán phù hợp: kiểm soát đường ghi, phát sự kiện vô hiệu hóa, dùng triển khai cache có cơ chế thích hợp, hoặc không bật cấp hai cho những truy vấn đó.

Khai báo `flushInterval` có thể giới hạn thời gian giữ cache theo cơ chế của cache, nhưng không tạo vô hiệu hóa ngay sau mỗi lần dữ liệu thay đổi.

### 8.3. Nhiều SqlSessionFactory hoặc nhiều instance

Với cache mặc định trong bộ nhớ, tham chiếu cache được giải quyết trong cấu hình MyBatis tương ứng. Hai `SqlSessionFactory` độc lập hoặc hai JVM không tự chia sẻ cùng vùng chỉ vì XML có cùng namespace.

Nếu triển khai nhiều instance ứng dụng, cần đánh giá cache thực sự nằm ở đâu và cách đồng bộ vô hiệu hóa. `cache-ref` chỉ giải quyết quan hệ giữa các mapper trong cấu hình; nó không tự triển khai cơ chế phân tán.

### 8.4. ResultMap và SQL fragment

`cache-ref` không nhập toàn bộ định nghĩa mapper khác vào namespace hiện tại. Nếu muốn dùng lại `resultMap` hoặc SQL fragment, cần tham chiếu đúng định danh của chúng bằng cơ chế riêng, chẳng hạn `resultMap="example.product.ProductReadMapper.productResult"` khi cấu hình cho phép và định nghĩa đã được nạp.

Dùng chung cache cũng không làm `ProductWriteMapper` có thêm phương thức `findById` của `ProductReadMapper`. Mapper interface và mapped statement vẫn phải khớp theo namespace, ID và chữ ký tương ứng.

## 9. Cấu hình annotation tương ứng

Khi sử dụng mapper bằng annotation, có thể dùng `@CacheNamespace` ở mapper sở hữu và `@CacheNamespaceRef` ở mapper tham chiếu:

```java
@CacheNamespace
public interface ProductReadMapper {
    @Select("SELECT id, name, price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

```java
@CacheNamespaceRef(ProductReadMapper.class)
public interface ProductWriteMapper {
    @Update("UPDATE product SET price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

Các annotation nằm trong `org.apache.ibatis.annotations`. Với bean có tên thuộc tính trùng tên cột như ví dụ, ánh xạ đơn giản có thể hoạt động theo quy tắc tự động; ánh xạ phức tạp vẫn nên được khai báo rõ.

Đây là cách cấu hình thay thế cho ví dụ XML, không phải yêu cầu khai báo đồng thời hai bộ định nghĩa giống nhau. Nếu ứng dụng kết hợp annotation và XML, hãy xác định rõ nơi sở hữu cache và kiểm tra cấu hình thực tế để tránh tạo định nghĩa cạnh tranh hoặc tham chiếu sai namespace.

## 10. Kiểm thử hành vi chia sẻ cache

Không chỉ kiểm tra ứng dụng khởi động thành công. Một cấu hình `cache-ref` đúng về cú pháp vẫn có thể không giải quyết đủ các đường ghi thực tế.

### 10.1. Phép thử chính

Dùng dữ liệu ban đầu cố định và một factory/cache sạch:

1. Session A gọi `ProductReadMapper.findById(10)` rồi commit để công bố cache.
2. Session B gọi lại cùng statement; xác minh không có thêm `SELECT` qua JDBC nếu mục còn hợp lệ.
3. Session C gọi `ProductWriteMapper.updatePrice(10, ...)` rồi commit.
4. Session D mới gọi `ProductReadMapper.findById(10)`.
5. Xác minh có truy vấn nạp lại và giá mới đúng với dữ liệu đã commit.

Có thể dùng log SQL khi phát triển hoặc bộ đếm quanh datasource trong kiểm thử tích hợp. Đếm lời gọi phương thức mapper không phản ánh số lượt truy vấn thật.

### 10.2. Các tình huống bổ sung

| Tình huống | Kết quả cần quan sát |
|---|---|
| Bỏ `cache-ref` khỏi mapper ghi | Có thể tái hiện dữ liệu cũ ở mapper đọc sau ghi |
| Cache có cả `id=10` và `id=20`, ghi vào 10 | Vùng bị xóa; mục của 20 cũng có thể phải nạp lại |
| Cùng SQL nhưng khác namespace/statement ID | Không mặc định dùng chung một khóa kết quả |
| Lệnh ghi rollback | Dữ liệu chưa commit không được công bố thành kết quả hợp lệ |
| Một mapper ghi khác không tham gia vùng | Có thể xuất hiện đường cập nhật không vô hiệu hóa cache |
| Session đọc đã tồn tại trước commit của writer | Tách ảnh hưởng của cache cục bộ khỏi cấp hai |
| Chạy bằng hai factory độc lập | Không giả định cache mặc định của chúng được đồng bộ |
| Một đối tượng con không hỗ trợ tuần tự hóa | Có thể gặp lỗi khi công bố hoặc truy xuất cache mặc định |

Kiểm thử rollback nên kiểm tra cả dữ liệu trong cơ sở dữ liệu và giá trị đọc lại bằng session mới. Không suy ra tính đúng chỉ từ việc có hay không có thêm SQL.

## 11. Chẩn đoán lỗi cấu hình

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Lỗi tham chiếu cache chưa giải quyết được | Namespace có chính xác không; mapper sở hữu đã được nạp và đã khai báo cache chưa |
| Chạy được nhưng đọc vẫn cũ sau ghi | Statement ghi có cùng vùng không; có tắt `flushCache` không; giao dịch đã commit chưa |
| Ghi xong, đọc mới nhưng session cũ vẫn thấy cũ | Kiểm tra cache cục bộ và mức cô lập giao dịch |
| Không thấy cấp hai hoạt động | `cacheEnabled`, khai báo cache, `useCache`, ranh giới công bố và điều kiện loại bỏ cache |
| Cache bị xóa quá thường xuyên | Vùng chung có chứa nhóm dữ liệu được ghi thường xuyên không |
| Một namespace có vẻ chiếm hết dung lượng | `size` áp dụng cho cả vùng; xem số khóa và kích thước kết quả của từng statement |
| Nhiều instance cho kết quả khác nhau | Xác định triển khai cache và cách đồng bộ giữa các tiến trình |

Nên tham chiếu trực tiếp tới namespace sở hữu cache rõ ràng. Tránh tạo các chuỗi tham chiếu khó theo dõi hoặc vòng tham chiếu không có namespace nào thực sự khai báo cache. Những cấu hình đó làm việc giải quyết tham chiếu và bảo trì khó hơn mà không tạo thêm lợi ích về tính nhất quán.

## 12. Cách lựa chọn vùng dùng chung

Một vùng cache phù hợp cần bao phủ các đường ghi ảnh hưởng tới kết quả trong vùng, đồng thời có chi phí vô hiệu hóa chấp nhận được. Với sản phẩm, có thể cần xem cả cập nhật giá, tên, trạng thái và danh mục; với truy vấn join, cần xem thêm các bảng liên quan.

Nếu một truy vấn kết hợp dữ liệu từ nhiều nhóm có tần suất thay đổi rất khác nhau, việc gắn tất cả vào cùng vùng có thể làm cache ít hiệu quả. Khi đó, hãy cân nhắc tách truy vấn, không cache truy vấn tổng hợp đó hoặc dùng cơ chế cache ở tầng ứng dụng với chính sách khóa và vô hiệu hóa rõ hơn.

`cache-ref` phát huy tác dụng khi ứng dụng muốn tách mapper nhưng vẫn quản lý một vùng dữ liệu chung. Để dùng đúng, cần theo dõi ba điều cùng lúc: namespace nào sở hữu cache, những statement ghi nào có thể làm kết quả cũ đi và giao dịch nào chịu trách nhiệm công bố việc vô hiệu hóa.