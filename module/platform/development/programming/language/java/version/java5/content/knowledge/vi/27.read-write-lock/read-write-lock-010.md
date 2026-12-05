# Bảo vệ dữ liệu dùng chung trong bộ nhớ đệm đọc nhiều

## 1. Bối cảnh và mục tiêu

Bộ nhớ đệm (cache) thường phục vụ nhiều thao tác đọc lặp lại nhưng chỉ được cập nhật khi dữ liệu nguồn thay đổi, cấu hình được làm mới hoặc một mục hết hiệu lực. Đây là workload có tỷ lệ đọc cao, ghi thấp. Nếu mọi thao tác đều dùng một khóa độc quyền, các request chỉ đọc cũng phải chờ nhau dù chúng không thay đổi dữ liệu.

`ReadWriteLock` cho phép nhiều reader cùng truy cập trạng thái cache, đồng thời vẫn bảo đảm writer có quyền độc quyền khi cập nhật. Với `ReentrantReadWriteLock`, ta có thể bảo vệ một `HashMap` không thread-safe bằng read lock cho đường đọc và write lock cho mọi đường thay đổi.

Một thiết kế đúng còn phải bảo đảm:

- Mọi đường đọc/ghi đều tuân theo cùng giao thức khóa.
- Không để thao tác đọc-sửa-ghi bị chia cắt bởi các writer khác.
- Không giữ khóa trong lúc gọi mạng hoặc I/O chậm.
- Không trả object mutable ra ngoài rồi để caller sửa ngoài phạm vi khóa.
- Có chính sách rõ ràng cho cache miss, refresh, remove và dữ liệu cũ.

Sau bài học, bạn có thể xây dựng cache đọc nhiều bằng cú pháp Java 5, giải thích tính nhất quán của dữ liệu và biết khi nào nên chọn cấu trúc đồng thời khác.

## 2. Mô hình đọc nhiều, ghi ít

Giả sử một dịch vụ có cache cấu hình:

- Hàng nghìn request đọc cấu hình trong thời gian ngắn.
- Một tác vụ nền cập nhật cấu hình mỗi vài phút.
- Khi cập nhật, các reader đang đọc phải thấy một trạng thái nhất quán.
- Writer không được thay đổi map trong lúc reader đang duyệt hoặc đọc nhiều trường liên quan.

Với một khóa độc quyền, các reader tuần tự hóa:

~~~text
Exclusive lock:
Reader A -> Reader B -> Reader C -> Writer
~~~

Với read-write lock, nhiều reader có thể chạy đồng thời:

~~~text
Reader A -----\
Reader B ------+---- cùng giữ READ lock
Reader C -----/
                       |
                       v
                Writer chờ reader rời khóa
                       |
                       v
                WRITE lock độc quyền
                       |
                 cập nhật cache
                       |
                     unlock
                       |
                reader tiếp tục
~~~

| Hoạt động | Khóa cần dùng | Lý do |
| --- | --- | --- |
| Đọc một entry | Read lock | Nhiều reader có thể đọc cùng lúc. |
| Kiểm tra một key hoặc duyệt snapshot nội bộ | Read lock | Ngăn writer thay đổi cấu trúc trong lúc đọc. |
| Thêm hoặc thay entry | Write lock | Chỉ một writer cập nhật tại một thời điểm. |
| Xóa entry hoặc clear cache | Write lock | Thay đổi cấu trúc map. |
| Cập nhật nhiều key như một đơn vị | Một write lock bao trọn thay đổi | Reader không quan sát trạng thái trung gian. |

`ReadWriteLock` không tự phân loại thao tác. Lập trình viên phải lấy đúng khóa và không được để bất kỳ đường truy cập nào bỏ qua giao thức này.

## 3. Thiết kế cache với HashMap và ReentrantReadWriteLock

`HashMap` phù hợp làm cấu trúc lưu trữ bên trong nếu mọi truy cập được bảo vệ bằng cùng một read-write lock. Nó không tự thread-safe; sự an toàn đến từ giao thức khóa bên ngoài.

Ví dụ dưới đây giữ API cache nhỏ và không trả tham chiếu tới map nội bộ:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ReadMostlyCache<K, V> {
    private Map<K, V> entries = new HashMap<K, V>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    public V get(K key) {
        readLock.lock();
        try {
            return entries.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(K key, V value) {
        if (key == null || value == null) {
            throw new IllegalArgumentException(
                    "key and value must not be null");
        }

        writeLock.lock();
        try {
            entries.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public V remove(K key) {
        writeLock.lock();
        try {
            return entries.remove(key);
        } finally {
            writeLock.unlock();
        }
    }

    public void clear() {
        writeLock.lock();
        try {
            entries.clear();
        } finally {
            writeLock.unlock();
        }
    }

    public int size() {
        readLock.lock();
        try {
            return entries.size();
        } finally {
            readLock.unlock();
        }
    }
}
~~~

`readLock` và `writeLock` là hai view khóa lấy từ cùng một `ReadWriteLock`. Mọi phương thức truy cập `entries` dùng một trong hai view đó:

- `get` và `size` chỉ đọc nên lấy read lock.
- `put`, `remove` và `clear` thay đổi map nên lấy write lock.

Các phương thức gọi `unlock()` trong `finally` để khóa luôn được nhả khi có exception hoặc return. Đối tượng khóa được tạo một lần và dùng chung suốt vòng đời cache; không tạo một `ReentrantReadWriteLock` mới cho từng lời gọi vì như vậy các luồng sẽ không đồng bộ với nhau.

Ví dụ chọn quy ước không lưu key/value `null`. Nhờ đó, kết quả `get(key) == null` biểu thị cache miss. Nếu cần lưu một trạng thái “không có dữ liệu”, hãy dùng một sentinel không null hoặc một kiểu kết quả biểu diễn rõ trạng thái đó.

## 4. Giữ invariant khi cập nhật nhiều trường

Một lợi ích quan trọng của write lock là bảo vệ một thay đổi nghiệp vụ gồm nhiều bước. Ví dụ cache lưu cấu hình theo cặp endpoint và timeout; hai giá trị phải thuộc cùng một phiên bản.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ServiceConfigCache {
    private final Map<String, String> entries =
            new HashMap<String, String>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    public void updateServiceConfig(
            String service,
            String endpoint,
            Integer timeoutMillis) {
        if (service == null || endpoint == null || timeoutMillis == null) {
            throw new IllegalArgumentException("configuration is incomplete");
        }

        Lock writeLock = rwLock.writeLock();
        writeLock.lock();
        try {
            entries.put(service + ".endpoint", endpoint);
            entries.put(service + ".timeout", timeoutMillis.toString());
        } finally {
            writeLock.unlock();
        }
    }

    public String describeServiceConfig(String service) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            String endpoint = entries.get(service + ".endpoint");
            String timeout = entries.get(service + ".timeout");
            return endpoint + " (timeout=" + timeout + ")";
        } finally {
            readLock.unlock();
        }
    }
}
~~~

Nếu reader cũng lấy read lock khi đọc cả hai trường, nó không thể chen vào giữa hai lệnh ghi và nhìn thấy một nửa cấu hình mới, một nửa cấu hình cũ. Write lock biến toàn bộ đoạn cập nhật thành một vùng tới hạn đối với các reader tuân theo cùng khóa.

Để đọc hai trường như một đơn vị, cũng phải giữ read lock xuyên suốt cả hai lần lấy:

~~~java
public String describeServiceConfig(String service) {
    readLock.lock();
    try {
        String endpoint = entries.get(service + ".endpoint");
        String timeout = entries.get(service + ".timeout");
        return endpoint + " (timeout=" + timeout + ")";
    } finally {
        readLock.unlock();
    }
}
~~~

Nếu gọi hai phương thức `get` riêng biệt và mỗi phương thức tự lấy rồi nhả read lock, writer có thể cập nhật giữa hai lời gọi. Khi cần một góc nhìn nhất quán qua nhiều trường, hãy cung cấp một phương thức đọc tổng hợp giữ khóa trong toàn bộ thao tác hoặc lưu cả cấu hình vào một object bất biến rồi thay thế object đó như một đơn vị.

## 5. Cache miss và nạp dữ liệu bên ngoài khóa

Khi cache miss, ứng dụng thường cần nạp dữ liệu từ database hoặc dịch vụ bên ngoài. Không nên giữ read lock hoặc write lock trong suốt thao tác I/O:

- I/O có thể mất hàng trăm mili giây hoặc lâu hơn.
- Writer phải chờ nếu read lock vẫn được giữ.
- Reader khác cũng có thể bị chặn nếu write lock được giữ.
- Một callback bên ngoài có thể gọi ngược vào cache, làm tăng nguy cơ deadlock hoặc thời gian giữ khóa khó dự đoán.

Một cách tiếp cận là đọc cache, nạp dữ liệu ngoài khóa, sau đó lấy write lock và kiểm tra lại trước khi cài giá trị. Đây là double-check ở cấp ứng dụng:

~~~java
public interface ValueLoader<K, V> {
    V load(K key) throws Exception;
}
~~~

~~~java
public V getOrLoad(K key, ValueLoader<K, V> loader) throws Exception {
    if (key == null || loader == null) {
        throw new IllegalArgumentException("key and loader must not be null");
    }

    V value = get(key);
    if (value != null) {
        return value;
    }

    // Không giữ read/write lock trong lúc gọi database hoặc network.
    V loaded = loader.load(key);
    if (loaded == null) {
        throw new IllegalStateException("loader returned null");
    }

    writeLock.lock();
    try {
        // Một luồng khác có thể đã nạp và cài cùng key.
        value = entries.get(key);
        if (value == null) {
            entries.put(key, loaded);
            return loaded;
        }
        return value;
    } finally {
        writeLock.unlock();
    }
}
~~~

Trình tự:

1. Lấy read lock qua `get` để kiểm tra cache.
2. Nếu miss, nhả khóa rồi gọi loader.
3. Sau khi có dữ liệu, lấy write lock.
4. Đọc lại key vì luồng khác có thể đã cài giá trị trong lúc loader chạy.
5. Chỉ cài dữ liệu vừa nạp nếu key vẫn chưa có; nếu đã có, dùng giá trị hiện tại.

### Giới hạn của cách double-check này

Hai request cùng cache miss có thể cùng gọi loader trước khi một request cài kết quả. Cách này ngăn ghi đè giá trị đã được cài trước đó, nhưng **không bảo đảm chỉ có một lần nạp cho mỗi key**.

Do đó:

- Loader nên an toàn khi được gọi nhiều lần, không tạo side effect không thể lặp.
- Nếu chi phí nạp trùng quá cao, cần cơ chế single-flight theo key, chẳng hạn registry các tác vụ đang nạp bằng `FutureTask` hoặc một cấu trúc điều phối riêng.
- Nếu dữ liệu nguồn có thể thay đổi trong lúc nạp, cần quy tắc phiên bản hoặc kiểm tra freshness trước khi cài.
- Nếu `remove` hoặc `clear` phải ngăn một request đang nạp cài lại dữ liệu cũ, hãy gắn generation/version cho cache và kiểm tra generation trước khi publish kết quả.
- Nếu loader thất bại, exception được truyền cho caller và cache không bị thay đổi bởi lần nạp đó.

Không chuyển lời gọi loader vào bên trong write lock chỉ để loại bỏ nạp trùng nếu loader có I/O chậm. Cách đó giữ độc quyền toàn cache trong lúc chờ dịch vụ ngoài và có thể làm mọi request khác đứng lại.

## 6. Quy tắc với value: immutable hoặc tự thread-safe

Read-write lock bảo vệ cấu trúc map và thời gian truy cập nằm trong vùng khóa. Nó không tự làm object được lưu bên trong trở nên thread-safe.

Ví dụ rủi ro:

~~~java
Map<String, UserProfile> entries;

public UserProfile getProfile(String id) {
    readLock.lock();
    try {
        return entries.get(id); // Trả tham chiếu mutable ra ngoài
    } finally {
        readLock.unlock();
    }
}
~~~

Sau khi phương thức trả về, caller giữ tham chiếu tới `UserProfile` và có thể thay đổi các field mà không lấy write lock của cache. Một reader khác có thể đồng thời đọc các field đó.

Các lựa chọn an toàn:

- Lưu object bất biến: field final, không cung cấp setter và không để lộ collection mutable bên trong.
- Khi cập nhật, tạo object mới rồi thay mapping dưới write lock.
- Trả bản sao độc lập được tạo trong read lock nếu object có thể sao chép an toàn.
- Nếu value phải mutable, thiết kế một giao thức đồng bộ riêng cho chính value và tài liệu hóa rõ quyền sở hữu.

Với cache đọc nhiều, immutable value thường đơn giản nhất: writer tạo phiên bản mới ngoài lock nếu có thể, sau đó thay mapping nhanh dưới write lock; reader chỉ lấy tham chiếu và sử dụng mà không lo object bị sửa tại chỗ.

## 7. Refresh và thay thế cache theo lô

Khi cần làm mới nhiều entry có quan hệ với nhau, có thể chuẩn bị dữ liệu mới ngoài khóa, rồi thay thế trạng thái trong một vùng write lock ngắn.

Ví dụ về ý tưởng:

~~~java
public void refreshAll() throws Exception {
    // Nạp và xác thực dữ liệu ngoài lock.
    Map<K, V> fresh = loadFreshSnapshot();
    Map<K, V> replacement = new HashMap<K, V>(fresh);

    writeLock.lock();
    try {
        entries = replacement;
    } finally {
        writeLock.unlock();
    }
}
~~~

`loadFreshSnapshot()` là phương thức của lớp cache, trả về một map độc lập và ổn định. Việc nạp và sao chép dữ liệu được thực hiện trước khi lấy write lock. Trong vùng khóa, writer chỉ thay tham chiếu map; reader không thể quan sát một trạng thái thay thế dở dang. Reader tiếp theo lấy read lock sẽ thấy map mới hoàn chỉnh.

Sau khi thay tham chiếu, không sửa map cũ hoặc map mới ở bên ngoài giao thức khóa. Nếu dữ liệu đầu vào có thể thay đổi đồng thời trong lúc sao chép, loader phải cung cấp snapshot ổn định hoặc tự đồng bộ việc sao chép.

Không trả map nội bộ ra ngoài. Nếu cần export, tạo bản sao trong read lock:

~~~java
public Map<K, V> snapshot() {
    readLock.lock();
    try {
        return new HashMap<K, V>(entries);
    } finally {
        readLock.unlock();
    }
}
~~~

Bản sao trên chỉ là shallow copy. Nếu value mutable, caller vẫn chia sẻ tham chiếu tới các value cũ; hãy dùng value bất biến hoặc sao chép sâu theo hợp đồng dữ liệu.

## 8. Memory visibility và publication của cache entry

Các thao tác khóa thành công cung cấp bảo đảm đồng bộ bộ nhớ. Khi writer cập nhật entry dưới write lock rồi gọi `unlock`, các lần acquire read lock hoặc write lock thành công tiếp theo trên cùng read-write lock có thể nhìn thấy các thay đổi đã công bố.

Với cache:

1. Writer tạo và khởi tạo value.
2. Writer lấy write lock, đưa value vào map.
3. Writer nhả write lock.
4. Reader lấy read lock thành công và đọc mapping.

Reader thấy các phép ghi khởi tạo diễn ra trước khi writer công bố entry qua khóa. Bảo đảm này phụ thuộc vào việc tất cả luồng dùng cùng đối tượng khóa.

Nếu một đường code đọc `entries` mà không lấy read lock, hoặc ghi mà không lấy write lock, đường đó không tự được bảo vệ bởi memory visibility của giao thức này. Một thao tác bỏ qua khóa cũng có thể làm mất tính an toàn cấu trúc của `HashMap`.

## 9. Fairness, starvation và thời gian giữ khóa

`ReentrantReadWriteLock` mặc định dùng chế độ không công bằng. Có thể yêu cầu fairness:

~~~java
private final ReadWriteLock rwLock =
        new ReentrantReadWriteLock(true);
~~~

| Chế độ | Đặc điểm |
| --- | --- |
| Không công bằng | Thường có thông lượng cao hơn; luồng mới có thể được cấp khóa trước một số luồng đang chờ. |
| Công bằng | Ưu tiên gần theo thứ tự chờ, giảm nguy cơ một writer hoặc reader bị trì hoãn kéo dài; có thể giảm thông lượng. |

Với cache đọc nhiều, một luồng writer có thể chờ lâu nếu reader liên tục đến và khóa không công bằng. Fairness giúp giảm nguy cơ starvation nhưng không bảo đảm thứ tự thực thi tuyệt đối vì scheduler của hệ điều hành vẫn có vai trò.

Ngoài fairness, cần giữ vùng khóa ngắn:

- Không gọi database, HTTP hoặc file I/O khi đang giữ lock.
- Không chạy callback do caller cung cấp bên trong lock.
- Không thực hiện serialize payload lớn trong write lock.
- Chỉ sao chép hoặc thay mapping trong lock; chuẩn bị dữ liệu mới ở bên ngoài nếu có thể.
- Dùng một thứ tự lấy khóa nhất quán nếu cache cần phối hợp nhiều lock.

## 10. ReadWriteLock hay ConcurrentHashMap?

Không phải mọi cache đồng thời đều cần read-write lock. Nếu cache chỉ cần thao tác độc lập theo từng key, `ConcurrentHashMap` thường đơn giản hơn:

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Đọc/ghi mapping độc lập theo key, không cần snapshot nhiều key | `ConcurrentHashMap`. |
| Nhiều reader và cần bảo vệ invariant qua nhiều key hoặc nhiều field | `ReadWriteLock` quanh cấu trúc map. |
| Đọc nhiều, cập nhật cả cấu hình như một phiên bản | Read-write lock hoặc immutable snapshot được thay thế như một đơn vị. |
| Cache rất nhỏ, ít tranh chấp, vùng tới hạn ngắn | `synchronized` hoặc `ReentrantLock` có thể đơn giản hơn. |
| Cần cache miss chỉ nạp một lần cho mỗi key | Thêm single-flight/loading coordination; read-write lock đơn thuần chưa đủ. |

`ConcurrentHashMap` cung cấp các thao tác nguyên tử theo mapping như `putIfAbsent` và các phương thức `compute` trong Java 8+. Nhưng các thao tác riêng lẻ không tạo transaction cho nhiều key. Nếu invariant yêu cầu nhiều mapping thay đổi cùng nhau, một write lock chung hoặc snapshot bất biến có thể dễ lý giải hơn.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Chỉ cần khóa phương thức ghi là đủ. | Reader cũng phải lấy read lock để phối hợp với writer. |
| Mọi thao tác đọc-sửa-ghi có thể dùng read lock. | Cần write lock cho toàn bộ chuỗi cập nhật. |
| Cache miss nên giữ write lock trong lúc tải database. | I/O chậm làm chặn reader và writer khác; nạp ngoài khóa rồi kiểm tra lại. |
| Double-check bảo đảm loader chỉ chạy một lần. | Nhiều request miss có thể cùng nạp; cần single-flight riêng nếu yêu cầu một lần. |
| Read lock làm value mutable thread-safe. | Khóa bảo vệ map trong thời gian giữ khóa; object trả ra ngoài cần bất biến hoặc đồng bộ riêng. |
| Hai lần get riêng biệt luôn đọc cùng một phiên bản cache. | Writer có thể cập nhật giữa hai lần; giữ read lock cho thao tác tổng hợp hoặc dùng snapshot. |
| Fairness luôn nhanh hơn. | Fairness giảm nguy cơ starvation nhưng có thể làm giảm throughput. |
| ReadWriteLock luôn tốt hơn ConcurrentHashMap. | Chọn theo invariant nhiều key, tỷ lệ đọc/ghi và workload đo được. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Vì sao thao tác `get` trong cache dùng `HashMap` có thể lấy read lock?

**Đáp án:** Nhiều reader có thể cùng đọc; read lock ngăn writer thay đổi cấu trúc map trong lúc đọc.

**Câu 2.** Vì sao `put`, `remove` và `clear` phải lấy write lock?

**Đáp án:** Chúng thay đổi cấu trúc hoặc mapping; write lock loại trừ reader và writer khác trong vùng cập nhật.

**Câu 3.** Khi cập nhật hai key có quan hệ với nhau, vì sao cần giữ một write lock xuyên suốt cả hai cập nhật?

**Đáp án:** Reader lấy read lock sẽ không thể quan sát trạng thái trung gian giữa hai thao tác ghi.

**Câu 4.** Vì sao không nên gọi loader database trong khi giữ write lock?

**Đáp án:** I/O chậm kéo dài thời gian độc quyền và chặn toàn bộ reader/writer khác. Nạp ngoài khóa rồi lấy write lock và kiểm tra lại.

**Câu 5.** Double-check sau khi nạp ngoài khóa giải quyết điều gì và không giải quyết điều gì?

**Đáp án:** Nó ngăn ghi đè một giá trị mà luồng khác đã cài trước; nó không ngăn nhiều luồng cùng gọi loader.

**Câu 6.** Read lock có bảo vệ field mutable của object đã trả về cho caller không?

**Đáp án:** Không. Sau khi phương thức trả về, caller có thể sửa object ngoài khóa. Dùng value bất biến, bản sao hoặc giao thức đồng bộ riêng.

**Câu 7.** Khi nào nên chọn `ConcurrentHashMap` thay cho read-write lock?

**Đáp án:** Khi thao tác chủ yếu độc lập theo từng key và không cần bảo vệ invariant trên nhiều mapping như một đơn vị.

## Ghi nhớ

Với cache đọc nhiều, `ReadWriteLock` cho phép nhiều reader cùng truy cập `HashMap` trong khi writer độc quyền cập nhật. Mọi đường đọc phải lấy read lock; mọi thay đổi phải lấy write lock của cùng một đối tượng. Dùng write lock xuyên suốt thao tác nhiều key để giữ invariant, và không giữ lock khi gọi I/O hoặc callback chậm. Khi cache miss, có thể nạp ngoài khóa rồi lấy write lock và kiểm tra lại; cách này tránh ghi đè nhưng không ngăn loader chạy trùng. Ưu tiên value bất biến hoặc tự thread-safe, không để map nội bộ thoát ra ngoài, và cân nhắc `ConcurrentHashMap` nếu chỉ cần thao tác độc lập theo key.

### Tài liệu tham khảo

- [Java SE API — `ReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): hợp đồng tách khóa đọc và khóa ghi.
- [Java SE API — `ReentrantReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): reentrancy, fairness và memory synchronization.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): quy tắc acquire/release và memory synchronization effects.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): map đồng thời và thao tác nguyên tử theo key.
