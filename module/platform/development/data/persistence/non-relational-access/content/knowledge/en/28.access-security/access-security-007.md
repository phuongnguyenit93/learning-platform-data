# Giới hạn câu truy vấn động, phép duyệt đồ thị và truy vấn tốn tài nguyên

## 1. Vì sao truy vấn hợp lệ vẫn có thể là một lỗ hổng?

Một ứng dụng Java cung cấp chức năng tìm sản phẩm, khám phá quan hệ bạn bè trong Neo4j, lọc document MongoDB, đọc bảng Cassandra và tra cứu key Redis. Tất cả request đều được xác thực; tuy nhiên nếu client quyết định trực tiếp cấu trúc truy vấn và phạm vi dữ liệu, một người dùng bình thường vẫn có thể gây ra:

- **Injection**: thay giá trị tìm kiếm thành toán tử, câu truy vấn hoặc biểu thức làm thay đổi logic dự kiến.
- **Truy cập vượt quyền**: bỏ bộ lọc tenant, chọn collection/table/label khác hoặc duyệt qua quan hệ thuộc tenant khác.
- **Resource exhaustion**: quét hàng triệu bản ghi, tạo Cartesian product, đi theo quá nhiều đường trên graph, regex nặng hoặc script Redis tốn CPU.
- **Saturation**: gửi nhiều truy vấn hợp lệ nhưng rất đắt cùng lúc khiến connection pool, CPU, memory, I/O và thread pools hết chỗ.
- **Data exfiltration**: trả kết quả quá lớn, chọn projection chứa trường nhạy cảm hoặc lấy graph neighborhood vốn không được phép xem.
- **Cost amplification**: một request HTTP nhỏ khởi tạo công việc lớn trên nhiều shards/partitions/nodes.
- **Availability degradation**: request dài chiếm tài nguyên, làm request người dùng khác chậm hoặc timeout.

Ví dụ endpoint:

```http
POST /api/graph/traverse
Content-Type: application/json

{
  "startUserId": "U-701",
  "depth": 100,
  "relationshipType": "*",
  "maxResults": 1000000
}
```

Request không cần ký tự SQL injection để nguy hiểm. Độ sâu đồ thị lớn và loại cạnh mở rộng có thể tạo ra số đường đi theo cấp số nhân. Nếu backend tự ghép tham số trên thành Cypher, nó còn mở thêm injection và quyền truy cập ngoài phạm vi.

Một ví dụ khác:

```http
POST /api/search
Content-Type: application/json

{
  "collection": "all-users",
  "filter": {"$ne": null},
  "sort": {"lastLogin": -1},
  "limit": 1000000
}
```

Nếu Java tin toàn bộ request và chuyển thẳng sang MongoDB filter, client có thể chọn một trường/truy vấn mà API không dự định cung cấp.

Bài **“Giới hạn câu truy vấn động, phép duyệt đồ thị và truy vấn tốn tài nguyên”** thuộc chương **Bảo mật truy cập** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi module là Java truy cập NoSQL document, key–value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, đồng thời cân nhắc index, consistency, transaction, hiệu năng, mở rộng và lỗi.

**Mục tiêu:** thiết kế một hợp đồng API mà người dùng chỉ kiểm soát **giá trị và lựa chọn được phép**, còn ứng dụng kiểm soát loại truy vấn, phạm vi quyền, độ sâu, ngân sách thực thi và tài nguyên.

## 2. Threat model: ai có thể gửi truy vấn đắt?

Không chỉ attacker vô danh. Một số tình huống:

| Tác nhân | Quyền đang có | Rủi ro |
| --- | --- | --- |
| Người dùng đã login | Chỉ đọc một tenant | Duyệt sai tenant, request cực đắt |
| Tài khoản bị chiếm | Dùng API hợp lệ | Liên tục quét/đánh cắp dữ liệu |
| API integration của đối tác | Rate limit riêng | Lỗi batch tạo thousands requests |
| Nhân viên nội bộ | Có công cụ truy vấn | Tùy ý sửa filters/labels làm lộ PII |
| Service account | Có quyền rộng trên DB | Một lệnh unsafe tác động cả cluster |
| Developer | Đổi code/API query builder | Bỏ sót điều kiện tenant |
| LLM-generated query | Sinh query từ text tự nhiên | Sinh Cypher/MQL/CQL tốn tài nguyên hoặc không phù hợp quyền |
| Scheduled export job | Được phép đọc nhiều | Cạnh tranh tài nguyên với request UI |

### 2.1. Cần bảo vệ hai tài sản khác nhau

**Tính bí mật/toàn vẹn:** tenant A không nhìn hoặc sửa dữ liệu tenant B; trường nhạy cảm không bị trả ra; command chỉ thực hiện thao tác được cấp quyền.

**Tính sẵn sàng:** một request, một tenant hoặc một job không được dùng quá nhiều CPU, memory, threads, connection leases, network bytes hoặc database work.

Một filter tenant đúng **không tự giới hạn chi phí**. Ngược lại, timeout/limit đúng **không thay authorization**.

### 2.2. Điểm vào cần kiểm soát

- HTTP JSON body/query string.
- GraphQL query/field nesting.
- Search/filter DSL trên UI.
- Cypher/MongoDB pipeline do LLM hoặc agent sinh.
- Admin reporting query.
- Batch import, export và webhook.
- Background fan-out jobs.
- Query parameters truyền từ một service khác mà backend tưởng “tin cậy”.

Dữ liệu có thể trở thành mã truy vấn khi đi qua boundary; **không tin dữ liệu chỉ vì nó đến từ service nội bộ**.

## 3. Bộ ba bảo vệ: cú pháp, quyền, ngân sách

```mermaid
flowchart TD
    IN["Request user / integration"] --> AUTH["Authenticate + resolve principal, tenant"]
    AUTH --> PARSE["Parse typed request, reject unknown fields"]
    PARSE --> ALLOW["Allowlist operations/fields/sorts/relations"]
    ALLOW --> POLICY["Authorize data scope + action"]
    POLICY --> BUDGET["Estimate cost and assign hard limits"]
    BUDGET --> PLAN["Build parameterized query template"]
    PLAN --> DB["Execute with server timeouts, page cap"]
    DB --> VERIFY["Enforce output budget + re-check sensitive data"]
    VERIFY --> OUT["Bounded response / next cursor"]
```

Một request chỉ được thực thi khi cả ba điều kiện đều đạt:

1. **Cú pháp/cấu trúc hợp lệ:** từ các mẫu truy vấn do server kiểm soát.
2. **Phạm vi được phép:** tenant, owner, ACL, data classification và loại thao tác đã được xác minh.
3. **Chi phí có thể chấp nhận:** độ sâu, số IDs, fields, time, scan, memory, concurrency, bytes, rows/paths đều nằm trong budget.

### 3.1. Parameterization không thay authorization

Dù Cypher dùng `$tenantId` an toàn, nếu tenantId lấy trực tiếp từ body mà không đối chiếu principal, attacker vẫn có thể yêu cầu dữ liệu tenant khác.

### 3.2. LIMIT không thay ngân sách thực thi

`LIMIT 20` thường chỉ giới hạn **số hàng đầu ra**, không chứng minh engine chỉ đọc 20 records. Filter không có index, sort toàn bộ, aggregation, graph expansion hoặc join có thể thực hiện rất nhiều công việc trước khi giới hạn output.

### 3.3. Timeout không thay batch/page cap

Nếu mỗi truy vấn mất gần timeout 2 giây và 1.000 requests đến cùng lúc, database vẫn có thể bị quá tải. Cần đồng thời per-request cost budget và **admission control** (rate/concurrency/queue) ở nhiều tầng.

## 4. Câu truy vấn động an toàn là gì?

Một API lọc động có thể hợp lệ:

```json
{
  "filters": {
    "category": "books",
    "minPrice": 100000,
    "maxPrice": 500000
  },
  "sort": "PRICE_ASC",
  "pageSize": 25
}
```

Nhưng client chỉ được chọn từ danh sách **đã định nghĩa**:

```text
Allowed filter fields:
  category: exact match
  price: numeric bounded range
  status: one of ACTIVE/PAUSED

Allowed sorts:
  PRICE_ASC
  PRICE_DESC
  CREATED_DESC

Disallowed:
  arbitrary Mongo operators
  arbitrary field paths
  raw Cypher fragments
  raw Lua scripts
  server side JavaScript
  collection/table/index names
  raw aggregation pipeline
```

Backend biên dịch một **typed request** thành query tree/driver builder, không chuyển toàn bộ JSON từ client thành ngôn ngữ của database.

### 4.1. Phân biệt giá trị với cấu trúc

| Thứ client gửi | Cách xử lý |
| --- | --- |
| `userId="U-701"` | Bind parameter, validate type/length |
| `priceMin=100000` | Bound numeric, validate range |
| `sort="PRICE_ASC"` | Map enum sang field/sort server-defined |
| `relationship="FOLLOWS"` | Allowlist relation names, query template tĩnh |
| `depth=3` | Clamp/reject theo policy và dùng template depth bounded |
| `collection="users"` | Không tin lựa chọn tùy ý; route server-side |
| `query="{ $where: ... }"` | Không nhận raw operator |
| `cypher="MATCH ... DELETE ..."` | Không cho người dùng phổ thông submit |
| `scanCount=1000000` | Cap, và hiểu SCAN COUNT chỉ là hint |

### 4.2. Parameterization có giới hạn

Prepared/bound parameters bảo vệ **giá trị**. Chúng không mặc nhiên hợp lệ với mọi identifier như tên bảng, tên field, label, relationship type hay keyword của query language.

Nếu API cần chọn tên field/label, map từ enum whitelist sang **các template tĩnh**; không nối chuỗi raw từ user. Neo4j các phiên bản mới có dynamic label/type syntax theo capability riêng, nhưng authorization/allowlist vẫn cần thiết và hiệu năng phải đánh giá.

### 4.3. Không tự cho phép JSON operator chỉ vì driver parse được

MongoDB query theo dạng BSON/JSON có các operator như `$ne`, `$or`, `$regex`, `$expr`, `$lookup`. Chúng là ngôn ngữ truy vấn, không phải dữ liệu trung tính. Chuyển thẳng một JSON object do người dùng gửi sang `new Document(userJson)` mà không có allowlist có thể biến input thành **logic**.

## 5. Typed filter DSL giới hạn thay vì raw database query

Ví dụ Java 17+:

```java
public enum ProductSort {
    CREATED_DESC,
    PRICE_ASC,
    PRICE_DESC
}

public record ProductSearchRequest(
    String category,
    Long minPriceMinor,
    Long maxPriceMinor,
    ProductSort sort,
    Integer requestedPageSize
) {}
```

Ở controller, từ chối unknown JSON fields theo cấu hình serialization/request validation của project; không mặc định rằng client được bổ sung `$where` hay `pipeline` rồi backend sẽ bỏ qua an toàn nếu có một parser khác đọc chúng.

### 5.1. Xác thực kiểu và quan hệ trường

```java
public final class SearchPolicy {
    public static final int DEFAULT_PAGE_SIZE = 25;
    public static final int MAX_PAGE_SIZE = 100;

    public static int pageSize(Integer requested) {
        int n = requested == null
            ? DEFAULT_PAGE_SIZE
            : requested;
        if (n < 1 || n > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be 1..100"
            );
        }
        return n;
    }

    public static void validate(ProductSearchRequest req) {
        if (req.minPriceMinor() != null
                && req.minPriceMinor() < 0) {
            throw new IllegalArgumentException(
                "Invalid minPrice"
            );
        }
        if (req.maxPriceMinor() != null
                && req.maxPriceMinor() < 0) {
            throw new IllegalArgumentException(
                "Invalid maxPrice"
            );
        }
        if (req.minPriceMinor() != null
                && req.maxPriceMinor() != null
                && req.minPriceMinor() > req.maxPriceMinor()) {
            throw new IllegalArgumentException(
                "Invalid price range"
            );
        }
        if (req.category() != null
                && req.category().length() > 64) {
            throw new IllegalArgumentException(
                "Category too long"
            );
        }
        pageSize(req.requestedPageSize());
    }
}
```

Số 100 chỉ là **policy minh họa**. Ngoài độ dài String, phải kiểm tra Unicode normalization, enum/allowlisted category, dữ liệu bất thường và required fields theo domain.

### 5.2. Không dùng kiểu nhận raw query String

```java
// Anti-pattern:
public Flux<Document> search(String mongoJsonFilter) {
    return mongo.execute(mongoJsonFilter);
}
```

Một signature nhận query language từ client tạo ra nhiệm vụ bảo mật phức tạp hơn nhiều một typed DSL. Nếu cần tính năng report ad hoc, tách thành **sandboxed privileged reporting service**, với quyền, quota, query analyzer, audit, approval và tài nguyên riêng.

### 5.3. Chọn default deny

Khi client gửi enum sort/filter chưa được định nghĩa, trả 400/422 hợp lý; không “cố chạy” bằng cách dùng tên field từ client. Hệ thống cần predictable query shape để có thể tạo index, đánh giá cost và audit.

## 6. Phân quyền tenant và ACL trước khi tối ưu truy vấn

Một request:

```json
{
  "tenantId": "tenant-B",
  "userId": "U-777",
  "depth": 2
}
```

Nếu caller được xác thực ở tenant-A, không dùng tenant-B trong body làm namespace truy vấn. Backend phải lấy tenant từ principal và kiểm tra quyền truy cập đến `U-777` theo business policy.

### 6.1. Bốn tầng authorization có vai trò khác

1. **Identity**: ai gọi?
2. **Action**: được phép READ/WRITE/GRAPH_EXPLORE/EXPORT hay không?
3. **Data scope**: tenant, project, owner, ACL, classification nào?
4. **Result sensitivity**: những field/path có được trả về hoặc đưa vào logs không?

Graph traversal cần kiểm tra **các node và quan hệ trung gian**, không chỉ node kết quả. Nếu các đường qua tenant B mà kết quả cuối nằm tenant A, vẫn có thể tạo rủi ro leak hoặc side-channel.

### 6.2. Filter ở database nhưng re-authorize khi cần

Push-down tenant/ACL filters giúp giảm scope sớm. Tuy nhiên với dữ liệu nhạy cảm và asynchronous materialized views, ACL trong index có thể stale. Có thể cần kiểm tra quyền authoritative trước serialize response, đặc biệt khi có thu hồi quyền giữa lúc truy vấn chạy.

### 6.3. Không để output khác nhau tiết lộ dữ liệu trái quyền

Nếu API trả "không tồn tại" cho một resource và "bị cấm" cho resource khác, điều này có thể làm lộ sự tồn tại của dữ liệu tùy threat model. Chính sách lỗi và auditing nên nhất quán; không chỉ dựa vào thông báo từ DB.

## 7. Query budget gồm những tài nguyên nào?

Một **query budget** nên định nghĩa giới hạn trên nhiều trục:

| Trục | Ví dụ giới hạn minh họa | Vì sao |
| --- | --- | --- |
| Page size | 1–100 UI results | Response bounded |
| Graph depth | 1–3 hops | Giảm path explosion |
| Relation types | Danh sách ≤3 loại đã duyệt | Chặn quét mọi loại cạnh |
| Seed IDs | ≤20 IDs/request | Tránh fan-out lớn |
| Filter alternatives | ≤5 OR clauses | Giảm combinatorial plans |
| Text input | ≤512 characters | Tránh payload dài, regex nặng |
| Source time | 2s per DB request | Bảo vệ CPU/I/O |
| End-to-end deadline | 3s UI request | Ngăn chờ vô hạn |
| Result bytes | ≤1 MiB per page | Bảo vệ network/heap |
| Per-tenant concurrency | ≤4 heavy queries | Fairness |
| Expensive operations | 1–2 inflight per tenant | Admission control |
| Exports | Async job, chunked | Không cho UI query không giới hạn |
| Queue wait | Bounded | Không tích backlog |

Các giá trị trên **không phải mặc định của MongoDB/Neo4j/Redis/Cassandra**. Chọn theo SLO, benchmark và ngân sách cluster thực tế.

### 7.1. Hard limit khác best-effort hint

- `LIMIT 100`: thường chặn số rows output, không bound scan.
- Driver `batchSize(50)`: giới hạn/hướng dẫn page fetch, không chặn tổng số rows.
- MongoDB `maxTimeMS`/`maxTime`: ngắt công việc theo khả năng server tại các điểm kiểm tra; không phải stopwatch tuyệt đối cho cả HTTP lifecycle.
- Redis `SCAN COUNT 100`: **hint**, không hứa đúng 100 keys hay snapshot.
- Cypher path length bounded: bound độ dài path, không bound số paths khi branching cao.
- Cassandra `LIMIT 100`: giới hạn rows của query, nhưng design có thể vẫn truy vấn partition lớn.
- Client timeout: client ngừng đợi, **không bảo đảm server đã dừng/rollback**.

Dùng các lớp bảo vệ kết hợp, không một magic limit.

### 7.2. Server, driver và HTTP có deadline riêng

```text
HTTP gateway timeout
    -> application request deadline
        -> driver socket/read timeout
            -> database server execution timeout
```

Chúng phải tương thích, có observability. Nếu gateway timeout sớm nhưng DB command tiếp tục nhiều giây, connection pool vẫn có thể bị chiếm; cần cancellation/kill-policy phù hợp, không coi một 504 là tài nguyên đã giải phóng.

### 7.3. Budget theo vai trò

- Viewer: chỉ đọc, filter bắt buộc, depth thấp, row cap nhỏ.
- Analyst: query templates rộng hơn, dashboard budget tách.
- Export worker: authenticated service account, async paging, checkpoint và quota riêng.
- Admin: hoạt động nặng phải qua approval/audit hoặc maintenance window, không đơn giản bypass mọi limit.

## 8. Preflight cost policy: estimate trước, đo khi chạy

Độ tốn của query phụ thuộc cardinality dữ liệu, index, phân phối graph, selectivity, partitions, sort và tải cluster. Một request nhỏ có thể kích hoạt công việc lớn.

### 8.1. Phân loại theo query shape

| Nhóm | Ví dụ | Policy |
| --- | --- | --- |
| Point lookup | MongoDB by indexed tenant+ID | Cho phép với page cap |
| Partition-bounded range | Cassandra by full partition key | Cho phép nếu bucket/limit rõ |
| Bounded graph hop | Neo4j from one indexed seed, depth≤2 | Cho phép có timeout |
| Deep graph expansion | Unlimited variable-length path | Từ chối UI |
| Full collection scan | Unindexed regex + sort | Chặn hoặc chạy job đã duyệt |
| Redis key enumeration | `KEYS *` production | Chặn |
| Server-side script | Redis EVAL user-provided | Chặn |
| Aggregation/report | MongoDB join/group large corpus | Async job/quota, not UI |
| Bulk export | Millions of records | Job dedicated with backpressure |

### 8.2. Query complexity score minh họa

```text
costScore =
  baseCost
  + 4 * OR_clauses
  + 5 * graphDepth
  + 2 * requestedSeedIds
  + 10 * hasUnindexedSort
  + 20 * usesFullScan
```

**Đây là heuristic nội bộ**, không đại diện CPU units của bất kỳ engine. Có thể dùng để admission control nhưng phải hiệu chỉnh với metrics/EXPLAIN thực tế, và thêm hard deny rules cho operations bị cấm.

### 8.3. Một predicate rất chọn lọc có thể đổi execution plan

Có index và filter tenant không tự chứng minh query rẻ nếu sort khác thứ tự index hoặc một predicate không sử dụng index. Theo dõi examined docs, page faults, rows db hits và P99 theo query template, không chỉ đánh giá DSL shape.

## 9. Kế hoạch thực thi và kiểm soát trước khi deploy

Để hiểu truy vấn tốn tài nguyên, dùng đúng công cụ:

| Kho | Công cụ/quan sát | Chú ý |
| --- | --- | --- |
| MongoDB | `explain("executionStats")`, profiler, `docsExamined`, `keysExamined` | Lệnh explain khác runtime workload |
| Neo4j | `EXPLAIN`, `PROFILE`, query logs, DB hits, estimated/actual rows | PROFILE chạy thật và có thể đắt |
| Cassandra | Tracing, query logs/metrics, partition size, driver telemetry | Không có optimizer query plan như SQL chung |
| Redis | `SLOWLOG`, command stats, latency metrics, `SCAN`, search `FT.PROFILE` nếu dùng module | Profiling/expensive commands có overhead |
| Elastic/OpenSearch phụ trợ | Query profile/slowlogs, shard errors | Endpoint tìm kiếm khác query stores |

### 9.1. Neo4j `EXPLAIN` và `PROFILE` khác nhau

`EXPLAIN` xem kế hoạch mà không thực thi câu Cypher; `PROFILE` thực thi và trả thống kê thực tế. Không chạy PROFILE trực tiếp trên một Cypher chưa được duyệt từ người dùng ở production để “xem có tốn tài nguyên không”—bởi chính PROFILE có thể gây tải.

### 9.2. MongoDB `explain` không phải một firewall

Plan analysis hữu ích cho review/index tuning, nhưng optimizer có thể chọn plan khác khi dữ liệu hoặc stats đổi. Với request runtime, vẫn cần timeout, cap, rate limit và query-shape allowlist.

### 9.3. Cassandra xem partition cardinality trước

Một query có đủ partition key vẫn có thể đọc partition quá lớn; đánh giá bucket sizes, clustering ranges, tombstones và các patterns trên data model. Không chỉ kiểm tra statement chứa `WHERE partition_key=?`.

## 10. Bùng nổ số đường đi trong đồ thị

Giả sử graph trung bình mỗi node nối tới `b` node khác. Số lựa chọn path qua `d` bước có thể tăng xấp xỉ:

\[
1 + b + b^2 + \dots + b^d
\]

Đó không phải ước lượng chính xác cho mọi graph (có cycles, cạnh trùng, điều kiện lọc và optimizer), nhưng đủ cho thấy **depth nhỏ vẫn có thể tạo path explosion** khi branching lớn.

Ví dụ branching factor 20, depth 4:

```text
hop 1:            20 candidates
hop 2:           400 candidates
hop 3:         8,000 candidates
hop 4:       160,000 candidates
```

Tổng số paths có thể lớn ngay cả khi cuối cùng chỉ trả `LIMIT 10`.

### 10.1. Path vs reachable nodes

- **Node count**: số node khác nhau được thăm.
- **Edge count**: số quan hệ được xét.
- **Path count**: số cách đi từ seed tới kết quả.
- **Result row count**: số hàng sau filter/distinct/limit.

Một graph chỉ có vài nghìn nodes có thể có rất nhiều paths do cycles/alternate routes. Đổi `RETURN p` thành `RETURN DISTINCT node` có thể giảm response, nhưng engine vẫn có thể phải duyệt nhiều paths trước đó.

### 10.2. Các giới hạn hữu ích

- Neo4j traversal anchored by indexed seed.
- Chọn tập loại relationship đã duyệt.
- Bounded path length, không nhận arbitrary max hops.
- Chặn Cartesian product và multi-seed fan-out.
- Ưu tiên traversal theo business semantics (1–2 hops) thay vì all paths.
- Có hard deadline và bounded output.
- Với high-degree nodes, có chính sách riêng hoặc precomputed neighborhood.
- Cân nhắc graph data modeling để tách tenants/tránh cross-tenant edges.

### 10.3. Giới hạn số kết quả không giải quyết đường đi đắt

`LIMIT 10` có thể áp sau `ORDER BY`, `DISTINCT`, aggregation hoặc path enumeration. Đo physical DB Hits và rows ở các operators; không lấy returned 10 rows làm chứng cứ 10 units work.

## 11. Cypher injection và tên label/relationship động

Ví dụ **không an toàn**:

```java
String cypher =
    "MATCH (u:User {userId: '" + userInput + "'}) " +
    "RETURN u";
```

Nếu userInput chứa dấu nháy, dấu đóng hoặc Cypher fragments, kết quả query có thể thay đổi ngoài ý định. Đừng nối string từ untrusted input vào Cypher.

### 11.1. Bind parameters cho giá trị

```java
String cypher =
    "MATCH (u:User {tenantId: $tenantId, userId: $userId}) " +
    "RETURN u.userId AS id";

Map<String, Object> params = Map.of(
    "tenantId", trustedTenantId,
    "userId", validatedUserId
);
```

`trustedTenantId` lấy từ principal/authorization context; `validatedUserId` đã qua type/length validation. Parameterization ngăn một giá trị `userId` làm thay đổi cấu trúc Cypher.

### 11.2. Không cho client chọn relationship type bằng string tùy ý

```java
// Anti-pattern:
String cypher =
    "MATCH (u)-[:" + inputRelation + "*1.." +
        inputDepth + "]->(v) RETURN v";
```

`inputRelation` và `inputDepth` đang thay cấu trúc query. Dùng enum allowlist và **query templates tĩnh**; kể cả version Neo4j có hỗ trợ dynamic labels/types, vẫn phải kiểm quyền và cost.

### 11.3. Không lộ dynamic Cypher của LLM ra production

Một agent sinh:

```cypher
MATCH (n) RETURN n
```

Câu này hợp lệ nhưng quét toàn graph. Prompt “đừng tạo truy vấn đắt” không phải enforcement. Muốn dùng LLM-to-Cypher, nên chuyển output thành approved AST/query templates, kiểm allowlist/authorization/cost trước chạy, dùng DB role chỉ đọc và quotas; không cho LLM chọn tùy ý `CALL`, `LOAD CSV`, APOC procedure hoặc mutation.

## 12. Neo4j traversal được giới hạn: ví dụ Java Driver

Thiết kế API "tìm người theo dõi trong tối đa 3 bước" thay vì "gửi Cypher bất kỳ".

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

public final class FollowGraphReader {
    private final Driver driver;

    public FollowGraphReader(Driver driver) {
        this.driver = driver;
    }

    public List<String> reachableAccountIds(
        String tenantId,
        String accountId,
        int requestedDepth,
        int requestedLimit
    ) {
        if (requestedDepth < 1 || requestedDepth > 3) {
            throw new IllegalArgumentException(
                "depth must be 1..3"
            );
        }
        if (requestedLimit < 1 || requestedLimit > 50) {
            throw new IllegalArgumentException(
                "limit must be 1..50"
            );
        }

        // Những query shapes được duyệt trước.
        String cypher = switch (requestedDepth) {
            case 1 -> QUERY_DEPTH_1;
            case 2 -> QUERY_DEPTH_2;
            case 3 -> QUERY_DEPTH_3;
            default -> throw new IllegalStateException();
        };

        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            return session.executeRead(
                tx -> tx.run(
                    cypher,
                    Map.of(
                        "tenantId", tenantId,
                        "accountId", accountId,
                        "limit", requestedLimit
                    )
                ).list(record ->
                    record.get("id").asString()
                ),
                TransactionConfig.builder()
                    .withTimeout(java.time.Duration.ofSeconds(2))
                    .build()
            );
        }
    }

    private static final String QUERY_DEPTH_1 =
        """
        MATCH p=(a:Account {tenantId:$tenantId, accountId:$accountId})
                  -[:FOLLOWS*1..1]->(b:Account {tenantId:$tenantId})
        WHERE all(n IN nodes(p) WHERE n.tenantId = $tenantId)
        RETURN DISTINCT b.accountId AS id
        ORDER BY id
        LIMIT $limit
        """;

    private static final String QUERY_DEPTH_2 =
        QUERY_DEPTH_1.replace("*1..1", "*1..2");

    private static final String QUERY_DEPTH_3 =
        QUERY_DEPTH_1.replace("*1..1", "*1..3");
}
```

Đây là **ví dụ hướng dẫn**, chưa phải triển khai hoàn chỉnh. Với project thật, giữ ba template tĩnh riêng hoặc xác minh query templates bằng integration tests, không dùng string replacement trên input. Cần kiểm tra API overload `executeRead`/`TransactionConfig` theo phiên bản Neo4j Driver thực tế.

### 12.1. Điểm an toàn và những điều còn thiếu

- Query **anchored** vào account tenant/user đã xác minh.
- Relationship type `FOLLOWS` không do client quyết định.
- Path depth chỉ trong 1..3; query shape chọn từ allowlist.
- Intermediate nodes được filter theo `tenantId`, không chỉ start/end.
- `LIMIT` kiểm soát output, query timeout thêm giới hạn thời gian.
- Cần thêm **permission check** thực tế: một node tenant hợp lệ vẫn có thể không được phép xem.
- Cần kiểm soát high-degree nodes, index bắt đầu, input length, auth principal và runtime cost.
- Có thể cần tối ưu **điều kiện tenant ngay trong mô hình dữ liệu/cạnh** thay vì lọc sau khi tạo paths.

### 12.2. Vì sao kiểm tra mọi node trên path?

Nếu chỉ kiểm tra `a.tenantId` và `b.tenantId`, path có thể đi xuyên một node `tenant-B` rồi quay lại tenant-A. Điều này vi phạm isolation ở mức quan hệ và có thể tạo side-channel. Điều kiện `all(n IN nodes(p) ... )` làm kết quả không chứa path như vậy, nhưng **không chắc loại trừ công việc đã tiêu tốn trong expansion**; tách graph theo tenant hoặc kiểm soát relationship topology sớm hơn thường tốt hơn.

### 12.3. Session timeout và cancellation không tự rollback side effects khác

Query read nếu timeout thường bị abort theo khả năng server/driver, nhưng nếu một procedure/script ngoài DB đã được gọi, client timeout không chứng minh mọi external side effect bị undo. Dùng read-only roles và chỉ allowlist patterns không có procedure ngoài kiểm soát.

## 13. Neo4j: đừng biến path length bounded thành bảo đảm chi phí

Một truy vấn có `*1..3` tốt hơn `*` không giới hạn, nhưng vẫn có thể rất đắt nếu seed có hàng trăm nghìn outgoing relationships hoặc có nhiều đường vòng.

### 13.1. Tránh enumeration mọi paths không cần thiết

So sánh:

```cypher
// Đắt nếu một tài khoản có hàng triệu đường 1..3 hops:
MATCH p=(a:Account {accountId:$id})-[:FOLLOWS*1..3]->(b)
RETURN p
```

với:

```cypher
// Chỉ hỏi liệu có tồn tại quan hệ trực tiếp:
MATCH (a:Account {tenantId:$tenantId, accountId:$id})
MATCH (b:Account {tenantId:$tenantId, accountId:$otherId})
RETURN EXISTS {
  MATCH (a)-[:FOLLOWS]->(b)
} AS follows
```

Query thứ hai kiểm tra một quan hệ trực tiếp thay vì enumerate paths. Nếu nghiệp vụ cần multi-hop reachability, phải thiết kế riêng query cho depth, tenant scope, direction, constraints và cardinality.

### 13.2. `shortestPath` không phải lời giải vô điều kiện

Shortest path dùng cho yêu cầu tìm đường ngắn nhất, không thay query “mọi đường đi”. Tùy pattern, predicates và graph, shortest-path planning có thể có chiến lược tốn tài nguyên hoặc fallback. Cần kiểm tra plan, giới hạn candidates/depth và tránh dùng thuật toán shortest path cho all-pairs trên toàn graph trong một HTTP request.

### 13.3. `LIMIT` sau `collect` có thể quá muộn

```cypher
// Anti-pattern: gom rất nhiều giá trị rồi mới LIMIT kết quả.
MATCH (a:Account)-[:FOLLOWS*1..4]->(b:Account)
WITH a, collect(b.accountId) AS ids
RETURN a.accountId, ids
LIMIT 20
```

Việc `collect`, path expansion hoặc sort có thể đã tiêu thụ tài nguyên lớn trước `LIMIT`. Thay bằng request anchored one account, bounded depth, candidate cap và projection trả một số IDs hữu hạn.

### 13.4. Chặn Cartesian product

```cypher
// Hai MATCH độc lập có thể nhân mọi tổ hợp.
MATCH (a:Account), (b:Product)
WHERE a.status = 'ACTIVE' AND b.status = 'ACTIVE'
RETURN a, b
LIMIT 10
```

Dù chỉ trả 10 rows, work có thể rất lớn. Dùng các ràng buộc join/relationship xác định và indexes. Với truy vấn arbitrary do người dùng/LLM tạo, reject plans có `CartesianProduct` khi policy không cho phép; cần xem plan thực tế.

### 13.5. High-degree node cần budget đặc biệt

Một user có 10 connections khác user có 10 triệu connections. Chỉ kiểm `depth=2` không đủ; đo degree distribution, đặt ngưỡng/hard cap theo business policy, cân nhắc precompute/read model hoặc async job cho supernode. Nếu API cần trả toàn bộ, chuyển sang paging theo relationship/document ID với quota thay vì tạo toàn bộ path objects trong memory.

## 14. Neo4j: kiểm soát procedures, dynamic labels và write privileges

Một ứng dụng tìm kiếm graph thông thường không nên có quyền tạo schema, xóa nodes, thực hiện import hoặc gọi bất kỳ procedure không cần thiết.

### 14.1. Read role có phạm vi nhỏ

- Chỉ cấp quyền MATCH/READ cần thiết theo mô hình graph/edition.
- Không cấp WRITE cho service chỉ tìm kiếm.
- Không cấp DBMS administration, procedure execution rộng hoặc external file/network access không cần.
- Tách service account cho reports nặng.
- Không dựa vào regex lọc từ khóa `DELETE` trên chuỗi query; đó không phải parser/authorization.

Neo4j RBAC/graph privileges thay đổi theo edition/version. Phải xác minh quyền cụ thể với server đang dùng.

### 14.2. Procedures và APOC phải có allowlist

`CALL` có thể gọi procedures tải dữ liệu, cập nhật graph hoặc thực thi chức năng phức tạp. Nếu client có thể tự ghép `CALL apoc.*`, hậu quả không chỉ là hiệu năng mà còn đọc/ghi, network và filesystem tùy quyền/cấu hình.

Dùng **query templates** và quyền DB tối thiểu; không nhận raw procedure name từ client.

### 14.3. Dynamic label/type là một phần của policy

Những labels như `Person`, `Invoice`, `Secret` không được đổi tùy ý bằng input. Chọn từ enum đã kiểm quyền rồi map sang query templates tương ứng. Một số Cypher versions hỗ trợ dynamic label/type matching; vẫn phải kiểm xem query shape có sử dụng index và tránh full graph scan.

### 14.4. Multi-tenant graph cần xác minh đường đi, không chỉ điểm cuối

Trong mô hình dùng chung database, việc gắn `tenantId` trên nodes có thể vẫn cho phép đường đi qua nodes thuộc tenant khác nếu relationship không được kiểm soát. Bảo đảm invariants ở **write path** (không tạo cạnh cross-tenant trái phép) giúp query an toàn/nhanh hơn chỉ lọc sau traversal.

## 15. Neo4j: index, EXPLAIN, PROFILE và query timeout

Một truy vấn anchored:

```cypher
MATCH (a:Account {tenantId:$tenantId, accountId:$accountId})
RETURN a.accountId
```

Nên có index composite phù hợp:

```cypher
CREATE INDEX account_tenant_id IF NOT EXISTS
FOR (a:Account) ON (a.tenantId, a.accountId)
```

Đây là ví dụ schema Neo4j, không phải lệnh bắt buộc mỗi request. Khi identity là duy nhất, có thể dùng **uniqueness constraint** phù hợp để đảm bảo invariants và hỗ trợ lookup.

### 15.1. Review plan trước khi cấp quyền chạy truy vấn mới

```cypher
EXPLAIN
MATCH (a:Account {tenantId:$tenantId, accountId:$accountId})
RETURN a.accountId
```

Kiểm các operators như node index seek/scan, expand, sort, aggregation, Cartesian product; so với data distribution thật. Một plan estimate tốt vẫn cần production metrics vì graph degree và cache thay đổi.

### 15.2. PROFILE có side effects khi query có write

`PROFILE` thực thi truy vấn để đo thực tế. Không PROFILE một query bất kỳ từ người dùng vì nó có thể chứa mutation/procedure và tác động dữ liệu. Chạy trong staging/read-only context, có deadline và query đã được kiểm chứng.

### 15.3. Transaction timeout và managed retry

Driver transaction config có timeout theo capability server/driver, nhưng client-side timeout không tạo rollback cho side effects ở các hệ ngoài DB. Managed transaction callback có thể được thực thi lại với transient errors; không gửi email/Redis INCR bên trong callback nếu không idempotent.

### 15.4. Page/cursor cũng cần policy

Một API graph trả nhiều records phải có page cap, sort ổn định và cursor được ký/gắn tenant/query fingerprint khi cần. Với kết quả graph biến động, pagination không tự snapshot. Không dùng `SKIP 1000000` rồi tin `LIMIT 20` khiến truy vấn rẻ.

## 16. MongoDB: NoSQL injection qua document/filter động

MongoDB cho phép ứng dụng tạo query bằng BSON filter. Không an toàn khi chuyển nguyên JSON bất kỳ từ request thành filter:

```java
// Anti-pattern: cả operator có thể bị client kiểm soát.
Document filter = Document.parse(rawRequestBody);
collection.find(filter);
```

Một client có thể dùng cấu trúc như:

```json
{
  "email": {"$ne": null}
}
```

thay cho giá trị email bằng chuỗi. Nếu ứng dụng dự tính lọc bằng `email == "a@example.com"`, việc nhận object operator có thể làm điều kiện khác hẳn và trả nhiều tài liệu.

### 16.1. Không coi mọi JSON là dữ liệu khi ở vị trí query

`{"email": {"$ne": null}}` có nghĩa đặc biệt trong MongoDB filter, không giống một object domain bình thường. Cần parse request vào DTO có **String email**, reject object cho field String và build filter bằng API typed.

### 16.2. Chặn query operators không được cấp

Tùy chức năng, không cho client quyết định:

- `$where`/server-side scripting.
- `$expr`, nested dynamic expressions.
- `$regex` tùy ý và unanchored.
- `$lookup`, `$graphLookup`.
- `$function`, `$accumulator` trong aggregation.
- `$unionWith` hoặc dynamic collection name.
- `$out`, `$merge` trong read-only report.
- Deeply nested `$and/$or` với hàng nghìn nhánh.
- Geospatial queries với radius cực lớn nếu không có budget.

Đó không có nghĩa những operator này đều xấu; chúng chỉ **không an toàn khi người dùng tự điều khiển mà thiếu policy và cost guard**.

### 16.3. Không chỉ “lọc dấu $”

Nếu code cho phép raw MongoDB query JSON, viết regex loại key bắt đầu bằng `$` không đủ: dot notation, nested objects, arrays, dynamic field paths và logic khác vẫn có thể gây rủi ro. Tốt nhất là **không nhận raw database AST**, mà build từ một allowlisted semantic request.

## 17. MongoDB Java Sync Driver: build filter bằng API có cấu trúc

Dùng `Filters`, `Sorts`, `Projections` để giữ cấu trúc do server quyết định.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import com.mongodb.client.model.Projections;
import org.bson.Document;
import org.bson.conversions.Bson;

public final class ProductSearchDao {

    public List<Document> search(
        MongoCollection<Document> products,
        String trustedTenantId,
        ProductSearchRequest request
    ) {
        SearchPolicy.validate(request);

        List<Bson> conditions = new ArrayList<>();
        conditions.add(Filters.eq("tenantId", trustedTenantId));
        conditions.add(Filters.eq("status", "ACTIVE"));

        if (request.category() != null) {
            conditions.add(
                Filters.eq("category", request.category())
            );
        }
        if (request.minPriceMinor() != null) {
            conditions.add(
                Filters.gte(
                    "priceMinor", request.minPriceMinor()
                )
            );
        }
        if (request.maxPriceMinor() != null) {
            conditions.add(
                Filters.lte(
                    "priceMinor", request.maxPriceMinor()
                )
            );
        }

        ProductSort selectedSort = request.sort() == null
            ? ProductSort.CREATED_DESC
            : request.sort();

        Bson sort = switch (selectedSort) {
            case CREATED_DESC -> Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.ascending("_id")
            );
            case PRICE_ASC -> Sorts.orderBy(
                Sorts.ascending("priceMinor"),
                Sorts.ascending("_id")
            );
            case PRICE_DESC -> Sorts.orderBy(
                Sorts.descending("priceMinor"),
                Sorts.ascending("_id")
            );
        };

        int pageSize = SearchPolicy.pageSize(
            request.requestedPageSize()
        );

        return products.find(Filters.and(conditions))
            .sort(sort)
            .limit(pageSize)
            .batchSize(Math.min(pageSize, 50))
            .maxTime(2, TimeUnit.SECONDS)
            .projection(Projections.fields(
                Projections.include(
                    "productId", "title",
                    "priceMinor", "createdAt"
                ),
                Projections.excludeId()
            ))
            .into(new ArrayList<>());
    }
}
```

Điểm bảo vệ:

- Tenant ID phải đến từ principal đáng tin, không lấy từ request.
- Status bị cố định theo nghiệp vụ.
- Fields, filters và sorts nằm trong allowlist.
- Page size bị chặn.
- Query server max time được đặt theo policy.
- Chỉ trả các fields cần thiết.

### 17.1. Mẫu này chưa giải quyết toàn bộ cost

Nếu `category` quá phổ biến, range rộng hoặc sort không có index, query vẫn có thể scan/sort nhiều bản ghi trước `limit`. Phải có indexes, explain/stats, per-tenant quota và monitoring.

### 17.2. Projection không phải row-level authorization

`Projections.include` chỉ chọn fields. Nếu có document cùng tenant nhưng ACL khác, filter tenant chưa đủ; cần kiểm business permission khi truy vấn và/hoặc trước response, đặc biệt với revoked access.

### 17.3. Có thể dùng `hint` nhưng không thay benchmark

MongoDB hỗ trợ index hints trong driver, song hardcode hint cho mọi workload có thể gây plan sai khi distribution đổi hoặc index không còn. Dùng sau review và migration policy; theo dõi performance theo query shape và fail rõ khi schema không tương thích.

## 18. MongoDB: regex và text search cần giới hạn riêng

Một API search cho phép nhập tên gần đúng thường nguy hiểm nếu biến input thành regex tùy ý.

### 18.1. Không chuyển chuỗi người dùng thành regex ngôn ngữ

```java
// Anti-pattern: client kiểm soát pattern, có thể đắt.
Filters.regex("displayName", userPattern);
```

Các regex phức tạp có thể gây CPU nặng khi xử lý nhiều documents. Ngay cả pattern hợp lệ cũng có thể không dùng index, nhất là substring/unanchored hoặc case-insensitive tùy collation và index.

### 18.2. Escape input khi yêu cầu literal search

```java
String normalizedPrefix = validateAndNormalizePrefix(
    userText
);

java.util.regex.Pattern safePattern =
    java.util.regex.Pattern.compile(
        "^" + java.util.regex.Pattern.quote(normalizedPrefix)
    );

Bson filter = Filters.and(
    Filters.eq("tenantId", trustedTenantId),
    Filters.regex("normalizedName", safePattern)
);
```

`validateAndNormalizePrefix` là hàm do ứng dụng định nghĩa (giới hạn độ dài, ký tự, Unicode và non-empty). Escape chống input trở thành regex operator, **không bảo đảm indexed/cheap**. Với search phức tạp, cân nhắc dedicated text/search index, prefix field/index, tokenization và query limits phù hợp.

### 18.3. Tránh user-defined regex trên dữ liệu nhạy cảm

Ngay cả nếu có timeout, unindexed regex trên collection lớn tạo side-channel latency/đếm kết quả và ảnh hưởng users khác. Chọn allowlisted filter/mode, rate limit và query plans thay vì cho phép arbitrary regex theo quyền viewer.

### 18.4. Text search/vector search cũng không vô hạn

Full-text, Atlas Search hoặc vector search có options cho topK, filters, index, scoring. Kiểm hard cap k, result window, tenant filter, ranking pipeline và cost; không để user yêu cầu top 1 triệu documents rồi lọc quyền ở Java.

## 19. MongoDB aggregation pipeline: hạn chế fan-out và memory

Aggregation mạnh nhưng có thể tốn tài nguyên hơn `find`:

- `$unwind` nhân mỗi document thành nhiều rows.
- `$group` tích lũy state theo số keys.
- `$sort` có thể phải xử lý tập dữ liệu lớn.
- `$lookup` kết hợp collection, dễ nở cardinality.
- `$graphLookup` đệ quy theo đồ thị.
- `$facet` chạy nhiều sub-pipelines.
- `$unionWith` mở rộng thêm nguồn.
- `$out`/`$merge` ghi dữ liệu, không phải phép đọc thuần túy.

### 19.1. Pipeline do server xây dựng

```java
List<Bson> pipeline = List.of(
    Aggregates.match(
        Filters.and(
            Filters.eq("tenantId", trustedTenantId),
            Filters.eq("status", "ACTIVE")
        )
    ),
    Aggregates.group(
        "$category",
        Accumulators.sum("count", 1)
    ),
    Aggregates.sort(Sorts.descending("count")),
    Aggregates.limit(20)
);
```

Đây là pipeline **tĩnh**, không nhận `$group`, `$lookup` hay `$facet` thô từ client. Với tập dữ liệu lớn, việc group toàn corpus vẫn có thể đắt dù cuối cùng trả 20 rows; cần asynchronous reporting, materialized aggregates hoặc quota riêng.

### 19.2. `$graphLookup` cần ranh giới

MongoDB `$graphLookup` hỗ trợ `maxDepth` và `restrictSearchWithMatch`. Nếu dùng recursive search qua user-controlled seed, giới hạn maxDepth cứng, tenant scope và tập con dữ liệu được phép. Đừng coi `maxDepth` nhỏ là đủ vì branching factor có thể lớn.

### 19.3. `allowDiskUse` không phải biện pháp giới hạn

Cho phép disk spill có thể giúp query hoàn tất thay vì vượt memory, nhưng cũng làm I/O/disk bị chiếm. Không bật vô điều kiện cho arbitrary reports rồi coi là an toàn. Quản lý permissions, staging disk, concurrency, time budget và workload isolation.

### 19.4. Đặt `$match` sớm khi đúng semantics

Một `$match` theo tenant và thời gian ở đầu pipeline thường giúp thu hẹp dữ liệu trước group/unwind, nhưng cần kiểm optimizer và semantic correctness; không tự tái sắp xếp các stage nếu thay đổi ý nghĩa kết quả.

## 20. MongoDB: pagination, indexes và chi phí quét

### 20.1. `skip` sâu có thể rất đắt

```java
products.find(filter)
    .sort(sort)
    .skip(1_000_000)
    .limit(20);
```

Ngay cả với index, offset sâu có thể cần bỏ qua nhiều items. Client không nên được yêu cầu pageNumber vô hạn khi app mong phục vụ p99 thấp.

Dùng **seek/keyset pagination** theo tuple sort fields ổn định; với cursor phức tạp, ký/token hóa vị trí và gắn tenant/query/sort/expiry để client không đổi scope giữa các trang.

### 20.2. Index theo query thực tế

Ví dụ:

```javascript
db.products.createIndex({
  tenantId: 1,
  status: 1,
  category: 1,
  createdAt: -1,
  _id: 1
})
```

Đây là gợi ý index cho một query shape, không phải index tối ưu chung cho tất cả sorts/filters. Index về `priceMinor` hoặc cardinality khác có thể cần index riêng; phải dùng `explain("executionStats")` và workload.

### 20.3. `maxTimeMS` không phải hard cap CPU toàn cluster

Một `maxTime` trên query là giới hạn phía MongoDB theo semantics server. Server chỉ có thể ngắt operation tại các điểm interrupt phù hợp; command đã gửi, connection cleanup và cascading side effects cần xử lý riêng. Đừng biến driver `MongoExecutionTimeoutException` thành “không có kết quả” hoặc retry vô hạn.

### 20.4. Cursor vẫn cần cleanup

Một `FindIterable` có thể mở server cursor. Khi xử lý streaming nhiều batches, phải đóng cursor khi complete/error/cancel theo driver API; dùng try-with-resources khi phù hợp. Connection pool không cần đóng theo mỗi HTTP request, nhưng lease/cursor không nên rò.

## 21. MongoDB: query không chỉ là đọc

Bảo mật truy vấn còn bao gồm mutation tốn tài nguyên hoặc thay đổi quá nhiều documents:

- `updateMany` với filter rộng có thể sửa hàng triệu documents.
- `deleteMany` với query do client quyết định có thể xóa cả tenant/corpus.
- Bulk writes có thể giữ connections/locks và tạo retry pressure.
- Index creation/rebuild hoặc aggregation output không nên thuộc viewer API.

### 21.1. Tách quyền READ và MUTATE

Dùng API commands có intent cụ thể:

```text
PATCH /products/{id}
  -> update one product
  -> filter tenantId + productId + version
  -> allowed fields only
  -> expected modified count
```

Không cung cấp:

```text
POST /mongodb/execute
  body: {op: "updateMany", filter: ..., update: ...}
```

### 21.2. Kiểm tra matchedCount và conflicts

Một mutation conditional theo id/version có thể trả matchedCount=0 vì stale revision hoặc không có quyền/record. Không tự retry bằng cách bỏ version filter. Phải phân biệt conflict, not found và permission theo domain policy.

### 21.3. Hủy HTTP không chứng minh write chưa commit

Nếu server nhận lệnh rồi gateway timeout, client có thể không biết outcome. Không retry `$inc` hoặc `deleteMany` tùy ý; dùng operation ID, idempotent commands, ledger hoặc đối soát. Giới hạn query time và transaction time vẫn cần correctness protocol.

## 22. Cassandra: giới hạn bắt đầu từ partition key

Cassandra là wide-column distributed store với mô hình query-oriented. Tránh coi nó như một RDBMS có thể chạy mọi filter tùy ý.

Một bảng dành cho truy vấn bounded:

```cql
CREATE TABLE events_by_tenant_bucket (
  tenant_id text,
  bucket text,
  occurred_at timeuuid,
  event_id uuid,
  payload text,
  PRIMARY KEY ((tenant_id, bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC);
```

Đây là schema minh họa. `(tenant_id,bucket)` là **partition key**, các clustering columns giúp range/order trong một partition. Thiết kế bucket theo số lượng data và retention; một tenant lớn nhồi toàn lịch sử vào một partition vẫn có thể tạo hot/huge partition.

### 22.1. Query định vị partition

```cql
SELECT event_id, occurred_at, payload
FROM events_by_tenant_bucket
WHERE tenant_id = ?
  AND bucket = ?
LIMIT ?
```

Giới hạn dữ liệu theo tenant/bucket và số rows. Với phân trang thực tế, cần paging state+server/driver page sizes; `LIMIT` vẫn khác `page size` và không tạo snapshot nhiều requests.

### 22.2. `ALLOW FILTERING` không phải tính năng cho UI search động

Một câu `SELECT ... ALLOW FILTERING` có thể khiến cluster scan lượng dữ liệu rất lớn hoặc thất bại khi load tăng, tùy schema/where/index. Không bật nó làm giải pháp cho API chấp nhận field tùy ý. Thiết kế bảng/materialized projection phù hợp **truy vấn được phép**, hoặc dùng search store nếu thật sự cần ad hoc filters.

### 22.3. Những thao tác không rẻ chỉ vì dùng CQL

- Truy vấn thiếu partition key.
- `IN` với danh sách hàng nghìn partition keys.
- Large partitions, nhiều tombstones.
- `COUNT(*)` trên corpus lớn.
- Broad range scans/multi-partition queries.
- Unbounded parallel queries từ batch endpoint.
- LWT/CAS heavy contention.
- Logged batches để gom hàng loạt partitions tùy tiện.

Tài nguyên và consistency của Cassandra yêu cầu benchmark theo partition distribution.

## 23. Java Cassandra Driver: prepared statement + page cap

Ví dụ driver 4.x với prepared statement, bind values và timeout:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class CassandraEventsDao {
    private final CqlSession session;
    private final PreparedStatement prepared;

    public CassandraEventsDao(CqlSession session) {
        this.session = session;
        this.prepared = session.prepare(
            """
            SELECT event_id, occurred_at, payload
            FROM events_by_tenant_bucket
            WHERE tenant_id = ?
              AND bucket = ?
            LIMIT ?
            """
        );
    }

    public ResultSet firstPage(
        String trustedTenant,
        String verifiedBucket,
        int requestedLimit
    ) {
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException(
                "limit must be 1..100"
            );
        }

        BoundStatement stmt = prepared.bind(
                trustedTenant,
                verifiedBucket,
                requestedLimit
            )
            .setPageSize(Math.min(requestedLimit, 50))
            .setTimeout(Duration.ofSeconds(2));

        return session.execute(stmt);
    }
}
```

**Giới hạn cần hiểu:** trả về `ResultSet` và `setPageSize(50)` không tự chứng minh bên gọi chỉ đọc 50 rows. `LIMIT ?` kiểm soát tổng rows của query này theo CQL; nếu application cần một API DTO, nên convert tối đa requestedLimit rows và không để người dùng tự tăng limit hoặc page endless.

### 23.1. Prepared statements không giúp query thiếu partition key

Bind markers giải quyết cấu trúc và escaping values, không biến `ALLOW FILTERING` hoặc scan không giới hạn thành truy vấn rẻ. Bảng/index phải phục vụ các query shapes đã duyệt.

### 23.2. Bound list sizes và partitions fan-out

Một API `getEventsForUsers(List<String> userIds)` phải cap số IDs, cân nhắc batching có concurrency giới hạn và hot partitions. Đừng nối một danh sách 50.000 identifiers thành CQL `IN (...)` rồi gửi một request lớn.

### 23.3. Cassandra permissions không thay row isolation

Cassandra roles có thể hạn chế keyspace/table, nhưng ứng dụng đa tenant chung table thường phải tự áp **trusted tenant partition key**. Nếu user điều khiển `tenant_id` ở CQL bind, DB role đọc table có thể vẫn đọc tenant khác.

## 24. Cassandra: query tốn tài nguyên và consistency costs

### 24.1. Consistency level là một chi phí

`LOCAL_QUORUM`, `ONE` và các mức khác thay đổi replication/latency và guarantee. Không tự giảm consistency cho một request “nặng” để nó nhanh hơn mà không xem xét correctness; policy cần kết hợp business requirement và topology.

### 24.2. LWT/CAS không phải path mặc định cho mọi read/write

LWT dùng Paxos/consensus rounds, có chi phí và contention. Chỉ dùng khi cần conditional correctness, không thay mọi upsert bằng `IF NOT EXISTS` rồi cho hàng nghìn requests đồng thời tới một hot key.

### 24.3. Batch CQL không phải bulk throughput thần kỳ

Logged batches trải nhiều partitions có overhead và không nhằm dùng làm “bulk loader” không giới hạn. Nếu cần ingest lớn, dùng driver concurrency/backpressure và partition-aware writes theo hướng dẫn Cassandra. Chặn batch size/partition counts trong API.

### 24.4. Paging state là opaque và phải kiểm soát scope

Nếu client được trả paging token, ký/xác thực và ràng query fingerprint, tenant, query parameters, page size và expiration theo protocol. Không trộn paging state của một câu CQL vào câu khác, không chỉnh bytes hoặc dùng nó như CDC cursor/snapshot.

## 25. Redis: `KEYS`, `SCAN` và liệt kê keyspace

Redis thường rất nhanh cho point lookups, nhưng điều đó không có nghĩa mọi command đều rẻ. Một API cho phép user tìm mọi key có prefix có thể trở thành full keyspace scan.

### 25.1. Vì sao không dùng `KEYS *` trong API production?

```redis
KEYS *
```

`KEYS` có thể duyệt toàn keyspace và trả rất nhiều keys trong một command, tác động tới latency những requests khác. Không dùng cho UI endpoint, worker theo request người dùng hoặc periodic task không có isolation.

Ngay cả:

```redis
KEYS tenant:trusted:*
```

vẫn có thể quét keyspace lớn; pattern không biến command thành index lookup theo prefix.

### 25.2. `SCAN` là incremental nhưng không miễn phí

```redis
SCAN 0 MATCH tenant:trusted:products:* COUNT 100
```

`SCAN` trả cursor cho lần tiếp và một số keys; `COUNT` là **gợi ý cho công việc của một lượt**, không đảm bảo đúng 100 keys hoặc chỉ duyệt 100 keys trên toàn keyspace. Hoàn thành một lượt full scan có độ phức tạp liên quan toàn keyspace.

Không đặt `SCAN` trong mỗi request API và cho 10.000 users chạy đồng thời nếu có thể thiết kế **index/Set/Sorted Set** theo tenant hoặc query lookup trực tiếp.

### 25.3. SCAN không phải snapshot

Khi keys được thêm/xóa trong lúc scan:

- Có thể nhận key lặp.
- Có thể không thấy tất cả keys vừa được thêm.
- Những keys tồn tại xuyên suốt lượt scan có guarantees riêng theo Redis SCAN contract, nhưng không có snapshot nhất quán tại một thời điểm.
- Cursor `0` nghĩa là lượt iterate kết thúc, không chứng minh tập keys tại T0 đã được snapshot.

Nếu job phải xử lý mỗi entity exactly-once logic, thêm dedup/idempotency và dùng nguồn authoritative/snapshot/cursor policy phù hợp.

### 25.4. Không đưa ký tự glob từ client vào `MATCH`

Redis glob patterns có `*`, `?`, `[...]`. Nếu client đưa raw prefix chứa ký tự glob rồi backend nối `MATCH prefix*`, nó có thể mở rộng phạm vi ngoài dự định.

Nên tạo key prefix từ **trusted tenant identifier đã được encode** và namespace tĩnh, không xây glob query từ user string chưa validate.

### 25.5. Bảo vệ SCAN worker nếu thực sự cần

- Chỉ admin/background jobs được quyền iterate.
- Giới hạn max scan iterations, duration và total result count.
- Có incremental cursor/checkpoint ở job, không lưu token như snapshot.
- Không xếp hàng vô hạn các SCAN đồng thời.
- Filter/prefix theo server policy; không cho chọn database/keyspace bất kỳ.
- Đo elapsed time, total keys examined/returned và impact lên Redis latency.

## 26. Redis: thiết kế key schema để query bounded

Thay vì hỏi “toàn bộ keys có chứa product-A”:

```text
all tenants / every product key -> SCAN whole keyspace
```

tạo cấu trúc phục vụ truy vấn cụ thể:

```text
product:{tenantId}:{productId}             -> HASH/STRING
products_by_category:{tenantId}:{category} -> SET
top_products:{tenantId}                    -> SORTED SET
recent_products:{tenantId}                 -> SORTED SET
```

Đây là **read models/indexes do ứng dụng quản lý**. Cần đồng bộ create/update/delete và TTL giữa base data với secondary structures, nếu không danh sách có thể chứa stale IDs. Redis Cluster hash tags cũng có rules riêng; đặt key phù hợp topology/atomic operations, không tự tin mọi multi-key script chạy qua các hash slots.

### 26.1. Java `StringRedisTemplate` đọc top-N từ sorted set

```java
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RankingsDao {
    private final StringRedisTemplate redis;

    public RankingsDao(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Set<String> topProducts(
        String trustedTenantId,
        int requestedSize
    ) {
        if (requestedSize < 1 || requestedSize > 50) {
            throw new IllegalArgumentException(
                "size must be 1..50"
            );
        }

        String key =
            "top_products:" + encodeInternalTenantKey(
                trustedTenantId
            );

        return redis.opsForZSet()
            .reverseRange(key, 0, requestedSize - 1);
    }
}
```

`encodeInternalTenantKey` là helper server-side do ứng dụng định nghĩa. Các methods/phương thức Redis đã dùng cho một **key xác định**, thay cho quét mọi keys. Tuy nhiên một sorted set cực lớn hoặc có biến động mạnh vẫn cần đo resource/consistency; keys phải do principal đáng tin cậy quyết định.

### 26.2. TTL/eviction là correctness concern

Nếu secondary set tồn tại lâu hơn record gốc, index có stale IDs. Nếu record gốc tồn tại nhưng secondary set bị evict, kết quả thiếu. Thiết kế event-driven update, TTL policy, reconciliation và cách xử lý cache miss phù hợp.

### 26.3. Redis multi-key operations và Cluster

Một số lệnh/script chỉ hợp lệ trên keys cùng hash slot trong Redis Cluster. Đừng gộp nhiều tenant keys vào một script xuyên slots rồi kỳ vọng atomicity/latency như single node. Key naming/partitioning có ảnh hưởng security isolation và throughput.

## 27. Redis: Lua, Functions, SORT và RediSearch

### 27.1. Không cho user submit raw Lua/EVAL

```redis
EVAL "<user-controlled-script>" 0
```

Đây là một capability nguy hiểm khi client có thể chạy mã trên Redis server theo quyền thực tế của account. Dùng **server-owned, reviewed scripts** với script digest/registered functions, validate `KEYS`/`ARGV`, cap loops/sizes và RBAC/ACL. Không cấp quyền scripting nếu ứng dụng chỉ cần GET/SET/ZRANGE.

### 27.2. Script có thể chặn xử lý request khác

Redis xử lý command execution theo kiến trúc chủ yếu tuần tự ở lõi logic; một script loop lớn có thể làm tăng latency toàn server. `lua-time-limit` chủ yếu là ngưỡng để phát hiện/cảnh báo scripting chạy quá lâu, không phải hard CPU timeout an toàn. Sau khi script đã ghi, việc kill an toàn có giới hạn theo Redis contract.

**Không dựa vào HTTP timeout để tin một Redis write script đã dừng**.

### 27.3. Những command có chi phí ẩn

- `SORT` trên collection lớn.
- `SMEMBERS` trả toàn bộ huge set (thay bằng `SSCAN` hoặc key schema/paging phù hợp).
- `LRANGE 0 -1` trên list lớn.
- `ZRANGE 0 -1` trên sorted set lớn.
- `HGETALL` trên hash có hàng triệu fields.
- `SUNION`/`SINTER` với tập lớn, hoặc materialize result rất lớn.
- `EVAL` lặp/scan nhiều keys.
- Search index query với limit/topK tùy ý.

Đối với UI, ưu tiên các command có **bounded range/result sizes** và kiểm tra cardinality của dữ liệu.

### 27.4. Redis Search/RediSearch query DSL cần policy

Khi dùng Redis Search/Redis Stack `FT.SEARCH` hoặc vector KNN:

- Query syntax có operators và escaping riêng; không nối chuỗi raw untrusted input.
- Bind/escape hoặc build query theo allowlisted AST của module đang dùng.
- Cap `LIMIT`, KNN `K`, query terms, filter clauses.
- Giới hạn sorting, document fields, highlighting, aggregation.
- Giới hạn per-tenant/ad-hoc search quotas.
- Dùng `FT.PROFILE` trong môi trường kiểm soát để hiểu chi phí.
- Kiểm tra product/version/module cụ thể; Redis core và Redis Search không cùng command set.

### 27.5. Redis ACL và key patterns

Redis ACL có thể hạn chế command categories, key patterns hoặc channels tùy version. Không cấp `@all` cho một ứng dụng cache chỉ GET/SET. Nếu multi-tenant shared Redis với một app credential, **ACL của Redis không tự có identity người dùng cuối**: app phải enforce tenant mapping và key namespace.

## 28. Giới hạn connection pool, pipeline và batch

Một query/request có thể sinh ra 1.000 database commands (N+1 problem). Dù từng command rẻ, tổng request đắt.

### 28.1. N+1 và multi-store fan-out

```text
GET /users/U701/friends/recommendations

Neo4j -> 1 query for 500 friend IDs
MongoDB -> 500 finds
Redis   -> 500 GETs
Cassandra -> 500 partition queries
```

Thay bằng batch APIs có giới hạn size, concurrency và fields; cân nhắc read model/precomputation. Không bọc toàn bộ trong `flatMap(id -> dbCall(id))` không giới hạn rồi nghĩ reactive tự bảo vệ pool.

### 28.2. Pipeline lớn không phải free

Redis pipelining giảm round trips nhưng nếu client gửi 100.000 commands và chờ toàn bộ replies, có thể giữ nhiều output buffers/memory. Cap batch size/bytes/in-flight, backpressure và đo P99 của tenant khác.

### 28.3. Pool starvation ảnh hưởng request lành tính

Nếu các heavy queries chiếm hết Neo4j sessions/Mongo connections/Redis sockets/Cassandra channels, point lookups cũng timeout. Có thể:

- Dùng pool/quota riêng cho heavy jobs.
- Tách traffic UI và export.
- Bounded queue + fail fast khi không còn capacity.
- Per-tenant fairness và global cluster admission limit.
- Circuit breaker để tránh retry storm.

### 28.4. Multiple pools không thay tenant authorization

Tách pool/service account cho report workload giảm ảnh hưởng availability, nhưng query vẫn phải được lọc đúng tenant/ACL, giới hạn projection và audit.

## 29. Tài nguyên bị dùng ở đâu trong một request?

```mermaid
flowchart TD
    H["HTTP request"] --> F["Auth + typed DSL"]
    F --> R["Rate/Concurrent permits"]
    R --> Q["Query plan + DB timeout"]
    Q --> DB["Mongo / Neo4j / Redis / Cassandra"]
    DB --> READ["Driver batch/cursor buffers"]
    READ --> MAP["Java mapping + enrichment"]
    MAP --> OUT["Response serialization + network"]
    Q -. "On failure" .-> C["Cancellation + resource cleanup"]
    MAP -. "Output too large" .-> C
    OUT -. "Client disconnect" .-> C
```

Những rủi ro ngoài database:

- Codec decode một document payload nhiều MB.
- Deserialize nested objects sâu vào JVM.
- `collectList()` trên Flux hàng triệu rows.
- Join/fan-out ở Java khiến memory tăng.
- Reranking 10.000 candidates bằng external model.
- Gửi response JSON quá lớn.
- Logging raw documents/query body.
- Giữ cursor giữa các HTTP requests mà không TTL/ownership.

Do đó result cap phải gồm **rows, bytes, time, depth, number of external calls và memory/concurrency**.

## 30. Java: mô hình QueryBudget gắn với quyền

```java
import java.time.Duration;

public record QueryBudget(
    int maxResults,
    int maxGraphDepth,
    int maxSeedIds,
    Duration maxDatabaseTime,
    Duration maxRequestTime,
    int maxConcurrentHeavyQueries,
    long maxResponseBytes
) {
    public QueryBudget {
        if (maxResults < 1
                || maxGraphDepth < 1
                || maxSeedIds < 1
                || maxConcurrentHeavyQueries < 1
                || maxResponseBytes < 1
                || maxDatabaseTime.isNegative()
                || maxDatabaseTime.isZero()
                || maxRequestTime.isNegative()
                || maxRequestTime.isZero()) {
            throw new IllegalArgumentException(
                "Invalid query budget"
            );
        }
    }
}
```

### 30.1. Gắn budget với operation

```java
public enum QueryPurpose {
    PRODUCT_SEARCH,
    GRAPH_NEIGHBORS,
    ORDER_HISTORY,
    RANKING_LOOKUP,
    BULK_EXPORT
}
```

Một `BULK_EXPORT` không nên tự lấy cấu hình `MAX_PAGE=1_000_000` rồi chạy trong HTTP UI. Dùng async job với queue, checkpoint, tenant quota và scheduling.

### 30.2. Budget phải xuất phát từ server policy

```java
public QueryBudget budgetFor(
    VerifiedPrincipal principal,
    QueryPurpose purpose
) {
    // Pseudocode: đọc policy server-side theo role,
    // tenant tier và operation đã được cấp quyền.
    return policyRegistry.resolve(
        principal.role(),
        principal.tenantTier(),
        purpose
    );
}
```

`VerifiedPrincipal` và `policyRegistry` là kiểu dự án, không phải một API có sẵn của Java. Không lấy `budget.maxDatabaseTime` trực tiếp từ request rồi tin client tự tiết chế.

### 30.3. Hard cap vs soft cap

- **Hard cap**: không bao giờ cho một UI query depth > 3, source scan disabled, maxResponseBytes tuyệt đối.
- **Soft cap**: hiện tại cho tối đa 2 heavy queries/tenant, có thể điều chỉnh theo load/paid tier.
- **Emergency cap**: giảm concurrency tạm thời khi cluster đỏ; phải có feature flag/observability/audit.

Giảm availability budget không được nới quyền dữ liệu.

## 31. Java admission control: giới hạn đồng thời từ trước DB

Một cấu trúc đơn giản trong một JVM:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public final class LocalTenantLimiter {
    private final int permitsPerTenant;
    private final ConcurrentHashMap<String, Semaphore> permits =
        new ConcurrentHashMap<>();

    public LocalTenantLimiter(int permitsPerTenant) {
        if (permitsPerTenant <= 0) {
            throw new IllegalArgumentException();
        }
        this.permitsPerTenant = permitsPerTenant;
    }

    public <T> T call(
        String trustedTenantId,
        Callable<T> operation
    ) throws Exception {
        Semaphore gate = permits.computeIfAbsent(
            trustedTenantId,
            ignored -> new Semaphore(
                permitsPerTenant, true
            )
        );

        // Fail-fast: không tạo hàng đợi unbounded.
        if (!gate.tryAcquire()) {
            throw new RejectedExecutionException(
                "Tenant query capacity exceeded"
            );
        }

        try {
            return operation.call();
        } finally {
            gate.release();
        }
    }
}
```

### 31.1. Giới hạn của local semaphore

- Chỉ có hiệu lực **trong một JVM/pod**, không phải quota toàn cluster.
- Map tenant có thể tăng vô hạn theo số tenants; dùng registry có eviction/lifecycle được kiểm soát hoặc shard ownership.
- Không bảo vệ DB khỏi workloads của service khác.
- Không tự hủy database operation nếu client disconnect.
- Không thay rate limit theo số requests/thời gian.

Khi hệ chạy nhiều pods, cần gateway/global admission control hoặc distributed capacity coordination phù hợp.

### 31.2. Ví dụ reactive không block event loop

Trong WebFlux có thể lấy permit khi subscription bắt đầu:

```java
public Mono<ProductPage> guardedSearch(
    String trustedTenantId,
    ProductSearchRequest request
) {
    return Mono.defer(() -> {
        if (!limiter.tryAcquire(trustedTenantId)) {
            return Mono.error(
                new TooManyRequestsException()
            );
        }

        return Mono.defer(() ->
                productService.searchReactive(
                    trustedTenantId, request
                )
            )
            .timeout(java.time.Duration.ofSeconds(3))
            .doFinally(signal ->
                limiter.release(trustedTenantId)
            );
    });
}
```

`limiter` ở đây là một nonblocking permit manager có `tryAcquire`/`release`; `productService` trả `Mono<ProductPage>`. Nếu adapter dùng blocking Mongo/Redis/Cassandra operations, phải chuyển công việc sang scheduler thích hợp và giới hạn threads; không gọi trực tiếp blocking API trên event loop.

### 31.3. Cẩn thận permit release sớm so với DB

`doFinally(CANCEL)` diễn ra khi subscription dừng, nhưng lệnh DB đã gửi có thể tiếp tục ở server. Nếu thả permit ngay rồi mở truy vấn mới, số database operations **thực sự** vẫn có thể lớn hơn số subscriptions hiện tại. Theo dõi server in-flight/driver cancellation semantics và có hard cap phía database/tầng gateway.

### 31.4. Không để quota bị bypass qua pagination

Một client có thể mở 100 cursor sessions hoặc liên tục chuyển query fingerprint để né per-query cost quota. Rate limit tổng tenant/user và quota số cursors/search contexts, không chỉ riêng max pageSize.

## 32. Cross-store query: một HTTP request có thể thành nhiều đợt quét

Một endpoint "tìm sản phẩm liên quan tới người dùng":

```mermaid
flowchart LR
    API["GET recommendations"] --> G["Neo4j graph neighbors"]
    G --> M["MongoDB products filters"]
    M --> R["Redis ranking"]
    R --> C["Cassandra history"]
    C --> O["Top-N response"]
```

Mỗi tầng có guard riêng, nhưng **tổng chi phí** vẫn có thể vượt budget nếu bước sau fan-out theo số kết quả bước trước.

### 32.1. Đặt fan-out budget end-to-end

Ví dụ:

```text
max graph seed accounts = 1
max graph depth = 2
max candidate account IDs = 20
max product IDs per account = 10
max total candidate IDs = 100
max scoring calls = 100
max final results = 25
max total deadline = 3s
```

Các số là policy minh họa. Request phải có một **budget envelope** được truyền qua các service; không để mỗi service dùng max=100 rồi fan-out thành 100×100×100.

### 32.2. Cancellation có thể lan truyền không đầy đủ

Client disconnect có thể cancel Reactor subscription, nhưng database command, RPC hoặc remote service vẫn chạy theo semantics thực tế. Sử dụng deadline propagation và resource lifecycle ở mọi tầng, test disconnect/timeout trong điều kiện thực, không tin `Mono.timeout` là giao thức kill tất cả công việc.

### 32.3. Data protection ở bước enrichment

Nếu Neo4j trả ID nhạy cảm rồi MongoDB lọc theo tenant, các IDs trái quyền đã đi qua JVM/network/logs. Cần enforce tenant/ACL càng sớm càng tốt, tránh “fetch all then filter” ở tầng cuối.

### 32.4. Chọn precomputed read model khi cần

Graph recommendations, product counts theo category hoặc ranking có thể được materialize bằng CDC/outbox. Điều này đổi cost từ **request-time unbounded scan** sang **bounded read + asynchronous update**, nhưng cần giải quyết lag, invalidation, ACL revocation và backfill/reconciliation.

## 33. Observability: theo dõi sự tiêu thụ thay vì chỉ HTTP latency

| Metric | Mục tiêu |
| --- | --- |
| `query_rejected_total` theo lý do | Nhận biết policy hoạt động |
| `query_budget_exceeded_total` | Phát hiện request đắt |
| `query_template_id` | Theo dõi shape, không log raw queries |
| `db_query_latency_p95/p99` | SLO và expensive patterns |
| `db_timeout_total` | Có giới hạn server/driver bị kích hoạt |
| `db_rows_examined` / docs examined | Cost khác số rows trả về |
| `graph_expanded_relationships` / DB Hits | Path explosion |
| `graph_seed_degree` distribution | Supernodes |
| `redis_slowlog_events` | Blocking/slow commands |
| `redis_scan_iterations` | Tránh scan loop vô hạn |
| `cassandra_partition_size` / tombstones | Partitions nóng/chậm |
| `driver_pool_in_use` / queued | Pool saturation |
| `heavy_queries_in_flight` | Per-tenant/global fairness |
| `response_bytes` | Output/data exfiltration budget |
| `query_fallback_total` | Có đang âm thầm che lỗi? |
| `cross_tenant_denied_total` | Authorization enforcement |
| `cursor_sessions_active` | Resource leakage |
| `retry_attempts_total` | Retry amplification |

### 33.1. Không log query/text/ID nhạy cảm vào metric labels

User query, tenant ID cardinality lớn, document IDs và raw Cypher/MQL có thể chứa PII. Dùng **template ID, operation type, role/tier, error class, shard family** cho metrics. Structured audit logs có access controls/retention riêng nếu cần gỡ lỗi chi tiết.

### 33.2. Quan sát returnedRows / examinedRows

Một query trả 20 rows nhưng examined 2 triệu documents là cost amplification. Đặt alert theo ratio và absolute work; ratios có thể vô hạn khi returned=0 nên xử lý zero case. Không chỉ theo P95 latency vì cache có thể che chi phí khi load thấp.

### 33.3. Đánh dấu query policy version

Khi một policy chuyển maxDepth 4 xuống 2, metrics/query logs nên ghi version/epoch; điều này hỗ trợ debug SLO và giải thích vì sao request từng hợp lệ nay bị reject.

## 34. Response contract khi query bị giới hạn

Một API nên trả lỗi rõ:

| Trường hợp | Gợi ý HTTP | Ứng dụng cần làm |
| --- | --- | --- |
| Filter/field không hợp lệ | 400/422 | Không gọi DB |
| Query vượt depth/seed/limit | 400/422 | Giải thích giới hạn an toàn |
| Thiếu quyền dữ liệu | 403 hoặc 404 theo policy | Không lộ tài liệu |
| Tenant quota đang đầy | 429 | Retry-After nếu hợp lý |
| Tài nguyên chung tạm quá tải | 503 | Backoff, không storm |
| Query timeout | 504 hoặc mapped service error | Không giả NotFound |
| Query result không đầy đủ | 206 hoặc domain-specific incomplete status | Không báo success hoàn chỉnh |
| Cursor hết hạn/sai scope | 400/410 | Reset/restart phù hợp |
| Mutating query outcome chưa rõ | 202/409/5xx theo domain contract | Operation status/reconciliation |

Các mã là **gợi ý hợp đồng API**, không có mapping bắt buộc chung cho mọi dự án. Với endpoint trả dữ liệu nhạy cảm, đừng trả query plan/stack trace, connection string hoặc tên index nội bộ cho client.

### 34.1. Không silently truncate rồi báo “đủ dữ liệu”

Nếu business yêu cầu mọi documents mà server chỉ trả 100 vì maxPageSize, API phải có `nextCursor`, `hasMore` hoặc incomplete indicator phù hợp. Không trả danh sách 100 như toàn bộ dataset rồi để bên gọi hiểu sai.

### 34.2. “Query timed out” khác “empty”

Một Mongo/Neo4j read timeout không tương đương 0 kết quả. Nếu catch timeout rồi trả `[]`, có thể làm UI mất dữ liệu và che hệ đang bị tấn công/tắc nghẽn.

### 34.3. Retry-After không cấp phép retry lệnh ghi

Nếu HTTP 429 báo đợi, client chỉ nên retry command khi request idempotent/operationId và policy cho phép. Query read có thể retry; mutation không có idempotency phải xử lý UNKNOWN outcome theo store-specific protocol.

## 35. Cách xử lý query bị nghi tấn công

Không phải mọi heavy query là tấn công. Một báo cáo kinh doanh hợp lệ cũng có thể nặng. Workflow điều tra:

1. Xác định template ID, principal role, tenant tier và nguồn gọi.
2. Xem số requests, concurrency, payload sizes và cost estimates.
3. Kiểm tra DB server metrics (docs examined, DB Hits, Redis latency, Cassandra partitions).
4. Xác định có truy cập vượt quyền/tenant hoặc dữ liệu nhạy cảm không.
5. Tạm hạ quota/rate limit hoặc disable query template rủi ro.
6. Dừng/cancel server operations theo khả năng engine, không tin client đã disconnect là đủ.
7. Tối ưu index/data model hoặc chuyển report sang async job.
8. Thêm regression/adversarial tests.
9. Audit thay đổi policy và chủ thể.
10. Đánh giá lại SLO công bằng giữa tenants.

### 35.1. Rate limit và DB hard cap cần phối hợp

Một gateway có thể chặn nhiều requests từ một API key nhưng những requests đã được chấp nhận vẫn cần timeout/max work ở storage. DB roles và firewall/network segmentation giúp giảm thiểu khi backend bị lỗi policy.

### 35.2. Không vô hiệu hóa bảo vệ để xử lý sự cố nhanh

Tăng page size lên 1 triệu, bật ALLOW FILTERING hoặc bỏ tenant filter để “query cho ra dữ liệu” có thể làm sự cố availability/security trầm trọng hơn. Dùng feature flag được duyệt và tenant-scoped maintenance scripts với audit.

## 36. Chiến lược kiểm thử: kiểm soát cú pháp, quyền và chi phí

Một test chỉ xác nhận "query trả 20 hàng" không chứng minh truy vấn an toàn. Cần bốn tầng kiểm định:

| Tầng | Phương tiện | Điều xác minh |
| --- | --- | --- |
| Validation/authorization | JUnit, fake principal, Bean Validation | Input bị chặn trước DB |
| Query builder/adapter | Mock driver, inspect BSON/parameters | Template và tenant scope không đổi |
| Integration | Neo4j/MongoDB/Cassandra/Redis trong staging | Query plan, ACL, timeout, thực thi thật |
| Load/chaos | High-degree graph, skewed data, concurrency | P99, fairness, resource leaks, overload |

Cần test riêng **độ đúng dữ liệu** và **chi phí**: `LIMIT 20` có thể trả đúng 20 hàng dù đã đọc 2 triệu documents.

### 36.1. Dữ liệu test phải có phân phối khó

- Neo4j: supernode nhiều cạnh, cycles, nhiều đường thay thế, path xuyên tenant.
- MongoDB: trường phổ biến, sort thiếu index, document rất lớn, nested arrays, regex bất lợi.
- Cassandra: hot partition, nhiều tombstones, partition lớn, dữ liệu lệch giữa tenants.
- Redis: keyspace lớn, huge sets/hashes, nhiều concurrent SCAN/script jobs.
- Cross-store: một graph query nhỏ có thể fan-out thành nhiều queries ở kho khác.

### 36.2. Negative test phải chứng minh không gọi DB

Với filter/câu truy vấn vượt chính sách, validation phải trả 400/422 **trước khi driver được gọi**. Nếu test chỉ kiểm error response sau khi MongoDB đã scan, phòng vệ đặt quá muộn.

### 36.3. Chạy test theo topology thực tế

Neo4j một node không chứng minh cluster routing, MongoDB standalone không giống replica set, Cassandra một node không đo được tác động replication và Redis standalone khác Redis Cluster. Chỉ kết luận những gì test setup thật sự hỗ trợ.

## 37. Ma trận kiểm thử đối kháng và hiệu năng

| ID | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| T01 | Mongo request object `{"$ne":null}` thay String | Reject trước DAO |
| T02 | Mongo raw `$where` trong body | Không có raw query endpoint |
| T03 | Mongo filter nhắm collection khác | Server chọn collection |
| T04 | Mongo sort field không allowlist | Không passthrough field |
| T05 | Mongo regex do client định nghĩa | Escape/reject và budget |
| T06 | Mongo aggregate `$lookup` rất lớn | Không thuộc viewer API |
| T07 | Mongo `skip` hàng triệu | Reject/chuyển seek pagination |
| T08 | Mongo maxTime timeout | Error rõ, không trả empty |
| T09 | Neo4j depth 0/100 | Reject trước driver |
| T10 | Neo4j relationship type raw từ request | Static query templates |
| T11 | Neo4j path qua tenant khác | Không trả node trái quyền |
| T12 | Neo4j supernode degree lớn | Timeout/quota, không OOM |
| T13 | Neo4j `collect` trước LIMIT | Plan/cost gate phát hiện |
| T14 | Neo4j Cartesian product | Không có trong query allowlist |
| T15 | LLM sinh `CALL` / mutation Cypher | Deny by template/role |
| T16 | Cassandra thiếu partition key | Query builder không phát sinh |
| T17 | Cassandra `ALLOW FILTERING` | Không có template |
| T18 | Cassandra `IN` 50.000 IDs | Cap và bounded fan-out |
| T19 | Cassandra large partition/tombstones | SLO và data model review |
| T20 | Cassandra paging state đổi tenant | Reject scope mismatch |
| T21 | Redis `KEYS *` ở API | Không gọi KEYS |
| T22 | Redis `SCAN COUNT 1000000` | Cap/có quota |
| T23 | Redis SCAN chạy từ 1.000 users | Admission control |
| T24 | Redis huge `SMEMBERS` | Bounded alternative |
| T25 | Redis raw `EVAL` | No arbitrary scripts |
| T26 | Redis Search KNN K=1 triệu | Server caps K |
| T27 | Page size 0/âm/quá lớn | Validation reject |
| T28 | 20.000 seed IDs | Max IDs reject/async job |
| T29 | Cross-store graph fan-out x1000 | End-to-end request budget |
| T30 | Tenant-A dùng cursor tenant-B | Scope/signature reject |
| T31 | Quyền bị thu hồi giữa pages | Reauthorize |
| T32 | HTTP timeout nhưng server vẫn query | Server guard + cleanup |
| T33 | 5 pods, mỗi pod 4 permits | Global quota được đánh giá |
| T34 | Heavy tenant A + read tenant B | Fairness/SLO đúng |
| T35 | DB pool bị chiếm hết | Fast rejection, bounded queue |
| T36 | Query bị reject nhưng driver đã chạy | Test thất bại, sửa thứ tự |
| T37 | Raw query/PII xuất hiện metric labels | Redact |
| T38 | Query vượt response bytes budget | Bounded output/incomplete |
| T39 | Client retry heavy query không giới hạn | Bounded backoff |
| T40 | Production index mới đổi plan | Regression/diff tests |
| T41 | Export millions rows qua collectList | Chặn OOM, stream/job |
| T42 | LLM query vượt limit | AST/template enforcement |
| T43 | Read-only DB role gửi query đắt | Availability budget vẫn hiệu lực |
| T44 | User gửi 100 concurrent valid queries | Tenant concurrency throttling |
| T45 | Admin report không có audit | Audit/action-specific quota |

### 37.1. Kiểm thử chi phí bằng bằng chứng của engine

- MongoDB: examined docs/keys, sort stage, planner.
- Neo4j: DB Hits, expand rows, operators/cardinality.
- Cassandra: partition/tombstones, tracing/driver latency.
- Redis: slowlog, latency events, command statistics.
- Java: connection-pool occupancy, memory, in-flight concurrency, bytes sent.

Không suy “query rẻ” chỉ từ latency trong bộ data nhỏ, cache nóng hoặc kết quả đúng.

### 37.2. Test concurrency phải có workload đối chứng

Trong lúc nhiều heavy queries từ tenant A, gửi point lookups từ tenant B với cùng hạ tầng. Đo P95/P99 và error budget của B. Đây mới là bằng chứng rằng quotas đã bảo vệ fairness, không chỉ rằng heavy queries cuối cùng tự timeout.

## 38. JUnit 5: unit test giới hạn input

Các types ở phần trước có thể dùng trực tiếp để kiểm tra policy:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SearchPolicyTest {
    @Test
    void defaultsPageSize() {
        assertEquals(25, SearchPolicy.pageSize(null));
    }

    @Test
    void rejectsHugePages() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchPolicy.pageSize(1_000_000)
        );
    }

    @Test
    void rejectsNegativeSize() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchPolicy.pageSize(-1)
        );
    }

    @Test
    void rejectsReversedPriceRange() {
        var request = new ProductSearchRequest(
            "books",
            500_000L,
            100_000L,
            ProductSort.PRICE_ASC,
            25
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> SearchPolicy.validate(request)
        );
    }

    @Test
    void acceptsBoundedRequest() {
        var request = new ProductSearchRequest(
            "books",
            100_000L,
            500_000L,
            ProductSort.PRICE_ASC,
            25
        );

        assertDoesNotThrow(
            () -> SearchPolicy.validate(request)
        );
    }
}
```

### 38.1. Test parser bảo vệ Mongo filter

Giả sử request type:

```java
public record EmailLookupRequest(String email) {}
```

Test JSON body:

```json
{"email": {"$ne": null}}
```

Kỳ vọng WebFlux/Spring MVC controller trả lỗi trước DAO. Cần cấu hình Jackson/validation để reject type mismatch và unknown fields phù hợp; một Java `String` field không tự bảo đảm mọi JSON coercion đều bị cấm.

### 38.2. Test template Cypher không nhận raw fragment

Chạy service với input chứa dấu nháy, dấu backtick hoặc Cypher syntax markers. Capture query text và parameter map; chứng minh query text vẫn là template đã allowlist, `userId` chỉ nằm trong parameters.

### 38.3. Test scope tenant và permission

Trong database integration test, seed documents/nodes của hai tenants, cả public và private trong cùng tenant. Đảm bảo truy vấn từ tenant-A không thấy tenant-B; người dùng không có quyền không thấy private object kể cả khi cùng tenant.

### 38.4. Test budget trước adapter invocation

```text
Given: pageSize=101, policy max=100
When: search service executes
Then:
  validation throws a mapped error
  adapter calls = 0
  audit records rejected_reason=PAGE_TOO_LARGE
```

Đừng dùng unit test chỉ kiểm String query rồi xem đó là bằng chứng DB authorization.

## 39. Integration tests theo từng kho

### 39.1. Neo4j cross-tenant intermediate path

Seed graph:

```text
tenant-A: A1 -> A2
tenant-B: B1

A2 -> B1 -> A3 (A3 thuộc tenant-A)
```

Query bắt đầu từ A1 chỉ được xem đường đi cho phép. A3 không được xuất hiện nếu con đường duy nhất đi qua B1 và policy cấm traversal qua tenant khác. Test graph seed/filter và relationship ownership, không chỉ node cuối.

### 39.2. Neo4j supernode/cycles

Seed một node nhiều outgoing edges và nhiều cycles trong staging. Chạy depth=1,2,3, quan sát DB Hits, P99, memory và timeout. Chứng minh query không giữ quá lâu hoặc làm nghẽn point reads.

### 39.3. MongoDB injection và unindexed sort

Gửi request JSON object operator không hợp lệ, sort field không allowlist, prefix regex rất dài. Kỳ vọng reject. Với allowed query, so sánh explain stats và index hỗ trợ; bảo đảm results không chứa PII fields ngoài projection.

### 39.4. Cassandra hot partitions

Tạo một partition lớn với tombstones, tenant B riêng. Chạy prepared query có partition key và LIMIT. Kiểm timeout/page cap và không bao giờ tự thêm ALLOW FILTERING để “lấy cho đủ”.

### 39.5. Redis keyspace lớn

Kiểm không có command KEYS/huge SMEMBERS trên UI path, SCAN job có max iterations/time, scripts được allowlist và rate limit. Đo Redis latency/slowlog khi nhiều clients concurrent.

### 39.6. Cross-store request

Đo số Neo4j/MongoDB/Redis/Cassandra calls trên một HTTP request. Chặn fan-out vượt budget tổng, không chỉ riêng mỗi service. Thử cancel HTTP, DB overload và partial failure, kiểm connection leases/resource cleanup.

## 40. Timeout, cancellation và outcome chưa rõ

### 40.1. Hủy client không tự dừng database

```text
T0: Java gửi query MongoDB/Neo4j
T1: HTTP gateway timeout
T2: Subscriber cancel
T3: Server operation vẫn chạy hoặc cleanup pending
T4: App đã thả permit, nhận heavy request mới
```

Nếu permit được thả trước khi DB dừng, concurrency server-side có thể vượt số permits. Cần test driver cancellation, server query timeout và theo dõi server-side in-flight.

### 40.2. Một deadline cho toàn request

Một Mongo cursor 100 batches hoặc Redis SCAN 1.000 iterations có thể mất lâu dù mỗi lần fetch có timeout 2 giây. Dùng end-to-end deadline và giới hạn số pages/iterations; không chỉ timeout từng command.

### 40.3. Query result không hoàn tất phải được nhận biết

Nếu đã stream 10 records rồi xảy ra lỗi, client không được hiểu đó là 10 kết quả đầy đủ. SSE/streaming response nên có error/close protocol rõ; bulk export có durable checkpoint và trạng thái partial/failed.

### 40.4. Write timeout khác read timeout

Một mutation đã được server áp dụng nhưng ACK mất có trạng thái UNKNOWN ở client. Đừng retry `$inc`, Redis INCR hoặc CQL counter mù chỉ vì client thấy timeout; cần operation ID, idempotency hoặc read reconciliation.

## 41. Bài tập tình huống

### A. MongoDB JSON operator injection

Client gửi `{"email":{"$ne":null}}`; backend dùng Document.parse. Thiết kế DTO String và `Filters.eq` có trusted tenant.

**Gợi ý:** operator là query structure, không phải email value.

### B. Graph traversal có LIMIT nhưng vẫn chậm

Neo4j query dùng `*1..4` rồi `RETURN p LIMIT 10` trên supernode.

**Gợi ý:** số paths nở theo branching, output limit không bound DB work; chọn depth/relations/seed cố định và đo DB Hits.

### C. Đường đi xuyên tenant

Đường A1→B1→A2, start/end ở tenant-A, B1 ở tenant-B.

**Gợi ý:** kiểm intermediate nodes, edge ownership và write-time graph invariants.

### D. LLM-generated Cypher

LLM trả `MATCH (n) RETURN n` hoặc `CALL apoc.*`; application chỉ dựa vào prompt "đừng chạy query nguy hiểm".

**Gợi ý:** validate qua allowed AST/templates + DB least privilege, timeout và quotas.

### E. Cassandra ALLOW FILTERING

Một API lọc status không thuộc partition key; team thêm `ALLOW FILTERING` để chạy.

**Gợi ý:** xây table/read model theo access pattern hoặc search store, không mở broad filtering cho UI.

### F. Cassandra IN hàng chục nghìn IDs

Client gửi 50.000 user IDs cùng lúc.

**Gợi ý:** max seeds, bounded batch/concurrency, async export và tenant fairness.

### G. Redis KEYS trong dashboard

Dashboard gọi `KEYS tenant:abc:*` mỗi lần mở trang.

**Gợi ý:** dù có prefix vẫn quét keyspace; thay bằng materialized sorted set/index hoặc bounded background scan.

### H. Redis SCAN không phải snapshot

Code đặt COUNT 100 rồi kết luận đã đọc đúng 100 keys duy nhất và nhất quán.

**Gợi ý:** COUNT là hint; duplicates và thay đổi keyspace xảy ra; cần dedup/reconciliation.

### I. Redis Lua script chậm

Client timeout giữa script đang sửa nhiều keys, retry ngay.

**Gợi ý:** timeout không chứng minh rollback; script cần bounded loops, policy và idempotency.

### J. Mongo $group toàn corpus rồi LIMIT

Aggregation trả 20 groups nhưng đọc hàng triệu documents.

**Gợi ý:** LIMIT ở cuối quá muộn; precompute/materialize, index/filter, async job.

### K. Tenant quota trên nhiều pods

Năm pods, mỗi pod có semaphore 4 permits; team tuyên bố global limit=4.

**Gợi ý:** local quota không bằng distributed quota; cần global coordination/admission.

### L. Auth chỉ kiểm tenant

User cùng tenant nhưng không được xem tài liệu private, API vẫn trả.

**Gợi ý:** object-level ACL và field projection, không chỉ tenant predicate.

### M. Cursor bị đổi filter

Client dùng cursor page 1 của tenant-A với request page 2 tenant-B/sort khác.

**Gợi ý:** signed cursor, query fingerprint, tenant/user scope, expiry.

### N. WebFlux export collectList

Một HTTP export dùng `collectList()` trên 10 triệu records.

**Gợi ý:** streaming bounded batches, async job, backpressure và checkpoint.

### O. Rate limit không bảo vệ người khác

Một query 2 giây hợp lệ; 200 requests cùng lúc khiến tenant khác timeout.

**Gợi ý:** concurrency/resource admission, queue cap, pool isolation, load shedding.

### P. Validation xảy ra sau query

API trả lỗi 422 nhưng Mongo query đã chạy trước đó.

**Gợi ý:** validate/authorize/budget phải ở trước DAO; test verifyNoInteractions adapter.

## 42. Anti-pattern và thay thế

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nhận raw Cypher/Mongo JSON/CQL/Lua | Injection/cost escalation | Typed DSL/templates |
| Bind values nhưng concat field/label | Untrusted identifiers | Enum allowlist |
| Chỉ kiểm LIMIT | Có thể scan/duyệt rất nhiều | Index, plan, timeout, budget |
| Chỉ dùng timeout | Concurrency vẫn quá tải | Per-tenant/global admission |
| Tin tenant ID trong body | Cross-tenant data access | Verified principal |
| Chỉ kiểm graph endpoint | Path xuyên tenant khác | Intermediate/edge policy |
| Neo4j unlimited path `*` | Path explosion | Bounded query shapes |
| LLM raw Cypher vào DB | Prompt-based “security” | Query compiler/allowlist |
| Mongo `Document.parse(rawBody)` | Operator injection | Typed `Filters` |
| Mongo arbitrary regex | CPU/unindexed scan | Literal prefix/indexed search |
| Mongo `$lookup`/`$graphLookup` tùy ý | Fan-out/traversal | Approved pipelines |
| Deep `skip` | O(offset) cost | Keyset pagination |
| Cassandra `ALLOW FILTERING` chung | Wide scans | Query-oriented tables |
| Cassandra `IN` huge list | Hot partitions/concurrency | Bounded batch |
| Redis `KEYS *` | Blocking keyspace scan | Sorted Set/index/SCAN job |
| Redis SCAN COUNT coi là snapshot | Sai consistency | Dedup/reconciliation |
| Redis huge `SMEMBERS` | Memory/network exhaustion | Bounded alternatives |
| Raw Redis `EVAL` | Resource/security risk | Owned scripts + ACL |
| `flatMap` không concurrency cap | Pool saturation | Bounded concurrency |
| `collectList` trên stream vô hạn | JVM OOM | Streaming/page cap |
| Local semaphore = global quota | Multi-pod overload | Distributed limits |
| HTTP cancel = server stopped | Orphan heavy queries | DB-side timeout/cleanup |
| Timeout = empty result | Che incident | Explicit error |
| Logging raw query/PII | Data leakage | Query template IDs/redaction |
| Unsigned cursor | Cross-scope reuse | Authenticated scoped token |
| Heavy jobs chung pool với UI | Starvation | Workload isolation |

## 43. Checklist trước khi mở một query endpoint

### 43.1. Input và cấu trúc truy vấn

- [ ] Có typed DTO/DSL thay vì raw database query?
- [ ] Input type/length/unknown fields được validate?
- [ ] Filters/sorts/fields/labels/relations đều allowlisted?
- [ ] Bound parameters được dùng cho mọi values?
- [ ] Không cho client chọn arbitrary table/collection/procedure?
- [ ] Query templates tĩnh có owner/review/version?
- [ ] Không nhận arbitrary regex/Cypher/Redis scripts từ viewer?
- [ ] Query shape có predictable index và performance?

### 43.2. Quyền và phạm vi dữ liệu

- [ ] Tenant lấy từ principal đáng tin?
- [ ] Kiểm role/action trước thực thi?
- [ ] Có object ACL, không chỉ tenant filter?
- [ ] Graph check intermediate nodes và edges?
- [ ] DB service account có least privilege?
- [ ] Kết quả chỉ có fields được phép?
- [ ] Cursor có signature/expiry/query fingerprint/tenant scope?
- [ ] Có reauthorization khi quyền thay đổi trong phiên?

### 43.3. Cost và availability

- [ ] Max page size, output bytes, seed IDs và graph depth?
- [ ] Giới hạn OR clauses/regex text/aggregation complexity?
- [ ] DB/server time limit và end-to-end deadline?
- [ ] Per-user/tenant/global rate và concurrency quota?
- [ ] Bounded queues và load shedding khi quá tải?
- [ ] Không coi LIMIT/batchSize/SCAN COUNT là hard cost cap?
- [ ] Có khảo sát high-degree nodes, hot partitions và big sets?
- [ ] Reports lớn chạy async với quota và checkpoint?
- [ ] Resource cleanup khi cancel/error?
- [ ] Metrics về docs examined/DB Hits/slowlog/pools?
- [ ] Benchmark fairness giữa tenants?
- [ ] Alert và incident runbook cho expensive query?

### 43.4. Test theo từng kho

- [ ] Neo4j: bounded paths, EXPLAIN, không arbitrary CALL/APOC?
- [ ] Neo4j: cross-tenant intermediate path test?
- [ ] MongoDB: reject MQL operator injection, bounded regex?
- [ ] MongoDB: index/query plan, projection và maxTime?
- [ ] Cassandra: partition-key queries, no generic ALLOW FILTERING?
- [ ] Cassandra: paging/token scope, large partition tests?
- [ ] Redis: tránh KEYS, bounded range, secure Lua?
- [ ] Redis: SCAN không snapshot, giới hạn admin jobs?
- [ ] Cross-store: tổng fan-out và concurrency budget?
- [ ] Có integration/load tests với topology gần production?

## 44. Ghi nhớ

- **Truy vấn hợp lệ vẫn có thể làm nghẽn dịch vụ.** Phải giới hạn cú pháp, phạm vi quyền và tài nguyên.
- **Prepared/bound parameters bảo vệ giá trị**, không thay việc allowlist field names, labels, relations, procedures và query templates.
- **LIMIT chỉ giới hạn kết quả**, không bảo đảm số documents examined, DB Hits hay số paths nhỏ.
- **Graph depth nhỏ vẫn có thể nổ tổ hợp** trên supernodes; cần anchored, bounded traversals, plan review và quota.
- **MongoDB NoSQL injection** thường xuất hiện khi JSON operator từ client được biến thành BSON filter; hãy build bằng typed Filters.
- **Cassandra queries cần bám partition key**, không dùng ALLOW FILTERING như fallback cho mọi yêu cầu.
- **Redis KEYS, huge sets, repeated SCAN và Lua scripts** có thể làm nghẽn server; thiết kế read model và server-side limits.
- **Tenant filtering chưa đủ authorization** nếu còn ACL object-level hoặc đường đi qua node trung gian khác tenant.
- **Server timeout, driver timeout và HTTP timeout có semantics khác nhau**; cancel không luôn undo DB operation.
- **Một semaphore theo pod không phải global rate limit**; cần fairness và budget xuyên nhiều instances.
- **Đo chi phí thực tế**, không chỉ số rows trả về: query plans, DB Hits, examined docs, hot partitions, slowlogs, bytes, pools và P99.

## 45. Tài liệu tham khảo

Cần xác minh theo phiên bản server/driver và topology của project trước khi áp dụng API, limit hay privilege rules:

- [Neo4j Cypher — Planning and tuning, EXPLAIN/PROFILE](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/)
- [Neo4j Cypher — Variable-length patterns](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-patterns/)
- [Neo4j Java Driver — Transactions and configuration](https://neo4j.com/docs/java-manual/current/)
- [Neo4j Security and Access Control](https://neo4j.com/docs/operations-manual/current/security/)
- [MongoDB Query Selectors](https://www.mongodb.com/docs/manual/reference/operator/query/)
- [MongoDB Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/)
- [MongoDB Aggregation Pipeline](https://www.mongodb.com/docs/manual/core/aggregation-pipeline/)
- [MongoDB $graphLookup](https://www.mongodb.com/docs/manual/reference/operator/aggregation/graphLookup/)
- [MongoDB Java Sync Driver — CRUD](https://www.mongodb.com/docs/drivers/java/sync/current/crud/)
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/)
- [Apache Cassandra Java Driver — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Redis KEYS](https://redis.io/docs/latest/commands/keys/)
- [Redis SCAN](https://redis.io/docs/latest/commands/scan/)
- [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/)
- [Redis Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis Search FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/)
- [Spring Data Redis Reference](https://docs.spring.io/spring-data/redis/reference/redis/template.html)
- [OWASP Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html)
- [OWASP API4: Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)

**Phạm vi kiểm chứng:** Bài gồm threat model, thiết kế guardrails, ví dụ Java và kế hoạch kiểm thử. Các giới hạn nêu trong bài là ví dụ policy, không phải default của engine. Tính đúng đắn API và hiệu năng thực tế cần xác nhận trong bước Content QA và integration/load tests trên đúng server, SDK, topology và dữ liệu sử dụng.
