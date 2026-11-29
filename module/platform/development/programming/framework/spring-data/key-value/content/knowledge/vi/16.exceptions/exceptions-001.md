# Phân biệt lỗi cấu hình, lỗi ánh xạ, lỗi truy vấn và lỗi kho lưu trữ

Trong `SPRING_DATA_KEY_VALUE`, entity được ánh xạ vào keyspace và được thao tác qua `KeyValueTemplate` hoặc repository. Một lời gọi repository có thể thất bại ở nhiều giai đoạn: ứng dụng chưa khởi tạo được repository, Spring Data không ánh xạ được entity, tên phương thức không tạo được query, hoặc adapter không thể đọc/ghi dữ liệu.

Phân biệt đúng nhóm lỗi giúp tìm nguyên nhân ở đúng tầng. Lỗi cấu hình thường xuất hiện khi Spring khởi động; lỗi ánh xạ có thể xuất hiện khi metadata được tạo hoặc khi chuyển đổi entity; lỗi query có thể xuất hiện lúc repository query được tạo hoặc lúc query chạy; lỗi kho lưu trữ thường xuất hiện khi adapter thực hiện thao tác. Không nên gom tất cả thành một lỗi “database” chung vì cách khắc phục và phản hồi cho caller khác nhau.

## 1. Nhìn lỗi theo giai đoạn thực thi

Luồng tổng quát khi gọi repository:

```text
Spring ApplicationContext
        |
        v
Repository scanning / bean creation
        |
        v
Entity metadata and mapping context
        |
        v
Repository query creation
        |
        v
Repository method invocation
        |
        v
KeyValueTemplate / KeyValueOperations
        |
        v
QueryEngine / KeyValueAdapter
        |
        v
Keyspace store
```

| Nhóm lỗi | Thời điểm thường gặp | Ví dụ nguyên nhân |
|---|---|---|
| Cấu hình | Khởi động ApplicationContext | Không tìm thấy bean, sai package repository, cấu hình adapter không tương thích |
| Ánh xạ | Tạo metadata hoặc đọc/ghi entity | Thiếu constructor phù hợp, property/ID không hợp lệ, không chuyển đổi được kiểu |
| Truy vấn | Tạo repository query hoặc thực thi query | Sai tên property, keyword không hỗ trợ, tham số không khớp, query engine không hiểu criteria |
| Kho lưu trữ/adapter | Khi thao tác dữ liệu | Lỗi kết nối, lỗi tài nguyên, vi phạm ràng buộc hoặc lỗi riêng của adapter |

Đây là cách phân loại theo vị trí phát sinh. Một exception có thể được bọc bởi exception khác khi đi qua Spring; hãy đọc cả chuỗi `cause` và stack trace để tìm lỗi gốc.

## 2. Lỗi cấu hình: repository hoặc adapter không khởi tạo được

Lỗi cấu hình thường làm ApplicationContext không khởi động. Khi đó, request chưa thể đi tới service sử dụng repository.

Các nguyên nhân thường gặp:

- Repository interface nằm ngoài package được `@EnableMapRepositories` hoặc cấu hình repository scan bao phủ.
- Chưa đăng ký `KeyValueTemplate`, `KeyValueOperations` hoặc adapter cần thiết.
- Ứng dụng có nhiều bean cùng vai trò và Spring không xác định được bean phù hợp.
- Query creator và query engine được tùy biến nhưng không tương thích.
- Cấu hình repository tham chiếu tới class hoặc package không tồn tại.

Các exception có thể thấy trong log gồm `BeanCreationException`, `NoSuchBeanDefinitionException`, `UnsatisfiedDependencyException` hoặc một exception cụ thể hơn nằm bên trong chuỗi nguyên nhân. Tên exception cho biết Spring không tạo được bean hoặc không thỏa dependency; nguyên nhân gốc thường nằm ở phần `Caused by` sâu hơn.

Ví dụ bật Map repositories:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.product.repository")
public class KeyValueConfiguration {
}
```

Nếu `ProductRepository` nằm trong `com.example.product.repositories` (có thêm chữ `s`), package scan trên không bao phủ repository đó. Kiểm tra package thực tế, vị trí cấu hình và log khởi tạo trước khi sửa code nghiệp vụ.

Ví dụ đăng ký template và adapter:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    public MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    public KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Ví dụ này minh họa việc đăng ký một adapter và template trong cùng context. Nếu ứng dụng đã có cấu hình Map repositories tự tạo các bean tương ứng, không thêm một bộ bean thứ hai một cách máy móc. Hãy xác định cấu hình nào đang sở hữu `KeyValueOperations` mà repository sử dụng.

**Cách xử lý:** sửa cấu hình hoặc dependency trước khi ứng dụng phục vụ request. Không bắt `BeanCreationException` trong controller để trả về một response nghiệp vụ; lỗi này cần được phát hiện ở giai đoạn khởi động và làm ứng dụng fail fast.

## 3. Lỗi ánh xạ: Spring Data không tạo hoặc chuyển đổi được entity

Spring Data cần metadata để biết ID, property và cách tạo entity. Lỗi ánh xạ có thể xuất hiện khi:

- Entity không có constructor phù hợp với dữ liệu được đọc.
- Constructor được chọn không thể nhận các giá trị đã ánh xạ.
- Property ID thiếu hoặc metadata không nhất quán.
- Kiểu dữ liệu lưu trong store không chuyển đổi được sang kiểu property của entity.
- Property lồng nhau hoặc kiểu tùy chỉnh không có converter phù hợp.

Một số exception liên quan gồm `MappingException`, `MappingInstantiationException` và các exception của Spring Conversion Service như `ConversionFailedException` hoặc `ConverterNotFoundException`. Không phải mọi lỗi ánh xạ đều có cùng class exception; class cụ thể phụ thuộc vào giai đoạn và thao tác chuyển đổi.

Ví dụ entity có ID và constructor rõ ràng:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }
}
```

`@Id` xác định property làm khóa. Constructor không tham số có thể hỗ trợ quá trình tạo entity trong các kiểu mapping sử dụng property access; constructor có tham số cho phép ứng dụng tạo entity một cách tường minh. Cách Spring Data chọn constructor phụ thuộc metadata, visibility và quy tắc mapping của phiên bản đang dùng.

Nếu store hoặc adapter lưu object trực tiếp (như Map adapter), một số vấn đề chuyển đổi có thể không xuất hiện giống adapter chuyển dữ liệu qua serializer hoặc driver. Tuy nhiên, metadata entity vẫn được dùng cho repository query và các thao tác mapping khác. Không suy luận rằng mọi adapter có cùng hành vi ánh xạ.

**Cách xử lý:** kiểm tra class entity, `@Id`, constructor, property type và converter. Tái hiện lỗi bằng một entity nhỏ và dữ liệu đầu vào cụ thể. Không đổi kiểu property chỉ để làm mất exception nếu điều đó phá vỡ hợp đồng dữ liệu.

## 4. Lỗi tạo truy vấn: tên phương thức không thể phân tích

Derived query được tạo từ tên phương thức repository. Ví dụ:

```java
public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByCategoryAndActive(String category, boolean active);
}
```

Spring Data phân tích `Category` và `Active` dựa trên property của `Product`. Nếu entity không có property tương ứng hoặc tên phương thức không đúng cú pháp, repository query có thể thất bại ngay trong quá trình khởi tạo.

Các exception có thể gặp:

- `PropertyReferenceException`: không phân giải được property được nhắc trong tên truy vấn.
- `QueryCreationException`: Spring Data không tạo được query cho repository method; exception này có thể bao bọc nguyên nhân chi tiết hơn.
- `IllegalArgumentException` hoặc exception liên quan tham số: giá trị hoặc cấu trúc đầu vào không phù hợp với query API đang được gọi.

Ví dụ sai:

```java
List<Product> findByCatagory(String category);
```

Nếu entity chỉ có `category`, `Catagory` là lỗi chính tả. Sửa thành:

```java
List<Product> findByCategory(String category);
```

Một số lỗi query khác không nằm ở chính tả:

- Dùng `Optional<Product>` cho điều kiện có thể khớp nhiều entity.
- Khai báo số tham số không tương ứng với số điều kiện.
- Dùng keyword mà query creator hoặc adapter không hỗ trợ.
- Dùng `OrderBy` với property không tồn tại.
- Tùy biến query creator nhưng query engine không xử lý được loại criteria được tạo ra.

**Cách xử lý:** xác định lỗi xảy ra khi repository được tạo hay khi method được gọi. Nếu lỗi xảy ra lúc khởi động, xem `QueryCreationException` và nguyên nhân sâu nhất. Nếu xảy ra lúc chạy, kiểm tra tham số, kiểu trả về, keyword và khả năng thực thi của adapter.

## 5. Lỗi thực thi truy vấn: query hợp lệ nhưng không chạy được

Một derived query có thể được phân tích thành công nhưng thất bại khi thực thi. Ví dụ, query creator tạo criteria hợp lệ theo cú pháp nhưng query engine hoặc adapter đang cấu hình không hỗ trợ kiểu criteria hay toán tử đó.

Các nguyên nhân có thể gồm:

- Query engine không hỗ trợ loại criteria do query creator sinh ra.
- Property có kiểu dữ liệu không phù hợp với toán tử so sánh.
- Adapter không hỗ trợ thao tác hoặc điều kiện mà query yêu cầu.
- Dữ liệu chứa giá trị không tương thích với phép so sánh hoặc conversion.
- Query yêu cầu sort, paging hoặc nested property mà implementation không hỗ trợ như mong đợi.

Ví dụ repository:

```java
List<Product> findByPriceGreaterThan(long minPrice);
```

Nếu adapter không hỗ trợ toán tử `GreaterThan` cho kiểu property đang dùng, lỗi có thể xuất hiện ở giai đoạn thực thi dù tên phương thức được phân tích thành công. Hãy xác minh toán tử cụ thể với query creator và adapter; không coi toàn bộ keyword Spring Data Commons là được hỗ trợ đồng nhất bởi mọi store.

Một trường hợp khác là tùy biến query creator:

```text
QueryCreator -> tạo Predicate criteria
QueryEngine  -> phải có khả năng đánh giá Predicate
```

Nếu query creator tạo `Predicate` nhưng query engine chỉ hiểu dạng criteria khác, cặp cấu hình này không tương thích. Sửa query creator/query engine thành một cặp có thể làm việc cùng nhau.

**Cách xử lý:** tách lỗi tạo query khỏi lỗi chạy query bằng cách kiểm tra log khởi động và stack trace tại thời điểm gọi method. Dùng một truy vấn tối giản, một entity mẫu và một toán tử để xác định giới hạn adapter.

## 6. Lỗi kho lưu trữ và adapter

Khi query hoặc thao tác CRUD đi tới adapter, lỗi có thể xuất phát từ store bên dưới. Với một adapter kết nối hệ thống bên ngoài, các nguyên nhân có thể gồm mất kết nối, timeout, xác thực thất bại, hết tài nguyên hoặc vi phạm ràng buộc. Với Map adapter trong bộ nhớ, lỗi thường liên quan đến cấu trúc Map, kiểu dữ liệu, truy cập đồng thời hoặc thao tác không được hỗ trợ.

Spring DAO cung cấp hệ exception `DataAccessException` để biểu diễn nhiều loại lỗi truy cập dữ liệu. Một số subclass thường gặp trong các store có hỗ trợ tương ứng:

| Exception | Ý nghĩa tổng quát |
|---|---|
| `DataAccessResourceFailureException` | Tài nguyên cần cho thao tác dữ liệu bị lỗi |
| `TransientDataAccessResourceException` | Lỗi tài nguyên có tính tạm thời theo phân loại exception |
| `DataIntegrityViolationException` | Vi phạm ràng buộc toàn vẹn dữ liệu |
| `DuplicateKeyException` | Vi phạm ràng buộc khóa trùng |
| `InvalidDataAccessApiUsageException` | API truy cập dữ liệu được dùng không đúng cách |

Đây là các loại exception trong hệ Spring DAO, không phải cam kết rằng mọi `KeyValueAdapter` đều ném đúng subclass đó. Adapter cụ thể có thể ném `DataAccessException`, exception riêng của driver hoặc runtime exception khác. Kiểm tra tài liệu và hành vi của adapter đang dùng.

Ví dụ một service có thể bắt lỗi truy cập dữ liệu ở ranh giới nghiệp vụ:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product save(Product product) {
        try {
            return repository.save(product);
        } catch (DataAccessException ex) {
            throw new ProductStoreException(
                    "Không thể lưu sản phẩm vào key-value store", ex
            );
        }
    }
}
```

Exception nghiệp vụ giữ nguyên nguyên nhân:

```java
public class ProductStoreException extends RuntimeException {

    public ProductStoreException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Không bắt `DataAccessException` chỉ để ghi log rồi tiếp tục như thể thao tác đã thành công. Nếu chuyển thành exception nghiệp vụ, hãy giữ `cause` để log và chẩn đoán vẫn thấy được exception gốc.

## 7. Exception translation hoạt động ở đâu?

Spring DAO định nghĩa `DataAccessException` là unchecked exception để tầng gọi không phải phụ thuộc vào exception riêng của một nhà cung cấp dữ liệu. Cơ chế exception translation có thể chuyển exception đặc thù của công nghệ lưu trữ sang hệ exception Spring khi adapter và cấu hình hỗ trợ.

Trong Spring Data repository, lời gọi đi qua repository proxy và các interceptor do Spring Data/Spring Framework thiết lập. Tuy nhiên, không nên giả định mọi runtime exception từ bất kỳ adapter nào đều tự động được chuyển thành `DataAccessException`. Một adapter tự viết có thể cần chủ động ném exception thuộc hệ Spring DAO hoặc cung cấp cơ chế translation thích hợp.

Với adapter tùy biến, nên thống nhất hợp đồng lỗi:

- Lỗi tài nguyên/tạm thời được biểu diễn đủ rõ để tầng trên cân nhắc retry.
- Lỗi dữ liệu hoặc vi phạm ràng buộc không bị nhầm thành lỗi tạm thời.
- Lỗi dùng API sai được phát hiện sớm và có thông tin thao tác/property liên quan.
- Exception gốc được giữ làm `cause` khi chuyển đổi.

## 8. Xử lý lỗi tại đúng tầng

Mỗi tầng có trách nhiệm khác nhau:

| Tầng | Nên xử lý |
|---|---|
| Cấu hình ứng dụng | Bean thiếu, repository scan sai, cấu hình creator/engine sai; fail fast khi khởi động |
| Mapping/entity | ID, constructor, property type, converter và metadata |
| Repository/query | Property name, keyword, tham số, kiểu trả về và criteria |
| Service | Chuyển lỗi kỹ thuật thành lỗi nghiệp vụ có ý nghĩa; quyết định retry nếu phù hợp |
| API/controller | Ánh xạ lỗi nghiệp vụ sang HTTP status và response nhất quán |

Ví dụ exception handler cho lỗi nghiệp vụ:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            ProductNotFoundException ex
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                ex.getMessage()
        );
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(ProductStoreException.class)
    public ResponseEntity<ProblemDetail> handleStoreFailure(
            ProductStoreException ex
    ) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "Không thể hoàn tất thao tác dữ liệu"
        );
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(problem);
    }
}
```

Ví dụ dùng `ProblemDetail` của Spring Framework 6+. Với phiên bản cũ hơn, có thể trả về DTO lỗi riêng. Không trả stack trace, tên lớp nội bộ, thông tin kết nối hoặc dữ liệu nhạy cảm trong response cho client; thông tin chi tiết nên nằm trong log có kiểm soát.

Không ánh xạ mọi `DataAccessException` thành `404`. `404` có nghĩa entity hoặc tài nguyên nghiệp vụ không tồn tại; lỗi store có thể là sự cố hạ tầng hoặc lỗi thao tác và cần status phù hợp với hợp đồng API.

## 9. Khi nào nên retry?

Retry chỉ phù hợp với lỗi có khả năng tạm thời và thao tác có thể thực hiện lại an toàn. Ví dụ, một lỗi tài nguyên tạm thời có thể được xem xét retry nếu adapter phân loại rõ và thao tác có tính idempotent.

Không retry máy móc các trường hợp sau:

- Lỗi cấu hình hoặc thiếu bean: khởi động lại với cùng cấu hình không sửa được nguyên nhân.
- Lỗi mapping: entity hoặc converter vẫn không hợp lệ.
- Lỗi tạo query: tên property hoặc query method vẫn sai.
- Lỗi vi phạm ràng buộc: gửi lại cùng dữ liệu thường vẫn thất bại.
- Thao tác ghi không idempotent: retry có thể tạo bản ghi trùng hoặc thực hiện hành động nhiều lần.

Nếu retry, cần có giới hạn số lần, backoff, jitter khi phù hợp và log số lần thử. Cơ chế transaction, rollback và retry cụ thể phụ thuộc adapter; không mặc định Map adapter cung cấp semantics giống một cơ sở dữ liệu giao dịch.

## 10. Quy trình chẩn đoán một exception

Khi repository method thất bại, thực hiện theo thứ tự:

1. **Xác định thời điểm:** lỗi xảy ra khi ApplicationContext khởi động, khi repository được tạo hay khi method được gọi?
2. **Đọc exception ngoài cùng và `Caused by`:** tìm exception gốc, không chỉ nhìn message đầu tiên.
3. **Xác định tầng:** bean/configuration, mapping context, query creation, query execution hay adapter/store.
4. **Thu nhỏ ví dụ:** dùng một entity, một keyspace, một ID và một query đơn giản để tái hiện.
5. **Kiểm tra metadata:** `@Id`, `@KeySpace`, tên property, constructor và converter.
6. **Kiểm tra query:** method name, keyword, số lượng/kiểu tham số, query creator và query engine.
7. **Kiểm tra adapter:** thao tác được hỗ trợ, cấu trúc dữ liệu, trạng thái tài nguyên và exception contract.
8. **Chọn nơi xử lý:** cấu hình được sửa khi khởi động; lỗi nghiệp vụ được xử lý ở service/API; lỗi kỹ thuật được giữ nguyên cause và log đúng mức.
9. **Chỉ retry khi an toàn:** xác định tính tạm thời và idempotency trước khi thử lại.

## 11. Những lỗi xử lý thường gặp

**Bắt `Exception` quanh mọi lời gọi repository.** Cách này che mất nhóm lỗi và làm khó việc phân loại. Chỉ bắt exception mà tầng hiện tại có thể xử lý có ý nghĩa.

**Chỉ log message, bỏ qua cause.** Message ngoài cùng có thể chỉ nói “query creation failed”. Giữ stack trace và chuỗi nguyên nhân để tìm property, converter hoặc adapter gây lỗi.

**Trả `404` cho lỗi kho lưu trữ.** Thiếu entity và không truy cập được store là hai tình huống khác nhau. Phân loại theo exception nghiệp vụ và exception kỹ thuật.

**Retry lỗi không thể phục hồi bằng retry.** Lỗi cấu hình, mapping hoặc query không tự biến mất sau một khoảng chờ. Sửa nguyên nhân thay vì lặp lại thao tác.

**Giả định mọi adapter ném cùng exception.** Adapter có thể có exception contract riêng. Kiểm tra loại exception thực tế và chuẩn hóa ở ranh giới adapter nếu cần.

**Cho rằng mọi thao tác có transaction.** Khả năng transaction, rollback và isolation phụ thuộc adapter. Không dựa vào semantics của một store khác khi dùng Map hoặc adapter tùy biến.

## 12. Checklist trước khi phát hành

- Repository scan và bean `KeyValueOperations`/adapter được cấu hình rõ ràng.
- Entity có `@Id`, keyspace và constructor/property mapping phù hợp.
- Derived query tham chiếu property tồn tại và dùng keyword được adapter hỗ trợ.
- Kiểu trả về phù hợp với số lượng kết quả có thể có.
- Lỗi cấu hình được phát hiện khi khởi động.
- Service phân biệt lỗi nghiệp vụ với lỗi kỹ thuật.
- Exception chuyển đổi giữ nguyên `cause`.
- API không làm lộ stack trace hoặc chi tiết hạ tầng.
- Retry chỉ áp dụng cho lỗi tạm thời và thao tác an toàn khi lặp lại.
- Hành vi transaction, rollback và consistency đã được xác minh trên adapter thực tế.

Khi phân loại lỗi theo tầng, ta có thể sửa đúng nguyên nhân: cấu hình để ứng dụng khởi động, mapping để entity được hiểu đúng, query để điều kiện được tạo và thực thi đúng, hoặc adapter/store để thao tác dữ liệu thành công. Service và API sau đó chỉ cần chuyển những lỗi còn lại thành phản hồi phù hợp với nghiệp vụ.
