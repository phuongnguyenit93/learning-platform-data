# Xử lý rủi ro thay đổi tệp giữa lúc kiểm tra và lúc sử dụng

Một lỗi lưu trữ nguy hiểm có thể xảy ra dù từng lệnh Java đều có vẻ hợp lệ: ứng dụng kiểm tra một đường dẫn, nhưng trước khi sử dụng, một tiến trình khác thay đổi mục tên hoặc thư mục. Khi ứng dụng mở tệp, nó có thể truy cập một đối tượng khác với đối tượng vừa kiểm tra. Đây là lỗi **TOCTOU** (*time of check to time of use*).

Ví dụ, ứng dụng xác minh `uploads/report.json` nằm trong thư mục được phép rồi mở đường dẫn để ghi. Nếu một tiến trình có quyền sửa thư mục thay `report.json` thành symbolic link trỏ ra ngoài, thao tác ghi có thể cập nhật tệp ngoài vùng dự kiến. Tương tự, một thư mục con có thể bị đổi tên hoặc thay bằng symbolic link sau khi kiểm tra.

TOCTOU không được giải quyết chỉ bằng `normalize()`, `toRealPath()`, `Files.exists()` hay một lần kiểm tra thuộc tính. Cách xử lý đúng là giảm số bước kiểm tra rồi mới sử dụng, thực hiện thao tác tạo/mở theo cơ chế nguyên tử khi có thể, giữ tham chiếu đến thư mục hoặc tệp đã mở, giới hạn quyền thay đổi thư mục và thiết kế rõ quy trình khóa, thay thế, phục hồi.

## TOCTOU hình thành như thế nào?

TOCTOU xuất hiện khi một quyết định được đưa ra dựa trên trạng thái tại thời điểm kiểm tra, nhưng thao tác thực tế diễn ra trên trạng thái đã thay đổi.

```text
Tiến trình A                         Tiến trình B
-----------                         -----------
1. Kiểm tra target nằm trong root
                                    2. Xóa hoặc đổi tên target
                                    3. Tạo symbolic link target -> outside
4. Mở target để ghi
5. Ghi dữ liệu vào đích ngoài root
```

Khoảng thời gian từ bước kiểm tra đến bước sử dụng là cửa sổ đua (*race window*). Cửa sổ càng dài và thư mục càng dễ bị tiến trình khác sửa, nguy cơ càng lớn.

Một đoạn mã có vấn đề thường có dạng:

```java
if (Files.exists(target)) {
    // Giả định target vẫn là mục vừa kiểm tra.
    try (OutputStream out = Files.newOutputStream(target)) {
        out.write(data);
    }
}
```

`Files.exists()` chỉ trả lời về trạng thái quan sát được tại thời điểm gọi. Nó không giữ khóa, không giữ một handle đến mục đã kiểm tra và không ngăn tiến trình khác thay đổi tên trước khi `newOutputStream()` mở tệp. Ngoài ra, `Files.exists()` có thể trả về `false` khi không thể xác định sự tồn tại do lỗi truy cập; không nên diễn giải mọi kết quả `false` là chắc chắn không có mục.

## Các tình huống TOCTOU thường gặp

### Thay tệp bằng symbolic link

Ứng dụng kiểm tra một đường dẫn là tệp thông thường. Sau đó, kẻ tấn công hoặc tiến trình cạnh tranh xóa tệp và tạo symbolic link cùng tên. Lệnh mở tệp theo đường dẫn có thể đi theo link và truy cập đích khác.

### Thay thư mục cha

Ứng dụng kiểm tra `data/users/42.json`. Trong khi đó, thư mục `data/users` bị đổi tên rồi thay bằng symbolic link đến thư mục khác. Ngay cả khi tên cuối chưa bị thay đổi, đường dẫn được phân giải ở lần mở sau có thể đi qua thư mục mới.

### Kiểm tra quyền hoặc loại tệp rồi mới thao tác

Ứng dụng đọc `BasicFileAttributes`, xác nhận mục là regular file hoặc kiểm tra quyền, rồi mới mở. Nếu mục bị thay thế giữa hai bước, kết quả kiểm tra không còn mô tả mục đang được mở.

### Kiểm tra đường dẫn nằm trong root

Ứng dụng gọi `normalize()` và `startsWith(root)` để chặn `../`. Nhưng một thành phần bên trong root có thể là symbolic link trỏ ra ngoài. Kiểm tra cú pháp không kiểm soát được trạng thái link và thư mục tại thời điểm sử dụng.

### Khóa nhầm đối tượng

Ứng dụng khóa một tệp bằng `FileLock`, nhưng một tiến trình khác thay tên tệp bằng đối tượng mới. Khóa đang giữ có thể gắn với đối tượng đã mở, trong khi tiến trình khác mở đối tượng mới qua cùng tên. Khóa tệp không tự khóa mục tên trong thư mục.

## Nguyên tắc xử lý

Một thiết kế giảm rủi ro TOCTOU thường kết hợp các nguyên tắc sau:

1. **Không kiểm tra trước nếu có thể thực hiện thao tác trực tiếp.** Thay vì `exists()` rồi tạo, hãy dùng một thao tác có điều kiện nguyên tử như `CREATE_NEW`.
2. **Mở một lần rồi thao tác qua handle.** Sau khi mở thành công, đọc/ghi qua channel hoặc stream đang giữ; tránh đóng rồi mở lại bằng cùng chuỗi đường dẫn sau khi đã kiểm tra.
3. **Không đi theo symbolic link nếu nghiệp vụ không cho phép.** Dùng `NOFOLLOW_LINKS` trong API hỗ trợ và kiểm tra chính mục link theo đúng chính sách.
4. **Giữ thư mục gốc ổn định.** Giới hạn quyền tạo, xóa và đổi tên mục trong cây dữ liệu; không để người dùng không tin cậy sửa thư mục cha.
5. **Dùng thao tác tương đối với thư mục đã mở khi cần mức bảo vệ cao.** `SecureDirectoryStream` có thể giảm rủi ro thay đổi đường dẫn trong lúc xử lý nếu provider hỗ trợ.
6. **Phối hợp các tiến trình cùng ghi.** Dùng giao thức khóa liên tiến trình và một quy ước rõ ràng về tệp khóa; đồng thời nhớ rằng khóa không ngăn một tiến trình không tuân thủ thay thế mục tên.
7. **Thiết kế thay thế và phục hồi.** Ghi tệp tạm, xác minh nội dung, thay thế nguyên tử khi được hỗ trợ và có cách phục hồi nếu ứng dụng dừng giữa các bước.

Không có một phép kiểm tra đường dẫn đơn lẻ nào thay thế được toàn bộ các nguyên tắc này. Mức bảo vệ phù hợp phụ thuộc ai có quyền ghi thư mục, provider, hệ điều hành và hệ thống tệp đang sử dụng.

## Dùng thao tác nguyên tử thay cho kiểm tra rồi mới tạo

Nếu mục tiêu là tạo một tệp mới và không ghi đè tệp đã có, không cần gọi `Files.exists()` trước. Hãy yêu cầu hệ thống tệp tạo mới theo cách nguyên tử:

```java
Path target = dataDirectory.resolve(fileName);

try (FileChannel channel = FileChannel.open(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS)) {

    ByteBuffer buffer = ByteBuffer.wrap(data);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
```

`CREATE_NEW` yêu cầu tạo mục mới và thất bại nếu tên đã tồn tại. Việc kiểm tra tên có tồn tại và tạo mục mới được thực hiện như một thao tác nguyên tử đối với các hoạt động hệ thống tệp có thể tác động đến thư mục. Nếu một tiến trình khác tạo tên trước, thao tác sẽ thất bại thay vì ghi vào mục đó.

`NOFOLLOW_LINKS` yêu cầu không theo symbolic link theo hợp đồng của provider. Với `CREATE_NEW`, một tên đã tồn tại, kể cả symbolic link, cũng khiến thao tác tạo thất bại; tùy chọn này làm rõ chính sách không theo link cho API mở tệp. Provider phải hỗ trợ tùy chọn tương ứng; ứng dụng cần xử lý lỗi nếu không hỗ trợ.

Ví dụ giả định `dataDirectory` đã được xác định và thư mục cha không thể bị người không tin cậy thay thế. `fileName` cũng phải được xác thực theo quy tắc nghiệp vụ, không nhận một đường dẫn tùy ý. `force(true)` yêu cầu đẩy nội dung và metadata của tệp xuống thiết bị lưu trữ, nhưng mức bảo đảm cuối cùng vẫn phụ thuộc hệ điều hành, thiết bị và hệ thống tệp.

Nếu nghiệp vụ yêu cầu cập nhật một tệp đã tồn tại, `CREATE_NEW` không phù hợp. Khi đó cần quy trình cập nhật riêng, chẳng hạn ghi một tệp tạm mới rồi công bố bằng thao tác di chuyển nguyên tử.

## Mở tệp một lần và dùng handle đã mở

Sau khi mở thành công, hãy thực hiện các thao tác cần thiết qua cùng `FileChannel` hoặc `SeekableByteChannel` thay vì kiểm tra đường dẫn rồi mở lại nhiều lần.

```java
try (FileChannel channel = FileChannel.open(
        target,
        StandardOpenOption.READ,
        LinkOption.NOFOLLOW_LINKS)) {

    ByteBuffer buffer = ByteBuffer.allocate(4096);
    while (channel.read(buffer) >= 0) {
        if (buffer.position() == buffer.capacity()) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

    buffer.flip();
    consume(buffer);
}
```

Handle đang mở đại diện cho tài nguyên mà thao tác mở đã chọn theo semantics của provider và hệ điều hành. Nếu tên đường dẫn bị đổi sau đó, channel không đơn giản tự chuyển sang đối tượng mới chỉ vì tên đã thay đổi. Tuy nhiên, cách xử lý tên đã mở, xóa hoặc đổi tên tệp khác nhau giữa nền tảng; không dựa vào một chi tiết riêng của Unix hoặc Windows như một bảo đảm di động.

Mở một lần không tự ngăn người khác ghi vào cùng đối tượng. Nếu cần snapshot nhất quán, ứng dụng vẫn phải có cơ chế khóa, phiên bản dữ liệu, copy-on-write hoặc giao thức đọc/ghi phù hợp.

Java NIO không cung cấp một API `fstat` di động trực tiếp trên mọi `FileChannel` để lấy toàn bộ `BasicFileAttributes` của chính handle đang mở. Nếu cần xác minh danh tính/thuộc tính trong môi trường có cạnh tranh thay đổi đường dẫn, hãy ưu tiên thao tác tương đối qua `SecureDirectoryStream` khi có hỗ trợ và kiểm soát quyền của thư mục. `fileKey()` đọc qua đường dẫn trước hoặc sau khi mở không loại bỏ được race condition.

## Dùng `NOFOLLOW_LINKS` đúng chỗ

Nhiều phương thức `Files` mặc định đi theo symbolic link. Nếu chính sách yêu cầu thao tác với mục tên mà không đi theo link, cần chọn API có hỗ trợ `LinkOption.NOFOLLOW_LINKS`.

Ví dụ kiểm tra chính mục tên:

```java
BasicFileAttributes entry = Files.readAttributes(
    target,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

if (entry.isSymbolicLink()) {
    throw new SecurityException("Không cho phép symbolic link");
}
```

Đoạn mã này chỉ mô tả trạng thái tại thời điểm đọc thuộc tính. Nếu tiến trình khác có thể thay thế mục ngay sau đó, kết quả không bảo vệ lần mở tiếp theo. Cần kết hợp quyền thư mục và một thao tác mở không theo link hoặc thao tác tương đối an toàn.

Khi mở một tệp hiện có, có thể yêu cầu không theo symbolic link:

```java
try (SeekableByteChannel channel = Files.newByteChannel(
        target,
        Set.<OpenOption>of(StandardOpenOption.READ,
                           LinkOption.NOFOLLOW_LINKS))) {
    // Đọc qua channel đang mở.
}
```

Nếu mục cuối là symbolic link, thao tác sẽ thất bại theo hợp đồng của tùy chọn. Nhưng việc xử lý các thành phần thư mục cha và khả năng hỗ trợ tùy chọn vẫn phụ thuộc provider. `NOFOLLOW_LINKS` trên mục cuối không tự bảo vệ mọi thành phần trung gian khỏi bị thay thế.

## `SecureDirectoryStream`: thao tác tương đối với thư mục đã mở

`SecureDirectoryStream` là một dạng `DirectoryStream` hỗ trợ thao tác trên mục con tương đối với một thư mục đã mở. Khi provider hỗ trợ, ứng dụng có thể mở thư mục gốc một lần rồi tạo, mở, xóa hoặc di chuyển mục con thông qua handle thư mục đó.

Lợi ích là thao tác được neo vào thư mục đã mở, giảm phụ thuộc vào việc phân giải lại toàn bộ chuỗi đường dẫn từ root của hệ thống tệp. Nếu tên đường dẫn bên ngoài bị đổi hoặc một thư mục khác được đặt vào cùng vị trí, stream đã mở vẫn tham chiếu đến thư mục mà nó đã mở theo khả năng của provider.

Ví dụ mở một tệp con mà không đi theo symbolic link:

```java
Path directory = Path.of("data");
Path name = directory.getFileSystem().getPath("report.json");

try (DirectoryStream<Path> stream = Files.newDirectoryStream(directory)) {
    if (!(stream instanceof SecureDirectoryStream<?>)) {
        throw new UnsupportedOperationException(
            "FileSystemProvider không hỗ trợ SecureDirectoryStream"
        );
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> secure =
        (SecureDirectoryStream<Path>) stream;

    try (SeekableByteChannel channel = secure.newByteChannel(
            name,
            Set.<OpenOption>of(StandardOpenOption.READ,
                               LinkOption.NOFOLLOW_LINKS))) {
        // Đọc qua handle được mở tương đối với thư mục đã neo.
    }
}
```

`name` phải là đường dẫn tương đối phù hợp với thư mục đã mở. Không truyền một đường dẫn tuyệt đối hoặc một đường dẫn có thể thoát khỏi thư mục neo. Với thư mục lồng nhau, mở từng cấp bằng `secure.newDirectoryStream(relativeName, NOFOLLOW_LINKS)` rồi thao tác bên trong stream con.

Không phải mọi provider đều hỗ trợ `SecureDirectoryStream`. Nếu không có, ứng dụng cần dựa vào quyền hệ thống tệp chặt chẽ, thư mục do tiến trình tin cậy quản lý và kiểm tra đầu vào. Không được âm thầm giả định thao tác thông thường qua `Path` có cùng bảo đảm race-free.

## Khóa liên tiến trình và giới hạn của `FileLock`

Khi nhiều tiến trình cùng ghi dữ liệu, có thể dùng một tệp khóa ổn định và `FileChannel.lock()` để các tiến trình hợp tác loại trừ lẫn nhau:

```java
Path lockPath = dataDirectory.resolve("store.lock");

// Tạo một lần trong thư mục tin cậy trước khi các writer hoạt động.
try {
    Files.createFile(lockPath);
} catch (FileAlreadyExistsException alreadyCreated) {
    // Mở lại tệp khóa hiện có ở bước dưới.
}

try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS);
     FileLock lock = lockChannel.lock()) {

    updateStore();
}
```

Tất cả tiến trình cần tuân thủ cùng giao thức: mở đúng tệp khóa, lấy khóa trước khi đọc/cập nhật và nhả khóa sau khi hoàn tất. Tệp khóa phải nằm trong thư mục được bảo vệ, có tên ổn định và không bị xóa/thay thế trong khi có tiến trình sử dụng.

`FileLock` có các giới hạn quan trọng:

- Khóa được giữ thay mặt cho toàn bộ JVM, không phải cơ chế đồng bộ giữa các luồng trong cùng JVM; dùng thêm `synchronized`, `Lock` hoặc cơ chế đồng bộ trong tiến trình khi cần.
- Một vùng khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException` thay vì chờ như một khóa luồng thông thường.
- Khóa tệp thường mang tính advisory trên nhiều hệ thống; tiến trình không tuân thủ giao thức vẫn có thể sửa dữ liệu.
- Hành vi khóa trên ổ đĩa mạng, container và hệ thống tệp đặc biệt có thể khác nhau.
- Khóa một file handle không khóa tên đường dẫn trong thư mục. Nếu tệp khóa bị thay thế, hai tiến trình có thể vô tình khóa hai đối tượng khác nhau qua cùng một tên.

Do đó, `FileLock` giúp phối hợp các writer hợp tác; nó không thay thế quyền thư mục, thao tác nguyên tử hoặc kiểm soát symbolic link.

## Cập nhật tệp hiện có bằng tệp tạm

Để tránh người đọc thấy nội dung bị ghi dở, một mẫu thường dùng là tạo tệp tạm trong cùng thư mục, ghi đầy đủ, gọi `force(true)` rồi di chuyển tệp tạm thay thế tên đích nếu hệ thống tệp hỗ trợ di chuyển nguyên tử.

```java
Path parent = target.getParent();
Path temp = Files.createTempFile(parent, ".record-", ".tmp");
boolean published = false;

try {
    try (FileChannel channel = FileChannel.open(
            temp, StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

    Files.move(temp, target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
```

Đây là mẫu khái niệm; cần xác minh hành vi của provider và hệ thống tệp đích. `ATOMIC_MOVE` có thể không được hỗ trợ và khi đó `AtomicMoveNotSupportedException` được ném. Với `ATOMIC_MOVE`, hành vi nếu đích đã tồn tại là phụ thuộc triển khai; không nên giả định mọi provider đều thay thế theo cùng cách. Nếu không đạt được bảo đảm cần thiết, ứng dụng phải dừng thao tác hoặc dùng quy trình fallback đã được thiết kế và kiểm thử, không âm thầm coi một lần copy rồi xóa là nguyên tử.

Tệp tạm nên nằm cùng thư mục hoặc cùng hệ thống tệp với đích để tăng khả năng di chuyển nguyên tử. Dù vậy, mẫu này không tự giải quyết TOCTOU nếu tiến trình không tin cậy có thể thay thế thư mục cha giữa lúc tạo tệp tạm và lúc di chuyển. Hãy giới hạn quyền thư mục hoặc dùng các thao tác tương đối qua `SecureDirectoryStream` khi provider hỗ trợ.

`force(true)` yêu cầu đẩy nội dung và metadata của tệp xuống thiết bị lưu trữ. Việc đảm bảo mục tên sau thao tác rename cũng tồn tại sau mất điện có thể cần đồng bộ metadata thư mục; Java NIO không cung cấp một cách di động để bảo đảm điều này trên mọi nền tảng. Hãy xác định yêu cầu độ bền và kiểm thử trên môi trường triển khai thực tế.

## Kiểm soát quyền và vùng lưu trữ

Giảm khả năng tiến trình không tin cậy thay đổi đường dẫn thường hiệu quả hơn cố gắng phát hiện mọi cuộc đua sau khi xảy ra.

- Đặt thư mục dữ liệu dưới quyền sở hữu của tài khoản dịch vụ; chỉ cấp quyền ghi cho các tiến trình cần thiết.
- Không lưu dữ liệu nhạy cảm trong thư mục dùng chung mà người dùng khác có thể tạo symbolic link hoặc đổi tên mục.
- Tách thư mục chứa dữ liệu, thư mục tạm và thư mục upload theo quyền truy cập và vòng đời.
- Dùng tên tệp do ứng dụng sinh hoặc allowlist ID có định dạng hẹp; không ghép trực tiếp chuỗi đường dẫn tùy ý.
- Khi tạo tệp mới, ưu tiên `CREATE_NEW` để tránh ghi đè do cạnh tranh tên.
- Khi xóa đệ quy hoặc duyệt cây, xác định chính sách có theo symbolic link hay không; mặc định không đi theo link nếu không có yêu cầu rõ ràng.
- Ghi log lỗi và trạng thái thao tác để có thể điều tra, nhưng không ghi nội dung bí mật hoặc đường dẫn nhạy cảm quá mức cần thiết.

## Kiểm thử lỗi TOCTOU

Kiểm thử thông thường chạy một luồng tuần tự thường không phát hiện được race condition. Cần tạo các tình huống cạnh tranh có kiểm soát:

1. Một luồng liên tục kiểm tra và mở tệp; luồng khác đổi tên, xóa và tạo lại mục cùng tên.
2. Thay tệp thường bằng symbolic link trong khoảng giữa kiểm tra và mở.
3. Thay thư mục con bằng symbolic link trỏ ra ngoài root.
4. Chạy hai tiến trình cùng tạo một tên bằng `CREATE_NEW`; chỉ một tiến trình được tạo thành công.
5. Chạy nhiều writer cùng cập nhật qua một tệp khóa; xác minh giao thức khóa ngăn ghi chồng khi mọi writer hợp tác.
6. Thử trên provider không hỗ trợ `SecureDirectoryStream` hoặc `ATOMIC_MOVE` để xác minh fallback/abort đúng chính sách.
7. Dừng tiến trình giữa ghi tệp tạm, `force`, move và dọn dẹp; xác minh trạng thái sau khởi động lại.
8. Kiểm tra rằng dữ liệu ngoài root không bị đọc, ghi hoặc xóa khi mục tiêu bị thay bằng link.

Kết quả kiểm thử cần xác minh cả hai mặt: thao tác hợp lệ vẫn hoàn tất, còn thao tác cạnh tranh hoặc đường dẫn không an toàn bị từ chối hoặc được xử lý theo quy trình phục hồi. Nếu chỉ kiểm tra rằng chương trình không ném ngoại lệ, có thể bỏ sót trường hợp dữ liệu bị ghi nhầm sang vị trí khác.

## Quy trình lựa chọn biện pháp

Trước khi triển khai thao tác tệp, hãy trả lời các câu hỏi sau:

1. **Ai có thể thay đổi thư mục?** Nếu chỉ tiến trình tin cậy có quyền ghi, rủi ro thấp hơn nhiều so với thư mục upload dùng chung.
2. **Ứng dụng tạo mới hay cập nhật tệp?** Dùng `CREATE_NEW` cho tạo mới không ghi đè; dùng tệp tạm và công bố nguyên tử cho cập nhật snapshot.
3. **Có cho phép symbolic link không?** Nếu không, dùng `NOFOLLOW_LINKS` ở các API hỗ trợ và kiểm soát các thành phần thư mục cha.
4. **Có cần thao tác neo vào thư mục đã mở?** Nếu môi trường có thể bị sửa đồng thời, kiểm tra `SecureDirectoryStream` và dùng thao tác tương đối khi có hỗ trợ.
5. **Có nhiều tiến trình ghi không?** Thiết kế tệp khóa ổn định, giao thức `FileLock` và đồng bộ trong JVM; không dựa vào khóa để ngăn tác nhân không hợp tác.
6. **Điều gì xảy ra khi ứng dụng dừng giữa chừng?** Xác định tệp tạm, manifest, log, điểm commit và cách phục hồi.
7. **Đã kiểm thử trên hệ thống tệp đích chưa?** Kiểm tra atomic move, force, lock và symbolic link trên nền tảng thực tế.

## Kết luận

TOCTOU xảy ra khi đường dẫn hoặc mục tên thay đổi giữa lúc kiểm tra và lúc sử dụng. Hãy thay kiểm tra trước bằng thao tác nguyên tử như `CREATE_NEW` khi phù hợp, mở một lần rồi dùng handle, tránh theo symbolic link theo chính sách, giữ thư mục an toàn và dùng `SecureDirectoryStream` khi provider hỗ trợ. Với cập nhật dữ liệu, kết hợp tệp tạm, `force`, thay thế nguyên tử, khóa liên tiến trình và quy trình phục hồi. Không một phép kiểm tra `exists()`, `toRealPath()` hay `isSameFile()` nào tự ngăn được thay đổi đồng thời; độ an toàn đến từ cách tổ chức quyền, thao tác và giao thức lưu trữ xuyên suốt.
