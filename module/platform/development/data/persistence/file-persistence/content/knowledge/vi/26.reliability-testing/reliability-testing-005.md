# Mô phỏng đọc ghi một phần và lỗi tại từng ranh giới thao tác

Lưu trữ bền vững phải xử lý được những tình huống mà thao tác I/O không hoàn tất như dự kiến: một lần đọc chỉ trả về vài byte, một lần ghi mới ghi được một phần record, tệp bị cắt giữa payload, force ném IOException, atomic move thất bại hoặc process dừng sau khi dữ liệu đã ghi nhưng trước khi caller nhận ACK. Nếu chỉ kiểm thử trường hợp mọi thao tác đều thành công, các lỗi nguy hiểm nhất của file persistence sẽ không được phát hiện.

Kiểm thử độ tin cậy cần mô phỏng các kết quả I/O có thể xảy ra và chèn fault tại từng ranh giới của protocol. Sau mỗi fault, kiểm tra cả dữ liệu trên đĩa, journal/manifest, trạng thái trả về cho caller và hành vi recovery. Mục tiêu là chứng minh store luôn ở một trạng thái hợp lệ hoặc dừng an toàn với lỗi có thể điều tra.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, các bài test này áp dụng cho Path/Files, FileChannel, record framing, append-only log, atomic replace, force, khóa liên tiến trình, backup và crash recovery. Bài học hướng dẫn xây dựng fault injection có thể tái lập, kiểm tra partial read/write và xác minh invariant tại mọi điểm dừng.

## 1. Vì sao phải mô phỏng I/O không hoàn tất?

Một lời gọi I/O không đồng nghĩa toàn bộ yêu cầu đã được xử lý:

- Read có thể trả ít byte hơn số byte buffer còn chỗ.
- Write có thể chỉ tiêu thụ một phần buffer.
- Read có thể trả EOF giữa header hoặc payload.
- Write có thể ném IOException sau khi một phần byte đã được ghi.
- Force có thể thất bại dù một phần dữ liệu đã đến storage.
- Move có thể thất bại hoặc không được filesystem hỗ trợ atomic move.
- Process có thể chết sau commit nhưng trước ACK.

Các kết quả này làm lộ những giả định sai như “một lần write luôn ghi hết”, “IOException nghĩa là không có byte nào được ghi”, hoặc “force lỗi thì chắc chắn transaction chưa commit”.

## 2. Phân biệt lỗi trả về và crash

| Tình huống | Process còn chạy? | Có thể chạy cleanup? | Cần recovery? |
|---|---:|---:|---:|
| Read/write trả ngắn | Có | Có | Tùy protocol |
| IOException được bắt | Có | Có thể | Thường cần nếu trạng thái ghi không rõ |
| Force ném IOException | Có | Có thể | Có, outcome có thể chưa xác định |
| Runtime exception trước khi ghi | Có | Có thể | Tùy điểm xảy ra |
| Process bị kill | Không | Không bảo đảm | Có |
| JVM crash | Không | Không bảo đảm | Có |
| Máy mất điện | Không | Không | Có |

Một test ném IOException trong cùng process không mô phỏng đầy đủ process crash hoặc mất điện. Cần nhiều lớp kiểm thử để phân biệt lỗi logic, lỗi I/O và lỗi mất tiến trình.

## 3. Thiết kế record để có thể phát hiện ghi dở

Record trên đĩa nên có framing rõ ràng. Ví dụ:

~~~text
+----------------+----------------+----------------+----------------+
| length         | header         | payload        | checksum       |
+----------------+----------------+----------------+----------------+
  4 bytes          version, type    length bytes     fixed length
~~~

Header có thể chứa format version, record type, sequence và transaction ID. Length phải được kiểm tra trước khi cấp phát buffer. Checksum bao phủ header và payload theo quy tắc format. Với log có transaction, commit marker xác định transaction nào được phép replay.

Khi record bị cắt, recovery phải phân biệt EOF đúng ranh giới record với EOF giữa record. Một record đầy đủ checksum vẫn chưa chắc đã commit nếu protocol yêu cầu commit marker riêng.

## 4. Partial read là hành vi hợp lệ

Không giả định một lần FileChannel.read lấp đầy buffer. Lệnh đọc có thể trả ít byte hơn số byte yêu cầu. Cần lặp đến khi đủ dữ liệu hoặc phát hiện EOF:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;

static void readFully(
        ReadableByteChannel channel,
        ByteBuffer target) throws IOException {

    while (target.hasRemaining()) {
        int count = channel.read(target);
        if (count < 0) {
            throw new EOFException("Record bị cắt trước khi đọc đủ");
        }
        if (count == 0) {
            throw new IOException("Read không tiến triển");
        }
    }
}
~~~

Ví dụ nhận ReadableByteChannel nên có thể dùng trực tiếp với FileChannel hoặc channel wrapper trong test. Nó đọc theo channel position hiện tại; nếu nhiều thread cùng đọc một channel, cần đồng bộ hoặc dùng channel riêng. Nếu channel abstraction có thể trả 0 tạm thời theo contract, hãy thiết kế bounded retry hoặc readiness wait thay vì spin vô hạn. Với file channel thông thường, zero progress khi buffer còn dữ liệu cần được xem là điều kiện bất thường để test và xử lý rõ.

## 5. EOF đúng ranh giới khác EOF giữa record

Khi scan log tuần tự:

- EOF trước byte đầu tiên của record mới có thể là kết thúc file bình thường.
- EOF sau khi đã đọc một phần header là truncated header.
- EOF sau header nhưng trước khi đủ payload/checksum là truncated record.
- Record đủ byte nhưng checksum sai là corruption.
- Record đủ checksum nhưng thiếu commit marker vẫn chưa được replay nếu protocol cần marker.

Reader nên có API phân biệt “không còn record” với “record cuối bị cắt”. Không biến mọi EOFException thành clean end-of-file.

## 6. Kiểm tra length trước khi cấp phát

Length lấy từ file có thể bị hỏng hoặc bị cố ý sửa. Không cấp phát trực tiếp theo length chưa kiểm tra:

~~~java
import java.io.IOException;

static int checkedRecordLength(int length, int maxRecordBytes)
        throws IOException {
    if (length < 0 || length > maxRecordBytes) {
        throw new IOException("Record length nằm ngoài giới hạn");
    }
    return length;
}
~~~

Test nên thử length âm, bằng 0 nếu format không cho phép, đúng giới hạn, vượt giới hạn một byte và giá trị lớn nhất của int. Kiểm tra phép cộng offset + headerLength + payloadLength bằng phép toán có phát hiện overflow.

## 7. Partial write cũng là hành vi hợp lệ

FileChannel.write có thể tiêu thụ một phần buffer. Writer phải tiếp tục đến khi buffer hết:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long writeFully(
        FileChannel channel,
        ByteBuffer source,
        long startPosition) throws IOException {

    long position = startPosition;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count < 0) {
            throw new IOException("Write trả về giá trị âm");
        }
        if (count == 0) {
            throw new IOException("Write không tiến triển");
        }
        position += count;
    }
    return position;
}
~~~

Positional write giúp caller quản lý offset tường minh. Nếu một lần write ném IOException sau khi đã ghi một phần, offset cuối có thể không được trả về cho caller. Không đoán offset bằng cách dùng kích thước file rồi append tiếp ngay; đánh dấu writer cần recovery hoặc kiểm tra tail theo protocol trước khi ghi tiếp.

## 8. Mô phỏng short read và short write

Để test vòng lặp đọc/ghi, dùng channel wrapper chỉ cho phép tối đa N byte trong mỗi lần gọi. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;
import java.nio.channels.WritableByteChannel;

final class ShortWriteChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortWriteChannel(WritableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall <= 0) {
            throw new IllegalArgumentException("maxBytesPerCall phải dương");
        }
        this.delegate = delegate;
        this.maxBytesPerCall = maxBytesPerCall;
    }

    @Override
    public int write(ByteBuffer source) throws IOException {
        int originalLimit = source.limit();
        int allowed = Math.min(source.remaining(), maxBytesPerCall);
        source.limit(source.position() + allowed);
        try {
            return delegate.write(source);
        } finally {
            source.limit(originalLimit);
        }
    }

    @Override
    public boolean isOpen() {
        return delegate.isOpen();
    }

    @Override
    public void close() throws IOException {
        delegate.close();
    }
}
~~~

Wrapper này cố ý giới hạn số byte được gửi xuống delegate. Wrapper đọc tương ứng:

~~~java
final class ShortReadChannel implements ReadableByteChannel {
    private final ReadableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortReadChannel(ReadableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall <= 0) {
            throw new IllegalArgumentException("maxBytesPerCall phải dương");
        }
        this.delegate = delegate;
        this.maxBytesPerCall = maxBytesPerCall;
    }

    @Override
    public int read(ByteBuffer target) throws IOException {
        int originalLimit = target.limit();
        int allowed = Math.min(target.remaining(), maxBytesPerCall);
        target.limit(target.position() + allowed);
        try {
            return delegate.read(target);
        } finally {
            target.limit(originalLimit);
        }
    }

    @Override
    public boolean isOpen() {
        return delegate.isOpen();
    }

    @Override
    public void close() throws IOException {
        delegate.close();
    }
}
~~~

Trong test, đặt maxBytesPerCall lần lượt là 1, 2, 3, 7 và một giá trị lớn hơn buffer để kiểm tra code không phụ thuộc kích thước chunk.

## 9. Fault injection tại ranh giới thao tác

Một thao tác lưu trữ thường gồm nhiều bước:

~~~text
CREATE_TEMP
    |
WRITE_HEADER
    |
WRITE_PAYLOAD
    |
WRITE_CHECKSUM
    |
FORCE_TEMP
    |
ATOMIC_MOVE
    |
FORCE_DIRECTORY_OR_PUBLISH_METADATA
    |
ACK_CALLER
~~~

Đặt fault hook trước và sau từng bước. Fault trước thao tác kiểm tra hệ thống khi bước chưa bắt đầu. Fault sau thao tác kiểm tra recovery khi thay đổi có thể đã xảy ra nhưng bước tiếp theo chưa chạy.

Ví dụ:

~~~java
import java.io.IOException;

enum FaultPoint {
    BEFORE_CREATE,
    AFTER_CREATE,
    AFTER_HEADER,
    MID_PAYLOAD,
    AFTER_PAYLOAD,
    AFTER_CHECKSUM,
    BEFORE_FORCE,
    AFTER_FORCE,
    BEFORE_MOVE,
    AFTER_MOVE,
    BEFORE_MANIFEST,
    AFTER_MANIFEST,
    BEFORE_ACK
}

@FunctionalInterface
interface FaultHook {
    void hit(FaultPoint point) throws IOException;
}
~~~

Production dùng hook no-op. Test truyền hook có kế hoạch để ném IOException hoặc dừng child process tại điểm mong muốn. Không rải các cờ test toàn cục trong production code; inject dependency theo instance để test song song không ảnh hưởng lẫn nhau.

## 10. Lập ma trận fault point

| Điểm fault | Trạng thái có thể đã tồn tại | Kỳ vọng |
|---|---|---|
| Trước CREATE_TEMP | Chưa có artifact | Không có thay đổi |
| Sau CREATE_TEMP | Temp rỗng | Recovery nhận diện và cleanup nếu transaction chưa commit |
| Sau HEADER | Header có thể đủ, payload thiếu | Không replay record |
| Giữa PAYLOAD | Record bị cắt | Tail được phát hiện, không replay |
| Sau CHECKSUM | Frame có thể đầy đủ | Vẫn chưa commit nếu chưa có marker |
| Trước FORCE | Byte có thể ở page cache | Không ACK durable |
| FORCE ném lỗi | Một phần hoặc toàn bộ byte có thể đã tới storage | Outcome unknown; recovery kiểm tra |
| Sau FORCE | File đạt durability policy | Có thể tiếp tục publish |
| Trước MOVE | Temp đã durable, target cũ còn nguyên | Recovery quyết định retry move hoặc abort theo commit state |
| Sau MOVE | Target mới có thể đã xuất hiện | Reconcile manifest/journal |
| Sau MANIFEST | Store có thể đã publish | Retry không tạo duplicate |
| Trước ACK | Commit có thể đã bền vững | Caller retry phải dùng idempotency key |

Ma trận phải được viết theo protocol cụ thể của store. Không dùng một kết quả chung cho mọi kiến trúc vì commit point có thể là log marker, manifest replace hoặc transaction coordinator.

## 11. Phân biệt lỗi trước và sau commit point

Mỗi thao tác ghi cần định nghĩa một commit point duy nhất hoặc một quy tắc xác định commit. Ví dụ với atomic replace:

1. Ghi temp.
2. Force temp.
3. Validate.
4. Atomic move vào target.
5. Đồng bộ directory metadata theo platform policy.
6. ACK.

Nếu move là commit point logic, crash sau move nhưng trước ACK có thể để caller không biết kết quả dù target mới đã hiện diện. Retry phải nhận diện operation ID cũ và trả lại kết quả đã commit.

Nếu journal commit decision là authority, move có thể là bước roll-forward sau commit. Recovery phải tuân theo journal, không suy đoán chỉ từ target tồn tại.

## 12. Lỗi sau một phần byte đã ghi

Khi write lỗi sau một phần payload:

- Không ghi checksum/commit marker cho frame chưa hoàn tất.
- Không ACK thành công.
- Không tái sử dụng buffer đã bị tiêu thụ mà không reset position/limit đúng cách.
- Không append tiếp tại offset đoán mò.
- Ghi nhận operation ID và trạng thái writer cần recovery.
- Khi recovery, kiểm tra framing/length/checksum/commit marker.

Với append-only log, recovery thường dừng tại tail không hợp lệ và chỉ truncate nếu protocol xác nhận tail đó chưa commit, writer đã dừng và backup/repair policy cho phép.

## 13. Force thất bại không có nghĩa chắc chắn chưa ghi

Nếu force ném IOException, ứng dụng không thể kết luận mọi byte đều mất. Storage có thể đã ghi một phần hoặc toàn bộ trước khi lỗi được báo về.

Vì vậy:

1. Không ACK durable.
2. Đánh dấu outcome là UNKNOWN.
3. Không tự động ghi lại bằng transaction ID mới.
4. Đóng hoặc cô lập writer nếu tail không còn đáng tin.
5. Recovery kiểm tra transaction ID, sequence, checksum và commit marker.
6. Retry cùng idempotency key để tránh duplicate nếu commit đã xảy ra.

Test force failure cần mô phỏng cả hai khả năng: byte chưa bền vững và byte đã bền vững nhưng caller không nhận được xác nhận. Chỉ kiểm tra exception được ném là chưa đủ.

## 14. Kiểm thử từng điểm cắt của record

Với một record dài L byte, tạo test fixture cắt file tại từng offset:

~~~text
0, 1, 2, ... L-1, L
~~~

Kỳ vọng:

- Offset 0: clean empty log nếu chưa có record.
- Offset nằm giữa header: truncated header.
- Offset nằm giữa payload: truncated record.
- Offset nằm giữa checksum: incomplete checksum.
- Offset L: frame hoàn chỉnh; còn cần kiểm tra commit marker theo format.

Với record nhỏ, test tất cả offset. Với record lớn, test biên header, đầu/cuối payload, checksum và các offset ngẫu nhiên có seed cố định. Recovery phải cho cùng kết quả với cùng input.

## 15. Test corruption khác test truncation

Truncation bỏ mất phần đuôi. Corruption thay đổi byte nhưng giữ nguyên kích thước. Cần test riêng:

- Flip một bit trong header.
- Thay length bằng số lớn hơn giới hạn.
- Flip byte payload.
- Flip checksum.
- Đổi transaction ID.
- Đổi sequence.
- Xóa hoặc sửa commit marker.
- Ghép frame từ hai transaction khác nhau.
- Lặp lại một sequence đã xuất hiện.

Checksum phát hiện nhiều thay đổi byte nhưng không thay thế validation semantic. Một record có checksum đúng vẫn có thể sai transaction order hoặc vi phạm invariant nghiệp vụ.

## 16. Kiểm thử offset và overflow

Mọi phép tính offset/length cần được kiểm tra:

~~~java
import java.io.IOException;

static long checkedEndOffset(long offset, long length)
        throws IOException {
    if (offset < 0 || length < 0) {
        throw new IOException("Offset/length âm");
    }
    try {
        return Math.addExact(offset, length);
    } catch (ArithmeticException exception) {
        throw new IOException("Offset bị overflow", exception);
    }
}
~~~

Test giá trị âm, 0, Long.MAX_VALUE, phép cộng vừa đủ và phép cộng vượt giới hạn. Không dùng cast từ long sang int trước khi kiểm tra range.

## 17. Mô phỏng lỗi theo byte count

Fault injector có thể ném lỗi sau khi tổng cộng N byte đã đi qua wrapper:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

final class FailAfterBytesChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private long remaining;

    FailAfterBytesChannel(WritableByteChannel delegate, long allowedBytes) {
        if (allowedBytes < 0) {
            throw new IllegalArgumentException("allowedBytes âm");
        }
        this.delegate = delegate;
        this.remaining = allowedBytes;
    }

    @Override
    public int write(ByteBuffer source) throws IOException {
        if (remaining == 0) {
            throw new IOException("Injected write failure");
        }
        int originalLimit = source.limit();
        int allowed = (int) Math.min(source.remaining(), remaining);
        source.limit(source.position() + allowed);
        try {
            int written = delegate.write(source);
            remaining -= written;
            return written;
        } finally {
            source.limit(originalLimit);
        }
    }

    @Override
    public boolean isOpen() {
        return delegate.isOpen();
    }

    @Override
    public void close() throws IOException {
        delegate.close();
    }
}
~~~

Chạy test với allowedBytes bằng 0, 1, headerLength - 1, headerLength, headerLength + 1, giữa payload, ngay trước checksum và toàn bộ frame length. Wrapper cho phép tái lập partial write mà không cần làm đầy ổ đĩa thật.

## 18. Mô phỏng lỗi disk full

Disk full cần được kiểm tra ở nhiều vị trí: lúc tạo temp, giữa payload, khi ghi checksum, khi ghi manifest và khi ghi journal. Một wrapper có thể mô phỏng IOException, nhưng không mô phỏng đầy đủ mọi semantics của filesystem.

Kiểm thử tích hợp có thể dùng filesystem/volume có quota hoặc disk image giới hạn dung lượng trong môi trường cô lập. Không làm đầy ổ đĩa phát triển hoặc volume đang chứa dữ liệu người dùng.

Kỳ vọng:

- File temp dở không được publish.
- Commit evidence không bị xóa để dọn chỗ.
- Writer chuyển sang trạng thái lỗi có thể quan sát.
- Recovery không nhầm transaction UNKNOWN thành ABORTED.
- Khi có dung lượng trở lại, recovery có thể chạy lại an toàn.

## 19. Mô phỏng permission và missing file

Các fault khác cần kiểm tra:

- Access denied khi tạo hoặc mở file.
- Parent directory bị xóa hoặc rename.
- Source file biến mất giữa scan và open.
- Target đã tồn tại khi dùng CREATE_NEW.
- Symbolic link được đặt tại path staging.
- AtomicMoveNotSupportedException.
- File bị truncate từ process khác.
- Lock file không mở được hoặc lock contention.

Không chỉ assert exception class. Kiểm tra store state, cleanup, log và khả năng retry sau mỗi lỗi.

## 20. Test atomic replace

Atomic replace thường có các bước:

~~~text
write temp -> force temp -> validate -> atomic move -> publish metadata
~~~

Chèn fault trước/sau mỗi bước. Sau recovery, target phải là phiên bản cũ hợp lệ hoặc phiên bản mới hợp lệ theo protocol. Không chấp nhận target là file nửa chừng.

Nếu provider không hỗ trợ ATOMIC_MOVE, test phải xác nhận ứng dụng báo rõ lỗi hoặc dùng một protocol fallback được thiết kế riêng. Không silently fallback sang copy/delete nhưng vẫn tuyên bố atomic.

## 21. Test crash bằng process con

Để mô phỏng process chết, chạy writer trong một JVM con với thư mục dữ liệu tạm riêng. JVM con ghi đến fault point rồi dừng đột ngột. JVM cha khởi chạy recovery và xác minh kết quả.

Có thể dùng một test-only command trong child process:

~~~java
static void stopAtFaultPoint(String configuredPoint, String currentPoint) {
    if (configuredPoint.equals(currentPoint)) {
        Runtime.getRuntime().halt(91);
    }
}
~~~

Chỉ dùng trong test process cô lập. halt bỏ qua finally, shutdown hook và cleanup; đây là điều cần kiểm tra. Test harness phải đợi child exit code, giữ log riêng và không chạy trên thư mục dữ liệu thật.

Process kill mô phỏng mất process, không mô phỏng mất điện hoặc cache của thiết bị. Để kiểm tra power-loss durability cần VM/storage fault test hoặc môi trường có khả năng mô phỏng crash ở tầng filesystem/device.

## 22. Kiểm thử sau crash phải xác minh invariant

Không chỉ kiểm tra process recovery trả exit code 0. Xác minh:

- Tất cả transaction đã ACK đều tồn tại sau recovery.
- Không có transaction chưa commit bị replay.
- Không có record duplicate theo idempotency key.
- Sequence không bị gap ngoài quy tắc cho phép.
- Index chỉ trỏ đến record/offset hợp lệ.
- Manifest trỏ đến generation đã publish.
- Checksum và framing của record hợp lệ.
- Temp artifact được cleanup hoặc quarantine theo state.
- Lock được release khi process kết thúc.
- Retry cùng request ID trả kết quả nhất quán.

Nếu store không thể khôi phục tự động, phải dừng với trạng thái rõ và giữ nguyên artifact để điều tra.

## 23. Xây dựng test harness có thể tái lập

Một harness tốt cần:

1. Tạo thư mục test riêng cho mỗi case.
2. Seed store với dữ liệu và transaction ID xác định.
3. Chọn fault point và byte limit từ test input.
4. Chạy thao tác qua channel wrapper hoặc fault hook.
5. Ghi nhận exception, bytes đã đọc/ghi và điểm dừng.
6. Đóng hoặc kill process theo kịch bản.
7. Chạy recovery trên cùng fixture.
8. Kiểm tra invariant bằng oracle độc lập.
9. Lưu fixture/log khi test fail.
10. Xóa thư mục test sau khi thu thập kết quả.

Dùng seed cố định cho random test để có thể tái lập. Khi test fail với seed mới, ghi seed vào output và chạy lại đúng seed trước khi sửa.

## 24. Property-based testing

Thay vì chỉ viết vài record cố định, sinh chuỗi thao tác:

~~~text
append(A)
append(B)
replace(snapshot)
append(C)
force()
backup()
crash()
recover()
readAll()
~~~

Generator tạo nhiều thứ tự thao tác, payload size, fault point và chunk size. Sau mỗi lần recovery, so sánh store với reference model chỉ áp dụng các transaction đã commit.

Property quan trọng:

- Recovery chạy hai lần cho kết quả tương đương chạy một lần.
- Mọi ACK durable vẫn tồn tại.
- Transaction chưa commit không xuất hiện.
- Record order tuân theo sequence.
- Checksum sai luôn được phát hiện.
- Retry idempotency không tạo duplicate.

Giới hạn kích thước và số thao tác để test chạy ổn định; lưu seed và operation trace khi thất bại.

## 25. Model-based testing cho state machine

Transaction có thể được mô hình hóa bằng state machine:

~~~text
NEW -> WRITING -> PREPARED -> COMMIT_DECIDED -> PUBLISHED
             \-> ABORTED
~~~

Test sinh transition hợp lệ và cố tình gửi transition không hợp lệ. Ví dụ:

- Không cho PUBLISHED trước COMMIT_DECIDED nếu protocol yêu cầu.
- Không cho CLEANED khi backup/reader còn pin.
- Không cho ACK durable trước force thành công.
- Không cho writer append khi recovery đang giữ exclusive lock.
- Không cho ABORTED chuyển ngược thành COMMIT_DECIDED.

Sau mỗi fault, recovery phải đưa state về một trạng thái hợp lệ hoặc báo UNKNOWN/NEEDS_REPAIR.

## 26. Kiểm thử concurrency và inter-process lock

Dùng nhiều thread và nhiều JVM process cùng truy cập store:

- Hai writer cố append cùng lúc.
- Recovery chạy khi writer đang giữ lock.
- Backup pin generation trong lúc compaction muốn retire.
- Hai recovery process khởi động đồng thời.
- Writer crash khi đang giữ lock.
- Process mới tiếp quản sau khi lock được release.

Assert không có record xen kẽ, offset trùng, manifest lùi generation hoặc cleanup nhầm artifact đang dùng. FileLock là advisory và semantics có thể phụ thuộc filesystem; chạy test trên filesystem mục tiêu, không chỉ trên RAM filesystem.

## 27. Kiểm thử force và durability

Force test cần tách ba trường hợp:

1. Force trả thành công: caller có thể ACK theo durability contract.
2. Force ném lỗi trước khi dữ liệu được bền vững: caller không ACK và recovery không replay transaction thiếu commit evidence.
3. Force ném lỗi nhưng dữ liệu/marker đã tồn tại: caller vẫn chưa nhận ACK; retry cùng ID phải nhận ra commit đã xảy ra.

Có thể dùng interface durability injectable để mô phỏng return/throw, nhưng chỉ test trên storage/VM mới đánh giá được hành vi mất điện thật. Ghi rõ filesystem, mount options, thiết bị và provider trong báo cáo test.

## 28. Kiểm thử backup và restore

Fault injection cũng áp dụng cho backup:

- Crash sau pin generation.
- Read lỗi giữa file copy.
- Disk full trong backup staging.
- Checksum không khớp.
- Manifest thiếu file.
- Crash trước COMPLETE marker.
- Remote upload lỗi trước commit.
- Restore thiếu WAL segment.
- Encryption key không khả dụng.

Backup chưa verify không được công bố là complete. Restore phải chạy trong thư mục cô lập và xác minh record, index, sequence, schema cùng invariant nghiệp vụ.

## 29. Phân biệt test deterministic và chaos test

| Loại test | Mục đích | Đặc điểm |
|---|---|---|
| Unit fault injection | Kiểm tra một nhánh lỗi cụ thể | Nhanh, deterministic |
| Integration fault test | Kiểm tra provider/filesystem thật | Có thể chậm, phụ thuộc môi trường |
| Process crash test | Kiểm tra recovery sau process death | Dùng JVM con và fixture riêng |
| Power-loss/storage test | Kiểm tra durability ở tầng storage | Cần VM hoặc hạ tầng chuyên dụng |
| Chaos test | Tìm tương tác lỗi bất ngờ trong hệ thống đang chạy | Không thay thế test deterministic |

Chaos testing không nên là cách duy nhất kiểm tra protocol. Mỗi bug đã tìm được cần trở thành test deterministic có thể chạy lại.

## 30. Báo cáo test và observability

Mỗi test run nên ghi:

- Test ID và random seed.
- Filesystem/provider và cấu hình môi trường.
- Store format version.
- Fault point và byte count.
- Operation/transaction ID.
- Bytes đã đọc/ghi trước lỗi.
- Exception class và nguyên nhân.
- Recovery action.
- Số transaction ACK, commit, abort và unknown.
- Checksum/invariant result.
- Thời gian recovery.

Metrics production nên theo dõi partial read/write, IOException, force failure, atomic move failure, recovery tail truncation, quarantine count, lock contention và backup verification failure. Log không ghi payload nhạy cảm.

## 31. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Giả định một read/write xử lý hết buffer | Record bị cắt hoặc thiếu byte | Loop đến hết buffer hoặc EOF |
| Xem mọi EOF là kết thúc bình thường | Nuốt truncated record | Phân biệt EOF trước record và EOF giữa record |
| Cấp phát theo length không kiểm tra | OOM hoặc overflow | Giới hạn length và checked arithmetic |
| IOException được coi là không có byte nào ghi | Append trùng hoặc tail sai | Outcome unknown và recovery |
| Chỉ test exception, không test trạng thái trên đĩa | Bỏ sót corruption | Restart/recovery và assert invariant |
| Chỉ test process kill rồi kết luận power-loss safe | Đánh giá durability quá mức | Storage/VM fault test |
| Fault injection dùng global mutable state | Test song song nhiễm nhau | Inject hook theo instance |
| Recovery chỉ chạy một lần trong test | Không phát hiện thiếu idempotency | Chạy recovery lặp lại |
| Test chỉ dùng RAM filesystem | Không phản ánh lock/force thực tế | Test trên filesystem mục tiêu |
| ACK trước commit point | Caller tin dữ liệu đã bền vững | ACK sau durability boundary |

## 32. Checklist triển khai

- [ ] Reader xử lý short read và EOF giữa record.
- [ ] Writer xử lý partial write bằng loop.
- [ ] Length, offset và phép cộng được kiểm tra overflow.
- [ ] Record có framing, checksum và commit marker phù hợp.
- [ ] Có fault hook trước/sau từng operation boundary.
- [ ] Có channel wrapper mô phỏng short read/write và failure sau N byte.
- [ ] Test mọi offset cắt record quan trọng.
- [ ] Test corruption riêng với truncation.
- [ ] Test force failure với outcome unknown.
- [ ] Test atomic move, permission, missing file và disk full.
- [ ] Test process crash bằng JVM con và thư mục cô lập.
- [ ] Phân biệt process crash với power-loss test.
- [ ] Recovery được chạy lặp lại và phải idempotent.
- [ ] Assert ACK, sequence, checksum, manifest, index và transaction invariants.
- [ ] Lưu seed, fault point và operation trace khi test fail.
- [ ] Chạy integration test trên filesystem/provider mục tiêu.

## 33. Tự kiểm tra

1. Vì sao FileChannel.read có thể trả ít byte hơn buffer còn chỗ?
2. Reader phân biệt EOF sạch và EOF giữa record như thế nào?
3. Vì sao writer cần lặp khi ByteBuffer còn dữ liệu?
4. Nếu write ném IOException sau khi ghi một phần, offset tiếp theo có thể xác định ra sao?
5. Vì sao force failure tạo outcome chưa xác định?
6. Fault trước và sau atomic move kiểm tra hai trạng thái khác nhau nào?
7. Vì sao test process kill không chứng minh power-loss durability?
8. Test cắt record tại mọi offset phát hiện lỗi gì?
9. Recovery idempotent được kiểm tra bằng cách nào?
10. Vì sao cần test trên filesystem mục tiêu thay vì chỉ dùng RAM filesystem?

Kiểm thử độ tin cậy phải mô phỏng cả kết quả I/O ngắn, lỗi sau một phần byte và crash tại từng ranh giới thao tác. Reader/writer cần xử lý short read/write, EOF và overflow rõ ràng; fault injection phải tái lập được bằng seed và byte count. Sau mỗi lỗi, khởi động recovery và xác minh invariant của record, sequence, manifest, index, commit và ACK. Chỉ khi các test deterministic, integration và restore đều đạt mới có bằng chứng đáng tin về hành vi lưu trữ khi lỗi xảy ra.
