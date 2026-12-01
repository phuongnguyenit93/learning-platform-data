# Giữ tính tương thích khi phiên bản cũ và mới dùng chung dữ liệu

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao trong **rolling deployment**, blue/green, canary và rollback, các tiến trình V1/V2 có thể **đồng thời đọc/ghi một nguồn dữ liệu**, dù mỗi container là một instance độc lập.
- Phân biệt **tương thích đọc**, **tương thích ghi**, **tương thích schema**, **tương thích giao thức** và **tương thích ngữ nghĩa** của dữ liệu.
- Thiết kế **compatibility matrix** cho cặp reader/writer V1, V2 và xác định điều kiện để rollback an toàn.
- Áp dụng quy trình **expand → migrate/backfill → switch traffic → contract** cho database schema, API/event contracts và file formats.
- Phân tích lợi ích/rủi ro của **dual-read**, **dual-write**, ưu tiên nguồn dữ liệu, đồng bộ hai trường và ghi từ client cũ trong giai đoạn chuyển đổi.
- Quản trị thay đổi với **nullable/default columns**, constraints, indexes, schema migrations, locks, backfill có checkpoint và feature flags.
- Xử lý rủi ro với JSON/Protobuf events, queue consumers, session/cache formats, idempotency và concurrency giữa nhiều container versions.
- Phân biệt **named volume/bind mount** với tính nhất quán dữ liệu: Docker mount cùng một đường dẫn không đồng nghĩa database có thể chạy nhiều writers hay shared filesystem hỗ trợ locking.
- Xây dựng release gate bằng contract tests, mixed-version tests, data integrity checks, monitoring, rollout stages và rollback drills.
- Thực hành trên **Docker Compose + Python SQLite**: tạo schema V1, mở rộng schema để V1/V2 cùng đọc/ghi, chạy giả lập traffic xen kẽ, rollback image V1 và kiểm tra dữ liệu vẫn truy cập được.
- Nhận biết giới hạn của `docker compose up`, `docker service rollback` và restore từ backup: **rollback container/image không tự undo database migration hoặc các thay đổi đã ghi**.
- Lập runbook xử lý sự cố schema incompatibility với kế hoạch bảo toàn dữ liệu, một writer phù hợp, backup và quyết định roll forward/rollback.

## 1. Bối cảnh: một deployment thường có giai đoạn trộn phiên bản

Giả sử dịch vụ `order-api` hiện chạy V1 với 6 replicas. CI triển khai V2 theo từng nhóm nhỏ:

~~~text
Trước rollout: V1 V1 V1 V1 V1 V1
Batch 1:       V2 V1 V1 V1 V1 V1
Batch 2:       V2 V2 V1 V1 V1 V1
Batch 3:       V2 V2 V2 V1 V1 V1
...
Sau rollout:   V2 V2 V2 V2 V2 V2
~~~

Tất cả instances có thể kết nối tới **cùng database**, Redis, object storage hoặc message broker. Trong khoảng thời gian trộn, V1 và V2 **không cùng một thời điểm được cập nhật về mặt logic**.

Nếu V2 ghi một cấu trúc mà V1 không đọc được, khách hàng có thể gặp lỗi **ngay trong một rollout đang diễn ra**, trước khi toàn bộ replicas được nâng cấp.

### Tình huống rollback

~~~text
V2 deploy -> thay schema dữ liệu -> xuất hiện bug -> Docker rollback image V1
                                                       |
                                                       v
                                             V1 phải đọc được
                                             dữ liệu do V2 đã ghi
~~~

**Điểm cốt lõi:** Muốn rollback có ý nghĩa, không chỉ cần **image V1 còn trong registry**; cần cả **dữ liệu hiện tại vẫn nằm trong miền mà V1 hiểu được**.

## 2. “Dùng chung dữ liệu” có nhiều nghĩa

| Nguồn dữ liệu dùng chung | Ví dụ | Mối nguy khi V1/V2 trộn |
| --- | --- | --- |
| **Relational database** | PostgreSQL, MySQL, SQLite lab. | Đổi schema/constraint/type làm SQL cũ lỗi; migration lock. |
| **Document database** | MongoDB documents có fields mới. | Reader cũ parse JSON document không hiểu field/enum. |
| **Event stream** | Kafka topic, outbox events. | Consumer cũ gặp event type/version mới; replay log cũ. |
| **Job queue** | Worker V1/V2 nhận cùng queue. | Job payload mới, duplicate processing, idempotency. |
| **Shared files/volume** | CSV/JSON files, PDFs, file-based state. | V2 viết format khác, V1 parse lỗi; file locking/race. |
| **Cache** | Redis keys, serialized sessions. | V2 ghi value mới nhưng V1 lấy cùng key. |
| **Object storage** | Object keys và metadata. | V1 không hiểu schema mới hoặc xóa nhầm. |
| **Network API** | V1/V2 gọi cùng downstream. | Contract request/response thay đổi. |

Docker image, container, overlay network, named volume và Compose là **cơ chế triển khai**. Tương thích dữ liệu phụ thuộc **hợp đồng dữ liệu/ứng dụng** trên những thành phần đó; Docker không tự kiểm chứng mọi migration.

## 3. Bốn chiều tương thích phải kiểm tra

Một deployment an toàn cần nhiều hơn “JSON parse không lỗi”.

| Chiều tương thích | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Đọc (read)** | V1 đọc được dữ liệu do V2 tạo không? V2 đọc được dữ liệu V1 không? | V2 ghi enum mới `PAUSED`, V1 chỉ hiểu `NEW`/`DONE`. |
| **Ghi (write)** | Các writer có duy trì những fields mà reader khác cần không? | V2 ngừng ghi cột `name` trong khi V1 vẫn đọc. |
| **Schema/interface** | Column, field type, nullability, constraint, serialization có tương thích không? | Rename/drop column khiến SQL cũ báo lỗi. |
| **Ngữ nghĩa (semantic)** | Cùng một field có còn cùng ý nghĩa nghiệp vụ không? | `amount` trước là VND, sau là cents nhưng type vẫn integer. |

Một bản V2 **đọc** được records V1 không tự có nghĩa records **V2 ghi** sẽ đọc được bởi V1.

### Ví dụ semantic incompatibility

~~~json
{"amount": 100000, "currency": "VND"}
~~~

Nếu V2 quyết định `amount` là đơn vị nhỏ hơn hoặc thay quy ước rounding mà không đổi hợp đồng, dữ liệu vẫn là số nguyên nhưng người đọc có thể tính sai. **Không được coi “schema valid” là đủ bảo đảm an toàn nghiệp vụ.**

## 4. Backward compatibility và forward compatibility

Các thuật ngữ được dùng khác nhau giữa hệ sinh thái, nên hãy xác định **reader/writer** khi phát biểu:

- **Backward-readable:** Reader mới V2 có thể xử lý dữ liệu V1 đã lưu.
- **Forward-readable:** Reader cũ V1 có thể xử lý dữ liệu do V2 tạo theo chính sách hỗ trợ.
- **Write compatibility:** Writer của mỗi version duy trì dữ liệu mà các reader còn tồn tại cần.
- **Bidirectional mixed-version compatibility:** Các cặp V1/V2 đọc-ghi cần thiết đều hoạt động trong khoảng overlap.

### Ma trận tương thích

| Writer tạo dữ liệu | Reader V1 | Reader V2 |
| --- | --- | --- |
| **Writer V1** | Phải PASS (baseline). | Phải PASS để rollout V2 đọc dữ liệu cũ. |
| **Writer V2** | **Phải PASS** trong overlap/rollback window. | Phải PASS cho chức năng mới. |

Nếu ô **Writer V2 → Reader V1** thất bại, tự động rollback về V1 sau khi V2 ghi dữ liệu mới có thể làm service “rollback thành công” nhưng **nghiệp vụ vẫn lỗi**.

### Không nhất thiết mọi tổ hợp được phép

Một tổ chức có thể chọn **đóng cửa sổ rollback** sau khi hoàn tất migration phá vỡ tương thích. Khi đó phải ghi rõ rằng rollback V1 **không còn an toàn**, và dùng roll-forward hoặc recovery plan khác. Không ngầm hứa rollback vô hạn.

## 5. Dòng thời gian của một release có dữ liệu dùng chung

~~~mermaid
flowchart LR
    PRE["V1 only<br/>schema S1"] --> EX["Expand schema<br/>S1 + fields optional"]
    EX --> MIX["Mixed V1/V2<br/>both read and write"]
    MIX --> BACK["Backfill data<br/>idempotent, measured"]
    BACK --> CUT["Switch reads and writers<br/>feature flags/gates"]
    CUT --> VERIFY["Prove no V1 consumers<br/>rollback window closed"]
    VERIFY --> CONTRACT["Contract schema<br/>remove legacy fields"]
~~~

**Expand** và **contract** thường thuộc **hai releases hoặc hai giai đoạn tách biệt**. Tách chúng giúp:

- V1 vẫn chạy được khi schema được mở rộng.
- V2 có thời gian đọc/ghi một cách tương thích.
- Việc backfill chạy với kiểm soát tốc độ, không làm nghẽn DB.
- Khi phát hiện bug V2, có thể rollback app mà chưa phá schema V1 cần.
- Chỉ xóa fields cũ khi toàn bộ readers/writers còn phụ thuộc đã được loại bỏ.

Đây là tư duy **expand–migrate–contract**, không phải một tùy chọn Docker tự động.

## 6. Vì sao “đổi schema và đổi app trong cùng deploy” nguy hiểm?

Giả sử V1 truy vấn:

~~~sql
SELECT id, customer_name FROM orders;
~~~

V2 đổi tên cột:

~~~sql
ALTER TABLE orders RENAME COLUMN customer_name TO buyer_name;
~~~

Nếu câu lệnh schema chạy **trước khi tất cả V1 ngừng hoạt động**, V1 sẽ gặp lỗi truy vấn. Nếu đổi ngược schema trong lúc V2 đã chạy, V2 có thể lỗi. Rollback image sẽ không tự hoàn tác DDL.

### Cách mở rộng tương thích hơn

1. Thêm `buyer_name` dưới dạng **nullable** hoặc với default an toàn, chưa xóa `customer_name`.
2. Giữ dữ liệu cần cho V1 ở `customer_name` khi V1 còn tồn tại.
3. Cho V2 biết đọc cả fields theo một quy tắc nhất quán.
4. Backfill dữ liệu cũ bằng batch có checkpoint.
5. Kiểm chứng tất cả writers/readers chuyển sang contract mới.
6. Chỉ sau đó mới xóa/rename cột cũ ở **contract phase**.

**Không có một SQL script chung an toàn cho mọi database engine**. Locking/DDL/concurrency/constraint semantics khác PostgreSQL, MySQL, SQLite và các version.

## 7. Các thay đổi schema thường tương thích hơn

| Thay đổi | Mức rủi ro tương thích | Điều kiện |
| --- | --- | --- |
| Thêm cột nullable | Thường thấp. | Reader dùng explicit columns; không phụ thuộc `SELECT *`/mapping vị trí. |
| Thêm cột có default | Thường thấp đến trung bình. | Default và migration không gây lock/rewrite không chấp nhận. |
| Thêm bảng mới | Thường thấp. | Không thay dữ liệu/contract hiện hữu. |
| Thêm index | Có thể hỗ trợ, nhưng vận hành cần xem locking/time. | Dùng phương án online/concurrent theo DB. |
| Thêm giá trị enum | Có thể **phá** V1 dù schema ít thay. | V1 biết xử lý unknown value. |
| Thay nullable → NOT NULL | Có thể phá writer cũ. | Mọi writer cung cấp field/DB default và đã backfill. |
| Đổi kiểu dữ liệu | Rủi ro cao. | Cần migration và đọc/ghi chuyển tiếp. |
| Xóa/rename cột | Rủi ro cao. | Đã chắc không còn V1 readers/writers cần cột đó. |
| Đổi ý nghĩa field | Rủi ro rất cao dù type giữ nguyên. | Versioned contract, migration có chứng cứ. |

**Thêm cột không hoàn toàn “free”:** Một ORM mapping theo vị trí, trigger, raw SQL `INSERT INTO t VALUES (...)` hoặc serializer `SELECT *` có thể bị ảnh hưởng. Viết SQL liệt kê **cột tường minh** để tăng khả năng tiến hóa schema.

## 8. Đặt default và nullable để không làm hỏng writer cũ

Một V1 writer có thể chạy:

~~~sql
INSERT INTO orders (id, customer_name) VALUES (?, ?);
~~~

Nếu V2 migration thêm:

~~~sql
ALTER TABLE orders ADD COLUMN customer_note TEXT NULL;
~~~

V1 vẫn chèn được record khi `customer_note` nullable. V2 đọc field này và xem `NULL` theo nghĩa “chưa có ghi chú”.

Ngược lại, nếu thêm cột:

~~~sql
-- Phản ví dụ khi V1 không biết trường bắt buộc mới:
ALTER TABLE orders ADD COLUMN customer_note TEXT NOT NULL;
~~~

Tùy DB/DDL, câu lệnh có thể bị từ chối, hoặc nếu tồn tại schema mà không có default thì V1 writer có thể fail vì không đưa giá trị bắt buộc. **Đừng bổ sung NOT NULL/constraint mới khi còn writers cũ chưa tuân thủ.**

### Default không phải luôn là một giá trị nghiệp vụ hợp lệ

Đặt `''`, `0`, `UNKNOWN` chỉ để migration chạy không có nghĩa default đó đúng nghiệp vụ. Cần phân biệt `NULL` = chưa xác định và dữ liệu có nghĩa thực.

## 9. Cẩn trọng với `SELECT *` và positional mapping

Code cũ:

~~~python
row = cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
order_id, customer_name = row
~~~

Sau `ADD COLUMN customer_note`, bản ghi có **ba cột** → unpack hai biến lỗi, dù SQL query vẫn thực thi.

Code chịu mở rộng schema tốt hơn:

~~~python
row = cursor.execute(
    "SELECT id, customer_name FROM orders WHERE id = ?",
    (order_id,),
).fetchone()
~~~

Với writers:

~~~sql
-- Tốt hơn đối với cột có thể thêm:
INSERT INTO orders (id, customer_name) VALUES (?, ?);
~~~

Không dùng `INSERT INTO orders VALUES (?, ?)` nếu bảng có thể mở rộng. Trong ORM, kiểm tra cách mapping entities/auto-generated SQL xử lý unknown columns và migrations.

## 10. Đổi tên field: dual-read không đồng nghĩa dual-write là đủ

Giả sử V1 dùng cột `name`; V2 muốn chuyển sang `display_name`.

### Các giai đoạn

~~~text
S1: name
S2 expanded: name + display_name
V1 readers/writers: dùng name
V2 readers:         dùng giá trị tương thích theo quy tắc cụ thể
V2 writers:         ghi name và display_name trong một transaction
S3 contract:        bỏ name sau khi không còn V1
~~~

Một câu lệnh V2 có thể:

~~~sql
UPDATE users
SET name = :new_name, display_name = :new_name
WHERE id = :id;
~~~

**Nhưng vẫn còn bẫy:** V1 tiếp tục ghi **chỉ `name`** trong khi `display_name` có giá trị cũ → hai cột bị lệch. V2 đọc `COALESCE(display_name, name)` sẽ ưu tiên giá trị stale.

### Ba phương án tùy hệ thống

1. **Giữ `name` là nguồn sự thật trong overlap**; V2 vẫn đọc `name`, chỉ ghi song song `display_name`, backfill/đổi source of truth sau khi V1 retired.
2. **DB trigger/central writer** đồng bộ hai fields cho mọi writer, nhưng phải kiểm chứng latency, locking, recursion và migration ownership.
3. **Chuyển đổi theo stage**: V1 retire trước, backfill lại giá trị cuối cùng, sau đó bật V2 đọc `display_name`. Có gate ngăn V1 quay lại.

**Không đặt dual-read theo thứ tự ưu tiên ngẫu nhiên.** Phải xác định source of truth, conflict resolution và behavior của **old writer**.

## 11. Dual-write có nguy cơ partial success

Nếu V2 cập nhật hai nguồn dữ liệu khác nhau:

~~~text
Write database A -> thành công
Write cache/event store B -> thất bại
~~~

Thì không có một transaction ACID chung chỉ nhờ hai lời gọi API. Cần thiết kế:

- Cùng database: transaction duy nhất cho các cột/bảng khi có thể.
- Khác services/queues: transactional outbox, idempotent consumers, retry và compensation.
- Có reconciliation job để phát hiện và sửa divergence.
- Có metrics `dual_write_failure`/outbox lag để biết quá trình migration đang mất đồng bộ.
- Chỉ chuyển reader sang nguồn mới khi dữ liệu có bằng chứng đạt tính đầy đủ.

**Không gọi hai thao tác ghi tuần tự là “atomic dual-write”.** Phải có transaction/consistency model được chứng minh.

## 12. Backfill: chuyển dữ liệu cũ mà vẫn tiếp tục phục vụ

Backfill là quá trình biến đổi hoặc bổ sung dữ liệu đã lưu theo schema mới, ví dụ:

~~~sql
-- Ý tưởng, không phải script chạy nguyên xi trên production.
UPDATE users
SET display_name = name
WHERE display_name IS NULL;
~~~

Với bảng nhỏ, cách đơn giản có thể phù hợp. Với hàng chục triệu records và V1 writer vẫn ghi:

- Một transaction lớn có thể giữ lock/làm WAL hoặc replication lag tăng.
- Nếu V1 cập nhật `name` trong lúc backfill, `display_name` có thể stale.
- Retry không được ghi đè thay đổi mới hợp lệ.
- Backfill phải có checkpoint, batch sizing, bounded retries và idempotency.

### Quy trình an toàn hơn

1. Chụp baseline data quality/count và có backup/snapshot nhất quán.
2. Chạy từng batch theo primary-key/keyset pagination, không dựa vô hạn vào OFFSET.
3. Cập nhật theo precondition/cas/version hoặc quy tắc authority rõ.
4. Ghi metrics processed/errors/lag và có pause/resume.
5. Khi old writers đã nghỉ, chạy reconciliation cuối và xác nhận invariant.
6. Chỉ chuyển read authority sau khi đạt quality gates.

**Không thiết kế migration xóa dữ liệu cũ ngay trong lúc còn đọc cả hai bản.**

## 13. Contract phase: bước nguy hiểm nhất nếu rollback còn cần V1

`Contract` nghĩa là loại bỏ cấu trúc cũ:

- Drop `name` hoặc rename thành `display_name` duy nhất.
- Xóa cột/bảng tương thích ngược.
- Loại bỏ parsing cho event version cũ.
- Thay format file làm tool cũ không đọc được.
- Thay tên Redis key/session namespace và xóa keys cũ.

**Điều kiện trước contract** không chỉ là “V2 deploy đã xong”:

- Không còn V1 replicas, background workers, batch jobs, scheduled tasks, cron cũ.
- Queue/replay log không còn messages dùng schema/consumer V1 trong phạm vi retention.
- Có bằng chứng không còn clients cũ trên mobile/third-party khi schema/client ảnh hưởng.
- Đã đóng hoặc thay đổi chính sách rollback V1; image retention và runbook phản ánh điều đó.
- Đã kiểm tra dữ liệu mới đầy đủ, reconciled và có backup/restore test.

Nếu một V1 job đang tạm ngừng một tuần và sau đó được bật lại, nó có thể **phá logic mới** dù rollout V2 ban đầu rất ổn.

## 14. Versioned data contracts: không phải mọi thay đổi đều cần rename

Một thông điệp có thể mang `schema_version` hoặc `event_version`:

~~~json
{
  "event_type": "order.updated",
  "event_version": 1,
  "event_id": "event-42",
  "order_id": "order-7",
  "status": "PAID"
}
~~~

V2 muốn bổ sung field:

~~~json
{
  "event_type": "order.updated",
  "event_version": 1,
  "event_id": "event-43",
  "order_id": "order-7",
  "status": "PAID",
  "delivery_eta": null
}
~~~

Nếu schema V1 **cho phép unknown fields** và không suy diễn `delivery_eta` là bắt buộc, hai records có thể cùng một version hợp đồng. Nhưng nếu V1 parser **reject unknown fields**, ngay cả thay đổi bổ sung cũng phá tương thích.

### Khi nào tăng major/event version?

- Đổi nghĩa status/amount hoặc đơn vị đo.
- Xóa/rename field bắt buộc mà reader cũ cần.
- Thay cấu trúc nested hoặc cardinality phá parser cũ.
- Thay encoding/serializing conventions không thể fallback.

**Không chỉ tăng `event_version` rồi mong consumer cũ tự hiểu.** Phải có routing, parser branch, translator hoặc version-specific topics/queues.

## 15. JSON/Avro/Protobuf: khả năng chịu thêm field phụ thuộc parser

| Định dạng/giao thức | Nguyên tắc nên kiểm tra |
| --- | --- |
| JSON | Reader có ignore unknown fields? Có đòi tất cả known fields phải có? Xử lý `null`/enum mới thế nào? |
| Protobuf | Giữ field numbers, không tái sử dụng số đã xóa, kiểm tra wire type/oneof/presence. |
| Avro | Writer schema/reader schema resolution, default fields, union evolution và schema registry compatibility mode. |
| CSV | Thêm cột có thể phá parser dựa vào vị trí/tổng số cột. |
| XML | XSD/namespace/versioning, xử lý unknown elements. |
| Binary custom | Magic header/version bytes, checksum/length, ability to skip unknown sections. |

### Protobuf caution

Không đổi nghĩa hoặc tái sử dụng cùng field number cho kiểu/ý nghĩa khác. Dùng `reserved` cho field numbers/names đã bỏ khi thích hợp; test trên binary payload thực của các phiên bản.

### JSON enum caution

Một parser cũ có thể chấp nhận unknown fields nhưng **không hiểu unknown enum values**. Ví dụ `status="PAUSED"` cần fallback an toàn hoặc versioned contract; không nên map tùy tiện sang `COMPLETED`.

## 16. Message queue: dữ liệu mới có thể được consumer cũ nhận

Trong rolling update worker:

~~~text
Producer V2 --[job-v2 payload]--> Queue
                                    |
                     +--------------+-----------+
                     |                          |
               Consumer V1                 Consumer V2
~~~

Nếu queue phân phối job theo competing consumers, **bất kỳ worker nào đủ điều kiện có thể nhận job mới**. V1 có thể không parse được message do V2 tạo.

### Chiến lược tương thích

- Giữ message schema chung tương thích cho đến khi V1 consumers nghỉ.
- Đặt `schema_version` và có compatibility handlers.
- Phân queue/topic theo version khi có boundary rõ và routing chính xác.
- Dùng consumer groups/blue-green và traffic switch có drain.
- Test replay cả events cũ lẫn mới; retention có thể dài hơn deployment overlap.

**Đừng tăng queue retry vô hạn khi V1 gặp message không hiểu**. Nó có thể gây poison-message loop, DLQ churn và mất khả năng xử lý những jobs khác.

## 17. Idempotency khi V1/V2 và rollback cùng tham gia xử lý

Khi V2 xử lý job rồi crash trước khi ACK, queue có thể **redeliver** cho V1. Nếu cả hai versions làm side effect hai lần:

- Gửi thông báo hai lần.
- Trừ tiền hai lần.
- Cập nhật cùng bản ghi theo thứ tự sai.
- Ghi audit event duplicate.

### Hợp đồng xử lý an toàn

1. Mỗi business operation có idempotency key ổn định qua retries/versions.
2. DB có unique constraint hoặc transactional inbox/outbox theo business identity.
3. Consumer kiểm tra trạng thái đã xử lý trong **cùng transaction** với data change khi có thể.
4. Các status transitions có preconditions rõ, không chỉ `UPDATE id=?` vô điều kiện.
5. V1/V2 thống nhất cách giải nghĩa idempotency key và event ID.

**Rolling update không cung cấp exactly-once semantics cho ứng dụng.** Nó chỉ điều phối tasks/containers; delivery/retry và business effects là việc của ứng dụng.

## 18. Cache và session: nguồn dữ liệu dùng chung thường bị bỏ qua

V1 có thể ghi vào Redis:

~~~text
Key: session:user-123
Value: {"name":"Lan","roles":["user"]}
~~~

V2 thay format:

~~~text
Key: session:user-123
Value: {"subject":{"id":"user-123"},"permissions":{"role":"user"}}
~~~

Nếu V1/V2 cùng đọc key `session:user-123`, V1 có thể lỗi parse hoặc coi session hết hiệu lực ngay giữa rollout.

### Các phương án

- **Versioned cache keys:** `session:v1:*` và `session:v2:*` với thời hạn chuyển tiếp.
- **Compatible value schema:** thêm optional fields, giữ cũ trong overlap.
- **Reader fallback:** phân biệt format theo version/header rõ ràng.
- **Safe cache invalidation:** có plan cho logout/session disruption, TTL và rollback.
- **Không serialize trực tiếp internal object classes** khi mã nguồn V1/V2 thay model cấu trúc.

Một cache có thể xóa/rebuild được không có nghĩa việc xóa toàn bộ sessions trên production là vô hại. Cần đánh giá tác động người dùng và auth/session security.

## 19. File format trên named volume và bind mount

Container V1 có thể ghi JSON vào `/data/state.json`; container V2 đọc/ghi cùng file qua một named volume. Nếu V2 thay representation:

~~~json
{
  "format_version": 1,
  "records": [
    {"id": 1, "name": "item-A"}
  ]
}
~~~

sang:

~~~json
{
  "format_version": 2,
  "items_by_id": {
    "1": {"display_name": "item-A"}
  }
}
~~~

V1 sẽ thất bại nếu parser chỉ biết `records[]`. **Cùng mount path không có nghĩa hai binaries chia sẻ cùng hợp đồng dữ liệu.**

### Đề xuất

1. Có `format_version`/magic header và validate trước khi parse.
2. V2 có khả năng đọc old format trong overlap.
3. Trước khi V2 ghi format mới, xác minh V1 không còn đọc hoặc dùng serialization bridge/dual-format tương thích.
4. Lưu backup/snapshot và checksum khi migrate file.
5. Không ghi đè file gốc trực tiếp trong lúc reader V1 còn cần, nếu có thể dùng staging file/versioned path.

**Không tự chạy migration file in-place và làm mất định dạng cũ trong một lần rollout chưa có khả năng phục hồi.**

## 20. File locking và atomicity: shared volume không tự xử lý concurrency

Nếu hai containers cùng mở một file để ghi:

~~~text
V1 đọc revision=10 ─────── ghi revision=11
V2    đọc revision=10 ───────── ghi revision=11 từ nội dung khác
~~~

thì có thể xảy ra **lost update**. Một named volume mặc định thường là host filesystem thông thường; Docker **không tự cung cấp transaction** hay distributed lock cho file của ứng dụng.

### Trường hợp ghi file dữ liệu đơn lẻ

- Viết vào file tạm cùng filesystem, `fsync` khi cần và **atomic rename/replace** theo filesystem semantics.
- Dùng OS/file lock nếu filesystem hỗ trợ và tất cả writers tuân thủ.
- Có revision number/optimistic concurrency (compare-and-swap) để phát hiện lost update.
- Đảm bảo format V1/V2 có thể đọc, tránh mở file truncate rồi ghi dở.
- Với network filesystem, kiểm tra **locking, rename, cache consistency** và failure semantics của backend, không suy từ Linux local.

**Atomic rename chỉ giải quyết một phần bài toán**, không tự giải quyết stale reads, lost updates hoặc two-writer business conflicts.

## 21. Database trên volume: không mở nhiều DB engines độc lập vào một data directory

Docker Compose/Swarm có thể làm hai container mount cùng named volume:

~~~yaml
services:
  db_old:
    image: postgres:VERSION_OLD
    volumes:
      - pgdata:/var/lib/postgresql/data

  db_new:
    image: postgres:VERSION_NEW
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
~~~

Đây là **phản ví dụ nguy hiểm**, không được chạy. Hai PostgreSQL server processes không được tự do cùng ghi vào **một data directory** chỉ vì mount dùng cùng volume. Một major-version database upgrade có thể yêu cầu migration tool/replication và bảo đảm format riêng.

### Mô hình an toàn phổ biến

~~~text
App V1 ──┐
         ├─ TCP/database protocol ──> một DB service hợp lệ
App V2 ──┘                              |
                                       +-- data volume do DB quản lý
~~~

**V1/V2 ở đây là application containers**, không phải hai database servers mở chung data files. Database có cơ chế transactions, locks, isolation và schema migrations để điều phối nhiều clients.

### Ngoại lệ không đồng nghĩa có thể bỏ qua kiểm tra

Một số database hoặc storage engines hỗ trợ cluster/replication/sharding; đó là **giao thức HA riêng**. Không tự suy bất kỳ hai containers cùng mount volume đều tạo thành cluster an toàn.

## 22. Docker Swarm và storage locality

Swarm có thể đặt task V1/V2 lên các nodes khác nhau. Với default Docker `local` volume driver, cùng volume name trên hai nodes **không tự là cùng bytes**.

~~~text
Node A: local volume app-data -> dataset A
Node B: local volume app-data -> dataset B

Swarm service chuyển task từ A sang B:
  app có thể thấy dữ liệu khác, dù mount name không đổi.
~~~

### Những yêu cầu khi có shared state

- Dùng database service có network access và HA được quản lý, hoặc storage plugin thích hợp.
- Nếu bắt buộc file volume, xác định node placement/affinity và shared filesystem semantics.
- Kiểm tra `docker service ps`, `docker service inspect`, volume drivers/options và application data path.
- Không coi rolling update/reschedule như một thao tác **tự động migrate volume**.
- Quản lý backup, snapshots, failover và fencing để tránh split-brain.

**Tính tương thích dữ liệu và việc trỏ đúng storage backend đều phải đúng.** Một schema hoàn toàn tương thích vẫn vô ích nếu task mới bị schedule sang nguồn trống.

## 23. Quản lý concurrency ở database: optimistic locking

Hai versions cùng cập nhật một record:

~~~text
V1 đọc balance = 100, row_version = 7
V2 đọc balance = 100, row_version = 7
V2 ghi balance = 90, row_version = 8
V1 định ghi balance = 105 dựa trên dữ liệu cũ
~~~

Nếu V1 update vô điều kiện, nó có thể ghi đè thay đổi V2. Cơ chế optimistic concurrency giúp phát hiện:

~~~sql
UPDATE accounts
SET balance = :new_balance,
    row_version = row_version + 1
WHERE id = :id
  AND row_version = :expected_version;
~~~

Nếu affected rows = 0, app cần đọc lại và quyết định retry/merge/conflict theo business logic; **không tăng vô hạn retries** hoặc chấp nhận ghi đè tùy ý.

### Cẩn trọng

Ví dụ minh họa **đồng bộ cập nhật record**, không phải hướng dẫn thiết kế hệ thống tài chính. Với tiền/ledger, cần invariant/transaction isolation/decimal precision và auditing phù hợp.

V1 và V2 phải thống nhất **cùng một protocol concurrency**. Nếu chỉ V2 dùng row_version còn V1 ghi vô điều kiện, optimistic lock **không bảo vệ hoàn toàn**.

## 24. Migration ownership: chỉ một bên điều phối thay đổi schema

Một sai lầm phổ biến: mỗi replica khi start đều chạy migration:

~~~text
Replica V2-A startup -> ALTER TABLE ...
Replica V2-B startup -> ALTER TABLE ...
Replica V2-C startup -> ALTER TABLE ...
~~~

Nếu nhiều migrations cùng tác động schema, có thể gây race, lock contention, deadlock, startup failures hoặc thứ tự migration không như ý.

### Hướng tổ chức

- Có migration job riêng trong CI/CD hoặc một cơ chế **leader/lock đáng tin**.
- Dùng migration framework có **schema version table**, checksums và lock được DB hỗ trợ.
- Migration được review và chạy **trước rollout app V2** khi expand phase cần.
- Khi retry, phải kiểm tra tính **idempotent** và trạng thái đã áp dụng.
- Chỉ cho phép một migration owner; apps V1/V2 khởi động không tự chạy destructive migration.

**Không dùng một file “migration.lock” tự viết trong Docker volume như một distributed lock đáng tin trên nhiều hosts** nếu chưa kiểm chứng filesystem/consistency semantics.

## 25. DDL và giao dịch có tính phụ thuộc database engine

| Công việc migration | Rủi ro |
| --- | --- |
| Add nullable column | Có thể nhanh; tùy version/engine, vẫn có metadata/table locks. |
| Add index | Có thể ảnh hưởng writers; nhiều DB có cú pháp online/concurrent riêng. |
| Rewrite column type | Có thể cần full table rewrite, I/O/lock lớn. |
| Add NOT NULL | Cần backfill và xác minh mọi writers còn sống. |
| Rename/drop column | Phá readers/writers cũ; rollback data không tự động. |
| Backfill nhiều rows | WAL/redo logs, replication lag, transaction growth. |
| Trigger dual-write | Tăng write cost, có nguy cơ recursion/consistency issues. |

Không khẳng định mọi DDL đều transactional hoặc không khóa: **PostgreSQL, MySQL, SQLite và từng phiên bản** có semantics khác nhau.

### Release gate trước DDL

1. Xác định DB engine/version, table size, peak traffic và replication state.
2. Đánh giá locking/online DDL và khả năng rollback thực.
3. Có backup/snapshot nhất quán, thử restore trên môi trường biệt lập.
4. Chạy dry-run/benchmark với dữ liệu đại diện.
5. Có giám sát migration progress, DB load và query latency.
6. Không chạy một lệnh `ALTER TABLE` phá cấu trúc trên production chỉ để “xem Swarm rollback có cứu được không”.

## 26. Feature flags: mở khóa tính năng sau khi dữ liệu sẵn sàng

V2 có thể được deploy với **feature disabled** để reader/writer mới chưa bật ngay:

~~~text
T0: Deploy V2 code, NEW_FORMAT_WRITE=false
T1: Expanded schema đã được xác nhận
T2: Backfill old records, đo chất lượng
T3: Read-from-new ở canary, có fallback
T4: Write-new/dual-write theo protocol đã review
T5: Toàn bộ V1 retired
T6: Remove compatibility code trong release sau
~~~

### Chống rủi ro toggle

- Flag nên có **owner, expiry, kill-switch behavior** rõ.
- Khi flag tắt, V2 vẫn phải tạo dữ liệu mà V1 đọc được nếu rollback còn được hỗ trợ.
- Tránh flag thay đổi giữa một transaction tạo partial business state.
- Ghi trạng thái flag trong release/runbook để tái hiện lỗi.
- Test cả ON/OFF combinations với persisted data thực.

**Không đồng nghĩa “tắt flag” = undo data writes.** Những sự kiện/bản ghi đã sinh ra ở format mới có thể còn tồn tại và cần reconciliation.

## 27. Canaries và rollout theo pha

Docker Swarm có `update-parallelism`/`update-delay`, còn Compose standalone thường recreate theo service, không phải một canary orchestration engine đầy đủ. Bất kể công cụ:

~~~text
1. Apply additive schema migration
2. Smoke test V1 against expanded schema
3. Deploy V2 (feature new writes OFF)
4. Route small % traffic to V2 when infrastructure allows
5. Verify old/new reads/writes on representative records
6. Expand V2 traffic, observe errors and data invariants
7. Retire V1 and delayed/background workers
8. Backfill/reconcile, close rollback window by approval
9. Contract in a later release
~~~

### Đừng nhầm số replicas với tỷ lệ traffic

Một V2 replica trong tổng 10 không nhất thiết nhận 10% requests. Sticky sessions, LB hashing, routing rules và request durations có thể phân bổ khác.

Nếu cần canary traffic control chính xác, dùng load balancer/proxy/service mesh hoặc một release controller có metric gates phù hợp; **Swarm update policy không tự làm phân tích business SLO**.

## 28. `start-first` và overlap: khả năng tương thích bắt buộc hơn

Swarm:

~~~yaml
deploy:
  update_config:
    parallelism: 1
    order: start-first
    failure_action: rollback
~~~

`start-first` tạo task mới trước khi dừng task cũ (khi tài nguyên/port cho phép), nên khoảng **V1/V2 overlap** có thể rõ hơn. Đây thường là điều mong muốn cho availability nhưng khiến data compatibility đặc biệt quan trọng.

`stop-first` giảm overlap trong **một replica slot**, nhưng nếu có nhiều replicas, toàn service vẫn có thể có V1/V2 đồng thời giữa các batches.

**Không chọn `stop-first` để “né” schema compatibility** nếu rollout còn nhiều replicas, workers/background jobs hoặc clients bên ngoài chạy bản cũ.

### Với ứng dụng stateful

`start-first` có thể tạo hai writers cùng lúc. Nếu DB/file format yêu cầu exclusive writer hoặc có side effects không idempotent, phải thiết kế singleton leadership, lock/fencing và quy trình chuyển giao riêng.

## 29. Healthcheck, readiness và data contract

Một task `RUNNING` hoặc `healthy` không chứng minh schema tương thích. Ví dụ V1 health endpoint:

~~~text
GET /health -> 200
~~~

nhưng query business:

~~~sql
SELECT customer_name FROM orders;
~~~

lại thất bại sau khi V2 xóa cột. Healthcheck không bao phủ đúng data contract.

### Health design

| Probe | Ví dụ | Hạn chế |
| --- | --- | --- |
| Liveness | Process sống, event loop trả lời. | Không phát hiện schema incompatibility. |
| Readiness | Kết nối DB, query schema/version tối thiểu an toàn. | Cần tránh destructive test hoặc làm nghẽn DB. |
| Synthetic business test | Đọc/ghi một record thử riêng theo API có kiểm soát. | Có thể tạo side effects; phải dọn đúng và bảo vệ dữ liệu. |
| Data invariant monitor | Counts, valid statuses, dual-write divergence. | Cần baseline, sampling và biết giới hạn consistency. |

**Không để healthcheck tự chạy migration hoặc mutate production data.** Với Swarm, không có readiness gate tương đương mọi chức năng Kubernetes readiness probe; cần kết hợp external routing/metrics và update windows.

## 30. Rollback container/image khác rollback dữ liệu

~~~mermaid
flowchart TD
    INC["V2 gây lỗi"] --> Q{"Schema/data hiện có<br/>V1 còn đọc/ghi an toàn?"}
    Q -->|"Có, đã test"| R["Rollback service image/config V1<br/>theo rollout policy"]
    Q -->|"Không/không chắc"| S["Dừng thay đổi phá dữ liệu,<br/>incident & data owner triage"]
    R --> V["Verify data invariants + SLO"]
    S --> T{"Có kế hoạch fix-forward<br/>tương thích an toàn?"}
    T -->|"Có"| F["Fix-forward V2 hoặc hotfix"]
    T -->|"Không"| B["Database-native recovery/restore plan<br/>được phê duyệt"]
    F --> V
    B --> V
~~~

### Docker có thể rollback gì?

- Compose: chạy lại image/config trước bằng một deployment mới, có thể recreate containers.
- Swarm: `docker service rollback` quay về **previous service specification** (nếu có), theo rollback policy.
- Host storage: Docker volume **vẫn chứa những bytes đã được ghi**; rollback image không thay các bytes đó về mốc cũ.

### Những việc Docker không tự làm

- Undo data migrations/DDL.
- Khôi phục deleted rows/files.
- Bù giao dịch thanh toán, gửi email, jobs đã ACK.
- Giải quyết message format đã publish vào queue.
- Tự giải quyết divergence giữa hai schemas được dual-write.
- Xác thực business consistency sau rollback.

**Một rollback có thể giảm lỗi code nhưng làm data corruption nặng thêm** nếu V1 không biết các invariants mới. Khi chưa chắc, dừng rollout và đánh giá fix-forward/data recovery.

## 31. Pin image digest và lưu migration version trong release record

Traceability của rollout có data changes cần nhiều hơn tag `app:stable`:

~~~yaml
# Minh họa bản ghi release nội bộ, không phải một Docker Compose schema.
service: order-api
release: "2.3.0"
source_revision: "FULL_GIT_COMMIT_ID"
image_ref: "registry.example.org/team/order-api@sha256:ACTUAL_DIGEST"
data_contract:
  schema_before: "S1"
  schema_after_expand: "S2-additive"
  minimum_reader_version: "1.x"
  supports_rollback_to: "1.9.x"
  contract_cleanup_not_before: "approved-release-gate"
deployment:
  environment: staging
  owner: team-orders
  migration_job_id: "MIGRATION_RUN_ID"
  backfill_state: pending
~~~

Các chuỗi `ACTUAL_DIGEST`, `FULL_GIT_COMMIT_ID`, `MIGRATION_RUN_ID` là **placeholders**. Một registry image digest xác định artifact image nhưng không tự nói schema trong database đang ở phiên bản nào.

### Release ledger hữu ích

Lưu:

- Image digests (V1/V2), source revisions, môi trường và thời gian.
- Migration IDs/checksums, DB engine version.
- Data contract version, compatibility matrix PASS/FAIL.
- Feature flag states/traffic gate decisions.
- Backup/snapshot IDs và bằng chứng restore test khi cần.
- Kết quả SLO và data-invariant checks.

**Rollback plan cần cả hai mặt:** artifact cũ còn sẵn **và** data contract hiện hành cho phép artifact cũ chạy.

## 32. CI/CD compatibility gates trước khi deploy

### Ma trận tối thiểu

| Điều kiện test | Mục đích |
| --- | --- |
| V1 + schema S1 | Baseline không hồi quy. |
| V1 + schema S2 additive | V1 tiếp tục sống sau expand migration. |
| V2 + dữ liệu tạo từ V1 | V2 đọc legacy data. |
| V2 writer → V1 reader | Rollback/overlap safety. |
| V1 writer → V2 reader | Old instances vẫn ghi khi mixed deployment. |
| V1/V2 concurrency | Phát hiện race/lost updates/locks/dual-write divergence. |
| V2 rollback → V1 + S2 | Quay lại code cũ mà **không revert DB schema**. |
| Delayed V1 job/queue consumer | Jobs cũ không bị contract mới phá. |
| V2 + new fields enabled | Phân tách tính năng chỉ bật sau retire gate. |
| Backup/restore drill | Phương án hồi phục khi data không còn backward-compatible. |

### Cách tổ chức trong pipeline

~~~text
Build V1/V2 test images by pinned digest
         |
         v
Create ephemeral test database with S1 + representative fixtures
         |
         v
Apply additive migration S1 -> S2
         |
         v
Run V1/V2 matrix reads + writes + concurrency tests
         |
         v
Simulate rollback V2 -> V1 against SAME database state
         |
         v
Schema contract checks + business invariants
         |
         v
Approve progressive deployment with observability
~~~

Không nhất thiết CI chạy trên production database; nên sử dụng ephemeral test DB với dataset giả hoặc ẩn danh hóa phù hợp và engine/version giống production khi cần.

### Cổng chặn cứng gợi ý

Nếu **V1 không đọc được dữ liệu do V2 tạo** mà release vẫn yêu cầu rollback V1, deployment nên **FAIL** hoặc tắt feature tạo format mới đến khi đóng rollback window.

## 33. Lab A — mục tiêu, phạm vi và cảnh báo an toàn

Lab mô phỏng hai app versions V1/V2 truy cập cùng một **SQLite database file** trên named volume của Docker. V1 chỉ biết cột `name`; V2 mở rộng schema bằng cột `note` nullable, biết đọc records cũ và ghi thêm field mới.

~~~text
Docker Compose local:
  v1 image ─────┐
                ├─ /data/items.db -> named volume compat006demo_data
  v2 image ─────┘

Thứ tự lab: V1 write -> expand -> V2 read/write -> V1 read/write -> V2 read
~~~

**Quan trọng:** Đây là **hai app images**, không phải hai SQLite server processes dùng chung file. Ứng dụng mở connection tới SQLite trong một one-shot process, thực hiện một lệnh và exit. **Không chạy đồng thời những writer processes trong lab**; tác vụ được thực hiện tuần tự để kiểm chứng schema contract.

### Điều kiện

- Docker Engine/Desktop trên môi trường lab được cấp phép, dùng **Linux containers**.
- Docker Compose plugin hỗ trợ `docker compose build` và `docker compose run`.
- Có thể pull base image `python:3.12-alpine` và còn dung lượng cho image.
- Docker context **không phải production/remote shared environment**.
- Lab chỉ dùng Docker default **local named volume** trên một Engine/host; không dùng NFS/distributed filesystem.
- Project name `compat006demo`, image tags `compat006demo:v1`/`:v2` chưa bị sử dụng bởi việc khác.
- Không có database thật, tokens, host directory mounts, published ports hoặc network access từ containers ở runtime.
- Chỉ xóa volume sau khi tự xác nhận đúng **volume lab chứa dữ liệu giả**; không dùng prune toàn cục.

### Giới hạn cần nêu rõ

Lab dùng SQLite vì nó có trong Python standard library và đủ để minh họa `ALTER TABLE ADD COLUMN`. **Không suy ra SQLite trên network share hoặc multi-host volume an toàn cho nhiều database writers**. Production PostgreSQL/MySQL có locking/DDL/backup semantics riêng; phải kiểm thử trên engine đang dùng.

## 34. Lab B — cấu trúc thư mục và Dockerfile

Người học tạo thư mục riêng:

~~~text
compat006-lab/
├── Dockerfile
├── app_v1.py
├── app_v2.py
├── compose.yaml
└── .dockerignore
~~~

Các file trên là **nội dung ví dụ để tự tạo**; workflow biên soạn bài không tạo file lab trong module.

### `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

ARG APP_VERSION=1
ENV PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY app_v${APP_VERSION}.py /app/app.py

# Tạo directory được image user 10001 sở hữu.
# Marker giúp empty named volume được Docker populate từ image.
RUN mkdir -p /data \
    && printf 'volume-owner=compat006demo\n' > /data/.lab-marker \
    && chown -R 10001:10001 /data /app

USER 10001:10001
ENTRYPOINT ["python", "-u", "/app/app.py"]
CMD ["read"]
~~~

**Giải thích:** Build argument `APP_VERSION` quyết định copy **script V1 hoặc V2**, tạo hai image khác nhau. Cả hai chạy process non-root UID 10001; Docker default volume copy-up có thể đưa nội dung `/data` sẵn trong image vào named volume mới, bao gồm marker. V1/V2 không tự khởi tạo database; người học phải chạy lệnh `init` có chủ đích.

### `.dockerignore`

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.db
*.db-*
secrets/
output/
~~~

**Không dùng `COPY . .`**: Dockerfile chỉ đưa đúng script của phiên bản vào image và bỏ qua database local/secrets.

## 35. Lab C — script `app_v1.py`: chỉ biết schema cũ

~~~python
import argparse
import json
import os
import sqlite3


DB_PATH = "/data/items.db"

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["init", "read", "write", "schema"])
parser.add_argument("--name", default="")
args = parser.parse_args()

if args.action != "init" and not os.path.isfile(DB_PATH):
    raise SystemExit("Database missing: refuse to create implicit empty DB")

with sqlite3.connect(DB_PATH, timeout=10) as db:
    db.execute("PRAGMA busy_timeout = 10000")

    if args.action == "init":
        db.execute(
            "CREATE TABLE IF NOT EXISTS items ("
            "id INTEGER PRIMARY KEY, "
            "name TEXT NOT NULL)"
        )
        print("schema=v1 initialized")

    elif args.action == "write":
        if not args.name:
            raise SystemExit("--name must not be empty")
        db.execute(
            "INSERT INTO items (name) VALUES (?)",
            (args.name,),
        )
        print(json.dumps({"writer": "v1", "name": args.name}))

    elif args.action == "read":
        for item_id, name in db.execute(
            "SELECT id, name FROM items ORDER BY id"
        ):
            print(json.dumps(
                {"reader": "v1", "id": item_id, "name": name}
            ))

    elif args.action == "schema":
        columns = [row[1] for row in db.execute("PRAGMA table_info(items)")]
        print(json.dumps({"reader": "v1", "columns": columns}))
~~~

### Chú ý ý nghĩa của script cũ

- V1 luôn truy vấn danh sách cột **tường minh**: `SELECT id, name`.
- Khi ghi, V1 chỉ cung cấp `name`.
- V1 không biết field `note` và không cần biết nó tồn tại.
- SQLite connection dùng transaction context; ghi dữ liệu được commit khi không có exception.
- Lệnh `read`/`schema` không tự tạo database rỗng: script kiểm file tồn tại trước.

Đây là **điểm giúp V1 tiếp tục hoạt động** sau khi V2 thêm cột nullable. Nếu dùng `SELECT *` rồi unpack đúng hai cột, script cũ có thể hỏng.

## 36. Lab D — script `app_v2.py`: expand và ghi dữ liệu tương thích

~~~python
import argparse
import json
import os
import sqlite3


DB_PATH = "/data/items.db"

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["expand", "read", "write", "schema"])
parser.add_argument("--name", default="")
parser.add_argument("--note", default=None)
args = parser.parse_args()

if not os.path.isfile(DB_PATH):
    raise SystemExit("Database missing: initialize with V1 first")

with sqlite3.connect(DB_PATH, timeout=10) as db:
    db.execute("PRAGMA busy_timeout = 10000")

    if args.action == "expand":
        columns = {
            row[1] for row in db.execute("PRAGMA table_info(items)")
        }
        if "note" not in columns:
            db.execute("ALTER TABLE items ADD COLUMN note TEXT")
            print("schema=s2 expanded")
        else:
            print("schema=s2 already expanded")

    elif args.action == "write":
        if not args.name:
            raise SystemExit("--name must not be empty")
        db.execute(
            "INSERT INTO items (name, note) VALUES (?, ?)",
            (args.name, args.note),
        )
        print(json.dumps(
            {"writer": "v2", "name": args.name, "note": args.note}
        ))

    elif args.action == "read":
        for item_id, name, note in db.execute(
            "SELECT id, name, note FROM items ORDER BY id"
        ):
            print(json.dumps(
                {"reader": "v2", "id": item_id, "name": name, "note": note}
            ))

    elif args.action == "schema":
        columns = [row[1] for row in db.execute("PRAGMA table_info(items)")]
        print(json.dumps({"reader": "v2", "columns": columns}))
~~~

### Thiết kế cố ý của V2

- `expand` kiểm cột trước khi thêm để lab có thể chạy lại mà không cố ý tạo duplicate-column error. **Không coi kiểm-then-DDL là concurrent-safe**: lab chỉ có một migration runner.
- V2 **không xóa/rename `name`**, vẫn đưa `name` vào mọi new rows.
- V2 có thể đọc `note=NULL` của các rows V1 tạo.
- V1 có thể đọc rows V2 tạo vì cột `name` vẫn được cung cấp.
- Không có destructive `DROP COLUMN` trong script.

**Đây là ví dụ schema additive**, không cần dual-write để đổi tên trường. Phần rename/dual-write ở mục 10 là một bài toán phức tạp hơn và cần quy tắc source of truth riêng.

## 37. Lab E — Compose định nghĩa hai images và một named volume

Nội dung `compose.yaml`:

~~~yaml
name: compat006demo

services:
  v1:
    build:
      context: .
      args:
        APP_VERSION: "1"
    image: compat006demo:v1
    network_mode: none
    read_only: true
    volumes:
      - type: volume
        source: data
        target: /data
    command: ["read"]

  v2:
    build:
      context: .
      args:
        APP_VERSION: "2"
    image: compat006demo:v2
    network_mode: none
    read_only: true
    volumes:
      - type: volume
        source: data
        target: /data
    command: ["read"]

volumes:
  data:
~~~

**Mỗi service là một version-specific image**. `docker compose run --rm v1 ...` hoặc `v2 ...` tạo **one-shot task container** rồi xóa container sau khi hoàn tất, nhưng named volume `compat006demo_data` vẫn tồn tại.

### Vì sao cấu hình lab này an toàn hơn?

- Không publish ports, không kết nối network container (`network_mode: none`).
- Container root filesystem ở trạng thái read-only; chỉ named volume `/data` ghi được.
- Process chạy non-root từ Dockerfile.
- Không dùng bind mount host paths hoặc `/var/run/docker.sock`.
- Không xóa volume tự động khi chạy xong.

Đây là demo về **tương thích dữ liệu**, không chứng minh production SQLite phù hợp nhiều writers hoặc là lựa chọn HA.

## 38. Lab F — preflight và build

Tại thư mục `compat006-lab`:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker compose version
docker image ls compat006demo
docker volume ls
docker compose config
~~~

Nếu đã có volume `compat006demo_data` hoặc image tags trùng mà bạn **không sở hữu**, dừng/đổi project prefix và image names **trước khi build**. Không chạy `docker volume rm` để giải phóng tên.

Build hai images:

~~~bash
docker compose build v1 v2
docker image inspect --format '{{.Config.Labels}}' compat006demo:v1
docker image ls compat006demo
~~~

Ở ví dụ này Dockerfile không cần OCI labels; lệnh inspect chỉ cho thấy metadata image thực nếu có, không phải cổng kiểm thử. **Điều chính cần kiểm chứng là hai images được build thành công**.

### Xem cấu hình mount dự kiến

~~~bash
docker compose config
~~~

Model Compose hiển thị logical volume key `data`. Sau khi container được tạo, Docker runtime dùng volume name theo project: thường là `compat006demo_data`. Kiểm tra bằng `docker volume ls`/`docker volume inspect`, không tự suy kết luận từ tên.

## 39. Lab G — tạo schema V1 và ghi dữ liệu cũ

Tất cả lệnh dưới đây chạy **tuần tự**, không chạy hai writer containers đồng thời:

~~~bash
docker compose run --rm v1 init
docker compose run --rm v1 schema
docker compose run --rm v1 write --name legacy-item
docker compose run --rm v1 read
~~~

### Output mong đợi, rút gọn

~~~text
schema=v1 initialized
{"reader":"v1","columns":["id","name"]}
{"writer":"v1","name":"legacy-item"}
{"reader":"v1","id":1,"name":"legacy-item"}
~~~

ID thực có thể khác nếu volume lab đã có dữ liệu từ trước; đây là lý do **preflight volume ownership** cần thiết.

### Giải thích

- Lệnh `init` tạo file `/data/items.db` và bảng `items(id,name)`.
- `write` insert đúng hai cột đã biết.
- Named volume giữ file qua các one-shot containers khác nhau.
- `read` V1 xác minh record tồn tại sau khi container tạo dữ liệu đã bị xóa bởi `--rm`.

Nếu gặp `unable to open database file` hoặc permission denied, **không dùng `chmod -R 777` hoặc chạy privileged**. Kiểm tra image user, ownership của named volume, Docker rootless/namespace và liệu volume cũ khác có trùng tên không.

## 40. Lab H — expand schema bằng một migration runner

Chỉ sau khi V1 init thành công:

~~~bash
docker compose run --rm v2 expand
docker compose run --rm v2 schema
docker compose run --rm v1 schema
~~~

### Output minh họa

~~~text
schema=s2 expanded
{"reader":"v2","columns":["id","name","note"]}
{"reader":"v1","columns":["id","name","note"]}
~~~

V1 có thể **nhìn thấy metadata** cột mới qua `PRAGMA` nhưng chương trình không dùng cột đó trong những câu SQL đọc/ghi.

### Ba bằng chứng quan trọng

1. Database đã có schema `S2` bao gồm `note TEXT NULL`.
2. V1 image **không được rebuild** mà vẫn có thể truy cập database S2.
3. V2 có thể query schema mới mà không cần recreate named volume.

**Migration là thao tác lên database**, không phải một bước tự động của Docker khi thay image. Mỗi environment cần migration owner và chiến lược đồng bộ riêng.

## 41. Lab I — V1 và V2 cùng đọc/ghi theo thứ tự xen kẽ

Giờ thử bốn ô của compatibility matrix trên **cùng database state**:

~~~bash
# New reader đọc old data.
docker compose run --rm v2 read

# New writer ghi đủ old fields và optional new field.
docker compose run --rm v2 write \
  --name modern-item \
  --note "generated by V2"

# Old reader đọc record mới của V2.
docker compose run --rm v1 read

# Old writer vẫn ghi record theo schema cũ.
docker compose run --rm v1 write --name old-writer-during-overlap

# New reader đọc lại cả ba loại record.
docker compose run --rm v2 read
~~~

### Kết quả dự kiến

~~~text
reader=v2: legacy-item, note=null
writer=v2: modern-item, note="generated by V2"
reader=v1: legacy-item và modern-item
writer=v1: old-writer-during-overlap
reader=v2: legacy-item, modern-item, old-writer-during-overlap
~~~

Đây là **tóm tắt logic**, output thực là JSON lines chứa IDs/names/notes. Khi V1 thêm row sau expand, `note` của row đó là `null` và V2 phải xử lý được.

### Ma trận kết quả người học tự ghi

| Writer dữ liệu | Reader V1 | Reader V2 |
| --- | --- | --- |
| V1 tạo `legacy-item` | PASS nếu đọc được | PASS nếu đọc được sau expand |
| V2 tạo `modern-item` | PASS nếu đọc được `name` | PASS nếu đọc được `name` và `note` |
| V1 tạo `old-writer-during-overlap` | PASS | PASS, `note=null` |

**Không dùng kết quả lab tuần tự làm bằng chứng an toàn concurrent writers trên network volumes.** Đây là phép kiểm thử schema contract ở mức data fixtures; production cần thêm race/concurrency tests theo engine.

## 42. Lab J — rollback app về V1 mà không đảo schema

Sau khi V2 đã ghi một row có `note`, **không chạy migration xóa cột**. Chỉ chạy lại image V1:

~~~bash
docker compose run --rm v1 read
docker compose run --rm v1 write --name after-rollback
docker compose run --rm v1 read
~~~

### Những gì xảy ra

- V1 đọc được mọi row nhờ `SELECT id,name`.
- V1 vẫn ghi vào `name`, còn `note` nullable.
- Database **vẫn có schema S2**; rollback ở đây là **quay lại process/application code V1**, không phải quay schema về S1.

### Xác minh schema vẫn được mở rộng

~~~bash
docker compose run --rm v2 schema
docker compose run --rm v2 read
~~~

Bạn sẽ thấy `note` vẫn tồn tại và record tạo bởi V2 vẫn giữ dữ liệu. **Nếu V1 chỉ đọc được dữ liệu nhưng không thể ghi**, rollback chưa được xem là thành công theo yêu cầu mixed-version.

### Không phải một lệnh rollback tự động của Compose

Chạy `docker compose run --rm v1 ...` chỉ **mô phỏng V1 trở lại**. Nó không thực thi một hệ thống rollback/traffic switching toàn diện. Trong production, deployment controller phải đưa image/digest trở lại bằng kế hoạch có kiểm soát, rồi xác minh data contract như bước này.

## 43. Lab K — kiểm tra volume và cleanup có xác minh

### Đọc chứng cứ cuối

~~~bash
docker compose config
docker volume inspect compat006demo_data
docker ps -a --filter volume=compat006demo_data
docker compose run --rm v1 read
docker compose run --rm v2 read
~~~

Sau đó, khi đúng project lab:

~~~bash
docker compose down
~~~

`docker compose down` bình thường **không xóa named volume** khi không có `-v`. Để tự chứng minh persistence (nếu còn muốn giữ dữ liệu):

~~~bash
docker volume inspect compat006demo_data
docker compose run --rm v1 read
~~~

### Chỉ xóa dữ liệu lab nếu được phép

Nếu đã tự xác nhận `compat006demo_data` là volume bạn tạo với **dữ liệu giả**, không còn container khác sử dụng và không cần giữ bằng chứng, có thể cleanup theo tên:

~~~bash
docker compose down
docker ps -a --filter volume=compat006demo_data
docker volume inspect compat006demo_data
docker volume rm compat006demo_data
~~~

**Không** chạy `docker compose down -v` hoặc `docker volume prune` theo phản xạ, nhất là khi một Compose project có thể từng chứa dữ liệu quan trọng. Lệnh `docker volume rm` ở trên **có tính xóa dữ liệu**, chỉ dùng đúng volume lab đã xác minh.

Nếu hai image tags là của chính bài học và không bị container nào dùng:

~~~bash
docker image rm compat006demo:v1 compat006demo:v2
~~~

**Không dùng `-f` hoặc `docker image prune -a`** nếu gặp conflict; kiểm tra tham chiếu trước.

### Nếu muốn lưu kết quả lab

Ghi ra file báo cáo riêng **bên ngoài database volume** theo phương pháp của nhóm, gồm Compose version, image IDs, schema columns, kết quả compatibility matrix và những lỗi gặp phải. Không sao chép file DB đang ghi sang nơi khác rồi gọi đó là backup an toàn.

## 44. Case study: migration xóa cột trước khi V1 nghỉ

### Bối cảnh

Một ứng dụng chạy 8 replicas V1. Pipeline V2 thực hiện:

~~~sql
ALTER TABLE users DROP COLUMN username;
~~~

trước khi triển khai code V2 đọc `display_name`. Một số V1 replicas vẫn đang nhận requests và liên tục query `username`.

### Triệu chứng

~~~text
Migration job: Success
Docker rollout: 3/8 replicas updated
Old V1 tasks: SQL error "column username does not exist"
HTTP requests: 500 tăng trên các instances cũ
~~~

### Nguyên nhân

Schema contract bị phá **trước khi readers cũ được loại bỏ**. Docker giữ task/replica lifecycle nhưng không chặn được DDL phá SQL query đang hoạt động.

### Hướng xử lý

1. Xác nhận migration đã áp dụng đến đâu, có writer nào còn chạy.
2. Dừng tiến trình contract/destructive migration tiếp theo.
3. Đánh giá khôi phục cột hoặc fix-forward code theo DB/runbook, không bịa dữ liệu nếu cột đã mất.
4. Nếu có backup/snapshot, cân nhắc phục hồi có kiểm soát và đánh giá data loss.
5. Tách release sau thành expand → kiểm tra V1 → rollout V2 → contract sau khi retire gate.

**Bài học:** Migration job exit 0 không đồng nghĩa **mô hình dữ liệu tương thích với tất cả app versions hiện có**.

## 45. Case study: dual-write hai cột nhưng V1 làm giá trị mới bị stale

### Bối cảnh

V1 chỉ cập nhật `name`. V2 đã bắt đầu dual-write `name` và `display_name`, đồng thời ưu tiên đọc `display_name`:

~~~text
T1: V2 ghi name="An", display_name="An"
T2: V1 ghi name="Binh", display_name vẫn "An"
T3: V2 đọc display_name="An" -> dữ liệu cũ
~~~

Đây là **data divergence** dù cả hai SQL updates đều thành công.

### Sai lầm

Chỉ kiểm tra schema có đủ hai cột và V2 insert mới hoạt động. Không kiểm tra **old writer updates during overlap**.

### Sửa theo protocol

- Trong overlap, giữ `name` là nguồn sự thật cho reads của cả V1/V2.
- V2 dual-write khi ghi; khi cần sửa từ V1, database layer/trigger hoặc reconciliation phải xử lý divergence theo kế hoạch.
- Sau khi mọi V1 writers nghỉ, backfill lại `display_name` từ bản `name` authoritative.
- Chỉ chuyển V2 reads sang `display_name` khi đã xác minh data quality và đóng V1 rollback window.

**Bài học:** Dual-write cần **source-of-truth và conflict strategy**, không chỉ thêm một SQL statement.

## 46. Case study: worker queue cũ gặp message version mới

Ứng dụng V2 publish:

~~~json
{
  "event_type": "order.fulfillment",
  "event_version": 2,
  "fulfillment_mode": "PICKUP_LOCKER"
}
~~~

Consumer V1 chỉ hiểu `DELIVERY` hoặc `PICKUP_STORE`. Khi message `PICKUP_LOCKER` được giao cho V1, consumer parse thành exception rồi retry liên tục.

### Tác động

- Queue backlog tăng, người dùng chưa được hoàn tất đơn hàng.
- DLQ nhận nhiều message nếu có giới hạn retries.
- V2 rollout/rollback image không xóa payloads đã được publish.
- Một V1 worker cũ được bật lại sau rollback vẫn gặp messages mới.

### Giải pháp

1. Producer V2 chỉ phát schema cũ trong overlap hoặc dùng versioned routing.
2. Consumer V1 được nâng cấp trước để tolerate enum mới khi phù hợp.
3. Có dead-letter handling, max retries và alert cho poison messages.
4. Dùng idempotency key để job replay không phát side effects trùng.
5. Khi rollback, đảm bảo consumer tương thích với toàn bộ backlog hiện có.

**Không dùng `--force` để restart containers vô hạn**; lỗi hợp đồng dữ liệu không thể được giải quyết bằng reschedule cùng binary.

## 47. Case study: session Redis đổi format giữa blue/green

Tại một thời điểm:

~~~text
Green V2 writes: session:user-42 (format V2)
Blue V1 reads:   session:user-42 (expects format V1)
Result:          parse error hoặc logout đột ngột
~~~

### Cách triển khai ít rủi ro

- Dùng session envelope có `format_version` và backward-compatible optional fields.
- Hoặc phân namespace keys (`session:v1:`/`session:v2:`) và lên kế hoạch chuyển traffic/user sessions.
- Nếu dùng cookie được ký/mã hóa, bảo đảm key rotation/version decoding tương thích trong giai đoạn overlap.
- Đo login failures/session invalidation trước khi mở rộng traffic.
- Không giả định purge cache là thao tác vô hại: có thể làm hàng loạt người dùng phải đăng nhập lại.

**Bài học:** Session là một phần **persistent shared contract** trong deployment, dù Redis được gọi là “cache”.

## 48. Case study: Swarm reschedule sang node khác với local volume

V1 chạy ở Node A, named volume `app-data` chứa file trạng thái. Swarm rolling update tạo V2 task trên Node B và dùng cùng volume name.

~~~text
Node A: app-data -> files có từ V1
Node B: app-data -> volume local mới/rỗng
V2:     đọc không thấy dữ liệu
~~~

### Phân tích

Đây **không phải** schema incompatibility; hai tasks đang nhìn **hai storage instances khác nhau**. Một local volume name không phải global cluster identity.

### Hướng sửa

- Xác định đúng node và volume driver bằng `docker service ps`/`docker volume inspect` trên từng Engine.
- Chọn shared storage solution hỗ trợ workload, hoặc dùng placement strategy có ràng buộc và backup/recovery.
- Với database, ưu tiên database protocol tới DB service hợp lệ thay vì mở database files từ app trên nhiều nodes.
- Test failover/node rescheduling trong staging; không chấp nhận “mount đúng tên” làm bằng chứng data identity.

**Bài học:** Data compatibility cần đi cùng **storage identity** và consistency semantics.

## 49. Incident runbook: khi V2 đã ghi dữ liệu mà V1 không đọc được

~~~mermaid
flowchart TD
    A["Alert: V1 parse/SQL errors sau deploy V2"] --> B["Xác định service, image digest, schema và affected data"]
    B --> C{"V2 còn đang ghi format mới?"}
    C -->|"Có"| D["Hold rollout/feature flag/traffic<br/>theo quyền điều hành"]
    C -->|"Không"| E["Chẩn đoán read/write compatibility"]
    D --> E
    E --> F{"Có thể fix-forward tương thích<br/>mà không mất dữ liệu?"}
    F -->|"Có"| G["Hotfix/adapter/migration bổ sung<br/>trong staging rồi rollout"]
    F -->|"Không/không chắc"| H["DB owner/incident commander<br/>backup & recovery assessment"]
    G --> I["Xác minh SLO, invariants, backlog"]
    H --> J["Quyết định restore/replay/compensate<br/>theo recovery objectives"]
    J --> I
~~~

### Các bước ưu tiên

1. **Xác nhận sự cố thực**: Docker context, app versions, image digests, rollout status, DB schema version, thời điểm lỗi.
2. **Ngừng lan rộng**: pause rollout/tắt feature tạo format mới/giới hạn writers theo runbook, nhưng tránh tắt bừa toàn bộ DB service.
3. **Giữ evidence**: logs, migration history/checksums, DB metrics, sample records đã ẩn danh, queue offsets, snapshot metadata.
4. **Phân loại**: V1 query lỗi schema, parse lỗi, stale dual-write, permission/storage mismatch hay data corruption?
5. **Kiểm tra rollback safety**: V1 có đọc/ghi tất cả dữ liệu hiện còn không? Migration có đảo an toàn không? Có new writes cần reconcile không?
6. **Quyết định**: roll forward với adapter/hotfix thường an toàn hơn nếu schema V1 đã bị phá; restore DB chỉ khi có kế hoạch dữ liệu/khả năng mất mát được phê duyệt.
7. **Xác minh cuối**: representative reads/writes, dữ liệu toàn vẹn, backlog, business outcomes, availability và không còn old writers lạc hậu.

### Tránh hai quyết định dễ gây hại

- **Restore một backup cũ lên database đang chạy** mà không tính transactions mới hợp lệ → có thể mất dữ liệu.
- **Rollback service image ngay lập tức** khi schema đã được contract/xóa cột → V1 có thể càng lỗi, tăng downtime.

Hãy phân biệt **recovery point objective (RPO)** và **recovery time objective (RTO)** với khả năng rolling rollback; lựa chọn phục hồi phải phù hợp nghĩa vụ dữ liệu, không chỉ nhanh đổi image.

## 50. Bảng troubleshooting theo triệu chứng

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng/hướng xử lý |
| --- | --- | --- |
| V1 SQL `column does not exist` sau V2 deploy | Đã drop/rename field V1 cần. | Migration ledger và SQL query V1; fix-forward/DB recovery. |
| V1 insert lỗi NOT NULL | Cột mới bắt buộc, không có default. | Schema/constraints, old writer SQL, expand trước. |
| V1 parse record mới lỗi | Unknown field/enum/version. | Serialized payload thực, parser policy, contract tests. |
| V2 đọc legacy rows thấy null ngoài ý muốn | Cột mới chưa backfill/default không đúng. | Data quality checks, nullable handling. |
| V2 sau backfill vẫn đọc tên cũ | V1 cập nhật nguồn cũ sau backfill. | Source-of-truth policy, divergence metrics. |
| `dual_write_failure` tăng | Hai writes không transaction hoặc downstream lỗi. | Transaction/outbox/retry/reconciliation. |
| Queue backlog tăng sau deploy | Poison messages, event-version mismatch. | DLQ, consumer errors, schema registry. |
| Số job được xử lý tăng gấp đôi | Replay/overlap thiếu idempotency. | Idempotency keys, unique constraints, audit. |
| User bị logout khi rollout | Session value/cookie format thay đổi. | Session keys/TTL/cookie signing versions. |
| DB migration job chạy nhiều lần | Mỗi app replica tự migrate hoặc retry không idempotent. | Migration lock/table/checksum, ownership. |
| `ALTER TABLE` gây DB latency tăng | Lock/rewrite/index build trên bảng lớn. | DB lock/replication metrics, migration scheduling. |
| Rollback Swarm báo completed nhưng API vẫn 500 | V1 không tương thích schema/dữ liệu đã đổi. | App logs, database schema, smoke tests. |
| Compose chạy V1 vẫn không thấy records | Mount sai volume/DB URL/data path. | `docker compose config`, `docker inspect .Mounts`. |
| App trên Node B thấy volume trống | Local volume không được di chuyển từ Node A. | Node placement, volume driver/storage source. |
| File JSON bị truncate/incomplete | Two writers/partial write, thiếu atomicity. | File lock/protocol, filesystem errors và backups. |
| Không phục hồi được khi image V1 bị xóa | Registry retention/rollback artifact thiếu. | CI release record, pin digest, registry availability. |
| Unit tests pass nhưng mixed rollout lỗi | Chỉ test một binary/schema combination. | Compatibility matrix + mixed-version integration tests. |
| V2 process healthy nhưng data invariant sai | Healthcheck chưa bao phủ hợp đồng nghiệp vụ. | Synthetic queries, data-integrity metrics. |
| V1 client đọc v2 format từ object store | Format migration ghi đè same key. | Versioned object keys/read policy. |
| V1 parser protobuf gán field sai | Reused field number/meaning. | Schema version/descriptor review, binary tests. |
| New reader dùng cached stale value | Invalidation không tương thích giữa versions. | Cache key versions, TTL, source-of-truth. |
| Không biết đã chạy migration nào | Thiếu schema ledger/checksum/release ID. | Migration framework audit, dữ liệu metadata. |
| Rollback thực thi nhưng message vẫn v2 | Queue retention vượt overlap window. | DLQ/topic offsets/consumer compatibility. |
| Lab SQLite báo permission denied | Named volume ownership/user mappings. | Verify image/volume ownership, không chmod 777. |
| Lab V2 báo no such column note | Chưa chạy `expand` hoặc volume không đúng. | `v1 schema`, `v2 expand`, inspect volume. |

### Thứ tự chẩn đoán đề xuất

1. Đúng artifact/runtime và **đúng data source**?
2. Schema version hiện tại, migration ledger và sample payload?
3. Phiên bản nào **đọc** và phiên bản nào **ghi** dữ liệu lỗi?
4. Có task V1/background job/consumer cũ chưa được retire?
5. Có partial writes/concurrency/idempotency issue?
6. Rollback image hiện tại có **an toàn về mặt dữ liệu**?
7. Có cần fix-forward, compensation hay database-native recovery?
8. Sau giải pháp, compatibility matrix và data invariants có PASS?

## 51. Quan sát trong giai đoạn V1/V2 cùng tồn tại

Các tín hiệu nên có **phân tách theo application version và data contract version**:

| Metric/trace | Tác dụng | Khi nào cần dừng rollout? |
| --- | --- | --- |
| `request_errors_by_version` | Biết lỗi V1 hay V2. | Lỗi mới tăng đáng kể ngoài SLO. |
| `db_query_error_by_version` | Phát hiện schema mismatch. | Unknown-column/constraint errors tăng. |
| `data_format_parse_failure` | Biết phiên bản reader không parse được payload nào. | Có payload v2 không được V1 xử lý trong rollback window. |
| `dual_write_mismatch_count` | Phát hiện hai biểu diễn lệch. | Vượt mức cho phép hoặc tăng liên tục. |
| `backfill_progress/lag` | Biết migration dữ liệu đến đâu. | Lag vượt thời gian chuyển phiên bản hoặc backlog tăng. |
| `queue_dlq_depth` | Phát hiện poison messages và retry loops. | Tăng theo release/event-version mới. |
| `idempotency_conflicts` | Theo dõi duplicate processing và recovery. | Side effects bất thường. |
| `session_decode_errors` | Tác động lên người dùng khi đổi session format. | Đột ngột tăng sau canary switch. |
| `old_writer_active_count` | Xác nhận đã retire toàn bộ V1 writers. | **Không contract** nếu vẫn còn old writers. |
| `migration_lock_waits` | Phát hiện DDL/blocking migration. | Latency/availability vượt SLO. |
| `data_invariant_violations` | Tính toàn vẹn nghiệp vụ. | Vi phạm invariant quan trọng dù HTTP 200. |

### Ghi nhãn đủ, nhưng tránh cardinality bùng nổ

Nên gắn metric labels như `app_version`, `data_contract_version`, `environment` hoặc `service`. **Không đưa user ID, order ID, token hoặc raw payload** vào high-cardinality metric labels. Với một số IDs, dùng logs/traces có phân quyền và retention phù hợp.

### Ba câu hỏi ở dashboard release

1. V1/V2 nào đang đọc/ghi nguồn dữ liệu?
2. Có bản ghi/hợp đồng mới nào **không đọc được bởi rollback target**?
3. Đã thực sự đóng cửa sổ rollback chưa, hay vẫn có old jobs/consumers?

## 52. Các bài kiểm thử có giá trị nhất trước khi contract

Không nên chỉ test `ALTER TABLE` thành công. Những phép thử quan trọng:

### A. Tương thích với dữ liệu thật ở mức cấu trúc

- Fixtures chứa `NULL`, empty strings, unknown enums và dữ liệu từ các schema versions trước.
- Dữ liệu cũ thiếu optional fields/định dạng ngày tháng khác.
- Tính toán số tiền, timezone, locale/precision và semantic invariants.
- Record lớn, malformed payload và cách xử lý gracefully.

### B. Tương thích trong quá trình overlap

- V1 đọc record từ writer V2.
- V2 đọc record từ writer V1.
- V1 ghi giữa backfill và V2 read.
- V1/V2 update cùng record với conflict detection.
- Idempotent retries, message replay và DLQ.
- Rollback sau khi V2 **đã có writes thật** vào test DB.

### C. Thử quá trình hồi phục

- Rollback V1 trên schema **S2 đã expand**, không đổi database về S1.
- Chạy delayed V1 worker đã bị hold.
- Restore snapshot staging, xác minh checksum/count/invariants.
- Roll-forward bản fix nếu không còn rollback V1 an toàn.
- Đánh giá cleanup/contract migrations sau khi retire gate thực sự đạt.

**Mục tiêu của test không phải chứng minh bằng một case rằng “mọi dữ liệu đều tương thích”, mà tạo bằng chứng đủ cho các rủi ro quan trọng và xác định rõ những phần chưa được kiểm chứng.**

## 53. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một rolling update có thể khiến V1 và V2 cùng đọc/ghi database?

*Gợi ý:* Replicas/tasks được thay từng phần, background jobs và consumers cũ có thể còn hoạt động.

**Câu 2.** V2 đọc được record V1 có đủ đảm bảo rollback về V1 không?

*Gợi ý:* Không. Cần V1 đọc/ghi được **dữ liệu V2 đã tạo**.

**Câu 3.** Ô nào trong compatibility matrix đặc biệt quan trọng cho rollback V1?

*Gợi ý:* Writer V2 → Reader V1.

**Câu 4.** Thêm `TEXT NULL` thường an toàn hơn `TEXT NOT NULL` không default với writer cũ vì sao?

*Gợi ý:* Writer V1 chưa biết cột mới vẫn chèn record được.

**Câu 5.** Vì sao `SELECT *` có thể làm V1 lỗi sau `ADD COLUMN`?

*Gợi ý:* Unpack/mapping theo vị trí/số cột có thể thay.

**Câu 6.** V2 dual-write `name`/`display_name` có đủ khi V1 vẫn cập nhật `name` không?

*Gợi ý:* Không. V1 writer có thể làm `display_name` stale.

**Câu 7.** Expand–migrate–contract gồm những bước gì?

*Gợi ý:* Thêm cấu trúc tương thích, chuyển dữ liệu/độc giả và loại bỏ cấu trúc cũ sau retire gate.

**Câu 8.** Có nên drop cột cũ ngay sau khi 100% HTTP replicas đã lên V2?

*Gợi ý:* Chưa chắc; còn workers, cron, old consumers và rollback window.

**Câu 9.** Vì sao dual-write vào hai services có thể tạo partial state?

*Gợi ý:* Không có ACID transaction chung nếu chỉ gọi hai API.

**Câu 10.** Một consumer V1 gặp enum mới trong queue thì nên làm gì?

*Gợi ý:* Contract/versioned routing, fallback theo semantics hoặc DLQ; tránh retry vô hạn.

**Câu 11.** Cache Redis có được xem là “không cần tương thích” vì có TTL không?

*Gợi ý:* Không. Session và cached values có thể tồn tại trong overlap và gây lỗi.

**Câu 12.** Hai app containers cùng mount SQLite file có bảo đảm safe concurrent writes không?

*Gợi ý:* Không; kiểm engine/locking/filesystem, lab dùng tuần tự.

**Câu 13.** Vì sao hai PostgreSQL containers không được tự mở cùng data directory read-write?

*Gợi ý:* Data directory concurrency/locking không phải cơ chế HA; dùng DB-native replication/cluster.

**Câu 14.** Swarm dùng local volume `data` trên Node A và Node B có chắc cùng bytes không?

*Gợi ý:* Không, local volumes có host scope.

**Câu 15.** Migration chạy ở mọi replica lúc startup có nguy cơ gì?

*Gợi ý:* Race, lock contention và DDL lặp; cần migration owner/lock.

**Câu 16.** `start-first` có nghĩa bản cũ đã ngừng trước khi bản mới ghi dữ liệu không?

*Gợi ý:* Không; nó tạo overlap.

**Câu 17.** `docker service rollback` có tự rollback schema SQLite/PostgreSQL không?

*Gợi ý:* Không. Nó khôi phục service specification, không undo data writes/DDL.

**Câu 18.** V2 ghi dữ liệu làm V1 không đọc được; rollback ngay image V1 có an toàn không?

*Gợi ý:* Chưa. Cần đánh giá contract, fix-forward hoặc recovery strategy.

**Câu 19.** Lab V2 thêm `note` nullable; tại sao V1 vẫn chèn được row?

*Gợi ý:* `INSERT INTO items(name) ...` và cột `note` không bắt buộc.

**Câu 20.** Lab V1 có `SELECT id,name`; vì sao vẫn đọc được row có `note`?

*Gợi ý:* V1 chỉ đọc các cột đã biết; extra column không làm thay đổi mapping.

**Câu 21.** `docker compose run --rm` xóa one-shot container; named volume có mất không?

*Gợi ý:* Named volume vẫn tồn tại trừ khi bị xóa riêng.

**Câu 22.** Nếu `docker compose down -v` được chạy trên project có DB thật, rủi ro gì?

*Gợi ý:* Named/anonymous volumes thuộc project có thể bị xóa; không dùng khi troubleshooting.

**Câu 23.** Một migration có exit code 0 nghĩa rollback V1 được không?

*Gợi ý:* Không. Phải chạy compatibility matrix và test data semantics.

**Câu 24.** Tại sao cần pin image digest và ghi schema version trong cùng release record?

*Gợi ý:* Một cái xác định artifact code, cái kia xác định dữ liệu mà code phải hiểu.

## 54. Checklist triển khai an toàn khi dữ liệu dùng chung

- [ ] Xác nhận chính xác service/Engine/cluster và các nguồn dữ liệu dùng chung.
- [ ] Liệt kê mọi V1/V2 readers/writers: HTTP, workers, schedulers, jobs và mobile/third-party clients khi phù hợp.
- [ ] Ghi hợp đồng đọc/ghi/schema/ngữ nghĩa cho cả hai phiên bản.
- [ ] Compatibility matrix Writer V1/V2 × Reader V1/V2 đã được test.
- [ ] Tính toán rõ cửa sổ mixed-version và rollback support window.
- [ ] Không drop/rename cột cũ trước khi old readers/writers nghỉ.
- [ ] Thêm nullable/default fields sau khi kiểm tác động old writers.
- [ ] Không giả định thêm cột luôn an toàn nếu ORM dùng `SELECT *`/positional mapping.
- [ ] Migrations được review, có version ledger và checksums/lock khi cần.
- [ ] Migrations chạy một lần từ job/owner có kiểm soát, không đồng thời ở mọi replica.
- [ ] DDL/online schema change đã được thử theo DB engine/version thực.
- [ ] Backfill có batch/chunk, checkpoint, retry, progress metric và pause/resume.
- [ ] Có source-of-truth rõ cho các fields đã dual-write.
- [ ] Old writer updates không làm newer representation bị stale.
- [ ] Nếu dual-write qua hệ thống khác nhau, có outbox/idempotency/reconciliation.
- [ ] Consumer cũ có kế hoạch đọc event mới hoặc versioned queue/topic routing.
- [ ] Có giới hạn retry và DLQ handling với poison messages.
- [ ] V1/V2 thống nhất idempotency/concurrency strategy cho shared records.
- [ ] Cache/session format/TTL/namespace compatible trong traffic overlap.
- [ ] Data file format có version và write atomicity/locking phù hợp.
- [ ] Không dùng hai DB servers độc lập cùng data directory khi engine không hỗ trợ.
- [ ] Nếu dùng volume local trên Swarm, có placement/storage plan thật.
- [ ] Từng rollout stage có synthetic traffic và data-invariant checks.
- [ ] App healthcheck không tự chạy destructive migration.
- [ ] Feature flags có rollout plan, audit và biết rõ data side effects.
- [ ] Không giả định `start-first` là bảo đảm zero downtime hoặc không có data races.
- [ ] Có backup/snapshot nhất quán và đã test restore.
- [ ] Rollback plan đánh giá **khả năng đọc/ghi của V1 trên data S2**.
- [ ] Nếu rollback V1 không còn an toàn, có fix-forward/recovery plan đã phê duyệt.
- [ ] Container/image references được pin bằng digest, có artifact cũ để quay lui.
- [ ] Release record nối image digest, migration IDs và data contract version.
- [ ] Không để pipeline contract schema chạy tự động ngay sau deploy nếu chưa đạt retire gate.
- [ ] Không có hidden V1 writers/cron/queue consumers trước contract.
- [ ] Logs/metrics phân tách app version, data contract và lỗi parse/schema.
- [ ] Khi alert, ưu tiên giữ evidence và ngăn ghi phá dữ liệu thay vì restore mù quáng.
- [ ] Test replay/rollback khi V2 đã thực sự ghi records vào test database.
- [ ] Lab dùng Docker context local, dữ liệu giả, không publish ports hoặc dùng secrets thật.
- [ ] Cleanup chỉ đúng tài nguyên lab đã xác minh; không chạy `volume prune` hoặc `down -v` trên hệ thống quan trọng.

## 55. Tổng kết

Trong Docker, **nâng phiên bản container không đồng nghĩa nâng phiên bản dữ liệu một cách tức thời hoặc đảo ngược được**. Rolling update, canary, blue/green, Compose recreate và Swarm rollback đều có thể để V1/V2 cùng truy cập database, queue, cache hoặc volume trong một khoảng thời gian. Vì vậy mỗi release cần thiết kế hợp đồng **reader–writer compatibility**, không chỉ test ứng dụng V2 chạy độc lập.

Quy trình an toàn thường là **expand schema tương thích → xác minh V1 vẫn chạy → triển khai V2 → đọc/ghi hỗn hợp → backfill/reconcile → retire V1 và các jobs cũ → đóng cửa sổ rollback → contract ở giai đoạn sau**. Đặc biệt, đổi tên một field bằng dual-write cần giải quyết **old writer cập nhật dữ liệu** và xác định source-of-truth; nếu không dữ liệu mới có thể bị stale dù không có lỗi SQL.

**Rollback Docker image hoặc service spec không tự rollback database, file hay side effects.** Khi dữ liệu V2 đã vượt hợp đồng V1 hiểu được, cần đánh giá fix-forward, compensation hoặc database-native recovery; không chạy down-migration/restore mù quáng. Tính tương thích cũng không giúp ích nếu task được mount vào nguồn storage khác hoặc hai writers cạnh tranh không có concurrency control.

Trong lab, hai image V1/V2 dùng cùng SQLite named volume chứng minh một schema thay đổi **additive** (`note` nullable) có thể cho phép V1/V2 đọc và ghi dữ liệu xen kẽ, và V1 tiếp tục hoạt động **mà không cần đảo schema**. Đây là bài tập kiểm chứng data contract tuần tự, không thay thế concurrency/HA testing trong production.

Điểm cần nhớ: **ổn định deployment = code version đúng + data contract đúng + storage identity đúng + migration/rollback được kiểm chứng + quan sát nghiệp vụ**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): named/anonymous volumes, lifecycle, mounts, data persistence và copy-up.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host paths, obscured data, permissions và caveats.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): named volume definitions, external scope và lifecycle.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off commands, `--rm` và service configuration.
- [Docker CLI — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): named volumes và hành vi `-v`.
- [Docker Docs — Swarm rolling updates](https://docs.docker.com/engine/swarm/swarm-tutorial/rolling-update/): service task rollout theo nhóm, delay và failure behavior.
- [Docker Docs — Deploy services to Swarm](https://docs.docker.com/engine/swarm/services/): `start-first`/`stop-first`, health, rollback và task lifecycle.
- [Docker CLI — docker service rollback](https://docs.docker.com/reference/cli/docker/service/rollback/): previous service specification, không khôi phục database.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image identities/metadata.
- [SQLite Documentation — ALTER TABLE](https://www.sqlite.org/lang_altertable.html): `ADD COLUMN`, schema evolution và constraints.
- [SQLite Documentation — Transaction](https://www.sqlite.org/lang_transaction.html): transactions, locks, multi-reader/single-writer behavior.
- [SQLite Documentation — How To Corrupt Your Database Files](https://www.sqlite.org/howtocorrupt.html): nguy cơ locking/filesystem/network storage và backup.
- [PostgreSQL Documentation — ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html): lock/DDL semantics và column changes trên PostgreSQL.
- [PostgreSQL Documentation — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): database concurrency và schema migration locks.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/): event streams, consumer groups và delivery/replay.
- [Protocol Buffers — Updating a message type](https://protobuf.dev/programming-guides/proto3/#updating): field numbers, reserved fields và compatibility.
- [Confluent Schema Registry — Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html): backward/forward/full schema compatibility modes.
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): idempotency, retries và side effects.
