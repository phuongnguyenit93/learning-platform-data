# Khôi phục dữ liệu cùng cấu hình, chỉ mục và thông tin cần thiết

> **Chương: Sao lưu và khôi phục.** Bài học hướng dẫn khôi phục một dịch vụ Java dùng NoSQL theo nghĩa **khôi phục khả năng phục vụ đúng**, bao gồm dữ liệu, cấu trúc, chỉ mục, cấu hình kết nối, danh tính/quyền và trạng thái đồng bộ. Nội dung đặt trong phạm vi module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, nơi ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j qua các mô hình document, key-value, wide-column và graph.

Một cơ sở dữ liệu có thể khởi động thành công sau khi nạp bản sao lưu nhưng ứng dụng vẫn trả kết quả sai, chậm, thiếu phân quyền hoặc không thể xử lý ghi mới. Ví dụ, nạp tài liệu MongoDB mà thiếu chỉ mục làm API liệt kê đơn hàng đột ngột quét toàn collection; phục hồi dữ liệu Cassandra nhưng thiếu `CREATE TYPE` hoặc replication strategy phù hợp khiến driver lỗi; nạp graph Neo4j mà thiếu constraint làm xuất hiện node trùng; hoặc khôi phục Redis RDB mà không lưu cấu hình TTL và ACL khiến phiên đăng nhập có hành vi khác trước.

Bài này xây dựng một **bộ hiện vật khôi phục (recovery package)** và quy trình phục hồi có kiểm chứng. Các lệnh minh họa phải được điều chỉnh theo **phiên bản sản phẩm, hình thức triển khai và khả năng của bản phân phối**; luôn diễn tập trên môi trường riêng trước khi áp dụng cho dữ liệu vận hành.

## 1. “Đã khôi phục” phải được định nghĩa bằng hợp đồng

Hãy xét ứng dụng Java quản lý đơn hàng:

- **MongoDB:** giữ trạng thái đơn hàng và tài liệu khách hàng; query theo `tenantId, customerId, createdAt`.
- **Redis:** lưu cache danh sách đơn, session và một số counter; có TTL.
- **Cassandra:** ghi sự kiện giao dịch theo khóa phân vùng; đọc bằng consistency level đã cấu hình.
- **Neo4j:** mô hình quan hệ khách hàng, đơn hàng và đối tác; truy vấn đường đi với Cypher.
- **Ứng dụng Java:** dùng driver, pool, URI/TLS, mapping DTO, khóa phân vùng, read/write concern, retry policy và các phiên bản schema.

Giả sử snapshot dữ liệu MongoDB đầy đủ nhưng dịch vụ mới khởi động với URI trỏ sang tenant khác. Bản sao lưu vẫn nguyên vẹn; **kết quả vận hành sai**. Hoặc toàn bộ dữ liệu đã phục hồi, nhưng projection Neo4j được tái tạo từ luồng sự kiện cũ và ghi đè lên phiên bản mới. Đây là lỗi đồng bộ sau khôi phục, không phải lỗi nạp file.

Một ca khôi phục chỉ được kết luận **PASS** khi đáp ứng đồng thời:

1. **Đúng điểm khôi phục:** bản ghi tương ứng với mốc thời gian/độ trễ dữ liệu đã cam kết; không suy diễn tính nhất quán nhiều kho từ một snapshot đơn lẻ.
2. **Đủ khả năng đọc và ghi:** driver Java kết nối đúng endpoint, xác thực, chạy truy vấn chính và có thể ghi/đọc lại trên vùng kiểm thử cho phép.
3. **Đúng mô hình dữ liệu:** schema, kiểu dữ liệu, keyspace/collection/label, chỉ mục, constraint, TTL, quyền và cấu hình cần thiết đã sẵn.
4. **Đúng điều kiện phi chức năng:** truy vấn quan trọng đạt SLO có thể đo; tính sẵn sàng, bảo mật, logging/monitoring và quy trình dự phòng hoạt động.
5. **Không làm sai dữ liệu sau restore:** consumer, cache, retry, batch job, outbox/CDC, event offset và thao tác của người dùng được nối lại an toàn.

### RPO, RTO và phạm vi nhất quán

| Chỉ tiêu | Ý nghĩa | Câu hỏi chốt trước khi restore |
|---|---|---|
| **RPO – Recovery Point Objective** | Mức mất dữ liệu tối đa có thể chấp nhận theo thời gian | Có thể mất những ghi được xác nhận trong 5 phút trước sự cố không? |
| **RTO – Recovery Time Objective** | Thời gian tối đa cho tới khi dịch vụ **phục vụ đúng** trở lại | Có tính thời gian nạp index, chạy replay, kiểm tra và chuyển traffic không? |
| **Recovery point thực tế** | Mốc dữ liệu mà bộ backup và log có thể phục hồi | Là snapshot T0 hay T0 cộng oplog/commitlog đến T1? |
| **Consistency boundary** | Những thành phần được chụp nhất quán với nhau | MongoDB replica set, Cassandra keyspace hay nhiều kho/các projection? |
| **Acceptance criteria** | Điều kiện nghiệp vụ và kỹ thuật để mở traffic | Số đơn, số dư, tenant isolation, truy vấn và quyền có đúng không? |

**Ví dụ tính toán:** nếu RPO được đặt là 5 phút và backup cuối cùng hợp lệ ở 10:00, sự cố lúc 10:04 thì cần kiểm tra điểm khôi phục thực tế có còn trong ngưỡng RPO; nếu sự cố lúc 10:12 và không có log bổ sung, backup 10:00 có thể vi phạm RPO. RTO không chỉ là thời gian công cụ backup chạy xong: schema/index rebuild, ứng dụng khởi động, kiểm tra, replay và cutover đều tiêu tốn thời gian.

Đối với nhiều kho NoSQL, RPO thường phải nêu theo **nguồn ghi có thẩm quyền** và từng luồng dữ liệu dẫn xuất. Cache có thể xây lại từ nguồn; graph projection có thể replay event; nhưng dữ liệu giao dịch gốc không thể coi là tái tạo được nếu không tồn tại nguồn độc lập.

## 2. Bộ hiện vật khôi phục gồm những gì?

Sao lưu tốt cần hai loại tài sản: **payload dữ liệu** và **tri thức để diễn giải/phục vụ dữ liệu**. Một file RDB, SSTable, archive hoặc dump là một phần của bộ hiện vật.

| Thành phần | Ví dụ phải bảo vệ/ghi nhận | Thiếu sẽ xảy ra gì? |
|---|---|---|
| Dữ liệu | Document, key/value, SSTable, node/relationship, blob ngoài DB nếu có | Thiếu đối tượng nghiệp vụ |
| Log phục hồi | MongoDB oplog/PITR, Cassandra commitlog archive, Redis AOF, event/outbox | Không phục hồi đến mốc cần thiết; nguy cơ mất ghi |
| Schema/định nghĩa | Collection validator, CQL DDL/UDT, Cypher schema, serializers | Driver lỗi hoặc diễn giải dữ liệu sai |
| Chỉ mục và constraint | Compound/TTL/unique index, SAI/secondary index, Neo4j index/constraint | Truy vấn chậm, dữ liệu trùng, TTL sai |
| Topology/replication | Replica set/shard mapping, Redis Cluster slots, Cassandra RF/DC, Neo4j topology | Kết nối sai, nhất quán hoặc độ sẵn sàng thay đổi |
| Cấu hình truy cập | Host, port, database/keyspace, TLS, driver protocol, timeout, pool, consistency | Ứng dụng không chạy hoặc đọc sai đường |
| Danh tính/quyền | Tài khoản DB, roles, ACL, chính sách tenant, service identity | Lỗi auth hoặc quyền quá rộng |
| Mật mã/vật liệu khóa | Tham chiếu KMS, khóa mã hóa, cert chain và quy trình cấp phát | Không giải mã được backup/dữ liệu hoặc mất kênh TLS |
| Dữ liệu điều khiển | Schema migration version, CDC resume token/offset, outbox sequence, consumer checkpoint | Replay thiếu, lặp hoặc đảo thứ tự |
| Ngoại vi | Đường dẫn file/object storage, plugin/extension, scheduler, cấu hình kết nối khác | Phục hồi bản ghi nhưng thiếu dữ liệu liên quan |
| Bằng chứng | Thời điểm, checksum, kích thước, tool/db version, phép kiểm chứng gần nhất | Không xác định được bản nào đáng tin cậy |

Các bí mật như mật khẩu DB, private key hoặc token truy cập **không nên đưa vào manifest plaintext**. Ghi tham chiếu tới secret manager/KMS và bảo đảm người khôi phục có quyền cấp phát đúng lúc. Backup thường chứa dữ liệu nhạy cảm: cần mã hóa, kiểm soát quyền đọc, retention và cách xóa an toàn theo chính sách.

### Ví dụ manifest của một lần backup

```yaml
backup_id: orders-recovery-2026-11-29-1000
created_at_utc: "2026-11-29T10:00:00Z"
recovery_target_utc: "2026-11-29T09:59:50Z"
environment: production
application_release: "orders-service:3.8.2"
schema_migration_version: "V142"
consistency_note: "MongoDB source backed up at T0; projections follow separate offsets"
stores:
  mongodb:
    engine_version: "recorded-by-automation"
    artifact: "mongo/orders.archive.gz"
    checksum_sha256: "<sha256-placeholder>"
    metadata: "mongo/indexes-and-options.json"
    recovery_logs: "mongo/oplog-range-manifest.json"
  redis:
    artifact: "redis/persistence-bundle"
    persistence_mode: "aof-and-or-rdb-as-configured"
    key_policy: "cache-rebuildable; sessions-follow-expiration-policy"
  cassandra:
    artifact: "cassandra/snapshot-manifest.json"
    schema: "cassandra/schema.cql"
    topology: "cassandra/topology.json"
  neo4j:
    artifact: "neo4j/database-backup-manifest.json"
    database: "ordersgraph"
    schema: "neo4j/schema.cypher"
cross_store:
  outbox_last_committed_sequence: 1823104
  projection_offsets: "streams/consumer-offsets.json"
security:
  encryption_key_ref: "kms://reference-not-secret"
checks:
  integrity_report: "validation/checksums.json"
  previous_restore_drill: "2026-11-15"
```

Đây là **ví dụ cấu trúc manifest do đội vận hành tự thiết kế**, không phải định dạng sao lưu được các engine cùng hiểu. File kiểm tra tồn tại thật, checksum được tính trên đúng artifact và tham chiếu log/offset phải được thu thập nhất quán trước khi sử dụng. Khi manifest ghi `recovery_target_utc`, phải chứng minh công cụ và nguồn log có thể đưa dữ liệu tới thời điểm ấy; không được chỉ sửa mốc thời gian trong YAML.

Một manifest thực tế nên có định danh phiên bản artifact, kích thước, SHA-256, nơi lưu, trạng thái kiểm chứng checksum, thời gian bắt đầu/kết thúc, version công cụ, khả năng tương thích đích, backup loại full/incremental, retention, encryption algorithm/key reference và người/chương trình tạo. Chữ ký manifest nếu dùng giúp phát hiện giả mạo, còn checksum đơn thuần chỉ kiểm tra thay đổi so với checksum tham chiếu đáng tin cậy.

## 3. Phụ thuộc giữa dữ liệu, schema, index và cấu hình

Không có một thứ tự phục hồi giống hệt cho mọi kho. Cassandra cần schema phù hợp trước khi nạp SSTable, trong khi dump/backup Neo4j hoặc MongoDB có thể đã chứa một phần schema/index; index có thể phải được dựng lại sau import. Luôn đối chiếu phương thức restore cụ thể.

```mermaid
flowchart TD
    A["Xác định backup set và recovery point"] --> B["Kiểm checksum, version, log liên quan"]
    B --> C["Dựng hạ tầng đích cô lập: DNS, TLS, secrets, topology"]
    C --> D["Chuẩn bị schema/cấu hình theo từng engine"]
    D --> E["Restore dữ liệu và log tới recovery point"]
    E --> F["Đối chiếu index, constraint, TTL, roles, metadata"]
    F --> G["Kiểm tra tính đúng và hiệu năng bằng Java driver"]
    G --> H["Đồng bộ outbox, CDC, projection, cache"]
    H --> I["Kiểm tra nghiệp vụ, phân quyền và độ trễ"]
    I --> J{"Đạt tiêu chí nghiệm thu?"}
    J -- "Chưa" --> K["Giữ cô lập, điều tra và chạy lại validation"]
    K --> F
    J -- "Đạt" --> L["Chuyển traffic có kiểm soát, giám sát"]
```

### 3.1. Chuẩn bị điểm đích

- **Cô lập khỏi production:** staging/restore environment không chia sẻ DNS ghi, consumer group, email webhook, scheduler hoặc quyền ghi của hệ thống chính; ngăn job của bản restore tác động ngược vào dữ liệu thật.
- **Phiên bản:** ghi phiên bản DB, công cụ dump/restore, driver Java, schema migration, extension và hệ điều hành. Chỉ chọn phiên bản phục hồi được vendor hỗ trợ; không tùy ý nạp file vật lý vào engine khác phiên bản.
- **Topology:** cấu hình cluster node, disk, port, replica factor, shard/partition, zone/DC, storage path phù hợp; kiểm tra dung lượng đủ cả dữ liệu, tệp tạm và index rebuild.
- **Khả năng truy cập:** cấu hình secret manager/KMS, TLS certificate, firewall/network, service account quyền tối thiểu. Tránh chép mật khẩu của production sang môi trường test.
- **Điểm khôi phục:** xác định chính xác snapshot, log liên tục và metadata đi kèm; kiểm checksum/trạng thái lưu trữ trước khi nạp.

Đừng tự động chạy migration ứng dụng ngay sau restore: một migration phiên bản mới có thể biến đổi dữ liệu trước khi hoàn tất đối soát. Có thể cần khôi phục đúng bản ứng dụng tương thích trước, xác minh, rồi nâng schema theo một kế hoạch riêng.

### 3.2. Định nghĩa “index đã phục hồi”

Index chỉ **có tên** chưa có nghĩa đã phục vụ truy vấn:

1. Định nghĩa đúng: field/thuộc tính, thứ tự ASC/DESC, unique, TTL, partial/sparse/collation, text/fulltext/vector, locale và version hỗ trợ.
2. Trạng thái sẵn sàng: xây dựng hoàn tất, không bị lỗi, không nằm trong trạng thái không thể sử dụng bởi kế hoạch truy vấn.
3. Hợp đồng truy vấn: `EXPLAIN`/`PROFILE` cho query quan trọng dùng access path hợp lý với dữ liệu đại diện.
4. Tác dụng phụ: unique constraint không bỏ qua bản ghi trùng; TTL đúng chính sách; index chiếm tài nguyên và ảnh hưởng tốc độ ghi.
5. Metadata/schema version được khớp với code Java, kể cả mapping giữa kiểu ID, timestamp, timezone và serializer.

Một hệ khôi phục dữ liệu đúng nhưng mất TTL index có thể giữ session quá hạn lâu hơn dự kiến; nếu ứng dụng dựa hoàn toàn vào xóa nền để xét hiệu lực, đây là lỗi nghiệp vụ. Kiểm tra hết hạn logic ở ứng dụng cần được duy trì độc lập khi engine hỗ trợ dọn nền bất đồng bộ.

## 4. Phương pháp phục hồi MongoDB

### 4.1. Thông tin tối thiểu cần mang theo

Với MongoDB, ghi nhận collection và dữ liệu BSON, tùy chọn collection/validator, index definitions, collations, views, chính sách TTL, user/role cần thiết, FCV/phiên bản, cấu hình replica set/sharding, read/write concern/read preference, TLS và thông tin key management nếu dùng mã hóa. Truy vấn Java cần đúng URI/database/collection, codec/POJO mapping và kiểu `ObjectId`/Date/Decimal128.

`mongodump` kết hợp `mongorestore` hữu ích cho **logical backup**, nhưng không tự thay thế toàn bộ backup cluster, file cấu hình, mọi thông tin auth/secret và quy trình khôi phục đồng nhất cho hệ sharded. Phạm vi backup được chọn quyết định những metadata nào được mang theo. Để có điểm nhất quán hoặc PITR, cần quy trình sao lưu và log đúng theo topology; đối với sharded deployment, một dump đơn giản không cam kết snapshot nhất quán toàn cluster.

### 4.2. Ví dụ logical dump và restore ở môi trường cô lập

```bash
# Ví dụ minh họa; URI được cấp qua cơ chế bí mật của môi trường.
mongodump \
  --uri="$SOURCE_MONGO_URI" \
  --db=ordersdb \
  --archive=ordersdb.archive.gz \
  --gzip

# Nạp bản dump vào cluster phục hồi tương thích và còn trống.
mongorestore \
  --uri="$RESTORE_MONGO_URI" \
  --archive=ordersdb.archive.gz \
  --gzip \
  --nsInclude="ordersdb.*"
```

Lệnh trên không cố gắng khôi phục oplog đến thời điểm bất kỳ và **không tự đảm bảo** các thao tác nhiều collection nhất quán khi có ghi song song. Nếu cần mốc nhất quán, dùng cơ chế backup phù hợp như backup snapshot có phối hợp và log/PITR trong điều kiện sản phẩm hỗ trợ. Không dùng `--drop` trên database đang chứa dữ liệu cần giữ; mọi thao tác overwrite phải có runbook và xác định đích chính xác.

Các công cụ MongoDB Database Tools thường lưu metadata index trong dump và có khả năng khôi phục index nếu backup/restore đủ phạm vi; song phải kiểm chứng thành công từng định nghĩa sau restore, nhất là index đặc thù phiên bản. Role/user của deployment, TLS, cấu hình mongod, khóa giải mã và sharding cần kiểm kê và phục hồi theo quy trình hạ tầng riêng.

### 4.3. Đối soát ngay sau restore

```javascript
// mongosh, trên cụm vừa khôi phục và dữ liệu kiểm thử.
db.getSiblingDB("ordersdb").orders.getIndexes();

db.getSiblingDB("ordersdb").orders
  .find({ tenantId: "T7", customerId: "C42", deleted: false })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
```

Kiểm tra đầy đủ các **index định danh nghiệp vụ** như unique `(tenantId, orderId)`, compound index phục vụ `tenantId/customerId/createdAt`, TTL index cho session, collation và collection validator. Đối chiếu số lượng theo tenant/trạng thái, tổng giá trị có ý nghĩa nghiệp vụ, vài bản ghi tại ranh giới thời gian backup và phiên bản schema. Đếm document toàn bộ đôi khi tốn tài nguyên; có thể dùng digest theo partition, reconciliation theo batch và sampling có thiết kế khi lượng dữ liệu lớn.

**Điểm khó:** nếu snapshot lấy ở T0 nhưng application event/outbox đang ở T1, một projection cũ có thể phát lại dữ liệu sai thứ tự. Xác định nguồn sự thật và mốc replay, không cho consumer ghi vào nguồn đã phục hồi trước khi kiểm soát offset.

## 5. Phương pháp phục hồi Redis

### 5.1. Redis dùng cho cache hay giữ dữ liệu có giá trị lâu dài?

Quy trình khác nhau hoàn toàn tùy Redis giữ:

- **Cache tái tạo được:** có thể xóa cache và làm ấm lại từ nguồn chính; cần khôi phục **cấu hình cache**, key namespace, TTL, eviction policy, serializers, topology và cơ chế invalidate. Không nhất thiết phục hồi từng key cũ.
- **Session, counter, queue hoặc state cần bảo toàn:** phải xác định RPO của loại dữ liệu đó, loại persistence (RDB, AOF hoặc cả hai), checkpoint, replay semantics và rủi ro mất/nhân đôi tác vụ.
- **Redis Cluster/Sentinel:** topology, slot assignment, failover và địa chỉ được ứng dụng Java sử dụng phải được khôi phục hoặc tái cấu hình đúng. RDB một node không mặc nhiên đại diện cho toàn cluster.

Lựa chọn không restore cache là quyết định dựa trên **khả năng tái tạo và tác động tải**. Nếu tất cả instance đồng thời miss, database gốc có thể bị stampede; cần warm-up có giới hạn, rate limiting và theo dõi. Với session/tác vụ, bỏ qua dữ liệu có thể làm mất trạng thái người dùng hoặc workflow.

### 5.2. Dữ liệu persistence và cấu hình bắt buộc

| Hạng mục | Cần xác nhận |
|---|---|
| RDB | Tệp snapshot đúng thời điểm và tương thích phiên bản; dữ liệu nằm trên node cần phục hồi |
| AOF | Các tệp AOF/manifest liên quan trong bản Redis hỗ trợ multipart AOF; tính liên tục của log và rewrite |
| TTL | Expire time có thể được lưu bằng mốc thời gian tuyệt đối; dữ liệu đã qua hạn khi restore có thể không còn |
| Redis config | `appendonly`, `save`, `dir`, `appenddirname`, `maxmemory`, `maxmemory-policy`, ACL, persistence fsync, database count |
| Cluster/Sentinel | Nodes, slots, failover và client discovery phù hợp |
| Java client | URI/TLS, auth, `StringCodec`/serializer, key prefix, timeout, topology refresh, pool và retry |
| Policy | Cache invalidation, TTL theo nghiệp vụ, cách làm ấm, quyền truy cập và logging |

Ví dụ quan sát trạng thái persistence trước khi chụp hiện vật:

```text
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET save
CONFIG GET maxmemory-policy
```

Một số lệnh/cấu hình có thể bị khóa hoặc ẩn trong dịch vụ Redis managed; khi đó dùng API/backup của nhà cung cấp. Lưu định nghĩa cấu hình đã được phê duyệt và tham chiếu tới secret manager, không xuất ACL/password thô vào log CI.

Redis có thể cung cấp snapshot RDB bằng công cụ client trong môi trường được cấp quyền:

```bash
# Minh họa lấy RDB để lưu trữ; kiểm tra tính nhất quán và topology riêng.
redis-cli -h "$REDIS_HOST" -p "$REDIS_PORT" --rdb redis-snapshot.rdb
```

**Không dùng ví dụ lệnh này như backup cluster hoàn chỉnh.** Khôi phục file RDB/AOF yêu cầu đặt đúng dữ liệu persistence và cấu hình tại vị trí Redis đọc khi khởi động, thường thực hiện khi node đích dừng và theo quy trình vận hành của phiên bản đó; một hệ có AOF được bật có thể ưu tiên dữ liệu AOF khi khởi động. Với Redis mới có multi-part AOF, cần giữ **toàn bộ tập tệp và manifest liên quan**, không chỉ một file tùy chọn. Managed Redis thường cần chức năng restore riêng và có thể hạn chế thao tác file.

### 5.3. Kiểm thử sau restore

- `GET`, `HGETALL`, các cấu trúc dữ liệu và kiểu key chính đọc đúng (nếu các key ấy được kỳ vọng tồn tại).
- `TTL`/`PTTL` phù hợp chính sách; key đến hạn khi restore có thể đã hết hạn và không còn, đây có thể là hành vi đúng.
- Java serializer đọc được dữ liệu cũ; khi đổi serializer hoặc schema phải có migration/backward compatibility.
- Cache key chứa tenant, version, filter cần thiết; dữ liệu test không truy cập chéo tenant.
- Nếu dùng stream/queue, consumer group, pending entries, checkpoint và idempotency phải được xác minh theo đúng cơ chế đã backup.
- `INFO persistence` và health sau restore không có lỗi lưu trữ; eviction/latency/pool nằm trong giới hạn chấp nhận.

Khôi phục một bộ cache **cũ hơn** database nguồn có thể làm giá trị đọc lỗi thời quay lại. Nếu cache được phép tái tạo, nên xét cách ly và làm trống namespace của cache cũ trước khi nối traffic, sau đó warm-up theo nguồn đã xác định. Nếu Redis giữ session/token, không được tự động “gia hạn” TTL tính từ thời điểm restore, vì điều đó có thể làm sống lại phiên đã hết hiệu lực.

## 6. Phương pháp phục hồi Cassandra

### 6.1. Snapshot SSTable chưa bao gồm mọi cấu trúc cần thiết

Cassandra lưu dữ liệu dạng SSTable; `nodetool snapshot` tạo snapshot các tệp dữ liệu được chọn trên node. Snapshot cần được lấy/thu thập trên **các node liên quan** theo chiến lược backup, không thể xem một node hoặc một partition bất kỳ là toàn bộ cluster. Quản lý snapshot phải đi kèm:

- CQL schema: `CREATE KEYSPACE`, replication strategy/factor theo datacenter, `CREATE TABLE`, primary key/clustering order, `CREATE TYPE`, các index và materialized view nếu dùng.
- Node/topology: danh sách node/DC/rack, partitioner, token ranges, snitch, seed và cấu hình bảo mật/cấp phát.
- Quy tắc version, compaction, compression, TTL, `gc_grace_seconds`, access pattern và consistency level đọc/ghi.
- Commitlog archive, incremental SSTable backups và manifest cho PITR nếu quy trình triển khai hỗ trợ; chỉ có snapshot T0 không thể tự suy ra đủ ghi đến T1.
- Service accounts, roles, TLS, Java driver keyspace, prepared statement, `local-datacenter`, retry/paging/timeouts.

Ví dụ thu thập schema và yêu cầu snapshot có nhãn:

```bash
# CQL schema phải được lưu riêng và kiểm chứng.
cqlsh -e "DESCRIBE KEYSPACE ordersks;"

# Chạy trên các node tương ứng với phạm vi backup đã chọn.
nodetool snapshot -t recovery-20261129 ordersks
```

Nếu cần phục hồi vào cluster mới, phải tạo **schema tương thích trước**, xác định cách đưa SSTable theo công cụ được hỗ trợ (chẳng hạn streaming SSTable bằng `sstableloader` trong trường hợp thích hợp), xây dựng lại/kiểm tra index, chạy repair theo thiết kế topology và kiểm soát compaction. **Không** đơn giản sao chép tệp SSTable sang một node tùy ý rồi kỳ vọng partition/keyspace tự định tuyến đúng.

### 6.2. Vấn đề dễ sai với TTL và tombstone

TTL Cassandra không có nghĩa bản ghi được giữ nguyên số giây kể từ lúc restore. Expiration gắn với metadata thời điểm ghi; một giá trị sống 24 giờ ở snapshot được lưu 30 giờ trước có thể **đã hết hạn** vào thời điểm restore. Nạp dữ liệu snapshot không nên tự cấp thêm TTL, nếu không hành vi nghiệp vụ sẽ sai.

Tombstone và các bản sao có lịch sử khác nhau cần được xử lý cẩn thận: phục hồi backup cũ và trộn với dữ liệu node còn sống có thể gây hồi sinh dữ liệu đã xóa hoặc xung đột timestamp. Cần quyết định rõ đây là khôi phục **toàn cluster về một recovery point** hay phục hồi **một node thay thế** trong cluster hiện có; hai kịch bản không dùng chung quy trình.

### 6.3. Kiểm tra từ CQL tới Java

```sql
SELECT order_id, status, writetime(status), ttl(status)
FROM orders_by_customer
WHERE tenant_id = 'T7' AND customer_id = 'C42'
LIMIT 20;
```

Truy vấn chỉ hợp lệ nếu `tenant_id` và `customer_id` thỏa **toàn bộ partition key** của bảng đã triển khai; ví dụ minh họa phải điều chỉnh theo schema. `WRITETIME` và `TTL` có hạn chế trên các loại dữ liệu/cột nhất định, nên dùng cho cột phù hợp và diễn giải kết quả khi cột đã hết hạn.

Kiểm thử gồm truy vấn đọc theo partition key thật, so số hàng và trường trọng yếu tại mốc snapshot, kiểm tra `LOCAL_QUORUM`/`LOCAL_ONE` đúng cấu hình ứng dụng, test vài partition lớn và partition đã xóa/TTL. Xác nhận schema agreement, trạng thái ring/node, tốc độ ghi thử, error/timeout và hiệu năng khi compaction đang diễn ra. Một query chạy được với CL nhẹ hơn chưa chứng minh yêu cầu consistency của production đã được giữ.

## 7. Phương pháp phục hồi Neo4j

Graph có thể chứa đầy đủ node và relationship nhưng ứng dụng vẫn sai nếu mất uniqueness constraint, index tìm node, cấu hình routing, quyền hoặc extension phục vụ thủ tục. Neo4j cần giữ:

- Backup/dump database đúng tên/phiên bản/edition và điểm khôi phục.
- Node, relationship, labels, property, schema index (bao gồm full-text/vector nếu có và phiên bản hỗ trợ), constraints.
- Database name, topology, cấu hình transaction log/backup, plugin/APOC nếu query dựa trên chức năng của plugin.
- Users, roles, privileges và thông tin xác thực trong **system database** hoặc cơ chế quản lý danh tính ngoài, phục hồi theo khả năng của bản phân phối.
- Java driver URI `neo4j://` hoặc cấu hình routing thích hợp, database, access mode, TLS, bookmarks/causal consistency theo luồng ghi/đọc.

Các dạng lệnh `neo4j-admin database dump/load` và `backup/restore` khác nhau theo major version/edition và có tiền điều kiện online/offline. Trước khi thực hiện, đọc `neo4j-admin database ... --help` của chính phiên bản triển khai, kiểm tra hỗ trợ cloud/managed và chọn runbook tương ứng. Không nạp trực tiếp archive vào database production đang được ứng dụng ghi.

Ví dụ lệnh **tham khảo cho dòng Neo4j 5.x, trong môi trường riêng**:

```bash
# Một số mode yêu cầu database nguồn ở trạng thái offline.
neo4j-admin database dump ordersgraph --to-path=/backups/neo4j

# Dùng khi khôi phục vào database đích theo điều kiện được công cụ hỗ trợ.
neo4j-admin database load ordersgraph --from-path=/backups/neo4j
```

Cần kiểm tra backup scope và xác thực rằng database `system`/roles/privileges được xử lý theo một kế hoạch riêng. Nếu index không được mang theo hoặc không usable sau nạp, tạo lại đúng định nghĩa rồi chờ hoàn tất population trước khi chạy nghiệm thu.

Truy vấn kiểm tra cấu trúc:

```cypher
SHOW INDEXES;
SHOW CONSTRAINTS;

MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PLACED]->(o:Order)
RETURN o.id, o.status
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

`SHOW INDEXES`/`SHOW CONSTRAINTS` phải chạy với quyền tương ứng. Đồng thời chạy `EXPLAIN`/`PROFILE` chỉ cho truy vấn đọc ở môi trường an toàn để so đường truy cập, DB hits và độ mở rộng quan hệ. Nếu graph tái tạo từ event, bảo vệ version và thứ tự apply; một đồ thị có đủ số node nhưng quan hệ sai chiều/sai tenant vẫn là phục hồi thất bại.

## 8. Phục hồi nhiều kho: một điểm dữ liệu và nhiều trạng thái dẫn xuất

Một dịch vụ thường trải dữ liệu qua nhiều kho nhưng **không có giao dịch ACID toàn cục** giữa MongoDB, Redis, Cassandra, Neo4j và event broker. Chụp snapshot riêng ở các thời điểm khác nhau có thể tạo trạng thái không nhất quán.

Giả sử sự kiện `OrderConfirmed(version=8)` đã ghi vào MongoDB và outbox ở T0, Redis cache mới ở version 7, Cassandra lịch sử sự kiện chưa ghi version 8, Neo4j projection đang ở version 6. Sau restore, nếu bật tất cả consumer ngay, một event cũ version 7 đến muộn có thể ghi đè version 8.

```mermaid
sequenceDiagram
    participant W as Java writer
    participant M as MongoDB / source
    participant E as Outbox / event stream
    participant R as Redis cache
    participant C as Cassandra events
    participant N as Neo4j projection
    W->>M: Commit Order v8 + outbox
    M-->>W: ACK
    M->>E: Publish event v8
    E-->>R: Invalidate/rebuild cache
    E-->>C: Apply event (idempotent)
    E-->>N: Apply graph update (version aware)
    Note over M,N: Snapshot các kho có thể khác mốc thời gian
```

### Hai chiến lược phục hồi

**A. Phục hồi nhất quán nhiều thành phần bằng phối hợp điểm cắt**

Khi kiến trúc cho phép, tạm dừng hoặc kiểm soát ghi/consumer để xác lập một điểm cắt logic; đảm bảo event/outbox đã được xử lý hoặc đánh dấu checkpoint, thu nhận backup từng kho và offsets tương ứng. Dùng runbook xác định mốc restore và thao tác resume. Đây là quy trình phối hợp ở mức hệ thống; **mỗi snapshot riêng lẻ không chứng minh** nhất quán toàn hệ.

**B. Phục hồi nguồn dữ liệu chuẩn rồi xây lại phần dẫn xuất**

Nếu MongoDB là nguồn sự thật của đơn hàng, khôi phục MongoDB đến mốc hợp lệ, tái tạo Redis cache và rebuild/replay Cassandra/Neo4j projection theo event stream hoặc backfill từ nguồn với quy tắc idempotency, version và snapshot boundary. Đây thường là lựa chọn phù hợp khi phần dẫn xuất không cần bảo lưu lịch sử không tái tạo được, nhưng **không áp dụng** nếu Cassandra hoặc Neo4j chứa dữ liệu độc lập duy nhất.

Một quyết định thiết kế phải được ghi rõ cho từng bảng/collection/cache:

| Dữ liệu | Nguồn sự thật? | Có thể rebuild? | Hành động sau restore |
|---|---|---|---|
| MongoDB `orders` | Ví dụ: có | Không nếu mất ghi chưa được sao lưu | Restore + PITR nếu có |
| Redis `orders:list` | Không, nếu là cache | Có | Xóa namespace cũ, warm-up kiểm soát |
| Redis session | Tùy thiết kế | Thường không hoàn toàn | Restore/force re-auth theo policy |
| Cassandra `payment_events` | Có thể có | Chỉ nếu có log nguồn bền vững khác | Phục hồi và đối soát đầy đủ |
| Neo4j `Customer-PLACED-Order` | Ví dụ: projection | Có nếu nguồn đầy đủ | Rebuild/replay và so version |

**Bảo vệ ranh giới replay:** checkpoint và offset trong manifest phải khớp dữ liệu đã khôi phục; không được lấy offset mới hơn snapshot rồi bỏ qua các event còn thiếu. Khi replay lại event cũ, consumer phải idempotent và không ghi lùi phiên bản. Với event có xóa, cần tombstone/versioning để ngăn bản ghi bị hồi sinh.

### TTL khi restore vào thời điểm muộn hơn

Nếu cache/phiên TTL 30 phút được backup lúc 09:00 và khôi phục lúc 12:00, việc nó đã hết hạn thường là **đúng**. Không tăng TTL để biến tất cả session về 30 phút mới trừ khi hợp đồng sản phẩm cho phép và đã xem xét tác động bảo mật. Tương tự, MongoDB TTL monitor có thể xóa tài liệu đã quá hạn sau restore; Cassandra có thể không trả giá trị hết hạn dù SSTable tồn tại.

Trong một buổi diễn tập khôi phục, phép đo “số bản ghi phải giống hệt snapshot” cần loại trừ có chủ đích các đối tượng hết hạn hoặc đã được xử lý theo quy tắc TTL. Nếu không, báo cáo sẽ nhầm sự thay đổi được mong đợi thành mất dữ liệu.

## 9. Cấu hình ứng dụng Java cũng là một phần của bài toán

Driver chỉ chứng minh kết nối được tới một host; ứng dụng phải **đọc và ghi đúng dữ liệu** với chính sách nhất quán đã phê duyệt.

| Thành phần Java | Cần phục hồi/đối chiếu | Rủi ro thường gặp |
|---|---|---|
| MongoDB Java Driver/Spring Data | URI, DB, authSource, codec, collection, read/write concern, read preference, session, timeout | Ghi vào DB sai; đọc secondary trễ; mapping kiểu sai |
| Lettuce/Jedis | Endpoint/cluster, SSL, ACL, DB index (nếu dùng), serializer, key prefix, topology refresh | Cache namespace sai; giải mã dữ liệu thất bại |
| Cassandra Java Driver | Contact points, local datacenter, keyspace, CL, profile, paging, request timeout, routing | Ghi/đọc sai DC, CL và partition |
| Neo4j Java Driver | URI/routing, database, credentials, bookmarks/causal consistency, access mode, fetch size, transaction timeout | Query nhầm database/replica hoặc thấy state cũ |
| Toàn dịch vụ | Environment variables, app release, migration flags, KMS key references, feature flags, job scheduler | Migrate nhầm, double consumer, lỗi TLS, phân quyền sai |

**Ví dụ cấu hình YAML dạng minh họa của ứng dụng (không phải cấu hình tiêu chuẩn của mọi framework):**

```yaml
recovery:
  restore_id: orders-recovery-2026-11-29-1000
  writes_enabled: false
  consumers_enabled: false
  replay_from_checkpoint: "validated-manifest-offset"
  smoke_test_tenant: "__restore_test__"
stores:
  mongodb:
    database: ordersdb
    read_preference: primary
    required_index: "tenant_1_customer_1_createdAt_-1"
  redis:
    key_prefix: "orders:v3:"
    cache_mode: "rebuild-after-restore"
  cassandra:
    keyspace: ordersks
    local_datacenter: dc1
    default_consistency: LOCAL_QUORUM
  neo4j:
    database: ordersgraph
    routing: enabled
security:
  secret_reference: "secret-manager://orders/restore"
```

Cấu hình mẫu thể hiện chủ đích kiểm soát; trường `read_preference`, `default_consistency` và `writes_enabled` chỉ có tác dụng khi mã ứng dụng/adapter đọc và áp dụng chúng. Đừng kỳ vọng đưa file YAML này vào Spring Boot hoặc một driver là tự đổi behavior. Không hardcode secret trong tệp.

### 9.1. Kiểm thử đọc dữ liệu sau restore qua adapter Java

Dưới đây là mẫu JUnit 5 kiểm thử **ngữ nghĩa** tại tầng repository. `OrderReadPort` và `RestoredConfigReadPort` là các interface ứng dụng cần cung cấp adapter thật cho MongoDB/Cassandra/Neo4j/Redis; phép thử không thay thế kiểm tra vật lý index hoặc topology.

```java
import org.junit.jupiter.api.Test;
import java.util.List;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

record RestoredOrder(
    String id, String tenantId, long version,
    String status, long amountInCents
) {}

interface OrderReadPort {
    Optional<RestoredOrder> find(String tenantId, String orderId);
    List<RestoredOrder> recent(String tenantId, String customerId, int limit);
}

interface RestoredConfigReadPort {
    boolean requiredIndexesReady();
    boolean schemaVersionMatches(String version);
    boolean credentialsHaveExpectedScope();
}

class RestoreSmokeTest {
    private final OrderReadPort orders = acquireOrderReadPort();
    private final RestoredConfigReadPort config = acquireConfigReadPort();

    @Test
    void restoredStateMeetsMinimumContract() {
        assertAll(
            () -> assertTrue(config.schemaVersionMatches("V142")),
            () -> assertTrue(config.requiredIndexesReady()),
            () -> assertTrue(config.credentialsHaveExpectedScope()),
            () -> {
                RestoredOrder order = orders.find("T7", "O21").orElseThrow();
                assertEquals("T7", order.tenantId());
                assertTrue(order.version() >= 8);
                assertEquals("CONFIRMED", order.status());
                assertEquals(125_000L, order.amountInCents());
            },
            () -> {
                List<RestoredOrder> page = orders.recent("T7", "C42", 20);
                assertTrue(page.size() <= 20);
                assertTrue(page.stream()
                    .allMatch(o -> "T7".equals(o.tenantId())));
            }
        );
    }

    private static OrderReadPort acquireOrderReadPort() {
        throw new UnsupportedOperationException("Implement test adapter");
    }
    private static RestoredConfigReadPort acquireConfigReadPort() {
        throw new UnsupportedOperationException("Implement test adapter");
    }
}
```

Mẫu trên là **bộ khung cần nối dependency**; nó cố ý không chạy được trước khi thay hàm `acquire...Port()` bằng wiring tới môi trường khôi phục. Bộ fixture `T7/O21` và giá trị tiền cũng là ví dụ; thực tế dùng dataset tổng hợp được tạo riêng hoặc mẫu kiểm chứng đã được cho phép. Tránh kiểm thử khôi phục bằng dữ liệu cá nhân thật trong CI.

Đối với một lần restore thật, nên bổ sung smoke test có quyền **ghi riêng trên tenant test** để xác minh tạo-đọc-sửa-xóa, rollback và lỗi retry. Chạy test ghi sau khi đã đóng băng snapshot đối soát, chỉ trên vùng tách biệt; nếu dữ liệu cần lưu nguyên để audit, không chạy thao tác ghi ngoài phạm vi được định nghĩa.

### 9.2. Kiểm tra eventual consistency sau replay

Nếu khôi phục projection thông qua event, chỉ `ping()` tới Neo4j/Redis/Cassandra là chưa đủ. Chờ version thực sự xuất hiện ở đường đọc eventual, với timeout hữu hạn:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

await("projection catches up after recovery")
    .pollInterval(Duration.ofMillis(200))
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        RestoredOrder o = projectionPort.find("T7", "O21").orElseThrow();
        assertTrue(o.version() >= 8);
        assertEquals("CONFIRMED", o.status());
    });
```

`projectionPort` là adapter integration test; 10 giây chỉ là **ngân sách ví dụ**, phải thay bằng SLO khôi phục thực tế. Driver request timeout cần ngắn hơn deadline chờ tổng. Ghi log/trace có correlation ID, version/offset kỳ vọng, phiên bản quan sát cuối và độ trễ; không retry mọi lỗi xác thực hoặc schema rồi làm test hết thời gian mà thiếu nguyên nhân.

## 10. Xác minh theo từng tầng: toàn vẹn, nghiệp vụ, hiệu năng, vận hành

### 10.1. Tầng hiện vật – trước khi chạm dữ liệu

- File có đủ, version và kích thước hợp lý, checksum đúng trên nguồn tin cậy.
- Recovery point và chuỗi incremental/log liên tục, không có khoảng trống ngoài RPO.
- Có quyền giải mã, đủ dung lượng restore và tệp tạm, công cụ đúng phiên bản.
- Cấu hình topology, network, TLS, tài khoản/KMS reference đã kiểm tra.
- Kế hoạch rollback/cutover và giới hạn write được phê duyệt trong runbook.

### 10.2. Tầng dữ liệu – sau khi nạp

- Đối chiếu collection/table/database, số lượng và digest theo tenant/bucket, bản ghi ở trước/sau điểm cắt.
- So trạng thái nghiệp vụ: đơn xác nhận, sự kiện thanh toán, trạng thái xóa mềm; tổng tiền không dùng kiểu số thực sai độ chính xác.
- Kiểm tra uniqueness, foreign/reference integrity ở cấp ứng dụng khi NoSQL không thực thi tự động.
- Kiểm tra TTL: document quá hạn, key Redis expire, cell Cassandra và graph cleanup có hành vi đúng.
- Với dữ liệu bị mã hóa, xác nhận đọc được payload bằng khóa/codec tương thích; không chỉ dựa vào số document.

### 10.3. Tầng truy vấn – index, constraint và dữ liệu lệch lớn

Cần test với cả tenant nhỏ và tenant rất lớn để phát hiện index thiếu/partition nóng. Ví dụ mục tiêu kiểm tra:

| Mẫu truy vấn | Chứng cứ cần thu thập | Dấu hiệu không đạt |
|---|---|---|
| MongoDB lọc/sort/limit 20 đơn | Index definitions; explain: keys/docs examined, stage và latency | Quét lớn, sort chậm, thiếu compound index |
| Redis session/cache | `TYPE`, `GET`/hash, `TTL`, policy và cache hit | TTL bị gia hạn sai, key prefix sai, codec lỗi |
| Cassandra đọc partition | Schema/CL, TTL, tracing/latency trên partition lớn | Query không hợp key, timeout, tombstone quá nhiều |
| Neo4j duyệt quan hệ | Constraints, index state, `EXPLAIN`/`PROFILE` đọc, DB hits | Quét graph rộng, thiếu uniqueness |
| Event projection | Offset, version/sequence, DLQ, lag, idempotency | Bỏ event, ghi lùi version, dữ liệu trùng |

Khi index được phục hồi hoặc build lại, phải xác nhận trạng thái sẵn sàng trước khi mở toàn bộ lưu lượng. Chỉ một lần truy vấn nhanh không đủ: lấy số liệu P50/P95/P99 với tải và dữ liệu có thể so sánh cùng baseline. Benchmark trong môi trường khôi phục có cấu hình tài nguyên khác production cần được ghi rõ, không hứa chính xác SLA production chỉ từ vài smoke test.

### 10.4. Tầng bảo mật và vận hành

- Service account chỉ có quyền cần thiết; kiểm tra tenant isolation và không lộ dữ liệu giữa môi trường.
- TLS, encryption at rest, KMS và rotation reference đáp ứng chính sách; tài khoản chưa được cấp quyền không đọc được dữ liệu.
- Monitoring logs/metrics/traces và alert cho backup failures, replication lag, compaction, index build, latency, storage pressure hoạt động.
- Job schedule, retry, CDC/outbox/consumer được bật lại theo thứ tự; không có hai writer đồng thời vào cùng target khi cutover.
- Backup tiếp theo sau restore có thể được tạo và thử kiểm checksum; khôi phục thành công một lần chưa bảo đảm chính sách backup tương lai hoạt động.

## 11. Chọn trình tự mở lại ghi, consumer và traffic

Trình tự phụ thuộc kiến trúc, nhưng một runbook an toàn thường đi theo các mốc kiểm soát:

1. **Trước restore:** xác nhận sự cố, đóng băng nguồn ghi/route liên quan hoặc bảo vệ khỏi split-brain, chọn recovery point và chụp bằng chứng của hệ cũ nếu cần điều tra.
2. **Dựng môi trường:** thiết lập cấu hình/topology, identity và secret; chưa mở ingress và consumer có thể ghi ngược.
3. **Nạp dữ liệu:** dùng phương pháp hỗ trợ từng engine, quản lý log/PITR và đối soát schema/index sau nạp.
4. **Kiểm chứng tĩnh:** checksum, consistency, data invariants, version, quyền, truy vấn chỉ đọc, ready state của index.
5. **Đồng bộ phần dẫn xuất:** xử lý offset/outbox, backfill/rebuild cache và projection; kiểm tra version, idempotency và delete/tombstone.
6. **Kiểm chứng động:** chạy smoke test ghi có kiểm soát trên namespace riêng; kiểm tra Java driver, timeout, pool, retry và SLO.
7. **Cutover:** chuyển traffic từng bước; bảo đảm chỉ writer được chỉ định hoạt động, giám sát lỗi và độ trễ, có đường quay lại đã chuẩn bị.
8. **Hậu kiểm:** theo dõi xác nhận dữ liệu, backup job, replication, retention, role và indexing; ghi lại mốc hoàn thành theo RPO/RTO.

Nếu có khoảng ghi phát sinh tại hệ cũ sau thời điểm snapshot nhưng trước cutover, phải có chiến lược **reconcile hoặc chặn ghi có chủ đích**. Đảo DNS mà không xử lý các ghi ấy có thể gây mất cập nhật ngay cả khi backup ban đầu hoàn toàn hợp lệ.

### Ví dụ bảng nghiệm thu

| Tiêu chí | Kỳ vọng | Bằng chứng |
|---|---|---|
| Recovery point | Trong RPO đã thống nhất | Snapshot/log ID và timestamp |
| Restore integrity | Checksum/manifest khớp | Báo cáo verify |
| Schema/index | Không thiếu constraint/index quan trọng; build ready | DDL diff, index state, plans |
| Nghiệp vụ | Đối soát đơn, event, tenant, trạng thái xóa | Tập invariant đã duyệt |
| Java access | Đọc/ghi test và serializer/ACL đúng | Smoke tests/traces |
| Projection/cache | Version và TTL hợp đồng | Offset, lag, acceptance tests |
| Hiệu năng | Query chính đạt tiêu chí trước khi mở traffic | Explain + tải kiểm chứng |
| Vận hành | Monitoring/backup tiếp tục hoạt động | Dashboard + kết quả backup mới |
| RTO | Thời gian khôi phục trong ngưỡng | Timeline thực tế đã lưu |

**Kết luận nghiệm thu phải kèm độ tin cậy:** “PASS trên môi trường restore với backup ID X, schema Y, tập test Z; chưa kiểm chứng trên tải peak” khác với “toàn bộ production đạt SLO”. Không dùng từ “đã khôi phục thành công” khi chưa chứng minh các hạng mục bắt buộc.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ sao lưu dữ liệu thô | Không biết schema/index/quyền cần dựng lại | Manifest gồm metadata, DDL, config và runbook |
| Tin rằng `mongorestore` khôi phục toàn deployment | Thiếu user/roles, cluster/sharding/TLS hoặc checkpoint | Kiểm tra backup scope và cấu hình hạ tầng riêng |
| Chép Cassandra SSTable vào node bất kỳ | Token/range không phù hợp; dữ liệu chồng chéo | Dùng quy trình streaming/restore theo topology |
| Lấy một Redis RDB cho cả cluster | Mất các slot/node khác; thiếu AOF mới hơn | Manifest theo node/cluster và persistence |
| Bỏ system database Neo4j | Thiếu users/roles/privileges | Khôi phục hoặc tái cấp identity theo runbook |
| Mở traffic khi index còn build | Latency tăng mạnh hoặc sai uniqueness | Chờ index/constraint ready, test plan |
| Rebuild cache trước khi nguồn chính sẵn | Cache dữ liệu cũ hoặc sai tenant | Xác định source of truth và trình tự warm-up |
| Replay event từ offset sai | Bỏ sót, nhân đôi, ghi lùi version | Checkpoint phù hợp, idempotency, version guard |
| Gia hạn TTL toàn bộ sau restore | Hồi sinh session/token hết hạn | Giữ đúng expire semantics và kiểm tra logic |
| Dùng secret production trong staging | Rò rỉ hoặc thao tác nhầm tài nguyên thật | Tách tài khoản, secret reference, network |
| So số lượng bản ghi mà không kiểm TTL/tombstone | Coi expiry hợp lệ là mất dữ liệu | Đối soát theo trạng thái và thời điểm |
| Chỉ dựa vào `ping`/health check | Không phát hiện truy vấn sai, index thiếu, mapping lỗi | Smoke test nghiệp vụ và kiểm tra cấu hình |
| Đánh dấu RTO khi nạp file xong | Bỏ quên replay, index, validation và cutover | Đo đến lúc dịch vụ phục vụ đúng |
| Thử trực tiếp trên database đang chạy ghi | Rủi ro mất/chồng ghi, phá hệ đang phục vụ | Restore cô lập và chuyển traffic theo runbook |

## 13. Bài thực hành: phục hồi dịch vụ đơn hàng Java đa kho

**Đề bài:** ứng dụng dùng MongoDB làm nguồn đơn hàng, Redis cache danh sách, Cassandra giữ sự kiện, Neo4j làm projection quan hệ khách hàng–đơn hàng. Bản release `3.8.2` và schema version `V142` đang chạy. Nhóm vận hành nhận một bộ backup với recovery point T0 và event log có thể replay từ mốc tương ứng.

Hãy thiết kế một buổi diễn tập có các nhiệm vụ:

1. Lập bảng phân loại dữ liệu: authoritative hay derived; có thể rebuild hay cần backup độc lập; RPO/TTL riêng.
2. Viết manifest cho bộ backup gồm timestamp, version, checksum, cấu hình, DDL, indexes, logs, checkpoints và tham chiếu secret.
3. Dựng môi trường cô lập và khôi phục từng kho theo thứ tự phù hợp: MongoDB source; Cassandra schema/SSTable/event; Neo4j graph; Redis cache hoặc session theo policy.
4. Đối chiếu schema/index/constraint/roles và cấu hình Java driver với snapshot của hệ cũ. Chạy query quan trọng có tenant filter và giới hạn 20 kết quả.
5. Tái tạo cache và projection bằng event có version, bảo vệ trùng lặp/sai thứ tự; kiểm tra xóa và TTL khi snapshot đã cũ.
6. Thực hiện smoke test ứng dụng và đo P95/P99 trên dữ liệu đại diện; chốt pass/fail có thời gian hoàn thành thực tế.

**Tập lỗi cố ý cài vào môi trường thực hành:** bỏ compound index MongoDB, đặt sai `local-datacenter` Cassandra, đặt sai Redis key prefix, bỏ uniqueness constraint Neo4j và cho một event cũ đến sau event mới. Với mỗi lỗi, người học phải tìm được tín hiệu quan sát, đưa ra nguyên nhân, sửa đúng cấu hình rồi chạy lại điều kiện nghiệm thu. Không khắc phục bằng cách xóa đối tượng nghiệp vụ hoặc nới timeout không kiểm soát.

### Phiếu ghi kết quả khôi phục

```text
Incident ID / recovery drill ID:
Recovery point đã chọn (UTC):
Backup artifacts và checksum:
Store versions / application release / schema version:
RPO cam kết / RPO quan sát:
RTO cam kết / RTO quan sát:
MongoDB: dữ liệu, indexes, validator, roles, query plan:
Redis: persistence, key/TTL, ACL, cache rebuild:
Cassandra: schema, SSTable/log, RF/DC, CL, TTL/tombstone:
Neo4j: database, constraints, indexes, roles, graph queries:
Cross-store: authoritative source, offsets, replay, projection lag:
Java: URI/TLS/secret, mapping, reads, writes, latency:
Sai lệch còn tồn tại / cách xử lý / rollback:
Kết quả nghiệm thu / người xác nhận:
```

## 14. Ghi nhớ khi triển khai

Khôi phục dữ liệu là **một phần** của việc khôi phục dịch vụ. Một bộ backup hữu ích phải đem theo thông tin để tái lập cách truy cập và ý nghĩa dữ liệu: schema, index, constraint, cấu hình, quyền, mốc nhất quán, TTL, log và checkpoint. Trình tự khác nhau giữa MongoDB, Redis, Cassandra và Neo4j, nhưng phép kiểm chứng cuối cùng luôn cần đi qua **ứng dụng Java và nghiệp vụ** chứ không chỉ công cụ backup.

Người học hoàn thành bài này khi có thể chọn đúng recovery point, giải thích những artifact cần phục hồi, phân biệt dữ liệu gốc với cache/projection, dựng runbook cô lập, khôi phục cấu hình/index, kiểm chứng dữ liệu và hiệu năng, sau đó báo cáo RPO/RTO bằng bằng chứng có thể xem lại.
