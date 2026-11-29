# Sắp xếp tĩnh bằng OrderBy và sắp xếp động bằng Sort

Spring Data Repository hỗ trợ hai cách mô tả thứ tự kết quả: **sắp xếp tĩnh** được viết trực tiếp trong tên phương thức bằng `OrderBy`, và **sắp xếp động** được truyền vào lúc gọi bằng `Sort`. Sắp xếp tĩnh phù hợp khi thứ tự là một phần cố định của nghiệp vụ; `Sort` phù hợp khi cùng một truy vấn cần phục vụ nhiều cách sắp xếp theo yêu cầu của caller.

Trong `SPRING_DATA_KEY_VALUE`, Repository phân tích query method rồi chuyển yêu cầu truy vấn xuống hạ tầng KeyValue. Việc parser hiểu `OrderBy` hoặc nhận tham số `Sort` không đồng nghĩa mọi adapter có cùng khả năng sắp xếp, cùng cách xử lý giá trị null hay cùng hiệu năng. Kết quả cuối cùng phụ thuộc query engine, `KeyValueAdapter` và backend được cấu hình.

## 1. Sắp xếp tĩnh bằng `OrderBy`

`OrderBy` được đặt ở cuối phần tên phương thức Repository để khai báo thuộc tính sắp xếp và chiều tăng hoặc giảm. Spring Data phân tích tên thuộc tính và hướng sắp xếp khi tạo query.

Ví dụ:

```java
List<Product> findByActiveTrueOrderByPriceAsc();

List<Product> findByCategory_NameOrderByCreatedAtDesc(String categoryName);

List<Product> findTop10ByActiveTrueOrderByPriceAscNameAsc();
```

Ý nghĩa:

- `OrderByPriceAsc`: sắp xếp theo `price` tăng dần.
- `OrderByCreatedAtDesc`: sắp xếp theo `createdAt` giảm dần.
- `OrderByPriceAscNameAsc`: sắp xếp theo `price` tăng dần; nếu giá bằng nhau thì theo `name` tăng dần.
- `Top10`: giới hạn tối đa mười kết quả; kết hợp với `OrderBy` để xác định mười phần tử nào được chọn.

`Asc` là chiều tăng dần và `Desc` là chiều giảm dần. Nếu không ghi hướng, quy tắc mặc định của parser là tăng dần; nên viết rõ `Asc` hoặc `Desc` để tên method dễ đọc.

### Thứ tự nhiều thuộc tính

Có thể nối nhiều cặp thuộc tính và hướng trong cùng một phần `OrderBy`:

```java
List<Product> findByActiveTrueOrderByPriceDescCreatedAtAscNameAsc();
```

Thứ tự ưu tiên từ trái sang phải:

1. `price` giảm dần.
2. Nếu hai sản phẩm cùng giá, so sánh `createdAt` tăng dần.
3. Nếu cả hai trường trên bằng nhau, so sánh `name` tăng dần.

Thứ tự nhiều thuộc tính rất hữu ích khi cần tạo kết quả ổn định. Nếu chỉ sắp xếp theo `price`, nhiều sản phẩm có cùng giá có thể xuất hiện theo thứ tự khác nhau giữa các lần truy vấn hoặc giữa các backend. Có thể thêm ID làm tiêu chí cuối để tạo thứ tự phân định:

```java
List<Product> findByActiveTrueOrderByPriceAscIdAsc();
```

## 2. Sắp xếp động bằng `Sort`

Khi thứ tự cần thay đổi theo request, có thể thêm tham số `Sort` vào query method. Caller truyền các thuộc tính và hướng sắp xếp lúc gọi phương thức.

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByActiveTrue(Sort sort);

    List<Product> findByCategory_Name(String categoryName, Sort sort);
}
```

Service có thể chọn thứ tự theo nhu cầu:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.desc("createdAt")
);

List<Product> products = productRepository.findByActiveTrue(sort);
```

Trong ví dụ, sản phẩm được sắp xếp theo `price` tăng dần; nếu giá bằng nhau, `createdAt` giảm dần. Cùng một query method có thể được gọi với một `Sort` khác mà không cần khai báo thêm phương thức Repository.

### Tạo `Sort` theo cách ngắn gọn

Spring Data cung cấp nhiều cách tạo đối tượng `Sort`:

```java
Sort byPrice = Sort.by("price");

Sort newestFirst = Sort.by(Sort.Direction.DESC, "createdAt");

Sort byPriceThenName = Sort.by("price").ascending()
        .and(Sort.by("name").ascending());

Sort noSorting = Sort.unsorted();
```

`Sort.unsorted()` biểu thị caller không yêu cầu thứ tự bổ sung. Hãy kiểm tra xem query method có thứ tự tĩnh hay không trước khi dùng giá trị này; nếu method đã có `OrderBy`, thứ tự tĩnh vẫn là một phần của query.

## 3. So sánh `OrderBy` và `Sort`

| Tiêu chí | `OrderBy` | `Sort` |
|---|---|---|
| Khai báo | Trong tên phương thức Repository | Tham số truyền khi gọi phương thức |
| Tính linh hoạt | Thứ tự cố định theo method | Caller có thể thay đổi thứ tự theo từng lần gọi |
| Khả năng đọc | Rõ ràng với một vài trường và quy tắc ổn định | Gọn khi có nhiều lựa chọn sắp xếp |
| Tái sử dụng | Có thể cần nhiều method cho nhiều thứ tự khác nhau | Một method có thể nhận nhiều cấu hình `Sort` |
| Phù hợp | Quy tắc nghiệp vụ luôn giống nhau | Màn hình tìm kiếm, danh sách quản trị hoặc API cho phép người dùng chọn sort |

Ví dụ, nếu danh sách sản phẩm luôn phải hiển thị giá tăng dần, `findByActiveTrueOrderByPriceAsc()` diễn đạt trực tiếp ý định đó. Nếu màn hình cho phép chọn giá, tên hoặc ngày tạo, `findByActiveTrue(Sort sort)` linh hoạt hơn.

Không nên tạo nhiều phương thức chỉ khác nhau ở thứ tự nếu caller cần thay đổi sort thường xuyên. Ngược lại, nếu thứ tự là quy tắc nghiệp vụ bắt buộc, khai báo tĩnh trong tên method giúp tránh việc caller vô tình truyền một thứ tự khác.

## 4. Đường dẫn thuộc tính trong `Sort`

Thuộc tính dùng trong `Sort` cần tương ứng với property của entity theo cách mapping mà Spring Data sử dụng. Với property lồng nhau, có thể biểu diễn đường dẫn bằng dấu chấm:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category.name"),
        Sort.Order.desc("price")
);
```

Ở đây, `category.name` có nghĩa là đi từ property `category` của `Product` tới property `name` của đối tượng `Category`. Đường dẫn phải tồn tại trong entity graph và adapter/query engine phải hỗ trợ việc sắp xếp theo property lồng nhau.

Nếu tên property sai hoặc đường dẫn không hợp lệ, query có thể thất bại khi tạo hoặc thực thi. Nếu adapter chỉ hỗ trợ sắp xếp trên các trường đơn giản, hãy dùng property được hỗ trợ hoặc thay đổi cấu trúc dữ liệu phục vụ truy vấn.

## 5. Sắp xếp nhiều trường và thứ tự ưu tiên

Khi truyền nhiều `Sort.Order`, thứ tự khai báo quyết định mức ưu tiên:

```java
Sort sort = Sort.by(
        Sort.Order.desc("statusPriority"),
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
```

Có thể hiểu theo thứ tự:

1. Nhóm có `statusPriority` cao hơn được đưa lên trước.
2. Trong cùng mức ưu tiên, bản ghi cũ hơn theo `createdAt` đứng trước.
3. Nếu cả hai giá trị bằng nhau, `id` phân định thứ tự.

Thuộc tính cuối thường nên là một key duy nhất, chẳng hạn ID, để tạo thứ tự ổn định giữa các bản ghi có cùng giá trị ở những trường trước. Điều này đặc biệt hữu ích khi kết hợp sort với phân trang hoặc khi dữ liệu được đọc qua nhiều request.

## 6. Tùy chỉnh `Sort.Order`

`Sort.Order` cho phép mô tả chi tiết hơn cách sắp xếp. Ví dụ:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.desc("createdAt")
);
```

`ignoreCase()` yêu cầu so sánh không phân biệt chữ hoa/thường đối với thuộc tính dạng chuỗi mà query engine hỗ trợ. Không nên áp dụng tùy chọn này cho mọi kiểu dữ liệu; nó chỉ có ý nghĩa với so sánh chuỗi.

Spring Data cũng cho phép chỉ định gợi ý xử lý giá trị null:

```java
Sort sort = Sort.by(
        Sort.Order.asc("displayName").nullsLast(),
        Sort.Order.desc("createdAt")
);
```

`nullsFirst()` và `nullsLast()` mô tả mong muốn về vị trí của giá trị null. Đây là gợi ý cho tầng thực thi; không nên mặc định mọi adapter/backend tuân thủ giống nhau. Nếu thứ tự null ảnh hưởng nghiệp vụ, cần kiểm thử với adapter và backend thực tế.

## 7. Sort động từ request cần được kiểm soát

Trong ứng dụng web, người dùng có thể chọn cột và hướng sắp xếp. Không nên chuyển nguyên chuỗi property tùy ý từ query parameter thành `Sort` mà không kiểm tra. Property không tồn tại có thể gây lỗi, còn việc cho phép sắp xếp trên trường nhạy cảm có thể làm lộ cấu trúc dữ liệu hoặc tạo truy vấn tốn kém.

Ví dụ dùng danh sách thuộc tính được cho phép:

```java
import java.util.Set;

import org.springframework.data.domain.Sort;

public class ProductSortFactory {

    private static final Set<String> ALLOWED_PROPERTIES = Set.of(
            "name",
            "price",
            "createdAt"
    );

    public Sort create(String property, Sort.Direction direction) {
        if (!ALLOWED_PROPERTIES.contains(property)) {
            throw new IllegalArgumentException("Unsupported sort property");
        }

        return Sort.by(new Sort.Order(direction, property))
                .and(Sort.by(Sort.Order.asc("id")));
    }
}
```

Factory này chỉ cho phép sắp xếp theo ba thuộc tính công khai và luôn thêm `id` làm tiêu chí phân định. Trong ứng dụng thực tế, cần kiểm tra `direction` được parse từ request theo tập giá trị hợp lệ `ASC`/`DESC`; không nối chuỗi request vào câu truy vấn backend.

Danh sách cho phép cũng nên phản ánh năng lực adapter. Một property có trong entity chưa chắc đã được backend hỗ trợ sort hoặc thực thi hiệu quả.

## 8. Kết hợp sort với giới hạn kết quả và phân trang

Sort chỉ xác định thứ tự; nó không tự giới hạn số lượng kết quả. Có thể kết hợp sort với modifier `Top` hoặc `First` trong query method:

```java
List<Product> findTop20ByActiveTrue(Sort sort);
```

Nếu query method và adapter hỗ trợ tham số `Sort` cùng giới hạn, caller có thể yêu cầu tối đa hai mươi sản phẩm theo thứ tự được truyền vào. Hãy xác minh chữ ký method được repository infrastructure của phiên bản sử dụng hỗ trợ.

Phân trang là một yêu cầu riêng. `Pageable` có thể mang thông tin trang, kích thước trang và sort trong những repository hỗ trợ paging:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Product> findByActiveTrue(Pageable pageable);
```

Không nên suy ra từ việc adapter hỗ trợ `Sort` rằng nó cũng hỗ trợ phân trang hiệu quả. Một implementation có thể phải lấy nhiều value rồi sắp xếp hoặc cắt trang trong bộ nhớ. Với `MapKeyValueAdapter`, cần đánh giá kích thước keyspace và chi phí quét/sắp xếp trước khi dùng cho tập dữ liệu lớn.

## 9. Hiệu năng và khác biệt giữa các adapter

Sắp xếp có thể tốn tài nguyên nếu backend phải tải nhiều value, so sánh từng phần tử rồi tạo thứ tự. Khả năng tối ưu phụ thuộc vào adapter/backend:

- Backend có thể hỗ trợ index phù hợp với trường sắp xếp.
- Adapter có thể đẩy sort xuống backend hoặc xử lý ở phía ứng dụng.
- Sắp xếp theo nhiều trường có thể cần index kết hợp hoặc nhiều bước xử lý.
- Nested property, ignore case và null handling có thể không được mọi query engine hỗ trợ.
- Nếu dữ liệu lớn, sort và phân trang ở bộ nhớ có thể làm tăng độ trễ và mức dùng bộ nhớ.

`MapKeyValueAdapter` là adapter trong bộ nhớ phục vụ mô hình KeyValue. Không nên giả định Map tự có index theo mọi property của entity. Hãy đo với số lượng dữ liệu gần thực tế và kiểm tra implementation adapter trước khi dựa vào một đặc tính hiệu năng.

## 10. Kiểm thử thứ tự kết quả

Một test sắp xếp nên có dữ liệu chứa giá trị bằng nhau, giá trị null nếu được phép và nhiều kiểu dữ liệu cần so sánh. Ví dụ, để kiểm tra `price ASC, id ASC`, hãy tạo:

| ID | Price | Kết quả mong đợi |
|---|---:|---:|
| P-03 | 100 | Vị trí 1 |
| P-01 | 100 | Vị trí 2 |
| P-02 | 150 | Vị trí 3 |

Với dữ liệu trên, thứ tự cuối cùng phải là `P-01`, `P-03`, `P-02` nếu tiêu chí sort là giá tăng dần rồi ID tăng dần. Thứ tự này xác định rõ cách xử lý hai sản phẩm cùng giá.

Các điểm cần kiểm tra:

1. `OrderBy` trả kết quả đúng chiều tăng/giảm.
2. `Sort` động có thể thay đổi thứ tự giữa các lần gọi cùng một query method.
3. Nhiều thuộc tính được áp dụng theo đúng thứ tự ưu tiên.
4. Sort theo property lồng nhau hoạt động nếu adapter tuyên bố hỗ trợ.
5. `ignoreCase` và null handling có kết quả phù hợp với backend.
6. `Top` hoặc paging chọn đúng tập kết quả sau khi sắp xếp.
7. Sort có ID làm tiêu chí cuối tạo thứ tự ổn định khi các trường chính bằng nhau.

Unit test có thể kiểm tra cách service tạo `Sort`; integration test với adapter/backend cần xác nhận thứ tự thực tế. Không dùng kết quả từ một adapter để suy ra mọi adapter có cùng quy tắc collation, null handling hoặc hiệu năng.

## 11. Ghi nhớ

- `OrderBy` khai báo thứ tự cố định ngay trong tên query method; `Sort` truyền thứ tự động lúc gọi Repository.
- `Asc` là tăng dần, `Desc` là giảm dần; nhiều thuộc tính được ưu tiên theo thứ tự khai báo.
- Có thể thêm ID duy nhất làm tiêu chí cuối để kết quả ổn định khi các trường sắp xếp chính bằng nhau.
- `Sort.Order` hỗ trợ tùy chọn như `ignoreCase`, `nullsFirst` và `nullsLast`, nhưng adapter/backend quyết định mức hỗ trợ thực tế.
- Property trong `Sort` phải khớp đường dẫn thuộc tính mà mapping/query engine nhận diện; nested property cần được adapter hỗ trợ.
- Sort không đồng nghĩa với giới hạn kết quả hoặc phân trang; `Top`, `First` và `Pageable` là những cơ chế riêng cần kiểm tra khả năng hỗ trợ.
- Khi nhận sort từ request, chỉ cho phép các property đã được kiểm soát và kiểm thử trên adapter/backend thực tế.

