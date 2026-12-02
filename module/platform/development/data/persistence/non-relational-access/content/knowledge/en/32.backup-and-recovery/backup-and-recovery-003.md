# Sao lưu vật lý, xuất dữ liệu logic và giới hạn của từng lựa chọn

## 1. Vì sao phải phân biệt hai hình thức bảo vệ dữ liệu?

Một hệ thống Java có thể đọc và ghi NoSQL ổn định trong nhiều tháng nhưng vẫn không thể khôi phục được sau sự cố: bản sao lưu quá cũ, file được sao chép khi đang thay đổi, export thiếu index, hoặc bản phục hồi không tương thích với phiên bản database. Vì vậy, **có file sao lưu** và **có khả năng phục hồi đáp ứng yêu cầu nghiệp vụ** là hai điều khác nhau.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Cả bốn hệ đều có lựa chọn sao lưu ở dạng gần với cách engine lưu trữ và lựa chọn xuất dữ liệu theo cấu trúc logic. Tuy nhiên, tên lệnh như `dump`, `snapshot` hay `export` **không thống nhất về ý nghĩa** giữa các sản phẩm.

Câu hỏi cần trả lời trước khi chọn cách sao lưu:

- Phải khôi phục **toàn bộ database** sau sự cố phần cứng, hay chỉ chuyển **một tập dữ liệu** sang hệ thống khác?
- Chấp nhận mất tối đa bao nhiêu dữ liệu và dừng dịch vụ tối đa bao lâu?
- Trong lúc tạo backup, ứng dụng có tiếp tục ghi không? Các bản ghi có phải tương ứng **cùng một thời điểm nhất quán**?
- Cần khôi phục index, constraint, user/role, TTL, transaction log, topology, key/partition và metadata nào?
- Bản sao được chứng minh là **khôi phục được** bằng cách nào?

Mục tiêu của bài là hiểu cơ chế, giới hạn và quy trình kiểm chứng để không nhầm một file xuất dữ liệu hợp lệ về cú pháp với một kế hoạch phục hồi đầy đủ.

## 2. Khái niệm: sao lưu vật lý và xuất dữ liệu logic

### 2.1. Sao lưu vật lý (physical backup)

Sao lưu vật lý bảo vệ **biểu diễn lưu trữ mà engine sử dụng**, hoặc một ảnh chụp dữ liệu từ cơ chế snapshot/backup gốc của database. Tùy sản phẩm, dữ liệu có thể là file dữ liệu, SSTable, RDB, transaction log hoặc một archive định dạng nội bộ.

Ví dụ:

- Snapshot storage/filesystem được thực hiện theo quy trình nhất quán với MongoDB.
- RDB snapshot của Redis.
- Snapshot SSTable bằng `nodetool snapshot` trong Cassandra.
- Backup/archive database theo công cụ quản trị Neo4j.

Sao lưu vật lý thường phù hợp khi cần khôi phục **khối dữ liệu lớn** với độ trung thực của cấu trúc engine. Tuy nhiên, nó hay phụ thuộc **phiên bản, cấu hình engine, topology và quy trình restore chính xác**. Không được tùy tiện sao chép các file đang bị engine cập nhật rồi cho rằng đó là một backup nhất quán.

### 2.2. Xuất dữ liệu logic (logical export)

Xuất logic lấy dữ liệu theo **khái niệm mà ứng dụng hoặc database hiểu**: document BSON/Extended JSON, record CSV/JSON, hàng theo partition, node/relationship, câu lệnh dựng lại dữ liệu hoặc lệnh import.

Ví dụ:

- `mongodump` tạo bản dump BSON theo collection, là **logical database dump**, dù file đầu ra ở dạng nhị phân.
- `mongoexport` xuất JSON/CSV phù hợp cho trao đổi hoặc xử lý dữ liệu.
- `SCAN` + đọc key/type/value/TTL từ Redis để xây dựng bản export chọn lọc.
- `dsbulk unload` hoặc xuất CQL/CSV từ Cassandra.
- Cypher/CSV hoặc công cụ export logic của Neo4j để tái tạo node, relationship và thuộc tính.

Logical export thuận tiện để **chọn lọc, chuyển đổi, chia sẻ dữ liệu, đổi schema hoặc di chuyển giữa các hệ thống**. Đổi lại, nó thường cần nhiều CPU/serialization, có thể chạy lâu và không tự bảo toàn mọi metadata, transaction, quyền truy cập hoặc tính nhất quán giữa các bước.

**Lưu ý về tên gọi:** `neo4j-admin database dump` là archive database theo định dạng gốc phục vụ sao lưu/di chuyển ở cấp database, **không phải** logical export bằng CSV/Cypher chỉ vì có chữ `dump`. Ngược lại, `mongodump` là dump ở mức logic, không phải bản sao file WiredTiger.

### 2.3. Bảng đối chiếu

| Tiêu chí | Sao lưu vật lý/engine-native | Xuất logic |
|---|---|---|
| Đơn vị sao lưu | File lưu trữ, SSTable, snapshot, backup archive và log | Document, row, key, node/relationship, bản ghi theo schema |
| Mục tiêu thường gặp | Khôi phục hệ thống hoặc database lớn | Chuyển dữ liệu, lọc tập con, nâng cấp/đổi mô hình |
| Mức độ phụ thuộc phiên bản | Có thể cao; phải kiểm tra ma trận tương thích | Thường linh hoạt hơn nếu format và kiểu dữ liệu chuẩn hóa |
| Tính nhất quán | Phụ thuộc điểm snapshot và log đi kèm | Phụ thuộc transaction/ảnh chụp và cách export |
| Index, constraint, user, role | Có thể có dữ liệu nội bộ; metadata/topology vẫn cần xử lý | Thường phải xuất và tái tạo riêng; một số công cụ hỗ trợ metadata |
| Tốc độ tạo/restore | Có thể hiệu quả với lượng dữ liệu lớn | Có thể tốn scan, serialize, import, rebuild index |
| Chọn lọc theo tenant/bản ghi | Thường hạn chế | Thường thuận tiện hơn |
| Kiểm tra nội dung bằng công cụ ngoài | Khó hơn do định dạng nội bộ | Dễ phân tích hơn nhưng phải xử lý encoding/type |
| Rủi ro nổi bật | Copy file không đồng bộ, không tương thích engine | Thiếu schema/kiểu/quan hệ, export không đồng thời nhất quán |

Không áp dụng bảng như một định luật tuyệt đối: công cụ do nhà cung cấp hỗ trợ có thể kết hợp cả snapshot lẫn log, có tính năng chuyển đổi hoặc xuất metadata. **Phải xác nhận tính năng theo phiên bản, edition, deployment mode và dịch vụ managed** của hệ đang dùng.

## 3. Mục tiêu phục hồi: RPO, RTO và phạm vi dữ liệu

**RPO (Recovery Point Objective)** là khoảng mất dữ liệu tối đa mà nghiệp vụ chấp nhận, tính từ thời điểm sự cố đến điểm dữ liệu có thể khôi phục.

**RTO (Recovery Time Objective)** là khoảng thời gian tối đa để khôi phục khả năng phục vụ theo yêu cầu. RTO bao gồm phát hiện sự cố, chuẩn bị môi trường, chép và phục hồi dữ liệu, kiểm tra, chuyển traffic và xử lý dữ liệu tồn đọng.

Ví dụ giả định:

| Nhu cầu | RPO | RTO | Hàm ý |
|---|---:|---:|---|
| Cache được tái tạo từ nguồn chuẩn | Có thể chấp nhận mất toàn bộ cache | 15 phút | Có thể tái tạo từ MongoDB hoặc nguồn chuẩn, không cần backup đầy đủ Redis |
| Feed gợi ý có thể xây dựng lại | 24 giờ | 4 giờ | Export định kỳ có thể đủ nếu rebuild được |
| Đơn hàng đã xác nhận thanh toán | 5 phút | 30 phút | Cần backup gần thời gian thực/log và quy trình restore đã đo |
| Audit bất biến bắt buộc lưu | Theo yêu cầu nghiệp vụ/pháp lý | Theo cam kết phục vụ | Phải chứng minh giữ đầy đủ bản ghi, thời gian, nguồn gốc và quyền truy cập |

Các ngưỡng chỉ để minh họa. **Backup mỗi 24 giờ** thường không đáp ứng RPO 5 phút. Snapshot hàng giờ kết hợp transaction log/PITR có thể đáp ứng RPO ngắn hơn, nhưng chỉ khi log được lưu đầy đủ, liên tục và đã kiểm tra khả năng replay.

```text
Điểm thời gian:
t0 = backup toàn phần thành công
t1 = log đã lưu liên tục đến t1
t2 = xảy ra sự cố (t2 > t1)

Điểm có thể phục hồi tốt nhất ≈ t1, nếu có đủ backup + log hợp lệ
RPO thực tế tại sự cố ≈ t2 - t1
```

Một backup file có timestamp mới không chắc đã chứa các giao dịch vừa được xác nhận nếu có replication lag, export kéo dài hoặc log chưa được lưu bền vững. Cần đo **điểm dữ liệu thực sự khôi phục được**, không chỉ đo thời điểm file được tạo.

### 3.1. Sao lưu không thay thế replication

- **Replication** giúp hệ thống tiếp tục hoạt động khi một nút gặp sự cố, nhưng thao tác xóa nhầm, dữ liệu sai hoặc một phần corruption có thể được nhân bản sang các replica.
- **Backup** cung cấp điểm phục hồi độc lập theo thời gian, nhưng khôi phục có thể mất nhiều phút hoặc giờ.
- **PITR (Point-in-Time Recovery)** bổ sung khả năng đưa dữ liệu về một điểm thời gian hoặc một vị trí log được hỗ trợ, nhưng yêu cầu snapshot gốc và chuỗi log đầy đủ.

Đối với ứng dụng Java truy cập NoSQL, một kết nối tự failover thành công **không chứng minh có thể phục hồi dữ liệu đã bị xóa hoặc ghi sai**.

## 4. Tính nhất quán của bản sao: ba mức cần phân biệt

| Mức | Ý nghĩa | Giới hạn |
|---|---|---|
| **Crash-consistent** | Dữ liệu tương đương trạng thái trên đĩa khi máy mất điện; database có thể cần crash recovery | Không nhất thiết giữ toàn bộ thao tác đa hệ thống ở một mốc nghiệp vụ |
| **Database-consistent** | Database có snapshot/backup và log đủ để mở lại ở trạng thái hợp lệ theo quy tắc engine | Không đồng nghĩa nhiều database khác nhau có cùng một thời điểm |
| **Application-consistent** | Các thành phần cùng phản ánh một mốc nghiệp vụ hợp lệ: ví dụ đơn hàng, payment và event/outbox đồng bộ | Thường cần phối hợp ứng dụng, timestamp/watermark hoặc quy trình dừng ghi |

Nếu hệ thống có MongoDB giữ đơn hàng, Redis cache trạng thái và Neo4j chứa quan hệ gợi ý, ba bản sao riêng lẻ lấy vào ba thời điểm khác nhau có thể đều hợp lệ về mặt database nhưng **không tương ứng một trạng thái ứng dụng duy nhất**.

```mermaid
flowchart LR
    A[Đặt RPO/RTO và phạm vi] --> B[Chọn snapshot/export và log]
    B --> C[Chụp dữ liệu + metadata]
    C --> D[Kiểm tra backup artifact]
    D --> E[Lưu độc lập, mã hóa, retention]
    E --> F[Khôi phục vào môi trường cô lập]
    F --> G[Kiểm chứng dữ liệu và nghiệp vụ]
    G --> H{Đạt RPO/RTO?}
    H -- Có --> I[Chấp nhận chiến lược]
    H -- Không --> J[Điều chỉnh, chạy lại phép thử]
    J --> B
```

### 4.1. Khi có ghi đồng thời

Trong khi export chạy, bản ghi A có thể được đọc trước lúc cập nhật, còn bản ghi B được đọc sau cập nhật. Export có thể gồm các dữ liệu **chưa từng tồn tại cùng lúc**. Thêm `sort` hoặc tăng `batchSize` **không tự biến một cursor bình thường thành snapshot nhất quán**.

Để tránh sai lệch, cần chọn cơ chế có khả năng bảo đảm:

1. Snapshot/transaction read được database hỗ trợ trong phạm vi cần thiết.
2. Công cụ backup trực tuyến có log và quy tắc kết thúc tại một điểm nhất quán.
3. Cửa sổ dừng ghi hoặc đưa ứng dụng về chế độ read-only có kiểm soát.
4. Cơ chế chụp ứng dụng riêng: watermark, event log, bảng phiên bản hoặc hệ thống nguồn chuẩn, nếu được thiết kế đúng.

Không tự suy rằng snapshot ở từng node **cùng thời điểm** chỉ vì tất cả lệnh được chạy trong một script.

## 5. Cần sao lưu những gì ngoài bản ghi?

Một kế hoạch phục hồi đầy đủ phải có **data manifest** đi kèm. Tối thiểu xác định:

| Thành phần | Ví dụ | Rủi ro nếu bỏ sót |
|---|---|---|
| Bản ghi chính | Order, user, product, graph node/edge | Thiếu dữ liệu nghiệp vụ |
| Schema và định nghĩa kiểu | Cassandra keyspace/table/UDT; Neo4j constraint | Import không tương thích |
| Index và constraint | MongoDB compound index; Neo4j uniqueness constraint | Đọc chậm, tạo trùng ID |
| Quyền và danh tính | DB users, roles, ACL, secret reference | Ứng dụng không truy cập được hoặc quyền sai |
| Metadata định tuyến | Cluster/shard/slot/replication config cần thiết | Key được định tuyến sai hoặc node không tham gia được |
| TTL, expire và thời gian ghi | Redis TTL, Cassandra TTL/writetime | Dữ liệu đã hết hạn bị sống lại hoặc hết hạn sai |
| Log phục hồi | Oplog, WAL/AOF, commitlog, transaction log tùy engine | Không replay đến mục tiêu PITR |
| Phiên bản/định dạng | DB version, edition, storage format, driver | Restore không mở được |
| Công thức tạo lại derived data | Cache, search index, graph projection | Không biết thành phần nào có thể rebuild |
| Kết quả đối soát | Record counts theo partition, checksum, checkpoint nghiệp vụ | Không phát hiện mất dữ liệu âm thầm |

Có những metadata được công cụ chuyên dụng lưu tự động, có những phần cần **script riêng**. Hãy ghi rõ công cụ nào giữ gì và đưa kiểm thử tương ứng vào quy trình restore.

## 6. MongoDB: physical snapshot, BSON dump và JSON/CSV export

### 6.1. Các lựa chọn

| Lựa chọn | Bản chất | Khi phù hợp | Giới hạn đáng chú ý |
|---|---|---|---|
| Storage/filesystem snapshot theo hướng dẫn của MongoDB hoặc nền tảng managed | Sao lưu ở mức lưu trữ | Database lớn; cần restore nguyên hệ với hiệu năng tốt | Phải đảm bảo journal/files nhất quán và tương thích; sharded cluster cần phối hợp |
| Backup managed/PITR có oplog | Kết hợp snapshot và log theo dịch vụ | RPO ngắn, cần khôi phục theo mốc hỗ trợ | Phụ thuộc edition/dịch vụ, lưu log, chi phí, phạm vi |
| `mongodump` → `mongorestore` | Logical BSON dump | Di chuyển collection/database; bản sao logical có độ trung thực kiểu BSON | Có thể không nhất quán khi ghi đang chạy nếu không dùng cơ chế phù hợp |
| `mongoexport` → `mongoimport` | Logical JSON/CSV | Tích hợp dữ liệu, trao đổi với hệ khác | Không tự mang index/role/đầy đủ metadata; CSV có thể mất cấu trúc và kiểu |

Ví dụ lệnh minh họa tạo BSON archive từ một database có credential lấy từ môi trường đã cấu hình:

```bash
mongodump --uri="$MONGODB_URI" \
  --db=orders \
  --archive=orders.archive.gz \
  --gzip
```

Khôi phục **trong môi trường thử nghiệm biệt lập** bằng công cụ tương thích:

```bash
mongorestore --uri="$RESTORE_MONGODB_URI" \
  --archive=orders.archive.gz \
  --gzip
```

Lệnh trên là ví dụ, không tự có bảo đảm snapshot nhất quán khi source đang ghi. Khi có nhiều database/collection cần đồng bộ tại một mốc, phải chọn quy trình backup nhất quán phù hợp topology. `mongodump --oplog` và `mongorestore --oplogReplay` có điều kiện áp dụng cho replica set và yêu cầu quy trình đầy đủ; **không áp dụng tùy tiện** cho dump chọn lọc hoặc sharded cluster để tuyên bố point-in-time consistency.

Đặc biệt với MongoDB sharding, từng shard và metadata cấu hình phải phù hợp. Snapshot độc lập trên một shard rồi ghép với shard khác không có mốc chung có thể khiến dữ liệu logic và thông tin định tuyến không nhất quán. Với Atlas/managed service, ưu tiên quy trình sao lưu được dịch vụ hỗ trợ cho cả cluster.

### 6.2. Khác nhau giữa `mongodump` và `mongoexport`

`mongodump` dùng BSON có thể giữ kiểu MongoDB tốt hơn JSON/CSV phổ thông và công cụ dump/restore có thể lưu một phần metadata như định nghĩa index. Điều đó **không đồng nghĩa toàn bộ user/role, cấu hình cluster, secret hoặc mọi tài nguyên ngoài database đều được tự động phục hồi**.

`mongoexport` hữu ích khi muốn lấy danh sách đơn hàng đã lọc sang hệ phân tích. Nhưng cần xét:

- `ObjectId`, `Date`, `Decimal128`, binary và các kiểu mở rộng khi chuyển sang JSON/CSV.
- Lồng nhau, array và khác biệt null/missing field.
- Collation/index/validation rule không nằm trong dữ liệu row được xuất.
- Export dài có thể đọc record ở các thời điểm khác nhau; không tự là snapshot.
- Import vào database đang có dữ liệu có thể gây duplicate hoặc ghi đè ngoài ý muốn.

**Tình huống:** mất storage của toàn bộ MongoDB cluster. Dùng một file `mongoexport` chứa mỗi collection `orders` không đủ để khôi phục đầy đủ một hệ thống có nhiều collection, unique index, role, transaction và liên kết dữ liệu. Cần backup và runbook bao phủ toàn bộ phạm vi.

### 6.3. Phép kiểm tra sau restore

Sau khi restore, xác minh các mẫu cụ thể:

1. Collection, số document theo customer/tenant và bản ghi đầu/cuối theo mốc thời gian.
2. Index, unique constraint và validator trên collection.
3. Kiểu dữ liệu: ObjectId, Decimal128, Date, binary/array.
4. Ghi và đọc thực tế từ Java với read/write concern đúng hợp đồng.
5. Nếu có PITR, đối chiếu transaction hoặc event ID quanh mốc khôi phục.

## 7. Redis: RDB, AOF và export theo key

### 7.1. RDB và AOF không mang cùng ý nghĩa

**RDB** lưu ảnh chụp dataset theo định dạng Redis-native tại thời điểm snapshot. RDB thường dùng để khởi động/khôi phục nhanh một tập dữ liệu đã được chụp, nhưng mọi ghi xảy ra sau điểm snapshot có thể không nằm trong file đó.

**AOF (Append Only File)** ghi lại các thao tác thay đổi trạng thái theo cấu hình persistence. RPO phụ thuộc chế độ fsync, quá trình rewrite và khả năng lưu trữ file AOF hợp lệ; không suy rằng mọi lệnh đã được client nhận ACK đều luôn bền vững trong mọi cấu hình.

Các lưu ý:

- Redis có thể được cấu hình chỉ RDB, chỉ AOF, kết hợp cả hai, hoặc không có persistence.
- Bản Redis hiện đại có thể dùng **multi-part AOF**, gồm manifest, base và incremental files; phải sao lưu **bộ file nhất quán** theo quy trình được hỗ trợ.
- Không sao chép file AOF/RDB đang thay đổi bằng thao tác copy tùy ý rồi coi đó là backup hợp lệ.
- Một node sống lại từ RDB không tự chứng minh tất cả lần ghi gần nhất đã được giữ.
- Redis replication có thể có độ trễ và không thay thế lịch sử backup để xử lý thao tác xóa nhầm.

Ví dụ kiểm tra trạng thái persistence qua CLI trong môi trường quản trị có quyền:

```bash
redis-cli INFO persistence
redis-cli BGSAVE
redis-cli LASTSAVE
```

`BGSAVE` tạo snapshot ở phía Redis khi điều kiện cho phép; cần kiểm tra trạng thái thành công, vị trí lưu, lỗi I/O và việc sao chép artifact ra kho độc lập. Không chạy lệnh này trong mỗi request hay health check của ứng dụng Java.

### 7.2. Redis Cluster: một file chưa đủ cho mọi hash slot

Trong Redis Cluster, mỗi primary nắm giữ một tập hash slot. Một RDB từ **một node** chỉ chứa phần dữ liệu mà node đó đang giữ; nó không phải backup toàn bộ cluster.

Runbook cần ghi lại:

- Danh sách primary, slot ownership, replica và trạng thái failover tại thời điểm backup.
- Bản sao dữ liệu của mọi slot cùng phương pháp khôi phục hợp lệ cho topology mới.
- RDB/AOF và các thay đổi xảy ra trong khoảng chụp nhiều nút; kiểm tra tính nhất quán nếu ứng dụng yêu cầu.
- Mapping key namespace, các cấu hình hỗ trợ persistence, ACL và module/extension liên quan.

Redis Cluster không cung cấp một lệnh `BGSAVE` đơn lẻ tạo **global transactional snapshot** của toàn bộ cluster.

### 7.3. Khi nào nên xuất key theo logic?

Có thể xuất một nhóm key để chuyển môi trường hoặc phục vụ kiểm tra bằng cách lặp `SCAN`, đọc `TYPE`, giá trị và `PTTL`, rồi dựng lại kiểu tương ứng. Nhưng cần đặc biệt cẩn trọng:

| Dạng dữ liệu | Điều có thể mất khi export đơn giản |
|---|---|
| String | Encoding và kiểu binary, thời hạn sống |
| Hash | Tất cả field, giá trị binary và TTL cấp key |
| List/set/zset | Thứ tự list, score của zset, toàn bộ member |
| Stream | Entry ID, consumer group, pending entries và metadata liên quan |
| RedisJSON/module khác | Định dạng và metadata đặc thù module |
| Key có TTL | Thời gian còn lại khi import, khác biệt thời điểm xuất/khôi phục |

`SCAN` không chụp snapshot giao dịch: khi tập key thay đổi, kết quả có thể lặp hoặc bỏ sót key theo điều kiện duyệt. Một vòng `SCAN` trả hết key tại một thời điểm gần đúng **không bảo đảm** có cùng trạng thái như một RDB nhất quán. `DUMP`/`RESTORE` có thể bảo toàn biểu diễn tuần tự hóa của một key trong các điều kiện tương thích, nhưng vẫn cần quản lý TTL, tương thích phiên bản và tập key đồng thời.

Nếu Redis chỉ là cache và dữ liệu có thể tái tạo từ MongoDB/Cassandra, đôi khi khôi phục bằng **cache warm-up** an toàn hơn cố gắng sao lưu mọi key ngắn hạn. Quyết định phải dựa trên yêu cầu latency và tốc độ xây dựng lại dữ liệu.

## 8. Cassandra: snapshot SSTable, commitlog và logical unload

### 8.1. Snapshot ở mức node

Cassandra dùng các SSTable bất biến để lưu dữ liệu trên disk. Lệnh `nodetool snapshot` tạo snapshot local (thường dùng hard link đến SSTable) của những keyspace/table được chọn. Đây là **cơ chế gần với dữ liệu vật lý** và có thể hiệu quả cho database lớn.

```bash
nodetool snapshot -t before_migration orders_ks
```

Lệnh minh họa chỉ chạy trên node mà `nodetool` kết nối; tạo snapshot local không phải backup toàn cluster. Cần copy snapshot sang kho bền vững và tạo quy trình đầy đủ trên những node thích hợp theo topology, không chỉ giữ hard link trên cùng ổ đĩa. Lưu ý snapshot local có thể phụ thuộc vào dung lượng đĩa sẵn có trong quá trình compaction và thay đổi dữ liệu sau đó.

Để phục hồi, không chỉ copy SSTable vào một thư mục tùy ý. Tùy trường hợp phải chọn cơ chế chính thức như `sstableloader`, quy trình khôi phục SSTable và `nodetool refresh` theo phiên bản, đồng thời xét token ownership, data directory, schema và sự khác biệt topology.

### 8.2. PITR cần log và lịch sử phù hợp

Các SSTable ở snapshot chỉ thể hiện dữ liệu đến một mốc nhất định. Để phục hồi thay đổi sau mốc đó, có thể cần **commitlog archiving** hoặc chiến lược log được Cassandra triển khai và vận hành hỗ trợ. Không thể tái tạo mọi lần ghi sau snapshot chỉ bằng cách giữ snapshot SSTable.

Cần đánh giá:

- Snapshot toàn phần và bản sao SSTable tăng dần có cùng chuỗi phụ thuộc.
- Commitlog có được archive liên tục, có mất đoạn nào và có thể replay đúng thứ tự không.
- Schema/keyspace/table, user-defined type, permissions và cấu hình replication được lưu riêng.
- TTL, tombstone, timestamp ghi, counter/LWT và trạng thái replica tác động thế nào khi restore.
- Nạp dữ liệu sang topology mới với số token, số replica và phân bố partition khác.

**Sao lưu từng node ở các thời điểm không đồng nhất không tự tạo một cluster-wide snapshot giao dịch.** Với RF>1, nhiều bản sao có thể giữ các trạng thái khác nhau của cùng partition tại thời điểm chụp, nhất là khi có ghi đang diễn ra. Khi khôi phục cần có chiến lược reconciliation/repair và tiêu chí nhất quán được kiểm chứng.

### 8.3. Logical unload cho CSV/JSON/CQL

Công cụ kiểu `dsbulk unload`, `cqlsh COPY TO` (trong trường hợp phù hợp) hoặc một chương trình Java dùng CQL để đọc theo partition cho phép xuất dữ liệu thành CSV/JSON/record.

Ví dụ câu truy vấn CQL phục vụ export **một partition**:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer
WHERE customer_id = ?;
```

Nhưng logical export quy mô lớn cần lưu ý:

1. CQL không hỗ trợ tùy ý quét toàn bộ cluster với hiệu năng tốt như scan row-store; token range, paging, phân phối partition và mức nhất quán cần được thiết kế.
2. `SELECT` thông thường không tự tạo một ảnh chụp nhất quán cho toàn bộ keyspace trong lúc ghi thay đổi.
3. CSV thường không bảo toàn đầy đủ `writetime`, TTL còn lại, tombstone, metadata của collection/counter hay semantics của update.
4. Restore bằng `INSERT` có thể tạo timestamp mới và ảnh hưởng xung đột/TTL so với dữ liệu ban đầu.
5. Schema, secondary index, UDT và quyền truy cập thường cần export/tạo lại riêng.

Một file CSV chứa các giá trị nhìn thấy tại thời điểm unload có thể phù hợp cho báo cáo hoặc di chuyển dữ liệu chọn lọc, nhưng không nên coi đó là **bản sao vật lý có thể phục hồi chính xác trạng thái storage**.

## 9. Neo4j: native backup/dump khác với export đồ thị

### 9.1. Sao lưu database gốc

Neo4j có các công cụ quản trị để tạo backup ở cấp database và tạo dump/archive phục vụ lưu trữ hoặc di chuyển. Tính năng online backup, cú pháp công cụ và sự hỗ trợ cluster phụ thuộc **edition và phiên bản Neo4j**; cần đối chiếu tài liệu sản phẩm đúng môi trường đang chạy.

Điểm cần phân biệt:

- **Native backup** bảo vệ trạng thái database theo định dạng và quy trình công cụ hỗ trợ; có thể sử dụng transaction logs/chain backup tùy phiên bản.
- **Database dump** của công cụ quản trị là archive ở mức database, thường dùng trong quy trình offline/không có giao dịch đang chạy theo yêu cầu công cụ; đây **không phải** một CSV logical export.
- **Cypher/CSV export** diễn đạt node, relationship và thuộc tính để tái tạo bằng truy vấn/import. Đây mới là lựa chọn logic thuận tiện khi biến đổi mô hình hoặc tích hợp dữ liệu.

Không nhầm việc có thể mở lại một archive Neo4j với việc đã khôi phục đầy đủ **toàn bộ DBMS**: còn database names, users, roles, permissions, constraints, indexes, config, aliases và thành phần ngoài database.

### 9.2. Các giới hạn khi xuất Cypher/CSV

Một đồ thị gồm `(:User)-[:BOUGHT]->(:Product)` có thể được xuất thành hai bảng node và một bảng relationship. Để import lại chính xác, cần có khóa nghiệp vụ duy nhất để nối quan hệ:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.userId IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;
```

Ví dụ CSV logic:

```text
users.csv:      userId,name
products.csv:   productId,title
bought.csv:     userId,productId,purchasedAt
```

Khi import:

1. Tạo constraints/index phù hợp trước hoặc theo kế hoạch nhập có kiểm soát.
2. Nhập node với khóa ổn định, kiểm tra trùng.
3. Nhập relationship sau khi node hai đầu tồn tại; kiểm tra relationship không bị nhân bản.
4. Giữ chính xác kiểu thuộc tính như date/time, point, array, decimal representation theo kiểu dữ liệu Neo4j hỗ trợ.
5. Kiểm tra count node/relationship **theo loại và theo khóa nghiệp vụ**, không chỉ tổng count chung.
6. Kiểm thử truy vấn graph đại diện, bao gồm các đường đi có nhiều quan hệ.

Một logical export không tự giữ **Neo4j internal node ID** ổn định qua restore/import; ứng dụng Java không nên sử dụng internal ID như khóa nghiệp vụ xuyên môi trường. Nếu một số lệnh Cypher trong file import được chạy nhiều lần, kết quả có thể sinh duplicate trừ khi có constraint và chiến lược idempotency phù hợp.

### 9.3. Phục hồi graph trong ứng dụng Java

Với Neo4j Java Driver, sau khi restore/import cần chạy truy vấn kiểm tra **theo khóa ứng dụng** thay vì chỉ kiểm tra connection:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.AccessMode;

try (var session = driver.session(
        SessionConfig.builder()
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {
    long total = session.run(
        "MATCH (p:Product) RETURN count(p) AS total"
    ).single().get("total").asLong();

    // Đối chiếu total với manifest theo phạm vi database đã export.
    System.out.println("Restored products: " + total);
}
```

Count chỉ là phép kiểm tra sơ bộ. Cần kiểm tra cả tính toàn vẹn relationship, constraints và nghiệp vụ cần thiết. Với cluster, kiểm tra routing cho read/write sau khi restore.

## 10. Bảng lựa chọn theo bốn hệ NoSQL

| Hệ | Phương án gần mức vật lý/native | Xuất logic | Điểm giới hạn quyết định |
|---|---|---|---|
| **MongoDB** | Storage snapshot và công cụ managed backup/PITR | `mongodump` (BSON), `mongoexport` (JSON/CSV) | Chụp nhất quán khi ghi, shard/replica set, oplog, index/role |
| **Redis** | RDB, AOF và backup managed theo topology | Xuất key/type/value/TTL hoặc `DUMP` từng key | Multi-part AOF, toàn bộ hash slot, TTL và loại dữ liệu |
| **Cassandra** | SSTable snapshot/backup, commitlog archiving | CQL/CSV/DSBulk | Per-node snapshot, replication/CL, TTL/tombstone, token ranges |
| **Neo4j** | Native backup hoặc database dump/archive | Cypher/CSV, công cụ export logic được hỗ trợ | Edition/version, cluster, relationship, constraint và identity |

Một chiến lược thường dùng là **native/physical backup cho disaster recovery**, cùng **logical export cho nhu cầu chuyển đổi/chọn lọc dữ liệu**. Nhưng kết luận chỉ có giá trị khi các bài restore thử đã đạt RPO/RTO và kiểm chứng mức nhất quán cần thiết.

## 11. Vai trò của Java: xuất dữ liệu chọn lọc và đối soát

Driver Java phục vụ truy vấn/ghi dữ liệu, nhưng **không mặc nhiên thay thế công cụ sao lưu native**. Nếu nghiệp vụ cần export một tập document theo tenant, Java có thể tạo file logic; file này cần được gắn nhãn là **export**, không tự nhận là full backup.

Ví dụ export MongoDB sang **JSON Lines** với Extended JSON để biểu diễn rõ kiểu BSON:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import org.bson.json.JsonMode;
import org.bson.json.JsonWriterSettings;

import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// orders: MongoCollection<Document> đã được khởi tạo.
// Chỉ xuất một tập con nghiệp vụ phục vụ di chuyển dữ liệu.
JsonWriterSettings jsonSettings = JsonWriterSettings.builder()
    .outputMode(JsonMode.EXTENDED)
    .build();

Path target = Path.of("orders-export.jsonl");
try (BufferedWriter writer =
         Files.newBufferedWriter(target, StandardCharsets.UTF_8);
     MongoCursor<Document> cursor =
         orders.find(eq("tenantId", "tenant-demo"))
             .sort(ascending("_id"))
             .batchSize(500)
             .iterator()) {

    while (cursor.hasNext()) {
        writer.write(cursor.next().toJson(jsonSettings));
        writer.newLine();
    }
}
```

Giới hạn của ví dụ:

- Cursor chạy trong lúc ghi thay đổi **không phải snapshot**; có thể xuất dữ liệu qua nhiều thời điểm.
- Export chỉ gồm document theo tenant; không có index, collection validator, quyền, cấu hình cluster hay các collection liên quan.
- JSON Lines chứa dữ liệu nhạy cảm nếu document có thông tin người dùng; phải xử lý mã hóa, ACL và retention.
- Không có checkpoint, checksum manifest, retry/resume hoặc xác minh độ đầy đủ. Với dataset lớn, phải thiết kế batch, bộ nhớ, timeout, retry và điểm tiếp tục không trùng.
- Import Extended JSON cần parser nhận đúng kiểu và schema; không tự động import được như một snapshot engine-native.
- File write thành công chưa chứng minh có thể restore; cần thử bằng code import/truy vấn độc lập.

Nếu Java cần xuất nhiều collection theo cùng một nghiệp vụ, hãy chọn **snapshot/transaction strategy** phù hợp và lưu **manifest** chứa phạm vi, filter, time window, row count và checksum. Chỉ lưu timestamp tạo file là chưa đủ để chứng minh tính nhất quán.

### 11.1. Đối soát có ý nghĩa sau restore

Định nghĩa một nhóm phép kiểm tra quan trọng hơn `PING`:

```text
assert database_connects()
assert required_schema_and_indexes_exist()
assert countByTenant("tenant-demo") == expected_count
assert noDuplicateBusinessKey("orderId")
assert representativeReadQueriesReturnExpectedResults()
assert canCreateAndReadIsolatedTestOrder()
assert graphRelationshipsHaveRequiredEndpoints()
assert consistencyAndTTLBehaviorMatchContract()
```

Đây là **pseudocode** của kế hoạch verification. Các assertion thực tế được triển khai bằng driver và công cụ của từng database, chạy trong môi trường khôi phục được cô lập. Các phép ghi thử phải dùng dữ liệu test và được cleanup an toàn.

## 12. Hệ thống nhiều kho dữ liệu: bảo vệ mối quan hệ giữa chúng

Giả sử luồng Java:

```mermaid
sequenceDiagram
    participant API as Java Order Service
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j
    API->>M: Ghi đơn hàng gốc
    API->>C: Ghi lịch sử trạng thái / event
    API->>R: Cập nhật cache tra cứu
    API->>N: Cập nhật quan hệ gợi ý
```

Nếu MongoDB khôi phục đến 10:00, Cassandra đến 10:05, Redis đến 09:55 và Neo4j đến 10:10, cả bốn bản sao có thể **hợp lệ riêng lẻ** nhưng các view không tương ứng nhau.

Để quyết định đúng:

1. Chọn **source of truth** cho mỗi loại dữ liệu; ví dụ MongoDB giữ đơn hàng, Cassandra giữ event history, Redis/Neo4j là read model có thể tái tạo.
2. Định nghĩa mốc phục hồi nghiệp vụ bằng **event ID, transaction ID, sequence hoặc watermark** có thể so sánh giữa các store, nếu kiến trúc đã có.
3. Với dữ liệu phái sinh, cân nhắc **rebuild/replay** từ nguồn chuẩn thay vì restore một bản snapshot không đồng bộ.
4. Dùng outbox/CDC có thể kiểm soát checkpoint và idempotency để áp dụng lại các event còn thiếu.
5. Đưa dữ liệu từ backup qua **validation và reconciliation** trước khi mở ghi bình thường.
6. Ghi rõ phần dữ liệu **không thể bảo đảm atomic** giữa nhiều store nếu chưa có giao thức giao dịch liên hệ tương ứng.

**Không có giao dịch phân tán xuyên các hệ NoSQL chỉ vì chúng cùng được gọi trong một Java method.** Kế hoạch khôi phục cần chấp nhận và xử lý khả năng một bước đã ghi thành công còn bước tiếp theo chưa chạy.

## 13. Quy trình backup và restore kiểm chứng được

### 13.1. Trước khi sao lưu

- Ghi tên database/cluster, topology, edition/version, dung lượng thực, cơ chế replication và consistency.
- Xác định RPO/RTO cho từng chức năng và cách xử lý dữ liệu phái sinh.
- Chọn giải pháp native/physical hoặc export logic theo đúng mục tiêu.
- Ghi mốc dữ liệu có ý nghĩa: log position, checkpoint, last event ID hoặc mốc snapshot được công cụ hỗ trợ.
- Chuẩn bị không gian lưu, quyền hạn tối thiểu, khóa mã hóa, retention và vị trí kho backup ngoài failure domain nguồn.

### 13.2. Tạo và kiểm tra artifact

Mỗi job nên tạo **manifest** riêng:

```yaml
backupId: orders-20261129-0001
source:
  database: orders
  engine: mongodb
  version: "example-version"
  topology: replica-set
method: bson-logical-dump
scope:
  collections:
    - orders
    - order_events
startedAtUtc: "2026-11-29T00:00:00Z"
finishedAtUtc: "2026-11-29T00:04:00Z"
consistentPoint: "not-guaranteed-by-this-example"
artifact:
  file: orders.archive.gz
  checksumAlgorithm: sha256
  checksum: "<computed-at-backup-time>"
verification:
  restoreTest: pending
```

Manifest trên **chỉ là ví dụ dữ liệu**, không phải metadata do `mongodump` tự sinh, và giá trị `checksum` phải được tính thật ở hệ thống triển khai. Trường `consistentPoint` tuyệt đối không được tự điền "transactionally consistent" nếu không có cơ chế hỗ trợ.

Sau khi backup:

1. Kiểm tra job kết thúc thành công và kích thước artifact nằm trong ngưỡng hợp lý.
2. Tính checksum/checksum theo từng phần và đối chiếu khi chuyển sang kho khác.
3. Kiểm tra manifest đầy đủ, không lộ credential/secret trong log.
4. Giữ nhiều thế hệ backup phù hợp với retention; kiểm tra khả năng chống xóa sửa nhầm (immutable/object lock khi được hỗ trợ).
5. Gắn báo động nếu backup trễ, dung lượng bất thường, log chain bị hở hoặc chưa có bản restore thử thành công gần đây.

**Checksum chỉ phát hiện file thay đổi/lỗi lưu trữ**, không chứng minh database sau restore đúng nội dung nghiệp vụ.

### 13.3. Khôi phục trên môi trường cô lập

1. Tạo môi trường trống phù hợp phiên bản/edition và topology theo quy trình của database.
2. Khôi phục schema/config/roles đúng thứ tự và nguyên tắc quyền hạn tối thiểu.
3. Restore dữ liệu, replay log/PITR nếu được hỗ trợ và được yêu cầu.
4. Rebuild index/constraint hoặc kiểm chứng metadata có sẵn.
5. Chạy kiểm tra checksum, count theo nhóm, khóa duy nhất, TTL và test đọc/ghi đại diện.
6. Kiểm tra các dịch vụ Java kết nối, transaction/consistency, cache rebuild hoặc event replay.
7. Đo thời gian từ bắt đầu đến **API đáp ứng SLO**; con số này mới phản ánh RTO thực nghiệm.

Không khôi phục đè lên môi trường production chỉ để kiểm tra backup. Kiểm tra bằng database độc lập giúp phát hiện lỗi mà không ảnh hưởng hệ đang phục vụ.

### 13.4. Khi sự cố thật xảy ra

Trong runbook cần có người chịu trách nhiệm, quyết định đóng băng ghi, cách chặn clients cũ, điểm phục hồi được phê duyệt, cách chuyển DNS/connection string, rollback/rollforward và điều kiện mở traffic. Cần nhận biết **split-brain ở cấp ứng dụng**: không để client ghi vào cả cụm cũ và cụm phục hồi khi chưa có kế hoạch hòa giải dữ liệu.

## 14. Các giới hạn phổ biến và cách phát hiện

| Sai lầm | Hậu quả | Kiểm tra hoặc khắc phục |
|---|---|---|
| Dùng file logical export để tuyên bố có full disaster-recovery backup | Thiếu schema, index, quyền, log hoặc một phần dữ liệu | Kiểm tra scope/manifest, restore toàn bộ ứng dụng |
| Copy data directory khi DB đang ghi | File và journal có thể không đồng bộ | Dùng cơ chế snapshot/backup được engine hỗ trợ |
| Chỉ backup một Redis Cluster node | Mất dữ liệu của các hash slot khác | Kiểm chứng phạm vi slot và bộ artifact toàn cluster |
| Chỉ chạy `nodetool snapshot` trên một Cassandra node | Không thể kết luận có đủ dữ liệu để khôi phục cluster | Lập kế hoạch theo node/replica/topology |
| Coi `neo4j-admin database dump` là CSV portable | Không hiểu đúng định dạng/archive native | Chọn CSV/Cypher khi cần export logic |
| Coi `mongodump` là file WiredTiger copy | Chọn sai công cụ/giới hạn tương thích | Phân biệt BSON logical dump với storage snapshot |
| Xuất CSV mà bỏ TTL/timestamp/tombstone | Restore làm đổi semantics dữ liệu | Đối chiếu thời hạn và lịch sử ghi, chọn format phù hợp |
| Không bảo vệ backup bằng mã hóa, IAM và retention | Rò rỉ hoặc mất khả năng phục hồi khi bị tấn công | Kho độc lập, encryption, least privilege, immutable retention |
| Không có đầy đủ log cho PITR | Không khôi phục đến mốc yêu cầu | Kiểm tra chuỗi log bằng restore rehearsal |
| Chỉ kiểm tra backup job "SUCCESS" | File có nhưng không mở được hoặc thiếu dữ liệu | Restore drill định kỳ và test từ Java |
| Restore xong chỉ kiểm tra `PING` | Lỗi index/quyền/consistency bị bỏ sót | Kiểm thử endpoint và bất biến nghiệp vụ |
| Khôi phục vào topology khác không có kế hoạch | Mismatch shard, token/replica hoặc routing | Phân tích compatibility và test chuyển đổi |
| Một store được restore mới hơn source of truth | Cache/graph hiện trạng thái chưa tồn tại ở nguồn | Rebuild/reconcile từ nguồn chuẩn và event sequence |

## 15. Chọn phương án theo tình huống

| Tình huống | Phương án bắt đầu đánh giá | Điều bắt buộc xác minh |
|---|---|---|
| MongoDB nhiều TB, yêu cầu RTO ngắn | Native/managed snapshot + PITR nếu hỗ trợ | Tốc độ restore thực tế, shard consistency, oplog coverage |
| Export 10.000 document phục vụ đối tác | Logical BSON/JSON/CSV theo schema hợp đồng | Mask dữ liệu, kiểu BSON, quyền, đối soát record |
| Redis làm cache có thể tái tạo | Rebuild từ nguồn chuẩn, có thể không cần full backup | Thời gian cache warm-up và tải đột biến |
| Redis giữ dữ liệu nghiệp vụ quan trọng | RDB/AOF đúng cấu hình, backup toàn topology | RPO thực tế, TTL, durability, cluster slot |
| Cassandra lưu lịch sử ghi lớn | Snapshot SSTable + log/incremental strategy | Schema, topology, replica, PITR và thời gian restore |
| Di chuyển một tập dữ liệu Cassandra | Logical unload/import có kiểm soát | Partition ranges, paging, TTL/writetime, consistency |
| Cần phục hồi toàn bộ Neo4j nhanh | Native database backup/dump phù hợp edition/version | Cấu trúc graph, metadata, indexes, restore compatibility |
| Chỉ chuyển graph sang môi trường phân tích | Cypher/CSV logic | Node/relationship identity, constraints, kiểu thuộc tính |
| Nhiều database phục vụ một nghiệp vụ | Kết hợp backup gốc + event/rebuild reconciliation | Mốc ứng dụng nhất quán, outbox/CDC, chống ghi trùng |

Không chọn chỉ vì “file nhỏ” hoặc “lệnh chạy nhanh”. Cần tính **chi phí toàn chu kỳ**: backup, chuyển lưu trữ, retention, kiểm chứng, restore, rebuild, downtime và vận hành khi có lỗi.

## 16. Bài thực hành: thiết kế chiến lược cho Order Service

**Bối cảnh:** Một ứng dụng Java sử dụng MongoDB làm nguồn dữ liệu đơn hàng; Redis lưu cache sản phẩm; Cassandra lưu sự kiện thay đổi trạng thái; Neo4j lưu graph quan hệ mua hàng. MongoDB có đơn hàng với `orderId` duy nhất và `createdAt`; mỗi sự kiện có `eventId` bất biến.

Yêu cầu nghiệp vụ minh họa:

- Đơn hàng: RPO không quá 5 phút, RTO tối đa 45 phút.
- Lịch sử sự kiện: không mất các event đã xác nhận theo chính sách riêng.
- Cache Redis và graph gợi ý: có thể tái tạo lại trong tối đa 2 giờ.
- Không để cùng `orderId` được khôi phục thành hai đơn hàng khác nhau.

### 16.1. Thiết kế

1. Xác định source of truth và thứ tự khôi phục: MongoDB, Cassandra event history, Redis cache, Neo4j graph.
2. Chọn backup native và log phù hợp cho dữ liệu gốc; logical export để chuyển dataset chọn lọc khi có yêu cầu.
3. Viết manifest chứa version, topology, phạm vi, thời điểm, mốc log/event, checksum và restore test.
4. Đặt lịch backup và thời hạn giữ backup đáp ứng RPO; chỉ ra tại sao snapshot định kỳ đơn thuần có thể không đủ 5 phút.
5. Thiết kế khôi phục Redis/Neo4j từ source of truth và replay event có deduplication.
6. Xác định phép thử Java sau restore: truy vấn đơn hàng theo ID, kiểm tra unique, event ID, thao tác ghi thử và latency.

### 16.2. Thực nghiệm

Tạo một môi trường test có tối thiểu 100.000 đơn hàng, nhiều status/event và một số document chứa kiểu `Date`, `ObjectId`, `Decimal128`. Với từng chiến lược:

1. Chụp backup, ghi mốc và checksum.
2. Ghi thêm 10 đơn mới sau snapshot, đổi trạng thái 5 đơn, xóa có kiểm soát 2 đơn.
3. Khôi phục vào cụm test độc lập ở mốc xác định.
4. Dùng API Java và truy vấn trực tiếp đối chiếu tập `orderId`, event ID, status và index/constraint.
5. Đo thời gian phát hiện, chuẩn bị, restore, index rebuild và mở lại API; tính RPO/RTO **thực tế**.
6. Đối với logical export, ghi rõ trường nào không thể phục hồi được (schema/index/TTL/log/metadata) và bổ sung quy trình nếu cần.

### 16.3. Câu hỏi phân tích

- Vì sao `mongoexport` có đủ 100.000 dòng vẫn chưa đủ chứng minh full restore?
- Nếu Redis đang dùng multi-part AOF, backup một file AOF base có đầy đủ ghi gần nhất không?
- Vì sao snapshot Cassandra từ hai replica ở hai thời điểm khác nhau chưa bảo đảm một mốc giao dịch của toàn cluster?
- Nếu graph Neo4j được rebuild, internal ID thay đổi có làm hỏng liên kết từ Java không? Thiết kế khóa nào giúp tránh lỗi?
- Khi MongoDB khôi phục về 10:00 nhưng Cassandra chứa event đến 10:02, làm thế nào đối soát mà không áp dụng cùng event hai lần?
- Nếu job báo SUCCESS nhưng restore mất 3 giờ so với RTO 45 phút, chiến lược có đạt yêu cầu không?

**Tiêu chí nghiệm thu:** Có runbook, manifest, backup artifacts, môi trường restore cô lập, kết quả đối soát và số đo RPO/RTO. Việc chọn physical/native hay logical phải được giải thích dựa trên khả năng khôi phục **đúng dữ liệu và đúng thời hạn**, không dựa trên tên công cụ.

## 17. Checklist trước khi đưa vào vận hành

- [ ] Đã phân biệt mục tiêu disaster recovery với export/migration.
- [ ] RPO, RTO và phạm vi dữ liệu được xác nhận cho từng chức năng.
- [ ] Cơ chế consistency khi backup có ghi đồng thời được mô tả chính xác.
- [ ] Đã đánh giá replication, topology, shard/slot/partition và metadata cần giữ.
- [ ] Schema, index, constraint, user/role, TTL và transaction log có kế hoạch riêng.
- [ ] Phiên bản database/edition/driver và định dạng backup tương thích với đích restore.
- [ ] Backup nằm ngoài failure domain, được mã hóa, phân quyền và có retention.
- [ ] Có checksum/manifest, cảnh báo khi job lỗi hoặc chuỗi log bị hở.
- [ ] Có runbook restore, cutover và tránh ghi song song vào hai cụm.
- [ ] Restore drill chạy định kỳ trên môi trường cô lập và có bản ghi kết quả.
- [ ] Có kiểm chứng business ID, quan hệ dữ liệu, dữ liệu kiểu đặc thù và Java API.
- [ ] Đã đo thời gian phục hồi đến khi endpoint thực sự đáp ứng hợp đồng.
- [ ] Phần derived data (cache, graph/read model) có cơ chế rebuild/reconcile rõ.
- [ ] Kết luận không tuyên bố snapshot nhất quán hoặc PITR khi chưa có bằng chứng.

## 18. Ghi nhớ

**Sao lưu vật lý/native** thường có ưu thế khi cần đưa một database lớn trở lại hoạt động theo cơ chế lưu trữ gốc; **xuất logic** thuận lợi khi cần lọc, chuyển đổi hoặc di chuyển dữ liệu theo schema. Cả hai đều có thể thất bại nếu không xử lý tính nhất quán, log, metadata, topology hoặc compatibility.

Với ứng dụng Java sử dụng MongoDB, Redis, Cassandra và Neo4j, hãy thiết kế kế hoạch theo **RPO/RTO, source of truth và bất biến nghiệp vụ**, rồi chứng minh bằng một lần khôi phục thật trong môi trường cô lập. Chỉ khi đó file sao lưu mới mang lại giá trị phục hồi có thể kiểm chứng.
