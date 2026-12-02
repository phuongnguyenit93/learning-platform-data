# CachingKeyValuePartTreeQuery và phạm vi lưu kết quả phân tích truy vấn

Trong module `SPRING_DATA_KEY_VALUE`, ta khám phá entity, keyspace, `KeyValueTemplate` và repository cho dữ liệu dạng khóa–giá trị; đồng thời thực hành lưu Map, truy vấn, mở rộng adapter và quản lý vòng đời dữ liệu trong bộ nhớ. Một phương thức repository như `findByLastname(String lastname)` được chuyển thành một truy vấn mà tầng lưu trữ có thể thực thi. Quá trình này có nhiều lớp: metadata của phương thức, cấu trúc `PartTree`, bộ tạo truy vấn, `KeyValueQuery`, `KeyValueOperations`, query engine và adapter. `CachingKeyValuePartTreeQuery` là một implementation trong lớp kiến trúc tạo truy vấn đó.

Điểm cần phân biệt là **cache phục vụ việc tạo query** với **cache dữ liệu trả về**. Tên lớp có chữ `Caching` không có nghĩa Spring Data KeyValue lưu lại danh sách entity của lần gọi trước rồi trả lại cho lần gọi sau. Javadoc mô tả lớp này là một `KeyValuePartTreeQuery` dùng `AbstractQueryCreator` được định trước, có khả năng cache query được tạo một lần. Đây là tối ưu ở đường tạo truy vấn; dữ liệu vẫn được truy vấn qua tầng operations và adapter khi phương thức repository được thực thi.

## 1. Vị trí của CachingKeyValuePartTreeQuery

`CachingKeyValuePartTreeQuery` nằm trong package:

```java
org.springframework.data.keyvalue.repository.query
```

Lớp này:

- Kế thừa `KeyValuePartTreeQuery`.
- Triển khai hợp đồng `RepositoryQuery` thông qua lớp cha.
- Nhận `QueryMethod`, `ValueExpressionDelegate`, `KeyValueOperations` và kiểu `AbstractQueryCreator` khi khởi tạo ở API hiện hành.
- Ghi đè `prepareQuery(Object[] parameters)` để áp dụng cách chuẩn bị query của implementation caching.

Lớp cha `KeyValuePartTreeQuery` chịu trách nhiệm tạo và thực thi truy vấn dẫn xuất từ `PartTree`. API của lớp cha công khai các điểm chính như `createQuery(ParameterAccessor)`, `prepareQuery(...)`, `execute(Object[])`, `doExecute(...)` và `getQueryMethod()`.

Không nên coi `CachingKeyValuePartTreeQuery` là repository mà service gọi trực tiếp. Service gọi interface repository; Spring Data tạo proxy và dùng một `RepositoryQuery` phù hợp để xử lý từng phương thức truy vấn.

## 2. Luồng từ phương thức repository đến adapter

Giả sử có entity và repository:

```java
@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstname;
    private String lastname;

    // Constructor, getter và setter được lược bỏ.
}
```

```java
public interface PersonRepository
        extends CrudRepository<Person, String> {

    List<Person> findByLastname(String lastname);
}
```

Khi ứng dụng gọi:

```java
List<Person> people = repository.findByLastname("Gierke");
```

Luồng xử lý ở mức kiến trúc có thể hình dung như sau:

```text
PersonRepository.findByLastname("Gierke")
                 |
                 v
Repository proxy / query lookup strategy
                 |
                 v
RepositoryQuery
(KeyValuePartTreeQuery hoặc implementation tương ứng)
                 |
                 v
PartTree + AbstractQueryCreator
                 |
                 v
KeyValueQuery
                 |
                 v
KeyValueOperations / KeyValueTemplate
                 |
                 v
QueryEngine
                 |
                 v
KeyValueAdapter
                 |
                 v
Keyspace store -> kết quả entity
```

Các bước có ý nghĩa như sau:

1. **Repository proxy** nhận lời gọi interface và chuyển đến query method đã được phân giải khi cấu hình repository.
2. **Query lookup strategy** quyết định phương thức dùng query khai báo sẵn hay query được tạo từ tên phương thức. Với chiến lược `CREATE_IF_NOT_FOUND`, Spring Data ưu tiên query khai báo nếu có, sau đó mới tạo query từ tên phương thức.
3. **`PartTree`** biểu diễn cấu trúc điều kiện được phân tích từ tên phương thức, chẳng hạn property `lastname` và toán tử so sánh tương ứng.
4. **`AbstractQueryCreator`** chuyển cấu trúc đó thành query theo mô hình mà store hỗ trợ. Với KeyValue, query creator tạo một `KeyValueQuery`.
5. **`KeyValueOperations`** là hợp đồng thao tác; `KeyValueTemplate` là implementation cơ bản thường được repository sử dụng.
6. **`QueryEngine`** đọc criteria và sort từ `KeyValueQuery`, sau đó điều phối cách thực thi phù hợp với adapter.
7. **`KeyValueAdapter`** cung cấp thao tác trên keyspace và dữ liệu nền. Adapter cụ thể quyết định cách đọc dữ liệu và thực hiện truy vấn.

Sơ đồ mô tả các vai trò và quan hệ chính, không phải cam kết rằng mọi store module đều dùng cùng một query creator, query engine hoặc adapter.

## 3. Vai trò của PartTree và AbstractQueryCreator

`PartTree` là mô hình cú pháp của derived query. Ví dụ:

```java
List<Person> findByLastnameAndFirstname(String lastname, String firstname);
```

Predicate có hai phần điều kiện được kết hợp bằng `And`. `PartTree` giữ cấu trúc đó để query creator không cần phân tích chuỗi tên phương thức lại theo cách riêng của adapter.

`AbstractQueryCreator` là abstraction của Spring Data Commons dành cho việc chuyển các phần trong `PartTree` thành query cụ thể. Spring Data KeyValue cung cấp query creator tương ứng, ví dụ:

- `PredicateQueryCreator`: tạo `KeyValueQuery` dựa trên `java.util.function.Predicate`.
- `SpelQueryCreator`: tạo query dựa trên biểu thức SpEL.

Query creator phải tạo ra kiểu criteria mà query engine có thể hiểu. Một query creator tạo `Predicate` cần query engine hỗ trợ predicate; query creator tạo SpEL criteria cần engine tương ứng xử lý được SpEL.

## 4. CachingKeyValuePartTreeQuery cache điều gì?

Javadoc chính thức mô tả `CachingKeyValuePartTreeQuery` là implementation của `KeyValuePartTreeQuery` sử dụng một `AbstractQueryCreator` được định trước, có khả năng cache query được tạo một lần. Vì vậy, cách hiểu an toàn là cache thuộc **đường tạo query** của repository query, nhằm tránh lặp lại công việc tạo query đã có thể tái sử dụng.

| Đối tượng | Vai trò hoặc phạm vi | Có phải cache kết quả entity không? |
|---|---|---|
| `QueryMethod` | Metadata mô tả phương thức repository, được truyền vào query object | Không |
| Query được tạo bởi query creator | Đây là phần Javadoc mô tả có cơ chế cache query đã tạo | Không |
| Kết quả `List<Person>` trả về | Được tạo khi query thực thi qua operations/adapter | Không |
| Entity trong keyspace | Dữ liệu do adapter và store quản lý | Không |
| Kết quả của mọi repository method | Không có cam kết về cache toàn cục | Không |

Phân biệt hai tình huống:

```java
List<Person> first = repository.findByLastname("Gierke");
List<Person> second = repository.findByLastname("Strobl");
```

Hai lời gọi có tham số khác nhau và vẫn là hai lần thực thi nghiệp vụ. Không được thiết kế ứng dụng với giả định lần gọi thứ hai nhận lại danh sách của lần đầu chỉ vì query implementation có chữ `Caching`.

Tương tự, nếu một Person được cập nhật trong store, lời gọi query sau đó vẫn đi qua đường thực thi dữ liệu. Việc lần đọc nhìn thấy thay đổi hay không còn phụ thuộc adapter, transaction, mức nhất quán và cách ứng dụng cập nhật store; `CachingKeyValuePartTreeQuery` không phải cơ chế giữ snapshot kết quả.

## 5. Phạm vi cache và những điều API không cam kết

Javadoc công khai xác nhận vai trò cache query đã tạo, nhưng không mô tả một hợp đồng cache dữ liệu với các thuộc tính như:

- Một cache tĩnh dùng chung cho mọi repository trong JVM.
- Một cache toàn cục dùng chung giữa các application context.
- Một cache key do ứng dụng có thể cấu hình.
- TTL, eviction policy hoặc giới hạn dung lượng.
- API công khai để xóa cache hoặc làm mới query.
- Cache kết quả theo giá trị tham số của từng lần gọi.

Vì vậy, không nên phụ thuộc vào các đặc tính trên trong thiết kế ứng dụng nếu tài liệu của đúng phiên bản đang sử dụng không công bố chúng. Hãy xem cache này là chi tiết tối ưu nội bộ gắn với quá trình tạo `RepositoryQuery`, không phải cache phân tán hay cache nghiệp vụ.

Query object được tạo với metadata của một `QueryMethod`, `KeyValueOperations` và query creator. Đó là ngữ cảnh để hiểu query được cấu hình cho phương thức repository nào. Tuy nhiên, không nên suy rộng thành một cam kết rằng mọi repository instance hoặc mọi context đều chia sẻ cùng một object cache. Phạm vi lưu giữ nội bộ và cách quản lý vòng đời có thể thay đổi theo implementation hoặc phiên bản.

## 6. Caching query không thay thế query execution

Sau khi query được chuẩn bị, `KeyValuePartTreeQuery` thực thi query thông qua `KeyValueOperations`. Với Map repositories, cấu hình mặc định sử dụng `PredicateQueryCreator` và hạ tầng query engine tương ứng. Map repositories nằm trên `KeyValueTemplate`, còn `MapKeyValueAdapter` cung cấp truy cập vào Map/keyspace.

Điều đó có nghĩa cache query không tự loại bỏ những công việc như:

1. Đọc dữ liệu từ keyspace.
2. Đánh giá predicate trên các entity nếu adapter phải lọc trong bộ nhớ.
3. Áp dụng sort hoặc giới hạn kết quả nếu query yêu cầu.
4. Chuyển đổi kết quả sang kiểu trả về của repository.

Ví dụ, `findByLastname("Gierke")` trên Map adapter vẫn có thể phải duyệt các phần tử trong keyspace để đánh giá điều kiện, tùy cách query engine và adapter thực thi. Tối ưu việc tạo query không tự tạo index cho `lastname` và cũng không biến phép lọc thành tra cứu theo ID.

Do đó, nếu query vẫn chậm khi gọi lặp lại, cần kiểm tra chi phí truy vấn, kích thước keyspace, comparator, predicate, adapter và index phụ. Không nên mặc định rằng tăng cường cache ở `CachingKeyValuePartTreeQuery` sẽ giải quyết thời gian đọc dữ liệu.

## 7. Cấu hình query creator và query engine phải tương thích

Với Map repositories, `@EnableMapRepositories` cho phép cấu hình `queryCreator` và `queryEngineFactory`. API hiện hành công bố `PredicateQueryCreator` là query creator mặc định. Query engine được cấu hình phải hiểu kiểu query do creator tạo ra.

Ví dụ kích hoạt Map repositories với cấu hình mặc định:

```java
@Configuration
@EnableMapRepositories(basePackages = "com.example.repositories")
class KeyValueConfiguration {
}
```

Khi cần thay query creator hoặc query engine, cấu hình hai thành phần như một cặp tương thích. Một query creator tạo `Predicate` không thể được ghép tùy ý với query engine chỉ biết xử lý SpEL criteria.

`QueryCreatorType` là annotation metadata cho phép store chỉ định query creator và loại `RepositoryQuery` được tạo. Trong API hiện hành, `repositoryQueryType` có mặc định là `KeyValuePartTreeQuery`; `@EnableMapRepositories` khai báo `PredicateQueryCreator` làm query creator mặc định. `KeyValueRepositoryFactoryBean` cũng cung cấp cấu hình cho query creator và query type. Vì vậy, việc một repository method cụ thể dùng `KeyValuePartTreeQuery` hay một implementation chuyên biệt như `CachingKeyValuePartTreeQuery` phụ thuộc vào cách repository factory/query lookup được cấu hình trong phiên bản và store module đang dùng.

Không nên kết luận rằng mọi ứng dụng có `@EnableMapRepositories` đều tự động dùng `CachingKeyValuePartTreeQuery`. Hãy kiểm tra query type được chọn bởi cấu hình thực tế. Đây cũng là lý do cần phân biệt tên class trong API với implementation đang chạy trong repository proxy.

## 8. Khi nào cache query có ích?

Cache query hữu ích khi cùng một định nghĩa truy vấn được sử dụng lặp lại và chi phí tạo query là phần đáng kể trong tổng chi phí. Nó giảm công việc tái tạo query theo cơ chế implementation hỗ trợ.

Lợi ích thực tế phụ thuộc vào tỷ lệ giữa:

- Thời gian phân tích/tạo query.
- Thời gian thực thi query trên adapter.
- Số lượng entity phải duyệt và lọc.
- Chi phí sắp xếp, phân trang và chuyển đổi kết quả.

Nếu phần lớn thời gian nằm ở việc quét Map hoặc chuyển đổi entity, tối ưu tạo query có thể chỉ tạo khác biệt nhỏ. Nếu query đơn giản, dữ liệu nhỏ và chi phí tạo query vốn thấp, cache cũng có thể không tạo ra cải thiện dễ đo thấy.

Không dùng cache query như giải pháp thay thế cho index, thiết kế keyspace, tối ưu predicate hoặc chọn adapter phù hợp với quy mô dữ liệu.

## 9. Các nhầm lẫn thường gặp

**Nhầm cache query với cache kết quả.** `CachingKeyValuePartTreeQuery` không được tài liệu mô tả như một cache lưu `List<Entity>` trả về. Kết quả vẫn được tạo từ việc thực thi query.

**Cho rằng mọi lời gọi cùng method trả về dữ liệu cũ.** Tham số truyền vào và trạng thái store vẫn ảnh hưởng đến lần thực thi. Không suy luận kết quả chỉ từ tên lớp.

**Cho rằng cache có phạm vi toàn JVM.** API công khai không hứa cache tĩnh, chia sẻ giữa context hoặc cơ chế eviction. Tránh phụ thuộc vào phạm vi chưa được tài liệu xác nhận.

**Cho rằng cache tự tạo index.** Cache query không tạo index cho property và không thay đổi cấu trúc keyspace.

**Cho rằng mọi Map repository dùng caching implementation.** Query type được chọn bởi repository factory và metadata/configuration. Cần xác định implementation thực tế.

**Ghép query creator và query engine không tương thích.** Query engine phải xử lý được criteria mà query creator sinh ra. Kiểm tra cặp cấu hình khi tùy biến.

**Đo hiệu năng chỉ bằng thời gian tạo repository.** Cần đo cả lần gọi query, chi phí lọc, sắp xếp và xử lý kết quả trên adapter thật.

## 10. Cách kiểm chứng hành vi trong ứng dụng

Khi cần xác minh query caching trong phiên bản Spring Data KeyValue đang dùng, có thể kiểm tra theo các bước:

1. Xác định repository factory và query lookup strategy được cấu hình.
2. Xác định query creator và `RepositoryQuery` type thực tế được chọn cho derived query.
3. Kiểm tra query method có được phân tích thành `PartTree` đúng như mong đợi không.
4. Gọi cùng một phương thức với hai bộ tham số khác nhau và xác minh mỗi lần trả về tập entity phù hợp.
5. Thêm hoặc cập nhật entity qua repository/template rồi gọi lại query để kiểm tra dữ liệu mới được quan sát theo semantics của adapter.
6. Đo riêng chi phí tạo query và chi phí thực thi trên store nếu cần đánh giá hiệu năng.
7. Khi thay `queryCreator` hoặc `queryEngineFactory`, kiểm tra query creator sinh ra đúng dạng criteria mà engine có thể xử lý.

Nếu kết quả bị cũ, trước hết xác định dữ liệu có thật sự được ghi vào cùng adapter/keyspace và query có được gọi lại hay không. Đừng quy lỗi cho query-definition cache nếu chưa chứng minh rằng chính kết quả thực thi bị giữ lại ở một lớp cache khác.

## 11. Tài liệu tham chiếu

- [Javadoc: CachingKeyValuePartTreeQuery](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/CachingKeyValuePartTreeQuery.html)
- [Javadoc: KeyValuePartTreeQuery](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/KeyValuePartTreeQuery.html)
- [Javadoc: QueryCreatorType](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/config/QueryCreatorType.html)
- [Javadoc: EnableMapRepositories](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data KeyValue: Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
