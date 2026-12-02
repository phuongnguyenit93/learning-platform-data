# Không khớp QueryCreator, QueryEngine hoặc SortAccessor

Khi một Repository lưu và đọc theo ID bình thường nhưng query method dẫn xuất không chạy, trả kết quả sai hoặc sắp xếp không đúng, một nguyên nhân cần kiểm tra là cấu hình `QueryCreator`, `QueryEngine` và `SortAccessor` không tương thích. Ba thành phần này tạo thành một hợp đồng: query creator tạo điều kiện truy vấn, query engine hiểu và thực thi điều kiện đó, còn sort accessor chuyển `Sort` thành dạng mà query engine có thể sử dụng.

Trong `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate` và `KeyValueAdapter` cung cấp đường thực thi truy vấn cho keyspace. Repository query method dùng cơ chế phân tích `PartTree` để tạo `KeyValueQuery`; cấu hình query creator và query engine phải thống nhất về kiểu criteria. Nếu ứng dụng thay một thành phần nhưng giữ nguyên các thành phần còn lại, lỗi thường chỉ xuất hiện khi gọi query method hoặc khi dùng sort/phân trang.

## 1. Ba thành phần đảm nhiệm ba trách nhiệm khác nhau

| Thành phần | Trách nhiệm | Câu hỏi cần trả lời |
|---|---|---|
| `QueryCreator` | Chuyển `PartTree` cùng tham số method thành `KeyValueQuery` | Điều kiện được tạo ra có kiểu criteria nào? |
| `QueryEngine` | Nhận query, tách criteria/sort/offset/rows và thực thi trên `KeyValueAdapter` | Engine có hiểu criteria mà creator tạo ra không? |
| `SortAccessor` | Đọc `Sort` từ `KeyValueQuery` và chuyển thành kiểu sort mà engine yêu cầu | Comparator hoặc store-specific sort có đúng kiểu và đúng semantics không? |

Ba thành phần có thể được hình dung như sau:

```mermaid
flowchart LR
    A[Repository query method] --> B[PartTree + parameters]
    B --> C[QueryCreator]
    C --> D[KeyValueQuery]
    D --> E[CriteriaAccessor]
    D --> F[SortAccessor]
    E --> G[QueryEngine]
    F --> G
    G --> H[KeyValueAdapter]
    H --> I[Keyspace data]
```

`QueryEngine` là lớp generic theo ba kiểu: adapter, criteria và sort. Constructor của nó nhận `CriteriaAccessor` cùng `SortAccessor`; các phương thức thực thi nhận criteria, sort, offset, số hàng cần đọc và keyspace. Vì vậy, kiểu criteria và kiểu sort do hai accessor cung cấp phải phù hợp với engine được tạo.

## 2. Hợp đồng tương thích giữa creator và engine

Một `QueryCreator` có thể tạo query hợp lệ về cú pháp nhưng engine vẫn không thể thực thi nếu nó mong đợi một kiểu criteria khác.

Spring Data KeyValue có hai hướng tạo query tiêu biểu:

| Query creator | Dạng điều kiện được tạo | Query engine tương ứng |
|---|---|---|
| `PredicateQueryCreator` | `Predicate<?>` | `PredicateQueryEngine` |
| `SpelQueryCreator` | `KeyValueQuery<SpelExpression>` | `SpelQueryEngine`, thông qua criteria accessor chuyển biểu thức thành `SpelCriteria` |

`PredicateQueryEngine` thực thi criteria kiểu `Predicate<?>`. `SpelQueryCreator` tạo `KeyValueQuery` chứa `SpelExpression`; `SpelQueryEngine` nhận `SpelCriteria`, bao gồm `SpelExpression` cùng `EvaluationContext`, thông qua criteria accessor. Hai engine đều làm việc với `KeyValueAdapter`, nhưng chúng không hiểu cùng một representation của điều kiện.

`CriteriaAccessor.resolve(query)` chịu trách nhiệm lấy criteria từ `KeyValueQuery` và có thể chuyển đổi sang kiểu mà engine cần. Nếu criteria không hợp lệ với accessor cụ thể, hợp đồng API cho phép ném `IllegalArgumentException`. Đây là một dấu hiệu hữu ích khi stack trace chỉ ra lỗi xảy ra ở bước phân giải criteria.

Ví dụ về một cặp không tương thích:

```text
PredicateQueryCreator
        |
        v
KeyValueQuery<Predicate<?>>
        |
        v
SpelQueryEngine expects SpelCriteria
```

Trong trường hợp này, creator tạo predicate nhưng engine lại cố phân giải criteria như `SpelCriteria`. Tùy accessor và cách cấu hình, lỗi có thể xuất hiện khi kiểm tra criteria, ép kiểu hoặc thực thi query. Nếu lỗi không được phát hiện sớm, kết quả cũng có thể sai vì engine diễn giải query theo một representation khác.

Chiều ngược lại cũng không đúng:

```text
SpelQueryCreator
        |
        v
KeyValueQuery<SpelExpression>
        |
        v
CriteriaAccessor -> SpelCriteria
        |
        v
PredicateQueryEngine expects Predicate<?>
```

Quy tắc quan trọng là query engine phải xử lý được query mà query creator tạo ra. Tài liệu `@EnableMapRepositories` nêu rõ yêu cầu tương thích này.

## 3. Hợp đồng tương thích giữa engine và sort accessor

`SortAccessor<T>` có phương thức `resolve(KeyValueQuery<?> query)`. Nó đọc `query.getSort()` và có thể chuyển `Sort` thành representation phù hợp với engine. Nếu query không khai báo sort, accessor có thể trả về `null`; đây là trường hợp bình thường.

Hai implementation tích hợp sẵn thường gặp:

| Sort accessor | Cách tạo comparator | Đặc điểm |
|---|---|---|
| `PathSortAccessor` | `PropertyPathComparator` | Truy cập thuộc tính theo property path của Spring Data |
| `SpelSortAccessor` | `SpelPropertyComparator` | Đọc thuộc tính bằng Spring Expression Language |

Cả hai có thể cung cấp `Comparator<?>`, nhưng semantics truy cập thuộc tính khác nhau. Vì vậy, cùng kiểu generic chưa chắc đã tương đương về hành vi. Nếu query engine hoặc adapter dựa trên property path, dùng accessor theo SpEL có thể khiến việc truy cập thuộc tính khác với dự kiến; chiều ngược lại cũng vậy.

Khi sort không hoạt động, cần kiểm tra cả ba điểm:

1. `Sort` có thật sự được đưa vào `KeyValueQuery` không?
2. `SortAccessor` có phân giải đúng property và tạo comparator phù hợp không?
3. `QueryEngine` có nhận và sử dụng representation sort đó trong `execute(criteria, sort, offset, rows, keyspace)` không?

Không nên kết luận rằng sort đã được áp dụng chỉ vì query method có `OrderBy` hoặc caller truyền `Sort`. Cần kiểm tra kết quả qua adapter thực tế.

## 4. Các cặp cấu hình thường dùng

Với Map repositories, hướng predicate là lựa chọn mặc định được tài liệu Spring Data KeyValue mô tả cho query derivation. Một cặp thường dùng là:

```text
PredicateQueryCreator
        +
PredicateQueryEngine
        +
PathSortAccessor
```

Với đường truy vấn dựa trên SpEL, cặp tương ứng là:

```text
SpelQueryCreator
        +
SpelQueryEngine
        +
SpelSortAccessor
```

Đây là các cặp để hiểu nguyên tắc tương thích. Cấu hình thực tế có thể dùng factory hoặc adapter riêng; cần kiểm tra default của đúng phiên bản Spring Data trong dự án. Không nên thay một class riêng lẻ theo ví dụ của module khác mà không xác minh phần còn lại của chuỗi.

## 5. Cấu hình query creator và sort accessor cho Map Repository

`@EnableMapRepositories` cung cấp các thuộc tính để cấu hình query derivation:

- `queryCreator`: lớp `AbstractQueryCreator` dùng để tạo PartTree query.
- `queryEngineFactory`: factory cung cấp `QueryEngine`.
- `sortAccessor`: lớp chuyển `Sort` thành representation mà engine sử dụng.

Ví dụ giữ hướng predicate và property-path sorting:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        queryCreator = PredicateQueryCreator.class,
        sortAccessor = PathSortAccessor.class
)
public class MapRepositoryConfiguration {
}
```

Ví dụ này chỉ định rõ query creator và sort accessor cho hướng predicate. `queryEngineFactory` không được ghi đè ở đây nên hạ tầng dùng factory/default phù hợp của cấu hình Map repository trong phiên bản đang chạy. Nếu dự án có factory tùy chỉnh hoặc `KeyValueTemplate`/adapter được tạo thủ công, cần xác minh engine thực tế mà adapter sử dụng.

Các thuộc tính `queryCreator` và `queryEngineFactory` của `@EnableMapRepositories` được bổ sung từ Spring Data KeyValue 3.3.1; `sortAccessor` có từ 3.1.10. Với phiên bản cũ hơn, cấu hình này có thể không tồn tại hoặc có cơ chế khác. Hãy đối chiếu dependency thực tế trước khi sao chép cấu hình.

## 6. Vai trò của `QueryEngineFactory`

`QueryEngineFactory` là hợp đồng tạo `QueryEngine` thông qua phương thức `create()`. Factory được dùng trong cấu hình để cung cấp engine. Khi cấu hình đồng thời query engine và sort accessor, hạ tầng có thể truyền sort accessor đã chọn vào constructor của factory theo quy ước được hỗ trợ.

Một factory tùy chỉnh cần bảo đảm:

- Trả về đúng loại `QueryEngine` cho criteria mà `QueryCreator` tạo ra.
- Dùng `SortAccessor` tương thích với kiểu sort mà engine mong đợi.
- Engine thực thi được `count` và `execute` theo cùng representation criteria.
- Adapter được đăng ký với engine theo cơ chế của hạ tầng/adapter đang dùng.
- Factory có constructor phù hợp với cách Spring Data khởi tạo nó: constructor nhận `SortAccessor` khi cấu hình hỗ trợ truyền accessor, hoặc constructor không tham số khi không dùng cơ chế đó.

Không nên tạo factory chỉ để đổi tên class hoặc bọc một engine không tương thích. Nếu chỉ cần dùng cấu hình mặc định, hãy giữ factory mặc định của module.

## 7. Phân biệt engine do adapter giữ với cấu hình Repository

Một số adapter kế thừa `AbstractKeyValueAdapter`, lớp này giữ một `QueryEngine` để ủy quyền các thao tác `find` và `count`. `MapKeyValueAdapter` cũng có constructor nhận `QueryEngine` hoặc `SortAccessor`, ngoài các constructor dùng cấu hình mặc định.

Điều này có ý nghĩa khi ứng dụng tự tạo `KeyValueTemplate` và adapter bằng `@Bean`: việc chỉ đặt `queryCreator` trên Repository configuration không tự chứng minh adapter tùy chỉnh đã được tạo với engine tương ứng. Cần kiểm tra object adapter thực tế và nơi engine được gắn vào.

Ví dụ khởi tạo Map adapter với engine tường minh:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.data.keyvalue.core.PathSortAccessor;
import org.springframework.data.keyvalue.core.PredicateQueryEngine;
import org.springframework.data.map.MapKeyValueAdapter;

MapKeyValueAdapter adapter = new MapKeyValueAdapter(
        ConcurrentHashMap.class,
        new PredicateQueryEngine(new PathSortAccessor())
);
```

Đoạn mã minh họa cách tạo Map adapter cùng predicate query engine và path sort accessor. Nếu dùng cách khởi tạo thủ công này, Repository query creator vẫn phải tạo predicate tương ứng. Không cấu hình một creator sinh `SpelCriteria` rồi gắn vào adapter đang dùng `PredicateQueryEngine`.

Khi dùng custom adapter kế thừa `AbstractKeyValueAdapter`, hãy xem constructor của adapter có nhận `QueryEngine` hoặc `SortAccessor` không và bảo đảm nó không âm thầm dùng một engine mặc định khác với query derivation đang cấu hình.

## 8. Query method và truy vấn trực tiếp qua Template

Query method:

```java
List<Person> findByLastname(String lastname);
```

được Spring Data phân tích thành `PartTree`; `QueryCreator` tạo `KeyValueQuery` từ điều kiện và tham số. Sau đó query engine thực thi query qua adapter.

Ứng dụng cũng có thể tạo `KeyValueQuery` trực tiếp:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>(
        "lastname == 'targaryen'"
);
query.setSort(Sort.by(Sort.Direction.DESC, "age"));

Iterable<Person> people = operations.find(query, Person.class);
```

Ví dụ này biểu diễn query dựa trên SpEL. Khi dùng SpEL, query engine cần hiểu representation SpEL tương ứng và sort accessor cần tạo comparator theo cách truy cập thuộc tính tương thích. Tài liệu Template API mô tả `SpELQueryEngine` là engine dùng khi không có tùy chỉnh khác; hãy xác minh engine được gắn với adapter trong cấu hình thực tế.

Nếu query method hoạt động nhưng lời gọi Template trực tiếp thất bại, có thể hai đường đang tạo hoặc gửi các kiểu criteria khác nhau. Hãy xác định kiểu `KeyValueQuery` thực tế và engine mà adapter đang dùng, thay vì chỉ kiểm tra tên Repository method.

## 9. Dấu hiệu nhận biết cấu hình không tương thích

| Triệu chứng | Điểm nghi ngờ | Cách kiểm tra |
|---|---|---|
| CRUD theo ID chạy, query method lỗi | Query creator/engine không cùng loại criteria | Kiểm tra `queryCreator`, `queryEngineFactory` và engine của adapter |
| Repository khởi động được nhưng query ném exception khi chạy | Criteria accessor không nhận representation do creator tạo | Kiểm tra kiểu criteria trong `KeyValueQuery` và kiểu generic engine |
| Query không lỗi nhưng luôn trả danh sách rỗng | Engine hiểu sai criteria hoặc query bị chuyển đổi sai | Kiểm tra điều kiện được tạo, tham số bind và adapter execution |
| Sort bị bỏ qua | Sort không được gắn vào query hoặc accessor trả null | Kiểm tra `query.getSort()` và kết quả `SortAccessor.resolve()` |
| Sort ném lỗi khi đọc thuộc tính | Accessor không tương thích với property model hoặc property không truy cập được | Kiểm tra `PathSortAccessor`/`SpelSortAccessor`, getter và property path |
| Sort cho kết quả khác giữa hai cấu hình | Hai accessor dùng cách truy cập thuộc tính khác nhau | Kiểm tra comparator và semantics null/nested property |
| ApplicationContext không tạo được factory | Factory thiếu constructor mà hạ tầng yêu cầu hoặc class cấu hình sai | Kiểm tra constructor, `create()` và phiên bản API |
| Content `Page` và total count không nhất quán | `execute` và `count` của engine xử lý criteria khác nhau | Kiểm tra cả hai đường trong custom `QueryEngine` |
| Đổi adapter làm query behavior thay đổi | Adapter mới dùng engine/accessor khác | Kiểm tra constructor và query engine được gắn trong adapter mới |

## 10. Quy trình chẩn đoán từng bước

Khi gặp lỗi, hãy đi theo thứ tự sau để xác định tầng sai:

1. **Xác nhận loại lời gọi:** lỗi xảy ra ở CRUD, query method, `KeyValueTemplate.find`, `count`, `exists` hay sort/phân trang? Nếu CRUD theo ID vẫn hoạt động, tập trung vào query path.
2. **Xác nhận phiên bản:** kiểm tra Spring Data KeyValue và Spring Data Commons thực tế. Đối chiếu thời điểm xuất hiện của `queryCreator`, `queryEngineFactory` và `sortAccessor`.
3. **Đọc cấu hình Repository:** tìm `@EnableMapRepositories`, `@QueryCreatorType` nếu có, `queryCreator`, `queryEngineFactory` và `sortAccessor`.
4. **Kiểm tra adapter thật:** nếu có `KeyValueTemplate` bean tùy chỉnh, xem adapter được inject và engine được cấu hình ở đâu.
5. **Kiểm tra criteria:** xác định creator tạo predicate, SpEL criteria hay representation tùy chỉnh.
6. **Kiểm tra engine:** đối chiếu generic criteria type và `CriteriaAccessor` mà engine dùng.
7. **Kiểm tra sort:** xác nhận `Sort` có mặt, accessor có resolve được và kiểu kết quả phù hợp với engine.
8. **Kiểm tra property access:** với SpEL, bảo đảm property có getter/setter theo yêu cầu; với path accessor, xác minh property path hợp lệ.
9. **Kiểm tra count và execute:** custom engine phải áp dụng cùng criteria semantics cho cả truy vấn nội dung và đếm.
10. **Viết integration test:** gọi query method và Template trực tiếp qua đúng adapter/configuration của ứng dụng.

Không nên sửa bằng cách đổi hàng loạt `Sort` hoặc đổi tên query method trước khi biết criteria/engine đang không khớp ở đâu.

## 11. Kiểm thử cặp QueryCreator/QueryEngine

Một integration test tối thiểu nên kiểm tra cả lọc, sort, count và phân trang trên cùng dữ liệu:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

interface PersonRepository extends CrudRepository<Person, String> {
    Page<Person> findByLastname(String lastname, Pageable pageable);
}
```

Ví dụ integration test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

@SpringBootTest
class PersonRepositoryQueryIntegrationTest {

    @Autowired
    PersonRepository repository;

    @Test
    void filtersSortsCountsAndPagesUsingConfiguredQueryEngine() {
        repository.deleteAll();
        repository.saveAll(List.of(
                new Person("P-1", "Targaryen", 31),
                new Person("P-2", "Targaryen", 24),
                new Person("P-3", "Stark", 28)
        ));

        Page<Person> page = repository.findByLastname(
                "Targaryen",
                PageRequest.of(0, 1, Sort.by("age").ascending())
        );

        assertThat(page.getContent())
                .extracting(Person::getId)
                .containsExactly("P-2");
        assertThat(page.getTotalElements()).isEqualTo(2);
        assertThat(page.getTotalPages()).isEqualTo(2);
    }
}
```

`Person` là entity domain có constructor `(String id, String lastname, int age)` cùng `getId()`. Ví dụ giả định adapter hỗ trợ paging và Repository query method nhận `Pageable`. Với adapter không hỗ trợ `Page`, hãy thay bằng `List`/`Sort` test phù hợp. Test cần chạy với cấu hình thật đang dùng, không chỉ mock Repository.

Các trường hợp nên bổ sung:

- Một query có điều kiện `And` và `Or` để xác nhận creator tạo đúng criteria.
- Một property lồng nhau để kiểm tra accessor xử lý path.
- Không có sort và có nhiều trường sort.
- Giá trị null nếu domain cho phép.
- Kết quả `count` khớp số phần tử phù hợp với cùng điều kiện.
- Query trực tiếp bằng `KeyValueTemplate` nếu ứng dụng dùng API này.
- Một test khởi động context để xác nhận factory tùy chỉnh được tạo đúng.

## 12. Kiểm tra riêng SortAccessor

Khi sort có vấn đề, tách kiểm tra accessor khỏi toàn bộ Repository:

1. Tạo `KeyValueQuery` có `Sort` rõ ràng.
2. Gọi `resolve(query)` trên accessor được cấu hình.
3. Xác minh accessor trả về comparator hoặc representation mong đợi.
4. Áp dụng comparator lên các entity có giá trị sort khác nhau và bằng nhau.
5. Kiểm tra property lồng nhau, null và kiểu dữ liệu cần hỗ trợ.

`PathSortAccessor` phù hợp khi comparator dựa trên property path. `SpelSortAccessor` dùng SpEL để tạo comparator; khi dùng SpEL, property access cần đáp ứng yêu cầu của evaluation model. Đừng thay accessor chỉ vì một test sort thất bại; trước tiên kiểm tra property có đúng tên và có thể truy cập được không.

## 13. Lưu ý khi nâng cấp Spring Data

Các thuộc tính cấu hình và implementation query có thể thay đổi giữa các dòng phiên bản. Một số mốc API quan trọng:

| API | Mốc xuất hiện được Javadoc ghi nhận | Ý nghĩa |
|---|---|---|
| `sortAccessor` trên `@EnableMapRepositories` | 3.1.10 | Cho phép cấu hình accessor cho sorting |
| `queryCreator` trên `@EnableMapRepositories` | 3.3.1 | Cho phép chọn creator cho PartTree query |
| `queryEngineFactory` trên `@EnableMapRepositories` | 3.3.1 | Cho phép chọn factory tạo QueryEngine |
| `PredicateQueryEngine` | 3.3 | Engine thực thi criteria dạng Predicate |

Khi nâng cấp:

- Kiểm tra release train và phiên bản Spring Data Commons đi cùng Spring Data KeyValue.
- Kiểm tra import package vì các lớp thuộc `org.springframework.data.keyvalue.core` hoặc `org.springframework.data.keyvalue.repository.query`.
- Kiểm tra constructor của custom `QueryEngineFactory` và custom engine.
- Kiểm tra default query creator/engine/sort accessor của phiên bản mới, không giả định default cũ được giữ nguyên.
- Chạy lại integration test query, count, sort và paging sau khi nâng cấp.
- Không trộn các JAR Spring Data khác release train trong cùng classpath.

## 14. Checklist xử lý cấu hình không khớp

- [ ] Đã xác định lỗi thuộc CRUD hay query execution.
- [ ] Đã xác nhận phiên bản Spring Data KeyValue thực tế.
- [ ] Đã xác định `QueryCreator` đang được sử dụng.
- [ ] Đã xác định `QueryEngine` thực tế được tạo và gắn với adapter.
- [ ] Kiểu criteria do creator tạo tương thích với engine/accessor.
- [ ] `SortAccessor` trả về representation mà engine mong đợi.
- [ ] Factory có constructor và `create()` phù hợp với cấu hình.
- [ ] Adapter không âm thầm dùng engine mặc định khác với cấu hình Repository.
- [ ] Property path/getter/SpEL access hợp lệ.
- [ ] `execute` và `count` cho cùng kết quả logic.
- [ ] Integration test chạy qua đúng ApplicationContext và adapter.

## 15. Ghi nhớ

- `QueryCreator` tạo `KeyValueQuery`; `QueryEngine` thực thi criteria; `SortAccessor` chuyển `Sort` thành representation cho engine.
- Creator và engine phải thống nhất về kiểu criteria. `PredicateQueryCreator` đi cùng engine xử lý `Predicate`; `SpelQueryCreator` tạo `KeyValueQuery<SpelExpression>` được criteria accessor chuyển thành `SpelCriteria` cho `SpelQueryEngine`.
- `PredicateQueryEngine` dùng `Predicate<?>`; `SpelQueryEngine` dùng `SpelCriteria`; cả hai có thể xử lý sort dưới dạng comparator nhưng cách tạo comparator khác nhau.
- `PathSortAccessor` dựa trên property path; `SpelSortAccessor` dựa trên SpEL. Cùng trả comparator không có nghĩa semantics giống nhau.
- `QueryEngineFactory` tạo engine và cần được cấu hình phù hợp với creator/accessor; factory tùy chỉnh phải đáp ứng quy ước khởi tạo của phiên bản đang dùng.
- `AbstractKeyValueAdapter` giữ `QueryEngine` để thực thi find/count; kiểm tra adapter thật khi ứng dụng tự tạo `KeyValueTemplate` hoặc adapter.
- CRUD theo ID có thể vẫn chạy khi query path sai; hãy kiểm tra query creator, engine và sort accessor khi chỉ query method thất bại.
- Kiểm thử cả filter, sort, count và paging bằng integration test với đúng adapter, không chỉ mock Repository.

## Tài liệu API tham khảo

- [EnableMapRepositories – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [QueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [PredicateQueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [SpelQueryEngine – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [SortAccessor – Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/SortAccessor.html)
- [Map Repositories – Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)

