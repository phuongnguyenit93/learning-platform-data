# Điều kiện chuỗi, so sánh và tập hợp: phạm vi hỗ trợ của QueryCreator

Spring Data KeyValue cho phép khai báo truy vấn repository bằng tên phương thức. Cơ chế này thường được gọi là *query derivation*: Spring phân tích tên như `findByNameContaining` hoặc `findByPriceGreaterThan`, chuyển các phần của tên thành điều kiện và giao truy vấn cho query engine.

Với Map repositories, các repository chạy trên **KeyValueTemplate**. Từ Spring Data KeyValue 3.3.1, `@EnableMapRepositories` cung cấp cấu hình QueryCreator và tài liệu API hiện hành đặt `PredicateQueryCreator` làm mặc định. QueryCreator và QueryEngine phải tương thích: QueryCreator tạo ra dạng điều kiện mà QueryEngine có thể thực thi. Vì vậy, không nên coi toàn bộ từ khóa query derivation chung của Spring Data là chắc chắn được mọi cấu hình KeyValue hỗ trợ.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích cách tên phương thức repository được phân tích thành điều kiện.
- Viết derived query cho phép so khớp chuỗi và mẫu chuỗi.
- Viết điều kiện so sánh số và khoảng giá trị.
- Truy vấn thuộc tính bằng tập giá trị với `In` và `NotIn`.
- Kết hợp điều kiện bằng `And` và `Or`.
- Phân biệt danh sách từ khóa chung của Spring Data với phạm vi mà QueryCreator và QueryEngine cụ thể hỗ trợ.
- Kiểm chứng truy vấn trên đúng phiên bản Spring Data và adapter của ứng dụng.

## 1. Tên phương thức được chuyển thành truy vấn như thế nào?

Một derived query đi qua các bước khái niệm:

~~~mermaid
flowchart TD
    A["Repository method name"] --> B["PartTree phân tích tên"]
    B --> C["Các Part: property + operator"]
    C --> D["QueryCreator tạo điều kiện"]
    D --> E["QueryEngine thực thi"]
    E --> F["KeyValueTemplate / adapter"]
    F --> G["Kết quả entity"]
~~~

Ví dụ:

~~~java
List<Product> findByNameContaining(String fragment);
~~~

Spring phân tích tên phương thức thành:

- Subject: `find`, biểu thị thao tác đọc.
- Property: `name`, thuộc tính của Product.
- Predicate: `Containing`, điều kiện chuỗi chứa đoạn được truyền vào.
- Parameter: `fragment`, giá trị dùng cho điều kiện.

`PartTree` kiểm tra tên thuộc tính dựa trên domain class và chia predicate thành các phần. QueryCreator chuyển những phần này thành biểu thức truy vấn. QueryEngine nhận biểu thức để thực thi trên vùng dữ liệu tương ứng.

### Cấu hình Map repository

Map repository nằm trên KeyValueTemplate. Một cấu hình cơ bản:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class MapRepositoryConfiguration {
}
~~~

Package phải chứa các repository interface cần được scan. Map repository sử dụng cấu hình template và query engine do Spring Data thiết lập hoặc do ứng dụng cung cấp.

## 2. Entity và repository dùng trong ví dụ

Các ví dụ dùng entity Product có thuộc tính chuỗi, số và tập nhãn:

~~~java
import java.math.BigDecimal;
import java.util.Set;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private String status;
    private Set<String> tags;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            BigDecimal price,
            String status,
            Set<String> tags) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.status = status;
        this.tags = tags;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getStatus() {
        return status;
    }

    public Set<String> getTags() {
        return tags;
    }
}
~~~

Repository:

~~~java
import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByNameContaining(String fragment);

    List<Product> findByNameStartingWith(String prefix);

    List<Product> findByNameEndingWith(String suffix);

    List<Product> findByNameLike(String pattern);

    List<Product> findByPriceGreaterThan(BigDecimal price);

    List<Product> findByPriceGreaterThanEqual(BigDecimal price);

    List<Product> findByPriceLessThan(BigDecimal price);

    List<Product> findByPriceBetween(
        BigDecimal minimum,
        BigDecimal maximum
    );

    List<Product> findByStatusIn(Collection<String> statuses);

    List<Product> findByStatusNotIn(Collection<String> statuses);

    List<Product> findByStatusAndCategory(
        String status,
        String category
    );

    List<Product> findByStatusOrCategory(
        String status,
        String category
    );
}
~~~

Mỗi phương thức là một ví dụ về cách đặt tên. Trước khi đưa vào ứng dụng, hãy xác nhận toán tử tương ứng được QueryCreator và QueryEngine của phiên bản đang dùng hỗ trợ.

## 3. Điều kiện trên chuỗi

Các predicate chuỗi thường gặp:

| Từ khóa trong tên phương thức | Ý nghĩa | Ví dụ |
|---|---|---|
| `Containing` | Chuỗi có chứa đoạn được truyền vào | `findByNameContaining("phone")` |
| `StartingWith` | Chuỗi bắt đầu bằng tiền tố | `findByNameStartingWith("Key")` |
| `EndingWith` | Chuỗi kết thúc bằng hậu tố | `findByNameEndingWith("Pro")` |
| `Like` | So khớp theo mẫu | `findByNameLike("Key*")` |
| Không có hậu tố toán tử | So khớp bằng | `findByName("Keyboard")` |

Ví dụ:

~~~java
List<Product> matches =
    products.findByNameContaining("phone");
~~~

Với `Like`, mẫu được diễn giải theo query engine. Ví dụ trong tài liệu dự án Spring Data KeyValue dùng mẫu `Oli*` để tìm tên bắt đầu bằng `Oli`. Không nên tự động thay dấu wildcard bằng cú pháp SQL như `%` nếu chưa xác nhận semantics của engine.

### Phân biệt Like và Containing

- `Containing` diễn đạt yêu cầu tìm một đoạn nằm bên trong giá trị chuỗi.
- `Like` nhận một mẫu so khớp.
- `StartingWith` và `EndingWith` diễn đạt rõ vị trí đoạn cần khớp.

Hãy chọn từ khóa phản ánh ý định truy vấn. Nếu cần tìm chuỗi theo quy tắc phức tạp, cân nhắc dùng query API hoặc QueryCreator tùy chỉnh thay vì cố nhồi toàn bộ quy tắc vào tên phương thức.

### Phân biệt chữ hoa và chữ thường

Không nên mặc định mọi adapter xử lý chữ hoa/thường giống nhau. Spring Data có các modifier chung như `IgnoreCase` và `AllIgnoreCase`, nhưng tài liệu query derivation cũng yêu cầu kiểm tra từ khóa theo store cụ thể. Chỉ dùng modifier này sau khi xác nhận QueryCreator và QueryEngine hiện tại hỗ trợ.

## 4. Điều kiện so sánh

Với thuộc tính số như `price`, tên phương thức có thể biểu đạt các phép so sánh:

| Từ khóa | Ý nghĩa | Ví dụ |
|---|---|---|
| `GreaterThan` | Lớn hơn | `findByPriceGreaterThan(value)` |
| `GreaterThanEqual` | Lớn hơn hoặc bằng | `findByPriceGreaterThanEqual(value)` |
| `LessThan` | Nhỏ hơn | `findByPriceLessThan(value)` |
| `LessThanEqual` | Nhỏ hơn hoặc bằng | `findByPriceLessThanEqual(value)` |
| `Between` | Nằm trong khoảng | `findByPriceBetween(min, max)` |

Ví dụ:

~~~java
List<Product> premium =
    products.findByPriceGreaterThanEqual(
        new BigDecimal("1000000")
    );
~~~

Tìm trong khoảng giá:

~~~java
List<Product> range =
    products.findByPriceBetween(
        new BigDecimal("200000"),
        new BigDecimal("800000")
    );
~~~

Với `BigDecimal`, truyền tham số cùng kiểu để so sánh nhất quán. Không dùng chuỗi hoặc số thực nhị phân thay thế nếu thuộc tính được khai báo là BigDecimal.

### Biên của khoảng

Tên `Between` biểu đạt khoảng giữa hai giá trị theo semantics của toán tử được QueryCreator/engine triển khai. Nếu nghiệp vụ phụ thuộc việc có bao gồm hai đầu mút hay không, hãy xác minh bằng kiểm thử ở giá trị biên:

- Giá đúng bằng minimum.
- Giá nằm giữa minimum và maximum.
- Giá đúng bằng maximum.
- Giá nhỏ hơn minimum.
- Giá lớn hơn maximum.

Đừng suy luận hành vi biên chỉ từ tên phương thức khi chưa kiểm chứng phiên bản và engine thực tế.

## 5. Truy vấn theo tập hợp với In và NotIn

`In` và `NotIn` nhận một tập giá trị để so sánh với thuộc tính entity.

~~~java
List<Product> selected =
    products.findByStatusIn(
        List.of("ACTIVE", "PENDING")
    );
~~~

Ý nghĩa: status của Product thuộc một trong các giá trị được truyền vào.

~~~java
List<Product> excluded =
    products.findByStatusNotIn(
        List.of("DELETED", "BLOCKED")
    );
~~~

Ý nghĩa: status không thuộc tập giá trị bị loại trừ.

### Kiểu tham số

Các phương thức `In` thường nhận Collection hoặc mảng giá trị, tùy chữ ký và khả năng chuyển đổi của phiên bản Spring Data. Dùng kiểu cụ thể dễ hiểu như `Collection<String>` hoặc `List<String>` để thể hiện tập giá trị.

Hãy kiểm tra các trường hợp:

- Tập có một phần tử.
- Tập có nhiều phần tử.
- Tập rỗng.
- Tập chứa null.
- Entity có thuộc tính null.

Tập rỗng và phần tử null có thể có semantics riêng trong query engine. Không nên tự giả định `In(emptyCollection)` luôn trả danh sách rỗng hoặc `NotIn(emptyCollection)` luôn trả toàn bộ bản ghi; hãy kiểm tra bằng test.

### In khác Containing

Hai từ khóa này dễ bị nhầm:

| Tên phương thức | Ý nghĩa |
|---|---|
| `findByStatusIn(statuses)` | Giá trị status của entity thuộc tập statuses |
| `findByTagsContaining(tag)` | Collection tags của entity chứa phần tử tag, nếu query creator hỗ trợ predicate này cho thuộc tính collection |

`In` thường nhận một tập làm tham số để so sánh với thuộc tính. `Containing` diễn đạt một giá trị hoặc phần tử nằm bên trong thuộc tính, tùy kiểu property. Với property collection, cần xác minh hỗ trợ của QueryCreator và query engine trước khi sử dụng.

## 6. Kết hợp điều kiện bằng And và Or

Tên phương thức có thể kết hợp nhiều predicate:

~~~java
List<Product> activeKeyboards =
    products.findByStatusAndCategory("ACTIVE", "KEYBOARD");
~~~

Điều kiện tương đương:

~~~text
status = "ACTIVE"
AND category = "KEYBOARD"
~~~

Với OR:

~~~java
List<Product> selected =
    products.findByStatusOrCategory("ACTIVE", "ACCESSORY");
~~~

Điều kiện tương đương:

~~~text
status = "ACTIVE"
OR category = "ACCESSORY"
~~~

### Cách PartTree nhóm điều kiện

PartTree chia phương thức theo các từ khóa OR thành những nhóm `OrPart`; các phần trong từng nhóm được kết hợp bằng AND. Do đó, hãy đọc rõ cấu trúc tên phương thức trước khi sử dụng.

Ví dụ:

~~~java
List<Product> findByStatusAndCategoryOrStatusAndPriceGreaterThan(
    String firstStatus,
    String category,
    String secondStatus,
    BigDecimal minimumPrice
);
~~~

Có thể đọc cấu trúc này như:

~~~text
(status = firstStatus AND category = category)
OR
(status = secondStatus AND price > minimumPrice)
~~~

Tên phương thức dài có thể khó đọc và khó bảo trì. Nếu điều kiện có nhiều nhóm logic, hãy cân nhắc Query API hoặc custom repository để biểu đạt ý định rõ hơn.

## 7. Phạm vi hỗ trợ của QueryCreator

Spring Data Commons định nghĩa một danh sách từ khóa query derivation chung, bao gồm chuỗi, so sánh, tập hợp, null, boolean, regex và các predicate chuyên biệt. Danh sách chung không phải cam kết rằng mọi store hoặc QueryCreator đều triển khai tất cả các từ khóa đó.

Với Map repositories, tài liệu Spring Data KeyValue hiện hành nêu:

- Repository chạy trên KeyValueTemplate.
- `PredicateQueryCreator` mặc định cho phép tạo query và sort từ tên phương thức.
- `@EnableMapRepositories` có thuộc tính cấu hình QueryCreator và QueryEngineFactory.
- QueryEngine phải xử lý được dạng query mà QueryCreator tạo ra.

Từ Spring Data KeyValue 3.3.1, thuộc tính `queryCreator` của `@EnableMapRepositories` cho phép cấu hình QueryCreator; tài liệu API hiện hành đặt `PredicateQueryCreator` làm mặc định. Ở các phiên bản khác, hãy kiểm tra cấu hình mặc định và API tương ứng thay vì giả định giống hệt.

### Hai thành phần phải tương thích

Có thể hình dung hai vai trò như sau:

| Thành phần | Trách nhiệm |
|---|---|
| QueryCreator | Phân tích PartTree và tạo biểu thức điều kiện từ tên phương thức |
| QueryEngine | Đánh giá biểu thức điều kiện trên dữ liệu trong keyspace |

Nếu ứng dụng thay QueryCreator nhưng vẫn giữ QueryEngine không hiểu biểu thức mới, truy vấn không thể thực thi đúng. Khi tùy chỉnh một thành phần, hãy cấu hình và kiểm thử thành phần còn lại tương ứng.

### Không nên mặc định hỗ trợ

Các từ khóa chung như `Regex`, `Near`, `Within`, `Exists`, `IsEmpty`, `IgnoreCase` hoặc `Distinct` cần được kiểm tra riêng. Một từ khóa xuất hiện trong danh sách chung của Spring Data không chứng minh rằng QueryCreator và QueryEngine của ứng dụng có thể thực thi nó.

Nếu từ khóa không được hỗ trợ hoặc semantics không phù hợp, có thể dùng truy vấn rõ ràng qua KeyValueTemplate, custom repository hoặc QueryCreator/QueryEngine phù hợp.

## 8. Kiểm thử derived query bằng dữ liệu mẫu

Để kiểm chứng phạm vi hỗ trợ, tạo dữ liệu có kết quả dễ dự đoán:

Giả sử test đã inject `KeyValueOperations operations` và `ProductRepository products` từ cùng application context. Dùng `insert` để chuẩn bị các entity mới với ID đã gán.

~~~java
operations.insert(new Product(
    "P-01", "Keyboard Pro", "KEYBOARD",
    new BigDecimal("1200000"), "ACTIVE",
    Set.of("wireless", "mechanical")
));

operations.insert(new Product(
    "P-02", "Keyboard Mini", "KEYBOARD",
    new BigDecimal("500000"), "PENDING",
    Set.of("compact")
));

operations.insert(new Product(
    "P-03", "Mouse Pro", "ACCESSORY",
    new BigDecimal("300000"), "ACTIVE",
    Set.of("wireless")
));
~~~

Kiểm tra các điều kiện:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(2, products.findByNameStartingWith("Keyboard").size());

assertEquals(1, products.findByPriceGreaterThan(
    new BigDecimal("500000")
).size());

assertEquals(3, products.findByStatusIn(
    List.of("ACTIVE", "PENDING")
).size());

assertEquals(1, products.findByStatusAndCategory(
    "ACTIVE", "KEYBOARD"
).size());
~~~

Đây là minh họa cho cách kiểm thử. Hãy điều chỉnh assertion theo semantics thực tế của phiên bản QueryCreator và QueryEngine mà dự án sử dụng. Nên bổ sung test riêng cho chuỗi rỗng, chữ hoa/thường, giá trị biên, collection rỗng, null và các nhóm AND/OR.

## 9. Lỗi thường gặp

**Dùng tên thuộc tính không tồn tại.** PartTree phân tích property path dựa trên domain class. Kiểm tra tên field và getter/metadata của entity.

**Nhầm Like với Containing.** Like so khớp theo mẫu; Containing tìm đoạn nằm trong chuỗi. Hãy kiểm tra wildcard mà engine sử dụng.

**Truyền sai kiểu tham số.** So sánh BigDecimal với String hoặc truyền một scalar vào phương thức In làm query không khớp chữ ký hoặc không được xử lý như mong muốn.

**Giả định In với tập rỗng.** Kiểm thử riêng Collection rỗng và null; không tự suy diễn kết quả.

**Kết hợp And/Or khó đọc.** PartTree chia theo OrPart và kết hợp các phần trong nhóm bằng AND. Viết tên phương thức có cấu trúc rõ và kiểm thử các trường hợp biên.

**Dùng từ khóa chung mà không xác minh.** Các từ khóa trong tài liệu Spring Data Commons có thể không được store cụ thể hỗ trợ.

**Thay QueryCreator mà quên QueryEngine.** Hai thành phần phải hiểu cùng một dạng điều kiện.

**Kỳ vọng query method tự tạo index.** Derived query mô tả điều kiện; nó không tự bảo đảm adapter có index hoặc truy vấn có chi phí thấp. Với Map adapter, việc đánh giá có thể phải duyệt dữ liệu trong bộ nhớ.

## 10. Tự kiểm tra

1. Derived query method được phân tích qua những thành phần nào trước khi tới adapter?
2. `findByNameContaining` khác `findByNameLike` như thế nào?
3. `GreaterThan` khác `GreaterThanEqual` ở điểm nào?
4. `findByStatusIn(statuses)` kiểm tra điều gì?
5. `Containing` trên thuộc tính collection có ý nghĩa gì và cần kiểm tra điều gì?
6. PartTree kết hợp các điều kiện AND và OR như thế nào?
7. Vì sao danh sách keyword chung của Spring Data không phải danh sách bảo đảm cho mọi QueryCreator?
8. Khi thay QueryCreator, tại sao cần kiểm tra QueryEngine?

**Gợi ý trả lời:** PartTree phân tích method name, QueryCreator tạo điều kiện, QueryEngine thực thi; Containing tìm đoạn còn Like dùng mẫu; GreaterThan loại giá trị bằng còn GreaterThanEqual bao gồm; In kiểm tra thuộc tính thuộc tập tham số; Containing trên collection kiểm tra phần tử chứa nếu engine hỗ trợ; PartTree chia OrPart và nối Part trong từng nhóm bằng AND; store-specific support khác nhau; QueryEngine phải xử lý đúng biểu thức do QueryCreator tạo.

## Tài liệu tham khảo

- [Map Repositories – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Repository query keywords – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/repositories/query-keywords-reference.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)

## Kết luận

Repository query method chuyển tên phương thức thành các điều kiện thông qua PartTree và QueryCreator, sau đó QueryEngine thực thi trên dữ liệu KeyValue. Các điều kiện chuỗi, so sánh, tập hợp và logic giúp viết truy vấn ngắn gọn, nhưng phạm vi thực tế phụ thuộc QueryCreator, QueryEngine và phiên bản Spring Data. Hãy chọn các từ khóa cần thiết, kiểm tra kiểu tham số, xác minh semantics của chuỗi và collection, rồi viết test cho đúng adapter trước khi dựa vào derived query trong nghiệp vụ.

