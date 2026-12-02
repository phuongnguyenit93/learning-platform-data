# Repository, derived query và giới hạn suy diễn truy vấn

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học thuộc chương **Spring Data Elasticsearch**, tập trung vào repository abstraction, cách Spring phân tích tên method để tạo truy vấn và những trường hợp cần viết truy vấn tường minh.

Spring Data Elasticsearch cho phép khai báo một interface repository gắn với entity. Từ tên method như `findByCategoryAndPriceBetween`, Spring Data tạo truy vấn Elasticsearch tương ứng khi khởi tạo repository. Cách này giúp các thao tác phổ biến ngắn gọn và dễ đọc. Tuy nhiên, tên method chỉ diễn đạt được một tập hợp predicate đã định nghĩa. Mapping, analyzer, kiểu field, nested structure, pagination và cách Elasticsearch thực thi vẫn quyết định kết quả thực tế.

## 1. Repository giải quyết vấn đề gì?

Repository là lớp abstraction giữa logic nghiệp vụ và nơi lưu trữ. Service gọi các method như `findById`, `save`, `deleteById` hoặc query method do ứng dụng khai báo. Spring Data tạo proxy cho interface và ủy quyền công việc xuống implementation của Elasticsearch.

Repository thường phù hợp khi ứng dụng cần:

- Lưu, tìm, cập nhật và xóa entity theo ID.
- Tìm document theo một số thuộc tính phổ biến.
- Kết hợp các điều kiện đơn giản bằng `And` và `Or`.
- Phân trang, sắp xếp và giới hạn kết quả.
- Tách logic truy cập dữ liệu khỏi service.

Repository không thay thế toàn bộ Elasticsearch Query DSL. Khi cần nested query, aggregation phức tạp, vector search, script, runtime field hoặc kiểm soát chính xác request, có thể dùng `@Query`, `CriteriaQuery`, `NativeQuery` hoặc custom repository dựa trên `ElasticsearchOperations`.

### 1.1. Các interface nền tảng

`Repository<T, ID>` là interface gốc để đánh dấu một repository quản lý domain type T với kiểu ID là ID. Các interface mở rộng cung cấp những nhóm thao tác khác nhau:

| Interface | Vai trò |
|---|---|
| `Repository<T, ID>` | Marker interface, không tự khai báo CRUD |
| `CrudRepository<T, ID>` | Lưu, tìm theo ID, đếm và xóa |
| `PagingAndSortingRepository<T, ID>` | Thêm khả năng phân trang và sắp xếp |
| `ElasticsearchRepository<T, ID>` | Repository chuyên biệt cho Elasticsearch |

Trong ứng dụng thông thường, có thể mở rộng `ElasticsearchRepository` để có sẵn các thao tác lưu trữ và tìm kiếm cơ bản, sau đó khai báo query method riêng.

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {
}
~~~

`Product` là domain type và `String` là kiểu ID. Spring Data tạo bean repository khi package được scan và cấu hình Elasticsearch repository đã sẵn sàng.

## 2. Khai báo entity và mapping cho repository

Repository cần biết entity nào được lưu trong index nào. Spring Data Elasticsearch sử dụng annotation để mô tả index, ID và field mapping.

~~~java
@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Text)
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Boolean)
    private Boolean active;

    protected Product() {
    }

    // Constructor, getter và setter được lược bớt.
}
~~~

Các annotation chính:

- `@Document(indexName = "products")`: xác định index mà entity sử dụng.
- `@Id`: đánh dấu thuộc tính làm document ID.
- `@Field(type = ...)`: khai báo kiểu Elasticsearch cho thuộc tính.
- `@Setting`: khai báo index settings nếu cần analyzer, số shard hoặc cấu hình khác.

### 2.1. Mapping ảnh hưởng trực tiếp đến derived query

Spring Data phân tích method name dựa trên property của entity, nhưng truy vấn được tạo ra phải phù hợp với mapping Elasticsearch.

| Property | Mapping | Ý nghĩa khi truy vấn |
|---|---|---|
| `sku` | `keyword` | Giá trị chính xác, terms query phù hợp |
| `name` | `text` | Nội dung được analyzer tách token |
| `category` | `keyword` | Lọc chính xác và aggregation |
| `price` | `double` | So sánh và range |
| `active` | `boolean` | Điều kiện true/false |

Ví dụ, tìm category `bikes` là điều kiện exact trên field `keyword`. Tìm nội dung trong `name` là truy vấn trên field `text`, chịu ảnh hưởng của analyzer. Hai thuộc tính đều có kiểu Java `String`, nhưng hành vi tìm kiếm khác nhau.

### 2.2. Tạo index tự động

`@Document` có thuộc tính `createIndex`, mặc định là `true`. Khi repository khởi tạo, Spring Data kiểm tra index đã tồn tại chưa. Nếu index chưa tồn tại, framework có thể tạo index và ghi mapping được suy ra từ annotation entity.

Điều này hữu ích khi phát triển và chạy integration test. Với production, cần hiểu rõ vòng đời mapping:

- Việc tự động tạo index không có nghĩa mọi thay đổi annotation sẽ tự động migrate mapping hiện hữu.
- `alwaysWriteMapping` có thể yêu cầu ghi mapping khi repository khởi tạo kể cả index đã tồn tại; thay đổi không tương thích trên field cũ vẫn có thể bị Elasticsearch từ chối.
- Thay đổi analyzer hoặc kiểu field thường cần quy trình tạo index mới và reindex dữ liệu.
- Nếu hạ tầng quản lý index bằng template/migration riêng, cân nhắc `createIndex = false` và triển khai mapping theo quy trình đó.

Không nên xem entity annotation là công cụ migration schema hoàn chỉnh.

## 3. Kích hoạt repository và inject vào service

Với Spring Boot, auto-configuration thường tạo client và `ElasticsearchOperations` theo cấu hình ứng dụng. Repository được phát hiện qua component scanning. Nếu dùng Java configuration thủ công hoặc cần chỉ định package, có thể bật repository scanning:

~~~java
@Configuration
@EnableElasticsearchRepositories(
    basePackages = "com.example.catalog.repository"
)
public class ElasticsearchRepositoryConfig {
}
~~~

Repository được inject qua constructor:

~~~java
@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Optional<Product> findBySku(String sku) {
        return repository.findFirstBySku(sku);
    }
}
~~~

Trong cấu hình repository thủ công, cần có `ElasticsearchOperations` bean tương ứng. Không tạo repository implementation bằng tay cho từng interface; Spring Data tạo proxy khi ứng dụng khởi động.

## 4. Cách Spring phân tích tên query method

Tên method được chia thành hai phần:

~~~text
findByCategoryAndPriceBetween
|------| |-------------------|
subject        predicate
~~~

- **Subject** mô tả loại thao tác, ví dụ `find`, `exists`, `count`, `delete`.
- Từ khóa `By` đánh dấu nơi bắt đầu predicate.
- **Predicate** gồm property path, toán tử và các từ nối như `And`, `Or`.
- `OrderBy` có thể bổ sung thứ tự sắp xếp tĩnh.

Ví dụ:

~~~java
List<Product> findByCategoryAndPriceBetween(
    String category,
    Double minPrice,
    Double maxPrice
);
~~~

Spring phân tích method thành điều kiện category bằng giá trị đầu tiên, kết hợp với range price bằng hai giá trị tiếp theo. Method name không phải SQL; nó là cú pháp khai báo để Spring chuyển thành query phù hợp với Elasticsearch.

### 4.1. Query lookup strategy

Spring Data hỗ trợ các chiến lược tìm query:

| Strategy | Hành vi |
|---|---|
| `CREATE` | Luôn tạo query từ method name |
| `USE_DECLARED_QUERY` | Tìm query được khai báo; nếu không có thì lỗi khi khởi tạo |
| `CREATE_IF_NOT_FOUND` | Tìm query khai báo trước, nếu không có thì suy diễn từ method name |

`CREATE_IF_NOT_FOUND` là mặc định. Vì vậy, một method có `@Query` sẽ dùng query được khai báo; method không có query khai báo sẽ được phân tích tên.

Spring kiểm tra property path trong quá trình tạo repository. Nếu method tham chiếu property không tồn tại hoặc không thể phân tích, ứng dụng có thể lỗi ngay khi khởi động thay vì đợi tới lúc gọi method.

## 5. Các tiền tố method thường dùng

Một số subject keyword phổ biến:

| Tiền tố | Mục đích | Ví dụ |
|---|---|---|
| `find…By` | Tìm một hoặc nhiều document | `findByCategory` |
| `read…By` | Đọc document | `readBySku` |
| `get…By` | Lấy document | `getBySku` |
| `query…By` | Truy vấn document | `queryByActiveTrue` |
| `search…By` | Tìm kiếm document | `searchByName` |
| `stream…By` | Trả kết quả dạng stream | `streamByCategory` |
| `exists…By` | Kiểm tra tồn tại | `existsBySku` |
| `count…By` | Đếm document khớp điều kiện | `countByCategory` |
| `delete…By` / `remove…By` | Xóa document khớp điều kiện | `deleteByCategory` |

Các method `deleteBy…` có thể xóa nhiều document. Hãy thiết kế điều kiện đủ hẹp, kiểm thử trên dữ liệu mẫu và chỉ gọi từ luồng nghiệp vụ được phép xóa.

### 5.1. Giới hạn First và Top

`First` và `Top` giới hạn số kết quả:

~~~java
Optional<Product> findFirstByCategoryOrderByPriceAsc(String category);

List<Product> findTop10ByCategoryOrderByPriceDesc(String category);
~~~

Nếu không ghi số sau `First` hoặc `Top`, giới hạn mặc định là một kết quả. Có thể kết hợp giới hạn với `Pageable`; giới hạn trong tên method là trần tổng thể, còn `Pageable` có thể thu hẹp số phần tử của trang.

`Distinct` là subject modifier chung của Spring Data, nhưng khả năng distinct phụ thuộc store và kiểu truy vấn. Không nên giả định mọi cách dùng `Distinct` trong repository quan hệ đều có cùng ngữ nghĩa trong Elasticsearch.

## 6. Predicate keyword được Spring Data Elasticsearch hỗ trợ

Elasticsearch module có danh sách predicate riêng. Bảng sau tóm tắt các toán tử thường dùng trong query method:

| Keyword trong method | Ý nghĩa | Ví dụ |
|---|---|---|
| `And` | Kết hợp điều kiện AND | `findByCategoryAndActiveTrue` |
| `Or` | Kết hợp điều kiện OR | `findByCategoryOrSku` |
| `Is`, `Equals` hoặc không ghi | So sánh bằng | `findBySku` |
| `Not`, `IsNot` | Phủ định | `findByCategoryNot` |
| `Between` | Trong khoảng, gồm hai biên | `findByPriceBetween` |
| `LessThan` | Nhỏ hơn | `findByPriceLessThan` |
| `LessThanEqual` | Nhỏ hơn hoặc bằng | `findByPriceLessThanEqual` |
| `GreaterThan` | Lớn hơn | `findByPriceGreaterThan` |
| `GreaterThanEqual` | Lớn hơn hoặc bằng | `findByPriceGreaterThanEqual` |
| `Before`, `After` | Range trước/sau, thường dùng với thời gian | `findByCreatedAtAfter` |
| `Like` | So khớp với wildcard query | `findByNameLike` |
| `StartingWith` | Bắt đầu bằng | `findByNameStartingWith` |
| `EndingWith` | Kết thúc bằng | `findByNameEndingWith` |
| `Containing`, `Contains` | Có chứa chuỗi | `findByNameContaining` |
| `In` | Nằm trong collection | `findBySkuIn` |
| `NotIn` | Không nằm trong collection | `findBySkuNotIn` |
| `True`, `False` | Điều kiện boolean | `findByActiveTrue` |
| `Exists` | Field tồn tại | `findByNameExists` |
| `IsNull` | Field không tồn tại theo truy vấn exists | `findByNameIsNull` |
| `IsNotNull` | Field tồn tại | `findByNameIsNotNull` |
| `IsEmpty` | Field tồn tại nhưng không khớp wildcard bất kỳ | `findByNameIsEmpty` |
| `IsNotEmpty` | Field khớp wildcard bất kỳ | `findByNameIsNotEmpty` |

Danh sách và cách sinh DSL là đặc thù của phiên bản Spring Data Elasticsearch. Khi nâng cấp release train, hãy đối chiếu bảng keyword của phiên bản đang dùng.

### 6.1. And và Or được chuyển thành bool query

Spring Data chuyển các toán tử kết hợp thành bool query:

- `And` thường trở thành các điều kiện trong `bool.must`.
- `Or` trở thành các nhánh `bool.should`.
- `Not` tạo điều kiện phủ định trong `bool.must_not`.

Ví dụ:

~~~java
List<Product> findByCategoryAndActiveTrue(String category);

List<Product> findByCategoryOrSku(
    String category,
    String sku
);
~~~

Method đầu tìm document thỏa cả category và active. Method thứ hai tìm document thỏa category hoặc sku. Nếu cần biểu diễn các nhóm điều kiện lồng nhau như (A AND B) OR (C AND D), tên method dễ trở nên khó hiểu và không thể mô tả mọi cách nhóm tùy ý. Hãy dùng `@Query` hoặc `NativeQuery` để kiểm soát cấu trúc bool rõ ràng.

### 6.2. Range predicate và kiểu dữ liệu

Các toán tử range phù hợp với field số hoặc ngày:

~~~java
List<Product> findByPriceBetween(Double min, Double max);

List<Product> findByPriceGreaterThanEqual(Double min);

List<Product> findByPriceLessThan(Double max);
~~~

`Between` tạo khoảng có hai biên. `GreaterThan` và `LessThan` là điều kiện nghiêm ngặt; các biến thể `GreaterThanEqual` và `LessThanEqual` bao gồm biên.

Đừng dùng range predicate trên field `text` chỉ vì property Java có kiểu `String`. Nếu cần so sánh ngày, map field thành `date` và dùng kiểu Java biểu diễn thời gian phù hợp.

### 6.3. In và NotIn phụ thuộc mapping

Đây là một khác biệt quan trọng của Spring Data Elasticsearch:

- Khi property được đánh dấu `@Field(type = FieldType.Keyword)`, `In` có thể được chuyển thành `terms` query.
- Với property không phải `Keyword`, tài liệu mô tả việc tạo `query_string` chứa các giá trị.

Ví dụ:

~~~java
List<Product> findBySkuIn(Collection<String> skus);
List<Product> findByNameIn(Collection<String> names);
~~~

Nếu `sku` là `keyword`, method đầu phù hợp với exact terms matching. `name` là `text`, nên method thứ hai có thể có ngữ nghĩa query-string khác với một danh sách giá trị chính xác. Không dùng hai method này thay thế nhau mà không kiểm tra mapping và DSL được sinh ra.

### 6.4. Like, StartingWith, EndingWith và Containing

Trong Elasticsearch, các method này được chuyển thành `query_string` với wildcard:

| Method keyword | Dạng wildcard được sinh ra |
|---|---|
| `Like` | Thêm wildcard ở cuối giá trị |
| `StartingWith` | Giá trị theo sau bởi wildcard |
| `EndingWith` | Wildcard ở trước giá trị |
| `Containing` | Wildcard ở hai phía giá trị |

`Containing` thường tạo mẫu tương đương `*giá-trị*`. Đây không đơn giản là phép `contains()` trên Java String:

- `text` được analyzer tách token, nên wildcard query hoạt động trên term đã được lập chỉ mục.
- Wildcard ở đầu mẫu có thể tốn kém trên index lớn.
- Ký tự đặc biệt của query-string có thể ảnh hưởng cách phân tích giá trị.
- Kết quả phụ thuộc mapping và analyzer của field.

Nếu nghiệp vụ cần tìm substring chính xác trên mã hoặc chuỗi chuẩn hóa, hãy cân nhắc `keyword`/normalizer, n-gram analyzer hoặc một trường tìm kiếm riêng. Không mặc định dùng `Containing` cho mọi trường văn bản lớn.

### 6.5. IsNull, IsNotNull và Exists

Elasticsearch không lưu `null` theo cách của cột SQL. Một field có giá trị null thường không tạo indexed value; query `exists` kiểm tra field có giá trị được lập chỉ mục hay không.

Vì vậy:

- `IsNull` được triển khai bằng phủ định `exists`.
- `IsNotNull` được triển khai bằng `exists`.
- Chuỗi rỗng không nhất thiết giống field vắng mặt.
- `null_value` trong mapping có thể làm thay đổi cách giá trị null được lập chỉ mục.
- Mảng rỗng và field chỉ có giá trị null cũng cần kiểm tra theo quy tắc `exists` của Elasticsearch.

Đây không phải phép kiểm tra null hoàn toàn giống SQL. Hãy kiểm tra dữ liệu thực tế và mapping nếu logic nghiệp vụ phân biệt null, missing và empty string.

## 7. Phân tích một số method thực tế

Giả sử `Product` có các property `sku`, `name`, `category`, `price` và `active` như phần mapping:

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    Optional<Product> findFirstBySku(String sku);

    List<Product> findByCategoryAndActiveTrue(String category);

    List<Product> findByPriceBetween(Double min, Double max);

    List<Product> findBySkuIn(Collection<String> skus);

    List<Product> findByNameStartingWith(String prefix);

    List<Product> findByNameContaining(String fragment);

    List<Product> findByCategoryOrderByPriceAsc(String category);

    Page<Product> findByCategory(String category, Pageable pageable);

    long countByCategory(String category);

    boolean existsBySku(String sku);
}
~~~

Mỗi method có thể được đọc như một câu mô tả điều kiện. Tuy nhiên, tên method chỉ là đầu vào cho parser; để hiểu chính xác query, phải đối chiếu bảng mapping và DSL mà phiên bản Spring Data tạo ra.

### 7.1. Đọc kết quả qua repository

~~~java
List<Product> activeBikes =
    repository.findByCategoryAndActiveTrue("bikes");

List<Product> priceRange =
    repository.findByPriceBetween(100.0, 500.0);

Optional<Product> product =
    repository.findFirstBySku("BIKE-001");
~~~

`Optional` phù hợp khi kết quả tối đa một document. Nếu method có thể trả nhiều document, dùng collection, page, slice hoặc search-hit wrapper tương ứng.

## 8. Property path và nested property

Parser không chỉ nhận property trực tiếp. Nó có thể đi qua property lồng nhau trong domain object.

~~~java
class Address {
    private String city;
    private String zipCode;
}

class Customer {
    private String name;
    private Address address;
}
~~~

Repository có thể khai báo:

~~~java
List<Customer> findByAddressZipCode(String zipCode);
~~~

Spring cố gắng phân tích `AddressZipCode` thành đường dẫn `address.zipCode`. Thuật toán ưu tiên thử toàn bộ tên property trước; nếu không tìm thấy, nó tách theo camel case để tìm head và tail.

### 8.1. Xử lý tên property mơ hồ bằng dấu gạch dưới

Giả sử entity có cả `addressZip` và `address.zipCode`. Parser có thể chọn property trực tiếp `addressZip` trước, dẫn đến đường dẫn sai. Dùng `_` để chỉ rõ điểm tách:

~~~java
List<Customer> findByAddress_ZipCode(String zipCode);
~~~

Dấu gạch dưới là ký tự đặc biệt trong property expression. Nên dùng quy tắc đặt tên Java camelCase và tránh đặt tên property có dấu gạch dưới nếu không có lý do rõ ràng.

### 8.2. Phân biệt property path với Elasticsearch nested query

Việc parser hiểu `address.zipCode` chỉ xác nhận đường đi qua property của entity. Nó không tự bảo đảm query được bọc trong Elasticsearch `nested` query đúng với mapping.

Nếu một mảng object được map thành `nested`, truy vấn cần nested query để giữ mối quan hệ giữa các thuộc tính của cùng một phần tử. Một derived query thông thường không thể diễn đạt mọi nested bool/query lồng nhau. Hãy dùng `NativeQuery` hoặc custom repository và kiểm tra DSL thực tế.

## 9. Reserved method name: findById

Một lỗi dễ nhầm xảy ra khi entity có property tên `id` nhưng thuộc tính được đánh dấu `@Id` lại mang tên khác.

~~~java
class User {
    @Id
    private Long pk;

    private Long id;
}
~~~

Trong trường hợp này:

~~~java
Optional<User> findById(Long value);
~~~

được hiểu là method CRUD kế thừa và tìm theo identifier property `pk`, không phải derived query trên property `id`.

Muốn truy vấn property `id` riêng, có thể thêm phần mô tả trước `By`:

~~~java
Optional<User> findUserById(Long value);
Optional<User> findByPk(Long value);
~~~

Quy tắc này cũng ảnh hưởng các method reserved như `existsById` và `deleteById`. Hãy phân biệt ID của Elasticsearch document với property có tên `id` trong `_source`.

## 10. Sắp xếp tĩnh bằng OrderBy

Có thể khai báo thứ tự sắp xếp ngay trong tên method:

~~~java
List<Product> findByCategoryOrderByPriceAscNameAsc(String category);

List<Product> findByCategoryOrderByPriceDesc(String category);
~~~

`Asc` là tăng dần và `Desc` là giảm dần. Nhiều property có thể nối tiếp nhau trong cùng `OrderBy`.

Sort field phải phù hợp mapping:

- Numeric/date/keyword thường có thể sắp xếp qua doc values.
- `text` thường không phù hợp để sort trực tiếp; dùng multi-field `keyword` nếu cần sort chuỗi.
- Analyzer và normalizer ảnh hưởng giá trị được lập chỉ mục nhưng không thay đổi quy tắc sort của field thành `text`.

Đừng giả định `OrderByName` luôn sắp xếp theo thứ tự chữ cái mong muốn nếu `name` là `text`. Hãy kiểm tra mapping và field thực tế được sử dụng.

## 11. Phân trang và sắp xếp động

Repository query method nhận các tham số đặc biệt:

- `Pageable`: phân trang và có thể chứa sort.
- `Sort`: chỉ sắp xếp.
- `Limit`: giới hạn số kết quả ở các phiên bản hỗ trợ.

Ví dụ:

~~~java
Page<Product> findByCategory(
    String category,
    Pageable pageable
);

Slice<Product> findByActiveTrue(Pageable pageable);

List<Product> findByCategory(
    String category,
    Sort sort
);
~~~

Gọi method:

~~~java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.asc("sku")
    )
);

Page<Product> page = repository.findByCategory("bikes", pageable);
~~~

`PageRequest` bắt đầu từ trang 0. `Pageable` và `Sort` đã mô tả các khía cạnh có thể kết hợp; không truyền đồng thời `Pageable` với một `Sort` riêng hoặc `Limit` riêng trong cùng query method nếu phiên bản Spring Data quy định chúng là tham số loại trừ lẫn nhau.

Các API nhận `Pageable`, `Sort` hoặc `Limit` thường yêu cầu giá trị không null. Nếu không muốn áp dụng phân trang/sắp xếp, dùng `Pageable.unpaged()`, `Sort.unsorted()` hoặc `Limit.unlimited()` tương ứng.

### 11.1. Page, Slice và List khác nhau thế nào?

| Kiểu trả về | Thông tin | Chi phí cần lưu ý |
|---|---|---|
| `List<T>` | Các entity trong phạm vi truy vấn | Có thể tải toàn bộ kết quả vào bộ nhớ |
| `Page<T>` | Nội dung trang, tổng phần tử và tổng số trang | Thường cần thêm count query |
| `Slice<T>` | Nội dung trang và có trang tiếp theo hay không | Không cần biết tổng số kết quả |
| `Stream<T>` | Duyệt kết quả theo luồng | Phải đóng stream để giải phóng tài nguyên |
| `SearchHits<T>` | Hit cùng score, ID, sort values và metadata | Hữu ích khi cần thông tin search |
| `SearchPage<T>` | Page chứa SearchHits | Kết hợp metadata search và paging |

Nếu màn hình chỉ cần nút “Trang tiếp theo”, `Slice` thường phù hợp hơn `Page`. `Page` có thể kích hoạt count query để tính tổng số kết quả, việc này tốn thêm chi phí trên index lớn.

### 11.2. Stream phải được đóng

Với repository method trả `Stream`, dùng try-with-resources:

~~~java
try (Stream<Product> products =
        repository.streamByCategory("bikes")) {

    products.forEach(product ->
        process(product)
    );
}
~~~

Không giữ stream lâu hơn transaction/request cần thiết và không quên đóng khi có exception. Streaming không có nghĩa dữ liệu có thể được đọc vô hạn mà không tiêu tốn tài nguyên phía Elasticsearch.

## 12. Giới hạn của phân trang offset trong Elasticsearch

`Pageable` thường biểu diễn trang bằng offset và page size. Elasticsearch dùng `from` và `size` cho kiểu phân trang này. Giá trị mặc định của `index.max_result_window` là 10.000, giới hạn tổng `from + size`.

Ví dụ:

- Trang 0, size 20: offset 0.
- Trang 10, size 20: offset 200.
- Trang 500, size 20: offset 10.000.

Khi offset lớn, Elasticsearch phải thu thập các hit bị bỏ qua trên từng shard trước khi trả trang cần thiết. Chi phí bộ nhớ và CPU tăng theo `from + size`. Việc tăng `max_result_window` không phải cách mở rộng phân trang miễn phí.

Nếu cần đọc tập kết quả lớn:

- Dùng `Stream`/scroll cho tác vụ duyệt tuần tự khi phù hợp.
- Dùng `search_after` cùng sort ổn định cho phân trang sâu.
- Dùng Point in Time (PIT) với `search_after` khi cần snapshot nhất quán trong lúc index tiếp tục thay đổi.
- Tạo custom repository dựa trên `ElasticsearchOperations` để kiểm soát các tham số tìm kiếm nâng cao.

Repository abstraction không làm biến mất giới hạn của Elasticsearch Search API.

## 13. Query được khai báo bằng @Query

Khi tên method quá dài hoặc không thể diễn đạt đúng query, dùng annotation `@Query`. Giá trị annotation là chuỗi JSON mô tả Elasticsearch query; chuỗi này được đặt làm nội dung của phần `query` trong search request.

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    @Query("""
        {
          "match": {
            "name": {
              "query": "?0"
            }
          }
        }
        """)
    Page<Product> searchByName(
        String text,
        Pageable pageable
    );
}
~~~

Placeholder `?0`, `?1`, `?2` lần lượt tham chiếu tham số method theo vị trí bắt đầu từ 0. Ví dụ `?0` là `text`.

### 13.1. Dùng @Query cho terms query

Nếu cần exact matching trên keyword, có thể khai báo rõ `terms` query:

~~~java
@Query("""
    {
      "terms": {
        "sku": ?0
      }
    }
    """)
List<Product> findProductsBySkus(Collection<String> skus);
~~~

Collection được chèn dưới dạng JSON array. Không đặt dấu nháy bao quanh placeholder khi nó đại diện cho một JSON array.

### 13.2. Dùng SpEL trong @Query

`@Query` hỗ trợ SpEL để truy cập tham số, property của tham số hoặc bean. Ví dụ:

~~~java
@Query("""
    {
      "terms": {
        "sku": #{#skus}
      }
    }
    """)
List<Product> findBySkuValues(Collection<String> skus);
~~~

SpEL giúp xây dựng một số cấu trúc động, nhưng cần kiểm soát dữ liệu đầu vào. Không nối chuỗi JSON tùy ý từ request người dùng vào query. Hãy ưu tiên placeholder hoặc truyền giá trị có kiểu rõ ràng; các tên field và cấu trúc query nên do ứng dụng kiểm soát.

### 13.3. Dùng stored search template

Nếu query được quản lý tập trung trên Elasticsearch, repository method có thể dùng @SearchTemplateQuery để gọi stored search template:

~~~java
@SearchTemplateQuery(id = "product-by-category")
SearchHits<Product> searchWithCategoryTemplate(String category);
~~~

Các tham số method được truyền vào template dưới dạng cặp tên/giá trị. Cách này phù hợp khi nhiều ứng dụng cần dùng chung một query template; template phải được tạo và quản lý riêng trên cluster.

## 14. Khi nào dùng CriteriaQuery?

`CriteriaQuery` cho phép xây query bằng API Java thay vì ghép JSON. Cách này phù hợp với điều kiện đơn giản đến trung bình, có thể ghép `Criteria` theo chuỗi.

~~~java
Criteria criteria = new Criteria("category").is("bikes")
    .and("active").is(true);

Query query = new CriteriaQuery(criteria);

// operations là ElasticsearchOperations bean được inject.
SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

Trong Criteria API:

- Các điều kiện AND được ghép theo `must`.
- Các điều kiện OR được ghép theo `should`.
- Có thể tạo sub-criteria để nhóm điều kiện.

Criteria API có phạm vi biểu đạt riêng. Nếu query yêu cầu cấu trúc DSL mà Criteria không hỗ trợ hoặc khó diễn đạt, dùng `NativeQuery`.

## 15. NativeQuery và ElasticsearchOperations

`ElasticsearchOperations` cung cấp các thao tác lưu document, tìm kiếm và quản lý index. Nó phù hợp để xây custom repository khi cần kiểm soát query mà vẫn giữ mapping conversion của Spring Data.

`NativeQuery` cho phép sử dụng các kiểu query của Elasticsearch Java API Client, do đó phù hợp với truy vấn phức tạp, aggregation hoặc tính năng không thể biểu đạt bằng tên method.

Ví dụ custom repository:

~~~java
public interface ProductSearchRepository {
    SearchHits<Product> searchByNameAndPrice(
        String text,
        double minPrice,
        double maxPrice,
        Pageable pageable
    );
}
~~~

Implementation:

~~~java
public class ProductSearchRepositoryImpl
        implements ProductSearchRepository {

    private final ElasticsearchOperations operations;

    public ProductSearchRepositoryImpl(
            ElasticsearchOperations operations) {
        this.operations = operations;
    }

    @Override
    public SearchHits<Product> searchByNameAndPrice(
            String text,
            double minPrice,
            double maxPrice,
            Pageable pageable) {

        Query query = NativeQuery.builder()
            .withQuery(q -> q.bool(b -> b
                .must(m -> m.match(mm -> mm
                    .field("name")
                    .query(text)
                ))
                .filter(f -> f.range(r -> r.number(n -> n
                    .field("price")
                    .gte(minPrice)
                    .lte(maxPrice)
                )))
            ))
            .withPageable(pageable)
            .build();

        return operations.search(query, Product.class);
    }
}
~~~

Repository chính mở rộng custom interface:

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String>,
                ProductSearchRepository {
}
~~~

Spring Data ghép custom implementation với repository proxy theo quy ước tên implementation. Tên class và package phải phù hợp cấu hình repository fragment của phiên bản Spring Data đang dùng.

### 15.1. Kết hợp aggregation

`NativeQuery` có thể khai báo aggregation trong cùng request:

~~~java
Query query = NativeQuery.builder()
    .withQuery(q -> q.term(t -> t
        .field("active")
        .value(v -> v.booleanValue(true))
    ))
    .withAggregation("by_category", a -> a
        .terms(t -> t
            .field("category")
            .size(20)
        )
    )
    .withMaxResults(0)
    .build();

SearchHits<Product> hits =
    operations.search(query, Product.class);
~~~

Khi chỉ cần aggregation, hãy hạn chế số document hit trả về. Cách đọc aggregation từ kết quả phụ thuộc kiểu aggregation và phiên bản client; tham khảo API của `SearchHits` và `AggregationsContainer` tương ứng.

## 16. Những giới hạn quan trọng của derived query

Derived query giúp giảm code, nhưng có các giới hạn cụ thể:

| Tình huống | Vì sao dễ gặp vấn đề | Hướng xử lý |
|---|---|---|
| Query có bool lồng nhau | Method name không thể biểu diễn mọi cách nhóm điều kiện | `@Query` hoặc `NativeQuery` |
| Exact matching trên text | `text` bị analyzer xử lý và query_string có ngữ nghĩa riêng | Dùng keyword multi-field và `term`/`terms` |
| In trên field không phải keyword | Có thể tạo query_string thay vì terms | Kiểm tra mapping; dùng `@Query` hoặc `NativeQuery` nếu cần exact |
| Substring/wildcard lớn | `Containing` có thể tạo wildcard ở đầu và cuối | N-gram, keyword strategy hoặc query chuyên biệt |
| Nested document | Property traversal không tự đảm bảo nested query semantics | Dùng nested query trong `NativeQuery` |
| Geo-shape với GeoJson | Derived method cho GeoJson geo-shape không được hỗ trợ | Custom repository với `CriteriaQuery` hoặc `NativeQuery` |
| Aggregation, script, runtime field | Không có đủ biểu đạt trong method name | `NativeQuery` và `ElasticsearchOperations` |
| Vector/kNN hoặc hybrid search | Cần các cấu trúc request chuyên biệt | `NativeQuery`/API tương ứng |
| Sort trên text | Text field không phù hợp cho sort thông thường | Sort trên keyword multi-field |
| Phân trang sâu | Offset tăng chi phí và chạm `max_result_window` | Scroll/stream hoặc `search_after` + PIT |

### 16.1. Derived query dùng query_string cho nhiều predicate

Trong triển khai Elasticsearch, ví dụ `findByNameAndPrice` được dịch thành bool query với các điều kiện `query_string`. Đây là chi tiết quan trọng: method name không đồng nghĩa mỗi property được chuyển thành một `term` query.

`query_string` có cú pháp riêng, hỗ trợ toán tử và ký tự đặc biệt. Nếu dữ liệu người dùng chứa các ký tự như `+`, `-`, `:`, `(` hoặc `)`, kết quả có thể khác với phép so sánh chuỗi đơn giản mà người gọi mong đợi.

Nếu cần semantics chính xác và dễ dự đoán, hãy chọn query DSL phù hợp với mapping:

- `term` hoặc `terms` cho giá trị exact trên keyword.
- `match` cho full-text trên text.
- `range` cho số và ngày.
- `nested` cho nested mapping.
- `prefix`, `wildcard` hoặc `regexp` chỉ khi đã đánh giá chi phí và mapping.

### 16.2. Method name không kiểm tra mapping ở cluster

Spring kiểm tra property có tồn tại trong domain class. Nó không bảo đảm Elasticsearch index đang dùng có field cùng tên và đúng kiểu mapping.

Ví dụ:

~~~java
List<Product> findByPriceBetween(Double min, Double max);
~~~

Method có thể được tạo thành công nếu `Product` có property `price`, nhưng truy vấn vẫn có thể lỗi hoặc không đúng nếu index cũ map `price` thành `text` thay vì numeric.

Hãy đồng bộ:

1. Domain class.
2. Annotation mapping.
3. Mapping thực tế trong Elasticsearch.
4. Query method và kiểu tham số.

## 17. Kiểm tra query được sinh ra

Khi derived query trả kết quả bất ngờ, kiểm tra lần lượt:

1. Tên property và đường dẫn property.
2. Mapping thực tế của field.
3. Analyzer/normalizer.
4. Kiểu predicate được sinh ra.
5. Sort field và pagination.
6. Kết quả trên dữ liệu mẫu có thể dự đoán.

Có thể bật log phù hợp cho package Spring Data Elasticsearch và client để quan sát request trong môi trường phát triển. Tránh ghi toàn bộ query có dữ liệu nhạy cảm vào log production.

Với query quan trọng, viết integration test dùng Elasticsearch thật hoặc Testcontainers. Kiểm thử chỉ ở repository interface không xác minh được analyzer, nested mapping, sort và query DSL trên server.

### 17.1. Kiểm thử các trường hợp biên

Một bộ test cho `ProductRepository` nên có:

- Category có nhiều sản phẩm và category không tồn tại.
- Giá nằm đúng biên `min` và `max` của `Between`.
- `sku` exact và `name` full-text.
- `In` với collection rỗng, một phần tử và nhiều phần tử.
- Chuỗi chứa ký tự đặc biệt khi dùng `Like` hoặc `Containing`.
- Field bị thiếu, null, empty string và giá trị `null_value` nếu mapping sử dụng.
- Trang đầu, trang cuối, sort nhiều field và tổng kết quả lớn.
- Index mapping sai kiểu so với entity.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Ứng dụng lỗi khi khởi động repository | Method name không parse được hoặc property không tồn tại | Kiểm tra subject, predicate và property path |
| `findById` trả document khác kỳ vọng | Method trùng reserved CRUD method | Kiểm tra property `@Id`; đổi tên method như `findUserById` khi cần |
| `findByNameContaining` chậm | Wildcard query có thể tốn kém, nhất là wildcard đầu | Dùng n-gram hoặc thiết kế field tìm kiếm riêng |
| `In` không exact như mong muốn | Field không map `keyword`, query có thể thành query_string | Map keyword hoặc dùng terms query tường minh |
| Không sort được field | Sort trên text hoặc field không có doc values | Dùng keyword multi-field hoặc numeric/date |
| Page có count rất chậm | `Page` cần tính tổng số kết quả | Dùng `Slice` nếu chỉ cần biết còn trang tiếp |
| Trang sâu bị lỗi | `from + size` vượt `index.max_result_window` | Dùng search_after/PIT hoặc streaming |
| Kết quả nested không chính xác | Query không chạy trong nested context | Dùng nested query trong `NativeQuery` |
| Mapping không khớp entity | Index đã tồn tại với mapping cũ | Kiểm tra mapping, tạo index mới và reindex nếu cần |
| `@Query` JSON không hợp lệ | Query string sai cấu trúc hoặc placeholder đặt sai | Validate JSON và kiểm tra DSL |
| Method delete xóa quá nhiều | Predicate quá rộng hoặc thiếu điều kiện | Kiểm tra query trước khi bật luồng xóa; thêm xác nhận nghiệp vụ |

## 19. Bài thực hành: repository cho catalog sản phẩm

### Mục tiêu

Tạo repository cho index `products`, sử dụng derived query cho điều kiện đơn giản, phân trang/sắp xếp và chuyển một truy vấn phức tạp sang custom repository.

### Chuẩn bị

- Spring Boot và Spring Data Elasticsearch tương thích.
- Elasticsearch có thể truy cập từ ứng dụng.
- Index `products` với `sku`/`category` là keyword, `name` là text, `price` là double và `active` là boolean.
- Domain class `Product` có `@Document`, `@Id` và `@Field`.

### Bước 1: khai báo repository

~~~java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    Optional<Product> findFirstBySku(String sku);

    List<Product> findByCategoryAndActiveTrue(String category);

    List<Product> findByPriceBetween(Double min, Double max);

    List<Product> findBySkuIn(Collection<String> skus);

    Slice<Product> findByCategory(
        String category,
        Pageable pageable
    );
}
~~~

### Bước 2: gọi repository từ service

~~~java
Pageable firstPage = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.asc("price"))
);

Slice<Product> products =
    repository.findByCategory("bikes", firstPage);

products.getContent().forEach(System.out::println);

if (products.hasNext()) {
    System.out.println("Còn trang tiếp theo");
}
~~~

### Bước 3: khai báo truy vấn tường minh

~~~java
@Query("""
    {
      "bool": {
        "must": [
          {
            "match": {
              "name": {
                "query": "?0"
              }
            }
          }
        ],
        "filter": [
          {
            "range": {
              "price": {
                "gte": ?1,
                "lte": ?2
              }
            }
          }
        ]
      }
    }
    """)
List<Product> searchByNameAndPrice(
    String text,
    Double minPrice,
    Double maxPrice
);
~~~

### Bước 4: so sánh kết quả

1. Gọi `findBySkuIn` và xác nhận `sku` là keyword.
2. Gọi `findByNameContaining` và quan sát khác biệt với `match`.
3. So sánh `Page` và `Slice`, kiểm tra tổng số kết quả và số request.
4. Dùng `PageRequest` với offset lớn để quan sát giới hạn phân trang.
5. Chuyển query nhiều điều kiện sang `@Query` hoặc `NativeQuery`.
6. Thử một method tham chiếu property sai để quan sát lỗi khởi tạo repository.

### Kết quả mong đợi

- Repository được Spring phát hiện và inject thành công.
- CRUD và query method hoạt động với mapping đã khai báo.
- `In` trên `sku` có exact semantics phù hợp keyword.
- `Slice` cho biết còn trang tiếp theo mà không cần tổng số kết quả.
- Query phức tạp được chuyển sang API truy vấn tường minh.
- Test xác nhận hành vi với mapping thực tế, không chỉ dựa vào tên method.

## 20. Checklist thiết kế repository

- [ ] Entity có `@Document`, `@Id` và `@Field` phù hợp mapping.
- [ ] Index và mapping được quản lý theo quy trình rõ ràng.
- [ ] Repository mở rộng đúng interface và đúng kiểu ID.
- [ ] Query method chỉ dùng predicate được Elasticsearch module hỗ trợ.
- [ ] `In`/`NotIn` được kiểm tra theo kiểu mapping.
- [ ] `Containing`/wildcard chỉ dùng khi đã đánh giá hiệu năng.
- [ ] Reserved method `findById` không xung đột property.
- [ ] Property path nested được kiểm tra và không nhầm với nested query.
- [ ] `Page` chỉ dùng khi cần total count; cân nhắc `Slice`.
- [ ] Stream được đóng đúng cách.
- [ ] Sort field phù hợp mapping và doc values.
- [ ] Deep pagination dùng scroll/search_after/PIT khi phù hợp.
- [ ] Query phức tạp dùng `@Query`, `CriteriaQuery` hoặc `NativeQuery`.
- [ ] Delete query có predicate hẹp và được kiểm soát.
- [ ] Có integration test trên Elasticsearch với mapping đại diện.

## 21. Tài liệu tham khảo

- [Elasticsearch Repositories](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repositories.html) — khai báo repository, entity mapping và tạo index.
- [Query methods](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/repositories/elasticsearch-repository-queries.html) — derived query, keyword đặc thù, `@Query` và search template.
- [Defining Query Methods](https://docs.spring.io/spring-data/elasticsearch/reference/repositories/query-methods-details.html) — parser, property expression, reserved method và pagination.
- [Repository query keywords](https://docs.spring.io/spring-data/elasticsearch/reference/repositories/query-keywords-reference.html) — subject, predicate và modifier keyword.
- [Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html) — `CriteriaQuery`, `StringQuery`, `NativeQuery` và `ElasticsearchOperations`.
- [Document annotation API](https://docs.spring.io/spring-data/elasticsearch/docs/current/api/org/springframework/data/elasticsearch/annotations/Document.html) — `createIndex`, `alwaysWriteMapping` và các thuộc tính document.
- [Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results) — `from`, `size`, `search_after` và deep pagination.
- [General index settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules) — `index.max_result_window` và giới hạn kết quả.

Tên keyword, API và khả năng tương thích thay đổi theo phiên bản Spring Data Elasticsearch, Spring Data Commons và Elasticsearch. Hãy đối chiếu tài liệu của đúng release train trong dự án trước khi sử dụng một method hoặc query API mới.
