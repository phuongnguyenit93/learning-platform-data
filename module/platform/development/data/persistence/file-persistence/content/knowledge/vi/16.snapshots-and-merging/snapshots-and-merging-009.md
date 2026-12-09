# Cập nhật manifest và chuyển thế hệ dữ liệu

Trong hệ thống lưu trữ bằng tệp, snapshot, journal segment và index thường được tạo ở những thời điểm khác nhau. Khi snapshot mới đã ghi xong nhưng index chưa hoàn tất, hoặc journal đã được chuyển sang segment mới nhưng manifest vẫn trỏ tới segment cũ, reader có thể ghép các file không thuộc cùng một trạng thái logic. Kết quả là dữ liệu bị thiếu, record bị áp dụng hai lần hoặc index trỏ sai offset.

Manifest giải quyết vấn đề này bằng cách công bố một tập file như một thế hệ dữ liệu (generation) nhất quán. Chuyển generation là thao tác tạo đầy đủ các file của thế hệ mới, xác minh chúng, rồi cập nhật một điểm tham chiếu hiện hành. Reader chỉ sử dụng các file được manifest đã commit chỉ định. Nếu process crash trước điểm công bố, thế hệ cũ vẫn hiện hành; nếu crash sau điểm công bố, thế hệ mới được dùng và các file cũ được giữ lại cho reader đang hoạt động hoặc recovery.

## 1. Manifest và generation có vai trò gì?

Một generation mô tả một view dữ liệu có thể được đọc nhất quán. Tùy thiết kế, nó có thể gồm:

- Snapshot tại checkpoint sequence `C`.
- Journal segment chứa các thay đổi sau checkpoint.
- Index được xây dựng từ snapshot và journal đến một watermark cụ thể.
- Metadata về schema, format, checksum và quan hệ với generation trước.
- Backup/reference đến các file cần thiết để phục hồi.

Manifest là bản mô tả có thẩm quyền cho view đó. Nó cho biết file nào thuộc generation, file nào được dùng làm snapshot, journal bắt đầu từ sequence nào, index đã bao phủ đến đâu và checksum nào cần khớp.

Ví dụ layout:

```text
store/
  generations/
    gen-0042/
      snapshot-0042.snap
      journal-0042.log
      transaction-index-0042.idx
      manifest.json
    gen-0043/
      snapshot-0043.snap
      journal-0043.log
      transaction-index-0043.idx
      manifest.json
  current.manifest
  locks/
    store-writer.lock
```

`current.manifest` là điểm tham chiếu ổn định để reader tìm generation hiện hành. `manifest.json` trong từng generation mô tả đầy đủ các file của generation đó. Tên file chỉ hỗ trợ nhận diện; nội dung manifest, checksum và commit protocol mới xác nhận generation nào đã được công bố.

### 1.1. Generation khác sequence

Generation nhận diện một layout hoặc một tập file vật lý. Sequence nhận diện thứ tự thay đổi logic trong journal. Hai giá trị này không thay thế nhau.

Ví dụ compaction có thể tạo `gen-0043` từ `gen-0042` nhưng giữ nguyên logical checkpoint 9000. Offset trong segment thay đổi dù sequence không đổi. Index cũ vẫn có thể có sequence 9000 nhưng không còn trỏ đúng vị trí trong layout mới.

Ngược lại, journal có thể append sequence 9001 đến 9050 mà không cần thay snapshot generation. Khi đó generation vật lý giữ nguyên nhưng watermark dữ liệu tăng. Manifest/index phải thể hiện rõ index đã bao phủ đến sequence nào.

### 1.2. Manifest không phải danh sách file được quét tự do

Không tạo manifest bằng cách liệt kê mọi file trong thư mục rồi chọn file mới nhất. Thư mục có thể còn file `.tmp`, orphan sau crash, backup cũ hoặc generation chưa commit. Manifest phải được tạo từ một quy trình publish có thứ tự và chỉ tham chiếu những file đã được xác minh.

## 2. Manifest cần chứa những metadata nào?

Một manifest nên đủ thông tin để reader xác định một source view và kiểm tra mọi thành phần:

| Trường | Ý nghĩa |
|---|---|
| `manifestFormatVersion` | Phiên bản cấu trúc manifest. |
| `generation` | ID duy nhất của generation này. |
| `parentGeneration` | Generation trước mà generation mới kế thừa hoặc thay thế. |
| `sourceLayoutId` | ID của layout snapshot/segment mà index phụ thuộc. |
| `snapshotFile` | Tên snapshot đã publish. |
| `snapshotCheckpoint` | Sequence cuối đã được đưa vào snapshot. |
| `journalSegments` | Danh sách segment và thứ tự replay sau snapshot. |
| `committedSequence` | Watermark journal đã commit tại thời điểm manifest được tạo, nếu được đóng băng trong manifest. |
| `indexFile` | Tên index generation được công bố. |
| `indexThroughSequence` | Sequence cuối đã được phản ánh trong index. |
| `indexSourceLayoutId` | Layout mà các offset/index entry tham chiếu. |
| `schemaVersion` | Phiên bản schema nghiệp vụ/record. |
| `fileLength` và checksum | Kiểm tra kích thước và tính toàn vẹn của từng file. |
| `createdAt` | Thời điểm tạo, chỉ phục vụ vận hành. |

Ví dụ manifest khái niệm:

```json
{
  "manifestFormatVersion": 2,
  "generation": "gen-0043",
  "parentGeneration": "gen-0042",
  "sourceLayoutId": "layout-0043",
  "schemaVersion": 5,
  "snapshot": {
    "file": "snapshot-0043.snap",
    "checkpointSequence": 9000,
    "length": 8192,
    "sha256": "..."
  },
  "journalSegments": [
    {
      "file": "journal-0043.log",
      "firstSequence": 9001,
      "lastCommittedSequence": 9050,
      "length": 65536,
      "sha256": "..."
    }
  ],
  "index": {
    "file": "transaction-index-0043.idx",
    "throughSequence": 9050,
    "sourceLayoutId": "layout-0043",
    "length": 4096,
    "sha256": "..."
  }
}
```

Đây là ví dụ cho journal segment đã được đóng tại sequence 9050. Nếu journal tiếp tục append sau khi manifest được publish, cần quy định active segment và cách reader xác định committed tail mới nhất. Không được để một trường `lastCommittedSequence` cố định trong manifest trở nên lỗi thời mà reader vẫn coi đó là watermark hiện hành.

### 2.1. Phân biệt checkpoint, journal tail và index watermark

Ba mốc này có ý nghĩa khác nhau:

- `snapshotCheckpoint`: trạng thái snapshot đã bao gồm đến sequence nào.
- `journalCommittedSequence`: journal đã commit đến sequence nào.
- `indexThroughSequence`: index đã phản ánh đến sequence nào.

Thông thường:

\[
snapshotCheckpoint \le indexThroughSequence \le journalCommittedSequence
\]

Nếu index chỉ được xây dựng từ snapshot, `indexThroughSequence` bằng checkpoint. Reader cần replay/overlay journal từ checkpoint + 1. Nếu index được xây dựng từ snapshot và một phần journal, reader chỉ cần áp dụng phần journal sau `indexThroughSequence`.

Không giả định index luôn bao phủ toàn bộ journal tail. Nếu index chưa theo kịp, lookup cần overlay delta hoặc chờ rebuild; không được trả `not found` từ index cũ như thể dữ liệu chưa tồn tại.

### 2.2. Checksum manifest và checksum file

Checksum của snapshot/index xác minh byte của từng file. Checksum manifest xác minh nội dung manifest. Nhưng checksum không tự chứng minh manifest đã commit. Manifest cần một điểm công bố có thứ tự, chẳng hạn atomic replace của pointer hoặc commit record riêng.

Nếu manifest có checksum nằm ngay trong chính nội dung manifest, cần định nghĩa chính xác vùng byte được băm, ví dụ canonical payload bỏ trường checksum. Tránh vòng lặp tự tham chiếu.

## 3. Quy trình chuyển generation tổng thể

Giả sử generation hiện hành là `gen-0042`, snapshot checkpoint 8000 và journal đã commit đến 9000. Ứng dụng muốn tạo snapshot mới tại sequence 9000 và chuyển sang `gen-0043`.

Quy trình đơn giản, dễ kiểm chứng:

1. Lấy exclusive writer/recovery lock để cố định source state.
2. Đọc và xác minh manifest hiện hành `gen-0042`.
3. Replay snapshot và journal đến sequence 9000 để có state nhất quán.
4. Tạo snapshot mới ở `gen-0043` với checkpoint 9000.
5. Tạo journal segment mới bắt đầu từ sequence 9001 hoặc tham chiếu các segment còn cần thiết.
6. Dựng index từ đúng snapshot/layout và watermark đã chọn.
7. Force, đóng và kiểm tra độc lập tất cả file mới.
8. Tạo manifest `gen-0043`, ghi rõ snapshot, journal, index, checksum và parent generation.
9. Publish các file generation và manifest bất biến.
10. Cập nhật `current.manifest` bằng commit protocol.
11. Chỉ sau điểm commit mới coi `gen-0043` là hiện hành.
12. Nhả lock và giữ `gen-0042` đến khi không còn reader/backup/recovery cần.

Giữ lock trong toàn bộ bước 1 đến 10 là cách đơn giản nhưng có thể chặn writer lâu. Với kho lớn, có thể dùng barrier protocol: khóa ngắn để chốt sequence `C`, seal segment cũ và tạo segment mới bắt đầu từ `C + 1`. Trước khi nhả lock cho writer tiếp tục, phải publish một **bridge manifest** vẫn dùng snapshot cũ nhưng tham chiếu cả segment đã seal lẫn segment mới đang active. Nhờ vậy, mọi record append sau `C` vẫn thuộc một source view có thể recovery nếu process crash trong lúc snapshot mới đang được tạo. Sau đó, tạo snapshot từ prefix bất biến đến `C` và publish generation cuối có snapshot checkpoint `C` cùng journal tail bắt đầu từ `C + 1`. Cách tối ưu này phức tạp hơn và phải đảm bảo transaction không bị chia giữa hai segment.

## 4. Chốt một checkpoint nhất quán

Snapshot phải đại diện cho state sau khi áp dụng chính xác mọi transaction đến checkpoint `C`.

Một trình tự barrier có thể là:

1. Lấy exclusive lock cho partition/store.
2. Xác định `C` là sequence cuối cùng đã commit.
3. Đóng segment hiện tại hoặc ghi boundary xác nhận segment kết thúc tại `C`.
4. Tạo segment mới bắt đầu từ `C + 1`.
5. Tạo và force bridge manifest tham chiếu snapshot cũ, segment đã seal và segment active mới.
6. Commit bridge manifest/pointer trong khi vẫn giữ lock.
7. Chỉ sau khi bridge view đã được công bố mới nhả lock để writer tiếp tục append vào segment mới.
8. Dựng snapshot từ source prefix đã đóng tại `C`.
9. Tạo generation cuối với snapshot checkpoint `C` và journal sau `C`; xác minh rồi publish manifest cuối.

Không lấy `C` bằng cách đọc `Files.size()` hoặc timestamp. `C` phải đến từ commit protocol của journal sau khi record/transaction đã được xác minh.

Nếu crash trước khi bridge manifest được commit, writer chưa được phép tiếp tục trên segment mới và recovery dùng manifest cũ. Nếu crash sau bridge commit nhưng trước manifest cuối, recovery dùng bridge manifest cùng journal active để giữ mọi write sau `C`; không được xóa segment cũ hoặc bỏ segment mới chỉ vì snapshot mới chưa hoàn tất.

Bridge manifest cũng phải giữ metadata index cũ và `indexThroughSequence` của nó. Trong lúc index generation mới chưa sẵn sàng, reader dùng index cũ cùng journal overlay từ watermark của index đến committed tail. Nếu ứng dụng không có overlay an toàn, hãy tiếp tục chặn writer/reader theo maintenance protocol cho đến khi manifest cuối được commit.

### 4.1. Không chia đôi transaction

Nếu transaction gồm nhiều record, barrier chỉ được đặt giữa hai transaction đã commit. Không rotate journal sau event thứ nhất nhưng trước commit marker của transaction. Nếu format cho phép transaction tiếp tục qua segment, manifest/replay phải mô tả rõ transaction boundary; cách đơn giản hơn là bảo đảm transaction không bị chia khi rotate.

### 4.2. Snapshot phải phản ánh cùng một sequence

Không bắt đầu snapshot từ cache RAM ở thời điểm khác với checkpoint journal. Nếu cache mới cập nhật đến 8999 nhưng checkpoint khai báo 9000, snapshot và journal sẽ không khớp. Hãy dựng snapshot từ state đã replay đến `C` hoặc từ một state snapshot được khóa/version hóa tại đúng `C`.

## 5. Tạo file generation mới theo thứ tự an toàn

File của generation mới nên có tên bất biến, không ghi đè file generation cũ:

```text
gen-0043/
  snapshot-0043.tmp
  journal-0043.tmp
  transaction-index-0043.tmp
  manifest.tmp
```

Sau khi ghi, force và validate, file được publish sang tên chính thức trong cùng filesystem. Ví dụ:

```text
gen-0043/
  snapshot-0043.snap
  journal-0043.log
  transaction-index-0043.idx
  manifest.json
```

Thứ tự tạo file có thể tùy implementation, nhưng manifest chỉ được tạo/công bố sau khi mọi file nó tham chiếu đã hoàn chỉnh và xác minh được.

### 5.1. Snapshot

- Serialize state tại checkpoint `C`.
- Ghi format version, schema version, generation, checkpoint, payload length và checksum.
- Ghi đủ byte, xử lý partial write.
- Gọi `FileChannel.force(true)` theo durability policy.
- Đóng file và đọc lại để xác minh header, length, checksum và invariant.

### 5.2. Journal segment

- Ghi segment ID, first sequence, format version và schema compatibility.
- Nếu segment mới bắt đầu từ `C + 1`, kiểm tra record đầu tiên và sequence liên tục theo quy tắc.
- Nếu segment cũ được giữ lại, manifest phải xác định chính xác thứ tự replay và segment nào có thể archive.
- Không sửa nội dung segment đã seal; nếu cần thay đổi, tạo generation mới.

### 5.3. Index

- Dựng từ đúng source view và ghi `sourceLayoutId`.
- Ghi `indexThroughSequence` rõ ràng.
- Xác minh mọi offset/record ID tham chiếu đến file trong cùng generation/layout.
- Force, mở lại và validate trước khi manifest tham chiếu.

### 5.4. Đồng bộ directory metadata

`FileChannel.force(true)` trên file yêu cầu đồng bộ nội dung và metadata của file, nhưng không cung cấp một cam kết portable rằng directory entry của tên file mới đã bền vững qua mất điện. Nếu hợp đồng yêu cầu chống power loss, cần cơ chế đồng bộ thư mục phù hợp nền tảng và kiểm thử trên filesystem triển khai. Java chuẩn không có một API directory fsync portable giống nhau trên mọi provider.

## 6. Cập nhật manifest như một điểm commit

Không cập nhật manifest hiện hành trước khi snapshot, journal và index mới đã sẵn sàng. Manifest là điểm reader dựa vào để chọn generation; vì vậy, việc công bố manifest mới là commit point của chuyển generation.

Một mô hình có hai tầng:

```text
current.manifest
    -> generation = gen-0043
    -> manifestHash = ...

generations/gen-0043/manifest.json
    -> snapshot-0043.snap
    -> journal-0043.log
    -> transaction-index-0043.idx
```

Reader đọc `current.manifest`, xác minh hash rồi mở manifest bất biến của generation được chỉ định. Manifest bất biến liệt kê chính xác các file và checksum.

### 6.1. Ghi pointer tạm rồi publish

Ví dụ Java tối giản cho việc ghi một pointer nhỏ và publish bằng atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.write(buffer);
        if (count <= 0) {
            throw new IOException("Pointer write made no progress");
        }
    }
}

static void publishCurrentPointer(Path pointer, String content)
        throws IOException {
    Path target = pointer.toAbsolutePath().normalize();
    Path parent = target.getParent();
    if (parent == null) {
        throw new IOException("Pointer has no parent directory");
    }

    Path temp = Files.createTempFile(parent,
            target.getFileName() + ".", ".tmp");
    boolean moved = false;
    IOException failure = null;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(bytes));
            channel.force(true);
        }

        // Không fallback sang move thường nếu atomic move không hỗ trợ.
        Files.move(temp, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        moved = true;
    } catch (AtomicMoveNotSupportedException unsupported) {
        IOException error = new IOException(
                "Atomic manifest pointer publication is unavailable",
                unsupported);
        failure = error;
        throw error;
    } catch (IOException error) {
        failure = error;
        throw error;
    } finally {
        if (!moved) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                if (failure != null) {
                    failure.addSuppressed(cleanupFailure);
                } else {
                    throw cleanupFailure;
                }
            }
        }
    }
}
```

Ví dụ minh họa việc không hạ cấp atomicity. Provider có thể có semantics riêng khi `ATOMIC_MOVE` và đích đã tồn tại; phải kiểm thử đúng trường hợp thay thế pointer trên filesystem triển khai. Nếu provider không đáp ứng semantics cần thiết, fail closed hoặc dùng commit log/pointer protocol khác đã được thiết kế. Không bỏ `ATOMIC_MOVE` rồi coi move thường là tương đương.

`force(true)` trên file pointer chưa bảo đảm directory entry đã bền vững qua mất điện. Nếu thao tác move thành công nhưng bước đồng bộ directory metadata thất bại, pointer mới có thể đã xuất hiện nhưng durability chưa được xác nhận; kết quả commit cần được xem là chưa rõ và xử lý qua recovery.

### 6.2. Pointer cần có generation và hash

Pointer không nên chỉ chứa `gen-0043`. Nên chứa thêm manifest hash hoặc checksum để reader xác minh đúng nội dung manifest:

```text
generation=gen-0043
manifestSha256=...
pointerFormatVersion=1
```

Reader xác minh pointer format, mở đúng manifest generation và so hash. Nếu hash sai hoặc manifest thiếu, không tự chọn generation khác theo tên file; chuyển store sang recovery-required.

### 6.3. Manifest generation bất biến

Sau khi publish `manifest.json` cho `gen-0043`, không chỉnh sửa file đó tại chỗ. Nếu metadata cần thay đổi, tạo generation/manifest revision mới rồi cập nhật pointer. Điều này giúp reader đã pin manifest cũ tiếp tục đọc một view ổn định.

## 7. Reader phải pin một generation trong suốt thao tác

Reader không nên đọc pointer một lần để xác minh index rồi đọc pointer lần nữa để mở snapshot. Writer có thể chuyển pointer giữa hai lần đọc, khiến reader ghép index của generation 42 với snapshot generation 43.

Quy trình reader:

1. Lấy shared lock hoặc đọc pointer generation bất biến theo protocol.
2. Đọc pointer đúng một lần và xác minh checksum.
3. Mở manifest generation được pointer chỉ định.
4. Xác minh manifest hash, format version và các metadata bắt buộc.
5. Mở snapshot, journal và index đúng theo manifest đó.
6. Xác minh checksum/length và source generation của từng file.
7. Giữ các handle/reference đến hết lookup hoặc transaction.
8. Nhả lock/reference sau khi hoàn tất.

Nếu dùng immutable generation, reader có thể không cần giữ shared lock suốt lookup, nhưng cleanup phải bảo đảm file không bị xóa khi reader còn dùng. Nếu dùng lock-based protocol, writer phải lấy exclusive lock trên cùng stable lock file trước khi publish và cleanup.

### 7.1. Không trộn manifest cũ với file mới

Reader đã đọc manifest 42 phải tiếp tục mở các file của generation 42, ngay cả khi pointer đổi sang 43 trong lúc request chạy. Không resolve một tên ổn định như `snapshot.current` sau khi đã đọc manifest cũ nếu tên đó có thể bị thay thế; hãy dùng tên generation bất biến.

### 7.2. Reader nhiều process

Một process không tự nhận thông báo khi process khác đổi pointer. Nếu process cần cache manifest/index trong RAM, nó phải có cơ chế refresh generation, polling, notification hoặc lease. Khi phát hiện generation mới, process mở và xác minh view mới rồi publish cache mới một lần; không mutate cache đang được request khác dùng.

## 8. Writer và nhiều process cùng chuyển generation

Chỉ một writer nên được quyền commit pointer cho cùng storage view tại một thời điểm. Có thể dùng:

- `ReentrantLock` trong JVM để phối hợp thread.
- `FileLock` trên stable lock file để phối hợp process.
- Compare-and-publish kiểm tra `parentGeneration` vẫn là generation hiện hành trước khi commit.

Trước khi publish, builder phải xác minh manifest hiện hành vẫn là parent mà nó đã dùng làm đầu vào. Nếu process khác đã publish generation mới, builder cũ không được ghi đè pointer bằng generation dựa trên dữ liệu stale.

Ví dụ:

```text
Builder A đọc current = gen-0042
Builder B đọc current = gen-0042
Builder A tạo gen-0043 và publish
Builder B tạo gen-0044 dựa trên gen-0042
```

Nếu B publish thẳng, nó có thể bỏ mất thay đổi của A. Compare-and-publish phải phát hiện `current != parentGeneration` và buộc B rebase/rebuild hoặc dừng.

Lock file dùng cho coordination phải ổn định. Không xóa/recreate lock file trong lúc process khác có thể giữ khóa. Trong cùng JVM, lấy mutex trước khi xin `FileLock` để tránh `OverlappingFileLockException`.

## 9. Merging journal vào snapshot

Chuyển generation thường đi cùng compaction/merge: áp dụng journal cũ vào snapshot mới để giảm số record cần replay khi khởi động.

Ví dụ generation cũ:

```text
snapshot-0042.snap  checkpoint 8000
journal-0042-a.log  8001..8500
journal-0042-b.log  8501..9000
```

Sau khi merge đến sequence 9000:

```text
snapshot-0043.snap  checkpoint 9000
journal-0043.log    bắt đầu từ 9001
```

Snapshot 0043 phải chứa state sau khi replay toàn bộ transaction đến 9000. Manifest 0043 chỉ tham chiếu journal bắt đầu sau checkpoint đó. Khi reader dùng snapshot 0043, không replay lại journal 8001..9000 vì sẽ áp dụng thay đổi hai lần.

### 9.1. Giữ nguyên lịch sử cần thiết

Không phải mọi journal cũ đều có thể xóa ngay sau merge. Có thể cần giữ để backup, audit, replication, debug hoặc restore về checkpoint cũ. Manifest mới chỉ quyết định dữ liệu nào cần để dựng state hiện hành; retention policy quyết định khi nào segment cũ được archive/xóa.

Nếu journal là nguồn audit hoặc lịch sử nghiệp vụ, compaction snapshot không thay thế nghĩa vụ giữ lịch sử đó. Có thể archive segment cũ sang khu vực retention riêng sau khi backup và kiểm chứng.

### 9.2. Index phải được dựng lại hoặc xác minh theo layout mới

Compaction thường thay offset, segment ID hoặc cách nhóm record. Index cũ có thể không còn dùng được dù logical sequence giữ nguyên. Generation mới phải có index được dựng từ snapshot/segment mới hoặc metadata mapping chứng minh index cũ vẫn hợp lệ.

Không chỉ sửa tên file index cũ để gắn vào generation mới. So sánh source layout ID, checkpoint, key schema version và checksum.

## 10. Crash recovery trong lúc chuyển generation

Manifest commit point giúp recovery xác định generation nào được công bố:

| Điểm crash | Trạng thái có thể còn lại | Quy tắc recovery |
|---|---|---|
| Đang ghi snapshot/index temp | File temp dở dang. | Giữ pointer cũ; không dùng temp. |
| File generation mới đã force nhưng chưa validate | File hoàn chỉnh hoặc lỗi chưa phát hiện. | Chỉ tiếp tục sau validation; nếu không, giữ như orphan. |
| Các file mới đã publish, manifest chưa publish | File generation mới chưa được tham chiếu. | Reader tiếp tục dùng generation cũ. |
| Manifest mới đã publish, pointer chưa đổi | Manifest mới tồn tại nhưng chưa current. | Reader vẫn dùng pointer cũ. |
| Pointer move đã xảy ra, kết quả durability chưa rõ | Có thể thấy pointer cũ hoặc mới sau restart tùy filesystem. | Đọc pointer/manifest, xác minh hash và chọn generation commit hợp lệ theo protocol. |
| Pointer mới được xác minh sau restart | Generation mới đã được công bố. | Dùng generation mới; giữ generation cũ theo retention. |
| Cleanup generation cũ bị ngắt | File cũ có thể còn một phần. | Lặp cleanup idempotent sau khi kiểm tra reader lifetime. |

Recovery không chọn file generation lớn nhất. Nó đọc pointer đã commit, xác minh manifest và các file được tham chiếu. File mới nhưng chưa commit là orphan; file cũ có thể vẫn cần cho reader hoặc backup.

### 10.1. Trạng thái commit chưa rõ

Nếu `Files.move` trả lỗi sau khi provider đã thay pointer, hoặc directory sync thất bại sau move, caller không thể luôn kết luận pointer vẫn cũ. Không retry bằng cách tạo một generation khác ngay lập tức. Hãy đọc lại pointer dưới lock, xác minh manifest/hash và xác định generation nào đã được commit. Dùng generation ID/transaction ID ổn định để retry idempotent.

### 10.2. Recovery không được tự sửa manifest bằng suy đoán

Nếu pointer hỏng, hai manifest đều có vẻ hợp lệ hoặc parent chain bị đứt, không tự chọn manifest có timestamp mới nhất. Dừng ghi, giữ artifact để điều tra và dùng backup/recovery metadata có thẩm quyền. Tự chọn sai generation có thể làm mất transaction đã commit.

## 11. Cleanup và retention sau khi chuyển generation

Chỉ dọn file cũ khi đã xác minh:

- Pointer hiện hành tham chiếu generation mới.
- Manifest mới và tất cả file được tham chiếu đều hợp lệ.
- Không còn reader, writer, backup job hoặc recovery process cần generation cũ.
- Backup/retention policy cho phép loại bỏ segment/snapshot cũ.
- Không còn manifest lịch sử hoặc restore point tham chiếu file đó.

Cleanup nên idempotent. Nếu xóa một phần rồi crash, lần sau có thể tiếp tục mà không xóa nhầm file hiện hành. Dùng allowlist từ manifest/retention metadata; không xóa mọi file có prefix `gen-` hoặc mọi file cũ hơn một mốc thời gian.

Một số hệ thống giữ ít nhất hai generation gần nhất để rollback nhanh. Đây là chính sách vận hành, không thay thế backup độc lập. Nếu thiết bị lưu trữ hỏng, hai generation trên cùng thiết bị có thể cùng mất.

## 12. Backup phải khớp với manifest generation

Backup nhất quán cần chứa manifest và mọi file mà manifest tham chiếu. Nếu sao chép snapshot từ generation 43 nhưng lấy index từ generation 42, backup có thể restore thành một tập file không tương thích.

Một backup manifest có thể ghi:

- Storage generation và manifest hash.
- Snapshot generation/checkpoint.
- Danh sách journal segment và sequence range.
- Index generation và watermark.
- File length/checksum.
- Thời điểm tạo và backup ID.

Quy trình backup nên pin immutable generation hoặc lấy lock phù hợp để mọi file thuộc cùng một view. Sau backup, chạy verify/restore test trên bản sao; chỉ kiểm tra file tồn tại không chứng minh backup có thể khôi phục.

## 13. Ví dụ Java: xác minh parent trước khi commit generation

Một builder cần so sánh parent generation mà nó đã đọc với generation hiện hành ngay trước publish. Pseudocode:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void commitGeneration(GenerationCandidate candidate,
                      String expectedParent) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                writerLockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {

        CurrentPointer current = readAndVerifyCurrentPointer();
        if (!current.generation().equals(expectedParent)) {
            throw new IOException(
                    "Parent generation changed; candidate must be rebased");
        }

        validateCandidateFiles(candidate);
        publishImmutableManifest(candidate);
        publishCurrentPointer(candidate.pointerContent());
    }
}
```

`GenerationCandidate`, `CurrentPointer`, `readAndVerifyCurrentPointer`, `validateCandidateFiles`, `publishImmutableManifest` và `publishCurrentPointer` là abstraction của ứng dụng. Các thao tác publish phải dùng cùng lock protocol và commit semantics đã mô tả; không được để một đường code khác bỏ qua writer lock.

Giữ exclusive lock trong toàn bộ commit đoạn cuối ngăn writer khác thay parent sau khi kiểm tra. Công việc scan/merge nặng có thể thực hiện trước khi lấy lock nếu source generation bất biến; khi commit, builder xác minh parent và source fingerprint vẫn khớp. Nếu không khớp, candidate bị từ chối.

## 14. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
|---|---|---|
| Publish manifest trước khi file sẵn sàng | Reader mở file thiếu hoặc chưa force. | Ghi, force, validate file trước; manifest commit cuối. |
| Cập nhật snapshot, journal và index bằng các pointer rời rạc | Reader ghép các generation khác nhau. | Một manifest công bố toàn bộ source view. |
| Dùng sequence làm generation ID | Compaction có thể đổi layout nhưng giữ sequence. | Tách generation vật lý và sequence logic. |
| Reader đọc pointer nhiều lần trong một lookup | Có thể trộn manifest cũ và file mới. | Pin một manifest/generation cho toàn bộ thao tác. |
| Chọn file mới nhất theo timestamp | Có thể chọn file chưa commit. | Dùng current pointer/commit record. |
| Rebuild song song rồi publish không kiểm tra parent | Builder cũ có thể ghi đè generation mới. | Compare-and-publish dưới writer lock. |
| Xóa generation cũ ngay sau pointer switch | Reader đang dùng file cũ bị lỗi. | Reference/lease/epoch và retention. |
| Coi force file là đủ cho power-loss durability | Directory entry có thể chưa bền vững. | Xác định directory sync theo nền tảng. |
| Fallback sang move thường khi atomic move lỗi | Mất atomic publication. | Fail closed hoặc dùng commit protocol khác. |
| Xóa journal cũ ngay sau snapshot | Mất lịch sử/backup cần thiết. | Tách checkpoint eligibility khỏi retention policy. |

## 15. Kiểm thử chuyển generation và manifest

Các kiểm thử quan trọng:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Tạo generation mới thành công | Pointer trỏ tới manifest mới; mọi checksum khớp. |
| Crash khi ghi snapshot/index | Generation cũ vẫn current. |
| Crash sau publish file nhưng trước manifest | File mới bị bỏ qua như orphan. |
| Crash sau manifest nhưng trước pointer | Reader tiếp tục dùng pointer cũ. |
| Pointer move thành công nhưng kết quả chưa rõ | Restart xác minh pointer/hash và xác định current generation. |
| Manifest tham chiếu file thiếu | Không vào READY; không chọn file khác theo tên. |
| Index watermark thấp hơn journal tail | Reader overlay/replay delta hoặc chờ index cập nhật. |
| Index source layout sai | Từ chối index dù sequence giống nhau. |
| Hai builder cùng parent | Chỉ một builder commit; builder còn lại rebase/dừng. |
| Reader giữ generation cũ trong lúc switch | File cũ không bị cleanup sớm. |
| Backup đang chạy trong lúc switch | Backup vẫn chứa một generation nhất quán. |
| Cleanup crash giữa chừng | Chạy lại an toàn, không xóa file đang tham chiếu. |

Nên dùng fault injection sau từng bước ghi/force/publish và kiểm thử restart trên filesystem triển khai. Kill process không mô phỏng đầy đủ mất điện; nếu durability contract bao gồm power loss, cần kiểm thử storage/platform theo khả năng môi trường.

## 16. Checklist cập nhật manifest và chuyển generation

- [ ] Generation ID tách biệt với journal sequence/checkpoint.
- [ ] Manifest ghi parent, source layout, schema version và file references.
- [ ] Snapshot checkpoint, journal committed watermark và index watermark được phân biệt.
- [ ] Source view được pin bằng immutable generation hoặc lock/barrier protocol.
- [ ] Checkpoint được chốt tại transaction boundary đã commit.
- [ ] Snapshot, journal và index mới được ghi vào file/generation riêng.
- [ ] File được force, đóng và validate trước khi manifest tham chiếu.
- [ ] Manifest mới bất biến và có checksum/format version.
- [ ] Current pointer là commit point duy nhất và được publish theo atomic/commit protocol.
- [ ] Reader đọc pointer một lần và giữ cùng generation suốt lookup.
- [ ] Writer dùng lock và compare-and-publish để tránh ghi đè parent mới.
- [ ] Crash recovery bỏ qua generation chưa được pointer commit tham chiếu.
- [ ] Directory metadata durability được đánh giá theo nền tảng.
- [ ] Cleanup chờ reader/backup/recovery hoàn tất.
- [ ] Backup chứa manifest và toàn bộ file thuộc cùng generation.
- [ ] Có fault injection cho mọi điểm chuyển generation.

## Kết luận

Manifest là điểm công bố một thế hệ dữ liệu nhất quán gồm snapshot, journal và index. Chuyển generation cần chốt checkpoint tại transaction boundary, tạo và xác minh các file mới, ghi manifest bất biến rồi cập nhật current pointer bằng một commit protocol rõ ràng. Reader phải pin một generation trong suốt lookup; writer phải kiểm tra parent generation trước khi publish để không ghi đè thay đổi của process khác.

Generation vật lý, snapshot checkpoint, journal watermark và index watermark cần được quản lý riêng. Sau crash, reader chỉ dùng generation được pointer đã commit tham chiếu; file mới chưa công bố là orphan, còn file cũ chỉ được dọn khi không còn reader hoặc backup cần. Khi các bước này được thực hiện nhất quán, ứng dụng Java có thể merge journal vào snapshot, chuyển layout và cập nhật index mà không làm reader thấy một tập file trộn lẫn hoặc mất trạng thái đã commit.
