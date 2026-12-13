# Triển khai nhiều phiên bản ứng dụng cùng sử dụng dữ liệu

> **Chương:** Tiến hóa lược đồ  
> **Module:** DATA_ORIENTED_PROGRAMMING — tìm hiểu cách lập trình lấy dữ liệu làm trung tâm, biểu diễn rõ hợp đồng, giảm trạng thái biến đổi không cần thiết và tách xử lý khỏi mô hình dữ liệu. Bài học tập trung vào việc duy trì đúng dữ liệu khi nhiều phiên bản ứng dụng, API, worker và dịch vụ cùng hoạt động; các lựa chọn được liên hệ với bố trí bộ nhớ, ECS, xử lý theo lô và hiệu năng khi thích hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao triển khai phần mềm không đồng nghĩa tất cả tiến trình lập tức đổi sang cùng một phiên bản.
2. Xác định các cặp **producer–consumer**, **reader–writer**, **phiên bản ứng dụng–phiên bản lược đồ** cùng tồn tại.
3. Kiểm tra tương thích theo hai chiều: reader mới đọc dữ liệu cũ và reader cũ đọc dữ liệu do writer mới tạo.
4. Thiết kế chuỗi **expand → migrate → contract** để thay đổi schema mà không phá vỡ những phiên bản đang chạy.
5. Quản lý migration theo thứ tự, dữ liệu thiếu/default, dual-read/dual-write, tính nguyên tử và độ mới của dữ liệu.
6. Lập kế hoạch backfill, kiểm tra nhất quán và xử lý idempotency trên dữ liệu lớn.
7. Định nghĩa cửa sổ rollback và điều kiện được phép xóa trường hoặc chuyển sang định dạng mới.
8. Phân biệt schema của database, API, event, cache, snapshot, file và network protocol.
9. Viết decoder theo version trong TypeScript, xác thực input dạng `unknown` và chuẩn hóa thành một domain model nội bộ.
10. Thiết kế compatibility matrix, test liên phiên bản, quan sát rollout và tiêu chí go/no-go.
11. Nhận diện tác động của backfill, serialization, copy, memory retention và data layout đối với hiệu năng.
12. Xây dựng chính sách phiên bản cho client offline, consumer chậm, job đang chạy và các bản ghi còn lưu lâu dài.

## 2. Vấn đề thực: phiên bản ứng dụng không đổi đồng thời

Một hệ thống có ba instance API, một queue worker và một database dùng chung. Trong lúc rolling deployment, một phần instance vẫn chạy `v1`, phần còn lại đã chạy `v2`:

```text
Client
  |
  v
Load balancer
  |---- API v1 ----|
  |---- API v2 ----|---- Shared database
  |---- API v1 ----|
                     |
Queue ── Worker v1 --|
      └─ Worker v2 --|
```

Ngay cả khi release code `v2` được xây dựng thành công, hệ thống chưa nhất thiết đã chuyển hoàn toàn sang v2. Các tiến trình v1 vẫn có thể:

- Ghi hàng mới theo schema cũ.
- Cập nhật hàng do v2 tạo.
- Đọc cache hoặc event được phát bởi v2.
- Tiếp tục xử lý một job bắt đầu trước lúc deploy.
- Retry một message từ nhiều giờ trước.
- Phục vụ client cũ không thể nâng cấp ngay.

Nếu v2 đổi tên một trường trong database rồi xóa trường cũ ngay, instance v1 có thể lỗi. Nếu v2 thay định dạng event nhưng không duy trì decoder cũ, worker v1 có thể không xử lý được message mới.

**Thay đổi schema trong môi trường nhiều phiên bản là một giao thức phối hợp về dữ liệu và thời gian, không chỉ là lệnh chỉnh bảng.**

### 2.1. Ba dạng cùng tồn tại

| Dạng | Ví dụ | Rủi ro |
| --- | --- | --- |
| Nhiều process version | API v1 và v2 dùng chung bảng | Writer cũ không biết cột mới |
| Nhiều data version | Record cũ và mới trong cùng storage | Reader mới bỏ sót dữ liệu cũ |
| Nhiều protocol version | Client v1, service v2, worker v1 | Message/response không giải mã được |

Một release có thể phải giải quyết cả ba dạng cùng lúc.

### 2.2. Quy tắc trọng tâm

Một thay đổi được coi là an toàn cho triển khai nhiều phiên bản khi **mọi tổ hợp reader/writer còn được phép xuất hiện trong cửa sổ rollout đều thực hiện đúng hợp đồng**. Test riêng v1 và riêng v2 là chưa đủ; phải test cả tương tác chéo.

## 3. Thuật ngữ và phạm vi version

- **Ứng dụng v1/v2:** phiên bản code đang chạy. Không nhất thiết trùng số version của database.
- **Database schema:** cấu trúc bảng/cột/index/constraint được server database áp dụng.
- **Wire schema:** cấu trúc JSON, binary, event hoặc API payload truyền giữa các bên.
- **Producer/writer:** phía tạo hoặc ghi dữ liệu.
- **Consumer/reader:** phía đọc và diễn giải dữ liệu.
- **Domain model:** biểu diễn hợp lệ dùng bên trong ứng dụng sau parse/validate/normalize.
- **Compatibility:** khả năng một reader xử lý dữ liệu một writer tạo theo các quy tắc đã công bố.
- **Backfill:** điền dữ liệu mới cho các bản ghi đã tồn tại.
- **Cutover:** thời điểm chuyển nguồn đọc/ghi chính sang trường hoặc cấu trúc mới.
- **Expand:** mở rộng để cả code cũ và mới còn chạy được.
- **Contract:** loại bỏ phần schema cũ chỉ sau khi không còn phụ thuộc.
- **Feature flag:** công tắc điều khiển hành vi theo version/nhóm traffic.
- **Rollback:** quay về code/trạng thái trước đó theo một kế hoạch an toàn.

### 3.1. Version của code khác version của dữ liệu

```text
Application release: api-2026.12.1
Database migration: 20261213_add_display_name
Event schema: user-event/v2
Cache key: user-profile/v3
Persistent snapshot: world-snapshot/v5
```

Các số này không cần đồng bộ. Quan trọng là mapping hỗ trợ giữa chúng được định nghĩa và kiểm thử.

### 3.2. Compatibility là quan hệ giữa reader và writer

Định nghĩa rõ để tránh nhầm thuật ngữ:

- **New-reader/old-writer compatible:** reader v2 xử lý được dữ liệu writer v1 tạo.
- **Old-reader/new-writer compatible:** reader v1 xử lý được dữ liệu writer v2 tạo.

Một số tài liệu gọi hai chiều này là *backward compatibility* và *forward compatibility*. Vì thuật ngữ có thể được trình bày theo góc nhìn của producer hoặc consumer, trong kế hoạch triển khai hãy ghi cụ thể “reader v2 nhận writer v1” thay vì chỉ nói “backward compatible”.

## 4. Compatibility matrix: hợp đồng bắt buộc

Ví dụ hai thế hệ writer và reader:

| Reader \ Writer | Writer v1 | Writer v2 |
| --- | --- | --- |
| **Reader v1** | Phải hoạt động | Phải hoạt động trong giai đoạn còn reader v1 |
| **Reader v2** | Phải hoạt động khi writer v1 còn tồn tại hoặc dữ liệu cũ chưa migrate | Phải hoạt động |

Không phải mọi hệ thống cần duy trì cả bốn ô mãi mãi. Nhưng mọi ô xuất hiện trong một giai đoạn rollout phải được bảo đảm.

### 4.1. Lược đồ A và B không tự suy ra tương thích

Giả sử v1 chỉ biết:

```json
{
  "id": "U-01",
  "name": "Ngọc"
}
```

V2 muốn đổi sang:

```json
{
  "id": "U-01",
  "displayName": "Ngọc"
}
```

Nếu v2 xóa `name` ngay:

- Reader v1 tìm `name` và có thể nhận `undefined`.
- Reader v2 chỉ đọc `displayName` có thể bỏ dữ liệu v1.
- JSON với field mới không có nghĩa mọi client đều chấp nhận unknown properties.
- Database column rename có thể phá SQL query, ORM mapping và stored procedure.

### 4.2. Các thay đổi thường có rủi ro

| Thay đổi | Rủi ro khi nhiều version tồn tại | Điều cần cân nhắc |
| --- | --- | --- |
| Thêm field optional | Reader cũ có thể từ chối unknown field | Tolerant-reader contract / schema |
| Thêm field required | Writer cũ không tạo field | Default, staging, fallback |
| Xóa field | Reader cũ còn cần | Chỉ contract sau khi không còn reader cũ |
| Đổi tên field | Vừa mất tên cũ vừa thêm tên mới | Add + dual-write + backfill |
| Đổi kiểu `string` → `number` | Parser hoặc business logic khác nghĩa | Versioned decoder và migrate |
| Đổi đơn vị VND → xu | Giá trị cùng số nhưng khác nghĩa | Field mới, unit rõ, conversion |
| Đổi enum | Reader cũ không biết member mới | Unknown handling / feature gate |
| Đổi constraint | Writer cũ có thể vi phạm constraint mới | Xác minh dữ liệu và phiên bản writer |
| Xóa bảng/index | Code/query cũ còn dùng | Dependency inventory và rollout |
| Đổi key/ID | Quan hệ, cache và event có thể lệch | Stable identity, mapping |
| Đổi message framing | Reader cũ giải sai bytes | Version/discriminator |

**Không tự kết luận thêm một field là tương thích** nếu reader cũ dùng strict schema từ chối các field lạ.

## 5. Các ranh giới có thể đang giữ data version cũ

Một bản ghi cũ không chỉ nằm trong database chính:

- Database rows, indexes, materialized views.
- Backup, replica, CDC log và hệ thống phân tích.
- Cache key/value được giữ tới TTL.
- Message queue, dead-letter queue, retry topic.
- Event log dùng để replay.
- File import/export và snapshot.
- Trình duyệt hoặc ứng dụng mobile offline.
- Cron job, batch worker, script vận hành.
- Kết quả search index hoặc query được materialize.
- In-memory state của process chạy nhiều ngày.
- ID và component snapshot trong ECS/game simulation.

Một migration có thể “xong” ở bảng chính nhưng chưa an toàn khi xóa decoder v1 vì queue hoặc backup còn chứa dữ liệu cũ.

### 5.1. Chọn chiều dài hỗ trợ có chủ đích

Có thể quy định:

- API server hỗ trợ n và n−1 release trong tối đa hai lần rollout.
- Event consumer đọc v1/v2 cho tới khi retention của queue v1 hết.
- Mobile client cũ được hỗ trợ tối thiểu một khoảng thời gian xác định.
- Snapshot v1 được lưu bằng decoder/migration độc lập hoặc bị từ chối có thông báo rõ.
- Cache cũ bị expire hoặc invalidate trước khi loại decoder cũ.

Đây là ví dụ chính sách, không phải tiêu chuẩn bắt buộc. Cửa sổ thực tế phụ thuộc yêu cầu sản phẩm, lịch triển khai và retention.

## 6. Expand → migrate → contract: chuỗi an toàn

```mermaid
flowchart TD
  A["Đang chạy: code v1 + schema cũ"]
  B["EXPAND: thêm trường/cấu trúc tương thích"]
  C["Deploy v2 tương thích: đọc cũ, ghi định dạng phù hợp"]
  D["MIGRATE: backfill và kiểm tra nhất quán"]
  E["CUTOVER: chuyển reader/writer sau điều kiện an toàn"]
  F["CONTRACT: loại schema/decoder cũ"]
  A --> B --> C --> D --> E --> F
```

### 6.1. Expand

Thêm phần schema mới theo cách không làm hỏng code cũ:

- Thêm cột nullable, không xóa cột cũ.
- Thêm bảng mới hoặc index có kế hoạch lock/concurrency phù hợp.
- Bổ sung decoder v2 trong khi giữ decoder v1.
- Thêm event type/version mới nhưng duy trì consumer tương thích.
- Có default/fallback cho writer cũ.

Không thêm ràng buộc `NOT NULL` lên cột mà writer cũ không biết, trừ khi database có default/logic bảo đảm writer cũ vẫn đúng và thay đổi đã được kiểm tra.

### 6.2. Migrate

Dữ liệu cũ được chuyển dần sang representation mới:

- Backfill record tồn tại.
- Chuyển các cache hoặc invalidate.
- Reprocess events/snapshots nếu bắt buộc.
- Theo dõi tỉ lệ đã migrate và lỗi.
- Xử lý các write mới xen vào trong lúc backfill.

Migrate không nhất thiết là một câu lệnh duy nhất và không nên mặc định có thể khóa cả bảng trên dataset lớn.

### 6.3. Contract

Chỉ xóa field/constraint/API cũ sau khi:

1. Không còn reader cũ cần field.
2. Không còn writer cũ ghi field theo semantics cũ.
3. Dữ liệu đã migrate đủ và có chứng cứ.
4. Cache/queue/backup theo chính sách không còn cần codec cũ, hoặc có đường phục hồi.
5. Rollback policy cho phiên bản cũ không còn yêu cầu field đó.
6. Observability xác nhận hệ thống đang dùng path mới an toàn.

**Đến bước contract mới thực sự loại bỏ phần schema cũ.** Nhiều tổ chức tách bước này thành một release riêng để giảm blast radius.

## 7. Case study xuyên bài: đổi `name` thành `display_name`

Giả sử bảng PostgreSQL có:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    name TEXT NOT NULL
);
```

Code v1 đọc và ghi `name`. Code v2 muốn đổi tên trường thành `display_name` nhưng hàng triệu bản ghi đã tồn tại và nhiều instance vẫn chạy v1.

Mục tiêu:

- Không có gián đoạn khi rolling deployment.
- Không đọc giá trị cũ/stale do old/new writers thay nhau update.
- Có thể rollback code trước giai đoạn contract.
- Dữ liệu trong `name` và `display_name` có cùng nghĩa nghiệp vụ trong cửa sổ chuyển đổi.
- Không xóa field cho đến khi mọi consumer cũ đã hết phụ thuộc.

### 7.1. Giai đoạn P0 — hệ thống cũ

```text
Database: id, name
Application v1:
  READ name
  WRITE name
```

### 7.2. Giai đoạn P1 — mở rộng schema trước

```sql
-- PostgreSQL: thêm cột nullable, không đổi cột cũ.
ALTER TABLE users
ADD COLUMN display_name TEXT;
```

`display_name` bắt đầu có thể null. Writer v1 vẫn có thể insert/update `name` mà không biết cột mới.

**Lưu ý:** Câu lệnh đơn giản không bảo đảm không có lock. Database và version cụ thể có thể lấy metadata/DDL locks. Với bảng lớn, cần kiểm tra phương án deployment, thời gian lock và migration tooling của hệ thống thực.

### 7.3. Giai đoạn P2 — triển khai code mới có đường tương thích

Trong cửa sổ **writer v1 và writer v2 cùng tồn tại**, quy tắc an toàn của ví dụ là:

| Code | Đọc | Ghi |
| --- | --- | --- |
| v1 | `name` | `name` |
| v2 (compatibility mode) | `name` | `name` và `display_name` trong cùng transaction |

Vì writer v1 có thể cập nhật `name` nhưng không cập nhật `display_name`, reader v2 **không được ưu tiên `display_name` trong cửa sổ này**. Nếu ưu tiên, nó có thể đọc giá trị stale:

```text
T1: name="Mai", display_name="Mai"
T2: writer v1 cập nhật name="Lan"
T3: display_name vẫn là "Mai"
T4: reader v2 ưu tiên display_name → đọc sai "Mai"
```

Đây là lỗi phổ biến của dual-read nếu chỉ lấy “new field nếu khác null”.

### 7.4. V2 ghi đồng thời hai field

Một update trong một statement SQL:

```sql
-- PostgreSQL, parameter $1 là tên mới, $2 là user ID.
UPDATE users
SET name = $1,
    display_name = $1
WHERE id = $2;
```

Vì hai field được ghi trong cùng statement/transaction database, một update v2 đơn lẻ không để lại nửa hàng mới nửa hàng cũ sau commit. Nếu thực tế có nhiều bảng/dịch vụ hoặc event publish, tính nguyên tử phải được thiết kế riêng.

### 7.5. Giai đoạn P3 — xác nhận không còn writer v1 và backfill

Sau khi xác nhận mọi đường ghi đã được nâng cấp (API, job, cron, console admin, batch importer), đồng bộ dữ liệu cũ:

```sql
-- Minh họa cho bảng nhỏ hoặc chạy theo batch có kiểm soát.
UPDATE users
SET display_name = name
WHERE display_name IS DISTINCT FROM name;
```

**Chỉ đọc từ `display_name` sau khi không còn writer chỉ ghi `name`, backfill đã hoàn tất và các invariant được kiểm tra.** Với bảng lớn, dùng batch nhỏ, kiểm soát lock và tải database (phần sau).

### 7.6. Giai đoạn P4 — cutover reader mới

Sau khi dữ liệu đã nhất quán:

| Code còn tồn tại | Đọc | Ghi |
| --- | --- | --- |
| v1 reader (nếu còn) | `name` | Không còn v1 writer |
| v2 reader | `display_name` | `name` và `display_name` |

Nếu còn bất kỳ reader v1 nào, writer v2 vẫn phải duy trì `name`. Một feature flag có thể điều khiển thời điểm switch nguồn đọc để rollback dễ hơn.

### 7.7. Giai đoạn P5 — dừng ghi field cũ, rồi contract

Sau khi toàn bộ reader cũ không còn và không cần rollback code v1:

1. Chuyển writer v2 sang chỉ ghi `display_name`.
2. Quan sát một giai đoạn ổn định.
3. Xác nhận không còn query/dependency tham chiếu `name`.
4. Mới áp dụng constraint mới nếu cần và xóa field cũ ở release tách biệt.

```sql
-- Chỉ chạy sau khi mọi dependency và rollback path đã hết.
ALTER TABLE users
DROP COLUMN name;
```

Mọi bước DDL trên production cần đánh giá lock, replication, backup, ORM và migration tool trước khi chạy. Sau khi drop, rollback code v1 đơn thuần không còn an toàn; cần forward-fix hoặc một kế hoạch phục hồi dữ liệu/schema đã chuẩn bị.

## 8. Tại sao dual-write không tự giải quyết mọi vấn đề?

Dual-write có thể là giải pháp chuyển đổi, không phải một quy tắc vô điều kiện.

### 8.1. Hai trường trong cùng transaction

Nếu hai cột nằm cùng bảng, một statement hoặc transaction có thể cập nhật cùng nhau. Khi một phần không hợp lệ, toàn transaction rollback.

### 8.2. Hai hệ thống khác nhau

Nếu application ghi database rồi gửi event hoặc ghi search index, hai thao tác không tự nguyên tử:

```text
1. UPDATE database → COMMIT
2. SEND event → network error

Database đã có state mới, nhưng event chưa được phát.
```

Khi cần consistency giữa database và event bus, cân nhắc **transactional outbox**: ghi bản ghi outbox trong cùng transaction với thay đổi dữ liệu, rồi dispatcher publish và consumer xử lý idempotent.

### 8.3. Đảo thứ tự hoặc retry

Hai writer cùng update một field có thể xảy ra last-write-wins hoặc optimistic concurrency conflict. Nếu dùng version/revision, kiểm tra revision trước update:

```sql
-- Minh họa optimistic concurrency trên bảng có cột revision.
UPDATE users
SET name = $1,
    display_name = $1,
    revision = revision + 1
WHERE id = $2 AND revision = $3;
```

Lưu ý bảng trong mục 7 ban đầu chưa có `revision`; đây là biến thể cho hệ thống đã thêm cột và xử lý migration phù hợp. Caller phải kiểm tra số row được cập nhật; 0 row có thể là conflict.

### 8.4. Các ý nghĩa nghiệp vụ không thật sự đồng nhất

Nếu field mới không chỉ đổi tên mà đổi luôn semantics, dual-write đơn giản có thể sai. Ví dụ `name` là tên pháp lý, `displayName` là tên hiển thị tự chọn. Không được đồng bộ cưỡng ép hai field mãi mãi. Khi đổi nghĩa, định nghĩa mapping và thời điểm phân kỳ rõ thay vì dùng chiến lược rename.

## 9. Backfill trên dataset lớn

Backfill có thể ảnh hưởng latency, disk I/O, replication lag, locks, cache và hoạt động bình thường của DB.

### 9.1. Các yêu cầu tối thiểu

- **Idempotent:** chạy lại không làm sai dữ liệu.
- **Bounded:** mỗi lần xử lý có giới hạn records/bytes.
- **Restartable:** lỗi có thể khởi động lại mà không bỏ sót.
- **Observable:** có metric tiến độ và lỗi.
- **Race-aware:** không ghi đè update mới hợp lệ của ứng dụng.
- **Schema-aware:** decoder/mapping đúng phiên bản.
- **Throttled:** không làm mất ngân sách tài nguyên của production.

### 9.2. PostgreSQL batch update có giới hạn

Ví dụ đọc/khóa một batch các dòng chưa đồng bộ rồi cập nhật trong cùng statement:

```sql
-- PostgreSQL, chạy nhiều lần theo lịch có kiểm soát.
WITH batch AS (
    SELECT id
    FROM users
    WHERE display_name IS DISTINCT FROM name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET display_name = u.name
FROM batch
WHERE u.id = batch.id
RETURNING u.id;
```

`SKIP LOCKED` giúp tránh chờ những hàng đang bị transaction khác khóa. Tuy nhiên nó có thể tạm bỏ qua một số hàng; một batch trả 0 chưa đủ chứng minh toàn hệ thống đã hoàn tất nếu còn worker khác hoặc lock đang tồn tại.

Nếu một writer v1 vẫn đang chạy, backfill có thể sớm bị làm stale lại. Vì vậy chính sách cửa sổ writer và điều kiện cutover phải được kiểm soát song song.

### 9.3. Chạy với tốc độ có giới hạn

Có thể đặt:

- Số row/batch.
- Số batch/giây.
- Số worker backfill tối đa.
- Deadline/timeout.
- Ngưỡng pause khi p95 DB hoặc replica lag tăng.
- Tiêu chí dừng khi error rate cao.
- Trạng thái checkpoint và recovery.

Đừng chọn batch 500 như con số phổ quát; nó là giá trị minh họa, phải benchmark trên DB thực.

### 9.4. Backfill không phải snapshot bất biến

Trong lúc backfill đang chạy, ứng dụng có thể tiếp tục ghi. Cần xác định dữ liệu có thể đổi ra sao giữa lúc đọc và lúc ghi. Với phép rename trong ví dụ, backfill sau khi mọi writer còn lại đều ghi hai field trong cùng transaction giúp giảm nguy cơ overwrite. Với phép chuyển đổi làm mất thông tin, cần version guard hoặc giao thức compare-and-swap.

### 9.5. Kiểm tra tính nhất quán

```sql
-- Minh họa kiểm tra sai khác sau khi writer cũ đã dừng.
SELECT COUNT(*) AS inconsistent_rows
FROM users
WHERE display_name IS DISTINCT FROM name;
```

Đây là một invariant phù hợp **chỉ trong giai đoạn hai trường còn được yêu cầu có cùng nghĩa**. Sau khi field mới có semantics khác hoặc writer đã ngừng cập nhật `name`, query này không còn là tiêu chí đúng.

## 10. Điều kiện chuyển giai đoạn: đừng dựa vào cảm giác

| Cửa chuyển | Điều kiện tối thiểu |
| --- | --- |
| P0 → P1 | DDL tương thích v1; kiểm tra lock và rollback |
| P1 → P2 | Cột mới có ở tất cả DB/replica cần thiết; v2 writer tương thích |
| P2 → P3 | Không còn **writer v1** nào, kể cả worker/cron và lệnh queued |
| P3 → P4 | Backfill hoàn tất, consistency audit đạt, reader v2 đã kiểm thử |
| P4 → P5 | Không còn **reader v1**, cache/consumer cần field cũ đã xử lý |
| P5 → Drop | Không cần rollback code v1 và không còn dependency cũ |

Điều kiện phải được xác minh bằng deployment inventory, metrics, log truy cập schema, job registry hoặc các nguồn kiểm chứng vận hành phù hợp.

### 10.1. Triển khai zero downtime không có nghĩa zero risk

Mỗi bước vẫn có thể lỗi vì kết nối/replication hoặc vì schema contract không được hiểu đúng. Cần có kế hoạch pause, rollback flag, restore behavior và forward-fix. Tách các bước trong nhiều release giúp hạn chế ảnh hưởng một lần thay đổi.

### 10.2. Chỉ switch read sau backfill đủ

Khi reader v2 bắt đầu ưu tiên field mới, một số record có thể chưa backfill; nếu dùng fallback thì cần xác định trường hợp new field stale do writer cũ. Một chiến lược an toàn cho ví dụ là v2 đọc `name` trong toàn cửa sổ writer v1; chỉ sau barrier và backfill mới flip sang `display_name`.

## 11. Rollback và khả năng tương thích ngược với dữ liệu mới

Rollback code không nhất thiết rollback schema.

```text
Deploy v2
  |
  v
v2 đã ghi field mới / định dạng mới
  |
  v
Lỗi được phát hiện
  |
  v
Rollback code v1
  |
  v
V1 có đọc/ghi được dữ liệu còn lại không?
```

### 11.1. Rollback trong giai đoạn expand

Với `display_name` nullable và `name` còn giữ:

- Code v1 có thể đọc/ghi `name`.
- Dữ liệu mới được v2 ghi cùng `name` còn có thể đọc.
- Có thể tạm dừng v2 và giữ cột mới đến khi xử lý tiếp.
- Chưa cần thực hiện down migration phá dữ liệu.

Đây là một lý do để **ưu tiên rollback ứng dụng hơn là rollback DDL ngay lập tức**.

### 11.2. Rollback sau contract

Sau khi đã drop `name`, v1 không còn chạy được nếu query field đó. Một down migration có thể không khôi phục được mọi dữ liệu khi semantics đã thay đổi. Lúc này cần forward-fix, restore hoặc kế hoạch rollback khác được chuẩn bị riêng.

### 11.3. Phân biệt reversible và lossy migration

Đổi từ tên field sang tên khác với cùng value có thể đảo ngược trong một giai đoạn. Nhưng thay đổi:

- Gộp hai field thành một.
- Làm tròn `Float64` xuống `Float32`.
- Xóa giá trị unknown enum.
- Giảm precision thời gian.
- Loại bỏ raw event sau aggregate.
- Đổi một identifier không thể khôi phục.

có thể mất thông tin. Rollback data cần backup/mapping/replay thay vì giả định luôn có phép đảo.


## 12. API: version wire schema, không phụ thuộc TypeScript assertion

Cùng một bảng database có thể phục vụ nhiều phiên bản API. Database schema và public API schema **không nhất thiết phải thay đổi cùng thời điểm**. Một layer adapter có thể giúp tách chúng:

```text
Client v1 ──> API adapter v1 ──┐
                               ├─> Domain model ─> Storage
Client v2 ──> API adapter v2 ──┘
```

Ví dụ, public API v1 dùng `name`, public API v2 dùng `displayName`. Bên trong application có thể duy trì một model chuẩn hóa duy nhất.

### 12.1. Model miền ổn định

```ts
type UserProfile = Readonly<{
  id: string;
  displayName: string;
}>;

type UserV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  name: string;
}>;

type UserV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  displayName: string;
}>;
```

Các type này biểu diễn hợp đồng sau khi validate. Chúng không khiến dữ liệu từ network tự được xác thực.

### 12.2. Validate đầu vào dạng `unknown`

```ts
function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; message: string };

function nonEmptyName(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim().length > 0 &&
    value.length <= 200;
}

function decodeUser(
  input: unknown
): DecodeResult<UserProfile> {
  if (!isRecord(input)) {
    return { ok: false, message: "Expected object" };
  }

  if (!nonEmptyName(input.id)) {
    return { ok: false, message: "Invalid id" };
  }

  if (input.schemaVersion === 1) {
    if (!nonEmptyName(input.name)) {
      return { ok: false, message: "Invalid v1 name" };
    }

    return {
      ok: true,
      value: {
        id: input.id,
        displayName: input.name
      }
    };
  }

  if (input.schemaVersion === 2) {
    if (!nonEmptyName(input.displayName)) {
      return {
        ok: false,
        message: "Invalid v2 displayName"
      };
    }

    return {
      ok: true,
      value: {
        id: input.id,
        displayName: input.displayName
      }
    };
  }

  return {
    ok: false,
    message: "Unsupported schemaVersion"
  };
}
```

Decoder trên chấp nhận extra properties, nhưng kiểm tra discriminator và field bắt buộc. Đây là **một chính sách cụ thể**, không phải quy tắc cho mọi API. Nếu API yêu cầu cấm unknown fields vì an toàn hoặc lỗi chính tả, phải thêm strict property validation.

### 12.3. Tách encode theo contract của client

```ts
function encodeUserV1(user: UserProfile): UserV1 {
  return {
    schemaVersion: 1,
    id: user.id,
    name: user.displayName
  };
}

function encodeUserV2(user: UserProfile): UserV2 {
  return {
    schemaVersion: 2,
    id: user.id,
    displayName: user.displayName
  };
}
```

Một server v2 có thể xuất response theo phiên bản client yêu cầu, trong phạm vi chính sách hỗ trợ. Client v1 không nên bị ép nhận v2 payload nếu nó không có decoder tương ứng.

### 12.4. Kiểm thử decoder và encoder

```ts
function requireProfile(
  input: unknown
): UserProfile {
  const result = decodeUser(input);

  if (!result.ok) {
    throw new Error(result.message);
  }

  return result.value;
}

const user: UserProfile = {
  id: "U-01",
  displayName: "Ngọc"
};

const fromV1 = requireProfile(encodeUserV1(user));
const fromV2 = requireProfile(encodeUserV2(user));

if (
  fromV1.id !== user.id ||
  fromV1.displayName !== user.displayName ||
  fromV2.id !== user.id ||
  fromV2.displayName !== user.displayName
) {
  throw new Error("Round-trip contract mismatch");
}
```

Đây là kiểm tra cơ bản. Test hoàn chỉnh còn cần malformed input, null/missing, unknown version, Unicode, kích thước lớn, dữ liệu ngoài miền và bất kỳ quy tắc quyền truy cập nào.

### 12.5. Vì sao không dùng `as UserV2`?

```ts
const data = JSON.parse(rawBody) as UserV2;
```

Type assertion không chạy runtime validation. Nếu `rawBody` có `schemaVersion=1` hoặc `displayName=null`, type ở compile time không bảo vệ ứng dụng. Tại ranh giới dữ liệu chưa tin cậy, dùng decoder từ `unknown`.

### 12.6. Không cần công bố số version trong mọi payload

Một số API dùng URL `/v1`, media type hoặc HTTP content negotiation thay vì `schemaVersion` trong body. Điều cốt lõi là producer và consumer biết **đang dùng hợp đồng nào**. Với event log, discriminator ở envelope thường hữu ích vì record có thể được lưu và replay sau nhiều năm.

## 13. Optional, required, null và default qua nhiều phiên bản

Các trường hợp sau có nghĩa khác nhau:

```json
{}
```

```json
{ "displayName": null }
```

```json
{ "displayName": "" }
```

```json
{ "displayName": "Ngọc" }
```

Nếu field mới là required ở v2 trong khi writer v1 không biết nó, việc thêm required constraint quá sớm sẽ phá writer v1.

### 13.1. Một kế hoạch làm field required

1. Thêm field nullable/optional, không phá writer cũ.
2. Cập nhật writer mới điền field.
3. Backfill record cũ.
4. Kiểm tra không còn writer không điền field.
5. Theo dõi không còn row null.
6. Mới áp `NOT NULL` hoặc validation bắt buộc theo điều kiện DB/runtime.

### 13.2. Database default không thay domain rule

Giả sử thêm `countryCode` với default `"VN"`. Default chỉ đúng nếu mọi bản ghi cũ thực sự có thể gán `VN` theo nghiệp vụ. Nếu không, việc lấp mặc định có thể làm dữ liệu sai một cách yên lặng.

Các loại default:

- **Technical default:** giá trị an toàn do contract định nghĩa.
- **Business default:** giá trị có nghĩa nghiệp vụ thực tế.
- **Migration placeholder:** biểu diễn tạm “chưa biết”, cần loại bỏ trước cutover.
- **Derived value:** tính từ field khác theo quy tắc và version.

Không tráo một placeholder thành một sự thật nghiệp vụ.

### 13.3. Missing vs null trong JSON và SQL

Trong JSON, không có property khác với property có giá trị `null`. Trong SQL, `NULL` biểu diễn giá trị unknown/absent trong một cột hiện diện. Ở boundary, adapter phải quy định mapping; không giả định `undefined` trong JavaScript, missing JSON và SQL NULL tự tương đương mọi lúc.

### 13.4. Renaming và dual-read precedence

Nếu cùng payload chứa `name` và `displayName` mà chúng khác nhau, reader phải có chính sách:

- Từ chối do conflict.
- Chọn một nguồn sự thật rõ theo phase.
- Dựa trên revision/timestamp có kiểm chứng.
- Dùng mapping/repair job trước khi chấp nhận.

Một biểu thức `newField ?? oldField` không chứng minh giá trị mới hơn. Mục 7 đã cho thấy vì sao trường mới có thể stale khi writer cũ còn chạy.

## 14. Event schema: producer mới và consumer cũ

Message queue làm cửa sổ mixed-version dài hơn vòng đời deploy. Event v1 đã lưu có thể được retry/replay sau nhiều tuần, trong khi producer v2 phát event mới.

### 14.1. Envelope có version

```json
{
  "eventId": "evt-1024",
  "eventType": "UserDisplayNameChanged",
  "schemaVersion": 2,
  "occurredAt": "2026-12-01T10:00:00Z",
  "payload": {
    "userId": "U-01",
    "displayName": "Ngọc"
  }
}
```

Envelope giúp consumer chọn đúng decoder. Nhưng version tag tự nó không làm consumer v1 hiểu v2.

### 14.2. Các chiến lược event migration

| Chiến lược | Cách hoạt động | Đánh đổi |
| --- | --- | --- |
| Cùng event type, thêm optional field | Consumer cũ bỏ qua field mới nếu contract cho phép | Strict decoder có thể lỗi |
| Event v2 type/version riêng | Consumer chọn decoder theo version | Tăng đường code và vận hành |
| Producer tạm phát cả v1/v2 | Phục vụ hai nhóm consumer | Có nguy cơ xử lý trùng và tăng traffic |
| Consumer v2 đọc cả v1/v2 | Replay được dữ liệu cũ | Giữ decoder/migration lâu hơn |
| Adapter trung gian | Chuyển v1 → canonical/v2 | Tăng CPU và chi phí vận hành |

Không phát đồng thời hai event nghiệp vụ tương đương rồi kỳ vọng consumer xử lý đúng nếu không có idempotency key/deduplication.

### 14.3. Idempotency và retry

Nếu message delivery là *at-least-once*, consumer có thể thấy một event nhiều lần. Khi migration phát song song v1 và v2 cùng ý nghĩa, cần stable event ID hoặc equivalence key để deduplicate theo đúng hợp đồng.

```text
Event identity: evt-1024
v1 representation → consumer cũ
v2 representation → consumer mới

Cùng một business action; không được tính hai lần
nếu chúng cùng tới một consumer.
```

### 14.4. Dead-letter queue và dữ liệu rất cũ

Trước khi loại decoder v1, xem:

- Retention của main queue.
- Dead-letter queue.
- Retry backlog.
- Event store/replay policy.
- Consumer downtime dài nhất được hỗ trợ.
- Tools backfill/data repair còn phát lại v1 không.

Nếu lịch sử cần replay, có thể phải giữ decoder v1 như một phần của data compatibility library dù ứng dụng không còn phát v1.

### 14.5. Transactional outbox

Khi một thay đổi database cần phát event:

```text
Database transaction:
  UPDATE users
  INSERT outbox(event data)
  COMMIT

Outbox dispatcher:
  read pending
  publish event
  mark delivered
```

Outbox giảm khoảng hở giữa cập nhật DB và việc lưu ý định phát event, nhưng publisher vẫn có thể gửi trùng khi retry. Consumer cần idempotency; đó không phải giao thức exactly-once toàn hệ thống.

## 15. API gateway, mobile client và phiên bản ngoài quyền triển khai

Rolling deploy server có thể hoàn tất trong một ngày; nhưng mobile app hoặc thiết bị offline có thể còn chạy v1 hàng tháng.

### 15.1. Chính sách hỗ trợ cũ

Có thể:

- Giữ endpoint `/v1` và `/v2`.
- Dùng content negotiation với media type có version.
- Dùng adapter v1 ↔ internal domain.
- Công bố thời điểm sunset và hỗ trợ graceful error.
- Từ chối client quá cũ theo kế hoạch có thông báo thay vì silently parse sai.

### 15.2. Offline write và sync sau nhiều ngày

Một app offline có thể lưu command theo schema v1. Khi kết nối trở lại server v2, server cần:

1. Nhận diện version payload.
2. Decode theo đúng hợp đồng v1.
3. Validate quyền và domain hiện tại.
4. Normalize/migrate sang command model đang dùng.
5. Kiểm tra conflict với server revision mới.
6. Thực hiện idempotently và trả trạng thái cụ thể.

Không áp dụng tự động một command cũ nếu thay đổi quy tắc nghiệp vụ đã khiến nó không còn hợp lệ.

### 15.3. Không để storage cũ quyết định API cũ

Một endpoint v1 có thể đọc dữ liệu từ schema DB mới qua adapter; không cần giữ mã SQL cũ trong suốt thời gian client v1 được hỗ trợ. Tách rõ version public contract và version storage để chủ động tiến hóa hệ thống.

## 16. Cache và index phụ phải tham gia rollout

Một cache có thể giữ object theo schema v1 trong khi code v2 kỳ vọng schema v2.

### 16.1. Version cache key

```text
user-profile:v1:U-01
user-profile:v2:U-01
```

Version namespace tách dữ liệu có layout khác nhau, giúp tránh việc reader v2 giải mã object cũ như v2. Nhưng có thêm các vấn đề:

- Cache duplication làm tăng retained memory.
- Khi ghi user, phải invalidate các key có liên quan.
- TTL phải đủ ngắn hoặc có migration rõ.
- Old reader phải đọc namespace phù hợp.
- Cache stampede khi toàn bộ key v2 còn lạnh.

### 16.2. Adapter đọc cache cũ

Một reader v2 có thể hỗ trợ decode cache v1 rồi normalize, nhưng cần xác định:

- Có phép chuyển đổi lossless không?
- Có lưu lại cache v2 sau khi chuyển không?
- Có giữ token version trong key/value không?
- Dữ liệu stale do write khác version được xử lý ra sao?
- Có tối đa bao lâu giữ decoder cache cũ?

Không chỉ đổi tên cache key rồi mong mọi value cũ được cập nhật.

### 16.3. Search index, materialized view và replica

Thay đổi DB table chưa chắc đã cập nhật search index, materialized view hoặc analytics mart. Cần:

- Data pipeline/CDC consumer cùng version.
- Reindex hoặc backfill index mới.
- Kiểm tra row count/checksum hoặc invariant.
- Xác định lag tối đa được chấp nhận.
- Chỉ cutover read khi index mới đã đủ và luôn được cập nhật.

Một hệ thống có thể đọc database đúng nhưng search index sai; đó vẫn là lỗi dữ liệu liên phiên bản.

## 17. Job dài, cron và dữ liệu trong hàng đợi

Một instance API v1 có thể không còn, nhưng job v1 vẫn có thể chạy:

- Worker giữ job trong memory và chưa restart.
- Scheduler phát command theo payload cũ.
- Retry đọc lại serialized task v1.
- Batch import có binary hoặc CSV template cũ.
- Admin script truy cập trực tiếp bảng và ghi field cũ.
- CDC connector đã cấu hình schema v1.

### 17.1. Inventory các đường ghi trước khi cutover

Lập danh sách:

| Đường ghi | Chủ sở hữu | Code/schema version | Đã chuyển? |
| --- | --- | --- | --- |
| API instance | Backend | v1/v2 | Theo deployment inventory |
| Queue worker | Background | v1/v2 | Theo worker heartbeat |
| Cron | Scheduler | v1/v2 | Theo scheduler config |
| Import tool | Data operation | Legacy/current | Theo pipeline version |
| Admin console | Internal UI | v1/v2 | Theo release |
| External integration | Đối tác | Contract version | Theo agreed window |

Việc kiểm tra “mọi pod mới đã Ready” không đảm bảo không còn script hoặc external writer cũ.

### 17.2. Long-running transaction

Một transaction bắt đầu dưới code v1 có thể commit sau khi v2 đã deploy. Cần có barrier cho:

- Transaction đang chạy.
- Pending write requests.
- Queued jobs có semantics old-only.
- Retry sau lỗi tạm thời.
- Consumer lag và CDC stream.

Chuyển field đọc quá sớm có thể tạo lỗi chỉ xảy ra một vài lần, rất khó tái hiện.

## 18. Database migration và tính khả dụng

Một migration đúng về SQL syntax vẫn có thể ảnh hưởng availability.

### 18.1. Lock và rewrite

Tùy engine, câu lệnh:

- Thêm cột.
- Thêm default.
- Đổi kiểu cột.
- Tạo index.
- Tạo hoặc validate constraint.
- Xóa cột/bảng.

có thể lấy locks hoặc phải rewrite/copy dữ liệu. Luôn đọc migration plan của database/version đang dùng và đo trên dataset đại diện trước khi chạy.

### 18.2. Giảm ảnh hưởng

- Tách DDL và data backfill.
- Dùng công cụ tạo index concurrently/online khi DB hỗ trợ.
- Tạo constraints theo chiến lược không phá writer cũ.
- Backfill theo batch có throttling.
- Đặt timeout/lock budget.
- Theo dõi replication lag, disk I/O, DB CPU và p95 query latency.
- Có hành động pause và rollback rõ từng pha.

**Đừng mở một transaction duy nhất cập nhật hàng triệu record chỉ vì migration script ngắn.**

### 18.3. Không giả định rename là metadata-only an toàn

Đổi tên cột có thể rất nhanh ở mức database, nhưng code v1 vẫn query tên cũ nên lỗi ngay. Một thao tác DB rẻ về CPU không đồng nghĩa tương thích khi rolling deploy.

### 18.4. Read replicas

Một số hệ thống có read replicas áp dụng DDL/data update với độ trễ. Nếu application v2 đọc từ replica chưa nhận field mới, query có thể lỗi hoặc đọc dữ liệu chưa backfill. Deploy gates cần xét topology thật: primary, replicas, analytics readers và cache.

## 19. DOP: giữ một model miền đã xác thực, nhiều adapter version

Tư duy data-oriented giúp tránh để mọi system hiểu nhiều phiên bản wire schema:

```mermaid
flowchart TD
  A["Wire v1 JSON"] --> D1["Decoder v1"]
  B["Wire v2 JSON"] --> D2["Decoder v2"]
  C["Snapshot v3 binary"] --> D3["Decoder v3"]
  D1 --> E["Domain model đã validate"]
  D2 --> E
  D3 --> E
  E --> F["Batch systems / ECS / analytics"]
```

### 19.1. Không để code tính toán phụ thuộc DTO cũ

Không nên để simulation system xử lý:

```ts
function updateUser(
  input: UserV1 | UserV2
): void {
  // Mỗi system tự phân nhánh theo schemaVersion.
}
```

Thay vào đó, decode/normalize ở boundary và truyền `UserProfile` đã được validate cho system. Khi thêm v3, chủ yếu sửa adapter chứ không chạm mọi vòng lặp xử lý.

### 19.2. Version field không phải business state

`schemaVersion=2` mô tả hình dạng payload, không nói customer đã hoàn tất onboarding hoặc tài khoản đã được xác minh. Không dùng schema version thay domain status.

### 19.3. Immutable snapshot và ownership

Nếu nhiều phiên bản reader cùng đọc một snapshot:

- Không mutate snapshot đang được consumer khác sử dụng.
- Có revision/epoch rõ để phát hiện dữ liệu cũ.
- Decoder tạo hoặc giữ một view với lifetime được công bố.
- Không reuse buffer khi consumer còn giữ view.
- Khi dùng mutable data store, cung cấp transaction/snapshot isolation tương ứng.

Một data contract đúng bao gồm cả **khi nào bytes/records vẫn hợp lệ**, không chỉ danh sách field.

## 20. Layout, ECS và snapshot khi nâng version

Schema evolution cũng áp dụng với component storage:

```ts
type PositionV1 = Readonly<{
  entityId: string;
  x: number;
  y: number;
}>;

type PositionV2 = Readonly<{
  entityId: string;
  xMeters: number;
  yMeters: number;
  coordinateSystem: "world";
}>;
```

Nếu đổi đơn vị hoặc hệ tọa độ, phải có converter rõ. Việc đổi tên field đơn thuần không bảo đảm value tương đương.

### 20.1. Runtime handle và persistent ID

Trong ECS, entity handle dạng `(index, generation)` có thể bị tái sử dụng hoặc khác khi load world mới. Snapshot dùng cho save/replay lâu dài thường cần persistent entity ID hoặc mapping/epoch với hợp đồng riêng. Không serialize raw slot index rồi coi nó là identity bền vững.

### 20.2. Cột SoA và binary layout

Một snapshot lưu trực tiếp các cột `Float32Array` cần biết:

- Count và capacity có phân biệt không?
- Field order và byte order là gì?
- Numeric width có đổi giữa version không?
- Optional component có mask không?
- Dense row index liên hệ với entity ID ra sao?
- Component bị xóa trong quá trình encode có tạo snapshot không nhất quán không?

Khi schema đổi từ 2D sang 3D hoặc thêm rotation, reader cũ không được mặc nhiên giải mới theo stride cũ. Cần versioned serializer/decoder hoặc adapter.

### 20.3. Tương thích ngược và SIMD

Một representation mới thuận lợi SIMD có thể yêu cầu SoA/typed arrays, nhưng chuyển JSON DTO v1 sang SoA có chi phí pack/copy. Hãy đo cả conversion khi hai version còn tồn tại; không chỉ benchmark kernel SIMD mới.

## 21. Hiệu năng và bộ nhớ trong thời gian chuyển đổi

Giai đoạn mixed-version thường **tạm dùng nhiều tài nguyên hơn** trạng thái cuối:

| Hoạt động | Chi phí có thể tăng |
| --- | --- |
| Giữ hai cột cũ/mới | Disk/storage và index overhead |
| Dual-write | CPU, WAL/log, replication bytes |
| Backfill | Read/write I/O, locks, buffer pool pressure |
| Hai decoder | Binary size, testing, memory footprint |
| Adapter v1↔v2 | CPU conversion, intermediate allocations |
| Cache v1/v2 cùng sống | Retained memory và hit rate giảm |
| Đồng thời giữ v1/v2 messages | Queue bytes và retry complexity |
| SoA packing cho reader mới | Temporary buffers và copy |
| Tạo lại search index | Index build CPU, disk và lag |

### 21.1. Không tối ưu bằng cách phá hợp đồng

Việc ngừng ghi `name` có thể tiết kiệm I/O, nhưng nếu reader v1 còn chạy, đó là lỗi. Chỉ bỏ dual-write khi điều kiện contract được xác nhận.

### 21.2. Đo theo giai đoạn

Nên giữ baseline ở P0 rồi so:

- P1: DDL/index overhead.
- P2: dual-write CPU/WAL/query p95.
- P3: backfill throughput, replica lag và peak I/O.
- P4: hiệu năng reader mới.
- P5: giảm storage và chi phí sau contract.

### 21.3. Bộ nhớ trong migration

Một migration lưu đồng thời old DTO, new DTO và serialized bytes có thể tạo peak lớn. Nếu dữ liệu nhiều triệu row, xử lý theo batch có giới hạn, streaming/backpressure và tránh materialize toàn bộ dataset trong RAM.

### 21.4. Kiểm tra số học khi đổi kiểu

Đổi numeric representation từ `number` sang `Float32Array` hoặc `uint32` có thể mất precision/tràn. Với tiền tệ, IDs và timestamps, xác định integer range, scale và units trước migration. Data loss ở bước chuyển đổi không được che bằng việc hai phiên bản đều “đọc được”.

## 22. Observability và feature flags cho mixed-version rollout

Một rollout an toàn cần biết ai đang đọc/ghi gì và dữ liệu đang ở phase nào.

### 22.1. Các metric khuyến nghị

- Tỷ lệ instance API/worker theo release version.
- Số read/write theo field/schema version nếu quan sát được.
- Tỉ lệ message schema v1/v2 được sản xuất và tiêu thụ.
- Count/lag của DLQ/retry và consumer offsets.
- Số row chưa backfill, conflict hoặc invariant violation.
- Độ trễ đọc/ghi theo code version.
- Error rate do unknown field/version.
- Cache hit rate theo namespace v1/v2.
- DDL lock wait, DB CPU/I/O và replica lag.
- Data correction và rollback/replay incidents.
- Peak memory, GC và bytes in flight khi chuyển đổi.

Không log payload chứa dữ liệu nhạy cảm chỉ để đếm version. Có thể ghi metadata/schema version, counts và error paths đã được làm sạch.

### 22.2. Feature flags có giới hạn

Một số flags giai đoạn:

```text
enableDualWrite=true
readSource=legacy
enableBackfill=true
readSource=new
enableLegacyResponseAdapter=true
allowLegacyWriter=false
```

Đây là ví dụ tên flag, không phải một config đã triển khai. Flags phải có quy tắc phối hợp; nếu hai flag không tương thích cùng bật, hệ thống có thể tự phá tính nhất quán.

### 22.3. Không flip read theo phần trăm khi dữ liệu chưa nhất quán

Canary read-from-new cho 1% traffic chỉ an toàn khi 1% traffic được bảo đảm dữ liệu hợp lệ hoặc có cơ chế rollback/fallback đáng tin. Nếu v1 writer còn cập nhật old-only và new field stale, canary vẫn có thể trả sai. Feature flag không thay điều kiện data readiness.

### 22.4. Kill switch và rollback plan

Khi sai lệch vượt ngưỡng:

- Dừng cutover.
- Chuyển reader về nguồn cũ khi còn an toàn.
- Dừng backfill gây tải hoặc sửa logic lỗi.
- Không drop field trong lúc incident.
- Giữ các công cụ phát hiện/khôi phục dữ liệu.
- Đánh giá liệu writer mới đã tạo dữ liệu mà code cũ không hiểu chưa.


## 23. Kiểm thử tương thích: chạy cả tổ hợp reader/writer

Một bộ test chỉ chạy v2 với database mới sẽ bỏ sót lỗi phát sinh trong rolling deploy.

| Writer | Reader | Trạng thái mong đợi |
| --- | --- | --- |
| v1 | v1 | Hoạt động như baseline |
| v1 | v2 compatibility | Đọc old source, không đọc stale new field |
| v2 dual-write | v1 | V1 thấy field cũ đã được cập nhật |
| v2 dual-write | v2 | Đọc đúng theo phase hiện hành |
| v1 update sau v2 | v2 compatibility | V2 vẫn thấy cập nhật cuối ở old source |
| v2 sau backfill | v2 new-read | Không còn null/mismatch |
| v2 new-only | v1 reader còn sống | **Không được phép** |
| Event v1 lưu lâu | Consumer v2 | Decoder v1 còn hoạt động |
| Event v2 | Consumer v1 | Chỉ được phép nếu contract hỗ trợ |
| Event version không biết | Decoder bất kỳ | Từ chối hoặc xử lý theo policy rõ |

### 23.1. Các lớp test

1. Unit: codec, domain conversion, default và migration function.
2. Contract: producer/consumer theo version, unknown fields, null, enum.
3. Integration: API v1/v2 và worker v1/v2 cùng truy cập DB/queue thử nghiệm.
4. Migration: dữ liệu từ schema cũ, chạy expand/backfill/contract từng bước.
5. End-to-end: client, API, cache, worker và persistence có mixed versions.
6. Fault injection: retry, process chết, DB lag, partial failure và rollback.

### 23.2. Fixture cần có

- Record chỉ có field cũ.
- Record mới đã ghi cả hai field.
- Record có field mới null.
- Record **stale**: field cũ mới hơn field mới.
- Record có field mới khác nghĩa hoặc xung đột.
- Event v1 đã lưu, event v2, unknown version.
- Dữ liệu Unicode, boundary integer và null/missing.
- Update đồng thời, duplicate event và rollback sau khi v2 đã ghi.

**Test tự sinh dữ liệu bằng code v2 thường không bao phủ dữ liệu production do writer v1 để lại.**

## 24. Mô phỏng lỗi stale field trong TypeScript

Mô hình sau minh họa vì sao đọc field mới nếu khác null có thể sai khi writer cũ còn hoạt động.

### 24.1. Row và hai loại writer

```ts
type StoredUserRow = Readonly<{
  id: string;
  name: string;
  displayName: string | null;
  revision: number;
}>;

function writeV1(
  row: StoredUserRow,
  newName: string
): StoredUserRow {
  // V1 không biết displayName.
  return {
    ...row,
    name: newName,
    revision: row.revision + 1
  };
}

function writeV2Dual(
  row: StoredUserRow,
  newName: string
): StoredUserRow {
  return {
    ...row,
    name: newName,
    displayName: newName,
    revision: row.revision + 1
  };
}

function backfillFromLegacy(
  row: StoredUserRow
): StoredUserRow {
  return {
    ...row,
    displayName: row.name
  };
}
```

Đây chỉ là mô phỏng **tuần tự** trong bộ nhớ, không thay thế transaction, isolation hoặc optimistic concurrency ở database.

### 24.2. Reader theo từng phase

```ts
function readLegacy(row: StoredUserRow): string {
  return row.name;
}

function readV2Mixed(row: StoredUserRow): string {
  // Writer v1 còn chạy: old field là nguồn được chọn.
  return row.name;
}

function readV2Cutover(row: StoredUserRow): string {
  if (row.displayName === null) {
    throw new Error("Row chưa được backfill");
  }
  return row.displayName;
}
```

### 24.3. Test một chuỗi mixed-version

```ts
function assertSame(expected: string, actual: string): void {
  if (expected !== actual) {
    throw new Error("Mismatch: " + expected + " / " + actual);
  }
}

let row: StoredUserRow = {
  id: "U-01",
  name: "Mai",
  displayName: null,
  revision: 1
};

// Writer v2 ghi hai cột; reader cũ vẫn đọc được.
row = writeV2Dual(row, "Lan");
assertSame("Lan", readLegacy(row));

// Một writer v1 còn chạy update old-only.
row = writeV1(row, "Hà");

if (row.displayName === row.name) {
  throw new Error("Test phải tạo state stale");
}

// Trong mixed window v2 đọc old source nên đúng.
assertSame("Hà", readV2Mixed(row));

// Sau khi chặn hết writer v1, backfill.
row = backfillFromLegacy(row);
assertSame("Hà", readV2Cutover(row));

// V2 vẫn dual-write khi còn reader cũ.
row = writeV2Dual(row, "Ngọc");
assertSame("Ngọc", readLegacy(row));
assertSame("Ngọc", readV2Cutover(row));
```

Một fallback `displayName ?? name` đã trả `"Lan"` thay vì `"Hà"` ở thời điểm writer v1 cập nhật. **Giá trị non-null không có nghĩa là giá trị mới nhất.**

### 24.4. Property-based testing qua pha

Có thể sinh các chuỗi `writeV1`, `writeV2Dual`, `readLegacy` và `readV2Mixed` trước writer barrier; sau barrier, chỉ cho phép `writeV2Dual` và `backfill`. Khi field mới đã consistent, mới cho `readV2Cutover`.

Test hai nhóm:

- **Allowed sequences** luôn giữ invariant.
- **Forbidden sequences** (ví dụ writer v1 sau barrier) phải bị chặn hoặc cảnh báo.

Test rollback cần sử dụng cả row/event do v2 tạo, không chỉ fixture v1.

## 25. Chiến lược deploy: rolling, canary, blue-green

### 25.1. Rolling

Một phần instance v1 và v2 cùng chạy. Shared database, queues và caches phải hỗ trợ tổ hợp tương thích cho tới khi tất cả instance, worker và job cũ kết thúc.

### 25.2. Canary

Chuyển một nhóm traffic nhỏ sang v2 để quan sát. Canary giúp giới hạn blast radius nhưng **không sửa lỗi dữ liệu stale** nếu writer v1 vẫn tồn tại hoặc cache chưa migrate.

### 25.3. Blue-green

Hai môi trường blue/green có thể cùng hoạt động hoặc cần rollback. Nếu dùng chung DB, vẫn phải đảm bảo compatibility; nếu dùng DB riêng, phải thiết kế đồng bộ dữ liệu, cutover và ngăn hai writer độc lập tạo split-brain.

### 25.4. Shadow read

Có thể đọc đồng thời nguồn cũ và mới để so kết quả nhưng chỉ trả response từ nguồn cũ:

```text
Request
  |-- old read → response chính
  └-- new read → compare metric, không commit side effect
```

Cách này giúp phát hiện mismatch trước cutover, nhưng tăng DB load và phải xử lý time-of-check/race khi dữ liệu thay đổi giữa hai lần đọc. Có thể so trong cùng snapshot transaction hoặc dùng revision nếu cần.

### 25.5. Feature flags

Flag giúp tách deploy code khỏi thời điểm bật read-new hoặc write-new. Cần:

- Thứ tự flag hợp lệ.
- Quyền chỉnh flag và audit.
- Kill switch.
- Phiên bản code hiểu flag.
- Deadline xóa flag sau contract.

Không dùng random canary 1% với schema chưa ready; 1% người dùng vẫn có thể nhận sai dữ liệu.

## 26. Hai ví dụ thay đổi dữ liệu không chỉ là đổi tên

### 26.1. Đổi kiểu và đơn vị tiền

Giả sử v1 dùng `amountVnd`, v2 chuyển sang `amountMinor`. Không thể áp dụng bừa công thức `amountMinor=amountVnd*100` nếu currency/scale không được định nghĩa rõ.

Cần xác định:

- Currency code và đơn vị nhỏ nhất.
- Scale, rounding rule và miền integer.
- Có cần `BigInt` hoặc decimal library không.
- Dữ liệu cũ thiếu currency xử lý thế nào.
- Những reader/writer v1 nào còn dùng field cũ.
- Phép chuyển có mất thông tin hoặc overflow không.

Đổi `number` sang `Float32Array` có thể mất precision; không được coi là compatible nếu hợp đồng tiền tệ yêu cầu chính xác.

### 26.2. Thêm enum `PAUSED`

V1 biết `NEW`, `RUNNING`, `DONE`; v2 thêm `PAUSED`. Nếu v1 dùng exhaustive switch, message mới có thể bị từ chối hoặc xử lý sai.

Có thể:

- Chưa phát `PAUSED` cho tới khi toàn bộ consumer hỗ trợ.
- Dùng versioned event.
- Bổ sung unknown handling theo domain policy.
- Dùng adapter diễn giải có kiểm thử.

Không được tự chuyển `PAUSED` thành `RUNNING` chỉ để reader cũ không crash nếu hai trạng thái có semantics khác.

## 27. Runbook có điều kiện go/no-go

| Phase | Thao tác | Quan sát | Khi lỗi |
| --- | --- | --- | --- |
| Inventory | Thống kê read/write path và version | Đủ dependency hay chưa | Dừng kế hoạch |
| Expand | Thêm schema tương thích | DDL lock, error, replica | Giữ schema cũ, sửa migration |
| Deploy v2 compatible | V2 đọc old; ghi cả hai | Error rate, write coverage | Rollback code v2 |
| Writer barrier | Không còn writer old-only | Pod/job/cron/queue inventory | Không cutover |
| Backfill | Cập nhật theo batch | Invariant, DB p95, replication lag | Pause/throttle |
| Consistency gate | Audit dữ liệu mới | Mismatch theo policy | Repair, chưa read-new |
| Read cutover | V2 đọc field mới | Shadow diff, p95, cache | Flip lại old khi còn an toàn |
| Reader barrier | Không còn reader v1 | Metrics/API compatibility | Giữ dual-write |
| Contract | Dừng old-write, xóa schema cũ | Audit, backup, rollback path | Forward-fix nếu đã drop |

### 27.1. Điều kiện dừng

Không qua bước kế tiếp nếu:

- Còn writer v1 dù chỉ là cron hiếm chạy.
- Còn event retry có thể kích hoạt old-only write.
- Field mới chưa consistent hoặc replica chưa theo kịp.
- Consumer hiện tại chưa đọc được retained message v1.
- p95/DB lag vượt ngưỡng vận hành.
- Không có cách quay về trạng thái an toàn.
- Chưa biết client/partner còn phụ thuộc field cũ hay không.

### 27.2. Technical completion khác domain completion

Backfill cập nhật đủ số row chưa chứng minh business values đúng: vẫn phải kiểm tra totals, quan hệ, uniqueness, revision, permissions, dữ liệu null và kết quả truy vấn. Nếu migration đổi nghĩa field, không chỉ so hai cột bằng nhau.

## 28. Anti-pattern và hậu quả

| Anti-pattern | Hậu quả | Sửa bằng |
| --- | --- | --- |
| Rename/drop field ngay khi v2 deploy | V1 query/worker lỗi | Expand–migrate–contract |
| V2 chỉ đọc new field khi v1 writer còn | Null/stale read | Phase-based read precedence |
| Fallback `new ?? old` không kiểm tra freshness | Đọc giá trị stale non-null | Writer barrier + consistency gate |
| Thêm NOT NULL trước khi v1 writer được thay | V1 insert lỗi | Nullable rồi backfill rồi constraint |
| Dual-write khác DB không có outbox/idempotency | Partial commit, duplicate events | Transactional outbox và idempotency |
| Backfill toàn bảng trong một transaction | Locks, WAL/replication lag | Batch, throttle, checkpoint |
| Chỉ đo % pod v2 | Bỏ sót cron, external writer, DLQ | Inventory toàn bộ read/write path |
| Xóa decoder v1 ngay khi producer v2 chạy | Replay/old jobs lỗi | Retention-aware decoder support |
| API version trùng DB version | Coupling giữa client và storage | Versioned adapters |
| Chỉ test happy-path v2 | Không thấy mixed-version bugs | Matrix v1/v2 |
| Dùng TS assertion thay runtime validation | Sai payload có vẻ hợp lệ ở compile time | Decode `unknown` |
| Đổi enum mà không chuẩn bị consumer cũ | Unknown state crash/sai domain | Consumer-first rollout |
| Bỏ cache schema version | Decode nhầm value cũ | Namespace/invalidation |
| Rollback code sau khi drop field | Code cũ không chạy | Contract gate/forward-fix |
| Chỉ tối ưu memory của v2 | Backfill/dual-write gây peak lớn | Budget theo phase |


## 29. Bài tập thực hành

### Bài 1 — Ma trận tương thích

Một API v1 chỉ hiểu payload có `name`. API v2 bắt đầu phát payload chỉ có `displayName`. Hãy liệt kê bốn ô reader v1/v2 × writer v1/v2, cho biết ô nào lỗi và sửa hợp đồng triển khai.

### Bài 2 — Trường mới bị stale

Bảng có `name="Mai"` và `display_name="Mai"`. Writer v1 cập nhật `name="Lan"` nhưng không sửa cột mới. Reader v2 đang dùng `display_name ?? name`. Kết quả trả về là gì? Vì sao sai? Đề xuất nguồn đọc an toàn trong mixed-writer phase.

### Bài 3 — Add required field

Bạn muốn thêm `timezone TEXT NOT NULL` vào bảng mà writer v1 không biết field này. Hãy thiết kế các bước expand, backfill, writer barrier và constraint. Khi nào có thể dùng default và khi nào default có thể sai nghiệp vụ?

### Bài 4 — DB migration lớn

Một bảng có 100 triệu row cần thêm cột đã được tính từ dữ liệu cũ. Vì sao không nên dùng một transaction update tất cả? Đề xuất batch size/throttle/checkpoint/metrics và chiến lược xử lý ghi đồng thời.

### Bài 5 — Dual-write và event

Service update database rồi phát event `UserUpdated`. Lệnh update commit nhưng network lỗi ở bước publish. Tình trạng dữ liệu là gì? Giải thích transactional outbox và vì sao consumer vẫn cần idempotency.

### Bài 6 — API v1/v2 decoder

Viết một decoder nhận `unknown`, hỗ trợ payload v1 có `name` và v2 có `displayName`, trả model chuẩn hóa `{id, displayName}`. Nêu cách từ chối unknown version và malformed payload.

### Bài 7 — Enum mới

V2 thêm trạng thái `PAUSED`, trong khi worker v1 chỉ hỗ trợ `NEW|RUNNING|DONE`. Có thể phát `PAUSED` trong rolling deploy không? Đề xuất thứ tự consumer-first hoặc versioned event.

### Bài 8 — Client offline

Một app mobile v1 tạo command offline và gửi lên sau sáu tuần. Server chỉ chạy v2, quy tắc quyền và status cũng đã thay đổi. Hệ thống cần xử lý những bước nào? Có nên áp dụng tự động mọi command cũ?

### Bài 9 — Cache version

Cache v1 lưu `{id,name}`; v2 dùng `{id,displayName}`. Hãy thiết kế namespace, TTL/invalidation, compatibility adapter và thời điểm được xóa decoder v1.

### Bài 10 — Rollback sau contract

Sau khi drop cột `name`, release v2 gặp lỗi nghiêm trọng và đội vận hành muốn rollback container về v1. Vì sao chỉ rollback container không đủ? Nêu ít nhất hai lựa chọn phục hồi/forward-fix.

### Bài 11 — Kiểm thử pha

Thiết kế test cho chuỗi: v1 writes → expand → deploy v2 dual-write → v1 writer update → writer barrier → backfill → new reader cutover → old reader barrier → contract. Liệt kê invariants ở ba điểm quan trọng.

### Bài 12 — DOP, layout và memory

Một service migrate dữ liệu JSON v1 sang SoA/typed arrays v2 cho ECS, đồng thời giữ JSON v1 cho client cũ. Những chi phí nào tăng trong giai đoạn mixed-version? Vì sao chỉ benchmark system loop SIMD v2 chưa đủ để quyết định?

### Bài 13 — Release gate dựa trên số liệu

Metrics cho thấy 99,9% pod đang chạy v2 nhưng một cron v1 chạy mỗi đêm, 20.000 message v1 còn trong DLQ, và 50 row chưa backfill. Có thể chuyển read sang field mới rồi drop field cũ chưa? Nêu từng điều kiện thiếu.

### Bài 14 — Đổi đơn vị và precision

V1 lưu `amountVnd` integer; v2 lưu một `amountMinor` có scale theo currency. Hãy nêu hợp đồng conversion, cách phát hiện overflow/loss, và thứ tự deploy tránh làm reader cũ nhận số sai nghĩa.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Reader v1/writer v1 hoạt động. Reader v2/writer v2 hoạt động nếu hiểu format mới. Reader v1/writer v2 lỗi vì không còn `name`; reader v2/writer v1 lỗi nếu chỉ đọc `displayName`. Giữ field cũ/adapter versioned và decoder v2 có thể hiểu dữ liệu cũ trước khi contract.

**Bài 2.** Biểu thức trả `"Mai"` vì field mới non-null, nhưng bản ghi mới nhất theo writer v1 là `"Lan"`. Trong mixed-writer phase, v2 nên đọc old field theo kế hoạch, chưa ưu tiên new field. Chuyển khi writer v1 hết và backfill/consistency gate đạt.

**Bài 3.** Thêm nullable `timezone`; cập nhật v2 writer điền giá trị; chặn writer cũ; backfill theo dữ liệu chính xác; kiểm tra null/consistency; rồi mới add `NOT NULL`. Default chỉ phù hợp nếu có giá trị thực đúng theo business rule, không dùng placeholder như sự thật.

**Bài 4.** Một transaction lớn có thể tăng locks/WAL/replication lag và khó hồi phục. Dùng batches bounded, checkpoint/idempotent, throttle theo DB p95/lag, kiểm tra concurrent writes và đo coverage/mismatches. Không tự suy “batch trả 0” là xong nếu đang dùng `SKIP LOCKED` cùng worker khác.

**Bài 5.** DB mới nhưng event không có. Outbox ghi thay đổi và ý định phát event trong cùng DB transaction, dispatcher retry publish. Publish vẫn có thể trùng nên consumer xử lý idempotent theo event ID.

**Bài 6.** Dùng `isRecord`, kiểm tra `schemaVersion`, `id` và field của từng version; trả model `{id, displayName}` chỉ sau validation. Không cast `unknown as UserV2`; unknown version phải reject hoặc route converter được hỗ trợ.

**Bài 7.** Không phát `PAUSED` cho worker v1 nếu không có policy phù hợp. Có thể upgrade toàn consumer trước rồi mới bật producer tạo value mới, hoặc phát event version riêng cùng adapter được kiểm thử. Không tùy tiện map `PAUSED` sang status khác.

**Bài 8.** Xác định version command, decode/validate, normalize, kiểm tra quyền hiện tại, revision/conflict, domain rules, idempotency, rồi trả kết quả rõ. Command cũ có thể hết hạn hoặc trái quy tắc mới nên không tự apply mọi trường hợp.

**Bài 9.** Có thể dùng `user:v1:<id>` và `user:v2:<id>` hoặc envelope version; invalidate đúng cả hai khi user đổi, theo dõi hit/size. Chỉ xóa decoder v1 khi TTL/retention và toàn bộ reader cũ không còn cần, hoặc có migration đảm bảo.

**Bài 10.** V1 query cột đã drop nên crash. Có thể forward-fix v2 hoặc restore schema/data tương thích theo backup/migration đã chuẩn bị. Down migration có thể mất dữ liệu; phải xác minh chứ không rollback mù.

**Bài 11.** Trước writer barrier, v2 reader dùng `name`. Sau writer barrier + backfill, `name === display_name` theo semantics rename. Trước contract, không còn reader/writer phụ thuộc field cũ; test các đường cấm xuất hiện sau từng barrier.

**Bài 12.** Tốn CPU decode/normalize/pack, buffers tạm, giữ song song JSON/SoA, dual-write, GC, peak memory, cache v1/v2 và serialization. Benchmark end-to-end với cả clients v1/v2 và p95/peak mới cho biết giá trị thực.

**Bài 13.** Chưa an toàn: cron v1 vẫn có thể ghi old-only, DLQ chứa message cũ cần decoder và worker phù hợp, 50 row chưa migrate. Cần xử lý/loại tất cả old writer, giải quyết backlog theo retention, hoàn thành backfill và audit; chỉ sau đó mới read cutover, còn drop đợi old readers và rollback window hết.

**Bài 14.** Cần currency/scale/rounding/range/overflow policy, mapping lossless hoặc chấp nhận sai số có kiểm soát. Thêm field mới, giữ adapter cho v1, backfill, kiểm tra tiền tổng, chỉ ngừng field cũ khi old consumers hết; không dùng float conversion mơ hồ.

</details>

## 30. Checklist triển khai nhiều phiên bản cùng sử dụng dữ liệu

### 30.1. Khảo sát contract

- [ ] Đã liệt kê mọi reader/writer, gồm API, worker, cron, import, external integration.
- [ ] Đã liệt kê DB rows, cache, queue, DLQ, backup, snapshot, mobile offline.
- [ ] Có compatibility matrix cụ thể cho các version được phép cùng tồn tại.
- [ ] Xác định phiên bản của application, database, API/event và cache riêng.
- [ ] Có domain model chuẩn hóa và decoder cho input `unknown`.
- [ ] Đã quy định null/missing/default/enum/precision/units.
- [ ] Có policy hỗ trợ legacy clients và retained event versions.

### 30.2. Expand và migrate

- [ ] Expand schema không phá writer/reader hiện hành.
- [ ] Nullable/default mới được chọn có căn cứ nghiệp vụ.
- [ ] V2 code chỉ chuyển read source theo phase và invariant.
- [ ] Dual-write cùng transaction khi có thể hoặc outbox khi qua ranh giới.
- [ ] Writer barrier bao phủ cron, retry, long-running jobs.
- [ ] Backfill bounded/idempotent/restartable và có monitoring.
- [ ] Concurrency, revision và lost-update policy rõ.
- [ ] Có checks về null, mismatch và domain correctness.
- [ ] Có kiểm soát DDL locks, WAL, replica lag và query latency.

### 30.3. Cutover và contract

- [ ] Tất cả row và replicas cần đọc đã đáp ứng invariant.
- [ ] Read-new có canary/shadow comparison phù hợp.
- [ ] Có kill switch để trở về read-old khi còn an toàn.
- [ ] Reader barrier được xác minh; legacy reader không còn phụ thuộc.
- [ ] Đã xử lý cache namespace và message retention.
- [ ] Rollback window cho v1 đã hết hoặc có đường restore được kiểm chứng.
- [ ] Drop schema được tách bước với backup và runbook riêng.
- [ ] Không xóa decoder migration còn cần cho replay/storage.

### 30.4. Kiểm thử và hiệu năng

- [ ] Test reader v1/v2 × writer v1/v2.
- [ ] Có fixture stale, null, missing, unknown version và malformed.
- [ ] Có test mixed deploy, backfill interrupted và rollback.
- [ ] Có test data consistency sau write concurrent/retry.
- [ ] Đo write/read p95, DB load và replica lag theo pha.
- [ ] Đo memory/GC, pack/copy/serialization khi tồn tại hai layout.
- [ ] Metrics cho version, legacy access, DLQ và backfill.
- [ ] Có tiêu chí go/no-go định lượng và người chịu trách nhiệm.

## 31. Thuật ngữ và kết luận

- **Schema evolution:** quá trình thay đổi cấu trúc và ý nghĩa dữ liệu theo thời gian.
- **Mixed-version deployment:** nhiều bản ứng dụng hoạt động cùng thời điểm.
- **Reader/writer compatibility:** khả năng bên đọc hiểu dữ liệu do bên ghi khác version tạo.
- **Expand:** bổ sung schema mới nhưng giữ compatibility với code cũ.
- **Migrate/backfill:** chuyển dữ liệu hiện tồn tại sang representation mới.
- **Contract:** xóa phần schema cũ khi mọi dependency đã kết thúc.
- **Dual-write:** ghi cả old/new representations trong cửa sổ chuyển đổi.
- **Dual-read:** hỗ trợ đọc nhiều representation; phải có freshness/precedence policy.
- **Cutover:** thời điểm reader/writer chính chuyển sang representation mới.
- **Writer barrier:** điều kiện xác minh không còn writer old-only.
- **Reader barrier:** điều kiện xác minh không còn reader cần schema cũ.
- **Idempotency:** thực hiện lại thao tác không tạo tác động nghiệp vụ lặp sai.
- **Transactional outbox:** ghi ý định phát event cùng transaction dữ liệu.
- **CDC:** Change Data Capture, lan truyền thay đổi dữ liệu qua log/stream.
- **Canary/rolling/blue-green:** chiến lược rollout code với mức cùng tồn tại version khác nhau.
- **Feature flag:** công tắc bật/tắt hành vi code đã deploy.
- **Shadow read:** chạy đường đọc mới để so sánh mà chưa dùng làm kết quả chính.
- **DLQ:** Dead-Letter Queue, nơi giữ message lỗi/chưa xử lý được.
- **Schema version:** định danh hợp đồng cấu trúc payload; không phải trạng thái nghiệp vụ.
- **Domain model:** dữ liệu nội bộ đã được chuẩn hóa và validate.
- **Retention:** thời gian dữ liệu/message/client version cũ còn phải được hỗ trợ.
- **Rollback:** quay về một trạng thái đã hỗ trợ; không phải lúc nào cũng chỉ đổi image code.
- **Compatibility matrix:** bảng xác định những cặp reader/writer nào phải hoạt động.
- **DOP:** Data-Oriented Programming, thiết kế dựa trên hình dạng, vòng đời và luồng dữ liệu.

**Kết luận:** Triển khai nhiều phiên bản ứng dụng cùng sử dụng dữ liệu là bài toán về **giao thức tương thích giữa reader và writer theo thời gian**. Cách tiếp cận an toàn là mở rộng schema trước, triển khai adapter tương thích, chặn hết writer cũ, backfill và đối soát, chuyển reader theo feature gate, sau đó chỉ contract khi không còn reader cũ và đã kết thúc cửa sổ rollback. Trong từng giai đoạn, cần quan sát DB, queue, cache, client offline, snapshot và các đường xử lý theo lô. Đo CPU/memory và latency nhưng không đánh đổi correctness để giảm chi phí. Một bản deploy chỉ thật sự hoàn tất khi cả dữ liệu lẫn mọi consumer đang được hỗ trợ đều hiểu cùng hợp đồng.
