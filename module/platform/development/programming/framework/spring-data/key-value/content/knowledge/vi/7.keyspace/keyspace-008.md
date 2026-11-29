# Phân giải keyspace bằng KeySpaceResolver

Trong Spring Data KeyValue, **keyspace** là namespace chứa các value cùng nhóm. Mỗi entity được định vị bằng keyspace và ID; vì vậy, chọn đúng keyspace là bước quan trọng trước khi adapter đọc hoặc ghi dữ liệu. `KeySpaceResolver` chịu trách nhiệm xác định keyspace cho một kiểu entity theo quy tắc mapping hoặc chiến lược được cấu hình.

Với module `SPRING_DATA_KEY_VALUE`, keyspace giúp tách dữ liệu của các loại entity và tổ chức cách adapter lưu trữ. `@KeySpace` có thể cung cấp tên keyspace tường minh trên entity. Khi cần quy tắc đặt tên riêng, một resolver tùy chỉnh có thể áp dụng quy ước dựa trên kiểu entity hoặc ngữ cảnh ứng dụng. Resolver chỉ giải quyết namespace; nó không sinh ID, không chuyển đổi value và không tuần tự hóa object.

## 1. Keyspace là phần nào của địa chỉ dữ liệu?

Trong mô hình khóa–giá trị, key thường chỉ có ý nghĩa bên trong một keyspace. Có thể hình dung địa chỉ logic của một entity bằng cặp `(keyspace, id)`:

```text
customers
  C-100 -> Customer(id=C-100, name=Linh)
  C-101 -> Customer(id=C-101, name=Minh)

orders
  O-900 -> Order(id=O-900, customerId=C-100)
```

ID `C-100` trong keyspace `customers` và ID `C-100` trong keyspace `orders` là hai địa chỉ khác nhau. Ngược lại, hai entity cùng dùng keyspace `customers` và ID `C-100` sẽ trỏ tới cùng một vị trí logic trong kho.

Keyspace giúp phân nhóm dữ liệu theo loại entity hoặc theo mục đích lưu trữ. Nó không phải tên repository, tên Java package, tên bảng SQL hay tên thuộc tính ID. Một keyspace có thể chứa nhiều value, mỗi value được định vị bằng key riêng.

## 2. Vai trò của `KeySpaceResolver`

`KeySpaceResolver` là thành phần phân giải tên keyspace từ kiểu entity. Template sử dụng kết quả này để gửi thao tác tới adapter trong đúng namespace. Hợp đồng resolver tập trung vào câu hỏi: “Với entity thuộc kiểu này, cần thao tác trong keyspace nào?”

Quá trình khái niệm:

1. Repository nhận một thao tác trên entity, chẳng hạn `save(customer)` hoặc `findById(id)`.
2. KeyValue infrastructure xác định kiểu entity liên quan.
3. Resolver trả về tên keyspace theo metadata hoặc chiến lược đã cấu hình.
4. Template kết hợp keyspace với ID và chuyển thao tác tới adapter.
5. Adapter đọc hoặc ghi value trong keyspace được chỉ định.

```mermaid
sequenceDiagram
    participant App as Application
    participant Repo as Repository
    participant Template as KeyValueTemplate
    participant Resolver as KeySpaceResolver
    participant Adapter as KeyValueAdapter
    participant Store as Key-value store

    App->>Repo: save(customer)
    Repo->>Template: yêu cầu lưu entity
    Template->>Resolver: phân giải keyspace từ kiểu Customer
    Resolver-->>Template: customers
    Template->>Template: lấy ID từ metadata entity
    Template->>Adapter: ghi(keyspace, ID, value)
    Adapter->>Store: lưu trong customers/C-100
    Store-->>Adapter: kết quả
    Adapter-->>Template: kết quả lưu
    Template-->>Repo: entity đã lưu
    Repo-->>App: kết quả
```

Sơ đồ cho thấy resolver và metadata ID có hai nhiệm vụ riêng. Resolver xác định namespace; metadata entity xác định thuộc tính ID. Adapter sử dụng cả hai để định vị value.

## 3. Khai báo keyspace tường minh bằng `@KeySpace`

Khi muốn tên keyspace ổn định và dễ đọc, có thể khai báo `@KeySpace` trên entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }
}
```

Annotation này cung cấp metadata về keyspace cho entity. Khi mapping context và resolver được cấu hình để sử dụng metadata đó, entity `Customer` sẽ được phân giải vào keyspace `customers`.

Một entity khác có thể dùng keyspace riêng:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
}
```

Việc khai báo tường minh giúp tên keyspace không phụ thuộc vào tên class. Nếu đổi tên `Customer` thành `Client`, keyspace vẫn có thể giữ nguyên `customers`, miễn là metadata và cấu hình tiếp tục giữ tên đó.

## 4. Quy tắc mặc định khi không khai báo keyspace

Nếu entity không khai báo `@KeySpace`, keyspace được xác định theo fallback của resolver đang sử dụng. Cấu hình mặc định thường dựa trên tên kiểu entity, nhưng cách tạo tên cụ thể cần được kiểm tra theo implementation và phiên bản Spring Data đang chạy.

Ví dụ, nếu resolver dùng tên class làm fallback, một entity `com.example.Customer` có thể được đưa vào keyspace dựa trên tên lớp đó. Điều này tiện khi thử nghiệm vì không cần khai báo thêm metadata, nhưng có thể tạo ra các thay đổi lưu trữ khi đổi tên hoặc package của lớp.

Vì vậy:

- Với dữ liệu cần tồn tại ổn định qua các lần refactor, nên cân nhắc khai báo keyspace tường minh.
- Không nên dựa vào phỏng đoán rằng keyspace mặc định luôn là tên đơn giản của class hoặc luôn là fully qualified name.
- Khi nâng cấp Spring Data hoặc thay resolver, cần xác minh lại fallback và kiểm tra keyspace thực tế được tạo ra.

## 5. Tùy chỉnh chiến lược phân giải

Một ứng dụng có thể cần quy tắc đặt tên keyspace khác với mặc định. Ví dụ, muốn thêm tiền tố theo miền nghiệp vụ hoặc chuẩn hóa tên theo một bảng quy ước. Khi đó có thể triển khai `KeySpaceResolver` tùy chỉnh và cung cấp nó cho cấu hình `KeyValueTemplate` theo cơ chế hỗ trợ của phiên bản đang dùng.

Ví dụ sau minh họa logic phân giải theo annotation trước, rồi fallback theo tên kiểu. Đây là mã minh họa cho chiến lược; cách đăng ký resolver vào template phụ thuộc API cấu hình cụ thể của phiên bản Spring Data:

```java
public String resolveKeySpace(Class<?> entityType) {
    KeySpace keySpace = entityType.getAnnotation(KeySpace.class);

    if (keySpace != null && !keySpace.value().isBlank()) {
        return keySpace.value();
    }

    return entityType.getName();
}
```

Trong một triển khai thực tế, lớp resolver sẽ thực hiện hợp đồng `KeySpaceResolver` mà phiên bản Spring Data cung cấp. Cần đảm bảo kiểu trả về và cách lấy metadata tương thích với API đang sử dụng.

### Các chiến lược thường gặp

| Chiến lược | Ví dụ kết quả | Khi phù hợp |
|---|---|---|
| Tên cố định theo entity | `customers`, `orders` | Ứng dụng có các loại entity ổn định |
| Dựa trên annotation | Dùng giá trị `@KeySpace` | Muốn khai báo rõ ràng ngay tại domain model |
| Dựa trên quy ước tên class | `customer`, `order` | Prototype hoặc hệ thống chấp nhận phụ thuộc tên lớp |
| Thêm namespace ứng dụng | `billing:customers` | Nhiều miền nghiệp vụ cùng dùng một backend |
| Thêm namespace tenant | `tenant-42:customers` | Dữ liệu cần tách vùng lưu trữ theo tenant và resolver truy cập được tenant context |

Resolver nên trả về tên keyspace không rỗng, ổn định và không va chạm giữa các miền dữ liệu cần tách biệt.

## 6. Phân giải keyspace theo tenant

Trong ứng dụng nhiều tenant, cùng một kiểu entity có thể cần namespace khác nhau cho từng khách hàng. Ví dụ:

```text
tenant-42:customers
  C-100 -> Customer của tenant 42

tenant-77:customers
  C-100 -> Customer của tenant 77
```

Ở đây, cùng ID `C-100` không gây xung đột vì keyspace khác nhau. Một resolver tùy chỉnh có thể kết hợp tên miền entity với tenant hiện tại để tạo namespace. Tuy nhiên, hợp đồng resolver có thể chỉ nhận `Class<?>`; nếu cần tenant context, ứng dụng phải cung cấp context đó qua cơ chế rõ ràng và bảo đảm có sẵn trong mọi luồng thực thi.

Ví dụ logic khái niệm:

```java
String resolveTenantKeySpace(Class<?> entityType) {
    String tenantId = TenantContext.requireCurrentTenant();
    String entityKeySpace = resolveBaseKeySpace(entityType);

    return tenantId + ":" + entityKeySpace;
}
```

`TenantContext` và `resolveBaseKeySpace` trong ví dụ là thành phần do ứng dụng định nghĩa. Khi áp dụng, cần quan tâm:

- Tenant context phải được thiết lập trước mọi thao tác repository và được truyền đúng qua async execution.
- Không được tái sử dụng context của request trước cho request tiếp theo; cần dọn context sau khi xử lý.
- Mọi thao tác đọc, ghi, xóa và truy vấn của tenant phải dùng cùng quy tắc namespace.
- Cần xác thực tenant từ nguồn đáng tin cậy; không lấy tenant ID tùy ý từ dữ liệu đầu vào rồi ghép thẳng vào keyspace.
- Cần tính đến số lượng keyspace tăng theo tenant và khả năng quản lý, dọn dẹp dữ liệu.

Nếu backend có cơ chế phân vùng hoặc tenant isolation riêng, nên đánh giá cơ chế đó trước khi đưa tenant vào tên keyspace. Keyspace tách namespace logic không tự thay thế kiểm soát truy cập hoặc bảo mật dữ liệu.

## 7. KeySpaceResolver không sinh ID và không chuyển đổi value

Các thành phần sau có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| `KeySpaceResolver` | Xác định namespace/keyspace từ kiểu entity và chiến lược cấu hình |
| `@Id` và entity metadata | Xác định thuộc tính ID dùng làm key trong keyspace |
| ID generator (nếu ứng dụng cấu hình) | Tạo giá trị ID mới |
| Converter | Chuyển đổi kiểu dữ liệu hoặc biểu diễn thuộc tính |
| Serializer/codec | Mã hóa value thành JSON, byte array hoặc định dạng backend yêu cầu |
| `KeyValueAdapter` | Thực thi thao tác với backend trong keyspace và key đã xác định |

Ví dụ, khi lưu một `Customer` có ID `C-100`, resolver trả về `customers`; metadata lấy `C-100` từ thuộc tính `@Id`; adapter ghi value vào địa chỉ logic `(customers, C-100)`. Resolver không tự tạo `C-100`, không chuyển object thành JSON và không kiểm tra các thuộc tính bên trong value.

## 8. Ảnh hưởng khi thay đổi keyspace

Đổi tên keyspace làm thay đổi địa chỉ logic của dữ liệu. Giả sử trước đây entity được lưu trong `customer`, sau đó resolver đổi sang `customers`. Dữ liệu cũ vẫn nằm ở keyspace `customer`; thao tác đọc theo quy tắc mới sẽ tìm ở `customers` và có thể không thấy bản ghi cũ.

Thay đổi keyspace cần được xem như một thay đổi cấu trúc lưu trữ. Các bước thường cần thực hiện gồm:

1. Xác định keyspace cũ và keyspace mới cho từng kiểu entity.
2. Xác định cách đọc dữ liệu hiện có từ namespace cũ.
3. Di chuyển hoặc sao chép value sang namespace mới, giữ nguyên ID và dữ liệu cần thiết.
4. Xử lý dữ liệu được ghi trong thời gian migration để tránh bỏ sót cập nhật.
5. Chuyển ứng dụng sang resolver mới và xác minh đọc/ghi trên namespace đích.
6. Chỉ dọn keyspace cũ sau khi xác nhận dữ liệu và tham chiếu đã được xử lý.

Với Map adapter, keyspace thường chỉ là vùng dữ liệu trong bộ nhớ của adapter; khởi động lại tiến trình có thể làm mất toàn bộ trạng thái nếu không có cơ chế lưu bền riêng. Với backend bền vững, cần thực hiện migration theo công cụ và bảo đảm của backend đó.

## 9. Lỗi thường gặp và cách kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Lưu thành công nhưng tìm theo ID không thấy | Resolver trả về keyspace khác giữa lúc ghi và đọc | Ghi nhận keyspace được resolve cho cùng kiểu entity ở cả hai thao tác |
| Hai loại entity ghi đè dữ liệu của nhau | Resolver trả cùng keyspace và hai entity có cùng ID | Kiểm tra cặp `(keyspace, id)` và quy tắc namespace |
| Đổi tên class làm dữ liệu cũ biến mất | Fallback keyspace phụ thuộc tên class | Kiểm tra fallback của resolver và cân nhắc `@KeySpace` tường minh |
| Dữ liệu tenant xuất hiện sai tenant | Tenant context thiếu, stale hoặc không được truyền qua async | Kiểm tra thiết lập/dọn context và nguồn xác thực tenant |
| Một số entity không có keyspace hợp lệ | Resolver trả null hoặc chuỗi rỗng | Kiểm tra nhánh fallback và xác thực kết quả resolver |
| Đổi resolver làm không đọc được dữ liệu trước đó | Namespace mới khác namespace cũ | Lập kế hoạch migration và kiểm tra dữ liệu ở cả hai keyspace |

Khi debug, nên ghi nhận kiểu entity, keyspace sau phân giải và ID trong cùng một thông tin chẩn đoán. Không ghi toàn bộ value nhạy cảm chỉ để theo dõi resolver. Với hệ thống nhiều tenant, log phải tránh làm lộ thông tin định danh tenant không cần thiết.

## 10. Kiểm thử resolver

Nên kiểm thử các trường hợp sau:

1. Entity có `@KeySpace` trả về đúng tên namespace được khai báo.
2. Entity không có annotation đi theo fallback đã chọn.
3. Hai entity cần tách biệt không vô tình nhận cùng keyspace nếu ID của chúng có thể trùng.
4. Resolver không trả về null, chuỗi rỗng hoặc tên không hợp lệ theo quy ước backend.
5. Nếu dùng tenant context, mỗi tenant tạo ra namespace đúng và context được làm sạch sau request.
6. Cùng một entity trong cùng ngữ cảnh phải được phân giải nhất quán giữa thao tác ghi và đọc.
7. Kiểm thử tích hợp xác nhận Repository/Template thực sự dùng resolver được cấu hình.

Một unit test cho resolver chỉ xác minh logic tạo tên. Cần thêm kiểm thử tích hợp với adapter để xác nhận kết quả resolver thực sự điều khiển vị trí lưu trữ. Với `MapKeyValueAdapter`, các kiểm thử này xác minh namespace trong bộ nhớ, không chứng minh độ bền sau khi tiến trình kết thúc.

## 11. Ghi nhớ

- Keyspace là namespace; địa chỉ logic của entity được tạo từ cặp `(keyspace, id)`.
- `KeySpaceResolver` xác định keyspace cho kiểu entity theo metadata hoặc chiến lược được cấu hình.
- `@KeySpace` cung cấp tên tường minh; nếu không có, resolver áp dụng fallback của implementation, thường dựa trên tên kiểu entity.
- Resolver không sinh ID, không tuần tự hóa value và không thay thế `KeyValueAdapter`.
- Quy tắc keyspace cần ổn định qua refactor; đổi tên namespace có thể khiến ứng dụng không còn đọc thấy dữ liệu cũ nếu chưa migration.
- Keyspace theo tenant cần tenant context đáng tin cậy, truyền đúng qua các luồng xử lý và được kiểm tra bảo mật riêng.
- Kiểm thử cả logic resolver và luồng Repository/Template/Adapter để xác nhận dữ liệu được lưu đúng namespace.

