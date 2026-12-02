# KeyValuePartTreeQuery và quá trình tạo truy vấn từ PartTree

Trong Spring Data KeyValue, một phương thức repository như `findByLastname` không tự chứa câu truy vấn. Spring phân tích tên phương thức thành cấu trúc **PartTree**, dùng một **QueryCreator** để tạo đối tượng `KeyValueQuery`, rồi giao truy vấn cho **QueryEngine** thực thi trên keyspace tương ứng.

**KeyValuePartTreeQuery** là lớp điều phối chính cho quy trình này. Nó triển khai hợp đồng `RepositoryQuery`, kết nối metadata của phương thức, tham số lúc gọi, QueryCreator và `KeyValueOperations`. Hiểu vai trò của lớp này giúp giải thích vì sao tên phương thức repository có thể trở thành điều kiện truy vấn và vì sao QueryCreator phải tương thích với QueryEngine.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt PartTree, KeyValuePartTreeQuery, QueryCreator, KeyValueQuery và QueryEngine.
- Mô tả cách Spring phân tích tên phương thức repository thành Subject, Part và PropertyPath.
- Giải thích cách ParameterAccessor cung cấp tham số cho QueryCreator.
- Hiểu cách PredicateQueryCreator kết hợp điều kiện AND, OR và Sort.
- Mô tả đường đi từ lời gọi repository đến KeyValueTemplate và adapter.
- Nhận biết vai trò của QueryCreatorFactory và khả năng thay QueryCreator.
- Xác định các giới hạn phiên bản và yêu cầu tương thích với QueryEngine.

## 1. Các thành phần trong kiến trúc

Mỗi thành phần đảm nhiệm một phần riêng trong quy trình:

| Thành phần | Trách nhiệm |
|---|---|
| Repository interface | Khai báo phương thức truy vấn như `findByLastname`. |
| QueryMethod | Metadata về phương thức, kiểu entity, tham số và kiểu trả về. |
| PartTree | Phân tích tên phương thức thành cấu trúc truy vấn. |
| ParameterAccessor | Cung cấp giá trị tham số thực tế theo thứ tự khai báo của phương thức. |
| KeyValuePartTreeQuery | Điều phối việc tạo KeyValueQuery và thực thi RepositoryQuery. |
| AbstractQueryCreator | Khung thuật toán duyệt PartTree và ghép điều kiện. |
| PredicateQueryCreator | QueryCreator tạo `KeyValueQuery<Predicate<?>>`. |
| KeyValueQuery | Đóng gói biểu thức truy vấn và thông tin như sort/limit. |
| QueryEngine | Đánh giá truy vấn trên dữ liệu của store. |
| KeyValueOperations / KeyValueTemplate | API thao tác KeyValue mà repository query sử dụng. |
| KeyValueAdapter | Cầu nối tới cấu trúc lưu trữ cụ thể. |

Có thể tóm tắt luồng như sau:

~~~mermaid
flowchart TD
    A["Repository method call"] --> B["RepositoryQuery.execute"]
    B --> C["KeyValuePartTreeQuery"]
    C --> D["QueryMethod + runtime arguments"]
    D --> E["PartTree + ParameterAccessor"]
    E --> F["QueryCreator"]
    F --> G["KeyValueQuery"]
    G --> H["KeyValueOperations / KeyValueTemplate"]
    H --> I["KeyValueAdapter.find"]
    I --> J["QueryEngine"]
    J --> K["Adapter đọc entries trong keyspace"]
    K --> L["Query result"]
~~~

PartTree mô tả cấu trúc điều kiện, QueryCreator chuyển cấu trúc đó thành dạng truy vấn mà store hiểu, còn QueryEngine thực thi dạng truy vấn đã tạo.

### Khởi tạo repository và thực thi method là hai giai đoạn

**Khi application context khởi động**, `@EnableMapRepositories` quét package, repository infrastructure tạo proxy cho repository interface và phân giải từng query method. `QueryLookupStrategy` quyết định cách tìm truy vấn; với chiến lược `CREATE_IF_NOT_FOUND`, Spring ưu tiên truy vấn được khai báo nếu có và tạo derived query khi không tìm thấy truy vấn khai báo phù hợp. Trong API Map repositories hiện hành, chính annotation `@EnableMapRepositories` được gắn `@QueryCreatorType(PredicateQueryCreator.class)`, qua đó chỉ định QueryCreator và loại RepositoryQuery dùng cho query method dạng PartTree.

**Khi ứng dụng gọi method**, repository proxy chuyển các đối số runtime vào `RepositoryQuery.execute(...)`. KeyValuePartTreeQuery dùng QueryMethod cùng ParameterAccessor để tạo query rồi thực thi qua KeyValueOperations. Như vậy, việc dựng proxy và chọn loại RepositoryQuery diễn ra ở giai đoạn khởi tạo; việc lấy giá trị tham số và tạo điều kiện cụ thể diễn ra khi method được gọi.

## 2. PartTree phân tích tên phương thức

PartTree thuộc Spring Data Commons. Nó phân tích tên phương thức theo quy ước query derivation để xác định phần mô tả thao tác và phần điều kiện.

Ví dụ:

~~~java
List<Person> findByLastnameAndAgeGreaterThan(
    String lastname,
    int age
);
~~~

Tên phương thức có thể được đọc thành:

- **Subject:** `find`, biểu thị thao tác đọc.
- **Predicate:** phần sau `By`.
- **Part thứ nhất:** `Lastname`, điều kiện so khớp thuộc tính lastname.
- **Part thứ hai:** `AgeGreaterThan`, điều kiện lớn hơn trên thuộc tính age.
- **Nối logic:** `And`, yêu cầu cả hai Part cùng đúng.

PartTree không tự truy cập Map hay database. Nó chỉ phân tích cấu trúc tên phương thức dựa trên domain type.

### PropertyPath và toán tử

Mỗi Part gắn với một property path và một toán tử. Ví dụ:

| Phần tên | PropertyPath | Toán tử |
|---|---|---|
| `Lastname` | `lastname` | So khớp bằng mặc định |
| `AgeGreaterThan` | `age` | GreaterThan |
| `NameContaining` | `name` | Containing |
| `StatusIn` | `status` | In |
| `DeletedIsTrue` | `deleted` | IsTrue |

PropertyPath được xác định dựa trên thuộc tính của domain class. Nếu tên thuộc tính sai hoặc không thể phân giải, repository query có thể thất bại ngay khi Spring tạo repository hoặc khởi tạo truy vấn.

### Nhóm AND và OR

PartTree chia predicate thành các nhóm `OrPart`. Những Part nằm trong cùng một OrPart được nối bằng AND; các OrPart được nối với nhau bằng OR.

Ví dụ:

~~~java
List<Person> findByLastnameAndAgeGreaterThanOrStatus(
    String lastname,
    int age,
    String status
);
~~~

Cấu trúc logic:

~~~text
(lastname = ?0 AND age > ?1)
OR
(status = ?2)
~~~

Cách nhóm này quan trọng khi tên phương thức dài. Hãy kiểm tra biểu thức mà PartTree tạo ra nếu nghiệp vụ có nhiều nhánh logic.

## 3. KeyValuePartTreeQuery làm nhiệm vụ gì?

`KeyValuePartTreeQuery` triển khai interface `RepositoryQuery`. Nó nhận các dependency cần thiết để chuyển một repository method thành truy vấn KeyValue và thực thi truy vấn đó.

API của lớp cung cấp những phương thức đáng chú ý:

| Phương thức | Vai trò |
|---|---|
| `execute(Object[] parameters)` | Điểm vào khi repository query được gọi. |
| `createQuery(ParameterAccessor accessor)` | Tạo `KeyValueQuery` từ PartTree và tham số. |
| `prepareQuery(...)` | Chuẩn bị query cùng các giá trị runtime cần thiết. |
| `doExecute(...)` | Thực hiện query thông qua KeyValueOperations. |
| `getQueryMethod()` | Trả về metadata của phương thức repository. |

Constructor nhận `QueryMethod`, `ValueExpressionDelegate`, `KeyValueOperations` và loại QueryCreator hoặc một `QueryCreatorFactory`. Các dependency này cho phép lớp điều phối tách biệt metadata, biểu thức tham số và cách tạo truy vấn.

### QueryMethod

QueryMethod mô tả phương thức repository đang được thực thi. Nó cung cấp thông tin như:

- Tên phương thức.
- Domain type và kiểu entity.
- Các tham số phương thức.
- Kiểu trả về và metadata liên quan.
- Các đặc điểm của truy vấn mà repository infrastructure cần biết.

KeyValuePartTreeQuery dùng tên phương thức và domain type để tạo PartTree.

### ParameterAccessor

Khi caller gọi phương thức repository, các đối số runtime được đóng gói thành ParameterAccessor. QueryCreator dùng accessor để lấy giá trị tương ứng với từng Part.

Ví dụ:

~~~java
List<Person> findByLastnameAndAgeGreaterThan(
    String lastname,
    int age
);
~~~

Lời gọi:

~~~java
people.findByLastnameAndAgeGreaterThan("Nguyen", 25);
~~~

ParameterAccessor cung cấp:

- Tham số thứ nhất: `"Nguyen"`.
- Tham số thứ hai: `25`.

QueryCreator ghép từng giá trị vào điều kiện tương ứng. Nhờ vậy, tên phương thức xác định cấu trúc còn tham số lúc gọi cung cấp giá trị cụ thể.

## 4. Tạo KeyValueQuery từ PartTree

Trong API hiện hành, `createQuery(ParameterAccessor)` trả về một `KeyValueQuery<?>`. Quy trình ở mức khái niệm:

1. Lấy tên phương thức từ QueryMethod.
2. Lấy domain type từ metadata của QueryMethod.
3. Tạo PartTree từ tên phương thức và domain type.
4. Tạo QueryCreator với PartTree và ParameterAccessor.
5. QueryCreator duyệt các Part, đọc tham số và tạo điều kiện.
6. Hoàn tất KeyValueQuery, có thể kèm Sort hoặc giới hạn kết quả theo thông tin truy vấn.

Ví dụ repository:

~~~java
public interface PersonRepository
        extends CrudRepository<Person, String> {

    List<Person> findByLastnameAndAgeGreaterThan(
        String lastname,
        int age
    );
}
~~~

Với lời gọi:

~~~java
people.findByLastnameAndAgeGreaterThan("Nguyen", 25);
~~~

PartTree mô tả hai điều kiện. QueryCreator tạo biểu thức tương đương:

~~~text
lastname = "Nguyen"
AND
age > 25
~~~

Đối tượng KeyValueQuery chứa biểu thức này để chuyển sang lớp thực thi.

## 5. AbstractQueryCreator và PredicateQueryCreator

`AbstractQueryCreator` cung cấp khung thuật toán để duyệt PartTree. QueryCreator cụ thể định nghĩa cách tạo điều kiện cho một Part, cách ghép AND, cách ghép OR và cách hoàn tất query.

`PredicateQueryCreator` là implementation dành cho KeyValue, tạo `KeyValueQuery<Predicate<?>>`. Nó triển khai các điểm mở rộng như:

- `create(part, iterator)`: tạo predicate cho một Part.
- `and(part, base, iterator)`: kết hợp predicate với điều kiện AND.
- `or(base, criteria)`: kết hợp các nhóm điều kiện bằng OR.
- `complete(criteria, sort)`: đóng gói predicate và Sort thành KeyValueQuery.

Sơ đồ khái niệm:

~~~mermaid
flowchart TD
    A["PartTree"] --> B["AbstractQueryCreator"]
    B --> C["PredicateQueryCreator.create"]
    C --> D["Predicate của Part"]
    D --> E["and(...) trong một OrPart"]
    E --> F["or(...) giữa các OrPart"]
    F --> G["complete(predicate, sort)"]
    G --> H["KeyValueQuery<Predicate<?>>"]
~~~

Predicate là biểu thức điều kiện. Nó chưa phải kết quả dữ liệu; QueryEngine mới là thành phần đánh giá biểu thức trên các entity trong keyspace.

### PredicateQueryCreator không phải QueryEngine

Hai lớp có nhiệm vụ khác nhau:

- PredicateQueryCreator tạo điều kiện từ tên phương thức.
- QueryEngine đọc và đánh giá điều kiện trên dữ liệu.

Nếu QueryCreator tạo một dạng Predicate mà QueryEngine không hiểu, truy vấn không thể được thực thi đúng. Việc thay QueryCreator vì vậy phải đi cùng việc xác nhận khả năng của QueryEngine.

## 6. Từ KeyValueQuery đến dữ liệu

Sau khi KeyValuePartTreeQuery tạo query, luồng thực thi tiếp tục qua KeyValueOperations. Trong cấu hình repository KeyValue, implementation này thường là KeyValueTemplate.

Template nhận query cùng kiểu entity để xác định metadata và keyspace, sau đó gọi thao tác tìm kiếm trên KeyValueAdapter. Với `AbstractKeyValueAdapter`, adapter giữ tham chiếu tới QueryEngine và ủy quyền việc `find`/`count` cho engine. Engine dùng các thao tác đọc dữ liệu của adapter để lấy value trong keyspace rồi đánh giá criteria, sort và giới hạn kết quả.

~~~mermaid
sequenceDiagram
    participant Client
    participant Repo as Repository Proxy
    participant PartTreeQuery as KeyValuePartTreeQuery
    participant Creator as QueryCreator
    participant Template as KeyValueTemplate
    participant Engine as QueryEngine
    participant Adapter as KeyValueAdapter

    Client->>Repo: findByLastname("Nguyen")
    Repo->>PartTreeQuery: execute(parameters)
    PartTreeQuery->>Creator: create PartTree query
    Creator-->>PartTreeQuery: KeyValueQuery
    PartTreeQuery->>Template: find(query, Person.class)
    Template->>Adapter: find(query, keyspace, type)
    Adapter->>Engine: execute(query, keyspace)
    Engine->>Adapter: read entries in keyspace
    Adapter-->>Engine: stored values
    Engine-->>Adapter: matching values
    Adapter-->>Template: entities
    Template-->>PartTreeQuery: entities
    PartTreeQuery-->>Repo: result
    Repo-->>Client: List<Person>
~~~

Các chi tiết triển khai bên trong có thể thay đổi theo phiên bản và adapter. Sơ đồ mô tả trách nhiệm và thứ tự khái niệm, không phải cam kết rằng mọi implementation đều gọi từng lớp theo đúng một stack trace giống nhau.

### QueryEngine

QueryEngine chịu trách nhiệm thực thi biểu thức query trên dữ liệu. Tài liệu KeyValue cho phép thay QueryEngine bằng implementation riêng để sử dụng khả năng native của store.

Trong cấu hình Map repositories, `@EnableMapRepositories` có thuộc tính `queryEngineFactory` để cấu hình factory tạo QueryEngine. QueryEngine được chọn phải xử lý được dạng query mà QueryCreator tạo ra.

`QueryEngine` là lớp nền để thực thi `KeyValueQuery` trên `KeyValueAdapter`. API của nó nhận query cùng keyspace, trích xuất criteria, sort, offset và giới hạn số dòng, rồi chuyển các thành phần này tới implementation cụ thể. Nó cũng cung cấp đường thực thi `count` cho số bản ghi phù hợp.

Spring Data KeyValue có các implementation chuyên biệt, chẳng hạn:

- `PredicateQueryEngine`: thực thi `KeyValueQuery` chứa Predicate.
- `SpelQueryEngine`: thực thi `KeyValueQuery` chứa biểu thức SpEL.

Vì `PredicateQueryCreator` tạo query dựa trên Predicate, engine được cấu hình phải hiểu loại criteria đó. Không nên suy ra rằng query tạo bởi PredicateQueryCreator có thể được đưa nguyên trạng vào SpELQueryEngine.

### KeyValueAdapter

Adapter là lớp kết nối tới cấu trúc lưu trữ. Nó cung cấp API truy cập các value theo keyspace và là điểm tích hợp QueryEngine. `AbstractKeyValueAdapter` giữ QueryEngine để ủy quyền các thao tác tìm kiếm và đếm; QueryEngine đọc dữ liệu thông qua các primitive mà adapter cung cấp. Với Map adapter, các value nằm trong cấu trúc Map; adapter khác có thể dùng một hệ thống lưu trữ riêng.

Không nên gộp QueryEngine và Adapter thành một thành phần. QueryEngine quyết định cách đánh giá query; adapter cung cấp khả năng truy cập dữ liệu của store.

## 7. Cấu hình QueryCreator cho Map repositories

`@EnableMapRepositories` kích hoạt Map repository scanning. Trong API hiện hành:

- `queryCreator` cấu hình loại AbstractQueryCreator dùng để tạo PartTree query.
- `queryEngineFactory` cấu hình factory tạo QueryEngine.
- QueryCreator mặc định là `PredicateQueryCreator`.
- QueryCreator phải tạo dạng query mà QueryEngine tương ứng hỗ trợ.

Ví dụ cấu hình mặc định:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.people")
public class MapRepositoryConfiguration {
}
~~~

Nếu muốn chỉ định tường minh QueryCreator:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.PredicateQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.people",
    queryCreator = PredicateQueryCreator.class
)
public class MapRepositoryConfiguration {
}
~~~

Thuộc tính `queryCreator` và `queryEngineFactory` có từ Spring Data KeyValue 3.3.1. `PredicateQueryCreator` có từ 3.3. Khi dự án dùng phiên bản cũ hơn, cần kiểm tra API tương ứng và không sao chép cấu hình của phiên bản mới một cách máy móc.

## 8. QueryCreatorFactory và khả năng mở rộng

KeyValuePartTreeQuery hỗ trợ hai cách nhận QueryCreator:

1. Truyền class của một AbstractQueryCreator để lớp query tạo instance theo PartTree và ParameterAccessor.
2. Truyền `QueryCreatorFactory` để ứng dụng kiểm soát cách tạo creator.

Factory có phương thức:

~~~java
queryCreatorFor(PartTree partTree, ParameterAccessor accessor)
~~~

Factory nhận PartTree và ParameterAccessor, sau đó trả về AbstractQueryCreator phù hợp.

Cách này hữu ích khi ứng dụng cần chọn creator theo metadata hoặc quy tắc riêng. Dù dùng cách nào, creator phải tạo loại KeyValueQuery mà QueryEngine có thể thực thi.

Không nên tùy chỉnh QueryCreator chỉ để thay đổi một điều kiện đơn giản nếu derived query hoặc Query API hiện có đã đáp ứng nhu cầu. Mỗi tùy chỉnh làm tăng trách nhiệm kiểm thử và yêu cầu tương thích với engine.

## 9. CachingKeyValuePartTreeQuery

Spring Data KeyValue còn có `CachingKeyValuePartTreeQuery`, một lớp kế thừa KeyValuePartTreeQuery. API mô tả lớp này là implementation cache query đã được tạo một lần.

Cần phân biệt hai loại dữ liệu:

- **Cấu trúc truy vấn:** phần điều kiện được suy ra từ tên phương thức.
- **Giá trị tham số runtime:** dữ liệu caller truyền vào mỗi lần gọi.

Khi tìm hiểu caching, hãy xác minh phiên bản implementation cụ thể cache phần nào và cách nó xử lý tham số động. Không nên tự kết luận rằng cache query đồng nghĩa cache kết quả dữ liệu hoặc rằng mọi lần gọi repository đều dùng lại nguyên giá trị tham số của lần trước.

Caching query không thay đổi trách nhiệm chính của các thành phần: PartTree mô tả cấu trúc, QueryCreator tạo query và QueryEngine thực thi query.

## 10. Các lỗi thường gặp khi đọc kiến trúc

**Cho rằng PartTree trực tiếp truy vấn dữ liệu.** PartTree chỉ phân tích tên phương thức thành cấu trúc. QueryCreator và QueryEngine mới xử lý các bước tiếp theo.

**Cho rằng KeyValuePartTreeQuery là QueryCreator.** Đây là RepositoryQuery điều phối việc tạo và thực thi query. QueryCreator là thành phần được nó sử dụng.

**Nhầm QueryCreator với QueryEngine.** Creator tạo biểu thức; engine đánh giá biểu thức trên dữ liệu.

**Bỏ qua ParameterAccessor.** QueryCreator cần giá trị tham số runtime để tạo điều kiện có giá trị cụ thể.

**Cho rằng mọi keyword Spring Data đều được hỗ trợ.** Khả năng phụ thuộc QueryCreator và QueryEngine của store, không chỉ danh sách keyword chung.

**Thay QueryCreator mà không thay hoặc kiểm tra QueryEngine.** Hai thành phần phải hiểu cùng một dạng query.

**Coi CachingKeyValuePartTreeQuery là cache kết quả.** Tên lớp nói về cache query được tạo; không nên diễn giải thành cache kết quả entity nếu không có bằng chứng trong implementation.

**Gán trách nhiệm truy vấn cho MapKeyValueAdapter.** Adapter cung cấp khả năng lưu trữ; QueryEngine thực hiện đánh giá điều kiện theo kiến trúc được cấu hình.

## 11. Tự kiểm tra

1. KeyValuePartTreeQuery triển khai interface nào và đảm nhiệm vai trò gì?
2. PartTree nhận những thông tin nào để phân tích method name?
3. ParameterAccessor có nhiệm vụ gì?
4. AbstractQueryCreator cung cấp khung xử lý nào?
5. PredicateQueryCreator tạo loại KeyValueQuery nào?
6. Vì sao QueryCreator và QueryEngine phải tương thích?
7. KeyValueTemplate tham gia ở bước nào?
8. QueryCreatorFactory nhận những đối số nào?
9. CachingKeyValuePartTreeQuery khác cache kết quả truy vấn ở điểm nào?

**Gợi ý trả lời:** KeyValuePartTreeQuery triển khai RepositoryQuery và điều phối tạo/thực thi; PartTree dùng tên method và domain type; ParameterAccessor cung cấp giá trị tham số; AbstractQueryCreator duyệt PartTree và kết hợp điều kiện; PredicateQueryCreator tạo KeyValueQuery chứa Predicate; engine phải hiểu dạng query creator tạo; template nhận query và entity type để chuyển xuống engine/adapter; factory nhận PartTree và ParameterAccessor; caching query không tự chứng minh rằng kết quả entity được cache.

## Tài liệu tham khảo

- [KeyValuePartTreeQuery API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/KeyValuePartTreeQuery.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/QueryEngine.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [QueryEngineFactory API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/QueryEngineFactory.html)
- [Map Repositories – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [KeyValue Template – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)

## Kết luận

KeyValuePartTreeQuery là lớp RepositoryQuery điều phối quá trình tạo và thực thi truy vấn suy ra từ tên phương thức. PartTree phân tích tên method, ParameterAccessor cung cấp giá trị runtime, QueryCreator tạo KeyValueQuery, rồi KeyValueOperations/KeyValueTemplate chuyển query tới QueryEngine và adapter. PredicateQueryCreator là lựa chọn mặc định của Map repositories trong API hiện hành; QueryCreator và QueryEngine phải tương thích. Hiểu đúng ranh giới này giúp đọc luồng nội bộ, cấu hình repository và mở rộng query mà không trộn trách nhiệm giữa parser, creator, engine và storage adapter.

