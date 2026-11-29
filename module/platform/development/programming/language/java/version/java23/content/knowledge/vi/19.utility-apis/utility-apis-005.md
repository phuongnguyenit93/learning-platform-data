# `WatchService`, hàng đợi sự kiện và `OVERFLOW`

`WatchService` cho phép ứng dụng nhận thông báo khi các entry trong một thư mục được tạo, xóa hoặc sửa đổi. API này hữu ích cho file indexer, công cụ build, trình đồng bộ thư mục, cache metadata và ứng dụng cần phản ứng khi file thay đổi.

Điều quan trọng là xem event như **tín hiệu để kiểm tra lại trạng thái filesystem**, không phải nhật ký giao dịch đầy đủ. Provider có thể gộp các sự kiện, giới hạn hàng đợi, phát hiện thay đổi trễ hoặc không phát hiện được một số thay đổi trên filesystem nhất định. `OVERFLOW` báo rằng sự kiện có thể đã bị mất hoặc loại bỏ; khi nhận được nó, ứng dụng phải quét lại và đối chiếu trạng thái thư mục.

## 1. Các thành phần chính

`WatchService` thuộc package `java.nio.file` và là API Java SE ổn định từ Java 7. Không có preview hay incubator flag cần bật trên JDK 27.

| Thành phần | Vai trò |
| --- | --- |
| `WatchService` | Hàng đợi các `WatchKey` đã được báo hiệu; tạo bằng `FileSystem.newWatchService()` |
| `Watchable` / `Path` | Đối tượng được đăng ký theo dõi; trong filesystem thông thường, `Path` dùng để đăng ký thư mục |
| `WatchKey` | Đại diện cho một đăng ký và giữ các event đang chờ xử lý |
| `WatchEvent<?>` | Một thông báo có `kind`, `count` và `context` |
| `StandardWatchEventKinds` | Các loại event chuẩn: `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`, `OVERFLOW` |

Một `WatchService` có thể theo dõi nhiều thư mục. Mỗi lần đăng ký trả về một `WatchKey`; ứng dụng cần lưu quan hệ giữa key và thư mục để diễn giải `context` tương đối của event.

## 2. Đăng ký thư mục

Tạo watch service từ filesystem và đăng ký thư mục với các loại event cần quan tâm:

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.io.IOException;
import java.nio.file.FileSystems;
import java.nio.file.Path;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

Path directory = Path.of("data/incoming");

try (WatchService watcher = FileSystems.getDefault().newWatchService()) {
    WatchKey key = directory.register(
            watcher,
            ENTRY_CREATE,
            ENTRY_DELETE,
            ENTRY_MODIFY);

    // Tiếp tục lấy và xử lý key từ watcher.
}
```

Trong ví dụ thực tế, thư mục cần tồn tại và phải là thư mục được provider hỗ trợ. `register` có thể ném `IOException`, `ClosedWatchServiceException`, `UnsupportedOperationException` hoặc `IllegalArgumentException` tùy lỗi và khả năng hỗ trợ của provider.

Không cần thêm `OVERFLOW` vào danh sách event khi đăng ký. Theo API JDK 27, đối tượng được tự động đăng ký nhận `OVERFLOW`; đây là event đặc biệt có thể xuất hiện ngay cả khi không có trong mảng `events`.

Khi cùng một đối tượng đã được đăng ký với cùng watch service, đăng ký lại sẽ trả về key tương ứng và thay đổi tập event/modifier theo yêu cầu. Việc đổi tập event không loại bỏ các event đang chờ. API không định nghĩa modifier chuẩn cho mọi filesystem; modifier nếu có thường phụ thuộc provider.

## 3. Event kind và `context`

Ba event chuẩn mô tả thay đổi entry trực tiếp trong thư mục đã đăng ký:

| Event | Ý nghĩa | `context()` |
| --- | --- | --- |
| `ENTRY_CREATE` | Entry được tạo hoặc được đổi tên/di chuyển vào thư mục | `Path` tương đối tới entry |
| `ENTRY_DELETE` | Entry bị xóa hoặc được đổi tên/di chuyển ra khỏi thư mục | `Path` tương đối tới entry |
| `ENTRY_MODIFY` | Entry được sửa đổi | `Path` tương đối tới entry |
| `OVERFLOW` | Event có thể đã bị mất hoặc bị loại bỏ | Phụ thuộc implementation, có thể là `null` |

Với ba event `ENTRY_*`, `context()` là đường dẫn tương đối so với thư mục đã đăng ký. Ghép nó với đường dẫn thư mục tương ứng để có đường dẫn entry:

```java
Path watchedDirectory = Path.of("data/incoming").toAbsolutePath();
Path relative = (Path) event.context();
Path changedEntry = watchedDirectory.resolve(relative);
```

Không giả định `context()` là đường dẫn tuyệt đối. Với `OVERFLOW`, không ép kiểu context thành `Path`; hãy kiểm tra `event.kind()` trước.

Provider cũng có thể định nghĩa event kind riêng. Nếu ứng dụng cần chạy trên nhiều filesystem provider, xử lý các kind không nhận biết theo chính sách an toàn, chẳng hạn ghi log và reconcile thư mục liên quan thay vì giả định chỉ có ba kind chuẩn.

## 4. Hàng đợi sự kiện và vòng đời `WatchKey`

Một key có ba trạng thái khái niệm:

- **Ready:** key có thể được báo hiệu khi có event mới.
- **Signalled:** key đã được đưa vào hàng đợi của `WatchService`. Trong khi key ở trạng thái này, các event tiếp theo được thêm vào danh sách pending của key nhưng không khiến key được đưa vào hàng đợi lần nữa.
- **Invalid:** đăng ký đã bị hủy, đối tượng không còn khả dụng hoặc watch service đã đóng.

Vòng xử lý cơ bản có thứ tự:

1. Lấy key bằng `take()`, `poll()` hoặc `poll(timeout, unit)`.
2. Gọi `key.pollEvents()` để lấy và xóa các event đang chờ của key.
3. Xử lý các event vừa nhận.
4. Gọi `key.reset()` để đưa key về trạng thái ready hoặc xếp lại key nếu đã có event mới đang chờ.
5. Nếu `reset()` trả về `false`, key không còn hợp lệ; cần bỏ đăng ký đó khỏi bảng quản lý và xử lý việc thư mục không còn được theo dõi.

```java
for (;;) {
    WatchKey key = watcher.take();

    for (WatchEvent<?> event : key.pollEvents()) {
        // Xử lý event.
    }

    boolean valid = key.reset();
    if (!valid) {
        // Thư mục không còn được theo dõi bằng key này.
    }
}
```

`pollEvents()` không chờ event mới; nó trả về danh sách hiện có và có thể là danh sách rỗng. `take()` chờ cho tới khi có key; `poll()` trả `null` nếu hàng đợi rỗng; `poll(timeout, unit)` chờ tối đa thời gian chỉ định rồi trả `null` nếu hết thời gian.

Không gọi `reset()` trước khi xử lý xong event của key. Nếu nhiều thread lấy key từ cùng watch service, chỉ một thread nên xử lý event của một key tại một thời điểm; việc reset sớm có thể cho phép một thread khác bắt đầu xử lý cùng thư mục trong khi thread đầu chưa xong.

## 5. Event coalescing và `WatchEvent.count()`

Filesystem có thể phát nhiều thông báo cho một thay đổi logic. Ví dụ, một thao tác lưu file có thể tạo ra nhiều lần `ENTRY_MODIFY`; một số provider gộp các thông báo lặp để giảm số event trong hàng đợi. API biểu diễn trường hợp lặp bằng `WatchEvent.count()`:

```java
for (WatchEvent<?> event : key.pollEvents()) {
    System.out.printf("kind=%s, count=%d, context=%s%n",
            event.kind(), event.count(), event.context());
}
```

`count() > 1` nghĩa là event được trả về đại diện cho một event lặp. Đây là thông tin hữu ích về số lần event được quan sát/gộp, nhưng **không phải số lần ghi file, số transaction hoặc số lần ứng dụng gọi `write()` chính xác**. Với `ENTRY_CREATE` và `ENTRY_DELETE`, count theo hợp đồng chuẩn luôn là `1`; `ENTRY_MODIFY` có thể có count từ `1` trở lên.

Không dựa vào số event để cập nhật một bộ đếm nghiệp vụ chính xác. Nếu cùng một file bị sửa liên tiếp, ứng dụng nên đọc lại trạng thái file cuối cùng thay vì giả định mỗi event tương ứng với một phiên bản nội dung riêng. Event create/delete cũng không nhất thiết tạo thành cặp đầy đủ hoặc đến theo thứ tự mà ứng dụng mong muốn.

## 6. `OVERFLOW` có nghĩa gì?

`StandardWatchEventKinds.OVERFLOW` là event đặc biệt báo rằng event có thể đã bị mất hoặc bị loại bỏ. `context()` của nó phụ thuộc implementation và có thể là `null`; `count()` có thể lớn hơn `1`.

Một implementation có thể giới hạn số event được tích lũy. Khi implementation biết rằng nó đã loại bỏ event, hợp đồng yêu cầu `pollEvents()` trả về một event `OVERFLOW` để ứng dụng có thể kiểm tra lại trạng thái đối tượng được theo dõi. Với JDK 27, tài liệu API có Implementation Note: các implementation `WatchService` của JDK đệm tối đa 512 event đang chờ cho mỗi watchable đã đăng ký; khi vượt giới hạn, event pending bị loại bỏ và `OVERFLOW` được đưa vào hàng đợi. Giới hạn mặc định này và cách cấu hình là ghi chú implementation của JDK, không phải cam kết dung lượng hàng đợi của mọi provider.

Implementation Note của JDK 27 nêu system property sau để thay đổi giới hạn mặc định bằng một số nguyên dương:

```bash
java -Djdk.nio.file.WatchService.maxEventsPerPoll=2048 \
     -jar application.jar
```

Chỉ cân nhắc property này sau khi đo được backlog lớn và xác nhận JDK runtime đích hỗ trợ nó. Tăng hàng đợi có thể giảm khả năng overflow trong một số tải, nhưng cũng tăng bộ nhớ giữ event; nó không biến WatchService thành một nhật ký bền vững và không bảo đảm không mất event.

## 7. Không có `OVERFLOW` vẫn không đồng nghĩa không mất sự kiện

`OVERFLOW` là tín hiệu rõ ràng khi implementation biết rằng nó đã loại bỏ event. API không hứa mọi thay đổi filesystem trên mọi nền tảng đều phải được phát hiện. JDK có thể ánh xạ sang cơ chế thông báo native của hệ điều hành hoặc dùng cơ chế đơn giản như polling khi không có facility native.

Các khác biệt theo nền tảng được API JDK 27 nêu rõ:

- Một lần sửa file có thể tạo một hoặc nhiều `ENTRY_MODIFY` event.
- Thời điểm event được phát hiện và thứ tự event có thể khác nhau giữa implementation.
- Với implementation dùng polling, file tồn tại rất ngắn rồi bị xóa có thể không được phát hiện giữa hai lần quét.
- Nếu file nằm trên thiết bị lưu trữ từ xa, việc phát hiện thay đổi không được bảo đảm; thay đổi thực hiện từ hệ thống từ xa không bắt buộc phải được thông báo.
- Event `ENTRY_MODIFY` không bảo đảm chương trình ghi file đã hoàn tất việc ghi khi ứng dụng nhận được thông báo.

Vì vậy, không dùng WatchService làm nguồn dữ liệu duy nhất cho đồng bộ file quan trọng, kiểm toán hoặc xử lý giao dịch. Dùng nó để giảm độ trễ phản ứng, kết hợp snapshot/reconciliation định kỳ hoặc cơ chế bền vững khác để khôi phục trạng thái.

## 8. Xử lý `OVERFLOW`: quét lại và reconcile

Khi nhận `OVERFLOW`, đừng cố đoán file nào đã thay đổi. Hãy quét lại trạng thái hiện tại của thư mục và đối chiếu với snapshot trước đó:

1. Lấy danh sách entry hiện có trên filesystem.
2. So sánh với snapshot gần nhất của ứng dụng.
3. Entry chỉ có trong snapshot mới là entry được tạo hoặc xuất hiện trở lại.
4. Entry chỉ có trong snapshot cũ là entry đã bị xóa hoặc không còn truy cập được.
5. Entry có ở cả hai snapshot nhưng metadata thay đổi là ứng viên cần đọc/đồng bộ lại.
6. Cập nhật snapshot sau khi reconcile thành công.

Ví dụ:

| Snapshot cũ | Snapshot mới | Hành động |
| --- | --- | --- |
| Không có `a.txt` | Có `a.txt` | Thêm entry vào index |
| Có `b.txt` | Không có `b.txt` | Xóa entry khỏi index |
| `c.txt` có size/mtime cũ | `c.txt` có size/mtime mới | Đọc lại metadata hoặc nội dung |
| `d.txt` có ở cả hai, metadata không đổi | `d.txt` có ở cả hai | Không cần hành động theo snapshot metadata |

Metadata như size và last-modified time chỉ là heuristic. Timestamp có độ phân giải giới hạn; file có thể được ghi lại với cùng kích thước hoặc timestamp; fileKey có thể không được provider hỗ trợ. Nếu cần phát hiện nội dung thay đổi chính xác, hãy dùng checksum, version ID do ứng dụng quản lý hoặc giao thức ghi file có tính nguyên tử phù hợp với yêu cầu.

Một lần scan cũng không phải snapshot nguyên tử của toàn filesystem. File có thể thay đổi trong lúc quét. Vì vậy, sau khi cập nhật snapshot, tiếp tục xử lý event đang chờ và định kỳ reconcile lần nữa. Với hệ thống quan trọng, thiết kế thao tác reconcile idempotent để có thể chạy lại an toàn.

## 9. Ví dụ: theo dõi thư mục đệ quy và reconcile snapshot

`WatchService` đăng ký một thư mục để theo dõi các entry trực tiếp trong thư mục đó; nó không tự động theo dõi toàn bộ cây con. Ứng dụng cần đăng ký riêng từng thư mục con và đăng ký các thư mục mới khi nhận `ENTRY_CREATE`.

Ví dụ sau minh họa một watcher cho thư mục gốc tồn tại ổn định. Nó đăng ký thư mục gốc và các thư mục con, xử lý event như tín hiệu, quét lại snapshot sau mỗi batch và quét lại định kỳ ngay cả khi không có `OVERFLOW`. Việc quét toàn cây sau mỗi batch đơn giản và dễ hiểu nhưng có thể tốn kém; hệ thống lớn nên giới hạn scan vào subtree bị ảnh hưởng và vẫn giữ full reconciliation định kỳ.

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;

import java.io.IOException;
import java.nio.file.ClosedWatchServiceException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.NotDirectoryException;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.file.attribute.BasicFileAttributes;
import java.nio.file.attribute.FileTime;
import java.nio.file.LinkOption;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class DirectoryWatcher implements AutoCloseable {
    private record EntryState(
            boolean directory,
            boolean regularFile,
            boolean symbolicLink,
            long size,
            FileTime modified,
            Object fileKey) {

        static EntryState from(BasicFileAttributes attributes) {
            return new EntryState(
                    attributes.isDirectory(),
                    attributes.isRegularFile(),
                    attributes.isSymbolicLink(),
                    attributes.size(),
                    attributes.lastModifiedTime(),
                    attributes.fileKey());
        }
    }

    private final Path root;
    private final WatchService watcher;
    private final Map<WatchKey, Path> directories = new HashMap<>();
    private Map<Path, EntryState> known = Map.of();
    private volatile boolean closed;

    public DirectoryWatcher(Path root) throws IOException {
        this.root = root.toAbsolutePath().normalize();
        if (!Files.exists(this.root, LinkOption.NOFOLLOW_LINKS)) {
            throw new NoSuchFileException(this.root.toString());
        }
        if (!Files.isDirectory(this.root, LinkOption.NOFOLLOW_LINKS)) {
            throw new NotDirectoryException(this.root.toString());
        }

        this.watcher = this.root.getFileSystem().newWatchService();
        try {
            registerTree(this.root);
            // Đăng ký trước khi scan để event phát sinh trong lúc scan vẫn được xếp hàng.
            this.known = scan();
        } catch (IOException | RuntimeException failure) {
            try {
                watcher.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    private void registerTree(Path start) throws IOException {
        Files.walkFileTree(start, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path directory, BasicFileAttributes attributes) throws IOException {
                WatchKey key = directory.register(
                        watcher, ENTRY_CREATE, ENTRY_DELETE, ENTRY_MODIFY);
                directories.put(key, directory);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(Path file, IOException failure)
                    throws IOException {
                // Entry con có thể biến mất giữa lúc nhận event và lúc đăng ký.
                if (!file.equals(start) && failure instanceof NoSuchFileException) {
                    return FileVisitResult.CONTINUE;
                }
                throw failure;
            }
        });
    }

    public void run() throws IOException, InterruptedException {
        while (!closed) {
            WatchKey key;
            try {
                // Timeout cho phép reconcile định kỳ kể cả khi không có event.
                key = watcher.poll(30, TimeUnit.SECONDS);
            } catch (ClosedWatchServiceException serviceClosed) {
                break;
            }

            if (key == null) {
                reconcileSafely();
                continue;
            }

            Path directory = directories.get(key);
            if (directory == null) {
                key.cancel();
                continue;
            }

            boolean needsRescan = false;
            boolean rebuildRegistrations = false;

            try {
                for (WatchEvent<?> event : key.pollEvents()) {
                    if (event.kind() == OVERFLOW) {
                        System.err.println("OVERFLOW: scheduling full rescan");
                        needsRescan = true;
                        rebuildRegistrations = true;
                        continue;
                    }

                    Object context = event.context();
                    if (!(context instanceof Path relativePath)) {
                        needsRescan = true;
                        continue;
                    }

                    Path changed = directory.resolve(relativePath).normalize();
                    if (!changed.startsWith(root)) {
                        needsRescan = true;
                        continue;
                    }

                    System.out.printf("%s count=%d path=%s%n",
                            event.kind().name(), event.count(), changed);

                    if (event.kind() == ENTRY_CREATE
                            && Files.isDirectory(changed, LinkOption.NOFOLLOW_LINKS)) {
                        try {
                            registerTree(changed);
                        } catch (NoSuchFileException disappeared) {
                            // Thư mục có thể đã bị xóa trước khi đăng ký xong.
                        }
                    }

                    // Event là tín hiệu; snapshot quyết định trạng thái hiện tại.
                    needsRescan = true;
                }
            } catch (ClosedWatchServiceException serviceClosed) {
                break;
            } finally {
                // Luôn reset sau khi xử lý batch, kể cả khi handler ném lỗi.
                if (!key.reset()) {
                    directories.remove(key);
                    needsRescan = true;
                    rebuildRegistrations = true;
                }
            }

            if (needsRescan) {
                if (rebuildRegistrations
                        && Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
                    try {
                        registerTree(root);
                    } catch (NoSuchFileException rootDisappeared) {
                        // Root có thể biến mất sau lần kiểm tra isDirectory.
                    }
                }
                reconcileSafely();
            }
        }
    }

    private Map<Path, EntryState> scan() throws IOException {
        Map<Path, EntryState> current = new HashMap<>();

        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path directory, BasicFileAttributes attributes) {
                if (!directory.equals(root)) {
                    current.put(root.relativize(directory),
                            EntryState.from(attributes));
                }
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attributes) {
                current.put(root.relativize(file), EntryState.from(attributes));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(Path file, IOException failure)
                    throws IOException {
                // Entry con có thể bị xóa trong lúc scan; root biến mất thì phải báo.
                if (!file.equals(root) && failure instanceof NoSuchFileException) {
                    return FileVisitResult.CONTINUE;
                }
                throw failure;
            }
        });

        return current;
    }

    private void reconcileSafely() throws IOException {
        try {
            if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
                System.err.println("Watched root is temporarily unavailable: " + root);
                return;
            }
            Map<Path, EntryState> current = scan();
            Set<Path> previousPaths = new HashSet<>(known.keySet());
            Set<Path> currentPaths = new HashSet<>(current.keySet());

            for (Path deleted : previousPaths) {
                if (!currentPaths.contains(deleted)) {
                    System.out.println("DELETE " + deleted);
                }
            }

            for (Map.Entry<Path, EntryState> entry : current.entrySet()) {
                Path path = entry.getKey();
                EntryState oldState = known.get(path);
                if (oldState == null) {
                    System.out.println("CREATE " + path);
                } else if (!oldState.equals(entry.getValue())) {
                    System.out.println("CHANGE " + path);
                }
            }

            known = Map.copyOf(current);
        } catch (NoSuchFileException rootUnavailable) {
            // Giữ snapshot cũ; caller có thể chờ root được khôi phục hoặc tái tạo watcher.
            System.err.println("Watched root is temporarily unavailable: " + root);
        }
    }

    @Override
    public void close() throws IOException {
        closed = true;
        watcher.close();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: DirectoryWatcher <directory>");
            return;
        }

        try (DirectoryWatcher directoryWatcher =
                     new DirectoryWatcher(Path.of(args[0]))) {
            directoryWatcher.run();
        }
    }
}
```

Ví dụ là một nền tảng để học lifecycle và reconciliation; `System.out` chỉ minh họa nơi ứng dụng cập nhật index. Trong ứng dụng thực, thay phần in log bằng thao tác idempotent trên repository/cache, thêm giới hạn số lượng entry và chính sách xử lý lỗi phù hợp.

Một số giới hạn có chủ ý của ví dụ:

- Nó giả định thư mục gốc tồn tại trong thời gian chạy. Nếu thư mục gốc có thể bị xóa rồi tạo lại, hãy đăng ký theo dõi thư mục cha để phát hiện việc tạo lại root, sau đó đăng ký lại toàn cây.
- Nó scan toàn bộ cây sau mỗi batch để đơn giản hóa tính đúng. Với cây lớn, gom dirty path, debounce các event dồn dập và chỉ scan subtree phù hợp; vẫn giữ một chu kỳ full reconciliation.
- `EntryState` chỉ dùng loại entry, size, last-modified time và file key. Đây là snapshot metadata, không phải hash nội dung; hệ thống cần đồng bộ nội dung chính xác phải đọc/hash hoặc dùng version ID.
- Nếu scan gặp lỗi quyền truy cập hoặc lỗi I/O khác `NoSuchFileException`, ví dụ truyền lỗi lên caller thay vì giả vờ rằng entry đã bị xóa.

## 10. Thứ tự event, tính ổn định của file và xử lý race

Không suy ra trạng thái cuối cùng chỉ từ thứ tự event. Một file có thể được tạo, sửa, đổi tên và xóa trong khoảng thời gian ứng dụng chưa xử lý xong batch. Khi event đến tay consumer, entry có thể đã ở trạng thái khác so với thời điểm event được tạo.

Đặc biệt, `ENTRY_MODIFY` không có nghĩa writer đã đóng file hoặc ghi xong nội dung. Nếu đọc ngay, ứng dụng có thể nhận nội dung một phần. Các cách phối hợp thường dùng:

- Writer ghi file tạm rồi rename/atomic move sang tên chính thức khi hoàn tất, nếu filesystem hỗ trợ semantics cần thiết.
- Consumer debounce một khoảng ngắn rồi đọc lại metadata hoặc nội dung.
- Consumer thử đọc lại khi gặp trạng thái chưa hoàn chỉnh, dùng retry có giới hạn và backoff.
- Dùng file lock hoặc giao thức đồng bộ ở cấp ứng dụng khi nhiều process cùng truy cập file.
- Với pipeline quan trọng, ghi manifest/version marker sau khi toàn bộ batch file đã sẵn sàng.

Rename thường được quan sát như entry rời khỏi một thư mục và entry xuất hiện trong thư mục khác; không có một event rename chuẩn riêng trong `StandardWatchEventKinds`. Đừng giả định provider sẽ phát chính xác một cặp delete/create hoặc luôn giữ thứ tự hai thông báo.

## 11. Theo dõi đệ quy và vòng đời thư mục con

Đăng ký thư mục cha không tự động đăng ký các thư mục con hiện có hoặc được tạo sau này. Để theo dõi cây thư mục:

1. Duyệt cây hiện có và đăng ký từng thư mục.
2. Khi nhận `ENTRY_CREATE`, kiểm tra entry có phải thư mục hay không; nếu có, đăng ký thư mục đó và toàn bộ thư mục con hiện tại.
3. Khi nhận `OVERFLOW`, scan lại cây và đăng ký bổ sung mọi thư mục chưa có key.
4. Khi key không còn hợp lệ, xóa mapping key; khi thư mục bị xóa, dọn trạng thái ứng dụng và các mapping con không còn dùng.
5. Nếu thư mục được di chuyển hoặc đổi tên, `WatchKey.watchable()` vẫn trả đối tượng ban đầu nhưng path đó có thể không còn hợp lệ. Kiểm tra lại filesystem và đăng ký path mới nếu cần.

Không đi theo symbolic link một cách vô điều kiện khi duyệt cây. Mặc định `Files.walkFileTree` không theo symbolic link; nếu bật `FOLLOW_LINKS`, cần phát hiện chu trình và giới hạn phạm vi để tránh theo dõi ra ngoài root ngoài ý muốn.

## 12. `cancel`, `close` và shutdown an toàn

`WatchKey.cancel()` hủy một đăng ký. Sau khi gọi, key luôn invalid; nếu key đã nằm trong hàng đợi thì nó vẫn ở đó cho đến khi consumer lấy ra. Event pending có thể vẫn được lấy bằng `pollEvents()` sau khi cancel. Vì vậy, khi nhận key không còn trong bảng quản lý, hãy bỏ qua hoặc hủy key thay vì tiếp tục xử lý như một thư mục đang hoạt động.

`WatchService.close()` đóng toàn bộ service và làm mất hiệu lực mọi key liên quan. Nếu thread đang chờ trong `take()` hoặc `poll(timeout, unit)`, nó được đánh thức bằng `ClosedWatchServiceException`. Các thao tác tiếp theo trên service đã đóng cũng ném exception này. Dùng try-with-resources để đảm bảo service được đóng:

```java
try (WatchService watcher = Path.of("data").getFileSystem().newWatchService()) {
    // Register, take/poll và xử lý event.
} // close() được gọi tự động
```

Một thread quản lý có thể gọi `close()` để dừng thread consumer đang chờ. Consumer nên bắt `ClosedWatchServiceException` ở vòng lặp để kết thúc bình thường. Nếu consumer bị interrupt khi `take()` hoặc `poll(timeout, unit)`, `InterruptedException` được ném; truyền tiếp exception hoặc khôi phục interrupt status nếu bắt tại chỗ:

```java
try {
    WatchKey key = watcher.take();
    // Process key.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} catch (ClosedWatchServiceException closed) {
    return;
}
```

`cancel()` và `close()` có phạm vi khác nhau: cancel một key không đóng service hay các đăng ký khác; close service hủy toàn bộ đăng ký. Không đóng service ngay sau khi nhận event đầu tiên nếu worker khác còn cần sử dụng.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không gọi `reset()` | Key vẫn signalled, không được đưa lại vào queue như một key ready | Reset trong `finally` sau khi xử lý batch |
| Reset trước khi xử lý xong | Thread khác có thể xử lý cùng key trong khi batch trước chưa hoàn tất | Chỉ reset sau khi hoàn tất xử lý event của key |
| Bỏ qua `OVERFLOW` | Snapshot ứng dụng có thể thiếu hoặc thừa entry | Full scan và reconcile khi gặp overflow |
| Chỉ scan khi có `OVERFLOW` | Có thể bỏ lỡ thay đổi mà provider không phát hiện | Thêm reconciliation định kỳ nếu yêu cầu nhất quán cao |
| Coi `count()` là số lần ghi file | Sai số liệu nghiệp vụ | Xem count là số event lặp được quan sát/gộp |
| Ép mọi context thành `Path` | Có thể lỗi với `OVERFLOW` hoặc event khác | Kiểm tra kind trước; context overflow có thể null |
| Cho rằng watch đệ quy | Bỏ lỡ thay đổi trong thư mục con | Đăng ký từng thư mục và đăng ký thư mục mới |
| Đọc file ngay khi nhận `ENTRY_MODIFY` | Có thể đọc nội dung đang được ghi | Debounce, retry, lock hoặc atomic publish protocol |
| Giả định event có thứ tự hoặc không trùng | Trạng thái index sai khi event đến dồn hoặc provider khác | Xem event là hint và reconcile trạng thái thật |
| Chỉ theo dõi filesystem mạng | Có thể không nhận thay đổi từ máy khác | Poll/reconcile hoặc dùng giao thức thông báo riêng của hệ thống |
| Không xử lý key invalid | Tiếp tục giữ mapping của thư mục không còn được theo dõi | Kiểm tra kết quả `reset()` và `isValid()` |
| Không đóng service | Giữ tài nguyên native và thread chờ | Dùng try-with-resources hoặc quản lý shutdown tập trung |

## 14. Khi nào cần giải pháp khác?

`WatchService` phù hợp cho thông báo thay đổi gần thời gian thực với mục tiêu cập nhật trạng thái có thể reconcile. Nếu yêu cầu là không mất một transaction, không trùng một lần xử lý hoặc cần biết chính xác thứ tự thao tác, hãy dùng một nguồn sự thật bền vững hơn như message queue, event log, database change stream hoặc manifest do writer tạo. Có thể kết hợp WatchService để đánh thức consumer sớm, sau đó đọc manifest/event log để xác định công việc thực sự cần xử lý.

## Tài liệu tham khảo

- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html): hàng đợi key, `take`/`poll`, `close`, `OVERFLOW`, platform dependencies và Implementation Note về giới hạn event của JDK.
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html): trạng thái key, `pollEvents`, `reset`, `cancel` và `watchable`.
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html): `kind`, `count`, `context` và repeated events.
- [StandardWatchEventKinds — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html): `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY` và `OVERFLOW`.
- [Watchable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html): quy tắc đăng ký và việc `OVERFLOW` được tự động đăng ký.
- [FileSystem — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileSystem.html): tạo `WatchService` từ filesystem.
