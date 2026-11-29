# Phân biệt cache cục bộ với cache cấp hai

Trong MyBatis, cùng một lệnh `SELECT` được gọi nhiều lần không nhất thiết tạo ra nhiều lượt truy vấn cơ sở dữ liệu. Kết quả có thể được lấy từ cache cục bộ của `SqlSession` hoặc cache cấp hai của namespace mapper. Hai lớp này có phạm vi sống, thời điểm chia sẻ và quy tắc vô hiệu hóa khác nhau.

Phân biệt đúng hai lớp cache giúp giải thích ba hiện tượng thường gặp: gọi mapper nhưng không thấy SQL trong log; hai lần đọc trả về cùng một đối tượng Java; hoặc dữ liệu ở một mapper vẫn cũ sau khi mapper khác đã cập nhật bảng. Đây cũng là cơ sở để chọn cách cấu hình, kiểm thử và tối ưu truy vấn mà vẫn kiểm soát được tính nhất quán.

## 1. Cache đang lưu điều gì?

Cache truy vấn của MyBatis lưu kết quả gắn với một khóa truy vấn. Khóa này bao gồm các thành phần như:

- ID của mapped statement, gồm namespace và tên statement.
- SQL thực tế sau khi xử lý SQL động.
- Giá trị tham số được đưa vào SQL.
- Phân trang bằng `RowBounds` và thông tin môi trường khi được cấu hình.

Vì vậy, hai statement có cùng chuỗi SQL nhưng khác ID không tự động dùng chung một mục cache. Hai lần gọi cùng statement với hai giá trị `id` khác nhau cũng tạo hai khóa khác nhau.

Cache không phải cơ chế theo dõi toàn bộ đối tượng theo khóa chính như một persistence context của ORM. MyBatis cũng không tự phát hiện một thuộc tính Java đã bị sửa để phát lệnh `UPDATE`. Muốn thay đổi dữ liệu trong cơ sở dữ liệu, ứng dụng vẫn phải gọi mapped statement tương ứng.

Ngoài hai lớp này, cơ sở dữ liệu, trình điều khiển hoặc tầng ứng dụng có thể có cache riêng. Việc một truy vấn SQL chạy nhanh không đủ chứng minh MyBatis đã lấy kết quả từ cache.

## 2. Bảng so sánh

| Tiêu chí | Cache cục bộ, thường gọi là cấp một | Cache cấp hai |
|---|---|---|
| Phạm vi thông thường | Một `SqlSession` | Namespace mapper có cấu hình cache |
| Có dùng chung giữa hai session độc lập? | Không | Có, nếu cùng truy cập cache đã được công bố |
| Trạng thái mặc định | Hoạt động; `localCacheScope` mặc định là `SESSION` | Hạ tầng được cho phép bởi `cacheEnabled=true`, nhưng từng namespace phải khai báo cache |
| Cấu hình chính | `localCacheScope=SESSION` hoặc `STATEMENT` | `<cache/>`, `<cache-ref/>`, `@CacheNamespace` và các thuộc tính liên quan |
| Thời điểm kết quả có thể được dùng lại | Trong phạm vi cache cục bộ hiện hành | Sau khi dữ liệu cache chờ được công bố theo vòng đời giao dịch/session |
| Ảnh hưởng của `useCache=false` trên `select` | Không tắt cache cục bộ | Bỏ qua việc đọc/ghi cache cấp hai cho statement đó |
| Khi mapper chạy lệnh ghi | Cache cục bộ bị xóa khi thực hiện lệnh ghi | Cache namespace được đánh dấu xóa theo `flushCache`, việc công bố gắn với giao dịch |
| Khi `commit` hoặc `rollback` session | Cache cục bộ bị xóa | Hoàn tất hoặc hủy các thay đổi cache đang chờ theo cách xử lý giao dịch |
| Khi `close` session | Cache cục bộ kết thúc cùng session | Cache đã công bố không bị xóa chỉ vì một session đóng |
| Tác động của SQL chạy ngoài MyBatis | Không tự nhận biết | Không tự nhận biết |

“Cache cấp hai dùng chung” cần được hiểu trong phạm vi triển khai cache cụ thể. Với `<cache/>` mặc định, đây là cache trong bộ nhớ của cấu hình MyBatis đang dùng; nó không tự trở thành cache phân tán giữa nhiều JVM hoặc nhiều `SqlSessionFactory` độc lập.

## 3. Cache cục bộ: tái sử dụng bên trong một SqlSession

### 3.1. Phạm vi SESSION mặc định

Với `localCacheScope=SESSION`, kết quả truy vấn được giữ trong cache cục bộ của executor gắn với session. Hai lần chạy cùng statement, SQL, tham số và các thành phần khóa khác trong một session có thể dùng lại kết quả.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findByIdWithoutL2(10L);
    Product second = mapper.findByIdWithoutL2(10L);

    System.out.println(first == second); // Thường là true trong ví dụ này.
}
```

Ở đây `findByIdWithoutL2` sẽ được khai báo với `useCache=false` để loại cache cấp hai khỏi phép quan sát. Nếu không có sự kiện xóa cache ở giữa, lần thứ hai không cần chạy SQL và có thể trả lại chính đối tượng ở lần đầu.

Hệ quả cần chú ý:

```java
Product first = mapper.findByIdWithoutL2(10L);
first.setName("Tên chỉ sửa trong bộ nhớ");

Product second = mapper.findByIdWithoutL2(10L);
System.out.println(second.getName());
```

Lần đọc thứ hai có thể thấy tên vừa sửa, mặc dù ứng dụng chưa gọi `UPDATE`. Đó là thay đổi trên cùng đối tượng Java được tái sử dụng, không phải bằng chứng dữ liệu đã được lưu xuống cơ sở dữ liệu. Tránh sửa tùy tiện đối tượng truy vấn khi nó vẫn được dùng lại trong cùng session; có thể chuyển sang DTO riêng khi cần biến đổi dữ liệu để trình bày.

### 3.2. Những sự kiện xóa cache cục bộ

Các thao tác thường gặp gồm:

- Thực hiện mapped statement ghi dữ liệu qua executor, chẳng hạn `insert`, `update`, `delete`.
- Gọi `commit()` hoặc `rollback()` trên session.
- Gọi `session.clearCache()`.
- Đóng session.
- Chạy statement có yêu cầu `flushCache=true`.

`session.clearCache()` chỉ xóa cache cục bộ. Nó không phải lệnh xóa cache cấp hai của tất cả mapper.

Nếu hệ thống khác cập nhật dữ liệu trực tiếp trong cơ sở dữ liệu, session hiện hành không tự được thông báo. Một lần đọc tiếp theo vẫn có thể dùng cache cục bộ, dù giao dịch trong cơ sở dữ liệu cho phép nhìn thấy dữ liệu mới.

### 3.3. Phạm vi STATEMENT

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

Cấu hình này giới hạn việc chia sẻ cache cục bộ trong quá trình thực thi một statement; các lần gọi mapper độc lập sau đó không dùng lại kết quả cục bộ của lần trước. MyBatis vẫn cần cơ chế cache cục bộ trong xử lý truy vấn, trong đó có các trường hợp ánh xạ và truy vấn lồng nhau.

`STATEMENT` không tắt cache cấp hai. Nếu namespace có cache và statement có `useCache=true`, lần gọi tiếp theo vẫn có thể nhận kết quả từ cache cấp hai. Vì vậy, chỉ đổi `localCacheScope` rồi kết luận “mỗi lần gọi đều chạy SQL” là chưa đủ.

## 4. Cache cấp hai: chia sẻ theo namespace

### 4.1. Cho phép toàn cục và bật ở mapper

Cấu hình sau cho phép các mapper sử dụng cache cấp hai:

```xml
<settings>
    <setting name="cacheEnabled" value="true"/>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

`cacheEnabled` mặc định là `true`, nhưng điều đó không tạo cache cho mọi mapper. Với XML, namespace cần có khai báo:

```xml
<mapper namespace="example.product.ProductMapper">
    <cache/>
    <!-- resultMap và các statement -->
</mapper>
```

Khi đặt `cacheEnabled=false`, cache cấp hai của MyBatis không được sử dụng; cache cục bộ vẫn có vai trò riêng. Với mapper dùng annotation, `@CacheNamespace` là một cách khai báo cache tương ứng. Cần kiểm tra cách cấu hình thực tế nếu ứng dụng kết hợp XML và annotation.

### 4.2. Namespace là ranh giới vô hiệu hóa

Cache cấp hai được gắn với namespace, không tự phân tích quan hệ phụ thuộc giữa các bảng trong SQL.

Giả sử:

- `ProductMapper.findById` đọc bảng `product` và dùng cache của `ProductMapper`.
- `InventoryMapper.updateProductPrice` cũng cập nhật bảng `product`, nhưng thuộc namespace khác.

Lệnh ghi ở `InventoryMapper` không tự tìm và xóa cache của `ProductMapper` chỉ vì cả hai cùng dùng bảng `product`. Lần đọc tiếp theo qua `ProductMapper` có thể nhận kết quả cũ.

Một lựa chọn thiết kế là tập trung các truy vấn liên quan vào cùng namespace. Nếu nhiều mapper thực sự cần dùng chung một cache, có thể tham chiếu cache của namespace sở hữu:

```xml
<mapper namespace="example.inventory.InventoryMapper">
    <cache-ref namespace="example.product.ProductMapper"/>

    <update id="updateProductPrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

Khi đó hai namespace dùng chung cache và cùng phạm vi vô hiệu hóa. Cách này cũng làm phạm vi xóa rộng hơn, nên cần đánh giá tần suất ghi, số lượng truy vấn bị ảnh hưởng và cấu trúc phụ thuộc. Không nên gắn tất cả mapper vào một cache chỉ để tránh phân tích dữ liệu.

### 4.3. Công bố cache gắn với giao dịch

Cache cấp hai không đơn giản được cập nhật ngay tại thời điểm mỗi `SELECT` trả về. MyBatis quản lý các mục cache chờ và việc xóa cache theo cơ chế cache giao dịch.

Một luồng đọc dễ quan sát là:

1. Session A chạy truy vấn và nhận dữ liệu từ cơ sở dữ liệu khi cache chưa có mục phù hợp.
2. Kết quả được giữ để có thể đưa vào cache cấp hai.
3. A hoàn tất việc công bố cache, chẳng hạn bằng `commit()`.
4. Session B đọc cùng khóa và có thể lấy dữ liệu từ cache cấp hai.

Đóng một session chỉ đọc theo đường kết thúc bình thường cũng có thể công bố các mục cache đang chờ. Tuy nhiên, không nên thay thế quy tắc quản lý giao dịch của ứng dụng bằng giả định “cứ gọi `close` là dữ liệu chắc chắn được commit”. Session có thay đổi chưa hoàn tất cần được xử lý đúng theo giao dịch, và đường rollback có thể hủy các mục cache đang chờ.

Trong các ví dụ kiểm tra bên dưới, ta gọi `commit()` rõ ràng ở session nguồn để tránh phụ thuộc vào chi tiết đường đóng session. Với Spring, hãy để transaction manager quản lý commit và rollback.

Với lệnh ghi, cache namespace thường được đánh dấu cần xóa; việc xóa ở cache dùng chung được xử lý khi giao dịch cache hoàn tất. Không nên diễn giải thành “lệnh `UPDATE` vừa được gọi thì mọi session khác đã lập tức mất cache”.

### 4.4. Cấu hình mặc định của `<cache/>`

Với cache XML mặc định, các đặc điểm quan trọng gồm:

- Chính sách loại bỏ LRU.
- Kích thước mặc định 1.024 mục cache, không phải 1.024 byte hay 1.024 hàng dữ liệu.
- Không có chu kỳ xóa theo thời gian nếu không khai báo `flushInterval`.
- Chế độ đọc/ghi mặc định sử dụng tuần tự hóa để trả bản sao đối tượng, vì vậy đối tượng kết quả và những đối tượng liên quan được tuần tự hóa phải hỗ trợ `Serializable`.

Một mục cache của truy vấn danh sách có thể chứa nhiều hàng, nên chỉ nhìn `size` chưa đủ để ước tính bộ nhớ.

Ví dụ tùy chỉnh:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` có đơn vị mili giây. Đây là cơ chế xóa cache theo khoảng thời gian của triển khai cache, không phải cam kết dữ liệu luôn mới trong đúng 60 giây dưới mọi điều kiện giao dịch và đồng thời.

Nếu dùng `readOnly=true`, cache có thể chia sẻ trực tiếp cùng các đối tượng kết quả mà không tạo bản sao theo cách mặc định. Chỉ chọn khi đối tượng thực sự được dùng như dữ liệu bất biến và bên gọi không sửa chúng. Việc gán `readOnly=true` không tự làm một JavaBean trở nên bất biến.

## 5. Thứ tự tra cứu: cấp hai trước, cục bộ sau

Trong cấu hình executor có cache cấp hai, một truy vấn phù hợp thường đi theo luồng:

```text
Gọi mapped statement SELECT
           |
           v
Có cache cấp hai và statement cho phép dùng?
           |
           +-- Có, trúng cache --> Trả kết quả từ cache cấp hai
           |
           v
Executor kiểm tra cache cục bộ
           |
           +-- Trúng cache -----> Trả kết quả cục bộ
           |
           v
Chạy SQL qua JDBC
           |
           v
Lưu kết quả cục bộ; ghi nhận mục cache cấp hai chờ nếu áp dụng
```

Điều kiện sử dụng cache còn tùy loại statement và cách gọi, chẳng hạn truy vấn có `ResultHandler` tùy chỉnh không đi qua cơ chế cache cấp hai thông thường như truy vấn trả về danh sách.

Điểm cần nhớ là cấp hai được kiểm tra ở lớp bao ngoài executor. Không nên dùng mô hình “lúc nào cũng hỏi cấp một rồi mới hỏi cấp hai” để suy luận hành vi thực tế.

## 6. `useCache` và `flushCache` kiểm soát hai việc khác nhau

| Thuộc tính | Ý nghĩa chính | Mặc định thường gặp |
|---|---|---|
| `useCache` trên `select` | Cho phép statement đọc và ghi cache cấp hai | `true` |
| `flushCache` trên `select` | Yêu cầu xóa cache liên quan khi thực thi statement | `false` |
| `flushCache` trên `insert`, `update`, `delete` | Yêu cầu vô hiệu hóa cache namespace liên quan | `true` |

Ví dụ bỏ qua cấp hai:

```xml
<select id="findByIdWithoutL2"
        resultMap="productResult"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

Statement này vẫn có thể trúng cache cục bộ khi được gọi lặp lại trong cùng session với `localCacheScope=SESSION`.

Nếu một statement đặc biệt cần bỏ qua cấp hai và làm mới cache liên quan khi gọi, có thể khai báo:

```xml
<select id="findByIdAndFlush"
        resultMap="productResult"
        useCache="false"
        flushCache="true">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

Cách này có tác động rộng tới cache namespace và không nên đặt đại trà cho mọi truy vấn. Khi mục tiêu chỉ là bỏ việc tái sử dụng cục bộ giữa các lần gọi, hãy đánh giá `localCacheScope=STATEMENT`; khi mục tiêu là không dùng cấp hai cho một truy vấn, hãy đánh giá `useCache=false`.

Không đặt `flushCache=false` cho lệnh ghi chỉ để tăng tỷ lệ cache hit. Nếu lệnh ghi thay đổi dữ liệu mà truy vấn đã lưu, việc giữ cache có thể làm ứng dụng đọc dữ liệu cũ. Ngoài ra, lệnh ghi qua executor vẫn xóa cache cục bộ; thuộc tính này không biến thao tác ghi thành một thao tác không ảnh hưởng cache cấp một.

## 7. Ví dụ hoàn chỉnh để quan sát hai lớp cache

### 7.1. Dữ liệu mẫu

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);
```

Bean kết quả:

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

Mapper interface:

```java
package example.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    Product findByIdWithoutL2(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

Mapper XML, được đăng ký trong cấu hình MyBatis:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <cache/>

    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findByIdWithoutL2"
            resultMap="productResult"
            useCache="false">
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

Các đoạn Java sau giả định `sqlSessionFactory` đã được tạo đúng với datasource và mapper trên. Khi thử nghiệm, dùng `localCacheScope=SESSION`, bật cache cấp hai, không có tiến trình khác sửa dữ liệu, và bắt đầu phép kiểm tra cấp hai với cache chưa có dữ liệu. Có thể tạo lại `SqlSessionFactory` riêng cho mỗi phép thử để các lần chạy không ảnh hưởng nhau.

### 7.2. Quan sát cache cục bộ

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findByIdWithoutL2(10L);  // SELECT lần 1.
    Product second = mapper.findByIdWithoutL2(10L); // Dùng cache cục bộ.

    System.out.println(first == second); // true trong thiết lập này.

    session.clearCache();

    Product third = mapper.findByIdWithoutL2(10L);  // SELECT lần 2.
    System.out.println(first == third); // false với ánh xạ bean này.
}
```

Kết quả cần quan sát là có hai lượt thực thi `SELECT`, mặc dù mapper được gọi ba lần. Vì statement không dùng cấp hai, việc giảm số lượt SQL ở đây đến từ cache cục bộ.

### 7.3. Quan sát cache cấp hai giữa hai session

```java
Product first;

try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductMapper mapperA = sessionA.getMapper(ProductMapper.class);
    first = mapperA.findById(10L); // SELECT nếu cache cấp hai đang rỗng.
    sessionA.commit();            // Công bố mục cache đang chờ.
}

try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductMapper mapperB = sessionB.getMapper(ProductMapper.class);
    Product second = mapperB.findById(10L); // Có thể trúng cache cấp hai.

    System.out.println(first.getPrice().equals(second.getPrice()));
}
```

Session B không thể sử dụng cache cục bộ đã kết thúc của A. Nếu B không phát SQL trong thiết lập này, nguồn tái sử dụng là cache cấp hai.

Không dùng phép so sánh `first == second` để kết luận cấp hai có hoạt động hay không. Với `<cache/>` mặc định, cơ chế tuần tự hóa có thể trả bản sao khác tham chiếu nhưng cùng dữ liệu.

### 7.4. Quan sát vô hiệu hóa sau ghi

Bắt đầu với mục cache của `findById(10L)` đã được công bố từ phép thử trước:

```java
try (SqlSession writer = sqlSessionFactory.openSession()) {
    ProductMapper mapper = writer.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("390000.00"));
    writer.commit();
}

try (SqlSession reader = sqlSessionFactory.openSession()) {
    ProductMapper mapper = reader.getMapper(ProductMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 390000.00
}
```

Vì lệnh ghi và lệnh đọc thuộc cùng namespace, `updatePrice` có `flushCache=true` mặc định. Sau khi giao dịch ghi hoàn tất, mục cache cũ bị vô hiệu hóa; truy vấn ở session đọc mới phải nạp lại dữ liệu nếu chưa có mục phù hợp khác được công bố.

Nếu một session khác đã đọc dữ liệu cũ vào cache cục bộ trước khi writer commit, session đó có thể tiếp tục tái sử dụng kết quả cục bộ. Việc xóa cache cấp hai không phải cơ chế phát thông báo để xóa cache cục bộ của mọi session đang mở. Khi có nhiều giao dịch đồng thời, cần đánh giá cả thứ tự thao tác và mức cô lập của cơ sở dữ liệu.

## 8. Khi tích hợp Spring Boot

Với MyBatis-Spring, mapper thường được gọi qua `SqlSessionTemplate`. Session thực tế được quản lý theo giao dịch Spring và cấu hình tích hợp, nên không thể suy ra phạm vi cache cục bộ từ tuổi thọ của bean mapper.

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public BigDecimal readPriceTwice(long id) {
        Product first = productMapper.findByIdWithoutL2(id);
        Product second = productMapper.findByIdWithoutL2(id);
        return second.getPrice();
    }
}
```

Trong một giao dịch Spring có cấu hình MyBatis tham gia đúng, hai lời gọi thường dùng cùng session, nên có thể dùng lại cache cục bộ. Nếu gọi mapper bên ngoài giao dịch, các lời gọi riêng lẻ thường không giữ chung session để tái sử dụng cache cấp một.

Ví dụ cấu hình qua starter:

```yaml
mybatis:
  configuration:
    cache-enabled: true
    local-cache-scope: SESSION
```

Cấu hình này không thay cho `<cache/>` hoặc khai báo cache tương ứng ở mapper. Đồng thời, `@Transactional(readOnly=true)` biểu đạt thuộc tính giao dịch; nó không tự bật cache cấp hai và không bảo đảm mọi đối tượng kết quả là bất biến.

Trong code do Spring quản lý, không gọi `commit()`, `rollback()` hoặc `close()` thủ công trên `SqlSessionTemplate`. Các thao tác này thuộc trách nhiệm của transaction manager và hạ tầng tích hợp.

## 9. Kiểm thử đúng cách

Nên quan sát số lượt JDBC thực sự thực thi thay vì chỉ đo thời gian hoặc đếm số lần gọi mapper. Có thể dùng log SQL khi phát triển, hoặc bộ đếm quanh datasource trong kiểm thử tích hợp.

Một ma trận kiểm tra có ích:

| Tình huống | Thiết lập | Kỳ vọng cần kiểm tra |
|---|---|---|
| Gọi cùng truy vấn hai lần trong một session | `SESSION`, `useCache=false` | Một lượt SQL khi không có xóa cache ở giữa |
| Gọi lại sau `clearCache()` | `SESSION`, `useCache=false` | Có thêm lượt SQL |
| Hai lần gọi độc lập trong cùng session | `STATEMENT`, `useCache=false` | Hai lượt SQL |
| Hai session đọc cùng khóa, A đã công bố cache | Có `<cache/>`, `useCache=true` | B không cần SQL nếu mục cache còn hợp lệ |
| Hai session nhưng không khai báo cache namespace | Cấu hình mặc định còn lại | Mỗi session phải tự truy vấn |
| Lệnh ghi cùng namespace rồi commit | `flushCache=true` | Session đọc mới không dùng mục cache cũ |
| Lệnh ghi bị rollback | Giao dịch được điều khiển rõ ràng | Không công bố dữ liệu chưa commit vào cache |
| Ghi qua namespace khác không dùng chung cache | Cùng tác động dữ liệu đã cache | Có thể tái hiện kết quả cũ |
| SQL ghi chạy ngoài MyBatis | Cache chưa hết hạn hoặc bị xóa | Không có vô hiệu hóa tự động |

Để kết quả có ý nghĩa, hãy cô lập dữ liệu, cache và giao dịch của từng phép thử. Đặc biệt, kiểm thử cấp hai cần hai session thực sự khác nhau và cần hoàn tất bước công bố cache của session đầu. Một bài kiểm thử Spring luôn rollback toàn bộ giao dịch ở cuối có thể không đi qua ranh giới commit cần quan sát.

Không kết luận rollback “không hoạt động” chỉ từ số lượt SQL. Hãy kiểm tra cả trạng thái dữ liệu trong cơ sở dữ liệu và dữ liệu đọc lại qua session mới.

## 10. Chọn chiến lược theo đặc điểm dữ liệu

Cache cục bộ phù hợp với việc tránh lặp truy vấn trong một đơn vị công việc ngắn. Giữ session quá lâu vừa làm tăng bộ nhớ vừa kéo dài thời gian có thể đọc lại dữ liệu cũ. `SqlSession` cũng không phải đối tượng để dùng chung tùy ý giữa các luồng.

Cache cấp hai có thể hữu ích với dữ liệu được đọc nhiều, cập nhật ít, và có đường ghi được kiểm soát rõ. Trước khi bật, cần trả lời:

1. Những mapper nào đọc và ghi cùng tập dữ liệu?
2. Có tác vụ nền, ứng dụng khác hoặc người vận hành sửa trực tiếp cơ sở dữ liệu không?
3. Ứng dụng chạy bao nhiêu instance và cache có đồng bộ giữa các instance không?
4. Kết quả chứa bao nhiêu đối tượng, tốn bao nhiêu bộ nhớ và chi phí tuần tự hóa ra sao?
5. Khi dữ liệu cũ xuất hiện, nghiệp vụ có chấp nhận được không?

Với dữ liệu thay đổi thường xuyên, truy vấn phụ thuộc nhiều bảng hoặc nhiều nguồn ghi độc lập, có thể chọn không bật cấp hai cho mapper đó. Cache riêng ở tầng ứng dụng cũng là một lựa chọn khi cần khóa nghiệp vụ và chính sách vô hiệu hóa rõ ràng hơn, nhưng vẫn phải thiết kế tính nhất quán tương ứng.

Cache MyBatis không thay thế chỉ mục, SQL hiệu quả, giới hạn số hàng trả về hoặc phân tích kế hoạch thực thi. Một truy vấn chậm vẫn cần được tối ưu vì mọi lần cache miss đều phải thực hiện truy vấn đó.

## 11. Những nhầm lẫn cần tránh

| Nhận định | Cách hiểu chính xác |
|---|---|
| “MyBatis mặc định cache cấp hai cho mọi mapper.” | `cacheEnabled=true` cho phép hạ tầng; namespace vẫn cần khai báo cache. |
| “`useCache=false` bảo đảm chạy SQL.” | Thuộc tính này bỏ qua cấp hai; cache cục bộ vẫn có thể trả kết quả. |
| “`clearCache()` xóa mọi dữ liệu cache.” | Nó xóa cache cục bộ của session được gọi. |
| “Cùng bảng thì mọi mapper cùng được vô hiệu hóa.” | MyBatis không tự suy luận phụ thuộc theo bảng; ranh giới cache là namespace/cache được tham chiếu. |
| “Hai session khác nhau thì chắc chắn truy vấn hai lần.” | Session sau có thể trúng cache cấp hai. |
| “Cùng giá trị nhưng khác tham chiếu nghĩa là cache miss.” | Cache cấp hai mặc định có thể trả bản sao qua tuần tự hóa. |
| “Bật `STATEMENT` là tắt toàn bộ cache.” | Cấu hình này giới hạn cache cục bộ; cấp hai vẫn có thể hoạt động. |
| “Có cache thì giao dịch tự có tính nhất quán mạnh.” | Cache không tạo khóa nghiệp vụ hay mức cô lập; phải xét cả giao dịch cơ sở dữ liệu và các nguồn ghi. |

Khi chẩn đoán một kết quả đọc bất ngờ, hãy xác định statement, namespace, session thực tế và ranh giới giao dịch trước. Từ đó mới kiểm tra khóa cache, `useCache`, `flushCache` và đường cập nhật dữ liệu. Cách tiếp cận này giúp phân biệt lỗi ánh xạ, lỗi quản lý giao dịch và hành vi cache mà không phải tắt mọi cơ chế một cách thiếu căn cứ.