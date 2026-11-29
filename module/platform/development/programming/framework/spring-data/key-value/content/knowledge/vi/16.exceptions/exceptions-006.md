# Phân biệt kết quả rỗng hợp lệ với thao tác thất bại

Khi truy vấn bằng Spring Data KeyValue, không tìm thấy dữ liệu thường là một kết quả hợp lệ. Ví dụ, `findById(id)` trả về `Optional.empty()` nếu ID không tồn tại; `findAll()` hoặc một query method trả về danh sách rỗng nếu không có bản ghi phù hợp. Những kết quả này không phải ngoại lệ.

Một thao tác thất bại là tình huống khác: đầu vào không hợp lệ, cách gọi API sai, dữ liệu vi phạm quy tắc nghiệp vụ hoặc adapter gặp lỗi khi đọc/ghi store. Phân biệt hai nhóm giúp ứng dụng không biến “không có dữ liệu” thành lỗi hệ thống, cũng không che giấu lỗi hạ tầng bằng cách trả về danh sách rỗng.

## 1. Kết quả rỗng là một phần của hợp đồng truy vấn

Các API repository thể hiện rõ trường hợp không có dữ liệu:

| API | Khi không tìm thấy dữ liệu |
|---|---|
| `findById(id)` | Trả về `Optional.empty()` |
| `findAllById(ids)` | Trả về tập kết quả rỗng nếu không có ID nào khớp |
| `findAll()` | Trả về danh sách rỗng khi keyspace không có phần tử |
| Query method trả về `List<T>` | Trả về danh sách rỗng nếu không có bản ghi thỏa điều kiện |
| Query method trả về `Optional<T>` | Trả về `Optional.empty()` nếu không có kết quả |
| `count()` | Trả về `0` nếu không có bản ghi |

Ví dụ, tìm một sản phẩm theo ID:

~~~java
Optional<Product> result = productRepository.findById("p-404");

if (result.isEmpty()) {
    // Không có sản phẩm với ID này; đây là kết quả truy vấn bình thường.
}
~~~

Hoặc tìm sản phẩm đang được kích hoạt:

~~~java
List<Product> activeProducts = productRepository.findByActiveTrue();

if (activeProducts.isEmpty()) {
    // Không có sản phẩm nào thỏa điều kiện.
}
~~~

Caller có thể quyết định cách hiển thị kết quả, chẳng hạn trả về danh sách trống cho trang danh mục hoặc hiển thị thông báo “chưa có sản phẩm”. Không cần ném exception chỉ vì tập kết quả không có phần tử.

## 2. Phân biệt không tìm thấy với lỗi nghiệp vụ

Một kết quả không tìm thấy có thể là bình thường đối với một chức năng, nhưng lại là lỗi theo yêu cầu của chức năng khác.

Ví dụ:

- Trang danh sách sản phẩm chấp nhận danh sách rỗng.
- Trang chi tiết sản phẩm cần một sản phẩm cụ thể; nếu không có, use case có thể trả lỗi 404.
- Một lệnh cập nhật yêu cầu sản phẩm phải tồn tại; nếu không tìm thấy, tầng dịch vụ có thể từ chối lệnh.
- Một lệnh xóa có thể được thiết kế theo kiểu idempotent: gọi nhiều lần vẫn cho cùng trạng thái cuối.

Repository chỉ báo kết quả lưu trữ. Tầng dịch vụ quyết định ý nghĩa nghiệp vụ của kết quả đó.

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final ProductRepository products;

    public ProductQueryService(ProductRepository products) {
        this.products = products;
    }

    // Trường hợp không tìm thấy là hợp lệ; caller tự quyết định.
    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    // Use case yêu cầu bắt buộc phải có sản phẩm.
    public Product getRequired(String id) {
        return products.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    }

    public List<Product> findActive() {
        return products.findByActiveTrue();
    }
}
~~~

Exception nghiệp vụ có thể được định nghĩa riêng:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Không tìm thấy sản phẩm với ID: " + id);
    }
}
~~~

Cách này giữ cho repository API phản ánh đúng hợp đồng `Optional`, trong khi service diễn đạt rõ yêu cầu của use case. Không nên đổi mọi `Optional.empty()` thành exception ở tầng repository vì có thể có caller cần xử lý trường hợp không tồn tại như một nhánh bình thường.

## 3. Hành vi của thao tác xóa khi ID không tồn tại

Theo hợp đồng `CrudRepository`, `deleteById(id)` bỏ qua trường hợp không tìm thấy entity trong store. Vì vậy, việc gọi xóa một ID không tồn tại không mặc định là lỗi:

~~~java
productRepository.deleteById("p-404");
~~~

Nếu nghiệp vụ yêu cầu phải xác nhận bản ghi tồn tại trước khi xóa, tầng dịch vụ cần kiểm tra và chuyển thành lỗi nghiệp vụ:

~~~java
public void deleteRequired(String id) {
    Product product = products.findById(id)
        .orElseThrow(() -> new ProductNotFoundException(id));

    products.delete(product);
}
~~~

Ngược lại, nếu endpoint được thiết kế idempotent, có thể gọi `deleteById` trực tiếp và trả cùng trạng thái thành công dù bản ghi đã bị xóa trước đó. Hãy chọn hành vi theo hợp đồng API và use case, không dựa vào việc mong đợi repository tự ném lỗi.

Lưu ý rằng `deleteById` bỏ qua ID không tồn tại không có nghĩa mọi lỗi khi xóa đều bị bỏ qua. Nếu adapter không thể truy cập store, gặp lỗi mapping hoặc gặp lỗi hạ tầng, thao tác vẫn có thể thất bại và phát sinh exception.

## 4. Nhận diện các nhóm thao tác thất bại

Có thể phân loại lỗi theo nơi phát sinh và cách xử lý:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Đầu vào không hợp lệ | ID null, chuỗi rỗng, tham số sai định dạng | Kiểm tra ở biên ứng dụng hoặc service; trả lỗi validation |
| Vi phạm nghiệp vụ | Yêu cầu cập nhật sản phẩm không tồn tại | Ném exception nghiệp vụ rõ nghĩa |
| Dùng API sai | Truyền kiểu ID không phù hợp, gọi thao tác với tham số không hợp lệ | Sửa caller và kiểm thử hợp đồng API |
| Lỗi ánh xạ | Entity thiếu ID, metadata hoặc thuộc tính không thể chuyển đổi | Kiểm tra entity, mapping context và converter |
| Lỗi truy vấn | Query criteria không tương thích engine hoặc thuộc tính truy vấn sai | Kiểm tra QueryCreator, QueryEngine và adapter |
| Lỗi kho lưu trữ | Store không truy cập được, lỗi kết nối hoặc lỗi thao tác bên dưới | Xử lý như lỗi hạ tầng; ghi log và áp dụng retry có điều kiện |

Một ID hợp lệ nhưng không có bản ghi tương ứng là kết quả rỗng. Ngược lại, truyền ID `null` vào các API như `findById` hoặc `deleteById` vi phạm hợp đồng tham số và thường bị từ chối bằng `IllegalArgumentException`. Không được coi hai tình huống này là giống nhau.

Spring DAO cung cấp hệ thống `DataAccessException` để biểu diễn nhiều loại lỗi truy cập dữ liệu dưới dạng unchecked exception. Tùy adapter và cơ chế exception translation, lỗi cụ thể có thể được chuyển thành một subclass phù hợp hoặc thành ngoại lệ chưa phân loại. Không nên giả định mọi adapter KeyValue đều ném cùng một lớp exception cho cùng một tình huống.

## 5. Không chuyển lỗi hạ tầng thành kết quả rỗng

Một anti-pattern là bắt mọi exception rồi trả về danh sách rỗng:

~~~java
// Không nên: che giấu lỗi truy cập store.
public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (RuntimeException ex) {
        return List.of();
    }
}
~~~

Nếu Map adapter hoặc adapter bên ngoài gặp lỗi, caller sẽ tưởng rằng không có sản phẩm phù hợp. Điều này làm sai lệch dữ liệu hiển thị và khiến lỗi vận hành khó phát hiện.

Hãy để kết quả rỗng biểu thị đúng “truy vấn thành công nhưng không có dữ liệu”. Lỗi cần được giữ lại hoặc chuyển đổi ở ranh giới phù hợp:

~~~java
import org.springframework.dao.DataAccessException;

public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (DataAccessException ex) {
        // Ghi log theo correlation ID nếu có, sau đó chuyển tiếp lỗi.
        throw ex;
    }
}
~~~

Nếu tầng dịch vụ cần che giấu chi tiết kỹ thuật khỏi caller, có thể bọc lỗi hạ tầng bằng exception ứng dụng có nguyên nhân gốc:

~~~java
public class ProductStoreUnavailableException extends RuntimeException {

    public ProductStoreUnavailableException(Throwable cause) {
        super("Không thể truy cập kho sản phẩm", cause);
    }
}
~~~

~~~java
public List<Product> findActiveProducts() {
    try {
        return products.findByActiveTrue();
    } catch (DataAccessException ex) {
        throw new ProductStoreUnavailableException(ex);
    }
}
~~~

Chỉ chuyển đổi các lỗi mà service hiểu và có chính sách xử lý rõ ràng. Giữ nguyên cause để log và chẩn đoán. Không bắt `Exception` hoặc `RuntimeException` quá rộng nếu không thể phân biệt lỗi dự kiến với lỗi lập trình.

## 6. Xử lý kết quả Optional và query nhiều kết quả

Với truy vấn mong đợi tối đa một bản ghi, khai báo kiểu trả về thể hiện rõ cardinality:

~~~java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    Optional<Product> findByName(String name);

    List<Product> findByActiveTrue();
}
~~~

Trong ví dụ, giả sử nghiệp vụ bảo đảm `name` là duy nhất. Nếu `findByName` không có kết quả, caller nhận `Optional.empty()`. Nếu query thực tế khớp nhiều bản ghi trong khi method yêu cầu một kết quả duy nhất, Spring Data có thể phát sinh `IncorrectResultSizeDataAccessException`. Đây là tình huống khác với không tìm thấy.

Do đó, hãy chọn kiểu trả về dựa trên ràng buộc dữ liệu:

- Dùng `Optional<T>` khi nghiệp vụ bảo đảm tối đa một kết quả.
- Dùng `List<T>` khi có thể có nhiều kết quả.
- Nếu thuộc tính phải duy nhất, bảo đảm tính duy nhất ở thiết kế ID/keyspace hoặc kho lưu trữ nếu adapter hỗ trợ; không chỉ dựa vào tên method.

Với Map store, query có thể duyệt nhiều phần tử trong keyspace. Kiểu trả về `Optional` không tự tạo index hoặc ràng buộc unique.

## 7. Ánh xạ lỗi sang phản hồi API

Nếu ứng dụng cung cấp REST API, có thể chuyển exception nghiệp vụ thành HTTP status ở controller advice:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    public ApiError handleNotFound(ProductNotFoundException ex) {
        return new ApiError("PRODUCT_NOT_FOUND", ex.getMessage());
    }
}
~~~

DTO phản hồi lỗi có thể đơn giản:

~~~java
public record ApiError(String code, String message) {
}
~~~

Không nên trả chi tiết nội bộ của exception hạ tầng ra client, chẳng hạn tên host store, cấu trúc keyspace nội bộ hoặc stack trace. Có thể ghi log ở server và trả một mã lỗi ổn định để caller xử lý.

Đối với truy vấn danh sách, kết quả rỗng thường nên trả HTTP 200 cùng mảng rỗng. Đối với một tài nguyên được yêu cầu theo ID nhưng không tồn tại, service có thể ném `ProductNotFoundException` và controller advice chuyển thành HTTP 404. Hành vi cụ thể cần nhất quán với hợp đồng API của ứng dụng.

## 8. Kiểm thử để không nhầm kết quả rỗng với lỗi

Nên viết test cho cả nhánh không có dữ liệu và nhánh thao tác thất bại:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductQueryServiceTest {

    @Mock
    private ProductRepository products;

    @InjectMocks
    private ProductQueryService service;

    @Test
    void missingIdReturnsEmptyOptional() {
        when(products.findById("p-404")).thenReturn(Optional.empty());

        assertThat(service.find("p-404")).isEmpty();
    }

    @Test
    void requiredProductThrowsDomainException() {
        when(products.findById("p-404")).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.getRequired("p-404"))
            .isInstanceOf(ProductNotFoundException.class);
    }

    @Test
    void queryWithoutMatchesReturnsEmptyList() {
        when(products.findByActiveTrue()).thenReturn(List.of());

        List<Product> result = service.findActive();

        assertThat(result).isEmpty();
    }
}
~~~

Trong test thực tế, khởi tạo repository và service bằng test context hoặc fixture phù hợp với adapter. Bổ sung các trường hợp:

1. ID tồn tại: `findById` trả Optional có giá trị.
2. ID không tồn tại: `findById` trả Optional rỗng.
3. Query không khớp: danh sách rỗng, không có exception.
4. Use case yêu cầu entity: service ném exception nghiệp vụ khi không tìm thấy.
5. Xóa ID không tồn tại: xác nhận hành vi theo hợp đồng repository.
6. Adapter gặp lỗi: exception được truyền hoặc chuyển đổi, không bị biến thành kết quả rỗng.
7. Query duy nhất khớp nhiều bản ghi: xác nhận lỗi cardinality nếu method khai báo một kết quả.

Test cần phân biệt lỗi do fixture hoặc cấu hình test với lỗi truy cập store. Không dùng một danh sách rỗng cố định để giả lập mọi tình huống lỗi vì sẽ che khuất ranh giới cần kiểm tra.

## 9. Checklist lựa chọn hành vi

- [ ] Dùng `Optional.empty()` cho truy vấn một entity không có kết quả.
- [ ] Dùng danh sách rỗng cho query nhiều kết quả không khớp.
- [ ] Dùng `count() == 0` như kết quả hợp lệ khi store không có dữ liệu.
- [ ] Để service quyết định khi nào “không tìm thấy” trở thành lỗi nghiệp vụ.
- [ ] Xác định rõ thao tác xóa có cần idempotent hay phải báo not-found.
- [ ] Không bắt mọi exception rồi trả về `Optional.empty()` hoặc `List.of()`.
- [ ] Giữ lại nguyên nhân gốc khi chuyển đổi lỗi hạ tầng.
- [ ] Chọn Optional/List theo số lượng kết quả mà nghiệp vụ cho phép.
- [ ] Ánh xạ exception nghiệp vụ sang HTTP status ở biên API.
- [ ] Viết test riêng cho kết quả rỗng và thao tác thất bại.

Kết quả rỗng có nghĩa là truy vấn đã thực hiện thành công nhưng không có dữ liệu phù hợp. Exception có nghĩa là thao tác không thể hoàn thành theo hợp đồng hoặc quy tắc của ứng dụng. Giữ hai ý nghĩa này tách biệt giúp caller phản ứng đúng, đồng thời tránh che giấu lỗi thực sự của adapter hoặc kho lưu trữ.

## Tài liệu tham khảo

- [CrudRepository API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/repository/CrudRepository.html)
- [Spring Data Repository Core Concepts](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)
- [DataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html)
- [IncorrectResultSizeDataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/IncorrectResultSizeDataAccessException.html)

