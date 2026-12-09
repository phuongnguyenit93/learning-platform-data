# Thiết kế thứ tự lấy khóa để tránh bế tắc (deadlock)

## Mục tiêu của bài học

Khi nhiều luồng cùng đọc hoặc cập nhật dữ liệu, ứng dụng thường dùng khóa để bảo vệ trạng thái dùng chung. Một thao tác lưu trữ có thể cần khóa bản ghi, bucket, chỉ mục hoặc metadata của kho. Nếu các luồng lấy cùng một nhóm khóa theo thứ tự khác nhau, chúng có thể chờ nhau vô thời hạn. Trạng thái đó gọi là deadlock (bế tắc).

Ví dụ, luồng A giữ khóa của bản ghi X và chờ khóa của bản ghi Y. Cùng lúc, luồng B giữ khóa Y và chờ khóa X. Cả hai không thể tiếp tục vì mỗi luồng đang giữ tài nguyên mà luồng còn lại cần.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, deadlock có thể làm các thao tác đọc/ghi tệp dừng lại, khiến hàng đợi request tăng, worker không hoàn tất và ứng dụng không thể shutdown sạch. Cách phòng ngừa cốt lõi là xác định một thứ tự lấy khóa thống nhất, áp dụng cho mọi đường gọi có thể lấy nhiều khóa.

Bài học này trình bày:

- Điều kiện hình thành deadlock và cách đọc lock cycle.
- Thiết kế thứ tự khóa toàn cục bằng rank hoặc resource key.
- Lấy nhiều khóa theo thứ tự ổn định trong Java.
- Áp dụng quy tắc cho synchronized, ReentrantLock và ReadWriteLock.
- Tránh deadlock khi cập nhật nhiều bản ghi hoặc nhiều tệp.
- Phối hợp khóa trong JVM với FileLock liên tiến trình.
- Giới hạn thời gian chờ, xử lý interrupt và timeout.
- Chẩn đoán thread dump và xây dựng kiểm thử cạnh tranh.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Deadlock là gì?

Deadlock xảy ra khi một nhóm luồng giữ các khóa và chờ những khóa do chính các luồng còn lại giữ. Không luồng nào có thể tiến lên để giải phóng khóa của mình.

Ví dụ với hai bản ghi:

~~~text
Thread A                         Thread B
--------                         --------
lock(record-X)                   lock(record-Y)
     |                                |
     v                                v
wait(record-Y)                   wait(record-X)
     |                                |
     +----------- deadlock -----------+
~~~

Luồng A không thể lấy Y vì B đang giữ Y. Luồng B không thể lấy X vì A đang giữ X. Nếu không có timeout, interrupt hoặc can thiệp bên ngoài, cả hai có thể chờ vô thời hạn.

Deadlock khác với một luồng chạy chậm. Một luồng có thể đang chờ I/O hoặc scheduler và sau đó tiếp tục. Với deadlock, tồn tại một chu trình chờ khóa mà không thành viên nào trong chu trình có thể tự giải phóng tài nguyên cần thiết.

## 2. Bốn điều kiện hình thành deadlock

Mô hình kinh điển mô tả bốn điều kiện cần cùng tồn tại để deadlock xảy ra:

| Điều kiện | Ý nghĩa | Ví dụ trong ứng dụng |
|---|---|---|
| Mutual exclusion | Một khóa chỉ được một luồng giữ tại một thời điểm | Chỉ một writer cập nhật record X |
| Hold and wait | Luồng giữ ít nhất một khóa và chờ khóa khác | Giữ X trong khi chờ Y |
| No preemption | Không thể tùy ý lấy khóa khỏi luồng đang giữ | JVM không tự thu hồi ReentrantLock |
| Circular wait | Các luồng tạo thành chu trình chờ nhau | A chờ B, B chờ A |

Để ngăn deadlock, có thể phá vỡ một trong các điều kiện. Trong ứng dụng lưu trữ, cách thực tế và dễ kiểm chứng nhất thường là loại bỏ circular wait bằng thứ tự lấy khóa thống nhất.

Ví dụ, nếu mọi luồng luôn lấy X trước Y, sẽ không có luồng nào giữ Y rồi quay lại chờ X.

## 3. Ví dụ deadlock với ReentrantLock

Đoạn mã dưới đây minh họa lỗi khi hai thao tác chuyển dữ liệu khóa hai bản ghi theo thứ tự khác nhau:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class RecordLocks {
    final ReentrantLock x = new ReentrantLock();
    final ReentrantLock y = new ReentrantLock();

    void updateXY() {
        x.lock();
        try {
            y.lock();
            try {
                updateBothRecords();
            } finally {
                y.unlock();
            }
        } finally {
            x.unlock();
        }
    }

    void updateYX() {
        y.lock();
        try {
            x.lock();
            try {
                updateBothRecords();
            } finally {
                x.unlock();
            }
        } finally {
            y.unlock();
        }
    }

    private void updateBothRecords() {
        // Cập nhật trạng thái được bảo vệ bởi cả hai khóa.
    }
}
~~~

Nếu updateXY() và updateYX() chạy đồng thời, một luồng có thể giữ X trong khi luồng kia giữ Y. Sau đó mỗi luồng chờ khóa còn lại.

Vấn đề nằm ở thứ tự lấy khóa, không phải ở tên phương thức hay loại dữ liệu. Việc thêm try/finally là cần thiết để luôn giải phóng khóa khi thoát khỏi vùng bảo vệ, nhưng nó không tự giải quyết deadlock trong lúc luồng đang chờ khóa thứ hai.

## 4. Quy tắc thứ tự khóa toàn cục

Hãy gán một thứ tự ổn định cho mọi khóa có thể được lấy lồng nhau. Mọi luồng phải lấy khóa theo thứ tự tăng dần và nhả theo thứ tự ngược lại.

Ví dụ:

~~~text
Lock rank
   10  Store metadata
   20  Tenant
   30  Bucket
   40  Object / record
   50  Journal
~~~

Nếu một thao tác cần khóa tenant, bucket và record, nó phải lấy lần lượt 20, 30, 40. Không được giữ khóa rank 40 rồi gọi một hàm lấy khóa rank 20.

Quy tắc cần áp dụng xuyên suốt call graph. Một phương thức có thể không trực tiếp lấy khóa nhưng gọi một helper khác lấy khóa. Nếu helper đó lấy khóa có rank thấp hơn khóa caller đang giữ, thứ tự toàn cục đã bị vi phạm.

### Chứng minh vì sao thứ tự tăng dần loại bỏ chu trình

Hãy xem thứ tự khóa là một khóa sắp xếp tổng hợp gồm (rank, resourceId). Mỗi cạnh trong đồ thị chờ khóa chỉ đi từ khóa có thứ tự thấp hơn sang khóa có thứ tự cao hơn. Một chu trình sẽ phải tăng thứ tự ở từng cạnh rồi quay lại khóa ban đầu. Điều này không thể xảy ra nếu comparator xác định một thứ tự toàn phần và không có cạnh đi ngược. Vì vậy, không thể có circular wait.

Nếu hai khóa có cùng loại, cần một tie-breaker ổn định để xác định thứ tự giữa chúng. Chỉ dùng tên loại khóa như RECORD là chưa đủ khi một thao tác cần hai record khác nhau.

## 5. Chọn khóa định danh ổn định

Với nhiều đối tượng cùng loại, hãy tạo một resource key có thể so sánh nhất quán.

Ví dụ:

~~~text
record:customer-0007
record:customer-0042
record:customer-0100
~~~

Các nguyên tắc:

- Key phải đại diện cho định danh logic ổn định của tài nguyên.
- Cùng một tài nguyên phải luôn tạo ra cùng một key.
- Quy tắc chuẩn hóa phải thống nhất giữa mọi call site.
- Không dùng tên hiển thị có thể thay đổi làm định danh khóa.
- Không để request tùy ý chèn ký tự phân cách làm thay đổi cấu trúc key.
- Nếu khóa thuộc nhiều loại, thêm rank loại trước phần ID.
- Dùng comparator có thứ tự toàn phần và được định nghĩa rõ.

Nếu ID phân biệt hoa thường, không được tự động chuyển về chữ thường. Nếu ID không phân biệt hoa thường, hãy chuẩn hóa theo một quy tắc cố định, chẳng hạn Locale.ROOT. Với đường dẫn, Path.normalize() chỉ chuẩn hóa cú pháp; nó không chứng minh hai đường dẫn trỏ tới cùng file object qua symbolic link hoặc hard link. Khi có thể, hãy khóa theo object ID logic thay vì suy luận danh tính chỉ từ chuỗi path.

## 6. Lấy hai khóa theo thứ tự thống nhất

Ví dụ đơn giản dùng String.compareTo để chọn khóa trước:

~~~java
import java.util.concurrent.locks.ReentrantLock;

static void updateTwo(
        String idA,
        String idB,
        ReentrantLock lockA,
        ReentrantLock lockB) {

    if (idA.equals(idB)) {
        if (lockA != lockB) {
            throw new IllegalArgumentException(
                "Cùng một ID phải ánh xạ tới cùng một khóa"
            );
        }
        lockA.lock();
        try {
            updateOne(idA);
        } finally {
            lockA.unlock();
        }
        return;
    }

    if (lockA == lockB) {
        lockA.lock();
        try {
            updateBoth(idA, idB);
        } finally {
            lockA.unlock();
        }
        return;
    }

    boolean aFirst = idA.compareTo(idB) < 0;
    ReentrantLock first = aFirst ? lockA : lockB;
    ReentrantLock second = aFirst ? lockB : lockA;

    first.lock();
    try {
        second.lock();
        try {
            updateBoth(idA, idB);
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

Mọi caller phải truyền đúng khóa tương ứng với ID và cùng dùng một comparator. Nếu caller A so sánh theo ID đã chuẩn hóa còn caller B so sánh theo tên hiển thị, quy tắc không còn thống nhất.

Khi hai ID bằng nhau, chỉ cần khóa một lần. Nếu khóa là ReentrantLock, lấy cùng một khóa hai lần trong cùng luồng vẫn hợp lệ nhưng sẽ tăng hold count và đòi hỏi unlock đủ số lần. Xử lý trùng key trước khi lấy khóa giúp tránh lỗi đếm khóa và làm ý định rõ hơn.

## 7. Lấy nhiều khóa với danh sách tài nguyên động

Một thao tác batch có thể cập nhật nhiều record, chẳng hạn chuyển dữ liệu giữa nhiều tài khoản hoặc sửa nhiều metadata liên quan. Không nên khóa theo thứ tự đầu vào của request vì thứ tự đó có thể khác giữa các luồng.

Quy trình:

1. Chuẩn hóa tất cả resource key.
2. Loại bỏ key trùng.
3. Sắp xếp theo comparator toàn phần.
4. Lấy khóa theo thứ tự đã sắp xếp.
5. Thực hiện thao tác.
6. Nhả khóa theo thứ tự ngược lại.

Ví dụ dùng lock striping để giới hạn số lượng khóa:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.SortedSet;
import java.util.TreeSet;
import java.util.concurrent.locks.ReentrantLock;

final class StripedLocks {
    private static final int STRIPE_COUNT = 256;

    private static final ReentrantLock[] STRIPES = createStripes();

    private static ReentrantLock[] createStripes() {
        ReentrantLock[] locks = new ReentrantLock[STRIPE_COUNT];
        for (int i = 0; i < locks.length; i++) {
            locks[i] = new ReentrantLock();
        }
        return locks;
    }

    private static int stripeIndex(String canonicalKey) {
        return Math.floorMod(canonicalKey.hashCode(), STRIPE_COUNT);
    }

    private static List<ReentrantLock> locksFor(
            Collection<String> resourceIds) {

        SortedSet<Integer> indexes = new TreeSet<>();
        for (String resourceId : resourceIds) {
            String key = canonicalize(resourceId);
            indexes.add(stripeIndex(key));
        }

        List<ReentrantLock> result = new ArrayList<>();
        for (int index : indexes) {
            result.add(STRIPES[index]);
        }
        return result;
    }

    static <T> T withLocks(
            Collection<String> resourceIds,
            IoSupplier<T> action) throws IOException, InterruptedException {

        List<ReentrantLock> acquired = new ArrayList<>();
        try {
            for (ReentrantLock lock : locksFor(resourceIds)) {
                lock.lockInterruptibly();
                acquired.add(lock);
            }
            return action.get();
        } finally {
            for (int i = acquired.size() - 1; i >= 0; i--) {
                acquired.get(i).unlock();
            }
        }
    }

    private static String canonicalize(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Resource ID không hợp lệ");
        }
        // Ví dụ giả định ID đã ở dạng chuẩn theo quy tắc của domain.
        return id;
    }

    @FunctionalInterface
    interface IoSupplier<T> {
        T get() throws IOException;
    }

    private StripedLocks() {
    }
}
~~~

Ví dụ trên dùng 256 khóa stripe cố định. Nhiều resource ID có thể ánh xạ vào cùng một stripe; điều này làm tăng tranh chấp nhưng không làm sai tính đúng đắn nếu mọi thao tác dùng cùng quy tắc ánh xạ.

Helper withLocks dùng lockInterruptibly(), vì vậy chữ ký có InterruptedException. Nếu luồng bị interrupt sau khi đã lấy một số stripe, khối finally vẫn nhả những khóa đã lấy theo thứ tự ngược.

Các index được đưa vào TreeSet, nên khóa được lấy theo thứ tự tăng dần và mỗi stripe chỉ được lấy một lần. Nếu không loại bỏ index trùng, ReentrantLock vẫn cho phép cùng luồng lấy lại khóa đó, nhưng cần unlock tương ứng và dễ gây lỗi khi thay đổi implementation.

String.hashCode() được đặc tả ổn định theo nội dung chuỗi trong Java. Với một hệ thống phân tán nhiều ngôn ngữ, không dùng hash này làm quy tắc partition liên máy nếu các ngôn ngữ không thống nhất thuật toán. Lock striping ở đây chỉ phối hợp luồng trong cùng tiến trình.

## 8. Trade-off của lock striping và registry khóa

Lock striping dùng một số khóa cố định để bảo vệ nhiều tài nguyên. Nó tránh việc tạo vô hạn đối tượng khóa khi số lượng record tăng.

Ưu điểm:

- Bộ nhớ dành cho khóa có giới hạn.
- Không cần xóa khóa khỏi registry.
- Dễ sắp xếp và lấy nhiều khóa theo index.
- Collision chỉ làm giảm song song, không làm mất an toàn.

Hạn chế:

- Hai record không liên quan có thể cùng stripe và phải chờ nhau.
- Chọn quá ít stripe làm tăng contention.
- Chọn quá nhiều stripe tăng chi phí bộ nhớ.
- Một thao tác batch có thể khóa nhiều stripe do collision.

Một registry theo resource ID tạo khóa riêng cho từng đối tượng, giảm tranh chấp không cần thiết. Tuy nhiên, map có thể tăng mãi khi ID liên tục xuất hiện. Không xóa entry ngay sau unlock một cách ngây thơ: luồng khác có thể đã lấy reference đến khóa cũ trong khi registry tạo khóa mới cho cùng ID, khiến hai khóa cùng bảo vệ một tài nguyên. Nếu cần thu hồi khóa, dùng registry có reference count hoặc cơ chế lifecycle đã được đồng bộ cẩn thận.

## 9. Dùng rank cho nhiều loại khóa

Khi một thao tác cần khóa nhiều tầng, có thể định nghĩa enum rank:

~~~java
enum LockRank {
    STORE(10),
    TENANT(20),
    BUCKET(30),
    RECORD(40),
    JOURNAL(50);

    final int order;

    LockRank(int order) {
        this.order = order;
    }
}
~~~

Mỗi khóa có thể được mô tả bằng cặp (rank, resourceId). Comparator trước tiên so sánh rank, sau đó so sánh resource ID:

~~~java
final class LockKey {
    final LockRank rank;
    final String resourceId;

    LockKey(LockRank rank, String resourceId) {
        this.rank = rank;
        this.resourceId = resourceId;
    }

    LockRank rank() {
        return rank;
    }

    String resourceId() {
        return resourceId;
    }
}

static int compareLockKeys(LockKey left, LockKey right) {
    int byRank = Integer.compare(left.rank().order, right.rank().order);
    if (byRank != 0) {
        return byRank;
    }
    return left.resourceId().compareTo(right.resourceId());
}
~~~

Quy tắc quan trọng là comparator phải cho cùng kết quả ở mọi nơi. Khi hai khóa có cùng rank, resource ID tạo tie-breaker. Nếu hai khóa có cùng cả rank và resource ID, chúng phải đại diện cùng một khóa logic; registry phải trả về cùng đối tượng khóa hoặc cùng stripe.

## 10. Áp dụng quy tắc với synchronized

synchronized cũng là khóa và cũng có thể deadlock. Thứ tự toàn cục phải bao gồm cả intrinsic monitor nếu chúng được lấy lồng với ReentrantLock hoặc monitor khác.

Ví dụ lỗi:

~~~java
synchronized (lockA) {
    synchronized (lockB) {
        update();
    }
}
~~~

Một đường gọi khác lấy lockB trước lockA vẫn tạo ra chu trình chờ.

Cách sửa là sắp xếp thứ tự monitor trước khi vào vùng đồng bộ:

~~~java
if (idA.equals(idB)) {
    synchronized (lockA) {
        updateOne();
    }
} else {
    Object first = idA.compareTo(idB) < 0 ? lockA : lockB;
    Object second = first == lockA ? lockB : lockA;

    synchronized (first) {
        synchronized (second) {
            updateBoth();
        }
    }
}
~~~

Trong mã thực tế, nên dùng khóa riêng tư private final Object thay vì khóa trên this, chuỗi intern hoặc đối tượng công khai. Khóa trên đối tượng công khai có thể bị mã ngoài lớp lấy theo thứ tự mà lớp không kiểm soát được.

Không trộn monitor và explicit lock tùy tiện. Nếu một luồng lấy monitor rồi ReentrantLock, còn luồng khác lấy ReentrantLock rồi monitor, deadlock vẫn xảy ra. Tốt nhất chuẩn hóa một cơ chế cho cùng phạm vi tài nguyên.

## 11. ReadWriteLock và bế tắc khi nâng cấp khóa

ReentrantReadWriteLock có read lock và write lock. Nhiều reader có thể giữ read lock cùng lúc, còn writer cần quyền độc quyền.

Một lỗi phổ biến là giữ read lock rồi cố lấy write lock để nâng cấp:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Có thể chờ vô thời hạn.
        try {
            update();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
~~~

Nếu luồng giữ read lock chờ write lock, writer không thể lấy quyền độc quyền vì read lock vẫn còn được giữ. ReentrantReadWriteLock không hỗ trợ nâng cấp read-to-write theo cách này.

Các lựa chọn:

- Lấy write lock ngay từ đầu nếu biết thao tác có thể cập nhật.
- Nhả read lock, lấy write lock, rồi kiểm tra lại điều kiện vì dữ liệu có thể đã thay đổi.
- Dùng một giao thức version/CAS nếu phù hợp.
- Tách bước đọc tính toán khỏi bước commit có kiểm tra version.

Có thể downgrade write lock thành read lock bằng cách lấy read lock trong khi đang giữ write lock, sau đó nhả write lock. Đây là chiều chuyển được hỗ trợ; vẫn phải tuân thủ thứ tự khóa với các tài nguyên khác.

## 12. StampedLock và khóa không tái nhập

StampedLock hỗ trợ write lock, read lock và optimistic read. Nó không phải khóa tái nhập. Một luồng không nên lấy write lock rồi gọi helper lại lấy write lock trên cùng StampedLock, vì helper có thể chờ chính luồng đang giữ khóa.

Với optimistic read, luồng đọc dữ liệu mà chưa lấy read lock, sau đó xác minh stamp. Nếu có writer can thiệp, phải đọc lại dưới read lock.

StampedLock hữu ích cho một số cấu trúc đọc nhiều, nhưng không thay thế quy tắc thứ tự khi một thao tác lấy nhiều khóa. Vì khóa không tái nhập, cần thiết kế rõ helper nào được phép gọi trong vùng đang giữ stamp.

## 13. Thứ tự khóa trong thao tác file persistence

Một thao tác cập nhật file có thể liên quan:

- Khóa metadata của store.
- Khóa tenant hoặc bucket.
- Khóa record.
- Khóa journal.
- Khóa trong JVM.
- FileLock trên tệp lock để phối hợp nhiều tiến trình.

Hãy định nghĩa một thứ tự chung. Ví dụ:

~~~text
1. JVM store lock
2. JVM bucket lock
3. JVM record lock
4. OS FileLock cho lock file tương ứng
5. Ghi journal và công bố dữ liệu
~~~

Đây chỉ là một thứ tự minh họa. Dự án phải chọn thứ tự phù hợp với giao thức của mình và bảo đảm mọi đường code đều theo đúng thứ tự đó.

Không để một luồng lấy FileLock rồi gọi helper lấy JVM lock nếu đường khác lấy JVM lock trước rồi chờ FileLock. Hai lớp khóa khác nhau vẫn có thể tạo thành cùng một chu trình deadlock.

FileLock là cơ chế khóa trên vùng byte của file để phối hợp giữa các tiến trình. Tính advisory hay mandatory phụ thuộc hệ điều hành và hệ thống tệp. Nó không thay thế ReentrantLock để đồng bộ các luồng trong cùng JVM. Trên một JVM, các vùng khóa file chồng lấn đã được giữ có thể gây OverlappingFileLockException thay vì chờ nhau; vì vậy cần phối hợp bằng khóa JVM trước khi xin file lock.

## 14. Giảm thời gian giữ khóa

Khóa càng được giữ lâu, xác suất tranh chấp và lock convoy càng cao. Trong ứng dụng file persistence, I/O có thể chậm bất thường do thiết bị, antivirus, network filesystem hoặc cache miss.

Một số cách giảm thời gian giữ khóa:

- Parse và validate dữ liệu đầu vào trước khi lấy khóa nếu không phụ thuộc trạng thái đang khóa.
- Tính payload mới trong bộ nhớ trước khi vào vùng commit.
- Không gọi network, callback của plugin hoặc mã do bên ngoài cung cấp khi đang giữ khóa.
- Không log đồng bộ hoặc thực hiện tác vụ dài trong critical section nếu không cần.
- Chỉ giữ khóa trong phạm vi cần bảo vệ invariant.
- Nếu ghi tệp tạm ngoài khóa, khi vào vùng commit phải xác minh version/generation chưa thay đổi rồi mới publish.
- Không trả reference tới mutable state sau khi nhả khóa nếu caller có thể sửa nó ngoài vùng bảo vệ.

Không thể luôn đưa I/O ra ngoài khóa. Nếu một chuỗi thao tác cần giữ invariant xuyên suốt đọc-sửa-ghi, phải có cơ chế commit hoặc version check bảo vệ. Việc tối ưu thời gian khóa không được tạo ra lost update hoặc ghi đè dữ liệu mới hơn.

### Chuẩn bị ngoài khóa, xác nhận trong khóa

Một pattern thường dùng:

1. Đọc snapshot cùng version hiện tại.
2. Tính nội dung mới ngoài khóa.
3. Ghi và xác minh tệp staging.
4. Lấy khóa commit theo thứ tự toàn cục.
5. Đọc lại version hiện hành.
6. Nếu version đã thay đổi, hủy hoặc tính lại thao tác.
7. Nếu version khớp, publish staging và cập nhật metadata commit.
8. Nhả khóa.

Pattern này cần một version/generation token đáng tin cậy. Nếu chỉ kiểm tra mtime, có thể bỏ sót thay đổi hoặc gặp độ phân giải thời gian thấp.

## 15. Không gọi mã bên ngoài khi đang giữ khóa

Một callback có thể gọi ngược vào cùng store hoặc một service khác. Khi đó, thứ tự khóa thực tế phụ thuộc vào mã callback và khó kiểm soát.

Ví dụ:

~~~java
recordLock.lock();
try {
    listener.onRecordUpdated(record);
} finally {
    recordLock.unlock();
}
~~~

Nếu listener gọi service khác rồi service đó cần khóa thấp hơn hoặc khóa của một record khác, deadlock có thể xảy ra.

Nên tạo immutable event/snapshot trong vùng bảo vệ, nhả khóa rồi mới gọi listener:

~~~java
RecordSnapshot snapshot;

recordLock.lock();
try {
    updateRecord();
    snapshot = createSnapshot();
} finally {
    recordLock.unlock();
}

listener.onRecordUpdated(snapshot);
~~~

Nếu callback phải nằm trong transaction logic, hãy đưa nó vào một giao thức rõ ràng với thứ tự khóa đã định. Không giả định callback luôn nhanh, không tái nhập hoặc không lấy khóa khác.

## 16. Timeout, tryLock và xử lý interrupt

Thứ tự khóa giúp loại bỏ circular wait trong phạm vi đã được tuân thủ. Tuy vậy, ứng dụng vẫn có thể bị chờ lâu do contention, thread bị pause hoặc lỗi thiết kế khác. Timeout giúp giới hạn thời gian chờ và tạo đường thoát có kiểm soát.

Ví dụ:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

static boolean tryUpdate(
        ReentrantLock first,
        ReentrantLock second,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    boolean firstHeld = false;
    boolean secondHeld = false;

    try {
        firstHeld = first.tryLock(timeout, unit);
        if (!firstHeld) {
            return false;
        }

        secondHeld = second.tryLock(timeout, unit);
        if (!secondHeld) {
            return false;
        }

        updateBoth();
        return true;
    } finally {
        if (secondHeld) {
            second.unlock();
        }
        if (firstHeld) {
            first.unlock();
        }
    }
}
~~~

Đoạn mã trên chỉ minh họa quản lý timeout và partial acquisition. Trong ứng dụng thật, first và second phải được sắp xếp theo cùng thứ tự toàn cục trước khi gọi. Timeout cho mỗi lần lấy khóa có thể làm tổng thời gian chờ dài hơn timeout dự kiến; nếu cần một deadline chung, tính thời điểm kết thúc bằng System.nanoTime() và truyền thời gian còn lại cho mỗi lần tryLock.

Khi tryLock bị interrupt, để InterruptedException truyền lên hoặc xử lý theo chính sách rồi khôi phục cờ interrupt nếu cần. Không nuốt interrupt và tiếp tục chờ như thể không có yêu cầu hủy.

Timeout không chứng minh rằng không có deadlock. Nó chỉ giúp một luồng thoát khỏi lần chờ hiện tại. Nếu thứ tự khóa sai, retry đồng thời có thể lặp lại cùng vấn đề.

## 17. Dùng lockInterruptibly cho tác vụ có thể hủy

Với tác vụ nền hoặc request có thể bị hủy, lockInterruptibly() cho phép luồng phản hồi interrupt khi đang chờ khóa.

~~~java
import java.util.concurrent.locks.ReentrantLock;

static void updateInterruptibly(
        ReentrantLock lock) throws InterruptedException {

    lock.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        lock.unlock();
    }
}
~~~

Nếu thao tác cần nhiều khóa, hãy lấy chúng theo thứ tự đã sắp xếp và ghi nhận từng khóa đã lấy. Nếu bị interrupt giữa chừng, finally phải nhả tất cả khóa đã lấy theo thứ tự ngược.

Không bắt InterruptedException rồi bỏ qua. Nếu method không thể truyền exception lên, hãy gọi Thread.currentThread().interrupt() sau khi hoàn tất cleanup để giữ lại tín hiệu hủy.

## 18. Fair lock, starvation và lock convoy

Fairness và deadlock là hai vấn đề khác nhau.

- Deadlock: một nhóm luồng tạo thành chu trình chờ khóa.
- Starvation: một luồng liên tục không được cấp tài nguyên vì các luồng khác luôn đi trước.
- Lock convoy: nhiều luồng xếp hàng sau một khóa bị giữ lâu, làm giảm throughput.

new ReentrantLock(true) bật chế độ fair, ưu tiên luồng chờ lâu hơn theo chính sách hàng đợi của khóa. Fair lock có thể giảm một số dạng starvation nhưng thường giảm throughput và không sửa được thứ tự lấy khóa sai.

Hãy đo thời gian chờ, thời gian giữ khóa và số lần timeout trước khi đổi fairness. Không bật fair lock cho mọi khóa chỉ vì ứng dụng từng gặp deadlock.

## 19. Deadlock trong method lồng nhau

Một lỗi khó phát hiện xuất hiện khi mỗi method riêng lẻ có vẻ đúng:

~~~java
void updateTenant(String tenantId, String recordId) {
    ReentrantLock tenant = tenantLock(tenantId);
    tenant.lock();
    try {
        updateRecord(recordId);
    } finally {
        tenant.unlock();
    }
}

void updateRecord(String recordId) {
    ReentrantLock record = recordLock(recordId);
    record.lock();
    try {
        updateTenantMetadata();
    } finally {
        record.unlock();
    }
}
~~~

Method cấp tenant lấy tenant trước record, nhưng method cấp record có thể lấy record trước rồi gọi lại tenant. Hai luồng đi qua hai entry point khác nhau có thể tạo chu trình.

Cần xem xét thứ tự khóa xuyên suốt call graph, không chỉ từng method. Một cách hữu ích là lập bảng:

| Method | Khóa có thể lấy | Khóa đang giữ khi gọi |
|---|---|---|
| updateTenant | Tenant, Record | Không |
| updateRecord | Record, Journal | Có thể đang giữ Tenant |
| rebuildIndex | Store, Bucket | Có thể đang giữ Record |
| cleanup | Store, Bucket, Record | Không |

Nếu một method được gọi khi caller đang giữ khóa rank cao hơn mà method lại lấy rank thấp hơn, cần đổi cấu trúc hoặc truyền context khóa đã được acquire theo thứ tự.

## 20. Cách thiết kế API để khó vi phạm thứ tự

Không nên để mọi lớp tự ý lấy khóa từ một registry chung mà không có quy ước. Có thể thiết kế API tập trung:

- withResourceLocks(keys, action) nhận tập key và tự sắp xếp.
- Một LockManager sở hữu comparator và cách chuẩn hóa ID.
- Các method bên trong vùng khóa có tên rõ như updateLocked, chỉ gọi khi caller đã giữ đúng khóa.
- Không expose trực tiếp đối tượng lock cho mã ngoài module.
- Có thể bật kiểm tra thứ tự trong môi trường test hoặc debug.

Ví dụ cách phân chia trách nhiệm:

~~~text
Public API
   |
   v
LockManager.withLocks(resourceKeys)
   |
   +-- normalize keys
   +-- deduplicate
   +-- sort by global order
   +-- acquire in ascending order
   |
   v
Repository.updateLocked(...)
   |
   +-- assumes required locks are held
   +-- performs state transition
   |
   v
release in reverse order
~~~

Một API trung tâm làm quy tắc dễ kiểm tra hơn. Tuy nhiên, helper updateLocked cần được giới hạn phạm vi truy cập hoặc ghi rõ contract; nếu caller có thể gọi tùy ý, họ vẫn có thể bỏ qua bước lấy khóa.

## 21. Chẩn đoán deadlock bằng thread dump

Khi ứng dụng bị treo, lấy thread dump để xem luồng nào đang chờ khóa nào và luồng nào đang giữ khóa đó.

Các công cụ thường dùng:

~~~bash
jcmd <pid> Thread.print
~~~

hoặc:

~~~bash
jstack <pid>
~~~

Trong JVM, ThreadMXBean có thể phát hiện một số deadlock liên quan monitor và ownable synchronizer:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

static void reportDeadlockedThreads() {
    ThreadMXBean bean = ManagementFactory.getThreadMXBean();
    long[] ids = bean.findDeadlockedThreads();

    if (ids == null || ids.length == 0) {
        return;
    }

    ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
    for (ThreadInfo info : infos) {
        System.err.println(info);
    }
}
~~~

findDeadlockedThreads() có thể phát hiện chu trình liên quan intrinsic monitor và ownable synchronizer như ReentrantLock. Nó không phát hiện mọi kiểu chờ ứng dụng, chẳng hạn một luồng chờ network response mà response handler lại phụ thuộc vào luồng đang chờ đó.

Log bổ sung nên ghi:

- Thread name và operation ID.
- Resource key đang chờ.
- Các resource key đang giữ nếu hệ thống theo dõi được.
- Thời gian bắt đầu chờ.
- Lock rank hoặc thứ tự acquire.
- Timeout, interrupt và retry count.

Không log nội dung bản ghi nhạy cảm chỉ để chẩn đoán khóa.

## 22. Kiểm thử thứ tự khóa

Một kiểm thử deadlock cần tạo tranh chấp có kiểm soát. Chỉ chạy nhiều luồng ngẫu nhiên rồi hy vọng deadlock xuất hiện không đủ tin cậy.

Có thể dùng CountDownLatch hoặc CyclicBarrier để cho các luồng bắt đầu gần như cùng lúc, sau đó dùng Future.get(timeout, unit) để bảo đảm test không treo vô hạn.

Các tình huống cần kiểm thử:

| Tình huống | Điều cần xác nhận |
|---|---|
| Hai luồng cập nhật A và B theo request order ngược nhau | Cả hai dùng cùng thứ tự khóa |
| Batch có ID trùng | Khóa chỉ được lấy một lần cho mỗi key |
| Batch chứa nhiều resource | Comparator tạo thứ tự xác định |
| Interrupt giữa lúc lấy khóa | Các khóa đã lấy được nhả |
| Timeout ở khóa thứ hai | Khóa thứ nhất được nhả |
| Exception trong critical section | Mọi khóa được nhả trong finally |
| Hai ID hash vào cùng stripe | Không khóa trùng stripe hai lần |
| Helper lồng nhau | Không vi phạm rank toàn cục |
| Reader và writer | Không deadlock khi chuyển read/write theo protocol |
| JVM lock và FileLock | Mọi call site tuân thủ cùng thứ tự |

### Ví dụ test với timeout

~~~java
import org.junit.jupiter.api.Test;

import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

@Test
void oppositeInputOrderCompletes() throws Exception {
    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    Future<?> first = null;
    Future<?> second = null;
    try {
        first = pool.submit(() -> {
            ready.countDown();
            start.await();
            updateResources(Arrays.asList("record-A", "record-B"));
            return null;
        });
        second = pool.submit(() -> {
            ready.countDown();
            start.await();
            updateResources(Arrays.asList("record-B", "record-A"));
            return null;
        });

        if (!ready.await(2, TimeUnit.SECONDS)) {
            throw new AssertionError("Worker threads không sẵn sàng");
        }
        start.countDown();
        first.get(3, TimeUnit.SECONDS);
        second.get(3, TimeUnit.SECONDS);
    } finally {
        start.countDown();
        if (first != null) {
            first.cancel(true);
        }
        if (second != null) {
            second.cancel(true);
        }
        pool.shutdownNow();
    }
}
~~~

updateResources trong test phải đi qua LockManager có sắp xếp key và truyền InterruptedException ra ngoài để cancel(true) có thể dừng task đang chờ khóa. Test cần dùng hai task thực sự chạy đồng thời; nếu task chạy tuần tự, nó không kiểm tra được tranh chấp.

Timeout là giới hạn an toàn cho test, không phải bằng chứng tuyệt đối rằng mọi lịch chạy đều không deadlock. Có thể bổ sung stress test lặp lại với nhiều ID và nhiều thứ tự đầu vào.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lấy khóa theo thứ tự request | Hai request đảo thứ tự có thể deadlock | Chuẩn hóa, deduplicate và sort key |
| Mỗi module tự định nghĩa comparator | Hai call path có thứ tự khác nhau | Dùng một LockManager chung |
| Giữ khóa rank cao rồi gọi method lấy rank thấp | Tạo cạnh ngược trong lock graph | Thiết kế lại call graph hoặc acquire trước toàn bộ khóa |
| Quên unlock khi exception | Khóa bị giữ lâu hoặc vĩnh viễn | Dùng try/finally |
| Chỉ dùng timeout mà không sửa thứ tự | Lỗi lặp lại dưới tải | Sửa nguyên nhân circular wait |
| Xóa lock registry entry ngay khi unlock | Hai khóa khác nhau cùng bảo vệ một ID | Dùng striping hoặc lifecycle/ref count an toàn |
| Nâng cấp read lock lên write lock | Luồng tự chờ quyền độc quyền | Nhả read, lấy write và kiểm tra lại |
| Callback khi đang giữ khóa | Callback lấy khóa khác hoặc gọi ngược | Nhả khóa rồi phát event immutable |
| FileLock và JVM lock không có thứ tự chung | Deadlock giữa hai lớp khóa | Định nghĩa thứ tự acquire thống nhất |
| Dùng fair lock như cách chữa deadlock | Vẫn còn circular wait | Dùng global lock order |

## 24. Quy trình triển khai thứ tự khóa

Khi đưa quy tắc thứ tự khóa vào một repository lưu trữ, có thể làm theo trình tự:

1. Liệt kê tất cả khóa đang dùng: monitor, ReentrantLock, read/write lock, lock striping và FileLock.
2. Xác định tài nguyên logic mà mỗi khóa bảo vệ.
3. Gán rank cho từng loại khóa.
4. Chọn resource key ổn định và comparator toàn phần cho khóa cùng rank.
5. Tạo một LockManager duy nhất để chuẩn hóa, deduplicate và sắp xếp khóa.
6. Sửa các thao tác nhiều record để lấy khóa theo thứ tự tăng dần.
7. Rà soát method lồng nhau và callback để phát hiện cạnh lấy khóa ngược.
8. Quy định thứ tự giữa khóa JVM và file lock.
9. Dùng try/finally hoặc helper quản lý khóa để nhả theo thứ tự ngược.
10. Thêm timeout hoặc interrupt cho tác vụ cần khả năng hủy.
11. Ghi log thời gian chờ và thông tin resource key.
12. Kiểm thử hai request có thứ tự đầu vào ngược nhau, batch, exception và interrupt.

## Checklist thiết kế

Trước khi đưa concurrency control vào vận hành, hãy xác nhận:

- Đã liệt kê mọi loại khóa có thể được lấy lồng nhau chưa?
- Mỗi loại khóa có rank rõ ràng không?
- Các khóa cùng rank có tie-breaker ổn định không?
- Resource key có đại diện đúng cùng một tài nguyên ở mọi call site không?
- Danh sách khóa có được chuẩn hóa, loại trùng và sắp xếp trước khi acquire không?
- Các khóa có được nhả theo thứ tự ngược trong finally không?
- Helper lồng nhau có thể lấy khóa rank thấp hơn không?
- Callback hoặc I/O bên ngoài có chạy trong critical section không?
- ReadWriteLock có đường nâng cấp read-to-write không?
- JVM lock và FileLock có thứ tự chung không?
- Timeout và interrupt có được xử lý mà không làm mất tín hiệu hủy không?
- Có thread dump và metric để điều tra lock wait không?
- Có kiểm thử nhiều luồng với thứ tự resource ngược nhau không?
- Lock registry có nguy cơ tăng không giới hạn hoặc xóa khóa sai thời điểm không?

## Kết luận

Deadlock thường xuất hiện khi các luồng lấy cùng một nhóm khóa theo thứ tự khác nhau. Việc đặt tên khóa hoặc thêm try/finally không đủ để loại bỏ chu trình chờ. Cần xác định thứ tự khóa toàn cục, chuẩn hóa resource key, sắp xếp và loại trùng trước khi lấy nhiều khóa, rồi nhả khóa theo thứ tự ngược.

Trong ứng dụng lưu trữ tệp, quy tắc phải bao phủ cả khóa metadata, tenant, bucket, record, journal và FileLock liên tiến trình. Kết hợp LockManager tập trung, critical section ngắn, timeout/interrupt, thread dump và kiểm thử cạnh tranh sẽ giúp các thao tác đồng thời tiếp tục tiến triển mà không mắc kẹt vì thứ tự khóa.

