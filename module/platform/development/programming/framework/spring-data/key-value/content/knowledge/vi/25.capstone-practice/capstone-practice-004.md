# Xây dựng bộ lọc động kết hợp sắp xếp cùng phân trang

Một màn hình danh sách sản phẩm thường cần nhiều điều kiện tìm kiếm tùy chọn: tên chứa từ khóa, thuộc danh mục, nằm trong khoảng giá và có trạng thái nhất định. Người dùng còn muốn sắp xếp theo tên hoặc giá, rồi xem từng trang kết quả. Nếu mỗi tổ hợp điều kiện tạo thành một repository method riêng, số method tăng nhanh và khó bảo trì.

Trong bài thực hành này, ta xây một API tìm kiếm động bằng Spring Data KeyValue. Một ProductFilter chứa các điều kiện tùy chọn; custom repository fragment đọc tập entity, áp dụng bộ lọc, sắp xếp theo danh sách thuộc tính được cho phép và trả về Page<Product>. Ví dụ dùng MapKeyValueAdapter, vì vậy phần lọc và sắp xếp được thực hiện trong bộ nhớ. Cách làm giúp hiểu rõ thứ tự xử lý và hợp đồng phân trang; với tập dữ liệu lớn, cần chuyển các thao tác này xuống backend có query/index phù hợp.

## 1. Bài toán và thứ tự xử lý

Giả sử trang quản lý sản phẩm cần hỗ trợ:

- Tên sản phẩm chứa một chuỗi, không phân biệt hoa thường.
- Danh mục bằng một giá trị cụ thể.
- Giá tối thiểu và tối đa, hai biên đều được tính.
- Trạng thái hoạt động hoặc không hoạt động.
- Sắp xếp theo một hoặc nhiều thuộc tính.
- Phân trang theo số trang và kích thước trang.

Thứ tự xử lý phải là:

~~~text
Tập Product trong keyspace
          |
          v
   Áp dụng bộ lọc
          |
          v
    Sắp xếp kết quả
          |
          v
     Tính tổng số
          |
          v
   Cắt trang theo offset
          |
          v
       Page<Product>
~~~

Không phân trang trước rồi mới lọc. Nếu lấy 20 entity đầu tiên, sau đó lọc, trang có thể thiếu dữ liệu dù những entity thỏa điều kiện nằm ở phần sau của tập. Tương tự, không sắp xếp riêng từng trang vì thứ tự toàn cục sẽ sai.

Với cách triển khai trong bài, ta duyệt toàn bộ entity mà adapter cung cấp, lọc các entity phù hợp, sắp xếp kết quả rồi mới cắt trang. Tổng số phần tử của Page phải là số entity sau lọc và trước phân trang.

## 2. Mô hình Product và repository

Entity có ID, tên, danh mục, giá và trạng thái:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private BigDecimal price;
    private boolean active;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            String category,
            BigDecimal price,
            boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
        this.active = active;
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

    public boolean isActive() {
        return active;
    }
}
~~~

Repository kế thừa các thao tác cơ bản và một fragment tìm kiếm:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductSearchRepository {
}
~~~

KeyValueRepository<Product, String> cung cấp các thao tác repository thông dụng. ProductSearchRepository sẽ khai báo API tìm kiếm động riêng của miền sản phẩm.

## 3. Tạo ProductFilter với các điều kiện tùy chọn

Không nên truyền một danh sách tham số rời rạc dài vào repository. Gom các tiêu chí liên quan vào một kiểu dữ liệu:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;

public record ProductFilter(
        String nameContains,
        String category,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        Boolean active) {

    public ProductFilter {
        nameContains = normalize(nameContains);
        category = normalize(category);

        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "minPrice must not be negative");
        }

        if (maxPrice != null && maxPrice.signum() < 0) {
            throw new IllegalArgumentException(
                    "maxPrice must not be negative");
        }

        if (minPrice != null && maxPrice != null
                && minPrice.compareTo(maxPrice) > 0) {
            throw new IllegalArgumentException(
                    "minPrice must not exceed maxPrice");
        }
    }

    private static String normalize(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        return value.trim();
    }

    public static ProductFilter all() {
        return new ProductFilter(null, null, null, null, null);
    }
}
~~~

Quy ước của filter:

| Trường | Khi null hoặc rỗng | Khi có giá trị |
|---|---|---|
| nameContains | Bỏ qua điều kiện tên | Tên chứa chuỗi, không phân biệt hoa thường |
| category | Bỏ qua điều kiện danh mục | So sánh chính xác, không phân biệt hoa thường |
| minPrice | Không giới hạn giá dưới | Giá phải lớn hơn hoặc bằng giá trị |
| maxPrice | Không giới hạn giá trên | Giá phải nhỏ hơn hoặc bằng giá trị |
| active | Chấp nhận cả hai trạng thái | Chỉ lấy trạng thái tương ứng |

Dùng Boolean thay cho boolean ở filter để phân biệt “không lọc theo trạng thái” với “chỉ lấy sản phẩm không hoạt động”. Với giá tiền, dùng BigDecimal và compareTo để so sánh theo giá trị thập phân.

Việc kiểm tra minPrice và maxPrice ngay khi tạo filter giúp loại bỏ request không hợp lệ trước khi truy cập store.

## 4. Khai báo custom repository fragment

Tạo một interface cho chức năng tìm kiếm:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface ProductSearchRepository {

    Page<Product> search(ProductFilter filter, Pageable pageable);
}
~~~

API nhận hai đầu vào:

- ProductFilter: tiêu chí lọc động.
- Pageable: trang cần lấy và thông tin sắp xếp.

Kết quả là Page<Product>, chứa nội dung trang hiện tại, số phần tử tổng cộng sau lọc, tổng số trang và thông tin trang.

## 5. Cài đặt lọc, sắp xếp và phân trang

Implementation dùng KeyValueOperations để lấy entity theo kiểu miền:

~~~java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductSearchRepositoryImpl
        implements ProductSearchRepository {

    private static final int MAX_PAGE_SIZE = 100;

    private final KeyValueOperations operations;

    public ProductSearchRepositoryImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public Page<Product> search(ProductFilter filter, Pageable pageable) {
        Objects.requireNonNull(filter, "filter must not be null");
        Objects.requireNonNull(pageable, "pageable must not be null");

        if (!pageable.isPaged()) {
            throw new IllegalArgumentException(
                    "A paged request is required");
        }

        if (pageable.getPageSize() < 1
                || pageable.getPageSize() > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                    "Page size must be between 1 and " + MAX_PAGE_SIZE);
        }

        List<Product> filtered = new ArrayList<>();

        operations.findAll(Product.class).forEach(product -> {
            if (matches(product, filter)) {
                filtered.add(product);
            }
        });

        filtered.sort(comparatorFor(pageable.getSort()));

        long offset = pageable.getOffset();
        int fromIndex = (int) Math.min(offset, filtered.size());
        int remaining = filtered.size() - fromIndex;
        int pageLength = Math.min(pageable.getPageSize(), remaining);
        int toIndex = fromIndex + pageLength;

        List<Product> content =
                new ArrayList<>(filtered.subList(fromIndex, toIndex));

        return new PageImpl<>(content, pageable, filtered.size());
    }

    private static boolean matches(Product product, ProductFilter filter) {
        if (filter.nameContains() != null) {
            String name = product.getName();
            if (name == null || !name.toLowerCase(Locale.ROOT)
                    .contains(filter.nameContains().toLowerCase(Locale.ROOT))) {
                return false;
            }
        }

        if (filter.category() != null) {
            String category = product.getCategory();
            if (category == null
                    || !category.equalsIgnoreCase(filter.category())) {
                return false;
            }
        }

        BigDecimal price = product.getPrice();

        if (filter.minPrice() != null
                && (price == null
                    || price.compareTo(filter.minPrice()) < 0)) {
            return false;
        }

        if (filter.maxPrice() != null
                && (price == null
                    || price.compareTo(filter.maxPrice()) > 0)) {
            return false;
        }

        return filter.active() == null
                || product.isActive() == filter.active();
    }

    private static Comparator<Product> comparatorFor(Sort sort) {
        Comparator<Product> result = null;

        for (Sort.Order order : sort) {
            String property = order.getProperty();

            if (order.isIgnoreCase()
                    && !List.of("id", "name", "category").contains(property)) {
                throw new IllegalArgumentException(
                        "ignoreCase is only supported for text properties");
            }

            Comparator<Product> next = switch (property) {
                case "id" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getId(), order.isIgnoreCase()),
                        valueComparator(order));
                case "name" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getName(), order.isIgnoreCase()),
                        valueComparator(order));
                case "category" -> Comparator.comparing(
                        product -> normalizeForSort(
                                product.getCategory(), order.isIgnoreCase()),
                        valueComparator(order));
                case "price" -> Comparator.comparing(
                        Product::getPrice, valueComparator(order));
                case "active" -> Comparator.comparing(
                        Product::isActive, valueComparator(order));
                default -> throw new IllegalArgumentException(
                        "Unsupported sort property: " + property);
            };

            result = result == null ? next : result.thenComparing(next);
        }

        if (result == null) {
            return Comparator.comparing(Product::getId);
        }

        // ID là tie-breaker để thứ tự trang ổn định khi các field sort bằng nhau.
        return result.thenComparing(Product::getId);
    }

    private static String normalizeForSort(
            String value, boolean ignoreCase) {
        if (value == null || !ignoreCase) {
            return value;
        }
        return value.toLowerCase(Locale.ROOT);
    }

    private static <T extends Comparable<? super T>>
    Comparator<T> valueComparator(Sort.Order order) {

        Comparator<T> values = order.isAscending()
                ? Comparator.naturalOrder()
                : Comparator.reverseOrder();

        return switch (order.getNullHandling()) {
            case NULLS_FIRST -> Comparator.nullsFirst(values);
            case NULLS_LAST, NATIVE -> Comparator.nullsLast(values);
        };
    }
}
~~~

Tên ProductSearchRepositoryImpl tuân theo quy ước ghép implementation với fragment interface ProductSearchRepository. Spring Data sẽ kết hợp fragment này vào repository proxy khi repository scanning phát hiện đúng package và implementation.

### 5.1. Lọc trước khi phân trang

operations.findAll(Product.class) trả về các sản phẩm trong keyspace được resolve cho Product. Implementation duyệt tập đó và chỉ thêm entity thỏa mọi điều kiện vào danh sách filtered.

Các điều kiện được kết hợp theo phép AND:

~~~text
matches(product) =
    nameMatches
    AND categoryMatches
    AND minPriceMatches
    AND maxPriceMatches
    AND activeMatches
~~~

Điều kiện null được bỏ qua. Nếu filter có cả tên và danh mục, sản phẩm phải thỏa cả hai. Nếu không có điều kiện nào, tất cả sản phẩm trong keyspace đều được đưa vào kết quả trước sắp xếp.

### 5.2. Sắp xếp theo allowlist

Implementation chỉ chấp nhận các thuộc tính:

| Thuộc tính sort | Kiểu so sánh |
|---|---|
| id | Chuỗi |
| name | Chuỗi |
| category | Chuỗi |
| price | BigDecimal |
| active | Boolean |

Thuộc tính khác bị từ chối bằng IllegalArgumentException. Không đưa tên property tùy ý từ HTTP request vào reflection hoặc expression. Allowlist giúp API có hợp đồng rõ ràng và tránh caller yêu cầu sắp xếp theo field nội bộ ngoài dự kiến.

Sort có thể chứa nhiều Order. Ví dụ:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("category"),
        Sort.Order.desc("price")
);
~~~

Kết quả được sắp xếp theo danh mục tăng dần; trong cùng danh mục, giá giảm dần. Nếu mọi tiêu chí được yêu cầu đều bằng nhau, ID tăng dần được thêm làm tie-breaker để thứ tự ổn định giữa các lần lấy trang.

Ví dụ dùng Sort.Order.ignoreCase():

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("name").ignoreCase(),
        Sort.Order.asc("id")
);
~~~

Trong implementation, NATIVE null handling được quy ước thành null ở cuối; NULLS_FIRST được tôn trọng. Nếu API cần quy tắc null khác, hãy thay đổi helper comparator và thêm test riêng.

### 5.3. Cắt trang sau khi đã lọc và sắp xếp

Pageable.getOffset() trả về kiểu long. Implementation so sánh offset với số phần tử thực tế trước khi chuyển sang chỉ số int, nên offset lớn hơn kết quả không làm truy cập ngoài phạm vi.

PageImpl nhận:

- Danh sách nội dung của trang hiện tại.
- Pageable chứa page number, page size và sort.
- Tổng số entity sau khi lọc, trước khi cắt trang.

Vì vậy, getTotalElements() phản ánh số kết quả thỏa bộ lọc chứ không chỉ số phần tử trong trang hiện tại.

## 6. Cách gọi repository

Ví dụ tìm sản phẩm thuộc danh mục hardware, tên chứa key, giá từ 500 đến 1.500 và đang hoạt động. Yêu cầu trang đầu có một sản phẩm, sắp xếp theo giá giảm dần:

~~~java
ProductFilter filter = new ProductFilter(
        "key",
        "hardware",
        new BigDecimal("500"),
        new BigDecimal("1500"),
        true
);

Pageable pageable = PageRequest.of(
        0,
        1,
        Sort.by(Sort.Order.desc("price"))
);

Page<Product> page = productRepository.search(filter, pageable);
~~~

Nếu có hai sản phẩm thỏa điều kiện, page chứa sản phẩm giá cao hơn, getTotalElements() bằng 2 và getTotalPages() bằng 2. Lấy trang tiếp theo bằng:

~~~java
Pageable nextPage = PageRequest.of(
        1,
        1,
        Sort.by(Sort.Order.desc("price"))
);

Page<Product> second = productRepository.search(filter, nextPage);
~~~

Giữ nguyên filter và sort giữa các trang. Nếu đổi sort hoặc filter khi chuyển trang, tập kết quả và vị trí offset cũng thay đổi.

## 7. Tạo Pageable an toàn từ tham số API

Một endpoint có thể nhận page, size, sortBy và direction. Không chuyển trực tiếp chuỗi sortBy chưa kiểm tra vào repository:

~~~java
import java.util.Set;

private static final int MAX_PAGE_SIZE = 100;
private static final Set<String> ALLOWED_SORTS =
        Set.of("id", "name", "category", "price", "active");

Pageable toPageable(int page, int size, String sortBy, String direction) {
    if (page < 0) {
        throw new IllegalArgumentException("page must not be negative");
    }

    if (size < 1 || size > MAX_PAGE_SIZE) {
        throw new IllegalArgumentException(
                "size must be between 1 and " + MAX_PAGE_SIZE);
    }

    if (sortBy == null || sortBy.isBlank()) {
        throw new IllegalArgumentException("sortBy must not be blank");
    }

    if (!ALLOWED_SORTS.contains(sortBy)) {
        throw new IllegalArgumentException("Unsupported sort property: " + sortBy);
    }

    if (!"asc".equalsIgnoreCase(direction)
            && !"desc".equalsIgnoreCase(direction)) {
        throw new IllegalArgumentException("direction must be asc or desc");
    }

    Sort.Order order = "desc".equalsIgnoreCase(direction)
            ? Sort.Order.desc(sortBy)
            : Sort.Order.asc(sortBy);

    return PageRequest.of(page, size, Sort.by(order));
}
~~~

Repository fragment vẫn kiểm tra allowlist lần cuối. Ở tầng HTTP, nên xác thực sortBy và direction để trả lỗi request rõ ràng; ở tầng repository, validation bảo vệ contract kể cả khi caller không phải controller.

Nếu API cho phép sort nhiều trường, nhận danh sách tiêu chí có giới hạn và chuyển từng tiêu chí đã xác thực thành Sort.Order. Không chấp nhận tên field tùy ý từ caller.

Một service có thể điều phối:

~~~java
public Page<Product> search(
        ProductFilter filter,
        int page,
        int size,
        String sortBy,
        String direction) {

    Pageable pageable =
            toPageable(page, size, sortBy, direction);

    return productRepository.search(filter, pageable);
}
~~~

Trong ứng dụng thực tế, nên dùng exception validation riêng hoặc Bean Validation để ánh xạ lỗi đầu vào thành HTTP 400.

## 8. Kiểm thử với dữ liệu mẫu

Chuẩn bị fixture có cả entity thỏa và không thỏa bộ lọc:

~~~java
private List<Product> sampleProducts() {
    return List.of(
            new Product(
                    "P-100", "Keyboard", "hardware",
                    new BigDecimal("1200"), true),
            new Product(
                    "P-200", "Mouse", "hardware",
                    new BigDecimal("500"), true),
            new Product(
                    "P-300", "Monitor", "display",
                    new BigDecimal("4000"), true),
            new Product(
                    "P-400", "Keycap", "hardware",
                    new BigDecimal("300"), false)
    );
}
~~~

Repository integration test:

~~~java
package com.example.keyvalue.product;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class ProductSearchRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.saveAll(sampleProducts());
    }

    @Test
    void filtersThenSortsThenPaginates() {
        ProductFilter filter = new ProductFilter(
                "e",
                "hardware",
                new BigDecimal("500"),
                new BigDecimal("1500"),
                true
        );

        Page<Product> first = products.search(
                filter,
                PageRequest.of(
                        0, 1, Sort.by(Sort.Order.desc("price"))));

        assertThat(first.getContent())
                .extracting(Product::getId)
                .containsExactly("P-100");
        assertThat(first.getTotalElements()).isEqualTo(2);
        assertThat(first.getTotalPages()).isEqualTo(2);

        Page<Product> second = products.search(
                filter,
                PageRequest.of(
                        1, 1, Sort.by(Sort.Order.desc("price"))));

        assertThat(second.getContent())
                .extracting(Product::getId)
                .containsExactly("P-200");
        assertThat(second.getTotalElements()).isEqualTo(2);
    }

    @Test
    void rejectsUnknownSortProperty() {
        assertThatThrownBy(() -> products.search(
                ProductFilter.all(),
                PageRequest.of(0, 10, Sort.by("internalField"))))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("Unsupported sort property");
    }

    @Test
    void returnsEmptyPageWhenOffsetExceedsFilteredResults() {
        Page<Product> page = products.search(
                new ProductFilter(
                        null, "missing", null, null, null),
                PageRequest.of(5, 10));

        assertThat(page.getContent()).isEmpty();
        assertThat(page.getTotalElements()).isZero();
        assertThat(page.getTotalPages()).isZero();
    }

    private List<Product> sampleProducts() {
        return List.of(
                new Product("P-100", "Keyboard", "hardware",
                        new BigDecimal("1200"), true),
                new Product("P-200", "Mouse", "hardware",
                        new BigDecimal("500"), true),
                new Product("P-300", "Monitor", "display",
                        new BigDecimal("4000"), true),
                new Product("P-400", "Keycap", "hardware",
                        new BigDecimal("300"), false)
        );
    }
}
~~~

Test đầu tiên xác nhận cả ba giai đoạn. Bộ lọc giữ lại P-100 và P-200; sort giá giảm dần đưa P-100 lên trước; page size bằng 1 chia kết quả thành hai trang. Tổng số phần tử phải vẫn bằng 2 ở cả hai trang.

Test thứ hai bảo vệ allowlist sort. Test thứ ba xác nhận offset vượt quá số kết quả trả về một trang rỗng nhưng total vẫn chính xác.

Nếu dùng Spring Boot test context, bảo đảm repository fragment được phát hiện và KeyValueOperations dùng cùng Map store với repository. Dọn keyspace trước mỗi test để fixture không phụ thuộc thứ tự chạy.

## 9. Kiểm tra các trường hợp biên

Một bộ lọc động nên có test cho các trường hợp:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Tất cả filter null | Trả toàn bộ entity trước phân trang |
| Chuỗi tên rỗng hoặc chỉ có khoảng trắng | Được chuẩn hóa thành không lọc tên |
| Chỉ có minPrice | Giá bằng hoặc lớn hơn minPrice |
| Chỉ có maxPrice | Giá bằng hoặc nhỏ hơn maxPrice |
| minPrice bằng maxPrice | Chỉ giá bằng đúng biên |
| minPrice lớn hơn maxPrice | Từ chối filter ngay khi tạo |
| active bằng false | Chỉ sản phẩm không hoạt động |
| Product có price null khi filter theo giá | Không thỏa điều kiện giá |
| Sort không có tiêu chí | Dùng ID tăng dần |
| Nhiều tiêu chí sort | Áp dụng theo thứ tự khai báo |
| Giá trị sort bằng nhau | ID làm tie-breaker |
| Page vượt quá trang cuối | Nội dung rỗng, total không đổi |
| Page size vượt giới hạn | Từ chối request |
| Sort property không được hỗ trợ | Từ chối request |

Đặc biệt kiểm tra page boundary. Nếu có 21 kết quả và page size là 10, số trang phải là 3; trang cuối chỉ chứa một entity. Tổng số trang không được tính từ số phần tử của riêng trang hiện tại.

## 10. Vì sao phải sắp xếp trước khi phân trang?

Giả sử có sáu sản phẩm và page size bằng 2. Nếu lấy hai entity đầu từ Map rồi mới sort, mỗi trang có thể được sắp xếp cục bộ nhưng không bảo đảm thứ tự giữa các trang:

~~~text
Không đúng:
Map iteration -> lấy 2 -> sort trang 1
             -> lấy 2 -> sort trang 2
             -> lấy 2 -> sort trang 3

Đúng:
Map iteration -> filter toàn bộ -> sort toàn bộ
                              -> cắt trang 1/2/3
~~~

Map iteration order không phải thứ tự nghiệp vụ. Hãy yêu cầu Sort tường minh hoặc dùng thứ tự mặc định ổn định như ID tăng dần.

Tie-breaker cũng quan trọng. Nếu chỉ sort theo price, nhiều sản phẩm cùng giá có thể đổi vị trí tương đối giữa các lần truy vấn. Khi một trang kết thúc ở giữa nhóm giá trùng nhau, entity có thể bị lặp hoặc bị bỏ sót giữa các trang nếu thứ tự không ổn định. Thêm ID làm tiêu chí cuối giúp tạo thứ tự toàn phần, miễn ID duy nhất trong keyspace.

## 11. Độ phức tạp và giới hạn của Map adapter

Implementation minh họa thực hiện toàn bộ filter và sort trong JVM:

- Đọc toàn bộ entity trong keyspace: O(n).
- Lọc từng entity: O(n) lần đánh giá predicate.
- Sắp xếp m kết quả phù hợp: thường O(m log m).
- Giữ danh sách tham chiếu tới các kết quả phù hợp: O(m) bộ nhớ bổ sung, ngoài dữ liệu store.
- Cắt trang: O(p) để tạo danh sách content có tối đa p phần tử.

Ở đây n là tổng số entity trong keyspace, m là số entity thỏa filter và p là page size. Dù chỉ trả về 20 entity, implementation vẫn phải xét toàn bộ n entity để biết chính xác kết quả và total.

Điều này phù hợp với:

- Bài học hoặc demo dùng Map adapter.
- Tập dữ liệu nhỏ, giới hạn rõ.
- Công cụ nội bộ hoặc dữ liệu tạm trong một tiến trình.
- Test logic filter, sort và page.

Không phù hợp khi:

- Keyspace chứa hàng trăm nghìn hoặc hàng triệu entity.
- Nhiều request tìm kiếm đồng thời.
- Entity có object graph lớn.
- Yêu cầu latency thấp và ổn định.
- Cần query/index ở backend hoặc phân trang sâu hiệu quả.

Nếu adapter có khả năng lọc, sort và giới hạn kết quả ở backend, hãy đẩy các thao tác đó xuống backend thay vì nạp toàn bộ entity vào heap. Với adapter tùy chỉnh, có thể triển khai một query port riêng để giữ repository contract ổn định trong khi tận dụng index hoặc native query.

Không giả định Pageable tự động làm cho mọi adapter chỉ đọc số phần tử của một trang. Pageable mô tả yêu cầu phân trang; chi phí thực thi phụ thuộc adapter và query engine.

## 12. Nhất quán dữ liệu khi có ghi đồng thời

Page<Product> được tạo từ một lần duyệt và xử lý dữ liệu trong bộ nhớ. Map adapter không mặc định cung cấp snapshot transaction cho toàn bộ thao tác tìm kiếm. Nếu thread khác thêm, xóa hoặc sửa entity trong lúc tìm kiếm, nội dung và total có thể phản ánh trạng thái tại các thời điểm khác nhau tùy adapter và cách object được giữ tham chiếu.

Khi client gọi trang 0 rồi sau đó gọi trang 1, dữ liệu có thể đã thay đổi giữa hai request. Tie-breaker giúp thứ tự ổn định với cùng tập dữ liệu, nhưng không tạo snapshot xuyên nhiều HTTP request.

Nếu use case yêu cầu snapshot nhất quán:

- Dùng backend có isolation phù hợp.
- Gắn version hoặc snapshot token cho tập kết quả nếu backend hỗ trợ.
- Hoặc chấp nhận semantics eventual/đọc tại thời điểm request và mô tả rõ với client.

Với Map adapter đơn giản, không nên hứa rằng nhiều trang được đọc qua nhiều request sẽ thuộc cùng một snapshot.

## 13. Những lỗi thiết kế thường gặp

### Tạo một repository method cho mọi tổ hợp filter

Số method tăng theo số tổ hợp. Dùng một filter object có các trường tùy chọn để biểu diễn tiêu chí động.

### Dùng null để biểu diễn nhiều ý nghĩa

Một Boolean nullable có thể biểu diễn “không lọc”, true và false. Đừng thay bằng primitive boolean nếu cần cả ba trạng thái.

### Lọc sau khi lấy trang

Trang có thể thiếu entity và total sai. Luôn filter toàn bộ tập trước khi cắt trang, hoặc dùng backend query hỗ trợ đầy đủ thứ tự đó.

### Sắp xếp từng trang riêng

Thứ tự toàn cục bị sai. Sort trước pagination.

### Không có tie-breaker

Các entity có cùng giá trị sort có thể đổi vị trí giữa các lần truy vấn. Thêm ID duy nhất làm tiêu chí cuối.

### Chấp nhận sort property tùy ý

Caller có thể yêu cầu field không được hỗ trợ hoặc field nội bộ. Dùng allowlist và kiểm tra ở repository boundary.

### Nối chuỗi request trực tiếp vào SpEL

Không tạo biểu thức query từ chuỗi đầu vào không tin cậy. Nếu dùng query engine hoặc SpEL, cần dùng cơ chế binding tham số an toàn được API hỗ trợ; nếu không, lọc bằng predicate đã kiểm soát như ví dụ trong bài.

### Giới hạn page size chỉ ở controller

Caller nội bộ có thể gọi repository trực tiếp. Repository fragment cũng cần giới hạn page size.

### Nghĩ Pageable bảo đảm backend pagination

Pageable chỉ là yêu cầu. Với Map adapter và implementation này, toàn bộ keyspace vẫn được duyệt và sort trong heap.

## 14. Checklist trước khi hoàn thành capstone

- [ ] Filter object biểu diễn rõ điều kiện tùy chọn.
- [ ] Chuỗi rỗng được chuẩn hóa thành không lọc.
- [ ] Khoảng giá được xác thực và dùng biên inclusive.
- [ ] Boolean nullable phân biệt không lọc với false.
- [ ] Repository fragment có method trả về Page<Product>.
- [ ] Implementation dùng đúng keyspace của entity Product.
- [ ] Filter được áp dụng trước sort và pagination.
- [ ] Sort property được giới hạn bằng allowlist.
- [ ] Hỗ trợ nhiều tiêu chí sort theo đúng thứ tự.
- [ ] Có tie-breaker ID để ổn định thứ tự trang.
- [ ] Quy tắc null sorting được xác định.
- [ ] Page size có giới hạn và page number không âm.
- [ ] totalElements là số kết quả sau filter, trước pagination.
- [ ] Có test cho trang đầu, trang tiếp, trang rỗng và sort không hợp lệ.
- [ ] Fixture được dọn trước mỗi test.
- [ ] Đã đánh giá chi phí scan/sort toàn keyspace của Map adapter.
- [ ] Không coi Pageable là bảo đảm backend chỉ đọc một trang.

## 15. Bài tập mở rộng

1. Thêm filter createdAfter và createdBefore cho ngày tạo sản phẩm. Hai biên có nên inclusive không? Hãy ghi rõ trong contract và test.
2. Thêm sort theo createdAt nhưng vẫn giữ ID làm tie-breaker.
3. Cho phép nhiều category trong một request và xác định semantics OR giữa các category, trong khi các nhóm filter khác vẫn kết hợp AND.
4. Thêm chế độ chỉ lấy sản phẩm có giá trị tồn kho lớn hơn 0.
5. Viết test chứng minh lọc trước phân trang bằng một fixture có entity phù hợp nằm sau các entity không phù hợp trong thứ tự mặc định.
6. Viết test cho nhiều tiêu chí sort: category tăng dần, price giảm dần, ID tăng dần.
7. Đo thời gian tìm kiếm với 1.000, 10.000 và 100.000 entity; ghi lại số entity đã quét và heap bổ sung.
8. Thiết kế một ProductSearchPort cho adapter có native query và giữ nguyên API mà service sử dụng.

Gợi ý: Trước khi viết thêm code, hãy ghi ra semantics của từng filter, thứ tự áp dụng, danh sách sort được hỗ trợ và ý nghĩa của totalElements. Một contract rõ ràng giúp implementation, API và test cùng thống nhất.

## Tài liệu tham khảo

- [Spring Data KeyValue – Reference Documentation](https://docs.spring.io/spring-data/keyvalue/reference/)
- [Spring Data KeyValue – KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Spring Data Commons – Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html)
- [Spring Data Commons – Pageable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html)
