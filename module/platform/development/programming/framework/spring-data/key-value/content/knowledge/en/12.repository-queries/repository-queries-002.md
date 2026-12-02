# Phân tách phần chủ đề, điều kiện và đường dẫn thuộc tính

Spring Data phân tích tên phương thức Repository thành các phần có vai trò riêng. **Phần chủ đề** cho biết loại thao tác cần thực hiện, **phần điều kiện** mô tả tiêu chí lọc, còn **đường dẫn thuộc tính** xác định field trong entity mà mỗi điều kiện áp dụng. Hiểu cách tách ba phần này giúp viết query method dễ đọc, tránh tên phương thức mơ hồ và biết khi nào cần kiểm tra khả năng truy vấn của adapter.

Trong `SPRING_DATA_KEY_VALUE`, query method được khai báo trên Repository và được Spring Data phân tích trước khi thực thi qua hạ tầng KeyValue. Việc phân tích tên phương thức không tự bảo đảm mọi điều kiện đều được backend hỗ trợ hoặc thực thi hiệu quả. Khả năng thực tế còn phụ thuộc query engine, `KeyValueAdapter` và backend đang dùng.

## 1. Cấu trúc cơ bản của một query method

Một query method dẫn xuất thường có dạng:

```text
<subject>By<predicate><OrderBy...>
```

- **Subject (phần chủ đề):** nằm trước từ khóa phân tách `By`, xác định loại truy vấn hoặc thao tác, có thể kèm modifier như `Distinct`, `Top` hoặc `First`.
- **Predicate (phần điều kiện):** nằm sau `By`, nêu các thuộc tính và điều kiện cần áp dụng. Nhiều điều kiện có thể kết hợp bằng `And` hoặc `Or`.
- **OrderBy:** phần sắp xếp tĩnh có thể xuất hiện ở cuối tên phương thức, chỉ ra thuộc tính và chiều tăng/giảm.

Ví dụ:

```java
List<Product> findDistinctTop5ByCategory_NameAndActiveTrueOrderByPriceAsc(
        String categoryName
);
```

Có thể tách tên phương thức trên như sau:

| Phần | Giá trị | Ý nghĩa |
|---|---|---|
| Subject | `findDistinctTop5` | Truy vấn danh sách, loại trùng và giới hạn tối đa 5 kết quả |
| Delimiter | `By` | Kết thúc subject và bắt đầu predicate |
| Predicate | `Category_NameAndActiveTrue` | Category có tên khớp tham số và thuộc tính active là true |
| OrderBy | `PriceAsc` | Sắp xếp theo price tăng dần |

Tên phương thức vừa là khai báo API của Repository vừa là mô tả query mà Spring Data sẽ phân tích.

## 2. Phần chủ đề: chọn loại thao tác

Subject bắt đầu bằng từ khóa thể hiện ý định. Những tiền tố truy vấn thường gặp gồm `find`, `read`, `get`, `query`, `search` và `stream`. Các thao tác khác có thể dùng `count`, `exists`, `delete` hoặc `remove`, tùy khả năng của repository infrastructure.

Ví dụ:

```java
List<Product> findByActiveTrue();
Optional<Product> findBySku(String sku);
boolean existsBySku(String sku);
long countByCategory_Name(String categoryName);
long deleteByActiveFalse();
```

Các phương thức trên cùng có điều kiện liên quan đến entity, nhưng phần chủ đề làm thay đổi loại kết quả hoặc thao tác:

- `findBy...` tìm và trả về entity phù hợp.
- `existsBy...` kiểm tra có ít nhất một kết quả hay không.
- `countBy...` trả số lượng kết quả.
- `deleteBy...` hoặc `removeBy...` yêu cầu xóa các entity thỏa điều kiện nếu query engine hỗ trợ thao tác đó.

Kiểu trả về cần phù hợp với ý nghĩa phương thức. Một kết quả đơn có thể dùng `Optional<Product>`; nhiều kết quả có thể dùng `List<Product>` hoặc kiểu collection được repository hỗ trợ; `exists` thường trả `boolean`, còn `count` trả kiểu số.

### Modifier trong subject

Subject có thể chứa modifier để thay đổi cách lấy kết quả:

| Modifier | Ý nghĩa | Ví dụ |
|---|---|---|
| `Distinct` | Yêu cầu loại kết quả trùng theo ngữ nghĩa query | `findDistinctByCategory_Name(...)` |
| `First` | Giới hạn kết quả đầu tiên | `findFirstByActiveTrue()` |
| `Top` | Giới hạn số kết quả tối đa; có thể chỉ định số | `findTop5ByActiveTrue()` |

Modifier chỉ có ý nghĩa khi query infrastructure và adapter thực thi được yêu cầu tương ứng. Với giới hạn kết quả, nên kết hợp `OrderBy` hoặc sort rõ ràng nếu cần xác định bản ghi nào được xem là “đầu tiên”. Nếu không có thứ tự, không nên dựa vào thứ tự ngẫu nhiên của backend.

## 3. Phần điều kiện: kết hợp thuộc tính và toán tử

Predicate bắt đầu ngay sau `By`. Mỗi phần điều kiện gồm một đường dẫn thuộc tính và có thể có hậu tố toán tử.

Ví dụ:

```java
List<Product> findByPriceGreaterThan(BigDecimal minPrice);
List<Product> findByPriceBetween(BigDecimal min, BigDecimal max);
List<Product> findByNameContainingIgnoreCase(String text);
List<Product> findBySkuIn(Collection<String> skus);
List<Product> findByDescriptionIsNull();
```

Một số nhóm từ khóa thường gặp trong Spring Data query derivation:

| Nhóm điều kiện | Từ khóa ví dụ | Cách hiểu |
|---|---|---|
| So khớp | `Is`, `Equals` | Giá trị thuộc tính bằng tham số |
| So sánh | `LessThan`, `LessThanEqual`, `GreaterThan`, `GreaterThanEqual` | So sánh nhỏ hơn/lớn hơn, có hoặc không gồm biên |
| Khoảng | `Between` | Giá trị nằm trong khoảng hai tham số |
| Chuỗi | `Containing`, `StartingWith`, `EndingWith`, `Like` | Kiểm tra chuỗi chứa, bắt đầu, kết thúc hoặc khớp mẫu |
| Tập hợp | `In`, `NotIn` | Giá trị thuộc hoặc không thuộc tập tham số |
| Null | `IsNull`, `IsNotNull` | Kiểm tra thuộc tính null hoặc khác null |
| Boolean | `True`, `False` | Kiểm tra thuộc tính boolean |
| Không bằng | `Not`, `IsNot` | Phủ định phép so khớp theo kiểu dữ liệu và query engine |
| Không phân biệt hoa thường | `IgnoreCase`, `AllIgnoreCase` | Yêu cầu so sánh chuỗi không phân biệt chữ hoa/thường |

Đây là các từ khóa phổ biến của cơ chế phân tích query method. Không nên mặc định mọi từ khóa đều được hỗ trợ trên mọi adapter KeyValue. Trước khi dùng trong nghiệp vụ, cần kiểm tra query engine của adapter và kiểm thử với kiểu dữ liệu thực tế.

## 4. Kết hợp điều kiện bằng `And` và `Or`

Spring Data dùng `And` và `Or` để chia predicate thành các nhóm điều kiện. Ví dụ:

```java
List<Product> findByCategory_NameAndActiveTrue(String categoryName);

List<Product> findByCategory_NameOrBrand(String categoryName, String brand);

List<Product> findByActiveTrueAndPriceLessThanOrFeaturedTrue(
        BigDecimal maxPrice
);
```

Trong query derivation, các phần nối bằng `And` nằm trong cùng một nhóm `OrPart`; các nhóm đó được kết hợp bằng `Or`. Vì vậy, ví dụ cuối được hiểu theo cấu trúc:

```text
(active = true AND price < maxPrice) OR (featured = true)
```

Không nên đọc tên phương thức như một biểu thức tùy ý có thể thêm ngoặc ở bất kỳ vị trí nào. Cách nhóm do parser quy định. Khi biểu thức Boolean phức tạp, nhiều nhánh lồng nhau hoặc cần ngoặc theo một logic đặc biệt, tên phương thức dài sẽ khó đọc và khó kiểm tra. Hãy cân nhắc một query tường minh hoặc custom repository implementation được adapter hỗ trợ.

## 5. Đường dẫn thuộc tính: từ entity tới field lồng nhau

Predicate có thể tham chiếu thuộc tính trực tiếp hoặc thuộc tính lồng trong object khác. Spring Data phân tích tên camel case để tìm đường dẫn qua các thuộc tính của entity.

Giả sử mô hình có các lớp:

```java
public class Product {
    private String id;
    private String name;
    private BigDecimal price;
    private Category category;
}

public class Category {
    private String name;
}
```

Để tìm sản phẩm theo tên category, có thể khai báo:

```java
List<Product> findByCategoryName(String categoryName);
```

Spring Data cố gắng phân giải `CategoryName` thành đường dẫn `category.name`: lấy thuộc tính `category` từ `Product`, sau đó lấy thuộc tính `name` từ `Category`.

Một cách viết rõ ràng hơn là dùng dấu gạch dưới làm ranh giới đường dẫn:

```java
List<Product> findByCategory_Name(String categoryName);
```

Ở đây, dấu `_` chỉ điểm tách giữa `category` và `name`. Nó giúp người đọc nhận ra ngay query đang truy cập thuộc tính lồng nhau.

## 6. Khi nào cần `_` để tránh mơ hồ?

Spring Data ưu tiên tìm cách khớp một thuộc tính trực tiếp trước khi tách một tên camel case thành nhiều đoạn. Điều này có thể gây mơ hồ nếu entity có cả thuộc tính phẳng và object lồng nhau.

Ví dụ:

```java
public class Person {
    private String addressZipCode;
    private Address address;
}

public class Address {
    private String zipCode;
}
```

Tên method:

```java
List<Person> findByAddressZipCode(String zipCode);
```

có thể được phân giải thành thuộc tính trực tiếp `addressZipCode`. Nếu ý định là truy cập `person.address.zipCode`, hãy chỉ rõ ranh giới:

```java
List<Person> findByAddress_ZipCode(String zipCode);
```

Dấu gạch dưới buộc parser tách tại `address` và tiếp tục tìm `zipCode` trong kiểu `Address`. Khi mô hình có tên thuộc tính gần nhau hoặc có field phẳng trùng tiền tố, việc dùng `_` giúp tránh query trỏ nhầm field.

Spring Data dùng dấu gạch dưới như ký tự phân tách đường dẫn thuộc tính. Vì vậy, nên đặt tên field Java theo camel case chuẩn và tránh dùng `_` trong tên thuộc tính domain; nếu dùng dấu gạch dưới trong property name, việc phân tích đường dẫn có thể khó hiểu hoặc cần quy tắc escape riêng của framework.

## 7. Sắp xếp trong tên phương thức bằng `OrderBy`

`OrderBy` thêm thứ tự sắp xếp tĩnh vào query method. Sau từ khóa này là tên thuộc tính và hướng `Asc` hoặc `Desc`.

```java
List<Product> findByCategory_NameOrderByPriceAsc(String categoryName);

List<Product> findByActiveTrueOrderByCreatedAtDesc();

List<Product> findTop5ByActiveTrueOrderByPriceDesc();
```

Ví dụ cuối tìm tối đa năm sản phẩm đang hoạt động và sắp xếp theo giá giảm dần. Thứ tự là một phần quan trọng khi kết hợp với `Top` hoặc `First`, vì nó quyết định kết quả nào nằm trong giới hạn.

Nếu thứ tự cần thay đổi theo request, có thể cân nhắc tham số `Sort` hoặc cơ chế sắp xếp động mà repository/adapter hỗ trợ. Hãy xác minh khả năng thực thi sort của adapter; việc parser nhận ra `OrderBy` không đảm bảo backend có index hoặc có thể sắp xếp hiệu quả.

## 8. Ví dụ Repository đầy đủ

Với entity `Product` có `id`, `sku`, `name`, `price`, `active` và `category.name`, Repository có thể khai báo:

```java
import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    Optional<Product> findBySku(String sku);

    boolean existsBySku(String sku);

    List<Product> findByCategory_NameAndActiveTrue(String categoryName);

    List<Product> findByPriceBetween(
            BigDecimal minPrice,
            BigDecimal maxPrice
    );

    List<Product> findByNameContainingIgnoreCase(String text);

    List<Product> findBySkuIn(Collection<String> skus);

    List<Product> findTop5ByCategory_NameOrderByPriceAsc(
            String categoryName
    );
}
```

Các phương thức cho thấy ba phần được ghép lại như thế nào:

- `find`, `exists` là subject xác định loại thao tác.
- `By` mở đầu predicate.
- `Category_Name`, `Price`, `Name`, `Sku` là đường dẫn thuộc tính.
- `AndActiveTrue`, `Between`, `ContainingIgnoreCase`, `In` bổ sung điều kiện.
- `Top5` và `OrderByPriceAsc` giới hạn, sắp xếp kết quả.

Đây là ví dụ về cách đặt tên và cấu trúc Repository. Khi đưa vào ứng dụng, hãy xác minh các toán tử được query engine của KeyValue adapter đang dùng hỗ trợ.

## 9. Cách đọc và gỡ lỗi query method

Khi một query method không hoạt động như mong đợi, hãy phân tích từ trái sang phải:

1. **Tìm `By`:** xác định ranh giới giữa subject và predicate.
2. **Đọc subject:** kiểm tra tiền tố thao tác và modifier như `Distinct`, `Top` hoặc `First`.
3. **Tách điều kiện:** xác định các nhóm `Or` và từng phần `And` bên trong.
4. **Tìm toán tử:** nhận diện hậu tố như `Between`, `LessThan`, `Containing`, `In`, `IgnoreCase`.
5. **Phân giải property path:** kiểm tra từng thuộc tính có tồn tại và đúng kiểu trong entity graph không; dùng `_` khi có mơ hồ.
6. **Kiểm tra sort/limit:** xem `OrderBy`, `Top` hoặc `First` có phù hợp với thứ tự cần thiết không.
7. **Kiểm tra adapter:** xác nhận query engine hỗ trợ toán tử, kiểu dữ liệu và nested property path đó.

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Repository không khởi tạo | Tên phương thức không phân tích được hoặc property không tồn tại | Kiểm tra subject, `By`, chính tả và kiểu của từng property |
| Truy vấn vào nhầm field | Camel-case property path bị mơ hồ | Dùng `_` để chỉ rõ điểm phân tách |
| Kết quả lọc không đúng | Hiểu sai cách nhóm `And`/`Or` hoặc hậu tố toán tử | Viết lại cấu trúc điều kiện và kiểm thử với dữ liệu mẫu |
| `Top` trả về phần tử không mong đợi | Thiếu sort xác định | Thêm `OrderBy` hoặc sort động được hỗ trợ |
| Query parse được nhưng chạy lỗi | Adapter/query engine không hỗ trợ toán tử hoặc kiểu dữ liệu | Kiểm tra năng lực adapter và chọn cách truy vấn khác |
| Query chạy chậm | Backend phải scan hoặc sắp xếp nhiều value | Đo chi phí, thiết kế key/index phụ hoặc thay đổi mẫu truy cập |

## 10. Giới hạn của query derivation trong Spring Data KeyValue

Tên phương thức là một cách khai báo query thuận tiện, nhưng không phải ngôn ngữ truy vấn tổng quát. Khi điều kiện có nhiều nhánh, phép nối dữ liệu, phép tổng hợp hoặc yêu cầu tối ưu chuyên sâu, query method có thể trở nên dài và khó duy trì.

Đặc biệt, với KeyValue, query engine và adapter quyết định cách điều kiện được thực thi. Một phương thức có thể được parser hiểu đúng nhưng backend vẫn không hỗ trợ phép so sánh, nested property, sort hoặc giới hạn theo cách mong muốn. Với `MapKeyValueAdapter`, một số truy vấn có thể cần duyệt value trong bộ nhớ; không nên suy ra rằng query method tự tạo index.

Khi query method không còn rõ ràng, có thể cân nhắc:

- Dùng phương thức Repository riêng với tên thể hiện một điều kiện nghiệp vụ đơn giản.
- Dùng query abstraction hoặc custom repository implementation mà adapter hỗ trợ.
- Chuẩn bị key phụ hoặc cấu trúc dữ liệu phục vụ mẫu đọc thường xuyên.
- Chọn backend có query/index phù hợp nếu nghiệp vụ cần lọc, sắp xếp hoặc tổng hợp phức tạp.

## 11. Ghi nhớ

- Subject nằm trước `By`, xác định loại thao tác và modifier; predicate nằm sau `By`, mô tả điều kiện lọc.
- `And` kết hợp điều kiện trong một nhóm; các nhóm `Or` được kết hợp theo cấu trúc parser của Spring Data.
- Hậu tố như `Between`, `LessThan`, `Containing`, `In` và `IgnoreCase` mô tả toán tử áp dụng lên thuộc tính.
- Property path có thể đi qua object lồng nhau; dùng `_` để chỉ rõ ranh giới như `Category_Name` hoặc `Address_ZipCode`.
- `OrderBy`, `Top` và `First` cần được đọc cùng nhau để hiểu thứ tự và giới hạn kết quả.
- Parser hiểu tên method không đồng nghĩa adapter hỗ trợ mọi toán tử hoặc thực thi query hiệu quả.
- Khi tên method dài, mơ hồ hoặc biểu diễn logic quá phức tạp, hãy dùng query/custom implementation phù hợp với adapter và kiểm thử trên backend thực tế.

