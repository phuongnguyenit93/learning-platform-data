# Context cache và những thay đổi làm mất khả năng tái sử dụng

## 1. Vì sao cùng dùng Spring Boot nhưng test có thể chậm rất khác nhau?

Một ứng dụng Spring có thể khởi tạo nhiều thành phần khi tạo `ApplicationContext`: cấu hình datasource, JPA, transaction manager, MVC infrastructure, security filters, message listeners, scheduler, các HTTP client và migration. Khi một integration test chỉ chạy vài câu lệnh SQL hoặc gửi một HTTP request, **chi phí dựng Spring context** đôi khi lớn hơn thời gian thực hiện toàn bộ assertion.

Giả sử một dự án có 80 lớp kiểm thử API → service → PostgreSQL. Nếu mỗi lớp phải dựng context riêng, tổng thời gian có thể bị chi phối bởi Spring startup, migration và kết nối container thay vì logic cần xác minh. Spring TestContext Framework giải quyết tình huống này bằng **cache `ApplicationContext` đã tải**, để các lớp test có cấu hình tương thích có thể tái sử dụng context.

Tuy nhiên, “cùng dùng `@SpringBootTest`” **không đồng nghĩa** “chắc chắn dùng chung context”. Chỉ một `@ActiveProfiles` khác, một tập mock beans riêng, một property ghi đè, một cấu hình slice khác hoặc một `@DirtiesContext` cũng có thể khiến cache miss hoặc buộc context bị đóng.

Bài thuộc chương **Spring TestContext** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module tập trung vào thiết kế integration test cho tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài, bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để duy trì một bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vòng đời tạo, lưu, lấy lại, loại bỏ và đóng Spring test `ApplicationContext`.
2. Giải thích các nhóm thông tin tham gia vào **cache key** của Spring TestContext.
3. Nhận diện thay đổi khiến hai lớp test không thể chia sẻ context, dù nhìn bề ngoài rất giống nhau.
4. Phân biệt context cache với **Testcontainers lifecycle**, **dữ liệu test** và **transaction rollback**.
5. Sử dụng `@DirtiesContext` đúng mục đích, không thay thế cho fixture cleanup.
6. Tổ chức JUnit + Spring Boot + PostgreSQL Testcontainers để nhiều test class có cơ hội reuse context an toàn.
7. Đo cache hit/miss, tìm nguyên nhân startup chậm hoặc datasource trỏ tới container đã dừng trong CI.

## 2. Spring TestContext cache hoạt động như thế nào?

### 2.1. Context khác với test instance

JUnit Jupiter có thể tạo một đối tượng test class mới cho từng phương thức (chế độ mặc định `PER_METHOD`), nhưng việc đó **không bắt buộc** Spring tạo `ApplicationContext` mới. Spring TestContext giữ một cache dùng chung cho những test chạy trong phạm vi JVM/classloader có thể truy cập cùng static cache.

~~~mermaid
flowchart TD
    A[JUnit test class bắt đầu] --> B[TestContextManager tạo merged context configuration]
    B --> C[Tính cache key]
    C --> D{Có ApplicationContext hợp lệ trong cache?}
    D -- Có --> H[Cache hit: reuse context]
    D -- Không --> M[Cache miss: load ApplicationContext]
    M --> P[Đưa context vào cache]
    P --> T[Inject beans và thực thi test]
    H --> T
    T --> E{Context bị đánh dấu dirty hoặc eviction?}
    E -- Có --> X[Đóng / loại context khỏi cache]
    E -- Không --> K[Giữ để lớp test khác có thể dùng]
~~~

*Test instance*, *test transaction*, *fixture* và *ApplicationContext* là những thực thể khác nhau:

| Thành phần | Ví dụ | Vòng đời điển hình |
| --- | --- | --- |
| JUnit test instance | `new CreateOrderIT()` | Mỗi test method theo mặc định của JUnit Jupiter |
| Spring `ApplicationContext` | Bean graph, `DataSource`, `MockMvc` | Được cache và có thể dùng qua nhiều method/class |
| Test-managed transaction | Transaction do Spring TestContext tạo cho test `@Transactional` | Theo test method, thường rollback cuối test |
| Test data | Order, outbox record, event ID | Theo scenario, phải cô lập/cleanup rõ |
| Testcontainer | PostgreSQL/Kafka process | Theo method/class/context/JVM tùy thiết kế |
| HTTP mock mapping | WireMock stub, request journal | Theo setup/teardown cụ thể, không tự reset vì cache |

**Hệ quả:** context được tái sử dụng không tự xóa order trong PostgreSQL, không reset Kafka offset và không phục hồi những singleton bean bị test sửa state.

### 2.2. Phạm vi của cache

Cache Spring TestContext là **static cache trong process thử nghiệm**, không phải cache toàn hệ thống:

- Hai lớp trong cùng test JVM và có cache key tương thích có thể dùng chung `ApplicationContext`.
- Hai lệnh Maven/Gradle chạy ở các JVM khác nhau không chia sẻ Java static cache.
- Với forked test JVM hoặc CI jobs khác nhau, mỗi process có cache riêng.
- Nếu tool hoặc cấu hình chạy từng lớp trong một process mới, tỷ lệ reuse có thể rất thấp.
- Chia sẻ container bên ngoài giữa các process **không** đồng nghĩa Spring ApplicationContext được chia sẻ.

Vì vậy, khi nhìn thời gian CI phải biết suite đang chạy trong bao nhiêu test JVM, task, fork và job.

## 3. Cache key của Spring được tạo từ những gì?

Spring không đơn giản gắn context với tên lớp test. Nó tính key từ **merged context configuration**, gồm các thông tin cấu hình được Spring TestContext ghi nhận.

Các nhóm thành phần quan trọng bao gồm:

| Thành phần trong key | Nguồn cấu hình tiêu biểu | Khi thay đổi |
| --- | --- | --- |
| `locations` | Các vị trí XML/groovy resource trong `@ContextConfiguration` | Có thể tạo key khác |
| `classes` | Classes của `@ContextConfiguration`, `@SpringBootTest(classes=...)` | Có thể tạo key khác |
| `contextInitializerClasses` | `@ContextConfiguration(initializers=...)` | Có thể tạo key khác |
| `contextCustomizers` | Context customizers, ví dụ từ Spring Boot test support, mock/spy overrides, `@DynamicPropertySource` | Có thể tạo key khác |
| `contextLoader` | `@ContextConfiguration(loader=...)` | Có thể tạo key khác |
| `parent` | Context hierarchy/parent | Có thể tạo key khác |
| `activeProfiles` | `@ActiveProfiles` | Có thể tạo key khác |
| `propertySourceDescriptors` | Các test property sources được khai báo | Có thể tạo key khác |
| `propertySourceProperties` | Inline properties từ test annotations | Có thể tạo key khác |
| `resourceBasePath` | `@WebAppConfiguration` | Có thể tạo key khác |

Các tên trên thể hiện nhóm thông tin trong cơ chế cache của Spring TestContext. Chi tiết implementation có thể phụ thuộc phiên bản Spring Framework/Spring Boot, nhưng nguyên tắc không đổi: **cấu hình được nhận diện khác nhau thì không được tùy tiện dùng chung context**.

### 3.1. Ví dụ hai lớp có thể chia sẻ context

~~~java
@SpringBootTest
@ActiveProfiles("it")
class CreateOrderIT {
    @Test
    void createsOrder() { /* ... */ }
}

@SpringBootTest
@ActiveProfiles("it")
class FindOrderIT {
    @Test
    void findsOrder() { /* ... */ }
}
~~~

Nếu các test cùng được tìm thấy trong một JVM, không có cấu hình khác ở hierarchy/annotation/customizer, context không bị dirty và chưa bị evict, chúng **có cơ hội** cùng sử dụng một Spring context.

Không thể kết luận hit chắc chắn chỉ từ bốn annotation hiển thị ở đây: package scan, bootstrap configuration, customizers, context hierarchy và tác động của lớp cha cũng cần xem xét.

### 3.2. Hai lớp có thể tạo hai key khác nhau

~~~java
@SpringBootTest(properties = "app.feature.payment-mode=stub")
@ActiveProfiles("it")
class PaymentStubIT {
    @Test
    void usesStubMode() { /* ... */ }
}

@SpringBootTest(properties = "app.feature.payment-mode=live")
@ActiveProfiles("it")
class PaymentLiveIT {
    @Test
    void usesLiveMode() { /* ... */ }
}
~~~

Hai giá trị property inline khác nhau, vì thế Spring không nên reuse một context được cấu hình cho stub mode để dùng cho live mode.

Việc tách này **là đúng** khi scenario cần những bean/config khác nhau. Mục tiêu tối ưu không phải ép mọi test thành cùng một key, mà là **tránh phân mảnh không cần thiết**.

## 4. Những thay đổi làm cache miss hoặc mất khả năng reuse

### 4.1. Khác active profile

~~~java
@ActiveProfiles("it")
@SpringBootTest
class OrderRepositoryIT { /* ... */ }

@ActiveProfiles({"it", "kafka"})
@SpringBootTest
class PaymentConsumerIT { /* ... */ }
~~~

Tập active profiles khác nhau làm key khác. Điều đó hợp lý nếu các profile thật sự thay đổi beans hoặc cấu hình cần test. Nhưng nếu mỗi lớp tùy ý đặt profile theo tên lớp, suite có thể tạo quá nhiều context giống nhau về chức năng.

**Gợi ý:** chuẩn hóa vài profile test có ý nghĩa, ví dụ `it`, `it-messaging`. Không cần tạo `it-order-test-1` cho mỗi class.

### 4.2. Khác inline test properties

~~~java
@SpringBootTest(properties = "app.shipping.retry-count=1")
class ShippingRetryOnceIT { /* ... */ }

@SpringBootTest(properties = "app.shipping.retry-count=3")
class ShippingRetryThreeTimesIT { /* ... */ }
~~~

Properties được khai báo inline tham gia merged configuration. Kết quả là hai lớp có thể dùng context riêng dù chỉ thay một giá trị.

Khi mục tiêu chỉ là kiểm tra logic retry thuần, cân nhắc test hẹp không cần full Spring context. Khi property làm thay đổi cách bean được khởi tạo, context riêng lại là điều cần thiết để kết quả có ý nghĩa.

### 4.3. `@TestPropertySource` không thống nhất

~~~java
@TestPropertySource(properties = "app.test.clock-mode=fixed")
@SpringBootTest
class FixedClockIT { /* ... */ }

@TestPropertySource(properties = "app.test.clock-mode=system")
@SpringBootTest
class SystemClockIT { /* ... */ }
~~~

Hai lớp có khai báo properties khác. Với `@TestPropertySource(locations=...)`, resource location/descriptors được xét trong key.

**Không nên** thêm một property vô hại chỉ để in tên lớp vào Spring context; nếu log cần correlation, ghi tại test hoặc logger thay vì tạo một context mới vì metadata quan sát.

### 4.4. Thay mock/spy bean trong context

Spring test bean override annotations như `@MockitoBean`, `@MockitoSpyBean` (Spring Framework 6.2+), hoặc `@MockBean`/`@SpyBean` ở những phiên bản Spring Boot cũ, có thể làm khác `contextCustomizers`.

Ví dụ hai lớp:

~~~java
@SpringBootTest
class OrderWithShippingMockIT {
    @MockitoBean
    ShippingClient shippingClient;
}

@SpringBootTest
class OrderWithPaymentMockIT {
    @MockitoBean
    PaymentGateway paymentGateway;
}
~~~

Chúng có các bean overrides khác nhau, nên context key có thể khác nhau. Thậm chí khi cùng một bean type được override, các chi tiết như bean name/qualifier hoặc annotation metadata có thể ảnh hưởng cách customizer được tạo. Vì vậy chuẩn hóa mock configuration là bước cần kiểm tra bằng log thực tế.

**Lưu ý phiên bản:** `@MockitoBean` thuộc Spring Framework 6.2+, phổ biến với Spring Boot 3.4+. Với dự án phiên bản cũ hơn cần dùng annotation/cách mock tương thích; không sao chép một annotation không có trong classpath.

**Cảnh báo về chất lượng test:** tối ưu cache bằng cách mock thêm mọi dependency chưa chắc tốt. Nếu bài test phải kiểm tra giao tiếp thật với PostgreSQL/Kafka, đừng thay repository/broker bằng mock chỉ để khởi động nhanh.

### 4.5. Các test slice khác nhau

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerMvcTest { /* ... */ }

@DataJpaTest
class OrderRepositoryJpaTest { /* ... */ }

@SpringBootTest
class CreateOrderIT { /* ... */ }
~~~

Ba kiểu test này tải những tập bean/config khác nhau. Không thể coi chúng là một context:

- `@WebMvcTest` tập trung vào MVC slice: routing, validation, serialization, MVC filters/config tùy thiết lập.
- `@DataJpaTest` tập trung vào JPA/repository slice; nếu cấu hình dùng PostgreSQL thật thì vẫn cần Testcontainers/hạ tầng.
- `@SpringBootTest` nạp cấu hình ứng dụng rộng hơn.

Việc có ba context khác nhau **không phải lỗi kiến trúc**. Lỗi là bắt tất cả bài test dùng `@SpringBootTest` khi chỉ cần một slice hẹp, rồi cố tối ưu bằng cách tăng cache size.

### 4.6. Test configuration/import khác nhau

~~~java
@SpringBootTest
@Import(TestShippingConfig.class)
class ShippingIT { /* ... */ }

@SpringBootTest
@Import(TestPaymentConfig.class)
class PaymentIT { /* ... */ }
~~~

Việc thêm test configuration có thể thay đổi bean graph và context customization. Tương tự, `@ContextConfiguration(classes=...)` khác nhau làm key khác.

Nếu nhiều lớp thật sự cần cùng nhóm dependency, có thể dùng một test configuration hoặc composed annotation chung. Nhưng không tạo một cấu hình khổng lồ gồm Kafka, Redis, WireMock và tất cả mock chỉ để hai test có cùng key.

### 4.7. `@DynamicPropertySource` và các thuộc tính runtime

`@DynamicPropertySource` thường dùng để cấp JDBC URL, credentials, Kafka bootstrap servers hoặc mapped port từ Testcontainers cho Spring.

~~~java
@DynamicPropertySource
static void registerProps(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
}
~~~

Cần phân biệt hai điều:

1. **Method đăng ký dynamic properties** có thể được phản ánh trong context customizer/cache key.
2. **Giá trị runtime được supplier trả về** (ví dụ host port được ánh xạ động) không nhất thiết được dùng để phân biệt từng instance container trong key.

Vì thế, **cùng một method dynamic property được kế thừa từ base class** không có nghĩa mỗi lớp con với container khác nhau sẽ tự có context riêng. Ngược lại, nếu tạo method dynamic property riêng cho từng lớp, chúng có thể tạo context customizer khác nhau và làm giảm reuse.

Không dựa vào suy đoán: quan sát context cache và vòng đời container thật trong một suite chạy nhiều lớp.

### 4.8. Context bị chủ động đánh dấu dirty

Annotation `@DirtiesContext` yêu cầu Spring loại bỏ/đóng context tương ứng khỏi cache trước hoặc sau test theo mode chỉ định.

Ví dụ:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class ReconfigureGlobalBeanIT { /* ... */ }
~~~

Sau lớp này, context bị đóng và một lớp sau cần cùng key phải load lại. Điều này chính xác nếu test đã làm thay đổi trạng thái Spring context mà các test khác không thể dùng an toàn. Nhưng nếu chỉ thêm `@DirtiesContext` để xóa dữ liệu PostgreSQL thì sẽ trả giá startup không cần thiết và **dữ liệu DB dùng chung vẫn có thể còn nguyên**.

### 4.9. Thay đổi do eviction hoặc process fork

Dù hai lớp có cùng key, chúng vẫn có thể không reuse nếu:

- Context đã bị loại do giới hạn kích thước cache (LRU eviction).
- Lớp khác làm dirty context đó.
- Test được chạy ở JVM/classloader khác.
- JVM đã kết thúc giữa hai lần chạy.
- ApplicationContext trước đó không thể khởi tạo thành công.

Do đó, **cache miss không phải lúc nào cũng do annotation của chính lớp test gây ra**.

## 5. Bảng quyết định: thay đổi nào ảnh hưởng đến reuse?

| Thay đổi trong bộ test | Nguy cơ với context cache | Giải thích / hướng kiểm tra |
| --- | --- | --- |
| Thêm một method `@Test` vào cùng lớp | Thường không đổi key | Test method không tự định nghĩa context configuration |
| Hai lớp có cùng `@SpringBootTest` và config đầy đủ tương đương | Có thể reuse | Cùng JVM, không dirty/eviction và key phải thật sự tương đương |
| Đổi `@ActiveProfiles` | Tạo key khác | Profile là một thành phần cache key |
| Thêm property vào `@SpringBootTest(properties=...)` | Tạo key khác | Inline property được xét trong key |
| Thay `@TestPropertySource` | Tạo key khác | Resource/inline properties là thành phần key |
| Thêm `@MockitoBean` khác | Có thể tạo key khác | Bean override đi vào context customizers |
| Chuyển `@WebMvcTest` sang `@SpringBootTest` | Context khác | Slice và full application có bean graph khác |
| `@Import` thêm test config | Có thể tạo context khác | Khác classes/customizers được nhận diện |
| Hai lớp khai báo dynamic-property method khác nhau | Có thể tạo key khác | Method/customizer metadata khác |
| Runtime port của container đổi, method đăng ký vẫn giống | Không bảo đảm key đổi | Supplier value không phải cơ chế cache partition an toàn |
| Gắn `@DirtiesContext` | Chủ động mất context cũ | Xóa/đóng context theo mode |
| Test sửa dữ liệu bảng `orders` | Không tự tạo key mới | Database state và context cache là hai vấn đề khác nhau |
| Tăng số method có fixture riêng | Không nhất thiết đổi key | Cần đảm bảo cleanup và test independence |
| `maxParallelForks` tạo nhiều test JVM | Mất reuse xuyên process | Mỗi process có static cache riêng |

Một nguyên tắc hữu ích: **mỗi biến thể context phải có lý do kiểm thử thực sự**, không phải hệ quả vô tình của test setup sao chép và chỉnh sửa tùy ý.

## 6. `@DirtiesContext`: công cụ đúng nhưng dễ bị lạm dụng

### 6.1. Khi nào dùng?

`@DirtiesContext` hữu ích khi test **làm thay đổi trạng thái của chính Spring context** theo cách không thể khôi phục đáng tin:

- Thay đổi bean definitions hoặc cấu hình nội bộ còn hiệu lực sau test.
- Chủ động làm thay đổi state context được chia sẻ khiến test khác không thể reuse an toàn.
- Tác động lên cache/singleton cụ thể mà không thể reset an toàn theo test.
- Thử một cơ chế lifecycle làm context hiện tại không còn hợp lệ.

Các mode phổ biến gồm `BEFORE_CLASS`, `AFTER_CLASS` và những mode cho từng test method. Chọn mode dựa trên thời điểm context không thể sử dụng, không gắn theo thói quen.

### 6.2. Dữ liệu nghiệp vụ không phải context

Ví dụ sai về mục tiêu:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class CreateOrderIT {
    @Test
    void createsOrder() {
        // INSERT vào PostgreSQL dùng chung.
    }
}
~~~

Khi lớp kết thúc, Spring đóng context, nhưng nếu PostgreSQL container vẫn chạy và giữ dữ liệu thì order đã insert không tự biến mất.

Nên lựa chọn:

- Test-managed rollback **khi phù hợp với thread/transaction và mục tiêu**.
- ID duy nhất cho mỗi scenario và cleanup theo ID.
- Schema/database/container riêng nếu test chủ động thay cấu trúc hoặc không thể cô lập bằng khóa.
- Reset có kiểm soát đối với mock/stub hoặc singleton mutable state, thay vì đóng toàn bộ context nếu không cần.

### 6.3. Chi phí của `@DirtiesContext`

Nếu một context phải load trong 8 giây và bị đánh dấu dirty sau mỗi phương thức của lớp có 20 test, chi phí start có thể bị lặp tới nhiều lần. Đây là ví dụ minh họa; thời gian thực tế phải đo.

Không nên bỏ annotation nếu test thực sự làm context không còn hợp lệ. Hãy cân nhắc **chuyển state gây dirty ra khỏi singleton/context**, thiết kế test fixture độc lập hoặc dùng một lớp/config riêng để giới hạn phạm vi.

## 7. Cạm bẫy: Spring cache context nhưng Testcontainers đã dừng

### 7.1. Hai lifecycle không mặc nhiên đồng bộ

Spring TestContext có thể giữ một `ApplicationContext` trong cache qua nhiều lớp. Trong khi đó, Testcontainers JUnit Jupiter extension quản lý:

- Instance field `@Container`: container theo từng test method.
- Static field `@Container`: container theo lớp test.

Giả sử hai lớp có context configuration đủ tương thích để Spring reuse, nhưng mỗi lớp có PostgreSQL static `@Container` riêng:

~~~java
@Testcontainers
@SpringBootTest
class FirstOrderIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", postgres::getJdbcUrl);
        r.add("spring.datasource.username", postgres::getUsername);
        r.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

Khi lớp kết thúc, JUnit extension dừng container của nó. Nếu lớp tiếp theo **tái sử dụng được** Spring context chứa `DataSource` trỏ vào container cũ, lần query sau có thể gặp lỗi kết nối. Điều này đặc biệt dễ xuất hiện với test base class dùng chung `@DynamicPropertySource` hoặc những cấu hình có cùng cache key trong khi dependency thay đổi vòng đời.

~~~mermaid
sequenceDiagram
    participant A as Test class A
    participant J as JUnit/Testcontainers
    participant C as Spring context cache
    participant DB as PostgreSQL container
    participant B as Test class B

    J->>DB: Start container cho A
    A->>C: Load context và cache DataSource
    C->>DB: JDBC connection
    A-->>J: Hoàn thành các tests
    J->>DB: Stop container sau lớp A
    B->>C: Cache hit, lấy context cũ
    B->>DB: Query theo DataSource cũ
    DB--xB: Connection refused / stale port
~~~

**Điều cần nhớ:** context cache không tự hiểu rằng Docker container đã bị dừng. Đồng thời, `@DynamicPropertySource` không tự biến mỗi mapped port mới thành cache key riêng.

### 7.2. Các chiến lược sửa đúng bản chất

| Cách làm | Khi nên dùng | Đánh đổi |
| --- | --- | --- |
| Container dùng chung trong một test JVM, start một lần và sống đủ lâu | Nhiều lớp có context tương đương, cùng dependency set | Phải cô lập dữ liệu, đảm bảo cleanup |
| Container là Spring test-managed bean, ví dụ `@ServiceConnection` | Dự án Spring Boot có hỗ trợ và muốn lifecycle theo context | Cần dependency/config tương thích |
| Giữ container theo lớp nhưng không reuse context cũ | Test phá schema hoặc cần process mới mỗi lớp | Reload context nhiều hơn, chậm hơn |
| `@DirtiesContext` có chủ đích ở boundary phù hợp | Context thực sự không còn hợp lệ sau class | Cache misses tăng, cần hiểu thứ tự và teardown |
| Thống nhất test configuration và vòng đời container | Suite lớn có nhiều lớp cùng ranh giới | Cần thiết kế test infrastructure rõ, không gom mọi dependency |

Không “sửa” stale JDBC URL bằng `Thread.sleep` hay chỉ tăng timeout. Khi endpoint đã dừng, lỗi nằm ở **vòng đời resource**, không phải tốc độ startup.

## 8. Ví dụ tổ chức nhiều lớp dùng chung PostgreSQL và Spring context

### 8.1. Mục tiêu và giả định

Giả sử ứng dụng đặt hàng có API `POST /api/orders`, service ghi `orders` và `outbox_events` trong cùng transaction, PostgreSQL schema được tạo bằng migration khi Spring Boot khởi động.

Ta muốn:

- Một PostgreSQL Testcontainer **sống trong toàn bộ test JVM**.
- Các lớp integration test cùng sử dụng Spring configuration có thể reuse context.
- Mỗi test tạo ID riêng; không dựa vào dữ liệu test khác.
- Không dùng một `static @Container` bị JUnit extension dừng sau mỗi lớp.
- Không gọi Kafka/Redis nếu các test chỉ kiểm tra persistence.

Đây là mẫu tích hợp cần điều chỉnh imports, dependencies và schema cho dự án thực.

### 8.2. Base class cung cấp hạ tầng ổn định

~~~java
package com.example.shop.testinfra;

import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
public abstract class SharedPostgresIntegrationTest {

    // Một instance cho mỗi JVM/class loader nạp base class này.
    protected static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        POSTGRES.start();
    }

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }
}
~~~

Ở mẫu này container được start thủ công, **không** gắn `@Container` để JUnit extension stop sau một class. Container cần được quản lý/thu dọn theo policy của toàn JVM; Testcontainers resource reaper thường dọn tài nguyên khi JVM kết thúc nếu được bật và hoạt động, nhưng CI cũng cần xử lý trường hợp process bị kill hoặc container runtime có cấu hình đặc biệt.

Các lớp test sử dụng cùng cấu hình kế thừa. Không nên gọi `POSTGRES.stop()` trong `@AfterAll` của một subclass khi lớp khác còn sử dụng.

### 8.3. Class thứ nhất: tạo order

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.shop.testinfra.SharedPostgresIntegrationTest;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

class CreateOrderIT extends SharedPostgresIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "clientOrderId": "%s",
                      "sku": "BOOK-001",
                      "quantity": 1
                    }
                    """.formatted(clientOrderId)))
            .andExpect(status().isCreated());

        Integer orders = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class, clientOrderId);

        Integer events = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
~~~

### 8.4. Class thứ hai: truy vấn order

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testinfra.SharedPostgresIntegrationTest;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

class FindOrderIT extends SharedPostgresIntegrationTest {

    @Autowired JdbcTemplate jdbc;

    @Test
    void readsFixtureCreatedByThisTest() {
        String clientOrderId = UUID.randomUUID().toString();

        jdbc.update(
                """
                INSERT INTO orders(client_order_id, status)
                VALUES (?, 'PENDING')
                """,
                clientOrderId);

        String status = jdbc.queryForObject(
                """
                SELECT status FROM orders
                WHERE client_order_id = ?
                """,
                String.class, clientOrderId);

        assertThat(status).isEqualTo("PENDING");
    }
}
~~~

**Giả định của cả hai ví dụ:** ứng dụng có schema, migrations, controller, datasource và authentication config phù hợp. Lệnh insert trong `FindOrderIT` chỉ là fixture rút gọn; schema thật có thể yêu cầu nhiều cột/foreign keys hơn. Trường hợp kiểm tra API đọc order, nên dùng HTTP GET hoặc service công khai làm điểm bắt đầu chứ không chỉ SQL.

Hai class không phụ thuộc vào thứ tự. `FindOrderIT` tạo state của chính nó, **không** trông chờ `CreateOrderIT` đã tạo order nào trước đó.

### 8.5. Những điều mẫu này không tự bảo đảm

- Spring context chỉ được reuse nếu **toàn bộ merged context key** tương thích; base class và cùng profile tạo điều kiện, không ép Spring reuse.
- Cache là theo JVM. Maven/Gradle tạo nhiều test worker JVM sẽ có nhiều PostgreSQL singleton.
- Dữ liệu không tự sạch khi context reuse. Cần cleanup theo ID, schema riêng hoặc sử dụng transaction đúng mục tiêu.
- Nếu các lớp chạy song song, cleanup toàn bảng/tenant hoặc fixture static mutable vẫn có thể gây flakiness.
- Nếu test cần Kafka/HTTP provider thật, phải thêm hạ tầng cho chính ranh giới đó; không thay bằng giả định có từ PostgreSQL.
- Việc đổi `@SpringBootTest(properties=...)` hoặc thêm mock riêng cho một subclass có thể làm class đó có context khác.

### 8.6. Tùy chọn để Spring quản lý container theo context

Với Spring Boot có Testcontainers service-connection support (ví dụ Spring Boot 3.1+ với dependencies phù hợp), có thể dùng:

~~~java
@TestConfiguration(proxyBeanMethods = false)
class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Các lớp cần config này có thể dùng `@Import(PostgresITConfig.class)`. Spring Boot quản lý container bean cùng vòng đời `ApplicationContext` và cung cấp connection details cho auto-configurations được hỗ trợ. Cần import các annotation/kiểu từ Spring Boot, Spring Framework và Testcontainers tương ứng với version dự án.

Điểm mạnh là vòng đời container và context được gắn với nhau hơn so với một `static @Container` tự dừng sau class. Điểm đánh đổi: nếu test config giữa các lớp khác nhau làm context cache miss thì có thể xuất hiện nhiều container bean. **Không dùng JUnit extension và Spring bean lifecycle để cùng tranh quyền stop một instance** nếu chưa hiểu rõ cách hoạt động.

## 9. `@DynamicPropertySource` qua base class: một bẫy khó thấy

Một base test cung cấp cùng method dynamic property cho nhiều subclass:

~~~java
abstract class DatabaseBaseIT {

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                () -> currentDatabaseUrl());
    }
}
~~~

Nếu `currentDatabaseUrl()` trả một URL khác tùy subclass hoặc một container mới từng lớp, Spring có thể reuse context đã được tạo từ lần trước vì **phần mô tả dynamic-property method của key không phản ánh toàn bộ mọi giá trị supplier sẽ trả ở thời điểm tương lai**.

Ví dụ xấu:

~~~text
Class A: dynamic-property method = DatabaseBaseIT.databaseProperties
         → container A, URL A
         → context cache chứa DataSource A

Class B: vẫn kế thừa cùng dynamic-property method
         → container B, URL B
         → cache hit có thể trả context chứa DataSource A
         → container A đã stop → connection refused
~~~

Nếu dynamic properties thật sự khác giữa subclass, một hướng được Spring TestContext cho phép là đánh dấu context dirty ở boundary phù hợp để các subclass không reuse state cũ. Tuy nhiên, việc làm đó tăng startup và phải xác nhận cơ chế đóng context không làm dừng tài nguyên đang được test khác dùng.

Thông thường có ba lựa chọn sạch hơn:

1. Dùng **một container chung sống đủ lâu** với cùng datasource properties cho các lớp cần reuse.
2. Dùng **Spring-managed container** có lifecycle gắn với application context.
3. Dùng **context riêng có chủ đích** cho các scenario thực sự cần database/port/profile khác, rồi trả chi phí load tương ứng.

Không cố “đánh lừa” cache bằng property ngẫu nhiên; hãy mô hình hóa đúng các khác biệt về hạ tầng.

## 10. Context cache không thay thế fixture và transaction isolation

### 10.1. Một context chia sẻ, nhiều scenario độc lập

Ví dụ hai bài test cùng dùng `JdbcTemplate` và PostgreSQL:

~~~java
String idA = UUID.randomUUID().toString();
String idB = UUID.randomUUID().toString();
~~~

Cả hai có thể dùng cùng Spring context và datasource, nhưng khi assert phải query theo ID của chính test:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Tránh `SELECT COUNT(*) FROM orders` làm bằng chứng API vừa tạo record, vì dữ liệu có thể thuộc test khác.

### 10.2. Rollback test có phạm vi cụ thể

Spring TestContext có thể tạo test-managed transaction cho phương thức `@Transactional` và rollback sau test. Điều này hữu ích với một số repository slice tests; nó **không** có nghĩa:

- Dữ liệu do HTTP server ở thread khác commit sẽ tự rollback theo transaction test.
- Dữ liệu Kafka consumer ghi ở background thread sẽ bị rollback khi JUnit method kết thúc.
- Redis cache, Kafka offset hoặc HTTP stub mappings sẽ tự trở về trạng thái cũ.
- Một bài test nhìn thấy dữ liệu trong cùng transaction đã chứng minh ứng dụng commit thành công.

Muốn kiểm tra transaction commit hoặc outbox atomicity, cần hiểu ranh giới transaction, quan sát trạng thái sau khi operation hoàn tất và có cleanup phù hợp.

### 10.3. Cleanup cần gắn với quyền sở hữu

| State | Đề xuất isolation | Không nên làm |
| --- | --- | --- |
| PostgreSQL order/outbox rows | UUID/correlation riêng, xóa theo ID khi an toàn | `TRUNCATE` bảng dùng chung trong khi test song song |
| Kafka messages | Event ID/key riêng, topic/group isolation nếu cần | Đọc “message đầu tiên” bất kể nguồn |
| Redis keys | Prefix riêng/TTL, cleanup theo owner | `FLUSHALL` trên Redis dùng chung |
| WireMock mappings | Stub riêng theo test/class, reset khi không còn test khác | `resetAll` khi test khác đang gọi |
| Mutable singleton beans | Reset state đúng method hoặc tách context có chủ đích | Dùng `@DirtiesContext` để che một thiết kế state khó kiểm soát |
| Migrations/schema | Reference state đã version, môi trường riêng khi thay cấu trúc | Một test drop schema đang được lớp khác dùng |

### 10.4. Khi nào dùng `@Sql`?

`@Sql` có thể giúp setup/cleanup database fixture bằng script hoặc statements. Nhưng phải hiểu transaction semantics của `@SqlConfig` và test-managed transaction. Nếu tạo fixture cho consumer chạy ở thread/transaction khác, dữ liệu phải được **commit trước khi consumer cần đọc**. Một script chạy trong transaction test chưa commit có thể khiến listener không nhìn thấy row.

Bởi vậy, không dùng `@Sql` và `@Transactional` như “bùa đảm bảo sạch dữ liệu”; xác định transaction boundary, ownership và điều kiện chờ từng scenario.

## 11. Đo và chẩn đoán cache hit/miss

### 11.1. Bật thống kê cache của Spring

Spring TestContext hỗ trợ log thống kê cache ở logger:

~~~properties
logging.level.org.springframework.test.context.cache=DEBUG
~~~

Hoặc khai báo tương đương trong cơ chế logging của test. Tùy test runner và thời điểm bootstrap, có thể cần cấu hình logger ở backend/test logging để bảo đảm log của Spring TestContext được bật đủ sớm.

Khi DEBUG hoạt động, log có thể xuất hiện các thông tin như:

~~~text
Spring test ApplicationContext cache statistics:
[DefaultContextCache@... size = ...,
 maxSize = ...,
 parentContextCount = ...,
 hitCount = ...,
 missCount = ...,
 failureCount = ...]
~~~

Đây là **minh họa định dạng**, không phải dữ liệu kết quả của dự án. Quan sát **hitCount**, **missCount**, **size/maxSize** và việc context load/close theo thứ tự class, thay vì chỉ so runtime.

### 11.2. Giới hạn cache và eviction

Spring TestContext dùng cache với chiến lược loại bỏ theo mức sử dụng gần đây (LRU). Giới hạn mặc định thường là **32 contexts**, có thể cấu hình qua property `spring.test.context.cache.maxSize`, ví dụ ở JVM system properties:

~~~bash
mvn test -Dspring.test.context.cache.maxSize=64
~~~

Trong CI với Spring Boot + nhiều integration classes, có thể cân nhắc giá trị này nếu log chứng minh cache bị evict thường xuyên và bộ nhớ runner đủ. **Không mặc định tăng lên rất lớn**: mỗi context có thể giữ connection pools, caches, executor threads hoặc Testcontainers-managed beans, nên tăng cache size cũng tăng nhu cầu bộ nhớ/tài nguyên.

Tối ưu thường bắt đầu bằng cách giảm số **biến thể context không cần thiết**, rồi mới xem xét giới hạn cache.

### 11.3. Cách điều tra một suite chậm

1. Ghi nhận số lớp, số test, số JVM forks và thời gian chạy.
2. Bật logging `org.springframework.test.context.cache` ở DEBUG trong môi trường chẩn đoán.
3. Xem hit/miss tăng thế nào theo các nhóm lớp test.
4. Liệt kê annotation/config khác biệt giữa nhóm có khả năng dùng chung context.
5. Kiểm tra active profiles, test properties, mock/spy overrides, `@Import`, `@DynamicPropertySource` và `@DirtiesContext`.
6. Kiểm tra context có bị eviction do quá nhiều key hoặc `maxSize` nhỏ.
7. Kiểm tra container lifecycle có khớp với context cache không.
8. Chỉ thay đổi cấu hình sau khi biết khác biệt nào thực sự cần cho mục tiêu kiểm thử.
9. Đo lại thời gian, số lần context load, cache hits/misses và flakiness trên CI.

### 11.4. Cách chẩn đoán lỗi “chạy riêng xanh, chạy cả suite đỏ”

Đây có thể là lỗi thứ tự/state, nhưng cũng có thể là lifecycle mismatch:

~~~text
Chạy CreateOrderIT riêng:
  container được start → context load → test PASS

Chạy CreateOrderIT + FindOrderIT:
  lớp đầu chạy xong → container stop
  context vẫn được Spring cache
  lớp sau có thể reuse context với JDBC URL cũ
  test FAIL: connection refused
~~~

Hãy ghi log endpoint/mapped port của Testcontainers (ẩn credentials), kiểm tra context cache hit và thời điểm container bị dừng. Không tăng `Thread.sleep` để chữa kết nối tới container đã stop.

## 12. Thiết kế nhóm test để reuse mà không đánh mất coverage

### 12.1. Nhóm theo ranh giới và dependency set

| Nhóm | Spring context | Hạ tầng | Ví dụ |
| --- | --- | --- | --- |
| MVC validation | `@WebMvcTest` theo controller/config tương thích | Không cần PostgreSQL | Sai SKU trả 400 |
| Persistence | `@DataJpaTest` hoặc Spring config phù hợp | PostgreSQL thật nếu rủi ro thuộc SQL/transaction | Unique constraint, mapping |
| API → service → DB | `@SpringBootTest` chung cho nhóm | PostgreSQL | Tạo order + outbox |
| Kafka consumer → DB | Spring context có listener/DB | Kafka + PostgreSQL | Payment event cập nhật state |
| HTTP client → stub | Context/client slice phù hợp | WireMock hoặc HTTP stub | Header, retry, fallback |

Một suite có vài loại context **có chủ đích** tốt hơn một context duy nhất khổng lồ nạp toàn bộ hệ thống cho mọi bài test.

### 12.2. Chuẩn hóa test infrastructure theo nhóm

Nếu 25 lớp `Order...IT` thực sự dùng một cấu hình API + PostgreSQL, hãy cân nhắc:

- Base class hoặc composed annotation khai báo thống nhất `@SpringBootTest`, `@ActiveProfiles` và những test properties bắt buộc.
- Một `@TestConfiguration` dùng chung nếu phải thay thế một bean/test clock/HTTP client.
- Container sống ít nhất bằng lifecycle Spring context đang được dùng.
- Các lớp không tự thêm mock/props/profile không liên quan.
- Fixture, test ID và cleanup vẫn độc lập.

**Không biến base class thành một khối khởi động Kafka, Redis, PostgreSQL và mọi provider stub chỉ vì muốn một cache key chung.** Cache reuse là mục tiêu hiệu năng, không phải lý do bỏ qua ranh giới tích hợp thật cần bảo vệ.

### 12.3. Cân nhắc chiến lược test nhanh và test hạ tầng

Một bài validation thuần MVC thường có thể nằm trong nhóm chạy nhanh, không cần full Spring context. Một bài cần xác minh PostgreSQL constraint/migration phải chạy PostgreSQL thật dù context được tái sử dụng. Đừng phân loại “nhanh” chỉ vì context đã warm trên laptop; trên CI sạch, Docker và migration vẫn là dependency thực.

## 13. Các phản mẫu thường gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Thêm `@SpringBootTest(properties="test.name=...")` khác nhau cho từng lớp | Mỗi lớp có key riêng không cần thiết | Log tên test ngoài context configuration |
| Mỗi lớp có một tập mock beans tùy ý | Context customizers khác nhau, startup lặp | Chuẩn hóa mock ở các slice có cùng mục tiêu |
| Gắn `@DirtiesContext` cho mọi class | Không có cơ hội reuse | Chỉ dirty khi context thật sự không hợp lệ |
| `@DirtiesContext` để xóa orders table | Context reload nhưng DB row vẫn còn | Cleanup theo ID hoặc transaction/schema đúng |
| Static `@Container` bị dừng sau class nhưng context được reuse | Stale datasource URL | Đồng bộ lifecycle container/context |
| Một base class start toàn bộ Kafka/DB/Redis | Tốn tài nguyên cho test không liên quan | Nhóm hạ tầng theo seam |
| Dùng `@DynamicPropertySource` với nguồn URL thay đổi theo subclass nhưng không xét cache | Reuse context sai endpoint | Tách context có chủ đích hoặc giữ container chung ổn định |
| Chia sẻ mutable fixture/static DTO | Các test ảnh hưởng nhau dù cache hợp lệ | Fixture mới per-test và immutable value objects |
| Tăng cache size mà không đo | Giữ quá nhiều context trong RAM | Đo miss/eviction rồi tối ưu root cause |
| Chạy nhiều JVM forks và kỳ vọng static cache được chia sẻ | Context/container start nhiều lần | Tính fork/task vào ngân sách CI |
| Coi cache hit là bằng chứng test đúng | Có thể pass giả do shared state | Assert theo ID và contract thật |
| Retry CI đến khi xanh | Che race và lifecycle bug | Điều tra cache log, container logs, fixture ownership |

## 14. Bài tập thực hành

### Bài tập 1 — Phân biệt cache key

Hai lớp:

~~~java
@SpringBootTest
@ActiveProfiles("integration")
class OrderIT { /* ... */ }

@SpringBootTest(properties = "app.debug-flag=true")
@ActiveProfiles("integration")
class PaymentIT { /* ... */ }
~~~

**Câu hỏi:** liệu chúng chắc chắn dùng chung context không? Nếu `app.debug-flag` không làm thay đổi hành vi cần kiểm tra, nên sửa thế nào?

**Gợi ý:** properties khác tạo merged configuration khác; không thể giả định reuse. Loại bỏ test property không cần thiết, log metadata qua logger thay vì qua context property.

### Bài tập 2 — Vì sao `@DirtiesContext` không xóa DB?

Một test tạo order trong PostgreSQL singleton và dùng:

~~~java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest
class CreateOrderIT { /* ... */ }
~~~

**Câu hỏi:** sau khi class kết thúc, order có tự bị xóa không? Chi phí chính của annotation là gì?

**Gợi ý:** không, nếu PostgreSQL còn tồn tại thì bản ghi vẫn có thể còn. Annotation đóng/loại Spring context, làm test sau có thể phải load lại; chọn cleanup dữ liệu theo quyền sở hữu.

### Bài tập 3 — Context reuse với container ngắn tuổi

Class A và B cùng kế thừa `BaseIT` có `@DynamicPropertySource`, nhưng container static `@Container` bị stop khi A kết thúc. B chạy riêng xanh, chạy sau A thì connection refused.

**Câu hỏi:** lỗi nằm ở cache key, container lifecycle hay transaction? Hãy nêu hai cách sửa.

**Gợi ý:** lifecycle container ngắn hơn context có thể được reuse; dùng container per-JVM sống lâu hoặc Spring-managed container gắn với context. Nếu bắt buộc container mới mỗi class, phải có context riêng/đóng context đúng boundary.

### Bài tập 4 — Đo hiệu quả cache

Một module có 40 lớp IT. Thống kê sau chạy cho thấy missCount tăng gần tương ứng mỗi lớp, và nhiều lớp dùng `@MockitoBean` khác nhau dù chỉ kiểm tra validation API.

**Câu hỏi:** chiến lược nào hợp lý?

**Gợi ý:** xem xét chuyển validation sang `@WebMvcTest`, giảm context full application, chuẩn hóa những overrides cần thiết và đo lại. Không bỏ mock cần thiết hoặc ép toàn suite vào một context khổng lồ.

### Bài tập 5 — Tăng `maxSize` có chữa được không?

Một suite dùng 55 cấu hình khác nhau, cache giới hạn 32 contexts. Log cho thấy nhiều eviction, nhưng CI runner ít RAM.

**Câu hỏi:** nên làm gì trước khi tăng giới hạn lên 64?

**Gợi ý:** liệt kê context variants, loại các khác biệt profile/properties/customizers vô nghĩa, dùng slice khi phù hợp, đo bộ nhớ và tỷ lệ hit. Chỉ tăng maxSize nếu tradeoff tài nguyên chấp nhận được.

### Bài tập 6 — Transaction và dữ liệu chung

Hai test classes reuse cùng `ApplicationContext` và PostgreSQL. Test A tạo order bằng HTTP thực ở server thread khác; test B kiểm tra tổng số orders và đôi khi pass khi API của B hỏng.

**Câu hỏi:** việc reuse context có tự gây lỗi không? Test B nên sửa điều gì?

**Gợi ý:** context reuse không trực tiếp làm assertion sai; test B đã dựa vào dữ liệu chung. Tạo clientOrderId riêng cho B, kiểm tra record đúng ID và xử lý cleanup sau commit/async, không dùng count toàn bảng.

## 15. Checklist khi review một integration test Spring

- [ ] Biết test đang dùng `@SpringBootTest`, test slice hay context configuration riêng.
- [ ] Có lý do rõ ràng cho từng active profile và test property override.
- [ ] Biết mock/spy bean overrides nào làm thay context customizers.
- [ ] Nếu thêm `@DynamicPropertySource`, đã kiểm tra vòng đời giá trị runtime và nguồn container.
- [ ] Không giả định container host port tự là một phần cache key.
- [ ] Context sống không lâu hơn dependency mà datasource/HTTP client của nó đang kết nối.
- [ ] Không dùng `@DirtiesContext` chỉ vì có database writes.
- [ ] Fixture có ID riêng, không phụ thuộc test class chạy trước.
- [ ] Transaction rollback được dùng đúng ranh giới test và không che commit thật.
- [ ] Consumer/background jobs được chờ bằng điều kiện cuối và timeout hữu hạn.
- [ ] Nếu bật parallel execution, các mutable resources được cô lập phù hợp.
- [ ] Đã xem context cache hits/misses khi thay đổi configuration của suite lớn.
- [ ] Đã cân nhắc LRU eviction và nhu cầu bộ nhớ trước khi đổi `spring.test.context.cache.maxSize`.
- [ ] Đã tính các Maven/Gradle forks và CI jobs vào chiến lược reuse.
- [ ] Test thực sự kiểm tra tương tác thật cần bảo vệ, không thay mọi dependency bằng mock chỉ để giảm startup.
- [ ] Khi lỗi xảy ra, có Spring context logs, container logs, test IDs/correlation và report để chẩn đoán.

## 16. Kết luận

**Spring TestContext cache tái sử dụng `ApplicationContext` theo cấu hình được nhận diện, không theo tên lớp test và không theo mong muốn của người viết test.** Các khác biệt về profile, inline properties, test property sources, mock/spy overrides, context customizers, test slices hay `@DirtiesContext` có thể tạo context mới hoặc làm context cũ bị loại.

Trong integration test dùng PostgreSQL/Kafka/Testcontainers, phải đặc biệt chú ý **hai vòng đời độc lập**: Spring context được cache có thể sống qua nhiều lớp, trong khi container do JUnit extension quản lý có thể dừng sau một lớp. Hãy để dependency sống đủ lâu cho context đang sử dụng nó, đồng thời giữ dữ liệu nghiệp vụ, transaction và fixture riêng cho từng scenario.

Tối ưu tốt không phải ép mọi lớp test dùng một context, mà là **reuse những cấu hình thực sự tương đương**, giữ các ranh giới tích hợp cần kiểm tra chạy thật và đo kết quả bằng cache hit/miss cùng mức ổn định của CI.
