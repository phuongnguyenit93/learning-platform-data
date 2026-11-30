# Đối soát, phát hiện sai lệch và tái tạo dữ liệu dẫn xuất

## 1. Khi mọi API vẫn hoạt động nhưng dữ liệu dẫn xuất không còn đúng

Một hệ thống Java lưu thông tin vận đơn trong MongoDB làm **nguồn có thẩm quyền**, đồng thời tạo các bản phục vụ nhiều mẫu đọc:

- **Redis** giữ cache trạng thái mới nhất để tra cứu nhanh.
- **Cassandra** lưu lịch sử sự kiện quét hàng theo partition và thời gian.
- **Neo4j** lưu quan hệ giữa kiện hàng, tuyến vận chuyển, kho và đối tác.
- **Search/analytics index** (nếu có) phục vụ tìm kiếm, lọc và báo cáo.

Sau một đợt failover, consumer có thể dừng; sự kiện có thể đến muộn hoặc bị xử lý hai lần; mapper có thể đổi schema mà dữ liệu cũ chưa được tái tạo. Vận đơn `S-101` ở MongoDB đã chuyển sang `DELIVERED` nhưng Neo4j vẫn ghi `IN_TRANSIT`, còn search index không liệt kê vận đơn ấy. Các API đều có thể trả `200 OK` nhưng **đưa ra thông tin không còn nhất quán**.

Bài **“Đối soát, phát hiện sai lệch và tái tạo dữ liệu dẫn xuất”** thuộc chương **Thay đổi và đồng bộ**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập NoSQL kiểu document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; đánh giá chỉ mục, tính nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi. Trọng tâm bài này là **kiểm chứng và phục hồi dữ liệu dẫn xuất khi pipeline đồng bộ gặp sự cố**, không giả định các kho tạo thành một transaction phân tán.

**Mục tiêu học tập:**

1. Phân biệt **source of truth**, projection, cache, event log, replica và backup.
2. Phân loại **missing, stale, mismatched, extra, ahead, duplicate, schema drift** và trạng thái chưa đủ bằng chứng.
3. Thiết kế identity, `sourceVersion`, canonical digest, schema version, coverage và watermark.
4. Phân biệt drift thật với eventual consistency/consumer lag trong thời gian cho phép.
5. Đối soát bằng keyset/partition, counts, hashes và đối chiếu từng key.
6. Sửa lỗi bằng idempotent reapply, backfill hoặc rebuild từ snapshot + CDC không để mất khoảng cập nhật.
7. Xử lý deletion/tombstone, thứ tự sự kiện, retry và race với writers mới.
8. Viết Java worker, kiểm thử fault injection, giám sát SLO và runbook.

**Nguyên tắc chính:** dữ liệu dẫn xuất phải trả lời được câu hỏi **“Được tạo từ nguồn nào, phiên bản nào, theo logic nào, đã bao phủ đến đâu, và bằng chứng nào cho thấy nó đúng?”**.

## 2. Các loại dữ liệu không có cùng trách nhiệm

| Loại | Chức năng | Đối soát thế nào? |
| --- | --- | --- |
| **Authoritative store** | Quyết định trạng thái của một thực thể/trường thuộc phạm vi sở hữu | Là phía chuẩn trong **ownership contract** |
| **Materialized projection** | Trạng thái tính từ nguồn, lưu để phục vụ một access pattern | So những fields/relations được hứa trong projection |
| **Cache Redis** | Dữ liệu có thể bị TTL/eviction, refill khi cần | Cache miss thường bình thường; kiểm tra entry **đang tồn tại** |
| **Search index** | Tài liệu được project và lập chỉ mục | So membership, indexed fields, version, schema |
| **Event log/outbox** | Dòng thay đổi để replay/lan truyền | So offset, sequence, gap, delivery và retention |
| **Replica cùng database** | Sao chép dữ liệu theo cơ chế replication của DB | Xem read concern/consistency, replication lag, repair của DB |
| **Backup/Cold archive** | Bằng chứng khôi phục tại mốc nhất định | Không phải read model luôn mới |
| **Analytical rollup** | Tổng hợp theo bucket/dimensions | So count/sum/coverage, không so raw từng record 1:1 |

Một tổ chức có thể có **nhiều authoritative stores theo trường hoặc aggregate**: MongoDB sở hữu `Shipment.status`, trong khi Neo4j sở hữu `Route.capacity` do một hệ thống khác cập nhật. Không được chọn “MongoDB luôn đúng cho tất cả fields” nếu ownership chưa được định nghĩa.

### 2.1. Projection không phải bản sao đầy đủ

Nếu Neo4j chỉ cần `shipmentId`, `currentHubId` và relationships, nó không cần sao chép `recipientPhone` hoặc payment details từ MongoDB. So toàn bộ BSON document với Neo4j properties vừa tạo false positives vừa tăng rủi ro lộ PII.

Đối soát cần **projection contract** quy định fields, transformations, eligibility, uniqueness, schema version và quyền truy cập.

### 2.2. Cache miss khác missing projection

Redis TTL/eviction được thiết kế để key có thể không còn; một miss không tự là drift. Một index được giao nhiệm vụ chứa **mọi** shipment đủ điều kiện thì missing sau freshness SLO có thể là sai lệch. Nếu dùng Redis làm một **materialized authoritative read model** chứ không chỉ cache, cần hợp đồng về độ đầy đủ/durability riêng.

## 3. Định nghĩa “đúng” trước khi chạy đối soát

Một hợp đồng đối soát cần ghi rõ:

1. **Ownership:** ai quyết định giá trị của từng trường?
2. **Identity:** khóa `tenantId + shipmentId` hay composite key nào bất biến?
3. **Eligibility:** các bản ghi nào phải xuất hiện ở projection?
4. **Transformation:** phép tính/mapper nào tạo dữ liệu đích, có deterministic không?
5. **Ordering:** version tăng theo thực thể, event ID và commit/log position có phạm vi ra sao?
6. **Deletes:** hard-delete, soft-delete, tombstone, TTL và quyền xóa cá nhân.
7. **Freshness:** độ trễ/eventual lag được chấp nhận và điều kiện báo lỗi.
8. **Coverage:** snapshot/manifest, tập partitions, watermark và biên kiểm tra.
9. **Accuracy:** equality chính xác, subset, tolerance cho float/aggregates.
10. **Repair authority:** ai được upsert, xóa, rebuild hoặc cutover?
11. **Security:** giới hạn tenant, fields được phép hash/log, IAM/roles.
12. **Success evidence:** báo hoàn tất dựa trên invariants nào?

Ví dụ mẫu hợp đồng, **không phải cấu hình có sẵn của MongoDB**:

```yaml
projection: shipment-search-v3
source: mongodb.shipments
target: search.shipments_v3
identity: [tenantId, shipmentId]
eligibility: "status != ARCHIVED"
projectionSchemaVersion: 3
sourceVersion: monotonically_increasing_per_shipment
canonicalFields:
  - shipmentId
  - status
  - currentHubId
  - statusUpdatedAt
freshnessSloSeconds: 120
deletePolicy: tombstone_then_remove
repairMode: conditional_upsert
snapshotRequired: true
```

Nếu shipment `ARCHIVED` không thuộc index, đó là **vắng mặt có chủ đích**, không phải lỗi missing.

## 4. Phân loại sai lệch để chọn phương án đúng

| Trạng thái | Ví dụ | Chẩn đoán |
| --- | --- | --- |
| **IN_SYNC** | Cùng sourceVersion/schema/digest | Đúng theo phạm vi bằng chứng |
| **MISSING** | Source có S-101 nhưng index không có | Kiểm tra eligibility, lag và quyền đọc |
| **STALE** | Mongo version 18, Neo4j version 15 | Kiểm tra consumer lag, event gap |
| **CONTENT_MISMATCH** | Cùng version 18 nhưng `currentHubId` khác | Lỗi transform, corruption hoặc schema |
| **EXTRA/ORPHAN** | Target có S-102, source đã xóa | Cần tombstone/bằng chứng absence trước xóa |
| **AHEAD** | Target version 21, source đọc version 18 | Nguồn replica trễ, conflict hoặc target lỗi |
| **SCHEMA_MISMATCH** | Target mapper v2, contract v3 | Migration/rebuild |
| **DUPLICATE** | Một event tạo nhiều graph nodes | Khóa/constraint/consumer idempotency |
| **BROKEN_RELATION** | Neo4j edge thiếu endpoint hoặc sai tenant | Projection ordering/schema/authorization |
| **AGGREGATE_DRIFT** | Hourly count không bằng tổng event hợp lệ | Thiếu, lặp hoặc lọc sai |
| **UNKNOWN** | Nguồn timeout, không đọc được snapshot | **Không kết luận drift/deletion** |

**Không map timeout của MongoDB thành “không có source item” rồi xóa hàng loạt Neo4j/index.** Phải giữ `UNKNOWN` và hoãn sửa cho đến khi có bằng chứng đáng tin.

### 4.1. Độ trễ tạm thời khác drift bền

Nếu một consumer có freshness SLO 120 giây, một projection chậm 5 giây chưa nhất thiết là incident. Dùng watermark, age và trạng thái consumer để phân loại **PENDING_CONVERGENCE**. Nếu quá SLA, đứng mãi ở v15 hoặc cùng version nhưng nội dung sai, cần kiểm tra và sửa.

Một lỗi **CONTENT_MISMATCH ở cùng version/schema** là đáng ngờ ngay, không thể chỉ chờ đủ thời gian nếu mọi phép transform đều deterministic.

## 5. Một timeline lệch trạng thái giữa MongoDB và Neo4j

```mermaid
sequenceDiagram
    participant API as Java Command API
    participant M as MongoDB Source
    participant O as Outbox / Change Stream
    participant C as Projector Consumer
    participant N as Neo4j Projection
    participant R as Reconciler
    API->>M: Update S-101 to DELIVERED, version 18
    M-->>API: Durable ACK
    M-->>O: Change event v18
    Note over C,O: Consumer lags or crashes
    R->>M: Authoritative read v18
    R->>N: Projection read v15
    R-->>R: STALE candidate
    O-->>C: Deliver v18, possibly repeated
    C->>N: Conditional idempotent apply v18
    R->>N: Recheck version and canonical digest
    N-->>R: Version 18, matching digest
```

Bước `R` phải xác định v15 **trong grace period** hay đã quá freshness SLO. Không phát lệnh repair liên tục cho mọi sự kiện đang trên đường đồng bộ. Sau khi repair hoặc consumer tự bắt kịp, **verify lần nữa** thay vì coi việc submit một command là đã khắc phục xong.

## 6. Lưu provenance và version trên projection

Nguồn MongoDB:

```json
{
  "_id": "SHOP-A:S-101",
  "tenantId": "SHOP-A",
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "currentHubId": "H-9",
  "sourceVersion": 18,
  "updatedAt": "2026-11-29T09:00:00Z"
}
```

Projection cần giữ metadata:

```json
{
  "projectionKey": "SHIPMENT#SHOP-A#S-101",
  "status": "DELIVERED",
  "currentHubId": "H-9",
  "sourceVersion": 18,
  "projectionSchemaVersion": 3,
  "sourceEventId": "event-S-101-v18",
  "canonicalDigest": "sha256:example-not-real-hash",
  "materializedAt": "2026-11-29T09:00:02Z"
}
```

`sourceVersion` tăng theo **mỗi shipment**, không là global ordering. `materializedAt` là thời gian xử lý tại đích, không chứng minh đã áp dụng đầy đủ events. `canonicalDigest` so những trường được phép theo contract, không phải chứng nhận mọi hệ thống đã đúng.

### 6.1. Version guard ở sink chống event đến ngược thứ tự

```text
Target currently v18; incoming v17  -> stale, ignore/audit
Target currently v18; incoming v18, same digest -> no-op
Target currently v18; incoming v18, different digest -> conflict
Target currently v18; incoming v19 -> conditional apply, update digest
```

Đối với chuyển mapper từ schema v3 sang v4, cùng sourceVersion v18 vẫn có thể tạo digest khác hợp lệ. Vì vậy so thêm `projectionSchemaVersion` và dùng quy trình migration/rebuild riêng; không coi mọi sự kiện cùng sourceVersion là duplicate.

### 6.2. Version tốt cần được tạo ở nơi có quyền ghi

Timestamp `updatedAt` có thể trùng, bị lệch clock hoặc được ghi muộn; không nên mặc nhiên dùng làm version ordering. Nên tạo version tăng có điều kiện trong cùng atomic update/transaction phù hợp của source aggregate. Nếu nguồn không có version, cần thiết kế ordering/receipt và giới hạn rõ những gì có thể chứng minh.

Một `sourceVersion` theo entity có thể bỏ qua số nếu coalescing; kiểm tra **thiếu sự kiện** cần sequence/offset ở log hoặc outbox receipts riêng, không dựa duy nhất vào khoảng trống version.


## 7. Canonical digest: so sánh ý nghĩa nghiệp vụ, không so raw JSON

Tính checksum trực tiếp từ chuỗi JSON/BSON của nguồn và chuỗi JSON của đích thường sinh sai lệch giả vì:

- Thứ tự field khác nhau dù cùng giá trị.
- `null` và thuộc tính không tồn tại có thể mang ngữ nghĩa khác nhau.
- `Decimal128` bị chuyển thành `double`, làm sai số tiền.
- Timestamp có precision milliseconds hay microseconds khác nhau.
- Unicode có nhiều dạng normalization.
- Một số arrays có thứ tự nghiệp vụ, một số khác chỉ là sets.
- `materializedAt`, TTL, correlation ID thay đổi mỗi lần rebuild.
- Neo4j có node/relationship identity nội bộ không phải business key ổn định.

**Canonicalization** là hàm biến bản ghi hợp lệ thành một chuỗi bytes xác định theo projection contract:

```text
Input:
  tenantId=SHOP-A, shipmentId=S-101
  sourceVersion=18
  status=DELIVERED
  currentHubId=H-9
  materializedAt=(ignored)

Canonical projection v3:
  "SHOP-A" | "S-101" | 18 | "DELIVERED" | "H-9"

Digest:
  SHA-256(canonical bytes)
```

Các dấu phân cách chỉ mang tính minh họa. Trong triển khai thật, không nối chuỗi có delimiter mà dữ liệu có thể chứa sẵn; dùng serialization xác định với length-prefix/type tags, chuẩn hóa timezone, numeric/Unicode/set ordering và schema version.

### 7.1. Count bằng nhau không chứng minh hai tập bằng nhau

```text
Source keys = {A, B, C}
Target keys = {A, B, D}
Count(source) = Count(target) = 3

D is EXTRA.
C is MISSING.
```

Hai tập có cùng số lượng nhưng sai hai bản ghi. `sum(sourceVersion)` cũng không chứng minh set equality; các lỗi có thể bù nhau.

Hash/checksum theo partition giúp **ưu tiên tìm vùng nghi ngờ**. Để kết luận chắc hơn cần so key sets, versions, canonical digests hoặc business invariants; với hash bất kỳ vẫn tồn tại xác suất va chạm. Nếu hàm chuẩn hóa sai, source và target cùng chạy hàm sai có thể có digest bằng nhau mà kết quả nghiệp vụ vẫn không đúng.

### 7.2. Dữ liệu nhạy cảm và hash

Hash thô của email/số điện thoại có entropy thấp có thể bị đoán bằng dictionary attack. Không log digest chứa thông tin giúp suy đoán PII nếu không có kiểm soát. Bảo vệ raw payload, keys, signatures và reports bằng quyền truy cập tối thiểu, retention và encryption phù hợp.

## 8. Chọn mốc so sánh để không nhầm propagation lag là drift

Một phép so kiểu:

```text
09:00:00.000 read MongoDB v18
09:00:00.010 MongoDB writer publishes v19
09:00:00.020 read Neo4j v18
=> compare v18 source vs v18 target
```

không phản ánh phiên bản v19 vừa xảy ra. Ngược lại:

```text
09:00:00.000 read source v19
09:00:00.010 read projection v18
09:00:00.100 consumer applies v19
```

là trạng thái **tạm trễ** hợp lệ nếu SLO cho phép.

Một lần đọc ở hai kho khác nhau **không tạo distributed snapshot**. Reconciler phải công bố **scope của kết luận**, ví dụ:
- “Đúng với source snapshot/manifest `M` tại watermark `W`.”
- “Projection v18 khác source v19, nhưng age 25s dưới SLO 120s.”
- “Cùng schema/version nhưng canonical fields khác: mismatch xác nhận.”
- “Không thể xác minh do source read timeout: UNKNOWN.”

### 8.1. Watermark có loại và phạm vi khác nhau

| Watermark | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| **Source commit watermark** | Nguồn có những writes đã commit đến vị trí nào | Target đã áp chúng |
| **Consumer last-fetched** | Consumer đã đọc event nào | Sink effect đã durable |
| **Consumer last-applied** | Hiệu ứng đã ACK và checkpoint đến vị trí nào | Những streams độc lập cũng đã theo kịp |
| **Projection published watermark** | Read model công bố đã bao phủ mốc nào | Mọi entity trong toàn hệ có cùng version |
| **Reconciliation scan watermark** | Job đã kiểm tra/so được đoạn nào | Những records mới sau đó không thể thay đổi |
| **Aggregate finalization watermark** | Bucket/window đủ điều kiện chốt theo policy | Không có late correction sau đó |

Nếu chỉ lưu `lastFetchedToken`, consumer có thể đã đọc event nhưng crash trước khi ghi Neo4j. Đánh dấu “caught up” theo fetched token là sai. Cần **ACK của sink trước khi ghi durable last-applied token** hoặc transaction/receipt tương đương.

### 8.2. Không so offset của hai hệ không cùng log

MongoDB change stream resume token, Redis Stream ID và Cassandra sequence theo partition không có cùng thước đo trực tiếp. Không lấy số lớn hơn nghĩa là dữ liệu mới hơn trên hệ khác. Cần map qua `sourceEventId` / `sourceVersion` / provenance và **mốc cutover có chứng cứ**.

### 8.3. Đặt grace period theo SLO

Ví dụ:
- Freshness SLO: 120s với phần lớn updates theo phạm vi cam kết.
- Consumer lag hiện tại: 35s.
- Reconciler thấy target v17, source v18 với tuổi thay đổi 20s.

Có thể đánh dấu `PENDING_CONVERGENCE` và kiểm tra lại. Nhưng nếu version đã cũ 30 phút, hoặc cùng version nhưng digest sai, tăng độ ưu tiên repair.

SLO **không tự chứng minh** drift chỉ vì quá 120s; trước khi sửa cần kiểm tra nguồn đọc authoritative, eligibility, schema, projection owner và tình trạng CDC. Một consumer đang xử lý cũng có thể cạnh tranh với reconciler, nên sink phải có version guard.

## 9. Đối soát hai chiều theo business key: thiếu và thừa đều quan trọng

Chỉ quét source rồi tìm target sẽ phát hiện `MISSING`, `STALE` và `MISMATCH`, nhưng **không phát hiện target-only records**. Muốn tìm `EXTRA/ORPHAN`, phải quét target hoặc có tombstone/manifest authoritative của tập keys được phép.

### 9.1. Thuật toán merge hai stream đã sắp xếp

Giả sử cả source và target có thể trả danh sách keys **theo cùng comparator**, từ các input sets đã được định nghĩa:

```text
Source sorted: A, B, C, E, G
Target sorted: A, B, D, E, F, G

A -> compare version/digest
B -> compare version/digest
C -> MISSING on target
D -> EXTRA on target (verify deletion/eligibility)
E -> compare version/digest
F -> EXTRA on target (verify)
G -> compare version/digest
```

Thuật toán hai con trỏ có chi phí so sánh tuyến tính theo số keys và có thể stream theo page:

```text
while sourceNext or targetNext:
  if onlySource: record MISSING; advance source
  if onlyTarget: record EXTRA; advance target
  if key(source) < key(target): MISSING; advance source
  if key(target) < key(source): EXTRA; advance target
  if equal key:
      compare version, schema and canonical digest
      advance both
```

**Điều kiện:** cả hai streams phải được sắp xếp bằng **cùng comparator/collation**, key là duy nhất và có giới hạn partition/manifest. Java `String.compareTo` có thể khác MongoDB collation hoặc Cypher ordering nếu dùng locale/case-insensitive index; phải normalize keys trong cùng contract.

### 9.2. Dataset thay đổi trong khi quét làm sai so sánh

Nếu Java đọc source page 1 lúc t0, target page 1 lúc t1, source page 2 lúc t2 và có writes đồng thời, merge có thể báo drift giả hoặc bỏ sót. Các lựa chọn:

- **Immutable source/target generation**: so hai snapshots tương ứng cùng mốc.
- **Snapshot + committed log barrier**: cố định đầu vào và áp events tới một watermark xác nhận.
- **Version guard + double-read**: so candidate, rồi đọc lại hai phía và xác minh trước repair.
- **Eventual convergence audit**: chấp nhận false positives tạm thời, lưu trạng thái pending và quét bổ sung.

Không giả định `Query/Scan` nhiều pages tự có snapshot isolation; cùng một query có pagination không có nghĩa tập được cố định.

### 9.3. Keyset pagination thay vì OFFSET sâu

Với MongoDB, một truy vấn theo composite key bất biến và index phù hợp thường có thể resume bằng `lastKey`. Với Cassandra, cần partition/clustering model. Với Neo4j, dùng business key và index/constraint. Redis `SCAN` không có ordering ổn định hay snapshot và có thể trả trùng: không thể merge như một sorted immutable stream nếu chưa materialize/key-dedup vào một manifest thích hợp.

Một `lastFetchedKey` **không phải** checkpoint sau repair. Phải lưu `lastVerifiedKey` sau khi đã xử lý/ghi nhận sai lệch của các keys trước đó, kể cả khi job có crash.

## 10. Kiểm tra nhiều mức: từ tín hiệu rẻ đến đối chiếu từng item

Không phải lúc nào cũng cần đọc toàn bộ raw payload từ mọi store. Có thể thiết kế ba tầng:

1. **Health/lag checks**: consumer heartbeat, last-applied watermark, DLQ, backlog, TTL, projection generation và error rate.
2. **Partition summaries**: số distinct keys, số tombstones, histogram versions, canonical aggregate digest/checksum theo cùng contract.
3. **Key-level diff**: lấy keys, versions, fields/digests; đối chiếu chi tiết và tạo repair plan cho vùng nghi ngờ.

Ví dụ chia theo `(tenantId, hash(shipmentId) % 256)` giúp giới hạn mỗi cuộc quét. Nhưng phải áp **cùng hàm hash, serialization, modulus và schema version** ở mọi phía, và không đổi modulus giữa job đang chạy.

### 10.1. Hash tree/Merkle tree hỗ trợ khoanh vùng, không thay semantics

Một cây hash theo partition có thể so root hash rồi mở rộng nhánh khác nhau để tìm key sai. Điều kiện:
- Leaf key ổn định và unique.
- Leaf digest theo canonical projection contract.
- Cùng tập keys, cùng thứ tự, cùng thế hệ snapshot/cutover.
- Cách xử lý deletes/eligibility thống nhất.
- Chấp nhận xác suất va chạm và có verification cần thiết.

Nếu nguồn/đích được quét ở những thời điểm khác nhau, root hash khác có thể chỉ là replication lag, không nhất thiết corruption. Merkle tree không tự biến dữ liệu động thành snapshot.

### 10.2. Sampling chỉ phát hiện mẫu lỗi

Kiểm tra ngẫu nhiên 1% items có thể rẻ và hữu ích cho canary, nhưng không chứng minh 99% còn lại đều đúng. Nên kết hợp:
- Full keyset audit theo lịch.
- Priority sampling cho tenant/partition có nhiều lỗi.
- Sample mới được cập nhật, deleted, high-risk business entities.
- Kiểm tra độc lập những quan hệ/aggregates quan trọng.

Khi báo cáo, ghi rõ `sampledCoverage` và `fullCoverage`, không gọi sample result là full reconciliation.

## 11. Audit manifest và checkpoint cho một đợt đối soát

Một đợt đối soát nên có ID và metadata bất biến:

```json
{
  "auditId": "reconcile-2026-11-29-SHOP-A",
  "projection": "shipment-search-v3",
  "tenantId": "SHOP-A",
  "projectionSchemaVersion": 3,
  "sourceSnapshotId": "manifest-SHOP-A-2026-11-29",
  "targetGeneration": "shipments-v3-generation-7",
  "sourceWatermark": "opaque-source-token",
  "partitionCount": 256,
  "currentPartition": 42,
  "lastVerifiedKey": "SHOP-A:S-00219",
  "state": "RUNNING",
  "ownerId": "reconcile-worker-2",
  "leaseEpoch": 19,
  "checkpointVersion": 83,
  "counters": {
    "verified": 32018,
    "missing": 5,
    "stale": 9,
    "mismatch": 2,
    "extra": 1,
    "unknown": 0
  }
}
```

**Quan trọng:** `sourceWatermark` trong ví dụ là token opaque, không mang nghĩa bất kỳ khi chưa gắn với chính xác source log/pipeline. `targetGeneration` không thể đổi giữa job mà không ghi lại reset/migration.

Checkpoint cập nhật theo **contiguous verified prefix**, có CAS/version và ownership/fencing; không đánh dấu partition hoàn tất chỉ vì số keys được *fetch* bằng expected count. Có thể audit-only hoặc audit+repair theo policy nhưng phải thể hiện riêng:
- `SCANNED`: đã đọc.
- `CLASSIFIED`: đã so sánh hợp lệ.
- `REPAIR_PLANNED`: đã đề xuất.
- `REPAIRED`: sink xác nhận đã áp sửa.
- `VERIFIED`: đọc lại và khớp contract.
- `COMPLETED`: toàn partition/manifest đạt tiêu chí.

### 11.1. Không để một job kiểm toán tự trở thành nguồn drift mới

Một job repair có concurrency lớn có thể tranh chấp với CDC consumer đang cập nhật, gây write amplification hoặc ghi lùi. Cần rate limit/bulkhead theo tenant, compare-and-set ở target, idempotency và policy chỉ repair khi vượt SLO hoặc phát hiện mismatch chắc chắn.

## 12. Thuật toán repair: cập nhật có điều kiện và đối chiếu sau ghi

Một quy trình repair cho `S-101`:

```mermaid
flowchart TD
    A[Read authoritative source and projection] --> B{Both reads valid?}
    B -->|No| U[UNKNOWN: retry later without deletion]
    B -->|Yes| C[Classify drift and eligibility]
    C -->|Within lag grace| P[PENDING_CONVERGENCE]
    C -->|Drift confirmed| D[Prepare deterministic expected projection]
    D --> E[Conditional idempotent write with version guard]
    E --> F{Write ACK / receipt?}
    F -->|No| G[Unknown outcome: reconcile same operation]
    F -->|Yes| H[Read back projection]
    H --> I{Matches source version/schema/digest?}
    I -->|Yes| J[VERIFIED]
    I -->|No| K[Recheck newer source and schedule follow-up]
```

Không sửa source theo giá trị của projection chỉ vì projection có version lớn hơn; trước hết xác minh nguồn đang đọc đúng consistency/Region và contract ownership.

### 12.1. Sửa lặp được mới đủ an toàn khi timeout

```text
Operation ID:
  reconcile:shipment-search-v3:SHOP-A:S-101:v18

Attempt 1: target commits, ACK lost
Attempt 2: same operation, guarded upsert
Result: one logical projection state, no duplicate graph edges
```

Đối với Redis cache `SET` cùng value/version thường lặp được nhưng không được ghi đè bản mới hơn. Đối với Neo4j `MERGE` cần unique constraint và chỉ sửa properties/relations thuộc version phù hợp. Đối với Cassandra, upsert cùng primary key không tự bảo vệ `counter`, TTL reset hoặc timestamp conflict. Với search index, dùng deterministic document ID và external version/compare-and-set nếu engine hỗ trợ đúng semantics.

### 12.2. Repair không kết thúc ở “command đã gửi”

Sau khi target ACK, đọc lại theo mức nhất quán phù hợp để kiểm tra version, schema và digest. Nếu một CDC update v19 chạy giữa repair v18, target có thể hợp lệ ở v19; **không ép quay về v18** chỉ vì đó là snapshot của job. Kết luận `VERIFIED` phải ghi lại nguồn/target version nào được so, watermark và liệu có concurrent writes.

### 12.3. Khi thiếu khả năng sửa một phần

Một số projections là kết quả **tổng hợp hoặc graph phụ thuộc nhiều entity**. Sửa một node có thể không khôi phục đầy đủ path indexes, counters hoặc aggregate totals. Khi error lan rộng, mapping schema đổi, input log mất history hoặc không thể xác định effects đã áp, **rebuild toàn generation** thường an toàn hơn nhiều lần patch chắp vá.


## 13. Rebuild khi nguồn vẫn đang được ghi: snapshot + CDC không để gap

Một cách làm sai:

```text
t0: Begin scanning MongoDB
t1: Read S-101 version 17 in page 1
t2: Writer commits S-101 version 18
t3: Scan finishes without rereading S-101
t4: Publish new index => index still contains version 17
```

Một rebuild **không làm ngừng writes** phải có protocol kết nối dữ liệu snapshot với các thay đổi xảy ra trong khi scan.

### 13.1. Luồng mục tiêu

```mermaid
sequenceDiagram
    participant S as Source Database
    participant L as Retained Change Log
    participant B as Backfill Worker
    participant T as Shadow Projection
    participant V as Verifier
    B->>L: Establish durable cutover position W0
    B->>S: Read consistent snapshot or fixed manifest
    S-->>B: Source items and versions
    B->>T: Idempotent conditional backfill
    B->>L: Replay changes since W0
    L-->>B: Updates and deletes
    B->>T: Version guarded apply
    V->>T: Verify coverage, versions, digests
    V->>L: Verify last applied watermark W1
```

Đây là **hợp đồng kiến trúc**, không phải một method dùng chung cho mọi NoSQL. Để tránh gap cần ít nhất một trong các cơ chế được chứng minh:

- Snapshot của nguồn có mốc liên kết được với log position.
- Transactional outbox chứa đầy đủ thay đổi kể từ mốc cutover.
- Manifest cố định cùng CDC được bắt đầu đủ sớm và giữ history cho backfill.
- Tạm khóa writers có kiểm soát nếu hệ thống không thể hỗ trợ snapshot + CDC đồng thời.
- Reconciliation bổ sung có chứng cứ nếu pipeline chỉ có eventual convergence thay vì snapshot chặt.

**Không** quét xong rồi mới mở `watch()` vì writes ở giữa có thể mất; cũng không chỉ mở watch trong RAM rồi tin events được giữ vô hạn. Cần durable token/checkpoint, log retention đủ dài và cách nối chính xác.

### 13.2. Backfill và CDC có thể xử lý cùng key ngược thứ tự

```text
Backfill reads S-101 version 18
CDC applies S-101 version 19
Delayed backfill attempts version 18
Result required: retain version 19, never downgrade
```

**Version guard tại target** là bắt buộc. Nếu một delete ở v20 đã ghi tombstone, event v19 muộn không được hồi sinh item. Với aggregate phụ thuộc nhiều entities, cần bổ sung logic invariant, không chỉ so version của một item.

### 13.3. Không có CDC history thì không thể tuyên bố no-gap

Nếu backfill mất 8 giờ còn oplog/history chỉ đủ giữ 2 giờ tại mức ghi thực tế, token W0 có thể không còn dùng được. Lúc đó phải tăng history retention, giảm thời gian backfill, dùng snapshot/export protocol khác hoặc chạy lại rebuild từ một cutover còn hợp lệ. **Không** tiếp tục từ “now” rồi đánh dấu hoàn tất.

Nhiều streams/partitions không nhất thiết có một global order có thể so trực tiếp. Watermark phải mô tả nguồn và phạm vi partition, rồi xác nhận tất cả phạm vi trước khi công bố generation mới.

## 14. Shadow rebuild và chuyển generation an toàn

Thay vì xóa projection đang phục vụ, tạo một phiên bản mới bên cạnh:

```text
Current reads -> shipment_projection_gen7
Rebuild       -> shipment_projection_gen8
                   |
                   +-- source backfill
                   +-- CDC catch-up
                   +-- full/key-level verification

Cutover when ready:
  reads -> gen8
  keep gen7 temporarily for rollback
```

### 14.1. Quy trình nhiều giai đoạn

| Bước | Hành động | Điều kiện trước khi đi tiếp |
| --- | --- | --- |
| PLAN | Cố định mapper, eligibility, source, schema và budget | Contract + rebuild/generation ID rõ |
| PREPARE | Tạo generation mới, indexes, constraints, ACL | Schema đích sẵn sàng |
| BACKFILL | Quét manifest/snapshot, áp idempotent writes | Input coverage, checkpoint và DLQ đủ |
| CATCH_UP | Replay thay đổi kể từ cutover an toàn | Không lost history, version/tombstone đúng |
| VERIFY | So membership/fields/hash/relations/aggregates | Audit đạt tiêu chí, unknown được xử lý |
| CUTOVER | Chuyển alias/router/version pointer | Phương thức chuyển có atomicity và rollback được xác minh |
| OBSERVE | Giám sát canary, latency, correctness | SLO đạt, có rollback window |
| RETIRE | Thu hồi generation cũ theo policy | Không còn client dùng, backup/privacy được kiểm soát |

Một alias switch chỉ atomic **trong phạm vi cơ chế routing đó**; nếu nhiều Java services cache config hoặc dùng nhiều endpoints, phải thiết kế rollout/compatibility để không trộn gen7/gen8.

### 14.2. Mapper v2/v3 và rollback

Đổi schema đích cần bảo đảm readers đang chạy hiểu cả version mới; có thể triển khai dual-read/dual-write tạm thời. Giữ old generation để rollback nhưng không giả định old generation tự theo kịp writes mới sau cutover. Nếu rollback, có thể phải replay CDC cho gen cũ hoặc định nghĩa chế độ read-only tạm thời.

### 14.3. Điều kiện cutover không chỉ là count

- Tất cả partitions/manifest có coverage hoàn chỉnh.
- Source và target key set phù hợp eligibility.
- Version/schema/digest được kiểm chứng theo mức đã cam kết.
- Deletes/tombstones đã được áp.
- Consumer last-applied watermark đáp ứng cutover SLO.
- Không còn DLQ/UNKNOWN chưa xử lý ngoài chính sách.
- Neo4j relationships và aggregate invariants đúng.
- Performance/latency, tenant isolation và resource quotas đạt.
- Có rollback/RPO/RTO rõ ràng.

Nếu input đã bị TTL xóa và không còn archive, phải ghi nhận **phạm vi không thể rebuild**; không phát biểu dữ liệu có thể tái tạo hoàn toàn từ một bản tổng hợp bị mất fields.

## 15. Xóa dữ liệu: tombstone, TTL và ngăn hồi sinh bản cũ

Nguồn có thể xóa theo nhiều cách: soft-delete có `sourceVersion`, hard-delete, chuyển trạng thái làm mất eligibility, TTL, hoặc privacy erasure. Projection phải có một contract riêng cho từng kiểu.

### 15.1. Chống tái tạo dữ liệu đã xóa

```text
v19: S-101 status DELIVERED
v20: S-101 deleted, tombstone v20
v19: Delayed event arrives
Correct: do not recreate S-101 from v19
```

Nếu target xóa vật lý ngay và quên version v20, replay v19 có thể `upsert` lại. Giữ minimal tombstone/negative receipt với version hoặc generation đủ lâu để chặn replay; tối thiểu là **dài hơn cửa sổ event có thể được phát lại**, hoặc dùng phương pháp rebuild/source version check khác.

Nếu business key có thể được tái sử dụng, thêm `incarnationId` hoặc domain epoch để phân biệt thực thể cũ với thực thể mới, không so version xuyên hai vòng đời khác nhau.

### 15.2. Xóa extra cần bằng chứng authoritative

Target có `S-102` còn một lần source read trả empty. Trước khi xóa:
1. Xác nhận source read thành công trên đúng tenant/Region/read concern.
2. Kiểm tra nguồn đã thật sự xóa hoặc bản ghi không còn eligibility.
3. Kiểm tra tombstone/manifest và khả năng source read đang stale.
4. Không có write source mới hơn làm target v19 vẫn hợp lệ.
5. Dùng conditional delete theo target version/generation.
6. Ghi audit và đọc lại xác minh.

**Không** biến source timeout hoặc lỗi permission thành câu lệnh xóa target.

### 15.3. TTL không có semantics giống nhau giữa các kho

MongoDB TTL xóa bất đồng bộ; Redis TTL/eviction khiến cache miss có thể bình thường; Cassandra TTL tạo tombstones và có yêu cầu repair/compaction; Neo4j thường cần workflow xóa graph có chủ đích. Không giả định mọi TTL đều sinh ra một domain event đầy đủ qua CDC. Với dữ liệu cần privacy deletion, phải xem cả backup, indexes, caches, graph, exports và derived aggregates theo policy.

## 16. MongoDB: nguồn, Change Streams và point-in-time concerns

MongoDB phù hợp làm authoritative document store khi ownership rõ. Reconciler thường dùng composite identity `(tenantId, shipmentId)`, `sourceVersion` được cập nhật atomically, index phục vụ keyset và Change Streams/outbox để bắt cập nhật.

### 16.1. Java đọc một page có keyset

Giả định `shipmentId` bất biến, duy nhất trong tenant, có index `(tenantId, shipmentId)` với collation tương thích và source input manifest đã xác định.

```java
import java.util.ArrayList;
import java.util.List;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;

import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoPageReader {
    private final MongoCollection<Document> collection;

    MongoPageReader(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    List<Document> readNext(
        String tenantId,
        String lastExclusiveId,
        String upperInclusiveId,
        int pageSize
    ) {
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException("pageSize must be 1..500");
        }

        List<Bson> filters = new ArrayList<>();
        filters.add(Filters.eq("tenantId", tenantId));
        filters.add(Filters.lte(
            "shipmentId", upperInclusiveId));

        if (lastExclusiveId != null) {
            filters.add(Filters.gt(
                "shipmentId", lastExclusiveId));
        }

        return collection.find(Filters.and(filters))
            .sort(Sorts.ascending("shipmentId"))
            .limit(pageSize)
            .into(new ArrayList<>());
    }
}
```

Đây chỉ là **page reader**, không là snapshot nhiều trang. Concurrent writes/backdated inserts có thể gây missing nếu không có manifest/CDC handoff hoặc reconciliation bổ sung.

### 16.2. MongoDB change-stream token không phải cursor có thể dùng vô hạn

Theo tài liệu MongoDB:
- `resumeAfter` tiếp tục sau event token khi history còn.
- `startAfter` phục vụ trường hợp sau `invalidate` theo điều kiện của API.
- Pipeline/options khi resume cần đồng nhất; thay có thể gây unpredictable behavior.
- Oplog phải giữ đủ history, nếu không sẽ có gap/không resume được.
- Token opaque; không tự cộng số hoặc suy ý nghĩa.
- Driver có thể auto-resume một số lỗi; business `lastAppliedToken` chỉ ghi **sau khi sink ACK**.

```text
Event E18, token T18
  -> conditional apply E18 to Neo4j
  -> sink durable ACK
  -> persist lastAppliedToken=T18
  -> restart with resumeAfter(T18)
```

Nếu lưu token trước khi apply E18, crash có thể bỏ qua event. Nếu apply trước token, crash có thể replay E18: sink cần idempotent. Nếu token đã hết history, phải chạy rebuild/backfill theo cutover mới.

### 16.3. Cẩn trọng với `fullDocument` và update lookup

Một change event có thể được enrich bằng lookup tài liệu hiện hành; với writes cạnh tranh, dữ liệu lookup không nhất thiết là snapshot tại chính thời điểm **mỗi** event. Nếu cần final state, fetch source authoritative theo key rồi version-guard; nếu cần lịch sử thay đổi chính xác, sử dụng event payload/outbox hoặc pre/post-images theo cấu hình hỗ trợ. Không ghi change token của một event trước khi toàn bộ effect mà pipeline cam kết được áp.

### 16.4. MongoDB `bulkWrite` có partial failures

Dùng deterministic target ID, unique constraints và conditional version updates. Một unordered bulk có thể thành công ở nhiều rows và lỗi ở những rows khác; checkpoint chỉ tiến qua **prefix đã xử lý/được xác minh** hoặc qua chunk khi tất cả operations của chunk được ACK. Nếu ACK bị mất, readback target version/digest rồi retry cùng operation identity.


## 17. Redis: cache drift khác mất dữ liệu từ Streams

Redis có thể đóng hai vai trò khác nhau trong cùng hệ thống: **cache trạng thái** hoặc **nguồn sự kiện dùng Redis Streams**. Cần đối soát khác nhau.

### 17.1. Cache Redis: kiểm tra entry tồn tại và cách refill

Một cache value có thể chứa:

```json
{
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "sourceVersion": 18,
  "projectionSchemaVersion": 3,
  "cachedAt": "2026-11-29T09:00:02Z"
}
```

Khi cache hit, nếu đã có source version cần tối thiểu, Java có thể từ chối cache stale và đọc authoritative source. Cache miss **không phải MISSING projection** nếu TTL/eviction được cho phép.

Chính sách:
- Namespace cache keys theo tenant và schema/generation.
- Dùng version/TTL để không serve dữ liệu quá cũ.
- Invalidate bằng event hoặc cache-aside tùy hợp đồng.
- Khi source cập nhật v19, một invalidation event v18 đến muộn không được xóa cache mới hoặc tái ghi v18.
- Nếu chỉ `SET` với cùng value thì có thể idempotent, nhưng **không** nếu version cũ overwrite version mới.
- Không lưu checkpoint bền của CDC chỉ trong một key dễ eviction/trimming, trừ khi đã thiết kế đầy đủ durability/RPO.

### 17.2. Redis `SCAN` không tạo snapshot và có thể trả duplicate

Redis `SCAN` incremental thuận tiện để kiểm tra keyspace nhưng có hạn chế chính thức:

- Một key có thể được trả **nhiều lần**.
- Một lần `SCAN` có thể trả **0 keys** dù cursor tiếp theo chưa bằng 0.
- `COUNT` là **hint**.
- Key thêm/xóa trong quá trình scan có thể xuất hiện hoặc không; không phải một snapshot.
- Nếu keyspace liên tục tăng, có thể không có bound thực tế để kết thúc một iteration.

```text
SCAN 0 MATCH tracking:* COUNT 100
 -> cursor 235, keys [A, B, C]
SCAN 235 MATCH tracking:* COUNT 100
 -> cursor 510, keys []
SCAN 510 MATCH tracking:* COUNT 100
 -> cursor 0, keys [C, D]  // C can repeat
```

Do đó không dùng số khóa `SCAN` thấy được làm bằng chứng tuyệt đối “Redis đã chứa đủ source”. Nếu thật sự cần đối soát chính xác tập key **cache bắt buộc thường trú**, trước hết phải tạo inventory/manifest theo contract và kiểm soát writers/eviction tương ứng.

### 17.3. Redis Streams: pending và ACK thuộc workflow đồng bộ

Với Redis Streams consumer group:
- `XREADGROUP` giao event cho consumer; event chưa `XACK` nằm ở pending entries list (PEL).
- `XPENDING` hỗ trợ kiểm tra backlog pending.
- `XAUTOCLAIM` có thể reclaim idle pending events sau worker crash.
- `XACK` chỉ nên thực hiện **sau khi sink effect bền**, trừ khi ownership đã được bàn giao an toàn cho hệ bền khác.

```text
Read event E18
 -> apply version-guarded Neo4j projection
 -> sink ACK
 -> XACK E18

Crash after sink, before XACK:
 -> event reclaimed and replayed
 -> target must stay logically identical
```

Nếu stream bị `XTRIM` hoặc xóa quá sớm, pending entry có thể không còn payload để replay. Redis 8.2 bổ sung các lựa chọn `KEEPREF/DELREF/ACKED` cho nhiều thao tác xóa/trim; **không áp giả định cùng behavior cho mọi Redis release**. Retention của event phải đủ dài hơn worst-case downtime/backfill/reconciliation, không chỉ thời gian consumer xử lý bình thường.

## 18. Cassandra: anti-entropy giữa replicas không sửa read model ứng dụng

Cassandra có cơ chế repair **bên trong cluster** nhằm đồng bộ replica data thuộc cùng token ranges. Theo tài liệu Apache Cassandra, `nodetool repair` dùng đối chiếu datasets (Merkle trees), stream differences giữa replica; hints là best-effort và không thay repair.

**Nhưng `nodetool repair` không biết gì về một Neo4j projection, Redis cache hay search index do Java consumer xây từ Cassandra.**

| Cơ chế | Phạm vi | Không xử lý được |
| --- | --- | --- |
| Cassandra read/write consistency level | Visibility/durability theo yêu cầu trong cluster Cassandra | Projection MongoDB/Neo4j chậm |
| Hints | Hỗ trợ thông báo missed writes cho replica | Không bảo đảm 100%, không thay repair |
| `nodetool repair` | Anti-entropy giữa Cassandra replicas/token ranges | Sai mapper Java, mất outbox event ngoài cluster |
| Application reconciliation | So Cassandra authoritative rows với derived model | Không sửa inconsistency nội bộ replica nếu nguồn đọc chưa đáng tin |
| CDC/outbox consumer | Phát sự kiện sang projection | Không tự chứng minh completeness nếu mất/retained log thiếu |

Cần đảm bảo đọc source ở consistency level phù hợp và hiểu TTL/tombstones trước khi dùng nó làm phía chuẩn. Nếu replica có bất đồng do chưa được repair hoặc đọc với CL không phù hợp, Java reconciler có thể tạo false drift.

### 18.1. Duyệt theo partition/clustering key thay vì “quét mọi row”

Giả sử lịch sử kiện hàng:

```sql
CREATE TABLE scan_events_by_shipment (
    tenant_id text,
    shipment_id text,
    sequence_no bigint,
    event_id text,
    event_type text,
    source_version bigint,
    PRIMARY KEY ((tenant_id, shipment_id), sequence_no)
) WITH CLUSTERING ORDER BY (sequence_no ASC);
```

Query trong partition đã xác định:

```sql
SELECT sequence_no, event_id, event_type, source_version
FROM scan_events_by_shipment
WHERE tenant_id = ?
  AND shipment_id = ?
  AND sequence_no > ?
  AND sequence_no <= ?
LIMIT ?;
```

Để duyệt **tất cả shipments**, cần một manifest các `(tenantId, shipmentId)` từ nguồn authoritative, hoặc một pipeline/bảng lookup được duy trì đúng contract. Cassandra không phải SQL analytics DB cho mọi `WHERE` không có partition key. `PagingState` của Java driver gắn với cùng query/params, không tự là business checkpoint hay snapshot.

### 18.2. Tombstone và thao tác replay

Một record Cassandra có thể TTL hết, tạo tombstone; nếu repair/compaction và `gc_grace_seconds` không được quản lý đúng theo topology, có rủi ro deleted data xuất hiện trở lại trong những failure scenarios. Đừng nghĩ “đã chạy repair một node” nghĩa là toàn cluster và projection bên ngoài đều hoàn tất. Nếu cần idempotency, tránh dùng `COUNTER` update để apply lại cùng event nếu không có receipt/transaction semantics đúng.

### 18.3. Projection aggregate từ Cassandra

Một shipment có 100 scan events; Neo4j chỉ giữ `lastHub`. Khi scan events bị xử lý đảo thứ tự, việc chọn “event mới đến gần nhất” có thể sai nếu event-time/sequence khác ingest order. Dùng stable sequence và domain tie-breaker để tính lastHub, rồi persist `sourceVersion/sequence`. Nếu một sự kiện cũ được backfill, phải bảo vệ projection khỏi ghi lùi.

## 19. Neo4j: kiểm tra cả nodes, relationships và tính toàn vẹn đồ thị

Một graph projection có thể có đúng số node nhưng thiếu edges hoặc chứa relationship nối sai tenant. Vì vậy không thể chỉ so `count(:Shipment)`.

**Business identity** nên là tổ hợp `tenantId + shipmentId` và có constraint thích hợp, không lưu Neo4j internal node ID làm khóa bền qua restore/migration.

Ví dụ constraint trên một label dành cho projection:

```cypher
CREATE CONSTRAINT shipment_projection_identity IF NOT EXISTS
FOR (s:ShipmentProjection)
REQUIRE (s.tenantId, s.shipmentId) IS UNIQUE;
```

Trong triển khai thật, constraints có thể phụ thuộc Neo4j edition/version, kiểu dữ liệu và schema; kiểm tra syntax/scope của release đang chạy.

### 19.1. Kiểm tra một loại relationship vi phạm tenant isolation

```cypher
MATCH (s:ShipmentProjection)-[:CURRENT_AT]->(h:Hub)
WHERE s.tenantId <> h.tenantId
RETURN s.tenantId AS shipmentTenant,
       s.shipmentId AS shipmentId,
       h.hubId AS hubId,
       h.tenantId AS hubTenant
LIMIT 100;
```

Query này phát hiện **một loại** lỗi khác tenant trên những edges đang tồn tại; nó không phát hiện shipment đáng lẽ có edge nhưng **không có edge**. Để phát hiện missing relations, phải so bộ edges dự kiến từ nguồn/manifest với bộ edges hiện hữu, dùng key ổn định của cả endpoints và relation type.

Nếu `Hub` có thể dùng chung qua tenants theo business contract, điều kiện ở trên cần chỉnh; không giả định mọi quan hệ cross-tenant đều sai khi domain có shared resources.

### 19.2. Upsert có điều kiện cần bảo vệ writer cạnh tranh

`MERGE` trên khóa nghiệp vụ có thể chống tạo node trùng nếu constraints đúng. Nhưng một thao tác `SET s.sourceVersion=17` có thể ghi lùi sau khi v18 đã được áp. Chỉ kiểm tra version trong Java rồi `SET` vô điều kiện **không đủ** nếu hai transactions cạnh tranh; dùng transaction/locking và update predicate phù hợp, có retry và verify.

Graph projection còn có thể có nhiều relations phải được thay **theo một version của shipment**. Nếu node v18 nhưng edges đang v17, một phép so chỉ node props sẽ báo sai `IN_SYNC`. Thiết kế `projectionRevision` cho nhóm node+edges hoặc rebuild theo source event có tính nguyên tử phù hợp.

### 19.3. Neo4j CDC là tính năng có phạm vi và retention riêng

Neo4j có Change Data Capture (CDC) ở các edition/offerings nhất định, có thể dùng `db.cdc.earliest`, `db.cdc.current`, `db.cdc.query` và change identifiers theo database.

Những thay đổi cần lưu ý:
- Change identifiers **chỉ hợp lệ cho database đã tạo ra chúng**, không copy sang database vừa restore như token dùng chung.
- Chế độ CDC và tx log enrichment (`OFF/DIFF/FULL`) phụ thuộc cấu hình/edition.
- Đổi hoặc tắt/bật CDC có thể làm hỏng continuity hoặc thay cấu trúc event.
- Transaction log retention có thể khiến change identifier hết hiệu lực.
- `elementId` không phải business key bền qua backup restore/import trong mọi trường hợp.
- Một CDC stream không phải cơ chế copy toàn bộ metadata của database.

Nếu Neo4j là **đích**, consumer cần ghi last-applied source watermark; nếu Neo4j là **nguồn authoritative cho một lĩnh vực khác**, dùng CDC riêng của Neo4j theo đúng contract/retention. Không trộn Neo4j bookmark (causal read) với CDC change identifier (vị trí event).

## 20. Tổng hợp và các phép biến đổi không tương ứng 1:1

Một `analytics_read_model` có thể lưu `countEventsPerHour` hoặc p95 latency chứ không lưu từng event. Khi đó so keys 1:1 với nguồn không có ý nghĩa. Cần đối soát **bất biến của phép tổng hợp**:

| Metric | Nguồn đối soát | Không được làm |
| --- | --- | --- |
| Count | Số distinct eligible event IDs trong window | Đếm lại duplicate delivery như event mới |
| Sum | Tổng số lượng theo đúng đơn vị/eligibility | Cộng values từ hai windows chồng lấn |
| Average | `sum/count` hoặc weighted sum/weight | Lấy trung bình của các trung bình không trọng số |
| Min/Max | Extremes của tập eligible | Suy max từ average |
| Ratio | Tổng numerator / tổng denominator | Average ratios khi denominators khác nhau |
| Percentile | Merge histograms/sketch phù hợp hoặc raw | Average p95 của các partitions |
| Distinct count | Exact set hoặc mergeable sketch | Cộng distinct counts nếu tập có overlap |

### 20.1. Late events và correction propagation

Event timestamp 09:02 có thể đến 09:20. Bucket 09:00–09:05 đã được công bố `FINAL`, nhưng theo policy được phép sửa. Khi tính lại 5m, phải cập nhật 1h, 1d liên quan, tăng `rollupVersion` và invalidate cache. Nếu raw đã hết retention, phải có archive/replay input hoặc công bố không thể tính lại chính xác.

Một digest bằng nhau của bucket 1h chưa chứng minh mọi event đều hiện diện nếu phép hash chỉ dùng average hoặc count. Tối thiểu nên giữ mergeable states và `inputCoverage` để có thể recompute.

### 20.2. Đối soát projection không tự là backup

Một bảng hour aggregate không tái tạo các raw events bị mất; một graph shortest-path projection không chứa mọi route node property. Không gọi “đã giữ 5 năm rollups” là đáp ứng yêu cầu lưu raw data 5 năm nếu nghiệp vụ/tuân thủ cần điều đó.


## 21. Java 17: phân loại sai lệch bằng các kiểu domain rõ ràng

Lớp so sánh không nên biết MongoDB BSON, Redis bytes, Cassandra `Row` hay Neo4j `Record`. Mỗi adapter cần chuẩn hóa về một model theo projection contract.

```java
import java.util.Objects;
import java.util.Optional;

record EntityKey(String tenantId, String shipmentId)
        implements Comparable<EntityKey> {
    @Override
    public int compareTo(EntityKey other) {
        int byTenant = tenantId.compareTo(other.tenantId);
        return byTenant != 0
            ? byTenant
            : shipmentId.compareTo(other.shipmentId);
    }
}

record SourceState(
    EntityKey key,
    long version,
    boolean deleted,
    String status,
    String hubId
) {}

record ProjectionState(
    EntityKey key,
    long sourceVersion,
    int schemaVersion,
    String status,
    String hubId
) {}

enum DriftKind {
    IN_SYNC,
    MISSING,
    STALE,
    AHEAD,
    CONTENT_MISMATCH,
    SCHEMA_MISMATCH,
    DELETE_PENDING
}

record AuditFinding(
    EntityKey key,
    DriftKind kind,
    long sourceVersion,
    Long targetVersion
) {}

final class DriftClassifier {
    private DriftClassifier() {}

    static AuditFinding compare(
        SourceState authoritative,
        Optional<ProjectionState> current,
        int requiredSchemaVersion
    ) {
        Objects.requireNonNull(authoritative);
        Objects.requireNonNull(current);

        if (current.isEmpty()) {
            return new AuditFinding(
                authoritative.key(),
                authoritative.deleted()
                    ? DriftKind.IN_SYNC
                    : DriftKind.MISSING,
                authoritative.version(),
                null
            );
        }

        ProjectionState target = current.orElseThrow();

        if (!authoritative.key().equals(target.key())) {
            throw new IllegalArgumentException(
                "Projection returned a different entity key"
            );
        }

        DriftKind kind;
        if (authoritative.deleted()) {
            kind = DriftKind.DELETE_PENDING;
        } else if (target.sourceVersion()
                    > authoritative.version()) {
            kind = DriftKind.AHEAD;
        } else if (target.schemaVersion()
                    != requiredSchemaVersion) {
            kind = DriftKind.SCHEMA_MISMATCH;
        } else if (target.sourceVersion()
                    < authoritative.version()) {
            kind = DriftKind.STALE;
        } else if (!Objects.equals(
                    authoritative.status(), target.status())
                || !Objects.equals(
                    authoritative.hubId(), target.hubId())) {
            kind = DriftKind.CONTENT_MISMATCH;
        } else {
            kind = DriftKind.IN_SYNC;
        }

        return new AuditFinding(
            authoritative.key(),
            kind,
            authoritative.version(),
            target.sourceVersion()
        );
    }
}
```

**Phạm vi code:** xử lý *những source keys đã đọc được* và so một tập field; nó không phát hiện target-only extras. `DELETE_PENDING` chỉ là candidate: nếu projection có tombstone bằng version mới nhất thì cần thêm kiểu/logic so tombstone ở target, không đơn thuần yêu cầu node biến mất.

`DriftClassifier` không xử lý timeout. Nếu adapter đọc nguồn/đích lỗi, nó **ném lỗi lên tầng audit**, không trả `Optional.empty()` cho exception. Một source snapshot cũ có thể khiến target `AHEAD` hợp lệ; tuyệt đối không hạ version theo kết luận một lần so sánh.

### 21.1. Ví dụ kiểm tra mismatch theo version và nội dung

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;

final class DriftClassifierTest {
    @Test
    void sameVersionDifferentHubIsContentMismatch() {
        EntityKey key = new EntityKey("SHOP-A", "S-101");

        SourceState source = new SourceState(
            key, 18, false, "DELIVERED", "H-9"
        );

        ProjectionState target = new ProjectionState(
            key, 18, 3, "DELIVERED", "H-8"
        );

        AuditFinding finding = DriftClassifier.compare(
            source, Optional.of(target), 3
        );

        assertEquals(
            DriftKind.CONTENT_MISMATCH,
            finding.kind()
        );
    }

    @Test
    void versionAheadMustNotBeOverwritten() {
        EntityKey key = new EntityKey("SHOP-A", "S-101");

        SourceState source = new SourceState(
            key, 18, false, "DELIVERED", "H-9"
        );

        ProjectionState target = new ProjectionState(
            key, 19, 3, "RETURNED", "H-1"
        );

        assertEquals(
            DriftKind.AHEAD,
            DriftClassifier.compare(
                source, Optional.of(target), 3
            ).kind()
        );
    }
}
```

Đây là unit test cho classifier, không chứng minh snapshot consistency, Neo4j transaction isolation hay Redis script atomicity. Các điều đó cần integration tests.

## 22. Worker Java đối soát: checkpoint sau khi đã lưu kết quả kiểm tra

Một worker có thể chạy ở **AUDIT_ONLY** mode trước để tạo danh sách sai lệch, không trực tiếp sửa hệ thống. Chỉ khi hợp đồng/policy được xác nhận mới chạy **REPAIR** mode xử lý findings được phê duyệt.

Mẫu dưới dùng các interfaces có contracts rõ:

```java
import java.util.List;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

record AuditScope(
    String auditId,
    String tenantId,
    String manifestId,
    int requiredSchemaVersion,
    EntityKey upperBound
) {}

record AuditCheckpoint(
    String auditId,
    String manifestId,
    String tenantId,
    int requiredSchemaVersion,
    String ownerId,
    long leaseEpoch,
    long checkpointVersion,
    EntityKey lastVerifiedKey
) {}

interface ManifestSource {
    // Already sorted, unique, scoped, and from frozen input.
    List<SourceState> nextPage(
        AuditScope scope,
        EntityKey lastExclusive,
        int maxItems
    );

    boolean sourceCoverageComplete(AuditScope scope);
}

interface ProjectionReader {
    // Empty = successful read, key genuinely absent in target.
    // On errors, throw; NEVER translate timeout into empty.
    Optional<ProjectionState> read(EntityKey key);
}

interface DurableFindings {
    // Idempotent key (auditId, entityKey), durable ACK.
    void record(AuditScope scope, AuditFinding finding);
}

interface AuditCheckpoints {
    AuditCheckpoint claim(AuditScope scope, String worker);
    AuditCheckpoint renew(AuditCheckpoint current);

    // Atomic CAS on owner, leaseEpoch and checkpointVersion.
    AuditCheckpoint advance(
        AuditCheckpoint current,
        EntityKey lastVerified
    );

    // Only SOURCE-side pass, not entire two-way audit.
    void markSourcePassComplete(AuditCheckpoint current);
}

final class ReconciliationAuditWorker {
    private static final int PAGE_SIZE = 100;

    private final ManifestSource source;
    private final ProjectionReader target;
    private final DurableFindings findings;
    private final AuditCheckpoints checkpoints;
    private final AtomicBoolean stopping = new AtomicBoolean();

    ReconciliationAuditWorker(
        ManifestSource source,
        ProjectionReader target,
        DurableFindings findings,
        AuditCheckpoints checkpoints
    ) {
        this.source = source;
        this.target = target;
        this.findings = findings;
        this.checkpoints = checkpoints;
    }

    void requestStop() {
        stopping.set(true);
    }

    void run(AuditScope scope, String workerId) {
        AuditCheckpoint cp = checkpoints.claim(scope, workerId);

        if (!cp.auditId().equals(scope.auditId())
            || !cp.tenantId().equals(scope.tenantId())
            || !cp.manifestId().equals(scope.manifestId())
            || cp.requiredSchemaVersion()
                != scope.requiredSchemaVersion()
            || scope.upperBound() == null) {
            throw new IllegalStateException("Invalid audit scope");
        }

        while (!stopping.get()
            && !Thread.currentThread().isInterrupted()) {

            cp = checkpoints.renew(cp);

            List<SourceState> page = source.nextPage(
                scope, cp.lastVerifiedKey(), PAGE_SIZE
            );

            if (page.size() > PAGE_SIZE) {
                throw new IllegalStateException(
                    "Page budget exceeded"
                );
            }

            if (page.isEmpty()) {
                if (!source.sourceCoverageComplete(scope)) {
                    throw new IllegalStateException(
                        "Manifest has not been fully verified"
                    );
                }
                checkpoints.markSourcePassComplete(cp);
                return;
            }

            EntityKey previous = cp.lastVerifiedKey();

            for (SourceState row : page) {
                if (stopping.get()
                    || Thread.currentThread().isInterrupted()) {
                    return;
                }

                if (!scope.tenantId().equals(row.key().tenantId())
                    || (previous != null
                        && row.key().compareTo(previous) <= 0)
                    || row.key().compareTo(scope.upperBound()) > 0) {
                    throw new IllegalStateException(
                        "Source ordering/scope violated"
                    );
                }

                cp = checkpoints.renew(cp);
                Optional<ProjectionState> actual =
                    target.read(row.key());

                AuditFinding finding = DriftClassifier.compare(
                    row, actual, scope.requiredSchemaVersion()
                );

                findings.record(scope, finding);
                cp = checkpoints.advance(cp, row.key());
                previous = row.key();
            }
        }
    }
}
```

**Điểm quan trọng:** gọi `findings.record` trước `checkpoints.advance`. Nếu process chết giữa hai bước, khi restart nó sẽ kiểm tra lại source key và ghi cùng finding bằng **idempotent audit key**; không bỏ sót kết quả đã nhìn thấy nhưng chưa durable.

### 22.1. Worker minh họa không thay đủ hệ thống production

Cần implement/kiểm thử thêm:
- Source manifest/snapshot phải có **coverage đủ**, không chỉ một flag cấu hình.
- Checkpoint store có durable CAS, owner/leaseEpoch, version và chống lùi key.
- Dữ liệu source có thể thay đổi giữa audit/recheck: freshness/SLO và read mode do adapter định nghĩa.
- `target.read` có thể trả error; không được nuốt exception.
- Giới hạn kết nối, retry có jitter/deadline, circuit-breaker, cancellation.
- Audit findings cần retention/encryption/tenant isolation.
- **Target-only pass** duyệt target generation và xác minh authoritative absence, sau đó mới đánh dấu full audit complete.
- Repair worker riêng dùng conditional idempotent sink, kiểm tra lại trước xóa/upsert.
- Metrics phân biệt scanned/classified/findingRecorded/repaired/verified.

Một `SourceState` có `deleted=true` phải có tombstone/receipt từ authoritative source. Nếu source hard-delete làm key biến mất, worker này không thể tự phát hiện extra, vì vậy cần target-only audit riêng như đã mô tả.

### 22.2. Xử lý lỗi giữa việc ghi findings và checkpoint

```text
Classify S-101 as STALE
Persist finding (audit-77, SHOP-A:S-101) -> committed
CRASH before checkpoint
Restart from previous lastVerifiedKey
Classify S-101 again
Persist same finding ID -> no duplicate logical finding
Advance checkpoint
```

Một hệ thống cần hỗ trợ reclassification: lần thứ hai có thể thấy target đã bắt kịp và finding `IN_SYNC` thay vì `STALE`. Do đó audit result có thể được **versioned/upsert** theo `(auditId, key, observationRevision)` hoặc lưu một journal các observations; không khóa mãi kết luận stale đầu tiên như tình trạng hiện tại.

## 23. Tách audit, repair và rebuild thành ba quyền vận hành

Một phản hồi production an toàn nên có ba chế độ:

| Chế độ | Được làm gì? | Không được làm gì? |
| --- | --- | --- |
| **AUDIT** | Đọc, so, lập findings/metrics và report | Không tự xóa/upsert dữ liệu |
| **REPAIR** | Upsert/delete có điều kiện cho những findings đủ bằng chứng | Không sửa `UNKNOWN`, không ghi lùi version |
| **REBUILD** | Tạo shadow generation, backfill, CDC catch-up, verify và cutover | Không xóa active generation trước khi có rollback |

Nếu phát hiện 10.000.000 `MISSING` sau 1 phút MongoDB read timeout, **không cho chạy auto-repair**. Đặt safeguards:
- Stop-the-world hoặc circuit breaker khi missing ratio tăng đột biến.
- Sampling/canary verification trước bulk mutation.
- Quota số deletes mỗi job/tenant.
- Two-person approval hoặc change management cho bulk deletion khi có hậu quả lớn.
- Dry-run diff report và inventory snapshot.
- Khóa generation/manifest/schema version vào repair plan.
- Thao tác idempotent và audit mọi lần apply.

### 23.1. Các mức quyết định

```text
Candidate drift
  |
  +-- Source or target read error? -> UNKNOWN, do not mutate
  |
  +-- Within freshness SLO? -> PENDING, recheck later
  |
  +-- Wrong schema version? -> migrate or rebuild
  |
  +-- Confirmed stale/missing and repairable? -> guarded upsert
  |
  +-- Confirmed extra with tombstone/eligibility proof? -> guarded delete
  |
  +-- Widespread corruption or lost CDC history? -> shadow rebuild
  |
  +-- Missing authoritative data/archive? -> incident/limited recovery
```

Khi một repair hoàn tất, cần update **finding resolution state** và đọc lại để xác nhận. Một task job “queued” không có nghĩa source/target đã hội tụ.


## 24. Quan sát drift, độ trễ và tiến độ khắc phục

Không nên chỉ theo dõi “consumer vẫn chạy” hoặc “last event time mới”. Một consumer có thể đọc đều nhưng ghi lỗi hàng nghìn events; một projection có thể có watermark mới nhưng dữ liệu cũ ở một partition vẫn sai.

| Metric / tín hiệu | Ý nghĩa |
| --- | --- |
| `source_committed_watermark` | Mốc đã commit theo nguồn và partition |
| `consumer_last_fetched_watermark` | Mốc đã đọc, **không** là mốc xử lý thành công |
| `consumer_last_applied_watermark` | Mốc sink effect đã được xác nhận |
| `projection_published_generation` | Generation/read model đang phục vụ traffic |
| `projection_lag_seconds` | Độ trễ đã áp, theo phạm vi được định nghĩa |
| `reconciliation_scan_coverage_ratio` | Phần tập khóa đã kiểm tra trên manifest |
| `reconciliation_keys_verified_total` | Keys đã đối chiếu hợp lệ, không chỉ fetch |
| `reconciliation_findings_total` | Số findings theo loại và projection |
| `reconciliation_pending_convergence_total` | Sai khác nằm trong grace period |
| `reconciliation_unknown_total` | Không đủ bằng chứng do read/snapshot/ACL lỗi |
| `reconciliation_false_positive_total` | Candidate biến mất sau recheck/lag |
| `reconciliation_oldest_unresolved_age` | Drift tồn tại lâu nhất chưa được sửa |
| `repair_attempts/success/conflict_total` | Số lần sửa, version guard/CAS conflicts |
| `repair_replay_total` | Repair retry cùng operation ID |
| `repair_delete_candidates_total` | Khối lượng xóa cần kiểm tra |
| `rebuild_backfill_progress` | Phần manifest đã tạo trong shadow |
| `rebuild_cdc_catchup_lag` | Còn bao xa tới cutover watermark |
| `rebuild_verification_failures` | Bao nhiêu partitions chưa đạt invariant |
| `change_stream_history_headroom` | Còn bao lâu trước khi resume token quá cũ |
| `dead_letter_unresolved_total` | Events chưa xử lý/đối soát |
| `graph_integrity_mismatches` | Orphan node, missing edges, sai tenant |
| `aggregate_count_sum_diff` | Sai lệch số liệu rollup |
| `source_target_query_latency_p95/p99` | Chi phí/độ trễ đọc đối soát |
| `tenant_scan_budget_exceeded` | Nguy cơ một tenant chiếm tài nguyên |

Không dùng `shipmentId`, `eventId`, `resumeToken` hoặc user ID làm metrics labels: cardinality và quyền riêng tư có thể trở thành vấn đề nghiêm trọng. Trường hợp cần điều tra một record cụ thể, dùng audit log có kiểm soát quyền/retention.

### 24.1. Freshness SLO có thể đo theo phiên bản và thời gian

Ví dụ mục tiêu vận hành: **99,9% những cập nhật đủ điều kiện trở nên nhìn thấy trong projection trong vòng 120 giây**. Để đo đúng, cần dữ liệu nguồn cho thời gian commit và bằng chứng target đã áp version tương ứng, không chỉ dùng thời gian Java consumer phát log.

SLO này không đồng nghĩa mỗi `Query` ngoài hệ đều là strong read. Nếu target chỉ eventual, phải kiểm tra thời điểm **read path có thể quan sát** phiên bản mới theo hợp đồng. Một số batch analytics cho phép watermark cách vài giờ; không dùng cùng SLO cho tất cả projections.

### 24.2. Cảnh báo nên nhìn cả backlog và tỷ lệ lỗi theo partition

Nếu một consumer partition dừng nhưng partitions khác vẫn chạy, global max watermark có thể trông mới. Theo dõi **minimum per-partition applied watermark**, lag distribution, oldest unresolved finding, DLQ và source history retention headroom. Khi nguồn retention gần hết mà backlog chưa xử lý, ưu tiên bảo vệ history/khởi động recovery trước khi thực hiện optimization nhỏ.

### 24.3. Một báo cáo đối soát cần có giới hạn của kết luận

```json
{
  "auditId": "audit-77",
  "projection": "shipment-search-v3",
  "snapshotManifest": "manifest-2026-11",
  "generation": "gen8",
  "scanCoverage": 1.0,
  "sourceSidePassComplete": true,
  "targetOnlyPassComplete": true,
  "verifiedKeys": 1000000,
  "pendingConvergence": 100,
  "unresolvedDrift": 4,
  "unknown": 0,
  "lastAppliedWatermark": "opaque-source-position",
  "result": "FAILED_VERIFICATION"
}
```

`scanCoverage=1.0` ở ví dụ là coverage theo manifest đã đóng, không phải “100% mọi shipment từng tồn tại trong lịch sử”. `result=FAILED_VERIFICATION` vì còn 4 unresolved drift; không đổi sang PASS chỉ vì số verifiedKeys lớn.

## 25. Runbook: xử lý một đợt sai lệch lớn mà không làm hại nguồn

### 25.1. Điều tra trước khi repair

1. **Xác định phạm vi:** tenant, projection, generation, schema, loại dữ liệu và earliest observed mismatch.
2. **Kiểm tra health:** MongoDB read concern/primary, Redis eviction/Streams pending, Cassandra replica availability, Neo4j transactions/CDC.
3. **Tách known vs unknown:** nếu source đang lỗi, không phát lệnh delete dựa trên kết quả rỗng.
4. **Kiểm tra freshness SLO:** tình trạng đang hội tụ hay đã vượt thời gian chấp nhận?
5. **Đọc một mẫu authoritative keys** theo consistency phù hợp, kèm target version/schema/digest.
6. **Xác minh mapper/contract:** schema mới có làm thay đổi canonical fields không?
7. **Kiểm tra nguồn thay đổi:** outbox/CDC retention, token, DLQ, event gaps, source ownership.
8. **Kiểm tra version conflict:** target có newer version không, consumer có đang apply song song không?
9. **Khoanh vùng:** một tenant/partition hay toàn generation, có quan hệ tới deployment nào?
10. **Lập repair plan:** audit-only hoặc small conditional repair trước; nếu rộng thì shadow rebuild.
11. **Thực hiện có giới hạn:** concurrency, dry run, delete quota, rollback và audit logging.
12. **Xác minh sau sửa:** key membership, field versions, canonical digest, tombstones, graph edges, aggregates và watermark.
13. **Chốt incident:** nguyên nhân gốc, gap duration, ảnh hưởng UX/quyền riêng tư, hành động phòng ngừa.

### 25.2. Khi nào nên tạm dừng auto-repair?

Tạm dừng nếu xuất hiện một trong các dấu hiệu:
- Số `MISSING` tăng bất thường cùng thời điểm nguồn read lỗi.
- Source snapshot/manifest không còn đáng tin.
- CDC resume token bị mất history, không biết khoảng event bị bỏ.
- Reconciler thấy target `AHEAD` ở quy mô lớn và chưa giải thích được.
- Repair version guards báo conflict hàng loạt.
- Có yêu cầu xóa dữ liệu cá nhân mà policy retention/tombstone chưa rõ.
- Schema/mapper đang triển khai không thống nhất.
- Target indexes/constraints chưa sẵn sàng.
- Rebuild đạt count nhưng graph/aggregate invariants không khớp.

Không cố đạt “0 drift” bằng cách tắt guards hoặc bỏ qua `UNKNOWN`; đó là cách biến phép kiểm toán thành tác nhân gây sai lệch mới.

### 25.3. Khi nào chuyển sang rebuild?

Ưu tiên shadow rebuild khi:
- Một release mapper đã tạo projection sai hàng loạt.
- Event log không còn đủ history để replay phần thiếu.
- Constraints/identity mapping đã thay đổi không tương thích.
- Có nhiều target-only/orphan records không thể suy đúng bằng patch nhỏ.
- Aggregate state không thể đảo lại từng contribution.
- Projection không còn tin cậy để chứng minh nguồn gốc của từng record.
- Nâng version index/schema cần migration có kiểm chứng.

Nếu source data cũng mất, cần backup/archive/incident response, không thể tuyên bố rebuild chắc chắn khôi phục điều không còn nguồn.

## 26. Ma trận kiểm thử: từ drift thông thường tới rebuild khi crash

Test phải chia thành unit, integration, fault-injection và load tests. Các trường hợp liên quan failover, stream expiration hoặc delete hàng loạt phải dùng môi trường test được phép.

| ID | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| D01 | Source và target cùng key/version/schema/fields | `IN_SYNC` |
| D02 | Source có key, target không có, vượt SLO | `MISSING` confirmed candidate |
| D03 | Target version thấp hơn source | `STALE`, không kết luận ngay nếu trong grace |
| D04 | Cùng version, field khác | `CONTENT_MISMATCH` |
| D05 | Target schema v2, contract v3 | `SCHEMA_MISMATCH`, cần migration/rebuild |
| D06 | Target version lớn hơn source đọc | `AHEAD`, không ghi lùi |
| D07 | Source hard-delete nhưng target còn item | `EXTRA` chỉ sau authoritative absence proof |
| D08 | Source đọc timeout, target còn item | `UNKNOWN`, tuyệt đối không auto-delete |
| D09 | Redis cache key bị TTL xóa | Normal cache miss, không là missing projection bắt buộc |
| D10 | Redis cached entry cùng key nhưng version cũ | Cache stale, refill/invalidate theo policy |
| D11 | Redis `SCAN` trả duplicate keys | Dedup/idempotent audit, không double count |
| D12 | Redis `SCAN` trả empty page, cursor còn | Tiếp tục iteration |
| D13 | Redis keyspace thay đổi giữa SCAN | Không tuyên bố snapshot |
| D14 | Redis Streams sink commit, crash trước XACK | Reclaim/replay an toàn, không nhân đôi effect |
| D15 | Redis Streams trim message đang pending | Phát hiện mất payload, mở recovery gap |
| D16 | Redis 8.2+ trim options vs release cũ | Capability/version được đối chiếu |
| D17 | MongoDB Change Stream duplicate delivery | Target update idempotent |
| D18 | MongoDB event v17 đến sau v18 | Version guard giữ v18 |
| D19 | MongoDB token còn history | Resume từ last-applied, không bỏ event |
| D20 | MongoDB token hết history | `NEEDS_REBUILD` hoặc backfill, không resume từ now âm thầm |
| D21 | MongoDB invalidate event | Dùng protocol `startAfter` nếu hỗ trợ/đúng điều kiện |
| D22 | MongoDB thay pipeline khi resume | Reject/khởi tạo cutover có kiểm chứng |
| D23 | Scan snapshot rồi mở CDC quá muộn | Test phát hiện gap, thay bằng no-gap handoff |
| D24 | Backfill v18 đến sau CDC v19 | Target giữ v19 |
| D25 | Delete v20 rồi replay insert v19 | Tombstone ngăn resurrect |
| D26 | Cùng version nhưng khác canonical digest | Báo conflict, không ghi đè im lặng |
| D27 | Thứ tự trường JSON khác | Canonical digest vẫn bằng nhau |
| D28 | Timestamp/decimal khác serialization | Canonicalization giữ semantics/precision |
| D29 | Count source=target nhưng keys khác | Two-way key diff phát hiện missing/extra |
| D30 | Source-side scan không quét target | Không tuyên bố đã phát hiện target-only extras |
| D31 | Một page chỉ fetch, chưa persist finding | Không advance lastVerifiedKey |
| D32 | Persist finding xong, crash trước checkpoint | Replay same audit key không nhân đôi |
| D33 | Hai audit workers cạnh tranh | Lease/CAS/fencing từ chối stale owner |
| D34 | Source key thay giữa hai pages | Manifest/snapshot phát hiện mismatch hoặc có reconciliation |
| D35 | Target có duplicate graph node do thiếu unique constraint | Integration test bắt duplicate |
| D36 | Neo4j node đủ nhưng edge CURRENT_AT thiếu | Relationship audit phát hiện |
| D37 | Neo4j edge nối sang tenant khác | Policy/graph check phát hiện |
| D38 | Neo4j CDC identifier từ database đã restore | Reject token không tương thích |
| D39 | Neo4j CDC bị OFF rồi ON | Phát hiện continuity broken, rebuild/cutover lại |
| D40 | Cassandra replicas chưa repair, read CL khác | Không dùng dữ liệu stale làm deletion proof |
| D41 | Cassandra `nodetool repair` chạy | Không tự đánh dấu Neo4j projection repaired |
| D42 | Cassandra paging state khác params | Reject token, dùng đúng query/manifest |
| D43 | Cassandra tombstone TTL và late replay | Không tạo lại dữ liệu đã xóa do thiếu negative receipt |
| D44 | Aggregate 5m được sửa vì late event | 1h/1d rollups được invalidate/recompute |
| D45 | Avg của 2 windows có counts khác | Merge `sum/count`, không average averages |
| D46 | Histogram p95 nhiều partitions | Merge histogram/sketch, không avg p95 |
| D47 | Target-only extra nhưng source read permission error | UNKNOWN, không delete |
| D48 | Auto-repair thấy 90% records missing đột ngột | Circuit breaker/dry run chặn bulk delete |
| D49 | Repair write ACK mất | Readback/version/receipt rồi retry same operation |
| D50 | Repair v18 cạnh tranh CDC v19 | Không ghi lùi; recheck v19 |
| D51 | Shadow gen8 backfill hoàn tất nhưng CDC còn trễ | Chưa cutover |
| D52 | Shadow gen8 đã catch-up nhưng checksum khác | FAILED_VERIFICATION, chưa cutover |
| D53 | Rebuild mapping v4 trong khi reader chỉ hỗ trợ v3 | Compatibility gate từ chối switch |
| D54 | Cutover gen8, rollback gen7 không còn cập nhật | Rollback phải có CDC catchup/điều kiện |
| D55 | Target-side scan hết nhưng source-side còn chạy | Audit chưa toàn phần |
| D56 | Tenant A yêu cầu audit keys của tenant B | Scope/ACL từ chối |
| D57 | Resume token/PII xuất hiện trong metric labels/log | Redaction policy ngăn lộ |
| D58 | Audit sampling 1% không thấy lỗi | Không tuyên bố full audit |
| D59 | One partition lag nhưng global max watermark mới | Theo dõi min/partition distribution |
| D60 | Source data đã TTL xóa và archive không có | Báo giới hạn phục hồi, không giả hoàn tất |

### 26.1. Unit test không chứng minh integration guarantees

`DriftClassifierTest` chỉ xác minh logic so sánh nội bộ Java. Nó không chứng minh:
- MongoDB source snapshot có coverage và read concern đúng.
- Redis pending claim/stream retention thực tế.
- Cassandra replica repair hoặc tombstone correctness.
- Neo4j unique constraints/transaction retry/cross-tenant paths.
- Search index alias switch là atomic trên tất cả clients.
- Driver cancellation/timeout không để lại effect mơ hồ.

Cần integration tests với database version, topology và failure modes thật (nhưng trong môi trường test), và load tests cho hàng triệu records/partitions.

### 26.2. Một chuỗi kiểm thử rebuild có giá trị

1. Tạo manifest 1.000 shipments, 100 records đã archived/ineligible, 10 hard deletes có tombstones.
2. Tạo gen7 với vài stale/missing/extra/mismatched edges.
3. Mở cutover log position đúng, bắt đầu backfill gen8.
4. Trong lúc backfill, tạo v19 của một shipment đã được đọc ở v18.
5. Đảm bảo CDC v19 áp trước khi backfill v18 đến, target không downgrade.
6. Thử delete v20, rồi replay v19, target không resurrect.
7. Inject crash sau khi sink effect ACK nhưng trước checkpoint; worker chạy lại idempotently.
8. Force MongoDB Change Stream history gap; job phải fail `NEEDS_REBUILD`, không âm thầm publish gen8.
9. Khi không có gap, replay tới watermark, full keyset diff và graph/aggregate checks.
10. Thử canary generation switch; validate query latency và tenant isolation.
11. Khi gen8 đã cutover, tiếp tục writes; thử rollback theo kế hoạch để chắc gen7 không trở thành stale không kiểm soát.
12. Audit sau 24h, xác nhận drift vẫn trong SLO và không có unknown findings.

## 27. Bài thực hành: đối soát và tái tạo màn hình theo dõi vận đơn

Một nền tảng giao hàng có:
- **MongoDB Shipments** là nguồn `status`, `currentHubId` và version.
- **Redis** là cache có TTL cho trạng thái tra cứu.
- **Cassandra** lưu lịch sử scan events theo shipment/sequence.
- **Neo4j** là read model cho hub/tracking relationships.
- **Search index** cho trang lọc danh sách; schema hiện tại là v2, sẽ nâng lên v3.
- Java worker dùng transactional outbox hoặc MongoDB Change Streams để phát thay đổi.

Sự cố mô phỏng:
- MongoDB đã ghi `S-101 v18 = DELIVERED`; Neo4j mới ở v16.
- Search index thiếu S-103 dù record vẫn active.
- Neo4j có relationship của S-105 trỏ hub thuộc tenant khác.
- Redis cache còn S-104 v17 trong khi nguồn v19.
- Một shipment S-106 đã xóa v20, nhưng event v19 được replay.
- `shipment_search_v2` cần được xây lại thành `shipment_search_v3` khi writes vẫn tiếp tục.

**Nhiệm vụ:**

1. Vẽ ownership map cho từng store, phân biệt cache/authoritative/projection/event log.
2. Định nghĩa projection contract của Neo4j và search index với eligibility và schemaVersion.
3. Thiết kế `EntityKey`, `sourceVersion`, `sourceEventId`, `canonicalDigest` và tombstone.
4. Phân loại các tình huống S-101..S-106, nêu bằng chứng cần thêm trước khi repair.
5. Viết canonicalizer có type tags/field ordering và test null/missing, decimal, timestamp.
6. Implement classifier Java trả `IN_SYNC`, `MISSING`, `STALE`, `AHEAD`, `CONTENT_MISMATCH`.
7. Lập audit manifest theo tenant/partition, dùng keyset và checkpoint lastVerified.
8. Làm source-side + target-only passes để phát hiện cả missing lẫn extra.
9. Thử consumer lag 20 giây với SLO 120 giây; vì sao chưa nhất thiết là incident?
10. Thiết kế version-guarded upsert; v19 không bị ghi lùi thành v18.
11. Thiết kế negative receipt/tombstone để v19 không hồi sinh S-106 đã xóa v20.
12. Với MongoDB, giải thích no-gap snapshot + Change Stream handoff và giới hạn oplog.
13. Với Redis, phân biệt cache miss với missing required projection; thử SCAN duplicate/empty page.
14. Với Redis Streams, mô tả `XREADGROUP`, `XACK`, `XPENDING` và `XAUTOCLAIM` sau crash.
15. Với Cassandra, phân biệt `nodetool repair` replicas với application reconciliation.
16. Với Neo4j, kiểm tra orphan relationships, uniqueness và CDC identifier theo database.
17. Tạo shadow gen3, backfill từ manifest, replay CDC tới cutover watermark và full audit.
18. Thử phiên bản mapper thay trong lúc rebuild, bảo đảm sourceVersion/schemaVersion không bị nhầm.
19. Đề xuất generation routing/alias switch và rollback khi writes tiếp tục.
20. Đặt quotas max mutations/deletes, canary và phê duyệt cho bulk repair.
21. Viết ít nhất 15 tests của D01..D60, có 5 fault-injection tests ở những ranh giới có thể mất dữ liệu.
22. Xây dashboard theo consumer lag, unresolved findings, oldest drift, rebuild coverage, stream history headroom.
23. Chạy thử trường hợp source timeout; chứng minh không tạo hàng nghìn delete commands.
24. Khi source history đã mất và không có archive, trình bày chính xác những gì **không thể** khôi phục.

**Tiêu chí đạt:** không coi toàn bộ dữ liệu dẫn xuất là authoritative, không phát lệnh xóa từ read error, mọi sửa chữa có identity/version/idempotency, và chỉ cutover khi generation mới **bao phủ đúng input, bắt kịp thay đổi và được xác minh**.

## 28. Checklist kiểm toán, repair và rebuild trong sản xuất

1. **Ownership rõ:** mỗi field/aggregate có một nguồn có thẩm quyền đã xác nhận.
2. **Projection contract:** identity, eligibility, transformations, schema version và deletes.
3. **Phân biệt cache với required index:** cache miss không tự là drift.
4. **Có provenance:** sourceVersion, schemaVersion, eventId, generation và watermark.
5. **Canonicalization đúng:** normalize types/units/null/timestamps/sets, không hash raw JSON tùy tiện.
6. **Không chỉ so count:** cần kiểm tra keysets, versions, digests và graph/aggregate invariants.
7. **Source read thành công mới là bằng chứng:** lỗi/permission không thành “absent”.
8. **Grace period theo SLO:** tách lag bình thường với drift lâu dài.
9. **Watermark có scope:** source committed khác consumer fetched/applied.
10. **Đối soát hai chiều:** source-only và target-only, tránh bỏ sót extras.
11. **Có snapshot/manifest:** nhiều pages không tự cho cùng point-in-time.
12. **Checkpoint durable:** `lastVerified` chỉ tiến sau kết quả so sánh/repair được ghi bền.
13. **CAS, lease, fencing:** ngăn worker cũ ghi lùi.
14. **Repair idempotent:** same operation ID có cùng logical effect.
15. **Version guard:** sự kiện cũ không overwrite bản mới.
16. **Tombstones/negative receipts:** delete không bị stale event hồi sinh.
17. **No-gap cutover:** snapshot + CDC/outbox phải có ranh giới đã chứng minh.
18. **Log retention đủ dài:** backfill+retry+recovery nằm trong lịch sử có thể replay.
19. **Mất token không được che giấu:** đánh dấu NEEDS_REBUILD hoặc backfill.
20. **MongoDB:** Change Stream token opaque, pipeline/options và oplog history hợp lệ.
21. **Redis cache:** TTL/eviction là bình thường, không ép cache full completeness.
22. **Redis SCAN:** duplicate/empty page/keyspace mutating, không là snapshot.
23. **Redis Streams:** pending, reclaim, XACK sau durable sink effect.
24. **Cassandra:** sửa replica nội bộ khác application projection repair.
25. **Cassandra data model:** partition/clustering key, TTL/tombstones, CL và paging.
26. **Neo4j:** so node/edge identity, uniqueness, tenant and relationship integrity.
27. **Neo4j CDC:** đúng edition, database ID, log retention và CDC mode.
28. **Aggregates:** đối soát mergeable states/coverage, không trung bình của p95.
29. **Shadow rebuild:** tạo generation mới, backfill, catch-up, verify rồi cutover.
30. **Rollback có điều kiện:** old generation có thể stale sau cutover.
31. **Có dry-run và mutation quota:** ngăn auto-repair xóa diện rộng.
32. **Unknown là trạng thái thật:** không cưỡng ép thành MISSING hoặc IN_SYNC.
33. **Đo chất lượng:** oldest drift, unresolved count, reconciliation coverage và per-partition lag.
34. **Bảo mật:** tenant isolation, least privilege, PII và resume tokens không lọt logs.
35. **Có integration/fault tests:** test crash windows, stale events, token loss, tombstone và failover.
36. **Có runbook:** ai được repair/rebuild/cutover, cách rollback và lúc nào phải mở incident.

## 29. Tài liệu kỹ thuật tham khảo và giới hạn phiên bản

- [MongoDB Change Streams](https://www.mongodb.com/docs/manual/changestreams/): `resumeAfter`, `startAfter`, same pipeline/options, oplog history và resume tokens.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): keyset/aggregation/bulk writes, transactions và error handling.
- [Redis SCAN](https://redis.io/docs/latest/commands/scan/): duplicate keys, empty pages, COUNT hint và các bảo đảm hạn chế khi tập khóa thay đổi.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/): consumer groups, pending entries và stream lifecycle.
- [Redis XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/): reclaim pending messages và trường hợp payload đã bị trim.
- [Redis XTRIM](https://redis.io/docs/latest/commands/xtrim/): retention/trimming và thay đổi `KEEPREF/DELREF/ACKED` theo Redis 8.2+.
- [Apache Cassandra Repair](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/repair.html): Merkle trees, consistency giữa replicas, `nodetool repair` và phạm vi anti-entropy.
- [Apache Cassandra Java Driver Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): `PagingState`, `AsyncResultSet` và same-query constraints.
- [Neo4j CDC Introduction](https://neo4j.com/docs/cdc/current/): edition/feature scope và identity caveats.
- [Neo4j CDC Procedures](https://neo4j.com/docs/cdc/current/procedures/): `db.cdc.current`, `db.cdc.earliest` và change identifiers theo database.
- [Neo4j CDC Troubleshooting](https://neo4j.com/docs/cdc/current/troubleshooting/): invalid identifier, transaction-log retention và continuity.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions và resource lifecycle.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): unique constraints, matching và query execution.

**Lưu ý triển khai:** driver/release, edition, topology và retention thay đổi theo thời gian. Trước khi vận hành, phải kiểm tra chức năng thực sự được bật trong MongoDB, Redis, Cassandra và Neo4j. Các ví dụ Java/Cypher trong bài minh họa hợp đồng và điểm kiểm soát, không thay thế integration tests hay một migration script đã được phê duyệt.

**Kết luận:** đối soát không phải một lần so tổng số rows; đó là quá trình **định nghĩa nguồn có thẩm quyền, cố định phạm vi, so đúng identity/version/schema/nội dung, phân biệt lag với drift, và sửa có điều kiện**. Khi bản dữ liệu dẫn xuất không còn đáng tin, cần tạo shadow generation từ một nguồn đủ history, kết nối snapshot với CDC không mất khoảng cập nhật, verify và chỉ sau đó mới chuyển traffic. Với ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, điểm quyết định chất lượng không nằm ở số lần retry mà ở **bằng chứng về độ đầy đủ, tính đúng và khả năng tái tạo của dữ liệu dẫn xuất**.
