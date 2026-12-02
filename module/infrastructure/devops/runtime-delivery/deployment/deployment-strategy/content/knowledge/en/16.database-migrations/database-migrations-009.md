# Xử lý migration lỗi hoặc chỉ hoàn tất một phần

Database migration có thể thất bại trước khi bắt đầu, dừng giữa chừng hoặc báo lỗi sau khi một phần thay đổi đã được áp dụng. Trong những trường hợp đó, việc chạy lại nguyên lệnh migration hoặc rollback ứng dụng ngay lập tức có thể làm tình hình phức tạp hơn: một số cột đã được tạo, dữ liệu chỉ được backfill một phần, index còn ở trạng thái không hợp lệ, hoặc bảng lịch sử migration chưa phản ánh đúng trạng thái thực tế.

Bài học này thuộc chương **Di chuyển cơ sở dữ liệu** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung hướng dẫn nhận diện migration thất bại hoặc chạy dở, xác định database đang ở trạng thái nào, chọn giữa tiếp tục, sửa rồi chạy lại, migration bù hoặc phục hồi, và tổ chức quy trình an toàn trên Kubernetes hoặc cloud.

## 1. Vì sao migration có thể chỉ hoàn tất một phần?

Migration thường gồm nhiều thao tác: tạo cấu trúc, thêm constraint, chuyển dữ liệu, tạo index, cập nhật metadata và ghi nhận phiên bản đã áp dụng. Một lỗi ở giữa chuỗi không có nghĩa mọi thao tác trước đó đều tự động được hoàn tác.

Các nguyên nhân phổ biến:

- **Lỗi SQL hoặc schema:** câu lệnh sai, kiểu dữ liệu không hợp lệ, constraint vi phạm hoặc object đã tồn tại.
- **Timeout hoặc mất kết nối:** client mất kết nối trong khi database có thể vẫn đang chạy câu lệnh hoặc đã commit.
- **Thiếu tài nguyên:** hết dung lượng, disk I/O cao, transaction log/WAL tăng, lock timeout hoặc thiếu memory.
- **Lock contention:** migration chờ khóa lâu, bị hủy hoặc chặn các request production.
- **DDL không transactional:** một số thao tác DDL tự commit hoặc không thể chạy trong transaction, nên các bước trước có thể đã tồn tại.
- **Backfill bị gián đoạn:** job xử lý theo batch dừng sau một số batch; một phần bản ghi đã được chuyển.
- **Pod/Job bị terminate:** node drain, rollout, OOMKilled, eviction hoặc deadline của Job kết thúc process.
- **Migration chạy đồng thời:** nhiều replica hoặc pipeline cùng cố áp dụng một migration.
- **Lỗi ghi migration history:** thay đổi database đã commit nhưng công cụ không ghi được trạng thái migration, hoặc ngược lại.

Điều cần nhớ là **trạng thái của database và trạng thái trong migration ledger có thể không giống nhau**. Ledger là bằng chứng về những gì công cụ cho rằng đã áp dụng; nó không thay thế việc kiểm tra schema và dữ liệu thực tế.

## 2. Phân biệt các trạng thái thất bại

Trước khi sửa, xác định migration dừng ở giai đoạn nào. Cách xử lý phụ thuộc vào trạng thái thực tế.

| Trạng thái | Dấu hiệu | Rủi ro chính | Hướng xử lý ban đầu |
| --- | --- | --- | --- |
| Chưa bắt đầu | Không có object/data change; ledger chưa ghi | Thấp hơn, nhưng cần xác minh không có câu lệnh đang chạy | Sửa nguyên nhân rồi chạy lại theo quy trình |
| Đang chạy | Session/transaction hoặc DDL vẫn hoạt động | Có thể gây lock, tải hoặc ghi dữ liệu tiếp tục | Xác định process, lock và tác động trước khi can thiệp |
| Thất bại trong transaction đã rollback | Database xác nhận transaction rollback; không có thay đổi bên trong transaction | Có thể còn tác động ngoài transaction hoặc bước trước đó | Xác minh toàn bộ migration, rồi sửa và chạy lại |
| DDL đã áp dụng một phần | Một số bảng/cột/index đã tồn tại | Chạy lại có thể lỗi object exists hoặc tạo cấu trúc sai | Đối chiếu từng object với trạng thái mong muốn |
| Backfill một phần | Một số bản ghi đã được chuyển | Chạy lại có thể bỏ sót hoặc ghi đè dữ liệu mới | Xác định checkpoint, tính idempotency và đối soát |
| Data change đã commit nhưng ledger chưa ghi | Schema/data đã đổi, migration history chưa cập nhật | Công cụ có thể chạy lại migration lần nữa | Không đánh dấu thủ công trước khi xác minh tác động |
| Ledger đã ghi nhưng bước sau thất bại | Công cụ báo migration hoàn tất dù workflow tổng thể chưa xong | Các bước phụ có thể bị bỏ qua | Kiểm tra chính xác ranh giới commit và bước nào nằm ngoài migration |
| Không rõ trạng thái | Client timeout/mất kết nối, không biết server đã commit chưa | Retry mù có thể nhân đôi hoặc phá hủy dữ liệu | Đóng băng rollout, đọc trạng thái database và ledger trước |

Một lần chạy lệnh trả về exit code khác 0 không đủ để kết luận database không thay đổi. Ngược lại, một migration tool báo “applied” cũng không chứng minh backfill, consumer hoặc tác vụ hậu migration đã hoàn tất nếu chúng được quản lý riêng.

## 3. Dừng mở rộng và bảo toàn bằng chứng

Khi phát hiện migration lỗi, việc đầu tiên là ngăn tình trạng trở nên tệ hơn. Không vội xóa Pod, sửa ledger hoặc chạy lại migration trước khi hiểu database đang làm gì.

Quy trình ban đầu:

1. Pause pipeline/release đang chạy migration và ngăn các rollout tiếp theo bắt đầu migration mới.
2. Xác định migration ID, release ID, database/cluster, môi trường và thời điểm bắt đầu.
3. Xác minh không có migration runner khác đang chạy song song.
4. Kiểm tra session, transaction, lock, query đang chạy và Job/Pod thực thi.
5. Lưu log migration, lỗi SQL, thời gian, query ID, trạng thái Job và migration ledger.
6. Ghi nhận schema/data hiện tại và các metric liên quan trước khi cleanup.
7. Đánh giá tác động tới request production: lỗi ghi, latency, lock wait, queue backlog và capacity.

Không đưa secret, password hoặc connection string đầy đủ vào log sự cố. Khi cần truy vết, lưu định danh connection/user/database và thông tin an toàn theo chính sách của tổ chức.

Nếu migration vẫn chạy, xác định câu lệnh có thể hủy an toàn không. Một số DDL có thể đang giữ lock hoặc thực hiện rewrite bảng; hủy process client không phải lúc nào cũng dừng được thao tác phía database. Kiểm tra trạng thái server trước khi kết luận migration đã dừng.

## 4. Kiểm tra migration ledger và database thực tế

Migration framework thường lưu một bảng lịch sử, ví dụ `schema_migrations`, `flyway_schema_history` hoặc bảng tương tự. Tên, cột và semantics phụ thuộc công cụ. Bảng này thường ghi version, tên migration, checksum, thời gian và trạng thái áp dụng.

Các câu hỏi cần trả lời:

- Migration ID đã xuất hiện trong ledger chưa?
- Tool có ghi trạng thái bắt đầu, thành công hay checksum không?
- Có migration nào khác đã chạy sau migration lỗi không?
- Schema hiện tại có object được migration tạo ra không?
- Dữ liệu đã được backfill tới đâu?
- Có index/constraint ở trạng thái invalid/not valid không?
- Có câu lệnh hoặc transaction nào vẫn đang chạy không?
- Ledger có bị sửa thủ công hoặc bị ghi từ runner khác không?

Ví dụ truy vấn PostgreSQL để xem một số migration history đơn giản (tên bảng/cột chỉ mang tính minh họa):

```sql
SELECT version, description, installed_on, success
FROM flyway_schema_history
ORDER BY installed_rank DESC
LIMIT 20;
```

Không chạy truy vấn ví dụ này nếu dự án không dùng Flyway hoặc schema ledger khác. Trước tiên đọc cấu trúc bảng history của đúng công cụ đã dùng. Một số tool không lưu cột `success` theo cách trên; có thể dùng bảng hoặc metadata khác.

### Đối chiếu ledger với schema

Ví dụ migration được cho là thêm `orders.delivery_address`. Kiểm tra trực tiếp catalog của database để xác nhận cột có tồn tại, đúng kiểu, nullability và default như dự kiến. Với index, kiểm tra tên, cột, predicate, uniqueness và trạng thái hợp lệ. Với constraint, xác nhận constraint thực sự được enforce, không chỉ có tên trong catalog.

Không dùng riêng câu `CREATE TABLE IF NOT EXISTS` hoặc `ADD COLUMN IF NOT EXISTS` để che một trạng thái lệch. Object có thể đã tồn tại nhưng sai kiểu, sai owner, thiếu index hoặc chứa dữ liệu không đúng. Kiểm tra cấu trúc trước khi quyết định tiếp tục.

## 5. Xác định ranh giới transaction và tính chất DDL

Khả năng rollback một migration phụ thuộc database engine, loại câu lệnh và cách migration tool đóng gói transaction.

| Hệ quản trị / thao tác | Đặc điểm cần lưu ý |
| --- | --- |
| PostgreSQL DDL thông thường | Nhiều thao tác DDL có thể chạy trong transaction và rollback cùng transaction |
| PostgreSQL `CREATE INDEX CONCURRENTLY` | Không được chạy bên trong transaction block; nếu thất bại có thể để lại index invalid cần kiểm tra/xử lý |
| MySQL DDL | Nhiều câu lệnh DDL có implicit commit; không giả định có thể rollback toàn bộ migration bằng `ROLLBACK` |
| SQL Server DDL | Một số thao tác có thể transactional, nhưng phải kiểm tra loại câu lệnh, engine/version và cách tool thực thi |
| Cloud managed database | Có thể có giới hạn, lock behavior, failover hoặc maintenance semantics riêng của dịch vụ |

Đừng khái quát rằng “database hỗ trợ transaction nên migration luôn atomic”. Một migration file có thể chứa lệnh không được phép trong transaction, tool có thể cấu hình transaction per statement/per migration, hoặc workflow có nhiều migration độc lập đã commit trước khi bước sau lỗi.

### Ví dụ PostgreSQL: index concurrently bị lỗi

`CREATE INDEX CONCURRENTLY` giúp giảm mức chặn ghi trong một số tình huống, nhưng không chạy trong transaction block. Nếu câu lệnh thất bại, index có thể còn lại ở trạng thái invalid.

Kiểm tra trạng thái index bằng catalog, ví dụ:

```sql
SELECT
  indexrelid::regclass AS index_name,
  indisvalid,
  indisready
FROM pg_index
WHERE indexrelid = 'orders_customer_id_idx'::regclass;
```

Nếu index invalid, cần xác định nguyên nhân và quy trình sửa phù hợp trước khi chạy lại. Không chỉ dựa vào tên index đã tồn tại. Tùy trường hợp có thể cần drop index invalid rồi tạo lại concurrently; kiểm tra lock, dung lượng và tải trước khi thực hiện.

### Ví dụ MySQL: DDL và implicit commit

Với nhiều DDL của MySQL, transaction hiện tại có thể bị commit ngầm. Nếu một migration gồm ba DDL và câu lệnh thứ ba lỗi, hai câu lệnh đầu có thể đã được áp dụng. Việc gửi `ROLLBACK` sau đó không nhất thiết đưa schema về ban đầu.

Vì vậy, với DDL có thể commit riêng, thiết kế migration theo từng bước nhỏ, kiểm tra trạng thái sau mỗi bước và chuẩn bị migration sửa/bù. Tham khảo tài liệu đúng phiên bản MySQL/MariaDB và storage engine đang dùng trước khi dựa vào semantics cụ thể.

## 6. Phân loại nguyên nhân trước khi chọn cách khắc phục

Không phải migration lỗi nào cũng cần rollback. Phân loại nguyên nhân và mức độ thay đổi đã áp dụng để chọn hành động.

| Nguyên nhân | Ví dụ | Hướng xử lý thường phù hợp |
| --- | --- | --- |
| Lỗi cú pháp/logic rõ ràng, chưa có thay đổi | Sai tên cột, sai kiểu | Sửa migration theo quy trình, chạy lại sau khi xác nhận trạng thái sạch |
| Object tồn tại do bước trước đã thành công | Cột được tạo nhưng bước sau lỗi | Kiểm tra object; viết migration tiếp tục hoặc sửa idempotent có kiểm chứng |
| Lock timeout/deadlock | DDL chờ lock hoặc backfill va chạm | Xác định blocker, điều chỉnh thời điểm/batch/timeout và thử lại có kiểm soát |
| Hết dung lượng | Tạo index hoặc rewrite bảng không đủ disk | Giải phóng/tăng capacity theo quy trình, xác minh transaction và object dở dang |
| Backfill bị ngắt | Job xử lý một số batch rồi OOM | Tiếp tục từ checkpoint hoặc chạy lại đoạn idempotent |
| Checksum mismatch | File migration đã chạy bị sửa nội dung | Dừng; xác minh history và dùng migration sửa mới theo policy của tool |
| Schema drift | Môi trường có object khác dự kiến | So sánh schema, tìm nguồn drift và lập kế hoạch hội tụ |
| Dữ liệu vi phạm constraint | Thêm constraint thất bại do bản ghi cũ | Tìm và xử lý dữ liệu không hợp lệ trước khi validate constraint |
| Mất kết nối không rõ commit | Client timeout khi server đang thực thi | Kiểm tra transaction/session/ledger trước khi retry |

Nếu nguyên nhân là schema drift hoặc migration đã bị chỉnh sửa sau khi áp dụng ở một môi trường, không ép các môi trường khác theo một trạng thái giả định. Ghi nhận khác biệt, xác định canonical schema và tạo kế hoạch hội tụ có thể kiểm chứng.

## 7. Khi nào có thể chạy lại migration?

Chỉ chạy lại khi đã biết chính xác những gì đã được áp dụng và migration có thể tiếp tục an toàn. Có ba trường hợp thường gặp.

### Trường hợp A — Transaction đã rollback hoàn toàn

Nếu database xác nhận transaction rollback, không còn câu lệnh chạy và không có bước nào nằm ngoài transaction đã tạo thay đổi, có thể sửa nguyên nhân rồi chạy lại. Vẫn cần xác minh ledger và schema vì migration có thể gồm nhiều transaction hoặc có thao tác bên ngoài.

### Trường hợp B — Migration có checkpoint và idempotent

Backfill theo batch có thể tiếp tục nếu mỗi batch có checkpoint bền vững và thao tác lặp không tạo sai lệch. Ví dụ cập nhật các hàng chưa được chuyển, có điều kiện `WHERE migrated_at IS NULL`, hoặc ghi mapping theo khóa duy nhất. Phải xác định concurrent write có thể làm thay đổi dữ liệu nguồn trong lúc backfill không.

### Trường hợp C — Một phần DDL đã áp dụng

Không chạy lại nguyên file một cách mù quáng. So sánh từng object với trạng thái đích. Nếu cột đã đúng, có thể bỏ qua bước tạo cột nhưng phải ghi nhận có kiểm chứng; nếu cột sai kiểu hoặc constraint thiếu, cần migration sửa. Ưu tiên tạo một migration tiếp tục/repair mới theo chuẩn công cụ thay vì viết lại lịch sử đã phát hành.

Một migration idempotent không đơn giản là thêm `IF NOT EXISTS` cho mọi câu lệnh. Idempotency phải bảo đảm kết quả cuối đúng và không che giấu object lệch hoặc dữ liệu sai.

## 8. Thiết kế backfill có thể tiếp tục sau gián đoạn

Backfill lớn nên được thiết kế như một workflow có checkpoint thay vì một câu lệnh khổng lồ không thể quan sát.

Một quy trình batch thường có:

1. Khóa hoặc khoảng dữ liệu xác định cho mỗi batch.
2. Kích thước batch giới hạn theo thời gian transaction và tải database.
3. Checkpoint lưu batch cuối đã hoàn tất.
4. Điều kiện cập nhật giúp chạy lại không nhân đôi tác động.
5. Metric số hàng xử lý, số lỗi, tốc độ và lag.
6. Cơ chế pause/resume và giới hạn concurrency.
7. Truy vấn đối soát để xác nhận dữ liệu đích.

Ví dụ SQL minh họa backfill theo ID, chỉ cập nhật hàng chưa có giá trị đích:

```sql
UPDATE orders
SET delivery_address = shipping_address
WHERE id > :last_id
  AND id <= :batch_end_id
  AND delivery_address IS NULL;
```

Ứng dụng thực tế cần quản lý `last_id`/`batch_end_id` trong một checkpoint bền vững và xử lý dữ liệu được tạo mới trong khi backfill chạy. Điều kiện `IS NULL` giúp tránh ghi đè giá trị đã được cập nhật, nhưng không giải quyết mọi race condition nếu `shipping_address` có thể thay đổi đồng thời. Cần xác định nguồn dữ liệu chuẩn và chính sách đồng bộ.

### Checkpoint không thay thế đối soát

Checkpoint cho biết workflow đã đi tới đâu, không chứng minh mọi hàng trước đó đã được chuyển đúng. Có thể có hàng lỗi bị bỏ qua hoặc transaction commit nhưng checkpoint chưa được ghi. Thiết kế nên cho phép chạy lại batch an toàn và đối soát bằng truy vấn độc lập.

Ví dụ các chỉ số đối soát:

- Tổng số hàng đủ điều kiện và số hàng đã có dữ liệu đích.
- Số hàng thiếu dữ liệu hoặc có giá trị nguồn/đích khác nhau.
- Tổng tiền, số lượng và các invariant nghiệp vụ trước/sau.
- Số batch thành công, thất bại, đang retry và thời gian xử lý.
- Dữ liệu phát sinh sau mốc bắt đầu backfill.

## 9. Chọn tiếp tục, sửa, bù hay phục hồi

Sau khi kiểm tra trạng thái, chọn phương án theo mức độ thay đổi đã áp dụng.

| Phương án | Khi phù hợp | Điều kiện trước khi làm |
| --- | --- | --- |
| **Retry** | Không có thay đổi dở dang hoặc thao tác đã được chứng minh idempotent | Xác minh không có runner khác và lỗi gốc đã được xử lý |
| **Resume** | Backfill có checkpoint và có thể tiếp tục an toàn | Xác minh checkpoint, batch commit và concurrent writes |
| **Repair migration** | Một phần schema đã áp dụng, cần đưa về trạng thái đích | So sánh schema thực tế và viết bước sửa có thể kiểm chứng |
| **Compensating migration** | Cần tạo thay đổi ngược nhưng dữ liệu còn đủ để đảo | Có mapping/giá trị gốc, kiểm tra tương thích và phê duyệt |
| **Roll-forward** | Schema/data đã tiến lên và mã cũ không còn tương thích | Phát hành bản sửa tương thích với trạng thái hiện tại |
| **Restore/PITR** | Dữ liệu bị hỏng diện rộng và có mốc phục hồi phù hợp | Đánh giá RPO/RTO, backup, giao dịch hợp lệ sau mốc và kế hoạch reconcile |

Đừng chọn restore chỉ vì migration thất bại. Restore database về mốc trước có thể làm mất giao dịch hợp lệ phát sinh sau mốc đó. Đừng chọn reverse migration nếu phép chuyển đổi đã mất thông tin hoặc có ghi mới vào schema mới. Trong nhiều trường hợp, sửa tiếp và roll-forward an toàn hơn cố đưa mọi thứ về trạng thái cũ.

## 10. Bảng quyết định theo loại lỗi

| Tình huống | Việc cần kiểm tra | Quyết định thường gặp |
| --- | --- | --- |
| `ALTER TABLE ADD COLUMN` thành công, backfill thất bại | Cột có đúng kiểu/default không? Backfill đã tới batch nào? | Giữ cột, sửa/resume backfill; không cần drop cột chỉ để chạy lại |
| `CREATE INDEX CONCURRENTLY` lỗi | Index có tồn tại nhưng invalid không? | Xử lý index invalid theo quy trình rồi tạo lại |
| Thêm constraint thất bại | Có hàng vi phạm? Constraint đã được tạo `NOT VALID` chưa? | Xử lý dữ liệu, sau đó validate hoặc tạo lại theo engine |
| Backfill ghi một phần và Pod bị OOM | Batch nào commit? Có checkpoint? | Giảm batch/concurrency, resume idempotent và đối soát |
| Client timeout khi migration chạy | Database có tiếp tục câu lệnh? Transaction commit chưa? | Kiểm tra session/ledger/schema trước khi retry |
| Migration ledger ghi thành công nhưng bước phụ lỗi | Bước phụ có nằm trong migration không? | Chạy lại workflow phụ riêng; không chạy lại migration đã hoàn tất một cách mù quáng |
| Migration phá hủy dữ liệu rồi thất bại | Có snapshot/raw value/mapping? Có giao dịch mới sau đó? | Dừng ghi liên quan, đánh giá restore/PITR hoặc roll-forward |
| Hai runner chạy cùng lúc | Lock/lease và history có xung đột? | Dừng runner thừa, xác minh trạng thái và bổ sung single-runner control |

## 11. Migration lock và ngăn chạy đồng thời

Migration thường cần được thực thi bởi một runner duy nhất cho mỗi database/schema. Nếu mọi replica ứng dụng tự chạy migration khi startup, một rollout nhiều Pod có thể khiến nhiều process cùng kiểm tra và áp dụng cùng một migration.

Các biện pháp:

- Chạy migration trong một pipeline stage hoặc Kubernetes Job riêng trước khi mở rộng ứng dụng.
- Dùng migration lock/advisory lock hoặc cơ chế lease của công cụ để bảo đảm một runner hoạt động.
- Ghi nhận owner, migration ID, thời điểm bắt đầu và heartbeat nếu workflow kéo dài.
- Đặt timeout và quy trình giải phóng lock khi runner chết; không xóa lock chỉ vì đã chờ lâu.
- Xác minh lock có stale hay process vẫn đang thực thi trước khi can thiệp.
- Không để hai release pipeline khác nhau cùng chạy migration trên một schema.

Lock bảo vệ việc chạy đồng thời nhưng không tự làm migration an toàn khi thất bại. Cần cả cơ chế khóa lẫn thiết kế migration có thể quan sát và phục hồi.

## 12. Chạy migration bằng Kubernetes Job

Trong Kubernetes, nên tách migration khỏi vòng đời của từng replica ứng dụng khi cần kiểm soát thứ tự và quyền thực thi. Một Job có thể chạy migration một lần, sau đó pipeline kiểm tra kết quả trước khi cập nhật Deployment.

Ví dụ Job minh họa:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: checkout-db-migrate-2026-11
  namespace: checkout
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/checkout-migrator:2026.11
          command: ["./migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-db
                  key: url
```

Ví dụ chỉ minh họa cấu trúc Job; image, command, secret, service account, network policy, resource requests/limits và database lock phải được cấu hình theo môi trường. `backoffLimit: 0` tránh Job tự retry mù sau lỗi; nó không thay thế retry/resume có chủ đích của migration tool. `activeDeadlineSeconds` giới hạn thời gian Job, nhưng việc Job bị kết thúc không chứng minh database đã dừng câu lệnh hoặc rollback mọi thay đổi.

### Khi Job thất bại

Kiểm tra trạng thái Job, Pod, event, log và database trước khi tạo Job mới:

```bash
kubectl describe job checkout-db-migrate-2026-11 -n checkout
kubectl get pods -n checkout -l job-name=checkout-db-migrate-2026-11
kubectl logs job/checkout-db-migrate-2026-11 -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
```

Các lệnh này giúp xác định process, nhưng trạng thái Kubernetes không phải bằng chứng đầy đủ về commit state của database. Đối chiếu migration ledger và schema/data trực tiếp trước khi retry.

Không xóa Job/Pod cũ trước khi lưu log và trạng thái cần thiết. Không chạy một Job mới chỉ vì Job cũ ở trạng thái Failed; trước hết xác định nó dừng ở bước nào.

## 13. Kiểm soát rollout ứng dụng khi migration chưa hoàn tất

Migration và deployment ứng dụng phải có thứ tự rõ ràng. Nếu code mới yêu cầu cột hoặc enum chưa tồn tại, triển khai ứng dụng trước có thể gây lỗi. Nếu migration phá hủy cấu trúc cũ trước khi mọi Pod cũ được thay, Rolling Update có thể tạo một giai đoạn phiên bản cũ không còn hoạt động.

Một trình tự an toàn thường là:

1. Kiểm tra migration trên staging và dữ liệu đại diện.
2. Chạy bước expand tương thích, chưa xóa cấu trúc cũ.
3. Xác minh migration thành công và schema ở trạng thái mong muốn.
4. Triển khai ứng dụng có thể đọc/ghi theo cả cấu trúc cũ và mới.
5. Backfill và đối soát dữ liệu.
6. Chuyển traffic/feature flag theo kế hoạch.
7. Chờ hết rollback window và xác minh không còn consumer cũ.
8. Chạy contract migration trong release riêng.

Nếu migration thất bại ở bước 2 hoặc 5, giữ ứng dụng ở phiên bản tương thích với schema hiện tại, pause các bước phụ thuộc và khắc phục migration. Không tiếp tục rollout chỉ vì image mới đã build thành công.

### Quan hệ với các chiến lược triển khai

- **Recreate:** có thể đơn giản hóa việc không cho hai phiên bản cùng chạy, nhưng không làm migration transactional và không tự bảo vệ dữ liệu.
- **Rolling Update:** cần schema tương thích với Pod cũ và mới trong thời gian chúng cùng tồn tại.
- **Blue-Green:** cả Blue và Green có thể dùng chung database; migration phải tương thích với cả hai nếu cần cutover/rollback.
- **Canary:** candidate có thể ghi dữ liệu vào schema dùng chung; phải bảo đảm stable đọc được dữ liệu đó nếu cần route rollback.

## 14. Observability cho migration

Migration cần telemetry riêng, không chỉ log một dòng “success/failure”. Các chỉ số giúp nhận diện tiến độ và tác động:

| Nhóm | Metric/log | Mục đích |
| --- | --- | --- |
| Execution | Migration ID, runner ID, start/end, duration, exit reason | Biết migration nào chạy và dừng ở đâu |
| Database load | CPU, memory, disk, IOPS, WAL/transaction log growth | Phát hiện tác động tài nguyên |
| Locking | Lock wait, blocked sessions, deadlocks, long transactions | Phát hiện migration đang chặn production |
| Backfill | Rows scanned/updated, batch duration, checkpoint, retry count | Theo dõi tiến độ và khả năng resume |
| Schema | Object được tạo/đổi, index validity, constraint validation | Xác nhận schema thực tế |
| Data correctness | Missing rows, mismatch, totals và invariant | Xác nhận dữ liệu đã chuyển đúng |
| Application impact | Error rate, latency, connection pool, queue lag | Phát hiện ảnh hưởng tới dịch vụ |
| Migration ledger | Version, checksum, success state và timestamp | Đối chiếu công cụ với database |

Gắn migration ID và release ID vào log/trace. Không dùng metric label có cardinality vô hạn như row ID hoặc tenant ID thô. Với dữ liệu lớn, báo cáo tiến độ theo batch/range và lưu chi tiết lỗi trong log có kiểm soát.

## 15. Checklist xử lý migration thất bại

Khi migration lỗi hoặc dở dang, dùng trình tự sau để tránh hành động dựa trên giả định:

**A. Contain**

- Pause pipeline và rollout phụ thuộc migration.
- Ngăn runner mới bắt đầu trên cùng database/schema.
- Nếu có side effect hoặc ghi dữ liệu sai, giảm hoặc dừng đường ghi liên quan theo runbook.

**B. Inspect**

- Xác định database engine/version, migration tool/version và migration ID.
- Kiểm tra runner/session/transaction/lock đang tồn tại.
- Đọc ledger và so sánh với schema/data thực tế.
- Kiểm tra object invalid, constraint chưa validate và batch đã commit.
- Lưu log, event và metric trước khi cleanup.

**C. Classify**

- Transaction đã rollback hoàn toàn hay DDL đã commit từng phần?
- Backfill có checkpoint và idempotent không?
- Dữ liệu gốc còn giữ không?
- Ứng dụng hiện tại và phiên bản cũ có tương thích schema không?
- Có side effect hoặc consumer bên ngoài đã xử lý dữ liệu không?

**D. Recover**

- Chọn retry, resume, repair migration, compensation, roll-forward hoặc restore.
- Viết và review bước sửa trước khi áp dụng production.
- Chạy trên bản sao/staging có trạng thái tương đương nếu khả thi.
- Chỉ thao tác ledger theo quy trình chính thức của migration tool.

**E. Verify**

- Xác minh schema, constraint, index và dữ liệu đích.
- Chạy truy vấn đối soát và kiểm tra invariant nghiệp vụ.
- Kiểm tra app health, error rate, latency, lock và queue.
- Xác nhận migration ledger khớp với trạng thái thực tế.
- Ghi quyết định, rủi ro còn lại và người chịu trách nhiệm.

## 16. Những thao tác không nên làm khi chưa xác minh

| Thao tác vội vàng | Rủi ro | Cách tiếp cận an toàn hơn |
| --- | --- | --- |
| Chạy lại migration ngay sau timeout | Câu lệnh trước có thể đã commit hoặc vẫn chạy | Kiểm tra session, ledger, schema và dữ liệu |
| Xóa dòng migration history để tool chạy lại | Tool có thể thực hiện DDL/backfill lần hai | Dùng repair/resume theo tài liệu tool sau khi đối chiếu state |
| Thêm `IF NOT EXISTS` cho mọi DDL | Che giấu object sai kiểu hoặc cấu hình | So sánh object với schema đích trước khi bỏ qua |
| Chạy migration down mặc định | Có thể mất dữ liệu mới hoặc không đảo được phép chuyển đổi | Đánh giá dữ liệu gốc, mapping và compatibility |
| Xóa index/table dở dang không kiểm tra | Có thể xóa object production đang được dùng | Xác minh owner, dependency và trạng thái catalog |
| Xóa Pod/Job để “dừng migration” | Database có thể vẫn thực thi hoặc đã commit | Kiểm tra trạng thái server và transaction |
| Cho app mới chạy dù migration chưa xác minh | Code có thể truy cập schema chưa tồn tại | Giữ phiên bản tương thích và pause rollout |
| Restore database ngay lập tức | Mất giao dịch hợp lệ sau mốc backup | Restore cô lập, reconcile và phê duyệt mốc phục hồi |

Không sửa trực tiếp migration history trong production trừ khi tài liệu công cụ quy định rõ quy trình repair và đã xác minh database state. Một ledger “đẹp” nhưng không phản ánh dữ liệu thực tế làm các lần deploy sau nguy hiểm hơn.

## 17. Thực hành: xử lý migration backfill bị dừng giữa chừng

**Bối cảnh:** `orders-service:v1` đọc cột `shipping_address`. Release mới thêm `delivery_address` và một Job backfill dữ liệu cũ. Job chạy được một phần rồi Pod bị OOMKilled. Một số batch đã commit, cột mới đã tồn tại, nhưng migration ledger chưa ghi bước backfill là hoàn tất. Ứng dụng production vẫn đang chạy và tiếp tục tạo/cập nhật đơn hàng.

### Phần A — Thu thập trạng thái

1. Pause pipeline và xác nhận không có Job migration thứ hai đang chạy.
2. Lưu log, Job/Pod events, exit reason, migration ID và thời điểm cuối.
3. Kiểm tra database session/transaction và xác nhận runner cũ đã dừng.
4. Đọc migration ledger và xác định bước nào đã được ghi thành công.
5. Kiểm tra cột `delivery_address`, kiểu dữ liệu, nullability và index/constraint liên quan.
6. Đếm số hàng đã backfill, số hàng còn thiếu và số hàng có source/target mismatch.

### Phần B — Phân tích nguyên nhân và khả năng tiếp tục

1. Xác định OOM do batch quá lớn, memory leak hay resource limit quá thấp.
2. Xác định checkpoint cuối đã commit và batch có thể chạy lặp an toàn không.
3. Kiểm tra request production có thể cập nhật `shipping_address` trong lúc backfill không.
4. Xác định nguồn dữ liệu chuẩn và cách đồng bộ thay đổi phát sinh sau checkpoint.
5. Chọn cách resume hoặc viết repair migration; không xóa cột đã tạo chỉ để đưa tool về trạng thái ban đầu.

### Phần C — Resume có kiểm soát

1. Giảm batch size và concurrency; đặt resource requests/limits phù hợp.
2. Dùng điều kiện/checkpoint để chỉ xử lý hàng còn thiếu hoặc chưa đạt trạng thái đích.
3. Chạy tiếp trên một khoảng ID nhỏ và xác minh kết quả.
4. Theo dõi thời gian batch, lock, disk, memory và application latency.
5. Mở rộng batch theo năng lực thực tế; dừng nếu metric production vượt ngưỡng.

### Phần D — Đối soát và hoàn tất

1. Xác minh mọi hàng đủ điều kiện đã có `delivery_address` hợp lệ.
2. So sánh giá trị nguồn/đích theo quy tắc chuẩn hóa đã thống nhất.
3. Kiểm tra dữ liệu được tạo/cập nhật trong lúc backfill.
4. Chỉ đánh dấu migration hoàn tất theo quy trình của tool khi điều kiện đã đạt.
5. Chạy smoke test với ứng dụng, theo dõi metric và ghi lại trạng thái cuối.
6. Chưa drop `shipping_address` cho tới khi mọi consumer đã chuyển và hết rollback window.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Migration identity | Migration ID, tool/version, runner ID và release |
| Failure point | Job/Pod exit reason, batch cuối, log và thời điểm |
| Database state | Ledger, transaction, lock và schema thực tế |
| Backfill state | Tổng hàng, đã xử lý, còn thiếu, mismatch và checkpoint |
| Recovery choice | Retry, resume hay repair; lý do và điều kiện an toàn |
| Resource tuning | Batch size, concurrency, CPU/RAM, timeout và lock wait |
| Verification | Đối soát dữ liệu, schema, application health và SLO |
| Final state | Ledger, trạng thái migration và các rủi ro còn lại |

## 18. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt migration chưa bắt đầu, đang chạy, rollback hoàn toàn, DDL áp dụng một phần và backfill dở dang.
2. Giải thích vì sao migration ledger có thể khác trạng thái database thực tế.
3. Kiểm tra transaction, DDL semantics, lock, schema, index, constraint và dữ liệu trước khi retry.
4. Phân biệt trường hợp retry, resume, repair migration, compensating migration, roll-forward và restore.
5. Thiết kế backfill theo batch có checkpoint, idempotency và truy vấn đối soát.
6. Ngăn nhiều migration runner chạy đồng thời.
7. Xử lý Kubernetes Job thất bại mà không giả định xóa Pod sẽ hoàn tác database.
8. Điều phối rollout ứng dụng theo trạng thái migration và tương thích schema.
9. Hoàn tất migration, xác minh dữ liệu và ghi nhận rủi ro còn lại bằng bằng chứng.

Migration thất bại cần được xử lý dựa trên trạng thái thật của database. Trước khi retry hoặc rollback, phải biết câu lệnh nào đã commit, dữ liệu nào đã chuyển, runner nào còn hoạt động và phiên bản ứng dụng nào có thể đọc schema hiện tại. Khi có checkpoint, migration sửa và đối soát rõ ràng, nhóm có thể tiếp tục an toàn mà không biến một lỗi tạm thời thành sự cố dữ liệu lớn hơn.
