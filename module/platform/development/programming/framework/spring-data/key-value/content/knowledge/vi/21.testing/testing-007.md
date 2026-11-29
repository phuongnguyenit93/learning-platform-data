# Kiểm tra thứ tự ổn định, phân trang và tổng số phần tử

Một truy vấn phân trang chỉ đáng tin cậy khi ba phần được kiểm tra cùng nhau: **thứ tự kết quả**, **ranh giới của từng trang** và **tổng số phần tử phù hợp**. Một danh sách có đúng số phần tử nhưng thứ tự thay đổi giữa các lần gọi vẫn có thể làm giao diện lặp hoặc bỏ sót bản ghi. Tương tự, trang đầu có thể đúng nhưng tổng số lại bị tính theo số phần tử trong trang thay vì toàn bộ tập kết quả.

Với Spring Data KeyValue, có thể dùng `KeyValueQuery` để mang criteria, `Sort`, offset và số hàng cần trả về; `KeyValueOperations.find` lấy nội dung trang, còn `count` đếm các entity thỏa criteria. Khi dùng Map adapter, cần kiểm tra rõ thứ tự bằng sort tường minh vì thứ tự duyệt Map không phải thứ tự nghiệp vụ được bảo đảm.

## Ba hợp đồng cần kiểm tra

| Hợp đồng | Câu hỏi cần trả lời | Cách xác minh |
|---|---|---|
| Thứ tự ổn định | Cùng dữ liệu và cùng sort có trả cùng thứ tự không? | Sort theo tiêu chí nghiệp vụ và tie-breaker duy nhất |
| Phân trang | Offset/limit có trả đúng lát cắt của danh sách đã sắp xếp không? | Kiểm tra từng trang, ranh giới và phần tử trùng/lọt |
| Tổng số | Count có đếm toàn bộ entity khớp điều kiện không? | So sánh count với tổng tập kết quả, không phải page size |

Các kiểm thử này nên dùng một bộ dữ liệu có chủ ý chứa các giá trị sort trùng nhau, dữ liệu không khớp criteria và số phần tử không chia hết cho page size. Fixture đơn giản nhưng có thể phát hiện nhiều lỗi thường gặp.

## Vì sao cần tie-breaker?

Giả sử ứng dụng sắp xếp sản phẩm theo thời điểm tạo tăng dần. Hai sản phẩm có thể được tạo trong cùng một đơn vị thời gian và có cùng giá trị `createdAt`. Nếu chỉ sort theo thuộc tính này, comparator xem hai sản phẩm là bằng nhau; thứ tự tương đối giữa chúng có thể phụ thuộc thứ tự đầu vào hoặc implementation.

Hãy thêm ID duy nhất làm tiêu chí phụ:

~~~java
Sort sort = Sort.by(
        Sort.Order.asc("createdAt"),
        Sort.Order.asc("id")
);
~~~

Tiêu chí đầu tiên xác định thứ tự nghiệp vụ. ID chỉ được dùng để phá hòa khi `createdAt` bằng nhau. Nếu ID duy nhất trong keyspace, tổ hợp hai tiêu chí tạo ra thứ tự toàn phần cho các entity trong tập dữ liệu.

Không dùng thứ tự duyệt của `HashMap` để phá hòa. `HashMap` không cam kết thứ tự; `LinkedHashMap` giữ thứ tự chèn theo cấu hình mặc định, còn `TreeMap` sắp xếp theo key. Những đặc tính đó không thay thế sort nghiệp vụ trên thuộc tính entity.

## Fixture phù hợp cho kiểm thử

Ví dụ dùng entity `Product` với ID, thời điểm tạo và trạng thái:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private long createdAt;
    private boolean active;

    protected Product() {
    }

    public Product(String id, long createdAt, boolean active) {
        this.id = id;
        this.createdAt = createdAt;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public long getCreatedAt() {
        return createdAt;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

Dữ liệu kiểm thử được chọn để có hai sản phẩm cùng thời điểm tạo, một sản phẩm không hoạt động và tổng số kết quả hoạt động không chia hết cho page size:

| ID | createdAt | active | Có khớp criteria active không? |
|---|---:|---|---|
| P-03 | 20 | true | Có |
| P-02 | 10 | true | Có |
| P-01 | 10 | true | Có |
| P-04 | 5 | false | Không |

Với sort `createdAt ASC, id ASC`, danh sách khớp đầy đủ phải là `P-01, P-02, P-03`. Nếu page size là 2, trang đầu chứa P-01 và P-02; trang thứ hai chỉ chứa P-03; tổng số phù hợp vẫn là 3.

## Cấu hình kiểm thử với MapKeyValueAdapter

Một test có thể tạo adapter và template mới trước mỗi trường hợp. Như vậy, dữ liệu từ test trước không rò sang test sau:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);

KeyValueOperations operations = new KeyValueTemplate(adapter);
~~~

Ở đây `ConcurrentHashMap` là Map nền, `PredicateQueryEngine` xử lý Java `Predicate`, còn `PathSortAccessor` tạo comparator theo property path. Các thành phần này cần tương thích với kiểu criteria và sort mà test gửi vào.

Map adapter phù hợp để kiểm tra logic mapping, criteria, thứ tự và phân trang trong một tiến trình. Kết quả này không chứng minh backend khác có cùng cách sort, paging, transaction hoặc độ bền dữ liệu.

## Ví dụ JUnit kiểm tra sort, trang và count

Đoạn test dưới đây khởi tạo một kho mới cho mỗi test, nạp fixture, rồi kiểm tra thứ tự và tổng số:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Predicate;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.map.MapKeyValueAdapter;

class ProductQueryPaginationTest {

    private KeyValueOperations operations;

    private final Sort stableSort = Sort.by(
            Sort.Order.asc("createdAt"),
            Sort.Order.asc("id")
    );

    @BeforeEach
    void setUp() {
        KeyValueAdapter adapter = new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new PredicateQueryEngine(new PathSortAccessor())
        );
        operations = new KeyValueTemplate(adapter);

        operations.insert(new Product("P-03", 20, true), "products", "P-03");
        operations.insert(new Product("P-02", 10, true), "products", "P-02");
        operations.insert(new Product("P-01", 10, true), "products", "P-01");
        operations.insert(new Product("P-04", 5, false), "products", "P-04");
    }

    @Test
    void returnsStableOrderAcrossRepeatedQueries() {
        List<String> first = ids(findPage(0, 10));
        List<String> second = ids(findPage(0, 10));

        assertEquals(List.of("P-01", "P-02", "P-03"), first);
        assertEquals(first, second);
    }

    @Test
    void splitsSortedResultsIntoNonOverlappingPages() {
        List<String> firstPage = ids(findPage(0, 2));
        List<String> secondPage = ids(findPage(2, 2));

        assertEquals(List.of("P-01", "P-02"), firstPage);
        assertEquals(List.of("P-03"), secondPage);
    }

    @Test
    void countReturnsAllMatchingRowsRatherThanCurrentPageSize() {
        Predicate<Product> active = Product::isActive;
        KeyValueQuery<Predicate<Product>> pageQuery = query(active, 0, 2);

        assertEquals(2, ids(operations.find(pageQuery, Product.class)).size());
        assertEquals(3, operations.count(pageQuery, Product.class));
    }

    @Test
    void pageBeyondEndIsEmptyButTotalCountRemainsUnchanged() {
        Predicate<Product> active = Product::isActive;
        KeyValueQuery<Predicate<Product>> pageQuery = query(active, 3, 2);

        assertEquals(List.of(), ids(operations.find(pageQuery, Product.class)));
        assertEquals(3, operations.count(pageQuery, Product.class));
    }

    private List<Product> findPage(long offset, int rows) {
        List<Product> result = new ArrayList<>();
        operations.find(
                query(Product::isActive, offset, rows),
                Product.class
        ).forEach(result::add);
        return result;
    }

    private KeyValueQuery<Predicate<Product>> query(
            Predicate<Product> criteria,
            long offset,
            int rows
    ) {
        KeyValueQuery<Predicate<Product>> query = new KeyValueQuery<>(criteria);
        query.setSort(stableSort);
        query.setOffset(offset);
        query.setRows(rows);
        return query;
    }

    private List<String> ids(Iterable<Product> products) {
        List<String> result = new ArrayList<>();
        products.forEach(product -> result.add(product.getId()));
        return result;
    }
}
~~~

Test minh họa các hợp đồng:

- Hai lần truy vấn cùng dữ liệu và cùng sort cho thứ tự giống nhau.
- Tie-breaker ID sắp xếp ổn định hai sản phẩm có cùng `createdAt`.
- Hai trang ghép lại thành đúng danh sách đã sắp xếp, không trùng và không thiếu phần tử.
- `count(query, Product.class)` trả tổng số entity khớp criteria, không phải số entity trong trang.
- Offset vượt quá số kết quả trả về trang rỗng, nhưng count vẫn giữ tổng số phù hợp.

Vì `KeyValueOperations.find` trả về `Iterable`, helper chuyển kết quả sang list bằng `forEach` thay vì giả định Iterable có phương thức `stream()`. Khi cần biên dịch test trên phiên bản Java cũ, có thể thay `List.of` bằng `Arrays.asList`.

## Đếm tổng số và xây dựng Page

`KeyValueOperations.find(query, type)` trả về các entity trong trang. `KeyValueOperations.count(query, type)` đếm entity thỏa criteria trong keyspace. Trong hợp đồng query engine, thao tác count nhận criteria và keyspace; không nhận sort, offset hay rows. Vì vậy, count là tổng số phần tử khớp điều kiện, độc lập với page size.

Nếu API ứng dụng cần trả về Spring Data `Page<T>`, service có thể kết hợp nội dung trang với count:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public Page<Product> findActive(Pageable pageable) {
    Predicate<Product> criteria = Product::isActive;

    Sort sort = pageable.getSort().and(
            Sort.by(Sort.Order.asc("id"))
    );

    KeyValueQuery<Predicate<Product>> pageQuery =
            new KeyValueQuery<>(criteria);
    pageQuery.setSort(sort);
    pageQuery.setOffset(pageable.getOffset());
    pageQuery.setRows(pageable.getPageSize());

    List<Product> content = new ArrayList<>();
    operations.find(pageQuery, Product.class).forEach(content::add);

    long total = operations.count(
            new KeyValueQuery<>(criteria),
            Product.class
    );

    return new PageImpl<>(content, pageable, total);
}
~~~

Ví dụ minh họa cách ghép hai kết quả. Trong ứng dụng thực tế, hãy xác định chính sách sort cho phép và bảo đảm ID được thêm làm tie-breaker đúng một lần. Nếu sort do client cung cấp, chỉ chấp nhận các property đã được cho phép. Cũng cần kiểm tra page size và offset để tránh truy vấn quá lớn.

Hai lời gọi `find` và `count` là hai thao tác riêng. Khi dữ liệu thay đổi giữa hai lần gọi, nội dung trang và tổng số có thể phản ánh hai trạng thái khác nhau. `PageImpl` không tự tạo transaction hoặc snapshot cho adapter.

## Phân biệt thứ tự ổn định với snapshot nhất quán

Sort toàn phần giải quyết sự mơ hồ thứ tự khi tập dữ liệu không đổi. Nó không khóa dữ liệu và không đảm bảo các trang được đọc tại cùng một thời điểm.

Ví dụ:

1. Trang đầu lấy offset 0, size 2 và trả P-01, P-02.
2. Một entity mới P-00 được thêm vào đầu thứ tự.
3. Trang thứ hai lấy offset 2, size 2 và có thể trả P-02, P-03.

P-02 xuất hiện ở cả hai trang vì vị trí của các entity đã dịch chuyển. Một bản ghi bị xóa trước offset cũng có thể khiến bản ghi bị bỏ qua. Đây là đặc tính của offset pagination trên tập dữ liệu thay đổi.

Nếu nghiệp vụ yêu cầu nhiều trang phản ánh cùng một snapshot, backend cần cung cấp transaction/snapshot phù hợp hoặc ứng dụng phải dùng một mốc dữ liệu cố định. Với backend hỗ trợ cursor/keyset, có thể tiếp tục từ cặp giá trị sort cuối cùng như `(createdAt, id)`; query engine phải thực thi điều kiện cursor tương ứng. Map adapter không tự cung cấp snapshot bền vững qua nhiều request.

## Các trường hợp biên cần kiểm tra

| Trường hợp | Kết quả mong đợi |
|---|---|
| Không có entity khớp criteria | Trang rỗng, count bằng 0 |
| Page size bằng 1 | Mỗi trang tối đa một entity |
| Offset bằng tổng số phần tử | Trang rỗng, count không đổi |
| Offset lớn hơn tổng số | Trang rỗng, không lỗi do truy cập ngoài phạm vi |
| Tổng số không chia hết cho page size | Trang cuối có ít phần tử hơn |
| Nhiều entity có cùng sort key | Tie-breaker quyết định thứ tự |
| Sort không khai báo | Không kiểm tra một thứ tự Map cụ thể |
| Property sort có giá trị null | Kết quả theo chính sách null của accessor/backend |
| Dữ liệu đổi giữa hai trang | Kiểm tra và ghi nhận giới hạn offset pagination |
| Dữ liệu đổi giữa find và count | Chấp nhận khác snapshot hoặc dùng cơ chế snapshot của backend |

Đặc biệt, không viết test kỳ vọng thứ tự của `HashMap` khi query không có Sort. Test khi đó chỉ nên kiểm tra tập phần tử, chẳng hạn so sánh set ID, hoặc thêm sort tường minh nếu thứ tự là một phần của hợp đồng.

## Kiểm thử với Repository và adapter thực tế

Các test dùng trực tiếp `KeyValueOperations` xác nhận query, sort accessor và adapter. Nếu ứng dụng công bố repository, nên có thêm integration test cho repository proxy và query method được sử dụng:

- Xác nhận repository dùng đúng keyspace và adapter.
- Xác nhận phương thức query nhận `Sort` hoặc `Pageable` được cấu hình đúng.
- Xác nhận query creator tạo criteria tương thích với query engine.
- Xác nhận sort accessor được sử dụng trong đường repository.
- Xác nhận count của query method có cùng tiêu chí lọc với content.

Không suy ra mọi Map repository đều hỗ trợ mọi dạng `Page<T>` hoặc `Pageable` chỉ từ việc `KeyValueQuery` có offset và rows. Hãy kiểm tra chữ ký query method và khả năng của phiên bản Spring Data KeyValue đang dùng.

Khi thay Map adapter bằng backend khác, giữ lại các test hợp đồng quan trọng nhưng chạy lại trên adapter thật. Backend có thể khác về collation, null ordering, sort native, snapshot, transaction và cách tính count.

## Checklist trước khi phát hành truy vấn phân trang

1. Criteria lọc đúng tập dữ liệu cần hiển thị.
2. Sort có tiêu chí nghiệp vụ và tie-breaker duy nhất.
3. Test lặp lại cùng query trên cùng fixture cho cùng thứ tự.
4. Offset và rows trả đúng lát cắt của danh sách đã sắp xếp.
5. Các trang liền kề không trùng và không thiếu khi dữ liệu không đổi.
6. Trang cuối và trang vượt cuối được xử lý đúng.
7. Count phản ánh toàn bộ tập phù hợp, không phải page size.
8. Find và count dùng cùng criteria.
9. Có ghi nhận giới hạn khi dữ liệu thay đổi giữa các request.
10. Integration test chạy trên adapter/backend triển khai thật.

## Kết luận

Kiểm thử phân trang cần xác minh đồng thời thứ tự, nội dung từng trang và tổng số. Dùng sort có tie-breaker duy nhất để tạo thứ tự toàn phần; dùng offset/rows để lấy lát cắt; dùng `count(query, type)` để đếm toàn bộ phần tử khớp criteria. Với Map adapter, không dựa vào thứ tự duyệt Map và không nhầm page size với snapshot nhất quán. Hãy kiểm thử dữ liệu trùng sort key, trang cuối, offset vượt cuối và thay đổi dữ liệu giữa các lần gọi trên adapter thực tế.
