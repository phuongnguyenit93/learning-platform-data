# Đánh giá rủi ro xóa tệp, bản sao và dữ liệu còn lưu trong bản sao lưu

Một yêu cầu xóa dữ liệu có thể hoàn tất ở giao diện nhưng dữ liệu vẫn còn trong nhiều nơi khác: file tạm, bản export, replica, snapshot, cache, bản backup hoặc bản backup đã được khôi phục. Gọi thao tác xóa thành công trên một đường dẫn không chứng minh mọi bản sao đã biến mất, và cũng không chứng minh dữ liệu trên thiết bị đã được sanitization.

Khi thiết kế lưu trữ bền vững bằng tệp trong Java, cần xác định rõ **xóa khỏi ứng dụng**, **gỡ tên file khỏi namespace filesystem**, **loại bỏ mọi bản sao đang được quản lý**, và **sanitization phương tiện lưu trữ** là những mục tiêu khác nhau. Mỗi mục tiêu có cách thực hiện, thời gian hoàn tất và bằng chứng riêng.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Khi đánh giá rủi ro xóa, cần lập bản đồ vòng đời dữ liệu, xác định nơi phát sinh bản sao, hiểu giới hạn của filesystem và thiết bị, quản lý thời hạn backup, xử lý restore để không làm dữ liệu đã xóa xuất hiện lại, và lưu bằng chứng có thể kiểm tra.

## 1. Xóa dữ liệu có nhiều mức ý nghĩa

Một hệ thống cần nói rõ nó đang cam kết mức nào:

| Mức | Ý nghĩa | Ví dụ |
|---|---|---|
| Xóa logic | Ứng dụng không còn trả record trong truy vấn thông thường | Tombstone, trạng thái DELETED |
| Gỡ khỏi namespace | Tên file hoặc directory entry không còn được tìm thấy theo đường dẫn đó | Files.delete |
| Loại bỏ bản sao đang hoạt động | Xóa hoặc vô hiệu hóa bản sao trong data store, replica, cache và export do hệ thống quản lý | Delete propagation |
| Hết hạn backup | Bản backup chứa dữ liệu hết retention và được loại khỏi vòng backup | Expire backup generation |
| Sanitization phương tiện | Làm dữ liệu không thể khôi phục theo mức bảo đảm đã chọn | Purge hoặc destroy media/key |
| Hủy khóa mật mã | Hủy toàn bộ khóa cần để giải mã dữ liệu đã mã hóa đúng cách | Cryptographic erase |

Không nên dùng một trạng thái chung như DELETED cho tất cả mức. Người dùng có thể cần biết dữ liệu đã bị ẩn khỏi ứng dụng, đang chờ backup hết hạn hay đã được sanitization theo quy trình của tổ chức.

Một thông báo “đã xóa” phải phù hợp với cam kết thực tế. Nếu bản backup vẫn giữ dữ liệu theo retention, giao diện hoặc API nên diễn đạt chính xác trạng thái đó.

## 2. Xác định mục tiêu và phạm vi của yêu cầu xóa

Trước khi xóa, xác định:

- Ai yêu cầu xóa và người đó có quyền không.
- Resource hoặc tập record nào thuộc yêu cầu.
- Dữ liệu nào là dữ liệu gốc, dữ liệu dẫn xuất hay metadata.
- Có nghĩa vụ lưu giữ, legal hold hoặc điều tra đang diễn ra không.
- Có bản sao nào phải giữ theo hợp đồng hoặc quy định không.
- Mục tiêu là xóa logic, loại khỏi bản sao hoạt động hay sanitization phương tiện.
- Thời hạn hoàn tất và mức bằng chứng cần cung cấp.

Một yêu cầu xóa theo user ID có thể ảnh hưởng nhiều file, partition hoặc backup. Cần resolve stable ID sang toàn bộ các vị trí dữ liệu được quản lý. Không suy ra rằng một user tương ứng với đúng một file.

### 2.1. Phân biệt dữ liệu gốc và dữ liệu dẫn xuất

Dữ liệu gốc là nguồn có thẩm quyền theo thiết kế, ví dụ committed event log hoặc snapshot. Dữ liệu dẫn xuất có thể được tái tạo từ nguồn đó:

- Index.
- Cache.
- Search index.
- Thumbnail hoặc preview.
- Báo cáo tổng hợp.
- Checksum và metadata thống kê.
- File compaction hoặc snapshot cũ.

Xóa record khỏi nguồn nhưng giữ bản dẫn xuất có thể làm lộ dữ liệu. Ngược lại, xóa index mà chưa xóa nguồn có thể khiến record không truy cập qua đường chính nhưng vẫn còn nguyên trong log.

Danh mục xóa phải chỉ rõ mỗi artifact được xóa, rebuild, giữ lại hay hết hạn theo policy nào.

## 3. Lập bản đồ mọi nơi có thể chứa bản sao

Một bản ghi có thể tồn tại ở nhiều vị trí trong vòng đời:

~~~text
Application request
       |
       v
Primary data file / append log
       |
       +----> Index / cache / search projection
       |
       +----> Replica / failover copy
       |
       +----> Snapshot / checkpoint
       |
       +----> Backup full / incremental / deduplicated
       |
       +----> Export / report / temporary file
       |
       +----> Restored test or recovery environment
~~~

Một inventory nên bao gồm ít nhất:

| Vị trí | Rủi ro còn dữ liệu | Hành động cần xác định |
|---|---|---|
| File dữ liệu hiện hành | Bản gốc còn đọc được | Tombstone hoặc rewrite generation |
| Append-only log | Version cũ vẫn còn trong segment | Compaction theo retention |
| Index/cache | Dữ liệu cũ có thể tiếp tục xuất hiện | Invalidate hoặc rebuild |
| File tạm/staging | Có thể còn payload chưa publish | Cleanup và kiểm tra crash residue |
| Replica | Xóa chưa lan tới node khác | Propagation và xác nhận |
| Snapshot | Có thể tham chiếu file cũ | Retention hoặc generation rewrite |
| Backup | Có thể giữ record tới ngày hết hạn | Expiration, tombstone replay hoặc crypto-erasure |
| Export/download | Bản sao ngoài store chính | Chính sách quản lý bản xuất và thông báo |
| Log/crash dump | Có thể chứa ID hoặc payload | Data minimization và retention |
| Restore/test environment | Có thể làm dữ liệu xuất hiện lại | Cô lập, lọc tombstone và xóa sau thử nghiệm |

Không thể chứng minh xóa hoàn toàn nếu không biết hệ thống đã tạo ra những bản sao nào. Data inventory và luồng tạo bản sao phải được thiết kế từ đầu, không chỉ bổ sung sau khi có yêu cầu xóa.

## 4. Files.delete không đồng nghĩa secure erase

Trong Java NIO, Files.delete hoặc Files.deleteIfExists thao tác với tên file trong namespace filesystem. Thành công có nghĩa entry đã được xóa theo semantics của provider. Nó không bảo đảm mọi byte cũ đã bị ghi đè trên thiết bị.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean removeDirectoryEntry(Path path) throws IOException {
    return Files.deleteIfExists(path);
}
~~~

Đoạn mã chỉ minh họa việc gỡ entry. Nó không:
- Ghi đè mọi block đã từng chứa nội dung.
- Xóa bản sao trong snapshot hoặc backup.
- Xóa dữ liệu trong replica.
- Xóa block đã được filesystem hoặc thiết bị remap.
- Thu hồi bản export do người dùng đã tải về.
- Chứng minh dữ liệu không thể phục hồi bằng công cụ chuyên dụng.

Nếu file đang được process khác mở, hành vi xóa hoặc thời điểm giải phóng storage phụ thuộc hệ điều hành và provider. Trên một số hệ thống Unix-like, directory entry có thể bị gỡ trong khi file descriptor đang mở vẫn đọc được nội dung. Trên Windows, thao tác xóa file đang mở có thể bị từ chối hoặc phụ thuộc sharing mode.

Do đó, sau khi gọi Files.deleteIfExists, ứng dụng vẫn cần quản lý handle, replica, backup và các bản sao khác.

## 5. Vì sao ghi đè file không phải bảo đảm sanitization phổ quát?

Một cách cũ là ghi byte 0 hoặc dữ liệu ngẫu nhiên lên file rồi xóa. Cách này không tạo bảo đảm thống nhất trên thiết bị hiện đại.

Các nguyên nhân:

- Filesystem có thể dùng copy-on-write; ghi mới tạo block khác và giữ block cũ trong snapshot.
- Journal hoặc log-structured filesystem có thể giữ bản cũ trong journal/segment.
- SSD dùng wear leveling; logical block được ánh xạ tới vị trí flash vật lý thay đổi.
- Controller có thể remap sector/block lỗi.
- Thin provisioning hoặc storage virtualization có thể giữ bản sao ở tầng dưới.
- Snapshot, deduplication và backup có thể tham chiếu cùng block.
- Page cache, swap hoặc crash dump có thể từng chứa dữ liệu.
- Ghi đè file không kiểm soát được bản sao nằm ngoài file đó.

Không viết một vòng lặp Java để overwrite file rồi tuyên bố đã secure delete. Java NIO không cung cấp API portable để bảo đảm mọi bản vật lý của byte đã bị loại bỏ khỏi mọi tầng lưu trữ.

Với media cần sanitization, dùng quy trình được nhà cung cấp thiết bị, hệ điều hành và chính sách bảo mật của tổ chức hỗ trợ. Phải chọn phương pháp theo loại media, mô hình lưu trữ và mức assurance cần đạt.

### 5.1. Phân biệt clear, purge và destroy

Trong quy trình sanitization, thường gặp ba nhóm khái niệm:

- **Clear:** làm dữ liệu không thể đọc bằng các phương pháp truy cập thông thường qua giao diện lưu trữ đã cấp. Cách này không nhất thiết chống được kỹ thuật phục hồi chuyên sâu.
- **Purge:** dùng phương pháp được thiết kế để chống phục hồi bằng kỹ thuật phòng thí nghiệm phù hợp với loại media và mức assurance yêu cầu.
- **Destroy:** phá hủy vật lý media theo quy trình được kiểm soát để media không thể tiếp tục sử dụng như trước.

Tên gọi và mức bảo đảm cụ thể phải theo chuẩn sanitization và chính sách hiện hành của tổ chức. Không tự gán một lệnh ghi đè hoặc lệnh xóa file vào nhóm Purge nếu chưa có bằng chứng từ thiết bị và quy trình triển khai.

Trên SSD, lệnh TRIM/deallocate thông báo các logical block không còn được sử dụng và có thể hỗ trợ garbage collection. Nó không phải bằng chứng độc lập rằng mọi cell flash từng chứa dữ liệu đã bị xóa ngay lập tức.

## 6. Khác biệt giữa HDD, SSD và storage ảo hóa

| Loại lưu trữ | Vấn đề khi xóa | Hệ quả |
|---|---|---|
| HDD | Sector có thể remap, snapshot hoặc backup giữ block | Overwrite một file không chứng minh mọi bản cũ biến mất |
| SATA SSD | Wear leveling, garbage collection, over-provisioning | Ghi đè logical file có thể không chạm cell flash cũ |
| NVMe SSD | Controller mapping, cache và vùng dự phòng | Cần quy trình sanitize/crypto erase được thiết bị hỗ trợ |
| RAID | Dữ liệu phân tán trên nhiều member và parity | Xóa một volume logic không nhất thiết xóa mọi bản vật lý |
| SAN/NAS | Snapshot, clone, replication, thin provisioning | Cần phối hợp quản trị storage layer |
| Cloud block/object storage | Versioning, replication và retention nội bộ | API delete có thể chỉ tạo delete marker hoặc xóa version hiện hành |

Đối với hệ thống lưu trữ ảo hóa, ứng dụng có thể không nhìn thấy vị trí vật lý. Vì vậy, application owner phải biết service/storage provider cung cấp semantics xóa và bằng chứng nào.

Không tự suy đoán rằng xóa object khỏi bucket hoặc volume sẽ xóa mọi version, replica hay backup. Kiểm tra đúng policy versioning, retention, object lock và lifecycle của nhà cung cấp.

## 7. Hard link, reflink và deduplication

Một đường dẫn không nhất thiết sở hữu độc quyền các block dữ liệu.

- **Hard link:** nhiều directory entry có thể trỏ tới cùng inode/file object. Xóa một tên không xóa dữ liệu khi tên khác còn tồn tại.
- **Reflink/copy-on-write clone:** hai file có thể chia sẻ block cho tới khi một bên thay đổi.
- **Deduplication:** nhiều record hoặc file có thể tham chiếu cùng blob.
- **Content-addressed storage:** tên artifact được tạo từ digest, nhiều metadata có thể cùng trỏ tới một object.

Khi xóa một reference, cần phân biệt xóa reference với xóa object vật lý. Nếu object dùng chung, chỉ được xóa khi reference count hoặc ownership metadata chứng minh không còn consumer hợp lệ.

Reference count phải được cập nhật theo transaction hoặc cơ chế recovery. Nếu crash giữa xóa reference và giảm count, có thể gây orphan data hoặc xóa nhầm blob vẫn đang được dùng.

Một garbage collector cho blob cần:
1. Quét các manifest/reference đã commit.
2. Xác định object không còn reference.
3. Áp dụng grace period để tránh xung đột với writer đang commit.
4. Re-check reference ngay trước delete.
5. Ghi audit và kết quả cleanup.

## 8. Append-only log và snapshot giữ lại version cũ

Với append-only log, update thường ghi version mới thay vì sửa record cũ tại chỗ. Xóa logic có thể thêm tombstone:

~~~text
sequence 100: PUT customer-42 payload-v1
sequence 180: PUT customer-42 payload-v2
sequence 240: DELETE customer-42
~~~

Reader áp dụng sequence cuối cùng và không trả customer-42 trong truy vấn hiện hành. Tuy nhiên, payload ở sequence 100 và 180 vẫn còn trong log cho tới khi segment được compaction hoặc hết retention.

Snapshot cũ có thể tiếp tục tham chiếu version trước khi tombstone được ghi. Nếu backup lấy từ snapshot đó, dữ liệu vẫn tồn tại trong bản backup.

Tombstone cần tồn tại đủ lâu để mọi replica và backup có thể nhìn thấy sự kiện xóa trước khi nó bị compact. Nếu loại bỏ tombstone quá sớm, replica cũ hoặc backup restore có thể đưa record trở lại.

Nếu restore luôn replay một deletion ledger độc lập, ledger phải tồn tại ít nhất lâu hơn mọi backup generation có thể được restore và phải sẵn sàng trong disaster recovery. Nếu không có ledger độc lập, retention của tombstone phải bao phủ thời gian replica có thể offline và toàn bộ thời hạn backup liên quan. Cần tính theo thời hạn thực tế của hệ thống, không chọn một khoảng ngắn tùy ý.

## 9. Thiết kế tombstone và deletion ledger

Một tombstone có thể ghi:

~~~text
deletionId: DEL-2026-00192
resourceType: CUSTOMER
resourceId: customer-42
tenantId: team-blue
deleteSequence: 240
requestedAt: 2026-12-09T03:00:00Z
policyVersion: retention-v5
reasonCode: USER_REQUEST
scope: PRIMARY_AND_MANAGED_COPIES
~~~

Deletion ledger là danh sách bền vững các yêu cầu xóa đã commit. Nó giúp:
- Propagate deletion tới replica.
- Lọc dữ liệu khi restore backup.
- Ngăn import hoặc replay đưa record đã xóa trở lại.
- Theo dõi backup generation nào đã xử lý tombstone.
- Cung cấp audit evidence.

Ledger cần được bảo vệ khỏi sửa/xóa tùy tiện. Nếu ledger bị mất trong khi backup cũ còn tồn tại, hệ thống có thể vô tình phục hồi dữ liệu đã xóa.

Không lưu payload nhạy cảm trong tombstone nếu chỉ cần stable ID và metadata tối thiểu để áp dụng xóa.

## 10. Replica và cache có thể làm dữ liệu xuất hiện lại

Xóa trên primary chưa chắc đã xóa ngay ở replica. Cần xác định replication mode:

- Synchronous replication: xác nhận sau khi các replica bắt buộc ghi nhận theo giao thức.
- Asynchronous replication: primary có thể trả thành công trước khi replica áp dụng.
- Eventual consistency: có khoảng thời gian replica vẫn trả dữ liệu cũ.
- Offline replica: node có thể không kết nối trong thời gian dài.

Một quy trình xóa cần ghi propagation state cho từng replica hoặc nhóm replica. Nếu node offline, giữ tombstone và retry khi node quay lại. Không đánh dấu hoàn tất nếu policy yêu cầu mọi bản sao managed phải xử lý mà vẫn còn node chưa xác nhận.

Cache cần invalidate theo resource ID, version hoặc generation. Search index, thumbnail service và export cache cũng phải nhận sự kiện xóa. TTL cache không thay thế deletion propagation nếu dữ liệu nhạy cảm cần bị thu hồi ngay.

## 11. File tạm, staging và bản sao do thao tác ghi tạo ra

Các thao tác an toàn như atomic replace thường tạo temp file. Crash có thể để lại file tạm chưa publish. Migration, compaction và export cũng có thể tạo staging artifact.

Cần:
- Dùng thư mục staging có quyền hạn chế.
- Gắn migration/transaction ID vào tên và metadata file tạm.
- Không ghi payload nhạy cảm vào temp ngoài vùng được quản lý.
- Có startup cleanup nhận diện file tạm cũ theo trạng thái journal.
- Không xóa staging chỉ dựa vào tuổi file nếu transaction còn active.
- Khi abort, xóa hoặc quarantine các artifact tạm theo policy.
- Bao gồm thư mục staging trong data inventory và audit.

Một file tạm bị bỏ quên có thể chứa bản plaintext đầy đủ dù file chính đã được thay thế.

## 12. Log, crash dump, swap và export

Dữ liệu có thể bị sao chép ngoài data store:

- Application log có payload hoặc field nhạy cảm.
- Debug log chứa serialized record.
- Heap dump hoặc core dump chứa object đã giải mã.
- Swap/pagefile có thể chứa page bộ nhớ.
- File export CSV/JSON được tạo cho người dùng.
- Báo cáo hoặc email attachment.
- File cache, thumbnail, preview.
- Temporary download hoặc thư mục staging của job.
- Công cụ support đã tải bản dữ liệu về.

Áp dụng data minimization:
- Log ID đã giảm nhạy cảm hoặc correlation token thay vì payload.
- Không dump heap trong môi trường production nếu không có kiểm soát.
- Hạn chế quyền truy cập thư mục temp, dump và export.
- Đặt retention rõ cho log và artifact hỗ trợ.
- Ghi nhận bản export đã tạo và chủ thể nhận.
- Có quy trình thu hồi hoặc hết hạn bản export do tổ chức kiểm soát.

Nếu dữ liệu đã được tải về thiết bị cá nhân của người nhận, ứng dụng thường không thể chứng minh bản đó đã bị xóa. Cần nêu rõ ranh giới kiểm soát và điều khoản quản lý bản sao.

## 13. Backup full, incremental và deduplicated

Backup có thể lưu dữ liệu theo nhiều cách:

- **Full backup:** chứa toàn bộ dữ liệu tại thời điểm tạo.
- **Incremental backup:** chứa phần thay đổi kể từ mốc trước.
- **Differential backup:** chứa thay đổi kể từ full backup gần nhất.
- **Snapshot backup:** tham chiếu block hoặc generation bất biến.
- **Deduplicated backup:** nhiều backup tham chiếu cùng blob.
- **Immutable/WORM backup:** không cho sửa/xóa trong khoảng retention được cấu hình.

Một record bị xóa khỏi primary có thể vẫn tồn tại trong nhiều backup generation. Với incremental chain, xóa một bản backup trung gian có thể làm các bản sau không thể restore. Không tự xóa blob hoặc segment chỉ vì nó không còn nằm trong primary.

Backup inventory cần lưu:
- Backup ID và generation.
- Thời điểm snapshot.
- Phạm vi dữ liệu.
- Các full/incremental dependency.
- Retention expiry.
- Encryption key reference.
- Immutable/lock state.
- Trạng thái xác minh.
- Tombstone/deletion ledger watermark đã áp dụng.

Với backup deduplicated, một blob có thể được nhiều generation tham chiếu. Chỉ được garbage collect blob khi đã xác minh không còn reference từ bất kỳ backup generation còn trong retention, snapshot hoặc restore point nào.

## 14. Retention và thời hạn hết hạn backup

Không phải mọi backup đều có thể chỉnh sửa để xóa một record riêng. Một số bản backup bất biến phải được giữ nguyên tới ngày hết hạn. Khi đó, hệ thống cần:
- Ngăn backup mới tiếp tục chứa record đã xóa.
- Ghi tombstone/deletion ledger để xử lý khi restore.
- Theo dõi ngày backup cũ nhất còn chứa record.
- Đợi retention hết hạn hoặc dùng crypto-erasure nếu kiến trúc hỗ trợ.
- Xóa backup generation theo dependency chain an toàn.
- Ghi bằng chứng khi backup đã hết hạn và được xử lý.

Retention cần cân bằng giữa quyền xóa, nghĩa vụ lưu giữ, khả năng phục hồi và chi phí. Legal hold có thể ngăn xóa backup hoặc artifact trong phạm vi cụ thể. Quyết định này cần policy và phê duyệt của vai trò có thẩm quyền, không để một request API tự bỏ qua hold.

Không đặt retention vô hạn theo mặc định. Nhưng cũng không rút ngắn retention chỉ để làm một yêu cầu xóa hoàn tất nhanh hơn khi điều đó phá vỡ nghĩa vụ lưu trữ hoặc khả năng recovery.

## 15. Restore có thể làm dữ liệu đã xóa xuất hiện lại

Đây là rủi ro thường bị bỏ quên. Giả sử backup B được tạo trước khi customer-42 bị xóa. Sau đó hệ thống restore B vào môi trường mới. Nếu chỉ khởi động ứng dụng, customer-42 có thể xuất hiện lại.

Quy trình restore phải áp dụng deletion ledger:

~~~text
Backup generation B
       |
       v
Restore into isolated staging
       |
       v
Verify backup manifest and checksums
       |
       v
Load deletion ledger newer than B
       |
       v
Apply tombstones / exclusion rules
       |
       v
Rebuild index and derived artifacts
       |
       v
Reconcile counts and integrity
       |
       v
Authorize and publish restored generation
~~~

Các bước bắt buộc:
1. Restore vào staging cô lập, không phục vụ traffic.
2. Xác minh backup và manifest.
3. Xác định watermark deletion ledger đã được backup bao phủ.
4. Replay các deletion event sau watermark.
5. Xóa hoặc loại record theo stable ID và sequence.
6. Rebuild index, cache và projection.
7. Reconcile count, digest và business invariants.
8. Kiểm tra lại các yêu cầu xóa chưa hoàn tất.
9. Chỉ publish khi mọi kiểm tra bắt buộc đạt.

Khi lọc record, so sánh sequence/lifecycle version của record với deletion event. Record có version tại hoặc trước deletion sequence phải bị loại. Một record được tạo lại sau đó chỉ được chấp nhận nếu nghiệp vụ cho phép tái tạo và có event CREATE/REACTIVATE mới được authorize; tránh tái sử dụng ID theo cách làm record cũ sống lại.

Không cho restore process bỏ qua deletion ledger chỉ vì backup checksum hợp lệ. Checksum chứng minh backup không bị thay đổi theo digest đã lưu, không chứng minh nội dung backup còn được phép phục vụ.

## 16. Crypto-erasure: hủy khóa để dữ liệu không thể giải mã

Cryptographic erasure có thể phù hợp khi dữ liệu được mã hóa trước khi ghi và khóa được quản lý đúng cách.

Mô hình ví dụ:
- Mỗi tenant hoặc data object có Data Encryption Key (DEK).
- DEK được mã hóa/wrap bằng Key Encryption Key (KEK) trong KMS hoặc key vault.
- File chứa ciphertext và metadata key reference.
- Backup chứa ciphertext; key material được quản lý riêng.

Nếu hủy đúng DEK hoặc key hierarchy cần thiết và không còn bản sao khóa có thể sử dụng, ciphertext tương ứng có thể trở nên không thể giải mã.

Nhưng crypto-erasure chỉ có hiệu lực khi:
- Dữ liệu đã được mã hóa trước khi mọi bản sao được tạo.
- Mỗi phạm vi xóa có key riêng hoặc có thể hủy mà không ảnh hưởng dữ liệu khác.
- Không có plaintext copy trong log, export, temp, heap dump hoặc cache.
- Không còn DEK bản rõ trong memory hoặc file phụ.
- Không còn bản sao KEK/DEK trong backup key store, escrow hoặc recovery package.
- KMS thực sự hủy key theo policy và có audit evidence.
- Restore không thể lấy lại key đã hủy từ một bản backup cũ.

Nếu nhiều tenant dùng chung một key, hủy key có thể làm mất dữ liệu của tất cả tenant. Nếu backup chứa bản sao key, hủy key trong KMS nhưng giữ bản key có thể phục hồi thì không phải crypto-erasure hoàn chỉnh.

## 17. Key lifecycle và backup của khóa

Quản lý khóa cũng có vòng đời:

- Generate.
- Activate.
- Use/wrap.
- Rotate.
- Retire.
- Revoke.
- Destroy.
- Verify destruction.

Cần xác định:
- Ai được yêu cầu destroy key.
- Ai phê duyệt.
- Có thời gian chờ hoặc legal hold không.
- Key backup/escrow có tồn tại không.
- KMS lưu audit event nào.
- Hệ thống xử lý ciphertext cũ ra sao.
- Có thể khôi phục key từ disaster recovery region không.

Không backup key theo cách khiến crypto-erasure bị vô hiệu. Nếu tổ chức cần key escrow để disaster recovery, phải thiết kế quy trình xóa và kiểm soát escrow tương ứng.

Không log key, plaintext DEK, access token hoặc secret trong deletion report.

## 18. Data classification và threat model

Mức xóa cần dựa trên độ nhạy dữ liệu và đối thủ cần phòng vệ:

| Phân loại | Ví dụ | Kiểm soát xóa có thể cần |
|---|---|---|
| Public | Tệp công khai đã phát hành | Gỡ khỏi nguồn, cache và CDN; xác định bản sao bên ngoài |
| Internal | Tài liệu nội bộ | Authorization, replica propagation, backup retention |
| Confidential | Hồ sơ khách hàng, hợp đồng | Deletion ledger, audit, backup restore filtering, encryption |
| Restricted | Secret, khóa, dữ liệu định danh nhạy cảm | Key isolation, crypto-erasure hoặc sanitization theo policy, kiểm soát đặc biệt |

Threat model cần xét:
- User bình thường cố truy cập dữ liệu đã xóa.
- Operator có quyền filesystem nhưng không có quyền nghiệp vụ.
- Attacker chiếm process hoặc service account.
- Người có quyền truy cập backup.
- Người có quyền quản trị storage hoặc cloud.
- Thiết bị bị thanh lý, tái sử dụng hoặc thất lạc.
- Backup bị restore trong môi trường khác.

Không có một phương pháp xóa duy nhất giải quyết mọi đối thủ. Xóa logic có thể đủ để ngăn ứng dụng trả dữ liệu, nhưng không đủ để xử lý media sanitization hoặc backup.

## 19. Legal hold và nghĩa vụ lưu giữ

Một số dữ liệu phải được giữ lại theo hợp đồng, quy định, kế toán hoặc yêu cầu điều tra. Một yêu cầu xóa có thể xung đột với nghĩa vụ đó.

Quy trình nên:
1. Xác minh phạm vi legal hold hoặc retention.
2. Đánh dấu request là BLOCKED hoặc PARTIALLY_COMPLETED nếu có dữ liệu phải giữ.
3. Hạn chế quyền truy cập vào dữ liệu bị hold.
4. Không dùng dữ liệu đó cho mục đích khác.
5. Theo dõi người phê duyệt và ngày review.
6. Khi hold được gỡ, đưa dữ liệu trở lại deletion workflow.
7. Lưu audit evidence.

Không tự quyết định diễn giải luật hoặc hợp đồng trong code. Policy lưu giữ phải do vai trò pháp lý/compliance có thẩm quyền cung cấp. Hệ thống chỉ thực thi policy và ghi nhận trạng thái.

## 20. Mô hình trạng thái cho deletion request

Một deletion request nên có state machine thay vì một boolean:

| Trạng thái | Ý nghĩa |
|---|---|
| REQUESTED | Đã tiếp nhận yêu cầu |
| AUTHORIZED | Đã xác minh principal và quyền xóa |
| BLOCKED_HOLD | Bị chặn bởi legal hold hoặc retention |
| LOGICALLY_DELETED | Không còn được trả trong truy vấn nghiệp vụ |
| PROPAGATION_PENDING | Đang chờ replica/cache/projection xử lý |
| ACTIVE_COPIES_CLEARED | Các bản sao đang hoạt động do hệ thống quản lý đã được xử lý |
| BACKUP_PENDING_EXPIRY | Backup còn chứa dữ liệu và chưa hết retention |
| CRYPTO_ERASURE_PENDING | Đang chờ quy trình hủy khóa |
| SANITIZATION_PENDING | Đang chờ media sanitization |
| VERIFIED | Đạt các mục tiêu đã cam kết và có bằng chứng |
| PARTIALLY_COMPLETED | Một số bản sao vẫn phải giữ theo policy |
| FAILED | Không hoàn tất; cần retry hoặc điều tra |

Một request có thể hoàn tất xóa logic nhưng vẫn ở BACKUP_PENDING_EXPIRY. Đừng gộp các trạng thái đó thành VERIFIED.

### 20.1. State machine tham khảo

~~~text
REQUESTED
   |
   v
AUTHORIZED -----> BLOCKED_HOLD
   |
   v
LOGICALLY_DELETED
   |
   v
PROPAGATION_PENDING
   |
   v
ACTIVE_COPIES_CLEARED
   |
   v
EVALUATE_RESIDUAL_COPIES
   |             |                  |
   v             v                  v
BACKUP_PENDING  CRYPTO_ERASURE     SANITIZATION
_EXPIRY         _PENDING            _PENDING
   |             |                  |
   +-------------+------------------+
                 |
                 v
      VERIFIED / PARTIALLY_COMPLETED
~~~

Trạng thái thực tế phụ thuộc policy. Một hệ thống có thể không thực hiện media sanitization cho từng record vì thiết bị chứa nhiều tenant; khi đó cần nêu rõ mục tiêu xóa đã đạt và giới hạn còn lại.

## 21. Idempotency và retry khi xóa

Deletion workflow thường chạy qua nhiều tiến trình và có thể bị gián đoạn. Mỗi request cần một deletion ID duy nhất và thao tác có thể retry.

- Ghi deletion event trước khi propagate.
- Mỗi consumer lưu watermark hoặc event ID đã xử lý.
- Xóa lặp lại phải an toàn.
- Replica offline cần nhận lại tombstone khi kết nối.
- Cleanup backup phải kiểm tra dependency chain.
- Key destroy không được gọi lặp theo cách gây nhầm lẫn hoặc hủy nhầm key khác.
- Retry phải ghi attempt và kết quả.
- Không đánh dấu VERIFIED chỉ vì một job đã enqueue event.

Idempotency key giúp tránh tạo nhiều deletion request cho cùng một hành động khi caller retry sau timeout. Tuy nhiên, cần xác minh resource scope và principal trước khi coi hai request là cùng một yêu cầu.

## 22. Bằng chứng và audit cho việc xóa

Một deletion report nên lưu metadata tối thiểu:

~~~text
deletionId: DEL-2026-00192
resourceType: CUSTOMER
resourceReference: hash-or-internal-id
requestedAt: 2026-12-09T03:00:00Z
authorizedBy: user-17
policyVersion: retention-v5
logicalDeleteSequence: 240
primaryState: COMPLETE
replicaState: COMPLETE
cacheState: COMPLETE
backupState: PENDING_EXPIRY
oldestBackupExpiry: 2027-03-01
keyState: NOT_APPLICABLE
finalState: PARTIALLY_COMPLETED
~~~

Bằng chứng có thể gồm:
- Tombstone/commit sequence.
- Replica acknowledgement.
- Cache invalidation result.
- Backup generation và expiry date.
- KMS key destruction receipt nếu có.
- Sanitization certificate hoặc media disposition record nếu áp dụng.
- Scan/reconciliation report.
- Người thực hiện và người phê duyệt.

Không ghi payload gốc hoặc secret vào audit. Evidence phải được bảo vệ khỏi sửa/xóa trái phép và có retention riêng.

## 23. Xác minh rằng dữ liệu không còn được phục vụ

Một lần Files.exists trả false chỉ kiểm tra một path tại thời điểm đó. Cần kiểm chứng ở cấp ứng dụng và các bản sao được quản lý:

- Resource ID không còn được đọc qua API.
- Index không còn trỏ tới record.
- Cache không trả dữ liệu cũ.
- Replica đã áp dụng deletion event.
- Snapshot mới không chứa reference cũ.
- Backup inventory đã ghi nhận bản nào còn giữ dữ liệu.
- Restore drill áp dụng deletion ledger trước khi publish.
- Temp/export/staging cleanup đã được xử lý.
- Audit report phản ánh đúng trạng thái hoàn tất.

Không dùng việc search chuỗi trong toàn bộ disk làm bằng chứng duy nhất. Dữ liệu có thể được nén, mã hóa, encode, deduplicate hoặc tồn tại trong block không được ánh xạ theo tên file.

## 24. Kiểm thử deletion workflow

Kiểm thử nên bao phủ cả thao tác bình thường, lỗi và restore:

| Tình huống | Kết quả mong đợi |
|---|---|
| Xóa một file hiện hành | Entry bị gỡ; report ghi rõ đây chỉ là namespace deletion |
| Xóa record trong append log | Tombstone được commit và reader không trả record |
| Compact segment | Version cũ được loại theo policy; tombstone còn đủ lâu |
| Có hard link khác | Xóa một tên không tuyên bố dữ liệu đã biến mất |
| Có snapshot cũ | Snapshot được inventory và giữ/xóa theo retention |
| Replica offline | Request ở PROPAGATION_PENDING, retry khi node quay lại |
| Cache chưa invalidate | Không trả dữ liệu cũ; event được retry |
| Backup cũ được restore | Deletion ledger được replay trước khi publish |
| Incremental backup chain | Expiry không phá dependency của bản còn cần |
| Blob deduplicated | Chỉ xóa object khi không còn reference hợp lệ |
| Crash giữa tombstone và cleanup | Recovery tiếp tục từ state đã commit |
| Crash giữa delete và audit update | Reconcile journal với filesystem |
| Legal hold | Request bị BLOCKED_HOLD hoặc PARTIALLY_COMPLETED |
| Key có bản backup | Không tuyên bố crypto-erasure cho tới khi bản sao khóa được xử lý |
| Temp file còn sót | Startup cleanup nhận diện theo transaction state |
| Export ngoài hệ thống | Report nêu rõ ranh giới bản sao không quản lý được |
| Repeated request | Retry idempotent, không xóa nhầm resource khác |
| Media sanitization | Có bằng chứng từ quy trình/thiết bị phù hợp |

Dùng dữ liệu test và backup giả lập. Không thử overwrite, sanitize hoặc destroy key trên dữ liệu production chỉ để xác minh workflow.

## 25. Checklist thiết kế trước khi triển khai

- Có inventory cho primary, log, index, cache, replica, snapshot, backup, export và temp.
- Có stable ID để xác định mọi bản sao thuộc cùng resource.
- Có policy về legal hold và retention.
- Phân biệt logical deletion, namespace deletion và media sanitization.
- Không coi Files.delete hoặc overwrite là secure erase.
- Có tombstone/deletion ledger bền vững và chống sửa.
- Giữ tombstone đủ lâu để replica và backup restore xử lý.
- Theo dõi backup generation, dependency, expiry và immutable state.
- Restore vào staging và replay deletion ledger trước khi publish.
- Quản lý reference count an toàn cho hardlink, reflink và deduplication.
- Có quy trình dọn temp, staging, export và cache.
- Crypto-erasure chỉ dùng khi key hierarchy và mọi bản sao khóa được kiểm soát.
- Legal hold làm workflow chuyển sang trạng thái rõ ràng.
- Có audit evidence riêng cho primary, replica, backup và key.
- Không đánh dấu VERIFIED khi còn bản sao phải giữ hoặc chưa được xác minh.
- Kiểm thử crash, retry, restore, replica offline và backup expiry.

## 26. Những nguyên tắc cần giữ trong mã nguồn

- Mỗi yêu cầu xóa có deletion ID, resource scope và policy version.
- Xác thực principal và quyền DELETE trước khi bắt đầu.
- Ghi tombstone hoặc deletion ledger theo giao thức bền vững.
- Không để writer tạo lại record sau tombstone mà không có transaction mới được phép.
- Phân biệt xóa logical với gỡ file entry và sanitization media.
- Không dùng overwrite bằng Java để cam kết secure erase trên SSD hoặc filesystem copy-on-write.
- Theo dõi mọi bản sao và nơi tạo bản sao.
- Xử lý replica, index, cache, export, snapshot và backup theo policy.
- Giữ tombstone qua thời gian backup/replica cần thiết.
- Áp dụng deletion ledger khi restore backup trước khi mở traffic.
- Không xóa blob deduplicated khi vẫn còn reference.
- Quản lý encryption key và bản sao khóa trong một lifecycle riêng.
- Không bỏ qua legal hold hoặc retention requirement.
- State machine phải thể hiện pending, partial và verified rõ ràng.
- Retry idempotent và có thể phục hồi sau crash.
- Audit kết quả thực tế, không chỉ ghi rằng request đã được nhận.
- Chỉ tuyên bố mức xóa đã đạt khi có evidence tương ứng.

Đánh giá rủi ro xóa tệp cần theo dõi dữ liệu qua toàn bộ vòng đời, từ file gốc tới replica, snapshot, bản export và backup. Files.delete giúp gỡ tên file khỏi namespace nhưng không bảo đảm sanitization vật lý; tombstone giúp ngăn ứng dụng phục vụ record đã xóa nhưng phải được giữ đủ lâu để replica và restore xử lý; backup cần retention và deletion replay; crypto-erasure chỉ có giá trị khi mọi bản sao khóa được kiểm soát. Khi inventory, state machine, restore workflow và audit evidence được thiết kế cùng nhau, hệ thống mới có thể mô tả trung thực dữ liệu nào đã được xóa, dữ liệu nào còn phải giữ và rủi ro nào vẫn tồn tại.

