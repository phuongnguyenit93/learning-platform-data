# Phạm vi transaction trong test và ứng dụng được gọi

Một test có thể tạo dữ liệu, gọi service, đọc kết quả rồi rollback để không làm bẩn database. Cách làm này rất hữu ích cho kiểm thử tự động, nhưng chỉ an toàn khi nhóm hiểu transaction nào đang bao quanh thao tác và transaction nào thực sự được ứng dụng mở. Nếu test và ứng dụng dùng các transaction khác nhau, rollback của test không nhất thiết hoàn tác được thay đổi do ứng dụng đã commit. Ngược lại, nếu test vô tình bao toàn bộ thao tác ứng dụng trong một transaction chưa commit, test có thể tạo ra hành vi khác với lúc ứng dụng chạy thật.

**Phạm vi transaction** là ranh giới xác định thao tác đọc/ghi database nào thuộc cùng một transaction, ai bắt đầu và kết thúc transaction, transaction có tham gia vào transaction đang tồn tại hay không, và khi nào thay đổi được commit hoặc rollback. Trong kiểm thử, cần phân biệt transaction do framework test quản lý với transaction do service hoặc ứng dụng quản lý.

Bài học này trình bày cách xác định ranh giới transaction giữa test và ứng dụng được gọi, cách transaction propagation ảnh hưởng tới dữ liệu, vì sao rollback ở test có thể không hoàn tác side effect, và cách thiết kế test để kiểm chứng đúng hành vi commit/rollback. Các ví dụ dùng Java, JDBC, JPA và Spring TestContext; nguyên tắc cũng áp dụng cho các framework quản lý transaction khác.

Sau bài học, người học có thể:

- Giải thích transaction boundary và phân biệt test-managed với application-managed transaction.
- Xác định khi nào service tham gia transaction của test và khi nào mở transaction riêng.
- Phân tích tác động của propagation như REQUIRED, REQUIRES_NEW và NESTED.
- Hiểu khác biệt giữa gọi service trực tiếp, gọi qua HTTP và thực thi bất đồng bộ.
- Phân biệt flush với commit và hiểu khả năng nhìn thấy dữ liệu giữa các transaction.
- Thiết kế test rollback, commit và cleanup phù hợp với mục tiêu.
- Phát hiện side effect không được rollback cùng database transaction.
- Kiểm chứng trạng thái database bằng transaction độc lập và bằng chứng có thể truy vết.

## 1. Transaction và ranh giới của nó

### 1.1. Transaction là gì?

Database transaction là một đơn vị công việc gồm một hoặc nhiều thao tác dữ liệu được quản lý như một thể thống nhất. Transaction thường được mô tả bằng các thuộc tính ACID:

- **Atomicity:** các thao tác trong transaction được áp dụng như một đơn vị; khi rollback, các thay đổi thuộc transaction chưa commit được hoàn tác.
- **Consistency:** transaction đưa dữ liệu từ một trạng thái hợp lệ sang trạng thái hợp lệ theo các ràng buộc đã định nghĩa.
- **Isolation:** các transaction đồng thời có mức độ tách biệt theo isolation level của database.
- **Durability:** sau khi commit thành công, thay đổi được database bảo đảm lưu giữ theo cam kết của hệ thống.

Transaction không tự động bao gồm mọi hoạt động xảy ra trong cùng một test method. Nó chỉ bao gồm các thao tác được thực hiện qua tài nguyên và transaction manager thuộc phạm vi đó.

Ví dụ, một transaction có thể gồm:

1. Đọc số dư tài khoản.
2. Kiểm tra số dư đủ điều kiện.
3. Trừ tiền tài khoản nguồn.
4. Cộng tiền tài khoản đích.
5. Ghi lịch sử chuyển khoản.
6. Commit nếu tất cả thao tác thành công.

Nếu thao tác ghi lịch sử thất bại trước commit, các thay đổi số dư trong cùng transaction cần được rollback để tránh trạng thái chỉ trừ tiền mà không cộng tiền.

### 1.2. Transaction boundary

Transaction boundary xác định điểm bắt đầu và kết thúc của transaction:

~~~text
BEGIN TRANSACTION
    read account
    validate balance
    update source account
    update destination account
    insert transfer record
COMMIT
~~~

Nếu có lỗi trước commit:

~~~text
BEGIN TRANSACTION
    read account
    update source account
    update destination account
    insert transfer record -> ERROR
ROLLBACK
~~~

Ranh giới này có thể được quản lý bằng JDBC, JPA, Spring transaction manager hoặc cơ chế của framework khác. Điều quan trọng là xác định chính xác thao tác nào dùng chung transaction và ai chịu trách nhiệm kết thúc nó.

### 1.3. Một test method không đồng nghĩa với một transaction

Một test method có thể:

- Không có transaction nào.
- Chạy trong transaction do test framework mở.
- Gọi một service mở transaction riêng.
- Gọi nhiều service dùng các transaction manager khác nhau.
- Gửi request HTTP tới ứng dụng ở process khác, nơi server mở transaction riêng.
- Gửi message hoặc tạo tác vụ bất đồng bộ chạy ngoài transaction của test.

Do đó, không nên suy luận rằng mọi database write phát sinh trong test đều sẽ được rollback khi test kết thúc.

## 2. Test-managed và application-managed transaction

### 2.1. Test-managed transaction

Test-managed transaction là transaction do framework kiểm thử mở và kết thúc quanh test. Với Spring TestContext Framework, một test method hoặc test class có thể được đánh dấu `@Transactional` để framework quản lý transaction kiểm thử.

Ví dụ:

~~~java
@SpringBootTest
@Transactional
class OrderServiceTest {
    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsOrder() {
        Order order = orderService.createOrder(testCustomer());

        assertNotNull(order.getId());
        assertEquals(1, orderRepository.count());
    }
}
~~~

Trong cấu hình Spring TestContext thông thường, transaction được rollback khi test kết thúc. Điều này giúp test cô lập dữ liệu giữa các lần chạy. Tuy nhiên, việc rollback chỉ tác động tới thay đổi nằm trong transaction test-managed đó.

Cần xác minh test thực sự dùng đúng transaction manager và datasource. Nếu repository hoặc service dùng datasource khác, transaction của test không tự động bao phủ tài nguyên đó.

### 2.2. Application-managed transaction

Application-managed transaction là transaction được mở trong quá trình xử lý nghiệp vụ của ứng dụng, ví dụ thông qua annotation `@Transactional` trên service hoặc bằng API transaction của framework.

~~~java
@Service
public class TransferService {
    @Transactional
    public void transfer(long sourceId, long targetId, BigDecimal amount) {
        accountRepository.debit(sourceId, amount);
        accountRepository.credit(targetId, amount);
        transferRepository.insert(sourceId, targetId, amount);
    }
}
~~~

Transaction của service có thể:

- Tham gia transaction đang tồn tại.
- Mở transaction mới.
- Tạm ngưng transaction hiện tại.
- Dùng savepoint hoặc hành vi lồng nhau nếu nền tảng hỗ trợ.
- Không mở transaction nếu cấu hình propagation yêu cầu không tham gia.

Hành vi thực tế phụ thuộc framework, transaction manager, datasource và cách gọi method.

### 2.3. So sánh hai loại transaction

| Đặc điểm | Test-managed | Application-managed |
|---|---|---|
| Ai bắt đầu? | Test framework | Service/application hoặc transaction API |
| Mục tiêu | Cô lập trạng thái kiểm thử | Bảo đảm tính toàn vẹn nghiệp vụ |
| Thời điểm kết thúc | Theo vòng đời test | Theo ranh giới xử lý ứng dụng |
| Kết quả mặc định | Spring TestContext thường rollback | Theo commit/rollback và rollback rule của ứng dụng |
| Phạm vi | Tài nguyên được test transaction manager quản lý | Tài nguyên tham gia transaction của service |
| Rủi ro khi nhầm lẫn | Tưởng mọi side effect sẽ rollback | Service có thể commit độc lập với test |

Hai loại transaction không nhất thiết loại trừ nhau. Trong một test, application service có thể tham gia transaction do test mở. Nhưng điều đó chỉ xảy ra khi cách gọi, propagation và transaction manager cho phép.

## 3. Khi nào ứng dụng tham gia transaction của test?

Đây là câu hỏi quan trọng nhất khi viết test tích hợp database.

### 3.1. Gọi service trực tiếp trong cùng process

Giả sử test gọi một Spring bean được inject:

~~~java
@SpringBootTest
@Transactional
class InventoryServiceTest {
    @Autowired
    InventoryService inventoryService;

    @Test
    void reservesStock() {
        inventoryService.reserve("SKU-100", 2);
    }
}
~~~

Nếu test-managed transaction đang hoạt động, service dùng cùng transaction manager và method service có propagation `REQUIRED` (mặc định phổ biến của Spring), lời gọi service thường tham gia transaction hiện tại. Thay đổi database sẽ thuộc transaction test và được rollback khi test kết thúc.

Điều kiện cần kiểm tra:

- Test transaction đã bắt đầu trước khi gọi service.
- Service được gọi qua cơ chế transaction interception phù hợp.
- Service và test dùng cùng transaction manager hoặc cùng tài nguyên transaction.
- Không có propagation làm mở transaction độc lập.
- Code không chuyển sang thread khác.

### 3.2. Gọi method không qua proxy

Trong Spring proxy mode, `@Transactional` thường được áp dụng khi lời gọi đi qua proxy. Một method trong cùng object gọi method khác của chính object đó (self-invocation) có thể bỏ qua proxy và không kích hoạt transaction advice như mong đợi.

Ví dụ:

~~~java
@Service
public class OrderService {
    public void process() {
        saveOrder(); // self-invocation
    }

    @Transactional
    public void saveOrder() {
        orderRepository.save(new Order());
    }
}
~~~

Nếu `process()` gọi trực tiếp `saveOrder()` trên cùng instance, annotation ở `saveOrder()` có thể không được áp dụng trong proxy mode mặc định. Cần thiết kế ranh giới service rõ ràng hoặc gọi qua bean/proxy phù hợp; không nên chỉ nhìn annotation rồi giả định transaction chắc chắn tồn tại.

### 3.3. Khác transaction manager hoặc datasource

Một ứng dụng có thể dùng nhiều datasource hoặc transaction manager, ví dụ database đơn hàng và database báo cáo. Transaction test gắn với transaction manager A không tự động rollback thay đổi trên datasource B.

Ghi lại:

- Bean transaction manager được test sử dụng.
- Transaction manager của service.
- Datasource hoặc entity manager factory tương ứng.
- Cơ chế phối hợp nếu có nhiều resource.
- Liệu transaction có được quản lý phân tán hay không.

Không mặc định hai repository cùng chạy trong một transaction chỉ vì chúng được gọi từ cùng service method.

## 4. Transaction propagation và tác động tới test

Propagation quy định cách một method tham gia transaction hiện tại hoặc tạo transaction mới. Với Spring, các giá trị phổ biến gồm REQUIRED, REQUIRES_NEW, SUPPORTS, MANDATORY, NOT_SUPPORTED, NEVER và NESTED.

### 4.1. REQUIRED

`Propagation.REQUIRED` là mặc định phổ biến. Nếu đã có transaction, method tham gia transaction đó; nếu chưa có, framework mở transaction mới.

~~~java
@Transactional(propagation = Propagation.REQUIRED)
public void reserveStock(String sku, int quantity) {
    inventoryRepository.decrease(sku, quantity);
}
~~~

Trong test có transaction, method này thường dùng chung transaction test nếu cùng transaction manager và lời gọi đi qua proxy. Khi test rollback, thay đổi của method cũng rollback.

### 4.2. REQUIRES_NEW

`Propagation.REQUIRES_NEW` tạm ngưng transaction hiện tại và mở transaction độc lập cho method được gọi. Transaction mới có thể commit ngay khi method kết thúc thành công, dù transaction ngoài sau đó rollback.

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeAuditRecord(String action) {
    auditRepository.save(new AuditRecord(action));
}
~~~

Nếu test có `@Transactional` và gọi service audit này, audit record có thể được commit độc lập. Khi test kết thúc và rollback transaction ngoài, record đã commit trong transaction REQUIRES_NEW có thể vẫn tồn tại.

Đây là nguyên nhân phổ biến khiến test để lại dữ liệu dù được đánh dấu rollback. Khi kiểm thử service dùng REQUIRES_NEW, cần chuẩn bị cleanup riêng hoặc kiểm tra trạng thái transaction độc lập.

### 4.3. NESTED

`Propagation.NESTED` có thể tạo nested transaction dựa trên savepoint trong transaction hiện tại nếu transaction manager và database hỗ trợ. Rollback phần nested có thể quay về savepoint mà không rollback toàn bộ transaction ngoài.

NESTED không giống REQUIRES_NEW: nested transaction thường vẫn nằm trong transaction vật lý bên ngoài. Khả năng hỗ trợ phụ thuộc transaction manager, driver và database; không giả định mọi cấu hình JPA đều hỗ trợ.

### 4.4. Các propagation khác

| Propagation | Hành vi khái quát | Lưu ý khi test |
|---|---|---|
| REQUIRED | Tham gia transaction hiện tại hoặc mở mới | Thường tham gia test transaction nếu cùng manager |
| REQUIRES_NEW | Tạm ngưng transaction hiện tại, mở transaction mới | Có thể commit và sống sót sau rollback của test |
| SUPPORTS | Tham gia nếu có; nếu không thì chạy không transaction | Hành vi phụ thuộc context và resource |
| MANDATORY | Yêu cầu phải có transaction hiện tại | Gọi ngoài transaction sẽ lỗi |
| NOT_SUPPORTED | Tạm ngưng transaction hiện tại và chạy không transaction | Có thể tạo side effect ngoài rollback của test |
| NEVER | Yêu cầu không có transaction | Gọi khi test transaction đang hoạt động sẽ lỗi |
| NESTED | Dùng nested transaction/savepoint nếu hỗ trợ | Cần xác minh khả năng hỗ trợ thực tế |

### 4.5. Kiểm tra propagation bằng trạng thái database

Không chỉ xác nhận method trả về thành công. Hãy kiểm tra dữ liệu từ một transaction khác sau khi transaction test kết thúc.

Một test có thể cần hai pha:

1. Trong transaction test, gọi service và xác nhận trạng thái trung gian.
2. Kết thúc transaction theo cách commit hoặc rollback có chủ đích.
3. Dùng transaction độc lập để xác nhận dữ liệu có tồn tại hay không.

Nếu chỉ đọc lại từ cùng persistence context, test có thể nhìn thấy thay đổi chưa commit và tưởng rằng thay đổi đã được lưu bền vững.

## 5. Rollback mặc định trong Spring TestContext

### 5.1. Hành vi mặc định

Với Spring TestContext, test method được đánh dấu `@Transactional` thường chạy trong test-managed transaction và rollback khi kết thúc. Có thể dùng `@Rollback` hoặc `@Commit` để điều khiển kết quả.

~~~java
@SpringBootTest
@Transactional
class CustomerRepositoryTest {
    @Autowired
    CustomerRepository repository;

    @Test
    void insertsCustomerAndRollsBack() {
        repository.save(new Customer("qa-user-01"));

        assertTrue(repository.existsByEmail("qa-user-01@example.test"));
    }
}
~~~

Sau test, transaction bị rollback theo mặc định, nên dữ liệu không còn được commit vào database. Test tiếp theo không nên dựa vào dữ liệu do test trước tạo.

### 5.2. @Rollback và @Commit

Có thể yêu cầu commit rõ ràng:

~~~java
@Test
@Transactional
@Commit
void persistsReferenceData() {
    repository.save(new Customer("qa-user-02"));
}
~~~

Hoặc dùng:

~~~java
@Test
@Transactional
@Rollback(false)
void persistsReferenceData() {
    repository.save(new Customer("qa-user-03"));
}
~~~

Các test commit dữ liệu có thể gây phụ thuộc giữa lần chạy, nên cần dữ liệu có namespace riêng và cleanup sau đó. Không nên dùng commit chỉ để làm test khác nhìn thấy dữ liệu mà không có kế hoạch quản lý vòng đời.

### 5.3. Programmatic control với TestTransaction

Spring TestContext cung cấp `TestTransaction` để kiểm soát transaction test trong trường hợp cần commit hoặc kết thúc transaction giữa test.

~~~java
@Test
@Transactional
void commitsThenVerifiesWithNewTransaction() {
    repository.save(new Customer("qa-user-04"));

    TestTransaction.flagForCommit();
    TestTransaction.end();

    TestTransaction.start();
    assertTrue(repository.existsByEmail("qa-user-04@example.test"));
}
~~~

Ví dụ minh họa ý tưởng: đánh dấu transaction hiện tại sẽ commit, kết thúc nó, rồi bắt đầu transaction test mới để xác minh. Cần bảo đảm test context và transaction manager được cấu hình đúng. Dữ liệu đã commit cần cleanup độc lập.

### 5.4. Các thuộc tính `@Transactional` trong test

Không nên mặc định mọi thuộc tính của `@Transactional` trên application method đều có ý nghĩa giống hệt khi đặt trên test method. Với test-managed transaction của Spring TestContext, hỗ trợ thuộc tính có giới hạn: `value` và `transactionManager` dùng để chọn transaction manager; propagation chỉ hỗ trợ `NOT_SUPPORTED` và `NEVER` để tắt test-managed transaction. Từ Spring 6.2, các rollback rule `rollbackFor`, `rollbackForClassName`, `noRollbackFor` và `noRollbackForClassName` cũng được hỗ trợ. Các thuộc tính như isolation, timeout và readOnly không được áp dụng như trên application-managed transaction. Hãy đối chiếu tài liệu đúng phiên bản Spring đang dùng trước khi dựa vào các thuộc tính này.

Test-managed transaction gắn với vòng đời test method. Các callback như `@BeforeEach` và `@AfterEach` thường chạy trong transaction của test; `@BeforeAll` và `@AfterAll` chạy ngoài transaction của từng test method. Nếu fixture được tạo ở `@BeforeAll`, đừng giả định nó sẽ được rollback cùng transaction của một test.

## 6. Khi test gọi ứng dụng qua HTTP hoặc process khác

### 6.1. Transaction của test không bao quanh transaction phía server

Trong integration test gọi endpoint HTTP, test và ứng dụng thường chạy ở hai thread hoặc process khác nhau. Test framework mở transaction trên thread test không tự động truyền transaction đó qua HTTP request tới server.

~~~text
Test process
  BEGIN test transaction
  HTTP POST /orders
                    Application process
                      BEGIN application transaction
                      INSERT order
                      COMMIT
  ROLLBACK test transaction
~~~

Trong sơ đồ này, transaction phía server đã commit độc lập. Rollback của test không xóa đơn hàng được tạo bởi request HTTP.

Đây là điểm đặc biệt quan trọng với Spring Boot random-port test, ứng dụng chạy trên server thực, test container hoặc môi trường staging.

### 6.2. Cách quản lý dữ liệu cho HTTP integration test

Có thể chọn một trong các chiến lược:

- Dùng API cleanup hoặc endpoint quản trị được giới hạn trong môi trường test.
- Tạo dữ liệu với namespace/run ID để xóa chính xác.
- Dùng database/schema/container riêng cho từng run.
- Dùng transaction hoặc fixture setup/teardown phía server nếu ứng dụng hỗ trợ rõ ràng.
- Dùng snapshot/restore database khi nền tảng cho phép và chi phí phù hợp.

Không dựa vào `@Transactional` trên test method để rollback thay đổi được commit ở server.

### 6.3. Phân biệt in-process và out-of-process

| Kiểu gọi | Transaction test có thể bao thao tác service? | Cách kiểm tra |
|---|---|---|
| Gọi repository trực tiếp cùng thread | Có, nếu cùng transaction resource/manager | Xác minh transaction đang hoạt động |
| Gọi Spring service bean qua proxy cùng thread | Có, nếu propagation tham gia transaction hiện tại | Kiểm tra manager và propagation |
| Gọi service qua HTTP | Thông thường không | Kiểm tra transaction server và cleanup |
| Gọi qua message broker | Không tự động | Theo dõi transaction consumer và message lifecycle |
| Gọi async sang thread khác | Không tự động | Xác minh transaction mới ở worker |
| Gọi service dùng datasource khác | Không mặc nhiên | Kiểm tra transaction manager/resource |

## 7. Transaction và thực thi bất đồng bộ

### 7.1. Thread-bound transaction

Trong mô hình transaction phổ biến của Spring imperative, transaction resource được gắn với thread hiện tại. Khi công việc chuyển sang thread khác, transaction hiện tại không tự động được truyền sang.

Ví dụ:

~~~java
@Transactional
public void submitOrder(OrderRequest request) {
    orderRepository.save(toOrder(request));
    asyncNotifier.notifyOrderCreated(request);
}
~~~

Nếu `notifyOrderCreated` chạy qua executor hoặc `@Async` trên thread khác, worker không tự động tham gia transaction của thread gọi. Worker cần transaction riêng nếu nó thực hiện database write.

### 7.2. Rủi ro đọc dữ liệu chưa commit

Nếu async worker chạy trước khi transaction ngoài commit, worker có thể không nhìn thấy dữ liệu mới. Tùy isolation level, database thường không cho transaction khác đọc dữ liệu chưa commit. Worker có thể nhận ID nhưng truy vấn không tìm thấy bản ghi.

Một cách xử lý là chỉ phát tín hiệu sau commit, hoặc dùng cơ chế outbox để ghi sự kiện cùng transaction với dữ liệu nghiệp vụ.

### 7.3. After-commit event

Spring hỗ trợ transaction-bound event listener với phase như AFTER_COMMIT. Listener chỉ chạy sau khi transaction đã commit thành công.

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreatedEvent event) {
    notificationService.sendOrderConfirmation(event.orderId());
}
~~~

Trong test-managed transaction mặc định rollback, event listener AFTER_COMMIT có thể không chạy vì transaction không commit. Nếu test cần xác minh listener sau commit, phải thực hiện commit có chủ đích hoặc kiểm thử riêng qua luồng tích hợp phù hợp.

### 7.4. Không giả định rollback database thu hồi side effect bên ngoài

Email, HTTP call, message đã gửi, file ghi ra filesystem, cache update và lệnh gọi tới dịch vụ thanh toán không tự động được rollback cùng database transaction. Có thể dùng outbox, transaction synchronization hoặc cơ chế bù trừ tùy nghiệp vụ.

Test cần xác định side effect nào có thể đảo ngược, side effect nào phải mock/sandbox, và side effect nào cần cleanup riêng.

## 8. Flush, commit và khả năng nhìn thấy dữ liệu

### 8.1. Flush không phải commit

Với JPA/Hibernate, `flush()` đồng bộ thay đổi trong persistence context xuống database connection hiện tại. Nó không kết thúc transaction và không làm dữ liệu trở nên bền vững với transaction khác.

~~~java
entityManager.persist(order);
entityManager.flush();

// SQL đã được gửi xuống database trong transaction hiện tại.
// Transaction vẫn có thể rollback.
~~~

Một số lỗi constraint chỉ xuất hiện khi flush vì trước đó thay đổi còn nằm trong persistence context. Do đó, test muốn xác minh lỗi SQL hoặc constraint có thể cần gọi flush rõ ràng.

### 8.2. Commit mới kết thúc transaction thành công

Commit xác nhận thay đổi của transaction. Sau commit, transaction khác có thể nhìn thấy dữ liệu theo isolation level và semantics của database.

Nếu test chỉ gọi repository save rồi đọc lại trong cùng persistence context, nó chưa chứng minh rằng dữ liệu đã commit. Để kiểm tra khả năng đọc từ transaction khác, cần kết thúc transaction hiện tại và đọc bằng transaction độc lập.

### 8.3. Persistence context có thể làm kết quả kiểm tra sai lệch

JPA persistence context có thể giữ entity đã được quản lý trong bộ nhớ. Khi đọc lại cùng entity, test có thể nhận giá trị từ cache cấp một mà không thực hiện query mới.

Trong một số test, có thể dùng:

~~~java
entityManager.flush();
entityManager.clear();
~~~

`flush()` đồng bộ thay đổi xuống database; `clear()` detach entity khỏi persistence context để lần đọc tiếp theo cần nạp lại. Tuy nhiên, thao tác này vẫn không commit transaction. Nó chỉ giúp test tránh kết luận dựa trên object đang được quản lý trong bộ nhớ.

### 8.4. Ví dụ kiểm tra ràng buộc database

~~~java
@Test
@Transactional
void duplicateEmailViolatesUniqueConstraint() {
    repository.save(new Customer("same@example.test"));
    repository.save(new Customer("same@example.test"));

    assertThrows(
        DataIntegrityViolationException.class,
        entityManager::flush
    );
}
~~~

Ví dụ phụ thuộc schema có unique constraint và cách exception được chuyển đổi bởi persistence provider. Một số database hoặc provider có thể chỉ phát hiện lỗi ở flush hoặc commit. Test cần xác định thời điểm lỗi thực tế, không giả định tất cả constraint đều được kiểm tra giống nhau.

## 9. Isolation level và dữ liệu nhìn thấy giữa transaction

### 9.1. Isolation level

Isolation level xác định cách transaction đồng thời quan sát thay đổi của nhau. Các mức thường gặp:

| Isolation | Đặc điểm khái quát |
|---|---|
| READ_UNCOMMITTED | Có thể cho phép dirty read nếu database hỗ trợ |
| READ_COMMITTED | Chỉ đọc dữ liệu đã commit tại thời điểm đọc |
| REPEATABLE_READ | Đảm bảo đọc lặp lại ổn định hơn; chi tiết phụ thuộc database |
| SERIALIZABLE | Mức cô lập cao, giảm anomaly nhưng có thể tăng contention |

Tên isolation giống nhau không bảo đảm mọi database có cùng implementation. Cần kiểm tra engine, version và cấu hình thực tế.

### 9.2. Dirty read và uncommitted data

Trong isolation phổ biến như READ_COMMITTED, transaction B không nhìn thấy dữ liệu chưa commit của transaction A. Vì vậy:

1. Test transaction A insert một order nhưng chưa commit.
2. Một worker hoặc HTTP request dùng transaction B query order đó.
3. Transaction B không thấy order.
4. Test có thể kết luận sai rằng service không tạo dữ liệu.

Trước khi kết luận, xác định transaction A đã commit hay chưa và transaction B có dùng cùng database/schema không.

### 9.3. Non-repeatable read và phantom read

Tùy isolation level, transaction có thể đọc cùng một row ở hai thời điểm và nhận giá trị khác nhau, hoặc truy vấn cùng điều kiện nhưng thấy thêm bản ghi mới. Đây là các hiện tượng cần hiểu khi test concurrency.

Test concurrency nên xác định rõ:

- Isolation level của từng transaction.
- Thời điểm bắt đầu và commit.
- Lock hoặc optimistic version.
- Thứ tự thread và barrier.
- Kết quả kỳ vọng khi xung đột.
- Cách dọn dữ liệu sau khi test hoàn tất.

Không dùng sleep cố định để giả lập thứ tự transaction nếu có thể đồng bộ bằng latch, barrier hoặc cơ chế test hook rõ ràng.

## 10. Rollback rule và exception trong application transaction

### 10.1. Quy tắc rollback của Spring application transaction

Trong Spring, mặc định application transaction thường rollback khi method ném `RuntimeException` hoặc `Error`. Checked exception không mặc định kích hoạt rollback trừ khi rollback rule được cấu hình.

Ví dụ:

~~~java
@Transactional
public void createInvoice() throws IOException {
    invoiceRepository.save(new Invoice());
    throw new IOException("external document generation failed");
}
~~~

Nếu không cấu hình rollback rule, checked exception như IOException có thể không làm transaction rollback theo mặc định của Spring. Điều này có thể khiến invoice được commit dù method ném exception.

Có thể cấu hình:

~~~java
@Transactional(rollbackFor = IOException.class)
public void createInvoice() throws IOException {
    invoiceRepository.save(new Invoice());
    throw new IOException("external document generation failed");
}
~~~

Cần phân biệt rollback rule của application transaction với test-managed transaction của Spring TestContext. Test framework có thể rollback toàn bộ transaction test khi kết thúc theo mặc định, dù application method có quy tắc rollback khác; nhưng transaction REQUIRES_NEW đã commit độc lập vẫn không bị rollback bởi transaction ngoài.

### 10.2. Transaction có thể bị đánh dấu rollback-only

Khi một lỗi xảy ra trong transaction tham gia, transaction manager hoặc framework có thể đánh dấu transaction hiện tại là rollback-only. Ngay cả khi caller bắt exception và tiếp tục, commit cuối cùng có thể thất bại hoặc rollback.

Test nên xác minh kết quả cuối của transaction thay vì chỉ xác nhận exception đã được bắt. Nếu transaction bị rollback-only, trạng thái cuối có thể khác với điều caller mong muốn.

### 10.3. Kiểm thử rollback rule

Để kiểm thử rollback rule thực tế của ứng dụng:

1. Gọi service qua proxy transaction thật.
2. Tạo thay đổi database trước điểm phát sinh exception.
3. Kết thúc application transaction theo đúng luồng.
4. Đọc dữ liệu bằng transaction độc lập.
5. Xác nhận dữ liệu có hoặc không tồn tại theo rollback rule.
6. Dọn dữ liệu test đã commit nếu có.

Một test method đã bao bởi test-managed transaction có thể che khuất kết quả commit/rollback riêng của service. Hãy dùng thiết kế test phù hợp để quan sát transaction boundary của ứng dụng.

## 11. Thiết kế test theo mục tiêu transaction

Không phải test nào cũng cần cùng một chiến lược. Chọn cách quản lý transaction dựa trên điều cần xác minh.

### 11.1. Test logic repository trong transaction rollback

Phù hợp để kiểm tra truy vấn, mapping và ràng buộc trong transaction test-managed.

- Dùng database test riêng.
- Mở transaction quanh test.
- Chuẩn bị fixture.
- Thực hiện thao tác và assertion.
- Rollback sau test.
- Không tạo side effect bên ngoài không thể rollback.

### 11.2. Test application service tham gia transaction ngoài

Dùng khi cần xác minh service tham gia transaction test-managed qua propagation REQUIRED.

- Gọi service bean qua proxy.
- Xác nhận cùng transaction manager.
- Kiểm tra trạng thái trong transaction.
- Xác nhận rollback khi test kết thúc.
- Thêm test riêng để kiểm tra commit thực tế nếu nghiệp vụ cần.

### 11.3. Test REQUIRES_NEW hoặc commit độc lập

Dùng khi cần xác minh transaction độc lập:

- Tạo dữ liệu với ID duy nhất.
- Gọi service REQUIRES_NEW.
- Kết thúc transaction test ngoài bằng rollback.
- Dùng transaction mới hoặc connection độc lập để query.
- Xác nhận dữ liệu độc lập còn tồn tại.
- Cleanup dữ liệu đã commit bằng cơ chế riêng.

### 11.4. HTTP integration test

Dùng khi cần kiểm tra toàn bộ luồng server:

- Gọi endpoint thật.
- Xác minh status và response.
- Kiểm tra database qua transaction độc lập.
- Không dựa vào rollback của test client.
- Dọn dữ liệu bằng API quản trị hoặc fixture namespace.
- Kiểm tra side effect bất đồng bộ và eventual consistency.

### 11.5. Ma trận chọn chiến lược

| Mục tiêu | Transaction phù hợp | Cách dọn dữ liệu |
|---|---|---|
| Repository query/mapping | Test-managed rollback | Rollback transaction |
| Service REQUIRED tham gia transaction test | Test-managed rollback | Rollback transaction |
| Service REQUIRES_NEW | Transaction độc lập | Cleanup riêng sau khi xác minh |
| Commit behavior | Application transaction commit thật | Cleanup theo ID/run namespace |
| HTTP endpoint | Server-managed transaction | API cleanup hoặc database reset |
| Async worker | Transaction của worker | Await, verify và cleanup độc lập |
| Event AFTER_COMMIT | Transaction cần commit | Dọn side effect sau test |
| Concurrency/isolation | Nhiều transaction độc lập | Cleanup sau khi mọi worker kết thúc |

## 12. Ví dụ thực tế: test rollback có thể bỏ sót transaction độc lập

Giả sử một luồng đặt hàng thực hiện:

1. Lưu đơn hàng.
2. Ghi audit record qua service dùng REQUIRES_NEW.
3. Phát sự kiện gửi thông báo sau commit.

Test được đánh dấu `@Transactional` và gọi service đặt hàng trực tiếp.

### 12.1. Sơ đồ transaction

~~~mermaid
sequenceDiagram
    participant T as Test transaction
    participant O as OrderService
    participant A as AuditService
    participant DB as Database
    participant E as Event listener

    T->>O: createOrder()
    O->>DB: INSERT order (REQUIRED)
    O->>A: writeAudit()
    Note over T,A: REQUIRES_NEW suspends outer transaction
    A->>DB: INSERT audit
    A->>DB: COMMIT audit transaction
    A-->>O: return
    O-->>T: return order
    Note over T,DB: Test ends and rolls back outer transaction
    T->>DB: ROLLBACK order transaction
    Note over E: AFTER_COMMIT listener does not run if outer transaction rolled back
~~~

### 12.2. Kết quả có thể quan sát

- Order insert nằm trong transaction test và bị rollback.
- Audit record được commit trong REQUIRES_NEW và có thể còn lại.
- Event listener AFTER_COMMIT không chạy vì transaction ngoài không commit.
- Một test chỉ kiểm tra order count sau rollback có thể bỏ sót audit record còn tồn tại.

### 12.3. Cách kiểm thử đúng

- Dùng ID duy nhất cho order và audit record.
- Kiểm tra audit bằng transaction độc lập sau khi transaction test kết thúc.
- Xác nhận event listener chỉ chạy khi transaction ngoài commit.
- Dùng test commit có chủ đích hoặc test integration khác cho after-commit behavior.
- Dọn audit record đã commit bằng fixture cleanup riêng.
- Lưu run ID và resource ID để truy vết.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Nghĩ @Transactional trên test rollback mọi thay đổi | REQUIRES_NEW hoặc HTTP server transaction vẫn commit | Xác định transaction manager và boundary từng thao tác |
| Gọi service trực tiếp rồi giả định annotation luôn có hiệu lực | Self-invocation có thể bỏ qua proxy | Kiểm tra cách gọi và transaction interception |
| Dùng nhiều datasource nhưng chỉ một transaction manager | Một phần dữ liệu không được rollback cùng phần còn lại | Xác định resource và cơ chế phối hợp |
| Chỉ đọc lại trong persistence context | Thấy dữ liệu cache dù chưa commit | Flush/clear hoặc query bằng transaction độc lập |
| Nhầm flush với commit | Kết luận sai về durability và visibility | Kết thúc transaction rồi xác minh từ transaction khác |
| Test HTTP dựa vào rollback của test method | Server đã commit dữ liệu độc lập | Cleanup qua API hoặc namespace riêng |
| Async worker được giả định kế thừa transaction | Worker không thấy dữ liệu chưa commit hoặc tự commit riêng | Quản lý transaction ở worker và đồng bộ completion |
| Không kiểm tra rollback rule của checked exception | Dữ liệu có thể commit ngoài dự kiến | Cấu hình rollbackFor và kiểm thử kết quả cuối |
| Dùng @Commit để chia sẻ fixture giữa test | Test phụ thuộc thứ tự và để lại dữ liệu | Tạo fixture riêng và cleanup có kiểm soát |
| Không chờ event/worker trước cleanup | Cleanup chạy quá sớm hoặc worker tạo lại dữ liệu | Await completion và xác minh trạng thái cuối |
| Chỉ kiểm tra exception | Không biết transaction đã commit hay rollback | Query trạng thái bằng transaction độc lập |

## 14. Quy trình kiểm chứng transaction boundary

Có thể áp dụng quy trình sau khi test có liên quan tới database:

1. **Xác định mục tiêu:** kiểm tra query, rollback, commit, propagation, concurrency hay side effect.
2. **Liệt kê tài nguyên:** datasource, transaction manager, entity manager, queue, cache và service ngoài.
3. **Vẽ luồng gọi:** test gọi repository/service trực tiếp, qua proxy, HTTP hay async.
4. **Đánh dấu transaction:** điểm begin, join, suspend, commit và rollback.
5. **Kiểm tra propagation:** REQUIRED, REQUIRES_NEW, NESTED hoặc hành vi không transaction.
6. **Chuẩn bị dữ liệu riêng:** dùng ID và namespace theo test/run.
7. **Thực hiện thao tác:** ghi timestamp, transaction context và resource ID.
8. **Kết thúc transaction có chủ đích:** commit hoặc rollback đúng mục tiêu.
9. **Xác minh độc lập:** query bằng transaction mới hoặc connection khác khi cần.
10. **Kiểm tra side effect:** event, message, email, cache và async worker.
11. **Cleanup:** xóa tài nguyên đã commit hoặc tài nguyên ngoài transaction test.
12. **Lưu bằng chứng:** run ID, SQL/log đã lọc, transaction status và kết quả xác minh.

## 15. Bằng chứng và khả năng truy vết

Một báo cáo test transaction nên giúp người điều tra hiểu transaction nào đã chạy và trạng thái dữ liệu sau cùng.

| Nhóm | Thông tin nên lưu |
|---|---|
| Nhận diện | Run ID, test ID, attempt, thời điểm |
| Ứng dụng | Build, commit, service và endpoint |
| Database | Engine/version, schema, datasource alias |
| Transaction | Manager, propagation, isolation, begin/end |
| Thực thi | In-process, HTTP, async, worker/thread |
| Dữ liệu | Fixture version, entity ID, run namespace |
| Kết quả | Commit/rollback, exception, rollback-only |
| Xác minh | Transaction độc lập, query result, row count |
| Side effect | Event/message ID, delivery status, cleanup |
| Bằng chứng | Test report, log reference, correlation ID |

Không ghi password, connection string có credential, token hoặc dữ liệu cá nhân vào report. Dùng datasource alias, secret reference và ID dữ liệu đã được làm sạch.

### 15.1. Ví dụ transaction report

~~~yaml
run_id: DB-TX-TEST-042
test_id: OrderServiceTest.requiresNewAuditSurvivesOuterRollback
environment: integration-test
application_build: build-1842
database:
  engine: PostgreSQL
  schema: test_run_042
transaction:
  test_managed: true
  application_propagation: REQUIRES_NEW
  outer_result: ROLLED_BACK
  inner_result: COMMITTED
verification:
  method: independent_connection
  order_record_exists: false
  audit_record_exists: true
cleanup:
  audit_record: CLEANED
evidence:
  test_report: junit-report.xml
  log_reference: db-tx-run-042
~~~

Đây là cấu trúc minh họa. Giá trị thực tế cần lấy từ run và công cụ quan sát transaction; không suy đoán trạng thái commit chỉ từ việc method trả về bình thường.

## 16. Checklist review test transaction

### Ranh giới và ownership

- [ ] Đã xác định test-managed hay application-managed transaction.
- [ ] Đã biết transaction manager và datasource mà test sử dụng.
- [ ] Đã xác minh service được gọi qua proxy nếu cần transaction advice.
- [ ] Đã xác định transaction nào tham gia, suspend hoặc mở mới.
- [ ] Đã xem xét HTTP, async, message và thread boundary.

### Commit, rollback và visibility

- [ ] Đã phân biệt flush với commit.
- [ ] Đã kiểm tra persistence context cache có ảnh hưởng assertion không.
- [ ] Đã xác định propagation và rollback rule.
- [ ] Đã xem xét checked exception và rollback-only.
- [ ] Đã dùng transaction độc lập khi cần xác minh commit.
- [ ] Đã kiểm tra isolation level và khả năng nhìn thấy dữ liệu.

### Dữ liệu và side effect

- [ ] Fixture dùng ID/namespace riêng cho run.
- [ ] Dữ liệu commit độc lập có cleanup riêng.
- [ ] Async worker được await trước khi xác minh hoặc cleanup.
- [ ] Event AFTER_COMMIT được kiểm tra bằng transaction có commit thật.
- [ ] Side effect ngoài database có cơ chế mock, sandbox hoặc bù trừ.
- [ ] Cleanup chỉ xóa dữ liệu thuộc quyền sở hữu của test.

### Báo cáo

- [ ] Run ID, build, schema và database version được ghi.
- [ ] Transaction manager, propagation và isolation được ghi.
- [ ] Kết quả commit/rollback được xác minh bằng bằng chứng.
- [ ] Log và report không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Test không phụ thuộc dữ liệu do test khác tạo ra.

## 17. Chỉ số vận hành chất lượng transaction test

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Transaction leak count | Số lần test để lại dữ liệu ngoài dự kiến | Tìm REQUIRES_NEW, HTTP hoặc async side effect |
| Rollback verification rate | Tỷ lệ test xác minh dữ liệu đã rollback | Phát hiện test chỉ dựa vào annotation |
| Independent commit test coverage | Mức bao phủ hành vi commit thật | Bảo đảm nghiệp vụ quan trọng được kiểm tra |
| Cleanup failure rate | Tỷ lệ cleanup dữ liệu đã commit bị lỗi | Cải thiện fixture và quyền database |
| Cross-test data collision | Số lần test đụng dữ liệu của test khác | Cải thiện namespace và isolation |
| Async completion timeout | Số test không chờ được worker hoàn tất | Xem lại đồng bộ và timeout |
| Transaction boundary mismatch | Số lần transaction thực tế khác thiết kế | Kiểm tra proxy, manager và propagation |
| Test data residue age | Thời gian dữ liệu test còn tồn tại | Quản lý TTL và cleanup định kỳ |

Không nên chỉ tối ưu số lượng test dùng rollback mặc định. Một suite có thể sạch dữ liệu nhưng chưa kiểm chứng commit, after-commit event, transaction độc lập hoặc hành vi HTTP thật. Cần cân bằng test cô lập nhanh với các integration test xác minh transaction boundary thực tế.

## 18. Nguyên tắc vận hành cần ghi nhớ

- Một test method không đồng nghĩa với một transaction duy nhất.
- Xác định rõ ai mở và kết thúc từng transaction.
- Chỉ kỳ vọng service tham gia transaction test khi cùng resource/manager và propagation phù hợp.
- Hiểu REQUIRED, REQUIRES_NEW, NESTED và các propagation khác.
- Rollback test không hoàn tác transaction đã commit độc lập.
- Transaction của test không tự truyền qua HTTP, message broker hoặc thread bất đồng bộ.
- Flush đồng bộ persistence context xuống database nhưng không commit.
- Xác minh commit/rollback bằng transaction độc lập khi mục tiêu yêu cầu.
- Kiểm tra side effect sau commit và dữ liệu do worker tạo.
- Dùng fixture có namespace riêng và cleanup cho dữ liệu đã commit.
- Lưu transaction context, run ID và bằng chứng để kết quả có thể tái lập.

Quản lý đúng phạm vi transaction giúp test phản ánh chính xác cách ứng dụng xử lý dữ liệu khi chạy thật. Khi nhóm phân biệt transaction của test với transaction của service, hiểu propagation và kiểm chứng trạng thái bằng transaction độc lập, test sẽ tránh được cả hai rủi ro: dữ liệu rác tồn tại ngoài dự kiến và kết quả pass giả vì chỉ nhìn thấy thay đổi chưa commit trong transaction hiện tại.
