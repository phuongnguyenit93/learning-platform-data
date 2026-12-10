# Quản lý thay đổi schema và tính tương thích của adapter lưu trữ

## 1. Vì sao thay đổi database có thể làm gián đoạn chính sách ứng dụng?

Một hệ thống bán hàng lưu tên người nhận trong cột `customer_name`. Sau một thời gian, nghiệp vụ yêu cầu đổi tên thành `recipient_name` để phân biệt người nhận với chủ tài khoản. Nhóm phát triển có thể nghĩ đây chỉ là thao tác đổi tên cột:

```sql
ALTER TABLE orders RENAME COLUMN customer_name TO recipient_name;
```

Nếu phiên bản ứng dụng đang chạy vẫn truy vấn `customer_name`, request đọc đơn sẽ lỗi ngay sau migration. Trong môi trường triển khai rolling update, có thể còn nhiều instance cũ cùng phục vụ traffic trong lúc instance mới đã được cập nhật. Một migration đúng với phiên bản mới **chưa chắc tương thích với phiên bản cũ đang chạy**.

Thay đổi schema còn có thể ảnh hưởng:

- Dữ liệu lịch sử chưa được chuyển đổi hoặc có giá trị không hợp lệ.
- Cột mới có ràng buộc `NOT NULL` nhưng dữ liệu cũ chưa có giá trị.
- Enum/status mới khiến adapter cũ không đọc được.
- Kiểu tiền tệ, độ chính xác, timezone hoặc đơn vị lưu trữ thay đổi.
- Index, khóa ngoại hoặc constraint làm ghi dữ liệu chậm hoặc thất bại.
- Khả năng rollback ứng dụng khi phiên bản mới đã ghi theo schema mới.

Trong **Clean Architecture**, database là chi tiết của tầng ngoài. **Persistence adapter** chuyển đổi giữa schema lưu trữ và domain model; domain/use case không nên phụ thuộc tên bảng, tên cột, ORM entity hoặc kiểu driver. Vì vậy, thay đổi schema thường nên được xử lý tại adapter và quy trình migration, để chính sách nghiệp vụ tiếp tục hoạt động theo hợp đồng ổn định.

Bài thuộc chương **Ánh xạ lưu trữ** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

**Sau bài học, bạn có thể:**

1. Phân biệt thay đổi schema với thay đổi mô hình domain và hợp đồng của use case.
2. Thiết kế migration theo các giai đoạn **expand – migrate – contract** khi ứng dụng triển khai nhiều phiên bản.
3. Duy trì khả năng đọc/ghi tương thích trong thời gian rolling deployment.
4. Lập kế hoạch backfill, kiểm tra dữ liệu, rollback và thời điểm loại bỏ cột cũ.
5. Viết adapter mapping rõ ràng, không để ORM/SQL type rò rỉ vào domain.
6. Thiết kế unit test, integration test, migration test và kiểm thử ma trận tương thích.

## 2. Schema là hợp đồng lưu trữ, không phải mô hình domain

Schema database mô tả **cách dữ liệu được lưu và ràng buộc tại một công nghệ cụ thể**. Domain model mô tả **khái niệm và quy tắc nghiệp vụ**. Hai mô hình có thể giống nhau ở một số trường nhưng không cần trùng cấu trúc.

Ví dụ, domain có thể biểu diễn:

```java
// Domain model: không có annotation JPA hoặc tên cột SQL.
public record RecipientName(String value) {
    public RecipientName {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tên người nhận không hợp lệ");
        }
        value = value.strip();
    }
}

public record Order(String id, RecipientName recipientName) {}
```

Trong database, dữ liệu đó có thể được lưu dưới dạng:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL
);
```

Domain gọi khái niệm là `RecipientName`, trong khi schema cũ gọi cột là `customer_name`. Persistence adapter chịu trách nhiệm ánh xạ giữa hai cách biểu diễn.

### 2.1. Bốn lớp hợp đồng cần phân biệt

| Hợp đồng | Bên sở hữu | Ví dụ | Lý do thay đổi |
| --- | --- | --- | --- |
| **Domain model** | Domain | `Order`, `RecipientName` | Quy tắc và ngôn ngữ nghiệp vụ |
| **Application port** | Application hoặc domain theo nhu cầu | `OrderRepository.load(id)` | Nhu cầu use case cần từ lưu trữ |
| **Persistence mapping** | Persistence adapter | `customer_name` → `RecipientName` | Schema, ORM, driver và kiểu lưu trữ |
| **Database schema** | Storage/database boundary | Cột, index, constraint, migration | Hiệu năng, lưu trữ và tiến hóa dữ liệu |

**Đổi tên cột không tự động có nghĩa phải đổi domain.** Nếu khái niệm nghiệp vụ vẫn là tên người nhận, adapter có thể tiếp tục ánh xạ cột mới vào `RecipientName`.

### 2.2. Chiều phụ thuộc theo Dependency Rule

```mermaid
flowchart TB
    subgraph Inner["Chính sách phía trong"]
      DOMAIN["Domain: Order / RecipientName"]
      APP["Application: OrderReader port / use case"]
    end
    subgraph Outer["Chi tiết phía ngoài"]
      ADAPTER["Persistence adapter + Mapper"]
      DB["Database schema / SQL / ORM"]
      MIG["Migration scripts"]
    end
    APP --> DOMAIN
    ADAPTER -.->|"implements port"| APP
    ADAPTER --> DOMAIN
    ADAPTER --> DB
    MIG --> DB
```

Application định nghĩa nhu cầu đọc/ghi; persistence adapter hiện thực port, ánh xạ dữ liệu và giao tiếp với database. Migration script thay đổi schema ở phía storage. **Domain không import migration tool, JDBC, JPA hoặc tên cột**.

Nếu dùng JPA, có thể có `OrderJpaEntity` với `@Column(name = "recipient_name")` trong adapter. Đừng mặc định class có annotation `@Entity` chính là domain entity; đó là một lựa chọn mapping cần đánh giá theo hướng phụ thuộc.

## 3. Những loại thay đổi schema và rủi ro tương thích

Không phải thay đổi nào cũng có cùng mức độ nguy hiểm.

| Thay đổi | Ví dụ | Rủi ro chính | Cách tiếp cận cần xem xét |
| --- | --- | --- | --- |
| Thêm cột nullable | Thêm `recipient_name` | Code cũ có thể bỏ qua; code mới phải xử lý null | Thêm trước, triển khai code tương thích, backfill |
| Thêm cột có default | `currency_code DEFAULT 'VND'` | Default có thể không đúng cho mọi dữ liệu; chi phí DDL phụ thuộc DB | Xác định ý nghĩa dữ liệu cũ, kiểm tra hành vi engine |
| Đổi tên cột | `customer_name` → `recipient_name` | Phiên bản cũ không còn tìm thấy cột | Expand/dual-write/backfill/switch-read/contract |
| Đổi kiểu dữ liệu | `VARCHAR` → `UUID` | Parse thất bại, mất dữ liệu hoặc truncate | Thêm cột mới, chuyển đổi có kiểm soát, xác minh |
| Tách/gộp trường | `full_name` → `first_name` + `last_name` | Không thể khôi phục chính xác từ dữ liệu cũ | Quy tắc chuyển đổi, dữ liệu không phân tích được, giữ snapshot |
| Đổi nullability | nullable → `NOT NULL` | Bản ghi cũ và writer cũ không cung cấp giá trị | Backfill, kiểm tra, cập nhật writer, thêm constraint |
| Thêm enum/status | Thêm `REFUNDED` | Adapter cũ có thể lỗi khi parse enum | Tương thích reader, rollout theo phiên bản |
| Xóa cột/bảng | Bỏ `customer_name` | Rollback và reader cũ bị phá | Chỉ contract sau khi không còn consumer cũ |
| Thay khóa/index | Đổi primary key hoặc unique key | Tác động tham chiếu, ghi đồng thời, hiệu năng | Kế hoạch migration dữ liệu và kiểm tra toàn vẹn |

### 3.1. Thay đổi thường tương thích và không tương thích

Một thay đổi được gọi là **backward compatible** khi code/consumer cũ vẫn hoạt động với schema hoặc dữ liệu mới theo hợp đồng đã định. **Forward compatible** khi code/consumer mới có thể hoạt động với schema hoặc dữ liệu cũ trong phạm vi được hỗ trợ.

Hai khái niệm này luôn phải gắn với **cặp phiên bản cụ thể**:

- Adapter cũ đọc schema đã thêm một cột nullable thường có thể tiếp tục hoạt động nếu nó không dùng `SELECT *` và không bị constraint mới làm ghi thất bại.
- Adapter mới đọc schema cũ sẽ lỗi nếu nó truy vấn cột mới chưa được tạo.
- Adapter cũ đọc một status code mới có thể ném lỗi nếu dùng `Enum.valueOf` không có fallback được định nghĩa.
- Schema mới có thể vẫn nhận dữ liệu từ writer cũ nếu cột mới có default hoặc còn nullable; điều đó không đảm bảo giá trị được điền đúng về mặt nghiệp vụ.

**Không có quy tắc chung rằng thêm cột luôn an toàn.** Trigger, view, stored procedure, ORM schema validation, `SELECT *`, constraint và ứng dụng khác dùng chung database đều có thể bị ảnh hưởng.

### 3.2. Tương thích kỹ thuật và tính đúng đắn nghiệp vụ

Một migration có thể chạy thành công, mọi câu SQL đều thực thi được nhưng dữ liệu vẫn sai. Ví dụ:

- Cột `recipient_name` được backfill từ `customer_name`, nhưng cột cũ thực chất là tên tài khoản chứ không phải người nhận.
- Mọi đơn lịch sử được gán `currency_code = 'VND'` dù một số đơn đã lưu ngoại tệ.
- Timestamp được đổi từ local time sang UTC mà không biết múi giờ nguồn.
- Mã trạng thái không biết bị ánh xạ mặc định thành `DRAFT`.

Vì vậy, kiểm tra migration phải có **ngữ nghĩa dữ liệu**: xác định nguồn, đơn vị, quy tắc chuyển đổi, dữ liệu không chuyển được và cách xử lý ngoại lệ. “DDL thành công” chỉ là một phần của tính đúng.

## 4. Expand – migrate – contract: tiến hóa schema an toàn

Khi có rolling deployment, nhiều phiên bản ứng dụng có thể cùng chạy. Mẫu **expand – migrate – contract** chia một thay đổi lớn thành những bước nhỏ để schema và code tương thích trong giai đoạn chuyển tiếp.

Ta dùng ví dụ đổi tên cột `customer_name` thành `recipient_name`. Giả định:

- Phiên bản cũ đọc/ghi `customer_name`.
- Phiên bản mới cần đọc/ghi `recipient_name`.
- Hai cột cùng biểu diễn một khái niệm trong giai đoạn chuyển tiếp.
- Ứng dụng có thể chạy nhiều instance và rollout không đồng thời.

### 4.1. Sơ đồ tiến trình

```mermaid
flowchart LR
    A["1. Expand schema<br/>Thêm recipient_name nullable"] --> B["2. Deploy adapter tương thích<br/>Đọc customer_name<br/>Ghi cả hai cột"]
    B --> C["3. Drain phiên bản cũ<br/>Không còn writer cũ"]
    C --> D["4. Backfill<br/>customer_name → recipient_name"]
    D --> E["5. Switch read<br/>Đọc recipient_name<br/>Vẫn ghi cả hai"]
    E --> F["6. Drain adapter đọc cột cũ"]
    F --> G["7. Contract<br/>Ngừng ghi và xóa customer_name"]
```

Mỗi bước chỉ nên tiến hành khi **điều kiện chuyển bước đã được xác minh**. Không chạy một script rename/drop ngay đầu rollout nếu còn instance cũ có thể truy cập schema.

### 4.2. Giai đoạn 1 — Expand: thêm cấu trúc mới, giữ cấu trúc cũ

Thêm cột mới mà chưa xóa cột cũ:

```sql
-- V001__add_recipient_name.sql
ALTER TABLE orders
    ADD COLUMN recipient_name VARCHAR(200) NULL;
```

Ở giai đoạn này:

- Code cũ tiếp tục đọc/ghi `customer_name`.
- Code mới chưa được phép giả định `recipient_name` đã có dữ liệu.
- Schema có cả hai cột, nên adapter tương thích có thể ghi cả hai.
- Migration không nên đặt `NOT NULL` ngay khi các writer cũ chưa biết cột mới.

Lệnh DDL thực tế cần đánh giá theo database engine: thêm cột, default, index hoặc constraint có thể giữ lock hay rewrite bảng. Với bảng lớn, cần kiểm tra cách chạy online/concurrent và giới hạn lock của engine đang dùng.

### 4.3. Giai đoạn 2 — Deploy adapter tương thích

Triển khai một phiên bản ứng dụng trung gian **ghi cả hai cột nhưng vẫn đọc cột cũ**:

```sql
UPDATE orders
SET customer_name = ?,
    recipient_name = ?
WHERE id = ?;
```

Tại sao chưa chuyển đọc sang cột mới? Trong rolling deployment, một instance cũ có thể vẫn ghi `customer_name` mà không biết `recipient_name`. Nếu adapter mới đọc cột mới trong lúc đó, nó có thể thấy giá trị cũ hoặc null.

Thứ tự này giúp:

1. Instance mới ghi đồng thời cả hai cột.
2. Instance cũ vẫn ghi cột cũ.
3. Mọi instance tiếp tục đọc cột cũ trong giai đoạn hỗn hợp, nên các lần ghi từ instance cũ vẫn được nhìn thấy.
4. Chỉ khi đã drain toàn bộ writer cũ mới có thể coi cột mới là nguồn đọc đáng tin.

Dual-write trong cùng một database nên nằm trong **một transaction** để hai cột không lệch nhau khi một lệnh thất bại. Nếu ghi hai hệ thống độc lập, không thể mặc định một transaction local bảo đảm cả hai; cần thiết kế outbox/saga hoặc cơ chế đồng bộ phù hợp.

### 4.4. Giai đoạn 3 — Drain phiên bản cũ và xác nhận writer

Trước khi backfill/switch read:

- Xác nhận mọi instance cũ đã ngừng nhận traffic và không còn worker/job cũ chạy.
- Kiểm tra các consumer, batch job, script quản trị và dịch vụ khác có thể ghi `customer_name`.
- Theo dõi metric/telemetry theo phiên bản ứng dụng và lỗi ghi.
- Không chỉ dựa vào “deployment báo thành công”; cần xác minh không còn writer không tương thích.

Nếu còn một batch job cũ chạy mỗi đêm, rollout web xong vẫn **chưa đủ điều kiện** chuyển nguồn đọc. Inventory writer là một phần bắt buộc của migration an toàn.

### 4.5. Giai đoạn 4 — Backfill dữ liệu cũ

Sau khi đã loại bỏ writer chỉ ghi cột cũ, sao chép dữ liệu lịch sử sang cột mới. Với bảng nhỏ, có thể dùng một lệnh:

```sql
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL;
```

Điều kiện `IS NULL` giúp thao tác có thể chạy lại mà không ghi đè những giá trị mới đã được ghi vào cột đích. Tuy nhiên, chỉ phù hợp nếu `NULL` thực sự nghĩa là chưa backfill và giá trị nguồn luôn hợp lệ.

Với bảng lớn, nên backfill theo batch/key range:

```sql
-- Pseudocode SQL; cú pháp phân trang/khóa phụ thuộc database.
UPDATE orders
SET recipient_name = customer_name
WHERE id > :last_id
  AND id <= :batch_end
  AND recipient_name IS NULL;
```

Backfill cần:

- Chạy theo lô có giới hạn để kiểm soát lock, WAL/transaction log và tải hệ thống.
- Ghi nhận tiến độ, số bản ghi đã chuyển, số bản ghi còn thiếu và số lỗi.
- Có thể resume từ checkpoint sau khi job dừng.
- Có điều kiện idempotent để chạy lại không tạo dữ liệu sai.
- Xử lý tên rỗng, null, ký tự bất thường hoặc giá trị không phù hợp theo quy tắc nghiệp vụ.
- Không ghi đè dữ liệu mới hơn từ một writer đang hoạt động.

**Không áp dụng mù quáng** `recipient_name = customer_name` nếu hai trường khác ý nghĩa. Migration dữ liệu cần được xác nhận với chủ sở hữu nghiệp vụ và có báo cáo các bản ghi không chuyển đổi được.

### 4.6. Giai đoạn 5 — Switch read nhưng vẫn giữ dual-write

Khi đã backfill và xác minh dữ liệu, triển khai adapter mới **đọc `recipient_name`**, nhưng tiếp tục ghi cả hai cột trong thời gian rollback window:

```sql
SELECT id, recipient_name
FROM orders
WHERE id = ?;
```

```sql
UPDATE orders
SET customer_name = ?,
    recipient_name = ?
WHERE id = ?;
```

Trong lúc rolling deployment từ adapter tương thích (đọc cũ, ghi cả hai) sang adapter mới (đọc mới, ghi cả hai), hai phiên bản vẫn nhìn thấy cùng giá trị. Sau khi tất cả instance cũ đã được drain, cột mới có thể được coi là nguồn đọc chính.

Tiếp tục dual-write giúp **rollback ứng dụng** về adapter cũ vẫn có dữ liệu ở cột `customer_name`. Tuy nhiên, nó chỉ an toàn nếu hai cột luôn được đồng bộ, các writer khác không phá quy tắc và logic mapping hai chiều còn hợp lệ.

### 4.7. Giai đoạn 6 — Contract: ngừng dùng và loại bỏ cột cũ

Sau khi:

- Không còn adapter đọc `customer_name`.
- Không còn writer cũ hoặc script bên ngoài ghi cột cũ.
- Không còn rollback về phiên bản cần cột cũ.
- Dữ liệu ở cột mới đã được xác minh và backup/khả năng khôi phục phù hợp.

có thể triển khai phiên bản chỉ đọc/ghi `recipient_name` rồi xóa cột cũ ở một migration sau:

```sql
-- V003__drop_customer_name.sql
ALTER TABLE orders DROP COLUMN customer_name;
```

**Contract là bước phá vỡ tương thích có chủ đích.** Không gộp nó vào migration expand ban đầu khi chưa chắc chắn mọi consumer cũ đã biến mất.

## 5. Thiết kế adapter mapping để che thay đổi schema

Persistence adapter là nơi biết chi tiết schema. Một mapper tách biệt giúp chuyển row/ORM model thành domain model và ngược lại, tránh để tên cột hoặc annotation đi vào entity.

### 5.1. Domain model ổn định

```java
// example/domain/RecipientName.java
package example.domain;

import java.util.Objects;

public record RecipientName(String value) {
    public RecipientName {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (value.isBlank() || value.length() > 200) {
            throw new IllegalArgumentException("Tên người nhận không hợp lệ");
        }
    }
}
```

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(String id, RecipientName recipientName) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn");
        }
        Objects.requireNonNull(recipientName, "recipientName");
    }
}
```

Domain không biết tên cột cũ hay mới. Nếu chính sách giới hạn độ dài tên thay đổi, đó có thể là một thay đổi domain; nếu chỉ tên cột đổi, không có lý do sửa `RecipientName`.

### 5.2. Persistence row riêng cho schema

Trong adapter, có thể dùng một record phản ánh dữ liệu đọc từ storage:

```java
// example/adapter/persistence/OrderRow.java
package example.adapter.persistence;

public record OrderRow(
        String id,
        String customerName,
        String recipientName) {}
```

Record này là **kiểu nội bộ adapter**, không phải DTO của application. Khi migration hoàn tất và cột cũ bị xóa, có thể bỏ `customerName` khỏi `OrderRow` mà không làm domain thay đổi.

### 5.3. Mapper trong giai đoạn chuyển tiếp

Trong lúc cần đọc schema cũ hoặc mới, mapper có thể hỗ trợ hai dạng dữ liệu:

```java
// example/adapter/persistence/OrderMapper.java
package example.adapter.persistence;

import example.domain.Order;
import example.domain.RecipientName;

public final class OrderMapper {

    public Order toDomain(OrderRow row) {
        if (row == null) {
            throw new IllegalArgumentException("Thiếu dữ liệu order row");
        }

        // Chỉ dùng fallback trong giai đoạn migration đã được định nghĩa.
        String rawName = row.recipientName() != null
                ? row.recipientName()
                : row.customerName();

        if (rawName == null || rawName.isBlank()) {
            throw new InvalidStoredOrder("Không có tên người nhận");
        }
        return new Order(row.id(), new RecipientName(rawName));
    }

    public OrderRow toTransitionRow(Order order) {
        String name = order.recipientName().value();
        return new OrderRow(order.id(), name, name);
    }

    public static final class InvalidStoredOrder extends RuntimeException {
        public InvalidStoredOrder(String message) {
            super(message);
        }
    }
}
```

Fallback `recipientName != null ? recipientName : customerName` chỉ đúng trong **giai đoạn schema chuyển tiếp** và theo giả định hai cột cùng ngữ nghĩa. Sau khi contract, adapter mới chỉ nên đọc cột mới; giữ fallback vĩnh viễn khiến lỗi migration có thể bị che giấu.

`toTransitionRow` minh họa dual-write trong adapter. Trong JDBC thực tế, SQL update cần ghi cả hai cột; mapper không tự đảm bảo transaction. Tên phương thức `toTransitionRow` cũng nhắc rằng đây là **logic tạm thời**, cần có điều kiện loại bỏ sau rollout.

### 5.4. JDBC adapter dùng cột rõ ràng, không dựa vào SELECT *

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

```java
// example/adapter/persistence/JdbcOrderReader.java
package example.adapter.persistence;

import example.application.OrderReader;
import example.domain.Order;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderReader implements OrderReader {
    private final DataSource source;
    private final OrderMapper mapper;

    public JdbcOrderReader(DataSource source, OrderMapper mapper) {
        this.source = source;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(String id) {
        String sql = """
                SELECT id, customer_name, recipient_name
                FROM orders
                WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) return Optional.empty();
                OrderRow row = new OrderRow(
                        rows.getString("id"),
                        rows.getString("customer_name"),
                        rows.getString("recipient_name"));
                return Optional.of(mapper.toDomain(row));
            }
        } catch (SQLException ex) {
            throw new PersistenceFailure("Không đọc được đơn hàng", ex);
        }
    }

    public static final class PersistenceFailure extends RuntimeException {
        public PersistenceFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Ví dụ này minh họa reader trong giai đoạn có cả hai cột. Phiên bản cũ có thể dùng câu SQL chỉ chọn `customer_name`; phiên bản sau contract chỉ chọn `recipient_name`. **Liệt kê cột tường minh** giúp phát hiện thay đổi schema và tránh phụ thuộc thứ tự/các cột mới ngoài ý muốn.

`OrderReader` là output port do application sở hữu; `JdbcOrderReader` hiện thực port đó. Adapter trả `Order`, không trả `ResultSet` hay `OrderRow` qua boundary.

## 6. Xây dựng migration script an toàn

Migration script là một phần của **quản lý schema**, không phải nơi chứa chính sách nghiệp vụ mới. Một bộ migration thường được đánh số hoặc định danh version, chạy theo thứ tự và ghi nhận version đã áp dụng.

Ví dụ một chuỗi migration:

```text
V001  Add recipient_name nullable
V002  Backfill recipient_name from customer_name
V003  Add/check constraints after data validation
V004  Drop customer_name (contract, later release)
```

Không nhất thiết mọi dự án phải tách thành đúng bốn file; điều quan trọng là thứ tự, tính idempotent/khả năng resume của backfill và điều kiện tương thích trước khi contract.

### 6.1. Version migration khác version ứng dụng

| Version | Mô tả | Ai quản lý |
| --- | --- | --- |
| **Schema migration version** | Những thay đổi DDL/data migration đã chạy trên database | Migration tool/DB deployment |
| **Application release version** | Phiên bản binary/container đang chạy | CI/CD và deployment platform |
| **Domain policy version** | Phiên bản quy tắc nghiệp vụ có hiệu lực, nếu cần lưu lịch sử | Domain/application và quy trình nghiệp vụ |
| **API contract version** | Hợp đồng wire với consumer bên ngoài | API owner |

Không nên suy ra ứng dụng phiên bản nào đang chạy chỉ từ migration version. Một schema có thể được mở rộng trước khi ứng dụng mới được triển khai; nhiều phiên bản ứng dụng có thể cùng chạy trên một schema trong rolling update.

### 6.2. Migration đã áp dụng nên được coi là lịch sử bất biến

Nhiều công cụ migration ghi checksum hoặc version đã chạy. Khi một migration đã được áp dụng ở môi trường dùng chung/production, **không nên sửa nội dung cũ để tạo trạng thái lịch sử khác nhau**. Nếu phát hiện lỗi, tạo migration sửa tiếp theo, trừ khi quy trình dự án quy định rõ cách xử lý chưa phát hành.

Lợi ích:

- Mọi môi trường có thể tái dựng cùng chuỗi thay đổi.
- CI/staging/production không âm thầm chạy nội dung khác nhau dưới cùng version.
- Dễ kiểm tra lịch sử và tìm nguyên nhân dữ liệu bị thay đổi.

### 6.3. Default và nullability phải phản ánh dữ liệu thật

Thêm cột `currency_code` với default `VND` chỉ đúng nếu **mọi bản ghi cũ thực sự được xác định là VNĐ**. Nếu có ngoại tệ hoặc chưa biết đơn vị, default làm dữ liệu sai mà không báo lỗi.

Một cách triển khai có kiểm soát:

1. Thêm cột nullable.
2. Triển khai writer cung cấp currency rõ ràng.
3. Backfill theo nguồn có thể xác minh.
4. Kiểm tra không còn null/giá trị không hợp lệ.
5. Thêm constraint `NOT NULL` hoặc check constraint phù hợp.

Một số database có thể tối ưu DDL thêm cột có default, nhưng lock và chi phí phụ thuộc phiên bản engine, kích thước bảng và loại default. **Không giả định DDL luôn tức thời hoặc không khóa bảng**; kiểm tra tài liệu và thử với quy mô dữ liệu gần production.

## 7. Backfill dữ liệu: kiểm soát chất lượng, không chỉ chạy UPDATE

Backfill là công việc chuyển đổi các bản ghi đã tồn tại sang biểu diễn mới. Với bảng lớn, nó có thể kéo dài nhiều giờ hoặc nhiều ngày và cạnh tranh tài nguyên với traffic thật.

### 7.1. Lập quy tắc chuyển đổi trước khi chạy

Với `customer_name` sang `recipient_name`, phải trả lời:

- Nguồn có thể null/rỗng không?
- Có giới hạn độ dài khác nhau không?
- Có cần trim hoặc chuẩn hóa Unicode không?
- Dữ liệu cũ có thực sự mang nghĩa “người nhận” không?
- Bản ghi không chuyển đổi được sẽ được cách ly, báo lỗi hay xử lý thủ công?
- Giá trị mới được nhập trong lúc backfill có thể bị ghi đè không?

Không nên dùng một phép biến đổi như `COALESCE(recipient_name, customer_name)` mà chưa hiểu ý nghĩa từng trường.

### 7.2. Backfill có thể chạy lại

Một batch update nên có điều kiện rõ để không ghi đè dữ liệu đã được cập nhật:

```sql
UPDATE orders
SET recipient_name = customer_name
WHERE recipient_name IS NULL
  AND customer_name IS NOT NULL
  AND id > :last_id
  AND id <= :batch_end;
```

Sau mỗi batch, lưu checkpoint `last_id` và số lượng xử lý. Nếu job dừng, tiếp tục từ checkpoint hoặc chạy lại với điều kiện idempotent. Cách phân trang theo khóa, cú pháp batch và isolation level cần điều chỉnh theo database engine; không dùng offset lớn một cách máy móc trên bảng biến động.

### 7.3. Đo lường chất lượng sau backfill

Ví dụ truy vấn kiểm tra:

```sql
-- Số bản ghi còn thiếu giá trị mới.
SELECT COUNT(*)
FROM orders
WHERE recipient_name IS NULL;

-- Số bản ghi hai cột không khớp trong giai đoạn dual-write.
SELECT COUNT(*)
FROM orders
WHERE recipient_name IS DISTINCT FROM customer_name;
```

`IS DISTINCT FROM` có trong một số database (ví dụ PostgreSQL); engine khác có thể cần biểu thức tương đương xử lý NULL. **Đừng sao chép nguyên cú pháp qua mọi hệ quản trị.**

Kiểm tra tổng số lượng, tỷ lệ null, độ dài vượt giới hạn, giá trị trùng bất thường và mẫu bản ghi đại diện. Với dữ liệu nhạy cảm, báo cáo nên dùng số lượng/ID kỹ thuật hoặc dữ liệu đã che, tránh xuất toàn bộ tên người nhận vào log.

### 7.4. Không backfill vô hạn trong transaction duy nhất

Một transaction quá lớn có thể giữ lock, tăng transaction log/WAL, gây replication lag và làm rollback tốn kém. Hãy chọn batch size, thời gian nghỉ, giới hạn tải, checkpoint và khả năng dừng/resume theo quan sát thực tế.

Nếu bảng có ghi đồng thời, cần đảm bảo backfill không ghi đè giá trị mới hơn. Có thể dùng:

- Điều kiện chỉ cập nhật bản ghi chưa có giá trị mới.
- Version/updated_at để chỉ backfill khi nguồn không đổi.
- Khóa theo batch hoặc transaction phù hợp.
- Dual-write và thứ tự rollout như mục expand–contract.

Không có một batch size hoặc isolation level đúng cho mọi database.

## 8. Kiểm soát thay đổi kiểu dữ liệu và ý nghĩa

Đổi tên cột là trường hợp tương đối đơn giản. Những thay đổi sau có thể cần chuyển đổi phức tạp hơn.

### 8.1. Từ một cột tiền sang amount + currency

Schema cũ:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    total_vnd BIGINT NOT NULL
);
```

Schema mới:

```sql
CREATE TABLE orders (
    id VARCHAR(40) PRIMARY KEY,
    amount_minor BIGINT,
    currency_code CHAR(3)
);
```

Không thể chỉ đổi tên `total_vnd` thành `amount_minor` nếu dữ liệu có thể chứa nhiều tiền tệ hoặc đơn vị nhỏ nhất khác nhau. Cần xác định:

- Cột cũ có chắc chắn là VNĐ nguyên không?
- Đơn vị của từng currency là gì?
- Có cần làm tròn hoặc chuyển đổi số thập phân không?
- Dữ liệu lịch sử cần giữ nguyên chính xác đến mức nào?
- Giá trị nào không thể chuyển và ai phê duyệt xử lý?

Adapter có thể ánh xạ sang domain `Money`:

```java
public record Money(long minorUnits, String currencyCode) {
    public Money {
        if (currencyCode == null
                || !currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Mã tiền tệ không hợp lệ");
        }
    }
}
```

Ví dụ này chỉ kiểm tra cú pháp ba chữ cái, **chưa chứng minh mã tiền tồn tại hoặc đơn vị nhỏ nhất đúng**. Domain Money đầy đủ cần quy tắc currency và precision được định nghĩa. Adapter chịu trách nhiệm mapping từ hai cột; use case tiếp tục dùng Money mà không biết schema lưu thành một hay hai cột.

### 8.2. Thay enum/status

Một adapter cũ có thể dùng:

```java
Order.Status status = Order.Status.valueOf(row.status());
```

Nếu database xuất hiện `REFUNDED` mà enum cũ chưa có, `valueOf` ném exception. Không nên tự động map status không biết thành `DRAFT` hoặc `CONFIRMED` vì có thể tạo quyết định sai.

Các cách xử lý cần lựa chọn theo nghiệp vụ:

- Triển khai reader hiểu trạng thái mới trước khi writer bắt đầu ghi trạng thái đó.
- Giữ mã trạng thái thành một VO/code và xử lý trạng thái chưa hỗ trợ tường minh nếu use case có thể chịu được.
- Định nghĩa fallback an toàn, được nghiệp vụ chấp thuận, thay vì đoán.
- Tách rollout enum mới khỏi migration phá vỡ tương thích.

**Reader-before-writer** là nguyên tắc hữu ích: mọi consumer phải hiểu biểu diễn mới trước khi producer bắt đầu tạo dữ liệu đó.

### 8.3. Thay timestamp/timezone

Đổi cột từ `timestamp without time zone` sang `timestamp with time zone` không đơn thuần là thay kiểu. Cần biết dữ liệu cũ biểu diễn:

- Một thời điểm UTC nhưng không ghi rõ zone?
- Giờ địa phương của cửa hàng?
- Một lịch hẹn theo giờ đồng hồ mà chưa xác định instant?

Nếu không biết timezone nguồn, không thể chuyển chính xác mọi bản ghi bằng cách gắn `Z`. Cần xác định quy tắc theo nguồn, giữ dữ liệu gốc nếu cần và kiểm tra các trường hợp DST mơ hồ/không tồn tại.

## 9. Rollback và khôi phục: không phải migration nào cũng đảo ngược được

Một migration thêm cột có thể rollback DDL dễ dàng nếu chưa có dữ liệu mới cần giữ. Nhưng khi đã ghi dữ liệu vào cột mới và xóa cột cũ, thao tác ngược có thể mất thông tin hoặc không thể khôi phục.

### 9.1. Rollback ứng dụng khác rollback schema

| Hành động | Ý nghĩa | Câu hỏi phải trả lời |
| --- | --- | --- |
| Rollback application | Chạy lại binary cũ | Binary cũ có đọc/ghi được schema hiện tại không? |
| Rollback migration | Đảo DDL/data change | Dữ liệu mới có thể chuyển ngược mà không mất thông tin không? |
| Forward fix | Triển khai code/migration mới để sửa lỗi | Có thể giữ dữ liệu hiện tại và sửa trạng thái theo hướng tiến không? |
| Restore backup/PITR | Khôi phục database về thời điểm trước | Mất bao nhiêu giao dịch phát sinh sau mốc backup? |

Không nên mặc định `DROP COLUMN` có thể rollback chỉ bằng `ADD COLUMN`. Cột mới có thể chứa dữ liệu không thể tái tạo từ cột cũ.

### 9.2. Giữ tương thích trong rollback window

Với ví dụ đổi tên cột:

1. Giữ cả hai cột trong giai đoạn triển khai.
2. Adapter mới đọc cột mới nhưng tiếp tục dual-write trong thời gian rollback được phép.
3. Nếu rollback về adapter cũ, cột cũ vẫn có dữ liệu đồng bộ.
4. Chỉ ngừng ghi cột cũ sau khi quyết định không rollback về phiên bản phụ thuộc nó.
5. Drop cột cũ trong migration contract riêng.

Nếu đã triển khai writer chỉ ghi cột mới, rollback về reader cũ có thể đọc dữ liệu cũ bị stale. Lúc đó cần **reconcile/backfill ngược** trước rollback, hoặc chọn forward fix. Kế hoạch rollback phải bao gồm cả **trạng thái dữ liệu**, không chỉ lệnh quay lại image/container cũ.

### 9.3. Migration destructive cần bảo vệ bổ sung

Trước khi drop cột/bảng, giảm precision, thay primary key hoặc xóa dữ liệu:

- Có backup và quy trình restore đã thử nghiệm.
- Có báo cáo số lượng và phạm vi dữ liệu bị ảnh hưởng.
- Có phê duyệt từ chủ sở hữu nghiệp vụ nếu mất/biến đổi thông tin.
- Có thời gian chờ để quan sát sau khi code mới đã ngừng sử dụng dữ liệu cũ.
- Có forward-fix/restore plan và người chịu trách nhiệm.

Đối với thay đổi không thể đảo ngược, **roll-forward** thường thực tế hơn rollback DDL. Cần công bố rõ giới hạn khôi phục và RPO/RTO theo yêu cầu hệ thống.

## 10. Thứ tự triển khai trong môi trường nhiều phiên bản

Một schema mới và một application release mới cần có ma trận tương thích:

| Ứng dụng | Schema cũ | Schema mở rộng | Schema đã contract |
| --- | --- | --- | --- |
| App cũ (đọc/ghi cột cũ) | Hoạt động | Có thể hoạt động nếu không có constraint phá vỡ | **Không tương thích** |
| App chuyển tiếp (đọc cũ, ghi cả hai) | Không dùng được nếu cột mới chưa có | Hoạt động | Không tương thích |
| App đọc mới, ghi cả hai | Không tương thích nếu cột mới chưa có | Hoạt động | Không tương thích nếu còn ghi cột cũ |
| App mới (chỉ cột mới) | Không tương thích | Hoạt động | Hoạt động |

Ma trận này giúp quyết định thứ tự:

1. **Expand schema trước** để có cột mới.
2. Deploy adapter chuyển tiếp có thể chạy với schema mở rộng.
3. Drain mọi app/worker cũ.
4. Backfill và xác minh dữ liệu.
5. Deploy adapter đọc cột mới nhưng còn dual-write.
6. Drain adapter cũ còn đọc cột cũ.
7. Hết rollback window, deploy writer mới chỉ dùng cột mới.
8. Contract schema sau khi xác minh không còn consumer cũ.

Thứ tự chính xác có thể khác nếu ứng dụng dùng feature flag, shadow reads hoặc migration tool có cơ chế riêng. **Không dùng bảng này như một script triển khai máy móc**; nó là mô hình để kiểm tra mọi cặp phiên bản và schema.

### 10.1. Nhiều service cùng dùng một database

Nếu nhiều service đọc/ghi cùng bảng, mỗi service là một consumer của schema. Trước khi contract:

- Lập danh sách tất cả writer/reader, gồm service, batch, BI job, báo cáo và công cụ admin.
- Thống nhất người sở hữu schema và quyền thay đổi.
- Xác nhận từng consumer đã chuyển sang contract mới.
- Tránh để service này sửa cột mà service khác không được thông báo.

Về dài hạn, **database-per-service hoặc ranh giới dữ liệu theo bounded context** thường giúp giảm coupling. Nếu chia sẻ database là yêu cầu hiện hữu, phải quản lý schema như một hợp đồng tích hợp, không coi nó là chi tiết riêng của một service.

## 11. Kiểm thử tính tương thích của adapter và migration

Một unit test mapper không chứng minh migration chạy đúng trên database thật. Cần nhiều lớp kiểm thử với mục tiêu khác nhau.

### 11.1. Unit test mapper

```java
// example/adapter/persistence/OrderMapperTest.java — JUnit 5
package example.adapter.persistence;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderMapperTest {
    private final OrderMapper mapper = new OrderMapper();

    @Test
    void prefersNewColumnWhenBothArePresent() {
        var row = new OrderRow("O-1", "Tên cũ", "Người nhận mới");

        var order = mapper.toDomain(row);

        assertEquals("Người nhận mới", order.recipientName().value());
    }

    @Test
    void fallsBackToOldColumnDuringTransition() {
        var row = new OrderRow("O-2", "Tên cũ", null);

        var order = mapper.toDomain(row);

        assertEquals("Tên cũ", order.recipientName().value());
    }

    @Test
    void rejectsRowsWithoutAnyName() {
        var row = new OrderRow("O-3", null, null);

        assertThrows(OrderMapper.InvalidStoredOrder.class,
                () -> mapper.toDomain(row));
    }

    @Test
    void writesBothColumnsDuringTransition() {
        var order = new example.domain.Order(
                "O-4", new example.domain.RecipientName("Người nhận"));

        var row = mapper.toTransitionRow(order);

        assertEquals("Người nhận", row.customerName());
        assertEquals("Người nhận", row.recipientName());
    }
}
```

Các test này kiểm tra **quy tắc mapping** trong giai đoạn chuyển tiếp. Khi contract hoàn tất, bỏ fallback và dual-write; test cũng cần được cập nhật để bảo đảm adapter mới không âm thầm tiếp tục phụ thuộc cột cũ.

### 11.2. Integration test repository trên database thật

Integration test nên chạy migration lên một database cùng engine/phiên bản tương thích production (có thể dùng container trong CI), sau đó kiểm tra:

- Đọc row cũ trước migration và row mới sau migration.
- Ghi dữ liệu qua adapter và xác nhận cả hai cột được đồng bộ trong giai đoạn dual-write.
- Transaction rollback nếu một phần ghi thất bại.
- Unique/check/foreign-key constraints hoạt động đúng.
- Dữ liệu NULL, chuỗi quá dài và status không biết được xử lý theo hợp đồng.
- Câu SQL dùng cột tường minh, không phụ thuộc thứ tự cột.

Database giả lập in-memory có thể hữu ích cho test nhanh nhưng không bảo đảm cú pháp, lock, constraint hoặc DDL giống engine production. Với migration quan trọng, **test trên đúng engine** có giá trị cao hơn.

### 11.3. Migration test từ phiên bản schema trước

Một migration test nên:

1. Tạo schema ở version trước migration.
2. Nạp fixture đại diện dữ liệu thật: đủ, thiếu, null, ký tự đặc biệt, bản ghi biên và dữ liệu không hợp lệ.
3. Chạy migration theo đúng công cụ triển khai.
4. Xác nhận cấu trúc mới, dữ liệu đã chuyển và constraint.
5. Chạy adapter mới đọc/ghi dữ liệu.
6. Kiểm tra script backfill có thể resume/chạy lại theo thiết kế.

Đừng chỉ test migration trên database rỗng; nhiều lỗi chỉ xuất hiện khi dữ liệu lịch sử có giá trị bất thường.

### 11.4. Compatibility test theo ma trận phiên bản

Nếu rolling deployment hỗ trợ hai phiên bản, cần kiểm tra các cặp thực sự có thể cùng tồn tại:

- App cũ với schema expand.
- App chuyển tiếp với schema expand.
- App mới với schema expand.
- App mới sau khi contract.
- Kịch bản rollback trong rollback window.

Không phải mọi cặp đều cần được hỗ trợ. Nhưng cặp nào **có thể xuất hiện trong quá trình rollout** phải được kiểm tra hoặc có điều kiện triển khai ngăn nó xảy ra.

### 11.5. Kiểm tra hiệu năng và vận hành

Migration test không chỉ kiểm tra kết quả cuối. Với bảng lớn cần theo dõi:

- Thời gian chạy DDL và thời gian giữ lock.
- Batch duration, số row/s và checkpoint.
- Replication lag, WAL/transaction log và dung lượng tạm.
- CPU/IO, connection pool và ảnh hưởng latency của request.
- Số bản ghi chưa backfill hoặc dual-write không khớp.
- Tỷ lệ lỗi mapping/constraint sau rollout.

Các ngưỡng cảnh báo phụ thuộc tải và SLO. Không đặt một con số chung rồi áp dụng cho mọi hệ thống.

## 12. Observability và quy trình vận hành migration

Một migration an toàn cần quan sát được tiến độ và khả năng dừng.

### 12.1. Ghi nhận những gì?

- Migration version đã áp dụng và checksum theo công cụ.
- App version/adapter mode đang chạy trên từng instance.
- Backfill checkpoint, tổng số bản ghi đã xử lý, còn lại và số lỗi.
- Số lần fallback từ cột mới về cột cũ.
- Số bản ghi hai cột không khớp trong giai đoạn dual-write.
- Lỗi constraint, timeout, lock wait và độ trễ truy vấn.

Metric fallback tăng sau khi switch read có thể báo hiệu backfill thiếu hoặc writer không tương thích còn tồn tại. Không nên chỉ log một dòng “migration success” rồi bỏ theo dõi.

### 12.2. Dừng hoặc tiếp tục migration

Một job backfill nên có:

- Checkpoint bền vững.
- Batch nhỏ, transaction ngắn.
- Giới hạn tốc độ hoặc khoảng nghỉ.
- Khả năng pause/resume.
- Báo cáo bản ghi lỗi và cách xử lý thủ công.

Nếu số liệu cho thấy dữ liệu đích không khớp, dừng switch-read/contract, điều tra nguồn sai và chạy reconciliation. **Không xóa cột cũ để che đi dữ liệu lệch**.

### 12.3. Bảo mật dữ liệu trong log và fixture

Tên người nhận có thể là dữ liệu cá nhân. Fixture production-like cần được ẩn danh hoặc tổng hợp; log nên ghi ID kỹ thuật, số lượng và mã lỗi thay vì toàn bộ dữ liệu cá nhân. Migration report cũng phải tuân thủ quyền truy cập và retention của hệ thống.

## 13. Những anti-pattern thường gặp

### 13.1. Rename/drop ngay trong cùng một lần deploy

```sql
ALTER TABLE orders RENAME COLUMN customer_name TO recipient_name;
```

Đây có thể hợp lệ trong maintenance window khi đã dừng toàn bộ consumer cũ, nhưng không phải cách an toàn mặc định cho rolling deployment. Nếu chưa chứng minh không còn code dùng cột cũ, migration sẽ làm instance cũ thất bại.

### 13.2. Dùng `SELECT *` trong adapter

```sql
SELECT * FROM orders WHERE id = ?;
```

Adapter phụ thuộc cấu trúc và có thể bị ảnh hưởng khi thêm cột, thay thứ tự hoặc ORM mapping thay đổi. Dùng danh sách cột tường minh, projection có chủ đích và test schema.

### 13.3. Đưa tên cột/ORM annotation vào domain

```java
// Chống ví dụ: domain biết schema và framework.
@Entity
class Order {
    @Column(name = "recipient_name")
    private String recipientName;
}
```

Có thể chọn dùng chung persistence/domain class trong một hệ thống nhỏ, nhưng đó là đánh đổi coupling cần được nhận thức. Nếu mục tiêu là tách domain độc lập framework, đặt ORM entity/annotation trong adapter và mapping sang domain.

### 13.4. Backfill bằng một lệnh lớn không quan sát

Một câu `UPDATE` hàng triệu bản ghi có thể giữ lock, tạo transaction log lớn, ảnh hưởng replication và không dễ resume. Dùng batch, checkpoint, idempotency và đo lường; thử trên dữ liệu có quy mô gần production.

### 13.5. Dùng default để che dữ liệu không biết

`COALESCE(currency_code, 'VND')` hoặc map mọi status lạ thành `PENDING` có thể làm dữ liệu sai trở thành hợp lệ về mặt kỹ thuật. Phải xác định ý nghĩa dữ liệu cũ; giá trị chưa biết cần được báo cáo/cách ly hoặc xử lý theo quy tắc được phê duyệt.

### 13.6. Xóa cột cũ ngay sau khi code mới hoạt động

Một instance cũ, job định kỳ, báo cáo BI hoặc quy trình rollback có thể vẫn cần cột đó. Contract chỉ sau khi có bằng chứng về tất cả consumer, rollback window và khả năng khôi phục.

### 13.7. Cho rằng rollback code là rollback dữ liệu

Binary cũ có thể khởi động được nhưng đọc dữ liệu cũ đã stale. Phải duy trì dual-write hoặc có kế hoạch backfill ngược/reconcile trước khi rollback.

### 13.8. Dùng migration để sửa chính sách nghiệp vụ mà không tách bước

Nếu thay đổi cách tính phí vận chuyển hoặc cách diễn giải trạng thái, đó là thay đổi chính sách. Migration có thể cần chuyển dữ liệu, nhưng không nên âm thầm áp quy tắc mới vào lịch sử nếu chưa có quyết định nghiệp vụ. Cần phân biệt **schema migration**, **data migration** và **domain policy change**.

## 14. Quy trình thực hành cho một thay đổi schema

Khi cần thay một bảng/cột đang được sử dụng:

1. **Xác định lý do và ngữ nghĩa thay đổi.** Là đổi tên, đổi đơn vị, thêm thông tin hay thay đổi quy tắc? Xác định nguồn dữ liệu và chủ sở hữu nghiệp vụ.
2. **Liệt kê mọi reader/writer.** App, worker, batch, báo cáo, script, service khác và phiên bản đang triển khai.
3. **Xác định ma trận tương thích.** Cặp application/schema nào có thể cùng tồn tại trong rolling deployment và rollback.
4. **Thiết kế schema expand.** Thêm cấu trúc mới có thể tồn tại song song; chưa drop hoặc áp constraint phá vỡ.
5. **Thiết kế adapter tương thích.** Quyết định đọc cột nào, dual-write ra sao, mapping/fallback có giới hạn và lỗi thế nào.
6. **Triển khai theo thứ tự an toàn.** Reader/adapter tương thích trước, drain writer cũ, backfill, switch-read, hết rollback window rồi contract.
7. **Kiểm thử trên dữ liệu đại diện và engine thật.** Migration, mapper, repository, constraint, transaction, hiệu năng và cặp phiên bản.
8. **Quan sát và xác minh.** Backfill hoàn tất, không còn mismatch/fallback ngoài dự kiến, không còn consumer cũ.
9. **Chuẩn bị khôi phục.** Backup/restore, forward-fix, backfill ngược nếu cần, điều kiện dừng và người chịu trách nhiệm.
10. **Loại bỏ code/schema chuyển tiếp.** Xóa fallback, dual-write và cột cũ trong release/migration riêng; thêm test ngăn dependency cũ quay lại.

## 15. Bài tập tự đánh giá

### Bài tập A — Đổi tên cột trong rolling deployment

Một ứng dụng có ba instance đang chạy phiên bản đọc/ghi `customer_name`. Phiên bản mới cần `recipient_name`.

**Yêu cầu:** Viết thứ tự migration/deployment để không làm hỏng instance cũ. Giải thích vì sao phải tiếp tục đọc cột cũ trong giai đoạn có writer cũ và khi nào mới switch-read.

*Gợi ý:* Expand cột mới nullable; deploy adapter dual-write nhưng đọc cũ; drain writer cũ; backfill và xác minh; switch-read sang cột mới nhưng giữ dual-write; drain reader cũ; hết rollback window mới contract.

### Bài tập B — Dữ liệu lịch sử có null và giá trị sai

Backfill phát hiện 3% bản ghi `customer_name` null/rỗng và một số tên dài hơn giới hạn mới.

**Yêu cầu:** Xác định cách báo cáo, xử lý và điều kiện cho phép thêm `NOT NULL`. Vì sao không nên tự động gán `"Khách hàng"` cho tất cả bản ghi?

*Gợi ý:* Cần quy tắc nghiệp vụ về nguồn thay thế, cách ly hoặc sửa thủ công; xác minh không còn giá trị thiếu và writer mới luôn cung cấp dữ liệu trước khi thêm constraint.

### Bài tập C — Đổi đơn vị tiền

Schema cũ lưu `total_vnd BIGINT`. Schema mới muốn lưu `amount_minor` và `currency_code` để hỗ trợ ngoại tệ.

**Yêu cầu:** Liệt kê thông tin phải biết trước khi backfill, thiết kế domain `Money` và adapter mapping. Phân tích trường hợp dữ liệu cũ không xác định tiền tệ.

*Gợi ý:* Xác nhận đơn vị của từng bản ghi, độ chính xác/rounding, dữ liệu lịch sử và nguồn currency; không mặc định mọi bản ghi là VND nếu chưa có bằng chứng.

### Bài tập D — Adapter cũ gặp status mới

Database bắt đầu lưu `REFUNDED` nhưng một adapter cũ dùng `Order.Status.valueOf` chỉ có `DRAFT` và `CONFIRMED`.

**Yêu cầu:** Đề xuất thứ tự triển khai reader/writer, cách xử lý trạng thái không biết và các test cần thiết.

*Gợi ý:* Reader hiểu trạng thái mới trước khi writer tạo nó; không map status lạ về một trạng thái có thể gây hành vi sai; kiểm thử adapter cũ/mới theo ma trận tương thích.

### Bài tập E — Rollback sau khi ngừng dual-write

Phiên bản mới chỉ ghi `recipient_name`, sau đó phát hiện lỗi và cần rollback về ứng dụng cũ chỉ đọc `customer_name`.

**Yêu cầu:** Giải thích vì sao rollback binary có thể làm mất dữ liệu mới và đề xuất các bước reconcile trước khi quay lại.

*Gợi ý:* Kiểm tra cột cũ stale, backfill ngược theo nguồn có thẩm quyền, đối chiếu mismatch, xác minh transaction và chỉ sau đó cho adapter cũ đọc. Nếu chuyển đổi ngược không an toàn, chọn forward-fix.

## 16. Ghi nhớ

**Schema database là hợp đồng của persistence adapter và storage, không phải mô hình domain.** Khi thay đổi schema, hãy xác định ngữ nghĩa dữ liệu, mọi reader/writer, khả năng tương thích giữa phiên bản ứng dụng và schema, rồi triển khai theo các giai đoạn expand, migrate/backfill, switch và contract.

Adapter mapping giúp che tên cột, kiểu lưu trữ và ORM khỏi domain/use case. Migration an toàn cần có kiểm tra dữ liệu, transaction và concurrency phù hợp, observability, kế hoạch rollback theo trạng thái dữ liệu và test trên database thật. **Chỉ loại bỏ schema cũ khi không còn consumer hoặc đường rollback phụ thuộc nó**; khi đó thay đổi storage có thể được thực hiện mà không buộc các chính sách nghiệp vụ không liên quan phải thay đổi.
