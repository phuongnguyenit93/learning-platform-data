# TTL, tombstone và tác động tới hành vi đọc hoặc xóa

## 1. Vì sao xóa một bản ghi trong Cassandra không đơn giản là xóa byte?

Trong ứng dụng Java sử dụng Apache Cassandra, một thao tác như:

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

có thể trả kết quả thành công, và lần truy vấn tiếp theo không nhìn thấy sự kiện đó. Tuy nhiên, dữ liệu cũ **chưa nhất thiết bị loại khỏi tất cả SSTable trên disk**. Thay vì xóa vật lý ngay, Cassandra có thể ghi **tombstone**: một dấu xóa mang timestamp để các bản sao khác biết dữ liệu cũ không được xuất hiện lại.

Tương tự, TTL (time to live) làm một giá trị **hết hiệu lực logic** sau một khoảng thời gian, nhưng không có nghĩa dữ liệu cũ được thu hồi dung lượng tức thì. Khi TTL kết thúc, Cassandra xử lý giá trị hết hạn như dữ liệu bị đánh dấu xóa; compaction và quy tắc an toàn mới quyết định lúc nào có thể thu hồi.

Điều đó dẫn đến ba câu hỏi khác nhau:

1. **Khi nào một giá trị không còn xuất hiện trong kết quả đọc?**
2. **Khi nào dấu xóa có thể được thu gom mà không làm dữ liệu cũ sống lại?**
3. **Khi nào bộ nhớ/disk thật sự được giải phóng?**

Ba thời điểm trên có thể cách nhau đáng kể.

Bài thuộc chương **Cassandra căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: học cách Java truy cập các mô hình NoSQL document, key–value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j, đồng thời xem xét consistency, transaction, chỉ mục, mở rộng và xử lý lỗi. Trọng tâm ở đây là **TTL, tombstone và hành vi đọc/xóa trong mô hình phân tán, lưu trữ LSM/SSTable của Cassandra**.

Sau khi học, bạn có thể giải thích và thực hành:

- `USING TTL`, `default_time_to_live`, `TTL(column)` và thời điểm một giá trị hết hạn.
- Sự khác nhau giữa **cell tombstone**, **row deletion**, **partition deletion** và **range tombstone**.
- Vì sao ghi `null` hoặc xóa một cột cũng có thể sinh tombstone.
- Cách read path hòa giải dữ liệu cũ và dấu xóa qua nhiều SSTable/replica.
- Vai trò của `gc_grace_seconds`, repair và compaction đối với **zombie resurrection**.
- Cách thiết kế dữ liệu time-series/TTL, chọn TWCS có điều kiện và giảm tombstone scanning.
- Cách dùng Cassandra Java Driver 4.x để ghi/đọc TTL, phân loại kết quả và kiểm thử lỗi.

## 2. Tư duy nền: Cassandra dùng LSM, memtable và SSTable bất biến

Một đường ghi Cassandra điển hình:

```mermaid
flowchart TD
    J["Java Driver"] --> C["Coordinator"]
    C --> R["Replica write path"]
    R --> L["Commit log"]
    R --> M["Memtable"]
    M -->|Flush| S1["SSTable A - immutable"]
    S1 --> COMP["Compaction"]
    S2["SSTable B - immutable"] --> COMP
    COMP --> S3["SSTable mới"]
```

SSTable là tệp bất biến theo mô hình lưu trữ. Khi dữ liệu được cập nhật hoặc xóa, Cassandra không đơn giản sửa tại chỗ một byte trong tất cả SSTable cũ. Các phiên bản giá trị/dấu xóa có timestamp có thể nằm trong các SSTable khác nhau.

Ví dụ:

```text
SSTable A: name = "Lan"   @ timestamp 100
SSTable B: name = "Minh"  @ timestamp 150
SSTable C: tombstone(name) @ timestamp 200
```

Một lần đọc hợp lệ cần giải quyết phiên bản và dấu xóa để không trả lại `Lan` hay `Minh` khi tombstone mới hơn.

Đây là nền tảng của **last-write-wins theo timestamp và deletion reconciliation**. Nó khác phép `DELETE` trên một database chỉ có một bản trên disk; nó cũng khác Redis `DEL` vốn có vòng đời và cách giải phóng bộ nhớ riêng.

### 2.1. Tombstone là một bản ghi thông tin

Tombstone không phải “lỗi” hoặc “rác” có thể xóa ngay lập tức. Nó ghi nhận rằng một phạm vi dữ liệu đã bị xóa tại một timestamp nhất định.

Trong hệ có nhiều replica, tombstone còn phải được truyền/đối chiếu để một replica tạm offline không mang giá trị cũ trở lại.

### 2.2. Một kết quả SELECT trống không có nghĩa disk trống

Một partition có thể không trả row nào nhưng vẫn tồn tại nhiều SSTable chứa dữ liệu cũ và tombstone. Kích thước disk, số tombstone phải duyệt và áp lực compaction có thể tăng ngay cả khi số row “đang sống” trong bảng giảm.

Vì vậy **logical visibility**, **garbage collection eligibility** và **physical space reclamation** phải được giám sát riêng.

## 3. TTL là gì và nó có tác dụng ở cấp nào?

TTL là thời gian sống tính bằng **giây** gắn với dữ liệu được ghi. Trong Cassandra CQL, TTL áp dụng cho **giá trị non-primary-key được ghi**, không phải một “timer vật lý” được gắn độc lập cho mọi row rồi bắt buộc xóa toàn bộ record ở đúng một mili-giây.

Ví dụ:

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES (
    'U-101', 'Lan', '0900000001'
) USING TTL 3600;
```

Ở đây các giá trị được ghi chịu TTL 3.600 giây theo quy tắc Cassandra. Sau thời gian sống, các giá trị có thể bị coi là hết hạn và không được trả như giá trị live.

### 3.1. TTL không phải thời gian chờ trước khi ghi

Lệnh `INSERT ... USING TTL 3600` vẫn được áp dụng ngay theo write path. TTL chỉ đặt **thời điểm hết hiệu lực** của giá trị. Đó không phải delay job hoặc lịch gửi message sau một giờ.

### 3.2. Partition key và clustering key không mang TTL như regular cell

Các cột primary key dùng để định danh partition/clustering; không đặt TTL trực tiếp lên một cột key như một regular column. Khi mọi dữ liệu live của một logical row hết hạn, row có thể không còn xuất hiện trong SELECT, nhưng metadata/dấu xóa và lịch sử vật lý vẫn có thể tồn tại.

### 3.3. TTL không dành cho counter theo cùng cách

Counter table/column trong Cassandra có quy tắc riêng và không hỗ trợ `USING TTL` trên counter mutation theo cách regular data. Nếu cần bộ đếm có cửa sổ thời gian, thường nên thiết kế **bucket theo thời gian** và retention của bảng/partition phù hợp thay vì trông đợi TTL trên counter.

### 3.4. TTL dùng giây, không dùng mili-giây

```sql
USING TTL 60      -- 60 giây
USING TTL 3600    -- 1 giờ
USING TTL 86400   -- 1 ngày
```

Một API Java nhận `Duration.ofMillis(500)` không nên âm thầm chuyển thành TTL 500 vì sẽ thành 500 giây. Cần validate độ phân giải và quy tắc làm tròn.

## 4. Tạo bảng minh họa và truy vấn kiểm tra TTL

Ví dụ bảng sự kiện theo tài khoản và bucket:

```sql
-- Giả định keyspace nosql_lab đã được tạo phù hợp môi trường.
CREATE TABLE IF NOT EXISTS nosql_lab.events_by_account (
    account_id text,
    bucket text,
    event_id bigint,
    event_type text,
    payload text,
    created_at timestamp,
    PRIMARY KEY ((account_id, bucket), event_id)
) WITH default_time_to_live = 0
  AND gc_grace_seconds = 864000;
```

Mô hình truy cập:

- Partition key gồm `account_id` và `bucket` để phân bổ dữ liệu.
- Clustering key là `event_id` để xác định row trong partition.
- `event_type`, `payload` và `created_at` là các giá trị có thể chịu TTL.
- `default_time_to_live = 0` thể hiện bảng không có TTL mặc định.
- `gc_grace_seconds = 864000` tương đương **10 ngày**; đây là giá trị mặc định thường gặp, dùng minh họa, **không phải khuyến nghị tự động cho mọi bảng**.

Ghi một sự kiện với TTL:

```sql
INSERT INTO nosql_lab.events_by_account (
    account_id, bucket, event_id,
    event_type, payload, created_at
) VALUES (
    'A-101', '2026-11', 1001,
    'LOGIN', '{"device":"mobile"}',
    '2026-11-29T08:00:00Z'
) USING TTL 7200;
```

Tra giá trị và TTL còn lại:

```sql
SELECT event_type,
       TTL(event_type) AS event_type_ttl,
       WRITETIME(event_type) AS event_type_writetime
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

`TTL(event_type)` trả **số giây còn lại** khi giá trị có TTL, không phải thời điểm hết hạn ISO-8601. Nếu giá trị live không có TTL, kết quả TTL thường là `null`. `WRITETIME(event_type)` phản ánh write timestamp dùng trong hòa giải dữ liệu, đơn vị microsecond; nó **không phải một business createdAt bảo đảm**.

Với query ngay gần lúc TTL hết, giá trị có thể vừa tồn tại lúc request A và hết hạn trước request B. Không lấy một lần đọc `TTL()` làm lịch cam kết thay thế cho dữ liệu deadline nghiệp vụ có chủ đích.

## 5. TTL theo lần ghi và `default_time_to_live` của bảng

Cassandra hỗ trợ TTL được chỉ định trên từng lệnh ghi hoặc mặc định ở mức bảng.

### 5.1. Lệnh INSERT với TTL cụ thể

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES (
    'U-202', 'Minh', '0911111111'
) USING TTL 600;
```

Các regular values thuộc mutation này sẽ có expiration theo TTL đã chọn; không nên hiểu nó là chính sách backup/restore hoặc job xóa disk vào đúng thời điểm.

### 5.2. Lệnh UPDATE chỉ ghi một cột với TTL mới

```sql
UPDATE nosql_lab.user_profiles
USING TTL 120
SET phone = '0922222222'
WHERE user_id = 'U-202';
```

Ví dụ này ghi lại `phone` với TTL khoảng 120 giây. Nó **không tự gia hạn** TTL của `display_name` nếu cột đó không nằm trong mutation.

Nếu `display_name` vẫn live sau khi `phone` hết hạn, logical row còn tồn tại với display_name. Nếu mọi giá trị live hết hạn, kết quả đọc row có thể không còn.

### 5.3. TTL table default

```sql
ALTER TABLE nosql_lab.events_by_account
WITH default_time_to_live = 604800;
```

Sau khi bật, các lần ghi không chỉ định TTL riêng sẽ dùng mặc định theo quy tắc Cassandra. **Không hiểu ALTER là một tác vụ backfill áp TTL lên tất cả giá trị cũ**: dữ liệu đã tồn tại cần được đánh giá riêng.

Đặc biệt, một lệnh ghi có `USING TTL 0` được dùng để **loại TTL cho những giá trị mới ghi**, kể cả trường hợp bảng có default TTL theo ngữ nghĩa CQL hiện đại. Đây là chi tiết cần đưa vào policy của tất cả writer; nếu writer quên TTL hoặc cố ý TTL 0 có thể tạo dữ liệu tồn tại lâu hơn dự kiến.

### 5.4. Phân biệt TTL default của bảng và business retention

Một bảng có `default_time_to_live = 604800` không chứng minh toàn bộ hệ đã xóa mọi dữ liệu cá nhân sau đúng 7 ngày: snapshot/backup và SSTable có thể giữ bản cũ lâu hơn, còn những write có TTL riêng/TTL 0 và các loại dữ liệu không áp dụng như key cần được kiểm kê.

Nếu cần retention pháp lý, có thể phải bổ sung chính sách backup, tombstone, audit và kiểm chứng xóa vật lý.

## 6. Ghi đè cột có thể thay đổi TTL của riêng cột đó

Giả sử một row có:

```text
event_type    = LOGIN, TTL còn 50 giây
payload       = {...}, TTL còn 50 giây
created_at    = timestamp, TTL còn 50 giây
```

Ứng dụng chạy:

```sql
UPDATE nosql_lab.events_by_account
USING TTL 300
SET payload = '{"device":"desktop"}'
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

Chỉ giá trị `payload` vừa được ghi lại chịu TTL mới theo lệnh này. Sau khoảng 50 giây, `event_type` và `created_at` có thể hết hạn, trong khi `payload` còn live. Một event domain có thể trở thành **row thiếu thuộc tính bắt buộc**.

Bài học:

1. Nếu yêu cầu **toàn aggregate hết hạn cùng nhau**, thiết kế các write sao cho không có một cột vô tình sống lâu hơn cột khác.
2. Không dựa vào “TTL của row” như một đối tượng duy nhất nếu ứng dụng cập nhật từng cột với lịch khác nhau.
3. Nếu chỉ dùng Cassandra như projection, cân nhắc lưu **absolute expires_at** và validate ở reader, bên cạnh TTL vật lý.
4. Nếu cần dữ liệu có hạn giống nhau theo event time, model theo bucket và compaction strategy phù hợp.

### 6.1. Ghi lại cùng một giá trị vẫn là mutation

`UPDATE SET payload = payloadCu` không phải lời hứa giữ nguyên TTL cũ. Một lần ghi mới có thể thay write timestamp và TTL của value đó; logic “touch để refresh” phải được thiết kế chủ động, không nhầm với đọc.

### 6.2. Tại sao cache refresh logic không nên áp vào bảng authoritative?

Một service có thể làm:

```text
READ session state
UPDATE last_seen USING TTL 1800
```

Nếu các cột khác có TTL riêng không được refresh, row có thể giữ last_seen nhưng mất ownerId/permissions, gây lỗi nghiệp vụ. Có thể cần cập nhật cả aggregate, hoặc tách session expiration metadata khỏi profile bền.

## 7. TTL = 0, giá trị thiếu và trường null

Ba tình huống thường bị đồng nhất:

| Mutation | Ngữ nghĩa gần đúng | Rủi ro |
| --- | --- | --- |
| `USING TTL 0` | Ghi những giá trị mới **không có TTL** | Dữ liệu có thể sống quá thời hạn |
| Không ghi một cột trong UPDATE | Không cập nhật cột đó | TTL cũ của nó vẫn tiếp tục |
| `SET column = null` hoặc `DELETE column` | Đánh dấu xóa giá trị theo CQL | Sinh tombstone thay vì “giữ nguyên” |

Ví dụ:

```sql
UPDATE nosql_lab.user_profiles
SET phone = null
WHERE user_id = 'U-202';
```

Trong Cassandra, assignment null cho một cột regular thường tương đương **xóa giá trị của cột**, tạo dấu xóa; nó không giống `null` như một giá trị có mặt trong BSON MongoDB.

### 7.1. Java Driver phân biệt NULL và UNSET

Với Cassandra Java Driver 4.x, một giá trị bind **NULL** và một giá trị **UNSET** có ngữ nghĩa khác trong mutation:

- `setToNull(index)`: gửi null theo CQL, có thể tạo tombstone cho cột.
- `unset(index)`: không gửi cập nhật giá trị tương ứng trong những statement cho phép, giúp giữ cột không đổi.

Không áp dụng `UNSET` tùy ý lên primary key/điều kiện bắt buộc: server/driver có quy tắc về chỗ được sử dụng.

Ví dụ update cho profile:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "SET display_name = ?, phone = ? " +
    "WHERE user_id = ?"
);

BoundStatementBuilder b = ps.boundStatementBuilder();
b.setString(0, "Lan mới");
b.unset(1);              // KHÔNG sửa phone.
b.setString(2, "U-202");

session.execute(b.build());
```

Nếu thay `unset(1)` bằng `setToNull(1)`, thao tác có thể xóa `phone` và tạo tombstone. Một DTO PATCH thiếu phone không được map thành null một cách mù.

### 7.2. MISSING/NULL trong REST không tự map như Cassandra

API JSON có thể chọn “không gửi field” là giữ nguyên, “null” là clear. Cassandra adapter phải chuyển chính xác thành **UNSET** hoặc explicit deletion; không cho serializer biến các giá trị null mặc định thành hàng loạt tombstone gây chậm đọc.

## 8. TTL expiration có phải một lệnh DELETE mới lúc hết giờ không?

Không phải một job định kỳ gửi `DELETE` mới cho từng giá trị. Thông tin TTL/expiration được lưu cùng dữ liệu; khi thời điểm hết hạn đến, giá trị được coi là **không còn live** và được xử lý tương đương dấu xóa trong các thao tác hòa giải/compaction.

Điều này có ba hệ quả:

1. SELECT không trả giá trị đã hết hạn theo ngữ nghĩa TTL, dù SSTable cũ chưa được compaction.
2. Dữ liệu hết hạn có thể tiếp tục chiếm disk và làm tăng chi phí scan/compaction.
3. Tombstone/expired cell vẫn cần được lưu đủ lâu theo quy tắc an toàn để không có replica cũ làm dữ liệu xuất hiện lại.

### 8.1. Sơ đồ các mốc theo thời gian

```text
t0          t0 + TTL                 + gc_grace + compaction
|----------------|-----------------------------|
  giá trị live      đã hết TTL, không live       có thể được dọn
                    vẫn có marker/old bytes     nếu các điều kiện an toàn đạt
```

Đây là sơ đồ khái niệm, **không phải lịch xóa vật lý chính xác**. Việc đủ tuổi grace chỉ là **một trong các điều kiện**, không phải trigger bắt buộc disk space giảm ngay.

### 8.2. TTL và delete đều dẫn tới tombstone nhưng khác nguyên nhân

- TTL: một giá trị được **lên lịch hết hiệu lực lúc ghi**.
- DELETE: ứng dụng/operator **chủ động phát mutation xóa**.
- Update null: thường là **mutation xóa một cell**.
- Range/partition deletion: xóa theo **phạm vi được chọn**, không phải mọi phần tử tách lẻ.

Cần log audit/operation ID nếu muốn biết **vì sao** một row biến mất. SELECT trống không chứng minh chính xác nguyên nhân.

## 9. Các loại tombstone và phạm vi ảnh hưởng

Trong Cassandra, tombstone có thể đánh dấu dữ liệu ở những phạm vi khác nhau:

| Loại/phạm vi | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Cell tombstone** | `DELETE phone` hoặc `SET phone = null` | Xóa một giá trị cột |
| **Row tombstone** | `DELETE` một row theo đủ primary key | Xóa các giá trị thuộc row |
| **Partition tombstone** | `DELETE` cả partition theo partition key | Xóa dữ liệu thuộc partition |
| **Range tombstone** | Xóa dải clustering rows theo điều kiện được hỗ trợ | Đánh dấu một khoảng clustering |
| **Expired cell/tombstone** | Giá trị TTL kết thúc | Giá trị không live, cần xử lý GC an toàn |
| **Collection element tombstone** | Xóa phần tử list/map/set theo mutation phù hợp | Dấu xóa cho phần tử hoặc collection theo representation |

Không phải mọi trường hợp đều tạo cùng số tombstone hoặc có cùng chi phí đọc. Partition size, độ trải SSTable, loại collection và compaction quyết định mức ảnh hưởng.

### 9.1. Ví dụ xóa một cột

```sql
DELETE payload
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

`event_type` vẫn có thể live. Một SELECT chỉ lấy event_type có thể thấy row, còn payload là null/không còn giá trị. Đây **không phải xóa cả event**.

### 9.2. Xóa cả row

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

Một row deletion được ghi vào write path; không có điều kiện Cassandra phải ngay lập tức rewrite mọi SSTable chứa cell cũ.

### 9.3. Xóa toàn partition

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11';
```

Nếu CQL table/primary key cho phép partition deletion như trên, phạm vi ảnh hưởng là các clustering rows thuộc partition đó. Không dùng lệnh này như một “xóa event duy nhất” vì có thể xóa cả một tháng lịch sử của tài khoản.

### 9.4. Range tombstone

Các kiểu DELETE với clustering range được hỗ trợ theo ràng buộc CQL/primary key có thể tạo range tombstones. Khi partition rất rộng và có nhiều dải đã xóa, đọc một khoảng có thể phải hòa giải nhiều marker. Không trông đợi chi phí giống một điểm DELETE nhỏ.

## 10. Vì sao Cassandra phải giữ tombstone trên nhiều replica?

Giả sử replication factor **RF=3**:

```text
Ban đầu:
Replica A: value X @ timestamp 100
Replica B: value X @ timestamp 100
Replica C: value X @ timestamp 100

Xóa lúc C bị gián đoạn:
Replica A: tombstone X @ timestamp 200
Replica B: tombstone X @ timestamp 200
Replica C: value X @ timestamp 100 (cũ)
```

Nếu A/B xóa vật lý tombstone quá sớm rồi C quay lại mang X, hệ có thể không còn bằng chứng rằng X đã bị xóa. Khi đối chiếu, X cũ có nguy cơ **sống lại** (*zombie resurrection*).

Tombstone timestamp mới hơn có tác dụng ngăn giá trị cũ được lựa chọn trong reconciliation, miễn là marker vẫn còn và được truyền tới các replica cần biết.

### 10.1. Trường hợp zombie quan trọng với nghiệp vụ nào?

- Quyền truy cập đã bị thu hồi nhưng được phục hồi ngoài ý muốn.
- Token đã xóa trở lại.
- Đơn hàng đã hủy xuất hiện lại.
- Sự kiện đã được yêu cầu xóa quay về sau repair/failover.
- Dữ liệu cá nhân đã xóa tái xuất hiện.

Vì thế việc “xóa tombstone để đỡ chậm” có thể chuyển từ vấn đề performance thành **vi phạm correctness và privacy**.

## 11. `gc_grace_seconds`: thời gian bảo vệ việc lan truyền dấu xóa

`gc_grace_seconds` là thuộc tính ở mức bảng, thường mặc định **864000 giây = 10 ngày** trong Cassandra.

```sql
ALTER TABLE nosql_lab.events_by_account
WITH gc_grace_seconds = 864000;
```

Nó quy định khoảng grace dùng khi xét tombstone có thể được garbage-collect. Không có nghĩa:

- Dấu xóa được giữ đúng 10 ngày rồi **chắc chắn** biến mất ngay.
- TTL của bản ghi tăng thêm 10 ngày trước khi hết hiệu lực logic.
- Repair không còn cần thiết vì có grace.
- Đặt thành 0 sẽ luôn an toàn.
- Dữ liệu cũ đã bị xóa khỏi mọi replica ngay sau một write ACK.

### 11.1. Grace là điều kiện cần, không đủ, để purge

Một tombstone có thể được dọn khi:

1. Đã đủ tuổi theo `gc_grace_seconds`.
2. Compaction có cơ hội xử lý SSTable liên quan.
3. Việc loại marker không làm dữ liệu cũ trong SSTable khác sống lại.
4. Các quy tắc repaired/unrepaired và tùy chọn compaction liên quan được đáp ứng.

Vì vậy một tombstone đã quá 10 ngày vẫn có thể tồn tại lâu hơn. **Không dùng ngày hết grace làm dự báo chính xác thời điểm disk giảm**.

### 11.2. Grace phải liên hệ với lịch repair và downtime tối đa

Nếu một replica có thể offline lâu hơn grace, sau khi marker đã được purge ở nơi khác và node quay lại với dữ liệu cũ, hệ có nguy cơ zombie.

Một nguyên tắc vận hành:

> Repair và việc xử lý node gián đoạn phải diễn ra đủ thường xuyên, có dư địa, để mọi replica liên quan nhận dấu xóa trước khi marker có thể bị loại.

Không đặt lịch repair bằng đúng số grace rồi mong mọi job kết thúc đúng hạn; cần **buffer cho failure, repair duration, multi-DC latency, thay node và backlog**.

### 11.3. Không hạ `gc_grace_seconds` chỉ vì một truy vấn có nhiều tombstone

Giảm grace có thể làm một số marker đủ điều kiện purge sớm hơn, nhưng:

- Không giải quyết nguyên nhân sinh nhiều tombstone.
- Không đảm bảo compaction sẽ dọn ngay.
- Có thể làm mất bảo vệ cho replica offline.
- Có thể tạo zombie nếu repair/consistency vận hành không phù hợp.

Đặc biệt tránh `gc_grace_seconds = 0` theo mẹo trên mạng cho bảng nhiều replica có explicit delete và node có thể mất kết nối. Một số use case TTL-only, immutable time-series có điều kiện để cân nhắc grace ngắn, nhưng phải có đánh giá **toàn bộ failure model, repair và compaction**.

## 12. Repair và hinted handoff không thay nhau vô điều kiện

Cassandra có các cơ chế khôi phục đồng bộ như hinted handoff và anti-entropy repair theo phiên bản/topology.

- **Hints:** có thể giúp replica bị gián đoạn ngắn nhận các mutations đã bỏ lỡ trong cửa sổ/cấu hình hỗ trợ.
- **Repair:** đối chiếu sự khác biệt replica qua cơ chế repair, quan trọng với lịch vận hành và bảo toàn deletion.
- **Read reconciliation/read repair:** có thể giúp sửa bất nhất khi đọc theo ngữ nghĩa/version và consistency level, nhưng **không thay** một kế hoạch repair toàn bộ dữ liệu không được đọc.
- **Replica replacement/bootstrap:** phải theo quy trình vận hành an toàn để không đưa dữ liệu cũ trở lại.

Không khẳng định “hệ đã bật hints nên tombstone không bao giờ cần grace” hoặc “chỉ cần ứng dụng đọc nhiều thì toàn bộ cluster tự repair”.

### 12.1. Hậu quả khi một replica vắng mặt quá lâu

```text
Ngày 0:   X được ghi trên A, B, C
Ngày 1:   C offline
Ngày 2:   DELETE X -> tombstone trên A, B
Ngày 13:  Marker đủ điều kiện purge và có thể bị compaction dọn
Ngày 15:  C quay lại với X cũ, chưa được repair an toàn
```

Đây là kịch bản minh họa nguy cơ **zombie**; việc dữ liệu có sống lại thực tế còn phụ thuộc marker nào còn, thời điểm purge, repair và kết quả reconciliation. Mục đích là không để node lỗi kéo dài vượt grace rồi đơn giản đưa vào cluster như chưa có chuyện gì xảy ra.

## 13. Read path: vì sao đọc có thể tốn công dù ít row được trả?

Một truy vấn Cassandra không chỉ tìm một tệp chứa giá trị mới nhất. Nó có thể cần:

1. Xác định partition/clustering bằng primary key hoặc query plan hợp lệ.
2. Đọc dữ liệu từ memtable và các SSTable liên quan.
3. Hòa giải nhiều phiên bản giá trị và tombstone theo timestamp.
4. Loại các giá trị hết TTL.
5. Kết hợp phản hồi giữa replicas theo consistency level nếu cần.
6. Trả **chỉ dữ liệu live** theo projection/filter của query.

Nếu một partition có hàng nghìn event đã hết TTL, SELECT chỉ trả 10 event live vẫn có thể phải duyệt nhiều tombstone để tìm đủ 10 kết quả.

### 13.1. Truy vấn theo partition key không miễn nhiễm tombstone scan

```sql
SELECT event_id, event_type
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
LIMIT 10;
```

`LIMIT 10` chỉ giới hạn **số row trong kết quả**, không hứa Cassandra chỉ xử lý đúng 10 cell vật lý. Nếu nhiều row đã xóa/hết hạn nằm trước các row live, nó có thể phải quét nhiều dữ liệu không trả ra.

### 13.2. Mô hình partition rộng + TTL là điểm nghẽn thường gặp

```text
Partition A-101 / 2026-11:
  1.000.000 events cũ, phần lớn TTL expired
  50 events live
Query: SELECT ... LIMIT 20
```

Cassandra có thể phải xử lý nhiều dấu xóa/phiên bản trước khi tìm đủ 20 event live. Read latency và I/O có thể tăng mạnh dù kích thước response rất nhỏ.

Cần hạn chế partition size, chọn bucket, retention và compaction phù hợp; không tăng read timeout lên vô hạn để che vấn đề.

### 13.3. Tombstone không tự khiến consistency level thấp thành an toàn

Một read ở `LOCAL_ONE` có thể gặp một replica chưa có deletion mới nhất trong tình huống replication/repair lag theo semantics. Read ở `LOCAL_QUORUM` có thể tăng cơ hội reconciliation trong replication factor phù hợp, nhưng **không bảo đảm cứu được marker đã bị purge không an toàn và zombie**.

Consistency level, write CL, timestamps và repair là các yếu tố phối hợp; không thể nói “đặt QUORUM thì xóa vật lý và an toàn 100%”.

## 14. CQL thực hành: đọc, ghi, xóa và quan sát tombstone gián tiếp

Để tự thực hành ví dụ `user_profiles` đã sử dụng, tạo bảng test:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.user_profiles (
    user_id text PRIMARY KEY,
    display_name text,
    phone text,
    updated_at timestamp
) WITH default_time_to_live = 0
  AND gc_grace_seconds = 864000;
```

Bắt đầu bằng dữ liệu **có TTL và không có TTL**:

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES ('U-301', 'Lan', '0900000000')
USING TTL 120;

INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES ('U-302', 'Minh', '0911111111');
```

Kiểm tra:

```sql
SELECT user_id, display_name, phone,
       TTL(display_name) AS name_ttl,
       TTL(phone) AS phone_ttl
FROM nosql_lab.user_profiles
WHERE user_id IN ('U-301', 'U-302');
```

Mục đích:

- U-301 có TTL còn lại đối với các value đã ghi.
- U-302 không có TTL; hàm `TTL(...)` thường trả null cho giá trị live không expiry.
- Sau thời điểm hết TTL, U-301 có thể không còn xuất hiện nếu không còn regular/static value live.
- U-301 không được hiểu là “đã giải phóng toàn bộ disk” ngay lúc SELECT trống.

### 14.1. So sánh cập nhật và xóa cột

```sql
UPDATE nosql_lab.user_profiles
USING TTL 300
SET phone = '0922222222'
WHERE user_id = 'U-301';

DELETE phone
FROM nosql_lab.user_profiles
WHERE user_id = 'U-302';
```

Một thao tác **ghi lại phone với TTL mới**, thao tác kia **ghi dấu xóa phone**. Query sau có thể đều thấy phone không còn giá trị ở thời điểm khác nhau, nhưng ý định và dòng thời gian metadata không giống nhau.

### 14.2. Truy vấn không trả tombstone như một row thường

CQL SELECT được thiết kế trả dữ liệu logic sau hòa giải; nó không có một bảng hệ thống phổ quát để dùng `SELECT *` rồi thấy từng cell tombstone như giá trị ứng dụng.

Muốn điều tra tombstone phải dùng kết hợp **logs, metrics, tracing và các công cụ sstable/nodetool theo phiên bản**, không suy chỉ từ dữ liệu hiển thị trong `cqlsh`.

## 15. Compaction thu hồi disk như thế nào?

**Compaction** hợp nhất các SSTable để giảm phiên bản chồng chéo, áp dụng giải quyết timestamp và có thể loại dữ liệu/dấu xóa không còn cần thiết.

```mermaid
flowchart LR
    A["SSTable A - value cũ"] --> C["Compaction"]
    B["SSTable B - tombstone mới"] --> C
    C --> E{"Đủ grace + an toàn loại?"}
    E -->|Chưa| K["Giữ marker cần thiết"]
    E -->|Có| D["Loại data/marker không cần thiết"]
```

Compaction không đơn giản nhận biết tombstone “đủ 10 ngày” rồi bỏ mọi dữ liệu trùng timestamp. Một marker có thể đang **che khuất giá trị cũ nằm trong SSTable khác không được đưa vào lần compaction đó**.

### 15.1. Những điều kiện quan trọng để dọn tombstone

- Tombstone đã qua `gc_grace_seconds` theo quy định của bảng.
- Có một lần compaction thích hợp để xét marker và dữ liệu cũ liên quan.
- Không còn nguy cơ dữ liệu cũ trong những SSTable khác trở lại nếu bỏ marker.
- Quy tắc repaired/unrepaired SSTable và các tùy chọn compaction, chẳng hạn chỉ purge tombstone đã repaired nếu được bật, đều được tôn trọng.

Vì vậy **quá grace không đồng nghĩa đã xóa vật lý**.

### 15.2. Đừng tự chạy major compaction mỗi khi thấy tombstone

Major compaction có thể gây I/O lớn, kéo dài, tăng write amplification, khiến SSTable to và tạo tác dụng phụ với compaction strategy. Không tự động chạy `nodetool compact` trên mọi node chỉ để “dọn tombstone ngay”.

Cần chẩn đoán partition/query tạo marker, xem compaction backlog, lựa chọn strategy, repair state và dung lượng disk trước khi can thiệp.

### 15.3. Phân biệt disk used và dữ liệu live

Một bảng có thể giảm mạnh số row trả về sau TTL nhưng disk chưa giảm do SSTable cũ chưa được dọn. Bản sao snapshot/backup có thể còn giữ file cũ. SLO dung lượng cần đo **đường cong disk, compaction output và backup retention**, không chỉ `count(*)`.

## 16. Chọn compaction strategy theo loại workload

Cassandra hỗ trợ nhiều chiến lược compaction và tính phù hợp tùy phiên bản triển khai.

| Strategy | Workload thường cân nhắc | Lưu ý về TTL/tombstone |
| --- | --- | --- |
| **STCS** (Size-Tiered) | Một số workload ghi nhiều/không phân theo thời gian | SSTable lớn/nhỏ và marker có thể tồn tại lâu nếu không gặp điều kiện gộp thích hợp |
| **LCS** (Leveled) | Một số workload thiên đọc, cập nhật/xóa | Có đánh đổi write amplification; cần benchmark với tombstone load |
| **TWCS** (TimeWindow) | Time-series gần như immutable, data có TTL theo thời gian | Có thể drop nguyên SSTable đã hết hạn nếu cửa sổ và dữ liệu phù hợp |
| **UCS** (Unified, trên phiên bản có hỗ trợ) | Nhiều workload đa dạng, được khuyến nghị cho nhiều trường hợp trong Cassandra hiện đại | Cần xem phiên bản/option và benchmark, không suy TWCS luôn tốt hơn |

Không có chiến lược nào biến dữ liệu đã xóa thành giải phóng disk tức thì. Cần chọn dựa trên **partition model, tỷ lệ update/delete, TTL, read pattern, disk và I/O**.

### 16.1. Vì sao TWCS phù hợp với time-series có TTL?

Giả sử sự kiện được ghi theo thời gian và mỗi event có TTL 30 ngày. Nếu SSTable gom các giá trị sinh trong cùng cửa sổ, nhiều giá trị có thể hết hạn gần nhau, giúp compaction **loại toàn bộ SSTable** khi an toàn.

```text
Window ngày 01: toàn bộ dữ liệu TTL ~30 ngày
Window ngày 02: toàn bộ dữ liệu TTL ~30 ngày
...
Window ngày 31: window 01 có thể đã hết hạn và đủ điều kiện drop
```

Mô hình lý tưởng là **append-only/immutable**: không sửa đi sửa lại event cũ, không giữ một số cell trong partition với TTL rất khác các cell còn lại.

### 16.2. Cấu hình TWCS minh họa

```sql
ALTER TABLE nosql_lab.events_by_account
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

**Không copy một cửa sổ một ngày vào mọi workload.** Cửa sổ cần lựa chọn dựa trên TTL, lưu lượng, số SSTable, kích thước file và hướng dẫn của phiên bản Cassandra. Khi đổi strategy trên bảng cũ, SSTable hiện có có thể không tự được sắp lại như kỳ vọng.

### 16.3. Khi nào TWCS kém hiệu quả?

- Ghi muộn/backfill dữ liệu cũ vào memtable hiện tại.
- Đưa write timestamp cũ qua `USING TIMESTAMP` không kiểm soát.
- Update lại event cũ nhiều lần.
- Một số giá trị sống vĩnh viễn trộn với TTL 30 ngày.
- Nhiều TTL khác nhau khiến một SSTable không thể hết hạn toàn phần.
- Read repair/replica sync khiến dữ liệu cũ nhập vào SSTable thuộc cửa sổ mới.
- Một partition quá rộng kéo dài qua nhiều cửa sổ và có tombstones che giá trị trong SSTable khác.

TWCS có thể là lựa chọn tốt cho dữ liệu expiring time-series, **không phải lời khuyên chung cho mọi bảng có TTL**.

### 16.4. Tránh `unsafe_aggressive_sstable_expiration` theo mẹo tuning

Một số tùy chọn TWCS cho phép giảm kiểm tra an toàn khi loại SSTable đã hết hạn. Cờ kiểu `unsafe_aggressive_sstable_expiration` được đặt tên “unsafe” vì có thể cho phép drop dữ liệu/tombstone khi chúng vẫn còn liên quan đến SSTable khác.

Không bật chỉ để chữa disk pressure nếu chưa có phân tích chính xác, backup/rollback và approval vận hành. Đây có thể là **rủi ro correctness/data loss**, không đơn thuần tối ưu tốc độ.

## 17. TTL, write timestamp và đồng hồ: ba khái niệm cần phân biệt

Cassandra hòa giải phiên bản dữ liệu bằng **write timestamp**, thường tính theo microsecond. TTL xác định **khoảng thời gian sống** gắn với giá trị được ghi và việc hết hạn cần xử lý theo metadata/time trên các replica.

Ba trường thông dụng:

| Giá trị | Chức năng | Không chứng minh |
| --- | --- | --- |
| `WRITETIME(column)` | Timestamp của mutation để hòa giải giá trị | Không phải thời điểm nghiệp vụ tuyệt đối hoặc thời gian commit đa node |
| `TTL(column)` | Số giây sống còn lại của value | Không phải deadline pháp lý chính xác tới mili-giây |
| `created_at` do domain lưu | Thời điểm tạo sự kiện theo hợp đồng ứng dụng | Không bảo đảm Cassandra commit theo đúng thứ tự này |

### 17.1. Đồng hồ lệch có thể gây hậu quả gì?

Nếu các node/client có đồng hồ sai hoặc writer tự cung cấp timestamp không hợp lý:

- Một ghi có timestamp cũ có thể không thắng giá trị/tombstone mới.
- Một mutation xóa có timestamp khác kỳ vọng có thể che dữ liệu hoặc bị giá trị mới hơn lấn.
- Expiration/TTL metadata có thể tạo hành vi khó chẩn đoán gần thời điểm biên.
- Event time không còn tương ứng với thứ tự mutation.

Đồng bộ clock, hạn chế custom timestamp và test failover là yếu tố quan trọng. **Không dùng `USING TIMESTAMP` để giả vờ có thể backdate delete an toàn** nếu không hiểu reconciliation.

### 17.2. TTL rất dài và ranh giới năm 2038

Các bản Cassandra/định dạng lưu trữ có giới hạn biểu diễn expiration timestamp, được tài liệu hóa liên quan mốc **2038** và tùy chọn xử lý TTL overflow.

Không cấu hình TTL kéo dài hàng chục năm rồi mặc định luôn được chấp nhận; kiểm tra **phiên bản server, expiration time tối đa và overflow policy**. Dữ liệu lưu giữ lâu nên có retention contract và mô hình lưu trữ phù hợp hơn một TTL vô hạn trên bảng hot.

## 18. Java Driver 4.x: kết nối và chuẩn bị statement có TTL

Ví dụ Cassandra Java Driver 4.x, package `com.datastax.oss.driver.api`. Cần sẵn một `CqlSession` được cấu hình contact points, local datacenter, credentials/TLS và keyspace phù hợp.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.consistency.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Duration;
```

Lệnh insert có TTL là **query parameter**:

```java
PreparedStatement ps = session.prepare(
    "INSERT INTO nosql_lab.user_profiles " +
    "(user_id, display_name, phone) " +
    "VALUES (?, ?, ?) USING TTL ?"
);

int ttlSeconds = Math.toIntExact(
    Duration.ofMinutes(15).getSeconds()
);

BoundStatement bound = ps.bind(
    "U-401",
    "Lan",
    "0900000000",
    ttlSeconds
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
);

session.execute(bound);
```

Lưu ý:

- `session` được mở và chia sẻ qua lifecycle ứng dụng, không tạo mới mỗi HTTP request.
- `Duration` phải chuyển sang **giây** và kiểm tra phạm vi int/TTL hợp lệ.
- `LOCAL_QUORUM` có ý nghĩa phù hợp khi replication/datacenter được cấu hình; không thay repair hoặc durability contract.
- `execute` trả kết quả không có exception **không tự chứng minh tất cả replica đã lưu vĩnh viễn**.
- Với write có TTL tính từ thời điểm thực thi, đừng tự đánh dấu statement là idempotent khi retry có thể **gia hạn TTL/đổi timestamp** trái ý định nghiệp vụ.

### 18.1. Xử lý TTL từ API Java có validation

```java
static int validateTtlSeconds(Duration ttl) {
    if (ttl == null || ttl.isNegative() || ttl.isZero()) {
        throw new IllegalArgumentException(
            "TTL must be positive"
        );
    }

    long seconds = ttl.getSeconds();
    if (seconds <= 0 || seconds > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
            "TTL out of supported range"
        );
    }

    if (ttl.getNano() != 0) {
        throw new IllegalArgumentException(
            "TTL must be whole seconds"
        );
    }

    return Math.toIntExact(seconds);
}
```

Kiểm tra này chỉ bảo đảm **biểu diễn Duration theo giây nguyên và miền Java int**, không chứng minh expiration timestamp được Cassandra server chấp nhận trong mọi phiên bản. Adapter còn cần domain max TTL và xử lý lỗi server.

## 19. Java Driver: đọc `TTL(column)` đúng kiểu, không nhầm no TTL với 0

```java
PreparedStatement ps = session.prepare(
    "SELECT display_name, " +
    "TTL(display_name) AS ttl_seconds, " +
    "WRITETIME(display_name) AS write_time " +
    "FROM nosql_lab.user_profiles " +
    "WHERE user_id = ?"
);

Row row = session.execute(
    ps.bind("U-401").setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
).one();

if (row == null) {
    // Không có row live theo kết quả của lần đọc.
} else {
    String name = row.getString("display_name");

    Integer remaining = row.isNull("ttl_seconds")
        ? null
        : row.getInt("ttl_seconds");

    Long writeTimeMicros = row.isNull("write_time")
        ? null
        : row.getLong("write_time");

    // remaining==null: không có TTL được trả cho value này.
    // Không dùng writeTimeMicros như business createdAt.
}
```

Phân biệt:

- **Row null:** không có row live theo read ở thời điểm đó (có thể chưa từng ghi, bị xóa hoặc hết TTL).
- **Column null:** không có giá trị live ở cột được chọn hoặc không được lưu.
- **TTL value null:** giá trị live nhưng không có TTL, hoặc hàm không trả TTL cho đầu vào null; phải xét **column value** cùng lúc.
- **TTL > 0:** còn số giây; không phải một SLA bảo đảm bằng nanosecond.
- **WRITETIME:** metadata reconciliation, không phải thời gian server trả ACK.

### 19.1. Tránh trả `NOT_FOUND` khi thực chất server timeout

Nếu `session.execute` ném timeout/unavailable, không biến thành `Optional.empty()`. Đó là **không biết kết quả đọc**, không phải bằng chứng row không tồn tại.

Tương tự, kết quả không có row từ một read CL thấp trong lúc replica chưa đồng bộ không thể thay thế hợp đồng đọc nhất quán/có version.

### 19.2. Paging và tombstone

Cassandra driver có cơ chế paging cho result set. Paging giúp giới hạn lượng row live một lần lấy, **không làm tombstone scan biến mất** trên server. Đừng tăng page size vô hạn hoặc cho phép scan không giới hạn một partition rộng chỉ vì API muốn “lấy tất cả”.

## 20. Java Driver: cập nhật một field với TTL, giữ field khác

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "USING TTL ? SET phone = ? " +
    "WHERE user_id = ?"
);

BoundStatement statement = ps.bind(
    120, "0933333333", "U-401"
);

session.execute(statement);
```

Lệnh trên chỉ viết lại `phone` và TTL của phone. Không suy ra `display_name` được gia hạn.

### 20.1. Khi cần PATCH ba trạng thái

Giả sử HTTP API cho phép:

```json
{}
```

→ không sửa phone.

```json
{"phone": null}
```

→ xóa phone theo business contract.

```json
{"phone": "0944444444"}
```

→ gán phone.

Có thể xây CQL riêng theo intent hoặc dùng BoundStatement có **UNSET** đúng chỗ:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "SET phone = ? WHERE user_id = ?"
);

// Giữ nguyên: tốt nhất không phát UPDATE vô ích khi không có field.
BoundStatementBuilder keep = ps.boundStatementBuilder();
keep.unset(0);
keep.setString(1, "U-401");

// Xóa: mutation null sẽ tạo tombstone.
BoundStatementBuilder clear = ps.boundStatementBuilder();
clear.setToNull(0);
clear.setString(1, "U-401");

// Gán: ghi giá trị mới.
BoundStatementBuilder set = ps.boundStatementBuilder();
set.setString(0, "0944444444");
set.setString(1, "U-401");
```

Nếu không có field cần sửa, **không gửi UPDATE** là cách tránh write overhead và điều kiện bất ngờ. `UNSET` được đưa ra để làm rõ semantics; không dùng nó cho primary key hoặc vị trí mà CQL không hỗ trợ.

### 20.2. Mức độ quan trọng của phân loại lỗi

Một lỗi serialization trước khi gửi khác timeout sau khi coordinator có thể đã chấp nhận mutation. Với DELETE/UPDATE/TTL, client cần xử lý `UNKNOWN` khi không xác minh được effect, nhất là khi có retry và operation không idempotent theo intent.

## 21. Thiết kế expiration theo absolute deadline

TTL trong CQL là **số giây tính từ thời điểm ghi của mutation**. Nếu nghiệp vụ yêu cầu “sự kiện này phải hết hiệu lực đúng 12:00 UTC ngày X”, việc retry một lệnh `USING TTL 3600` lúc 11:30 có thể đẩy expiration từ 12:00 sang 12:30.

Giải pháp thường cần **absolute expiresAt** của business intent:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static int ttlForDeadline(
    Instant expiresAt,
    Clock clock
) {
    Instant now = clock.instant();
    Duration remaining = Duration.between(now, expiresAt);

    if (remaining.isNegative() || remaining.isZero()) {
        throw new IllegalArgumentException("Already expired");
    }

    // Ví dụ policy làm tròn lên giây, rồi kiểm tra miền.
    long secs = remaining.getSeconds();
    if (remaining.getNano() > 0) {
        secs = Math.addExact(secs, 1);
    }

    if (secs > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("TTL too large");
    }
    return Math.toIntExact(secs);
}
```

Đoạn code minh họa tính TTL còn lại từ một deadline ổn định; cần chính sách chống clock skew, ranh giới rounding và giới hạn TTL của server.

### 21.1. TTL vẫn không thay thế deadline nghiệp vụ

Nếu hệ yêu cầu tuyệt đối không phục vụ event sau `expires_at`, reader có thể kiểm tra **giá trị deadline do domain lưu** sau khi đọc, không chỉ tin vào một TTL tương đối.

Ví dụ:

```java
if (event.expiresAt().isBefore(clock.instant())
    || event.expiresAt().equals(clock.instant())) {
    return Optional.empty();
}
```

Đây là **business validity check**, không đồng nghĩa Cassandra đã xóa vật lý. Đừng cố dùng `ALLOW FILTERING` để quét toàn bảng theo expiresAt nếu data model không hỗ trợ truy vấn đó hiệu quả.

### 21.2. TTL không phải job scheduler

Một yêu cầu “đúng 12:00 gửi thông báo” không nên dùng Cassandra TTL và chờ một event xóa phát ra đúng thời điểm. TTL không hứa sinh notification/trigger đúng lịch. Dùng scheduler/queue phù hợp với durability và delivery semantics riêng.

## 22. Xóa một row và đối chiếu trạng thái sau DELETE

Ví dụ xóa profile:

```java
PreparedStatement deleteProfile = session.prepare(
    "DELETE FROM nosql_lab.user_profiles WHERE user_id = ?"
);

session.execute(
    deleteProfile.bind("U-401")
);
```

Từ ứng dụng, một SELECT tiếp theo không thấy row không đủ để kết luận:

- Row chắc chắn đã tồn tại trước đó.
- Tombstone đã lan đến mọi replica.
- Toàn bộ SSTable/backup đã được xóa vật lý.
- Không còn replica offline giữ dữ liệu cũ.
- Chính DELETE của request này đã thắng, chứ không phải TTL hoặc một request khác.

### 22.1. DELETE không nhất thiết kiểm tra tồn tại trước

Cassandra thường ghi deletion marker theo khóa/điều kiện CQL hợp lệ ngay cả nếu giá trị trước đó không có theo quan sát của request. Việc **đọc để xem tồn tại rồi DELETE** tạo race, không tự đảm bảo return “đã xóa đúng một row”.

Nếu nghiệp vụ bắt buộc điều kiện tồn tại, xem LWT `IF EXISTS` với cost/consistency phù hợp, nhưng phải hiểu đây không phải thay thế một lookup/audit và cũng có thể tạo thêm tải contention.

### 22.2. Timeout sau DELETE

```text
Java gửi DELETE X
Coordinator áp dụng tombstone
ACK bị mất
Java retry DELETE X với timestamp mới
```

Một DELETE lặp có thể giữ kết quả logic “không có X” trong trường hợp đơn giản, nhưng **không tự idempotent theo ý định kinh doanh** nếu cùng ID đã được tạo lại giữa hai attempts hoặc custom timestamp làm thay đổi thứ tự thắng.

Với dữ liệu quan trọng, dùng operation ID/generation, CAS/LWT khi cần và bảo vệ lifecycle của key. Đừng tự tạo timestamp tùy ý để “cho chắc thắng” vì có thể che các write hợp lệ về sau.

## 23. Giảm tombstone từ tầng thiết kế dữ liệu

Tối ưu thường bắt đầu **trước khi sửa cấu hình Cassandra**.

### 23.1. Thiết kế partition có giới hạn

Nếu một tài khoản có hàng triệu event trong cùng partition, DELETE/TTL tạo rất nhiều marker và một lần đọc có thể quét khối lượng lớn.

Thay vì:

```sql
PRIMARY KEY ((account_id), event_id)
```

cân nhắc bucket phù hợp:

```sql
PRIMARY KEY ((account_id, bucket), event_id)
```

Ví dụ bucket theo ngày/tuần/tháng dựa vào volume và query SLA. **Không chọn bucket theo lịch một cách máy móc**: tài khoản có 10 event/tháng khác tài khoản có 10 triệu event/ngày.

### 23.2. Tránh update null ồ ạt

Một ETL nhận payload thiếu field có thể map mọi field không thấy thành CQL `NULL` rồi ghi:

```text
100.000 profiles × 8 trường không có
-> có thể tạo rất nhiều deletion markers
```

Nếu ý nghĩa của field thiếu là **không sửa**, dùng UNSET/bỏ field khỏi mutation. Nếu thực sự muốn xóa, phải chấp nhận chi phí và có retention/compaction plan.

### 23.3. Chọn TTL nhất quán

Trong workload time-series immutable, các value gần nhau có TTL gần nhau giúp SSTable hết hạn cùng lúc. Trộn giá trị vĩnh viễn và TTL ngắn trong cùng partition/SSTable có thể cản trở drop hoàn toàn.

Nếu một thuộc tính cần lưu lâu dài, cân nhắc **tách bảng** hoặc tách lifecycle, không dùng một row gồm một cột sống 10 năm và hàng nghìn cột TTL 1 ngày rồi mong dọn disk rẻ.

### 23.4. Đừng coi DELETE nhiều hàng là công cụ tiết kiệm disk tức thì

Một lệnh DELETE trên partition rộng có thể tạo range/partition tombstone, khiến query phải xét marker mới và old data trong những SSTable khác. Nếu phần lớn dữ liệu có retention theo thời gian, thiết kế bucket/TTL/TWCS thích hợp thường giúp giảm chi phí xóa hàng loạt.

### 23.5. Không dùng CQL collections cho danh sách tăng vô hạn

Một `list<...>` lớn bị thêm/xóa phần tử liên tục có thể phát sinh mutation/marker và read amplification không mong muốn. Với hàng triệu sự kiện, nên dùng row/clustering data model thay vì một collection CQL vô hạn trong một cell.

## 24. Vận hành: quan sát tombstone và chẩn đoán đúng chỗ

Một truy vấn chậm do tombstone thường có **đặc điểm khác** truy vấn chậm vì network hoặc CPU Java.

Cần theo dõi:

| Tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| Tombstone scan histogram/metrics | Mỗi read đang quét bao nhiêu tombstone? |
| Tombstone warning/failure logs | Query/partition nào vượt ngưỡng cảnh báo? |
| P95/P99 read latency | Có tương quan với retention/TTL hết hạn? |
| SSTable count/size | Có nhiều file/phiên bản cần hòa giải? |
| Pending compaction tasks | Có backlog khiến marker tồn tại lâu? |
| Disk used và disk free | Data hết TTL nhưng bytes chưa được thu hồi? |
| Repair progress/success | Replica nào chưa nhận deletion/replica lag? |
| Unrepaired data/last repair | Có nguy cơ zombie nếu grace hết? |
| Table TTL distribution | Có nhiều TTL khác nhau/giá trị không TTL không? |
| Partition sizes | Có hot/wide partition quá lớn không? |
| Application DELETE/NULL rate | Adapter có tạo tombstones ngoài ý định? |

Các metric/log/threshold cụ thể thay đổi theo Cassandra version, cấu hình và hệ observability. Không dựa vào **một** chỉ số tombstone count để kết luận phải hạ grace.

### 24.1. Lệnh vận hành tham khảo, không tự chạy trên production

```bash
nodetool tablestats nosql_lab.events_by_account
nodetool compactionstats
nodetool tpstats
```

Tùy phiên bản, có thể dùng các công cụ SSTable như `sstableexpiredblockers` để điều tra SSTable hết hạn bị cản drop. Chỉ vận hành theo runbook có quyền, hiểu ảnh hưởng workload, không tự khởi chạy repair/compaction chỉ vì một bài hướng dẫn.

### 24.2. Cảnh báo tombstone không đồng nghĩa data corruption

Một cảnh báo nhiều tombstone thường cho biết **chi phí scan tăng** hoặc nguy cơ vượt read threshold. Nó không trực tiếp chứng minh dữ liệu sai. Ngược lại, thiếu warning không chứng minh grace/repair được cấu hình an toàn.

Cần kiểm tra kết quả đọc, tác động latency và khả năng phục hồi deletion riêng biệt.

## 25. Repair, grace và quy trình xử lý node offline dài ngày

Một runbook an toàn cho node bị offline:

1. Xác định lần cuối node tham gia replication/repair và thời gian offline.
2. Xác định các bảng đang có explicit DELETE/TTL, `gc_grace_seconds` của mỗi bảng.
3. Đánh giá liệu tombstone có thể đã được purge ở các replica còn lại không.
4. **Không đưa node cũ trở lại ngay** nếu có nguy cơ zombie; theo quy trình recovery/rebuild/replace/repair đã thẩm định cho phiên bản/topology.
5. Kiểm tra consistency/read behavior và business invariants sau khi phục hồi.
6. Lập lại lịch repair có **buffer nhỏ hơn grace** và cảnh báo khi missed window.

### 25.1. Không nhầm repair với backup

Repair giúp đồng bộ replica theo ngữ nghĩa Cassandra, **không** cho phép quay về trạng thái lịch sử đã biết nếu cả cluster đã xóa nhầm dữ liệu. Snapshot/backup/restore có failure model khác.

### 25.2. Xóa nhầm được đồng bộ nhanh vẫn là xóa nhầm

Nếu operator chạy DELETE toàn partition thay vì một row, repair có thể đưa tombstone tới mọi replica rất hiệu quả. Điều này giúp consistency nhưng không phục hồi dữ liệu bị xóa nhầm. Cần backup, quyền truy cập chặt và audit operations.

### 25.3. Giảm grace có thể tăng nguy cơ privacy

Dữ liệu cá nhân đã bị xóa cần **không sống lại** từ replica cũ. Một cách tuning grace thiếu đánh giá có thể làm thất bại mục tiêu đó. Đặt retention/deletion policy cùng replication/repair plan, không tách riêng team bảo mật và team vận hành.

## 26. Retention và quyền xóa: TTL không chứng minh đã xóa sạch

Khi ứng dụng có yêu cầu bảo vệ dữ liệu cá nhân:

- TTL làm dữ liệu hết hiệu lực logic theo TTL metadata.
- Tombstone có thể tồn tại trong SSTable sau khi SELECT không trả data.
- Snapshot/backup vẫn có thể chứa bản cũ cho đến khi retention xóa chúng.
- Replica offline có thể giữ dữ liệu chưa nhận deletion.
- Các projection/cache ở Redis, MongoDB hoặc Neo4j có vòng đời riêng.
- Event logs cũng có thể tiếp tục chứa payload cũ.

### 26.1. Một deletion workflow có bằng chứng

```mermaid
flowchart TD
    API["Delete request with operationId"] --> C["Cassandra DELETE / TTL contract"]
    C --> L["Lưu kết quả/audit theo policy"]
    L --> P["Propagate delete/tombstone tới projections"]
    P --> R["Repair + compaction + backup retention"]
    R --> V["Verify data not visible + deletion not resurrected"]
```

Việc có thể chứng minh **xóa logic** khác chứng minh **bytes đã bị loại khỏi mọi bản sao vật lý**. Khi hợp đồng yêu cầu xóa vật lý hoặc privacy controls mạnh, phải kiểm soát backups/snapshots, key destruction/encryption hoặc quy trình retention đáp ứng tiêu chuẩn pháp lý cụ thể.

### 26.2. Không để backup restore hồi sinh dữ liệu đã xóa

Một snapshot trước lúc DELETE có thể chứa data cũ. Khi restore snapshot, phải bảo đảm replay deletion/tombstone/ledger phù hợp và đối soát downstream; không đơn giản khôi phục rồi mở reads trước khi xử lý các xóa bắt buộc sau mốc snapshot.

## 27. Những lỗi thiết kế thường gặp và cách sửa

| Anti-pattern | Tác động | Hướng khắc phục |
| --- | --- | --- |
| Coi TTL là xóa disk ngay | Dự đoán sai capacity | Theo dõi compaction và SSTable |
| Coi `gc_grace_seconds` là TTL | Dữ liệu sống lâu/ngắn sai | Tách expiration và deletion grace |
| Đặt `gc_grace_seconds=0` để dọn nhanh | Nguy cơ zombie | Thiết kế repair/downtime window đúng |
| DELETE hàng loạt trên wide partition | Tombstone scan lớn | Bucket/retention/compaction phù hợp |
| Java PATCH thiếu field → bind NULL | Tạo tombstones vô ý | Dùng UNSET hoặc chỉ tạo mutation cần thiết |
| Ghi lại một field với TTL mới | Aggregate còn cột thiếu | Đồng bộ TTL theo entity policy |
| `USING TTL 0` trên bảng có default TTL | Giá trị có thể sống vĩnh viễn | Validate writer/retention contract |
| Mark write TTL là idempotent vô điều kiện | Retry thay deadline/timestamp | Absolute expiry/operation ID |
| Retry DELETE liên tục sau timeout | Thay timestamp, có thể che dữ liệu mới | Reconcile/generation/expected version |
| Trộn TTL và no-TTL trong time-series | SSTable khó hết hạn toàn phần | Tách lifecycle/table |
| TWCS trên dữ liệu update liên tục | Lợi ích drop SSTable giảm | Chọn compaction theo workload thực |
| Bật aggressive SSTable expiration | Rủi ro data loss/resurrection | Tránh tùy chọn unsafe |
| `SELECT ... LIMIT 10` rồi giả định scan 10 cell | Đánh giá sai read cost | Measure tombstone scanned |
| Chỉ dựa vào read repair | Replica không được đọc vẫn cũ | Repair schedule và node recovery |
| Xem SELECT trống là mọi replica đã xóa | Data có thể còn tại replica/snapshot | Xác minh repair, backup, consistency |
| Coi `WRITETIME` là createdAt nghiệp vụ | Thứ tự/timestamp sai | Lưu domain timestamp riêng |

## 28. Ma trận kiểm thử tích hợp Cassandra

Một bài học TTL/tombstone cần kiểm thử trên **Cassandra thật** hoặc test cluster gần phiên bản/topology mục tiêu. Unit test mock driver không thể chứng minh compaction, expiration hay zombie risk.

| Kịch bản | Kỳ vọng cần kiểm chứng |
| --- | --- |
| INSERT TTL 5 giây | `TTL(col)` giảm rồi value không live |
| INSERT không TTL | `TTL(col)` là null theo semantics |
| Bảng có default TTL | Writer không chỉ định TTL áp default |
| `USING TTL 0` | Value mới không hết hạn theo default |
| UPDATE chỉ một field với TTL | Field khác không tự refresh |
| UPDATE giá trị null | Field bị xóa/tombstone, không phải BSON Null |
| Bind UNSET | Field không bị ghi đè |
| Bind NULL | Field bị xóa theo CQL |
| DELETE một cell | Các regular values khác còn |
| DELETE một row | Row không xuất hiện ở lần read hợp lệ |
| DELETE partition | Các clustering rows bị xóa logic |
| LWT `IF EXISTS` | Phân biệt điều kiện không thỏa với exception |
| Replica offline lúc DELETE | Repair/failover có giữ deletion? |
| Offline vượt grace | Test/recovery runbook tránh zombie |
| Nhiều expired cells | Read tombstone scan/latency tăng thế nào |
| Compaction sau grace | Disk giảm khi đủ điều kiện, không đúng thời điểm cố định |
| TWCS time-series append-only | SSTable hết hạn có được drop an toàn |
| TWCS có late write | Có làm giảm hiệu quả drop |
| TTL gần giới hạn 2038 | Server xử lý overflow theo cấu hình |
| Timeout sau DELETE | App không báo chắc chắn rollback |
| Retention/restore | Snapshot cũ có tạo lại data đã xóa không |

### 28.1. Ví dụ JUnit lõi cho TTL

```java
@Test
void ttlCanBeObservedThenDataExpires() {
    PreparedStatement insert = session.prepare(
        "INSERT INTO nosql_lab.user_profiles " +
        "(user_id, display_name) VALUES (?, ?) USING TTL ?"
    );
    session.execute(insert.bind("U-TTL-TEST", "Lan", 5));

    PreparedStatement select = session.prepare(
        "SELECT display_name, TTL(display_name) AS remaining " +
        "FROM nosql_lab.user_profiles WHERE user_id = ?"
    );

    Row before = session.execute(
        select.bind("U-TTL-TEST")
    ).one();

    assertNotNull(before);
    assertEquals("Lan", before.getString("display_name"));
    assertFalse(before.isNull("remaining"));

    // Test thực tế dùng Awaitility/polling có deadline đủ lớn.
    // Không dùng sleep cố định để suy đoán compaction/disk cleanup.
}
```

Ví dụ là **phần lõi** test, cần Spring/JUnit setup hoặc Testcontainers/local Cassandra, cách tạo session và cleanup data. Để kiểm tra expiration, polling có timeout và assertion row không còn live; không coi TTL hết là bằng chứng tombstone đã bị purge.

### 28.2. Test concurrency/repair không làm trên production

Fault injection node offline, repair, compaction hoặc disk full cần môi trường cô lập và runbook. Không tự chạy test `gc_grace_seconds=0` trên bảng production để thấy “nó dọn nhanh hơn” rồi kết luận an toàn.

## 29. Bài tập tình huống

### Bài tập A: Vì sao row có thể tồn tại sau khi một cột hết TTL?

U-301 có `display_name` và `phone` cùng TTL 60 giây. Sau 30 giây, app cập nhật `phone` với TTL 300 giây.

**Câu hỏi:** sau tổng cộng 70 giây kể từ insert, row có thể trông thế nào?

**Gợi ý:** `display_name` đã hết TTL, `phone` vẫn live do được viết lại. Không có quy luật “cả row biến mất vì TTL của insert ban đầu”.

### Bài tập B: Xóa xong sao disk không giảm?

Ứng dụng DELETE 100.000 events, truy vấn trả ít row hơn nhưng disk gần như không đổi.

**Gợi ý:** DELETE ghi tombstone, old SSTables còn, compaction cần thời gian/grace/an toàn với SSTables khác. Không hạ grace mù hoặc chạy major compaction hàng loạt.

### Bài tập C: Node trở lại sau 14 ngày

RF=3, C offline từ ngày 1, DELETE xảy ra ngày 2; `gc_grace_seconds`=10 ngày. Ngày 15 C quay lại.

**Câu hỏi:** nguy cơ gì và giải pháp vận hành?

**Gợi ý:** tombstone có thể đã được purge ở A/B trước khi C nhận deletion; dữ liệu cũ có thể resurrect. Phải theo quy trình node replacement/rebuild/repair an toàn, không đưa C vào như replica bình thường không kiểm tra.

### Bài tập D: PATCH Java sinh quá nhiều tombstone

Một DTO chỉ gửi `display_name`, nhưng mapper bind `phone=null` vào `UPDATE SET phone=?`.

**Gợi ý:** null là mutation xóa cell; phân biệt trường không có trong payload với explicit null, dùng UNSET hoặc không gửi update cho phone.

### Bài tập E: TTL và retries

Đơn hàng hết hạn chính xác 10:00. Lúc 09:00, client gửi mutation `USING TTL 3600`; timeout. Lúc 09:30, client retry cùng TTL.

**Gợi ý:** lần retry có thể thay expiration thành 10:30. Tính TTL từ `expiresAt=10:00` cố định, kiểm soát operation ID và việc retry sau khi commit chưa rõ.

### Bài tập F: TWCS nhưng bảng vẫn phình

Bảng event dùng TWCS, hầu hết TTL 30 ngày nhưng mỗi event được UPDATE tags/metadata hàng ngày, một số field không TTL.

**Gợi ý:** late updates, mixed TTL/no-TTL và data từ nhiều cửa sổ làm SSTable khó hết hạn toàn phần. Xem xét immutable time series, tách metadata sống lâu và đánh giá compaction strategy khác.

### Bài tập G: `LIMIT 10` vẫn timeout

Partition có một triệu row, 99% đã TTL expired. Java query có `LIMIT 10`.

**Gợi ý:** Cassandra có thể phải scan/hòa giải nhiều tombstone để tìm 10 row live. Bucket nhỏ, retention/data model phù hợp và đo tombstone scans; không chỉ tăng timeout.

### Bài tập H: Xóa dữ liệu cá nhân bằng TTL

Security team yêu cầu xóa tài khoản và dữ liệu liên quan ngay, ứng dụng đặt TTL=1 ngày rồi báo “đã xóa”.

**Gợi ý:** TTL chưa hết và không có cơ chế xóa logical ngay; khi hết, dữ liệu cũ vẫn có thể trong SSTable, snapshots và backups. Cần explicit deletion, replica repair, backup retention và quy trình chứng minh theo policy.

## 30. Checklist review code và thiết kế Cassandra TTL

1. Field nào chịu TTL, TTL theo giây hay mili-giây?
2. TTL là **per write/cell value** hay policy mặc định bảng? Có writer nào dùng TTL 0?
3. Có cột sống lâu hơn các cột khác trong cùng aggregate không?
4. Đã phân biệt **field không gửi** với **explicit null/delete** ở Java chưa?
5. Mutation có tạo tombstone không cần thiết không?
6. Bảng có counter hoặc kiểu dữ liệu không hỗ trợ TTL như mong đợi không?
7. `TTL(column)` và `WRITETIME(column)` được dùng đúng ý nghĩa chưa?
8. CQL DELETE tác động cell, row, range hay partition?
9. Partition có giới hạn kích thước và clustering access pattern rõ không?
10. Có trộn TTL/no-TTL hoặc nhiều TTL chênh lệch trong cùng workload không?
11. Compaction strategy có phù hợp Cassandra version và workload thực không?
12. Có dùng TWCS trên immutable time-series thay vì update nhiều lần không?
13. Có bật tùy chọn compaction “unsafe” mà chưa đánh giá rủi ro không?
14. `gc_grace_seconds` có được chọn theo repair/downtime/failure model?
15. Repair có lịch, monitoring và buffer để hoàn tất trước grace không?
16. Node offline quá grace có runbook rebuild/recovery, tránh zombie không?
17. Tombstone warnings/scan histograms/read P99 có được quan sát không?
18. `LIMIT`/paging có bị hiểu nhầm là giới hạn tombstone scan không?
19. Đã phân biệt logical deletion với physical cleanup và backup retention chưa?
20. Timeout sau DELETE/UPDATE có được phân loại UNKNOWN và đối soát không?
21. Retry ghi TTL có làm thay đổi deadline nghiệp vụ không?
22. Đồng hồ và custom write timestamps có được kiểm soát không?
23. Dữ liệu hết hạn có bị lưu ở Redis/MongoDB/Neo4j projection lâu hơn không?
24. Integration tests có xác minh TTL, field-level delete, compaction và replica failure không?
25. Có tài liệu rõ điều gì được phép mất và khi nào xóa phải được chứng minh trên mọi bản sao không?

## 31. Ghi nhớ

- **TTL là hết hiệu lực logic của giá trị**, không đồng nghĩa xóa disk ngay; giá trị đã hết hạn được xử lý như dữ liệu bị đánh dấu xóa.
- **Tombstone ghi lại việc xóa theo timestamp**, giúp dữ liệu cũ trên SSTable hoặc replica không dễ xuất hiện lại.
- **DELETE/cập nhật null có thể tạo tombstone**; Java Driver `NULL` khác `UNSET`.
- **TTL áp dụng cho các value được ghi**, không phải một thời gian sống duy nhất bất biến của cả row; cập nhật từng cột có thể làm TTL khác nhau.
- **`TTL(column)` trả số giây còn lại**, `WRITETIME(column)` là metadata của write timestamp, không phải business createdAt.
- **`gc_grace_seconds` là cửa sổ bảo vệ deletion trước khi tombstone đủ điều kiện dọn**, không phải TTL bổ sung hay lịch giải phóng disk chính xác.
- **Compaction chỉ purge khi an toàn**, phụ thuộc SSTable cũ, repaired/unrepaired state và policy; grace hết không ép disk giảm.
- **Replica vắng mặt quá lâu có thể gây zombie resurrection** nếu tombstone đã bị purge. Repair/downtime plan và recovery runbook rất quan trọng.
- **Nhiều tombstone làm read path tốn kém** ngay cả khi `LIMIT` nhỏ hoặc ít row live; cần đo partition size, tombstone scan và P99.
- **TWCS phù hợp với time-series gần như immutable và TTL đều**, không phải đáp án mặc định cho mọi bảng; update muộn/mixed TTL có thể cản dọn SSTable.
- **Retry sau timeout không luôn an toàn**: DELETE có timestamp, TTL tương đối và version của data có thể thay đổi; dùng operation ID/absolute deadline khi cần.
- **Privacy và retention cần quy trình xuyên replica, snapshot, backup và projections**, không chỉ một lệnh DELETE hoặc một TTL.

## 32. Tài liệu đối chiếu

Các hành vi/version-sensitive nên được kiểm tra trực tiếp với tài liệu Apache Cassandra tương ứng phiên bản cụm đang chạy:

- [Apache Cassandra — Tombstones và zombie resurrection](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra — Compaction overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html)
- [Apache Cassandra — Time Window Compaction Strategy](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra — CQL Data Manipulation, TTL và TIMESTAMP](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CREATE TABLE options](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/create-table.html)

Hướng dẫn trên đặt trọng tâm vào ngữ nghĩa và cách kiểm chứng; giá trị mặc định, API, tên metric và tùy chọn compaction có thể khác theo phiên bản Cassandra, driver và dịch vụ managed.
