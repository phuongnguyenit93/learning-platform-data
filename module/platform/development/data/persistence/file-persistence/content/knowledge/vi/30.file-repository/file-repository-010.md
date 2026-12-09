# So sánh các mô hình kho theo tính đúng và chi phí vận hành

Một file repository có thể được tổ chức theo nhiều cách: lưu toàn bộ trạng thái trong một file snapshot, tạo một file cho mỗi record, gom file theo entity, ghi thay đổi vào append-only log, kết hợp snapshot với write-ahead log (WAL), hoặc publish các generation bất biến. Mỗi mô hình làm cho một số thao tác đơn giản hơn và đẩy độ phức tạp sang những phần khác như transaction, recovery, index, backup, cleanup hoặc vận hành.

Không có mô hình tốt nhất cho mọi workload. Một file snapshot dễ hiểu nhưng mỗi lần cập nhật có thể phải ghi lại lượng dữ liệu lớn. Một file cho mỗi record giúp cô lập cập nhật nhưng tạo nhiều thao tác metadata và không tự cung cấp transaction nhiều record. Append-only log có thể ghi tuần tự hiệu quả nhưng cần framing, recovery tail và compaction. Snapshot cộng WAL giảm thời gian khởi động nhưng đòi hỏi checkpoint boundary chính xác. Vì vậy, lựa chọn phải cân bằng **tính đúng của dữ liệu** với **chi phí triển khai và vận hành**.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**, tập trung vào lưu trữ dữ liệu bền vững bằng Java **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Mô tả cấu trúc, ranh giới transaction và failure mode của từng mô hình kho.
- So sánh snapshot đơn tệp, file-per-record, directory-per-entity, append-only log, segmented log, snapshot+WAL và immutable generation.
- Đánh giá chi phí đọc/ghi, số thao tác metadata, dung lượng, index và compaction.
- Xác định mô hình nào đáp ứng atomicity, concurrency, crash recovery và backup.
- Chọn mô hình dựa trên kích thước dữ liệu, tỷ lệ đọc/ghi và yêu cầu consistency.
- Nhận diện khi file repository đã trở nên phức tạp đến mức nên dùng database hoặc storage service.
- Thiết kế phép thử để xác nhận giả định trước khi triển khai.

## 1. Bắt đầu từ workload và invariant

Đừng chọn mô hình chỉ vì nó có ít dòng code hoặc benchmark tốt trong một tình huống. Trước tiên, mô tả workload:

| Thuộc tính | Câu hỏi |
|---|---|
| Kích thước dữ liệu | Tổng dữ liệu bao nhiêu byte? Số record và kích thước trung bình mỗi record? |
| Đọc | Đọc toàn bộ, theo ID, theo range hay theo thứ tự thời gian? |
| Ghi | Ghi mới, cập nhật tại chỗ, append hay xóa? |
| Write ratio | Bao nhiêu phần trăm request làm thay đổi dữ liệu? |
| Transaction | Một update thay đổi một record hay nhiều record liên quan? |
| Concurrency | Một writer, nhiều thread hay nhiều process? |
| Durability | Có thể mất bao nhiêu thay đổi sau crash? |
| Recovery | Ứng dụng phải khởi động lại trong bao lâu? |
| Retention | Có cần giữ lịch sử hoặc khôi phục về mốc trước không? |
| Deployment | Local disk, volume container hay network filesystem? |

Sau đó viết invariant. Ví dụ:

- Một record đã báo commit phải tồn tại sau restart theo durability contract.
- Reader không được thấy record chỉ được ghi một nửa.
- Index và data phải thuộc cùng generation.
- Một transaction nhiều record phải xuất hiện toàn bộ hoặc không xuất hiện.
- Sequence trong log không trùng và không giảm.
- Cleanup không xóa file còn được manifest hoặc reader tham chiếu.
- Backup restore phải tạo ra một trạng thái có thể parse và xác minh.

Invariant xác định mô hình nào có thể đáp ứng. Nếu yêu cầu transaction nhiều record nhưng mô hình chỉ thay thế từng file độc lập, cần thêm protocol commit hoặc chọn mô hình khác.

## 2. Các trục so sánh

Đánh giá mỗi mô hình trên cùng một nhóm tiêu chí:

1. **Atomicity**: một thay đổi được công bố ở ranh giới nào?
2. **Isolation**: nhiều writer có thể xung đột ra sao?
3. **Durability**: dữ liệu đã commit được bảo vệ trước những loại crash nào?
4. **Consistency**: reader có thể thấy trạng thái pha trộn hay không?
5. **Recovery**: cần scan, replay, rebuild hoặc rollback những gì?
6. **Read/write cost**: số byte và số thao tác filesystem cho mỗi thay đổi.
7. **Metadata cost**: số file, directory entry, open/stat/rename/delete.
8. **Operational burden**: compaction, backup, monitoring, migration và repair.
9. **Growth behavior**: hiệu năng và độ phức tạp thay đổi ra sao khi dữ liệu tăng.

Một mô hình có thể có write cost thấp nhưng recovery phức tạp. Một mô hình khác có transaction dễ hiểu nhưng mỗi lần cập nhật tốn nhiều I/O. Hãy so sánh toàn bộ vòng đời thay vì chỉ đo thời gian ghi thành công.

## 3. Bảng tổng quan các mô hình

| Mô hình | Đơn vị ghi thường gặp | Điểm mạnh | Chi phí/rủi ro chính |
|---|---|---|---|
| Một file snapshot | Toàn bộ trạng thái | Dễ đọc, dễ verify và restore | Rewrite lớn; writer cạnh tranh trên một file. |
| Một file mỗi record | Một record | Cô lập cập nhật, lookup theo ID đơn giản | Nhiều file và metadata; transaction nhiều record khó. |
| Directory mỗi entity | Một entity hoặc nhóm file | Dễ tổ chức vòng đời theo entity | Rename/delete directory và transaction nhiều file cần protocol. |
| Append-only log | Một event/record append | Ghi tuần tự, giữ lịch sử | Replay dài, tail dở dang, compaction và index. |
| Segmented log | Một segment chứa nhiều record | Giới hạn kích thước log, cleanup theo segment | Rotation, manifest và cross-segment recovery. |
| Snapshot + WAL | WAL mỗi update, snapshot mỗi checkpoint | Recovery nhanh hơn replay toàn log | Checkpoint boundary, WAL retention và replay phức tạp. |
| Immutable generations | Một generation hoàn chỉnh | Reader có snapshot nhất quán, publish bằng pointer | Copy-on-write, dung lượng tạm và garbage collection. |
| Content-addressed blobs | Một blob bất biến theo hash | Dedup, integrity và reuse | Manifest/reference tracking và orphan cleanup. |

Các mô hình có thể kết hợp. Ví dụ, immutable generation có thể chứa nhiều segment log và index; snapshot+WAL có thể dùng file-per-record làm blob store. Khi kết hợp, phải chỉ rõ mô hình nào quyết định commit và mô hình nào chỉ là cách tổ chức payload.

## 4. Mô hình một file snapshot

Toàn bộ trạng thái được serialize thành một file, ví dụ JSON, binary record stream hoặc format có header/version/checksum:

~~~text
store/
  current.snapshot
~~~

Khi cập nhật, ứng dụng thường:

1. Đọc snapshot hiện tại.
2. Áp dụng thay đổi trong memory.
3. Serialize trạng thái mới vào file tạm cùng filesystem.
4. Force file và xác minh checksum/format.
5. Publish file mới bằng atomic replace theo provider.

### Tính đúng

Nếu protocol ghi file tạm rồi publish nguyên tử được hỗ trợ, reader mở path sau publication sẽ thấy snapshot cũ hoặc snapshot mới. Reader đã mở file cũ có thể tiếp tục đọc object cũ trên các filesystem cho phép semantics đó; không nên giả định mọi provider xử lý handle giống nhau.

Một file snapshot không tự giải quyết hai writer. Nếu cả hai cùng đọc snapshot generation 10, cùng sửa rồi publish, writer sau có thể làm mất thay đổi của writer trước. Cần serialize read-modify-write bằng JVM lock và inter-process lock phù hợp, hoặc dùng version compare-and-swap tại nơi có thẩm quyền.

### Chi phí vận hành

- Mỗi commit có thể phải serialize và ghi lại toàn bộ dữ liệu.
- Cần đủ dung lượng cho snapshot cũ, file tạm và snapshot mới cùng tồn tại.
- Startup thường đơn giản: đọc, parse và verify một file.
- Backup và restore dễ hiểu nếu snapshot tự chứa.
- Một file lớn có thể khó update một phần và khó phân vùng tải.

### Phù hợp khi

- Dữ liệu nhỏ hoặc vừa.
- Tỷ lệ ghi thấp.
- Cần một trạng thái toàn cục nhất quán.
- Khởi động và restore đơn giản quan trọng hơn chi phí rewrite.

Không nên chọn mô hình này chỉ vì file hiện tại còn nhỏ nếu dự báo tăng trưởng cho thấy mỗi update sẽ phải rewrite hàng gigabyte.

## 5. Mô hình một file cho mỗi record

Mỗi record có một file riêng, tên file được tạo từ ID an toàn:

~~~text
records/
  customer-001.rec
  customer-002.rec
  customer-003.rec
~~~

### Tính đúng

Một record có thể được thay thế độc lập. Với update an toàn, ghi nội dung mới vào temp file, force, rồi publish bằng atomic replace nếu provider hỗ trợ. Nếu process crash khi đang ghi temp, record cũ vẫn có thể còn nguyên và temp dở dang được cleanup sau.

Điểm yếu lớn là transaction nhiều record. Ví dụ chuyển tiền cần giảm số dư tài khoản A và tăng số dư tài khoản B. Thay thế hai file riêng không tạo transaction nguyên tử: crash giữa hai lần publish có thể chỉ một tài khoản được cập nhật. Cần journal/transaction manifest hoặc một commit pointer cho toàn nhóm thay đổi.

### Chi phí vận hành

- Lookup theo ID dễ nếu ID map trực tiếp sang path.
- Một update nhỏ không cần rewrite toàn bộ dataset.
- Số lượng file tăng theo số record; listing, backup, antivirus scan, metadata server và cleanup có thể trở thành nút thắt.
- Index bổ sung có thể cần rebuild hoặc đồng bộ với record file.
- Rename/delete hàng loạt tạo nhiều metadata operation.

### Phù hợp khi

- Record tương đối độc lập.
- Update chủ yếu một record mỗi transaction.
- Số lượng file nằm trong giới hạn đã đo và provider xử lý metadata tốt.
- Có thể rebuild index từ record files.

Nếu có hàng triệu hoặc hàng chục triệu record nhỏ, benchmark phải bao gồm open, stat, directory listing và backup; throughput byte đơn thuần không phản ánh chi phí thật.

## 6. Mô hình directory cho mỗi entity

Một entity được lưu trong một thư mục chứa record chính, attachments, metadata và index phụ:

~~~text
entities/
  order-1042/
    record.bin
    attachments/
      invoice.pdf
    metadata.json
  order-1043/
    record.bin
    attachments/
      receipt.pdf
~~~

### Tính đúng

Directory giúp gom file cùng vòng đời và quyền truy cập. Có thể tạo entity mới trong staging directory, ghi đủ file rồi rename directory vào namespace chính. Tuy nhiên, atomic rename directory chỉ công bố namespace theo semantics provider; nó không tự đảm bảo dữ liệu bên trong đã durable hoặc update hai entity là một transaction.

Update entity hiện có vẫn có thể liên quan nhiều file. Nếu thay record.bin trước rồi crash trước metadata.json, entity có thể ở trạng thái pha trộn. Dùng manifest generation trong entity hoặc immutable subdirectory rồi đổi pointer để reader biết bộ file nào thuộc cùng phiên bản.

### Chi phí vận hành

- Dễ xóa, archive hoặc phân quyền theo entity.
- Directory tree sâu làm tăng chi phí traversal và backup.
- Một entity nhiều attachments có thể tạo metadata workload lớn.
- Di chuyển entity giữa shard/directory có thể cần copy hoặc rename tùy filesystem.
- Cleanup phải xử lý symlink, open handle và reader đang sử dụng.

### Phù hợp khi

- Entity có nhiều file liên quan và cần quản lý vòng đời cùng nhau.
- Đọc/ghi thường ở phạm vi một entity.
- Có thể xây protocol commit ở cấp entity.

## 7. Append-only log

Thay vì sửa record tại chỗ, mỗi thay đổi được ghi thêm vào cuối log:

~~~text
events.log
  record 1: CREATE customer-1
  record 2: UPDATE customer-1
  record 3: CREATE customer-2
  record 4: DELETE customer-1
~~~

Record log nên có framing rõ ràng:

~~~text
MAGIC | VERSION | LENGTH | SEQUENCE | PAYLOAD | CHECKSUM
~~~

Không dùng newline làm framing nếu payload có thể chứa newline hoặc byte tùy ý.

### Tính đúng

Append-only giảm nhu cầu ghi đè record hiện hữu và giữ lịch sử thay đổi. Tuy nhiên, một lần append có thể ghi được một phần rồi process crash. Recovery phải scan record theo length/checksum, nhận diện tail chưa hoàn chỉnh và cắt bỏ hoặc quarantine phần chưa commit theo protocol.

Nhiều writer cùng append cần serialization và sequence allocation rõ ràng. StandardOpenOption.APPEND không tự bảo đảm một record nhiều byte được ghi nguyên tử trên mọi provider. Dùng một writer thread, lock được kiểm chứng hoặc log shard riêng.

### Chi phí vận hành

- Ghi tuần tự thường phù hợp với workload nhiều update.
- Đọc trạng thái hiện hành có thể cần replay toàn log hoặc dùng index.
- Log tăng không giới hạn nếu không có compaction.
- Xóa logic cần tombstone; không thể chỉ bỏ record cũ mà vẫn giữ lịch sử nhất quán.
- Recovery time tăng theo số record cần scan/replay.

### Phù hợp khi

- Ghi append nhiều, đọc lịch sử hoặc audit quan trọng.
- Có thể chấp nhận index/replay và compaction.
- Cần lưu event để dựng lại trạng thái.

## 8. Segmented log

Segmented log chia log thành các file có kích thước hoặc sequence range giới hạn:

~~~text
log/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  CURRENT
~~~

Khi segment hiện hành đạt ngưỡng, writer đóng và force segment đó, tạo segment mới rồi cập nhật metadata hiện hành.

### Tính đúng

Mỗi segment cần header có version, ID và sequence range. Manifest hoặc metadata phải xác định segment nào đã commit và segment nào đang active. Khi crash trong rotation, recovery cần phân biệt segment đã đóng hoàn chỉnh với segment đang ghi dở.

Không xóa segment cũ chỉ vì segment mới đã tạo. Index, snapshot, backup hoặc consumer có thể còn phụ thuộc vào sequence trong segment đó.

### Chi phí vận hành

- Giới hạn kích thước file và giúp archive/delete theo nhóm.
- Có thể parallelize upload/backup theo segment bất biến.
- Cần quản lý rotation, manifest, sequence continuity và retention.
- Index phải ánh xạ key/sequence tới segment và offset.

### Phù hợp khi

- Append workload lớn.
- Cần retention theo thời gian hoặc sequence.
- Muốn giới hạn phạm vi scan và backup.

## 9. Snapshot kết hợp write-ahead log

Snapshot chứa trạng thái tại checkpoint. WAL chứa các thay đổi đã commit sau checkpoint:

~~~text
snapshot at sequence 500
       |
       v
WAL: 501, 502, 503, 504, ...
~~~

Khi khởi động, ứng dụng nạp snapshot rồi replay WAL từ sequence tiếp theo.

### Tính đúng

WAL phải được ghi bền vững trước khi báo transaction thành công theo durability contract. Record cần sequence, length, checksum và commit boundary. Checkpoint phải ghi snapshot tương ứng với một sequence cụ thể, force và publish snapshot, rồi mới cho phép retention loại bỏ WAL đã được bao phủ.

Nếu xóa WAL quá sớm, snapshot có thể không đủ để phục hồi. Nếu replay lại record đã được áp dụng vào snapshot, dữ liệu có thể bị áp dụng hai lần nếu operation không idempotent hoặc không có sequence boundary.

### Chi phí vận hành

- Ghi update thường nhỏ hơn rewrite toàn snapshot.
- Startup chỉ replay phần WAL sau checkpoint.
- Cần checkpoint định kỳ và theo dõi WAL growth.
- Recovery phải xử lý partial tail và duplicate sequence.
- Backup cần snapshot cùng WAL range đủ để dựng một trạng thái nhất quán.

### Phù hợp khi

- Dữ liệu lớn hơn mức phù hợp cho rewrite toàn bộ mỗi lần.
- Cần phục hồi nhanh hơn replay toàn bộ lịch sử.
- Có đội ngũ đủ khả năng kiểm thử WAL, checkpoint và recovery.

## 10. Immutable generations

Mỗi lần commit tạo một generation mới bất biến. Writer ghi toàn bộ file cần thiết vào directory riêng, verify rồi publish một pointer nhỏ:

~~~text
store/
  generations/
    gen-000041/
      data.bin
      index.bin
      manifest.json
    gen-000042/
      data.bin
      index.bin
      manifest.json
  CURRENT
~~~

### Tính đúng

Reader đọc CURRENT một lần rồi dùng đúng generation đó cho toàn request. Writer không sửa file generation đã publish. Khi generation mới hoàn chỉnh, cập nhật pointer bằng protocol atomic publish đã được kiểm chứng.

Mô hình này tạo ranh giới snapshot rõ ràng và tránh reader kết hợp data/index của hai phiên bản. Tuy nhiên, nhiều writer vẫn cần lock hoặc compare-and-swap để không cùng publish dựa trên một base generation.

Reader dài hạn cần pin/lease generation. Garbage collector chỉ được xóa generation không còn là CURRENT, không có reader pin và không còn backup/replication dependency.

### Chi phí vận hành

- Tốn dung lượng vì nhiều generation cùng tồn tại.
- Write amplification cao nếu mỗi generation copy toàn bộ data.
- Có thể giảm chi phí bằng copy-on-write, hard link hoặc immutable blob reference, nhưng semantics phải được kiểm chứng.
- GC và retention phức tạp hơn.
- Restore đơn giản nếu generation tự mô tả đầy đủ bằng manifest.

### Phù hợp khi

- Read snapshot consistency quan trọng.
- Data/index/manifest cần được publish cùng nhau.
- Reader có thể giữ generation trong thời gian xử lý.
- Dung lượng dư cho staging và retention.

## 11. Content-addressed blobs

Blob được lưu theo hash của nội dung thay vì tên nghiệp vụ:

~~~text
blobs/
  4a/
    4a91...bin
  8f/
    8f20...bin
manifests/
  generation-42.json
CURRENT
~~~

Manifest ánh xạ record ID tới blob hash. Cùng một payload có thể được nhiều record hoặc generation tham chiếu mà không phải lưu lặp.

### Tính đúng

Blob bất biến sau khi tạo; hash được xác minh khi đọc hoặc backup. Manifest là điểm công bố mapping. Update manifest cần atomic/versioned publish. Không xóa blob chỉ vì một record vừa bỏ reference: generation cũ, backup hoặc reader có thể vẫn cần blob đó.

Garbage collection cần mark-and-sweep hoặc reference tracking. Nếu reference metadata không đầy đủ, GC có thể xóa blob còn sống. Nếu chỉ giữ blob mà mất manifest, dữ liệu không thể được diễn giải.

### Chi phí vận hành

- Dedup và integrity tốt khi nội dung trùng lặp.
- Blob immutable dễ cache và truyền tải.
- Tăng chi phí manifest/reference management.
- GC cần scan tất cả root references và giữ grace period.
- Hash algorithm/version và migration phải được quản lý.

### Phù hợp khi

- Nhiều generation chia sẻ payload bất biến.
- Có dữ liệu trùng lặp đáng kể.
- Có manifest và GC protocol được kiểm thử.

## 12. So sánh sâu theo tính đúng

| Mô hình | Atomicity tự nhiên | Multi-record transaction | Crash recovery | Concurrency |
|---|---|---|---|---|
| Một file snapshot | Có thể publish cả snapshot qua replace | Dễ nếu toàn trạng thái nằm trong snapshot | Đọc snapshot cuối; xử lý temp dở dang | Coarse-grained writer lock. |
| File-per-record | Có thể atomic ở từng file | Không tự có | Kiểm tra từng file; journal nếu cần transaction nhiều record. | Nhiều record độc lập có thể ghi song song. |
| Directory-per-entity | Có thể publish entity directory theo provider | Chỉ trong phạm vi protocol entity | Kiểm tra manifest/file trong entity | Khóa theo entity; nhiều entity song song. |
| Append-only log | Record commit cần framing/protocol | Có thể gom nhiều record vào một commit group | Scan tail và replay | Thường cần single writer hoặc log coordination. |
| Segmented log | Commit trong active segment | Có thể theo commit group | Scan segment active và validate manifest | Writer thường tuần tự theo log. |
| Snapshot + WAL | WAL commit boundary và checkpoint | Có thể nếu WAL transaction group rõ ràng | Load snapshot rồi replay WAL | Serialize sequence; group commit có thể tăng throughput. |
| Immutable generation | Pointer publication có thể atomic | Có nếu generation chứa toàn bộ transaction | Chọn generation đã commit và verify | Writers phải serialize hoặc CAS base generation. |
| Content-addressed | Blob create bất biến; manifest commit | Manifest/root quyết định transaction | Verify hash và rebuild references | Blob create song song; manifest update cần coordination. |

“Có thể atomic” không có nghĩa API tự cung cấp transaction. Tính đúng phụ thuộc filesystem, commit protocol, lock, durability và recovery được triển khai.

## 13. So sánh chi phí đọc, ghi và metadata

Giả sử có N record, mỗi record trung bình S byte và một update thay đổi K record. Đây là mô hình chi phí khái niệm; chi phí thực tế phụ thuộc serialization, cache, filesystem và thiết bị.

| Mô hình | Chi phí ghi điển hình | Chi phí đọc điển hình | Metadata |
|---|---|---|---|
| Một file snapshot | O(N × S) cho full rewrite | O(N × S) để load toàn bộ; lookup trong memory nhanh | Rất ít file. |
| File-per-record | O(K × S) payload | O(1) path lookup theo ID, cộng open/read | O(N) file và directory entry. |
| Directory-per-entity | O(file thay đổi trong entity) hoặc tạo generation entity | Tốt khi đọc theo entity | Nhiều directory và file. |
| Append-only log | O(bytes append) | Replay O(L), với L là tổng byte/record phải scan, nếu không có index | Ít file nhưng log tăng liên tục. |
| Segmented log | O(bytes append) cộng rotation | Scan theo segment/index | Một file mỗi segment. |
| Snapshot + WAL | O(bytes WAL) cho update; checkpoint O(N × S) | Snapshot load + replay phần WAL | Snapshot, WAL và metadata checkpoint. |
| Immutable generation | Có thể O(N × S) nếu full copy; thấp hơn nếu chia sẻ blob | Reader mở generation đã chọn | Nhiều file/generation và pointer. |
| Content-addressed | O(bytes blob mới) + manifest | Lookup manifest rồi đọc blob | Blob nhiều, manifest/reference cần quản lý. |

Độ phức tạp Big-O không thể thay thế benchmark. Một triệu lần open file nhỏ có thể chậm hơn nhiều so với ghi một file lớn dù tổng byte tương đương. Ngược lại, rewrite tuần tự một snapshot lớn có thể đạt throughput tốt hơn hàng triệu metadata operation.

## 14. Chi phí vận hành theo vòng đời

Đánh giá cả những công việc phải chạy sau khi repository đi vào production:

| Công việc | Mô hình thường có chi phí cao |
|---|---|
| Startup/recovery | Append log dài; snapshot+WAL nếu checkpoint cũ. |
| Compaction | Append-only log, segmented log và content-addressed GC. |
| Backup | File-per-record nhiều file nhỏ; generation lớn cần copy nhiều byte. |
| Restore | WAL chain dài hoặc incremental dependency phức tạp. |
| Cleanup | Directory-per-entity và immutable generation có reader pin. |
| Index rebuild | File-per-record và log nếu index không được snapshot. |
| Monitoring | WAL/segment lag, generation backlog, orphan blob và temp file. |
| Migration | Schema/version trong nhiều file hoặc nhiều generation. |

Một mô hình rẻ khi ghi có thể đắt khi restore. Ví dụ, log append nhanh nhưng nếu replay mất hàng giờ thì RTO không đạt. Một mô hình có write amplification cao có thể vẫn hợp lý nếu snapshot nhỏ và restore đơn giản.

## 15. Chi phí dung lượng và write amplification

Write amplification là lượng byte hệ thống phải ghi so với lượng byte nghiệp vụ thay đổi.

Ví dụ, một record 2 KB thay đổi:

- Snapshot 500 MB có thể phải serialize lại gần 500 MB.
- File-per-record có thể chỉ ghi lại file 2 KB cộng metadata.
- WAL có thể append vài KB, rồi checkpoint snapshot sau đó.
- Immutable generation full-copy có thể tạo thêm hàng trăm MB; copy-on-write blob có thể chỉ tạo blob mới và manifest.

Nhưng write amplification không chỉ là byte:

- Temp file và directory metadata.
- Checksum/hash computation.
- Index update/rebuild.
- WAL force hoặc group commit.
- Replication và backup copy.

Đo cả bytes written, số thao tác open/write/force/rename và thời gian giữ lock.

## 16. Transaction boundary quyết định độ phức tạp

Hãy xác định đơn vị nào phải commit nguyên tử:

- Một record.
- Một entity gồm nhiều file.
- Một batch nhiều record.
- Toàn bộ snapshot.
- Một event group trong log.

Nếu transaction chỉ thay đổi một record, file-per-record có thể đủ. Nếu transaction cập nhật nhiều record, có thể cần:

- Write-ahead journal ghi intent và commit marker.
- Immutable generation chứa toàn bộ thay đổi rồi publish pointer.
- Manifest commit group ánh xạ các file version mới.
- Database transaction engine.

Không ghép nhiều thao tác Files.move rồi gọi cả chuỗi đó là transaction. Process có thể crash sau bất kỳ move nào. Recovery cần biết bước nào đã commit và bước nào phải hoàn tất hoặc rollback.

## 17. Concurrency và phạm vi khóa

Mô hình dữ liệu quyết định phạm vi khóa:

| Mô hình | Phạm vi khóa thường gặp |
|---|---|
| Một snapshot | Toàn repository hoặc toàn snapshot. |
| File-per-record | Theo record ID; transaction nhiều record cần thứ tự khóa toàn cục. |
| Directory-per-entity | Theo entity ID. |
| Append-only log | Một writer lock hoặc một log coordinator. |
| Segmented log | Một writer cho active segment; rotation lock. |
| Snapshot + WAL | WAL writer/sequence coordinator và checkpoint lock. |
| Immutable generation | Commit pointer/base generation; reader pin riêng. |
| Content-addressed | Blob create không cần overwrite; manifest root cần lock/CAS. |

Trong một JVM, dùng ReentrantLock hoặc cơ chế tương đương để điều phối thread trước khi lấy FileLock. Giữa process, mọi writer phải dùng cùng lock file/path và cùng protocol. Trên network filesystem, kiểm thử lock từ nhiều host; không suy luận từ local filesystem.

Nếu lock có thể hết lease trong network partition, stale writer có thể quay lại. Khi đó cần fencing token hoặc single-writer owner; một lock file đơn giản không đủ để loại bỏ split-brain.

## 18. Recovery: từng mô hình cần làm gì?

| Mô hình | Recovery sau crash |
|---|---|
| Một file snapshot | Chọn snapshot đã publish; kiểm tra checksum; cách ly temp file dở dang. |
| File-per-record | Validate record; xử lý file tạm; rebuild index; journal cho transaction nhiều record. |
| Directory-per-entity | Kiểm tra manifest/entity generation; xử lý directory staging chưa publish. |
| Append-only log | Scan framing/checksum; xác định tail hoàn chỉnh; truncate/quarantine tail dở dang theo policy. |
| Segmented log | Validate segment header, sequence continuity và manifest; xử lý segment cuối chưa đóng. |
| Snapshot + WAL | Load snapshot rồi replay WAL sau checkpoint; bỏ record chưa commit. |
| Immutable generation | Chọn generation có commit marker/manifest hợp lệ; không chọn staging dở dang. |
| Content-addressed | Verify blob hash; rebuild reference map; chỉ GC sau khi xác minh root references. |

Recovery phải idempotent. Chạy lại sau khi recovery process crash không được làm mất thêm dữ liệu hoặc áp dụng một transaction hai lần.

## 19. Backup và restore theo mô hình

- Snapshot đơn tệp: backup một file đã commit và manifest/checksum đi kèm.
- File-per-record: cần snapshot nhất quán của cả directory tree hoặc inventory/version boundary; copy từng file khi writer đang chạy có thể trộn thời điểm.
- Directory-per-entity: pin entity generation hoặc snapshot storage trước khi copy.
- Append/segmented log: giữ checkpoint/base cùng log range liên tục và manifest sequence.
- Snapshot + WAL: backup snapshot và mọi WAL segment cần để replay đến target point.
- Immutable generation: pin generation và copy đúng toàn bộ file mà manifest tham chiếu.
- Content-addressed: backup root manifest cùng mọi blob reachable; xác minh hash trước khi công bố backup.

Backup không chỉ là copy file. Phải biết tập file nào tạo thành một restore point nhất quán. Thử restore vào thư mục mới, xác minh checksum, schema, index và invariant nghiệp vụ.

## 20. Index là một phần của mô hình, không phải phụ kiện vô hại

Index giúp truy vấn nhanh nhưng tạo thêm trạng thái phải đồng bộ:

- Index có thể được rebuild từ data hoặc là dữ liệu authoritative riêng.
- Nếu index và data được publish độc lập, reader có thể thấy mismatch.
- Index generation/version phải khớp data generation.
- Index rebuild cần thời gian, dung lượng tạm và kiểm soát writer.
- Backup phải lưu index cùng data hoặc ghi rõ cách rebuild.

Nếu index có thể rebuild, manifest nên ghi format/version và generation nguồn. Nếu không thể rebuild vì mất dữ liệu gốc, index phải được coi là một phần bắt buộc của transaction/backup.

## 21. Schema version và migration

Repository tồn tại lâu dài sẽ thay đổi record format:

- Thêm field.
- Đổi kiểu dữ liệu.
- Đổi encoding hoặc checksum.
- Tách một record thành nhiều file.
- Gộp nhiều file thành segment.
- Thay index format.

Mỗi file/manifest cần version format đủ để parser biết cách đọc. Migration nên tạo candidate mới, verify rồi publish generation; tránh sửa hàng triệu file tại chỗ mà không có checkpoint và resume protocol.

Giữ reader tương thích trong khoảng migration nếu ứng dụng cần rolling deployment. Nếu hai phiên bản ứng dụng chạy đồng thời, định nghĩa rõ phiên bản nào được phép ghi format mới và phiên bản cũ xử lý ra sao.

## 22. Đánh giá mô hình qua ví dụ workload

### Workload A: cấu hình ứng dụng nhỏ

- Dữ liệu vài trăm KB đến vài MB.
- Ít update, chủ yếu load lúc startup.
- Một process ghi.
- Cần backup và restore đơn giản.

Một file snapshot thường là lựa chọn hợp lý. Full rewrite dễ chấp nhận, schema và checksum dễ kiểm soát. Thêm WAL hoặc compaction có thể làm tăng code và vận hành mà không đem lại lợi ích đáng kể.

### Workload B: hàng trăm nghìn hồ sơ độc lập

- Mỗi request đọc hoặc cập nhật một hồ sơ.
- Ít transaction nhiều hồ sơ.
- Cần archive/delete theo hồ sơ.

File-per-record hoặc directory-per-entity có thể phù hợp. Cần benchmark metadata operations, giới hạn số file mỗi directory, path encoding, index rebuild và backup consistency.

### Workload C: event ingest liên tục

- Ghi append nhiều.
- Cần audit/history.
- Đọc trạng thái hiện hành qua index.

Append-only hoặc segmented log có thể phù hợp. Cần single writer/lock protocol, framed records, checksum, sequence, tail recovery, checkpoint và compaction.

### Workload D: dữ liệu lớn, đọc snapshot nhiều

- Reader cần view nhất quán.
- Writer cập nhật theo batch.
- Có thể giữ nhiều generation trong thời gian reader hoạt động.

Immutable generations kết hợp manifest và copy-on-write blob có thể phù hợp. Cần dung lượng cho generation cũ, pin/lease và garbage collection.

### Workload E: nhiều host cùng cập nhật nhiều record

- Nhiều writer độc lập.
- Transaction nhiều record.
- Cần isolation, conditional update và recovery mạnh.

Đây là dấu hiệu cần đánh giá database hoặc single-writer service. Chỉ dùng network filesystem nếu mọi consistency, locking, fencing và durability contract đã được chứng minh; file share không tự biến thành transaction engine.

## 23. Bảng chọn nhanh theo đặc điểm workload

| Nhu cầu chính | Mô hình nên đánh giá trước | Điều phải chứng minh |
|---|---|---|
| Dataset nhỏ, ít ghi, restore đơn giản | Một file snapshot | Atomic replace và writer serialization. |
| Update độc lập theo ID | File-per-record | Path safety, per-record atomicity và index consistency. |
| Nhiều file trong một entity | Directory-per-entity | Entity commit manifest và cleanup safety. |
| Append nhiều, cần lịch sử | Append-only/segmented log | Framing, sequence, tail recovery và compaction. |
| Dataset lớn, recovery nhanh | Snapshot + WAL | WAL durability, checkpoint boundary và retention. |
| Reader cần point-in-time view | Immutable generation | Pointer publication, pin và GC. |
| Payload trùng lặp nhiều | Content-addressed blobs | Hash verification, manifest và reference GC. |
| Multi-host transaction mạnh | Database hoặc single-writer service | Isolation, fencing, recovery và availability. |

Đây là shortlist để benchmark, không phải quyết định tự động. Có thể loại một mô hình sớm nếu nó không đáp ứng invariant bắt buộc.

## 24. Khi nào file repository trở nên quá phức tạp?

Đếm số lượng protocol mà nhóm phải tự xây:

- Multi-record transaction.
- Isolation và conflict detection.
- WAL/checkpoint.
- Secondary index consistency.
- Crash recovery và idempotency.
- Multi-process hoặc multi-host coordination.
- Fencing và leader ownership.
- Backup dependency/point-in-time restore.
- Schema migration và rolling compatibility.
- Query, range scan và compaction.

Nếu phần lớn danh sách này đều cần, chi phí tự phát triển một storage engine có thể vượt chi phí vận hành một database phù hợp. Database không tự động giải quyết mọi vấn đề, nhưng thường cung cấp transaction, recovery và concurrency control đã được kiểm thử rộng rãi.

Một file database cũng không mặc nhiên an toàn khi đặt trên network share. Phải tuân thủ storage support matrix của database và nhà cung cấp; nhiều engine yêu cầu locking/durability semantics cụ thể.

## 25. Benchmark phải đo correctness cùng performance

Thiết kế benchmark theo các phase:

1. Tạo dataset có phân bố kích thước giống production.
2. Chạy workload đọc/ghi tuần tự.
3. Tăng concurrency và đo lock wait.
4. Chạy workload mixed read/write.
5. Restart và đo recovery time.
6. Tạo backup và restore.
7. Chạy cleanup/compaction dưới tải.
8. Kiểm tra invariant và checksum sau mỗi phase.

Các chỉ số:

- Throughput records/s và bytes/s.
- P50/P95/P99 latency cho read, write, commit và force.
- Bytes written trên mỗi byte nghiệp vụ thay đổi.
- Số open/stat/list/rename/delete.
- Số file và directory entry.
- Index size và rebuild time.
- WAL/segment backlog.
- Startup/recovery time.
- Backup/restore time và dung lượng staging.
- Lock contention, timeout và số transaction retry.

Không chọn mô hình chỉ vì throughput trung bình cao. Nếu P99 vượt SLO hoặc recovery vượt RTO, mô hình đó không phù hợp.

## 26. Ví dụ Java: publish snapshot bằng file tạm

Đoạn code minh họa cách ghi một snapshot vào temp file, force nội dung và yêu cầu provider atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class SnapshotPublisher {
    void publishSnapshot(Path target, byte[] payload) throws IOException {
        Path absoluteTarget = target.toAbsolutePath();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
                parent, "tmp-" + absoluteTarget.getFileName().toString() + ".", ".tmp");
        boolean published = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(payload);
                while (buffer.hasRemaining()) {
                    int written = channel.write(buffer);
                    if (written == 0) {
                        throw new IOException("Snapshot write made no progress");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(temp, absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
                published = true;
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException(
                        "Filesystem does not support required atomic publication",
                        unsupported);
            }
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

Đây là ví dụ cho snapshot đơn file. **ATOMIC_MOVE** phụ thuộc provider. Khi yêu cầu ATOMIC_MOVE, các option khác có thể bị bỏ qua và hành vi khi target đã tồn tại phụ thuộc implementation; phải test trường hợp replace trên filesystem thực tế. Không fallback sang copy/delete rồi vẫn tuyên bố atomic.

**force(true)** yêu cầu force nội dung và metadata file theo semantics provider, nhưng Java NIO không cung cấp một cách portable để force directory entry trên mọi filesystem. Nếu durability sau mất điện là yêu cầu, cần kiểm chứng OS/filesystem/storage cụ thể và có thể cần native/platform-specific support.

Ví dụ cũng chưa có lock. Trong ứng dụng nhiều writer, phải bảo vệ toàn bộ read-modify-write và publication bằng coordinator phù hợp. Không chỉ khóa đoạn **Files.move**.

## 27. Ví dụ layout cho snapshot + WAL

Một layout tối thiểu có thể là:

~~~text
repository/
  snapshots/
    snapshot-000500.bin
    snapshot-000500.manifest
  wal/
    wal-000501.log
    wal-000502.log
  CURRENT
  LOCK
~~~

Manifest snapshot cần ghi sequence đã được bao phủ. WAL record cần sequence và checksum. Khi checkpoint:

1. Chọn một commit boundary.
2. Tạo snapshot tương ứng boundary đó.
3. Force và verify snapshot.
4. Publish manifest/current snapshot.
5. Chỉ sau khi snapshot đã commit và backup/retention policy cho phép mới xóa WAL cũ hơn boundary.

Không dùng tên file hoặc modification time làm bằng chứng sequence đã commit. Sequence và commit marker phải nằm trong format được verify.

## 28. Ví dụ layout cho immutable generation

~~~text
repository/
  generations/
    gen-000120/
      records/
      index/
      manifest.json
      COMMITTED
    gen-000121/
      records/
      index/
      manifest.json
      COMMITTED
  CURRENT
  LOCK
  staging/
~~~

Writer xây generation mới trong staging, verify toàn bộ file, ghi manifest và commit marker theo protocol rồi publish vào generations. Cuối cùng, cập nhật CURRENT. Reader đọc CURRENT một lần và pin generation. Cleanup chỉ xóa generation khi không còn CURRENT, reader pin, backup hoặc dependency nào tham chiếu.

Nếu generation chứa nhiều file, atomic move một directory có thể không được hỗ trợ hoặc không có semantics giống local filesystem. Có thể publish generation bằng immutable directory đã hoàn chỉnh rồi atomically replace một pointer nhỏ; phần pointer vẫn phải được test.

## 29. Những sai lầm khi so sánh mô hình

### Chỉ so tốc độ ghi

Bỏ qua startup, recovery, backup, restore và compaction. Đo toàn bộ vòng đời.

### Đếm file mà không đo metadata

Hai triệu file nhỏ có thể gây vấn đề listing/open/backup dù tổng byte thấp. Benchmark cả metadata operation.

### Cho rằng một file cho mỗi record tự tạo transaction

Atomicity từng file không phải atomicity của nhiều file. Cần journal hoặc commit generation.

### Cho rằng append không thể bị ghi dở

Crash có thể xảy ra giữa record. Cần framing, checksum và tail recovery.

### Xóa WAL ngay sau checkpoint bắt đầu

Checkpoint chưa publish có thể chưa đủ để restore. Chỉ xóa theo durable checkpoint boundary.

### Garbage collect generation quá sớm

Reader hoặc backup có thể còn tham chiếu generation cũ. Dùng pin/lease và retention grace period.

### Dùng hash blob nhưng bỏ quên manifest

Blob còn nguyên không giúp dựng record nếu mapping đã mất. Backup root manifest và toàn bộ blob reachable.

### Coi network filesystem như database

Mount không tự cung cấp transaction, fencing hoặc consistency contract. Qualification từng thuộc tính trên đúng provider.

## 30. Quy trình lựa chọn mô hình

1. Thu thập workload: N, kích thước record, read/write ratio, concurrency và growth.
2. Viết invariant và transaction boundary.
3. Loại các mô hình không thể đáp ứng atomicity/durability bắt buộc.
4. Ước tính byte rewrite, metadata operations, index và storage amplification.
5. Ước tính startup, recovery, backup, restore và compaction.
6. Chọn hai hoặc ba mô hình khả thi để prototype.
7. Chạy correctness test, fault injection và benchmark trên storage mục tiêu.
8. Đánh giá chi phí vận hành, monitoring, repair và schema migration.
9. Kiểm tra khả năng tăng trưởng và đường chuyển sang mô hình khác.
10. Ghi lại quyết định, giả định, giới hạn và ngưỡng cần đánh giá lại.

## Bài tập thực hành

Thiết kế một repository lưu 500.000 record, mỗi record trung bình 4 KB. Workload có 90% read theo ID, 9% update một record và 1% transaction cập nhật cùng lúc ba record. Hệ thống chạy một JVM trên local disk trong giai đoạn đầu nhưng có kế hoạch chạy nhiều process trên shared storage sau này. Yêu cầu: sau khi API báo commit, record phải sống sót qua process restart; recovery dưới 2 phút; backup hằng ngày và restore một generation cụ thể.

So sánh ít nhất bốn mô hình: snapshot đơn tệp, file-per-record, append-only log và snapshot+WAL hoặc immutable generation. Với mỗi mô hình, ghi rõ transaction boundary, cách khóa, failure mode, recovery, index, backup, chi phí metadata và write amplification. Ước tính số file và dung lượng tạm cần thiết.

Chọn hai mô hình có vẻ phù hợp nhất, viết prototype Java 11 và chạy cùng một workload. Đo P50/P95/P99 read/write latency, throughput, bytes written, số metadata operation, startup/recovery time và backup/restore time. Chèn crash trước và sau commit marker, xác minh invariant của transaction ba record. Cuối cùng, viết quyết định kiến trúc nêu lý do chọn, giới hạn, chi phí vận hành và điều kiện khiến bạn phải chuyển sang database hoặc single-writer service.
