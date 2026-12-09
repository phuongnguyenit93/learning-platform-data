# Thiết kế ghi bản mới vào tệp tạm cùng khu vực lưu trữ

Khi cập nhật một tệp đang chứa dữ liệu quan trọng, ghi đè trực tiếp lên tệp đích có thể để lại nội dung dở dang nếu ứng dụng dừng giữa chừng, hết dung lượng hoặc gặp lỗi I/O. Người đọc có thể thấy một phần dữ liệu cũ đã bị ghi mất và một phần dữ liệu mới chưa hoàn chỉnh. Với snapshot, cấu hình, manifest hoặc tệp trạng thái, tình huống này có thể khiến ứng dụng không khởi động được hoặc không biết phải phục hồi từ đâu.

Một mẫu phổ biến để thay thế an toàn là **ghi bản mới vào một tệp tạm trong cùng thư mục với tệp đích**, hoàn tất và đồng bộ nội dung, kiểm tra dữ liệu, rồi công bố bản mới bằng thao tác đổi tên/di chuyển nguyên tử nếu hệ thống tệp hỗ trợ. Tệp cũ tiếp tục là bản đang được tham chiếu trong khi bản mới được chuẩn bị. Khi công bố thành công, tên đích chuyển sang bản mới theo khả năng nguyên tử của provider.

Trong Java, `Path` và `Files` quản lý vị trí và thao tác tệp; `FileChannel.force()` yêu cầu đồng bộ thay đổi của tệp; `Files.createTempFile()` tạo tệp tạm; `Files.move()` với `ATOMIC_MOVE` yêu cầu di chuyển nguyên tử. Các API này giúp xây dựng quy trình, nhưng không xóa bỏ khác biệt giữa atomicity và durability, cũng không bảo đảm mọi hệ thống tệp có cùng hành vi. Bài học này giải thích thứ tự thao tác, ví dụ Java, giới hạn nền tảng và cách kiểm thử.

## 1. Vì sao cần ghi vào tệp tạm?

Giả sử `state.json` đang chứa trạng thái hợp lệ. Ứng dụng cần ghi trạng thái mới có kích thước lớn hơn. Nếu mở trực tiếp tệp với `TRUNCATE_EXISTING`, nội dung cũ bị cắt ngay khi mở. Nếu tiến trình dừng sau khi chỉ ghi được một phần, `state.json` có thể chỉ chứa JSON chưa hoàn chỉnh.

Quy trình tệp tạm tách việc tạo bản mới khỏi thời điểm công bố:

1. Tệp đích vẫn giữ nguyên nội dung cũ.
2. Ứng dụng tạo một tệp tạm riêng trong cùng thư mục.
3. Ghi toàn bộ byte mới vào tệp tạm.
4. Flush các bộ đệm ứng dụng, yêu cầu đồng bộ tệp và kiểm tra nội dung.
5. Di chuyển tệp tạm sang tên đích bằng thao tác nguyên tử nếu provider hỗ trợ.
6. Dọn tệp tạm nếu quá trình thất bại trước khi công bố.

<escape>```text
                 state.json (bản cũ)
                         |
                         | vẫn được dùng trong lúc chuẩn bị
                         |
      tạo .state-xyz.tmp |
              |          |
              v          |
      +---------------------+
      | Ghi toàn bộ bản mới |
      +---------------------+
              |
              v
      +---------------------+
      | force + kiểm tra    |
      +---------------------+
              |
              v
      +---------------------+
      | Atomic move         |
      +---------------------+
              |
              v
       state.json (bản mới)
```</escape>

Nếu lỗi xảy ra trước bước công bố, bản cũ vẫn ở tên đích; tệp tạm có thể được dọn hoặc để lại để điều tra. Nếu công bố thành công, tên đích trỏ đến bản mới theo ngữ nghĩa của thao tác move. Cách này giảm nguy cơ người đọc mở phải tệp đang được ghi dở.

## 2. Tệp tạm phải nằm cùng khu vực lưu trữ

Tệp tạm nên được tạo trong thư mục cha của tệp đích:

```java
Path target = Path.of("data", "state.json").toAbsolutePath().normalize();
Path parent = target.getParent();
Files.createDirectories(parent);
Path temp = Files.createTempFile(parent, ".state-", ".tmp");
```

Tạo tệp tạm ở cùng thư mục thường giúp hai đường dẫn nằm trên cùng hệ thống tệp hoặc cùng `FileStore`, nhờ đó provider có cơ hội thực hiện rename nguyên tử. Nếu tạo tệp trong thư mục temporary mặc định của hệ điều hành rồi di chuyển sang volume khác, thao tác có thể thất bại với lỗi khác hệ thống tệp hoặc phải dùng một quy trình copy/delete không nguyên tử.

“Cùng thư mục” là quy tắc thực tế dễ kiểm soát. Chỉ cùng ổ đĩa theo ký tự ổ trên Windows hoặc cùng một đường dẫn gốc không đủ để chứng minh hai tệp thuộc cùng mount/volume. Nếu ứng dụng dùng thư mục liên kết, mount point hoặc hệ thống tệp mạng, hãy kiểm tra hành vi trên đúng provider triển khai.

Tệp tạm cần có tên riêng, khó trùng và không thể bị đoán trước một cách dễ dàng. `Files.createTempFile` tạo tệp mới và trả về đường dẫn đã được tạo; không dùng cách tự ghép timestamp rồi mở với `CREATE` vì hai tiến trình có thể chọn cùng tên.

## 3. Thứ tự thao tác và các trạng thái

Một quy trình thay thế nên có các trạng thái dễ nhận biết:

| Trạng thái | Việc đã hoàn tất | Tệp đích |
|---|---|---|
| `OLD_PUBLISHED` | Bản cũ đang được công bố | Chứa bản cũ |
| `TEMP_CREATED` | Tệp tạm đã được tạo | Vẫn chứa bản cũ |
| `TEMP_WRITTEN` | Byte mới đã được ghi hết vào tệp tạm | Vẫn chứa bản cũ |
| `TEMP_FORCED` | Đã yêu cầu đồng bộ nội dung và metadata tệp tạm | Vẫn chứa bản cũ |
| `TEMP_VALIDATED` | Đã kiểm tra cấu trúc/checksum hoặc đọc lại được | Vẫn chứa bản cũ |
| `PUBLISHED` | Move thành công | Tên đích đã được công bố cho bản mới |
| `CLEANED` | Tệp tạm không còn tồn tại dưới tên tạm | Bản mới ở tên đích |

Việc chia trạng thái giúp xác định phải làm gì khi một bước thất bại. Ví dụ, lỗi khi ghi hoặc kiểm tra tệp tạm không được làm ứng dụng báo đã lưu thành công. Lỗi ở bước move cần được xử lý theo chính sách công bố; nếu move không thành công, không tự giả định tệp đích đã đổi.

Không xóa tệp đích trước khi move. Nếu xóa bản cũ rồi mới đổi tên tệp tạm, sẽ có khoảng thời gian không có tệp đích; sự cố ở khoảng đó làm mất cả bản cũ lẫn bản mới tại tên chuẩn.

## 4. Ghi hết dữ liệu vào tệp tạm

Khi dùng `FileChannel`, một lần gọi `write` có thể ghi ít byte hơn số byte còn lại trong `ByteBuffer`. Phải lặp cho đến khi buffer được tiêu thụ hết:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

Đoạn mã giả định `temp` đã được tạo trước đó bằng `Files.createTempFile`. Vì tệp đã tồn tại, chỉ cần mở với `WRITE` và `TRUNCATE_EXISTING`. Vòng lặp bảo đảm xử lý partial write; trường hợp không có tiến triển được xem là lỗi thay vì lặp vô hạn.

Nếu dùng `BufferedOutputStream`, `BufferedWriter` hoặc một codec streaming, cần gọi `flush()` trước khi yêu cầu đồng bộ tệp. `flush()` đẩy dữ liệu còn trong bộ đệm ứng dụng xuống stream bên dưới. Nó không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị.

Không dùng `Files.write(target, bytes)` để ghi trực tiếp vào tệp đích nếu mục tiêu là giữ bản cũ cho đến khi bản mới hoàn chỉnh. Hãy ghi byte vào đường dẫn tạm, sau đó mới công bố.

## 5. Đồng bộ nội dung tệp tạm bằng `force`

Sau khi ghi đủ byte, ứng dụng có thể gọi `FileChannel.force(true)`:

```java
try (FileChannel channel = FileChannel.open(
        temp,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(content);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }

    channel.force(true);
}
```

`force(true)` yêu cầu đồng bộ thay đổi nội dung và metadata của tệp xuống thiết bị lưu trữ theo hợp đồng của Java. `force(false)` tập trung vào nội dung; metadata không cần thiết cho việc đọc lại nội dung có thể không được đồng bộ. Với tệp mới cần được công bố, `true` thường là lựa chọn dễ hiểu hơn vì kích thước và metadata của tệp cũng liên quan đến việc đọc lại.

`force` phải được gọi sau khi mọi bộ đệm ứng dụng đã được flush và sau khi tất cả byte cần ghi đã được chuyển vào kênh. Gọi `force` trước khi flush một `BufferedOutputStream` không đồng bộ được các byte còn nằm trong buffer đó.

Java bảo đảm mức đồng bộ của `force` theo hợp đồng API trên thiết bị lưu trữ cục bộ; với thiết bị không cục bộ, không có cùng mức bảo đảm. Độ bền thực tế còn phụ thuộc hệ điều hành, hệ thống tệp, controller và thiết bị có thực hiện đúng lệnh flush hay không. Không nên diễn giải `force` như cam kết tuyệt đối trước mọi lỗi phần cứng.

## 6. Kiểm tra bản mới trước khi công bố

Sau khi ghi và đồng bộ, có thể xác minh tệp tạm trước khi thay thế bản cũ. Các bước kiểm tra tùy định dạng:

- Kiểm tra kích thước tối thiểu/tối đa.
- Đọc header, magic bytes và `formatVersion`.
- Kiểm tra length-prefix và số lượng bản ghi.
- Tính checksum hoặc hash trên đúng vùng byte đã quy định.
- Giải mã lại bằng codec và kiểm tra bất biến nghiệp vụ.
- So sánh sequence hoặc revision với trạng thái mà thao tác cập nhật dự kiến thay thế.

Ví dụ, nếu ứng dụng ghi snapshot JSON, có thể đọc lại tệp tạm bằng parser và xác minh trường `formatVersion`, sequence và các trường bắt buộc. Với tệp nhị phân, có thể đọc header, kiểm tra checksum rồi thử giải mã. Việc kiểm tra này không thay thế `force`; nó xác minh nội dung logic trước khi công bố.

Nếu kiểm tra thất bại, giữ tệp đích cũ và không move tệp tạm sang tên chuẩn. Có thể xóa tệp tạm hoặc chuyển nó sang khu vực quarantine theo chính sách điều tra, nhưng không được để một tệp lỗi xuất hiện dưới tên mà ứng dụng coi là trạng thái hiện hành.

## 7. Công bố bằng `ATOMIC_MOVE`

Sau khi tệp tạm đã ghi đủ, đồng bộ và kiểm tra, ứng dụng có thể dùng:

```java
Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
```

`ATOMIC_MOVE` yêu cầu thao tác di chuyển được thực hiện nguyên tử theo hợp đồng của provider. Nếu provider không hỗ trợ, Java có thể ném `AtomicMoveNotSupportedException`. Khi yêu cầu công bố nguyên tử là bắt buộc, hãy coi lỗi này là lỗi lưu trữ và giữ nguyên bản cũ; không tự động chuyển sang copy rồi delete mà vẫn báo thành công như thể có atomicity.

Có một chi tiết quan trọng trong hợp đồng `Files.move`: khi có `ATOMIC_MOVE`, các tùy chọn khác bị bỏ qua. Nếu tệp đích đã tồn tại, việc thay thế hay thất bại là hành vi phụ thuộc implementation. Vì vậy, kết hợp `ATOMIC_MOVE` với `REPLACE_EXISTING` không tạo ra một bảo đảm thay thế nguyên tử portable trên mọi provider. Hãy kiểm thử đúng hệ điều hành và hệ thống tệp đích, hoặc thiết kế cơ chế công bố bằng manifest/generation nếu cần bảo đảm đa nền tảng chặt chẽ hơn.

Không được âm thầm bắt `AtomicMoveNotSupportedException` rồi gọi `Files.move` không có `ATOMIC_MOVE` nếu yêu cầu nghiệp vụ là người đọc chỉ được thấy bản cũ hoặc bản mới hoàn chỉnh. Move thường có thể được triển khai bằng nhiều thao tác hoặc không có cùng bảo đảm quan sát.

## 8. Ví dụ quy trình thay thế an toàn

Ví dụ sau minh họa việc tạo tệp tạm trong cùng thư mục, ghi hết byte, gọi `force(true)` rồi yêu cầu atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceAtomically(Path target, byte[] content)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    String prefix = "." + absolute.getFileName() + "-";
    Path temp = Files.createTempFile(parent, prefix, ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            channel.force(true);
        }

        // Có thể đọc lại và xác minh temp tại đây trước khi công bố.
        try {
            Files.move(temp, absolute, StandardCopyOption.ATOMIC_MOVE);
            published = true;
        } catch (AtomicMoveNotSupportedException error) {
            throw new IOException(
                    "Atomic replacement is not supported by this file store",
                    error);
        }
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Đoạn mã cố ý không thêm `REPLACE_EXISTING` vào lời gọi move. Theo hợp đồng Java, khi `ATOMIC_MOVE` được chỉ định, các tùy chọn khác bị bỏ qua và hành vi khi đích đã tồn tại phụ thuộc provider. Nếu ứng dụng cần thay thế một đích đang tồn tại, phải xác minh provider cụ thể hỗ trợ hành vi đó; nếu không, hãy chọn giao thức công bố khác.

Trong production, khối `finally` cần được thiết kế để lỗi cleanup không che mất lỗi chính. Có thể bắt lỗi chính, thử `deleteIfExists`, thêm lỗi cleanup bằng `addSuppressed`, rồi ném lại lỗi chính. Cũng cần quyết định cách xử lý tệp tạm nếu tiến trình bị kill hoặc máy mất điện vì `finally` sẽ không chạy trong các tình huống đó.

Ví dụ giả định `content` đã được mã hóa và kiểm tra giới hạn trước khi gọi. Với payload lớn, nên dùng streaming writer để không giữ toàn bộ nội dung trong một `byte[]`, nhưng vẫn phải flush và force đúng thứ tự.

## 9. Atomicity khác durability

Hai khái niệm này giải quyết hai loại vấn đề khác nhau:

| Khái niệm | Câu hỏi | Cơ chế liên quan |
|---|---|---|
| Atomicity | Người đọc có thể thấy trạng thái trung gian của thao tác công bố không? | Atomic rename/move theo provider |
| Durability | Sau khi báo thành công, dữ liệu có còn sau sự cố hệ thống không? | Flush, `force`, đồng bộ metadata thư mục và khả năng của thiết bị |
| Consistency | Bản mới có thỏa schema và bất biến nghiệp vụ không? | Validate, checksum, version, transaction protocol |
| Isolation | Hai writer có ghi đè hoặc công bố lẫn nhau không? | Khóa, compare-and-set, generation/manifest |

Atomic move có thể giúp người mở tệp theo tên đích thấy tên đó chuyển từ bản cũ sang bản mới mà không quan sát một tệp đang được copy từng phần. Nhưng atomicity không tự bảo đảm dữ liệu đã bền vững qua mất điện.

Ngược lại, `force(true)` trên tệp tạm yêu cầu đồng bộ nội dung và metadata tệp, nhưng không tự làm thao tác đổi tên trở thành nguyên tử. Một quy trình an toàn thường cần cả hai: ghi và force bản mới trước, sau đó công bố bằng atomic move.

## 10. Metadata của thư mục và giới hạn Java đa nền tảng

Tạo tệp tạm, đổi tên hoặc xóa tệp đều làm thay đổi metadata thư mục. `FileChannel.force(true)` trên tệp đồng bộ nội dung và metadata của chính tệp đó; nó không đồng bộ mục thư mục chứa tên tệp. Sau mất điện, một số hệ thống có thể cần thao tác đồng bộ thư mục để bảo đảm thay đổi tên được lưu bền vững.

Java NIO không cung cấp API di động, đồng nhất để `fsync` một thư mục trên mọi hệ điều hành. Một số nền tảng cho phép mở directory channel và force theo cách riêng; nền tảng khác từ chối hoặc có ngữ nghĩa khác. Nếu yêu cầu durability sau mất điện bao gồm cả tên tệp mới, cần xác định cơ chế dành riêng cho nền tảng và kiểm thử trên đúng hệ thống tệp.

Không nên tuyên bố “đã bền vững tuyệt đối” chỉ vì `force(true)` và `ATOMIC_MOVE` đã trả về. Mức cam kết phải nêu rõ giả định về hệ điều hành, provider, filesystem, thiết bị và controller.

## 11. Metadata và quyền truy cập của tệp mới

Khi thay thế một tệp bằng cách tạo tệp mới rồi move, đối tượng tệp đích sau công bố có thể mang metadata của tệp tạm. Không nên giả định quyền truy cập, owner, group, ACL, timestamp hoặc extended attributes của tệp cũ tự động được giữ lại.

Nếu ứng dụng yêu cầu quyền cụ thể:

1. Xác định quyền mong muốn cho tệp mới.
2. Đặt quyền trên tệp tạm trước khi công bố, bằng API phù hợp với hệ điều hành.
3. Nếu cần giữ ACL hoặc owner, đọc và áp dụng theo chính sách bảo mật rõ ràng.
4. Kiểm tra quyền sau khi move trong môi trường triển khai.

Không sao chép mù toàn bộ quyền của tệp cũ nếu quyền đó đã lỗi thời hoặc quá rộng. Quyền truy cập là chính sách bảo mật, cần được xác định theo loại dữ liệu và tài khoản chạy ứng dụng.

## 12. Nhiều writer và khóa liên tiến trình

Atomic move không ngăn hai tiến trình cùng ghi một tệp. Giả sử cả hai cùng đọc revision 10. Tiến trình A tạo bản mới từ revision 10 và công bố revision 11. Tiến trình B cũng tạo bản mới từ revision 10 rồi công bố sau đó. Nếu B thắng cuối cùng, thay đổi của A có thể bị mất dù cả hai lần move đều nguyên tử.

Vì vậy, thao tác đọc-sửa-ghi cần một cơ chế điều phối:

- Khóa trong JVM nếu chỉ có một tiến trình nhưng nhiều thread.
- `FileLock` trên một tệp khóa ổn định nếu nhiều tiến trình cùng tuân thủ giao thức.
- Revision hoặc generation để phát hiện bản mới đã thay đổi kể từ lúc đọc.
- Một writer chuyên trách nhận yêu cầu qua hàng đợi nếu muốn tuần tự hóa toàn bộ cập nhật.

Nếu dùng `FileLock`, nên khóa một tệp khóa riêng có tên ổn định, không khóa chính tệp đích sẽ bị thay thế. Khi đổi tên tệp đích, handle hoặc inode cũ có thể không còn đại diện cho tên hiện tại trên một số hệ điều hành. Tệp khóa riêng tránh việc thay thế đối tượng đang được dùng làm điểm đồng bộ.

Khóa cần bao trùm toàn bộ giao dịch đọc trạng thái hiện tại, tính bản mới và công bố. Chỉ khóa lúc move không ngăn được hai writer cùng tạo bản mới từ một trạng thái cũ. `FileLock` có thể mang tính advisory và có giới hạn phụ thuộc hệ thống tệp; mọi writer phải tuân thủ cùng giao thức.

## 13. Đọc đồng thời trong lúc thay thế

Với provider hỗ trợ atomic move, người đọc mở tệp theo tên đích trước hoặc sau thời điểm công bố có thể nhận bản cũ hoặc bản mới. Điều này hữu ích khi reader chỉ đọc snapshot và không sửa trực tiếp tệp.

Tuy nhiên, hành vi của handle đã mở và khả năng thay thế khi file đang được mở phụ thuộc hệ điều hành. Trên một số nền tảng, tệp đang được mở có thể hạn chế thao tác move/delete; trên nền tảng khác, reader đang giữ handle có thể tiếp tục đọc đối tượng cũ trong khi lần mở mới nhận bản mới. Cần kiểm thử trên Windows, Linux hoặc hệ thống tệp thực tế của ứng dụng.

Nếu reader cần một snapshot nhất quán, hãy mở tệp một lần và đọc qua cùng handle, hoặc dùng generation/manifest để xác định chính xác phiên bản cần đọc. Không đọc header từ một lần mở rồi mở lại đường dẫn để đọc payload, vì tệp có thể đã được thay thế giữa hai lần mở.

## 14. Khôi phục và dọn tệp tạm mồ côi

Nếu tiến trình bị kill hoặc máy mất điện, khối `finally` không chạy. Tệp tạm có thể còn lại trong thư mục. Khi khởi động, ứng dụng có thể cần dọn các tệp tạm cũ, nhưng phải làm theo quy tắc chặt chẽ:

- Dùng prefix/suffix riêng cho tệp tạm của ứng dụng.
- Chỉ quét thư mục lưu trữ đã được xác định, không quét rộng toàn bộ ổ đĩa.
- Không xóa tệp mới tạo bởi một writer đang hoạt động.
- Dùng khóa hoặc metadata tiến trình để xác định tệp còn được sử dụng.
- Chỉ dọn tệp vượt quá thời hạn an toàn đã cấu hình.
- Ghi log số lượng và lỗi cleanup để vận hành có thể theo dõi.

Không được coi tệp tạm là bản mới hợp lệ chỉ vì nó có kích thước lớn hoặc timestamp gần đây. Nếu không có manifest/commit marker xác nhận, tệp tạm có thể mới chỉ được ghi một phần. Quy tắc đơn giản thường là chỉ tệp tại tên chuẩn được coi là bản đã công bố; tệp tạm mồ côi được giữ để điều tra hoặc xóa sau khi xác minh không còn writer sử dụng.

Nếu cần phục hồi bản mới sau khi move đã hoàn tất nhưng tiến trình chưa kịp ghi trạng thái xác nhận, ứng dụng có thể kiểm tra tên đích, version, sequence và checksum khi khởi động. Giao thức nên xác định rõ nguồn sự thật: tên đích, manifest, journal hoặc generation. Không tự chọn tệp tạm mới nhất theo timestamp nếu chưa có quy tắc commit.

## 15. Giữ lịch sử phiên bản khi cần rollback

Ghi tệp tạm rồi thay thế đích thường chỉ giữ bản mới tại tên chuẩn. Nếu cần rollback hoặc giữ nhiều snapshot, hãy dùng tên generation bất biến và một manifest nhỏ chỉ ra phiên bản hiện hành:

```text
store/
├── snapshots/
│   ├── state-000120.dat
│   ├── state-000121.dat
│   └── state-000122.dat
└── CURRENT
```

Ứng dụng ghi snapshot mới vào tên generation chưa dùng, force và kiểm tra nó, sau đó ghi tệp `CURRENT.tmp` trỏ đến generation mới và công bố `CURRENT` bằng quy trình thay thế an toàn. Nếu manifest cũ vẫn còn, reader tiếp tục dùng generation cũ. Khi manifest mới được công bố, reader mới chuyển sang generation mới.

Thiết kế này cần quy tắc giữ snapshot cũ, dọn generation không còn được tham chiếu và phục hồi nếu manifest lỗi. Nó phù hợp khi cần rollback hoặc reader dài hạn. Với một tệp cấu hình nhỏ chỉ cần bản hiện hành, việc quản lý nhiều generation có thể quá phức tạp.

## 16. Tạo tệp tạm an toàn và tránh path traversal

Đường dẫn đích nên được kiểm soát bởi ứng dụng. Không nối trực tiếp tên tệp do người dùng nhập vào thư mục lưu trữ mà không kiểm tra. Chuẩn hóa đường dẫn và xác minh nó nằm trong root dự kiến:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path target = root.resolve(userProvidedName).normalize();

if (!target.startsWith(root)) {
    throw new SecurityException("Target is outside the storage root");
}
```

Kiểm tra này giúp chặn các chuỗi `../` đơn giản nhưng không giải quyết mọi tấn công qua symbolic link hoặc thay đổi thư mục đồng thời. Nếu thư mục lưu trữ có thể bị người dùng khác sửa, cần kiểm soát quyền thư mục, hạn chế symbolic link và dùng biện pháp đặc thù nền tảng phù hợp.

Tạo tệp tạm bằng `Files.createTempFile(parent, prefix, suffix)` giúp tránh trùng tên và thao tác kiểm tra-tạo không an toàn. Không tạo tệp tạm trong thư mục do người dùng không tin cậy kiểm soát nếu họ có thể thay thế hoặc đọc nội dung tạm trước khi công bố.

## 17. Kiểm thử từng điểm lỗi

Một quy trình ghi thay thế cần kiểm thử cả thành công và thất bại. Có thể tiêm lỗi tại từng giai đoạn để xác minh tệp đích và tệp tạm ở trạng thái dự kiến.

| Điểm lỗi mô phỏng | Kết quả cần xác minh |
|---|---|
| Không tạo được thư mục hoặc tệp tạm | Tệp đích cũ không thay đổi |
| Ghi tệp tạm thất bại giữa chừng | Tệp đích cũ còn nguyên; tệp tạm được cleanup hoặc ghi nhận |
| `force(true)` thất bại | Không công bố bản mới |
| Kiểm tra checksum/schema thất bại | Tệp đích cũ còn nguyên |
| Provider không hỗ trợ `ATOMIC_MOVE` | Báo lỗi rõ; không âm thầm hạ cấp nếu atomicity là yêu cầu |
| Move thất bại do quyền hoặc tệp đang mở | Không báo thành công; giữ trạng thái cũ theo provider |
| Cleanup tệp tạm thất bại | Lỗi cleanup được ghi nhận, không che mất lỗi chính |
| Hai writer đồng thời | Khóa/revision ngăn mất cập nhật |
| Reader mở trước và sau công bố | Mỗi reader đọc một phiên bản nhất quán theo giao thức |
| Dừng tiến trình trước move | Tên đích vẫn trỏ bản cũ; tệp tạm được xử lý khi khởi động |
| Dừng sau move | Khởi động lại nhận diện bản mới bằng version/sequence/checksum |

Giết tiến trình không tương đương mất điện. Kernel vẫn có thể tiếp tục ghi dữ liệu trong page cache sau khi tiến trình dừng. Kiểm thử độ bền trước mất điện cần môi trường và phương pháp kiểm thử phù hợp với phần cứng/hệ thống tệp mục tiêu.

## 18. Quan sát và vận hành

Trong môi trường thật, nên ghi nhận các thông tin sau cho mỗi lần thay thế:

- ID giao dịch hoặc generation mới.
- Tên tệp tạm và tên đích ở dạng đã chuẩn hóa, tránh ghi nội dung nhạy cảm.
- Kích thước byte và thời gian ghi.
- Thời gian `force` và thời gian move.
- Kết quả kiểm tra checksum/schema.
- Provider có hỗ trợ atomic move hay không.
- Lỗi cleanup và số tệp tạm mồ côi.

Không log toàn bộ payload nếu dữ liệu có thể chứa thông tin nhạy cảm. Log nên đủ để truy vết một lần thay thế nhưng không làm lộ dữ liệu hoặc bí mật.

Nếu `force` thường xuyên chậm, có thể cần xem lại kích thước batch, thiết bị lưu trữ hoặc tần suất snapshot. Không nên bỏ `force` chỉ để giảm độ trễ nếu ứng dụng đã cam kết dữ liệu bền vững trước khi phản hồi thành công.

## 19. Checklist triển khai

Trước khi dùng quy trình ghi tệp tạm, hãy xác nhận:

- Tệp tạm được tạo trong cùng thư mục/khu vực lưu trữ với đích.
- Tên tạm được tạo duy nhất bằng API an toàn.
- Bản cũ không bị truncate hoặc xóa trong lúc chuẩn bị bản mới.
- Ghi được lặp cho đến khi toàn bộ buffer đã được tiêu thụ.
- Bộ đệm ứng dụng được flush trước khi đồng bộ.
- `force(true)` được gọi khi mức durability yêu cầu.
- Nội dung tạm được kiểm tra schema, version và checksum trước khi công bố.
- `ATOMIC_MOVE` được hỗ trợ trên provider mục tiêu và hành vi khi đích tồn tại đã được xác minh.
- Lỗi atomic move không bị hạ cấp âm thầm nếu atomicity là yêu cầu bắt buộc.
- Quyền, ACL và metadata của tệp mới được đặt theo chính sách.
- Nhiều writer được điều phối bằng khóa hoặc revision/generation.
- Reader dùng một snapshot nhất quán và không mở lại đường dẫn giữa chừng.
- Tệp tạm mồ côi có quy tắc cleanup an toàn.
- Yêu cầu đồng bộ thư mục và giới hạn durability của nền tảng đã được đánh giá.
- Có kiểm thử lỗi tại từng bước và kiểm thử trên hệ điều hành/hệ thống tệp triển khai.

Ghi bản mới vào tệp tạm cùng khu vực lưu trữ tạo ra một ranh giới rõ giữa chuẩn bị dữ liệu và công bố dữ liệu. Khi tệp tạm được ghi đủ, đồng bộ, kiểm tra và thay thế bằng thao tác nguyên tử được provider hỗ trợ, ứng dụng giảm đáng kể nguy cơ để lộ nội dung dở dang. Để bảo vệ dữ liệu sau sự cố, vẫn phải xử lý riêng durability, metadata thư mục, writer đồng thời, quyền tệp và phục hồi tệp tạm; không một lời gọi `move` đơn lẻ nào giải quyết tất cả các vấn đề đó.
