# Phối hợp triển khai ứng dụng với chuỗi expand-migrate-contract

## 1. Vì sao triển khai ứng dụng phải phối hợp với thay đổi dữ liệu?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Một release thường thay đổi cả code lẫn cách ứng dụng đọc, ghi và diễn giải dữ liệu. Nếu database schema thay đổi không đúng thứ tự, ứng dụng cũ có thể lỗi ngay cả khi rollout controller vẫn báo Pod khỏe.

Ví dụ, version 1 đọc cột full_name. Version 2 muốn thay bằng given_name và family_name. Nếu migration xóa full_name trước khi tất cả instance v1 ngừng hoạt động, các request còn đi vào v1 sẽ lỗi. Nếu chỉ thêm hai cột mới nhưng version 2 ghi chúng trong khi version 1 vẫn đọc và ghi full_name, dữ liệu có thể không đồng nhất. Nếu rollback code về v1 sau khi version 2 đã ghi dữ liệu theo schema mới, v1 có thể không đọc được hoặc ghi đè mất thông tin.

**Expand-Migrate-Contract (EMC)** chia thay đổi dữ liệu thành các pha tương thích để ứng dụng cũ và mới có thể cùng tồn tại trong khoảng chuyển tiếp:

1. **Expand:** thêm cấu trúc mới theo cách không phá vỡ code hiện tại.
2. **Migrate:** chuyển hoặc backfill dữ liệu sang cấu trúc mới, có thể chia batch và kiểm chứng.
3. **Switch:** chuyển ứng dụng sang đọc/ghi theo cấu trúc mới khi dữ liệu đã sẵn sàng.
4. **Contract:** chỉ loại bỏ cấu trúc cũ sau khi không còn code, job hoặc consumer nào phụ thuộc vào nó.

Một số tài liệu gộp Switch vào Migrate hoặc mô tả EMC thành ba pha Expand, Migrate, Contract. Trong bài này, Switch được tách riêng để làm rõ thời điểm chuyển hành vi ứng dụng. Đây là cách tổ chức thực thi, không phải một giai đoạn bắt buộc độc lập trong mọi hệ thống.

Sau bài học, bạn có thể:

- Giải thích vì sao schema cần tương thích ngược và tương thích xuôi trong rollout.
- Lập kế hoạch Expand-Migrate-Contract cho một thay đổi dữ liệu.
- Phối hợp migration với Recreate, Rolling Update, Blue-Green và Canary.
- Thiết kế backfill idempotent, có checkpoint, throttling và verification.
- Kiểm soát dual-read, dual-write, event và queue consumer.
- Xác định khi nào được switch và khi nào được contract.
- Phân biệt rollback ứng dụng với rollback dữ liệu.
- Thiết lập release gate, quan sát và runbook cho migration.

## 2. Những khái niệm tương thích cần nắm

Một database có thể được truy cập đồng thời bởi nhiều version ứng dụng, migration job, worker, scheduled job và consumer. Mỗi thành phần có thể được phát hành ở thời điểm khác nhau.

### 2.1. Backward compatibility

Schema mới vẫn hỗ trợ code cũ. Ví dụ, thêm một cột nullable mới mà code cũ không biết tới thường có thể tương thích ngược, miễn là constraint, trigger hoặc thay đổi semantics không làm code cũ lỗi.

### 2.2. Forward compatibility

Code mới có thể hoạt động với schema cũ trong một khoảng thời gian chuyển tiếp. Ví dụ, version mới có thể đọc cột cũ nếu cột mới chưa được backfill. Không phải mọi release đều cần forward compatibility, nhưng nó hữu ích khi application deploy và database migration không thể diễn ra nguyên tử.

### 2.3. Compatibility window

Khoảng thời gian mà nhiều version app/schema cùng tồn tại. Rolling Update có thể chạy old và new Pod cùng lúc; Blue-Green giữ cả hai pool; Canary duy trì stable và canary. Schema phải hỗ trợ mọi version có khả năng nhận request hoặc xử lý event trong cửa sổ này.

### 2.4. Contract

Contract là thời điểm loại bỏ cột, bảng, index, API field, event field hoặc behavior cũ. Contract chỉ an toàn khi đã chứng minh không còn consumer nào cần phần cũ, rollback target không phụ thuộc nó và các job/backup/analytics liên quan đã được xử lý.

### 2.5. Data compatibility khác schema compatibility

Hai version có thể cùng chạy trên một schema nhưng vẫn hiểu dữ liệu khác nhau. Ví dụ, version mới đổi đơn vị lưu từ cents sang decimal hoặc đổi ý nghĩa status. Vì vậy, cần kiểm tra cả kiểu dữ liệu, nullability, default, semantics, invariant và side effect.

## 3. Chuỗi Expand-Migrate-Contract

EMC giảm rủi ro bằng cách tách thay đổi phá vỡ tương thích thành các bước nhỏ có thể kiểm tra.

~~~mermaid
flowchart TD
    A[Current schema and app v1] --> B[Expand: add compatible schema]
    B --> C[Deploy app v2 compatible with old and new]
    C --> D[Migrate: backfill and verify data]
    D --> E[Switch reads and writes to new representation]
    E --> F[Wait for old app and consumers to disappear]
    F --> G[Contract: remove obsolete schema]
    G --> H[App v3 uses new schema only]
~~~

Thứ tự có thể khác theo kiến trúc. Có hệ thống cần chạy migration trước khi deploy code; có hệ thống thêm schema, deploy code hỗ trợ cả hai, rồi backfill sau. Quy tắc chung là mỗi bước phải giữ cho tất cả producer/consumer đang hoạt động có thể tương tác an toàn.

### 3.1. Expand

Thêm cấu trúc mới theo hướng additive: cột mới, bảng mới, index mới, field optional hoặc event field có default. Không xóa hoặc đổi tên ngay đối tượng mà code cũ đang sử dụng.

### 3.2. Migrate

Chuyển dữ liệu cũ sang cấu trúc mới. Backfill có thể chạy nhiều lần, cần checkpoint, batch size, rate limit, retry và đối soát. Tránh một transaction khổng lồ làm lock bảng hoặc tạo replication lag.

### 3.3. Switch

Sau khi dữ liệu đã sẵn sàng và code tương thích đã được triển khai, chuyển read path hoặc write path sang cấu trúc mới. Có thể dùng feature flag hoặc config để kiểm soát. Theo dõi kết quả và giữ khả năng quay lại read path cũ trong thời gian an toàn.

### 3.4. Contract

Xóa cấu trúc cũ hoặc constraint chuyển tiếp sau khi mọi consumer đã chuyển. Contract thường được phát hành như một migration riêng, tách khỏi release đầu tiên thêm schema mới.

## 4. Compatibility matrix trước khi rollout

Trước khi triển khai, lập ma trận cho các version có thể chạy đồng thời.

Ví dụ thay full_name bằng given_name và family_name:

| App version | Đọc full_name | Ghi full_name | Đọc cột mới | Ghi cột mới |
| --- | --- | --- | --- | --- |
| v1 | Có | Có | Không | Không |
| v2 transition | Có fallback | Theo policy chuyển tiếp | Có fallback | Có thể dual-write |
| v3 new-only | Không | Không | Có | Có |

Schema cần hỗ trợ mọi hành vi trong matrix ở từng pha. Không chỉ kiểm tra v1 với schema cũ và v3 với schema mới; phải kiểm tra các tổ hợp chuyển tiếp như v1 + expanded schema, v2 + expanded schema và v2 + dữ liệu đang backfill.

### 4.1. Xác định version còn sống

Tính cả:
- Web/API instances.
- Background workers và scheduled jobs.
- Consumer đang xử lý message cũ.
- Batch job hoặc reporting process.
- Client app cũ nếu client truy cập trực tiếp API/schema.
- Read replica, CDC connector và data pipeline.
- Disaster recovery environment có thể được kích hoạt.

Không contract chỉ dựa trên việc Deployment đã hoàn tất. Pod cũ có thể đã biến mất nhưng worker cũ hoặc job chạy hàng ngày vẫn còn phụ thuộc schema.

## 5. Thiết kế pha Expand an toàn

Expand phải tránh làm code đang chạy lỗi hoặc gây lock kéo dài.

### 5.1. Thêm cột mới

Ví dụ minh họa:

~~~sql
ALTER TABLE customers ADD COLUMN given_name VARCHAR(120);
ALTER TABLE customers ADD COLUMN family_name VARCHAR(120);
~~~

Đây là ví dụ SQL tổng quát. Cú pháp, lock behavior, cách thêm default và mức độ online phụ thuộc database engine/version. Trước production, kiểm tra tài liệu của hệ quản trị và thử trên dữ liệu có quy mô tương đương.

### 5.2. Tránh rename hoặc drop sớm

Rename cột có thể làm code cũ không còn tìm thấy tên cột. Drop cột chắc chắn phá vỡ consumer còn dùng nó. Dùng cột mới song song, chuyển ứng dụng, rồi contract sau.

### 5.3. Index và constraint

Tạo index trên bảng lớn có thể tiêu tốn I/O, CPU và lock. Dùng cơ chế online/concurrent index build nếu database hỗ trợ và hiểu rõ giới hạn của nó. Thêm NOT NULL hoặc unique constraint có thể cần scan dữ liệu hoặc khóa bảng; thường cần backfill, kiểm tra duplicate và xác minh trước khi bật constraint.

### 5.4. Default và nullability

Không giả định thêm cột với default luôn miễn phí hoặc không ảnh hưởng code. Một default có thể làm thay đổi behavior insert của version cũ; nullability mới có thể phá code giả định dữ liệu luôn đầy đủ. Chọn trạng thái ban đầu mà code cũ chấp nhận.

### 5.5. DDL là một release có rủi ro riêng

Theo dõi duration, lock wait, replication lag, disk usage, transaction log/WAL growth và query latency. Migration cần timeout và cơ chế hủy an toàn. Nếu DDL bị gián đoạn, xác định trạng thái thực tế trước khi chạy lại.

## 6. Thiết kế pha Migrate và backfill

Backfill chuyển dữ liệu cũ sang representation mới. Với bảng lớn, nên chạy như workload riêng thay vì đặt toàn bộ công việc trong startup của ứng dụng.

### 6.1. Idempotency

Chạy lại một batch không được tạo dữ liệu sai hoặc ghi đè cập nhật mới hơn. Dùng key ổn định, điều kiện update rõ và kiểm soát version/timestamp. Không giả định job chỉ chạy một lần.

### 6.2. Checkpoint

Lưu checkpoint theo primary key range, partition hoặc cursor. Khi job dừng, có thể tiếp tục từ vị trí đã xác nhận. Checkpoint chỉ được tiến sau khi batch đã commit thành công.

### 6.3. Batch size và throttling

Chọn batch nhỏ, đo thời gian và lock. Giới hạn tốc độ theo CPU, I/O, replication lag, query latency và traffic production. Tăng batch chỉ khi hệ thống còn headroom.

### 6.4. Concurrent writes

Trong lúc backfill, ứng dụng vẫn có thể sửa dữ liệu. Cần xác định nguồn sự thật và quy tắc giải quyết race:
- Dùng dual-write có transaction hoặc outbox.
- Backfill theo watermark rồi replay change log.
- Dùng updated_at/version để tránh backfill ghi đè dữ liệu mới.
- Tạm khóa một thao tác cụ thể trong thời gian rất ngắn nếu nghiệp vụ cho phép.

### 6.5. Verification

Đối chiếu số record, null count, checksum/hash theo partition, aggregate và invariant nghiệp vụ. Count bằng nhau không đủ nếu nội dung từng record sai. Với dữ liệu nhạy cảm, dùng phương pháp kiểm tra không làm lộ nội dung.

## 7. Dual-read và dual-write

Dual-read/dual-write có thể hỗ trợ chuyển tiếp nhưng làm tăng độ phức tạp. Không bật cả hai chỉ vì có hai schema.

### 7.1. Dual-read

Ứng dụng đọc cấu trúc mới trước, fallback sang cấu trúc cũ khi dữ liệu mới chưa có. Cần metric ghi nhận tỷ lệ fallback. Nếu fallback vẫn xảy ra nhiều, chưa nên contract cột cũ.

### 7.2. Dual-write

Ứng dụng ghi cả cấu trúc cũ và mới. Nếu hai write không nằm trong cùng transaction hoặc không có cơ chế reconciliation, một write có thể thành công còn write kia thất bại.

Ưu tiên một nguồn sự thật. Nếu phải phát hai thay đổi tới nhiều hệ thống, cân nhắc transactional outbox, CDC hoặc event có idempotency key. Theo dõi write mismatch và có cách sửa sai.

### 7.3. Không để hai phía cùng làm nguồn sự thật

Nếu v1 ghi full_name, v2 ghi given_name/family_name và hai bên tự đồng bộ không có quy tắc, race condition có thể làm dữ liệu mất hoặc quay về giá trị cũ. Xác định write owner theo từng pha và timestamp/version để giải quyết conflict.

### 7.4. Bỏ dual-write đúng lúc

Khi toàn bộ writer đã chuyển sang cấu trúc mới và backfill/verification hoàn tất, dừng ghi cấu trúc cũ. Theo dõi một khoảng thời gian đủ dài trước khi drop. Nếu còn consumer đọc cũ, giữ read compatibility hoặc chuyển consumer trước.

## 8. Pha Switch: chuyển read path và write path

Switch là quyết định ứng dụng bắt đầu coi representation mới là chính. Có thể triển khai bằng release mới, feature flag hoặc config có kiểm soát.

### 8.1. Điều kiện trước switch

- Expand schema đã hoàn tất và được xác minh.
- Backfill đạt coverage và invariant.
- Các write mới đã đồng bộ hoặc có replay mechanism.
- Version app hiện tại hỗ trợ schema mới.
- Worker, report và consumer đã tương thích.
- Có metric cho read fallback, write mismatch và lỗi dữ liệu.
- Rollback target có thể hoạt động với trạng thái dữ liệu hiện tại.

### 8.2. Switch read trước hay write trước?

Không có thứ tự chung cho mọi migration. Một cách phổ biến:
1. Expand schema.
2. Deploy app đọc được cả cũ và mới, nhưng vẫn ghi nguồn cũ hoặc dual-write.
3. Backfill dữ liệu.
4. Verify.
5. Switch read sang mới.
6. Switch write sang mới và dừng write cũ.
7. Observe.
8. Contract.

Một số domain cần chuyển write trước rồi mới read; hãy chọn theo consistency model và invariant nghiệp vụ. Phải ghi rõ nguồn dữ liệu có thẩm quyền trong từng bước.

### 8.3. Feature flag

Flag có thể điều khiển read path hoặc write path, nhưng flag không thay thế schema compatibility. Cần:
- Giá trị mặc định an toàn.
- Owner và thời hạn của flag.
- Metric theo trạng thái flag.
- Quyền thay đổi và audit.
- Cách rollback flag.
- Kế hoạch xóa flag sau khi contract.

### 8.4. Không switch theo cảm tính

Chỉ chuyển khi verification đạt, telemetry hợp lệ và các guardrail không vi phạm. Nếu dữ liệu chưa đầy đủ hoặc lag cao, giữ ở pha trước và điều tra.

## 9. Pha Contract: loại bỏ cấu trúc cũ

Contract thường là bước có tính phá vỡ tương thích và khó rollback nhất. Tách nó khỏi release đầu tiên thêm schema mới.

### 9.1. Điều kiện contract

- Không còn app version đọc/ghi cấu trúc cũ.
- Worker, cron, reporting và consumer đã chuyển.
- Read fallback về cũ bằng 0 hoặc ở mức đã giải thích và được phê duyệt.
- Dual-write đã dừng và không còn mismatch.
- Backfill hoàn tất, verification pass.
- Rollback window của version phụ thuộc schema cũ đã đóng.
- Backup/restore và retention đã được xem xét.
- Có approval cho migration phá vỡ tương thích.

### 9.2. Drop theo từng bước

Có thể trước tiên ngừng ghi, sau đó ngừng đọc, rồi mới drop cột/index/table. Theo dõi dependency và query log nếu database hỗ trợ. Xóa một object mỗi lần để dễ phát hiện tác động và tránh migration lớn khó phục hồi.

### 9.3. Contract API và event

Không chỉ database mới cần EMC. API field, protobuf field, event schema, queue payload và cache key cũng có vòng đời. Consumer cũ có thể xử lý message tồn tại lâu sau khi producer đã deploy. Chỉ xóa field khi mọi consumer được hỗ trợ đã chuyển và retention window của message cũ đã qua.

### 9.4. Contract không phải bước cleanup tùy tiện

Nếu chưa chứng minh được không còn consumer, giữ cấu trúc cũ lâu hơn thường an toàn hơn. Nhưng cũng cần owner và deadline để tránh schema cũ tồn tại vô thời hạn. Ghi rõ lý do trì hoãn và kế hoạch loại bỏ.

## 10. Phối hợp EMC với Recreate

Recreate dừng nhóm cũ rồi khởi động nhóm mới. Có thể giảm thời gian hai version cùng chạy, nhưng không loại bỏ nhu cầu tương thích dữ liệu.

### 10.1. Trình tự đề xuất

1. Expand schema khi version cũ còn chạy.
2. Xác minh DDL an toàn.
3. Dừng hoặc drain app cũ theo kế hoạch.
4. Deploy app mới tương thích với cả schema cũ và mới.
5. Backfill/verify theo trình tự phù hợp.
6. Switch read/write.
7. Giữ schema cũ trong rollback window.
8. Contract ở release sau.

### 10.2. Rủi ro riêng

Recreate có downtime trong lúc boot và readiness. Nếu migration dài được chạy trong downtime, downtime sẽ tăng. Nên tách backfill dài khỏi cửa sổ dừng dịch vụ nếu có thể.

### 10.3. Rollback

Rollback app về image cũ chỉ an toàn nếu schema vẫn tương thích với app cũ. Vì vậy không contract ngay sau Recreate. Nếu version mới đã ghi dữ liệu mà version cũ không hiểu, cần roll-forward hoặc chuyển đổi dữ liệu có kiểm soát.

## 11. Phối hợp EMC với Rolling Update

Rolling Update thường có old và new Pod cùng phục vụ traffic. Đây là trường hợp cần backward compatibility rõ ràng nhất.

### 11.1. Trình tự đề xuất

1. Expand schema.
2. Deploy version mới có thể hoạt động với schema expanded và dữ liệu cũ.
3. Giữ old/new cùng chạy trong rollout.
4. Backfill bằng job riêng hoặc worker có kiểm soát.
5. Verify và switch read/write theo stage.
6. Chờ toàn bộ Pod/worker cũ được drain.
7. Giữ schema cũ trong rollback window.
8. Contract sau khi không còn consumer cũ.

### 11.2. Mixed-version compatibility

Trong rollout, request có thể tới v1 hoặc v2. Một request ghi qua v2 nhưng request tiếp theo đọc qua v1 vẫn phải có behavior xác định. Kiểm tra session, cache, queue và transaction xuyên qua hai version.

### 11.3. Rollout gate

Không tiếp tục batch nếu:
- Pod mới không Ready.
- Schema migration gây lock hoặc replication lag.
- Error rate hoặc latency vượt SLO.
- Read fallback hoặc write mismatch vượt ngưỡng.
- DB connection hoặc CPU saturation tăng bất thường.
- Backfill làm ảnh hưởng workload chính.

## 12. Phối hợp EMC với Blue-Green

Blue-Green giữ hai pool cùng tồn tại và có thể chuyển traffic nhanh. Cả Blue và Green thường truy cập cùng database, nên schema phải hỗ trợ hai version trong toàn bộ thời gian Blue còn là rollback target.

### 12.1. Trình tự đề xuất

1. Expand schema trước khi dựng Green.
2. Xác minh Blue vẫn hoạt động trên schema expanded.
3. Tạo Green từ image mới và kiểm tra smoke.
4. Giữ Green ở traffic thấp hoặc không nhận traffic trong giai đoạn kiểm tra.
5. Backfill/verify nếu chưa hoàn tất.
6. Switch Green sang read/write mới bằng flag hoặc release.
7. Chuyển traffic và quan sát.
8. Giữ Blue sẵn sàng trong rollback window.
9. Chỉ contract khi Blue không còn được dùng làm rollback target.

### 12.2. Database dùng chung

Blue và Green thường dùng chung database; không nên mặc định mỗi pool có database riêng. Nếu Green ghi schema/data mới, Blue vẫn phải đọc được khi rollback. Nếu cần database riêng, phải thiết kế replication, consistency, cutover và reconciliation như một bài toán khác.

### 12.3. Giới hạn rollback

Chuyển traffic về Blue không đảo ngược dữ liệu Green đã ghi. Nếu Green đã tạo representation mới, Blue cần tương thích với dữ liệu đó. Contract schema cũ sẽ phá khả năng rollback về Blue nếu Blue phụ thuộc cột cũ.

## 13. Phối hợp EMC với Canary

Canary giảm blast radius bằng cách cho một nhóm nhỏ chạy version mới, nhưng old/new cùng truy cập dữ liệu production.

### 13.1. Trình tự đề xuất

1. Expand schema.
2. Deploy Canary có thể đọc/ghi an toàn với dữ liệu cũ và mới.
3. Route một phần traffic và theo dõi.
4. Backfill theo batch nếu cần.
5. Kiểm tra data mismatch, read fallback, write error và business invariant.
6. Tăng traffic theo stage khi sample và gate đạt.
7. Switch toàn bộ writer/reader.
8. Giữ schema cũ trong rollback window.
9. Contract sau khi không còn version/consumer cũ.

### 13.2. Không để Canary tự ý thay đổi semantics dữ liệu

Một Canary có thể chỉ nhận 5% traffic nhưng ghi dữ liệu mà toàn bộ stable version phải đọc. Nếu Canary thay đổi enum, format hoặc invariant mà v1 không hiểu, blast radius không còn giới hạn ở 5%.

### 13.3. Theo dõi theo version và cohort

Tách metric cho:
- Read fallback.
- Dual-write mismatch.
- Null/missing field.
- Parse/validation failure.
- Duplicate/lost event.
- Business invariant violation.
- DB lock, replication lag và query latency.

### 13.4. Abort Canary

Nếu phát hiện data corruption, mismatch nghiêm trọng hoặc version cũ không đọc được dữ liệu mới, dừng traffic Canary và giữ schema expanded. Điều tra dữ liệu đã ghi; không chỉ rollback traffic rồi cho rằng database đã trở về trạng thái cũ.

## 14. Migration job: ownership, retry và concurrency

Migration nên có owner, trạng thái và cách vận hành độc lập với lifecycle của Pod ứng dụng.

### 14.1. Tránh chạy migration trong mọi replica startup

Nếu mỗi Pod khởi động đều chạy cùng migration, nhiều instance có thể tranh lock hoặc chạy đồng thời. Một migration job/controller riêng giúp kiểm soát concurrency, permission, log và checkpoint.

### 14.2. Single-writer hoặc lock

Dùng cơ chế lock/lease phù hợp để bảo đảm một migration cùng loại không chạy đồng thời ngoài dự kiến. Lock cần timeout, owner identity và cách giải phóng khi process chết. Không dùng lock vô thời hạn mà không có recovery procedure.

### 14.3. Idempotent migration

Mỗi bước cần biết đã hoàn tất hay chưa. Dùng migration ledger hoặc checkpoint có transaction semantics. Nếu một bước chạy dở, lần chạy tiếp theo phải xác định trạng thái và tiếp tục an toàn.

### 14.4. Retry và failure handling

Phân biệt lỗi transient như network timeout với lỗi logic/schema. Retry có backoff và giới hạn. Nếu batch commit nhưng checkpoint chưa ghi, retry phải không tạo duplicate hoặc ghi đè. Nếu DDL không transactional trên database đang dùng, runbook phải mô tả cách nhận biết partial state.

### 14.5. Permission riêng

Migration identity thường cần quyền DDL/DML cao hơn application runtime. Cấp quyền riêng, dùng credential ngắn hạn nếu có thể, audit và thu hồi sau migration. Ứng dụng thường ngày không nên chạy với quyền schema owner.

## 15. Kiểm soát lock, replication lag và tác động hiệu năng

Migration an toàn về logic vẫn có thể gây incident vận hành.

Theo dõi:
- DDL duration và lock wait.
- Long-running transaction.
- Deadlock và statement timeout.
- CPU, I/O, disk space và transaction log/WAL.
- Replication lag và replica freshness.
- Query p95/p99 và connection pool wait.
- Autovacuum/maintenance hoặc compaction backlog tùy database.
- Queue lag và batch completion time.

Chọn batch size theo quan sát thực tế. Có thể pause backfill khi latency hoặc replication lag vượt ngưỡng. Tránh chạy migration nặng cùng lúc với peak traffic, backup hoặc batch quan trọng nếu các hoạt động cạnh tranh tài nguyên.

### 15.1. Lock timeout và statement timeout

Đặt timeout để migration không chờ lock vô hạn hoặc giữ transaction quá lâu. Timeout phải phù hợp với DDL và database engine. Khi timeout, kiểm tra migration đã thay đổi gì trước khi retry.

### 15.2. Kill không đồng nghĩa rollback

Dừng process migration không chắc đảo ngược DDL/DML đã commit. Xác minh schema, row count, checkpoint và transaction state. Có thể cần resume, repair hoặc roll-forward.

## 16. Rollback ứng dụng và rollback dữ liệu

Đây là hai thao tác khác nhau.

### 16.1. Rollback ứng dụng

Đưa traffic về version trước hoặc deploy image cũ. Điều này chỉ an toàn khi version cũ tương thích với schema và dữ liệu hiện tại.

### 16.2. Rollback schema

Khôi phục schema cũ hoặc đảo ngược migration. Không phải migration nào cũng reversible. Drop/transform dữ liệu có thể mất thông tin; thêm cột thường dễ giữ lại hơn xóa cột.

### 16.3. Roll-forward

Nếu schema/data đã thay đổi không thể đảo ngược an toàn, phát hành bản sửa mới tương thích với trạng thái hiện tại thường an toàn hơn cố khôi phục schema cũ. Ghi rõ decision và bảo vệ dữ liệu.

### 16.4. Quy tắc an toàn

- Không contract trong cùng release đầu tiên thay đổi representation.
- Không rollback app về version không hiểu dữ liệu đã ghi.
- Không chạy down migration tự động khi chưa đánh giá dữ liệu.
- Giữ backup/PITR theo RPO/RTO, nhưng không xem backup là cách rollback release thông thường.
- Diễn tập rollback với dữ liệu đại diện và phiên bản app thực tế.

## 17. Release gates và observability cho EMC

Mỗi pha cần tiêu chí vào/ra rõ ràng.

| Pha | Gate trước khi bắt đầu | Gate để chuyển pha |
| --- | --- | --- |
| Expand | DDL review, backup/recovery, capacity và lock plan | Schema mới tồn tại; app cũ vẫn healthy |
| Deploy compatible app | Compatibility matrix và test pass | Old/new cùng chạy; không có lỗi schema |
| Migrate | Backfill idempotent, checkpoint, rate limit | Coverage và invariant đạt; lag/latency trong ngưỡng |
| Switch | Read/write path mới đã test; rollback plan sẵn sàng | Fallback/mismatch trong ngưỡng; business outcome đạt |
| Contract | Không còn old consumer; rollback window đóng | Schema cũ được loại bỏ; query và consumer không lỗi |

### 17.1. Metrics cần có

- Migration progress: rows scanned, rows updated, checkpoint.
- Backfill throughput và ETA.
- Failed/retried batches.
- Read fallback rate.
- Dual-write mismatch rate.
- Null/missing value và invariant violation.
- DB lock wait, deadlock, replication lag.
- App error/latency theo version.
- Worker/consumer version và queue lag.
- Contract dependency scan hoặc query usage nếu có.

### 17.2. Dashboard và alert

Gắn migration ID, release ID, app version và schema version vào log/metric. Alert khi backfill không tiến triển, mismatch tăng, lag vượt threshold, lock kéo dài hoặc app cũ vẫn gọi cột sắp contract. Một dashboard tổng không đủ nếu không phân biệt old/new.

## 18. Ví dụ: đổi full_name thành given_name và family_name

Hiện tại bảng customers có full_name. Ứng dụng v1 chỉ đọc/ghi full_name. Yêu cầu mới cần tách tên để tìm kiếm và cá nhân hóa.

### 18.1. Expand

Thêm given_name và family_name nullable. Không xóa full_name. Xác minh DDL và index plan.

### 18.2. Deploy transition version

v2 có thể đọc cấu trúc mới nếu đã có dữ liệu; nếu chưa có thì fallback sang full_name. Trong giai đoạn chuyển tiếp, write path được định nghĩa rõ để dữ liệu không lệch. Có thể dual-write trong transaction hoặc dùng một nguồn ghi duy nhất và cơ chế đồng bộ đáng tin cậy.

### 18.3. Backfill

Chuyển full_name thành hai trường theo quy tắc nghiệp vụ. Tên người có thể có nhiều thành phần, dấu, khoảng trắng và thứ tự khác nhau; không giả định phép split theo dấu cách luôn chính xác. Những record không thể parse tự động phải được đánh dấu để xử lý riêng.

Chạy batch có checkpoint, cập nhật có điều kiện để không ghi đè thay đổi mới từ user. Đối soát số record, null, sample record và các trường hợp đặc biệt.

### 18.4. Switch

Sau khi backfill đạt và transition version đã hoạt động, chuyển read path sang given_name/family_name. Theo dõi fallback và mismatch. Dừng ghi full_name khi mọi writer đã chuyển.

### 18.5. Contract

Sau rollback window, xác minh không còn app, report hoặc export job đọc full_name. Contract bằng migration riêng để drop full_name. Nếu vẫn cần hiển thị tên đầy đủ, tạo derived value ở application hoặc view phù hợp thay vì giữ cột legacy vô thời hạn.

## 19. Bài thực hành: phối hợp EMC với Rolling Update và Canary

Một service orders hiện lưu amount_cents kiểu integer. Release mới muốn dùng amount_decimal và currency_code. Có API v1, API v2, worker queue và reporting job. Rolling Update có thể chạy v1/v2 cùng lúc; Canary bắt đầu ở 5%. Worker có thể xử lý message cũ trong tối đa 24 giờ.

Hãy thiết kế:

1. Compatibility matrix cho API v1, v2, worker cũ/mới và schema.
2. Các thay đổi Expand cần làm trước khi deploy.
3. Quy tắc chuyển amount_cents sang amount_decimal.
4. Cách xử lý currency_code và record không rõ currency.
5. Backfill batch, checkpoint, retry và concurrency.
6. Cách xử lý message cũ còn trong queue.
7. Read/write switch và metric cần quan sát.
8. Điều kiện rollback app về v1.
9. Thời điểm được contract amount_cents.
10. Kế hoạch nếu data mismatch xuất hiện sau khi Canary đã ghi dữ liệu.

### Hướng giải quyết tham khảo

Expand thêm amount_decimal và currency_code theo cách v1 vẫn chạy được. Không xóa amount_cents. v2 cần hiểu cả representation cũ và mới trong compatibility window. Xác định đơn vị và rounding rule bằng domain contract; không chỉ cast integer sang decimal nếu semantics có thể khác. Record thiếu currency cần được xử lý theo nguồn nghiệp vụ có thẩm quyền, không tự gán mặc định.

Backfill idempotent theo primary key, dùng checkpoint, rate limit và điều kiện update để không ghi đè giao dịch mới. Worker mới phải xử lý message cũ; message cần version/schema identifier hoặc compatibility decoder. Giữ worker cũ đến khi queue retention và maximum processing age đã qua.

Canary ở 5% phải theo dõi mismatch, null currency, rounding, duplicate/lost order, query latency và business reconciliation. Chỉ switch writer sau khi v2 tương thích, dữ liệu được xác minh và stable v1 vẫn đọc được. Rollback v1 chỉ an toàn nếu v1 có thể đọc mọi record đã được v2 ghi; nếu không, cần roll-forward hoặc compatibility adapter.

Chỉ contract amount_cents khi không còn API/worker/reporting consumer dùng nó, queue cũ đã drain hoặc được xử lý bởi decoder mới, rollback window đóng và reconciliation pass. Nếu mismatch xuất hiện, pause Canary, ngừng thay đổi representation, xác định nguồn dữ liệu chuẩn, sửa bằng forward migration/reconciliation và không drop cột cũ.

## 20. Checklist và nguyên tắc vận hành

### Trước Expand

- [ ] Có schema/app/worker compatibility matrix.
- [ ] Xác định mọi producer, consumer, job và reporting dependency.
- [ ] DDL đã được review về lock, duration và engine-specific behavior.
- [ ] Có backup/PITR và recovery plan phù hợp.
- [ ] Migration identity có quyền tối thiểu cần thiết.

### Trước Migrate

- [ ] Backfill idempotent, có checkpoint và retry policy.
- [ ] Có cách xử lý concurrent writes.
- [ ] Batch size và throttle được kiểm thử.
- [ ] Có verification cho count, null, checksum và business invariant.
- [ ] Có pause/resume và failure recovery runbook.

### Trước Switch

- [ ] Old/new app cùng hoạt động trên expanded schema.
- [ ] Backfill và reconciliation đạt.
- [ ] Read fallback và dual-write mismatch trong ngưỡng.
- [ ] Worker và queue message cũ tương thích.
- [ ] Rollback app đã được kiểm tra với dữ liệu hiện tại.

### Trước Contract

- [ ] Không còn reader/writer/consumer dùng cấu trúc cũ.
- [ ] Job định kỳ và reporting đã chuyển.
- [ ] Queue retention và delayed event window đã qua.
- [ ] Rollback window đóng và có approval.
- [ ] Contract migration có monitoring và recovery plan.

### Nguyên tắc vận hành

Phối hợp deployment với Expand-Migrate-Contract bằng cách giữ schema và dữ liệu tương thích trong suốt thời gian nhiều version ứng dụng có thể cùng chạy. Expand trước, deploy code hiểu cả cấu trúc cũ và mới, migrate có checkpoint và verification, switch có gate, rồi mới contract sau khi không còn consumer cũ và rollback window đã đóng.

Rolling Update, Canary và Blue-Green đều tạo compatibility window; Recreate có thể giảm overlap nhưng vẫn cần schema an toàn cho rollback. Migration cần owner, identity, lock, timeout, throttling và observability riêng. Rollback ứng dụng không tự đảo ngược dữ liệu. Khi dữ liệu đã tiến sang representation mới, roll-forward hoặc compatibility adapter có thể an toàn hơn việc ép schema quay lại.

Không gộp Expand và Contract vào một migration phá vỡ tương thích. Tách thay đổi thành các bước có thể quan sát, dừng, tiếp tục và kiểm chứng. Chỉ xóa cấu trúc cũ khi đã có bằng chứng mọi app, worker, job, event consumer và rollback target không còn phụ thuộc nó.
