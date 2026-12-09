# Sử dụng yêu cầu di chuyển nguyên tử và kiểm tra khả năng hỗ trợ

Khi lưu một tệp quan trọng, ghi đè trực tiếp lên tệp đang được sử dụng có thể để lại nội dung chỉ được ghi một phần nếu tiến trình dừng giữa chừng. Một cách phổ biến để giảm rủi ro là ghi phiên bản mới vào tệp tạm, hoàn tất và kiểm tra dữ liệu, sau đó di chuyển tệp tạm sang tên chính thức bằng `Files.move(...)` với tùy chọn `StandardCopyOption.ATOMIC_MOVE`.

Yêu cầu di chuyển nguyên tử giúp người đọc quan sát việc thay đổi tên tệp như một thao tác không bị chia nhỏ, nếu filesystem provider hỗ trợ. Tuy nhiên, API không bảo đảm mọi filesystem đều hỗ trợ; Java cũng không có một phương thức portable kiểu `supportsAtomicMove(path)` để hỏi trước. Ứng dụng cần xử lý `AtomicMoveNotSupportedException`, xác định chính sách khi không được hỗ trợ và kiểm thử trên đúng filesystem triển khai.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, thay thế an toàn là một phần của quy trình ghi bền vững bằng `Path`, `Files` và `FileChannel`. Cần phân biệt rõ ba yêu cầu: tính nguyên tử của thao tác công bố tên, độ bền của byte sau sự cố và phối hợp giữa nhiều writer. `ATOMIC_MOVE` giải quyết một phần của yêu cầu thứ nhất; nó không tự giải quyết hai yêu cầu còn lại.

## 1. Vì sao cần thay thế nguyên tử?

Giả sử ứng dụng đang có `state.json` chứa trạng thái hợp lệ. Khi cập nhật, ứng dụng mở trực tiếp tệp đó ở chế độ truncate rồi ghi nội dung mới:

```text
state.json trước khi ghi:  { "version": 10, "status": "ready" }
state.json đang ghi dở:    { "version": 11,
```

Nếu tiến trình bị dừng giữa lúc ghi, tệp chính có thể chỉ còn một phần nội dung. Lần khởi động tiếp theo không thể phân tích được trạng thái cũ hoặc mới.

Quy trình thay thế an toàn hơn tách việc chuẩn bị dữ liệu khỏi việc công bố:

```text
1. Tạo tệp tạm cạnh state.json
2. Ghi toàn bộ phiên bản mới vào tệp tạm
3. Flush/force theo yêu cầu durability
4. Kiểm tra dữ liệu tạm nếu cần
5. Di chuyển tệp tạm sang tên state.json với ATOMIC_MOVE
6. Dọn tệp tạm nếu quy trình thất bại
```

Trước bước công bố, `state.json` cũ vẫn là bản đang được tham chiếu. Khi thao tác di chuyển nguyên tử được hỗ trợ và thành công, tên chính thức chuyển sang phiên bản mới tại ranh giới của thao tác. Tệp tạm chưa được công bố có thể được nhận diện và dọn dẹp khi phục hồi.

## 2. `Files.move` và `ATOMIC_MOVE`

Java NIO cung cấp:

```java
Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
```

Trong đó:

- `source` là đường dẫn tệp đã chuẩn bị.
- `target` là tên chính thức mà reader sẽ dùng.
- `ATOMIC_MOVE` yêu cầu provider thực hiện thao tác di chuyển như một thao tác nguyên tử.

Nếu provider không thể thực hiện move nguyên tử, thao tác có thể ném `AtomicMoveNotSupportedException`. Đây là ngoại lệ cần được xử lý riêng để ứng dụng biết rằng yêu cầu nguyên tử không được đáp ứng.

Khi `ATOMIC_MOVE` được chỉ định, đặc tả Java quy định các tùy chọn khác bị bỏ qua. Nếu `target` đã tồn tại, việc thay thế hay thất bại phụ thuộc implementation. Do đó, truyền thêm `REPLACE_EXISTING` không tạo ra một bảo đảm portable rằng tệp đích hiện hữu luôn được thay thế nguyên tử. Phải kiểm tra hành vi của provider cụ thể và thiết kế chính sách cho trường hợp đích đã tồn tại.

Không dùng `Files.copy(...)` rồi xóa source để mô phỏng atomic move. Copy có thể làm target xuất hiện khi nội dung mới chỉ được ghi một phần; thao tác xóa source sau đó cũng là một thao tác riêng.

## 3. Tạo tệp tạm cùng thư mục với đích

Để tăng khả năng source và target nằm trên cùng filesystem, hãy tạo tệp tạm trong thư mục cha của target. Ví dụ:

```text
data/
  state.json
  state.json.8f3a.tmp
```

Nếu tệp tạm được tạo trong một thư mục tạm của hệ điều hành, thư mục đó có thể nằm trên volume hoặc filesystem khác. Khi đó, thao tác move có thể không hỗ trợ nguyên tử hoặc không thực hiện được.

Tạo tệp tạm bằng `Files.createTempFile(parent, prefix, suffix)` giúp tên tạm ít có khả năng xung đột. Tệp tạm nên được đặt trong thư mục do ứng dụng kiểm soát và có quyền truy cập phù hợp.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path createSiblingTemp(Path target) throws IOException {
    if (target == null || !target.isAbsolute()) {
        throw new IllegalArgumentException("target phải là đường dẫn tuyệt đối");
    }
    Path absoluteTarget = target.normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target không có thư mục cha: " + target);
    }

    Files.createDirectories(parent);
    String fileName = absoluteTarget.getFileName().toString();
    String prefix = fileName + ".";
    if (prefix.length() < 3) {
        prefix = "tmp-" + prefix;
    }
    return Files.createTempFile(parent, prefix, ".tmp");
}
```

Ví dụ này minh họa việc tạo tệp tạm cùng thư mục. Trong một ứng dụng có storage root ổn định, `target` nên được tạo từ root đã cấu hình; không nên để `toAbsolutePath()` âm thầm quyết định nơi lưu dữ liệu dựa trên working directory.

Cùng thư mục giúp tránh khác filesystem trong nhiều triển khai thông dụng, nhưng không phải bằng chứng chắc chắn rằng provider sẽ hỗ trợ atomic move. Kết quả cuối cùng vẫn phải được xử lý qua thao tác move thật.

## 4. Ghi dữ liệu tạm và yêu cầu đồng bộ

Tệp tạm cần được ghi đầy đủ trước khi công bố. Với `FileChannel`, hãy lặp đến khi buffer được ghi hết, sau đó gọi `force(true)` nếu yêu cầu durability cần yêu cầu hệ điều hành đồng bộ cả nội dung và metadata của tệp.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Ghi tệp tạm không tiến triển");
            }
        }
        channel.force(true);
    }
}
```

`force(true)` là yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của hệ điều hành và thiết bị. Nó không đồng bộ tự động entry của thư mục chứa tên tệp. Một số hệ thống cần đồng bộ thư mục sau rename để tăng khả năng giữ lại thay đổi namespace khi mất điện; Java không cung cấp một cách portable để force thư mục trên mọi nền tảng.

Đóng channel sau khi force giúp giải phóng tài nguyên. Việc đóng stream hoặc channel đơn thuần không đồng nghĩa với bảo đảm dữ liệu đã được ghi bền vững xuống thiết bị.

## 5. Ví dụ thay thế bằng ATOMIC_MOVE

Ví dụ sau chuẩn bị tệp tạm cạnh target, ghi toàn bộ byte, force tệp rồi yêu cầu atomic move:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void replace(Path target, byte[] content) throws IOException {
        if (target == null || !target.isAbsolute()) {
            throw new IllegalArgumentException("target phải là đường dẫn tuyệt đối");
        }
        Path absoluteTarget = target.normalize();
        Path parent = absoluteTarget.getParent();
        if (parent == null) {
            throw new IOException("Target không có thư mục cha: " + target);
        }

        Files.createDirectories(parent);
        String prefix = absoluteTarget.getFileName().toString() + ".";
        if (prefix.length() < 3) {
            prefix = "tmp-" + prefix;
        }
        Path temp = Files.createTempFile(parent, prefix, ".tmp");
        boolean moved = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count == 0) {
                        throw new IOException("Ghi tệp tạm không tiến triển");
                    }
                }
                channel.force(true);
            }

            try {
                Files.move(
                        temp,
                        absoluteTarget,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
                moved = true;
            } catch (AtomicMoveNotSupportedException exception) {
                throw new IOException(
                        "Filesystem không hỗ trợ atomic move cho target: " + absoluteTarget,
                        exception);
            }
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
```

Ví dụ dùng `REPLACE_EXISTING` để thể hiện ý định thay tệp cũ, nhưng theo đặc tả, khi `ATOMIC_MOVE` được dùng thì các tùy chọn khác bị bỏ qua. Vì thế, nếu target đã tồn tại, code phải được kiểm thử trên provider và hệ điều hành mục tiêu; không được suy ra rằng mọi provider sẽ thay thế target theo cùng cách. Nếu provider không thay thế target hiện hữu một cách phù hợp, cần chọn một giao thức công bố khác.

Hàm trên cố ý không fallback sang move thông thường khi atomic move không được hỗ trợ. Nếu yêu cầu của ứng dụng là reader không bao giờ nhìn thấy tệp ghi dở, dùng move không nguyên tử có thể phá vỡ hợp đồng đó. Tệp tạm sẽ được dọn trong `finally`; target cũ không bị xóa trước để thử lại.

Trong ứng dụng thực tế, hãy tránh dùng trực tiếp `toAbsolutePath()` nếu target có thể là đường dẫn tương đối do cấu hình chưa được kiểm soát. Nên truyền vào một target tuyệt đối đã được tạo từ storage root.

## 6. Có thể kiểm tra khả năng hỗ trợ trước không?

Java NIO không có phương thức chuẩn như:

```java
// Không có API portable này:
// boolean supported = Files.supportsAtomicMove(path);
```

`FileStore` có thể cung cấp thông tin về filesystem và các attribute view, nhưng không có một capability flag portable để khẳng định một cặp đường dẫn cụ thể sẽ hỗ trợ `ATOMIC_MOVE` trong mọi điều kiện.

Có ba mức kiểm tra thường được cân nhắc:

1. **Kiểm tra cấu hình và vị trí:** bảo đảm tệp tạm được tạo cùng thư mục với target, thư mục có thể ghi và storage root đúng như dự kiến. Điều này làm tăng khả năng thành công nhưng không chứng minh atomic move được hỗ trợ.
2. **Probe trong thư mục đích:** tạo hai tên tạm duy nhất trong cùng thư mục, thử `Files.move(source, target, ATOMIC_MOVE)`, sau đó dọn các tệp probe. Probe cho biết provider có thực hiện thao tác cụ thể đó tại thời điểm kiểm tra hay không; nó không bảo đảm thao tác thay thế target hiện hữu hoặc mọi lần move sau này đều thành công.
3. **Thử chính thao tác công bố:** đây là nơi ứng dụng phải bắt `AtomicMoveNotSupportedException` và quyết định tiếp tục hay báo lỗi. Đây là kiểm tra có ý nghĩa nhất đối với thao tác thực tế.

Không nên kiểm tra bằng cách move một tệp dữ liệu thật rồi move ngược lại. Probe có thể gây tác động không mong muốn nếu tiến trình khác đang truy cập, hoặc nếu lần move ngược thất bại. Nếu cần probe lúc khởi động, hãy dùng tên duy nhất trong thư mục do ứng dụng sở hữu và không chạm vào target thật.

## 7. Probe atomic move trong thư mục do ứng dụng quản lý

Ví dụ dưới đây thử di chuyển một tệp probe sang tên probe khác trong cùng thư mục. Nó không kiểm tra semantics khi target đã tồn tại:

```java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static boolean probeAtomicMove(Path directory) throws IOException {
    Files.createDirectories(directory);
    Path source = Files.createTempFile(directory, "atomic-probe-", ".src");
    Path target = directory.resolve(source.getFileName() + ".moved");

    try {
        try {
            Files.move(source, target, StandardCopyOption.ATOMIC_MOVE);
            return true;
        } catch (AtomicMoveNotSupportedException exception) {
            return false;
        }
    } finally {
        Files.deleteIfExists(source);
        Files.deleteIfExists(target);
    }
}
```

Probe phải chạy trong thư mục tạm do ứng dụng sở hữu, không dùng tên cố định và không chạy trên một target đang có dữ liệu. Kết quả `true` chỉ xác nhận thao tác probe cụ thể đã thành công. Nó không phải cam kết vĩnh viễn: filesystem có thể được mount lại, thư mục có thể chuyển volume, provider hoặc điều kiện truy cập có thể thay đổi.

Nếu yêu cầu là thay thế một target đã tồn tại, cần probe riêng trên một cặp tệp probe có cùng trạng thái target tồn tại và đúng option set, hoặc tốt hơn là kiểm thử integration trên provider thực tế. Dù vậy, thao tác thực tế vẫn phải xử lý lỗi.

## 8. Phạm vi và giới hạn của atomic move

`ATOMIC_MOVE` áp dụng cho một thao tác move đơn lẻ. Nó không tạo transaction cho nhiều tệp và không giải quyết mọi thay đổi đồng thời.

| Tình huống | Điều có thể kết luận |
|---|---|
| Tệp tạm và target cùng thư mục | Thường tránh được vấn đề khác filesystem; vẫn phải thử move thực tế |
| Source và target ở hai filesystem | Atomic move thường không thể thực hiện; provider có thể ném `AtomicMoveNotSupportedException` |
| Target chưa tồn tại | Có thể công bố source nguyên tử nếu provider hỗ trợ |
| Target đã tồn tại | Hành vi thay thế phụ thuộc provider khi dùng `ATOMIC_MOVE`; không có bảo đảm portable từ `REPLACE_EXISTING` |
| Hai writer cùng thay một target | Move nguyên tử không ngăn writer sau ghi đè kết quả writer trước |
| Cập nhật payload và sidecar | Hai move riêng không tạo transaction chung |
| Mất điện ngay sau move | Atomicity không đồng nghĩa namespace entry đã bền vững sau mất điện |
| Reader đã mở tệp cũ | Handle đang mở có thể tiếp tục tham chiếu đối tượng cũ tùy hệ điều hành; reader mở mới sẽ phân giải tên hiện tại |

Nếu cần thay thế target đã tồn tại một cách portable hơn, hãy cân nhắc thiết kế lưu phiên bản bất biến với tên generation duy nhất rồi cập nhật một manifest hoặc pointer theo một giao thức được kiểm chứng. Bản thân pointer cũng cần được công bố an toàn; nếu provider không hỗ trợ atomic move, có thể cần journal, hai slot có checksum, hoặc một storage engine khác.

## 9. Atomicity khác durability

Hai khái niệm này thường bị nhầm:

- **Atomicity:** người đọc không quan sát một thao tác namespace bị chia nhỏ. Với atomic move được hỗ trợ, thao tác đổi tên có thể được nhìn như xảy ra tại một ranh giới.
- **Durability:** sau khi ứng dụng xác nhận ghi thành công, dữ liệu và thay đổi namespace vẫn tồn tại sau sự cố hệ điều hành hoặc mất điện theo mức bảo đảm yêu cầu.

Một quy trình có thể có atomic move nhưng chưa force nội dung tệp tạm. Khi đó tên mới có thể được công bố nhưng byte chưa chắc đã được đồng bộ theo yêu cầu. Ngược lại, force tệp tạm trước khi move không tự bảo đảm directory entry mới sẽ tồn tại sau mất điện.

Với yêu cầu durability cao, trình tự khái quát thường là:

1. Ghi toàn bộ tệp tạm.
2. Gọi `FileChannel.force(true)` trên tệp tạm.
3. Thực hiện atomic move để công bố.
4. Đồng bộ metadata thư mục nếu nền tảng hỗ trợ và yêu cầu durability cần điều đó.

Java không có API portable để force thư mục trên tất cả hệ điều hành. Một số hệ thống cho phép mở thư mục như channel và gọi `force`, nhưng cách này không khả chuyển và có thể thất bại trên Windows hoặc provider khác. Hãy ghi rõ mức bảo đảm thực tế của nền tảng triển khai và kiểm thử sự cố phù hợp.

## 10. Phối hợp nhiều writer

Giả sử hai tiến trình cùng tạo nội dung mới cho `state.json`:

```text
Writer A: tạo state-A.tmp, ghi phiên bản A
Writer B: tạo state-B.tmp, ghi phiên bản B
Writer A: atomic move -> state.json
Writer B: atomic move -> state.json
```

Mỗi lần move có thể nguyên tử, nhưng kết quả cuối phụ thuộc writer nào công bố sau. `ATOMIC_MOVE` không phải compare-and-swap và không ngăn lost update.

Nếu nhiều writer có thể cập nhật cùng dữ liệu, cần một giao thức phối hợp:

- Khóa liên tiến trình qua `FileLock` và yêu cầu mọi writer tuân thủ cùng giao thức.
- Single-writer service nhận mọi yêu cầu ghi.
- Kiểm tra generation/version nền trước khi công bố để phát hiện xung đột.
- Dùng tên generation duy nhất và manifest commit có quy tắc rõ ràng.

Khóa phải bao trùm phần đọc phiên bản nền, tạo phiên bản mới và công bố nếu các bước đó tạo thành một cập nhật logic. Chỉ khóa riêng thao tác move có thể vẫn cho phép hai writer cùng dựa trên một trạng thái cũ.

## 11. Tệp tạm còn sót sau sự cố

Nếu ứng dụng dừng trước khi move, tệp `.tmp` có thể còn lại. Khi khởi động, ứng dụng có thể quét các tệp tạm trong thư mục do mình quản lý, nhưng không nên xóa mọi tệp có hậu tố `.tmp` một cách mù quáng.

Một quy tắc dọn dẹp an toàn cần:

1. Dùng prefix hoặc thư mục riêng để nhận diện tệp tạm do ứng dụng tạo.
2. Kiểm tra tệp có thuộc một writer đang hoạt động hay không, bằng khóa hoặc metadata phiên làm việc.
3. Xác minh target chính thức vẫn hợp lệ trước khi bỏ tệp tạm.
4. Giữ lại hoặc cách ly tệp tạm có thể phục hồi nếu có journal/manifest tham chiếu.
5. Chỉ xóa khi chắc chắn tệp không thuộc một giao dịch đang diễn ra.

Tệp tạm có thể đã được ghi đầy đủ nhưng chưa được công bố; hoặc có thể chỉ chứa một phần dữ liệu. Nếu định dạng có checksum và generation, có thể kiểm tra trước khi quyết định khôi phục hay xóa.

## 12. Quyền truy cập và metadata của tệp sau thay thế

Thay thế một tệp bằng một tệp tạm thường thay đổi đối tượng tệp phía dưới tên đó. Do đó, các thuộc tính gắn với tệp cũ không nhất thiết tự động được giữ lại:

- POSIX permissions hoặc ACL.
- Owner/group.
- Các thuộc tính mở rộng (extended attributes).
- Timestamp tạo/sửa đổi.
- File identity hoặc file key.

Nếu ứng dụng cần giữ quyền truy cập, hãy đặt quyền phù hợp trên tệp tạm trước khi công bố, hoặc dùng API thuộc tính phù hợp với nền tảng. Không giả định rename sẽ tự sao chép mọi metadata từ target cũ sang source mới.

Thư mục cha cũng cần quyền cho phép tạo tệp tạm và đổi tên. Một thao tác ghi tệp tạm thành công không chứng minh thao tác move sẽ thành công nếu quyền thư mục hoặc trạng thái target khác.

## 13. Kiểm thử khả năng atomic move

Kiểm thử phải chạy trên đúng filesystem và môi trường triển khai, vì một bài test trên máy phát triển không chứng minh hành vi của volume production.

Các trường hợp nên kiểm tra:

1. Move một tệp tạm sang tên mới trong cùng thư mục với `ATOMIC_MOVE`.
2. Move giữa hai thư mục trên cùng filesystem.
3. Thử source/target ở hai filesystem khác nhau nếu kiến trúc có tình huống đó.
4. Thay thế target đã tồn tại và ghi nhận hành vi provider thực tế.
5. Thư mục đích không có quyền ghi hoặc target đang được mở theo chế độ chia sẻ hạn chế.
6. Tệp tạm bị thiếu, bị xóa hoặc bị thay đổi trước move.
7. Hai writer đồng thời công bố hai generation.
8. Tiến trình dừng sau khi ghi temp, sau force, và sau move.
9. Khởi động lại và dọn tệp tạm còn sót.
10. Kiểm tra quyền/ACL của target sau thay thế.
11. Xác minh checksum và generation sau mỗi lần công bố.

Nếu yêu cầu bao gồm mất điện, cần kiểm thử trên thiết bị và filesystem mục tiêu với quy trình đồng bộ phù hợp. Dừng tiến trình Java không mô phỏng đầy đủ cache của hệ điều hành, controller lưu trữ hoặc mất nguồn.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Giả định mọi filesystem hỗ trợ `ATOMIC_MOVE` | Gặp lỗi khi triển khai trên provider khác | Bắt `AtomicMoveNotSupportedException` và có chính sách rõ ràng |
| Tạo temp trong thư mục hệ điều hành rồi move sang data volume | Source/target khác filesystem | Tạo temp trong thư mục cha của target |
| Dùng `REPLACE_EXISTING` nghĩ rằng nó luôn có hiệu lực cùng `ATOMIC_MOVE` | Hành vi target tồn tại phụ thuộc provider | Kiểm thử provider và chọn giao thức phù hợp |
| Fallback sang move thường mà không thông báo | Có thể để reader thấy target ghi dở | Fail closed hoặc dùng protocol khác có bảo đảm rõ |
| Copy rồi xóa source để mô phỏng atomic move | Nhiều trạng thái trung gian có thể lộ ra | Dùng `ATOMIC_MOVE` hoặc giao thức commit riêng |
| Cho rằng atomic move đồng nghĩa fsync | Tên mới có thể chưa bền vững sau mất điện | Force file và xử lý directory durability theo nền tảng |
| Cho rằng atomic move ngăn hai writer ghi đè | Writer sau vẫn có thể thắng | Dùng lock, generation hoặc single-writer |
| Không dọn tệp tạm sau lỗi | Rác tích tụ hoặc gây nhầm khi phục hồi | Dùng tên nhận diện và quy trình recovery |
| Không giữ quyền/ACL khi thay thế | Tệp mới có quyền khác tệp cũ | Thiết lập metadata trên temp trước khi công bố |

## 15. Checklist triển khai

- [ ] Tạo tệp tạm trong thư mục cha của target.
- [ ] Dùng tên tạm duy nhất và chỉ trong thư mục do ứng dụng quản lý.
- [ ] Ghi đủ nội dung, xử lý partial write và xác minh dữ liệu trước công bố.
- [ ] Gọi `force(true)` nếu yêu cầu durability cần đồng bộ nội dung/metadata tệp.
- [ ] Dùng `Files.move(..., ATOMIC_MOVE)` cho thao tác công bố.
- [ ] Bắt `AtomicMoveNotSupportedException` và quyết định rõ fail hay dùng protocol thay thế.
- [ ] Không giả định `REPLACE_EXISTING` được bảo đảm khi kết hợp `ATOMIC_MOVE`.
- [ ] Kiểm thử target tồn tại trên provider và hệ điều hành thực tế.
- [ ] Không fallback sang move thường nếu hợp đồng yêu cầu atomicity mà không có cảnh báo/thiết kế thay thế.
- [ ] Phân biệt atomicity, durability và concurrency control.
- [ ] Giữ quyền/ACL/metadata cần thiết trên tệp mới.
- [ ] Thiết kế dọn tệp tạm và phục hồi sau sự cố.
- [ ] Kiểm thử nhiều writer và các điểm dừng giữa quy trình.

## 16. Tự kiểm tra

1. `ATOMIC_MOVE` yêu cầu provider bảo đảm điều gì đối với một thao tác move?
2. Khi không hỗ trợ, Java ném ngoại lệ nào?
3. Vì sao tạo tệp tạm cùng thư mục với target làm tăng khả năng atomic move thành công?
4. Có API portable nào để hỏi trước `supportsAtomicMove` không? Nếu không, ứng dụng nên xác minh bằng cách nào?
5. Khi `ATOMIC_MOVE` được dùng, `REPLACE_EXISTING` có bảo đảm target hiện hữu luôn bị thay thế không?
6. Vì sao `FileChannel.force(true)` và `ATOMIC_MOVE` giải quyết hai vấn đề khác nhau?
7. Vì sao atomic move không ngăn hai writer làm mất cập nhật của nhau?
8. Sau khi thay thế, những metadata nào của tệp cũ có thể không được giữ lại?

`ATOMIC_MOVE` là một yêu cầu quan trọng khi công bố phiên bản tệp mới, nhưng chỉ có ý nghĩa khi provider thực sự hỗ trợ và ứng dụng xử lý đúng ngoại lệ. Tạo tệp tạm cùng thư mục, ghi và force nội dung, thử move thật, rồi xác minh hành vi target tồn tại trên filesystem triển khai là các bước cần thiết. Khi không thể đáp ứng atomicity, ứng dụng phải dùng một giao thức commit khác có thể phục hồi hoặc từ chối thao tác; không nên âm thầm hạ mức bảo đảm của dữ liệu.
