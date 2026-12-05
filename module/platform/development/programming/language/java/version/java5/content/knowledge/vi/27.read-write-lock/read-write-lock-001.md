# Mục đích tách khóa đọc và khóa ghi

## 1. Bối cảnh và mục tiêu

Khi nhiều luồng cùng truy cập một trạng thái dùng chung, khóa giúp bảo vệ dữ liệu khỏi các thao tác đọc/ghi không phối hợp. Một khóa độc quyền như `synchronized` hoặc `ReentrantLock` thường chỉ cho một luồng vào vùng tới hạn tại một thời điểm, kể cả khi các luồng chỉ đọc dữ liệu.

`ReadWriteLock` giải quyết một tình huống cụ thể: **nhiều luồng có thể đọc cùng lúc, nhưng thao tác ghi phải độc quyền**. Nó tách quyền khóa thành hai loại:

- **Read lock:** nhiều reader có thể cùng giữ khóa nếu không có writer đang giữ khóa.
- **Write lock:** chỉ một writer được giữ; trong thời gian đó không reader hoặc writer nào khác được vào vùng được bảo vệ.

`ReadWriteLock` được đưa vào Java 5 và vẫn phù hợp trong Java hiện đại khi trạng thái dùng chung có tỷ lệ đọc cao, cập nhật ít hơn và phần đọc đủ dài để lợi ích chạy song song bù lại chi phí quản lý hai loại khóa.

Sau bài học, bạn có thể:

- Giải thích vì sao tách khóa đọc và khóa ghi giúp tăng khả năng song song.
- Dùng `ReadWriteLock` và `ReentrantReadWriteLock` để bảo vệ trạng thái dùng chung.
- Xác định khi nào read-write lock có lợi và khi nào một khóa độc quyền đơn giản hơn.
- Hiểu reentrancy, downgrading và giới hạn nâng cấp từ read lock sang write lock.
- Chọn chính sách fairness và nhận biết nguy cơ starvation.
- Bảo đảm memory visibility và tránh để dữ liệu mutable thoát khỏi phạm vi khóa.

## 2. Một khóa độc quyền và hai loại khóa

Giả sử có một cache được nhiều request đọc, thỉnh thoảng một tác vụ cập nhật:

- Nếu mọi thao tác đều dùng một khóa độc quyền, hai request chỉ đọc cũng phải xếp hàng lần lượt.
- Nếu dùng read-write lock, các request đọc có thể cùng truy cập dữ liệu.
- Khi một request cần cập nhật, writer phải chờ reader hiện tại rời khỏi vùng đọc; trong lúc writer giữ khóa, reader mới cũng phải chờ.

Sơ đồ:

~~~text
ReadWriteLock

Reader A ----\
Reader B -----+---- cùng giữ READ lock ----+
Reader C ----/                             |
                                            | Writer chờ
                                            v
                                     WRITE lock độc quyền
                                            |
                                  Reader/Writer khác chờ
                                            |
                                            v
                                       unlock()
                                            |
                                  Readers có thể tiếp tục
~~~

| Loại khóa | Ai có thể giữ cùng lúc? | Mục đích |
| --- | --- | --- |
| Read lock | Nhiều reader; không có writer cùng giữ. | Đọc trạng thái mà không thay đổi nó. |
| Write lock | Một writer duy nhất; không có reader hoặc writer khác. | Thay đổi trạng thái và bảo vệ thao tác đọc-sửa-ghi. |

Read-write lock không tự biết một đoạn code là đọc hay ghi. Chính ứng dụng phải chọn đúng khóa cho từng thao tác và bảo đảm mọi đường truy cập tới trạng thái dùng chung tuân theo cùng giao thức.

## 3. API ReadWriteLock và ReentrantReadWriteLock

`ReadWriteLock` là interface cung cấp hai đối tượng `Lock`:

~~~java
public interface ReadWriteLock {
    Lock readLock();
    Lock writeLock();
}
~~~

Implementation chuẩn thường dùng là `ReentrantReadWriteLock`:

~~~java
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock lock = new ReentrantReadWriteLock();
~~~

Ứng dụng lấy đúng loại khóa trước khi vào vùng tới hạn:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

read.lock();
try {
    // Chỉ đọc trạng thái dùng chung.
} finally {
    read.unlock();
}

write.lock();
try {
    // Thay đổi trạng thái dùng chung.
} finally {
    write.unlock();
}
~~~

`ReentrantReadWriteLock` cung cấp khả năng reentrant: luồng đang giữ write lock có thể lấy lại write lock; luồng đang giữ read lock có thể lấy lại read lock. Mỗi lần acquire thành công phải có một lần release tương ứng.

Một writer đang giữ write lock cũng có thể lấy read lock. Quy tắc này cho phép **downgrade** từ quyền ghi sang quyền đọc mà không tạo khoảng thời gian không được bảo vệ.

## 4. Vì sao tách khóa có thể tăng thông lượng?

Với khóa độc quyền, mọi thao tác phải tuần tự hóa:

~~~text
Exclusive lock:
Reader A -> Reader B -> Reader C -> Writer
~~~

Với read-write lock, các thao tác đọc có thể chạy đồng thời:

~~~text
ReadWriteLock:
Reader A -----\
Reader B ------+---- chạy đồng thời
Reader C -----/
                         |
                         v
                 Writer chạy độc quyền
~~~

Lợi ích xuất hiện khi:

- Có nhiều luồng đọc cùng một dữ liệu.
- Tỷ lệ đọc cao hơn đáng kể so với ghi.
- Phần đọc đủ dài hoặc tốn tài nguyên để việc chạy song song có ý nghĩa.
- Các thao tác ghi không diễn ra liên tục đến mức reader thường xuyên phải chờ.
- Chi phí đồng bộ bổ sung nhỏ hơn lợi ích từ việc cho phép nhiều reader đồng thời.

Ví dụ phù hợp gồm cache cấu hình, bảng tra cứu, registry gần như chỉ đọc và dữ liệu tham chiếu được cập nhật theo đợt.

### Không phải lúc nào ReadWriteLock cũng nhanh hơn

Read-write lock có chi phí quản lý trạng thái reader/writer, điều phối luồng chờ và tranh chấp trên cấu trúc đồng bộ. Nếu vùng tới hạn rất ngắn, map nhỏ, số luồng ít hoặc tỷ lệ ghi cao, một `synchronized` hay `ReentrantLock` đơn giản có thể nhanh và dễ hiểu hơn.

Không có một tỷ lệ đọc/ghi cố định để quyết định thay cho đo đạc. Hãy benchmark workload gần thực tế, gồm kích thước dữ liệu, số reader/writer, thời gian giữ khóa và độ trễ khi tranh chấp.

## 5. Ví dụ: cache đọc nhiều, cập nhật ít

Ví dụ sau dùng cú pháp Java 5, bảo vệ một `HashMap` bằng `ReentrantReadWriteLock`. Nhiều luồng có thể gọi `get` cùng lúc; `put` phải lấy write lock:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ConfigCache {
    private final Map<String, String> values =
            new HashMap<String, String>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    public String get(String key) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            return values.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(String key, String value) {
        Lock writeLock = rwLock.writeLock();
        writeLock.lock();
        try {
            values.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public boolean containsKey(String key) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            return values.containsKey(key);
        } finally {
            readLock.unlock();
        }
    }
}
~~~

`HashMap` trong ví dụ không tự an toàn luồng. Nó được dùng an toàn vì tất cả thao tác đọc lấy read lock và mọi thao tác thay đổi lấy write lock của cùng một `ReadWriteLock`.

Không được có một phương thức khác truy cập `values` mà không lấy đúng khóa. Chỉ một đường truy cập không đồng bộ cũng có thể phá vỡ bảo đảm của thiết kế.

### Bảo vệ thao tác đọc-sửa-ghi

Nếu một thao tác cần đọc giá trị hiện tại rồi cập nhật dựa trên giá trị đó, phải bảo vệ toàn bộ chuỗi bằng write lock:

~~~java
public int increment(String key) {
    Lock writeLock = rwLock.writeLock();
    writeLock.lock();
    try {
        String current = values.get(key);
        int next = current == null
                ? 1
                : Integer.parseInt(current) + 1;
        values.put(key, String.valueOf(next));
        return next;
    } finally {
        writeLock.unlock();
    }
}
~~~

Không thực hiện `get()` dưới read lock rồi nhả khóa, sau đó `put()` dưới write lock và cho rằng toàn bộ phép tăng là nguyên tử. Một writer khác có thể cập nhật ở giữa hai giai đoạn. Khi thao tác có logic phụ thuộc vào giá trị hiện tại, dùng write lock cho toàn bộ đoạn đọc-sửa-ghi.

## 6. Reentrancy và quy tắc lấy khóa

`ReentrantReadWriteLock` cho phép một luồng lấy lại loại khóa mà nó đang giữ:

- Reader có thể lấy read lock nhiều lần.
- Writer có thể lấy write lock nhiều lần.
- Writer đang giữ write lock có thể lấy read lock.
- Reader không thể lấy write lock trong khi vẫn giữ read lock của cùng khóa theo cách nâng cấp thông thường.

Mỗi lần lấy khóa làm tăng số lần giữ khóa tương ứng. Phải gọi `unlock()` đủ số lần để trả hold count về 0.

### 6.1. Không nâng cấp trực tiếp từ read lock sang write lock

Giả sử luồng A và B đều đang giữ read lock. Nếu cả hai cùng cố lấy write lock trong khi vẫn giữ read lock, mỗi luồng đều chờ reader còn lại rời khóa. Nhưng chính chúng vẫn giữ read lock nên không luồng nào có thể tiến lên:

~~~text
Thread A: giữ READ ---- chờ WRITE
Thread B: giữ READ ---- chờ WRITE

WRITE chỉ cấp khi không còn READ.
Hai luồng đều không nhả READ -> deadlock.
~~~

`ReentrantReadWriteLock` không hỗ trợ nâng cấp read lock sang write lock theo cách này. Nếu cần cập nhật:

1. Nhả read lock.
2. Lấy write lock.
3. Đọc lại trạng thái vì dữ liệu có thể đã thay đổi trong khoảng trống.
4. Kiểm tra điều kiện và thực hiện cập nhật.

Ví dụ mẫu:

~~~java
String value;
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

readLock.lock();
try {
    value = values.get("mode");
} finally {
    readLock.unlock();
}

if (needsRefresh(value)) {
    writeLock.lock();
    try {
        // Phải kiểm tra lại sau khi lấy write lock.
        value = values.get("mode");
        if (needsRefresh(value)) {
            values.put("mode", loadNewMode());
        }
    } finally {
        writeLock.unlock();
    }
}
~~~

Mẫu này tránh deadlock nâng cấp nhưng có thể có nhiều luồng cùng tải dữ liệu trước khi một luồng lấy write lock. Kiểm tra lại trong write lock giúp tránh ghi đè một cập nhật mới hơn. Nếu việc tải dữ liệu chậm, không nên giữ write lock trong lúc gọi dịch vụ ngoài; hãy thiết kế một giao thức nạp dữ liệu riêng, có kiểm soát trùng công việc.

### 6.2. Downgrade từ write lock sang read lock

Writer có thể lấy read lock trước khi nhả write lock. Như vậy, trạng thái được bảo vệ liên tục trong quá trình chuyển từ quyền ghi sang quyền đọc:

~~~java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

writeLock.lock();
try {
    updateConfiguration();
    readLock.lock(); // Writer được phép lấy read lock.
} finally {
    writeLock.unlock();
}

try {
    useConfigurationForRead();
} finally {
    readLock.unlock();
}
~~~

Sau khi lấy read lock, writer nhả write lock. Các reader khác có thể vào, nhưng writer mới vẫn phải chờ cho đến khi read lock được nhả. Đây là downgrade hợp lệ; nó không phải nâng cấp từ read sang write.

## 7. Fairness và nguy cơ starvation

Có thể chọn chế độ fairness khi tạo `ReentrantReadWriteLock`:

~~~java
ReadWriteLock fairLock = new ReentrantReadWriteLock(true);
ReadWriteLock nonFairLock = new ReentrantReadWriteLock(false);
~~~

| Chế độ | Hành vi tổng quát | Đánh đổi |
| --- | --- | --- |
| Không công bằng (mặc định) | Thứ tự cấp khóa không được cam kết theo thứ tự đến; luồng mới có thể giành khóa trước luồng đang chờ. | Thường có thông lượng cao hơn, nhưng một reader hoặc writer có thể bị trì hoãn rất lâu khi tranh chấp liên tục. |
| Công bằng | Ưu tiên gần theo thứ tự luồng chờ; nhóm reader có thể cùng được cấp khi đứng trước writer trong hàng đợi. | Giảm nguy cơ starvation, nhưng có thể giảm thông lượng. |

Fairness không bảo đảm thứ tự thực thi tuyệt đối của toàn ứng dụng. Bộ lập lịch hệ điều hành vẫn quyết định khi nào một luồng đã được cấp khóa thực sự chạy.

Chọn fairness khi thời gian chờ có giới hạn và nguy cơ một nhóm luồng bị bỏ đói là yêu cầu quan trọng. Nếu ưu tiên thông lượng, mặc định không công bằng có thể phù hợp hơn. Hãy đo dưới tải thật thay vì suy luận chỉ từ số reader và writer.

## 8. Memory visibility và vùng dữ liệu được bảo vệ

Các thao tác lock/unlock thành công có hiệu ứng đồng bộ bộ nhớ tương đương cơ chế monitor. Với read-write lock, việc nhả write lock công bố các thay đổi trong vùng tới hạn cho những lần lấy read lock hoặc write lock thành công tiếp theo trên cùng khóa.

Trong ví dụ cache:

1. Writer lấy write lock và cập nhật `values`.
2. Writer gọi `unlock()`.
3. Reader lấy read lock thành công sau đó.
4. Reader nhìn thấy các thay đổi được công bố trước lần nhả write lock.

Bảo đảm này chỉ áp dụng khi các luồng phối hợp qua cùng đối tượng khóa. Nếu có đường đọc hoặc ghi không lấy khóa, đường đó không tự nhận được bảo đảm visibility từ read-write lock.

### Không trả dữ liệu mutable ra ngoài mà bỏ qua giao thức khóa

Nếu map lưu một object mutable, trả trực tiếp object cho caller có thể làm caller thay đổi nó mà không lấy write lock:

~~~java
public UserConfig getConfig(String key) {
    readLock.lock();
    try {
        return configs.get(key); // Trả tham chiếu mutable ra ngoài
    } finally {
        readLock.unlock();
    }
}
~~~

Khóa chỉ bảo vệ thời gian phương thức `getConfig` đang chạy. Sau khi trả về, caller có thể truy cập object mà không còn giữ read lock. Cách an toàn hơn là:

- Lưu object bất biến và thay thế toàn bộ object khi cập nhật.
- Trả bản sao độc lập được tạo trong read lock.
- Cung cấp các phương thức đọc/ghi chuyên biệt để caller không trực tiếp sửa object.
- Nếu cần thao tác trên object mutable, thiết kế một giao thức khóa có phạm vi rõ ràng và không để caller tự ý phá vỡ nó.

## 9. Condition và ReadWriteLock

`ReadWriteLock` chỉ cung cấp hai đối tượng `Lock`. Với `ReentrantReadWriteLock`:

- Write lock hỗ trợ `newCondition()`.
- Read lock không hỗ trợ condition; gọi `newCondition()` trên read lock ném `UnsupportedOperationException`.

Nếu cần chờ một điều kiện trạng thái, thường dùng write lock để bảo vệ điều kiện và `Condition.await()/signal()`. Luồng chờ phải nhả write lock khi await và kiểm tra lại điều kiện trong vòng `while` sau khi thức dậy.

Read-write lock chủ yếu phân tách quyền truy cập đọc/ghi. Không nên dùng nó thay cho queue hoặc cơ chế truyền tín hiệu khi bài toán thực chất là producer-consumer.

## 10. Khi nào nên dùng ReadWriteLock?

| Đặc điểm workload | Khuyến nghị |
| --- | --- |
| Nhiều reader, rất ít writer, vùng đọc đủ dài | Đáng cân nhắc. |
| Cache hoặc cấu hình dùng chung, cập nhật theo đợt | Thường phù hợp. |
| Nhiều writer hoặc ghi liên tục | Lợi ích có thể thấp; cân nhắc khóa độc quyền hoặc cấu trúc dữ liệu khác. |
| Vùng đọc cực ngắn và ít tranh chấp | Khóa độc quyền đơn giản có thể tốt hơn. |
| Cần thay đổi nhiều trường như một đơn vị | Dùng write lock cho toàn bộ thay đổi. |
| Cần nâng cấp read lock sang write lock trực tiếp | Thiết kế lại: nhả read, lấy write và kiểm tra lại. |
| Cần duyệt snapshot bất biến | Cân nhắc immutable snapshot hoặc cấu trúc copy-on-write. |

### So sánh với các lựa chọn phổ biến

| Cơ chế | Đọc đồng thời | Ghi đồng thời | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| `synchronized` | Không; các lần vào cùng monitor tuần tự hóa. | Không; độc quyền. | Đơn giản, dễ kiểm tra, phù hợp vùng tới hạn ngắn. |
| `ReentrantLock` | Không; chỉ một chủ sở hữu. | Không; chỉ một chủ sở hữu. | Có timeout, interruptible acquisition và Condition. |
| `ReentrantReadWriteLock` | Nhiều reader có thể cùng giữ read lock. | Writer độc quyền. | Hợp workload đọc nhiều; có chi phí điều phối và quy tắc nâng cấp. |
| `ConcurrentHashMap` | Truy cập theo khóa đồng thời, không khóa toàn map theo cách ứng dụng tự quản lý. | Cập nhật theo mapping đồng thời. | Phù hợp dữ liệu dạng map; không thay thế transaction nhiều khóa tùy ý. |

Không thay một cấu trúc dữ liệu đồng thời bằng read-write lock nếu cấu trúc đó đã cung cấp đúng thao tác nguyên tử theo khóa cần thiết. Hãy chọn cơ chế theo invariant nghiệp vụ và kiểu truy cập thực tế.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Read lock cho phép reader truy cập khi writer đang giữ khóa. | Writer loại trừ cả reader lẫn writer khác. |
| Dùng read lock cho thao tác đọc-sửa-ghi là đủ. | Cần write lock để bảo vệ toàn bộ thao tác cập nhật. |
| Có thể lấy write lock khi vẫn giữ read lock. | Nâng cấp trực tiếp không được hỗ trợ và có thể deadlock. |
| Writer không thể lấy read lock. | Writer có thể lấy read lock để downgrade trước khi nhả write lock. |
| Tách read/write lock luôn tăng tốc. | Workload ghi nhiều hoặc vùng đọc quá ngắn có thể chậm hơn khóa độc quyền. |
| Fair lock bảo đảm không bao giờ có starvation trong toàn hệ thống. | Nó cải thiện thứ tự cấp khóa nhưng không điều khiển scheduler hoặc toàn bộ tài nguyên khác. |
| Trả object mutable từ vùng đọc vẫn được bảo vệ. | Khóa đã được nhả khi phương thức trả về; caller có thể sửa object ngoài giao thức. |
| Chỉ một phần phương thức dùng khóa là đủ. | Mọi đường truy cập vào cùng trạng thái phải tuân theo cùng giao thức. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Hai reader có thể cùng giữ read lock của một `ReentrantReadWriteLock` không?

**Đáp án:** Có, nếu không có writer đang giữ write lock và chính sách khóa cho phép các reader đó được cấp.

**Câu 2.** Khi một luồng giữ write lock, reader mới có thể lấy read lock không?

**Đáp án:** Không. Write lock loại trừ mọi reader và writer khác.

**Câu 3.** Vì sao không thể nâng cấp trực tiếp từ read lock sang write lock?

**Đáp án:** Luồng vẫn giữ read lock trong khi chờ write lock; các reader khác cũng có thể chờ write. Không ai nhả read nên writer không thể được cấp, dẫn đến deadlock.

**Câu 4.** Downgrade hợp lệ được thực hiện theo thứ tự nào?

**Đáp án:** Writer lấy write lock, cập nhật, lấy read lock trong khi vẫn giữ write lock, sau đó nhả write lock và cuối cùng nhả read lock.

**Câu 5.** Vì sao một cache chỉ đọc nhanh không nhất thiết hưởng lợi từ read-write lock?

**Đáp án:** Chi phí điều phối read/write lock có thể lớn hơn lợi ích chạy song song nếu vùng đọc rất ngắn hoặc tranh chấp thấp. Cần đo workload thực tế.

**Câu 6.** Read lock có làm object mutable được trả ra ngoài trở nên thread-safe không?

**Đáp án:** Không. Khóa chỉ bảo vệ trong thời gian caller giữ nó; object cần bất biến, bản sao hoặc giao thức đồng bộ riêng.

**Câu 7.** Write lock được nhả có ý nghĩa gì với reader lấy read lock sau đó?

**Đáp án:** Nó công bố các cập nhật trong vùng tới hạn; lần lấy khóa thành công tiếp theo trên cùng read-write lock có thể nhìn thấy các thay đổi đó.

## Ghi nhớ

`ReadWriteLock` tách quyền truy cập thành read lock dùng chung cho nhiều reader và write lock độc quyền cho một writer. Nó có thể tăng thông lượng khi dữ liệu được đọc nhiều, ghi ít và vùng đọc đủ dài; workload ghi nhiều hoặc vùng tới hạn rất ngắn có thể phù hợp hơn với khóa độc quyền. `ReentrantReadWriteLock` hỗ trợ reentrancy và downgrade từ write sang read, nhưng không hỗ trợ nâng cấp trực tiếp từ read sang write. Mọi đường truy cập phải dùng cùng giao thức khóa; không để object mutable thoát khỏi phạm vi bảo vệ. Hãy chọn fairness theo yêu cầu độ trễ và đo hiệu năng trên workload thực tế.

### Tài liệu tham khảo

- [Java SE API — `ReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): hợp đồng tách read lock và write lock, memory synchronization effects.
- [Java SE API — `ReentrantReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): reentrancy, fairness, downgrading và giới hạn lock upgrading.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): acquire/release và bảo đảm bộ nhớ của khóa tường minh.
- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): chờ điều kiện gắn với lock.
