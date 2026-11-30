# Diễn tập phục hồi để kiểm chứng thao tác đọc ghi sau khôi phục

## 1. Bối cảnh và mục tiêu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập nhiều mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Bài học thuộc chương **Sao lưu và khôi phục** tập trung vào một yêu cầu thiết thực: **sau khi phục hồi dữ liệu, ứng dụng có thực sự đọc và ghi đúng hay không?**

Một backup có thể có checksum hợp lệ, công cụ restore báo thành công và database khởi động được, nhưng dịch vụ vẫn có thể hỏng vì thiếu index/constraint, schema không tương thích, credential không có quyền ghi, replica chưa hội tụ, dữ liệu cache cũ, queue retry bị phát lại hoặc client kết nối nhầm cluster. Diễn tập phục hồi (*recovery drill*) phải kiểm chứng được hoạt động cuối cùng của hệ thống, không dừng ở thông báo restore success.

**Mục tiêu học tập:** sau bài này, người học có thể thiết kế kịch bản recovery drill, định nghĩa tiêu chí RPO/RTO, dựng môi trường cách ly, chọn dữ liệu vàng làm oracle, thực hiện phép thử read/write bằng Java với MongoDB/Redis/Cassandra/Neo4j, đối soát dữ liệu nhiều hệ, kiểm chứng failover và tạo biên bản kết quả có bằng chứng.

## 2. Backup, restore và recovery khác nhau thế nào?

| Khái niệm | Kết quả thực sự cần chứng minh |
| --- | --- |
| Backup | Có snapshot/log/metadata, nguồn và mốc dữ liệu, checksum, khả năng truy cập các bản incremental |
| Restore | Đã nạp dữ liệu và cấu hình cần thiết sang đích, không thiếu thành phần bắt buộc |
| Recovery | Dịch vụ Java có thể tiếp tục phục vụ những luồng đọc và ghi đúng hợp đồng dữ liệu |
| Recovery drill | Thử quy trình phục hồi trong điều kiện kiểm soát, đo thời gian và phát hiện thiếu sót |
| Failover | Chuyển sang node/cụm khác khi hỏng; có thể cần đồng bộ/đối soát và không đồng nghĩa restore |
| Reconciliation | So dữ liệu nghiệp vụ/receipt/event ở các hệ để xác nhận hoặc sửa sai sau phục hồi |

Năm lớp kiểm chứng giúp phân định:

1. **Storage ready:** tiến trình chạy, topology phù hợp, backup đã nạp.
2. **Application access:** driver Java kết nối thành công qua TLS/auth/role đúng.
3. **Baseline read:** dữ liệu cũ theo recovery point đọc được và đúng.
4. **New write:** ứng dụng tạo, cập nhật, xóa và đọc lại canary với constraint/transaction phù hợp.
5. **Business flow:** API nghiệp vụ hoạt động, các hệ phụ được đối soát, retry không nhân đôi tác động.

Chỉ đạt lớp 1–2 chưa có nghĩa là phục hồi thành công. Lớp 5 cũng không thay được các phép kiểm tra riêng về tính toàn vẹn dữ liệu cũ và durability của lệnh ghi mới.

## 3. Xác định RPO, RTO và dấu mốc kiểm chứng

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận khi xảy ra sự cố; thường biểu diễn bằng thời gian hoặc một watermark nghiệp vụ. **RTO (Recovery Time Objective)** là thời gian tối đa chấp nhận để khôi phục khả năng phục vụ. Cần định nghĩa thời điểm bắt đầu/kết thúc đo trước diễn tập.

~~~text
Giả định:
  Incident detected:              14:20:00 UTC
  Latest provably recovered event: 14:14:30 UTC
  Java API read + write ready:     15:05:00 UTC

Observed RPO: 5 phút 30 giây
Observed RTO: 45 phút, tính từ detection đến API usable
~~~

Nếu yêu cầu RPO ≤ 5 phút và RTO ≤ 60 phút thì trường hợp này **trượt RPO**, dù đã đáp ứng RTO. Đây là số minh họa, không phải ngưỡng chuẩn cho mọi dự án.

Phải phân biệt **mốc thời gian gắn trên tên backup** với điểm phục hồi đã được chứng minh từ snapshot/log/offset/transaction position. Với hệ có CDC/outbox, checkpoint có thể là eventId, aggregateVersion, resume token hoặc offset đã tiêu thụ. Sau restore, RTO phải bao gồm cả thời gian cấu hình, kiểm tra data integrity, xây lại index, kết nối Java, phục hồi projection và nghiệm thu đọc/ghi.

Nếu không có dấu mốc log đủ tin cậy, RPO thực tế có thể **chưa xác định**; không ghi “đạt RPO” chỉ vì restore không báo lỗi.

## 4. Chọn kịch bản diễn tập và tiêu chí nghiệm thu

Một số kịch bản đáng diễn tập:

- Mất một node, cần tái tạo dữ liệu và đưa node vào cluster.
- Mất cả cluster hoặc region, cần restore sang cluster mới.
- Xóa nhầm collection/keyspace/graph database, cần phục hồi phạm vi bị mất.
- Dữ liệu hỏng logic, cần point-in-time recovery trước mốc lỗi rồi replay tác động hợp lệ.
- Backup gần nhất hỏng, phải dùng bản trước và tính lại RPO.
- Credential/key giải mã/permission của môi trường cũ không dùng được ở môi trường mới.
- Dữ liệu MongoDB, Redis, Cassandra và Neo4j về các mốc thời gian khác nhau.
- Restore sang phiên bản database/driver khác được công ty hỗ trợ; kiểm tra schema và compatibility.
- Dịch vụ nhận retry/queue cũ sau khôi phục, nguy cơ thực hiện effect hai lần.

Chọn tiêu chí ngay từ đầu. Ví dụ một dịch vụ đặt hàng: “Trong 60 phút kể từ lúc phát hiện sự cố, phục hồi MongoDB làm nguồn đơn hàng và outbox tại mốc không quá 10 phút cũ; API Java có thể đọc đơn và tạo đơn mới; Redis được nạp hoặc xây lại; Cassandra và Neo4j projection hội tụ trong giới hạn đã xác định; không tạo hai đơn khi retry cùng idempotency key”.

Mỗi kịch bản cần có người phụ trách, môi trường đích, dữ liệu/cấu hình đầu vào, thời gian cho phép, điểm abort và artifacts đầu ra. Không đánh dấu PASS cho một kịch bản bằng cách thử sang kịch bản dễ hơn.

## 5. Dựng môi trường cách ly và khóa đường gây tác động ngoài

~~~text
PRODUCTION (nguồn backup, giới hạn truy cập)
              |
       Snapshot + log chain
              |
        Backup repository
              |
              v
    +---------------------------------+
    | RECOVERY DRILL ENVIRONMENT      |
    | MongoDB / Redis / Cassandra     |
    | Neo4j + Java service            |
    | Test harness + data oracle      |
    +---------------------------------+
              |
         Test report
~~~

Diễn tập nên chạy trên cụm/namespace/VPC riêng. Không trỏ nhầm client Java đến production, không chạy phép thử ghi trên dữ liệu người dùng thật và không gửi webhook, email, tin nhắn, thanh toán hay broker event sang production. Kiểm tra connection string, DNS, service discovery, certificate, firewall, keyspace/database, cloud account và IAM trước khi chạy.

Nếu dùng bản sao dữ liệu thật, áp chính sách mã hóa, masking, giới hạn quyền, retention và dọn dẹp. Phục hồi credential cũ hoặc ACL cũ có thể gây rủi ro bảo mật; người thực hiện cần đối chiếu các quyền bị thu hồi sau thời điểm backup.

Để kết quả có tính đại diện, ghi rõ mức tương đồng với production: version CSDL/driver, số node/replication factor, cấu hình disk/network, consistency, TLS, dung lượng dữ liệu và concurrency. Một cluster một node với vài record có thể chứng minh chức năng cơ bản, nhưng **không chứng minh RTO hay failover** của cluster nhiều node.

## 6. Chuẩn bị manifest và oracle dữ liệu vàng

Một bản **recovery manifest** nên được lưu độc lập với cluster có thể hỏng, có lịch sử thay đổi và checksum:

~~~yaml
drillId: drill-312-2026-11-29
source: production-region-a
target: isolated-recovery-region-b
backup:
  snapshotId: snap-1842
  incrementalChain: [snap-1831, snap-1832, snap-1842]
  checkpointUtc: "2026-11-29T14:14:30Z"
  sourceEventWatermark: order-event-582600
  checksumManifest: sha256-manifest-reference
expected:
  mongodb:
    database: orders
    sampleIds: [order-101, order-139]
  redis:
    cacheGroups: [order_cache, cart_cache]
  cassandra:
    keyspace: order_read
    samplePartitionKeys: [customer-18]
  neo4j:
    database: neo4j
    sampleNodeIds: [order-101]
~~~

Các giá trị chỉ là ví dụ; một chain incremental thực tế phải xác định thứ tự và khả năng tương thích theo công cụ backup đang dùng. Manifest cần chứa: phiên bản database, schema migration, snapshot/log position, thời điểm, hạ tầng/topology, khóa mã hóa, checksum artifact, watermark, danh sách oracle records và policy TTL/deletion.

**Dữ liệu vàng** nên gồm dữ liệu đã tồn tại trước snapshot, dữ liệu rất gần recovery point, record đã xóa/tombstone, version có concurrency, dữ liệu có TTL, quan hệ graph và các business key duy nhất. Có thể tạo record nghiệp vụ giả từ trước diễn tập để tránh lộ dữ liệu thật.

| Oracle | Điều cần chứng minh |
| --- | --- |
| order-101 status=PAID, version=7 | Point read đúng nội dung và schema |
| order-139 status=CANCELLED, version=4 | Đúng trạng thái cancel/tombstone |
| inventory-A quantity=32, version=63 | CAS sau restore không làm mất version |
| customer-18 có 12 order | Cassandra partition query/paging đầy đủ |
| order-101 gắn 1 customer, 2 items | Neo4j relationship traversal và uniqueness |
| cart cache group | Redis key type, TTL, fallback và cache consistency |

Checksum file backup chứng minh artifact không thay đổi so với giá trị tham chiếu; nó không tự chứng minh record đầy đủ. Với hash nội dung nghiệp vụ cần canonicalization: thứ tự field JSON, kiểu số, timezone, null, Unicode và các field động. Không so JSON serialize ngẫu nhiên rồi kết luận dữ liệu sai.

## 7. Preflight: điều kiện phải đạt trước khi restore

1. Snapshot, incremental chain, log và manifest đã tồn tại, truy cập và kiểm checksum được.
2. Khóa giải mã, tài khoản/role, network và dung lượng hạ tầng đủ dùng.
3. Công cụ backup/restore và database phiên bản tương thích; cấu hình topology đã xác định.
4. Schema, constraint, index, validator, TTL, UDT và quyền sẽ được khôi phục hoặc tái tạo có kiểm soát.
5. Cấu hình Java app/driver đang trỏ tới địa chỉ recovery environment; có guard chống production.
6. Các integration ngoại vi có khả năng phát hiệu ứng thật đã bị khóa hoặc thay bằng test doubles.
7. Oracle, snapshot watermark, sample records và tiêu chí RPO/RTO được chốt.
8. Có script/read-only bước đối chiếu dữ liệu cũ và namespace canary có quyền ghi riêng.
9. Có deadline từng phase, người điều phối, runbook rollback/cleanup và nơi lưu log.
10. Có quy định dừng diễn tập khi thiếu bằng chứng, không che lỗi bằng việc dùng một backup khác mà không ghi nhận.

## 8. Runbook diễn tập từ backup đến read/write

~~~mermaid
flowchart TD
    A[Chọn kịch bản RPO RTO và manifest] --> B[Kiểm tra backup chain và quyền]
    B --> C[Dựng môi trường cách ly]
    C --> D[Restore dữ liệu schema và metadata]
    D --> E{Storage ready?}
    E -->|No| F[Ghi lỗi và sửa theo runbook]
    F --> E
    E -->|Yes| G[Đối chiếu dữ liệu vàng và watermark]
    G --> H{Integrity và RPO đạt?}
    H -->|No| I[FAIL và lưu bằng chứng]
    H -->|Yes| J[Khởi động Java service với credential thật]
    J --> K[Read query qua driver và API]
    K --> L[Write canary CAS delete và retry]
    L --> M[Business flow và cross-store reconciliation]
    M --> N{SLO RTO và invariants đạt?}
    N -->|No| O[FAIL và báo cáo]
    N -->|Yes| P[PASS lưu artifacts và cleanup]
~~~

Trong runbook, mỗi phase có thời điểm bắt đầu/kết thúc, người thao tác, kết quả và bằng chứng. Không chỉ đo thời gian thực thi restore; thời gian build lại index, thay certificate, routing, warmup và đối soát cũng thuộc RTO nếu dịch vụ chưa đáp ứng contract.

Nếu restore fail, đo thời gian đã dùng và ghi rõ lỗi. Cho phép thử lại trong diễn tập để học cách xử lý, nhưng báo cáo **cả lần thất bại lẫn lần phục hồi hoàn tất**; không reset đồng hồ RTO để làm số đẹp.

## 9. Phân biệt read baseline và write canary

Để tránh làm hỏng bằng chứng, tách hai loại dữ liệu:

**Baseline data:** record có trong backup tại recovery point. Bài kiểm tra read-only dùng ID/hash/version từ manifest và đường đọc theo business API.

**Canary data:** dữ liệu tạo **sau** restore trong namespace dành riêng, ví dụ recovery_probe/drill-312/op-001. Bài kiểm tra tạo, đọc lại, update có điều kiện, thử unique constraint, xóa và kiểm tra không còn dữ liệu theo visibility contract.

Một drill không đạt nếu chỉ đọc được dữ liệu cũ nhưng cụm đang read-only hoặc credential không ghi được. Tương tự, drill không đạt nếu insert canary thành công nhưng record cũ mất hoặc không đạt RPO.

Nên kiểm tra những đường đọc thường dùng: point lookup, filter + sort theo index, paging, partition query, cache hit/miss, graph traversal; và những loại ghi quan trọng: insert, upsert, conditional update/CAS, transaction, idempotent replay, delete, TTL và retry sau timeout.

## 10. Ma trận nghiệm thu đa tầng

| Nhóm | Bài kiểm tra | Chứng cứ PASS |
| --- | --- | --- |
| Artifact | Checksum và backup chain đầy đủ | File/log/manifest hợp lệ |
| Storage | Database ready, đúng topology/schema | State/health và log restore |
| Access | Java client TLS/auth, role read/write | Driver query thành công bằng tài khoản ứng dụng |
| Old records | Point read + hash/version | Khớp manifest tại recovery point |
| Query patterns | Filter/sort/paging/traversal | Kết quả và latency đạt ngân sách |
| Create | Insert canary key mới | Có record duy nhất, đọc lại được |
| Update/CAS | Cập nhật nếu expected version đúng | Update được đúng một lần, stale CAS bị từ chối |
| Uniqueness | Retry insert cùng key | Không có duplicate effect |
| Delete | Xóa canary và đọc lại | Vắng mặt theo contract đọc |
| Transaction | Multi-step atomicity theo store | Không có partial business effect ngoài thiết kế |
| Consistency | Read-your-writes/visibility | Đạt deadline và consistency đã định |
| Durability | Restart/failover sau ACK | Canary còn theo mức bền vững được cam kết |
| Integration | API + outbox + projections | Các hệ hội tụ về source watermark |
| Operations | Metrics/log/alert/backup job | Không mất tín hiệu vận hành |

Eventual consistency có thể cho phép read-after-write trễ, nhưng phải có **visibility deadline hữu hạn**. Không được dùng một lần đọc replica chậm để chứng minh dữ liệu đã mất hay để biện minh cho dữ liệu sai vô hạn.

## 11. Giao diện recovery probe chung cho Java

Nên xây một adapter nhỏ trên từng NoSQL driver để chạy cùng bộ bất biến. Ví dụ Java 17:

~~~java
import java.util.Optional;

public record ProbeRecord(String key, String payload, long version) {}

public interface RecoveryProbePort {
    boolean createIfAbsent(ProbeRecord record);
    Optional<ProbeRecord> read(String key);
    boolean compareAndSet(
            String key, long expectedVersion, ProbeRecord replacement);
    void delete(String key);
}
~~~

MongoDB thực hiện CAS bằng filter theo version và update nguyên tử, Redis dùng Lua/conditional primitive, Cassandra dùng LWT khi cần, Neo4j dùng transaction với constraint/version. Một cặp **read rồi write không điều kiện** không thể thay thế CAS vì hai writer có thể đồng thời đọc cùng version.

Mỗi adapter phải sử dụng credential, topology, database/keyspace và consistency của **môi trường phục hồi**, không dùng mock chỉ trả kết quả như mong muốn. Dữ liệu canary đặt trong namespace riêng; tuyệt đối không ghi vào record oracle cũ.

## 12. Java: kiểm chứng tạo, đọc, sửa và xóa trong deadline

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

public final class RecoveryReadWriteVerifier {
    private final RecoveryProbePort port;

    public RecoveryReadWriteVerifier(RecoveryProbePort port) {
        this.port = port;
    }

    public void verify(String drillId, Duration deadline)
            throws InterruptedException {
        String key = "drill:" + drillId + ":" + UUID.randomUUID();
        ProbeRecord v1 = new ProbeRecord(key, "v1", 1);
        ProbeRecord v2 = new ProbeRecord(key, "v2", 2);

        try {
            require(port.createIfAbsent(v1), "create failed");
            awaitEquals(v1, deadline);

            require(!port.createIfAbsent(v1),
                    "duplicate insert unexpectedly applied");
            require(port.compareAndSet(key, 1, v2), "CAS failed");
            awaitEquals(v2, deadline);
            require(!port.compareAndSet(key, 1, v1),
                    "stale version unexpectedly accepted");
        } finally {
            port.delete(key);
        }
        awaitAbsent(key, deadline);
    }

    private void awaitEquals(ProbeRecord expected, Duration timeout)
            throws InterruptedException {
        long start = System.nanoTime();
        do {
            if (port.read(expected.key()).filter(expected::equals)
                    .isPresent()) return;
            Thread.sleep(100);
        } while (System.nanoTime() - start < timeout.toNanos());
        throw new AssertionError("No matching readback: " + expected.key());
    }

    private void awaitAbsent(String key, Duration timeout)
            throws InterruptedException {
        long start = System.nanoTime();
        do {
            if (port.read(key).isEmpty()) return;
            Thread.sleep(100);
        } while (System.nanoTime() - start < timeout.toNanos());
        throw new AssertionError("Deletion not visible: " + key);
    }

    private static void require(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }
}
~~~

Verifier minh họa một **read/write canary** trong môi trường thử. Nó chưa chứng minh transaction nhiều record, failover, durability sau restart hay idempotency qua timeout; cần test riêng cho từng tình huống. Với timeout bằng 0, deadline bị interrupt hoặc lỗi cleanup, harness phải báo rõ phase và lỗi; không làm mất nguyên nhân thất bại ban đầu. Trong thực tế, nên đo thời gian mỗi bước và ghi structured report, không chỉ ném AssertionError.

### 12.1. JUnit 5 integration test

~~~java
import org.junit.jupiter.api.Test;
import java.time.Duration;

class RecoveredDatabaseIT {
    // Fixture do dự án cung cấp; adapter trỏ đến recovered cluster.
    private final RecoveryProbePort store = RecoveryDrillFixture.adapter();

    @Test
    void readAndWriteWorkAfterRestore() throws Exception {
        new RecoveryReadWriteVerifier(store)
                .verify("task-312", Duration.ofSeconds(10));
    }
}
~~~

**RecoveryDrillFixture** là lớp giả định của dự án, không phải API có sẵn. Test phải được chạy **sau** bước restore artifact thật, không chỉ khởi động một database rỗng bằng Testcontainers. Ngoài bộ canary, cần test riêng dữ liệu vàng trong manifest với phép đọc read-only và oracle xác định từ snapshot.

## 13. Bằng chứng nào đủ để kết luận dữ liệu còn đúng?

Một phép COUNT đơn lẻ không chứng minh dữ liệu nguyên vẹn. Cần kết hợp:

1. **Artifact check:** backup checksum, danh sách files/log segment, thời điểm và version.
2. **Metadata check:** schema, index, constraints, TTL, permissions, partition/token ranges.
3. **Record check:** point read, business-key uniqueness, version, field hash và tombstone.
4. **Query check:** index queries, paging, range/partition, graph traversal, aggregation.
5. **Mutation check:** create/update/delete/transaction theo quyền và consistency thật.
6. **Business invariants:** tổng số đơn, quan hệ order–customer, idempotency receipt, outbox sequence, tổng hợp tồn kho.
7. **Cross-store reconciliation:** source of truth và projection/cache hội tụ đúng mốc.
8. **Operational check:** latency, error, retry, rebuild/repair progress, disk/memory/pool.

Với dataset lớn, có thể kết hợp kiểm tra đầy đủ các tập nhỏ, sample có seed tái lập và kiểm tra tổng hợp/partition theo threshold. Một sample pass không chứng minh toàn bộ cluster không mất token range; báo cáo phải nói rõ độ bao phủ.

## 14. MongoDB: khôi phục xong cần kiểm thử gì?

MongoDB lưu document BSON, collection/index, quyền, transaction và replication metadata. Với replica set hoặc sharded cluster, phải chọn chiến lược backup/restore nhất quán theo topology và phiên bản. Một bản dump đơn lẻ không mặc nhiên là snapshot có tính đồng thời trên toàn bộ các shard.

**Trình tự kiểm thử đề xuất:**

1. Xác nhận mongod/mongos phù hợp, đúng version/topology và database/collection tồn tại.
2. Đối chiếu document count ở những tập xác định, sample _id, canonical field hash và version của các record vàng.
3. Kiểm index quan trọng: unique, compound, TTL, partial; validator và collation. Một truy vấn findById pass nhưng filter/sort chậm có thể vì index build chưa hoàn thành.
4. Kết nối bằng **MongoDB Java Driver** dưới role ứng dụng thật, với TLS và read/write concern đã định; test đọc từ đúng đường có yêu cầu nhất quán.
5. Tạo canary có _id cố định; kiểm tra insert, readback, update theo version, delete và uniqueness.
6. Nếu nghiệp vụ dùng transaction, thêm test commit/abort nhiều collection và outbox trong cùng transaction; test timeout của commit riêng.
7. Khi có change streams/CDC, xác minh cơ chế resume/rebuild khi token không còn hợp lệ sau restore hoặc topology mới.
8. Chỉ xác nhận healthy khi p95 query và connection pool đạt ngân sách, không còn lỗi migration/permission.

### 14.1. Java Sync Driver: tạo và sửa canary

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

void probeMongo(MongoCollection<Document> probes, String drillId) {
    String key = "drill:" + drillId + ":mongo-1";
    Document original = new Document("_id", key)
            .append("payload", "v1")
            .append("version", 1L);
    probes.insertOne(original);
    try {
        Document found = probes.find(eq("_id", key)).first();
        if (found == null || !"v1".equals(found.getString("payload"))) {
            throw new AssertionError("Recovered MongoDB readback failed");
        }

        UpdateResult updated = probes.updateOne(
                and(eq("_id", key), eq("version", 1L)),
                combine(set("payload", "v2"), inc("version", 1L)));
        if (updated.getModifiedCount() != 1) {
            throw new AssertionError("MongoDB CAS failed");
        }
        Document after = probes.find(eq("_id", key)).first();
        if (after == null || !"v2".equals(after.getString("payload"))) {
            throw new AssertionError("MongoDB update readback failed");
        }
        if (probes.updateOne(
                and(eq("_id", key), eq("version", 1L)),
                set("payload", "STALE")).getModifiedCount() != 0) {
            throw new AssertionError("Stale update unexpectedly accepted");
        }
    } finally {
        probes.deleteOne(eq("_id", key));
    }
}
~~~

Mẫu dùng collection **riêng cho drill**; giá trị _id được chọn trước phải đảm bảo chưa tồn tại. Không chạy trên collection sản xuất chỉ để kiểm chứng. Nó chưa chứng minh transaction, failover, durability và unique constraint ngoài _id. Nếu response của insert đã commit bị mất, phải có cơ chế tra _id/receipt và xử lý retry đúng thay vì mù quáng chèn thêm document với ID khác.

### 14.2. Lỗi restore MongoDB nên phát hiện

| Triệu chứng | Rủi ro | Kiểm tra |
| --- | --- | --- |
| findById pass nhưng query filter chậm | Index chưa sẵn sàng | List indexes, explain và p95 |
| API không deserialize record | Schema/codec lệch version | Đọc record vàng bằng đúng Java application |
| Unique constraint bị mất | Tạo trùng bản ghi/receipt | Kiểm index và thử duplicate key canary |
| Một replica trả dữ liệu cũ | Read concern/routing chưa phù hợp | Oracle read theo consistency contract |
| API ghi xong nhưng CDC không chạy | Resume token/outbox bị lệch | Test event emission + projection watermark |
| Transaction commit UNKNOWN | Không biết đã ghi hay chưa | Receipt + reconciliation; không suy luận rollback từ timeout |

## 15. Redis: cache, TTL và receipt có còn đúng sau restore?

Redis có thể chỉ là cache có thể xây lại, cũng có thể giữ session, idempotency receipts, streams hoặc những dữ liệu cần độ bền nhất định. Vì vậy **không có một tiêu chí restore Redis duy nhất**.

Khi Redis là cache, có thể khởi động với cache rỗng nếu kiến trúc cho phép và đo được chi phí warmup. Khi Redis giữ receipt hoặc trạng thái phân tán quan trọng, việc mất key có thể gây retry lặp effect; phải tính RPO và độ bền riêng.

### 15.1. Các bài kiểm tra thiết yếu

- Xác định RDB/AOF và lịch sử snapshot tương thích, file đã nạp vào đúng Redis node/namespace; không suy ra dữ liệu mới nhất chỉ từ việc INFO trả OK.
- Kiểm **key type**, value, TTL, key prefix, Redis ACL, memory policy/eviction và tính tương thích ứng dụng.
- Test cache hit; cache miss/fallback; độ trễ từ database nguồn khi cache lạnh.
- Test receipt/operationId còn tồn tại trong thời hạn retry; nếu cache/receipt đã mất thì có phương án đối soát từ nguồn khác.
- Test Redis Streams consumer group/pending entries riêng nếu ứng dụng dùng Streams.
- Thử SET/GET, NX/XX, TTL, DEL và một write sau restart/failover theo độ bền đã cấu hình.
- Kiểm Redis Cluster hash slot nếu lệnh Lua/multi-key cần tính nguyên tử trong một slot.

### 15.2. Lệnh canary Redis

~~~text
SET drill:312:redis:probe "v1" NX PX 60000
GET drill:312:redis:probe
PTTL drill:312:redis:probe
SET drill:312:redis:probe "v2" XX PX 60000
GET drill:312:redis:probe
DEL drill:312:redis:probe
EXISTS drill:312:redis:probe
~~~

Kỳ vọng: key mới tạo, GET=v1, PTTL dương và trong khoảng chờ, update chỉ khi key tồn tại, GET=v2, sau DEL thì EXISTS=0. Lệnh trên là minh họa cho **môi trường cô lập**; TTL 60 giây chỉ dành cho canary, không phải chính sách cho receipt của lệnh tài chính.

### 15.3. Java với Lettuce

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

void probeRedis(RedisClient client, String drillId) {
    String key = "drill:" + drillId + ":redis-1";
    try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
        RedisCommands<String, String> cmd = connection.sync();
        cmd.set(key, "v1");
        try {
            if (!"v1".equals(cmd.get(key))) {
                throw new AssertionError("Redis GET after restore failed");
            }
            cmd.set(key, "v2");
            if (!"v2".equals(cmd.get(key))) {
                throw new AssertionError("Redis update readback failed");
            }
        } finally {
            cmd.del(key);
        }
    }
}
~~~

Ví dụ này xác nhận SET/GET/DEL và kết nối Java; **không** kiểm TTL, CAS, transaction, Lua atomicity hay độ bền sau failover. Các tính năng đó cần test bổ sung theo vai trò Redis trong service. Redis thực thi script nguyên tử về mặt xen kẽ nhưng script có lỗi giữa chừng **không rollback** các lệnh đã chạy trước đó; không dùng hai redis.call độc lập rồi tuyên bố receipt và effect có atomic rollback.

**Lưu ý restore TTL:** Key có thể hết hạn dựa theo thời gian lưu expiry. Khi restore một snapshot cũ, kết quả các key TTL cần được đánh giá theo thời gian hiện tại và hợp đồng ứng dụng; không đòi mọi key xuất hiện giống hệt khi backup được tạo.

## 16. Cassandra: khôi phục partition, schema, replica và consistency

Cassandra là wide-column distributed storage; quá trình restore phải xét keyspace/table schema, replication strategy, token ranges, SSTables, snapshot, commit log, topology và các tiến trình repair/streaming. Một node đọc được một partition mẫu **không chứng minh** mọi token range đã có dữ liệu đúng.

**Quy trình đánh giá:**

1. Kiểm cluster topology, datacenter, keyspace replication factor, schema/UDT/index và readiness theo phiên bản Cassandra.
2. Khôi phục snapshot/SSTable/log bằng công cụ đúng phiên bản, có đủ range/replica và sơ đồ token; kiểm tra streaming/repair status.
3. Kết nối **Cassandra Java Driver 4.x** với contact points và local datacenter phù hợp; test authentication và TLS.
4. Đọc dữ liệu vàng theo partition key, clustering key và pagination. Đọc bằng consistency level đại diện cho workload thật.
5. Test INSERT, UPDATE, DELETE, conditional update/LWT theo schema. Nếu có counters, phải test riêng vì retry increment sau timeout khác upsert giá trị cố định.
6. Bơm lỗi một replica/coordinator, đối chiếu read visibility theo consistency; nếu có repair/tombstones thì test dữ liệu không hồi sinh.
7. Đánh giá truy vấn theo partition không tạo full scan bất thường; theo dõi latency, timeout và compaction.

### 16.1. Schema canary cho môi trường thử

~~~sql
CREATE TABLE recovery_probe (
    probe_id text PRIMARY KEY,
    payload text,
    version bigint
);

INSERT INTO recovery_probe (probe_id, payload, version)
VALUES ('drill:312:cassandra:1', 'v1', 1)
IF NOT EXISTS;

UPDATE recovery_probe
SET payload = 'v2', version = 2
WHERE probe_id = 'drill:312:cassandra:1'
IF version = 1;

SELECT payload, version
FROM recovery_probe
WHERE probe_id = 'drill:312:cassandra:1';
~~~

Đây là ví dụ schema/câu lệnh khi đã chọn đúng keyspace; DDL chỉ dùng tại môi trường khôi phục cách ly. **IF NOT EXISTS** và **IF version** dùng cơ chế LWT; cần cấu hình serial consistency/regular consistency phù hợp. Test phải đọc trường [applied] của LWT, thử lại với expectedVersion=1 sau khi đã tăng version lên 2 để xác minh stale update bị từ chối.

### 16.2. Java Driver 4.x với prepared statement

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;

void probeCassandra(CqlSession session, String drillId) {
    String key = "drill:" + drillId + ":cass-1";
    var insert = session.prepare(
        "INSERT INTO recovery_probe (probe_id, payload, version) "
      + "VALUES (?, ?, ?) IF NOT EXISTS");
    var select = session.prepare(
        "SELECT payload, version FROM recovery_probe WHERE probe_id = ?");
    var update = session.prepare(
        "UPDATE recovery_probe SET payload = ?, version = ? "
      + "WHERE probe_id = ? IF version = ?");
    var delete = session.prepare(
        "DELETE FROM recovery_probe WHERE probe_id = ?");

    Row created = session.execute(insert.bind(key, "v1", 1L)).one();
    if (created == null || !created.getBoolean("[applied]")) {
        throw new AssertionError("Cassandra insert not applied");
    }
    try {
        Row before = session.execute(select.bind(key)).one();
        if (before == null || !"v1".equals(before.getString("payload"))) {
            throw new AssertionError("Cassandra baseline read failed");
        }
        Row result = session.execute(
                update.bind("v2", 2L, key, 1L)).one();
        if (result == null || !result.getBoolean("[applied]")) {
            throw new AssertionError("Cassandra CAS not applied");
        }
        Row after = session.execute(select.bind(key)).one();
        if (after == null || after.getLong("version") != 2L) {
            throw new AssertionError("Cassandra readback mismatch");
        }
    } finally {
        session.execute(delete.bind(key));
    }
}
~~~

Đoạn code giả định bảng đã tồn tại và consistency được cấu hình tại session/statement. Với CQL counter, không dùng test update integer thông thường để suy ra retry counter là an toàn. Khi restore nhiều replica, một lần đọc từ replica có CL quá yếu có thể không đủ chứng minh commit/rollback; dùng oracle và CL phù hợp từng loại dữ liệu.

## 17. Neo4j: graph integrity, constraint và transaction

Neo4j lưu nodes, relationships, properties, indexes và constraints. Phục hồi được nodes nhưng thiếu relationship hoặc constraint có thể khiến API đọc cơ bản hoạt động trong khi graph nghiệp vụ sai.

**Bài kiểm tra Neo4j:**

1. Neo4j database online, backup/restore tương thích edition/version; cluster routing/bookmark đúng.
2. Đọc node vàng theo business ID, kiểm property và label.
3. Truy vấn relation theo pattern nghiệp vụ, kiểm chiều quan hệ, số lượng và version; thực hiện bounded traversal.
4. Kiểm index và uniqueness constraint, trạng thái online; thử duplicate canary trên constraint có sẵn.
5. Test transaction tạo node/relationship, cập nhật property và rollback khi xảy ra lỗi.
6. Kiểm ứng dụng Java Neo4j Driver đọc sau ghi qua session/bookmark đúng nếu dựa vào causal consistency.
7. Đo query latency và plan: một restored graph có thể cần rebuild index để tránh full scan.

### 17.1. Java Neo4j Driver minh họa

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

void probeNeo4j(Driver driver, String database, String drillId) {
    String key = "drill:" + drillId + ":neo4j-1";
    try (var session = driver.session(
            SessionConfig.builder().withDatabase(database).build())) {
        session.executeWrite(tx -> {
            tx.run("CREATE (p:RecoveryProbe {id:$id, v:1})",
                    Map.of("id", key)).consume();
            return null;
        });
        try {
            long version = session.executeRead(tx ->
                tx.run("MATCH (p:RecoveryProbe {id:$id}) "
                      + "RETURN p.v AS v", Map.of("id", key))
                  .single().get("v").asLong());
            if (version != 1L) {
                throw new AssertionError("Neo4j readback mismatch");
            }
            session.executeWrite(tx -> {
                tx.run("MATCH (p:RecoveryProbe {id:$id, v:1}) "
                      + "SET p.v = 2", Map.of("id", key)).consume();
                return null;
            });
        } finally {
            session.executeWrite(tx -> {
                tx.run("MATCH (p:RecoveryProbe {id:$id}) "
                      + "DETACH DELETE p", Map.of("id", key)).consume();
                return null;
            });
        }
    }
}
~~~

Ví dụ chưa chứng minh uniqueness vì tạo một node chưa gây conflict. Muốn test constraint, cần có unique constraint trên RecoveryProbe.id trong môi trường thử và thử tạo trùng id. Cần test relationship riêng vì mẫu này chỉ tạo node. Tránh gọi email/payment hay publish event trong callback executeWrite vì callback có thể được driver retry đối với một số lỗi tạm thời.

## 18. Đối soát đa hệ: một global snapshot không tự xuất hiện

Giả sử dữ liệu chính ở MongoDB, Redis giữ cache, Cassandra giữ danh sách đơn theo khách hàng, Neo4j giữ graph order/customer và outbox event dùng để cập nhật các mô hình đọc.

~~~text
MongoDB orders + transactional outbox, watermark W
                  |
            eventId + version
                  |
           +------+------+ 
           |      |      |
           v      v      v
         Redis Cassandra Neo4j
         cache  projection graph
~~~

Nếu từng store được restore tại thời điểm riêng W1/W2/W3/W4, kết quả **không mặc định tạo một trạng thái nhất quán toàn cục**. Cần chọn source of truth và một cơ chế đồng bộ:

1. Cô lập production writers/producers khỏi môi trường phục hồi để không nhận event mới vô tình.
2. Phục hồi MongoDB nguồn chính đến recovery point W, kiểm tra business invariants và outbox watermark.
3. Với Redis cache có thể xây lại, cân nhắc xóa/warmup lại theo nguồn chính. Với Redis state bền, cần reconciliation/receipt riêng.
4. Với Cassandra/Neo4j projection, thực hiện backfill từ snapshot nguồn chính, rồi replay outbox/CDC từ checkpoint có thể chứng minh.
5. Dedupe theo eventId, xử lý out-of-order theo aggregateVersion và tombstones; ngăn event cũ ghi đè phiên bản mới.
6. So sánh sample/exact totals và version trên các hệ, theo kỳ vọng riêng cho query model. COUNT bằng nhau không chứng minh dữ liệu từng order đúng.
7. Chỉ mở các API đọc phụ khi độ trễ hội tụ nằm trong SLA; nếu chưa, cho fallback có kiểm soát về nguồn chính.
8. Khi cho phép ghi mới, xác nhận producer/consumer/cutover cùng dùng cluster phục hồi và watermark thống nhất.

Ví dụ order-101 có version=7 ở MongoDB, 6 ở Cassandra, 8 ở Neo4j. Không thể chỉ chọn version cao nhất rồi ghi đè nguồn chính; version 8 có thể thuộc các sự kiện hậu recovery point không được replay đầy đủ, hoặc là dữ liệu không còn hợp lệ theo chính sách PITR. Cần đưa ra **quyết định nghiệp vụ** về giữ/khôi phục/đối soát thay đổi sau mốc W.

## 19. Idempotency và retry cũ sau khi khôi phục

Một nguy cơ đặc biệt của PITR là **receipt chống xử lý lặp bị lùi về trạng thái trước khi operation diễn ra**, trong khi client/queue vẫn giữ retry cũ.

~~~text
14:05  op-77 ghi effect + receipt, ACK client bị mất.
14:06  Client giữ UNKNOWN và retry theo lịch.
14:10  Sự cố database.
14:40  Restore từ bản snapshot tại 14:00.
14:41  Retry op-77 đến; receipt đã biến mất trong snapshot.
~~~

Nếu effect cũng mất thì việc replay có thể là một phần phục hồi. Nhưng nếu payment gateway, message broker, Redis, Cassandra hoặc Neo4j vẫn còn effect, retry có thể **thực hiện lại một hiệu ứng đã xảy ra**. Bài test phải kiểm tra external ledger, outbox/inbox receipts, operationId, requestHash, aggregateVersion và chính sách reconcile. Không giải quyết bằng cách phát UUID mới cho mỗi retry.

Các case cần có:

- Retry cùng idempotency key trước và sau restore; business effect vẫn tối đa một trong phạm vi cam kết.
- Cùng key khác payload phải bị từ chối hoặc đánh dấu chưa thể kết luận nếu receipt mất, không âm thầm áp dụng.
- Receipt TTL hết hạn trước khi queue replay hết; cơ chế tombstone/ledger bảo vệ retry muộn.
- Delete/tombstone cũ và snapshot mới: không làm sống lại dữ liệu đã bị xóa.
- Retry worker sau restore làm outbox phát lặp; consumer dedupe và version guard đúng.
- Phục hồi backup có idempotency receipt nhưng thiếu effect hoặc ngược lại: không trả success giả.
- Side effect ngoài database như thanh toán/email: dùng reconciliation từ hệ ngoài, không chỉ kết luận theo state của một NoSQL store.

Idempotency trong một database và exactly-once end-to-end là hai điều khác nhau. Diễn tập cần báo cáo cụ thể **bất biến nào đã được chứng minh**, trong phạm vi hệ thống và thời gian nào.

## 20. Lỗi đọc được nhưng không ghi được và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Chứng cứ cần tìm |
| --- | --- | --- |
| Ping pass, insert fail | Role chỉ đọc, recovery mode read-only, disk/quota đầy | Test create canary dưới credential ứng dụng |
| Point lookup pass, filter query fail | Index chưa rebuild, schema/codec lệch | Query plan, list indexes và sample query |
| Write ACK nhưng read không thấy | Replica lag, cache stale, CL/read concern sai | Đường đọc oracle và visibility deadline |
| Insert pass, CAS không cập nhật | Version sai, thiếu conditional primitive | Test update theo expected version |
| Duplicate key được nhận | Unique index/constraint thiếu | Schema + test insert lặp |
| Dữ liệu biến mất sau restart | Durability/configuration không đúng | Failover/restart canary |
| API ghi thành công, projection rỗng | Outbox/CDC/consumer chưa hồi phục | Watermark + replay evidence |
| Một partition đọc được, partition khác mất | Token range/schema/SSTable thiếu | Sampling phân tầng và partition oracle |
| Ghi chậm hoặc timeout diện rộng | Pool cạn, cache lạnh, compaction/reindex | Latency, pool, IOPS, resource metrics |
| Worker nhận event cũ và rollback state | Thiếu version fence/tombstone | Event order và aggregateVersion |

Chọn điểm chẩn đoán theo symptom, tránh chạy lệnh sửa dữ liệu bất kỳ ngay khi thấy một kết quả đọc chưa hội tụ.

## 21. Thử khôi phục dưới tải và khi node lại gặp lỗi

Một bài smoke test với 1 request không chứng minh hệ có khả năng phục vụ:

1. Smoke: một vài read baseline, canary write và query index.
2. Warmup có giám sát: cache, connection pool, index build, JVM/JIT và compaction.
3. Tải có kiểm soát: tăng dần QPS/concurrency và phân bố query tương đương production.
4. Thử cache miss storm: Redis cache lạnh gây QPS lớn lên MongoDB/Cassandra/Neo4j.
5. Thử timeout/retry: backend chậm mà service có backoff, jitter, circuit breaker phù hợp.
6. Thử replica/primary failover sau khi một canary đã được ACK; kiểm durability và routing.
7. Duy trì steady-state để phát hiện resource leak, timeout tăng dần và backlog.

Các metric cần quan sát: API success/error/timeout, p50/p95/p99 read/write, active connections/pool wait, replica lag, index build progress, Cassandra compaction/tombstones/repair, Redis cache hit/miss/eviction, Neo4j query latency, projection watermark lag, pending reconciliation, CPU/memory/disk/IOPS.

Nếu môi trường phục hồi nhỏ hơn production, không tuyên bố benchmark đạt SLO production tuyệt đối. Ghi khác biệt phần cứng/dung lượng để người review hiểu giới hạn kết quả.

## 22. Bơm lỗi đúng giai đoạn trong drill

| Điểm lỗi | Mô phỏng | Điều cần chứng minh |
| --- | --- | --- |
| Trước restore | Thiếu incremental artifact hoặc khóa giải mã | Quá trình fail rõ, không phục hồi thiếu dữ liệu mà báo PASS |
| Đang restore | Network reset, disk full, host restart | Runbook resume/retry có giới hạn và không ghi nhầm nguồn |
| Sau DB ready | App thiếu quyền ghi hoặc schema migration sai | Preflight/access/readwrite test chặn cutover |
| Sau write, trước ACK | Server commit nhưng phản hồi client bị mất | Client UNKNOWN; receipt/effect oracle đúng; retry an toàn |
| Sau ACK | Restart node hoặc failover | Dữ liệu mới tồn tại theo durability contract |
| Đang warmup | Index build/compaction + traffic | Tải không vượt budget hoặc degraded mode đúng |
| Đang replay | Consumer restart, duplicate event, out-of-order | Projection hội tụ, không nhân đôi effect |
| Đang cutover | DNS cache hoặc pool giữ kết nối cũ | Toàn bộ client chọn đúng recovered cluster |
| Sau cleanup | Retry cũ chạy lại canary | Không tạo dữ liệu ngoài chính sách |

Lưu ý **after-commit lost ACK**: proxy cắt mạng ngẫu nhiên không chắc chắn cắt đúng sau commit. Để đánh giá PASS, cần marker/receipt từ backend hoặc faultpoint đủ chính xác xác nhận server đã áp dụng effect trước khi client thấy timeout. Nếu chưa đủ bằng chứng, ghi kết quả **INCONCLUSIVE**.

## 23. Bảo mật backup, secret và dữ liệu đã bị xóa

Backup thường chứa dữ liệu thật với độ nhạy cao. Khi khôi phục sang môi trường thử, cần:

- Mã hóa dữ liệu lưu trữ/truyền tải; quản lý KMS key/credential theo vai trò.
- Giữ quyền truy cập read/write tối thiểu; test âm tính role chỉ đọc không thể ghi.
- Kiểm account, API key, token, ACL đã bị thu hồi **sau mốc backup** không bị khôi phục vào trạng thái có quyền hiệu lực.
- Không mở môi trường phục hồi ra public, không phát webhook/email/thanh toán thật.
- Masking/pseudonymization dữ liệu cá nhân nếu dùng dữ liệu thật; giới hạn thời gian lưu môi trường và artifact.
- Kiểm chính sách xóa dữ liệu: record đã bị xóa vì yêu cầu tuân thủ sau mốc backup không được “sống lại” khi cutover.
- Lưu runbook/manifest/log bằng nguồn có audit và checksum; không log secret hay raw PII.
- Chỉ chứa operationId/traceId trong log khi phù hợp; tránh thêm user ID/order ID/Redis key tùy ý thành label metrics có cardinality lớn.

**Khôi phục kỹ thuật thành công không miễn trừ yêu cầu bảo mật và quyền riêng tư**. Tiêu chí nghiệm thu phải có bước so trạng thái quyền hiện tại với state cũ của snapshot.

## 24. Theo dõi RPO và RTO bằng chứng cứ có thể kiểm toán

Cần tính RPO/RTO từ các sự kiện có log và được định nghĩa rõ:

~~~text
incident_start_at       = thời điểm bắt đầu đếm theo hợp đồng
recovery_point_at       = mốc dữ liệu có bằng chứng phục hồi
last_required_write_at  = mốc dữ liệu kỳ vọng không được mất
service_usable_at       = khi các bước nghiệm thu read + write + business pass

observed_rto = service_usable_at - incident_start_at
observed_rpo = last_required_write_at - recovery_point_at
~~~

Trong kịch bản ghi nhận incident tại thời điểm phát hiện, incident_start_at là lúc incident được phát hiện. Hợp đồng có thể định nghĩa tính từ khi bắt đầu mất dịch vụ hoặc lúc tuyên bố disaster; phải ghi và dùng **một cách thống nhất**. Recovery point có thể biểu diễn theo transaction/log position thay vì timestamp; khi đó cần xác định ánh xạ về khoảng mất dữ liệu thực tế hoặc báo cáo theo log/event watermark.

Một bảng timeline dễ kiểm toán:

| Mốc | Dấu thời gian ví dụ | Bằng chứng |
| --- | --- | --- |
| Incident declared | 14:20:00 UTC | Ticket/monitor event |
| Recovery target selected | 14:22:00 UTC | Snapshot ID và log position |
| Resource provisioned | 14:29:00 UTC | Infrastructure events |
| Database restore complete | 14:43:00 UTC | Restore logs/checkpoint |
| Index/schema/replica ready | 14:50:00 UTC | Driver query + admin status |
| Baseline integrity pass | 14:55:00 UTC | Oracle comparisons |
| Application read/write pass | 15:02:00 UTC | JUnit/API probe report |
| Business workflow pass | 15:05:00 UTC | End-to-end evidence |

RTO theo hợp đồng “đến khi business workflow pass” bằng 45 phút. Nếu chỉ lấy dấu thời gian “database restore complete”, sẽ báo sai thành 23 phút và che mất 22 phút vận hành chưa thể phục vụ.

Trường hợp không đạt RPO phải chỉ rõ **bản ghi/event nào mất**, không chỉ so timestamp: order mới nhất, receipt, payment, outbox, tombstone và nội dung liên quan. Nếu không thể chứng minh watermark đủ mạnh, ghi UNKNOWN/INCONCLUSIVE về RPO và yêu cầu bổ sung chứng cứ.

## 25. Quy trình chuyển dịch vụ sang cụm đã khôi phục

Restore và test ở môi trường cách ly là điều kiện cần. Khi biến môi trường phục hồi thành nơi phục vụ traffic thật, cần kiểm chứng thêm **cutover**:

1. Chốt recovery point, các thay đổi hợp lệ cần replay và dữ liệu không được phép sống lại.
2. Thiết lập cơ chế **fencing** ngăn cluster cũ và cluster khôi phục đồng thời nhận ghi. Chỉ thay DNS mà không khóa writer cũ có thể gây split-brain.
3. Đưa driver Java sang endpoint/credentials mới có kiểm tra TLS, DNS cache, topology refresh, pool lifecycle và local datacenter/routing.
4. Mở canary traffic hoặc một nhóm nhỏ truy vấn theo kế hoạch, theo dõi read/write, latency, error và event outbox.
5. Kiểm tra tất cả writers/consumers: API, scheduled jobs, batch, background queues, retry workers, CDC, billing, exports; một worker cũ có thể vẫn ghi vào cluster cũ.
6. Xác minh không có hai nguồn authority cùng xử lý operationId, nhất là command và idempotency receipts đã bị khôi phục lùi.
7. Nâng traffic theo ngưỡng và thời gian quan sát đã duyệt; ghi chính xác thời điểm phục vụ đáp ứng tiêu chí RTO.
8. Giữ khả năng quan sát/đối soát, có kế hoạch rollback hoặc forward recovery; nếu hai cluster đã nhận những lệnh ghi khác nhau, rollback đơn giản có thể không an toàn.

**Không coi chuyển DNS thành công là tương đương phục hồi.** Khi đọc/ghi vẫn lỗi vì connection pool cũ, certificate, ACL hoặc projection lệch, hệ chưa đạt trạng thái usable. Trong diễn tập khép kín, có thể mô phỏng cutover bằng DNS và service test riêng, không mở traffic production.

### 25.1. Các gate trước và sau cutover

| Gate | Điều kiện PASS |
| --- | --- |
| G0 — dữ liệu nguồn phục hồi | Manifest, watermark và các business invariants đạt |
| G1 — Java access | Driver tới cluster mới với auth/TLS và read/write được |
| G2 — consistency | Query đọc và CAS/transaction theo contract đạt |
| G3 — downstream | Redis/cache, Cassandra, Neo4j đã hội tụ hoặc fallback được kiểm chứng |
| G4 — no split-brain | Không còn writer trái phép ở cluster cũ |
| G5 — traffic | SLO latency/error trong ngân sách ở tải giả lập hoặc canary được chấp thuận |
| G6 — operations | Alert, backup, logging, security và failover sau cutover còn hoạt động |

Nếu gate không đạt, báo FAIL/DEGRADED và thực hiện quyết định vận hành theo runbook; không tự đánh dấu toàn bộ diễn tập PASS chỉ vì đã khôi phục được một phần.

## 26. Hình thức báo cáo sau mỗi lần diễn tập

Báo cáo cần đủ để người khác đọc, lặp lại và phản biện kết quả mà không phải tin vào lời mô tả miệng. Một mẫu ngắn:

~~~yaml
drillId: drill-312-2026-11-29
scenario: lost-primary-region
backupSnapshot: snap-1842
recoveryPoint: order-event-582600
environment: isolated-recovery-region-b
observedRpoSeconds: 330
observedRtoSeconds: 2700
objectives:
  rpoSecondsMax: 300
  rtoSecondsMax: 3600
results:
  backupIntegrity: PASS
  baselineRecords: PASS
  javaConnections: PASS
  mongoReadWrite: PASS
  redisReadWrite: PASS
  cassandraReadWrite: PASS
  neo4jReadWrite: PASS
  crossStoreConsistency: PASS
  failoverDurability: NOT_TESTED
  rpoObjective: FAIL
  rtoObjective: PASS
decision: FAIL
reasons:
  - RPO exceeded by 30 seconds
  - Failover durability was outside this drill scope
artifacts:
  - restore-log-reference
  - test-report-reference
  - oracle-diff-reference
  - metrics-dashboard-snapshot-reference
~~~

Nếu RPO không đạt, **decision phải FAIL** dù mọi bài canary đọc/ghi đều thành công. Giá trị NOT_TESTED cần phân biệt với PASS. Nếu dữ liệu mới sau sự cố chỉ được tìm thấy ở queue hoặc log nhưng chưa replay vào database, quyết định phục hồi phải căn cứ hợp đồng nghiệp vụ có yêu cầu dữ liệu đó hay không.

Mỗi test case nên ghi:

- Precondition: backup, namespace, version/topology/consistency.
- Action: command/API, thời điểm, fault injection và tham số không nhạy cảm.
- Expected: invariant và deadline.
- Actual: snapshot/result có timestamps, query/event ID, metric.
- Outcome: PASS / FAIL / INCONCLUSIVE / NOT_TESTED.
- Reviewer: người xác nhận và công việc khắc phục nếu FAIL.

Một dashboard chỉ có màu xanh không thay được file log và bằng chứng read/write cụ thể. Ngược lại, một test pass không khẳng định toàn hệ đủ khả năng chịu tải nếu chưa chạy load test.

## 27. Tình huống thực hành: phục hồi dịch vụ Order API

**Kiến trúc giả định:**

- MongoDB: lưu orders, inventory và transactional outbox.
- Redis: cache order summary và một số idempotency receipts của thao tác cache.
- Cassandra: projection đơn hàng theo customer để đọc phân trang.
- Neo4j: graph quan hệ customer–order–product phục vụ gợi ý/traversal.
- Java Order API: sử dụng driver tương ứng và công bố một endpoint GET /orders/{id}, POST /orders, PATCH /orders/{id}.

**Sự cố mô phỏng:** cluster MongoDB nguồn chính bị mất lúc 14:20, backup gần nhất có recoverable watermark 14:14:30. Redis/Cassandra/Neo4j vẫn giữ một phần dữ liệu mới hơn. Yêu cầu giả định: RPO tối đa 10 phút, RTO tối đa 60 phút, không có order trùng khi POST được retry sau timeout.

### 27.1. Chuẩn bị dữ liệu vàng

~~~text
order-101: customer-18, status=PAID, version=7, total=135000
order-139: customer-18, status=CANCELLED, version=4
inventory-A: quantity=32, version=63
customer-18 orders: [order-101, order-139, ...], expected=12
graph: customer-18 -PLACED-> order-101
outbox watermark: order-event-582600
~~~

Với mỗi record, lưu hash canonical và provenance từ snapshot hợp lệ. Thêm một record **đã xóa** trước recovery point để phát hiện hồi sinh dữ liệu; một record tạo sau recovery point để xác nhận chính sách chấp nhận mất dữ liệu hoặc replay từ nguồn khác.

### 27.2. Các bước thực hành

1. Ghi mốc incident và recovery point, chụp checksum/manifest, dựng recovery environment.
2. Restore MongoDB đến W; kết nối bằng Java, đọc order-101/order-139 và inventory-A; kiểm schema/unique index, transaction và outbox.
3. Restore hoặc rebuild Redis cache từ MongoDB; xác nhận order cache có cùng version hoặc không còn phục vụ giá trị cũ sai.
4. Khôi phục Cassandra projection rồi replay event từ W; SELECT theo customer-18 bằng pagination, kiểm version và đúng 12 orders theo dữ liệu nguồn phù hợp.
5. Khôi phục Neo4j và replay graph events; kiểm relationship PLACED, uniqueness constraint và traversal có giới hạn.
6. Dùng RecoveryReadWriteVerifier với namespace canary riêng trên bốn adapter; không ghi lên order-101 hay inventory-A.
7. Gọi POST /orders với operationId cố định; gây mất phản hồi sau commit; retry cùng operationId và requestHash, xác minh chỉ một order/outbox event.
8. Test PATCH /orders theo expectedVersion; stale request không được sửa thành công.
9. Gây failover/restart theo topology diễn tập; kiểm canary đã được ACK vẫn tồn tại theo durability contract.
10. Thử đường đọc khi Redis lạnh và Cassandra/Neo4j đang replay; fallback/degraded mode phải đúng quy tắc.
11. Đo thời điểm API đọc/ghi và business workflow pass, tính RPO/RTO, lưu báo cáo.
12. Dọn môi trường và kiểm chứng không còn kết nối đến production hoặc dữ liệu nhạy cảm ngoài policy.

### 27.3. Kết quả kỳ vọng theo kịch bản

| Case | Hành vi cần thấy | Kết luận |
| --- | --- | --- |
| A — Backup hợp lệ | Restore kết thúc, watermark có chứng cứ | Chưa PASS cho đến khi đọc/ghi đạt |
| B — MongoDB thiếu unique index | Duplicate-key test không bảo vệ được hoặc schema check fail | FAIL, sửa restore/migration |
| C — Redis cache cũ | Cache không trả version sai quá SLA; fallback đúng | PASS nếu đáp ứng contract |
| D — Cassandra thiếu token range | Oracle một số partitions fail | FAIL, dù sample khác pass |
| E — Neo4j thiếu relationship | Traversal order–customer sai | FAIL |
| F — Java read/write canary | Create, readback, CAS, delete pass | Đạt functional gate của store |
| G — Lost ACK sau commit | Retry cùng idempotency key không tạo order thứ hai | PASS nếu có backend oracle |
| H — Projection chậm | Tạm degraded đúng SLA và hội tụ có deadline | PASS/FAIL tùy contract |
| I — Failover sau ACK | Dữ liệu mới còn theo durability contract | PASS nếu đã test |
| J — RTO vượt ngưỡng | Dù tất cả API cuối cùng pass | FAIL RTO |

Điểm khó nhất thường là **tách dữ liệu đã bị mất hợp lệ theo RPO khỏi dữ liệu bị mất do restore lỗi**. Điều này đòi hỏi checkpoint, event log và oracle nghiệp vụ được xác định trước khi xảy ra sự cố.

## 28. Các lỗi phổ biến khi thiết kế recovery drill

1. Chỉ kiểm lệnh restore exit code, không khởi động Java service.
2. Chỉ ping database mà không thực hiện thao tác ghi.
3. Chạy trên database rỗng do Testcontainers tự tạo, không nạp backup artifact.
4. Chạy bằng tài khoản admin, khiến lỗi quyền ứng dụng thật bị che.
5. Chỉ đọc bằng khóa chính, bỏ qua indexes, constraints, pagination và graph relationships.
6. Dùng record vừa tạo làm cả oracle cho dữ liệu cũ; không phát hiện dữ liệu backup bị thiếu.
7. Dùng một lần COUNT để kết luận mọi document, partition và relationship đầy đủ.
8. Đọc từ replica/CL không phù hợp rồi kết luận dữ liệu đã mất hoặc transaction rollback.
9. Bỏ qua TTL, tombstone, key eviction và yêu cầu xóa dữ liệu của người dùng.
10. Bỏ qua schema migration/version compatibility; endpoint đọc được nhưng cập nhật thất bại.
11. Đồng bộ lại Redis/Cassandra/Neo4j bằng blind overwrite, làm event cũ ghi đè state mới.
12. Retry command cũ sau PITR mà không đối soát side effect/receipt ở hệ ngoài.
13. Đo RTO đến lúc database process online, thay vì đến lúc API/business pass.
14. Không kiểm tra credential/TLS/KMS sau chuyển cluster.
15. Để recovery environment gửi email/payment/webhook hoặc queue message tới production.
16. Thiếu bài failover/restart sau write ACK nhưng vẫn tuyên bố độ bền đã được kiểm chứng.
17. Ghi canary tràn vào dữ liệu vàng hoặc cleanup không hoàn tất.
18. Báo cáo tất cả PASS dù một gate bị INCONCLUSIVE hoặc RPO vượt ngưỡng.
19. Không lưu log/manifest và thời gian từng bước, khiến lần sau không thể lặp lại.
20. Diễn tập không có owner cho hành động sửa lỗi, nên cùng một lỗi xuất hiện ở lần tiếp theo.

## 29. Câu hỏi tự kiểm tra

1. Vì sao database healthy và backup checksum hợp lệ chưa đủ kết luận phục hồi?
2. Điều gì quyết định mốc cuối của RTO trong một dịch vụ vừa có API đọc vừa có API ghi?
3. Hai lớp dữ liệu baseline và canary nên được tách như thế nào để tránh phá bằng chứng?
4. Một lệnh canary SET/GET trong Redis kiểm chứng điều gì và chưa kiểm chứng điều gì?
5. Vì sao Cassandra SELECT tại CL=ONE có thể không đủ cho workload dùng QUORUM hoặc LWT?
6. Sau restore Neo4j, vì sao phải kiểm constraints và relationships ngoài point lookup?
7. Nếu MongoDB restore tại W nhưng Cassandra/Neo4j có state tại W+1, nên chọn version lớn nhất hay đối soát theo policy?
8. Nếu Redis idempotency receipt không tồn tại sau PITR còn payment gateway đã thực hiện lệnh, rủi ro gì khi retry?
9. Khi test after-commit lost ACK, vì sao proxy timeout ngẫu nhiên không đủ bằng chứng?
10. RPO quan sát là 5 phút 30 giây với mục tiêu 5 phút; RTO đạt. Kết quả tổng nên ghi thế nào?
11. Làm sao chứng minh app Java có quyền ghi mà không làm bẩn dữ liệu nghiệp vụ đã phục hồi?
12. Trong kế hoạch cutover, làm gì để tránh cluster cũ và mới đồng thời nhận lệnh ghi?

**Định hướng đáp án:** (1) chưa chứng minh schema, content và read/write; (2) hợp đồng usable đã chốt trước, thường bao gồm business flow; (3) baseline read-only, canary namespace cô lập; (4) xác nhận lệnh tại node, chưa chứng minh durability/failover/TTL/idempotency; (5) replica có thể không phản ánh state cần kiểm tra; (6) graph integrity và unique behavior có thể sai; (7) đối soát source of truth và watermark; (8) duplicate business effect; (9) không biết commit đã xảy ra chưa; (10) FAIL do RPO; (11) write probe riêng rồi kiểm/cleanup; (12) fencing writers cũ và xác minh routing mọi client/worker.

## 30. Checklist nghiệm thu trước khi tuyên bố phục hồi thành công

- [ ] Kịch bản, vai trò, RPO/RTO, thời điểm bắt đầu/kết thúc đã được chốt.
- [ ] Snapshot, log chain, checksum, recovery watermark và schema metadata được kiểm tra.
- [ ] Môi trường diễn tập cách ly, endpoint/credential không trỏ nhầm production.
- [ ] Database/driver phiên bản và topology đủ đại diện cho mục tiêu diễn tập.
- [ ] Java app dùng TLS/auth và role ứng dụng thật để truy cập store phục hồi.
- [ ] Dữ liệu baseline đọc từ backup khớp manifest về giá trị, version và điều kiện xóa.
- [ ] Secondary indexes, unique constraints, schema validation và query patterns đạt.
- [ ] Canary create, readback, conditional update, stale update, delete/TTL đạt.
- [ ] Kiểm thử transaction và durability/failover nếu nằm trong phạm vi RTO/SLO.
- [ ] Bài kiểm thử retry/UNKNOWN không tạo effect trùng theo idempotency key.
- [ ] Redis cache/receipt và TTL có chính sách đúng, không hồi sinh trạng thái lỗi.
- [ ] Cassandra partitions/consistency/paging/tombstones đã được kiểm tra theo workload.
- [ ] Neo4j nodes/relationships/indexes/constraints và causal read đã được kiểm tra.
- [ ] Multi-store source/projections hội tụ hoặc có degraded fallback trong deadline.
- [ ] Nếu cutover, đã fence cluster cũ và xác minh mọi writers/consumers trỏ tới cluster mới.
- [ ] Bảo mật, KMS, quyền bị thu hồi, retention và dữ liệu đã xóa được đối soát.
- [ ] Có evidence thời gian thực cho từng gate, logs, metrics và test oracle.
- [ ] RPO/RTO quan sát đạt ngưỡng; FAIL/INCONCLUSIVE được giữ nguyên khi thiếu chứng cứ.
- [ ] Có danh sách bài học, owner, deadline khắc phục và lịch diễn tập kiểm tra lại.
- [ ] Canary, tài nguyên thử, secrets và backup copies không còn tồn tại ngoài retention policy.

## 31. Gợi ý mở rộng bài thực hành

Ở mức cơ bản, chạy một database và một adapter Java để thực hiện baseline read + canary write. Ở mức trung cấp, dựng replica set/cluster và bơm lỗi restart/failover sau commit. Ở mức nâng cao, khôi phục MongoDB làm source of truth cùng Redis/Cassandra/Neo4j làm read models, replay outbox với version guard, đo RPO/RTO và xuất báo cáo có kiểm toán.

Khi triển khai trong dự án thật, cần đối chiếu cú pháp/công cụ backup-restore với **đúng phiên bản** MongoDB, Redis, Cassandra, Neo4j và Java driver đang dùng. Không sao chép lệnh restore của một topology khác để áp vào production. Nên gắn runbook với bài test tự động và lịch diễn tập định kỳ để phát hiện drift của schema, credential và hạ tầng.

## 32. Kết luận

Một hệ NoSQL được khôi phục chỉ thực sự hữu dụng khi ứng dụng Java có thể **đọc đúng dữ liệu tại recovery point, thực hiện ghi mới với ràng buộc và độ bền phù hợp, tiếp tục những luồng nghiệp vụ chính và đối soát mọi mô hình dữ liệu liên quan**. Điều này cần hơn một lệnh restore hoặc health check: cần manifest, oracle, canary read/write, thử CAS/transaction, kiểm consistency/failover và bằng chứng RPO/RTO.

Diễn tập phục hồi tốt biến lời hứa “chúng ta có backup” thành một khả năng vận hành có thể kiểm toán. Chính kết quả thực tế của phép thử sau restore mới cho biết kế hoạch backup, cấu hình driver, cách chọn nhất quán, giao dịch, mở rộng và xử lý lỗi trong **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** đã đủ bảo vệ dữ liệu và người dùng hay chưa.


