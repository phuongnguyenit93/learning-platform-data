# Xử lý bước chuyển đổi thất bại hoặc chỉ hoàn thành một phần

Thay đổi dữ liệu trong một lần triển khai có thể gồm cập nhật schema, chuyển đổi bản ghi, backfill dữ liệu, tạo index, đổi định dạng message hoặc đồng bộ dữ liệu sang cấu trúc mới. Một bước migration có thể thất bại trước khi ghi dữ liệu, thất bại sau khi đã ghi một phần, hoặc báo lỗi dù thao tác ở database đã hoàn tất. Nếu chỉ chạy lại toàn bộ lệnh mà không xác định trạng thái thực tế, hệ thống có thể tạo dữ liệu trùng, ghi đè cập nhật mới, bỏ sót bản ghi hoặc làm hỏng tính nhất quán.

Vì vậy, xử lý migration thất bại cần bắt đầu bằng việc xác định chính xác bước nào đã chạy, những thay đổi nào đã được commit và phần công việc nào còn lại. Sau đó mới quyết định tiếp tục, chạy lại một cách an toàn, sửa trạng thái, dùng migration bù hoặc phục hồi từ backup. Cơ chế này cần được thiết kế trước khi triển khai, đặc biệt với thay đổi dữ liệu lớn hoặc không thể đảo ngược.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào cách phục hồi khi một bước chuyển đổi thất bại hoặc chỉ hoàn thành một phần. Người học sẽ phân biệt lỗi trước/sau commit, thiết kế checkpoint và idempotency, xử lý batch migration, quản lý migration ledger, đánh giá khả năng rollback và ghi nhận bằng chứng phục hồi.

## 1. Vì sao migration có thể thất bại một phần?

Một migration thường gồm nhiều thao tác, không phải lúc nào cũng nằm trong một transaction duy nhất. Một lệnh DDL có thể commit riêng; một job backfill có thể cập nhật hàng triệu bản ghi theo batch; một pipeline có thể tạo index rồi mới cập nhật dữ liệu; một bước publish event có thể thành công trong khi bước ghi trạng thái hoàn tất thất bại.

Các tình huống phổ biến:

- Kết nối database bị ngắt sau khi server đã commit nhưng trước khi client nhận xác nhận.
- Transaction bị rollback, nhưng một thao tác DDL hoặc external side effect trước đó không nằm trong transaction.
- Batch job xử lý được một số phân đoạn rồi gặp lỗi dữ liệu hoặc hết thời gian.
- Worker bị dừng giữa lúc ghi bản ghi và cập nhật checkpoint.
- Migration được chạy đồng thời bởi hai pipeline hoặc hai operator.
- Dung lượng đĩa, quota, lock timeout hoặc replication lag vượt giới hạn.
- Một constraint mới được thêm nhưng dữ liệu hiện tại vi phạm constraint.
- Ứng dụng ghi dữ liệu theo schema cũ trong lúc backfill đang chạy.
- Bước chuyển đổi thành công nhưng migration ledger không được cập nhật.
- Migration ledger ghi hoàn tất nhưng thao tác bên ngoài chưa hoàn thành.

Điểm khó là trạng thái lệnh và trạng thái dữ liệu có thể khác nhau. Một pipeline báo timeout không chứng minh database chưa thay đổi. Tương tự, migration ledger ghi RUNNING không cho biết chính xác bao nhiêu bản ghi đã được cập nhật.

## 2. Phân loại trạng thái thất bại

Trước khi phục hồi, cần phân loại trạng thái. Có thể dùng bốn nhóm chính:

| Trạng thái | Dấu hiệu | Cách tiếp cận |
|---|---|---|
| Chưa bắt đầu | Không có thay đổi được áp dụng; checkpoint ở đầu | Sửa nguyên nhân rồi bắt đầu |
| Thất bại trước commit | Transaction đã rollback hoặc thao tác chưa commit | Xác minh không có side effect ngoài transaction, sau đó chạy lại |
| Hoàn thành một phần | Một số batch hoặc thao tác đã commit, phần còn lại chưa xong | Đo tiến độ, kiểm tra tính nhất quán rồi resume hoặc repair |
| Kết quả chưa xác định | Client mất kết nối hoặc timeout khi commit; không biết server đã hoàn tất chưa | Đọc trạng thái từ nguồn có thẩm quyền trước khi retry |

Không nên suy luận trạng thái chỉ từ exit code. Cần kiểm tra database, migration ledger, checkpoint, audit log, row count, checksum hoặc marker nghiệp vụ phù hợp.

### 2.1. Lỗi trước commit

Nếu toàn bộ thao tác nằm trong một transaction có tính atomic và transaction đã rollback, dữ liệu trong phạm vi transaction thường trở về trạng thái trước đó. Tuy nhiên, cần xác minh:

- Có thao tác nào chạy ngoài transaction không?
- DDL có được database hỗ trợ rollback trong transaction đó không?
- Trigger, sequence, message publish hoặc external API có side effect riêng không?
- Có transaction khác cùng ghi dữ liệu trong thời gian migration không?

Chỉ sau khi xác nhận các điều kiện này mới có thể xem migration như chưa thay đổi dữ liệu.

### 2.2. Commit thành công nhưng pipeline báo lỗi

Một tình huống thường gặp là database đã commit, nhưng kết nối bị đứt trước khi client nhận kết quả. Pipeline có thể đánh dấu job thất bại và lần chạy sau thực hiện lại thao tác.

Ví dụ, lệnh thêm cột đã hoàn tất ở database nhưng bước tiếp theo của pipeline timeout. Khi retry, lệnh tạo cột có thể báo lỗi vì cột đã tồn tại. Đây không nhất thiết là database hỏng; pipeline cần kiểm tra schema và tiếp tục từ trạng thái thực tế.

### 2.3. Hoàn thành một phần

Với batch migration, một số batch đã commit và batch sau thất bại. Dữ liệu lúc này có thể ở trạng thái hỗn hợp. Ví dụ, một số bản ghi đã có trường mới, số còn lại vẫn chỉ có trường cũ.

Cần xác định:

- Batch nào đã hoàn tất?
- Có batch nào đang chạy hoặc commit chưa rõ kết quả?
- Có bản ghi nào bị bỏ qua do lỗi dữ liệu?
- Writer của ứng dụng có tiếp tục cập nhật các bản ghi đó không?
- Các phiên bản ứng dụng hiện tại đọc được cả hai trạng thái không?

### 2.4. Trạng thái không xác định

Khi mất kết nối trong lúc commit, retry ngay có thể tạo side effect hai lần. Đây là lý do các thao tác quan trọng cần có operation ID, idempotency key hoặc marker có thể truy vấn để xác định lần chạy trước đã hoàn thành hay chưa.

Nếu không có marker, cần đối chiếu trạng thái dữ liệu bằng điều kiện nghiệp vụ. Không nên tự tạo marker hoàn tất chỉ để pipeline đi tiếp khi chưa xác minh dữ liệu.

## 3. Quy trình phản ứng ban đầu

Khi phát hiện migration thất bại, ưu tiên đầu tiên là ngăn thay đổi tiếp tục lan rộng và bảo toàn bằng chứng.

### Bước 1: Dừng tác nhân có thể tiếp tục ghi

- Pause pipeline hoặc scheduler đang chạy migration.
- Ngăn worker khác nhận cùng migration job.
- Giữ nguyên release ID, migration ID và log.
- Nếu ứng dụng vẫn ghi dữ liệu, đánh giá có cần tạm giới hạn writer hoặc feature liên quan hay không.

Không nên dừng toàn bộ database hoặc ứng dụng theo phản xạ. Cần chọn phạm vi cô lập nhỏ nhất để tránh làm gián đoạn các chức năng không liên quan.

### Bước 2: Xác định migration và phiên bản

Ghi lại:

- Release ID và deployment ID.
- Migration ID, version hoặc checksum của script.
- Database/cluster/schema đích.
- Thời điểm bắt đầu và kết thúc.
- Worker, pipeline hoặc actor thực thi.
- Phiên bản ứng dụng đang đọc/ghi dữ liệu.
- Các migration phụ thuộc đã chạy trước đó.

### Bước 3: Thu thập trạng thái thực tế

Đọc migration ledger, schema metadata, checkpoint, batch marker, row count và audit event. Với dữ liệu lớn, dùng truy vấn có giới hạn và index phù hợp để tránh tạo thêm tải trong lúc sự cố.

### Bước 4: Đánh giá tác động

Xác định các luồng nghiệp vụ có thể đọc hoặc ghi dữ liệu đang ở trạng thái hỗn hợp. Kiểm tra error rate, dữ liệu sai, giao dịch trùng, queue backlog và replication lag. Nếu cần, tắt feature flag hoặc giữ traffic ở phiên bản tương thích.

### Bước 5: Chọn hướng phục hồi

- Resume từ checkpoint nếu thao tác có thể tiếp tục an toàn.
- Retry toàn bộ nếu đã chứng minh thao tác idempotent và không có phần commit ngoài dự kiến.
- Repair các bản ghi lỗi hoặc trạng thái không nhất quán.
- Chạy migration bù nếu cần đảo ngược hiệu ứng nghiệp vụ.
- Restore từ backup hoặc point-in-time recovery khi dữ liệu hỏng trên diện rộng và phương án này đã được đánh giá.

### Bước 6: Xác minh trước khi mở lại

Kiểm tra schema, row count, checksum, invariant nghiệp vụ, replication và khả năng tương thích của các phiên bản ứng dụng. Chỉ mở lại pipeline hoặc feature sau khi có bằng chứng đạt.

~~~mermaid
flowchart TD
    A["Migration thất bại hoặc timeout"] --> B["Pause pipeline và worker liên quan"]
    B --> C["Xác định migration ID và target"]
    C --> D["Đọc ledger, schema, checkpoint và dữ liệu"]
    D --> E{"Trạng thái đã rõ?"}
    E -->|Chưa| F["Giữ trạng thái an toàn và điều tra thêm"]
    E -->|Rõ| G{"Dữ liệu đã commit một phần?"}
    G -->|Không| H["Sửa nguyên nhân và retry có kiểm soát"]
    G -->|Có| I{"Có checkpoint và thao tác idempotent?"}
    I -->|Có| J["Resume từ checkpoint"]
    I -->|Không| K["Repair hoặc migration bù"]
    H --> L["Đối soát và xác minh"]
    J --> L
    K --> L
    L --> M{"Invariant và compatibility đạt?"}
    M -->|Có| N["Ghi ledger và tiếp tục release"]
    M -->|Không| F
~~~

## 4. Migration ledger và trạng thái thực thi

Migration ledger là nơi ghi lại migration nào đã được áp dụng, phiên bản nào, checksum nào và kết quả thực thi. Đây là nguồn tham chiếu quan trọng nhưng không nên là bằng chứng duy nhất về trạng thái dữ liệu.

Một ledger có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| migration_id | Định danh duy nhất của bước migration |
| checksum | Hash của nội dung migration đã được phê duyệt |
| status | PENDING, RUNNING, COMPLETED, FAILED hoặc NEEDS_REPAIR |
| started_at / finished_at | Thời điểm bắt đầu và kết thúc |
| actor | Pipeline, worker hoặc người thực thi |
| target | Database, schema hoặc partition đích |
| checkpoint | Vị trí hoặc batch cuối đã xác minh |
| attempt | Số lần thực thi |
| error_code | Mã lỗi đã chuẩn hóa |
| release_id | Bản phát hành chứa migration |

Tên trạng thái cụ thể phụ thuộc công cụ. Điều quan trọng là phân biệt migration chưa chạy, đang chạy, đã hoàn tất, thất bại và cần can thiệp.

### 4.1. Không chỉnh ledger để che lỗi

Không nên đổi trạng thái FAILED thành COMPLETED chỉ để cho pipeline đi tiếp. Nếu migration thực sự đã hoàn tất nhưng ledger chưa cập nhật, cần xác minh schema và dữ liệu, sau đó dùng quy trình reconcile được ghi nhận để cập nhật ledger.

Tương tự, không xóa dòng ledger rồi chạy lại script nếu chưa hiểu các thao tác đã commit. Việc xóa ledger không hoàn tác dữ liệu; nó chỉ làm mất thông tin về lần chạy trước.

### 4.2. Checksum và migration bất biến

Một migration đã được chạy ở môi trường thật nên được xem là artifact bất biến. Nếu cần sửa lỗi, tạo migration mới hoặc repair script có version riêng. Không âm thầm chỉnh nội dung script cũ vì các môi trường có thể đã chạy các checksum khác nhau.

Checksum giúp phát hiện script thay đổi sau review. Khi checksum không khớp, cần dừng và xác minh nguồn artifact trước khi tiếp tục.

### 4.3. Đối chiếu ledger với actual state

Ledger nói migration đã chạy nhưng schema không có thay đổi tương ứng có thể cho thấy thao tác thất bại, rollback hoặc trạng thái bị sửa ngoài quy trình. Ngược lại, schema đã thay đổi nhưng ledger chưa cập nhật có thể là commit thành công trước khi pipeline mất kết nối.

Quy trình reconcile cần kiểm tra cả hai phía:

- Ledger và checksum.
- Schema metadata và constraint.
- Dữ liệu đã chuyển đổi.
- Batch checkpoint và số bản ghi.
- Audit log hoặc transaction history nếu có.

## 5. Thiết kế migration có thể chạy lại an toàn

Idempotency là thuộc tính mà việc thực hiện một thao tác nhiều lần với cùng đầu vào tạo ra kết quả tương đương với thực hiện một lần. Migration idempotent giúp retry an toàn hơn, nhưng cần hiểu chính xác phạm vi của tính chất này.

### 5.1. Idempotent DDL

Một số database hỗ trợ cú pháp kiểu IF NOT EXISTS hoặc IF EXISTS cho một số thao tác DDL. Ví dụ:

~~~sql
ALTER TABLE customer
ADD COLUMN IF NOT EXISTS normalized_email TEXT;
~~~

Đây chỉ là ví dụ minh họa; cú pháp và semantics khác nhau theo hệ quản trị database. IF NOT EXISTS không bảo đảm cột đã tồn tại có đúng kiểu, nullability hoặc default như mong muốn. Cần kiểm tra schema sau lệnh.

Một script an toàn nên:

- Kiểm tra trạng thái trước khi thay đổi.
- Xác minh trạng thái sau khi thay đổi.
- Dừng nếu object tồn tại nhưng không đúng định nghĩa.
- Ghi migration ID và checksum.
- Không bỏ qua lỗi ngoài dự kiến bằng cách coi mọi lỗi là thành công.

### 5.2. Idempotent data update

Ví dụ cập nhật trường mới từ trường cũ:

~~~sql
UPDATE customer
SET normalized_email = LOWER(TRIM(email))
WHERE normalized_email IS NULL
  AND email IS NOT NULL;
~~~

Điều kiện chỉ cập nhật bản ghi chưa có giá trị mới giúp giảm nguy cơ ghi lại dữ liệu đã chuyển đổi. Tuy nhiên, nếu email nguồn thay đổi sau lần chạy đầu, trường normalized_email có thể không còn khớp. Cần xác định quy tắc đồng bộ và concurrency giữa ứng dụng với migration.

Không nên dùng điều kiện NULL như một cách idempotency chung cho mọi migration. Cần bảo đảm điều kiện phản ánh trạng thái nghiệp vụ và không bỏ sót bản ghi cần sửa.

### 5.3. Idempotency key cho thao tác ngoài database

Nếu migration tạo tài nguyên hoặc gọi API ngoài, dùng operation ID ổn định để hệ thống đích nhận biết retry của cùng một thao tác. Ví dụ, một lần tạo subscription có migration ID và record ID làm idempotency key.

Nếu API đích không hỗ trợ idempotency, cần lưu trạng thái trước/sau và xác minh kết quả trước khi retry. Không gửi lại yêu cầu tạo giao dịch chỉ vì client không nhận được response.

### 5.4. Idempotency không thay thế kiểm tra trạng thái

Một lệnh có thể idempotent về mặt cú pháp nhưng không đúng khi dữ liệu thay đổi đồng thời. Ví dụ, update chỉ khi trường mới NULL có thể bỏ qua một bản ghi được ứng dụng cập nhật giữa hai lần chạy. Vì vậy, vẫn cần:

- Kiểm tra điều kiện trước khi ghi.
- Dùng transaction, lock hoặc optimistic concurrency khi phù hợp.
- Ghi checkpoint sau khi xác minh commit.
- Đối soát dữ liệu sau khi hoàn tất.

## 6. Checkpoint và resume cho batch migration

Với dữ liệu lớn, xử lý toàn bộ trong một transaction có thể giữ lock quá lâu, tạo transaction log lớn hoặc vượt thời gian cho phép. Batch migration chia công việc thành các phần nhỏ có thể commit và theo dõi riêng.

### 6.1. Chọn checkpoint

Checkpoint có thể là:

- ID cuối cùng đã xử lý.
- Khoảng khóa (key range).
- Partition hoặc shard.
- Timestamp/sequence watermark.
- Batch number và checksum.
- Một tập ID đã hoàn tất được lưu trong bảng tiến độ.

Checkpoint cần có thứ tự ổn định và không phụ thuộc vào offset có thể thay đổi. Nếu dùng ID tăng dần, cần xác định cách xử lý bản ghi được thêm vào trong lúc migration chạy.

### 6.2. Commit dữ liệu và checkpoint cùng nhau

Nếu dữ liệu và checkpoint nằm trong cùng database, cách an toàn là cập nhật chúng trong cùng transaction:

~~~sql
BEGIN;

UPDATE customer
SET normalized_email = LOWER(TRIM(email))
WHERE id > :last_id
  AND id <= :batch_end
  AND normalized_email IS NULL;

UPDATE migration_progress
SET last_completed_id = :batch_end,
    updated_at = CURRENT_TIMESTAMP
WHERE migration_id = :migration_id;

COMMIT;
~~~

Đây là pseudocode SQL; cú pháp parameter và kiểu transaction tùy database. Nếu commit thành công, cả dữ liệu và checkpoint cùng được lưu. Nếu transaction rollback, cả hai cùng không được cập nhật.

Nếu checkpoint nằm ở hệ thống khác, có thể xảy ra trường hợp dữ liệu commit nhưng checkpoint chưa ghi, hoặc ngược lại. Khi đó, cần thiết kế operation id, outbox/ledger hoặc cơ chế reconcile để tránh bỏ sót và ghi trùng.

### 6.3. Không chỉ dựa vào offset

Offset-based pagination có thể bỏ sót hoặc lặp bản ghi khi tập dữ liệu thay đổi giữa các batch. Keyset pagination theo khóa ổn định thường phù hợp hơn với migration lớn:

~~~sql
SELECT id, email
FROM customer
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

Sau khi xử lý batch, checkpoint lưu ID cuối đã xác minh. Cần xem xét bản ghi mới có ID nhỏ hơn watermark, ID không tuần tự hoặc partition thay đổi; trong một số trường hợp cần snapshot hoặc high-water mark cố định.

### 6.4. Resume sau lỗi

Khi batch thất bại:

1. Đọc checkpoint cuối đã commit.
2. Xác minh batch kế tiếp có commit một phần hay không.
3. Đọc trạng thái dữ liệu trong phạm vi batch.
4. Nếu dữ liệu và checkpoint nhất quán, tiếp tục từ batch tiếp theo.
5. Nếu có partial write, repair hoặc chạy lại batch bằng logic idempotent.
6. Ghi attempt và kết quả phục hồi.

Không tự động tăng checkpoint qua một batch lỗi chỉ để tránh kẹt job. Nếu bản ghi lỗi không thể chuyển đổi, cần đưa vào quarantine/error table, xác định cách xử lý và ghi rõ số lượng bị bỏ qua.

### 6.5. Kiểm soát tốc độ

Batch migration cần giới hạn:

- Kích thước batch.
- Số worker song song.
- Thời gian lock.
- Transaction log/WAL growth.
- CPU, I/O và replication lag.
- Tốc độ ghi và tải lên ứng dụng đang phục vụ.

Có thể giảm tốc hoặc pause khi database latency, replica lag hoặc error rate vượt ngưỡng. Tăng concurrency không phải lúc nào cũng làm migration nhanh hơn; nó có thể gây lock contention và giảm năng lực phục vụ production.

## 7. Xử lý DDL và thay đổi schema thất bại

DDL (Data Definition Language) gồm thao tác tạo/sửa/xóa bảng, cột, index, constraint và object schema. Transactional behavior của DDL khác nhau giữa database và loại lệnh. Một số thao tác có thể chạy lâu, khóa bảng hoặc yêu cầu tài nguyên bổ sung.

### 7.1. Xác minh object trước khi retry

Nếu lệnh tạo index timeout, không nên giả định index chưa tồn tại. Hãy kiểm tra catalog metadata:

- Index đã tồn tại chưa?
- Tên, cột, thứ tự, predicate và uniqueness có đúng không?
- Index có ở trạng thái valid/ready không?
- Có một thao tác build đang chạy không?
- Có lock hoặc transaction giữ tài nguyên không?

Một index có cùng tên nhưng định nghĩa sai không được coi là hoàn tất. Cần repair theo database-specific procedure.

### 7.2. Online/concurrent index build

Một số database hỗ trợ tạo index theo chế độ hạn chế khóa ghi, nhưng có thể để lại trạng thái index invalid nếu thao tác thất bại. Cách phục hồi phụ thuộc hệ quản trị database; cần kiểm tra tài liệu và trạng thái catalog trước khi drop/rebuild.

Không nên chạy lại lệnh build index đồng thời nhiều lần. Dùng migration lock và kiểm tra index state trước khi retry.

### 7.3. Constraint và dữ liệu vi phạm

Thêm NOT NULL, UNIQUE hoặc FOREIGN KEY có thể thất bại vì dữ liệu hiện tại vi phạm constraint. Quy trình:

1. Xác định chính xác các bản ghi vi phạm.
2. Phân loại dữ liệu sai, trùng hoặc thiếu quan hệ.
3. Chọn quy tắc sửa được nghiệp vụ phê duyệt.
4. Chạy repair có giới hạn và audit.
5. Kiểm tra lại toàn bộ điều kiện.
6. Áp dụng constraint sau khi dữ liệu đạt.

Không nên xóa bản ghi vi phạm chỉ để migration thành công nếu chưa xác định tác động nghiệp vụ và yêu cầu lưu trữ.

### 7.4. Expand-contract giảm rủi ro

Thay đổi schema phá vỡ tương thích nên được chia thành nhiều release:

- Expand: thêm cột hoặc cấu trúc mới nhưng vẫn giữ cấu trúc cũ.
- Migrate: backfill và chuyển ứng dụng đọc/ghi sang cấu trúc mới.
- Verify: kiểm tra không còn reader/writer phụ thuộc cấu trúc cũ.
- Contract: xóa cột hoặc constraint cũ trong một thay đổi riêng.

Nếu bước migrate thất bại một phần, có thể giữ schema ở giai đoạn expand để ứng dụng tiếp tục hoạt động. Không nên vội contract hoặc rollback schema khi dữ liệu đã bắt đầu chuyển đổi.

## 8. Repair, retry, compensation và restore

Các hướng phục hồi giải quyết vấn đề khác nhau. Cần chọn theo trạng thái dữ liệu và tính đảo ngược của thao tác.

### 8.1. Retry

Retry thực hiện lại cùng một thao tác. Chỉ phù hợp khi:

- Nguyên nhân lỗi đã được xử lý.
- Thao tác idempotent hoặc đã xác minh chưa commit.
- Không có partial side effect chưa được xử lý.
- Điều kiện đầu vào vẫn còn hợp lệ.

Retry cần có giới hạn, backoff và phân loại lỗi. Không retry liên tục với lỗi dữ liệu vĩnh viễn hoặc constraint violation.

### 8.2. Resume

Resume tiếp tục từ checkpoint đã xác minh. Phù hợp với batch migration có tiến độ rõ và mỗi batch có ranh giới commit độc lập. Cần kiểm tra dữ liệu của batch cuối trước khi tăng checkpoint.

### 8.3. Repair

Repair sửa trạng thái không nhất quán mà không nhất thiết đảo ngược toàn bộ migration. Ví dụ:

- Điền giá trị mới cho các bản ghi còn thiếu.
- Sửa record bị chuyển đổi sai theo quy tắc đã duyệt.
- Rebuild một index invalid.
- Đồng bộ lại checkpoint dựa trên dữ liệu đã xác minh.
- Xử lý các bản ghi lỗi trong quarantine.

Repair script cần có version, phạm vi, dry-run/report, backup hoặc snapshot phù hợp và kiểm tra số bản ghi trước/sau.

### 8.4. Compensating migration

Compensation tạo thao tác mới để bù lại tác động nghiệp vụ của một thao tác trước. Đây không nhất thiết là khôi phục byte-for-byte trạng thái cũ.

Ví dụ, nếu migration đánh dấu một tập đơn hàng sai trạng thái, compensation có thể đưa chúng về trạng thái được nghiệp vụ xác định sau khi đối soát. Với giao dịch tài chính hoặc event đã phát ra ngoài, cần tạo giao dịch đảo hoặc event bù theo quy tắc domain, không xóa lịch sử.

Compensation phải có idempotency key, phạm vi bản ghi, audit và quy trình đối soát.

### 8.5. Restore từ backup hoặc point-in-time recovery

Restore có thể phù hợp khi dữ liệu bị hỏng diện rộng và không thể repair an toàn. Tuy nhiên, restore database production có thể làm mất các giao dịch phát sinh sau thời điểm backup/PITR hoặc tạo ra chênh lệch với các hệ thống khác.

Trước khi restore, cần:

- Xác định RPO/RTO và thời điểm phục hồi.
- Xác minh backup có thể restore và đúng phạm vi.
- Đánh giá giao dịch phát sinh sau thời điểm phục hồi.
- Xác định cách đối soát với queue, payment provider, object storage và downstream system.
- Lập kế hoạch chuyển traffic và bảo vệ dữ liệu mới trong thời gian phục hồi.
- Có người chịu trách nhiệm và quyết định theo quy trình sự cố.

Restore không nên được dùng như một nút undo đơn giản cho mọi migration lỗi.

## 9. Chọn hướng phục hồi theo loại thay đổi

| Tình huống | Hướng xử lý thường phù hợp | Kiểm tra bắt buộc |
|---|---|---|
| Transaction rollback hoàn toàn | Sửa lỗi rồi retry | Xác minh không có side effect ngoài transaction |
| DDL đã commit, ledger chưa cập nhật | Reconcile ledger hoặc migration state | Kiểm tra object và định nghĩa thực tế |
| Batch đã commit một phần, có checkpoint | Resume | Kiểm tra batch cuối và checkpoint |
| Batch có bản ghi lỗi | Quarantine/repair rồi resume | Đối soát số lượng và quy tắc nghiệp vụ |
| Commit outcome không rõ | Đọc trạng thái và operation marker | Không retry mù |
| Data transform sai nhưng phạm vi nhỏ | Repair hoặc compensating migration | Backup/snapshot, dry-run và audit |
| Dữ liệu hỏng diện rộng | Đánh giá restore/PITR | RPO/RTO và reconciliation với hệ thống ngoài |
| Schema mới không tương thích với ứng dụng cũ | Giữ expand state, roll-forward hoặc khôi phục theo kế hoạch | Reader/writer compatibility |
| External event đã phát ra | Compensation hoặc xử lý downstream | Idempotency, event identity và đối soát |

## 10. Kiểm soát đồng thời và migration lock

Hai migration cùng sửa một bảng hoặc hai worker cùng xử lý một batch có thể tạo race condition, ghi trùng hoặc checkpoint sai.

### 10.1. Migration lock

Lock nên bảo vệ migration ID hoặc phạm vi schema/database liên quan. Lock record có thể lưu owner, lease, heartbeat và thời điểm bắt đầu. Nếu worker chết, cần xác minh không còn transaction hoặc tiến trình cũ trước khi giải phóng stale lock.

Không nên xóa lock chỉ vì thời gian chạy dài hơn dự kiến. Trước hết phải kiểm tra database session, transaction, query và worker state.

### 10.2. Lease và fencing token

Với worker phân tán, lease có thể hết hạn trong lúc worker cũ vẫn còn chạy do pause hoặc mất kết nối. Fencing token tăng theo mỗi lần cấp quyền sở hữu; hệ thống đích chỉ chấp nhận thao tác từ token mới nhất. Cơ chế này giúp ngăn worker cũ tiếp tục ghi sau khi lock đã được chuyển cho worker mới, nếu datastore hỗ trợ kiểm tra token.

### 10.3. Optimistic concurrency

Nếu mỗi bản ghi có version hoặc updated_at, migration có thể chỉ cập nhật khi version vẫn đúng như lúc đọc. Nếu điều kiện không còn đúng, bỏ qua và đưa vào xử lý lại thay vì ghi đè cập nhật mới từ ứng dụng.

Ví dụ khái niệm:

~~~sql
UPDATE customer
SET normalized_email = :new_value,
    version = version + 1
WHERE id = :id
  AND version = :observed_version;
~~~

Nếu số dòng cập nhật bằng không, bản ghi đã thay đổi kể từ lần đọc. Worker cần đọc lại và đánh giá, không coi đó là thành công mặc định.

## 11. Dữ liệu thay đổi trong khi migration đang chạy

Một batch backfill có thể quét dữ liệu trong lúc ứng dụng tiếp tục ghi. Nếu không phối hợp, bản ghi mới có thể không được chuyển đổi hoặc trường mới bị migration ghi đè bằng giá trị cũ.

Các chiến lược thường dùng:

- Dual-write ở ứng dụng trong giai đoạn chuyển đổi.
- Change Data Capture (CDC) hoặc event stream để bắt các thay đổi phát sinh sau snapshot.
- Snapshot/high-water mark để xác định phạm vi dữ liệu ban đầu.
- Backfill theo key range và chạy catch-up pass trước khi chuyển đọc.
- Tạm dừng writer cho một cửa sổ ngắn khi nghiệp vụ cho phép.

Một quy trình backfill có thể:

1. Thêm cột mới và triển khai ứng dụng ghi đồng thời trường cũ/mới.
2. Ghi nhận high-water mark cho tập dữ liệu ban đầu.
3. Backfill theo batch đến high-water mark.
4. Xử lý các thay đổi phát sinh sau snapshot bằng CDC hoặc catch-up query.
5. Đối soát số lượng và giá trị.
6. Chuyển reader sang trường mới.
7. Quan sát trong một khoảng thời gian.
8. Contract trường cũ ở release sau.

Nếu migration thất bại ở bước backfill, có thể resume theo checkpoint trong khi dual-write tiếp tục giữ dữ liệu mới đồng bộ. Tuy nhiên, cần kiểm soát thứ tự cập nhật và xử lý bản ghi bị thay đổi đồng thời.

## 12. Ví dụ: backfill thất bại sau nhiều batch

Giả sử bảng **customer** có 8 triệu bản ghi. Release bổ sung trường **normalized_email** và chạy backfill theo batch 50.000 bản ghi. Sau 62 batch, worker gặp lỗi vì một số giá trị email không hợp lệ và database connection bị ngắt.

Trạng thái cần xác minh:

- 62 batch có checkpoint commit đến ID nào?
- Batch thứ 63 có commit một phần hay chưa?
- Các bản ghi mới được ứng dụng tạo sau high-water mark đã được dual-write chưa?
- Có bản ghi nào bị đưa vào quarantine?
- Database replica lag và transaction log có trở về mức bình thường không?

Quy trình phục hồi:

1. Pause worker và giữ nguyên migration ID.
2. Đọc migration ledger và checkpoint đã commit.
3. Kiểm tra dữ liệu của batch thứ 63, không giả định nó chưa chạy.
4. Phân loại email không hợp lệ và ghi ID vào quarantine table kèm error reason.
5. Sửa logic transform cho dữ liệu hợp lệ; không tự tạo giá trị thay thế nếu nghiệp vụ chưa quy định.
6. Chạy lại batch lỗi bằng điều kiện idempotent và version check.
7. Resume từ checkpoint sau khi batch cuối được đối soát.
8. Chạy catch-up cho các bản ghi thay đổi trong lúc backfill.
9. So sánh số lượng bản ghi đủ điều kiện, đã chuyển đổi và bị quarantine.
10. Chỉ chuyển reader sang trường mới khi tỷ lệ bao phủ đạt yêu cầu nghiệp vụ.

Trong ví dụ này, không cần rollback việc thêm cột nếu cột mới chưa gây mất tương thích. Giữ schema ở giai đoạn expand cho phép sửa backfill mà không buộc ứng dụng quay về cấu trúc cũ.

## 13. Kiểm tra và đối soát sau phục hồi

Migration chỉ được xem là hoàn tất khi trạng thái dữ liệu đáp ứng invariant đã định. Exit code bằng 0 hoặc ledger có trạng thái COMPLETED là chưa đủ.

### 13.1. Kiểm tra cấu trúc

- Cột, index, constraint và type đúng định nghĩa.
- Index ở trạng thái hợp lệ và có thể được planner sử dụng.
- Không có migration hoặc transaction còn chạy ngoài dự kiến.
- Schema version đúng với release.

### 13.2. Kiểm tra số lượng và phân bố

- Tổng số bản ghi thuộc phạm vi.
- Số bản ghi đã chuyển đổi.
- Số bản ghi chưa chuyển đổi.
- Số bản ghi bị quarantine.
- Số bản ghi lỗi hoặc trùng.
- Phân bố theo partition, thời gian hoặc trạng thái nghiệp vụ.

### 13.3. Kiểm tra giá trị và invariant

Ví dụ:

- Trường mới không NULL với các bản ghi bắt buộc.
- Tổng số dư trước/sau chuyển đổi được đối soát.
- Foreign key không có orphan record.
- Giá trị chuẩn hóa khớp quy tắc transform.
- Số lượng event được tạo khớp số lượng nghiệp vụ.
- Không có trạng thái giao dịch không hợp lệ.

Với dữ liệu lớn, có thể dùng checksum theo partition hoặc theo key range. Cần thống nhất cách canonicalize dữ liệu và loại trừ các trường thay đổi hợp lệ như updated_at; checksum không có nghĩa nếu hai phía dùng cách serialize khác nhau.

### 13.4. Kiểm tra replication và ứng dụng

- Replication lag trở lại ngưỡng.
- Query latency, lock wait và connection pool ổn định.
- Các phiên bản ứng dụng đang chạy đọc/ghi schema hiện tại được.
- Queue consumer và CDC đã xử lý hết backlog liên quan.
- Luồng nghiệp vụ quan trọng đạt smoke test.
- Dashboard và alert phản ánh đúng release/migration ID.

## 14. Ghi nhận repair và audit trail

Mọi hành động phục hồi cần có thể truy vết:

- Migration ID và checksum gốc.
- Repair/compensation ID và checksum riêng.
- Release, database và phạm vi dữ liệu.
- Checkpoint trước/sau.
- Số bản ghi đọc, cập nhật, bỏ qua và quarantine.
- Lý do, lỗi gốc và quyết định phục hồi.
- Người hoặc worker thực hiện.
- Thời điểm, thời lượng và attempt.
- Backup/snapshot reference nếu có.
- Kết quả đối soát và phê duyệt tiếp tục.

Không ghi dữ liệu nhạy cảm hoặc secret vào log. Với quarantine table, chỉ lưu thông tin tối thiểu cần điều tra, giới hạn quyền truy cập và đặt retention.

Ví dụ decision record:

~~~json
{
  "migration_id": "customer-email-normalize-v3",
  "repair_id": "repair-customer-email-2026-12-02-01",
  "release_id": "customer-api-5.7.0",
  "target": "production/customer",
  "status": "NEEDS_REPAIR",
  "checkpoint_before": 3100000,
  "checkpoint_after": 3150000,
  "processed": 50000,
  "quarantined": 17,
  "decision": "repair_then_resume",
  "actor": "migration-worker",
  "verified": false
}
~~~

Đây là ví dụ minh họa. Record chỉ được chuyển sang trạng thái hoàn tất sau khi bước repair, resume và đối soát đã được xác nhận.

## 15. Những lỗi thường gặp khi phục hồi migration

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Retry ngay sau timeout | Thao tác đã commit có thể chạy lần hai | Đọc trạng thái thực tế và operation marker |
| Xóa migration ledger để chạy lại | Mất dấu lịch sử nhưng dữ liệu vẫn còn | Reconcile ledger với schema và dữ liệu |
| Chỉnh sửa migration đã chạy | Mỗi môi trường có checksum và kết quả khác nhau | Tạo repair migration mới có version |
| Đánh dấu COMPLETED thủ công | Pipeline đi tiếp dù dữ liệu chưa đủ | Chỉ cập nhật sau khi đối soát |
| Bỏ qua checkpoint của batch cuối | Có thể lặp hoặc bỏ sót dữ liệu | Commit dữ liệu và checkpoint nhất quán |
| Dùng offset trên tập dữ liệu đang thay đổi | Bỏ sót hoặc xử lý trùng bản ghi | Keyset, snapshot hoặc high-water mark |
| Chạy nhiều worker không lock | Race condition và ghi đè | Migration lock, lease và fencing |
| Bỏ qua bản ghi lỗi | Dữ liệu chuyển đổi không đầy đủ | Quarantine, owner và quy tắc xử lý |
| Rollback DDL không tương thích | Mất dữ liệu hoặc ứng dụng không đọc được | Expand-contract và đánh giá dependency |
| Restore mà không đối soát hệ thống ngoài | Database lệch với payment, queue hoặc object store | Kế hoạch reconciliation sau PITR |
| Không kiểm tra dữ liệu sau repair | Lỗi còn tồn tại nhưng release tiếp tục | Invariant, row count, checksum và smoke test |

## 16. Checklist xử lý migration thất bại

### Khoanh vùng và xác định trạng thái

- [ ] Đã pause pipeline/worker có thể tiếp tục ghi.
- [ ] Đã ghi migration ID, checksum, release ID và target.
- [ ] Đã xác định transaction/batch nào đã commit.
- [ ] Đã đọc migration ledger, schema và checkpoint.
- [ ] Đã kiểm tra trường hợp commit thành công nhưng client timeout.
- [ ] Đã xác định writer ứng dụng nào vẫn đang hoạt động.

### Chọn phương án phục hồi

- [ ] Đã xác định retry có an toàn/idempotent không.
- [ ] Resume chỉ bắt đầu từ checkpoint đã xác minh.
- [ ] Batch lỗi có quy tắc quarantine hoặc repair.
- [ ] External side effect có operation ID hoặc reconciliation.
- [ ] Compensation/restore được đánh giá theo tác động dữ liệu.
- [ ] Migration lock và concurrency control được kiểm tra.

### Thực thi và xác minh

- [ ] Repair script có version và checksum riêng.
- [ ] Có dry-run/report hoặc ước lượng phạm vi trước khi ghi.
- [ ] Có backup/snapshot phù hợp với mức độ rủi ro.
- [ ] Đã kiểm soát batch size, concurrency và database load.
- [ ] Row count, checksum và business invariant đạt.
- [ ] Schema, index, constraint và replication state hợp lệ.
- [ ] Ứng dụng và dependency tương thích với dữ liệu sau chuyển đổi.
- [ ] Ledger chỉ được cập nhật sau khi có bằng chứng.
- [ ] Audit record và approval được lưu.

## 17. Đo lường độ tin cậy của quy trình migration

Có thể theo dõi:

- **Migration success rate:** tỷ lệ migration hoàn tất không cần can thiệp.
- **Partial completion rate:** tỷ lệ migration dừng sau khi đã commit một phần.
- **Resume success rate:** tỷ lệ job tiếp tục từ checkpoint và hoàn tất đúng.
- **Retry duplication rate:** số lần retry gây thao tác trùng hoặc dữ liệu trùng.
- **Repair volume:** số bản ghi và migration cần repair.
- **Quarantine rate:** tỷ lệ bản ghi không thể tự chuyển đổi.
- **Migration recovery time:** thời gian từ lúc phát hiện lỗi đến khi dữ liệu được xác minh.
- **Reconciliation variance:** chênh lệch giữa số liệu dự kiến và thực tế sau migration.
- **Replication lag peak:** độ trễ replication cao nhất trong lúc chuyển đổi.
- **Ledger drift count:** số trường hợp ledger không khớp schema hoặc dữ liệu thực tế.

Không nên tối ưu tỷ lệ migration thành công bằng cách bỏ qua record lỗi hoặc đánh dấu hoàn tất sớm. Chất lượng phục hồi được đánh giá bằng tính đúng, khả năng truy vết và thời gian đưa hệ thống về trạng thái ổn định.

## 18. Kết luận

Khi migration thất bại hoặc hoàn thành một phần, trạng thái thực tế của database và dữ liệu phải được xác định trước khi retry, resume hoặc rollback. Migration ledger, checksum, checkpoint, transaction boundary và operation ID giúp nhận diện phần công việc đã commit. Với batch job, cần commit dữ liệu và checkpoint nhất quán, kiểm soát concurrency và xử lý riêng các bản ghi lỗi.

Retry phù hợp khi thao tác idempotent và trạng thái đã rõ; resume phù hợp khi checkpoint đáng tin cậy; repair hoặc compensation dùng để xử lý dữ liệu không nhất quán; restore chỉ nên chọn sau khi đánh giá RPO/RTO và tác động đến hệ thống ngoài. Chỉ mở lại rollout khi schema, dữ liệu, ứng dụng và dependency đã được đối soát. Thiết kế khả năng phục hồi ngay từ đầu giúp migration có thể tiếp tục an toàn sau lỗi mà không che giấu dữ liệu đã thay đổi.
