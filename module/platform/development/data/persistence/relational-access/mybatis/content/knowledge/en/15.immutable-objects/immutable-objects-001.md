# Ánh xạ bằng constructor thay vì setter

## 1. Vì sao chọn constructor khi đọc dữ liệu?

Một câu `SELECT` trả về các cột, còn ứng dụng Java cần một đối tượng có ý nghĩa. MyBatis nối hai phía bằng ánh xạ kết quả. Với một JavaBean thông thường, việc tạo đối tượng có thể diễn ra theo cách sau:

```text
Tạo đối tượng bằng constructor không tham số
    → gán id
    → gán mã sản phẩm
    → gán tên
    → gán giá
    → trả đối tượng cho ứng dụng
```

Cách này phù hợp khi mô hình được thiết kế để thay đổi từng thuộc tính. Tuy nhiên, một mô hình đọc như ảnh chụp giá sản phẩm thường cần đầy đủ các dữ liệu bắt buộc ngay khi được tạo. Nếu cho phép gọi `new ProductSnapshot()` rồi gán dần, lớp có thể tồn tại ở trạng thái thiếu mã, thiếu giá hoặc chưa xác định được định danh.

Constructor mapping chuyển các giá trị từ kết quả SQL thành đối số của constructor:

```text
Hàng kết quả SQL
    → lấy các cột đã khai báo
    → chuyển sang kiểu Java tương ứng
    → gọi constructor với đủ đối số
    → trả đối tượng đã được khởi tạo
```

Trong module MyBatis, điều này giữ nguyên quyền chủ động viết SQL của lập trình viên. Phần thay đổi nằm ở cách MyBatis tạo đối tượng nhận kết quả. Mapper vẫn khai báo truy vấn; `resultMap` mô tả các cột đi vào constructor; `TypeHandler` thực hiện chuyển đổi dữ liệu khi cần.

Sau bài học, bạn có thể:

- Nhận diện trường hợp nên dùng constructor mapping cho mô hình đọc bất biến.
- Tạo một lớp không có setter và ánh xạ bằng `resultMap` tường minh.
- Phân biệt trách nhiệm của SQL, ánh xạ và constructor.
- Xử lý những rủi ro cơ bản về kiểu dữ liệu, thứ tự đối số và giá trị `NULL`.

## 2. Constructor mapping giải quyết vấn đề gì?

Xét mô hình thay đổi được:

```java
public class ProductRow {
    private Long id;
    private String sku;

    public ProductRow() {
    }

    public void setId(Long id) {
        this.id = id;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }
}
```

Mã ứng dụng có thể tạo `ProductRow` nhưng chưa gán `id` và `sku`. Tùy thiết kế, trạng thái đó có thể hợp lệ hoặc có thể làm lỗi xuất hiện rất xa thời điểm đọc dữ liệu.

Với một lớp bất biến, constructor xác lập các dữ liệu cần thiết ngay từ đầu:

```java
public ProductSnapshot(Long id, String sku, String name, BigDecimal price) {
    // Kiểm tra dữ liệu và gán toàn bộ trạng thái tại đây.
}
```

Khi ánh xạ qua constructor này, MyBatis phải có các giá trị tương ứng để gọi nó. Những quy tắc được constructor kiểm tra sẽ được áp dụng cả khi đối tượng được tạo từ kết quả truy vấn.

Tuy nhiên, gọi constructor chưa đủ để làm lớp bất biến. Một constructor vẫn có thể thuộc về lớp chứa setter, trường công khai hoặc tham chiếu đến collection có thể sửa. Tính bất biến là đặc điểm thiết kế của lớp Java; constructor mapping là cách giúp MyBatis tạo đúng lớp đó.

| Khía cạnh | Mô hình dùng setter | Mô hình khởi tạo qua constructor |
| --- | --- | --- |
| Trạng thái ban đầu | Có thể được điền dần | Có các đối số ngay lúc tạo |
| Kiểm tra dữ liệu bắt buộc | Có thể nằm rải rác hoặc ở bước riêng | Có thể tập trung trong constructor |
| Thay đổi sau khi tạo | Phụ thuộc các phương thức cập nhật | Có thể chủ động ngăn bằng thiết kế lớp |
| Hợp đồng ánh xạ | Tên thuộc tính và khả năng gán | Constructor, kiểu và các cột làm đối số |
| Trường hợp thường gặp | DTO cập nhật, dữ liệu trung gian | Mô hình đọc, giá trị nghiệp vụ, kết quả báo cáo |

Không cần chuyển mọi lớp sang bất biến. Hãy chọn dựa trên vòng đời dữ liệu và cách ứng dụng sử dụng nó.

## 3. Ví dụ: ảnh chụp dữ liệu sản phẩm

Giả sử ứng dụng có bảng:

```sql
CREATE TABLE product (
    id          BIGINT         PRIMARY KEY,
    sku         VARCHAR(40)    NOT NULL,
    name        VARCHAR(200)   NOT NULL,
    price       DECIMAL(12, 2) NOT NULL
);
```

Một hàng ví dụ:

```sql
INSERT INTO product (id, sku, name, price)
VALUES (101, 'BOOK-JAVA-01', 'Java thực hành', 250000.00);
```

Ứng dụng muốn đọc dữ liệu này thành `ProductSnapshot`. Tên `Snapshot` nhấn mạnh đây là giá trị tại thời điểm truy vấn. Khi cơ sở dữ liệu thay đổi sau đó, đối tượng Java đang giữ trong bộ nhớ không tự cập nhật.

### 3.1. Thiết kế lớp Java

Ví dụ sau dùng Java 17 và đặt lớp trong package `example.mybatis.readmodel`:

```java
package example.mybatis.readmodel;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductSnapshot {
    private final Long id;
    private final String sku;
    private final String name;
    private final BigDecimal price;

    public ProductSnapshot(
            Long id,
            String sku,
            String name,
            BigDecimal price) {
        this.id = Objects.requireNonNull(id, "id is required");
        this.sku = requireText(sku, "sku");
        this.name = requireText(name, "name");
        this.price = Objects.requireNonNull(price, "price is required");

        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

Lớp có một constructor công khai, các trường `private final` và các phương thức đọc. Các kiểu được lưu trong ví dụ là `Long`, `String` và `BigDecimal`, đều là những kiểu bất biến. Không có setter để thay đổi `price` trên đối tượng đã đọc.

Các kiểm tra trong constructor phản ánh hợp đồng của mô hình này: phải có định danh, mã, tên và giá không âm. Một mô hình báo cáo khác có thể cho phép tên hoặc giá vắng mặt; khi đó cần thiết kế hợp đồng tương ứng, thay vì sao chép nguyên các kiểm tra trên.

### 3.2. Khai báo Mapper

```java
package example.mybatis.mapper;

import example.mybatis.readmodel.ProductSnapshot;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductSnapshot findById(@Param("id") Long id);
}
```

`@Param("id")` đặt tên tham số cho câu SQL. Nó phục vụ đường đưa dữ liệu vào truy vấn. Các đối số constructor nhận dữ liệu ở đường đọc kết quả và được khai báo riêng trong `resultMap`.

### 3.3. Ánh xạ constructor trong XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.mybatis.mapper.ProductMapper">
    <resultMap id="productSnapshotMap"
               type="example.mybatis.readmodel.ProductSnapshot"
               autoMapping="false">
        <constructor>
            <idArg column="product_id" javaType="java.lang.Long"/>
            <arg column="product_sku" javaType="java.lang.String"/>
            <arg column="product_name" javaType="java.lang.String"/>
            <arg column="product_price" javaType="java.math.BigDecimal"/>
        </constructor>
    </resultMap>

    <select id="findById" resultMap="productSnapshotMap">
        SELECT id    AS product_id,
               sku   AS product_sku,
               name  AS product_name,
               price AS product_price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Trong cấu hình này:

- `type` chỉ lớp Java cần tạo.
- `<constructor>` mô tả cách tạo đối tượng qua constructor.
- `<idArg>` khai báo đối số dùng làm định danh trong cơ chế ánh xạ kết quả của MyBatis.
- `<arg>` khai báo các đối số constructor còn lại.
- `column` trỏ đến nhãn cột trong kết quả truy vấn, ở đây là các alias `product_*`.
- `javaType` chỉ kiểu Java của đối số.
- `autoMapping="false"` giữ việc ánh xạ kết quả của ví dụ ở dạng tường minh.

Ví dụ dùng ánh xạ theo thứ tự. Thứ tự bốn phần tử trong `<constructor>` khớp thứ tự `(Long id, String sku, String name, BigDecimal price)` của constructor. Khi nhiều đối số cùng là `String`, việc đổi vị trí `sku` và `name` có thể vẫn phù hợp về kiểu nhưng sai ý nghĩa dữ liệu. Vì vậy, thứ tự và ý nghĩa cần được đối chiếu cùng nhau.

`<idArg>` không có nghĩa là yêu cầu cơ sở dữ liệu sinh khóa và không tự bật `useGeneratedKeys`. Đây là khai báo cho đường đọc kết quả. Khi chọn kiểu cho đối số, dùng tên lớp đầy đủ như trên giúp phân biệt rõ `java.lang.Long` với kiểu nguyên thủy `long`.

## 4. Một hàng SQL trở thành đối tượng như thế nào?

Với hàng sản phẩm `id = 101`, luồng có thể được hình dung qua lời gọi Java tương đương về dữ liệu:

```java
ProductSnapshot product = new ProductSnapshot(
    101L,
    "BOOK-JAVA-01",
    "Java thực hành",
    new BigDecimal("250000.00")
);
```

MyBatis đọc các cột được khai báo, dùng cơ chế xử lý kiểu thích hợp để lấy giá trị từ JDBC, rồi tạo đối tượng bằng constructor tương ứng. Đoạn trên diễn giải dữ liệu đầu vào; ứng dụng không cần viết lời gọi đó trong Mapper.

Ba bên có trách nhiệm riêng:

| Thành phần | Trách nhiệm trong ví dụ |
| --- | --- |
| SQL | Chọn đúng hàng và xuất đúng các cột, alias cần ánh xạ |
| `resultMap` | Nối cột kết quả với từng đối số và kiểu Java |
| Constructor | Xác lập trạng thái đối tượng và kiểm tra hợp đồng của lớp |

Ví dụ, constructor kiểm tra `price >= 0`, nhưng không tự biết câu SQL đã chọn nhầm sản phẩm hay chưa. Ngược lại, SQL trả đủ cột cũng không bảo đảm lớp Java hợp lệ nếu constructor nhận nhầm giá trị do cấu hình sai thứ tự.

Ứng dụng có thể đọc đối tượng bằng một `SqlSession` độc lập đã được cấu hình Mapper:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    ProductSnapshot product = mapper.findById(101L);

    if (product != null) {
        System.out.println(product.getSku());
        System.out.println(product.getPrice());
    }
}
```

Đoạn này giả định đã có `SqlSessionFactory sqlSessionFactory` và import `org.apache.ibatis.session.SqlSession`. Trong một phương thức Mapper trả về một đối tượng như trên, không tìm thấy hàng sẽ cho kết quả `null`. Đối tượng đã tạo được giữ các giá trị của nó sau khi phiên đóng; việc dùng kiểu bất biến không biến `SqlSession` thành thành phần có thể chia sẻ tùy ý giữa các luồng.

## 5. Vì sao chọn ánh xạ tường minh ở ví dụ này?

MyBatis có khả năng tự động ánh xạ constructor trong những điều kiện và cấu hình phù hợp. Khi xây mô hình đọc quan trọng, một `resultMap` tường minh giúp nhìn thấy trực tiếp hợp đồng giữa SQL và Java:

```text
product_id    → Long       → đối số thứ 1
product_sku   → String     → đối số thứ 2
product_name  → String     → đối số thứ 3
product_price → BigDecimal → đối số thứ 4
```

Việc thêm một cột khác vào `SELECT` không tạo thêm đối số cho constructor đã khai báo. Việc đổi tên trường Java cũng không tự sửa alias SQL. Khi thay đổi mô hình, cần xem xét lại cả constructor lẫn `resultMap`.

Constructor mapping còn có thể sử dụng tên đối số khi cấu hình và thông tin tên tham số phù hợp. Đó là một lựa chọn để giảm phụ thuộc vào vị trí, nhưng cần quản lý tên và cấu hình biên dịch cẩn thận. Bài này dùng một constructor và thứ tự tường minh để làm rõ cơ chế cơ bản.

## 6. `NULL`, kiểu dữ liệu và dữ liệu không hợp lệ

### 6.1. Giá trị vắng mặt phải có ý nghĩa trong mô hình

Một cột `NOT NULL` của bảng gốc vẫn có thể trở thành `NULL` trong kết quả của một phép `LEFT JOIN` hoặc biểu thức SQL. Hợp đồng ánh xạ phải dựa trên kết quả truy vấn thực tế.

Nếu giá trị có thể vắng mặt, hãy cân nhắc kiểu tham chiếu phù hợp như `Long`, `Integer` hoặc một kiểu giá trị có quy ước rõ ràng. Đối số kiểu nguyên thủy như `long` không biểu diễn được `null`. Không nên tự thay mọi `NULL` bằng `0` chỉ để gọi được constructor, vì điều đó có thể đổi nghĩa dữ liệu.

Trong ví dụ `ProductSnapshot`, giá là bắt buộc. Khi kết quả có `product_price = NULL`, constructor từ chối tạo một đối tượng thiếu giá. Nếu nghiệp vụ thật sự cho phép giá chưa xác định, cần dùng mô hình cho phép trạng thái đó và xử lý rõ ở phía ứng dụng.

### 6.2. Chọn kiểu Java khớp cả constructor lẫn dữ liệu JDBC

Các giá trị JDBC cần được chuyển thành đúng kiểu đối số. Với ví dụ trên, `DECIMAL` được nhận bằng `BigDecimal`, còn định danh `BIGINT` được nhận bằng `Long`. Với enum, mã nghiệp vụ hay định dạng đặc biệt, có thể cần `TypeHandler` phù hợp.

Nếu thay constructor từ `Long` thành `long`, hoặc từ `BigDecimal` thành một lớp `Money`, việc thay đổi không chỉ nằm ở thân lớp. Khai báo đối số và đường chuyển đổi dữ liệu phải được cập nhật tương ứng.

### 6.3. Constructor từ chối dữ liệu sẽ làm thao tác đọc thất bại

Nếu constructor ném ngoại lệ do dữ liệu vi phạm hợp đồng, thao tác ánh xạ không tạo ra được kết quả thành công. Khi chẩn đoán lỗi, cần xem chuỗi nguyên nhân của ngoại lệ, thông báo kiểm tra trong constructor và dữ liệu thực tế của hàng gây lỗi.

Đừng thêm constructor rỗng hoặc setter chỉ để làm lỗi biến mất. Trước hết hãy xác định nguyên nhân:

1. Câu SQL xuất sai cột hoặc sai alias.
2. Cấu hình đối số bị nhầm thứ tự hoặc kiểu.
3. Dữ liệu lưu trữ vi phạm quy tắc mà mô hình mong đợi.
4. Quy tắc của mô hình đang chặt hơn yêu cầu nghiệp vụ thật.

Cách sửa phụ thuộc vào nguyên nhân. Ví dụ, dữ liệu báo cáo lấy từ `LEFT JOIN` có thể cần một projection cho phép thiếu thông tin, thay vì dùng thẳng một đối tượng nghiệp vụ đòi hỏi đầy đủ dữ liệu.

## 7. Tính bất biến có giới hạn nào?

### 7.1. `final` không tự bảo vệ nội dung của collection

Ví dụ sau chỉ ngăn gán lại tham chiếu:

```java
private final List<String> tags;
```

Nếu constructor giữ trực tiếp một `ArrayList` do bên gọi truyền vào, bên gọi vẫn có thể sửa danh sách đó. Một cách thiết kế thường dùng là tạo bản sao phù hợp và chỉ công khai dữ liệu không cho sửa:

```java
this.tags = List.copyOf(tags);
```

Tuy nhiên, `List.copyOf` cũng có hợp đồng riêng, chẳng hạn từ chối phần tử `null`, và không tự biến các phần tử có thể thay đổi thành bất biến. Khi mô hình có collection hoặc quan hệ đối tượng con, cần thiết kế thêm cách dựng cấu trúc đó. Constructor mapping của vài cột đơn giản chưa giải quyết toàn bộ bài toán kết quả một nhiều.

### 7.2. Đối tượng đọc bất biến vẫn có thể trở thành dữ liệu cũ

Bất biến nghĩa là trạng thái của đối tượng không bị thay đổi sau khi tạo theo thiết kế của lớp. Nó không bảo đảm dữ liệu luôn mới so với cơ sở dữ liệu. Giao dịch, cache MyBatis và thời điểm truy vấn vẫn quyết định phiên bản dữ liệu mà ứng dụng quan sát.

Nếu giá sản phẩm thay đổi, ứng dụng có thể đọc một `ProductSnapshot` mới. Với trường hợp sửa dữ liệu, có thể dùng một lệnh cập nhật hoặc mô hình đầu vào riêng, thay vì thêm setter vào snapshot chỉ để phục vụ thao tác ghi.

### 7.3. Getter có thể được dùng cho đường ghi tham số

Một đối tượng không có setter vẫn có thể cung cấp dữ liệu cho SQL thông qua các thuộc tính đọc được. Chẳng hạn, `#{sku}` có thể lấy giá trị từ getter của đối tượng tham số. Thiết kế bất biến của đối tượng kết quả và thiết kế tham số cho câu `INSERT` hoặc `UPDATE` là hai quyết định có liên quan nhưng cần đánh giá theo nhu cầu cụ thể.

## 8. Lỗi thường gặp và hướng kiểm tra

| Hiện tượng | Điều cần đối chiếu |
| --- | --- |
| MyBatis không tạo được đối tượng | Constructor có phù hợp các kiểu đối số đã khai báo không? |
| `sku` và `name` bị đổi chỗ | Thứ tự các `<arg>` cùng kiểu `String` có khớp ý nghĩa constructor không? |
| Đối số nhận giá trị thiếu | Alias trong SQL có đúng `column` của ánh xạ không? |
| Lỗi khi đọc hàng có `NULL` | Kiểu đối số và kiểm tra constructor có cho phép giá trị vắng mặt không? |
| Lỗi xuất hiện sau khi thêm constructor mới | Cách chọn constructor có còn rõ ràng với cấu hình hiện tại không? |
| Một trường chưa được khởi tạo như mong đợi | Trường đó đã có đối số tương ứng hoặc cơ chế ánh xạ phù hợp chưa? |
| Đối tượng có trường `final` nhưng nội dung vẫn đổi | Có giữ hoặc trả ra tham chiếu đến dữ liệu có thể thay đổi không? |

Với ví dụ đang dùng, hãy bắt đầu từ bộ ba: danh sách cột của `SELECT`, bốn đối số của `<constructor>` và chữ ký constructor Java. So sánh từng vị trí giúp phát hiện nhanh lỗi cấu hình trước khi xem xét các cơ chế phức tạp hơn.

## 9. Tự kiểm tra thiết kế

Trước khi dùng constructor mapping cho một mô hình đọc, hãy trả lời:

- Mỗi giá trị bắt buộc có mặt ngay lúc tạo đối tượng hay không?
- `resultMap` có chỉ rõ cột, kiểu và thứ tự đối số tương ứng không?
- Hai đối số cùng kiểu có nguy cơ bị đảo ý nghĩa không?
- Những giá trị nào có thể là `NULL` sau phép JOIN hoặc biểu thức SQL?
- Constructor kiểm tra quy tắc nào, và thao tác đọc sẽ làm gì khi dữ liệu không thỏa mãn?
- Các tham chiếu lưu trong lớp có thực sự an toàn trước thay đổi từ bên ngoài không?
- Ứng dụng có phân biệt ảnh chụp dữ liệu đã đọc với trạng thái hiện tại trong cơ sở dữ liệu không?

Một bài thực hành ngắn là đọc hàng sản phẩm bằng `ProductMapper`, kiểm tra các getter và so sánh với các giá trị SQL. Sau đó thử thay đổi thứ tự hai `<arg>` kiểu `String` trong môi trường thực hành để quan sát vì sao khớp kiểu chưa đủ bảo đảm khớp ý nghĩa. Khôi phục ánh xạ đúng trước khi sử dụng mô hình trong ứng dụng.

Constructor mapping giúp hợp đồng tạo đối tượng xuất hiện rõ trong cấu hình MyBatis. Khi constructor, kiểu Java và kết quả SQL cùng nhất quán, ứng dụng nhận được một mô hình đã khởi tạo đầy đủ và có thể giữ bất biến theo thiết kế của lớp.
