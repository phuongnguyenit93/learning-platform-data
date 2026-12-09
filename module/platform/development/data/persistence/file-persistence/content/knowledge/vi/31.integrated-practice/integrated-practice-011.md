# Đánh giá giới hạn của giải pháp và đề xuất khi nào chuyển hệ lưu trữ

File persistence có thể là một lựa chọn tốt trong thời gian dài nếu dữ liệu, cách truy cập và topology triển khai phù hợp. Một ứng dụng chạy trên một node, có một writer, record được định dạng rõ, có atomic replace, journal, lock và backup được kiểm thử có thể phục vụ workload thực tế mà không cần thêm database server. Tuy nhiên, khi số writer, yêu cầu transaction, truy vấn, tính sẵn sàng hoặc tốc độ tăng trưởng thay đổi, chi phí tự vận hành file store có thể lớn hơn lợi ích ban đầu.

Quyết định chuyển hệ lưu trữ không nên dựa riêng vào số lượng file hoặc dung lượng đĩa. Cần đánh giá workload thực tế, semantics mà ứng dụng cần, giới hạn của filesystem/backend hiện tại, SLO, RPO/RTO và năng lực vận hành. Một hệ thống mới chỉ giải quyết được vấn đề nếu nó đáp ứng các yêu cầu đó với tổng chi phí và rủi ro chấp nhận được.

Bài này xây dựng một khung đánh giá từ một file store đang chạy, nhận diện tín hiệu cho thấy giải pháp đã chạm giới hạn, so sánh các đích chuyển đổi phổ biến và lập kế hoạch migration có thể kiểm chứng. Trọng tâm là biết khi nào nên giữ file persistence, khi nào nên bổ sung một thành phần khác và khi nào cần chuyển nguồn dữ liệu chính.

## 1. Bắt đầu từ workload và hợp đồng dữ liệu

Trước khi so sánh công nghệ, hãy mô tả ứng dụng đang làm gì với dữ liệu. Một file store thường có nhiều loại thao tác:

| Nhóm thao tác | Ví dụ | Đặc điểm cần đo |
|---|---|---|
| Ghi record | Tạo hoặc thay hồ sơ | Tần suất, kích thước, p95/p99 latency |
| Đọc theo ID | Mở hồ sơ theo khóa | Cache hit, số lần mở file, latency |
| Liệt kê/tìm kiếm | Lọc theo trạng thái, thời gian | Số file phải scan, index size, độ trễ |
| Cập nhật | Thay một phần hồ sơ | Mức tranh chấp, lost update, revision |
| Ghi event | Append thay đổi vào journal | Throughput, force latency, queue depth |
| Xóa | Xóa record hoặc đánh dấu tombstone | Semantics khôi phục và retention |
| Backup/restore | Chụp store và khôi phục | RPO, RTO, thời gian kiểm chứng |

Sau đó viết rõ các invariant mà hệ lưu trữ phải bảo vệ:

- Mỗi ID ánh xạ tới tối đa một record hiện hành.
- Hai cập nhật đồng thời không được âm thầm ghi đè nhau.
- Một lần ghi chỉ được xác nhận theo durability level đã công bố.
- Journal có sequence tăng đơn điệu và recovery xác định được record hoàn chỉnh.
- Index có thể được dựng lại hoặc được kiểm tra với nguồn dữ liệu chính.
- Backup có thể restore và đáp ứng RPO/RTO.
- Dữ liệu nhạy cảm được bảo vệ bằng permission, encryption và audit phù hợp.

Đây là hợp đồng để đánh giá hệ thống mới. Nếu không biết invariant nào đang được giữ, việc chuyển sang database có thể chỉ di chuyển dữ liệu mà không khắc phục nguyên nhân.

## 2. Hiểu giới hạn của file persistence

File persistence không có một giới hạn dung lượng cố định áp dụng cho mọi ứng dụng. Giới hạn thực tế phụ thuộc filesystem, thiết bị, backend, số file, kích thước thư mục, cache, cách tổ chức record và workload. Các giới hạn quan trọng thường xuất hiện ở những khía cạnh sau.

### 2.1. Số writer và mức tranh chấp

Một repository dùng single-writer journal có thứ tự commit rõ ràng, nhưng mọi lệnh ghi cuối cùng phải đi qua một writer. Khi producer đến nhanh hơn tốc độ writer force dữ liệu, queue tăng. Khi queue đầy, ứng dụng phải chờ hoặc từ chối request.

Có thể tăng throughput bằng group commit, batch record, buffer và tối ưu layout. Tuy nhiên, các kỹ thuật này không xóa giới hạn cơ bản: một journal có một luồng commit tuần tự. Nếu workload cần nhiều writer độc lập hoặc nhiều node ghi đồng thời, phải thay đổi kiến trúc và protocol.

### 2.2. Transaction xuyên nhiều file

Atomic rename có thể thay thế một file theo một bước publish, nhưng không tạo transaction nguyên tử cho nhiều file. Nếu một nghiệp vụ cần cập nhật record, index, manifest và journal, crash có thể xảy ra giữa các bước. Ứng dụng phải dùng journal, write-ahead log, manifest generation hoặc recovery protocol để hoàn tất hay đảo ngược thay đổi.

Khi nhiều nghiệp vụ cần transaction xuyên nhiều entity, constraint và rollback có thể ngày càng khó tự triển khai. Đây là tín hiệu để xem xét database có transaction engine.

### 2.3. Truy vấn và index

Đọc theo ID từ path xác định thường đơn giản. Truy vấn theo nhiều thuộc tính, sắp xếp, phân trang, lọc kết hợp và cập nhật index làm tăng độ phức tạp. Một index file có thể được dựng lại từ record, nhưng cần xử lý version, consistency, compaction và rebuild time.

Nếu phần lớn chi phí phát triển chuyển sang duy trì secondary indexes, query planner, uniqueness checks và join thủ công, database có thể giảm tổng chi phí.

### 2.4. Nhiều process và nhiều node

FileLock và filesystem lock có semantics phụ thuộc provider. Local filesystem, network filesystem và volume driver có thể khác nhau về locking, cache coherence, rename và force. Một lock hoạt động tốt trên máy developer chưa chắc hoạt động giống trên NFS hoặc CSI volume.

Khi nhiều replica cần ghi vào cùng dữ liệu, một file store có thể cần leader election, fencing token, shared filesystem và quy trình failover. Nếu backend không bảo đảm các semantics đó, database/service có protocol phân tán rõ ràng thường phù hợp hơn.

### 2.5. Durability và recovery

`FileChannel.force` yêu cầu provider đồng bộ dữ liệu, nhưng không tạo replication hoặc backup. Filesystem, controller, network mount và thiết bị có thể có failure mode khác nhau. Một file store cần quy trình snapshot nhất quán, journal recovery, backup ngoài failure domain và restore drill.

Nếu RTO ngắn hơn thời gian replay journal, hoặc RPO yêu cầu dữ liệu không mất khi node/zone gặp sự cố, có thể cần storage backend có replication và failover được quản lý.

### 2.6. Quản trị và bảo mật

File store cần quản lý permission, ownership, encryption, key rotation, retention, audit, capacity, inode, cleanup, backup và restore. Khi số môi trường hoặc team tăng, việc cấp quyền và vận hành thủ công có thể trở thành rủi ro.

Database managed có thể cung cấp một số năng lực này, nhưng cũng mang theo cấu hình IAM, network, backup, patching, migration, connection pooling và chi phí dịch vụ. Không giả định rằng chuyển sang database sẽ làm biến mất công việc vận hành.

## 3. Đo trước khi kết luận

Không ra quyết định dựa trên một lần đo hoặc một ngày tải thấp. Thu thập số liệu theo giờ cao điểm, chu kỳ batch, deploy và backup.

| Chỉ số | Cách đo | Câu hỏi cần trả lời |
|---|---|---|
| Write p50/p95/p99 | Từ lúc submit đến durable acknowledgement | Có vượt SLO không? |
| Read p50/p95/p99 | Theo loại truy vấn | Truy vấn nào chậm và vì sao? |
| Queue depth | Độ sâu queue theo thời gian | Writer có theo kịp producer không? |
| Queue wait time | Thời gian chờ trước khi writer xử lý | Backpressure xảy ra thường xuyên không? |
| Force latency | Thời gian force file/segment | Backend có phải nút thắt không? |
| Lock wait/conflict | Thời gian chờ lock và số lần thất bại | Có tranh chấp giữa process không? |
| File count và directory size | Số file, kích thước thư mục | Metadata operation có chậm không? |
| Index rebuild duration | Thời gian dựng lại index | Recovery có vượt RTO không? |
| Backup duration/age | Thời gian backup và tuổi bản backup | RPO/RTO có đạt không? |
| Restore duration | Từ lúc bắt đầu đến readiness | Có khôi phục trong thời hạn không? |
| I/O errors/corruption | Exception, checksum mismatch, read-only | Có vấn đề về backend không? |
| Storage growth | Byte/ngày và dự báo | Khi nào hết capacity? |

Gắn metric với storage identity, operation type và sequence. Không ghi payload nhạy cảm vào log. Phân biệt thời gian chờ queue, encode, write, force và projection update để biết nút thắt nằm ở đâu.

### 3.1. Dùng SLO, RPO và RTO làm tiêu chí

- **SLO latency:** thời gian tối đa mà thao tác đọc/ghi nên đáp ứng ở percentile đã chọn.
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất tính theo thời gian hoặc sequence.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ sau sự cố.
- **Availability objective:** mức sẵn sàng yêu cầu trong khoảng thời gian xác định.

Ví dụ: nếu yêu cầu là RPO gần bằng 0 cho lỗi một node, chỉ có file trên local disk không đủ. Nếu yêu cầu RTO vài phút nhưng replay journal mất hàng giờ, cần snapshot thường xuyên hơn, phân đoạn log hoặc một backend có recovery nhanh hơn.

Không có ngưỡng file count, dung lượng hay latency chung để quyết định chuyển database. Ngưỡng phải suy ra từ SLO, tăng trưởng, failure domain và chi phí mà tổ chức chấp nhận.

## 4. Các dấu hiệu cho thấy file store đã chạm giới hạn

Một dấu hiệu đơn lẻ chưa nhất thiết buộc phải chuyển hệ lưu trữ. Hãy tìm xu hướng lặp lại và xác định nguyên nhân:

1. **Queue thường xuyên đầy:** producer vượt khả năng commit ngay cả sau khi tối ưu batch/force.
2. **Lock contention tăng:** nhiều process hoặc replica phải chờ một writer, gây request timeout.
3. **Transaction phức tạp:** một nghiệp vụ cập nhật nhiều record và cần atomicity xuyên record.
4. **Truy vấn ngày càng phức tạp:** index thủ công khó duy trì hoặc rebuild vượt thời gian cho phép.
5. **Failover không đạt yêu cầu:** shared filesystem không hỗ trợ lock/rename/force cần thiết.
6. **Recovery vượt RTO:** journal quá dài hoặc backup không thể restore đúng hạn.
7. **RPO không đạt:** snapshot/replication hiện tại không bảo vệ được failure domain yêu cầu.
8. **Chi phí vận hành tăng:** nhiều incident do permission, capacity, corruption, cleanup hoặc migration.
9. **Khả năng audit/authorization thiếu:** cần transaction log, role, row-level policy hoặc audit tập trung.
10. **Tăng trưởng không dự đoán được:** capacity, inode hoặc thời gian scan tăng nhanh hơn năng lực quản trị.

Trước khi quyết định, kiểm tra các nguyên nhân có thể sửa trong file store: queue quá nhỏ, force mỗi record thay vì group commit, quá nhiều file trong một thư mục, index thiếu, record không compact, backup không có barrier hoặc storage volume bị cấu hình sai.

## 5. Phân biệt vấn đề cần tối ưu và vấn đề cần đổi hệ lưu trữ

| Triệu chứng | Có thể tối ưu file store khi | Nên đánh giá chuyển hệ khi |
|---|---|---|
| Ghi chậm | Force policy, batching hoặc layout chưa hợp lý | Single writer vẫn không đạt throughput sau khi tối ưu |
| Đọc chậm | Thiếu index hoặc cache có thể dựng lại | Cần truy vấn đa chiều, join và phân trang phức tạp |
| Queue tăng | Producer burst ngắn, có thể backpressure | Tải liên tục vượt khả năng một writer |
| Nhiều writer | Chỉ có một process và lock ổn định | Nhiều node cần ghi đồng thời |
| Crash recovery lâu | Snapshot/segment chưa được tối ưu | RTO thấp hơn thời gian recovery khả thi |
| Transaction lỗi | Nghiệp vụ chỉ thay một file | Cần transaction nhiều record/file thường xuyên |
| Storage đầy | Retention/compaction chưa đúng | Tăng trưởng vượt năng lực hoặc chi phí backend hiện tại |
| Backup khó | Chưa có snapshot barrier và restore drill | Cần replication/backup managed theo SLA cao hơn |

Điểm quyết định là semantics và SLO, không phải cảm giác rằng một công nghệ mới hiện đại hơn.

## 6. Chọn đích lưu trữ theo workload

Không có một hệ thống thay thế phù hợp cho mọi trường hợp. Một ứng dụng có thể dùng nhiều lớp: database cho metadata/transaction, object storage cho blob lớn và search index cho truy vấn văn bản.

### 6.1. Tiếp tục dùng file persistence

Phù hợp khi:

- Một process hoặc một active writer quản lý store.
- Dữ liệu chủ yếu đọc/ghi theo ID hoặc append tuần tự.
- Transaction có thể giới hạn trong một file hoặc được journal/recovery rõ.
- Không cần query engine phức tạp.
- Backend filesystem có semantics đã kiểm chứng.
- RPO/RTO đạt được bằng snapshot, journal và backup hiện tại.
- Team có khả năng vận hành và kiểm thử file store.

Có thể cải thiện bằng segment rotation, group commit, index có thể rebuild, snapshot, giới hạn record size, queue backpressure và backup tự động.

### 6.2. Chuyển sang embedded database

SQLite hoặc một embedded database phù hợp khi:

- Ứng dụng vẫn chủ yếu chạy trên một máy hoặc một instance active.
- Cần transaction ACID trên nhiều record.
- Cần query, index, constraint và uniqueness.
- Không muốn tự duy trì journal, index và recovery protocol.
- File database nằm trên filesystem local có semantics được hỗ trợ.

Embedded database không tự giải quyết multi-host concurrent writers. Cần kiểm tra mode locking, journal/WAL, backup API, busy timeout và filesystem được hỗ trợ. Không đặt database file trên network filesystem nếu nhà cung cấp không bảo đảm semantics cần thiết.

### 6.3. Chuyển sang relational database server

PostgreSQL, MySQL hoặc hệ quản trị quan hệ tương đương phù hợp khi:

- Nhiều instance cần đọc/ghi cùng dữ liệu.
- Cần transaction xuyên nhiều entity.
- Cần constraint, join, query và index phong phú.
- Cần replication, failover, point-in-time recovery hoặc managed backup.
- Có năng lực vận hành connection pool, schema migration, security và monitoring.

Database server bổ sung network latency, connection management, schema lifecycle, query tuning, backup policy và chi phí hạ tầng. Cần đo tải và kiểm thử failover trên cấu hình thật.

### 6.4. Chuyển blob lớn sang object storage

Object storage phù hợp với file lớn, immutable artifact, ảnh, tài liệu và backup:

- Dữ liệu truy cập theo object key.
- Có thể cần versioning, lifecycle policy, encryption và replication.
- Không cần POSIX directory tree hoặc random in-place update.
- Metadata và quan hệ nghiệp vụ có thể nằm ở database riêng.

Object storage thường không cung cấp semantics giống filesystem như atomic rename hoặc FileLock. Thiết kế theo PUT object, version ID, conditional write/ETag và manifest. Không giả định object store có thể thay trực tiếp một Path.

Khi kết hợp object storage với database, hai nơi không nằm trong cùng một transaction. Một luồng an toàn thường upload blob bằng object key bất biến, xác minh version/checksum, rồi commit metadata trỏ tới object đó trong database. Nếu bước commit database thất bại, object chưa được tham chiếu trở thành orphan và cần lifecycle cleanup. Khi xóa, commit tombstone/metadata trước rồi xóa object theo retention hoặc job bất đồng bộ. Cần có retry và reconciliation cho cả hai chiều.

### 6.5. Dùng distributed key-value hoặc wide-column store

Phù hợp khi:

- Truy cập chủ yếu theo key/partition key.
- Dataset lớn và cần partition/replication nhiều node.
- Query pattern tương đối rõ và ít join.
- Có thể thiết kế consistency theo partition hoặc theo API của hệ thống.

Cần đánh giá partition key, hot key, consistency level, transaction scope, TTL, tombstone, repair và chi phí vận hành. Một hệ key-value phân tán không thay thế relational database nếu nghiệp vụ phụ thuộc nhiều join/constraint.

### 6.6. Dùng log/broker cho luồng event

Message broker hoặc distributed log phù hợp khi cần:

- Nhiều consumer độc lập.
- Event streaming với retention và replay.
- Partition ordering và consumer offset.
- Tách producer khỏi nhiều hệ thống downstream.

Broker không nhất thiết là database truy vấn trạng thái hiện tại. Ứng dụng thường vẫn cần materialized view hoặc database cho query. Phải xác định delivery semantics, idempotent consumer, retention, replay và dead-letter handling.

### 6.7. Dùng search engine cho tìm kiếm

Search engine phù hợp với full-text, relevance ranking, faceting và truy vấn phân tích. Thường nên coi nó là projection có thể rebuild từ nguồn dữ liệu chính, vì index có thể eventual consistent và không thay thế transaction source of truth.

## 7. Bảng so sánh các lựa chọn

| Tiêu chí | File store | Embedded DB | Relational DB server | Object storage | Distributed KV/log |
|---|---|---|---|---|---|
| Vận hành ban đầu | Thấp đến vừa | Thấp đến vừa | Vừa đến cao | Vừa | Cao tùy dịch vụ |
| Multi-writer | Cần tự phối hợp | Có giới hạn theo engine | Có transaction/concurrency | Theo API object | Theo partition/protocol |
| Transaction nhiều record | Tự xây dựng | Có | Có | Thường không | Phụ thuộc sản phẩm |
| Query phức tạp | Tự xây index | SQL/engine query | SQL mạnh | Không phải mục tiêu chính | Hạn chế theo data model |
| Blob lớn | Có thể nhưng khó tối ưu | Không lý tưởng | Thường không lý tưởng | Rất phù hợp | Tùy hệ thống |
| Replication/failover | Tự xây hoặc phụ thuộc volume | Thường giới hạn | Có tùy cấu hình | Thường là tính năng backend | Là năng lực cốt lõi |
| Portability | Cao nếu dùng NIO chuẩn, semantics vẫn khác | Tương đối | Phụ thuộc engine | Phụ thuộc API | Phụ thuộc dịch vụ |
| Recovery | Journal/snapshot do ứng dụng quản lý | Engine quản lý + backup | Engine/backup/PITR | Versioning/replication | Theo protocol/retention |

Bảng này là định hướng, không phải benchmark. Một backend managed có thể giảm gánh nặng vận hành nhưng tạo phụ thuộc dịch vụ; một file store được thiết kế tốt có thể đơn giản và đáng tin cậy hơn database server không được vận hành đúng cách.

## 8. Ma trận quyết định có trọng số

Để tránh chọn theo sở thích, chấm từng phương án theo cùng tiêu chí. Ví dụ thang điểm:

- 1: không đáp ứng hoặc cần workaround lớn.
- 2: đáp ứng một phần, rủi ro cao.
- 3: đáp ứng với cấu hình/vận hành bổ sung.
- 4: đáp ứng tốt.
- 5: phù hợp tự nhiên với workload.

Gán trọng số theo mức quan trọng của yêu cầu:

| Tiêu chí | Trọng số ví dụ |
|---|---:|
| Durability và recovery | 5 |
| Transaction/concurrency | 5 |
| Access pattern/query | 4 |
| Availability/failover | 4 |
| Latency/throughput | 4 |
| Chi phí vận hành | 3 |
| Portability | 2 |
| Tổng chi phí | 3 |

Điểm tổng có thể tính:

\[
\text{Score} = \frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Trong đó \(w_i\) là trọng số và \(s_i\) là điểm của phương án. Không để điểm số che khuất một yêu cầu bắt buộc: nếu một phương án không đạt RPO hoặc không hỗ trợ transaction bắt buộc, loại nó dù tổng điểm cao.

### 8.1. Ví dụ chấm điểm minh họa

Giả sử ứng dụng cần nhiều instance ghi đồng thời, transaction trên nhiều record, query theo nhiều thuộc tính và RPO thấp. Bảng điểm dưới đây chỉ minh họa cách suy nghĩ; điểm thực tế phải dựa trên benchmark và năng lực team:

| Tiêu chí | Trọng số | File store | Embedded DB | Relational DB |
|---|---:|---:|---:|---:|
| Durability/recovery | 5 | 3 | 4 | 4 |
| Transaction/concurrency | 5 | 1 | 3 | 5 |
| Query | 4 | 1 | 4 | 5 |
| Availability/failover | 4 | 1 | 2 | 4 |
| Latency/throughput | 4 | 3 | 4 | 4 |
| Operations | 3 | 3 | 4 | 3 |
| Portability | 2 | 4 | 4 | 3 |
| TCO | 3 | 4 | 3 | 3 |

Theo công thức trên, điểm trung bình có trọng số minh họa lần lượt là 2,30 cho file store, 3,47 cho embedded database và 4,03 cho relational database. Đây chỉ là kết quả của bộ giả định trong ví dụ, không phải benchmark chung. File store vẫn bị loại ngay nếu không đáp ứng multi-writer và failover bắt buộc, dù chi phí vận hành thấp. Relational database là ứng viên mạnh nếu team có thể vận hành và benchmark xác nhận SLO.

## 9. Ví dụ đánh giá một ứng dụng đang dùng file store

Giả sử ứng dụng quản lý hồ sơ khách hàng:

- Mỗi hồ sơ là một record file có ID ổn định.
- Thay đổi được ghi vào append-only journal.
- Một writer thread cấp sequence và force theo group commit.
- Snapshot định kỳ giúp giảm replay.
- Index theo trạng thái được dựng lại từ journal.
- Một instance active chạy trên persistent volume.

Ban đầu, workload chỉ có đọc theo ID, cập nhật hồ sơ và một vài batch import. File store đơn giản, backup dễ và RPO/RTO đạt yêu cầu. Sau một năm, sản phẩm có thêm:

- Sáu replica cần cùng cập nhật hồ sơ.
- Một giao dịch phải cập nhật hồ sơ, hạn mức và audit record cùng lúc.
- Dashboard cần lọc theo trạng thái, vùng, thời gian và sắp xếp.
- Queue writer thường xuyên đầy trong giờ cao điểm.
- Recovery journal gần chạm RTO.

Các thay đổi này không chỉ là tăng dung lượng. Chúng làm thay đổi transaction boundary, topology và access pattern. Tối ưu group commit có thể giảm latency nhưng không tạo transaction nhiều entity hoặc multi-writer an toàn. Một relational database server trở thành đích hợp lý cho metadata và transaction; object storage có thể giữ file đính kèm lớn. Search engine chỉ cần nếu full-text/faceted search vượt khả năng query của database.

Nếu thay đổi chỉ là file đính kèm tăng dung lượng trong khi hồ sơ vẫn được đọc theo ID và journal writer còn đáp ứng SLO, có thể giữ metadata trong file store và chuyển blob sang object storage. Không nhất thiết chuyển toàn bộ hệ thống.

## 10. Có thể mở rộng file store trước khi chuyển không?

Một số cải tiến có thể kéo dài tuổi thọ file persistence:

- Dùng group commit với giới hạn batch size và thời gian.
- Chia journal thành segment để tránh một file vô hạn.
- Tạo snapshot theo sequence barrier.
- Dùng index có version và rebuild path.
- Chia partition theo tenant/key, mỗi partition có một writer.
- Đưa blob lớn sang object storage, giữ metadata trong file store.
- Dùng cache cho read-heavy workload nếu cache có thể dựng lại.
- Tối ưu directory layout để tránh một thư mục có quá nhiều file.
- Giảm fsync không cần thiết nhưng không hạ durability dưới contract.
- Tách backup, compaction và cleanup khỏi critical write path.

Những cải tiến này có giá trị khi bottleneck nằm ở cách triển khai. Nếu nhu cầu cốt lõi đã là multi-writer transaction hoặc query quan hệ phức tạp, thêm nhiều lớp tự xây có thể làm tăng rủi ro và trì hoãn quyết định đúng.

## 11. Chuẩn bị migration: inventory và data contract

Trước khi chuyển, lập inventory:

| Hạng mục | Cần ghi nhận |
|---|---|
| Entity/record | ID, schema version, kích thước, lifecycle |
| Journal | Segment, sequence range, checksum, event types |
| Snapshot | Checkpoint sequence, format, checksum |
| Index | Có thể rebuild không, nguồn dữ liệu chính là gì |
| Tombstone | Cách biểu diễn xóa và retention |
| Idempotency | Operation ID và thời gian giữ deduplication |
| Revision | Optimistic concurrency/version |
| Metadata | Store ID, format version, generation |
| Security | Encryption, access control, key ownership |
| Backup | Bản gần nhất, restore evidence, RPO/RTO |

Định nghĩa data contract giữa source và target: field bắt buộc, null semantics, timezone, numeric precision, encoding, enum mapping, ID stability, version và quy tắc xóa. Không dùng tên file làm khóa nếu tên file có thể thay đổi; chuyển ID logic rõ ràng.

Đối chiếu invariant nghiệp vụ chứ không chỉ đếm số file. Ví dụ: tổng số hồ sơ active theo từng trạng thái, tổng amount theo currency, số operation ID duy nhất và revision cao nhất.

## 12. Chọn chiến lược migration

Có ba chiến lược chính:

| Chiến lược | Khi phù hợp | Rủi ro chính |
|---|---|---|
| Offline/big-bang | Dataset nhỏ, có maintenance window | Downtime, cutover lỗi |
| Snapshot + tail replay | Dataset lớn, downtime ngắn | Cần watermark và replay chính xác |
| Incremental/strangler | Có thể chuyển từng nhóm dữ liệu | Dual-read/write và routing phức tạp |

### 12.1. Offline migration

1. Dừng nhận write mới.
2. Drain writer queue và force journal.
3. Ghi checkpoint cuối K.
4. Export snapshot và record tới K.
5. Import vào target.
6. Verify count, checksum và invariant.
7. Chuyển ứng dụng sang target.
8. Mở traffic và theo dõi.

Đây là cách đơn giản nhất để bảo đảm không có delta phát sinh trong lúc copy, nhưng downtime phải nằm trong maintenance window.

### 12.2. Snapshot cộng tail replay

Với downtime ngắn:

1. Chọn sequence watermark K đã commit.
2. Tạo snapshot nhất quán tại K.
3. Copy dữ liệu nền tới target.
4. Trong lúc copy, source tiếp tục nhận write và append journal.
5. Replay các event từ K+1 tới watermark mới.
6. Tạm ngừng write, drain queue và force source tại sequence M.
7. Replay phần còn lại tới M.
8. Verify target đã apply tới M.
9. Fence source writer và chuyển write/read sang target.

Watermark phải là sequence commit đã durable, không phải sequence đã được cấp nhưng chưa force. Target phải áp dụng event idempotently để replay lại sau crash không tạo duplicate.

### 12.3. Strangler migration

Có thể chuyển từng tenant hoặc partition:

- Một routing layer quyết định tenant nào còn ở file store và tenant nào ở target.
- Mỗi partition có owner rõ ràng.
- Migration ghi nhận watermark riêng.
- Read path có thể shadow-read và so sánh kết quả.
- Chỉ cutover partition sau khi target đạt invariant.

Không chuyển cùng một entity theo hai writer độc lập. Nếu dual-write bắt buộc, cần outbox/journal làm nguồn sự thật và consumer idempotent; tránh hai thao tác write không có transaction rồi hy vọng cả hai luôn thành công.

## 13. Tránh dual-write không nhất quán

Mẫu nguy hiểm:

~~~text
write file store
write database
return success
~~~

Nếu process crash sau bước đầu, file store và database lệch nhau. Đảo thứ tự chỉ đổi hướng của lỗi.

Các lựa chọn an toàn hơn:

1. **Một source of truth + asynchronous replication:** commit vào source chính, append event/outbox trong cùng durability boundary, worker chuyển event sang target idempotently.
2. **Write freeze + snapshot + tail replay:** phù hợp cutover có thời điểm dừng ghi ngắn.
3. **Transactional dual-write do hệ thống đích hỗ trợ:** chỉ dùng khi có transaction thực sự bao phủ cả hai nơi; không tự giả định.

Trong migration, hãy ghi rõ hệ thống nào là source of truth tại mỗi giai đoạn. Nếu target nhận write trước khi có đường đồng bộ ngược, rollback về source có thể làm mất các write mới.

## 14. Ví dụ pipeline snapshot và replay

Giả sử journal có sequence liên tục và target hỗ trợ upsert idempotent theo operation ID:

~~~text
1. Freeze checkpoint K
2. Export snapshot at K
3. Import records to target
4. Replay events where sequence > K
5. Compare source and target at watermark M
6. Stop source writer and capture final watermark N
7. Replay M+1..N
8. Fence source and switch traffic
~~~

Pseudocode:

~~~java
long baseSequence = source.createConsistentSnapshot();
target.importSnapshot(source.exportSnapshot(baseSequence));

long replayedThrough = baseSequence;
while (replayedThrough < cutoverWatermark) {
    List<JournalEvent> batch =
        source.readEventsAfter(replayedThrough, 1_000);
    if (batch.isEmpty()) {
        break;
    }
    target.applyIdempotently(batch);
    replayedThrough = batch.get(batch.size() - 1).sequence();
    checkpointStore.save(replayedThrough);
}
~~~

Đây là pseudocode mô tả tiến trình. createConsistentSnapshot phải chụp projection và sequence barrier nhất quán; applyIdempotently phải xử lý duplicate operation/event; checkpoint migration phải được lưu bền vững để worker tiếp tục sau restart.

Nếu có delete, event xóa/tombstone cũng phải được replay. Không chỉ copy những file còn tồn tại ở thời điểm export, vì làm vậy có thể hồi sinh record đã xóa trong lúc migration.

## 15. Shadow read và xác minh kết quả

Trước khi chuyển read traffic, có thể đọc song song:

1. Request thật đọc từ source.
2. Một bản shadow query đọc target với cùng key/criteria.
3. So sánh kết quả đã chuẩn hóa.
4. Ghi metric về mismatch, không trả shadow result cho user.

Không shadow-write các mutation nghiệp vụ nếu target chưa phải owner. Shadow read cần giới hạn tỷ lệ và tải để không làm quá tải target.

Các phép kiểm tra:

- Record count theo partition và trạng thái.
- Checksum theo record hoặc theo batch.
- Sequence high-water mark.
- Revision/version của từng entity.
- Tổng hợp nghiệp vụ (sum/count/group).
- Tombstone và deletion semantics.
- Một tập sample ID được chọn có chủ đích.
- Query pagination và sort order.
- Idempotency result cho operation đã xử lý.

Mismatches phải được phân loại: thiếu record, duplicate, stale revision, field mapping, timezone/precision, index lag hoặc lỗi query. Không cutover khi mismatch chưa giải thích được.

## 16. Cutover và rollback

Runbook cutover nên có người chịu trách nhiệm, thời điểm freeze, điều kiện go/no-go và cách quay lại.

### Go/no-go trước cutover

- Target đã apply tới final source watermark.
- Count/checksum/invariant đạt.
- Read/write latency của target đạt SLO.
- Backup target có và restore đã thử.
- Permission, encryption, audit và alert hoạt động.
- Connection pool, rate limit và capacity đã kiểm thử.
- Source được fence để không nhận write sau cutover.
- Có kế hoạch rollback và hiểu rõ giới hạn dữ liệu phát sinh sau cutover.

### Rollback cần một sự thật quan trọng

Rollback image hoặc cấu hình không tự rollback dữ liệu. Nếu target đã nhận write mới, source cũ không có các write đó. Có ba cách:

- Giữ write freeze cho tới khi xác nhận target ổn định.
- Đồng bộ ngược target về source bằng protocol idempotent và watermark.
- Chấp nhận rollback chỉ cho read traffic, giữ target làm source of truth và sửa lỗi forward.

Chọn cách trước cutover. Không hứa “rollback trong vài phút” nếu không có đường đưa dữ liệu mới quay lại.

## 17. Giữ file store sau migration như backup hay bỏ hẳn?

Sau cutover, có thể giữ source ở chế độ read-only trong thời gian retention để đối chiếu hoặc rollback. Nhưng phải:

- Fence writer cũ.
- Đặt rõ thời hạn giữ và owner.
- Mã hóa, hạn chế quyền truy cập và kiểm soát PII.
- Không để ứng dụng vô tình ghi lại vào source.
- Backup source theo policy nếu cần.
- Chỉ xóa sau khi retention, audit và restore obligations kết thúc.

File store read-only không thay thế backup độc lập. Nếu cả source và backup nằm cùng volume hoặc failure domain, một sự cố có thể làm mất cả hai.

## 18. Đánh giá tổng chi phí sở hữu (TCO)

So sánh chi phí trong cùng khoảng thời gian, ví dụ 12 hoặc 36 tháng:

| Nhóm chi phí | File persistence | Hệ thống thay thế |
|---|---|---|
| Compute/storage | Volume, node, IOPS | Instance/service, storage, IOPS |
| Engineering | Journal, lock, index, recovery, tooling | Schema, query, migration, client integration |
| Operations | Backup, restore, capacity, incident response | Patching, replication, failover, monitoring |
| Reliability | Tự kiểm thử filesystem semantics | SLA/provider limits và cấu hình dịch vụ |
| Security | Permission, key, audit tự quản | IAM, network, database roles, key management |
| Migration | Không cần nếu giữ nguyên | Export/import, dual-run, downtime và verification |
| Vendor/platform | Thấp hơn nếu dùng filesystem chuẩn | Có thể tăng phụ thuộc dịch vụ |

Đừng chỉ so giá storage/GB. Tính cả thời gian kỹ sư, thời gian xử lý incident, downtime, backup retention, egress, license, on-call và chi phí đào tạo.

## 19. Quy trình ra quyết định

Một quy trình thực tế:

1. Viết data contract và invariant.
2. Thu thập workload metrics trong giờ cao điểm.
3. Đối chiếu SLO, RPO, RTO và failure domain.
4. Xác định vấn đề do cấu hình hay do giới hạn kiến trúc.
5. Liệt kê ít nhất hai phương án, bao gồm tiếp tục dùng file store.
6. Loại phương án không đạt yêu cầu bắt buộc.
7. Benchmark workload đại diện trên ứng viên còn lại.
8. Tính TCO và rủi ro vận hành.
9. Thực hiện proof of concept với dữ liệu ẩn danh.
10. Viết migration/rollback plan trước khi chốt công nghệ.

Decision record nên lưu: bối cảnh, lựa chọn, phương án đã cân nhắc, lý do, giả định, số liệu, rủi ro, owner và điều kiện xem xét lại. Điều kiện xem xét lại có thể là tăng số writer, RPO mới, queue saturation kéo dài hoặc recovery vượt RTO.

## 20. Bài thực hành đánh giá

Một dịch vụ lưu trữ hồ sơ đang chạy một JVM trên một persistent volume. Nó dùng:

- Một record file cho mỗi hồ sơ.
- Một append-only journal có sequence và checksum.
- Một writer thread cùng bounded queue.
- Group commit mỗi batch.
- Snapshot mỗi ngày.
- Index được dựng lại khi startup.
- Backup hàng đêm sang một failure domain khác.

Yêu cầu mới từ sản phẩm:

1. Ba application instance cùng cập nhật hồ sơ.
2. Một nghiệp vụ phải cập nhật hồ sơ và hạn mức trong một transaction.
3. Dashboard lọc theo nhiều thuộc tính và cần p95 dưới 150 ms.
4. RTO giảm từ 2 giờ xuống 10 phút.
5. Dữ liệu file đính kèm tăng nhanh nhưng chủ yếu đọc nguyên file.

Hãy hoàn thành các bước:

**Bước A — Xác định vấn đề**

- Phân loại yêu cầu nào liên quan concurrency, transaction, query, recovery và blob storage.
- Chỉ ra yêu cầu nào file store hiện tại có thể đáp ứng bằng tối ưu.
- Chỉ ra yêu cầu nào đòi hỏi semantics mới.

**Bước B — Chọn kiến trúc**

Đánh giá ít nhất ba phương án:

- Giữ file store và partition theo tenant.
- Chuyển metadata/transaction sang relational database, blob sang object storage.
- Dùng embedded database cho mỗi instance với cơ chế replication riêng.

Nêu rõ phương án nào bị loại và vì sao. Không chọn chỉ dựa trên tổng điểm nếu vi phạm một yêu cầu bắt buộc.

**Bước C — Đề xuất migration**

- Chọn snapshot sequence K.
- Xác định cách replay journal sau K.
- Thiết kế idempotency và tombstone.
- Đặt điều kiện shadow-read và go/no-go.
- Xác định source of truth trước, trong và sau cutover.
- Viết rollback path khi target đã nhận write mới.

**Bước D — Xác định bằng chứng**

Liệt kê metric, checksum, count và invariant cần kiểm tra. Nêu ai xác nhận kết quả và khi nào có thể xóa source cũ.

## 21. Ví dụ kết luận cho bài thực hành

Một đề xuất hợp lý có thể là:

- Dùng relational database làm source of truth cho metadata, hồ sơ, hạn mức và transaction nhiều record.
- Chuyển file đính kèm lớn sang object storage, lưu object key/version trong database.
- Giữ journal hoặc outbox ở transaction boundary của database để phát event cho downstream.
- Dùng search index làm projection nếu dashboard/full-text cần.
- Chỉ giữ file store cũ read-only trong thời gian đối chiếu và rollback window.

Lý do: yêu cầu mới tập trung vào multi-writer, transaction nhiều entity và query đa thuộc tính. Đây là các năng lực database cung cấp tự nhiên hơn việc tiếp tục mở rộng protocol file store. Object storage phù hợp với blob immutable. Outbox bảo đảm event được phát từ transaction đã commit, còn consumer idempotent xử lý replay.

Khi upload file đính kèm, tạo object key bất biến và upload trước; chỉ lưu tham chiếu vào database sau khi xác minh object version/checksum. Nếu transaction metadata thất bại, một job reconciliation sẽ dọn object mồ côi sau khoảng retention. Khi xóa hồ sơ, ghi tombstone trong database rồi xóa blob bất đồng bộ theo policy để tránh metadata trỏ tới object đã mất.

Đề xuất này vẫn phải được benchmark với dữ liệu đại diện, kiểm thử backup/restore và xác nhận khả năng vận hành database. Nếu tổ chức không thể vận hành database server, có thể chọn managed service và tính chi phí/phụ thuộc tương ứng.

## 22. Những quyết định sai thường gặp

| Quyết định | Vì sao rủi ro | Cách làm tốt hơn |
|---|---|---|
| Chuyển database chỉ vì file count lớn | File count không tự chứng minh bottleneck | Đo metadata latency, lookup và directory layout |
| Giữ file store dù cần multi-writer transaction | Protocol tự xây tăng phức tạp và rủi ro | Chọn engine có transaction/concurrency phù hợp |
| Dual-write file và DB rồi trả success | Crash có thể làm hai nguồn lệch | Chọn source of truth, outbox hoặc snapshot + replay |
| Copy file trong khi writer vẫn chạy mà không có barrier | Snapshot có thể thiếu hoặc cắt record | Chụp tại sequence watermark |
| Chỉ so tổng số record | Có thể cùng count nhưng sai nội dung | Checksum, revision, invariant và sample reads |
| Rollback code mà không rollback data | Target đã nhận write mới | Đồng bộ ngược hoặc forward-fix |
| Xóa source ngay sau cutover | Mất bằng chứng và đường phục hồi | Giữ read-only theo retention đã định |
| Coi object storage như filesystem | Không có rename/lock semantics tương đương | Dùng object version và conditional operation |

## 23. Checklist trước khi phê duyệt chuyển hệ lưu trữ

- Workload và access pattern đã được đo.
- Data contract, invariant và transaction boundary đã được viết.
- SLO, RPO, RTO và failure domain đã rõ.
- Đã phân biệt bottleneck cấu hình với giới hạn kiến trúc.
- Đã đánh giá phương án tiếp tục dùng file store.
- Đích mới đáp ứng mọi yêu cầu bắt buộc.
- Benchmark dùng dữ liệu và concurrency đại diện.
- TCO bao gồm engineering, operations và migration.
- Source of truth ở từng giai đoạn được xác định.
- Snapshot/watermark và tail replay đã được kiểm thử.
- Idempotency, tombstone và revision được bảo toàn.
- Shadow-read mismatch đã được giải thích.
- Backup/restore target đã được thử.
- Cutover có owner, go/no-go và rollback plan.
- Source cũ được fence và có retention/cleanup policy.
- Có metric và decision record để xem xét lại sau này.

## Kết luận

Giữ file persistence khi workload phù hợp với truy cập theo ID hoặc append tuần tự, một writer có thể đáp ứng tải, transaction có ranh giới rõ và backup/recovery đạt RPO/RTO. Tối ưu queue, group commit, index, segment và snapshot khi bottleneck còn nằm trong cách triển khai. Đánh giá chuyển hệ khi yêu cầu cốt lõi đổi sang multi-writer, transaction nhiều record, query phức tạp, failover nhiều node hoặc recovery nhanh hơn khả năng của file store. Chọn đích theo data model và workload: embedded database cho transaction cục bộ, relational database cho multi-writer và quan hệ, object storage cho blob, distributed KV/log cho partitioned access hoặc event streaming, search engine cho projection tìm kiếm. Migration phải có source of truth, watermark, replay idempotent, kiểm chứng invariant, cutover có fencing và rollback có xét đến write mới. Quyết định tốt là quyết định dựa trên số liệu và semantics cần bảo vệ, không phải dựa trên kích thước dữ liệu hoặc xu hướng công nghệ.
