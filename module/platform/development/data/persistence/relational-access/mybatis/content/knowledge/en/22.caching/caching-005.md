# Các thao tác làm thay đổi hoặc xóa cache của phiên

Cache của phiên trong MyBatis là **local cache**, thường được gọi là cache cấp một. Nó thuộc về một `SqlSession`, giúp tái sử dụng kết quả truy vấn trong vòng đời của session đó và còn tham gia xử lý một số tình huống ánh xạ đối tượng có quan hệ lồng nhau.

Khi làm việc với MyBatis, cần phân biệt hai câu hỏi: thao tác nào làm dữ liệu trong cơ sở dữ liệu thay đổi, và thao tác nào làm MyBatis ngừng tái sử dụng kết quả đã giữ trong session. Hai việc này không luôn xảy ra cùng nhau. Một câu lệnh JDBC chạy bên ngoài MyBatis có thể thay đổi dữ liệu nhưng không xóa local cache; ngược lại, `clearCache()` xóa local cache mà không thực hiện SQL ghi dữ liệu.

Bài học này giải thích các thao tác làm cache của phiên được thêm dữ liệu, bị thay đổi hoặc bị xóa, cùng cách áp dụng trong ứng dụng Java thuần và ứng dụng tích hợp Spring.

## 1. Cache của phiên giữ những gì?

Xét mapper đơn giản:

```java
public interface ProductMapper {
    Product findById(long id);
    int updatePrice(@org.apache.ibatis.annotations.Param("id") long id,
                    @org.apache.ibatis.annotations.Param("price")
                    java.math.BigDecimal price);
}
```

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <resultMap id="productMap" type="com.example.domain.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productMap">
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

Nếu local cache có phạm vi `SESSION`, hai lần gọi `findById(10L)` qua cùng session có thể chỉ thực thi SQL một lần:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);  // Đọc DB, lưu kết quả local.
    Product second = mapper.findById(10L); // Có thể lấy từ local cache.
}
```

Để tập trung vào local cache, các ví dụ giả định không bật cache cấp hai cho mapper và không có interceptor tự thay đổi hành vi truy vấn.

MyBatis không chỉ dùng tham số `id` làm khóa. Khóa local cache được tạo từ các thông tin như mapped statement, SQL thực tế sau khi xử lý SQL động, giá trị tham số, giới hạn phân trang `RowBounds` và định danh môi trường khi có. Vì vậy:

- Cùng statement và cùng điều kiện truy vấn có thể dùng lại một kết quả.
- Đổi tham số thường tạo mục cache khác, không phải xóa mục cũ.
- Hai statement khác nhau có thể có khóa khác nhau dù SQL nhìn giống nhau.
- Hai `SqlSession` khác nhau có local cache riêng, kể cả khi đọc cùng bản ghi.

Local cache không theo dõi từng hàng dữ liệu như một bộ đồng bộ đối tượng với cơ sở dữ liệu. Nó lưu kết quả theo khóa truy vấn. Khi cần vô hiệu hóa vì thao tác ghi, MyBatis thường xóa toàn bộ local cache của session thay vì suy ra chính xác các truy vấn bị ảnh hưởng.

## 2. Bản đồ các thao tác chính

| Thao tác | Tác động đến local cache của session |
|---|---|
| SELECT không có mục cache phù hợp | Thực thi truy vấn và có thể đưa kết quả vào local cache |
| SELECT trùng khóa | Có thể lấy lại kết quả đã giữ, nếu chưa bị xóa |
| Thay đổi tham số truy vấn | Thường tạo khóa khác; mục cũ vẫn có thể tồn tại |
| Sửa thuộc tính đối tượng đã được truy vấn | Có thể thay đổi đối tượng mà local cache đang tham chiếu |
| `insert`, `update`, `delete` qua executor của session | Xóa local cache trước khi thực hiện thao tác ghi |
| `SqlSession.clearCache()` | Xóa local cache, không commit hoặc rollback |
| SELECT có `flushCache="true"` ở lời gọi truy vấn cấp ngoài | Xóa local cache trước khi xử lý truy vấn |
| `commit()` hoặc `rollback()` qua `SqlSession` | Xóa local cache khi executor xử lý ranh giới này |
| `close()` | Kết thúc session và loại bỏ khả năng tái sử dụng cache của nó |
| `localCacheScope=STATEMENT` | Giới hạn cache trong một lượt thực thi statement cấp ngoài |
| `flushStatements()` | Thực thi batch đang chờ; không phải lệnh xóa local cache tổng quát |
| `useCache="false"` hoặc `cacheEnabled=false` | Không phải cách tắt local cache; các tùy chọn này chủ yếu điều khiển cache cấp hai |

Bảng mô tả hành vi MyBatis thông thường. Khi dùng plugin hoặc cache tự triển khai, cần xem thêm hợp đồng của thành phần đó.

## 3. SELECT bổ sung cache mà không xóa các kết quả trước

Với phạm vi `SESSION`, một chuỗi truy vấn có thể làm local cache tăng dần:

```java
Product p10 = mapper.findById(10L); // Cache cho id = 10.
Product p20 = mapper.findById(20L); // Thêm cache cho id = 20.
Product again = mapper.findById(10L); // Có thể dùng lại kết quả đầu.
```

Việc truy vấn `id = 20` không tự xóa kết quả `id = 10`. Đây là điểm cần nhớ khi xử lý nhiều bản ghi trong một session dài: thay đổi tham số không làm local cache trở nên rỗng.

Local cache cũng không có cấu hình TTL hoặc giới hạn số mục giống một hệ thống cache độc lập. Nếu một session thực hiện rất nhiều truy vấn khác nhau và tồn tại lâu, kết quả được giữ có thể làm tăng bộ nhớ. Có thể giảm vấn đề bằng cách rút ngắn vòng đời session, xóa cache tại các mốc phù hợp hoặc dùng `localCacheScope=STATEMENT` khi hành vi đó đáp ứng yêu cầu ứng dụng.

Nếu truy vấn thực sự không tìm thấy bản ghi, kết quả truy vấn rỗng cũng có thể được tái sử dụng. Vì vậy, sau lần đọc không thấy dữ liệu, một tác nhân khác chèn bản ghi vào cơ sở dữ liệu không bảo đảm session hiện tại sẽ tự phát hiện ở lần gọi y hệt tiếp theo.

## 4. Sửa đối tượng trả về có thể làm thay đổi dữ liệu quan sát từ cache

Local cache không mặc định tạo bản sao độc lập cho mỗi lần trả kết quả. Với mô hình đối tượng có thể thay đổi, các lần truy vấn có thể tham chiếu đến cùng một đối tượng đã được giữ trong session.

```java
Product first = mapper.findById(10L);
first.setName("Tên chỉ sửa trong bộ nhớ");

Product second = mapper.findById(10L);
System.out.println(second.getName());
// Có thể in: Tên chỉ sửa trong bộ nhớ.
```

Nếu lần thứ hai dùng kết quả local cache, thay đổi Java ở `first` có thể xuất hiện ở `second` dù chưa gọi `UPDATE`. Điều này không có nghĩa MyBatis đã tự ghi dữ liệu xuống cơ sở dữ liệu.

MyBatis không có cơ chế dirty checking tự động như một persistence context của ORM. Việc sửa thuộc tính đối tượng và việc chạy SQL cập nhật là hai thao tác riêng biệt.

Có thể giảm nhầm lẫn bằng cách:

- Dùng DTO bất biến cho dữ liệu đọc khi phù hợp.
- Tạo bản sao trước khi biến đổi dữ liệu phục vụ màn hình hoặc tính toán tạm.
- Gọi statement cập nhật một cách tường minh khi cần lưu thay đổi.
- Không dựa vào sự đồng nhất tham chiếu giữa các lần đọc như một hợp đồng nghiệp vụ.

Nếu đã sửa đối tượng rồi gọi `clearCache()`, tham chiếu Java đang giữ trong biến `first` vẫn tồn tại và vẫn mang giá trị đã sửa. Xóa cache chỉ bỏ phần tham chiếu do cache quản lý; nó không khôi phục các đối tượng đã trả cho application code.

## 5. INSERT, UPDATE và DELETE xóa local cache

Các lời gọi ghi dữ liệu của MyBatis cuối cùng đi qua đường `Executor.update(...)`, dù mapper thể hiện chúng bằng `insert`, `update` hay `delete`. Executor xóa local cache trước khi thực hiện thao tác ghi.

```java
Product before = mapper.findById(10L);

mapper.updatePrice(10L, new java.math.BigDecimal("125000"));
// Local cache của session đã bị xóa.

Product after = mapper.findById(10L);
// Không dùng lại mục local cache được tạo bởi lần findById đầu.
```

Có ba hệ quả quan trọng.

### 5.1. Không chỉ xóa bản ghi vừa cập nhật

Nếu session đã truy vấn sản phẩm 10, sản phẩm 20 và danh sách sản phẩm đang bán, một lần `updatePrice(10L, ...)` có thể xóa toàn bộ những kết quả local cache này.

MyBatis không cần phân tích xem statement ghi ảnh hưởng bảng nào hoặc mục cache nào. Cơ chế xóa toàn bộ giúp tránh tái sử dụng nhiều loại kết quả truy vấn không còn phù hợp.

### 5.2. DML không ảnh hưởng dòng nào vẫn xóa local cache

Câu lệnh sau có thể trả về `0` vì không có sản phẩm tương ứng:

```java
int changed = mapper.updatePrice(-999L, java.math.BigDecimal.ZERO);
```

Local cache vẫn bị xóa vì việc xóa diễn ra trước khi executor biết số dòng ảnh hưởng. Nó không phụ thuộc điều kiện `changed > 0`.

Cùng lý do đó, nếu thao tác DML gặp lỗi sau khi đã đi vào đường thực thi update, không nên kỳ vọng local cache trước đó còn nguyên vẹn.

### 5.3. `flushCache="false"` trên DML không giữ lại local cache

Đây là khác biệt dễ gây hiểu nhầm:

```xml
<update id="updatePrice" flushCache="false">
    UPDATE product SET price = #{price} WHERE id = #{id}
</update>
```

Thuộc tính trên không ngăn đường `Executor.update(...)` xóa local cache. Việc xóa local cache khi DML xảy ra là hành vi riêng của executor.

`flushCache` còn liên quan đến cache cấp hai, nhưng không thể dùng `flushCache="false"` trên update để biến local cache thành một vùng dữ liệu giữ nguyên bất chấp thao tác ghi.

## 6. `clearCache()` là lệnh xóa cache của chính session

Khi ứng dụng biết rằng dữ liệu có thể đã thay đổi ngoài đường ghi của session hiện tại, có thể chủ động xóa local cache:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);

    // Một thao tác ngoài session có thể đã làm dữ liệu thay đổi.
    session.clearCache();

    Product refreshed = mapper.findById(10L);
}
```

`clearCache()`:

- Xóa các mục local cache của session hiện tại.
- Không chạy `COMMIT` hoặc `ROLLBACK`.
- Không tạo một connection hoặc giao dịch mới.
- Không tự xóa local cache của session khác.
- Không phải API xóa cache cấp hai của mapper.

Sau `clearCache()`, truy vấn tiếp theo không dùng mục local cache cũ, nhưng nếu cache cấp hai đang bật thì MyBatis vẫn có thể lấy kết quả từ tầng cache đó. Muốn chẩn đoán một lần đọc thực sự xuống cơ sở dữ liệu, cần kiểm soát cả hai tầng, chẳng hạn dùng statement có `useCache="false"` kết hợp xóa local cache hoặc một session thích hợp.

`clearCache()` thường hữu ích tại một ranh giới xử lý có chủ đích. Gọi sau mọi statement chỉ để “cho chắc” sẽ làm giảm khả năng tái sử dụng kết quả và có thể che khuất vấn đề thiết kế session hoặc giao dịch.

## 7. SELECT với `flushCache="true"`

SELECT thông thường không xóa cache trước khi đọc. Có thể yêu cầu MyBatis xóa cache khi statement được gọi:

```xml
<select id="findFreshById"
        resultMap="productMap"
        flushCache="true"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

Trong một lời gọi truy vấn cấp ngoài thông thường:

1. MyBatis thấy yêu cầu `flushCache` và xóa local cache.
2. Statement không tái sử dụng được mục local cache vừa bị xóa.
3. `useCache="false"` giúp bỏ qua cache cấp hai cho statement này.
4. Kết quả vẫn có thể được đưa vào local cache trong quá trình truy vấn.

Nếu tiếp tục gọi statement `findFreshById` ở cấp ngoài, nó lại xóa local cache trước lần đọc đó. Như vậy, hiệu quả không đến từ `useCache="false"` tắt cache cấp một; hiệu quả đến từ yêu cầu xóa cache trước truy vấn.

Với mapper annotation, có thể diễn đạt tương tự:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
    """)
@org.apache.ibatis.annotations.Options(
    flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE,
    useCache = false
)
Product findFreshById(long id);
```

Cần cấu hình ánh xạ phù hợp nếu tên cột và thuộc tính không trùng nhau; ví dụ annotation trên giả định các tên `id`, `name`, `price` đã khớp.

Ở tầng executor, việc xóa local cache do cờ `flushCache` của SELECT được xét tại ranh giới truy vấn cấp ngoài. Không nên xem thuộc tính này như một lệnh tùy ý xóa cache giữa mọi bước ánh xạ lồng nhau. Local cache còn phục vụ deferred loading và xử lý quan hệ đối tượng trong cùng lượt thực thi.

Ngoài ra, `flushCache` là thuộc tính đã có ý nghĩa với cache cấp hai nếu mapper bật tầng cache đó. Chỉ dùng nó khi chấp nhận phạm vi vô hiệu hóa tương ứng.

## 8. Commit, rollback và đóng session

### 8.1. Commit xóa local cache

Trong quản lý session thủ công:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(10L);
    mapper.updatePrice(10L, new java.math.BigDecimal("150000"));

    session.commit();
    // Local cache không giữ kết quả từ trước ranh giới commit này.

    mapper.findById(10L);
}
```

DML trước đó đã xóa local cache một lần. Commit tiếp tục là một ranh giới làm executor xóa cache và xử lý các statement đang chờ khi cần.

Không cần dùng `commit()` chỉ để làm mới cache. Commit có ý nghĩa giao dịch: nó có thể làm các thay đổi đang chờ trở nên bền vững. Nếu mục tiêu chỉ là bỏ kết quả truy vấn cũ, hãy dùng API dành cho cache.

### 8.2. Rollback cũng xóa local cache

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(10L);
    mapper.updatePrice(10L, new java.math.BigDecimal("999999"));

    session.rollback();
    // Dữ liệu ghi được rollback; local cache cũng bị xóa.

    Product afterRollback = mapper.findById(10L);
}
```

Tuy nhiên, rollback không khôi phục thuộc tính của các đối tượng Java mà ứng dụng đã sửa và đang giữ. Nó tác động đến giao dịch cơ sở dữ liệu và cache do session quản lý, không phải mọi đối tượng trong bộ nhớ của ứng dụng.

Việc có gửi commit/rollback vật lý xuống connection còn phụ thuộc trạng thái session, chế độ auto-commit và cách quản lý giao dịch. Không suy ra rằng mọi lời gọi `commit()` hoặc `rollback()` luôn tạo đúng một lệnh JDBC tương ứng chỉ từ việc local cache bị xóa.

### 8.3. Đóng session kết thúc vòng đời cache

Sau `session.close()`, ứng dụng không được dùng tiếp session hoặc mapper lấy từ session đó. Local cache của session đã đóng không trở thành cache dùng chung cho session kế tiếp.

Dùng `try-with-resources` cho session do ứng dụng tự mở giúp tránh kéo dài connection và bộ nhớ. Trong tích hợp Spring, vòng đời session do MyBatis-Spring quản lý; không tự đóng session do template quản lý.

## 9. `localCacheScope=STATEMENT` thay đổi thời gian giữ cache

Mặc định thông thường là `SESSION`. Có thể giới hạn phạm vi:

```xml
<configuration>
    <settings>
        <setting name="localCacheScope" value="STATEMENT"/>
    </settings>
</configuration>
```

Với MyBatis Spring Boot Starter, cấu hình tương ứng thường được khai báo qua phần cấu hình MyBatis:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

Cần chọn một cách cấu hình thống nhất với ứng dụng; không đặt các giá trị mâu thuẫn giữa Java configuration, thuộc tính Spring Boot và tệp cấu hình MyBatis.

`STATEMENT` không có nghĩa là xóa bỏ hoàn toàn cơ chế local cache. MyBatis vẫn có thể dùng nó trong cùng một lượt thực thi, bao gồm các nhu cầu ánh xạ liên quan. Khi lượt truy vấn cấp ngoài kết thúc, local cache được xóa thay vì giữ để tái sử dụng cho lần gọi độc lập sau đó.

| Tình huống | `SESSION` | `STATEMENT` |
|---|---|---|
| Gọi cùng truy vấn hai lần độc lập trong một session | Có thể dùng lại kết quả local | Thông thường phải đọc lại qua các tầng tiếp theo |
| Hỗ trợ ánh xạ trong cùng lượt thực thi | Có | Có |
| Giữ nhiều kết quả khác nhau trong session dài | Có thể tăng dần | Giảm việc giữ kết quả qua nhiều lượt |
| Bảo đảm thấy commit mới nhất của giao dịch khác | Không | Cũng không; còn phụ thuộc cache cấp hai và isolation |

Thay đổi phạm vi local cache cần xuất phát từ nhu cầu về vòng đời dữ liệu và bộ nhớ. Nó không thay thế việc chọn transaction isolation hoặc xây dựng chính sách cache cấp hai.

## 10. Những thao tác không tự làm mới local cache

### 10.1. `useCache="false"`

```xml
<select id="findById" resultMap="productMap" useCache="false">
    SELECT id, name, price FROM product WHERE id = #{id}
</select>
```

Cờ này điều khiển việc dùng cache cấp hai của statement. Nó không yêu cầu executor bỏ qua local cache. Trong cùng session có phạm vi `SESSION`, gọi lặp statement vẫn có thể dùng kết quả local.

### 10.2. `cacheEnabled=false`

Thiết lập toàn cục sau không phải công tắc tắt cache cấp một:

```xml
<setting name="cacheEnabled" value="false"/>
```

Ứng dụng vẫn cần hiểu local cache ngay cả khi chưa từng khai báo `<cache/>` trong mapper.

### 10.3. TTL và `flushInterval` của `<cache>`

Thuộc tính như `flushInterval` thuộc cấu hình cache cấp hai. Không dùng nó để giải thích khi nào local cache của một `SqlSession` tự hết hạn.

### 10.4. Ghi bằng JDBC trực tiếp hoặc bằng session khác

```text
Session A: SELECT product 10 -> giữ kết quả local
Session B: UPDATE product 10 -> COMMIT
Session A: SELECT product 10 -> có thể dùng kết quả local cũ
```

Session B không biết local cache của A. Tương tự, nếu ứng dụng dùng JDBC trực tiếp, `JdbcTemplate`, một framework khác hoặc một tiến trình bên ngoài để ghi, session MyBatis hiện tại không tự nhận thông báo để xóa local cache.

Ngay cả khi thao tác JDBC trực tiếp dùng cùng connection giao dịch, executor MyBatis cũng không tự suy ra rằng application code vừa chạy DML. Nếu cần đọc lại qua MyBatis, phải chủ động xử lý local cache và các điều kiện quan sát dữ liệu liên quan.

### 10.5. `flushStatements()`

Trong BATCH executor, `flushStatements()` gửi các DML đã gom xuống JDBC. DML đã đi qua đường update thường xóa local cache từ lúc được tiếp nhận. Vì vậy, có thể quan sát cache đã rỗng quanh một lần flush nhưng không nên quy nguyên nhân cho API flush.

`flushStatements()` không phải API xóa local cache tổng quát và cũng không phải commit. Khi cần xóa cache, gọi `clearCache()`; khi cần thực thi batch, gọi `flushStatements()`; khi cần kết thúc giao dịch, dùng cơ chế giao dịch thích hợp.

## 11. Xóa cache không bảo đảm thấy dữ liệu mới nhất toàn hệ thống

Giả sử session A đang ở trong một giao dịch có snapshot đọc ổn định. Session B cập nhật sản phẩm và commit. Session A gọi `clearCache()` rồi truy vấn lại.

Có hai lớp cần phân biệt:

1. **Lớp MyBatis:** mục local cache cũ đã bị xóa, nên không còn là nguồn cung cấp kết quả ở lần đọc đó.
2. **Lớp cơ sở dữ liệu:** giao dịch A vẫn có thể nhìn snapshot cũ theo isolation và cơ chế của hệ quản trị cơ sở dữ liệu.

Do đó, kết quả không đổi sau `clearCache()` không tự chứng minh lệnh xóa cache không hoạt động. Cần kiểm tra SQL có thực sự được gửi, cache cấp hai có tham gia không, cùng isolation và thời điểm bắt đầu giao dịch.

Không dùng `clearCache()` làm cơ chế kiểm soát cạnh tranh. Nếu yêu cầu nghiệp vụ cần ngăn cập nhật mất dữ liệu, hãy dùng phương án thích hợp như optimistic locking, câu lệnh cập nhật có điều kiện hoặc khóa của cơ sở dữ liệu.

## 12. Vòng đời cache khi tích hợp Spring

Trong một giao dịch Spring, MyBatis-Spring thường giữ một `SqlSession` gắn với `SqlSessionFactory` và giao dịch hiện tại. Nhiều mapper cùng factory có thể cùng dùng session này.

```java
@org.springframework.transaction.annotation.Transactional
public void adjustPrice(long id, java.math.BigDecimal newPrice) {
    Product first = productMapper.findById(id);
    productMapper.updatePrice(id, newPrice);
    Product second = productMapper.findById(id);
}
```

Local cache bị xóa khi update đi qua executor. Phương thức đọc sau update không được dùng lại mục local cache của lần đọc trước. Điều này không có nghĩa mọi cache bên ngoài hay mọi session khác đã được xóa.

Nếu cần xóa chủ động, có thể inject `SqlSessionTemplate` phù hợp rồi gọi:

```java
sqlSessionTemplate.clearCache();
```

Trong giao dịch hiện tại, lời gọi phải trỏ tới đúng factory/session đang được các mapper sử dụng. Với nhiều template, factory hoặc `DataSource`, cần phân biệt bean rõ ràng. Gọi `clearCache()` trên một template không liên quan không làm cache của mapper đích biến mất.

Ngoài giao dịch Spring, mỗi thao tác qua template thường có một vòng đời session ngắn riêng. Vì vậy, hai lần gọi mapper kế tiếp ở tầng service không mặc nhiên chia sẻ local cache như hai lần gọi trong một `SqlSession` tự mở.

Không gọi `commit()`, `rollback()` hay `close()` trên `SqlSessionTemplate` để điều khiển cache. Đây là các thao tác do Spring quản lý và template không cho application code tự thực hiện. Hãy xác định đúng ranh giới giao dịch, rồi dùng `clearCache()` nếu chỉ muốn bỏ kết quả local.

Một giao dịch cũng không tự lan sang `@Async`, `CompletableFuture` hoặc luồng tự tạo. Cache của session ở luồng gọi không nên được hiểu là một cache dùng chung cho các tác vụ đó.

## 13. Một số tình huống đặc biệt

### 13.1. SQL ghi dữ liệu được khai báo dưới `<select>`

Một số cơ sở dữ liệu hỗ trợ SQL ghi và trả dữ liệu, chẳng hạn `UPDATE ... RETURNING`. Nếu mapped statement được khai báo như SELECT, không được suy luận rằng mọi hành vi của đường update sẽ tự áp dụng.

Với phiên bản MyBatis hỗ trợ, cần cấu hình statement trả dữ liệu ghi đúng mục đích, bao gồm `affectData="true"` để quản lý trạng thái giao dịch phù hợp và `flushCache="true"` khi cần vô hiệu hóa cache. `useCache="false"` giúp tránh cache cấp hai cho kết quả này. Cú pháp SQL và tính hỗ trợ phụ thuộc cơ sở dữ liệu.

Điểm chính là local cache phản ứng theo đường thực thi và metadata của MyBatis, không phải một bộ phân tích SQL có thể tự nhận diện mọi tác dụng phụ.

### 13.2. Stored procedure có tác dụng ghi

Nếu một stored procedure thay đổi dữ liệu nhưng được gọi theo một đường truy vấn, ứng dụng cần khai báo và quản lý tác dụng đó rõ ràng. Đừng dựa vào tên thủ tục hoặc nội dung bên trong cơ sở dữ liệu để kỳ vọng MyBatis tự xóa cache đúng lúc.

### 13.3. Nhiều mapper cùng một session

Local cache thuộc session, không thuộc riêng từng namespace. Một DML chạy qua mapper A có thể khiến kết quả local của mapper B trong cùng session bị xóa. Ngược lại, cùng namespace nhưng chạy qua hai session không chia sẻ local cache.

## 14. Cách kiểm tra hành vi mà không nhầm với isolation hoặc cache cấp hai

Một kiểm thử tập trung vào local cache nên:

1. Dùng một session rõ ràng và tạm không bật cache cấp hai cho mapper thử nghiệm.
2. Ghi nhận số lần JDBC thực sự thực thi SELECT bằng log hoặc công cụ đếm truy vấn phù hợp.
3. Gọi cùng statement và cùng tham số hai lần để quan sát lần tái sử dụng.
4. Thực hiện đúng một thao tác cần kiểm tra, chẳng hạn `clearCache()` hoặc update.
5. Gọi lại truy vấn và đối chiếu số lần SQL thực thi cùng trạng thái dữ liệu.

Các kịch bản có giá trị:

| Kịch bản | Điều cần xác minh |
|---|---|
| Hai SELECT giống nhau trong `SESSION` | Lần hai có thể không gửi SQL |
| SELECT, `clearCache()`, SELECT | Lần sau không dùng mục local cache trước đó |
| SELECT, update ảnh hưởng 0 dòng, SELECT | DML vẫn làm local cache bị xóa |
| SELECT, DML có `flushCache="false"`, SELECT | Local cache vẫn bị xóa bởi đường update |
| SELECT có `useCache="false"` lặp lại | Local cache vẫn có thể được dùng |
| Hai lời gọi độc lập trong `STATEMENT` | Không giữ kết quả local qua hai lời gọi |
| Sửa thuộc tính đối tượng đã đọc | Có thể quan sát cùng thay đổi qua kết quả local |
| Session khác ghi dữ liệu | Session hiện tại không tự vô hiệu hóa cache |

Không chỉ dùng `assertSame()` để chứng minh mọi lần truy vấn đều dùng cache: mapper, plugin hoặc cách ánh xạ có thể tác động đến đối tượng trả về. Quan sát SQL giúp kiểm tra trực tiếp việc có thực thi truy vấn hay không.

Khi kiểm thử với Spring, cần biết test có đang được bao bởi một giao dịch tự rollback hay không. Điều này ảnh hưởng vòng đời session, thời điểm commit và cách connection khác quan sát dữ liệu.

## 15. Chọn thao tác theo mục tiêu

| Mục tiêu | Cách thực hiện phù hợp |
|---|---|
| Bỏ kết quả truy vấn đã giữ trong session hiện tại | `SqlSession.clearCache()` hoặc `SqlSessionTemplate.clearCache()` đúng session |
| Ghi thay đổi dữ liệu qua MyBatis | Dùng DML mapper; local cache của session được xóa theo đường update |
| Đọc bằng statement luôn xóa cache local trước lần gọi cấp ngoài | Cân nhắc `flushCache="true"`, kiểm soát thêm cache cấp hai |
| Tránh giữ kết quả local qua nhiều lời gọi truy vấn | Cân nhắc `localCacheScope=STATEMENT` hoặc rút ngắn session |
| Thực thi các DML đã gom ở batch executor | `flushStatements()`, đồng thời giữ đúng ranh giới giao dịch |
| Làm thay đổi giao dịch trở nên bền vững | Commit bằng cơ chế quản lý giao dịch đang dùng |
| Đồng bộ cache giữa nhiều session hoặc nhiều máy | Thiết kế cơ chế khác phù hợp; local cache không cung cấp chức năng đó |

Hiểu rõ thao tác nào xóa cache và thao tác nào chỉ làm thay đổi dữ liệu giúp dự đoán đúng kết quả đọc. Với local cache của MyBatis, ba điều cần theo dõi là session nào sở hữu cache, ranh giới nào đã vô hiệu hóa nó và kết quả sau đó được lấy từ local cache, cache cấp hai hay cơ sở dữ liệu.