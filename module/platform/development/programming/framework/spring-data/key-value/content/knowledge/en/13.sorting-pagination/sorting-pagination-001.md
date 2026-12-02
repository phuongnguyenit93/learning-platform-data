# Xây dựng Sort theo một hoặc nhiều thuộc tính

Spring Data KeyValue cho phép mô tả thứ tự kết quả bằng `Sort`. Một `Sort` có thể sắp xếp theo một thuộc tính hoặc kết hợp nhiều `Order` theo thứ tự ưu tiên. Với Map adapter và query engine mặc định, các giá trị thuộc tính được đọc từ đối tượng miền để so sánh trong bộ nhớ. Khi dùng `KeyValueTemplate`, gắn `Sort` vào `KeyValueQuery`; khi dùng repository hỗ trợ paging và sorting, truyền `Sort` trực tiếp vào phương thức đọc tương ứng.

Sắp xếp theo nhiều thuộc tính thường được hiểu theo thứ tự từ trái sang phải: thuộc tính đầu tiên quyết định thứ tự chính; thuộc tính tiếp theo chỉ phân định khi giá trị trước đó bằng nhau. Vì vậy, cần chọn thứ tự thuộc tính theo yêu cầu nghiệp vụ và thêm một thuộc tính phân định ổn định, chẳng hạn ID, nếu cần kết quả nhất quán khi nhiều bản ghi có cùng giá trị sắp xếp.

## 1. Chuẩn bị mô hình dữ liệu

Giả sử ứng dụng quản lý danh mục sản phẩm. Mỗi sản phẩm có ID, tên, nhóm, giá và thời điểm tạo. Các thuộc tính này đủ để minh họa sắp xếp tăng dần, giảm dần và kết hợp nhiều tiêu chí.

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private Instant createdAt;

    protected Product() {
    }

    public Product(String id, String name, String category,
                   BigDecimal price, Instant createdAt) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.createdAt = createdAt;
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

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`@KeySpace("products")` xác định phạm vi lưu trữ, còn `@Id` đánh dấu ID. Các thuộc tính dùng để sắp xếp là JavaBean properties: `name`, `category`, `price` và `createdAt`. Kiểu dữ liệu nên có quy tắc so sánh rõ ràng; ví dụ `String`, `BigDecimal` và `Instant` đều có thứ tự tự nhiên.

Repository có thể khai báo như sau:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

## 2. Sort theo một thuộc tính

Lớp `Sort` thuộc Spring Data Commons. Có thể tạo thứ tự tăng dần bằng `Sort.by(...)`:

```java
import org.springframework.data.domain.Sort;

Sort sortByName = Sort.by("name");
```

Nếu không chỉ định hướng, `Sort.by("name")` dùng hướng tăng dần (`ASC`). Có thể viết tường minh để người đọc thấy rõ ý định:

```java
Sort ascendingByName =
        Sort.by(Sort.Direction.ASC, "name");

Sort descendingByPrice =
        Sort.by(Sort.Direction.DESC, "price");
```

Một cách khác là tạo `Order` rồi chuyển thành `Sort`:

```java
Sort sort = Sort.by(Sort.Order.asc("name"));

Sort reverse = Sort.by(Sort.Order.desc("price"));
```

`ASC` đặt giá trị nhỏ trước giá trị lớn theo thứ tự so sánh của kiểu dữ liệu. `DESC` đảo ngược thứ tự đó. Với chuỗi, kết quả phụ thuộc quy tắc so sánh chuỗi mà comparator sử dụng; không nên mặc định thứ tự chữ cái giống nhau trong mọi locale hoặc mọi adapter.

## 3. Kết hợp nhiều thuộc tính

Khi cần nhiều tiêu chí, tạo một `Sort` từ nhiều `Order`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("name")
);
```

Thứ tự được áp dụng theo nguyên tắc ưu tiên từ trái sang phải:

1. Sắp xếp `category` tăng dần.
2. Nếu hai sản phẩm có cùng `category`, sắp xếp `price` giảm dần.
3. Nếu cả `category` và `price` đều bằng nhau, sắp xếp `name` tăng dần.

Ví dụ dữ liệu:

| ID | Category | Price | Name |
|---|---|---:|---|
| P-01 | Accessory | 250.000 | Cable |
| P-02 | Accessory | 450.000 | Mouse |
| P-03 | Accessory | 450.000 | Adapter |
| P-04 | Display | 3.900.000 | Monitor |
| P-05 | Display | 3.200.000 | Stand |

Với `category ASC, price DESC, name ASC`, kết quả sẽ có thứ tự:

| Thứ tự | ID | Lý do |
|---:|---|---|
| 1 | P-03 | Accessory đứng trước Display; giá 450.000; Adapter đứng trước Mouse |
| 2 | P-02 | Cùng category và giá với P-03, tên Mouse đứng sau Adapter |
| 3 | P-01 | Cùng category nhưng giá thấp hơn |
| 4 | P-04 | Display; giá 3.900.000 đứng trước 3.200.000 |
| 5 | P-05 | Cùng category nhưng giá thấp hơn |

Có thể dùng nhiều thuộc tính cùng hướng:

```java
Sort sort = Sort.by("category", "name");
```

Trong dạng này, cả hai thuộc tính mặc định tăng dần. Khi hướng sắp xếp khác nhau, hoặc cần thể hiện rõ thứ tự ưu tiên, nên dùng `Sort.Order` cho từng thuộc tính.

## 4. Dùng Sort với KeyValueTemplate

`KeyValueTemplate` nhận `KeyValueQuery`, trong đó có thể đặt điều kiện lọc và thứ tự sắp xếp. Ví dụ, chỉ lấy sản phẩm thuộc nhóm Accessory rồi sắp xếp theo giá và tên:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class ProductCatalog {

    private final KeyValueOperations template;

    public ProductCatalog(KeyValueOperations template) {
        this.template = template;
    }

    public Iterable<Product> findAccessories() {
        KeyValueQuery<String> query =
                new KeyValueQuery<>("category == 'Accessory'");

        query.setSort(Sort.by(
                Sort.Order.desc("price"),
                Sort.Order.asc("name")
        ));

        return template.find(query, Product.class);
    }
}
```

Điều kiện query và sort path là hai phần độc lập: biểu thức lọc quyết định bản ghi nào được giữ lại; `Sort` quyết định thứ tự các bản ghi phù hợp.

Nếu chỉ cần sắp xếp toàn bộ sản phẩm mà không có điều kiện lọc, `KeyValueOperations` cung cấp `findAll(Sort, Class<T>)`:

```java
Sort sort = Sort.by(Sort.Order.desc("price"), Sort.Order.asc("id"));
Iterable<Product> result = template.findAll(sort, Product.class);
```

Không cần tạo một điều kiện giả chỉ để chứa Sort.

## 5. Dùng Sort qua repository

Repository Spring Data hỗ trợ sorting có thể nhận một đối tượng `Sort` trực tiếp:

```java
Iterable<Product> productsByPrice =
        productRepository.findAll(
                Sort.by(Sort.Direction.ASC, "price")
        );
```

Sắp xếp theo nhiều tiêu chí cũng dùng cùng cách:

```java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Iterable<Product> result = productRepository.findAll(sort);
```

`KeyValueRepository` trong cấu hình Spring Data KeyValue cung cấp các thao tác repository tương ứng với paging và sorting. Nếu ứng dụng tự định nghĩa một repository interface chỉ kế thừa `CrudRepository`, hoặc dùng base repository tùy chỉnh, cần xác nhận interface đó có khai báo phương thức nhận `Sort` hay không.

Không cần tạo một phương thức repository riêng cho từng thứ tự cố định nếu API `findAll(Sort)` đã đáp ứng nhu cầu. Khi có quy tắc nghiệp vụ đặc thù, có thể tạo method hoặc service wrapper để đóng gói một `Sort` đã được định nghĩa sẵn.

## 6. Sắp xếp theo nested property

Một thuộc tính sắp xếp có thể là đường dẫn lồng nhau nếu query engine và property accessor đang dùng hỗ trợ. Giả sử `Product` có object `manufacturer` với thuộc tính `name`:

```text
Product
├── id
├── name
└── manufacturer: Manufacturer
    └── name
```

Có thể mô tả đường dẫn bằng dấu chấm:

```java
Sort sort = Sort.by(
        Sort.Order.asc("manufacturer.name"),
        Sort.Order.asc("name")
);
```

`manufacturer.name` là tiêu chí chính; `name` của sản phẩm là tiêu chí phụ. Đường dẫn phải khớp JavaBean property thực tế. Root object cần có `getManufacturer()` và kiểu `Manufacturer` cần có `getName()`.

Nếu object trung gian `manufacturer` có thể `null`, comparator có thể không đọc được đường dẫn khi sắp xếp. Hãy quyết định cách mô hình xử lý dữ liệu thiếu, kiểm thử với object null và kiểm tra khả năng xử lý null của comparator. Đường dẫn sai như `manufacturer.companyName` không tự trở nên hợp lệ chỉ vì một số sản phẩm có `manufacturer == null`.

## 7. Thêm tiêu chí phụ để có thứ tự ổn định

Nếu chỉ sắp xếp theo `category`, nhiều sản phẩm có cùng category sẽ có giá trị sort bằng nhau. Thứ tự tương đối của các sản phẩm đó có thể phụ thuộc thứ tự đầu vào hoặc cách adapter duyệt dữ liệu.

Với Map adapter, không nên dựa vào thứ tự iteration của Map làm thứ tự kết quả nghiệp vụ. Nếu người dùng cần thứ tự ổn định giữa các lần truy vấn, hãy thêm một tiêu chí phụ có tính duy nhất, thường là ID:

```java
Sort stableSort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.asc("name"),
        Sort.Order.asc("id")
);
```

ID trở thành tie-breaker cuối cùng. Nếu `category` và `name` bằng nhau, ID quyết định thứ tự. Cách này đặc biệt hữu ích khi phân trang: cùng một thứ tự xác định giúp giảm tình trạng một bản ghi thay đổi vị trí giữa các lần lấy trang khi dữ liệu không đổi.

Tie-breaker không thay thế cơ chế đồng bộ dữ liệu. Nếu một sản phẩm được cập nhật hoặc thêm mới giữa hai request phân trang, kết quả các trang vẫn có thể thay đổi. Với yêu cầu snapshot nhất quán, cần cơ chế transaction hoặc snapshot mà adapter thực tế hỗ trợ.

## 8. Sắp xếp không phân biệt chữ hoa và chữ thường

Với thuộc tính chuỗi, `Sort.Order` có phương thức `ignoreCase()`:

```java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.asc("id")
);
```

`ignoreCase()` yêu cầu so sánh chuỗi không phân biệt chữ hoa và chữ thường. Chỉ sử dụng với property kiểu chuỗi. Nếu adapter hoặc comparator không hỗ trợ tùy chọn này, cần kiểm tra hành vi thực tế; không nên giả định mọi hệ thống lưu trữ đều áp dụng cùng quy tắc collation.

Không phân biệt hoa thường cũng không đồng nghĩa chuẩn hóa dấu tiếng Việt hoặc so sánh theo locale. Nếu nghiệp vụ cần thứ tự ngôn ngữ cụ thể, phải chọn comparator/collation phù hợp và kiểm thử với dữ liệu tiếng Việt đại diện.

## 9. Xử lý giá trị null trong Order

Một property dùng để sắp xếp có thể mang giá trị `null`. `Sort.Order` cung cấp các tùy chọn như `nullsFirst()` và `nullsLast()` để diễn đạt mong muốn:

```java
Sort sort = Sort.by(
        Sort.Order.asc("price").nullsLast(),
        Sort.Order.asc("id")
);
```

Trong ví dụ, sản phẩm có `price` null được yêu cầu đứng sau các sản phẩm có giá trị. Tuy nhiên, `NullHandling` là một chỉ dẫn cho tầng thực thi; khả năng tôn trọng chỉ dẫn phụ thuộc query engine và adapter. Cần kiểm thử comparator đang dùng trước khi coi đây là hợp đồng ổn định.

Nếu null là trạng thái không hợp lệ của dữ liệu nghiệp vụ, cách tốt hơn có thể là validation để ngăn lưu giá trị null. Nếu null hợp lệ, hãy định nghĩa rõ nó đứng trước hay sau và kiểm tra cả trường hợp nhiều thuộc tính sort.

## 10. Xây dựng Sort từ lựa chọn của người dùng

API thường nhận tên trường sắp xếp và hướng sắp xếp từ query parameter. Không nên chuyển trực tiếp một chuỗi tùy ý từ request vào `Sort.by(...)`, vì property không hợp lệ có thể làm query thất bại và để lộ quá nhiều chi tiết của mô hình miền.

Thay vào đó, ánh xạ các giá trị API được cho phép sang property path cố định:

```java
String property = switch (requestedSort) {
    case "name" -> "name";
    case "price" -> "price";
    case "created" -> "createdAt";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

Sort.Direction direction = switch (requestedDirection.toLowerCase()) {
    case "asc" -> Sort.Direction.ASC;
    case "desc" -> Sort.Direction.DESC;
    default -> throw new IllegalArgumentException("Unsupported sort direction");
};

Sort sort = Sort.by(direction, property).and(Sort.by("id"));
```

Trong ví dụ này, `id` là tie-breaker tăng dần. Ứng dụng chỉ cho phép ba trường sort đã định nghĩa; request không thể chọn field nội bộ hoặc đường dẫn tùy ý.

Nếu cho phép nhiều trường sort, hãy xác định rõ thứ tự ưu tiên, số lượng tối đa và hướng hợp lệ cho từng trường. Không nên nhận một chuỗi biểu thức SpEL hoàn chỉnh từ người dùng.

## 11. Kết hợp Sort với phân trang

Sort thường được kết hợp với `Pageable` để lấy một phần kết quả theo thứ tự đã chọn. Ví dụ:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;

Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price"),
        Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
Page<Product> firstPage = productRepository.findAll(pageable);
```

`PageRequest.of(0, 20, sort)` yêu cầu trang đầu tiên, tối đa 20 phần tử và thứ tự được mô tả bởi `sort`. Số trang bắt đầu từ 0. API paging cụ thể phụ thuộc repository interface mà ứng dụng đang dùng; với repository không hỗ trợ `Pageable`, có thể áp dụng sort và giới hạn bằng API query/template tương ứng của adapter.

Với Map adapter, sắp xếp và phân trang thường diễn ra trong bộ nhớ trên tập dữ liệu của keyspace. Việc chỉ lấy 20 kết quả không có nghĩa adapter chỉ cần đọc hoặc sắp xếp 20 entry. Tùy query engine, có thể phải duyệt và sắp xếp tập phù hợp trước khi cắt trang.

## 12. Chi phí sắp xếp trong Map adapter

Map adapter lưu dữ liệu trong bộ nhớ và không tự tạo index cho mọi thuộc tính. Tra cứu trực tiếp theo ID có thể dùng khóa Map, còn sắp xếp theo `name`, `price` hoặc đường dẫn lồng nhau thường cần đọc các giá trị trên nhiều đối tượng.

Với `n` đối tượng cần sắp xếp, một thuật toán sort so sánh thông thường có chi phí cỡ `O(n log n)` phép so sánh và cần bộ nhớ phụ tùy implementation. Nếu mỗi phép so sánh phải đi qua nhiều cấp object, chi phí property access cũng tăng theo độ sâu đường dẫn.

Một số hướng thực hành:

- Chỉ sắp xếp tập dữ liệu cần thiết bằng điều kiện lọc phù hợp.
- Giữ số tiêu chí vừa đủ và chọn kiểu dữ liệu có phép so sánh hiệu quả.
- Thêm tie-breaker rõ ràng thay vì phụ thuộc thứ tự Map.
- Tránh getter có tác dụng phụ hoặc thực hiện tính toán tốn kém.
- Đo hiệu năng với số lượng bản ghi gần với môi trường sử dụng.
- Chọn adapter có index hoặc khả năng sort phía lưu trữ khi tập dữ liệu lớn.

Map adapter phù hợp cho thực hành, dữ liệu tạm thời và các tập dữ liệu nhỏ trong bộ nhớ. Không nên xem nó như một database có thể tối ưu tùy ý mọi truy vấn sort.

## 13. Kiểm thử thứ tự kết quả

Kiểm thử nên xác nhận thứ tự cuối cùng, không chỉ xác nhận query chạy mà không có exception. Dùng dữ liệu có giá trị trùng ở tiêu chí chính để chứng minh các tiêu chí phụ được áp dụng.

Ví dụ với repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class ProductSortingTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.save(new Product("P-01", "Cable", "Accessory",
                new BigDecimal("250000"), Instant.parse("2026-01-01T00:00:00Z")));
        products.save(new Product("P-02", "Mouse", "Accessory",
                new BigDecimal("450000"), Instant.parse("2026-01-02T00:00:00Z")));
        products.save(new Product("P-03", "Adapter", "Accessory",
                new BigDecimal("450000"), Instant.parse("2026-01-03T00:00:00Z")));
        products.save(new Product("P-04", "Monitor", "Display",
                new BigDecimal("3900000"), Instant.parse("2026-01-04T00:00:00Z")));
    }

    @Test
    void sortsByCategoryThenPriceDescendingThenNameAscending() {
        Sort sort = Sort.by(
                Sort.Order.asc("category"),
                Sort.Order.desc("price"),
                Sort.Order.asc("name")
        );

        List<String> ids = toIds(products.findAll(sort));

        assertThat(ids).containsExactly("P-03", "P-02", "P-01", "P-04");
    }

    private List<String> toIds(Iterable<Product> result) {
        java.util.ArrayList<String> ids = new java.util.ArrayList<>();
        result.forEach(product -> ids.add(product.getId()));
        return ids;
    }
}
```

Hàm `toIds` chuyển kết quả `Iterable<Product>` thành danh sách ID để assertion xác nhận đúng thứ tự. Trong dự án thực tế, chỉ gọi `findAll(sort)` một lần trong mỗi lượt kiểm thử để tránh lặp thao tác đọc và sắp xếp.

Các trường hợp nên kiểm thử thêm:

| Trường hợp | Điều cần xác nhận |
|---|---|
| Một thuộc tính ASC | Giá trị tăng theo thứ tự mong muốn |
| Một thuộc tính DESC | Thứ tự bị đảo ngược |
| Nhiều thuộc tính | Tiêu chí sau chỉ phân định khi tiêu chí trước bằng nhau |
| Tie-breaker ID | Thứ tự ổn định khi các giá trị nghiệp vụ bằng nhau |
| Nested property | Đường dẫn hợp lệ được đọc đúng |
| Property null | Hành vi phù hợp null handling của comparator |
| `ignoreCase()` | Chuỗi được so sánh theo yêu cầu của query engine |
| Property path không tồn tại | Lỗi được phát hiện và xử lý rõ ràng |
| Sort kết hợp Pageable | Trang chứa đúng các phần tử theo thứ tự đã chọn |

## 14. Các lỗi thường gặp

### Nhầm thứ tự ưu tiên của nhiều Order

`Sort.by(category, price, name)` không có nghĩa ba tiêu chí có trọng số ngang nhau. Thuộc tính đầu tiên là tiêu chí chính; các thuộc tính sau chỉ phân định khi giá trị trước bằng nhau. Hãy đặt đúng thứ tự ưu tiên nghiệp vụ.

### Quên hướng sắp xếp

`Sort.by("price")` mặc định tăng dần. Nếu muốn giá cao đứng trước, dùng `Sort.Order.desc("price")` hoặc `Sort.by("price").descending()`.

### Dùng tên không phải JavaBean property

`Sort` cần tên thuộc tính mà object accessor có thể đọc, chẳng hạn `createdAt`, không phải tên cột SQL, tên JSON hoặc nhãn giao diện nếu chúng khác với mô hình Java.

### Không thêm tie-breaker

Các bản ghi có cùng giá trị sort có thể xuất hiện theo thứ tự đầu vào hoặc thứ tự duyệt của adapter. Thêm ID hoặc một thuộc tính duy nhất ở cuối danh sách `Order` khi cần kết quả ổn định.

### Giả định null handling giống nhau trên mọi adapter

`nullsFirst()` và `nullsLast()` diễn đạt mong muốn, nhưng query engine hoặc adapter có thể không hỗ trợ giống nhau. Kiểm thử với dữ liệu null thực tế.

### Nhận sort path tùy ý từ request

Property không hợp lệ làm query thất bại và có thể để lộ cấu trúc nội bộ. Dùng allowlist ánh xạ tên trường API sang property path đã được ứng dụng cho phép.

### Nghĩ phân trang làm giảm toàn bộ chi phí sort

Map adapter có thể phải duyệt và sắp xếp toàn bộ tập phù hợp trước khi lấy một trang. Với dữ liệu lớn, cân nhắc adapter có index và sort phía lưu trữ.

## 15. Checklist xây dựng Sort

- [ ] Đã chọn đúng root entity và keyspace.
- [ ] Mỗi property path tồn tại và có thể được comparator truy cập.
- [ ] Kiểu dữ liệu của thuộc tính có quy tắc so sánh rõ ràng.
- [ ] Đã xác định hướng ASC hoặc DESC cho từng tiêu chí.
- [ ] Thứ tự các `Order` phản ánh đúng ưu tiên nghiệp vụ.
- [ ] Đã thêm tie-breaker duy nhất nếu cần thứ tự ổn định.
- [ ] Đã quyết định cách xử lý giá trị null và chữ hoa/thường.
- [ ] Property path do người dùng chọn được giới hạn bằng allowlist.
- [ ] Đã kiểm thử thứ tự kết quả, nested path và trường hợp null.
- [ ] Đã đánh giá chi phí sort khi kết hợp phân trang trên Map adapter.

## 16. Bài tập tự kiểm tra

1. `Sort.by("name")` dùng hướng sắp xếp nào nếu không chỉ định?
2. Với `category ASC`, `price DESC`, `name ASC`, tiêu chí nào quyết định thứ tự trước tiên?
3. Vì sao nên thêm ID làm tie-breaker khi sắp xếp và phân trang?
4. `ignoreCase()` có làm so sánh chuỗi theo quy tắc tiếng Việt hoặc locale mong muốn không?
5. `nullsLast()` có phải bảo đảm giống nhau với mọi query engine và adapter không?
6. Vì sao không nên truyền trực tiếp sort property từ request vào `Sort.by()`?
7. Tại sao lấy trang 20 phần tử từ Map adapter không nhất thiết chỉ cần sort 20 đối tượng?

**Gợi ý:** Tạo một tập dữ liệu có nhiều sản phẩm trùng `category` và `price`, rồi dự đoán thứ tự sau từng tiêu chí. Sau đó thêm ID làm tiêu chí cuối và kiểm tra kết quả có ổn định hay không.

## Tài liệu tham khảo

- [Spring Data Commons – Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.sorting)
- [Spring Data KeyValue – Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue – KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
