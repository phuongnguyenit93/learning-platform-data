# Ảnh hưởng của việc sửa đối tượng nhận từ cache cục bộ

Với `localCacheScope=SESSION`, MyBatis có thể trả lại chính đối tượng Java đã trả về ở một lần truy vấn trước trong cùng `SqlSession`. Nếu ứng dụng sửa đối tượng đó, lần truy vấn tiếp theo có thể nhận dữ liệu đã sửa trong bộ nhớ, mặc dù cơ sở dữ liệu chưa hề được cập nhật.

Hiện tượng này thường xuất hiện khi code dùng trực tiếp bean do mapper trả về để tính giá khuyến mãi, che thông tin nhạy cảm hoặc điều chỉnh dữ liệu cho màn hình. Nó ảnh hưởng cả bean đơn lẻ, danh sách và các đối tượng lồng nhau. Hiểu cơ chế chia sẻ tham chiếu giúp giữ SQL, trạng thái Java và ranh giới giao dịch nhất quán trong ứng dụng MyBatis.

## 1. Từ kết quả SQL đến đối tượng được dùng lại

Cache cục bộ thuộc executor gắn với một `SqlSession`. Với phạm vi `SESSION` mặc định, kết quả truy vấn có thể được giữ lại cho những lần gọi phù hợp tiếp theo trong session đó.

Khóa cache có các thành phần như ID của mapped statement, SQL thực tế, tham số, thông tin phân trang và môi trường khi được cấu hình. Điều đó có nghĩa là “cùng sản phẩm” chưa đủ để bảo đảm tái sử dụng. Ta cần cùng truy vấn và các thành phần khóa tương ứng.

Ví dụ với cùng statement và cùng tham số:

```java
Product first = mapper.findById(10L);
Product second = mapper.findById(10L);
```

Nếu hai lời gọi chạy trong cùng session, sử dụng `localCacheScope=SESSION`, không có thao tác xóa cache ở giữa và không bị một đường xử lý cache khác chi phối, `first` và `second` có thể là hai biến cùng trỏ tới một đối tượng.

```text
first --------------------+
                          |
                          v
                    Product trong bộ nhớ
                          ^
                          |
second -------------------+

Cache cục bộ giữ kết quả có chứa tham chiếu tới Product này.
```

Cache cục bộ không tự tạo một bản sao độc lập mỗi lần trả kết quả. Vì vậy:

```java
first.setName("Tên dùng riêng cho màn hình");

System.out.println(second.getName());
// Có thể in: Tên dùng riêng cho màn hình
```

Đây là hiệu ứng chia sẻ đối tượng trong bộ nhớ. Nó không chứng minh có lệnh ghi dữ liệu nào được thực hiện.

## 2. Ví dụ tối thiểu, tách riêng cache cục bộ

Để tránh nhầm với cache cấp hai, ví dụ dùng statement có `useCache=false` và không khai báo `<cache/>` ở mapper. Cấu hình phạm vi cục bộ được đặt rõ ràng:

```xml
<settings>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

### 2.1. Bảng dữ liệu

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);
```

### 2.2. Bean và mapper

```java
package example.product;

import java.math.BigDecimal;

public class Product {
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

```java
package example.product;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    List<Product> findAll();

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById"
            resultMap="productResult"
            useCache="false">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findAll"
            resultMap="productResult"
            useCache="false">
        SELECT id, name, price
        FROM product
        ORDER BY id
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

`useCache=false` kiểm soát cache cấp hai của statement. Nó không ngăn MyBatis sử dụng cache cục bộ.

### 2.3. Sửa bean rồi đọc lại

Đoạn code sau giả định `sqlSessionFactory` đã được tạo với cấu hình và mapper trên:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);
    System.out.println(first.getPrice()); // 350000.00

    first.setPrice(new BigDecimal("299000.00"));

    Product second = mapper.findById(10L);

    System.out.println(first == second); // true trong thiết lập này.
    System.out.println(second.getPrice()); // 299000.00
}
```

Trong thiết lập của ví dụ, chỉ truy vấn đầu tiên cần chạy SQL. Lần thứ hai dùng kết quả cục bộ đang chứa đối tượng đã sửa.

Dữ liệu trong bảng vẫn là `350000.00`, vì không có lời gọi `updatePrice`. Có thể xác minh bằng một truy vấn JDBC trực tiếp hoặc bằng một `SqlSession` mới sau khi kết thúc session trên. Cần tránh có giao dịch khác sửa cùng dữ liệu trong lúc thử nghiệm.

## 3. Sửa đối tượng không phải dirty checking

MyBatis ánh xạ dữ liệu và thực thi SQL do ứng dụng chỉ định. Nó không mặc định theo dõi mọi thuộc tính bean để tự sinh lệnh ghi khi commit.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    Product product = mapper.findById(10L);

    product.setPrice(new BigDecimal("299000.00"));
    session.commit();
}
```

Nếu không có code nào khác thực hiện lệnh ghi, đoạn này không đổi giá trong bảng `product`. `commit()` không tự chuyển thay đổi của bean thành câu `UPDATE`.

Muốn ghi dữ liệu, phải thực thi mapped statement:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("299000.00"));
    session.commit();
}
```

Cũng cần phân biệt hai loại rollback:

- Rollback giao dịch cơ sở dữ liệu hủy các thay đổi SQL chưa commit theo khả năng của cơ sở dữ liệu.
- Rollback không chạy ngược các setter mà ứng dụng đã gọi trên những đối tượng Java đang được giữ ở nơi khác.

Ví dụ:

```java
Product product;

try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    product = mapper.findById(10L);
    product.setName("Tên tạm trong Java");

    session.rollback();
}

System.out.println(product.getName()); // Vẫn là Tên tạm trong Java.
```

Cache cục bộ được xóa trong đường xử lý rollback, nhưng tham chiếu `product` vẫn tồn tại. Xóa một mục cache không đồng nghĩa biến đổi ngược đối tượng mà code khác đang cầm.

## 4. Tác động lên danh sách và đồ thị đối tượng

### 4.1. Sửa phần tử trong danh sách

```java
List<Product> products = mapper.findAll();
products.get(0).setName("Tên đã định dạng");

List<Product> again = mapper.findAll();
System.out.println(again.get(0).getName());
```

Với cách trả `List<Product>` thông thường trong thiết lập ví dụ, cache cục bộ có thể tái sử dụng danh sách kết quả và những bean bên trong. Lần đọc lại có thể thấy tên đã định dạng.

Ngay cả khi ứng dụng tạo một danh sách mới, các phần tử vẫn có thể dùng chung:

```java
List<Product> original = mapper.findAll();
List<Product> copiedList = new ArrayList<>(original);

copiedList.get(0).setName("Đã đổi trên phần tử dùng chung");

System.out.println(original.get(0).getName());
// Đã đổi trên phần tử dùng chung
```

`new ArrayList<>(original)` sao chép cấu trúc danh sách, không sao chép từng `Product`.

### 4.2. Sửa cấu trúc danh sách

Với một mapper trả danh sách được MyBatis dùng trực tiếp, việc sắp xếp, thêm hoặc xóa phần tử có thể tác động tới danh sách kết quả được dùng lại:

```java
List<Product> products = mapper.findAll();
products.removeIf(p -> p.getPrice().signum() == 0);
products.sort(Comparator.comparing(Product::getName));

List<Product> again = mapper.findAll();
```

Không nên mặc định `again` phản ánh đúng tập hàng và thứ tự `ORDER BY` ban đầu. Trong trường hợp này, kết quả cục bộ có thể đã bị lọc và sắp xếp trong bộ nhớ.

Chi tiết lớp collection còn phụ thuộc kiểu trả về, bước chuyển đổi của mapper hoặc các interceptor. Không dựa vào giả định mọi kiểu collection đều giữ cùng tham chiếu. Nguyên tắc thiết kế an toàn là coi kết quả mapper như dữ liệu không được tùy tiện biến đổi để phục vụ một nhánh xử lý khác.

### 4.3. Đối tượng lồng nhau

Giả sử `Order` có `Customer` và `List<OrderLine>`. Những thay đổi sau đều có thể ảnh hưởng người dùng cùng đồ thị đối tượng:

```java
order.getCustomer().setEmail("***");
order.getLines().get(0).setQuantity(0);
order.getLines().clear();
```

Sao chép riêng `Order` nhưng tiếp tục gán cùng `customer` hoặc cùng `lines` là sao chép nông. Nó chưa cô lập các đối tượng có thể thay đổi ở bên trong.

Khi thiết kế bản sao hoặc DTO, phải xác định rõ độ sâu của dữ liệu cần độc lập. Không nhất thiết sao chép toàn bộ đồ thị nếu nhu cầu chỉ là trả vài trường ra giao diện; một mô hình đầu ra nhỏ thường rõ ràng hơn.

## 5. Rủi ro nghiệp vụ thường gặp

### 5.1. Tính giá hiển thị làm thay đổi giá nguồn

```java
Product product = mapper.findById(id);
product.setPrice(product.getPrice().multiply(new BigDecimal("0.90")));

Product usedForValidation = mapper.findById(id);
```

Nếu hai lời gọi dùng cùng session và cùng khóa cache, bước kiểm tra sau có thể nhìn thấy giá đã giảm. Khi code tiếp tục áp dụng mức giảm lần nữa, mức giảm có thể bị tính chồng.

Cách sửa thích hợp là giữ giá gốc trong đối tượng đọc và tạo giá hiển thị ở DTO riêng, thay vì gán đè lên nguồn dữ liệu dùng chung.

### 5.2. Che dữ liệu trước khi trả response

```java
Customer customer = mapper.findCustomer(id);
customer.setEmail(maskEmail(customer.getEmail()));
```

Nếu trong cùng đơn vị công việc còn có nhánh gửi thông báo, ghi nhật ký nghiệp vụ hoặc kiểm tra quyền dùng đối tượng đó, chúng có thể nhận email đã che. Việc thay đổi để trình bày đã lan sang xử lý nghiệp vụ.

Nên ánh xạ sang response chứa email đã che. Dữ liệu gốc phục vụ nghiệp vụ vẫn được giữ nguyên trong phạm vi công việc.

### 5.3. Tạo giá trị tạm rồi vô tình ghi lại

Sửa đối tượng không tự ghi vào cơ sở dữ liệu, nhưng đối tượng bị sửa có thể được đưa vào một lệnh ghi sau đó:

```java
Product product = mapper.findById(id);
product.setPrice(displayPrice);

// Nhiều bước xử lý khác...
mapper.updatePrice(product.getId(), product.getPrice());
```

Lúc này giá hiển thị thực sự được truyền vào SQL. Nguyên nhân là luồng dữ liệu của ứng dụng, không phải MyBatis tự dirty checking.

Tách command cập nhật khỏi bean đọc giúp người đọc code thấy rõ trường nào được phép ghi và giá trị đến từ đâu.

## 6. Cách xử lý ưu tiên: chuyển sang mô hình đầu ra riêng

Một cách đơn giản là tạo DTO chỉ chứa dữ liệu cần trả về. Ví dụ dưới đây dùng `record`, phù hợp khi dự án sử dụng Java hỗ trợ record:

```java
public record ProductView(
        long id,
        String name,
        BigDecimal originalPrice,
        BigDecimal displayPrice) {
}
```

```java
Product product = mapper.findById(id);
BigDecimal displayPrice = product.getPrice()
        .multiply(new BigDecimal("0.90"))
        .setScale(2, RoundingMode.HALF_UP);

ProductView view = new ProductView(
        product.getId(),
        product.getName(),
        product.getPrice(),
        displayPrice);
```

Code không sửa bean nguồn. `String` và `BigDecimal` là các kiểu bất biến, nên dùng lại các giá trị đó trong DTO không tạo rủi ro setter trên chính giá trị.

Nếu DTO chứa collection hoặc bean có thể thay đổi, `record` không tự cung cấp tính bất biến sâu. Ví dụ một trường `List<OrderLine>` vẫn có thể chứa các `OrderLine` có setter. Hãy ánh xạ phần tử sang kiểu bất biến phù hợp, đồng thời sao chép hoặc bảo vệ collection nếu cần.

`Collections.unmodifiableList(source)` chỉ tạo lớp nhìn không cho phép sửa cấu trúc qua lớp nhìn đó. Nó không sao chép nguồn và không ngăn việc sửa từng phần tử. `List.copyOf(source)` tạo danh sách không cho sửa cấu trúc nhưng vẫn giữ tham chiếu tới các phần tử. Cả hai đều chưa thay thế việc thiết kế phần tử bất biến.

Với dự án chưa dùng record, có thể sử dụng class DTO có trường `final`, constructor và getter. Điều quyết định là cách quản lý dữ liệu có thể thay đổi, không phải cú pháp khai báo.

## 7. Khi thực sự cần một bean có thể sửa độc lập

Nếu nghiệp vụ cần chỉnh sửa trên một bản nháp, hãy tạo bản sao tường minh:

```java
static Product copyProduct(Product source) {
    Product copy = new Product();
    copy.setId(source.getId());
    copy.setName(source.getName());
    copy.setPrice(source.getPrice());
    return copy;
}
```

```java
Product loaded = mapper.findById(id);
Product draft = copyProduct(loaded);

draft.setPrice(new BigDecimal("299000.00"));
```

Trong ví dụ này, sao chép các trường là đủ vì `long`, `String` và `BigDecimal` không tạo một đồ thị bean lồng nhau có thể sửa. Nếu thêm `Date`, mảng, collection hoặc bean con có setter, cần đánh giá lại cách sao chép.

Đối với danh sách:

```java
List<Product> loaded = mapper.findAll();
List<Product> drafts = loaded.stream()
        .map(MyService::copyProduct)
        .collect(Collectors.toCollection(ArrayList::new));

drafts.sort(Comparator.comparing(Product::getName));
drafts.get(0).setName("Tên trên bản nháp");
```

`MyService` ở đây là lớp chứa phương thức `copyProduct`. Danh sách mới có các bean mới, nên thay đổi cấu trúc hoặc các trường được sao chép không tác động danh sách nguồn trong ví dụ.

Không cần dùng tuần tự hóa để sao chép mọi đối tượng. Ánh xạ tường minh giúp nhìn thấy trường nào được mang sang, trường nào được tính lại và nơi nào còn chia sẻ tham chiếu.

## 8. Xóa cache hoặc đổi phạm vi có giải quyết được không?

### 8.1. `clearCache()` làm mới lần đọc, không sửa đối tượng cũ

```java
Product first = mapper.findById(10L);
first.setName("Tên tạm");

session.clearCache();

Product fresh = mapper.findById(10L);
```

Trong ví dụ đã tách khỏi cache cấp hai, lần đọc sau `clearCache()` chạy SQL và ánh xạ đối tượng mới. `first` vẫn giữ tên tạm; `fresh` phản ánh dữ liệu đọc được từ cơ sở dữ liệu theo giao dịch hiện hành.

Không nên rải `clearCache()` khắp service để sửa việc dùng chung đối tượng. Điều đó che mờ quyền sở hữu dữ liệu, làm tăng số lượt SQL và có thể không giải quyết các tham chiếu đã lan sang nơi khác.

Nếu mapper có cache cấp hai, `clearCache()` chỉ xóa cache cục bộ. Lần đọc tiếp theo vẫn có thể lấy từ cấp hai. Vì vậy, nó không phải cam kết “đọc lại chắc chắn đi đến cơ sở dữ liệu”.

### 8.2. `localCacheScope=STATEMENT`

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

Với phạm vi này, các lời gọi statement độc lập không tái sử dụng kết quả cục bộ của nhau như ở `SESSION`. Trong ví dụ không dùng cache cấp hai, gọi lại `findById` sẽ truy vấn lại và tạo kết quả mới theo ánh xạ thông thường.

Tuy nhiên:

- Các biến đã cùng trỏ tới một đối tượng vẫn cùng thấy thay đổi trên đối tượng đó.
- Sao chép nông vẫn chia sẻ các phần tử hoặc bean con.
- Cache cấp hai vẫn cần được đánh giá riêng nếu đang bật.
- Số lượt truy vấn có thể tăng, đặc biệt ở luồng gọi mapper lặp lại.

Đây là lựa chọn phạm vi cache để cân bằng hành vi và hiệu năng, không thay thế việc thiết kế mô hình dữ liệu đúng mục đích.

### 8.3. Lệnh ghi, commit và rollback

Các đường xử lý ghi qua executor, `commit`, `rollback` và đóng session thường làm cache cục bộ bị xóa. Nhưng chúng không hoàn nguyên hay làm bất biến những bean đã trả về.

Không gọi `commit()` chỉ để tạo ra một đối tượng mới: commit có ý nghĩa giao dịch và có thể xác nhận những thay đổi SQL khác. Nếu chỉ cần một bản nháp độc lập, hãy tạo bản sao; nếu cần kiểm soát cache, dùng cơ chế cache phù hợp với vòng đời giao dịch.

## 9. Khi dùng MyBatis với Spring

Mapper bean thường được dùng lâu dài, nhưng `SqlSession` thực tế được MyBatis-Spring quản lý theo ngữ cảnh thực thi và giao dịch. Hai lời gọi mapper trong cùng giao dịch có thể dùng chung session, vì vậy cũng có thể gặp chia sẻ đối tượng qua cache cục bộ.

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductView preview(long id) {
        Product product = productMapper.findById(id);
        BigDecimal displayPrice = product.getPrice()
                .multiply(new BigDecimal("0.90"))
                .setScale(2, RoundingMode.HALF_UP);

        return new ProductView(
                product.getId(),
                product.getName(),
                product.getPrice(),
                displayPrice);
    }
}
```

DTO được tạo ngay trong service giúp giới hạn nơi đối tượng mapper được dùng và tránh biến đổi nó cho mục đích hiển thị.

`@Transactional(readOnly=true)` không khóa các setter của JavaBean. Code vẫn có thể thay đổi bean trong bộ nhớ. Cờ này cũng không biến MyBatis thành cơ chế tự theo dõi thay đổi đối tượng.

Khi mapper được gọi ngoài giao dịch, các lời gọi riêng lẻ thường không dùng chung session. Việc hiện tượng không xuất hiện ở một màn hình không chứng minh toàn bộ hệ thống không có rủi ro; phạm vi giao dịch khác nhau có thể tạo hành vi khác nhau.

Không chia sẻ một `SqlSession` tự mở giữa nhiều luồng. `SqlSessionTemplate` được thiết kế để quản lý việc truy cập session trong tích hợp Spring, nhưng điều đó không làm các bean kết quả có setter trở thành đối tượng an toàn khi sửa đồng thời.

## 10. Kiểm chứng bằng kiểm thử tích hợp

Một phép kiểm tra có ích cần quan sát đồng thời ba thứ: tham chiếu Java, số lượt SQL và giá trị thật trong cơ sở dữ liệu. Chỉ kiểm tra giá trị ở lần gọi mapper thứ hai sẽ dễ nhầm trạng thái bộ nhớ với trạng thái đã lưu.

Ví dụ JUnit 5 sau dùng mapper và cấu hình không có cache cấp hai ở trên. Dữ liệu được chuẩn bị với `id=10`, giá `350000.00`, không có tiến trình khác cập nhật:

```java
@Test
void changingReturnedBeanDoesNotUpdateDatabase() {
    try (SqlSession session = sqlSessionFactory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);

        Product first = mapper.findById(10L);
        first.setPrice(new BigDecimal("299000.00"));

        Product again = mapper.findById(10L);

        assertSame(first, again);
        assertEquals(
                0,
                new BigDecimal("299000.00").compareTo(again.getPrice()));
    }

    try (SqlSession verification = sqlSessionFactory.openSession()) {
        Product reloaded = verification.getMapper(ProductMapper.class)
                .findById(10L);

        assertEquals(
                0,
                new BigDecimal("350000.00").compareTo(reloaded.getPrice()));
    }
}
```

Các import JUnit dùng `org.junit.jupiter.api.Test` và các phương thức trong `org.junit.jupiter.api.Assertions`. So sánh `BigDecimal` bằng `compareTo` giúp tập trung vào giá trị số, tránh phụ thuộc số chữ số thập phân do trình điều khiển trả về.

Có thể bổ sung các tình huống sau theo rủi ro của ứng dụng:

| Tình huống | Điều cần xác minh |
|---|---|
| Sửa bean rồi gọi lại cùng statement | Cùng tham chiếu và dữ liệu trong bộ nhớ đã đổi ở phạm vi `SESSION` |
| Sửa bean rồi đọc bằng session mới | Cơ sở dữ liệu giữ giá trị cũ nếu chưa có SQL ghi |
| Sửa bean rồi gọi `commit()` mà không ghi | Không phát sinh `UPDATE` tự động |
| Rollback sau khi sửa bean | Dữ liệu SQL không đổi; bean mà code còn giữ vẫn chứa giá trị đã sửa |
| Chỉ sao chép danh sách bằng `new ArrayList<>(source)` | Bean phần tử vẫn dùng chung |
| Ánh xạ sang DTO độc lập | Biến đổi dữ liệu hiển thị không làm đổi bean nguồn |
| Chuyển sang `STATEMENT`, bỏ qua cấp hai | Hai lời gọi độc lập không dùng lại kết quả cục bộ |
| Có lệnh ghi ở giữa hai lần đọc | Cache cục bộ bị xóa và kết quả được nạp lại theo cấu hình |

Khi đo SQL, đếm thao tác thực sự qua JDBC hoặc quan sát log phù hợp. Tránh suy ra cache hit chỉ vì lời gọi thứ hai chạy nhanh.

## 11. Quy tắc áp dụng trong code hằng ngày

- Coi kết quả mapper là dữ liệu nguồn của đơn vị công việc; tạo DTO hoặc bản nháp khi cần biến đổi.
- Tách dữ liệu đọc, dữ liệu hiển thị và tham số cập nhật khi chúng có mục đích khác nhau.
- Với collection, phân biệt rõ sao chép danh sách và sao chép từng phần tử.
- Với đồ thị đối tượng, kiểm tra bean con và các trường mutable trước khi khẳng định bản sao đã độc lập.
- Dùng `clearCache()` hoặc `STATEMENT` để giải quyết nhu cầu phạm vi cache cụ thể, đồng thời kiểm tra tác động tới SQL và cache cấp hai.
- Giữ session và giao dịch có vòng đời phù hợp, không kéo dài chỉ để tăng khả năng tái sử dụng cache.

Điểm cần giữ vững là một thay đổi trên đối tượng Java, một mục cache bị xóa và một câu SQL được commit là ba sự kiện khác nhau. Khi code thể hiện rõ sự khác biệt đó, việc tận dụng cache cục bộ sẽ ít gây bất ngờ hơn và hành vi đọc/ghi dễ kiểm chứng hơn.