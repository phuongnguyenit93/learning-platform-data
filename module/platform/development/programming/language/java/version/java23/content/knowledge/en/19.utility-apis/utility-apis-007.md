# API tiện ích

## Đồng bộ lại trạng thái thư mục sau `OVERFLOW`

`WatchService` cung cấp thông báo khi entry trong thư mục được tạo, xóa hoặc sửa đổi. Tuy nhiên, event không phải nhật ký thay đổi bền vững: provider có thể gộp event, giới hạn số event đang chờ hoặc bỏ event khi ứng dụng xử lý chậm. Khi nhận `StandardWatchEventKinds.OVERFLOW`, chương trình phải xem trạng thái cache hiện tại là **không còn đáng tin cậy** và đồng bộ lại từ filesystem.

Trong JDK 27, `WatchService`, `WatchKey`, `WatchEvent` và `StandardWatchEventKinds` vẫn là API ổn định thuộc `java.base`, có từ Java 7. Không cần preview flag hay incubator module. Bài này tập trung vào cách thiết kế reconciliation: full rescan, snapshot/diff, thu thập event đồng thời trong lúc scan, xử lý create/delete/rename và bảo đảm trạng thái cuối cùng hội tụ.

### 1. `OVERFLOW` có nghĩa gì?

`OVERFLOW` là event đặc biệt báo rằng một số event có thể đã bị mất hoặc bị loại bỏ. Nó không đại diện cho một file cụ thể và không thể dùng để suy ra thao tác nào đã xảy ra.

Các điểm cần nhớ theo JDK 27 API:

- Không cần đăng ký `OVERFLOW` trong `Path.register(...)`; watch service tự động theo dõi loại event này.
- `WatchEvent.Kind` của `OVERFLOW` là `WatchEvent.Kind<Object>`, không phải `WatchEvent<Path>`.
- `event.context()` của `OVERFLOW` phụ thuộc implementation và có thể là `null`; không cast nó thành `Path`.
- `event.count()` có thể lớn hơn `1`. Không diễn giải count thành số file bị mất hoặc số thao tác cần phát lại.
- Khi đã nhận `OVERFLOW`, danh sách event thông thường trước đó không còn đủ để tái tạo chính xác trạng thái filesystem. Hãy đọc lại trạng thái thực tế.

JDK 27 Javadoc có implementation note: các implementation `WatchService` của JDK đệm tối đa 512 event đang chờ cho mỗi watchable object; khi vượt giới hạn, event đang chờ có thể bị loại bỏ và một `OVERFLOW` được đưa vào queue. Đây là ghi chú implementation, không phải giới hạn portable mà mọi provider bắt buộc phải dùng. Thuộc tính `jdk.nio.file.WatchService.maxEventsPerPoll` có thể thay đổi giới hạn mặc định của implementation JDK nếu đặt thành số nguyên dương. Tăng giới hạn có thể giảm tần suất overflow nhưng không thay thế reconciliation.

### 2. Vì sao phải full rescan?

Giả sử cache đang lưu ba file `a.txt`, `b.txt`, `c.txt`. Trong khi watcher bị chậm, filesystem thực hiện các thao tác:

1. Tạo `d.txt`.
2. Sửa `a.txt`.
3. Xóa `b.txt`.
4. Đổi tên `c.txt` thành `report.txt`.

Nếu một phần event bị mất, cache có thể không biết file nào được tạo, file nào bị xóa, hoặc `c.txt` đã chuyển sang tên mới. Cố đoán từ những event còn lại có thể để lại file ma trong cache hoặc bỏ sót file mới.

`OVERFLOW` nên được hiểu là **yêu cầu đồng bộ lại toàn bộ phạm vi được theo dõi**. Với một watch key đại diện cho một thư mục, có thể scan lại thư mục đó. Với watcher đệ quy theo dõi cả cây thư mục, cách an toàn thường là scan lại root hoặc subtree mà ứng dụng có thể xác định chắc chắn.

Full rescan xây dựng lại snapshot từ filesystem hiện tại. So sánh snapshot mới với snapshot cũ cho phép xác định:

- Entry chỉ xuất hiện trong snapshot mới: tạo mới.
- Entry chỉ có trong snapshot cũ: đã bị xóa.
- Entry có ở cả hai nhưng thuộc tính quan sát được thay đổi: sửa đổi.
- Entry có cùng định danh file nhưng đường dẫn thay đổi: có thể là rename/move, nếu filesystem cung cấp định danh đủ tin cậy.

Snapshot phản ánh trạng thái hiện tại. Nó không thể tái tạo mọi thao tác trung gian đã xảy ra trong thời gian event bị mất; ví dụ file được tạo rồi xóa trước khi scan thì không xuất hiện trong snapshot cuối. Nếu nghiệp vụ cần lưu mọi thao tác, cần một journal/audit log ở phía tạo dữ liệu, không thể dùng `WatchService` làm event log bền vững.

### 3. Snapshot là nguồn sự thật, event là tín hiệu invalidation

Thiết kế dễ hội tụ nhất là xem filesystem là nguồn sự thật và xem event như tín hiệu cho biết phần nào của snapshot có thể đã cũ.

Một snapshot có thể dùng cấu trúc:

```java
record EntryState(
    boolean directory,
    boolean regularFile,
    boolean symbolicLink,
    long size,
    java.nio.file.attribute.FileTime modified,
    Object fileKey
) { }

Map<Path, EntryState> snapshot;
```

Key nên là đường dẫn tương đối đã chuẩn hóa so với root được theo dõi. Value lưu các thuộc tính phù hợp với nghiệp vụ: loại entry, kích thước, thời gian sửa đổi, file key hoặc checksum nội dung nếu cần.

Không có fingerprint metadata nào bảo đảm phát hiện mọi thay đổi nội dung trên mọi filesystem:

- `size` và `lastModifiedTime` có thể không đổi trong một số trường hợp hoặc có độ phân giải thời gian khác nhau giữa provider.
- `BasicFileAttributes.fileKey()` có thể trả `null`; tính duy nhất của file key chỉ được bảo đảm khi filesystem và file không thay đổi.
- Nếu cần xác định nội dung chính xác, phải đọc/hash nội dung; chi phí I/O có thể lớn.

Hãy chọn fingerprint theo mục tiêu: file index có thể chỉ cần path, size và mtime; hệ thống đồng bộ nội dung có thể cần hash; hệ thống nhận diện file qua rename có thể dùng file key như gợi ý nhưng không được phụ thuộc tuyệt đối vào nó.

### 4. Tránh race giữa full scan và event mới

Một lỗi phổ biến là dừng event loop để scan. Trong lúc scan, filesystem vẫn thay đổi; queue của watch service tiếp tục tích lũy event và có thể lại overflow. Một lỗi khác là thay snapshot bằng kết quả scan rồi bỏ qua các event đã đến trong lúc scan. Khi đó thay đổi xảy ra sau khi scanner đi qua một thư mục có thể bị mất khỏi cache.

Giải pháp là tách **event pump** khỏi **scanner** và dùng một coordinator tuần tự hóa mọi cập nhật trạng thái:

1. Event pump liên tục gọi `take()`, lấy `pollEvents()` và `reset()` key. Nó chỉ chuyển event thành thông điệp nhanh, không chạy full scan trên thread này.
2. Khi nhận `OVERFLOW`, coordinator đánh dấu phạm vi cần rescan và khởi chạy một full scan ở worker riêng.
3. Trong lúc scan, event pump vẫn hoạt động. Coordinator gom các path bị ảnh hưởng vào một tập invalidation; nếu có `OVERFLOW` mới, đánh dấu cần scan thêm một lần.
4. Scanner tạo một snapshot candidate riêng. Không sửa snapshot đang được consumer sử dụng trong lúc scan.
5. Khi scan hoàn tất, coordinator công bố candidate bằng một lần thay snapshot nguyên tử/tuần tự. Sau đó đọc lại filesystem cho các path đã bị invalidation trong thời gian scan.
6. Nếu trong lúc scan có `OVERFLOW` khác, chạy một vòng full rescan tiếp theo. Không bỏ cờ dirty chỉ vì một scan vừa kết thúc.
7. Event đến sau thời điểm công bố snapshot được xử lý như invalidation trên snapshot mới.

Điểm then chốt: event nhận được trong cửa sổ scan phải được **replay như yêu cầu đọc lại trạng thái hiện tại của path**, không phải áp dụng mù quáng thao tác cũ. Ví dụ event `ENTRY_DELETE` có thể đã cũ vì file được tạo lại trước khi coordinator xử lý; đọc filesystem sẽ thấy file hiện đang tồn tại và giữ entry trong snapshot.

Một coordinator single-thread hoặc actor giúp định nghĩa rõ ranh giới giữa “event trong scan” và “event sau khi công bố snapshot”. Scanner chỉ gửi thông điệp `ScanCompleted`; event pump chỉ gửi thông điệp `Changed` hoặc `Overflow`. Coordinator là nơi duy nhất thay snapshot và phát diff.

### 5. Trình tự khởi động để không tạo khoảng trống theo dõi

Khi khởi động watcher lần đầu, đăng ký root trước khi scan:

1. Tạo `WatchService`.
2. Đăng ký root với `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY`.
3. Khởi động event pump ngay để bắt đầu lấy event.
4. Chạy full scan đầu tiên và xây snapshot candidate.
5. Công bố snapshot, rồi replay các invalidation đã nhận trong lúc scan.

Nếu scan trước rồi mới đăng ký root, file có thể được tạo hoặc xóa giữa hai bước và không nằm trong snapshot cũng không có event để sửa cache. Đăng ký trước giúp thay đổi sau thời điểm đăng ký được ghi nhận hoặc dẫn đến `OVERFLOW`; scan sau đó cung cấp baseline.

Với watcher đệ quy, `WatchService` chỉ đăng ký từng thư mục; không tự động theo dõi mọi thư mục con. Khi duyệt cây, đăng ký mỗi thư mục trong `preVisitDirectory` trước khi đi vào các entry con. Khi nhận `ENTRY_CREATE` cho một thư mục mới, đăng ký thư mục đó trước khi scan các con của nó.

### 6. Đăng ký thư mục trước khi duyệt nội dung

Ví dụ helper dưới đây minh họa cách scan cây và đăng ký từng thư mục. Ví dụ giả định một event pump khác vẫn đang tiêu thụ `WatchService` và coordinator sẽ xử lý event phát sinh trong lúc scan.

```java
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record EntryState(
    boolean directory,
    boolean regularFile,
    boolean symbolicLink,
    long size,
    java.nio.file.attribute.FileTime modified,
    Object fileKey
) {
    static EntryState from(BasicFileAttributes attrs) {
        return new EntryState(
            attrs.isDirectory(),
            attrs.isRegularFile(),
            attrs.isSymbolicLink(),
            attrs.size(),
            attrs.lastModifiedTime(),
            attrs.fileKey()
        );
    }
}

record ScanResult(
    Map<Path, EntryState> entries,
    Set<Path> directories
) { }

final class DirectoryScanner {
    static ScanResult scanAndRegister(
            Path root,
            WatchService watcher,
            Map<Path, WatchKey> registrations) throws IOException {

        Path absoluteRoot = root.toAbsolutePath().normalize();
        Map<Path, EntryState> entries = new HashMap<>();
        Set<Path> directories = new HashSet<>();

        Files.walkFileTree(absoluteRoot, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult preVisitDirectory(
                    Path dir, BasicFileAttributes attrs) throws IOException {

                Path normalized = dir.toAbsolutePath().normalize();
                directories.add(normalized);

                WatchKey oldKey = registrations.get(normalized);
                if (oldKey == null || !oldKey.isValid()) {
                    WatchKey newKey = normalized.register(
                        watcher,
                        ENTRY_CREATE,
                        ENTRY_DELETE,
                        ENTRY_MODIFY
                    );
                    registrations.put(normalized, newKey);
                }

                Path relative = absoluteRoot.relativize(normalized);
                entries.put(relative, EntryState.from(attrs));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) {

                Path relative = absoluteRoot.relativize(
                    file.toAbsolutePath().normalize()
                );
                entries.put(relative, EntryState.from(attrs));
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file, IOException error) throws IOException {
                // Không công bố snapshot thiếu entry như thể chúng đã bị xóa.
                throw error;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                return FileVisitResult.CONTINUE;
            }
        });

        return new ScanResult(Map.copyOf(entries), Set.copyOf(directories));
    }
}
```

`Files.walkFileTree` gọi `preVisitDirectory` trước khi duyệt các entry trong thư mục, nên đây là điểm thích hợp để đăng ký watch key. Mặc định, phương thức không theo symbolic link; nếu bật `FOLLOW_LINKS`, phải có chính sách chống vòng lặp và kiểm soát phạm vi link rõ ràng.

Đây là phần scan candidate, chưa phải toàn bộ coordinator. Trong ứng dụng thật, chỉ một thread nên sở hữu `registrations` hoặc map phải được bảo vệ đồng bộ. Nếu scan lỗi do `NoSuchFileException`, `AccessDeniedException` hoặc lỗi I/O khác, giữ snapshot cũ, đánh dấu phạm vi chưa chắc chắn và retry. Không dùng snapshot thiếu dữ liệu để phát một loạt delete giả.

### 7. Event pump: không cast `OVERFLOW` thành path

`WatchEvent.context()` của event create/delete/modify là đường dẫn tương đối từ thư mục đã đăng ký. Dùng `key.watchable()` để biết thư mục gốc của key rồi resolve context:

```java
import static java.nio.file.StandardWatchEventKinds.OVERFLOW;
import static java.nio.file.StandardWatchEventKinds.ENTRY_CREATE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_DELETE;
import static java.nio.file.StandardWatchEventKinds.ENTRY_MODIFY;

import java.nio.file.Path;
import java.nio.file.WatchEvent;
import java.nio.file.WatchKey;
import java.nio.file.WatchService;

interface Coordinator {
    void overflow(Path watchedDirectory);
    void changed(WatchEvent.Kind<?> kind, Path affected, int count);
    void registrationLost(Path watchedDirectory);
}

final class WatchLoop {
    static void run(WatchService watcher, Path root, Coordinator coordinator)
            throws InterruptedException {

        Path normalizedRoot = root.toAbsolutePath().normalize();

        while (!Thread.currentThread().isInterrupted()) {
            WatchKey key = watcher.take();
            Path watchedDirectory = ((Path) key.watchable())
                .toAbsolutePath()
                .normalize();

            for (WatchEvent<?> event : key.pollEvents()) {
                WatchEvent.Kind<?> kind = event.kind();

                if (kind == OVERFLOW) {
                    // Context có thể null và không đại diện cho một file.
                    coordinator.overflow(watchedDirectory);
                    continue;
                }

                if (kind == ENTRY_CREATE
                        || kind == ENTRY_DELETE
                        || kind == ENTRY_MODIFY) {
                    @SuppressWarnings("unchecked")
                    WatchEvent<Path> pathEvent = (WatchEvent<Path>) event;

                    Path relative = pathEvent.context();
                    Path affected = watchedDirectory.resolve(relative)
                        .toAbsolutePath()
                        .normalize();

                    if (affected.startsWith(normalizedRoot)) {
                        coordinator.changed(kind, affected, pathEvent.count());
                    } else {
                        coordinator.overflow(normalizedRoot);
                    }
                } else {
                    // Event kind riêng của provider: bảo thủ bằng cách rescan.
                    coordinator.overflow(watchedDirectory);
                }
            }

            // Phải reset để key có thể được signal lại.
            if (!key.reset()) {
                coordinator.registrationLost(watchedDirectory);
            }
        }
    }
}
```

`WatchKey` có trạng thái ready và signalled. Khi event đầu tiên đến, key được đưa vào queue; key tiếp tục ở trạng thái signalled cho đến khi gọi `reset()`. Event đến trong lúc key đang signalled vẫn được tích lũy, nhưng không tạo thêm một key entry trong queue. `pollEvents()` lấy và xóa toàn bộ event đang chờ. Khi gọi `reset()`, nếu vẫn còn event mới chờ xử lý, key được đưa lại vào queue ngay; nếu không, key trở về ready. Vì vậy, hãy drain event trước rồi mới reset, và chỉ có một consumer xử lý/reset một key tại một thời điểm.

`Coordinator` ở đây là abstraction của ứng dụng, nhận event và đưa chúng vào hàng đợi xử lý tuần tự. `changed(...)` nên enqueue nhanh, không đọc file lớn hoặc scan thư mục ngay trên event pump. Nếu xử lý nặng trước khi reset key, event pump có thể chậm và làm tăng khả năng overflow.

Trước khi dùng `affected`, kiểm tra nó nằm trong root được phép theo dõi (`affected.startsWith(root)`) và chuẩn hóa theo quy tắc path của filesystem. `context()` là relative path, không phải absolute path. Không nối chuỗi thủ công để tạo đường dẫn.

### 8. Snapshot/diff sau full rescan

Giả sử snapshot cũ và mới đều là map theo relative path:

| So sánh | Diễn giải |
|---|---|
| Không có trong cũ, có trong mới | `CREATE` |
| Có trong cũ, không có trong mới | `DELETE` |
| Có trong cả hai, fingerprint khác | `MODIFY` hoặc thay đổi metadata |
| Có trong cả hai, fingerprint giống | Không có thay đổi quan sát được |

Diff chỉ hợp lệ khi scan hoàn tất và phạm vi scan được coi là đầy đủ. Nếu scan thất bại giữa chừng, không được xem những entry chưa thăm là đã bị xóa. Hãy giữ snapshot trước đó và retry phần chưa chắc chắn hoặc full scan lại.

Có thể công bố snapshot bất biến bằng `Map.copyOf(candidate)` rồi thay tham chiếu snapshot trong một thao tác đồng bộ hoặc qua `AtomicReference`. Consumer đọc snapshot sẽ thấy toàn bộ trạng thái cũ hoặc toàn bộ trạng thái mới, không thấy map đang được scanner cập nhật dở.

Nếu consumer thực hiện side effect từ diff, thao tác nên idempotent. Ví dụ upsert theo relative path và xóa theo key giúp một invalidation lặp lại không làm sai dữ liệu. Không dựa vào việc mỗi `ENTRY_MODIFY` chỉ xuất hiện đúng một lần.

### 9. Event trong khi scan: replay bằng invalidation

Một coordinator có thể mô hình hóa trạng thái như sau:

```text
HEALTHY
  OVERFLOW -> SCANNING

SCANNING
  CREATE/DELETE/MODIFY -> thêm path vào pendingPaths
  OVERFLOW             -> rescanAgain = true
  ScanCompleted        -> publish snapshot, chuyển sang REPLAY
  ScanFailed           -> giữ snapshot cũ, giữ dirty, retry

REPLAY
  pendingPaths         -> đọc lại trạng thái hiện tại của từng path/subtree
  OVERFLOW             -> rescanAgain = true
  hết pending           -> HEALTHY hoặc SCANNING nếu rescanAgain
```

Coordinator phải là nơi tuần tự hóa `ScanCompleted` và event mới. Trong lúc `SCANNING`, mọi event được ghi vào `pendingPaths`, không áp dụng lên snapshot cũ. Khi coordinator xử lý `ScanCompleted`, nó công bố snapshot candidate rồi replay các path đã tích lũy. Event được nhận sau khi snapshot đã công bố sẽ được xử lý trên snapshot mới.

Nếu event đến sau khi scanner đã đi qua path nhưng trước khi snapshot được công bố, path đó nằm trong `pendingPaths` và được đọc lại. Nếu event được tạo trong lúc scan nhưng watcher chỉ đọc được sau khi snapshot đã công bố, nó sẽ đi theo nhánh event bình thường và cũng được đọc lại. Vì vậy, event pump phải tiếp tục chạy suốt thời gian scan.

Nếu coordinator dùng queue có giới hạn và queue nội bộ đầy, không được âm thầm bỏ event. Hãy gộp các path vào một dirty root hoặc đặt cờ `rescanRequired`, sau đó thực hiện full rescan. Hàng đợi không giới hạn có thể làm ứng dụng tăng bộ nhớ vô hạn khi producer nhanh hơn consumer; tập path invalidation có thể được coalesce để giảm bộ nhớ.

### 10. Xử lý create, delete và modify

Sau khi snapshot đã có baseline, event thông thường có thể được xử lý bằng cách đọc lại path thay vì áp dụng trực tiếp kind:

| Event | Cách reconciliation |
|---|---|
| `ENTRY_CREATE` | Đọc thuộc tính path hiện tại. Nếu là directory, đăng ký directory trước khi scan subtree. Nếu path đã bị xóa trước khi xử lý event, không thêm entry. |
| `ENTRY_DELETE` | Kiểm tra filesystem hiện tại. Nếu path không còn tồn tại, xóa path và descendants khỏi snapshot; nếu path đã được tạo lại, giữ entry mới. Hủy watch key của các directory đã mất. |
| `ENTRY_MODIFY` | Đọc lại metadata/nội dung theo yêu cầu. Không coi `count()` là số phiên bản file; nhiều event có thể được gộp. |
| `OVERFLOW` | Đánh dấu phạm vi dirty và chạy full rescan; không cố suy ra path từ context. |

Một file có thể bị tạo rồi xóa trước khi event được xử lý. Nếu code áp dụng tuần tự `CREATE` rồi `DELETE` dựa trên event cũ, trạng thái cuối có thể sai khi file đã được tạo lại lần nữa. Đọc filesystem hiện tại giúp các thao tác xử lý lặp lại trở nên an toàn hơn.

### 11. Rename và move không có event kind riêng

`StandardWatchEventKinds` chỉ định nghĩa `ENTRY_CREATE`, `ENTRY_DELETE`, `ENTRY_MODIFY` và `OVERFLOW`; không có `ENTRY_RENAME`.

Khi entry được đổi tên hoặc chuyển qua ranh giới thư mục đang theo dõi, provider có thể báo `ENTRY_DELETE` ở thư mục cũ và `ENTRY_CREATE` ở thư mục mới. JDK 27 Javadoc mô tả create event cũng có thể được phát khi entry được rename vào thư mục; delete event có thể được phát khi entry được rename ra khỏi thư mục.

Vì vậy, xử lý portable nên coi rename là delete + create:

- Snapshot diff thấy path cũ biến mất và path mới xuất hiện.
- Nếu cả hai entry có `fileKey()` khác `null` và bằng nhau, có thể phân loại đó là rename/move.
- Nếu file key không có hoặc không đáng tin cậy, phát delete/create độc lập.
- Không ghép rename chỉ dựa trên cùng tên file, kích thước hoặc mtime.

`fileKey()` không phải định danh toàn cục hoặc bền vững: có thể không được hỗ trợ, có thể bị tái sử dụng sau khi file bị xóa và chỉ được bảo đảm duy nhất khi filesystem và file giữ nguyên trạng thái. Nếu nghiệp vụ bắt buộc nhận diện rename chính xác, cần metadata ID do ứng dụng quản lý hoặc journal riêng.

### 12. Theo dõi cây thư mục và quản lý watch key

`WatchService` đăng ký từng directory, không tự động theo dõi recursive tree. Khi tạo directory mới:

1. Parent directory đã được đăng ký sẽ phát hiện `ENTRY_CREATE` cho directory con (nếu provider quan sát được thay đổi).
2. Đăng ký directory con với `WatchService` ngay khi phát hiện.
3. Scan directory con sau khi đăng ký để lấy nội dung hiện tại.
4. Event của directory con trong lúc scan được đưa vào pending invalidation.

Khi directory bị xóa hoặc move ra ngoài root, loại bỏ snapshot của toàn bộ subtree và hủy các key tương ứng. Nếu `key.reset()` trả về `false`, key không còn hợp lệ: bỏ mapping, đánh dấu parent/root dirty và đăng ký lại nếu directory vẫn tồn tại. `WatchKey.watchable()` vẫn trả về object đã đăng ký kể cả sau khi key bị cancel; nếu directory đã move/rename, path đó có thể không còn trỏ tới directory hiện tại.

Không giả định key luôn bị cancel khi directory được move hoặc rename. Hành vi cụ thể phụ thuộc filesystem provider. Khi phát hiện registration không còn đúng với cây thư mục hiện tại, rebuild mapping từ snapshot và đăng ký lại những directory còn tồn tại.

### 13. Scan không nhất quán và file đang được ghi

Full scan không phải filesystem transaction. Trong khi `walkFileTree` đang chạy, một chương trình khác có thể tạo, xóa, rename hoặc ghi file. Vì thế snapshot candidate có thể phản ánh các thời điểm hơi khác nhau giữa những directory khác nhau.

Để hạn chế sai lệch:

- Giữ event pump hoạt động và replay mọi path được báo trong lúc scan.
- Nếu gặp `NoSuchFileException` do entry biến mất giữa lúc enumerate và đọc attributes, đánh dấu parent dirty và retry; không phát delete chỉ từ lỗi đọc tạm thời.
- Nếu gặp `AccessDeniedException` hoặc lỗi duyệt directory, coi scan là incomplete. Không publish candidate như snapshot hoàn chỉnh.
- Nếu file đang được ghi, `ENTRY_MODIFY` không bảo đảm writer đã hoàn tất. Đợi tín hiệu hoàn tất ở tầng ứng dụng, dùng lock nếu phù hợp, hoặc yêu cầu producer ghi file tạm rồi move/rename nguyên tử sang tên chính thức.
- Nếu cần snapshot nhất quán theo phiên bản nội dung, đọc file theo giao thức ứng dụng có version/hash/manifest; chỉ metadata filesystem không đủ để chứng minh nội dung không đổi trong lúc đọc.

Ví dụ producer có thể ghi `orders.csv.tmp`, flush/close file, sau đó move thành `orders.csv`. Consumer chỉ xử lý tên chính thức. `StandardCopyOption.ATOMIC_MOVE` có thể được yêu cầu nếu filesystem hỗ trợ; ứng dụng cần xử lý `AtomicMoveNotSupportedException` và có fallback phù hợp. Dù vậy, event notification vẫn chỉ là tín hiệu để consumer kiểm tra file.

### 14. Symbolic link và phạm vi scan

`Files.walkFileTree(root, visitor)` mặc định không theo symbolic link. Khi không bật `FOLLOW_LINKS`, symbolic link được xem là entry riêng và không tự mở rộng phạm vi scan ra ngoài root. Đây thường là lựa chọn an toàn cho watcher thư mục.

Nếu bật `FOLLOW_LINKS`, phải thiết kế thêm:

- Chống vòng lặp symbolic link.
- Giới hạn cây được theo dõi để không vô tình quét ngoài root.
- Quy tắc xử lý link trỏ đến file hoặc directory không còn tồn tại.
- Chính sách đăng ký watch cho target directory và xử lý nhiều link trỏ cùng target.

Nên thống nhất một chính sách symbolic link cho cả snapshot, event handler và downstream consumer. Dùng `NOFOLLOW_LINKS` khi đọc attributes nếu muốn fingerprint chính entry link thay vì target.

### 15. Khi nào trạng thái được xem là đã hội tụ?

Sau một overflow, không thể tuyên bố cache đã đồng bộ chỉ vì full scan đầu tiên hoàn tất. Cần tính cả event phát sinh trong scan và overflow mới.

Trạng thái có thể xem là hội tụ khi:

1. Có một full scan hoàn tất trên toàn bộ phạm vi cần quản lý.
2. Snapshot candidate được công bố nguyên tử.
3. Mọi invalidation đã nhận trong cửa sổ scan đã được replay hoặc đã dẫn đến một scan mới.
4. Không còn `OVERFLOW` mới đang chờ xử lý và không còn dirty path chưa reconcile.
5. Event pump tiếp tục hoạt động để xử lý thay đổi tiếp theo.

Nếu filesystem tiếp tục thay đổi liên tục, không có thời điểm hữu hạn nào bảo đảm snapshot phản ánh một trạng thái “cuối cùng” ổn định. Hội tụ là bảo đảm eventual: khi thay đổi ngừng trong một khoảng đủ để event được nhận và scan/replay hoàn tất, snapshot sẽ khớp filesystem trong phạm vi provider có thể quan sát.

Đối với filesystem remote hoặc provider không bảo đảm phát hiện mọi thay đổi, event stream không đủ để chứng minh hội tụ. Dùng periodic full scan như một lớp kiểm tra bổ sung, hoặc chọn cơ chế đồng bộ có journal/version ở phía server. JDK Javadoc nói rõ việc phát hiện thay đổi trên remote storage là implementation-specific và không bắt buộc phải phát hiện thay đổi do hệ thống remote thực hiện.

### 16. Kiến trúc tham khảo

```mermaid
flowchart TD
    A[WatchService.take] --> B[pollEvents]
    B --> C{Event kind}
    C -->|CREATE DELETE MODIFY| D[Queue path invalidation]
    C -->|OVERFLOW| E[Mark root or subtree dirty]
    D --> F[Single coordinator]
    E --> F
    F --> G{Scan in progress?}
    G -->|No and dirty| H[Start background full scan]
    G -->|Yes| I[Accumulate pending paths and overflow flag]
    H --> J[Build candidate snapshot]
    J --> K[Publish snapshot and diff]
    K --> L[Replay pending paths from filesystem]
    I --> L
    L --> M{Overflow again or dirty?}
    M -->|Yes| H
    M -->|No| N[Healthy and keep watching]
```

Event pump không làm scan đồng bộ. Coordinator quản lý cờ `scanInProgress`, `rescanAgain`, tập `pendingPaths` và snapshot hiện tại. Scanner chỉ tạo candidate rồi gửi kết quả về coordinator. Cách phân vai này tránh việc một thread vừa chờ event vừa bị giữ lâu trong I/O scan.

### 17. Những giới hạn không nên bỏ qua

| Giới hạn | Hệ quả thiết kế |
|---|---|
| Event order và thời điểm phát phụ thuộc provider | Không dựa vào thứ tự tuyệt đối giữa nhiều path; đọc lại trạng thái hiện tại. |
| Nhiều event modify có thể được gộp | `count()` chỉ là số lần event được quan sát/gộp, không phải version file. |
| File ngắn hạn có thể không được polling provider phát hiện | Snapshot scan hoặc periodic reconciliation cần thiết nếu phải thấy trạng thái cuối. |
| Thay đổi từ remote system không bắt buộc được phát hiện | Cần periodic scan hoặc giao thức đồng bộ phía server. |
| `OVERFLOW` context có thể null | Chỉ dùng watch key để xác định phạm vi cần rescan. |
| `reset()` trả false khi key invalid | Xóa registration mapping và reconcile directory/parent. |
| File có thể đang được writer cập nhật khi event đến | Chờ hoàn tất ở tầng ứng dụng; không đọc nội dung như thể đã commit. |
| Queue nội bộ của ứng dụng có thể đầy | Coalesce invalidation hoặc nâng thành full rescan; không âm thầm drop. |

### 18. Quy trình triển khai đề xuất

1. Tạo `WatchService`, đăng ký root trước lần scan đầu tiên và khởi động event pump.
2. Dùng `Files.walkFileTree` để tạo snapshot candidate; đăng ký mỗi directory trong `preVisitDirectory`.
3. Lưu snapshot theo relative path và fingerprint phù hợp; thống nhất chính sách symbolic link.
4. Với event thường, enqueue invalidation; không coi event là một lệnh cập nhật chắc chắn.
5. Với `OVERFLOW`, đánh dấu root/subtree dirty và chạy full scan nền.
6. Trong lúc scan, tiếp tục nhận event và gom path bị ảnh hưởng; nếu overflow lặp lại, đặt cờ `rescanAgain`.
7. Chỉ publish snapshot nếu scan hoàn tất; diff old/new rồi replay các path pending bằng cách đọc filesystem hiện tại.
8. Xử lý create directory bằng cách register trước khi scan subtree; xử lý delete bằng cách xóa snapshot descendants và cancel key.
9. Xử lý rename dưới dạng delete/create; chỉ suy luận rename khi có định danh đủ tin cậy.
10. Retry scan incomplete; không biến lỗi quyền truy cập hoặc race tạm thời thành delete.
11. Dùng periodic full scan khi provider/remote filesystem không bảo đảm event đầy đủ.
12. Kiểm thử overflow lặp lại, tạo/xóa/rename trong lúc scan, queue nội bộ đầy, directory bị move và file được ghi chưa hoàn tất.

### Tài liệu tham khảo chính thức

- [WatchService — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchService.html)
- [WatchKey — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchKey.html)
- [WatchEvent — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/WatchEvent.html)
- [StandardWatchEventKinds — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardWatchEventKinds.html)
- [Watchable — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Watchable.html)
- [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [BasicFileAttributes — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html)
- [FileVisitor — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/FileVisitor.html)
- [Watching a Directory for Changes — Java Tutorials](https://docs.oracle.com/javase/tutorial/essential/io/notification.html)
