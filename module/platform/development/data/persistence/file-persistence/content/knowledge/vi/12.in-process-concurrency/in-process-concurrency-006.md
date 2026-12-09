# Tránh tạo hai khóa cho cùng một tệp qua các đường dẫn khác nhau

Trong một ứng dụng Java, hai luồng có thể cùng cập nhật một tệp và cần dùng khóa để loại trừ lẫn nhau. Vấn đề xuất hiện khi chúng tham chiếu cùng một tệp bằng hai `Path` khác nhau. Ví dụ, một luồng dùng đường dẫn tương đối `data/../data/state.bin`, luồng khác dùng đường dẫn tuyệt đối `D:/app/data/state.bin`; hoặc một đường dẫn đi qua symbolic link. Nếu registry khóa dùng trực tiếp chuỗi đường dẫn, ứng dụng có thể tạo hai `ReentrantLock` riêng và cả hai luồng đều nghĩ rằng mình đang giữ khóa độc quyền.

Để tránh tình trạng đó, cần xác định **danh tính của tệp** trước khi tra cứu registry khóa. Chuẩn hóa đường dẫn tương đối thành tuyệt đối, loại bỏ thành phần `.` và `..`, giải quyết symbolic link khi chính sách yêu cầu, và xử lý khác biệt của filesystem về chữ hoa/thường. Với hard link, hai tên khác nhau còn có thể trỏ đến cùng một đối tượng tệp dù `toRealPath()` trả về hai đường dẫn khác nhau. Vì vậy, “đường dẫn chuẩn” và “định danh đối tượng tệp” là hai khái niệm cần phân biệt.

Bài học này tập trung vào lưu trữ dữ liệu bền vững bằng tệp trong Java, đặc biệt là khóa trong cùng tiến trình. Ta sẽ xây dựng quy tắc tạo lock key, xem giới hạn của `Path.normalize()`, `toRealPath()`, `Files.isSameFile()` và `BasicFileAttributes.fileKey()`, rồi thiết kế registry khóa có quản lý vòng đời. Mục tiêu là mọi thao tác phối hợp trên cùng tài nguyên dùng chung một cơ chế đồng bộ phù hợp.

## 1. Vì sao hai đường dẫn có thể chỉ cùng một tệp?

Một tệp có thể được tham chiếu qua nhiều cách viết đường dẫn:

| Dạng alias | Ví dụ | Vì sao có thể cùng tệp? |
|---|---|---|
| Đường dẫn tương đối và tuyệt đối | `data/state.bin` và `D:/app/data/state.bin` | Cùng vị trí sau khi phân giải theo working directory |
| Thành phần `.` | `data/./state.bin` | `.` chỉ thư mục hiện tại |
| Thành phần `..` | `data/tmp/../state.bin` | `..` quay về thư mục cha |
| Symbolic link ở thư mục cha | `current/state.bin` và `releases/v4/state.bin` | `current` có thể trỏ đến `releases/v4` |
| Symbolic link ở tên cuối | `state-current.bin` và `state.bin` | Một tên có thể là link đến tên còn lại |
| Khác chữ hoa/thường | `State.bin` và `state.bin` | Một số filesystem không phân biệt hoa/thường |
| Hard link | `state-a.bin` và `state-b.bin` | Hai directory entry có thể trỏ đến cùng inode/file object |
| Mount hoặc bind mount alias | `/data/state.bin` và `/mnt/data/state.bin` | Hai điểm mount có thể nhìn cùng đối tượng lưu trữ |

Nếu registry lưu khóa theo `path.toString()`, mỗi chuỗi khác nhau có thể tạo một khóa khác nhau. Nếu registry dùng `Path` nhưng chỉ gọi `normalize()`, nó xử lý được một số alias cú pháp nhưng chưa xử lý symbolic link, hard link hoặc khác biệt của filesystem.

## 2. Khóa phải đại diện cho tài nguyên được bảo vệ

Trước khi chuẩn hóa đường dẫn, hãy xác định ứng dụng muốn khóa điều gì:

- **Đường dẫn logic:** mọi thao tác đọc-sửa-thay thế tại cùng tên lưu trữ phải được tuần tự hóa, kể cả khi tệp được thay bằng một inode mới.
- **Đối tượng tệp hiện tại:** mọi thao tác sửa nội dung trên cùng file object phải được tuần tự hóa, kể cả khi file object có nhiều hard link.
- **Một vùng dữ liệu:** chỉ các thao tác chạm đến cùng bản ghi hoặc byte range cần chặn nhau.

Đây là các phạm vi khác nhau. Khi dùng atomic replace, thao tác thay tên `state.bin` có thể tạo ra một đối tượng tệp mới tại cùng đường dẫn logic. Vì thế, khóa theo đường dẫn logic phù hợp để ngăn hai writer cùng công bố hai snapshot dựa trên một revision cũ. Khi ghi tại chỗ qua hai hard link, khóa theo danh tính file object mới giúp nhận ra hai tên cùng trỏ đến một đối tượng.

Trong nhiều ứng dụng, có thể đơn giản hóa bằng một quy ước: dữ liệu chỉ được truy cập qua một storage root do ứng dụng quản lý; không cho phép hard link hoặc symbolic link tùy ý trong vùng lưu trữ; mọi thao tác dùng một hàm tạo canonical path key. Nếu không thể áp dụng quy ước đó, cần thêm lớp nhận diện file object theo khả năng của provider.

## 3. `toAbsolutePath()` và `normalize()` giải quyết được gì?

`Path.toAbsolutePath()` chuyển một đường dẫn tương đối thành tuyệt đối dựa trên thư mục làm việc hiện tại. `Path.normalize()` loại bỏ các thành phần `.` và rút gọn các cặp tên/`..` theo quy tắc cú pháp của đường dẫn.

```java
import java.nio.file.Path;

Path first = Path.of("data", "tmp", "..", "state.bin");
Path second = Path.of("data", "state.bin");

Path firstKey = first.toAbsolutePath().normalize();
Path secondKey = second.toAbsolutePath().normalize();

System.out.println(firstKey.equals(secondKey));
```

Nếu hai đường dẫn được phân giải trong cùng working directory và chỉ khác các thành phần cú pháp có thể rút gọn, hai key thường bằng nhau.

Tuy nhiên, `normalize()` không truy cập filesystem. Nó không biết `data/link` là symbolic link đến nơi khác. Nó cũng không kiểm tra tên tệp có tồn tại hay không, không xác định hai hard link có cùng file object hay không và không tự xử lý mọi khác biệt chữ hoa/thường của filesystem.

Vì vậy, `toAbsolutePath().normalize()` là bước đầu hữu ích, nhưng không phải lúc nào cũng đủ để xác định danh tính tệp.

## 4. `toRealPath()` giải quyết symbolic link

Với tệp hoặc thư mục đã tồn tại, `Path.toRealPath()` trả về đường dẫn thực. Mặc định, phương thức đi theo symbolic link và có thể giải quyết các alias qua link:

```java
Path requested = Path.of("data", "current", "state.bin");
Path real = requested.toRealPath();
```

Nếu `data/current` là symbolic link đến `data/releases/v4`, `real` có thể trở thành đường dẫn đến `data/releases/v4/state.bin`. Hai đường dẫn ban đầu đi qua hai tên thư mục khác nhau nhưng có thể tạo ra cùng real path.

`toRealPath()` yêu cầu đường dẫn tồn tại và có thể ném `IOException`, chẳng hạn `NoSuchFileException` nếu thành phần không tồn tại. Nếu ứng dụng cần tạo tệp mới, không thể gọi `toRealPath()` trực tiếp trên tệp đích chưa được tạo. Một cách làm là canonicalize thư mục cha đã tồn tại, sau đó ghép tên tệp cuối:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Path keyForPossiblyNewFile(Path requested) throws IOException {
    Path absolute = requested.toAbsolutePath().normalize();
    Path name = absolute.getFileName();
    Path parent = absolute.getParent();

    if (name == null || parent == null) {
        throw new IOException("A file name and parent directory are required");
    }

    // Thư mục cha phải tồn tại; tạo thư mục trước nếu nghiệp vụ cho phép.
    Path realParent = parent.toRealPath();
    Path candidate = realParent.resolve(name);

    // Nếu entry cuối đã tồn tại, giải quyết link và lấy real path.
    try {
        return candidate.toRealPath();
    } catch (java.nio.file.NoSuchFileException missing) {
        // Tên tệp chưa tồn tại: giữ key theo thư mục cha thực và tên cuối.
        // Broken symbolic link được xử lý riêng vì entry link thực sự tồn tại.
        if (Files.isSymbolicLink(candidate)) {
            throw missing;
        }
        return candidate;
    }
}
```

Hàm này giả định thư mục cha đã tồn tại và chính sách truy cập đi theo symbolic link cuối. Nếu thư mục cha chưa tồn tại, ứng dụng phải tạo nó theo chính sách riêng rồi mới lấy real path. Nếu tệp cuối là symbolic link bị hỏng, hàm báo lỗi thay vì âm thầm coi link đó như một tệp mới.

Đây là canonical key theo đường dẫn logic trong phạm vi provider và chính sách link đã chọn. Nó chưa hợp nhất các hard link.

## 5. Không tự lowercase đường dẫn

Một cách làm dễ nghĩ đến là chuyển toàn bộ chuỗi đường dẫn thành chữ thường trước khi dùng làm key. Cách này không an toàn trên mọi hệ thống:

- Linux và nhiều filesystem phân biệt `State.bin` với `state.bin`.
- Một số filesystem Windows thường không phân biệt hoa/thường, nhưng có thể có cấu hình hoặc thư mục hỗ trợ phân biệt.
- Quy tắc Unicode và chuẩn hóa tên có thể khác giữa filesystem.
- Locale-sensitive lowercase có thể biến đổi ký tự theo quy tắc ngôn ngữ.

Không dùng `toLowerCase()` hoặc `toUpperCase()` làm quy tắc toàn cục để tạo lock key. Hãy để provider filesystem quyết định ngữ nghĩa của `Path`, dùng `toRealPath()` cho đường dẫn tồn tại và kiểm thử trên filesystem triển khai. `Path.equals()` và cách provider chuẩn hóa tên có thể khác nhau theo provider.

## 6. Symbolic link và chính sách đi theo link

Mặc định, nhiều API mở tệp đi theo symbolic link cuối. Vì thế, hai tên khác nhau có thể mở cùng file object. `toRealPath()` mặc định cũng giải quyết symbolic link.

Ứng dụng cần chọn một trong hai chính sách:

1. **Follow links:** coi symbolic link là alias của đích. Khi đó canonical key nên resolve link để các alias dùng cùng lock.
2. **No-follow:** coi symbolic link là đối tượng cần từ chối hoặc xử lý riêng. Khi đó cần dùng `LinkOption.NOFOLLOW_LINKS` ở những API hỗ trợ và xác định lock identity cho chính directory entry.

Không được trộn hai chính sách. Nếu file store mở tệp bằng cách follow link nhưng lock registry tạo key bằng cách không follow link, hai đường dẫn alias có thể nhận hai khóa trong khi thao tác I/O lại chạm cùng tệp đích.

### Kiểm tra symbolic link

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

boolean isLink = Files.isSymbolicLink(path);
boolean entryExists = Files.exists(path, LinkOption.NOFOLLOW_LINKS);
boolean targetExists = Files.exists(path);
```

`Files.exists(path)` mặc định theo link; `exists(..., NOFOLLOW_LINKS)` kiểm tra directory entry mà không đi theo link. Cần phân biệt “link tồn tại” và “đích link tồn tại”.

## 7. Hard link là trường hợp khác

Hard link không giống symbolic link. Hai tên hard link là hai directory entry cùng tham chiếu một file object. `toRealPath()` thường trả lại từng tên thực của nó; do đó hai hard link có thể vẫn tạo hai canonical path key khác nhau.

Với hai đường dẫn đã tồn tại, `Files.isSameFile(pathA, pathB)` có thể kiểm tra chúng có cùng tệp hay không:

```java
boolean same = Files.isSameFile(pathA, pathB);
```

Phương thức này hữu ích để xác minh hai đường dẫn cụ thể, nhưng không trực tiếp cung cấp một key ổn định để tra cứu nhanh trong `ConcurrentHashMap`. Nó cũng yêu cầu các đường dẫn có thể được xác định trong filesystem và có thể cần I/O.

Một lựa chọn khác là `BasicFileAttributes.fileKey()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Object readFileKey(Path existingFile) throws IOException {
    BasicFileAttributes attributes = Files.readAttributes(
            existingFile, BasicFileAttributes.class);
    return attributes.fileKey();
}
```

`fileKey()` có thể giúp nhận diện cùng file object, kể cả qua hard link, nếu provider hỗ trợ. Nhưng giá trị này là opaque, phụ thuộc provider và có thể trả về `null`. Không được tự phân tích chuỗi hiển thị của `fileKey()` hoặc giả định nó giống nhau giữa các filesystem, JVM hay lần chạy.

Nếu ứng dụng cần hợp nhất hard link một cách chắc chắn, hãy dùng một identity adapter theo provider, dựa trên file ID mà nền tảng cung cấp, hoặc cấm hard link trong vùng lưu trữ. Không có một thuật toán thuần `Path` portable nào bảo đảm hợp nhất mọi alias của mọi filesystem.

## 8. Path identity và file-object identity

Hai loại identity phục vụ hai mục tiêu khác nhau:

| Identity | Key đại diện | Phù hợp với | Giới hạn |
|---|---|---|---|
| Canonical path key | Tên/đường dẫn logic sau chuẩn hóa | Đọc-sửa-ghi và atomic replace tại một vị trí | Không hợp nhất mọi hard link hoặc mount alias |
| File-object key | Đối tượng tệp hiện tại theo `fileKey`/file ID | Ghi tại chỗ qua nhiều hard link | File key có thể null; thay thế tệp làm object ID đổi |
| `Files.isSameFile` | So sánh hai đường dẫn cụ thể | Kiểm tra alias đã biết | Không phải map key trực tiếp; có thể tốn I/O |

Với snapshot được thay bằng rename, khóa theo canonical path key thường đúng hơn: mọi writer nhắm đến cùng tên `state.bin` cần được tuần tự hóa ngay cả khi tệp đích chưa tồn tại hoặc được thay bằng inode mới.

Với thao tác cập nhật byte tại chỗ, nếu hai hard link cùng trỏ đến một file object thì file-object key có thể cần thiết. Một hệ thống phức tạp có thể phải lấy cả path lock và object lock theo thứ tự nhất quán để tránh deadlock. Nếu không cần hỗ trợ hard link, quy định storage root không chứa hard link sẽ đơn giản và dễ kiểm chứng hơn.

## 9. Thiết kế registry khóa trong JVM

Sau khi tạo canonical path key, registry có thể ánh xạ mỗi key đến một `ReentrantLock`:

```java
private static final ConcurrentMap<Path, ReentrantLock> LOCKS =
        new ConcurrentHashMap<>();

static ReentrantLock lockFor(Path path) throws IOException {
    Path key = keyForPossiblyNewFile(path);
    return LOCKS.computeIfAbsent(key, ignored -> new ReentrantLock());
}
```

`computeIfAbsent` đảm bảo các luồng đồng thời tra cùng key nhận cùng một đối tượng lock trong map. Nhưng ví dụ này giữ lock trong registry mãi mãi. Nếu ứng dụng mở hàng triệu tệp khác nhau, map có thể tăng không giới hạn.

Không nên tự xóa lock khỏi map ngay sau khi `unlock()` nếu chưa quản lý waiter. Một luồng có thể đã lấy reference đến lock cũ và đang chờ; trong khi đó một luồng khác xóa entry, rồi tạo lock mới cho cùng key. Khi ấy hai nhóm luồng giữ hai lock khác nhau cho cùng tệp.

## 10. Registry có đếm số người đang dùng lock

Một registry có reference count có thể xóa entry khi không còn chủ sở hữu hoặc waiter. Tăng bộ đếm trước khi chờ lock và giảm sau khi nhả lock để tránh xóa entry khi còn luồng đang đợi.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class PathLockRegistry {
    @FunctionalInterface
    interface IOAction<T> {
        T run() throws IOException;
    }

    private static final class Entry {
        final ReentrantLock lock = new ReentrantLock();
        int references; // Chỉ đọc/ghi bên trong map.compute cho cùng key.
    }

    private final ConcurrentMap<Path, Entry> entries =
            new ConcurrentHashMap<>();

    <T> T withLock(Path key, IOAction<T> action) throws IOException {
        Entry entry = entries.compute(key, (ignored, current) -> {
            Entry selected = current == null ? new Entry() : current;
            selected.references++;
            return selected;
        });

        boolean acquired = false;
        try {
            entry.lock.lockInterruptibly();
            acquired = true;
            return action.run();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for file lock",
                    interrupted);
        } finally {
            if (acquired) {
                entry.lock.unlock();
            }

            entries.compute(key, (ignored, current) -> {
                if (current != entry) {
                    throw new IllegalStateException("Lock registry entry changed");
                }
                entry.references--;
                return entry.references == 0 ? null : entry;
            });
        }
    }
}
```

Hàm `withLock` nhận một key đã được canonicalize. `references` được tăng trong `compute` trước khi luồng bắt đầu chờ; vì vậy waiter cũng được tính. Khi action hoàn tất hoặc bị lỗi, luồng nhả lock rồi giảm bộ đếm trong `compute`. Entry chỉ bị xóa khi không còn owner hoặc waiter.

Ví dụ dùng `lockInterruptibly()` để có thể hủy việc chờ. Khi thread bị interrupt, code khôi phục interrupt flag và chuyển thành `IOException`; `finally` vẫn giảm reference count. Trong ứng dụng thực tế, có thể dùng `Lock` interface hoặc trả về một guard `AutoCloseable`, nhưng nguyên tắc vòng đời entry phải được giữ.

Đây là mẫu triển khai để minh họa lifecycle, không phải thư viện khóa dùng chung cho mọi provider. `key` phải được tạo bằng cùng một chính sách cho mọi caller; registry không thể tự phát hiện alias nếu caller đưa vào các key khác nhau.

## 11. Dùng registry cho thao tác đọc-sửa-ghi

Ví dụ một repository cập nhật snapshot tại một đường dẫn:

```java
static void updateState(
        Path file,
        PathLockRegistry registry) throws IOException {
    Path key = keyForPossiblyNewFile(file);

    registry.withLock(key, () -> {
        State current = loadState(file);
        State updated = applyChange(current);
        byte[] encoded = encodeState(updated);
        writeTempAndPublish(file, encoded);
        return null;
    });
}
```

Khóa bao trùm toàn bộ chuỗi đọc trạng thái hiện tại, tính trạng thái mới và công bố. Nếu chỉ khóa quanh `writeTempAndPublish`, hai luồng vẫn có thể cùng đọc revision cũ, tính hai bản mới độc lập rồi lần lượt thay thế nhau; cập nhật của luồng ghi trước có thể bị mất.

Tất cả đường gọi phải dùng cùng hàm tạo key và cùng registry. Nếu một phần code dùng `file.toAbsolutePath().normalize()` còn phần khác dùng `toRealPath()`, hai alias có thể không gặp nhau ở cùng entry.

## 12. Canonicalize trước hay sau khi tạo tệp?

Đối với tệp đã tồn tại, có thể gọi `toRealPath()` để giải quyết symlink và lấy đường dẫn thực. Đối với tệp chưa tồn tại, cần canonicalize thư mục cha đã tồn tại rồi ghép tên cuối.

Một quy trình có thể là:

1. Chuẩn hóa đường dẫn đầu vào thành absolute path.
2. Xác minh đường dẫn nằm dưới storage root được phép.
3. Tạo thư mục cha nếu chính sách cho phép.
4. Gọi `toRealPath()` trên thư mục cha.
5. Ghép tên tệp cuối để tạo key cho đích chưa tồn tại.
6. Nếu entry cuối tồn tại và ứng dụng follow link, gọi `toRealPath()` trên entry để resolve symbolic link.
7. Tra cứu registry bằng key đó.
8. Mở tệp và thực hiện thao tác trong vùng khóa.

Nếu tệp có thể bị thay thế hoặc symbolic link có thể bị đổi bởi tiến trình không tuân thủ khóa, bước canonicalize và bước open có thể có race condition. Khóa trong JVM chỉ phối hợp các luồng cùng dùng registry; nó không ngăn một tiến trình bên ngoài thay đổi thư mục hoặc link. Cần quyền thư mục phù hợp và, khi threat model yêu cầu, API nền tảng như `SecureDirectoryStream` nếu provider hỗ trợ.

## 13. `Files.isSameFile()` dùng khi nào?

`Files.isSameFile(pathA, pathB)` trả lời câu hỏi hai đường dẫn hiện tại có trỏ đến cùng một tệp hay không. Nó hữu ích trong:

- Kiểm thử hai đường dẫn alias có cùng file object không.
- Xác minh hard link trong một thư mục dữ liệu.
- Kiểm tra người dùng có cung cấp cùng tệp qua hai tên khác nhau không.
- Xây dựng công cụ migration hoặc audit alias.

Không nên gọi `isSameFile()` với mọi entry của registry trên mỗi lần lấy khóa nếu số lượng tệp lớn; việc quét registry có thể tốn kém và làm tăng tranh chấp. Với hệ thống cần nhận diện hard link, nên dùng file ID của provider nếu có, hoặc quản lý danh sách identity riêng với giới hạn và đồng bộ phù hợp.

`isSameFile()` cũng không thay thế khóa. Nó chỉ xác định alias tại thời điểm kiểm tra; sau đó một đường dẫn có thể bị thay thế. Việc kiểm tra và thao tác I/O vẫn cần nằm trong một giao thức khóa và kiểm soát quyền thư mục.

## 14. `fileKey()` và giới hạn của provider

`BasicFileAttributes.fileKey()` có thể trả về định danh đối tượng tệp do provider cung cấp. Trên một số hệ thống, nó phản ánh cặp thiết bị/inode hoặc volume/file ID. Trên hệ thống khác, giá trị có thể khác định dạng hoặc không có.

Các nguyên tắc khi dùng:

- Kiểm tra `fileKey()` có phải `null` không.
- Không parse hoặc phụ thuộc vào `toString()` của file key.
- Chỉ so sánh trong phạm vi provider/filesystem mà hợp đồng triển khai cho phép.
- Kết hợp với thông tin `FileStore` nếu cần tránh va chạm giữa các vùng lưu trữ.
- Không dùng file key làm định danh đường dẫn logic khi file có thể được atomic replace.
- Kiểm thử file key qua hard link trên đúng filesystem mục tiêu.

Nếu provider không cung cấp file key đáng tin cậy, ứng dụng phải chọn fallback: chỉ hỗ trợ canonical path aliases, dùng `Files.isSameFile()` để xác minh một tập nhỏ, hoặc cấm hard link trong storage root. Không nên tuyên bố đã hợp nhất mọi alias nếu chỉ dùng `normalize()`.

## 15. Khóa file trong cùng JVM và khóa liên tiến trình

`ReentrantLock` trong registry chỉ đồng bộ các thread trong cùng JVM. Nếu hai tiến trình Java cùng mở một tệp, mỗi tiến trình có registry riêng và hai lock đó không liên hệ với nhau.

Để phối hợp giữa tiến trình, Java có `FileChannel.lock()` và `tryLock()`. Tuy nhiên, `FileLock` không thay thế khóa trong JVM:

- Các vùng khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException` thay vì làm thread thứ hai chờ như `ReentrantLock`.
- File lock thường mang tính advisory; mọi tiến trình phải tuân theo giao thức.
- Hành vi và hỗ trợ phụ thuộc hệ điều hành và filesystem.
- Không nên khóa tệp dữ liệu rồi atomic replace chính tệp đó; handle có thể tiếp tục gắn với đối tượng cũ sau khi tên đích được thay thế.

Một thiết kế thường dùng là hai tầng:

1. Lấy `ReentrantLock` từ registry theo canonical path key để tuần tự hóa thread trong JVM.
2. Mở một lock file ổn định riêng, ví dụ `state.bin.lock`, rồi lấy `FileLock` để phối hợp các JVM/process.
3. Trong vùng đã giữ cả hai khóa, đọc trạng thái, cập nhật và công bố dữ liệu.
4. Nhả `FileLock`, đóng channel lock file rồi nhả `ReentrantLock`.

Lock file phải có tên ổn định theo logical path key và không bị thay thế trong vòng đời ứng dụng. Nếu dùng hash của key để tạo tên lock file, chọn thuật toán hash ổn định như SHA-256 thay vì `String.hashCode()`; vẫn cần lưu/kiểm tra metadata để xử lý va chạm theo chính sách.

## 16. Không khóa chính tệp sẽ bị atomic replace

Giả sử `state.bin` đang mở bằng `FileChannel` và giữ `FileLock`. Ứng dụng sau đó tạo tệp tạm rồi đổi tên tệp tạm thành `state.bin`. Trên một số hệ điều hành, channel cũ vẫn tham chiếu đối tượng tệp cũ, trong khi tên `state.bin` đã trỏ đến đối tượng mới. Tiến trình khác mở tên đích có thể làm việc với đối tượng khác và không chịu cùng lock.

Vì vậy, dùng một lock file riêng, ví dụ:

```text
data/
├── state.bin
└── .locks/
    └── state-bin.lock
```

Lock file đại diện cho vị trí logic và không bị đổi tên khi snapshot được thay. Mọi writer cần canonicalize cùng một logical path key để tìm đúng lock file. Nếu storage cho phép hard link và cần phối hợp cập nhật cùng file object qua nhiều tên, cần bổ sung identity theo file ID hoặc quy định không hỗ trợ hard link.

## 17. Tránh deadlock khi cần nhiều khóa

Một thao tác có thể cần khóa hai tệp, chẳng hạn cập nhật snapshot và index. Nếu thread A khóa tệp 1 rồi chờ tệp 2, trong khi thread B khóa tệp 2 rồi chờ tệp 1, cả hai có thể deadlock.

Giải pháp phổ biến là sắp xếp lock key theo một thứ tự toàn cục trước khi lấy khóa:

1. Tạo canonical key cho tất cả tệp cần khóa.
2. Loại bỏ key trùng.
3. Sắp xếp theo thứ tự so sánh ổn định trong cùng provider.
4. Lấy khóa theo thứ tự đã sắp xếp.
5. Thực hiện giao dịch.
6. Nhả khóa theo thứ tự ngược.

Không dùng thứ tự đầu vào tùy ý vì các caller có thể yêu cầu cùng tập khóa theo thứ tự khác nhau. Nếu dùng nhiều provider khác nhau, cần một thứ tự tổng quát do ứng dụng định nghĩa; không so sánh `Path` từ các provider khác nhau bằng giả định tùy tiện.

## 18. Lock striping là lựa chọn khác

Nếu số lượng tệp rất lớn và việc tạo một lock cho mỗi key gây áp lực bộ nhớ, có thể dùng lock striping: tạo trước một mảng cố định các lock và ánh xạ key vào một stripe:

```java
private final ReentrantLock[] stripes = createLocks(256);

ReentrantLock lockFor(Path canonicalKey) {
    int index = Math.floorMod(canonicalKey.hashCode(), stripes.length);
    return stripes[index];
}
```

Lock striping giới hạn số lock và không cần dọn entry. Đổi lại, hai tệp khác nhau có thể rơi vào cùng stripe và bị tuần tự hóa không cần thiết. Va chạm chỉ làm giảm concurrency, không làm mất an toàn nếu mọi caller tạo cùng canonical key.

Striping không sửa lỗi alias: nếu hai đường dẫn đến cùng tệp tạo ra hai key khác nhau, chúng có thể rơi vào hai stripe khác nhau. Canonicalization vẫn phải thực hiện trước khi tính stripe.

## 19. Vấn đề TOCTOU và đường dẫn không tin cậy

TOCTOU (*time-of-check to time-of-use*) xảy ra khi đường dẫn được kiểm tra ở một thời điểm nhưng bị thay đổi trước khi mở hoặc ghi. Ví dụ:

1. Ứng dụng xác minh `root/data/state.bin` nằm dưới storage root.
2. Một tiến trình khác thay `data` thành symbolic link đến thư mục ngoài root.
3. Ứng dụng mở lại đường dẫn và ghi vào vị trí ngoài dự kiến.

Canonical path key không tự ngăn được thay đổi này. `ReentrantLock` chỉ bảo vệ các luồng hợp tác trong cùng JVM. Để giảm rủi ro:

- Giữ storage root và thư mục cha chỉ cho tài khoản ứng dụng ghi.
- Không nhận đường dẫn tùy ý từ dữ liệu không tin cậy.
- Chuẩn hóa và xác minh đường dẫn nằm dưới root.
- Xác định rõ follow/no-follow symbolic link.
- Dùng `LinkOption.NOFOLLOW_LINKS` ở API hỗ trợ nếu cần từ chối link cuối.
- Cân nhắc `SecureDirectoryStream` khi provider hỗ trợ và threat model yêu cầu thao tác tương đối với directory handle.

Không coi việc gọi `toRealPath()` rồi gọi `Files.newOutputStream()` sau đó là một thao tác nguyên tử. Nếu thư mục có thể bị tác nhân khác sửa, vẫn tồn tại khoảng thời gian giữa hai lời gọi.

## 20. Kiểm thử alias và concurrency

Kiểm thử nên chứng minh các đường dẫn alias được ánh xạ đến cùng khóa, đồng thời các tệp khác nhau vẫn có thể được truy cập song song.

| Trường hợp | Điều cần xác minh |
|---|---|
| Relative path và absolute path | Cùng canonical key khi cùng working directory |
| Có `.` hoặc `..` | `normalize()` tạo key tương đương |
| Symbolic link ở thư mục cha | Follow-links policy tạo cùng key |
| Symbolic link ở tên cuối | Key resolve đúng hoặc bị từ chối theo policy |
| Broken symbolic link | Không bị nhầm với tệp mới thông thường |
| Khác hoa/thường | Hành vi khớp filesystem mục tiêu; không lowercase tùy tiện |
| Hai hard link | `isSameFile`/fileKey phát hiện nếu provider hỗ trợ |
| Tệp chưa tồn tại | Key tạo từ real parent và tên cuối |
| Tệp bị atomic replace | Path lock tiếp tục bảo vệ logical destination |
| Nhiều thread cùng alias | Chỉ một thread vào critical section tại một thời điểm |
| Nhiều thread trên tệp khác | Không bị khóa chung ngoài ý muốn, trừ khi striping va chạm |
| Entry registry không còn người dùng | Reference count dọn entry an toàn |
| Hai JVM | Lock file/FileLock phối hợp theo giao thức |
| Thay symbolic link đồng thời | Kiểm soát quyền hoặc cơ chế chống TOCTOU phát hiện/giảm rủi ro |

Đối với bài kiểm thử concurrency, dùng `CountDownLatch` hoặc `CyclicBarrier` để đồng bộ thời điểm bắt đầu, tăng bộ đếm trong critical section và xác minh giá trị cực đại không vượt quá 1 cho cùng key. Tránh dùng `Thread.sleep()` để giả lập thứ tự vì kết quả dễ phụ thuộc lịch chạy.

## 21. Checklist thiết kế lock identity

Trước khi triển khai registry khóa, hãy trả lời:

- Khóa đại diện cho đường dẫn logic, file object hay byte range?
- Relative path có được chuyển thành absolute path không?
- `.` và `..` có được normalize không?
- Thư mục cha có được resolve bằng `toRealPath()` không?
- Chính sách symbolic link là follow hay no-follow?
- Tệp chưa tồn tại được tạo key từ thư mục cha thực như thế nào?
- Filesystem có phân biệt hoa/thường hoặc chuẩn hóa Unicode ra sao?
- Có cho phép hard link hoặc mount alias trong storage root không?
- Nếu cần hard-link identity, provider có `fileKey()` hay hỗ trợ `Files.isSameFile()` không?
- Registry có quản lý waiter và reference count khi dọn entry không?
- Mọi caller có dùng chung một hàm canonicalization không?
- Có cần thêm `FileLock` cho nhiều tiến trình không?
- Lock file có ổn định qua atomic replace không?
- Thứ tự lấy nhiều khóa có ngăn deadlock không?
- Storage root có ngăn được tác nhân ngoài thay symbolic link không?

Để tránh tạo hai khóa cho cùng một tệp, không thể chỉ dùng chuỗi đường dẫn đầu vào. Hãy xác định loại identity cần bảo vệ, tạo canonical path key bằng các bước phù hợp với provider và chính sách symbolic link, rồi dùng key đó thống nhất trong registry. Với hard link và mount alias, cần nhận diện file object bằng khả năng của provider hoặc giới hạn rõ cấu trúc storage. Registry phải quản lý vòng đời lock an toàn, còn `FileLock` là lớp phối hợp riêng khi có nhiều tiến trình. Khi các quy tắc này được thống nhất, những đường dẫn khác nhau cùng trỏ đến tài nguyên được bảo vệ sẽ không vô tình đi vào các critical section độc lập.
