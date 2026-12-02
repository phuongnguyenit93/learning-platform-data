# Kiểm tra khác biệt giữa rollback trong test và hành vi commit thực tế

Một integration test được bao quanh bởi transaction rồi rollback giúp cô lập dữ liệu và giữ bộ test dễ chạy lại. Tuy nhiên, test đó không tự chứng minh ứng dụng commit được trong môi trường thật.

Với MyBatis, một câu lệnh có thể mới được xếp batch, một constraint có thể chỉ được kiểm tra khi commit, cache có vòng đời theo transaction, còn công việc `AFTER_COMMIT` có thể chưa bao giờ chạy trong test rollback. Transaction do framework test tạo còn có thể che việc service thực tế chưa có ranh giới transaction đúng.

Cần phân biệt việc SQL chạy trong transaction kiểm thử với việc một use case hoàn tất transaction của chính nó và công bố dữ liệu thành công.

## 1. Có nhiều ranh giới khác nhau

```text
Gọi phương thức Mapper
    → SQL được chuẩn bị hoặc xếp batch
    → SQL được thực thi/flush
    → logic service kết thúc
    → transaction manager commit
    → các công việc sau commit
    → transaction/connection khác quan sát dữ liệu.
```

Không phải ứng dụng nào cũng có đủ các bước tách biệt, nhưng không nên mặc định tất cả xảy ra tại lúc một mapper method trả về.

| Điều được quan sát | Chứng minh được | Chưa tự chứng minh |
|---|---|---|
| Mapper trả bình thường | Lời gọi chưa báo lỗi tại điểm đó | SQL đã chạy nếu dùng batch; transaction đã commit |
| Query trong cùng transaction thấy dữ liệu | Transaction đọc được thay đổi của mình theo cấu hình | Transaction khác thấy được dữ liệu |
| Test rollback không có lỗi | Các bước đã chạy trong kịch bản rollback không lỗi | Commit và deferred constraint thành công |
| Service trả bình thường khi có transaction test bên ngoài | Logic method đã hoàn tất trong transaction ngoài | Service tự mở/hoàn tất transaction đúng ở production |
| Connection độc lập đọc sau khi use case kết thúc | Dữ liệu đã được công bố ở database theo kịch bản | Mọi callback hoặc tích hợp ngoài đã hoàn tất |

Một test tốt chọn ranh giới đúng với điều nó tuyên bố kiểm chứng.

## 2. Transaction kiểm thử có thể che lỗi ranh giới service

Xét:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {
    @Autowired
    private OrderService service;

    @Test
    void createsOrder() {
        service.create(...);
        // Đọc và assert trong cùng transaction kiểm thử.
    }
}
```

Nếu service dùng propagation thông thường, nó có thể tham gia transaction do test mở. Kết thúc test, framework rollback transaction đó.

Ngay cả khi service bị thiếu cấu hình transaction mà production cần, những thao tác trong test vẫn có thể cùng nằm trong transaction bên ngoài. Test không phát hiện được rằng production có thể commit từng phần.

Đây không phải lý do bỏ mọi transactional test. Nó chỉ cho thấy test đang chứng minh hành vi bên trong một transaction đã có, khác với việc chứng minh service sở hữu ranh giới transaction của use case.

Muốn kiểm tra ranh giới thật, cần một kịch bản không có transaction test bao ngoài đang thay service thực hiện trách nhiệm đó.

## 3. Ví dụ constraint được kiểm tra tại commit

Ví dụ sau dùng PostgreSQL và một foreign key được khai báo trì hoãn:

```sql
CREATE TABLE commit_test_customer (
    id BIGINT PRIMARY KEY
);

CREATE TABLE commit_test_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_commit_test_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES commit_test_customer(id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Không phải mọi constraint đều có hành vi này. Ví dụ cố ý chọn một constraint có thể được kiểm tra ở ranh giới transaction để làm rõ khoảng trống của test rollback.

Mapper:

```java
package com.example.commitcheck;

import org.apache.ibatis.annotations.Param;

public interface CommitOrderMapper {
    int insert(
        @Param("id") long id,
        @Param("customerId") long customerId
    );
}
```

XML:

```xml
<mapper namespace="com.example.commitcheck.CommitOrderMapper">
  <insert id="insert">
    INSERT INTO commit_test_order (id, customer_id)
    VALUES (#{id}, #{customerId})
  </insert>
</mapper>
```

Service Spring:

```java
@Service
public class CommitOrderService {
    private final CommitOrderMapper mapper;

    public CommitOrderService(CommitOrderMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void create(long id, long customerId) {
        mapper.insert(id, customerId);
    }
}
```

Giả sử customer 404 không tồn tại. Câu INSERT có thể chưa ném lỗi ngay vì constraint được trì hoãn. Nếu transaction bị rollback trước commit, điều kiện thất bại ở commit không được kiểm tra như một lần commit thật.

## 4. Một test rollback có thể pass nhưng không đủ bằng chứng

Đoạn dưới đây cố ý minh họa một test có phạm vi yếu đối với yêu cầu commit:

```java
@SpringBootTest
@Transactional
class DeferredConstraintRollbackTest {
    @Autowired
    private CommitOrderService service;

    @Test
    void onlyChecksTheCallInsideTheTestTransaction() {
        assertDoesNotThrow(() -> service.create(900L, 404L));
    }
}
```

Với fixture đã mô tả và cấu hình trì hoãn đúng, method có thể hoàn tất trong transaction test. Sau đó test rollback. Điều này không có nghĩa đơn hàng 900 có thể commit với customer không tồn tại.

Nếu thay database bằng một engine khác, thay constraint hoặc thay thời điểm flush, lỗi có thể xuất hiện sớm hơn. Vì vậy, ví dụ cần được kiểm chứng trên database và cấu hình mà ứng dụng dựa vào, không coi deferred behavior là đặc tính chung của mọi hệ thống SQL.

## 5. Kiểm tra commit bằng use case không có transaction test bao ngoài

Một test thật cần gọi bean Spring đã được quản lý để transaction advice của service hoạt động. Trong ví dụ sau, lớp test không có `@Transactional` bao ngoài.

```java
@SpringBootTest
class CommitOrderServiceIntegrationTest {
    @Autowired
    private CommitOrderService service;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void reportsTheDeferredConstraintFailureAtTheUseCaseBoundary() {
        RuntimeException error = assertThrows(
            RuntimeException.class,
            () -> service.create(900L, 404L)
        );

        assertEquals("23503", sqlStateOf(error));
        assertEquals(
            Long.valueOf(0L),
            jdbc.queryForObject(
                "SELECT COUNT(*) FROM commit_test_order WHERE id = ?",
                Long.class,
                900L
            )
        );
    }

    private static String sqlStateOf(Throwable error) {
        Throwable current = error;
        for (int depth = 0; current != null && depth < 12; depth++) {
            if (current instanceof java.sql.SQLException sqlError) {
                return sqlError.getSQLState();
            }
            current = current.getCause();
        }
        return null;
    }
}
```

SQLSTATE `23503` là kỳ vọng của lỗi foreign key PostgreSQL trong kịch bản này. Loại wrapper exception có thể phụ thuộc transaction manager và tích hợp, nên test vừa kiểm tra thất bại ở lời gọi use case vừa xác nhận nguyên nhân database, thay vì chỉ chấp nhận một lỗi bất kỳ.

Fixture phải bảo đảm customer 404 và order 900 chưa tồn tại. Test cần chạy trong database kiểm thử biệt lập và có quy trình dọn dữ liệu riêng, bởi không còn rollback mặc định bao toàn test.

Trong một test thành công riêng, tạo customer hợp lệ rồi gọi service:

```java
jdbc.update("INSERT INTO commit_test_customer (id) VALUES (?)", 1L);

service.create(901L, 1L);

assertEquals(
    Long.valueOf(1L),
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM commit_test_order WHERE id = ?",
        Long.class,
        901L
    )
);
```

Đọc bằng JDBC ngoài transaction đã kết thúc giúp tránh local cache của MyBatis và quan sát dữ liệu được công bố. Connection có thể được pool tái sử dụng về mặt vật lý; điều quan trọng là phép đọc không còn nằm trong transaction đã tạo dữ liệu.

## 6. Commit xảy ra ngoài thân method transactional

Với cơ chế proxy Spring thông thường:

```text
Caller
    → Transaction advice bắt đầu hoặc tham gia transaction
        → Thân service chạy
        → Thân service trả về
    → Transaction advice commit nếu đây là ranh giới cần hoàn tất
    → Caller nhận kết quả hoặc lỗi commit.
```

Một log trong thân service như “đã tạo thành công” có thể được ghi trước commit. Với deferred constraint hoặc lỗi commit, use case vẫn có thể thất bại sau log đó.

Tương tự, `try/catch` chỉ quanh mapper call bên trong method không nhất thiết bắt được lỗi phát sinh khi transaction advice commit sau khi method đã trả về. Cách phân loại lỗi cần xem đúng ranh giới, không ép mọi lỗi database xuất hiện ngay tại câu INSERT.

Nếu tự khởi tạo service bằng `new`, gọi nội bộ một method trên chính object hoặc dùng một đường không đi qua proxy cần thiết, annotation có thể không tạo hành vi mà test tưởng đang kiểm tra. Test boundary phải dùng đúng đường gọi của ứng dụng.

## 7. Dùng TestTransaction, Commit và Rollback theo đúng mục tiêu

Spring Test cung cấp các cơ chế quản lý transaction kiểm thử. Chúng hữu ích nhưng có phạm vi bằng chứng khác nhau.

### TestTransaction

Trong một test-managed transaction đang active, có thể chủ động kết thúc theo hướng commit:

```java
TestTransaction.flagForCommit();
TestTransaction.end();
```

Sau khi kết thúc, test có thể quan sát dữ liệu từ một transaction/connection khác. Nếu muốn kiểm tra lỗi phát sinh tại commit của transaction test, có thể đặt assertion quanh chính bước kết thúc phù hợp.

Tuy nhiên, service có thể vẫn đang tham gia transaction ngoài do test mở. Kịch bản này chứng minh các statement và hiệu ứng commit của transaction đó, chưa đủ để chứng minh service tự thiết lập ranh giới đúng khi không có caller transaction.

### @Commit hoặc @Rollback(false)

Các annotation này có thể làm framework commit transaction test khi kết thúc. Commit có thể diễn ra sau thân method test, nên assertion quanh `service.create(...)` bên trong test không nhất thiết bắt được lỗi commit tại thời điểm đó.

Có thể dùng `@AfterTransaction` hoặc một cách quan sát phù hợp cho kết quả sau transaction, nhưng phải xác định rõ lúc nào commit xảy ra và lúc nào dữ liệu được kiểm tra.

### Dọn dữ liệu đã commit

Sau khi chọn commit, dữ liệu không còn được rollback tự động theo mô hình ban đầu. Cần cleanup, schema/database biệt lập hoặc chiến lược fixture khác có thể tái lập.

Không commit test vào database được người dùng hoặc test suite không liên quan đang sử dụng. Phạm vi môi trường kiểm thử là một phần của thiết kế test.

## 8. Batch: flush và commit là hai bước khác nhau

Với `ExecutorType.BATCH`, mapper có thể xếp lệnh vào batch. SQL và một số lỗi có thể chỉ xuất hiện khi batch được flush.

```text
Mapper call
    → xếp lệnh
    → flushStatements / flush trước commit
    → driver executeBatch
    → database commit
```

Một rollback có thể bỏ những lệnh chưa flush, khiến test chưa từng thực thi chính SQL mà nó nghĩ đã kiểm tra.

Nếu mục tiêu là chứng minh SQL batch hợp lệ, cần một bước thực thi batch theo cấu hình. Nếu mục tiêu là chứng minh transaction hoàn tất, vẫn cần commit thật sau đó. Flush không làm dữ liệu tự trở thành đã commit.

MyBatis không dùng cơ chế dirty checking giống một ORM quản lý entity. Cần hiểu các API và vòng đời batch thật của MyBatis thay vì thêm một lời gọi “flush” theo thói quen từ framework khác.

Với MyBatis-Spring, transaction manager và synchronization của tích hợp điều phối các bước phù hợp. Không gọi commit thủ công trên `SqlSessionTemplate` như thể đó là một session JDBC tự quản lý.

## 9. Rollback-only có thể chỉ lộ ở cuối use case

Một method transactional bên trong có thể đánh dấu transaction chung là rollback-only khi gặp lỗi. Method bên ngoài bắt exception rồi tiếp tục không có nghĩa transaction đã trở lại trạng thái có thể commit.

Ở ranh giới kết thúc, hệ thống có thể báo một lỗi như `UnexpectedRollbackException` theo cấu hình và đường thực thi. Một test luôn rollback bên ngoài có thể không kiểm tra đúng đường commit đó.

Kịch bản cần xác định:

- Lỗi ở đâu và method nào là transactional qua proxy.
- Các method dùng chung transaction hay tạo transaction mới.
- Exception nào bị bắt.
- Caller cuối cùng nhận thành công hay lỗi khi transaction hoàn tất.
- Dữ liệu nào thực sự được commit.

Không xem việc service không ném lỗi trong thân method là bằng chứng rằng mọi cập nhật đã được lưu.

## 10. AFTER_COMMIT, cache và outbox không được chứng minh bằng rollback test

### Transactional event

Một listener cấu hình `AFTER_COMMIT` có mục tiêu chạy sau commit thành công. Test rollback thông thường không kích hoạt chính đường thành công đó.

Cần test riêng để xác nhận:

- Event được publish trong đúng transaction.
- Listener chỉ chạy theo hợp đồng commit.
- Rollback không tạo hiệu ứng bị cấm.
- Lỗi hoặc retry của công việc sau commit được xử lý theo thiết kế.

Nếu listener ghi dữ liệu mới, nó cần ranh giới giao dịch phù hợp; không mặc định mọi thao tác sau commit vẫn thuộc một transaction có thể ghi và commit như lúc trước.

### Cache

Giá trị pending hoặc invalidation cache có thể hoàn tất theo commit/rollback. Test chỉ đọc dữ liệu trong cùng session không kiểm tra việc session khác nhận cache mới hay bị cache cũ che.

Cần quan sát từ session mới và, khi cần, đếm SQL thật để phân biệt database với cache. Nếu commit database thất bại, cũng cần kiểm chứng cache không tạo ra kết quả trái với hợp đồng ứng dụng.

### Outbox

Nếu use case ghi outbox cùng dữ liệu nghiệp vụ, rollback test có thể chứng minh hai bản ghi cùng bị hủy. Một commit test cần chứng minh cả hai được công bố để tác vụ phát sự kiện đọc được.

Thao tác gửi email, HTTP hoặc các hiệu ứng ngoài database không tự rollback cùng một transaction JDBC. Test nên dùng điểm quan sát hoặc đối tượng thay thế phù hợp cho hiệu ứng đó, rồi kiểm tra thời điểm thực hiện theo thiết kế.

## 11. Sequence và ID không nhất thiết được trả lại sau rollback

Không nên giả định rollback đưa mọi thành phần của database về trạng thái số học ban đầu. Bộ sinh ID hoặc sequence có thể vẫn tiến lên sau một giao dịch bị hủy, tùy cơ chế database.

Vì vậy:

- Đừng yêu cầu ID liên tiếp không có khoảng trống nếu sản phẩm không có hợp đồng đó.
- Đừng hardcode “ID tiếp theo phải bằng 1” chỉ vì test trước đã rollback.
- Kiểm tra generated key có được gán đúng và liên kết đúng đối tượng, thay vì dựa vào một giá trị tuần tự tình cờ.

Các counter nghiệp vụ cần liên tục hoặc yêu cầu pháp lý riêng không thể được suy ra chỉ từ lựa chọn auto-increment/sequence. Chúng cần thiết kế và kiểm chứng riêng theo yêu cầu hệ thống.

## 12. Transaction test không tự lan sang thread hoặc HTTP server

### HTTP thật

Với test khởi động server trên một cổng và gửi HTTP request, request thường chạy ở thread server. Transaction gắn với thread test không tự bao quanh transaction của request đó.

Request có thể commit dữ liệu dù test method sau đó rollback transaction riêng của nó. Cần kiểm tra trạng thái đã công bố và cleanup theo mô hình end-to-end, không dựa vào annotation của test để hủy dữ liệu phía server.

### Async và executor

Tác vụ ở thread khác không mặc định tham gia transaction thread hiện tại. Cần kiểm tra cách truyền ngữ cảnh và ranh giới transaction của chính tác vụ.

### Timeout chạy bằng thread khác

Một cơ chế timeout kiểu preemptive có thể thực thi phần test ở thread khác. Nếu test dựa vào transaction gắn với thread, cần hiểu ảnh hưởng này thay vì coi mọi assertion vẫn nằm trong transaction ban đầu.

Những khác biệt này có thể làm test để lại dữ liệu hoặc, ngược lại, khiến test đang quan sát một transaction khác mà không nhận ra.

## 13. Quan sát commit từ bên ngoài transaction cần kiểm tra

Một quy trình kiểm chứng rõ ràng:

```mermaid
sequenceDiagram
    participant T as Test không có transaction ngoài
    participant S as Service qua proxy
    participant DB as Database
    participant O as Quan sát độc lập
    T->>S: Gọi use case
    S->>DB: Bắt đầu transaction và thực thi SQL
    S->>DB: Commit hoặc rollback
    S-->>T: Trả kết quả hoặc lỗi cuối cùng
    T->>O: Đọc trạng thái sau use case
    O->>DB: Query trong đơn vị giao dịch khác
    DB-->>O: Dữ liệu đã công bố
    O-->>T: Kết quả để assert
```

Điểm quan sát có thể là JDBC trực tiếp, một transaction mới hoặc một API đọc phù hợp. Nếu dùng Mapper, cần xem local cache và second-level cache có thể ảnh hưởng quan sát không.

Test đồng thời cần có các điểm đồng bộ để biết writer đã commit trước khi reader kiểm tra. Không dùng một khoảng sleep tùy ý thay cho điều kiện hoàn tất rõ ràng.

Khi hệ thống có replica hoặc cơ chế nhất quán trễ, reader cần được định tuyến và kỳ vọng theo đúng hợp đồng. Một test đọc từ replica chưa cập nhật có thể đang kiểm tra độ trễ sao chép, không phải việc transaction ghi có commit hay không.

## 14. Chọn một tập commit test có ý nghĩa

Không cần đổi mọi test thành commit test. Có thể dùng rollback test cho nhiều trường hợp mapping, SQL cơ bản và dữ liệu fixture, đồng thời bổ sung commit test ở các vùng rủi ro:

| Rủi ro | Kịch bản commit nên có |
|---|---|
| Deferred constraint | Lỗi được phát hiện tại ranh giới use case và dữ liệu không được công bố |
| Transaction service | Nhiều ghi thành công cùng commit; lỗi giữa chừng rollback theo hợp đồng |
| Batch | SQL được flush và kết quả commit/rollback đúng |
| Rollback-only | Caller nhận đúng lỗi cuối cùng, không báo thành công giả |
| AFTER_COMMIT | Hiệu ứng chạy đúng khi commit và không chạy theo đường rollback |
| Cache liên phiên | Reader mới thấy dữ liệu đúng sau cập nhật đã commit |
| Outbox | Dữ liệu nghiệp vụ và outbox cùng được công bố |
| HTTP/async | Transaction thật của tác vụ được kiểm tra, dữ liệu được cleanup rõ |

Các test cần dùng database và driver đủ phù hợp với đặc tính đang kiểm tra. Một engine không có cùng deferred constraint hoặc ngữ nghĩa giao dịch không chứng minh được hành vi của engine đích.

## 15. Cách diễn đạt kết quả kiểm thử

Nên phân biệt:

```text
Đã chạy statement và kiểm tra dữ liệu bên trong transaction rollback.

Đã gọi use case qua transaction boundary thật và quan sát dữ liệu sau commit.

Đã kiểm tra hiệu ứng sau commit hoặc trạng thái sau commit failure.
```

Ba tuyên bố này khác nhau về bằng chứng. Một test rollback có thể rất hữu ích, nhưng không nên được dùng để khẳng định những bước nó chưa từng thực thi.

Với MyBatis, hãy đặt rõ thời điểm mapper chạy, batch flush, transaction manager hoàn tất và session khác quan sát dữ liệu. Khi test đi qua đúng các ranh giới đó, kết quả pass mới phản ánh được hành vi commit mà ứng dụng cần trong thực tế.