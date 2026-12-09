# Thiết kế điểm chèn lỗi phục vụ kiểm thử giao thức ghi

Một giao thức ghi file chỉ đáng tin khi hệ thống vẫn giữ được các bất biến dữ liệu lúc thao tác bị ngắt giữa chừng. Happy-path test có thể chứng minh ứng dụng ghi được file khi mọi syscall thành công; nó không cho biết điều gì xảy ra nếu tiến trình dừng sau khi ghi một nửa record, force() trả lỗi, atomic rename đã hoàn tất nhưng caller chưa nhận kết quả, hoặc worker mất lock ngay trước khi publish manifest.

Fault injection (chèn lỗi có chủ đích) giúp kiểm tra những ranh giới này một cách lặp lại. Thay vì chờ disk đầy hoặc rút máy chủ lưu trữ ngoài môi trường kiểm soát, ta đặt các điểm chèn lỗi có tên tại những bước quan trọng của write protocol. Test có thể yêu cầu một lỗi xuất hiện đúng một lần, ở lần gọi thứ N, sau khi một số byte đã được ghi, hoặc sau khi thao tác đã có hiệu lực nhưng trước khi caller quan sát được kết quả.

Trong module lưu trữ bền vững bằng file Java, các điểm chèn lỗi phải phản ánh đúng giao thức đang dùng: Path và Files để quản lý đường dẫn, FileChannel để ghi/force, record framing và checksum để phát hiện dữ liệu dở dang, atomic replace để publish file, journal/checkpoint để recovery, và lock để bảo vệ writer. Bài viết này xây dựng cách thiết kế failpoint, test seam, kịch bản crash và tiêu chí xác minh sau restart.

## 1. Mục tiêu của fault injection

Fault injection không chỉ nhằm làm cho test thất bại. Mục tiêu là chứng minh rằng mỗi lỗi ở một ranh giới cụ thể dẫn đến một trạng thái được giao thức cho phép.

Ví dụ với thao tác thay thế một file cấu hình:

1. Phiên bản cũ đang là dữ liệu hợp lệ được công bố.
2. Ứng dụng tạo file tạm cùng filesystem.
3. Ghi nội dung mới và kiểm tra checksum.
4. Force file tạm theo durability contract.
5. Đổi tên file tạm thành file current.
6. Force metadata thư mục nếu nền tảng và protocol yêu cầu.
7. Trả ACK cho caller.

Nếu tiến trình dừng ở bước 2 hoặc 3, file current cũ vẫn phải dùng được. Nếu dừng sau khi rename, file current có thể là phiên bản mới; recovery phải xác định được trạng thái mà không chấp nhận file nửa vời. Nếu rename đã thành công nhưng API báo lỗi, caller cần biết kết quả có thể chưa xác định và tra cứu operation ID thay vì ghi lại bằng một ID mới.

Một bộ test tốt cần trả lời:

- Lỗi được đưa vào trước hay sau side effect?
- Bao nhiêu byte đã được ghi trước khi lỗi xảy ra?
- Caller nhận exception, timeout hay kết quả unknown?
- File current, journal và manifest ở trạng thái nào?
- Recovery chọn phiên bản nào sau khi mở storage lại?
- Transaction đã ACK có còn tồn tại sau restart không?
- Transaction chưa commit có bị replay hoặc công bố nhầm không?
- Retry cùng operation ID có tạo duplicate không?

## 2. Xác định bất biến trước khi đặt failpoint

Không nên tạo một danh sách failpoint trước rồi mới nghĩ xem test cần chứng minh điều gì. Hãy viết rõ write contract và bất biến của storage engine.

### 2.1. Bất biến cho safe replace

Với giao thức ghi file bằng temp file và atomic replace, các bất biến thường gồm:

1. File current luôn là một phiên bản hoàn chỉnh có thể parse và xác minh checksum.
2. Khi thao tác chưa publish, reader vẫn thấy phiên bản cũ.
3. Sau khi publish thành công, reader thấy phiên bản mới theo visibility contract.
4. Không có trạng thái mà file current bị truncate rồi mới ghi nội dung mới.
5. ACK có nghĩa đúng như durability contract: accepted, written hoặc durable committed phải được phân biệt.
6. File tạm chưa publish không được coi là current sau recovery.
7. Cleanup không xóa phiên bản đang được manifest hoặc reader tham chiếu.

### 2.2. Bất biến cho append-only journal

Với journal dạng frame:

- Mỗi frame có length/version/sequence hoặc transaction ID và checksum theo format.
- Recovery chỉ chấp nhận record hoàn chỉnh theo commit rule.
- Tail bị cắt hoặc checksum sai không được diễn giải thành record hợp lệ.
- Sequence đã commit không bị tái sử dụng cho một nội dung khác.
- ACK durable chỉ được trả sau điểm force/commit mà protocol quy định.
- Retry cùng transaction ID không áp dụng transaction hai lần.
- Writer mới phải recovery và lấy quyền sở hữu storage trước khi nhận ghi.

Nếu format có commit marker riêng, phải xác định rõ record data và commit marker được force theo thứ tự nào. Nếu frame tự chứa trạng thái commit và cả frame được force cùng lúc, test phải phản ánh chính xác mô hình đó.

### 2.3. Bất biến cho manifest và nhiều file

Khi một transaction publish nhiều file:

- Manifest chỉ tham chiếu đến file đã ghi và xác minh.
- Các file mới chưa được publish có thể được xem là orphan và cleanup sau recovery.
- Manifest cũ vẫn hợp lệ nếu publish manifest mới chưa hoàn tất.
- Không xóa input files trước khi manifest mới được commit và không còn reader/backup pin chúng.
- Checkpoint không được tiến vượt watermark dữ liệu đã durable.

### 2.4. ACK là một ranh giới quan trọng

Test cần phân biệt ít nhất ba kết quả:

| Kết quả | Ý nghĩa |
|---|---|
| NOT_ACCEPTED | Request chưa vào storage queue/protocol; caller có thể gửi lại như request mới. |
| OUTCOME_UNKNOWN | Request đã được nhận hoặc side effect có thể đã xảy ra, nhưng caller chưa xác nhận được commit. |
| COMMITTED | Storage đã đạt điểm commit/durability được API cam kết. |

Không biến mọi IOException thành NOT_ACCEPTED. Một exception sau atomic move hoặc sau force có thể xảy ra khi side effect đã hoàn tất. Với tình huống đó, operation ID ổn định và trạng thái tra cứu là cần thiết.

## 3. Fault injection khác gì mock filesystem?

Mock có ích để kiểm tra nhánh logic, nhưng mock toàn bộ filesystem dễ bỏ qua hành vi của provider thật: short write, file locking, rename, cache, quota và force.

| Cách kiểm thử | Điểm mạnh | Giới hạn |
|---|---|---|
| Unit test thuần | Nhanh, xác minh parser, state transition và error mapping. | Không mô phỏng semantics filesystem thật. |
| Mock FileOps | Điều khiển được lỗi ở từng lời gọi. | Có thể xa hành vi của provider thực tế. |
| Fault injector tại boundary | Giữ phần lớn code thật, chèn lỗi đúng điểm. | Cần thiết kế seam rõ và tránh tác động production. |
| Filesystem test environment | Kiểm tra quota, permission, mount và locking thật. | Chậm hơn, phụ thuộc OS/runner. |
| Process crash test | Kiểm tra restart/recovery sau khi JVM dừng đột ngột. | Không tương đương mất điện hoặc mất cache thiết bị. |
| Power-loss/block-device test | Kiểm tra durability ở tầng thấp. | Cần VM/hardware/testbed chuyên biệt. |

Nên kết hợp các tầng. Fault injector kiểm soát vị trí lỗi; filesystem thật xác minh provider; subprocess crash test xác minh recovery qua ranh giới process.

## 4. Đặt seam tại ranh giới của protocol

Không rải các câu if (testMode) khắp storage engine. Tạo một seam nhỏ để protocol gọi tại các điểm quan trọng. Khi chạy bình thường, seam là no-op.

### 4.1. Dùng enum có tên thay vì số thứ tự

Tên failpoint cần thể hiện operation và thời điểm:

~~~java
enum FaultPoint {
    BEFORE_TEMP_CREATE,
    AFTER_TEMP_CREATE,
    BEFORE_DATA_WRITE,
    AFTER_DATA_WRITE,
    BEFORE_FILE_FORCE,
    AFTER_FILE_FORCE,
    BEFORE_ATOMIC_MOVE,
    AFTER_ATOMIC_MOVE,
    BEFORE_DIRECTORY_FORCE,
    AFTER_DIRECTORY_FORCE,
    BEFORE_JOURNAL_APPEND,
    AFTER_JOURNAL_APPEND,
    BEFORE_JOURNAL_FORCE,
    AFTER_JOURNAL_FORCE,
    BEFORE_COMMIT_MARKER,
    AFTER_COMMIT_MARKER,
    BEFORE_MANIFEST_PUBLISH,
    AFTER_MANIFEST_PUBLISH,
    BEFORE_CHECKPOINT_PUBLISH,
    AFTER_CHECKPOINT_PUBLISH,
    BEFORE_ACK,
    AFTER_ACK,
    BEFORE_LOCK_ACQUIRE,
    AFTER_LOCK_ACQUIRE,
    BEFORE_LOCK_RELEASE,
    AFTER_LOCK_RELEASE
}
~~~

Không cần giữ mọi điểm trong enum nếu protocol không có bước tương ứng. Ví dụ safe replace đơn giản không có journal commit marker; test chỉ nên dùng failpoint có ý nghĩa với đường đi thực tế.

### 4.2. Context giúp test chọn đúng lần gọi

Chỉ truyền enum đôi khi chưa đủ. Một storage engine có thể ghi nhiều file trong một transaction hoặc gọi force() nhiều lần. Context có thể mang:

- Operation ID hoặc transaction ID.
- Logical file role như TEMP_DATA, JOURNAL, MANIFEST.
- Sequence number.
- Stage/batch ID.
- Số byte đã ghi trong operation hiện tại.
- Số lần failpoint đã được chạm trong test.

Không truyền payload hoặc secret trong context. Tránh dùng transaction ID, path hoặc tên file làm metric label; chúng phù hợp với test log có kiểm soát.

### 4.3. Interface no-op trong production

Một seam tối giản:

~~~java
import java.io.IOException;

record FaultContext(
        String operationId,
        String fileRole,
        long sequence,
        long bytesCompleted) {}

@FunctionalInterface
interface FaultInjector {
    void hit(FaultPoint point, FaultContext context) throws IOException;

    static FaultInjector none() {
        return (point, context) -> { };
    }
}
~~~

Storage engine nhận FaultInjector qua constructor:

~~~java
final class FileRepository {
    private final FaultInjector faults;

    FileRepository(FaultInjector faults) {
        this.faults = faults;
    }
}
~~~

Trong production wiring, truyền FaultInjector.none(). Trong test, truyền implementation theo kịch bản. Không dùng mutable global singleton vì test song song có thể làm nhiễm fault plan của nhau.

### 4.4. Không để test hook trở thành lỗ hổng vận hành

Fault injection phải bị khóa ở môi trường test:

- Chỉ bật qua constructor/package-private test wiring hoặc profile test riêng.
- Production configuration không nhận tùy ý tên failpoint từ request hoặc environment public.
- Không expose endpoint HTTP để người dùng bên ngoài gọi halt, throw hoặc fill disk.
- Không cho phép HALT_PROCESS trong test chạy cùng process của test runner.
- Log rõ test ID và fault plan, không log payload.
- Khi khởi động production, xác nhận fault injector là no-op nếu kiến trúc yêu cầu.

Fault injector là công cụ kiểm thử, không phải API điều khiển storage runtime.

## 5. Chọn ngữ nghĩa lỗi: trước side effect hay sau side effect?

Một điểm chèn lỗi nên nói rõ side effect đã xảy ra hay chưa. Hai trường hợp này kiểm tra hai nhánh khác nhau.

| Vị trí | Side effect | Ý nghĩa test |
|---|---|---|
| BEFORE_TEMP_CREATE | Chưa tạo temp file. | Không có artifact mới. |
| AFTER_TEMP_CREATE | Temp file đã tồn tại. | Cleanup/recovery phải nhận ra temp orphan. |
| BEFORE_DATA_WRITE | Chưa ghi chunk hiện tại. | Có thể biết chunk chưa bắt đầu. |
| AFTER_DATA_WRITE | Chunk đã được ghi vào channel/page cache. | Có thể có partial data chưa force. |
| BEFORE_FILE_FORCE | Chưa gọi force. | Data chưa được xác nhận durable. |
| AFTER_FILE_FORCE | Force đã trả về thành công. | Caller/process có thể chưa công bố kết quả. |
| BEFORE_ATOMIC_MOVE | Current chưa được thay thế. | Phiên bản cũ phải còn nguyên. |
| AFTER_ATOMIC_MOVE | Rename đã xảy ra. | Caller có thể thấy exception dù current đã là bản mới. |
| BEFORE_MANIFEST_PUBLISH | Manifest mới chưa được công bố. | File data mới có thể là orphan. |
| AFTER_MANIFEST_PUBLISH | Manifest mới đã được thay thế. | Recovery phải đọc manifest mới hoặc trạng thái commit tương ứng. |
| BEFORE_ACK | Commit đã hoàn tất theo protocol nhưng ACK chưa gửi. | Kiểm tra retry/lookup theo operation ID. |
| AFTER_ACK | Caller có thể đã nhận ACK. | Process crash không được làm mất dữ liệu đã ACK. |

Nên đặt cả BEFORE_* và AFTER_* cho operation có side effect quan trọng. Một lỗi chỉ được chèn trước lời gọi sẽ không phát hiện bug khi operation hoàn tất nhưng kết quả trả về bị mất.

## 6. Điểm chèn lỗi cho safe replace

Một safe replace điển hình có các giai đoạn sau:

~~~text
OLD_CURRENT
    |
    v
CREATE_TEMP
    |
    v
WRITE_TEMP
    |
    v
VERIFY_TEMP
    |
    v
FORCE_TEMP
    |
    v
ATOMIC_MOVE_TO_CURRENT
    |
    v
FORCE_PARENT_DIRECTORY (when supported/required)
    |
    v
ACK
~~~

### 6.1. Bảng failpoint cho safe replace

| Failpoint | Lỗi cần mô phỏng | Assertion sau restart |
|---|---|---|
| BEFORE_TEMP_CREATE | Không tạo được temp file. | Current cũ vẫn hợp lệ. |
| AFTER_TEMP_CREATE | Crash sau khi tạo temp. | Current cũ hợp lệ; temp có thể được recovery phân loại là orphan. |
| AFTER_DATA_WRITE tại byte N | Ghi dở file tạm. | Current cũ không đổi; temp dở không được công bố. |
| BEFORE_FILE_FORCE | Force không được gọi. | Không ACK durable; current cũ hợp lệ. |
| AFTER_FILE_FORCE | Force đã thành công, process dừng trước publish. | Current cũ vẫn được chấp nhận; temp có thể được verify và cleanup hoặc resume theo policy. |
| BEFORE_ATOMIC_MOVE | Rename không xảy ra. | Current cũ vẫn tồn tại. |
| AFTER_ATOMIC_MOVE | Rename đã xảy ra nhưng caller thấy lỗi/crash. | Current phải là bản cũ hoặc bản mới hoàn chỉnh theo contract; không có file nửa chừng. |
| BEFORE_DIRECTORY_FORCE | Rename xong nhưng directory metadata chưa force. | Kiểm tra khả năng phục hồi theo filesystem contract; không tuyên bố portable guarantee. |
| AFTER_DIRECTORY_FORCE | Directory force trả về. | Bản mới phải được giữ theo durability contract đã chọn. |
| BEFORE_ACK | Commit đã xong, ACK chưa gửi. | Lookup operation ID trả trạng thái committed. |
| AFTER_ACK | ACK đã được chuyển cho transport/caller boundary. | Nếu kết nối bị ngắt, lookup cùng ID vẫn trả committed; ACK đã xác nhận không được mất dữ liệu. |

### 6.2. Instrument thao tác đúng thứ tự

Ví dụ rút gọn cho thấy seam tại các boundary. Hàm forceParentDirectory được để riêng vì hỗ trợ directory channel/force khác nhau theo provider và hệ điều hành.

~~~java
Path temp = null;
boolean published = false;
try {
    faults.hit(FaultPoint.BEFORE_TEMP_CREATE, context);
    temp = Files.createTempFile(parent, ".data-", ".tmp");
    faults.hit(FaultPoint.AFTER_TEMP_CREATE, context);

    try (FileChannel channel = FileChannel.open(
            temp, StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writeFullyWithFaults(channel, payload, faults, context);
        verifyTempFile(temp, expectedChecksum);

        faults.hit(FaultPoint.BEFORE_FILE_FORCE, context);
        channel.force(true);
        faults.hit(FaultPoint.AFTER_FILE_FORCE, context);
    }

    faults.hit(FaultPoint.BEFORE_ATOMIC_MOVE, context);
    Files.move(
            temp,
            current,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);
    published = true;
    faults.hit(FaultPoint.AFTER_ATOMIC_MOVE, context);

    faults.hit(FaultPoint.BEFORE_DIRECTORY_FORCE, context);
    forceParentDirectory(parent);
    faults.hit(FaultPoint.AFTER_DIRECTORY_FORCE, context);

    faults.hit(FaultPoint.BEFORE_ACK, context);
    acknowledgeCommitted(operationId);
    faults.hit(FaultPoint.AFTER_ACK, context);
} finally {
    if (!published && temp != null) {
        Files.deleteIfExists(temp);
    }
}
~~~

Đây là cấu trúc minh họa, không phải một implementation portable hoàn chỉnh. ATOMIC_MOVE khi target đã tồn tại có thể có hành vi phụ thuộc provider; Java specification cho phép implementation-specific behavior trong tình huống đó. Nếu giao thức yêu cầu replace current đã tồn tại, hãy kiểm thử chính xác combination ATOMIC_MOVE/REPLACE_EXISTING trên filesystem mục tiêu. forceParentDirectory cũng cần một implementation riêng theo nền tảng.

Điểm quan trọng là AFTER_ATOMIC_MOVE được gọi sau side effect. Nếu injector ném IOException ở điểm đó, method trả lỗi nhưng file current đã có thể là phiên bản mới. Không được cleanup temp như thể move chưa xảy ra; cờ published và recovery state phải phản ánh operation đã qua ranh giới publish.

Phân biệt action THROW_IO với CRASH_PROCESS tại AFTER_TEMP_CREATE hoặc AFTER_FILE_FORCE: exception thông thường đi qua finally nên đoạn minh họa sẽ xóa temp chưa publish; process halt bỏ qua finally nên temp có thể còn lại cho recovery phân loại. Nếu test muốn kiểm tra orphan temp, phải dùng crash subprocess hoặc cố ý cấu hình cleanup failure, không chỉ ném IOException ở hook sau create.

### 6.3. Test old-or-new, không test một kết quả cố định cho mọi crash point

Ở crash point trước rename, kỳ vọng là old current. Sau rename, kỳ vọng là new current nếu filesystem/recovery contract bảo đảm rename đã commit; với crash/power-loss ở ranh giới directory metadata, kết quả phụ thuộc durability guarantee đã chọn.

Assertion quan trọng:

- File current parse được hoàn chỉnh.
- Checksum current đúng.
- Current là một trong các generation được phép: old hoặc new.
- Không bao giờ current chứa prefix của new file ghép với suffix của old file.
- Manifest/current pointer không tham chiếu đến temp file đã bị xóa.
- Recovery không tự công bố temp chỉ vì file tồn tại.

## 7. Điểm chèn lỗi cho append-only journal

Journal thường ghi record theo frame. Một frame có thể gồm header, payload và checksum; protocol có thể thêm commit marker hoặc commit record riêng.

~~~text
FRAME HEADER
    |
    v
PAYLOAD BYTES
    |
    v
CHECKSUM / TRAILER
    |
    v
COMMIT RULE
    |
    v
FORCE
    |
    v
ACK
~~~

Đặt failpoint ở từng phần:

| Vị trí | Kịch bản | Kỳ vọng |
|---|---|---|
| Trước header | Không có byte record mới. | Recovery không thấy transaction. |
| Sau một phần header | Header bị cắt. | Recovery dừng ở tail không hoàn chỉnh. |
| Sau header, trước payload | Frame thiếu payload. | Không replay record. |
| Giữa payload | Partial record. | Checksum/length phát hiện tail dở. |
| Sau payload, trước checksum | Frame chưa hoàn chỉnh. | Không commit. |
| Sau checksum, trước commit marker | Record có thể parse nhưng chưa commit theo protocol. | Recovery không áp dụng transaction. |
| Sau commit marker, trước force | Marker đã được ghi nhưng chưa được xác nhận durable. | Crash test xác minh recovery theo durability contract. |
| Sau force, trước ACK | Transaction durable nhưng ACK mất. | Lookup/retry cùng ID không duplicate. |
| Sau ACK | Caller đã nhận kết quả. | Transaction vẫn phải có mặt sau restart. |

Nếu journal dùng checksum để nhận biết torn tail, test phải cắt ở mọi vùng cấu trúc: header, length, payload, checksum và marker. Chỉ test cắt ở cuối payload có thể bỏ sót bug parser khi length field bị hỏng.

### 7.1. Partial write phải có số byte xác định

FileChannel.write() không bảo đảm ghi hết buffer trong một lần. Code production phải lặp đến khi buffer hết. Test nên tạo một channel wrapper hoặc writer seam giới hạn số byte được ghi ở mỗi call, sau đó ném lỗi tại offset định trước.

Ví dụ wrapper có thể:

- Chỉ cho phép tối đa 3 byte mỗi lần write để ép production loop xử lý short write.
- Sau tổng cộng N byte, ném IOException.
- Ghi nhận byte offset cuối cùng trước lỗi.
- Có chế độ trả 0 có giới hạn để kiểm tra loop không busy-spin.

Không dùng Thread.sleep() để giả lập partial write. Byte offset là điều kiện xác định và giúp tái tạo lỗi.

### 7.2. Không nhầm exception sau force với force thất bại

Hai test này khác nhau:

- BEFORE_JOURNAL_FORCE: force chưa được gọi; chưa có xác nhận durability.
- AFTER_JOURNAL_FORCE: force đã trả về thành công, nhưng lỗi được chèn trước khi caller nhận ACK.

Nếu chỉ test exception từ force() mà không test lỗi sau force, test suite có thể bỏ sót trường hợp transaction đã bền vững nhưng ACK bị mất.

## 8. Các loại lỗi cần hỗ trợ

Một failpoint có thể được kích hoạt bằng nhiều action. Không nên gắn cứng mỗi failpoint với đúng một loại exception.

| Action | Mô phỏng | Dùng để kiểm tra |
|---|---|---|
| THROW_IO | Ném IOException trước/sau operation. | Error mapping và cleanup. |
| PARTIAL_WRITE | Chỉ ghi N byte rồi lỗi. | Torn record và write loop. |
| SHORT_WRITE | Ghi ít byte hơn buffer trong mỗi lần gọi. | Xử lý ByteBuffer.hasRemaining(). |
| ZERO_PROGRESS | Trả 0 trong một số lần hữu hạn. | Tránh busy loop và timeout vô hạn. |
| TRUNCATE | Cắt file tại offset xác định. | Journal recovery và checksum. |
| CORRUPT_BYTE | Đổi một byte ở vị trí xác định. | Checksum và integrity validation. |
| DELAY | Chờ có kiểm soát tại boundary. | Timeout, cancellation và concurrency. |
| CRASH_PROCESS | Dừng JVM con ngay lập tức. | Recovery sau process crash. |
| BARRIER | Chặn hai thread tại điểm xác định. | Race condition và lock ownership. |
| RESOURCE_EXHAUSTION | Làm môi trường test hết byte/inode/quota. | ENOSPC và cleanup. |

### 8.1. Exception có thể xảy ra trước hoặc sau side effect

Một IOException tự tạo không nhất thiết giống lỗi phần cứng. Cần ghi rõ nó xảy ra trước syscall hay sau khi syscall đã có hiệu lực. Ví dụ:

- BEFORE_ATOMIC_MOVE ném lỗi: target chưa được thay thế.
- AFTER_ATOMIC_MOVE ném lỗi: target có thể đã được thay thế.
- BEFORE_FILE_FORCE ném lỗi: force chưa được gọi.
- AFTER_FILE_FORCE ném lỗi: force đã trả về thành công.

Đặt tên điểm chèn lỗi theo boundary để test không phải suy đoán trạng thái side effect.

### 8.2. Mô phỏng ENOSPC và quota

Một wrapper ném IOException("No space left") kiểm tra error path nhưng không tái tạo toàn bộ hành vi của filesystem hết chỗ. Lỗi thật có thể xuất hiện:

- Khi tạo file.
- Giữa một lần write lớn.
- Khi ghi metadata hoặc mở rộng directory.
- Khi force/flush.
- Khi atomic rename hoặc publish manifest.
- Khi tạo file cleanup/recovery.

Để kiểm thử môi trường, dùng filesystem/volume giới hạn dung lượng, quota test riêng hoặc loopback filesystem trong CI chuyên dụng. Không làm đầy disk của máy phát triển hay runner dùng chung.

### 8.3. Delay và timeout

Delay phải được đặt tại boundary có tên và điều khiển bằng latch/barrier nếu test cần đồng bộ. Tránh sleep ngẫu nhiên dài vì test dễ flaky.

Test cần xác minh:

- Caller timeout nhưng writer có thể tiếp tục.
- Timeout không bị diễn giải thành rollback.
- Shutdown không release lock khi writer vẫn đang chạy.
- Retry không tạo duplicate.
- Thread interruption không để future bị treo mãi.

### 8.4. Crash process

Runtime.getRuntime().halt(exitCode) trong JVM con có thể mô phỏng process dừng mà không chạy shutdown hook. Chỉ gọi trong subprocess được test harness quản lý; tuyệt đối không gọi trong test runner chính hoặc production.

Process crash vẫn để OS và storage stack tiếp tục chạy. Nó không mô phỏng mất điện, cache controller mất nguồn hoặc server storage biến mất. Đối với power-loss durability, cần VM/hardware/block-device fault test riêng.

## 9. Xây dựng deterministic fault injector

Một test phải tái tạo được cùng lỗi khi chạy lại. Fault plan nên xác định:

- Failpoint cần kích hoạt.
- Action.
- Lần chạm thứ mấy (occurrence).
- Operation ID hoặc file role được áp dụng.
- Byte offset nếu là partial write/truncate/corrupt.
- Delay hoặc barrier cần thiết.
- Có one-shot hay lặp lại.

### 9.1. Ví dụ scripted injector

Đoạn sau minh họa một injector chỉ ném lỗi tại đúng lần chạm được chỉ định:

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

final class ThrowOnceAt implements FaultInjector {
    private final FaultPoint target;
    private final int targetOccurrence;
    private final AtomicInteger seen = new AtomicInteger();
    private final String operationId;

    ThrowOnceAt(
            FaultPoint target,
            int targetOccurrence,
            String operationId) {
        if (targetOccurrence < 1) {
            throw new IllegalArgumentException("occurrence must be positive");
        }
        this.target = target;
        this.targetOccurrence = targetOccurrence;
        this.operationId = operationId;
    }

    @Override
    public void hit(FaultPoint point, FaultContext context)
            throws IOException {
        if (point != target) {
            return;
        }
        if (!operationId.equals(context.operationId())) {
            return;
        }

        int occurrence = seen.incrementAndGet();
        if (occurrence == targetOccurrence) {
            throw new IOException(
                    "Injected failure at " + point
                    + " occurrence " + occurrence);
        }
    }
}
~~~

AtomicInteger giúp đếm an toàn khi cùng injector được gọi từ nhiều thread. Tuy nhiên, nếu nhiều operation chạy đồng thời, thứ tự occurrence có thể thay đổi theo lịch scheduler. Test muốn hoàn toàn deterministic nên lọc theo operation ID và đồng bộ thứ tự bằng barrier, hoặc tạo injector riêng cho từng operation.

### 9.2. Test short write bằng channel wrapper

Có thể bọc WritableByteChannel để giới hạn số byte mỗi lần:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.WritableByteChannel;

final class ShortWriteChannel implements WritableByteChannel {
    private final WritableByteChannel delegate;
    private final int maxBytesPerCall;

    ShortWriteChannel(WritableByteChannel delegate, int maxBytesPerCall) {
        if (maxBytesPerCall < 1) {
            throw new IllegalArgumentException("maxBytesPerCall must be positive");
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

Wrapper này tạo short write nhưng không tự tạo lỗi. Có thể ghép nó với wrapper khác ném IOException sau tổng số byte đã ghi. Test xác minh production loop gọi write nhiều lần cho đến khi buffer hết và checksum của file cuối đúng.

Không để wrapper test thay đổi ByteBuffer.limit() vĩnh viễn. Cần phục hồi limit trong finally, kể cả khi delegate ném lỗi.

Trong ví dụ safe replace, cleanup trong finally là minh họa ngắn. Implementation thật cần giữ exception chính và gắn lỗi delete temp bằng suppressed exception; nếu không, lỗi cleanup có thể che mất lỗi ghi/force/rename ban đầu. Nếu cleanup thất bại, ghi nhận path temp để recovery hoặc vận hành xử lý theo policy.

## 10. Kiểm thử crash bằng subprocess

Crash test cần một process con chạy đúng storage implementation. Process cha:

1. Tạo thư mục test riêng.
2. Ghi generation cũ hợp lệ.
3. Khởi chạy JVM con với operation ID và failpoint.
4. JVM con thực hiện write protocol và dừng tại điểm đã chọn.
5. Process cha xác nhận exit code theo kịch bản.
6. Mở storage bằng instance mới, chạy recovery.
7. Đọc file/manifest/journal và kiểm tra invariants.

Không dùng cùng một repository instance sau crash vì nó có thể còn state trong memory. Recovery test phải mở instance mới; tốt hơn là process mới để loại bỏ static state và buffer còn sót.

### 10.1. Process con cần failpoint rõ ràng

Một JVM con có thể nhận tham số test như:

~~~text
--storage-root=<temporary-directory>
--operation-id=test-op-17
--fault-point=AFTER_ATOMIC_MOVE
--fault-action=HALT_PROCESS
--exit-code=73
~~~

Parser tham số này chỉ nên tồn tại trong test launcher/test profile. Không đưa vào command line hoặc config production.

### 10.2. Process cha không nên chỉ chờ exit code

Exit code xác nhận process đã dừng, không chứng minh storage đúng. Sau restart phải kiểm tra:

- Manifest có parse và checksum đúng.
- File được manifest tham chiếu tồn tại và hợp lệ.
- Journal scan dừng đúng tại tail không hoàn chỉnh.
- Last committed sequence đúng với protocol.
- Không replay transaction chưa commit.
- Transaction đã ACK trước crash vẫn có mặt.
- Transaction commit nhưng ACK mất được tra cứu bằng operation ID.
- Orphan temp file được giữ hoặc dọn theo recovery policy.

### 10.3. Vì sao Runtime.halt() không phải power-loss test?

halt() dừng JVM mà không chạy shutdown hooks, nhưng kernel vẫn có thể flush dirty page cache sau đó. Một lần test thành công với halt() không chứng minh thiết bị đã lưu dữ liệu qua mất điện. Phải phân biệt:

| Loại thử nghiệm | Điều bị dừng | Điều vẫn có thể tiếp tục |
|---|---|---|
| Exception injection | Một operation/nhánh code. | JVM và OS. |
| Thread interruption | Một thread được yêu cầu dừng. | JVM, thread khác và OS. |
| Runtime.halt() | JVM process. | Kernel, page cache và storage device. |
| VM hard reset/power cut | Guest VM hoặc máy ảo. | Hypervisor/backend tùy cách mô phỏng. |
| Storage fault test | Thiết bị/server/đường truyền. | Các tầng còn lại tùy testbed. |

Test report cần ghi đúng loại fault đã mô phỏng; không dùng từ power loss cho một process halt.

## 11. Fault injection cho concurrency và lock

Nhiều bug chỉ xuất hiện khi hai writer hoặc reader gặp nhau ở một ranh giới. Không dùng sleep để cố tạo race; hãy dùng CountDownLatch, CyclicBarrier hoặc test hook có tín hiệu.

Kịch bản mẫu:

1. Writer A lấy lock.
2. A ghi temp file và dừng tại AFTER_FILE_FORCE.
3. Writer B cố lấy cùng lock.
4. Test xác minh B không thể bắt đầu publish.
5. A tiếp tục atomic move, force metadata và release lock.
6. B chỉ được tiến hành sau khi ownership hợp lệ.

Thêm các kịch bản:

- A bị crash khi đang giữ lock; B lấy lock sau khi OS release và chạy recovery trước khi ghi.
- Lock acquisition trả null; service không được nhận write.
- Cùng JVM có overlapping lock; xử lý exception đúng.
- Lease/fencing token hết hạn nhưng writer cũ sống lại; storage từ chối epoch cũ.
- Reader mở manifest cũ trong khi writer publish manifest mới; reader vẫn đọc đủ generation đã pin.

### 11.1. Đặt barrier ở thời điểm có ý nghĩa

Ví dụ test có thể chặn writer ngay sau khi ghi và force temp:

~~~java
CountDownLatch tempForced = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

FaultInjector injector = (point, context) -> {
    if (point == FaultPoint.AFTER_FILE_FORCE
            && "writer-A".equals(context.operationId())) {
        tempForced.countDown();
        try {
            if (!allowPublish.await(5, TimeUnit.SECONDS)) {
                throw new IOException("Test barrier timed out");
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Test barrier interrupted", interrupted);
        }
    }
};
~~~

Test điều khiển thứ tự bằng latch, không phụ thuộc scheduler chạy nhanh/chậm. Timeout của barrier phải hữu hạn để test không treo vô thời hạn.

## 12. Fault matrix cho toàn bộ write protocol

Một ma trận kiểm thử giúp nhìn thấy ranh giới chưa được phủ. Điều chỉnh tên bước theo protocol thật của repository.

| Giai đoạn | Điểm chèn lỗi | Trạng thái có thể quan sát | Điều phải xác minh |
|---|---|---|---|
| Admission | Trước enqueue | Request chưa được nhận | NOT_ACCEPTED, không có side effect. |
| Temp creation | Sau create | Temp tồn tại | Current cũ nguyên vẹn; orphan được nhận diện. |
| Write | Sau N byte | Temp dở | Checksum/length fail; không publish. |
| Verify | Trước/sau checksum | Nội dung mới chưa publish | Checksum sai bị từ chối. |
| File force | Trước/sau force | Data có thể chưa/đã được force | ACK chỉ theo đúng durability rule. |
| Rename | Trước/sau atomic move | Current cũ/mới | Old-or-new, không partial. |
| Directory metadata | Trước/sau directory force | Rename visibility/durability | Kết quả phù hợp filesystem contract. |
| Journal | Giữa header/payload/trailer | Tail không hoàn chỉnh | Recovery dừng đúng, không replay. |
| Commit marker | Trước/sau marker | Commit chưa/đã được ghi | Chỉ transaction hợp lệ được áp dụng. |
| Manifest | Trước/sau publish | Generation cũ/mới | Manifest không trỏ tới file thiếu. |
| Checkpoint | Trước/sau publish | Watermark cũ/mới | Không vượt last durable sequence. |
| ACK | Trước/sau ACK | Caller có thể chưa/đã biết | Retry/lookup không duplicate. |
| Cleanup | Trước/sau delete | Orphan còn lại | Không xóa file đang được tham chiếu. |
| Lock | Trước/sau acquire/release | Ownership thay đổi | Không có hai writer cùng publish. |
| Shutdown | Giữa drain/force/close | Một phần work đang pending | Recovery phân loại đúng transaction. |

### 12.1. Tổ hợp test tối thiểu

Với mỗi boundary quan trọng, chạy ít nhất:

- Lỗi đồng bộ trước side effect.
- Lỗi sau side effect nhưng trước ACK.
- Process crash ngay tại boundary.
- Restart/recovery sau fault.
- Retry cùng operation ID.

Không nhất thiết chạy mọi tổ hợp trên tất cả boundary trong mỗi commit CI. Có thể chia thành fast suite (unit/in-process), integration suite (filesystem thật) và scheduled crash suite (subprocess/mount chuyên dụng).

## 13. Kiểm tra recovery sau fault

Fault injection chỉ có giá trị khi test đọc lại trạng thái sau lỗi. Đừng dừng ở assertion rằng method đã ném IOException.

Một recovery test nên:

1. Tạo fixture ban đầu với generation/sequence đã biết.
2. Chạy operation có fault plan.
3. Thu thập kết quả caller: NOT_ACCEPTED, OUTCOME_UNKNOWN hoặc COMMITTED.
4. Đóng hoặc crash process theo action.
5. Tạo repository instance mới và chạy recovery.
6. Đọc toàn bộ manifest/journal/file liên quan.
7. So sánh trạng thái thực tế với state machine được phép.
8. Retry hoặc query operation ID và xác minh idempotency.

### 13.1. Dùng oracle độc lập

Expected state nên được tính từ test fixture và operation log, không đọc lại cùng code path vừa được test để tự xác nhận chính nó. Ví dụ test giữ một model nhỏ trong memory:

- Sequence cuối đã ACK.
- Operation ID đã commit.
- Nội dung expected cho từng key.
- Generation được phép sau mỗi crash point.

Sau recovery, đọc bytes/records trực tiếp hoặc dùng verifier độc lập để so sánh với model. Nếu dùng cùng parser và cùng helper ở cả implementation lẫn assertion, một bug chung có thể khiến test false-pass.

### 13.2. Kiểm tra cả dữ liệu không được xuất hiện

Ngoài kiểm tra dữ liệu đã commit, cần kiểm tra dữ liệu không hợp lệ:

- Record chưa commit không xuất hiện trong query.
- Temp file không được coi là current.
- Manifest không tham chiếu file thiếu.
- Transaction retry không tạo duplicate.
- Sequence chưa commit không được checkpoint vượt qua.
- File bị checksum mismatch không được trả như dữ liệu hợp lệ.

Negative assertion thường bắt được lỗi recovery mà happy-path assertion bỏ sót.

## 14. Seed, lịch chạy và khả năng tái lập

Random fault injection có thể hữu ích để khám phá tổ hợp bất ngờ, nhưng mỗi lần chạy phải ghi lại đủ thông tin để tái hiện.

Lưu test artifact:

- Test case ID và build/version.
- Seed của random generator.
- Danh sách failpoint theo thứ tự.
- Operation ID và file role.
- Byte offset hoặc occurrence.
- Thời điểm fault tương đối theo monotonic clock.
- Exit code của subprocess.
- Recovery result và invariant failures.

Khi phát hiện lỗi với random seed, chuyển thành regression test deterministic có tên. Không giữ một test ngẫu nhiên flaky làm bằng chứng duy nhất.

### 14.1. Không dùng thứ tự thread ngẫu nhiên làm oracle

Với concurrency, ghi lại các sự kiện có thứ tự như lock acquired, barrier reached, publish started, lock released. Dùng latch để ép lịch cần kiểm tra. Nếu dùng stress test nhiều vòng, kết quả cần ghi seed và iteration để có thể chạy lại.

### 14.2. Kiểm soát timeout của test

Mỗi barrier, subprocess wait và cleanup đều cần deadline. Khi timeout:

- Ghi failpoint cuối đã chạm.
- Dump thread state nếu framework hỗ trợ.
- Thu exit code hoặc xác nhận process còn sống.
- Dọn subprocess và thư mục test theo policy.
- Fail test với context, không chờ vô hạn.

## 15. Tổ chức test suite theo tầng

Một test suite bền vững cần nhanh ở vòng phản hồi hằng ngày và sâu ở tầng kiểm thử chuyên biệt.

| Suite | Nội dung | Tần suất |
|---|---|---|
| Unit | Parser, checksum, state machine, error mapping. | Mỗi lần build. |
| In-process fault | Named failpoint, partial write wrapper, cleanup. | Mỗi lần build. |
| Local filesystem integration | Temp/create/force/move/delete/lock. | Mỗi lần build trên OS chính. |
| Multi-process | Lock ownership, crash, recovery, retry. | CI hoặc nightly. |
| Environment matrix | Windows/Linux, filesystem/mount thực tế, quota/ACL. | Theo release hoặc storage class change. |
| Power-loss/storage fault | VM reset, block-device/network fault. | Lab định kỳ trước release quan trọng. |

Không chạy test làm đầy filesystem hoặc remount root filesystem read-only trên runner dùng chung. Những test có thể ảnh hưởng host phải chạy trong VM/volume sandbox có giới hạn rõ.

## 16. Bảo đảm test không làm hỏng dữ liệu thật

Fault injection có thể cố ý phá dữ liệu ở giữa transaction. Vì vậy, phạm vi chạy phải được cô lập:

- Mỗi test dùng temporary directory riêng.
- Không nhận path production từ biến môi trường dùng chung.
- Kiểm tra canonical test root nằm trong workspace/sandbox được cho phép.
- Dùng volume/container riêng cho ENOSPC và permission test.
- Không dùng chung lock file hoặc marker với ứng dụng đang chạy.
- Dọn test artifact sau khi lưu log cần thiết.
- Không cho crash action tác động process cha.

Với test chạy trên persistent volume staging, tạo namespace hoặc PVC riêng và có cleanup job. Không tái sử dụng thư mục dữ liệu của developer hoặc staging workload khác.

## 17. Những lỗi trong thiết kế fault injector

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chèn lỗi ngẫu nhiên ở mọi dòng code | Test khó tái lập, khó gắn với invariant. | Chọn named boundary trong protocol. |
| Chỉ ném lỗi trước syscall | Bỏ sót side effect đã xảy ra nhưng response bị mất. | Có điểm BEFORE và AFTER. |
| Dùng một global injector | Test song song nhiễm fault plan. | Inject qua constructor/context riêng. |
| Chỉ assert exception | Không biết storage state sau lỗi. | Restart/recovery và kiểm tra invariant. |
| Dùng mock thay cho mọi filesystem test | Bỏ sót provider behavior. | Kết hợp seam với filesystem thật. |
| Dùng sleep() để tạo race | Test flaky theo scheduler. | Latch/barrier có timeout. |
| Gọi Runtime.halt() trong test runner | Dừng cả suite. | Chỉ crash subprocess. |
| Gọi process halt rồi gọi đó là power loss | Đánh giá quá cao durability evidence. | Tách process crash và power-loss test. |
| Giả lập ENOSPC chỉ bằng exception | Không kiểm tra quota/inode thật. | Có test volume/quota giới hạn trong sandbox. |
| Bật failpoint qua public API production | Có thể làm hỏng storage từ xa. | No-op mặc định, test-only wiring. |
| Cleanup temp bằng mọi giá | Có thể xóa artifact cần recovery hoặc che lỗi gốc. | Cleanup theo ownership/state, giữ lỗi chính. |
| Chỉ test byte đã commit | Bỏ sót record chưa commit bị replay. | Có negative assertions. |

## 18. Checklist thiết kế điểm chèn lỗi

- [ ] Write protocol có invariants được viết thành assertion cụ thể.
- [ ] Mỗi failpoint có tên mô tả operation và boundary.
- [ ] Context có operation ID, file role và sequence cần thiết.
- [ ] Có thể chèn lỗi trước và sau side effect.
- [ ] Có thể giới hạn write theo byte offset và tạo short write.
- [ ] Có thể mô phỏng force error, rename error, cleanup error và delay.
- [ ] Có crash action chỉ hoạt động trong subprocess.
- [ ] Fault plan one-shot và xác định occurrence.
- [ ] Test song song không dùng global mutable injector.
- [ ] Production mặc định dùng no-op injector.
- [ ] Safe replace có test old-or-new, không partial.
- [ ] Journal có test cắt header, payload, checksum và commit marker.
- [ ] Manifest/checkpoint có test trước/sau publish.
- [ ] ACK loss có test lookup/retry cùng operation ID.
- [ ] Lock test chạy qua subprocess độc lập khi cần kiểm tra liên tiến trình.
- [ ] Recovery test mở repository instance mới.
- [ ] Test kiểm tra cả dữ liệu phải có và dữ liệu không được xuất hiện.
- [ ] Có test filesystem/quota/permission thật trong sandbox.
- [ ] Test artifact lưu seed, failpoint, byte offset và exit code.
- [ ] Timeout, cleanup và subprocess lifecycle đều hữu hạn.
- [ ] Process crash và power-loss test được báo cáo riêng.

## Kết luận

Thiết kế điểm chèn lỗi bắt đầu từ write protocol và các bất biến dữ liệu. Đặt failpoint có tên tại ranh giới tạo temp, ghi byte, force, atomic move, publish manifest/checkpoint, journal commit, ACK và lock. Mỗi điểm cần xác định side effect đã xảy ra hay chưa để test được cả lỗi trước operation lẫn kết quả bị mất sau operation.

Hãy kết hợp injector deterministic trong code với filesystem thật, subprocess crash và test môi trường có quota/permission/mount riêng. Sau mỗi fault, mở repository mới, chạy recovery và kiểm tra trạng thái dữ liệu, manifest, sequence, ACK và idempotency. Runtime.halt() chỉ chứng minh khả năng phục hồi sau process crash; nó không chứng minh dữ liệu sống sót qua mất điện. Một fault test có giá trị khi nó tái lập được, chỉ tác động sandbox và chứng minh storage giữ đúng contract sau khi lỗi xảy ra.
