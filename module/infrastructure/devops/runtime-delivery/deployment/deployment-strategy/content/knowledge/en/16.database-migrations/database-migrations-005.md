# Phân biệt đọc kép, ghi kép và rủi ro không nhất quán dữ liệu

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, di chuyển cơ sở dữ liệu thường diễn ra song song với việc thay phiên bản ứng dụng. Khi cần chuyển từ database cũ sang database mới, nhóm có thể dùng **đọc kép (dual read)** để đọc từ cả hai nơi và so sánh kết quả, hoặc **ghi kép (dual write)** để cập nhật cả hai nơi trong một giai đoạn chuyển tiếp. Hai kỹ thuật giúp giảm rủi ro cutover, nhưng cũng tạo ra những dạng không nhất quán riêng nếu thứ tự, transaction, retry và nguồn dữ liệu chuẩn không được thiết kế rõ ràng.

Đọc kép trả lời câu hỏi “hai hệ thống có trả về cùng dữ liệu không?”; ghi kép trả lời câu hỏi “một thay đổi có được lưu nhất quán ở cả hai hệ thống không?”. Chúng không tự bảo đảm dữ liệu đồng nhất. Một lần ghi có thể thành công ở database cũ nhưng thất bại ở database mới; một lần đọc song song có thể nhìn thấy hai snapshot ở thời điểm khác nhau; retry có thể ghi trùng; và một bản ghi bị xóa ở nơi này có thể xuất hiện trở lại khi đồng bộ từ nơi kia.

Trong bốn chiến lược triển khai của module, Recreate có thể tạo một khoảng chuyển phiên bản, Rolling Update cho phép phiên bản cũ và mới cùng tồn tại, Blue-Green chuyển traffic giữa hai môi trường, còn Canary mở rộng dần phạm vi request đến phiên bản mới. Dù chọn cách nào, migration database vẫn cần bảo đảm dữ liệu mà mỗi phiên bản đọc/ghi có cùng ý nghĩa và có thể phục hồi khi rollback. Dual read và dual write là kỹ thuật hỗ trợ chuyển dữ liệu; chúng không thay thế việc chọn chiến lược rollout hoặc thiết kế tương thích schema.

Bài học này phân biệt hai kỹ thuật, xác định nguồn dữ liệu chuẩn theo từng giai đoạn, phân tích partial failure và eventual consistency, lựa chọn transaction/outbox/CDC, thiết kế idempotency và thứ tự cập nhật, rồi xây dựng quy trình kiểm chứng, cutover và rollback an toàn.

## 1. Bối cảnh migration có hai hệ thống dữ liệu

Giả sử dịch vụ `orders` đang sử dụng database `DB-old`. Nhóm muốn chuyển sang `DB-new` để thay đổi engine, schema hoặc topology mà không dừng dịch vụ lâu. Trong giai đoạn chuyển tiếp, cả hai database có thể cùng tồn tại:

- `DB-old`: hệ thống hiện tại, thường là nguồn dữ liệu chuẩn ban đầu (source of truth).
- `DB-new`: hệ thống đích, đang được nạp dữ liệu lịch sử và nhận cập nhật để chuẩn bị cutover.
- Ứng dụng `v1`/`v2`: các phiên bản có thể đọc/ghi theo những quy tắc khác nhau trong lúc rollout.
- Replication pipeline: cơ chế đồng bộ dữ liệu như outbox, CDC hoặc job migration.

```mermaid
flowchart LR
    A[Ứng dụng] --> O[(DB-old)]
    A -. dual read .-> N[(DB-new)]
    O -->|Backfill / CDC / Outbox| N
    A -. đối chiếu .-> C[Consistency checker]
    O --> C
    N --> C
```

Sơ đồ chỉ minh họa một giai đoạn migration. Đường đọc/ghi thực tế thay đổi theo từng checkpoint. Điều quan trọng là luôn biết database nào là nguồn chuẩn, dữ liệu nào đã được đồng bộ đến đâu và hành động nào được phép khi hai bên khác nhau.

## 2. Đọc kép (Dual Read) là gì?

Đọc kép là kỹ thuật ứng dụng đọc cùng một đối tượng hoặc cùng một truy vấn từ hai nguồn dữ liệu trong một khoảng thời gian. Kết quả được dùng để so sánh tính đúng đắn, đo hiệu năng hoặc xác minh database mới trước khi chuyển nguồn đọc chính.

Có ba kiểu triển khai thường gặp:

1. **Primary read + shadow read:** đọc từ nguồn chuẩn để trả response; đồng thời đọc nguồn còn lại ở chế độ nền để so sánh. Kết quả shadow không ảnh hưởng người dùng.
2. **Parallel read + compare:** gửi truy vấn đến hai nguồn gần như đồng thời, đợi cả hai rồi so sánh. Chỉ dùng khi chấp nhận độ trễ tăng và hai truy vấn có ngữ nghĩa tương đương.
3. **Primary read + fallback read:** đọc nguồn ưu tiên trước; chỉ đọc nguồn còn lại nếu nguồn đầu lỗi hoặc thiếu dữ liệu. Đây là fallback, không nhất thiết là dual read để so sánh mọi request.

Trong giai đoạn xác minh migration, primary read + shadow read thường an toàn hơn vì response người dùng vẫn lấy từ nguồn chuẩn. Không nên để dữ liệu chưa được xác minh từ DB-new ghi đè kết quả DB-old chỉ vì DB-new phản hồi nhanh hơn.

### 2.1. Đối chiếu kết quả đọc

So sánh cần dựa trên ngữ nghĩa dữ liệu, không chỉ so sánh byte hoặc JSON thô. Hai database có thể khác thứ tự field, format timestamp, collation, cách biểu diễn decimal hoặc giá trị mặc định nhưng vẫn tương đương về nghiệp vụ.

Các lớp so sánh có thể gồm:

- Bản ghi có tồn tại ở cả hai nơi không?
- Primary key, tenant ID và quan hệ khóa ngoại có khớp không?
- Giá trị field quan trọng có tương đương sau chuẩn hóa không?
- Trạng thái, số lượng, tổng tiền và version có khớp không?
- Thứ tự kết quả có được đảm bảo bởi cùng `ORDER BY` không?
- Kết quả aggregate, pagination và filter có cùng ngữ nghĩa không?
- Dữ liệu có cùng snapshot hoặc cùng watermark replication không?

Ví dụ, `created_at` ở DB-old lưu UTC với độ chính xác giây, còn DB-new lưu timestamp có microsecond. So sánh chuỗi trực tiếp có thể báo mismatch giả. Cần chuẩn hóa về cùng timezone và độ chính xác trước khi so sánh.

### 2.2. Đọc shadow không làm ảnh hưởng response

Shadow read nên được chạy bất đồng bộ hoặc qua worker riêng nếu mục tiêu chỉ là kiểm tra. Không để truy vấn phụ làm tăng latency của request chính hoặc chiếm hết connection pool của DB-new.

Các biện pháp:

- Sampling một tỷ lệ request phù hợp thay vì mirror toàn bộ ngay từ đầu.
- Đặt timeout ngắn, concurrency limit và rate limit cho shadow query.
- Dùng read replica hoặc workload riêng nếu truy vấn đối chiếu có thể gây tải.
- Bỏ qua kết quả shadow khi timeout; không làm request production thất bại chỉ vì DB-new chậm.
- Theo dõi số lần shadow query, mismatch, timeout, queue lag và tài nguyên.

### 2.3. Giới hạn của dual read

Hai truy vấn song song có thể đọc ở hai thời điểm khác nhau. Nếu một đơn hàng vừa được cập nhật, DB-old có thể trả version 10 trong khi DB-new mới đồng bộ đến version 9. Đây có thể là replication lag chứ chưa chắc là lỗi mapping.

Để phân biệt, cần ghi nhận:

- Thời điểm đọc và replication watermark/offset.
- Version hoặc sequence number của bản ghi.
- Transaction ID hoặc commit position nếu nền tảng cung cấp.
- Trạng thái backfill và CDC tại thời điểm so sánh.

Không tự động “sửa” dữ liệu bằng cách chép kết quả của một bên sang bên kia khi chưa xác định nguồn chuẩn và nguyên nhân mismatch. Read-repair sai chiều có thể ghi đè dữ liệu mới hơn bằng dữ liệu cũ.

## 3. Ghi kép (Dual Write) là gì?

Ghi kép là kỹ thuật một thay đổi nghiệp vụ được ghi vào cả database cũ và database mới trong giai đoạn migration. Mục tiêu là giữ DB-new được cập nhật gần với DB-old để có thể chuyển nguồn đọc hoặc rollback.

Ví dụ, khi tạo đơn hàng, ứng dụng ghi cùng order vào `DB-old` và `DB-new`. Có hai cách thực hiện phổ biến:

- **Synchronous dual write:** ứng dụng gọi ghi ở cả hai database trong luồng request và quyết định response dựa trên kết quả của hai thao tác.
- **Asynchronous dual write:** ghi vào nguồn chuẩn trước, sau đó phát event hoặc ghi outbox để đồng bộ sang database còn lại ở nền.

Ghi kép trực tiếp có vẻ đơn giản nhưng hai database thường không nằm trong cùng một transaction ACID. Vì vậy, một lần ghi có thể thành công ở DB-old nhưng thất bại ở DB-new hoặc ngược lại. Đây là partial failure.

## 4. Rủi ro không nhất quán khi ghi kép

### 4.1. Ghi thành công một bên, thất bại bên còn lại

Giả sử ứng dụng thực hiện:

1. Ghi order vào DB-old thành công.
2. Ghi order vào DB-new bị timeout.
3. Request trả lỗi cho client.

Client có thể retry và tạo thêm một order nếu thao tác không idempotent. Hoặc request được trả thành công vì DB-old đã ghi, nhưng DB-new vẫn thiếu bản ghi. Hai trường hợp đều tạo trạng thái khác nhau.

### 4.2. Kết quả timeout không cho biết transaction đã thất bại

Timeout có thể xảy ra sau khi database đã commit nhưng response bị mất trên mạng. Ứng dụng không biết thao tác đã được thực hiện hay chưa. Nếu retry mù quáng, có thể ghi trùng hoặc tăng version nhiều lần.

### 4.3. Thứ tự ghi không đồng nhất

Một bản ghi có thể nhận hai cập nhật liên tiếp:

- Event E1: `status = PAID`.
- Event E2: `status = SHIPPED`.

Nếu E2 đến DB-new trước E1 do retry hoặc xử lý song song, DB-new có thể bị ghi lùi về `PAID`. Cần đảm bảo ordering theo aggregate/key hoặc dùng version để từ chối sự kiện cũ.

### 4.4. Xóa và tombstone

Nếu một bản ghi bị xóa ở DB-old nhưng pipeline chỉ đồng bộ các bản ghi còn tồn tại, DB-new có thể giữ lại bản ghi cũ. Khi chuyển nguồn đọc sang DB-new, bản ghi “đã xóa” xuất hiện trở lại.

Nên biểu diễn thao tác xóa bằng tombstone hoặc event xóa có version/timestamp để downstream biết bản ghi phải được loại bỏ. Tombstone chỉ được dọn sau khi mọi consumer và replica đã đi qua watermark phù hợp.

### 4.5. Hai bên cùng nhận ghi độc lập

Nếu ứng dụng hoặc một job khác có thể ghi trực tiếp vào cả hai database, hai bên có thể tạo giá trị khác nhau. Nếu không có quy tắc phân xử, dữ liệu sẽ drift lâu dài. Trong giai đoạn migration, nên chỉ định một writer authority cho mỗi entity hoặc partition; các nguồn khác gửi thay đổi qua cơ chế đồng bộ đã kiểm soát.

## 5. Vì sao hai lệnh ghi liên tiếp không phải một transaction nguyên tử?

Ví dụ không an toàn:

```typescript
async function createOrder(order: Order) {
  await dbOld.insert(order);
  await dbNew.insert(order);
}
```

Nếu lệnh đầu commit nhưng lệnh thứ hai lỗi, ứng dụng không thể rollback lệnh đầu bằng một transaction local thông thường. Bao hai lệnh trong một transaction của DB-old cũng không làm DB-new tham gia transaction đó.

Có thể dùng distributed transaction/2PC trong một số hệ thống, nhưng nó yêu cầu hỗ trợ từ các participant, coordinator và vận hành phức tạp; không phải lựa chọn mặc định cho mọi migration. Nhiều hệ thống chọn một nguồn ghi chuẩn kết hợp transactional outbox hoặc CDC để đồng bộ có thể retry.

## 6. Transactional Outbox và CDC

### 6.1. Transactional Outbox

Transactional outbox giải quyết khoảng trống giữa việc commit dữ liệu nghiệp vụ và phát sự kiện đồng bộ. Ứng dụng ghi bản ghi nghiệp vụ cùng một outbox event trong cùng transaction của database nguồn chuẩn.

Ví dụ:

```sql
BEGIN;

INSERT INTO orders (order_id, status, version)
VALUES ('order-1001', 'CREATED', 1);

INSERT INTO outbox_events (
  event_id, aggregate_id, aggregate_version, event_type, payload
)
VALUES (
  'evt-9001', 'order-1001', 1, 'OrderCreated', '{...}'
);

COMMIT;
```

Một relay đọc outbox và gửi event đến worker/queue. Worker cập nhật DB-new rồi đánh dấu event đã xử lý hoặc lưu checkpoint. Nếu relay gửi lặp, consumer phải idempotent.

Ưu điểm:

- Bản ghi nghiệp vụ và event được commit cùng nhau trong một transaction local.
- Nếu transaction rollback, cả dữ liệu nghiệp vụ và outbox event đều không tồn tại.
- Nếu relay ngừng hoạt động, event vẫn còn trong outbox để xử lý sau.
- Có thể retry và quan sát lag theo event ID/sequence.

Giới hạn:

- Thường là at-least-once delivery, không tự bảo đảm exactly-once end-to-end.
- Cần xử lý event trùng, ordering, poison message và outbox cleanup.
- DB-new có thể trễ so với DB-old trong một khoảng thời gian.

### 6.2. Change Data Capture (CDC)

CDC đọc thay đổi từ transaction log/binlog/WAL của database nguồn và phát chúng đến downstream. Cách này giảm việc ứng dụng phải tự phát event cho mọi thao tác ghi, nhưng cần hiểu semantics của log, schema evolution, snapshot và thứ tự commit.

CDC thường phù hợp khi cần đồng bộ dữ liệu hiện có và thay đổi liên tục. Cần xác minh:

- Snapshot ban đầu và stream thay đổi có không bị mất khoảng dữ liệu giữa hai giai đoạn.
- Offset/checkpoint được lưu bền vững và có thể resume.
- Schema change được truyền và xử lý đúng.
- Delete được thể hiện bằng tombstone hoặc event tương đương.
- Consumer xử lý duplicate và event đến trễ.
- Replication lag được đo và có ngưỡng dừng cutover.

Outbox và CDC có thể được kết hợp: CDC đọc bảng outbox để phát event. Chọn công cụ dựa trên khả năng của database, throughput, độ trễ mục tiêu và mức kiểm soát cần thiết.

## 7. Idempotency, ordering và conflict resolution

### 7.1. Idempotency

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả cuối không bị nhân đôi. Trong migration, event hoặc write có thể được gửi lại sau timeout, crash hoặc retry nên consumer cần phát hiện thao tác đã xử lý.

Các cách thường dùng:

- Mỗi event có `event_id` duy nhất; consumer lưu ID đã xử lý.
- Dùng unique constraint trên business key hoặc event ID.
- Ghi nhận `aggregate_version` và chỉ áp dụng version mới hơn.
- Upsert theo khóa ổn định thay vì insert không kiểm soát.
- Với thao tác tăng/giảm số dư, dùng event ledger hoặc transaction có khóa chống trùng; không chỉ retry phép cộng trừ.

Ví dụ consumer:

```sql
BEGIN;

INSERT INTO processed_events (event_id)
VALUES ('evt-9001')
ON CONFLICT DO NOTHING;

-- Chỉ áp dụng thay đổi nếu event_id vừa được ghi nhận mới.
-- Thực hiện kiểm tra version và cập nhật bản ghi trong cùng transaction.

COMMIT;
```

Pseudo SQL cần được điều chỉnh theo database để biết thao tác insert có thực sự tạo row mới hay không. Việc ghi dấu event đã xử lý và cập nhật dữ liệu phải nằm trong cùng transaction để tránh trường hợp đánh dấu xong nhưng cập nhật thất bại.

### 7.2. Ordering

Nếu nhiều event của cùng một entity có thứ tự nghiệp vụ, cần giữ thứ tự theo entity hoặc kiểm tra version. Không nhất thiết phải tuần tự hóa toàn bộ hệ thống; có thể partition theo `aggregate_id` để event của cùng một order luôn đến cùng luồng xử lý.

Một phép cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'SHIPPED', version = 3
WHERE order_id = 'order-1001'
  AND version = 2;
```

Nếu số row được cập nhật bằng 0, có thể dữ liệu đã ở version khác hoặc event đến sai thứ tự. Consumer cần đọc lại, phân loại duplicate/stale/conflict và đưa trường hợp không thể tự xử lý vào hàng đợi điều tra.

### 7.3. Conflict resolution

Nếu hai bên có thể ghi độc lập, phải có quy tắc xác định giá trị thắng. Các cách như last-write-wins dựa trên timestamp có thể sai khi clock lệch hoặc hai thay đổi có ý nghĩa nghiệp vụ khác nhau. Với dữ liệu quan trọng như số dư, trạng thái đơn hàng hoặc quyền truy cập, nên có một writer authority và quy tắc nghiệp vụ rõ ràng thay vì chọn bản ghi mới nhất theo thời gian.

## 8. Nguồn dữ liệu chuẩn (Source of Truth) theo từng giai đoạn

Không để hai database cùng được coi là nguồn chuẩn cho cùng một trường dữ liệu nếu chưa có cơ chế phân xử rõ ràng. Một kế hoạch migration có thể chia giai đoạn:

| Giai đoạn | Nguồn đọc chuẩn | Nguồn ghi chuẩn | Mục tiêu |
|---|---|---|---|
| 1. Backfill | DB-old | DB-old | Nạp lịch sử sang DB-new |
| 2. Sync | DB-old | DB-old, đồng bộ sang DB-new qua outbox/CDC | Đưa DB-new theo kịp thay đổi |
| 3. Shadow read | DB-old trả response; DB-new chỉ đối chiếu | DB-old | Xác minh dữ liệu và truy vấn mới |
| 4. Read cutover | DB-new sau khi đạt điều kiện; có thể giữ đối chiếu DB-old | Vẫn có thể DB-old hoặc chuyển theo kế hoạch | Chuyển dần nguồn đọc |
| 5. Write cutover | DB-new | DB-new; đồng bộ ngược chỉ khi cần rollback và được thiết kế rõ | Chuyển quyền ghi chính |
| 6. Contract | DB-new | DB-new | Ngừng đường cũ sau khi hết cửa sổ rollback |

Các giai đoạn có thể được điều chỉnh theo hệ thống. Điểm bắt buộc là mỗi thời điểm phải ghi rõ ai là writer authority, reader authority và hướng đồng bộ. Nếu cần rollback sau write cutover, phải có kế hoạch dữ liệu riêng; không thể mặc định đổi connection string về DB-old là an toàn.

## 9. Quy trình migration an toàn theo từng bước

1. **Khảo sát:** xác định schema, volume, write rate, read pattern, index, constraint, trigger, stored procedure và consumer phụ thuộc.
2. **Mở rộng schema:** thêm cấu trúc mới theo hướng tương thích; chưa xóa hoặc đổi tên field mà ứng dụng cũ đang dùng.
3. **Backfill:** sao chép dữ liệu lịch sử theo batch có checkpoint, giới hạn tải và khả năng resume.
4. **CDC/outbox sync:** đồng bộ các thay đổi phát sinh trong lúc backfill để DB-new không bị tụt lại.
5. **Đối chiếu:** dual read hoặc consistency checker so sánh key, count, checksum, version và giá trị nghiệp vụ.
6. **Shadow read:** đọc DB-new ở chế độ không ảnh hưởng response; xử lý mismatch và hiệu năng.
7. **Read cutover:** chuyển một phần rồi toàn bộ read traffic khi replication lag và kết quả đối chiếu đạt ngưỡng.
8. **Write cutover:** chuyển writer authority theo quy trình có kiểm soát, tránh hai bên ghi độc lập.
9. **Quan sát:** theo dõi error, latency, lag, conflict, duplicate và chỉ số nghiệp vụ qua cửa sổ đủ dài.
10. **Contract:** chỉ loại schema, pipeline và DB-old khi hết cửa sổ rollback và dữ liệu cần thiết đã được lưu trữ/đối chiếu.

## 10. Điều kiện cutover và rollback

### 10.1. Điều kiện trước cutover

- Backfill hoàn tất và có checkpoint cuối.
- CDC/outbox không có gap; lag thấp hơn ngưỡng đã thống nhất.
- Count/checksum/row-level comparison không có mismatch chưa giải thích.
- Index, constraint và query plan của DB-new đạt yêu cầu.
- Ứng dụng mới và cũ tương thích schema trong giai đoạn mixed-version.
- Connection pool, permission, backup và restore của DB-new đã kiểm tra.
- Có người phê duyệt, cửa sổ triển khai và runbook chuyển traffic.

### 10.2. Rollback trước và sau write cutover

Rollback trước write cutover thường đơn giản hơn: DB-old vẫn là nguồn ghi chuẩn, DB-new có thể bỏ qua hoặc làm lại từ DB-old.

Sau write cutover, nếu DB-new đã nhận các thay đổi mà DB-old không có, chuyển ứng dụng về DB-old có thể làm mất các giao dịch mới. Cần một trong các phương án được thiết kế trước:

- Reverse replication/CDC từ DB-new về DB-old đã chạy và được xác minh.
- Chặn ghi trong cửa sổ cutover, đồng bộ delta cuối rồi mới đổi writer.
- Có log nghiệp vụ/outbox đủ để replay các thay đổi sang DB-old.
- Chấp nhận một quy trình phục hồi riêng có kiểm soát nếu không thể đảo chiều đồng bộ.

Không bật reverse replication một cách tùy tiện nếu hai database đã có thay đổi độc lập. Trước khi rollback, xác định hướng dữ liệu, watermark, conflict và tính tương thích schema. Nếu chưa thể bảo đảm, có thể cần tạm dừng ghi hoặc chuyển hệ thống sang chế độ chỉ đọc theo runbook để tránh mất dữ liệu.

## 11. Quan sát và phát hiện drift

Đừng chỉ kiểm tra tổng số row. Hai database có thể có cùng count nhưng nội dung khác nhau. Cần nhiều lớp quan sát:

| Chỉ số/kiểm tra | Phát hiện |
|---|---|
| Replication lag / CDC offset | DB-new có theo kịp DB-old không |
| Row count theo partition/time range | Thiếu hoặc thừa bản ghi theo vùng dữ liệu |
| Checksum/hash theo chunk | Khác nội dung trong một tập bản ghi |
| Version mismatch | Event cũ ghi đè dữ liệu mới hoặc pipeline bỏ sót update |
| Duplicate key / unique conflict | Retry hoặc replay tạo dữ liệu trùng |
| Missing tombstone / delete lag | Bản ghi đã xóa xuất hiện lại |
| Dual-read mismatch rate | Hai nguồn trả kết quả nghiệp vụ khác nhau |
| Write success theo từng DB | Một bên ghi lỗi hoặc timeout |
| Outbox age / queue lag / dead-letter count | Event chưa được chuyển hoặc không thể xử lý |
| Query latency và pool saturation | Shadow read hoặc sync gây quá tải |

Phân loại mismatch thành nhóm: replication lag tạm thời, mapping/transform lỗi, schema không tương thích, ordering, duplicate, delete bị mất hoặc dữ liệu đã thay đổi độc lập. Mỗi loại có hướng xử lý khác nhau; không tự động sửa tất cả bằng cách ghi đè một chiều.

## 12. Ví dụ thực hành: chuyển bảng orders từ DB-old sang DB-new

Giả sử `orders` có `order_id`, `status`, `total`, `updated_at` và `version`. DB-old đang phục vụ production; DB-new đã được tạo schema và cần đồng bộ.

**Bước 1 — Backfill.** Copy dữ liệu lịch sử theo dải `order_id`, ghi checkpoint sau mỗi batch. Không chạy một transaction khổng lồ làm khóa bảng hoặc tăng replication lag.

**Bước 2 — Bắt thay đổi mới.** Bật CDC từ transaction log hoặc dùng outbox để ghi nhận mọi insert/update/delete phát sinh sau thời điểm snapshot. Lưu offset để có thể resume sau sự cố.

**Bước 3 — Kiểm tra dual read.** Request production vẫn trả dữ liệu từ DB-old. Một tỷ lệ request được đọc thêm từ DB-new; checker chuẩn hóa timestamp/decimal và so sánh `status`, `total`, `version`. Mismatch được ghi metric và đưa vào danh sách điều tra, không tự ghi đè.

**Bước 4 — Kiểm tra dual write nếu kiến trúc yêu cầu.** Nếu ứng dụng phải ghi đồng thời, ưu tiên transaction ghi DB-old cùng outbox event; worker cập nhật DB-new theo event ID và version. Retry event không tạo bản ghi trùng. Theo dõi outbox age, queue lag và dead-letter.

**Bước 5 — Read cutover.** Khi lag bằng hoặc dưới ngưỡng, mismatch được giải thích và query test đạt, chuyển một phần read traffic sang DB-new. Tiếp tục so sánh với DB-old trong cửa sổ quan sát.

**Bước 6 — Write cutover.** Chọn thời điểm có thể kiểm soát, xác nhận delta cuối và chuyển writer authority sang DB-new. Nếu vẫn cần rollback, duy trì đường đồng bộ ngược đã được kiểm thử hoặc giữ khả năng replay event.

**Bước 7 — Hoàn tất hoặc rollback.** Nếu DB-new ổn định, tiếp tục theo dõi rồi mới contract. Nếu cần quay lại DB-old, xác minh mọi write mới ở DB-new đã được đồng bộ/replay về DB-old trước khi chuyển writer; nếu chưa, dừng ghi theo runbook và xử lý delta.

## 13. Checklist phân biệt và kiểm soát dual read/dual write

### Dual read

- [ ] Đã xác định nguồn trả response và nguồn chỉ dùng shadow compare.
- [ ] Có chuẩn hóa dữ liệu trước khi so sánh timestamp, decimal, collation và thứ tự.
- [ ] Ghi nhận version, timestamp và replication watermark để phân biệt lag với mismatch thật.
- [ ] Shadow query có sampling, timeout, rate limit và không làm chậm request chính.
- [ ] Mismatch được phân loại và điều tra; không read-repair mù quáng.

### Dual write và đồng bộ

- [ ] Có writer authority rõ ràng; không để hai DB cùng ghi độc lập ngoài thiết kế.
- [ ] Đã xử lý partial failure và timeout không rõ commit.
- [ ] Có event ID/idempotency, version và ordering theo entity.
- [ ] Delete/tombstone được đồng bộ; retry không làm bản ghi xuất hiện lại.
- [ ] Outbox/CDC có checkpoint, retry, dead-letter và theo dõi lag.
- [ ] Việc ghi dữ liệu nghiệp vụ và outbox event nằm trong cùng transaction nguồn.

### Cutover và rollback

- [ ] Backfill, CDC và đối chiếu đã đạt điều kiện.
- [ ] Read cutover và write cutover được quản lý như hai bước riêng.
- [ ] Đã xác định khả năng reverse sync hoặc replay sau write cutover.
- [ ] Có runbook dừng ghi, chuyển reader/writer và xử lý delta.
- [ ] Chỉ xóa DB/schema cũ sau khi hết cửa sổ rollback và xác minh dữ liệu.

Đọc kép giúp quan sát và so sánh hai nguồn; ghi kép giúp chuyển thay đổi giữa hai nguồn trong giai đoạn migration. Cả hai đều có thể tạo tải và trạng thái không nhất quán nếu thiếu nguồn chuẩn, version, idempotency, ordering và cơ chế phục hồi. Hãy tách read cutover khỏi write cutover, kiểm chứng dữ liệu bằng nhiều lớp và chỉ chuyển quyền ghi khi đã chứng minh được cách xử lý mọi thay đổi phát sinh trong thời gian chuyển tiếp.
