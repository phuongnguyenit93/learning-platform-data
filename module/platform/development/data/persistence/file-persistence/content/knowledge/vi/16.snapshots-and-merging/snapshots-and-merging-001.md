# Bản chụp trạng thái (snapshot) và mục tiêu rút ngắn phục hồi

## 1. Vì sao cần snapshot?

Append-only log lưu lại các thay đổi theo thứ tự. Khi ứng dụng khởi động, nó có thể dựng lại trạng thái bằng cách đọc log từ đầu và áp dụng từng bản ghi. Cách này đơn giản và có thể phục hồi chính xác, nhưng thời gian khởi động tăng theo số lượng bản ghi phải phát lại.

Ví dụ, một dịch vụ đã ghi 80 triệu sự kiện. Nếu mỗi lần khởi động phải đọc và áp dụng toàn bộ 80 triệu sự kiện, thời gian phục hồi có thể vượt quá thời gian gián đoạn mà nghiệp vụ chấp nhận.

**Snapshot** là bản chụp của trạng thái ứng dụng tại một ranh giới log đã xác định. Thay vì phát lại từ đầu, ứng dụng nạp snapshot gần nhất rồi chỉ phát lại các bản ghi mới hơn snapshot đó.

~~~text
Log:
  1  2  3  4  5  6  7  8  9  10  11  12  13  14  15
  |--------------------|----------------------------|
                       ^
                       Snapshot đã bao gồm record 10

Phục hồi:
  Nạp snapshot tại sequence 10
  Phát lại record 11, 12, 13, 14, 15
~~~

Snapshot giúp giảm lượng công việc khi phục hồi. Nó không thay thế log, checksum, force, khóa hay backup. Log vẫn cần được giữ đủ lâu để phục hồi từ snapshot đến trạng thái hiện tại.

## 2. Phân biệt snapshot, checkpoint và backup

Các khái niệm này liên quan nhưng có mục đích khác nhau:

| Khái niệm | Vai trò |
| --- | --- |
| Snapshot | Lưu trạng thái ứng dụng tại một sequence hoặc thời điểm logic |
| Checkpoint | Ghi nhận ranh giới đã được xử lý/đồng bộ để phục hồi hoặc quản lý log |
| Backup | Bản sao độc lập dùng khi dữ liệu gốc bị mất, hỏng hoặc không thể truy cập |
| Log | Lịch sử thay đổi để replay, audit hoặc phục hồi phần sau snapshot |

Một snapshot trên cùng ổ đĩa với log không phải backup độc lập. Nếu thiết bị hỏng, cả snapshot lẫn log có thể mất cùng lúc.

Checkpoint cũng không nhất thiết chứa toàn bộ trạng thái. Nó có thể chỉ ghi sequence đã commit hoặc offset cuối đã xử lý. Snapshot thường chứa dữ liệu đủ để dựng lại trạng thái ứng dụng mà không cần replay toàn bộ lịch sử.

## 3. Sequence của snapshot là ranh giới logic quan trọng nhất

Mỗi bản ghi log nên có sequence tăng dần. Snapshot phải ghi lại lastAppliedSequence: sequence cuối cùng đã được áp dụng vào trạng thái được chụp.

Giả sử log có các record từ 1 đến 100:

- Snapshot có lastAppliedSequence = 80 nghĩa là trạng thái snapshot đã bao gồm chính xác các thay đổi đến record 80.
- Khi phục hồi, ứng dụng bắt đầu replay từ record 81.
- Không replay lại record 80 vì nó đã nằm trong snapshot.
- Không bỏ qua record 81 vì nó chưa nằm trong snapshot.

Cần phân biệt ba sequence:

| Sequence | Ý nghĩa |
| --- | --- |
| lastAppendedSequence | Record cuối đã được ghi qua channel |
| lastDurableSequence | Record cuối đã được force thành công theo chính sách |
| lastAppliedSequence | Record cuối đã được áp dụng vào trạng thái logic |

Snapshot chỉ nên chụp một trạng thái nhất quán tại một ranh giới đã commit. Với hệ thống dùng write-ahead log, trạng thái được snapshot phải tương ứng với một prefix log hợp lệ và đã được xác nhận theo hợp đồng commit.

Không được lấy sequence lớn nhất trong file rồi gắn vào snapshot nếu trạng thái thực tế chưa áp dụng đầy đủ mọi record trước sequence đó.

Với write-ahead logging, thứ tự thường là ghi record vào log, force log theo chính sách commit, rồi mới áp dụng thay đổi vào state và xác nhận thành công. Nhờ vậy, nếu process dừng sau force nhưng trước khi apply, recovery có thể replay record. Nếu kiến trúc có trạng thái speculative được áp dụng trước khi force, snapshot phải loại phần speculative và chỉ chụp committed state.

## 4. Snapshot phải đại diện cho một trạng thái nhất quán

Giả sử trạng thái ứng dụng gồm ba cấu trúc:

- Bản đồ tài khoản.
- Chỉ mục tra cứu theo khách hàng.
- Bộ đếm sequence.

Nếu snapshot sao chép từng cấu trúc vào các thời điểm khác nhau trong khi writer vẫn cập nhật, bản chụp có thể chứa tài khoản sau giao dịch nhưng chỉ mục trước giao dịch. Mỗi tệp riêng lẻ có thể đọc được, nhưng toàn bộ trạng thái không còn nhất quán.

Một snapshot hợp lệ cần có **consistent cut**: mọi thành phần phản ánh cùng một ranh giới logic.

Có một số cách tạo consistent cut:

1. Tạm dừng writer, đợi các giao dịch đang xử lý hoàn tất, chụp trạng thái và sequence dưới khóa, sau đó cho writer tiếp tục.
2. Dùng read/write lock để chặn cập nhật trong khoảng thời gian sao chép.
3. Dùng immutable state, copy-on-write hoặc MVCC để snapshot một phiên bản ổn định trong khi writer tiếp tục tạo phiên bản mới.
4. Dùng cơ chế snapshot của storage engine hoặc filesystem nếu toàn bộ dữ liệu và metadata được chụp nhất quán.

Cách đơn giản nhất thường là chặn writer trong thời gian ngắn để tạo một bản sao bất biến của trạng thái. Việc serialize bản sao đó ra tệp có thể diễn ra sau khi writer tiếp tục, miễn là bản sao không còn bị thay đổi.

Nếu state gồm nhiều cấu trúc hoặc nhiều tệp, capture phải khóa chúng như một đơn vị. Không được chụp state chính tại sequence S nhưng chụp index tại sequence S+1. Có thể lưu cùng generation ID và sequence trong metadata của từng thành phần để loader phát hiện sự lệch generation.

## 5. Chọn dữ liệu cần lưu trong snapshot

Một snapshot thường cần có:

- Schema hoặc format version.
- Snapshot generation ID.
- Sequence cuối đã áp dụng.
- Payload chứa trạng thái nghiệp vụ.
- Kích thước payload.
- Checksum hoặc digest.
- Metadata cần thiết để khôi phục index và cấu trúc dữ liệu.
- Thông tin tương thích với phiên bản ứng dụng.

Ví dụ envelope:

~~~text
+----------------------------------+
| Magic                            |
| Snapshot format version          |
| Generation ID                    |
| Last applied sequence            |
| Payload length                   |
+----------------------------------+
| Serialized application state     |
+----------------------------------+
| Checksum / digest                |
| End marker                       |
+----------------------------------+
~~~

Snapshot cần tự mô tả đủ để reader biết cách xác minh và giải mã. Không nên chỉ lưu một object Java serialization mặc định mà không có chiến lược versioning, kiểm soát class compatibility và bảo vệ dữ liệu đầu vào.

CRC32C phù hợp để phát hiện nhiều lỗi ngẫu nhiên; SHA-256 có thể dùng làm digest để kiểm tra nội dung khi copy/restore. Nếu cần phát hiện sửa đổi có chủ đích, checksum hoặc hash không khóa không đủ; dùng MAC hoặc chữ ký số và quản lý khóa tương ứng.

Nếu index có thể dựng lại từ dữ liệu chính, có thể không cần lưu index trong snapshot. Nếu index cần thiết để phục hồi nhanh, phải lưu index cùng generation và xác minh nó tương thích với sequence của snapshot.

## 6. Versioning và tương thích snapshot

Định dạng snapshot tồn tại lâu hơn một lần triển khai ứng dụng. Sau nhiều bản phát hành, cấu trúc object hoặc schema có thể thay đổi.

Cần lưu version để loader biết cách đọc:

- Version hiện tại được hỗ trợ trực tiếp.
- Version cũ có migration rõ ràng.
- Version mới hơn mà ứng dụng chưa hiểu phải bị từ chối an toàn.
- Không được bỏ qua trường bắt buộc chỉ vì loader không nhận diện.

Có thể dùng một bước migration trong bộ nhớ:

~~~text
Snapshot v1
    |
    v
Đọc và xác minh
    |
    v
Migrate v1 -> v2
    |
    v
Kiểm tra invariant
    |
    v
Khôi phục trạng thái v2
~~~

Không ghi đè snapshot gốc trong lúc migration. Hãy tạo generation mới theo định dạng mới, force và công bố thành công rồi mới xem xét retention generation cũ.

## 7. Tạo snapshot mà không chặn writer quá lâu

Nếu trạng thái nhỏ, có thể giữ khóa độc quyền trong lúc serialize toàn bộ snapshot. Cách này dễ hiểu nhưng làm writer bị chặn lâu khi dữ liệu lớn.

Với trạng thái lớn, nên tách hai giai đoạn:

1. **Capture:** dưới khóa hoặc cơ chế MVCC, tạo một phiên bản trạng thái bất biến và ghi nhận sequence S.
2. **Serialize:** ghi bản sao bất biến ra tệp tạm ngoài vùng khóa.
3. **Publish:** force tệp snapshot và công bố generation mới.
4. **Release resources:** giải phóng bản sao sau khi ghi xong.

~~~text
Writer
  |
  v
Commit record đến sequence S
  |
  v
Tạm chặn cập nhật / lấy consistent view
  |
  +----> Capture state + S
  |          |
  v          v
Tiếp tục ghi log       Serialize snapshot temp
                           |
                           v
                         force
                           |
                           v
                       publish generation
                           |
                           v
                       cập nhật manifest
~~~

Điều kiện bắt buộc: snapshot capture phải tương ứng chính xác với sequence S. Nếu writer đã áp dụng record S+1 vào một phần state trước khi capture, nhưng metadata vẫn ghi S, replay sẽ áp dụng S+1 lần nữa và có thể tạo dữ liệu trùng.

## 8. Ghi snapshot vào tệp tạm

Không ghi trực tiếp lên snapshot đang được dùng để phục hồi. Nếu tiến trình crash giữa lúc ghi, snapshot cũ có thể bị mất hoặc bị thay bằng tệp dở dang.

Hãy ghi generation mới vào tệp tạm trong cùng thư mục, force nội dung, rồi công bố bằng atomic move. Tên generation nên duy nhất và không được tái sử dụng.

Ví dụ ghi byte snapshot đã được serialize:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishSnapshotFile(Path target, byte[] encoded)
        throws IOException {

    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Không xác định được thư mục snapshot");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, ".snapshot-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            int zeroWrites = 0;

            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);

                if (written == 0) {
                    if (++zeroWrites > 16) {
                        throw new IOException("Không có tiến triển khi ghi snapshot");
                    }
                    Thread.yield();
                    continue;
                }

                zeroWrites = 0;
            }

            channel.force(true);
        }

        // target phải là tên generation mới, chưa được sử dụng.
        // Việc cấp generation và kiểm tra tên phải được điều phối bằng store lock.
        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE);
        moved = true;

        syncDirectoryIfSupported(parent);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Filesystem không hỗ trợ publish snapshot nguyên tử", e);
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}

static void syncDirectoryIfSupported(Path directory) throws IOException {
    // Cần triển khai theo hệ điều hành và filesystem mục tiêu.
}
~~~

Ví dụ giả định encoded đã chứa header, payload và checksum. Với snapshot lớn, nên serialize theo luồng vào FileChannel và tính digest tăng dần thay vì giữ toàn bộ snapshot trong heap.

force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng nền tảng. Atomic move công bố tên generation theo một bước nếu provider hỗ trợ. Việc đổi tên còn liên quan metadata thư mục; Java SE không cung cấp bảo đảm fsync thư mục portable trên mọi provider.

Nếu syncDirectoryIfSupported() thất bại sau khi move, generation mới có thể đã xuất hiện nhưng chưa được xác nhận bền vững về metadata. Caller phải báo lỗi commit và recovery phải kiểm tra manifest cùng các generation hiện có.

Ví dụ tạo thư mục cha bằng createDirectories() cũng có thể tạo thêm entry thư mục. Nếu thư mục snapshot vừa được tạo và yêu cầu durability bao gồm cả cấu trúc thư mục mới, cần đồng bộ các thư mục liên quan theo cơ chế nền tảng; force tệp snapshot không tự đồng bộ mọi thư mục cha.

## 9. Công bố snapshot bằng manifest

Không nên để reader tự chọn tệp snapshot có timestamp mới nhất. Timestamp có thể thay đổi khi copy/restore và một generation mới có thể chưa được công bố hoàn chỉnh.

Dùng manifest hoặc pointer file để xác định snapshot hiện hành:

~~~text
snapshots/
  snapshot-000041.dat
  snapshot-000042.dat
  snapshot-000043.tmp
  current.manifest
~~~

Ví dụ manifest:

~~~text
formatVersion=1
generation=42
snapshotFile=snapshot-000042.dat
lastAppliedSequence=850000
payloadChecksum=...
~~~

Quy trình publish:

1. Tạo snapshot generation mới với tên duy nhất.
2. Ghi đầy đủ payload, header, checksum và footer.
3. Gọi force(true) trên snapshot.
4. Đóng channel và atomic move sang tên generation chính thức.
5. Đồng bộ thư mục nếu nền tảng hỗ trợ và hợp đồng durability yêu cầu.
6. Ghi manifest mới vào tệp tạm.
7. Force tệp manifest tạm.
8. Atomic move để thay manifest hiện hành.
9. Đồng bộ thư mục.
10. Chỉ sau khi manifest được công bố mới xác nhận snapshot generation là hiện hành.

Manifest phải trỏ đến snapshot đã tồn tại và đã được xác minh. Không cập nhật manifest trước khi snapshot generation được ghi và force thành công.

Nếu crash sau bước 4 nhưng trước bước 8, snapshot mới có thể là orphan. Recovery vẫn dùng manifest cũ; orphan có thể được kiểm tra và dọn sau. Nếu crash sau bước 8, recovery đọc manifest mới và xác minh snapshot được trỏ tới.

Khi thay thế current.manifest, cần kiểm thử hành vi ATOMIC_MOVE trên provider thực tế. Một số provider có quy tắc riêng khi đích đã tồn tại và cách xử lý tùy chọn thay thế. Có thể dùng manifest generation bất biến và một pointer nhỏ được cập nhật theo giao thức phù hợp nền tảng.

## 10. Phục hồi từ snapshot và replay phần log còn lại

Khi khởi động, ứng dụng cần nạp snapshot đã công bố và replay phần log sau sequence snapshot.

Quy trình:

1. Lấy khóa độc quyền của kho trong lúc recovery.
2. Đọc manifest hiện hành.
3. Mở snapshot được manifest trỏ đến.
4. Kiểm tra magic, version, generation, length và checksum.
5. Khôi phục trạng thái logic và lấy lastAppliedSequence = S.
6. Tìm record log đầu tiên có sequence lớn hơn S.
7. Replay các record theo thứ tự, xác minh framing và checksum.
8. Kiểm tra sequence liên tục theo chính sách.
9. Đánh dấu ứng dụng sẵn sàng sau khi replay đến committed tail.
10. Nhả khóa và cho phép writer/reader hoạt động.

Pseudocode Java:

~~~java
Snapshot snapshot = snapshotStore.loadAndVerifyCurrent();
state.restore(snapshot.getState());

long lastApplied = snapshot.getLastAppliedSequence();

for (LogRecord record : log.readCommittedAfter(lastApplied)) {
    long expected = Math.addExact(lastApplied, 1);

    if (record.getSequence() != expected) {
        throw new IOException("Log sequence không liên tục");
    }

    state.apply(record);
    lastApplied = record.getSequence();
}
~~~

readCommittedAfter() phải chỉ trả các record hợp lệ theo framing và chính sách commit của log. Nếu log có batch commit marker, không replay một batch chưa commit.

Nếu snapshot hiện hành không hợp lệ, ứng dụng có thể thử generation trước đó nếu manifest/retention còn giữ và generation đó đã được xác minh. Nếu không có snapshot hợp lệ, có thể replay từ đầu nếu log còn đầy đủ. Không được bỏ qua checksum sai rồi tiếp tục từ record kế tiếp như thể dữ liệu vẫn nhất quán.

Chính sách fallback phải giữ đủ log từ sequence của snapshot dự phòng cộng một đến committed tail hiện tại. Giữ một snapshot cũ nhưng đã xóa mất phần log nối tiếp của nó không tạo ra đường phục hồi hợp lệ.

## 11. Ma trận trạng thái khi crash trong quá trình snapshot

| Thời điểm crash | Trạng thái có thể gặp | Cách recovery |
| --- | --- | --- |
| Trong lúc capture | Chưa có snapshot file hoàn chỉnh | Bỏ bản capture chưa công bố; dùng snapshot cũ |
| Trong lúc ghi tệp tạm | Tệp .tmp thiếu byte | Không đọc như snapshot hiện hành; dọn sau khi xác minh |
| Sau ghi nhưng trước force | Nội dung có thể chỉ ở cache | Không công bố generation |
| Sau force, trước atomic move | Tệp tạm đã được yêu cầu đồng bộ | Dùng manifest cũ; kiểm tra hoặc dọn temp |
| Sau move, trước cập nhật manifest | Có generation mới nhưng manifest cũ | Dùng generation cũ; generation mới là orphan |
| Trong lúc ghi manifest tạm | Manifest tạm có thể dở dang | Giữ manifest hiện hành cũ |
| Sau force manifest, trước move | Manifest tạm có thể bền vững nhưng chưa hiện hành | Tiếp tục dùng manifest cũ |
| Sau move manifest, trước sync thư mục | Manifest mới nhìn thấy khi chạy; độ bền tên phụ thuộc filesystem | Kiểm tra generation sau reboot |
| Sau sync thư mục thành công | Snapshot và pointer đã được yêu cầu đồng bộ | Nạp snapshot mới rồi replay log sau S |

Bảng mô tả mô hình thiết kế; hành vi thực tế phụ thuộc filesystem, thiết bị và provider. Cần thử nghiệm trên môi trường triển khai.

## 12. Chọn thời điểm tạo snapshot

Có thể tạo snapshot theo:

- Khoảng thời gian, ví dụ mỗi 15 phút.
- Số record mới kể từ snapshot trước.
- Số byte log tăng thêm.
- Ước lượng thời gian replay vượt ngân sách.
- Sự kiện vận hành như backup hoặc nâng cấp schema.
- Trước khi xóa segment log cũ.

Không nên chỉ dùng timer. Nếu tải rất cao, 15 phút có thể tạo ra hàng triệu record cần replay. Nếu tải thấp, tạo snapshot mỗi phút có thể tốn I/O mà không giảm đáng kể thời gian phục hồi.

Một chính sách kết hợp có thể là:

~~~text
Tạo snapshot khi điều kiện đầu tiên đúng:
  recordsSinceSnapshot >= MAX_RECORDS
  HOẶC bytesSinceSnapshot >= MAX_BYTES
  HOẶC estimatedReplayTime >= RECOVERY_BUDGET
  HOẶC elapsedTime >= MAX_INTERVAL
~~~

Sau khi tạo snapshot, ghi nhận sequence S và các metric liên quan. Dùng các số đo thực tế để điều chỉnh ngưỡng thay vì chọn cố định theo cảm tính.

## 13. Snapshot giúp rút ngắn thời gian phục hồi như thế nào?

Có thể mô hình hóa thời gian phục hồi gần đúng:

\[
T_{recovery} \approx T_{loadSnapshot} + N_{tail} \times T_{applyRecord} + T_{validation}
\]

Trong đó:

- T_loadSnapshot: thời gian đọc, xác minh và khôi phục snapshot.
- N_tail: số record log sau sequence snapshot.
- T_applyRecord: thời gian trung bình áp dụng một record.
- T_validation: thời gian kiểm tra sequence, checksum và invariant.

Ví dụ:

- Replay toàn bộ 50 triệu record mất 20 phút.
- Snapshot mất 30 giây để đọc và khôi phục.
- Phần log sau snapshot có 500 nghìn record, replay mất 12 giây.
- Tổng phục hồi xấp xỉ 42 giây, chưa tính các bước khởi tạo khác.

Đây chỉ là phép ước lượng. Snapshot lớn có thể tốn thời gian giải mã, cấp phát bộ nhớ hoặc dựng index. Cần đo trên dữ liệu thực và phần cứng mục tiêu.

## 14. Phân biệt RTO và RPO khi chọn chu kỳ snapshot

Snapshot chủ yếu giúp giảm thời gian phục hồi (RTO). Nó không tự quyết định lượng dữ liệu được phép mất (RPO).

- **RTO:** thời gian tối đa để dịch vụ trở lại hoạt động.
- **RPO:** khoảng dữ liệu tối đa có thể mất sau sự cố.

Nếu log được force đúng chính sách và còn tồn tại, ứng dụng có thể phục hồi mọi record đã commit sau snapshot bằng cách replay. Vì vậy, snapshot cũ hơn không đồng nghĩa mất dữ liệu; nó chỉ làm tăng lượng log phải replay.

RPO phụ thuộc vào chính sách durability, replication, backup và loại sự cố. Snapshot cadence chủ yếu ảnh hưởng độ dài phần log tail và do đó ảnh hưởng RTO.

Khi thiết kế:

1. Đặt ngân sách RTO.
2. Đo thời gian load snapshot.
3. Đo tốc độ replay trên workload đại diện.
4. Tính số record tối đa có thể replay trong ngân sách.
5. Chọn ngưỡng snapshot để tail không vượt mức đó.
6. Đảm bảo log cần thiết vẫn được giữ và force theo yêu cầu RPO.

## 15. Snapshot đầy đủ và snapshot tăng dần

**Full snapshot** lưu toàn bộ trạng thái tại sequence S. Nó dễ nạp và không phụ thuộc snapshot trước, nhưng tạo nhiều I/O và dung lượng.

**Incremental snapshot** chỉ lưu thay đổi kể từ một snapshot nền. Nó tiết kiệm dung lượng nhưng tạo chuỗi phụ thuộc:

~~~text
Full snapshot G10
       |
       v
Incremental G11
       |
       v
Incremental G12
       |
       v
Incremental G13
~~~

Khi phục hồi phải nạp full snapshot rồi áp dụng từng incremental theo đúng thứ tự. Nếu một incremental bị thiếu hoặc hỏng, các generation sau có thể không dùng được.

Một chính sách phổ biến là định kỳ tạo full snapshot, xen giữa là incremental. Metadata của incremental cần có:

- Base generation.
- Previous generation.
- Sequence bắt đầu và kết thúc.
- Checksum.
- Schema version.
- Quy tắc áp dụng delta.

Không xóa full snapshot nền khi còn incremental phụ thuộc nó. Nếu muốn retention đơn giản và thời gian phục hồi dễ dự đoán, full snapshot định kỳ thường dễ vận hành hơn.

## 16. Snapshot nhiều tệp và chỉ mục

Trạng thái ứng dụng có thể gồm nhiều tệp:

~~~text
snapshot/
  state.dat
  customer-index.dat
  account-index.dat
  metadata.dat
~~~

Nếu từng tệp được công bố riêng, reader có thể thấy state.dat của generation mới nhưng index của generation cũ. Cần công bố cả nhóm như một generation thống nhất.

Một cách là đặt mỗi generation trong thư mục riêng:

~~~text
snapshots/
  generation-000041/
    state.dat
    index.dat
    metadata.dat
  generation-000042/
    state.dat
    index.dat
    metadata.dat
  current.manifest
~~~

Ghi toàn bộ generation vào thư mục tạm, force từng tệp, xác minh checksum rồi công bố generation và cập nhật manifest. Atomic move thư mục không được hỗ trợ đồng nhất trên mọi provider; một pointer manifest tới generation bất biến thường dễ kiểm soát hơn.

Nếu index có thể dựng lại từ state.dat, có thể chỉ lưu state chính và rebuild index sau khi restore. Đổi lại, thời gian phục hồi sẽ tăng. Hãy quyết định dựa trên RTO và chi phí lưu trữ.

## 17. Khi nào có thể xóa log cũ sau snapshot?

Không xóa log chỉ vì snapshot mới vừa được ghi. Cần xác minh snapshot đã được công bố và có thể phục hồi.

Một quy trình an toàn:

1. Chụp trạng thái tại sequence S.
2. Ghi snapshot generation mới.
3. Force snapshot và công bố tên generation.
4. Cập nhật manifest trỏ đến snapshot S.
5. Force manifest và đồng bộ thư mục nếu nền tảng hỗ trợ.
6. Đọc lại snapshot và xác minh checksum.
7. Đảm bảo có fallback snapshot hoặc backup theo chính sách.
8. Chỉ sau đó mới xem xét xóa các segment log có sequence cuối không vượt quá S.
9. Cập nhật metadata retention và đồng bộ thay đổi thư mục theo yêu cầu.

Nếu cần fallback về snapshot generation trước, không xóa các segment mà generation đó cần để replay. Nếu không thể giữ đủ log cho fallback, phải xác minh backup độc lập hoặc một đường phục hồi khác trước khi loại bỏ generation/segment cũ.

Nếu crash sau khi snapshot công bố nhưng trước khi xóa log, log dư không gây mất dữ liệu; chỉ tốn thêm dung lượng. Nếu xóa log trước khi snapshot được công bố bền vững, hệ thống có thể mất cả snapshot lẫn phần log cần để dựng lại trạng thái.

Một snapshot local cũng không thay thế backup độc lập. Với dữ liệu quan trọng, cần sao chép snapshot và log cần thiết sang thiết bị hoặc miền lỗi khác.

## 18. Nhiều tiến trình và snapshot đồng thời

Nếu nhiều process có thể cập nhật cùng kho, việc capture snapshot và publish manifest phải được điều phối bằng cùng giao thức khóa với writer.

Có thể dùng:

- Một writer process và một snapshot coordinator.
- ReentrantLock trong JVM kết hợp FileLock trên lock file ổn định.
- Một sequence/epoch được cấp dưới khóa độc quyền.
- Immutable generation để reader không đọc tệp đang ghi.

Vùng tới hạn tối thiểu phải bảo đảm:

- Capture state và lastAppliedSequence thuộc cùng một consistent cut.
- Không có hai snapshot generation cùng được công bố với cùng ID.
- Manifest không bị hai process ghi đè lẫn nhau.
- Retention không xóa generation mà reader hoặc backup job còn sử dụng.

Không khóa trực tiếp snapshot generation sẽ được đổi tên. Dùng lock file riêng, ổn định. Không xóa lock file sau khi nhả khóa.

## 19. Quan sát và đo lường snapshot

Các metric cần theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| snapshot_generation | Generation hiện hành |
| snapshot_last_sequence | Sequence đã bao gồm trong snapshot |
| snapshot_duration_ms | Thời gian capture và serialize |
| snapshot_bytes | Kích thước snapshot |
| snapshot_write_errors_total | Lỗi khi tạo hoặc công bố snapshot |
| snapshot_validation_errors_total | Lỗi checksum/schema khi đọc |
| records_since_snapshot | Số record sau snapshot |
| bytes_since_snapshot | Dung lượng log sau snapshot |
| estimated_replay_seconds | Thời gian replay dự kiến |
| recovery_duration_ms | Tổng thời gian phục hồi |
| recovery_replayed_records | Số record đã replay |
| snapshot_orphans_total | Generation chưa được manifest tham chiếu |
| snapshot_fallback_total | Số lần phải dùng generation cũ |

Cảnh báo khi:

- estimated_replay_seconds vượt ngân sách RTO.
- Snapshot mới liên tục thất bại.
- snapshot_last_sequence không tiến triển trong khi log tăng.
- Manifest trỏ đến snapshot thiếu hoặc checksum sai.
- Dung lượng snapshot tăng bất thường.
- Recovery thường xuyên phải fallback generation cũ.

## 20. Kiểm thử snapshot và recovery

| Tình huống | Điều cần xác minh |
| --- | --- |
| Snapshot trạng thái rỗng | Loader khôi phục đúng trạng thái ban đầu |
| Capture trong lúc writer hoạt động | State và sequence thuộc cùng consistent cut |
| Crash khi ghi temp | Snapshot cũ vẫn dùng được |
| Crash sau force, trước move | Manifest vẫn trỏ generation cũ |
| Crash sau move, trước manifest | Generation mới là orphan; generation cũ vẫn được dùng |
| Crash trong lúc ghi manifest temp | Manifest hiện hành không bị hỏng |
| Crash sau publish manifest | Recovery xác minh snapshot mới |
| Snapshot checksum sai | Từ chối và fallback theo chính sách |
| Snapshot version cũ | Migration hoặc từ chối có kiểm soát |
| Log sau sequence snapshot | Replay bắt đầu đúng từ S+1 |
| Log có sequence thiếu/trùng | Recovery phát hiện lỗi |
| Snapshot nhiều tệp | Các thành phần cùng generation |
| Retention sau snapshot | Không xóa log trước khi snapshot được xác minh |
| Incremental thiếu base | Recovery không áp dụng delta sai |
| Restore từ backup | Có thể khôi phục trên thư mục/máy khác |

Cần có test fault injection tại các điểm ghi, force, move và cập nhật manifest. Kill process chỉ mô phỏng process crash; muốn xác minh power-loss durability cần môi trường thử nghiệm có khả năng reset VM hoặc thiết bị và filesystem mục tiêu.

## 21. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Snapshot không ghi sequence | Không biết bắt đầu replay từ đâu | Lưu lastAppliedSequence |
| Chụp state và sequence ở hai thời điểm khác nhau | Replay thiếu hoặc trùng record | Tạo consistent cut |
| Ghi đè snapshot hiện hành trực tiếp | Crash có thể làm mất cả snapshot cũ | Generation bất biến + temp + publish |
| Chọn snapshot theo timestamp | Có thể chọn generation chưa commit | Dùng manifest/pointer đã xác minh |
| Cập nhật manifest trước snapshot | Manifest trỏ đến tệp chưa sẵn sàng | Force và publish snapshot trước |
| Xóa log ngay sau khi serialize | Snapshot có thể chưa bền vững | Công bố, xác minh snapshot trước retention |
| Không version hóa snapshot | Không đọc được sau nâng cấp | Có schema version và migration |
| Snapshot chỉ chứa state chính nhưng thiếu index bắt buộc | Phục hồi không nhất quán | Lưu index cùng generation hoặc rebuild |
| Dùng snapshot local thay backup | Mất cả log và snapshot khi hỏng thiết bị | Có backup độc lập |
| Snapshot quá thường xuyên | Tăng I/O và write amplification | Đặt ngưỡng theo replay budget |
| Snapshot quá thưa | Recovery phải replay quá nhiều | Theo dõi tail và RTO |
| Incremental không giữ base | Không thể dựng lại chuỗi delta | Quản lý dependency khi retention |

## 22. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Snapshot đại diện cho sequence nào? | Có lastAppliedSequence rõ ràng |
| State và sequence có cùng consistent cut không? | Không có cập nhật nửa chừng |
| Snapshot có format version không? | Có migration hoặc từ chối an toàn |
| Payload có length và checksum không? | Phát hiện file thiếu hoặc hỏng |
| Có ghi vào tệp tạm không? | Snapshot cũ vẫn an toàn khi crash |
| Snapshot có force trước publish không? | Nội dung được yêu cầu đồng bộ |
| Có manifest/pointer không? | Reader biết generation đã commit |
| Manifest được force và công bố thế nào? | Có thứ tự commit rõ |
| Recovery bắt đầu từ S+1 không? | Không replay trùng hoặc bỏ sót |
| Log cần thiết có được giữ không? | Có thể replay đến hiện tại |
| Snapshot nhiều tệp có nhất quán không? | Tất cả thuộc cùng generation |
| Retention có chờ snapshot xác minh không? | Không xóa dữ liệu quá sớm |
| Có fallback snapshot không? | Có đường phục hồi khi generation mới hỏng |
| Có backup ngoài miền lỗi không? | Snapshot local không bị coi là backup |
| Đã đo recovery duration chưa? | Đáp ứng ngân sách RTO |
| Đã thử crash ở từng bước publish chưa? | Có bằng chứng recovery thực tế |

Snapshot là một điểm khởi đầu mới cho quá trình phục hồi. Khi nó chứa trạng thái nhất quán cùng sequence cuối đã áp dụng, được ghi và công bố theo thứ tự bền vững, ứng dụng có thể nạp snapshot rồi replay phần log còn lại thay vì xử lý toàn bộ lịch sử. Việc chọn chu kỳ snapshot nên dựa trên ngân sách RTO, tốc độ replay và chi phí tạo snapshot; RPO vẫn cần được bảo vệ bằng chính sách commit, log và backup riêng.
