# Tích hợp QueryEngine có tiêu chí và kiểu sắp xếp tương thích

Trong Spring Data KeyValue, `KeyValueQuery` mô tả điều kiện tìm kiếm, thứ tự sắp xếp, offset và số phần tử cần lấy. `QueryEngine` nhận các thông tin đó rồi thực thi truy vấn trên `KeyValueAdapter`. Khi xây dựng adapter hoặc query engine tùy chỉnh, điều quan trọng là kiểu criteria và kiểu sort phải khớp ở cả ba nơi: query object, accessor phân giải query và engine thực thi.

Ví dụ, một query có thể chứa Java `Predicate<Product>` và sort được chuyển thành `Comparator<?>`. Nếu engine khai báo criteria là `InventoryCriteria` nhưng query lại chứa `Predicate<Product>`, accessor không thể phân giải đúng điều kiện. Tương tự, nếu engine mong đợi `Comparator<?>` nhưng sort accessor trả về một representation khác, việc sắp xếp không thể được thực thi đúng.

## Các thành phần trong đường truy vấn

| Thành phần | Vai trò |
|---|---|
| `KeyValueQuery<T>` | Mang criteria, `Sort`, offset và giới hạn số hàng |
| `CriteriaAccessor<T>` | Đọc và chuyển criteria từ query sang kiểu engine cần |
| `SortAccessor<T>` | Đọc `Sort` và chuyển nó sang kiểu sort mà engine cần |
| `QueryEngine<ADAPTER, CRITERIA, SORT>` | Kết hợp adapter, criteria type và sort type để thực thi truy vấn |
| `KeyValueAdapter` | Trừu tượng hóa thao tác đọc/ghi trên kho key–value |
| `AbstractKeyValueAdapter` | Lớp nền giữ QueryEngine và ủy quyền find/count cho engine |
| `QueryEngineFactory` | Tạo QueryEngine trong cấu hình repository |

Luồng xử lý:

~~~mermaid
flowchart TD
    A["KeyValueQuery<?>"] --> B["CriteriaAccessor.resolve"]
    A --> C["SortAccessor.resolve"]
    B --> D["CRITERIA"]
    C --> E["SORT"]
    D --> F["QueryEngine"]
    E --> F
    G["KeyValueAdapter"] --> F
    F --> H["execute(criteria, sort, offset, rows, keyspace)"]
    H --> I["Kết quả"]
~~~

`QueryEngine` là lớp nền trích xuất thuộc tính query rồi gọi các phương thức thực thi chuyên biệt. Nó có ba tham số generic:

- `ADAPTER extends KeyValueAdapter`: loại adapter mà engine truy cập.
- `CRITERIA`: kiểu criteria sau khi được phân giải.
- `SORT`: kiểu sort sau khi được phân giải.

Ba tham số này tạo thành hợp đồng kiểu của engine. Khi thiết kế engine, cần chọn chúng dựa trên cách adapter đọc dữ liệu và cách criteria/sort được biểu diễn.

## CriteriaAccessor: phân giải điều kiện

`CriteriaAccessor<T>` có phương thức `resolve(KeyValueQuery<?> query)`. Nó đọc `query.getCriteria()` và có thể chuyển đổi criteria sang kiểu mà query engine mong đợi. Giá trị trả về có thể null nếu query không có criteria. Nếu criteria không hợp lệ với accessor, implementation có thể ném `IllegalArgumentException`.

Ví dụ, query engine dùng Java Predicate thì criteria sau khi phân giải phải là `Predicate<?>`. `PredicateQueryEngine` đã cung cấp sẵn cơ chế tương ứng. Với criteria domain riêng, cần viết accessor kiểm tra kiểu và trả về đúng object:

~~~java
public record InventoryCriteria(String warehouse, int minimumStock) {

    public boolean matches(Inventory inventory) {
        return warehouse.equals(inventory.getWarehouse())
                && inventory.getAvailable() >= minimumStock;
    }
}
~~~

Accessor cho criteria riêng có thể được triển khai như sau:

~~~java
import org.springframework.data.keyvalue.core.CriteriaAccessor;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public final class InventoryCriteriaAccessor
        implements CriteriaAccessor<InventoryCriteria> {

    @Override
    public InventoryCriteria resolve(KeyValueQuery<?> query) {
        Object criteria = query.getCriteria();

        if (criteria == null) {
            return null;
        }

        if (criteria instanceof InventoryCriteria inventoryCriteria) {
            return inventoryCriteria;
        }

        throw new IllegalArgumentException(
                "Expected InventoryCriteria but got "
                        + criteria.getClass().getName()
        );
    }
}
~~~

Kiểm tra kiểu ngay tại accessor giúp phát hiện cấu hình không tương thích ở ranh giới query. Không ép kiểu mù từ `Object` sang criteria mong đợi; lỗi khi đó sẽ xuất hiện muộn hơn trong quá trình thực thi và khó truy nguyên hơn.

## SortAccessor: phân giải thứ tự sắp xếp

`SortAccessor<T>` đọc `query.getSort()` và có thể chuyển `Sort` thành representation mà engine sử dụng. Nếu query không có sort, `resolve(query)` trả về null.

Spring Data KeyValue có hai accessor dựng sẵn thường gặp:

| Accessor | Kiểu sort trả về | Cách hoạt động |
|---|---|---|
| `SpelSortAccessor` | `Comparator<?>` | Tạo `SpelPropertyComparator` để đọc property bằng SpEL |
| `PathSortAccessor` | `Comparator<?>` | Tạo `PropertyPathComparator` để đọc property bằng Spring Data PropertyPath |

`PathSortAccessor` có từ Spring Data KeyValue 3.1.10. Nếu cần hỗ trợ phiên bản cũ hơn, hãy kiểm tra API có sẵn và chọn accessor tương thích.

Ví dụ dùng `PathSortAccessor`:

~~~java
import java.util.Comparator;

import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.SortAccessor;

SortAccessor<Comparator<?>> sortAccessor = new PathSortAccessor();
~~~

Nếu engine khai báo sort type là `Comparator<?>`, accessor phải trả về comparator tương thích. Nếu muốn engine dùng một cấu trúc sort riêng, hãy viết `SortAccessor<CustomSort>` và để engine nhận đúng `CustomSort`.

Sort chỉ là yêu cầu sắp xếp. Accessor không tự bảo đảm backend có index hoặc khả năng sort native. Query engine/adapter quyết định sắp xếp trong bộ nhớ hay chuyển yêu cầu xuống kho dữ liệu.

## QueryEngine: hợp đồng generic và điểm thực thi

Lớp nền có dạng:

~~~java
public abstract class QueryEngine<
        ADAPTER extends KeyValueAdapter,
        CRITERIA,
        SORT
> {

    protected QueryEngine(
            CriteriaAccessor<CRITERIA> criteriaAccessor,
            SortAccessor<SORT> sortAccessor
    ) {
        // Khởi tạo hai accessor.
    }

    public abstract Collection<?> execute(
            CRITERIA criteria,
            SORT sort,
            long offset,
            int rows,
            String keyspace
    );

    public abstract long count(CRITERIA criteria, String keyspace);
}
~~~

Đây là phần chữ ký rút gọn để thấy mối quan hệ kiểu; khi triển khai thực tế, kế thừa constructor và các method của `QueryEngine` từ phiên bản Spring Data KeyValue đang dùng. Engine còn có overload `execute` nhận `KeyValueQuery`, tự phân giải criteria/sort và chuyển tiếp offset, rows, keyspace đến phương thức thực thi.

Đoạn mã trên mô tả chữ ký của API, không phải lớp `QueryEngine` mà ứng dụng cần viết lại. Khi tạo engine riêng, hãy kế thừa lớp framework và triển khai hai phương thức abstract theo đúng generic đã chọn.

Hai phương thức thực thi cốt lõi có ý nghĩa:

- `execute(criteria, sort, offset, rows, keyspace)` trả về các value thỏa điều kiện, đã áp dụng sort và giới hạn kết quả.
- `count(criteria, keyspace)` đếm số value thỏa criteria. Đếm không áp dụng offset, rows hay sort.

Trong engine tùy chỉnh, cần bảo đảm thứ tự xử lý hợp lý: lọc theo criteria, sắp xếp theo sort nếu có, sau đó mới áp dụng offset và rows. Nếu áp dụng giới hạn trước khi sort, kết quả trang sẽ không đại diện cho thứ tự toàn bộ tập dữ liệu.

## Ghép các kiểu tương thích

Ví dụ với `PredicateQueryEngine`:

~~~java
import java.util.Comparator;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.map.MapKeyValueAdapter;

KeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);
~~~

Trong cấu hình này:

| Vị trí | Kiểu |
|---|---|
| Criteria trong `KeyValueQuery` | `java.util.function.Predicate<?>` |
| Criteria mà engine xử lý | `Predicate<?>` |
| Sort accessor | `PathSortAccessor` |
| Sort mà engine nhận | `Comparator<?>` |

Các kiểu khớp nhau: `PredicateQueryEngine` là `QueryEngine<KeyValueAdapter, Predicate<?>, Comparator<?>>`. `PathSortAccessor` trả comparator phù hợp với tham số sort. Nếu bỏ sort khỏi query, accessor trả null và engine không thực hiện sắp xếp theo yêu cầu query.

Để dùng SpEL criteria cùng comparator từ property path, có thể cấu hình `SpelQueryEngine` với sort accessor:

~~~java
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.SpelQueryEngine;

SpelQueryEngine queryEngine = new SpelQueryEngine(new PathSortAccessor());
~~~

Ở đây criteria vẫn phải là biểu thức/criteria SpEL mà `SpelQueryEngine` hiểu; việc thay sort accessor không thay đổi kiểu criteria. Criteria và sort là hai hợp đồng riêng, có thể tùy chỉnh độc lập nhưng mỗi phần phải tương thích với engine.

## Tạo QueryEngine với criteria riêng

Khi query không thể biểu diễn phù hợp bằng Predicate hoặc SpEL, có thể tạo criteria domain riêng và query engine chuyên biệt. Ví dụ `InventoryCriteria` ở trên cùng comparator property path:

Với template, caller có thể truyền trực tiếp criteria riêng trong `KeyValueQuery`:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<InventoryCriteria> query = new KeyValueQuery<>(
        new InventoryCriteria("WH-A", 5)
);
query.setSort(Sort.by(
        Sort.Order.asc("available"),
        Sort.Order.asc("id")
));

Iterable<Inventory> matches = operations.find(query, Inventory.class);
~~~

Ví dụ này chỉ chạy khi adapter của `operations` được gắn `InventoryQueryEngine` và sort accessor trả comparator tương thích. Nếu template đang dùng engine mặc định SpEL, criteria `InventoryCriteria` sẽ không được xử lý như mong muốn.

~~~java
import java.util.Collection;
import java.util.Comparator;

import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.QueryEngine;

public final class InventoryQueryEngine
        extends QueryEngine<KeyValueAdapter, InventoryCriteria, Comparator<?>> {

    public InventoryQueryEngine() {
        super(new InventoryCriteriaAccessor(), new PathSortAccessor());
    }

    @Override
    public Collection<?> execute(
            InventoryCriteria criteria,
            Comparator<?> sort,
            long offset,
            int rows,
            String keyspace
    ) {
        // Lấy value trong keyspace qua getRequiredAdapter().
        // Lọc value bằng criteria.matches(...).
        // Nếu sort != null, sắp xếp bằng Comparator đã phân giải.
        // Sau đó áp dụng offset và rows, rồi trả về Collection.
        throw new UnsupportedOperationException("Implement storage execution");
    }

    @Override
    public long count(InventoryCriteria criteria, String keyspace) {
        // Đếm value thỏa criteria trong keyspace.
        throw new UnsupportedOperationException("Implement storage count");
    }
}
~~~

Đây là skeleton thể hiện hợp đồng generic; phần đọc value, lọc, sort và phân trang phải được triển khai theo adapter thực tế. `getRequiredAdapter()` cung cấp adapter đã đăng ký cho engine. Với backend có query native, engine có thể chuyển criteria và sort thành truy vấn native thay vì tải toàn bộ value về JVM.

Khi custom engine sử dụng `KeyValueAdapter` làm tham số generic, nó có thể làm việc với nhiều adapter miễn là các thao tác mà engine gọi được hỗ trợ. Nếu engine cần API đặc thù, hãy khai báo adapter type cụ thể và triển khai adapter tương ứng; đừng ép kiểu sang implementation không được bảo đảm.

## Đăng ký engine qua MapKeyValueAdapter

`MapKeyValueAdapter` có constructor nhận query engine:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(
                ConcurrentHashMap.class,
                new InventoryQueryEngine()
        );
    }

    @Bean
    KeyValueOperations keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
~~~

Khi dùng constructor nhận `QueryEngine`, adapter sẽ dùng engine đó cho các thao tác find/count. Constructor mặc định của `MapKeyValueAdapter` dùng `ConcurrentHashMap` làm Map nền; nếu không truyền engine riêng, `AbstractKeyValueAdapter` mặc định dùng `SpelQueryEngine`.

## Khi xây dựng adapter riêng

`KeyValueAdapter` định nghĩa các thao tác lưu trữ cơ bản như `put`, `get`, `delete`, `contains`, `count(keyspace)`, `getAllOf`, `entries`, `deleteAllOf` và `clear`. Adapter ánh xạ các thao tác này sang API native của kho dữ liệu.

`AbstractKeyValueAdapter` giữ một `QueryEngine` và cung cấp phần triển khai truy vấn `find`/`count(KeyValueQuery, keyspace)` bằng cách ủy quyền cho engine. Adapter tùy chỉnh có thể kế thừa lớp này, truyền engine qua constructor `super(queryEngine)`, rồi triển khai các thao tác primitive theo backend. Engine truy cập adapter đã đăng ký thông qua `getRequiredAdapter()`.

Nếu truyền `null` làm query engine cho constructor của `AbstractKeyValueAdapter`, lớp nền sử dụng `SpelQueryEngine` mặc định. Vì vậy, khi adapter cần criteria riêng, phải truyền engine tương ứng thay vì trông chờ lớp nền tự suy ra kiểu criteria.

Một engine có thể gọi các API chung như `getAllOf(keyspace)` rồi lọc/sắp xếp trong JVM. Với backend có query native, engine có thể chuyển criteria và sort thành truy vấn phía server để tận dụng index và giới hạn dữ liệu truyền về. Chọn cách triển khai dựa trên khả năng thật của backend, không chỉ dựa trên generic type.

## Đăng ký QueryEngineFactory cho Repository

Khi repository infrastructure cần tạo engine, có thể dùng `QueryEngineFactory`. Factory cung cấp phương thức `create()` trả về một `QueryEngine<?, ?, ?>`:

~~~java
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;

public final class InventoryQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new InventoryQueryEngine();
    }
}
~~~

Với Map Repository, có thể đăng ký factory qua `@EnableMapRepositories`; thuộc tính `queryEngineFactory` có từ Spring Data KeyValue 3.3.1:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.inventory",
        queryEngineFactory = InventoryQueryEngineFactory.class
)
public class InventoryRepositoryConfiguration {
}
~~~

Factory và query creator phải tạo ra criteria tương thích. `@EnableMapRepositories` mặc định dùng `PredicateQueryCreator`, tức query method dẫn xuất sẽ tạo criteria dạng `Predicate`. Nếu engine tùy chỉnh mong đợi `InventoryCriteria`, cần cấu hình `queryCreator` tương ứng để tạo đúng kiểu criteria; chỉ thay `queryEngineFactory` là chưa đủ. Nếu không cần derived query, có thể gọi `KeyValueOperations` trực tiếp với `KeyValueQuery<InventoryCriteria>`.

## Tương thích giữa QueryCreator và QueryEngine

Repository derived query có thêm một thành phần tạo criteria từ tên method:

| Thành phần | Kết quả cần thống nhất |
|---|---|
| `QueryCreator` | Tạo criteria có kiểu xác định |
| `KeyValueQuery` | Chứa criteria đó |
| `CriteriaAccessor` | Phân giải đúng kiểu criteria |
| `QueryEngine` | Nhận đúng kiểu criteria sau khi phân giải |
| `SortAccessor` | Trả đúng kiểu sort mà engine khai báo |

Ví dụ, nếu `QueryCreator` tạo `Predicate<Product>`, `CriteriaAccessor` phải trả Predicate và engine phải xử lý Predicate. Nếu muốn criteria là `InventoryCriteria`, query creator tùy chỉnh phải tạo object này; accessor và engine cùng khai báo `InventoryCriteria`.

Không nên cấu hình query creator và engine độc lập mà không kiểm tra kiểu đầu ra/đầu vào. Lỗi mismatch thường xuất hiện khi query chạy, dù ứng dụng có thể khởi động thành công.

## Quy trình kiểm tra một tích hợp mới

Trước khi đưa query engine tùy chỉnh vào ứng dụng, hãy xác minh lần lượt:

1. **Criteria type:** xác định kiểu criteria được đặt trong `KeyValueQuery`.
2. **Criteria accessor:** xác nhận accessor trả đúng kiểu, xử lý null và từ chối criteria không hợp lệ.
3. **Sort type:** xác định engine cần `Comparator<?>` hay representation riêng.
4. **Sort accessor:** xác nhận kiểu trả về tương thích và hành vi khi query không có sort.
5. **Query engine:** kiểm tra generic `ADAPTER, CRITERIA, SORT` cùng chữ ký `execute` và `count`.
6. **Adapter:** xác nhận adapter đã gắn engine và engine truy cập đúng keyspace.
7. **Repository query creator:** nếu dùng derived query, bảo đảm query creator tạo đúng criteria type.
8. **Pagination:** lọc, sort rồi mới áp dụng offset và rows.
9. **Count:** đếm toàn bộ phần tử khớp criteria, không áp dụng giới hạn trang.
10. **Error path:** kiểm thử criteria sai kiểu, sort property không tồn tại và lỗi backend.

## Ma trận kiểm thử

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Query không có criteria | Engine áp dụng semantics mặc định đã thiết kế |
| Query có criteria đúng kiểu | Accessor trả đúng object và kết quả lọc chính xác |
| Query có criteria sai kiểu | Accessor báo lỗi rõ ràng, không ClassCastException muộn |
| Query không có Sort | Sort accessor trả null; engine không sort ngoài ý muốn |
| Query có Sort | Comparator/representation được áp dụng đúng chiều và property |
| Property sort không tồn tại | Lỗi được phát hiện và thông báo có ích |
| Offset và rows | Kết quả đúng trang sau khi lọc và sort |
| Count có offset/rows | Count vẫn phản ánh tổng số phần tử phù hợp, không chỉ số phần tử trong trang |
| Query qua Repository | QueryCreator, accessor và engine dùng cùng criteria type |
| Query qua Template | KeyValueOperations truyền KeyValueQuery đến đúng adapter/engine |

Nên có unit test riêng cho criteria accessor và sort accessor, unit test cho thuật toán lọc/sắp xếp của engine, cùng integration test khởi tạo adapter, template và repository như cấu hình triển khai.

## Lỗi tích hợp thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `IllegalArgumentException` khi resolve criteria | Criteria không đúng kiểu accessor mong đợi | Kiểm tra `KeyValueQuery.getCriteria()` và QueryCreator |
| `ClassCastException` trong engine | Generic criteria/sort khai báo không khớp với giá trị runtime | Đồng bộ ba tham số generic với hai accessor |
| Sort không có tác dụng | Query không có Sort hoặc accessor không được engine sử dụng | Kiểm tra `setSort`, SortAccessor và wiring |
| Sort sai property | Property path hoặc SpEL không truy cập được thuộc tính | Xác minh getter, đường dẫn và comparator |
| Derived query lỗi nhưng template query chạy | QueryCreator của repository tạo criteria khác với criteria dùng trực tiếp | Cấu hình queryCreator tương thích |
| Query chạy nhưng chậm | Engine lọc/sort toàn bộ value trong bộ nhớ | Dùng backend query native, index hoặc giới hạn dữ liệu |
| Count khác số trang | Count và find có thể chạy ở thời điểm khác; count không áp dụng paging | Dùng snapshot/transaction nếu nghiệp vụ cần cùng trạng thái |

## Kết luận

Một tích hợp QueryEngine đúng phải giữ thống nhất kiểu criteria và kiểu sort từ `KeyValueQuery`, qua `CriteriaAccessor` và `SortAccessor`, đến generic và phương thức thực thi của `QueryEngine`. Adapter chịu trách nhiệm cung cấp dữ liệu; engine chịu trách nhiệm lọc, sắp xếp, phân trang và đếm theo hợp đồng đã chọn. Với repository derived query, `QueryCreator` cũng phải tạo đúng criteria type. Hãy kiểm tra từng ranh giới kiểu và kiểm thử cả đường Template lẫn Repository trước khi dùng adapter tùy chỉnh.

## Tài liệu tham khảo

- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [CriteriaAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/CriteriaAccessor.html)
- [SortAccessor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SortAccessor.html)
- [QueryEngineFactory API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngineFactory.html)
- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
