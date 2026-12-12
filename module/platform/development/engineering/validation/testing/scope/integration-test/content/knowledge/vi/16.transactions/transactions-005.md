# Propagation và tương tác giữa các transaction lồng nhau

> **Chương:** Giao dịch  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ sử dụng JUnit Jupiter, Spring TestContext, PostgreSQL Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **transaction logic** (phạm vi phương thức/advice của Spring) với **transaction vật lý** (giao dịch trên connection thực của database).
2. Giải thích bảy kiểu propagation của Spring: `REQUIRED`, `REQUIRES_NEW`, `NESTED`, `SUPPORTS`, `NOT_SUPPORTED`, `MANDATORY` và `NEVER`.
3. Dự đoán row nào commit, row nào rollback khi một service gọi service khác, khi inner method ném exception hoặc khi outer method bắt exception rồi tiếp tục.
4. Nhận biết `UnexpectedRollbackException`, điều kiện dùng JDBC savepoint và giới hạn của `REQUIRES_NEW` khi connection pool nhỏ hoặc dữ liệu chưa commit có khóa ngoại.
5. Viết integration test với **PostgreSQL thật** qua Testcontainers, kiểm tra propagation bằng JUnit, Spring-managed bean, `TransactionTemplate` và SQL probe **sau khi transaction kết thúc**.
6. Đặt transaction boundary phù hợp cho API, outbox, event listener, messaging và CI, không nhầm rollback của test-managed transaction với rollback của ứng dụng.

## 2. Tình huống: order thất bại nhưng audit vẫn phải được lưu?

Một service tạo đơn hàng thực hiện:

~~~text
POST /orders
  └─ OrderService.placeOrder()
       ├─ INSERT orders
       ├─ AuditService.recordAttempt()
       ├─ gọi dependency hoặc xác minh điều kiện cuối
       └─ throw RuntimeException
~~~

Khi outer operation thất bại, câu hỏi không chỉ là “có `@Transactional` không?” mà còn là **audit tham gia transaction nào**. Hai yêu cầu nghiệp vụ khác nhau dẫn đến hai thiết kế khác nhau:

- **Audit là một phần của đơn hàng:** nếu tạo đơn thất bại, audit rollback cùng đơn. Thường có thể dùng `REQUIRED` và một transaction vật lý.
- **Audit phải ghi nhận cả lần thất bại:** khi order rollback, audit vẫn cần commit. Có thể dùng `REQUIRES_NEW` cho bản ghi audit **độc lập**, với điều kiện dữ liệu audit không phụ thuộc FK vào order chưa commit.

Một tình huống thứ ba: workflow chính cần **thử ghi một bước tùy chọn**, nếu bước đó lỗi thì rollback riêng bước đó nhưng workflow tiếp tục. Khi transaction manager/database hỗ trợ JDBC savepoint, `NESTED` có thể giúp làm việc này trong **cùng transaction vật lý**.

~~~mermaid
flowchart TD
    A[Outer service method] --> B{Propagation của inner}
    B -->|REQUIRED| R["Cùng transaction vật lý với outer"]
    B -->|REQUIRES_NEW| N["Tạm dừng outer; mở transaction vật lý mới"]
    B -->|NESTED| S["Savepoint trong transaction vật lý hiện tại nếu hỗ trợ"]
    R --> C["Inner lỗi có thể đánh dấu cả transaction rollback-only"]
    N --> D["Inner có thể commit dù outer rollback"]
    S --> E["Rollback về savepoint; outer có thể tiếp tục"]
~~~

**Lưu ý:** “transaction lồng nhau” trong thảo luận Spring không nhất thiết là transaction lồng nhau của database. `REQUIRES_NEW` tạo **hai transaction vật lý độc lập theo thời gian**; `NESTED` thường dùng **một transaction vật lý và savepoint**. Đó là khác biệt trung tâm của bài này.

## 3. Hai lớp cần quan sát: logical scope và physical transaction

Một lời gọi `@Transactional` có thể tạo một *logical transaction scope*: chỗ Spring áp dụng rollback rules, propagation và các trạng thái transaction. Nhưng nhiều logical scopes có thể dùng chung **một physical transaction**.

Ví dụ:

~~~java
@Transactional
public void outer() {
    innerService.requiredStep();
}

@Transactional(propagation = Propagation.REQUIRED)
public void requiredStep() {
    // Dùng physical transaction của outer nếu đã tồn tại.
}
~~~

Nếu cả hai method được gọi **qua Spring proxy** và `outer()` đã mở transaction:

~~~text
Logical scope: outer()       ┐
                             ├── ONE PostgreSQL physical transaction
Logical scope: requiredStep()┘
                             └── ONE final COMMIT or ROLLBACK
~~~

Ngược lại:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void independentStep() { ... }
~~~

thì Spring tạm dừng tài nguyên/bối cảnh transaction của outer và mở **physical transaction khác** cho inner. Khi inner kết thúc, outer được tiếp tục.

| Khái niệm | Bản chất | Dấu hiệu quan sát phù hợp |
|---|---|---|
| Logical transaction scope | Một ranh giới do Spring transaction interceptor/`TransactionTemplate` quản lý | Propagation, rollback-only, exception tại boundary |
| Physical transaction | Transaction database thực, thường gắn với connection JDBC | Row đã commit/rollback từ connection độc lập |
| Suspended transaction | Bối cảnh của outer được tạm dừng khi inner độc lập chạy | Inner không nhìn thấy uncommitted changes của outer như dữ liệu đã commit |
| Savepoint | Mốc đánh dấu bên trong một physical transaction | Rollback phần sau savepoint, outer vẫn có thể commit |
| Rollback-only | Trạng thái giao dịch phải rollback dù caller cố commit | `UnexpectedRollbackException` hoặc kết quả rollback |

Đừng dùng mock `verify(txManager).commit(...)` làm bằng chứng duy nhất cho tính đúng nghiệp vụ. **Trạng thái committed trong PostgreSQL** là oracle mạnh hơn khi yêu cầu thực sự liên quan database.

## 4. Bảng propagation của Spring

Spring định nghĩa các giá trị trong `org.springframework.transaction.annotation.Propagation`:

| Propagation | Không có transaction sẵn | Đang có transaction outer | Hệ quả nổi bật |
|---|---|---|---|
| `REQUIRED` (mặc định) | Mở transaction mới | **Tham gia** transaction vật lý đang có | Cùng commit/rollback; inner có thể đánh dấu rollback-only |
| `REQUIRES_NEW` | Mở transaction mới | **Suspend outer**, mở transaction vật lý khác | Inner commit/rollback độc lập, tốn connection bổ sung |
| `NESTED` | Có thể bắt đầu transaction mới | Tạo **savepoint** trong physical transaction nếu được hỗ trợ | Inner rollback về savepoint; outer vẫn có thể commit |
| `SUPPORTS` | Chạy không có transaction | Tham gia transaction hiện tại | Không buộc khởi tạo transaction khi đứng độc lập |
| `NOT_SUPPORTED` | Chạy không có transaction | Suspend outer, chạy không có transaction | JDBC statement có thể auto-commit, không rollback theo outer |
| `MANDATORY` | Báo lỗi vì không có transaction | Tham gia transaction hiện tại | Phù hợp method bắt buộc được gọi từ transaction outer |
| `NEVER` | Chạy không có transaction | Báo lỗi nếu có transaction | Phù hợp boundary không được chạy trong transaction |

Các quy tắc trên mô tả hành vi Spring **khi interceptor/manager tương ứng thực sự áp dụng**. Chúng không tự hoạt động trên object tạo bằng `new`, method bị self-invocation trong proxy mode, hoặc khi project chỉ thêm annotation nhưng thiếu transaction manager.

### 4.1. Propagation mặc định không có nghĩa tự tạo physical transaction mới mỗi method

`@Transactional` không chỉ định propagation tương đương `REQUIRED`. Một inner method annotated `@Transactional` được gọi thông qua bean khác **sẽ tham gia outer transaction** nếu có. Đó là lý do một lỗi inner có thể phá hủy cả công việc outer dù outer không ném exception cuối cùng.

### 4.2. `NESTED` không phải `REQUIRES_NEW` phiên bản nhẹ

Một savepoint không tách kết quả inner khỏi transaction outer. Nếu inner đã thực hiện thành công rồi outer rollback, phần inner **cũng rollback**, vì vẫn nằm trong cùng physical transaction. Nếu yêu cầu business bắt buộc “ghi audit tồn tại bất chấp outer fail”, savepoint không đáp ứng.

### 4.3. Propagation khác isolation và read-only

`propagation` quyết định **tham gia, tạo, tạm dừng hay phân nhánh transaction**. `isolation` quyết định khả năng nhìn thấy thay đổi giữa các transaction; `readOnly` là hint/định hướng cho transaction/resource tùy manager; `timeout` giới hạn thời gian hoạt động. Không hoán đổi những khái niệm này.

Khi `REQUIRED` tham gia một transaction đã tồn tại, các tham số isolation/read-only/timeout được khai báo ở inner **không mặc nhiên tạo lại physical transaction** với cấu hình mới. Nếu cần bắt buộc kiểm tra thuộc tính được khai báo khác transaction đang có, transaction manager có thể được cấu hình validate existing transactions; hành vi mặc định cần được hiểu theo manager của ứng dụng.

## 5. `REQUIRED` và bẫy rollback-only

### 5.1. Tình huống outer bắt exception nhưng vẫn rollback

~~~java
@Service
class OuterService {
    private final InnerRequiredService inner;

    OuterService(InnerRequiredService inner) {
        this.inner = inner;
    }

    @Transactional
    public void outerOperation(String requestKey) {
        saveOuterRow(requestKey);

        try {
            inner.failAfterWriting(requestKey);
        } catch (IllegalStateException expected) {
            // Đã bắt exception để xử lý nghiệp vụ.
        }

        saveAnotherOuterRow(requestKey);
        // Method return bình thường KHÔNG bảo đảm commit thành công.
    }
}

@Service
class InnerRequiredService {
    @Transactional(propagation = Propagation.REQUIRED)
    public void failAfterWriting(String requestKey) {
        saveInnerRow(requestKey);
        throw new IllegalStateException("inner failed");
    }
}
~~~

`saveOuterRow`, `saveInnerRow` và `saveAnotherOuterRow` là helper giả định; ví dụ nhấn mạnh đường đi transaction, không phải API JDBC hoàn chỉnh.

Mặc dù outer bắt `IllegalStateException`, transaction interceptor của **inner logical scope** đã nhìn thấy unchecked exception và có thể đánh dấu **physical transaction đang dùng chung là rollback-only**. Khi outer muốn commit, Spring phát hiện không thể commit an toàn và thường ném `UnexpectedRollbackException`.

~~~mermaid
sequenceDiagram
    participant C as Caller / test
    participant O as Outer proxy (REQUIRED)
    participant I as Inner proxy (REQUIRED)
    participant DB as PostgreSQL
    C->>O: outerOperation()
    O->>DB: BEGIN; INSERT outer row
    O->>I: failAfterWriting()
    I->>DB: INSERT inner row (same tx)
    I--xO: IllegalStateException
    Note over I,DB: Đánh dấu shared transaction rollback-only
    O->>DB: INSERT another outer row
    O->>DB: Attempt COMMIT
    DB-->>O: ROLLBACK
    O--xC: UnexpectedRollbackException
~~~

Đây không phải lỗi ngẫu nhiên của JUnit: exception cho caller biết **điều tưởng được commit đã không được commit**. Nếu Spring lặng lẽ return thành công, caller có thể hiểu sai trạng thái database.

### 5.2. Không phải cứ bắt exception là rollback-only

Phân biệt:

1. Exception thoát ra khỏi method inner có interceptor `@Transactional` → inner interceptor áp dụng rollback rules; với `REQUIRED` đang tham gia transaction, có thể đánh dấu global rollback-only.
2. Inner tự bắt exception **bên trong** method rồi return bình thường → interceptor không thấy unchecked exception; nếu resource/provider chưa tự đánh dấu transaction lỗi và code không gọi `setRollbackOnly`, Spring có thể commit.
3. Inner gọi `TransactionAspectSupport.currentTransactionStatus().setRollbackOnly()` rồi return → transaction có thể vẫn rollback, dù không ném lỗi ra ngoài.
4. Một số lỗi PostgreSQL/JPA đưa transaction vào trạng thái lỗi/rollback-only ở tầng driver/provider. Bắt exception Java không nhất thiết làm transaction database trở lại trạng thái có thể tiếp tục.

Vì vậy, test phải có **lỗi được kích hoạt đúng mốc** và assert dữ liệu sau boundary, không suy luận từ việc có/không có `catch`.

### 5.3. Giới hạn của `@Transactional` với exception

Theo cấu hình mặc định phổ biến của Spring, unchecked `RuntimeException` và `Error` kích hoạt rollback; **checked exception** không tự rollback trừ khi cấu hình rollback rules như `rollbackFor`, thay đổi default policy ở phiên bản phù hợp hoặc đánh dấu rollback-only. Không giả định một checked exception ở inner sẽ luôn gây `UnexpectedRollbackException`.

~~~java
@Transactional(rollbackFor = IOException.class)
public void importFile() throws IOException {
    // Khi IOException thoát qua proxy, rollback theo rule rõ ràng.
}
~~~

Trong integration test, hãy kiểm chứng cả kết quả cuối ở database. Nếu application dùng exception mapping ở controller, phải phân biệt exception từ service, exception tại commit của proxy và HTTP response do exception handler chuyển đổi.

## 6. `REQUIRES_NEW`: transaction độc lập và những giới hạn ít thấy

### 6.1. Hai transaction vật lý, hai kết quả commit/rollback

~~~text
Outer transaction T1: BEGIN
  INSERT business row (chưa commit)
  suspend T1
    Inner transaction T2: BEGIN
      INSERT independent audit row
    T2 COMMIT
  resume T1
  throw RuntimeException
T1 ROLLBACK

Kết quả: business row không còn; audit row đã commit vẫn còn.
~~~

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Outer (T1)
    participant A as Audit (T2)
    participant DB as PostgreSQL
    C->>O: startWorkflow()
    O->>DB: T1 BEGIN; insert business
    O->>A: recordAttempt() REQUIRES_NEW
    Note over O,A: Tạm dừng tài nguyên transaction T1
    A->>DB: T2 BEGIN; insert audit
    A->>DB: T2 COMMIT
    A-->>O: Return
    O--xC: Outer failure
    O->>DB: T1 ROLLBACK
    Note over DB: audit còn; business không còn
~~~

### 6.2. Không phải mọi audit đều nên dùng `REQUIRES_NEW`

Đặc biệt, nếu audit có FK tới một order **chỉ vừa được insert trong T1 nhưng chưa commit**, T2 chạy độc lập có thể không thấy parent. Với PostgreSQL, insert child/FK có thể bị chặn chờ giao dịch parent, gặp timeout hoặc không thể xác nhận FK theo điều kiện của T2. Có trường hợp tạo ra **self-blocking**: T1 đang bị suspend và chờ T2, còn T2 chờ T1 commit.

Thiết kế an toàn hơn cho “ghi nhận nỗ lực ngay cả khi order thất bại” là:

- Audit lưu `requestKey`/correlation ID, event type và lỗi ở một bảng **độc lập**, không FK tới order chưa commit.
- Audit record có trạng thái `ATTEMPTED` hoặc `FAILED` rõ; không tạo ấn tượng order thực sự đã được commit.
- Nếu audit phải cùng tồn tại với order, cân nhắc ghi trong **transaction chính** với `REQUIRED`.
- Nếu là thông báo/broker event, xác định lại yêu cầu atomicity; không biến `REQUIRES_NEW` thành cơ chế dual-write đáng tin tự động.

### 6.3. `REQUIRES_NEW` tốn connection riêng

Với Spring JDBC và cùng `DataSource`, T1 thường giữ một connection bound với thread trong lúc bị suspend. T2 cần **connection khác** để chạy. Nếu connection pool chỉ còn đúng số lượng connection đang bị các outer transactions giữ, các inner `REQUIRES_NEW` có thể đợi connection rồi timeout.

Ví dụ có 8 request song song, mỗi request mở T1 và gọi T2:

~~~text
Pool size = 8
8 outer transactions giữ 8 connection
8 inner REQUIRES_NEW cùng yêu cầu connection mới
→ Không còn connection khả dụng để inner chạy
→ Các request đợi pool / timeout.
~~~

Khuyến nghị từ Spring thường yêu cầu pool lớn hơn số thread đồng thời ít nhất một connection khi sử dụng `REQUIRES_NEW`; với workload thực, sizing còn phụ thuộc nesting depth, concurrency, headroom và những query ngoài transaction khác. Đừng chỉ tăng pool vô hạn; dùng số liệu tải và giảm độ sâu transaction độc lập khi có thể.

### 6.4. Transaction độc lập chưa chắc giải quyết side effect bên ngoài

`REQUIRES_NEW` commit audit vào PostgreSQL không làm HTTP payment, Kafka send hay email nằm cùng database transaction. Nó cũng không tự bảo đảm event đã được broker nhận. Nếu yêu cầu nhất quán giữa order và outbox, ghi chúng **trong cùng transaction vật lý** thường thích hợp hơn việc publish/ghi outbox bằng `REQUIRES_NEW` trước outer commit.

## 7. `NESTED`: savepoint, rollback một phần và điều kiện hỗ trợ

### 7.1. Một transaction vật lý, nhiều mức rollback

Với transaction manager hỗ trợ savepoint:

~~~text
T1 BEGIN
  INSERT main row
  SAVEPOINT sp1
    INSERT optional row
    lỗi khi kiểm tra optional row
  ROLLBACK TO SAVEPOINT sp1
  INSERT another main row
T1 COMMIT

Kết quả: main rows còn; optional row bị rollback.
~~~

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Outer T1
    participant N as NESTED scope
    participant DB as PostgreSQL
    C->>O: process()
    O->>DB: BEGIN; insert MAIN_A
    O->>N: optionalStep() NESTED
    N->>DB: SAVEPOINT sp
    N->>DB: insert OPTIONAL
    N--xO: IllegalStateException
    N->>DB: ROLLBACK TO SAVEPOINT sp
    O->>DB: insert MAIN_B
    O->>DB: COMMIT
    Note over DB: MAIN_A và MAIN_B còn; OPTIONAL không còn
~~~

Đây là **một physical transaction**: nếu sau đó outer rollback, cả `MAIN_A` và `MAIN_B` (và mọi thay đổi nested thành công trước đó) đều rollback. Savepoint không bảo đảm một inner record sống độc lập ngoài outer transaction.

### 7.2. Cần transaction manager và driver hỗ trợ savepoint

Trong môi trường Spring JDBC, `DataSourceTransactionManager` hoặc `JdbcTransactionManager` với `Connection` JDBC hỗ trợ savepoint là trường hợp điển hình. `PROPAGATION_NESTED` không mặc nhiên hoạt động với mọi transaction manager:

- `JpaTransactionManager` không nên được mặc định coi là hỗ trợ nested JPA persistence context theo nghĩa nhất quán; savepoint JDBC có thể không đồng bộ với entity state trong JPA persistence context.
- JTA/distributed transaction manager có semantics và hỗ trợ savepoint khác.
- Reactive transaction manager/driver có hỗ trợ propagation khác nhau; không tự sao chép ví dụ JDBC sang R2DBC.
- Nếu không có transaction outer, `NESTED` có thể bắt đầu transaction mới theo semantics của manager thay vì tạo savepoint.

**Không sửa test bằng cách tự giả định mọi method `@Transactional(NESTED)` đều chạy được.** Hãy xác minh manager, datasource, driver, khả năng savepoint và transaction boundary thật.

### 7.3. `NESTED` khác `REQUIRES_NEW` ở dữ liệu committed

| Tình huống | `NESTED` | `REQUIRES_NEW` |
|---|---|---|
| Inner thành công, outer commit | Inner được commit cùng outer | Inner đã commit độc lập |
| Inner thành công, outer rollback | Inner **mất** cùng outer | Inner **còn** nếu T2 đã commit |
| Inner lỗi, outer bắt lỗi | Có thể rollback về savepoint rồi outer tiếp tục | T2 rollback độc lập, T1 có thể tiếp tục |
| Có cần connection JDBC thứ hai đồng thời? | Thường không, dùng connection outer và savepoint | Thường có, vì T1 bị suspend vẫn giữ connection |
| Đọc dữ liệu chưa commit của outer | Cùng transaction nên thấy dữ liệu outer | Transaction độc lập không coi dữ liệu outer là committed |
| Phụ thuộc FK tới parent mới insert của outer | Có thể dùng parent trong cùng transaction | Có thể block/không nhìn thấy parent |
| Điều kiện hỗ trợ | JDBC savepoint và manager tương thích | Transaction manager hỗ trợ suspend và transaction mới |

### 7.4. Không dùng savepoint như công cụ che lỗi dữ liệu

Rollback về savepoint hữu ích cho bước tùy chọn có nghĩa nghiệp vụ cụ thể. Nhưng nếu một bước bắt buộc như giảm tồn kho hoặc ghi order bị lỗi, outer vẫn commit trong khi inner bị bỏ qua có thể làm hỏng bất biến. Test phải xác minh **bước nào được phép fail mà giao dịch tổng vẫn thành công**.

## 8. Các kiểu propagation còn lại qua tình huống thực tế

### 8.1. `SUPPORTS`: tham gia nếu có, không ép có

~~~java
@Transactional(propagation = Propagation.SUPPORTS, readOnly = true)
public OrderProjection loadOrder(UUID id) {
    return repository.findProjection(id);
}
~~~

Khi được gọi từ outer `@Transactional`, method có thể tham gia transaction đó; khi đứng độc lập, nó có thể chạy ngoài transaction. Vì vậy `SUPPORTS` không thích hợp nếu một thao tác **bắt buộc** có snapshot/transaction atomicity cụ thể.

### 8.2. `NOT_SUPPORTED`: tạm dừng outer rồi chạy không có transaction

~~~java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
public Report previewRemoteReport() {
    return externalClient.loadReport();
}
~~~

Phù hợp cho một số thao tác không cần giữ database transaction khi gọi dependency ngoài. Tuy nhiên, nếu method này **ghi JDBC** bằng connection auto-commit, những thay đổi đó có thể commit độc lập và không bị outer rollback. Đừng coi `NOT_SUPPORTED` là “không có side effect”.

### 8.3. `MANDATORY`: buộc caller phải quản lý transaction

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public void insertOrderItem(...) {
    // Chỉ hợp lệ khi đã có transaction hiện tại.
}
~~~

Với service cần ghi order và item nguyên tử, `MANDATORY` có thể diễn tả precondition: caller phải có transaction. Integration test nên kiểm chứng **gọi ngoài transaction bị từ chối**, còn gọi từ outer transaction hoạt động.

### 8.4. `NEVER`: bắt lỗi khi vô tình có transaction

~~~java
@Transactional(propagation = Propagation.NEVER)
public void callNonTransactionalBoundary() {
    // Framework phát hiện transaction active thì báo lỗi.
}
~~~

Khi đứng độc lập, method chạy không có transaction; khi caller có transaction active, Spring phát exception. Đây không phải biện pháp bảo đảm mọi dependency bên trong đều không có transaction riêng (ví dụ external service vẫn có transaction của nó).

### 8.5. Bảng quyết định theo mục tiêu

| Nhu cầu nghiệp vụ | Chọn xét trước | Cần kiểm chứng |
|---|---|---|
| Order + items + outbox cùng commit | `REQUIRED` / một transaction outer | Không có partial write khi lỗi |
| Audit thất bại cũng phải lưu | `REQUIRES_NEW` trên bean khác | Audit còn khi outer rollback; không FK tới uncommitted parent |
| Bước optional rollback riêng, outer vẫn commit | `NESTED` nếu savepoint hỗ trợ | Optional không còn, main còn |
| Read query có thể chạy cả trong/ngoài transaction | `SUPPORTS` | Snapshot/consistency đáp ứng hợp đồng |
| HTTP call không nên giữ outer transaction | `NOT_SUPPORTED` hoặc tách boundary | Không vô tình commit JDBC side effect ngoài ý muốn |
| Inner writer phải luôn có transaction caller | `MANDATORY` | Gọi ngoài bị từ chối |
| Operation phải tránh transaction active | `NEVER` | Gọi trong transaction báo lỗi |

## 9. Proxy và self-invocation: annotation có thể không được thực thi

Spring `@Transactional` thường được áp dụng bằng **AOP proxy**. Lời gọi từ bean ngoài đi qua proxy có thể áp propagation; lời gọi nội bộ cùng object bằng `this` thường **bỏ qua proxy**.

~~~java
@Service
class IncorrectWorkflow {
    @Transactional
    public void outer() {
        independentAudit(); // self-invocation, KHÔNG đi qua proxy.
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void independentAudit() {
        // Không mở T2 theo annotation khi được gọi trực tiếp từ outer().
    }
}
~~~

Nếu outer đang trong T1, câu SQL ở method tự gọi có thể **vẫn tham gia T1**, vì T1 đã tồn tại; điều bị bỏ qua là propagation `REQUIRES_NEW` của inner method. Đây là bẫy dễ gây false positive nếu JUnit dùng `new Workflow(...)` hoặc Mockito `@InjectMocks` rồi khẳng định transaction được quản lý.

Giải pháp ưu tiên: đặt method inner vào **bean khác** và inject qua constructor, hoặc dùng `TransactionTemplate` rõ khi thật sự cần boundary khác. Không nên sửa bằng cách làm mọi method public rồi hy vọng self-call sẽ đi qua proxy.

**Môi trường khác:** AspectJ weaving có thể intercept self-invocation theo cơ chế khác; bài này tập trung proxy mode phổ biến trong Spring Boot. Kiểu proxy interface/class, method visibility và `final` cũng ảnh hưởng advice; hãy kiểm tra bean thật khi test propagation.

## 10. Ví dụ chạy thật: cùng PostgreSQL nhưng ba kết quả khác nhau

Phần thực hành xây ba phép thử độc lập:

1. `REQUIRES_NEW`: audit **commit**, business **rollback** khi outer ném unchecked exception.
2. `REQUIRED`: inner đánh dấu shared transaction rollback-only; outer bắt exception nhưng cuối cùng nhận `UnexpectedRollbackException`, **không có row nào commit**.
3. `NESTED`: một bước inner rollback tới savepoint; outer tiếp tục và **commit hai row chính**.

Các ví dụ dùng **Spring JDBC** để tập trung vào propagation thay vì persistence context của JPA. Kết quả phụ thuộc vào transaction manager phù hợp với `DataSource` và PostgreSQL thật; không dùng mock transaction manager.

### 10.1. Điều kiện và dependency

Giả định:

- Java 17+, Spring Boot 3.1+ với `spring-boot-starter-jdbc`, `spring-boot-starter-test`, `spring-boot-testcontainers`.
- JUnit Jupiter, AssertJ, PostgreSQL Testcontainers và JDBC driver.
- Docker daemon có thể pull/chạy image `postgres:16-alpine`.
- Spring Boot tạo transaction manager JDBC (ví dụ `JdbcTransactionManager`) quản lý đúng `DataSource`; bài `NESTED` yêu cầu JDBC savepoints.
- Ứng dụng có migration tạo hai bảng test ở phần tiếp theo; snippets không tự tạo một project chạy độc lập.
- Các service được Spring component scan/import, và JUnit **không** có `@Transactional` trên test method hoặc class.

Dependency Gradle (Groovy DSL) minh họa:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Phiên bản thư viện do Spring Boot BOM quản lý theo dự án. Nếu dùng Maven thì áp dụng artifact tương ứng trong test scope. Với Boot trước 3.1, `@ServiceConnection` chưa tồn tại; có thể dùng `@DynamicPropertySource` và quản lý Testcontainers lifecycle tương ứng thay vì copy annotation mới vào project cũ.

### 10.2. Schema PostgreSQL cho bài thực hành

~~~sql
-- Ví dụ migration cần tồn tại trong ứng dụng test.
create table tx_demo_business (
    id uuid primary key,
    run_key varchar(120) not null,
    phase varchar(60) not null
);

create table tx_demo_audit (
    id uuid primary key,
    run_key varchar(120) not null,
    outcome varchar(60) not null
);

create index idx_tx_demo_business_run
    on tx_demo_business(run_key);

create index idx_tx_demo_audit_run
    on tx_demo_audit(run_key);
~~~

Hai bảng **không có FK với nhau** để tránh `REQUIRES_NEW` tham chiếu đến parent chưa commit trong T1. `run_key` là khóa riêng của một test, không phải dữ liệu production; cách tổ chức bảng chỉ để minh họa.

### 10.3. `@ServiceConnection` đến PostgreSQL Testcontainers

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgPropagationITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot lấy JDBC connection details từ container, không cần hard-code mapped port. Nếu test slice như `@JdbcTest` có cơ chế thay test datasource, phải tường minh dùng PostgreSQL thật và đảm bảo Spring JDBC transaction manager trỏ đúng datasource. Ví dụ này chọn `@SpringBootTest` vì cần **nhiều service beans và transaction interceptors**.

### 10.4. Bean inner với `REQUIRES_NEW`

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class IndependentAuditService {

    private final JdbcTemplate jdbc;

    IndependentAuditService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String runKey) {
        jdbc.update(
            "insert into tx_demo_audit(id, run_key, outcome) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, "ATTEMPTED");
    }
}
~~~

`IndependentAuditService` phải là bean do Spring quản lý và được **gọi qua reference được inject**. Nhờ vậy, method `recordAttempt` có một logical transaction scope khác và physical transaction mới khi outer đang hoạt động.

### 10.5. Bean inner với `REQUIRED` và lỗi

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class RequiredFailingStep {

    private final JdbcTemplate jdbc;

    RequiredFailingStep(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRED)
    public void writeThenFail(String runKey) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, "INNER_REQUIRED");

        throw new IllegalStateException("inner required failed");
    }
}
~~~

Ở đây lỗi ném ra **ngoài** method inner để transaction interceptor áp dụng rollback rules. Nếu method tự catch rồi return, ví dụ không còn kiểm chứng chính tình huống `REQUIRED` đánh dấu rollback-only.

### 10.6. Outer workflow gọi cả hai bean

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PropagationWorkflow {
    private final JdbcTemplate jdbc;
    private final IndependentAuditService audit;
    private final RequiredFailingStep required;

    PropagationWorkflow(
            JdbcTemplate jdbc,
            IndependentAuditService audit,
            RequiredFailingStep required) {
        this.jdbc = jdbc;
        this.audit = audit;
        this.required = required;
    }

    @Transactional
    public void outerFailsAfterIndependentAudit(String runKey) {
        writeBusiness(runKey, "OUTER_MAIN");

        // REQUIRES_NEW: riêng T2, commit trước khi T1 kết thúc.
        audit.recordAttempt(runKey);

        // T1 rollback, T2 audit vẫn đã commit.
        throw new IllegalStateException("outer failed");
    }

    @Transactional
    public void outerCatchesRequiredFailure(String runKey) {
        writeBusiness(runKey, "OUTER_BEFORE");

        try {
            // REQUIRED: cùng T1, exception qua inner proxy.
            required.writeThenFail(runKey);
        } catch (IllegalStateException expected) {
            // Outer vẫn tiếp tục, nhưng T1 đã rollback-only.
        }

        writeBusiness(runKey, "OUTER_AFTER");
        // Return bình thường; commit bên ngoài có thể phát
        // UnexpectedRollbackException.
    }

    private void writeBusiness(String runKey, String phase) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), runKey, phase);
    }
}
~~~

**Quan trọng:** `PropagationWorkflow` và hai inner services là **ba Spring beans**. Không thay `audit.recordAttempt(...)` hoặc `required.writeThenFail(...)` bằng lời gọi nội bộ cùng class qua `this`, vì khi đó propagation của inner method có thể bị bỏ qua.

## 11. JUnit integration test: xác nhận commit/rollback sau khi proxy kết thúc

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.UnexpectedRollbackException;

@SpringBootTest
@Import(PgPropagationITConfig.class)
class PropagationSemanticsIT {

    @Autowired PropagationWorkflow workflow;
    @Autowired JdbcTemplate jdbc;

    private String runKey;

    @BeforeEach
    void createOwnerKey() {
        // Tạo ownership trước khi ghi dữ liệu.
        runKey = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void cleanupOwnerRows() {
        if (runKey != null) {
            jdbc.update(
                "delete from tx_demo_audit where run_key = ?",
                runKey);
            jdbc.update(
                "delete from tx_demo_business where run_key = ?",
                runKey);
        }
    }

    private long businessCount() {
        Long count = jdbc.queryForObject(
            "select count(*) from tx_demo_business where run_key = ?",
            Long.class, runKey);
        return count;
    }

    private long auditCount() {
        Long count = jdbc.queryForObject(
            "select count(*) from tx_demo_audit where run_key = ?",
            Long.class, runKey);
        return count;
    }

    @Test
    void requiresNewAuditCommitsEvenWhenOuterRollsBack() {
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isZero();

        assertThatThrownBy(() ->
                workflow.outerFailsAfterIndependentAudit(runKey))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("outer failed");

        // Query sau khi outer proxy hoàn tất rollback.
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isEqualTo(1);
    }

    @Test
    void requiredInnerMarksSharedTransactionRollbackOnly() {
        assertThatThrownBy(() ->
                workflow.outerCatchesRequiredFailure(runKey))
            .isInstanceOf(UnexpectedRollbackException.class);

        // OUTER_BEFORE, INNER_REQUIRED, OUTER_AFTER đều rollback.
        assertThat(businessCount()).isZero();
        assertThat(auditCount()).isZero();
    }
}
~~~

Hai test dùng **PostgreSQL thật** được cấp qua Spring context, không mở transaction ở test method. Vì vậy câu query sau lời gọi service nhìn thấy **committed state hoặc kết quả rollback cuối cùng**, không chỉ các row đang chờ commit trong cùng transaction.

### 11.1. Vì sao không đặt `@Transactional` lên lớp test này?

Nếu đánh dấu JUnit method `@Transactional`, Spring TestContext thường mở một **test-managed transaction** và rollback sau test. `PropagationWorkflow` dùng `REQUIRED` có thể tham gia transaction của test, thay đổi **đúng propagation đang được kiểm chứng**. Ngoài ra, `UnexpectedRollbackException` có thể xuất hiện ở mốc kết thúc test khác với mốc caller kỳ vọng, dẫn đến assertion sai.

Khi mục tiêu là kiểm chứng **commit/rollback của service**, hãy để service proxy thực sự điều khiển transaction và query sau khi boundary đó kết thúc.

### 11.2. Kết quả mong đợi là gì?

| Test | Row business còn lại **trước cleanup** | Row audit còn lại **trước cleanup** | Exception |
|---|---:|---:|---|
| Outer + `REQUIRES_NEW` audit | 0 | 1 | `IllegalStateException` từ outer |
| Outer + `REQUIRED` inner fail được catch | 0 | 0 | `UnexpectedRollbackException` khi outer muốn commit |

Nếu test đầu ghi cả business lẫn audit bằng một transaction, nó đang không kích hoạt `REQUIRES_NEW` như dự định. Nếu test thứ hai có row business đã commit, cần kiểm tra interceptor, rollback rules và transaction manager.

### 11.3. Bài test này **chưa** chứng minh điều gì?

- Chưa kiểm tra `NESTED`; phần sau dùng savepoint riêng.
- Chưa kiểm tra API HTTP hoặc mapping lỗi `409`/`500`.
- Chưa chứng minh một outbox event đã được publish vào Kafka.
- Chưa kiểm tra lỗi deadlock/connection pool hết connection khi nhiều transaction chạy song song.
- Chưa bao phủ checked exception/custom rollback rules hay `@Async`.

Các vấn đề này thuộc integration tests khác hoặc những mở rộng có điều kiện; không cố gộp hết vào một assertion “hai row đã xóa”.

## 12. JUnit integration test cho `NESTED` với JDBC savepoint

Để tránh tự động phụ thuộc self-invocation/AOP trong bài thử savepoint, ví dụ này dùng `TransactionTemplate` với `PROPAGATION_NESTED` tường minh. Đặt vào một class test sử dụng **JDBC transaction manager** và container cấu hình như trên:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgPropagationITConfig.class)
class SavepointSemanticsIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager txManager;

    private void insert(String key, String phase) {
        jdbc.update(
            "insert into tx_demo_business(id, run_key, phase) " +
            "values (?, ?, ?)",
            UUID.randomUUID(), key, phase);
    }

    private long count(String key, String phase) {
        return jdbc.queryForObject(
            "select count(*) from tx_demo_business " +
            "where run_key = ? and phase = ?",
            Long.class, key, phase);
    }

    @Test
    void nestedFailureRollsBackToSavepointAndOuterCommits() {
        String key = "it-savepoint-" + UUID.randomUUID();

        TransactionTemplate outer = new TransactionTemplate(txManager);
        TransactionTemplate nested = new TransactionTemplate(txManager);
        nested.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_NESTED);

        try {
            outer.executeWithoutResult(status -> {
                insert(key, "MAIN_BEFORE");

                assertThatThrownBy(() ->
                    nested.executeWithoutResult(nestedStatus -> {
                        insert(key, "OPTIONAL");
                        throw new IllegalStateException("optional failed");
                    }))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessageContaining("optional failed");

                // Sau rollback TO SAVEPOINT, outer vẫn tiếp tục.
                insert(key, "MAIN_AFTER");
            });

            // Query bên ngoài physical transaction đã commit.
            assertThat(count(key, "MAIN_BEFORE")).isEqualTo(1);
            assertThat(count(key, "OPTIONAL")).isZero();
            assertThat(count(key, "MAIN_AFTER")).isEqualTo(1);
        } finally {
            jdbc.update(
                "delete from tx_demo_business where run_key = ?", key);
        }
    }
}
~~~

### 12.1. Khi test `NESTED` không chạy được

Nếu `txManager` là manager không hỗ trợ savepoint, Spring có thể báo lỗi như `NestedTransactionNotSupportedException` hoặc exception từ resource/driver. Đừng bắt mọi lỗi rồi cho PASS. Hãy kiểm tra:

1. `@Autowired PlatformTransactionManager` thực sự là **JDBC transaction manager** cho `DataSource` đang được test.
2. JDBC driver/database hỗ trợ savepoint.
3. Transaction outer đang hoạt động khi inner `PROPAGATION_NESTED` được gọi.
4. Cấu hình manager cho phép nested transactions.
5. Không có JPA persistence context cache entity làm dữ liệu sau rollback savepoint lệch trạng thái bộ nhớ.

**Không thay `NESTED` thành `REQUIRES_NEW` chỉ để test xanh.** Kết quả khi outer rollback sẽ khác; hai semantics phục vụ hai yêu cầu khác nhau.

### 12.2. Bài thử mở rộng: outer rollback sau nested thành công

Thêm một case:

~~~java
assertThatThrownBy(() ->
    outer.executeWithoutResult(status -> {
        insert(key, "MAIN");
        nested.executeWithoutResult(inner -> {
            insert(key, "NESTED_SUCCESS");
        });
        throw new IllegalStateException("outer finally failed");
    }))
    .isInstanceOf(IllegalStateException.class);

assertThat(count(key, "MAIN")).isZero();
assertThat(count(key, "NESTED_SUCCESS")).isZero();
~~~

Phác thảo này được đặt trong cùng môi trường setup/cleanup như ví dụ chính, dùng `outer`, `nested`, `insert`, `count` đã được tạo. Nó chứng minh **nested thành công không commit độc lập**: outer rollback thì mọi thay đổi trong transaction vật lý vẫn bị hoàn tác.

## 13. Khả năng nhìn thấy dữ liệu và vấn đề connection pool

### 13.1. Inner `REQUIRES_NEW` không đọc được uncommitted state như một phần outer

Giả sử T1 insert đơn hàng `orders(id = O)` nhưng chưa commit. T2 được gọi với `REQUIRES_NEW`:

~~~sql
-- T1: một connection đang giữ transaction chưa commit.
insert into orders(id, ...) values (:orderId, ...);

-- T2: connection/physical transaction khác.
select * from orders where id = :orderId;
~~~

T2 không mặc nhiên thấy order `O` vì T1 chưa commit. Với PostgreSQL isolation thông thường, SELECT có thể trả 0 row. Nếu T2 cố insert audit child có FK `order_id → orders.id`, việc kiểm tra FK có thể phải chờ T1 kết thúc, tạo lock wait/timeout. Nhưng T1 đang **suspend và đợi T2 hoàn tất**, nên cấu trúc đó có thể bị kẹt bởi chính nó.

Không dùng `REQUIRES_NEW` để vượt qua quy tắc visibility hoặc atomicity của database. Nếu audit phải ghi nhận một request trước khi order tồn tại, định danh độc lập như `requestKey` sẽ hợp lý hơn một FK tới order chưa commit.

### 13.2. Connection pool test bị timeout có thể không phải lỗi Docker

Trong CI, một test với pool `maximumPoolSize=1` có thể chạy `REQUIRED` bình thường nhưng `REQUIRES_NEW` bị đợi connection. Khi sự cố xuất hiện:

- Kiểm tra pool size, số transaction outer đồng thời và độ sâu `REQUIRES_NEW`.
- Kiểm tra outer có giữ connection trong lúc inner yêu cầu connection không.
- Kiểm tra deadlock DB, timeouts, SQL chờ khóa và connection leak.
- Phân biệt **connection acquisition timeout** với **row lock timeout** và lỗi network Docker.

Một phép thử cố ý cấu hình pool nhỏ có thể hữu ích để phát hiện nguy cơ, nhưng đừng đưa nó vào suite bắt buộc với timeout kéo dài làm CI treo. Nên kiểm tra throughput/connection budget bằng test tải có kiểm soát và monitoring tương ứng.

### 13.3. `NESTED` vẫn dùng cùng snapshot/connection theo physical transaction

Savepoint không tạo một transaction độc lập để đọc phiên bản dữ liệu đã commit mới từ ngoài. `NESTED` vẫn chịu isolation của physical transaction outer, giữ những khóa đã lấy theo semantics database. Rollback về savepoint có thể giải phóng các khóa được lấy **sau savepoint** theo quy tắc PostgreSQL, nhưng không nên dùng savepoint như cơ chế điều phối lock giữa các service/thread.

## 14. Propagation, transaction manager và nhiều nguồn dữ liệu

Một dự án có thể đồng thời sử dụng:

- Spring JDBC/JPA với PostgreSQL cho order.
- Kafka producer/consumer.
- Redis cache.
- Payment Service hoặc database khác.

`@Transactional` chỉ điều phối những resource mà **transaction manager được chọn** quản lý. Nếu có nhiều `PlatformTransactionManager`, phải chỉ định đúng manager/qualifier; propagation của manager PostgreSQL không tự mở một transaction nguyên tử bao gồm Kafka, Redis và Payment Service.

~~~java
@Transactional(transactionManager = "orderTransactionManager")
public void createOrder(...) {
    // Các thao tác thuộc orderTransactionManager được quản lý.
}
~~~

Tên bean `orderTransactionManager` chỉ mang tính minh họa. Khi dự án có hai datasource, lời gọi inner với transaction manager khác **không nên được suy luận** là đang tham gia cùng transaction vật lý của outer. Sự kết hợp hai local transactions không tương đương một distributed transaction ACID; cần thiết kế boundary, lỗi giữa hai commit và cơ chế phục hồi tương ứng.

### 14.1. Trong reactive stack, transaction context khác JDBC

Với R2DBC, Spring thường dùng `ReactiveTransactionManager` và Reactor Context; transaction JDBC imperative chủ yếu dùng resource binding trên thread. Các nguyên tắc propagation về phạm vi có thể liên quan, nhưng **khả năng hỗ trợ một propagation cụ thể** (đặc biệt `NESTED`/savepoint) phụ thuộc manager và driver. Không copy bài test `JdbcTransactionManager` thành `TransactionalOperator` rồi giả định kết quả giống hệt.

Một pipeline có `subscribe()` thủ công, `@Async` hoặc một Kafka listener khác thread không tự kế thừa transaction JDBC hiện tại. Khi muốn kiểm tra transaction consumer, hãy kiểm chứng từ entry point listener và transaction manager thực sự của consumer đó.

## 15. HTTP, outbox, event listener và ranh giới sau commit

### 15.1. Transaction của API không kéo theo transaction của consumer

~~~mermaid
flowchart LR
    HTTP[HTTP request] --> CTRL[Controller]
    CTRL --> TX1[OrderService transaction T1]
    TX1 --> ORD[(Orders)]
    TX1 --> BOX[(Outbox)]
    BOX --> PUB[Outbox Publisher]
    PUB --> K[(Kafka)]
    K --> L[Payment Listener]
    L --> TX2[Payment transaction]
    TX2 --> P[(Payment DB)]
~~~

Order + outbox thường cần **cùng physical transaction T1** để:

- Nếu tạo order thất bại, không có event outbox đã commit báo đơn tồn tại.
- Nếu tạo order commit, outbox row tương ứng tồn tại để publisher gửi lại khi broker tạm lỗi.

Nếu `OutboxService.insert` dùng `REQUIRES_NEW` trong khi outer order đang chưa commit, có thể xảy ra **event về đơn chưa tồn tại** hoặc FK visibility/lock wait; đó thường là sai boundary cho transactional outbox.

### 15.2. `@TransactionalEventListener(AFTER_COMMIT)` và inner độc lập

Một event listener đăng ký phase `AFTER_COMMIT` có thể được kích hoạt khi **transaction mà nó gắn với** commit. Với inner `REQUIRES_NEW`, mốc commit T2 xảy ra **trước** outer T1:

~~~text
Outer T1 begins
  Inner T2 REQUIRES_NEW begins
    publish application event trong T2
  Inner T2 commits -> listener gắn T2 có thể chạy AFTER_COMMIT
Outer T1 later rolls back
~~~

Nếu listener phát tín hiệu “order đã tạo thành công” từ T2, downstream có thể nghe event dù order T1 không commit. Test cần kiểm tra mốc **event thuộc transaction nào**, không chỉ annotation listener có tên `AFTER_COMMIT`.

Ngược lại, khi listener chạy sau commit, transaction ban đầu đã hoàn tất quyết định commit; code listener có thao tác ghi DB mới có thể cần transaction **riêng phù hợp**, tùy hợp đồng. Không giả định mọi JDBC write trong callback sau commit sẽ được commit tự động như một phần của transaction ban đầu.

### 15.3. Outbox khác audit

| Tác vụ | Có nên độc lập khỏi outer? | Lý do |
|---|---|---|
| Outbox mô tả order thực sự đã commit | Thường **không** | Cần atomicity với order |
| Audit “request đã được thử” độc lập | Có thể **có**, theo hợp đồng | Cần lưu cả khi order fail |
| Payment được tạo bởi consumer | Tự có transaction của service khác | Không cùng resource/transaction T1 |
| HTTP call tới gateway | Không được tự đưa vào PostgreSQL ACID bằng annotation | Side effect bên ngoài không rollback theo DB |
| Notification email đã gửi | Không thể thu hồi bằng rollback SQL | Cần queue/compensation/thiết kế idempotent |

Propagation là công cụ **thực hiện một quyết định nghiệp vụ về tính nguyên tử**, không phải cách làm mọi phụ thuộc thành một transaction xuyên mạng.

## 16. Các ngộ nhận và tín hiệu chẩn đoán

| Ngộ nhận hoặc triệu chứng | Nguyên nhân khả dĩ | Cách kiểm chứng |
|---|---|---|
| “Inner có `@Transactional` nên luôn commit riêng” | `REQUIRED` mặc định tham gia transaction ngoài | Query sau outer rollback, kiểm tra scope |
| “Outer bắt inner exception thì outer chắc chắn commit” | Inner `REQUIRED` đã đánh dấu rollback-only | Mong đợi `UnexpectedRollbackException` và không có row |
| “`NESTED` đã commit nên không bị outer rollback” | Savepoint không tạo transaction vật lý mới | Test outer rollback sau nested success |
| “`REQUIRES_NEW` không thể bị lỗi connection” | Outer giữ connection, inner cần connection mới | Pool metrics, acquisition timeout |
| “Audit FK được tới order chưa commit” | T2 không thấy T1, có thể chờ constraint lock | Test FK và timeout trên PostgreSQL thật |
| “`@Transactional` bên trong cùng class vẫn áp dụng propagation” | Self-invocation bypass proxy | Tách bean và so sánh committed state |
| “`@Transactional` trên JUnit test giúp kiểm chứng service commit” | Test-managed rollback có thể che commit | Bỏ outer test transaction, query sau service proxy |
| “`NESTED` luôn có ở JPA và R2DBC” | Manager/driver có thể không hỗ trợ savepoint | Xác định transaction manager và integration test |
| “`NOT_SUPPORTED` nghĩa là không ghi gì” | JDBC bên ngoài tx có thể auto-commit | Test row còn sau outer rollback |
| “Spring rollback mọi checked exception” | Default rollback rules phụ thuộc exception/policy | Test checked + `rollbackFor` cụ thể |
| “Transactional outbox có thể dùng REQUIRES_NEW để chắc chắn lưu” | Outbox có thể commit dù order không commit | Test lỗi outer, kiểm tra order/outbox cùng biến mất |
| “Connection refused là lỗi propagation” | Docker, datasource hoặc broker config sai | Preflight Testcontainers và query smoke test |

### 16.1. Đọc log nhưng không coi log là oracle cuối

Log `Creating new transaction`, `Suspending current transaction` hoặc `Participating in existing transaction` giúp chẩn đoán, nhưng có thể bị thay đổi theo phiên bản Spring/log configuration. **Test nên assert dữ liệu** bằng SQL độc lập:

~~~sql
select phase, count(*)
from tx_demo_business
where run_key = :runKey
group by phase;

select outcome, count(*)
from tx_demo_audit
where run_key = :runKey
group by outcome;
~~~

Một testcase `REQUIRED` rollback có thể không còn row nào để group; điều đó **đúng** nếu transaction đã rollback. Trong test `REQUIRES_NEW`, audit được commit nhưng business không; đó là bằng chứng cụ thể về độc lập của inner.

### 16.2. Exception có thể xuất hiện tại commit

Không phải lỗi transaction nào cũng ném tại dòng `jdbc.update(...)`. Với JPA, optimistic conflict hoặc constraint có thể hiện ra tại flush/commit. Với `REQUIRED` và rollback-only, `UnexpectedRollbackException` có thể ném khi outer proxy kết thúc. Do vậy:

- Bắt lỗi ở **boundary bao trọn lời gọi qua proxy** nếu mục tiêu là nhận biết outcome transaction.
- Không chỉ đặt `assertThatThrownBy` quanh một inner helper rồi suy đoán kết quả cuối.
- Nếu HTTP controller có exception handler, xác minh mapping đúng contract sau khi lỗi từ transaction proxy truyền ra.
- Không dùng `@Transactional` test wrapper rồi bỏ qua sự khác nhau về thời điểm commit.

## 17. Thiết kế ma trận kiểm thử propagation

| ID | Given / When | Kết quả cần quan sát | Phạm vi |
|---|---|---|---|
| PROP-01 | Outer `REQUIRED` gọi inner `REQUIRED`, cả hai thành công | Cả hai row commit cùng nhau | Spring JDBC → PostgreSQL |
| PROP-02 | Inner `REQUIRED` lỗi và outer không bắt | Tất cả row rollback, exception truyền ra | Spring transaction |
| PROP-03 | Inner `REQUIRED` lỗi, outer bắt rồi return | Không có row; thường `UnexpectedRollbackException` | Rollback-only |
| PROP-04 | Inner `REQUIRES_NEW` commit, outer rollback | Chỉ row inner còn | Hai physical transactions |
| PROP-05 | Inner `REQUIRES_NEW` rollback, outer bắt rồi commit | Chỉ row outer còn nếu quy tắc nghiệp vụ cho phép | Hai physical transactions |
| PROP-06 | `NESTED` lỗi, rollback về savepoint | Row outer commit, row nested fail không còn | JDBC savepoint |
| PROP-07 | `NESTED` thành công, outer rollback | Không row nào còn | Một physical transaction |
| PROP-08 | `MANDATORY` được gọi ngoài transaction | Báo lỗi precondition, không side effect | Transaction advice |
| PROP-09 | `NEVER` được gọi từ outer transaction | Báo lỗi precondition | Transaction advice |
| PROP-10 | `NOT_SUPPORTED` ghi JDBC trong lúc outer active | Nếu auto-commit, row inner có thể còn sau outer rollback | Transaction suspension |
| PROP-11 | Self-invocation sang method `REQUIRES_NEW` | Không có commit độc lập như dự đoán | AOP proxy |
| PROP-12 | `REQUIRES_NEW` trong pool hẹp và concurrent outer | Không treo vô hạn; failure/metrics có thể chẩn đoán | Pool/concurrency |
| PROP-13 | Outbox insert trong same transaction order | Order/outbox cùng commit hoặc cùng rollback | API + PostgreSQL |
| PROP-14 | Event T2 `AFTER_COMMIT`, T1 rollback | Listener side effect được đánh giá theo commit của T2 | Spring event lifecycle |

**Không nhất thiết chạy toàn bộ matrix trong một class.** Các bài test savepoint cần manager JDBC; event/listener có lifecycle riêng; stress connection pool có thể chạy trong nhóm chịu tải. Tách theo boundary giúp lỗi có nguyên nhân rõ.

## 18. Fixture và vòng đời test để ổn định trong CI

### 18.1. Ownership cho từng case

Trong các ví dụ, `run_key` riêng giúp:

- Truy vấn chỉ record do test hiện tại sở hữu.
- Cleanup row audit/business dù một test ném exception.
- Chạy song song không va chạm unique key hoặc xóa nhầm row khác.
- Ghi nhận dấu vết khi CI timeout/truy vết kết quả thất bại.

`@AfterEach` thường chạy sau assertion failure khi JUnit vẫn điều khiển process, nhưng **không được bảo đảm** khi JVM bị kill cứng. Nếu môi trường DB được tái sử dụng, cần chính sách scan orphan theo run key hoặc cô lập schema/container cho job.

### 18.2. Không xóa trước khi assert

Một sai lầm nguy hiểm:

~~~java
try {
    workflow.execute(runKey);
} finally {
    cleanup(runKey);
}
assertThat(countRows(runKey)).isZero();
~~~

Test này có thể PASS vì cleanup đã xóa row sai được commit! Phải quan sát kết quả **sau boundary transaction nhưng trước teardown**, rồi mới dọn dữ liệu. `@AfterEach` thích hợp cho cleanup; assert phải nằm trong test method trước thời điểm đó.

### 18.3. Docker và Postgres thật

Với propagation, H2/mock repository không thay thế PostgreSQL vì:

- Connection pool và cơ chế suspend có thể khác.
- FK visibility, isolation và deadlock/lock timeout khác engine.
- JDBC savepoint support và transaction error semantics phụ thuộc driver.
- Timing của flush/commit giữa Hibernate và database không thể suy ra chỉ từ mock.

Testcontainers cung cấp PostgreSQL cùng hệ quản trị cần kiểm chứng. Cần bảo đảm Docker daemon, quyền truy cập, image được pull và cổng ánh xạ có thể được JVM test kết nối. Không nên gán lỗi Docker startup thành lỗi `UnexpectedRollbackException` hay lỗi propagation.

### 18.4. Checklist CI

- [ ] Test runner thực sự discover những class `*IT`; build compile PASS không có nghĩa integration tests đã chạy.
- [ ] Service và inner method là Spring beans; các lời gọi phải đi qua proxy đúng boundary.
- [ ] Test method không bị bao ngoài bởi test-managed `@Transactional` khi cần xem commit thật.
- [ ] `DataSource` và `PlatformTransactionManager` cùng quản lý một PostgreSQL Testcontainers instance.
- [ ] Database migration test phản ánh schema/constraint cần thiết cho case.
- [ ] `REQUIRES_NEW` có connection pool đủ headroom cho concurrency/nesting depth.
- [ ] `NESTED` chỉ bật khi manager và JDBC driver hỗ trợ savepoint.
- [ ] Query theo run key sau transaction kết thúc, trước cleanup.
- [ ] Cleanup theo owner và FK, không dùng `deleteAll()` trên DB dùng chung.
- [ ] Event/broker/downstream side effect được kiểm tra tách biệt nếu phạm vi test bao gồm messaging.
- [ ] Có timeout hữu hạn, log transaction/SQLSTATE cần thiết và container logs khi lỗi.
- [ ] Test chạy đơn lẻ, chạy lại, chạy song song không phụ thuộc thứ tự hay context cache.

## 19. Bài tập thực hành

### Bài tập A — Dự đoán row nào còn

Cho:

~~~java
@Transactional
public void outer() {
    insert("A");
    inner(); // Giả định gọi QUA proxy của bean khác.
    throw new IllegalStateException("outer failed");
}
~~~

Hãy điền bảng khi `inner()` insert `"B"` và return bình thường:

| Propagation inner | `A` sau outer rollback | `B` sau outer rollback | Giải thích |
|---|---|---|---|
| `REQUIRED` | Không | Không | Cùng transaction vật lý |
| `REQUIRES_NEW` | Không | **Có** | T2 commit riêng trước khi T1 rollback |
| `NESTED` | Không | Không | Savepoint không commit độc lập |
| `NOT_SUPPORTED` | Không | Có thể có | Nếu JDBC ghi auto-commit khi chạy ngoài tx |

Điều kiện `NOT_SUPPORTED` còn tùy dependency/connection và việc inner ghi có thực sự commit không; cần test bằng DB thật. Giả định các lệnh SQL đều hợp lệ và không có FK/uncommitted-parent làm inner bị block.

### Bài tập B — Vì sao `UnexpectedRollbackException`?

~~~java
@Transactional
public void outer() {
    insert("A");
    try {
        requiredInner.failAfterWrite();
    } catch (IllegalStateException ignored) {}
    insert("C");
}
~~~

**Câu hỏi:**

1. Inner có propagation nào thì `UnexpectedRollbackException` dễ xuất hiện khi outer commit?
2. Nếu inner đặt `REQUIRES_NEW`, kết quả khác ở điểm nào?
3. Nếu inner đặt `NESTED` và manager hỗ trợ savepoint, outer có thể commit A/C không?
4. Nếu inner là method cùng class được gọi bằng `this`, kết luận có thay đổi không?

**Đáp án định hướng:** Với `REQUIRED` được gọi qua proxy, exception unchecked làm shared transaction rollback-only. `REQUIRES_NEW` rollback T2 riêng, outer có thể tiếp tục commit nếu catch lỗi và không tự rollback. `NESTED` rollback savepoint và outer có thể commit, nếu semantics nghiệp vụ cho phép. Self-invocation có thể bỏ qua advice của inner, nên phải xem outer transaction/exception handling thay vì chỉ nhìn annotation.

### Bài tập C — Phát hiện lỗi thiết kế outbox

Một ứng dụng tạo order trong T1, còn `OutboxService.insertOrderCreated` được gắn `REQUIRES_NEW`; service sau đó gọi gateway và rollback T1 khi gateway trả `503`.

Hãy xác định:

1. Event outbox có thể còn khi order không tồn tại không?
2. Nếu outbox có FK tới order chưa commit, điều gì có thể xảy ra?
3. Boundary đúng để ghi order + outbox cùng commit là gì?
4. Test API–DB phải assert những row nào sau lỗi?
5. Có được suy ra Kafka đã nhận message chỉ vì outbox đã commit không?

**Đáp án định hướng:** T2 outbox có thể commit độc lập trước khi T1 rollback hoặc bị block do FK/visibility. Để bảo đảm tính nguyên tử, ghi order và outbox trong cùng physical transaction, thường `REQUIRED`. Test assert không có order/outbox sai sau rollback. Broker delivery và consumer effect phải được kiểm chứng riêng.

### Bài tập D — Thiết kế nested savepoint cho bước tùy chọn

Một workflow nhập dữ liệu ghi:

~~~text
INSERT batch_header
INSERT optional_metadata    (có thể fail)
INSERT batch_summary
COMMIT toàn batch
~~~

Hợp đồng cho phép thiếu optional metadata nhưng không cho phép thiếu header/summary. Hãy:

1. Thiết kế transaction outer và savepoint inner.
2. Viết test chứng minh metadata lỗi thì header/summary vẫn commit.
3. Viết test outer fail sau nested thành công thì **tất cả** rollback.
4. Giải thích vì sao chuyển metadata sang `REQUIRES_NEW` tạo khác biệt nghiệp vụ.
5. Nêu điều kiện transaction manager/JDBC cần kiểm tra trước khi chọn `NESTED`.

### Câu hỏi tự đánh giá cuối bài

- Transaction logic khác transaction vật lý ở đâu?
- Vì sao `REQUIRES_NEW` có thể tốn connection thứ hai và bị self-block bởi FK?
- Khi outer bắt lỗi từ `REQUIRED`, vì sao vẫn có `UnexpectedRollbackException`?
- Khi nào savepoint không hỗ trợ hoặc không tương thích JPA entity state?
- Với `NOT_SUPPORTED`, tại sao một câu SQL vẫn có thể commit?
- Khi HTTP response thất bại, dữ liệu đã commit bởi inner `REQUIRES_NEW` có tự biến mất không?
- Những điều gì `@Transactional` **không** bảo đảm cho Kafka, HTTP gateway và payment service?

## 20. Tổng kết

**Propagation quyết định quan hệ giữa các phạm vi transaction, không chỉ quyết định một method có annotation hay không.** `REQUIRED` chia sẻ transaction vật lý; inner bị lỗi có thể đánh dấu rollback-only và khiến outer nhận `UnexpectedRollbackException` dù đã catch exception. `REQUIRES_NEW` mở transaction độc lập: inner có thể commit khi outer rollback, nhưng cần connection riêng và phải tránh tham chiếu parent chưa commit. `NESTED` dùng savepoint khi JDBC/transaction manager hỗ trợ, cho phép rollback một bước rồi outer tiếp tục, nhưng **outer rollback vẫn xóa mọi thay đổi nested**. Những propagation khác giúp diễn đạt yêu cầu chạy có/không có transaction, song đều cần lời gọi đi qua đúng Spring proxy và manager.

Trong kiểm thử tích hợp, hãy dùng **PostgreSQL Testcontainers**, JUnit, Spring TestContext, fixture có run key riêng và các phép đọc SQL sau khi transaction kết thúc để chứng minh outcome commit/rollback thực sự. Đối với API, outbox và messaging, hãy giữ đúng phạm vi atomicity; không dùng một annotation Spring để giả định rằng các dịch vụ, broker và database khác cùng rollback. Cách thiết kế này giúp bộ test bắt đúng lỗi propagation, rollback-only, savepoint, transaction boundary và side effect một cách có thể tái lập trong CI.
