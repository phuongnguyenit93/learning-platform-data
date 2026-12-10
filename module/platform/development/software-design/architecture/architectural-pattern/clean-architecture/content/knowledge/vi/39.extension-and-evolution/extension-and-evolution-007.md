# Thay công nghệ lưu trữ hoặc giao thức tích hợp bằng kế hoạch chuyển đổi cụ thể

## 1. Thay đổi công nghệ phải có kế hoạch dữ liệu và khả năng quay lui

Một ứng dụng có thể đã phụ thuộc vào MySQL trong nhiều năm, hoặc tích hợp một đối tác qua REST API phiên bản cũ. Khi cần thay công nghệ lưu trữ hoặc giao thức, thay adapter là một phần của công việc; phần khó hơn là chuyển dữ liệu, giữ hành vi tương đương, điều phối cutover và bảo vệ dữ liệu mới phát sinh.

Case study này dùng tình huống chuyển persistence từ MySQL sang PostgreSQL. Cùng một nguyên tắc áp dụng khi thay REST bằng gRPC: giữ contract nội bộ ổn định, thêm adapter mới, chuyển traffic có kiểm soát và kiểm tra tương thích.

Trong Clean Architecture, use case phụ thuộc port do application sở hữu. Adapter cũ và adapter mới cùng implement port đó; Composition Root quyết định implementation nào đang hoạt động. Nhờ vậy, chính sách nghiệp vụ không cần biết database hoặc giao thức cụ thể.

Bài thuộc chương **Mở rộng và tiến hóa** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

## 2. Xác định ranh giới trước khi chuyển

Giả sử hệ thống quản lý đơn hàng có use case tạo đơn. Trước migration, application đang dùng MySQL adapter; mục tiêu là chuyển sang PostgreSQL mà không đổi quy tắc tạo đơn.

Domain model không chứa kiểu JDBC hoặc ORM:

```java
// domain/OrderId.java
package com.acme.orders.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/Order.java
package com.acme.orders.domain;

import java.util.Objects;

public record Order(
    OrderId id,
    long amountMinor,
    String currency,
    long version
) {
    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(currency);
        if (amountMinor <= 0 || version < 1
                || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }
}
```

Application định nghĩa port theo nhu cầu nghiệp vụ:

```java
// application/port/out/OrderRepository.java
package com.acme.orders.application.port.out;

import com.acme.orders.domain.Order;
import com.acme.orders.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

Use case chỉ phụ thuộc port:

```java
// application/CreateOrder.java
package com.acme.orders.application;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.Order;
import java.util.Objects;

public final class CreateOrder {
    private final OrderRepository orders;

    public CreateOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public Order execute(Order order) {
        orders.save(order);
        return order;
    }
}
```

Trong ví dụ này, version là phiên bản tăng đơn điệu của aggregate. Khi cập nhật một đơn, application/domain phải tăng version trong cùng thao tác nghiệp vụ. CDC dùng version để phát hiện event cũ hoặc replay; không lấy timestamp máy làm thứ tự phiên bản vì đồng hồ có thể lệch và hai cập nhật có thể cùng timestamp.

Port nên diễn đạt semantics cần giữ qua migration. Nếu repository hiện tại có transaction, optimistic locking hoặc uniqueness guarantees, ghi rõ chúng trong contract và integration tests trước khi đổi adapter.

## 3. Hai adapter, một contract

Adapter MySQL hiện tại:

```java
// adapter/out/mysql/MySqlOrderRepositoryAdapter.java
package com.acme.orders.adapter.out.mysql;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;
import java.util.UUID;

public final class MySqlOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    public MySqlOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            """
            INSERT INTO orders (id, amount_minor, currency, version)
            VALUES (?, ?, ?, ?)
            """,
            order.id().value().toString(),
            order.amountMinor(),
            order.currency(),
            order.version()
        );
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "SELECT id, amount_minor, currency, version FROM orders WHERE id = ?",
            rs -> rs.next()
                ? Optional.of(new Order(
                    new OrderId(UUID.fromString(rs.getString("id"))),
                    rs.getLong("amount_minor"),
                    rs.getString("currency"),
                    rs.getLong("version")
                ))
                : Optional.empty(),
            id.value()
        );
    }
}
```

Adapter PostgreSQL mới implement đúng port:

```java
// adapter/out/postgres/PostgresOrderRepositoryAdapter.java
package com.acme.orders.adapter.out.postgres;

import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import org.springframework.jdbc.core.JdbcTemplate;
import java.util.Optional;
import java.util.UUID;

public final class PostgresOrderRepositoryAdapter implements OrderRepository {
    private final JdbcTemplate jdbc;

    public PostgresOrderRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void save(Order order) {
        jdbc.update(
            """
            INSERT INTO orders (id, amount_minor, currency, version)
            VALUES (?, ?, ?, ?)
            """,
            order.id().value(),
            order.amountMinor(),
            order.currency(),
            order.version()
        );
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(
            "SELECT id, amount_minor, currency, version FROM orders WHERE id = ?",
            rs -> rs.next()
                ? Optional.of(new Order(
                    new OrderId(UUID.fromString(rs.getString("id"))),
                    rs.getLong("amount_minor"),
                    rs.getString("currency"),
                    rs.getLong("version")
                ))
                : Optional.empty(),
            id.value()
        );
    }
}
```

Đây là phần tối thiểu để thấy hai adapter có thể thay thế nhau; production adapter còn phải triển khai đầy đủ transaction, update, optimistic locking, timeout và error translation theo contract hiện tại. Không coi hai class cùng implement interface là đủ chứng minh hành vi tương đương.

Composition Root chọn adapter. Trước cutover:

```java
OrderRepository repository = new MySqlOrderRepositoryAdapter(mysqlJdbc);
CreateOrder createOrder = new CreateOrder(repository);
```

Sau cutover:

```java
OrderRepository repository = new PostgresOrderRepositoryAdapter(postgresJdbc);
CreateOrder createOrder = new CreateOrder(repository);
```

Use case `CreateOrder` không đổi. Nếu phải sửa use case chỉ vì SQL dialect, JDBC driver hoặc connection pool thay đổi, persistence detail có thể đã rò qua boundary.

## 4. Kế hoạch chuyển MySQL sang PostgreSQL

Dùng chiến lược **Expand – Migrate – Contract**. Chuyển đổi được chia thành các giai đoạn có thể quan sát và dừng lại.

### Giai đoạn A — Khảo sát và chuẩn bị

Trước khi viết migration:

- Liệt kê bảng, index, unique constraint, foreign key, trigger, stored procedure và job liên quan.
- Xác định kiểu dữ liệu có khác biệt: `DATETIME`/`TIMESTAMP WITH TIME ZONE`, `AUTO_INCREMENT`/sequence, collation, JSON, decimal và boolean.
- Ghi baseline về số bản ghi, dung lượng, query latency, transaction duration, error rate và mục tiêu RPO/RTO.
- Xác định dữ liệu nào có thể backfill, dữ liệu nào có TTL hoặc không còn cần giữ.
- Xác định owner, thời gian cutover, tiêu chí dừng và người có quyền quyết định rollback.

Chuẩn hóa ý nghĩa dữ liệu trước khi chuyển. Ví dụ, lưu thời điểm tuyệt đối dưới dạng UTC/`Instant`; không diễn giải lại một `DATETIME` cũ như UTC nếu dữ liệu gốc thực ra là giờ địa phương. Tiền nên lưu bằng minor units hoặc decimal chính xác, không chuyển qua floating point.

### Giai đoạn B — Expand: chuẩn bị đích và khả năng tương thích

1. Tạo schema PostgreSQL và index/constraint tương ứng.
2. Thêm `version` hoặc metadata cần cho CDC vào nguồn nếu chưa có; triển khai tương thích để mọi lần cập nhật tăng version.
3. Tạo PostgreSQL adapter và kiểm thử contract với database đích.
4. Cấu hình CDC đọc MySQL binlog ở chế độ row-based, lưu offset/checkpoint bền vững.
5. Chuẩn bị dashboard cho replication lag, số event lỗi, dead-letter và chênh lệch dữ liệu.

Trong giai đoạn này, MySQL vẫn là nguồn dữ liệu có thẩm quyền. Ứng dụng chỉ ghi MySQL; không triển khai hai lệnh ghi độc lập từ use case sang hai database vì một bên có thể commit trong khi bên kia thất bại.

### Giai đoạn C — Migrate: snapshot và phát lại thay đổi

Một quy trình điển hình:

1. Bắt đầu CDC và ghi nhận watermark/offset `W0`.
2. Lấy snapshot nhất quán của MySQL tại mốc tương ứng.
3. Backfill snapshot theo từng partition/chunk để giới hạn tải.
4. Chuyển đổi row sang schema PostgreSQL và upsert theo primary key cùng version.
5. Phát lại CDC từ `W0` theo thứ tự của từng aggregate.
6. Lưu checkpoint sau khi batch được ghi thành công; retry phải an toàn.

Ví dụ upsert ở PostgreSQL:

```sql
INSERT INTO orders (id, amount_minor, currency, version)
VALUES (:id, :amount_minor, :currency, :version)
ON CONFLICT (id) DO UPDATE
SET amount_minor = EXCLUDED.amount_minor,
    currency = EXCLUDED.currency,
    version = EXCLUDED.version
WHERE orders.version < EXCLUDED.version;
```

Upsert này cho phép replay event cũ mà không ghi đè phiên bản mới hơn. Consumer cần xử lý kết quả không cập nhật: nếu target đã có cùng version và cùng payload thì đó là replay trùng; nếu cùng version nhưng payload khác thì đưa vào hàng lỗi để điều tra; nếu target có version cao hơn thì event đến trễ và có thể bỏ qua theo quy tắc ordering.

Nếu nguồn có xóa dữ liệu, biểu diễn delete bằng tombstone/version hoặc cơ chế CDC tương đương. Nếu chỉ bỏ qua delete, bản ghi cũ có thể sống lại khi backfill/replay. Nếu có nhiều thay đổi cho cùng order, giữ thứ tự theo aggregate ID; không dựa vào thứ tự xử lý song song toàn cục.

### Giai đoạn D — Verify: chứng minh dữ liệu và hành vi tương đương

Không chỉ so sánh tổng số row. Kiểm tra:

- Count theo bảng và partition.
- Checksum trên dữ liệu đã chuẩn hóa, loại các cột không mang ý nghĩa như timestamp kỹ thuật.
- Nullability, unique constraint, foreign key và orphan records.
- Tổng tiền theo currency, trạng thái đơn và các invariant nghiệp vụ.
- Truy vấn đại diện, pagination, sort order và timezone.
- CDC lag bằng 0 hoặc dưới ngưỡng được chấp nhận tại thời điểm cutover.
- Shadow read: chạy query trên cả hai nguồn, so sánh kết quả nhưng chỉ trả kết quả từ MySQL cho người dùng.

Shadow read chỉ phù hợp với thao tác đọc an toàn. Không gọi hai lần các command gây side effect để so sánh kết quả.

### Giai đoạn E — Cutover: chuyển nguồn có thẩm quyền

Một cutover có kiểm soát:

1. Thông báo cửa sổ chuyển đổi và tạm dừng hoặc điều tiết command ghi.
2. Ghi nhận watermark cuối `W1`; đợi CDC xử lý hết thay đổi tới `W1`.
3. Chạy kiểm tra chênh lệch cuối và xác nhận constraint.
4. Đổi Composition Root/configuration để mọi read/write dùng PostgreSQL.
5. Chạy smoke test: tạo, đọc, cập nhật và truy vấn các luồng quan trọng.
6. Theo dõi lỗi, latency, connection pool, lock và replication/CDC trong giai đoạn ổn định.
7. Giữ MySQL ở chế độ read-only trong thời gian rollback đã định.

Sau thời điểm chuyển, PostgreSQL là nguồn có thẩm quyền. Không để một số instance ghi MySQL trong khi instance khác ghi PostgreSQL.

### Giai đoạn F — Contract: dọn đường cũ

Chỉ sau khi hết cửa sổ rollback và đạt tiêu chí ổn định:

- Ngừng CDC và lưu checkpoint/audit cần thiết.
- Gỡ MySQL adapter, driver, credential và cấu hình không còn dùng.
- Loại bỏ schema/cột chuyển tiếp theo migration riêng.
- Cập nhật runbook, sơ đồ và ADR.
- Lưu bản backup/retention theo chính sách dữ liệu.

Không xóa nguồn cũ ngay sau khi đổi traffic; giữ đủ lâu để điều tra và khôi phục theo kế hoạch.

## 5. Rollback phải tính đến dữ liệu phát sinh sau cutover

Trước cutover, rollback thường là dừng migration và tiếp tục dùng MySQL vì nguồn cũ vẫn có thẩm quyền.

Sau khi PostgreSQL nhận lệnh ghi mới, chỉ đổi config quay về MySQL là **không an toàn**: những order mới hoặc cập nhật mới có thể chưa tồn tại ở MySQL.

Trước khi triển khai, chọn rõ một trong các cách:

- **Reverse replication:** trong cửa sổ rollback, đồng bộ thay đổi từ PostgreSQL về MySQL bằng CDC/outbox có kiểm soát.
- **Write freeze và reconcile:** dừng ghi, trích xuất toàn bộ thay đổi sau cutover, áp dụng và xác minh vào MySQL rồi mới chuyển lại.
- **Forward-fix:** giữ PostgreSQL là nguồn có thẩm quyền, khắc phục lỗi ở adapter/schema và triển khai tiếp.

Nếu không có reverse replication hoặc quy trình reconcile đã thử nghiệm, ghi rõ rằng rollback sau khi có write mới cần downtime và có thể không khả thi trong RTO. Đừng tuyên bố “có thể rollback bằng feature flag” nếu dữ liệu không được đồng bộ ngược.

## 6. Kiểm thử adapter theo cùng một contract

Dùng chung contract test để bảo đảm MySQL và PostgreSQL thực hiện cùng semantics. Mỗi adapter chạy bộ test trên database riêng tương ứng:

```java
import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderRepositoryContractTest {
    protected abstract OrderRepository repository();
    protected abstract void resetDatabase();

    @BeforeEach
    void reset() {
        resetDatabase();
    }

    @Test
    void savesAndReadsOrder() {
        var order = new Order(
            new OrderId(UUID.fromString(
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
            )),
            1250,
            "USD",
            1
        );

        repository().save(order);

        assertEquals(
            Optional.of(order),
            repository().findById(order.id())
        );
    }

    @Test
    void returnsEmptyForUnknownOrder() {
        var missing = new OrderId(UUID.fromString(
            "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        ));

        assertTrue(repository().findById(missing).isEmpty());
    }
}
```

Concrete test class cung cấp adapter đã kết nối database test/container:

```java
import com.acme.orders.application.port.out.OrderRepository;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class PostgresOrderRepositoryContractTest
        extends OrderRepositoryContractTest {
    @Autowired
    private JdbcTemplate jdbc;

    @Override
    protected OrderRepository repository() {
        return new PostgresOrderRepositoryAdapter(jdbc);
    }

    @Override
    protected void resetDatabase() {
        jdbc.update("DELETE FROM orders");
    }
}
```

Spring test context phải được cấu hình để dùng PostgreSQL test container; không dùng database production trong test. Tạo class tương tự cho MySQL. Bộ contract test thực tế cần bổ sung update/version conflict, unique constraint, transaction rollback, timestamp và precision.

## 7. Kiểm thử replay và use case

CDC consumer cần idempotent. Một fake target nhỏ có thể giữ version mới nhất của mỗi order:

```java
import java.util.HashMap;
import java.util.Map;

record OrderChange(
    String orderId,
    long version,
    long amountMinor,
    String currency,
    boolean deleted
) {}

final class InMemoryVersionedOrderWriter {
    private final Map<String, OrderChange> rows = new HashMap<>();

    void apply(OrderChange change) {
        var current = rows.get(change.orderId());
        if (current == null || change.version() > current.version()) {
            rows.put(change.orderId(), change);
        }
    }

    int countById(String id) {
        return rows.containsKey(id) && !rows.get(id).deleted() ? 1 : 0;
    }

    long versionOf(String id) {
        return rows.get(id).version();
    }
}
```

Test replay cùng event hai lần và event cũ đến trễ:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class VersionedReplayTest {
    @Test
    void replayingSameChangeTwiceDoesNotDuplicateOrder() {
        var target = new InMemoryVersionedOrderWriter();
        var change = new OrderChange("order-42", 3, 1250, "USD", false);

        target.apply(change);
        target.apply(change);

        assertEquals(1, target.countById("order-42"));
        assertEquals(3, target.versionOf("order-42"));
    }

    @Test
    void olderChangeDoesNotOverwriteNewerVersion() {
        var target = new InMemoryVersionedOrderWriter();
        target.apply(new OrderChange("order-42", 4, 1500, "USD", false));
        target.apply(new OrderChange("order-42", 3, 1250, "USD", false));

        assertEquals(4, target.versionOf("order-42"));
        assertEquals(1, target.countById("order-42"));
    }

    @Test
    void deleteTombstoneIsNotUndoneByOlderSnapshot() {
        var target = new InMemoryVersionedOrderWriter();
        target.apply(new OrderChange("order-42", 5, 1500, "USD", true));
        target.apply(new OrderChange("order-42", 4, 1500, "USD", false));

        assertEquals(0, target.countById("order-42"));
        assertEquals(5, target.versionOf("order-42"));
    }
}
```

Fake trên mô tả quy tắc ordering; production consumer còn cần checkpoint bền vững, retry, dead-letter và xử lý cùng version nhưng payload khác. Trường hợp cùng version khác payload phải được báo lỗi, không âm thầm ghi đè.

Use case test tiếp tục dùng fake repository:

```java
import com.acme.orders.application.CreateOrder;
import com.acme.orders.application.port.out.OrderRepository;
import com.acme.orders.domain.*;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CreateOrderTest {
    @Test
    void createOrderUsesApplicationPort() {
        var saved = new AtomicReference<Order>();
        OrderRepository repository = new OrderRepository() {
            @Override
            public void save(Order order) {
                saved.set(order);
            }

            @Override
            public Optional<Order> findById(OrderId id) {
                return Optional.ofNullable(saved.get());
            }
        };
        var useCase = new CreateOrder(repository);
        var order = new Order(
            new OrderId(UUID.fromString(
                "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
            )),
            1250,
            "USD",
            1
        );

        var result = useCase.execute(order);

        assertEquals(order, result);
        assertEquals(Optional.of(order), repository.findById(order.id()));
    }
}
```

Use case test không đổi giữa MySQL và PostgreSQL. Contract test chứng minh adapter; integration/migration test chứng minh CDC, schema, constraint và dữ liệu; architecture test bảo vệ hướng phụ thuộc. Không dùng một loại test để thay cho loại còn lại.

## 8. Bảo vệ Dependency Rule bằng architecture test

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
    packages = "com.acme.orders",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class PersistenceDependencyTest {
    @ArchTest
    static final ArchRule application_does_not_depend_on_database_adapters =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat().resideInAnyPackage(
                "..adapter.out.mysql..",
                "..adapter.out.postgres..",
                "org.springframework.jdbc.."
            );
}
```

Sau cutover, application không cần import PostgreSQL adapter. Composition Root chọn implementation. Architecture test giúp ngăn một thay đổi sau này kéo JDBC hoặc package adapter ngược vào use case.

## 9. Nếu thay giao thức tích hợp thay vì database

Cùng cách làm áp dụng cho việc thay REST API v1 bằng gRPC v2:

1. Giữ output port nội bộ, ví dụ `FraudCheckGateway`.
2. Viết gRPC adapter dịch request/response, deadline, metadata, authentication và error status sang contract nội bộ.
3. Chạy contract test cho cả REST và gRPC adapter với cùng bộ ca nghiệp vụ.
4. Triển khai consumer có thể gọi giao thức cũ/mới theo cấu hình ở Composition Root.
5. Với read-only request, có thể shadow và so sánh response đã chuẩn hóa. Với command, không gửi hai lần nếu chưa có idempotency contract.
6. Chuyển traffic theo nhóm/percentage, theo dõi timeout, latency, error code và tỷ lệ kết quả không xác định.
7. Chỉ bỏ REST adapter sau khi consumer cũ đã ngừng và cửa sổ rollback kết thúc.

Giao thức mới thường khác semantics chứ không chỉ khác serialization. Cần kiểm tra timeout/deadline, retry, ordering, idempotency, authentication, pagination, error mapping và compatibility của schema. Nếu contract nội bộ không thể biểu diễn capability mới, thay đổi port là một quyết định application có chủ đích; không để type gRPC tự lọt vào domain.

## 10. Checklist chuyển đổi

- [ ] Port nội bộ ổn định và không chứa type của công nghệ cũ/mới.
- [ ] Contract test chạy được trên adapter cũ và mới.
- [ ] Schema đích có constraint, index và kiểu dữ liệu tương đương.
- [ ] Snapshot watermark và CDC checkpoint được lưu bền vững.
- [ ] Backfill theo chunk có retry và idempotency.
- [ ] Update được sắp thứ tự theo aggregate/version; delete có tombstone.
- [ ] Count, checksum và invariant nghiệp vụ được so sánh.
- [ ] Shadow read không gây side effect kép.
- [ ] Cutover có write barrier, kiểm tra cuối và smoke test.
- [ ] Rollback sau cutover có reverse sync/reconcile hoặc được xác định là không khả thi.
- [ ] Nguồn cũ chỉ bị loại bỏ sau khi hết cửa sổ rollback.
- [ ] Composition Root là nơi chọn adapter; application không phụ thuộc database/protocol SDK.

**Kết luận:** Thay storage hoặc integration protocol là một migration có nhiều giai đoạn, không chỉ là đổi driver hay endpoint. Giữ port nội bộ ổn định, thêm adapter mới, chuyển dữ liệu/traffic bằng kế hoạch có checkpoint, xác minh tính tương đương và định nghĩa rollback dựa trên dữ liệu thực sự đã ghi. Khi hoàn tất, loại bỏ adapter cũ và giữ Dependency Rule để lần thay đổi tiếp theo có phạm vi nhỏ hơn.
