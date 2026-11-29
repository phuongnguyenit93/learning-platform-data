# Keyspace là gì và cách phân vùng đối tượng

Trong module **SPRING_DATA_KEY_VALUE**, Spring Data KeyValue tổ chức dữ liệu theo mô hình khóa–giá trị. Mỗi đối tượng được lưu trong một **keyspace** và được nhận diện bằng ID của nó. Keyspace tạo ra một không gian tên để phân nhóm các entity cùng loại hoặc cùng phạm vi dữ liệu, giúp ứng dụng phân biệt các nhóm bản ghi ngay cả khi chúng có cùng giá trị ID.

Ví dụ, một ứng dụng có thể lưu khách hàng trong keyspace `customers`, sản phẩm trong `products` và sự kiện trong `audit-events`. Trong mỗi keyspace, ID xác định một đối tượng cụ thể. Khi thiết kế keyspace, cần xác định rõ nhóm dữ liệu, quy tắc đặt tên, phạm vi duy nhất và cách quản lý vòng đời của từng nhóm.

## 1. Keyspace là gì?

Keyspace là không gian tên logic dùng để nhóm các cặp khóa–giá trị. Có thể hình dung một bản ghi bằng cặp **keyspace + ID**:

```text
KeyValue store
├── keyspace "customers"
│   ├── "cus-1001" -> Customer
│   └── "cus-1002" -> Customer
├── keyspace "products"
│   ├── "prd-001" -> Product
│   └── "prd-002" -> Product
└── keyspace "audit-events"
    └── "evt-9001" -> AuditEvent
```

`customers` và `products` là hai nhóm dữ liệu khác nhau. Vì ID được xét trong phạm vi keyspace, `cus-1001` có thể tồn tại trong keyspace `customers` đồng thời với `cus-1001` trong keyspace khác mà không tạo xung đột ở cấp cặp keyspace–ID.

Keyspace là khái niệm logic của mô hình Spring Data KeyValue. Cách adapter hiện thực nó phụ thuộc backend: adapter có thể dùng cấu trúc Map lồng nhau, tiền tố khóa, namespace hoặc một cơ chế tương đương. Không nên giả định keyspace luôn tương ứng với một bảng SQL, một database vật lý hay một Redis database riêng.

## 2. Phân biệt Keyspace, ID và Entity

Ba thành phần có nhiệm vụ khác nhau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Entity | Mô tả đối tượng nghiệp vụ được lưu | `Customer`, `Product` |
| Keyspace | Nhóm đối tượng vào một không gian tên | `customers`, `products` |
| ID | Phân biệt một đối tượng trong keyspace | `cus-1001`, `prd-001` |

Entity cung cấp cấu trúc dữ liệu; `@KeySpace` có thể chỉ định tên keyspace cho entity; `@Id` đánh dấu thuộc tính định danh. Repository kết hợp kiểu entity và kiểu ID để cung cấp thao tác lưu, tìm, kiểm tra tồn tại và xóa.

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Trong ví dụ, `Customer` là entity, `customers` là keyspace và `id` là khóa của từng khách hàng. Kiểu ID `String` trong repository phải khớp với kiểu thuộc tính được đánh dấu `@Id`.

## 3. Khai báo keyspace bằng `@KeySpace`

Spring Data KeyValue cung cấp annotation `@KeySpace` để khai báo tên keyspace ở cấp kiểu entity. Việc đặt tên tường minh giúp người đọc nhận biết dữ liệu thuộc nhóm nào và tránh phụ thuộc vào quy tắc mặc định của mapping context.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long priceInCents;

    protected Product() {
    }

    public Product(String id, String name, long priceInCents) {
        this.id = id;
        this.name = name;
        this.priceInCents = priceInCents;
    }
}
```

Annotation nằm trên class entity và nhận tên keyspace dưới dạng chuỗi. Tên này nên ngắn gọn, ổn định và thể hiện đúng nhóm dữ liệu. Các repository làm việc với `Product` sẽ sử dụng metadata entity để xác định keyspace tương ứng.

Nếu không khai báo tên rõ ràng, keyspace có thể được xác định theo chiến lược mặc định của mapping context hoặc cấu hình ứng dụng. Vì vậy, khi cần kiểm soát tên namespace ổn định, hãy khai báo tường minh và kiểm tra chiến lược mapping của phiên bản Spring Data đang sử dụng.

## 4. Một adapter có thể chứa nhiều keyspace

Nhiều entity có thể dùng chung một `KeyValueAdapter` nhưng được lưu trong các keyspace khác nhau. Cách này hữu ích khi chúng cùng dùng một backend và cùng chính sách lưu trữ, nhưng cần phân biệt nhóm đối tượng.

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

Hai entity có thể dùng repository riêng:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Khi cả hai repository được cấu hình với cùng một KeyValue store, metadata entity giúp mỗi loại thao tác trong keyspace của nó. Một ID như `1001` có thể được dùng cho một Customer và một Product vì chúng thuộc hai keyspace riêng.

Không nên dùng cùng keyspace cho hai entity có cấu trúc hoặc ý nghĩa không tương thích chỉ để giảm số lượng namespace. Nếu hai kiểu entity cùng ghi vào một keyspace và có thể dùng trùng ID, bản ghi có nguy cơ ghi đè hoặc được đọc bằng kiểu không mong muốn tùy adapter. Chỉ chia sẻ keyspace khi có chủ đích về mô hình dữ liệu, quy tắc ID và cách đọc/ghi.

## 5. Keyspace và repository

Repository gắn với một kiểu entity cụ thể. Khi Spring Data tạo repository, metadata của entity cho biết keyspace và thuộc tính định danh được sử dụng. Ví dụ:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Các thao tác cơ bản được thực hiện thông qua repository:

```java
customerRepository.save(new Customer("cus-1001", "Lan"));
productRepository.save(new Product("prd-001", "Keyboard", 750000));

Customer customer = customerRepository.findById("cus-1001")
        .orElseThrow();

Product product = productRepository.findById("prd-001")
        .orElseThrow();
```

Repository giúp mã nghiệp vụ thao tác theo kiểu entity và ID. Khi cần thao tác mức thấp hơn, ứng dụng có thể sử dụng `KeyValueTemplate` hoặc `KeyValueOperations`; khi đó cần bảo đảm thao tác được thực hiện với đúng thông tin keyspace và adapter theo API của phiên bản đang dùng.

Keyspace không phải bộ lọc bảo mật. Việc một repository chỉ làm việc với một entity type giúp tổ chức mã nguồn, nhưng không thay thế xác thực, phân quyền hoặc kiểm tra tenant ở tầng ứng dụng.

## 6. Phân vùng dữ liệu theo miền nghiệp vụ

Tên keyspace nên phản ánh nhóm dữ liệu ổn định, thường gắn với entity hoặc miền nghiệp vụ. Ví dụ:

| Miền nghiệp vụ | Keyspace gợi ý | Loại entity |
|---|---|---|
| Khách hàng | `customers` | `Customer` |
| Danh mục sản phẩm | `products` | `Product` |
| Đơn hàng | `orders` | `Order` |
| Bản nháp | `drafts` | `Draft` |
| Sự kiện kiểm toán | `audit-events` | `AuditEvent` |
| Trạng thái tác vụ tạm | `temporary-jobs` | `TemporaryJob` |

Một keyspace nên có mục đích rõ ràng. Tránh tên quá chung như `data`, `items` hoặc `records` nếu trong ứng dụng có nhiều nhóm dữ liệu khác nhau. Tên rõ ràng giúp đọc log, theo dõi dữ liệu và xây dựng quy trình di chuyển dễ dàng hơn.

Không nên tạo keyspace mới cho từng bản ghi. Keyspace là nhóm dữ liệu, còn ID phân biệt từng bản ghi trong nhóm. Nếu mỗi đối tượng có một keyspace riêng, việc quản lý namespace và truy vấn tổng hợp sẽ trở nên phức tạp mà không đem lại lợi ích tương xứng.

## 7. Phân vùng theo tenant

Ứng dụng nhiều tenant có thể cần cô lập dữ liệu theo khách hàng tổ chức. Có một số cách tổ chức, tùy khả năng backend:

- **Một keyspace chung, tenant nằm trong ID:** ví dụ `tenant-42:cus-1001`. Cách này tạo khóa khác nhau cho từng tenant trong cùng nhóm dữ liệu.
- **Một keyspace chung, tenant là thuộc tính entity:** entity có trường `tenantId`; truy vấn và tầng dịch vụ phải luôn áp dụng điều kiện tenant phù hợp.
- **Backend hỗ trợ namespace riêng theo tenant:** adapter hoặc lớp truy cập có thể ánh xạ từng tenant sang namespace vật lý riêng nếu backend hỗ trợ.

Ví dụ dùng ID có tiền tố tenant:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String tenantId;
    private String name;

    public static Customer create(
            String tenantId, String customerNumber, String name) {
        Customer customer = new Customer();
        customer.tenantId = tenantId;
        customer.id = tenantId + ":" + customerNumber;
        customer.name = name;
        return customer;
    }
}
```

Khi ghép ID từ nhiều thành phần, cần quy định cách chuẩn hóa và escape ký tự phân cách. Nếu `tenantId` hoặc `customerNumber` có thể chứa dấu `:`, phép nối chuỗi đơn giản có thể tạo ra va chạm. Có thể dùng encoding có thể đảo ngược hoặc một định dạng ID có cấu trúc rõ ràng.

Với annotation `@KeySpace` đặt ở cấp class, không nên giả định có thể thay đổi tên keyspace tùy ý theo từng instance entity. Nếu cần namespace vật lý động theo tenant, hãy triển khai qua adapter hoặc cơ chế phân vùng được backend hỗ trợ, đồng thời kiểm tra cách Spring Data ánh xạ entity đến namespace đó.

Quan trọng nhất, keyspace và tiền tố ID không tự bảo vệ dữ liệu tenant. Ứng dụng phải lấy tenant từ ngữ cảnh đã xác thực, kiểm tra quyền và áp dụng điều kiện tenant cho mọi thao tác đọc, ghi, cập nhật và xóa.

## 8. Keyspace, truy vấn và hiệu năng

Keyspace giúp xác định phạm vi dữ liệu của một nhóm entity. Nó không tự tạo chỉ mục phụ cho mọi thuộc tính và cũng không bảo đảm mọi truy vấn đều có độ phức tạp thấp.

Tra cứu theo ID thường là thao tác trực tiếp theo khóa mà adapter cung cấp. Truy vấn theo thuộc tính, lọc nhiều điều kiện, sắp xếp hoặc phân trang phụ thuộc khả năng của adapter và cơ chế query được tích hợp. Với Map adapter, không nên giả định các thuộc tính đều có secondary index như trong hệ quản trị cơ sở dữ liệu.

Khi một keyspace chứa nhiều bản ghi, hãy xem xét:

1. Số lượng và kích thước đối tượng trong keyspace.
2. Tỷ lệ truy cập theo ID so với truy vấn theo thuộc tính.
3. Có cần lọc theo tenant, trạng thái hoặc khoảng thời gian hay không.
4. Adapter có hỗ trợ truy vấn và sắp xếp cần thiết hay phải duyệt dữ liệu.
5. Có cần tách keyspace hoặc đổi backend khi dữ liệu tăng hay không.

Không tách keyspace chỉ để tối ưu hiệu năng nếu chưa có số liệu. Hãy đo trên workload thực tế và hiểu cách adapter hiện thực namespace trước khi thay đổi mô hình.

## 9. Đổi tên keyspace và di chuyển dữ liệu

Tên keyspace là một phần của địa chỉ logic dùng để định vị dữ liệu. Nếu đổi `customers` thành `client-records`, ứng dụng có thể bắt đầu tìm dữ liệu trong namespace mới trong khi dữ liệu cũ vẫn nằm ở namespace trước đó. Thay đổi annotation không tự động di chuyển các bản ghi.

Khi cần đổi tên keyspace, hãy lập kế hoạch migration:

1. Xác định keyspace cũ, keyspace mới và adapter đang lưu dữ liệu.
2. Xác định cách đọc tất cả bản ghi trong keyspace cũ bằng API mà adapter hỗ trợ.
3. Chuyển từng bản ghi sang keyspace mới, giữ nguyên hoặc ánh xạ lại ID theo quy tắc đã định.
4. Xử lý trường hợp ứng dụng vẫn đang ghi dữ liệu trong thời gian migration; có thể cần dừng ghi, ghi kép có kiểm soát hoặc một cơ chế đồng bộ.
5. Đối chiếu số lượng và nội dung dữ liệu ở namespace đích.
6. Chuyển ứng dụng sang keyspace mới và chỉ dọn dữ liệu cũ sau khi xác nhận có thể khôi phục.

Với Map adapter trong bộ nhớ, dữ liệu có thể mất khi tiến trình kết thúc. Vì vậy, không xem việc đổi annotation hoặc khởi động lại ứng dụng là một quy trình migration có bảo đảm. Nếu dữ liệu cần giữ lại, phải có nguồn lưu trữ bền vững hoặc quy trình xuất dữ liệu phù hợp trước khi thay đổi.

## 10. Keyspace với nhiều Template và Adapter

Keyspace được xác định trong phạm vi adapter/backend mà template sử dụng. Hai template cùng dùng một adapter có thể truy cập cùng namespace nếu mapping và cấu hình tương ứng. Hai template tạo hai `MapKeyValueAdapter` instance độc lập thì có hai vùng dữ liệu riêng, ngay cả khi entity dùng cùng tên keyspace.

```mermaid
flowchart TB
    CR[CustomerRepository] --> CT[customerTemplate]
    PR[ProductRepository] --> PT[productTemplate]
    CT --> A1[Shared Map Adapter]
    PT --> A1
    A1 --> C[(customers)]
    A1 --> P[(products)]
```

Trong sơ đồ, hai repository dùng hai template nhưng cùng adapter. Việc tách template có thể phục vụ cách tổ chức cấu hình hoặc mapping, còn dữ liệu vẫn thuộc cùng một backend. Nếu thay `A1` bằng hai adapter độc lập, keyspace `customers` ở adapter thứ nhất không phải keyspace `customers` ở adapter thứ hai.

| Cấu hình | Kết quả |
|---|---|
| Một adapter, nhiều keyspace | Phân vùng logic trong cùng backend |
| Nhiều template, cùng adapter | Nhiều điểm truy cập cùng backend |
| Nhiều template, nhiều adapter riêng | Các vùng dữ liệu độc lập |
| Cùng tên keyspace trên hai adapter khác nhau | Hai namespace riêng, không tự chia sẻ dữ liệu |

Vì vậy, khi kiểm tra dữ liệu không xuất hiện, hãy xác minh cả tên keyspace lẫn danh tính adapter/template đang được repository sử dụng.

## 11. Keyspace với Map adapter và vòng đời dữ liệu

Map adapter lưu dữ liệu trong bộ nhớ của tiến trình. Keyspace giúp chia dữ liệu thành các nhóm logic trong adapter, nhưng không tạo độ bền qua lần khởi động, bản sao lưu hoặc đồng bộ giữa các instance.

Khi dùng Map adapter:

- Mỗi keyspace chứa các entry được adapter quản lý trong bộ nhớ.
- Dữ liệu tồn tại theo vòng đời của adapter và tiến trình đang giữ nó.
- Tạo một adapter Map mới thường đồng nghĩa với một vùng lưu trữ mới, không tự khôi phục dữ liệu của adapter cũ.
- Nhiều instance ứng dụng có các Map riêng; cùng tên keyspace không khiến dữ liệu tự đồng bộ.
- Cần làm sạch dữ liệu kiểm thử theo vòng đời test để tránh dữ liệu cũ ảnh hưởng kết quả.

Map adapter phù hợp với demo, kiểm thử và dữ liệu tạm có thể tạo lại. Với dữ liệu cần tồn tại sau restart hoặc cần chia sẻ giữa nhiều máy, hãy chọn backend có độ bền và cơ chế đồng bộ phù hợp.

## 12. Quy tắc đặt tên và quản lý Keyspace

Một quy ước đơn giản giúp keyspace dễ duy trì:

1. Dùng tên có ý nghĩa theo miền dữ liệu, thường ở dạng số nhiều như `customers`, `products`, `orders`.
2. Dùng chữ thường và dấu gạch ngang nếu cần phân tách từ, ví dụ `audit-events`.
3. Tránh tên quá chung hoặc phụ thuộc vào tên class có thể thay đổi khi refactor.
4. Giữ tên ổn định giữa các phiên bản ứng dụng; nếu phải đổi, thực hiện migration có kiểm soát.
5. Không đưa thông tin nhạy cảm vào tên keyspace hoặc ID.
6. Ghi nhận keyspace của từng entity trong tài liệu thiết kế và kiểm thử cấu hình mapping.

Không có một quy tắc đặt tên bắt buộc cho mọi adapter. Điều quan trọng là tên phải nhất quán với quy ước của ứng dụng và tương thích với giới hạn ký tự của backend thực tế.

## 13. Checklist thiết kế Keyspace

Trước khi hoàn thiện mô hình entity, hãy trả lời các câu hỏi sau:

| Câu hỏi | Điều cần xác định |
|---|---|
| Nhóm dữ liệu này là gì? | Một miền entity có mục đích rõ ràng |
| Tên keyspace là gì? | Tên ổn định, dễ hiểu và phù hợp backend |
| ID duy nhất trong phạm vi nào? | Trong keyspace, có xét tenant nếu cần |
| Entity nào dùng keyspace này? | Các kiểu entity có mô hình dữ liệu tương thích |
| Repository nào truy cập? | Repository gắn đúng entity và template |
| Adapter nào lưu dữ liệu? | Một adapter dùng chung hay adapter riêng |
| Truy vấn có đáp ứng được không? | Kiểm tra khả năng query, lọc, sắp xếp và phân trang |
| Vòng đời dữ liệu ra sao? | Tạo, cập nhật, hết hạn, xóa và migration |
| Có cần chia sẻ nhiều instance? | Chọn backend dùng chung thay vì Map cục bộ nếu cần |

Keyspace giúp Spring Data KeyValue tổ chức đối tượng theo các không gian tên rõ ràng. Khi kết hợp tên keyspace ổn định, ID nhất quán, repository đúng phạm vi và adapter phù hợp, ứng dụng có thể phân vùng dữ liệu dễ hiểu và dễ mở rộng. Khả năng truy vấn, độ bền và mức độ cô lập cuối cùng vẫn phụ thuộc vào backend cùng cách ứng dụng quản lý quyền truy cập và vòng đời dữ liệu.
