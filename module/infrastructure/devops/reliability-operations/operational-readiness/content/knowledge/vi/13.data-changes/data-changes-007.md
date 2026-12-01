# Chuẩn bị bản sao, điểm kiểm tra và điều kiện dừng

Thay đổi dữ liệu trong production có thể tác động trực tiếp đến giao dịch, trạng thái nghiệp vụ và khả năng phục hồi của dịch vụ. Một câu lệnh đúng cú pháp vẫn có thể cập nhật nhầm tập bản ghi, chạy lâu hơn cửa sổ bảo trì, khóa bảng quan trọng hoặc tạo ra trạng thái không thể quay lại. Trước khi thực hiện, nhóm cần chuẩn bị bản sao có thể khôi phục, xác định điểm kiểm tra để biết đã thay đổi đến đâu và thống nhất điều kiện phải dừng. Những bước này giúp người vận hành phát hiện sai lệch sớm, giới hạn phạm vi ảnh hưởng và đưa ra quyết định dựa trên bằng chứng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý thay đổi dữ liệu gắn với ownership, nguồn chuẩn, tính nhất quán, backup/restore, capacity, security và ứng phó sự cố. Bài học này trình bày cách xác định phạm vi và rủi ro trước thay đổi, chọn loại bản sao phù hợp, xác minh khả năng khôi phục, thiết lập checkpoint có thể đối chiếu, xây dựng precondition và stop criteria, rồi tổ chức thay đổi theo batch có kiểm soát. Mục tiêu là để service owner và người trực biết khi nào được bắt đầu, cần kiểm tra gì trong quá trình thực hiện và khi nào phải dừng để bảo vệ dữ liệu.

## 1. Vì sao phải chuẩn bị trước khi thay đổi dữ liệu?

Một thay đổi dữ liệu có thể bao gồm migration schema, cập nhật hàng loạt, sửa bản ghi sai, chuyển đổi định dạng, backfill, xóa dữ liệu hết hạn, chuyển database hoặc đồng bộ lại projection. Các thao tác này có đặc điểm khác nhau nhưng đều có thể gây ảnh hưởng vượt khỏi câu lệnh trực tiếp.

Rủi ro thường gặp:

- Điều kiện `WHERE` sai hoặc thiếu khiến số bản ghi bị tác động lớn hơn dự kiến.
- Dữ liệu được sao chép ở trạng thái không nhất quán giữa bảng, file, event log hoặc database liên quan.
- Backup job báo thành công nhưng bản sao chưa được restore thử hoặc thiếu transaction log cần thiết.
- Migration giữ lock lâu, làm tăng latency hoặc chặn luồng ghi quan trọng.
- Batch chạy lại tạo bản ghi trùng hoặc lặp side effect.
- Tiến trình bị dừng giữa chừng khiến một phần dữ liệu đã đổi, phần còn lại chưa đổi.
- Không ghi nhận checkpoint nên không biết batch đã xử lý đến khóa hoặc sequence nào.
- Dữ liệu mới không tương thích với phiên bản ứng dụng cũ đang chạy trong giai đoạn rolling deployment.
- Không có điều kiện dừng rõ ràng nên nhóm tiếp tục chạy dù error rate, lock wait hoặc replication lag đã vượt ngưỡng.
- Có bản sao nhưng không có quyền, khóa hoặc môi trường đủ khả năng phục hồi.

Chuẩn bị tốt cần trả lời bốn câu hỏi:

1. **Có thể quay lại đâu?** Bản sao hoặc điểm phục hồi nào đại diện cho trạng thái an toàn trước thay đổi?
2. **Đã thay đổi đến đâu?** Checkpoint nào cho biết phạm vi đã hoàn tất, còn dang dở hoặc cần đối soát?
3. **Điều gì khiến phải dừng?** Ngưỡng lỗi, tác động, thời gian hoặc điều kiện an toàn nào buộc nhóm dừng ngay?
4. **Sau khi dừng thì làm gì?** Có thể rollback, restore, tiếp tục từ checkpoint hay cần forward-fix/compensation?

```mermaid
flowchart TD
    A[Đề xuất thay đổi dữ liệu] --> B[Đánh giá phạm vi và rủi ro]
    B --> C[Chọn và xác minh bản sao]
    C --> D[Định nghĩa checkpoint và baseline]
    D --> E[Chốt stop criteria và recovery path]
    E --> F[Dry-run / rehearsal]
    F --> G{Các gate trước chạy đạt?}
    G -->|Không| H[Không bắt đầu, xử lý gap]
    G -->|Có| I[Thực hiện theo batch]
    I --> J[Kiểm tra checkpoint và guardrail]
    J --> K{Tiếp tục an toàn?}
    K -->|Có| I
    K -->|Không| L[Dừng, cô lập và đánh giá]
    L --> M[Rollback / restore / forward-fix]
    M --> N[Đối soát và xác nhận trạng thái]
    J --> O[Hoàn tất và lưu bằng chứng]
```

## 2. Xác định phạm vi thay đổi và mức độ rủi ro

Không chọn cách backup hoặc checkpoint trước khi hiểu chính xác thay đổi sẽ tác động đến dữ liệu nào. Bắt đầu từ mục đích nghiệp vụ, nguồn chuẩn và các hệ thống phụ thuộc.

### 2.1. Mô tả thay đổi

Change record nên ghi tối thiểu:

- Mã thay đổi, service, môi trường, release và thời gian dự kiến.
- Dataset, bảng, partition, object prefix, topic hoặc miền dữ liệu bị ảnh hưởng.
- Nguồn chuẩn và owner có thẩm quyền quyết định.
- Trạng thái hiện tại và trạng thái mong muốn.
- Điều kiện chọn bản ghi (predicate), phạm vi khóa và số lượng ước tính.
- Cách thức thực hiện: DDL, DML, batch, migration tool, replay hoặc ETL.
- Tác động đến consumer, API, event, cache, search index và báo cáo.
- Có side effect bên ngoài database hay không, ví dụ gửi thông báo, gọi payment provider hoặc phát event.
- Cách kiểm chứng, checkpoint, stop criteria và recovery strategy.

Mô tả như “sửa dữ liệu cũ” hoặc “chạy migration” chưa đủ để review. Cần chỉ ra bản ghi nào đủ điều kiện, thay đổi field nào, giới hạn bao nhiêu và kết quả nào được xem là đúng.

### 2.2. Đánh giá blast radius

Blast radius là phạm vi người dùng, dữ liệu và thành phần có thể bị ảnh hưởng nếu thay đổi sai hoặc thất bại. Hãy đánh giá theo:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Khối lượng | Có bao nhiêu row/object/event? Kích thước tổng và tốc độ xử lý dự kiến? |
| Nghiệp vụ | Những trạng thái hoặc giao dịch nào bị thay đổi? Có ảnh hưởng tiền, quyền hoặc nghĩa vụ không? |
| Phụ thuộc | Những service, consumer, report hoặc tích hợp nào đọc dữ liệu này? |
| Tính đảo ngược | Có thể khôi phục giá trị cũ hay phải tạo giao dịch bù? |
| Đồng thời | Ứng dụng hoặc job khác có thể ghi vào cùng dữ liệu trong lúc chạy không? |
| Khả năng phục hồi | Bản sao, key, quyền và recovery environment có sẵn không? |
| Bảo mật | Dữ liệu có nhạy cảm, cần masking hoặc kiểm soát truy cập đặc biệt không? |
| Thời gian | Có hoàn tất trong change window và còn thời gian xác minh không? |

### 2.3. Phân loại kiểu thay đổi

| Loại thay đổi | Ví dụ | Rủi ro nổi bật |
|---|---|---|
| Schema change | Thêm cột, index, constraint hoặc đổi kiểu dữ liệu. | Lock, compatibility, migration duration và rollback schema. |
| Bulk update | Chuẩn hóa giá trị, sửa trạng thái hoặc cập nhật thuộc tính. | Predicate sai, transaction lớn, log tăng và partial completion. |
| Data backfill | Điền dữ liệu mới từ lịch sử. | Tải đọc/ghi, trùng dữ liệu, thiếu checkpoint và xử lý record mới đồng thời. |
| Data deletion | Xóa dữ liệu hết hạn hoặc theo yêu cầu. | Khó phục hồi, ảnh hưởng bản sao và retention/legal hold. |
| Data migration | Chuyển từ database hoặc storage cũ sang mới. | Dual-write drift, cutover, sequence gap và rollback phức tạp. |
| Event replay | Phát lại event để tái tạo read model. | Duplicate side effect, out-of-order và tải consumer. |
| Reconciliation/correction | Sửa dữ liệu lệch giữa nguồn và bản sao. | Chọn sai nguồn chuẩn hoặc ghi đè dữ liệu hợp lệ. |

Thay đổi có thể kết hợp nhiều loại. Ví dụ migration database có thể gồm schema expansion, backfill, dual-read, cutover và cleanup; mỗi giai đoạn cần checkpoint và điều kiện dừng riêng.

## 3. Chọn loại bản sao phù hợp

“Có backup” không phải là một mô tả đủ. Cần biết bản sao nào, được tạo bằng cách nào, nhất quán ở mức nào, phục hồi được đến đâu và có phù hợp với mục tiêu thay đổi không.

### 3.1. Các loại bản sao thường dùng

| Loại | Mô tả | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|---|
| Full backup | Bản sao đầy đủ dữ liệu trong phạm vi đã chọn. | Cần một điểm khôi phục độc lập hoặc baseline trước thay đổi lớn. | Thời gian, dung lượng và tải tạo backup có thể cao. |
| Incremental backup | Chỉ lưu thay đổi kể từ một điểm backup trước đó theo công cụ. | Giảm dung lượng và thời gian backup định kỳ. | Restore có thể phụ thuộc chuỗi full/incremental và catalog. |
| Differential backup | Lưu thay đổi kể từ full backup gần nhất. | Cân bằng giữa chi phí backup và độ phức tạp restore. | Bản differential lớn dần đến lần full tiếp theo. |
| Snapshot | Ảnh chụp trạng thái volume, disk hoặc storage tại một thời điểm logic của nền tảng. | Tạo điểm khôi phục nhanh hoặc clone để thử nghiệm. | Có thể chỉ crash-consistent; cần hiểu semantics và dependency. |
| Database-native backup | Công cụ database tạo bản sao theo cơ chế transaction/log của engine. | Cần consistency, point-in-time recovery hoặc restore database có kiểm soát. | Phụ thuộc version, extension, log chain và công cụ database. |
| Logical export/dump | Xuất schema và dữ liệu theo định dạng logic. | Chuyển đổi, chọn lọc dữ liệu hoặc portability. | Có thể chậm, không giữ mọi metadata/permission/sequence như bản gốc. |
| Clone/copy môi trường | Bản sao dùng cho rehearsal, test hoặc phân tích. | Kiểm tra script trên dữ liệu tương tự production. | Cần masking, access control, chi phí và tránh ghi ngược vào production. |
| Point-in-time recovery (PITR) | Khôi phục đến thời điểm cụ thể bằng backup và log liên quan. | Cần chọn điểm ngay trước một thay đổi hoặc sự cố. | Phải giữ đầy đủ log, biết timestamp/LSN/GTID và kiểm tra độ chính xác thời gian. |

Không có loại bản sao nào phù hợp mọi trường hợp. Snapshot nhanh nhưng có thể không bảo đảm nhất quán ứng dụng; logical dump dễ chọn lọc nhưng có thể mất metadata; full backup độc lập hơn nhưng tốn thời gian. Hãy chọn dựa trên dữ liệu, engine, RPO/RTO, thời gian cửa sổ và cách phục hồi đã thử.

### 3.2. Crash-consistent và application-consistent

- **Crash-consistent:** tương tự trạng thái storage sau khi máy hoặc volume dừng đột ngột. Filesystem/database có thể cần replay journal hoặc transaction log khi khởi động.
- **Application-consistent:** ứng dụng hoặc database phối hợp để snapshot tại một trạng thái logic có thể phục hồi, ví dụ flush buffer, quiesce write hoặc dùng native backup API.

Một snapshot volume đang chạy không mặc nhiên là application-consistent. Nếu database trải trên nhiều volume hoặc có data và log riêng, cần cơ chế snapshot đồng bộ hoặc công cụ database-aware. Với ứng dụng nhiều service, consistency còn có thể cần một mốc nghiệp vụ chung hoặc reconciliation giữa các miền.

### 3.3. Bản sao phải phù hợp với mục tiêu khôi phục

Trước khi chấp nhận bản sao làm safety point, kiểm tra:

- Phạm vi dataset, schema, index, sequence, metadata và permission có đầy đủ không?
- Timestamp hoặc transaction position có xác định được không?
- Có transaction log/WAL/binlog cần thiết để đạt điểm khôi phục mong muốn không?
- Bản sao có được mã hóa, bảo vệ quyền và lưu ở nơi đủ độc lập không?
- Key, credential, catalog và công cụ restore còn dùng được không?
- Có đủ dung lượng, compute và network để restore trong thời gian cho phép không?
- Restore test gần nhất có xác minh integrity và ứng dụng hoạt động không?

## 4. Tạo và xác minh bản sao trước thay đổi

Một bản backup job thành công chỉ chứng minh công việc backup báo thành công theo cơ chế của nó. Nó không tự chứng minh file/snapshot đầy đủ, có thể giải mã, có catalog đúng hoặc ứng dụng có thể chạy sau restore.

### 4.1. Trình tự chuẩn bị bản sao

1. Xác định nguồn chuẩn, phạm vi dữ liệu và thời điểm cần bảo vệ.
2. Kiểm tra backup policy, trạng thái job gần nhất và retention.
3. Tạo full backup, snapshot hoặc PITR marker theo thiết kế.
4. Ghi nhận backup ID, location, timestamp, transaction position và key reference.
5. Kiểm tra checksum, manifest, snapshot status hoặc validation của công cụ.
6. Xác nhận backup được bảo vệ khỏi xóa/ghi đè ngoài ý muốn.
7. Xác minh quyền restore và quyền decrypt bằng danh tính dự kiến.
8. Khi phù hợp, restore thử vào môi trường cô lập hoặc clone để xác minh nội dung.
9. Chạy integrity check, row count, constraint check và đối soát dữ liệu trọng yếu.
10. Ghi rõ giới hạn: bản sao có thể crash-consistent, thiếu external side effect hoặc chưa thử restore toàn bộ.

### 4.2. Kiểm tra chuỗi backup và log

Với incremental backup hoặc PITR, cần xác minh chuỗi phụ thuộc liên tục. Một full backup và các log sau đó chỉ tạo thành recovery chain nếu không có gap hoặc hỏng segment. Ghi nhận mốc bắt đầu/kết thúc, sequence/LSN/GTID, archive status và công cụ kiểm tra.

Nếu thiếu một đoạn log cần thiết, không thể khôi phục đến mọi thời điểm mong muốn dù bản full backup tồn tại. Khi thay đổi có rủi ro cao, cần chọn một recovery point đã được xác minh thay vì chỉ dựa trên “backup gần nhất”.

### 4.3. Kiểm tra khả năng restore trong thực tế

Restore rehearsal nên sử dụng recovery identity và key path thực tế, vào môi trường cô lập có dung lượng đủ. Xác nhận:

- Có thể truy cập catalog và tìm đúng backup ID.
- Có thể tải/đọc dữ liệu và giải mã bằng key được chỉ định.
- Công cụ restore tương thích version/format.
- Database khởi động, replay log và đạt trạng thái sẵn sàng.
- Các invariant quan trọng đúng, ví dụ unique key, foreign key, tổng giao dịch hoặc số bản ghi theo quy tắc.
- Có thể chạy ứng dụng hoặc truy vấn kiểm chứng cần thiết.
- Thời gian restore nằm trong RTO và điểm dữ liệu nằm trong RPO.

Nếu không thể restore thử trước mỗi thay đổi, hãy dùng bằng chứng restore test gần nhất còn phù hợp, kiểm tra thay đổi kể từ lần thử và ghi rõ phần chưa được chứng minh. Với thao tác không thể đảo ngược hoặc dữ liệu critical, nên nâng mức kiểm chứng.

## 5. Xác định checkpoint trước khi chạy

Checkpoint là mốc có thể nhận diện và kiểm tra, cho biết trạng thái dữ liệu hoặc tiến độ xử lý tại một thời điểm. Nó giúp người vận hành biết đã hoàn thành phần nào, phần nào còn lại và có thể tiếp tục từ đâu sau khi dừng.

Checkpoint không nhất thiết là một backup. Nó có thể là transaction ID, LSN/GTID, event offset, high-water mark, batch ID, migration version, row count, checksum hoặc snapshot reference. Với thay đổi quan trọng, checkpoint nên liên kết đến safety copy để biết dữ liệu có thể phục hồi về trạng thái nào.

### 5.1. Các loại checkpoint

| Loại checkpoint | Ví dụ | Mục đích |
|---|---|---|
| Recovery point | Backup ID, snapshot ID, PITR timestamp. | Xác định trạng thái có thể khôi phục. |
| Transaction position | LSN, GTID, commit sequence, transaction ID. | Xác định ranh giới transaction hoặc log replay. |
| Data watermark | Max ID, event offset, timestamp/version đã xử lý. | Biết tiến độ backfill hoặc consumer. |
| Batch checkpoint | Batch number, key range, row count, status. | Tiếp tục batch từ phần chưa hoàn tất. |
| Schema/migration checkpoint | Migration version, checksum, applied timestamp. | Biết schema đã chuyển đến phiên bản nào. |
| Validation checkpoint | Row count, checksum, aggregate, invariant result. | So sánh dữ liệu trước/sau hoặc source/target. |
| Business checkpoint | Tổng đơn, tổng thanh toán, trạng thái đối soát. | Xác nhận kết quả nghiệp vụ không bị sai lệch. |

### 5.2. Một checkpoint có giá trị cần những gì?

Ghi tối thiểu:

- ID duy nhất và change ID liên quan.
- Dataset, bảng/partition/topic và môi trường.
- Timestamp có timezone hoặc transaction position.
- Phạm vi đã xử lý: key range, offset, watermark hoặc batch ID.
- Revision/schema version và checksum của script/config nếu cần.
- Số bản ghi đọc, đủ điều kiện, cập nhật, bỏ qua, lỗi và còn lại.
- Kết quả validation và invariant.
- Backup/snapshot reference dùng làm safety point.
- Người hoặc service identity tạo checkpoint.
- Trạng thái: prepared, running, committed, verified, stopped hoặc rolled_back.

Checkpoint cần được lưu ở nơi bền vững và có audit; không chỉ giữ trong terminal output hoặc bộ nhớ của worker. Nếu process crash, người khác phải tra cứu được tiến độ và biết có thể resume an toàn hay không.

### 5.3. Checkpoint phải khớp transaction boundary

Không ghi checkpoint “đã xử lý đến ID 10000” trước khi transaction cập nhật các bản ghi đến ID đó commit thành công. Nếu checkpoint đi trước dữ liệu, khi resume hệ thống có thể bỏ qua bản ghi chưa commit. Nếu checkpoint đi sau dữ liệu mà không có idempotency, khi resume có thể xử lý lại và tạo side effect trùng.

Với mỗi batch, hãy thống nhất:

1. Chọn phạm vi batch ổn định.
2. Xử lý dữ liệu trong transaction hoặc cơ chế commit đã xác định.
3. Xác nhận kết quả commit.
4. Ghi checkpoint tương ứng với phần đã commit.
5. Chạy validation của batch.
6. Chỉ chuyển sang batch tiếp theo khi guardrail đạt.

Nếu dữ liệu được ghi ở database và checkpoint ở một hệ thống khác, hai thao tác có thể không atomic. Cần thiết kế idempotency, transaction outbox, trạng thái batch hoặc reconciliation để xử lý crash giữa hai bước.

## 6. Thiết lập baseline và phép kiểm tra trước thay đổi

Baseline là tập dữ liệu đo được trước thay đổi để so sánh với kết quả sau đó. Baseline không chỉ là row count; cần chọn chỉ số phản ánh đúng invariant và hành vi nghiệp vụ.

### 6.1. Baseline kỹ thuật

- Row count theo bảng, partition hoặc phạm vi predicate.
- Min/max key, sequence và timestamp.
- Count theo trạng thái hoặc loại bản ghi.
- Checksum/hash theo partition hoặc key range nếu phù hợp.
- Null count, duplicate count, orphan reference và constraint violations.
- Replication lag, CDC/event offset và consumer lag.
- Database size, index size, WAL/binlog growth và free storage.
- Query latency, lock wait, connection usage và CPU/IO baseline.

### 6.2. Baseline nghiệp vụ

- Tổng số giao dịch theo trạng thái và khoảng thời gian.
- Tổng tiền theo currency, không gộp sai đơn vị.
- Số lượng đơn hàng, reservation hoặc payment reference.
- Số lượng entity đang ở trạng thái chuyển tiếp.
- Quan hệ giữa các bản ghi theo business invariant.
- Kết quả reconciliation với hệ thống nguồn/đối tác.

Không chỉ dùng checksum tổng nếu thứ tự bản ghi hoặc encoding khác nhau. Chọn canonicalization, partitioning và thuật toán phù hợp. Với dữ liệu nhạy cảm, không export bản ghi đầy đủ chỉ để tính baseline nếu có thể dùng aggregate hoặc hash có kiểm soát.

### 6.3. Precondition và expected result

Trước khi chạy, định nghĩa điều kiện phải đúng, ví dụ:

- Nguồn chuẩn và owner đã xác nhận.
- Không có migration khác đang chạy trên cùng dataset.
- Số bản ghi đủ điều kiện nằm trong khoảng đã ước tính.
- Không có transaction hoặc job quan trọng xung đột.
- Backup/restore evidence còn hợp lệ.
- Disk headroom và transaction log capacity đủ.
- Replication/consumer lag dưới ngưỡng cho phép.
- Script checksum/version trùng bản đã review.
- Dry-run output và expected row count đã được phê duyệt.

Precondition sai nghĩa là chưa được bắt đầu. Không sửa số liệu kỳ vọng để khớp kết quả thực tế nếu chưa hiểu nguyên nhân chênh lệch.

## 7. Dry-run và rehearsal

Dry-run giúp kiểm tra phạm vi và tác động dự kiến mà không commit thay đổi nghiệp vụ. Tùy công cụ, dry-run có thể chỉ parse/validate, tính số bản ghi hoặc mô phỏng execution plan; cần hiểu rõ nó chứng minh điều gì và không chứng minh điều gì.

### 7.1. Các bước dry-run

1. Chạy truy vấn chọn dữ liệu bằng cùng predicate dự kiến.
2. Đếm và phân nhóm số bản ghi theo trạng thái/partition.
3. Lấy mẫu có kiểm soát để review giá trị trước/sau dự kiến.
4. Kiểm tra constraint, uniqueness và quan hệ tham chiếu.
5. Đánh giá execution plan, lock, scan và tài nguyên.
6. Chạy script trên clone hoặc staging có dữ liệu tương đương khi phù hợp.
7. So sánh số liệu thực tế với expected range.
8. Lưu script version, checksum, output và reviewer approval.

### 7.2. Giới hạn của dry-run

Dry-run có thể không tái hiện concurrency, dữ liệu mới phát sinh, lock contention, replication lag hoặc hành vi trigger/CDC ở production. Một transaction rollback sau khi chạy thử cũng có thể vẫn tạo side effect ngoài database như gọi service, gửi message hoặc ghi audit bên ngoài. Hãy kiểm tra trigger, stored procedure và integration trước khi dùng transaction rollback như một dry-run.

### 7.3. Rehearsal trên bản sao

Clone/restore vào môi trường cô lập giúp đánh giá thời gian, số lượng, lock và logic trên dữ liệu gần production. Cần:

- Mask/tokenize dữ liệu nhạy cảm theo chính sách.
- Tách network và credential để tránh ghi ngược production.
- Tắt email, payment, webhook và side effect thật hoặc chuyển sang sandbox.
- Dùng cùng phiên bản engine/tool và cấu hình gần tương đương.
- Ghi rõ khác biệt về dung lượng, index, traffic, concurrency và quyền.
- Xóa hoặc giữ clone theo retention và access policy đã duyệt.

## 8. Điều kiện dừng (stop criteria)

Stop criteria là các điều kiện định trước buộc người thực hiện phải dừng hoặc tạm dừng thay đổi. Chúng phải đo được, có nguồn dữ liệu, người có quyền quyết định và hành động tiếp theo. Không nên chờ đến khi toàn bộ hệ thống hỏng mới dừng.

### 8.1. Nhóm điều kiện dừng trước khi bắt đầu

Không bắt đầu nếu một trong các điều kiện sau chưa đạt:

- Không xác định được nguồn chuẩn, owner hoặc người phê duyệt.
- Không có bản sao phù hợp hoặc không xác minh được restore/decrypt path.
- Backup thiếu log cần thiết, checksum/manifest lỗi hoặc restore test không đạt.
- Phạm vi predicate, row count hoặc expected result chưa được review.
- Script/config checksum khác bản đã phê duyệt.
- Không có checkpoint, stop criteria hoặc recovery procedure.
- Thiếu quyền hợp lệ, audit hoặc separation of duties theo chính sách.
- Có migration/job xung đột hoặc lock/transaction chưa được xử lý.
- Dung lượng, replication lag hoặc dependency headroom không đủ.
- Không còn đủ thời gian trong change window để chạy, xác minh và phục hồi.

### 8.2. Nhóm điều kiện dừng trong khi chạy

Các ngưỡng phải được xác định từ baseline và SLO của dịch vụ. Ví dụ:

| Nhóm | Stop signal | Hành động ngay |
|---|---|---|
| Phạm vi dữ liệu | Row count/affected key vượt giới hạn đã duyệt hoặc predicate trả tập bất thường. | Dừng batch, giữ checkpoint và không mở rộng phạm vi. |
| Tính đúng đắn | Invariant, checksum hoặc validation sai ngoài tolerance. | Dừng, cô lập kết quả và đối soát trước khi tiếp tục. |
| Lỗi thực thi | Error rate, deadlock, retry hoặc failed row vượt ngưỡng. | Pause/abort theo transaction boundary; lưu lỗi và batch ID. |
| Hiệu năng | Latency, lock wait, CPU/IO hoặc connection saturation ảnh hưởng SLO. | Giảm tốc, pause hoặc dừng; bảo vệ traffic người dùng. |
| Tài nguyên | Disk, WAL/binlog, temp space hoặc queue tiến gần hard limit. | Dừng trước khi hết tài nguyên; xử lý capacity an toàn. |
| Đồng bộ | Replication/CDC/consumer lag vượt ngưỡng hoặc sequence gap. | Pause producer/change và xác minh log/offset. |
| Nghiệp vụ | Tổng giao dịch, trạng thái hoặc reconciliation lệch ngoài tolerance. | Dừng và yêu cầu owner nghiệp vụ đánh giá. |
| Bảo mật | Phát hiện truy cập bất thường, lộ secret hoặc principal ngoài dự kiến. | Dừng, bảo toàn audit và kích hoạt security process. |
| Thời gian | Vượt thời gian tối đa hoặc không còn đủ thời gian xác minh/rollback. | Không mở batch mới; chuyển sang trạng thái an toàn. |
| Quan sát | Mất metrics/log/checkpoint khiến không biết trạng thái thực. | Tạm dừng đến khi khả năng quan sát được khôi phục. |

### 8.3. Stop threshold phải cụ thể

Không ghi “dừng nếu latency cao” hoặc “dừng khi có lỗi”. Hãy ghi:

- Tín hiệu và metric/query dùng để đo.
- Scope: service, route, database, table, tenant hoặc batch.
- Ngưỡng và thời gian duy trì, nếu cần.
- Baseline và SLO liên quan.
- Ai nhận cảnh báo và ai có quyền dừng.
- Hành động sau khi dừng: pause, cancel, rollback, isolate hoặc escalate.
- Điều kiện để được phép resume.

Ví dụ minh họa: “Tạm dừng batch nếu p95 latency của Checkout API vượt 800 ms liên tục 5 phút hoặc replication lag vượt 60 giây; người trực database xác nhận trạng thái transaction trước khi resume.” Đây không phải ngưỡng mặc định cho mọi dịch vụ.

### 8.4. Hard stop và soft pause

- **Soft pause:** tạm ngừng nhận batch mới, để transaction hiện tại hoàn tất an toàn hoặc chờ dependency phục hồi.
- **Hard stop:** ngừng tiến trình ngay theo cơ chế an toàn khi tiếp tục có thể làm hỏng dữ liệu, vượt quyền hoặc gây tác động nghiêm trọng.

Không gửi kill process một cách tùy tiện nếu không biết transaction, checkpoint hoặc side effect đang ở trạng thái nào. Runbook cần phân biệt dừng scheduler, pause consumer, cancel query, rollback transaction và terminate process.

## 9. Chọn cách phục hồi: rollback, restore hay forward-fix

Không phải mọi thay đổi dữ liệu đều có thể đảo ngược bằng một câu lệnh `ROLLBACK`. Cần chọn recovery strategy trước khi chạy.

| Chiến lược | Khi phù hợp | Giới hạn |
|---|---|---|
| Transaction rollback | Thay đổi còn trong transaction chưa commit và database hỗ trợ rollback cho thao tác đó. | Không đảo ngược side effect ngoài transaction hoặc dữ liệu đã commit. |
| Application/script rollback | Có script bù hoặc migration down đã được kiểm thử. | Down migration có thể mất dữ liệu mới hoặc không đảo ngược semantics. |
| Restore từ backup/snapshot | Cần quay cả dataset/database về một điểm trước thay đổi. | Có thể ghi đè giao dịch hợp lệ phát sinh sau điểm backup; cần kế hoạch capture/replay. |
| Point-in-time recovery | Cần khôi phục đến mốc transaction cụ thể. | Phụ thuộc backup và log chain liên tục, key và thời gian chính xác. |
| Forward-fix | Dữ liệu đã commit hoặc tiếp tục phục vụ yêu cầu giữ giao dịch mới. | Cần script sửa tiếp, review và kiểm tra invariant. |
| Compensation | Side effect nghiệp vụ đã xảy ra và cần giao dịch bù. | Không phải lúc nào cũng khôi phục trạng thái lịch sử y hệt. |
| Rebuild/replay | Projection/cache có thể tái tạo từ nguồn chuẩn hoặc event log. | Cần replay window, idempotency, throughput và schema tương thích. |

### 9.1. Khi restore có thể làm mất dữ liệu mới

Giả sử backup được tạo lúc 01:00, thay đổi dữ liệu bắt đầu lúc 02:00 và đến 02:30 mới phát hiện lỗi. Restore toàn bộ database về 01:00 có thể làm mất các giao dịch hợp lệ từ 01:00 đến 02:30. Trước khi chọn restore, cần xác định cách bảo toàn và replay các giao dịch hợp lệ, hoặc chọn PITR đến điểm phù hợp rồi áp dụng lại phần cần thiết.

### 9.2. Rollback migration không luôn an toàn

Một migration đổi schema hoặc chuyển đổi giá trị có thể không đảo ngược được nếu đã loại bỏ thông tin cũ. Với thay đổi lớn, ưu tiên chiến lược expand-and-contract:

1. Thêm schema mới tương thích với ứng dụng cũ.
2. Deploy ứng dụng có thể đọc/ghi theo cách tương thích.
3. Backfill theo batch có checkpoint.
4. Xác minh dữ liệu mới và chuyển read path.
5. Theo dõi trong thời gian overlap.
6. Chỉ loại bỏ schema cũ sau khi consumer đã chuyển và có phê duyệt.

Khi cần dừng giữa chừng, có thể giữ schema mở rộng và tiếp tục phục vụ bằng phiên bản tương thích, thay vì cố gắng đảo ngược một migration không an toàn.

## 10. Thực hiện thay đổi theo batch có checkpoint

Với dữ liệu lớn, chia thành batch nhỏ giúp giới hạn transaction, thời gian lock và phạm vi ảnh hưởng. Tuy nhiên, batch size phải được chọn dựa trên engine, index, workload và kết quả rehearsal.

### 10.1. Chọn batch boundary

Có thể chia theo:

- Primary key range ổn định.
- Partition hoặc tenant.
- Thời gian tạo/cập nhật.
- Event offset/sequence.
- Nhóm nghiệp vụ có thể xử lý độc lập.

Tránh chia theo offset pagination nếu dữ liệu thay đổi đồng thời làm bản ghi dịch chuyển giữa các trang. Ưu tiên keyset/range hoặc snapshot-consistent selection khi phù hợp.

### 10.2. Quy trình cho mỗi batch

1. Đọc checkpoint trước và xác định key range tiếp theo.
2. Kiểm tra precondition, lock và số bản ghi đủ điều kiện.
3. Ghi batch ID và trạng thái `running`.
4. Thực hiện thay đổi trong transaction hoặc cơ chế commit đã thiết kế.
5. Ghi nhận số bản ghi cập nhật, bỏ qua và lỗi.
6. Commit thành công rồi mới ghi checkpoint đã hoàn tất.
7. Chạy validation/invariant và cập nhật metrics.
8. So sánh stop criteria; nếu đạt mới bắt đầu batch tiếp.

Nếu batch thất bại, không đánh dấu hoàn tất. Cần xác định transaction đã rollback, commit một phần hay side effect đã xảy ra trước khi quyết định retry.

### 10.3. Idempotency và resume

Một batch có thể được chạy lại sau crash nếu thao tác idempotent hoặc có cơ chế deduplication. Ví dụ, cập nhật một field về giá trị xác định dựa trên predicate ổn định có thể idempotent hơn thao tác cộng dồn. Tuy nhiên, trigger, event phát ra hoặc gọi API bên ngoài vẫn có thể tạo side effect lặp.

Checkpoint nên lưu batch ID và trạng thái commit; khi resume, đọc lại dữ liệu thực tế và đối chiếu checkpoint thay vì tin mù quáng vào file trạng thái. Nếu không chắc batch trước đã commit hay chưa, cần reconciliation trước khi chạy lại.

### 10.4. Ví dụ cập nhật theo batch

Ví dụ giả định cần chuẩn hóa trạng thái của các đơn hàng cũ đã được owner xác nhận. Đây là minh họa về quy trình, không phải script production dùng ngay.

```sql
-- 1. Precheck: đếm đúng phạm vi trước khi thay đổi
SELECT COUNT(*) AS eligible_rows
FROM orders
WHERE status = 'PENDING'
  AND created_at < :cutoff_time;

-- 2. Chọn một batch bằng key range ổn định
SELECT id
FROM orders
WHERE (:last_committed_id IS NULL OR id > :last_committed_id)
  AND id <= :batch_end_id
  AND status = 'PENDING'
  AND created_at < :cutoff_time
ORDER BY id;

-- 3. Trong transaction của batch, kiểm tra số row tác động
BEGIN;

UPDATE orders
SET status = 'EXPIRED',
    version = version + 1
WHERE (:last_committed_id IS NULL OR id > :last_committed_id)
  AND id <= :batch_end_id
  AND status = 'PENDING'
  AND created_at < :cutoff_time;

-- 4. So sánh affected row count với expected range trước khi COMMIT.
-- Nếu không khớp: ROLLBACK và điều tra.
-- Nếu khớp và invariant đạt: COMMIT, sau đó ghi checkpoint batch.
```

SQL transaction và cú pháp bind parameter tùy database. Với bảng lớn, transaction kéo dài có thể tạo lock, WAL và replication lag; cần thử nghiệm, chia nhỏ batch và có stop threshold. Không đưa giá trị thật hoặc chạy câu lệnh production nếu chưa có change approval và review.

## 11. Kiểm soát đồng thời trong lúc thay đổi

Dữ liệu production thường vẫn được ứng dụng và job khác cập nhật. Nếu không kiểm soát concurrency, baseline có thể thay đổi giữa lúc đếm và lúc update, khiến phạm vi không còn như đã review.

Các cách kiểm soát:

- **Maintenance/quiesce:** tạm dừng luồng ghi hoặc đưa dịch vụ vào chế độ hạn chế trong thời gian ngắn.
- **Application lock/advisory lock:** ngăn các migration hoặc job xung đột chạy đồng thời.
- **Optimistic concurrency:** update theo version/updated_at và kiểm tra số row bị conflict.
- **Row/table lock:** dùng khi cần bảo đảm transaction boundary, nhưng đánh giá lock duration và blocking.
- **Dual-write/CDC:** ghi đồng thời sang nguồn mới và đối chiếu trong migration, cần quản lý drift.
- **Snapshot isolation/consistent read:** chọn tập dữ liệu theo một snapshot logic khi engine hỗ trợ.

Không nên khóa toàn bảng hoặc dừng toàn bộ traffic nếu không cần thiết. Cần chọn cơ chế theo engine và mục tiêu, đánh giá deadlock, lock timeout, replication và ảnh hưởng đến SLO.

## 12. Giám sát trong quá trình thay đổi

Trong khi chạy, dashboard hoặc change console cần hiển thị tiến độ và sức khỏe hệ thống. Không chỉ theo dõi log của script.

Các tín hiệu nên theo dõi:

- Batch ID, checkpoint, watermark và phần trăm hoàn tất.
- Rows scanned, eligible, updated, skipped, failed và retry.
- Transaction duration, lock wait, deadlock và rollback.
- Query latency, CPU, memory, IOPS, disk, WAL/binlog và free space.
- Replication lag, CDC offset, consumer lag và queue age.
- SLI/SLO của API hoặc hành trình người dùng bị ảnh hưởng.
- Data invariant, checksum, row count và reconciliation result.
- Access/audit event và thay đổi principal/policy bất thường.

Metric cần có scope hợp lý; tránh label cardinality quá cao như từng record ID. Dùng log có batch ID và trace/sampling để điều tra chi tiết. Nếu mất telemetry hoặc checkpoint, áp dụng stop criteria tương ứng vì nhóm không còn khả năng xác định trạng thái an toàn.

## 13. Quy trình chuẩn bị và thực hiện thay đổi

### Bước 1: Đề xuất và xác định owner

Ghi mục tiêu nghiệp vụ, data owner, service owner, người thực hiện, reviewer và decision owner. Xác nhận nguồn chuẩn và quyền phê duyệt.

### Bước 2: Chốt phạm vi và blast radius

Liệt kê dataset, predicate, key range, số bản ghi dự kiến, consumer và side effect. Ghi rõ phần nào không thuộc phạm vi.

### Bước 3: Chọn recovery strategy

Chọn backup/snapshot/PITR hoặc copy phù hợp; xác minh restore, key, quyền, dung lượng và RPO/RTO. Quyết định rollback, restore, forward-fix hay compensation.

### Bước 4: Ghi baseline và checkpoint design

Thu thập row count, checksum, aggregate nghiệp vụ, version, LSN/offset hoặc watermark. Thiết kế checkpoint bền vững, transaction boundary và resume semantics.

### Bước 5: Định nghĩa precondition và stop criteria

Chốt ngưỡng phạm vi, integrity, error, latency, lock, capacity, replication lag, thời gian và security. Chỉ định ai có quyền pause/abort và điều kiện resume.

### Bước 6: Dry-run và rehearsal

Review script/version/checksum, chạy precheck, execution plan, clone rehearsal và validation. So sánh expected với actual; giải quyết mọi chênh lệch.

### Bước 7: Phê duyệt và chuẩn bị change window

Xác nhận approval, lịch, thông báo, on-call, dependency owner, quyền truy cập, audit và kênh điều phối. Bảo đảm còn đủ thời gian để verify và recover.

### Bước 8: Thực hiện theo batch

Chạy batch nhỏ đầu tiên, quan sát checkpoint và guardrail. Mở rộng từng bước nếu đạt; dừng ngay khi stop criteria kích hoạt.

### Bước 9: Xác minh kết quả và đối soát

Kiểm tra row count, invariant, checksum/aggregate, trạng thái consumer và hành trình người dùng. Xác định mọi bản sao/projection cần replay hoặc rebuild.

### Bước 10: Đóng thay đổi và bàn giao

Ghi kết quả, checkpoint cuối, backup reference, lỗi/ngoại lệ, owner và trạng thái recovery. Cập nhật runbook, inventory và bằng chứng ORR liên quan.

## 14. Bằng chứng cần lưu trong hồ sơ ORR/change record

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Change scope | Change record, predicate, dataset, owner và blast radius. | Phạm vi cụ thể, được phê duyệt và có thể truy vết. |
| Recovery copy | Backup/snapshot/PITR ID, timestamp, location, key và retention. | Có điểm khôi phục phù hợp với thay đổi. |
| Restore readiness | Restore test, checksum, database consistency và RPO/RTO. | Bản sao thực sự có thể khôi phục. |
| Baseline | Row count, aggregate, invariant, version/offset và timestamp. | Có dữ liệu gốc để so sánh. |
| Checkpoint design | Batch key range, commit boundary, checkpoint schema và resume procedure. | Tiến độ có thể xác định sau crash/dừng. |
| Dry-run/rehearsal | Script version/hash, output, execution plan và test result. | Tập bản ghi và tác động đã được xem xét. |
| Stop criteria | Ngưỡng, metric source, owner và hành động. | Điều kiện dừng đo được và có người chịu trách nhiệm. |
| Concurrency control | Lock/quiesce/version strategy và conflict handling. | Không có thay đổi đồng thời ngoài kiểm soát. |
| Execution record | Batch ID, thời gian, row count, errors, checkpoint và identity. | Có thể truy vết từng bước thực thi. |
| Validation/reconciliation | Integrity, checksum, aggregate, consumer lag và business result. | Dữ liệu sau thay đổi đúng và đồng bộ. |
| Recovery decision | Rollback/restore/forward-fix/compensation plan và approval. | Nhóm biết xử lý khi thất bại. |
| Handover | Runbook, owner, exceptions, final state và review. | Người trực tiếp theo có đủ thông tin. |

Evidence cần ghi thời điểm, timezone, environment, database/cluster, dataset, change ID, script checksum, người thực hiện và reviewer. Không đưa dữ liệu cá nhân hoặc secret vào log/ticket nếu không cần thiết; dùng aggregate, sample đã masking và link có kiểm soát.

### 14.1. Mẫu change safety record

```yaml
data_change:
  change_id: CHG-DATA-007
  service: order-service
  environment: production
  dataset: orders
  owner: commerce-data-owner
  operator: data-migration-role
  scope:
    predicate_id: pending_orders_before_cutoff
    expected_rows_min: 9000
    expected_rows_max: 11000
  recovery:
    backup_id: backup-orders-before-change
    recovery_point: "2026-12-01T01:00:00Z"
    restore_test_reference: "evidence/restore-test-2026-11"
  checkpoint:
    strategy: primary_key_range
    last_committed_id: null
    batch_size_target: 500
  stop_criteria:
    max_failed_rows: 0
    max_replication_lag_seconds: 60
    max_execution_minutes: 90
    stop_owner: database-on-call
  script:
    version: "migration-7.2"
    sha256: "approved-script-checksum"
  approval:
    change_review: approved
    data_owner: approved
  status: prepared
```

Đây là mẫu minh họa, không phải cấu hình chạy được ngay. Expected row range, batch size, lag và thời gian phải dựa trên rehearsal và SLO thực tế. Không ghi secret hoặc dữ liệu record vào mẫu.

## 15. Ví dụ xuyên suốt: chuẩn hóa trạng thái đơn hàng

Giả sử nhóm cần chuyển các đơn hàng `PENDING` quá thời hạn sang `EXPIRED` theo một quy tắc nghiệp vụ đã được data owner phê duyệt. Thao tác ảnh hưởng đến Order Service database, Order History projection, Fulfillment consumer và báo cáo.

### 15.1. Phạm vi và precheck

Nhóm xác định:

- Order Service là nguồn chuẩn cho `order_status`.
- Predicate gồm trạng thái `PENDING` và thời điểm tạo trước cutoff đã duyệt.
- Đơn đang có payment authorization hoặc fulfillment workflow cần được loại trừ theo quy tắc nghiệp vụ.
- Expected row count được tính trước và phân nhóm theo ngày/tenant.
- Consumer nhận event thay đổi trạng thái phải xử lý duplicate theo event ID.
- Có migration/job khác hoặc tác vụ vận hành nào ghi vào cùng tập dữ liệu hay không.

### 15.2. Bản sao và checkpoint

Nhóm tạo database-native backup hoặc PITR marker theo policy, ghi backup ID, transaction position và key reference. Restore test gần nhất được xem xét; nếu schema hoặc key đã thay đổi từ lần thử, cần kiểm tra bổ sung. Baseline lưu count theo trạng thái, aggregate đơn hàng và checksum theo partition phù hợp.

Batch chia theo primary key range. Mỗi batch có ID, expected count, affected count, commit status, last committed ID và validation result. Event phát ra được ghi kèm idempotency key/outbox record để consumer không xử lý side effect trùng.

### 15.3. Stop criteria

- Dừng trước khi chạy nếu expected row count ngoài range đã duyệt.
- Dừng nếu phát hiện đơn có payment/fulfillment state không phù hợp predicate.
- Pause nếu p95 Checkout API vượt guardrail hoặc database lock wait tăng bất thường.
- Dừng nếu replication/consumer lag vượt ngưỡng đã thống nhất.
- Dừng nếu affected row count khác expected và chưa giải thích được.
- Không resume khi checkpoint không khớp trạng thái commit thực tế.

### 15.4. Xác minh sau mỗi batch

Đối chiếu số đơn đã chuyển, số đơn còn đủ điều kiện, số event phát ra, trạng thái consumer và các invariant. Kiểm tra một nhóm record đã masking theo sample plan. Nếu projection chậm nhưng vẫn trong freshness objective, theo dõi đến khi hội tụ; nếu vượt ngưỡng, dừng mở rộng và xử lý consumer lag.

### 15.5. Nếu phải dừng giữa chừng

Giữ lại batch ID và checkpoint cuối đã commit. Không chạy lại batch đang ở trạng thái không xác định. Xác định transaction đã commit hay rollback, kiểm tra outbox/event và consumer state, rồi quyết định resume, compensation hoặc forward-fix. Restore toàn bộ database chỉ được chọn sau khi đánh giá giao dịch hợp lệ phát sinh sau backup point và kế hoạch replay.

## 16. Các lỗi thường gặp

**Chỉ kiểm tra backup job success.** Cần xác minh backup ID, log chain, key, restore path và integrity.

**Snapshot đang chạy được coi là application-consistent.** Snapshot có thể chỉ crash-consistent; phải kiểm tra database/application quiesce hoặc native backup mechanism.

**Chọn backup gần nhất mà không kiểm tra log chain.** PITR có thể thiếu segment hoặc không khôi phục đến đúng điểm. Ghi rõ transaction position và chain validity.

**Không ghi baseline trước thay đổi.** Sau khi chạy không có số liệu đáng tin để xác định sai lệch. Ghi count, aggregate và invariant phù hợp.

**Checkpoint được ghi trước commit.** Resume có thể bỏ qua dữ liệu chưa commit. Ghi checkpoint gắn với commit boundary.

**Batch không idempotent.** Retry sau crash có thể tạo duplicate hoặc side effect lặp. Thiết kế idempotency và reconciliation.

**Stop criteria mơ hồ.** “Nếu hệ thống chậm thì dừng” không chỉ ra metric, threshold hay người quyết định. Định nghĩa cụ thể trước change window.

**Không đủ thời gian phục hồi.** Nhóm dùng hết change window để chạy migration và không còn thời gian verify/restore. Phải dành riêng recovery buffer.

**Restore toàn bộ mà không giữ giao dịch mới.** Có thể mất dữ liệu hợp lệ phát sinh sau recovery point. Cần PITR, capture/replay hoặc forward-fix.

**Sửa projection thay vì nguồn chuẩn.** Dữ liệu bị ghi đè hoặc lineage lệch. Sửa nguồn/pipeline và rebuild theo quy trình.

**Không tính side effect ngoài database.** Rollback transaction không thu hồi email, payment hoặc webhook đã gửi. Cần outbox, idempotency hoặc compensation.

**Không kiểm tra consumer và replica sau thay đổi.** Dữ liệu nguồn đúng nhưng read model/event pipeline vẫn lag hoặc sai. Đưa consumer lag và reconciliation vào validation.

## 17. Checklist thực hành trước ORR

- [ ] Change record xác định dataset, predicate, trạng thái trước/sau, owner và blast radius.
- [ ] Nguồn chuẩn, write authority và consumer liên quan đã được xác nhận.
- [ ] Loại thay đổi, side effect và rủi ro concurrency đã được phân loại.
- [ ] Bản sao phù hợp được tạo và ghi nhận ID, thời điểm, scope, key và retention.
- [ ] Backup/PITR chain được xác minh; restore/decrypt path và quyền truy cập còn hoạt động.
- [ ] Khi cần, restore rehearsal đã kiểm tra integrity, consistency và ứng dụng.
- [ ] Baseline kỹ thuật và nghiệp vụ có thể đối chiếu sau thay đổi.
- [ ] Checkpoint có ID, transaction boundary, watermark/batch range và trạng thái commit.
- [ ] Resume semantics, idempotency và cách xử lý batch không xác định đã rõ.
- [ ] Dry-run/rehearsal đã kiểm tra predicate, row count, execution plan và compatibility.
- [ ] Precondition được xác định và tất cả gate trước chạy đều đạt.
- [ ] Stop criteria có metric, threshold, scope, owner và hành động sau khi dừng.
- [ ] Có phân biệt soft pause, hard stop, transaction rollback và process termination.
- [ ] Recovery strategy xác định rõ rollback, restore, PITR, forward-fix hoặc compensation.
- [ ] Có thời gian dự phòng cho validation và recovery trong change window.
- [ ] Batch size, lock/concurrency và tài nguyên được thử trong điều kiện phù hợp.
- [ ] Dashboard theo dõi checkpoint, error, lock, latency, lag, capacity và business invariant.
- [ ] Runbook nêu cách dừng, xác định trạng thái commit, resume và escalate.
- [ ] Evidence có nguồn, timestamp, environment, script checksum, owner và reviewer.
- [ ] Kết quả sau thay đổi được đối soát với baseline và consumer quan trọng.

Một thay đổi dữ liệu chỉ nên bắt đầu khi nhóm có bản sao phù hợp, biết cách xác minh và phục hồi, có checkpoint gắn với trạng thái commit, cùng stop criteria đo được. Trong lúc thực hiện, mỗi batch cần được kiểm tra trước khi mở rộng; nếu tín hiệu an toàn không còn đạt hoặc không thể xác định trạng thái dữ liệu, nhóm phải dừng theo runbook. Cách chuẩn bị này giúp thay đổi có thể truy vết, giới hạn blast radius và hỗ trợ người trực đưa ra quyết định phục hồi dựa trên bằng chứng.
