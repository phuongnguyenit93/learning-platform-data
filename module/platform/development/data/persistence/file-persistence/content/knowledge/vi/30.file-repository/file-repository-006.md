# Xây dựng chỉ mục theo khóa và cập nhật trạng thái trong bộ nhớ

Một file repository cần trả lời nhanh các câu hỏi: record có khóa K nằm ở đâu, đang ở version nào và thuộc trạng thái nào? Nếu mỗi lần đọc đều quét toàn bộ thư mục rồi giải mã mọi file, chi phí sẽ tăng theo số lượng record. Chỉ mục trong bộ nhớ giúp tra cứu theo khóa nhanh hơn và hỗ trợ lọc theo trạng thái mà không phải đọc mọi record.

Chỉ mục trong bộ nhớ có một đặc điểm quan trọng: **nó có thể mất khi process dừng và phải được dựng lại từ dữ liệu đã commit**. File dữ liệu vẫn là nguồn sự thật; index RAM là cấu trúc tăng tốc. Khi ghi record, repository phải phối hợp việc publish file với việc cập nhật index để reader không nhìn thấy trạng thái nửa cũ nửa mới.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Trong chương **Repository trên tệp**, bài này tập trung vào xây dựng chỉ mục theo khóa, duy trì index khi insert/update/delete, đồng bộ trạng thái trong bộ nhớ với file đã commit và phục hồi index sau restart.

## 1. Vì sao cần index trong bộ nhớ?

Giả sử mỗi record được lưu thành một file:

~~~text
data/
  records/
    YWNjLTEwMA.dat
    YWNjLTEwMQ.dat
    YWNjLTEwMg.dat
~~~

Tên file có thể là ID đã được mã hóa an toàn. Nếu ứng dụng biết chính xác đường dẫn từ ID, lookup một record có thể trực tiếp mở file. Tuy nhiên, nhiều use case cần thêm thông tin:

- Kiểm tra ID đã tồn tại trước khi insert.
- Tìm các record theo trạng thái.
- Tìm record có version hiện tại.
- Liệt kê record theo thời gian cập nhật.
- Tránh quét và giải mã mọi file trong mỗi request.
- Phát hiện duplicate key hoặc file không được manifest tham chiếu.

Một index có thể lưu ánh xạ:

~~~text
Primary index:
  accountId -> fileName, version, status, updatedAt

Secondary index:
  status -> set of accountId

Sorted index:
  updatedAt -> accountId
~~~

Khi repository khởi động, nó xây dựng các cấu trúc này từ file đã commit. Trong lúc chạy, mỗi thay đổi hợp lệ cập nhật index cùng với thao tác lưu dữ liệu.

## 2. File là nguồn sự thật, index RAM là dữ liệu dẫn xuất

Cần phân biệt hai loại state:

| State | Nơi lưu | Vai trò | Sau process restart |
|---|---|---|---|
| Record đã commit | File/segment/journal | Nguồn dữ liệu chuẩn | Phải còn |
| Manifest/generation metadata | File metadata | Xác định dữ liệu nào đã commit | Phải còn |
| Primary index | RAM | Tra cứu key nhanh | Dựng lại |
| Secondary index | RAM | Lọc theo thuộc tính | Dựng lại |
| Query cache | RAM | Giảm đọc lặp | Có thể bỏ |
| Pending update chưa commit | RAM/staging | Giao dịch đang chạy | Recovery xử lý |

Không được coi index RAM là bản duy nhất của một record. Nếu file bị mất nhưng index còn entry, repository không được trả một object cũ từ cache rồi giả vờ dữ liệu vẫn tồn tại.

Tùy workload, index có thể lưu:
- Chỉ metadata và vị trí file.
- Offset và length của record trong segment.
- Một bản tóm tắt nhỏ của record.
- Toàn bộ object nếu dung lượng và semantics cho phép.

Nếu index giữ cả object, cần có quy tắc invalidation và cập nhật immutable state để tránh caller sửa object trong RAM mà không ghi xuống đĩa.

## 3. Chọn khóa và storage key ổn định

Index cần một khóa có equality/hashCode ổn định. Không dùng mutable object làm key của HashMap. Nếu field tham gia hashCode thay đổi sau khi đưa vào map, lookup có thể không tìm thấy entry dù entry vẫn nằm trong bucket cũ.

Có thể dùng value object bất biến:

~~~java
public record AccountId(String value) {
    public AccountId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("AccountId không hợp lệ");
        }
    }
}
~~~

Trong ví dụ, AccountId là key nghiệp vụ. Adapter chuyển nó thành storage key hoặc tên file:

~~~java
static String fileNameFor(AccountId id) {
    byte[] bytes = id.value().getBytes(StandardCharsets.UTF_8);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes) + ".dat";
}
~~~

Cần giới hạn độ dài ID để tên file không vượt giới hạn của filesystem. Nếu dùng digest để tạo tên ngắn, record vẫn phải lưu ID gốc và adapter phải xử lý collision. Không nối raw ID từ request vào path.

Index RAM dùng AccountId hoặc String chuẩn hóa theo contract. File name là chi tiết của adapter; không bắt application service phải biết encoding của tên file.

## 4. Primary index và secondary index

**Primary index** ánh xạ khóa duy nhất tới metadata của record:

~~~text
accountId -> IndexEntry
~~~

Một IndexEntry có thể gồm:
- File name hoặc segment ID.
- Version của record.
- Trạng thái.
- Timestamp cập nhật.
- Byte offset và record length nếu lưu nhiều record trong segment.
- Generation chứa record.

**Secondary index** ánh xạ thuộc tính có thể truy vấn tới tập khóa:

~~~text
ACTIVE -> {acc-100, acc-104, acc-109}
FROZEN -> {acc-102}
CLOSED -> {acc-101, acc-103}
~~~

Secondary index hữu ích cho truy vấn như “tìm tất cả tài khoản ACTIVE”. Nó cũng phải được cập nhật khi field làm khóa phụ thay đổi.

Không thêm secondary index cho mọi field. Mỗi index tiêu tốn RAM, thời gian rebuild và chi phí update. Chỉ tạo index cho query pattern có tần suất hoặc yêu cầu latency rõ ràng.

## 5. Cấu trúc dữ liệu phù hợp

| Cấu trúc | Dùng khi | Chi phí/giới hạn |
|---|---|---|
| HashMap | Lookup chính xác theo key | Không giữ thứ tự |
| HashSet | Membership và tập ID | Không giữ thứ tự |
| TreeMap | Range query hoặc thứ tự theo key | Update/lookup O(log n) |
| ConcurrentHashMap | Truy cập concurrent từng key | Không làm nhiều map update thành một transaction |
| EnumMap | Secondary index theo enum nhỏ, cố định | Chỉ dùng key enum |
| Immutable snapshot | Reader cần một trạng thái nhất quán | Copy cấu trúc khi update có thể tốn RAM/CPU |

Big-O chỉ là một phần của quyết định. Với hàng triệu record, kích thước object, overhead của HashMap, số lượng Set và thời gian GC có thể quan trọng hơn số phép so sánh.

## 6. Không dùng nhiều ConcurrentHashMap rồi giả định cập nhật là atomic

Giả sử repository giữ:

~~~java
ConcurrentHashMap<AccountId, IndexEntry> byId;
ConcurrentHashMap<AccountStatus, Set<AccountId>> byStatus;
~~~

Trong ví dụ này, mỗi bucket trong byStatus phải là concurrent set, chẳng hạn tạo bằng ConcurrentHashMap.newKeySet(); HashSet thông thường không an toàn khi nhiều thread sửa đồng thời.

Khi trạng thái đổi từ ACTIVE sang FROZEN, phải:
1. Xóa ID khỏi set ACTIVE.
2. Thêm ID vào set FROZEN.
3. Thay entry trong byId.

Ngay cả khi từng map và set đều thread-safe, cả ba thao tác không tự trở thành một thay đổi nguyên tử. Reader có thể thấy ID xuất hiện trong cả hai set hoặc không có trong set nào.

Có thể giải quyết bằng:
- Một write lock bao quanh toàn bộ update và read lock cho reader.
- Một immutable IndexState rồi publish bằng một lần thay reference.
- Một transaction/state machine chuyên dụng nếu index rất lớn và cần update đồng thời cao.

Chọn một cơ chế đồng bộ rõ ràng. Không trộn nhiều loại lock mà không định nghĩa thứ tự lấy lock.

## 7. Immutable IndexState để publish trạng thái nhất quán

Một cách thiết kế là gom primary và secondary index vào cùng một object bất biến. Writer tạo state mới rồi thay reference sau khi file đã commit. Reader lấy một snapshot state và chỉ quan sát snapshot đó.

Ví dụ rút gọn với Java 17:

~~~java
import java.time.Instant;
import java.util.*;

enum AccountStatus {
    ACTIVE, FROZEN, CLOSED
}

record IndexEntry(
    String fileName,
    long version,
    AccountStatus status,
    Instant updatedAt,
    long sizeBytes
) {
    IndexEntry {
        Objects.requireNonNull(fileName);
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);
        if (fileName.isBlank() || version < 0 || sizeBytes < 0) {
            throw new IllegalArgumentException("IndexEntry không hợp lệ");
        }
    }
}

record IndexState(
    Map<String, IndexEntry> byId,
    Map<AccountStatus, Set<String>> idsByStatus
) {
    IndexState {
        byId = Map.copyOf(byId);

        Map<AccountStatus, Set<String>> frozen =
            new EnumMap<>(AccountStatus.class);
        for (AccountStatus status : AccountStatus.values()) {
            frozen.put(
                status,
                Set.copyOf(idsByStatus.getOrDefault(status, Set.of()))
            );
        }
        idsByStatus = Map.copyOf(frozen);
    }

    static IndexState empty() {
        Map<AccountStatus, Set<String>> statuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            statuses.put(status, Set.of());
        }

        return new IndexState(Map.of(), Map.copyOf(statuses));
    }

    IndexState upsert(String id, IndexEntry next) {
        Map<String, IndexEntry> nextById = new HashMap<>(byId);
        IndexEntry previous = nextById.put(id, next);

        Map<AccountStatus, Set<String>> mutableStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            mutableStatuses.put(
                status,
                new HashSet<>(idsByStatus.getOrDefault(status, Set.of()))
            );
        }

        if (previous != null) {
            mutableStatuses.get(previous.status()).remove(id);
        }
        mutableStatuses.get(next.status()).add(id);

        Map<AccountStatus, Set<String>> frozenStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            frozenStatuses.put(
                status,
                Set.copyOf(mutableStatuses.get(status))
            );
        }

        return new IndexState(
            Map.copyOf(nextById),
            Map.copyOf(frozenStatuses)
        );
    }

    IndexState remove(String id) {
        IndexEntry previous = byId.get(id);
        if (previous == null) {
            return this;
        }

        Map<String, IndexEntry> nextById = new HashMap<>(byId);
        nextById.remove(id);

        Map<AccountStatus, Set<String>> nextStatuses =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            Set<String> ids = new HashSet<>(
                idsByStatus.getOrDefault(status, Set.of())
            );
            ids.remove(id);
            nextStatuses.put(status, Set.copyOf(ids));
        }

        return new IndexState(
            Map.copyOf(nextById),
            Map.copyOf(nextStatuses)
        );
    }
}
~~~

IndexState chỉ chứa immutable map và set. Writer không sửa state đang được reader sử dụng; nó tạo state mới và publish reference mới. Reader đã giữ snapshot cũ có thể tiếp tục đọc snapshot đó mà không thấy map bị sửa giữa chừng.

Ví dụ copy toàn bộ map phù hợp để minh họa tính đúng đắn hoặc kho vừa phải. Với hàng triệu entry và write rate cao, copy toàn bộ map mỗi lần update có thể quá tốn kém. Khi đó cân nhắc sharded index, persistent data structure, lock theo partition hoặc index engine riêng, nhưng vẫn phải giữ semantics nhất quán.

## 8. Publish state bằng AtomicReference

Nếu mỗi update được serialize bởi một writer lock, có thể dùng AtomicReference để publish snapshot mới:

~~~java
private final AtomicReference<IndexState> current =
    new AtomicReference<>(IndexState.empty());

IndexState snapshot = current.get();
IndexEntry entry = snapshot.byId().get(accountId);
~~~

Sau khi record mới được commit:

~~~java
IndexState next = current.get().upsert(accountId, nextEntry);
current.set(next);
~~~

AtomicReference bảo đảm reader thấy một reference state hoàn chỉnh. Nó không tự phối hợp việc ghi file và cập nhật index, cũng không làm nhiều file trở thành transaction. Writer vẫn cần một protocol để tránh hai writer cùng tính state mới từ một snapshot cũ rồi ghi đè update của nhau.

Nếu dùng compareAndSet loop, operation tính state phải thuần và có thể chạy lại. Không đặt file write hoặc side effect bên trong loop vì CAS có thể thất bại và lambda được thực hiện nhiều lần.

## 9. Dùng read/write lock để đồng bộ file và index

Một vấn đề khác xuất hiện nếu reader tra index rồi đọc file. Writer có thể publish file mới sau khi reader lấy entry cũ nhưng trước khi reader mở file. Reader có thể ghép metadata version cũ với bytes version mới.

Một giải pháp đơn giản trong một process là giữ read lock suốt quá trình lookup và đọc file; writer giữ write lock từ lúc kiểm tra version đến khi file được publish và index được cập nhật.

~~~java
private final ReentrantReadWriteLock gate =
    new ReentrantReadWriteLock();

private volatile IndexState index = IndexState.empty();

Optional<Account> find(String id) throws IOException {
    gate.readLock().lock();
    try {
        IndexEntry entry = index.byId().get(id);
        if (entry == null) {
            return Optional.empty();
        }

        Path file = recordsRoot.resolve(entry.fileName());
        AccountRecord record = codec.decode(Files.readAllBytes(file));

        if (record.version() != entry.version()) {
            throw new IOException("Index và file không cùng version");
        }
        return Optional.of(mapper.toDomain(record));
    } finally {
        gate.readLock().unlock();
    }
}
~~~

Ví dụ này chỉ minh họa đồng bộ trong một JVM. Writer phải giữ write lock trong cả quá trình publish file và thay index. Khi write lock được giữ, reader không thể nhìn thấy khoảng giữa hai bước.

Không giữ read lock lâu trong khi caller xử lý nghiệp vụ sau khi nhận object. Decode xong thì trả object độc lập, rồi nhả lock.

## 10. Thứ tự đúng khi cập nhật record

Với một record file độc lập, thứ tự khái quát là:

~~~text
Acquire writer coordination
          |
          v
Read current entry and version
          |
          v
Check expectedVersion and business rules
          |
          v
Encode next record
          |
          v
Write temp + force + atomic publish
          |
          v
Create next IndexState
          |
          v
Publish in-memory index
          |
          v
Release coordination
~~~

**Ghi file trước, publish index sau.** Khi file đã commit nhưng process crash trước khi cập nhật index, index RAM biến mất cùng process. Lần khởi động tiếp theo sẽ rebuild từ file mới.

Nếu cập nhật index trước rồi file write thất bại, reader có thể nhìn thấy một trạng thái trong RAM mà không có dữ liệu bền vững tương ứng. Điều đó phá vỡ vai trò của file là nguồn sự thật.

Trong cùng JVM, write lock ngăn reader quan sát khoảng giữa file publish và index publish. Sau khi index được thay, writer mới nhả lock.

## 11. Insert, update và delete phải cập nhật cả primary lẫn secondary index

Ví dụ chuyển status:

~~~text
Trước:
  byId[acc-100] = {version=4, status=ACTIVE}
  idsByStatus[ACTIVE] contains acc-100

Sau:
  byId[acc-100] = {version=5, status=FROZEN}
  idsByStatus[ACTIVE] does not contain acc-100
  idsByStatus[FROZEN] contains acc-100
~~~

Các quy tắc:
- Insert: ID chưa tồn tại, thêm primary entry và mọi secondary entry.
- Update không đổi field index: thay metadata/version cần thiết.
- Update đổi field index: xóa khỏi nhóm cũ, thêm vào nhóm mới và thay primary entry.
- Delete: chỉ loại khỏi index sau khi tombstone/delete đã commit.
- Failed write: không publish index state mới.
- Duplicate key: trả conflict; không ghi đè entry cũ ngoài ý muốn.

Nếu một update thay nhiều field được index hóa, tất cả secondary index phải được tính từ cùng record mới. Không cập nhật từng index độc lập qua các thread mà không có transaction/lock chung.

## 12. Java: luồng update với write lock

Đoạn sau là skeleton để thấy thứ tự thao tác. Các kiểu codec, mapper, writer và exception là thành phần của repository:

~~~java
Versioned<Account> replace(
        String id,
        Account account,
        long expectedVersion) throws IOException {

    gate.writeLock().lock();
    try {
        IndexState before = index;
        IndexEntry oldEntry = before.byId().get(id);

        if (oldEntry == null) {
            throw new NoSuchFileException(id);
        }
        if (oldEntry.version() != expectedVersion) {
            throw new ConcurrentModificationException(
                "Expected version không khớp"
            );
        }
        if (!id.equals(account.id())) {
            throw new IllegalArgumentException("Account ID không khớp key");
        }

        AccountRecord nextRecord =
            mapper.toRecord(account, expectedVersion + 1);

        byte[] bytes = codec.encode(nextRecord);
        Path target = recordsRoot.resolve(oldEntry.fileName());

        atomicWriter.replace(target, bytes);

        IndexEntry nextEntry = new IndexEntry(
            oldEntry.fileName(),
            nextRecord.version(),
            nextRecord.status(),
            nextRecord.updatedAt(),
            bytes.length
        );

        index = before.upsert(id, nextEntry);

        return new Versioned<>(account, nextRecord.version());
    } finally {
        gate.writeLock().unlock();
    }
}
~~~

Đây là skeleton, không phải một triển khai hoàn chỉnh. Cần bổ sung:
- Kiểm tra domain invariants.
- Chuyển lỗi I/O thành repository error model.
- Định nghĩa expectedVersion overflow.
- Atomic writer phải thực hiện đúng durability contract.
- Lock liên tiến trình nếu có nhiều process.
- Xử lý kết quả commit không rõ khi lỗi xảy ra sau atomic move.
- Cập nhật object trả về theo version mới nếu version là một phần domain model.

Không bắt ConcurrentModificationException rồi retry mù quáng. Caller cần quyết định đọc lại và giải quyết conflict theo nghiệp vụ.

## 13. Nếu write thất bại ở giữa, index phải giữ trạng thái cũ

Một update có thể lỗi khi:
- Không tạo được temp file.
- Hết dung lượng giữa lúc ghi.
- Force file thất bại.
- Atomic move không được hỗ trợ.
- Permission bị thay đổi.
- Process bị kill.
- Directory metadata chưa được đồng bộ theo durability policy.

Trước khi publish index, repository giữ state cũ. Nếu atomic writer báo lỗi trước publish, index không thay đổi.

Một trường hợp khó hơn là lỗi sau khi move đã xảy ra nhưng trước khi adapter xác nhận durability hoàn tất. Kết quả commit có thể chưa rõ. Không nên chỉ giữ index cũ và tiếp tục nhận write. Cần:
1. Đánh dấu repository chưa ready hoặc bước ghi bị degraded.
2. Đọc lại target và kiểm tra record/version/checksum.
3. Đối chiếu commit marker/journal nếu protocol có.
4. Rebuild index hoặc hoàn tất recovery.
5. Chỉ mở lại write khi state được xác định.

Không biến lỗi I/O mơ hồ thành “update chắc chắn thất bại”. Caller có thể retry và tạo side effect trùng nếu lần đầu đã commit.

## 14. Delete: xóa vật lý hay tombstone?

Nếu delete chỉ xóa file:
- File biến mất trước khi index bị loại.
- Crash giữa hai bước làm index RAM không còn ý nghĩa, nhưng restart rebuild có thể nhận thấy file không còn.
- Backup cũ có thể khôi phục record đã xóa nếu không có deletion ledger.
- Không còn thông tin audit về việc xóa.

Với dữ liệu cần audit hoặc backup consistency, dùng tombstone:
- Ghi một record trạng thái DELETED hoặc tombstone có version.
- Commit tombstone.
- Cập nhật index để loại record khỏi query bình thường.
- Compaction/retention xử lý xóa vật lý sau thời gian và policy phù hợp.

Tombstone là dữ liệu đã commit, không phải file tạm. Secondary index cần loại ID khỏi các trạng thái active nhưng có thể giữ tombstone trong một index riêng nếu cần truy vấn audit.

## 15. Xây dựng index khi startup

Index RAM phải được dựng từ dữ liệu đã commit trước khi instance nhận request.

Quy trình startup gợi ý:

1. Xác minh storage root và store identity.
2. Lấy writer/store lock theo deployment model.
3. Chạy crash recovery cho journal và staging.
4. Xác định generation hoặc manifest đã commit.
5. Duyệt record file/segment trong phạm vi generation đó.
6. Decode và xác minh format/checksum.
7. Tạo primary index và secondary index tạm.
8. Kiểm tra duplicate key, version, reference và invariant cần thiết.
9. Đối chiếu index metadata với manifest.
10. Publish một IndexState hoàn chỉnh.
11. Chuyển repository sang READY.

Không đưa index từng phần vào service trong lúc scan. Nếu startup scan thất bại giữa chừng, không publish một index chỉ chứa một nửa record.

Có thể tạo IndexBuilder mutable trong quá trình scan, sau đó freeze thành immutable IndexState. Nếu có file hỏng, policy phải quyết định fail startup, quarantine và tiếp tục với degraded mode, hoặc chạy repair có kiểm soát. Không âm thầm bỏ qua corruption nếu điều đó có thể làm mất record nghiệp vụ.

## 16. Ví dụ dựng primary và secondary index

Builder có thể thêm entry sau khi decode một record hợp lệ:

~~~java
final class IndexBuilder {
    private final Map<String, IndexEntry> byId = new HashMap<>();
    private final Map<AccountStatus, Set<String>> idsByStatus =
        new EnumMap<>(AccountStatus.class);

    IndexBuilder() {
        for (AccountStatus status : AccountStatus.values()) {
            idsByStatus.put(status, new HashSet<>());
        }
    }

    void add(String id, IndexEntry entry) {
        IndexEntry previous = byId.putIfAbsent(id, entry);
        if (previous != null) {
            throw new IllegalStateException("Duplicate key: " + id);
        }
        idsByStatus.get(entry.status()).add(id);
    }

    IndexState build() {
        Map<AccountStatus, Set<String>> frozen =
            new EnumMap<>(AccountStatus.class);

        for (AccountStatus status : AccountStatus.values()) {
            frozen.put(status, Set.copyOf(idsByStatus.get(status)));
        }

        return new IndexState(
            Map.copyOf(byId),
            Map.copyOf(frozen)
        );
    }
}
~~~

Builder này giả định mỗi file tương ứng một record và file đã được xác minh. Với segment, builder cần đọc frame theo offset và lưu segment ID, offset, length vào IndexEntry.

Không dùng tên file làm ID nghiệp vụ nếu tên file có thể đổi sau migration. Decode record và xác minh ID trong payload khớp storage key/manifest.

## 17. Đọc file theo index và xác minh metadata

Index có thể sai do:
- Bug trong code update.
- File bị sửa ngoài repository.
- Restore từ backup không rebuild index.
- Process khác ghi file.
- Disk corruption.
- Migration thay layout nhưng index chưa cập nhật.

Vì vậy, khi đọc file, có thể xác minh một số metadata:
- ID trong payload khớp key.
- Version khớp IndexEntry.
- Generation khớp manifest.
- Checksum hợp lệ.
- Record type và schema version được hỗ trợ.

Không cần tính lại mọi checksum nhiều lần nếu chi phí quá lớn và storage được bảo vệ tốt, nhưng cần xác minh theo threat model. Khi mismatch, đánh dấu corruption và đưa repository vào trạng thái phù hợp; không trả dữ liệu sai như thể hợp lệ.

## 18. Secondary index theo thời gian hoặc range

Nếu cần truy vấn theo updatedAt, HashMap không đủ. Có thể dùng NavigableMap:

~~~java
NavigableMap<Instant, Set<String>> byUpdatedAt =
    new TreeMap<>();
~~~

Query range:

~~~java
NavigableMap<Instant, Set<String>> matches =
    byUpdatedAt.subMap(from, true, to, false);
~~~

Khi cập nhật timestamp:
1. Xóa ID khỏi bucket timestamp cũ.
2. Xóa bucket nếu rỗng.
3. Thêm ID vào bucket timestamp mới.
4. Publish state mới dưới cùng lock/state transition.

Nếu hai record có cùng timestamp, bucket phải là tập ID hoặc composite key (timestamp, ID) để không làm mất entry. Định nghĩa inclusive/exclusive boundary của range trong repository contract.

## 19. Index theo trạng thái phải giữ invariant

Với primary index và secondary index theo status, invariant có thể viết:

~~~text
For every (id, entry) in byId:
    id belongs to idsByStatus[entry.status]

For every status and id in idsByStatus[status]:
    byId contains id
    byId[id].status == status
~~~

Tổng số ID trong tất cả status bucket phải bằng số entry trong primary index nếu mọi record có đúng một status.

Một hàm kiểm tra có thể chạy trong test hoặc diagnostic:

~~~java
static void verifyStatusIndex(IndexState state) {
    int indexedIds = 0;

    for (AccountStatus status : AccountStatus.values()) {
        Set<String> ids = state.idsByStatus().get(status);
        indexedIds += ids.size();

        for (String id : ids) {
            IndexEntry entry = state.byId().get(id);
            if (entry == null || entry.status() != status) {
                throw new IllegalStateException(
                    "Secondary index không khớp primary index"
                );
            }
        }
    }

    if (indexedIds != state.byId().size()) {
        throw new IllegalStateException("Index bị thiếu hoặc trùng ID");
    }
}
~~~

Hàm này giả định mọi record thuộc đúng một status enum. Nếu status có UNKNOWN hoặc record được quarantine, hãy xác định rõ chúng thuộc bucket nào.

## 20. Cập nhật index khi insert

Insert cần xử lý race condition:
- Kiểm tra ID chưa tồn tại.
- Ghi file mới theo create-new semantics.
- Commit file.
- Thêm primary entry.
- Thêm secondary entry.
- Trả version đầu tiên.

Không dùng check-then-write đơn giản vì hai writer có thể cùng kiểm tra chưa tồn tại rồi cùng ghi. Dùng CREATE_NEW, lock hoặc transaction protocol phù hợp.

Nếu create-new thành công nhưng process crash trước index update, startup rebuild sẽ tìm thấy file đã commit. Nếu file chưa hoàn chỉnh, framing/checksum/commit marker phải giúp recovery phân biệt artifact hợp lệ và file staging.

## 21. Cập nhật index khi delete

Với tombstone:
1. Kiểm tra expectedVersion.
2. Tạo tombstone version mới.
3. Ghi và commit tombstone.
4. Tạo IndexState mới không còn ID trong query bình thường.
5. Có thể thêm vào deleted index hoặc audit index.
6. Publish state.

Với physical delete, cần quy định thứ tự và recovery rõ. Nếu xóa file trước rồi crash, index RAM mất theo process nhưng startup scan sẽ không thấy file. Nếu delete cần đồng bộ với backup, phải có deletion ledger để record không xuất hiện lại khi restore backup cũ.

Không xóa file vật lý trước khi xác minh record không còn được snapshot, manifest hoặc segment reference cần thiết.

## 22. Index RAM và nhiều process

ReentrantReadWriteLock hoặc AtomicReference chỉ phối hợp thread trong một JVM. Nếu hai process cùng mở data root:
- Process A có index state version 10.
- Process B cập nhật file lên version 11.
- Process A vẫn có thể tra index cũ và trả version 10 hoặc phát hiện mismatch.
- Một writer có thể ghi đè update của process kia nếu không có lock/version protocol liên tiến trình.

Có các mô hình triển khai:

**Single writer process:** một process giữ exclusive store lock; các process khác chỉ đọc theo protocol hoặc không truy cập. Dễ kiểm soát nhất cho file repository đơn giản.

**Shared multi-process writer:** mọi writer phải dùng FileLock/lock service, refresh metadata sau khi lấy lock, kiểm tra expectedVersion trên file mới nhất và publish index cục bộ. Cần xác minh semantics của filesystem.

**Multi-node shared storage:** cần coordination/fencing và cache invalidation rõ. FileLock không tự là distributed consensus, và semantics trên network filesystem phụ thuộc provider/mount.

Nếu không thể bảo đảm index được refresh đúng khi process khác thay file, không dùng local in-memory index làm nguồn trả lời authoritative cho query cross-process.

## 23. Giữ index nhất quán khi có external modification

Một file có thể bị operator hoặc job khác sửa ngoài repository. Điều này phá vỡ giả định mọi update đều đi qua một nơi.

Các lựa chọn:
- Cấm external write bằng permission/ACL.
- Dừng service và chạy maintenance tool có protocol.
- Ghi generation/manifest mới rồi yêu cầu repository reload.
- Theo dõi file watcher như tín hiệu invalidation, sau đó xác minh lại từ disk.
- Periodic reconciliation scan.

File watcher có thể mất sự kiện, gộp nhiều sự kiện hoặc hoạt động khác nhau theo provider. Không dùng watcher làm bằng chứng duy nhất rằng index luôn đồng bộ.

Một quy trình reload an toàn tạo index mới ở biến tạm, validate toàn bộ, rồi publish một lần. Không clear index đang phục vụ trước khi rebuild thành công.

## 24. Index generation và version

Có thể gắn index với generation của store:

~~~text
Store manifest:
  generation = 105

In-memory IndexState:
  generation = 105
  recordCount = 250000
  checksum = ...
~~~

Khi generation thay đổi, repository biết snapshot index hiện tại có còn phù hợp không. Nếu store có transaction sequence, index có thể ghi high-water sequence đã áp dụng.

Không dùng lastModified của file làm version logic. Timestamp filesystem có độ chính xác và semantics khác nhau, có thể thay đổi khi copy/restore. Dùng version hoặc sequence do ứng dụng quản lý.

Nếu index được serialize ra disk để startup nhanh, nó vẫn là cache có thể rebuild. Lưu checksum, format version và source generation. Khi không khớp, bỏ cache và rebuild từ nguồn chuẩn.

## 25. Phân trang và query ổn định trên index

Một query lấy tất cả ID trong secondary index có thể tốn bộ nhớ nếu bucket lớn. Nên hỗ trợ:
- Giới hạn page size.
- Cursor ổn định.
- Thứ tự kết quả được định nghĩa.
- Snapshot generation hoặc index version cho nhiều trang.
- Giới hạn thời gian giữ snapshot nếu immutable state được giữ lâu.

Nếu dùng HashSet, thứ tự không ổn định. Khi API yêu cầu pagination ổn định, sort ID hoặc dùng TreeSet/ordered index. Không để caller phụ thuộc vào iteration order không được cam kết.

Khi index đổi giữa hai request page, cursor cần chứa generation/version hoặc key cuối cùng để tránh lặp/bỏ record. Nếu không thể giữ snapshot lâu, công bố semantics eventual hoặc best-effort.

## 26. Giới hạn bộ nhớ và chiến lược scale

Index có thể lớn hơn dự kiến do overhead object. Ước tính:
- Số record.
- Số byte metadata mỗi entry.
- HashMap table overhead.
- String/key object.
- Secondary index bucket và set node.
- Object header và alignment của JVM.
- Temporary copies trong lúc rebuild/publish.
- GC headroom.

Nếu dùng immutable copy toàn bộ index, peak memory có thể gần gấp đôi trong lúc update hoặc rebuild. Với hàng triệu record, cần đo bằng profiler và load test.

Các cách scale:
- Shard index theo hash prefix.
- Dùng primitive map hoặc packed key khi phù hợp.
- Lưu index theo segment và load partition cần thiết.
- Dùng memory-mapped/index file có format riêng.
- Giữ chỉ metadata nhỏ trong RAM.
- Dùng bounded cache thay vì toàn bộ index.
- Dùng B-tree hoặc embedded database nếu yêu cầu query vượt khả năng map.

Không tối ưu trước khi có workload và số đo. Nhưng cũng không chọn copy toàn bộ map mỗi update cho kho lớn mà chưa đo chi phí.

## 27. Recovery sau crash

Index RAM không cần replay độc lập nếu có thể rebuild từ dữ liệu chuẩn. Trình tự quan trọng:
1. Mở store và lấy writer lock.
2. Phát hiện staging/temp và transaction dang dở.
3. Replay journal hoặc xác định commit marker.
4. Loại artifact chưa commit khỏi phạm vi active.
5. Xác định generation hiện hành.
6. Scan và validate record đã commit.
7. Build primary/secondary index trong builder riêng.
8. Kiểm tra invariant của index.
9. Publish state hoàn chỉnh.
10. Chuyển repository sang READY.

Nếu index cache trên disk có generation khớp và checksum hợp lệ, có thể load để giảm startup time rồi verify theo policy. Nếu cache hỏng hoặc generation mismatch, rebuild. Không bao giờ bỏ qua recovery của authoritative files chỉ vì index cache đọc được.

## 28. Đối chiếu index với file repository

Một reconciliation job có thể kiểm tra:
- Mỗi entry trong primary index trỏ tới file/segment tồn tại.
- Payload ID khớp key.
- Version trong file khớp IndexEntry.
- Status trong file khớp secondary index.
- Không có file committed nào bị thiếu khỏi primary index.
- Không có duplicate ID.
- Mọi reference và generation đều hợp lệ.

Nếu tìm thấy mismatch:
- Dừng write hoặc chuyển degraded mode theo policy.
- Ghi structured diagnostic với store generation và key đã che/mã hóa phù hợp.
- Rebuild index vào state tạm.
- Chỉ publish nếu validation đạt.
- Nếu file corruption là nguồn gốc, quarantine/repair theo runbook.

Không tự sửa file nghiệp vụ dựa trên index sai. Index là dữ liệu dẫn xuất; sửa nó thường an toàn hơn sửa record chuẩn, nhưng chỉ sau khi xác minh nguồn.

## 29. Kiểm thử index

Test cần xác minh cả lookup lẫn consistency giữa các index:

- Insert thêm đúng một primary entry.
- Duplicate insert không ghi đè.
- Update cùng status chỉ đổi version/metadata.
- Update đổi status chuyển ID giữa đúng hai bucket.
- Delete loại ID khỏi các query bình thường.
- File write fail không đổi index.
- Crash sau file commit nhưng trước index publish được rebuild đúng.
- Corrupt file không được thêm vào index.
- Duplicate ID trong startup scan làm fail hoặc quarantine theo policy.
- Query range xử lý inclusive/exclusive boundary.
- Concurrent readers không thấy state nửa cập nhật.
- Stale expectedVersion bị conflict.
- External modification được phát hiện/reconcile.
- Index cache generation mismatch bị rebuild.
- Multi-process writer tuân thủ lock protocol.

Property-based test có thể tạo chuỗi thao tác insert/update/delete, duy trì một model đơn giản trong test và sau mỗi bước so sánh:
- Kết quả query repository.
- Primary index.
- Secondary index.
- Scan lại file authoritative.

## 30. Kiểm thử crash giữa hai bước file và index

Một test quan trọng là chèn fault point sau khi atomic writer commit file nhưng trước khi publish IndexState.

Kịch bản:
1. Khởi tạo store có record version 4.
2. Mở repository và build index.
3. Bắt đầu update lên version 5.
4. Cho atomic writer publish file mới.
5. Inject crash trước câu lệnh publish index.
6. Tạo repository/process mới.
7. Chạy recovery và rebuild index.
8. Xác minh file và index cùng version 5.

Test này chứng minh index RAM có thể tái tạo từ file. Một test ngược lại cũng cần thiết: lỗi trước file commit phải giữ record version 4 và index version 4.

Không chỉ ném RuntimeException rồi tiếp tục dùng cùng object repository nếu fault scenario mô phỏng process crash. Hãy tạo instance mới hoặc fork process test để loại bỏ state RAM cũ.

## 31. Observability cho index

Theo dõi:
- index_entries.
- index_secondary_memberships.
- index_build_duration_seconds.
- index_build_errors_total.
- index_generation.
- index_last_success_timestamp.
- index_reconciliation_mismatches_total.
- index_lookup_duration_seconds.
- index_update_duration_seconds.
- index_memory_estimated_bytes.
- index_stale_reads_detected_total.
- index_rebuild_total.

Không tạo metric label theo từng ID hoặc file name. Nếu cần trace một record, ghi structured log có sampling hoặc correlation ID với policy bảo vệ dữ liệu.

Readiness nên fail nếu index chưa được build hoặc không khớp generation cần thiết. Không báo READY chỉ vì process đang chạy.

## 32. Những lỗi thường gặp

- Coi in-memory index là dữ liệu chuẩn.
- Cập nhật index trước khi file commit.
- Ghi file xong nhưng không cập nhật secondary index.
- Dùng nhiều ConcurrentHashMap và giả định compound update atomic.
- Reader lookup index rồi đọc file mà không có consistency protocol.
- Build index từng phần rồi cho request truy cập.
- Âm thầm bỏ qua file hỏng khi startup.
- Dùng mutable key trong HashMap.
- Dùng mtime làm record version.
- Cho nhiều process ghi chung store nhưng chỉ dùng JVM lock.
- Dùng FileWatcher làm cơ chế invalidation duy nhất.
- Copy toàn bộ index mỗi update khi store quá lớn.
- Không kiểm tra duplicate key khi rebuild.
- Xóa file vật lý trước khi cập nhật tombstone/backup ledger.
- Không test crash giữa file publish và index publish.
- Query pagination dựa vào thứ tự HashSet không được cam kết.

## 33. Checklist thiết kế index

**Dữ liệu và khóa**
- File/segment đã commit là nguồn sự thật.
- Key bất biến và có equality/hashCode ổn định.
- Storage key không chứa path traversal.
- IndexEntry có version/generation phù hợp.
- Primary index ánh xạ key duy nhất.
- Secondary index chỉ phục vụ query có nhu cầu.

**Đồng bộ**
- Có một cơ chế atomic state publication.
- Writer cập nhật file trước rồi mới publish index.
- Reader và writer có consistency protocol trong JVM.
- Insert/update/delete cập nhật mọi index liên quan.
- Failed write không publish state mới.
- Multi-process có lock/version/refresh protocol riêng.

**Startup và recovery**
- Recovery chạy trước index build.
- Build index trong state tạm.
- Validate duplicate key, checksum, version và references.
- Publish index một lần sau khi build hoàn tất.
- Index cache có generation/checksum và có thể rebuild.
- Readiness chỉ pass khi index sẵn sàng.

**Vận hành và kiểm thử**
- Có reconciliation giữa index và file.
- Có test crash trước/sau file commit.
- Có test concurrent reader/writer.
- Có test multi-process nếu deployment hỗ trợ.
- Theo dõi build duration, mismatch, memory và generation.
- Có policy rõ cho corruption và quarantine.

## 34. Những nguyên tắc cần giữ trong mã nguồn

- Xem index RAM là dữ liệu dẫn xuất, có thể rebuild.
- Dùng key bất biến và storage key an toàn.
- Tách primary index khỏi secondary index.
- Chỉ thêm secondary index khi có query pattern cần thiết.
- Gom các cấu trúc liên quan vào một IndexState nhất quán.
- Không coi ConcurrentHashMap là transaction cho nhiều map.
- Commit file trước khi publish state index mới.
- Giữ read/write coordination đủ để reader không ghép file và metadata khác version.
- Rebuild index sau recovery, trước khi nhận traffic.
- Không publish index một phần hoặc bỏ qua corruption âm thầm.
- Dùng version/generation do ứng dụng quản lý, không dựa vào mtime.
- Xử lý external writer và multi-process bằng protocol riêng.
- Định nghĩa ordering/cursor cho query pagination.
- Đo memory và startup cost trước khi chọn cấu trúc scale.
- Kiểm thử crash giữa file commit và index publication.
- Đối chiếu index với file định kỳ hoặc theo policy.

Một index theo khóa giúp file repository tra cứu nhanh và hỗ trợ query theo trạng thái, nhưng index chỉ đáng tin khi được duy trì như một bản chiếu nhất quán của dữ liệu đã commit. Writer phải publish file trước, sau đó mới thay IndexState; reader phải dùng cơ chế đồng bộ để không nhìn thấy metadata và bytes thuộc hai version khác nhau. Sau crash hoặc restart, repository phục hồi authoritative files rồi dựng lại index hoàn chỉnh trước khi chuyển sang READY.

