# Không gian khóa và phạm vi duy nhất của định danh

Trong một kho dữ liệu dạng khóa–giá trị, một bản ghi thường được tìm bằng một khóa. Tuy nhiên, khi ứng dụng lưu nhiều loại đối tượng, chỉ nói “bản ghi có khóa `42`” vẫn chưa đủ để xác định bản ghi nào. Khóa `42` thuộc nhóm dữ liệu nào? Nó là sản phẩm, khách hàng hay phiên làm việc? Spring Data KeyValue giải quyết phần phân vùng logic này bằng khái niệm **keyspace** (không gian khóa).

Khi thiết kế mô hình, hãy xem định danh của một bản ghi là cặp **(keyspace, id)**. `id` xác định một bản ghi bên trong keyspace; keyspace xác định phạm vi mà `id` có ý nghĩa. Vì vậy, hai đối tượng có thể dùng cùng giá trị `id` nếu chúng thuộc hai keyspace khác nhau. Ngược lại, hai đối tượng cùng keyspace phải có định danh khác nhau nếu chúng cần tồn tại độc lập.

## 1. Keyspace là gì?

Keyspace là tên của một vùng lưu trữ logic chứa các bản ghi có cùng ngữ nghĩa hoặc cùng loại. Có thể hình dung kho dữ liệu gồm nhiều nhóm, mỗi nhóm ánh xạ một định danh tới một đối tượng:

```text
Kho KeyValue
├── products
│   ├── "42" -> Product(id="42", name="Bàn phím")
│   └── "43" -> Product(id="43", name="Chuột")
└── customers
    ├── "42" -> Customer(id="42", name="An")
    └── "51" -> Customer(id="51", name="Bình")
```

Ở ví dụ này, `products` và `customers` là hai keyspace. Cả hai đều có thể chứa khóa `42`, bởi vì hai khóa đó nằm trong hai phạm vi khác nhau. Khi đọc dữ liệu, ứng dụng phải xác định đúng cả keyspace lẫn định danh.

Keyspace là khái niệm logic của tầng KeyValue. Tùy adapter, nó có thể được triển khai bằng một map lồng nhau, một collection, một tiền tố trong tên khóa hoặc một cấu trúc lưu trữ tương đương. Không nên mặc định rằng keyspace luôn là schema, database hay bảng vật lý. Adapter quyết định cách ánh xạ khái niệm này xuống hệ thống lưu trữ cụ thể.

Trong Spring Data KeyValue, `KeyValueTemplate` và repository làm việc với metadata của kiểu miền để xác định vùng dữ liệu cần truy cập. `KeyValueAdapter` đảm nhiệm các thao tác ở tầng lưu trữ. Với adapter dựa trên Map, mỗi keyspace có thể được hình dung như một map riêng, trong đó khóa là định danh và giá trị là đối tượng được lưu.

## 2. Định danh duy nhất trong phạm vi nào?

Định danh không nhất thiết phải duy nhất trên toàn bộ kho KeyValue. Điều quan trọng là nó duy nhất trong keyspace mà bản ghi thuộc về.

Giả sử hệ thống có hai kiểu miền:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
}
```

`@Id` đánh dấu thuộc tính dùng làm định danh của đối tượng. `@KeySpace` khai báo tên keyspace cho kiểu miền. Hai lớp có thể cùng có `id = "42"` mà không xung đột, vì một đối tượng thuộc `products`, đối tượng còn lại thuộc `customers`.

Có thể mô tả phạm vi định danh bằng bảng sau:

| Keyspace | ID | Đối tượng | Ý nghĩa |
|---|---|---|---|
| `products` | `42` | `Product` | Sản phẩm có mã 42 |
| `customers` | `42` | `Customer` | Khách hàng có mã 42 |
| `products` | `43` | `Product` | Sản phẩm có mã 43 |

Hai hàng đầu là hai bản ghi khác nhau. Nếu một đối tượng khác cũng được ghi vào `products` với ID `42`, nó sẽ tranh cùng một vị trí định danh trong keyspace đó. Adapter và thao tác ghi sẽ quyết định cách xử lý trường hợp ghi trùng, chẳng hạn cập nhật giá trị hiện có hoặc từ chối thao tác. Thiết kế ứng dụng nên bảo đảm tính duy nhất trước khi ghi, thay vì dựa vào hành vi tình cờ của adapter.

Mô hình này có ba hệ quả thực tế:

1. **Cùng ID, khác keyspace:** có thể là hai bản ghi độc lập.
2. **Khác ID, cùng keyspace:** là hai vị trí bản ghi khác nhau.
3. **Cùng ID, cùng keyspace:** cùng chỉ tới một vị trí định danh; không thể coi chúng là hai bản ghi độc lập trong cùng phạm vi.

Vì thế, phát biểu “ID phải duy nhất” cần được hiểu đầy đủ là “ID phải duy nhất trong keyspace tương ứng”.

## 3. Khai báo keyspace trong mô hình miền

Spring Data cung cấp annotation `@KeySpace` trong gói `org.springframework.data.keyvalue.annotation` để gắn tên keyspace với một kiểu miền. Annotation `@Id` thuộc hệ thống mapping chung của Spring Data, nằm trong gói `org.springframework.data.annotation`.

Ví dụ khai báo hai kiểu miền:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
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

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("crm-customers")
public class Customer {

    @Id
    private String id;

    private String fullName;

    protected Customer() {
    }

    public Customer(String id, String fullName) {
        this.id = id;
        this.fullName = fullName;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

Tên keyspace nên ổn định và phản ánh mục đích lưu trữ. Ví dụ `catalog-products` dễ hiểu hơn một tên phụ thuộc vào màn hình giao diện hoặc tên biến trong code. Khi nhiều nhóm cùng sử dụng một kho, có thể thêm tiền tố theo bounded context như `catalog-`, `crm-` hoặc `session-` để giảm nguy cơ đặt trùng tên.

Nếu kiểu miền không khai báo `@KeySpace`, keyspace được xác định theo cơ chế phân giải keyspace của cấu hình mapping đang sử dụng. Cơ chế mặc định và khả năng tùy biến có thể phụ thuộc phiên bản Spring Data và cấu hình adapter. Khi keyspace là một phần quan trọng của hợp đồng dữ liệu, hãy khai báo rõ ràng hoặc kiểm tra `KeySpaceResolver` đang được cấu hình; không nên tự giả định tên vật lý mà framework sẽ tạo ra.

`@KeySpace` gắn keyspace với kiểu miền. Nó không tự tạo một keyspace riêng cho từng đối tượng, cũng không biến một thuộc tính bất kỳ thành phạm vi tenant. Nếu cần phân vùng theo tenant hoặc theo từng bản ghi, ứng dụng phải thiết kế chiến lược định danh và phân vùng tương ứng.

## 4. Keyspace được dùng khi thao tác với repository

Repository của Spring Data KeyValue làm việc với một kiểu miền và kiểu định danh cụ thể. Ví dụ:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Khi repository lưu hoặc tìm một đối tượng, metadata của kiểu miền giúp Spring Data xác định keyspace; thuộc tính `@Id` cung cấp định danh. Do đó, hai repository có thể xử lý cùng chuỗi ID mà vẫn truy cập hai vùng dữ liệu khác nhau:

```java
productRepository.save(new Product("42", "Bàn phím"));
customerRepository.save(new Customer("42", "An"));

Product product = productRepository.findById("42").orElseThrow();
Customer customer = customerRepository.findById("42").orElseThrow();
```

Ví dụ giả định hai repository đã được cấu hình và đưa vào ứng dụng. Lời gọi `findById("42")` ở repository sản phẩm tìm trong phạm vi của `Product`; lời gọi tương tự ở repository khách hàng tìm trong phạm vi của `Customer`. Kiểu miền và mapping metadata là một phần của ngữ cảnh truy cập, không chỉ riêng chuỗi ID.

Điều này cũng giải thích vì sao không nên xem `findById(id)` là một phép tìm kiếm toàn cục trên mọi kiểu dữ liệu. Phương thức thuộc một repository cụ thể nên phạm vi tìm kiếm của nó gắn với kiểu miền mà repository quản lý.

## 5. Keyspace trong adapter dựa trên Map

Adapter dựa trên Map giúp quan sát rõ mối quan hệ giữa keyspace và ID. Có thể hình dung cấu trúc nội bộ ở mức khái niệm như sau:

```java
Map<String, Map<Object, Object>> store;
```

Map bên ngoài được tra cứu bằng tên keyspace. Map bên trong được tra cứu bằng ID. Đây là mô hình minh họa cho cách tổ chức dữ liệu; không nên phụ thuộc vào cấu trúc triển khai nội bộ cụ thể của một phiên bản adapter.

```text
store
  ├── "catalog-products"
  │     ├── "42" -> Product
  │     └── "43" -> Product
  └── "crm-customers"
        └── "42" -> Customer
```

Khi truy cập sản phẩm `42`, tầng lưu trữ cần cả hai thông tin `catalog-products` và `42`. Nếu chỉ đưa ID `42` mà không xác định keyspace, hệ thống không có đủ ngữ cảnh để biết cần lấy sản phẩm hay khách hàng.

Adapter là thành phần hiện thực hóa hợp đồng lưu trữ. Các adapter khác nhau có thể tổ chức keyspace khác nhau và có quy tắc khác nhau về so sánh khóa, ghi đè, xóa hoặc lưu trữ bền vững. Vì vậy, nên giữ logic nghiệp vụ ở mức keyspace và ID do mapping cung cấp, đồng thời kiểm tra hành vi cụ thể của adapter được chọn.

Với Map adapter trong bộ nhớ, dữ liệu thường chỉ tồn tại trong vòng đời của tiến trình hoặc đối tượng adapter. Keyspace giúp chia nhóm dữ liệu trong bộ nhớ; nó không tự cung cấp sao lưu, đồng bộ giữa nhiều instance hay độ bền sau khi ứng dụng khởi động lại.

## 6. Chọn phạm vi keyspace phù hợp

Một keyspace tốt giúp người đọc nhận ra loại dữ liệu được lưu và giới hạn nơi một ID có ý nghĩa. Khi thiết kế, có thể áp dụng các nguyên tắc sau:

- **Nhóm theo ngữ nghĩa lưu trữ:** sản phẩm, khách hàng, phiên làm việc và tác vụ nền thường nên có các keyspace riêng nếu chúng là các tập bản ghi độc lập.
- **Đặt tên ổn định:** tên keyspace là một phần của cách dữ liệu được định vị. Tránh tên gắn với màn hình, ngôn ngữ hiển thị hoặc chi tiết triển khai dễ thay đổi.
- **Giữ quy ước nhất quán:** thống nhất cách viết chữ thường, dấu phân cách và tiền tố giữa các nhóm.
- **Chọn ID ổn định:** ID không nên thay đổi trong thời gian bản ghi tồn tại. Với Map, khóa còn chịu ảnh hưởng của quy tắc `equals` và `hashCode` của đối tượng được dùng làm khóa; kiểu ID bất biến như `String`, `UUID` hoặc kiểu số thường dễ kiểm soát hơn các đối tượng mutable.
- **Xác định chính sách ghi trùng:** quyết định rõ thao tác ghi trùng ID sẽ cập nhật, từ chối hay được xử lý theo quy tắc nào của adapter. Không để hai luồng nghiệp vụ vô tình ghi vào cùng một vị trí.
- **Tránh dùng keyspace như cơ chế phân quyền:** tên keyspace chỉ tổ chức dữ liệu. Nó không thay thế xác thực, kiểm tra quyền truy cập hoặc cô lập dữ liệu giữa các khách hàng.

Không có một số lượng keyspace tối ưu cho mọi ứng dụng. Nếu mỗi loại miền độc lập có một keyspace riêng, phạm vi ID thường dễ hiểu. Nếu nhiều kiểu miền được cố ý lưu chung một keyspace, ứng dụng cần bảo đảm ID không va chạm và có quy tắc phân biệt kiểu dữ liệu rõ ràng. Quyết định này nên xuất phát từ cách truy cập và vòng đời dữ liệu, không chỉ từ số lượng lớp Java.

## 7. Các lỗi thiết kế thường gặp

### Dùng một keyspace chung cho các loại dữ liệu không liên quan

Giả sử cả `Product` và `Customer` đều được ánh xạ vào keyspace `records`, đồng thời cả hai đều có ID `42`. Khi đó, hai đối tượng cùng tranh một vị trí. Tùy adapter và thao tác ghi, một bản ghi có thể thay thế hoặc làm mất khả năng truy cập bản ghi kia.

Hãy tách keyspace theo loại dữ liệu, hoặc thiết kế ID có tiền tố phân biệt nếu việc dùng chung keyspace là chủ ý. Ví dụ `product:42` và `customer:42` là hai ID khác nhau trong cùng một keyspace.

### Nghĩ rằng ID tự động duy nhất trên toàn hệ thống

Một ID do hệ thống bán hàng cấp có thể trùng với ID do hệ thống CRM cấp. Nếu hai nguồn dữ liệu cùng ghi vào một keyspace, ứng dụng cần tạo không gian ID chung hoặc thêm namespace nguồn vào ID. Việc hai hệ thống độc lập đều dùng UUID làm ID cũng không loại bỏ nhu cầu xác định keyspace; nó chỉ làm xác suất va chạm ID thấp hơn.

### Đổi tên keyspace mà không chuyển dữ liệu

Đổi `products` thành `catalog-products` làm thay đổi vị trí logic mà mapping dùng để truy cập bản ghi. Dữ liệu đã ghi ở keyspace cũ không tự động chuyển sang keyspace mới. Nếu ứng dụng cần đổi tên, hãy lập kế hoạch đọc dữ liệu cũ, ghi sang vùng mới, xác minh số lượng và nội dung, rồi mới chuyển luồng đọc/ghi.

### Dùng keyspace như phân vùng tenant nhưng không kiểm soát ngữ cảnh

Một tên keyspace cố định trên lớp miền không tự thay đổi theo người dùng đăng nhập. Nếu ứng dụng đa tenant, cần xác định tenant được đưa vào keyspace, ID hay một lớp phân vùng khác; đồng thời bảo đảm mọi thao tác đọc, ghi và xóa đều lấy tenant từ ngữ cảnh đã được xác thực. Không lấy tên tenant tùy ý từ request rồi ghép thành keyspace mà không kiểm tra quyền.

### Dùng ID mutable làm khóa Map

Nếu một đối tượng được dùng trực tiếp làm khóa Map và các trường tham gia `equals`/`hashCode` thay đổi sau khi lưu, thao tác tìm hoặc xóa có thể không còn định vị được phần tử như mong đợi. Dùng ID bất biến giúp hành vi tra cứu ổn định hơn.

## 8. Thay đổi keyspace và di chuyển dữ liệu

Keyspace là một phần của địa chỉ bản ghi. Có thể xem địa chỉ logic là:

```text
address = (keyspace, id)
```

Thay đổi một trong hai thành phần đều có thể khiến ứng dụng truy cập một vị trí khác. Khi đổi tên keyspace hoặc chuyển một kiểu miền sang keyspace mới, hãy coi đó là một thay đổi dữ liệu cần migration.

Một quy trình chuyển đổi có kiểm soát thường gồm các bước:

1. Xác định keyspace cũ, keyspace mới và quy tắc giữ nguyên ID.
2. Đọc các bản ghi từ keyspace cũ bằng adapter hoặc API phù hợp.
3. Ghi bản ghi vào keyspace mới, kiểm tra chính sách khi ID đã tồn tại.
4. Đối chiếu số lượng, ID và các trường quan trọng giữa hai vùng.
5. Chuyển luồng đọc/ghi sang keyspace mới sau khi xác minh.
6. Chỉ xóa dữ liệu cũ khi đã có kế hoạch khôi phục và không còn luồng ứng dụng phụ thuộc vào nó.

Với kho Map trong bộ nhớ, cần nhớ rằng dữ liệu có thể mất khi tiến trình dừng. Một quy trình migration chỉ dựa vào dữ liệu đang nằm trong RAM không thay thế được cơ chế lưu trữ bền vững. Nếu dữ liệu cần được giữ qua lần khởi động, hãy chọn adapter hoặc hệ thống lưu trữ có bảo đảm độ bền phù hợp.

## 9. Kiểm thử phạm vi định danh

Kiểm thử nên chứng minh rằng ứng dụng định vị bản ghi bằng đúng cặp keyspace và ID. Với adapter Map, có thể viết kiểm thử tích hợp ở tầng repository để xác nhận các trường hợp quan trọng:

| Tình huống | Kết quả mong đợi |
|---|---|
| Lưu `Product` ID `42`, lưu `Customer` ID `42` | Hai repository đọc lại đúng hai đối tượng độc lập |
| Lưu hai `Product` có cùng ID `42` | Hành vi trùng ID đúng với chính sách đã chọn và được kiểm thử rõ ràng |
| Tìm `Product` ID không tồn tại | Không trả về bản ghi thuộc keyspace khác chỉ vì trùng ID |
| Đổi tên keyspace trong mapping | Kiểm thử phát hiện dữ liệu cũ không tự xuất hiện ở keyspace mới |
| Xóa bản ghi trong một keyspace | Không làm mất bản ghi cùng ID ở keyspace khác |

Ví dụ dưới đây mô tả ý tưởng kiểm thử repository; cách khởi tạo adapter và repository cụ thể phụ thuộc cấu hình của ứng dụng:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    productRepository.save(new Product("42", "Bàn phím"));
    customerRepository.save(new Customer("42", "An"));

    assertThat(productRepository.findById("42"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Bàn phím");

    assertThat(customerRepository.findById("42"))
            .get()
            .extracting(Customer::getFullName)
            .isEqualTo("An");
}
```

Ngoài kiểm thử repository, hãy kiểm tra mapping metadata hoặc resolver nếu ứng dụng tùy biến cách xác định keyspace. Một bài kiểm thử chỉ xác nhận `findById` trả về đúng đối tượng trong trường hợp đơn giản có thể bỏ sót lỗi khi hai kiểu miền vô tình dùng chung keyspace.

## 10. Phân biệt keyspace với các khái niệm gần giống

| Khái niệm | Vai trò | Quan hệ với keyspace |
|---|---|---|
| `@Id` | Đánh dấu thuộc tính định danh của đối tượng | Cung cấp thành phần ID bên trong keyspace |
| `@KeySpace` | Khai báo vùng dữ liệu logic cho kiểu miền | Xác định phạm vi tra cứu ID |
| Repository | Cung cấp API thao tác theo kiểu miền | Dùng mapping của kiểu miền để xác định vùng dữ liệu |
| `KeyValueTemplate` | Cung cấp API thao tác KeyValue ở mức template | Phối hợp metadata và adapter để thực hiện thao tác |
| `KeyValueAdapter` | Kết nối mô hình KeyValue với cách lưu trữ cụ thể | Hiện thực hóa việc lưu và truy xuất theo keyspace, ID |
| Database/schema/table | Cấu trúc vật lý hoặc logic của một hệ quản trị cụ thể | Có thể là cách adapter ánh xạ keyspace, nhưng không đồng nghĩa với keyspace |

Sự phân biệt này giúp tránh nhầm lẫn giữa định danh của đối tượng và vị trí lưu trữ của đối tượng. `@Id` trả lời “bản ghi nào trong phạm vi hiện tại?”, còn keyspace trả lời “phạm vi nào đang được truy cập?”.

## 11. Bài tập tự kiểm tra

1. Hai lớp `Order` và `Invoice` đều có `@Id String id`. Trong trường hợp nào chúng có thể cùng dùng ID `100` mà không xung đột?
2. Nếu hai kiểu miền được ánh xạ vào cùng keyspace và cùng ID, vì sao ứng dụng không nên mặc định rằng chúng là hai bản ghi độc lập?
3. Khi đổi tên keyspace, vì sao việc đổi annotation chưa đủ để chuyển dữ liệu đã lưu?
4. Với Map adapter, vì sao ID bất biến thường an toàn hơn một đối tượng mutable được dùng làm khóa?
5. Keyspace có thể thay thế kiểm tra quyền truy cập dữ liệu đa tenant hay không? Hãy giải thích.

**Gợi ý:** Hãy trả lời bằng cách xác định cặp `(keyspace, id)` cho từng bản ghi, sau đó xét adapter đang dùng để hiểu cách cặp đó được ánh xạ vào kho lưu trữ.
