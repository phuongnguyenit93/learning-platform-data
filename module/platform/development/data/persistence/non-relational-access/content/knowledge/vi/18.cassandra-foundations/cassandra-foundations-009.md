# Lightweight transaction cho điều kiện so sánh rồi ghi

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — khảo sát cách ứng dụng Java truy cập các mô hình lưu trữ NoSQL dạng document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra và Neo4j; thực hành chọn driver, thiết kế đọc/ghi, đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Cassandra căn bản. Bài này giải thích **Lightweight Transaction (LWT)** của Cassandra: dùng `IF` để kiểm tra điều kiện và ghi một cách có điều phối, xử lý tranh chấp giữa các request, và hiểu phạm vi thực tế của bảo đảm so sánh-rồi-ghi.

Giả sử tồn kho sản phẩm `sku-42` còn `1`. Hai Java instances cùng đọc `available = 1`, sau đó mỗi instance tự ghi `available = 0` và tạo đơn hàng riêng. Nếu cả hai đều trả thành công, hệ thống đã bán **hai món hàng trong khi chỉ còn một**. Đọc rồi `UPDATE` thông thường không đủ an toàn: từ thời điểm đọc đến khi ghi, trạng thái có thể đã thay đổi.

Cassandra cung cấp **conditional writes** như `INSERT ... IF NOT EXISTS`, `UPDATE ... IF version = ?`, `UPDATE ... IF EXISTS` và `DELETE ... IF condition`. Khi có điều kiện, Cassandra sử dụng cơ chế **Paxos/LWT** trong phạm vi dữ liệu hỗ trợ để nhiều request cạnh tranh không cùng vượt qua một phép so sánh trên trạng thái cũ. Đổi lại là số vòng phối hợp giữa replica lớn hơn, latency cao hơn và yêu cầu thiết kế rất rõ ràng về **partition, serial consistency, retry và kết quả chưa xác định sau timeout**.

**Điều không được suy ra:** Gắn `IF` vào một CQL statement **không** biến Cassandra thành một transaction SQL tổng quát trên nhiều partition hay nhiều hệ thống. LWT bảo vệ **điều kiện cụ thể trong phạm vi điều phối của nó**, không tự bảo vệ toàn bộ workflow tạo đơn, gửi email, chuyển tiền và cập nhật Redis/MongoDB/Neo4j.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tại sao kiểu `SELECT → kiểm tra trong Java → UPDATE` có race condition và khi nào cần compare-and-set (CAS).
2. Phân biệt **ghi thông thường có consistency level** với **LWT có pha đồng thuận điều kiện**.
3. Sử dụng đúng `IF NOT EXISTS`, `IF EXISTS`, `IF version = ?` và hiểu giá trị `[applied]` do Cassandra trả.
4. Phân biệt `LOCAL_QUORUM`/`QUORUM` với `LOCAL_SERIAL`/`SERIAL`; biết đây là **hai mục đích consistency khác nhau**.
5. Viết Java với Apache Cassandra Java Driver 4: prepared statement, binding, serial consistency, xử lý `[applied]=false`, timeout và retry có giới hạn.
6. Thiết kế version/CAS, business operation ID và idempotency cho trường hợp response bị mất **sau khi điều kiện đã được áp dụng**.
7. Xác định giới hạn partition, counter, TTL, batch, nhiều datacenter, contention và các thao tác không nên dùng LWT.
8. Thiết kế test hai writers đồng thời, stale version, retry sau commit, conditional insert, thiếu quorum và đo p95/p99 của LWT.

## 2. Tại sao read–modify–write thông thường có thể sai?

Xét bảng Cassandra:

```sql
CREATE TABLE inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint,
    updated_at timestamp
);
```

Trạng thái ban đầu:

```text
sku = sku-42
available = 1
version = 7
```

Nếu Java làm:

```text
A: SELECT available, version WHERE sku='sku-42' -> (1,7)
B: SELECT available, version WHERE sku='sku-42' -> (1,7)
A: available > 0 -> UPDATE available=0, version=8
B: available > 0 -> UPDATE available=0, version=8
A: Trả "đã giữ 1 sản phẩm"
B: Trả "đã giữ 1 sản phẩm"
```

Cuối cùng, document/row có thể cho thấy `available=0`, nhưng **hai yêu cầu đã được xác nhận thành công**. Đây không chỉ là vấn đề giá trị cuối cùng; bất biến “chỉ có một người được giữ món hàng cuối” đã bị phá vỡ.

Tăng `ConsistencyLevel` của riêng các lệnh đọc/ghi thông thường không biến chuỗi **hai lệnh** thành một giao dịch so sánh rồi ghi. Cần đưa điều kiện cạnh tranh **vào chính thao tác được Cassandra điều phối**.

### 2.1. Compare-and-set (CAS) diễn đạt gì?

Một phép CAS với version có thể hiểu:

```text
IF current.version == expectedVersion
THEN
    set available = newAvailable
    set version = expectedVersion + 1
    report applied=true
ELSE
    keep state unchanged
    report applied=false
```

Phần quyết định này phải xảy ra theo giao thức trên server/replicas, **không** được chỉ kiểm tra bằng `if` trong JVM rồi gửi unconditional update.

### 2.2. So sánh với các hệ NoSQL khác trong module

| Hệ lưu trữ | Cách thường dùng để bảo vệ cạnh tranh trên một thực thể | Phạm vi cần nhớ |
| --- | --- | --- |
| MongoDB | `updateOne` chứa điều kiện `version` và `$inc` | Atomicity trong một document; transaction nhiều document là tính năng khác |
| Redis | Lua/WATCH/CAS theo key hoặc nhiều key cùng slot phù hợp | Không tự bao trùm các store khác; durability/failover có giới hạn |
| **Cassandra** | `UPDATE ... IF version = ?`, `INSERT ... IF NOT EXISTS` | LWT/Paxos theo phạm vi partition/conditional statement |
| Neo4j | Transaction với điều kiện, constraint duy nhất và kiểm soát concurrency | Transaction graph trong database tương ứng |

Chỉ chọn LWT khi bất biến thật sự cần **điều kiện dựa trên trạng thái hiện tại**. Không phải mọi ghi Cassandra đều cần Paxos.

## 3. Cassandra ghi bình thường khác LWT ở đâu?

### 3.1. Ghi không có IF

Ví dụ:

```sql
UPDATE inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42';
```

Cassandra thực hiện mutation theo mô hình write path và write consistency level đã chọn; câu lệnh trên **không kiểm tra** trạng thái version trước khi ghi. Nếu hai clients cùng ghi, kết quả cuối còn chịu semantics timestamp/reconciliation của Cassandra, chứ không cho hai clients một “quyền độc quyền” để thay đổi từ version 7.

### 3.2. Ghi có IF

```sql
UPDATE inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

Nếu hai writers cạnh tranh với `IF version = 7` và không có writer không điều kiện phá hợp đồng, **chỉ một phép thay đổi từ version 7 sang version 8 được áp dụng thành công**. Writer còn lại nhận kết quả điều kiện không thỏa hoặc lỗi mà ứng dụng phải phân loại.

Ví dụ phản hồi CQL ở tình huống thành công:

```text
 [applied]
-----------
      True
```

Ví dụ khi điều kiện không thỏa:

```text
 [applied] | version
-----------+---------
     False |       8
```

Các cột đi kèm khi `[applied]=false` **phụ thuộc statement, phiên bản và dữ liệu hiện có**; đừng lập trình dựa trên một bảng response cố định cho mọi LWT. Trường `[applied]` mới là kết quả cơ bản: nó cho biết **điều kiện đã được áp dụng hay chưa** khi statement trả kết quả xác định.

### 3.3. LWT dùng Paxos ở mức khái niệm

```mermaid
sequenceDiagram
    participant J as Java service
    participant C as Cassandra coordinator
    participant R as Replicas / Paxos
    J->>C: UPDATE ... IF version=7
    C->>R: Phối hợp trạng thái/đề xuất
    R-->>C: Phản hồi theo serial quorum
    C->>R: Chấp thuận quyết định hợp lệ
    R-->>C: Điều kiện được quyết định
    C->>R: Áp dụng mutation theo write CL
    C-->>J: [applied]=true/false hoặc lỗi
    Note over J,R: Chỉ là mô hình khái niệm; số pha và tối ưu hóa tùy phiên bản
```

Các triển khai Paxos/LWT thường cần thêm các pha/round-trip replica so với mutation không điều kiện. Một số phiên bản có tối ưu hóa; **không mã hóa “LWT luôn đúng 4 round trips” thành SLO bất biến**. Điều quan trọng là giao thức điều phối điều kiện và đánh đổi latency/availability.

### 3.4. “Lightweight” nghĩa gì?

Tên gọi *lightweight transaction* không có nghĩa đây là lệnh “rẻ” hoặc dùng thoải mái cho toàn bộ workload. Nó phân biệt với transaction quan hệ phức tạp nhiều thao tác; trong Cassandra, conditional writes **đắt hơn ghi không điều kiện** vì cần phối hợp nhiều replica.

## 4. Chọn dữ liệu và partition phù hợp trước khi dùng IF

Trong Cassandra, **partition key** quyết định dữ liệu nằm cùng một partition logic. LWT classic/CQL CAS gắn với row/partition phù hợp điều kiện, không phải một cơ chế tổng quát để so sánh trạng thái đồng thời ở hàng chục partition độc lập.

Ví dụ đơn giản cho một SKU:

```sql
CREATE KEYSPACE commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;

CREATE TABLE commerce.inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint,
    last_operation_id uuid,
    updated_at timestamp
);
```

Đây là cấu hình **minh họa** với datacenter logic tên `dc1`; triển khai thực tế phải kiểm tra topology, RF theo datacenter, durable writes, fault domains, chính sách backup và consistency.

Một row với `PRIMARY KEY (sku)` có partition key `sku`. LWT trên row này giải quyết cạnh tranh cùng SKU. Nếu một đơn hàng chứa **hai SKU khác nhau**, chúng là **hai partition**; LWT riêng cho từng SKU không tự đảm bảo cả hai được giữ cùng nhau hoặc cả hai đều rollback.

### 4.1. Kế hoạch dữ liệu phải theo invariant

- Nếu bất biến là “một username chỉ được cấp một lần”, cần một bảng claim keyed theo **username chuẩn hóa**, không chỉ theo user ID.
- Nếu bất biến là “SKU không bán quá tồn”, record/counter nguồn sự thật và điều kiện phải đồng nhất theo key của SKU.
- Nếu bất biến là “một business request chỉ tạo một event”, dùng `request_id`/`event_id` ổn định làm key của bảng dedupe.
- Nếu invariant cần nhiều account/partition thay đổi đồng thời, **đừng giả định LWT cổ điển giải quyết được**. Có thể cần thiết kế ledger/event + reconciliation hoặc một store có transaction multi-entity phù hợp.

## 5. Conditional INSERT: IF NOT EXISTS để claim một ID

CQL `INSERT` thông thường của Cassandra có semantics kiểu upsert: nếu row đã tồn tại, các cột được nêu có thể được cập nhật. Lệnh thường:

```sql
INSERT INTO commerce.inventory_by_sku (sku, available, version)
VALUES ('sku-42', 10, 0);
```

không bảo đảm “chỉ được tạo lần đầu”. Muốn claim nếu chưa có:

```sql
INSERT INTO commerce.inventory_by_sku (sku, available, version)
VALUES ('sku-42', 10, 0)
IF NOT EXISTS;
```

- `[applied]=true`: điều kiện chưa tồn tại đã được thỏa theo LWT; insert được áp dụng.
- `[applied]=false`: record đã có theo điều kiện, **không được coi là một insert mới thành công**.
- Nếu request timeout, **không biết** điều kiện đã được áp dụng hay chưa. Phải đối soát theo key, không sinh SKU/operation ID mới tùy tiện.

### 5.1. Java Driver 4: tạo nếu chưa có

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement insert = session.prepare(
    "INSERT INTO commerce.inventory_by_sku " +
    "(sku, available, version) VALUES (?, ?, ?) IF NOT EXISTS"
);

BoundStatement statement = insert.bind("sku-42", 10L, 0L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(statement).one();
if (row == null) {
    throw new IllegalStateException("Missing LWT result");
}

boolean applied = row.getBoolean("[applied]");
if (applied) {
    // Đã tạo mới row theo điều kiện.
} else {
    // Đã tồn tại: kiểm tra dữ liệu hiện có, quyền và payload.
}
```

`session` là `CqlSession` được tạo và tái sử dụng; URI/credential/TLS/local datacenter cần cấu hình riêng. Phương thức `setSerialConsistencyLevel` trong Driver 4 áp dụng **serial consistency của pha LWT**, không thay cho `setConsistencyLevel` ở pha commit/ghi. Không dùng `[applied]=false` làm tín hiệu duy nhất rằng payload hiện tại giống payload request.

### 5.2. Unique business key cần schema riêng

Nếu bảng chính có `PRIMARY KEY(user_id)` mà bạn cần bảo đảm email unique toàn hệ, `INSERT ... IF NOT EXISTS` theo `user_id` **không** kiểm tra email đã thuộc user khác. Cần thiết kế bảng claim keyed theo email chuẩn hóa và xử lý vấn đề đồng bộ giữa claim row và user row; hai partition không commit chung chỉ vì cả hai đều có LWT.

Đừng tạo một bảng toàn bộ hệ thống có partition key cố định `"all-users"` để buộc mọi claim qua một điểm nóng. Unique claim và phân bố partition cần được phân tích cùng throughput, latency và recovery.

## 6. Conditional UPDATE: IF version = ? để chống lost update

Đây là mẫu **optimistic concurrency control** phổ biến. Java đọc row có `version=7`, tính trạng thái mới rồi yêu cầu Cassandra chỉ ghi nếu version vẫn là 7.

```sql
UPDATE commerce.inventory_by_sku
SET available = 4, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

Khi đồng thời hai instances chạy câu tương đương từ version 7, một lần có thể `applied=true`, lần còn lại `applied=false`. Client thua phải **đọc lại**, kiểm tra business rule mới và quyết định có retry như một ý định mới hay trả xung đột.

### 6.1. Java: đọc, tính rồi CAS với điều kiện trên server

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement select = session.prepare(
    "SELECT available, version " +
    "FROM commerce.inventory_by_sku WHERE sku = ?"
);

PreparedStatement conditional = session.prepare(
    "UPDATE commerce.inventory_by_sku " +
    "SET available = ?, version = ? " +
    "WHERE sku = ? IF version = ?"
);

String sku = "sku-42";
long quantity = 2L; // Validate > 0 theo nghiệp vụ.

Row current = session.execute(
    select.bind(sku)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
).one();

if (current == null) {
    throw new IllegalStateException("SKU not found");
}

long available = current.getLong("available");
long expectedVersion = current.getLong("version");

if (quantity <= 0 || available < quantity) {
    throw new IllegalArgumentException("Insufficient stock");
}

long nextAvailable = Math.subtractExact(available, quantity);
long nextVersion = Math.addExact(expectedVersion, 1L);

BoundStatement cas = conditional.bind(
        nextAvailable, nextVersion, sku, expectedVersion
    )
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row result = session.execute(cas).one();
if (result == null) {
    throw new IllegalStateException("Missing conditional result");
}
if (!result.getBoolean("[applied]")) {
    throw new StockVersionConflictException(sku);
}
```

`StockVersionConflictException` là class nghiệp vụ minh họa; đoạn code giả định bảng đã khởi tạo `available` và `version` bằng các giá trị hợp lệ, không null. Trong production, đặt logic trong repository/service với exception mapping và quản lý deadline phù hợp.

**Tại sao đọc ngoài LWT vẫn chấp nhận được?** Lệnh SELECT có thể thấy trạng thái đã cũ, nhưng **điều kiện `IF version = ?` nằm trong Cassandra** mới bảo vệ không ghi trên version cũ. Nếu SELECT không nhìn thấy bản ghi mới nhất, CAS thất bại và ứng dụng phải đọc/đối soát lại; không bao giờ bỏ điều kiện vì muốn giảm conflict.

**Giới hạn:** CAS trên inventory row chỉ ngăn hai writes tranh nhau từ một version cụ thể. Nó **không** tự xác nhận việc tạo order hoặc gửi event ở các partition/store khác, và chưa giải quyết retry sau mất ACK nếu client không có operation identity.

### 6.2. Tất cả writers phải tuân thủ protocol

Nếu một service dùng LWT version, còn service khác gọi unconditional:

```sql
UPDATE commerce.inventory_by_sku
SET available = 999
WHERE sku = 'sku-42';
```

thì invariant có thể bị phá dù những writer còn lại đều dùng `IF version = ?`. **Không trộn LWT và non-LWT writes trên cùng dữ liệu cần CAS một cách tùy tiện.** Quy định ownership rõ ràng, kiểm soát quyền ghi và kiểm thử mọi đường mutation; LWT không thể “khóa” một writer bỏ qua giao thức.

## 7. IF EXISTS và IF điều kiện nghiệp vụ

### 7.1. UPDATE IF EXISTS

```sql
UPDATE commerce.inventory_by_sku
SET updated_at = toTimestamp(now())
WHERE sku = 'sku-42'
IF EXISTS;
```

Câu lệnh chỉ cập nhật nếu row thỏa điều kiện tồn tại, tránh default upsert của một `UPDATE` không điều kiện. Nhưng `IF EXISTS` **không kiểm tra version**, vì vậy không bảo vệ khỏi một update đồng thời trên cùng row nếu nghiệp vụ cần CAS dựa trên trạng thái cụ thể.

`toTimestamp(now())` được viết theo cú pháp CQL phổ biến nhưng việc chọn thời điểm từ node xử lý vẫn là timestamp kỹ thuật, không phải business event time hay commit timestamp toàn cục. Với metadata cần đồng bộ nghĩa, ứng dụng có thể truyền `timestamp` rõ ràng hoặc chọn chính sách server time đã kiểm chứng.

### 7.2. UPDATE IF state = ?

Ví dụ một đơn hàng được phép chuyển `PENDING → CONFIRMED` đúng một lần:

```sql
CREATE TABLE commerce.order_state_by_id (
    order_id text PRIMARY KEY,
    state text,
    version bigint
);

UPDATE commerce.order_state_by_id
SET state = 'CONFIRMED', version = 8
WHERE order_id = 'ord-104'
IF state = 'PENDING';
```

Điều kiện phải tương ứng với **state machine** của nghiệp vụ. Nếu cần ngăn một writer PENDING cũ bỏ qua thay đổi khác không đụng state, dùng thêm điều kiện version trong những dạng CQL được phép:

```sql
UPDATE commerce.order_state_by_id
SET state = 'CONFIRMED', version = 8
WHERE order_id = 'ord-104'
IF state = 'PENDING' AND version = 7;
```

Cần bảo đảm client chỉ đặt `version=8` sau khi biết đã đọc `version=7` và toàn bộ writer thống nhất tăng version. Đặt hard-code version trong ví dụ là để minh họa; production phải bind tham số và tính next version có kiểm soát.

### 7.3. DELETE có điều kiện

```sql
DELETE FROM commerce.order_state_by_id
WHERE order_id = 'ord-104'
IF state = 'CANCELLED';
```

Nếu điều kiện không thỏa, row không bị xóa theo LWT. Hard delete vẫn cần cân nhắc tombstone, retention, audit/history, backup và việc các projection (Redis/Cassandra/Neo4j) còn dữ liệu. Một conditional delete **không** tự xóa khỏi mọi replica/backup ngay lập tức hoặc nhiều store cùng lúc.

### 7.4. IF EXISTS không giống IF version = ?

| Điều kiện | Điều nó bảo vệ | Điều nó không bảo vệ |
| --- | --- | --- |
| `IF NOT EXISTS` | Không insert khi row/khóa đã tồn tại | Hai key logic khác nhau đại diện cùng business entity |
| `IF EXISTS` | Không upsert row thiếu | Không chống lost update theo version |
| `IF state = 'PENDING'` | Chỉ chuyển khi state đang đúng | Không phát hiện thay đổi khác nếu state vẫn PENDING |
| `IF version = 7` | Chỉ ghi khi version khớp | Không bảo vệ writer bỏ qua version hoặc workflow đa partition |
| `IF state = 'PENDING' AND version = 7` | Kết hợp state machine và version | Không tự làm external side effect idempotent |

## 8. Hai loại consistency cần cấu hình: thường và serial

Đây là điểm dễ nhầm nhất khi dùng Java Driver 4.

### 8.1. Regular consistency level

`ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM` hoặc `ALL` mô tả mức phản hồi replica cho những pha đọc/ghi phù hợp trong topology, đặc biệt commit/write. Chúng có đánh đổi latency/availability khác nhau.

### 8.2. Serial consistency level

`SERIAL` và `LOCAL_SERIAL` dành cho pha **Paxos/conditional agreement**. Với LWT, chúng ảnh hưởng phạm vi/quorum tham gia thỏa thuận điều kiện:

- `SERIAL`: scope serial coordination theo các replica của partition theo cấu hình phù hợp, có ý nghĩa với triển khai nhiều datacenter.
- `LOCAL_SERIAL`: scope serial coordination theo datacenter cục bộ; có thể giảm chi phí liên vùng, **nhưng không tự đem lại cùng bảo đảm trên toàn nhiều DC khi có các LWT khác đi qua DC khác**.
- Serial consistency **không thay thế regular write consistency**; trong Java cần hiểu cả `setConsistencyLevel` và `setSerialConsistencyLevel`.

### 8.3. Bảng định nghĩa nhanh

| Tùy chọn Java Driver | Áp dụng khi nào | Cảnh báo |
| --- | --- | --- |
| `setConsistencyLevel(LOCAL_QUORUM)` | Mức xác nhận của thao tác/pha regular tương ứng | Không tự thực hiện compare-and-set |
| `setSerialConsistencyLevel(LOCAL_SERIAL)` | Pha serial của conditional write | Không làm gì hữu ích cho mutation không có `IF` |
| `setSerialConsistencyLevel(SERIAL)` | LWT cần phạm vi serial rộng hơn theo topology | Độ trễ cross-DC có thể cao hơn |
| `setConsistencyLevel(ONE)` | Đọc/ghi thường có availability/latency trade-off | Không đồng nghĩa mọi replica bền hoặc đọc linearizable |
| `setConsistencyLevel(LOCAL_QUORUM)` cho SELECT thông thường | Đọc đủ số replica trong DC theo yêu cầu | Không thay thế serial read khi cần semantics đặc thù của Paxos đang diễn ra |

**Ví dụ không đủ:** “Đặt `LOCAL_QUORUM` thì LWT tự an toàn với mọi yêu cầu cạnh tranh toàn cầu.” Cần xem **serial consistency, replication strategy, datacenter placement, đường đọc và tất cả writers**.

### 8.4. LWT và việc đọc lại sau ghi

Khi `[applied]=true` được trả xác định, Cassandra đã hoàn thành điều kiện theo policy tương ứng. Nhưng để **đọc kết quả sau failover hoặc trong quá trình một LWT khác đang diễn ra**, ứng dụng cần read consistency phù hợp hợp đồng. Cassandra hỗ trợ serial consistency trên những kiểu đọc đặc thù, song chi phí cao hơn; không dùng mức mạnh nhất cho mọi SELECT nếu không có yêu cầu rõ. Đừng lấy việc một replica ở `LOCAL_ONE` trả trạng thái cũ làm bằng chứng LWT đã “không áp dụng”.

## 9. Java Driver 4: chuẩn hóa repository kết quả LWT

Một API tốt không trả mỗi Boolean không có thông tin. Cần biểu đạt rõ ba nhóm outcome:

```text
APPLIED     : Cassandra đã trả [applied]=true theo statement/policy.
NOT_APPLIED : Cassandra đã trả [applied]=false.
UNKNOWN     : Client timeout/mất kết nối; không biết commit đã xảy ra chưa.
```

Không coi `UNKNOWN` bằng `NOT_APPLIED`. Trường hợp timeout ở network sau commit là nguyên nhân phổ biến làm nghiệp vụ tạo trùng khi retry.

### 9.1. Repository tạo request claim bằng IF NOT EXISTS

Tạo bảng idempotency/claim theo request:

```sql
CREATE TABLE commerce.request_claim_by_id (
    request_id uuid PRIMARY KEY,
    tenant_id text,
    payload_hash text,
    resource_id text,
    created_at timestamp
);
```

Java:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement claim = session.prepare(
    "INSERT INTO commerce.request_claim_by_id " +
    "(request_id, tenant_id, payload_hash, resource_id, created_at) " +
    "VALUES (?, ?, ?, ?, ?) IF NOT EXISTS"
);

UUID requestId = incoming.requestId();
String hash = incoming.canonicalPayloadHash();
String tenantId = authenticatedTenantId;
String resourceId = incoming.resourceId();

Row decision = session.execute(
    claim.bind(
        requestId, tenantId, hash, resourceId,
        java.util.Date.from(Instant.now())
    )
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
).one();

if (decision == null) {
    throw new IllegalStateException("Missing LWT decision");
}

if (decision.getBoolean("[applied]")) {
    // Claim mới; CHƯA có nghĩa toàn bộ business workflow đã hoàn tất.
} else {
    // Đọc claim hiện có; so tenantId/payload_hash/resourceId.
    // Cùng request và kết quả đã hoàn tất -> trả kết quả cũ.
    // Payload khác -> conflict, không tạo resource mới.
}
```

`incoming` và `authenticatedTenantId` là dữ liệu tầng API minh họa. Trong hệ multi-tenant, phạm vi `request_id` cần được thiết kế cho uniqueness và authorization; nếu client tự cấp UUID, phải validate và kiểm soát rate limit. Hàm fingerprint phải hash **canonical payload**; hai JSON cùng nghĩa nhưng khác thứ tự field không nên bị coi là hai yêu cầu khác nếu hợp đồng định nghĩa cùng nội dung.

### 9.2. Marker và business effect phải cùng atomicity boundary

Bảng claim ở trên chỉ đảm bảo **cùng request ID không được insert claim hai lần**. Nếu business effect là một UPDATE ở **partition khác**:

```text
LWT claim request_id=R42 -> applied=true
Java crash
UPDATE balance ở partition account_42 -> chưa chạy
Retry R42 -> claim applied=false
```

Nếu ứng dụng coi `applied=false` là “đã hoàn thành chuyển tiền”, nó làm mất effect. **Claim ID không đồng nghĩa commit nghiệp vụ.** Cần state machine `CLAIMED / APPLIED / FAILED / UNKNOWN`, outbox và reconciliation, hoặc cấu trúc dữ liệu đặt invariant vào cùng một partition/transaction được hỗ trợ, hoặc chọn một store khác có transaction phù hợp.

### 9.3. Optimistic version và request identity là hai lớp bảo vệ khác nhau

- **Version CAS:** Chặn stale updates trên một row; ví dụ chỉ một writer chuyển 7→8.
- **Request identity:** Phân biệt retry của cùng yêu cầu với một yêu cầu kinh doanh mới.
- **Payload fingerprint:** Chặn tái sử dụng key cho nội dung khác.
- **Result ledger:** Cho phép trả lại trạng thái trước đó mà không chạy effect lần nữa.
- **Outbox/event log:** Đẩy hậu xử lý sang consumer có dedupe sau khi nguồn sự thật commit.

Không một trường nào thay thế hoàn toàn những trường khác.

## 10. Timeout sau khi gửi LWT: kết quả có thể chưa xác định

Giả sử Java gửi:

```sql
UPDATE commerce.inventory_by_sku
SET available = 0, version = 8
WHERE sku = 'sku-42'
IF version = 7;
```

Cassandra hoàn tất LWT, nhưng response bị mất vì proxy timeout:

```mermaid
sequenceDiagram
    participant J as Java service
    participant C as Cassandra coordinator
    participant R as Replicas
    J->>C: UPDATE ... IF version=7
    C->>R: Paxos/commit theo policy
    R-->>C: Đồng ý áp dụng
    C--xJ: ACK/result bị mất
    Note over J: Timeout: outcome chưa rõ
    J->>C: Đối soát trạng thái / operation ID
    C-->>J: version=8 hoặc vẫn chưa chắc chắn
```

Không đủ thông tin để nói request đã thất bại chỉ vì Java nhận exception. Bản ghi `version=8` có thể đến từ **cùng request** hoặc một writer khác; chỉ kiểm tra version tăng chưa chắc phân biệt được hai khả năng.

### 10.1. Quy tắc retry

1. **Không thay request ID** khi thử lại cùng ý định nghiệp vụ.
2. Nếu đang retry **cùng conditional statement với expectedVersion không đổi**, CAS có thể trả `[applied]=false` vì lần đầu đã áp dụng. Đừng chuyển false thành lỗi cuối cùng mà không đối soát.
3. Nếu ứng dụng tự đọc version mới rồi lặp lại một phép “trừ tồn kho” như request mới, nó có thể **trừ hai lần**.
4. Nếu có ledger/status bền theo operation ID cùng nơi bảo vệ được effect, đối soát kết quả trước khi retry.
5. Khi không thể biết chắc, trả `PENDING/UNKNOWN` và để reconciliation job hoàn tất; không trả “đã đặt hàng” hoặc “chắc chắn thất bại” giả.
6. Retry sau lỗi tạm thời phải **bounded exponential backoff + jitter**, theo deadline tổng; không tạo retry storm khi Paxos quorum đang không sẵn sàng.

### 10.2. Bẫy phân biệt conflict với kết quả retry

| Trạng thái thấy sau khi thử lại | Có thể nghĩa là | Hành động |
| --- | --- | --- |
| `[applied]=true` | Conditional update của attempt hiện tại được áp dụng | Ghi nhận thành công theo policy và đối soát effect ngoài Cassandra |
| `[applied]=false`, version đã đổi | Request đầu đã commit **hoặc** writer khác thắng | Xem operation ID/ledger/fingerprint, không suy đoán |
| Timeout ở client | Server có thể chưa nhận, đang quyết định, đã commit hoặc mất response | Giữ UNKNOWN, đối soát, retry an toàn nếu có dedupe |
| Không đủ serial quorum | Không hoàn thành được hợp đồng điều phối hiện tại | Không âm thầm chuyển sang UPDATE không điều kiện |
| Đọc replica thấy version cũ | Có thể replication/read consistency chưa phù hợp hoặc operation đang diễn tiến | Đọc theo policy đúng; không coi là chứng minh chưa ghi |
| Claim đã tồn tại nhưng effect vắng | Crash giữa hai partition/steps | Tiếp tục workflow/reconciliation theo state, không trả thành công giả |

## 11. Đừng nhầm tính nguyên tử một partition với transaction nhiều partition

### 11.1. LWT và ranh giới điều kiện

LWT classic phù hợp việc kiểm tra row/partition được nhắm tới trong CQL conditional write. Nó không tự cho phép một Java service đọc 15 partition, so sánh tổng số rồi atomically cập nhật tất cả.

```text
account:A ở partition A
account:B ở partition B
business rule: trừ A và cộng B cùng lúc
```

Hai lệnh:

```sql
UPDATE commerce.accounts SET balance_minor = 900
WHERE account_id = 'A' IF version = 7;

UPDATE commerce.accounts SET balance_minor = 1100
WHERE account_id = 'B' IF version = 12;
```

là **hai LWT riêng**. Nếu A thành công nhưng B thất bại, workflow đã ghi một phần. Không có rollback tự động liên partition chỉ vì cả hai dùng `IF`.

### 11.2. Logged batch không biến thành SQL transaction chung

CQL `BATCH` có mục tiêu và giới hạn khác transaction quan hệ. Logged batch nhiều partition có cơ chế batch log/hỗ trợ completion, nhưng **không mang đầy đủ tính cô lập và atomic visibility đa partition như một SQL transaction**; một observer có thể thấy trạng thái trung gian tùy tình huống và đặc tính phiên bản. Không dùng `BEGIN BATCH` làm phép thay thế mặc định cho transaction chuyển tiền hay workflow có external API.

Conditional batch (khi được hỗ trợ theo version và cú pháp) có ràng buộc phạm vi **một partition** và các điều kiện được xét cùng nhau theo rules của Cassandra; không coi conditional batch nhiều partition là một cross-partition LWT tổng quát. Kiểm tra tài liệu tương ứng phiên bản triển khai trước khi thiết kế.

### 11.3. Cassandra mới có transaction model khác ở một số phiên bản

Một số phiên bản/tính năng Cassandra mới giới thiệu cơ chế transaction khác LWT/Paxos cổ điển. **Bài này chỉ mô tả conditional writes/LWT trên CQL với `IF`**; không suy diễn phạm vi, cú pháp hay bảo đảm của các tính năng transaction mới vào mọi cluster Cassandra. Trước khi chọn kiến trúc nhiều partition, phải xác minh **version và tính năng đã thực sự bật** thay vì chỉ dựa vào tên “Cassandra transaction”.

## 12. Điều kiện so sánh: kiểu, null, TTL và tombstone

### 12.1. Điều kiện IF trên giá trị có kiểu

`IF version = 7` dùng kiểu `bigint`; Java phải bind đúng `long`. Tránh lưu version lúc `text` lúc `bigint` hoặc tính next version bằng kiểu có thể overflow. Sử dụng `Math.addExact`/validation như ví dụ.

Dữ liệu Cassandra có semantics riêng cho `null`, missing cells và tombstone. Không dùng các so sánh null làm hợp đồng nghiệp vụ khi chưa kiểm tra semantics CQL và schema; đôi khi chỉ nên dùng một cột trạng thái bắt buộc được khởi tạo từ lần tạo row.

### 12.2. TTL có thể làm mất dedupe marker

Nếu bảng `request_claim_by_id` đặt TTL 24 giờ:

```text
T0: request R42 được claim
T1: effect hoàn tất
T2: marker R42 hết TTL
T3: message cũ hoặc HTTP client retry R42
T4: INSERT ... IF NOT EXISTS có thể trả applied=true lần nữa
```

LWT vẫn hoạt động **đúng** theo trạng thái hiện tại, nhưng **hợp đồng idempotency đã bị phá** do marker không còn. Retention của marker cần ít nhất bao phủ cửa sổ HTTP retry, queue redelivery, offline client, job replay, disaster recovery và thời hạn audit theo nghiệp vụ.

### 12.3. Tombstone và repair

Các thao tác DELETE/TTL tạo deletion state cần được lan truyền theo cơ chế Cassandra; vận hành repair và gc-grace phải phù hợp fault model. Một row “đã xóa” không tự đảm bảo mọi replica/backup sạch ngay lập tức. Nếu marker idempotency bị xóa, các retry trễ có thể tạo claim mới; cần retention và reconciliation.

### 12.4. Không dùng Cassandra counter như CAS số dư

Cassandra có counter columns với toán tử tăng/giảm, nhưng chúng có semantics riêng và **không phải nền tảng phù hợp để dùng trực tiếp `IF version = ?` kiểu một row thường theo mọi driver/phiên bản**. Counter increments không idempotent khi retry sau timeout. Nếu cần bất biến tồn kho không âm hoặc số dư tài chính, thiết kế record bình thường với CAS/version và ledger/operation identity phù hợp, không gắn nhãn counter update là idempotent chỉ để driver retry.

## 13. Hiệu năng: contention và giá của Paxos

LWT không phải “bật thêm cho chắc” ở mọi statement. Vì phải điều phối điều kiện trên replica, chi phí thường gồm:

- Thêm network round-trips và công việc CPU/IO ở coordinator/replicas.
- Khả năng tăng latency tail `p95/p99`, nhất là khi nhiều datacenter hoặc packet loss.
- Quorum không đủ làm lệnh từ chối/timeout theo policy thay vì âm thầm downgrade consistency.
- Nhiều requests tranh cùng partition cần retry/đợi, tạo hotspot và throughput giảm.
- Serial consistency khác nhau ảnh hưởng phạm vi điều phối, latency và khả năng phục vụ trong network partition.
- App retry không có budget có thể khuếch đại contention và làm cụm tệ hơn.

### 13.1. Dữ liệu phân tán đều nhưng vẫn có hot partition

Giả sử 100.000 users đều cạnh tranh mua một SKU hiếm, tất cả requests đánh vào `sku-42`. Dù cluster có nhiều node, một partition đơn lẻ vẫn là điểm tranh chấp CAS. Thêm node không nhất thiết giúp throughput LWT trên cùng key tăng tuyến tính.

Cân nhắc:

- Phân luồng đặt chỗ qua một owner/queue theo SKU rồi dùng CAS như lớp bảo vệ cuối.
- Thiết kế reservation tokens/buckets có tổng hợp bất biến và đối soát, nhưng không chia nhỏ tùy tiện khiến tồn kho tổng trở nên thiếu đồng bộ.
- Rate limit theo SKU, timeout budget, trả trạng thái chờ khi nhu cầu vượt năng lực.
- Nếu workload yêu cầu transaction nhiều thực thể và contention cực cao, cân nhắc store hoặc kiến trúc khác phù hợp hơn.

### 13.2. Không tối ưu bằng cách bỏ điều kiện

Khi LWT chậm, đề xuất “chuyển `IF version = ?` thành UPDATE thường để tăng throughput” có thể loại bỏ chính ràng buộc đang bảo vệ dữ liệu. Chỉ được thay nếu **business invariant và hợp đồng consistency cũng được thiết kế lại**; chẳng hạn đưa quyết định vào một single-writer log đã được chứng minh và thử nghiệm.

### 13.3. Chọn consistency theo yêu cầu thực tế

Không nên mặc định mọi conditional write dùng một tổ hợp `LOCAL_SERIAL`/`LOCAL_QUORUM` nếu cluster có multi-DC writes, failover liên vùng và yêu cầu global exclusivity. Cần kiểm tra RF theo DC, consistency policy xuyên region, latency và test concurrent writes đi qua DC khác nhau.

## 14. Quan sát LWT và nhận diện xung đột

Các metrics/log hữu ích:

| Tín hiệu | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `lwt_attempts_total` | Số lần gọi conditional statement | Phát hiện tăng vọt workload/ retry |
| `lwt_applied_total` | Số lần nhận `[applied]=true` | Phân biệt số success của điều kiện |
| `lwt_not_applied_total` | Số lần nhận `[applied]=false` | Conflict/duplicate/không thỏa điều kiện |
| `lwt_unknown_total` | Timeout/mất kết nối khi chưa biết outcome | Theo dõi reconciliation và idempotency |
| `lwt_latency_p50/p95/p99` | Độ trễ lệnh CAS từ Java | So với SLO/ghi thường |
| `lwt_retry_attempts` | Số retries thực và budget exhausted | Ngăn retry storm |
| `paxos_contention/serial_errors` | Tranh chấp/khả năng đạt serial quorum | Điều tra hot partition và health |
| `coordinator_timeout/unavailable` | Thiếu phản hồi/replica theo policy | Không tự coi write đã rollback |
| `request_dedupe_hits` | Retry cùng operation ID | Đánh giá vòng đời marker |
| `repair/replica_lag` | Sức khỏe dữ liệu và topology | Tách vấn đề consistency với bug nghiệp vụ |

Tên metric cụ thể của Cassandra/driver phụ thuộc version và monitoring stack; bảng trên là **tên logic gợi ý ở tầng ứng dụng**, không phải danh sách metric API được bảo đảm có sẵn. Không dùng raw `sku`, `request_id`, tenant/user IDs làm metric labels cardinality cao; dùng log/tracing có kiểm soát và ẩn dữ liệu nhạy cảm.

### 14.1. Log một attempt có ý nghĩa

```text
operation=reserve-stock
operationId=R42
partitionClass=inventory
expectedVersion=7
writeCL=LOCAL_QUORUM
serialCL=LOCAL_SERIAL
attempt=1
outcome=UNKNOWN
elapsedMs=...
reconciliationStatus=PENDING
```

Không log full token/credential/PII. Khi timeout, log `UNKNOWN` chứ không ghi `FAILED` nếu outcome không rõ. Khi `[applied]=false`, cần phân biệt **version conflict bình thường** với **payload conflict** hoặc retry của operation trước.

## 15. Kiểm thử điều kiện và lỗi phân tán

Không thể chỉ unit test một hàm Java tăng version rồi gọi bài toán đã được giải quyết. Cần integration tests trên Cassandra staging/test cluster được phép, có data model, RF/DC và consistency giống hợp đồng vận hành.

| Kịch bản | Thiết lập | Tiêu chí chấp nhận |
| --- | --- | --- |
| IF NOT EXISTS lần đầu | Row chưa tồn tại | `[applied]=true`, một row được tạo |
| IF NOT EXISTS lần hai | Cùng key, payload giống | `[applied]=false`; business có thể trả result cũ |
| Duplicate ID với payload khác | Cùng request ID, amount khác | Xung đột; không chọn ngẫu nhiên payload |
| IF EXISTS khi row thiếu | UPDATE row chưa có | `[applied]=false`; không upsert ngoài ý muốn |
| IF version đúng | Row version=7 | Cập nhật thành version=8, `[applied]=true` |
| IF version sai | Row version=8, expected=7 | `[applied]=false`; row không thay theo request sai |
| Hai writers cùng version | Barrier chạy song song với expected=7 | Tối đa một CAS áp dụng từ 7→8 |
| Nhiều requests khác nhau | 100 workers cạnh tranh một SKU | Không bán vượt tồn; đo conflict và p99 |
| Writer không có IF | Cho unconditional UPDATE xen vào | Test cho thấy mất invariant; chặn đường ghi |
| Timeout sau commit | Proxy chặn result sau khi LWT đã áp dụng | API giữ UNKNOWN, không trừ tồn lần hai |
| Retry cùng ID | Cùng operationId sau timeout | Dedupe/ledger hoặc state đối soát; không duplicate |
| Thiếu quorum serial | Một số replica không sẵn sàng | LWT trả lỗi/timeout theo policy, không downgrade |
| LOCAL_SERIAL ở nhiều DC | Hai callers ở các DC theo topology thật | Không suy đoán global exclusivity; test chính sách |
| Row có TTL/tombstone | Marker hết hạn hoặc DELETE | Nhận diện re-claim risk; chọn retention phù hợp |
| Partial workflow | Claim thành công, crash trước business effect khác partition | Có reconciliation; không trả completed giả |
| Batch/transaction boundary | Hai partition liên quan chuyển tiền | Không khẳng định all-or-nothing từ hai LWT |
| Driver retry policy | Kích hoạt network errors | Không retry non-idempotent side effect không có identity |
| Schema null/version | Thiếu version hoặc sai type | Không coi missing/null là version=0 vô điều kiện |

### 15.1. Test CAS hai writers

```text
Given:
    sku=sku-42
    available=1
    version=7

When:
    Writer A và B đều đã đọc version 7
    cả hai chạy:
      UPDATE inventory SET available=0, version=8
      WHERE sku=sku-42 IF version=7

Then:
    applied(A) + applied(B) == 1
    final.available == 0
    final.version == 8
    không có hai business confirmations thành công
```

Dùng barrier để tạo race thật; chỉ chạy A rồi B tuần tự không kiểm tra được contention. Nên test thêm khi write timeout làm một writer chưa có kết quả, và khi một writer làm sai bằng UPDATE không điều kiện để hiểu phạm vi bảo vệ.

### 15.2. Test timeout sau commit

```text
Given:
    operationId=R42
    sku=sku-42
    available=3
    version=7

When:
    LWT đã commit available=2, version=8
    response bị chặn trước khi Java nhận
    client nhận timeout
    cùng operationId=R42 được retry

Then:
    không được tự trừ thêm từ 2 xuống 1
    app trả UNKNOWN/PENDING khi chưa xác minh
    nếu ledger xác minh R42 đã áp dụng:
      trả result đã lưu, không chạy effect lần hai
```

**Điểm quan trọng:** Nếu Java chỉ tìm thấy `version=8`, nó chưa phân biệt chính R42 với một writer cạnh tranh. Cần operation identity/ledger và consistency/read policy phù hợp, hoặc giữ UNKNOWN cho tới khi có bằng chứng.

## 16. Bài tập thực hành

**Bối cảnh:** Dịch vụ đặt hàng Java dùng Cassandra để giữ tồn kho theo SKU. MongoDB giữ đơn hàng, Redis cache tồn kho, Neo4j lưu quan hệ sản phẩm–khách hàng, Cassandra còn có bảng ghi nhận yêu cầu. Hai API instances có thể đồng thời giữ món hàng cuối cùng.

### Bài tập A — So sánh có điều kiện và không có điều kiện

1. Tạo `inventory_by_sku` với `available` và `version`.
2. Viết quy trình `SELECT → UPDATE` thông thường và mô tả race condition khi tồn kho=1.
3. Chuyển sang `UPDATE ... IF version=?`, đọc `[applied]`.
4. Nêu vì sao chỉ tăng read/write consistency level của hai lệnh riêng không tự tạo CAS.
5. Trình bày điều gì xảy ra nếu một service khác vẫn dùng unconditional UPDATE.

### Bài tập B — Java Driver 4

Cài đặt repository có:

```text
createSkuIfAbsent(sku, initialStock)
reserveIfVersion(sku, quantity, expectedVersion)
findInventory(sku)
```

Yêu cầu: prepared statements, bind đúng Java/BSON-CQL type, set `LOCAL_QUORUM` và serial consistency tương thích topology, đọc kết quả `[applied]`, phân loại NOT_APPLIED vs UNKNOWN và không retry vô hạn.

### Bài tập C — Idempotency sau timeout

Thêm `operationId` và `payloadFingerprint`. Giả lập CAS thành công rồi mất ACK. Giải thích:

- Vì sao retry bằng cách **đọc version mới rồi trừ thêm** là sai.
- Khi nào retry cùng expected version an toàn về side effect, nhưng vẫn chưa đủ phân loại success/conflict?
- Vì sao một claim `IF NOT EXISTS` ở **partition khác** không tự đồng bộ với update tồn kho?
- Cần ledger/outbox/reconciliation hoặc mô hình thay thế nào để giữ đúng một reservation cho R42?

### Bài tập D — Nhiều datacenter

Mô phỏng RF=3 trong `dc1` và thêm một datacenter khác. So sánh `LOCAL_SERIAL`/`SERIAL`, `LOCAL_QUORUM`/`QUORUM` theo phạm vi và khả năng phục vụ. Nếu hai writers ở hai DC cùng muốn claim một resource toàn cục, phải làm rõ consistency policy **được thử nghiệm theo topology** trước khi hứa global uniqueness.

### Bài tập E — Đo contention và đánh đổi

Dùng 100 Java workers cùng tranh một SKU:

```text
casAttempts
casApplied
casNotApplied
unknownOutcomes
retryCount
latencyP50/P95/P99
coordinatorTimeouts
businessEffectsApplied
stockRemaining
```

Tăng số worker, đo p99 và tỷ lệ conflict; so sánh với mô hình một owner queue theo SKU. Không chỉ tối ưu throughput bằng cách bỏ CAS.

**Tiêu chí chấm:** Lời giải phải có **điều kiện được kiểm tra tại Cassandra**, đúng serial/write consistency, xử lý `[applied]` và timeout, phân biệt row/partition với workflow nhiều store, và có test cạnh tranh xác nhận không vượt invariant.

## 17. Sai lầm thường gặp

1. **Nghĩ UPDATE mặc định kiểm tra row tồn tại.** Cassandra UPDATE thường có semantics upsert; cần `IF EXISTS` nếu muốn điều kiện tồn tại.
2. **Dùng SELECT rồi Java if rồi UPDATE thường.** Race giữa đọc và ghi.
3. **Dùng chỉ `QUORUM` và nghĩ đã có CAS.** Regular consistency không thay điều kiện.
4. **Nhầm `LOCAL_SERIAL` với `LOCAL_QUORUM`.** Một bên cho pha serial/Paxos, bên kia cho pha regular.
5. **Coi `[applied]=false` nghĩa là lỗi network.** Đó là kết quả điều kiện không thỏa khi lệnh trả xác định.
6. **Coi timeout nghĩa là chắc chắn không commit.** Response có thể mất sau khi apply.
7. **Retry bằng cách tính lại số dư/tồn từ version mới cho cùng request.** Có thể trừ/cộng hai lần.
8. **Không có operation identity.** Không phân biệt request đã commit với writer cạnh tranh.
9. **Cho rằng `IF NOT EXISTS` theo `user_id` bảo đảm email unique.** Key được claim không đúng invariant.
10. **Đặt tất cả claims vào một partition toàn cục.** Tạo hotspot và throughput giảm.
11. **Mix LWT/non-LWT trên cùng row.** Writer bỏ qua điều kiện có thể phá protocol.
12. **Giả định conditional batch nhiều partition là SQL transaction.** Sai phạm vi.
13. **Dùng counter cho CAS version như row bình thường.** Counter có semantics/retry khác.
14. **TTL marker quá ngắn.** Request cũ có thể được claim lại sau khi marker expire.
15. **Giảm serial consistency khi cluster lỗi mà không đổi hợp đồng.** Có thể làm yếu exclusivity.
16. **Lấy dữ liệu ở replica bất kỳ sau timeout làm bằng chứng chắc chắn.** Read policy và in-flight LWT cần xét.
17. **Không đo latency và conflict.** LWT có chi phí, nhất là hot partition và multi-DC.
18. **Coi LWT tự gửi email/ghi Redis/MongoDB atomically.** Không có transaction xuyên store.
19. **Dựa vào một phiên bản tài liệu khác triển khai.** CQL/driver/transaction features có thể thay đổi.
20. **Không kiểm thử mất ACK và hai writers đồng thời.** Happy path không chứng minh invariant.

## 18. Checklist trước khi triển khai LWT vào production

- [ ] Bất biến nghiệp vụ và partition/row được điều kiện bảo vệ đã định nghĩa rõ.
- [ ] Đã phân biệt thường (`SELECT/UPDATE`) với conditional CAS (`IF`), không tự ghép nhiều statement thành một transaction.
- [ ] Chọn `IF NOT EXISTS`, `IF EXISTS`, `IF state` hoặc `IF version` đúng yêu cầu.
- [ ] Schema có version, kiểu dữ liệu rõ, không để null/missing làm lệch điều kiện.
- [ ] Tất cả writers của row/aggregate tuân thủ cùng protocol, không có UPDATE thường bỏ qua version.
- [ ] Java Driver dùng prepared statement, bind đúng kiểu và đọc `[applied]`.
- [ ] Regular CL và serial CL được cấu hình, kiểm chứng theo RF/DC và failure model.
- [ ] Không suy `LOCAL_SERIAL` trong một DC thành global guarantee trên mọi DC.
- [ ] Retry có operation ID ổn định, fingerprint, ledger/reconciliation và deadline/backoff.
- [ ] Timeout sau gửi được phân loại UNKNOWN, không coi là NOT_APPLIED.
- [ ] Việc ghi claim khác partition không được coi là commit business effect.
- [ ] Đã chọn transaction/outbox/saga hoặc mô hình khác khi workflow qua nhiều partition/store.
- [ ] Không dùng counter update không idempotent cho bất biến số dư/tồn kho.
- [ ] Retention TTL/tombstone/repair của dedupe marker đáp ứng replay window.
- [ ] Có test hai writers tranh cùng version, conflict, timeout sau commit, failover và thiếu quorum.
- [ ] Theo dõi LWT p95/p99, conflict, unknown outcomes, retry, serial errors và hot partitions.
- [ ] Không tối ưu bằng cách âm thầm bỏ IF hoặc hạ consistency khi cluster quá tải.
- [ ] Đã đối chiếu phiên bản Cassandra, Java Driver và tính năng transaction thực sự được triển khai.
- [ ] Không đưa request ID/tenant/PII thành metric labels cardinality cao hoặc log secrets.
- [ ] Có cách đối soát/khôi phục và nguồn sự thật rõ ràng khi state giữa Cassandra, MongoDB, Redis và Neo4j lệch.

## 19. Tài liệu tham khảo và hướng tìm hiểu tiếp

- **Apache Cassandra CQL / Data Manipulation:** `https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html` — cú pháp `IF` cho `INSERT`/`UPDATE`/`DELETE` và giới hạn CQL.
- **Apache Cassandra Guarantees:** `https://cassandra.apache.org/doc/stable/cassandra/architecture/guarantees.html` — mô hình consistency, durability và LWT.
- **Apache Cassandra Java Driver 4 API (Statement):** `https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/cql/Statement.html` — cấu hình regular/serial consistency ở tầng driver.

Kiểm tra tài liệu tương ứng **đúng phiên bản Cassandra/driver đang chạy**, nhất là với tính năng transaction mới, conditional batch, multi-DC và các thay đổi về tối ưu Paxos.

**Kết luận:** Lightweight Transaction của Cassandra là công cụ để thực hiện **“kiểm tra điều kiện trên trạng thái hiện tại, rồi chỉ ghi khi điều kiện thỏa”** bằng CQL `IF` với cơ chế Paxos/serial consistency. Nó đặc biệt hữu ích cho **claim key duy nhất, state transition và optimistic version CAS**. Để dùng an toàn trong hệ Java NoSQL, cần đồng thời hiểu **phạm vi partition, chi phí contention, khác biệt regular/serial consistency, ý nghĩa `[applied]` và tình huống timeout chưa rõ outcome**. Khi nghiệp vụ trải qua nhiều partition hoặc MongoDB/Redis/Neo4j, phải bổ sung nguồn sự thật, idempotency và cơ chế đối soát — không hứa rằng một lệnh LWT đã trở thành transaction phân tán tổng quát.

