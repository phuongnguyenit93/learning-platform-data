# Phối hợp khóa với giao dịch cập nhật nhiều đối tượng

Một thao tác nghiệp vụ có thể cập nhật nhiều đối tượng được lưu trong nhiều tệp. Ví dụ chuyển tiền phải giảm số dư tài khoản nguồn, tăng số dư tài khoản đích và ghi nhận giao dịch. Nếu hai request cùng chuyển tiền hoặc cùng cập nhật một tài khoản, chúng có thể đọc cùng phiên bản cũ rồi ghi đè kết quả của nhau. Nếu process crash giữa lúc ghi các tệp, dữ liệu còn có thể chỉ phản ánh một nửa giao dịch.

Khóa giúp các thao tác xung đột được thực hiện theo thứ tự có kiểm soát. Nhưng khóa chỉ giải quyết phối hợp truy cập trong phạm vi mà nó quản lý; nó không tự làm cho nhiều lần ghi tệp trở thành một giao dịch nguyên tử. Một thiết kế đúng cần kết hợp lock scope, thứ tự lấy khóa, commit protocol, durability và recovery. Bài này trình bày cách phối hợp các cơ chế đó trong Java với `Path`, `FileChannel`, `ReentrantLock` và `FileLock`.

## 1. Xác định một giao dịch gồm những đối tượng nào

Trước khi chọn lock, hãy xác định tập tài nguyên mà một thao tác có thể đọc hoặc thay đổi. Ví dụ chuyển tiền từ tài khoản `A-100` sang `B-200` có thể liên quan đến:

- Tệp trạng thái tài khoản nguồn.
- Tệp trạng thái tài khoản đích.
- Tệp hoặc journal ghi nhận giao dịch.
- Index tra cứu transaction ID hoặc account ID.
- Manifest/generation dùng để công bố phiên bản dữ liệu mới.

Tập tài nguyên này là transaction scope. Khóa phải bảo vệ toàn bộ vùng đọc-sửa-ghi có thể xung đột, từ lúc đọc dữ liệu dùng để tính kết quả cho đến khi commit được xác nhận.

Ví dụ, nếu chỉ khóa khi ghi file, hai request có thể cùng đọc số dư 100:

```text
Request 1 đọc balance = 100
Request 2 đọc balance = 100
Request 1 tính 100 - 30 = 70
Request 2 tính 100 - 20 = 80
Request 1 ghi 70
Request 2 ghi 80
```

Kết quả cuối là 80; giao dịch đầu tiên bị mất dù cả hai lần ghi đều thành công. Khóa phải được lấy trước khi đọc phiên bản mà giao dịch sẽ sửa.

### 1.1. Phân biệt atomicity, isolation và durability

Ba thuộc tính thường bị nhầm lẫn:

| Thuộc tính | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Atomicity | Sau crash, giao dịch được xem là toàn bộ hoặc không có phần nào? | Write-ahead journal, commit record, manifest/pointer switch. |
| Isolation | Hai giao dịch đồng thời có thể nhìn thấy hoặc ghi đè trạng thái của nhau không? | Lock, version check, snapshot isolation. |
| Durability | Sau khi báo thành công, dữ liệu đã bền vững theo hợp đồng chưa? | `FileChannel.force`, thứ tự ghi và filesystem-specific sync. |

`ReentrantLock` hoặc `FileLock` chủ yếu hỗ trợ isolation/coordination. Chúng không thay thế journal hoặc commit protocol để đạt atomicity, và không thay `force()` để đạt durability.

### 1.2. Khóa phải bao phủ cả read và write

Một giao dịch thường gồm:

1. Xác định các object/file có thể bị ảnh hưởng.
2. Lấy toàn bộ lock theo thứ tự thống nhất.
3. Đọc phiên bản hiện hành và kiểm tra điều kiện nghiệp vụ.
4. Tính các thay đổi trong vùng tạm.
5. Ghi dữ liệu theo commit protocol.
6. Xác nhận commit.
7. Công bố trạng thái mới cho reader.
8. Nhả lock.

Không nhả lock ngay sau khi ghi xong file đầu tiên nếu file thứ hai và commit marker vẫn chưa hoàn tất. Reader hoặc writer khác có thể quan sát trạng thái dở dang.

## 2. Chọn phạm vi khóa

Phạm vi khóa càng rộng thì việc phối hợp càng dễ hiểu, nhưng càng giảm khả năng chạy song song. Phạm vi khóa quá hẹp tăng concurrency nhưng cần xác định chính xác mọi xung đột.

| Loại khóa | Phạm vi | Ưu điểm | Hạn chế |
|---|---|---|---|
| Global store lock | Toàn bộ kho dữ liệu | Đơn giản, dễ chứng minh không có writer cạnh tranh. | Mọi giao dịch phải chờ nhau. |
| Partition lock | Một partition hoặc shard | Các partition độc lập có thể chạy song song. | Giao dịch liên partition cần protocol phối hợp. |
| Per-object lock | Một account/customer/order | Cho phép giao dịch không liên quan chạy đồng thời. | Giao dịch nhiều object cần lấy nhiều lock an toàn. |
| Striped lock | Nhiều object dùng chung một nhóm lock cố định | Bộ nhớ lock có giới hạn. | Có thể serialize hai object không liên quan do collision. |

Với kho nhỏ hoặc thao tác hiếm, global lock thường là điểm bắt đầu hợp lý. Khi cần throughput cao hơn, có thể chuyển sang partition hoặc per-object lock sau khi transaction scope và commit protocol đã rõ.

### 2.1. Per-object lock và lock registry

Một `ConcurrentHashMap<ObjectId, ReentrantLock>` có thể quản lý lock theo object ID. Cách này dễ triển khai nhưng registry có thể tăng mãi nếu hệ thống liên tục tạo ID mới và không dọn lock cũ.

Các lựa chọn quản lý vòng đời:

- Dùng striped locks với số lượng cố định; collision chỉ làm giảm concurrency, không làm sai dữ liệu.
- Dùng registry có reference count và chỉ xóa entry khi không còn holder hoặc waiter.
- Giới hạn object ID theo partition và quản lý lock theo vòng đời partition.

Không xóa một lock khỏi registry chỉ vì `isLocked()` đang trả `false`: một thread khác có thể vừa lấy reference tới lock đó nhưng chưa acquire. Việc quản lý lifecycle phải tính cả holder và waiter.

### 2.2. Read lock và write lock

Nếu có nhiều reader và ít writer, `ReentrantReadWriteLock` có thể cho phép nhiều reader cùng truy cập một object trong khi writer cần exclusive lock. Reader của giao dịch nhiều object vẫn phải lấy toàn bộ read lock theo cùng thứ tự; writer cần write lock tương ứng.

Read-write lock chỉ bảo vệ thread trong một JVM. Nó không tự phối hợp process khác. Ngoài ra, nếu reader giữ lock lâu hoặc lock fairness không phù hợp, writer có thể bị trì hoãn. Chọn fairness và timeout dựa trên workload, không coi fairness là bảo đảm tuyệt đối về latency.

## 3. Lấy nhiều khóa theo một thứ tự cố định

Deadlock có thể xảy ra khi hai giao dịch lấy cùng các khóa theo thứ tự ngược nhau:

```text
Transaction 1: giữ lock A, chờ lock B
Transaction 2: giữ lock B, chờ lock A
```

Không giao dịch nào tiến lên được. Cách phổ biến để tránh vòng chờ là định nghĩa một thứ tự toàn cục và luôn lấy lock theo thứ tự đó.

Ví dụ, chuẩn hóa object ID rồi sắp xếp tăng dần:

```text
Request 1 cần [B-200, A-100] -> lấy [A-100, B-200]
Request 2 cần [A-100, B-200] -> lấy [A-100, B-200]
```

Khi nhả, thường nhả theo thứ tự ngược lại để stack lock dễ kiểm tra.

### 3.1. Khóa theo canonical key

Thứ tự phải dựa trên một định danh ổn định, duy nhất và có quy tắc so sánh xác định. Không dùng thứ tự input của caller, `HashMap` iteration, `hashCode()` hoặc timestamp.

Nếu ID không phân biệt hoa thường, hãy canonicalize theo quy tắc nghiệp vụ đã version hóa trước khi so sánh. Không tùy tiện dùng default locale vì kết quả có thể khác giữa máy chạy. Nếu hai ID khác nhau sau chuẩn hóa nhưng đại diện cùng object, chúng phải ánh xạ về cùng lock key.

### 3.2. Tránh lấy thêm lock ngoài thứ tự

Một khi transaction đã giữ lock key `M`, không được tùy tiện lấy thêm key `A` nếu `A` đứng trước `M` trong thứ tự toàn cục. Nếu phát hiện cần thêm tài nguyên:

- Nhả toàn bộ lock và bắt đầu lại với tập lock đầy đủ; hoặc
- Thiết kế trước transaction scope để lấy đủ lock từ đầu.

Không giữ một phần lock trong khi chờ lock bổ sung có thứ tự thấp hơn.

### 3.3. Timeout và interruption

Nếu transaction phải đợi lock quá lâu, có thể dùng `tryLock(timeout, unit)` để trả lỗi retryable thay vì chờ vô hạn. Nếu thread bị interrupt khi đang acquire nhiều lock, phải nhả các lock đã lấy theo thứ tự ngược và truyền interruption lên caller.

Không tự động retry vô hạn. Retry cần giới hạn số lần, backoff và idempotency key để tránh một request tạo nhiều giao dịch giống nhau.

## 4. Java: quản lý nhiều lock trong một JVM

Ví dụ sau dùng lock registry theo object key và acquire theo thứ tự canonical. Đây là ví dụ minh họa cho một JVM; registry trong production cần chính sách giới hạn/lifecycle như phần trên.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class ObjectLockManager {
    private final ConcurrentMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    LockScope acquire(Collection<String> objectIds)
            throws InterruptedException {
        List<String> keys = new ArrayList<>();
        for (String id : objectIds) {
            keys.add(canonicalKey(id));
        }
        keys.sort(Comparator.naturalOrder());

        List<String> unique = new ArrayList<>();
        String previous = null;
        for (String key : keys) {
            if (!key.equals(previous)) {
                unique.add(key);
                previous = key;
            }
        }

        List<ReentrantLock> acquired = new ArrayList<>();
        boolean handedOff = false;
        try {
            for (String key : unique) {
                ReentrantLock lock = locks.computeIfAbsent(
                        key, ignored -> new ReentrantLock());
                lock.lockInterruptibly();
                acquired.add(lock);
            }
            LockScope scope = new LockScope(acquired);
            handedOff = true;
            return scope;
        } finally {
            if (!handedOff) {
                unlockReverse(acquired);
            }
        }
    }

    private static String canonicalKey(String objectId) {
        if (objectId == null || objectId.isEmpty()) {
            throw new IllegalArgumentException("objectId is required");
        }
        // Thay bằng quy tắc canonical hóa chính thức của domain.
        return objectId;
    }

    private static void unlockReverse(List<ReentrantLock> acquired) {
        for (int i = acquired.size() - 1; i >= 0; i--) {
            acquired.get(i).unlock();
        }
    }

    static final class LockScope implements AutoCloseable {
        private final List<ReentrantLock> acquired;
        private boolean closed;

        private LockScope(List<ReentrantLock> acquired) {
            this.acquired = new ArrayList<>(acquired);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                unlockReverse(acquired);
            }
        }
    }
}
```

Sử dụng `try-with-resources` để bảo đảm lock được nhả khi return hoặc exception:

```java
try (ObjectLockManager.LockScope ignored =
         lockManager.acquire(List.of("B-200", "A-100"))) {
    transferUnderLocks("A-100", "B-200", 2500L);
}
```

`List.of` cần Java 9 trở lên. Với Java 8, truyền `Arrays.asList(...)`. Không chuyển phần xử lý đang giữ lock sang thread khác hoặc trả `LockScope` qua ranh giới async; `ReentrantLock` phải được unlock bởi thread đã acquire nó.

## 5. Phối hợp giữa nhiều process bằng FileLock

`ReentrantLock` chỉ phối hợp thread trong một JVM. Nếu hai process Java cùng mở một storage root, mỗi process có lock registry riêng; chúng không nhìn thấy lock của nhau.

`FileLock` của NIO có thể phối hợp process qua một lock file ổn định:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

static void withStoreLock(Path lockPath,
                          ReentrantLock jvmMutex,
                          IOAction action)
        throws IOException, InterruptedException {
    jvmMutex.lockInterruptibly();
    try {
        try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE);
             FileLock lock = channel.lock()) {
            action.run();
        }
    } finally {
        jvmMutex.unlock();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

Đây là exclusive lock toàn file. `jvmMutex` phải là một mutex ổn định, dùng chung cho mọi thread trong process khi lấy lock file này. Trong thực tế, process lấy JVM mutex trước rồi mới lấy `FileLock`, sau đó giữ cả hai trong thời gian transaction yêu cầu. Khi dùng store-wide lock làm transaction lock, phải lấy nó trước khi đọc state và giữ đến commit; chỉ lấy quanh thao tác append sẽ không ngăn hai process cùng tính toán từ một phiên bản cũ.

### 5.1. FileLock không phải khóa giao dịch tự động

Một số đặc điểm cần nhớ:

- `FileLock` thường được triển khai như advisory lock trên nhiều hệ thống; mọi writer phải tuân thủ cùng protocol.
- Một lock file phải có đường dẫn ổn định và không bị xóa/recreate khi process khác có thể đang giữ lock.
- Trong cùng JVM, vùng lock chồng lấn có thể gây `OverlappingFileLockException` thay vì chờ như `ReentrantLock`.
- Hành vi lock trên network filesystem phụ thuộc provider, hệ điều hành và cấu hình mount; cần kiểm thử môi trường thực tế.
- `FileLock` không làm nội dung file tự động được force xuống thiết bị.

Không dùng lock file khác nhau cho từng object nếu một giao dịch cập nhật nhiều object mà không có quy tắc lấy nhiều file lock theo thứ tự toàn cục. Nếu cần per-object process lock, tên lock file phải được tạo từ canonical key an toàn, và mọi process phải dùng cùng mapping.

### 5.2. Lấy nhiều FileLock theo cùng thứ tự

Nếu transaction cần lock file `A` và `B`, mọi process phải sắp xếp lock path theo cùng một thứ tự trước khi mở và lock. Không để process 1 khóa `A` rồi `B`, còn process 2 khóa `B` rồi `A`.

Một cách đơn giản hơn là dùng một store-wide FileLock để bảo vệ commit, đồng thời dùng per-object `ReentrantLock` để tăng concurrency trong từng JVM. Mô hình này giảm deadlock liên process nhưng mọi commit từ process khác nhau vẫn được tuần tự hóa.

## 6. Kết hợp JVM lock và process lock

Khi ứng dụng hỗ trợ nhiều thread và nhiều process, có thể dùng hai tầng:

1. Lấy `ReentrantLock`/per-object lock trong JVM theo canonical object key.
2. Lấy `FileLock` trên stable lock file hoặc lock file tương ứng theo cùng thứ tự.
3. Đọc phiên bản mới nhất từ storage sau khi đã có lock cần thiết.
4. Thực hiện transaction và commit.
5. Nhả FileLock, rồi nhả JVM lock theo thứ tự ngược.

Việc lấy JVM lock trước giúp các thread trong cùng process không đụng vào vùng FileLock chồng lấn và tránh `OverlappingFileLockException`. Nếu giữ store-wide lock từ trước khi đọc state, toàn bộ transaction bị tuần tự hóa và object locks có thể không cần thiết. Nếu muốn chuẩn bị song song rồi chỉ lấy global lock ở pha commit, transaction phải đọc lại version dưới lock đó và tính lại hoặc abort khi version đã đổi; không được commit kết quả tính từ state cũ.

### 6.1. Quy tắc lock order xuyên suốt hệ thống

Nếu dùng fine-grained process locks, hãy định nghĩa thứ tự duy nhất, ví dụ:

```text
Partition JVM lock (ID tăng dần)
  -> Object JVM locks (key tăng dần)
  -> Partition FileLocks (ID tăng dần)
  -> Object FileLocks (key tăng dần)
  -> Journal writer mutex/FileLock
```

Mọi đường code phải tuân thủ và không được quay lại lấy một lock ở tầng trước. Nếu chọn store-wide transaction lock thay cho per-object FileLocks, thứ tự đơn giản hơn là `JVM store mutex -> store FileLock -> object locks`; mọi giao dịch phải dùng cùng thứ tự. Một helper lấy object lock trước rồi gọi service bên trong lấy store lock có thể tạo deadlock với đường code khác lấy store lock trước.

### 6.2. Không gọi code ngoài khi đang giữ lock

Tránh gọi HTTP, gửi email, chờ user input hoặc thực hiện I/O không liên quan trong lúc giữ lock. Những thao tác này có latency không dự đoán được và làm các giao dịch khác phải chờ. Hãy chuẩn bị dữ liệu cần thiết trước, commit state, sau đó phát side effect qua outbox/worker riêng.

## 7. Giao thức commit cho cập nhật nhiều tệp

Giả sử một giao dịch cần cập nhật hai object file và một transaction index. Ghi đè ba file lần lượt không thể tạo atomicity chỉ bằng `Files.move(..., ATOMIC_MOVE)` cho từng file: crash sau move thứ hai có thể để lại trạng thái trộn giữa cũ và mới.

Có hai hướng thiết kế phổ biến.

### 7.1. Write-ahead journal với commit record

Ghi mô tả transaction vào journal trước khi áp dụng vào các file chính:

```text
BEGIN tx-781
PUT account-A version=18 payload=...
PUT account-B version=24 payload=...
PUT transaction-index tx-781 -> sequence=781
COMMIT tx-781 checksum=...
```

Recovery chỉ áp dụng transaction có `COMMIT` hợp lệ. Nếu process crash trước commit record, các record chuẩn bị chưa được xem là transaction đã commit. Khi commit record đã force thành công, recovery có thể replay để hoàn tất cập nhật các file chính.

Journal phải có framing, transaction ID, record length, checksum và boundary rõ ràng. Nếu transaction gồm nhiều record, chỉ replay toàn bộ sau khi xác minh commit record. Các lần apply sau commit cần idempotent, ví dụ ghi version đích xác định hoặc kiểm tra transaction ID đã áp dụng.

### 7.2. Immutable files và một manifest pointer

Một cách khác là tạo phiên bản mới của tất cả object file và index dưới tên bất biến, rồi tạo manifest mới tham chiếu toàn bộ các file đó. Chỉ cập nhật một current pointer sau khi mọi file đã được force và validate.

```text
generation-18/
  account-A.v18
  account-B.v24
  transactions.idx
  manifest.json
current.manifest -> generation-18 + manifest hash
```

Reader pin manifest một lần và mở toàn bộ file theo cùng generation. Pointer switch là commit point; không cập nhật pointer riêng cho từng object.

### 7.3. Chọn giao thức phù hợp

| Tiêu chí | Journal commit | Immutable generation + manifest |
|---|---|---|
| Ghi thường xuyên | Phù hợp với append nhỏ, replay sau crash. | Có thể tạo nhiều file phiên bản và manifest mới. |
| Recovery | Replay transaction đã commit. | Chọn generation được pointer commit tham chiếu. |
| Reader | Cần replay/visibility hoặc versioning nhất quán. | Pin một generation bất biến. |
| Cleanup | Compact/archive journal theo checkpoint. | Dọn generation cũ sau reader/retention. |
| Điểm commit | Commit record đã force. | Atomic/commit-protocol pointer switch. |

Không trộn hai giao thức một cách tùy tiện. Nếu kết hợp, phải xác định rõ journal commit nào là nguồn sự thật và manifest/index nào là dữ liệu dẫn xuất.

### 7.4. Tuần tự hóa append vào journal dùng chung

Ngay cả khi hai giao dịch cập nhật các object khác nhau, chúng có thể cùng append vào một journal file. Không để nhiều thread/process tự ghi từng phần `BEGIN`, `PUT` và `COMMIT` xen kẽ mà không có giao thức framing và serialization. Nếu transaction record cần nằm liền nhau, journal writer phải giữ một mutex trong JVM và một process lock phù hợp từ lúc cấp sequence đến khi commit frame hoàn tất và được force.

Một lựa chọn là **single-writer queue**: các coordinator gửi transaction đã chuẩn bị vào một journal writer duy nhất; writer cấp sequence, append trọn transaction, force commit record rồi trả kết quả. Nếu có nhiều process, cần một journal writer process hoặc `FileLock` bảo vệ đoạn append/commit. Lock append phải được lấy theo thứ tự toàn cục sau các object locks, và không được gọi ngược sang code lấy object lock khi đang giữ journal lock.

Nếu dùng store-wide `FileLock` làm transaction lock từ trước khi đọc state, nó đã tuần tự hóa cả giao dịch và cũng bảo vệ journal append. Nếu dùng per-object FileLocks để cho phép giao dịch độc lập chuẩn bị song song, vẫn cần journal writer lock riêng để tuần tự hóa sequence và byte append. `StandardOpenOption.APPEND` tự nó không biến nhiều lần write thành một transaction nhiều record nguyên tử.

## 8. Trình tự một giao dịch cập nhật nhiều object

Một transaction coordinator có thể làm theo trình tự:

1. Chuẩn hóa và xác định đầy đủ object IDs cần thay đổi.
2. Chọn một lock strategy và lấy khóa theo đúng thứ tự của strategy đó: fine-grained thì lấy JVM object locks rồi process object locks theo thứ tự tăng dần; store-wide thì lấy JVM store mutex rồi store FileLock trước khi lấy object locks (nếu vẫn cần).
3. Đọc state/version hiện hành sau khi đã có đầy đủ lock bảo vệ transaction scope.
4. Kiểm tra điều kiện nghiệp vụ và optimistic version nếu có.
5. Tính tất cả thay đổi trong vùng tạm; chưa publish bất kỳ thay đổi nào.
6. Ghi transaction journal hoặc immutable object versions.
7. Force dữ liệu cần thiết theo durability contract.
8. Ghi/force commit record hoặc manifest generation mới.
9. Publish commit point.
10. Hoàn tất apply các object file hoặc giữ store ở trạng thái recovery-required cho đến khi replay/apply xong; reader không được đọc base files chỉ mới cập nhật một phần.
11. Cập nhật cache trong bộ nhớ bằng một bước publish nhất quán.
12. Nhả tất cả process locks và JVM locks theo thứ tự ngược.

Nếu bước trước commit thất bại, abort và dọn file tạm theo policy. Nếu commit point đã thành công nhưng cập nhật cache thất bại, không rollback các file đã commit bằng cách ghi phiên bản cũ; hãy rebuild cache từ journal/manifest rồi tiếp tục phục vụ.

## 9. Ví dụ Java: coordinator và transaction journal

Ví dụ dưới đây tập trung vào thứ tự điều phối. Các lớp journal và storage là abstraction; phần implementation phải đảm bảo append có framing/checksum và `commit()` chỉ trả về sau khi commit record đã force theo durability contract.

```java
import java.io.IOException;
import java.util.List;

final class TransferService {
    private final ObjectLockManager objectLocks;
    private final TransactionJournal journal;
    private final AccountStore accounts;

    TransferService(ObjectLockManager objectLocks,
                    TransactionJournal journal,
                    AccountStore accounts) {
        this.objectLocks = objectLocks;
        this.journal = journal;
        this.accounts = accounts;
    }

    void transfer(String fromId, String toId, long amountMinor)
            throws IOException, InterruptedException {
        if (fromId == null || toId == null
                || amountMinor <= 0 || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (ObjectLockManager.LockScope ignored =
                 objectLocks.acquire(List.of(fromId, toId))) {
            Account from = accounts.read(fromId);
            Account to = accounts.read(toId);

            if (from.balanceMinor() < amountMinor) {
                throw new IllegalStateException("Insufficient funds");
            }

            Account nextFrom = from.withBalance(
                    Math.subtractExact(from.balanceMinor(), amountMinor));
            Account nextTo = to.withBalance(
                    Math.addExact(to.balanceMinor(), amountMinor));

            String transactionId = journal.newTransactionId();
            journal.commitTransfer(
                    transactionId, from, nextFrom, to, nextTo, amountMinor);

            // State hiển thị phải được publish theo cùng commit protocol.
            try {
                accounts.applyCommittedAndPublish(
                        transactionId, nextFrom, nextTo);
            } catch (IOException applyFailure) {
                accounts.markRecoveryRequired();
                throw applyFailure;
            }
        }
    }
}
```

Trong ví dụ, `journal.commitTransfer` là điểm commit bền vững. `accounts.applyCommittedAndPublish` phải idempotent: nó áp dụng cả hai object file theo journal đã commit rồi publish cache nhất quán. Nếu apply một file thất bại sau commit, store phải chặn reader/writer phụ thuộc vào base files hoặc phục vụ từ một committed overlay cho đến khi recovery hoàn tất; không được nhả lock rồi để reader thấy một nửa giao dịch. Nếu chỉ cache publish lỗi sau khi durable files đã được áp dụng đầy đủ, có thể rebuild cache từ committed state. Nếu ứng dụng có nhiều process, coordinator còn phải giữ `FileLock` phù hợp từ trước lúc đọc state đến hết commit, hoặc dựa vào một journal writer service duy nhất cùng một protocol version/locking được mọi process tuân thủ.

Một implementation thực tế cũng cần kiểm tra overflow, currency, account status, transaction ID uniqueness và idempotency khi caller retry sau timeout. Không dùng `double` cho tiền; ví dụ dùng đơn vị nhỏ nhất của currency trong `long`.

`markRecoveryRequired()` phải chặn reader/writer phụ thuộc vào base files hoặc chuyển reader sang committed overlay cho đến khi replay hoàn tất. Ví dụ coordinator chỉ minh họa khóa object trong một JVM; khi có nhiều process, phải giữ `FileLock` từ trước lúc đọc state đến hết commit, hoặc dùng một journal writer service duy nhất cùng một locking protocol được mọi process tuân thủ.

## 10. Optimistic version check bổ sung cho lock

Lock không thay thế kiểm tra version khi dữ liệu có thể bị thay đổi bởi một writer không tuân thủ lock protocol, restore hoặc một tiến trình cũ. Mỗi object có thể lưu version tăng đơn điệu:

```text
account-A version 17 -> 18
account-B version 23 -> 24
```

Khi chuẩn bị commit, transaction kiểm tra version đọc ban đầu vẫn là version hiện hành. Nếu không khớp, abort/retry từ đầu. Với journal, version expected/new nên được ghi trong transaction record để replay phát hiện apply sai thứ tự.

Version check không tự giải quyết atomicity nhiều object. Nếu account A commit được nhưng account B conflict, cần journal/manifest protocol để transaction không bị công bố một phần.

## 11. Reader nhìn thấy trạng thái nhất quán như thế nào?

Khóa writer chỉ có ích nếu reader cũng tuân thủ visibility protocol. Nếu reader mở file A trước commit và file B sau commit, nó có thể thấy một cặp state không cùng transaction.

Các cách phổ biến:

- Reader lấy shared locks cho toàn bộ object theo cùng thứ tự, đọc tất cả rồi nhả lock.
- Reader đọc một manifest/generation bất biến một lần và dùng đúng các file thuộc generation đó.
- Reader dùng MVCC/versioned files, chọn cùng transaction sequence hoặc snapshot timestamp cho mọi object.
- Reader đọc state trong memory chỉ sau khi coordinator publish root state mới một lần sau commit.

Không trả object reference mutable ra ngoài nếu caller có thể sửa state mà không qua lock/coordinator. Dùng immutable value object hoặc copy dữ liệu ở ranh giới API.

### 11.1. Không để cache đi trước commit

Không cập nhật cache account A rồi mới ghi journal cho account B. Nếu commit thất bại, cache sẽ thể hiện trạng thái chưa được commit. Hãy chuẩn bị state mới trong biến tạm, commit durable, rồi publish root state hoặc map update dưới một synchronization boundary.

### 11.2. Read-only transaction

Read-only transaction có thể dùng shared lock hoặc snapshot view. Nếu nó cần đọc nhiều object có quan hệ, phải bảo đảm tất cả object đến từ cùng một snapshot/generation. Đọc từng file tùy thời điểm có thể tạo một view không nhất quán dù từng file riêng lẻ đều hợp lệ.

## 12. Rollback, abort và recovery

Trước commit point, transaction có thể abort bằng cách bỏ các file tạm hoặc ghi abort marker nếu journal format yêu cầu. Sau commit point, transaction đã được xem là thành công theo hợp đồng; không được xóa commit record chỉ vì bước cập nhật cache hoặc cleanup gặp lỗi.

Nếu cần đảo ngược một transaction đã commit, tạo transaction bù (compensating transaction) có ID mới và record mô tả thay đổi ngược. Không sửa lịch sử journal đã commit.

### 12.1. Recovery sau crash

Khi khởi động:

1. Lấy exclusive recovery lock.
2. Đọc manifest hoặc scan journal theo format đã xác định.
3. Xác minh checksum, transaction ID, sequence và commit boundary.
4. Replay transaction đã commit theo thứ tự.
5. Bỏ qua hoặc dọn transaction chưa commit theo recovery policy.
6. Hoàn tất việc áp dụng các object file còn dang dở theo journal, hoặc chọn generation đã commit.
7. Rebuild cache/index dẫn xuất.
8. Chỉ chuyển service sang `READY` sau khi state nhất quán.

Recovery phải idempotent. Nếu crash lần nữa trong lúc recovery, lần khởi động tiếp theo vẫn có thể xác định transaction nào đã được áp dụng. Dùng version hoặc applied transaction ID để tránh ghi cùng một thay đổi hai lần.

### 12.2. Bảng trạng thái theo điểm crash

| Điểm crash | Trạng thái có thể còn lại | Hành động recovery |
|---|---|---|
| Sau khi lấy lock, trước khi ghi | Không có thay đổi bền vững. | Nhả lock tự động khi process kết thúc; chạy recovery bình thường. |
| Đang ghi temp/object records | Một số file tạm hoặc journal prepare. | Không coi là committed; dọn hoặc bỏ qua theo transaction ID. |
| Sau khi force prepare, trước commit | Prepare bền vững nhưng chưa commit. | Không áp dụng transaction; xử lý abort/cleanup. |
| Sau commit record đã force | Transaction đã commit; object files có thể chưa cập nhật hết. | Giữ store unavailable hoặc dùng committed overlay; replay để hoàn tất tất cả object. |
| Sau apply object files, trước cache publish | Disk/journal đã commit và base files đầy đủ, cache cũ. | Rebuild hoặc refresh cache từ committed state. |
| Trong cleanup | File tạm hoặc file cũ còn sót. | Cleanup idempotent, không xóa dữ liệu được commit tham chiếu. |

## 13. Deadlock, starvation và lock contention

Thứ tự lock cố định loại bỏ một lớp deadlock do vòng chờ, nhưng không loại bỏ mọi nguyên nhân treo. Một transaction có thể giữ lock quá lâu, chờ I/O chậm hoặc gọi code bên ngoài.

Theo dõi:

- Thời gian chờ acquire lock.
- Thời gian giữ lock.
- Số transaction timeout/interrupted.
- Số lần retry do version conflict.
- Lock key/partition thường xuyên tranh chấp (tránh log dữ liệu nhạy cảm).
- Số transaction phải chờ global FileLock.

Giảm contention bằng cách chuẩn bị payload và tính toán thuần trước khi lấy lock nếu không phụ thuộc state hiện hành; sau khi lấy lock, đọc lại version và kiểm tra điều kiện. Giữ vùng critical section ngắn, tránh network I/O và tránh serialize dữ liệu lớn khi đang giữ global lock nếu có thể.

Nếu một giao dịch phải cập nhật nhiều partition, cân nhắc transaction coordinator toàn cục hoặc thiết kế lại để một partition sở hữu quyết định commit. Không tự tách giao dịch thành nhiều commit độc lập nếu nghiệp vụ yêu cầu tất cả-or-nothing.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ khóa lúc ghi file | Lost update do hai request cùng đọc state cũ. | Khóa trước khi đọc và giữ đến commit. |
| Mỗi object dùng lock nhưng lấy theo thứ tự caller | Deadlock giữa giao dịch nhiều object. | Canonicalize và sắp xếp lock key toàn cục. |
| Dùng `ReentrantLock` cho nhiều process | Process khác không nhìn thấy lock trong JVM. | Dùng `FileLock` hoặc single-writer protocol. |
| Dùng `FileLock` mà không có JVM mutex | Thread cùng JVM có thể gặp overlapping lock exception. | Lấy JVM lock trước process lock. |
| Nghĩ nhiều atomic move tạo thành một transaction | Crash giữa các move để lại file trộn cũ/mới. | Một commit record hoặc một manifest pointer chung. |
| Nhả lock sau khi ghi object đầu tiên | Reader/writer khác thấy trạng thái dở dang. | Giữ lock đến commit point và publish. |
| Cập nhật cache trước journal commit | RAM hiển thị trạng thái chưa durable. | Commit trước, publish cache sau. |
| Retry vô hạn khi timeout | Tăng contention và có thể lặp nghiệp vụ. | Timeout, backoff và idempotency key. |
| Xóa lock registry entry khi lock đang rảnh | Có thể tạo hai lock cho cùng object. | Quản lý waiter/holder hoặc dùng striped locks. |
| Gọi HTTP trong critical section | Giữ lock lâu, tăng nguy cơ starvation. | Outbox/worker sau commit. |

## 15. Kiểm thử phối hợp khóa và giao dịch nhiều tệp

Các kiểm thử quan trọng:

| Tình huống | Kết quả cần xác minh |
|---|---|
| Hai transfer cùng account nguồn | Không lost update; kết quả theo thứ tự commit. |
| Hai transfer A→B và B→A | Không deadlock do thứ tự lock cố định. |
| Hai giao dịch trên object độc lập | Có thể chạy song song nếu lock granularity cho phép. |
| Thread bị interrupt khi đang lấy lock thứ hai | Lock thứ nhất được nhả; không rò lock. |
| Lock timeout | Giao dịch chưa commit và caller nhận lỗi retryable. |
| Hai process cùng cập nhật một store | FileLock/single-writer protocol ngăn commit cạnh tranh. |
| Process crash trước commit | Không có thay đổi nào được xem là committed. |
| Process crash sau commit | Recovery hoàn tất mọi object từ transaction journal. |
| Cache publish thất bại sau commit | Recovery/reload dựng lại cache từ committed state. |
| Duplicate retry cùng transaction ID | Không áp dụng nghiệp vụ hai lần. |
| Một object version thay đổi ngoài dự kiến | Version check phát hiện conflict. |
| Reader đọc hai object trong lúc commit | Reader thấy một state nhất quán theo lock/generation protocol. |
| Hai builder/process lấy nhiều lock ngược thứ tự | Test xác minh mọi đường code dùng cùng lock order. |

Nên có test concurrency dùng barrier/latch để ép hai thread cùng đọc hoặc cùng acquire ở các điểm cụ thể. Test process-level nên chạy hai JVM riêng trên cùng thư mục test, vì hai thread trong một JVM không kiểm chứng được `FileLock` giữa process.

Fault injection cần đặt trước/sau prepare write, force, commit record, từng bước apply object, cache publish và cleanup. Sau mỗi lần restart, so sánh state phục hồi với tập transaction đã commit, không chỉ kiểm tra từng file tồn tại.

## 16. Checklist thiết kế

- [ ] Transaction scope liệt kê đầy đủ object, file, index và metadata bị ảnh hưởng.
- [ ] Lock được lấy trước khi đọc state dùng để tính thay đổi.
- [ ] Lock granularity phù hợp với throughput và ranh giới partition.
- [ ] Lock keys được canonicalize, loại trùng và sắp xếp theo thứ tự toàn cục.
- [ ] Lock được nhả theo thứ tự ngược trong mọi đường success/failure/interruption.
- [ ] Không acquire thêm lock đứng trước lock đang giữ.
- [ ] Có timeout/interruption policy và retry giới hạn.
- [ ] JVM lock và process lock được phân biệt, phối hợp đúng thứ tự.
- [ ] Stable lock file không bị xóa/recreate khi process có thể giữ khóa.
- [ ] Reader tuân thủ cùng visibility protocol.
- [ ] Atomicity nhiều file dựa trên journal commit hoặc một manifest pointer chung.
- [ ] Dữ liệu prepare được force trước commit point theo durability contract.
- [ ] Commit record/manifest có transaction ID, version, checksum và boundary.
- [ ] Apply/replay idempotent và phát hiện duplicate transaction.
- [ ] Cache chỉ publish sau commit.
- [ ] Recovery phân biệt transaction chưa commit và đã commit.
- [ ] Side effect bên ngoài được phát qua outbox sau commit.
- [ ] Có test thread concurrency, multi-process, deadlock, crash và retry.

## Kết luận

Giao dịch cập nhật nhiều đối tượng cần khóa toàn bộ transaction scope từ trước khi đọc đến sau khi commit. Khi lấy nhiều khóa, canonicalize object key và luôn acquire theo một thứ tự toàn cục để tránh deadlock; nhả khóa theo thứ tự ngược và xử lý timeout/interruption có kiểm soát. `ReentrantLock` phối hợp thread trong một JVM, còn `FileLock` hỗ trợ phối hợp process khi mọi writer tuân thủ cùng protocol.

Khóa không làm nhiều file trở thành một transaction nguyên tử. Hãy dùng write-ahead journal với commit record hoặc immutable files cùng một manifest pointer làm commit point. Chỉ publish cache sau commit, giữ reader trên một view nhất quán và recovery bằng cách replay transaction đã commit theo cách idempotent. Khi lock scope, lock order và commit protocol được thiết kế cùng nhau, ứng dụng Java có thể cập nhật nhiều object an toàn mà không mất update, deadlock hoặc để lộ trạng thái chỉ được ghi một phần.
