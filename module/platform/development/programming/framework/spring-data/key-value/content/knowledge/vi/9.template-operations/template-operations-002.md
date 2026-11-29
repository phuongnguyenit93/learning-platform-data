# Chèn đối tượng bằng insert với ID tự xác định hoặc truyền tường minh

Spring Data KeyValue cung cấp hai cách chèn entity qua **KeyValueOperations** hoặc **KeyValueTemplate**: gọi `insert(entity)` để template lấy ID từ metadata của entity, hoặc gọi `insert(entity, id)` để truyền key một cách tường minh. Cả hai cách đều ghi value vào keyspace được xác định từ kiểu entity.

Cần phân biệt việc template **đọc ID đã có trên entity** với việc **tạo ID mới**. Lời gọi `insert(entity)` không tự sinh một mã định danh nghiệp vụ. Ứng dụng phải chuẩn bị ID trước, hoặc truyền ID vào overload thứ hai. Nếu entity có thuộc tính `@Id` và đồng thời truyền ID riêng, hãy giữ hai giá trị nhất quán để tránh lưu object dưới một key nhưng bên trong object lại mang ID khác.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích hai overload `insert(entity)` và `insert(entity, id)`.
- Mô tả cách KeyValueTemplate xác định keyspace và ID khi chèn entity.
- Phân biệt ID lấy từ metadata entity với ID được truyền tường minh.
- Tạo ID ở tầng ứng dụng khi entity cần một định danh mới.
- Nhận biết lỗi trùng key và trường hợp ID trong object không khớp key lưu trữ.
- Chọn thao tác insert hoặc update phù hợp với mục đích.

## 1. Địa chỉ lưu trữ gồm keyspace và key

Spring Data KeyValue định vị một bản ghi bằng cặp **(keyspace, key)**. Keyspace xác định vùng dữ liệu của loại entity; key xác định bản ghi trong vùng đó.

Ví dụ entity Product:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

Với entity có ID là **SKU-01**, keyspace là **products**, địa chỉ logic là:

\[
(\text{keyspace}, \text{key}) = (\text{products}, \text{SKU-01})
\]

ID **SKU-01** có thể xuất hiện trong keyspace khác mà không xung đột với bản ghi Product, vì keyspace là một phần của địa chỉ.

## 2. Chèn bằng ID trên entity: insert(entity)

Khi gọi overload một tham số:

~~~java
Product product = new Product("SKU-01", "Bàn phím");

Product inserted = operations.insert(product);
~~~

KeyValueTemplate đọc metadata của kiểu entity, xác định keyspace, rồi lấy giá trị ID từ thuộc tính định danh được nhận diện bởi mapping metadata. Với ví dụ trên:

- Keyspace lấy từ **@KeySpace("products")**.
- Key lấy từ thuộc tính **id** được đánh dấu **@Id**.
- Value là object Product được chèn.

Luồng xử lý khái niệm:

~~~mermaid
flowchart TD
    A["insert(product)"] --> B["Đọc metadata của Product"]
    B --> C["Xác định keyspace: products"]
    B --> D["Đọc ID: SKU-01"]
    C --> E["Gọi KeyValueAdapter"]
    D --> E
    E --> F["Chèn value tại (products, SKU-01)"]
    F --> G["Trả entity đã chèn"]
~~~

### ID phải có trước khi gọi insert

Overload này cần entity có ID hợp lệ. Nếu ID chưa được gán, template không có key để định vị bản ghi. Spring Data KeyValue không nên được hiểu là tự động sinh ID cho mọi entity. Nếu ứng dụng cần ID mới, hãy tạo ID bằng cơ chế của ứng dụng trước khi gọi insert.

Ví dụ dùng UUID:

~~~java
import java.util.UUID;

String id = UUID.randomUUID().toString();

Product product = new Product(id, "Bàn phím");
operations.insert(product);
~~~

Cách sinh ID nên phù hợp với miền nghiệp vụ. Có thể dùng UUID, mã do hệ thống cấp hoặc ID từ nguồn dữ liệu ngoài. Điều quan trọng là ID duy nhất trong keyspace và ổn định sau khi entity được lưu.

## 3. Chèn bằng ID truyền tường minh: insert(entity, id)

Overload hai tham số cho phép caller cung cấp key riêng:

~~~java
Product product = new Product("SKU-01", "Bàn phím");

Product inserted =
    operations.insert(product, "SKU-01");
~~~

Template vẫn xác định keyspace từ metadata của kiểu Product, nhưng dùng đối số thứ hai làm key cho thao tác chèn. Cách này hữu ích khi ID đến từ nguồn bên ngoài hoặc khi mô hình lưu trữ sử dụng key do service quản lý.

Một ví dụ khác là nhận mã từ hệ thống danh mục:

~~~java
String catalogCode = "CAT-2026-0042";

Product product = new Product(catalogCode, "Bàn phím cơ");

operations.insert(product, catalogCode);
~~~

### ID truyền tường minh có tự cập nhật thuộc tính @Id không?

Không nên giả định đối số ID sẽ tự gán ngược vào thuộc tính **@Id** của object. Đối số đó chỉ định key được sử dụng cho thao tác lưu trữ. Vì vậy, nếu entity có ID riêng, hãy truyền cùng giá trị:

~~~java
String id = "SKU-01";
Product product = new Product(id, "Bàn phím");

operations.insert(product, id);
~~~

Nếu truyền một ID khác:

~~~java
Product product = new Product("SKU-01", "Bàn phím");

operations.insert(product, "SKU-99");
~~~

thì key lưu trữ có thể là **SKU-99**, trong khi **product.getId()** vẫn trả về **SKU-01**. Điều này làm cho object và địa chỉ lưu trữ không nhất quán. Khi đọc bằng key **SKU-99**, entity nhận được vẫn có thể mang ID **SKU-01**. Nếu sau đó gọi overload update tự lấy ID từ entity, thao tác có thể nhắm tới key **SKU-01**.

Chỉ dùng ID tường minh khác ID trên object khi đây là thiết kế có chủ đích, đã xác định rõ cách đọc, cập nhật và xóa. Với entity có **@Id**, thông thường nên giữ hai giá trị giống nhau.

## 4. Khi nào nên dùng từng overload?

| Tình huống | Cách gọi | Nguồn key |
|---|---|---|
| Entity đã có thuộc tính ID được ánh xạ | `insert(entity)` | ID lấy từ metadata entity |
| ID được tạo ở service trước khi tạo entity | `insert(entity)` | ID đã gán vào entity |
| ID đến từ hệ thống ngoài và không nằm trong entity | `insert(entity, externalId)` | Đối số ID tường minh |
| Entity có ID và cần chỉ định rõ key lưu trữ | `insert(entity, id)` | Đối số ID; nên khớp với ID trên entity |
| Muốn thay đổi bản ghi đã có | Dùng thao tác update phù hợp | Key của entity hoặc ID được truyền tường minh |

Hai overload có cùng mục tiêu là chèn một value vào keyspace. Khác biệt nằm ở nguồn key mà template sử dụng.

## 5. Xử lý ID trùng

Insert dành cho việc tạo một bản ghi mới. Nếu key đã tồn tại trong cùng keyspace, thao tác chèn có thể phát sinh **DuplicateKeyException** thay vì âm thầm thay thế bản ghi hiện có.

Ví dụ:

~~~java
operations.insert(new Product("SKU-01", "Bàn phím"));

// Một lần insert khác cùng keyspace và key:
operations.insert(new Product("SKU-01", "Bàn phím khác"));
~~~

Lần chèn thứ hai xung đột vì cả hai object đều hướng tới địa chỉ **(products, SKU-01)**.

Cùng chuỗi key trong hai keyspace khác nhau không phải trường hợp trùng địa chỉ:

- **(products, SKU-01)**
- **(customers, SKU-01)**

### Không dùng insert như thao tác upsert

Nếu mục đích là thay đổi value của một bản ghi đã tồn tại, hãy dùng thao tác cập nhật theo hợp đồng của adapter, chẳng hạn **update(entity)** hoặc overload nhận ID tường minh nếu API đang dùng hỗ trợ. Insert và update diễn đạt hai ý định khác nhau: tạo bản ghi mới và thay đổi bản ghi đã có.

Nếu nghiệp vụ cần hành vi upsert, hãy định nghĩa rõ cách xử lý khi key tồn tại hoặc chưa tồn tại. Đừng dựa vào tác dụng phụ của một adapter cụ thể để suy ra rằng insert luôn ghi đè.

## 6. Chọn nguồn ID và kiểm tra tính hợp lệ

Trước khi chèn, service nên đảm bảo ID:

1. Không null và không rỗng.
2. Có đúng kiểu mà entity hoặc adapter mong đợi.
3. Được chuẩn hóa theo một quy tắc thống nhất.
4. Duy nhất trong keyspace.
5. Không thay đổi tùy tiện sau khi entity đã được lưu.

Ví dụ kiểm tra ID chuỗi trước khi tạo entity:

~~~java
public Product createProduct(String id, String name) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Product ID không được để trống");
    }

    Product product = new Product(id, name);
    return operations.insert(product);
}
~~~

Nếu ID được tạo tự động ở tầng service, có thể đóng gói việc tạo ID vào một factory hoặc thành phần chuyên trách. Điều đó giúp mọi đường tạo entity tuân theo cùng một quy tắc.

### ID từ request và ID trong object

Khi API nhận ID từ nhiều nguồn, ví dụ ID trên URL và ID trong payload, cần kiểm tra chúng nhất quán trước khi insert hoặc update. Không nên âm thầm dùng một giá trị để tìm và giá trị còn lại để ghi.

Với thao tác tạo mới, hợp đồng API thường chọn một nguồn ID duy nhất:

- Client cung cấp ID và service xác thực rồi gán vào entity.
- Service tự sinh ID rồi tạo entity.
- Một hệ thống ngoài cấp ID và service truyền ID đó rõ ràng vào template.

Chọn một quy tắc nhất quán giúp tránh lưu entity dưới key không tương ứng với định danh nghiệp vụ.

## 7. Ví dụ service với hai cách insert

Ví dụ service hỗ trợ hai luồng tạo sản phẩm: một luồng dùng ID đã nằm trong entity, một luồng nhận ID bên ngoài.

~~~java
import java.util.UUID;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations operations;

    public ProductCatalog(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product createWithGeneratedId(String name) {
        String id = UUID.randomUUID().toString();

        Product product = new Product(id, name);

        return operations.insert(product);
    }

    public Product createWithExternalId(String externalId, String name) {
        if (externalId == null || externalId.isBlank()) {
            throw new IllegalArgumentException("External ID không hợp lệ");
        }

        Product product = new Product(externalId, name);

        return operations.insert(product, externalId);
    }
}
~~~

Trong phương thức thứ nhất, service tạo ID rồi gán vào entity; template lấy ID từ metadata entity. Trong phương thức thứ hai, service truyền rõ ID vào overload hai tham số. Vì entity cũng được khởi tạo với cùng external ID, key lưu trữ và ID bên trong object nhất quán.

Nếu ứng dụng không cần ID trong payload, hãy bỏ thuộc tính đó khỏi DTO tạo mới và để service quản lý việc sinh ID. Nếu cần giữ ID từ hệ thống ngoài, hãy kiểm tra định dạng và quyền sử dụng ID trước khi ghi.

## 8. Những lỗi thường gặp

**Gọi insert khi ID chưa có.** Overload `insert(entity)` cần đọc được ID từ entity. Hãy tạo ID trước hoặc truyền ID tường minh.

**Cho rằng insert tự sinh ID.** Template lấy ID từ metadata; nó không thay thế cơ chế cấp ID của ứng dụng.

**Truyền ID tường minh khác ID trên entity.** Key lưu trữ và ID khi đọc lại object có thể không khớp. Hãy đồng bộ hai giá trị hoặc thiết kế rõ việc dùng external key.

**Dùng insert để ghi đè.** Insert là thao tác chèn bản ghi mới; key đã tồn tại có thể dẫn đến DuplicateKeyException. Dùng update hoặc quy trình upsert đã định nghĩa khi cần cập nhật.

**Chỉ kiểm tra ID trên entity mà quên keyspace.** ID chỉ duy nhất trong phạm vi keyspace. Cùng ID ở keyspace khác là địa chỉ khác.

**Thay đổi ID sau khi chèn.** Đổi ID có thể khiến thao tác update tiếp theo nhắm tới key khác, trong khi bản ghi cũ vẫn tồn tại. Hãy coi ID là ổn định hoặc triển khai quy trình di chuyển có xác minh.

## 9. Tự kiểm tra

1. `insert(product)` lấy ID từ đâu?
2. `insert(product, "SKU-99")` sử dụng giá trị nào làm key?
3. Đối số ID tường minh có nên được kỳ vọng tự gán vào thuộc tính **@Id** không?
4. Vì sao hai lần insert cùng keyspace và key có thể phát sinh DuplicateKeyException?
5. Nếu entity có ID null nhưng service đã có external ID, có thể dùng overload nào?
6. Khi nào nên dùng update thay cho insert?

**Gợi ý trả lời:** overload một tham số đọc ID từ metadata entity; overload hai tham số dùng ID truyền vào; không giả định template tự sửa thuộc tính ID trên object; insert tạo bản ghi mới nên key trùng là xung đột; dùng overload insert(entity, id); update dành cho bản ghi cần thay đổi theo hợp đồng adapter.

## Kết luận

Spring Data KeyValue hỗ trợ chèn entity bằng ID lấy từ metadata qua **insert(entity)** hoặc bằng key được cung cấp tường minh qua **insert(entity, id)**. Template xác định keyspace từ kiểu entity và dùng nguồn ID tương ứng để định vị value. Lời gọi insert không thay thế cơ chế sinh ID của ứng dụng; hãy chuẩn bị ID hợp lệ, giữ ID trên entity khớp key truyền vào khi có **@Id**, xử lý key trùng và dùng update cho mục đích cập nhật bản ghi đã tồn tại.

