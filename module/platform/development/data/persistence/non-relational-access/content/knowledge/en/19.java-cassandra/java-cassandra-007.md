# Xử lý kết quả điều kiện IF và trường hợp điều kiện không được áp dụng

## 1. Vì sao `IF NOT EXISTS` trả về `false` không nhất thiết là lỗi?

Giả sử hai tiến trình Java đồng thời cố gắng tạo cùng một bản ghi đăng ký tên người dùng `alice`. Cả hai gửi lệnh:

~~~sql
INSERT INTO commerce.username_claims (
    tenant_id, username_canonical, owner_id, request_id
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
~~~

Nếu lệnh được thực thi như một **lightweight transaction (LWT)** hợp lệ, một yêu cầu có thể nhận kết quả điều kiện được áp dụng, còn yêu cầu khác nhận **`[applied] = false`**. Kết quả `false` là một **kết quả nghiệp vụ có cấu trúc**: điều kiện cần để thay đổi dữ liệu **không thỏa tại thời điểm Cassandra phân xử**. Nó khác hoàn toàn với lỗi mạng, `WriteTimeoutException` hay một ứng dụng Java giải mã sai dữ liệu.

Điểm thường gây lỗi là xử lý mọi kết quả không phải `true` như “Cassandra down”, “ghi thất bại chắc chắn”, hoặc “chỉ cần retry cùng lệnh cho tới khi thành công”. Cách làm này có thể tạo vòng retry vô ích, báo nhầm HTTP 500, tranh chấp LWT và mất cơ hội phân biệt **retry cùng request** với **đối thủ thực sự**.

Bài thuộc chương **Java và Cassandra**, trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát ứng dụng Java truy cập các mô hình lưu trữ NoSQL (document, key-value, wide-column, graph) bằng MongoDB, Redis, Cassandra và Neo4j, gồm driver, đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Chủ đề trực tiếp của bài là **xử lý kết quả CQL `IF` bằng Java Driver và xử lý đúng trường hợp điều kiện không được áp dụng**.

Sau bài học, bạn có thể:

1. Phân biệt `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, `IF EXISTS` và ghi bình thường.
2. Hiểu `[applied] = true/false` và lý do **false không đồng nghĩa exception, duplicate request, hay chắc chắn đã có một bản ghi cuối cùng**.
3. Dùng `ResultSet.wasApplied()` của Cassandra Java Driver 4.x để quyết định nhánh xử lý.
4. Phân loại **new claim / retry cùng request / conflict khác chủ / stale version / kết quả chưa rõ**.
5. Chọn regular consistency và serial consistency cho LWT, hiểu giới hạn multi-DC và nhiều partition.
6. Xử lý timeout, retry, race và dữ liệu sau điều kiện thất bại mà không làm sai bất biến.
7. Viết integration test cạnh tranh và fault injection thay vì chỉ mock một `boolean`.

> **Nguyên tắc:** `false` từ một LWT đã trả phản hồi hợp lệ nghĩa là **lệnh điều kiện này không được áp dụng**. Nếu không nhận phản hồi vì timeout hoặc kết nối bị mất, **không được tự suy ra false**.

## 2. Bức tranh tổng quát: điều kiện nằm ở đâu?

### 2.1. Đọc-kiểm-tra-ghi ở client không tạo ra tính nguyên tử

Anti-pattern quen thuộc:

~~~text
Worker A: SELECT username=alice  -> không có row
Worker B: SELECT username=alice  -> không có row
Worker A: INSERT owner=A         -> thành công
Worker B: INSERT owner=B         -> thành công/ghi đè theo mô hình upsert
~~~

Cassandra `INSERT` thông thường có semantics **upsert** theo khóa và metadata ghi: nó không tự khóa row lại để đảm bảo “chỉ tiến trình đầu tiên được sở hữu tên”. Đọc trước không ngăn một writer khác xuất hiện giữa hai bước.

Với `IF NOT EXISTS`:

~~~mermaid
sequenceDiagram
    participant A as Java worker A
    participant C as Cassandra (LWT)
    participant B as Java worker B
    A->>C: INSERT key=alice, owner=A IF NOT EXISTS
    B->>C: INSERT key=alice, owner=B IF NOT EXISTS
    Note over C: LWT phân xử điều kiện trên cùng khóa/phạm vi
    C-->>A: [applied] = true (ví dụ A thắng)
    C-->>B: [applied] = false
    A->>A: Claim mới được tạo
    B->>B: Đọc/đối chiếu owner và request
~~~

Thứ tự ai thắng không được quyết định bởi việc yêu cầu HTTP nào đến sớm hơn một chút. Cần để Cassandra phân xử trong **phạm vi LWT phù hợp**, và caller phải hiểu cả nhánh thua.

### 2.2. Điều kiện `IF` dùng cho trường hợp nào?

| CQL | Điều kiện được đánh giá | Mục tiêu nghiệp vụ thường gặp |
|---|---|---|
| `INSERT ... IF NOT EXISTS` | Bản ghi đích chưa tồn tại theo khóa điều kiện | Claim username, dedup một business key |
| `UPDATE ... IF version = ?` | Giá trị hiện tại đáp ứng expected version | Optimistic concurrency, tránh lost update |
| `UPDATE ... IF status = ? AND version = ?` | Nhiều tiền điều kiện cùng đúng | Chuyển trạng thái có bảo vệ |
| `UPDATE ... IF EXISTS` | Bản ghi tương ứng hiện tồn tại | Không cho `UPDATE` tạo row mới ngoài ý muốn |
| `DELETE ... IF EXISTS` | Bản ghi tồn tại | Phân biệt xóa thành công với đã vắng mặt |
| `DELETE ... IF owner_id = ?` | Bản ghi do đúng owner kiểm soát | Giải phóng có điều kiện thay vì xóa nhầm |

Không phải mọi dạng CQL hoặc kiểu bảng đều hỗ trợ mọi `IF`. Các bảng counter, thao tác trên nhiều partition và cách kết hợp điều kiện có ràng buộc riêng; thiết kế phải dựa trên phiên bản Cassandra và semantics LWT thật, không suy từ SQL transaction thông thường.

### 2.3. Vì sao không dùng LWT cho tất cả các lệnh?

Ghi bình thường trong Cassandra tối ưu cho throughput phân tán. LWT phải thực hiện **nhiều vòng trao đổi/đồng thuận hơn** để phân xử điều kiện. Với một khóa rất nóng, các contender còn gây tranh chấp, tăng tail latency và số lần retry.

Nên dành `IF` cho **bất biến cần so sánh/claim trên một khóa phù hợp**. Nếu chỉ muốn ghi telemetry độc lập theo event ID và chấp nhận upsert/idempotency theo primary key, LWT có thể là chi phí không cần thiết. Nếu cần tồn kho nhiều mặt hàng cùng commit như giao dịch ACID, một LWT đơn row không tự đủ.

## 3. Chuẩn bị mô hình dữ liệu để hiểu kết quả điều kiện

### 3.1. Keyspace và bảng minh họa

Ví dụ sử dụng Cassandra cluster thử với `NetworkTopologyStrategy`; tên datacenter phải khớp topology thực.

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
}
AND durable_writes = true;

CREATE TABLE IF NOT EXISTS commerce.username_claims (
    tenant_id uuid,
    username_canonical text,
    owner_id uuid,
    request_id uuid,
    created_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, username_canonical))
);
~~~

`(tenant_id, username_canonical)` là **partition key tổng hợp**; mọi contender cho cùng tên trong tenant phải dùng chính xác cùng cách chuẩn hóa username và cùng tenant. Nếu hai service dùng `Alice` và `alice` nhưng nghiệp vụ xem chúng giống nhau, một LWT ở hai khóa khác nhau **không** bảo vệ uniqueness. Chuẩn hóa/canonicalization phải là hợp đồng chung.

`owner_id` biểu thị thực thể đang sở hữu tên, `request_id` biểu thị yêu cầu tạo claim đã được chấp nhận, `version` hỗ trợ cập nhật có điều kiện sau đó. Không dùng địa chỉ email, mật khẩu hoặc access token trực tiếp làm thành phần khóa chỉ để dễ tra cứu; cân nhắc riêng quyền riêng tư và log.

### 3.2. Một request tạo claim

~~~sql
INSERT INTO commerce.username_claims (
    tenant_id,
    username_canonical,
    owner_id,
    request_id,
    created_at,
    version
) VALUES (
    11111111-1111-4111-8111-111111111111,
    'alice',
    22222222-2222-4222-8222-222222222222,
    33333333-3333-4333-8333-333333333333,
    '2026-11-29T09:00:00Z',
    1
) IF NOT EXISTS;
~~~

Nếu chưa có row, coordinator điều phối LWT để tạo claim. CQL có thể trả một kết quả dạng:

~~~text
 [applied]
-----------
      True
~~~

Gửi lại yêu cầu với cùng partition key sau khi row đã tồn tại sẽ nhận kết quả điều kiện không được áp dụng, chẳng hạn:

~~~text
 [applied] | owner_id | request_id | version | ...
-----------+----------+------------+---------+----
     False | ...      | ...        | 1       | ...
~~~

**Cảnh báo về format:** CQL tooling và các dạng `IF` có thể trả những cột hiện tại khác nhau trong nhánh thất bại. Bảng trên chỉ là minh họa, không phải một schema kết quả cứng cho mọi câu lệnh/phiên bản. Cách ổn định nhất để quyết định điều kiện có áp dụng hay không trong Java Driver là **`ResultSet.wasApplied()`**; nếu cần phân loại owner/version, dùng dữ liệu có khả năng kiểm tra được hoặc một bước đọc có consistency phù hợp.

### 3.3. Một request cập nhật với expected version

~~~sql
UPDATE commerce.username_claims
SET owner_id = ?,
    request_id = ?,
    version = ?
WHERE tenant_id = ?
  AND username_canonical = ?
IF version = ?;
~~~

Ví dụ caller gửi `expectedVersion=3`, `newVersion=4`. Nếu row hiện có version 3 tại thời điểm LWT phân xử, `[applied]=true` và update được áp dụng. Nếu một writer khác đã chuyển lên version 4, `[applied]=false`, lệnh của caller không ghi đè.

Không tách thành:

~~~text
SELECT version=3
UPDATE ... version=4   (không IF)
~~~

vì giữa hai thao tác, người khác có thể sửa cùng khóa. `IF version = ?` mới đưa tiền điều kiện vào cùng primitive phân xử với mutation.

## 4. Ba trạng thái phải phân biệt: applied, not applied, unknown

### 4.1. Nhánh 1: `[applied] = true`

Khi Java Driver nhận kết quả LWT hợp lệ với `wasApplied() = true`:

- Tiền điều kiện đã được Cassandra chấp nhận trong phạm vi thao tác.
- Mutation của **lệnh IF này** đã được áp dụng theo semantics của Cassandra và mức nhất quán của thao tác.
- Caller có thể chuyển sang bước sau trong workflow, nhưng phải xét thêm hiệu ứng ngoài Cassandra và ranh giới transaction.

**Không suy ra** rằng profile MongoDB, cache Redis, projection Neo4j hoặc sự kiện bên ngoài cũng đã commit. Một LWT trên `username_claims` không tự tạo transaction xuyên các kho.

### 4.2. Nhánh 2: `[applied] = false`

Khi `wasApplied() = false`:

- Tiền điều kiện **không thỏa** tại thời điểm thao tác được phân xử.
- Mutation được gắn với lệnh điều kiện ấy **không được áp dụng**.
- Đây là kết quả hợp lệ của một request có điều kiện, không tự là lỗi hạ tầng.

Nhưng **false không nói toàn bộ nguyên nhân nghiệp vụ**. Với `IF NOT EXISTS`, có thể là:

1. Một request **trước đó của chính caller** đã tạo thành công row, rồi phản hồi bị mất; lần retry thấy row.
2. Một caller **khác** đã claim khóa đó: đây là conflict thật.
3. Một record từ đời dữ liệu cũ còn tồn tại theo key/schema hiện tại.
4. Hai request cùng khóa đang cạnh tranh: lệnh thua nhưng owner có thể tiếp tục đổi trạng thái.

Với `IF version = 3`, false có thể do version đã thành 4, row không còn tồn tại, hoặc dữ liệu không đúng schema/trạng thái mong đợi. Cần đọc/đối chiếu để xác định hướng xử lý.

### 4.3. Nhánh 3: lỗi/timeout và kết quả **chưa rõ**

Nếu request gặp `WriteTimeoutException`, mất kết nối sau khi gửi lệnh, driver timeout hoặc một failure khác mà chưa chứng minh thao tác chưa thực thi, **kết quả không được suy thành `false`**.

~~~mermaid
flowchart TD
    A["Java gửi CQL IF ..."]
    B{"Nhận phản hồi LWT hợp lệ?"}
    C{"wasApplied()?"}
    D["APPLIED\nXử lý nhánh thành công"]
    E["NOT_APPLIED\nĐối chiếu trạng thái / conflict"]
    F["UNKNOWN / FAILURE\nTimeout, mất ACK, lỗi không kết luận"]
    G["Tra theo khóa + requestId,\nreconcile / retry theo policy"]
    A --> B
    B -->|"Có"| C
    C -->|"true"| D
    C -->|"false"| E
    B -->|"Không"| F --> G
~~~

Ví dụ Cassandra đã chấp nhận claim nhưng response tới Java bị mất. Nếu service trả “tên chưa được đăng ký” hoặc tạo request ID mới rồi thử tên khác, hệ có thể ghi nhận kết quả không nhất quán với thực tế.

### 4.4. Bảng quyết định

| Kết quả nhận được | Điều có thể kết luận | Điều **không** được kết luận ngay | Hành động điển hình |
|---|---|---|---|
| `wasApplied() == true` | LWT điều kiện đã áp dụng | Toàn workflow/các kho khác cũng đã commit | Ghi nhận thành công và tiếp tục xử lý hậu kỳ an toàn |
| `wasApplied() == false` | Điều kiện không được thỏa; mutation IF này không áp dụng | Chắc chắn có đối thủ khác / chỉ cần retry | Đọc owner/version, so request ID, phân loại conflict hoặc idempotent replay |
| `WriteTimeoutException` | Không nhận đủ xác nhận đúng hạn | “Không có mutation nào xảy ra” | Unknown outcome; đối soát rồi retry khi an toàn |
| `UnavailableException` | Không đủ replica đáp ứng yêu cầu theo điều kiện thực thi | Có thể an toàn biến mọi sự cố thành false | Phân loại unavailable, kiểm tra topology, không hạ CL ngầm |
| Lỗi decoder/type/schema | Không giải mã/hiểu đúng dữ liệu | LWT bị từ chối do `IF` | Sửa hợp đồng dữ liệu, không retry CAS vô hạn |
| `NoNodeAvailable`/mất kết nối | Không liên hệ được node thích hợp | Row chắc chắn vắng mặt | Theo dõi sự cố và deadline, trả lỗi đúng |

Các tên exception cụ thể phụ thuộc phiên bản Java Driver. Đường xử lý chính phải bảo toàn khác biệt giữa **kết quả CAS hợp lệ** và **lỗi chưa rõ hiệu ứng**.

## 5. Java Driver 4.x: đọc `ResultSet.wasApplied()` đúng cách

### 5.1. Chuẩn bị session dùng chung

Các ví dụ sau sử dụng **Apache Cassandra Java Driver 4.x**, package `com.datastax.oss.driver.api.*` và Java 17. Mỗi ứng dụng nên tạo một `CqlSession` dùng chung theo lifecycle rồi đóng khi shutdown, không khởi tạo lại với mỗi HTTP request.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;

public final class CassandraSessionFactory {
    public static CqlSession open() {
        // Ví dụ giả định application config đã có contact points,
        // credentials và TLS phù hợp cho deployment.
        return CqlSession.builder()
                .withLocalDatacenter("dc1")
                .build();
    }
}
~~~

Tên `dc1` phải khớp topology thực, không copy mù quáng lên production. Với multi-DC, lựa chọn coordinator/địa phương và chính sách CL là một phần của hợp đồng nhất quán.

### 5.2. Prepared statement cho `INSERT ... IF NOT EXISTS`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class UsernameClaimRepository {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public UsernameClaimRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.insertIfAbsent = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, owner_id, " +
                "request_id, created_at, version) " +
                "VALUES (?, ?, ?, ?, ?, ?) IF NOT EXISTS");
    }

    public boolean tryCreate(
            UUID authenticatedTenantId,
            String canonicalUsername,
            UUID ownerId,
            UUID stableRequestId
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(canonicalUsername);
        Objects.requireNonNull(ownerId);
        Objects.requireNonNull(stableRequestId);
        if (canonicalUsername.isBlank()
                || canonicalUsername.length() > 80) {
            throw new IllegalArgumentException("invalid username");
        }

        var statement = insertIfAbsent.bind(
                authenticatedTenantId,
                canonicalUsername,
                ownerId,
                stableRequestId,
                Instant.now(),
                1L
        ).setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(
                DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        // Chỉ dùng với câu lệnh CQL conditional/LWT.
        return result.wasApplied();
    }
}
~~~

**Ý nghĩa của snippet:** `tryCreate(...)` cho biết **lệnh IF này có áp dụng hay không**, không phải “username đang thuộc về caller”, cũng không phải “toàn bộ thao tác tạo tài khoản đã thành công”. Caller phải diễn giải `false` bằng nghiệp vụ và tránh nuốt exception.

Trong code này, `Instant.now()` được tạo khi gọi method. Nếu triển khai retry có yêu cầu đối chiếu byte/payload bất biến, nên tạo timestamp và request data **một lần** tại ranh giới yêu cầu, không tạo lại vào mỗi attempt. Driver được cấu hình để không tự phát lại thao tác không an toàn; chính sách idempotency phải được quyết định dựa trên semantics thực.

### 5.3. Vì sao dùng `wasApplied()` thay cho đoán từ row?

Kết quả CQL có điều kiện chứa thông tin đặc biệt `[applied]`. Có thể xem nó bằng công cụ CQL, nhưng trong Java Driver API, `ResultSet.wasApplied()` là cách thuận tiện để kiểm tra kết quả LWT.

~~~java
ResultSet result = session.execute(statement);
if (result.wasApplied()) {
    // Điều kiện được thỏa; mutation đã được áp dụng.
} else {
    // Điều kiện không thỏa; mutation này không được áp dụng.
}
~~~

Đừng nhầm:

- `result.one() == null`: không phải tiêu chí để xác định LWT có áp dụng.
- `result.iterator().hasNext()`: sự tồn tại của row kết quả không nói rõ `[applied]`.
- `result.wasApplied() == false`: **không** đồng nghĩa “thông tin hệ thống trả lỗi”.
- `execute(...)` ném exception: không có `ResultSet` hợp lệ để đọc `wasApplied()`.

Với câu lệnh **không có `IF`**, đừng xây business logic dựa vào `wasApplied()`. Hãy dùng API/semantics của loại operation đó để đánh giá outcome.

### 5.4. Không cho client điều khiển serial consistency tự do

`setConsistencyLevel(LOCAL_QUORUM)` đặt regular consistency; `setSerialConsistencyLevel(SERIAL)` chọn pha serial LWT. Trong một hệ có multi-DC, `SERIAL` và `LOCAL_SERIAL` có phạm vi khác nhau; chọn theo **yêu cầu uniqueness/consistency** chứ không theo một query parameter từ client.

Một service không nên cho người dùng tự chọn `SERIAL` hoặc `LOCAL_SERIAL` nếu điều đó thay đổi ranh giới phân xử của cùng business key.

## 6. Phân loại kết quả IF theo ngữ nghĩa nghiệp vụ

### 6.1. Bốn trạng thái khác boolean

Trong một API đăng ký username, chỉ trả `boolean` là chưa đủ. Cần phân biệt:

| Outcome nghiệp vụ | Diễn giải | HTTP/API có thể dùng |
|---|---|---|
| `CREATED` | LWT tạo claim mới cho yêu cầu | 201 Created hoặc response phù hợp |
| `REPLAY_SAME_REQUEST` | Claim trước đây thuộc cùng request được chứng thực, trả lại kết quả phù hợp | Response của lần đầu hoặc idempotent result |
| `CONFLICT_DIFFERENT_OWNER` | Khóa đã được bên khác claim | 409 Conflict |
| `UNRESOLVED` | Không đủ bằng chứng phân loại sau khi điều kiện không áp dụng | 409/503 tùy hợp đồng, không tự trả 201 |
| `UNKNOWN_AFTER_TIMEOUT` | Chưa rõ thao tác CAS đã được commit hay chưa | 503/202 hoặc trạng thái pending + đối soát |

Đây là **tên outcome do ứng dụng định nghĩa**, không phải enum chính thức của Cassandra hoặc mã HTTP bắt buộc. Chọn mapping cho endpoint dựa trên idempotency contract, SLA và bảo mật.

### 6.2. Một `false` vẫn có thể là retry thành công về nghiệp vụ

Ví dụ:

~~~text
Request ID: R-19
Tenant: TENANT-A
Username canonical: alice
Owner: U-19

Attempt 1:
  INSERT IF NOT EXISTS -> [applied]=true
  Phản hồi HTTP bị mất.

Attempt 2 (cùng request R-19):
  INSERT IF NOT EXISTS -> [applied]=false
  Đọc claim hiện tại: owner=U-19, request=R-19.

Đây có thể là replay của lần tạo thành công.
Không nên báo "username đã có người khác dùng".
~~~

Muốn kết luận đó là replay an toàn, cần bảo đảm request ID **được tạo ổn định**, quyền/identity phù hợp, payload fingerprint không bị thay đổi và kết quả lần đầu đã được ghi nhận đủ. So trùng một request ID do client tùy ý chọn mà không kiểm tra tenant/owner/fingerprint có thể bị lạm dụng.

### 6.3. Một `false` cũng có thể là conflict thật

~~~text
Request A:
  tenant=TENANT-A, key=alice, owner=U-19, requestId=R-19
  [applied]=true

Request B:
  tenant=TENANT-A, key=alice, owner=U-20, requestId=R-20
  [applied]=false

Claim hiện tại thuộc U-19, không phải U-20.
=> CONFLICT, không retry vô hạn.
~~~

Nếu business key là tên người dùng, **khác owner** thường là conflict. Nếu business key là một vị trí đang được giữ có thời hạn, luật có thể cho phép chờ/giải phóng/đặt lại sau khi lease hết hạn. Điều đó phải được mô hình hóa bằng điều kiện owner/version/expiry phù hợp, không chỉ nhìn `false`.

### 6.4. Tại sao kết quả đọc sau false chưa chắc là snapshot cố định?

Sau khi `IF` trả `false`, ứng dụng có thể `SELECT` cùng khóa để phân loại:

~~~text
t1: Worker B nhận [applied]=false vì owner=A.
t2: Worker A cập nhật/xóa claim.
t3: Worker B SELECT thấy owner=C hoặc không còn row.
~~~

Kết quả `SELECT` phản ánh một quan sát **sau** lần LWT, không nhất thiết là ảnh chụp chính xác ở thời điểm `IF` thất bại. Nếu owner có thể thay đổi đồng thời, không dùng kết quả đọc sau đó để chứng minh một bất biến lịch sử mà hệ không lưu.

Để giảm bất định, có thể:

- Lưu claim **bất biến** trong khoảng giữ khóa và chỉ thay đổi qua quy trình có version/fencing.
- Ghi request ID và fingerprint đã xác nhận để đối chiếu idempotency.
- Sử dụng các cột returned trong response LWT khi có và được driver/schema xác minh, nhưng vẫn hiểu chúng là **quan sát tại một thời điểm**.
- Nếu kết quả hiện tại không khớp/đang biến động, trả `UNRESOLVED` và thực hiện một quy trình đọc lại/đối soát có giới hạn.

Đừng tạo một vòng `SELECT` vô hạn trong HTTP request chỉ để cố khiến false chuyển thành true.

## 7. Java: trả outcome có kiểu thay vì chỉ trả `boolean`

### 7.1. Định nghĩa kết quả nghiệp vụ

Một service đăng ký username có thể công bố các trạng thái nội bộ:

~~~java
import java.util.UUID;

public enum ClaimKind {
    CREATED,
    REPLAY_SAME_REQUEST,
    CONFLICT_DIFFERENT_OWNER,
    UNRESOLVED
}

public record ClaimDecision(
        ClaimKind kind,
        UUID observedOwnerId
) {}
~~~

`observedOwnerId` có thể là `null` khi chưa quan sát được trạng thái đáng tin cậy. Không nhất thiết trả owner của tenant khác ra HTTP response: dữ liệu đó có thể nhạy cảm. Các tên trên là **outcome ứng dụng**, không phải enum của Cassandra.

### 7.2. Repository phân loại sau `wasApplied=false`

Code sau giả định tên người dùng được chuẩn hóa, request ID được giữ nguyên qua retry và claim không được chuyển owner tùy tiện. Một hệ có thể thêm fingerprint của toàn bộ yêu cầu.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class ClaimService {
    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement lookup;

    public ClaimService(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.insert = session.prepare(
                "INSERT INTO commerce.username_claims " +
                "(tenant_id, username_canonical, owner_id, " +
                "request_id, created_at, version) " +
                "VALUES (?, ?, ?, ?, ?, ?) IF NOT EXISTS");
        this.lookup = session.prepare(
                "SELECT owner_id, request_id, version " +
                "FROM commerce.username_claims " +
                "WHERE tenant_id = ? AND username_canonical = ?");
    }

    public ClaimDecision claim(
            UUID authenticatedTenantId,
            String canonicalUsername,
            UUID requestedOwnerId,
            UUID stableRequestId,
            Instant originalCreatedAt
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(canonicalUsername);
        Objects.requireNonNull(requestedOwnerId);
        Objects.requireNonNull(stableRequestId);
        Objects.requireNonNull(originalCreatedAt);
        if (canonicalUsername.isBlank()
                || canonicalUsername.length() > 80) {
            throw new IllegalArgumentException("invalid username");
        }

        var statement = insert.bind(
                authenticatedTenantId,
                canonicalUsername,
                requestedOwnerId,
                stableRequestId,
                originalCreatedAt,
                1L)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        ResultSet result = session.execute(statement);
        if (result.wasApplied()) {
            return new ClaimDecision(ClaimKind.CREATED, requestedOwnerId);
        }

        // [applied]=false là kết quả hợp lệ, cần đối chiếu.
        var query = lookup.bind(
                authenticatedTenantId, canonicalUsername)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
        Row current = session.execute(query).one();
        if (current == null) {
            // Có thể row đã thay đổi/xóa sau lần IF.
            return new ClaimDecision(ClaimKind.UNRESOLVED, null);
        }

        UUID owner = current.getUuid("owner_id");
        UUID request = current.getUuid("request_id");
        if (requestedOwnerId.equals(owner)
                && stableRequestId.equals(request)) {
            return new ClaimDecision(
                    ClaimKind.REPLAY_SAME_REQUEST, owner);
        }
        return new ClaimDecision(
                ClaimKind.CONFLICT_DIFFERENT_OWNER, owner);
    }
}
~~~

**Phạm vi chính xác của ví dụ:**

- Method trả `CREATED` **chỉ** nếu lệnh IF trả `applied=true`; nếu `execute` ném exception, method không giả làm `false`.
- Sau `applied=false`, nó đọc row hiện tại bằng `LOCAL_QUORUM` và đối chiếu hai ID. Đây là quan sát **sau** lần CAS, không phải snapshot cố định của thời điểm điều kiện thất bại.
- Cùng `owner_id` và `request_id` là bằng chứng replay **chỉ khi** request ID được xác thực trong tenant và không tái sử dụng cho payload khác. Production nên lưu/kiểm tra request fingerprint.
- `CONFLICT_DIFFERENT_OWNER` là tên rút gọn; code cũng xếp trường hợp cùng owner nhưng request ID khác vào đây. Nếu nghiệp vụ phân biệt, thêm `CONFLICT_DIFFERENT_REQUEST`.
- Nếu row có thể bị chuyển owner liên tục, cần version/fencing, hoặc quyết định `UNRESOLVED` khi quan sát không đủ bằng chứng.
- Không tự suy ra `SERIAL` cho pha CAS cùng `LOCAL_QUORUM` cho regular write/read sẽ bảo đảm read-your-writes tức thời xuyên **mọi** DC và mọi topology.

### 7.3. Bước `SELECT` sau false bị lỗi thì sao?

Nếu lần đọc phân loại gặp `ReadTimeoutException`, không trả `CONFLICT` hay `NOT_FOUND`. Hãy trả trạng thái chưa xác định/kết quả pending, retry đọc trong ngân sách deadline hoặc thực hiện reconciliation dựa trên khóa và request ID. Với request có hậu quả tài chính hay cấp quyền, không biến lỗi đọc thành một business decision sai.

## 8. `UPDATE ... IF version = ?`: optimistic concurrency

### 8.1. Mô hình trạng thái một thực thể

~~~sql
CREATE TABLE commerce.order_state_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    version bigint,
    last_request_id uuid,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Đây là row đơn giản dùng để minh họa một **aggregate state**. Chúng ta không dùng bảng này thay sổ kế toán/thanh toán nếu không có các bảo đảm riêng.

~~~sql
UPDATE commerce.order_state_by_id
SET status = ?,
    version = ?,
    last_request_id = ?,
    updated_at = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
~~~

Với `expectedStatus=PENDING`, `expectedVersion=7` và `newVersion=8`, lệnh chỉ được áp dụng nếu cả hai điều kiện khớp ở thời điểm phân xử. Hai worker cùng muốn chuyển version 7 sẽ không cùng thành công trên khóa đó trong phạm vi LWT đã chọn.

### 8.2. Java: trả rõ `CHANGED` hoặc `PRECONDITION_FAILED`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class OrderStateCasRepository {
    public enum ChangeResult {
        CHANGED,
        PRECONDITION_FAILED
    }

    private final CqlSession session;
    private final PreparedStatement transition;

    public OrderStateCasRepository(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.transition = session.prepare(
                "UPDATE commerce.order_state_by_id " +
                "SET status = ?, version = ?, " +
                "last_request_id = ?, updated_at = ? " +
                "WHERE tenant_id = ? AND order_id = ? " +
                "IF status = ? AND version = ?");
    }

    public ChangeResult change(
            UUID authenticatedTenantId,
            UUID orderId,
            String expectedStatus,
            long expectedVersion,
            String newStatus,
            UUID stableRequestId,
            Instant occurredAt
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(stableRequestId);
        Objects.requireNonNull(occurredAt);
        if (expectedVersion < 1
                || !Objects.equals(expectedStatus, "PENDING")
                || !Objects.equals(newStatus, "PAID")) {
            throw new IllegalArgumentException(
                    "invalid expected state/transition");
        }
        long nextVersion = Math.addExact(expectedVersion, 1L);

        var stmt = transition.bind(
                newStatus, nextVersion, stableRequestId, occurredAt,
                authenticatedTenantId, orderId,
                expectedStatus, expectedVersion)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);

        boolean applied = session.execute(stmt).wasApplied();
        return applied
                ? ChangeResult.CHANGED
                : ChangeResult.PRECONDITION_FAILED;
    }
}
~~~

- `expectedVersion` là giá trị caller tin mình đang sửa; `Math.addExact` tránh tràn khi tăng version.
- `status` trong `IF` giúp bảo vệ chuyển trạng thái; `version` ngăn ghi đè khi revision thay đổi.
- `PRECONDITION_FAILED` là kết quả **của điều kiện tổng**, có thể là version khác, status khác **hoặc row đã mất**.
- Method không bắt timeout, nên không giả vờ timeout là lỗi điều kiện.
- Caller vẫn phải kiểm tra quyền tenant/owner, xác nhận thanh toán và payload hợp lệ trước khi đến tầng persistence.

### 8.3. Ba lý do khác nhau dẫn đến cùng `false`

~~~text
A) Row đang status=PAID, version=8;
   expected PENDING/version=7 -> false.

B) Row đang status=CANCELLED, version=7;
   expected PENDING/version=7 -> false.

C) Row không tồn tại;
   expected PENDING/version=7 -> false.
~~~

Không thể mặc định false luôn là `409 Version Conflict`. Nếu API cần phân biệt `NOT_FOUND`, `VERSION_CONFLICT` và `ILLEGAL_STATE`, thực hiện một phép đọc có kiểm soát, so sánh cả state/version và tính đến race giữa CAS và lần đọc.

**Business version không phải timestamp toàn cluster.** Version 8 của đơn A và version 8 của đơn B không có ý nghĩa đồng thời hoặc thứ tự; không dùng version row để phân trang tất cả đơn theo thời gian.

## 9. `IF EXISTS` và thao tác xóa

### 9.1. `UPDATE ... IF EXISTS`

~~~sql
UPDATE commerce.order_state_by_id
SET status = 'CANCELLED'
WHERE tenant_id = ?
  AND order_id = ?
IF EXISTS;
~~~

`UPDATE` thông thường có thể ghi vào một khóa chưa có row. `IF EXISTS` ngăn việc tạo state từ một bản ghi không tồn tại. Tuy nhiên nó **không kiểm tra quyền**, **không chặn lost update** và **không kiểm soát state transition**: hai worker đều có thể thấy row tồn tại và cập nhật lần lượt.

Với bất biến cần version, dùng điều kiện `IF status = ? AND version = ?` thay vì chỉ `IF EXISTS`.

### 9.2. `DELETE ... IF EXISTS` khác `DELETE ... IF owner_id = ?`

~~~sql
DELETE FROM commerce.username_claims
WHERE tenant_id = ?
  AND username_canonical = ?
IF EXISTS;
~~~

Xóa đầu có thể trả true, yêu cầu lặp lại có thể trả false. Nếu hợp đồng là **đảm bảo không còn claim**, lần thứ hai có thể được xem là thành công idempotent về state đích, thay vì một lỗi HTTP.

Nhưng để chỉ chủ sở hữu được giải phóng:

~~~sql
DELETE FROM commerce.username_claims
WHERE tenant_id = ?
  AND username_canonical = ?
IF owner_id = ?;
~~~

Giá trị owner phải được xác nhận từ authentication/authorization context. Nếu claim được cấp lại trong quá trình một client chậm thực hiện delete, thêm version hoặc fencing token vào điều kiện để tránh owner cũ xóa quyền sở hữu mới.

### 9.3. TTL, tombstone và replay rất muộn

Xóa/TTL trong Cassandra liên quan tombstone và quy tắc repair. Dữ liệu hiện không trả về qua `SELECT` không chứng minh nó chưa từng tồn tại.

~~~text
Request R-19: IF NOT EXISTS -> true
Ledger key hết TTL sau N ngày
Request R-19 bị replay sau N+1 ngày
IF NOT EXISTS -> true lần nữa
~~~

Nếu một lần replay có thể kích hoạt hiệu ứng tài chính hoặc cấp quyền, retention phải dài hơn cửa sổ duplicate được bảo vệ, hoặc có invariant lâu dài khác. Một LWT chỉ kiểm tra **trạng thái hiện tại** trong phạm vi khóa, không tự ghi nhớ mọi yêu cầu đã từng xảy ra sau khi row hết TTL.

Không áp dụng mẫu LWT thông thường cho counter table mà không xem các giới hạn của CQL; counter update có semantics và retry khác.

## 10. Timeout, retry và trường hợp không rõ kết quả

### 10.1. LWT có thể commit nhưng client không nhận ACK

~~~mermaid
sequenceDiagram
    participant A as Java service
    participant C as Cassandra coordinator
    participant P as LWT participants
    A->>C: INSERT key=alice IF NOT EXISTS
    C->>P: Giao thức phân xử điều kiện
    P-->>C: CAS được áp dụng
    C--xA: Response mất trên mạng
    A->>A: Không có ResultSet -> UNKNOWN
    A->>C: Đọc theo khóa/requestId để đối soát
    C-->>A: Trạng thái hiện tại
~~~

Nếu request đã đến server, timeout không có nghĩa “không replica nào ghi dữ liệu”. Một retry IF cùng khóa thường nhận `false` sau khi lần đầu đã thành công — kết quả lần hai không phủ nhận kết quả lần đầu.

### 10.2. Phân loại lỗi ở tầng service

| Lỗi/nhóm lỗi | Nguyên tắc |
|---|---|
| `WriteTimeoutException` | Không nhận đủ xác nhận đúng hạn; outcome có thể chưa rõ |
| `WriteFailureException` | Một số replica báo lỗi; không mặc định rollback mọi mutation |
| `DriverTimeoutException` | Driver hết thời gian; xem request đã được gửi chưa và đối soát |
| `UnavailableException` | Không đủ replica phù hợp mức CL; báo unavailable, kiểm tra topology |
| `AllNodesFailedException` | Driver không thể đi qua các node thích hợp; kiểm tra nguyên nhân kết nối |
| `ReadTimeoutException` | Bước đối chiếu bị lỗi; không đồng nghĩa row không tồn tại |
| CQL validation/type error | Câu lệnh/schema/value sai; không tự retry vô hạn |

Tên exception và hành vi cụ thể tùy phiên bản Driver. Không dùng `catch (RuntimeException) { return false; }` hoặc `catch (...) { return CONFLICT; }` vì hai cách đó làm mất sự khác biệt giữa false hợp lệ và unknown outcome.

### 10.3. Quy trình sau kết quả chưa rõ

~~~text
execute IF:
  nếu nhận wasApplied=true:
      APPLIED -> xử lý nhánh thành công
  nếu nhận wasApplied=false:
      READ theo khóa + requestId + owner/fingerprint
      nếu khớp yêu cầu gốc -> REPLAY_SAME_REQUEST
      nếu chứng minh thuộc request/owner khác -> CONFLICT
      nếu không đủ bằng chứng -> UNRESOLVED
  nếu timeout/lỗi chưa rõ:
      không sinh requestId mới
      không khẳng định mutation chưa xảy ra
      đọc ledger và trạng thái tại nguồn có thẩm quyền
      retry có giới hạn chỉ khi contract cho phép
      nếu vẫn không rõ -> UNKNOWN/PENDING/temporary error
~~~

**Tra không thấy row ngay** chưa chứng minh request đang bay sẽ không áp dụng sau đó, đặc biệt khi có race, failover hoặc consistency yếu. Với bất biến nghiêm ngặt, cần protocol và idempotency ledger đủ mạnh thay vì một query duy nhất rồi kết luận.

### 10.4. Retry IF an toàn về state chưa chắc giống response

~~~text
Attempt 1: applied=true, response bị mất.
Attempt 2: applied=false do row của Attempt 1 đã tồn tại.
~~~

Với cùng primary key và payload ổn định, việc gửi lại `INSERT ... IF NOT EXISTS` có thể không tạo thêm row, **nhưng response boolean thay đổi**. Hợp đồng idempotency ở cấp API cần trả lại kết quả nghiệp vụ của lần đầu, không phải chỉ trả boolean của attempt cuối.

Với `UPDATE IF version=7`, retry sau lần đầu thành công có thể nhận false vì version đã là 8. Hãy đọc `last_request_id` và state để phân biệt replay với winner khác. Không tự nâng `expectedVersion` thành 8 để “thử cho đến khi thành công”: như vậy sẽ ghi đè thay đổi của người khác.

### 10.5. Retry policy và speculative execution của driver

Đừng đánh dấu mọi statement `setIdempotent(true)` chỉ để tăng số retry hoặc speculative execution. Với counter, TTL biến đổi theo attempt, ghi có side effect ngoài Cassandra hoặc payload/request ID thay đổi, thao tác phát lại có thể gây lỗi nghiệp vụ.

Ngay cả khi `IF NOT EXISTS` dùng payload cố định nên invariant state ít bị phá hơn, caller vẫn phải xử lý `true` ở lần đầu và `false` ở lần lặp. Đặt **tổng deadline**, exponential backoff có jitter và giới hạn retry phù hợp; LWT trên khóa nóng có thể tăng contention rất nhanh khi retry không giới hạn.

## 11. Chọn regular consistency và serial consistency cho LWT

### 11.1. Hai loại CL trong một thao tác điều kiện

Cassandra LWT liên quan tới hai quyết định nhất quán:

1. **Regular consistency level:** cho phần ghi/đọc thông thường liên quan mutation, ví dụ `LOCAL_QUORUM` hoặc `QUORUM` theo deployment.
2. **Serial consistency level:** cho giao thức phân xử điều kiện, thường `SERIAL` hoặc `LOCAL_SERIAL` trong phạm vi được hỗ trợ.

Java Driver thể hiện rõ hai lựa chọn:

~~~java
var statement = prepared.bind(tenantId, businessKey, ownerId)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(
                DefaultConsistencyLevel.SERIAL);
~~~

Snippet chỉ minh họa cấu hình trên `BoundStatement` đã có; số bind variables phải khớp với CQL thực tế. **Không** hiểu `SERIAL` là thay thế `LOCAL_QUORUM` hay tự biến mọi lệnh ghi bình thường thành LWT. Để điều kiện được phân xử theo LWT phải có câu CQL conditional phù hợp.

### 11.2. `SERIAL` so với `LOCAL_SERIAL` trong multi-DC

Với cluster hai DC:

~~~text
DC1: RF=3     DC2: RF=3
Client A ở DC1 muốn claim username "alice".
Client B ở DC2 cũng muốn claim username "alice".
~~~

Nếu cả hai chỉ dựa vào các phạm vi serial **cục bộ** độc lập theo DC, không được tự khẳng định uniqueness toàn cục tức thời. Với business key phải duy nhất toàn hệ, phải chọn cơ chế phân xử có phạm vi chung (ví dụ serial consistency phù hợp, routing owner DC, hoặc nguồn có thẩm quyền toàn cục được thiết kế riêng) và kiểm thử thực tế.

`LOCAL_SERIAL` hữu ích khi hợp đồng được giới hạn trong local DC và độ trễ WAN quan trọng, nhưng có đánh đổi. Ngược lại, `SERIAL` với phạm vi rộng hơn có thể tốn latency và nhạy với lỗi network/DC. Phải đánh giá cùng RF, topology và quorum chứ không chỉ đổi một enum.

### 11.3. Tại sao `LOCAL_QUORUM` cho SELECT sau false?

Trong ví dụ `ClaimService`, một lần đọc `LOCAL_QUORUM` giúp tránh vài trường hợp stale so với đọc `LOCAL_ONE` khi write có mức xác nhận tương ứng trong cùng DC. Tuy nhiên:

- Một lần đọc sau CAS không phải snapshot nguyên tử của CAS.
- Nếu ghi/xóa cạnh tranh đang diễn ra, giá trị hiện tại có thể thay đổi.
- Nếu request trước được phân xử qua nhiều DC nhưng local replica đang chậm, cách chọn CL/routing vẫn phải được kiểm chứng.
- Nếu cần đọc trạng thái serial của LWT đang tiến hành, có thể có cơ chế serial read phù hợp với phiên bản Cassandra; không chỉ tăng số replica đọc là đủ cho mọi protocol.

Chọn CL theo **contract**, không dùng một kết quả đọc địa phương để chứng minh toàn cluster không có owner khác.

### 11.4. LWT không đồng nghĩa transaction SQL tổng quát

Một LWT trên khóa `(tenant, username)` bảo vệ claim đó trong phạm vi Cassandra hỗ trợ. Nó **không** tạo transaction tự động cho:

~~~text
1. INSERT username_claims IF NOT EXISTS
2. INSERT users_by_id
3. UPDATE email_lookup
4. SET Redis cache
5. Gửi email xác thực
~~~

Nếu bước 1 thành công rồi tiến trình chết trước bước 2, claim tồn tại nhưng profile chưa được tạo. Không có một `wasApplied() = true` nào xác nhận cả năm bước. Cần workflow trạng thái, idempotency, outbox/compensation/reconciliation để hoàn thiện hoặc thu hồi một cách an toàn.

## 12. Thiết kế key, fingerprint và idempotency ledger

### 12.1. LWT chỉ bảo vệ khóa được chọn

Ví dụ:

~~~sql
PRIMARY KEY ((tenant_id, username_canonical))
~~~

Chỉ hai contender dùng **cùng tenant và cùng chuỗi username đã canonicalize** mới tranh chấp trên một khóa. Nếu ứng dụng muốn một email duy nhất trong tất cả tenant nhưng primary key chứa `tenant_id`, câu `IF NOT EXISTS` không đảm bảo tính duy nhất toàn hệ.

Đừng mong secondary index hoặc một `SELECT` theo trường không phải primary key tự tạo unique constraint. Cassandra được thiết kế theo query/key; muốn claim một business key duy nhất, cần lưu **một record đại diện cho chính key đó** và phân xử qua nó.

### 12.2. Phân biệt business key và request key

| Khóa | Chức năng | Ví dụ |
|---|---|---|
| **Business key** | Thực thể nào chỉ được có một owner? | `(tenantId, usernameCanonical)` |
| **Request ID** | Phân biệt một yêu cầu có thể retry | `R-19` |
| **Fingerprint** | Bảo đảm cùng request ID không dùng payload mới | Hash của tenant, operation, owner, username, tham số quan trọng |
| **Version/fencing** | Nhận biết state đã thay đổi sau lần đọc | `version=8` |
| **Workflow state** | Biết yêu cầu đã claim nhưng đang hoàn tất các bước sau | `CLAIMED / PROFILE_CREATED / COMPLETED` |

Nếu dùng `request_id` làm **partition key duy nhất** cho bảng idempotency nhưng không có claim trên username, hai request ID khác nhau vẫn có thể cùng chiếm username. Ngược lại, claim theo username bảo vệ uniqueness nhưng không tự trả lại response của một HTTP request phức tạp.

### 12.3. Mẫu ledger có request fingerprint

Một bảng request ledger có thể là:

~~~sql
CREATE TABLE commerce.operation_requests (
    tenant_id uuid,
    request_id uuid,
    operation text,
    fingerprint text,
    state text,
    result_ref uuid,
    updated_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, request_id))
);
~~~

Một request có thể được claim bằng `INSERT ... IF NOT EXISTS`, sau đó chuyển trạng thái qua `UPDATE ... IF version = ?`. Nhưng nếu hoạt động thực tế cần thay đổi **một partition khác** (như username claim hay order state), hai bản ghi **không tự commit nguyên tử**.

Để xây workflow chắc chắn, phải giải quyết khoảng trống:

~~~text
Claim request ledger thành công
  ↓ worker crash
Business effect chưa chạy

Hoặc:

Business effect commit
  ↓ worker crash
Ledger chưa chuyển COMPLETED
~~~

Cần một state machine có thể phục hồi, xác định bước nào được phát lại an toàn, một owner/fencing token, và job reconcile. Có thể đặt ledger/effect cùng một phạm vi atomic được hỗ trợ khi mô hình dữ liệu cho phép; đừng mặc định Cassandra xử lý transaction nhiều partition theo cách SQL.

### 12.4. Fingerprint phải có hợp đồng ổn định

Không chỉ hash raw JSON request mà bỏ qua thứ tự field, float, timezone, Unicode hoặc những giá trị do server sinh. Ví dụ hai JSON:

~~~json
{"username":"alice","ownerId":"U-19"}
~~~

~~~json
{"ownerId":"U-19","username":"alice"}
~~~

có thể là cùng yêu cầu nghiệp vụ dù bytes khác. Nếu fingerprint dùng để phân biệt “cùng request ID nhưng payload đổi”, hãy định nghĩa canonical encoding hoặc hash từ **tập field nghiệp vụ chuẩn hóa**. Không đưa access token, mật khẩu hoặc thông tin nhạy cảm vào log để so fingerprint.

Nếu request ID của client được tin cậy ở mức quá rộng, một caller có thể dùng ID của người khác để cố suy ra kết quả. Luôn scope theo tenant, authenticated principal và operation theo hợp đồng.

## 13. Xử lý false trong giao diện/API và các kho dữ liệu khác

### 13.1. Ánh xạ outcome sang HTTP hợp lý

| Outcome | HTTP thường cân nhắc | Nội dung trả về nên có |
|---|---|---|
| Claim mới thành công | `201 Created` | Business identifier, version, request ID |
| Retry chính yêu cầu đã hoàn thành | Response tương đương lần trước, hoặc `200/201` theo contract | Kết quả trước đó, không sinh tài nguyên mới |
| Khóa thuộc yêu cầu khác | `409 Conflict` | Mã lỗi nghiệp vụ, không tiết lộ owner nhạy cảm |
| Expected version cũ | `409 Conflict` hoặc `412 Precondition Failed` | Current version có thể công bố và hướng reload |
| Row không còn | `404 Not Found` nếu caller được quyền biết | Không đánh đồng với backend unavailable |
| Timeout/unknown outcome | `503`, `202 Pending` hoặc workflow status theo hợp đồng | Correlation/request ID để retry/tra trạng thái |

Không có một mã HTTP bắt buộc cho `wasApplied=false`. `IF NOT EXISTS` dùng để thực thi idempotency có thể trả thành công nghiệp vụ sau khi phân loại replay; `UPDATE IF version` thường báo precondition conflict. Chính **nghĩa API** quyết định response.

### 13.2. Redis cache không phải trọng tài của IF

Nếu Cassandra có `username_claims` là nguồn có thẩm quyền, Redis có thể cache “username đã bị chiếm”. Nhưng việc Redis trả cache miss hoặc stale hit **không đủ** để quyết định có thể claim; phải dùng LWT trên Cassandra hoặc một cơ chế authoritative tương đương.

~~~mermaid
flowchart LR
    API["Java registration API"]
    C["Cassandra username_claims\nLWT IF NOT EXISTS"]
    R["Redis availability hint/cache"]
    M["MongoDB user profile"]
    N["Neo4j social graph"]
    API -->|"Claim authoritative"| C
    API -.->|"Best-effort hint"| R
    C -.->|"Reconcile workflow"| M
    M -.->|"Event/outbox"| N
~~~

Nếu Cassandra đã claim nhưng Redis còn báo “available”, API vẫn phải để Cassandra quyết định. Nếu Cassandra timeout, Redis không thể kết luận CAS đã không commit.

### 13.3. Không gửi external side effect trước khi xác định kết quả

Sai:

~~~text
Gửi email "Username claimed!"
Rồi INSERT IF NOT EXISTS
Nhận false -> email sai, có thể lộ thông tin.
~~~

Đúng theo hướng workflow:

~~~text
Phân xử claim có điều kiện
  -> Nếu APPLIED/REPLAY hợp lệ, ghi dấu state cần xử lý
  -> Worker idempotent xử lý side effect
  -> Đối soát khi timeout/partial failure
~~~

Nếu cần bảo đảm email/event không mất và không bị gửi trùng ngoài ý muốn, thiết kế outbox/ledger và idempotency ở consumer; không dựa riêng vào `wasApplied=true` rồi phát message theo kiểu “fire-and-forget”.

## 14. Hiệu năng, contention và các giới hạn vận hành

### 14.1. LWT là phép phân xử có giá

So với write thông thường, LWT cần thêm phối hợp giữa replica. Một key nóng với hàng nghìn contender mỗi giây tạo ra nhiều `false`, contention, timeout hoặc request xếp hàng. Không thiết kế một `global_counter`/`global_lock` duy nhất dùng LWT cho mọi đơn hàng nếu có thể phân vùng quyền sở hữu theo business key.

Khi lập capacity plan, đo riêng:

- p50/p95/p99 của thao tác `IF NOT EXISTS` và `UPDATE IF`.
- Tỉ lệ `applied=true`, `applied=false` theo **nguyên nhân nghiệp vụ**.
- LWT contention, timeout, failed coordination và số retry.
- Khóa/phân vùng nóng, kích thước partition và disk/compaction pressure.
- Replica/DC health, regular CL và serial CL được dùng.
- Thời gian SELECT phân loại sau false, số lần đi vào `UNRESOLVED`.
- Workflow stuck `CLAIMED`, số request chưa hoàn tất sau timeout.

Không đưa raw username, email, request ID hoặc dữ liệu nhạy cảm làm metric labels cardinality cao. Chỉ dùng operation type, outcome kind, region/DC và mã lỗi đã chuẩn hóa.

### 14.2. False nhiều không luôn là sự cố

Nếu endpoint đăng ký username phổ biến, tỉ lệ false cao có thể chỉ cho thấy nhiều người yêu cầu cùng một username đã bị chiếm. Điều đó khác hẳn false tăng đột ngột do consumer gửi duplicate request hoặc contention từ một bug.

Muốn phân tích tốt, tách:

~~~text
cas_not_applied_total{kind="expected_business_conflict"}
cas_not_applied_total{kind="replay"}
cas_not_applied_total{kind="version_conflict"}
cas_not_applied_total{kind="unresolved"}
cas_unknown_total{reason="write_timeout"}
~~~

Tên metric chỉ là minh họa. Cần kiểm soát cardinality và không log toàn bộ dữ liệu của owner khi nhận false.

### 14.3. Backoff và fairness

Hai worker cố giành một lease có thể cùng retry rất nhanh, làm hệ nóng lên và khiến winner không hoàn tất công việc. Nên:

1. Giới hạn tối đa số attempt trong một request.
2. Dùng backoff ngẫu nhiên/jitter khi conflict **có thể thử lại** theo hợp đồng.
3. Dừng ngay với business conflict chắc chắn (username đã thuộc người khác).
4. Không thay đổi request ID/fingerprint qua retry.
5. Đặt deadline end-to-end và cancellation; tránh bỏ một LWT đang bay mà sau đó lại sinh request mới.

**Không retry `IF NOT EXISTS` cho tới khi true** khi khóa tồn tại vĩnh viễn. Một điều kiện không được áp dụng là trạng thái bình thường cần xử lý, không phải ngoại lệ tạm thời mặc định.

## 15. Kiểm thử `IF` bằng cạnh tranh thật, không chỉ mock boolean

### 15.1. Tạo tập dữ liệu kiểm thử theo khóa độc lập

Mỗi test nên sử dụng một tenant UUID và business key riêng, để trạng thái của bài test trước không gây false giả. Môi trường tích hợp cần đủ replica/RF cho regular và serial CL đã chọn; một Cassandra đơn node RF1 có thể kiểm thử cú pháp nhưng **không chứng minh hành vi multi-replica/quorum**.

Các kịch bản quan trọng:

| Kịch bản | Cách tạo | Kết quả cần xác minh |
|---|---|---|
| Insert khóa mới | Một `INSERT IF NOT EXISTS` | `wasApplied=true`, đọc lại owner/request ID |
| Insert khóa đã tồn tại | Gửi `INSERT IF NOT EXISTS` khác owner | `wasApplied=false`, không ghi đè owner |
| Retry cùng request | Gửi lại cùng key, request ID và payload | LWT lần hai có thể false; API trả replay theo ledger |
| Request ID trùng nhưng payload khác | Cùng ID, đổi owner/fingerprint | Bị phân loại reuse/conflict, không được xem là replay |
| Hai contender đồng thời | Hai thread claim cùng business key | Tối đa một winner trên khóa/phạm vi LWT đúng |
| Khóa khác nhau | Hai thread claim hai username khác nhau | Không bị xem là conflict vì một trong hai điều kiện |
| CAS version đúng | Row version 7, expected 7 | `applied=true`, state và version tăng đúng |
| CAS version cũ | Row version 8, expected 7 | `applied=false`, không ghi đè version 8 |
| CAS sai trạng thái | Row CANCELLED/version 7, expect PENDING/7 | `applied=false`, không chuyển trái phép |
| CAS trên row thiếu | Không có row nhưng expect version 7 | `applied=false`, không upsert ngoài ý muốn |
| `DELETE IF EXISTS` lặp lại | Xóa 2 lần | Có thể true rồi false, state đích vẫn absent |
| `DELETE IF owner` sai | Owner hiện tại khác input | `applied=false`, giữ nguyên claim |
| Ghi xảy ra nhưng mất ACK | Fault injection trên response | Outcome unknown; không tạo request ID mới |
| SELECT sau false chậm/lỗi | Fault injection read timeout | Không trả false như “owner khác chắc chắn” |
| Key bị xóa giữa CAS và đọc | Dùng actor thứ ba xóa/đổi row | Phân loại `UNRESOLVED` được xử lý |
| TTL hết trước retry muộn | Replay sau retention window | Nhận diện giới hạn của ledger, không hứa dedup vô hạn |
| Hai DC | Contender ở DC1 và DC2 | Kiểm tra serial scope/global uniqueness thực tế |
| Cache Redis cũ | Redis báo available khi Cassandra đã claim | Cassandra vẫn là trọng tài |

### 15.2. Ví dụ JUnit 5: hai contender trên cùng khóa

Test dưới đây minh họa ý tưởng **integration test**, không phải mock driver. Giả định session kết nối tới Cassandra test cluster, bảng `commerce.username_claims` đã được tạo, và dependency JUnit 5 đã có.

~~~java
import org.junit.jupiter.api.Test;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

public class UsernameClaimConcurrencyIT {
    // Giả sử repository dùng chung CqlSession test đã khởi tạo,
    // có method tryCreate(tenant, username, owner, request).
    private final UsernameClaimRepository repository =
            CassandraTestFixtures.claimRepository();

    @Test
    void exactlyOneClaimIsAppliedForSameKey() throws Exception {
        UUID tenant = UUID.randomUUID();
        String username = "test-" + UUID.randomUUID();
        UUID ownerA = UUID.randomUUID();
        UUID ownerB = UUID.randomUUID();
        UUID requestA = UUID.randomUUID();
        UUID requestB = UUID.randomUUID();

        var pool = Executors.newFixedThreadPool(2);
        var start = new CountDownLatch(1);

        try {
            Future<Boolean> first = pool.submit(() -> {
                start.await();
                return repository.tryCreate(
                        tenant, username, ownerA, requestA);
            });
            Future<Boolean> second = pool.submit(() -> {
                start.await();
                return repository.tryCreate(
                        tenant, username, ownerB, requestB);
            });

            start.countDown();
            boolean a = first.get(15, TimeUnit.SECONDS);
            boolean b = second.get(15, TimeUnit.SECONDS);

            assertEquals(1, (a ? 1 : 0) + (b ? 1 : 0));
            assertTrue(a || b);
            // Tiếp tục SELECT key để xác nhận owner tương ứng winner.
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

`CassandraTestFixtures` là **test helper giả định**, không phải class của Java Driver. Đoạn ví dụ sử dụng method `tryCreate` từ mục 5 và làm rõ test đồng thời: mỗi contender có request ID riêng, nhưng cùng partition key. Nếu driver ném timeout, test nên ghi nhận lỗi và **không** tự biến exception thành false để tạo kết quả 1/0 giả.

Không coi một lần chạy test với hai thread là bằng chứng đủ về tính đúng dưới mọi lỗi mạng. Cần lặp test có kiểm soát, test multi-node, mất replica, restart coordinator, thay topology và những đường timeout gần commit.

### 15.3. Test outcome nghiệp vụ chứ không chỉ `wasApplied`

Với `ClaimService`:

~~~text
Test A: row chưa tồn tại
  -> CREATED.

Test B: row đã tồn tại, owner và request ID giống hệt
  -> REPLAY_SAME_REQUEST.

Test C: row đã tồn tại, owner hoặc fingerprint khác
  -> CONFLICT_DIFFERENT_OWNER/CONFLICT khác theo thiết kế.

Test D: CAS false, SELECT sau đó trả null
  -> UNRESOLVED, không trả CREATED.

Test E: CQL timeout
  -> Exception/UNKNOWN, không biến thành PRECONDITION_FAILED.
~~~

Nếu mỗi test chỉ mock `ResultSet.wasApplied()` nhưng không tạo dữ liệu thật trong Cassandra, test không chứng minh LWT điều phối replica hoặc row read sau CAS có ý nghĩa gì. Mock vẫn hữu ích cho HTTP mapping và kiểm tra nhánh logic, **integration test mới kiểm tra được semantics phân tán**.

### 15.4. Fault injection sau commit

Một tình huống khó nhưng thiết yếu:

~~~text
1. Client gửi INSERT IF NOT EXISTS.
2. Cassandra thật sự apply claim.
3. Chặn response trên network để client timeout.
4. Client đọc/đối soát cùng key và request ID.
5. Retry cùng request; lần này CAS có thể trả false.
6. API vẫn phải trả outcome tương đương lần claim đầu.
~~~

Muốn kiểm thử đúng, môi trường cần phương tiện gây lỗi **giữa commit và response**, không chỉ ném một exception trước khi gửi query. Đây là lý do thử “server luôn offline” chưa đủ để phát hiện bug unknown outcome.

### 15.5. Test theo phiên bản/schema và topology

Các giá trị cần thử:

- `username_canonical` với Unicode, khoảng trắng, chữ hoa/thường và chuỗi dài; cùng username nghiệp vụ phải chuẩn hóa thành đúng một key.
- UUID gửi bằng đúng kiểu CQL, không tự biến thành String nếu schema là `uuid`.
- `version` CQL `bigint` và Java `long`; giá trị 0, âm, cực lớn hoặc tràn được validate.
- Row legacy thiếu `request_id` hoặc `version`: service không nên đoán đó là replay hợp lệ.
- LWT khi replica chậm/đang repair; `LOCAL_SERIAL` và `SERIAL` trong các vị trí DC khác nhau.
- Conditional delete và TTL tombstone sau thời gian retention.

Tất cả thao tác fault injection, thay RF và thao tác repair nặng nên chạy trên cluster **thử nghiệm được cô lập**, không dùng production để luyện tập.

## 16. Lỗi phổ biến khi triển khai `IF` trong Java

| Anti-pattern | Vì sao sai? | Cách sửa |
|---|---|---|
| `SELECT` trước rồi `INSERT` thường | TOCTOU/race, Cassandra upsert có thể ghi đè | `INSERT ... IF NOT EXISTS` trên đúng business key |
| `if (!wasApplied) throw RuntimeException` | False là kết quả hợp lệ, không phải hạ tầng lỗi | Ánh xạ conflict, replay, stale precondition |
| `catch (Exception) { return false; }` | Biến timeout/unknown thành một kết quả khẳng định | Phân loại exception và outcome riêng |
| `applied=false` luôn coi là duplicate chính request | Có thể owner/request khác | Đối chiếu owner, request ID, fingerprint |
| `applied=false` luôn coi là đã có người khác | Có thể là replay của lần commit thành công | Trả kết quả idempotent nếu chứng minh cùng request |
| `wasApplied=true` thì coi mọi kho đã commit | LWT không commit Redis/MongoDB/Neo4j | Workflow/outbox/reconciliation |
| CAS version false rồi tự tăng expectedVersion | Có thể ghi đè thay đổi của worker khác | Reload state, giải quyết conflict theo nghiệp vụ |
| `IF EXISTS` dùng để kiểm soát state transition | Chỉ kiểm tra tồn tại, không so status/version | `IF status=? AND version=?` |
| `DELETE IF EXISTS` để xác minh owner | Bất kỳ owner có thể bị xóa nếu thiếu điều kiện | `IF owner_id=?` cùng authorization |
| Key request ID riêng mà muốn unique username | Hai request ID khác nhau không tranh chấp | LWT trên business key username |
| Bật `LOCAL_SERIAL` nhưng hứa uniqueness toàn cầu | Hai DC có thể có phạm vi phân xử khác nhau | Chọn serial scope/global authority phù hợp |
| Tự hạ CL khi unavailable | Đổi bảo đảm quan sát mà không báo caller | Chính sách degraded mode theo business contract |
| Retry LWT vô hạn khi false | False có thể là trạng thái ổn định | Dừng hoặc chuyển workflow sang conflict/replay |
| TTL quá ngắn cho ledger | Replay muộn lại được áp dụng | Retention theo duplicate window và invariant |
| Tin SELECT sau false là snapshot CAS | Có race với writer khác | Version/fencing và xử lý UNRESOLVED |
| Lưu claim và profile ở hai partition, gọi là 1 transaction | Không tự có atomic commit nhiều partition | State machine, compensation, idempotency |

## 17. Bài tập thực hành có đáp án định hướng

### Bài tập 1 — Đọc kết quả `IF NOT EXISTS`

Hai request A và B cùng claim `(tenant=1, username=alice)`. A nhận `[applied]=true`, B nhận `[applied]=false`. Có thể kết luận B đã gặp lỗi Cassandra không?

**Đáp án:** Không. B nhận một phản hồi LWT hợp lệ cho biết điều kiện chưa thỏa, nên mutation B không áp dụng. B cần xác định đây là request retry hay conflict theo owner/request ID, không tự trả 500.

### Bài tập 2 — Retry cùng request sau khi mất ACK

Request R-19 nhận timeout, server thực tế đã claim username cho owner U-19. Retry R-19 nhận false. API nên trả `409 Username taken` ngay không?

**Đáp án:** Không. Cần đọc và đối chiếu `request_id=R-19`, owner, fingerprint và trạng thái. Nếu đúng là yêu cầu đã thành công, trả outcome idempotent/response trước; nếu khác mới phân loại conflict.

### Bài tập 3 — `IF version = 7` trả false

Một order hiện `status=CANCELLED`, `version=7`; caller yêu cầu chuyển `PENDING→PAID` với expected version 7. Vì sao false dù version vẫn là 7?

**Đáp án:** Vì điều kiện tổng có cả status; `CANCELLED != PENDING`. False không đủ để biết chính xác phần nào không thỏa nếu không có dữ liệu hiện hành phù hợp.

### Bài tập 4 — Có nên retry theo version mới?

Worker A đọc version 3. Worker B cập nhật lên 4. A gọi `UPDATE ... IF version=3` nhận false. A thay expectedVersion thành 4 rồi tự gửi lại cùng thay đổi.

**Đáp án:** Không được làm tự động. Worker B có thể đã thay đổi trạng thái nghiệp vụ; A phải reload/so business invariant và đưa ra quyết định mới. Chỉ đổi con số để thắng CAS sẽ vô hiệu hóa optimistic concurrency.

### Bài tập 5 — `IF EXISTS` có kiểm tra ownership không?

Một API hủy reservation dùng `DELETE ... IF EXISTS`, nhận true. Có thể kết luận người gọi là owner hợp lệ?

**Đáp án:** Không. `IF EXISTS` chỉ kiểm tra row tồn tại. Quyền owner phải được xác nhận, đồng thời nên thêm `IF owner_id=?` và version/fencing phù hợp để tránh xóa claim được cấp lại.

### Bài tập 6 — LWT có tạo profile nguyên tử không?

Service chạy `INSERT username_claims IF NOT EXISTS` (true), tiếp theo `INSERT users_by_id` nhưng process chết trước bước thứ hai. Database có tự rollback claim không?

**Đáp án:** Không. LWT bảo vệ mutation điều kiện trong phạm vi hỗ trợ, không tự gói transaction nhiều partition. Cần workflow phục hồi hoặc compensation có điều kiện, cùng idempotency.

### Bài tập 7 — Hai datacenter với `LOCAL_SERIAL`

Hai DC đều phục vụ đăng ký username, cùng khóa có thể được claim ở cả hai. Có nên chỉ dựa vào `LOCAL_SERIAL` rồi hứa username duy nhất toàn cluster?

**Đáp án:** Không. Phải kiểm tra phạm vi serial consensus và lựa chọn global authority/`SERIAL` hoặc routing phù hợp, đồng thời kiểm thử tranh chấp xuyên DC trên topology thật.

### Bài tập 8 — Ledger hết TTL

Yêu cầu reserve hàng được dedup bằng một row có TTL 24 giờ. Sau 36 giờ, request cũ được replay. `IF NOT EXISTS` có thể trả true lần nữa không?

**Đáp án:** Có, nếu row/điều kiện tồn tại đã hết hiệu lực. Nếu duplicate lâu hơn 24 giờ gây nguy hiểm, tăng retention hoặc bảo vệ bằng một invariant ở nguồn khác. TTL phải theo hợp đồng idempotency, không chỉ để tiết kiệm disk.

### Bài tập 9 — False nhưng lookup không thấy row

`INSERT IF NOT EXISTS` trả false; ngay sau đó `SELECT` theo primary key trả không có row. Có thể kết luận câu IF trước trả sai không?

**Đáp án:** Không. Một actor khác có thể đã xóa/chuyển claim, hoặc có vấn đề đọc/nhất quán. Khoảng thời gian giữa CAS và SELECT không phải transaction snapshot. Trả UNRESOLVED hoặc đối soát theo protocol; không ghi đè mù quáng.

### Bài tập 10 — Mock cho kết quả false

Test unit mock `wasApplied=false` và xác nhận controller trả 409. Có đủ để chứng minh hai request đồng thời không cùng tạo claim không?

**Đáp án:** Không. Test unit chỉ xác nhận mapping nhánh. Cần integration test cùng business key với Cassandra thật, đủ replica/topology, cùng fault injection/timeout để kiểm tra concurrency và unknown outcomes.

## 18. Checklist review Java/Cassandra LWT

1. **Mục đích:** `IF` đang bảo vệ invariant gì? Có thật cần LWT hay chỉ cần idempotent upsert?
2. **Khóa:** Mọi contender cho cùng business entity có dùng chính xác cùng partition/primary key không?
3. **Chuẩn hóa:** Tenant, username, UUID, số tiền, thời gian, version và request fingerprint có contract thống nhất không?
4. **Condition:** `IF NOT EXISTS`, `IF EXISTS` hay `IF status/version` có thể hiện đầy đủ tiền điều kiện không?
5. **Phân loại:** `wasApplied=true` có được hiểu là thành công *của mutation này*, không phải của cả workflow?
6. **False:** Có phân biệt replay, owner conflict, stale version, missing row và trường hợp chưa đủ bằng chứng?
7. **Exception:** Timeout/connection loss có giữ trạng thái UNKNOWN thay vì ép thành false?
8. **Đối soát:** Sau false/unknown, có bước đọc theo khóa đúng, CL phù hợp, request ID và kiểm tra race?
9. **Idempotency:** Request ID và payload fingerprint ổn định qua retry; retention đủ dài; không sinh ID mới khi retry?
10. **Consistency:** Regular CL và serial CL được chọn theo topology/DC và scope của invariant? Có giới hạn của `LOCAL_SERIAL` không?
11. **Cross-store:** Redis cache, MongoDB document, Neo4j graph, event/outbox và external effects không bị coi là cùng transaction?
12. **Concurrency:** CAS version có chặn lost update, release có owner/fencing token, không tự chỉnh expectedVersion sau false?
13. **Hiệu năng:** Có giới hạn attempts, backoff/jitter, timeout, metric LWT contention và tình trạng khóa nóng?
14. **Test:** Có test [applied] true/false, hai contender, timeout sau commit, row bị xóa sau false, multi-DC và TTL/replay muộn?
15. **Quyền:** Tenant/owner đến từ auth context, không tự tin một UUID đúng format là đủ quyền thay đổi row?

**Kết luận:** Với Cassandra Java Driver, `ResultSet.wasApplied()` là điểm phân nhánh **kết quả LWT đã trả về hợp lệ**. `true` nghĩa là điều kiện được áp dụng cho mutation; `false` nghĩa là mutation điều kiện ấy **không được áp dụng**, nhưng có thể là conflict thật, replay cùng request hoặc một tiền điều kiện không khớp. Timeout và mất kết nối lại là **kết quả chưa xác định**, tuyệt đối không được mặc định thành false. Thiết kế đúng kết hợp business key, request ID/fingerprint, expected version, regular/serial consistency, đối soát sau lỗi và test concurrency thực tế; chỉ như vậy `IF` mới trở thành công cụ bảo vệ bất biến thay vì một boolean bị hiểu sai.
