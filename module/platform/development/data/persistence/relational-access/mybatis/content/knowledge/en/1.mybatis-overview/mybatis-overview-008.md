# Điều kiện kiến thức nền về Java, SQL và giao dịch

## Mục tiêu của bài học

MyBatis giúp ứng dụng Java thực thi SQL do lập trình viên chủ động viết, truyền tham số vào câu lệnh và ánh xạ kết quả về đối tượng Java. Vì vậy, học MyBatis thuận lợi nhất khi bạn đã hiểu những gì diễn ra ở hai phía: chương trình Java và cơ sở dữ liệu quan hệ.

Trong chương **Định hướng** của module **MYBATIS**, bài này giúp bạn xác định mức kiến thức nền cần có trước khi học Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot. Bạn chưa cần biết triển khai tất cả các thành phần đó; điều cần thiết là hiểu vấn đề mà chúng sẽ giải quyết.

Sau bài học, bạn có thể:

- Đọc một lớp Java dùng để nhận kết quả truy vấn và giải thích kiểu dữ liệu của các thuộc tính.
- Viết, đọc và kiểm tra các câu SQL CRUD, JOIN, tổng hợp và truy vấn có điều kiện.
- Giải thích ranh giới giao dịch, `commit`, `rollback` và lỗi cập nhật đồng thời.
- Phân biệt trách nhiệm của SQL, ánh xạ dữ liệu và quản lý giao dịch.
- Tự xác định phần nền tảng cần bổ sung trước khi bắt đầu các bài thực hành MyBatis.

## 1. Bản đồ kiến thức cần chuẩn bị

Không cần trở thành chuyên gia Java hoặc quản trị cơ sở dữ liệu trước khi học MyBatis. Tuy nhiên, bạn nên tự viết được một chương trình Java nhỏ, hiểu một bảng quan hệ và lần theo luồng thực thi từ phương thức Java đến câu SQL.

| Nhóm kiến thức | Mức tối thiểu trước khi học | Vai trò khi học MyBatis |
| --- | --- | --- |
| Java cơ bản | Lớp, đối tượng, phương thức, interface, package | Đọc mô hình dữ liệu và khai báo Mapper |
| Kiểu dữ liệu và collection | Primitive, wrapper, `null`, generic, `List`, `Map` | Truyền tham số và nhận nhiều dòng kết quả |
| Ngoại lệ và tài nguyên | `try`, `catch`, `finally`, try-with-resources | Hiểu lỗi truy cập dữ liệu và vòng đời session |
| SQL quan hệ | Khóa, ràng buộc, CRUD, JOIN, GROUP BY | Viết đúng câu lệnh mà MyBatis thực thi |
| JDBC căn bản | Connection, prepared statement, result set | Hiểu lớp truy cập dữ liệu bên dưới MyBatis |
| Giao dịch | Atomicity, commit, rollback, auto-commit | Bảo vệ tính nhất quán qua nhiều câu lệnh |
| Đồng thời | Hiểu tình huống đọc và sửa cùng một dữ liệu | Nhận biết lost update, isolation và khóa |
| Công cụ | Chạy Java, kết nối DB, xem log, chạy SQL | Kiểm tra độc lập lỗi Java, SQL và cấu hình |

Các kiến thức nâng cao như thiết kế cache nhiều tầng, tối ưu batch lớn hoặc triển khai `TypeHandler` riêng có thể học sau. Không cần trì hoãn việc bắt đầu chỉ vì chưa biết những chủ đề này.

## 2. Java: đọc được hợp đồng dữ liệu và phương thức

### 2.1. Lớp, đối tượng và thuộc tính

Giả sử ứng dụng quản lý sản phẩm cần đọc bảng sau:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    stock INTEGER NOT NULL,
    description VARCHAR(1000)
);
```

Một lớp Java dùng để nhận dữ liệu có thể được viết theo kiểu JavaBean:

```java
import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal price;
    private Integer stock;
    private String description;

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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public Integer getStock() {
        return stock;
    }

    public void setStock(Integer stock) {
        this.stock = stock;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

Bạn cần hiểu rằng tên cột SQL và tên thuộc tính Java thuộc hai mô hình khác nhau. Ví dụ, `unit_price` và `unitPrice` không tự có cùng một tên. Sau này, MyBatis sẽ cần một cách ánh xạ phù hợp như alias, cấu hình hoặc `resultMap`.

Ví dụ dùng constructor không tham số và getter/setter để dễ quan sát dữ liệu. Đây không phải yêu cầu rằng mọi đối tượng MyBatis đều bắt buộc phải có setter: các mô hình dùng constructor cũng có thể được ánh xạ khi được khai báo phù hợp.

### 2.2. Interface và hợp đồng phương thức

Một Mapper thường xuất hiện dưới dạng interface. Trước khi học cách MyBatis tạo đối tượng thực thi, bạn nên đọc được hợp đồng Java thông thường:

```java
import java.util.List;

public interface ProductRepository {
    Product findById(Long id);

    List<Product> findByName(String keyword);

    int updateStock(Long id, int stock);
}
```

Ví dụ trên chỉ minh họa interface Java, chưa phải cấu hình Mapper hoàn chỉnh. Cách đặt tên và liên kết nhiều tham số với SQL sẽ được học riêng.

Những câu hỏi bạn cần trả lời được:

- `findById` nhận kiểu gì và trả về kiểu gì?
- Nếu không tìm thấy, hợp đồng của ứng dụng biểu diễn điều đó bằng cách nào?
- `List<Product>` khác gì một `Product`?
- Giá trị `int` của một phương thức cập nhật có thể dùng làm số dòng bị tác động như thế nào?

Đừng suy ra rằng mọi phương thức trả về `int` đều có nghĩa là mã thành công. Trong truy cập dữ liệu, số dòng bị tác động thường là tín hiệu quan trọng để phát hiện bản ghi không tồn tại hoặc điều kiện cập nhật không còn đúng.

### 2.3. Primitive, wrapper và `null`

Java phân biệt `long` với `Long`, `int` với `Integer`. Primitive không biểu diễn được `null`; wrapper có thể biểu diễn được.

Điều này đặc biệt quan trọng khi đọc cột có thể rỗng hoặc cột từ phía không khớp của một `LEFT JOIN`. Nếu truy vấn trả về SQL `NULL`, bạn cần quyết định đối tượng Java sẽ lưu trạng thái đó ra sao, thay vì mặc nhiên biến nó thành `0`.

```java
Integer stock = null;
// int quantity = stock; // Unboxing null sẽ gây NullPointerException.
```

Bạn cũng nên phân biệt:

- Không có dòng kết quả.
- Có một dòng nhưng một cột mang giá trị `NULL`.
- Có một dòng với số lượng bằng `0`.
- Có chuỗi rỗng `""` trong đối tượng Java.

Đây là các trạng thái khác nhau về mặt nghiệp vụ. Một số hệ quản trị còn có quy tắc riêng về chuỗi rỗng, nên cần kiểm tra hành vi của DB đang sử dụng.

### 2.4. Số thập phân, ngày giờ và collection

Với tiền hoặc số thập phân yêu cầu độ chính xác, hãy hiểu `BigDecimal` trước khi ánh xạ cột `DECIMAL`:

```java
BigDecimal unitPrice = new BigDecimal("129000.00");
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(3));
```

Tạo `BigDecimal` từ chuỗi trong ví dụ giúp tránh đưa sai số biểu diễn nhị phân của `double` vào giá trị ban đầu. Bạn cũng cần biết chính sách scale và làm tròn của nghiệp vụ; MyBatis không tự lựa chọn quy tắc tính tiền cho ứng dụng.

Với ngày giờ, tối thiểu cần hiểu ý nghĩa của `LocalDate`, `LocalDateTime` và `Instant`. `LocalDateTime` không chứa múi giờ; chỉ thay kiểu Java không đủ để đảm bảo một mốc thời gian được hiểu thống nhất giữa ứng dụng và DB. Kiểu SQL, driver và quy ước lưu trữ đều có vai trò.

Với collection, nên biết:

- Duyệt và xử lý `List<Product>`.
- Phân biệt danh sách rỗng với danh sách `null`.
- Dùng `Map` với key có tên rõ ràng khi cần.
- Hiểu generic để không ép kiểu tùy tiện khi nhận kết quả.

### 2.5. Ngoại lệ và đóng tài nguyên

Bạn cần đọc được `try`, `catch`, `throw` và try-with-resources. Trong Java, một tài nguyên triển khai `AutoCloseable` có thể được đóng tự động khi khối try-with-resources kết thúc.

Đóng tài nguyên và hoàn tất giao dịch là hai trách nhiệm cần phân biệt. Một lệnh `close()` không đồng nghĩa với yêu cầu `commit()`; hành vi dọn dẹp phụ thuộc tài nguyên và cách quản lý giao dịch.

Khi có lỗi, hãy đọc nguyên nhân gốc trong chuỗi ngoại lệ. Lỗi cú pháp SQL, vi phạm khóa duy nhất, không lấy được connection và ánh xạ sai kiểu dữ liệu cần những cách xử lý khác nhau. Không nên bắt mọi ngoại lệ rồi trả về danh sách rỗng vì cách đó làm mất thông tin cần thiết để chẩn đoán.

## 3. SQL: tự kiểm soát câu lệnh trước khi đưa vào Mapper

### 3.1. Bảng, khóa và ràng buộc

Bạn nên hiểu vai trò của khóa chính, khóa ngoại, `NOT NULL` và `UNIQUE`. Các ràng buộc này bảo vệ dữ liệu tại DB ngay cả khi có nhiều ứng dụng cùng ghi dữ liệu.

Xét mô hình đặt hàng tối giản:

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL
);

CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

CREATE TABLE order_item (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES sales_order(id),
    FOREIGN KEY (product_id) REFERENCES product(id)
);
```

Các câu lệnh minh họa dùng ID được cấp sẵn để tránh phụ thuộc cú pháp sinh khóa của từng DB. Schema này cũng chưa thể hiện mọi ràng buộc nghiệp vụ; ví dụ, điều kiện số lượng dương còn cần được kiểm soát phù hợp.

Bạn nên giải thích được vì sao một `order_item` tham chiếu sản phẩm không tồn tại sẽ bị từ chối, cũng như vì sao cập nhật Java object không tự thay đổi dữ liệu trong bảng nếu chưa có câu lệnh ghi.

### 3.2. CRUD và điều kiện tác động

Trước khi dùng MyBatis, hãy tự viết được bốn thao tác cơ bản:

```sql
INSERT INTO product (id, name, price, stock, description)
VALUES (101, 'Bàn phím', 500000.00, 20, NULL);

SELECT id, name, price, stock, description
FROM product
WHERE id = 101;

UPDATE product
SET stock = stock - 2
WHERE id = 101 AND stock >= 2;

DELETE FROM product
WHERE id = 101;
```

Đây là các câu minh họa độc lập; không cần thực thi lệnh xóa nếu sản phẩm đã được tham chiếu bởi đơn hàng. Khi thực hành, dùng cơ sở dữ liệu thử nghiệm có thể khôi phục.

Với mỗi câu `UPDATE` hoặc `DELETE`, hãy đọc điều kiện `WHERE` trước. Thiếu điều kiện có thể tác động toàn bảng. Điều kiện sai cũng nguy hiểm dù SQL vẫn hợp lệ và không ném ngoại lệ.

Trong câu trừ tồn kho, số dòng bị cập nhật bằng `0` có thể do sản phẩm không tồn tại hoặc lượng tồn không đủ. Ứng dụng cần diễn giải kết quả theo hợp đồng nghiệp vụ, không mặc nhiên coi việc không có ngoại lệ là đặt hàng thành công.

### 3.3. JOIN và số lượng dòng trả về

Bạn cần phân biệt `INNER JOIN` với `LEFT JOIN` và dự đoán được số dòng trước khi ánh xạ sang Java.

```sql
SELECT
    o.id AS order_id,
    c.name AS customer_name,
    i.product_id,
    i.quantity
FROM sales_order o
JOIN customer c ON c.id = o.customer_id
JOIN order_item i ON i.order_id = o.id
WHERE o.id = 1001
ORDER BY i.product_id;
```

Một đơn hàng có ba dòng hàng thường tạo ra ba dòng kết quả. Việc cột `order_id` lặp lại ở đây không tự chứng minh truy vấn bị sai. Đó là hệ quả của quan hệ một-nhiều; cách gom thành một đối tượng đơn hàng chứa danh sách dòng hàng thuộc bước ánh xạ.

Ngược lại, nếu JOIN thiếu điều kiện hoặc JOIN hai tập con một-nhiều độc lập, số dòng có thể tăng ngoài dự kiến. MyBatis không tự sửa được lỗi logic đó.

Khi dùng `LEFT JOIN`, bạn cần biết đặt điều kiện của bảng bên phải trong `WHERE` có thể loại các dòng không khớp. Ví dụ, `WHERE i.quantity > 0` sẽ loại các dòng mà `i.quantity` là `NULL`, khác với việc giữ điều kiện tương ứng trong `ON` khi muốn bảo toàn dòng bên trái.

### 3.4. NULL, lọc và tổng hợp

SQL sử dụng logic ba giá trị: đúng, sai và không xác định. Muốn kiểm tra cột rỗng, dùng `IS NULL` hoặc `IS NOT NULL`:

```sql
SELECT id, name
FROM product
WHERE description IS NULL;
```

`description = NULL` không phải cách kiểm tra SQL `NULL`. Tương tự, `description <> 'x'` cũng không tự chọn những dòng có `description IS NULL`.

Bạn nên đọc được truy vấn tổng hợp:

```sql
SELECT customer_id, COUNT(*) AS order_count,
       SUM(total_amount) AS total_spent
FROM sales_order
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2;
```

`WHERE` lọc dòng trước khi nhóm; `HAVING` lọc nhóm sau khi tổng hợp. `COUNT(*)` đếm dòng, còn `COUNT(column)` đếm giá trị khác `NULL` của cột đó. Nắm được khác biệt này giúp tránh nhận một kết quả Java đúng kiểu nhưng sai ý nghĩa.

### 3.5. Thứ tự, phân trang và chỉ mục

Một truy vấn không có `ORDER BY` không cam kết thứ tự trả về. Muốn phân trang ổn định, cần thứ tự xác định và thường cần cột phân định duy nhất khi các giá trị sắp xếp bằng nhau.

```sql
SELECT id, name, price
FROM product
ORDER BY price ASC, id ASC;
```

Cú pháp giới hạn số dòng phụ thuộc DB. Trước khi đưa phân trang vào Mapper, hãy kiểm tra trực tiếp câu SQL trên hệ quản trị đang dùng.

Ở mức nền tảng, bạn chỉ cần hiểu chỉ mục có thể hỗ trợ tìm kiếm, JOIN hoặc sắp xếp trong những điều kiện phù hợp, đồng thời làm tăng chi phí ghi và chiếm dung lượng. Không phải mọi truy vấn có `WHERE` đều tự dùng chỉ mục hiệu quả. Biết mở kế hoạch thực thi và đọc số dòng dự kiến sẽ giúp bạn học tối ưu truy vấn sau này.

## 4. JDBC: hiểu điều MyBatis sẽ hỗ trợ

JDBC cung cấp các khái niệm quan trọng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `DataSource` | Cung cấp connection; có thể được triển khai bằng connection pool |
| `Connection` | Đại diện kết nối JDBC, gắn với trạng thái và thao tác giao dịch |
| `PreparedStatement` | Thực thi câu SQL với tham số giá trị được bind riêng |
| `ResultSet` | Đọc các dòng và cột của kết quả truy vấn |

Ví dụ Java dưới đây giả định đã có `DataSource dataSource` và biến `long productId`; đoạn mã nằm trong một phương thức khai báo hoặc xử lý `SQLException`:

```java
String sql = "SELECT id, name, price FROM product WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, productId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            BigDecimal price = resultSet.getBigDecimal("price");
            // Chuyển các giá trị đọc được thành đối tượng của ứng dụng.
        }
    }
}
```

Các import tương ứng thuộc `java.sql`, `javax.sql` và `java.math`. Ví dụ lược bỏ phần khởi tạo hạ tầng để tập trung vào luồng truy cập dữ liệu.

Bạn không cần thuộc mọi phương thức JDBC. Chỉ cần thấy được phần việc lặp lại: mở tài nguyên, bind tham số, thực thi SQL, đọc từng cột, tạo đối tượng và đóng tài nguyên. MyBatis hỗ trợ tổ chức những việc này, trong khi bạn vẫn chịu trách nhiệm về SQL và ý nghĩa dữ liệu.

### Giá trị tham số khác với cấu trúc SQL

Không ghép trực tiếp đầu vào người dùng vào câu SQL:

```java
// Không dùng cách này với đầu vào không tin cậy.
String sql = "SELECT id, name FROM product WHERE name = '"
        + userInput + "'";
```

Dùng placeholder và bind giá trị giúp dữ liệu đầu vào được xử lý như giá trị tham số. Tuy nhiên, placeholder không thay thế tùy ý tên bảng, tên cột hoặc từ khóa sắp xếp. Nếu cho phép người dùng chọn cột sắp xếp, ứng dụng cần ánh xạ lựa chọn sang tập giá trị được phép.

Trong MyBatis, bạn sẽ gặp `#{...}` để bind tham số và `${...}` để chèn trực tiếp chuỗi vào SQL. Chúng có ý nghĩa khác nhau; chèn trực tiếp chuỗi từ nguồn không tin cậy có thể dẫn đến SQL injection. Kiến thức về prepared statement là nền tảng để hiểu khác biệt này.

## 5. Giao dịch: xác định một thay đổi nghiệp vụ hoàn chỉnh

### 5.1. Vì sao nhiều câu SQL cần chung một giao dịch?

Một thao tác đặt hàng có thể gồm:

1. Trừ tồn kho sản phẩm.
2. Thêm bản ghi đơn hàng.
3. Thêm các dòng hàng.

Nếu mỗi câu được commit riêng, bước 1 có thể thành công nhưng bước 2 hoặc bước 3 thất bại. Dữ liệu khi đó không còn phản ánh đầy đủ kết quả nghiệp vụ mong muốn.

Nếu các thay đổi thuộc cùng một cơ sở dữ liệu và cần thành công hoặc thất bại cùng nhau, chúng nên được đặt trong một ranh giới giao dịch phù hợp. Mọi thao tác cần tham gia cùng giao dịch phải sử dụng tài nguyên được quản lý trong giao dịch đó.

Một giao dịch DB cục bộ không tự bao phủ việc gửi email hoặc gọi hệ thống thanh toán từ xa. Các tác động bên ngoài cần thiết kế riêng; chỉ gọi chúng bên trong phương thức có giao dịch chưa tạo ra tính nguyên tử xuyên hệ thống.

### 5.2. Hiểu ACID qua ví dụ

| Thuộc tính | Ý nghĩa trong bài toán đặt hàng |
| --- | --- |
| Atomicity — tính nguyên tử | Các thay đổi thuộc giao dịch cùng được hoàn tất hoặc cùng bị hủy |
| Consistency — tính nhất quán | Dữ liệu chuyển giữa các trạng thái đáp ứng ràng buộc đã thiết kế |
| Isolation — tính cô lập | Quy định cách giao dịch đồng thời quan sát và tác động đến dữ liệu |
| Durability — tính bền vững | Dữ liệu đã commit được bảo đảm lưu bền theo cơ chế và cấu hình DB |

Tính nhất quán không có nghĩa DB tự biết mọi quy tắc nghiệp vụ. Nếu quy tắc “không bán quá tồn kho” không được thể hiện trong câu lệnh, khóa hoặc cơ chế kiểm soát phù hợp, việc có giao dịch chưa đủ để bảo vệ nó.

### 5.3. Auto-commit, commit và rollback

Với JDBC, bạn cần hiểu:

- Connection thường khởi đầu ở chế độ auto-commit theo mặc định JDBC; pool hoặc transaction manager có thể cấu hình trạng thái sử dụng thực tế.
- Khi auto-commit bị tắt, ứng dụng hoặc cơ chế quản lý giao dịch phải quyết định lúc commit và rollback.
- `commit()` hoàn tất giao dịch thành công.
- `rollback()` hủy các thay đổi chưa commit trong phạm vi giao dịch tương ứng.
- Rollback không đảo ngược một giao dịch đã commit trước đó.

Luồng minh họa khi ứng dụng tự quản lý JDBC:

```text
Lấy connection
  → Tắt auto-commit
  → Trừ tồn kho, kiểm tra số dòng bị tác động
  → Ghi đơn hàng và dòng hàng
  → Thành công: commit
  → Có lỗi: rollback rồi truyền lỗi cho tầng gọi
  → Dọn dẹp trạng thái và trả connection
```

Đây là mô tả trách nhiệm, chưa phải mã quản lý connection hoàn chỉnh. Trong ứng dụng thực tế, việc phục hồi trạng thái, xử lý lỗi rollback và phối hợp với pool cần được làm đúng. Khi tích hợp Spring, transaction manager thường quản lý các bước này; không tự thêm `commit()` vào Mapper đang tham gia giao dịch do Spring quản lý.

### 5.4. Đồng thời: giao dịch chưa đủ để tránh lost update

Giả sử tồn kho ban đầu là `5`, hai yêu cầu cùng mua `4`:

| Thời điểm | Yêu cầu A | Yêu cầu B |
| --- | --- | --- |
| 1 | Đọc stock = 5 | |
| 2 | | Đọc stock = 5 |
| 3 | Tính 5 - 4 = 1, ghi stock = 1 | |
| 4 | | Tính 5 - 4 = 1, ghi stock = 1 |

Tùy mức cô lập và cách DB xử lý xung đột, cách đọc rồi ghi giá trị tính ở Java có thể gây lost update: hai giao dịch cùng báo thành công nhưng kết quả không phản ánh đủ hai lần trừ.

Một lựa chọn cho bài toán này là cập nhật có điều kiện trong một câu SQL:

```sql
UPDATE product
SET stock = stock - 4
WHERE id = 101 AND stock >= 4;
```

Ứng dụng chỉ tiếp tục ghi đơn hàng nếu câu lệnh tác động đúng một dòng. Câu lệnh này giúp đưa điều kiện và phép trừ vào cùng thao tác cập nhật tại DB. Toàn bộ nghiệp vụ vẫn cần giao dịch chung, xử lý lỗi đồng thời và chính sách thử lại phù hợp khi DB báo xung đột hoặc deadlock.

Các kỹ thuật như khóa bi quan hoặc cột phiên bản để khóa lạc quan sẽ được học sâu hơn sau. Điều cần có lúc này là khả năng mô tả một lịch thực thi đồng thời và giải thích vì sao kiểm tra ở Java có thể lỗi thời trước khi lệnh ghi chạy.

### 5.5. Mức cô lập và phạm vi session

Bạn nên nhận diện các hiện tượng cơ bản:

- **Dirty read:** đọc thay đổi chưa commit của giao dịch khác.
- **Non-repeatable read:** đọc lại cùng dữ liệu nhưng thấy giá trị khác do giao dịch khác đã commit.
- **Phantom read:** chạy lại điều kiện truy vấn nhưng tập dòng phù hợp thay đổi do giao dịch đồng thời.

Các tên mức cô lập như Read Committed, Repeatable Read và Serializable là điểm bắt đầu để học cách kiểm soát những hiện tượng này. Hành vi thực tế còn tùy DB, MVCC, loại truy vấn và khóa được dùng. Không nên suy ra một mức cô lập sẽ hoạt động giống hệt nhau trên mọi hệ quản trị.

Ngoài ra, hãy phân biệt `SqlSession`, connection và giao dịch. Chúng liên quan nhưng không đồng nghĩa. Vòng đời và cách quản lý tài nguyên phụ thuộc việc bạn dùng MyBatis trực tiếp hay tích hợp Spring. Một `SqlSession` thông thường không được chia sẻ tùy tiện giữa nhiều thread; cơ chế tích hợp như `SqlSessionTemplate` được thiết kế để quản lý việc sử dụng session theo ngữ cảnh.

## 6. Chuẩn bị môi trường và cách kiểm tra lỗi

Để bắt đầu thực hành, bạn nên làm được các việc sau trên môi trường học:

1. Chạy một chương trình Java nhỏ với JDK tương thích cấu hình dự án.
2. Đọc dependency JDBC driver và MyBatis trong cấu hình build đã có.
3. Kết nối tới một DB thử nghiệm và chạy trực tiếp câu `SELECT`.
4. Tạo bảng, thêm vài dòng dữ liệu và biết khôi phục dữ liệu thử nghiệm.
5. Đọc stack trace và xem SQL cùng giá trị tham số khi cần chẩn đoán.

Chưa cần thuộc cấu hình đầy đủ của Spring Boot. Hiểu dependency injection và vai trò transaction manager sẽ hữu ích trước phần tích hợp Spring.

Khi gặp lỗi, hãy lần theo từng lớp:

| Dấu hiệu | Điểm kiểm tra ban đầu |
| --- | --- |
| Không kết nối được DB | Địa chỉ, cổng, tài khoản, driver và khả năng truy cập mạng |
| SQL chạy lỗi ngay trên công cụ DB | Cú pháp, tên bảng/cột và dialect |
| SQL có dòng nhưng đối tượng thiếu thuộc tính | Alias, ánh xạ tên, kiểu dữ liệu và cấu trúc kết quả |
| SQL chạy được nhưng trả sai số dòng | Điều kiện JOIN, WHERE, GROUP BY và dữ liệu thử |
| Cập nhật không bền vững hoặc chỉ thành công một phần | Commit, rollback, auto-commit và ranh giới giao dịch |
| Đúng khi chạy một yêu cầu nhưng sai khi chạy đồng thời | Lost update, isolation, khóa và số dòng bị tác động |

Kiểm thử truy cập dữ liệu nên có ít nhất trường hợp tìm thấy, không tìm thấy, dữ liệu `NULL`, vi phạm ràng buộc và rollback. Với thao tác tồn kho, nên thêm tình huống hai giao dịch cạnh tranh trên cùng sản phẩm. Mock Mapper có thể kiểm tra luồng gọi, nhưng không chứng minh câu SQL thực sự chạy đúng trên DB.

## 7. Bài tự kiểm tra trước khi học MyBatis

Dùng cơ sở dữ liệu thử nghiệm và mô hình sản phẩm, đơn hàng ở trên. Không cần MyBatis để hoàn thành các yêu cầu này.

### Phần A — Java

1. Tạo hai đối tượng `Product` và lưu trong `List<Product>`.
2. Viết phương thức tính thành tiền bằng `BigDecimal` theo giá và số lượng.
3. Giải thích vì sao một thuộc tính số có thể cần `Integer` thay vì `int`.
4. Đọc ví dụ JDBC và chỉ ra tài nguyên nào được đóng tự động.

**Tiêu chí đạt:** chương trình xử lý được danh sách rỗng, không unbox giá trị `null` ngoài ý muốn và không dùng `double` làm bước trung gian để tính tiền trong ví dụ.

### Phần B — SQL

1. Viết truy vấn tìm sản phẩm theo ID, chỉ chọn các cột cần thiết.
2. Viết truy vấn lấy tất cả đơn hàng cùng tên khách hàng.
3. Viết truy vấn lấy mỗi khách hàng và số đơn của họ, bao gồm người chưa có đơn.
4. Viết lệnh trừ tồn kho với điều kiện lượng tồn đủ.
5. Giải thích truy vấn trả về bao nhiêu dòng khi một đơn có ba dòng hàng.

**Gợi ý cho câu 3:** bắt đầu từ `customer`, dùng `LEFT JOIN sales_order`, rồi `COUNT(o.id)` thay vì `COUNT(*)` để khách không có đơn nhận kết quả đếm bằng `0`. Chọn và nhóm theo các cột cần thiết, chẳng hạn ID và tên khách hàng.

**Tiêu chí đạt:** bạn dự đoán đúng số dòng, phân biệt được `NULL` và `0`, đồng thời giải thích được điều kiện nào bảo vệ lệnh cập nhật tồn kho.

### Phần C — Giao dịch

1. Mô tả luồng tạo đơn hàng với hai câu ghi dữ liệu trở lên.
2. Chủ động tạo lỗi ở bước ghi dòng hàng, chẳng hạn tham chiếu sản phẩm không tồn tại.
3. Rollback và kiểm tra tồn kho cùng các bản ghi đơn hàng đã trở về trạng thái trước giao dịch.
4. Giải thích điều gì thay đổi nếu từng câu SQL đã được commit riêng.

**Tiêu chí đạt:** bạn chỉ ra được điểm bắt đầu và kết thúc giao dịch, tài nguyên chung mà các câu SQL sử dụng và lý do rollback không thể hủy một lần commit trước đó.

## 8. Tự đánh giá mức sẵn sàng

Bạn có thể bắt đầu các bài MyBatis cơ bản khi đọc được JavaBean, interface, `List<T>`, tự viết CRUD và giải thích được `commit` với `rollback`.

Nếu còn vướng, hãy bổ sung đúng phần đang thiếu:

| Điều chưa làm được | Nội dung nên ôn |
| --- | --- |
| Không hiểu kiểu trả về của phương thức | Java interface, generic và collection |
| Không phân biệt `null`, không có dòng và giá trị 0 | Wrapper Java, SQL NULL và hợp đồng dữ liệu |
| JOIN tạo số dòng ngoài dự kiến | Quan hệ một-nhiều, điều kiện JOIN và tổng hợp |
| Chưa giải thích được bind tham số | JDBC `PreparedStatement` và SQL injection |
| Nghĩ rằng đóng connection luôn đồng nghĩa commit | Auto-commit, vòng đời connection và giao dịch |
| Chưa hình dung lỗi khi hai yêu cầu cùng cập nhật | Lịch thực thi đồng thời, lost update và cập nhật có điều kiện |

Nền tảng tốt giúp bạn sử dụng MyBatis có chủ đích: SQL quyết định dữ liệu được đọc và ghi, ánh xạ quyết định cách biểu diễn dữ liệu trong Java, còn giao dịch quyết định các thay đổi nào phải hoàn tất cùng nhau. Khi hiểu rõ ba trách nhiệm này, bạn đã có điểm xuất phát phù hợp để học cấu hình MyBatis và xây dựng Mapper đầu tiên.