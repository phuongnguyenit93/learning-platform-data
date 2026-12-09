# Phân biệt đồng bộ nội dung và đồng bộ siêu dữ liệu

Khi một ứng dụng Java ghi dữ liệu vào tệp, lời gọi ghi hoàn tất chưa có nghĩa dữ liệu đã nằm bền vững trên thiết bị lưu trữ. Byte có thể vẫn nằm trong buffer của Java, trong page cache của hệ điều hành hoặc trong cache của bộ điều khiển thiết bị. Khi máy mất điện hoặc hệ thống gặp sự cố, các lớp đệm này có thể chưa kịp ghi dữ liệu xuống nơi lưu trữ ổn định.

Để thiết kế lưu trữ bền vững, cần phân biệt **đẩy dữ liệu khỏi buffer của ứng dụng**, **đồng bộ nội dung tệp**, **đồng bộ metadata của tệp** và **đồng bộ metadata của thư mục**. Đây là các bước khác nhau, có phạm vi bảo đảm khác nhau. Đặc biệt, `flush()` của một stream không tương đương `FileChannel.force(true)`, và `force(true)` trên tệp cũng không tự bảo đảm thao tác đổi tên trong thư mục đã bền vững sau mất điện.

Bài này giải thích cách các lớp đó phối hợp, cách chọn `force(false)` hoặc `force(true)`, thứ tự an toàn khi ghi tệp tạm rồi đổi tên, và những giới hạn cần kiểm thử trên hệ điều hành, hệ thống tệp và thiết bị triển khai.

## 1. Dữ liệu đi qua những lớp đệm nào?

Một lần ghi dữ liệu có thể đi qua chuỗi lớp khái quát sau:

```mermaid
flowchart TD
    A[Ứng dụng: String / byte[] / ByteBuffer] --> B[Buffer của Java]
    B --> C[API I/O và system call]
    C --> D[Page cache của hệ điều hành]
    D --> E[Filesystem và journal]
    E --> F[Driver / controller cache]
    F --> G[Thiết bị lưu trữ ổn định]
```

Khi `OutputStream.write()` hoặc `FileChannel.write()` trả về, dữ liệu đã được chuyển qua API tương ứng. Điều đó không tự chứng minh rằng thiết bị lưu trữ đã hoàn tất việc ghi. Hệ điều hành có thể trì hoãn I/O để gom nhiều lần ghi, sắp xếp thứ tự hoặc tối ưu hiệu năng.

Các lớp cần phân biệt:

| Lớp | Ví dụ | Điều gì được bảo đảm khi thao tác hoàn tất? |
|---|---|---|
| Buffer ứng dụng | `BufferedOutputStream`, `BufferedWriter`, `ByteBuffer` | Dữ liệu đã được xử lý theo trạng thái buffer của API; có thể vẫn còn trong buffer nếu chưa flush/flip/ghi hết |
| API I/O | `OutputStream.write`, `FileChannel.write` | Byte đã được chuyển qua lời gọi I/O; không mặc nhiên có nghĩa đã bền vững trên thiết bị |
| Page cache | Cache trang của hệ điều hành | Dữ liệu có thể được hệ điều hành giữ để ghi xuống sau |
| Filesystem metadata/journal | Kích thước tệp, directory entry, journal | Có thể được cập nhật theo chính sách ghi trễ và thứ tự của filesystem |
| Cache thiết bị | Cache của ổ đĩa hoặc controller | Dữ liệu có thể chưa nằm trong vùng lưu trữ không mất khi mất điện |
| Thiết bị ổn định | SSD/HDD với cơ chế flush phù hợp | Mức bền vững cuối cùng phụ thuộc thiết bị, firmware, controller và cấu hình nguồn điện |

Vì vậy, câu “đã ghi xong” cần được làm rõ: đã ghi hết byte vào buffer, đã chuyển byte qua API, đã yêu cầu đồng bộ tệp hay đã hoàn tất giao thức commit theo mục tiêu bảo vệ sau sự cố?

## 2. `flush()` không đồng nghĩa với đồng bộ xuống thiết bị

`flush()` thường có nhiệm vụ đẩy dữ liệu đang nằm trong buffer của lớp Java xuống stream hoặc writer bên dưới. Ví dụ, `BufferedOutputStream.flush()` chuyển byte trong buffer của nó sang `OutputStream` nền. `BufferedWriter.flush()` đẩy ký tự đã buffer qua encoder và writer bên dưới.

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndFlush(Path path, byte[] bytes) throws IOException {
    try (var output = new BufferedOutputStream(
            new FileOutputStream(path.toFile()))) {
        output.write(bytes);
        output.flush();
    }
}
```

Đoạn mã trên bảo đảm buffer của `BufferedOutputStream` được đẩy xuống `FileOutputStream`. Nó không yêu cầu hệ điều hành đồng bộ dữ liệu xuống thiết bị lưu trữ ổn định. Khi stream đóng, các buffer Java liên quan được flush theo hợp đồng của stream, nhưng việc đóng cũng không tự tương đương với `fsync`.

Nếu cần đồng bộ dữ liệu qua file descriptor trong API I/O truyền thống, `FileDescriptor.sync()` là một lựa chọn:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] bytes) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream output = new BufferedOutputStream(file)) {
        output.write(bytes);
        output.flush();       // đẩy buffer Java xuống file stream
        file.getFD().sync();  // yêu cầu đồng bộ dữ liệu và thuộc tính của file
    }
}
```

Phải flush wrapper trước khi gọi `sync()`. Nếu byte vẫn nằm trong `BufferedOutputStream`, file descriptor nền chưa nhận các byte đó nên `sync()` không thể đồng bộ chúng. Với code mới dựa trên NIO, `FileChannel.force(...)` thường là API phù hợp hơn để thể hiện rõ lựa chọn đồng bộ nội dung và metadata.

## 3. `FileChannel.force(false)` và `force(true)`

`FileChannel.force(metaData)` yêu cầu các thay đổi được thực hiện trên tệp qua channel được ghi tới thiết bị lưu trữ theo hợp đồng của Java. Tham số quyết định phạm vi metadata cần đồng bộ:

| Lời gọi | Nội dung tệp | Metadata của chính tệp |
|---|---|---|
| `force(false)` | Yêu cầu đồng bộ các cập nhật nội dung | Không yêu cầu đồng bộ các cập nhật metadata |
| `force(true)` | Yêu cầu đồng bộ các cập nhật nội dung | Yêu cầu đồng bộ cả các cập nhật metadata |

Metadata của tệp có thể bao gồm kích thước, thời gian sửa đổi và các thuộc tính tệp mà filesystem quản lý. Chi tiết thuộc tính nào được cập nhật và đồng bộ phụ thuộc nền tảng. Nếu việc thay đổi kích thước, trạng thái hoặc thuộc tính tệp là một phần của giao thức commit, hãy cân nhắc `force(true)`.

Theo hợp đồng `FileChannel`, bảo đảm ghi tới thiết bị được nêu rõ cho tệp nằm trên thiết bị lưu trữ cục bộ. Nếu tệp nằm trên hệ thống lưu trữ không cục bộ, Java không đưa ra cùng bảo đảm; hành vi phụ thuộc hệ thống. Với NFS, SMB hoặc provider ảo, cần xác minh semantics đồng bộ của chính backend.

Ví dụ:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeContentOnly(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.WRITE,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("File write made no progress");
            }
        }
        channel.force(false);
    }
}

static void writeContentAndFileMetadata(Path path, byte[] bytes)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.WRITE,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("File write made no progress");
            }
        }
        channel.force(true);
    }
}
```

Hai ví dụ minh họa phạm vi yêu cầu đồng bộ, không phải hai mẫu thay thế an toàn tương đương. Cả hai đều truncate tệp trước khi ghi nên có thể làm mất nội dung cũ nếu ghi thất bại; đây không phải mẫu safe replace. `writeContentOnly` chỉ yêu cầu đồng bộ nội dung, trong khi việc truncate làm thay đổi kích thước tệp. Nếu metadata về kích thước là điều kiện để đọc lại đúng, chỉ yêu cầu `force(false)` có thể chưa đáp ứng mục tiêu durability. Ví dụ thứ hai dùng `force(true)` để yêu cầu đồng bộ cả nội dung và metadata của tệp.

### Khi nào chọn từng chế độ?

- Dùng `force(false)` khi giao thức chỉ cần đồng bộ các thay đổi nội dung và có thể tái tạo hoặc không phụ thuộc vào metadata tệp chưa được đồng bộ.
- Dùng `force(true)` khi kích thước, thuộc tính hoặc metadata của tệp là một phần của trạng thái cần được giữ sau crash.
- Với tệp mới, tệp bị truncate, append làm thay đổi EOF hoặc tệp tạm sắp được publish, `force(true)` thường là lựa chọn thận trọng hơn vì cả nội dung lẫn metadata của tệp đều quan trọng.
- Không chọn `false` chỉ để tối ưu hiệu năng nếu chưa chứng minh metadata có thể được phục hồi hoặc tái tạo an toàn.

Lời gọi `force(true)` không tự đồng bộ directory entry chứa tên tệp. Đây là một lớp metadata khác và cần được xem xét riêng.

## 4. Metadata của tệp khác metadata của thư mục

Một tệp có ít nhất hai khía cạnh cần phân biệt:

1. **Đối tượng tệp:** nội dung byte và metadata gắn với đối tượng, chẳng hạn kích thước, thời gian sửa đổi, quyền và thuộc tính do filesystem quản lý.
2. **Directory entry:** ánh xạ tên trong thư mục tới đối tượng tệp. Tạo, đổi tên hoặc xóa tệp làm thay đổi metadata của thư mục.

Ví dụ:

```text
data/
  settings.json  ---> đối tượng tệp chứa byte và metadata
```

Khi ghi vào `settings.json`, ứng dụng thay đổi nội dung và có thể thay đổi kích thước/metadata của đối tượng tệp. Khi đổi tên `settings.pending` thành `settings.json`, ứng dụng thay đổi entry trong thư mục `data`.

`FileChannel.force(true)` áp dụng cho tệp được mở qua channel. Nó không phải lời gọi đồng bộ thư mục cha. Vì vậy, ngay cả khi nội dung và metadata của tệp tạm đã được force, thao tác tạo hoặc đổi tên entry vẫn có thể cần một bước đồng bộ directory metadata để tăng khả năng tồn tại sau mất điện.

Các thao tác thường làm thay đổi metadata thư mục:

- `Files.createFile` hoặc `Files.createTempFile`.
- `Files.createDirectories`.
- `Files.move` hoặc rename.
- `Files.delete` và `Files.deleteIfExists`.
- Tạo hoặc xóa symbolic link.

Nếu ứng dụng cần bảo đảm rằng tên tệp mới vẫn tồn tại sau mất điện, không thể chỉ suy ra điều đó từ `force(true)` trên nội dung tệp.

## 5. Thứ tự đồng bộ khi ghi tệp tạm rồi thay thế

Một quy trình safe replace thường cần phân biệt ba thao tác: ghi nội dung tệp tạm, công bố tên mới và làm bền vững thay đổi tên trong thư mục.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Temp as Tệp tạm
    participant FS as Filesystem
    participant Dir as Thư mục cha
    App->>Temp: Tạo tệp tạm cùng thư mục
    App->>Temp: Ghi toàn bộ byte
    App->>FS: force(true) trên tệp tạm
    FS-->>App: Đồng bộ nội dung và metadata tệp
    App->>Temp: Đóng channel và xác minh dữ liệu
    App->>Dir: Atomic move temp thành tên đích
    App->>Dir: Đồng bộ directory metadata nếu nền tảng hỗ trợ
    Dir-->>App: Hoàn tất bước durability của tên
```

Trình tự khái quát:

1. Tạo tệp tạm trong cùng thư mục với tệp đích.
2. Ghi hết byte, xử lý partial write và kiểm tra kích thước.
3. Gọi `force(true)` trên channel của tệp tạm.
4. Đóng channel, đọc lại và xác minh checksum/định dạng nếu cần.
5. Dùng `Files.move(..., ATOMIC_MOVE)` để công bố phiên bản mới nếu provider hỗ trợ.
6. Đồng bộ thư mục cha bằng cơ chế phù hợp nền tảng nếu yêu cầu durability sau mất điện bao gồm directory entry.

Tạo tệp tạm cùng thư mục giúp giảm nguy cơ di chuyển qua file store khác và tăng khả năng atomic move. `ATOMIC_MOVE` giải quyết tính nguyên tử của thao tác đổi tên theo provider; nó không tự bảo đảm thay đổi tên đã được ghi bền vững xuống thiết bị.

Nếu thư mục cha vừa được tạo mới, việc làm bền vững cây thư mục có thể cần đồng bộ cả entry của thư mục cha trong thư mục ông. Cần xác định chính xác các directory entry thay đổi và cách đồng bộ tương ứng trên nền tảng triển khai.

## 6. Đồng bộ thư mục: giới hạn của Java portable API

Java NIO không cung cấp một API portable, được bảo đảm trên mọi provider và hệ điều hành để mở thư mục rồi đồng bộ directory metadata như cách POSIX sử dụng `fsync` trên directory descriptor.

Một số môi trường Unix cho phép mở thư mục bằng `FileChannel` và gọi `force(true)`, nhưng hành vi này không được bảo đảm đồng nhất trên mọi provider. Trên một số nền tảng hoặc provider, việc mở thư mục có thể thất bại hoặc không hỗ trợ force. Vì thế, không nên đóng gói một đoạn code như vậy thành bảo đảm portable nếu chưa kiểm thử.

Có thể đặt bước này sau một interface riêng để phần nghiệp vụ thể hiện rõ điểm cần đồng bộ, còn implementation được chọn theo nền tảng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishAndSyncDirectory(
        Path temporary,
        Path target,
        DirectorySync directorySync) throws IOException {
    Path destination = target.toAbsolutePath().normalize();
    Path parent = destination.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    // Giả định temporary đã được ghi, force và validate trước đó.
    Files.move(temporary, destination, StandardCopyOption.ATOMIC_MOVE);
    // Implementation phải dùng cơ chế đã xác minh cho OS/provider triển khai.
    directorySync.sync(parent);
}
```

Đây là điểm tích hợp, không phải implementation đồng bộ thư mục portable. Nếu `sync(parent)` thất bại, thao tác move có thể đã có hiệu lực và tên đích có thể đang trỏ tới tệp mới, nhưng mức durability của directory entry chưa được xác nhận. Caller cần xem đây là kết quả chưa rõ về durability, rồi đối chiếu generation hoặc transaction ID khi recovery; không được giả định tệp cũ vẫn còn.

Khi durability của rename/create là yêu cầu bắt buộc:

- Xác định hệ điều hành và filesystem triển khai.
- Xác định API native hoặc thư viện nền tảng cần dùng để đồng bộ thư mục.
- Kiểm tra lỗi khi mở hoặc force directory handle.
- Nếu source và destination nằm ở hai thư mục khác nhau, xác định cả hai directory entry có thay đổi và cần đồng bộ hay không.
- Kiểm thử sau crash hoặc mất điện trên môi trường đại diện.

Nếu ứng dụng không có khả năng đồng bộ thư mục trên nền tảng mục tiêu, hãy ghi rõ mức bảo đảm thực tế. Có thể chấp nhận rủi ro directory entry trong một số ứng dụng, nhưng không nên tuyên bố đã bảo đảm durability đầy đủ.

## 7. Bảng trạng thái sau sự cố

Thứ tự đồng bộ ảnh hưởng đến trạng thái còn lại sau khi tiến trình hoặc máy dừng:

| Điểm xảy ra sự cố | Nội dung tệp | Metadata tệp | Tên trong thư mục |
|---|---|---|---|
| Trước khi ghi | Chưa có byte mới | Chưa có thay đổi liên quan | Có thể đã tạo entry tệp tạm |
| Sau write nhưng trước force | Có thể còn trong page cache | Có thể chưa bền vững | Entry tệp tạm có thể chưa bền vững |
| Sau `force(false)` | Nội dung được yêu cầu đồng bộ | Không yêu cầu đồng bộ metadata | Không được force chỉ vì force tệp |
| Sau `force(true)` | Nội dung được yêu cầu đồng bộ | Metadata của tệp được yêu cầu đồng bộ | Directory entry vẫn là lớp riêng |
| Sau atomic move, trước directory sync | Tệp tạm đã được force trước đó | Metadata tệp đã được yêu cầu đồng bộ | Kết quả tên sau mất điện phụ thuộc filesystem/nền tảng |
| Sau directory sync thành công theo cơ chế nền tảng | Tệp đã được force | Metadata tệp đã được force | Thay đổi entry thư mục được yêu cầu đồng bộ |

Bảng này mô tả mục tiêu của các bước, không phải bảo đảm giống nhau trên mọi thiết bị. Filesystem có thể dùng journal, copy-on-write hoặc cơ chế riêng để sắp xếp thay đổi; thiết bị có thể có cache và firmware riêng. Cần dựa vào hợp đồng của nền tảng và kiểm thử thực tế.

## 8. Ghi journal và thứ tự commit

Với lưu trữ nhiều bản ghi, journal hoặc write-ahead log thường ghi lại ý định thay đổi trước khi cập nhật dữ liệu chính. Quy tắc cơ bản là thông tin cần để redo/undo phải bền vững trước khi dữ liệu phụ thuộc vào nó được công bố.

Một trình tự commit khái quát:

1. Tạo record journal gồm transaction ID, loại thao tác, payload hoặc thông tin redo, length và checksum.
2. Ghi đầy đủ record vào journal.
3. Gọi `force(true)` trên journal nếu cần bảo đảm cả payload và metadata/EOF của journal theo giao thức.
4. Ghi hoặc cập nhật các tệp dữ liệu chính.
5. Force các tệp dữ liệu theo mức durability yêu cầu.
6. Ghi commit marker vào journal và force nó trước khi báo giao dịch đã commit.
7. Sau checkpoint, chỉ truncate hoặc tái sử dụng journal khi trạng thái dữ liệu chính đã được đồng bộ theo quy tắc.

```mermaid
flowchart TD
    A[Chuẩn bị transaction] --> B[Ghi journal record]
    B --> C[force journal]
    C --> D[Cập nhật tệp dữ liệu]
    D --> E[force tệp dữ liệu]
    E --> F[Ghi commit marker]
    F --> G[force commit marker]
    G --> H[Báo commit thành công]
    H --> I[Checkpoint và tái sử dụng journal theo giao thức]
```

Đây là mô hình khái quát; thứ tự thực tế phụ thuộc loại journal, dữ liệu redo/undo và quy tắc commit. Điểm cốt lõi là không xóa hoặc tái sử dụng thông tin recovery trước khi dữ liệu mà nó bảo vệ đã bền vững. Nếu commit marker đã được xác nhận nhưng journal hoặc data file chưa được đồng bộ đúng thứ tự, crash có thể khiến ứng dụng không thể xác định giao dịch nào phải được giữ.

## 9. Trường hợp append và thay đổi kích thước tệp

Append vào tệp thường làm thay đổi cả nội dung và kích thước. Nếu ứng dụng chỉ quan tâm các byte payload đã ghi, `force(false)` yêu cầu đồng bộ nội dung; nhưng nếu lần đọc sau dựa vào EOF hoặc file size để nhận biết bản ghi hoàn chỉnh, metadata về kích thước cũng là một phần của trạng thái cần giữ.

Với journal append-only, cần xác định:

- Bản ghi được nhận diện bằng length prefix, checksum và commit marker nào?
- EOF giữa header hoặc payload có phải bản ghi dang dở không?
- Commit được xác nhận sau khi force ở bước nào?
- File size/EOF có được dùng làm ranh giới hợp lệ không?
- Sau crash, phần đuôi không hoàn chỉnh được cắt bỏ hay bỏ qua bằng cách nào?

Nếu file size là một phần của giao thức, `force(true)` thường là lựa chọn rõ ràng hơn cho điểm commit. Sau khởi động lại, parser vẫn cần kiểm tra framing và checksum; force không thể biến một bản ghi được tạo sai thành bản ghi hợp lệ.

## 10. Các thao tác nào cần đồng bộ nội dung và metadata?

| Thao tác | Nội dung tệp | Metadata tệp | Metadata thư mục |
|---|---|---|---|
| Ghi đè vùng byte cố định | Có | Có thể không đổi; phụ thuộc thuộc tính được cập nhật | Thường không đổi |
| Append bản ghi | Có | Kích thước/EOF thay đổi | Thường không đổi nếu tên tệp đã tồn tại |
| Tạo tệp mới | Có sau khi ghi | Có: kích thước, thuộc tính | Có: entry tên mới |
| Truncate tệp | Nội dung thay đổi | Kích thước thay đổi | Thường không đổi |
| Đổi tên tệp | Nội dung không nhất thiết đổi | Metadata tệp có thể giữ nguyên | Có: entry tên thay đổi |
| Xóa tệp | Nội dung không được ghi lại | Đối tượng có thể được giải phóng sau đó | Có: entry bị xóa |
| Thay thế tệp bằng atomic move | Tệp mới cần được force trước | Metadata của tệp mới cần được force theo yêu cầu | Có: entry đích thay đổi |

Đây là bản đồ khái niệm. Một filesystem có thể cập nhật metadata nội bộ hoặc journal trong nhiều thao tác; không nên suy luận chính xác số I/O vật lý chỉ từ bảng này.

## 11. Những hiểu lầm thường gặp

**“`flush()` nghĩa là dữ liệu đã xuống ổ đĩa.”** Không đúng. Flush thường chỉ đẩy buffer Java xuống stream nền. Cần cơ chế đồng bộ tệp để yêu cầu hệ điều hành ghi dữ liệu.

**“Đóng stream tương đương `fsync`.”** Không đúng. Đóng giải phóng tài nguyên và thường flush buffer của stream, nhưng không mặc nhiên đồng bộ dữ liệu xuống thiết bị ổn định.

**“`force(false)` và `force(true)` giống nhau.”** Không đúng. `false` yêu cầu đồng bộ nội dung; `true` yêu cầu đồng bộ cả nội dung và metadata của tệp.

**“`force(true)` trên tệp cũng đồng bộ tên tệp trong thư mục.”** Không đúng. Directory entry là metadata của thư mục, một lớp riêng.

**“`ATOMIC_MOVE` nghĩa là rename đã bền vững sau mất điện.”** Không đúng. Atomicity mô tả tính nguyên tử khi quan sát thao tác; durability sau crash còn phụ thuộc đồng bộ tệp, thư mục và thiết bị.

**“Sau khi `force(true)` trả về, phần cứng không thể mất dữ liệu.”** Không thể khẳng định tuyệt đối. Hệ điều hành, filesystem, controller và thiết bị phải thực hiện đúng các yêu cầu flush; phần cứng lỗi hoặc cấu hình cache không an toàn vẫn có thể gây mất dữ liệu.

## 12. Kiểm thử durability theo từng lớp

Kiểm thử cần phân biệt lỗi tiến trình với lỗi toàn hệ thống:

| Kiểu kiểm thử | Có thể xác minh | Không chứng minh được một mình |
|---|---|---|
| Unit test buffer và thứ tự gọi API | Ứng dụng gọi flush/force đúng vị trí, xử lý exception | Dữ liệu thực sự sống sót sau mất điện |
| Kill tiến trình sau write | Hành vi khi JVM dừng đột ngột; page cache của OS vẫn có thể còn | Hành vi khi máy mất điện |
| Restart JVM hoặc service | Recovery và parser xử lý file/tạm/journal còn lại | Thiết bị đã ghi dữ liệu xuống media ổn định |
| Crash test trong VM hoặc môi trường thử nghiệm | Một phần hành vi filesystem và thứ tự ghi sau sự cố | Tất cả loại thiết bị hoặc controller |
| Power-loss test trên thiết bị đại diện | Khả năng tồn tại của dữ liệu qua mất nguồn trong cấu hình thử | Bảo đảm tuyệt đối với mọi thiết bị và firmware |

Các điểm tiêm lỗi nên gồm:

1. Sau khi tạo tệp tạm nhưng trước khi ghi.
2. Sau một phần write.
3. Sau khi write hoàn tất nhưng trước `force`.
4. Sau `force(true)` nhưng trước rename.
5. Sau atomic move nhưng trước directory sync.
6. Sau directory sync nhưng trước khi trả phản hồi cho caller.
7. Sau khi ghi journal nhưng trước commit marker.
8. Sau commit marker nhưng trước khi checkpoint.

Sau mỗi lần khởi động lại, xác minh checksum, generation, kích thước, manifest và bất biến nghiệp vụ. Không chỉ kiểm tra rằng tệp tồn tại; cần xác nhận phiên bản được chọn là phiên bản đã commit.

## 13. Lựa chọn mức durability theo dữ liệu

Không phải mọi tệp đều cần cùng mức đồng bộ. Có thể phân loại:

| Loại dữ liệu | Mức quan tâm chính | Hướng thiết kế |
|---|---|---|
| Cache có thể tái tạo | Hiệu năng, chấp nhận mất dữ liệu | Có thể không force mỗi lần ghi; tái tạo khi khởi động |
| Log chẩn đoán | Giữ thông tin quan trọng, chấp nhận mất một phần cuối | Flush theo batch hoặc force theo chu kỳ đã xác định |
| Cấu hình ứng dụng | Tránh cấu hình bị cắt cụt | Temp + write + force(true) + validate + atomic move; xem xét directory sync |
| Journal giao dịch | Không xác nhận commit khi log chưa bền vững theo giao thức | Force tại ranh giới commit và kiểm thử recovery |
| Snapshot quan trọng | Nội dung, metadata và tên phiên bản phải nhất quán | Force file, publish bằng rename/manifest, đồng bộ directory metadata theo nền tảng |
| Dữ liệu có thể phục hồi từ nguồn khác | RPO và chi phí tái tạo | Chọn tần suất force dựa trên mục tiêu mất dữ liệu chấp nhận được |

Hãy xác định RPO (mức mất dữ liệu tối đa chấp nhận được) và RTO (thời gian phục hồi mục tiêu). Hai chỉ số này giúp quyết định tần suất force, kích thước batch, cách lưu journal, snapshot và backup.

## 14. Checklist trước khi tuyên bố dữ liệu đã bền vững

- Buffer của ứng dụng đã được flush hoặc ghi hết chưa?
- Có phân biệt flush với force/sync không?
- Dữ liệu cần đồng bộ chỉ là nội dung hay cả metadata tệp?
- File size/EOF, quyền hoặc thuộc tính tệp có nằm trong điều kiện commit không?
- Nếu tạo/rename/delete, directory entry nào thay đổi?
- Có cần đồng bộ thư mục cha theo nền tảng không?
- Tệp tạm đã được force và đóng trước atomic move chưa?
- `ATOMIC_MOVE` có được provider hỗ trợ trên filesystem triển khai không?
- Nếu force thư mục không portable, giới hạn durability đã được ghi rõ chưa?
- Journal và data file được force theo đúng thứ tự commit chưa?
- Có phân biệt crash tiến trình với mất điện khi kiểm thử không?
- Sau recovery, ứng dụng xác minh checksum, version và bất biến dữ liệu chưa?

## Kết luận

`flush()` đẩy dữ liệu khỏi buffer của Java; `FileChannel.force(false)` yêu cầu đồng bộ nội dung tệp; `force(true)` yêu cầu đồng bộ cả nội dung và metadata của chính tệp. Tạo, đổi tên hoặc xóa tệp còn thay đổi directory entry, vốn không tự được đồng bộ chỉ bằng force trên tệp. Với safe replace, thứ tự thường là ghi tệp tạm, force tệp, đóng và xác minh, atomic move, rồi đồng bộ thư mục bằng cơ chế phù hợp nền tảng nếu yêu cầu durability bao gồm tên tệp. Mức bảo đảm cuối cùng vẫn phụ thuộc filesystem, hệ điều hành, controller và thiết bị, nên cần kiểm thử theo đúng môi trường triển khai và mô tả trung thực giới hạn còn lại.
