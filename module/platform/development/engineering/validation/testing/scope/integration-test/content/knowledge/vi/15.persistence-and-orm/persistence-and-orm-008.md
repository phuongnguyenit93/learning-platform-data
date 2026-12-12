# Lazy loading, cascade, orphan removal và ranh giới session

## 1. Bài toán: test xanh trong transaction nhưng API vẫn lỗi

Một ứng dụng đặt hàng dùng Spring Boot, Hibernate/JPA và PostgreSQL. Một test gọi repository, lấy `OrderEntity`, truy cập `order.getItems()` và thấy mọi thứ hoạt động. Tuy nhiên, cùng dữ liệu đó khi controller trả JSON cho client lại xuất hiện lỗi `LazyInitializationException`. Một test khác xóa một item khỏi danh sách Java, thấy danh sách giảm độ dài nhưng sau khi gọi API truy vấn lại vẫn tìm thấy item trong database. Một test thứ ba xóa order và vô tình xóa luôn thông tin customer vì cấu hình `cascade = ALL` đặt sai quan hệ.

Những lỗi này có cùng nguyên nhân cốt lõi: **trạng thái object trong Java, trạng thái của JPA persistence context, ranh giới Hibernate session/transaction và trạng thái đã commit trong database là những thứ khác nhau**.

Bài thuộc chương **Persistence và ORM** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi module là thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ kiểm thử ổn định trên CI.

Trong bài, chúng ta xét bốn khái niệm quan hệ chặt chẽ nhưng không thể đồng nhất:

- **Lazy loading:** quan hệ hoặc dữ liệu chỉ được tải khi cần và khi còn bối cảnh persistence phù hợp.
- **Cascade:** một thao tác vòng đời entity được truyền từ entity cha sang entity liên quan theo cấu hình.
- **Orphan removal:** một entity con trở thành orphan trong quan hệ sở hữu sẽ được xóa theo cơ chế ORM khi điều kiện áp dụng được đáp ứng.
- **Session boundary:** thời điểm entity còn được quản lý và có khả năng lazy load; phân biệt với transaction boundary và HTTP response boundary.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả transient, managed, detached, removed, flush, clear, commit và rollback trong JPA.
2. Giải thích khi nào lazy collection/proxy được khởi tạo và khi nào `LazyInitializationException` có thể xảy ra.
3. Phân biệt default fetch của `@ManyToOne` và `@OneToMany`, nhận diện N+1 và chọn fetch plan có chủ đích.
4. Phân biệt `CascadeType.PERSIST`, `MERGE`, `REMOVE`, `ALL` với `orphanRemoval=true` và database `ON DELETE CASCADE`.
5. Viết helper methods duy trì hai phía của quan hệ bidirectional.
6. Kiểm thử create/update/remove bằng JUnit, Spring Boot data slice và PostgreSQL Testcontainers qua `flush`/`clear`.
7. Thiết kế full integration test cho API → service → transaction → database với Open Session in View bị tắt khi cần.
8. Kiểm soát dữ liệu fixture, tính độc lập của các test, lỗi concurrent update và báo cáo CI.

## 2. Bản đồ khái niệm: object graph không phải database

Giả sử aggregate nghiệp vụ có một order và nhiều line item:

~~~text
Java object graph                           PostgreSQL
OrderEntity                                  orders
  id = O-123                                   id = O-123
  items = [Item A, Item B]                   order_items
    Item A.order = OrderEntity                 A.order_id = O-123
    Item B.order = OrderEntity                 B.order_id = O-123
~~~

Khi một test gọi:

~~~java
order.getItems().remove(itemA);
~~~

điều chắc chắn xảy ra ngay lập tức là **collection trong object graph bị thay đổi**. Việc database có xóa row `A` hay không phụ thuộc vào mapping, owning side, dirty checking, `orphanRemoval`, trạng thái managed/detached và việc transaction có flush/commit hay không.

Một test assert:

~~~java
assertThat(order.getItems()).hasSize(1);
~~~

chỉ chứng minh collection trong bộ nhớ có một phần tử. Nó **chưa chứng minh**:

- SQL `DELETE FROM order_items ...` đã chạy.
- Không còn row trong PostgreSQL sau commit.
- Service dùng đúng transaction khi HTTP request kết thúc.
- Một client khác có thể đọc trạng thái đã commit.
- Không có record khác bị xóa nhầm bởi cascade.

### 2.1. Các tầng cần quan sát

| Tầng | Điều đang được quan sát | Nguy cơ test pass giả |
| --- | --- | --- |
| Java object | List, field, reference | Chỉ thấy thay đổi trong bộ nhớ |
| JPA persistence context | Managed entity, cached association | Query nhận lại object cùng identity thay vì phản ánh SQL mới |
| Hibernate flush | SQL được gửi vào transaction | Flush chưa đồng nghĩa commit |
| Database transaction | Các row nhìn thấy bên trong transaction | Đọc được dữ liệu chưa commit |
| Connection/transaction độc lập | Dữ liệu đã commit theo isolation | Có thể cần chờ asynchronous commit |
| HTTP API | Response/JSON trả cho client | Serializer có thể lazy load hoặc lộ entity graph |
| Messaging consumer | Side effect ở thread/transaction khác | Fixture chưa commit nên consumer không thấy |

Mục tiêu integration test là chọn **điểm quan sát thật ở ranh giới cần bảo vệ**, không suy luận một tầng từ assertion của tầng khác.

## 3. Entity lifecycle: transient, managed, detached và removed

JPA EntityManager quản lý entity trong một **persistence context**. Hibernate Session là API triển khai ORM của Hibernate có quan hệ gần với persistence context, nhưng “session”, “transaction” và “database connection” không phải tên gọi có thể hoán đổi trong mọi hoàn cảnh.

~~~mermaid
flowchart LR
    A[Transient: new Order] -->|persist| B[Managed]
    B -->|detach / clear / context đóng| C[Detached]
    C -->|merge trả managed copy| B
    B -->|remove| D[Removed]
    D -->|flush + commit| E[(Row bị xóa)]
    B -->|flush SQL rồi commit| F[(Rows được ghi)]
    F -. object vẫn có thể managed .-> B
~~~

Một số ý cần nhớ:

- **Transient/new:** entity chưa được persistence context quản lý; tự đổi field không liên quan DB.
- **Managed:** entity được EntityManager theo dõi; Hibernate có thể dirty-check để tạo SQL khi flush.
- **Detached:** entity không còn gắn với persistence context; thay đổi field thường không tự được flush.
- **Removed:** đã được đánh dấu xóa trong context; SQL có thể được phát khi flush.
- **`merge(detached)`:** thường **trả về một managed instance**, không làm cho đối tượng detached ban đầu tự biến thành managed.
- **`flush()`:** đồng bộ pending SQL với database trong transaction.
- **`commit`:** xác nhận transaction; thay đổi trở thành dữ liệu đã commit theo quy tắc isolation.
- **`rollback`:** hoàn tác tác động trong transaction, ngoại trừ các side effect ngoài transaction như HTTP calls, Kafka publish hoặc một transaction độc lập khác.

### 3.1. Ví dụ lifecycle có kiểm chứng

~~~java
OrderEntity order = new OrderEntity(
        UUID.randomUUID(), "client-" + UUID.randomUUID());

entityManager.persist(order); // managed
entityManager.flush();        // gửi INSERT nếu chưa gửi
entityManager.clear();        // detach tất cả managed entities

OrderEntity reloaded =
        entityManager.find(OrderEntity.class, order.getId());

assertThat(reloaded).isNotSameAs(order);
assertThat(reloaded.getClientOrderId())
        .isEqualTo(order.getClientOrderId());
~~~

Ví dụ cần lớp entity và schema thích hợp. Nó chứng minh có thể load lại row qua persistence context sau khi flush/clear, **nhưng nếu test còn ở cùng transaction** thì vẫn chưa chứng minh commit thực sự.

### 3.2. Persistence context cache có thể che truy vấn

JPA áp dụng identity map: trong cùng persistence context, cùng database identity thường tương ứng một managed object. Gọi `find()` lần hai có thể trả object đã được quản lý, không nhất thiết gửi SQL mới.

Do đó, khi test mapping hay dữ liệu tồn tại ở DB, dùng mô hình:

~~~text
arrange entity/fixture
  → persist/save
  → flush
  → clear
  → find/query lại
  → assert các field cần bảo vệ
~~~

Không dùng `flush`/`clear` máy móc trong mọi test: với test chỉ kiểm tra business logic thuần, chúng có thể không cần thiết. Nhưng với **mapping/cascade/orphan-removal** chúng giúp tránh một lớp false-positive quan trọng.

## 4. Lazy loading: lúc nào Hibernate tải quan hệ?

### 4.1. Mapping LAZY và EAGER

JPA định nghĩa một số mặc định có thể gây bất ngờ:

| Quan hệ | Fetch mặc định theo JPA | Hệ quả |
| --- | --- | --- |
| `@OneToMany` | `LAZY` | Collection thường chưa được tải cùng entity cha |
| `@ManyToMany` | `LAZY` | Collection thường được trì hoãn |
| `@ManyToOne` | `EAGER` | Dễ kéo theo dữ liệu không cần nếu không cấu hình rõ |
| `@OneToOne` | `EAGER` | Có thể làm query nặng; LAZY có điều kiện triển khai |
| `@Basic` | `EAGER` | Một số basic LAZY cần bytecode enhancement/provider support |

**`FetchType.LAZY` là yêu cầu/hint theo mapping semantics**, không phải cam kết “chắc chắn không query cho đến dòng getter”. ORM có thể tối ưu khác nhau theo provider, fetch graph, bytecode enhancement hoặc truy vấn đang chạy. Ngược lại, `EAGER` không có nghĩa mọi quan hệ luôn được lấy bằng một SQL JOIN; Hibernate có thể dùng câu query bổ sung.

Với quan hệ to-one trong hệ thống hiệu năng nhạy cảm, nhiều nhóm **khai báo LAZY tường minh** để kiểm soát graph được tải:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private OrderEntity order;
~~~

Đối với `@OneToMany`:

~~~java
@OneToMany(mappedBy = "order",
           cascade = CascadeType.ALL,
           orphanRemoval = true,
           fetch = FetchType.LAZY)
private List<OrderItemEntity> items = new ArrayList<>();
~~~

Ví dụ dùng `CascadeType.ALL` chỉ khi item **thật sự thuộc vòng đời của order**. Không sao chép cấu hình này sang customer, product hay tài nguyên được nhiều aggregate chia sẻ.

### 4.2. Lazy proxy/collection và lúc khởi tạo

Ví dụ:

~~~java
OrderEntity order = entityManager.find(OrderEntity.class, orderId);

// Với cấu hình và provider thường gặp, collection chưa được tải.
assertThat(Hibernate.isInitialized(order.getItems())).isFalse();

int count = order.getItems().size(); // Có thể kích hoạt SQL SELECT.

assertThat(Hibernate.isInitialized(order.getItems())).isTrue();
~~~

`Hibernate.isInitialized(...)` là API Hibernate-specific, hữu ích để xác minh chiến lược lazy trong test. Nếu trước đó code đã log/serialize/traverse collection hoặc query có fetch graph khác, collection có thể đã được tải và assertion `isFalse` sẽ không còn đúng.

Truy cập getter **không nhất thiết** là thao tác SQL duy nhất; nó còn chịu tác động của persistence context, second-level cache và bytecode enhancement.

### 4.3. `LazyInitializationException` thường xảy ra thế nào?

~~~text
Transaction/session A:
  Load OrderEntity O, items chưa được initialize
  Return O từ service
  Commit/close persistence context

HTTP serialization:
  Jackson duyệt O.items
  Hibernate collection cần tải SQL bổ sung
  Nhưng entity không gắn với session hoạt động
  → LazyInitializationException
~~~

Một trường hợp điển hình:

~~~java
OrderEntity order = service.findEntity(id); // service transaction đã kết thúc
return order.getItems().size();            // không còn session phù hợp
~~~

Không phải mọi truy cập entity detached đều gây lỗi: những field đã tải hoặc collection đã initialize trước detach vẫn có thể đọc được. **Lỗi xuất hiện khi cần tải dữ liệu lazy chưa được initialize mà không có persistence context khả dụng.**

### 4.4. Không nhầm session boundary với transaction boundary

- Một Spring service `@Transactional` thường mở/tham gia transaction và duy trì persistence context trong phạm vi call.
- Persistence context có thể tồn tại khác phạm vi transaction trong những cấu hình đặc biệt, ví dụ OSIV hoặc extended persistence context.
- Có Hibernate session mở **không chứng minh** truy cập lazy diễn ra trong cùng database transaction nghiệp vụ.
- Một proxy detached không tự “kết nối lại” vào một session chỉ vì ở đâu đó còn một `DataSource`.
- Một thread Kafka listener có transaction/context riêng; nó không tự thừa hưởng transaction của HTTP request.

Trong integration test, cần kiểm tra **hành vi thực tại service/API boundary** chứ không giả định từ việc test method có `@Transactional`.

## 5. Open Session in View: tiện nhưng có thể che lỗi

**Open Session in View (OSIV)** trong ứng dụng Spring MVC/JPA cho phép persistence context gắn với quá trình xử lý web request, nhờ đó JSON serialization có thể truy cập lazy association ngay cả sau khi service transaction kết thúc.

Spring Boot Servlet web applications có thể mặc định bật OSIV qua `spring.jpa.open-in-view` (phụ thuộc phiên bản và cấu hình). Nếu application bật OSIV, controller trả entity trực tiếp có thể “chạy được” vì serializer còn khả năng lazy load.

Tuy nhiên, điều này có thể dẫn tới:

- Query bổ sung trong lúc tạo HTTP response, ngoài phạm vi transaction service ban đầu.
- N+1 khó thấy, tải graph ngoài dự kiến, response chậm.
- API contract phụ thuộc ngẫu nhiên vào mapping entity.
- Thay đổi cấu hình OSIV hoặc chuyển sang non-web caller khiến cùng service trả entity bị lỗi.
- Rủi ro serialization vòng lặp với association hai chiều.

**Không nên dùng OSIV như phương án mặc định để sửa `LazyInitializationException`.** Khi thiết kế API, cách rõ ràng là **đọc graph cần thiết trong service transaction và ánh xạ sang DTO**.

### 5.1. Test rõ ranh giới bằng cách tắt OSIV

Trong một full API integration test hoặc cấu hình application có chủ đích:

~~~properties
spring.jpa.open-in-view=false
~~~

Hoặc:

~~~java
@SpringBootTest(properties = "spring.jpa.open-in-view=false")
@AutoConfigureMockMvc
class OrderDetailsApiIT {
    // Test GET /api/orders/{id} với database thật.
}
~~~

Khi OSIV bị tắt, việc controller/serializer cố lazy load trên entity đã detached dễ lộ rõ hơn. Đây là **test một chính sách boundary cụ thể**; nếu hệ thống production còn bật OSIV, test cần giải thích khác biệt và không tuyên bố mọi thông số lifecycle giống production.

### 5.2. Service ánh xạ DTO trong transaction

~~~java
public record OrderItemView(String sku, int quantity) {}

public record OrderDetailsView(
        UUID orderId,
        String clientOrderId,
        List<OrderItemView> items) {}

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderDetailsView getDetails(UUID id) {
        OrderEntity order = orders.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

        List<OrderItemView> items = order.getItems().stream()
                .map(i -> new OrderItemView(i.getSku(), i.getQuantity()))
                .toList();

        return new OrderDetailsView(
                order.getId(), order.getClientOrderId(), items);
    }
}
~~~

Ví dụ giả định repository, domain exception, imports và entity mapping được định nghĩa tương ứng. Những field của DTO là giá trị Java thường, không còn Hibernate lazy proxy cần khởi tạo khi Jackson serialize sau service call.

Nếu danh sách rất lớn, không nên tải toàn bộ items chỉ vì DTO dùng `List`; cân nhắc projection, phân trang hoặc query tối ưu đúng hợp đồng.

## 6. N+1 queries: lazy loading hoạt động nhưng tổng SQL bị phình

### 6.1. Một tình huống phổ biến

Giả sử lấy 100 đơn hàng:

~~~java
List<OrderEntity> orders = orderRepository.findAll();

for (OrderEntity order : orders) {
    totalItems += order.getItems().size();
}
~~~

Nếu `items` đang lazy và chưa được tải, Hibernate có thể thực thi:

~~~text
1 query lấy 100 orders
+ 100 queries lấy items của từng order
= 101 queries
~~~

Đây là **ví dụ minh họa N+1**, số SQL thực có thể thay đổi nếu có batch fetching, cache hoặc fetch strategy khác. Một suite integration test chỉ có một order sẽ khó phát hiện vấn đề, vì N+1 cần dữ liệu đủ nhiều để bộc lộ.

### 6.2. Ba cách giải quyết có chủ đích

| Phương án | Ưu điểm | Rủi ro/cân nhắc |
| --- | --- | --- |
| `JOIN FETCH` | Tải association cần thiết trong một truy vấn được tối ưu | Collection join tạo nhiều SQL rows; phân trang có thể sai/kém hiệu quả |
| `@EntityGraph` | Khai báo graph theo use case repository | Vẫn cần kiểm soát join strategy và số row |
| Batch fetching | Giảm số queries khi duyệt nhiều lazy associations | Không giải quyết mọi projection; chọn batch size phù hợp |
| DTO projection | Chỉ chọn fields cho API/read model | Cần thiết kế query/aggregation; có thể nhiều rows |
| Hai-phase query | Page IDs trước, fetch related data sau | Code phức tạp hơn, cần đảm bảo ordering/correlation |

Không đặt `FetchType.EAGER` cho mọi quan hệ chỉ để tránh một N+1 đang nhìn thấy. Nó có thể phát sinh N+1 khác, làm tăng lượng dữ liệu tải ở mọi code path và khiến transaction trở nên nặng hơn.

### 6.3. Repository query với fetch graph

~~~java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByClientOrderId(String clientOrderId);

    @EntityGraph(attributePaths = "items")
    @Query("""
           select o from OrderEntity o
           where o.clientOrderId = :key
           """)
    Optional<OrderEntity> findDetailsByBusinessKey(@Param("key") String key);
}
~~~

Cần imports Spring Data `JpaRepository`, `@EntityGraph`, `@Query`, `@Param`, Java `Optional` và `UUID`.

Đây là một **read use case cụ thể**: khi API cần items, repository chọn query có graph phù hợp. Các use case chỉ cần metadata order có thể dùng query khác tránh tải collection.

### 6.4. Fetch join và pagination: cẩn trọng

Ví dụ:

~~~java
@Query("""
       select distinct o
       from OrderEntity o
       left join fetch o.items
       where o.status = :status
       """)
List<OrderEntity> findWithItems(@Param("status") String status);
~~~

Query này hữu ích cho tập kết quả giới hạn có chủ đích, nhưng collection fetch join có thể nhân SQL rows. Khi kết hợp `Pageable`, ORM có thể phải phân trang trong bộ nhớ hoặc báo lỗi/cảnh báo tùy phiên bản/cấu hình.

Để paginate nhiều orders:

1. Lấy page order IDs bằng query trên bảng cha.
2. Query items theo danh sách IDs bằng `IN (...)` hoặc cách batching phù hợp.
3. Lắp DTO theo IDs, giữ thứ tự page và giới hạn memory.

Tránh fetch join đồng thời nhiều bag collections trong Hibernate nếu nó gây `MultipleBagFetchException` hoặc Cartesian product lớn. Đo truy vấn thực với PostgreSQL và tập fixture đủ lớn, không chỉ đo một entity.

## 7. Cascade: lan truyền thao tác vòng đời, không phải “cùng transaction”

JPA `CascadeType` chỉ định thao tác entity nào được lan truyền qua association.

| Cascade | Tác động thường gặp | Phù hợp khi |
| --- | --- | --- |
| `PERSIST` | Khi persist entity cha, persist entity con chưa persistent liên quan | Cha sở hữu vòng đời của con mới |
| `MERGE` | Khi merge cha, merge trạng thái phù hợp của con | Cần đồng bộ graph detached có kiểm soát |
| `REMOVE` | Khi remove cha, remove entity con liên quan | Con không được sống độc lập sau khi cha bị xóa |
| `REFRESH` | Refresh trạng thái entity liên quan | Cần đồng bộ từ DB, cân nhắc side effects |
| `DETACH` | Detach entities liên quan | Hiếm khi cần tường minh |
| `ALL` | Bao gồm các loại cascade nói trên | Quan hệ composition/aggregate ownership thật sự |

Các loại cascade **không có nghĩa là thay thế `@Transactional`**. Transaction do transaction manager điều phối; cascade chỉ nói thao tác entity nào có thể lan qua graph.

### 7.1. Cascade ở quan hệ order → order items

Trong mô hình nghiệp vụ, một line item thường được tạo/xóa cùng order, không được dùng bởi đơn khác:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true,
    fetch = FetchType.LAZY)
private List<OrderItemEntity> items = new ArrayList<>();
~~~

Cấu hình này có thể hợp lý vì line item là thành phần do order sở hữu. Ngược lại, `ProductEntity` hay `CustomerEntity` có thể được nhiều orders tham chiếu; **không** dùng `cascade = REMOVE` từ order sang product/customer nếu chúng tồn tại độc lập.

### 7.2. Phản mẫu: xóa customer khi xóa một order

Sai khi customer là aggregate riêng:

~~~java
@ManyToOne(cascade = CascadeType.ALL)
@JoinColumn(name = "customer_id")
private CustomerEntity customer;
~~~

Nếu xóa order, `CascadeType.ALL` bao gồm `REMOVE`, có thể cố xóa customer. Điều này vừa sai nghiệp vụ vừa gây lỗi foreign key khi customer còn orders khác.

Thường hợp lý hơn:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private CustomerEntity customer;
~~~

Customer được tạo/quản lý qua lifecycle riêng, test fixture phải tạo một customer hợp lệ trước khi order tham chiếu. Không dùng cascade tùy tiện để làm fixture setup “ít dòng code” hơn.

### 7.3. Cascade PERSIST và MERGE không giống nhau

Nếu cha là managed entity và con mới được thêm vào quan hệ có `PERSIST` cascade, Hibernate có thể persist con mới theo quy tắc flush. Với graph detached, `merge` tạo/trả một managed copy và cascades MERGE theo mapping.

Test nên phân biệt:

~~~text
Create:
  new parent + new children
  persist parent
  flush + clear
  query lại → children tồn tại

Update:
  load managed parent
  thay đổi owned child
  flush + clear
  query lại → DB đã đổi

Merge:
  detach graph, sửa detached copy
  merge trả managed instance
  flush + clear
  query lại → state đúng
~~~

Không cần đưa detached graph phức tạp vào mọi service; nhiều ứng dụng an toàn hơn khi load managed aggregate theo ID rồi cập nhật có chủ đích bên trong transaction.

## 8. Orphan removal: khi con bị bỏ khỏi quan hệ sở hữu

`orphanRemoval = true` được thiết kế cho quan hệ `@OneToOne` và `@OneToMany` phù hợp với semantics “đứa con không còn thuộc cha thì bị xóa”. Ví dụ order line item bị người dùng xóa khỏi đơn hàng:

~~~java
order.removeItem(itemId);
~~~

Nếu `order` là managed, mapping `orphanRemoval = true` và collection được thay đổi đúng cách, ORM có thể lên lịch `DELETE` với row item bị bỏ khỏi quan hệ khi flush.

### 8.1. So sánh với CascadeType.REMOVE và database ON DELETE CASCADE

| Cơ chế | Khi nào phát huy tác dụng | Thao tác chính |
| --- | --- | --- |
| `CascadeType.REMOVE` | Remove entity cha | Lan truyền thao tác remove sang entity con theo mapping |
| `orphanRemoval=true` | Con bị tách khỏi quan hệ cha sở hữu hoặc cha bị remove theo semantics liên quan | Xóa entity con không còn thuộc quan hệ |
| SQL `ON DELETE CASCADE` | Database xóa row cha được tham chiếu bởi FK | Database tự xóa rows liên quan theo constraint |
| `collection.remove(...)` không orphanRemoval | Chỉ đổi object graph; SQL tùy owning side và mapping | Không bảo đảm xóa row con |
| Service tự `repository.delete(child)` | Service chủ động gọi lệnh xóa | Xóa child theo logic application |

CascadeType.REMOVE **không tự xóa con chỉ vì bạn xóa nó khỏi collection**. Ngược lại, orphanRemoval giúp biểu đạt semantics “con không tồn tại nếu không thuộc cha” cho các quan hệ phù hợp.

Database `ON DELETE CASCADE` chạy ở DB, có thể xóa row ngay cả khi Hibernate chưa quản lý những entity bị xóa. Điều này có thể làm persistence context/caches chứa object stale nếu ứng dụng trộn thao tác native SQL và ORM mà không xử lý đồng bộ. Integration test phải kiểm chứng hành vi tầng đang dùng, không coi DB cascade giống ORM cascade.

### 8.2. Chỉ dùng orphan removal khi con không có vòng đời độc lập

Hợp lý:

- Order → line items được tạo/xóa theo order.
- Invoice → invoice lines.
- Draft document → draft sections chỉ thuộc draft.

Thường không hợp lý:

- Order → customer.
- Enrollment → student.
- Order → catalog product.
- User → shared organization hoặc shared permission entity.

Nếu một item có thể chuyển từ parent A sang B, `orphanRemoval` có thể làm việc chuyển quan hệ gây lỗi hoặc xóa entity ngoài mong đợi. Hãy thiết kế rõ liệu child có thực sự thuộc ownership của một aggregate duy nhất không.

### 8.3. Cần cập nhật cả hai phía của bidirectional association

Khi mapping:

~~~java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderItemEntity> items;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private OrderEntity order;
~~~

phía `@ManyToOne` với `@JoinColumn` thông thường là **owning side của khóa ngoại**. `mappedBy` chỉ ra phía collection là inverse side.

Để graph Java nhất quán, dùng helper methods:

~~~java
public void addItem(OrderItemEntity item) {
    items.add(item);
    item.setOrder(this);
}

public void removeItem(OrderItemEntity item) {
    if (items.remove(item)) {
        item.setOrder(null);
    }
}
~~~

Helper này phải được dùng trong phạm vi lifecycle thích hợp. Khi entity đang managed và `orphanRemoval=true`, đưa `item.order` về `null` bên trong helper thể hiện quan hệ đã bị loại; ORM có thể lên lịch DELETE trước khi constraint `order_id NOT NULL` bị vi phạm.

**Không** chỉ set `item.order=null` mà quên remove khỏi collection, hoặc chỉ remove collection mà để back-reference cũ trong object graph. Điều đó tạo state bất nhất và làm test khó hiểu, kể cả khi provider có thể vẫn phát SQL trong một số trường hợp.

## 9. Ví dụ domain đầy đủ: Order và OrderItem

Dưới đây là mô hình rút gọn để thiết kế integration test. Sử dụng Jakarta Persistence (Spring Boot 3.x), `UUID` được tạo ở application, và PostgreSQL. Mỗi Java class cần nằm trong file riêng với imports thích hợp.

### 9.1. `OrderEntity`

~~~java
package com.example.orders.persistence;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "client_order_id", nullable = false, unique = true)
    private String clientOrderId;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true,
        fetch = FetchType.LAZY)
    private List<OrderItemEntity> items = new ArrayList<>();

    protected OrderEntity() {}

    public OrderEntity(UUID id, String clientOrderId) {
        this.id = id;
        this.clientOrderId = clientOrderId;
    }

    public UUID getId() { return id; }

    public String getClientOrderId() { return clientOrderId; }

    public List<OrderItemEntity> getItems() {
        return Collections.unmodifiableList(items);
    }

    public void addItem(OrderItemEntity item) {
        if (item.getOrder() != null) {
            throw new IllegalArgumentException(
                    "Item already attached to an order");
        }
        items.add(item);
        item.setOrder(this);
    }

    public void removeItem(OrderItemEntity item) {
        if (items.remove(item)) {
            item.setOrder(null);
        }
    }
}
~~~

### 9.2. `OrderItemEntity`

~~~java
package com.example.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "order_items")
public class OrderItemEntity {

    @Id
    private UUID id;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private OrderEntity order;

    protected OrderItemEntity() {}

    public OrderItemEntity(UUID id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public UUID getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
    public OrderEntity getOrder() { return order; }

    void setOrder(OrderEntity order) {
        this.order = order;
    }
}
~~~

### 9.3. Lưu ý về equals/hashCode và Java collections

Ví dụ dùng `List` và không override `equals/hashCode` để giữ semantics object identity khi gọi `removeItem(item)` với **chính managed item object** đang có trong collection.

Trong hệ thống thật, nếu override equality bằng ID, phải xử lý lifecycle entity chưa có ID, proxy class và hashCode ổn định. Không đưa relationship bidirectional vào `equals`, `hashCode` hoặc `toString` một cách vô thức: nó có thể tạo đệ quy, lazy loading ngoài dự kiến hoặc N+1.

Không dùng Lombok `@Data` trực tiếp cho mọi entity có quan hệ hai chiều nếu generated `toString`/`equals`/`hashCode` bao gồm collections. Khi test log một entity, getter/toString có thể initialize lazy collection và làm test không còn quan sát trạng thái ban đầu.

### 9.4. Schema PostgreSQL tối giản

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    client_order_id VARCHAR(120) NOT NULL UNIQUE
);

CREATE TABLE order_items (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX idx_order_items_order_id
    ON order_items(order_id);
~~~

Đây là schema minh họa cho entities và tests trong bài. Khi ứng dụng có Flyway/Liquibase, schema phải được tạo bằng **migrations phiên bản hóa** của sản phẩm, không bằng DDL riêng cho test rồi tuyên bố đã kiểm tra migration. Nếu dự án có thêm `status`, audit fields, tenant ID hoặc triggers, phải điều chỉnh entity và fixture phù hợp.

Không bắt buộc khai báo `ON DELETE CASCADE` ở FK nếu đang dùng cascade của Hibernate theo thiết kế. Có thể dùng DB cascade khi chủ động quản lý semantics, nhưng phải hiểu tương tác với ORM.

## 10. Thiết lập JUnit + PostgreSQL Testcontainers

### 10.1. Dependencies nền tảng

Trong dự án Spring Boot dùng BOM/dependency management tương thích, các dependency chính thường gồm:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-jpa</artifactId>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>

  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Đây là fragment cho **Spring Boot 3.1+ với service connections**, không phải POM hoàn chỉnh. Versions nên do Spring Boot BOM và Testcontainers dependency management tương thích quản lý. Nếu dùng Testcontainers 2.x hoặc Boot phiên bản mới hơn, kiểm tra artifact/module tương ứng của dự án, không sao chép tên artifact máy móc.

Nếu sử dụng `@Container` của JUnit extension thay vì Spring-managed container, cần test scope dependency `org.testcontainers:junit-jupiter` (và cấu hình lifecycle tương ứng). Ví dụ bên dưới chủ động dùng container bean để gắn lifecycle với Spring context.

### 10.2. Test configuration cấp PostgreSQL

~~~java
package com.example.orders.testsupport;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Với Spring Boot service-connection support phù hợp, container được quản lý trong Spring test context và JDBC connection details được cung cấp cho datasource. Cần Docker runtime chạy được trong CI.

**Điều kiện thực tế:** application phải có schema/migration phù hợp; Testcontainers chỉ khởi động PostgreSQL, không tự tạo bảng `orders`/`order_items` theo yêu cầu nghiệp vụ. Nếu `@DataJpaTest` khởi động embedded DB theo cấu hình hiện hành, yêu cầu `@AutoConfigureTestDatabase(replace = NONE)` để không thay datasource PostgreSQL đang được cung cấp.

### 10.3. Không dùng database nhúng làm oracle cho mọi mapping

H2 có thể bỏ sót khác biệt PostgreSQL:

- `UUID`, native enum, JSONB, arrays.
- Constraint và index semantics.
- Collation và case sensitivity.
- Transaction isolation, locking.
- Generated IDs và dialect-specific DDL.
- Flush order và constraint behavior liên quan FK.

Khi mục tiêu của bài là **orphan deletion, owning side, SQL và commit behavior trên database production**, PostgreSQL Testcontainers thường phù hợp hơn.

## 11. Test cascade PERSIST: parent mới tạo children thật

### 11.1. JPA slice test

~~~java
package com.example.orders.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.orders.testsupport.PostgresIntegrationConfig;
import jakarta.persistence.EntityManager;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresIntegrationConfig.class)
class OrderCascadeIT {

    @Autowired EntityManager entityManager;

    @Test
    void persistParentAlsoPersistsOwnedItems() {
        UUID orderId = UUID.randomUUID();
        UUID firstItemId = UUID.randomUUID();
        UUID secondItemId = UUID.randomUUID();

        OrderEntity order = new OrderEntity(
                orderId, "it-" + UUID.randomUUID());

        order.addItem(new OrderItemEntity(
                firstItemId, "BOOK-001", 2));
        order.addItem(new OrderItemEntity(
                secondItemId, "BOOK-002", 1));

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        OrderEntity loaded =
                entityManager.find(OrderEntity.class, orderId);

        assertThat(loaded).isNotNull();
        assertThat(loaded.getItems())
                .extracting(OrderItemEntity::getSku)
                .containsExactlyInAnyOrder("BOOK-001", "BOOK-002");

        assertThat(entityManager.find(
                OrderItemEntity.class, firstItemId)).isNotNull();
        assertThat(entityManager.find(
                OrderItemEntity.class, secondItemId)).isNotNull();
    }
}
~~~

### 11.2. Test này xác minh gì?

- `cascade=PERSIST` nằm trong `CascadeType.ALL` cho phép persist children khi persist parent.
- Owning side (`OrderItemEntity.order`) và FK mapping tương thích.
- SQL insert đã được gửi khi flush, và có thể load lại sau clear.
- Hai rows item tồn tại trong PostgreSQL **bên trong transaction test**.

Điều chưa chứng minh: dữ liệu đã commit vĩnh viễn, controller có gọi service đúng, Kafka đã nhận event hoặc các rows còn tồn tại sau khi `@DataJpaTest` rollback.

### 11.3. Test dễ sai

~~~java
entityManager.persist(order);
assertThat(order.getItems()).hasSize(2);
~~~

Test này có thể pass ngay cả khi `cascade=PERSIST` bị bỏ khỏi mapping vì collection đã có hai Java objects. Hãy flush, clear và query lại, hoặc dùng DB query theo IDs để xác minh.

## 12. Test orphanRemoval: bỏ một item không xóa cả order

### 12.1. Ca cần bảo vệ

Given một order có item A và B, When service xóa A khỏi order, Then:

- Order vẫn tồn tại.
- Item A không còn ở database sau flush/commit.
- Item B vẫn tồn tại và thuộc đúng order.
- Không xóa dữ liệu của order khác.
- Những thay đổi này nằm trong transaction phù hợp.

### 12.2. JPA slice test

~~~java
@Test
void removingOwnedItemDeletesItsRow() {
    UUID orderId = UUID.randomUUID();
    UUID removedId = UUID.randomUUID();
    UUID keptId = UUID.randomUUID();

    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());
    order.addItem(new OrderItemEntity(removedId, "A", 1));
    order.addItem(new OrderItemEntity(keptId, "B", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity managed =
            entityManager.find(OrderEntity.class, orderId);

    OrderItemEntity itemToRemove = managed.getItems().stream()
            .filter(item -> item.getId().equals(removedId))
            .findFirst()
            .orElseThrow();

    managed.removeItem(itemToRemove);
    entityManager.flush();
    entityManager.clear();

    assertThat(entityManager.find(
            OrderItemEntity.class, removedId)).isNull();

    assertThat(entityManager.find(
            OrderItemEntity.class, keptId)).isNotNull();

    assertThat(entityManager.find(
            OrderEntity.class, orderId)).isNotNull();
}
~~~

Đoạn này là **method bổ sung vào lớp test có `EntityManager`** ở mục 11, không phải Java class độc lập.

### 12.3. Vì sao phải flush và clear?

Nếu chỉ assert:

~~~java
assertThat(managed.getItems()).hasSize(1);
~~~

bạn đang xem object graph vừa sửa. Ngay cả khi orphanRemoval bị cấu hình sai, phép assert này vẫn có thể pass. `flush` buộc ORM phát SQL cần thiết; `clear` làm các lần `find` tiếp theo đọc lại theo database thay vì nhận ngay managed object cũ.

Tuy nhiên, trong một test `@DataJpaTest` mặc định rollback, query sau `flush/clear` vẫn diễn ra trong transaction test. Nó chứng minh **trạng thái trong transaction sau SQL**, không chứng minh commit cross-request.

### 12.4. Điều gì nếu bỏ `orphanRemoval=true`?

Nếu mapping có `cascade=ALL` nhưng không có `orphanRemoval`, việc remove item khỏi collection **không tự động có semantics xóa child row**. Nếu helper còn đặt `item.order=null` mà cột `order_id` là `NOT NULL`, ORM có thể cố UPDATE FK thành NULL và database báo lỗi. Chi tiết phụ thuộc owning side/provider/mapping, nhưng điểm cốt lõi: **cascade REMOVE không phải orphan removal**.

Cần một test âm hoặc kiểm tra mapping thực thay vì giả định collection.remove luôn tạo DELETE.

## 13. Test CascadeType.REMOVE: xóa aggregate, không xóa shared entity

### 13.1. Xóa order và owned items

~~~java
@Test
void removingParentRemovesAllOwnedItems() {
    UUID orderId = UUID.randomUUID();
    UUID itemId = UUID.randomUUID();

    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());
    order.addItem(new OrderItemEntity(itemId, "BOOK-001", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity managed =
            entityManager.find(OrderEntity.class, orderId);
    entityManager.remove(managed);
    entityManager.flush();
    entityManager.clear();

    assertThat(entityManager.find(
            OrderEntity.class, orderId)).isNull();
    assertThat(entityManager.find(
            OrderItemEntity.class, itemId)).isNull();
}
~~~

Với `CascadeType.ALL` trên order → items và mapping ownership phù hợp, test xác minh ORM remove parent và children. Không dùng cascade REMOVE lên customer hay product mà order chỉ tham chiếu.

### 13.2. Nếu child được nhiều parent sử dụng?

Quan hệ shared ownership có semantics khác. Ví dụ `ProductEntity` liên quan tới nhiều orders. Xóa order **không được** xóa catalog product. Khi test, tạo product dùng chung bởi hai orders, xóa một order rồi xác minh product và order còn lại vẫn tồn tại.

Đây là loại regression test có giá trị cao: một `cascade=ALL` được thêm sai chỗ có thể gây data loss hoặc foreign key violation trong production.

### 13.3. FK cascade dưới DB khác Hibernate cascade

Nếu schema khai báo:

~~~sql
FOREIGN KEY (order_id)
REFERENCES orders(id)
ON DELETE CASCADE
~~~

database có thể xóa child rows khi parent row bị xóa trực tiếp. Điều này không chứng minh Hibernate cascade được khai báo đúng; ngược lại, Hibernate có thể quản lý remove entities ngay cả khi DB FK không có `ON DELETE CASCADE`.

Nếu sản phẩm dùng cả hai cơ chế, cần kiểm tra chúng phối hợp an toàn khi persistence context chứa child đã loaded. Đừng suy luận trạng thái object Java chỉ từ việc PostgreSQL đã xóa row.

## 14. Session boundary: tái hiện LazyInitializationException đúng cách

### 14.1. Test không nên bị che bởi `@DataJpaTest` transaction

Trong `@DataJpaTest`, test method thường được chạy trong test-managed transaction và entity vẫn managed. Khi truy cập `order.getItems()`, Hibernate có thể lazy load thành công; test đó **không mô phỏng** tình huống controller deserialize/serialize sau service transaction.

Để tái hiện boundary ngay trong repository test, hãy:

1. Persist fixture, flush, clear.
2. Load lại order với lazy collection chưa initialize.
3. Kiểm tra collection chưa initialize mà không duyệt.
4. Detach entity hoặc đóng context thích hợp.
5. Truy cập collection và kiểm tra lazy loading không còn khả dụng.

### 14.2. Ví dụ kiểm tra detached lazy collection

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.hibernate.Hibernate;
import org.hibernate.LazyInitializationException;

@Test
void lazyItemsCannotBeLoadedAfterDetach() {
    UUID orderId = UUID.randomUUID();
    OrderEntity order = new OrderEntity(
            orderId, "it-" + UUID.randomUUID());

    order.addItem(new OrderItemEntity(
            UUID.randomUUID(), "BOOK-001", 1));

    entityManager.persist(order);
    entityManager.flush();
    entityManager.clear();

    OrderEntity loaded =
            entityManager.find(OrderEntity.class, orderId);

    assertThat(Hibernate.isInitialized(
            loaded.getItems())).isFalse();

    entityManager.detach(loaded);

    assertThatThrownBy(() -> loaded.getItems().size())
            .isInstanceOf(LazyInitializationException.class);
}
~~~

Đây là test cho Hibernate-specific behavior với mapping lazy và không có fetch graph/initializer khác đã chạm collection. Tùy provider/config/version, exact exception/wrapper có thể khác; nếu đổi ORM provider, phải thay test assertion cho phù hợp.

**Điểm học:** test này mô phỏng detached boundary. Nó **không thay thế** full API test vì controller/service serialization và OSIV cần được kiểm tra riêng.

### 14.3. Khi không xuất hiện LazyInitializationException

Nếu collection đã được initialize trước detach:

~~~java
loaded.getItems().size(); // initialize khi entity còn managed
entityManager.detach(loaded);
int size = loaded.getItems().size(); // Có thể đọc được.
~~~

Đó không phải bằng chứng session boundary không quan trọng. Nó chỉ cho thấy dữ liệu cần đọc đã ở trong bộ nhớ. Nếu muốn kiểm tra lazy behavior, cần đảm bảo relation thật sự chưa được initialize trước detach.

### 14.4. Đừng cố “sửa” bằng `Hibernate.initialize` ở mọi nơi

Một workaround:

~~~java
Hibernate.initialize(order.getItems());
return order;
~~~

có thể làm một API hết lỗi nhưng không bảo đảm query graph tối ưu, API DTO ổn định hoặc không có lazy relationship khác bị Jackson truy cập. Nếu use case cần order details, hãy mô tả fetch plan rõ và trả DTO trong transaction.

## 15. Full integration test API → service → session → PostgreSQL

### 15.1. Ranh giới cần bảo vệ

Một bài `@DataJpaTest` có thể xác minh mapping, cascade và orphan delete nhưng không bảo vệ hoàn toàn:

- `@Transactional` đặt ở method service đúng chỗ.
- Controller có gọi service qua Spring proxy không.
- OSIV có che lazy loading hay không.
- JSON serialization chạy sau khi service method hoàn tất.
- Transaction thực sự commit trước khi HTTP operation được xem là thành công.
- Validation/security mapping của request.
- Side effects outbox hoặc messaging nếu yêu cầu có.

Với rủi ro đó, cần bài full integration test dùng `@SpringBootTest` và cơ sở dữ liệu thật.

### 15.2. Service tạo order và xóa item

~~~java
@Service
public class OrderCommandService {

    private final OrderRepository orders;

    public OrderCommandService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID create(String clientOrderId,
                       List<NewItemCommand> newItems) {
        OrderEntity order = new OrderEntity(
                UUID.randomUUID(), clientOrderId);

        for (NewItemCommand cmd : newItems) {
            order.addItem(new OrderItemEntity(
                    UUID.randomUUID(), cmd.sku(), cmd.quantity()));
        }

        orders.save(order);
        return order.getId();
    }

    @Transactional
    public void removeItem(UUID orderId, UUID itemId) {
        OrderEntity order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        OrderItemEntity item = order.getItems().stream()
                .filter(i -> i.getId().equals(itemId))
                .findFirst()
                .orElseThrow(() -> new ItemNotFoundException(itemId));

        order.removeItem(item);
        // Managed aggregate; Hibernate dirty-checks on flush.
    }
}
~~~

`NewItemCommand`, domain exceptions, repository và imports là các thành phần giả định của ứng dụng. Cần đảm bảo method được gọi qua Spring proxy; tự gọi `this.removeItem(...)` từ một method khác trên cùng instance có thể không kích hoạt transaction advice như mong muốn.

Nếu có concurrency hoặc optimistic locking, thêm `@Version` và test concurrent update; nếu một order bị sửa song song, chỉ relying on orphan removal không tránh được lost update.

### 15.3. GET endpoint trả DTO thay vì entity

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderQueryController {

    private final OrderQueryService queries;

    public OrderQueryController(OrderQueryService queries) {
        this.queries = queries;
    }

    @GetMapping("/{id}")
    public OrderDetailsView details(@PathVariable UUID id) {
        return queries.getDetails(id);
    }
}
~~~

Controller trả DTO đã được map trong `OrderQueryService.getDetails` có `@Transactional(readOnly=true)` ở mục 5. Khi OSIV tắt, Jackson không cần Hibernate Session để serialize DTO.

### 15.4. Test fixture commit trước request

Một lựa chọn để tạo dữ liệu đã commit trong test không dùng `@Transactional` trên test method là `TransactionTemplate`:

~~~java
@Autowired TransactionTemplate transactions;
@Autowired OrderRepository orders;

UUID seedOrder() {
    return transactions.execute(status -> {
        OrderEntity order = new OrderEntity(
                UUID.randomUUID(), "it-" + UUID.randomUUID());

        order.addItem(new OrderItemEntity(
                UUID.randomUUID(), "BOOK-001", 2));

        return orders.save(order).getId();
    });
}
~~~

Với `TransactionTemplate.execute(...)`, callback thực thi trong transaction và commit khi thoát thành công (trong trường hợp nó tạo transaction mới theo cấu hình), giúp subsequent HTTP request thấy fixture đã commit. Để bảo đảm, test method không nên nằm trong một transaction bao ngoài mà template chỉ tham gia bằng propagation `REQUIRED`; nếu có transaction sẵn, commit có thể chưa xảy ra cho đến boundary bên ngoài.

Đặt cleanup theo ID, hoặc dùng Testcontainers/schema riêng nếu test phá dữ liệu chung. Đừng dùng `TRUNCATE` toàn bảng khi nhiều suite chạy song song.

### 15.5. Full API test với MockMvc và OSIV off

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = "spring.jpa.open-in-view=false")
@AutoConfigureMockMvc
@Import(PostgresIntegrationConfig.class)
class OrderDetailsApiIT {

    @Autowired MockMvc mvc;
    @Autowired TransactionTemplate transactions;
    @Autowired OrderRepository orders;

    @Test
    void serializesItemsOutsideServiceTransaction() throws Exception {
        UUID orderId = transactions.execute(status -> {
            OrderEntity order = new OrderEntity(
                    UUID.randomUUID(), "it-" + UUID.randomUUID());

            order.addItem(new OrderItemEntity(
                    UUID.randomUUID(), "BOOK-001", 2));

            return orders.save(order).getId();
        });

        mvc.perform(get("/api/orders/{id}", orderId))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.orderId")
                        .value(orderId.toString()))
                .andExpect(jsonPath("$.items[0].sku")
                        .value("BOOK-001"))
                .andExpect(jsonPath("$.items[0].quantity")
                        .value(2));
    }
}
~~~

Ví dụ cần `OrderQueryController`, `OrderQueryService` và DTO ở trên được ứng dụng scan, đủ security context/authorization nếu API bảo vệ. Đây là **MockMvc integration test trên full Spring context**, không phải socket-level HTTP test. Với container/network/TLS behavior, dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` và HTTP client thực.

### 15.6. Tại sao test không nên annotate `@Transactional`?

Nếu test method được `@Transactional`, `MockMvc` thực thi đồng bộ trong cùng thread thường có thể tham gia cùng test-managed transaction. Điều này có thể che việc service transaction chưa commit tại ranh giới request; sau test mọi thứ bị rollback.

Muốn chứng minh **commit sau HTTP operation**, để test method không có transaction bao ngoài, tạo fixture qua transaction độc lập và query kết quả sau request qua transaction/connection khác phù hợp. Với HTTP server trên thread khác, test transaction không tự rollback thao tác của server.

### 15.7. Test xóa item qua API

Một scenario đầy đủ:

~~~text
Given:
  Order O với item A, item B đã commit vào PostgreSQL.
  A/B có UUID riêng và thuộc O.
When:
  DELETE /api/orders/O/items/A.
Then:
  HTTP trả status theo hợp đồng (ví dụ 204).
  Query DB độc lập: item A không còn.
  Item B vẫn tồn tại và order O vẫn tồn tại.
  Không xóa item thuộc order khác.
Finally:
  Cleanup O, B và dữ liệu fixture do test sở hữu.
~~~

Khi controller chỉ gọi service và trả 204, DB assert theo UUID mới chứng minh orphan removal chạy thật. Assertion HTTP status riêng lẻ không đủ.

## 16. Transaction rollback, flush và dữ liệu đã commit

### 16.1. `@DataJpaTest` thường rollback cuối method

~~~java
@DataJpaTest
class RepositoryIT {

    @Test
    void testMapping() {
        // Test-managed transaction được tạo.
        // SQL có thể flush.
        // Sau method, transaction thường rollback.
    }
}
~~~

Đây là một ưu điểm để tránh nhiễm dữ liệu giữa test khi các thao tác nằm trọn trong transaction. Nhưng không tự đảm bảo các side effects khác cũng rollback:

- Kafka producer đã gửi record.
- Consumer ở thread khác đã ghi DB qua transaction riêng.
- HTTP client đã gọi provider.
- Service dùng `REQUIRES_NEW` đã commit một transaction độc lập.
- Database sequence/counter ngoài transaction có semantics riêng tùy DB.
- Một background job đã dùng fixture sau khi nó commit.

### 16.2. Phân biệt ba assertion

| Assertion | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| `order.getItems().size()==1` | Collection Java đang có 1 item | DB đã xóa item |
| `flush; clear; find(itemId)==null` trong test-managed transaction | ORM thực hiện SQL tạo trạng thái không có item trong transaction | Row đã bị xóa và commit ngoài test |
| Kết thúc service/API, connection/transaction độc lập query không thấy item | Dữ liệu đã commit theo boundary và isolation mong đợi | Kafka/HTTP side effects đã hoàn tất |

Nên chọn loại assertion phù hợp với bài học và không “thổi phồng” bằng chứng của test.

### 16.3. Khi orphan delete gặp lỗi constraint

Giả sử item còn được một row khác tham chiếu bằng FK. Orphan removal có thể gây `DataIntegrityViolationException` hoặc exception Hibernate/JPA tương ứng khi flush. Sau PostgreSQL constraint violation, transaction có thể ở trạng thái aborted: không tiếp tục chạy query như thể transaction vẫn bình thường. Trong một test âm, expect error rồi để rollback hoàn tất; muốn xác minh trạng thái sau rollback, tạo transaction/connection độc lập.

### 16.4. Flush order và constraints

Hibernate có thể sắp xếp INSERT/UPDATE/DELETE actions theo chiến lược ActionQueue để giữ tính nhất quán. Đừng giả định Java statement order luôn chính là SQL order. Nếu constraint yêu cầu một thứ tự xóa/insert đặc biệt, test với PostgreSQL thật và xem SQL/constraint evidence. Khi cần, thiết kế aggregate mutation hoặc explicit flush boundary có chủ đích, nhưng không đặt `flush` khắp business service chỉ để che mapping sai.

## 17. Quản lý session trong môi trường bất đồng bộ

### 17.1. JPA EntityManager thường gắn với thread/transaction

JPA/Hibernate Session **không phải thành phần thread-safe** để chia sẻ tự do qua các thread. Trong Spring, transaction/persistence context thường được bind theo thread khi dùng JDBC/JPA transaction management.

Ví dụ:

~~~java
@Transactional(readOnly = true)
public OrderEntity loadEntity(UUID id) {
    return repository.findById(id).orElseThrow();
}
~~~

Nếu gửi entity này sang một `@Async` method hoặc Kafka listener chạy thread khác, lazy association có thể không còn session phù hợp. Không truyền managed entity như một object “có thể tự truy vấn DB ở mọi thread”.

### 17.2. Cách truyền dữ liệu an toàn hơn

- Truyền **ID** và để consumer/job mở transaction riêng rồi truy vấn lại những gì nó cần.
- Truyền **immutable DTO/event payload** được tạo đầy đủ bên trong transaction service.
- Không gửi Hibernate proxy hoặc bidirectional entity graph vào message payload.
- Đặt idempotency/correlation ID rõ ràng để xử lý retry và duplicate delivery.

~~~text
HTTP service transaction:
  Load order → map OrderCreatedEvent(orderId, clientOrderId)
  Write order + outbox within transaction
  Commit

Publisher:
  Read committed outbox
  Send serialized DTO/event to Kafka

Consumer transaction:
  Receive event → load own aggregate by ID
  Update DB → commit
  Acknowledge offset according to policy
~~~

Lazy loading không nên là cơ chế giao tiếp ngầm giữa các boundary này.

### 17.3. Test Messaging vẫn cần database fixture đã commit

Nếu test tạo Order trong transaction chưa commit rồi gửi Kafka event, consumer ở transaction khác không thể mặc định thấy row. Điều này là lỗi fixture/transaction boundary, không phải Hibernate “chưa load lazy”.

Quy trình:

1. Tạo fixture.
2. Commit fixture.
3. Xác nhận consumer readiness nếu kịch bản cần.
4. Publish event riêng.
5. Await state cuối bằng polling có deadline.
6. Assert chỉ row/event của test.
7. Cleanup theo quyền sở hữu.

## 18. Concurrency và optimistic locking

Lazy loading/cascade/orphan removal cũng tương tác với concurrent edits. Hai requests có thể cùng đọc order rồi mỗi request xóa/thêm một item. Nếu hệ thống không định nghĩa conflict policy, request sau có thể ghi đè hoặc bỏ sót thay đổi của request trước.

### 18.1. Dùng `@Version` khi aggregate cần conflict detection

~~~java
@Version
@Column(name = "version", nullable = false)
private long version;
~~~

Thêm cột `version` vào schema/migration và test một tình huống cập nhật đồng thời qua **hai persistence contexts/transactions độc lập**.

Đừng tạo hai Java variables trỏ tới cùng managed instance trong một transaction rồi tuyên bố đã test concurrency. Cần hai transactions/connections có thể xung đột thực, đồng bộ bằng barriers/latches có timeout và xử lý cleanup sau khi test kết thúc.

### 18.2. Câu hỏi đúng khi xóa line item đồng thời

- Nếu hai clients cùng xóa item A thì request thứ hai trả 404, 204 idempotent hay conflict?
- Nếu một client xóa A, client khác đổi quantity của A thì optimistic locking phát hiện ra sao?
- Nếu xóa order khi consumer đang xử lý event liên quan thì FK/transaction behavior thế nào?
- Nếu hai clients cùng thêm item có cùng SKU thì constraint/business rule nào bảo vệ?

Một test orphanRemoval đơn giản chưa chứng minh những policy này. Bổ sung concurrency tests **khi đó là rủi ro nghiệp vụ thực**.

## 19. Spring TestContext cache và Testcontainers lifecycle

### 19.1. Cache context khác lifecycle container

Spring TestContext có thể cache `ApplicationContext` qua nhiều lớp. Nếu PostgreSQL container do JUnit `@Container static` quản lý theo **class** bị stop khi class kết thúc, một context cache giữ `DataSource` có thể trỏ vào container đã ngừng.

~~~text
Test class A:
  PostgreSQL container start
  Spring context A load, DataSource → mapped port P
  Test A complete
  JUnit extension stop container

Test class B:
  Spring context cache hit
  DataSource vẫn trỏ P
  Query → Connection refused
~~~

Không “chữa” bằng sleep. Cần đồng bộ lifecycle: container sống tối thiểu bằng context dùng nó, hoặc context bị đóng/tạo mới khi dependency thực sự đổi.

### 19.2. Chiến lược lifecycle phù hợp

- **Spring-managed container bean** với `@ServiceConnection` ở hệ Spring Boot hỗ trợ: container lifecycle gắn với context đang sử dụng.
- **Singleton per-JVM** nếu test infrastructure chủ động giữ container xuyên các lớp và có cleanup khi process kết thúc.
- **Per-class container + context riêng** nếu test cần database sạch/khác biệt từng lớp; chấp nhận startup cost.
- **Schema/database riêng** cho test phá data hoặc migration nếu shared container không bảo đảm isolation.

Không thêm `@DirtiesContext` chỉ để dọn order row: annotation này đóng Spring context chứ không tự xóa data trong một container còn sống. Tương tự, không tạo profile/property khác nhau cho mỗi class chỉ để “ép” cache miss nếu thật ra vấn đề là fixture.

### 19.3. Test tốc độ không thể hy sinh semantics

Có thể reuse PostgreSQL và Spring context cho suite lớn, nhưng mỗi bài test phải dùng `clientOrderId`, `orderId` và `itemId` riêng. Không để test A tạo customer chung rồi test B xóa customer, cũng không `TRUNCATE` bảng dùng chung khi chạy song song.

## 20. Chẩn đoán SQL và số query trong integration test

### 20.1. Bật SQL log có chủ đích

Với Hibernate/Spring Boot, có thể cấu hình trong test:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Tên logger bind parameters phụ thuộc phiên bản Hibernate; ví dụ trên phù hợp với Hibernate 6.x thông dụng. Không bật TRACE bind parameters bừa bãi trong CI production-like nếu có password, token hoặc dữ liệu nhạy cảm: chúng có thể xuất hiện trong log.

### 20.2. Đo query count thay vì chỉ đo thời gian

Một test performance regression có thể dùng Hibernate `Statistics`:

~~~java
SessionFactory sessionFactory =
        entityManager.getEntityManagerFactory()
                .unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

List<OrderEntity> orders = repository.findAll();
orders.forEach(o -> o.getItems().size());

long queries = statistics.getPrepareStatementCount();
~~~

**Giới hạn:** thống kê này ở scope SessionFactory dùng chung; khi các tests chạy song song hoặc có background work, số query có thể bị nhiễu. Nó cũng phụ thuộc vào config `hibernate.generate_statistics` và không phải lúc nào là số query logic của một request duy nhất.

Chọn cách đo không gây false failure: chạy test tuần tự, instrument datasource/request scope, hoặc dùng SQL proxy dành riêng cho test khi cần. Dùng fixture từ vài chục orders để N+1 có thể xuất hiện.

### 20.3. Đọc log theo mục tiêu

| Quan sát | Câu hỏi |
| --- | --- |
| SQL SELECT sau service return | Có OSIV/serialization đang lazy load không? |
| 1 SELECT orders + N SELECT order_items | Có N+1 không? |
| DELETE item sau collection.remove | Có orphan removal đúng không? |
| UPDATE `order_id = null` | Mapping/orphanRemoval/owning side có sai không? |
| INSERT item thiếu `order_id` | Helper hai phía có được gọi không? |
| Exception khi flush | FK/unique constraint hay lifecycle sai? |
| Test pass trước flush, fail sau flush | Assertion trước đó chỉ quan sát state in-memory? |
| Context load lặp nhiều lần | Test customizers/profiles/cache/container lifecycle có thay đổi? |

Không chỉ nhìn `BUILD SUCCESS` rồi kết luận ORM mapping đúng. Với integration test, báo cáo phải cho thấy **đúng kịch bản và đúng boundary đã chạy**.

## 21. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/sửa |
| --- | --- | --- |
| `LazyInitializationException` khi trả JSON | Entity detached, collection chưa load | Map DTO trong transaction, fetch plan phù hợp; test OSIV off |
| DataJpaTest pass nhưng API lỗi lazy | Test context/transaction còn mở | Full API IT qua service boundary |
| Collection.remove pass nhưng DB còn item | Thiếu orphanRemoval/owning-side update/flush | Flush, clear, query lại ID thật |
| Xóa order làm mất customer | Cascade REMOVE đặt sai quan hệ shared | Bỏ cascade REMOVE, test shared entity survival |
| Save parent không insert children | Không cascade PERSIST hoặc quên set owning side | Test flush/clear và FK |
| Test chỉ thấy items khi gọi getter | Lazy loading đang diễn ra | Dùng fetch graph, test N+1 |
| N+1 khi list orders | Fetch plan không phù hợp | Projection, batching, fetch join có kiểm soát |
| `MultipleBagFetchException` | Fetch nhiều bag collections cùng lúc | Tách query/fetch plan, không join vô hạn |
| JSON serialization vòng lặp | Trả entity bidirectional trực tiếp | Map DTO, không serialize entity graph |
| Constraint violation sau flush | SQL mới chạy, FK/unique/order chưa đúng | Sửa mapping và test PostgreSQL thật |
| Query vẫn thấy entity đã xóa | Persistence context cache/chưa flush | Flush/clear và đọc DB phù hợp |
| API test rollback giả | `@Transactional` ở JUnit test che commit | Tạo fixture commit; không bọc request trong tx test |
| CI class B connection refused | Spring context reuse datasource tới container dừng | Điều chỉnh container/context lifecycle |
| Test suite flaky khi parallel | Shared fixture, truncate, static mutable data | UUID riêng, cleanup theo owner |
| `@Version` không phát hiện conflict | Test không dùng transactions độc lập hoặc mapping sai | Dùng two-transaction test có barrier |
| Lazy query trong Kafka consumer lỗi | Entity mang từ HTTP thread sang consumer | Chuyển ID/DTO, mở transaction riêng |

## 22. Các phản mẫu cần tránh

### 22.1. Trả JPA entity trực tiếp từ REST controller

Entity graph có quan hệ lazy, bidirectional và annotation phục vụ persistence chứ không phải API contract. Jackson có thể vô tình duyệt tất cả associations, kích hoạt query, gặp session boundary hoặc lộ field nhạy cảm.

**Thay thế:** DTO/projection được xây dựng theo use case trong transaction, API contract độc lập với entity model.

### 22.2. Bật EAGER cho mọi quan hệ để hết lazy exception

Điều này có thể tăng số query và lượng dữ liệu không cần thiết. Khi cần một graph cụ thể, dùng fetch graph/query/projection phù hợp thay vì thay global mapping chỉ vì một controller lỗi.

### 22.3. Thêm `@Transactional` vào mọi test

Transaction của test có thể che service commit boundary và giữ persistence context mở. Dùng test-managed transaction cho repository mapping tests khi hợp lý; với API/async/commit tests, kiểm tra trạng thái sau transaction thực.

### 22.4. Dùng `@DirtiesContext` để dọn dữ liệu

Đóng Spring context không nhất thiết xóa rows trong PostgreSQL. Dọn theo UUID/ownership, rollback đúng boundary, hoặc cấp database riêng cho test cần phá dữ liệu.

### 22.5. `cascade = ALL` trên mọi quan hệ

Cascade REMOVE trên shared entity có thể làm mất dữ liệu hoặc gây FK violation. Chỉ cascade theo aggregate ownership.

### 22.6. Dùng orphanRemoval như cơ chế delete của entity độc lập

Orphan removal diễn đạt **composition ownership**, không thay thế domain deletion policy cho các entities chia sẻ giữa nhiều parents.

### 22.7. Gọi collection setter thay vì mutate managed collection có kiểm soát

Với Hibernate collection có orphanRemoval, việc thay hẳn field bằng một `new ArrayList` có thể tạo lỗi kiểu “collection with cascade=all-delete-orphan was no longer referenced” hoặc khiến provider không track graph như kỳ vọng.

Giữ collection nội bộ, cung cấp `addItem`/`removeItem`/`replaceItems` có controlled semantics; `replaceItems` nên áp dụng diff trên collection managed, không gán lại reference tùy tiện.

### 22.8. Assert object graph mà không kiểm tra SQL

`order.getItems().hasSize(1)` sau remove chỉ quan sát Java list. Với yêu cầu database, cần flush/clear/query lại hoặc kiểm tra state sau commit từ transaction độc lập.

### 22.9. Để println/debugger vô tình initialize association

IDE debugger, logging, Lombok `toString`, JSON serialization hoặc custom `equals` có thể duyệt lazy collection; khi test sau đó kiểm tra `Hibernate.isInitialized`, kết quả không còn phản ánh ban đầu.

### 22.10. Giả định database ON DELETE CASCADE đồng nghĩa Hibernate orphanRemoval

Hai cơ chế chạy ở tầng khác nhau. Test riêng đúng behavior cần bảo vệ và xử lý persistence context stale khi dùng native SQL hoặc DB trigger.

## 23. Bài tập thực hành

### Bài 1 — Phân biệt lazy boundary

Một `@DataJpaTest` gọi repository, lấy order rồi truy cập `order.getItems().size()` thành công. API production trả entity trực tiếp và gặp `LazyInitializationException`.

**Câu hỏi:** vì sao test xanh? Viết ra một test khác để phát hiện lỗi.

**Gợi ý:** test-managed transaction/persistence context vẫn mở. Tạo entity, flush/clear, load lazy relation rồi detach và truy cập; hoặc full API test với `spring.jpa.open-in-view=false`, trả DTO sau service transaction.

### Bài 2 — Cascade sai aggregate ownership

`OrderEntity` có:

~~~java
@ManyToOne(cascade = CascadeType.ALL)
private ProductEntity product;
~~~

Khi xóa một order, một product đang được ba orders khác dùng bị xóa hoặc gây FK violation.

**Câu hỏi:** mapping này sai ở đâu? Test regression tối thiểu cần gì?

**Gợi ý:** product là shared aggregate, không thuộc vòng đời của order. Bỏ cascade REMOVE/ALL, tạo product với hai orders, xóa một order rồi kiểm tra product và order còn lại.

### Bài 3 — Orphan removal và owning side

Mapping `@OneToMany(mappedBy="order", orphanRemoval=true)`, helper chỉ gọi `items.remove(item)` mà không `item.setOrder(null)`.

**Câu hỏi:** vì sao object graph trở nên bất nhất? Nên thiết kế helper ra sao?

**Gợi ý:** `@ManyToOne` là owning side của FK. Cập nhật hai phía, dùng managed collection, flush/clear/query lại để xác minh DELETE mong muốn.

### Bài 4 — False positive vì chưa flush

Test:

~~~java
OrderEntity o = new OrderEntity(UUID.randomUUID(), "x");
o.addItem(new OrderItemEntity(UUID.randomUUID(), "SKU", 1));
entityManager.persist(o);
assertThat(o.getItems()).hasSize(1);
~~~

**Câu hỏi:** có chứng minh cascade persist và FK đúng không? Cần thêm thao tác gì?

**Gợi ý:** chưa. `flush` để SQL chạy, `clear` để thoát identity map, load lại order/items hoặc query IDs thực.

### Bài 5 — Orphan removal khác cascade REMOVE

Cấu hình `cascade = {PERSIST, REMOVE}` nhưng `orphanRemoval = false`. Test xóa item khỏi collection và mong PostgreSQL xóa row.

**Câu hỏi:** kỳ vọng này có được bảo đảm không?

**Gợi ý:** không. Cascade REMOVE liên quan remove parent, không tự xóa child khi chỉ bỏ khỏi collection. Xác định semantics cần dùng orphanRemoval hoặc explicit child delete.

### Bài 6 — N+1 ở endpoint danh sách

Một API trả 150 orders, mỗi order có items. Logger thấy 1 query orders và 150 queries items.

**Câu hỏi:** vì sao chỉ test một order khó thấy vấn đề, và hai giải pháp thực tế là gì?

**Gợi ý:** N+1 phụ thuộc N; dùng fixture nhiều orders, đo query count; cân nhắc query DTO projection, batch fetching hoặc two-phase fetch khi có pagination.

### Bài 7 — Test transaction chưa commit

Một test `@Transactional` gọi MockMvc POST tạo order, query repository thấy row, rồi test rollback. Nhóm kết luận endpoint commit thành công.

**Câu hỏi:** kết luận nào chưa được chứng minh? Cách viết lại?

**Gợi ý:** test có thể đang dùng transaction do JUnit tạo. Để test không có transaction bao ngoài, gửi request rồi kiểm tra database qua transaction độc lập; fixture/cleanup theo ID.

### Bài 8 — Truyền entity sang Kafka listener

HTTP handler tạo Order rồi publish một object entity `OrderEntity` vào queue nội bộ; worker ở thread khác truy cập lazy items và lỗi.

**Câu hỏi:** thay đổi thiết kế nào phù hợp hơn?

**Gợi ý:** publish DTO/event có IDs và fields cần thiết hoặc chỉ order ID; worker mở transaction riêng và load graph theo nhu cầu.

### Bài 9 — Hai transaction thay đổi một order

Client A và B cùng load order version 1. A xóa item A; B đổi quantity item B. B commit sau A.

**Câu hỏi:** những lỗi lost update hoặc stale state nào có thể xảy ra? Test như thế nào?

**Gợi ý:** cần hai persistence contexts/transactions độc lập và concurrency control rõ (`@Version`/locking). Assert policy conflict/merge và database state sau hai operations.

### Bài 10 — Debug CI chỉ lỗi khi chạy toàn suite

`OrderCascadeIT` chạy riêng xanh, chạy sau một lớp khác thì `Connection refused`. Suite dùng static `@Container` và Spring TestContext cache.

**Câu hỏi:** cần kiểm tra hai lifecycle nào, và cách sửa có thể là gì?

**Gợi ý:** PostgreSQL container theo class vs Spring context cache theo JVM; container có thể dừng trước khi cached datasource hết sống. Gắn container với Spring context hoặc giữ singleton per-JVM, hoặc tạo context mới đúng boundary.

## 24. Checklist review integration test Persistence/ORM

- [ ] Biết entity đang transient, managed, detached hay removed tại từng điểm quan sát.
- [ ] Biết transaction nào được tạo bởi test và transaction nào thuộc service/application.
- [ ] Đã phân biệt flush với commit; test không tuyên bố persistence committed chỉ từ `flush`.
- [ ] Với mapping/cascade/orphan removal, có `flush`/`clear` hoặc DB probe phù hợp.
- [ ] Test có PostgreSQL thật khi hành vi phụ thuộc FK, constraint, dialect hoặc transaction.
- [ ] Schema được tạo bởi migration tương thích với application, không che lỗi bằng test-only DDL.
- [ ] Quan hệ LAZY/EAGER được cấu hình có chủ đích, không dựa hoàn toàn vào defaults.
- [ ] `@ManyToOne` không vô tình EAGER khi rủi ro N+1/graph lớn.
- [ ] Không trả entity graph trực tiếp trong API khi contract cần DTO.
- [ ] Nếu OSIV bật/tắt, test phản ánh rõ policy và boundary cần bảo vệ.
- [ ] Fetch plan được chọn theo use case, tránh collection fetch join + pagination thiếu kiểm soát.
- [ ] Không dùng `CascadeType.ALL` từ aggregate sang entity shared có vòng đời độc lập.
- [ ] Phân biệt `CascadeType.REMOVE`, `orphanRemoval` và FK `ON DELETE CASCADE`.
- [ ] Bidirectional association helpers giữ owning side và inverse collection nhất quán.
- [ ] Không thay reference Hibernate-managed collection tùy tiện.
- [ ] Negative constraint test không query tiếp trong transaction PostgreSQL đã aborted.
- [ ] Fixture dùng `clientOrderId`, `orderId`, `itemId` riêng; không dựa vào data test khác.
- [ ] Cleanup chỉ tác động dữ liệu của test; không truncate bảng shared khi parallel.
- [ ] API/service test quan sát state sau transaction boundary phù hợp.
- [ ] Async consumer nhận ID/DTO, không dựa vào Hibernate lazy proxy từ thread khác.
- [ ] Nếu kiểm tra N+1, fixture có đủ N và SQL stats không nhiễu bởi test song song.
- [ ] Context cache và Testcontainers lifecycle không để datasource trỏ container đã stop.
- [ ] Concurrency scenario dùng transactions/persistence contexts độc lập.
- [ ] Có log SQL, exception chain, transaction trace và test ID để chẩn đoán khi CI fail.
- [ ] Test không bị pass giả vì assertion chỉ đọc object graph còn managed.

## 25. Tổng kết

**Lazy loading** kiểm soát thời điểm dữ liệu liên quan được tải, nhưng khả năng tải phụ thuộc vào trạng thái entity và persistence context/session còn hiệu lực. **Cascade** truyền các thao tác vòng đời theo quan hệ sở hữu; **orphan removal** diễn đạt việc một owned child bị loại khỏi quan hệ phải được xóa. **Session boundary** và **transaction boundary** khác nhau, và cả hai đều khác với thời điểm HTTP response được serialize hoặc event được consumer xử lý.

Để kiểm thử những cơ chế này đáng tin cậy, không dừng ở assertion trên Java list. Hãy chạy JPA/Hibernate với PostgreSQL thật, **flush rồi clear để quan sát lại state**, kiểm tra đúng FK/row được tạo hoặc xóa, và dùng full integration test khi cần chứng minh commit, service orchestration, API JSON hoặc hành vi messaging.

Một thiết kế bền vững chọn fetch plan theo use case, dùng DTO qua ranh giới API, cascade/orphanRemoval chỉ trong aggregate ownership, giữ fixture có ID riêng và đồng bộ Testcontainers với Spring TestContext. Nhờ đó bộ kiểm thử phát hiện các lỗi ORM thực thay vì xanh giả trong transaction, đồng thời vẫn đủ ổn định và dễ chẩn đoán trong CI.
