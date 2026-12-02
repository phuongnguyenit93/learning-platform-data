# Dấu thời gian ghi, cập nhật từng cột và chính sách xử lý xung đột

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **write timestamp** dùng để hòa giải bản sao trong Cassandra với giá trị cột kiểu `timestamp`, thời điểm sự kiện nghiệp vụ và thời điểm ứng dụng Java nhận ACK.
- Giải thích cơ chế **last-write-wins (LWW) ở mức cell**, trong đó một row có thể được ghép từ nhiều lần ghi khác nhau.
- Sử dụng CQL `INSERT`, `UPDATE`, `DELETE`, `USING TIMESTAMP`, `USING TTL` và `WRITETIME()` để quan sát cách cập nhật từng cột được áp dụng.
- Nhận diện **upsert**, tombstone, dữ liệu hết TTL, clock skew, timestamp đặt ở tương lai, tie-break khi timestamp bằng nhau và khả năng dữ liệu cũ xuất hiện lại.
- Biết tại sao LWW không tự thực thi business invariant, và sử dụng **lightweight transaction (LWT)** với `IF` để làm compare-and-set khi có tranh chấp.
- Viết Java dùng **Apache Cassandra Java Driver 4** với prepared statement, consistency level, conditional update và phân loại kết quả đã áp dụng/chưa áp dụng/chưa rõ.
- Thiết kế chính sách timestamp cho dữ liệu thiết bị, event đến sai thứ tự, sửa từng trường và kiểm thử theo kịch bản cạnh tranh hoặc lỗi phân tán.

## 1. Vì sao “ghi sau thắng” là một khái niệm dễ hiểu sai?

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** khảo sát cách ứng dụng Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Bài thuộc chương **Cassandra căn bản**, tập trung vào cách Cassandra xử lý dữ liệu khi nhiều client hoặc replica cùng ghi một partition/row.

Giả sử có hai API:

~~~text
10:00:00.100  Java A gửi status = MAINTENANCE
10:00:00.110  Java B gửi status = ACTIVE
10:00:00.120  Java B nhận ACK
10:00:00.130  Java A nhận ACK
~~~

Liệu `MAINTENANCE` thắng vì ACK tới Java muộn hơn? **Không thể kết luận như vậy.**

Cassandra so sánh các giá trị/tombstone theo **timestamp gắn với mutation ở mức lưu trữ**. Timestamp này có thể được tạo tại coordinator/client theo cấu hình hoặc được chỉ định bằng `USING TIMESTAMP`. Nó **không nhất thiết trùng** lúc Java gọi method, lúc replica áp dụng mutation hay thứ tự ACK.

Một nhầm lẫn thứ hai:

~~~text
Java A UPDATE status = MAINTENANCE
Java B UPDATE firmware = 2.4.1
~~~

Cassandra không mặc nhiên chọn **toàn bộ row của A** hoặc **toàn bộ row của B**. Với các cột scalar thông thường, mỗi cột có thể mang write timestamp riêng. Row cuối có thể giữ **status từ A** và **firmware từ B**.

> **Ý chính:** Cassandra hướng tới hội tụ các bản sao bằng quy tắc hòa giải mutation theo timestamp, nhưng không tự hiểu “thao tác nào đúng nghiệp vụ” hay “trạng thái nào phải đi cùng trạng thái nào”.

### 1.1. Bối cảnh dữ liệu: thiết bị IoT

Ta dùng bảng trạng thái thiết bị:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    firmware text,
    last_seen_at timestamp,
    reading_count bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Mỗi row thuộc đúng một partition `(tenant_id, device_id)` trong thiết kế minh họa. Đây là bảng đọc/ghi theo ID, không phải thiết kế cho query tùy ý “mọi thiết bị đang ACTIVE”; truy vấn đảo ngược cần bảng theo query pattern hoặc chỉ mục phù hợp.

Một trạng thái:

~~~text
tenant_id      = factory-a
device_id      = pump-07
status         = ACTIVE
firmware       = 2.4.0
last_seen_at   = 2026-11-29T08:00:00Z
reading_count  = 123
version        = 7
~~~

`version` là **cột nghiệp vụ do ứng dụng quản lý**, không phải write timestamp nội bộ Cassandra. Nó chỉ bảo vệ tranh chấp khi dùng điều kiện/CAS phù hợp, không phải cứ tăng số này là database tự kiểm tra.

### 1.2. Ba câu hỏi cần tách

| Câu hỏi | Cơ chế liên quan | Không nên suy từ |
| --- | --- | --- |
| Giá trị cuối của một cell trên các replica là gì? | Write timestamp, tombstone và hòa giải bản sao | Thứ tự nhận ACK ở Java |
| Có thể cập nhật một thuộc tính mà giữ nguyên thuộc tính khác không? | CQL partial-column `UPDATE` | Giả định toàn row bị thay thế |
| Ai được phép chuyển trạng thái khi hai request cùng sửa? | `IF`/LWT, version, state machine, quyền truy cập | LWW một mình |

Một hệ phân tán đúng cần trả lời cả ba, thay vì chọn một cơ chế rồi mong nó giải quyết tất cả.

## 2. Write timestamp trong Cassandra là gì?

### 2.1. Dấu thời gian của mutation, không phải cột thời gian nghiệp vụ

Với scalar cell, Cassandra lưu giá trị cùng **write timestamp** phục vụ reconciliation. Một row có thể có:

~~~text
Cell                Value           Write timestamp (microseconds)
status              ACTIVE          1795939200000000
firmware            2.4.0           1795939199000000
reading_count       123             1795939198000000
~~~

Tất cả cùng một row nhưng mang các mốc ghi khác nhau. Khi đọc, Cassandra có thể phải hợp nhất dữ liệu từ memtable, SSTables và/hoặc replica; không nhất thiết có một “write timestamp duy nhất của row”.

Các con số là ví dụ minh họa. `WRITETIME(column)` cung cấp timestamp ghi **ở đơn vị microsecond** cho các cột được hỗ trợ. Nó không phải Unix milliseconds và không phải version nghiệp vụ.

### 2.2. Cột CQL `timestamp` khác `USING TIMESTAMP`

~~~sql
UPDATE device_state_by_id
SET last_seen_at = '2026-11-29T08:01:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

`last_seen_at` là **giá trị dữ liệu nghiệp vụ** có kiểu CQL `timestamp`, thường mang độ chính xác mili giây. Nó nói rằng hệ ghi nhận lần heartbeat vào lúc nào; **không mặc nhiên quyết định mutation nào sẽ thắng**.

Ngược lại:

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 1795939260000000
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

`USING TIMESTAMP` chỉ định **write timestamp của mutation**, tính bằng **microseconds từ Unix epoch**. Nó ảnh hưởng việc các giá trị cạnh tranh được hòa giải. Nếu dùng sai đơn vị (milliseconds thay vì microseconds), bản ghi có thể mang timestamp lệch rất xa mong muốn.

### 2.3. Ai tạo write timestamp?

Trong thực tế Cassandra và Java Driver hỗ trợ các đường cấp timestamp khác nhau tùy phiên bản/cấu hình, gồm:

- **Client/driver timestamp generator** tạo timestamp cho statement.
- **Coordinator** gán timestamp khi không có timestamp được cung cấp qua đường tương ứng.
- CQL `USING TIMESTAMP` đặt giá trị tường minh đối với statement hỗ trợ.

Do đó, **không mặc định tất cả timestamps đều đến từ đồng hồ coordinator**. Hãy kiểm tra cấu hình timestamp generator của driver, Cassandra và cách statement được thực thi.

Đối với Java Driver 4, timestamp generator thường cố gắng duy trì thứ tự đơn điệu trong phạm vi generator; điều đó **không biến nhiều JVM thành một đồng hồ toàn cục** và không tạo thứ tự nghiệp vụ xuyên nhiều producer.

### 2.4. “Last-write-wins” nghĩa là timestamp cao hơn, không phải “request cuối”

~~~text
T1 = 300 microseconds: status = MAINTENANCE
T2 = 250 microseconds: status = ACTIVE

Mutation T2 đến replica SAU T1.
Trạng thái cuối vẫn có thể là MAINTENANCE,
vì timestamp 300 > 250.
~~~

Một mutation mới tới về thời gian mạng có thể bị bỏ qua nếu timestamp của nó **thấp hơn timestamp hiện có** của cùng cell.

Chính sách này cho phép các replica hợp nhất dữ liệu mà không cần các request tới theo cùng thứ tự vật lý. Nhưng nó có nhược điểm: timestamp tạo sai, đến từ đồng hồ bị lệch hoặc từ nguồn không đáng tin cậy có thể quyết định giá trị thắng theo cách **không mong muốn về nghiệp vụ**.

## 3. Mô hình hòa giải tại mức cell

### 3.1. Hai cột có thể được cập nhật độc lập

Giả sử:

~~~text
Ban đầu:
  status   = ACTIVE        (timestamp 100)
  firmware = 2.4.0         (timestamp 100)
~~~

Hai mutation:

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 110
SET status = 'MAINTENANCE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';

UPDATE device_state_by_id
USING TIMESTAMP 120
SET firmware = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Trạng thái hợp nhất:

~~~text
status   = MAINTENANCE    (timestamp 110)
firmware = 2.4.1          (timestamp 120)
~~~

**Không có xung đột giữa hai cell khác nhau** chỉ vì chúng thuộc cùng row. Đây là lợi thế lớn khi các hệ ghi những trường độc lập.

Tuy nhiên, Cassandra **không tự ràng buộc** `status` và `firmware` phải tương ứng một phiên bản tổng thể. Nếu use case yêu cầu một bộ ba `(status, firmware, approvedBy)` luôn thay cùng nhau, chỉ cập nhật từng cột không đủ để bảo vệ invariant đó.

### 3.2. Hai mutation của cùng một cột

~~~text
Replica A nhận: status = ACTIVE       @ timestamp 250
Replica B nhận: status = MAINTENANCE  @ timestamp 300
Replica C vẫn:  status = ACTIVE       @ timestamp 200
~~~

Khi Cassandra đọc và hòa giải dữ liệu, mutation tại timestamp 300 có ưu thế hơn các giá trị cũ của cùng cell (giả định không có tombstone hoặc mutation đặc biệt có timestamp cao hơn).

~~~text
Sơ đồ logic:

Client X -- status=ACTIVE @250 ------> Replica A
Client Y -- status=MAINTENANCE @300 -> Replica B
                                       |
Read/reconciliation ---- compare write timestamps
                                       |
                              status=MAINTENANCE @300
~~~

Không có nghĩa tất cả replica sẽ **tức thì** có bản mới ngay khi một client nhận ACK. Consistency level, mức tải, lỗi mạng, read reconciliation và repair vẫn ảnh hưởng mức mới của từng lần đọc.

### 3.3. Timestamp bằng nhau không phải tín hiệu “không có xung đột”

Hai writer có thể ghi **cùng timestamp** cho cùng cell nhưng giá trị khác:

~~~text
status = ACTIVE       @ timestamp 500
status = MAINTENANCE  @ timestamp 500
~~~

Cassandra có quy tắc hòa giải **xác định** khi timestamp bằng nhau, có xét loại mutation (ví dụ tombstone) và giá trị theo quy tắc nội bộ. Nhưng **không nên dựa vào tie-break đó để quyết định business winner**. Thứ tự thắng khi bằng timestamp không diễn đạt “người được cấp quyền sau” hay “operation được duyệt trước”.

Cách giảm rủi ro:

1. Tránh cố tình cấp cùng write timestamp cho những bản ghi cạnh tranh.
2. Không tự sinh timestamp từ `System.currentTimeMillis()` rồi nhân 1.000 ở hàng chục JVM mà không đánh giá collision và clock skew.
3. Với invariant quan trọng, sử dụng version/conditional update hoặc nguồn có cơ chế điều phối phù hợp.
4. Nếu cần biết ai thắng, ghi operation ID và trạng thái nghiệp vụ tường minh.

### 3.4. Một row không phải transaction snapshot của các writer

Ví dụ:

~~~text
Writer A:
  status=PAID     @ T=200
  invoice=INV-1   @ T=200

Writer B:
  status=CANCELLED @ T=300
  invoice=INV-2    @ T=100
~~~

Hòa giải theo cell có thể tạo:

~~~text
status=CANCELLED (T=300)
invoice=INV-1   (T=200)
~~~

Kết quả **không trùng hoàn toàn với payload của A hoặc B**. Điều này không phải hỏng storage: nó là hệ quả của timestamp ở mức cell. Nếu hai trường phải thay cùng nhau theo invariant, cần thiết kế transaction/CAS, hoặc biểu diễn chung thành một giá trị bất biến có cách ghi phù hợp, đồng thời cân nhắc chi phí.

## 4. Thực hành CQL: quan sát `WRITETIME()`

### 4.1. Chuẩn bị môi trường test

Các ví dụ trong phần này giả định bảng `device_state_by_id` từ mục 1 đã tồn tại trong **keyspace test**. Không chạy `TRUNCATE`, thay cấu hình replica hoặc xóa dữ liệu trên production.

Để kết quả minh họa dễ dự đoán, dùng **timestamp tường minh và tăng dần** cho những statement của cùng row trong bài:

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, firmware, version
)
VALUES (
    'factory-a', 'lab-pump-07', 'ACTIVE', '2.4.0', 1
)
USING TIMESTAMP 1000000;
~~~

Trong test cô lập, không để một writer khác ghi cùng row với timestamp lớn hơn. Nếu hàng đã tồn tại và có timestamp lớn hơn từ một lượt thử trước, các lệnh với timestamp nhỏ trong demo có thể **không thắng**. Mỗi lượt test nên dùng ID mới hoặc dọn dữ liệu an toàn theo namespace riêng rồi khởi tạo nhất quán.

### 4.2. Ghi một cột với timestamp mới

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 2000000
SET status = 'MAINTENANCE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Kiểm tra:

~~~sql
SELECT
    status,
    firmware,
    WRITETIME(status) AS status_write_us,
    WRITETIME(firmware) AS firmware_write_us
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Kỳ vọng:

| Cột | Giá trị | `WRITETIME` |
| --- | --- | --- |
| `status` | `MAINTENANCE` | `2000000` |
| `firmware` | `2.4.0` | `1000000` |

`WRITETIME` hữu ích để **quan sát timestamp lưu trữ thực tế** của cell scalar được hỗ trợ. Nó không phải một bảng lịch sử mọi mutation: các giá trị cũ đã bị che bởi mutation mới không tự hiển thị dưới dạng audit log.

### 4.3. Ghi đến sau nhưng timestamp cũ hơn

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 1500000
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Kỳ vọng khi đọc lại:

~~~text
status          = MAINTENANCE
status_write_us = 2000000
~~~

Statement `UPDATE` có thể trả thành công ở mức write acknowledgement, nhưng **không đồng nghĩa giá trị ACTIVE sẽ là giá trị hiển thị cuối**. Mutation timestamp cũ hơn không thắng cell đang có timestamp cao hơn.

### 4.4. Ghi cột khác với timestamp riêng

~~~sql
UPDATE device_state_by_id
USING TIMESTAMP 2500000
SET firmware = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'lab-pump-07';
~~~

Lúc này:

~~~text
status             = MAINTENANCE @ 2000000
firmware           = 2.4.1        @ 2500000
~~~

Thứ tự các thao tác được mô tả ở đây chỉ để học; trong distributed deployment, một lần đọc ở consistency level yếu và một replica chậm có thể thấy trạng thái cũ trong một khoảng thời gian. Muốn xác minh hội tụ, dùng read consistency/repair theo topology thực, không suy từ một read duy nhất.

## 5. `UPDATE` trong Cassandra là cập nhật theo cột và có tính upsert

### 5.1. Chỉ các cột được SET mới có mutation

~~~sql
UPDATE device_state_by_id
SET firmware = '2.4.2'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Statement này cập nhật cột `firmware`; nó **không thay `status` thành null**, không ghi lại `last_seen_at`, và không thay trực tiếp giá trị của các cột khác nếu chúng không thuộc mutation.

Điểm khác so với mô hình read–modify–write dễ gặp ở một số ORM:

~~~text
Mongo/ORM-style anti-pattern:
  read toàn object
  sửa một field trong Java
  replace toàn object từ snapshot cũ

Cassandra partial update:
  UPDATE ... SET firmware = ? WHERE partition_key = ?
  chỉ cập nhật cell đích
~~~

Nhưng **hai writer cùng ghi một cột vẫn cạnh tranh** và LWW chưa chắc đáp ứng yêu cầu nghiệp vụ.

### 5.2. `UPDATE` không yêu cầu row tồn tại sẵn

Trong Cassandra, ordinary `UPDATE` thường có hành vi **upsert**: nếu row/partition phù hợp chưa có, một mutation có thể tạo row mới với những cột được ghi.

~~~sql
UPDATE device_state_by_id
SET status = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-new';
~~~

Sau đó query theo khóa có thể thấy:

~~~text
device_id = pump-new
status    = ACTIVE
firmware  = null / chưa có dữ liệu
version   = null / chưa có dữ liệu
~~~

Do đó, `UPDATE` thành công **không chứng minh một thiết bị đã tồn tại trước khi ghi**. Nếu nghiệp vụ chỉ được cập nhật thực thể có sẵn, phải dùng cơ chế conditional (`IF EXISTS`, `IF version = ?`) hoặc một đường kiểm soát khác với semantics phù hợp.

### 5.3. `INSERT` cũng là ghi/upsert theo khóa

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status
)
VALUES ('factory-a', 'pump-07', 'MAINTENANCE');
~~~

Một `INSERT` thường **không bắt buộc key chưa tồn tại**: nó có thể ghi mới các cell được chỉ định. Nếu muốn “chỉ tạo khi chưa tồn tại”, cân nhắc:

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, version
)
VALUES ('factory-a', 'pump-08', 'ACTIVE', 1)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` sử dụng cơ chế conditional/LWT có chi phí hơn ordinary write. Nó không thể được thay bằng `SELECT` trước rồi `INSERT` sau khi có nhiều writer cạnh tranh.

### 5.4. Không thể sửa primary key như một field thường

Với:

~~~sql
PRIMARY KEY ((tenant_id, device_id))
~~~

`tenant_id` và `device_id` xác định partition identity. Không thể chạy `UPDATE ... SET device_id = 'new-id'` như với thuộc tính bình thường. Đổi khóa cần một quy trình tạo row với khóa mới, chuyển dữ liệu và xóa khóa cũ, **không có bảo đảm transaction đa partition tự động**.

Mọi mutation cần đi kèm đúng partition key/clustering key của bảng; Cassandra không tối ưu cho kiểu UPDATE không giới hạn tập row theo điều kiện tìm kiếm như trong một số RDBMS.

### 5.5. Hai cập nhật một cột có thể ghi đè ý định

Ví dụ tồn kho:

~~~text
quantity = 10

Client A đọc 10, tính 9.
Client B đọc 10, tính 9.
A UPDATE quantity=9.
B UPDATE quantity=9.

Kết quả 9, trong khi đã xử lý hai đơn.
~~~

Đó là **lost update ở mức nghiệp vụ**. Timestamp LWW chỉ chọn một mutation, không biến read–modify–write thành phép trừ có kiểm soát.

Các hướng giải quyết:

- Dùng LWT/CAS cho một giá trị và version khi tần suất tranh chấp chấp nhận được.
- Dùng mô hình **event/ledger có idempotency** để tổng hợp thay đổi nếu cần audit.
- Dùng bảng **counter** riêng khi semantics chỉ cần cộng/trừ và chấp nhận giới hạn của counter.
- Chuyển invariant quan trọng sang hệ phù hợp với transaction/serializable update nếu Cassandra không đáp ứng được tải/chức năng.

Không trộn ordinary `UPDATE quantity = newValue` với counter update và mong chúng có cùng semantics.

## 6. Null, tombstone và xóa theo timestamp

### 6.1. `SET column = null` là thao tác xóa, không phải “bỏ qua field”

~~~sql
UPDATE device_state_by_id
SET firmware = null
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Trong mô hình Cassandra, gán cột non-key thành `null` thường có ý nghĩa **xóa giá trị/tạo tombstone** cho cột đó, không phải “không chạm vào firmware”.

Đây là lỗi nguy hiểm khi Java nhận một DTO partial:

~~~json
{
  "status": "MAINTENANCE",
  "firmware": null
}
~~~

`firmware: null` có thể mang nhiều nghĩa ở tầng HTTP:

1. Người dùng **muốn xóa firmware**.
2. Người dùng **không gửi field firmware** trong PATCH, nhưng serializer gán `null`.
3. Mapper chưa tải field firmware từ database.

Ứng dụng phải phân biệt **absent** và **explicit null** trước khi bind CQL. Nếu bind `null` mà tưởng là “không cập nhật”, dữ liệu có thể bị xóa không chủ ý.

### 6.2. Driver: `unset` khác `setToNull`

Với Apache Cassandra Java Driver 4 và prepared statement phù hợp:

~~~java
// Minh họa ý nghĩa, với statement có cả status và firmware.
var update = session.prepare("""
    UPDATE device_state_by_id
    SET status = ?, firmware = ?
    WHERE tenant_id = ? AND device_id = ?
    """);

var statement = update.bind()
        .setString(0, "MAINTENANCE")
        .unset(1)                    // Không mutation firmware.
        .setString(2, "factory-a")
        .setString(3, "pump-07");

session.execute(statement);
~~~

Nếu thay `.unset(1)` bằng `.setToNull(1)`, column `firmware` được **xóa** theo CQL. Khả năng `UNSET` phụ thuộc native protocol/driver; cần test trên phiên bản và cấu hình thực.

Với API PATCH, thiết kế kiểu dữ liệu đầu vào phân biệt **field vắng mặt**, **field explicit null** và **field có giá trị**. Không suy từ `String firmware == null` rằng người dùng yêu cầu xóa hoặc giữ nguyên.

### 6.3. `DELETE` tạo tombstone

~~~sql
DELETE firmware
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Tombstone lưu dấu vết rằng giá trị trước đó đã bị xóa, để khi replica chậm quay lại nó không tự đưa giá trị cũ ra làm live data.

Một row delete:

~~~sql
DELETE FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

có phạm vi khác xóa riêng `firmware`; nó làm mất các cell thuộc row theo semantics tombstone, trong khi những mutation có timestamp thích hợp về sau vẫn cần được reconciliation đúng. Hard delete ở CQL **không đồng nghĩa mọi SSTable, replica và backup lập tức xóa vật lý các bytes cũ**.

### 6.4. Tombstone cạnh tranh với lần ghi cũ

~~~text
status=ACTIVE @ T=100
DELETE status @ T=200
status=ACTIVE @ T=150 đến replica sau khi delete
~~~

Với điều kiện timestamp đúng, tombstone @200 **che giá trị cũ @150**. Việc mutation @150 đến mạng sau không khiến trạng thái xóa bị đảo ngược.

Nhưng nếu một writer với **đồng hồ lệch về tương lai** ghi lại `status=ACTIVE @ T=300`, nó có thể thắng tombstone @200 dù xét theo nghiệp vụ lệnh đó đáng lẽ đã cũ. Đây là lý do chính sách clock/timestamp gắn chặt với yêu cầu xóa và bảo mật.

### 6.5. Timestamp bằng nhau và tombstone

Khi tombstone và live value có timestamp bằng nhau, Cassandra có các quy tắc ưu tiên để hòa giải nhất quán; không nên cố tình đưa cùng timestamp cho delete và recreate để “xem cái nào thắng”. Nếu nghiệp vụ cho phép xóa rồi tạo lại cùng ID, cần xác định **generation/epoch** hoặc version tăng đơn điệu và retention tombstone phù hợp.

Đừng dùng `DELETE` như một cách bảo đảm không còn dữ liệu ở mọi backup. Các bản sao lưu và bản đọc ngoại cluster (Redis, Neo4j, search) có lifecycle riêng.

### 6.6. Tombstone retention, compaction và repair

Tombstone thường chỉ đủ điều kiện bị dọn vật lý sau các điều kiện retention/compaction. `gc_grace_seconds` là một tham số quan trọng của thiết kế này trong các bản Cassandra truyền thống.

- Đến ngưỡng grace **không có nghĩa tombstone bị xóa đúng thời điểm**.
- Hệ cần chiến lược repair thích hợp để replica chậm nhận deletion trước khi dấu vết bị dọn.
- Một replica offline rất lâu có thể chứa live data cũ.
- Dọn tombstone quá sớm so với chu kỳ repair/restore có nguy cơ **zombie data** trong những điều kiện nhất định.
- Những phiên bản Cassandra/cấu hình compaction khác nhau có cơ chế tối ưu và ngoại lệ; không đặt grace bằng 0 chỉ vì muốn giảm tombstone mà chưa đánh giá topology và workload.

Lưu giữ tombstone quá lâu cũng gây chi phí: đọc nhiều tombstone, compaction, disk và cảnh báo. Phải cân bằng **an toàn xóa** với **hiệu năng**, không chỉ chọn giá trị nhỏ nhất.

## 7. TTL: mỗi cột có thể có vòng đời khác nhau

### 7.1. `USING TTL` khi cập nhật

~~~sql
UPDATE device_state_by_id
USING TTL 3600
SET last_seen_at = '2026-11-29T08:30:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

TTL `3600` tương ứng **3.600 giây** tính theo semantics của Cassandra tại thời điểm ghi. Khi quá hạn, giá trị có thể không còn được coi là live và tạo tombstone để xử lý dọn về sau.

Một `UPDATE` chỉ ghi `last_seen_at` với TTL **không mặc nhiên gắn TTL cho toàn bộ cột `status`, `firmware` và `version`** đã tồn tại từ trước.

### 7.2. Đọc `TTL` và `WRITETIME`

~~~sql
SELECT
    last_seen_at,
    TTL(last_seen_at) AS seconds_remaining,
    WRITETIME(last_seen_at) AS last_seen_write_us,
    status,
    WRITETIME(status) AS status_write_us
FROM device_state_by_id
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Kết quả có thể như:

~~~text
last_seen_at        = 2026-11-29T08:30:00Z
seconds_remaining   = 3100
last_seen_write_us  = 1795941000000000
status              = ACTIVE
status_write_us     = 1795939200000000
~~~

`TTL(column)` trả thời gian còn lại theo giây với column phù hợp; không phải thời điểm expiry tuyệt đối. Nó có thể trả `null` khi không có TTL hoặc cell không tồn tại theo ngữ nghĩa query.

`WRITETIME(column)` không phải hàm trả thời điểm hết hạn. Trong schema có collection, frozen value, counter hoặc primary-key component, khả năng dùng `TTL`/`WRITETIME` có **giới hạn theo loại cột và phiên bản**; ví dụ bài dùng cột scalar bình thường.

### 7.3. Cập nhật lại một cột có thể thay TTL của cột đó

~~~text
status: ghi lúc A, không TTL
last_seen_at: ghi lúc B, TTL 1 giờ

Lần sau cập nhật last_seen_at với TTL 2 giờ
=> giá trị mới của last_seen_at mang TTL mới.
~~~

Không dùng một `UPDATE` có `USING TTL` cho cả `status` và `last_seen_at` nếu chỉ muốn heartbeat hết hạn, còn trạng thái hoạt động phải giữ lâu.

### 7.4. Timestamp được chỉ định và TTL không cùng mục đích

`USING TIMESTAMP` quản lý **thứ tự thắng khi mutation cạnh tranh**. `USING TTL` quản lý **thời gian sống của giá trị được ghi**. Có thể gặp cả hai tùy CQL:

~~~sql
UPDATE device_state_by_id
USING TTL 600 AND TIMESTAMP 1795941000000000
SET last_seen_at = '2026-11-29T08:30:00Z'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Nhưng không nên tự gán một timestamp sự kiện ở xa trong quá khứ/tương lai rồi mong TTL “hết hạn chính xác theo event time” nếu không hiểu cách Cassandra tính expiration, localDeletionTime và replication. Với event replay/backfill, cần thiết kế **riêng chiến lược timestamp và retention**.

### 7.5. Hết TTL không đồng nghĩa dữ liệu bị xóa khỏi mọi nơi ngay

- Replica có thể đang ở tiến độ khác nhau.
- SSTable có thể vẫn chứa cell/tombstone vật lý.
- Backup có thể còn bytes theo chính sách retention.
- Một column khác còn live sẽ giữ row có thể đọc được.

**Vòng đời dữ liệu** và **khả năng nhìn thấy giá trị tại lần đọc** cần được xem theo consistency level và retention, không chỉ TTL đặt trên một cột.

## 8. Đồng hồ lệch, timestamp ở tương lai và chính sách cấp timestamp

### 8.1. Clock skew có thể phá thứ tự nghiệp vụ

~~~text
Node/Client A clock chuẩn:       T=1.000.000
Node/Client B nhanh hơn 1 giờ:   T=4.600.000

B ghi status=ACTIVE @ 4.600.000
A sau đó ghi status=DISABLED @ 1.000.100
~~~

Nếu cùng cell và không có cơ chế đặc biệt, `ACTIVE` với timestamp tương lai có thể **che bản cập nhật DISABLED** trong một khoảng dài, dù `DISABLED` đến sau về thứ tự nghiệp vụ.

Rủi ro tăng khi:

- Nhiều JVM tự tạo timestamp bằng đồng hồ riêng không được đồng bộ.
- Hệ dùng timestamp nguồn từ thiết bị edge không đáng tin cậy.
- Backfill lịch sử ghi `USING TIMESTAMP` mà không có quy tắc rõ.
- App và driver có timestamp generator khác nhau.
- Failover sang node có clock lệch.

### 8.2. Không dùng timestamp thiết bị trực tiếp làm write timestamp khi chưa đánh giá

Ví dụ thiết bị gửi heartbeat:

~~~json
{
  "deviceId": "pump-07",
  "observedAt": "2026-11-29T08:30:00Z",
  "temperature": 41.2
}
~~~

`observedAt` có thể là **event time** từ thiết bị. Nó không nhất thiết đáng tin, có thể đến trễ, bị gửi lại, hoặc clock thiết bị không đồng bộ. Nếu ứng dụng gán nó làm Cassandra write timestamp cho `status`:

- Event đến trễ với timestamp nhỏ có thể không cập nhật được dữ liệu hiện tại — có thể là điều mong muốn hoặc không.
- Event có timestamp sai **trong tương lai** có thể ngăn các cập nhật hợp lệ sau.
- Hai event cùng thời gian đến độ chính xác mili giây có thể tạo tie trên cell.

Hãy định nghĩa source-of-order rõ: server ingest sequence, domain version, event ID, observedAt hay một write timestamp được kiểm soát. Mỗi cái giải quyết một câu hỏi khác nhau.

### 8.3. Một chính sách timestamp nên có những ràng buộc nào?

| Ràng buộc | Lý do |
| --- | --- |
| Không tin timestamp do user gửi tự do | Tránh mutation tương lai chiếm ưu thế |
| Đồng bộ clock NTP/monitor drift | Giảm lệch timestamp giữa producer |
| Một quy tắc rõ cho client-generated timestamps | Tránh pha trộn nhiều nguồn không tương thích |
| Có giới hạn tối đa cho timestamp lệch tương lai/quá khứ | Phát hiện dữ liệu bất thường |
| Có operation ID và version nghiệp vụ nếu cần thứ tự causal | Timestamp một mình không nói ai thắng nghiệp vụ |
| Phân biệt event time và write time | Không gộp thời gian thiết bị với reconciliation |
| Kiểm thử reordering/replay | Đảm bảo backfill không ghi đè dữ liệu hiện tại |
| Ghi metric cho quá nhiều stale writes hoặc timestamp skew | Biết lỗi trước khi dữ liệu bị kẹt |

Với ứng dụng phải lưu lịch sử **mọi sự kiện**, đừng dùng một cell `latest_temperature` làm nguồn duy nhất. Dùng bảng event với khóa phù hợp, idempotency và retention; một cell LWW là **trạng thái tổng hợp**, không phải audit log.

### 8.4. Timestamp generator chỉ hỗ trợ một phần bài toán

Driver có thể có cơ chế giảm collision trong phạm vi process bằng timestamp monotonic. Nhưng:

~~~text
JVM A: t1, t2, t3
JVM B: t1, t2, t3
~~~

Không có bảo đảm tổng thể rằng `t3` của A lớn hơn `t1` của B theo thứ tự nghiệp vụ. Nếu cần chuỗi command “đơn hàng version 7 -> 8 -> 9” thì phiên bản nghiệp vụ/CAS nên bảo vệ thứ tự ấy thay vì gán trách nhiệm cho wall-clock.

## 9. Consistency level, reconciliation và trường hợp kết quả đọc chưa mới

### 9.1. Không phải mọi ACK đều có nghĩa mọi replica đã nhận mutation

Giả sử replication factor là 3:

~~~text
Replica A: status=MAINTENANCE @ T=200
Replica B: status=MAINTENANCE @ T=200
Replica C: status=ACTIVE      @ T=100
~~~

Một write được ACK theo quorum có thể xảy ra khi một replica còn cũ. Đọc ở consistency level yếu, định tuyến vào replica cũ, có thể thấy `ACTIVE`. Sau khi replica bắt kịp/được repair, các bản sao dần hội tụ theo quy tắc reconciliation.

| Cơ chế | Giải quyết | Không tự giải quyết |
| --- | --- | --- |
| Write consistency `ONE`/`LOCAL_QUORUM` | Phạm vi replica cần ACK khi ghi | Mọi replica có giá trị mới ngay |
| Read consistency `ONE`/`LOCAL_QUORUM` | Phạm vi replica cần phản hồi khi đọc | Domain invariant/serializable counter |
| Timestamp LWW | Phân giải mutation xung đột | Đúng thứ tự nghiệp vụ |
| Read reconciliation/repair | Giúp replica hội tụ | Transaction xuyên hệ lưu trữ |
| LWT/conditional update | Điều phối điều kiện trên một partition phù hợp | Transaction ACID đa hệ/đa partition tùy ý |
| Java idempotency/outbox | Tránh áp lặp operation và đồng bộ read model | Tự sửa clock skew nếu không thiết kế |

### 9.2. `R + W > RF` có giới hạn áp dụng

Với quorum-style replication, trực giác:

\[
R + W > RF
\]

giúp thấy tập replica đọc/ghi có giao nhau **nếu cùng phạm vi tính toán**. Nhưng giao nhau **không tự bảo đảm linearizability** cho mọi read/write cạnh tranh.

Phải xét:

- Cùng partition và cùng datacenter/topology hay không.
- Timestamp có clock skew hoặc explicit timestamp không.
- Có nhiều writer đồng thời không.
- Mutation delete/tombstone đã được lan truyền đủ chưa.
- Loại consistency và phiên bản Cassandra.

Đừng dùng công thức trên làm bằng chứng một ordinary `UPDATE` số lượng sẽ không lost update. Nó chủ yếu liên quan phạm vi replica; **conditional logic vẫn là vấn đề riêng**.

### 9.3. Hệ ngoài Cassandra không nằm trong cùng consistency level

Nếu status được ghi vào Cassandra, sau đó worker đồng bộ sang Redis cache hoặc Neo4j graph, `LOCAL_QUORUM` ở Cassandra **không bảo đảm** hai read model kia đã thấy bản cập nhật.

Nếu ứng dụng lấy dữ liệu từ nhiều kho:

~~~text
Cassandra state version=8
Redis cache          version=7
Neo4j projection     version=7
~~~

hãy sử dụng **version/watermark, invalidation, outbox/CDC và reconciliation** theo nghiệp vụ. Không chuyển một cache miss hoặc stale projection thành “bản ghi không tồn tại ở Cassandra”.

## 10. Khi LWW không đủ: Lightweight Transaction và CAS

### 10.1. Ví dụ version conflict

Trạng thái nguồn:

~~~text
status  = ACTIVE
version = 7
~~~

Hai Java client đều muốn cập nhật từ version 7. Nếu ordinary `UPDATE`:

~~~sql
UPDATE device_state_by_id
SET status = 'MAINTENANCE', version = 8
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

thì hai client đều có thể ghi; timestamp chọn giá trị thắng, nhưng **không có kiểm tra atomically rằng version lúc ghi vẫn là 7**.

### 10.2. `IF version = ?` tạo điều kiện CAS

~~~sql
UPDATE device_state_by_id
SET status = 'MAINTENANCE', version = 8
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
IF version = 7;
~~~

Đây là **lightweight transaction (LWT)**; Cassandra dùng cơ chế đồng thuận cho conditional statement trong phạm vi phù hợp. Với hai update cạnh tranh dựa trên cùng version 7:

~~~text
A: IF version=7 -> applied=true  -> version=8
B: IF version=7 -> applied=false -> version vẫn=8
~~~

Thứ tự ai thắng phụ thuộc quá trình xử lý; application không được giả định request gửi sớm nhất luôn thắng. `IF` là cách để **điều kiện nghiệp vụ được kiểm tra cùng mutation**, thay vì `SELECT` rồi `UPDATE`.

### 10.3. Không phối hợp `USING TIMESTAMP` tường minh với LWT một cách tùy tiện

Trong các CQL conditional write thông thường, Cassandra **không cho phép chỉ định custom write timestamp theo cách như ordinary UPDATE**. Không thiết kế statement `UPDATE ... USING TIMESTAMP ? ... IF ...` rồi mong nó hoạt động trên mọi Cassandra version. LWT dùng cơ chế thứ tự/đồng thuận riêng để xử lý điều kiện.

Nếu use case đòi **thứ tự nghiệp vụ nghiêm ngặt**, hãy chọn LWT và version theo hợp đồng, không cố “gắn timestamp thật lớn” để thắng LWW.

### 10.4. Kết quả `[applied] = false` không phải timeout

~~~sql
INSERT INTO device_state_by_id (
    tenant_id, device_id, status, version
)
VALUES ('factory-a', 'pump-08', 'ACTIVE', 1)
IF NOT EXISTS;
~~~

LWT thường trả một hàng có marker `[applied]`:

| Kết quả | Ý nghĩa |
| --- | --- |
| `[applied]=true` | Điều kiện thành công, mutation được áp dụng theo semantics LWT |
| `[applied]=false` | Điều kiện không đạt; có thể cần xem phiên bản hiện tại |
| Driver timeout/unavailable | **Không có bằng chứng kết luận** điều kiện đã thắng hay không; phải phân loại và đối soát |

Nếu timeout sau khi request đã gửi, kết quả có thể đã được commit nhưng phản hồi bị mất. Retry mù quáng một lệnh non-idempotent hoặc tạo ID mới có thể gây tác động kép. LWT có condition/version giúp hạn chế nhưng không thay thế **operation ID/idempotency** để xác định request nào đã thành công.

### 10.5. LWT có chi phí và phạm vi

LWT yêu cầu nhiều lượt trao đổi và điều phối hơn ordinary write, nên có thể tăng latency và giảm throughput dưới tranh chấp cao. Nó phù hợp cho:

- Khóa nghiệp vụ cần tạo một lần.
- Chuyển trạng thái có version trong một partition.
- Kiểm tra `IF EXISTS`, `IF NOT EXISTS` đúng một key.
- Một số bất biến có thể biểu diễn và bảo vệ trong phạm vi partition.

Không dùng LWT cho mọi heartbeat/telemetry tốc độ cao nếu chỉ cần cập nhật một cell LWW theo chính sách phù hợp. Cũng không xem LWT là giải pháp transaction ACID xuyên nhiều partition, Redis và Neo4j.

## 11. Collections, counters và các trường hợp không giống scalar cell

### 11.1. Bộ sưu tập `list`, `set`, `map`

Trong Cassandra, cập nhật **non-frozen collection** có semantics mutation theo phần tử/entry; các thao tác append, remove hoặc gán toàn collection không nhất thiết giống một scalar cell đơn giản. **Frozen collection** được xử lý như một giá trị đơn trong nhiều ngữ cảnh.

Ví dụ map:

~~~sql
CREATE TABLE device_attributes_by_id (
    tenant_id text,
    device_id text,
    attributes map<text, text>,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Thay một entry:

~~~sql
UPDATE device_attributes_by_id
SET attributes['firmware'] = '2.4.1'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Không suy rằng `WRITETIME(attributes)` có cùng semantics với `WRITETIME(status)` của scalar ở tất cả phiên bản Cassandra. Với non-frozen collections, thông tin timestamp có thể ở mức element và một số hàm không áp dụng như scalar.

### 11.2. Tránh list append khi cần idempotency mạnh

~~~sql
UPDATE device_attributes_by_id
SET attributes['status'] = 'ACTIVE'
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Map entry theo key khác với list append theo vị trí. Với Cassandra list, nhiều thao tác append/prepend có chi phí và semantics riêng, không nên dùng như một event log exactly-once khi các lần retry có thể tạo thêm phần tử trùng. Nếu cần lịch sử sự kiện, thiết kế bảng event theo event ID/partition và idempotency phù hợp thường minh bạch hơn.

### 11.3. Counter không phải ordinary `bigint` increment

Một cột `bigint` bình thường:

~~~sql
UPDATE device_state_by_id
SET reading_count = 124
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

không bảo vệ phép cộng của hai writer từ 123 lên 124. Cassandra có **counter column** riêng:

~~~sql
CREATE TABLE device_reading_counters (
    tenant_id text,
    device_id text,
    count counter,
    PRIMARY KEY ((tenant_id, device_id))
);

UPDATE device_reading_counters
SET count = count + 1
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07';
~~~

Counters có những hạn chế riêng (schema, mutation, idempotency, transaction, TTL/timestamp) và không thể được coi như scalar LWW thông thường. **Không dùng custom `USING TIMESTAMP` cho counter update** như với `status`. Retry counter increment khi client timeout có thể cộng **hai lần** nếu kết quả lần trước chưa rõ.

Muốn “mỗi heartbeat được tính đúng một lần”, cần event ID, dedup hoặc mô hình đo/aggregation khác; riêng counter increment không cung cấp exactly-once business effect.

### 11.4. BATCH không thay `IF` và cũng không phải transaction toàn hệ

~~~sql
BEGIN BATCH
  UPDATE device_state_by_id
  SET status = 'ACTIVE'
  WHERE tenant_id = 'factory-a' AND device_id = 'pump-07';

  UPDATE device_state_by_id
  SET firmware = '2.4.2'
  WHERE tenant_id = 'factory-a' AND device_id = 'pump-08';
APPLY BATCH;
~~~

Cassandra batch có semantics **gom mutation và hỗ trợ atomicity theo cách riêng của batch**, nhưng **không tạo isolation/serializable business transaction tùy ý giữa các partition** và không tự chọn winner khi nhiều writer cạnh tranh. Logged batch còn có chi phí batchlog; không nên dùng nó chỉ để “tăng tốc” hàng nghìn mutation khác partition.

Với nhiều update độc lập, prepared statements và bounded asynchronous execution thường phù hợp hơn một batch khổng lồ. Khi invariant yêu cầu một transaction thực sự ở nhiều bản ghi, phải xem mô hình dữ liệu/hệ lưu trữ có đáp ứng được không.

## 12. Java Driver 4: cập nhật từng cột đúng cách

### 12.1. Port theo nghiệp vụ

Một adapter Java nên có API diễn đạt ý định:

~~~java
import java.time.Instant;

record DeviceId(String tenantId, String deviceId) {}

record DeviceState(
        String status,
        String firmware,
        Instant lastSeenAt,
        long version) {}

interface DeviceStatePort {
    void updateFirmware(DeviceId id, String firmware);

    ConditionalResult changeStatus(
            DeviceId id,
            long expectedVersion,
            String nextStatus);
}

sealed interface ConditionalResult
        permits Changed, VersionConflict, Missing, UnknownOutcome {}

record Changed(long newVersion) implements ConditionalResult {}
record VersionConflict() implements ConditionalResult {}
record Missing() implements ConditionalResult {}
record UnknownOutcome(String operationId) implements ConditionalResult {}
~~~

`Missing` và `VersionConflict` có thể cần thêm một read hợp lệ theo tenant/consistency để phân biệt. Chỉ riêng LWT trả false khi `version` không khớp **không đủ** nói liệu row chưa tồn tại, đã bị xóa hay đã được update bởi operation khác.

### 12.2. Ordinary column update dùng prepared statement

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Objects;

final class CassandraDeviceWriter {
    private final CqlSession session;
    private final PreparedStatement updateFirmware;

    CassandraDeviceWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        updateFirmware = session.prepare("""
            UPDATE device_state_by_id
            SET firmware = ?
            WHERE tenant_id = ? AND device_id = ?
            """);
    }

    void updateFirmware(DeviceId id, String firmware) {
        if (id == null || firmware == null || firmware.isBlank()) {
            throw new IllegalArgumentException("Invalid device update");
        }

        BoundStatement statement = updateFirmware.bind(
                firmware, id.tenantId(), id.deviceId())
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM);

        session.execute(statement);
    }
}
~~~

Giả định table nằm trong keyspace mặc định của `CqlSession`, hoặc dùng tên `keyspace.device_state_by_id` phù hợp. RF/topology phải hỗ trợ `LOCAL_QUORUM` trong datacenter đang dùng.

**Giới hạn:** đây là ordinary update; nó có thể upsert row. Nếu nghiệp vụ chỉ muốn sửa thiết bị đang tồn tại, cần điều kiện/invariant phù hợp. `session.execute` thành công chứng minh statement đạt điều kiện ACK đã chọn, **không chứng minh mọi replica đều đã apply** hoặc firmware sẽ thắng một mutation có timestamp cao hơn.

### 12.3. Chỉ định query timestamp từ Java

Nếu hệ có **chính sách timestamp tường minh và được kiểm soát**, có thể đặt query timestamp cho statement trong các cấu hình driver hỗ trợ:

~~~java
long writeTimestampMicros = 1_795_941_000_000_000L;

BoundStatement statement = updateFirmware.bind(
        "2.4.2", "factory-a", "pump-07")
        .setQueryTimestamp(writeTimestampMicros)
        .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(statement);
~~~

`setQueryTimestamp` của Driver 4 dùng **microseconds** cho timestamp của statement, không phải epoch milliseconds. Giá trị ví dụ là hằng số để minh họa API, **không được dùng nguyên cho production**.

Nếu bạn dùng timestamp generator của driver, đừng trộn với `USING TIMESTAMP` thủ công mà không có chiến lược. Ngoài ra, hãy kiểm tra tính tương thích với prepared statement đã có `USING TIMESTAMP`: không gửi hai nguồn timestamp mâu thuẫn cho cùng operation.

### 12.4. Đọc `WRITETIME` và `TTL` bằng Java

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.OptionalLong;

final class DeviceWriteTimeReader {
    private final CqlSession session;
    private final PreparedStatement read;

    DeviceWriteTimeReader(CqlSession session) {
        this.session = session;
        this.read = session.prepare("""
            SELECT status,
                   WRITETIME(status) AS status_write_us,
                   TTL(last_seen_at) AS last_seen_ttl_seconds
            FROM device_state_by_id
            WHERE tenant_id = ? AND device_id = ?
            """);
    }

    OptionalLong statusWriteTimeMicros(DeviceId id) {
        Row row = session.execute(
                read.bind(id.tenantId(), id.deviceId())
                    .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM))
                .one();

        if (row == null || row.isNull("status_write_us")) {
            return OptionalLong.empty();
        }
        return OptionalLong.of(
                row.getLong("status_write_us"));
    }
}
~~~

`OptionalLong.empty()` ở đây nghĩa **không có write time đọc được cho cell** tại lần query, không tự chứng minh thiết bị chưa từng tồn tại. Trong adapter thực tế, `Row` cần được map sang domain type và phân biệt lỗi driver với row/cell vắng mặt.

### 12.5. LWT theo version với `wasApplied()`

~~~java
import com.datastax.oss.driver.api.core.cql.ResultSet;

final class CassandraDeviceCas {
    private final CqlSession session;
    private final PreparedStatement statement;

    CassandraDeviceCas(CqlSession session) {
        this.session = session;
        this.statement = session.prepare("""
            UPDATE device_state_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND device_id = ?
            IF version = ?
            """);
    }

    boolean changeIfVersion(
            DeviceId id, long expectedVersion,
            String nextStatus) {

        BoundStatement bound = statement.bind(
                nextStatus, expectedVersion + 1,
                id.tenantId(), id.deviceId(), expectedVersion)
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(bound);
        return result.wasApplied();
    }
}
~~~

Trong ví dụ, `LOCAL_SERIAL` và `LOCAL_QUORUM` là lựa chọn cần kiểm tra theo **replication topology, datacenter và yêu cầu nghiệp vụ**. Không tự mặc định mọi keyspace có RF đủ lớn hoặc mọi deployment hỗ trợ cấu hình như nhau.

Method trả boolean để tập trung vào API driver. Một implementation production nên trả `Changed`, `VersionConflict`, `UnknownOutcome`/failure có cấu trúc; **timeout sau lệnh LWT có thể đã áp dụng** không được biến thành `false`.

### 12.6. Phân loại lỗi: timeout không phải CAS false

| Kết quả từ driver/query | Ý nghĩa với use case |
| --- | --- |
| `result.wasApplied() == true` | Điều kiện đã được áp dụng theo semantics LWT |
| `result.wasApplied() == false` | Điều kiện không đạt; cần xem version hiện tại/tenant |
| `ReadTimeoutException` | Chưa có kết quả đọc theo consistency đã chọn |
| `WriteTimeoutException` | Kết quả ghi có thể đã được áp dụng ở một số nơi hoặc commit chưa rõ |
| `UnavailableException` | Không đáp ứng yêu cầu replica/consistency cho operation |
| Driver-level timeout | Deadline phía client hết; không chứng minh request chưa tới Cassandra |
| Invalid query/schema error | Lỗi code/cấu hình; retry y nguyên không có ích |

Các loại exception cụ thể và nơi phát sinh phụ thuộc phiên bản Java Driver/Cassandra; hãy kiểm tra **thời điểm lỗi, idempotency, operation ID** và chính sách driver retry trước khi thêm retry ở application.

### 12.7. Không gắn retry policy quá rộng cho ghi không idempotent

Với set một giá trị xác định:

~~~sql
UPDATE device_state_by_id
SET firmware = '2.4.2'
WHERE tenant_id = 'factory-a' AND device_id = 'pump-07';
~~~

việc retry có thể chấp nhận được **trong một số điều kiện** nếu vẫn cùng giá trị và không phát side effect khác, nhưng timestamp mới có thể thay đổi thứ tự thắng với writer khác. Vì vậy “set lại cùng giá trị” **không mặc nhiên idempotent ở mức toàn hệ**.

Với counter increment hoặc một command gửi email sau database write, retry càng có nguy cơ tác động kép. Dùng operation ID và outbox/dedup khi cần.

## 13. Chính sách xử lý xung đột theo loại dữ liệu

### 13.1. Không có một quy tắc phù hợp cho tất cả cột

| Kiểu dữ liệu/ý định | Chính sách gợi ý | Vì sao |
| --- | --- | --- |
| Heartbeat mới nhất, chấp nhận LWW | Timestamp được kiểm soát, cập nhật cột `last_seen` | Chấp nhận eventual consistency |
| Firmware được quản trị phê duyệt | Version/CAS hoặc authority duy nhất | Tránh telemetry ghi đè quyết định quản trị |
| Trạng thái đơn/tồn kho | LWT hoặc nguồn có transaction/invariant phù hợp | LWW không bảo vệ business transition |
| Counter đo đếm | Counter riêng hoặc event ledger | Retry cộng kép và thiếu idempotency |
| Sự kiện cần audit đầy đủ | Bảng append/event ID, không overwrite một cell | LWW không lưu lịch sử |
| Xóa dữ liệu nhạy cảm | Tombstone/retention/repair + đồng bộ projection | Tránh dữ liệu “sống lại” ở replica/read model |
| Dữ liệu cache/materialized view | Event version/generation, reconciliation | Có thể chậm hơn nguồn |
| Giá trị cần hết hạn | TTL có kiểm soát từng cell | Không xóa những cột cần giữ lâu |

### 13.2. Nếu dùng LWW, hãy xác định điều kiện chấp nhận

LWW phù hợp khi:

1. Mỗi cell là một giá trị có thể cập nhật độc lập.
2. Business chấp nhận winner theo write timestamp.
3. Có chính sách clock/timestamp/producer rõ.
4. Các giá trị cũ không cần giữ như audit log tại bảng hiện tại.
5. Event đến muộn và retry có hành vi đã được định nghĩa.
6. Các đường đọc chấp nhận mức stale theo consistency/lag được công bố.

Nếu một trong các điều kiện trên không đáp ứng, đừng chỉ nâng consistency level rồi mong LWW giải quyết toàn bộ.

### 13.3. Chọn per-cell update hay group update?

Nếu `status` và `firmware` thực sự độc lập, cập nhật theo cột giúp giảm xung đột không cần thiết:

~~~text
Writer A -> status
Writer B -> firmware
~~~

Nếu hai trường phải cùng biểu diễn một quyết định phê duyệt:

~~~text
approvedFirmware
approvedStatus
approvalVersion
~~~

có thể cần thiết kế **một operation có điều kiện trên partition** hoặc một dạng value/group được bảo vệ bởi version chung. Nhớ rằng một ordinary UPDATE nhiều cột **không tạo serializable business invariant trước concurrent writers** chỉ nhờ chúng cùng nằm trong một statement.

### 13.4. Source of truth cho conflict resolution

Một thiết bị có:

~~~text
Cassandra telemetry:  temperature=42.1
MongoDB profile:      allowedStatus=DISABLED
Redis cache:          status=ACTIVE (cũ)
Neo4j graph:          relatedTo=site-2
~~~

Không nên lấy timestamp mới nhất từ mọi kho rồi cho rằng dữ liệu đó có quyền quyết định tất cả nghiệp vụ. **Mỗi invariant cần một nguồn có thẩm quyền**; các projection/cache được sửa bằng event có version và reconciliation.

## 14. Kiểm thử theo timestamp, concurrency và lỗi phân tán

### 14.1. Ma trận kiểm thử tối thiểu

| Kịch bản | Thao tác | Kết quả cần xác minh |
| --- | --- | --- |
| Ghi `status@200`, sau đó `status@150` | Ordinary UPDATE explicit timestamp | Giá trị @200 vẫn hiển thị sau hội tụ |
| Ghi `status@200`, `firmware@250` | Hai column độc lập | Row ghép hai giá trị đúng |
| Ghi cùng cell cùng timestamp khác value | Controlled collision test | Tie-break xác định theo engine, không giả business order |
| UPDATE key chưa tồn tại | Ordinary UPDATE | Row được upsert |
| INSERT trùng khóa mà không `IF` | Ordinary INSERT | Không tự bảo vệ “create once” |
| `setToNull` cho optional field | Prepared update | Tombstone/xóa field |
| `unset` cho optional field | Prepared update | Không mutation field đó |
| DELETE rồi old write với timestamp thấp | Tombstone reconciliation | Old write không phục hồi field |
| Writer dùng timestamp tương lai | Controlled test | Nhận diện stale write bị che |
| TTL một cell hết hạn | TTL + query | Cột hết TTL; cột không TTL còn phù hợp |
| Hai request `IF version=7` | LWT concurrent | Tối đa một applied |
| LWT `[applied]=false` | Conditional update | Conflict xác định, không phải timeout |
| LWT timeout sau gửi | Fault injection | Outcome unknown, đối soát |
| Read `ONE` khi replica lag | Distributed test | Có thể thấy stale data |
| Counter update bị retry | Counter table | Nhận diện nguy cơ cộng kép |
| Tạo/xóa rồi restore replica cũ | Repair/tombstone | Không gây zombie theo chính sách an toàn |
| Event cập nhật cache v11 sau delete v12 | Projection consumer | Tombstone/version ngăn resurrection |

### 14.2. Unit test và integration test có phạm vi khác nhau

Unit test Java có thể kiểm tra:

- Query builder truyền đúng `tenantId`, `deviceId`, status và expected version.
- Mapper phân loại `[applied]=false` thành conflict.
- `UnknownOutcome` không bị chuyển thành not found.
- DTO PATCH phân biệt **field vắng**, **null rõ ràng** và **giá trị**.
- Timestamp microseconds được biến đổi đúng đơn vị.

Nhưng mock **không chứng minh** Cassandra thật hòa giải cell theo timestamp, LWT xử lý cạnh tranh hoặc tombstone/TTL có hiệu lực như production. Phải có integration test với Cassandra phù hợp phiên bản đang chạy.

### 14.3. Test hai client cùng version

Phác thảo **abstract contract test** cần fixture Cassandra thật:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

interface DeviceCasFixture {
    void seed(DeviceId id, String status, long version);
    boolean compareAndSet(
            DeviceId id, long expectedVersion, String nextStatus);
    long readVersion(DeviceId id);
    void cleanupOwnRows();
}

abstract class CassandraCasContractTest {
    protected abstract DeviceCasFixture fixture();

    @Test
    void onlyOneWriterWinsExpectedVersion() throws Exception {
        DeviceCasFixture store = fixture();
        DeviceId id = new DeviceId("test-factory", "pump-117");
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger appliedCount = new AtomicInteger();

        try {
            store.seed(id, "ACTIVE", 7);

            Callable<Void> first = () -> {
                ready.countDown();
                start.await();
                if (store.compareAndSet(id, 7, "MAINTENANCE")) {
                    appliedCount.incrementAndGet();
                }
                return null;
            };
            Callable<Void> second = () -> {
                ready.countDown();
                start.await();
                if (store.compareAndSet(id, 7, "DISABLED")) {
                    appliedCount.incrementAndGet();
                }
                return null;
            };

            Future<Void> a = pool.submit(first);
            Future<Void> b = pool.submit(second);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();
            a.get(15, TimeUnit.SECONDS);
            b.get(15, TimeUnit.SECONDS);

            assertEquals(1, appliedCount.get());
            assertEquals(8, store.readVersion(id));
        } finally {
            start.countDown();
            pool.shutdownNow();
            store.cleanupOwnRows();
        }
    }
}
~~~

Test chưa chạy nguyên trạng vì là **abstract contract test**; phải cung cấp subclass/fixture và cấu hình session, keyspace, schema, RF, CL/serial CL. Khi test điều kiện cạnh tranh, phải dùng **hai logical request** đến cùng row và xác minh dữ liệu cuối; không giả lập thắng thua bằng mock.

### 14.4. Thử nghiệm timestamp không được phá dữ liệu thật

Các giá trị `USING TIMESTAMP` thủ công là công cụ mạnh nhưng có thể **che các mutation khác trong thời gian dài** nếu đặt tương lai lớn. Chỉ chạy thử trên row/partition test cô lập. Không dùng một timestamp lớn hơn hiện tại chỉ để “ép sửa dữ liệu production”, vì cách đó có thể khiến các lần ghi bình thường sau không hiện ra.

### 14.5. Kiểm thử failover và repair

Để kiểm thử đúng replication/tombstone, cần topology nhiều replica; Cassandra đơn node **không chứng minh** hành vi đồng bộ qua node khi mất mạng.

Ở môi trường được cấp quyền:

1. Chọn RF và consistency level của test có chủ đích.
2. Ghi mutation ở một số replica, mô phỏng một replica chậm hoặc tạm offline.
3. Đọc ở các CL khác nhau, ghi lại cell value và `WRITETIME`.
4. Áp deletion/tombstone rồi đưa replica trở lại.
5. Chạy repair/đối soát theo runbook của phiên bản đang test.
6. Xác minh sau hội tụ không còn stale value ngoài chính sách.
7. Test việc một replica offline **vượt cửa sổ repair/grace** trong môi trường cô lập để hiểu rủi ro, tuyệt đối không gây lỗi tương tự ở production.

Không tự thay `gc_grace_seconds` hoặc tắt repair trong cluster production chỉ để làm demo.

## 15. Bài tập tình huống: hồ sơ và telemetry của thiết bị

Một dịch vụ Java giám sát máy công nghiệp sử dụng:

- **Cassandra** cho telemetry và trạng thái gần thời gian thực của thiết bị.
- **MongoDB** cho hồ sơ/phê duyệt cấu hình.
- **Redis** cho cache và danh sách thiết bị cần cảnh báo.
- **Neo4j** cho quan hệ thiết bị – nhà máy – kỹ thuật viên.

Bảng Cassandra:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    firmware text,
    last_seen_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

Hai producer:

~~~text
Gateway telemetry:
  ghi last_seen_at theo heartbeat mỗi 3 giây
  clock của thiết bị có thể lệch

Admin service:
  ghi status ACTIVE/DISABLED/MAINTENANCE
  mọi chuyển status cần quyền và expectedVersion
~~~

### 15.1. Các câu hỏi

1. Gateway nên dùng `observedAt` từ thiết bị làm `USING TIMESTAMP` cho `status` không?
2. Hai writer khác nhau cập nhật `last_seen_at` và `firmware` có cần LWT chỉ để giữ nguyên field của nhau không?
3. Nếu admin cập nhật `status` và `version` bằng ordinary UPDATE, có bảo đảm request stale bị từ chối không?
4. Nếu request ghi `status=DISABLED` đến replica sau nhưng có timestamp thấp hơn `ACTIVE`, cái nào có thể thắng?
5. Một request PATCH không gửi `firmware`, có nên bind `setToNull("firmware")` không?
6. Nếu key thiết bị không tồn tại, ordinary UPDATE sẽ trả lỗi hay tạo row mới?
7. Nếu một LWT timeout, có thể trả `NOT_APPLIED` ngay không?
8. Sau khi xóa `status`, một replica offline rất lâu còn bản cũ; chính sách nào cần kiểm tra?
9. Đặt TTL cho `last_seen_at` có làm `status` biến mất theo không?
10. Nếu `DeviceDeleted(version=12)` đến Redis trước `DeviceUpdated(version=11)`, làm sao không tạo lại cache cũ?
11. Sử dụng Cassandra counter có đủ bảo đảm mỗi heartbeat được tính đúng một lần khi request retry không?
12. Một query `WRITETIME(status)` có đủ chứng minh thao tác admin nào đã thành công không?

### 15.2. Hướng giải

**Câu 1:** không mặc định. `observedAt` là event time có thể lệch/sai và không nên quyết định status do admin có quyền kiểm soát; cần định nghĩa quyền sở hữu từng field và chính sách timestamp riêng.

**Câu 2:** nếu thực sự độc lập, partial-column UPDATE thường đủ để giữ field không được ghi; không cần LWT chỉ để tránh ghi đè toàn row. Nhưng phải xem mỗi field có cùng invariant liên quan hay không.

**Câu 3:** không. LWW chọn mutation theo timestamp; muốn chặn stale writer cần `IF version = ?`/LWT hoặc cơ chế điều phối tương ứng.

**Câu 4:** mutation có timestamp cao hơn có thể thắng bất kể đến mạng sau hay trước. Nếu đây là thu hồi quyền, phải dùng nguồn/thiết kế chống stale write, không dựa vào last ACK.

**Câu 5:** không. Không có field nghĩa là **không cập nhật**; bind `unset` hoặc dựng câu CQL chỉ ghi những field được chỉ định. `null` rõ ràng có thể mang ý nghĩa xóa, phải được định nghĩa.

**Câu 6:** ordinary UPDATE có upsert semantics; có thể tạo row sparse. Dùng `IF EXISTS`/version LWT nếu cần bảo đảm row hiện hữu.

**Câu 7:** không. Timeout sau khi gửi có thể đã commit. Đối soát bằng operation ID, version và đường đọc đủ bảo đảm.

**Câu 8:** tombstone retention, `gc_grace_seconds`, repair schedule, replica rebuild, backup/restore và khả năng zombie data.

**Câu 9:** không tự động. TTL gắn với các cell được ghi theo statement; những column không bị mutation có lifecycle riêng.

**Câu 10:** consumer phải kiểm tra version/generation và lưu logical tombstone đủ lâu để ngăn event cũ tạo lại dữ liệu.

**Câu 11:** không. Counter update có thể lặp khi retry sau timeout; cần event ID/dedup hoặc mô hình tính toán khác.

**Câu 12:** không. `WRITETIME` cho timestamp của cell được quan sát, không cho biết operation ID hay lịch sử đầy đủ; một write có timestamp thấp có thể ACK nhưng không trở thành giá trị hiển thị.

### 15.3. Đề xuất thiết kế chi tiết hơn

Tách quyền ghi theo trường:

| Trường/loại dữ liệu | Chủ sở hữu | Chính sách |
| --- | --- | --- |
| `status`, `version` | Admin service/MongoDB source hoặc Cassandra LWT owner rõ | Conditional CAS và audit |
| `firmware` đã phê duyệt | Configuration service | Version chung nếu liên quan status |
| `last_seen_at` | Telemetry ingest | Timestamp có kiểm soát; TTL nếu cần |
| Heartbeat events | Event pipeline | Event ID/partition idempotency |
| Redis “active devices” | Projection consumer | Version-aware update, rebuild |
| Neo4j quan hệ thiết bị | Projection/graph service | Event ordering, reconciliation |

Khi một yêu cầu thay đổi cần bảo vệ **nhiều trường và nhiều hệ**, không mặc định LWW/Cassandra BATCH/Redis Lua là transaction xuyên tất cả. Chọn một nguồn quyết định, outbox/event version và workflow khôi phục để bảo đảm dữ liệu hội tụ đúng nghiệp vụ.

## 16. Checklist áp dụng trong dự án Cassandra

1. **Phân biệt write timestamp của mutation với cột kiểu CQL `timestamp`.**
2. **Nhớ đơn vị microseconds** của `USING TIMESTAMP`/`WRITETIME`, không nhầm milliseconds.
3. **Xác định nguồn tạo timestamp**: driver, coordinator, explicit CQL và cấu hình hiện có.
4. **Đồng bộ clock và theo dõi skew**, tránh timestamp sai trong tương lai.
5. **Hiểu reconciliation theo cell**: cùng row có thể có timestamp khác nhau cho từng cột.
6. **Không coi thứ tự ACK là thứ tự LWW**.
7. **Partial `UPDATE` không thay toàn row**; chỉ các cột được ghi mới nhận mutation.
8. **Nhớ upsert**: ordinary UPDATE/INSERT không tự bảo đảm row chưa/còn tồn tại.
9. **Không sửa primary key bằng UPDATE**; thiết kế lại identity hoặc migration.
10. **Phân biệt `UNSET` với `null`** trong Java PATCH và prepared statement.
11. **Đánh giá tombstone/deletion precedence**, không giả hard delete dọn mọi bản sao ngay.
12. **Lập lịch repair và retention/tombstone** phù hợp, tránh zombie data.
13. **Dùng TTL theo đúng cell/lifecycle**, không vô tình xóa cột cần giữ lâu.
14. **Không dùng LWW thay CAS** khi cần version check hoặc invariant.
15. **Dùng LWT `IF` khi cần conditional write**, hiểu chi phí và giới hạn partition.
16. **Không gắn custom timestamp tùy tiện vào LWT/counter**.
17. **Không coi `[applied]=false` là timeout**, cũng không coi timeout là không áp dụng.
18. **Không retry counter hoặc side effect không idempotent mù quáng**.
19. **Hiểu collection, counter, BATCH khác scalar update**.
20. **Đo consistency/replica lag/repair**, không chỉ nhìn dữ liệu từ một node.
21. **Ghi operation ID/version và audit riêng** khi cần biết ai đã thắng nghiệp vụ.
22. **Kiểm thử timestamps, xung đột, TTL, delete, failover và multi-writer** trên Cassandra thật.
23. **Nếu đồng bộ Redis/MongoDB/Neo4j**, xác định nguồn có thẩm quyền, watermark và reconciliation.

## Kết luận

Trong Cassandra, **write timestamp** là một phần cốt lõi của cơ chế hòa giải mutation; **last-write-wins** nói về dấu thời gian của giá trị hoặc tombstone tại mức lưu trữ, **không phải request được Java nhận ACK cuối cùng**. Các cột scalar của một row có thể được cập nhật độc lập, nên kết quả đọc có thể ghép dữ liệu từ nhiều lần ghi. `UPDATE` chỉ thay những cột được chỉ định nhưng có **upsert semantics**, còn `null`, `DELETE` và TTL tạo những vấn đề vòng đời/tombstone cần quản trị. Đối với tranh chấp nghiệp vụ, một timestamp lớn hơn **không thể thay thế** kiểm tra phiên bản và điều kiện: hãy dùng LWT/CAS khi cần, hiểu chi phí và phân biệt kết quả `[applied]` với timeout chưa rõ. Ứng dụng Java đúng đắn cần có chính sách clock/timestamp, phân quyền chủ sở hữu cột, idempotency, kiểm thử replica và cơ chế đối soát với các read model NoSQL khác để tránh dữ liệu cũ ghi đè hoặc xuất hiện trở lại.
