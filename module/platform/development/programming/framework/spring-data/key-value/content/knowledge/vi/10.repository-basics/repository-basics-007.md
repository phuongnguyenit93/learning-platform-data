# Xóa bằng deleteById, delete và deleteAll

Repository trong Spring Data KeyValue cung cấp các thao tác xóa ở mức entity thông qua những phương thức quen thuộc của `CrudRepository`. Ba nhóm thường dùng là xóa theo ID (`deleteById`), xóa entity đã có (`delete`) và xóa nhiều hoặc toàn bộ dữ liệu (`deleteAll`). Tên phương thức khá gần nhau, nhưng phạm vi đầu vào và cách xác định bản ghi khác nhau.

Điều quan trọng khi dùng KeyValue repository là entity được định vị bằng cặp `(keyspace, key)`. Repository lấy kiểu domain để xác định metadata và keyspace, sau đó dùng ID của entity làm key. Vì vậy, thao tác xóa toàn bộ có thể tác động đến phạm vi keyspace mà kiểu entity ánh xạ tới. Nếu nhiều kiểu entity dùng chung keyspace, cần xác minh phạm vi trước khi gọi `deleteAll()`.

## Khai báo repository

Giả sử ứng dụng quản lý sản phẩm:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    // Getter và setter khác được lược bỏ.
}
```

Repository có thể kế thừa `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Tham số thứ nhất là kiểu entity; tham số thứ hai là kiểu ID. Với `Product`, Spring Data dùng metadata để xác định keyspace `products` và thuộc tính ID được đánh dấu bằng `@Id`.

Các ví dụ tiếp theo giả định repository đã được bật bằng cấu hình repository Map phù hợp và bean template/adapter đã được đăng ký trong application context.

## Xóa theo ID với deleteById

`deleteById(ID id)` phù hợp khi ứng dụng chỉ có định danh của entity, không cần tải toàn bộ object trước khi xóa:

```java
public void removeProduct(String productId) {
    productRepository.deleteById(productId);
}
```

Repository kết hợp ID với kiểu domain `Product` để định vị key trong keyspace tương ứng. Về mặt logic, lời gọi nhắm đến `(products, productId)`.

Theo hợp đồng CRUD thông thường của Spring Data, nếu ID không tồn tại thì thao tác xóa được bỏ qua. ID truyền vào phải khác null; nên kiểm tra đầu vào ở ranh giới service hoặc controller để trả lỗi nghiệp vụ rõ ràng khi ID không hợp lệ.

Xóa theo ID thường phù hợp với endpoint như `DELETE /products/{id}`, tác vụ dọn một bản ghi đã biết hoặc luồng xử lý đã có ID từ thông điệp. Nó cũng tránh phải tải entity chỉ để lấy ID rồi xóa.

## Xóa entity với delete

`delete(T entity)` nhận một object domain:

```java
public void removeProduct(Product product) {
    productRepository.delete(product);
}
```

Repository lấy ID từ metadata của entity rồi thực hiện thao tác xóa cho key tương ứng. Vì vậy, entity phải có ID hợp lệ. Một object mới chưa được gán ID không thể xác định đúng bản ghi cần xóa.

Xóa bằng entity tiện khi luồng nghiệp vụ đang giữ object đã tìm thấy:

```java
Product product = productRepository.findById(productId)
        .orElseThrow(() -> new ProductNotFoundException(productId));

productRepository.delete(product);
```

Tuy nhiên, việc tải entity trước rồi xóa có thêm một lần đọc. Nếu mục tiêu chỉ là xóa theo ID, `deleteById` diễn đạt trực tiếp hơn. Cũng cần lưu ý rằng một entity cũ có cùng ID vẫn định vị đến cùng key; trừ khi cơ chế version/locking được adapter hỗ trợ và cấu hình, không nên xem object truyền vào là điều kiện kiểm tra phiên bản trước khi xóa.

## Xóa một tập entity với deleteAll(Iterable)

`deleteAll(Iterable<? extends T> entities)` nhận tập entity cụ thể mà ứng dụng muốn xóa:

```java
public void removeSelectedProducts(Collection<Product> products) {
    productRepository.deleteAll(products);
}
```

Đây là lựa chọn khi danh sách đối tượng đã được xác định trước, chẳng hạn kết quả của một truy vấn nghiệp vụ hoặc một tập bản ghi đã được người dùng chọn. Phạm vi xóa được giới hạn bởi các entity trong iterable; repository lấy ID của từng entity để định vị các key tương ứng.

Không nên nhầm overload này với `deleteAll()` không tham số. Một iterable rỗng không yêu cầu xóa toàn bộ repository. Trong triển khai repository phổ biến, các entity được xử lý lần lượt; không nên mặc định toàn bộ iterable là một transaction nguyên tử. Nếu một thao tác xóa giữa chừng thất bại, cần kiểm tra hợp đồng adapter và trạng thái thực tế để biết những bản ghi nào đã bị xóa.

Đầu vào nên được kiểm tra trước khi xóa: iterable không null, các phần tử không null và từng entity có ID hợp lệ. Nếu danh sách đến từ dữ liệu không tin cậy hoặc có thể chứa entity thuộc luồng khác, hãy xác minh quyền xóa và phạm vi domain trước khi gọi repository.

## Xóa toàn bộ với deleteAll()

`deleteAll()` không nhận ID hay danh sách entity:

```java
public void clearProducts() {
    productRepository.deleteAll();
}
```

Trong KeyValue repository, thao tác này được thực hiện theo kiểu domain của repository. Hạ tầng KeyValue dùng metadata để phân giải keyspace rồi yêu cầu adapter xóa toàn bộ dữ liệu trong keyspace đó. Với `Product` khai báo `@KeySpace("products")`, phạm vi thường là keyspace `products`.

Đây là thao tác có phạm vi lớn. Nó phù hợp khi cần reset toàn bộ nhóm dữ liệu do repository quản lý, ví dụ dữ liệu thử nghiệm hoặc một kho tạm có vòng đời riêng. Không dùng nó để thay thế thao tác xóa một số entity đã chọn.

Đặc biệt, nếu `Product` và `Customer` cùng khai báo `@KeySpace("records")`, `productRepository.deleteAll()` có thể làm sạch toàn bộ keyspace `records`, bao gồm cả value được ghi bởi `Customer`. Repository được khai báo riêng theo kiểu Java không tự tạo một namespace vật lý riêng.

Nếu cần xóa toàn bộ dữ liệu của một kiểu mà kiểu khác đang dùng chung keyspace, hãy tách keyspace hoặc triển khai truy vấn lọc và xóa theo từng ID với một cơ chế phân biệt kiểu đã được xác minh. Không nên giả định `deleteAll()` tự lọc discriminator hoặc chỉ xóa các object đúng lớp.

## So sánh các phương thức

| Phương thức | Đầu vào | Phạm vi xóa | Khi nên dùng |
|---|---|---|---|
| `deleteById(id)` | Một ID | Một key trong keyspace của domain type | Đã biết ID, không cần tải entity |
| `delete(entity)` | Một entity | Key lấy từ ID của entity | Đang có object domain cần xóa |
| `deleteAll(entities)` | Iterable entity | Các key tương ứng với các entity được truyền | Đã xác định một tập bản ghi cụ thể |
| `deleteAll()` | Không có tham số | Toàn bộ keyspace được phân giải cho domain type | Chủ đích làm sạch cả nhóm dữ liệu |

Có thể nhìn các thao tác theo mức độ mở rộng phạm vi:

```text
deleteById(id)       -> một key
delete(entity)       -> một key lấy từ entity
deleteAll(entities) -> nhiều key được chỉ định
deleteAll()          -> toàn bộ keyspace của domain type
```

Phạm vi thực tế cuối cùng vẫn phụ thuộc metadata, keyspace resolver và adapter đang dùng. Hãy xác minh cấu hình nếu entity không dùng keyspace cố định qua `@KeySpace`.

## Liên hệ với KeyValueTemplate

Repository là API ở mức domain. Các thao tác bên dưới được điều phối qua hạ tầng KeyValue, trong đó `KeyValueTemplate` triển khai `KeyValueOperations` và gọi `KeyValueAdapter`.

Khi gọi `deleteById(id)`, repository đã biết kiểu domain nên có thể chuyển ID cùng kiểu entity xuống operations. Khi gọi `deleteAll()`, repository cũng dùng kiểu domain để phân giải keyspace. Template không tự biết ý nghĩa nghiệp vụ của “sản phẩm được chọn” hay “khách hàng cần giữ”; nó thực hiện thao tác theo keyspace/key được cung cấp bởi metadata và lời gọi.

Sự phân tầng này giúp service sử dụng repository mà không cần tự tạo keyspace và gọi adapter. Nhưng nó cũng có nghĩa các giới hạn của adapter vẫn áp dụng: transaction, atomicity, concurrency, durability và cách xóa namespace không được đảm bảo chỉ vì thao tác được gọi qua repository.

## Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Xóa không đúng bản ghi | ID lấy từ entity sai hoặc keyspace metadata không đúng | Kiểm tra `@Id`, `@KeySpace` và resolver |
| Gọi `delete(entity)` với object mới | Object chưa có ID | Gán ID hợp lệ hoặc dùng luồng xóa theo ID đã xác minh |
| `deleteAll(entities)` xóa nhiều hơn dự kiến | Iterable chứa entity ngoài phạm vi nghiệp vụ | Lọc và kiểm tra danh sách trước khi gọi |
| `deleteAll()` làm mất dữ liệu kiểu khác | Nhiều kiểu entity dùng chung keyspace | Tách keyspace hoặc xóa chọn lọc theo ID |
| Nghĩ xóa hàng loạt luôn nguyên tử | Giả định transaction từ tên API | Kiểm tra adapter và thiết kế xử lý lỗi từng phần |
| Bản ghi xuất hiện lại sau khi xóa | Một luồng khác ghi lại cùng key hoặc replica chưa đồng bộ | Kiểm tra writer, đồng thời và semantics backend |

## Thiết kế service xóa rõ phạm vi

Đặt thao tác xóa trong service với tên phương thức thể hiện phạm vi giúp người gọi dễ nhận biết hành vi:

```java
import java.util.Collection;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public void deleteOne(String id) {
        repository.deleteById(id);
    }

    public void deleteSelected(Collection<Product> products) {
        repository.deleteAll(products);
    }

    public void clearProductStore() {
        repository.deleteAll();
    }
}
```

Tên `clearProductStore` cho thấy đây là thao tác xóa toàn bộ kho của repository. Trước khi cung cấp nó qua API hoặc tác vụ quản trị, cần bảo đảm keyspace `products` chỉ chứa dữ liệu có thể xóa cùng nhau. Nếu service được triển khai trong hệ thống thật, nên kiểm soát quyền gọi, ghi nhận người thực hiện và lưu log phạm vi đã yêu cầu.

## Kiểm thử hành vi xóa

Một bộ kiểm thử repository nên tạo dữ liệu trước mỗi tình huống và xác minh cả bản ghi cần xóa lẫn bản ghi cần giữ:

1. Lưu hai Product, gọi `deleteById` cho một ID và xác nhận chỉ bản ghi đó biến mất.
2. Tìm Product, gọi `delete(entity)` và xác nhận key tương ứng không còn.
3. Truyền một iterable gồm hai Product cho `deleteAll(entities)`; xác nhận các ID trong iterable bị xóa và bản ghi ngoài danh sách vẫn còn.
4. Gọi `deleteAll()` với keyspace riêng; xác nhận toàn bộ dữ liệu trong phạm vi đó được xóa.
5. Tạo hai kiểu entity dùng chung keyspace rồi kiểm tra tác động của `deleteAll()` để phát hiện nguy cơ xóa chéo.
6. Thử ID null, entity null, ID không tồn tại và iterable rỗng theo hợp đồng API đang dùng.
7. Kiểm tra hành vi khi có ghi đồng thời hoặc lỗi adapter giữa một đợt xóa nhiều entity.

Với Map adapter, các kiểm thử xác nhận hành vi trong cùng application context và tiến trình. Với backend khác, hãy chạy kiểm thử tích hợp trên adapter tương ứng; không suy ra transaction, durability hoặc tính nhất quán phân tán từ kết quả của Map adapter.

## Kết luận

`deleteById` xóa một key theo ID, `delete(entity)` lấy ID từ object, `deleteAll(entities)` xóa tập entity được truyền và `deleteAll()` làm sạch keyspace được phân giải cho domain type. Trong Spring Data KeyValue, keyspace là ranh giới quan trọng của thao tác xóa toàn bộ. Hãy tách keyspace cho các kiểu có vòng đời độc lập, kiểm tra danh sách trước khi xóa nhiều entity và chỉ gọi `deleteAll()` khi toàn bộ namespace có thể được làm sạch.
