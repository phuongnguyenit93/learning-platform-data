# Vai trò SortAccessor và bộ so sánh thuộc tính

Trong Spring Data KeyValue, `Sort` mô tả thứ tự mà ứng dụng muốn nhận, còn `Comparator` là thành phần thực hiện phép so sánh giữa hai entity. `SortAccessor` đứng giữa hai phần này: nó đọc cấu hình sort từ `KeyValueQuery` và chuyển cấu hình đó thành dạng mà `QueryEngine` có thể sử dụng.

Sự phân tách này giúp cùng một ý định sắp xếp có thể được chuyển đổi theo cách phù hợp với query engine. Với luồng mặc định dùng SpEL, Spring Data KeyValue tạo `SpelPropertyComparator`. Khi dùng accessor dựa trên Spring Data `PropertyPath`, comparator có thể đọc giá trị theo đường dẫn thuộc tính mà không cần diễn giải đường dẫn bằng SpEL.

## Sort và Comparator giải quyết hai việc khác nhau

`Sort` là mô tả khai báo gồm một hoặc nhiều `Sort.Order`. Mỗi order xác định property, chiều tăng/giảm và các tùy chọn như xử lý chữ hoa/thường hoặc giá trị null. Ví dụ:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);
~~~

Đoạn mã yêu cầu sắp xếp theo tên danh mục tăng dần, giá giảm dần và ID tăng dần. Thứ tự các `Sort.Order` xác định mức ưu tiên: tiêu chí sau chỉ được dùng khi các tiêu chí trước cho kết quả bằng nhau.

`Comparator<T>` là hợp đồng Java nhận hai đối tượng và trả về số âm, số dương hoặc 0 để biểu thị thứ tự tương đối. Nó cần lấy giá trị từ từng entity theo property được yêu cầu, so sánh hai giá trị và áp dụng chiều sắp xếp. `Sort` không tự đọc thuộc tính và `Comparator` không tự biết cấu hình sort nào cần thực hiện.

## SortAccessor nằm ở đâu trong luồng truy vấn?

`KeyValueQuery` giữ criteria và có thể mang thêm một đối tượng `Sort`. Khi template chuyển query xuống query engine, sort accessor đọc phần sort đó và chuyển đổi nó thành representation mà query engine mong đợi.

~~~mermaid
flowchart TD
    A["Sort.by(...)"] --> B["KeyValueQuery.setSort(...)"]
    B --> C["SortAccessor.resolve(query)"]
    C --> D["Comparator hoặc sort representation"]
    D --> E["QueryEngine"]
    E --> F["Sắp xếp các entity phù hợp"]
    F --> G["Kết quả trả về"]
~~~

Interface có dạng tổng quát:

~~~java
public interface SortAccessor<T> {
    T resolve(KeyValueQuery<?> query);
}
~~~

Kiểu `T` biểu diễn kết quả chuyển đổi mà query engine sử dụng. Các accessor dựng sẵn của Spring Data KeyValue trả về `Comparator<?>`. Nếu query không khai báo `Sort`, `resolve(query)` trả về `null`, báo hiệu không có comparator sort được chỉ định.

Vì `SortAccessor` không buộc mọi query engine dùng cùng một kiểu representation, adapter hoặc query engine tùy chỉnh có thể chuyển `Sort` sang dạng riêng phù hợp với backend. Một backend có thể chuyển sort xuống câu lệnh native; adapter trong bộ nhớ có thể cần comparator để sắp xếp các object đã đọc.

## Hai accessor dựng sẵn

Spring Data KeyValue cung cấp hai implementation đáng chú ý:

| Accessor | Comparator được tạo | Cách đọc thuộc tính |
|---|---|---|
| `SpelSortAccessor` | `SpelPropertyComparator` | Dùng biểu thức Spring Expression Language |
| `PathSortAccessor` | `PropertyPathComparator` | Dùng Spring Data `PropertyPath` để lấy giá trị |

`SpelSortAccessor` nhận một `SpelExpressionParser`. Khi giải quyết sort, nó tạo comparator có khả năng đánh giá đường dẫn thuộc tính bằng SpEL. Đây là cách phù hợp với query engine SpEL và cũng là cách sắp xếp được mô tả trong cấu hình Template mặc định.

`PathSortAccessor` được cung cấp từ Spring Data KeyValue 3.1.10. Nó tạo comparator dựa trên `PropertyPath`, tức đường dẫn thuộc tính đã được phân tích theo quy tắc Spring Data. Cách này hữu ích khi query engine muốn đọc thuộc tính bằng cơ chế property path của Spring Data.

Không nên thay accessor chỉ vì tên class có vẻ phù hợp. Accessor phải tương thích với query engine đang thực thi query. Nếu query engine mong đợi một representation khác, việc cấu hình sai accessor có thể làm sort không được áp dụng hoặc khiến truy vấn thất bại.

## SpelPropertyComparator: so sánh bằng biểu thức SpEL

`SpelPropertyComparator<T>` triển khai `Comparator<T>` và sử dụng `SpelExpression` để đọc giá trị theo property path. Constructor nhận đường dẫn thuộc tính cùng `SpelExpressionParser`:

~~~java
import org.springframework.data.keyvalue.core.SpelPropertyComparator;
import org.springframework.expression.spel.standard.SpelExpressionParser;

Comparator<Product> byPrice =
        new SpelPropertyComparator<Product>(
                "price",
                new SpelExpressionParser()
        ).asc();
~~~

Comparator có thể đặt chiều bằng `asc()` hoặc `desc()`; các phương thức `nullsFirst()` và `nullsLast()` mô tả vị trí của giá trị null. Trong ứng dụng thông thường, không cần tự tạo comparator nếu query engine đã được cấu hình với `SpelSortAccessor`; `Sort` trong query là đủ để engine tạo comparator phù hợp.

SpEL cũng cho phép đường dẫn lồng nhau. Ví dụ `category.name` đọc `name` từ đối tượng `Category` được tham chiếu bởi entity `Product`. Khi dùng SpEL để sắp xếp, tài liệu Spring Data KeyValue yêu cầu entity có getter và setter cho các thuộc tính được truy cập. Hãy kiểm tra cả root property lẫn property ở các object lồng nhau.

## PropertyPathComparator: so sánh theo PropertyPath

`PropertyPathComparator<T>` cũng triển khai `Comparator<T>`, nhưng lấy giá trị theo một `PropertyPath` rồi so sánh hai giá trị đó. Ví dụ tạo comparator theo đường dẫn lồng nhau:

~~~java
import org.springframework.data.keyvalue.core.PropertyPathComparator;

Comparator<Product> byCategoryName =
        new PropertyPathComparator<Product>("category.name").asc();
~~~

Comparator này có các tùy chọn `asc()`, `desc()`, `nullsFirst()` và `nullsLast()`. Nó tập trung vào việc phân giải đường dẫn thuộc tính bằng Spring Data thay vì tạo biểu thức SpEL cho đường dẫn.

Property path phải hợp lệ đối với kiểu entity. Với đường dẫn `category.name`, `Product` phải có property `category`, kiểu của property đó phải có property `name`, và các giá trị cần so sánh phải tương thích. Đường dẫn sai hoặc giá trị không thể so sánh có thể làm quá trình sort thất bại khi comparator được thực thi.

## Áp dụng Sort vào KeyValueTemplate

Khi dùng `KeyValueTemplate`, ứng dụng mô tả thứ tự trên `KeyValueQuery`, sau đó truyền query cùng kiểu entity cho operations:

~~~java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("active == true");

query.setSort(Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
));

List<Product> products = operations.find(query, Product.class);
~~~

Ở đây, criteria chọn sản phẩm đang hoạt động; sort xác định thứ tự của tập kết quả. Khi không tùy chỉnh query engine, Template API mô tả việc sắp xếp bằng `SpelPropertyComparator` được tạo từ phần `Sort`. Vì vậy, getter và setter cần có cho các property mà SpEL truy cập.

Sort có thể được đặt trực tiếp bằng `Sort.by`, ghép nhiều order hoặc truyền qua API repository có tham số `Sort`. Dù dùng cách nào, thứ tự cuối cùng vẫn phụ thuộc accessor, query engine và khả năng của adapter.

## Cấu hình SortAccessor cho Map Repository

`@EnableMapRepositories` có thuộc tính `sortAccessor` để cấu hình accessor dùng khi sắp xếp kết quả. Thuộc tính này có từ phiên bản 3.1.10:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;
import org.springframework.data.keyvalue.core.PathSortAccessor;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.catalog",
        sortAccessor = PathSortAccessor.class
)
public class MapRepositoryConfiguration {
}
~~~

Ví dụ chọn `PathSortAccessor` cho cấu hình repository Map. Query engine factory phải sử dụng accessor đã cấu hình; khi cả query engine factory và sort accessor được cấu hình, Spring Data truyền accessor đó vào quá trình tạo query engine. Nếu đang dùng cấu hình query engine riêng, hãy xác nhận factory của bạn thực sự tiếp nhận và sử dụng accessor.

Với Template được tạo thủ công, có thể cấu hình query engine bằng accessor phù hợp. Ví dụ `SpelQueryEngine` có constructor nhận `SortAccessor`; `SpelSortAccessor` có constructor nhận `SpelExpressionParser`. Chọn cặp engine/accessor đồng nhất thay vì kết hợp tùy ý các implementation.

## Chiều sắp xếp, nhiều thuộc tính và tie-breaker

Mỗi `Sort.Order` có thể khai báo chiều tăng hoặc giảm. Nhiều order được áp dụng theo thứ tự ưu tiên:

~~~java
Sort sort = Sort.by(
        Sort.Order.desc("priority"),
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
~~~

Ví dụ này xếp mức ưu tiên cao trước, sau đó thời điểm tạo cũ trước, cuối cùng dùng ID tăng dần để phân định những bản ghi còn bằng nhau. Tiêu chí phụ duy nhất giúp kết quả có thứ tự toàn phần, đặc biệt hữu ích khi kết hợp với phân trang.

Nếu chỉ sort theo `priority`, hai entity cùng mức ưu tiên có thể có thứ tự tương đối không xác định. Không nên dựa vào thứ tự duyệt của Map để phá hòa. Hãy thêm thuộc tính duy nhất như ID làm order cuối.

## Giá trị null và kiểu dữ liệu có thể so sánh

Comparator cần biết cách xử lý khi giá trị của property là null. Spring Data KeyValue cung cấp `nullsFirst()` và `nullsLast()` trên các comparator thuộc tính; `Sort.Order` cũng có thể mô tả gợi ý xử lý null. Hãy kiểm thử trên accessor và adapter thực tế vì backend khác nhau có thể diễn giải null theo cách riêng.

Các giá trị lấy ra từ property cũng phải có thể so sánh. Ví dụ:

- Giá tiền nên dùng kiểu số như `BigDecimal`, tránh lưu số dưới dạng chuỗi rồi so sánh từ điển.
- Ngày giờ cần dùng kiểu thời gian nhất quán và thống nhất múi giờ.
- Chuỗi cần quy định rõ phân biệt hoa/thường và quy tắc locale nếu kết quả ảnh hưởng nghiệp vụ.
- Property lồng nhau cần xử lý trường hợp object trung gian null.

Nếu accessor dùng SpEL, hãy kiểm tra getter/setter và đường dẫn property. Nếu dùng PropertyPath, hãy kiểm tra đường dẫn được phân giải đúng theo metadata của Spring Data. Không giả định việc tạo được `Sort` đồng nghĩa mọi đường dẫn đều hợp lệ.

## SortAccessor và hiệu năng

Sort accessor chỉ chuyển mô tả sort thành comparator hoặc representation khác; nó không tự tạo index và cũng không quyết định backend sắp xếp ở đâu. Query engine cùng adapter quyết định cách thực thi.

Với Map adapter cơ bản, dữ liệu thường nằm trong Map dựa trên `ConcurrentHashMap`. Map không bảo đảm thứ tự duyệt theo thuộc tính entity. Khi cần sort, query engine có thể phải xét các entity phù hợp và thực hiện so sánh trong bộ nhớ. Chi phí phụ thuộc số lượng phần tử, số tiêu chí sort và cách comparator đọc property.

Với backend có khả năng sort native, adapter có thể chuyển yêu cầu xuống backend để tận dụng index hoặc cơ chế sắp xếp riêng. Vì vậy, không thể suy ra chi phí sort của backend chỉ từ việc ứng dụng dùng cùng interface `Sort`.

Một số nguyên tắc thực tế:

1. Chỉ sắp xếp trên các property có ý nghĩa nghiệp vụ và cần thiết cho kết quả.
2. Dùng ID hoặc khóa duy nhất làm tiêu chí cuối nếu kết quả cần ổn định.
3. Hạn chế sort theo đường dẫn lồng nhau sâu khi keyspace lớn.
4. Kiểm thử null, kiểu dữ liệu không đồng nhất và object trung gian null.
5. Đo thời gian và bộ nhớ trên số lượng dữ liệu gần với môi trường triển khai.
6. Nếu sort động đến từ request, ánh xạ sang danh sách property được cho phép thay vì chuyển nguyên chuỗi đầu vào thành property path.

## Kiểm thử SortAccessor và comparator

Nên tách kiểm thử comparator khỏi kiểm thử tích hợp query engine:

| Phạm vi | Nội dung cần kiểm tra |
|---|---|
| Comparator đơn | Hai giá trị khác nhau được so sánh đúng chiều |
| Nhiều tiêu chí | Tiêu chí thứ hai chỉ được dùng khi tiêu chí đầu bằng nhau |
| Property lồng nhau | Đường dẫn như `category.name` được đọc đúng |
| Null | Giá trị null ở đầu/cuối theo cấu hình |
| Không có Sort | Accessor trả về null và query không có yêu cầu sắp xếp |
| SpEL accessor | Getter/setter và SpEL path hoạt động với entity thực tế |
| Path accessor | PropertyPath phân giải được trên kiểu domain |
| Query engine | Engine nhận đúng comparator/representation từ accessor |
| Adapter | Thứ tự kết quả thực tế đúng với backend đang sử dụng |

Ví dụ dữ liệu kiểm thử cho sort `price ASC, id ASC`:

| ID | Price | Vị trí mong đợi |
|---|---:|---:|
| P-01 | 100 | 1 |
| P-03 | 100 | 2 |
| P-02 | 150 | 3 |

Hai sản phẩm cùng giá được sắp xếp tiếp theo ID. Nếu kiểm thử chỉ có các giá khác nhau, test sẽ không phát hiện trường hợp thiếu tie-breaker.

Một unit test cho `PropertyPathComparator` hoặc `SpelPropertyComparator` xác nhận phép so sánh ở mức Java. Integration test cần xác nhận `SortAccessor` đã được query engine sử dụng và adapter trả kết quả theo đúng thứ tự. Không dùng kết quả từ một adapter để kết luận mọi adapter có cùng hành vi.

## Tóm tắt

`Sort` mô tả thứ tự; `SortAccessor` chuyển mô tả đó thành dạng query engine hiểu; comparator đọc property và quyết định thứ tự giữa hai entity. `SpelSortAccessor` tạo `SpelPropertyComparator`, còn `PathSortAccessor` tạo comparator dựa trên `PropertyPath`. Hãy chọn accessor phù hợp với query engine, xác minh property path và kiểu giá trị, định nghĩa null cùng tie-breaker rõ ràng, rồi kiểm thử trên adapter thực tế.

## Tài liệu tham khảo

- [Spring Data KeyValue - Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [SortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SortAccessor.html)
- [SpelSortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelSortAccessor.html)
- [PathSortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PathSortAccessor.html)
- [SpelPropertyComparator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelPropertyComparator.html)
- [PropertyPathComparator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PropertyPathComparator.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
