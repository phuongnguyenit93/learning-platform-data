# Kết hợp nhiều điều kiện động bằng KeyValueOperations

Một repository thường bắt đầu với vài phương thức truy vấn cố định như `findByCategory` hoặc `findByActiveTrue`. Khi màn hình tìm kiếm có nhiều bộ lọc tùy chọn, số tổ hợp điều kiện tăng nhanh: người dùng có thể lọc theo danh mục, khoảng giá, trạng thái, từ khóa hoặc kết hợp nhiều nhóm điều kiện. Khai báo một phương thức repository cho từng tổ hợp sẽ làm interface phình to và khó duy trì.

Spring Data KeyValue cho phép mở rộng repository bằng một fragment tùy chỉnh. Fragment có thể nhận các bộ lọc nghiệp vụ, xây dựng `java.util.function.Predicate` theo những điều kiện thực sự được cung cấp, bọc predicate trong `KeyValueQuery` rồi gọi `KeyValueOperations`. Cách này giữ API tìm kiếm ở mức domain, đồng thời tận dụng được query engine hỗ trợ Predicate của adapter.

## Khi nào nên dùng truy vấn động?

Giả sử trang tìm kiếm sản phẩm có các bộ lọc:

- Danh mục sản phẩm.
- Từ khóa trong tên.
- Giá tối thiểu và tối đa.
- Trạng thái đang kinh doanh.

Người dùng có thể chỉ nhập từ khóa, chỉ chọn danh mục, hoặc kết hợp cả bốn điều kiện. Với `n` bộ lọc độc lập, số tổ hợp bật/tắt có thể lên đến `2^n`. Không cần tạo một phương thức repository riêng cho từng tổ hợp; có thể biểu diễn các điều kiện đang có bằng một Predicate.

Truy vấn động phù hợp khi điều kiện đến từ request hoặc cấu hình và chỉ một phần điều kiện được cung cấp. Nếu truy vấn rất đơn giản, cố định và được dùng thường xuyên, derived query vẫn dễ đọc. Nếu cần join, aggregation, index hoặc truy vấn backend phức tạp, hãy kiểm tra khả năng của adapter trước khi chọn Predicate chạy trên dữ liệu trong bộ nhớ.

## Kiến trúc của một repository fragment

Repository fragment là một phần mở rộng có interface và implementation riêng. Repository chính kết hợp fragment đó với `KeyValueRepository`:

~~~mermaid
flowchart TD
    A["ProductRepository"] --> B["KeyValueRepository<Product, String>"]
    A --> C["ProductSearch"]
    C --> D["ProductSearchImpl"]
    D --> E["KeyValueOperations"]
    E --> F["KeyValueTemplate"]
    F --> G["KeyValueAdapter"]
    G --> H["QueryEngine"]
~~~

Các thành phần có trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| `ProductRepository` | API repository tổng hợp cho domain Product |
| `KeyValueRepository` | Các thao tác CRUD chuẩn |
| `ProductSearch` | Hợp đồng tìm kiếm mở rộng theo bộ lọc |
| `ProductSearchImpl` | Xây dựng criteria và gọi operations |
| `KeyValueOperations` | API truy vấn ở mức KeyValue |
| `KeyValueTemplate` | Điều phối query xuống adapter |
| `PredicateQueryEngine` | Đánh giá Java Predicate trên các value mà adapter cung cấp |

Fragment implementation chỉ nên chứa logic truy vấn đặc thù của domain. Những thao tác CRUD phổ biến vẫn để repository nền xử lý.

## Khai báo entity và bộ lọc

Ví dụ entity sản phẩm:

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String category;
    private String name;
    private BigDecimal price;
    private boolean active;

    public String getId() {
        return id;
    }

    public String getCategory() {
        return category;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }

    // Constructor, setter và các accessor khác được lược bỏ.
}
~~~

Tạo một đối tượng chứa các tiêu chí tùy chọn. Ví dụ dưới đây dùng Java record để ngắn gọn; nếu dự án dùng Java phiên bản cũ hơn, có thể thay bằng POJO có constructor và getter:

~~~java
import java.math.BigDecimal;

public record ProductFilter(
        String category,
        String nameContains,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        Boolean active
) {
}
~~~

Các trường có thể null khi người dùng không cung cấp bộ lọc. Cần phân biệt null với giá trị hợp lệ như `false`: với thuộc tính `active`, `Boolean` cho phép biểu diễn cả ba trạng thái “không lọc”, “chỉ đang hoạt động” và “chỉ ngừng hoạt động”.

## Khai báo fragment và repository chính

Interface fragment chỉ khai báo hành vi tìm kiếm:

~~~java
import java.util.List;

public interface ProductSearch {

    List<Product> search(ProductFilter filter);

    long countMatching(ProductFilter filter);

    boolean existsMatching(ProductFilter filter);
}
~~~

Repository chính kế thừa cả CRUD repository và fragment:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String>, ProductSearch {
}
~~~

Spring Data kết hợp implementation của fragment vào repository proxy khi tìm thấy implementation theo quy ước tên và package scan. Với fragment tên `ProductSearch`, implementation theo quy ước là `ProductSearchImpl`. Hãy đặt implementation trong package được component/repository infrastructure quét hoặc đăng ký bean theo cấu hình dự án.

## Cấu hình query engine hỗ trợ Predicate

Điều kiện trong ví dụ là `java.util.function.Predicate<Product>`. Adapter phải sử dụng query engine hiểu loại criteria này. Với Map adapter, có thể cấu hình `PredicateQueryEngine`:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.catalog")
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new PredicateQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Nếu template được tạo thủ công, hãy bảo đảm repository và fragment dùng cùng adapter, mapping context và vùng dữ liệu. `SpELQueryEngine` xử lý criteria SpEL; nó không tự hiểu một Java Predicate được bọc trong `KeyValueQuery`. Chọn query engine tương thích với loại criteria mà fragment tạo ra.

## Xây dựng Predicate từ các bộ lọc tùy chọn

Ý tưởng là bắt đầu với một điều kiện luôn đúng, sau đó thêm từng điều kiện khi filter có giá trị:

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.function.Predicate;

public final class ProductPredicates {

    private ProductPredicates() {
    }

    public static Predicate<Product> from(ProductFilter filter) {
        Predicate<Product> predicate = product -> true;

        if (filter == null) {
            return predicate;
        }

        if (hasText(filter.category())) {
            String category = filter.category().trim();
            predicate = predicate.and(
                    product -> category.equals(product.getCategory())
            );
        }

        if (hasText(filter.nameContains())) {
            String term = filter.nameContains()
                    .trim()
                    .toLowerCase(Locale.ROOT);

            predicate = predicate.and(product ->
                    product.getName() != null
                    && product.getName().toLowerCase(Locale.ROOT).contains(term)
            );
        }

        if (filter.minPrice() != null) {
            BigDecimal minimum = filter.minPrice();
            predicate = predicate.and(product ->
                    product.getPrice() != null
                    && product.getPrice().compareTo(minimum) >= 0
            );
        }

        if (filter.maxPrice() != null) {
            BigDecimal maximum = filter.maxPrice();
            predicate = predicate.and(product ->
                    product.getPrice() != null
                    && product.getPrice().compareTo(maximum) <= 0
            );
        }

        if (filter.active() != null) {
            boolean active = filter.active();
            predicate = predicate.and(product ->
                    product.isActive() == active
            );
        }

        return predicate;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
~~~

Mỗi điều kiện được thêm bằng `and`, do đó tất cả bộ lọc được cung cấp phải cùng đúng. Việc chuẩn hóa chuỗi trước khi tạo lambda tránh lặp thao tác `trim` và `toLowerCase` cho từng entity. Dùng `Locale.ROOT` để phép chuyển chữ thường không phụ thuộc locale của máy chạy.

Predicate cũng xử lý null ở các thuộc tính có thể thiếu. Ví dụ, sản phẩm không có giá sẽ không khớp bộ lọc giá tối thiểu hoặc tối đa. Nếu nghiệp vụ muốn xem giá null như 0 hoặc đưa chúng vào một nhóm riêng, hãy viết quy tắc đó tường minh.

## Kết hợp điều kiện AND và OR

Các bộ lọc độc lập thường được kết hợp bằng AND. Tuy nhiên, có thể cần nhóm OR, chẳng hạn sản phẩm thuộc danh mục `books` hoặc có tên chứa `guide`, đồng thời vẫn phải đang hoạt động:

~~~java
Predicate<Product> inBooks =
        product -> "books".equals(product.getCategory());

Predicate<Product> nameIsGuide =
        product -> product.getName() != null
                && product.getName().toLowerCase(Locale.ROOT).contains("guide");

Predicate<Product> active =
        Product::isActive;

Predicate<Product> criteria =
        inBooks.or(nameIsGuide).and(active);
~~~

Trong Java, `and` và `or` của Predicate có short-circuit. Biểu thức trên tương đương `(inBooks OR nameIsGuide) AND active`. Khi nhóm điều kiện phức tạp hơn, hãy đặt các nhóm vào biến riêng hoặc tạo helper method để thứ tự ưu tiên không bị hiểu nhầm.

Một bộ lọc động có thể chứa danh sách giá trị được chọn. Ví dụ:

~~~java
import java.util.Set;

Set<String> categories = Set.of("books", "games");

Predicate<Product> inSelectedCategories =
        product -> categories.contains(product.getCategory());
~~~

Nếu danh sách rỗng, cần quyết định ý nghĩa nghiệp vụ. Có thể coi đó là không áp dụng bộ lọc, hoặc không có kết quả; không nên để ý nghĩa phụ thuộc ngẫu nhiên vào cách triển khai.

## Đóng gói Predicate trong KeyValueQuery

Fragment chuyển Predicate thành `KeyValueQuery` rồi gọi operations:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class ProductSearchImpl implements ProductSearch {

    private final KeyValueOperations operations;

    public ProductSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    private KeyValueQuery<Predicate<Product>> query(ProductFilter filter) {
        return new KeyValueQuery<>(ProductPredicates.from(filter));
    }

    @Override
    public List<Product> search(ProductFilter filter) {
        KeyValueQuery<Predicate<Product>> query = query(filter);
        query.setSort(Sort.by(
                Sort.Order.asc("name"),
                Sort.Order.asc("id")
        ));

        Iterable<Product> result = operations.find(query, Product.class);
        List<Product> products = new ArrayList<>();
        result.forEach(products::add);
        return products;
    }

    @Override
    public long countMatching(ProductFilter filter) {
        return operations.count(query(filter), Product.class);
    }

    @Override
    public boolean existsMatching(ProductFilter filter) {
        return operations.exists(query(filter), Product.class);
    }
}
~~~

Phương thức `search` sắp xếp theo tên rồi dùng ID làm tiêu chí phụ để có thứ tự xác định khi tên trùng nhau. Cách sort cụ thể phụ thuộc sort accessor và query engine đã cấu hình. Nếu adapter không hỗ trợ property sort này, cần chọn accessor phù hợp hoặc sắp xếp ở tầng ứng dụng với tập dữ liệu có kích thước chấp nhận được.

`countMatching` và `existsMatching` dùng lại cùng cách xây dựng criteria. Nếu chỉ cần biết có kết quả hay không, `exists` tránh phải lấy toàn bộ entity về ứng dụng. Nếu cần tổng số, `count` tránh phải tự đếm danh sách đã tải.

## Thêm phân trang cho truy vấn động

Khi cần giới hạn số kết quả, có thể đặt offset và limit trên `KeyValueQuery`:

~~~java
public List<Product> searchPage(
        ProductFilter filter,
        int page,
        int size
) {
    if (page < 0 || size <= 0) {
        throw new IllegalArgumentException("Invalid page or size");
    }

    long offset = (long) page * size;

    KeyValueQuery<Predicate<Product>> query = query(filter)
            .skip(offset)
            .limit(size);

    query.setSort(Sort.by(
            Sort.Order.asc("name"),
            Sort.Order.asc("id")
    ));

    List<Product> result = new ArrayList<>();
    operations.find(query, Product.class).forEach(result::add);
    return result;
}
~~~

Offset và limit chỉ có ý nghĩa đúng khi query engine và adapter hỗ trợ chúng. Cần xác minh API của phiên bản đang dùng và kiểm thử kết quả thực tế. Nếu dữ liệu thay đổi giữa hai lần lấy trang, offset pagination có thể bỏ sót hoặc lặp bản ghi; sort có tie-breaker giúp thứ tự xác định nhưng không tạo snapshot bất biến.

Nếu API cần trả về cả tổng số và danh sách trang, hãy thực hiện truy vấn count riêng. Hai lời gọi có thể quan sát hai trạng thái dữ liệu khác nhau khi có cập nhật đồng thời, trừ khi backend cung cấp snapshot/transaction phù hợp.

## Kiểm tra và xác thực bộ lọc

Predicate là mã Java chạy trong ứng dụng, vì vậy việc xác thực input trước khi tạo predicate rất quan trọng:

- Từ chối khoảng giá mà `minPrice` lớn hơn `maxPrice`.
- Giới hạn độ dài từ khóa để tránh phép so sánh chuỗi tốn kém.
- Chuẩn hóa danh mục và các mã định danh theo quy tắc domain.
- Xác định rõ null, chuỗi rỗng và danh sách rỗng có ý nghĩa gì.
- Không cho client truyền tên property tùy ý rồi biến trực tiếp thành đường dẫn sort.
- Kiểm soát quyền truy cập trước khi thực hiện tìm kiếm; Predicate không thay thế authorization.

Ví dụ kiểm tra khoảng giá:

~~~java
if (filter.minPrice() != null
        && filter.maxPrice() != null
        && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
    throw new IllegalArgumentException("minPrice must not exceed maxPrice");
}
~~~

Không đưa side effect vào Predicate như cập nhật entity, ghi file hoặc gọi dịch vụ ngoài. Query engine có thể đánh giá predicate trên nhiều phần tử và thứ tự đánh giá không phải hợp đồng nghiệp vụ.

## Những giới hạn cần hiểu trước khi mở rộng

Predicate động linh hoạt nhưng không tự biến Map adapter thành hệ quản trị cơ sở dữ liệu có index:

| Vấn đề | Điều cần lưu ý |
|---|---|
| Chi phí lọc | Adapter trong bộ nhớ có thể phải xét nhiều value trong keyspace |
| Index | Không mặc định có index theo mọi thuộc tính hoặc đường dẫn lồng nhau |
| Sort | Phụ thuộc sort accessor và query engine |
| Pagination | Cần sort xác định; offset có thể dịch chuyển khi dữ liệu thay đổi |
| Tính nhất quán | `find`, `count` và `exists` là các lời gọi riêng, không mặc định cùng snapshot |
| Đồng thời | Predicate không khóa dữ liệu và không ngăn lost update |
| Durability | Map adapter giữ dữ liệu trong bộ nhớ tiến trình, không tự bền vững qua restart |

Với tập dữ liệu lớn hoặc truy vấn phức tạp, hãy cân nhắc backend có hỗ trợ lọc, index, sort và pagination ở phía server. Fragment vẫn có thể giữ nguyên API domain trong khi implementation được thay bằng query mechanism phù hợp với backend.

## Kiểm thử repository fragment

Nên kiểm thử cả logic tạo predicate và tích hợp với query engine:

1. Không có filter: xác nhận quy tắc mặc định, ví dụ trả tất cả sản phẩm trong phạm vi được phép.
2. Chỉ lọc category: chỉ sản phẩm đúng danh mục được trả về.
3. Chỉ lọc name: xử lý đúng chữ hoa/thường và tên null.
4. Lọc khoảng giá: kiểm tra biên bằng, nhỏ hơn và lớn hơn.
5. Lọc active với cả true và false; xác nhận null nghĩa là không lọc.
6. Kết hợp AND và nhóm OR: kiểm tra đúng dấu ngoặc logic.
7. `countMatching` bằng số phần tử `search` trả về khi dữ liệu không đổi.
8. `existsMatching` đúng với cả trường hợp có và không có kết quả.
9. Sort và pagination: kiểm tra tie-breaker, offset, limit và dữ liệu thay đổi giữa các lần gọi.
10. Cấu hình sai query engine: xác nhận kiểm thử tích hợp phát hiện criteria không tương thích.

Unit test cho `ProductPredicates` giúp xác nhận từng điều kiện độc lập. Integration test cần khởi tạo repository fragment, `KeyValueOperations`, adapter và query engine thực tế để xác nhận toàn bộ đường truy vấn.

## Kết luận

Custom repository fragment giúp gom truy vấn nghiệp vụ có nhiều bộ lọc tùy chọn vào một API rõ ràng. Implementation tạo Predicate từ các điều kiện hiện diện, kết hợp AND/OR theo quy tắc domain, bọc trong `KeyValueQuery` và gọi `find`, `count` hoặc `exists` qua `KeyValueOperations`. Cần cấu hình query engine hiểu đúng Predicate, xác thực filter, xác minh sort/paging và đánh giá chi phí trên adapter thực tế. Khi nhu cầu truy vấn vượt khả năng của Map adapter, có thể giữ fragment làm ranh giới domain và thay implementation bằng backend hỗ trợ tốt hơn.
