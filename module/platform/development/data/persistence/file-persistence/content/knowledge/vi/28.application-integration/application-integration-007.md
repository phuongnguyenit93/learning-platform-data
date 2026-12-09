# Đồng bộ trạng thái trong bộ nhớ sau khi dữ liệu được công bố

Một ứng dụng lưu trữ dữ liệu bằng tệp thường giữ hai dạng trạng thái: dữ liệu bền vững trên đĩa và bản trạng thái đang được dùng trong bộ nhớ. Ví dụ, file store lưu snapshot, index và manifest trên đĩa, trong khi service giữ một map đã nạp sẵn để xử lý request nhanh. Khi một thay đổi được ghi thành công, ứng dụng phải cập nhật bản trong bộ nhớ đúng thời điểm và đúng generation để các request tiếp theo nhìn thấy dữ liệu mới.

Nếu cập nhật bộ nhớ trước khi dữ liệu được công bố trên đĩa, request khác có thể nhìn thấy trạng thái chưa commit. Nếu công bố dữ liệu trên đĩa nhưng quên cập nhật cache, ứng dụng tiếp tục trả dữ liệu cũ dù lần ghi đã báo thành công. Nếu nhiều writer chạy đồng thời, một writer chậm có thể cài lại snapshot cũ sau snapshot mới. Đồng bộ đúng cần một thứ tự publish rõ ràng, snapshot bất biến, version/generation và quy trình reconcile khi lỗi xảy ra giữa các bước.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**, tập trung vào lưu trữ dữ liệu bền vững bằng Java **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao trạng thái trong bộ nhớ phải được đồng bộ sau khi dữ liệu được commit.
- Phân biệt durable commit, publish generation và memory visibility.
- Thiết kế snapshot bất biến có generation rõ ràng.
- Dùng **AtomicReference** hoặc lock để công bố trạng thái mới an toàn cho thread.
- Ngăn writer cũ ghi đè snapshot mới bằng version check.
- Xử lý lỗi xảy ra sau khi dữ liệu trên đĩa đã commit nhưng trước khi cache được cập nhật.
- Đồng bộ nhiều cache và listener sau commit mà không đảo ngược thứ tự.
- Làm mới trạng thái trong process khác bằng version, polling hoặc notification.
- Dùng **WatchService** như tín hiệu thay đổi, không coi event là nguồn sự thật.
- Khởi tạo, reconcile và phục hồi in-memory state sau restart.
- Kiểm thử thứ tự commit, memory publication, concurrency và invalidation.

## 1. Hai bản trạng thái và một nguồn sự thật

Một file store thường có:

- **Trạng thái bền vững**: file data, index, manifest, journal hoặc pointer trên storage.
- **Trạng thái trong bộ nhớ**: object graph, map, cache hoặc snapshot mà service dùng để trả request.

Trạng thái trong bộ nhớ là bản đọc nhanh. Nếu hệ thống coi file store là nguồn dữ liệu có thẩm quyền, cache phải phản ánh một generation đã được commit trên đĩa.

Ví dụ:

~~~text
Disk:
  generations/gen-41/data.bin
  generations/gen-41/index.bin
  generations/gen-41/manifest.json
  CURRENT -> gen-41

Memory:
  PublishedState(generation=41, records=...)
~~~

Khi ghi dữ liệu mới, ứng dụng tạo generation 42, xác minh rồi publish pointer. Sau điểm commit đó, service cài snapshot generation 42 vào bộ nhớ. Request đọc sau khi thao tác cập nhật hoàn tất phải nhận generation 42.

Không nên duy trì hai nguồn sự thật độc lập rồi cố gắng cập nhật chúng gần như cùng lúc. Hãy định nghĩa rõ file store là authoritative, còn memory view là bản chiếu có thể dựng lại từ generation đã công bố.

## 2. Phân biệt ba thời điểm

Một lần cập nhật có ít nhất ba thời điểm khác nhau:

1. **Durable commit**: payload và metadata cần thiết đã được ghi theo durability contract của storage.
2. **Disk publication**: pointer/manifest được công bố để reader xác định generation mới.
3. **Memory publication**: reference trong JVM được đổi sang snapshot mới để các thread đọc thấy nó.

Sơ đồ:

~~~text
Build candidate
      |
      v
Write temporary generation
      |
      v
Validate + force files
      |
      v
Publish CURRENT / commit marker
      |
      v
Install immutable snapshot in memory
      |
      v
Notify readers, caches and listeners
~~~

Trạng thái mới chỉ được coi là đã hoàn tất ở cấp ứng dụng khi disk publication và memory publication đều thành công. Nếu API trả thành công trước khi cài snapshot vào bộ nhớ, request tiếp theo có thể đọc cache cũ.

Với atomic rename, tính nguyên tử của đổi tên không tự bảo đảm directory entry đã bền vững qua mất điện. Cần force file và metadata theo protocol của filesystem/OS triển khai; Java NIO không có cách force directory portable cho mọi provider. Hãy xác định durability contract và kiểm thử trên storage mục tiêu.

## 3. Vì sao phải cập nhật memory sau commit?

Giả sử service cập nhật cache trước:

~~~text
Memory = generation 8
        |
        | install generation 9
        v
Memory = generation 9
        |
        | disk write fails
        v
Disk = generation 8
~~~

Request có thể đã đọc generation 9 dù nó chưa bao giờ được commit. Nếu process restart, generation 9 biến mất vì disk chỉ chứa generation 8. Đây là trạng thái phantom commit.

Thứ tự đúng:

~~~text
Disk = generation 8
        |
        | write + validate + publish
        v
Disk = generation 9
        |
        | install snapshot
        v
Memory = generation 9
~~~

Nếu disk commit thất bại, memory vẫn giữ generation 8. Nếu disk commit thành công nhưng process crash trước memory publication, lần khởi động sau đọc CURRENT và nạp generation 9. Không cần cố ghi ngược disk về generation 8 chỉ vì bước cập nhật memory bị gián đoạn.

## 4. Snapshot bất biến là đơn vị publication

Không nên sửa từng field của một object đang được nhiều thread đọc. Một reader có thể nhìn thấy generation 42 nhưng map vẫn chứa record của generation 41, hoặc đọc một nửa cấu trúc đang thay đổi.

Thay vào đó, xây một object đại diện toàn bộ trạng thái đã xác minh:

~~~text
PublishedState
  generation
  manifest checksum
  records
  indexes
  metadata
~~~

Tạo snapshot mới hoàn chỉnh rồi thay một reference duy nhất. Reader lấy reference một lần và dùng snapshot đó trong toàn bộ thao tác. Các cấu trúc bên trong phải bất biến hoặc không được sửa sau khi publish.

Trong Java, **Collections.unmodifiableMap** chỉ ngăn sửa map qua wrapper; nó không làm các object mutable bên trong trở thành immutable. Ví dụ dưới đây dùng String làm value để minh họa shallow immutable map. Nếu value là object phức tạp, hãy copy sâu hoặc dùng immutable value object.

## 5. Công bố snapshot bằng AtomicReference

**AtomicReference** cung cấp thao tác đọc/ghi reference có memory visibility theo Java Memory Model. Khi writer gọi set hoặc compareAndSet, các thread đọc reference sau đó nhìn thấy object được publish cùng các field đã khởi tạo trước publication.

Ví dụ Java 11:

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

final class PublishedState {
    private final long generation;
    private final Map<String, String> records;

    PublishedState(long generation, Map<String, String> records) {
        this.generation = generation;
        this.records = Collections.unmodifiableMap(
                new HashMap<>(records));
    }

    long generation() {
        return generation;
    }

    Map<String, String> records() {
        return records;
    }
}

final class InMemoryView {
    private final AtomicReference<PublishedState> current =
            new AtomicReference<>();

    void install(PublishedState next) {
        current.set(next);
    }

    PublishedState readSnapshot() {
        PublishedState snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException("Store has not been initialized");
        }
        return snapshot;
    }
}
~~~

current.get() trả về một reference duy nhất. Reader nên giữ reference đó trong phạm vi request:

~~~java
PublishedState snapshot = view.readSnapshot();
String value = snapshot.records().get("customer-17");
long versionUsed = snapshot.generation();
~~~

Không gọi readSnapshot nhiều lần trong cùng một phép tính nếu cần một view nhất quán. Nếu gọi lại sau khi writer publish, lần đọc thứ hai có thể trả generation khác.

## 6. Không sửa snapshot sau khi publish

Ví dụ sai:

~~~java
Map<String, String> shared = new HashMap<>();
PublishedState state = new PublishedState(10, shared);
current.set(state);

// Sai: sửa object gốc sau khi đã publish.
shared.put("status", "changed");
~~~

Dù PublishedState.records() là unmodifiable, shared vẫn là object mutable do writer giữ reference. Reader có thể nhìn thấy nội dung thay đổi ngoài generation đã công bố.

Ví dụ đúng là tạo map mới cho mỗi generation, copy dữ liệu vào constructor và không giữ reference mutable nào để sửa sau đó. Với cấu trúc lồng nhau, từng collection và value object cũng phải bất biến.

## 7. Version/generation ngăn snapshot cũ ghi đè snapshot mới

Hai writer có thể hoàn thành theo thứ tự khác với lúc bắt đầu:

~~~text
Writer A builds generation 12
Writer B builds generation 13

Disk publishes generation 12
Disk publishes generation 13

Memory installs generation 13
Writer A resumes late and installs generation 12  <-- stale overwrite
~~~

Đây là interleaving không an toàn nếu hai writer không dùng chung coordinator. Khi có FileLock bao trọn read-modify-write, thứ tự đúng là: A lấy lock, đọc generation 20, publish 21 rồi nhả lock; sau đó B mới lấy lock, đọc generation 21 và publish 22. So sánh version trong memory vẫn hữu ích để bỏ qua notification hoặc callback cũ đến trễ.

Không dùng current.set(next) vô điều kiện nếu nhiều đường code có thể cài snapshot. So sánh generation và chỉ cho phép cài phiên bản mới hơn:

~~~java
void installIfNewer(AtomicReference<PublishedState> current,
                    PublishedState next) {
    while (true) {
        PublishedState seen = current.get();
        if (seen != null && seen.generation() >= next.generation()) {
            return;
        }
        if (current.compareAndSet(seen, next)) {
            return;
        }
    }
}
~~~

Điều kiện để cách so sánh này đúng là generation phải tăng đơn điệu trong cùng một store identity. Nếu restore hoặc migration có thể reset generation, thêm storeEpoch/repository ID vào version. Khi epoch thay đổi, thực hiện full reload dưới coordinator; không so sánh sequence giữa hai epoch khác nhau.

Version check là lớp bảo vệ bổ sung. Nó không thay thế khóa khi thực hiện read-modify-write hoặc khi nhiều process cùng commit.

## 8. Một quy trình cập nhật hoàn chỉnh

Một thao tác update an toàn có thể chia thành các bước:

1. Lấy JVM lock cho store để tuần tự hóa thread trong process.
2. Lấy file lock ổn định để phối hợp với process khác.
3. Đọc generation hiện hành từ disk sau khi đã có lock.
4. Tạo candidate mới dựa trên generation đó.
5. Ghi candidate vào staging, force và validate.
6. Publish manifest/pointer hoặc commit marker.
7. Cài snapshot đã commit vào AtomicReference.
8. Nhả file lock và JVM lock.
9. Phát event/invalidation cho listener sau commit.
10. Trả kết quả cho caller.

Thứ tự lấy lock phải thống nhất trên mọi code path. Ví dụ luôn lấy JVM lock trước rồi FileLock. Nếu một path khác lấy FileLock trước rồi đợi JVM lock, hai luồng có thể deadlock.

## 9. Ví dụ coordinator cập nhật disk rồi memory

Đoạn code dưới đây minh họa orchestration. FileGenerationStore.publishAtomically phải thực hiện protocol ghi staging, xác minh, force và publish pointer theo filesystem đã chọn. loadCurrent phải đọc một generation nhất quán. Các file generation sau khi publish được xem là immutable.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Function;

interface FileGenerationStore {
    PublishedState loadCurrent() throws IOException;
    void publishAtomically(PublishedState candidate) throws IOException;
}

final class PublishedState {
    private final long generation;
    private final Map<String, String> records;

    PublishedState(long generation, Map<String, String> records) {
        this.generation = generation;
        this.records = Collections.unmodifiableMap(
                new HashMap<>(records));
    }

    long generation() {
        return generation;
    }

    Map<String, String> records() {
        return records;
    }
}

final class StoreCoordinator {
    private static final ConcurrentMap<Path, ReentrantLock> JVM_LOCKS =
            new ConcurrentHashMap<>();

    private final FileGenerationStore store;
    private final Path lockPath;
    private final ReentrantLock jvmLock;
    private final AtomicReference<PublishedState> current =
            new AtomicReference<>();
    private final AtomicBoolean ready = new AtomicBoolean(false);

    StoreCoordinator(FileGenerationStore store, Path lockPath) {
        this.store = store;
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.jvmLock = JVM_LOCKS.computeIfAbsent(
                this.lockPath, ignored -> new ReentrantLock(true));
    }

    void initialize() throws IOException {
        jvmLock.lock();
        try {
            PublishedState loaded = store.loadCurrent();
            current.set(loaded);
            ready.set(true);
        } finally {
            jvmLock.unlock();
        }
    }

    PublishedState read() {
        if (!ready.get()) {
            throw new IllegalStateException("Store view is not ready");
        }
        PublishedState snapshot = current.get();
        if (snapshot == null) {
            throw new IllegalStateException("No published snapshot");
        }
        return snapshot;
    }

    PublishedState update(
            Function<PublishedState, Map<String, String>> change)
            throws IOException {
        jvmLock.lock();
        try {
            try (FileChannel lockChannel = FileChannel.open(
                         lockPath, StandardOpenOption.CREATE,
                         StandardOpenOption.WRITE);
                 FileLock ignored = lockChannel.lock()) {

                // Read authoritative state only after acquiring both locks.
                PublishedState base = store.loadCurrent();
                Map<String, String> changed = change.apply(base);
                long nextGeneration = Math.addExact(
                        base.generation(), 1L);
                PublishedState candidate =
                        new PublishedState(nextGeneration, changed);

                // Returns only after the store's commit/publication protocol.
                store.publishAtomically(candidate);

                // Memory becomes visible only after disk publication.
                installIfNewer(candidate);
                ready.set(true);
                return candidate;
            }
        } catch (IOException | RuntimeException failure) {
            reconcileAfterFailure(failure);
            throw failure;
        } finally {
            jvmLock.unlock();
        }
    }

    private void installIfNewer(PublishedState next) {
        while (true) {
            PublishedState seen = current.get();
            if (seen != null
                    && seen.generation() >= next.generation()) {
                return;
            }
            if (current.compareAndSet(seen, next)) {
                return;
            }
        }
    }

    private void reconcileAfterFailure(Throwable originalFailure) {
        try {
            // Disk is authoritative if commit may have completed.
            PublishedState authoritative = store.loadCurrent();
            installIfNewer(authoritative);
            ready.set(true);
        } catch (IOException reloadFailure) {
            ready.set(false);
            originalFailure.addSuppressed(reloadFailure);
        }
    }
}
~~~

Ví dụ giả định một store identity có generation tăng đơn điệu và FileGenerationStore bảo đảm loadCurrent không trả một tập file trộn generation. Trong hệ thống thật, phải bổ sung store epoch nếu generation có thể reset.

Nếu publishAtomically ném lỗi sau khi pointer đã được publish nhưng trước khi method trả về, coordinator gọi reconcileAfterFailure để đọc lại trạng thái có thẩm quyền. Nếu đọc lại thất bại, ready=false khiến request không tiếp tục dùng cache có thể đã stale. Ứng dụng cần trả lỗi/503 hoặc chuyển sang chế độ phục hồi theo policy thay vì âm thầm phục vụ dữ liệu cũ.

Đây là skeleton điều phối, không thay thế implementation của file commit protocol. Đặc biệt, việc force directory entry, checksum, journal và semantics của atomic move phải được hiện thực theo provider thực tế.

Method update trả về bên trong try-with-resources, nhưng Java đóng FileLock/channel và chạy finally để nhả JVM lock trước khi caller nhận kết quả. Hãy dispatch listener hoặc enqueue notification sau khi update trả về; không gọi listener trong critical section. Ví dụ này để phần dispatch ở caller nhằm giữ ranh giới đó rõ ràng.

## 10. Tại sao update phải đọc lại disk sau khi lấy lock?

Giả sử hai JVM cùng cập nhật:

~~~text
Process A                         Process B
---------                         ---------
Without a shared lock:
read generation 20
                                  read generation 20
build generation 21
                                  build generation 21
publish generation 21
                                  publish generation 21
~~~

Nếu mỗi process chỉ dựa trên cache trong bộ nhớ, cả hai có thể tạo cùng generation hoặc ghi đè thay đổi của nhau. File lock phải bao trọn thao tác đọc current, tính candidate và publish. Sau khi lấy lock, đọc pointer/manifest từ disk để thấy commit mới nhất của process khác.

Một JVM lock riêng chỉ bảo vệ thread trong JVM đó. FileLock giúp phối hợp process cùng tuân thủ protocol trên filesystem có hỗ trợ. Khi chạy nhiều host hoặc storage không bảo đảm lock semantics, cần distributed coordination khác.

## 11. Memory visibility và Java Memory Model

Việc writer gán một field thường không đủ để bảo đảm reader thread nhìn thấy object graph mới một cách an toàn. Cần một cơ chế happens-before:

- Ghi và đọc qua volatile.
- AtomicReference.set/get hoặc compareAndSet/get.
- Cùng sử dụng monitor synchronized.
- Cùng sử dụng một lock có acquire/release.

AtomicReference phù hợp khi toàn bộ trạng thái có thể được thay bằng một reference snapshot. Nếu state nằm rải rác trong nhiều field, reader có thể quan sát kết hợp giữa version cũ và mới.

Không publish một object rồi tiếp tục khởi tạo field của nó. Hãy hoàn thành constructor và mọi validation trước khi đặt reference vào AtomicReference.

## 12. Đọc một snapshot nhất quán trong suốt request

Reader nên chụp reference một lần:

~~~java
Response handleRequest(String key) {
    PublishedState snapshot = coordinator.read();
    String value = snapshot.records().get(key);
    return new Response(snapshot.generation(), value);
}
~~~

Nếu request đọc generation từ snapshot A rồi gọi coordinator lần nữa để lấy record từ snapshot B, response có thể trộn version. Một request cần consistency phải giữ cùng snapshot cho mọi phép đọc liên quan.

Đối với tác vụ dài, snapshot cũ vẫn có thể được giữ trong heap sau khi generation mới publish. Đây là hành vi bình thường nếu object bất biến. Disk cleanup cần reader pin/lease hoặc retention grace period để không xóa file mà request cũ còn cần mở.

## 13. Cache nhiều key và snapshot toàn cục

Có hai cách phổ biến:

### Một snapshot map

Mỗi lần commit tạo một map mới rồi swap một reference. Reader có view nhất quán của toàn bộ map. Cách này dễ reasoning nhưng có thể tốn chi phí copy khi map lớn.

### Cache theo key

Mỗi key có entry và version riêng. Cách này giảm chi phí cập nhật nhưng khó giữ consistency khi một transaction thay đổi nhiều key. Reader có thể thấy key A ở generation 8 và key B ở generation 9.

Nếu nghiệp vụ yêu cầu một view nhất quán, lưu version trên mỗi entry và dùng snapshot/version boundary. Hoặc dùng một immutable root map trỏ đến các immutable value object.

Không dùng ConcurrentHashMap như bằng chứng rằng một transaction nhiều key là atomic. Nó bảo đảm semantics cho từng thao tác map theo API, không tự tạo transaction toàn map.

## 14. Đồng bộ listener và cache phụ sau commit

Sau khi cài snapshot chính, ứng dụng có thể cần cập nhật:

- Cache theo key.
- Search index trong memory.
- Metrics hoặc materialized view.
- Session/request cache.
- Listener trong cùng process.
- Thành phần phụ thuộc cần biết generation mới.

Thông báo nên chứa ít nhất storeId, generation và loại thay đổi. Consumer phải idempotent: nếu nhận cùng event hai lần thì không áp dụng thay đổi hai lần; nếu nhận generation cũ sau generation mới thì bỏ qua hoặc reload.

Không gọi listener trước khi disk commit và memory publication hoàn tất. Nếu listener lỗi, không rollback commit đã được công bố. Ghi nhận lỗi, retry hoặc đánh dấu cache phụ cần rebuild.

Nếu notification phải được giao bền vững qua crash, lưu outbox/event record trong cùng commit protocol với data generation. Một dispatcher đọc outbox và gửi event; consumer lưu generation cuối đã xử lý. Listener trong memory đơn thuần có thể mất event khi process crash.

## 15. Phân biệt cache chính và cache có thể rebuild

Không phải cache nào cũng có cùng mức quan trọng:

| Thành phần | Vai trò | Khi đồng bộ lỗi |
|---|---|---|
| Primary in-memory view | Phục vụ read API từ generation hiện hành | Đánh dấu not-ready hoặc reload từ disk. |
| Derived index/cache | Tăng tốc, có thể dựng lại từ primary data | Đánh dấu stale và rebuild theo generation. |
| Metrics | Quan sát | Có thể mất một số cập nhật, không được làm sai commit. |
| Listener side effect | Thông báo thành phần khác | Retry/idempotent hoặc outbox. |
| Request-local cache | Tồn tại trong một request | Hết request thì tự loại bỏ; giữ snapshot nhất quán trong request. |

Nếu derived cache không cập nhật được, không nên làm như thể nó đang fresh. Gắn builtFromGeneration và chỉ phục vụ nó khi generation khớp yêu cầu. Nếu không khớp, rebuild, fallback sang primary view hoặc trả lỗi theo consistency contract.

## 16. Cross-process invalidation: bộ nhớ của JVM khác không tự thay đổi

Khi Process A publish generation 51, AtomicReference trong Process B không tự biết. Mỗi JVM có heap riêng:

~~~text
Process A memory: generation 51
          |
          | disk CURRENT = 51
          |
Process B memory: generation 50  <-- stale until reload/invalidation
~~~

FileLock chỉ phối hợp critical section khi process đang lấy lock. Nó không phát broadcast và không tự cập nhật cache của process khác.

Các lựa chọn:

- Poll pointer/manifest theo chu kỳ.
- Dùng WatchService theo dõi thư mục chứa pointer.
- Gửi notification qua IPC/message broker.
- Mỗi read kiểm tra generation nếu yêu cầu consistency nghiêm ngặt.
- Kết hợp notification nhanh với polling/reconciliation định kỳ.

Chọn phương án theo mức stale read có thể chấp nhận. Nếu không có invalidation đáng tin, cache cần TTL hoặc read-through version check để giới hạn thời gian stale.

## 17. Dùng WatchService như tín hiệu, không phải nguồn sự thật

WatchService có thể báo ENTRY_CREATE, ENTRY_MODIFY hoặc ENTRY_DELETE trên thư mục được đăng ký. Khi pointer được thay bằng atomic move, event cụ thể có thể khác theo OS/provider; event có thể bị gộp hoặc overflow.

Quy trình:

1. Register thư mục cha chứa pointer, không chỉ file có thể bị replace.
2. Nhận event và xác định có thể liên quan đến pointer/manifest.
3. Debounce các event gần nhau.
4. Đọc lại pointer và manifest từ disk.
5. Verify generation/checksum rồi load snapshot mới.
6. Cài snapshot nếu generation mới hơn.
7. Gọi WatchKey.reset() và kiểm tra key còn valid.
8. Nếu OVERFLOW, key invalid hoặc watcher lỗi, chạy full reconciliation.

Event chỉ là hint rằng có thể có thay đổi. Không lấy tên event hoặc timestamp của event làm dữ liệu commit.

## 18. Polling và reconciliation định kỳ

Polling đọc version authoritative theo chu kỳ. Một chiến lược đơn giản:

- Khi nhận notification, reload ngay.
- Dù không nhận notification, định kỳ đọc version pointer.
- Nếu version khác cache, load và verify generation.
- Nếu version không đổi, giữ snapshot hiện tại.
- Nếu load lỗi, giữ trạng thái not-ready hoặc stale theo policy.

Polling tạo thêm I/O và độ trễ tối đa phụ thuộc interval. Có thể thêm jitter để nhiều process không cùng poll tại một thời điểm.

Với yêu cầu read-after-write xuyên process, writer có thể trả generation đã commit. Reader ở process khác có thể yêu cầu atLeastGeneration; nếu cache chưa đạt, reader đợi invalidation/reload hoặc đọc trực tiếp authoritative state. Không trả cache thấp hơn generation caller vừa nhận được.

## 19. Thứ tự xử lý notification và event cũ

Notification có thể đến trễ hoặc đảo thứ tự:

~~~text
Event generation 61 created
Event generation 62 created

Consumer receives 62
Consumer installs 62
Consumer receives 61 later
~~~

Consumer phải so sánh generation và không cài 61 sau khi đã có 62. Nếu event không chứa đủ delta để cập nhật an toàn, bỏ qua event cũ và reload snapshot authoritative.

Nếu nhiều event bị gộp, không cần replay từng event khi mục tiêu là đồng bộ cache hiện hành. Đọc generation mới nhất và thay toàn snapshot. Nếu event mang business side effect cần xử lý từng cái, dùng durable event log/outbox với sequence và consumer offset.

## 20. Khởi động ứng dụng và nạp memory view

Không nhận request đọc/ghi trước khi trạng thái trong bộ nhớ được nạp và xác minh:

~~~text
Process start
    |
    v
Open storage + recovery
    |
    v
Read pointer / manifest
    |
    v
Verify files and generation
    |
    v
Build immutable memory snapshot
    |
    v
AtomicReference.set(snapshot)
    |
    v
ready = true
    |
    v
Accept requests
~~~

Nếu file store cần recovery journal trước khi đọc pointer, hoàn tất recovery trước khi nạp cache. Không nạp một nửa snapshot rồi đặt ready=true.

Nếu load thất bại do checksum hoặc manifest lỗi, chuyển ứng dụng sang trạng thái không sẵn sàng, cách ly generation lỗi và chạy recovery theo policy. Không tự tạo một cache rỗng rồi phục vụ request như thể đó là dữ liệu hợp lệ.

## 21. Reconcile khi memory publication thất bại

Disk commit và memory publication không thể được gộp thành một transaction nguyên tử chung. Có thể xảy ra:

| Điểm lỗi | Disk | Memory | Cách xử lý |
|---|---|---|---|
| Trước khi publish pointer | Generation cũ | Generation cũ | Dọn staging hoặc recovery candidate. |
| Sau publish pointer, trước memory install | Generation mới | Generation cũ | Reload authoritative generation rồi cài lại. |
| Sau memory install, trước response | Generation mới | Generation mới | Caller có thể không biết kết quả; retry phải có idempotency key. |
| Notification listener lỗi | Generation mới | Primary view mới, cache phụ có thể cũ | Retry/rebuild cache phụ; không rollback disk. |
| Reload/reconcile cũng lỗi | Có thể đã commit | Không xác định/stale | Đánh dấu not-ready và yêu cầu recovery. |

Nếu request timeout sau khi commit, caller có thể retry. Dùng operation ID/idempotency key được lưu trong dữ liệu commit để tránh áp dụng cùng nghiệp vụ hai lần. Không giả định exception đồng nghĩa với không có commit.

## 22. Idempotency và commit result

Một update API nên trả về kết quả có version:

~~~text
CommitResult
  operationId
  storeId
  generation
  committedAt
~~~

Khi caller retry cùng operation ID:

- Nếu operation đã commit, trả lại kết quả cũ.
- Nếu chưa commit, xử lý operation.
- Nếu trạng thái chưa xác định, tra authoritative journal/manifest trước khi chạy lại.

Idempotency key phải được lưu bền vững cùng commit hoặc trong một journal có recovery rõ ràng. Chỉ giữ set operation ID trong memory sẽ mất thông tin sau restart.

## 23. Không để listener làm chậm hoặc phá commit

Listener chạy đồng bộ trong thread ghi có thể kéo dài critical section và giữ FileLock lâu. Một listener chậm có thể chặn writer tiếp theo hoặc gây deadlock nếu gọi ngược vào coordinator.

Một pattern:

1. Commit disk.
2. Install primary memory snapshot.
3. Nhả file/JVM lock.
4. Đưa event có generation vào queue.
5. Worker dispatch listener ngoài critical section.
6. Ghi nhận lỗi và retry theo policy.

Queue trong memory không bền qua crash. Nếu notification phải được bảo đảm giao, dùng outbox bền vững hoặc consumer polling event log. Listener cần xử lý event lặp và event cũ.

## 24. Read consistency contract

Định nghĩa rõ các mức consistency:

| Contract | Ý nghĩa | Cách triển khai thường dùng |
|---|---|---|
| Read-after-write trong cùng JVM | Sau khi update trả thành công, read mới thấy generation đó | Install snapshot trước khi trả kết quả. |
| Read-your-writes theo session | Request tiếp theo của cùng caller không đọc version cũ | Trả generation token và yêu cầu atLeastGeneration. |
| Eventual consistency giữa process | Process khác có thể stale trong một khoảng ngắn | Notification + polling/TTL. |
| Strong cross-process read | Read phải xác minh version authoritative | Đọc pointer/version hoặc phối hợp lock theo protocol. |
| Snapshot consistency | Một request dùng một generation duy nhất | Giữ immutable snapshot reference trong request. |

Không hứa strong consistency nếu chỉ dùng WatchService event. Event có thể mất hoặc bị gộp. Cần kiểm tra version authoritative khi contract yêu cầu.

## 25. Test memory publication trong cùng JVM

Các test nên xác minh:

- Reader không thấy candidate trước disk commit.
- Sau khi update trả thành công, read mới thấy generation mới.
- Nhiều field/collection trong snapshot luôn thuộc cùng generation.
- Snapshot cũ không bị mutate sau khi publish.
- Writer chậm không cài generation thấp hơn.
- Listener chỉ nhận event sau commit và primary memory install.

Dùng CountDownLatch hoặc test hook để dừng writer giữa disk publish và memory install. Một reader chạy trong khoảng đó có thể thấy snapshot cũ vì update vẫn đang diễn ra; nhưng sau khi update trả thành công, reader mới phải thấy snapshot mới.

Test riêng trường hợp update ném lỗi trước commit và sau commit. Trong trường hợp sau, coordinator phải reconcile từ disk hoặc đánh dấu not-ready nếu không đọc lại được.

## 26. Test nhiều writer và version ordering

Chạy hai writer có barrier để điều khiển:

1. A và B cùng đọc base generation nếu protocol cho phép.
2. A publish generation mới.
3. B tiếp tục sau A.
4. Xác minh B re-read base sau khi lấy lock, hoặc commit conflict được phát hiện.
5. Cho một notification generation cũ đến sau generation mới.
6. Xác minh cache không lùi version.

Với coordinator dùng FileLock, cả hai process phải serialize đọc-modify-write qua cùng lock path. Nếu storage provider không bảo đảm lock, test phải phát hiện và thiết kế lại coordination.

## 27. Test WatchService và polling

Test watcher trên filesystem mục tiêu:

- Replace pointer bằng atomic move.
- Ghi manifest mới.
- Tạo nhiều event nhanh liên tiếp.
- Gây event overflow nếu có thể mô phỏng.
- Đóng watcher hoặc làm WatchKey invalid.
- Xác minh full reconciliation vẫn đưa cache về generation mới.

Không assert chính xác số lượng event hoặc thứ tự event giống nhau trên mọi OS. Assert trạng thái cuối cùng sau reconciliation và giới hạn stale time theo contract.

## 28. Test restart và recovery

Các kịch bản:

1. Crash trước disk commit: restart nạp generation cũ.
2. Crash sau disk commit, trước memory install: restart nạp generation mới.
3. Crash sau memory install, trước response: retry operation ID không nhân đôi update.
4. Listener chưa chạy khi crash: outbox dispatcher gửi lại sau restart.
5. Cache phụ mất hoặc stale: rebuild từ primary snapshot.
6. Pointer trỏ tới generation lỗi checksum: recovery không đánh dấu ready.
7. Process B bỏ lỡ WatchService event: polling phát hiện generation mới.

Dùng child JVM và fault injection tại commit checkpoint để phân biệt process crash với exception thông thường.

## 29. Metrics và vận hành

Theo dõi:

- Generation hiện tại trên disk và trong memory.
- Thời gian từ disk commit đến memory publication.
- Số lần memory reload/reconcile.
- Số lần cache bị đánh dấu stale/not-ready.
- WatchService overflow hoặc key invalid.
- Poll interval và số lần phát hiện version mismatch.
- Số event bị bỏ qua do generation cũ.
- Listener failure, retry và outbox backlog.
- Thời gian load snapshot và verify checksum.
- Số request bị chặn do store chưa ready.

Một metric hữu ích là disk_generation trừ memory_generation nếu generation cùng store identity và có thứ tự đơn điệu. Chênh lệch khác 0 kéo dài cho thấy memory view chưa theo kịp. Không so sánh sequence khi store epoch khác nhau.

## 30. Lỗi thường gặp

### Cập nhật cache trước disk commit

Request thấy dữ liệu chưa commit. Chỉ publish memory sau khi disk protocol thành công.

### Ghi disk xong nhưng trả response trước khi cập nhật memory

Request tiếp theo trong cùng JVM có thể đọc cache cũ. Install snapshot trước khi báo update thành công.

### Dùng object mutable làm snapshot

Reader có thể thấy thay đổi không gắn với generation. Copy dữ liệu và không mutate sau publication.

### Dùng AtomicReference.set vô điều kiện từ nhiều writer

Writer chậm có thể ghi đè snapshot mới bằng snapshot cũ. So sánh generation và serialize commit.

### Cho rằng FileLock cập nhật cache process khác

FileLock chỉ phối hợp lock; cần notification, polling hoặc version check.

### Tin WatchService event là nguồn sự thật

Event có thể mất/gộp. Đọc lại pointer/manifest và reconcile.

### Gọi listener trước commit hoặc giữ lock khi dispatch

Listener có thể thấy trạng thái chưa commit, chậm writer hoặc deadlock. Dispatch sau commit và sau khi nhả critical section.

### Đánh dấu ready dù reload thất bại

Ứng dụng có thể phục vụ cache stale không xác định. Chuyển not-ready và phục hồi.

### Retry update mà không có idempotency key

Caller không biết commit đã xảy ra có thể tạo update trùng. Lưu operation ID bền vững.

## 31. Quy trình triển khai

1. Chọn file store làm nguồn sự thật và định nghĩa consistency contract.
2. Xác định generation/epoch cho mọi trạng thái đã publish.
3. Xây snapshot bất biến và một reference gốc cho memory view.
4. Nạp, verify và install snapshot khi startup trước khi nhận request.
5. Serialize writer bằng JVM lock và inter-process coordination phù hợp.
6. Đọc authoritative generation sau khi lấy lock.
7. Ghi, force, verify và publish disk generation.
8. Install snapshot mới bằng AtomicReference/version check.
9. Chỉ trả update success sau khi memory publication hoàn tất.
10. Phát notification/listener sau commit và ngoài critical section.
11. Đồng bộ process khác bằng WatchService hint, polling hoặc IPC.
12. Reconcile khi lỗi, restart hoặc phát hiện version mismatch.
13. Kiểm thử fault point, stale event, writer ordering và restore.
14. Theo dõi generation lag, reconcile và listener backlog.

## Bài tập thực hành

Thiết kế một repository lưu pointer hiện hành, generation manifest và map record. Viết PublishedState bất biến có generation và record map. Dùng AtomicReference để reader lấy snapshot một lần cho toàn bộ request. Viết coordinator chỉ cập nhật memory sau khi publishAtomically xác nhận generation mới đã được công bố trên disk.

Tạo test điều khiển writer dừng sau disk publication nhưng trước memory install. Xác minh reader trong lúc update còn chạy có thể thấy snapshot cũ, nhưng sau khi update trả thành công mọi read mới phải thấy generation mới. Tạo hai writer có thứ tự hoàn tất đảo ngược và chứng minh generation cũ không thể ghi đè generation mới.

Cuối cùng, chạy hai JVM cùng mở repository. Process A commit generation mới; Process B nhận notification hoặc phát hiện qua polling, reload manifest và cài snapshot mới. Bỏ cố ý một WatchService event để chứng minh reconciliation định kỳ vẫn khôi phục đúng trạng thái. Chèn crash sau disk commit và trước memory install, restart process rồi xác minh cache được nạp từ generation đã commit. Ghi lại generation trên disk, generation trong memory, thời gian đồng bộ và các lỗi listener/reload.
