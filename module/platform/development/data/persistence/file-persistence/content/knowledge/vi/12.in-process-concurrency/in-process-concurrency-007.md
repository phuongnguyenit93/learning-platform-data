# Phối hợp thay thế tệp với bộ nhớ đệm và người đọc

Một ứng dụng Java có thể lưu dữ liệu trong tệp và đồng thời giữ bản sao dữ liệu trong bộ nhớ để đọc nhanh. Khi cập nhật, ứng dụng thường phải thay thế tệp trên đĩa, làm mới cache và bảo đảm các thread đang đọc không nhận một trạng thái pha trộn giữa phiên bản cũ và mới.

Ba thao tác này có thời điểm hoàn tất khác nhau. `Files.move(..., ATOMIC_MOVE)` có thể thay đổi tên tệp nguyên tử theo provider; cập nhật cache là một thao tác trong bộ nhớ; reader có thể đang giữ dữ liệu đã đọc hoặc một handle mở tới tệp cũ. Nếu không có giao thức phối hợp, một thread có thể đọc cache cũ trong khi thread khác đọc tệp mới, hoặc cache có thể được cập nhật trước khi tệp được publish thành công.

Bài này tập trung vào đồng bộ trong một JVM: cách dùng khóa đọc/ghi, snapshot bất biến, thứ tự publish tệp và cache, xử lý nhiều writer, reader đang hoạt động và các giới hạn khi có tiến trình khác cùng truy cập thư mục.

## 1. Những trạng thái cần giữ nhất quán

Giả sử ứng dụng quản lý `settings.json` và cache nội dung đã parse:

```text
                    ┌────────────────────┐
Reader thread ─────>│ In-memory cache     │
                    │ generation = 12     │
                    └────────────────────┘

                    ┌────────────────────┐
Disk reader ───────>│ settings.json      │
                    │ generation = 12     │
                    └────────────────────┘
```

Khi cập nhật sang generation 13, ứng dụng cần phối hợp ít nhất ba trạng thái:

- **Tệp hiện hành:** nội dung mà đường dẫn chính đang trỏ tới.
- **Cache hiện hành:** đối tượng trong bộ nhớ mà reader dùng để trả kết quả.
- **Reader đang hoạt động:** thread có thể đã lấy snapshot cũ hoặc đang đọc từ một handle đã mở.

Một số trạng thái lệch có thể xảy ra:

| Tệp trên đĩa | Cache trong JVM | Nguyên nhân hoặc hậu quả |
|---|---|---|
| Cũ | Cũ | Trạng thái ổn định trước cập nhật |
| Cũ | Mới | Cache được cập nhật trước khi move; reader thấy dữ liệu chưa được publish |
| Mới | Cũ | Move đã thành công nhưng cache chưa được cập nhật; hai đường đọc cho kết quả khác nhau |
| Mới | Mới | Trạng thái ổn định sau publish |
| Một phần | Bất kỳ | Ghi trực tiếp lên tệp đích hoặc publish một tệp chưa hoàn chỉnh |

Mục tiêu là xác định một điểm công bố rõ ràng và bắt buộc mọi reader trong tiến trình tuân thủ cùng giao thức.

## 2. Atomic move không đồng bộ cache

`ATOMIC_MOVE` nói về tính nguyên tử của thao tác đổi tên theo khả năng của filesystem provider. Nó không tự:

- cập nhật object cache trong heap;
- thông báo cho các thread đang giữ snapshot cũ;
- đóng `InputStream` hoặc `FileChannel` mà reader đã mở;
- ngăn một thread đọc cache trong lúc thread khác đọc tệp;
- phối hợp với một tiến trình Java khác.

Ví dụ, writer thay thế `settings.json` thành công. Reader A đã lấy `currentSettings` từ cache trước đó nên vẫn có thể sử dụng generation 12. Reader B mở đường dẫn sau move nên đọc generation 13. Điều này không nhất thiết sai: reader A có thể được phép hoàn tất trên snapshot cũ. Nhưng nếu nghiệp vụ yêu cầu mọi lần đọc bắt đầu sau commit phải thấy generation 13, ứng dụng cần định nghĩa và thực thi điểm commit trong API đọc.

Atomic move giải quyết một phần việc công bố ở filesystem. Khóa và cơ chế publish cache giải quyết tính nhất quán giữa các thread trong JVM.

## 3. Chọn mô hình reader và cache

Trước khi chọn khóa, hãy xác định reader lấy dữ liệu theo cách nào.

| Mô hình | Cách reader hoạt động | Vấn đề cần giải quyết |
|---|---|---|
| Cache-only | Reader lấy snapshot bất biến từ cache | Writer phải publish cache đúng thứ tự sau khi file move thành công |
| Read-from-file | Reader mở và đọc tệp mỗi lần | Reader phải phối hợp với move; handle mở lâu có thể giữ phiên bản cũ |
| Cache có fallback file | Reader thường dùng cache, đôi khi đọc lại tệp | Phải tránh fallback quan sát phiên bản khác với cache |
| Versioned immutable files | Reader lấy generation rồi đọc tệp phiên bản bất biến | Cần quản lý vòng đời phiên bản và không xóa khi reader còn dùng |

Một ứng dụng nên chọn một nguồn sự thật cho mỗi đường đọc. Nếu một số thread trả dữ liệu từ cache và số khác tự mở tệp mà không qua coordinator, chúng có thể quan sát hai generation khác nhau.

Với dữ liệu nhỏ hoặc vừa, cache-only với snapshot bất biến thường đơn giản. Với tệp lớn, reader có thể đọc từ file nhưng nên dùng khóa đọc hoặc lease/generation để giữ phiên bản ổn định trong suốt thời gian đọc.

## 4. Khóa đọc/ghi trong một JVM

`ReentrantReadWriteLock` cung cấp hai loại khóa:

- Read lock cho phép nhiều reader cùng giữ khóa.
- Write lock độc quyền, chỉ được cấp khi không còn reader hoặc writer khác giữ khóa.

Nếu mọi thao tác đọc và thay thế đều đi qua cùng một đối tượng coordinator, write lock tạo vùng loại trừ để writer publish tệp và cập nhật cache mà reader không chen vào giữa hai bước.

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class StoreGate {
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    <T> T read(CheckedSupplier<T> action) throws Exception {
        lock.readLock().lock();
        try {
            return action.get();
        } finally {
            lock.readLock().unlock();
        }
    }

    void write(CheckedRunnable action) throws Exception {
        lock.writeLock().lock();
        try {
            action.run();
        } finally {
            lock.writeLock().unlock();
        }
    }

    @FunctionalInterface
    interface CheckedSupplier<T> {
        T get() throws Exception;
    }

    @FunctionalInterface
    interface CheckedRunnable {
        void run() throws Exception;
    }
}
```

Read lock phù hợp khi reader phải đọc tệp hoặc lấy cache trong một thao tác cần được bảo vệ. Write lock phù hợp cho đoạn publish ngắn. Không nên giữ write lock trong lúc serialize, tải dữ liệu từ mạng hoặc thực hiện công việc lâu nếu có thể chuẩn bị trước khi vào critical section.

Khóa chỉ có tác dụng khi mọi thread cùng sử dụng đúng instance coordinator. Tạo một `ReentrantReadWriteLock` riêng cho mỗi request không phối hợp được gì giữa các request.

## 5. Chuẩn bị tệp mới bên ngoài critical section

Một cách giảm thời gian chặn reader là thực hiện các bước không làm thay đổi tệp đích ở bên ngoài write lock:

1. Serialize dữ liệu mới.
2. Tạo tệp tạm cùng thư mục với tệp đích.
3. Ghi hết byte, gọi `force(true)` và đóng channel.
4. Đọc lại, kiểm tra checksum và parse thử.
5. Chỉ sau khi tệp tạm hợp lệ mới lấy write lock để kiểm tra version và publish.

Trong lúc chuẩn bị, reader tiếp tục dùng cache hoặc tệp hiện hành cũ. Tệp tạm chưa được công bố nên không ảnh hưởng đến reader.

```mermaid
sequenceDiagram
    participant W as Writer
    participant T as Tệp tạm
    participant L as Write lock
    participant D as Tệp đích
    participant C as Cache
    participant R as Reader
    W->>T: Ghi, force và validate
    R->>C: Đọc snapshot cũ
    W->>L: Lấy write lock
    W->>D: Atomic move tệp tạm
    W->>C: Publish snapshot mới
    W->>L: Nhả write lock
    R->>C: Đọc snapshot mới
```

Khi writer lấy write lock, nó thực hiện kiểm tra version cuối cùng, atomic move, cập nhật cache rồi mới nhả khóa. Reader dùng read lock sẽ không quan sát khoảng giữa move và cập nhật cache.

## 6. Ví dụ coordinator với cache snapshot bất biến

Ví dụ sau giả định mọi reader trong JVM lấy dữ liệu qua `readSnapshot()`. Snapshot chỉ chứa `String`, là kiểu bất biến trong Java. Writer chuẩn bị tệp tạm trước, rồi publish tệp và cache dưới write lock.

```java
// Ví dụ dùng record, yêu cầu Java 16 trở lên.
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class CachedTextStore {
    record Snapshot(long generation, String text) {}

    private final Path target;
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();
    private Snapshot current;

    CachedTextStore(Path target, Snapshot initial) {
        if (target == null || initial == null) {
            throw new IllegalArgumentException("Target and initial snapshot are required");
        }
        this.target = target.toAbsolutePath().normalize();
        this.current = initial;
    }

    Snapshot readSnapshot() {
        lock.readLock().lock();
        try {
            return current;
        } finally {
            lock.readLock().unlock();
        }
    }

    void replace(long expectedGeneration, String newText) throws IOException {
        if (newText == null) {
            throw new IllegalArgumentException("newText is required");
        }

        byte[] bytes = newText.getBytes(StandardCharsets.UTF_8);
        Path parent = target.getParent();
        if (parent == null) {
            throw new IOException("Target must have a parent directory");
        }
        Files.createDirectories(parent);

        Path temporary = Files.createTempFile(
            parent, "." + target.getFileName() + ".", ".pending");
        boolean moved = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int count = channel.write(buffer);
                    if (count == 0) {
                        throw new IOException("Staged write made no progress");
                    }
                }
                channel.force(true);
            }

            // Kiểm tra kích thước tối thiểu; ứng dụng thực tế nên parse và
            // kiểm tra checksum/schema theo định dạng của nó.
            if (Files.size(temporary) != bytes.length) {
                throw new IOException("Staged file size mismatch");
            }

            lock.writeLock().lock();
            try {
                if (current.generation() != expectedGeneration) {
                    throw new java.util.ConcurrentModificationException(
                        "Store generation changed");
                }
                long nextGeneration = Math.addExact(expectedGeneration, 1);

                try {
                    Files.move(
                        temporary,
                        target,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING
                    );
                } catch (AtomicMoveNotSupportedException unsupported) {
                    throw new IOException(
                        "Atomic replacement is not supported", unsupported);
                }

                moved = true;
                current = new Snapshot(nextGeneration, newText);
            } finally {
                lock.writeLock().unlock();
            }
        } catch (IOException | RuntimeException failure) {
            if (!moved) {
                try {
                    Files.deleteIfExists(temporary);
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        }
    }
}
```

Các điểm quan trọng trong ví dụ:

- Serialize và ghi tệp tạm diễn ra trước write lock nên reader không bị chặn trong suốt quá trình I/O.
- `force(true)` được gọi trước publish để yêu cầu đồng bộ nội dung và metadata của tệp tạm.
- `expectedGeneration` ngăn writer cũ ghi đè kết quả của writer khác đã publish trước đó.
- Atomic move xảy ra trước khi `current` được thay bằng snapshot mới.
- Cache được cập nhật trong cùng write lock, nên reader tuân thủ read lock không thấy khoảng trạng thái lệch giữa file và cache.
- Nếu move thất bại, `current` giữ nguyên; tệp tạm được dọn trong nhánh xử lý lỗi. Lỗi cleanup được giữ lại dưới dạng suppressed exception.

Trong ứng dụng thật, validator cần đọc lại tệp tạm bằng charset strict, kiểm tra checksum, version và bất biến nghiệp vụ. Cũng cần xác minh provider hỗ trợ atomic replacement khi target đã tồn tại: khi dùng `ATOMIC_MOVE`, hành vi đối với target tồn tại có thể phụ thuộc implementation. Nếu provider không đáp ứng yêu cầu, không tự fallback sang copy rồi delete mà vẫn coi là atomic.

Ví dụ chưa đồng bộ directory metadata sau move. Nếu yêu cầu durability sau mất điện bao gồm directory entry, cần thêm adapter nền tảng đã được kiểm thử. Nếu bước directory sync thất bại sau move, tệp mới có thể đã hiển thị trong tiến trình nhưng durability của tên chưa được xác nhận; cache và trạng thái trả về phải phản ánh đúng tình huống đó.

## 7. Vì sao cập nhật cache phải xảy ra sau move?

Giả sử writer làm theo thứ tự ngược:

1. Gán cache thành generation 13.
2. Thực hiện atomic move.
3. Move thất bại do provider không hỗ trợ hoặc quyền bị từ chối.

Reader đã lấy cache generation 13 trong khi tệp đích vẫn là generation 12. Cache trở thành phiên bản chưa được publish.

Thứ tự đúng là:

1. Chuẩn bị và validate tệp tạm.
2. Vào write lock.
3. Kiểm tra expected generation.
4. Publish tệp bằng atomic move.
5. Cập nhật cache sang cùng generation.
6. Nhả write lock.

Nếu move thất bại trước khi hoàn tất, không cập nhật cache. Nếu lỗi xuất hiện ở bước sau move, cần phân biệt “tệp mới đã hiển thị” với “durability sau mất điện đã được xác nhận”. Không nên tự động quay cache về bản cũ khi tên đích đã trỏ tới bản mới; hãy đối chiếu generation trên tệp và reconcile.

## 8. Reader đang giữ snapshot cũ

Reader có thể đã lấy snapshot cũ trước khi writer publish. Có hai chính sách hợp lệ, tùy nghiệp vụ:

**Snapshot isolation:** reader được phép hoàn tất với snapshot mà nó đã lấy lúc bắt đầu. Reader mới sau commit sẽ nhận generation mới. Đây là mô hình dễ triển khai với dữ liệu bất biến.

**Latest-at-each-read:** mọi lần đọc phải thấy phiên bản mới nhất tại thời điểm đọc. Reader phải lấy snapshot từ coordinator ở mỗi thao tác; không giữ cache reference lâu hơn phạm vi được phép.

Ví dụ:

```java
CachedTextStore.Snapshot snapshot = store.readSnapshot();
renderPage(snapshot.text());
```

Trong ví dụ này, `snapshot` giữ nguyên generation mà request đã nhận. Nếu request cần đọc nhiều tệp liên quan, chỉ một snapshot object chưa đủ trừ khi toàn bộ dữ liệu liên quan được gắn cùng generation hoặc manifest.

Không nên thay đổi object snapshot sau khi publish. Nếu snapshot chứa `byte[]`, `List` hoặc `Map`, hãy tạo bản sao bất biến hoặc dùng collection không thể sửa và không để lộ mảng mutable. Nếu reader sửa chung object trong cache, khóa ở thời điểm lấy reference không bảo vệ được các thao tác sau đó.

## 9. Reader mở file handle trước khi replace

Atomic rename thay đổi tên trong thư mục; nó không buộc các handle đã mở chuyển sang nội dung mới.

- Trên hệ thống kiểu Unix, reader đã mở tệp thường tiếp tục đọc đối tượng tệp cũ sau khi tên được thay thế. Reader mở tên sau rename sẽ phân giải tới tệp mới.
- Trên Windows, quy tắc chia sẻ handle có thể khiến move/replace thất bại nếu reader đang mở tệp mà không cho phép xóa hoặc đổi tên.
- Hành vi cụ thể phụ thuộc filesystem, provider và các tùy chọn chia sẻ khi mở handle.

Nếu reader chỉ cần nội dung nhỏ, đọc hết vào snapshot rồi đóng stream trước khi trả kết quả sẽ giảm phụ thuộc vào handle dài hạn. Nếu cần streaming tệp lớn, hãy dùng generation bất biến hoặc reader lease để giữ phiên bản cho tới khi reader kết thúc.

Không trả `InputStream` hoặc `FileChannel` đang mở ra khỏi vùng khóa rồi giả định writer có thể thay thế tệp trên mọi nền tảng. Nếu cần trả stream, hợp đồng API phải quy định vòng đời, cách release lease và hành vi khi replace.

## 10. Nhiều writer: khóa và kiểm tra generation

Khóa write bảo đảm hai đoạn publish trong cùng coordinator không chạy đồng thời. Tuy nhiên, nếu writer chuẩn bị dữ liệu từ một snapshot cũ, chỉ tuần tự hóa move vẫn có thể gây lost update.

Ví dụ:

1. Writer A đọc generation 12.
2. Writer B cũng đọc generation 12.
3. A tạo nội dung mới dựa trên 12 và publish generation 13.
4. B publish nội dung cũng dựa trên 12 thành generation 13 hoặc 14.
5. Thay đổi của A có thể bị B ghi đè.

Dùng optimistic concurrency:

- Reader trả về snapshot kèm generation.
- Writer tính dữ liệu mới dựa trên generation đó.
- Khi vào write lock, writer so sánh generation hiện tại với `expectedGeneration`.
- Nếu khác, từ chối commit và yêu cầu caller đọc lại rồi tính lại.

Nếu nghiệp vụ chấp nhận last-writer-wins, có thể bỏ kiểm tra generation, nhưng phải ghi rõ semantics. Không nên vô tình dùng last-writer-wins chỉ vì atomic move làm thao tác publish tuần tự.

## 11. `volatile`, `AtomicReference` và khóa có vai trò khác nhau

Java Memory Model quy định quan hệ happens-before giữa thao tác ghi và đọc thông qua cơ chế đồng bộ:

| Cơ chế | Vai trò | Không tự giải quyết |
|---|---|---|
| `volatile` | Bảo đảm visibility của lần ghi/đọc biến và thứ tự bộ nhớ theo quy tắc volatile | Không biến nhiều thao tác file + cache thành một transaction |
| `AtomicReference` | Đọc/ghi hoặc compare-and-set một tham chiếu nguyên tử | Không khóa filesystem và không ngăn writer khác sửa tệp |
| `synchronized` | Mutual exclusion và visibility qua cùng monitor | Không phối hợp với process khác |
| `ReentrantReadWriteLock` | Cho nhiều reader và một writer qua cùng lock | Chỉ hiệu lực nếu mọi thread dùng cùng instance |
| `FileLock` | Phối hợp giữa tiến trình theo khả năng của filesystem/provider | Không thay thế khóa thread trong mọi trường hợp; semantics có thể advisory |

Với cache snapshot bất biến, `AtomicReference<Snapshot>` có thể đủ cho việc publish tham chiếu mới trong bộ nhớ:

```java
import java.util.concurrent.atomic.AtomicReference;

record ConfigSnapshot(long generation, String text) {}

final class SnapshotCache {
    private final AtomicReference<ConfigSnapshot> current;

    SnapshotCache(ConfigSnapshot initial) {
        current = new AtomicReference<>(initial);
    }

    ConfigSnapshot read() {
        return current.get();
    }

    void publish(ConfigSnapshot next) {
        current.set(next);
    }
}
```

Nhưng `AtomicReference.set()` không làm atomic move. Writer vẫn phải bảo đảm tệp được publish trước rồi mới gọi `publish(next)`. Nếu có nhiều writer, cần khóa hoặc CAS/version check bao trùm quy trình commit. Nếu reader đồng thời truy cập trực tiếp file, cần coordinator chung cho cả hai đường đọc.

## 12. Tránh deadlock và critical section quá dài

Khi ứng dụng dùng nhiều khóa, cần quy định thứ tự lấy khóa. Ví dụ, một đường code lấy khóa cache rồi khóa file, trong khi đường khác lấy khóa file rồi khóa cache, có thể tạo deadlock.

Một số nguyên tắc:

- Chọn một thứ tự khóa toàn cục và tuân thủ ở mọi đường code.
- Không gọi callback tùy ý hoặc code plugin khi đang giữ write lock.
- Không thực hiện network I/O, chờ người dùng hoặc sleep trong critical section.
- Chuẩn bị byte, serialize, tính checksum và ghi tệp tạm trước khi lấy write lock nếu có thể.
- Giữ đoạn lock ngắn cho kiểm tra generation, move và publish cache.
- Dùng `try/finally` để luôn nhả khóa; cân nhắc interruptible lock khi cần hủy thao tác.
- Ghi metric thời gian chờ khóa và thời gian giữ khóa để phát hiện contention.

Nếu validator phải chạy lâu, có thể validate tệp tạm trước khi lấy lock, nhưng vẫn phải kiểm tra lại generation và các điều kiện có thể thay đổi bên trong lock trước khi move.

## 13. Cache invalidation và thay đổi ngoài tiến trình

Khóa Java chỉ phối hợp các thread trong cùng JVM. Một tiến trình khác có thể thay thế tệp mà không lấy khóa Java. Khi đó cache hiện tại có thể cũ dù không có writer nội bộ nào chạy.

Các lựa chọn:

- Quy định một tiến trình duy nhất có quyền ghi và thực thi bằng quyền hệ điều hành.
- Dùng `FileLock` trên tệp khóa ổn định để phối hợp các process cùng tuân thủ giao thức.
- Lưu generation/version trong manifest và kiểm tra trước khi dùng cache hoặc trước commit.
- Dùng `WatchService` để nhận tín hiệu thay đổi rồi invalidate/reload cache; sự kiện watcher có thể bị gộp, mất hoặc đến trễ nên không phải nguồn sự thật duy nhất.
- Định kỳ so sánh metadata hoặc checksum nếu yêu cầu phát hiện thay đổi ngoài tiến trình.

`FileLock` không tự khóa một object cache trong heap. Một ứng dụng nhiều process cần cả giao thức khóa filesystem lẫn cách mỗi process làm mới cache sau commit của process khác.

## 14. Versioned immutable files thay cho replace nội dung tại chỗ

Với dữ liệu lớn hoặc reader giữ file handle lâu, có thể lưu mỗi generation bằng một tên riêng:

```text
store/
  objects/
    config-g12.json
    config-g13.json
  current.manifest
```

Writer ghi `config-g13.json`, force và validate; sau đó thay `current.manifest` để trỏ tới generation 13. Reader đọc manifest một lần rồi mở đúng file generation đó. Vì object đã công bố là bất biến, reader cũ có thể tiếp tục đọc generation 12 trong khi reader mới dùng generation 13.

Ưu điểm:

- Không cần sửa nội dung của file mà reader cũ đang sử dụng.
- Reader có thể giữ snapshot qua nhiều lần đọc.
- Có thể rollback bằng cách publish manifest trỏ về generation trước nếu chính sách cho phép.
- Việc dọn generation cũ có thể phối hợp với lease hoặc grace period.

Đổi lại, cần quản lý manifest, generation, cleanup và crash recovery. Khi nhiều tệp cùng tạo thành một snapshot, manifest là điểm công bố chung; không nên thay từng tệp rồi kỳ vọng toàn bộ nhóm thay đổi nguyên tử.

## 15. Khi nào cần `FileLock` ngoài khóa trong JVM?

`ReentrantReadWriteLock`, `synchronized` và `AtomicReference` chỉ phối hợp thread trong một JVM. Nếu có hai JVM cùng ghi một tệp, mỗi JVM có coordinator riêng nên cả hai có thể cùng chuẩn bị rồi publish.

Có thể dùng một tệp khóa có tên ổn định, chẳng hạn `settings.lock`, để các process tuân thủ cùng giao thức:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withProcessLock(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

Ví dụ chỉ minh họa việc lấy khóa độc quyền trên tệp khóa. Trong cùng JVM, các vùng `FileLock` chồng lấn có thể gây `OverlappingFileLockException` thay vì chờ như một khóa thread thông thường; vì vậy vẫn cần khóa trong JVM để tuần tự hóa thread. Ngoài ra, khóa có thể advisory và phụ thuộc provider, nên mọi process phải tuân thủ cùng quy ước.

Không khóa chính tệp dữ liệu rồi thay thế nó bằng rename và giả định khóa tự chuyển sang đối tượng mới. Dùng một tệp khóa riêng, ổn định, không bị thay thế trong quy trình cập nhật.

## 16. Kiểm thử phối hợp cache, reader và replace

Các bài test nên kiểm tra quan hệ giữa các trạng thái chứ không chỉ xác nhận tệp mới tồn tại:

| Tình huống | Kết quả mong đợi |
|---|---|
| Reader chạy khi writer đang ghi tệp tạm | Reader vẫn nhận snapshot cũ hợp lệ |
| Validator từ chối tệp tạm | Tệp đích và cache không đổi |
| Atomic move thất bại | Cache không được publish generation mới |
| Move thành công | Reader mới sau khi write lock được nhả nhận snapshot mới |
| Reader lấy snapshot trước commit | Reader có thể hoàn tất trên generation cũ theo snapshot isolation |
| Hai writer cùng expected generation | Chỉ một writer commit; writer còn lại nhận conflict |
| Reader giữ file handle trong lúc replace | Hành vi được kiểm thử trên OS mục tiêu; xử lý lỗi sharing phù hợp |
| Thread bị interrupt hoặc exception | Khóa luôn được nhả và tệp tạm được xử lý |
| Process khác thay tệp | Cache phát hiện/invalidate theo giao thức liên tiến trình |
| Crash sau move trước cache publish | Khi JVM khởi động lại, cache được nạp lại từ tệp/manifest đã xác minh |

Đối với test đồng thời, dùng `CountDownLatch`, `CyclicBarrier` hoặc executor để điều khiển thời điểm reader/writer. Tránh dùng `Thread.sleep()` để giả định thứ tự chạy vì test sẽ không ổn định.

Một test hữu ích là chạy nhiều reader liên tục trong khi writer thay generation. Mỗi snapshot trả về phải có generation và checksum/nội dung tương ứng; không reader nào được nhận một object chứa nửa nội dung cũ và nửa nội dung mới.

## 17. Checklist trước khi thay thế tệp có cache

- Mọi reader trong JVM có đi qua cùng coordinator hoặc nguồn snapshot không?
- Cache có chứa object bất biến và generation rõ ràng không?
- Tệp tạm được ghi, force và validate trước khi publish chưa?
- Writer có move tệp trước khi cập nhật cache không?
- Move và cache publish có nằm trong cùng critical section không?
- Writer có kiểm tra expected generation để tránh lost update không?
- Reader có được phép giữ snapshot cũ đến khi hoàn tất không?
- Reader có giữ file handle lâu khiến replace thất bại trên nền tảng đích không?
- Có process ngoài JVM sửa tệp không; nếu có, giao thức khóa và invalidation là gì?
- Nếu dùng `WatchService`, có cơ chế đối chiếu lại với manifest/version không?
- Nếu nhiều tệp tạo thành một snapshot, có manifest/generation làm điểm công bố chung không?
- Sau crash, cache có được nạp lại từ phiên bản đã xác minh không?

## Kết luận

Thay thế tệp và cập nhật cache là hai thao tác riêng, nên cần một giao thức phối hợp rõ ràng. Hãy chuẩn bị và validate tệp tạm trước, sau đó lấy write lock để kiểm tra generation, atomic move và publish snapshot cache; reader lấy snapshot qua read lock hoặc cơ chế visibility tương đương. Snapshot bất biến cho phép reader cũ hoàn tất nhất quán trong khi reader mới nhận generation mới. Khóa trong JVM không phối hợp với process khác, còn atomic move không tự invalidate cache hay đóng file handle. Khi cần nhiều process hoặc reader giữ tệp lâu, hãy bổ sung FileLock, generation, lease hoặc versioned immutable files và kiểm thử đúng nền tảng triển khai.
