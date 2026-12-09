# Rủi ro khi cắt ngắn tệp cũ trước khi ghi bản mới

Khi cập nhật một tệp dữ liệu, cách viết ngắn nhất thường là mở tệp cũ ở chế độ ghi, xóa nội dung hiện tại rồi ghi nội dung mới. Cách này có vẻ hợp lý nếu lần ghi luôn hoàn tất, nhưng thao tác mở có thể **cắt ngắn tệp ngay từ đầu**. Nếu tiến trình dừng, thiết bị hết dung lượng hoặc một lỗi I/O xảy ra sau đó, phiên bản cũ đã mất trong khi phiên bản mới chưa hoàn chỉnh.

Đây là một trong những lỗi nguy hiểm nhất của lưu trữ bằng tệp: ứng dụng làm mất bản dữ liệu hợp lệ trước khi có bản thay thế hợp lệ. Việc gọi `flush()`, `close()` hoặc `FileChannel.force()` sau đó không thể khôi phục những byte cũ đã bị cắt.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ bền vững bằng tệp trong Java qua **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Khi cập nhật bản ghi, cần phân biệt ghi trực tiếp, ghi nối thêm và thay thế an toàn; xác định rõ thời điểm bản cũ có thể bị mất; đồng thời thiết kế cơ chế xác thực, backup, đồng bộ và phục hồi phù hợp.

## 1. Cắt ngắn tệp xảy ra khi nào?

Trong Java NIO, các API ghi văn bản và byte có thể cắt ngắn nội dung hiện tại theo tùy chọn mặc định hoặc tùy chọn được truyền vào. Một số ví dụ thường gặp:

| Cách mở tệp | Hành vi khi tệp đã tồn tại |
|---|---|
| `Files.newBufferedWriter(path)` không truyền tùy chọn | Mở để ghi, tạo nếu thiếu và cắt nội dung cũ |
| `Files.writeString(path, text)` không truyền tùy chọn | Tạo nếu thiếu và thay nội dung hiện có |
| `Files.write(path, bytes)` không truyền tùy chọn | Tạo nếu thiếu và thay nội dung hiện có |
| `new FileOutputStream(file)` | Cắt tệp hiện có trước khi ghi |
| `FileChannel.open(path, WRITE, TRUNCATE_EXISTING)` | Cắt tệp hiện có khi mở để ghi |
| `FileChannel.open(path, WRITE)` | Không tự cắt nội dung hiện có; vị trí ghi ban đầu ở đầu tệp |
| `Files.newOutputStream(path, APPEND)` | Ghi nối thêm vào cuối tệp theo tùy chọn mở |

Các tùy chọn cần hiểu rõ:

- **CREATE:** tạo tệp nếu chưa tồn tại; nếu đã có thì mở tệp hiện tại.
- **CREATE_NEW:** tạo tệp mới và thất bại nếu đường dẫn đã tồn tại.
- **TRUNCATE_EXISTING:** cắt kích thước tệp về 0 khi mở với quyền ghi.
- **APPEND:** ghi dữ liệu ở cuối tệp.
- **WRITE:** mở tệp để ghi.

Không nên dựa vào mặc định khi hành vi ảnh hưởng đến dữ liệu cũ. Truyền tùy chọn tường minh giúp người đọc mã thấy rõ thao tác có thể xóa nội dung hay không.

Lưu ý: bỏ `TRUNCATE_EXISTING` không tự biến thao tác ghi tại chỗ thành thay thế an toàn. Với `FileChannel` mở bằng `WRITE`, vị trí ban đầu là đầu tệp. Nếu ghi nội dung mới ngắn hơn nội dung cũ mà không cắt phần đuôi, các byte cũ ở cuối có thể còn lại. Nếu chủ động gọi `truncate()` sau khi ghi, vẫn có khoảng thời gian reader nhìn thấy dữ liệu trung gian và lỗi giữa các bước có thể làm hỏng bản chính. Tệp tạm riêng vẫn là cách phù hợp hơn khi cần bảo toàn phiên bản cũ.

## 2. Ví dụ ghi trực tiếp có nguy cơ mất dữ liệu

Đoạn mã sau thường dùng để lưu snapshot nhưng có một khoảng rủi ro lớn:

`Files.writeString` có từ Java 11. Với Java cũ hơn, `Files.newBufferedWriter` hoặc `Files.write` cũng có thể mở tệp theo chế độ tạo và cắt nội dung tương tự.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void saveDirectly(Path file, String content) throws IOException {
    Files.writeString(file, content, StandardCharsets.UTF_8);
}
~~~

Nếu `file` đã tồn tại, `Files.writeString` mặc định dùng cách mở tương đương tạo nếu thiếu, cắt nội dung hiện tại và ghi. Tệp cũ có thể bị cắt ngay khi thao tác mở được thực hiện, trước khi toàn bộ nội dung mới được ghi.

Một ví dụ khác:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

static void saveWithStream(Path file, String content) throws IOException {
    try (FileOutputStream output = new FileOutputStream(file.toFile())) {
        output.write(content.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

Constructor `FileOutputStream(File)` ở chế độ ghi mặc định cắt nội dung tệp hiện có. `try-with-resources` giúp đóng luồng, nhưng không giữ lại bản cũ nếu quá trình ghi thất bại.

Nếu mục tiêu là tạo bản ghi mới và từ chối trùng tên, hãy dùng `CREATE_NEW`. Nếu mục tiêu là thay thế bản ghi đã tồn tại, không nên mở trực tiếp tệp chính với `TRUNCATE_EXISTING` khi dữ liệu cũ cần được bảo vệ.

## 3. Các cửa sổ sự cố sau khi cắt ngắn

Giả sử tệp `account.dat` đang chứa phiên bản hợp lệ A. Ứng dụng muốn thay bằng phiên bản B và mở tệp chính với chế độ cắt ngắn.

~~~text
Trạng thái đầu:       account.dat = phiên bản A hợp lệ
Mở để ghi:            account.dat bị cắt về 0 byte
Ghi một phần:         account.dat = một phần của phiên bản B
Ghi hoàn tất:         account.dat = phiên bản B trong cache/luồng
Đồng bộ và đóng:      yêu cầu hoàn tất ghi theo API đã chọn
~~~

Nếu sự cố xảy ra ở từng giai đoạn, kết quả có thể khác nhau:

| Thời điểm lỗi | Trạng thái có thể còn lại | Hậu quả |
|---|---|---|
| Trước khi mở tệp | Phiên bản A | Không mất dữ liệu do lần cập nhật này |
| Sau khi mở và cắt ngắn, trước byte mới đầu tiên | Tệp rỗng | Phiên bản A đã mất |
| Giữa lúc ghi | Tệp chứa một phần B | Reader có thể đọc dữ liệu thiếu hoặc sai định dạng |
| Trong lúc flush hoặc close | Một phần hoặc toàn bộ dữ liệu mới chưa được xác nhận | Không thể khẳng định bản ghi hoàn chỉnh |
| Khi `force` hoặc `sync` thất bại | Trạng thái ghi chưa đạt mức đồng bộ yêu cầu | Không được xác nhận độ bền |
| Sau khi ghi xong nhưng trước bước xác minh | Có thể là B nhưng chưa được kiểm tra | Lỗi định dạng hoặc checksum có thể chưa được phát hiện |

Điểm mấu chốt là bản A bị phá hủy quá sớm. Ngay cả khi một lần ghi thông thường thường hoàn tất rất nhanh, ứng dụng vẫn phải xử lý các trường hợp tiến trình bị kill, máy mất điện, volume chuyển sang chỉ đọc, quota cạn hoặc thiết bị gặp lỗi.

## 4. Vì sao flush, close và force không cứu được bản cũ?

Ba thao tác này có vai trò khác nhau:

- **flush():** đẩy dữ liệu đang nằm trong bộ đệm của luồng Java xuống lớp bên dưới.
- **close():** kết thúc luồng và giải phóng tài nguyên; các luồng ghi có bộ đệm thường xả phần dữ liệu còn lại.
- **FileChannel.force(true)** hoặc **FileDescriptor.sync():** yêu cầu hệ điều hành đồng bộ nội dung và metadata tệp theo khả năng của provider và thiết bị.

Các thao tác trên có thể giúp hoàn tất hoặc tăng độ bền cho dữ liệu mới. Chúng không lưu lại bản cũ đã bị xóa bởi thao tác truncate. Nếu ghi B thất bại sau khi A đã bị cắt, force không thể dựng lại A.

Vì vậy, yêu cầu “dữ liệu mới được đồng bộ” và yêu cầu “bản cũ được giữ cho đến khi bản mới hợp lệ” là hai điều kiện riêng. Một quy trình thay thế an toàn phải đáp ứng cả hai khi nghiệp vụ cần.

## 5. Hậu quả đối với tính toàn vẹn và khả năng phục vụ

Việc cắt tệp trước khi ghi có thể gây nhiều hậu quả hơn một lỗi đọc:

- **Mất phiên bản hợp lệ gần nhất:** ứng dụng không còn dữ liệu để quay lui.
- **Bản ghi bị cắt cụt:** parser có thể gặp EOF giữa trường hoặc giữa bản ghi.
- **Trạng thái nửa cũ nửa mới:** nếu nhiều vùng được ghi riêng, một phần trường có thể thuộc phiên bản cũ và phần khác thuộc phiên bản mới.
- **Reader quan sát dữ liệu trung gian:** reader mở tệp trong lúc writer đang ghi có thể đọc tệp rỗng hoặc một phần nội dung.
- **Khởi động lại không xác định được trạng thái:** tệp tồn tại nhưng không rõ đó là bản ghi rỗng hợp lệ hay bản ghi bị hỏng.
- **Mất khả năng phục hồi:** nếu không có backup hoặc journal, dữ liệu cũ có thể không còn nguồn khôi phục.

Một tệp có kích thước lớn hơn 0 cũng không có nghĩa là hợp lệ. Cần xác minh header, version, độ dài payload, checksum và các bất biến nghiệp vụ trước khi chấp nhận bản ghi.

## 6. Không kiểm tra rồi mới ghi trực tiếp

Một cách viết khác thường gặp là kiểm tra tệp có tồn tại trước khi mở:

~~~java
if (Files.exists(file)) {
    Files.writeString(file, newContent, StandardCharsets.UTF_8);
}
~~~

Kiểm tra này không làm thao tác ghi an toàn hơn. `Files.writeString` vẫn cắt nội dung cũ khi mở. Ngoài ra, giữa `exists` và `writeString`, tiến trình khác có thể xóa hoặc thay thế đường dẫn. Đây là lỗi TOCTOU (time-of-check to time-of-use).

Nếu ứng dụng cần tạo mới và từ chối tên đã tồn tại, hãy dùng `CREATE_NEW`. Nếu cần cập nhật một bản ghi hiện có, hãy thực hiện quy trình thay thế có staging và kiểm soát writer. `Files.exists()` chỉ là phép quan sát tại một thời điểm, không phải khóa và không giữ nguyên trạng thái đường dẫn.

## 7. Quy trình thay thế an toàn bằng tệp tạm

Một cách phổ biến để tránh phá hủy bản cũ quá sớm là ghi bản mới vào **tệp tạm riêng**, xác minh nó, rồi mới công bố bằng thao tác di chuyển. Quy trình tổng quát:

1. Chuẩn hóa đường dẫn đích và bảo đảm thư mục cha tồn tại.
2. Tạo một tệp tạm có tên duy nhất trong **cùng thư mục** với tệp đích.
3. Ghi đầy đủ nội dung mới vào tệp tạm.
4. Xả bộ đệm của luồng nếu có, gọi `FileChannel.force(true)` khi yêu cầu độ bền cần điều đó.
5. Đóng channel và xác minh định dạng, độ dài, checksum hoặc nội dung tệp tạm.
6. Di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu provider và hệ thống tệp hỗ trợ đúng ngữ nghĩa cần thiết.
7. Chỉ xác nhận cập nhật thành công sau khi bước công bố hoàn tất.

Tệp tạm nên ở cùng thư mục vì thao tác di chuyển nguyên tử thường chỉ được hỗ trợ trong cùng một hệ thống tệp. Không mặc định thư mục tạm hệ thống (`java.io.tmpdir`) nằm cùng volume với thư mục dữ liệu.

~~~text
account.dat (phiên bản A hợp lệ)
        |
        | tạo và ghi riêng
        v
account.dat + account-<unique>.tmp (đang xây dựng B)
        |
        | ghi đủ, force, xác minh B
        v
account.dat (A) + account-<unique>.tmp (B hợp lệ)
        |
        | công bố bằng move nguyên tử đã được xác nhận hỗ trợ
        v
account.dat (phiên bản B)
~~~

Trong toàn bộ giai đoạn chuẩn bị, tệp chính A vẫn giữ nguyên. Nếu ghi hoặc xác minh B thất bại, ứng dụng có thể bỏ tệp tạm và tiếp tục dùng A.

### 7.1. Ví dụ ghi tệp tạm và yêu cầu đồng bộ

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeTempAndForce(Path temp, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}

static Path createStagedFile(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    if (absoluteTarget.getFileName() == null) {
        throw new IllegalArgumentException("Đường dẫn đích phải là tệp");
    }

    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "record-", ".tmp");
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try {
        writeTempAndForce(temp, bytes);
        // Có thể đọc lại, parse và xác minh checksum của temp tại đây.
        return temp;
    } catch (IOException | RuntimeException ex) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupFailure) {
            ex.addSuppressed(cleanupFailure);
        }
        throw ex;
    }
}
~~~

Hàm `createStagedFile` trả về đường dẫn tệp tạm đã ghi và đồng bộ; nó chưa thay thế tệp đích. Tách giai đoạn chuẩn bị khỏi giai đoạn công bố giúp caller xác minh dữ liệu trước khi thực hiện bước cuối. Caller phải dọn tệp tạm nếu quyết định không công bố.

### 7.2. Công bố bằng ATOMIC_MOVE

Khi provider hỗ trợ di chuyển nguyên tử theo yêu cầu, có thể công bố tệp tạm:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishNewFile(Path temp, Path target) throws IOException {
    Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
}
~~~

Ví dụ trên thể hiện trường hợp công bố một tên đích chưa tồn tại. Khi cần thay thế một tệp đích đã tồn tại, phải hiểu rõ hợp đồng của provider: theo đặc tả `Files.move`, khi dùng `ATOMIC_MOVE`, các tùy chọn khác bị bỏ qua và việc đích đã tồn tại được thay thế hay khiến thao tác thất bại là phụ thuộc implementation. `REPLACE_EXISTING` không biến hành vi đó thành bảo đảm di động.

Do đó:

- Kiểm thử việc thay thế đích đã tồn tại trên đúng provider và volume triển khai.
- Xử lý `AtomicMoveNotSupportedException` như một trường hợp cần chính sách rõ ràng.
- Không tự động chuyển sang copy hoặc move không nguyên tử nếu yêu cầu là bản cũ phải luôn được bảo toàn.
- Nếu provider không đáp ứng yêu cầu, giữ bản cũ và báo lỗi, hoặc chuyển sang thiết kế lưu phiên bản bất biến.

Không được nhầm **nguyên tử** với **bền vững**. `ATOMIC_MOVE` giúp người quan sát thấy thao tác đổi tên như một lần chuyển trạng thái khi được hỗ trợ; nó không tự đồng bộ nội dung tệp và không bảo đảm metadata thư mục đã bền vững sau mất điện.

## 8. Nếu không thể thay thế nguyên tử một tệp đã tồn tại

Một lựa chọn là lưu các phiên bản dữ liệu dưới tên bất biến, thay vì ghi đè một tệp duy nhất. Ví dụ:

~~~text
records/
  account-v000041.dat
  account-v000042.dat
  commit-v000041.meta
  commit-v000042.meta
~~~

Quy trình có thể là:

1. Chọn một generation mới dưới khóa writer.
2. Ghi `account-v000042.dat` bằng tên chưa tồn tại, force và xác minh nội dung.
3. Ghi metadata commit tạm, chứa generation, tên tệp và checksum.
4. Force metadata tạm, sau đó move nguyên tử sang tên commit duy nhất chưa tồn tại.
5. Khi khởi động, quét các metadata commit, kiểm tra bản dữ liệu tương ứng và chọn generation hợp lệ mới nhất.
6. Chỉ dọn các phiên bản cũ sau khi chính sách retention và backup cho phép.

Vì tên generation và commit mới chưa tồn tại, bước công bố có thể dùng thao tác move nguyên tử mà không cần thay thế một tệp đích cũ. Cách này cần quản lý generation, khóa writer, thứ tự commit và dọn rác cẩn thận, nhưng tạo được lịch sử phiên bản và giúp phục hồi khi một lần ghi bị gián đoạn.

Không chọn generation lớn nhất một cách mù quáng. Metadata commit phải trỏ đến tệp tồn tại, đúng kích thước, đúng checksum và đúng định dạng. Một generation có tệp dữ liệu nhưng chưa có commit hợp lệ chỉ là dữ liệu staging, chưa được xem là bản chính thức.

## 9. Phối hợp reader và writer

Thay thế bằng tệp tạm giúp reader tránh nhìn thấy nội dung đang được ghi dở trong tệp chính, nhưng vẫn cần quy ước đồng bộ khi nhiều luồng hoặc tiến trình cùng cập nhật.

- **Nhiều writer:** hai writer có thể cùng đọc generation cũ, cùng tạo bản mới và lần lượt công bố; writer sau có thể vô tình ghi đè thay đổi của writer trước. Dùng khóa hoặc kiểm tra generation/version trước khi commit.
- **Reader trong cùng JVM:** phối hợp bằng `ReadWriteLock` hoặc cơ chế snapshot để reader có một phiên bản nhất quán.
- **Reader ở tiến trình khác:** nếu cần bảo đảm logic đọc-sửa-ghi, mọi tiến trình phải tuân theo cùng giao thức khóa.
- **Tệp khóa:** dùng một tên khóa ổn định riêng; không xóa rồi tạo lại tệp khóa sau mỗi lần dùng vì có thể làm các tiến trình khóa các đối tượng tệp khác nhau.
- **Handle đang mở:** hành vi đổi tên/xóa tệp đang mở khác nhau theo hệ điều hành và chế độ chia sẻ; đóng tài nguyên không còn dùng và kiểm thử trên Windows, Linux, macOS.

`FileLock` có tính hợp tác: một writer không tuân theo quy ước vẫn có thể sửa dữ liệu. Khóa phải bao trọn phần đọc trạng thái hiện tại, quyết định generation, ghi và commit nếu nghiệp vụ cần tránh lost update.

## 10. Xác minh bản mới trước khi công bố

Không nên chỉ kiểm tra rằng tệp tạm tồn tại hoặc có kích thước lớn hơn 0. Tùy định dạng, cần xác minh:

- Magic number và format version đúng.
- Độ dài payload khớp với header.
- Checksum hoặc hash khớp với payload.
- Các trường bắt buộc có mặt và nằm trong giới hạn.
- Bản ghi giải mã hoặc parse được hoàn chỉnh.
- Mã định danh bên trong khớp với tên hoặc khóa bản ghi.
- Quan hệ giữa các bản ghi liên quan không bị vi phạm.

Với tệp lớn, tính checksum theo luồng thay vì nạp toàn bộ nội dung vào bộ nhớ. Nếu dùng hash để xác minh tính toàn vẹn trước khi công bố, hãy tính từ chính tệp tạm sau khi ghi và đóng writer. Checksum không xác thực nguồn gốc nếu người sửa tệp có thể sửa cả checksum; dữ liệu đến từ nguồn không đáng tin cậy cần MAC hoặc chữ ký số cùng khóa được quản lý an toàn.

## 11. Xử lý lỗi và dọn tệp tạm

Tệp tạm có thể còn lại nếu ứng dụng bị dừng trước khi công bố. Không nên xóa mọi tệp có đuôi `.tmp` trong thư mục dữ liệu vì có thể có tiến trình khác đang sử dụng hoặc tệp không thuộc ứng dụng.

Hãy định nghĩa quy ước rõ ràng:

- Tệp staging có prefix hoặc thư mục riêng của ứng dụng.
- Mỗi lần cập nhật có mã giao dịch hoặc generation.
- Chỉ writer sở hữu giao dịch mới được xóa staging của giao dịch đó.
- Khi khởi động, xác minh tệp staging trước khi quyết định tiếp tục, cách ly hoặc xóa.
- Không tự động công bố tệp tạm chỉ vì nó có vẻ mới hơn tệp chính.

Ví dụ caller dọn tệp tạm nếu ghi hoặc xác minh thất bại:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void discardStagedFile(Path temp, IOException original)
        throws IOException {
    try {
        Files.deleteIfExists(temp);
    } catch (IOException cleanupFailure) {
        original.addSuppressed(cleanupFailure);
    }
    throw original;
}
~~~

Nếu thao tác move trả về lỗi, đặc biệt trên filesystem mạng, trạng thái thực tế có thể cần được kiểm tra lại trước khi retry. Không nên lặp lại một thao tác commit một cách mù quáng: lần đầu có thể đã hoàn tất ở phía server dù client nhận lỗi do mất kết nối. Hãy dùng generation, checksum hoặc mã giao dịch để xác định bản nào đang được công bố.

## 12. Khôi phục khi ứng dụng khởi động lại

Quy trình khởi động cần phân biệt bản chính, bản backup, bản staging và bản đã commit. Một trình tự có thể áp dụng:

1. Đọc bản chính và xác thực cấu trúc, version, độ dài và checksum.
2. Nếu bản chính hợp lệ, tiếp tục sử dụng nó theo chính sách hiện hành.
3. Nếu bản chính không hợp lệ, tìm backup hoặc generation đã commit gần nhất và xác minh trước khi phục hồi.
4. Kiểm tra các tệp staging theo mã giao dịch; chỉ tiếp tục một giao dịch nếu metadata chứng minh nó đã ghi đủ và chính sách cho phép.
5. Cách ly tệp không xác định để điều tra; không xóa dữ liệu duy nhất chỉ vì parser không đọc được.
6. Ghi log trạng thái phục hồi, generation được chọn và nguyên nhân loại bỏ các ứng viên khác.

Không dùng timestamp của tệp làm bằng chứng duy nhất để chọn phiên bản mới nhất. Timestamp có thể có độ phân giải thấp, bị sao chép khi restore hoặc thay đổi khi đồng bộ giữa các hệ thống. Dùng generation tăng đơn điệu hoặc sequence number trong metadata commit.

Nếu bản chính hợp lệ và một tệp staging mới hơn cũng hợp lệ, quyết định chọn bản nào phải dựa trên trạng thái commit. Một tệp staging đã ghi xong nhưng chưa được công bố có thể chưa được nghiệp vụ xác nhận. Chỉ metadata commit hoặc giao thức tương đương mới xác định được cập nhật đã hoàn tất.

## 13. Backup và giữ bản cũ

Thay thế nguyên tử giữ bản cũ trong giai đoạn chuẩn bị, nhưng sau khi commit thành công, tệp cũ có thể không còn ở tên chính. Nếu nghiệp vụ cần rollback hoặc lưu lịch sử, phải duy trì backup hoặc các generation bất biến.

Một chính sách backup cần xác định:

- **Thời điểm:** backup trước khi cập nhật, snapshot theo chu kỳ hay lưu mọi generation.
- **Tính nhất quán:** khóa hoặc snapshot để tránh sao chép trong lúc writer đang thay đổi dữ liệu.
- **Vị trí:** bản sao trên cùng ổ không bảo vệ được khi cả thiết bị hỏng; dữ liệu quan trọng cần bản sao độc lập.
- **Xác minh:** kiểm tra checksum, kích thước và khả năng đọc lại sau khi sao lưu.
- **Retention:** số phiên bản hoặc khoảng thời gian giữ lại.
- **Phục hồi:** quy trình restore có kiểm tra, không chỉ có lệnh copy ngược.

Không nên xem một bản copy được tạo trong lúc tệp đang bị ghi trực tiếp là backup hợp lệ. Nó có thể chứa trạng thái trung gian. Nếu dùng cập nhật bằng tệp tạm và move nguyên tử, hãy lấy snapshot của bản đã commit hoặc giữ nguyên các generation bất biến.

## 14. So sánh các cách cập nhật tệp

| Cách làm | Bản cũ trong lúc ghi | Rủi ro chính | Khi phù hợp |
|---|---|---|---|
| Ghi trực tiếp với truncate | Bị xóa ngay khi mở | Tệp rỗng hoặc ghi dở nếu có lỗi | Chỉ với dữ liệu có thể tái tạo hoặc không cần giữ phiên bản cũ |
| Ghi nối thêm | Được giữ lại | Bản ghi cuối có thể bị cắt; reader cần framing | Log append-only có quy ước record và recovery |
| Ghi tệp tạm rồi move | Được giữ trong lúc chuẩn bị | Move nguyên tử và độ bền phụ thuộc provider/filesystem | Snapshot hoặc bản ghi cần thay thế an toàn |
| Lưu generation bất biến và commit manifest | Các generation cũ được giữ | Cần quản lý manifest, generation và dọn rác | Dữ liệu quan trọng, cần rollback hoặc phục hồi |
| Dùng database hoặc transactional store | Theo cơ chế giao dịch của hệ thống | Cần vận hành thành phần lưu trữ khác | Nhiều writer, truy vấn phức tạp hoặc giao dịch nhiều bản ghi |

Không có một cách làm phù hợp cho mọi ứng dụng. Quyết định phụ thuộc vào việc dữ liệu cũ có thể tái tạo hay không, mức mất dữ liệu chấp nhận được, số writer, loại filesystem và khả năng phục hồi mong muốn.

## 15. Kiểm thử các cửa sổ lỗi

Một bài kiểm thử chỉ xác nhận nội dung cuối cùng sau lần ghi thành công không đủ để chứng minh quy trình thay thế an toàn. Cần tạo lỗi tại các ranh giới quan trọng và xác nhận bản cũ vẫn dùng được cho đến khi bản mới được commit.

| Tình huống | Cách kiểm thử | Kết quả cần xác nhận |
|---|---|---|
| Lỗi trước khi tạo tệp tạm | Làm thư mục cha không thể ghi | Bản chính không đổi |
| Lỗi giữa lúc ghi tạm | Dùng writer/channel thử nghiệm phát sinh lỗi sau một phần byte | Bản chính vẫn là phiên bản cũ |
| Hết dung lượng | Dùng volume thử nghiệm có quota hoặc dung lượng giới hạn | Không cắt bản chính; lỗi được báo |
| Flush hoặc close thất bại | Dùng stream thử nghiệm có thể phát sinh IOException | Không công bố tệp tạm chưa hoàn chỉnh |
| Force thất bại | Mô phỏng lỗi đồng bộ hoặc kiểm tra nhánh xử lý lỗi | Không xác nhận mức độ bền yêu cầu |
| Xác minh thất bại | Thay đổi checksum hoặc làm sai header tệp tạm | Tệp tạm bị từ chối; bản chính giữ nguyên |
| Atomic move không hỗ trợ | Dùng provider/volume không hỗ trợ | Ứng dụng giữ bản cũ và báo lỗi theo chính sách |
| Đích đã tồn tại | Thử move nguyên tử thay thế trên từng provider hỗ trợ | Hành vi thay thế hoặc thất bại được xác nhận rõ |
| Dừng tiến trình trước commit | Kill tiến trình sau force nhưng trước move | Bản chính cũ còn hợp lệ; staging được nhận diện |
| Dừng tiến trình sau commit | Kill ngay sau move | Khởi động lại nhận diện đúng generation đã commit |
| Hai writer đồng thời | Cho hai tiến trình cập nhật cùng bản ghi | Không mất cập nhật; generation/lock được kiểm tra |
| Reader đồng thời | Đọc trong lúc writer chuẩn bị và commit | Reader nhận một phiên bản hợp lệ theo giao thức |
| Backup và restore | Khôi phục bản cũ vào thư mục thử nghiệm | Bản backup đọc được và checksum đúng |

Không nên mô phỏng mất điện bằng cách đóng ứng dụng bình thường. Dùng tiến trình thử nghiệm và môi trường có thể kiểm soát để dừng đột ngột; không thử nghiệm lỗi thiết bị trên dữ liệu thật.

## 16. Checklist thiết kế trước khi cập nhật bản ghi

- Xác định bản cũ có phải được giữ nguyên cho đến khi bản mới hợp lệ hay không.
- Kiểm tra rõ API đang dùng có `TRUNCATE_EXISTING` hoặc mặc định cắt nội dung không.
- Ghi dữ liệu mới vào tệp tạm riêng, tốt nhất cùng thư mục với đích.
- Dùng tên staging duy nhất và quyền truy cập phù hợp.
- Ghi đủ byte, flush/close đúng lớp và gọi `force(true)` nếu yêu cầu độ bền cần.
- Xác minh version, độ dài, checksum và bất biến trước khi công bố.
- Kiểm thử `ATOMIC_MOVE` trên đúng provider, đặc biệt khi đích đã tồn tại.
- Nếu không hỗ trợ ngữ nghĩa nguyên tử cần thiết, giữ bản cũ và dùng chiến lược đã thiết kế trước.
- Phối hợp nhiều writer bằng khóa hoặc kiểm tra generation.
- Quy định cách xử lý staging còn sót, lỗi không xác định và backup.
- Chỉ trả thành công sau khi bước commit hoàn tất và trạng thái được xác nhận.

## 17. Những nguyên tắc cần giữ trong mã nguồn

- Xem `TRUNCATE_EXISTING` là thao tác phá hủy nội dung cũ, không phải chi tiết mở tệp vô hại.
- Truyền tùy chọn mở tệp tường minh; không dựa vào mặc định khi dữ liệu cũ cần được giữ.
- Không ghi trực tiếp lên bản duy nhất của dữ liệu quan trọng.
- Không cho rằng `flush()`, `close()` hoặc `force()` có thể phục hồi nội dung đã bị cắt.
- Tách giai đoạn chuẩn bị dữ liệu mới khỏi giai đoạn công bố.
- Dùng tệp tạm cùng filesystem, xác minh trước khi move và xử lý lỗi dọn staging.
- Hiểu giới hạn của `ATOMIC_MOVE`, nhất là khi đích đã tồn tại và khi filesystem ở xa.
- Không fallback sang copy/ghi đè không nguyên tử nếu điều đó phá vỡ yêu cầu bảo toàn bản cũ.
- Dùng generation, checksum và metadata commit để phục hồi trạng thái không rõ ràng.
- Phối hợp reader/writer và kiểm soát lost update.
- Duy trì backup độc lập, có kiểm tra và có diễn tập restore.
- Kiểm thử các cửa sổ lỗi, không chỉ đường đi thành công.

Rủi ro lớn nhất của ghi trực tiếp là bản cũ bị xóa trước khi bản mới sẵn sàng. Thiết kế thay thế an toàn giữ dữ liệu cũ trong suốt giai đoạn chuẩn bị, xác minh dữ liệu mới trước khi công bố và có cách xác định trạng thái sau sự cố. Đây là nền tảng để tránh biến một lỗi I/O thông thường thành mất dữ liệu không thể phục hồi.
