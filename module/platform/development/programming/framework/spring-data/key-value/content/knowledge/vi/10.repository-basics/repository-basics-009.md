# Xử lý giá trị trả về, đối tượng không tồn tại và thứ tự kết quả

Repository của Spring Data KeyValue giúp ứng dụng thao tác với entity qua một hợp đồng thống nhất. Tuy nhiên, mỗi phương thức có kiểu trả về và ý nghĩa riêng: `findById` trả về `Optional`, `findAll` trả về `Iterable`, còn các thao tác xóa thường không trả về entity. Ngoài ra, một truy vấn có thể không tìm thấy kết quả, tìm thấy nhiều kết quả hoặc trả về dữ liệu theo thứ tự không xác định.

Khi viết service hoặc API, cần xử lý rõ ba việc: diễn giải đúng giá trị trả về, xác định hành vi khi entity không tồn tại và chỉ dựa vào thứ tự kết quả khi thứ tự đó đã được yêu cầu rõ ràng. Những quy tắc này đặc biệt quan trọng với Map-backed repository, vì thứ tự duyệt Map không phải là thứ tự nghiệp vụ.

## 1. Repository và hợp đồng kiểu trả về

Một repository cơ bản có thể kế thừa `CrudRepository`:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

Hai tham số generic lần lượt là kiểu entity và kiểu ID. `CrudRepository` định nghĩa các thao tác cơ bản, trong đó kiểu trả về giúp người gọi hiểu kết quả:

| Phương thức | Kiểu trả về | Ý nghĩa |
|---|---|---|
| `save(entity)` | `S` | Entity được lưu |
| `saveAll(entities)` | `Iterable<S>` | Các entity được lưu |
| `findById(id)` | `Optional<T>` | Có hoặc không có entity mang ID đó |
| `existsById(id)` | `boolean` | ID có tồn tại hay không |
| `findAll()` | `Iterable<T>` | Các entity hiện có |
| `findAllById(ids)` | `Iterable<T>` | Các entity tìm thấy trong tập ID được yêu cầu |
| `count()` | `long` | Số entity hiện có |
| `deleteById(id)` | `void` | Yêu cầu xóa theo ID |
| `delete(entity)` | `void` | Yêu cầu xóa entity |

Đừng coi mọi phương thức đọc đều trả về một collection có thể truy cập theo chỉ số. `Iterable` chỉ cam kết khả năng duyệt; nếu cần sắp xếp, lấy phần tử theo vị trí hoặc xử lý bằng Stream, service có thể chuyển kết quả sang `List`.

## 2. Xử lý Optional khi tìm theo ID

`findById` không trả về `null` trực tiếp. Phương thức trả về `Optional<Product>` để biểu đạt hai trường hợp: có entity hoặc không tìm thấy entity.

```java
Optional<Product> result = repository.findById("p-100");

if (result.isPresent()) {
    Product product = result.get();
    System.out.println(product.getName());
} else {
    System.out.println("Không tìm thấy sản phẩm");
}
```

Không gọi `get()` trước khi xác nhận Optional có giá trị. Trong code nghiệp vụ, các phương thức của Optional thường giúp diễn đạt ý định ngắn gọn hơn:

```java
public Product findOrNull(String id) {
    return repository.findById(id).orElse(null);
}

public Product requireProduct(String id) {
    return repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
}
```

`orElse(null)` chỉ phù hợp khi hợp đồng của phương thức gọi cho phép kết quả `null`. Với service cần một sản phẩm bắt buộc phải tồn tại, `orElseThrow` giúp chuyển trường hợp thiếu dữ liệu thành lỗi nghiệp vụ rõ ràng.

Ví dụ exception riêng:

```java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Không tìm thấy sản phẩm với ID: " + id);
    }
}
```

Ở tầng web, exception này có thể được ánh xạ thành HTTP `404 Not Found` bằng `@ExceptionHandler` hoặc cơ chế xử lý lỗi chung của ứng dụng. Tầng repository chỉ thông báo rằng không có entity; tầng service/controller quyết định ý nghĩa nghiệp vụ và phản hồi phù hợp.

## 3. Chọn hành vi khi entity không tồn tại

Không phải trường hợp thiếu entity nào cũng là lỗi. Hành vi cần phụ thuộc vào mục đích của thao tác:

| Nghiệp vụ | Hành vi thường phù hợp |
|---|---|
| Xem chi tiết theo ID | Trả về `404` hoặc kết quả không có dữ liệu |
| Cập nhật theo ID | Báo lỗi không tìm thấy trước khi cập nhật |
| Xóa theo ID | Xác định rõ xóa lặp lại là thành công hay cần báo không tìm thấy |
| Tìm kiếm danh sách | Trả về collection rỗng khi không có kết quả |
| Kiểm tra điều kiện tồn tại | Dùng `existsById` nếu chỉ cần câu trả lời đúng/sai |

Ví dụ cập nhật cần entity tồn tại:

```java
public Product changePrice(String id, long newPrice) {
    Product product = repository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));

    product.setPrice(newPrice);
    return repository.save(product);
}
```

Đoạn code không tạo sản phẩm mới khi ID không tồn tại. Đây là lựa chọn phù hợp khi nghiệp vụ yêu cầu cập nhật một sản phẩm đã có. Nếu yêu cầu là *upsert* (có thì cập nhật, chưa có thì tạo), hãy thể hiện hành vi đó rõ ràng trong service thay vì vô tình dựa vào cách adapter xử lý một lệnh lưu.

Với xóa, `deleteById` trả về `void`, vì vậy người gọi không thể biết từ giá trị trả về rằng có entity đã bị xóa hay không. Nếu nghiệp vụ cần phân biệt hai trường hợp, có thể kiểm tra trước:

```java
public boolean deleteIfPresent(String id) {
    Optional<Product> product = repository.findById(id);
    if (product.isEmpty()) {
        return false;
    }

    repository.delete(product.get());
    return true;
}
```

Kiểm tra rồi xóa là hai thao tác riêng. Nếu nhiều luồng có thể thay đổi cùng dữ liệu, entity có thể bị xóa sau lần kiểm tra hoặc thay đổi trước lệnh xóa. Vì vậy, giá trị `true` ở ví dụ thể hiện rằng service đã tìm thấy entity và gửi yêu cầu xóa; nó không phải một bảo đảm giao dịch nguyên tử cho mọi adapter.

## 4. Kết quả rỗng khi tìm kiếm nhiều entity

Với truy vấn có thể trả về nhiều entity, nên dùng `Iterable<T>`, `Collection<T>` hoặc kiểu collection phù hợp với hợp đồng repository. Khi không có kết quả, cách xử lý thông thường là duyệt một collection rỗng, thay vì ném lỗi “không tìm thấy” như truy vấn chi tiết.

Ví dụ repository khai báo truy vấn theo trạng thái:

```java
public interface ProductRepository
        extends CrudRepository<Product, String> {

    Iterable<Product> findByStatus(String status);
}
```

Service có thể trả nguyên tập kết quả:

```java
public Iterable<Product> findActiveProducts() {
    return repository.findByStatus("ACTIVE");
}
```

Nếu không có sản phẩm `ACTIVE`, kết quả là tập rỗng. Ở API danh sách, trả về HTTP `200 OK` cùng mảng rỗng thường phù hợp hơn `404`, vì tài nguyên danh sách vẫn tồn tại dù hiện không có phần tử phù hợp.

Nếu phương thức truy vấn được khai báo trả về `Optional<Product>`, điều đó thể hiện rằng nghiệp vụ mong đợi tối đa một kết quả. Không có kết quả thì Optional rỗng; nếu truy vấn thực tế khớp nhiều entity, Spring Data có thể báo `IncorrectResultSizeDataAccessException`. Chỉ dùng kiểu trả về đơn trị khi tính duy nhất được bảo đảm bởi dữ liệu hoặc quy tắc nghiệp vụ.

## 5. Hiểu đúng findAllById

`findAllById(ids)` nhận một tập ID và trả về các entity tìm thấy. Hợp đồng của `CrudRepository` cho phép kết quả có ít phần tử hơn số ID đầu vào vì ID không tồn tại sẽ bị bỏ qua. Thứ tự các entity trả về cũng không được bảo đảm trùng với thứ tự ID đầu vào.

Ví dụ đầu vào:

```java
List<String> ids = List.of("p-200", "p-100", "p-404");
Iterable<Product> found = repository.findAllById(ids);
```

Giả sử `p-404` không tồn tại. Kết quả chỉ chứa hai sản phẩm tìm được; không có phần tử placeholder cho `p-404`. Cũng không nên giả định sản phẩm `p-200` luôn đứng trước `p-100` chỉ vì ID đó đứng trước trong danh sách đầu vào.

Nếu service cần giữ thứ tự ID do caller yêu cầu, hãy lập chỉ mục kết quả theo ID rồi dựng lại danh sách theo thứ tự đầu vào:

```java
public List<Product> findInRequestedOrder(List<String> ids) {
    Map<String, Product> byId = new HashMap<>();
    repository.findAllById(ids).forEach(product ->
            byId.put(product.getId(), product)
    );

    List<Product> ordered = new ArrayList<>();
    for (String id : ids) {
        Product product = byId.get(id);
        if (product != null) {
            ordered.add(product);
        }
    }
    return ordered;
}
```

Danh sách sau khi dựng lại giữ thứ tự ID đầu vào và bỏ qua ID không tìm thấy. Nếu cần thông báo đầy đủ ID thiếu, có thể thu thập các ID không có trong `byId` trong cùng vòng lặp. Nếu đầu vào có ID lặp, ví dụ trên cũng lặp lại entity tương ứng; hãy loại trùng trước nếu hợp đồng nghiệp vụ yêu cầu mỗi entity xuất hiện tối đa một lần.

## 6. Không mặc định thứ tự của findAll

`findAll()` trả về các entity hiện có, nhưng hợp đồng `CrudRepository` không cam kết thứ tự kết quả. Với Map-backed storage, thứ tự duyệt còn phụ thuộc loại Map và cách adapter lưu dữ liệu. `HashMap` và `ConcurrentHashMap` không cam kết thứ tự nghiệp vụ; ngay cả khi một lần chạy cho kết quả có vẻ ổn định, không nên dựa vào thứ tự đó.

Nếu danh sách nhỏ và ứng dụng chỉ cần sắp xếp cho mục đích hiển thị, có thể chuyển sang `List` rồi sắp xếp ở service:

```java
public List<Product> findAllSortedByName() {
    List<Product> products = new ArrayList<>();
    repository.findAll().forEach(products::add);

    products.sort(
            Comparator.comparing(
                    Product::getName,
                    Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER)
            ).thenComparing(Product::getId)
    );

    return products;
}
```

Comparator sắp xếp tên không phân biệt chữ hoa/thường, đưa tên `null` xuống cuối và dùng ID làm tiêu chí phụ để kết quả ổn định khi hai sản phẩm có cùng tên. Hãy chọn tiêu chí phụ phù hợp với dữ liệu và quy tắc hiển thị của ứng dụng.

Sắp xếp ở service yêu cầu tải toàn bộ kết quả về bộ nhớ. Với tập dữ liệu lớn, nên dùng khả năng sắp xếp hoặc phân trang do adapter/query API hỗ trợ, nếu có, để tránh đọc toàn bộ dữ liệu cho mỗi request. Không nên tự tuyên bố kết quả đã sắp xếp nếu code chưa áp dụng một tiêu chí thứ tự cụ thể.

## 7. Sắp xếp, phân trang và hợp đồng API

Một API danh sách nên xác định rõ thứ tự mặc định. Ví dụ, danh sách sản phẩm có thể sắp theo tên tăng dần, sau đó theo ID để phá hòa. Nếu người gọi được chọn tiêu chí sắp xếp, service cần giới hạn các property được phép dùng và kiểm tra hướng tăng/giảm trước khi áp dụng.

Khi repository chỉ cung cấp `CrudRepository`, không có phương thức phân trang trong hợp đồng CRUD cơ bản. Có thể chuyển kết quả sang danh sách rồi cắt trang cho tập nhỏ, nhưng cách này vẫn tải toàn bộ dữ liệu. Nếu adapter hoặc repository mở rộng cung cấp sorting/paging, hãy dùng đúng API của adapter và kiểm tra giới hạn của nó. Không giả định mọi KeyValue adapter hỗ trợ cùng khả năng hoặc có hiệu năng như nhau.

Ví dụ cắt một trang sau khi đã có danh sách được sắp xếp:

```java
public List<Product> page(List<Product> sorted, int page, int size) {
    if (page < 0 || size <= 0) {
        throw new IllegalArgumentException("page/size không hợp lệ");
    }

    long startLong = (long) page * size;
    if (startLong >= sorted.size()) {
        return List.of();
    }

    int start = (int) startLong;
    int end = Math.min(start + size, sorted.size());
    return sorted.subList(start, end);
}
```

Đây là phân trang trên danh sách đã nạp trong bộ nhớ, phù hợp với tập dữ liệu nhỏ hoặc ví dụ học tập. Nó không thay thế phân trang tại kho dữ liệu khi dữ liệu lớn.

## 8. Những lỗi thường gặp

**Gọi `Optional.get()` mà không kiểm tra.** Khi ID không tồn tại, `get()` ném `NoSuchElementException`. Dùng `orElse`, `orElseGet`, `orElseThrow` hoặc kiểm tra `isPresent()` theo nhu cầu.

**Ném lỗi khi danh sách rỗng.** Một truy vấn danh sách không có kết quả thường nên trả collection rỗng. Chỉ coi đó là lỗi khi nghiệp vụ quy định phải có ít nhất một phần tử.

**Giả định `findAllById` trả đúng thứ tự đầu vào.** Hợp đồng không bảo đảm thứ tự và có thể bỏ qua ID thiếu. Nếu thứ tự đầu vào quan trọng, hãy dựng lại kết quả theo danh sách ID ban đầu.

**Dựa vào thứ tự Map.** Thứ tự duyệt Map không phải hợp đồng sắp xếp của repository. Hãy áp dụng Comparator hoặc API sort được adapter hỗ trợ.

**Dùng Optional cho truy vấn có nhiều kết quả.** Optional thể hiện tối đa một kết quả. Nếu nhiều entity có thể phù hợp, dùng `Iterable` hoặc collection.

**Cho rằng `deleteById` cho biết có xóa được hay không.** Phương thức trả về `void`; nếu cần phân biệt entity tồn tại hay không, service phải xác định hành vi đó bằng logic riêng và lưu ý vấn đề thay đổi đồng thời.

**Tải toàn bộ dữ liệu để phân trang ở quy mô lớn.** Cách chuyển `findAll()` sang List rồi cắt trang tiêu tốn bộ nhớ theo kích thước toàn bộ tập dữ liệu. Hãy chọn adapter có truy vấn/phân trang phù hợp khi quy mô tăng.

## 9. Checklist khi xử lý kết quả repository

Trước khi hoàn thiện service hoặc API, hãy kiểm tra:

1. Phương thức có thể trả về một entity hay nhiều entity?
2. Nếu dùng `Optional`, trường hợp không có dữ liệu được xử lý bằng `orElseThrow` hay một kết quả rỗng phù hợp?
3. Nếu entity bắt buộc tồn tại để cập nhật, service có phát ra lỗi nghiệp vụ rõ ràng không?
4. Với truy vấn danh sách, collection rỗng có được xử lý như một kết quả hợp lệ không?
5. Với `findAllById`, code có chấp nhận ID thiếu và thứ tự không được bảo đảm không?
6. Với `findAll`, code có áp dụng sắp xếp rõ ràng khi giao diện cần thứ tự ổn định không?
7. Nếu cần phân trang, adapter có hỗ trợ truy vấn/phân trang phù hợp với quy mô dữ liệu không?
8. Với thao tác xóa, hợp đồng nghiệp vụ có xác định rõ cách xử lý ID không tồn tại không?

Khi hiểu rõ kiểu trả về và giới hạn thứ tự, repository trở thành ranh giới dữ liệu dễ dự đoán. Service có thể quyết định khi nào thiếu entity là lỗi, khi nào danh sách rỗng là bình thường và khi nào phải áp dụng sắp xếp để kết quả đáp ứng đúng yêu cầu nghiệp vụ.
