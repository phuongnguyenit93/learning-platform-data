# Phân biệt đọc ảnh chụp ổn định và đọc trạng thái đang thay đổi

Trong một ứng dụng Java có nhiều thread cùng truy cập dữ liệu, một reader cần biết mình đang đọc **một ảnh chụp ổn định (snapshot)** hay đang quan sát **trạng thái sống (live state)** có thể đổi trong lúc đọc. Hai cách đọc đều hữu ích, nhưng chúng đưa ra những bảo đảm khác nhau.

Ví dụ, một dịch vụ lập chỉ mục tệp có thể cập nhật danh sách tệp khi watcher phát hiện thay đổi. Màn hình theo dõi có thể muốn hiển thị số lượng tệp mới nhất ở mỗi lần làm mới. Trong khi đó, một tác vụ xuất báo cáo cần dùng cùng một danh sách và cùng tổng dung lượng từ đầu đến cuối. Nếu báo cáo đọc lại trạng thái dùng chung ở nhiều thời điểm, nó có thể lấy danh sách từ phiên bản mới nhưng tổng dung lượng từ phiên bản cũ.

Bài học này trình bày cách chọn ngữ nghĩa đọc, cách công bố dữ liệu an toàn giữa các thread và cách giữ một snapshot nhất quán khi trạng thái trong bộ nhớ tiếp tục thay đổi.

Các ví dụ dùng Java 17 trở lên để sử dụng record, Map.copyOf và các API hiện đại. Với JDK cũ hơn, có thể thay record bằng lớp final có constructor kiểm tra đầu vào và accessor chỉ trả dữ liệu bất biến hoặc defensive copy.

## 1. Snapshot và live state khác nhau thế nào?

**Snapshot** là một tập dữ liệu đại diện cho trạng thái tại một thời điểm logic. Sau khi reader lấy snapshot, các thay đổi mới của writer không làm thay đổi nội dung snapshot mà reader đang giữ.

**Live state** là trạng thái dùng chung mà reader quan sát tại thời điểm truy cập. Những lần đọc khác nhau có thể nhận các giá trị khác nhau nếu writer cập nhật xen kẽ.

| Tiêu chí | Snapshot ổn định | Live state |
|---|---|---|
| Ý nghĩa | Một phiên bản nhất quán tại một thời điểm logic | Giá trị hiện tại tại từng lần truy cập |
| Trong lúc reader xử lý | Không đổi nếu dữ liệu snapshot bất biến | Có thể thay đổi |
| Tính nhất quán giữa nhiều trường | Có thể bảo đảm cùng một phiên bản | Phụ thuộc cơ chế đồng bộ |
| Chi phí | Có thể cần copy, tạo version hoặc giữ dữ liệu cũ | Thường ít copy hơn |
| Trường hợp phù hợp | Báo cáo, export, backup, tính tổng, xử lý batch | Dashboard, counter, tiến độ, health status |
| Rủi ro chính | Tốn bộ nhớ và cần quản lý vòng đời phiên bản | Đọc trộn nhiều trạng thái hoặc thấy kết quả thay đổi giữa chừng |

Ví dụ, một dashboard hiển thị số lượng tệp có thể đọc fileCount ở mỗi lần refresh. Nhưng một báo cáo chứa danh sách tên tệp, số lượng và tổng dung lượng phải lấy tất cả từ cùng một snapshot.

### Một ví dụ về kết quả trộn phiên bản

Giả sử trạng thái ban đầu có hai tệp:

~~~text
Phiên bản 10:
  a.txt = 100 byte
  b.txt = 200 byte
  tổng = 300 byte
~~~

Writer thay b.txt bằng phiên bản 500 byte và cập nhật chỉ mục:

~~~text
Phiên bản 11:
  a.txt = 100 byte
  b.txt = 500 byte
  tổng = 600 byte
~~~

Nếu reader lấy danh sách ở phiên bản 10, sau đó writer cập nhật, rồi reader lấy tổng dung lượng ở phiên bản 11, báo cáo có thể chứa danh sách cũ nhưng tổng mới. Mỗi lần đọc riêng lẻ đều có thể hợp lệ, nhưng toàn bộ kết quả không đại diện cho một trạng thái duy nhất.

## 2. Snapshot cần một ranh giới nhất quán

Snapshot không đơn giản là “đọc nhanh” hoặc “copy dữ liệu”. Nó cần một ranh giới xác định để reader biết các giá trị thuộc cùng một phiên bản.

Một số cách tạo ranh giới:

- **Khóa:** reader lấy read lock, sao chép dữ liệu liên quan rồi nhả khóa; writer cần write lock khi thay đổi dữ liệu.
- **Đối tượng bất biến:** writer tạo một object graph hoàn chỉnh rồi công bố một tham chiếu mới; reader giữ tham chiếu đã nhận.
- **Atomic reference:** thay một tham chiếu gốc bằng thao tác nguyên tử để mọi reader mới nhìn thấy cùng một phiên bản đã hoàn chỉnh.
- **Version hoặc generation:** dữ liệu được gắn version; reader chọn một version và dùng nó xuyên suốt tác vụ.

Một snapshot có thể được biểu diễn bằng một object chứa nhiều trường. Điều quan trọng là reader lấy object đó một lần và không truy cập lại nguồn live state để hoàn thành cùng một phép tính.

~~~mermaid
flowchart TD
    W["Writer tạo trạng thái mới"] --> A["Xây dựng snapshot hoàn chỉnh"]
    A --> P["Công bố tham chiếu mới"]
    P --> N["Reader mới lấy snapshot N+1"]
    P --> O["Reader cũ tiếp tục dùng snapshot N"]
    O --> R["Hoàn tất xử lý trên N"]
    N --> S["Xử lý trên N+1"]
~~~

Một reader cũ có thể tiếp tục dùng snapshot N sau khi writer đã công bố N+1. Đó là hành vi đúng nếu tác vụ của reader yêu cầu tính nhất quán theo snapshot. Không cần buộc reader chuyển sang dữ liệu mới giữa chừng.

## 3. Vì sao nhiều lần đọc live state có thể không nhất quán?

Trong Java, nhiều thread có thể chạy xen kẽ. Nếu dữ liệu dùng chung được đọc và ghi mà không có cơ chế đồng bộ phù hợp, chương trình có thể gặp:

- **Visibility:** thread reader không nhất thiết nhìn thấy ngay giá trị mà thread writer vừa ghi.
- **Atomicity:** một thao tác gồm nhiều bước có thể bị xen ngang.
- **Ordering:** compiler hoặc CPU có thể sắp xếp lại thao tác trong giới hạn của Java Memory Model.
- **Invariant violation:** các trường vốn phải đúng cùng nhau lại bị quan sát ở những giá trị thuộc hai lần cập nhật khác nhau.

Ví dụ, một trạng thái gồm recordCount và totalBytes:

~~~java
final class MutableStats {
    long recordCount;
    long totalBytes;
}
~~~

Writer cập nhật hai trường:

~~~java
stats.recordCount = 120;
stats.totalBytes = 6400;
~~~

Nếu reader không đồng bộ, nó có thể quan sát recordCount mới cùng totalBytes cũ. Việc mỗi trường là long không làm cho cặp hai trường trở thành một giao dịch nguyên tử.

volatile trên từng trường có thể cải thiện visibility cho từng biến, nhưng không biến hai phép gán thành một cập nhật đồng thời. Nếu nghiệp vụ yêu cầu hai trường thuộc cùng một phiên bản, cần công bố chúng như một đơn vị hoặc dùng khóa bảo vệ invariant.

### Không dùng sleep để tạo thứ tự thread

Đặt Thread.sleep() giữa các thao tác không phải cách đồng bộ. Nó chỉ làm một thread tạm dừng trong một khoảng thời gian; không tạo ra hợp đồng happens-before và không bảo đảm thread kia đã hoàn thành. Dùng lock, latch, barrier, future hoặc cơ chế đồng bộ tương ứng với mục đích.

## 4. Tạo snapshot bất biến và công bố bằng AtomicReference

Một cách hiệu quả để reader có snapshot ổn định là xây dựng một object mới hoàn chỉnh rồi công bố tham chiếu đến object đó bằng **AtomicReference**. Reader đọc tham chiếu một lần. Vì object snapshot không bị sửa sau khi công bố, reader có thể xử lý mà không giữ khóa trong suốt tác vụ.

Ví dụ danh mục tệp:

~~~java
import java.util.Map;
import java.util.Objects;

record FileEntry(String relativePath, long size) {
    FileEntry {
        Objects.requireNonNull(relativePath, "relativePath");
        if (size < 0) {
            throw new IllegalArgumentException("size không được âm");
        }
    }
}

record CatalogSnapshot(long version, Map<String, FileEntry> entries) {
    CatalogSnapshot {
        if (version < 0) {
            throw new IllegalArgumentException("version không được âm");
        }
        entries = Map.copyOf(entries);
    }
}
~~~

Hai record trên được thiết kế bất biến: các thành phần là giá trị bất biến và constructor của CatalogSnapshot tạo một bản sao không thể sửa của map đầu vào. Map.copyOf chỉ tạo bản sao nông; ví dụ này an toàn vì FileEntry cũng bất biến.

Một kho dữ liệu công bố snapshot mới:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class FileCatalog {
    private final AtomicReference<CatalogSnapshot> current =
        new AtomicReference<>(new CatalogSnapshot(0, Map.of()));

    CatalogSnapshot snapshot() {
        return current.get();
    }

    void upsert(FileEntry entry) {
        Objects.requireNonNull(entry, "entry");

        while (true) {
            CatalogSnapshot before = current.get();

            Map<String, FileEntry> updated =
                new HashMap<>(before.entries());
            updated.put(entry.relativePath(), entry);

            CatalogSnapshot after = new CatalogSnapshot(
                Math.addExact(before.version(), 1),
                updated
            );

            if (current.compareAndSet(before, after)) {
                return;
            }
        }
    }
}
~~~

Writer không sửa map đang được reader dùng. Nó copy map cũ, áp dụng thay đổi lên bản copy, tạo snapshot mới rồi dùng compareAndSet để công bố. Nếu một writer khác đã thay snapshot trước đó, CAS thất bại; vòng lặp đọc phiên bản mới nhất và xây dựng lại kết quả.

### Reader phải giữ tham chiếu snapshot một lần

~~~java
static long totalBytes(FileCatalog catalog) {
    CatalogSnapshot snapshot = catalog.snapshot();

    return snapshot.entries()
        .values()
        .stream()
        .mapToLong(FileEntry::size)
        .reduce(0L, Math::addExact);
}
~~~

Nếu reader cần nhiều thông tin, hãy lấy snapshot một lần rồi dùng biến cục bộ đó trong toàn bộ tác vụ:

~~~java
CatalogSnapshot snapshot = catalog.snapshot();

long version = snapshot.version();
int fileCount = snapshot.entries().size();
long totalBytes = snapshot.entries().values().stream()
    .mapToLong(FileEntry::size)
    .reduce(0L, Math::addExact);
~~~

Không gọi catalog.snapshot() riêng cho từng trường nếu các giá trị phải thuộc cùng một phiên bản. Mỗi lần gọi có thể trả về một snapshot mới sau khi writer công bố.

### CAS và cập nhật có thể chạy lại

Vòng lặp CAS có thể tính lại nhiều lần khi nhiều writer cạnh tranh. Vì vậy, phần xây dựng snapshot phải là phép tính thuần trên dữ liệu đã đọc:

- Không gửi email, ghi log nghiệp vụ một lần duy nhất hoặc thực hiện I/O bên trong phép tính có thể chạy lại.
- Không sửa object thuộc snapshot cũ.
- Chỉ công bố kết quả sau khi đã xây dựng hoàn chỉnh.
- Nếu cập nhật phụ thuộc vào trạng thái hiện tại, tính lại từ snapshot mới sau khi CAS thất bại.

Map copy trong ví dụ có chi phí O(n) cho mỗi lần cập nhật. Cách này phù hợp khi số lần đọc nhiều, số lần ghi ít và snapshot không quá lớn. Với dữ liệu lớn hoặc ghi thường xuyên, cân nhắc cấu trúc dữ liệu persistent, chia partition hoặc khóa đọc/ghi.

## 5. Bất biến phải là bất biến sâu

Một object có field final chưa chắc đã bất biến. Nếu field trỏ tới một collection hoặc mảng có thể sửa, nội dung bên trong vẫn có thể thay đổi sau khi snapshot được công bố.

Ví dụ sau chỉ tạo view không cho sửa qua tham chiếu trả về, nhưng vẫn nhìn thấy thay đổi từ map gốc:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, String> source = new HashMap<>();
source.put("a.txt", "ready");

Map<String, String> view =
    java.util.Collections.unmodifiableMap(source);

source.put("b.txt", "pending");

// view cũng nhìn thấy b.txt vì nó vẫn trỏ tới source.
~~~

**Collections.unmodifiableMap** tạo một view không cho sửa thông qua view đó; nó không sao chép dữ liệu và không ngăn người giữ tham chiếu gốc thay đổi map.

**Map.copyOf** và **List.copyOf** tạo collection không sửa được từ góc nhìn caller, nhưng vẫn là bản sao nông. Nếu phần tử bên trong có thể thay đổi, snapshot vẫn có thể thay đổi gián tiếp.

Với mảng byte hoặc object mutable, cần copy cả lúc nhận vào và lúc trả ra:

~~~java
import java.util.Arrays;

final class ImmutablePayload {
    private final byte[] bytes;

    ImmutablePayload(byte[] bytes) {
        this.bytes = Arrays.copyOf(bytes, bytes.length);
    }

    byte[] bytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

Nếu getter trả về trực tiếp mảng nội bộ, caller có thể sửa snapshot. Với object graph phức tạp, hãy dùng kiểu dữ liệu bất biến ở mọi tầng hoặc tạo defensive copy sâu theo schema.

Các quy tắc cần nhớ:

- Dùng final cho tham chiếu sau khi khởi tạo.
- Không giữ alias tới collection mutable mà caller còn có thể sửa.
- Copy collection ở biên nhận dữ liệu.
- Phần tử collection nên là immutable value object.
- Với array, buffer hoặc DTO mutable, kiểm soát cả constructor và accessor.
- Không trả tham chiếu trực tiếp tới map hoặc list nội bộ có thể bị writer sửa.

## 6. Safe publication: làm cho reader nhìn thấy snapshot đã hoàn chỉnh

Tạo object bất biến mới là chưa đủ nếu tham chiếu được truyền giữa các thread bằng cách không có quan hệ đồng bộ phù hợp. Java Memory Model quy định các cơ chế để thao tác ghi của writer trở nên nhìn thấy được đối với reader.

Các cơ chế thường dùng gồm:

- Ghi và đọc cùng một biến volatile.
- Công bố qua AtomicReference hoặc các lớp atomic khác.
- Ghi và đọc dưới cùng một monitor synchronized.
- Unlock một Lock rồi lock cùng đối tượng ở thread khác.
- Truyền object qua các cấu trúc concurrent như BlockingQueue.
- Khởi tạo an toàn qua static initializer.

### Dùng volatile cho tham chiếu snapshot

Nếu chỉ có một writer hoặc writer đã được tuần tự hóa ở nơi khác, một volatile reference có thể đủ để công bố snapshot bất biến:

~~~java
import java.util.Map;

final class SnapshotHolder {
    private volatile CatalogSnapshot current =
        new CatalogSnapshot(0, Map.of());

    CatalogSnapshot snapshot() {
        return current;
    }

    void publish(CatalogSnapshot completeSnapshot) {
        current = completeSnapshot;
    }
}
~~~

Writer tạo xong object rồi gán tham chiếu volatile. Reader đọc tham chiếu volatile và sử dụng object đã công bố. Việc ghi volatile happens-before một lần đọc volatile tương ứng nhìn thấy giá trị đó; các thao tác khởi tạo trước khi publish được công bố cùng tham chiếu.

Tuy nhiên, volatile không làm thao tác đọc-sửa-ghi trở thành nguyên tử. Nếu hai writer cùng làm:

~~~java
CatalogSnapshot old = holder.snapshot();
CatalogSnapshot next = buildNext(old);
holder.publish(next);
~~~

một writer có thể ghi đè cập nhật của writer kia. Khi nhiều writer cùng cập nhật dựa trên giá trị cũ, dùng AtomicReference với CAS hoặc khóa để bảo vệ toàn bộ chu trình.

### Vì sao không chỉ đánh dấu từng field là volatile?

Giả sử một snapshot gồm version, recordCount và totalBytes. Nếu ba field được cập nhật riêng, reader vẫn có thể đọc version mới cùng các giá trị khác thuộc lần cập nhật cũ. Một volatile reference tới object hoàn chỉnh giúp công bố cả nhóm giá trị như một đơn vị logic.

Tương tự, đặt từng trường trong một AtomicReference riêng cũng không tạo ra một snapshot chung. Reader có thể đọc tham chiếu thứ nhất trước lần publish và tham chiếu thứ hai sau lần publish. Khi nhiều trường phải nhất quán, hãy gom chúng vào một immutable root object rồi công bố root đó bằng một AtomicReference.

## 7. Dùng ReadWriteLock khi trạng thái phải mutable

Không phải lúc nào cũng có thể biểu diễn dữ liệu bằng object bất biến. Một cấu trúc lớn có thể cần cập nhật tại chỗ hoặc nhiều trường cần thay đổi cùng nhau. Khi đó, dùng một khóa để bảo vệ mọi thao tác đọc và ghi trên cấu trúc.

**ReentrantReadWriteLock** có hai loại khóa:

- Read lock cho phép nhiều reader cùng giữ khóa.
- Write lock là độc quyền; writer phải chờ các reader và writer khác nhả khóa.
- Một thread đang giữ read lock không thể tùy tiện nâng cấp thành write lock; thiết kế nâng cấp cần tránh deadlock.

Ví dụ một catalog mutable nhưng cung cấp snapshot bằng bản sao:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

record CatalogView(long version, Map<String, Long> sizes) {
    CatalogView {
        sizes = Map.copyOf(sizes);
    }
}

final class LockedCatalog {
    private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();

    private final Map<String, Long> sizes = new HashMap<>();
    private long version;

    void put(String path, long size) {
        Lock write = rw.writeLock();
        write.lock();
        try {
            sizes.put(path, size);
            version = Math.addExact(version, 1);
        } finally {
            write.unlock();
        }
    }

    CatalogView snapshot() {
        Lock read = rw.readLock();
        read.lock();
        try {
            return new CatalogView(version, sizes);
        } finally {
            read.unlock();
        }
    }
}
~~~

Constructor của CatalogView tạo bản sao map trong lúc read lock vẫn đang được giữ. Sau khi snapshot trả về, reader có thể xử lý view bên ngoài lock. Writer được phép tiếp tục cập nhật map sau khi bản sao hoàn tất.

Nếu reader cần đọc nhiều trường nhưng không cần copy toàn bộ cấu trúc, có thể giữ read lock trong toàn bộ phép đọc:

~~~java
long totalSize() {
    Lock read = rw.readLock();
    read.lock();
    try {
        return sizes.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
    } finally {
        read.unlock();
    }
}
~~~

Giữ khóa trong thời gian cần thiết để duy trì invariant. Tránh thực hiện network I/O, chờ người dùng, sleep hoặc gọi callback không kiểm soát trong khi giữ khóa; những thao tác đó có thể kéo dài thời gian writer phải chờ hoặc tạo deadlock.

### Khi nào chọn snapshot copy và khi nào giữ read lock?

- Copy snapshot phù hợp khi reader cần xử lý lâu, còn writer nên tiếp tục cập nhật.
- Giữ read lock phù hợp khi phép đọc ngắn và copy quá tốn kém.
- Nếu nhiều reader thường xuyên đọc nhưng writer hiếm, read/write lock có thể tăng mức song song so với synchronized.
- Nếu writer thường xuyên cập nhật, read/write lock có thể không nhanh hơn khóa đơn giản; cần đo trên workload thật.
- Nếu snapshot rất lớn, cân nhắc immutable data structure hoặc chia dữ liệu thành nhiều vùng có version riêng.

Không trả map mutable nội bộ ra ngoài dù đang dùng ReadWriteLock. Caller có thể giữ tham chiếu và truy cập sau khi khóa đã nhả.

## 8. Concurrent collections không tự tạo snapshot toàn cục

Các lớp trong java.util.concurrent giúp nhiều thread thao tác an toàn trên collection. Nhưng **thread-safe collection** và **snapshot nhất quán của toàn bộ collection** là hai yêu cầu khác nhau.

### ConcurrentHashMap

ConcurrentHashMap hỗ trợ thao tác đồng thời như get, put, remove và compute. Tuy nhiên, iterator và traversal của nó thường có ngữ nghĩa **weakly consistent**: chúng có thể phản ánh một số cập nhật xảy ra sau khi iterator được tạo, nhưng không đại diện cho một ảnh chụp nguyên tử của toàn bộ map tại một thời điểm.

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Long> sizes = new ConcurrentHashMap<>();

sizes.put("a.txt", 100L);
sizes.put("b.txt", 200L);

long total = 0;
for (long size : sizes.values()) {
    total = Math.addExact(total, size);
}
~~~

Vòng lặp trên an toàn khi nhiều thread cập nhật map theo hợp đồng của ConcurrentHashMap, nhưng không đảm bảo tổng được tính từ một phiên bản duy nhất nếu writer thay đổi các entry trong lúc duyệt.

Nếu cần snapshot, hãy tạo bản sao dưới một khóa được mọi writer tuân thủ, hoặc công bố một immutable map qua AtomicReference. Chỉ gọi new HashMap<>(concurrentMap) không tự tạo ra ranh giới snapshot nguyên tử với mọi cập nhật đồng thời.

### CopyOnWriteArrayList

CopyOnWriteArrayList tạo bản sao mảng nội bộ khi có thay đổi. Iterator được tạo từ collection này duyệt một mảng ổn định tại thời điểm iterator được tạo:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();

listeners.add("listener-A");
listeners.add("listener-B");

var iterator = listeners.iterator();
listeners.add("listener-C");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Iterator trên không thấy listener-C vì nó đang duyệt snapshot mảng cũ. Đây là hành vi hữu ích khi đọc nhiều và ghi ít, ví dụ danh sách listener. Đổi lại, mỗi lần ghi tạo bản sao collection nên có thể tốn bộ nhớ và CPU nếu ghi thường xuyên.

Iterator snapshot chỉ ổn định cấu trúc collection; nếu phần tử là object mutable và bị sửa từ nơi khác, iterator vẫn có thể quan sát nội dung phần tử thay đổi. Muốn snapshot sâu, phần tử cũng phải bất biến hoặc được copy.

### Chọn collection theo ngữ nghĩa cần thiết

| Cấu trúc | Bảo đảm chính | Điều không nên giả định |
|---|---|---|
| HashMap + khóa | Đọc/ghi an toàn khi mọi truy cập dùng cùng khóa | Không an toàn nếu có đường truy cập bỏ qua khóa |
| ConcurrentHashMap | Thao tác trên entry an toàn khi truy cập đồng thời | Traversal không phải snapshot toàn map |
| CopyOnWriteArrayList | Iterator dùng mảng snapshot tại lúc tạo | Không phù hợp ghi thường xuyên; phần tử mutable vẫn có thể đổi |
| Immutable Map/List | Nội dung cấu trúc không đổi sau công bố | Bản sao nông không làm phần tử mutable trở thành immutable |
| AtomicReference tới immutable state | Thay toàn bộ phiên bản bằng một thao tác atomic | Mỗi lần get riêng có thể nhận version khác nhau |

## 9. Optimistic read với StampedLock

Khi reader rất thường xuyên đọc một vài trường đơn giản và writer ít cập nhật, **StampedLock** có chế độ optimistic read. Reader thử lấy một stamp mà không giữ read lock; sau khi đọc các trường, nó gọi validate để kiểm tra có writer nào lấy write lock trong khoảng đó hay không.

~~~java
import java.util.concurrent.locks.StampedLock;

record RangeSnapshot(long minimum, long maximum) {}

final class MutableRange {
    private final StampedLock lock = new StampedLock();

    private long minimum;
    private long maximum;

    void update(long newMinimum, long newMaximum) {
        long stamp = lock.writeLock();
        try {
            minimum = newMinimum;
            maximum = newMaximum;
        } finally {
            lock.unlockWrite(stamp);
        }
    }

    RangeSnapshot snapshot() {
        long stamp = lock.tryOptimisticRead();

        long min = minimum;
        long max = maximum;

        if (!lock.validate(stamp)) {
            stamp = lock.readLock();
            try {
                min = minimum;
                max = maximum;
            } finally {
                lock.unlockRead(stamp);
            }
        }

        return new RangeSnapshot(min, max);
    }
}
~~~

Nếu validate trả về false, reader đọc lại dưới read lock để lấy một cặp giá trị nhất quán. Phần optimistic chỉ nên đọc các trường đơn giản mà việc đọc tạm thời không gây lỗi hoặc tác dụng phụ; không duyệt một collection mutable trong khi writer có thể thay đổi collection đó rồi hy vọng validate sau sẽ làm thao tác duyệt trở nên an toàn.

StampedLock có các giới hạn cần nhớ:

- Không reentrant; không gọi lại phương thức cố lấy cùng lock từ bên trong vùng đang giữ lock.
- Không hỗ trợ nâng cấp read lock thành write lock theo cách thông thường.
- Stamp là token phải dùng đúng loại unlock tương ứng.
- Optimistic read có thể thất bại thường xuyên nếu writer cập nhật liên tục; reader sẽ phải đọc lại bằng read lock.
- Không dùng optimistic read chỉ vì nó có vẻ nhanh hơn; đo hiệu năng và giữ logic fallback chính xác.

Với nhiều ứng dụng, AtomicReference tới snapshot bất biến hoặc ReadWriteLock dễ đọc và dễ bảo trì hơn. StampedLock là lựa chọn chuyên biệt khi đã đo được điểm nghẽn và dữ liệu phù hợp với optimistic read.

## 10. Snapshot trong ứng dụng lưu trữ bằng tệp

Trong dịch vụ lưu trữ bền vững bằng tệp, snapshot trong bộ nhớ thường chứa metadata như danh sách đường dẫn, kích thước, checksum, version hoặc generation ID. Cần phân biệt snapshot metadata với snapshot của chính byte trên đĩa.

Ví dụ, một CatalogSnapshot chứa danh sách đường dẫn nhưng writer vẫn ghi đè các tệp đó tại chỗ. Reader giữ snapshot cũ vẫn có thể mở đường dẫn và nhận byte mới. Khi đó metadata thuộc version cũ nhưng nội dung tệp thuộc version mới; snapshot không còn nhất quán.

Một mô hình phù hợp là dùng thư mục generation bất biến:

~~~text
store/
├── generations/
│   ├── gen-0007/
│   │   ├── records.bin
│   │   └── index.json
│   └── gen-0008/
│       ├── records.bin
│       └── index.json
└── control/
    └── current.manifest
~~~

Writer tạo generation mới, ghi đủ các tệp, xác thực checksum và metadata, rồi công bố một tham chiếu mới. Reader lấy generation ID một lần và đọc mọi tệp từ đúng generation đó.

~~~java
import java.nio.file.Path;
import java.util.Map;

record FileGeneration(
    long version,
    Path directory,
    Map<String, FileEntry> entries
) {
    FileGeneration {
        entries = Map.copyOf(entries);
    }
}
~~~

Một holder trong JVM có thể công bố generation đã xác thực:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class GenerationHolder {
    private final AtomicReference<FileGeneration> current;

    GenerationHolder(FileGeneration initial) {
        current = new AtomicReference<>(java.util.Objects.requireNonNull(initial));
    }

    FileGeneration snapshot() {
        return current.get();
    }

    void publish(FileGeneration completeGeneration) {
        current.set(java.util.Objects.requireNonNull(completeGeneration));
    }
}
~~~

Ví dụ dùng set giả định publisher đã được tuần tự hóa hoặc chỉ có một writer. Nếu nhiều writer có thể công bố dựa trên trạng thái hiện tại, hãy dùng CAS hoặc khóa để tránh writer sau ghi đè quyết định của writer trước.

Reader giữ một tham chiếu generation và dùng thư mục đó cho toàn bộ lần đọc:

~~~java
FileGeneration generation = holder.snapshot();

Path records = generation.directory().resolve("records.bin");
Path index = generation.directory().resolve("index.json");

// Mở và đọc cả hai tệp từ cùng generation.
~~~

Điều kiện quan trọng: nội dung trong thư mục generation phải bất biến sau khi publish. Nếu writer sửa records.bin tại chỗ, tham chiếu generation không còn đủ để bảo đảm snapshot. Tạo generation mới cho mỗi lần cập nhật thay vì sửa các tệp đang được reader dùng.

### Quản lý vòng đời generation cũ

Sau khi writer công bố generation mới, reader cũ có thể vẫn giữ tham chiếu tới generation trước. Không xóa thư mục cũ chỉ vì current đã chuyển sang generation mới.

Các cách quản lý phổ biến:

- Giữ một số generation gần nhất hoặc giữ trong một khoảng retention dài hơn thời gian đọc tối đa.
- Dùng lease hoặc bộ đếm reader để biết generation nào còn được sử dụng.
- Chỉ cleanup generation không còn current và không có reader đang giữ lease.
- Khi tiến trình chết, lease phải có thời hạn hoặc cơ chế khôi phục để không giữ dữ liệu mãi mãi.

Một tham chiếu Java còn sống không tự ngăn tác vụ cleanup xóa file trên đĩa. Bộ nhớ và filesystem có vòng đời riêng; cần giao thức retention/lease để nối chúng.

### Khóa trong JVM không bảo vệ khỏi tiến trình khác

synchronized, ReentrantLock, ReadWriteLock, StampedLock và AtomicReference chỉ điều phối các thread trong cùng tiến trình. Nếu một ứng dụng Java khác hoặc một công cụ bên ngoài cũng ghi vào thư mục dữ liệu, các khóa trong JVM hiện tại không thể ngăn nó.

Khi có nhiều tiến trình cùng truy cập:

- Dùng FileLock hoặc một cơ chế liên tiến trình được thiết kế và kiểm thử trên filesystem đích.
- Giữ lock file ổn định, không xóa hoặc thay thế nó trong khi có tiến trình sử dụng.
- Hoặc dùng generation bất biến và giao thức công bố có phối hợp liên tiến trình.
- Không coi AtomicReference là cơ chế khóa tệp; nó chỉ quản lý tham chiếu trong bộ nhớ của một JVM.

## 11. Đọc live state đúng cách

Live state phù hợp khi câu hỏi của reader là “giá trị hiện tại là bao nhiêu?” và việc giá trị thay đổi giữa hai lần đọc được chấp nhận. Ví dụ: trạng thái worker, số lượng tác vụ đang chờ, thời điểm heartbeat gần nhất hoặc mức sử dụng bộ nhớ.

Với một giá trị độc lập, có thể dùng atomic variable:

~~~java
import java.util.concurrent.atomic.AtomicLong;

final class ProgressCounter {
    private final AtomicLong completed = new AtomicLong();

    void increment() {
        completed.incrementAndGet();
    }

    long currentValue() {
        return completed.get();
    }
}
~~~

AtomicLong phù hợp khi cần giá trị counter chính xác tại thời điểm get. LongAdder có thể tăng throughput khi nhiều thread cùng cập nhật counter, nhưng sum() trong lúc cập nhật đồng thời không phải một snapshot nguyên tử; không dùng nó cho invariant cần một giá trị chính xác tại một thời điểm.

Mỗi lần currentValue được gọi sẽ trả về giá trị đã công bố tại thời điểm đọc. Hai lần gọi liên tiếp có thể trả về hai giá trị khác nhau, đó chính là ngữ nghĩa live.

Nếu nhiều trường phải đúng cùng nhau, không nên tách thành nhiều AtomicLong rồi đọc từng biến khi writer có thể cập nhật giữa các lần đọc. Hãy dùng một snapshot chứa các trường liên quan, hoặc đọc dưới cùng một lock.

### Đọc một lần hay đọc lại?

- Với dashboard, đọc lại mỗi lần refresh thường là đúng.
- Với progress bar, một giá trị mới nhất có thể hữu ích hơn snapshot cũ.
- Với báo cáo, checksum, export hoặc quyết định nghiệp vụ cần invariant, lấy snapshot một lần.
- Với quy trình nhiều bước, ghi rõ version snapshot trong log để có thể truy vết kết quả đã được tạo từ trạng thái nào.

Không gọi một giá trị là “snapshot” chỉ vì nó được lưu trong biến cục bộ. Nếu biến đó trỏ tới object mutable và writer vẫn sửa object, reader vẫn đang nhìn dữ liệu thay đổi.

## 12. Kiểm thử ngữ nghĩa snapshot bằng đồng bộ xác định

Kiểm thử concurrency nên điều khiển thứ tự các bước bằng CountDownLatch, CyclicBarrier hoặc Future. Không dựa vào sleep để hy vọng writer chạy đúng lúc.

Bài kiểm thử sau tạo một reader lấy snapshot trước, tạm dừng reader bằng latch, công bố snapshot mới, rồi cho reader tiếp tục. Reader phải hoàn thành bằng dữ liệu cũ; reader mới phải thấy dữ liệu mới.

Test dùng hai record FileEntry và CatalogSnapshot đã định nghĩa ở phần AtomicReference phía trên.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;

class SnapshotConcurrencyTest {
    @Test
    void readerKeepsCapturedSnapshotAfterWriterPublishesNewOne()
            throws Exception {

        CatalogSnapshot oldSnapshot = new CatalogSnapshot(
            10,
            Map.of("a.txt", new FileEntry("a.txt", 100))
        );
        CatalogSnapshot newSnapshot = new CatalogSnapshot(
            11,
            Map.of("a.txt", new FileEntry("a.txt", 500))
        );

        AtomicReference<CatalogSnapshot> current =
            new AtomicReference<>(oldSnapshot);

        CountDownLatch readerCaptured = new CountDownLatch(1);
        CountDownLatch continueReader = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Long> reportTotal = executor.submit(() -> {
                CatalogSnapshot captured = current.get();
                readerCaptured.countDown();

                if (!continueReader.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Reader không được tiếp tục");
                }

                return captured.entries().values().stream()
                    .mapToLong(FileEntry::size)
                    .reduce(0L, Math::addExact);
            });

            assertTrue(readerCaptured.await(5, TimeUnit.SECONDS));

            current.set(newSnapshot);
            continueReader.countDown();

            assertEquals(100L, reportTotal.get(5, TimeUnit.SECONDS));
            assertEquals(500L, current.get().entries()
                .get("a.txt").size());
        } finally {
            continueReader.countDown();
            executor.shutdownNow();
        }
    }
}
~~~

Bài test này kiểm tra reader đã giữ một object snapshot bất biến. Nó không kiểm tra atomic move, FileLock liên tiến trình hoặc durability của tệp. Mỗi loại bảo đảm cần test phù hợp với lớp cơ chế tương ứng.

### Các kịch bản cần kiểm tra thêm

| Kịch bản | Kết quả mong đợi |
|---|---|
| Reader giữ snapshot N, writer công bố N+1 | Reader cũ tiếp tục thấy N |
| Reader mới lấy snapshot sau publish | Reader mới thấy N+1 |
| Hai writer cùng cập nhật bằng CAS | Không mất cập nhật; writer thua CAS phải tính lại |
| Collection đầu vào bị caller sửa sau khi tạo snapshot | Snapshot không đổi |
| Phần tử bên trong collection mutable | Test phải phát hiện hoặc thiết kế phải copy sâu |
| Reader lấy nhiều trường từ live state | Khóa hoặc snapshot giữ invariant |
| ConcurrentHashMap bị cập nhật khi duyệt | Không giả định traversal là snapshot toàn cục |
| Cleanup chạy khi reader đang dùng generation cũ | Generation chưa bị xóa |
| Một tiến trình khác ghi dữ liệu | Khóa trong JVM không đủ để phối hợp |

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi get() nhiều lần trong cùng một phép tính | Có thể trộn các version | Giữ một snapshot reference |
| Công bố object rồi tiếp tục sửa nó | Reader thấy nội dung thay đổi sau publish | Dùng object graph bất biến |
| Dùng unmodifiableMap như một bản sao | Thay đổi qua map gốc vẫn xuất hiện | Dùng Map.copyOf hoặc defensive copy |
| Copy collection nhưng phần tử mutable | Snapshot thay đổi gián tiếp | Dùng phần tử immutable hoặc copy sâu |
| Dùng volatile cho nhiều trường riêng lẻ | Không bảo đảm invariant giữa các trường | Công bố một object snapshot hoặc dùng lock |
| Dùng volatile cho read-modify-write của nhiều writer | Mất cập nhật | Dùng CAS hoặc khóa |
| Nghĩ ConcurrentHashMap iterator là snapshot | Kết quả duyệt có thể phản ánh nhiều thời điểm | Dùng immutable snapshot hoặc khóa |
| Giữ read lock khi thực hiện I/O lâu | Writer bị chặn lâu | Copy dữ liệu dưới lock rồi xử lý ngoài lock |
| Xóa generation cũ ngay sau publish | Reader cũ có thể mất tệp | Dùng retention hoặc lease |
| Dùng khóa trong JVM để bảo vệ nhiều process | Tiến trình khác không bị khóa đó điều phối | Dùng cơ chế liên tiến trình |
| Dùng optimistic read cho object graph mutable | Có thể gặp trạng thái tạm thời không an toàn | Dùng read lock hoặc snapshot bất biến |

## 14. Chọn cơ chế theo nhu cầu

Có thể dùng các câu hỏi sau để chọn cách triển khai:

1. Reader cần một giá trị mới nhất ở mỗi lần truy cập hay cần một phiên bản ổn định cho cả tác vụ?
2. Những trường nào phải luôn nhất quán với nhau?
3. Dữ liệu có thể biểu diễn bằng object bất biến không?
4. Tỷ lệ đọc/ghi là bao nhiêu và chi phí copy có chấp nhận được không?
5. Có nhiều writer cạnh tranh hay chỉ một writer?
6. Reader có thể xử lý lâu sau khi lấy snapshot không?
7. Dữ liệu chỉ nằm trong heap của một JVM hay còn được chia sẻ qua tệp với process khác?
8. Nếu snapshot tham chiếu đến tệp, tệp có bất biến trong toàn bộ thời gian reader sử dụng không?
9. Cleanup biết khi nào snapshot hoặc generation cũ không còn được dùng bằng cách nào?

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Một counter độc lập, cần giá trị mới nhất | AtomicLong hoặc LongAdder tùy yêu cầu chính xác |
| Nhiều trường cần công bố cùng nhau, đọc nhiều ghi ít | Immutable snapshot + AtomicReference |
| Mutable state nhỏ, thao tác đọc/ghi ngắn | synchronized hoặc ReentrantLock |
| Nhiều reader, writer ít và cần bảo vệ cấu trúc mutable | ReentrantReadWriteLock |
| Đọc vài primitive field rất thường xuyên, writer hiếm | Cân nhắc StampedLock optimistic read sau khi đo |
| Danh sách listener đọc nhiều, ghi ít | CopyOnWriteArrayList |
| Map cập nhật từng entry đồng thời, không cần snapshot toàn map | ConcurrentHashMap |
| Tệp dữ liệu được reader giữ lâu | Generation bất biến và current pointer |

Không có một cơ chế thắng trong mọi trường hợp. Hãy bắt đầu từ ngữ nghĩa mà reader cần, rồi chọn cơ chế có thể chứng minh được ngữ nghĩa đó.

## 15. Nguyên tắc cần nhớ

- Snapshot là một phiên bản nhất quán; live state có thể đổi giữa các lần đọc.
- Reader cần snapshot phải lấy tham chiếu một lần và dùng nó xuyên suốt tác vụ.
- Snapshot phải bất biến sâu; copy collection nông không bảo vệ phần tử mutable.
- Công bố giữa thread bằng AtomicReference, volatile, synchronized, lock hoặc cấu trúc concurrent.
- Volatile cung cấp visibility cho tham chiếu nhưng không làm read-modify-write thành nguyên tử.
- Dùng CAS khi nhiều writer cùng cập nhật một immutable root; phép tính có thể được chạy lại.
- Dùng ReadWriteLock khi cần bảo vệ mutable state và giữ invariant qua nhiều trường.
- ConcurrentHashMap an toàn cho thao tác đồng thời nhưng traversal không phải snapshot toàn cục.
- CopyOnWriteArrayList phù hợp khi đọc nhiều, ghi ít; iterator giữ mảng tại thời điểm tạo.
- StampedLock optimistic read cần validate và fallback; không dùng cho traversal mutable không an toàn.
- Snapshot metadata không giữ nội dung tệp ổn định nếu writer vẫn sửa tệp tại chỗ.
- Dùng generation bất biến và retention/lease cho dữ liệu file-backed.
- Khóa trong JVM không điều phối process khác.
- Kiểm thử bằng latch, barrier và future để xác định thứ tự, không dùng sleep.

## Bài tập tự kiểm tra

1. Snapshot và live state khác nhau ở bảo đảm nào?
2. Vì sao báo cáo có thể trộn danh sách phiên bản cũ với tổng dung lượng phiên bản mới?
3. Snapshot cần ranh giới nhất quán nào để nhiều trường thuộc cùng một phiên bản?
4. AtomicReference giúp công bố snapshot ra sao?
5. Vì sao reader nên gọi snapshot một lần thay vì gọi lại cho từng trường?
6. CAS thất bại có nghĩa gì và vì sao phép tính cập nhật có thể phải chạy lại?
7. Map.copyOf có tạo bản sao sâu cho phần tử mutable không?
8. Collections.unmodifiableMap khác Map.copyOf ở điểm nào?
9. volatile bảo đảm điều gì và không bảo đảm điều gì khi nhiều writer cùng cập nhật?
10. Khi nào nên dùng ReentrantReadWriteLock thay cho immutable snapshot?
11. Vì sao ConcurrentHashMap traversal không phải snapshot toàn cục?
12. CopyOnWriteArrayList phù hợp với workload nào?
13. StampedLock optimistic read phải làm gì khi validate thất bại?
14. Vì sao snapshot metadata trong heap chưa đủ nếu các tệp được sửa tại chỗ?
15. Vì sao khóa trong JVM không bảo vệ dữ liệu trước một process Java khác?

Khi thiết kế phần đọc dữ liệu, hãy xác định trước reader cần “giá trị mới nhất” hay “một phiên bản nhất quán”. Quyết định đó chi phối cách công bố trạng thái, cách phối hợp thread và cách giữ vòng đời dữ liệu trên đĩa.
