# Cấu hình mức nhất quán, timeout và đặc tính idempotency theo thao tác

Một API Java ghi trạng thái `COMPLETED` vào Cassandra rồi nhận timeout. Liệu dữ liệu đã bị rollback nên có thể thử lại ngay? **Không.** Một số replica có thể đã nhận mutation, còn client không nhận đủ phản hồi theo **consistency level (CL)**. Nếu thao tác là tăng counter, retry có thể cộng điểm **hai lần**. Nếu một thao tác đọc sau đó dùng CL yếu hơn, nó cũng có thể nhìn thấy bản dữ liệu cũ. Vì thế mức nhất quán, thời gian chờ và tính an toàn khi gửi lại cần được thiết kế **đồng thời, riêng cho từng thao tác**.

Bài thuộc chương **Java và Cassandra** trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: ứng dụng Java truy cập MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và lỗi. Nội dung tập trung **Apache Cassandra Java Driver 4.x**, với package `com.datastax.oss.driver.api`. Các ví dụ CL, timeout và configuration là chính sách **minh họa**, không phải thiết lập tối ưu cho mọi cluster. Cần điều chỉnh dựa trên replication factor (RF), datacenter, schema, phiên bản và SLO.

> **Thông điệp chính:** `setConsistencyLevel` quyết định mức replica cần xác nhận; `setTimeout` giới hạn thời gian chờ; `setIdempotent` khai báo liệu một statement có thể được gửi lặp mà không làm sai nghiệp vụ. **Không có lựa chọn nào thay thế hai lựa chọn còn lại.**

## 1. Phân biệt ba quyết định của một lời gọi Cassandra

| Quyết định | Câu hỏi phải trả lời | Không tự bảo đảm |
| --- | --- | --- |
| **Consistency level** | Cần bao nhiêu replica phản hồi để coi operation đạt yêu cầu? | Không khiến query có partition key sai trở nên nhanh; không tạo giao dịch đa kho |
| **Timeout** | Khi nào driver/coordinator dừng chờ kết quả? | Không chứng minh mutation chưa thực thi; không rollback |
| **Idempotency** | Gửi cùng câu lệnh lần nữa có sinh thêm tác dụng không? | Không tự áp dụng dedupe ở HTTP, queue hoặc consumer |

Xét ba lệnh:

```sql
-- Đọc thuần theo full primary key: thường có thể retry.
SELECT state, version
FROM progress_by_user_course
WHERE tenant_id = 't1' AND user_id = 'u42'
  AND course_id = 'c17' AND lesson_id = 'l03';

-- Gán trạng thái: cần xem timestamp, TTL và ghi cạnh tranh.
UPDATE progress_by_user_course
SET state = 'COMPLETED'
WHERE tenant_id = 't1' AND user_id = 'u42'
  AND course_id = 'c17' AND lesson_id = 'l03';

-- Counter: lặp lại có thể tăng hai lần.
UPDATE completed_counts
SET total = total + 1
WHERE tenant_id = 't1' AND course_id = 'c17';
```

Đánh dấu `setIdempotent(true)` cho lệnh SELECT thông thường là hợp lý, nhưng chỉ đúng cho mutation khi **đã chứng minh** việc lặp lại không tạo hiệu ứng bất lợi. Driver không phân tích câu lệnh để biết ý định nghiệp vụ, ví dụ “mỗi lần nộp bài chỉ cộng một điểm”.

```mermaid
flowchart TD
  A["Nhận operation từ Java"] --> B{"Đọc hay ghi?"}
  B -->|Đọc thuần| C["Chọn CL, timeout, idempotent=true"]
  B -->|Ghi| D["Phân tích tác dụng khi chạy hai lần"]
  D --> E{"Có bảo đảm không lặp tác dụng?"}
  E -->|Có bằng chứng| F["Idempotent có điều kiện"]
  E -->|Không / chưa rõ| G["Idempotent=false, cần đối soát"]
  C --> H["Retry/speculation theo policy và deadline"]
  F --> H
  G --> I["Không retry mù, xử lý UNKNOWN_OUTCOME"]
```

## 2. Consistency level và replication factor

Cassandra định tuyến theo **partition key** tới nhóm replica của partition. RF cho biết số bản sao dự kiến theo strategy và datacenter. CL cho biết mức phản hồi cần đạt từ replica theo cách định nghĩa của CL đó.

Ví dụ cho một datacenter tên `dc1` với RF=3:

```sql
-- Chỉ minh họa cú pháp DDL; không thay keyspace production tùy tiện.
CREATE KEYSPACE learning WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE learning.progress_by_user_course (
    tenant_id text,
    user_id text,
    course_id text,
    lesson_id text,
    state text,
    version bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, user_id, course_id), lesson_id)
);
```

| Mức nhất quán | Ngữ nghĩa cần ghi nhớ |
| --- | --- |
| `ONE` | Một replica đáp ứng theo phạm vi CL; đọc có thể cũ khi replica chưa bắt kịp |
| `LOCAL_ONE` | Một replica ở DC cục bộ đáp ứng |
| `TWO` | Hai replica đáp ứng theo ngữ nghĩa CL được hỗ trợ |
| `QUORUM` | Đa số tổng RF trong phạm vi áp dụng; có thể liên quan nhiều DC |
| `LOCAL_QUORUM` | Đa số replica tại DC cục bộ; RF=3 thì cần **2** replica tại DC đó |
| `ALL` | Tất cả replica trong phạm vi yêu cầu; giảm availability nếu một replica lỗi |
| `EACH_QUORUM` | Quorum theo từng DC đối với thao tác được hỗ trợ, đặc biệt ghi |
| `SERIAL` / `LOCAL_SERIAL` | Mức đồng thuận dành cho pha **LWT**, không phải mức đọc/ghi mặc định của mọi statement |

Với RF=3 trong dc1, write `LOCAL_QUORUM` nhận đủ 2 phản hồi ở dc1 thì có thể trả thành công ngay cả khi replica thứ ba đang chậm. Điều đó **không có nghĩa** replica thứ ba đã cập nhật, hay bản sao ở DC khác đã theo kịp.

### 2.1. Điều kiện giao nhau và giới hạn của lập luận quorum

Với RF `N` trong một phạm vi replica thống nhất, lập luận cổ điển là:

\[
R+W>N
\]

Ví dụ `N=3, W=2, R=2`: nhóm replica đáp ứng cho đọc và ghi phải có ít nhất một replica chung. Nhưng không suy ra ngay **mọi đọc Cassandra là linearizable**: còn phải xét timestamps, concurrent writes, replica conflict resolution, tombstone, consistency tương ứng DC và LWT.

Đặc biệt, `LOCAL_QUORUM` tại dc1 và `LOCAL_ONE` đọc tại dc2 **không có giao nhau được bảo đảm** theo lập luận local. Không nhầm “quorum của một DC” với “dữ liệu mới nhất trên toàn cầu”.

### 2.2. CL mạnh hơn không tự an toàn hơn ở mọi mặt

`ALL` đòi nhiều replica hơn, nên có thể thất bại chỉ vì một replica chưa phản hồi; `LOCAL_ONE` có thể duy trì availability tốt hơn trong một số sự cố, nhưng tăng nguy cơ đọc cũ. Đây là **đánh đổi giữa độ mới, độ trễ và khả năng phục vụ**, không phải thứ tự “mức nào càng lớn luôn càng đúng”.

## 3. Multi-datacenter: phạm vi local và global

Giả sử dc1 và dc2 mỗi nơi RF=3. Ứng dụng đặt tại dc1 ghi với `LOCAL_QUORUM`; chỉ cần mức xác nhận theo dc1, không đợi dc2. Sau đó ứng dụng ở dc2 đọc `LOCAL_ONE` ngay: replica được chọn có thể chưa nhận cập nhật.

```mermaid
flowchart LR
  J["Java API tại dc1"] --> C["Coordinator dc1"]
  subgraph DC1["dc1, RF=3"]
    A["Replica A"]:::a
    B["Replica B"]:::a
    D["Replica C"]:::a
  end
  subgraph DC2["dc2, RF=3"]
    E["Replica D"]
    F["Replica E"]
    G["Replica F"]
  end
  C --> A
  C --> B
  C --> D
  A -. "cập nhật tới dc2" .-> E
  B -. "cập nhật tới dc2" .-> F
  D -. "cập nhật tới dc2" .-> G
  classDef a fill:#c9e7ff,color:#111
```

Sơ đồ chỉ minh họa phạm vi replica, không định nghĩa topology vật lý, thứ tự gửi hoặc số replica thật mà coordinator sẽ liên hệ. Trong bài toán multi-DC, hãy xác định:

- DC cục bộ của `CqlSession` và client routing có đúng không?
- API nào cần mới nhất tại **cùng DC**, API nào cần nhất quán xuyên vùng?
- Có cho phép degraded response hoặc stale feed khi một DC bị cô lập không?
- Nếu CL không đạt, có được hạ cấp không? **Không tự hạ CL** khi sản phẩm không cho phép.
- Độ trễ cross-region có phù hợp HTTP deadline hay phải thay kiến trúc đọc?

## 4. Lập chính sách theo từng operation, không một CL cho toàn dịch vụ

| Operation | CL tham khảo | Timeout tham khảo | Idempotency | Phản ứng khi lỗi |
| --- | --- | --- | --- | --- |
| `progress.findOne` | `LOCAL_QUORUM` | 700 ms | `true` | Retry hữu hạn nếu còn deadline; timeout không phải not-found |
| `activityFeed.readPage` | `LOCAL_ONE` khi stale được phép | 500 ms mỗi page | `true` | Trả trạng thái degraded/freshness metadata khi cần |
| `progress.writeSnapshot` | `LOCAL_QUORUM` | 900 ms | Chỉ khi chứng minh an toàn | Timeout → đối soát |
| `counter.increment` | `LOCAL_QUORUM` | 800 ms | **false** | Không retry tự động vì có thể cộng đôi |
| `progress.casVersion` | Ordinary `LOCAL_QUORUM` + serial `LOCAL_SERIAL` | 2 giây | Không mặc định | Phân biệt `[applied]=false` và unknown outcome |
| `report.rebuild` | Theo workload/budget job | Theo batch | Theo mutation | Có checkpoint, idempotency và bulkhead riêng |

**Các số chỉ để minh họa**, phải dựa trên p95/p99, số replica, RF, topology và yêu cầu của sản phẩm. Đối với cache gợi ý, stale vài giây có thể chấp nhận; đối với việc xác nhận bài đã hoàn thành hoặc kiểm tra quyền truy cập, hạ CL có thể tạo hành vi sai.

### 4.1. Chỉ mục và access pattern vẫn quan trọng

CL không thể biến `SELECT WHERE state='COMPLETED' ALLOW FILTERING` thành point lookup. Cần **full partition key** phù hợp schema. Trên bảng mẫu, partition key là `(tenant_id,user_id,course_id)`; `lesson_id` là clustering column. Bỏ `course_id` khỏi điều kiện không phải “quét prefix index” hiệu quả như một số hệ SQL.

## 5. Cấu hình Cassandra Java Driver 4.x

`CqlSession` đại diện cho kết nối logic tới Cassandra, quản lý driver metadata, node pools, routing và các tài nguyên I/O. Nên tạo một lần trong vòng đời service.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Composition root / Spring bean, không đặt vào mỗi HTTP request:
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("learning")
    .build();
// Đóng session khi ứng dụng shutdown.
```

Trong production, dùng contact point, credential, TLS và local DC thật. Không hardcode secret. Khi driver cần kết nối tới cluster nhiều node, seed contact point **không có nghĩa** chỉ node đó sẽ được sử dụng để thực thi mọi statement.

### 5.1. Mặc định bằng HOCON

```hocon
datastax-java-driver {
  basic {
    request {
      consistency = LOCAL_QUORUM
      timeout = 2 seconds
      default-idempotence = false
    }
  }
}
```

`application.conf` được driver nạp theo cơ chế cấu hình của môi trường. Kiểm tra chính xác option, giá trị mặc định và precedence với phiên bản Driver 4.x dự án dùng. Có thể tổ chức **execution profile** theo nhóm thao tác và **override per-statement** cho đường đặc biệt. Không đặt `default-idempotence = true` trên toàn dịch vụ rồi nghĩ mọi mutation tự an toàn.

### 5.2. Per-statement override

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Duration;

BoundStatement read = findProgress.bind(
        "t1", "u42", "c17", "l03")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofMillis(700))
    .setPageSize(50)
    .setIdempotent(true);
```

`findProgress` là một `PreparedStatement` đã tạo trước. Driver 4 dùng kiểu statement bất biến/trả đối tượng mới với thay đổi, vì vậy phải **giữ kết quả trả về của `set...`**; đừng gọi `read.setTimeout(...)` rồi bỏ giá trị khi code đòi hỏi statement cấu hình mới.

Những câu lệnh có chính sách khác nhau nên được đặt trong các repository method khác nhau; đừng truyền CL hoặc câu CQL tùy ý từ HTTP request.

## 6. Đọc thuần từ Java: idempotent và retry có giới hạn

Đọc trạng thái theo full primary key:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement findProgress = session.prepare("""
    SELECT state, version, updated_at
    FROM progress_by_user_course
    WHERE tenant_id = ?
      AND user_id = ?
      AND course_id = ?
      AND lesson_id = ?
    """);

Row row = session.execute(
    findProgress.bind("t1", "u42", "c17", "l03")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(700))
        .setIdempotent(true)
).one();

if (row == null) {
    // Không có row trong kết quả đọc; đây KHÔNG là timeout.
} else {
    String state = row.getString("state");
    long version = row.getLong("version");
}
```

Với `SELECT` thuần, gửi lại không tạo side effect, nên `setIdempotent(true)` thường phù hợp. Tuy nhiên, driver có retry hay không còn tùy retry policy, exception và thời gian còn lại. Cờ này **không hứa** mọi read luôn được retry.

### 6.1. Read consistency là một phần của đường ghi–đọc

Nếu `write CL = LOCAL_ONE` và `read CL = LOCAL_ONE`, hai lần gọi có thể được phục vụ bởi các replica khác nhau, tạo khả năng đọc bản cũ. Nếu cả write và read dùng `LOCAL_QUORUM` tại cùng DC RF=3, tập replica xác nhận giao nhau, cải thiện một số bảo đảm về độ mới nhưng **không mặc nhiên** tạo isolation, ordering toàn cục hoặc linearizability cho các writer tranh chấp.

Đối với dữ liệu có conflict timestamps, TTL hoặc tombstones, vẫn phải hiểu cách Cassandra hợp nhất phiên bản. Khi API cần read-your-writes xuyên DC, việc chọn `LOCAL_QUORUM` ở hai DC khác nhau không đủ để tuyên bố có một mốc quan sát mới chung.

## 7. Ghi snapshot: cùng câu lệnh chưa chắc an toàn khi retry

Cassandra `UPDATE` thường mang ngữ nghĩa upsert tại hàng có khóa phù hợp:

```sql
UPDATE progress_by_user_course
SET state = 'COMPLETED'
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03';
```

Lặp lại một giá trị nhìn bề ngoài giống no-op. Nhưng các mutation Cassandra có **write timestamp**; nếu mỗi attempt được gán timestamp khác nhau, lần retry muộn có thể thắng cập nhật mới hơn của client khác theo cơ chế last-write-wins. TTL nếu có cũng có thể được làm mới khi thao tác được phát lại.

```text
T0: A muốn state=COMPLETED; lần đầu gửi rồi timeout.
T1: B cập nhật state=REVIEWED tại một timestamp mới hơn.
T2: A gửi lại SET state=COMPLETED như statement mới.
T3: Với timestamp được gán mới, cập nhật cũ của A
    có thể thắng bản REVIEWED của B.
```

Vì vậy “SET cùng giá trị” **không đủ** để tự chứng minh idempotency trong mọi lịch cạnh tranh. Phải quyết định version/ownership/timestamps, TTL và trạng thái nguồn chuẩn.

| Thao tác | Cách xét khi retry |
| --- | --- |
| SELECT theo khóa | Thường idempotent |
| INSERT cùng khóa và payload | Kiểm tra timestamp, TTL, ghi cạnh tranh |
| UPDATE gán giá trị | Không tự động an toàn khi timestamp thay đổi |
| DELETE | Tombstone/timestamp mới có thể ảnh hưởng writer khác |
| UPDATE với TTL | Retry có thể dời hạn hết hiệu lực |
| Counter tăng/giảm | **Không idempotent** |
| LWT CAS theo version | Retry sau kết quả không rõ cần đối soát |
| Logged batch nhiều mutation | Không suy tính an toàn từ chữ “batch”; xét từng mutation |

Nếu nghiệp vụ có thể bảo đảm **single writer**, version và mutation được quản lý nhất quán, có thể chứng minh một mẫu ghi cụ thể là idempotent ở mức driver. Hãy ghi lại giả định đó cạnh method, không dùng cờ theo tên `UPDATE`.

## 8. Counter: không tự retry phép tăng

Một bảng counter CQL:

```sql
CREATE TABLE completed_counts (
    tenant_id text,
    course_id text,
    total counter,
    PRIMARY KEY (tenant_id, course_id)
);

UPDATE completed_counts
SET total = total + 1
WHERE tenant_id = 't1'
  AND course_id = 'c17';
```

Java:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Duration;

PreparedStatement increment = session.prepare("""
    UPDATE completed_counts SET total = total + 1
    WHERE tenant_id = ? AND course_id = ?
    """);

session.execute(
    increment.bind("t1", "c17")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(800))
        .setIdempotent(false)
);
```

Nếu Java timeout khi một số replica đã áp dụng phép tăng, **phát lại như một operation mới có thể tăng hai lần**. `setIdempotent(false)` giúp policy driver tránh một số retry/speculation không an toàn, nhưng không ngăn HTTP client hoặc consumer queue phát lại cùng event.

Với thống kê “mỗi lượt hoàn thành bài tính đúng một lần”, nên có **event ID ổn định, nguồn sự kiện bền vững và cơ chế dedupe/đối soát**. Một counter đơn không tự cung cấp bảo đảm exactly-once qua mạng không ổn định. Nếu cần invariant tài chính hoặc điểm thưởng có giá trị, cần xem xét ledger/nguồn chuẩn với ràng buộc phù hợp.

## 9. Lightweight transactions: ordinary CL và serial CL

**Lightweight transaction (LWT)** thực hiện conditional mutation bằng cơ chế đồng thuận. Dùng khi cần không cho hai request cùng thay một version cũ.

```sql
UPDATE progress_by_user_course
SET state = 'COMPLETED', version = 8
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
IF version = 7;
```

Ví dụ Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement cas = session.prepare("""
    UPDATE progress_by_user_course
    SET state = ?, version = ?
    WHERE tenant_id = ?
      AND user_id = ?
      AND course_id = ?
      AND lesson_id = ?
    IF version = ?
    """);

ResultSet result = session.execute(
    cas.bind("COMPLETED", 8L, "t1", "u42", "c17", "l03", 7L)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(false)
);

Row row = result.one();
if (row == null) throw new IllegalStateException("Missing LWT result");
boolean applied = row.getBoolean("[applied]");
```

Hai thiết lập này không giống nhau:

- `LOCAL_SERIAL`: phạm vi serial consistency cho **pha đồng thuận** LWT.
- `LOCAL_QUORUM`: ordinary consistency của mutation theo semantics và cấu hình liên quan.

`SERIAL`/`LOCAL_SERIAL` không được dùng như một CL thay thế cho mọi lệnh SELECT/UPDATE thông thường. LWT có chi phí nhiều round trip và contention, nên không phải giải pháp mặc định cho mọi ghi cache.

### 9.1. Kết quả `[applied]=false` khác hoàn toàn timeout

| Kết quả quan sát | Diễn giải |
| --- | --- |
| `[applied]=true` | Điều kiện được thỏa và mutation được áp dụng theo LWT |
| `[applied]=false` | Điều kiện không thỏa trong lần xử lý đã được xác nhận; không phải outage |
| Timeout/connection error | **Không rõ** lệnh trước đã áp dụng hay chưa |
| Retry sau timeout trả `[applied]=false` | Có thể do lần đầu **đã áp dụng**; cũng có thể writer khác đổi version |

Ví dụ: request A đã áp dụng version từ 7 lên 8 nhưng mất ACK. A retry, điều kiện `IF version=7` giờ không thỏa; nếu API thấy `false` rồi trả `409 Conflict` ngay, user có thể bị báo “thất bại” dù thao tác ban đầu thành công.

**Giải pháp:** lưu `operationId` ổn định và payload/version đủ để đối soát trong một ranh giới có ý nghĩa; sau timeout đọc lại với freshness phù hợp, so khớp operation ID thay vì chỉ so sánh state. Không đánh dấu mọi LWT là idempotent dựa trên việc lệnh có `IF`.

## 10. Timeout ở nhiều tầng không đồng nghĩa lệnh bị hủy

```mermaid
flowchart TD
  A["HTTP deadline"] --> B["Bulkhead / queue"]
  B --> C["Driver chuẩn bị và gửi"]
  C --> D["Coordinator tìm replica theo CL"]
  D --> E["Replica thực thi và trả ACK"]
  E --> F["Driver nhận reply"]
  F --> G["Mapping / trang tiếp theo / HTTP response"]
```

| Tầng timeout/lỗi | Ý nghĩa |
| --- | --- |
| `BoundStatement.setTimeout` và `basic.request.timeout` | Driver giới hạn thời gian chờ thực thi request |
| `ReadTimeoutException` | Coordinator không đạt điều kiện phản hồi đọc trong thời hạn |
| `WriteTimeoutException` | Không đạt điều kiện xác nhận ghi trong thời hạn; **ghi có thể đã xảy ra** |
| `UnavailableException` | Không có đủ replica cho CL ở thời điểm kiểm tra |
| `DriverTimeoutException` | Client vượt hạn chờ của driver, server vẫn có thể xử lý |
| `AllNodesFailedException` | Driver không thể thực thi qua các node đã thử; xem nguyên nhân cụ thể |
| Overall HTTP deadline | Ngân sách từ khi nhận request tới khi trả response, gồm cả queue, retry, pagination và fallback |

Một `future.cancel(...)` hoặc HTTP client ngắt kết nối **không chứng minh** Cassandra đã dừng mutation. Thời hạn driver là ranh giới **quan sát của client**, không phải hệ thống rollback tất cả replica.

### 10.1. Ngân sách tổng và retry

```text
Deadline HTTP:                  1.000 ms
Validation + mapping/response:    150 ms
Chờ limiter/queue:                50 ms
Datastore budget:                800 ms
  Attempt đầu tiên:            <= 450 ms
  Backoff + jitter:             50-100 ms
  Attempt kế tiếp:              <= thời gian còn lại
Tối đa: 2 attempt, CHỈ khi thao tác retry-safe.
```

Không đặt timeout 800 ms rồi chạy ba attempt và coi tổng vẫn 1 giây. Nếu một query có nhiều page, **mỗi page** có thể tạo thêm request và độ trễ; overall deadline phải bao trùm tất cả.

## 11. Retry policy, idempotency và speculative execution

Driver 4.x cho phép retry policy; một số deployment bật **speculative execution** để giảm tail latency bằng cách gửi thêm attempt khi lệnh chậm. Cả hai có thể tăng số lệnh gửi thực tế cho một logical request.

Nguyên tắc triển khai:

1. Khai báo `setIdempotent(true)` **chỉ khi** đã chứng minh lệnh chạy nhiều lần không gây tác dụng bất lợi.
2. Không mặc định `true` nghĩa “driver bắt buộc retry”, hoặc `false` nghĩa “không tầng nào khác phát lại”.
3. Không bật speculative execution tùy ý cho counter/LWT/mutation không idempotent.
4. Đếm **retry từ driver, service, gateway, HTTP client và consumer**. Retry 3 lần ở nhiều tầng có thể nhân tải.
5. Dùng backoff + jitter, retry budget và deadline tổng; không tiếp tục thử khi cluster đã quá tải.
6. Khi không còn đủ replica đáp ứng CL, chỉ hạ CL nếu **hợp đồng nghiệp vụ cho phép** và báo trạng thái phù hợp.

### 11.1. Ví dụ retry không an toàn

```text
T0: POST hoàn thành bài gửi counter+1.
T1: Cassandra áp dụng mutation nhưng reply mất.
T2: Driver không retry vì setIdempotent(false).
T3: HTTP client thấy 503 và gửi lại toàn bộ POST.
T4: Counter+1 chạy lần nữa.
```

Cờ ở driver **không chặn được retry của HTTP client**. Phải dùng `operationId`/event ID ổn định và khử trùng ở tầng nghiệp vụ. Càng nhiều write side effect, càng cần tách đường ghi chuẩn khỏi cập nhật read model có thể replay.

## 12. Phân loại lỗi theo ý nghĩa, không theo mỗi exception

| Hiện tượng | Nhóm | Hành động |
| --- | --- | --- |
| SELECT trả 0 row | Kết quả dữ liệu hợp lệ | Trả not-found/rỗng theo hợp đồng |
| LWT `[applied]=false` | Conflict/điều kiện không thỏa | Không báo cluster down; đối soát nếu có retry trước đó |
| `ReadTimeoutException` | Read chưa đáp ứng CL trong hạn | Có thể retry SELECT idempotent nếu còn deadline |
| `WriteTimeoutException` | Ghi **chưa rõ kết quả** | Không retry mutation không idempotent; tra cứu trạng thái |
| `UnavailableException` | Thiếu replica theo CL | Điều tra topology/CL; không hạ CL âm thầm |
| `AllNodesFailedException` | Không tìm được node đáp ứng qua các lượt thử | Kiểm tra network, credentials, TLS, topology và retry load |
| `InvalidQueryException` | Schema/query không hợp lệ | Sửa code/migration; retry vô hạn là sai |
| Authorization/authentication error | Quyền/credential | Sửa cấu hình, không lộ secret |
| Overloaded/busy | Datastore hoặc client quá tải | Bulkhead, backoff, load shedding |
| Timeout overall | Hết ngân sách request | Dừng attempt mới, trả mã lỗi/unknown outcome tương ứng |

Với API công khai, không trả nguyên văn CQL chứa dữ liệu nhạy cảm, địa chỉ node hay stack trace. Phân loại qua **exception type và metadata** theo phiên bản driver, không parse chuỗi thông báo. Không biến timeout ghi thành `NOT_FOUND` chỉ vì client chưa nhận được `ResultSet`.

## 13. Thiết kế repository Java với policy riêng từng thao tác

Có thể giữ prepared statements dùng chung, rồi cấu hình `BoundStatement` cho mỗi lời gọi:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;
import java.util.Optional;

record ProgressSnapshot(String state, long version) {}

final class ProgressRepository {
    private final CqlSession session;
    private final PreparedStatement findByKey;
    private final PreparedStatement compareAndSet;

    ProgressRepository(CqlSession session) {
        this.session = session;
        this.findByKey = session.prepare("""
            SELECT state, version FROM progress_by_user_course
            WHERE tenant_id=? AND user_id=? AND course_id=? AND lesson_id=?
            """);
        this.compareAndSet = session.prepare("""
            UPDATE progress_by_user_course SET state=?, version=?
            WHERE tenant_id=? AND user_id=? AND course_id=? AND lesson_id=?
            IF version=?
            """);
    }

    Optional<ProgressSnapshot> find(
            String tenant, String user, String course, String lesson) {
        Row row = session.execute(
            findByKey.bind(tenant, user, course, lesson)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setTimeout(Duration.ofMillis(700))
                .setIdempotent(true)
        ).one();
        return row == null ? Optional.empty()
            : Optional.of(new ProgressSnapshot(
                row.getString("state"), row.getLong("version")));
    }

    boolean completeIfVersion(
            String tenant, String user, String course, String lesson,
            long expectedVersion) {
        ResultSet rs = session.execute(
            compareAndSet.bind(
                "COMPLETED", expectedVersion + 1,
                tenant, user, course, lesson, expectedVersion)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
                .setTimeout(Duration.ofSeconds(2))
                .setIdempotent(false)
        );
        Row row = rs.one();
        if (row == null) throw new IllegalStateException("Missing LWT result");
        return row.getBoolean("[applied]");
    }
}
```

**Giới hạn của mẫu:** `completeIfVersion` trả `true/false` chỉ khi nhận **response hợp lệ**. Nếu timeout, nó ném exception; service cần một nhánh `UNKNOWN_OUTCOME` để đối soát. Ví dụ chưa lưu operation ID, nên **chưa đủ để tự động khẳng định retry sau timeout chính là thao tác cũ**. Không bắt mọi exception rồi trả `false`.

## 14. Paging và deadline toàn request

Một query đọc hoạt động theo tháng có thể có nhiều page:

```sql
SELECT event_id, occurred_at, event_type
FROM events_by_user_month
WHERE tenant_id=? AND user_id=? AND event_month=?;
```

Java Driver 4.x hỗ trợ `AsyncResultSet` để đọc page theo yêu cầu:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import java.util.concurrent.TimeUnit;

// eventsByMonth là PreparedStatement phù hợp với partition key.
AsyncResultSet page = session.executeAsync(
    eventsByMonth.bind("t1", "u42", "2026-11")
        .setPageSize(100)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
        .setTimeout(java.time.Duration.ofMillis(500))
        .setIdempotent(true)
).toCompletableFuture().get(700, TimeUnit.MILLISECONDS);

for (var row : page.currentPage()) {
    // Ánh xạ DTO chỉ cho page hiện tại.
}
if (page.hasMorePages()) {
    // fetchNextPage() khi client cần và overall deadline còn.
}
```

`setPageSize(100)` **không** là “query chỉ đọc 100 hàng”; mỗi lần fetch thêm tạo công việc và độ trễ. `get(700 ms)` ở Java chỉ giới hạn thời gian đợi một completion của phía caller, **không** chứng minh server dừng tính toán.

Paging state phải được dùng đúng cùng query, schema/tenant và cơ chế driver; không để client tự sửa trạng thái hoặc dùng token từ tenant khác. Phân trang xuyên các lần ghi/xóa **không** tạo snapshot bất biến.

## 15. Batch, multi-partition và dữ liệu xuyên nhiều kho

Cassandra hỗ trợ `BEGIN BATCH ... APPLY BATCH` cùng các dạng logged/unlogged batch, nhưng không có nghĩa một batch **trở thành transaction SQL với isolation đầy đủ** hoặc transaction xuyên MongoDB, Redis, Cassandra và Neo4j.

- **Cùng partition:** nhóm mutation có thể hợp lý, nhưng vẫn xét kích thước, consistency, timeout.
- **Logged batch nhiều partition:** có cơ chế bảo đảm atomicity của các mutation trong phạm vi được hỗ trợ và chi phí batchlog; **không** cung cấp isolation như một transaction RDBMS.
- **Unlogged batch nhiều partition:** không dùng làm công cụ tăng tốc cho mọi thao tác; có thể tăng coordinator fan-out.
- **Counter batch:** mutation tăng vẫn không idempotent khi phát lại.
- **Timeout batch:** kết quả tại client chưa rõ, không thể coi mọi mutation đã rollback.

Nếu cập nhật tiến độ ở một nguồn chuẩn rồi chiếu sang Redis cache, Cassandra activity feed và Neo4j graph, nên dùng **outbox bền vững + event ID + version**, consumer có replay/dedup/đối soát. `setIdempotent(true)` trong Cassandra driver không làm toàn workflow xuyên kho trở nên exactly-once.


## 16. Ma trận sự cố: replica chậm, timeout và LWT chưa rõ kết quả

Khi thiết kế CL và retry, hãy thử suy luận **một lịch sự cố cụ thể** thay vì chỉ hỏi “mức nhất quán nào tốt nhất?”.

| Sự cố | CL / đặc tính | Java có thể quan sát | Điều không nên suy ra |
| --- | --- | --- | --- |
| Một replica dc1 chậm, hai replica khác khỏe | RF=3, `LOCAL_QUORUM` | Có thể nhận phản hồi từ hai replica, request thành công | Replica thứ ba chắc chắn đã bắt kịp |
| Hai replica dc1 không thể liên hệ | RF=3, `LOCAL_QUORUM` | `Unavailable` hoặc timeout | Phải tự giảm thành `LOCAL_ONE` để thành công |
| Một số replica ghi thành công nhưng ACK không đủ | Ghi CL cao hơn số ACK nhận được | `WriteTimeoutException` | **Mọi replica đã rollback** |
| Ghi ở dc1, đọc ngay ở dc2 | Write `LOCAL_QUORUM` dc1, read `LOCAL_ONE` dc2 | Có thể thấy trạng thái cũ | Write tại dc1 đã thất bại |
| LWT áp dụng rồi mất reply | `LOCAL_SERIAL` + ordinary CL | Driver timeout; retry thấy `[applied]=false` | Lần đầu chưa từng chạy |
| Counter ghi rồi timeout | `total = total + 1`, non-idempotent | Không có ACK rõ | Gửi lại không gây cộng đôi |
| SELECT thuần trả timeout | `setIdempotent(true)` | Exception, có thể retry theo policy | Retry luôn an toàn về **tải** trên cluster |
| Speculative SELECT đến node khác | Read idempotent + speculative policy | Latency có thể cải thiện | Speculative attempt không tiêu thêm tài nguyên |
| Đọc partition có nhiều tombstone | Đã đủ partition key | p99/read timeout vẫn tăng | Chỉ cần đổi CL, không cần sửa model/TTL |
| Một node từ chối câu query sai | CQL invalid | `InvalidQueryException` | Retry sẽ làm schema tự đúng |
| Consumer áp event version 7 sau version 8 | Write snapshot vào read model | Có nguy cơ ghi lùi | Cassandra tự hiểu thứ tự version nghiệp vụ |

**Hướng giải quyết:** tách lỗi thiếu quorum, lỗi timeout chờ, kết quả điều kiện và xung đột nghiệp vụ; mỗi loại có phản ứng riêng. Khi write có kết quả chưa rõ, ưu tiên **đối soát bằng khóa ổn định, operation ID và trạng thái có version**, không gửi lại các mutation có tác dụng lặp.

### 16.1. Nhận biết unknown outcome và trạng thái mâu thuẫn

Ví dụ đường ghi:

```text
POST /progress/complete
  operationId=op-900, expectedVersion=7
      |
      v
Cassandra LWT -> coordinator áp dụng thay đổi lên version=8
      |
      X  response bị mất, Java timeout
      |
Java không biết chắc lệnh đã áp dụng.
```

Một chính sách xử lý có thể là:

1. Giữ nguyên `operationId=op-900`, không sinh ID mới khi retry.
2. Ghi nhận kết quả `UNKNOWN_OUTCOME`, thay vì trả `NOT_FOUND` hoặc “không áp dụng” chắc chắn.
3. Đọc lại từ nguồn có độ mới phù hợp; kiểm tra `state`, `version` và dấu `operationId` đã lưu trong cùng mutation nếu schema hỗ trợ.
4. Nếu đúng ý định và đúng operation ID, trả kết quả đã thực hiện; nếu là tác giả khác thì trả conflict hoặc cho workflow reconcile.
5. Nếu còn mơ hồ hoặc nguồn đang không phục vụ, giữ trạng thái cần kiểm tra tiếp, không tạo mutation nguy hiểm.

Một lượt đọc lại **chỉ có `state=COMPLETED`** chưa đủ để chứng minh đây là thao tác của caller: một client khác cũng có thể đã đặt state như vậy. Nếu nghiệp vụ yêu cầu idempotency xuyên HTTP retry, cần chứng cứ tác giả/operation/payload hash.

## 17. Observability: theo dõi CL, retry và chi phí thực thay vì chỉ request 5xx

Các chỉ số cần được tách theo **datastore, operation, CL và DC**, nhưng tránh thêm nhãn high-cardinality `userId` hoặc `eventId` trực tiếp vào metrics.

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `requestLatency p50/p95/p99` theo operation/CL | LWT có chậm hơn read không; vấn đề tập trung DC nào? |
| `ReadTimeoutException` / `WriteTimeoutException` | Request nào không đạt mức phản hồi trong hạn? |
| `UnavailableException` | Có thiếu replica sống hoặc sai RF/CL? |
| `DriverTimeoutException` / pool wait | Driver/client chậm vì network, queue hay server? |
| `retries` và `retryBudgetExhausted` | Số request thực tế có bị nhân lên do nhiều tầng retry? |
| `speculativeExecutions` | Có gửi thêm read attempts, có giảm p99 hay tăng overload? |
| `LWT applied=false rate`, `LWT latency` | Có contention/version conflict cao? |
| `unknownWriteOutcomes` / `reconciliationCompleted` | Có bao nhiêu write chưa xác định, đã giải quyết được chưa? |
| `inFlight`, `queueDepth`, `poolAcquireWait` | Bulkhead/driver queue có đang đầy? |
| `tombstonesScanned` / compaction backlog | Read timeout có do dữ liệu TTL/xóa tích tụ? |
| `pagesFetchedPerRequest` / `fullRequestDuration` | API duyệt nhiều page hơn ngân sách dự kiến? |
| `sourceCheckpoint` / read model lag | Cassandra projection có mới bằng nguồn chuẩn không? |

### 17.1. Không sửa mọi triệu chứng bằng cách tăng timeout

Nếu p99 đọc tăng vì một partition quá lớn, tăng timeout có thể làm request giữ connection/thread lâu hơn và tích tụ in-flight, khiến hệ tệ thêm. Nếu timeout tăng khi một replica chết, điều tra topology, retry policy và CL. Nếu LWT thường `[applied]=false` do nhiều writers tranh cùng khóa, cần điều chỉnh cách phân vùng quyền ghi hoặc quy tắc version, không chỉ đổi timeout.

Một chu kỳ vận hành hợp lý:

1. Đo latency và lỗi riêng cho **read, snapshot write, counter, LWT**.
2. Xác định HTTP deadline và phần thời gian dự phòng mapping/response.
3. Chọn timeout statement sao cho còn chỗ cho queue và retry **khi có thể retry**.
4. Giới hạn in-flight và queue; tránh lệnh kéo dài đẩy sập pool Java.
5. Chỉ bật speculative execution ở những read idempotent có bằng chứng lợi ích.
6. Test trong lúc mất replica, read model lag và hot partition.
7. Đặt cảnh báo về unknown outcomes và tỷ lệ thành công của đối soát.

### 17.2. Ghi log có correlation ID nhưng không lộ dữ liệu

Nên log `requestId` hoặc `operationId` theo cơ chế được kiểm soát, loại operation, CL, thời hạn và loại exception. Không log raw credentials, token, thông tin cá nhân, CQL được điền đủ tham số nhạy cảm hoặc nguyên văn toàn bộ lỗi driver ra client.

## 18. Kiểm thử tích hợp và fault injection trên Cassandra thật

Mock throw exception giúp kiểm thử nhánh `catch`, nhưng không chứng minh khi timeout Cassandra đã áp dụng bao nhiêu replica hoặc một DC đã đồng bộ tới đâu. Nên có môi trường lab riêng với RF, phiên bản, topology và khối lượng dữ liệu tương ứng.

| Kịch bản | Thiết lập kiểm thử | Kỳ vọng |
| --- | --- | --- |
| RF=3, mất một replica | Dừng một replica trong lab | `LOCAL_QUORUM` vẫn có thể đáp ứng nếu hai replica còn khỏe |
| RF=3, mất hai replica | Cô lập hai replica | `LOCAL_QUORUM` không đạt; không fallback yếu hơn khi không được phép |
| Cross-DC replication lag | Ghi local, đọc từ DC khác khi dữ liệu chưa theo kịp | Không tuyên bố read-your-writes xuyên DC nếu chưa có bảo đảm |
| Counter bị gửi hai lần | Replay cùng event ID | Phơi bày nguy cơ double increment; policy có dedupe/reconcile |
| LWT áp dụng rồi mất response | Gây mất ACK có kiểm soát | Retry có thể `[applied]=false`, service đối soát đúng |
| Một writer cũ retry sau writer mới | Cố định thứ tự hai thay đổi | Không ghi lùi trạng thái nghiệp vụ |
| SELECT có speculative execution | Bật ở scope giới hạn | Đo thêm attempt, tải và cải thiện/thoái hóa p99 |
| Query nhiều page | Partition lớn có nhiều kết quả | Overall deadline và số page tối đa thực sự được áp dụng |
| Tombstones nhiều do TTL | Tạo/xóa nhiều row trong partition lab | Phân biệt read amplification với lỗi CL |
| Hot partition | Dồn một tỷ lệ lớn QPS lên cùng partition key | Giới hạn tải, cảnh báo p99, không để cạn pool |
| Read model và source lệch version | Event v8 rồi v7 đến trễ | Consumer từ chối áp version cũ |
| Network timeout sau mutation | Chặn response giữa coordinator và Java | Không báo thất bại chắc chắn; có trạng thái unknown outcome |

**Không chạy fault injection trên production** để kiểm chứng bài học. Những test có mất ACK cần ghi rõ thời điểm, replica nào đã nhận mutation, phản hồi coordinator và nội dung đối soát. Một lần chạy không thấy dữ liệu mất **không chứng minh** mọi timeout đều an toàn.

### 18.1. Test logic version chỉ là một nửa bài toán

```java
record ProgressEvent(
    String eventId,
    long version,
    String state
) {}

static boolean shouldApply(long currentVersion, ProgressEvent incoming) {
    return incoming.version() > currentVersion;
}

// Minh họa điều kiện version tăng đơn điệu:
assert shouldApply(7, new ProgressEvent("e900", 8, "COMPLETED"));
assert !shouldApply(8, new ProgressEvent("e899", 7, "IN_PROGRESS"));
```

Đây là kiểm tra logic Java, **chưa bảo đảm atomicity của đọc–sửa–ghi trong Cassandra** khi nhiều worker cùng cập nhật. Nếu cần tránh hai writer cùng đọc version 7 rồi ghi đè nhau, phải dùng LWT, một single-writer per key, hoặc cơ chế quyền sở hữu/phiên bản được thiết kế đầy đủ.

## 19. Bài tập: API tiến độ, bộ đếm và hoạt động mới nhất

Một hệ thống học tập có Cassandra RF=3 tại `dc1`, Redis cache cho dashboard, MongoDB lưu hồ sơ/outbox ở một luồng khác và Neo4j hỗ trợ gợi ý. Các use case:

- `GET /tenants/t1/users/u42/courses/c17/lessons/l03`: đọc state/version.
- `POST /tenants/t1/users/u42/courses/c17/lessons/l03/complete`: đổi sang COMPLETED khi expectedVersion=7.
- `POST /courses/c17/completions/counter`: nhận event ID và cộng một lượt hoàn thành.
- `GET /users/u42/activity?month=2026-11`: đọc 20 event mới nhất trong partition tháng.

Một sự cố xảy ra: LWT complete **có thể đã áp dụng** nhưng Java timeout, người dùng bấm lại; counter được consumer phát lại hai lần; dashboard đọc từ replica ở DC khác hiển thị version cũ.

### 19.1. Câu hỏi thực hành

1. Với RF=3, vì sao `LOCAL_QUORUM` cần 2 replica tại dc1? Một replica chết thì điều gì có thể xảy ra?
2. Phân biệt ordinary CL `LOCAL_QUORUM` với serial CL `LOCAL_SERIAL` trong một `IF version=?`.
3. Viết `PreparedStatement` cho SELECT theo full primary key; đặt timeout và idempotency phù hợp.
4. Vì sao không đánh dấu `counter increment` là idempotent chỉ vì consumer có thể nhận duplicate message?
5. Khi timeout sau write, tại sao “gửi lại vì chắc chắn chưa ghi” là kết luận sai?
6. Khi retry LWT nhận `[applied]=false`, làm sao phân biệt thao tác của chính request trước với writer khác?
7. Nếu writer B đặt `REVIEWED` rồi writer A retry `COMPLETED` với timestamp mới, trạng thái có thể bị thay đổi thế nào?
8. Với HTTP deadline 1 giây, hai lượt thử mỗi lượt 800 ms có phù hợp không?
9. Khi nào `LOCAL_ONE` chấp nhận được, khi nào hạ từ `LOCAL_QUORUM` là thay đổi tính đúng đắn?
10. Có nên bật speculative execution cho SELECT? Vì sao không bật tùy ý cho counter?
11. `setPageSize(20)` có tự bảo đảm chỉ đọc 20 hàng toàn API và chỉ chờ một lần không?
12. Khi Cassandra read model trễ sau MongoDB outbox, version/checkpoint nào giúp nhận diện stale data?
13. Đặt fault injection nào để kiểm tra lost ACK, mất replica, hot partition và LWT contention?
14. Tạo bảng policy theo operation ghi rõ CL, timeout, idempotency, retry và đường đối soát.

### 19.2. Gợi ý đối chiếu

- Dùng **full partition key** và `PreparedStatement` cho point read. Đọc thuần thường `setIdempotent(true)`; write phải phân tích timestamps, TTL và cạnh tranh.
- `LOCAL_QUORUM` RF=3 yêu cầu hai replica tại DC cục bộ. CL cao hơn có thể giảm cửa sổ đọc cũ nhưng giảm availability khi replica lỗi.
- LWT cần serial CL cho pha đồng thuận; `[applied]` là kết quả điều kiện, timeout là unknown outcome.
- Counter có nguy cơ cộng đôi khi retry; event ID ổn định và nguồn chuẩn/replay là cách xử lý ở cấp nghiệp vụ.
- Retry phải nằm trong **overall deadline**, tránh driver + gateway + consumer cùng khuếch đại attempts.
- Dùng version và `operationId` để đối soát; không lấy sự tồn tại của `state=COMPLETED` làm chứng cứ duy nhất.
- Tách metric của Cassandra read model khỏi Redis cache lag và luồng MongoDB outbox; không đồng nhất một ACK của Cassandra với transaction đa kho.

## 20. Checklist trước khi phát hành

1. **Intent:** thao tác là read, snapshot write, counter, LWT hay batch? Side effect nếu gửi lại là gì?
2. **Partition:** truy vấn có full partition key và clustering phù hợp, tránh `ALLOW FILTERING` không kiểm soát?
3. **Replication:** RF, DC cục bộ, topology và replica health đã được xác nhận?
4. **CL:** chính sách `LOCAL_ONE`/`LOCAL_QUORUM`/khác có ghi theo operation và freshness SLO?
5. **Serial CL:** LWT dùng `SERIAL`/`LOCAL_SERIAL` theo đúng scope và yêu cầu?
6. **Timeout:** driver timeout, coordinator read/write timeout và HTTP deadline có được phân biệt?
7. **Idempotency:** đã xét timestamp, TTL, DELETE, counter, CAS và mutation có side effect ngoài DB?
8. **Retry:** driver, service, gateway và consumer có retry budget tổng, backoff/jitter?
9. **Speculation:** chỉ bật cho thao tác đã chứng minh an toàn; có metrics tải phát sinh?
10. **Unknown outcome:** sau write timeout có `operationId` và cách đối soát đủ mới?
11. **Result:** đã phân biệt SELECT 0 row, LWT `[applied]=false` và driver exception?
12. **Paging:** page size, max rows, overall deadline và paging-state tenant binding có rõ?
13. **Availability:** có chính sách degraded/fallback được phê duyệt, không hạ CL âm thầm?
14. **Data lifecycle:** TTL, tombstone, compaction, repair và event replay ảnh hưởng freshness thế nào?
15. **Observability:** p95/p99, retry, speculation, unavailable, unknown writes, LWT conflict và lag có được đo?
16. **Testing:** đã test RF thật, mất replica, mất ACK, cạnh tranh phiên bản và duplicate events?
17. **Security:** tenant lấy từ auth context, query bound parameters, log không lộ bí mật?
18. **Multi-store:** có phân biệt Cassandra commit với cập nhật Redis/MongoDB/Neo4j không?

## 21. Kết luận

**Consistency level, timeout và idempotency là ba lớp bảo vệ bổ trợ, không thể hoán đổi.** Mức nhất quán định nghĩa yêu cầu phản hồi replica; timeout cho biết client/coordinator đã chờ bao lâu; idempotency trả lời liệu gửi lại cùng thao tác có gây hiệu ứng nghiệp vụ lặp hay không. Một `WriteTimeoutException` **không chứng minh** mutation đã rollback; một `LOCAL_QUORUM` read không thay thế thiết kế partition đúng; một `setIdempotent(true)` không biến phép tăng counter thành chính xác khi replay.

Trong ứng dụng Java, hãy **gắn chính sách riêng cho mỗi thao tác Cassandra**: `SELECT` thuần thường có thể retry; snapshot write phải xét timestamps/TTL/version; counter không được retry mù; LWT cần serial consistency và đối soát khi timeout. Khi tích hợp MongoDB, Redis và Neo4j, chính sách CL của Cassandra vẫn không tạo transaction xuyên nhiều datastore. Muốn giữ kết quả nghiệp vụ đúng trong sự cố, cần định danh sự kiện/operation ổn định, nguồn chuẩn, mô hình retry có ngân sách và quá trình khôi phục/đối soát có thể kiểm tra.

### Tài liệu tham khảo định hướng

- Apache Cassandra — Tài liệu chính thức về replication, consistency, data modeling và CQL: https://cassandra.apache.org/doc/latest/
- Apache Cassandra — CQL reference (conditional mutations và các mức consistency): https://cassandra.apache.org/doc/latest/cassandra/developing/cql/
- Apache Cassandra Java Driver — Tài liệu các phiên bản do Apache duy trì: https://apache.github.io/cassandra-java-driver/
- Java Driver 4.17 (namespace `com.datastax.oss.driver.api`): https://docs.datastax.com/en/developer/java-driver/4.17/
- Apache Cassandra — Tài liệu vận hành, repair và quan sát: https://cassandra.apache.org/doc/latest/cassandra/managing/
