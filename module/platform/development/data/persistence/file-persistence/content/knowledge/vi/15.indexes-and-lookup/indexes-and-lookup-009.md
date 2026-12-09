# Xây dựng lại chỉ mục từ tệp nguồn có kiểm chứng

Chỉ mục (index) thường là dữ liệu dẫn xuất: nó ánh xạ khóa nghiệp vụ sang record ID, segment, byte offset hoặc vị trí trong snapshot. Khi index bị thiếu, cũ, hỏng hoặc không còn khớp generation dữ liệu, ứng dụng có thể dựng lại nó bằng cách quét các tệp nguồn. Tuy nhiên, rebuild chỉ đáng tin cậy khi những tệp nguồn đó đã được xác minh và tạo thành một view nhất quán.

Nếu quét nhầm một journal đang ghi dở, ghép snapshot của generation này với segment của generation khác hoặc bỏ qua tombstone, index mới vẫn có thể có checksum hợp lệ nhưng trả kết quả sai. Quy trình đúng phải xác định source view trước, xác minh manifest và từng tệp, quét các record đã commit, áp dụng đầy đủ quy tắc nghiệp vụ, tạo index ở generation mới, kiểm tra độc lập rồi mới publish.

## 1. Xác định nguồn sự thật trước khi rebuild

Index chỉ được dựng từ nguồn dữ liệu có thẩm quyền. Tùy kiến trúc, nguồn sự thật có thể gồm:

- Snapshot đã được publish tại một checkpoint.
- Các journal segment tiếp nối snapshot và chứa những transaction đã commit.
- Manifest xác định tập file, generation, sequence và checksum thuộc cùng một view.
- Tombstone hoặc metadata cần thiết để xác định record đã bị xóa hay thay thế.

Không rebuild từ một thư mục tùy ý rồi chọn mọi file có phần mở rộng `.dat` hoặc `.log`. Thư mục có thể chứa file tạm, generation chưa commit, backup cũ, orphan sau crash hoặc file được giữ lại để điều tra.

### 1.1. Manifest xác định tập nguồn

Manifest nên mô tả source generation và các file thuộc view được công bố:

```json
{
  "sourceGeneration": "layout-0043",
  "checkpoint": 1200,
  "snapshot": {
    "file": "snapshot-0043.snap",
    "length": 8192,
    "sha256": "..."
  },
  "segments": [
    {
      "file": "journal-0043-a.log",
      "firstSequence": 1201,
      "lastSequence": 1250,
      "length": 65536,
      "sha256": "..."
    }
  ],
  "committedSequence": 1250
}
```

Ví dụ chỉ mang tính minh họa. Manifest thực tế cần có format version, quy tắc thứ tự segment, transaction boundary và cơ chế xác nhận manifest đã commit. Nếu index được tạo từ nhiều partition, manifest cần watermark cho từng partition thay vì giả định có một sequence toàn cục.

### 1.2. Không chọn nguồn bằng tên file hoặc thời gian sửa đổi

Tên generation lớn nhất, `lastModifiedTime` mới nhất hoặc file lớn nhất không chứng minh file đó đã commit. File mới có thể chỉ là output tạm của lần rebuild trước hoặc generation được tạo dở rồi process crash.

Hãy dùng manifest/commit record làm thẩm quyền. Chỉ các file được manifest hiện hành tham chiếu mới thuộc source view dùng để rebuild. Những file không được tham chiếu phải được phân loại riêng là backup, temp, orphan hoặc artifact cần điều tra.

## 2. Xác minh manifest và từng tệp nguồn

Trước khi scan, xác minh nguồn theo một thứ tự rõ ràng:

1. Đọc manifest theo cơ chế nhất quán: giữ shared lock phù hợp hoặc pin một manifest generation bất biến.
2. Kiểm tra magic, format version, checksum/commit marker của manifest.
3. Kiểm tra `sourceGeneration`, checkpoint và committed watermark.
4. Với từng file, kiểm tra tên nằm trong namespace cho phép và đường dẫn không thoát khỏi storage root.
5. Xác minh file tồn tại, là loại file mong đợi, có kích thước nằm trong giới hạn và thuộc generation được khai báo.
6. Tính checksum trên byte thực tế và so với manifest hoặc metadata đã commit.
7. Parse header của snapshot/segment, kiểm tra format version, sequence range và record framing.
8. Xác minh các segment nối tiếp đúng quy tắc, không thiếu hoặc chồng lấn sequence ngoài dự kiến.
9. Chỉ tạo `VerifiedSourceView` sau khi toàn bộ điều kiện bắt buộc đạt.

Checksum cần được tính trên byte thực tế đã đọc. Không chỉ so sánh metadata do chính file nguồn tự khai báo với metadata trong cùng file. Nếu manifest không được bảo vệ bằng commit protocol, checksum của file vẫn không chứng minh manifest đó là phiên bản đã công bố.

### 2.1. Kiểm tra path và file type

Tên file trong manifest là dữ liệu cần xác thực. Không resolve trực tiếp một đường dẫn tùy ý mà chưa kiểm tra containment:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(fileName).normalize();
if (!candidate.startsWith(root)) {
    throw new IOException("Source path escapes storage root");
}
```

Đây là kiểm tra lexical. Nếu thư mục có thể bị thay đổi bởi tiến trình không tin cậy, symbolic link có thể khiến đường dẫn thực trỏ ra ngoài root. Khi đó cần kiểm soát quyền thư mục, kiểm tra real path phù hợp hoặc dùng `SecureDirectoryStream` nếu provider hỗ trợ.

Không follow symbolic link một cách mặc định nếu naming policy yêu cầu source file phải là file thường. Dùng `LinkOption.NOFOLLOW_LINKS` khi kiểm tra loại file phù hợp với thiết kế. Mọi kiểm tra path cần được thực hiện trong vùng quyền truy cập được bảo vệ để giảm race giữa validate và open.

### 2.2. Kiểm tra kích thước và checksum

Trước khi cấp phát buffer hoặc collection:

- Đối chiếu file size với length trong manifest.
- Áp giới hạn tối đa cho snapshot, segment, record và payload.
- Kiểm tra phép cộng offset + length không overflow.
- Từ chối length âm hoặc vượt kích thước còn lại.
- Tính checksum theo streaming để không cần nạp toàn bộ file vào RAM.

Checksum phát hiện thay đổi byte ngoài dự kiến, nhưng không chứng minh dữ liệu có ý nghĩa nghiệp vụ hợp lệ. Sau checksum vẫn phải parse cấu trúc và kiểm tra invariant.

## 3. Pin một source view nhất quán trong lúc quét

Một lỗi thường gặp là xác minh file, rồi để writer thay đổi source trước khi rebuild hoàn tất. Khi đó index có thể chứa một phần record từ generation cũ và một phần từ generation mới.

Có hai mô hình phổ biến:

**Immutable generation:** snapshot và segment đã publish không bị sửa tại chỗ. Rebuilder đọc manifest một lần và pin các file generation đó cho đến khi build xong. Writer tạo generation mới độc lập.

**Lock-based view:** rebuilder lấy shared/exclusive lock trên stable lock file trong suốt thời gian xác định nguồn và quét; writer cần exclusive lock tương ứng trước khi thay đổi source. Cách này dễ hiểu nhưng có thể chặn writer lâu.

Nếu journal vẫn được append, manifest phải xác định một committed watermark `C`. Rebuilder có thể scan phần prefix đến `C` và bỏ qua byte sau watermark. Nhưng phải có framing/commit boundary rõ ràng để xác định offset cuối hợp lệ; không suy luận watermark từ `Files.size()`.

### 3.1. Immutable source không có nghĩa file được giữ mãi

Generation bất biến chỉ an toàn khi file không bị sửa trong lúc reader dùng. Cleanup vẫn phải chờ đến khi không còn reader/rebuilder tham chiếu generation cũ. Dùng reference count, lease, epoch hoặc retention window có kiểm chứng. Không xóa segment ngay khi manifest chuyển sang generation mới nếu một rebuild đang dùng manifest cũ.

### 3.2. Nhiều partition cần một snapshot nhất quán

Nếu index kết hợp nhiều partition, phải pin watermark/generation của tất cả partition theo cùng một snapshot point hoặc theo một consistency protocol được định nghĩa. Lấy partition A ở sequence 80 và partition B ở sequence 95 có thể tạo view không hợp lệ nếu giao dịch nghiệp vụ cập nhật cả hai.

Khi không có global transaction boundary, index phải ghi rõ vector watermark và chỉ phục vụ các truy vấn có thể chấp nhận consistency đó. Không tự ghép những watermark độc lập rồi gọi đó là snapshot toàn cục.

## 4. Xác định chính xác record nào được đưa vào index

Không phải mọi byte parse được trong journal đều được index. Rebuilder chỉ nên xử lý record thuộc source view đã commit và còn hiệu lực theo semantics nghiệp vụ.

Các quy tắc cần định nghĩa:

- Chỉ áp dụng transaction có commit marker/boundary hợp lệ.
- Bỏ qua hoặc xử lý đúng transaction đã abort theo format.
- Kiểm tra sequence tăng theo quy tắc của journal.
- Phát hiện duplicate transaction ID và payload conflict.
- Áp dụng update theo thứ tự commit.
- Áp dụng tombstone để loại record đã xóa.
- Xử lý rename key và thay đổi khóa theo schema.
- Giữ lại version/record ID cần thiết cho truy vấn lịch sử nếu nghiệp vụ yêu cầu.

Ví dụ, journal có các event:

```text
seq=10 CustomerCreated(id=7, name="An")
seq=11 CustomerRenamed(id=7, name="Bình")
seq=12 CustomerDeleted(id=7)
```

Nếu index là lookup khách hàng hiện hành, kết quả cuối cùng không được chứa `id=7`. Nếu index phục vụ truy vấn lịch sử, có thể cần giữ entry lịch sử nhưng đánh dấu trạng thái và khoảng hiệu lực. Rebuild phải biết index phục vụ loại truy vấn nào.

### 4.1. Update và tombstone

Nếu cùng một key xuất hiện nhiều lần, index hiện hành thường phải trỏ đến phiên bản hợp lệ mới nhất theo sequence. Tombstone là một thay đổi có ý nghĩa: nó xóa ánh xạ hiện hành hoặc đánh dấu key đã bị xóa.

Không chỉ thêm entry mới vào map rồi bỏ qua delete. Nếu bỏ tombstone, index sẽ trả lại record cũ đã bị xóa. Nếu record được khôi phục sau đó, reducer phải áp dụng đúng thứ tự delete/restore.

### 4.2. Transaction nhiều record

Nếu một transaction gồm nhiều event, chỉ đưa các event vào index sau khi transaction commit đầy đủ. Ví dụ `BEGIN`, `EVENT`, `EVENT`, `COMMIT`: EOF trước commit nghĩa là transaction chưa được công bố. Không index nửa transaction.

Nếu index cần ánh xạ transaction ID, chỉ tạo entry sau khi xác minh transaction ID và commit boundary. Nếu index phục vụ lookup record riêng lẻ, cần xác định record nào trong transaction là visible sau commit.

## 5. Chọn dữ liệu nào được index

Trước khi scan, cần định nghĩa index key và value:

| Thành phần | Câu hỏi thiết kế |
|---|---|
| Key | Trường nào được tra cứu? Có unique không? Có phân biệt hoa thường không? |
| Normalization | Unicode, whitespace, case folding và locale được chuẩn hóa ra sao? |
| Value | Lưu record ID, segment + byte offset, page ID hay primary key? |
| Version | Key schema có thay đổi theo thời gian không? |
| Duplicate | Nhiều record cùng key thì giữ record mới nhất, tất cả hay báo lỗi? |
| Delete | Tombstone loại entry hay giữ lịch sử? |
| Scope | Index theo tenant, partition, loại record hay toàn kho? |

Quy tắc chuẩn hóa key phải ổn định qua các lần rebuild. Nếu trước đây dùng `toLowerCase()` theo default locale, kết quả có thể phụ thuộc locale máy chạy. Với identifier không phân biệt hoa thường, hãy định nghĩa rõ thuật toán chuẩn hóa, ví dụ `Locale.ROOT`, Unicode normalization form và version của quy tắc.

Không thay đổi key normalization âm thầm. Khi quy tắc đổi, tăng `keySchemaVersion`, rebuild index generation mới và publish theo migration protocol.

## 6. Byte offset phải lấy từ byte stream

Nếu index lưu offset để mở lại record trong file, offset phải là vị trí byte. Không dùng số ký tự đã đọc hoặc độ dài chuỗi Java làm byte offset trong UTF-8; một ký tự có thể chiếm nhiều byte.

Ví dụ, record văn bản có ký tự tiếng Việt có thể chiếm nhiều byte UTF-8 hơn số UTF-16 code unit trong `String`. Nếu dùng character count làm offset, lookup sẽ đọc sai vị trí sau record có ký tự đa byte.

Các nguyên tắc:

- Ghi offset từ `FileChannel.position()` hoặc vị trí byte do parser binary quản lý.
- Dùng cùng quy tắc framing/encoding lúc build và lúc lookup.
- Offset phải gắn với source generation/segment ID cụ thể.
- Kiểm tra offset không âm, không overflow và nằm trong file size.
- Nếu compaction thay segment hoặc rewrite file, rebuild index vì offset cũ không còn đúng.

Với index chỉ lưu logical record ID, không cần lưu byte offset; lookup có thể đi qua một lớp mapping khác. Chọn representation theo mục đích và chi phí truy vấn.

## 7. Quét nguồn theo streaming và có giới hạn

Không nên dùng `Files.readAllBytes` hoặc nạp mọi record vào một `HashMap` nếu source có thể lớn hơn bộ nhớ khả dụng. Rebuilder nên đọc tuần tự, kiểm tra từng record và đưa entry vào builder có giới hạn.

Một scanner cần:

1. Mở file nguồn ở chế độ chỉ đọc.
2. Lấy byte offset bắt đầu record.
3. Đọc header cố định và xác minh magic/version/length.
4. Kiểm tra length nằm trong giới hạn trước khi cấp phát payload.
5. Đọc đủ payload/checksum, xử lý partial read.
6. Xác minh checksum và commit boundary.
7. Parse event và kiểm tra sequence/schema.
8. Đưa thay đổi vào index builder.
9. Chuyển sang offset byte tiếp theo đã xác minh.

Không dùng `Files.lines()` cho journal binary hoặc format có length framing. Với text format, phải dùng đúng charset và parser hỗ trợ escaping/multiline; nếu cần byte offset, parser phải theo dõi byte position riêng.

### 7.1. Ví dụ đọc header và payload bằng FileChannel

Đoạn mã sau là skeleton cho một format binary có header gồm `int magic`, `int payloadLength` và payload. Format thực tế cần thêm version, sequence, transaction boundary và checksum:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readFully(FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);
        if (count < 0) {
            throw new EOFException("Incomplete record");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        cursor += count;
    }
    buffer.flip();
}

static void scan(Path source, RecordConsumer consumer) throws IOException {
    final int MAGIC = 0x46505231;
    final int MAX_PAYLOAD = 16 * 1024 * 1024;

    try (FileChannel channel = FileChannel.open(
            source, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long offset = 0L;

        while (offset < fileSize) {
            long recordOffset = offset;
            ByteBuffer header = ByteBuffer.allocate(Integer.BYTES * 2)
                    .order(ByteOrder.BIG_ENDIAN);
            readFully(channel, header, offset);

            int magic = header.getInt();
            int payloadLength = header.getInt();
            if (magic != MAGIC) {
                throw new IOException("Invalid record magic at " + offset);
            }
            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
                throw new IOException("Invalid payload length at " + offset);
            }

            long payloadOffset = Math.addExact(offset, header.capacity());
            long recordEnd = Math.addExact(payloadOffset, payloadLength);
            if (recordEnd > fileSize) {
                throw new EOFException("Truncated payload at " + offset);
            }

            ByteBuffer payload = ByteBuffer.allocate(payloadLength);
            readFully(channel, payload, payloadOffset);
            consumer.accept(recordOffset, payload.asReadOnlyBuffer());
            offset = recordEnd;
        }
    }
}

@FunctionalInterface
interface RecordConsumer {
    void accept(long byteOffset, ByteBuffer payload) throws IOException;
}
```

Ví dụ chỉ minh họa cách giữ byte offset và đọc đủ byte; nó chưa phải parser production vì chưa có checksum, sequence, transaction marker, version, tail recovery hoặc giới hạn tổng số record. `readFully` cũng giả định nguồn là file ổn định; khi dùng trên source có thể thay đổi, cần pin generation/lock và watermark trước khi scan.

Nếu file kết thúc giữa header hoặc payload, không tự động coi đó là record hợp lệ. Với journal append-only, recovery có thể phân loại phần cuối chưa hoàn chỉnh và cắt về `validEnd` theo commit protocol. Với snapshot/segment bất biến đã được manifest xác minh, truncated record là corruption và phải dừng rebuild.

## 8. Tạo index trong bộ nhớ hay ngoài bộ nhớ?

Chiến lược build phụ thuộc kích thước source và index:

| Cách build | Khi phù hợp | Giới hạn |
|---|---|---|
| HashMap trong RAM | Dataset nhỏ, giới hạn dung lượng rõ. | Có thể hết heap khi source lớn. |
| Sort trong RAM rồi ghi tuần tự | Index cần thứ tự key và dữ liệu vừa bộ nhớ. | Phải có đủ RAM cho entries/sort buffer. |
| External sort | Dataset lớn hơn RAM. | Cần temp runs, merge nhiều lượt và cleanup. |
| Partition/shard build | Nguồn có partition độc lập. | Cần quy tắc merge và consistency giữa partition. |
| B-tree/page builder | Index cần lookup theo range và cập nhật page. | Cần validate page links, root và free list. |

### 8.1. HashMap trong RAM

Với index nhỏ, có thể dùng `Map<Key, IndexEntry>` để gom kết quả. Cần đặt giới hạn số entry và ước lượng memory; object overhead của Java thường lớn hơn kích thước byte payload.

Nếu duplicate key được giải quyết theo record mới nhất, reducer phải so sequence và thay entry theo quy tắc. Không dựa vào thứ tự file hoặc thứ tự iteration của `HashMap` để quyết định entry cuối cùng.

### 8.2. External sort

Với dữ liệu lớn, có thể tạo các sorted run tạm có giới hạn kích thước, rồi merge nhiều run thành index cuối. Mỗi run cần format, checksum, source generation và cleanup policy. Nếu process crash, run chưa publish là temp/orphan; không được coi chúng là index hiện hành.

Merge cần xử lý duplicate key, sequence, tombstone và transaction visibility theo cùng một reducer như build trong RAM. Nếu hai run có cùng key, quyết định giữ entry nào phải dựa trên sequence/semantics, không phải tên run.

### 8.3. Bounded memory và backpressure

Builder nên có giới hạn cho:

- Kích thước record và key.
- Số entry mỗi batch/run.
- Tổng buffer đang giữ.
- Số file temp đồng thời.
- Số file mở khi merge.
- Độ sâu queue giữa scanner và writer.

Nếu writer index chậm hơn scanner, cần backpressure hoặc pipeline tuần tự. Không tạo queue vô hạn làm heap tăng không kiểm soát.

## 9. Java: pipeline rebuild có source view rõ ràng

Một service rebuild nên nhận một đối tượng `VerifiedSourceView` đã được tạo sau khi xác minh manifest và các file. Không để hàm rebuild tự tìm mọi file trong thư mục.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

final class VerifiedSourceView {
    final String layoutGeneration;
    final long committedSequence;
    final List<Path> immutableSegments;
    final String manifestFingerprint;

    VerifiedSourceView(String layoutGeneration,
                       long committedSequence,
                       List<Path> immutableSegments,
                       String manifestFingerprint) {
        this.layoutGeneration = layoutGeneration;
        this.committedSequence = committedSequence;
        this.immutableSegments = List.copyOf(immutableSegments);
        this.manifestFingerprint = manifestFingerprint;
    }
}

IndexHandle rebuild(VerifiedSourceView source, Path indexDirectory)
        throws IOException {
    IndexBuilder builder = IndexBuilder.create(source);
    for (Path segment : source.immutableSegments) {
        scanVerifiedSegment(segment, source.committedSequence, builder);
    }
    return builder.finish(indexDirectory);
}
```

`VerifiedSourceView`, `IndexBuilder` và `scanVerifiedSegment` là abstraction của ứng dụng. Constructor chỉ nên được gọi bởi verifier đáng tin cậy; không cho caller tùy ý tạo view từ đường dẫn chưa xác minh. Ví dụ dùng `List.copyOf` cần Java 10 trở lên; với Java 8, dùng bản sao không thể sửa đổi phù hợp.

`scanVerifiedSegment` phải bỏ qua record sau committed watermark nếu file là appendable và xử lý transaction boundary trước khi gọi builder. Nếu source segment đã immutable và manifest xác minh length/checksum toàn file, có thể yêu cầu scan đúng toàn bộ segment.

## 10. Kiểm tra kết quả index độc lập

Không nên chỉ tin builder vừa ghi ra file. Sau khi hoàn tất, mở lại index bằng reader độc lập và xác minh:

- Header, format version, source generation và fingerprint.
- Source sequence/watermark được đưa vào index.
- Payload length và checksum.
- Entry count và cấu trúc page/bucket.
- Key ordering hoặc uniqueness nếu format yêu cầu.
- Offset/record ID tham chiếu đến record tồn tại trong source view.
- Key trong record tại offset khớp key của index entry.
- Tombstone và update được phản ánh đúng.
- Một tập truy vấn kiểm chứng trả kết quả giống full scan.

Với index quan trọng, nên có hai mức validation:

1. **Structural validation:** đọc toàn bộ cấu trúc và kiểm tra các liên kết, giới hạn, checksum.
2. **Semantic validation:** đối chiếu key/offset với nguồn hoặc chạy các invariant nghiệp vụ trên index đã build.

Sampling giúp giảm thời gian startup nhưng không chứng minh toàn bộ index đúng. Nếu correctness là yêu cầu bắt buộc, semantic validation đầy đủ nên được thực hiện trong build hoặc trong test/verification job trước publish.

### 10.1. So sánh với full scan

Một phương pháp kiểm chứng mạnh là tạo tập key từ source scan và so sánh với lookup qua index:

- Key tồn tại trong source phải được tìm thấy.
- Key bị xóa phải không còn xuất hiện trong current-state index.
- Duplicate key phải tuân theo quy tắc đã định.
- Lookup phải trỏ đúng record/version.
- Range query phải trả đúng thứ tự nếu index có thứ tự.

Với dataset lớn, có thể so sánh count, checksum của danh sách entry đã canonicalize và thực hiện sampling có chiến lược. Nhưng cần ghi rõ mức validation thực tế; không gọi sampling là kiểm chứng đầy đủ.

## 11. Publish index mới mà không làm lộ file dở dang

Không ghi trực tiếp lên index đang được reader sử dụng. Hãy tạo generation mới hoặc temp file:

```text
indexes/
  customer-index-gen-0042.idx
  customer-index-gen-0043.tmp
  manifest.current
```

Trình tự publish điển hình:

1. Tạo file tạm duy nhất trong cùng filesystem với index đích.
2. Ghi header và entries, hoàn tất checksum/length.
3. Gọi `FileChannel.force(true)` theo durability policy.
4. Đóng file và mở lại để structural/semantic validation.
5. Publish thành tên generation bất biến bằng `ATOMIC_MOVE` nếu provider hỗ trợ.
6. Tạo manifest mới tham chiếu source view và index generation mới.
7. Force manifest temp và publish manifest theo commit protocol.
8. Chỉ sau khi manifest mới được commit mới coi index là hiện hành.
9. Giữ generation cũ đến khi reader không còn dùng.

Nếu `ATOMIC_MOVE` không được hỗ trợ và atomicity là yêu cầu, fail closed hoặc dùng commit protocol khác đã được thiết kế. Không âm thầm copy đè index hiện hành. Nếu index file đã publish nhưng manifest chưa commit, file đó là orphan/uncommitted và reader phải bỏ qua.

### 11.1. Index publish và manifest publish là hai bước khác nhau

Một index generation có thể tồn tại trên đĩa nhưng chưa phải index hiện hành. Manifest là điểm công bố mối quan hệ giữa source generation và index generation. Reader chỉ mở index mà manifest đã commit tham chiếu.

Nếu crash sau khi publish index nhưng trước manifest commit, recovery giữ manifest cũ và có thể dọn index mới sau khi xác minh không có process nào sử dụng. Nếu crash sau manifest commit, reader mới dùng index mới; generation cũ vẫn được giữ theo retention/reference policy.

### 11.2. Không cleanup generation cũ quá sớm

Một reader có thể đã đọc manifest generation 42 trước khi manifest chuyển sang 43 và vẫn đang mở index 42. Nếu cleanup xóa file 42 ngay sau publish, reader có thể thất bại giữa lookup.

Dùng một cơ chế lifetime rõ ràng: open file handle, reference count theo process, lease, epoch grace period hoặc retention đủ dài theo giới hạn request. Trên nhiều process, biến đếm RAM trong một JVM không đủ để chứng minh không còn reader ở process khác.

## 12. Xử lý concurrency khi nhiều process rebuild

Hai process cùng phát hiện index thiếu có thể đồng thời scan và tạo hai generation khác nhau. Điều này không nhất thiết làm hỏng dữ liệu nếu generation file là immutable và tên duy nhất, nhưng chỉ một kết quả nên được publish cho cùng source view.

Các lựa chọn:

- Dùng exclusive rebuild lock theo index name/source generation để chỉ một builder chạy.
- Cho phép build song song nhưng dùng compare-and-publish: trước khi commit manifest, xác minh source generation vẫn là source đã build và manifest chưa được builder khác cập nhật.
- Nếu process khác đã publish index hợp lệ cho cùng source fingerprint, bỏ kết quả build trùng và dùng generation đã công bố.

Lock file dùng cho coordination phải ổn định, không xóa/recreate trong lúc process có thể giữ khóa. Trong cùng JVM, phối hợp thread bằng `ReentrantLock` trước khi xin `FileLock` để tránh `OverlappingFileLockException`.

Không giữ exclusive lock toàn bộ storage nếu chỉ rebuild một partition độc lập và kiến trúc cho phép lock theo partition. Nhưng nếu index là global hoặc phụ thuộc nhiều partition, lock scope phải bao phủ toàn bộ source view được dùng.

## 13. Phục hồi khi rebuild bị gián đoạn

Crash có thể xảy ra ở bất kỳ bước nào:

| Điểm crash | Trạng thái có thể còn lại | Hành động recovery |
|---|---|---|
| Đang scan source | Không có index mới hoặc có temp runs. | Giữ manifest cũ; xác minh rồi dọn temp/orphan. |
| Đang ghi index temp | File temp chưa hoàn chỉnh. | Không dùng; xóa/cách ly sau khi xác minh không có builder đang chạy. |
| Sau force index, trước publish | Temp đầy đủ nhưng chưa được manifest tham chiếu. | Có thể validate lại và tiếp tục hoặc rebuild; không tự coi là current. |
| Sau publish index, trước manifest commit | Generation index mới tồn tại nhưng chưa công bố. | Reader tiếp tục dùng manifest cũ. |
| Sau manifest commit | Index mới là current theo manifest. | Xác minh source/index pair và giữ generation cũ theo retention. |
| Trong cleanup generation cũ | Có thể còn file thừa. | Lặp cleanup idempotent sau khi kiểm tra reader lifetime. |

Recovery phải idempotent: chạy lại nhiều lần không được xóa index đang được tham chiếu hoặc công bố generation chưa validate. Không dùng tên file lớn nhất để quyết định trạng thái sau crash.

## 14. Chính sách khi nguồn không thể kiểm chứng

Nếu manifest sai checksum, snapshot hỏng, sequence range mâu thuẫn hoặc journal có corruption ở giữa, không được cố rebuild index từ những phần còn đọc được rồi trả kết quả như đầy đủ.

Chính sách nên phân biệt:

- **Index lỗi, source hợp lệ:** có thể rebuild index.
- **Source thiếu một segment bắt buộc:** restore backup hoặc repair source trước.
- **Source checksum sai:** dừng và xử lý corruption.
- **Journal tail chưa hoàn chỉnh:** xử lý theo commit/framing protocol dưới recovery lock; chỉ bỏ phần đuôi khi được xác định chắc chắn là chưa commit.
- **Schema source không hỗ trợ:** dùng migration/upcaster đã kiểm thử hoặc từ chối.
- **Manifest không xác định được committed view:** fail closed; không tự chọn file dựa trên tên hoặc timestamp.

Index là dữ liệu dẫn xuất nên thường có thể dựng lại, nhưng chỉ khi nguồn sự thật đầy đủ và đáng tin cậy. Rebuild không phải phương pháp chữa corruption của source.

## 15. Kiểm thử rebuild

Một bộ test nên bao phủ:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Source manifest và checksum hợp lệ | Rebuilder chấp nhận đúng source view. |
| Manifest tham chiếu file thiếu | Rebuild dừng; không scan file ngẫu nhiên thay thế. |
| Source path chứa `..` hoặc symlink không được phép | Từ chối đường dẫn ngoài root. |
| Source file checksum sai | Không publish index. |
| Record length vượt giới hạn | Parser từ chối trước khi cấp phát lớn. |
| EOF giữa snapshot record | Source corruption; không publish index. |
| EOF ở journal tail | Recovery áp dụng tail policy; record chưa commit không được index. |
| Duplicate key và update | Entry cuối tuân theo sequence/business rule. |
| Tombstone/delete | Current-state index không trả record đã xóa. |
| UTF-8 đa byte | Byte offset lookup đọc đúng record. |
| Compaction đổi segment/offset | Index mới tham chiếu đúng source generation. |
| Build vượt RAM dự kiến | Builder dùng spill/backpressure hoặc dừng có kiểm soát. |
| Crash trước manifest commit | Reader vẫn dùng index cũ. |
| Hai builder đồng thời | Chỉ index phù hợp source view được manifest commit. |
| Source đổi trong lúc build | Compare-and-publish từ chối index stale. |
| Cleanup khi reader cũ đang chạy | Không xóa generation còn được tham chiếu. |

Nên có test property-based: tạo một chuỗi event hợp lệ, dựng trạng thái tham chiếu bằng reducer, tạo snapshot/segments, rebuild index rồi so sánh mọi lookup với full scan. Thực hiện thêm insert, update, delete, tombstone, compaction và restore để kiểm tra generation/fingerprint.

Fault injection nên đặt tại các điểm sau: xác minh manifest, giữa scan, sau ghi temp, sau force, sau validation, sau publish index, trước/sau manifest commit và trong cleanup. Sau mỗi lần restart, kiểm tra reader chỉ sử dụng generation được manifest commit tham chiếu.

## 16. Theo dõi và vận hành rebuild

Diagnostic log/metric có thể ghi:

- Source generation, manifest fingerprint và watermark.
- Danh sách segment đã xác minh (dùng ID hoặc tên đã được phép log).
- Số record scan, record bị bỏ theo commit policy và tombstone đã áp dụng.
- Số entry tạo ra, duplicate key, số byte đọc và dung lượng temp.
- Thời gian checksum, scan, sort/merge, validation và publish.
- Index generation được tạo và manifest generation được commit.
- Lý do rebuild: missing, stale, wrong source, corrupt hoặc incompatible.
- Số orphan/temp còn lại và kết quả cleanup.

Không log toàn bộ payload hoặc khóa nhạy cảm. Nếu cần đối chiếu, dùng ID nội bộ hoặc fingerprint rút gọn. Metric cần phân biệt thời gian build với thời gian validation để phát hiện source scan chậm hoặc index builder bị nghẽn.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Scan mọi file trong thư mục | Có thể trộn backup, temp và generation chưa commit. | Lấy source list từ manifest đã xác minh. |
| Chỉ kiểm tra checksum index | Index mới vẫn có thể được build từ source sai. | Xác minh manifest và source trước build. |
| Scan source đang thay đổi | Index trộn nhiều generation/watermark. | Pin immutable view hoặc giữ lock phù hợp. |
| Dùng character count làm byte offset | Lookup sai với UTF-8 đa byte. | Lấy offset từ byte channel/parser. |
| Bỏ qua tombstone | Record đã xóa xuất hiện lại trong index. | Replay đầy đủ delete/update theo sequence. |
| Index transaction trước commit | Lookup thấy dữ liệu của giao dịch dở dang. | Chỉ index transaction đã commit. |
| Nạp toàn bộ source vào RAM | Có thể hết heap khi dữ liệu tăng. | Streaming, batching, external sort và backpressure. |
| Ghi đè index hiện hành | Reader có thể thấy index đang ghi dở. | Generation bất biến và manifest commit. |
| Publish index trước khi validate | File sai có thể trở thành current. | Reopen và validate độc lập trước commit manifest. |
| Xóa generation cũ ngay sau publish | Reader đang dùng generation cũ bị lỗi. | Reference/lease/retention coordination. |
| Rebuild index khi source corrupt | Tạo index hợp lệ về cấu trúc nhưng phản ánh dữ liệu sai. | Phục hồi source trước. |

## 18. Checklist rebuild index từ nguồn có kiểm chứng

- [ ] Manifest/commit metadata được xác minh và xác định một source view duy nhất.
- [ ] Chỉ scan snapshot/segment được manifest tham chiếu.
- [ ] Đường dẫn nằm dưới storage root và tuân thủ symlink policy.
- [ ] File size, format version, checksum và sequence range được xác minh.
- [ ] Source generation/fingerprint và committed watermark được pin.
- [ ] Journal tail và transaction boundary được xử lý theo commit protocol.
- [ ] Update, duplicate key, rename và tombstone được áp dụng đúng thứ tự.
- [ ] Key normalization và schema version được cố định.
- [ ] Byte offset được lấy từ byte stream và gắn với source generation.
- [ ] Scanner giới hạn record length, entry count, buffer và file handles.
- [ ] Builder có chiến lược bounded-memory hoặc external sort khi cần.
- [ ] Index temp/generation mới được force và validate độc lập.
- [ ] Manifest chỉ tham chiếu index mới sau khi publish/commit thành công.
- [ ] Compare-and-publish xác minh source chưa thay đổi trong lúc build.
- [ ] Reader giữ source/index view nhất quán trong lookup.
- [ ] Generation cũ chỉ được cleanup khi không còn reader/rebuilder tham chiếu.
- [ ] Recovery sau crash bỏ qua temp/orphan chưa commit.
- [ ] Có test corruption, tail, duplicate, tombstone, compaction, concurrency và fault injection.

## Kết luận

Xây dựng lại index phải bắt đầu từ một source view có thể kiểm chứng. Manifest xác định snapshot, segment, generation và watermark; từng file cần được xác minh path, length, format, checksum và sequence trước khi scan. Rebuilder chỉ áp dụng record đã commit, xử lý duplicate/update/tombstone theo quy tắc nghiệp vụ và lấy byte offset từ byte stream.

Với source lớn, dùng streaming, batch hoặc external sort để giới hạn bộ nhớ. Ghi index vào generation mới, force, mở lại kiểm tra cấu trúc và đối chiếu ngữ nghĩa, rồi mới cập nhật manifest bằng commit protocol. Giữ source view ổn định trong lúc build và giữ generation cũ cho đến khi reader hoàn tất. Nếu nguồn không thể kiểm chứng, phải dừng và phục hồi nguồn trước; một index được build từ dữ liệu sai chỉ làm lỗi tra cứu khó phát hiện hơn.
