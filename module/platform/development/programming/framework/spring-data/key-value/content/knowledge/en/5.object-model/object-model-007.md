# Kế thừa kiểu dữ liệu và cách tổ chức đối tượng trong cùng keyspace

Trong Spring Data KeyValue, keyspace là vùng logic chứa các cặp khóa–giá trị. Nhiều lớp Java có thể được tổ chức trong cùng một keyspace nếu mô hình miền và adapter được thiết kế cho cách lưu trữ đó. Khi sử dụng kế thừa, cần phân biệt hai quyết định: quan hệ kiểu giữa các lớp Java và nơi lưu trữ mà mỗi lớp ánh xạ tới. Kế thừa không tự động tạo keyspace riêng, còn việc dùng chung keyspace cũng không tự động tạo quan hệ kế thừa giữa các lớp.

Bài này sử dụng một danh mục gồm nhiều loại mặt hàng để minh họa cách chia sẻ thuộc tính và hành vi, cách gán keyspace, cách tránh trùng ID, cách đọc dữ liệu đa hình và khi nào nên chọn keyspace riêng hoặc composition. Các ví dụ thuộc phạm vi Spring Data KeyValue với entity, `@KeySpace`, `@Id`, `KeyValueRepository` và adapter lưu trữ trong bộ nhớ.

## 1. Phân biệt kiểu dữ liệu, keyspace và key

Một đối tượng được định vị trong kho key-value bằng keyspace và key:

```text
(keyspace, key) -> value
```

Ba khái niệm cần được tách biệt:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Kiểu Java | Đối tượng thuộc lớp nào? | `Book`, `Device` |
| Keyspace | Đối tượng được lưu trong vùng logic nào? | `catalog-items` |
| Key / ID | Đối tượng cụ thể nào trong vùng đó? | `book-101`, `device-205` |

Hai lớp `Book` và `Device` có thể cùng ánh xạ tới keyspace `catalog-items`. Khi đó, keyspace là vùng lưu trữ chung, còn ID phân biệt từng mục. Nếu hai đối tượng trong cùng keyspace có cùng ID, chúng cùng địa chỉ lưu trữ và có thể ghi đè hoặc xung đột với nhau, tùy adapter.

`@KeySpace` xác định keyspace của persistent entity. `@Id` đánh dấu thuộc tính dùng làm định danh. Các annotation này không biểu diễn quan hệ kế thừa; quan hệ kế thừa vẫn do Java định nghĩa bằng `extends`.

## 2. Dùng lớp cơ sở để chia sẻ thuộc tính

Giả sử hệ thống quản lý sách và thiết bị trong một danh mục. Cả hai loại đều có ID, tên và trạng thái hoạt động. Ta có thể đặt các thuộc tính chung trong một lớp cơ sở:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public abstract class CatalogItem {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected CatalogItem() {
    }

    protected CatalogItem(String id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
```

Lớp cơ sở khai báo ID và các thuộc tính dùng chung. Việc đặt `@Id` ở lớp cha giúp tránh lặp lại khai báo định danh trong từng lớp con. Spring Data mapping metadata có thể nhận biết các persistent property được kế thừa từ lớp cha; vẫn nên xác minh bằng kiểm thử mapping với phiên bản và cấu hình cụ thể của ứng dụng.

Hai lớp con bổ sung dữ liệu riêng:

```java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public class Book extends CatalogItem {

    private String isbn;

    protected Book() {
    }

    public Book(String id, String name, boolean active, String isbn) {
        super(id, name, active);
        this.isbn = isbn;
    }

    public String getIsbn() {
        return isbn;
    }
}
```

```java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public class Device extends CatalogItem {

    private String manufacturer;

    protected Device() {
    }

    public Device(String id, String name, boolean active, String manufacturer) {
        super(id, name, active);
        this.manufacturer = manufacturer;
    }

    public String getManufacturer() {
        return manufacturer;
    }
}
```

Các lớp cụ thể đều khai báo cùng giá trị `@KeySpace("catalog-items")`. Việc khai báo tường minh trên từng entity giúp cấu hình keyspace dễ đọc và không phụ thuộc vào giả định annotation có được kế thừa theo quy tắc Java hay không. Lớp cơ sở cũng có annotation để thể hiện ý định của mô hình chung; repository và adapter cần được kiểm thử với chính các kiểu cụ thể được lưu.

## 3. Hình dung các đối tượng trong cùng keyspace

Với ID khác nhau, các đối tượng có thể được tổ chức như sau:

```text
keyspace: catalog-items

book-101   -> Book {
                id: "book-101",
                name: "Spring in Practice",
                active: true,
                isbn: "978-..."
              }

device-205 -> Device {
                id: "device-205",
                name: "Development Laptop",
                active: true,
                manufacturer: "Example Corp"
              }
```

```mermaid
flowchart TB
    K["Keyspace: catalog-items"]
    K --> B["book-101"]
    K --> D["device-205"]
    B --> BV["Book value"]
    D --> DV["Device value"]
    BV --> BA["Thuộc tính CatalogItem"]
    BV --> BB["isbn"]
    DV --> DA["Thuộc tính CatalogItem"]
    DV --> DB["manufacturer"]
```

Điểm quan trọng là mỗi cặp `(keyspace, key)` phải xác định duy nhất một mục lưu trữ. ID có thể dùng tiền tố theo loại như `book-` và `device-`, UUID, hoặc một bộ cấp phát ID chung. Tiền tố chỉ là quy ước của ứng dụng; adapter không nhất thiết tự hiểu tiền tố đó.

Nếu `Book` và `Device` cùng dùng ID `101` trong `catalog-items`, chúng đang cạnh tranh cùng một địa chỉ. Vì vậy, khi nhiều kiểu entity dùng chung keyspace, quy tắc duy nhất của ID phải được xác định trên toàn keyspace, không chỉ trong từng lớp Java.

## 4. Chọn repository theo ranh giới mô hình

Khi các lớp con là những biến thể của cùng một khái niệm miền và thực sự cần truy cập như một tập hợp thống nhất, có thể khai báo repository theo kiểu gốc:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CatalogItemRepository
        extends KeyValueRepository<CatalogItem, String> {
}
```

Tầng ứng dụng có thể lưu các kiểu cụ thể thông qua kiểu gốc:

```java
public class CatalogService {

    private final CatalogItemRepository repository;

    public CatalogService(CatalogItemRepository repository) {
        this.repository = repository;
    }

    public void registerExamples() {
        repository.save(new Book(
            "book-101", "Spring in Practice", true, "978-0000000000"
        ));

        repository.save(new Device(
            "device-205", "Development Laptop", true, "Example Corp"
        ));
    }
}
```

Đây là cách thể hiện ý định rằng `Book` và `Device` là các dạng của `CatalogItem`. Tuy nhiên, khả năng lưu và đọc lại lớp con qua repository kiểu gốc phụ thuộc cách `KeyValueTemplate`, mapping context và adapter giữ hoặc chuyển đổi value. Map adapter có thể giữ object Java trong bộ nhớ, trong khi adapter tuần tự hóa cần cơ chế bảo toàn kiểu thực tế. Hãy kiểm thử cả thao tác lưu lớp con và đọc lại qua kiểu cha trước khi dựa vào hành vi đa hình.

Một lựa chọn khác là khai báo repository riêng cho từng lớp cụ thể:

```java
public interface BookRepository extends KeyValueRepository<Book, String> {
}

public interface DeviceRepository extends KeyValueRepository<Device, String> {
}
```

Nếu cả hai entity cùng dùng keyspace `catalog-items`, hai repository vẫn hướng đến cùng vùng logic. Repository riêng không tự tạo namespace vật lý riêng và không giải quyết va chạm ID. Ngoài ra, không nên giả định truy vấn `findAll()` của repository kiểu con luôn tự lọc các value theo runtime type trên mọi adapter. Cần xác minh hành vi của adapter và query engine đang dùng; nếu cần phân tách rõ, hãy dùng keyspace riêng hoặc một cơ chế lọc theo loại được hỗ trợ rõ ràng.

## 5. Bảo toàn thông tin kiểu khi lưu trữ

Khi adapter giữ trực tiếp object Java trong Map, runtime object vẫn có lớp cụ thể như `Book` hoặc `Device`. Khi adapter chuyển object thành dạng dữ liệu khác, chẳng hạn JSON hoặc một cấu trúc lưu trữ bên ngoài, quá trình đọc lại cần biết phải khôi phục thành kiểu nào.

Có hai khái niệm thường bị nhầm lẫn:

- **Discriminator nghiệp vụ** là một thuộc tính của mô hình, ví dụ `kind = "BOOK"` hoặc `kind = "DEVICE"`. Ứng dụng có thể dùng nó để phân loại, lọc hoặc áp dụng quy tắc nghiệp vụ.
- **Type metadata** là thông tin phục vụ mapping để khôi phục đúng lớp Java khi đọc dữ liệu đa hình. Nó thuộc cơ chế chuyển đổi và lưu trữ của adapter.

Nếu converter của ứng dụng hỗ trợ type metadata của Spring Data, `@TypeAlias` có thể cung cấp tên ngắn, ổn định cho kiểu lưu trữ:

```java
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.keyvalue.annotation.KeySpace;

@TypeAlias("catalog-book")
@KeySpace("catalog-items")
public class Book extends CatalogItem {
    // Các thuộc tính riêng của sách.
}
```

`@TypeAlias` không tạo keyspace mới và cũng không tự bảo đảm mọi adapter đều ghi hoặc đọc type metadata. Nó chỉ có ý nghĩa khi mapping converter đang dùng hỗ trợ alias và type information được lưu cùng dữ liệu. Nếu adapter không lưu type metadata, cần cấu hình serializer/converter hoặc lưu discriminator rõ ràng và viết logic khôi phục kiểu phù hợp.

Với dữ liệu đã tồn tại, đổi tên lớp Java hoặc đổi alias có thể ảnh hưởng đến khả năng đọc dữ liệu cũ. Khi thay đổi định danh kiểu, cần có kế hoạch tương thích hoặc chuyển đổi dữ liệu.

## 6. Truy vấn trong keyspace có nhiều kiểu

Khi nhiều lớp cùng keyspace, hãy xác định rõ truy vấn cần tìm theo thuộc tính chung hay thuộc tính riêng.

**Truy vấn theo thuộc tính chung:** các trường như `name` hoặc `active` có thể nằm trong lớp gốc. Một repository theo `CatalogItem` có thể biểu đạt các truy vấn miền trên những thuộc tính đó, nếu query engine của adapter hỗ trợ biểu thức tương ứng.

**Truy vấn theo thuộc tính riêng:** `isbn` chỉ có ở `Book`, còn `manufacturer` chỉ có ở `Device`. Các truy vấn này cần được thiết kế với kiểu cụ thể, query engine có khả năng lọc theo kiểu, hoặc logic ứng dụng sau khi đọc dữ liệu. Không nên giả định query method trên repository kiểu cha có thể truy cập property chỉ tồn tại trong lớp con.

Nếu cần lọc theo loại thường xuyên, có thể bổ sung một discriminator nghiệp vụ vào lớp gốc:

```java
public enum CatalogItemKind {
    BOOK,
    DEVICE
}
```

```java
public abstract class CatalogItem {

    @Id
    private String id;

    private CatalogItemKind kind;

    // Các thuộc tính và hành vi chung.
}
```

Mỗi lớp con đặt `kind` tương ứng khi khởi tạo. Cách này giúp mô hình biểu đạt loại đối tượng một cách tường minh, nhưng việc truy vấn theo discriminator vẫn phụ thuộc khả năng query của adapter. Discriminator nghiệp vụ cũng không thay thế type metadata cần thiết để khôi phục đúng lớp Java.

## 7. Khi nào nên dùng chung keyspace?

Dùng chung keyspace có ích khi các loại đối tượng:

- Thuộc cùng một khái niệm miền và thường được xử lý như một tập hợp.
- Có quy tắc định danh thống nhất và có thể bảo đảm ID không va chạm.
- Có các thuộc tính chung đủ rõ để hỗ trợ truy vấn và xử lý chung.
- Có vòng đời và yêu cầu lưu trữ tương tự nhau.

Ví dụ, `Book` và `Device` cùng là `CatalogItem`, có thể được liệt kê trong một danh mục, dùng chung trạng thái hoạt động và cùng chịu một quy tắc quản lý vòng đời. Khi đó, keyspace `catalog-items` thể hiện một vùng dữ liệu thống nhất.

Ngược lại, nên cân nhắc keyspace riêng nếu các loại dữ liệu có vòng đời, chính sách truy cập, quy mô, cách truy vấn hoặc quy tắc ID khác nhau đáng kể. Ví dụ:

```java
@KeySpace("books")
public class Book {
    @Id
    private String id;
    private String isbn;
}

@KeySpace("devices")
public class Device {
    @Id
    private String id;
    private String manufacturer;
}
```

Lúc này, cùng một giá trị ID có thể xuất hiện ở cả hai keyspace mà không trùng địa chỉ lưu trữ vì keyspace là một phần của địa chỉ. Cách tổ chức này cũng làm cho repository theo từng kiểu dễ phân tách hơn.

## 8. Kế thừa hay composition?

Không nên dùng kế thừa chỉ để tránh lặp vài thuộc tính. Kế thừa phù hợp khi quan hệ giữa các kiểu thực sự là “là một”: mọi `Book` và `Device` đều có thể được xử lý hợp lý như một `CatalogItem`. Nếu các đối tượng chỉ chia sẻ một nhóm dữ liệu hoặc một khả năng, composition thường diễn đạt mô hình rõ hơn.

Ví dụ một thiết bị có thông tin bảo hành:

```java
public class Warranty {

    private int durationMonths;
    private String provider;

    // Constructor và getter.
}
```

```java
@KeySpace("catalog-items")
public class Device extends CatalogItem {

    private String manufacturer;
    private Warranty warranty;

    // Constructor và hành vi miền.
}
```

`Warranty` không cần kế thừa `CatalogItem`; nó là thành phần của `Device`. Cách này giữ ranh giới kiểu rõ ràng và tránh tạo ra hệ thống phân cấp kế thừa quá sâu.

| Tiêu chí | Kế thừa | Composition |
|---|---|---|
| Quan hệ miền | Kiểu con là một dạng của kiểu cha | Đối tượng chứa hoặc sử dụng thành phần khác |
| Thuộc tính chung | Đặt trong lớp gốc | Đóng gói trong thành phần có thể tái sử dụng |
| Đa hình | Có thể xử lý các lớp con qua kiểu gốc | Truy cập qua cấu trúc thành phần hoặc interface |
| Thay đổi mô hình | Có thể ảnh hưởng toàn bộ hệ phân cấp | Thường giới hạn trong thành phần và đối tượng chứa |
| Lưu trữ | Cần xác định keyspace và cách bảo toàn kiểu con | Cần xác định thành phần được nhúng hay lưu độc lập |

## 9. Các rủi ro cần kiểm tra

**Trùng ID trong keyspace chung.** ID duy nhất chỉ trong từng lớp là chưa đủ nếu các lớp dùng chung keyspace. Hãy thiết kế ID duy nhất trên toàn vùng hoặc tách keyspace.

**Giả định repository riêng nghĩa là kho riêng.** Hai repository cùng trỏ tới keyspace giống nhau vẫn dùng chung vùng dữ liệu. Tên interface không quyết định namespace lưu trữ.

**Mất thông tin kiểu khi chuyển đổi.** Nếu adapter tuần tự hóa dữ liệu mà không lưu type metadata hoặc discriminator, khi đọc có thể không khôi phục được lớp con. Kiểm thử round-trip cho từng kiểu cụ thể.

**Truy vấn nhầm kiểu.** `findAll()` hoặc truy vấn theo thuộc tính chung có thể trả về nhiều kiểu nếu keyspace dùng chung. Kiểm tra query engine và cách repository xử lý kết quả trên adapter thực tế.

**Thay đổi lớp cơ sở gây ảnh hưởng dữ liệu.** Thêm, đổi tên hoặc đổi kiểu thuộc tính kế thừa có thể ảnh hưởng mapping và dữ liệu đã lưu. Cần kiểm thử tương thích khi thay đổi mô hình.

**Hệ phân cấp quá sâu.** Nhiều cấp kế thừa làm khó hiểu thuộc tính nào thuộc kiểu nào và gây khó khăn cho mapping. Ưu tiên một lớp gốc rõ ràng và composition cho các phần mở rộng độc lập.

## 10. Kiểm thử mô hình đa hình

Trước khi sử dụng mô hình nhiều kiểu trong cùng keyspace, hãy tạo kiểm thử tích hợp với adapter thực tế và xác minh các trường hợp sau:

1. Lưu từng lớp con bằng ID khác nhau và xác nhận chúng cùng xuất hiện trong keyspace mong muốn.
2. Lưu hai lớp con có cùng ID để xác định rõ hành vi va chạm; sau đó bảo đảm quy tắc ID của ứng dụng ngăn trường hợp không hợp lệ.
3. Đọc lại từng mục qua kiểu cụ thể và qua kiểu gốc; xác nhận runtime type cùng các thuộc tính riêng được giữ nguyên.
4. Thực hiện `findAll`, `findById`, truy vấn theo thuộc tính chung và truy vấn theo discriminator; xác nhận tập kết quả có đúng kiểu và đúng số lượng.
5. Kiểm tra `deleteById` và `save` khi có nhiều kiểu cùng keyspace để chắc chắn thao tác chỉ tác động tới mục có đúng địa chỉ.
6. Nếu adapter tuần tự hóa, kiểm thử dữ liệu sau khi đóng và mở lại kho lưu trữ, bao gồm trường hợp alias hoặc tên lớp thay đổi.

Với Map adapter trong bộ nhớ, các kiểm thử cần chạy trên cùng một adapter hoặc application context khi muốn quan sát dữ liệu giữa các thao tác. Nếu tạo context mới với Map mới, dữ liệu cũ không tự xuất hiện trở lại.

Khi chọn đúng ranh giới kiểu và keyspace, Spring Data KeyValue có thể lưu nhiều dạng đối tượng trong cùng một vùng dữ liệu mà vẫn giữ mô hình miền dễ hiểu. Điều kiện quan trọng là ID phải duy nhất trong phạm vi keyspace, repository phải phản ánh đúng kiểu dữ liệu cần thao tác, và adapter phải bảo toàn được thông tin cần thiết để đọc lại đối tượng.
