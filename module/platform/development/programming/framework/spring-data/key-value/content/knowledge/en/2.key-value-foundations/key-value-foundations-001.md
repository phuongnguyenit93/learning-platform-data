# Cấu trúc cặp khóa–giá trị và cách tra cứu bằng khóa

Spring Data KeyValue cung cấp mô hình lưu trữ trong đó một **khóa** xác định một **giá trị**. Ứng dụng dùng khóa để tìm lại đối tượng đã lưu mà không cần biết vị trí vật lý của dữ liệu. Mô hình này phù hợp với dữ liệu có định danh rõ ràng, chẳng hạn hồ sơ khách hàng theo mã, cấu hình theo tên hoặc sản phẩm theo SKU.

Trong Spring Data KeyValue, khóa thường được lấy từ trường định danh của entity, còn vùng chứa logic của dữ liệu được gọi là *keyspace*. **KeyValueTemplate** và repository che giấu phần lớn thao tác với adapter, giúp mã ứng dụng làm việc với entity Java thay vì tự quản lý cấu trúc lưu trữ.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt keyspace, key và value trong một bản ghi key–value.
- Giải thích vì sao địa chỉ của một bản ghi được xác định bởi cả keyspace và key.
- Khai báo định danh entity bằng **@Id** và chỉ định keyspace bằng **@KeySpace**.
- Tra cứu một entity theo khóa bằng **KeyValueTemplate** hoặc repository.
- Nhận biết khi nào tra cứu theo khóa phù hợp và giới hạn của kiểu lưu trữ này.

## 1. Một bản ghi key–value gồm những gì?

Một bản ghi cơ bản có dạng:

~~~text
key -> value
~~~

- **Key (khóa):** giá trị định danh dùng để tìm bản ghi. Ví dụ: **CUS-1042**, **SKU-RED-01** hoặc **setting:timezone**.
- **Value (giá trị):** dữ liệu gắn với khóa. Giá trị có thể là một đối tượng nghiệp vụ như **Customer**, **Product** hoặc một cấu trúc dữ liệu khác mà adapter hỗ trợ.
- **Keyspace:** không gian tên logic gom các khóa cùng loại dữ liệu. Ví dụ: **customers**, **products** và **settings**.

Có thể hình dung keyspace như một vùng chứa hoặc một bảng logic. Trong mỗi keyspace, key xác định một value:

| Keyspace | Key | Value minh họa |
|---|---|---|
| **customers** | **CUS-1042** | **Customer(id=CUS-1042, name="An")** |
| **customers** | **CUS-1043** | **Customer(id=CUS-1043, name="Bình")** |
| **products** | **CUS-1042** | **Product(id=CUS-1042, name="Bàn phím")** |

Hai bản ghi cuối cùng có cùng chuỗi key nhưng nằm trong hai keyspace khác nhau. Vì vậy, địa chỉ đầy đủ của bản ghi là cặp:

\[
\text{Địa chỉ bản ghi} = (\text{keyspace}, \text{key})
\]

Key **CUS-1042** trong **customers** không trùng địa chỉ với key **CUS-1042** trong **products**.

### Keyspace giúp phân tách dữ liệu

Keyspace giúp adapter biết phải tìm trong vùng dữ liệu nào. Nếu ứng dụng lưu nhiều loại entity, mỗi loại có thể có keyspace riêng. Điều này hạn chế va chạm khóa giữa các loại dữ liệu và làm rõ phạm vi của một thao tác đọc, ghi hoặc xóa.

Tên keyspace cần ổn định và có ý nghĩa. Đổi tên keyspace có thể khiến dữ liệu cũ không còn được tìm thấy qua metadata mới, trừ khi ứng dụng có bước di chuyển dữ liệu tương ứng.

## 2. Ánh xạ entity Java thành key và value

Spring Data KeyValue dùng metadata của entity để xác định keyspace và trường định danh. Hai annotation thường gặp là:

- **@Id** từ **org.springframework.data.annotation.Id**: đánh dấu thuộc tính làm khóa của entity.
- **@KeySpace** từ **org.springframework.data.keyvalue.annotation.KeySpace**: chỉ định keyspace mà entity thuộc về.

Ví dụ một entity sản phẩm:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    protected Product() {
        // Dành cho cơ chế ánh xạ đối tượng.
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Với đối tượng:

~~~java
Product product =
    new Product("SKU-RED-01", "Bàn phím cơ", new BigDecimal("1250000"));
~~~

metadata cho biết:

| Thành phần | Giá trị |
|---|---|
| Loại entity | **Product** |
| Keyspace | **products** |
| Key lấy từ **@Id** | **SKU-RED-01** |
| Value | Đối tượng **Product** cùng các thuộc tính của nó |

Adapter nhận keyspace, key và value để thực hiện thao tác lưu trữ. Ứng dụng không cần tự ghép chuỗi **products:SKU-RED-01** thành một khóa vật lý; việc biểu diễn địa chỉ cụ thể thuộc về adapter.

### Chọn định danh tốt

Một key tốt thường có các đặc điểm sau:

1. **Duy nhất trong keyspace:** hai entity khác nhau trong cùng keyspace không được dùng chung một key nếu chúng cần được lưu như hai bản ghi riêng.
2. **Ổn định:** key không nên thay đổi trong suốt vòng đời của entity. Nếu nghiệp vụ cần đổi mã hiển thị, hãy cân nhắc dùng một ID ổn định làm **@Id** và lưu mã hiển thị thành thuộc tính khác.
3. **Có thể xác định khi tra cứu:** phía gọi phải biết key hoặc có cách lấy key trước khi gọi thao tác đọc.
4. **Có quy tắc chuẩn hóa rõ ràng:** nếu key bắt nguồn từ dữ liệu người dùng, hãy thống nhất cách xử lý chữ hoa, chữ thường, khoảng trắng và ký tự đặc biệt. Không nên phụ thuộc vào hành vi ngầm của từng adapter.

Không nên dùng tên người dùng hoặc một thuộc tính có thể chỉnh sửa làm ID nếu nghiệp vụ cho phép thay đổi thuộc tính đó thường xuyên.

## 3. Tra cứu trực tiếp bằng KeyValueTemplate

**KeyValueTemplate** triển khai abstraction **KeyValueOperations**. Template nhận entity, lấy thông tin keyspace và ID từ metadata, sau đó ủy quyền thao tác cho **KeyValueAdapter**.

Với adapter dựa trên Map, có thể tạo template như sau:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueOperations operations =
    new KeyValueTemplate(new MapKeyValueAdapter());
~~~

Ví dụ lưu và đọc lại một sản phẩm:

~~~java
Product product =
    new Product("SKU-RED-01", "Bàn phím cơ", new BigDecimal("1250000"));

// Lưu entity; keyspace và key được suy ra từ metadata của Product.
operations.insert(product);

// Tra cứu bằng key và kiểu entity.
Product found = operations.findById("SKU-RED-01", Product.class);

if (found != null) {
    System.out.println(found.getName());
}
~~~

Ở lời gọi **findById**, có hai thông tin quan trọng:

- **SKU-RED-01** là key cần tìm.
- **Product.class** cho biết loại entity cần ánh xạ và cung cấp metadata để xác định keyspace **products**.

Về mặt khái niệm, thao tác đọc diễn ra theo luồng:

~~~mermaid
flowchart TD
    A["findById(key, Product.class)"] --> B["Đọc metadata của Product"]
    B --> C["Xác định keyspace: products"]
    B --> D["Nhận key: SKU-RED-01"]
    C --> E["KeyValueTemplate gọi adapter"]
    D --> E
    E --> F["Tìm value tại (products, SKU-RED-01)"]
    F --> G["Ánh xạ value thành Product"]
    G --> H["Trả entity cho ứng dụng"]
~~~

Nếu không có bản ghi tương ứng, kết quả của thao tác đọc bằng template có thể là **null**. Vì vậy, hãy kiểm tra kết quả trước khi truy cập thuộc tính. Với repository theo hợp đồng Spring Data, **findById** trả về **Optional<T>**, nên cách xử lý vắng mặt sẽ khác.

### Vì sao cần truyền kiểu entity?

Chỉ truyền key là chưa đủ trong một kho có nhiều keyspace. Kiểu entity cung cấp metadata để template biết phạm vi cần tìm và cách ánh xạ value về đối tượng Java. Chẳng hạn, cùng key **CUS-1042** có thể xuất hiện trong **customers** và **products**; kiểu entity giúp phân biệt hai vùng dữ liệu đó.

## 4. Tra cứu bằng repository

Nếu ứng dụng đã cấu hình repository infrastructure cho adapter đang dùng, có thể thao tác qua repository. Repository cung cấp API quen thuộc của Spring Data và giữ phần truy xuất dữ liệu bên ngoài service.

Ví dụ:

~~~java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
~~~

Một service có thể tra cứu như sau:

~~~java
import java.util.Optional;

public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Optional<Product> findProduct(String productId) {
        return products.findById(productId);
    }
}
~~~

Repository dùng kiểu ID **String**, khớp với kiểu của thuộc tính **Product.id**. Hợp đồng **CrudRepository.findById** trả về **Optional<Product>**:

~~~java
products.findById("SKU-RED-01")
    .ifPresent(product ->
        System.out.println(product.getName())
    );
~~~

Repository cần được đăng ký với cấu hình repository phù hợp cho KeyValue store hoặc adapter cụ thể. Khi wiring đã hoàn tất, mã nghiệp vụ chỉ cần phụ thuộc vào interface repository.

## 5. Tra cứu bằng key khác với tìm theo thuộc tính

Tra cứu theo key phù hợp khi đã biết định danh của bản ghi. Ví dụ:

~~~java
operations.findById("SKU-RED-01", Product.class);
~~~

Nếu chỉ biết tên sản phẩm, chẳng hạn **Bàn phím cơ**, thì đây là một điều kiện trên value chứ không phải key. Ứng dụng cần dùng cơ chế truy vấn mà adapter hỗ trợ, hoặc thiết kế một chỉ mục/key riêng cho nhu cầu tra cứu đó.

| Nhu cầu | Loại thao tác | Ví dụ |
|---|---|---|
| Biết ID sản phẩm | Tra cứu trực tiếp theo key | **findById("SKU-RED-01", Product.class)** |
| Biết tên sản phẩm | Truy vấn theo thuộc tính | Tìm **Product.name = "Bàn phím cơ"** |
| Lấy các sản phẩm trong keyspace | Đọc tập entity theo loại | **findAllOf(Product.class)** nếu API/store đang dùng hỗ trợ |
| Biết ID khách hàng | Tra cứu trong keyspace khách hàng | **findById("CUS-1042", Customer.class)** |

Tra cứu trực tiếp theo key thường có đường đi ngắn vì adapter có thể định vị value bằng địa chỉ **(keyspace, key)**. Truy vấn theo thuộc tính có thể phải duyệt hoặc sử dụng cơ chế chỉ mục riêng. Hiệu năng cụ thể phụ thuộc vào adapter và cách adapter triển khai truy vấn.

Đừng gọi **findById** với tên hoặc mã mô tả nếu thuộc tính đó không phải **@Id**. Spring Data sẽ dùng giá trị truyền vào như một key; nó không tự hiểu đó là điều kiện tìm kiếm trên mọi thuộc tính của entity.

## 6. Một số lỗi thường gặp

**Dùng trùng ID trong cùng keyspace.** Nếu hai sản phẩm cùng có ID **SKU-RED-01**, chúng cùng trỏ đến một địa chỉ logic. Hãy bảo đảm quy tắc tạo ID không sinh ra va chạm.

**Cho rằng ID là duy nhất trên toàn bộ kho.** Trong mô hình có keyspace, ID được xét trong phạm vi keyspace. Hai loại entity khác nhau có thể có cùng chuỗi ID mà không nhất thiết xung đột.

**Tra cứu bằng sai loại entity.** Gọi **findById(id, Customer.class)** khi bản ghi thuộc keyspace sản phẩm khiến template tìm trong metadata của **Customer**. Hãy truyền đúng kiểu entity.

**Thay đổi ID sau khi lưu.** ID xác định địa chỉ bản ghi. Khi ID thay đổi, thao tác đọc bằng ID mới có thể không tìm thấy dữ liệu đã lưu dưới ID cũ. Hãy coi ID là bất biến; nếu cần đổi định danh, thực hiện quy trình tạo bản ghi mới và xử lý bản ghi cũ có chủ đích.

**Nhầm key với toàn bộ value.** Key chỉ định vị bản ghi. Các thuộc tính như tên, giá hoặc trạng thái vẫn là dữ liệu trong value và cần truy vấn theo thuộc tính nếu muốn tìm bằng chúng.

**Giả định Map có độ bền như cơ sở dữ liệu.** Map adapter lưu dữ liệu trong bộ nhớ của tiến trình. Dữ liệu có thể mất khi ứng dụng dừng hoặc khởi động lại và không tự tạo cơ chế sao lưu, đồng bộ hay chia sẻ dữ liệu giữa nhiều instance. Đây là lựa chọn hữu ích cho thực hành, kiểm thử hoặc dữ liệu tạm; yêu cầu độ bền cần một adapter và kho lưu trữ đáp ứng yêu cầu đó.

## 7. Tự kiểm tra

1. Một entity **Order** có **@KeySpace("orders")** và **@Id = "ORD-200"**. Địa chỉ logic của entity là gì?
2. Có thể lưu một **Customer** và một **Product** cùng ID **100** không? Điều kiện nào quyết định việc đó có xung đột?
3. Vì sao lời gọi **findById("Bàn phím cơ", Product.class)** không đồng nghĩa với tìm sản phẩm theo tên?
4. Khi dùng **KeyValueTemplate**, kiểu entity được truyền vào giúp xác định những thông tin nào?
5. Điều gì xảy ra với dữ liệu trong Map adapter khi tiến trình ứng dụng kết thúc?

**Gợi ý trả lời:** địa chỉ gồm keyspace và key; ID có thể trùng giữa hai keyspace khác nhau; **findById** tìm theo ID đã ánh xạ; kiểu entity cung cấp metadata về keyspace và ánh xạ; Map adapter giữ dữ liệu trong bộ nhớ tiến trình nên dữ liệu không tự tồn tại qua lần khởi động sau.

## Kết luận

Cấu trúc key–value của Spring Data KeyValue dựa trên ba thành phần: keyspace xác định vùng dữ liệu, key xác định một bản ghi trong vùng đó và value chứa entity được lưu. **@KeySpace** cùng **@Id** cung cấp metadata cho việc ánh xạ; **KeyValueTemplate.findById** và repository **findById** giúp ứng dụng tra cứu theo định danh. Khi thiết kế entity, hãy chọn ID ổn định, bảo đảm tính duy nhất trong keyspace và phân biệt rõ tra cứu theo key với truy vấn theo thuộc tính.

