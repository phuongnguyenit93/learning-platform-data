# Kiểm tra toán tử truy vấn, null và thuộc tính lồng nhau

Trong module **SPRING_DATA_KEY_VALUE**, repository và `KeyValueTemplate` cho phép truy vấn entity theo thuộc tính trong keyspace. Tên phương thức như `findByStatus`, `findByAgeGreaterThan`, `findByNicknameIsNull` hoặc `findByAddress_City` được Spring Data phân tích để tạo điều kiện truy vấn. Khi sử dụng Map adapter, cần kiểm thử trên adapter thực tế vì việc phân tích tên method và cách query engine đánh giá thuộc tính vẫn phải tương thích với mapping cùng khả năng của store.

Kiểm thử truy vấn nên xác minh ba nhóm hành vi: toán tử có chọn đúng bản ghi hay không; giá trị null được xử lý như thế nào; và property path có truy cập đúng thuộc tính lồng nhau hay không. Kết quả nên được so sánh theo ID hoặc tập giá trị, không phụ thuộc thứ tự nếu truy vấn không khai báo `Sort`.

## 1. Vì sao cần kiểm thử query method trên adapter thật?

Spring Data có thể phân tích method name thành điều kiện, nhưng adapter/query engine mới quyết định cách điều kiện được thực thi trên dữ liệu. Một method có thể được phân tích thành công nhưng vẫn không có hành vi như ứng dụng mong đợi do:

- Property name sai hoặc không khớp mapping metadata.
- Kiểu tham số không tương thích với kiểu field.
- Toán tử không được query engine/adapter hỗ trợ.
- Giá trị null được diễn giải khác với giả định của ứng dụng.
- Property path lồng nhau không được adapter hỗ trợ hoặc có cách xử lý parent null riêng.
- Dữ liệu test cũ còn tồn tại trong Map và ảnh hưởng kết quả.

Mock repository chỉ xác minh service gọi đúng method với đúng tham số. Mock không xác minh Spring Data có phân tích method name, đánh giá toán tử, xử lý null hay đọc nested property chính xác hay không. Những hành vi này cần integration test với repository và adapter thật.

## 2. Entity và dữ liệu kiểm thử mẫu

Ví dụ dùng entity `Customer` với field đơn giản và một object `Address` lồng bên trong:

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String status;
    private Integer age;
    private String nickname;
    private Address address;

    protected Customer() {
    }

    public Customer(String id, String name, String status,
                    Integer age, String nickname, Address address) {
        this.id = id;
        this.name = name;
        this.status = status;
        this.age = age;
        this.nickname = nickname;
        this.address = address;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}

public class Address {

    private String city;
    private String district;

    protected Address() {
    }

    public Address(String city, String district) {
        this.city = city;
        this.district = district;
    }
}
```

Trong ví dụ, `age` dùng `Integer` thay vì `int` để có thể biểu diễn null. `nickname` cũng có thể null. `address` là object lồng nhau; cả `address` và `address.city` đều có thể vắng giá trị.

Dữ liệu fixture:

| ID | Name | Status | Age | Nickname | Address |
|---|---|---|---:|---|---|
| `c-01` | Lan | ACTIVE | 25 | `lan` | Da Nang / Hai Chau |
| `c-02` | Minh | ACTIVE | 18 | null | Hanoi / Ba Dinh |
| `c-03` | Hoa | SUSPENDED | 35 | chuỗi rỗng | Da Nang / Son Tra |
| `c-04` | Nam | SUSPENDED | 42 | `nam42` | address null |
| `c-05` | An | ACTIVE | null | null | city null / district null |

Fixture có giá trị thường, giá trị biên, null và chuỗi rỗng để test không vô tình gộp các trạng thái khác nhau.

## 3. Khai báo repository cho các toán tử cần kiểm tra

Repository kế thừa `KeyValueRepository` và khai báo các query method:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);

    Iterable<Customer> findByStatusNot(String status);

    Iterable<Customer> findByAgeGreaterThan(Integer age);

    Iterable<Customer> findByAgeBetween(Integer minimum, Integer maximum);

    Iterable<Customer> findByStatusIn(Collection<String> statuses);

    Iterable<Customer> findByNicknameIsNull();

    Iterable<Customer> findByNicknameIsNotNull();

    Iterable<Customer> findByAddress_City(String city);

    Iterable<Customer> findByAddress_CityIsNull();
}
```

`Address` trong tên `findByAddress_City` là property của `Customer`; `City` là property của `Address`. Dấu gạch dưới giúp phân tách rõ property path, tránh parser hiểu nhầm một property tên `addressCity` nếu entity có tên đó.

Các toán tử trong ví dụ là những dạng query method phổ biến của Spring Data. Cần chạy test với phiên bản Spring Data KeyValue và adapter dự án đang dùng để xác nhận khả năng thực thi cụ thể; không suy ra rằng mọi keyword mà Spring Data Commons nhận diện đều được mọi query engine hỗ trợ.

## 4. Cấu hình integration test với Map repository

Integration test cần khởi tạo Spring context có repository scanning và `KeyValueTemplate` gắn với Map adapter. Ví dụ cấu hình dưới đây minh họa cách tổ chức; package import của `MapKeyValueAdapter` và các bean cần khớp phiên bản Spring Data Map/KeyValue trong dự án:

```java
@Configuration
@EnableMapRepositories(
        basePackages = "com.example.customer.repository",
        keyValueTemplateRef = "keyValueTemplate"
)
class TestKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Test có thể dùng `@SpringJUnitConfig(TestKeyValueConfiguration.class)` hoặc cấu hình Spring Boot hiện có để inject `CustomerRepository`. Không cần tạo mock repository trong bài test nhằm kiểm tra query semantics.

## 5. Chuẩn bị fixture và cô lập test

Mỗi test cần bắt đầu từ một tập dữ liệu đã biết. Với repository dùng Map adapter, có thể xóa dữ liệu trong keyspace bằng `deleteAll()` rồi lưu lại fixture:

```java
@SpringJUnitConfig(TestKeyValueConfiguration.class)
class CustomerRepositoryQueryTests {

    @Autowired
    CustomerRepository repository;

    @BeforeEach
    void setUp() {
        repository.deleteAll();

        repository.saveAll(List.of(
                new Customer("c-01", "Lan", "ACTIVE", 25,
                        "lan", new Address("Da Nang", "Hai Chau")),
                new Customer("c-02", "Minh", "ACTIVE", 18,
                        null, new Address("Hanoi", "Ba Dinh")),
                new Customer("c-03", "Hoa", "SUSPENDED", 35,
                        "", new Address("Da Nang", "Son Tra")),
                new Customer("c-04", "Nam", "SUSPENDED", 42,
                        "nam42", null),
                new Customer("c-05", "An", "ACTIVE", null,
                        null, new Address(null, null))
        ));
    }

    private Set<String> ids(Iterable<Customer> customers) {
        Set<String> result = new HashSet<>();
        customers.forEach(customer -> result.add(customer.getId()));
        return result;
    }
}
```

Đây là khung test: bổ sung import, constructor/getter cần thiết và cấu hình test context theo dự án. Nếu nhiều test context dùng chung một Map singleton, cần đảm bảo dữ liệu được dọn sạch hoặc tạo adapter riêng cho mỗi context. Không để test phụ thuộc vào thứ tự chạy.

## 6. Kiểm tra toán tử bằng (equality)

Method `findByStatus` diễn đạt điều kiện bằng trên thuộc tính `status`:

```java
@Test
void findsCustomersByEqualStatus() {
    assertEquals(
            Set.of("c-01", "c-02", "c-05"),
            ids(repository.findByStatus("ACTIVE"))
    );
}
```

Test này xác nhận:

- Property `status` được phân giải đúng.
- Giá trị chuỗi được so sánh theo equality.
- Các entity có status khác không xuất hiện.
- Kết quả không phụ thuộc thứ tự Map trả về.

Nên có thêm test cho giá trị không khớp và chuỗi rỗng nếu domain cho phép:

```java
@Test
void returnsEmptyResultWhenNoStatusMatches() {
    assertTrue(ids(repository.findByStatus("UNKNOWN")).isEmpty());
}
```

Không nên chỉ kiểm tra `size()` nếu hai entity khác nhau có thể vô tình thay thế nhau do trùng ID hoặc fixture bị dùng chung. So sánh tập ID giúp phát hiện chính xác bản ghi nào được trả về.

## 7. Kiểm tra toán tử phủ định (Not)

Method `findByStatusNot` tìm entity có giá trị status khác giá trị được truyền vào:

```java
@Test
void findsCustomersWithDifferentStatus() {
    assertEquals(
            Set.of("c-03", "c-04"),
            ids(repository.findByStatusNot("ACTIVE"))
    );
}
```

Fixture trên không có status null, nên test tập trung vào phép phủ định trên giá trị không null. Null semantics cần được kiểm tra riêng, không suy ra từ test `Not` này.

Đừng tự giả định `Not` luôn bao gồm hoặc loại trừ null theo ý muốn nghiệp vụ. Hãy tạo fixture có field null và viết test xác định hành vi của query engine. Nếu nghiệp vụ muốn “khác ACTIVE và có giá trị”, kết hợp điều kiện null một cách tường minh nếu API hỗ trợ.

## 8. Kiểm tra toán tử so sánh và khoảng giá trị

Với field số, có thể kiểm tra các toán tử như `GreaterThan` và `Between`:

```java
@Test
void findsCustomersOlderThanThreshold() {
    assertEquals(
            Set.of("c-03", "c-04"),
            ids(repository.findByAgeGreaterThan(25))
    );
}

@Test
void findsCustomersWithinInclusiveRange() {
    assertEquals(
            Set.of("c-01", "c-03"),
            ids(repository.findByAgeBetween(25, 35))
    );
}
```

Với `Between`, cần xác minh biên dưới và biên trên theo semantics của keyword trong phiên bản đang dùng. Test nên bao gồm giá trị đúng bằng biên, nhỏ hơn biên và lớn hơn biên. Nếu field có thể null, kiểm tra riêng để xác định query engine xử lý null khi so sánh số.

Tham số nên dùng `Integer` tương thích với `Customer.age`. Không truyền chuỗi `"25"` rồi dựa vào chuyển đổi ngầm vì adapter/converter có thể xử lý khác nhau.

## 9. Kiểm tra toán tử In

`In` dùng để tìm entity có giá trị thuộc một tập cho trước:

```java
@Test
void findsCustomersInSelectedStatuses() {
    assertEquals(
            Set.of("c-01", "c-02", "c-03", "c-04", "c-05"),
            ids(repository.findByStatusIn(
                    List.of("ACTIVE", "SUSPENDED")
            ))
    );
}
```

Nên kiểm tra thêm:

- Tập đầu vào rỗng.
- Tập chỉ chứa một giá trị.
- Giá trị không xuất hiện trong dữ liệu.
- Tập có phần tử null nếu API và domain cho phép.
- Collection có giá trị trùng lặp.

Hành vi với collection rỗng hoặc phần tử null có thể phụ thuộc query engine. Test nên ghi rõ kết quả mong muốn của ứng dụng và xác nhận trên adapter thực tế.

## 10. Phân biệt null, chuỗi rỗng và giá trị không tồn tại

Trong entity Java, field kiểu tham chiếu chưa được gán thường có giá trị `null`. Chuỗi rỗng `""` là một giá trị String có độ dài bằng 0, khác với null.

Với fixture ở trên:

| Trạng thái `nickname` | ID |
|---|---|
| Có giá trị | `c-01`, `c-04` |
| Null | `c-02`, `c-05` |
| Chuỗi rỗng | `c-03` |

Query `IsNull` chỉ nên được dùng để biểu diễn điều kiện null; không đồng nhất nó với chuỗi rỗng hoặc chuỗi chỉ chứa khoảng trắng. Nếu backend lưu document và có khái niệm field bị thiếu riêng với field có giá trị null, semantics “missing” có thể khác. Một entity Java thông thường không nhất thiết giữ được sự phân biệt đó sau mapping.

## 11. Kiểm tra IsNull và IsNotNull

Khai báo repository:

```java
Iterable<Customer> findByNicknameIsNull();

Iterable<Customer> findByNicknameIsNotNull();
```

Kiểm thử:

```java
@Test
void findsCustomersWithNullNickname() {
    assertEquals(
            Set.of("c-02", "c-05"),
            ids(repository.findByNicknameIsNull())
    );
}

@Test
void findsCustomersWithNonNullNicknameIncludingEmptyString() {
    assertEquals(
            Set.of("c-01", "c-03", "c-04"),
            ids(repository.findByNicknameIsNotNull())
    );
}
```

Test thứ hai xác nhận chuỗi rỗng được xem là non-null. Nếu ứng dụng muốn loại cả chuỗi rỗng, cần thêm điều kiện riêng, ví dụ so sánh khác `""` nếu query method/adapter hỗ trợ.

## 12. Kiểm tra tham số null của query method

Spring Data query derivation thường quy định tham số null cho điều kiện equality được diễn giải thành phép kiểm tra null. Ví dụ, `findByNickname(null)` có thể được phân tích như `nickname IS NULL`. Tuy nhiên, cần kiểm chứng hành vi của module KeyValue/adapter và phiên bản đang dùng thay vì dựa vào suy đoán.

Có thể khai báo thêm:

```java
Iterable<Customer> findByNickname(String nickname);
```

Và viết test riêng:

```java
@Test
void nullArgumentForEqualityIsHandledAsExpected() {
    assertEquals(
            Set.of("c-02", "c-05"),
            ids(repository.findByNickname(null))
    );
}
```

Nếu ứng dụng muốn semantics rõ ràng và dễ đọc, `findByNicknameIsNull()` thường diễn đạt ý định tốt hơn việc truyền null vào method equality. Không dùng `findByNicknameNot(null)` như một cách diễn đạt mơ hồ; hãy dùng method null-specific nếu được hỗ trợ.

## 13. Kiểm tra nested property path

Property path cho phép query method đi từ entity gốc đến thuộc tính của object lồng nhau. Với `Customer.address.city`, có thể khai báo:

```java
Iterable<Customer> findByAddress_City(String city);
```

Kiểm thử:

```java
@Test
void findsCustomersByNestedCity() {
    assertEquals(
            Set.of("c-01", "c-03"),
            ids(repository.findByAddress_City("Da Nang"))
    );
}
```

Dấu gạch dưới trong tên method làm rõ ranh giới property: `address` rồi `city`. Cách viết này hữu ích khi parser có thể phân tích tên property theo nhiều cách hoặc khi cần thể hiện nested path tường minh.

Nested property query cần được kiểm thử trên adapter cụ thể. Một query engine có thể phân giải property path qua mapping metadata; adapter khác có thể có giới hạn với object lồng nhau, collection hoặc kiểu tùy chỉnh. Không nên khẳng định hỗ trợ nested path chỉ vì method name biên dịch.

## 14. Kiểm tra parent object null và nested field null

Hai trường hợp sau khác nhau:

- `address == null`: object cha không tồn tại.
- `address != null` nhưng `address.city == null`: object cha tồn tại, field con null.

Fixture có `c-04` với `address == null` và `c-05` với `address.city == null`. Có thể khai báo method:

```java
Iterable<Customer> findByAddressIsNull();

Iterable<Customer> findByAddress_CityIsNull();
```

Kiểm thử parent null:

```java
@Test
void findsCustomersWithNullAddress() {
    assertEquals(Set.of("c-04"), ids(repository.findByAddressIsNull()));
}
```

Kiểm thử nested field null:

```java
@Test
void findsCustomersWithNullNestedCity() {
    // Xác nhận semantics của adapter: city null trong Address tồn tại,
    // và cách xử lý khi Address cha hoàn toàn null.
    Set<String> actual = ids(repository.findByAddress_CityIsNull());

    assertTrue(actual.contains("c-05"));
    // Bổ sung assertion cho c-04 theo semantics đã chọn và xác minh.
}
```

Không nên điền sẵn một kết quả cho `c-04` nếu chưa xác nhận query engine xử lý đường dẫn `address.city` khi `address` null như thế nào. Có adapter coi đường dẫn không thể đọc là không khớp; adapter khác có thể xử lý như giá trị null hoặc phát lỗi. Hãy biến hành vi này thành một contract test có chủ đích.

Nếu domain yêu cầu “city không tồn tại hoặc address không tồn tại” là cùng một nhóm, có thể kiểm tra hai truy vấn riêng và hợp nhất ID ở service, hoặc dùng biểu thức query được adapter hỗ trợ. Nếu cần phân biệt hai trạng thái, phải giữ assertion riêng cho parent và child.

## 15. Kiểm tra nested property bằng Criteria

Khi cần xây query động, có thể dùng `Criteria` và `KeyValueQuery` thay vì tạo nhiều method name. Ví dụ minh họa:

```java
Criteria criteria = Criteria.where("address.city").is("Da Nang");
KeyValueQuery<Criteria> query = new KeyValueQuery<>(criteria);

Iterable<Customer> result =
        keyValueTemplate.find(query, Customer.class);
```

Tên đường dẫn `address.city` phải được query engine hiểu là property lồng nhau. Cú pháp đường dẫn và mức hỗ trợ nested field phụ thuộc phiên bản/module; hãy kiểm tra bằng integration test tương tự query method. Nếu adapter không hỗ trợ nested path, cân nhắc làm phẳng field cần truy vấn hoặc duy trì một projection/index phù hợp.

## 16. Kiểm tra lỗi property path và kiểu tham số

Một method name tham chiếu property không tồn tại có thể khiến repository không khởi tạo được hoặc query method thất bại khi phân tích. Hãy có test khởi động application context để phát hiện lỗi cấu hình sớm.

Ví dụ, entity có `age` nhưng repository khai báo `findByYears(Integer years)` là sai nếu không có property `years`. Tương tự, `findByAgeGreaterThan("18")` không nên được dùng khi `age` là `Integer`.

Nên kiểm tra:

1. Property tồn tại và đúng cách viết.
2. Tham số có kiểu tương thích với property.
3. Số lượng và thứ tự tham số khớp các property trong method name.
4. Nested path đi qua đúng object và field con.
5. Query method được Spring phân tích khi context khởi động.
6. Toán tử có hành vi đúng khi thực thi trên adapter thật.

## 17. So sánh kết quả không phụ thuộc thứ tự

Nếu repository method trả về `Iterable`, không giả định thứ tự phần tử. Với test query operator, nên so sánh tập ID:

```java
private Set<String> ids(Iterable<Customer> customers) {
    Set<String> result = new HashSet<>();
    customers.forEach(customer -> result.add(customer.getId()));
    return result;
}
```

Chỉ kiểm tra thứ tự nếu method nhận `Sort` hoặc API truy vấn có yêu cầu sort rõ ràng. Khi kiểm tra sort, thêm tiêu chí phụ duy nhất như ID để tránh test không ổn định khi nhiều entity có cùng giá trị sort.

## 18. Ma trận test nên có

| Nhóm | Ca kiểm thử | Điều cần xác nhận |
|---|---|---|
| Equality | Giá trị có khớp | Chỉ trả entity có giá trị bằng |
| Equality | Không có giá trị khớp | Trả kết quả rỗng |
| Not | Giá trị khác | Không nhầm với kiểm tra null |
| Numeric | GreaterThan/LessThan | So sánh đúng kiểu và biên |
| Range | Between | Xác định rõ inclusive/exclusive theo semantics |
| Collection | In với nhiều giá trị | Tập kết quả đúng, không phụ thuộc thứ tự |
| Null | IsNull | Chọn field null |
| Null | IsNotNull | Giữ chuỗi rỗng nếu nó là non-null |
| Null argument | Equality method nhận null | Xác nhận cách diễn giải của module/adapter |
| Nested | Parent và child đều có giá trị | Phân giải đúng property path |
| Nested null | Parent null | Không giả định hành vi; xác minh contract |
| Nested null | Parent có, child null | Phân biệt với parent null |
| Mapping | Sai property hoặc sai kiểu | Lỗi được phát hiện ở giai đoạn phù hợp |
| Isolation | Fixture được reset | Không phụ thuộc thứ tự test hoặc dữ liệu test khác |

## 19. Cách tổ chức test theo tầng

Nên tách kiểm thử theo mục tiêu:

- **Unit test service:** dùng mock để xác minh service truyền đúng điều kiện, xử lý kết quả và exception đúng cách.
- **Repository integration test:** khởi tạo Spring Data repository với Map adapter thật để kiểm tra method parsing và query semantics.
- **Adapter contract test:** nếu có custom adapter, chạy cùng bộ kiểm tra toán tử, null, nested path và keyspace trên adapter đó.
- **Application context test:** xác nhận repository interface, property path và cấu hình template có thể khởi tạo.
- **Backend integration test:** nếu chuyển sang remote store, chạy lại các test cần xác minh serialization, null, index và query behavior trên backend thật.

Không dùng mock thay thế cho integration test của query engine. Mock hữu ích cho logic service nhưng không thể chứng minh toán tử hoặc nested property được thực thi đúng.

## 20. Lỗi thường gặp khi kiểm thử query

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Test trả thêm bản ghi cũ | Map dùng chung và fixture không được dọn | Reset keyspace trước mỗi test hoặc tạo adapter riêng |
| Test chỉ đúng khi chạy riêng | Phụ thuộc thứ tự hoặc trạng thái test trước | Làm fixture độc lập, không dùng dữ liệu global |
| `Not` trả kết quả khác mong đợi với null | Giả định null semantics chưa được xác minh | Tách test Not và IsNull/IsNotNull |
| `IsNotNull` bỏ qua chuỗi rỗng theo giả định sai | Nhầm empty string với null | Thêm fixture và assertion riêng |
| Nested query không tìm thấy entity | Property path sai hoặc adapter không hỗ trợ | Kiểm tra tên field, underscore và adapter |
| Nested query phát lỗi khi parent null | Query engine không xử lý đường dẫn null-safe | Test parent null riêng và chọn semantics phù hợp |
| Test phụ thuộc thứ tự Map | So sánh List theo thứ tự không được cam kết | So sánh Set ID hoặc khai báo Sort |
| Method không được phân tích | Keyword/property không hợp lệ | Kiểm tra context startup và API version |
| Mock test pass nhưng query thật sai | Mock không thực thi query engine | Thêm repository integration test |

## 21. Checklist trước khi chấp nhận query method

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Property có tồn tại trong entity? | Mapping và method name khớp |
| Kiểu tham số có đúng? | Không dựa vào chuyển đổi ngầm |
| Toán tử có được hỗ trợ? | Integration test với adapter thật |
| Null có semantics rõ ràng? | Test null, non-null và empty string |
| Nested path có hoạt động? | Test parent/child và đường dẫn tường minh |
| Parent null được xử lý thế nào? | Contract test riêng cho nested null |
| Kết quả có đúng tập ID? | Assertion không phụ thuộc thứ tự |
| Fixture có cô lập? | Reset dữ liệu hoặc adapter mới cho mỗi test |
| Có kiểm tra lúc context khởi động? | Repository method được phân tích thành công |
| Adapter khác có cùng hành vi không? | Chạy contract test trên từng adapter được hỗ trợ |

Kiểm thử toán tử, null và thuộc tính lồng nhau cần chạy trên repository cùng adapter thực tế. Equality, Not, range và In phải được xác minh với dữ liệu có giá trị biên; null phải được tách khỏi chuỗi rỗng và trạng thái field thiếu; nested path phải kiểm tra riêng trường hợp parent null và child null. Khi so sánh kết quả, dùng tập ID trừ khi thứ tự được khai báo rõ. Những contract test này giúp phát hiện khác biệt giữa query derivation, mapping metadata và cách adapter thực thi trước khi truy vấn được dùng trong nghiệp vụ.
