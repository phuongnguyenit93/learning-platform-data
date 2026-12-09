# Lưu chỉ mục trên đĩa để giảm thời gian khởi động

Với một kho dữ liệu dựa trên tệp, ứng dụng thường phải đọc log hoặc quét các tệp bản ghi để dựng trạng thái trong bộ nhớ khi khởi động. Khi dữ liệu tăng lên, bước replay này có thể kéo dài: ứng dụng phải đọc nhiều byte, giải mã bản ghi, kiểm tra checksum và áp dụng hàng loạt thay đổi trước khi có thể phục vụ truy vấn.

Một **chỉ mục lưu trên đĩa (persistent index)** giúp giảm công việc đó. Thay vì dựng lại mọi ánh xạ từ đầu mỗi lần chạy, ứng dụng lưu một snapshot chỉ mục đã được xác minh xuống tệp. Khi khởi động, ứng dụng đọc snapshot, kiểm tra phiên bản và tính toàn vẹn, sau đó chỉ replay phần log phát sinh sau checkpoint của snapshot.

Chỉ mục là dữ liệu dẫn xuất từ log hoặc các bản ghi chính. Nó giúp tra cứu và khởi động nhanh hơn, nhưng không nên trở thành nguồn sự thật duy nhất nếu ứng dụng vẫn có thể tái tạo nó từ dữ liệu gốc. Nếu index hỏng, cũ hoặc không khớp với log, ứng dụng phải có thể từ chối index đó và xây dựng lại.

## Vì sao lưu chỉ mục trên đĩa?

Giả sử một ứng dụng lưu sự kiện trong append-only log. Mỗi lần khởi động, ứng dụng đọc từ đầu log, dựng trạng thái mới nhất cho từng ID và tạo map tra cứu:

```text
records.log
  event 1: CREATE customer-1
  event 2: CREATE customer-2
  event 3: UPDATE customer-1
  ...
  event 9,000,000: UPDATE customer-1

Startup:
  đọc toàn bộ log
  -> decode từng frame
  -> kiểm tra checksum
  -> replay event
  -> dựng Map<entityId, latestState>
```

Nếu log có hàng triệu sự kiện, chi phí khởi động tăng theo số lượng dữ liệu phải đọc và áp dụng. Việc lưu snapshot index cho phép thay đổi quy trình:

```text
index.snapshot:
  checkpointSequence = 8,950,000
  entity-1 -> offset/version/state
  entity-2 -> offset/version/state
  ...

Startup:
  đọc và xác minh index.snapshot
  -> nạp ánh xạ đã có
  -> replay records.log từ sequence 8,950,001
  -> sẵn sàng phục vụ
```

Lợi ích chính:

- Giảm lượng log phải đọc khi khởi động.
- Tránh giải mã và áp dụng lại toàn bộ lịch sử mỗi lần chạy.
- Giữ được chỉ mục tra cứu nhanh giữa các lần restart.
- Có thể phục hồi index từ log nếu snapshot bị hỏng.
- Tạo checkpoint rõ ràng cho compaction và quản trị dữ liệu.

Chi phí đi kèm là phải duy trì tính nhất quán giữa log, index và checkpoint. Một index được ghi sai hoặc công bố trước khi dữ liệu gốc bền vững có thể làm ứng dụng bỏ qua sự kiện hoặc trỏ đến offset không tồn tại.

## Chỉ mục là dữ liệu dẫn xuất

Nếu log là nguồn dữ liệu chuẩn, index chỉ là bản tóm tắt có thể tái tạo. Ví dụ index có thể lưu:

| Trường | Mục đích |
|---|---|
| Entity ID | Khóa tra cứu |
| Record offset | Vị trí bản ghi mới nhất trong log |
| Record length | Độ dài frame để đọc đúng vùng |
| Entity version | Phiên bản hiện tại của đối tượng |
| State flag | Active hoặc tombstone |
| Last sequence | Sequence của sự kiện cuối đã áp dụng |

Khi cần đọc một đối tượng, ứng dụng tra ID trong index để lấy offset, sau đó đọc frame tương ứng trong log hoặc đọc snapshot payload được lưu riêng. Index không nhất thiết chứa toàn bộ dữ liệu nghiệp vụ; thường chỉ cần đủ thông tin để tìm đúng bản ghi.

Vì index có thể được dựng lại, ứng dụng nên:

- Giữ log hoặc snapshot dữ liệu gốc đủ lâu để phục hồi index.
- Xác thực index trước khi sử dụng.
- Ghi nhận checkpoint mà index đại diện.
- Không xóa log cũ trước khi snapshot/index mới được công bố và xác minh.
- Xử lý index hỏng bằng cách rebuild hoặc phục hồi từ backup.

Nếu index là bản sao duy nhất của một dữ liệu quan trọng, nó không còn đơn thuần là cache có thể tái tạo. Khi đó phải thiết kế backup, transaction và durability như đối với dữ liệu chính.

## Chọn cấu trúc chỉ mục

Loại index phụ thuộc kiểu truy vấn. Không có một cấu trúc tối ưu cho mọi workload.

| Cấu trúc | Tối ưu cho | Đặc điểm |
|---|---|---|
| Hash index | Tra cứu chính xác theo khóa | Trung bình gần O(1) khi đã nạp vào RAM; không tự hỗ trợ range scan có thứ tự |
| Sorted index | Tra cứu và duyệt theo thứ tự khóa | Có thể binary search hoặc range scan; cập nhật mảng lớn tốn chi phí |
| B-tree/B+ tree | Tra cứu và range scan trên dữ liệu lớn | Có thể lưu theo page trên đĩa, chỉ nạp các page cần thiết |
| Sparse index | Định vị gần đúng trong log đã sắp thứ tự | Nhỏ hơn full index nhưng cần scan một vùng nhỏ sau khi tìm điểm gần nhất |
| In-memory map được snapshot | Tra cứu nhanh trong phiên chạy và nạp nhanh sau restart | Snapshot có thể lớn; khi nạp vẫn cần cấp phát RAM cho map |

### Hash index

Hash index ánh xạ khóa sang offset hoặc metadata bản ghi:

```text
customer-42 -> offset 8,912,044; version 17; ACTIVE
customer-81 -> offset 8,915,208; version 3; ACTIVE
customer-99 -> offset 8,920,110; version 4; DELETED
```

Nó phù hợp khi truy vấn chủ yếu là tìm theo ID chính xác. Nếu index được lưu thành một snapshot tuần tự, lúc khởi động có thể đọc toàn bộ snapshot và dựng HashMap trong RAM. Cách này thường nhanh hơn replay log vì snapshot đã chứa trạng thái mới nhất, nhưng thời gian nạp vẫn tỷ lệ với kích thước index.

### Sorted index

Sorted index lưu entry theo thứ tự khóa. Nó phù hợp khi cần tìm theo khoảng hoặc duyệt một dải ID. Một snapshot sorted có thể dùng binary search trong mảng đã nạp hoặc dùng cấu trúc page nếu dữ liệu quá lớn.

### B-tree/B+ tree

Với index lớn hơn RAM hoặc cần cập nhật thường xuyên mà không ghi lại toàn bộ snapshot, B-tree/B+ tree có thể lưu page trên đĩa. Node gốc và một phần node nóng được cache; lookup đọc một số page theo đường đi từ root đến leaf. Đổi lại, phải xử lý split/merge page, free page, page checksum, write ordering và crash recovery.

Đối với bài toán đơn giản, snapshot hash/sorted index thường dễ triển khai và kiểm thử hơn. Không nên tự xây B+ tree chỉ vì index được lưu trên đĩa; chỉ chọn khi kích thước và workload chứng minh cần truy cập page trực tiếp.

## Thiết kế checkpoint

Checkpoint xác định trạng thái log mà snapshot index đã phản ánh. Nếu log có sequence tăng đơn điệu, snapshot có thể lưu:

- **checkpointSequence:** sequence cuối đã áp dụng vào index.
- **checkpointOffset:** byte offset ngay sau frame cuối tương ứng trong log.
- **storeId/logGeneration:** định danh kho hoặc generation log để tránh dùng index của một log khác.
- **entryCount:** số entry trong snapshot.
- **formatVersion:** phiên bản định dạng index.

Ví dụ:

```text
index snapshot:
  storeId             = 4b6c...
  logGeneration       = 12
  checkpointSequence = 950000
  checkpointOffset    = 782,441,200
  entryCount          = 145,000
```

Khi khởi động, ứng dụng xác minh snapshot thuộc đúng store/log generation. Sau đó kiểm tra checkpoint offset nằm trong phạm vi log và tương ứng với ranh giới frame hợp lệ của sequence đã lưu. Ứng dụng replay các frame sau checkpoint.

Không dùng riêng timestamp làm checkpoint. Đồng hồ có thể thay đổi, hai sự kiện có cùng timestamp và timestamp không chứng minh thứ tự commit. Sequence cùng offset hoặc segment ID là cách xác định chính xác hơn.

### Sequence và offset có vai trò khác nhau

- Sequence định danh thứ tự logic của sự kiện.
- Offset xác định vị trí byte trong tệp.
- Record length cho biết vùng byte của frame.
- Log generation xác định offset thuộc phiên bản log nào.

Nếu log được rotate thành nhiều segment, checkpoint cần segment ID cùng offset trong segment, hoặc một global sequence có thể định vị segment. Không giữ một offset trần rồi áp dụng nó lên segment mới.

## Định dạng tệp index snapshot

Tệp index cần có header để reader biết cách giải mã và kiểm tra tính toàn vẹn trước khi dùng payload. Một bố cục minh họa dùng big-endian, header cố định 72 byte:

| Offset | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 8 byte | Magic | ASCII FIDX0001 |
| 8 | 4 byte | Format version | Phiên bản encoding của index |
| 12 | 4 byte | Header length | Phiên bản này yêu cầu 72 |
| 16 | 16 byte | Store ID | UUID định danh kho dữ liệu |
| 32 | 8 byte | Log generation | Generation của log được tham chiếu |
| 40 | 8 byte | Checkpoint sequence | Sự kiện cuối đã áp dụng |
| 48 | 8 byte | Checkpoint offset | Offset ngay sau frame checkpoint |
| 56 | 8 byte | Entry count | Số entry trong payload |
| 64 | 4 byte | Payload CRC32 | Checksum của payload |
| 68 | 4 byte | Header CRC32 | Checksum 68 byte đầu của header |
| 72 | biến đổi | Entries | Các entry đã mã hóa |

Phiên bản header 72 byte này không lưu riêng trường payload length. Reader suy ra payload length bằng kích thước tệp trừ 72 sau khi xác minh tệp không ngắn hơn header và không vượt giới hạn cấu hình. Parser phải tiêu thụ đúng toàn bộ payload, không được bỏ qua byte thừa hoặc chấp nhận entry bị cắt cụt.

Một entry có thể có dạng:

```text
[keyLength: 4][key UTF-8 bytes]
[recordOffset: 8]
[recordLength: 4]
[entityVersion: 8]
[state: 1]
```

Trong ví dụ, state code 0 biểu thị ACTIVE và 1 biểu thị TOMBSTONE. Entry được sắp xếp theo thứ tự tự nhiên của String key trước khi ghi; reader giải mã key UTF-8 rồi xác minh cùng thứ tự và từ chối key trùng.

Nếu entry được sắp xếp theo key, reader có thể xác minh thứ tự và phát hiện duplicate. Nếu dùng hash table, snapshot cần lưu thêm bucket metadata hoặc một danh sách entry để dựng lại bảng. Không ghi trực tiếp serialization nội bộ của HashMap vào định dạng lâu dài vì cấu trúc nội bộ không phải hợp đồng file format ổn định.

Header và payload phải được kiểm tra riêng:

- Magic và format version phải được hỗ trợ.
- Header length phải khớp phiên bản.
- Store ID và log generation phải đúng.
- Entry count và payload length phải nằm trong giới hạn.
- Checksum header và payload phải khớp.
- Offset, length, version và state của từng entry phải hợp lệ.
- Tổng số byte đã đọc phải khớp với kích thước snapshot theo đặc tả.

CRC32 phát hiện lỗi ngẫu nhiên, không chống sửa đổi có chủ đích. Nếu cần xác thực nguồn hoặc chống giả mạo, dùng HMAC/chữ ký số với khóa được bảo vệ.

## Quy trình tạo snapshot index an toàn

Không ghi trực tiếp đè lên index đang được dùng. Nếu tiến trình dừng giữa lúc ghi, tệp index chính có thể bị cắt cụt và không còn bản cũ để phục hồi. Quy trình phổ biến là ghi vào tệp tạm cùng thư mục, đồng bộ, xác minh rồi công bố:

```text
1. Chốt checkpoint S và snapshot trạng thái tại S
2. Ghi index.tmp
3. force(index.tmp)
4. Đọc lại hoặc xác minh checksum và header
5. atomic move index.tmp -> index.current
6. Chỉ sau đó mới xem snapshot mới là checkpoint đang hoạt động
```

Tệp tạm nên nằm trong cùng thư mục với index đích để bước rename có cơ hội được thực hiện nguyên tử trên cùng FileStore. ATOMIC_MOVE có thể không được hỗ trợ; nếu không hỗ trợ, ứng dụng phải dùng chiến lược công bố khác đã được thiết kế, hoặc giữ index cũ và báo lỗi. Không copy trực tiếp vào tên index đang hoạt động rồi coi đó là atomic replace.

FileChannel.force(true) yêu cầu đồng bộ nội dung và metadata của tệp index. Độ bền của việc đổi tên và metadata thư mục sau mất điện còn phụ thuộc hệ điều hành và hệ thống tệp; Java NIO không có một cách portable thống nhất để force thư mục trên mọi nền tảng. Nếu hợp đồng yêu cầu chịu được power loss ngay sau publish, cần xác minh khả năng của nền tảng triển khai.

### Chốt trạng thái nhất quán tại sequence S

Writer có thể tiếp tục ghi trong khi compactor tạo index. Vì vậy, phải xác định snapshot phản ánh chính xác đến sequence nào:

1. Đưa một barrier vào single-writer queue hoặc khóa writer trong thời gian ngắn.
2. Chốt sequence cuối đã commit là S và offset tương ứng.
3. Tạo bản sao nhất quán của trạng thái index tại S.
4. Cho writer tiếp tục; các event mới hơn S được append vào log.
5. Ghi và công bố snapshot index đại diện S.

Sau khi snapshot được công bố, startup nạp snapshot S rồi replay log từ S+1. Nếu snapshot vô tình chứa một phần event sau S nhưng checkpoint vẫn ghi S, replay có thể áp dụng trùng. Nếu snapshot thiếu một event không được replay vì checkpoint ghi quá cao, dữ liệu sẽ bị mất khỏi trạng thái dựng lại. Do đó snapshot và checkpoint phải được chốt cùng một thời điểm logic.

## Ví dụ Java: ghi snapshot vào tệp tạm rồi công bố

Ví dụ sau minh họa snapshot nhỏ hoặc vừa được serialize vào byte array. Với index lớn, nên stream entry theo block vào channel để tránh giữ toàn bộ payload trong heap.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import java.util.zip.CRC32;

record IndexEntry(
    String key,
    long recordOffset,
    int recordLength,
    long entityVersion,
    byte state
) {}

record IndexSnapshot(
    UUID storeId,
    long logGeneration,
    long checkpointSequence,
    long checkpointOffset,
    List<IndexEntry> entries
) {
    IndexSnapshot {
        entries = List.copyOf(entries);
    }
}

final class IndexSnapshotWriter {
    private static final byte[] MAGIC =
        { 'F', 'I', 'D', 'X', '0', '0', '0', '1' };
    private static final int HEADER_SIZE = 72;
    private static final int HEADER_CRC_OFFSET = 68;
    private static final int FORMAT_VERSION = 1;
    private static final int MAX_KEY_BYTES = 1024;

    private IndexSnapshotWriter() {}

    static byte[] encodeEntries(List<IndexEntry> entries)
            throws IOException {
        for (IndexEntry entry : entries) {
            if (entry == null || entry.key() == null) {
                throw new IOException("index entry hoặc key bị null");
            }
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        List<IndexEntry> ordered = entries.stream()
            .sorted(Comparator.comparing(IndexEntry::key))
            .toList();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            String previousKey = null;
            for (IndexEntry entry : ordered) {
                if (entry.key() == null || entry.key().isEmpty()
                        || (previousKey != null
                            && previousKey.compareTo(entry.key()) >= 0)) {
                    throw new IOException("key null, rỗng hoặc trùng");
                }
                previousKey = entry.key();
                byte[] key = entry.key().getBytes(
                    java.nio.charset.StandardCharsets.UTF_8);
                if (key.length == 0 || key.length > MAX_KEY_BYTES) {
                    throw new IOException("key length không hợp lệ");
                }
                if (entry.recordOffset() < 0
                        || entry.recordLength() <= 0
                        || entry.entityVersion() <= 0
                        || (entry.state() != 0 && entry.state() != 1)) {
                    throw new IOException("index entry không hợp lệ");
                }
                out.writeInt(key.length);
                out.write(key);
                out.writeLong(entry.recordOffset());
                out.writeInt(entry.recordLength());
                out.writeLong(entry.entityVersion());
                out.writeByte(entry.state());
            }
        }
        return bytes.toByteArray();
    }

    static void writeAtomically(Path target, IndexSnapshot snapshot)
            throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Index phải có thư mục cha");
        }
        if (snapshot.storeId() == null
                || snapshot.logGeneration() < 0
                || snapshot.checkpointSequence() < 0
                || snapshot.checkpointOffset() < 0
                || snapshot.entries() == null) {
            throw new IOException("snapshot metadata không hợp lệ");
        }
        for (IndexEntry entry : snapshot.entries()) {
            if (entry == null) {
                throw new IOException("index entry bị null");
            }
            long end = Math.addExact(entry.recordOffset(), entry.recordLength());
            if (end > snapshot.checkpointOffset()) {
                throw new IOException("entry vượt checkpoint offset");
            }
        }
        Files.createDirectories(parent);

        byte[] payload = encodeEntries(snapshot.entries());
        CRC32 payloadCrc = new CRC32();
        payloadCrc.update(payload);

        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        header.put(MAGIC);
        header.putInt(FORMAT_VERSION);
        header.putInt(HEADER_SIZE);
        header.putLong(snapshot.storeId().getMostSignificantBits());
        header.putLong(snapshot.storeId().getLeastSignificantBits());
        header.putLong(snapshot.logGeneration());
        header.putLong(snapshot.checkpointSequence());
        header.putLong(snapshot.checkpointOffset());
        header.putLong(snapshot.entries().size());
        header.putInt((int) payloadCrc.getValue());

        CRC32 headerCrc = new CRC32();
        headerCrc.update(header.array(), 0, HEADER_CRC_OFFSET);
        header.putInt((int) headerCrc.getValue());
        header.flip();

        Path temp = Files.createTempFile(parent, ".index-", ".tmp");
        boolean published = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                writeFully(channel, header);
                writeFully(channel, ByteBuffer.wrap(payload));
                channel.force(true);
            }

            // Có thể thêm bước đọc lại và xác minh temp trước publish.
            Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            published = true;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }

    private static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
```

Định dạng trong ví dụ có header 72 byte: magic 8, version 4, header length 4, store UUID 16, log generation 8, checkpoint sequence 8, checkpoint offset 8, entry count 8, payload CRC 4 và header CRC 4. CRC header bao phủ 68 byte đầu, bao gồm payload CRC.

Ví dụ dùng ByteArrayOutputStream nên phù hợp index nhỏ hoặc vừa. Khi index lớn, encode theo luồng và tính checksum tăng dần; đồng thời ghi trước header tạm hoặc quay lại cập nhật header sau khi payload hoàn tất. Nếu phải quay lại cập nhật header, vẫn cần force sau khi cập nhật xong.

ATOMIC_MOVE khi đích đã tồn tại có semantics phụ thuộc provider; không giả định REPLACE_EXISTING luôn được áp dụng giống nhau trong mọi môi trường. Một lựa chọn khác là tạo tên generation duy nhất như index-000042.bin, sau đó công bố manifest nhỏ trỏ đến generation mới. Manifest cũng phải được ghi tạm, force và công bố theo quy trình an toàn.

## Đọc và xác thực index khi khởi động

Không được tin snapshot chỉ vì tệp tồn tại. Một file có thể bị cắt cụt, thuộc store khác, được tạo bởi phiên bản không tương thích hoặc có offset vượt quá log.

Thứ tự xác minh:

1. Mở index ở chế độ chỉ đọc và kiểm tra kích thước tối thiểu của header.
2. Đọc đủ header cố định.
3. Kiểm tra magic, format version và header length.
4. Kiểm tra store ID và log generation.
5. Kiểm tra entry count, payload length và giới hạn cấp phát.
6. Xác minh header CRC và payload CRC.
7. Parse từng entry, xác minh key length, offset, record length, version và state.
8. Kiểm tra entry count đúng số entry parse được và không có duplicate ngoài quy tắc.
9. Kiểm tra checkpoint offset nằm trong log và tại ranh giới frame hợp lệ.
10. Chỉ sau khi mọi kiểm tra đạt mới dùng index để phục vụ lookup.

Nếu index không hợp lệ, đánh dấu snapshot là không sử dụng được và rebuild từ log hoặc snapshot backup đã xác minh. Không cố sửa từng byte của index hỏng rồi tiếp tục vì có thể che giấu lỗi cấu trúc.

### Kiểm tra offset của entry

Mỗi entry trỏ đến một frame trong log. Reader cần xác minh:

- Offset không âm.
- Record length lớn hơn 0 và không vượt giới hạn frame.
- Phép cộng offset + length không tràn số.
- Frame nằm trước hoặc tại checkpoint offset được công bố.
- Frame có sequence/entity ID/version tương ứng với entry.
- Frame checksum hợp lệ nếu cần xác minh đầy đủ.

Việc kiểm tra tất cả entry bằng cách đọc ngẫu nhiên từng frame có thể làm startup chậm. Có thể dùng checksum tổng thể của index, log generation và checkpoint đã được xác minh để kiểm tra nhanh, sau đó xác minh lazy khi truy cập hoặc chạy audit nền. Mức kiểm tra phải phù hợp với rủi ro và hợp đồng tin cậy của snapshot.

## Startup: nạp index rồi replay phần log còn lại

Quy trình khởi động có thể được mô tả:

```text
open store
   |
   v
read index snapshot
   |
   +-- invalid / incompatible --> rebuild from retained log
   |
   v
validate storeId, generation, checkpoint
   |
   v
load entries into lookup structure
   |
   v
replay log after checkpoint
   |
   v
publish in-memory index
   |
   v
accept reads and writes
```

Pseudo-code:

```text
snapshot = tryLoadAndVerifyIndex()

if snapshot is valid
   and snapshot.storeId == currentStoreId
   and snapshot.logGeneration == currentLogGeneration
   and checkpointIsValid(snapshot):
       state = loadEntries(snapshot)
       startSequence = snapshot.checkpointSequence + 1
       startOffset = snapshot.checkpointOffset
else:
       state = emptyIndex()
       startSequence = firstSequence
       startOffset = logStart

for frame in log from startOffset:
    verify frame
    if frame.sequence >= startSequence:
        apply(frame, state)

publish state as active in-memory index
```

Chỉ bắt đầu nhận request sau khi index và phần log cần replay đã được xác minh. Nếu hệ thống cho phép phục vụ đọc trong lúc replay, API phải phân biệt dữ liệu đã sẵn sàng với dữ liệu chưa được dựng xong; nếu không, caller có thể nhận kết quả thiếu.

## Index cũ, index mới và consistency

Một snapshot có thể hợp lệ về checksum nhưng không đại diện đúng trạng thái log hiện tại. Cần phân biệt:

| Tình huống | Cách xử lý |
|---|---|
| Index hợp lệ, checkpoint thấp hơn log tail | Nạp index rồi replay suffix |
| Index hợp lệ, checkpoint bằng log tail | Nạp trực tiếp, không cần replay thêm |
| Index thuộc log generation khác | Từ chối index và rebuild/restore đúng generation |
| Index checkpoint vượt quá durable log tail | Từ chối; không bỏ qua phần log bị thiếu |
| Index checkpoint offset nằm giữa frame | Từ chối snapshot |
| Index checksum sai hoặc entry hỏng | Từ chối và rebuild |
| Index format version không hỗ trợ | Dùng reader tương thích hoặc rebuild từ nguồn hỗ trợ |
| Index cũ hơn snapshot backup đang hoạt động | Chọn generation/manifest đúng theo quy tắc recovery |

Không được chấp nhận checkpoint cao hơn dữ liệu gốc đã commit. Nếu index được công bố trước khi log tương ứng durable, snapshot có thể trỏ đến sự kiện chưa tồn tại sau crash. Thứ tự phải là: commit log trước, tạo index từ prefix đã commit, force index, rồi công bố index.

Nếu log được compaction, checkpoint cần liên kết với segment generation và manifest. Không xóa segment mà snapshot mới còn phụ thuộc. Khi snapshot index và snapshot dữ liệu được lưu riêng, manifest phải công bố cặp generation nhất quán.

## Cập nhật index trong lúc ứng dụng chạy

Sau khi khởi động, writer tiếp tục append log và cập nhật index trong RAM. Có hai chiến lược phổ biến:

### Cập nhật index trong RAM, checkpoint định kỳ

Writer append và commit event, cập nhật in-memory index. Một tác vụ checkpoint lấy snapshot nhất quán tại sequence S rồi ghi ra đĩa. Đây là cách đơn giản và phù hợp khi snapshot index có thể được tạo định kỳ.

### Cập nhật index trên đĩa theo page

Với B-tree/B+ tree hoặc cấu trúc page, writer có thể cập nhật page và journal/WAL. Cách này giảm việc ghi lại toàn bộ index nhưng phức tạp hơn: phải có write ordering, page checksum, recovery log và quy tắc split/merge an toàn.

Đừng ghi snapshot index sau mỗi event nếu nó phải serialize toàn bộ map; chi phí có thể gần bằng ghi lại cả index cho từng thay đổi. Checkpoint theo batch hoặc theo ngưỡng số event/byte thường hợp lý hơn.

## Chọn thời điểm checkpoint

Checkpoint quá thường xuyên làm tăng I/O và chi phí CPU; checkpoint quá thưa khiến startup phải replay nhiều hơn. Có thể kích hoạt checkpoint theo một hoặc nhiều ngưỡng:

- Số event kể từ checkpoint.
- Số byte log mới.
- Thời gian từ lần checkpoint gần nhất.
- Kích thước index hoặc dung lượng log.
- Cửa sổ bảo trì hoặc lúc tải thấp.

Một chính sách có thể yêu cầu checkpoint khi log suffix vượt 100.000 event hoặc 256 MiB, đồng thời không để quá một khoảng thời gian vận hành nhất định mà chưa có snapshot. Đây chỉ là ví dụ; ngưỡng phải được đo trên workload thực tế.

Theo dõi thời gian tạo snapshot, kích thước index, số event replay sau checkpoint và thời gian startup. Mục tiêu là giảm startup mà không làm checkpoint chiếm quá nhiều tài nguyên trong giờ cao điểm.

## Manifest và nhiều generation

Thay vì luôn ghi đè index.current, có thể giữ các snapshot bất biến theo generation:

```text
store/
  index-000041.bin
  index-000042.bin
  index-000043.tmp
  index.manifest
```

Quy trình:

1. Ghi index-000043.tmp.
2. Force và xác minh snapshot.
3. Rename thành index-000043.bin.
4. Ghi manifest tạm trỏ đến generation 43, checkpoint và log generation.
5. Force manifest và công bố manifest bằng atomic move.
6. Chỉ dọn generation cũ khi manifest mới đã được xác minh và backup/retention cho phép.

Nếu crash trước bước công bố manifest, manifest cũ vẫn trỏ đến snapshot cũ; tệp generation mới chỉ là orphan có thể dọn sau khi xác minh không được tham chiếu. Nếu crash sau publish manifest, startup đọc manifest rồi nạp generation mới. Đây là cách tránh một lần ghi snapshot bị dở làm mất bản index đang hoạt động.

Manifest phải có checksum, version và giới hạn đường dẫn. Tên generation nên là giá trị do ứng dụng tạo, không nhận đường dẫn tùy ý từ dữ liệu bên ngoài.

## Snapshot index và snapshot dữ liệu

Nếu index chỉ trỏ vào log, log phải còn giữ các frame mà index tham chiếu. Khi log được compact hoặc segment cũ bị xóa, offset trong index cũ có thể không còn hợp lệ.

Có hai mô hình:

- **Index trỏ vào log còn giữ:** snapshot chỉ lưu offset; giữ lại các segment cần thiết cho đến khi index mới được công bố.
- **Snapshot chứa trạng thái dữ liệu:** snapshot lưu payload hoặc trạng thái mới nhất; index trỏ vào vùng trong snapshot generation. Khi đó có thể bỏ log cũ hơn checkpoint sau khi manifest mới an toàn.

Không trộn offset của log và offset của snapshot trong cùng trường mà không có loại nguồn hoặc generation. Entry cần biết offset thuộc tệp/segment nào.

## Bảo mật và giới hạn khi đọc index

Index nằm trên đĩa phải được xem là dữ liệu có thể hỏng hoặc bị chỉnh sửa. Không cấp phát bộ nhớ theo entry count hoặc payload length trước khi kiểm tra giới hạn.

Reader nên:

- Giới hạn tổng kích thước snapshot, số entry và key length.
- Dùng phép tính có kiểm tra tràn cho offset và record length.
- Xác minh magic, version, store ID, log generation và checksum.
- Kiểm tra key encoding, duplicate và state flag.
- Không mở đường dẫn tùy ý được lưu trong index nếu không có allowlist/root cố định.
- Kiểm tra frame đích trong log trước khi dùng offset ở nơi có rủi ro cao.
- Giữ quyền ghi index cho tiến trình tin cậy.

CRC32 phát hiện lỗi ngẫu nhiên, không phải chữ ký bảo mật. Nếu index được chuyển qua kênh không tin cậy hoặc có thể bị sửa bởi tác nhân khác, dùng HMAC/chữ ký số và quản lý khóa theo chính sách.

## Kiểm thử persistent index

Kiểm thử phải chứng minh index giúp startup nhanh hơn mà không làm thay đổi trạng thái dữ liệu. Các ca quan trọng:

1. Tạo log, checkpoint index, restart và xác minh trạng thái giống replay toàn bộ log.
2. Có event sau checkpoint; startup nạp index rồi chỉ replay suffix.
3. Index rỗng, thiếu, bị cắt cụt hoặc checksum sai; ứng dụng rebuild được.
4. Index có version không hỗ trợ; ứng dụng từ chối hoặc dùng reader tương thích.
5. Store ID hoặc log generation không khớp; không dùng index nhầm kho.
6. Checkpoint offset âm, vượt log size hoặc nằm giữa frame; từ chối.
7. Entry có key length/payload length quá lớn, offset tràn hoặc record length không hợp lệ; từ chối trước cấp phát.
8. Crash trong lúc ghi temp; index hiện hành cũ vẫn dùng được.
9. Crash sau force snapshot nhưng trước publish manifest; manifest cũ vẫn hợp lệ.
10. Crash sau publish manifest; startup nạp generation mới.
11. Writer tiếp tục append trong lúc checkpoint; không mất hoặc áp dụng trùng event quanh sequence S.
12. Compaction chỉ xóa segment sau khi snapshot/manifest mới đã được xác minh.
13. Index có tombstone; replay không làm sống lại entity đã xóa.
14. Đo startup với replay toàn bộ và với snapshot; so sánh số byte đọc, số event replay và latency.

Không chỉ kiểm tra snapshot file tồn tại. Phải khởi động tiến trình mới, nạp index từ đĩa, replay suffix và so sánh kết quả với trạng thái dựng lại từ log đầy đủ.

## Đo hiệu quả

Các chỉ số cần theo dõi:

- Thời gian đọc và xác minh index.
- Thời gian dựng cấu trúc tra cứu trong RAM.
- Số byte index đã đọc.
- Số byte log suffix phải replay.
- Số event replay sau checkpoint.
- Tổng thời gian từ process start đến trạng thái ready.
- Kích thước snapshot và tốc độ tăng trưởng.
- Tỷ lệ snapshot bị từ chối/rebuild.
- Thời gian và lượng I/O của checkpoint.

Nếu index snapshot gần bằng kích thước log và vẫn phải đọc toàn bộ để dựng map, lợi ích có thể nhỏ. Nếu index nhỏ hơn đáng kể hoặc dùng page index để chỉ đọc một phần, startup và lookup có thể cải thiện rõ hơn. Hãy đo trên dữ liệu đại diện thay vì suy ra từ kích thước file đơn thuần.

## Quy trình thiết kế và vận hành

1. **Xác định nguồn sự thật:** log, segment hoặc snapshot dữ liệu nào có thể tái tạo index?
2. **Chọn cấu trúc:** hash cho point lookup, sorted cho range scan, B+ tree cho index lớn truy cập theo page.
3. **Định nghĩa format:** magic, version, store ID, generation, checkpoint, entry layout và checksum.
4. **Chốt checkpoint nhất quán:** snapshot phản ánh đúng state đến sequence S và offset tương ứng.
5. **Ghi an toàn:** temp cùng thư mục, force, xác minh và atomic publish/manifest.
6. **Khởi động an toàn:** validate index, load entry, replay suffix rồi mới nhận request.
7. **Phục hồi:** rebuild khi index hỏng hoặc không khớp; không bỏ qua lỗi bằng cách đoán.
8. **Compaction:** chỉ loại bỏ log/segment sau khi snapshot và manifest mới đã được công bố và xác minh.
9. **Quan sát:** đo startup, replay suffix, snapshot size, checkpoint latency và rebuild rate.
10. **Kiểm thử crash:** dừng tiến trình tại từng điểm ghi và công bố để xác minh luôn có generation hợp lệ.

## Kết luận

Lưu chỉ mục trên đĩa giúp ứng dụng không phải replay toàn bộ lịch sử mỗi lần khởi động. Snapshot cần lưu cấu trúc tra cứu cùng store ID, log generation và checkpoint sequence/offset để xác định chính xác phần log còn phải replay. Hãy xem index là dữ liệu dẫn xuất, xác thực header, entry và checksum trước khi sử dụng, ghi snapshot vào tệp tạm rồi công bố an toàn, và giữ log cần thiết cho đến khi checkpoint mới được xác minh. Nếu index hỏng hoặc không khớp, rebuild từ nguồn dữ liệu chuẩn. Một persistent index tốt rút ngắn thời gian khởi động nhưng vẫn giữ được khả năng phục hồi và tính nhất quán của kho dữ liệu.
