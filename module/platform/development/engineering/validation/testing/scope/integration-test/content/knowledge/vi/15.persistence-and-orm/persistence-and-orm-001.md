# Repository, ORM, JDBC driver và database phối hợp thế nào

> **Chương:** Persistence và ORM  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả vai trò riêng của **Repository**, **JPA/ORM provider**, **JDBC**, **connection pool**, **database engine** và **transaction manager** trên đường đọc/ghi dữ liệu.
2. Giải thích vì sao một lời gọi **repository.save(...)** không đồng nghĩa SQL đã chạy, dữ liệu đã commit hoặc constraint đã được kiểm chứng.
3. Phân biệt **persistence context/first-level cache**, dirty checking, flush, commit, lazy loading và N+1 queries.
4. Xác định tầng nào chịu trách nhiệm về unique constraint, foreign key, lock, isolation, lỗi driver và chuyển đổi exception.
5. Viết integration test với **JUnit 5, Spring TestContext, MockMvc, Spring Data JPA, PostgreSQL và Testcontainers** để quan sát HTTP response và dữ liệu đã ghi thật.
6. Lựa chọn **@DataJpaTest** hoặc **@SpringBootTest**, dựng fixture an toàn, kiểm tra transaction, và cô lập dữ liệu khi chạy CI song song.

## 1. Câu hỏi trung tâm: từ repository.save(...) đến bản ghi PostgreSQL

Giả sử Inventory Service có nghiệp vụ **giữ hàng**: khách đặt hai sản phẩm thuộc một SKU còn ba đơn vị; hệ thống phải tạo một reservation và giảm tồn kho từ ba xuống một. Trong Spring Boot sử dụng JPA, mã service có thể chỉ cần:

~~~java
@Transactional
public ReservationResult reserve(CreateReservationCommand command) {
    Stock stock = stockRepository.findForUpdate(command.sku())
        .orElseThrow(() -> new SkuNotFoundException(command.sku()));

    stock.reserve(command.quantity());
    Reservation reservation = reservationRepository.save(
        new Reservation(command.orderId(), stock, command.quantity())
    );

    return ReservationResult.from(reservation);
}
~~~

Nhưng đoạn mã ngắn này đặt ra nhiều câu hỏi quan trọng khi kiểm thử tích hợp:

- **stockRepository** và **reservationRepository** có phải code bạn tự viết SQL không, hay Spring Data tạo implementation?
- **Hibernate** biết cột nào trong bảng stock đã thay đổi bằng cách nào?
- **JDBC driver** xử lý gì khi Hibernate muốn chạy câu **UPDATE** hoặc **INSERT**?
- Transaction được mở, lấy connection, flush, commit và release ở thời điểm nào?
- Unique key của **order_id**, foreign key tới **stock** và **CHECK(available >= 0)** được kiểm tra ở Java hay PostgreSQL?
- Nếu **save(...)** trả về một object nhưng đến lúc commit database từ chối, test cần xác minh điều gì?
- Nếu hai request cùng giữ đơn vị hàng cuối cùng, repository có tự đảm bảo không oversell không?

Để trả lời, trước hết phải phân biệt rõ các tầng.

## 2. Bản đồ các tầng của persistence

~~~mermaid
flowchart TD
    HTTP[HTTP API / Controller] --> S[Application Service / @Transactional]
    S --> R[Spring Data Repository interface / proxy]
    R --> E[JPA EntityManager]
    E --> H[ORM provider: Hibernate]
    H --> D[DataSource / HikariCP connection pool]
    D --> J[JDBC driver: PostgreSQL JDBC]
    J --> DB[(PostgreSQL server)]
    DB --> J
    J --> H
    H --> E
    E --> R
    R --> S
    S --> HTTP
~~~

**Repository** là giao diện thao tác dữ liệu ở mức domain/application. **ORM** chuyển biểu diễn object/entity và truy vấn JPA thành thao tác SQL. **JDBC driver** là cầu nối giao thức giữa Java và database. **Database engine** thực thi SQL, kiểm tra constraint, điều phối lock, transaction và lưu trữ bền vững.

| Tầng | Chịu trách nhiệm chính | Ví dụ | Điều không nên mặc định |
|---|---|---|---|
| **Controller / API** | Nhận HTTP, validation đầu vào, phản hồi status/body | POST /v1/reservations | HTTP 201 không tự chứng minh row đã commit đúng |
| **Application service** | Điều phối nghiệp vụ và transaction boundary | Kiểm tra stock, ghi reservation | Không tự thay database constraint hoặc lock |
| **Repository** | API truy vấn/lưu aggregate/entity | findById, save, findForUpdate | Interface không phải SQL driver |
| **JPA** | Chuẩn API persistence cho Java | EntityManager, @Entity, @Id | JPA là specification, không phải một database |
| **Hibernate ORM** | Implementation JPA: mapping, dirty checking, SQL generation, flush | INSERT/UPDATE/SELECT | Không bảo đảm mọi query hiệu quả, không tự chữa N+1 |
| **Spring transaction manager** | Thiết lập/commit/rollback transaction theo cấu hình | JpaTransactionManager | Không bao phủ Kafka hay transaction ngoài process một cách mặc định |
| **DataSource / pool** | Quản lý connection để tái sử dụng và giới hạn tài nguyên | HikariCP | Connection pool không phải ORM |
| **JDBC API/driver** | Gửi SQL/bind parameter/nhận result, kết nối PostgreSQL | org.postgresql.Driver | Driver không quyết định quy tắc nghiệp vụ |
| **PostgreSQL** | Thực thi SQL, khóa, isolation, constraint, index, commit | UNIQUE, FK, CHECK | Database không biết mặc định status HTTP phải trả là gì |

**Một điểm dễ nhầm:** Nhiều lập trình viên nói “JPA gọi database”. Thực tế **JPA định nghĩa API**, **Hibernate triển khai ORM**, Hibernate dùng **JDBC**, còn JDBC driver giao tiếp bằng giao thức riêng với PostgreSQL. Một ứng dụng Spring Data JDBC sẽ có đường đi khác (không có Hibernate persistence context); bài này tập trung vào **Spring Data JPA + Hibernate**.

## 3. Một lần đọc dữ liệu đi qua những gì?

Giả sử có method:

~~~java
Optional<Stock> stock = stockRepository.findById("SKU-42");
~~~

Một đường đi thông thường:

1. **Spring Data JPA** cung cấp proxy/implementation cho interface repository.
2. Repository sử dụng **EntityManager** để thực hiện thao tác tìm entity.
3. **Hibernate** kiểm tra **persistence context** hiện tại để xem entity theo khóa đã được quản lý chưa.
4. Khi cần truy vấn database, Hibernate sinh SQL phù hợp với dialect/mapping.
5. Hibernate lấy connection từ **DataSource/connection pool** (thời điểm lấy có thể khác tùy transaction và chiến lược của provider).
6. **JDBC driver** gửi câu lệnh đã bind parameter tới PostgreSQL.
7. PostgreSQL dùng index/plan phù hợp, trả rows về driver.
8. Hibernate chuyển rows thành object entity, quản lý trạng thái entity trong persistence context.
9. Repository trả **Optional<Stock>** cho service.

SQL có thể tương đương:

~~~sql
SELECT s.sku, s.available, s.version
FROM stock s
WHERE s.sku = ?;
~~~

**Không phải lúc nào cũng có một SELECT**. Nếu entity đã được quản lý trong cùng persistence context, Hibernate có thể dùng lại instance từ **first-level cache** mà không cần truy vấn SQL mới. Nếu ứng dụng bật second-level cache hoặc dùng query/cấu hình khác, đường đi còn phức tạp hơn. Vì vậy cần quan sát SQL thật khi muốn xác nhận số query.

### 3.1. findById khác getReferenceById

- **findById(id)** thường tìm dữ liệu ngay hoặc trả empty nếu không có, tùy trạng thái persistence context.
- **getReferenceById(id)** có thể trả một proxy/reference trước khi cần truy vấn. Khi truy cập thuộc tính ngoài ID, Hibernate mới cần load dữ liệu; nếu session đã đóng có thể phát sinh **LazyInitializationException**, hoặc nếu row không tồn tại có thể lỗi entity-not-found.

Không nên kiểm tra “row tồn tại” bằng việc chỉ gọi **getReferenceById(...)** rồi không truy cập thêm gì. Và đừng suy ra **không có SELECT ngay lúc gọi** là database không được sử dụng trong test.

### 3.2. Optional của repository không phải Optional của HTTP

**Optional<Stock>** là hợp đồng Java giữa repository và service. Khi database không có row, service thường phải chuyển thành một kết quả nghiệp vụ phù hợp, ví dụ **404 SKU_NOT_FOUND** trong API. Repository không tự quyết định HTTP status; controller/advice là tầng cuối ánh xạ lỗi.

## 4. Một lần ghi dữ liệu không đơn giản là repository.save()

Đường ghi trong Hibernate có ba pha quan trọng:

**Thứ nhất — Thao tác trên Java entity:** ứng dụng tạo entity mới, thay đổi field của managed entity, gọi save/persist/merge nếu cần.

**Thứ hai — Flush:** ORM đồng bộ những thay đổi đang chờ trong persistence context xuống database bằng SQL. Flush có thể xảy ra trước commit, trước một số query hoặc khi chủ động gọi **EntityManager.flush()**, tùy flush mode và logic.

**Thứ ba — Commit:** transaction manager đề nghị database commit. Nếu không có lỗi, thay đổi được commit theo hợp đồng transaction/database; những session/connection khác có thể quan sát theo isolation level của chúng.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant S as @Transactional Service
    participant E as EntityManager/Hibernate
    participant J as JDBC Driver
    participant P as PostgreSQL
    C->>S: reserve(orderId, SKU, quantity)
    S->>E: findForUpdate(SKU)
    E->>J: SELECT ... FOR UPDATE
    J->>P: SQL + transaction
    P-->>S: Managed Stock
    S->>S: stock.reserve(quantity)
    S->>E: save(new Reservation)
    Note over E: Dirty checking / pending INSERT
    S-->>C: Service returns through transaction proxy
    E->>J: flush UPDATE / INSERT
    J->>P: execute SQL + constraints
    S->>P: COMMIT via transaction manager/JDBC
    P-->>C: Completion or exception
~~~

Sơ đồ thể hiện thứ tự khái niệm, **không cam kết chính xác thời điểm phát từng INSERT/UPDATE**. Ví dụ chiến lược IDENTITY generation có thể cần INSERT sớm để lấy khóa, còn UUID có thể được cấp trước insert. Với phương thức **@Transactional** được gọi qua Spring proxy, commit hoàn tất trước khi lời gọi proxy trả kết quả thành công cho controller; nếu flush/commit lỗi, controller có thể nhận exception thay vì một kết quả thành công.

### 4.1. save, persist, merge và dirty checking

Với entity mới, Spring Data JPA **save(...)** thông thường dùng **persist(...)**. Với entity được xem là tồn tại, nó thường dùng **merge(...)**. Cách xác định entity mới phụ thuộc chiến lược ID/version/Persistable và các cấu hình khác.

Nếu **Stock** đã được Hibernate quản lý trong persistence context, bạn có thể gọi:

~~~java
Stock stock = stockRepository.findForUpdate(sku).orElseThrow();
stock.setAvailable(stock.getAvailable() - 2);
// Trong @Transactional, Hibernate có thể tự UPDATE khi flush.
~~~

Không nhất thiết phải gọi **stockRepository.save(stock)** thêm một lần để Hibernate nhận ra field đã thay đổi; **dirty checking** có thể thực hiện việc đó khi entity vẫn managed.

Nếu entity đã **detached**, thay đổi field không tự động được flush qua context mới. **merge** có ngữ nghĩa khác với sửa managed entity và có thể trả một instance managed khác. Trong test tích hợp, hãy quan sát SQL và state cuối thay vì dựa vào việc một object Java đã có giá trị mới.

### 4.2. saveAndFlush không phải commit

~~~java
reservationRepository.saveAndFlush(reservation);
~~~

**saveAndFlush** yêu cầu flush thay đổi đang chờ xuống database. Nó hữu ích khi muốn phát hiện nhiều lỗi constraint sớm hơn, nhưng **flush không đồng nghĩa commit**. Một transaction vẫn có thể rollback sau flush; các transaction khác chưa chắc thấy dữ liệu chưa commit.

Các constraint PostgreSQL cũng có thể được khai báo **DEFERRABLE** và chỉ được kiểm tra ở commit hoặc thời điểm được đặt lại; bởi vậy không thể khẳng định mọi lỗi database chắc chắn xuất hiện ở saveAndFlush. Một test chỉ gọi saveAndFlush rồi đọc object Java chưa bảo đảm dữ liệu đã commit.

### 4.3. Các trường hợp lỗi bị phát hiện ở những thời điểm khác nhau

| Vấn đề | Có thể bị phát hiện ở đâu? | Test nên kiểm tra |
|---|---|---|
| Input quantity âm | Bean Validation/controller hoặc service | HTTP 400; không truy cập DB khi không cần |
| Field entity null nhưng cột NOT NULL | Bean Validation hoặc DB lúc INSERT/flush | Lỗi đúng loại và không có row dở dang |
| Trùng order_id | PostgreSQL UNIQUE lúc thực thi INSERT hoặc commit nếu deferred | Trả conflict theo hợp đồng; không giảm stock lần hai |
| SKU tham chiếu không có | FK của PostgreSQL hoặc service check | Không có reservation mồ côi |
| available < 0 | Service invariant và CHECK constraint | Không commit stock âm |
| Hai transaction tranh một SKU | DB lock/isolation/optimistic version | Không oversell; kết quả cuối đúng |
| Connection bị ngắt | JDBC driver/pool/transaction | Rollback/exception an toàn, không báo thành công giả |

ORM hỗ trợ mapping và kiểm tra một số rule; **database là lớp bảo vệ cuối** đối với những invariant được biểu diễn thành constraint/lock. Kiểm thử với PostgreSQL thật giúp phát hiện lỗi mà H2 hoặc mock repository có thể bỏ sót.

## 5. Persistence context, cache và lazy loading

### 5.1. Persistence context không phải database

**Persistence context** thường gắn với **EntityManager** trong một phạm vi transaction/request tùy cấu hình. Nó theo dõi identity của các entity managed và những thay đổi chưa được flush.

Ví dụ:

~~~java
Stock first = entityManager.find(Stock.class, "SKU-42");
Stock second = entityManager.find(Stock.class, "SKU-42");
assertSame(first, second);
~~~

Trong **cùng persistence context**, hai lần tìm cùng entity key thường trả cùng instance. Điều này **không chứng minh có hai SELECT**, và cũng **không chứng minh database đã phản ánh giá trị vừa sửa**.

Khi test muốn nhìn trạng thái database thực:

~~~java
entityManager.flush(); // Đồng bộ SQL pending, chưa commit.
entityManager.clear(); // Loại managed instances khỏi persistence context.
Stock reloaded = entityManager.find(Stock.class, "SKU-42");
~~~

Việc **flush + clear** giúp tránh nhận lại entity đang managed trong cùng context, nhưng vẫn có thể đọc dữ liệu **chưa commit trong transaction hiện tại**. Muốn chứng minh commit bền vững, cần kết thúc transaction rồi đọc từ transaction/connection khác với isolation phù hợp. Ngoài ra, một truy vấn JdbcTemplate bên ngoài EntityManager có thể tránh **first-level cache**, nhưng nếu cùng transaction nó vẫn có thể thấy thay đổi chưa commit.

### 5.2. Lazy loading và N+1

Giả sử **Reservation** có quan hệ **@ManyToOne(fetch = LAZY)** tới Stock. Một endpoint trả danh sách 100 reservations rồi với mỗi row lại đọc **reservation.getStock().getSku()** hoặc trường Stock khác có thể gây **N+1 queries**:

~~~text
1 query lấy 100 reservations
+ N query tải stock liên quan (tùy identity/cache và data)
~~~

Hệ quả là latency và số round trips tăng, nhất là với database ở mạng khác. Một integration test không chỉ assert số row; khi có yêu cầu performance, nên quan sát **SQL count/query plan** và dùng truy vấn phù hợp: projection/DTO query, **JOIN FETCH**, EntityGraph hoặc batching có kiểm soát.

**Không eager hóa mọi association** để “chữa” N+1 vì có thể tạo truy vấn lớn, cartesian product hoặc fetch thừa. Cần đo truy vấn thật cho endpoint cụ thể.

### 5.3. Open Session in View và LazyInitializationException

Trong ứng dụng web Spring, cấu hình kiểu **Open EntityManager in View** có thể kéo dài thời gian tồn tại của persistence context vào giai đoạn render response. Khi đó controller/JSON serialization có thể vô tình kích hoạt SQL sau khi service transaction đã kết thúc.

Nếu tắt cơ chế này hoặc entity đã detached, truy cập lazy association ngoài session có thể gây **LazyInitializationException**. Integration test qua HTTP có thể bắt được lỗi trả JSON này. Cách thiết kế dễ bảo trì là **map entity sang DTO tại ranh giới service/transaction phù hợp**, không trả trực tiếp toàn bộ entity graph từ REST API.

Khi kiểm thử, xác định cấu hình **spring.jpa.open-in-view** theo thực tế dự án, không mặc định bật hoặc tắt mà không biết hệ quả. Không dùng test **@Transactional** để vô tình giữ session mở lâu hơn production rồi kết luận serialization an toàn.

## 6. Transaction manager và JDBC connection phối hợp

### 6.1. @Transactional thực sự bao quanh điều gì?

Với Spring Data JPA, Spring thường sử dụng **JpaTransactionManager** trong ứng dụng có JPA phù hợp. Khi gọi một phương thức service được Spring quản lý qua proxy có **@Transactional**:

1. Transaction interceptor tạo hoặc tham gia một transaction theo propagation.
2. EntityManager được gắn với phạm vi thực thi thích hợp; connection có thể được lấy khi cần SQL.
3. Các repository gọi trong cùng transaction có thể chia sẻ persistence context/connection theo cơ chế Spring.
4. Khi method hoàn thành, interceptor quyết định commit hoặc rollback theo chính sách, exception và transaction state.
5. Hibernate flush các thay đổi cần thiết; JDBC gửi SQL và commit/rollback tới PostgreSQL.

~~~java
@Service
class ReservationService {
    @Transactional
    public ReservationResult reserve(CreateReservationCommand command) {
        // Truy vấn, lock, update stock và ghi reservation.
    }
}
~~~

Với Spring AOP proxy, một **lời gọi nội bộ qua this.reserve(...)** trong cùng class thường **không đi qua proxy**, nên không được áp dụng transaction advice như khi bean khác gọi method. Tương tự, đặt **@Transactional** trên method không được Spring quản lý hoặc gọi từ constructor có thể không có tác dụng như mong đợi.

### 6.2. Rollback mặc định không phải mọi exception

Trong Spring declarative transaction, chính sách mặc định thường rollback với **RuntimeException** và **Error**, không mặc nhiên rollback với mọi checked exception. Có thể cấu hình **rollbackFor** hoặc các quy tắc khác.

~~~java
@Transactional(rollbackFor = PaymentGatewayCheckedException.class)
public void doSomething() throws PaymentGatewayCheckedException {
    // ...
}
~~~

Đây là minh họa cú pháp; exception và method cần tồn tại trong ứng dụng. Kiểm thử tích hợp phải thiết kế đúng loại lỗi thực sự được throw và quan sát trạng thái database sau khi lỗi xảy ra, không chỉ assert một exception.

### 6.3. Spring transaction không tự phủ lên Kafka và service khác

Một transaction JPA ở Order Service không tự làm commit PostgreSQL và publish Kafka thành một giao dịch atomic xuyên hai hệ thống. Nếu code ghi DB thành công rồi gửi Kafka thất bại, có nguy cơ dữ liệu đã commit nhưng event không đến.

Đối với luồng **API → service → database → messaging**, xem xét **transactional outbox**, retry và idempotent consumer theo hợp đồng. Test riêng:

- Database đã ghi gì sau request?
- Outbox row có được tạo trong cùng DB transaction không?
- Publisher đưa event lên broker khi nào?
- Consumer đã xử lý bao nhiêu lần và có ghi trùng không?

Một bài chỉ gọi **repository.save(...)** và nhận entity không chứng minh được Kafka consumer hay hệ thống đích đã cập nhật.

### 6.4. Isolation và khóa

JPA có API lock như **LockModeType.PESSIMISTIC_WRITE** hoặc **OPTIMISTIC**. Điều gì xảy ra ở database phụ thuộc dialect, isolation level, transaction và engine.

| Cơ chế | Ý nghĩa | Bằng chứng cần test |
|---|---|---|
| **PESSIMISTIC_WRITE** | Yêu cầu khóa phù hợp khi đọc/sửa dữ liệu trong transaction | Hai request cạnh tranh không cập nhật cùng stock sai |
| **@Version optimistic locking** | Dùng version check khi cập nhật managed entity | Conflicting concurrent update bị phát hiện/giải quyết |
| **DB unique constraint** | Không có hai rows cùng business key | Duplicate command không tạo hai reservations |
| **CHECK available >= 0** | Không cho stock âm ở DB | Race/error vẫn không commit giá trị âm |
| **Transaction isolation** | Quy định khả năng đọc các phiên bản dữ liệu và hiện tượng concurrent | Scenario hai connection/transaction thực, không chỉ một luồng |

**Đọc rồi ghi trong hai transaction khác nhau** có thể phá invariant ngay cả khi method repository hoạt động đúng riêng lẻ. Để kiểm tra concurrency, phải kích hoạt **hai request/transaction thực sự gần đồng thời** và assert state cuối; hai lời gọi tuần tự không đủ bằng chứng.

## 7. Ví dụ ứng dụng: giữ hàng bằng Spring Data JPA và PostgreSQL

### 7.1. Hợp đồng nghiệp vụ được chọn

Ta xây một ví dụ nhất quán để quan sát các tầng:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-101",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Các quy tắc của **ví dụ**:

1. SKU tồn tại và **available >= quantity > 0**: giữ hàng, giảm available, tạo reservation trạng thái **RESERVED**, trả **201**.
2. SKU không tồn tại: trả **404 SKU_NOT_FOUND**; không tạo reservation.
3. Không đủ hàng: trả **409 OUT_OF_STOCK**; không giảm stock và không tạo reservation.
4. Mỗi **orderId** chỉ được gắn với một reservation; database có unique constraint. Ví dụ tối giản chưa tự triển khai chính sách idempotent retry; cần bổ sung một nghiệp vụ rõ ràng để trả **200/409** khi request trùng.
5. Một lần giữ hàng phải nằm trong **một transaction**: không được commit trừ stock mà thiếu reservation hoặc ngược lại.

Phân biệt **bất biến nghiệp vụ** với cơ chế cài đặt:

~~~text
Before: stock.available = 3, reservations(orderId=ORD-101) = 0
Action: POST giữ quantity = 2
After:  stock.available = 1, reservations(orderId=ORD-101) = 1
~~~

Điều cuối cần test là **trạng thái sau commit**, không chỉ object response.

### 7.2. Schema qua migration

Giả định ứng dụng quản lý schema bằng **Flyway** hoặc **Liquibase**, với PostgreSQL:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('RESERVED'))
);

CREATE INDEX idx_reservations_sku ON reservations(sku);
~~~

**Ràng buộc thiết kế:**

- **stock.sku** là primary key.
- **reservations.sku** là foreign key; reservation không thể trỏ tới stock vắng mặt.
- **order_id UNIQUE** là phòng tuyến cuối chống bản ghi trùng business key.
- **available >= 0** và **quantity > 0** được bảo vệ cả khi một code path bỏ qua validation của service.
- **version** cho phép minh họa optimistic versioning, dù service bên dưới chọn **PESSIMISTIC_WRITE** để tuần tự hóa việc cập nhật stock.

Trong dự án thực, không nên mặc định **spring.jpa.hibernate.ddl-auto=create-drop** rồi bỏ qua migrations. Integration test có giá trị vì sử dụng **schema cùng migration và database dialect mà ứng dụng kỳ vọng ở production**.

### 7.3. Entity Stock và dirty checking

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "stock")
class Stock {

    @Id
    @Column(name = "sku", length = 100, nullable = false)
    private String sku;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Stock() {
        // JPA yêu cầu constructor truy cập được bởi provider.
    }

    Stock(String sku, int available) {
        this.sku = sku;
        this.available = available;
    }

    String getSku() {
        return sku;
    }

    int getAvailable() {
        return available;
    }

    void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (available < quantity) {
            throw new OutOfStockException(sku);
        }
        available -= quantity;
    }
}
~~~

Ở ví dụ này, **Stock** là entity được Hibernate quản lý sau khi truy vấn từ repository. Khi gọi **stock.reserve(2)** trong transaction, Hibernate có thể nhận biết **available** thay đổi và phát lệnh **UPDATE** khi flush. Không cần gọi **save(stock)** nếu entity vẫn managed.

**@Version** thường giúp Hibernate kiểm tra phiên bản khi cập nhật; chi tiết câu SQL/version increment phụ thuộc provider và lock mode. Nếu nhiều transaction đồng thời sửa một entity mà không có bảo vệ phù hợp, optimistic conflict có thể xuất hiện. Bài sau cần test riêng cạnh tranh đồng thời; không dùng một request đơn lẻ để khẳng định chiến lược locking đã đủ.

### 7.4. Entity Reservation và quan hệ lazy

~~~java
import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

enum ReservationStatus {
    RESERVED
}

@Entity
@Table(name = "reservations")
class Reservation {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "reservation_id", nullable = false)
    private UUID reservationId;

    @Column(name = "order_id", nullable = false, unique = true)
    private String orderId;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "sku", nullable = false)
    private Stock stock;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private ReservationStatus status;

    protected Reservation() {}

    Reservation(String orderId, Stock stock, int quantity) {
        this.orderId = orderId;
        this.stock = stock;
        this.quantity = quantity;
        this.status = ReservationStatus.RESERVED;
    }

    UUID getReservationId() { return reservationId; }
    String getOrderId() { return orderId; }
    Stock getStock() { return stock; }
    int getQuantity() { return quantity; }
    ReservationStatus getStatus() { return status; }
}
~~~

**@ManyToOne(fetch = LAZY)** biểu diễn quan hệ ở cấp object. Trong database, quan hệ này là **cột reservations.sku** và một foreign key tới **stock.sku**. Hibernate quyết định lúc nào tải Stock liên quan theo hành vi access/fetch graph, còn PostgreSQL quyết định có cho phép một giá trị FK được commit hay không.

**Không trả thẳng entity JPA ra HTTP** trong ví dụ. DTO riêng giúp tránh lazy-loading trong JSON serialization, vòng tham chiếu và vô tình công khai cột nội bộ.

### 7.5. Spring Data Repository interfaces

~~~java
import java.util.Optional;
import java.util.UUID;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface StockRepository extends JpaRepository<Stock, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select s from Stock s where s.sku = :sku")
    Optional<Stock> findForUpdate(@Param("sku") String sku);
}

interface ReservationRepository
        extends JpaRepository<Reservation, UUID> {

    long countByOrderId(String orderId);
}
~~~

Không phải tự viết implementation của **StockRepository** hoặc **ReservationRepository**: Spring Data JPA có thể sinh proxy/implementation từ interface. Truy vấn **@Query** ở ví dụ này là **JPQL theo entity Stock và property s.sku**, không phải câu SQL trực tiếp theo tên bảng.

Khi gọi **findForUpdate(...)**, Hibernate diễn giải query và lock mode thành SQL phù hợp với dialect PostgreSQL. Với nhiều truy vấn, có thể có SQL **FOR UPDATE** hoặc hình thức lock tương đương. Test muốn bảo đảm khóa thực tế cần chạy **hai transaction/connection đồng thời** chứ không chỉ kiểm tra annotation xuất hiện.

### 7.6. Application service là ranh giới transaction

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CreateReservationCommand(
    String orderId, String sku, int quantity
) {}

record ReservationResult(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Không đủ hàng cho SKU: " + sku);
    }
}

class SkuNotFoundException extends RuntimeException {
    SkuNotFoundException(String sku) {
        super("Không tìm thấy SKU: " + sku);
    }
}

@Service
class ReservationService {
    private final StockRepository stocks;
    private final ReservationRepository reservations;

    ReservationService(
            StockRepository stocks,
            ReservationRepository reservations) {
        this.stocks = stocks;
        this.reservations = reservations;
    }

    @Transactional
    public ReservationResult reserve(CreateReservationCommand command) {
        Stock stock = stocks.findForUpdate(command.sku())
            .orElseThrow(
                () -> new SkuNotFoundException(command.sku())
            );

        stock.reserve(command.quantity());
        Reservation reservation = reservations.save(
            new Reservation(
                command.orderId(),
                stock,
                command.quantity()
            )
        );

        return new ReservationResult(
            reservation.getReservationId(),
            reservation.getOrderId(),
            stock.getSku(),
            reservation.getQuantity(),
            reservation.getStatus().name()
        );
    }
}
~~~

**Tại sao logic đặt tại service?**

- Transaction chứa cả thay đổi **Stock** và tạo **Reservation**.
- Repository không phải nơi định nghĩa response 201/409.
- Entity method **reserve(...)** bảo vệ invariant cơ bản về số lượng.
- PostgreSQL còn bảo vệ invariant bằng CHECK/UNIQUE/FK và lock thực.

**Giới hạn minh họa:** Method chưa có hành vi idempotent cho **orderId trùng**. UNIQUE constraint có thể từ chối INSERT lúc flush/commit; nếu muốn API báo **409 IDEMPOTENCY_CONFLICT** hoặc trả reservation cũ, cần thêm xử lý nhất quán với concurrency và mapping exception rõ ràng. Không được giả định đoạn code này đã bảo đảm retry an toàn chỉ vì có unique key.

### 7.7. Controller, validation và HTTP error mapping

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record ReservationRequest(
        @NotBlank String orderId,
        @NotBlank String sku,
        @Positive int quantity
) {}

record ApiError(String code, String message) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<ReservationResult> reserve(
            @Valid @RequestBody ReservationRequest request) {
        var command = new CreateReservationCommand(
            request.orderId(),
            request.sku(),
            request.quantity()
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(service.reserve(command));
    }
}

@RestControllerAdvice
class ReservationErrorAdvice {
    @ExceptionHandler(SkuNotFoundException.class)
    ResponseEntity<ApiError> notFound(SkuNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("SKU_NOT_FOUND", ex.getMessage()));
    }

    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> noStock(OutOfStockException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("OUT_OF_STOCK", ex.getMessage()));
    }
}
~~~

Đoạn controller giả định ứng dụng có **Bean Validation provider**, ví dụ dependency Spring Boot validation starter phù hợp với Jakarta Validation. **@Positive** từ chối quantity=0 hoặc số âm; với primitive int, trường không được gửi có thể mặc định bằng 0 và cũng bị từ chối.

Controller **không trực tiếp biết JDBC driver hoặc lệnh UPDATE**. Nếu **ReservationService.reserve(...)** thành công qua proxy transaction, controller nhận một DTO đã được tạo và trả 201. Lỗi khi commit hoặc khóa database có thể đi ngược lên controller/advice; vì vậy test cần đọc database thật để xác minh kết quả.

## 8. Integration test xuyên API → ORM → JDBC → PostgreSQL

### 8.1. Cấu trúc và dependency giả định

Ví dụ dùng:

- **JUnit Jupiter** để định nghĩa test và lifecycle.
- **@SpringBootTest** để nạp controller, service, repository, Hibernate và DataSource.
- **@AutoConfigureMockMvc** để gửi request qua Spring MVC trong JVM test.
- **Testcontainers PostgreSQL** để chạy engine thật, cấp JDBC URL/user/password động.
- **JdbcTemplate** để seed fixture và **đọc lại database trực tiếp**, tránh nhầm kết quả với entity đang được cache trong persistence context.
- Migration thật tạo hai bảng đã mô tả; nếu ứng dụng kiểm tra mapping bằng **ddl-auto=validate**, cần bảo đảm mapping và migration tương thích.

~~~text
src/
 ├─ main/java/                   # Controller, service, entities, repositories
 ├─ main/resources/db/migration/ # Migration do ứng dụng quản lý
 └─ integrationTest/java/       # ReservationPersistenceIT
~~~

Nếu project đặt integration tests trong **src/integrationTest/java**, Gradle cần source set hoặc JVM Test Suite riêng được cấu hình với Spring/JUnit/Testcontainers dependencies. Nếu dùng **src/test/java**, task test mặc định thường chạy bài đó. Vị trí source set không tự quyết định rằng test là integration test; **bằng chứng tương tác thật** mới quyết định phạm vi.

### 8.2. Test class với fixture tách biệt

~~~java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void seedStock() {
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, ?, 0)
            """,
            sku, 3
        );
    }

    @AfterEach
    void cleanRowsOwnedByTest() {
        // Xóa child trước parent để thỏa FK reservations.sku.
        jdbc.update(
            "DELETE FROM reservations WHERE order_id = ?",
            orderId
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?",
            sku
        );
    }

    private int available() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            """
            SELECT count(*)
            FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
    }

    @Test
    void successfulReservationUpdatesTwoTables() throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 2
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.reservationId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.orderId").value(orderId))
            .andExpect(jsonPath("$.sku").value(sku));

        // Đọc trực tiếp PostgreSQL sau lời gọi @Transactional.
        assertEquals(1, available());
        assertEquals(1, reservationCount());

        Integer quantity = jdbc.queryForObject(
            """
            SELECT quantity FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
        assertEquals(2, quantity);
    }

    @Test
    void insufficientStockLeavesDatabaseUnchanged()
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 4
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void missingSkuDoesNotCreateReservation() throws Exception {
        String missingSku = "MISSING-" + suffix;
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", missingSku,
            "quantity", 1
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void invalidQuantityIsRejectedBeforeDatabaseWrite()
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 0
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isBadRequest());

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }
}
~~~

**Về kỹ thuật:** Ví dụ giả định JPA entities/repositories, controller, service, PostgreSQL driver, migration và Bean Validation đã được cấu hình. Import/dependency có thể khác theo major version Spring Boot/Testcontainers; đây là **mẫu học tập tích hợp trong project có sẵn**, không phải build độc lập hoàn chỉnh khi thiếu các thành phần production.

### 8.3. Vì sao assert database bằng JdbcTemplate?

Khi test gọi **mvc.perform(...)**, Spring MVC chuyển request vào service thực. **ReservationService.reserve(...)** được Spring transaction proxy bao quanh. Trong cấu hình minh họa, test method **không** gắn **@Transactional**, nên giao dịch service hoàn tất trong lời gọi request.

Sau đó **JdbcTemplate** đọc state thực từ database:

- **available = 1** chứng minh việc giảm tồn kho đã được SQL áp dụng.
- **count = 1** chứng minh có một reservation thật.
- **quantity = 2** chứng minh record chứa dữ liệu đúng, không chỉ tồn tại.
- Ở nhánh lỗi, **available không đổi** và **count=0** chứng minh không có ghi dở.

Điều này mạnh hơn chỉ assert HTTP 201. Mặt khác, **JdbcTemplate** tránh việc test vô tình nhận lại managed entity từ first-level cache Hibernate.

**Lưu ý transaction:** Nếu đặt **@Transactional** trên lớp test trong cấu hình MockMvc cùng thread, request/service có thể tham gia transaction của test. Khi đó việc đọc bằng JDBC trong cùng transaction vẫn có thể thấy dữ liệu **chưa commit**, và rollback sau test làm mất kết quả. Muốn khẳng định commit, hãy phân biệt ranh giới transaction hoặc dùng test không có test-managed transaction như trên.

### 8.4. Vì sao không mock repository trong bài này?

Nếu dùng:

~~~java
when(stockRepository.findForUpdate("SKU-42"))
    .thenReturn(Optional.of(new Stock("SKU-42", 3)));
~~~

thì không có SQL, không có PostgreSQL lock, không có FK/unique constraint, không có Hibernate dirty checking hay JDBC driver thật. Test đó có thể hữu ích cho logic service, nhưng **không kiểm tra sự phối hợp persistence** mà bài học đang nhắm đến.

### 8.5. Tại sao là integration test dù dùng MockMvc?

**MockMvc** không mở một TCP listener; nó đi qua Spring MVC servlet stack trong process test. Nhưng controller, service, transaction manager, repositories, Hibernate, JDBC pool/driver và **PostgreSQL trong Testcontainers** vẫn là những thành phần thật của ứng dụng.

Nếu mục tiêu còn bao gồm socket, TLS, proxy, network timeout hoặc một service khác gọi API qua mạng, dùng **@SpringBootTest(webEnvironment = RANDOM_PORT)** với HTTP client thật và topology phù hợp. Chỉ thay MockMvc bằng HTTP client không tự biến một database mock thành database thật, cũng không tự kiểm tra Kafka consumer.

## 9. @DataJpaTest: một slice cho repository, ORM và database

Khi mục tiêu chỉ là xác nhận mapping, SQL, entity relationship hoặc repository query, nạp cả web controller và toàn ứng dụng có thể tốn thời gian không cần thiết. **@DataJpaTest** là Spring Boot test slice tập trung vào JPA, EntityManager và repository.

### 9.1. Chọn scope theo câu hỏi cần chứng minh

| Câu hỏi | @DataJpaTest | @SpringBootTest + MockMvc |
|---|---|---|
| Entity mapping khớp schema PostgreSQL? | Phù hợp | Cũng có thể, nặng hơn |
| Repository JPQL/derived query trả đúng dữ liệu? | Phù hợp | Cũng có thể |
| FK, UNIQUE, CHECK của database hoạt động? | Phù hợp nếu dùng DB thật và flush/commit phù hợp | Phù hợp |
| Spring MVC map lỗi nghiệp vụ thành 409? | Không kiểm tra controller HTTP | Phù hợp |
| @Transactional service tạo reservation và giảm stock cùng nhau? | Cần import service/cấu hình cụ thể; không tự nạp tất cả | Phù hợp |
| Full HTTP request có dữ liệu thật sau commit? | Không có web stack theo slice mặc định | Phù hợp |
| Kafka consumer thực xử lý event? | Không thuộc slice | Chỉ phù hợp khi đã cấu hình broker/consumer thật |

### 9.2. Dùng PostgreSQL thật, tránh bị thay datasource âm thầm

Một ví dụ JPA slice:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class StockRepositoryJpaIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestEntityManager em;
    @Autowired StockRepository stocks;

    @Test
    void repositoryReadsMappedStockFromRealPostgres() {
        String sku = "SKU-JPA-" + UUID.randomUUID();
        em.persistAndFlush(new Stock(sku, 3));
        em.clear(); // Bỏ first-level cache trước khi đọc lại.

        Stock loaded = stocks.findById(sku).orElseThrow();
        assertEquals(3, loaded.getAvailable());
    }
}
~~~

Ý nghĩa:

- **@DataJpaTest** tạo context tập trung vào JPA, không tự nạp controller/service ứng dụng.
- **@AutoConfigureTestDatabase(replace=NONE)** bảo đảm không dùng embedded database để thay datasource được cấu hình trong ví dụ.
- **@DynamicPropertySource** truyền JDBC URL/cổng được Testcontainers cấp.
- **TestEntityManager.persistAndFlush(...)** tạo row qua Hibernate/JDBC trên PostgreSQL.
- **em.clear()** loại entity khỏi first-level cache để lần **findById** có thể phải truy vấn lại database.

**Giới hạn quan trọng:** @DataJpaTest thường chạy mỗi test trong một **test-managed transaction được rollback sau test**. Bài trên kiểm tra repository/mapping và thao tác SQL trong transaction đó; nó **không tự chứng minh row đã commit và vẫn tồn tại khi mở một transaction khác**.

Muốn kiểm tra commit, lock giữa nhiều connections hoặc dữ liệu phía service độc lập, phải thiết kế transaction boundary rõ ràng, ví dụ dùng **@SpringBootTest** không có test-managed transaction, hoặc các công cụ kiểm soát transaction test như **TestTransaction** khi thật sự phù hợp. Không gắn **@Commit** bừa bãi vì sẽ để lại fixture trong database chia sẻ.

### 9.3. Rủi ro khi dùng embedded database thay PostgreSQL

Một số test JPA có thể chạy rất nhanh với H2/HSQL/Derby, nhưng chúng không hoàn toàn tương đương PostgreSQL về:

- Kiểu dữ liệu **UUID, JSONB, ARRAY, TIMESTAMPTZ**, generated columns.
- Hành vi sequence/identity, SQL dialect, reserved keywords, quoting.
- Lock syntax, isolation, transaction và deadlock semantics.
- Index, operator, query plan, constraint deferral.
- Migration vendor-specific, extension và trigger.

Không phải mọi integration test đều bắt buộc PostgreSQL thật, nhưng nếu mục tiêu là xác minh **ORM + JDBC driver + database engine phối hợp đúng**, hãy kiểm tra trên engine phù hợp với production. Một test dùng H2 không thể kết luận đã kiểm tra PostgreSQL JDBC driver.

### 9.4. @ServiceConnection là lựa chọn khác cho Spring Boot phù hợp

Trong những phiên bản Spring Boot có tích hợp Testcontainers hỗ trợ, có thể dùng **@ServiceConnection** trên container để Boot tạo **connection details** thay vì tự khai báo mọi URL trong **@DynamicPropertySource**:

~~~java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
~~~

Đoạn này chỉ minh họa phần cấu hình, cần import **@ServiceConnection**, Testcontainers và dependency tích hợp Spring Boot tương ứng. Không dùng **@ServiceConnection** và **@DynamicPropertySource** mâu thuẫn cho cùng datasource mà không biết ưu tiên cấu hình. Dù chọn cách nào, container phải có vòng đời tương thích với **Spring TestContext cache**.

## 10. Quan sát SQL, JDBC connection và hành vi Hibernate

### 10.1. Bật SQL log có kiểm soát

Trong test profile, có thể dùng các mức log của Hibernate tương ứng với phiên bản:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.open-in-view=false
~~~

Với Hibernate 6, logger **org.hibernate.orm.jdbc.bind** có thể giúp quan sát binding parameter. Logger khác nhau giữa các major version. **TRACE** có thể lộ dữ liệu được bind; chỉ bật trong môi trường test an toàn và không ghi credential/token/dữ liệu người dùng thật.

**ddl-auto=validate** giúp Hibernate kiểm tra một số khác biệt entity/schema lúc khởi động. Nó không thay thế migration test, không kiểm tra toàn bộ constraint/index/performance và không tự tạo bảng thiếu. Nếu ứng dụng dùng Flyway, cho migration chạy trước validate bằng cấu hình phù hợp.

### 10.2. Đọc SQL để tìm đúng loại lỗi

Giả sử service có:

~~~java
Stock stock = stocks.findForUpdate(sku).orElseThrow();
stock.reserve(2);
reservations.save(new Reservation(orderId, stock, 2));
~~~

Các dấu hiệu cần tìm trong log/trace:

1. Query lấy stock có khóa hay không?
2. Hibernate phát **UPDATE stock SET available=?, version=? ...** khi flush không?
3. Có **INSERT INTO reservations(...)** không?
4. Bind parameter có giá trị SKU, orderId, quantity đúng không?
5. Khi database từ chối UNIQUE/FK/CHECK, exception SQLState và Spring exception translation thế nào?
6. Transaction commit hay rollback? Có connection leak hoặc connection pool timeout không?

Đừng viết test phụ thuộc hoàn toàn vào **chuỗi SQL do Hibernate sinh** trừ khi đó là điều đang kiểm chứng. SQL có thể đổi theo provider version, mapping và dialect dù kết quả nghiệp vụ tương đương. Với correctness, ưu tiên assert **state cuối và constraint**; dùng SQL inspection để chẩn đoán hoặc kiểm tra query count/performance chuyên biệt.

### 10.3. Hibernate statistics và N+1 test

Nếu nghi ngờ N+1, có thể bật Hibernate statistics trong profile test:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Sau đó quan sát số statement hoặc số entity fetch trong một scenario có fixture xác định. **Statistics có chi phí**, không cần bật toàn bộ mọi CI job. Nếu nhiều test chạy song song trên cùng SessionFactory, counter tổng hợp có thể gồm hoạt động từ test khác; nên chọn phạm vi cô lập phù hợp và tránh assertions nhạy với concurrency không kiểm soát.

Nên có ít nhất một test kiểm tra endpoint trả danh sách với dữ liệu đủ phong phú để thấy số SQL tăng theo N. Test chỉ có một reservation không thể phát hiện vấn đề N+1 đáng kể.

### 10.4. JDBC driver và connection pool không phải “một connection cố định”

**HikariCP** là connection pool phổ biến trong Spring Boot. Một **DataSource** cung cấp connection khi code cần làm việc với database; nhiều transaction đồng thời cần nhiều connection hoặc chờ pool. **PostgreSQL JDBC driver** cài đặt JDBC API để trao đổi với server.

Các lỗi thường gặp:

| Biểu hiện | Thành phần cần kiểm tra | Nguyên nhân ví dụ |
|---|---|---|
| **Connection refused** | Testcontainers lifecycle, host/port, JDBC URL | Context cache giữ URL của container đã dừng |
| **Connection is not available / timeout** | Hikari pool, transaction duration | Pool cạn vì slow queries, leak hoặc long transaction |
| **Relation does not exist** | Migration, schema, datasource | Kết nối sai database/schema hoặc migration chưa chạy |
| **Column does not exist** | Entity mapping và migration | @Column không khớp với bảng thật |
| **Could not extract ResultSet** | JDBC driver/result mapping | Kiểu dữ liệu không tương thích hoặc SQL sai |
| **ConstraintViolationException** của Hibernate | DB constraints và SQL flush | UNIQUE/FK/CHECK bị vi phạm |
| **LazyInitializationException** | Hibernate session/persistence context | Dùng lazy association khi session đóng |
| **Deadlock detected / lock timeout** | DB locks, isolation, thứ tự update | Hai transaction tranh resources theo thứ tự khác nhau |

**Một lưu ý về exception:** **Hibernate ConstraintViolationException** (lỗi persistence) không phải **jakarta.validation.ConstraintViolationException** (Bean Validation); dù tên gần nhau, chúng được phát sinh ở những tầng khác nhau. Spring có thể chuyển SQLException/JPA exception sang họ **DataAccessException**, nhưng loại cụ thể còn phụ thuộc tình huống/translator.

## 11. Test những ranh giới dễ bị bỏ sót

### 11.1. UNIQUE bảo vệ dữ liệu nhưng không đủ cho idempotency

Một business key như **orderId** được đặt unique để tránh hai reservation được lưu cho cùng đơn. Tuy nhiên request duplicate có thể xảy ra khi client retry vì timeout:

~~~text
Request lần 1: DB commit reservation thành công,
                nhưng HTTP response bị mất.
Request lần 2: cùng orderId/sku/quantity.
~~~

Nếu service đơn giản cố INSERT lại, PostgreSQL từ chối UNIQUE. Dữ liệu không bị trùng, nhưng client có thể nhận lỗi server không mong muốn. Idempotency hoàn chỉnh thường cần:

- Định nghĩa rõ khóa idempotency và những trường request tham gia xác định “cùng lệnh”.
- Trả cùng kết quả đã lưu khi retry có nội dung tương đương.
- Từ chối khi cùng key nhưng payload khác theo contract.
- Chịu được hai request cùng key **đến đồng thời**, không chỉ truy vấn exists rồi insert theo cách dễ race.
- Kiểm tra sau lỗi commit/timeout rằng không có side effect lặp.

**Bài test mạnh:** gửi request lần đầu qua API thật, gửi lại cùng key, kiểm tra reservationId và số lượng tồn kho không thay đổi lần hai; sau đó thử cùng key với payload khác. Đừng chỉ assert repository.countByOrderId=1 khi chưa chắc request retry đã được xử lý xong.

### 11.2. Test rollback thật: hai thao tác phải cùng transaction

Để kiểm tra rollback khi insert reservation thất bại, cần có failure point tái lập được, chẳng hạn một unique constraint vi phạm **sau khi** entity Stock đã bị sửa trong transaction.

Một scenario mô tả:

~~~gherkin
Scenario: Lỗi ghi reservation không làm mất stock
  Given SKU-A có available = 3
  And orderId ORD-DUP đã có một reservation hợp lệ
  When có yêu cầu mới gây lỗi UNIQUE order_id trong lúc giữ hàng
  Then hệ thống trả lỗi đã được định nghĩa trong contract
  And available của SKU-A không bị giảm do lần thất bại
  And không có reservation mới được commit
~~~

Đây là **mục tiêu thiết kế**, không phải test đã được hiện thực bởi service tối giản mục 7. Cần bổ sung mapping exception và một fixture **nhất quán nghiệp vụ**: reservation có sẵn phải tương thích với stock và lịch sử giữ hàng. Trong JPA, lỗi có thể chỉ xuất hiện ở **flush/commit**, vì vậy không thể kiểm tra rollback bằng cách giả định save() luôn ném ngay.

### 11.3. Test hai request tranh stock

Hãy seed **available=1** cho một SKU, sau đó gửi hai request với **orderId khác nhau nhưng cùng SKU** qua hai transaction/connection độc lập:

~~~text
Request A ───────┐
                 ├── stock SKU-X (available = 1)
Request B ───────┘
~~~

Kỳ vọng theo hợp đồng giữ hàng:

- **Chỉ một** request giữ hàng thành công.
- **Chỉ một** reservation được commit.
- **available=0**, không âm.
- Request còn lại bị từ chối theo hợp đồng, hoặc được retry/giải quyết rõ nếu hệ thống dùng optimistic lock.

Để test có giá trị:

1. Dùng một **barrier/latch ở test harness** hoặc tác nhân có điều khiển để tạo overlap thực, không đặt sleep mơ hồ trong production.
2. Không dùng test-managed transaction duy nhất cho cả hai request.
3. Đảm bảo database connection pool đủ connection để chạy đồng thời.
4. Chờ **cả hai** request hoàn tất, kể cả lỗi có kiểm soát.
5. Kiểm tra **state cuối** từ DB thật, không chỉ số lượng HTTP 201.

Nếu sử dụng khóa pessimistic, transaction thứ hai có thể chờ transaction thứ nhất; nếu dùng version, transaction thứ hai có thể gặp optimistic conflict. Chọn error mapping/timeout/retry phù hợp với hợp đồng; không mặc định mọi chiến lược trả cùng mã HTTP.

### 11.4. Test mối quan hệ ORM không chỉ là INSERT thành công

Khi **Reservation.stock** là **@ManyToOne(fetch=LAZY)**, các test nên xem xét:

- Database không cho reservation với SKU vắng mặt.
- Query một reservation có thể load stock lúc nào, có tạo N+1 không?
- Khi trả DTO, Hibernate có bị lazy load ngoài transaction không?
- Xóa stock có reservation có bị FK từ chối hoặc cascade theo thiết kế?
- Nếu có **cascade=REMOVE**, đó có phải hành vi nghiệp vụ thật sự mong muốn không?

Đặc biệt với hệ thống tài chính/đơn hàng, xóa cascade sai có thể làm mất lịch sử. ORM mapping và database FK cùng tham gia quyết định; test phải bảo vệ các invariant về tính toàn vẹn dữ liệu.

## 12. Fixture: tạo trạng thái nghiệp vụ thay vì chỉ seed row

### 12.1. Given state phải nhất quán

Không nên có một fixture chung **prepareData()** tạo 100 bản ghi rồi để test đoán dữ liệu nào liên quan. Với nghiệp vụ giữ hàng, nên đặt tên trạng thái:

| Fixture | Tiền điều kiện | Scenario |
|---|---|---|
| **Stock còn đúng ba** | SKU tồn tại, available=3, chưa có reservation cho order mới | Giữ quantity=3 thành công |
| **Stock không đủ** | SKU tồn tại, available=1 | Giữ quantity=2 thất bại và không ghi dở |
| **SKU vắng mặt** | Không có row stock tương ứng | 404 SKU_NOT_FOUND |
| **Đã có reservation** | orderId có row, stock phản ánh số hàng đã giữ | Retry cùng key hoặc xung đột payload |
| **Transaction bị rollback** | Stock trước khi gọi xác định, fault trigger kiểm soát | Không commit một nửa giao dịch |
| **Hai đơn tranh một SKU** | Một SKU available=1, hai orderId mới khác nhau | Không oversell khi concurrent |
| **Event chờ xử lý** | Có outbox/inbox/DB state thích hợp | Publisher/consumer xử lý đúng qua Kafka thật |

Hai fixture **SKU không tồn tại** và **SKU tồn tại nhưng available=0** là hai trạng thái khác nhau. Một request của chúng có thể trả **404** và **409** tương ứng. Nếu cùng dùng helper chung “unavailableStock” mà không phân biệt, test khó chỉ ra sai logic.

### 12.2. Bảo vệ dữ liệu qua ID riêng và cleanup có thứ tự

Một test nên tạo **SKU/orderId** độc lập có prefix theo test run và UUID:

~~~java
String testId = UUID.randomUUID().toString();
String sku = "SKU-IT-" + testId;
String orderId = "ORD-IT-" + testId;
~~~

Với quan hệ FK **reservations.sku → stock.sku**, xóa reservation trước stock; nếu có child khác như outbox, reservation items hoặc audit, cleanup cần xét tất cả bảng do test tạo. Không dùng **TRUNCATE** bảng dùng chung khi các test/pipeline có thể chạy song song.

**Tình huống retry** là ngoại lệ có chủ đích: lần gửi lại phải dùng **cùng orderId** theo hợp đồng; tạo UUID mới cho retry sẽ vô tình kiểm tra hai lệnh độc lập, không phải idempotency.

### 12.3. Nên seed qua repository hay JDBC?

| Cách seed fixture | Lợi ích | Hạn chế |
|---|---|---|
| **Repository.save(...)** | Gần domain API; mapping/entity được dùng thật | Có thể trì hoãn SQL, mang theo entity callbacks/cascade, cần flush/transaction |
| **EntityManager.persist(...)** | Kiểm soát persistence context, flush/clear | Dễ vướng first-level cache và transaction test khi assert |
| **JdbcTemplate/JDBC SQL** | Seed nhanh, trực tiếp, dễ xác định row thực | Bỏ qua entity callbacks/ORM; phải giữ SQL phù hợp schema |
| **@Sql scripts** | Fixture được tổ chức có thể tái dùng theo test phase | Cần quản lý transaction, thứ tự script, namespace |
| **API setup** | Dựng state bằng đường nghiệp vụ thật | Có thể chậm và làm Given phụ thuộc nhiều service |
| **Snapshot/container/schema riêng** | Cô lập mạnh, dễ reset toàn bộ | Tốn tài nguyên, cần lifecycle phù hợp |

**Cách chọn:** Nếu test đang kiểm tra **repository mapping**, dùng JPA để tạo và đọc dữ liệu có thể hợp lý. Nếu test đang kiểm tra **HTTP/service → ORM**, seed Given bằng JDBC rồi để When đi qua ORM giúp phân biệt rõ nguyên nhân lỗi: setup không phụ thuộc chính logic repository muốn chứng minh.

Không có quy tắc “mọi fixture phải dùng JDBC”; điều quan trọng là test biết rõ **đang sử dụng đường nào để tạo Given** và không vô tình dùng lại đối tượng managed khi muốn kiểm tra database thật.

### 12.4. Data source thật nhưng dữ liệu có thể vẫn chưa commit

Nếu fixture được seed trong một transaction chưa commit, service dùng transaction/connection khác có thể **không nhìn thấy** row do isolation. Một lỗi “SKU_NOT_FOUND” khi test tưởng đã seed stock có thể không phải bug repository mà là **vấn đề transaction boundary của test setup**.

Điều này đặc biệt dễ gặp với **RANDOM_PORT**:

- Test JUnit seed row trong test-managed transaction chưa commit.
- Web server xử lý request ở thread khác, transaction khác.
- Service query không thấy row theo isolation mặc định.
- Test thất bại dù SQL/ORM hoạt động đúng.

Hãy seed bằng thao tác autocommit có kiểm soát, kết thúc fixture transaction trước request, hoặc dùng công cụ giao dịch phù hợp. Khi muốn test **uncommitted visibility**, thiết kế scenario isolation riêng với hai connection rõ ràng.

## 13. Spring TestContext, Testcontainers và chiến lược CI

### 13.1. Vòng đời context và container phải khớp

**Spring TestContext** cache ApplicationContext khi nhiều test classes có cấu hình tương đương. Nếu context giữ **DataSource/JDBC URL** trỏ tới một PostgreSQL container có vòng đời theo class, nhưng container đó đã dừng trong khi context còn cache, lớp sau có thể gặp **connection refused**.

Các lựa chọn:

1. Dùng container được quản lý đủ lâu theo phạm vi context/suite cần chia sẻ.
2. Đảm bảo các lớp có container riêng không vô tình dùng lại context với connection details đã lỗi thời.
3. Dùng **@DirtiesContext** có mục đích khi thực sự cần evict context, hiểu rằng nó không tự xóa dữ liệu PostgreSQL và có chi phí startup.
4. Cô lập schema/dữ liệu trong một container chia sẻ nếu nhiều test chạy cùng lúc.

**Đừng** coi một container dùng chung là một database sạch trước mỗi test. Nó chỉ là một database thật có vòng đời do test quản lý; tất cả row đã commit vẫn tồn tại đến khi cleanup/reset.

### 13.2. Khác biệt giữa test local, CI và database production

| Điều kiện | Laptop developer | CI runner | Production |
|---|---|---|---|
| Database | Có thể chạy PostgreSQL Testcontainers | Cần Docker/container runtime được cho phép | PostgreSQL thật, dữ liệu dài hạn |
| Tài nguyên | CPU/RAM thay đổi theo máy | CPU/RAM có thể bị chia sẻ và giới hạn | Có autoscaling/giới hạn vận hành riêng |
| Migration | Chạy cùng version theo source | Cần tái lập từ trạng thái sạch | Có thể phải migrate schema chứa dữ liệu lâu năm |
| Connection pool | Thường ít concurrency | Có thể chạy nhiều test workers | Được tune theo tải và DB limits |
| Isolation | ID hoặc schema test riêng | Namespace/schema/container riêng theo job | Transaction/tenant/row-level policy thật |
| Quan sát lỗi | IDE, console SQL | Log artifact, JUnit XML, container log | Metrics, traces, SQL/DB monitoring |

Integration test giúp tăng độ tin cậy nhưng **không bảo đảm mọi điều kiện production đã được tái hiện**. Ví dụ Testcontainers PostgreSQL trống không tự phát hiện một migration chậm khi chạy trên bảng có hàng triệu row; có thể cần test migration trên snapshot/sanitized dataset phù hợp.

### 13.3. Điều gì nên chạy trong mỗi pull request?

Một cách phân tầng có thể gồm:

- **Unit tests**: entity/domain logic, mapper, validation thuần; không cần database.
- **JPA repository integration tests**: PostgreSQL thật qua @DataJpaTest để kiểm tra mapping, query và constraints quan trọng.
- **Component integration tests**: API/service/repository/JDBC/DB thật cho các bất biến như giữ hàng, rollback, idempotency.
- **Messaging integration tests**: Kafka producer/consumer và DB thật khi luồng nghiệp vụ yêu cầu.
- **System integration tests**: nhiều service thật, network/auth, eventual consistency và state liên hệ thống.

Không cần chạy hàng trăm full SpringBootTest cho từng case parsing hoặc validation đã được bao phủ tốt ở slice. Tuy nhiên, đường giao dịch quan trọng cần ít nhất một số test với PostgreSQL thật để phát hiện sai lệch mapping/SQL/commit.

### 13.4. Quan sát và báo lỗi tốt hơn “test failed”

Khi integration test fail, báo cáo nên đủ để trả lời:

- Request/test ID và dữ liệu fixture nào liên quan?
- Lỗi là **binding**, **business rule**, **Hibernate mapping**, **JDBC connection** hay **PostgreSQL constraint**?
- SQLState hoặc class exception nào xuất hiện? Có nguyên nhân gốc trong log không?
- Transaction đã rollback hay có row dở dang?
- Container version, migration version, schema và JDBC URL nào đang được dùng?
- Nếu có Kafka, message/eventId đã được publish và consumer xử lý đến đâu?

Không log credential hoặc dữ liệu nhạy cảm; ưu tiên dữ liệu giả định dành riêng cho test và mask những trường cần thiết.

## 14. Bảng chọn loại kiểm thử theo rủi ro persistence

| Rủi ro muốn bắt | Loại test khuyến nghị | Assertion quan trọng |
|---|---|---|
| Method tính stock sai | Unit test của entity/domain | quantity hợp lệ/không đủ |
| Entity mapping sai tên cột | @DataJpaTest + PostgreSQL thật | Persist/flush/clear/query thành công |
| UUID hoặc enum mapping khác dialect | @DataJpaTest + PostgreSQL thật | Row và kiểu dữ liệu đúng |
| Spring Data JPQL/derived query sai | @DataJpaTest + fixture chính xác | Rows/filter/sort đúng |
| N+1 khi trả danh sách | Repository/API integration với SQL count | Số round trips và dữ liệu đầu ra |
| Lazy association lỗi khi JSON serialize | @SpringBootTest + MVC/HTTP | HTTP 200, DTO chính xác, không LazyInitializationException |
| Save trả object nhưng DB từ chối lúc commit | Full integration hoặc transaction test có flush/commit | Constraint error và không có side effect dở |
| Unique key trùng orderId | PostgreSQL thật, hai request/transaction khi cần | Một reservation, mã lỗi/idempotency đúng |
| Oversell khi 2 request đồng thời | Full integration với 2 connections/transactions | available>=0, chỉ một request giữ thành công |
| Rollback không bảo vệ cả stock/reservation | Full integration + fault injection | Cả hai bảng cùng rollback |
| Pool cạn hoặc query chậm | Load/concurrency test có metrics | Pool utilization, query latency, timeout có kiểm soát |
| Kafka publish/DB commit lệch | Integration DB + outbox + broker thật | Event/DB state nhất quán theo kiến trúc |
| Order/Inventory không khớp qua mạng | System integration nhiều service | Trạng thái cuối hai hệ thống và retry |

**Quan trọng:** Một test có nhiều mock vẫn có thể gọi là một dạng component test hữu ích. Nhưng nếu mục tiêu là chứng minh **JDBC driver và PostgreSQL phối hợp**, phải có **JDBC driver và PostgreSQL thật** trong đường When/Then. Không suy rộng từ mock repository sang toàn bộ persistence.

## 15. Bài tập thực hành

### Bài tập A — Truy vết câu SQL từ repository

Cho:

~~~java
@Transactional
void lowerStock(String sku) {
    Stock stock = stockRepository.findById(sku).orElseThrow();
    stock.reserve(1);
}
~~~

Hãy trả lời:

1. Repository implementation được tạo ở tầng nào?
2. Khi nào **Stock** trở thành managed entity?
3. Vì sao không nhất thiết gọi **save(stock)**?
4. Lúc nào **UPDATE stock** có thể được gửi?
5. Driver và PostgreSQL tham gia bước nào?
6. Vì sao kiểm tra **stock.getAvailable()==2** không đủ chứng minh database đã commit?

Thiết kế một test dùng PostgreSQL Testcontainers, seed available=3, gọi service qua Spring proxy và đọc lại DB bằng JdbcTemplate sau transaction.

### Bài tập B — Phân biệt flush và commit

Giả sử service gọi **reservationRepository.saveAndFlush(...)** rồi phát sinh RuntimeException trước khi kết thúc transaction.

Hãy giải thích:

- Flush có thể đã phát INSERT xuống PostgreSQL hay chưa?
- Row có nhất thiết visible với transaction khác không?
- Khi rollback xảy ra, row có còn không?
- Constraint deferrable có thể khiến lỗi xuất hiện sau flush ở bước nào?
- Cần test bằng bao nhiêu transaction/connection để chứng minh tính bền vững sau commit?

**Gợi ý:** Flush đồng bộ SQL, commit xác nhận transaction; chúng không phải một sự kiện.

### Bài tập C — Thiết kế fixture không che lỗi ORM

Một test tạo Stock bằng repository, tạo Reservation bằng repository rồi gọi API GET để kiểm tra reservation. Test xanh, nhưng production đôi khi trả **LazyInitializationException**.

Hãy phân tích:

1. Test có đang giữ **@Transactional** khiến session còn mở khác production không?
2. Controller có trả entity trực tiếp cho Jackson thay vì DTO không?
3. Quan hệ Stock có lazy loaded sau khi service transaction kết thúc không?
4. Cần dùng **flush/clear** hoặc HTTP test không có test-managed transaction thế nào?
5. Vì sao một test GET/serialization với **open-in-view=false** có thể giúp bắt lỗi?

### Bài tập D — Chống oversell

Với **available=1**, hai đơn khác nhau cùng giữ **quantity=1**. Hãy thiết kế:

- Given: SKU chung, orderId khác nhau, không có reservation ban đầu.
- When: hai HTTP requests gần đồng thời qua hai transaction thật.
- Then: chỉ một reservation, available=0, request còn lại không tạo side effect.
- Phép quan sát lock hoặc version conflict phù hợp với chiến lược ứng dụng.
- Cleanup an toàn sau khi hai requests hoàn tất.

**Gợi ý:** Test hai request tuần tự **không** chứng minh locking hoạt động dưới concurrency. Test cần một cơ chế tạo overlap và kiểm tra trạng thái cuối.

### Bài tập E — Idempotency khi mất HTTP response

Một client gửi **POST /v1/reservations**. Database đã commit nhưng client timeout nên gửi lại cùng **orderId**. Ứng dụng chỉ có UNIQUE(order_id), lần hai trả lỗi 500.

Hãy đề xuất:

1. Hợp đồng retry cùng orderId và cùng payload.
2. Hợp đồng khi cùng orderId nhưng payload khác.
3. Cách tránh race khi hai retry chạy đồng thời.
4. Số row cần tồn tại và available cuối.
5. Một integration test xác minh cả response lẫn DB state và không chỉ dựa vào một exception ở lần thứ hai.

### Bài tập F — Điều tra CI flaky

Một suite có ba triệu chứng:

- Test repository chạy riêng xanh nhưng chạy cả module **connection refused**.
- Một test @DataJpaTest kiểm tra row bằng EntityManager thấy thành công, sau test database lại không có row.
- Hai full integration tests cùng seed SKU-TEST gây **duplicate key** khi CI parallel.

Với từng triệu chứng, phân biệt **Testcontainers lifecycle + context cache**, **test-managed transaction rollback**, **fixture isolation**. Đề xuất một phép kiểm tra có thể xác nhận nguyên nhân, không giải quyết tất cả bằng **@DirtiesContext**.

## 16. Checklist dùng khi review integration test persistence

- [ ] Mô tả được đường đi **API → service → repository → JPA/Hibernate → DataSource/JDBC → PostgreSQL**.
- [ ] Phân biệt đúng **Repository interface**, **ORM provider**, **JDBC driver**, **connection pool** và **database engine**.
- [ ] Hiểu **save**, **dirty checking**, **flush** và **commit** là các thao tác/pha khác nhau.
- [ ] Test không nhầm object managed trong persistence context với trạng thái database đã commit.
- [ ] Có chiến lược **flush/clear** hoặc đọc từ transaction phù hợp để tránh false positive do first-level cache.
- [ ] ORM mapping khớp migration thật; không chỉ dựa vào H2 nếu mục tiêu là PostgreSQL.
- [ ] UNIQUE, FK, CHECK và kiểu dữ liệu đặc thù được kiểm tra trên database thật khi cần.
- [ ] Test rollback kiểm tra **tất cả state liên quan** sau lỗi, không chỉ exception/HTTP status.
- [ ] Với idempotency, request trùng và side effect trùng được kiểm tra tường minh, kể cả concurrency.
- [ ] Với locking/isolation, có **hai transaction hoặc connections thật** và điều kiện overlap có kiểm soát.
- [ ] Lazy loading/N+1 được xem xét ở endpoint/aggregate phù hợp, không trả entity graph thiếu kiểm soát.
- [ ] @DataJpaTest được hiểu là JPA slice, thường rollback transaction test; không suy ra commit khi chưa kiểm tra.
- [ ] @SpringBootTest/MockMvc được dùng khi cần phối hợp controller, service, persistence và DB thật.
- [ ] Không dựa vào **@Transactional trên JUnit** để rollback commit từ HTTP server hay Kafka consumer khác.
- [ ] Fixture đặt tên theo trạng thái nghiệp vụ, ID riêng theo test, cleanup đúng thứ tự FK.
- [ ] Testcontainers có JDBC URL động và lifecycle tương thích với Spring TestContext cache.
- [ ] Không dùng @DirtiesContext để thay cho cleanup dữ liệu hoặc sửa lỗi connection pool/SQL.
- [ ] Logging/metrics đủ truy dấu JDBC/SQLState, migration, pool, transaction và root cause khi CI fail.
- [ ] Không nhầm tính đúng đắn persistence với bằng chứng publish/consume Kafka hoặc tương tác hai service thật.
- [ ] CI chạy đúng suite Gradle/JUnit, có container runtime, lưu test reports và fail gate khi bất biến dữ liệu bị vi phạm.

**Ghi nhớ:** **Repository** diễn đạt thao tác persistence ở mức ứng dụng; **Hibernate/JPA** quản lý entity, mapping và SQL; **JDBC driver** mang lệnh SQL tới PostgreSQL qua connection do DataSource cấp; **PostgreSQL** thực thi constraint, lock và commit thực. Integration test có giá trị khi kiểm tra **đường phối hợp thật** ấy: dựng trạng thái nghiệp vụ có chủ đích, gọi hành vi qua Spring, quan sát dữ liệu sau transaction, phân biệt lỗi của từng tầng và cô lập fixture để kết quả ổn định trong CI.
