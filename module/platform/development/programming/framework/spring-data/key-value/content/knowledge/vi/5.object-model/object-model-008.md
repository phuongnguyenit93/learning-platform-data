# Thiết kế ranh giới dữ liệu và kiểm tra hợp lệ ở tầng dịch vụ

Trong ứng dụng dùng Spring Data KeyValue, repository giúp lưu và đọc entity theo keyspace và ID. Tuy nhiên, repository không nên trở thành nơi quyết định toàn bộ dữ liệu đầu vào nào được chấp nhận. Một thiết kế rõ ràng tách dữ liệu đi qua biên ứng dụng, quy tắc nghiệp vụ và mô hình được lưu trữ.

Ví dụ với chức năng tạo sản phẩm, dữ liệu từ HTTP request hoặc một message bên ngoài nên được chuyển thành command/DTO. Tầng dịch vụ kiểm tra dữ liệu và quy tắc nghiệp vụ, sau đó tạo entity hợp lệ rồi gọi repository. Cách tổ chức này giúp cùng một quy tắc được áp dụng khi thao tác đến từ REST API, tác vụ nền, message consumer hoặc một luồng xử lý khác.

## 1. Xác định các ranh giới dữ liệu

Có thể chia luồng xử lý thành bốn phần:

1. **Biên tiếp nhận:** nhận dữ liệu từ bên ngoài và chuyển thành command hoặc DTO. Dữ liệu này phản ánh cấu trúc giao tiếp, không nhất thiết trùng với entity.
2. **Tầng dịch vụ:** xác thực dữ liệu đầu vào, áp dụng quy tắc nghiệp vụ, kiểm tra quyền và điều phối các thao tác cần thiết.
3. **Entity:** biểu diễn trạng thái miền cần lưu. Entity bảo vệ các bất biến quan trọng để không thể tạo ra trạng thái vô nghĩa qua những đường gọi hợp lệ của miền.
4. **Repository và adapter:** thực hiện lưu, tìm và xóa dữ liệu theo hợp đồng Spring Data KeyValue. Chúng là ranh giới truy cập kho lưu trữ.

~~~mermaid
flowchart TD
    A[HTTP / Message / Job] --> B[Command DTO]
    B --> C[Tầng dịch vụ]
    C --> D[Bean Validation]
    D --> E[Quy tắc nghiệp vụ]
    E --> F[Entity hợp lệ]
    F --> G[ProductRepository]
    G --> H[KeyValueTemplate / Adapter]
    H --> I[(Keyspace và Map hoặc store khác)]
~~~

Không nên dùng entity làm request model chỉ vì entity có các trường giống dữ liệu gửi lên. Request có thể chứa trường chỉ dành cho giao tiếp, trong khi entity có trạng thái nội bộ hoặc các thuộc tính không được phép để client điều khiển. DTO riêng giúp giới hạn dữ liệu bên ngoài có thể thay đổi.

## 2. Entity KeyValue biểu diễn dữ liệu được quản lý

Spring Data KeyValue dùng `@KeySpace` để xác định nhóm dữ liệu và `@Id` để đánh dấu định danh của entity. Cặp keyspace và ID xác định vị trí của một đối tượng trong mô hình lưu trữ.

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
    }

    public Product(String id, String name, BigDecimal price) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ID không được để trống");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Tên sản phẩm không được để trống");
        }
        if (price == null || price.signum() <= 0) {
            throw new IllegalArgumentException("Giá sản phẩm phải lớn hơn 0");
        }

        this.id = id.trim();
        this.name = name.trim();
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

Constructor kiểm tra các bất biến tối thiểu của Product. Đây là lớp bảo vệ miền: nếu một luồng code khác tạo Product mà bỏ qua command hoặc tầng dịch vụ, entity vẫn từ chối một số trạng thái không hợp lệ.

Các kiểm tra trong entity nên tập trung vào những điều kiện luôn đúng đối với chính entity, chẳng hạn ID không rỗng, tên không rỗng và giá phải dương. Quy tắc phụ thuộc vào ngữ cảnh của một use case, quyền của người gọi hoặc trạng thái của nhiều entity thường thuộc tầng dịch vụ.

Repository có thể khai báo bằng `KeyValueRepository`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Repository cung cấp thao tác lưu và truy xuất. Nó không tự quyết định một request có hợp lệ theo nghiệp vụ hay không.

## 3. Command DTO mô tả dữ liệu đầu vào

Command mô tả ý định mà người gọi muốn thực hiện. Ví dụ tạo sản phẩm chỉ cần ID, tên và giá:

~~~java
import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateProductCommand(
    @NotBlank
    String id,

    @NotBlank
    @Size(max = 120)
    String name,

    @NotNull
    @DecimalMin("0.01")
    BigDecimal price
) {
}
~~~

Các annotation mô tả quy tắc dữ liệu:

- `@NotBlank` yêu cầu chuỗi có ít nhất một ký tự không phải khoảng trắng.
- `@Size(max = 120)` giới hạn độ dài tên.
- `@NotNull` yêu cầu có giá trị.
- `@DecimalMin("0.01")` yêu cầu giá trị thập phân tối thiểu là 0,01.

Các annotation này là metadata cho Bean Validation. Chúng chỉ được thực thi khi có một thành phần gọi bộ máy validation, ví dụ `Validator.validate(...)`, hoặc khi một điểm tích hợp được cấu hình để kích hoạt validation. Chỉ đặt annotation lên record hoặc entity không có nghĩa mọi lần lưu repository sẽ tự động được kiểm tra.

## 4. Thực hiện validation tại tầng dịch vụ

Tầng dịch vụ là nơi phù hợp để bảo vệ use case khỏi dữ liệu không hợp lệ từ nhiều loại caller. Ví dụ dưới đây inject Jakarta `Validator`, kiểm tra command trước khi tạo entity và lưu:

~~~java
import java.util.HashSet;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;
    private final Validator validator;

    public ProductService(
            ProductRepository products,
            Validator validator) {
        this.products = products;
        this.validator = validator;
    }

    public Product create(CreateProductCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("Command không được null");
        }

        Set<ConstraintViolation<CreateProductCommand>> violations =
            validator.validate(command);

        if (!violations.isEmpty()) {
            Set<ConstraintViolation<?>> allViolations =
                new HashSet<>(violations);
            throw new ConstraintViolationException(allViolations);
        }

        String id = command.id().trim();

        if (products.existsById(id)) {
            throw new IllegalStateException(
                "Sản phẩm đã tồn tại với ID: " + id);
        }

        Product product = new Product(
            id,
            command.name().trim(),
            command.price()
        );

        return products.save(product);
    }
}
~~~

Cần có một Bean Validation provider trên classpath và một bean `Validator` để inject. Với ứng dụng Spring Boot, có thể dùng starter validation tương ứng với phiên bản Boot đang sử dụng. Trong ứng dụng Spring thuần, hãy cấu hình provider và validator theo nền tảng Jakarta Validation của dự án.

Trong ví dụ, tầng dịch vụ thực hiện ba việc theo thứ tự:

1. Từ chối command null.
2. Chạy Bean Validation và từ chối command có constraint violation.
3. Kiểm tra quy tắc use case là ID chưa tồn tại, sau đó tạo entity và lưu.

Kiểm tra `existsById` giúp trả lỗi dễ hiểu trong trường hợp thông thường. Tuy nhiên, thao tác kiểm tra rồi lưu không tự tạo ra ràng buộc duy nhất nguyên tử. Hai request đồng thời có thể cùng thấy ID chưa tồn tại rồi cùng ghi. Nếu tính duy nhất là yêu cầu bắt buộc trong môi trường nhiều luồng hoặc nhiều instance, cần cơ chế bảo đảm nguyên tử ở kho lưu trữ hoặc cơ chế điều phối phù hợp; không dựa riêng vào bước kiểm tra này.

## 5. Phân chia loại quy tắc

Không phải mọi quy tắc đều nên đặt ở cùng một chỗ. Bảng sau giúp chọn nơi kiểm tra:

| Loại quy tắc | Ví dụ | Vị trí phù hợp |
|---|---|---|
| Hình thức dữ liệu | Tên không rỗng, độ dài tối đa, giá có định dạng hợp lệ | DTO/command bằng Bean Validation |
| Quy tắc use case | ID phải chưa được sử dụng khi tạo mới | Tầng dịch vụ, phối hợp với bảo đảm nguyên tử của store nếu cần |
| Bất biến entity | Product luôn có ID, tên và giá dương | Constructor hoặc phương thức nghiệp vụ của entity |
| Quyền truy cập | Người gọi có quyền sửa sản phẩm trong phạm vi quản lý | Tầng dịch vụ hoặc cơ chế authorization phù hợp |
| Ràng buộc lưu trữ | Định danh duy nhất, giao dịch, tính nguyên tử | Adapter/kho lưu trữ nếu hỗ trợ; phải kiểm tra giới hạn thực tế |

Ví dụ, `@NotBlank` phù hợp để kiểm tra tên không rỗng trước khi thực hiện use case. Nhưng quy tắc “người dùng này chỉ được sửa sản phẩm thuộc cửa hàng của họ” cần thông tin người dùng và ngữ cảnh nghiệp vụ, vì vậy không thể chỉ diễn đạt bằng một annotation trên entity.

Một số quy tắc có thể xuất hiện ở nhiều lớp với mục đích khác nhau. DTO giúp trả lỗi đầu vào sớm; entity bảo vệ bất biến ngay cả khi được tạo từ một đường code khác. Việc lặp lại có chủ đích này không nên biến thành nhiều bản sao của toàn bộ quy tắc nghiệp vụ ở controller, service và repository.

## 6. Validation ở controller và service

Trong ứng dụng web, controller có thể dùng `@Valid` để kiểm tra request body trước khi gọi service:

~~~java
import jakarta.validation.Valid;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Product create(
            @Valid @RequestBody CreateProductCommand command) {
        return products.create(command);
    }
}
~~~

Validation tại controller hữu ích vì request không hợp lệ có thể bị từ chối ngay ở biên HTTP. Tuy nhiên, service cũng có thể được gọi từ message consumer, scheduler, test hoặc một service khác. Vì vậy, nếu yêu cầu use case là mọi đầu vào đều phải được kiểm tra, hãy bảo vệ tại service hoặc thiết lập một cơ chế method validation tương đương cho tất cả caller.

Hai cách gọi validation thường gặp:

- Gọi trực tiếp `Validator.validate(command)` trong service như ví dụ trước. Cách này tường minh và không phụ thuộc proxy method validation.
- Dùng method validation với `@Validated` trên bean và `@Valid` trên tham số, cùng hạ tầng method validation được cấu hình. Cách này thuận tiện khi muốn khai báo constraint ngay trên chữ ký phương thức, nhưng cần hiểu cách Spring proxy áp dụng validation.

Không nên giả định `@Valid` trên controller sẽ tự động chạy lại khi service được gọi từ nơi khác. Cũng không nên dựa vào annotation trên entity để kết luận `repository.save(entity)` chắc chắn đã kiểm tra Bean Validation.

## 7. Ánh xạ kết quả ra khỏi entity

Entity là mô hình lưu trữ và nghiệp vụ. Khi trả dữ liệu qua API, có thể tạo response DTO để kiểm soát trường nào được công bố:

~~~java
import java.math.BigDecimal;

public record ProductView(
    String id,
    String name,
    BigDecimal price
) {
}
~~~

Service hoặc mapper chuyển entity thành response:

~~~java
public ProductView toView(Product product) {
    return new ProductView(
        product.getId(),
        product.getName(),
        product.getPrice()
    );
}
~~~

Cách này tránh để cấu trúc lưu trữ trở thành hợp đồng API ngoài ý muốn. Khi entity bổ sung trường nội bộ, API không tự động công khai trường đó. Khi API thay đổi, không nhất thiết phải đổi cách lưu trữ.

Với hệ thống có dữ liệu cũ hoặc nhiều phiên bản ứng dụng cùng ghi vào một kho, cũng cần xem dữ liệu đọc lên có tuân thủ bất biến hiện tại hay không. Validation ở thời điểm nhận request không sửa được bản ghi cũ đã lưu trước đó. Có thể cần kiểm tra dữ liệu khi đọc, viết quy trình migration hoặc xử lý bản ghi lỗi theo chính sách rõ ràng.

## 8. Checklist thiết kế ranh giới dữ liệu

- [ ] Xác định dữ liệu nào đến từ bên ngoài và tạo command/DTO riêng cho use case.
- [ ] Dùng Bean Validation cho các điều kiện hình thức như bắt buộc, độ dài và miền giá trị.
- [ ] Bảo vệ quy tắc nghiệp vụ và điều phối thao tác ở tầng dịch vụ.
- [ ] Đặt bất biến luôn đúng của entity trong constructor hoặc phương thức nghiệp vụ.
- [ ] Giữ repository tập trung vào thao tác lưu trữ theo keyspace và ID.
- [ ] Không mặc định `repository.save()` tự chạy Bean Validation.
- [ ] Kiểm tra giới hạn đồng thời của adapter nếu quy tắc cần bảo đảm nguyên tử.
- [ ] Ánh xạ entity sang response DTO khi đưa dữ liệu ra ngoài.
- [ ] Có chiến lược xử lý dữ liệu cũ không còn hợp lệ.

Khi ranh giới được phân chia rõ, Spring Data KeyValue đảm nhiệm việc lưu và truy xuất entity, còn tầng dịch vụ kiểm soát dữ liệu nào được phép đi vào use case. Entity giữ các bất biến cốt lõi, giúp trạng thái lưu trữ nhất quán hơn dù ứng dụng có nhiều đường tiếp nhận dữ liệu.

