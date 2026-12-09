# Phân biệt tệp thiếu, tệp rỗng, tệp hỏng và tệp ghi dở

Khi ứng dụng Java khởi động hoặc phục hồi sau sự cố, việc nhìn thấy một đường dẫn chưa đủ để kết luận dữ liệu có thể sử dụng. Một tệp có thể không tồn tại, tồn tại nhưng có kích thước 0 byte, chứa dữ liệu bị hỏng, hoặc chỉ được ghi một phần trước khi tiến trình dừng. Bốn tình huống này có ý nghĩa khác nhau và cần cách xử lý khác nhau.

Ví dụ, tệp dữ liệu không tồn tại có thể là lần chạy đầu tiên và cần được khởi tạo, nhưng cũng có thể là dữ liệu đã bị xóa nhầm. Tệp rỗng có thể là trạng thái hợp lệ của một kho chưa có bản ghi, nhưng nếu định dạng bắt buộc có header thì 0 byte lại là dấu hiệu ghi dở. Tệp có đủ byte vẫn có thể sai checksum hoặc sai schema. Một append-only log có thể kết thúc bằng một record bị cắt, trong khi các record trước đó vẫn hợp lệ.

Do đó, quy trình recovery cần phân biệt **trạng thái filesystem** với **tính hợp lệ của định dạng dữ liệu**. Trước tiên xác định đường dẫn có tồn tại, có phải regular file và có đọc được hay không. Sau đó đọc nội dung theo framing, kiểm tra version, length, sequence, checksum và invariant. Chỉ khi hiểu đúng trạng thái mới quyết định khởi tạo, replay, truncate, khôi phục backup hay cách ly tệp.

Bài học này tập trung vào API Path/Files của Java, cách phân loại tệp, nhận diện partial write, phân biệt tail bị cắt với corruption ở giữa, và quy trình phục hồi an toàn. Nội dung áp dụng cho file persistence dùng record format, thư mục dữ liệu, append-only log, snapshot và index.

## 1. Bốn trạng thái thường bị nhầm lẫn

| Trạng thái | Quan sát ban đầu | Ý nghĩa có thể có | Hành động ban đầu |
|---|---|---|---|
| Tệp thiếu (*missing*) | Không mở được vì đường dẫn không có entry | Chưa khởi tạo, bị xóa, sai path hoặc mount chưa sẵn sàng | Kiểm tra storage root, manifest và backup trước khi tạo mới |
| Tệp rỗng (*empty*) | Tệp tồn tại, size bằng 0 | Kho rỗng hợp lệ hoặc lần ghi bị dừng trước header | Đối chiếu format contract |
| Tệp hỏng (*corrupted*) | Có byte nhưng vi phạm cấu trúc hoặc checksum | Lỗi ghi, lỗi thiết bị, sửa đổi ngoài ứng dụng hoặc bug | Dừng dùng tệp, giữ bằng chứng và phục hồi theo policy |
| Tệp ghi dở (*partially written*) | Record/header/payload cuối không đủ byte | Tiến trình dừng giữa append hoặc truncate | Replay valid prefix; chỉ sửa tail khi protocol cho phép |

Không thể phân loại chỉ bằng tên tệp hoặc kích thước. Kích thước lớn không chứng minh nội dung hợp lệ; kích thước 0 không chứng minh dữ liệu bị mất; và một lỗi mở tệp không phải lúc nào cũng có nghĩa tệp không tồn tại.

## 2. Phân biệt path không tồn tại với lỗi truy cập

Java NIO cung cấp Files.exists(), Files.notExists(), Files.readAttributes() và các phương thức mở channel. Cần hiểu giới hạn của từng API:

- Files.exists(path) trả false nếu path không tồn tại **hoặc** không thể xác định sự tồn tại do lỗi truy cập hay lỗi filesystem.
- Files.notExists(path) trả true khi có thể xác định path không tồn tại. Nó cũng có thể trả false khi không thể xác định.
- Vì vậy, exists() và notExists() cùng trả false không phải là bằng chứng rằng path đang ở một trạng thái đặc biệt; nó có thể là trạng thái không xác định.
- Khi thao tác thật, NoSuchFileException thường cho biết thành phần path cần thiết không tồn tại.
- AccessDeniedException cho biết ứng dụng không có quyền truy cập; không được chuyển lỗi này thành “tệp thiếu”.
- FileSystemException có thể phản ánh nhiều lỗi filesystem khác như thiết bị không sẵn sàng, sharing violation hoặc mount lỗi.

Không nên viết logic kiểu:

~~~java
if (!Files.exists(path)) {
    Files.createFile(path);
}
~~~

Đoạn mã có race giữa lúc kiểm tra và lúc tạo. Một tiến trình khác có thể tạo, xóa hoặc thay thế path trong khoảng đó. Hãy thực hiện thao tác mong muốn trực tiếp, bắt đúng exception và xử lý theo semantics của thao tác.

Ví dụ, nếu chỉ tạo tệp khi chưa có:

~~~java
try {
    Files.createFile(path);
} catch (FileAlreadyExistsException alreadyExists) {
    // Một tiến trình khác đã tạo; mở và xác minh tệp hiện có.
}
~~~

Nếu tệp bắt buộc phải có, hãy mở để đọc và xử lý NoSuchFileException riêng. Đừng tự tạo tệp rỗng để che giấu việc một snapshot hoặc manifest quan trọng bị mất.

## 3. Kiểm tra loại filesystem entry

Path có thể trỏ đến regular file, directory, symbolic link, device hoặc loại entry khác tùy filesystem. Một directory tồn tại không có nghĩa nó là tệp dữ liệu. Cần kiểm tra BasicFileAttributes.

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

enum PathState {
    MISSING,
    EMPTY,
    NON_EMPTY,
    SYMBOLIC_LINK,
    NOT_REGULAR_FILE,
    UNREADABLE
}

record PathInspection(PathState state, long size, Object fileKey) {}

static PathInspection inspectPath(Path path) throws IOException {
    final BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException missing) {
        return new PathInspection(PathState.MISSING, -1, null);
    } catch (AccessDeniedException denied) {
        return new PathInspection(PathState.UNREADABLE, -1, null);
    }

    if (attrs.isSymbolicLink()) {
        return new PathInspection(PathState.SYMBOLIC_LINK,
                attrs.size(), attrs.fileKey());
    }
    if (!attrs.isRegularFile()) {
        return new PathInspection(PathState.NOT_REGULAR_FILE,
                attrs.size(), attrs.fileKey());
    }
    if (attrs.size() == 0) {
        return new PathInspection(PathState.EMPTY, 0, attrs.fileKey());
    }
    return new PathInspection(PathState.NON_EMPTY,
            attrs.size(), attrs.fileKey());
}
~~~

Ví dụ trên chủ động dùng NOFOLLOW_LINKS để nhận biết symbolic link thay vì âm thầm theo link. Ứng dụng cần chọn một policy nhất quán: từ chối symlink trong storage root, hoặc resolve link rồi xác minh target nằm trong vùng lưu trữ được phép. Không trộn hai cách giữa writer và recovery.

Nếu muốn theo symbolic link, đọc attributes mà không truyền NOFOLLOW_LINKS. Một symbolic link hỏng có thể làm thao tác theo link ném NoSuchFileException dù bản thân link entry vẫn tồn tại. Khi cần phân biệt, trước tiên đọc attributes của link với NOFOLLOW_LINKS rồi mới kiểm tra target theo policy.

fileKey() có thể giúp nhận biết file object trên một số provider, nhưng có thể trả null và không có định dạng portable giữa các filesystem. Không dùng nó như ID bền vững xuyên backup/restore hoặc thay thế generation ID trong manifest.

Đọc được attributes chưa chứng minh ứng dụng có thể mở file để đọc nội dung. Khi mở FileChannel hoặc đọc byte, vẫn phải xử lý AccessDeniedException và IOException tương ứng; chỉ đánh dấu file là readable sau khi thao tác cần thiết thực sự thành công.

## 4. Tệp rỗng có thể hợp lệ hoặc không hợp lệ

Kích thước 0 byte chỉ cho biết hiện không có byte nào trong tệp. Ý nghĩa phụ thuộc vào format contract:

| Định dạng | Tệp 0 byte |
|---|---|
| Tệp dữ liệu mà schema định nghĩa 0 record là hợp lệ | Có thể là empty dataset hợp lệ |
| Binary format bắt buộc có magic, version và header | Thiếu header; thường là incomplete hoặc invalid |
| Append-only log cho phép không có record và không có header | Có thể hợp lệ nếu format quy định rõ |
| Snapshot phải chứa metadata, generation và checksum | Không phải snapshot hợp lệ |
| Manifest CURRENT | Không thể xác định generation; phải báo lỗi và phục hồi manifest |
| Index có header và root page bắt buộc | Không hợp lệ nếu 0 byte |

Vì vậy, đừng viết một quy tắc chung rằng tệp rỗng luôn phải xóa hoặc luôn phải khởi tạo lại. Hãy xác định trong format specification: empty file có phải trạng thái hợp lệ hay không, header có bắt buộc không, và ai được phép tạo file ban đầu.

Nếu tệp rỗng là hợp lệ, ứng dụng vẫn cần phân biệt nó với missing file. Missing có thể kích hoạt bootstrap; empty có thể biểu diễn một kho đã được khởi tạo nhưng chưa có record. Hai trạng thái có thể dẫn đến metadata và backup policy khác nhau.

## 5. Không dùng size làm phép kiểm tra tính toàn vẹn

Kích thước có thể giúp phát hiện một số trường hợp nhưng không chứng minh dữ liệu hợp lệ:

- Tệp có size đúng vẫn có thể chứa byte bị lật bit.
- Tệp có size lớn hơn dự kiến có thể chứa record cuối bị ghi dở hoặc dữ liệu thừa.
- Tệp nhỏ hơn kích thước tối thiểu có thể là file bị truncate.
- Một file rỗng có thể hợp lệ theo schema.
- Hai tệp cùng size vẫn có thể thuộc hai generation khác nhau.

Validation cần dựa trên cấu trúc và metadata: magic, version, length, checksum, sequence, transaction marker, generation ID và invariant nghiệp vụ. Nếu định dạng có footer hoặc index tổng, hãy xác minh cả footer và quan hệ giữa các phần.

## 6. Framing giúp nhận diện record ghi dở

Reader chỉ có thể nhận diện một record chưa hoàn chỉnh nếu định dạng xác định được ranh giới record. Các cách phổ biến:

| Framing | Cách xác định ranh giới | Dấu hiệu ghi dở |
|---|---|---|
| Length-prefix | Header chứa số byte payload | Thiếu header, payload hoặc trailer theo length |
| Fixed-size | Mỗi record có kích thước R | Phần cuối không đủ R byte |
| Newline-delimited | Mỗi record kết thúc bằng LF | EOF trước delimiter cuối nếu format yêu cầu delimiter |
| Magic + length + checksum | Header nhận dạng record, length xác định payload, checksum xác minh | Thiếu phần cuối hoặc checksum không khớp |

Ví dụ binary record:

~~~text
+----------------+----------------+------------------+----------+
| Header (16 B)  | Payload (N B)  | CRC32 (4 B)      |          |
+----------------+----------------+------------------+----------+
| magic (4 B)    | length (4 B)   | sequence (8 B)   |          |
+----------------+----------------+------------------+----------+
~~~

Reader cần giới hạn length trước khi cấp phát payload. Nếu header nói payload dài 2 GB nhưng format chỉ cho phép tối đa 1 MB, đó là header không hợp lệ; không cấp phát theo giá trị chưa được kiểm tra.

Checksum phải bao phủ đúng các byte được đặc tả, thường gồm header và payload. CRC phát hiện lỗi ngẫu nhiên, nhưng không chống sửa đổi có chủ đích. Nếu cần xác thực, dùng MAC hoặc chữ ký phù hợp.

## 7. Phân biệt partial tail với corruption ở giữa

Với append-only log, recovery thường đọc tuần tự và giữ offset của record hợp lệ cuối cùng:

- EOF đúng ranh giới record: log hoàn chỉnh.
- Header cuối thiếu byte: partial header.
- Header hợp lệ nhưng payload/trailer chưa đủ: partial tail.
- Checksum cuối sai: tail suspect; có thể do write bị cắt hoặc corruption, cần policy riêng.
- Magic, length, version hoặc sequence sai ở giữa log: corruption.
- Checksum sai ở record không nằm cuối tệp: corruption ở giữa; không tự bỏ qua.

Ví dụ:

~~~text
| Record A hợp lệ | Record B hợp lệ | Header C dở / payload thiếu |
0                 100               200                         EOF
                                    ^
                                    lastGoodOffset

Replay: [0, lastGoodOffset)
Tail suspect: [lastGoodOffset, fileSize)
~~~

Không dò tìm magic bytes tiếp theo rồi tiếp tục replay như recovery mặc định. Payload hợp lệ có thể chứa magic pattern; byte ngẫu nhiên cũng có thể tạo header giả. Record sau vùng hỏng có thể phụ thuộc vào record bị mất. Công cụ forensic có thể thử resynchronization để cứu dữ liệu, nhưng phải đánh dấu rõ vùng bị bỏ qua và không coi kết quả là trạng thái nhất quán tự động.

## 8. Checksum sai tại EOF cần xử lý thận trọng

Nếu record cuối có đủ byte nhưng checksum sai, không thể khẳng định chắc chắn đó là partial write. Có thể tiến trình dừng giữa ghi; cũng có thể thiết bị trả dữ liệu hỏng hoặc một chương trình khác sửa file.

Một số policy:

| Policy | Hành động |
|---|---|
| Strict | Dừng startup, giữ nguyên file và báo corruption |
| Tail repair có điều kiện | Chỉ cho phép với append-only format, writer lock và failure model đã quy định; cách ly tail rồi truncate về valid prefix |
| Quarantine | Copy vùng suspect sang tệp riêng để điều tra trước khi sửa log chính |
| Restore backup | Khôi phục bản backup đã xác minh rồi replay log còn hợp lệ sau backup watermark |

Không tự động truncate mọi checksum mismatch. Đặc biệt, checksum sai ở giữa log phải dừng recovery; không được xóa phần sau hoặc tiếp tục replay một cách âm thầm.

## 9. Ví dụ scanner kiểm tra length-prefix và CRC32

Ví dụ sau giả định log dùng header 16 byte gồm magic, payload length và sequence; checksum 4 byte nằm sau payload. Scanner chạy trên một snapshot ổn định của file: writer đã bị chặn bằng coordinator/lock hoặc reader đang đọc immutable segment. Nó không thay thế format specification của ứng dụng.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.zip.CRC32;

final class LogInspector {
    private static final int MAGIC = 0x4C4F4731; // LOG1
    private static final int HEADER_SIZE = 16;
    private static final int CHECKSUM_SIZE = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024 * 1024;

    enum State {
        EMPTY,
        COMPLETE,
        PARTIAL_HEADER,
        PARTIAL_PAYLOAD_OR_CHECKSUM,
        TAIL_CHECKSUM_SUSPECT,
        CORRUPT
    }

    record Result(State state, long lastGoodOffset,
                  long recordCount, String detail) {}

    static Result inspect(FileChannel channel) throws IOException {
        long size = channel.size();
        if (size == 0) {
            return new Result(State.EMPTY, 0, 0, "Zero-byte file");
        }

        long offset = 0;
        long lastGood = 0;
        long count = 0;
        long previousSequence = -1;

        while (offset < size) {
            long remaining = size - offset;
            if (remaining < HEADER_SIZE) {
                return new Result(State.PARTIAL_HEADER, lastGood, count,
                        "Incomplete final header");
            }

            byte[] headerBytes = new byte[HEADER_SIZE];
            readFullyAt(channel, ByteBuffer.wrap(headerBytes), offset);
            ByteBuffer header = ByteBuffer.wrap(headerBytes)
                    .order(ByteOrder.BIG_ENDIAN);

            int magic = header.getInt();
            int payloadLength = header.getInt();
            long sequence = header.getLong();

            if (magic != MAGIC) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Invalid magic at offset " + offset);
            }
            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Invalid payload length at offset " + offset);
            }
            if (previousSequence >= 0
                    && sequence != Math.addExact(previousSequence, 1)) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Unexpected sequence at offset " + offset);
            }

            long recordSize = Math.addExact(
                    Math.addExact((long) HEADER_SIZE, payloadLength),
                    CHECKSUM_SIZE);
            if (recordSize > remaining) {
                return new Result(State.PARTIAL_PAYLOAD_OR_CHECKSUM,
                        lastGood, count, "Incomplete final record");
            }

            byte[] payload = new byte[payloadLength];
            readFullyAt(channel, ByteBuffer.wrap(payload),
                    offset + HEADER_SIZE);

            byte[] checksumBytes = new byte[CHECKSUM_SIZE];
            long checksumOffset = offset + HEADER_SIZE + payloadLength;
            readFullyAt(channel, ByteBuffer.wrap(checksumBytes), checksumOffset);

            CRC32 crc = new CRC32();
            crc.update(headerBytes);
            crc.update(payload);
            int actual = (int) crc.getValue();
            int stored = ByteBuffer.wrap(checksumBytes)
                    .order(ByteOrder.BIG_ENDIAN).getInt();

            long recordEnd = offset + recordSize;
            if (actual != stored) {
                if (recordEnd == size) {
                    return new Result(State.TAIL_CHECKSUM_SUSPECT,
                            lastGood, count, "Checksum mismatch at EOF");
                }
                return new Result(State.CORRUPT, lastGood, count,
                        "Checksum mismatch before EOF at offset " + offset);
            }

            previousSequence = sequence;
            count++;
            offset = recordEnd;
            lastGood = offset;
        }

        return new Result(State.COMPLETE, lastGood, count, "All records valid");
    }

    private static void readFullyAt(FileChannel channel, ByteBuffer target,
                                    long position) throws IOException {
        int zeroReads = 0;
        while (target.hasRemaining()) {
            int read = channel.read(target, position);
            if (read < 0) {
                throw new EOFException("File changed or record was truncated");
            }
            if (read == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            position += read;
        }
    }
}
~~~

Scanner trả EMPTY khi file có 0 byte, nhưng đó chưa phải kết luận rằng empty là hợp lệ. Caller phải đối chiếu schema: log này có cho phép không có header hay không. Nếu header bắt buộc, EMPTY phải được phân loại thành invalid/incomplete theo format contract.

Ví dụ dùng sequence liên tục để minh họa. Nếu protocol cho phép gap có chủ đích, thay kiểm tra sequence bằng quy tắc có skip marker hoặc metadata tương ứng. Nếu magic/length bị hỏng ở record cuối, ví dụ phân loại CORRUPT thay vì tự coi đó là partial tail; đây là lựa chọn conservative vì không có bằng chứng chắc chắn rằng record chỉ bị cắt.

## 10. Phát hiện file thay đổi trong lúc inspection

Một lần đọc attributes và một lần mở channel không tự tạo snapshot. Trong khoảng giữa hai thao tác, file có thể bị thay thế, truncate hoặc append. Kể cả sau khi mở channel, một writer khác vẫn có thể sửa cùng file.

Các cách bảo vệ:

- Dùng writer/read coordinator để chặn thay đổi trong lúc scan.
- Dùng stable lock file và FileLock theo protocol liên tiến trình; mọi writer phải tuân thủ advisory lock.
- Đọc immutable segment đã sealed.
- Pin generation/manifest và giữ file không bị xóa trong lúc reader hoạt động.
- Ghi nhận size/file identity khi bắt đầu và kiểm tra lại khi kết thúc; nếu thay đổi thì trả UNSTABLE và scan lại.

Không dựa vào việc gọi Files.size() trước rồi đọc sau mà không có synchronization. File size có thể thay đổi giữa hai bước. Với FileChannel, positional read tránh thay đổi shared channel position giữa các thread, nhưng không ngăn writer sửa byte.

Trong scanner minh họa, EOFException khi đang đọc một record đã được tính là còn đủ byte có thể cho thấy file đã bị truncate sau khi lấy size ban đầu. Caller nên so sánh lại size/generation dưới cùng protocol; nếu nguồn đã thay đổi thì trả trạng thái UNSTABLE và scan lại, không tự kết luận đó là partial tail của một snapshot ổn định.

Nếu channel đã mở vào file object cũ và path bị atomic replace, channel có thể tiếp tục đọc file object cũ trong khi path trỏ đến file mới. Đó là lý do generation pinning và stable lock file quan trọng khi snapshot hoặc compaction.

## 11. Phân biệt tệp thiếu với symbolic link hỏng

Symbolic link tạo thêm một trường hợp dễ nhầm:

- Link entry không tồn tại: path thật sự thiếu.
- Link entry tồn tại nhưng target không tồn tại: broken symlink.
- Link entry tồn tại và target là file hợp lệ.
- Link trỏ ra ngoài storage root hoặc đến vị trí không được phép.

Nếu policy không cho phép symbolic link, đọc attributes với NOFOLLOW_LINKS và từ chối entry dạng link. Nếu policy cho phép, resolve target theo cách có kiểm soát, xác minh target nằm trong root và không đi qua đường dẫn ngoài vùng dữ liệu.

Không chỉ kiểm tra chuỗi path bắt đầu bằng storage root rồi kết luận an toàn. Path traversal và symbolic link có thể khiến target thực tế nằm ngoài root. Với file tồn tại, toRealPath() có thể giúp resolve đường dẫn; với file chưa tồn tại, cần resolve phần parent đã tồn tại theo policy. Việc canonicalize không thay thế kiểm tra quyền và file identity khi có race.

## 12. Recovery cho tệp thiếu

Khi file bắt buộc không tồn tại, trước tiên xác định vai trò của nó:

| Loại tệp thiếu | Câu hỏi cần trả lời | Hành động có thể phù hợp |
|---|---|---|
| Data file mới trong lần khởi tạo đầu tiên | Module có cho phép bootstrap không? | Tạo cấu trúc ban đầu theo format |
| Snapshot hiện hành | Có generation/backup trước đó không? | Khôi phục snapshot đã xác minh |
| Manifest CURRENT | Có bản manifest dự phòng hoặc journal commit không? | Chọn generation theo recovery protocol |
| Index dẫn xuất | Có thể rebuild từ data log không? | Dựng lại index và xác minh watermark |
| Lock file | Đây là stable lock file hay file dữ liệu? | Tạo theo protocol nếu không có process đang dùng; không xóa/replace tùy tiện |
| Segment thuộc manifest | Segment bị thiếu có được backup/archive không? | Dừng phục vụ generation đó và restore/rebuild |

Không tự tạo file rỗng cho mọi NoSuchFileException. Nếu manifest trỏ đến segment bắt buộc nhưng segment mất, tạo một file rỗng cùng tên sẽ làm storage trông có vẻ đầy đủ nhưng thực tế đã mất dữ liệu.

## 13. Recovery cho tệp rỗng

Khi file size bằng 0:

1. Kiểm tra format có cho phép zero-byte representation không.
2. Kiểm tra file có phải manifest, snapshot, index hoặc log bắt buộc header không.
3. Kiểm tra metadata generation và trạng thái bootstrap.
4. Nếu empty hợp lệ, mở theo semantics của format.
5. Nếu empty không hợp lệ, giữ nguyên file, ghi nhận kích thước và thời điểm, rồi cách ly/restore theo policy.

Không ghi header mới đè lên file rỗng nếu không biết file rỗng do khởi tạo hay do crash giữa truncate và rewrite. Với safe replace, tệp hiện hành nên được thay bằng temp đã hoàn chỉnh; không truncate file hiện hành trước rồi mới ghi nội dung mới.

## 14. Recovery cho tệp ghi dở

Với append-only log có framing, quy trình thường là:

1. Lấy exclusive recovery lock và ngăn writer append.
2. Chụp file size hoặc pin immutable segment.
3. Quét từ đầu, xác minh từng record.
4. Chỉ cập nhật lastGoodOffset sau khi record hoàn chỉnh và checksum hợp lệ.
5. Nếu gặp partial header/payload/checksum ở EOF, dừng tại valid prefix.
6. Nếu policy cho phép, copy phần tail suspect sang quarantine.
7. Truncate về lastGoodOffset.
8. Gọi force(true) và kiểm tra lại log.
9. Xác định sequence cuối đã commit rồi mới cho writer tiếp tục.

Không truncate nếu corruption xuất hiện giữa log. Không xóa tail suspect trước khi giữ bằng chứng nếu policy audit yêu cầu. Nếu log có transaction nhiều record, dùng lastCommittedOffset thay vì chỉ lastGoodOffset để không replay nửa giao dịch.

## 15. Recovery cho tệp hỏng

Corruption có thể là:

- Magic hoặc version không được hỗ trợ.
- Length âm, quá giới hạn hoặc overflow.
- Checksum mismatch.
- Sequence lặp, lùi hoặc gap trái protocol.
- Index pointer vượt EOF hoặc trỏ sai key.
- Manifest tham chiếu generation/segment không tồn tại.
- Snapshot có checksum đúng nhưng invariant nghiệp vụ sai.

Quy trình conservative:

1. Dừng writer và ngăn reader sử dụng dữ liệu không đáng tin.
2. Giữ nguyên bản gốc; nếu cần, copy sang quarantine.
3. Ghi lại path, generation, size, file identity nếu có, offset lỗi và loại lỗi.
4. Kiểm tra backup và nguồn dữ liệu chuẩn.
5. Restore bản backup đã xác minh hoặc rebuild dữ liệu dẫn xuất.
6. Replay log sau backup watermark nếu protocol cho phép.
7. Kiểm tra checksum, sequence, index và invariant trước khi mở phục vụ.

Không sửa byte lỗi bằng cách đoán giá trị. Nếu cần cứu dữ liệu, dùng công cụ forensic riêng và đánh dấu phần phục hồi không đầy đủ.

## 16. Ghi file an toàn để giảm trạng thái ghi dở

Với snapshot, manifest hoặc index được thay thế toàn bộ, pattern thường dùng là ghi tệp tạm trong cùng thư mục, force rồi publish:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeReplace(Path target, byte[] bytes) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, target.getFileName().toString(),
            ".tmp");

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        try {
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                    "Atomic replacement is required by this storage policy",
                    unsupported);
        }
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Ví dụ yêu cầu atomic move; nếu provider không hỗ trợ thì báo lỗi để caller chọn fallback đã được thiết kế, thay vì âm thầm đổi sang thao tác không nguyên tử. Khi chỉ định ATOMIC_MOVE, các option khác bị bỏ qua theo hợp đồng API; nếu target đã tồn tại, việc provider thay thế hay báo lỗi là phụ thuộc implementation. Vì vậy phải kiểm thử semantics thay thế trên filesystem mục tiêu, đặc biệt với manifest CURRENT. Temp cần nằm cùng filesystem/thư mục đích để tăng khả năng atomic move. Sau publish, durability của directory entry còn phụ thuộc filesystem và nền tảng; Java không cung cấp fsync thư mục portable trên mọi hệ thống.

Với append-only log, không thể thay toàn bộ file mỗi lần append. Writer cần framing, partial-write loop, checksum, lock và force theo ranh giới commit. Nếu một record bị cắt ở tail, recovery có thể nhận diện nhờ format.

## 17. Flush không đồng nghĩa với durability

Các thao tác sau có ý nghĩa khác nhau:

- Ghi vào ByteBuffer hoặc stream buffer chỉ cập nhật bộ đệm ứng dụng.
- flush() đẩy dữ liệu khỏi buffer của ứng dụng xuống lớp I/O bên dưới, nhưng không bảo đảm đã xuống thiết bị bền vững.
- FileChannel.force(true) yêu cầu đồng bộ nội dung file và metadata theo hợp đồng Java/provider.
- FileDescriptor.sync() cung cấp yêu cầu đồng bộ tương tự cho descriptor.
- Atomic move giúp thay tên/entry theo một thao tác nguyên tử nếu filesystem hỗ trợ, nhưng không tự đảm bảo directory metadata đã bền vững sau mất nguồn.

Chính sách force cần gắn với commit contract: force mỗi record, theo batch hoặc theo chu kỳ. Nếu caller đã nhận ACK trước khi dữ liệu đạt durability level được cam kết, crash có thể làm mất record dù ứng dụng từng báo thành công.

## 18. Kiểm tra header, version và schema

Một file có thể đủ byte nhưng không đọc được vì version format không tương thích. Reader nên kiểm tra:

1. Magic hoặc file signature.
2. Format version.
3. Header length và byte order.
4. Schema version của payload.
5. Giới hạn length và số record.
6. Checksum/header checksum.
7. Generation ID, log ID hoặc partition ID.
8. Sequence và transaction boundary.

Nếu version mới hơn mà ứng dụng không hiểu, không tự coi là corruption và không rewrite về version cũ. Có thể đó là file hợp lệ được tạo bởi phiên bản mới. Hãy trả lỗi unsupported format và yêu cầu ứng dụng tương thích hoặc migration được hỗ trợ.

## 19. Kiểm tra invariant nghiệp vụ

Checksum đúng chỉ chứng minh byte khớp checksum đã lưu, không chứng minh nội dung hợp lệ về nghiệp vụ. Ví dụ:

- Số dư tài khoản không được âm theo invariant của hệ thống.
- Hai record có cùng primary key nhưng sequence không hợp lệ.
- Manifest trỏ đến index có generation khác data segment.
- Snapshot checkpoint lớn hơn log watermark mà không có metadata compaction.
- Transaction có BEGIN nhưng không có COMMIT.
- Index entry trỏ đến record có key khác.

Sau khi parse thành công, recovery cần kiểm tra invariant quan trọng trước khi công bố state. Không phải mọi invariant đều có thể kiểm tra toàn bộ ở mỗi startup; có thể dùng checksum/page validation, audit scan định kỳ và rebuild test.

## 20. Quarantine và giữ bằng chứng

Quarantine giữ lại file hoặc vùng byte nghi vấn để điều tra. Một quy trình nên ghi nhận:

- Tên file gốc và generation.
- Kích thước và thời điểm phát hiện.
- Offset bắt đầu lỗi và lastGoodOffset.
- Loại lỗi: missing, empty, partial tail, checksum mismatch, invalid header hoặc schema.
- Bản sao quarantine và checksum của bản sao.
- Recovery action đã thực hiện.

Không ghi đè bản gốc trước khi giữ bằng chứng nếu dữ liệu quan trọng hoặc cần audit. Quarantine phải nằm trong storage có đủ dung lượng và quyền truy cập phù hợp. Nếu copy thất bại, không được báo đã bảo toàn dữ liệu.

## 21. Backup và restore

Backup cần được xác minh bằng cách đọc metadata và checksum, không chỉ kiểm tra file có tồn tại. Một backup usable phải có đủ thành phần:

- Snapshot/data files cần thiết.
- Manifest hoặc metadata generation.
- Index nếu không thể rebuild, hoặc data nguồn để rebuild.
- Sequence/checkpoint để biết replay bắt đầu ở đâu.
- Schema/version tương thích.
- Các segment log cần thiết sau snapshot watermark.

Restore cần chọn một điểm nhất quán: snapshot tại sequence S cộng log đã commit sau S đến watermark mục tiêu. Không trộn snapshot của generation này với index hoặc manifest của generation khác.

Định kỳ thực hiện restore drill trên bản sao cô lập. Một backup chưa từng được restore thử chỉ là một tập file chưa được chứng minh có thể khôi phục.

## 22. Ma trận quyết định recovery

| Kết quả inspection | Có tự khởi tạo không? | Có tự truncate không? | Hành động |
|---|---|---|---|
| MISSING, file tùy chọn | Có thể, theo schema | Không áp dụng | Ghi nhận và tạo khi được phép |
| MISSING, manifest/snapshot bắt buộc | Không | Không | Restore/rebuild từ nguồn chuẩn |
| EMPTY, schema cho phép empty | Không cần | Không | Mở như empty state hợp lệ |
| EMPTY, header bắt buộc | Không | Không | Quarantine/restore hoặc báo incomplete |
| PARTIAL tail trong append log | Không tạo file mới | Chỉ theo policy và lock | Replay valid prefix, giữ tail suspect |
| Checksum sai ở EOF | Không | Chỉ khi policy cho phép | Quarantine/strict failure |
| Corruption ở giữa | Không | Không tự động | Dừng, giữ bằng chứng, restore/rebuild |
| UNREADABLE/permission denied | Không | Không | Sửa quyền/mount/config, không đổi dữ liệu |
| Unsupported version | Không | Không | Dùng phiên bản reader phù hợp hoặc migration |

Quyết định cuối cùng phải dựa trên vai trò file và format contract. Một file log, snapshot, index và manifest không có cùng chính sách phục hồi.

## 23. Kiểm thử phân loại file

Tạo fixture cho các trường hợp:

| Fixture | Kết quả mong đợi |
|---|---|
| Path không tồn tại | MISSING |
| Parent directory không tồn tại | MISSING hoặc lỗi path theo API; không tự bootstrap nếu file bắt buộc |
| Regular file 0 byte | EMPTY, sau đó đối chiếu format |
| Directory tại vị trí file | NOT_REGULAR_FILE |
| Symlink hợp lệ | SYMBOLIC_LINK hoặc target hợp lệ theo policy |
| Broken symlink | Phân biệt link entry và target thiếu |
| Không có quyền đọc | UNREADABLE/AccessDeniedException |
| Header cuối thiếu một byte | PARTIAL_HEADER |
| Header đủ, payload thiếu | PARTIAL_PAYLOAD |
| Payload đủ, checksum thiếu | PARTIAL_CHECKSUM |
| Checksum sai ở record cuối | TAIL_CHECKSUM_SUSPECT |
| Checksum sai ở record giữa | CORRUPT |
| Magic hoặc length sai | CORRUPT |
| Sequence gap trái protocol | CORRUPT hoặc gap theo policy |
| Version không hỗ trợ | UNSUPPORTED_FORMAT |
| File thay đổi trong lúc scan | UNSTABLE, scan lại dưới snapshot/lock |

Với record nhỏ, sinh fixture bằng cách ghi một record hoàn chỉnh rồi cắt tại từng offset trong header, payload và checksum. Dùng test riêng cho append log và snapshot vì hai format có thể có semantics khác nhau đối với file rỗng.

## 24. Kiểm thử crash thực tế

Child JVM có thể dừng đột ngột sau một phần write để kiểm tra process crash và recovery logic. Tuy nhiên, kill tiến trình không xóa page cache của kernel; nó không đại diện cho OS crash hoặc mất nguồn.

Để kiểm tra durability ở mức cao hơn, dùng VM hoặc môi trường thử nghiệm có thể reset đột ngột. Kiểm thử trên filesystem/provider mục tiêu vì hành vi force, atomic move, file lock và cache có thể khác nhau.

Sau restart, xác minh:

- File được phân loại đúng.
- Chỉ valid prefix được replay.
- Record chưa commit không làm thay đổi state.
- Checkpoint không đi trước dữ liệu đã force.
- Manifest và generation khớp nhau.
- Recovery chạy lại không làm mất hoặc nhân đôi dữ liệu.
- Writer chỉ tiếp tục sau khi recovery hoàn tất.

## 25. Quan sát và vận hành

Mỗi lần recovery nên ghi nhận:

- Path hoặc logical file ID.
- Loại file: missing, empty, non-empty, non-regular hoặc symbolic link.
- File size và fileKey nếu provider cung cấp.
- Generation, format version và sequence cuối hợp lệ.
- Offset lỗi và lastGoodOffset.
- Số record đã xác minh.
- Recovery action: bootstrap, replay, quarantine, truncate, restore hoặc rebuild.
- Kết quả force/publish và lỗi phát sinh.
- Thời gian recovery.

Không ghi payload nhạy cảm vào log vận hành. Nếu lỗi missing/empty/partial xuất hiện thường xuyên, kiểm tra shutdown, force policy, writer concurrency, volume mount và dung lượng đĩa thay vì chỉ tự động sửa file.

## 26. Checklist thiết kế

Trước khi đưa recovery vào production, hãy xác nhận:

- Missing và unreadable được phân biệt bằng exception phù hợp.
- Symbolic link có policy rõ ràng.
- Empty file được đánh giá theo format contract.
- Không dùng file size làm bằng chứng duy nhất của tính toàn vẹn.
- Mọi record có framing không mơ hồ.
- Length có giới hạn trước khi cấp phát.
- Checksum bao phủ đúng byte đã đặc tả.
- Reader phân biệt partial tail với corruption ở giữa.
- lastGoodOffset chỉ tiến sau record được xác minh.
- Transaction nhiều record có lastCommittedOffset/commit marker.
- Recovery scan chạy dưới lock hoặc snapshot ổn định.
- Truncate chỉ xảy ra dưới exclusive recovery protocol.
- Corruption ở giữa được giữ lại và báo lỗi.
- Snapshot/manifest được ghi bằng temp, force và publish theo provider.
- Backup có generation, sequence và metadata đủ để restore.
- Có restore drill và crash test trên filesystem mục tiêu.

Phân biệt tệp thiếu, rỗng, hỏng và ghi dở là bước đầu tiên của recovery đáng tin cậy. Path metadata và exception cho biết filesystem đang cung cấp đối tượng nào; framing, checksum, sequence và invariant cho biết nội dung có thể tin cậy đến đâu. Missing cần kiểm tra nguồn chuẩn trước khi bootstrap, empty phải theo format contract, partial tail chỉ được sửa theo protocol append-only, còn corruption ở giữa cần dừng và giữ bằng chứng. Khi writer/reader dùng cùng lock, generation và durability rules, ứng dụng có thể phục hồi có kiểm soát mà không biến lỗi truy cập thành mất dữ liệu hoặc âm thầm bỏ qua corruption.
