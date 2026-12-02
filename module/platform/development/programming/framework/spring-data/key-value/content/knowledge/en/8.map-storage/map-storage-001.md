# Cấu trúc Map theo keyspace bên trong MapKeyValueAdapter

`MapKeyValueAdapter` là adapter lưu trữ của Spring Data KeyValue dựa trên cấu trúc Map trong bộ nhớ. Dữ liệu được tổ chức theo hai cấp: Map bên ngoài phân chia theo **keyspace**, còn Map bên trong định vị đối tượng theo **ID**. Mỗi entry của Map bên trong giữ một đối tượng miền tương ứng với cặp `(keyspace, id)`.

Có thể hình dung cấu trúc logic như sau:

```text
MapKeyValueAdapter
└── store: Map<String, Map<Object, Object>>
    ├── "products"
    │   ├── "P-100" -> Product(...)
    │   └── "P-200" -> Product(...)
    └── "customers"
        ├── "C-100" -> Customer(...)
        └── "C-200" -> Customer(...)
```

Map ngoài dùng tên keyspace làm khóa. Giá trị tương ứng là một Map khác, trong đó khóa là ID và giá trị là đối tượng được lưu. Cách tổ chức này cho phép hai keyspace có cùng một ID mà không tranh cùng một vị trí, đồng thời giúp adapter thực hiện thao tác đọc, ghi, kiểm tra tồn tại và xóa trong đúng phạm vi dữ liệu.

## 1. Vị trí của MapKeyValueAdapter trong Spring Data KeyValue

Spring Data KeyValue tách API thao tác dữ liệu khỏi cách lưu trữ cụ thể. Trong một ứng dụng dùng Map repository, các thành phần thường phối hợp theo luồng:

```text
Ứng dụng / Service
       |
       v
ProductRepository
       |
       v
KeyValueTemplate (KeyValueOperations)
       |
       v
MapKeyValueAdapter
       |
       v
Map theo keyspace và ID
```

Mỗi thành phần có một trách nhiệm riêng:

- **Entity/POJO** mô tả dữ liệu nghiệp vụ, định danh bằng `@Id` và có thể khai báo keyspace bằng `@KeySpace`.
- **Repository** cung cấp API thao tác theo kiểu miền, chẳng hạn `save`, `findById`, `findAll` và `deleteById`.
- **`KeyValueTemplate`** cung cấp API ở tầng template và phối hợp metadata, truy vấn với adapter.
- **`MapKeyValueAdapter`** hiện thực hợp đồng `KeyValueAdapter` bằng cách thao tác với cấu trúc Map trong bộ nhớ.
- **Map store** giữ các entry thực tế trong thời gian vùng lưu trữ còn tồn tại.

Repository không cần biết cấu trúc Map lồng nhau. Nó làm việc qua abstraction của Spring Data KeyValue. Nhờ vậy, ứng dụng có thể dùng cùng mô hình entity và API repository khi thay đổi sang một adapter khác, miễn là adapter mới hỗ trợ các kiểu dữ liệu và thao tác cần thiết.

Trong cấu hình Map repositories, Spring Data có thể tạo hạ tầng repository và adapter thông qua cấu hình `@EnableMapRepositories`. Khi cần kiểm soát rõ việc tạo adapter hoặc dùng một Map store được cung cấp từ ứng dụng, có thể cấu hình tầng KeyValue riêng theo API của phiên bản đang sử dụng.

## 2. Hai cấp Map: keyspace và ID

Kiểu cấu trúc thường dùng để minh họa cho store là:

```java
Map<String, Map<Object, Object>> store;
```

Hai cấp có ý nghĩa khác nhau:

| Cấp | Kiểu khóa | Giá trị | Vai trò |
|---|---|---|---|
| Map ngoài | `String` | Map bên trong | Chọn keyspace |
| Map trong | `Object` | Đối tượng miền | Chọn bản ghi bằng ID |

Ví dụ một store có hai keyspace:

```java
store.get("products").get("P-100");
store.get("customers").get("C-100");
```

Lệnh đầu tiên tìm sản phẩm có ID `P-100` trong keyspace `products`. Lệnh thứ hai tìm khách hàng có ID `C-100` trong keyspace `customers`.

Địa chỉ đầy đủ của bản ghi là cặp `(keyspace, id)`. Chỉ có ID thì chưa đủ để phân biệt dữ liệu nếu nhiều keyspace cùng chứa giá trị đó.

```text
store
├── "products"
│   └── "42" -> Product(id="42")
└── "customers"
    └── "42" -> Customer(id="42")
```

Hai entry ở trên độc lập vì nằm trong hai Map bên trong khác nhau. Nếu cả `Product` và `Customer` cùng dùng keyspace `records` và cùng ID `42`, chúng sẽ cạnh tranh cùng một entry. Trong mô hình Map, khóa của Map bên trong xác định một vị trí; một Map không thể giữ hai giá trị độc lập dưới cùng một khóa tại cùng thời điểm.

## 3. Map ngoài lưu trữ keyspace như thế nào?

Keyspace là tên vùng dữ liệu logic. Trong mô hình hai cấp, Map ngoài ánh xạ tên keyspace sang Map chứa các bản ghi của vùng đó.

Ví dụ:

```text
"products"  -> Map<ID, Product>
"customers" -> Map<ID, Customer>
"sessions"  -> Map<ID, Session>
```

Khi thao tác với một kiểu miền, Spring Data lấy keyspace từ metadata mapping, chẳng hạn annotation `@KeySpace`, hoặc từ cơ chế phân giải keyspace đang được cấu hình. Adapter nhận tên keyspace trong thao tác lưu trữ và truy cập Map tương ứng.

Không nên nhầm keyspace với tên lớp Java. Một keyspace có thể được đặt tên theo miền nghiệp vụ và có thể khác tên lớp. Ví dụ, lớp `CatalogItem` có thể dùng keyspace `products`. Đặt tên tường minh giúp tránh việc đổi tên lớp vô tình làm thay đổi vùng dữ liệu nếu ứng dụng dùng cơ chế mặc định dựa trên kiểu.

Keyspace cũng không đồng nghĩa với database, schema hoặc table vật lý. Map adapter biểu diễn keyspace bằng một Map lồng nhau; một adapter khác có thể ánh xạ cùng khái niệm đó thành collection, namespace, prefix hoặc cấu trúc riêng.

## 4. Map bên trong lưu trữ ID và đối tượng

Map bên trong ánh xạ ID sang đối tượng miền. Ví dụ keyspace `products` có thể chứa:

```text
products
├── "P-100" -> Product(id="P-100", name="Ban phim co")
├── "P-200" -> Product(id="P-200", name="Chuot khong day")
└── "P-300" -> Product(id="P-300", name="Man hinh")
```

Kiểu khóa ID được khai báo tổng quát ở mức `Object` để adapter có thể làm việc với các kiểu định danh khác nhau, ví dụ `String`, `Long` hoặc `UUID`. Trong từng repository, kiểu ID nên được khai báo cụ thể và khớp với thuộc tính `@Id` của entity:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Trong ví dụ này, ID của `Product` là `String`, nên các lời gọi repository truyền ID cùng kiểu:

```java
products.save(new Product("P-100", "KB-100", "Ban phim", "ACTIVE"));

Product product = products.findById("P-100").orElseThrow();
```

Map sử dụng quy tắc so sánh khóa của implementation cụ thể. Với các Map dựa trên `equals` và `hashCode`, hai ID là cùng khóa khi chúng được xem là bằng nhau theo các quy tắc đó. Dùng các kiểu ID bất biến như `String`, `UUID` hoặc wrapper số giúp việc tra cứu ổn định và dễ hiểu.

Nếu dùng một object tùy chỉnh làm ID, cần triển khai `equals` và `hashCode` nhất quán. Không thay đổi các trường tham gia hai phương thức này sau khi object được dùng làm khóa Map; nếu không, Map có thể không tìm thấy entry ở vị trí bucket đã lưu trước đó.

## 5. Các thao tác cơ bản được ánh xạ vào Map

Ở mức khái niệm, những thao tác của adapter tương ứng với các thao tác Map thông thường. Đoạn mã sau minh họa ý tưởng xử lý, không phải bản sao mã nguồn hay chữ ký API bắt buộc của một phiên bản Spring Data cụ thể:

```java
Map<String, Map<Object, Object>> store = new HashMap<>();

// Tạo hoặc lấy Map của keyspace.
Map<Object, Object> products = store.computeIfAbsent(
        "products",
        key -> new HashMap<>()
);

// Ghi một đối tượng theo ID.
products.put("P-100", product);

// Đọc theo ID.
Object loaded = products.get("P-100");

// Kiểm tra sự tồn tại.
boolean exists = products.containsKey("P-100");

// Xóa một đối tượng theo ID.
products.remove("P-100");
```

Có thể liên hệ các thao tác này với trách nhiệm của adapter:

| Thao tác logic | Ý nghĩa trong Map |
|---|---|
| Put/save | Lấy Map của keyspace rồi đặt giá trị tại ID |
| Get/find by ID | Lấy Map của keyspace rồi đọc giá trị tại ID |
| Contains/exists | Kiểm tra Map bên trong có khóa ID hay không |
| Delete by ID | Xóa entry có ID khỏi Map bên trong |
| Get all of keyspace | Lấy các giá trị trong Map bên trong của keyspace |
| Count keyspace | Đếm số entry của Map bên trong |
| Clear store | Xóa dữ liệu khỏi vùng lưu trữ theo phạm vi API cung cấp |

Khi ghi một giá trị vào cùng keyspace và cùng ID, Map có một entry cho khóa đó. Với ngữ nghĩa `put` thông thường, giá trị mới thay thế giá trị cũ tại cùng vị trí. Do đó, nếu hai luồng cùng ghi một ID, kết quả cuối cùng có thể phụ thuộc thứ tự các thao tác. Nếu nghiệp vụ yêu cầu từ chối ID trùng, ứng dụng cần kiểm tra và có cơ chế đồng bộ hoặc adapter hỗ trợ ghi có điều kiện.

Việc xóa một ID chỉ tác động tới Map của keyspace được chỉ định. Xóa `P-100` trong `products` không có lý do gì để xóa `P-100` trong `customers`.

## 6. Keyspace được xác định từ metadata entity

Entity có thể khai báo keyspace tường minh bằng `@KeySpace` và ID bằng `@Id`:

```java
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
```

Khi repository lưu `Product`, mapping metadata xác định keyspace `products` và lấy ID từ thuộc tính `id`. Có thể hình dung thao tác cuối cùng là ghi `Product` vào entry tương ứng trong Map của keyspace `products`.

Nếu không khai báo `@KeySpace`, Spring Data sử dụng cơ chế phân giải keyspace của mapping context hoặc resolver đang cấu hình. Tên keyspace mặc định và cách tùy biến có thể phụ thuộc phiên bản. Với dữ liệu cần giữ ổn định qua thời gian, nên khai báo rõ ràng hoặc kiểm tra resolver thực tế thay vì dựa vào giả định về tên được sinh ra.

## 7. Truy vấn và duyệt dữ liệu trong một keyspace

Map bên trong cung cấp tập các giá trị của một keyspace. Repository hoặc `KeyValueTemplate` có thể dùng tập dữ liệu này cho các thao tác tìm kiếm phù hợp. Ví dụ repository cơ bản:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Các thao tác thường dùng:

```java
products.findById("P-100");
products.findAll();
products.count();
products.existsById("P-100");
```

`findById` có thể tra cứu trực tiếp theo ID trong phạm vi keyspace của repository. `findAll` trả về các đối tượng của kiểu miền trong keyspace đó. `count` đếm các bản ghi thuộc phạm vi repository.

Với truy vấn theo thuộc tính không phải ID, adapter Map không tương đương một database có index tùy ý. Tùy cách truy vấn và query engine, hệ thống có thể phải xét các đối tượng trong keyspace để lọc kết quả. Vì vậy, chi phí truy vấn có thể tăng theo số lượng entry. Không nên giả định rằng một phương thức tìm theo `name` sẽ có độ phức tạp như tra cứu trực tiếp theo khóa Map.

Ví dụ minh họa lọc các sản phẩm đang hoạt động sau khi lấy dữ liệu:

```java
List<Product> activeProducts = StreamSupport.stream(
                products.findAll().spliterator(), false)
        .filter(product -> "ACTIVE".equals(product.getStatus()))
        .collect(Collectors.toList());
```

Đoạn code này cần các import `java.util.List`, `java.util.stream.StreamSupport` và `java.util.stream.Collectors`; nó thể hiện rõ việc duyệt tập giá trị rồi lọc ở phía ứng dụng. Với dữ liệu lớn, hãy cân nhắc adapter có chỉ mục hoặc khả năng truy vấn phù hợp hơn, thay vì dựa vào Map trong bộ nhớ như một kho dữ liệu tổng quát.

## 8. Quan hệ giữa keyspace và phạm vi duy nhất của ID

Hai keyspace khác nhau có thể chứa cùng ID:

```text
products
└── "42" -> Product

customers
└── "42" -> Customer
```

Nhưng nếu hai đối tượng cùng dùng một keyspace và cùng ID, chúng cùng định vị một entry:

```text
records
└── "42" -> một giá trị tại một thời điểm
```

Điều này quan trọng khi thiết kế nhiều kiểu miền. Nếu `Product` và `Customer` cùng được ánh xạ vào `records`, ứng dụng phải thiết kế ID không va chạm và quy tắc biểu diễn kiểu dữ liệu tương thích. Cách đơn giản hơn thường là dùng keyspace riêng cho mỗi tập dữ liệu độc lập.

Không nên xem keyspace là cơ chế phân quyền. Việc chia dữ liệu vào các Map khác nhau không thay thế xác thực, authorization hoặc cô lập tenant. Nếu ứng dụng đa tenant, mọi thao tác phải xác định tenant từ ngữ cảnh đã được xác thực và kiểm soát quyền trước khi chọn phạm vi dữ liệu.

## 9. Vòng đời của Map store

Map store tồn tại trong bộ nhớ của tiến trình. Nếu ứng dụng dùng một adapter singleton do Spring quản lý, các repository sử dụng cùng adapter có thể truy cập cùng vùng Map trong vòng đời application context đó.

Điều này có các hệ quả:

- Dữ liệu được giữ khi ứng dụng còn sống và vùng Map chưa bị xóa hoặc thay thế.
- Khởi động lại tiến trình thường làm mất dữ liệu vì Map không tự ghi xuống đĩa.
- Nhiều tiến trình hoặc nhiều instance ứng dụng thường có store riêng, không tự chia sẻ dữ liệu.
- Dữ liệu có thể tăng dần theo số entry và chiếm heap của JVM.
- Khi application context bị hủy, vùng nhớ do context sở hữu có thể được giải phóng nếu không còn tham chiếu khác.

Map adapter phù hợp cho học tập, prototype, dữ liệu tạm thời và kiểm thử các thao tác cơ bản. Nếu cần lưu dữ liệu lâu dài, phục hồi sau sự cố hoặc chia sẻ giữa nhiều instance, cần chọn hệ thống lưu trữ có độ bền và khả năng phối hợp phù hợp.

## 10. Concurrency và tính nhất quán

Map là cấu trúc dữ liệu trong bộ nhớ. Tính an toàn luồng phụ thuộc implementation Map được adapter sử dụng hoặc Map mà ứng dụng cung cấp. Một implementation concurrent có thể hỗ trợ thao tác đơn lẻ từ nhiều luồng, nhưng điều đó không tự biến một chuỗi thao tác gồm đọc, kiểm tra rồi ghi thành một transaction nguyên tử.

Ví dụ tình huống tranh chấp:

```text
Thread A: kiểm tra ID P-100 chưa tồn tại
Thread B: kiểm tra ID P-100 chưa tồn tại
Thread A: ghi Product A vào P-100
Thread B: ghi Product B vào P-100
```

Nếu cả hai luồng đều thực hiện thành công, thao tác ghi sau có thể thay thế giá trị trước trong Map thông thường. Kết quả này có thể vi phạm quy tắc nghiệp vụ nếu ID phải được tạo mới duy nhất.

Khi cần bảo đảm không ghi đè, hãy chọn một trong các hướng sau tùy adapter:

- Dùng thao tác insert-if-absent hoặc compare-and-set nếu adapter cung cấp.
- Đồng bộ hóa thao tác tạo mới theo keyspace và ID trong phạm vi phù hợp.
- Dùng kho dữ liệu có ràng buộc duy nhất và transaction nếu nghiệp vụ yêu cầu bảo đảm mạnh hơn.
- Tránh dùng Map adapter làm nguồn dữ liệu đồng thời cho nhiều instance.

Không nên mặc định adapter luôn dùng `HashMap` hoặc `ConcurrentHashMap`; hãy kiểm tra phiên bản và cấu hình thực tế. Nếu constructor cho phép truyền Map tùy chỉnh, trách nhiệm chọn cấu trúc phù hợp với concurrency cũng thuộc về ứng dụng.

## 11. Tham chiếu đối tượng và thay đổi dữ liệu

Map có thể lưu trực tiếp tham chiếu tới object. Khi đó, nếu ứng dụng giữ cùng tham chiếu và sửa đối tượng sau khi lưu, nội dung quan sát được qua Map có thể thay đổi mà không có một lời gọi `save` mới. Hành vi cụ thể cần được xác nhận với phiên bản adapter và mapping đang dùng, nhưng không nên giả định Map adapter tự tuần tự hóa hoặc tạo bản sao sâu cho mọi object.

Ví dụ minh họa vấn đề tham chiếu:

```java
Product product = new Product("P-100", "Ban phim");
products.save(product);

// Nếu adapter giữ cùng object reference, thay đổi này có thể
// được quan sát qua lần đọc tiếp theo mà không gọi save lại.
product.setName("Ban phim co");
```

Với mô hình mutable, hãy xác định ranh giới nơi dữ liệu được cập nhật và tránh chia sẻ tham chiếu không kiểm soát. Có thể dùng immutable object, tạo bản sao hoặc chỉ cho phép thay đổi qua service quản lý nghiệp vụ.

Map adapter không tự tạo bản snapshot lịch sử của mỗi lần cập nhật. Nếu cần audit, version history hoặc khả năng khôi phục trạng thái cũ, ứng dụng phải bổ sung cơ chế tương ứng hoặc chọn kho lưu trữ hỗ trợ các yêu cầu đó.

## 12. Quản lý bộ nhớ và dọn dữ liệu

Mỗi entry trong Map chiếm bộ nhớ cho khóa, giá trị và cấu trúc quản lý nội bộ. Khi số lượng bản ghi tăng, heap sử dụng cũng tăng. Vì Map không tự đẩy dữ liệu ra đĩa, một lượng dữ liệu lớn có thể gây áp lực bộ nhớ và làm tăng thời gian garbage collection.

Một số cách quản lý:

1. Chỉ lưu dữ liệu cần thiết trong Map adapter.
2. Xóa entry khi dữ liệu hết vòng đời nghiệp vụ.
3. Dùng TTL hoặc cơ chế dọn định kỳ ở tầng ứng dụng nếu dữ liệu có hạn sử dụng; Map adapter cơ bản không nên được mặc định là tự hết hạn entry.
4. Theo dõi số lượng entry và mức sử dụng heap trong môi trường chạy.
5. Chuyển sang adapter có khả năng lưu trữ và quản lý dung lượng phù hợp nếu tập dữ liệu vượt quá giới hạn bộ nhớ của tiến trình.

Phạm vi của thao tác dọn dữ liệu cần rõ ràng. Xóa một ID trong một keyspace khác với xóa toàn bộ keyspace hoặc xóa toàn bộ store. Chỉ dùng thao tác xóa toàn cục trong ngữ cảnh đã xác định rõ, chẳng hạn khởi tạo dữ liệu kiểm thử.

## 13. Cấu hình Map repositories trong ứng dụng

Một ứng dụng Spring Boot có thể bật Map repositories bằng annotation cấu hình:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Repository trong package được chỉ định sẽ được Spring Data phát hiện. Ví dụ:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Với entity:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }
}
```

Spring Data sử dụng metadata để xác định keyspace và ID. Ứng dụng gọi repository mà không cần thao tác trực tiếp với Map lồng nhau. Đây là lợi ích của abstraction: code nghiệp vụ không phải tự quản lý `computeIfAbsent`, `put` hoặc `get` trên từng Map.

Tên package, dependency và cấu hình cụ thể có thể thay đổi theo phiên bản Spring Data. Hãy dùng bộ dependency tương thích với Spring Boot của dự án và kiểm tra API của phiên bản đang cài đặt.

## 14. Kiểm thử cấu trúc keyspace và ID

Kiểm thử repository nên xác nhận hai thuộc tính quan trọng: cùng ID ở hai keyspace có thể tồn tại độc lập; cùng keyspace và cùng ID chỉ đại diện một vị trí lưu trữ.

Ví dụ với hai repository:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    products.save(new Product("42", "Ban phim"));
    customers.save(new Customer("42", "An"));

    assertThat(products.findById("42"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Ban phim");

    assertThat(customers.findById("42"))
            .get()
            .extracting(Customer::getName)
            .isEqualTo("An");
}
```

Ví dụ giả định `Product` và `Customer` có keyspace khác nhau, hai repository đã được cấu hình và test context sử dụng cùng hạ tầng Map repository. Cần dọn dữ liệu trước mỗi bài test nếu context được tái sử dụng.

Các tình huống nên kiểm thử:

| Tình huống | Điều cần xác nhận |
|---|---|
| Cùng ID, khác keyspace | Hai entity được lưu và đọc độc lập |
| Khác ID, cùng keyspace | Cả hai entry cùng tồn tại |
| Cùng ID, cùng keyspace | Hành vi ghi trùng đúng với chính sách của adapter và ứng dụng |
| Xóa một ID | Chỉ entry trong keyspace mục tiêu bị xóa |
| Keyspace không có entry | Đọc danh sách và đếm trả kết quả phù hợp |
| Dữ liệu sau khi restart | Xác nhận giới hạn không bền vững của Map store |
| Ghi đồng thời | Xác nhận chính sách xung đột và đồng bộ của ứng dụng |
| Object mutable sau khi lưu | Xác nhận adapter giữ tham chiếu hay tạo bản sao |

Đừng chỉ kiểm tra số lượng tổng. Hãy đọc lại từng keyspace và ID để phát hiện trường hợp một kiểu miền vô tình ghi vào vùng dữ liệu của kiểu khác.

## 15. Những điều không nên giả định về MapKeyValueAdapter

Map adapter có cấu trúc đơn giản, nhưng vẫn có những khác biệt giữa phiên bản và cấu hình. Trước khi dựa vào một hành vi cụ thể, hãy kiểm tra API và implementation đang dùng.

- Không giả định tên keyspace mặc định nếu entity không khai báo `@KeySpace`.
- Không giả định Map bên trong có thứ tự ổn định khi duyệt.
- Không giả định mọi thao tác ghép nhiều bước đều nguyên tử.
- Không giả định Map store được chia sẻ giữa nhiều tiến trình.
- Không giả định dữ liệu được tuần tự hóa hoặc sao chép sâu.
- Không giả định entry tự hết hạn theo TTL.
- Không giả định Map adapter cung cấp transaction, durability hoặc backup.
- Không giả định truy vấn theo thuộc tính có index như trong database.

Map adapter là một cách hiện thực hóa KeyValue trong bộ nhớ. Những bảo đảm về lưu trữ, đồng bộ và truy vấn cần được đánh giá theo adapter cụ thể thay vì suy ra chỉ từ API repository.

## 16. Bài tập tự kiểm tra

1. Vì sao `Map<String, Map<Object, Object>>` cần hai cấp thay vì chỉ một `Map<Object, Object>`?
2. Nếu `products` và `customers` cùng có ID `42`, vì sao hai entry vẫn độc lập?
3. Điều gì xảy ra nếu hai entity cùng keyspace và cùng ID được ghi liên tiếp?
4. Vì sao một object ID mutable có thể gây lỗi tra cứu khi được dùng làm khóa Map?
5. Tại sao truy vấn theo thuộc tính không nhất thiết có hiệu năng như `findById`?
6. Map adapter có bảo đảm dữ liệu tồn tại sau khi JVM khởi động lại không? Giải thích.
7. Vì sao `ConcurrentMap` cũng không tự làm cho chuỗi `exists` rồi `put` thành một thao tác nguyên tử?
8. Khi nào nên chuyển từ Map adapter sang một adapter có lưu trữ bền vững?

**Gợi ý:** Hãy mô phỏng một thao tác bằng cách xác định Map ngoài, Map bên trong, khóa được dùng ở mỗi cấp và entry bị tác động. Cách lần theo hai cấp Map sẽ giúp giải thích chính xác phạm vi của từng thao tác.
