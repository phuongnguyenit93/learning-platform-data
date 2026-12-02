# Đọc toàn bộ đối tượng theo kiểu bằng findAll

Trong module **SPRING_DATA_KEY_VALUE**, `KeyValueTemplate` cung cấp API thao tác trực tiếp trên kho key-value, còn repository cung cấp cách truy cập theo kiểu entity. Khi cần đọc tất cả đối tượng thuộc một kiểu, có thể dùng `findAll` trên template hoặc repository. Thao tác này hữu ích khi cần hiển thị danh sách, xử lý batch nhỏ hoặc kiểm tra dữ liệu trong một keyspace.

`findAll` đọc toàn bộ đối tượng thuộc kiểu được chỉ định trong phạm vi kho lưu trữ mà template hoặc repository đang sử dụng. Kết quả thường được trả dưới dạng `Iterable`, vì vậy ứng dụng nên duyệt tuần tự và tránh mặc định rằng dữ liệu đã được nạp thành một `List` hay được sắp xếp theo thứ tự nghiệp vụ.

## 1. `findAll` đọc những dữ liệu nào?

Mỗi entity trong Spring Data KeyValue được ánh xạ vào một keyspace và có ID riêng. Khi gọi `findAll` với một kiểu entity, Spring Data dùng metadata của kiểu đó để xác định phạm vi dữ liệu cần đọc.

Ví dụ, một ứng dụng lưu khách hàng và sản phẩm trong cùng một adapter:

```text
KeyValue store
├── keyspace "customers"
│   ├── "cus-1001" -> Customer
│   └── "cus-1002" -> Customer
└── keyspace "products"
    ├── "prd-001" -> Product
    └── "prd-002" -> Product
```

Lời gọi `findAll(Customer.class)` đọc các đối tượng `Customer` trong keyspace tương ứng. Nó không có nghĩa là đọc mọi loại entity trong adapter. Muốn đọc sản phẩm, truyền `Product.class` hoặc gọi repository của Product.

## 2. Đọc toàn bộ đối tượng bằng KeyValueTemplate

Có thể dùng `KeyValueTemplate` trực tiếp khi service cần thao tác ở mức template. Ví dụ cấu hình template với Map adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Giả sử entity được khai báo với keyspace và ID:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    // Constructor, getter và setter
}
```

Service có thể gọi `findAll` theo kiểu:

```java
@Service
public class CustomerCatalogService {

    private final KeyValueTemplate keyValueTemplate;

    public CustomerCatalogService(KeyValueTemplate keyValueTemplate) {
        this.keyValueTemplate = keyValueTemplate;
    }

    public Iterable<Customer> findAllCustomers() {
        return keyValueTemplate.findAll(Customer.class);
    }
}
```

Tham số `Customer.class` cung cấp kiểu đích để mapping context xác định metadata entity và keyspace. Template thực hiện đọc thông qua adapter đã được cấu hình. Nếu template đang dùng adapter Map, kết quả được lấy từ dữ liệu đang nằm trong Map của adapter đó.

## 3. Đọc toàn bộ đối tượng bằng Repository

Nếu ứng dụng đã có repository, có thể dùng phương thức `findAll()` kế thừa từ Spring Data repository:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Service sử dụng repository:

```java
@Service
public class CustomerService {

    private final CustomerRepository customerRepository;

    public CustomerService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public Iterable<Customer> findAllCustomers() {
        return customerRepository.findAll();
    }
}
```

Hai cách gọi có mục đích tương tự nhưng ở hai lớp API khác nhau:

| Cách gọi | Phạm vi | Khi phù hợp |
|---|---|---|
| `keyValueTemplate.findAll(Customer.class)` | Template và kiểu entity được truyền vào | Service cần thao tác trực tiếp với KeyValueTemplate |
| `customerRepository.findAll()` | Repository đã gắn với kiểu `Customer` | Mã nghiệp vụ muốn dùng repository theo entity |

Khi ứng dụng đã tổ chức nghiệp vụ qua repository, `findAll()` thường giúp mã gọi đơn giản hơn vì kiểu entity đã được xác định trong khai báo repository.

## 4. Kiểu kết quả và cách duyệt

`findAll` trả về `Iterable<T>` trong API KeyValueTemplate và các repository cơ bản. `Iterable` cho phép duyệt kết quả mà không buộc API phải tiết lộ cấu trúc collection nội bộ.

```java
Iterable<Customer> customers =
        keyValueTemplate.findAll(Customer.class);

for (Customer customer : customers) {
    System.out.println(customer.getId() + " - " + customer.getName());
}
```

Có thể dùng `forEach` khi chỉ cần xử lý từng phần tử:

```java
customers.forEach(customer ->
        log.info("Customer {}", customer.getId())
);
```

Không nên ép kết quả thành `List` nếu không cần truy cập theo chỉ số hoặc xử lý lại nhiều lần. Nếu cần một danh sách độc lập để sắp xếp hoặc phân trang trong bộ nhớ, có thể sao chép kết quả một cách tường minh:

```java
List<Customer> customerList = new ArrayList<>();
customers.forEach(customerList::add);

customerList.sort(Comparator.comparing(Customer::getName));
```

Việc sao chép sẽ tạo thêm collection và giữ các phần tử trong bộ nhớ. Với tập dữ liệu lớn, thao tác này làm tăng chi phí bộ nhớ và thời gian xử lý.

## 5. Xử lý trường hợp không có dữ liệu

Nếu keyspace chưa có bản ghi phù hợp, `findAll` trả về một `Iterable` rỗng. Ứng dụng có thể duyệt kết quả mà không cần xử lý trường hợp `null` như một danh sách kết quả vắng mặt.

```java
Iterable<Customer> customers =
        customerRepository.findAll();

if (!customers.iterator().hasNext()) {
    log.info("Chưa có khách hàng nào được lưu");
}
```

Nếu cần duyệt nhiều lần, không nên giả định mọi `Iterable` đều là collection có thể lặp lại an toàn hoặc có thể tạo iterator nhiều lần với cùng một snapshot. Có thể chuyển sang `List` một lần nếu kích thước dữ liệu nhỏ và cần tái sử dụng kết quả.

Không nên dùng `null` để biểu thị kết quả rỗng. Hãy tuân theo hợp đồng API và kiểm tra phần tử bằng iterator hoặc chuyển thành collection khi có nhu cầu cụ thể.

## 6. `findAll` và phạm vi Keyspace

`findAll(Customer.class)` đọc theo metadata của `Customer`, bao gồm keyspace được khai báo bằng `@KeySpace` hoặc được xác định theo chiến lược mapping mặc định. Ví dụ:

```java
@KeySpace("customers")
public class Customer {
    @Id
    private String id;
    private String name;
}

@KeySpace("products")
public class Product {
    @Id
    private String id;
    private String name;
}
```

```java
Iterable<Customer> customers =
        keyValueTemplate.findAll(Customer.class);

Iterable<Product> products =
        keyValueTemplate.findAll(Product.class);
```

Hai lời gọi đọc hai nhóm entity riêng. Cùng một adapter có thể chứa nhiều keyspace; `findAll` không tự hợp nhất các kiểu entity khác nhau thành một danh sách chung.

Nếu có nhiều `KeyValueTemplate` dùng các adapter riêng, mỗi template chỉ đọc dữ liệu từ adapter mà nó tham chiếu. Cùng gọi `findAll(Customer.class)` trên hai template không có nghĩa là đọc cùng một tập dữ liệu. Khi kết quả không như mong đợi, hãy kiểm tra cả tên keyspace và adapter của template/repository.

## 7. `findAll` không đồng nghĩa với truy vấn có lọc

`findAll` lấy toàn bộ đối tượng của kiểu được yêu cầu. Nó không nhận điều kiện nghiệp vụ như trạng thái, khoảng ngày hoặc tenant. Nếu chỉ cần một phần dữ liệu, nên dùng API truy vấn mà adapter hỗ trợ hoặc lọc tại tầng ứng dụng khi tập dữ liệu nhỏ và việc duyệt toàn bộ là chấp nhận được.

Ví dụ lọc sau khi đọc:

```java
List<Customer> activeCustomers = new ArrayList<>();

for (Customer customer : customerRepository.findAll()) {
    if (customer.isActive()) {
        activeCustomers.add(customer);
    }
}
```

Cách này đơn giản nhưng phải duyệt toàn bộ khách hàng. Khi số lượng bản ghi lớn, hãy đánh giá query method, `KeyValueQuery` hoặc khả năng truy vấn riêng của adapter để đưa điều kiện xuống tầng lưu trữ nếu được hỗ trợ.

Đối với dữ liệu nhiều tenant, tuyệt đối không dựa vào `findAll()` rồi trả toàn bộ kết quả cho người dùng trước khi lọc quyền. Phải áp dụng phạm vi tenant và kiểm tra quyền truy cập ở tầng dịch vụ hoặc dùng truy vấn có điều kiện phù hợp với backend. Keyspace không phải cơ chế phân quyền.

## 8. Chi phí hiệu năng và bộ nhớ

Đọc toàn bộ dữ liệu thường có chi phí tăng theo số lượng phần tử. Với Map adapter, thao tác này cần duyệt các giá trị trong keyspace của entity. Vì vậy, nếu keyspace chứa hàng trăm nghìn hoặc hàng triệu bản ghi, `findAll` có thể tiêu tốn đáng kể thời gian và bộ nhớ.

Các điểm cần xem xét:

1. **Số lượng bản ghi:** ước lượng số entity lớn nhất có thể nằm trong keyspace.
2. **Kích thước entity:** object có nhiều field, collection lồng nhau hoặc dữ liệu nhị phân có thể làm tăng chi phí.
3. **Cách tiêu thụ kết quả:** duyệt từng phần tử thường tiết kiệm hơn sao chép toàn bộ sang List.
4. **Tần suất gọi:** tránh gọi `findAll` lặp lại cho mỗi request nếu dữ liệu lớn và không thay đổi thường xuyên.
5. **Truy vấn thay thế:** nếu chỉ cần một tập con, dùng query hoặc backend phù hợp thay vì tải toàn bộ.

`Iterable` không bảo đảm dữ liệu được tải theo kiểu streaming từ backend. Với Map adapter, các object vốn đã nằm trong bộ nhớ của tiến trình; việc trả về `Iterable` không biến Map thành kho dữ liệu có phân trang hoặc streaming thực sự.

## 9. Tính nhất quán khi đọc đồng thời với ghi

Map adapter mặc định sử dụng cấu trúc Map hỗ trợ truy cập đồng thời. Điều đó giúp thao tác trên cấu trúc ánh xạ an toàn hơn khi nhiều thread cùng truy cập, nhưng không bảo đảm `findAll` tạo ra snapshot nguyên tử của toàn bộ keyspace.

Nếu thread khác thêm, cập nhật hoặc xóa bản ghi trong lúc đang duyệt, tập kết quả quan sát được phụ thuộc vào adapter và cấu trúc Map được sử dụng. Với `ConcurrentHashMap`, iterator có tính weakly consistent: nó có thể phản ánh một phần thay đổi xảy ra trong lúc duyệt và không đại diện cho ảnh chụp bất biến tại một thời điểm duy nhất.

Vì vậy:

- Không dùng `findAll` đồng thời với ghi để tạo báo cáo cần snapshot chính xác nếu chưa có cơ chế đồng bộ.
- Không giả định thứ tự kết quả ổn định hoặc theo ID, thời gian tạo hay tên.
- Nếu cần dữ liệu nhất quán tại một thời điểm, hãy thiết kế cơ chế khóa/chụp dữ liệu hoặc sử dụng backend hỗ trợ transaction và snapshot phù hợp.
- Nếu kết quả chỉ phục vụ màn hình hiển thị thông thường, xác định rõ việc dữ liệu có thể thay đổi trong lúc đọc có được chấp nhận hay không.

## 10. Khi nào nên dùng `findAll`?

`findAll` phù hợp trong các trường hợp:

- Tập dữ liệu nhỏ và có giới hạn rõ ràng.
- Công cụ quản trị hoặc màn hình demo cần hiển thị toàn bộ bản ghi.
- Kiểm thử cần kiểm tra nội dung hiện có trong keyspace.
- Tác vụ batch nhỏ cần duyệt tất cả đối tượng của một kiểu.
- Dữ liệu tạm trong Map adapter có thể được duyệt toàn bộ mà không gây áp lực bộ nhớ đáng kể.

Hãy cân nhắc query có điều kiện, phân trang hoặc backend khác khi:

- Keyspace tăng lớn hoặc tăng không giới hạn.
- Chỉ cần một phần bản ghi theo trạng thái, tenant hoặc thời gian.
- Ứng dụng cần thứ tự ổn định, snapshot hoặc phân trang nhất quán.
- Tải toàn bộ dữ liệu ảnh hưởng thời gian phản hồi hoặc heap.
- Nhiều instance cần truy vấn cùng một kho dữ liệu có độ bền.

## 11. Ví dụ tổng hợp trong Service

Ví dụ sau đọc toàn bộ khách hàng, chuyển thành DTO để trả về tầng API. Việc chuyển đổi giúp không đưa trực tiếp entity lưu trữ ra ngoài service:

```java
public record CustomerView(String id, String name) {
}

@Service
public class CustomerQueryService {

    private final CustomerRepository customerRepository;

    public CustomerQueryService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    public List<CustomerView> findAllViews() {
        List<CustomerView> result = new ArrayList<>();

        for (Customer customer : customerRepository.findAll()) {
            result.add(new CustomerView(
                    customer.getId(),
                    customer.getName()
            ));
        }

        return result;
    }
}
```

Service trên phù hợp khi tập dữ liệu có giới hạn. Nếu danh sách lớn, nên thiết kế API phân trang hoặc truy vấn có điều kiện thay vì tạo một `List` chứa tất cả kết quả cho mỗi request.

## 12. Checklist trước khi gọi findAll

| Câu hỏi | Điều cần xác định |
|---|---|
| Đang đọc kiểu entity nào? | Truyền đúng class cho template hoặc gọi đúng repository |
| Keyspace nào được sử dụng? | Kiểm tra `@KeySpace` và mapping context |
| Template dùng adapter nào? | Xác nhận đúng kho dữ liệu cần đọc |
| Kết quả có thể lớn đến đâu? | Ước lượng số lượng và kích thước entity |
| Có cần sắp xếp hoặc lọc không? | Dùng query hoặc xử lý rõ ràng thay vì giả định thứ tự |
| Có cần duyệt nhiều lần không? | Chỉ materialize sang List khi thực sự cần |
| Có ghi đồng thời không? | Xác định yêu cầu nhất quán khi duyệt |
| Có phân vùng tenant không? | Áp dụng kiểm tra quyền và điều kiện tenant trước khi trả kết quả |

`findAll` là cách trực tiếp để đọc toàn bộ đối tượng theo một kiểu entity trong Spring Data KeyValue. Hãy dùng nó khi phạm vi dữ liệu nhỏ và việc duyệt toàn bộ là phù hợp; với tập dữ liệu lớn hoặc yêu cầu lọc, phân trang và snapshot, cần chọn API truy vấn hoặc backend có khả năng đáp ứng. Việc hiểu đúng kiểu entity, keyspace, template và adapter giúp tránh đọc nhầm phạm vi dữ liệu và kiểm soát tốt chi phí của thao tác.
