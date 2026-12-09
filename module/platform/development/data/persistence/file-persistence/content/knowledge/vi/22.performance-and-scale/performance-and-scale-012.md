# Nhận diện giới hạn cần chuyển sang cơ sở dữ liệu hoặc kho đối tượng

Lưu trữ bằng tệp trong Java có thể rất hiệu quả khi dữ liệu có cấu trúc đơn giản, số writer được kiểm soát, cách truy cập chủ yếu là tuần tự hoặc theo key đã biết, và một ứng dụng có thể quản lý vòng đời file. Tuy nhiên, khi số người dùng, số tiến trình, dung lượng, nhu cầu truy vấn hoặc yêu cầu sẵn sàng tăng lên, chi phí tự xây index, khóa, transaction, backup và phục hồi có thể vượt lợi ích của cách lưu trữ này.

Không nên chuyển hệ thống chỉ vì một tệp đã lớn hoặc vì database nghe có vẻ dễ mở rộng hơn. Cần xác định giới hạn thực sự: metadata filesystem, độ trễ I/O, contention giữa writer, nhu cầu truy vấn, thời gian recovery, khả năng chia sẻ dữ liệu giữa máy, hay chi phí vận hành. Sau đó chọn đúng đích:

- **Cơ sở dữ liệu** phù hợp khi cần transaction trên nhiều record, truy vấn theo nhiều tiêu chí, index, ràng buộc dữ liệu, nhiều writer đồng thời và quản lý concurrency.
- **Kho đối tượng** phù hợp khi dữ liệu chủ yếu là blob lớn hoặc artifact bất biến, cần dung lượng lớn, phân phối, lifecycle và truy cập qua API.
- **Kiến trúc kết hợp** thường phù hợp khi metadata cần transaction/query nhưng nội dung nhị phân lớn cần được lưu riêng trong object store.

Bài này đưa ra cách đo giới hạn, so sánh lựa chọn, thiết kế kiến trúc kết hợp, và chuyển dữ liệu an toàn từ file store sang database hoặc object store. Mục tiêu là chọn nơi lưu trữ theo workload và SLO thực tế, không theo cảm tính.

## 1. Khi nào lưu trữ bằng tệp vẫn là lựa chọn tốt?

File persistence thường phù hợp khi phần lớn điều kiện sau đúng:

- Một tiến trình hoặc một nhóm writer nhỏ có thể được tuần tự hóa.
- Dữ liệu có cấu trúc đơn giản, ví dụ append-only log, snapshot, cache, cấu hình hoặc artifact.
- Truy cập chủ yếu là đọc tuần tự, đọc theo offset, hoặc lookup qua index nhỏ đã kiểm soát.
- Kích thước và số lượng file có thể dự đoán.
- Một máy hoặc một volume có thể đáp ứng throughput, capacity và availability.
- Có thể kiểm thử và vận hành backup, recovery, compaction, locking và cleanup.
- Không cần truy vấn tùy ý trên nhiều thuộc tính hoặc transaction phức tạp.

Ví dụ, ứng dụng desktop lưu một catalog cục bộ, một service đơn node ghi journal append-only, hoặc một công cụ build lưu cache theo content hash có thể hoạt động rất tốt với tệp.

Điều cần đánh giá không phải là “file có mở rộng được không?” mà là “đội ngũ có thể tiếp tục đảm bảo tính đúng, độ trễ, khả năng phục hồi và chi phí khi workload tăng không?”. Một kho file được thiết kế tốt có thể phục vụ lâu dài; một kho file không có giới hạn file count, recovery plan hay ownership rõ ràng có thể trở thành gánh nặng ngay khi dữ liệu còn nhỏ.

## 2. Những dấu hiệu cho thấy đã chạm giới hạn

Không có một ngưỡng dung lượng chung cho mọi hệ thống. Các dấu hiệu có giá trị hơn thường xuất hiện ở nhiều lớp:

| Lớp | Dấu hiệu | Tác động |
|---|---|---|
| Capacity | Volume thường xuyên gần đầy; tăng trưởng vượt kế hoạch | Không còn headroom cho compaction, backup hoặc recovery |
| Latency | P95/P99 đọc, ghi hoặc force vượt SLO | Request chậm dù throughput trung bình còn thấp |
| Concurrency | Lock wait tăng, writer phải xếp hàng, timeout do contention | Không tận dụng được CPU và I/O song song |
| Metadata | Mở file, stat, rename, scan directory ngày càng chậm | Quản lý hàng triệu file trở thành bottleneck |
| Query | Cần nhiều index phụ, join hoặc lọc nhiều thuộc tính | Ứng dụng tự xây một database không đầy đủ |
| Recovery | Thời gian scan journal, rebuild index hoặc restore vượt RTO | Sự cố kéo dài hơn mức nghiệp vụ chấp nhận |
| Distribution | Nhiều máy cần đọc/ghi cùng dữ liệu | Phải tự giải quyết cache coherence, lock và replication |
| Operations | Backup, retention, cleanup và sửa corruption cần nhiều thao tác thủ công | Chi phí vận hành tăng nhanh theo quy mô |
| Availability | Một volume hoặc host là điểm lỗi đơn | Mất máy có thể làm toàn bộ service ngừng |

Một dấu hiệu đơn lẻ chưa đủ để kết luận phải chuyển. Ví dụ P99 tăng có thể do antivirus scan, page cache lạnh, disk throttling, lock sai phạm vi hoặc backup chạy cùng lúc. Cần đo và xác định nguyên nhân trước.

## 3. Đo workload trước khi quyết định

Ghi nhận ít nhất:

- Read/write operations per second và bytes per second.
- P50, P95, P99 và max latency cho read, write, force, lock wait và end-to-end request.
- Kích thước record/blob trung bình, phân vị và cực đại.
- Tỷ lệ đọc/ghi, random/sequential, append/update/delete.
- Số file, số directory entry, số open handle và số mapping đang hoạt động.
- Số writer/process/host đồng thời.
- Lock hold time, lock queue length và conflict rate.
- Dung lượng logical, dung lượng physical, growth rate và retention.
- Thời gian backup, restore, replay journal, rebuild index và compaction.
- Error rate: ENOSPC, permission, sharing violation, checksum mismatch, timeout và I/O exception.

Phân tách latency theo từng stage. Nếu thời gian request chủ yếu nằm ở serialization, network hoặc lock wait thì đổi storage engine có thể không giải quyết nguyên nhân. Nếu `force()` chiếm phần lớn latency và mỗi request buộc phải force một lần, có thể xem xét batching/group commit trước khi chuyển.

Đo trong các trạng thái cache khác nhau:

- Warm cache: dữ liệu thường được đọc lại từ page cache.
- Cold cache: dữ liệu phải lấy từ storage.
- Peak concurrency: nhiều request và background task cùng chạy.
- Maintenance window: compaction, backup, cleanup hoặc index rebuild hoạt động.

Benchmark chỉ chạy một thread trên cache nóng thường đánh giá quá cao năng lực production.

## 4. Dự báo capacity và recovery

Tính tăng trưởng theo dữ liệu thực tế:

~~~text
dailyGrowth = averageBytesWrittenPerDay
retainedBytes = dailyGrowth * retentionDays
requiredCapacity =
    retainedBytes
    + activeData
    + indexAndMetadata
    + compactionHeadroom
    + backupStaging
~~~

Đây là mô hình sơ bộ. Cần tính cả write amplification, bản sao backup, temporary generation, journal chưa checkpoint và filesystem overhead. Nếu hệ thống tạo file nhỏ cho mỗi record, số lượng inode/directory entry có thể chạm giới hạn trước khi volume hết byte.

Đo recovery bằng dữ liệu gần với worst case:

- Journal lớn nhất cần replay.
- Index lớn nhất cần rebuild.
- Số file lớn nhất cần enumerate và verify.
- Backup restore từ nơi lưu thực tế.
- Tốc độ tải dữ liệu qua mạng nếu backup ở remote storage.

RTO không chỉ là thời gian copy file. Nó gồm phát hiện lỗi, cấp tài nguyên, restore, validate, replay, rebuild index, publish và mở lại traffic. Nếu thời gian recovery dự kiến đã vượt RTO, đó là tín hiệu kiến trúc cần thay đổi.

## 5. Chuyển sang database khi vấn đề là dữ liệu có cấu trúc và transaction

Cơ sở dữ liệu thường là lựa chọn tốt hơn khi workload cần:

- Nhiều writer cập nhật cùng tập record.
- Transaction nguyên tử trên nhiều record hoặc nhiều bảng.
- Unique constraint, foreign key và invariant được kiểm tra tập trung.
- Query theo nhiều field, sort, pagination, aggregate hoặc join.
- Index có thể cập nhật đồng bộ cùng transaction.
- Isolation level và concurrency control rõ ràng.
- Replication, failover, backup và recovery do nền tảng quản lý.
- Nhiều ứng dụng cần chia sẻ cùng nguồn dữ liệu.

Ví dụ, một hệ thống đơn hàng cần cập nhật trạng thái đơn, tồn kho, thanh toán và lịch sử thay đổi trong cùng transaction. Nếu tự triển khai trên nhiều file, ứng dụng phải tự xây journal, lock, recovery, index consistency và quy tắc retry. Database thường cung cấp primitive phù hợp hơn.

Database không tự động giải quyết mọi vấn đề. Query không có index vẫn có thể chậm; transaction quá dài vẫn gây lock contention; schema và index migration vẫn cần kế hoạch; database cũng có giới hạn connection, storage, IOPS và chi phí. Chuyển chỉ có ích khi mô hình dữ liệu và access pattern phù hợp.

## 6. Chuyển sang object store khi dữ liệu là blob hoặc artifact

Object store phù hợp khi dữ liệu chủ yếu là:

- File lớn như ảnh, video, tài liệu, archive, model, backup hoặc build artifact.
- Nội dung ghi một lần hoặc thay bằng object version mới thay vì cập nhật từng byte.
- Được đọc qua key/object ID, tải xuống hoặc range request.
- Có nhu cầu retention, versioning, lifecycle, replication hoặc phân phối qua nhiều vùng.
- Không cần transaction tùy ý trên nhiều byte range hoặc nhiều object.

Object store cung cấp namespace theo key và API qua network. Nó không giống filesystem POSIX: thường không có thao tác sửa một đoạn file tại chỗ, rename có thể không phải thao tác atomic, directory có thể chỉ là prefix logic, và consistency semantics phụ thuộc nhà cung cấp.

Nếu ứng dụng cần sửa một phần nội dung thường xuyên hoặc dùng random write theo offset, object store có thể không phù hợp làm storage engine trực tiếp. Thường nên tạo object mới rồi đổi metadata reference trong database.

## 7. Khi nào nên dùng NAS hoặc shared filesystem?

Shared filesystem như NFS/SMB có thể là bước phù hợp nếu vấn đề chính là cần chia sẻ file giữa một số host nhưng ứng dụng vẫn cần API filesystem. Tuy nhiên, nó không tự biến file store thành database:

- Lock semantics và lease behavior phụ thuộc server/client/mount option.
- Cache coherence có thể khác local disk.
- Latency và failure mode có thêm network.
- Rename, fsync và file locking cần kiểm thử trên môi trường triển khai.
- Nhiều writer vẫn cần transaction protocol ở tầng ứng dụng.

Chọn shared filesystem khi workload thực sự là file-oriented và nhà cung cấp đáp ứng semantics cần thiết. Nếu ứng dụng cần transaction/query/concurrency ở mức record, database thường phù hợp hơn.

## 8. Ma trận lựa chọn nhanh

| Nhu cầu chính | File store | Database | Object store |
|---|---|---|---|
| Append-only log cục bộ | Rất phù hợp | Có thể phù hợp | Ít phù hợp cho append liên tục |
| Transaction nhiều record | Tự xây, phức tạp | Rất phù hợp | Không phù hợp làm transaction engine |
| Query theo nhiều field | Cần tự xây index | Rất phù hợp | Thường cần catalog/index riêng |
| Blob lớn, bất biến | Có thể dùng nhưng khó phân phối/lifecycle | Có thể lưu nhưng thường tốn kém/không tối ưu | Rất phù hợp |
| Random update nhỏ trên record | Phù hợp nếu concurrency thấp | Rất phù hợp | Thường không phù hợp |
| Phân phối tải download | Cần tự triển khai | Không phải mục tiêu chính | Rất phù hợp |
| Nhiều writer đồng thời | Cần lock/protocol riêng | Có transaction/concurrency control | Thường cần conditional write hoặc metadata DB |
| Backup/version retention của blob | Tự xây | Theo tính năng DB | Thường có lifecycle/versioning |
| Single-node cache/config | Rất phù hợp | Có thể quá nặng | Có thể quá nặng |

Ma trận chỉ là định hướng. Hãy xác minh consistency, latency, availability, quota, pricing, backup/restore và API thực tế của nền tảng định chọn.

## 9. Kiến trúc kết hợp: database cho metadata, object store cho nội dung

Nhiều hệ thống không cần chuyển toàn bộ dữ liệu sang một nơi. Một mô hình phổ biến:

~~~mermaid
flowchart LR
    A[Ứng dụng Java] --> B[Database]
    A --> C[Object Store]
    B --> D[Metadata, owner, status, object key, checksum]
    C --> E[Blob bất biến]
    B --> F[Transaction, index, query]
    C --> G[Lifecycle, versioning, replication]
~~~

Database lưu:

- ID nghiệp vụ và owner/tenant.
- Object key và version ID.
- Content type, size, checksum.
- Trạng thái upload/validation/availability.
- Quyền truy cập, retention và metadata có thể truy vấn.
- Quan hệ giữa blob với các entity khác.

Object store lưu byte payload. Database trở thành nơi điều phối metadata và trạng thái nghiệp vụ; object store giữ nội dung lớn. Không lưu đường dẫn filesystem cục bộ vào database nếu object key là định danh ổn định hơn.

Mô hình này tránh nhồi blob lớn vào database khi workload chủ yếu tải xuống, đồng thời tránh tự xây query engine và transaction cho metadata trong file store.

## 10. Đừng chuyển trước khi hiểu bottleneck

Trước khi migration, thử các cải tiến có chi phí thấp hơn nếu chúng giải quyết đúng nguyên nhân:

- Giảm số file nhỏ bằng segment hoặc container file.
- Dùng bounded directory fan-out thay vì một thư mục chứa hàng triệu entry.
- Dùng append-only journal và checkpoint.
- Cache index hoặc metadata có giới hạn.
- Batch write và group commit nếu semantics cho phép.
- Giảm thời gian giữ lock; chuẩn hóa lock ordering.
- Dùng immutable generation để giảm in-place rewrite.
- Tối ưu serialization và record size.
- Tách backup/compaction khỏi giờ cao điểm.
- Dùng SSD hoặc storage class phù hợp.

Sau mỗi thay đổi, đo lại cùng workload và SLO. Nếu chi phí duy trì những cơ chế này ngày càng giống một database thu nhỏ, đó là dấu hiệu nên chuyển sang nền tảng có sẵn các primitive tương ứng.

## 11. Đặt tiêu chí chuyển đổi theo SLO, không theo con số chung

Đặt ngưỡng dựa trên yêu cầu hệ thống:

| Tiêu chí | Ví dụ câu hỏi cần trả lời |
|---|---|
| Latency | P99 write/force có vượt ngân sách request liên tục không? |
| Throughput | Peak load có còn headroom cho backup và recovery không? |
| Concurrency | Lock wait có chiếm phần đáng kể của request không? |
| Capacity | Với growth hiện tại, volume còn đủ headroom trong chu kỳ mua sắm không? |
| Recovery | Restore và replay có hoàn tất trong RTO không? |
| Data loss | RPO có thể đạt được với force/backup hiện tại không? |
| Availability | Một host/volume lỗi có làm service mất khả năng phục vụ không? |
| Operations | Có cần trực ca và thao tác thủ công thường xuyên để giữ consistency không? |

Không dùng một quy tắc như “trên 100 GB phải dùng database”. Một file 500 GB append-only trên một host có thể vận hành đơn giản hơn hàng triệu file 10 KB có nhiều writer và query phức tạp.

## 12. Định nghĩa workload đích

Trước khi chọn nền tảng, mô tả từng loại dữ liệu:

| Loại | Ví dụ | Access pattern | Ứng viên |
|---|---|---|---|
| Metadata nghiệp vụ | owner, status, timestamp, tags | Query/filter/update/transaction | Database |
| Blob bất biến | ảnh, PDF, archive | Put/get/range download | Object store |
| Event/journal | thay đổi tuần tự | Append, replay, retention | File log hoặc event/log platform |
| Index/cache dẫn xuất | lookup key → offset | Rebuildable, read-heavy | File/index hoặc cache/search engine |
| Cấu hình cục bộ | config của một node | Read-mostly | File store |
| Backup/snapshot | bản phục hồi theo thời điểm | Write once, read rarely | Object store hoặc backup platform |

Một module có thể giữ file cho journal, database cho metadata và object store cho payload. Chuyển theo data class giúp giảm phạm vi migration và cho phép chọn đúng semantics.

## 13. Chọn database theo mô hình truy cập

Khi cần database, chọn theo query và consistency:

- Relational database phù hợp dữ liệu có quan hệ, constraint, join và transaction rõ.
- Key-value store phù hợp lookup theo key và access pattern đã biết.
- Document database phù hợp record có cấu trúc linh hoạt và query theo document field.
- Search engine phù hợp full-text/search ranking; thường không nên là nguồn dữ liệu chuẩn duy nhất nếu cần transaction nghiệp vụ.

Đừng chọn theo tên công nghệ trước khi mô tả query. Hãy liệt kê:

- Các query quan trọng và tần suất.
- Filter, sort, pagination và aggregate.
- Transaction boundary.
- Unique/foreign-key/business constraints.
- Consistency cần cho read-after-write.
- Số writer và conflict behavior.
- Data retention và archival.

Đưa các query thật vào thử nghiệm với schema và index dự kiến. Một database có thể chạy rất tốt nếu index đúng, hoặc chậm hơn file store nếu query plan và schema không phù hợp.

## 14. Chọn object store theo semantics của blob

Đánh giá:

- Kích thước object và multipart upload threshold.
- Có cần range read, streaming hay download qua CDN không?
- Có versioning, retention lock, lifecycle transition và replication không?
- API có hỗ trợ conditional create/update theo version hoặc ETag không?
- Consistency sau PUT/DELETE và list semantics ra sao?
- Có giới hạn request rate, object size, key length hoặc metadata không?
- Chi phí storage, request, retrieval, egress và replication là bao nhiêu?
- Có thể tải toàn bộ dữ liệu ra khi đổi nhà cung cấp không?

Không suy ra rằng object store hỗ trợ atomic rename như filesystem. Một số dịch vụ mô phỏng rename bằng copy rồi delete; khoảng giữa hai thao tác có thể để lại hai object hoặc không có object ở key đích. Thiết kế key bất biến và cập nhật reference trong database sẽ dễ kiểm soát hơn.

## 15. Định danh object ổn định

Tránh dùng tên file do người dùng cung cấp trực tiếp làm object key. Sinh key từ ID nội bộ hoặc content hash:

~~~text
tenant/42/documents/01J.../versions/0003
blobs/sha256/ab/cd/abcdef...
exports/2026/12/run-...
~~~

Key cần:

- Không chứa path traversal hoặc ký tự điều khiển.
- Có namespace/tenant rõ nếu cần isolation.
- Không phụ thuộc đường dẫn máy cục bộ.
- Không thay đổi khi display name đổi.
- Có version hoặc content hash nếu cần immutable object.

Nếu dùng content-addressed key, xác minh checksum khi upload và download. Cần cân nhắc việc cùng nội dung giữa tenant có thể làm lộ sự tồn tại của object; namespace và quyền truy cập vẫn phải theo policy.

## 16. Giao thức upload blob kết hợp database

Database transaction và object upload thường không nằm trong cùng một distributed transaction. Không thể giả định hai thao tác cùng commit hoặc cùng rollback. Một quy trình an toàn:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> UPLOADING
    UPLOADING --> OBJECT_STORED: upload + verify checksum
    OBJECT_STORED --> ACTIVE: DB transaction publishes object reference
    UPLOADING --> FAILED: upload error
    OBJECT_STORED --> ORPHAN: DB publish failed
    ORPHAN --> DELETED: cleanup after grace period
    FAILED --> [*]
    ACTIVE --> [*]
~~~

Các bước:

1. Tạo upload record trạng thái PENDING trong database.
2. Sinh object key duy nhất.
3. Upload object vào key staging hoặc key bất biến.
4. Xác minh size, checksum và metadata.
5. Trong một DB transaction, đổi trạng thái thành ACTIVE và lưu object key/version/checksum.
6. Chỉ trả thành công khi DB đã commit và object đã được xác minh.
7. Nếu upload thành công nhưng DB commit thất bại, đánh dấu hoặc phát hiện object orphan để cleanup sau grace period.

Không xóa object ngay khi DB commit trả lỗi chưa rõ kết quả; có thể transaction đã commit nhưng client mất kết nối trước khi nhận phản hồi. Đọc lại trạng thái theo idempotency key trước khi cleanup.

## 17. Outbox và retry cho thao tác liên kho

Nếu một nghiệp vụ cần cập nhật metadata và phát event để xử lý blob, ghi outbox event trong cùng transaction database:

- DB transaction cập nhật entity và tạo outbox row.
- Worker đọc outbox và thực hiện upload/copy/validation.
- Worker cập nhật trạng thái và đánh dấu event đã xử lý.
- Retry dùng event ID/idempotency key ổn định.
- Cleanup xử lý artifact không còn được tham chiếu.

Outbox không làm object store trở thành một phần của DB transaction. Nó giúp công việc liên kho có thể retry, audit và phục hồi sau crash.

Định nghĩa trạng thái trung gian rõ ràng như PENDING, UPLOADING, VERIFIED, ACTIVE, FAILED và DELETING. API không được trả object là ACTIVE khi chưa xác minh object có thể đọc.

## 18. Tách metadata khỏi payload trong Java

Một abstraction nhỏ giúp business logic không phụ thuộc filesystem hoặc SDK cụ thể:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.util.Optional;

record BlobDescriptor(
        String key,
        long size,
        String sha256,
        String contentType,
        String version) {}

interface BlobStore {
    BlobDescriptor put(
        String key,
        InputStream content,
        String contentType,
        String expectedSha256) throws IOException;

    Optional<InputStream> open(
        String key,
        String version) throws IOException;

    void delete(String key, String version) throws IOException;
}
~~~

Implementation filesystem có thể ghi vào thư mục staging rồi safe replace; implementation object store dùng SDK và upload streaming/multipart. Interface cần định nghĩa rõ stream ownership, retry, checksum, version và lỗi transient/permanent. Không trả một `InputStream` mà caller không biết phải đóng.

Metadata repository nên là abstraction riêng để lưu descriptor và trạng thái nghiệp vụ trong database. Không gộp upload object và DB transaction vào một method rồi giả vờ chúng atomic.

## 19. Tránh tải toàn bộ blob vào heap

Khi chuyển từ `Files.readAllBytes` sang object store, giữ luồng xử lý streaming:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void streamLocalFile(
        Path source,
        BlobStore blobStore,
        String objectKey,
        String contentType,
        String expectedSha256) throws IOException {
    try (InputStream input = Files.newInputStream(source)) {
        blobStore.put(
            objectKey, input, contentType, expectedSha256);
    }
}
~~~

Ví dụ giả định `BlobStore.put` đọc hết stream trước khi trả về. Adapter phải hỗ trợ backpressure hoặc multipart upload phù hợp, giới hạn số upload đồng thời và không giữ toàn bộ nội dung trong byte array. Tính checksum trong lúc streaming hoặc xác minh checksum do provider trả về theo semantics được tài liệu hóa.

## 20. Lập inventory trước migration

Không bắt đầu copy trước khi biết dữ liệu đang có:

- Số file và tổng bytes theo directory/tenant/data class.
- File size distribution và loại file.
- Schema/format version.
- Checksum có sẵn hay cần tính mới.
- File trùng lặp, orphan, temp và file bị hỏng.
- Metadata nằm trong file, tên file hay catalog riêng.
- Quan hệ giữa record, index, manifest và blob.
- Quyền truy cập, owner, retention và legal hold.
- Dữ liệu nào đang được ghi trong lúc migration.

Phân loại file thành:

1. Active và được tham chiếu.
2. Historical nhưng cần giữ.
3. Temporary/incomplete.
4. Orphan chưa xác định.
5. Corrupt hoặc không đọc được.
6. Derived/rebuildable như index và cache.

Không tự động migrate mọi file trong thư mục. File tạm, backup cũ hoặc orphan có thể chứa dữ liệu nhạy cảm hoặc trạng thái chưa commit.

## 21. Thiết kế migration theo batch

Migration lớn cần checkpoint và khả năng retry:

1. Chụp inventory và lưu migration manifest.
2. Chọn batch theo tenant, partition, date range hoặc key range.
3. Đọc file nguồn trong khi giữ snapshot/lease phù hợp.
4. Tính hoặc xác minh checksum.
5. Upload/copy sang đích bằng key ổn định.
6. Xác minh kích thước và checksum tại đích.
7. Ghi metadata đích hoặc mapping source ID → destination ID.
8. Commit checkpoint sau khi output và metadata batch đã bền vững.
9. Ghi metrics, lỗi và retry queue.
10. Lặp lại cho tới khi inventory được đối chiếu đầy đủ.

Mỗi batch cần idempotent. Nếu crash sau khi upload nhưng trước checkpoint, lần chạy sau phải xác minh object đã tồn tại và checksum đúng rồi tiếp tục, không tạo object trùng hoặc ghi đè dữ liệu khác.

## 22. Ví dụ manifest migration

Một manifest có thể lưu:

~~~json
{
  "migrationId": "file-to-object-2026-12",
  "sourceSnapshot": "generation-0042",
  "destination": "object-store-prod",
  "status": "RUNNING",
  "lastCompletedPartition": "tenant-0041",
  "counts": {
    "discovered": 125000,
    "copied": 98000,
    "verified": 97980,
    "failed": 20,
    "skipped": 0
  },
  "startedAt": "2026-12-09T02:00:00Z"
}
~~~

Manifest cần thêm checksum, cursor, retry count và danh sách lỗi theo scope trong hệ thống thật. Không chỉ dựa vào `lastCompletedPartition` nếu batch có thể hoàn tất không liên tục; dùng trạng thái riêng cho từng partition hoặc batch ID.

## 23. Dual read trong giai đoạn chuyển đổi

Có thể chuyển read path theo từng partition:

- Nếu metadata chỉ tới object store, đọc object từ đó.
- Nếu record chưa migrate, đọc file nguồn.
- Ghi metric cho mọi fallback.
- Khi object được xác minh và metadata đã chuyển, ưu tiên object store.
- Chỉ bỏ fallback sau khi toàn bộ scope đã được đối chiếu và thời gian rollback kết thúc.

Không để fallback âm thầm che lỗi destination. Nếu object store trả 404 cho metadata ACTIVE, ghi lỗi integrity và báo trạng thái degraded; không tự lấy file cũ rồi bỏ qua sự cố.

Dual read nên có deadline rõ. Nếu giữ vô thời hạn, hệ thống phải vận hành hai storage engine và mọi thay đổi sau này đều phức tạp hơn.

## 24. Dual write và đồng bộ thay đổi phát sinh

Nếu nguồn file vẫn nhận write trong khi migration, cần capture thay đổi sau snapshot:

- Tạm dừng write trong cửa sổ cutover ngắn; hoặc
- Ghi change journal/outbox để replay sang đích; hoặc
- Chuyển write path sang đích trước, giữ nguồn cũ chỉ đọc.

Không thực hiện hai lần ghi độc lập rồi hy vọng cả hai thành công. Nếu buộc dual write, phải có transaction ID, idempotency, retry, reconciliation và quy tắc nguồn dữ liệu chuẩn.

Một chiến lược thường dùng:

1. Chụp snapshot file store tại generation G.
2. Copy snapshot G sang destination.
3. Bật change capture cho mọi update sau G.
4. Replay thay đổi theo sequence đến khi lag gần bằng 0.
5. Tạm dừng writer hoặc khóa partition.
6. Replay phần cuối và xác minh.
7. Chuyển read/write owner sang destination.
8. Giữ nguồn cũ read-only trong thời gian rollback.

Nếu không có journal/change capture đáng tin cậy, cần maintenance window để ngừng ghi trong lúc copy cuối.

## 25. Cutover có kiểm soát

Cutover là thay đổi nguồn dữ liệu chuẩn. Một checklist thực tế:

- Inventory không còn file active ngoài scope đã biết.
- Destination có đủ object/row và checksum đã xác minh.
- Referential integrity và business invariant đạt.
- Migration lag bằng 0 hoặc nằm trong giới hạn được chấp nhận.
- Backup destination đã được kiểm tra restore.
- Read path đã thử trên traffic shadow hoặc canary.
- Write path có idempotency và monitoring.
- Có owner, thời điểm và điều kiện rollback.
- Có cách chặn writer cũ sau cutover.

Chuyển từng tenant/partition nếu có thể. Sau mỗi nhóm, so sánh read result, error rate, latency và số lượng. Không chuyển toàn bộ chỉ dựa trên tổng bytes đã copy.

## 26. Rollback sau cutover

Rollback cần xét dữ liệu mới phát sinh sau cutover:

- Nếu destination chỉ nhận read, có thể quay lại nguồn cũ sau khi xác minh.
- Nếu destination đã nhận write, nguồn cũ đã stale.
- Muốn rollback, cần reverse replication/change log hoặc restore snapshot rồi replay.
- Nếu schema destination không thể biểu diễn ở nguồn cũ, không thể rollback đơn giản.
- Nếu object đã được xóa theo lifecycle, nguồn cũ có thể không còn đủ payload.

Giữ file store read-only trong thời gian rollback chỉ giúp khi mọi thay đổi sau cutover được capture và có thể replay ngược hoặc nguồn cũ vẫn được cập nhật an toàn theo protocol. Định nghĩa trước rollback point, dữ liệu có thể mất và người quyết định.

## 27. Backup, restore và disaster recovery

Đừng coi replication là backup. Xóa nhầm, ransomware hoặc corruption có thể được replicate sang bản sao khác.

Kế hoạch cần:

- Backup database theo snapshot/log strategy phù hợp.
- Versioning hoặc immutable retention cho object store nếu cần.
- Lưu manifest/checksum và mapping giữa metadata với object version.
- Kiểm tra restore định kỳ, không chỉ kiểm tra backup job báo success.
- Xác định RPO/RTO riêng cho metadata và blob.
- Bảo đảm có thể phục hồi một object đã bị xóa hoặc overwrite.
- Kiểm tra consistency sau restore giữa database references và objects.

Nếu DB restore về thời điểm T nhưng object store vẫn ở trạng thái mới hơn, cần biết version object nào tương ứng với metadata T. Lưu object version ID hoặc immutable key giúp phục hồi chính xác hơn.

## 28. Chi phí tổng thể

So sánh Total Cost of Ownership, không chỉ giá mỗi GB:

| Thành phần | File store | Database | Object store |
|---|---|---|---|
| Compute | Host/storage node tự quản | Instance/cluster hoặc dịch vụ quản lý | Ít compute cho payload, nhưng cần client/network |
| Storage | Volume, filesystem, snapshot | Data + index + replica | Storage tier, version và replication |
| I/O | IOPS, throughput, fsync | Query/write capacity, connection | Request, multipart, retrieval |
| Network | Có thể local hoặc shared FS | Client/server traffic | Upload/download/egress |
| Operations | Lock, compaction, backup, recovery tự xây | Schema, index, capacity, failover | Lifecycle, IAM, key, replication |
| Migration | Có thể cần copy/rewrite lớn | Import, schema và index | Upload, checksum và metadata mapping |
| Exit cost | Di chuyển volume/file | Export, schema và query adaptation | Egress và remap object keys |

Tính cả chi phí trực ca, sự cố, thời gian recovery và công sức phát triển tính năng. Storage rẻ nhưng cần nhiều người vận hành có thể đắt hơn managed service; managed service cũng có thể tăng chi phí lớn khi request/egress/replication tăng.

## 29. Bảo mật và quyền truy cập

Khi chuyển sang database/object store, mô hình bảo mật thay đổi:

- Dùng identity/service account riêng cho từng workload.
- Least privilege theo database schema/table hoặc object prefix/bucket.
- Mã hóa khi truyền và khi lưu theo policy.
- Quản lý encryption key và rotation.
- Không dùng public bucket hoặc quyền wildcard cho tiện triển khai.
- Phân tách quyền upload, read, delete và retention override.
- Audit thao tác truy cập và xóa.
- Mask tenant ID/object key trong metrics/log nếu có thể nhận diện người dùng.

Khi lưu metadata và blob ở hai nơi, quyền truy cập phải nhất quán. Không để lộ object key có thể truy cập trực tiếp mà bỏ qua authorization ở database/API.

## 30. Những lỗi migration thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Copy file nhưng không xác minh checksum | Object đích có thể thiếu/hỏng byte | Verify size và digest |
| Copy trong lúc writer tiếp tục cập nhật | Destination là snapshot không nhất quán | Snapshot + change capture hoặc freeze writes |
| Cập nhật DB trước khi object sẵn sàng | Metadata trỏ tới object không tồn tại | Upload/verify trước, publish reference sau |
| Xóa nguồn ngay sau copy | Không còn đường rollback | Giữ nguồn read-only theo retention |
| Dual write không có idempotency | Duplicate hoặc hai bản lệch nhau | Transaction ID, outbox, reconciliation |
| Dùng display filename làm object key | Collision, path injection, đổi tên làm mất reference | Key ổn định do hệ thống sinh |
| Dựa vào rename của object store | Có thể là copy+delete, không atomic | Immutable key + DB pointer |
| Không tính object version | Restore metadata không tìm đúng blob | Lưu version ID/checksum |
| Không đo restore time | Không đạt RTO dù backup đủ | Diễn tập restore định kỳ |
| Fallback đọc file cũ không ghi metric | Lỗi destination bị che giấu | Metric và deadline dual-read |

## 31. Kiểm thử trước khi chuyển production

Test tối thiểu:

| Nhóm | Kịch bản |
|---|---|
| Correctness | So sánh record/metadata và checksum source-destination |
| Concurrency | Writer update trong lúc snapshot/copy |
| Retry | Upload thành công nhưng client timeout; retry cùng idempotency key |
| Partial failure | Object upload thành công, DB transaction thất bại |
| Orphan cleanup | Cleaner không xóa object còn được reference hoặc transaction đang xử lý |
| Cutover | Reader canary và writer canary trên partition nhỏ |
| Rollback | Destination đã nhận write, replay ngược hoặc khôi phục theo kế hoạch |
| Restore | DB và object version được phục hồi về cùng recovery point |
| Performance | Peak request, cold cache, large object, small object, multipart |
| Security | Tenant isolation, unauthorized read/delete, key enumeration |
| Operations | Quota, throttling, network outage, credential expiry, lifecycle |

Benchmark cần workload đại diện và bao gồm network, retry, checksum, database commit và object retrieval. Đừng chỉ đo tốc độ upload thô rồi kết luận migration sẽ nhanh tương ứng.

## 32. Checklist ra quyết định

- Bottleneck đã được đo và tái hiện chưa?
- File store đang chạm giới hạn capacity, latency, concurrency, query, recovery hay operations?
- Có thể giải quyết bằng batching, segmentation, indexing hoặc hardware không?
- Dữ liệu cần transaction/query hay chủ yếu là blob bất biến?
- Có thể tách metadata và payload không?
- Database/object store đích có đáp ứng consistency, latency, quota và availability cần thiết?
- Chi phí request, egress, replication, operations và migration đã được tính?
- Có inventory và checksum nguồn?
- Migration có snapshot, checkpoint, retry và change capture?
- Cutover có canary, validation và rollback owner?
- Backup/restore giữa metadata và payload đã được diễn tập?
- Có deadline để loại dual read và nguồn cũ?

## Kết luận

Chuyển khỏi file store khi giới hạn thực tế ảnh hưởng tới SLO, recovery hoặc chi phí vận hành và không còn được giải quyết hợp lý bằng tối ưu cục bộ. Chọn database cho metadata có cấu trúc, transaction, query và concurrency; chọn object store cho blob lớn, bất biến, phân phối và lifecycle; kết hợp hai nơi khi cần cả hai nhóm semantics. Trước cutover, đo workload, inventory nguồn, migrate theo batch idempotent, xác minh checksum và reference, capture thay đổi phát sinh, rồi chuyển từng partition có rollback plan. Database và object store không tự làm dữ liệu nhất quán với nhau; ứng dụng vẫn phải quản lý trạng thái trung gian, retry, orphan cleanup, version và backup. Quyết định tốt là quyết định dựa trên access pattern, SLO và tổng chi phí, không dựa trên một ngưỡng dung lượng chung.
