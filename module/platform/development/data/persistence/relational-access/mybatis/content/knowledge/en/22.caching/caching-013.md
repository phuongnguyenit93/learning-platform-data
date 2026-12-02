# Dữ liệu thay đổi ngoài namespace và nguy cơ cache cũ

Cache cấp hai của MyBatis được tổ chức theo namespace hoặc vùng cache được chia sẻ bằng `cache-ref`. Nó không tự theo dõi mọi bảng và mọi nguồn ghi có thể ảnh hưởng tới một câu `SELECT`. Vì vậy, một lệnh ghi đã commit thành công vẫn có thể để lại kết quả cũ trong cache của mapper khác.

Rủi ro này không chỉ xuất hiện khi hai mapper cùng dùng một bảng. Truy vấn join, view, thống kê, dữ liệu được nhập từ tác vụ nền và hệ thống chạy nhiều instance đều có thể tạo đường thay đổi mà vùng cache không biết. Muốn sử dụng cache hiệu quả, cần thiết kế cả quan hệ giữa truy vấn đọc và những nguồn ghi làm kết quả đó thay đổi.

## 1. Namespace là ranh giới cấu hình, không phải đồ thị phụ thuộc dữ liệu

Giả sử có hai mapper:

```text
example.product.ProductQueryMapper
    findById(id)
    findByCategory(categoryId)

example.admin.ProductAdminMapper
    updateName(id, name)
```

`ProductQueryMapper` có `<cache/>`. `ProductAdminMapper` cập nhật cùng bảng `product`, nhưng không tham chiếu cache đó.

MyBatis biết statement đang thực thi thuộc namespace nào và cache nào đã được liên kết với statement. Nó không tự phân tích `UPDATE product` để tìm tất cả namespace có câu `SELECT` đọc bảng này.

```text
ProductQueryMapper  -> cache Q -> SELECT từ product

ProductAdminMapper -----------> UPDATE product
                                  |
                                  v
                           dữ liệu đã thay đổi

Không có liên kết cache tương ứng:
cache Q có thể vẫn giữ kết quả trước UPDATE.
```

`flushCache=true` ở lệnh ghi không có nghĩa “xóa tất cả cache trong hệ thống”. Nó tác động theo cache liên quan tới statement, đồng thời đường ghi qua executor có xử lý cache cục bộ của session thực hiện. Những vùng cấp hai khác không tự được phát hiện theo tên bảng.

## 2. Một dòng thời gian gây dữ liệu cũ

Dùng các session độc lập để tách vấn đề khỏi cache cục bộ:

| Thời điểm | Thao tác | Trạng thái |
|---|---|---|
| T1 | Session A đọc sản phẩm qua mapper truy vấn | Giá từ cơ sở dữ liệu là 350.000 |
| T2 | A hoàn tất công bố cache | Vùng Q giữ kết quả giá 350.000 |
| T3 | Session B cập nhật giá thành 390.000 qua mapper quản trị | Có lệnh ghi thật |
| T4 | B commit | Cơ sở dữ liệu giữ giá 390.000 |
| T5 | Session C mới đọc qua mapper truy vấn | Có thể nhận giá 350.000 từ vùng Q |

Việc C là một session mới không loại bỏ rủi ro này. Session mới không có cache cục bộ cũ của A, nhưng vẫn có thể sử dụng cache cấp hai chung.

Cũng không nên kết luận “commit không thành công” chỉ vì C đọc lại giá cũ. Trước tiên cần kiểm tra dữ liệu trực tiếp trong cơ sở dữ liệu và đường cache đã phục vụ truy vấn.

## 3. Truy vấn join làm phạm vi phụ thuộc rộng hơn

Một câu truy vấn có thể mang tên `ProductQueryMapper` nhưng phụ thuộc cả dữ liệu sản phẩm lẫn danh mục:

```sql
SELECT p.id,
       p.name,
       c.name AS category_name
FROM product p
JOIN category c ON c.id = p.category_id
WHERE p.id = #{productId}
```

Kết quả thay đổi khi:

- Tên hoặc khóa danh mục của sản phẩm thay đổi.
- Tên danh mục thay đổi.
- Sản phẩm hoặc danh mục bị xóa theo các ràng buộc và cách join tương ứng.

Nếu chỉ các lệnh ghi của `ProductMapper` làm sạch cache, một lệnh đổi tên trong `CategoryMapper` có thể để lại `category_name` cũ.

Tương tự, các truy vấn sau đều có nhiều nguồn tác động:

| Truy vấn được cache | Những thay đổi có thể làm kết quả khác đi |
|---|---|
| Danh sách sản phẩm còn hàng | Tồn kho, trạng thái sản phẩm, dữ liệu kho |
| Tổng tiền đơn hàng | Dòng hàng, giá, khuyến mãi và trạng thái đơn tùy SQL |
| Danh sách khách hàng theo nhóm | Hồ sơ khách hàng và quan hệ nhóm |
| Báo cáo doanh thu | Đơn hàng, hoàn tiền và các nguồn liên quan |
| Truy vấn từ view | Các bảng nguồn được view sử dụng |

Tên namespace không đủ để suy ra các phụ thuộc đó. Cần đọc SQL và hiểu dữ liệu mà nghiệp vụ đang tính.

## 4. Ví dụ tái hiện với cập nhật danh mục

Ví dụ sau dùng kết quả chuỗi để tập trung vào vô hiệu hóa, không cần thêm bean kết quả phức tạp.

### 4.1. Dữ liệu mẫu

```sql
CREATE TABLE category (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    category_id BIGINT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES category(id)
);

INSERT INTO category(id, name)
VALUES (1, 'Thiet bi van phong');

INSERT INTO product(id, name, category_id)
VALUES (10, 'Ban phim', 1);
```

### 4.2. Mapper đọc có cache

```java
package example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    String findCategoryNameOfProduct(@Param("productId") long productId);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductQueryMapper">
    <cache/>

    <select id="findCategoryNameOfProduct"
            resultType="java.lang.String"
            useCache="true">
        SELECT c.name
        FROM product p
        JOIN category c ON c.id = p.category_id
        WHERE p.id = #{productId}
    </select>
</mapper>
```

### 4.3. Mapper ghi chưa có liên kết cache

```java
package example.category;

import org.apache.ibatis.annotations.Param;

public interface CategoryWriteMapper {
    int rename(@Param("id") long id, @Param("name") String name);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.category.CategoryWriteMapper">
    <update id="rename" flushCache="true">
        UPDATE category
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Đăng ký cả hai mapper vào cùng cấu hình MyBatis và cho phép cache cấp hai. `flushCache=true` được viết rõ để thấy rằng thuộc tính này vẫn chưa đủ khi statement không liên kết với vùng đang chứa kết quả đọc.

### 4.4. Đọc, ghi rồi đọc bằng ba session

Đoạn code giả định `sqlSessionFactory` đã được tạo đúng. Bắt đầu với dữ liệu trên và cache sạch, không có tiến trình khác sửa dữ liệu:

```java
try (SqlSession readerA = sqlSessionFactory.openSession()) {
    String name = readerA.getMapper(ProductQueryMapper.class)
            .findCategoryNameOfProduct(10L);

    System.out.println(name); // Thiet bi van phong
    readerA.commit();         // Công bố mục cache đang chờ.
}

try (SqlSession writer = sqlSessionFactory.openSession()) {
    writer.getMapper(CategoryWriteMapper.class)
            .rename(1L, "Phu kien may tinh");
    writer.commit();
}

try (SqlSession readerB = sqlSessionFactory.openSession()) {
    String name = readerB.getMapper(ProductQueryMapper.class)
            .findCategoryNameOfProduct(10L);

    System.out.println(name); // Có thể vẫn là Thiet bi van phong.
}
```

Trong tình huống này, bảng `category` đã thay đổi nhưng cache thuộc `ProductQueryMapper` không nhận yêu cầu vô hiệu hóa tương ứng. Quan sát log JDBC có thể thấy lần đọc cuối không phát `SELECT`.

## 5. Dùng cache-ref khi các mapper có thể cùng một vùng

Một cách sửa trong ví dụ là liên kết mapper ghi với cache của mapper đọc:

```xml
<mapper namespace="example.category.CategoryWriteMapper">
    <cache-ref namespace="example.product.ProductQueryMapper"/>

    <update id="rename" flushCache="true">
        UPDATE category
        SET name = #{name}
        WHERE id = #{id}
    </update>
</mapper>
```

Giờ statement `rename` thuộc vùng cache chung. Khi đường giao dịch ghi hoàn tất phù hợp, yêu cầu làm sạch tác động tới vùng đang giữ kết quả tên danh mục của sản phẩm.

```text
ProductQueryMapper ---- sở hữu ----> Vùng Q
                                       ^
                                       |
CategoryWriteMapper ---- cache-ref -----+
```

Sau khi ghi đã commit, một session đọc mới không còn dùng mục cũ đó nếu vùng đã được vô hiệu hóa và chưa có tương tác đồng thời khác làm thay đổi trạng thái mong đợi.

### 5.1. Đánh đổi của vùng chung

Cache được làm sạch theo vùng, không tự tìm đúng từng sản phẩm có danh mục vừa đổi. Một lần đổi tên danh mục có thể khiến nhiều truy vấn trong vùng phải nạp lại, kể cả những truy vấn không đọc danh mục đó.

Nếu danh mục được ghi thường xuyên còn truy vấn sản phẩm rất nhiều, tỷ lệ hit có thể giảm. Đây là chi phí cần đo, không phải lý do để bỏ vô hiệu hóa và chấp nhận kết quả sai ngoài yêu cầu nghiệp vụ.

### 5.2. Một statement không tự xóa nhiều vùng độc lập

Giả sử có thêm `CategoryQueryMapper` với cache riêng. Nếu `CategoryWriteMapper` chỉ tham chiếu vùng Q của truy vấn sản phẩm, điều đó không tự xóa luôn vùng riêng của truy vấn danh mục.

`cache-ref` không phải danh sách đăng ký mọi vùng bị ảnh hưởng. Một lựa chọn là cho các mapper thực sự liên quan cùng dùng một vùng; lựa chọn khác là không dùng cấp hai ở một số truy vấn hoặc thiết kế cơ chế vô hiệu hóa ở tầng ứng dụng.

Khi số phụ thuộc tăng, cần kiểm tra thiết kế toàn bộ nhóm đọc/ghi thay vì nối từng cặp mapper một cách chắp vá.

## 6. Khi không nên cache cấp hai cho truy vấn đó

Nếu một truy vấn có nhiều nguồn ghi khó kiểm soát hoặc yêu cầu dữ liệu mới cao, có thể bỏ cấp hai cho chính statement:

```xml
<select id="findCategoryNameOfProduct"
        resultType="java.lang.String"
        useCache="false">
    SELECT c.name
    FROM product p
    JOIN category c ON c.id = p.category_id
    WHERE p.id = #{productId}
</select>
```

Đây là lựa chọn rõ ràng khi không thể thiết kế được vô hiệu hóa đáng tin cậy với chi phí hợp lý. Không bắt buộc mọi truy vấn trong một ứng dụng phải sử dụng cache cấp hai.

Tuy nhiên, `useCache=false` chỉ bỏ qua cấp hai. Lần đọc lặp lại trong cùng session vẫn có thể nhận dữ liệu từ cache cục bộ khi `localCacheScope=SESSION`.

Nếu cần tránh tái sử dụng cục bộ giữa các lần gọi độc lập, đánh giá:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

Và ngay cả khi thực sự chạy SQL lại, mức cô lập của giao dịch vẫn có thể khiến kết quả là một snapshot cũ. Cách cấu hình cache không tự ghi đè ngữ nghĩa giao dịch của cơ sở dữ liệu.

## 7. Các đường thay đổi ngoài MyBatis

### 7.1. JDBC trực tiếp hoặc công cụ quản trị

Lệnh SQL chạy bằng công cụ quản trị không đi qua mapped statement có cache. MyBatis không tự được thông báo rằng một bảng đã đổi.

Điều tương tự xảy ra khi cùng ứng dụng có một nhánh ghi bằng JDBC trực tiếp nhưng nhánh đọc dùng MyBatis cache. Việc cùng dùng datasource không tạo sẵn một cơ chế vô hiệu hóa xuyên qua mọi phương pháp truy cập.

### 7.2. Tác vụ nền và ứng dụng khác

Một tác vụ nhập dữ liệu ban đêm, consumer sự kiện hoặc dịch vụ khác có thể cập nhật hàng loạt. Nếu cache của ứng dụng đọc vẫn tồn tại, người dùng có thể thấy kết quả trước lần nhập.

Cần đưa những tác vụ này vào hợp đồng cập nhật dữ liệu: chúng có phát tín hiệu vô hiệu hóa không, có đợi ứng dụng đọc xử lý không và nghiệp vụ chấp nhận khoảng trễ bao nhiêu?

### 7.3. Trigger và tác dụng phụ của SQL

Một mapped statement có thể cập nhật bảng A nhưng trigger trong cơ sở dữ liệu đồng thời thay đổi bảng B. Nếu truy vấn ở một vùng khác phụ thuộc B, cache có thể cũ dù code Java chỉ nhìn thấy thao tác trên A.

Phân tích phụ thuộc cần bao gồm cả tác dụng phụ trong cơ sở dữ liệu, các hàm được truy vấn sử dụng và các bảng tổng hợp được cập nhật gián tiếp.

## 8. Cơ chế vô hiệu hóa ở tầng ứng dụng

Khi nhiều nguồn ghi độc lập phải cùng làm sạch cache, có thể cần một cơ chế ở ngoài cấu hình namespace. Các phương án có thể gồm sự kiện sau commit, thông báo từ pipeline thay đổi dữ liệu hoặc một cache ứng dụng có khóa và vùng được thiết kế theo nghiệp vụ.

Trước khi chọn công nghệ, cần xác định hợp đồng:

1. Nguồn nào xác nhận thay đổi đã commit?
2. Thay đổi đó ảnh hưởng những kết quả nào?
3. Thông báo bị chậm hoặc mất thì dữ liệu cũ tồn tại bao lâu?
4. Mọi instance nhận và xử lý thông báo thế nào?
5. Có giao dịch đọc đang nạp lại dữ liệu đồng thời với việc vô hiệu hóa không?

### 8.1. Vô hiệu hóa trước commit tạo khe hở

```text
T1: Writer xóa cache.
T2: Reader không thấy cache, đọc giá cũ vì writer chưa commit.
T3: Reader lưu lại giá cũ.
T4: Writer commit nhưng không còn bước vô hiệu hóa sau commit.
```

Kết quả cũ đã được nạp lại. Vì vậy, một sự kiện biểu đạt “dữ liệu đã thay đổi” thường cần gắn với thay đổi đã commit, không chỉ với thời điểm bắt đầu thao tác ghi.

### 8.2. Sau commit vẫn phải xét độ tin cậy và đồng thời

Nếu ứng dụng commit cơ sở dữ liệu rồi dừng trước khi gửi thông báo, cache có thể không được vô hiệu hóa. Mẫu outbox có thể ghi sự kiện cùng giao dịch dữ liệu để quá trình phát sau đó có thể phục hồi; consumer cần xử lý lặp phù hợp.

Tuy nhiên, thông báo sau commit không tự loại bỏ mọi cuộc đua giữa đọc và ghi. Một truy vấn bắt đầu từ trước có thể công bố kết quả cũ sau một lần làm sạch. Nếu nghiệp vụ đòi hỏi mức nhất quán cao hơn, có thể cần thiết kế kiểm tra phiên bản, thứ tự sự kiện hoặc cơ chế cache đáp ứng hợp đồng đó.

Không coi một lệnh gọi xóa cache rời rạc là một giao dịch nguyên tử với cơ sở dữ liệu. Đặc biệt, gọi trực tiếp `clear()` trên cache không tự tham gia đầy đủ vòng đời cache giao dịch của mọi session khác đang hoạt động.

### 8.3. Có thể chọn tính nhất quán cuối cùng, nhưng phải rõ ràng

Một số dữ liệu như mô tả danh mục có thể chấp nhận độ trễ ngắn. Khi đó, cơ chế sự kiện kết hợp giới hạn thời gian giữ cache có thể phù hợp.

Đối với quyền truy cập, số dư hoặc bước xác nhận nghiệp vụ nhạy với thay đổi, cần xác định đường đọc và kiểm tra tại thời điểm quyết định. Không lấy yêu cầu độ mới của dữ liệu mô tả để áp dụng cho mọi loại dữ liệu.

## 9. Thời hạn cache chỉ là một phần của giải pháp

Ví dụ:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="30000"
       readOnly="false"/>
```

Khoảng cấu hình là 30.000 mili giây. Với cơ chế mặc định, `flushInterval` là làm sạch vùng theo khoảng khi việc truy cập cache kích hoạt kiểm tra; nó không phải TTL riêng bảo đảm mỗi mục luôn mới hơn 30 giây.

Khoảng ngắn có thể giảm thời gian giữ dữ liệu cũ trong một số luồng thông thường, nhưng còn các yếu tố khác:

- Giao dịch đọc có thể đã bắt đầu từ trước.
- Cache cục bộ có thể tiếp tục giữ kết quả.
- Kết quả chờ công bố có thể được đưa vào cấp hai sau đó.
- Nhiều instance có các mốc làm sạch và nội dung khác nhau.

Đồng thời, xóa toàn vùng thường xuyên có thể tạo nhiều cache miss cùng lúc và tăng tải cơ sở dữ liệu. Cần đo độ mới dữ liệu và tải truy vấn, không chỉ giảm khoảng cho tới khi hiện tượng ít xuất hiện trong thử nghiệm thủ công.

## 10. Đặc biệt chú ý kết quả không tìm thấy

Không chỉ kết quả có dữ liệu mới có nguy cơ cũ. MyBatis cũng có thể giữ kết quả truy vấn không có hàng phù hợp trong cache truy vấn.

Ví dụ:

1. `findById(99)` không có hàng, mapper trả `null`.
2. Một tác vụ ngoài namespace tạo sản phẩm 99.
3. Gọi lại cùng truy vấn có thể vẫn nhận kết quả không tìm thấy nếu mục cũ còn được dùng.

Bên trong, cache truy vấn làm việc với kết quả truy vấn như danh sách; danh sách rỗng vẫn là một kết quả có ý nghĩa. Không mặc định “trả `null` thì chắc chắn không cache”.

Các luồng tạo mới, nhập dữ liệu và xác nhận sự tồn tại cần được kiểm thử cùng chiến lược vô hiệu hóa, giống như các luồng cập nhật.

## 11. Khi ứng dụng chạy nhiều instance

Với cache MyBatis mặc định trong bộ nhớ, mỗi cấu hình/factory có vùng riêng. Một lệnh ghi ở instance A không tự làm sạch vùng tương ứng trong instance B chỉ vì chúng dùng cùng namespace và cùng cơ sở dữ liệu.

```text
Instance A: mapper -> cache A -> cùng cơ sở dữ liệu
Instance B: mapper -> cache B -> cùng cơ sở dữ liệu

Xóa cache A không tự động xóa cache B.
```

`cache-ref` chia sẻ cache giữa namespace trong cấu hình tương ứng; nó không tự tạo một giao thức phân tán.

Khi mở rộng số instance, cần đánh giá lại giả định từng đúng khi ứng dụng chỉ chạy một tiến trình. Nếu dùng cache phân tán hoặc triển khai tùy chỉnh, vẫn phải kiểm tra cơ chế vô hiệu hóa, phạm vi khóa, giao dịch và lỗi kết nối thay vì chỉ kiểm tra việc các node truy cập được cùng một máy chủ cache.

## 12. Kiểm thử để tìm những đường cập nhật bị bỏ sót

Một bài kiểm thử tốt nên bắt đầu từ một quan hệ đọc/ghi cụ thể và dùng session mới để phân biệt các tầng cache.

### 12.1. Kiểm tra cập nhật qua mapper khác

1. Chuẩn bị dữ liệu và cache sạch.
2. Đọc qua mapper có cache rồi hoàn tất bước công bố.
3. Ghi qua namespace khác và commit.
4. Đọc bằng session mới.
5. Kiểm tra dữ liệu trong cơ sở dữ liệu, giá trị mapper trả và số lượt JDBC.

Chạy phép thử trước và sau khi sửa quan hệ cache sẽ cho thấy thay đổi cấu hình có thực sự xử lý lỗi không.

### 12.2. Ma trận nguồn ghi

| Nguồn thay đổi | Điều cần xác minh |
|---|---|
| Cùng namespace | `flushCache` và ranh giới commit hoạt động đúng |
| Namespace khác có `cache-ref` | Vùng chung bị vô hiệu hóa |
| Namespace khác không cùng vùng | Có chiến lược thay thế hoặc không dùng cache cho truy vấn phụ thuộc |
| Cập nhật bảng được join | Không chỉ kiểm tra bảng chính trong tên mapper |
| JDBC trực tiếp | Có thông báo vô hiệu hóa hoặc chính sách độ mới rõ ràng |
| Ứng dụng/tác vụ khác | Tín hiệu thay đổi tới đúng ứng dụng và instance |
| Tạo mới sau kết quả không tìm thấy | Không tiếp tục phục vụ kết quả rỗng ngoài mức chấp nhận |
| Rollback | Không công bố kết quả từ thay đổi chưa commit |
| Hai instance | Instance không thực hiện ghi cũng xử lý độ mới đúng yêu cầu |

### 12.3. Kiểm tra trường hợp đồng thời

Nếu dữ liệu quan trọng, mô phỏng ít nhất một reader chậm và một writer:

```text
Reader bắt đầu truy vấn cũ
       |
Writer ghi, commit và yêu cầu vô hiệu hóa
       |
Reader hoàn tất và đi qua bước công bố cache
```

Mục tiêu là đánh giá hợp đồng nhất quán thực tế, không mặc định một phép thử đọc-ghi tuần tự đã bao phủ mọi điều kiện.

Trong kiểm thử Spring, chú ý ranh giới giao dịch. Một test luôn rollback ở cuối có thể không đi qua bước commit cần quan sát; hai lời gọi mapper trong cùng test cũng có thể đang dùng chung session. Cần thiết kế giao dịch riêng cho từng giai đoạn khi muốn kiểm tra cấp hai.

## 13. Quy trình chẩn đoán khi người dùng thấy dữ liệu cũ

### Bước 1: xác minh nguồn dữ liệu

Kiểm tra đúng cơ sở dữ liệu, schema và nguồn đọc. Nếu hệ thống có replica, độ trễ sao chép có thể làm một truy vấn JDBC thật vẫn thấy dữ liệu cũ. Không quy mọi hiện tượng cho cache MyBatis.

### Bước 2: xác minh SQL ghi và commit

Xem statement nào đã chạy, số hàng bị tác động và giao dịch có thực sự commit không. Một cập nhật không trúng hàng hoặc bị rollback có biểu hiện khác với cache chưa được xóa.

### Bước 3: xác định lần đọc có phát SQL không

Nếu không có lượt JDBC, kiểm tra cấp hai và cục bộ. Nếu có SQL, kiểm tra tham số, nguồn dữ liệu, mức cô lập, join và ánh xạ kết quả.

### Bước 4: nối đường đọc với các đường ghi

Xác định namespace đọc, vùng cache, các mapper tham chiếu và mọi nguồn cập nhật bảng phụ thuộc. Tập trung vào trường hợp vừa xảy ra trước khi mở rộng ra toàn bộ hệ thống.

### Bước 5: sửa quan hệ hoặc bỏ cache có chọn lọc

Chọn vùng chung, cơ chế vô hiệu hóa khác hoặc `useCache=false` theo yêu cầu. Sau đó kiểm tra lại hành vi và số lượt truy vấn để biết chi phí của thay đổi.

Không dùng khởi động lại ứng dụng như cơ chế vô hiệu hóa thường xuyên. Nó có thể tạm xóa cache trong bộ nhớ nhưng không xử lý quan hệ phụ thuộc đã bị bỏ sót.

## 14. Tiêu chí thiết kế để hạn chế cache cũ

- Ghi lại tập bảng và dữ liệu mà từng nhóm truy vấn cache phụ thuộc, đặc biệt với join và báo cáo.
- Kiểm soát đường ghi hoặc có hợp đồng thông báo cho các nguồn ghi bên ngoài.
- Dùng `cache-ref` khi các namespace cần cùng vùng và chi phí xóa chung chấp nhận được.
- Tránh cấp hai cho truy vấn mà yêu cầu độ mới vượt khả năng vô hiệu hóa đang có.
- Tách kiểm tra cache cấp hai khỏi cache cục bộ và mức cô lập giao dịch.
- Kiểm thử qua mapper khác, tạo mới, rollback và nhiều instance khi kiến trúc có các trường hợp đó.

Cache cũ thường xuất hiện vì phạm vi thay đổi dữ liệu rộng hơn phạm vi vô hiệu hóa đã cấu hình. Khi hai phạm vi được thiết kế tương ứng, MyBatis có thể giảm truy vấn mà vẫn giữ hành vi đọc/ghi rõ ràng và kiểm chứng được.