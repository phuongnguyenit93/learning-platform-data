# Lộ trình học từ truy vấn đơn giản tới tích hợp và vận hành

## 1. Mục tiêu của lộ trình

MyBatis giúp ứng dụng Java thực thi SQL do lập trình viên chủ động viết, đồng thời ánh xạ tham số đầu vào và kết quả truy vấn về đối tượng. Vì vậy, học MyBatis cần đi cùng ba năng lực: hiểu SQL đang chạy, quản lý đúng vòng đời truy cập dữ liệu và quan sát được hành vi của ứng dụng khi có lỗi hoặc tải lớn.

Bài học thuộc chương **Định hướng** của module **MYBATIS**. Lộ trình dưới đây đi từ một truy vấn đọc dữ liệu đến Mapper, SqlSession, resultMap, SQL động, TypeHandler, giao dịch, cache, batch, tích hợp Spring Boot, kiểm thử và tối ưu truy vấn. Mỗi chặng tạo một sản phẩm có thể chạy hoặc kiểm chứng; tiêu chí chuyển chặng là hành vi quan sát được, không chỉ là đã đọc xong tài liệu.

Sau lộ trình, bạn cần có khả năng:

- Viết và đọc được SQL cho một chức năng nghiệp vụ cụ thể.
- Giải thích dữ liệu đi từ tham số Java đến câu SQL, rồi từ từng dòng kết quả trở về đối tượng Java như thế nào.
- Xác định ai mở, quản lý và đóng SqlSession hoặc giao dịch trong từng môi trường chạy.
- Kiểm thử được ánh xạ, dữ liệu biên, rollback và các tình huống đồng thời quan trọng.
- Dựa vào số đo để lựa chọn cách phân trang, chiến lược tải dữ liệu, cache hoặc batch.
- Triển khai thay đổi truy cập dữ liệu với khả năng phát hiện lỗi và khôi phục vận hành.

Không cần học hết mọi tính năng MyBatis trước khi viết truy vấn đầu tiên. Tuy nhiên, trước khi dùng một tính năng trong chức năng thực tế, cần hiểu rõ phạm vi tác dụng và cách kiểm chứng của nó.

## 2. Bài toán xuyên suốt: quản lý đơn hàng

Dùng một ứng dụng quản lý đơn hàng nhỏ để nối các chặng học với nhau. Lược đồ khái niệm gồm:

| Bảng | Một số cột | Vai trò |
| --- | --- | --- |
| `customers` | `id`, `name`, `email` | Thông tin khách hàng |
| `products` | `id`, `name`, `price`, `stock` | Sản phẩm, giá và tồn kho |
| `orders` | `id`, `customer_id`, `status`, `total_amount`, `created_at` | Thông tin chung của đơn hàng |
| `order_items` | `id`, `order_id`, `product_id`, `quantity`, `unit_price` | Các dòng hàng trong đơn |

Các kiểu dữ liệu, cách sinh khóa và cú pháp phân trang phải được chọn theo hệ quản trị cơ sở dữ liệu bạn sử dụng. Ví dụ trong bài nhấn mạnh trình tự học và hợp đồng dữ liệu; không giả định một cú pháp SQL dùng được cho mọi cơ sở dữ liệu.

Bắt đầu với một cơ sở dữ liệu phát triển riêng và dữ liệu thử có chủ đích: khách chưa có đơn, đơn có nhiều dòng hàng, sản phẩm hết hàng, tên có dấu, trường cho phép `NULL` và danh sách tìm kiếm không có kết quả. Những dữ liệu này giúp phát hiện vấn đề mà một bản ghi “đẹp” duy nhất thường che khuất.

Sản phẩm cuối cùng của lộ trình là một chức năng tạo và tra cứu đơn hàng có giao dịch, truy vấn tìm kiếm, kiểm thử tích hợp và khả năng quan sát SQL khi vận hành.

## 3. Chuẩn bị nền tảng và môi trường

### Kiến thức cần có

| Nền tảng | Điều cần làm được trước khi đi sâu |
| --- | --- |
| Java | Viết lớp, interface, generic cơ bản; hiểu ngoại lệ và `try-with-resources` |
| SQL | Viết `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `JOIN`, điều kiện lọc và sắp xếp |
| Cơ sở dữ liệu quan hệ | Hiểu khóa chính, khóa ngoại, `NULL`, ràng buộc và chỉ mục |
| JDBC | Nhận biết vai trò của Connection, PreparedStatement, ResultSet và commit/rollback |
| Kiểm thử | Thiết lập dữ liệu đầu vào, gọi hành vi cần thử và kiểm tra kết quả |

Không bắt buộc thành thạo JDBC ở mức triển khai mọi chi tiết, nhưng phải hiểu những việc MyBatis đang thay bạn thực hiện. MyBatis hỗ trợ thực thi và ánh xạ; nó không tự quyết định thiết kế bảng, ý nghĩa giao dịch hay tính hiệu quả của SQL.

### Những thứ cần chuẩn bị

- Một dự án Java có công cụ quản lý phụ thuộc phù hợp với môi trường học.
- Một cơ sở dữ liệu thử và tài khoản có quyền đúng với bài thực hành.
- Script tạo lược đồ và dữ liệu mẫu có thể chạy lại.
- Cấu hình kết nối tách khỏi mã nguồn; không đưa mật khẩu thật vào ví dụ hoặc kho mã.
- Một cách nhìn thấy SQL, thời gian thực thi và lỗi trong môi trường phát triển.

Ở giai đoạn đầu có thể dùng MyBatis trực tiếp trong chương trình Java nhỏ. Sau khi nắm vòng đời tài nguyên, đưa cùng chức năng vào Spring Boot để hiểu phần việc được framework tiếp quản.

## 4. Bản đồ các chặng học

| Chặng | Câu hỏi chính | Sản phẩm thực hành |
| --- | --- | --- |
| 1. Truy vấn đầu tiên | Một lời gọi Java trở thành SQL như thế nào? | Đọc khách hàng theo mã |
| 2. Tham số và ghi dữ liệu | Truyền dữ liệu và kiểm tra số dòng tác động thế nào? | CRUD khách hàng |
| 3. Ánh xạ kết quả | Cột SQL trở thành thuộc tính Java ra sao? | Chi tiết đơn hàng và DTO báo cáo |
| 4. SQL động | Ghép điều kiện tìm kiếm an toàn thế nào? | Tìm đơn hàng với nhiều bộ lọc |
| 5. TypeHandler | Biểu diễn kiểu nghiệp vụ trong cơ sở dữ liệu thế nào? | Ánh xạ mã trạng thái ổn định |
| 6. Giao dịch | Nhiều thao tác cùng thành công hoặc cùng thất bại thế nào? | Tạo đơn và trừ tồn kho |
| 7. Spring Boot | Tổ chức Mapper, service và giao dịch thế nào? | Chức năng nghiệp vụ được tích hợp |
| 8. Kiểm thử | Làm sao biết truy vấn và giao dịch thực sự đúng? | Bộ kiểm thử tích hợp |
| 9. Hiệu năng, cache, batch | Điểm nghẽn nằm ở đâu và cải thiện bằng cách nào? | Báo cáo đo và một tối ưu có kiểm chứng |
| 10. Vận hành | Phát hiện, chẩn đoán và khôi phục lỗi thế nào? | Hướng dẫn vận hành ngắn |

Đây là thứ tự ưu tiên, không phải các hộp kiến thức tách biệt. Kiểm thử và quan sát SQL bắt đầu từ chặng 1; chặng 8 hệ thống hóa chúng. Cache và batch được học sau giao dịch vì cả hai đều có thể làm hành vi đọc, ghi và phát hiện lỗi khó suy luận hơn.

## 5. Chặng 1 — Thực hiện một truy vấn đọc đơn giản

### Mục tiêu

Hiểu vai trò của các thành phần cốt lõi:

- **SqlSessionFactory**: được xây dựng từ cấu hình, dùng để tạo SqlSession; thông thường được dùng lâu dài trong ứng dụng.
- **SqlSession**: đại diện cho phiên làm việc với MyBatis và cung cấp thao tác thực thi, lấy Mapper, commit hoặc rollback trong cách dùng trực tiếp.
- **Mapper interface**: khai báo các thao tác dữ liệu dưới dạng phương thức Java.
- **Mapped statement**: định nghĩa SQL và thông tin ánh xạ tương ứng với một thao tác.

SqlSession thông thường không được chia sẻ giữa các luồng. Mapper lấy từ một SqlSession trực tiếp gắn với vòng đời của phiên đó; không giữ Mapper này để sử dụng sau khi phiên đã đóng.

### Thực hành

Bắt đầu bằng truy vấn tìm khách hàng theo khóa chính. Có thể dùng annotation cho truy vấn ngắn để giảm số thành phần phải quan sát cùng lúc:

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

Với điều kiện `SqlSessionFactory` đã cấu hình kết nối và đăng ký Mapper, phần sử dụng trực tiếp có dạng:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);
    String name = mapper.findNameById(101L);
    System.out.println(name);
}
```

Các kiểu `SqlSession` trong ví dụ thuộc package `org.apache.ibatis.session`. Đoạn mã minh họa vòng đời sử dụng; việc cấu hình factory và dữ liệu thử cần hoàn thành trong dự án thực hành.

`#{id}` biểu diễn tham số được bind qua cơ chế prepared statement. Nó không phải phép nối chuỗi SQL. Khi truy vấn một giá trị mà không tìm thấy dòng phù hợp, cần xử lý kết quả `null`; lựa chọn kiểu trả về tham chiếu như `String` giúp biểu diễn trường hợp đó.

### Tiêu chí hoàn thành

- Chạy được truy vấn với mã tồn tại và mã không tồn tại.
- Chỉ ra được nơi khai báo SQL và nơi thực thi lời gọi Java.
- Quan sát được giá trị tham số và câu SQL trong môi trường học.
- Chứng minh phiên đã được đóng kể cả khi có ngoại lệ.

## 6. Chặng 2 — Tham số, CRUD và hợp đồng phương thức

### Mục tiêu

Học cách truyền nhiều tham số, dùng đối tượng làm đầu vào và xác định rõ ý nghĩa của kết quả trả về. Từ đây, mỗi phương thức Mapper cần có hợp đồng: đầu vào hợp lệ là gì, không tìm thấy dữ liệu thì sao, số dòng được kỳ vọng là bao nhiêu.

```java
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface CustomerWriteMapper {
    @Update("UPDATE customers SET email = #{email} WHERE id = #{id}")
    int updateEmail(@Param("id") long id,
                    @Param("email") String email);
}
```

Giá trị `int` là số dòng mà driver báo bị tác động. Service cần diễn giải kết quả theo hợp đồng nghiệp vụ và hành vi của cơ sở dữ liệu, driver; không mặc định mọi giá trị khác `1` đều có cùng một ý nghĩa trên mọi hệ quản trị.

### Thực hành

1. Thêm khách hàng, đọc lại, cập nhật và xóa dữ liệu thử.
2. So sánh truyền nhiều tham số có `@Param` với truyền một đối tượng yêu cầu.
3. Tìm hiểu cơ chế lấy khóa được sinh bởi cơ sở dữ liệu theo hệ quản trị đã chọn.
4. Xử lý vi phạm ràng buộc, chẳng hạn email bị trùng nếu lược đồ quy định email duy nhất.
5. Khi ghi dữ liệu bằng SqlSession trực tiếp, xác định chế độ auto-commit và thực hiện commit hoặc rollback theo luồng xử lý.

### Điểm cần tránh

Không dùng `${...}` để đưa trực tiếp dữ liệu người dùng vào điều kiện SQL. `${...}` là thay thế văn bản và có thể tạo SQL injection. Những phần cú pháp không bind được như tên cột sắp xếp cần được chọn từ danh sách cố định do ứng dụng kiểm soát.

### Tiêu chí hoàn thành

Có thể giải thích một thao tác ghi đã được commit hay chưa, điều kiện nào khiến nó thất bại, và cách caller nhận biết trường hợp dữ liệu không tồn tại.

## 7. Chặng 3 — Ánh xạ kết quả và thiết kế mô hình đọc

### Mục tiêu

Chuyển từ một giá trị đơn sang đối tượng có nhiều thuộc tính. Hiểu ánh xạ tên cột, alias và `resultMap`; sau đó mới mở rộng sang quan hệ một-một và một-nhiều.

Ví dụ sau là một phần của Mapper XML, giả định lớp `OrderSummary` có các thuộc tính JavaBean tương ứng:

```xml
<resultMap id="orderSummaryMap" type="com.example.order.OrderSummary">
    <id property="id" column="order_id"/>
    <result property="customerName" column="customer_name"/>
    <result property="totalAmount" column="total_amount"/>
</resultMap>

<select id="findSummaryById" resultMap="orderSummaryMap">
    SELECT o.id AS order_id,
           c.name AS customer_name,
           o.total_amount
    FROM orders o
    JOIN customers c ON c.id = o.customer_id
    WHERE o.id = #{id}
</select>
```

Đặt các phần tử này trong `<mapper>` có namespace khớp tên đầy đủ của Mapper interface. Khai báo phương thức `findSummaryById` tương ứng và gắn `@Param("id")` cho tham số đầu vào. Không đồng thời khai báo lại cùng statement đó bằng annotation SQL.

### Thực hành

- Tạo DTO phục vụ màn hình danh sách đơn hàng, chỉ chứa các cột cần hiển thị.
- Ánh xạ số tiền bằng kiểu phù hợp như `BigDecimal`, đồng thời xét precision và scale của cột.
- Thử trường `NULL`, tên cột khác tên thuộc tính và các cột trùng tên khi JOIN.
- Tải một đơn có nhiều dòng hàng bằng ánh xạ collection; xác định khóa nhận diện cho đối tượng cha và con.
- So sánh tải bằng JOIN với tải bằng truy vấn lồng nhau, đồng thời đếm số câu SQL thực thi.

### Tiêu chí hoàn thành

Đọc được một `resultMap` và giải thích từng thuộc tính lấy dữ liệu từ cột nào. Không có đối tượng cha bị nhân bản ngoài ý muốn, không mất dòng hàng và không phát sinh thêm truy vấn mà bạn không biết.

Đặc biệt, phân trang trên tập dòng sau JOIN một-nhiều có thể cắt ngang dữ liệu của một đối tượng cha. Cần thiết kế phân trang theo đơn hàng, chẳng hạn chọn tập mã đơn trước rồi tải chi tiết cho tập mã đó.

## 8. Chặng 4 — SQL động và tìm kiếm có phân trang

### Mục tiêu

Xây dựng một truy vấn có bộ lọc tùy chọn mà vẫn kiểm soát cấu trúc SQL. Các thành phần cần học gồm `if`, `choose`, `where`, `set`, `trim` và `foreach`.

Ví dụ một phần Mapper XML tìm mã đơn hàng:

```xml
<select id="searchIds" resultType="long">
    SELECT id
    FROM orders
    <where>
        <if test="customerId != null">
            customer_id = #{customerId}
        </if>
        <if test="status != null and status != ''">
            AND status = #{status}
        </if>
    </where>
    ORDER BY created_at DESC, id DESC
</select>
```

Ví dụ chưa thêm phân trang vì cú pháp giới hạn dòng phụ thuộc cơ sở dữ liệu. Khi bổ sung, cần giới hạn kích thước trang và dùng thứ tự ổn định; khóa chính trong `ORDER BY` giúp phân định các dòng có cùng thời điểm tạo.

### Thực hành

1. Tìm đơn theo khách hàng, trạng thái, khoảng thời gian và danh sách mã.
2. Xác định rõ ý nghĩa của bộ lọc không có giá trị: bỏ lọc, tìm `NULL`, hay từ chối yêu cầu.
3. Với danh sách rỗng dùng cho `IN`, quy định rõ trả kết quả rỗng hay bỏ điều kiện; không vô tình mở rộng truy vấn thành đọc toàn bộ dữ liệu.
4. Với cập nhật động, xử lý trường hợp không có trường nào cần sửa để tránh SQL không hợp lệ.
5. Chọn trường sắp xếp bằng allowlist; không nhận nguyên đoạn SQL từ client.
6. Kiểm tra cả truy vấn dữ liệu và truy vấn đếm nếu giao diện cần tổng số bản ghi.

### Tiêu chí hoàn thành

Các tổ hợp bộ lọc đã có dữ liệu thử đại diện. Không sinh `WHERE` hoặc `SET` thừa, không tạo `IN ()`, không có đường đi cho đầu vào tùy ý trở thành cú pháp SQL.

## 9. Chặng 5 — TypeHandler và hợp đồng biểu diễn dữ liệu

### Mục tiêu

Hiểu TypeHandler là cầu nối chuyển giá trị giữa kiểu Java và kiểu JDBC. Dùng nó khi hợp đồng lưu trữ không được đáp ứng rõ ràng bởi ánh xạ sẵn có.

Ví dụ, enum Java có thể gồm `NEW`, `PAID`, `CANCELLED`, trong khi cơ sở dữ liệu lưu các mã ổn định `N`, `P`, `C`. TypeHandler có thể chuyển đổi hai chiều theo một bảng mã tường minh. Trước khi tự viết handler, cần kiểm tra handler sẵn có và cách cấu hình của dự án.

### Thực hành

- Tạo ánh xạ mã trạng thái có chiều ghi và chiều đọc đối xứng.
- Quy định cách xử lý `NULL` và mã chưa biết trong cơ sở dữ liệu.
- Đăng ký handler trong phạm vi phù hợp, tránh vô tình thay đổi toàn bộ thuộc tính có cùng kiểu Java.
- Thử ghi rồi đọc lại và thử đọc dữ liệu không hợp lệ được chuẩn bị riêng.

Không nên dùng ordinal của enum như một hợp đồng lưu trữ lâu dài nếu thứ tự hằng số có thể thay đổi. Với thời gian, cần thống nhất ý nghĩa múi giờ cùng kiểu cột và kiểu Java; một TypeHandler không tự giải quyết mọi khác biệt ngữ nghĩa thời gian.

### Tiêu chí hoàn thành

Có thể mô tả chính xác một giá trị nghiệp vụ được lưu thành gì và được đọc lại thành gì, kể cả các trường hợp dữ liệu ngoài dự kiến.

## 10. Chặng 6 — Giao dịch và tính nhất quán nghiệp vụ

### Mục tiêu

Đưa nhiều câu SQL vào một đơn vị nghiệp vụ. Chức năng tạo đơn hàng phải nhất quán giữa thông tin đơn, các dòng hàng và tồn kho.

Một luồng xử lý điển hình:

1. Kiểm tra yêu cầu và tính toán dữ liệu cần lưu.
2. Giảm tồn kho bằng câu lệnh có điều kiện tồn kho còn đủ.
3. Kiểm tra số dòng cập nhật cho từng sản phẩm.
4. Ghi đơn và các dòng hàng.
5. Commit khi toàn bộ thao tác thành công; rollback khi một bước bắt buộc thất bại.

Ví dụ giảm tồn kho có điều kiện:

```sql
UPDATE products
SET stock = stock - #{quantity}
WHERE id = #{productId}
  AND stock >= #{quantity}
```

`quantity` phải được kiểm tra là số dương trước khi gọi Mapper. Nếu không có dòng bị cập nhật, service phải xử lý trường hợp sản phẩm không tồn tại hoặc tồn kho không đủ theo hợp đồng nghiệp vụ. Khi tạo đơn nhiều sản phẩm, thất bại ở một sản phẩm phải khiến những cập nhật trước đó trong cùng giao dịch được rollback.

### Thực hành

- Tạo đơn thành công và kiểm tra dữ liệu của tất cả bảng liên quan.
- Cố ý làm bước ghi dòng hàng thất bại sau khi đã cập nhật tồn kho; xác minh dữ liệu quay về trạng thái trước giao dịch.
- Gửi hai yêu cầu đồng thời cho sản phẩm chỉ còn một đơn vị.
- Tìm hiểu isolation level, khóa, deadlock và timeout trong cơ sở dữ liệu đang dùng.
- Với nghiệp vụ có thể được gửi lại, thiết kế cơ chế chống tạo trùng trước khi áp dụng retry.

MyBatis không tự chọn ranh giới giao dịch đúng cho nghiệp vụ. Một chuỗi thao tác có kiểm tra rồi ghi vẫn có thể gặp tranh chấp nếu thiết kế đồng thời không phù hợp. Retry cũng có thể tạo đơn trùng nếu thao tác không có tính idempotent hoặc khóa nghiệp vụ bảo vệ.

### Tiêu chí hoàn thành

Chứng minh được cả commit và rollback bằng trạng thái dữ liệu thực tế. Có một kiểm thử hoặc thí nghiệm đồng thời thể hiện quy tắc không bán vượt tồn kho.

## 11. Chặng 7 — Tích hợp Spring Boot và tổ chức ứng dụng

### Mục tiêu

Sau khi hiểu cách dùng trực tiếp, tích hợp MyBatis vào Spring Boot để quản lý DataSource, Mapper và giao dịch thông qua cơ chế của Spring cùng MyBatis-Spring.

Cấu trúc trách nhiệm nên rõ ràng:

| Thành phần | Trách nhiệm |
| --- | --- |
| Controller hoặc lớp tiếp nhận yêu cầu | Nhận đầu vào, chuyển đổi dữ liệu, trả kết quả |
| Service | Thực hiện quy tắc nghiệp vụ và xác định ranh giới giao dịch |
| Mapper | Mô tả thao tác SQL và hợp đồng tham số/kết quả |
| Cơ sở dữ liệu | Thực thi SQL, ràng buộc và cơ chế đồng thời |

### Thực hành

- Chọn bộ phiên bản Java, Spring Boot và thư viện tích hợp tương thích với dự án thực hành.
- Cấu hình DataSource, vị trí XML và quét Mapper một cách tường minh.
- Inject Mapper được Spring quản lý vào service.
- Đặt `@Transactional` trên ranh giới nghiệp vụ phù hợp và kiểm tra điều kiện để proxy giao dịch thực sự có hiệu lực.
- Xác minh quy tắc rollback với loại ngoại lệ mà chức năng sử dụng; không mặc định mọi ngoại lệ đều có cùng hành vi rollback.

Khi dùng Mapper do MyBatis-Spring quản lý, vòng đời phiên và giao dịch được phối hợp bởi cơ chế tích hợp. Không tự gọi commit, rollback hoặc đóng phiên được quản lý như khi dùng SqlSession trực tiếp.

Cần phân biệt SqlSession thông thường với cơ chế `SqlSessionTemplate` trong môi trường Spring. Cảnh báo không chia sẻ một SqlSession trực tiếp giữa các luồng không đồng nghĩa phải tự tạo một Mapper mới mỗi lần gọi service trong ứng dụng Spring.

### Tiêu chí hoàn thành

Có thể lần theo một yêu cầu từ lớp tiếp nhận đến SQL và giải thích vì sao tất cả Mapper trong chức năng tạo đơn tham gia đúng giao dịch. Thử lỗi giữa chừng vẫn rollback như ở chặng trước.

## 12. Chặng 8 — Kiểm thử truy cập dữ liệu có hệ thống

### Mục tiêu

Kiểm tra SQL, ánh xạ và giao dịch với cơ sở dữ liệu thực thi được các câu lệnh đó. Mock Mapper phù hợp cho một số kiểm thử logic service, nhưng không chứng minh được SQL hoặc `resultMap` đúng.

Ưu tiên môi trường kiểm thử gần với hệ quản trị đích. Cơ sở dữ liệu nhúng khác loại có thể bỏ sót khác biệt về cú pháp, kiểu dữ liệu, khóa, so sánh chuỗi hoặc isolation.

### Ma trận kiểm thử tối thiểu

| Nhóm | Tình huống đại diện | Điều cần xác minh |
| --- | --- | --- |
| Truy vấn đơn | Có và không có dữ liệu | Đúng đối tượng hoặc kết quả rỗng theo hợp đồng |
| Tham số | `NULL`, chuỗi có dấu, ký tự đặc biệt | Bind đúng, không biến đầu vào thành cú pháp SQL |
| Ánh xạ | JOIN nhiều dòng, cột trùng tên | Không mất hoặc nhân bản đối tượng ngoài ý muốn |
| SQL động | Thiếu bộ lọc, nhiều bộ lọc, danh sách rỗng | SQL hợp lệ và phạm vi dữ liệu đúng |
| Ghi dữ liệu | Khóa ngoại hoặc giá trị duy nhất bị vi phạm | Lỗi được xử lý và dữ liệu nhất quán |
| Giao dịch | Lỗi sau bước ghi đầu tiên | Tất cả thay đổi bắt buộc được rollback |
| Đồng thời | Hai yêu cầu tranh cùng tồn kho | Quy tắc nghiệp vụ vẫn được giữ |
| TypeHandler | Giá trị hợp lệ, `NULL`, mã lạ | Hợp đồng chuyển đổi được thực hiện |

Dữ liệu kiểm thử phải độc lập, thiết lập lại được và không phụ thuộc vào thứ tự chạy. Đối với giao dịch, kiểm thử chỉ chạy bên trong một giao dịch luôn rollback ở cuối có thể che khuất hành vi commit, ràng buộc trì hoãn hoặc lỗi tại ranh giới thực tế. Cần có tình huống kiểm tra trạng thái sau khi giao dịch nghiệp vụ đã kết thúc.

### Tiêu chí hoàn thành

Một lỗi cố ý trong SQL, ánh xạ hoặc ranh giới giao dịch khiến kiểm thử tương ứng thất bại. Bộ kiểm thử không chỉ xác nhận “không ném ngoại lệ” mà kiểm tra giá trị và trạng thái dữ liệu.

## 13. Chặng 9 — Đo hiệu năng, hiểu cache và thực hành batch

### Bước 1: đo trước khi thay đổi

Chuẩn bị tập dữ liệu đủ phản ánh chức năng: số đơn, số dòng hàng mỗi đơn và độ chọn lọc của bộ lọc. Ghi lại số SQL cho một yêu cầu, số dòng trả về, thời gian thực thi và thời gian toàn bộ yêu cầu.

Nếu một màn hình có 50 đơn mà phát sinh thêm 50 truy vấn lấy khách hàng hoặc dòng hàng, cần phân tích nguy cơ N+1. Nếu chỉ có một SQL nhưng nó đọc lượng dữ liệu rất lớn, giảm số câu SQL chưa chắc giải quyết được điểm nghẽn.

Dùng kế hoạch thực thi của cơ sở dữ liệu để kiểm tra đường truy cập dữ liệu và chỉ mục. Không mặc định thêm chỉ mục cho mọi cột lọc; chỉ mục làm tăng chi phí ghi và cần được đánh giá theo truy vấn thực tế.

### Bước 2: cache sau khi hiểu phạm vi

Cần phân biệt:

- **Local cache** gắn với SqlSession, có phạm vi và quy tắc làm sạch theo cấu hình cùng thao tác thực thi.
- **Cache cấp hai** được cấu hình theo namespace, cần xem xét cách các Mapper chia sẻ cache và làm mất hiệu lực dữ liệu.
- **Cache nghiệp vụ ngoài MyBatis** là một thiết kế khác, có hợp đồng nhất quán riêng.

Thực hành gọi lặp lại truy vấn trong cùng phiên, qua phiên mới, sau cập nhật và sau cập nhật từ một đường ghi khác. Quan sát SQL thực sự được gửi xuống cơ sở dữ liệu. Không kết luận dữ liệu luôn mới chỉ vì thao tác cập nhật trong một Mapper đã làm mất hiệu lực cache của chính namespace đó.

Chỉ bật cache khi đã xác định được dữ liệu nào được phép cũ, trong bao lâu và tất cả đường ghi liên quan được xử lý thế nào. Với quyết định tồn kho trong giao dịch, cần dựa vào cơ chế nhất quán phù hợp ở cơ sở dữ liệu.

### Bước 3: batch cho tác vụ nhiều bản ghi

Thực hành nhập một tập sản phẩm bằng batch với kích thước lô có giới hạn. Phân biệt:

- Gửi nhiều thao tác qua batch executor.
- Flush để thực thi các câu lệnh đã tích lũy.
- Commit để hoàn tất giao dịch.

Flush không đồng nghĩa commit. Với batch, lỗi có thể xuất hiện khi flush hoặc commit thay vì ngay tại lời gọi Mapper ban đầu. Kết quả số dòng và khóa sinh cũng cần được kiểm tra theo driver và cách cấu hình, không diễn giải giống hệt thao tác cập nhật đơn lẻ.

Nếu commit từng lô, các lô trước có thể đã tồn tại khi lô sau thất bại. Nếu dùng một giao dịch cho toàn bộ dữ liệu, phạm vi khóa và chi phí rollback có thể tăng. Phải chọn theo hợp đồng nhập dữ liệu, đồng thời thiết kế cách xử lý chạy lại.

### Tiêu chí hoàn thành

Có báo cáo trước/sau của ít nhất một cải tiến, kèm kiểm tra kết quả nghiệp vụ không đổi. Giải thích được lý do chọn hoặc không chọn cache, batch cho chức năng đang xây dựng.

## 14. Chặng 10 — Chuẩn bị vận hành và thay đổi an toàn

### Mục tiêu

Biến chức năng đã chạy trong môi trường học thành chức năng có thể theo dõi và chẩn đoán. Truy vấn đúng trên vài bản ghi vẫn có thể gặp timeout, chờ khóa hoặc cạn kết nối khi tải tăng.

### Thực hành

- Theo dõi thời gian yêu cầu, số lỗi, truy vấn chậm và trạng thái connection pool.
- Phân biệt timeout khi chờ kết nối, timeout câu lệnh và lỗi chờ khóa theo thông tin môi trường cung cấp.
- Gắn thông tin truy vết để liên hệ yêu cầu nghiệp vụ với lỗi truy cập dữ liệu.
- Chọn mức log phù hợp và che dữ liệu nhạy cảm trong tham số; tránh ghi toàn bộ thông tin khách hàng trong môi trường thật.
- Quản lý thay đổi lược đồ bằng quy trình migration của dự án; kiểm tra tương thích giữa mã ứng dụng và lược đồ trong lúc triển khai.
- Thử một sự cố trong môi trường thử: kết nối lỗi, truy vấn chậm hoặc deadlock; ghi lại dấu hiệu nhận biết và cách xử lý.

Đối với thay đổi ảnh hưởng nhiều dữ liệu, cần thử trước trên dữ liệu đại diện và có phương án phục hồi phù hợp. Rollback giao dịch nghiệp vụ, quay lui phiên bản ứng dụng và khôi phục dữ liệu là những thao tác khác nhau, cần được mô tả riêng trong hướng dẫn vận hành.

### Tiêu chí hoàn thành

Một người khác có thể dùng hướng dẫn của bạn để xác định chức năng lỗi ở lớp nào, tìm SQL liên quan và kiểm tra dữ liệu sau sự cố mà không phải đoán cơ chế giao dịch.

## 15. Cách tổ chức việc học theo sản phẩm

Thay vì ấn định số ngày giống nhau cho mọi người, chia thành bốn mốc bàn giao. Mỗi mốc có kết quả cụ thể:

| Mốc | Nội dung | Bằng chứng hoàn thành |
| --- | --- | --- |
| A. Truy cập cơ bản | Chặng 1–3 | CRUD và DTO đơn hàng đúng với dữ liệu mẫu |
| B. Nghiệp vụ nhất quán | Chặng 4–6 | Tìm kiếm động, TypeHandler và tạo đơn có rollback |
| C. Tích hợp có kiểm chứng | Chặng 7–8 | Service Spring Boot và kiểm thử tích hợp qua/fail có ý nghĩa |
| D. Sẵn sàng vận hành | Chặng 9–10 | Số đo hiệu năng, quyết định cache/batch và hướng dẫn xử lý lỗi |

Với mỗi bài thực hành, giữ một ghi chép ngắn gồm: yêu cầu, SQL dự kiến, dữ liệu biên, kết quả quan sát và điều còn chưa hiểu. Khi gặp lỗi, rút nhỏ trường hợp tái hiện thay vì thay nhiều cấu hình cùng lúc.

Nếu cần dùng Spring Boot ngay từ đầu vì bối cảnh dự án, vẫn nên làm một bài nhỏ sử dụng SqlSession trực tiếp để hiểu vòng đời tài nguyên. Sau đó quay về cách tích hợp của dự án và xác định phần việc framework đang quản lý.

## 16. Những lỗi học tập thường gặp

| Biểu hiện | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Chỉ đọc cấu hình mà chưa chạy SQL | Khó liên hệ lỗi với hành vi thật | Bắt đầu bằng một truy vấn và quan sát tham số |
| Chỉ thử dữ liệu luôn hợp lệ | Bỏ sót `NULL`, ràng buộc, danh sách rỗng | Chuẩn bị dữ liệu biên ngay từ đầu |
| Học XML như tập cú pháp rời rạc | SQL động chạy nhưng phạm vi dữ liệu sai | Viết hợp đồng bộ lọc và thử từng tổ hợp quan trọng |
| Bật cache ngay khi thấy chậm | Khó phân biệt hiệu năng với dữ liệu cũ | Đo SQL và kế hoạch thực thi trước |
| Chỉ mock Mapper | Không phát hiện SQL hoặc ánh xạ sai | Bổ sung kiểm thử với cơ sở dữ liệu |
| Gắn giao dịch mà không thử lỗi giữa chừng | Tưởng có rollback nhưng dữ liệu vẫn lệch | Cố ý gây lỗi sau bước ghi đầu tiên |
| Tối ưu batch chỉ theo tốc độ | Lỗi từng phần và chạy lại không rõ ràng | Xác định ranh giới commit cùng cơ chế phục hồi |

## 17. Tự đánh giá trước khi hoàn tất lộ trình

Bạn nên trả lời được các câu hỏi sau bằng chính dự án thực hành:

1. Một phương thức Mapper được liên kết với SQL nào, và tham số nào được bind vào từng vị trí?
2. Khi truy vấn không có kết quả, caller nhận gì và xử lý ra sao?
3. Vì sao JOIN một-nhiều có thể ảnh hưởng cả ánh xạ lẫn phân trang?
4. Với mỗi bộ lọc vắng mặt hoặc danh sách rỗng, truy vấn có nghĩa gì?
5. Ai quản lý SqlSession và giao dịch trong chương trình Java trực tiếp, và trong Spring Boot?
6. Điều gì xảy ra nếu ghi đơn thành công nhưng ghi một dòng hàng thất bại?
7. Hai yêu cầu cùng mua sản phẩm cuối cùng được phân xử như thế nào?
8. Một yêu cầu tạo ra bao nhiêu SQL và có dấu hiệu N+1 hay không?
9. Sau một cập nhật từ đường ghi khác, cache còn có thể trả dữ liệu cũ ở đâu?
10. Batch thất bại ở thời điểm nào, phần dữ liệu nào có thể đã commit và chạy lại có tạo trùng không?
11. Số đo nào chứng minh tối ưu đã cải thiện chức năng?
12. Khi có truy vấn chậm trong môi trường vận hành, bắt đầu điều tra từ tín hiệu nào?

Khi trả lời được bằng mã, kiểm thử, trạng thái dữ liệu và số đo, bạn đã có nền tảng để đi sâu từng chủ đề MyBatis. Bài học tiếp theo nên bắt đầu bằng một truy vấn nhỏ có kết quả quan sát rõ, rồi tăng dần độ phức tạp theo các mốc của lộ trình.