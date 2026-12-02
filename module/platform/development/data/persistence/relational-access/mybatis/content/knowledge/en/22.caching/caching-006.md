# Bật cache cấp hai theo namespace

Cache cấp hai của MyBatis cho phép nhiều `SqlSession` dùng chung kết quả truy vấn thuộc cùng một vùng cache. Cách bật thông thường là khai báo `<cache/>` trong Mapper XML của namespace cần cache.

Đây là một quyết định ở tầng truy cập dữ liệu: ứng dụng vẫn chủ động viết SQL, còn MyBatis có thể lấy kết quả truy vấn từ cache thay vì thực thi SQL lại. Để sử dụng đúng, cần xác định không chỉ nơi khai báo cache mà còn các đường ghi dữ liệu có trách nhiệm làm sạch cache đó.

## 1. “Theo namespace” có nghĩa gì?

Trong Mapper XML, namespace định danh một nhóm mapped statement:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <!-- Các statement của ProductMapper. -->
</mapper>
```

Khi có `<cache/>`, namespace này có một vùng cache cấp hai gắn với các statement của nó. Nếu dùng Mapper interface, namespace thường là tên đầy đủ của interface tương ứng.

```text
SqlSessionFactory của ứng dụng
    |
    +-- namespace example.catalog.ProductMapper --> cache sản phẩm
    |       ^                              ^
    |       |                              |
    |   SqlSession A                   SqlSession B
    |
    +-- namespace example.account.UserMapper --> cache người dùng riêng
```

Cache không phải bản đồ dùng chung theo tên bảng. Hai namespace cùng truy vấn bảng `product` không tự dùng chung cache hoặc tự thông báo vô hiệu hóa cho nhau.

Với triển khai cache mặc định, vùng cache thuộc cấu hình MyBatis đang được dùng trong tiến trình. Hai tiến trình ứng dụng hoặc hai factory độc lập không mặc nhiên có một bộ nhớ cache chung chỉ vì namespace trùng tên.

## 2. Ba điều kiện cơ bản để một SELECT dùng cache cấp hai

Với truy vấn đọc thông thường, cần đồng thời có:

1. Cơ chế cache của cấu hình MyBatis được bật, thường là `cacheEnabled=true` mặc định.
2. Statement được gắn với một cache, thường qua `<cache/>` của namespace hoặc tham chiếu cache được cấu hình rõ ràng.
3. Statement được phép dùng cache cấp hai, thường là `useCache=true` mặc định của `SELECT`.

Ví dụ cấu hình toàn cục:

```xml
<settings>
    <setting name="cacheEnabled" value="true"/>
</settings>
```

Chỉ khai báo setting này chưa tạo cache cho mọi Mapper. Ngược lại, có `<cache/>` nhưng factory thực tế tắt `cacheEnabled` thì không thể kỳ vọng đường thực thi cấp hai hoạt động.

Các hình thức truy vấn đặc biệt, chẳng hạn truy vấn dùng `ResultHandler` tùy chỉnh, không nên được suy luận như truy vấn trả danh sách thông thường. Bài này dùng các Mapper trả entity hoặc danh sách để làm rõ cơ chế cơ bản.

## 3. Ví dụ bật cache trong một Mapper XML

### 3.1. Model có thể tuần tự hóa

Cache mặc định dùng chế độ đọc/ghi, có cơ chế sao chép kết quả thông qua Java serialization. Các đối tượng trong đồ thị kết quả cần đáp ứng yêu cầu tuần tự hóa.

```java
package example.catalog;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;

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
}
```

Nếu `Product` chứa thêm `Category`, danh sách thuộc tính hoặc đối tượng con khác, chỉ thêm `implements Serializable` cho lớp ngoài cùng chưa đủ. Những đối tượng được tuần tự hóa theo đồ thị đó cũng phải phù hợp.

### 3.2. Mapper interface

```java
package example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

### 3.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.catalog.ProductMapper">

    <cache/>

    <select id="findById" resultType="example.catalog.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>

</mapper>
```

Giả sử Mapper được đăng ký và tài nguyên XML được factory nạp, `findById` có thể dùng cache cấp hai. `updatePrice` có mặc định làm sạch cache của namespace theo ranh giới giao dịch.

Không cần đặt `useCache="true"` cho từng `SELECT` khi chấp nhận giá trị mặc định. Tuy nhiên, viết tường minh có thể hữu ích nếu nhóm muốn thể hiện rõ chính sách ở những statement nhạy cảm.

## 4. Kiểm chứng bằng hai SqlSession khác nhau

Đọc cùng ID hai lần trong một phiên không đủ để chứng minh cache cấp hai hoạt động, vì cache cấp một cũng có thể phục vụ lần đọc sau.

Một thử nghiệm rõ hơn là làm ấm cache trong phiên đầu, hoàn tất giao dịch đọc, rồi mở một phiên mới:

```java
try (SqlSession firstSession = sqlSessionFactory.openSession()) {
    ProductMapper firstMapper = firstSession.getMapper(ProductMapper.class);
    Product product = firstMapper.findById(10L);

    // Công bố các entry đang chờ của giao dịch đọc trong ví dụ này.
    firstSession.commit();
}

try (SqlSession secondSession = sqlSessionFactory.openSession()) {
    ProductMapper secondMapper = secondSession.getMapper(ProductMapper.class);
    Product product = secondMapper.findById(10L);

    // Có thể nhận từ cache cấp hai, dù đây là một SqlSession mới.
    secondSession.commit();
}
```

Giả sử cache ban đầu chưa có entry này, dữ liệu không thay đổi, cùng một factory được sử dụng và entry không bị loại bỏ ở giữa:

- Phiên đầu thực hiện `SELECT` để nạp dữ liệu.
- Sau khi entry được công bố, phiên thứ hai có thể nhận kết quả mà không chạy lại `SELECT`.

Quan sát log SQL hoặc đếm lời gọi JDBC giúp xác nhận đường đi. Phép so sánh `productA == productB` không phù hợp để chứng minh cache hit cấp hai, vì chế độ đọc/ghi mặc định có thể trả các bản sao đối tượng.

## 5. Vì sao phải quan tâm commit và rollback?

MyBatis quản lý cache cấp hai thông qua một tầng cache có hành vi gắn với giao dịch. Một kết quả vừa đọc có thể được giữ ở vùng chờ trước khi được công bố vào cache dùng chung.

```text
Phiên A đọc dữ liệu
    |
    +-- chưa có cache --> chạy SELECT
    |
    +-- giữ kết quả chờ cập nhật cache
    |
    +-- hoàn tất thành công --> công bố entry
    |
Phiên B đọc cùng khóa --> có thể dùng entry đã công bố
```

Một lần rollback tương ứng loại bỏ những cập nhật cache đang chờ, thay vì coi mọi kết quả vừa đọc trong giao dịch đó là dữ liệu đã được công bố thành công.

Không nên hiểu “sau mỗi SELECT, tất cả phiên khác lập tức dùng được kết quả”. Cũng không nên hiểu chỉ lời gọi `commit()` viết tường minh mới có thể công bố entry: cách đóng một phiên chỉ đọc hoặc cách MyBatis-Spring hoàn tất giao dịch còn tham gia vào quá trình này. Ví dụ dùng `commit()` ở trên nhằm tạo một ranh giới rõ ràng để quan sát.

Với Spring, để hạ tầng quản lý commit, rollback và đóng phiên theo giao dịch. Không gọi commit thủ công trên phiên do `SqlSessionTemplate` quản lý để ép cache hoạt động.

## 6. Các giá trị mặc định của `<cache/>`

Khai báo ngắn `<cache/>` sử dụng các chính sách mặc định của cache tích hợp:

| Thuộc tính | Mặc định thường dùng | Ý nghĩa |
|---|---|---|
| `eviction` | `LRU` | Loại bỏ entry ít được dùng gần đây khi cần thu hồi theo giới hạn |
| `size` | `1024` | Giới hạn theo số entry, không phải số byte hay số hàng trong kết quả |
| `flushInterval` | Không đặt | Không có chu kỳ làm sạch theo thời gian nếu không khai báo |
| `readOnly` | `false` | Dùng chế độ đọc/ghi với cơ chế sao chép qua serialization |
| `blocking` | `false` | Không bật cơ chế chặn để điều phối việc nạp cùng một khóa bị thiếu |

Một cấu hình tường minh cho vùng dữ liệu danh mục nhỏ:

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` tính bằng mili giây. Cần hiểu đây là cơ chế làm sạch theo thời gian của cache tích hợp, được kiểm tra khi cache được truy cập; không nên coi nó là một tiến trình nền làm mới dữ liệu chính xác từng giây.

Một entry có thể chứa cả danh sách lớn. Vì vậy, `size="256"` không giới hạn tổng số entity trong bộ nhớ ở mức 256. Cần xem kích thước và độ đa dạng tham số của kết quả thực tế.

`flushInterval` cũng không chủ động chạy lại SQL để nạp dữ liệu. Sau khi bị làm sạch, một yêu cầu phù hợp mới sẽ thực hiện truy vấn và có thể nạp lại cache.

## 7. Đọc/ghi và chỉ đọc: đừng đổi chỉ để tránh lỗi serialization

### 7.1. `readOnly="false"`

Đây là lựa chọn mặc định. Cache có cơ chế sao chép đối tượng để những người đọc khác nhau không dễ chia sẻ đúng một instance Java có thể sửa.

Ưu điểm là giảm nguy cơ một người đọc sửa đối tượng rồi làm thay đổi dữ liệu mà người đọc khác nhận từ cache. Chi phí là serialization và yêu cầu đồ thị đối tượng phù hợp.

Nếu lỗi tuần tự hóa xuất hiện khi hoàn tất giao dịch hoặc khi cache được sử dụng, hãy kiểm tra toàn bộ đồ thị kết quả, không chỉ lớp entity ngoài cùng.

### 7.2. `readOnly="true"`

```xml
<cache readOnly="true"/>
```

Chế độ này có thể trả cùng tham chiếu đối tượng từ cache cho những người đọc khác nhau. Nó phù hợp khi ứng dụng bảo đảm dữ liệu được xem là bất biến và không sửa các đối tượng nhận từ cache.

Tên `readOnly` không cấm SQL `UPDATE` trên bảng và cũng không tự làm JavaBean bất biến. Nếu mã gọi `setName`, thêm phần tử vào danh sách hoặc sửa đối tượng con, dữ liệu cache chia sẻ có thể bị ảnh hưởng.

Không nên chuyển sang `readOnly="true"` chỉ để né yêu cầu `Serializable` mà chưa kiểm soát cách kết quả được sử dụng.

## 8. SELECT tham gia cache và DML làm sạch cache

Các mặc định quan trọng ở mức statement:

| Loại statement | `useCache` theo hành vi thông thường | `flushCache` mặc định |
|---|---|---|
| `SELECT` | Cho phép dùng cache cấp hai khi có cache gắn với statement | `false` |
| `INSERT`, `UPDATE`, `DELETE` | Không phải các câu đọc dùng kết quả cache | `true` |

### 8.1. Bỏ cache cấp hai cho một truy vấn

```xml
<select id="findLivePrice"
        resultType="java.math.BigDecimal"
        useCache="false">
    SELECT price
    FROM product
    WHERE id = #{id}
</select>
```

Truy vấn này không dùng cache cấp hai theo `useCache`. Tuy nhiên, nó vẫn chịu cơ chế cache cấp một trong cùng phiên. Nếu đang điều tra một lần đọc không chạy SQL, cần phân biệt hai tầng.

### 8.2. DML mặc định yêu cầu làm sạch vùng cache liên quan

Trong cùng namespace, lệnh `updatePrice` của ví dụ yêu cầu làm sạch cache. Khi giao dịch ghi commit thành công, các entry cũ thuộc vùng cache đó bị vô hiệu hóa theo cơ chế transactional cache.

```text
Cache ProductMapper đã có giá cũ
    |
    +-- giao dịch ghi chạy updatePrice
    |
    +-- commit --> làm sạch vùng cache liên quan
    |
    +-- lần đọc mới bằng phiên mới --> nạp lại nếu chưa có entry phù hợp
```

Nếu ghi rollback, cần hiểu cả giao dịch cơ sở dữ liệu và những thay đổi cache đang chờ được xử lý theo đường rollback. Không nên tắt `flushCache` trên lệnh ghi chỉ để giữ cache hit, vì rất dễ để lại kết quả cũ.

Việc làm sạch không diễn ra theo từng khóa chính bị cập nhật. Với cache tích hợp thông thường, một lệnh ghi có thể làm sạch cả vùng cache namespace liên quan, kể cả những truy vấn có tham số khác.

## 9. Rủi ro lớn nhất: ghi ở namespace khác

Giả sử `ProductQueryMapper` có `<cache/>` và chứa:

```sql
SELECT id, name, price
FROM product
WHERE id = ?
```

Nhưng cập nhật lại nằm trong `ProductCommandMapper`, một namespace khác:

```sql
UPDATE product
SET price = ?
WHERE id = ?
```

MyBatis không tự phân tích SQL để biết hai statement cùng dùng bảng `product`. Commit ở `ProductCommandMapper` không mặc nhiên làm sạch cache của `ProductQueryMapper`.

Vấn đề tương tự xuất hiện khi một truy vấn cache kết quả `JOIN` nhiều bảng nhưng thao tác ghi các bảng liên quan nằm ở những namespace khác. Ví dụ kết quả sản phẩm chứa tên danh mục có thể vẫn cũ sau khi `CategoryMapper` đổi tên danh mục.

Các hướng thiết kế cần cân nhắc:

- Đặt các statement đọc và ghi cùng miền dữ liệu trong vùng cache có chính sách nhất quán.
- Dùng cơ chế tham chiếu cache khi thật sự cần nhiều namespace cùng chia sẻ một vùng và cùng vô hiệu hóa vùng đó.
- Không bật cache cấp hai cho những truy vấn mà chưa kiểm soát được các đường làm thay đổi dữ liệu đầu vào.
- Nếu dữ liệu được sửa bởi ứng dụng khác, JDBC ngoài MyBatis hoặc tác vụ nền, cần có chiến lược vô hiệu hóa bổ sung phù hợp.

Một khoảng làm sạch theo thời gian có thể giới hạn thời gian giữ dữ liệu cũ trong một số luồng, nhưng không thay thế bảo đảm tính đúng đắn khi nghiệp vụ yêu cầu dữ liệu cập nhật ngay.

## 10. Khai báo bằng annotation khi dùng Mapper annotation

Với một Mapper định nghĩa SQL bằng annotation, có thể khai báo cache bằng `@CacheNamespace`:

```java
package example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.CacheNamespace;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

@CacheNamespace(size = 256, readWrite = true)
public interface ProductMapper {
    @Select("SELECT id, name, price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);

    @Update("UPDATE product SET price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

Ở annotation, tên thuộc tính là `readWrite`; `readWrite=true` tương ứng với ý định dùng chế độ đọc/ghi, trong khi XML dùng `readOnly=false`. Cần tránh đọc hai tên này như thể chúng cùng một chiều giá trị.

Đây là phương án thay thế cho ví dụ XML, không phải yêu cầu thêm cả hai khai báo vào cùng namespace. Với dự án trộn XML và annotation, cần xác định một cấu hình cache nhất quán, tránh khai báo trùng và kiểm chứng các statement thực sự được gắn với cache mong muốn.

## 11. Tích hợp Spring Boot

Khi dùng MyBatis Spring Boot starter với cơ chế cấu hình tương ứng, có thể thể hiện rõ setting toàn cục:

```yaml
mybatis:
  configuration:
    cache-enabled: true
```

Đây vẫn chỉ là công tắc toàn cục; `<cache/>` hoặc annotation phù hợp vẫn cần được khai báo cho namespace muốn cache. Đảm bảo XML đã được nạp bởi factory thực sự phục vụ Mapper.

Một service ghi thường để Spring quản lý giao dịch:

```java
@Transactional
public void changePrice(long productId, BigDecimal newPrice) {
    productMapper.updatePrice(productId, newPrice);
}
```

Việc hoàn tất giao dịch là mốc cần quan sát khi kiểm tra vô hiệu hóa cache. Nếu phương thức ném lỗi và giao dịch rollback, không nên đánh giá như một lần ghi đã commit.

Cũng cần dùng phiên mới hoặc giao dịch đọc mới khi kiểm chứng kết quả sau cập nhật. Một phiên đọc đang giữ local cache riêng không tự bị làm sạch chỉ vì phiên khác vừa commit và làm sạch cache cấp hai.

## 12. Một kịch bản kiểm tra hoàn chỉnh

Chuẩn bị một bản ghi sản phẩm, bật log SQL và dùng cùng factory xuyên suốt kịch bản:

| Bước | Thao tác | Điều cần quan sát |
|---|---|---|
| 1 | Phiên A đọc `findById(10)` khi cache chưa có, rồi hoàn tất thành công | Có SQL và có cơ hội công bố entry cấp hai |
| 2 | Phiên B mới đọc cùng statement và tham số | Có thể không có SQL nhờ cache cấp hai |
| 3 | Phiên C cập nhật giá trong cùng namespace và commit | Lệnh ghi thành công, vùng cache liên quan bị làm sạch |
| 4 | Phiên D mới đọc lại sản phẩm | Có SQL nếu entry chưa được nạp lại, nhận giá đã cập nhật theo giao dịch |
| 5 | Phiên E mới đọc lại cùng khóa sau khi D công bố entry | Có thể dùng cache cấp hai đã được nạp lại |

Để phép thử có ý nghĩa, không chỉ thay tên biến trong cùng một `SqlSession`. Cần thực sự tạo các phiên độc lập hoặc các ranh giới giao dịch tương đương trong Spring.

Khi kết quả không khớp, kiểm tra theo thứ tự: factory có bật cache không, namespace có khai báo cache không, XML có được nạp không, statement có `useCache=false` không, phiên nạp đã hoàn tất chưa và có thao tác ghi nào làm sạch cache ở giữa không.

Nếu lỗi là dữ liệu cũ sau ghi, hãy kiểm tra thêm namespace của lệnh ghi, các bảng được truy vấn phụ thuộc, local cache của phiên đọc và các tiến trình khác có thể sửa dữ liệu.

## 13. Khi nào nên bật?

Cache cấp hai theo namespace thường dễ kiểm soát hơn với dữ liệu đọc nhiều, thay đổi ít, kết quả có kích thước hợp lý và các đường ghi được tổ chức rõ ràng. Dữ liệu danh mục nhỏ có thể phù hợp hơn những truy vấn có vô số tổ hợp điều kiện, kết quả rất lớn hoặc đòi hỏi phản ánh thay đổi tức thời từ nhiều hệ thống.

Trước khi bật cho một namespace, cần hiểu dữ liệu nào tạo nên kết quả, ai có thể sửa dữ liệu đó và việc sửa sẽ làm sạch vùng cache ra sao. Sau đó đo số SQL được giảm, kích thước bộ nhớ và chi phí sao chép đối tượng để biết lợi ích thực tế.

Khai báo `<cache/>` là bước cấu hình ngắn, nhưng ranh giới namespace và giao dịch mới quyết định cache có phục vụ đúng dữ liệu cho ứng dụng hay không.
