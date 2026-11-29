# Kiểm thử đồng thời với lịch thực thi được kiểm soát

Một lỗi đồng thời thường phụ thuộc vào thứ tự đọc, ghi, khóa và commit giữa nhiều transaction. Chạy hai thread rồi thêm `Thread.sleep()` có thể làm lỗi xuất hiện trên một máy nhưng biến mất ở CI. Bài kiểm thử khi đó phụ thuộc tốc độ môi trường nhiều hơn hợp đồng cần xác nhận.

Kiểm thử với lịch thực thi được kiểm soát dùng các điểm đồng bộ để tạo một thứ tự có ý nghĩa: cả hai transaction đã đọc cùng một version, transaction A đã commit, sau đó transaction B mới thử ghi từ dữ liệu cũ. Mỗi worker phải dùng `SqlSession` và connection riêng, còn assertion cuối đọc trạng thái đã commit từ một ranh giới độc lập.

## 1. Kiểm soát sự kiện, không đoán bằng thời gian

Một lịch cần kiểm tra có thể viết thành:

```text
A: đọc quantity=10, version=0 ──┐
                              ├── cả hai đã đọc
B: đọc quantity=10, version=0 ──┘

A: cập nhật với version=0
A: commit
        |
        v
B: cập nhật dựa trên version=0 đã cũ
B: nhận kết quả xung đột theo hợp đồng
```

Không thay sự kiện “A đã commit” bằng “đợi 100 ms”. Sau 100 ms, A có thể vẫn đang chờ connection hoặc chưa gửi SQL.

Các công cụ thường dùng:

| Công cụ | Vai trò phù hợp |
|---|---|
| `CountDownLatch` | Báo một hoặc nhiều sự kiện đã xảy ra |
| `CyclicBarrier` | Cho nhiều worker gặp nhau tại một pha |
| `Phaser` | Điều phối nhiều pha phức tạp hơn |
| `Future` | Nhận kết quả và truyền lỗi worker về test chính |
| Quan sát trạng thái database | Xác nhận khóa/chờ thực sự khi đó là mục tiêu |

Mỗi lần chờ cần có timeout và thông báo mô tả sự kiện đang thiếu.

## 2. Một worker là một transaction và một session riêng

`SqlSession` không phải đối tượng để hai thread cùng sử dụng. Không mở một session ở test chính rồi truyền nó vào cả hai worker.

```text
Worker A -> SqlSession A -> Connection A -> Transaction A
Worker B -> SqlSession B -> Connection B -> Transaction B
```

Hai session có thể dùng cùng `SqlSessionFactory`; factory là cấu hình dùng chung. Mapper lấy từ từng session đi theo vòng đời session đó.

Với mapper được inject từ MyBatis-Spring, cần tạo ranh giới transaction đúng trong từng worker. Một transaction mở ở thread test chính không tự đi theo một tác vụ được submit sang thread khác.

Cũng phải bảo đảm pool có đủ connection cho các transaction cùng tồn tại. Nếu A giữ connection rồi chờ B đọc, nhưng pool chỉ có một connection, test sẽ bế tắc vì cách dựng môi trường chứ chưa kiểm tra được nghiệp vụ.

## 3. Chọn isolation và kết quả mong đợi rõ ràng

Cùng một lịch có thể tạo kết quả khác nhau theo database và mức cô lập:

- Update không khớp version có thể trả row count bằng 0 trong một tình huống.
- Một mức cô lập khác có thể làm transaction bị từ chối bằng lỗi serialization.
- Cơ chế `NOWAIT` hoặc lock timeout có thể tạo lỗi khóa thay vì chờ.

Vì vậy, test phải nêu rõ tổ hợp database, driver và isolation. Không viết một assertion chung cho mọi môi trường rồi coi mọi khác biệt là lỗi MyBatis.

Ví dụ chính trong bài dùng PostgreSQL với `READ_COMMITTED` và optimistic locking tường minh. Cả hai worker đọc version 0, A commit trước, B sau đó update với điều kiện version 0 và kỳ vọng không có dòng khớp.

## 4. Schema và mapper minh họa

```sql
CREATE TABLE stock_item (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 0
);
```

Fixture tạo một bản ghi của test:

```text
id=1001, tenant_id=10, quantity=10, version=0
```

Fixture phải được commit và connection chuẩn bị phải được trả lại trước khi worker bắt đầu. Nếu dữ liệu còn trong transaction của test chính, các worker khác có thể không nhìn thấy hoặc bị ảnh hưởng bởi khóa của fixture.

`StockRow` có các property `long id`, `long tenantId`, `int quantity`, `int version` cùng getter/setter tương ứng.

```java
public interface StockMapper {
    StockRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int updateQuantity(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("quantity") int quantity,
        @Param("expectedVersion") int expectedVersion
    );
}
```

`@Param` là annotation của MyBatis. XML trong namespace mapper phù hợp:

```xml
<resultMap id="stockMap" type="com.example.stock.persistence.StockRow">
    <id column="id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="quantity" property="quantity"/>
    <result column="version" property="version"/>
</resultMap>

<select id="findById" resultMap="stockMap" timeout="5">
    SELECT id, tenant_id, quantity, version
    FROM stock_item
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>

<update id="updateQuantity" timeout="5">
    UPDATE stock_item
    SET quantity = #{quantity},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</update>
```

Timeout statement là một giới hạn hỗ trợ, không thay thế timeout lấy connection, timeout chờ sự kiện hoặc timeout toàn bài test. Tác dụng cụ thể còn phụ thuộc driver/database.

## 5. Helper chờ sự kiện có giới hạn

```java
static void awaitEvent(CountDownLatch latch, String event)
        throws InterruptedException {
    if (!latch.await(10, TimeUnit.SECONDS)) {
        throw new AssertionError("Timed out waiting for " + event);
    }
}
```

Các kiểu concurrency thuộc `java.util.concurrent`. Khoảng 10 giây là ngân sách minh họa của test, cần chọn theo môi trường và ghi nhận đủ thông tin khi timeout.

Timeout không được coi là một kết quả nghiệp vụ thành công. Nếu B không đi tới điểm đọc, test phải thất bại và nêu sự kiện thiếu, không tiếp tục với giả định B đã đọc.

## 6. Worker A: đọc, chờ B, cập nhật và commit

```java
static int runFirstUpdate(
        SqlSessionFactory factory,
        CountDownLatch bothRead,
        CountDownLatch firstCommitted) throws Exception {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow snapshot = mapper.findById(10L, 1001L);

            assertNotNull(snapshot);
            assertEquals(10, snapshot.getQuantity());
            assertEquals(0, snapshot.getVersion());

            bothRead.countDown();
            awaitEvent(bothRead, "both transactions to read version 0");

            int affected = mapper.updateQuantity(
                10L,
                1001L,
                snapshot.getQuantity() - 1,
                snapshot.getVersion()
            );

            assertEquals(1, affected);
            session.commit();
            firstCommitted.countDown();
            return affected;
        } finally {
            session.rollback(true);
        }
    }
}
```

`SqlSessionFactory`, `SqlSession` và `TransactionIsolationLevel` thuộc `org.apache.ibatis.session`; assertion trong ví dụ dùng JUnit 5.

Sự kiện `firstCommitted` chỉ được phát sau khi commit thành công. Nếu A lỗi trước đó, B không được giả định dữ liệu đã được lưu. Timeout và `Future` sẽ đưa sự thất bại về test chính.

Rollback trong `finally` là dọn trạng thái chưa commit; nó không đảo ngược một commit đã thành công.

## 7. Worker B: giữ snapshot cũ rồi thử ghi sau commit của A

```java
static int runSecondUpdate(
        SqlSessionFactory factory,
        CountDownLatch bothRead,
        CountDownLatch firstCommitted) throws Exception {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow snapshot = mapper.findById(10L, 1001L);

            assertNotNull(snapshot);
            assertEquals(10, snapshot.getQuantity());
            assertEquals(0, snapshot.getVersion());

            bothRead.countDown();
            awaitEvent(bothRead, "both transactions to read version 0");
            awaitEvent(firstCommitted, "first transaction to commit");

            int affected = mapper.updateQuantity(
                10L,
                1001L,
                snapshot.getQuantity() - 1,
                snapshot.getVersion()
            );

            assertEquals(0, affected);
            return affected;
        } finally {
            session.rollback(true);
        }
    }
}
```

B dùng snapshot đã đọc, không đọc lại trước update. Nhờ đó test thật sự kiểm tra một quyết định dựa trên version cũ.

Lịch này tạo hai transaction cùng đọc dữ liệu trước khi một bên ghi, sau đó điều khiển thứ tự ghi. Nó không có mục tiêu chứng minh một câu SQL đang bị chặn bởi row lock; kiểm thử chờ khóa cần thêm quan sát khác.

## 8. Test chính phải nhận kết quả của cả hai worker

```java
@Test
void staleVersionMustNotOverwriteCommittedChange() throws Exception {
    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch firstCommitted = new CountDownLatch(1);

    ExecutorService workers = Executors.newFixedThreadPool(2);
    Future<Integer> first = null;
    Future<Integer> second = null;

    try {
        first = workers.submit(() -> runFirstUpdate(
            factory,
            bothRead,
            firstCommitted
        ));
        second = workers.submit(() -> runSecondUpdate(
            factory,
            bothRead,
            firstCommitted
        ));

        assertEquals(1, first.get(20, TimeUnit.SECONDS).intValue());
        assertEquals(0, second.get(20, TimeUnit.SECONDS).intValue());

        assertFinalStock(factory, 9, 1);
    } finally {
        if (first != null) {
            first.cancel(true);
        }
        if (second != null) {
            second.cancel(true);
        }
        workers.shutdownNow();
        if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new AssertionError("workers did not terminate");
        }
    }
}
```

`factory` do fixture tạo trên database cô lập và đã nạp mapper. Phần seed ban đầu diễn ra trước test theo lịch đã nêu.

`Future.get()` rất quan trọng: assertion hoặc exception xảy ra trong worker phải làm test chính thất bại. Chỉ submit tác vụ rồi kiểm tra một biến chưa được cập nhật có thể bỏ qua lỗi worker.

Cancellation qua interrupt không bảo đảm mọi driver dừng JDBC ngay lập tức. Cần cấu hình timeout ở các lớp liên quan và đóng tài nguyên đúng, thay vì dựa riêng vào `cancel(true)`.

## 9. Đọc trạng thái cuối bằng session mới

```java
static void assertFinalStock(
        SqlSessionFactory factory,
        int quantity,
        int version) {

    try (SqlSession session = factory.openSession(
            TransactionIsolationLevel.READ_COMMITTED)) {
        try {
            StockMapper mapper = session.getMapper(StockMapper.class);
            StockRow stored = mapper.findById(10L, 1001L);

            assertNotNull(stored);
            assertEquals(quantity, stored.getQuantity());
            assertEquals(version, stored.getVersion());
        } finally {
            session.rollback(true);
        }
    }
}
```

Session kiểm tra không phải session đã đọc snapshot trong worker. Điều này tránh dùng một object cũ trong cache cục bộ để suy ra trạng thái đã commit.

Nếu mapper có cache cấp hai, fixture cần kiểm soát nó hoặc dùng một lần đọc JDBC độc lập phù hợp với mục tiêu. Không để cache vô tình quyết định kết quả test đồng thời.

Kết quả mong đợi ở đây là quantity 9, version 1: A thành công, B bị từ chối cập nhật cũ. Nếu nghiệp vụ muốn cả hai yêu cầu giảm hàng đều hoàn tất, cần một chính sách retry hoặc một chiến lược cập nhật khác.

## 10. Retry phải đọc lại trong transaction phù hợp

Sau khi B gặp xung đột, một retry đúng không chỉ gửi lại quantity 9 và version 0. Nó cần xem trạng thái hiện hành rồi tính lại quyết định:

```text
Transaction mới
    đọc quantity=9, version=1
    kiểm tra quy tắc còn đủ hàng
    update quantity=8 với expectedVersion=1
    commit
```

Test retry có thể tiếp tục xác nhận trạng thái cuối quantity 8, version 2.

Ưu tiên một transaction/session mới cho lần thử mới trong tình huống này. Nếu tái dùng cùng session mà không xử lý transaction và cache, một lần select có thể tiếp tục thấy dữ liệu đã đọc trước đó.

Không retry vô hạn. Cần giới hạn số lần, phân loại lỗi có thể thử lại và bảo đảm hành động nghiệp vụ không tạo tác động lặp ngoài ý muốn. Một lỗi validation hoặc thiếu quyền không trở thành lỗi tạm thời chỉ vì nó xảy ra trong một luồng đồng thời.

## 11. Đối chiếu với lỗi lost update

Nếu bỏ điều kiện version và cùng ghi giá trị tuyệt đối dựa trên snapshot:

```sql
UPDATE stock_item
SET quantity = ?
WHERE tenant_id = ? AND id = ?
```

cả A và B có thể cùng đọc 10 rồi cùng ghi 9. Hai bên tưởng đã giảm một đơn vị nhưng trạng thái cuối chỉ giảm một lần.

Lịch đã kiểm soát giúp tái hiện rõ:

```text
Cả hai đọc 10
A ghi 9 và commit
B ghi 9 và commit
Kết quả cuối 9
```

Một cách thiết kế khác là cập nhật tương đối và giữ điều kiện số lượng ngay trong SQL:

```sql
UPDATE stock_item
SET quantity = quantity - ?,
    version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND quantity >= ?
```

Đây là một hợp đồng khác với optimistic locking theo snapshot. Cần kiểm thử số dòng, lượng giảm, trường hợp không đủ hàng và mức cô lập thực tế. Không thay SQL rồi giữ nguyên mọi assertion của chiến lược cũ.

## 12. Kiểm thử khóa bi quan cần chứng minh trạng thái chờ

Với `SELECT ... FOR UPDATE`, một lịch kiểm thử có thể là:

```text
A: khóa bản ghi
A: báo đã giữ khóa
B: gửi lệnh cần khóa cùng bản ghi
Observer: xác nhận B đang chờ A trong database
A: commit để nhả khóa
B: hoàn tất theo hợp đồng
```

Latch “B đã bắt đầu gọi mapper” không chứng minh SQL đã tới database và đang bị khóa. Tương tự, `future.isDone() == false` chỉ nói worker chưa xong, có thể nó đang chờ pool hoặc chưa được lập lịch.

Với PostgreSQL, có thể quan sát session và quan hệ blocking bằng các cơ chế như `pg_stat_activity`, `pg_locks`, `pg_blocking_pids`. Cần tương quan đúng backend PID của connection A và B, cùng quyền quan sát phù hợp.

Ví dụ một truy vấn quan sát quan hệ chặn:

```sql
SELECT pg_blocking_pids(?)
```

Tham số là PID của session cần kiểm tra. Test cần xác nhận blocker mong đợi chứ không chỉ thấy một session bất kỳ có trạng thái chờ.

Nếu observer dùng thêm một connection khi A và B đều đang giữ connection, pool hoặc datasource quan sát phải đáp ứng nhu cầu đó. Trường hợp này có thể cần ba connection cùng lúc, khác với ví dụ optimistic locking chỉ cần hai worker.

## 13. Polling có điều kiện khác với sleep phỏng đoán

Một số trạng thái chỉ quan sát được từ database nên cần chờ đến khi điều kiện xuất hiện. Có thể dùng polling với deadline:

```text
Lặp đến deadline:
    đọc trạng thái blocking của B
    nếu B bị A chặn: tiếp tục pha kế tiếp
    nếu B đã lỗi hoặc hoàn tất sai kỳ vọng: báo lỗi
    nếu hết deadline: thất bại với thông tin trạng thái cuối
```

Khoảng chờ ngắn giữa các lần quan sát chỉ giúp tránh polling quá dày; điều làm test đúng là điều kiện database được xác nhận, không phải đã ngủ đủ một số mili giây.

Không giữ test chờ vô hạn khi trạng thái không xuất hiện. Deadline, SQL timeout và timeout tổng cần tạo được một đường kết thúc có thông tin chẩn đoán.

## 14. Deadlock và lock timeout cần những kịch bản riêng

Muốn kiểm tra deadlock, cần tạo lịch có vòng phụ thuộc khóa, chẳng hạn A giữ dòng X rồi cần Y, B giữ Y rồi cần X. Barrier chỉ giúp điều phối các pha; database mới quyết định nạn nhân và lỗi cụ thể.

Không bắt buộc một worker cố định luôn là nạn nhân nếu database không cam kết điều đó. Assertion nên dựa trên hợp đồng: một transaction bị từ chối theo cơ chế dự kiến, các transaction còn lại kết thúc đúng và dữ liệu không vi phạm invariant.

Với lock timeout hoặc `NOWAIT`, kiểm thử phải dùng đúng cấu hình/dialect và phân loại lỗi tương ứng. Không gộp mọi exception thành “đã phát hiện xung đột” vì một lỗi kết nối hoặc thiếu bảng cũng có thể làm worker thất bại.

Nếu retry sau deadlock hoặc serialization failure, cần kiểm tra retry ở transaction mới và trạng thái cuối, không chỉ đếm số lần gọi lại mapper.

## 15. Những nguồn nhiễu cần loại bỏ

| Nguồn nhiễu | Ảnh hưởng |
|---|---|
| Fixture chưa commit | Worker không thấy dữ liệu hoặc chờ khóa ngoài ý muốn |
| Pool quá nhỏ | Worker chờ connection thay vì kiểm tra tranh chấp |
| Chia sẻ `SqlSession` | Lẫn cache, transaction và trạng thái không an toàn giữa thread |
| Outer transaction của test framework | Ranh giới commit khác với lịch mô tả |
| Isolation mặc định không rõ | Kết quả 0 dòng và serialization failure có thể khác |
| Cache không được xác định | Đọc lại có thể không phản ánh trạng thái database |
| Job khác cùng dùng bảng | Tạo khóa hoặc thay dữ liệu ngoài kịch bản |
| Lỗi worker bị bỏ qua | Test chính có thể xanh dù một bên không chạy xong |
| Sleep cố định | Phụ thuộc tốc độ CPU, network và CI |

Dữ liệu nên có namespace riêng hoặc database/schema riêng cho nhóm test. Không để một bài kiểm thử khác reset bảng trong khi kịch bản đồng thời đang chạy.

## 16. Assertion trạng thái quan trọng hơn thứ tự log

Log có thể được buffer, ghi qua nhiều thread hoặc sắp xếp theo thời điểm thu thập khác nhau. Không dùng thứ tự dòng log làm bằng chứng duy nhất rằng A commit trước B update.

Bằng chứng nên là:

- Latch được phát tại đúng vị trí sau sự kiện đã hoàn tất.
- Kết quả hoặc exception của từng `Future`.
- Trạng thái khóa quan sát từ database khi mục tiêu là khóa.
- Dữ liệu cuối sau khi các transaction kết thúc.
- Invariant nghiệp vụ, chẳng hạn quantity không âm và tổng lượng thay đổi đúng.

Log chẩn đoán vẫn hữu ích nếu chỉ chứa nhãn worker, pha, transaction hoặc mã lỗi phù hợp. Không dump toàn bộ SQL và tham số nhạy cảm để theo dõi lịch.

## 17. Kiểm thử nhiều lịch thay vì chỉ lặp lại một lịch ngẫu nhiên

Một bộ tình huống có thể gồm:

| Lịch | Hợp đồng cần bảo vệ |
|---|---|
| Cả hai đọc trước khi A ghi | B không ghi đè từ version cũ |
| B chỉ đọc sau A commit | B thấy trạng thái phù hợp với isolation |
| A rollback thay vì commit | Dữ liệu và khóa được giải phóng đúng |
| Hai cập nhật tương đối cùng đích | Không mất thay đổi, không âm theo điều kiện |
| Khóa theo thứ tự đối nghịch | Lỗi/retry và invariant đúng |
| Cùng ID nhưng tenant khác | Không mở rộng phạm vi vì tranh chấp |
| Một worker lỗi trước pha đồng bộ | Test kết thúc có giới hạn, không treo |

Lặp stress test nhiều lần có thể bổ sung phát hiện, nhưng không thay thế một kịch bản đã điều khiển rõ các sự kiện gây lỗi. Một test ngẫu nhiên xanh nhiều lần vẫn có thể chưa từng tạo ra lịch cần kiểm tra.

## 18. Cách đọc một lần thất bại

Khi test lỗi, lần lượt hỏi:

1. Worker có lấy được connection riêng không?
2. Fixture có được commit và nhìn thấy theo isolation đã chọn không?
3. Mỗi bên đã tới pha nào trước khi chờ?
4. Có exception gốc nào trong `Future` không?
5. Database đang báo lock, serialization, constraint hay một lỗi khác?
6. Transaction nào đã commit hoặc rollback?
7. Trạng thái cuối có vi phạm invariant không?

Không bắt đầu bằng việc tăng sleep hoặc bỏ timeout. Chỉ tăng ngân sách thời gian khi có bằng chứng môi trường cần thêm thời gian và lịch vẫn được điều khiển bằng sự kiện.

## 19. Tiêu chí của một bài kiểm thử đồng thời đáng tin

Một bài kiểm thử có lịch rõ, mỗi worker có transaction riêng, các điểm chờ có deadline, lỗi được truyền về test chính và trạng thái cuối được đọc độc lập. Nếu mục tiêu là khóa, nó chứng minh trạng thái khóa; nếu mục tiêu là dữ liệu cũ, nó chứng minh cả hai bên đã đọc snapshot cần thiết.

Với MyBatis, SQL vẫn là nơi thể hiện điều kiện version, khóa và invariant dữ liệu. Kiểm thử đồng thời nên làm rõ đúng những điểm đó, thay vì giao việc tạo lịch cho tốc độ chạy ngẫu nhiên của các thread.