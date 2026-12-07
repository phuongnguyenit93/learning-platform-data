# Memoization: thiết kế khóa, giới hạn bộ nhớ và loại bỏ kết quả cũ

Trong một ứng dụng theo phong cách lập trình hàm, cùng phép tính có thể được gọi nhiều lần với cùng dữ liệu: tính lại số cách đi qua một cây trạng thái, phân tích một chuỗi cấu hình, chuẩn hóa tài liệu hoặc áp dụng chính sách định giá trên một snapshot cố định. Nếu kết quả không đổi, tính lại có thể lãng phí. **Memoization** lưu kết quả theo khóa đầu vào và trả kết quả đã có khi gặp lại khóa tương ứng.

Tuy nhiên, thêm một `Map` không tự tạo một cache đúng. Điều khó là trả lời: “Hai lời gọi thế nào được xem là tương đương?”, “Nếu luật tính thay đổi, khóa có còn đúng?”, “Một triệu khóa có thể giữ lại bao nhiêu bộ nhớ?”, “Khi entry cũ bị loại, ai tính lại?”, và “Hai thread cùng miss thì điều gì xảy ra?”.

Bài thuộc chương **Hiệu năng và tài nguyên** trong module **FUNCTIONAL_PROGRAMMING**. Nó kết nối **hàm thuần, tính trong suốt tham chiếu, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận về tác dụng phụ** với những quyết định tài nguyên thực tế. Các ví dụ dùng Java 17 và thư viện chuẩn JDK, có phân biệt mã minh họa với cơ chế cần gia cố trong production.

**Mục tiêu:** Hiểu điều kiện đúng của memoization; thiết kế khóa đầy đủ, ổn định; phân biệt memoization và caching dữ liệu bên ngoài; giới hạn RAM bằng chính sách LRU/weight; quản lý TTL và invalidation; xử lý cache miss đồng thời, negative caching và lỗi; kiểm thử tính đúng và đo lợi ích thực tế.

> **Nguyên tắc:** Memoization đổi **thời gian tính toán lấy bộ nhớ**. Nó đáng dùng khi kết quả có thể dùng lại theo hợp đồng và tỷ lệ lặp đủ lớn. Khóa đúng, giới hạn tài nguyên và loại bỏ kết quả cũ là một phần của thiết kế, không phải bước tùy chọn sau khi tối ưu.

## 1. Memoization hoạt động thế nào?

Với hàm `f: X -> Y` và hàm tạo khóa `k: X -> K`, một lời gọi cần:

~~~text
                 memo(f)(x)
                     |
                     v
              tra cache[k(x)]
               /          \
             hit           miss
              |             |
              v             v
        trả value cũ      tính f(x)
                            |
                       lưu k(x)->y
                            |
                            v
                          trả y
~~~

Một cách diễn đạt toán học:

\[
\operatorname{memo}(f)(x)=
\begin{cases}
\operatorname{cache}[k(x)], &\text{khi có entry dùng lại được};\\
f(x), &\text{khi chưa có entry dùng lại được}.
\end{cases}
\]

Memoization đặc biệt hợp khi:

- Hàm **thuần và tốn CPU**.
- Có nhiều lời gọi trùng đầu vào.
- Kết quả có giá trị sử dụng lại lâu hơn chi phí giữ trong bộ nhớ.
- Bộ nhớ/khóa có thể kiểm soát được.

Ngược lại, hàm cực rẻ hoặc phần lớn đầu vào xuất hiện đúng một lần thường không được lợi: tra cache, tạo khóa và duy trì thứ tự eviction có thể **tốn hơn tính trực tiếp**.

## 2. Điều kiện tự nhiên: hàm thuần và tính trong suốt tham chiếu

Hàm thuần trả cùng kết quả cho cùng dữ liệu đầu vào và không gây hiệu ứng quan sát được.

~~~java
static long square(long n) {
    return Math.multiplyExact(n, n);
}
~~~

Nếu `square(12)` đã trả `144`, dùng kết quả ấy cho lời gọi `square(12)` tiếp theo là tương đương về giá trị.

Ngược lại:

~~~java
static long currentTimestamp() {
    return System.currentTimeMillis();
}
~~~

Không có input tường minh nhưng kết quả phụ thuộc đồng hồ. Cache lời gọi đầu tiên rồi trả mãi timestamp đó **thay đổi ý nghĩa** của hàm. Tương tự, không thể memoize việc **gửi email, ghi thanh toán hay cập nhật database** như thể đó chỉ là phép tính: bỏ một lần gọi hoặc thực hiện lại do miss đều có thể gây tác dụng phụ không được phép.

Không phải mọi cache đều bắt buộc chứa hàm thuần. Cache kết quả database/HTTP vẫn có thể hữu ích, nhưng cần chính sách **freshness, consistency, version, invalidation và lỗi**. Đó là caching dữ liệu ngoài, không còn sự tương đương đơn giản của một hàm thuần.

## 3. Phân biệt memoization, caching, tabulation và lazy evaluation

| Khái niệm | Ý tưởng | Giới hạn |
| --- | --- | --- |
| Memoization | Nhớ kết quả hàm theo đầu vào | Cần khóa đúng, chỗ lưu và chính sách loại |
| Cache | Giữ dữ liệu/kết quả để dùng lại | Có thể chứa dữ liệu I/O đổi theo thời gian |
| Tabulation | Lấp bảng bài toán con theo thứ tự hoạch định | Thường bottom-up, tính theo miền xác định |
| Lazy evaluation | Hoãn tính tới khi cần | Không nhất thiết nhớ kết quả |
| Memoized lazy value | Tính khi cần và nhớ sau lần đầu | Cần quản lý đồng bộ, lỗi và vòng đời |
| Precomputation | Tính trước các kết quả dự đoán sẽ cần | Tốn công và dung lượng trước khi truy vấn |

`Supplier<T>` trong Java **không tự memoize**:

~~~java
import java.util.function.Supplier;

Supplier<Integer> value = () -> 10 * 20;
System.out.println(value.get()); // Tính biểu thức.
System.out.println(value.get()); // Tính lại biểu thức.
~~~

Một supplier được memoized phải có trạng thái “đã tính hay chưa” và giá trị được lưu; nếu dùng nhiều thread còn phải giải quyết đồng bộ và lỗi khởi tạo. Trì hoãn thực thi khác với ghi nhớ kết quả.

## 4. Ví dụ điển hình: đệ quy Fibonacci

Một phép đệ quy ngây thơ lặp rất nhiều bài toán con:

~~~java
static long fibNaive(int n) {
    if (n < 0 || n > 92) {
        throw new IllegalArgumentException("Ngoài miền long");
    }
    if (n < 2) {
        return n;
    }
    return fibNaive(n - 1) + fibNaive(n - 2);
}
~~~

`F(92)` còn nằm trong phạm vi `long`; `F(93)` vượt `Long.MAX_VALUE`. Nhưng ở những giá trị `n` thấp hơn nhiều, hàm trên đã phải tính lại `fib(k)` rất nhiều lần.

~~~text
fib(5)
  +-- fib(4)
  |     +-- fib(3)
  |     +-- fib(2)
  '-- fib(3)
        +-- fib(2)
        '-- fib(1)

fib(3), fib(2) bị tính lặp.
~~~

Memoization top-down trong Java 17:

~~~java
import java.util.HashMap;
import java.util.Map;

final class FibonacciMemo {
    private final Map<Integer, Long> memo = new HashMap<>();

    long fib(int n) {
        if (n < 0 || n > 92) {
            throw new IllegalArgumentException("Ngoài miền long");
        }
        if (n < 2) {
            return n;
        }

        Long old = memo.get(n);
        if (old != null) {
            return old;
        }

        long result = Math.addExact(fib(n - 1), fib(n - 2));
        memo.put(n, result);
        return result;
    }
}
~~~

~~~java
FibonacciMemo memo = new FibonacciMemo();

System.out.println(memo.fib(10)); // 55
System.out.println(memo.fib(45)); // 1134903170
System.out.println(memo.fib(45)); // Hit.
~~~

Ở đây mỗi bài toán con `fib(k)` với `k >= 2` được tính một lần trong miền đã truy cập. Một lần tính tới `n` có số trạng thái tỷ lệ `O(n)` thay vì cây đệ quy bùng nổ, đổi lại cache giữ khoảng `O(n)` entry. Ví dụ dùng `HashMap` nên **không an toàn khi cùng instance được gọi đồng thời từ nhiều thread**.

Không cần nhất thiết giữ cache này suốt đời ứng dụng: nếu chỉ tính một chuỗi Fibonacci trong một lời gọi, cache cục bộ là đủ. Cũng có thể dùng quy hoạch động bottom-up chỉ giữ hai giá trị trước đó nếu không cần truy vấn lại các bài toán con.

### Không đệ quy lồng trong `HashMap.computeIfAbsent` một cách tùy tiện

Viết `memo.computeIfAbsent(n, k -> fib(k-1)+fib(k-2))` trên cùng `HashMap` có thể thay đổi Map từ bên trong mapping function thông qua lời gọi đệ quy. Với các JDK thông dụng, điều đó có thể ném `ConcurrentModificationException` hoặc vi phạm hợp đồng phương thức. Cách `get` rồi `put` rõ ràng ở trên phù hợp hơn cho ví dụ top-down tuần tự.

## 5. Khóa phải biểu diễn đầy đủ ý nghĩa của đầu vào

Nếu `k(a)=k(b)`, để cache dùng chung một value an toàn, cần:

\[
k(a)=k(b)\implies f(a)=f(b).
\]

Đây là **điều kiện tính đúng cốt lõi của cache key**. Chiều ngược lại không bắt buộc: hai đầu vào có cùng kết quả vẫn có thể dùng hai khóa riêng, chỉ khiến hit rate thấp hơn.

Ví dụ tính tổng giá:

~~~java
record QuoteInput(
        String sku,
        int quantity,
        long unitPriceCents
) {}

static long total(QuoteInput input) {
    return Math.multiplyExact(
            input.unitPriceCents(), (long) input.quantity()
    );
}
~~~

Hai đầu vào:

~~~text
("SKU-1", quantity=1, unitPrice=10000) -> 10000
("SKU-1", quantity=5, unitPrice=10000) -> 50000
~~~

Nếu chỉ dùng `sku` làm khóa, cache có thể trả nhầm tổng tiền của đơn trước. Đây là **va chạm ngữ nghĩa vì thiếu trường**, không phải va chạm `hashCode`.

Trong Java `HashMap`, hai khóa có cùng hash nhưng **khác `equals()`** vẫn có thể tồn tại riêng. Lỗi nghiêm trọng xảy ra khi `equals`/key đã xem hai yêu cầu khác kết quả là “cùng một khóa”, hoặc khi một key bị sửa sau khi chèn.

## 6. Thiết kế khóa tổng hợp và ngữ cảnh thay đổi

Trong hệ thống định giá, output có thể phụ thuộc:

- SKU, số lượng, đơn giá.
- Loại tiền và quy tắc làm tròn.
- Chính sách thuế/giảm giá và phiên bản.
- Ngày hiệu lực hoặc múi giờ.
- Tenant/nhóm khách hàng nếu giá có phân quyền.
- Các cờ tính năng làm thay đổi công thức.

Ví dụ khóa theo giá trị:

~~~java
import java.time.LocalDate;
import java.util.Objects;

record QuoteKey(
        String sku,
        int quantity,
        long unitPriceCents,
        int discountBasisPoints,
        String currency,
        long policyVersion,
        LocalDate effectiveDate
) {
    QuoteKey {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(effectiveDate);
        if (sku.isBlank() || currency.isBlank()
                || quantity < 1 || unitPriceCents < 0
                || discountBasisPoints < 0
                || discountBasisPoints > 10_000
                || policyVersion < 0) {
            throw new IllegalArgumentException(
                    "QuoteKey sai hợp đồng"
            );
        }
    }
}
~~~

`record` tự tạo `equals` và `hashCode` dựa trên các thành phần. Với những thành phần bất biến ở đây, khóa ổn định sau khi tạo.

~~~java
static long amountAfterDiscount(QuoteKey key) {
    long subtotal = Math.multiplyExact(
            key.unitPriceCents(), (long) key.quantity()
    );

    long discounted = Math.multiplyExact(
            subtotal, (long) key.discountBasisPoints()
    ) / 10_000L;

    return Math.subtractExact(subtotal, discounted);
}
~~~

Công thức minh họa **không thay thế chính sách tiền thật**: nghiệp vụ cần chỉ rõ cách làm tròn, thuế, overflow và các điều kiện áp dụng. Hơn nữa, phép tính này rất rẻ; memoization có thể còn **chậm hơn** nếu không có bằng chứng về lợi ích.

### Khóa thừa cũng gây hại

Nếu một hàm chỉ phụ thuộc `quantity` và `unitPriceCents` nhưng key còn chứa `randomRequestId`, hai lời gọi cho kết quả giống nhau vẫn phân tách thành hai entry. Điều đó làm giảm hit rate và tăng memory. Thiết kế key cần **đủ nhưng không thêm các chiều không có tác động** nếu không phục vụ chính sách cô lập riêng.

## 7. Phụ thuộc ẩn và thiết kế snapshot

Một hàm “không tham số” đọc giá mới nhất từ database không thuần dù tên gợi ý là tính toán:

~~~java
// Phác họa có I/O:
// long price(String sku) {
//     return remoteCatalog.latestPrice(sku);
// }
~~~

Nếu cache theo SKU, cần chính sách dữ liệu cũ vì giá bên ngoài có thể đổi.

Để biến **lõi tính toán** thành thuần, hãy đọc snapshot ở ranh giới I/O rồi truyền dữ liệu tường minh:

~~~java
record PricingRule(
        long revision,
        long centsPerUnit
) {}

static long quote(PricingRule rule, int quantity) {
    return Math.multiplyExact(
            rule.centsPerUnit(), (long) quantity
    );
}
~~~

Một memo key có thể gồm `rule` và `quantity`; hoặc gồm một `ruleRevision` nếu có hợp đồng đảm bảo revision xác định duy nhất toàn bộ giá trị rule được sử dụng. Không được giả định chỉ có revision là đủ khi nhiều tenant có thể có **cùng số revision nhưng luật khác**.

Phải chú ý mọi thông tin ảnh hưởng output, kể cả ngày, locale, chính sách, quyền truy cập và tenant. **Một cache dùng chung thiếu tenantId hoặc quyền phù hợp có nguy cơ rò rỉ dữ liệu**, không chỉ sai số.

## 8. Mutable key làm hỏng Map

`HashMap` dựa vào `hashCode` và `equals` của key. Nếu key giữ một cấu trúc có thể sửa và nội dung ấy tham gia hash/equality, entry có thể trở nên khó tìm lại.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> names) {}

List<String> mutable = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(mutable);

Map<BadKey, Integer> cache = new HashMap<>();
cache.put(key, 42);

mutable.add("B"); // hash/equals của key có thể thay đổi.

// Không còn được đảm bảo tra lại ổn định:
System.out.println(cache.get(key));
~~~

`record` chỉ giữ tham chiếu trường ở dạng `final`, không bảo đảm đối tượng tham chiếu bất biến.

Giải pháp với danh sách chứa **chuỗi bất biến**:

~~~java
import java.util.List;

record GoodKey(List<String> names) {
    GoodKey {
        names = List.copyOf(names);
    }
}
~~~

`List.copyOf` tạo danh sách không sửa qua API, đồng thời không giữ một danh sách mutable được đưa vào. Nhưng đây là **sao chép nông**: nếu danh sách chứa `MutableItem`, việc sửa một item vẫn có thể đổi equality/hash. Khi ấy nên dùng value object bất biến, chọn các trường ID ổn định, hoặc sao chép sâu theo hợp đồng.

Không nên dùng array mutable trực tiếp làm record key nếu cần so sánh theo nội dung: array trong Java dùng `equals/hashCode` theo danh tính, trừ khi bạn tự định nghĩa cách băm và so sánh.

## 9. Cache có thể giữ cả một đồ thị đối tượng

Một Map không giới hạn:

~~~java
Map<Key, Value> cache = new HashMap<>();
~~~

có thể tăng mãi khi key mới liên tục xuất hiện. Mỗi entry giữ tham chiếu mạnh đến key và value, mà chúng có thể giữ tiếp **cây đối tượng, danh sách, mảng dữ liệu, chuỗi lớn hoặc bộ đệm**.

Chi phí thực tế gồm:

- Node/bucket của Map và các tham chiếu.
- Đối tượng key, value và phần nội dung chúng giữ.
- Cấp phát và áp lực garbage collector.
- Bảng hash phải mở rộng khi tăng entry.
- Chậm do cache locality kém.
- Thời gian đồng bộ khi nhiều thread dùng cùng cache.

**Entry count không phải số byte.** Một cache 10 entry có thể giữ hàng trăm MB nếu mỗi value chứa mảng dữ liệu rất lớn. Khi thiết kế, cần giới hạn **số entry, trọng lượng, tuổi dữ liệu hoặc phạm vi sống**, tùy yêu cầu.

## 10. Các chính sách giới hạn thường dùng

| Chính sách | Giới hạn cái gì? | Điều không tự đảm bảo |
| --- | --- | --- |
| Maximum entries | Số cặp key/value | Mỗi entry có thể rất lớn |
| Maximum weight | Tổng trọng lượng ước tính | Weight có thể sai nếu value mutable |
| LRU | Loại entry ít dùng gần đây | Không luôn tối ưu cho quét tuần tự |
| LFU | Ưu tiên tần suất truy cập | Cần thống kê/ước lượng tần suất |
| FIFO | Loại entry được thêm sớm | Không phản ánh key đang nóng |
| TTL | Tuổi cho phép của entry | Không tự giải phóng entry hết hạn nếu không dọn |
| Invalidation | Xóa theo sự kiện/phiên bản | Cần giao thức cập nhật đáng tin cậy |
| Weak references | Cho phép GC thu hồi trong điều kiện phù hợp | Không cho ngân sách bộ nhớ xác định |

Một hệ thống thường kết hợp nhiều luật, ví dụ **maximum weight + TTL**, hoặc **maximum entries + invalidation**. Chính sách loại entry không làm thay đổi hàm thuần về mặt giá trị: miss chỉ buộc tính lại. Với cache I/O, việc tính lại cũng có thể cho giá trị **mới hơn**, nên phải nêu rõ freshness trong hợp đồng.

## 11. LRU và ý nghĩa của “ít được dùng gần đây”

**LRU (Least Recently Used)** loại entry có lần truy cập xa hiện tại nhất khi cache phải nhường chỗ.

~~~text
Capacity = 3; từ trái sang phải: cũ -> mới

put A  -> [A]
put B  -> [A,B]
put C  -> [A,B,C]
get A  -> [B,C,A]
put D  -> [C,A,D]     B bị loại
~~~

LRU thường hữu ích khi có *temporal locality*: key vừa dùng có xác suất được dùng lại. Nhưng một lần quét rất nhiều key một lần có thể đẩy hết key “nóng” khỏi cache (*cache pollution*). LFU hoặc một chính sách admission/eviction khác có thể hợp hơn trên workload ấy.

Không nên nhầm:

- LRU đo **độ gần đây**.
- LFU đo **tần suất**.
- TTL đo **tuổi**.
- Version/invalidation đo **tính còn phù hợp với ngữ cảnh**.

Đây là những chiều khác nhau, có thể bổ sung nhau.

## 12. Java 17: LRU memoizer có giới hạn và đồng bộ

`LinkedHashMap` có chế độ `accessOrder=true` cho phép thực hiện LRU đơn giản. Ví dụ Java 17 dưới đây **tự chứa**, giới hạn entry, khóa/value không null và đồng bộ mọi lời gọi get để tránh race trên thứ tự truy cập.

Lưu trong tệp `BoundedMemoizerDemo.java` nếu muốn tự chạy:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public class BoundedMemoizerDemo {

    static final class BoundedMemoizer<K, V> {

        private final Map<K, V> cache;
        private final Function<? super K, ? extends V> function;
        private long hits;
        private long misses;

        BoundedMemoizer(
                int maxEntries,
                Function<? super K, ? extends V> function
        ) {
            if (maxEntries < 1) {
                throw new IllegalArgumentException(
                        "maxEntries phải >= 1");
            }
            this.function = Objects.requireNonNull(function);

            this.cache = new LinkedHashMap<K, V>(
                    16, 0.75f, true
            ) {
                @Override
                protected boolean removeEldestEntry(
                        Map.Entry<K, V> eldest
                ) {
                    return size() > maxEntries;
                }
            };
        }

        synchronized V get(K key) {
            Objects.requireNonNull(key, "key");

            V cached = cache.get(key);
            if (cached != null) {
                hits++;
                return cached;
            }

            misses++;
            V value = Objects.requireNonNull(
                    function.apply(key),
                    "function không được trả null"
            );
            cache.put(key, value);
            return value;
        }

        synchronized int size() {
            return cache.size();
        }

        synchronized long hits() {
            return hits;
        }

        synchronized long misses() {
            return misses;
        }

        synchronized void clear() {
            cache.clear();
        }
    }

    public static void main(String[] args) {
        BoundedMemoizer<Integer, Integer> memo =
                new BoundedMemoizer<>(
                        2,
                        n -> Math.multiplyExact(n, n)
                );

        System.out.println(memo.get(2)); // 4: miss
        System.out.println(memo.get(3)); // 9: miss
        System.out.println(memo.get(2)); // 4: hit
        System.out.println(memo.get(4)); // 16: miss, loại 3
        System.out.println(memo.get(3)); // 9: miss

        System.out.println(memo.hits());   // 1
        System.out.println(memo.misses()); // 4
        System.out.println(memo.size());   // 2
    }
}
~~~

**Hợp đồng và giới hạn:**

1. `LinkedHashMap` với `accessOrder=true` cập nhật thứ tự khi `get` trúng entry.
2. `removeEldestEntry` loại entry cũ nhất sau khi thêm mới nếu số entry vượt giới hạn.
3. `synchronized` bảo vệ cả việc truy cập làm đổi thứ tự và bộ đếm.
4. `function.apply` chạy **trong lock**. Những thread khác truy vấn bất kỳ key nào trên cùng instance sẽ phải chờ trong lúc tính.
5. Nếu phép tính ném exception, ví dụ không cache exception đó; lần sau có thể tính lại.
6. `clear()` bỏ tham chiếu khỏi cache, nhưng không bảo đảm GC thu hồi ngay.
7. Cache chỉ dành cho key/value khác null; nếu cần biểu diễn kết quả rỗng, dùng kiểu value rõ ràng như `Optional<V>`.

Ví dụ phù hợp để hiểu chính sách, **không phải bộ cache production tối ưu concurrency**. Không dùng một callback có thể đệ quy vòng vào chính memoizer mà không phân tích chu trình tính toán.

## 13. Giới hạn entry không đồng nghĩa ngân sách RAM

Giả sử value chứa một mảng 20 MB:

~~~java
record ReportKey(String id) {}
record ReportValue(byte[] payload) {}
~~~

Chỉ 50 entry đã có khoảng 1 GB payload, chưa tính object overhead. `maxEntries=100` không có nghĩa cache chiếm ít hơn 100 KB.

Với giới hạn theo trọng lượng, chọn một hàm:

\[
w(k,v)\rightarrow \mathbb{N}
\]

và cố gắng giữ:

\[
\sum_{\text{entry}}w(k,v)\le W_{\max}.
\]

Những điều phải thiết kế:

- Weight là **ước lượng** hoặc đo chính xác theo miền?
- Entry nặng hơn `W_max` có được cache không, hay trả kết quả mà không lưu?
- Khi eviction, có cập nhật tổng weight không?
- Có giới hạn overflow cho phép cộng trọng lượng không?
- Value có mutable nên trọng lượng đổi sau khi cache không?
- Có dữ liệu ngoài heap hoặc tài nguyên phải đóng không?

Thư viện caching chuyên dụng có thể giúp quản lý eviction/weight/metrics, nhưng **bài toán xác định chi phí mỗi entry vẫn thuộc ứng dụng**.

## 14. TTL: kết quả còn được dùng trong bao lâu?

**TTL (Time To Live)** là khoảng thời gian một entry được phép tồn tại hoặc được xem là hợp lệ để trả về.

~~~text
TTL = 5 giây, expire-after-write

t = 0s  : lưu A -> V1
t = 2s  : đọc A -> hit, trả V1
t = 5s  : đọc A -> expired, phải tính/tải lại
~~~

Hai chính sách thường gặp:

- **Expire after write:** tuổi tính từ lúc tạo/cập nhật. Một hit **không** kéo dài hạn.
- **Expire after access:** mỗi lần truy cập có thể làm hạn sử dụng được tính lại, giữ key nóng lâu hơn.

Với một **hàm thật sự thuần** và key bất biến đầy đủ, kết quả không tự sai khi thời gian trôi qua; TTL không bắt buộc cho tính đúng. Nó vẫn có thể là lựa chọn để **giải phóng bộ nhớ** và điều chỉnh cách giữ dữ liệu.

Với một cache đọc kết quả database/HTTP, TTL phản ánh chính sách **chấp nhận dữ liệu cũ trong một khoảng thời gian**, không có nghĩa dữ liệu luôn mới nhất. Một giá có thể đổi ở t=1s trong khi entry lưu từ t=0s còn TTL 5s: cache vẫn trả giá cũ trong khoảng được phép.

### TTL không đồng nghĩa cleanup ngay lập tức

Nếu cache chỉ kiểm tra TTL khi **cùng key được truy cập lại**, một triệu key đã hết hạn nhưng không ai truy cập vẫn có thể nằm trong Map. Đây là *lazy expiration*. Muốn giảm bộ nhớ một cách chắc chắn cần kết hợp **maximum entries/weight**, sweep định kỳ hoặc eviction/cleanup theo chính sách.

## 15. Đồng hồ đo TTL và khả năng kiểm thử

Khoảng thời gian đã trôi qua khác timestamp lịch. Trong cùng một process, `System.nanoTime()` thường phù hợp để đo elapsed duration hơn `System.currentTimeMillis()` vì không dựa trực tiếp vào chỉnh sửa giờ tường.

~~~java
long started = System.nanoTime();
// ... công việc ...
long elapsedNanos = System.nanoTime() - started;
~~~

`nanoTime()` không phải thời điểm UTC để lưu hoặc so sánh giữa các máy. Việc lấy hiệu phải được thực hiện theo hợp đồng đo khoảng thời gian và miền TTL hợp lý; bộ đếm có thể wrap sau thời gian rất dài.

Để kiểm thử **không dùng `Thread.sleep`**, nên inject một `LongSupplier` cung cấp thời gian dạng số nano giả:

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.LongSupplier;

AtomicLong fakeNanos = new AtomicLong(0L);
LongSupplier now = fakeNanos::get;

fakeNanos.set(9L);
System.out.println(now.getAsLong()); // 9
~~~

Khi chuyển `Duration` sang nano, `Duration.toNanos()` có thể ném `ArithmeticException` với khoảng thời gian quá lớn. Giới hạn cấu hình TTL hợp lý sẽ giúp tránh tràn và các trường hợp vô nghĩa.

## 16. Java 17: TTL memoizer và kiểm thử với thời gian giả

Ví dụ này minh họa `expire-after-write`. Nó có tính năng **tái tính khi hết TTL**, nhưng **chưa có eviction theo số entry**, vì vậy không nên dùng như cache production độc lập với lượng khóa lớn.

Đặt trong tệp `TtlMemoizerDemo.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Function;
import java.util.function.LongSupplier;

public class TtlMemoizerDemo {

    record Entry<V>(V value, long writtenAtNanos) {}

    static final class TtlMemoizer<K, V> {
        private final long ttlNanos;
        private final LongSupplier nanoTime;
        private final Function<? super K, ? extends V> function;
        private final Map<K, Entry<V>> cache = new HashMap<>();

        TtlMemoizer(
                long ttlNanos,
                LongSupplier nanoTime,
                Function<? super K, ? extends V> function
        ) {
            if (ttlNanos <= 0L) {
                throw new IllegalArgumentException(
                        "TTL phải dương"
                );
            }
            this.ttlNanos = ttlNanos;
            this.nanoTime = Objects.requireNonNull(nanoTime);
            this.function = Objects.requireNonNull(function);
        }

        synchronized V get(K key) {
            Objects.requireNonNull(key);

            long now = nanoTime.getAsLong();
            Entry<V> old = cache.get(key);

            if (old != null
                    && now - old.writtenAtNanos() < ttlNanos) {
                return old.value();
            }

            V value = Objects.requireNonNull(
                    function.apply(key),
                    "Không cache null"
            );

            // Tính tuổi từ lúc viết sau khi phép tính kết thúc.
            cache.put(
                    key,
                    new Entry<>(value, nanoTime.getAsLong())
            );

            return value;
        }

        synchronized int size() {
            return cache.size();
        }
    }

    public static void main(String[] args) {
        AtomicLong clock = new AtomicLong(0L);
        AtomicInteger evaluations = new AtomicInteger();

        TtlMemoizer<String, Integer> memo = new TtlMemoizer<>(
                10L,
                clock::get,
                key -> evaluations.incrementAndGet()
        );

        System.out.println(memo.get("A")); // 1, miss
        clock.set(9L);
        System.out.println(memo.get("A")); // 1, hit
        clock.set(10L);
        System.out.println(memo.get("A")); // 2, expired
        System.out.println(evaluations.get()); // 2
    }
}
~~~

**Những giới hạn cần đọc đúng:**

- `AtomicInteger` ở đây là **fixture quan sát số lần tính**, không phải hàm nghiệp vụ thuần để đem cache.
- `clock` dùng nano-giây **giả**; không phải benchmark thời gian thực.
- Mọi phương thức `get` đồng bộ trên cùng một lock, kể cả khi tính lại lâu.
- Những key mới không bị giới hạn, còn entry hết hạn chỉ được thay khi cùng key được truy cập. Đây là nguy cơ giữ bộ nhớ.
- Nguồn thời gian giả nên tăng đơn điệu; với đồng hồ thật cần xử lý cách lấy hiệu và miền thời gian theo hợp đồng.
- Nếu giá trị bên ngoài đổi trước TTL, cache có thể trả dữ liệu cũ cho đến khi hết hạn.

Ví dụ chủ ý dừng ở **cơ chế TTL**, không giả vờ đã giải quyết tất cả yêu cầu của một cache vận hành.

## 17. Invalidation và versioning: thay đổi ngữ cảnh phải đổi cách tra

Nếu quy tắc thuế thay đổi, kết quả cũ không còn đúng cho quy tắc mới. Một cách rõ ràng là đưa **phiên bản chính sách** vào khóa:

~~~java
record TaxKey(
        String region,
        long taxableCents,
        long policyRevision
) {}
~~~

Hai khóa:

~~~text
TaxKey("VN", 10000, revision=1) -> V1
TaxKey("VN", 10000, revision=2) -> V2
~~~

không bị nhập nhằng, kể cả khi cache giữ cả hai. Tuy nhiên, entry revision 1 vẫn **chiếm bộ nhớ** cho đến khi bị loại.

Một số chiến lược:

1. **Invalidate one key:** xóa đúng entry sau khi dữ liệu nền thay đổi.
2. **Invalidate by group/tag:** xóa các entry thuộc vùng chính sách.
3. **Generation/version in key:** bảo đảm phiên bản mới không đọc nhầm phiên bản cũ.
4. **Clear all:** đơn giản khi cache nhỏ hoặc quy tắc thay đổi rất hiếm.
5. **TTL/eviction:** giới hạn thời gian hoặc dung lượng giữ entry cũ.

### Race giữa cache miss và invalidation

~~~text
Thread A: miss, bắt đầu tính theo rule revision=1
Thread B: cập nhật rule revision=2, xóa entry cũ
Thread A: tính xong, ghi kết quả revision=1 vào cache
~~~

Nếu key chỉ có region, một giá trị **cũ có thể được đưa lại vào cache sau khi xóa**. Dùng key chứa generation/revision, kiểm tra revision trước khi publish, hoặc giao thức commit/invalidate tương thích với nguồn dữ liệu để ngăn kết quả cũ phục hồi.

Gọi `Map.remove(key)` không giải quyết mọi race nếu phép tính miss còn đang chạy và không có quy tắc publish rõ.

**Phiên bản hóa khác với dọn bộ nhớ:** Version bảo vệ tính đúng theo ngữ cảnh; eviction vẫn phải giới hạn retention của dữ liệu version cũ.

## 18. Cache dữ liệu ngoài khác memoization của hàm thuần

Xét hai thiết kế:

~~~java
record PriceRule(long revision, long centsPerUnit) {}

static long quotedPrice(
        PriceRule rule,
        int quantity
) {
    return Math.multiplyExact(
            rule.centsPerUnit(),
            (long) quantity
    );
}
~~~

Với cùng `PriceRule` và quantity hợp lệ, `quotedPrice` cho kết quả như nhau; có thể memoize theo giá trị cả hai tham số.

Ngược lại:

~~~java
// Phác họa I/O:
// PriceRule loadLatestPriceRule(String productId);
~~~

`loadLatestPriceRule` phụ thuộc database có thể thay đổi khi productId không đổi. Nếu cache, phải quy định **khi nào dữ liệu được làm mới**; đây là vấn đề consistency.

| Câu hỏi | Memoization thuần | Cache từ database/API |
| --- | --- | --- |
| Cùng input cho cùng output? | Theo hợp đồng | Không nhất thiết |
| Entry cũ có tự sai theo thời gian? | Không, nếu đầu vào đầy đủ | Có thể |
| Cần TTL/invalidation để phản ánh thay đổi? | Không cho phép tính thuần | Thường cần |
| Có I/O/lỗi kết nối khi miss? | Không trong lõi thuần | Có thể |
| Dùng lại kết quả đổi ý nghĩa nghiệp vụ? | Không, nếu giá trị bất biến | Có thể đổi độ mới |
| Có nguy cơ rò rỉ qua scope cache? | Có nếu key/scope sai | Càng cần cẩn thận |

Tách **đọc snapshot ở ranh giới I/O** và **tính toán trên snapshot tại lõi thuần** giúp memoization rõ hợp đồng hơn. Việc đọc snapshot vẫn cần quản lý lỗi và thời điểm nhất quán.

## 19. Nhiều luồng: ConcurrentHashMap và computeIfAbsent

`HashMap` mutable không được bảo đảm an toàn nếu nhiều thread cùng ghi/đọc thiếu đồng bộ. `ConcurrentHashMap` cung cấp các thao tác concurrent theo hợp đồng của nó.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record Input(int x, int factor) {}

static long compute(Input input) {
    return Math.multiplyExact(
            (long) input.x(),
            (long) input.factor()
    );
}

ConcurrentMap<Input, Long> memo =
        new ConcurrentHashMap<>();

long result = memo.computeIfAbsent(
        new Input(6, 7),
        input -> compute(input)
);

System.out.println(result); // 42
~~~

Đoạn trên là ví dụ các câu lệnh trong một phương thức/lớp có `compute` được định nghĩa cùng phạm vi.

Những giới hạn:

- `ConcurrentHashMap` không tự giới hạn số entry hoặc tuổi của chúng.
- Mapping function nên **ngắn, rõ, không sửa đệ quy chính Map ấy**.
- Tính toán có thể được làm lại khi entry bị xóa hoặc không có value được lưu.
- Nếu callback ném unchecked exception, việc cập nhật mới không được hoàn tất cho lời gọi ấy.
- `null` không là key/value hợp lệ.
- Một mapping function nặng có thể gây contention hoặc chặn các cập nhật liên quan; phải đo theo workload.
- Một Map thread-safe không làm mọi **chuỗi nhiều thao tác** quanh nó tự nguyên tử (ví dụ đọc → tính → put → invalidate → metrics).

Không dùng `computeIfAbsent` làm **engine đệ quy tổng quát**; recursive update vào cùng cache có thể bị phát hiện và từ chối hoặc gây vòng lặp logic. Với quy hoạch động có phụ thuộc phức tạp, hãy thiết kế vòng đời các bài toán con riêng.

## 20. Cache stampede: nhiều yêu cầu cùng miss

Khi một key phổ biến vừa hết hạn, nhiều request có thể cùng tính lại:

~~~text
                 key K expired
                       |
              +--------+--------+
              |        |        |
             R1       R2       R3  ...
              |        |        |
           compute  compute  compute
~~~

Nếu `compute` đọc I/O hoặc dùng CPU nặng, hiện tượng này gọi là **cache stampede**.

Các cách xử lý:

- **Single-flight theo key:** lưu đại diện cho một phép tính đang chạy (ví dụ future); request cùng key chờ chung kết quả.
- **Lock toàn cache:** dễ cài nhưng làm key khác cũng phải chờ; như ví dụ LRU đồng bộ.
- **Tính ngoài lock:** key khác cùng tiến nhưng có thể tính trùng cùng key.
- **Giới hạn phép tính đồng thời:** tránh quá tải CPU hoặc nguồn dữ liệu.
- **Làm mới trước hạn và phân tán thời điểm hết hạn:** tránh tất cả key nóng miss đồng thời.
- **Stale-while-revalidate:** trả giá trị cũ trong khoảng đã cho phép rồi refresh; chỉ đúng nếu nghiệp vụ chấp nhận stale.

Single-flight không tự bảo đảm **exactly-once** xuyên process/node, không thay transaction và không giải quyết mọi tình huống hủy hoặc lỗi. Cần định nghĩa cách phát lỗi, xóa future thất bại và tái thử sau đó.

Phân biệt thêm:

| Hiện tượng | Vấn đề |
| --- | --- |
| Stampede | Nhiều request cùng miss một key nóng |
| Penetration | Truy vấn lặp các key không tồn tại, lần nào cũng tới nguồn |
| Pollution | Nhiều key ít dùng chiếm cache, đẩy key hữu ích |
| Thrashing | Entry bị thêm/bỏ liên tục vì capacity hoặc workload không hợp |

Tăng `maxEntries` không giải quyết được tất cả các hiện tượng này.

## 21. Negative caching: lưu kết quả “không tìm thấy”

Nếu một phép tra cứu **thành công nhưng không có giá trị**, có thể cache một `Optional.empty()`. Nhưng cần phân biệt **entry không có** với **entry có giá trị rỗng**:

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

Map<String, Optional<String>> cachedLookups =
        new ConcurrentHashMap<>();

cachedLookups.put("absent", Optional.empty());

System.out.println(cachedLookups.get("absent"));
// Optional.empty: một entry đã lưu kết quả thiếu.

System.out.println(cachedLookups.get("never-queried"));
// null: chưa có entry trong Map.
~~~

Trong ví dụ này, `containsKey` hoặc một API cache phân biệt hit/miss có thể cần thiết. `Optional.empty()` **không phải** `null`.

**Không cache timeout, mất kết nối hoặc lỗi quyền như “không tìm thấy”** nếu hợp đồng yêu cầu phân biệt. Lỗi hạ tầng khác với vắng mặt hợp lệ.

Negative caching thường cần TTL ngắn hoặc invalidation: một key trước đây không tồn tại có thể được tạo sau đó. Trong ứng dụng đa tenant, key/loại dữ liệu phải giữ đúng phạm vi quyền, không tái sử dụng “không thấy/không được phép” của tenant này cho tenant khác.

## 22. Value mutable cũng làm mất tính đúng của memoization

Không chỉ key mới cần bất biến. Nếu cache trả một value mutable và caller sửa nó, lời gọi kế tiếp có thể thấy một kết quả **không phải kết quả gốc của hàm**.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, List<String>> cache = new HashMap<>();
cache.put("A", new ArrayList<>(List.of("one")));

List<String> first = cache.get("A");
first.add("two");

// Caller tiếp theo nhận dữ liệu đã bị caller trước sửa.
System.out.println(cache.get("A")); // [one, two]
~~~

Các lựa chọn:

- Trả **value object bất biến**, record với các thành phần bất biến hoặc `List.copyOf`.
- Tạo defensive copy khi ghi và/hoặc khi trả value.
- Dùng cấu trúc persistent immutable nếu cần chia sẻ phần lớn dữ liệu mà không copy sâu toàn bộ.
- Nếu bắt buộc trả mutable instance mới mỗi lần, không memoize **identity** của object ấy mà có thể chỉ memoize một snapshot bất biến dùng để tạo instance.

**Tính tương đương theo giá trị khác với tính đồng nhất tham chiếu.** Nếu code bên ngoài quan sát `==` hoặc sửa object trả về, cache có thể thay đổi hành vi dù các thuộc tính ban đầu giống nhau.

## 23. Không cache Stream, connection và tài nguyên sống như một giá trị thuần

Java `Stream` là **one-shot**; các stream đọc file có thể giữ descriptor phải đóng. Một lần terminal operation sẽ tiêu thụ Stream, không dùng lại được.

~~~java
// PHẢN VÍ DỤ - không thực hiện trong production:
//
// Map<Path, Stream<String>> cache = new HashMap<>();
// Một Stream đọc từ Files.lines cần xử lý IOException,
// phải đóng và không được gọi terminal operation hai lần.
~~~

Nếu cần dữ liệu dùng lại, lấy **snapshot** sau khi đóng tài nguyên:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

static List<String> loadSnapshot(Path path)
        throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return List.copyOf(lines.toList());
    }
}
~~~

Muốn cache snapshot này vẫn phải quyết định:

1. File có thể đổi khi cùng `Path` không đổi?
2. TTL/file modification metadata có đủ cho yêu cầu không?
3. Có cần đóng nguồn trước khi trả kết quả?
4. File rất lớn thì ngân sách bộ nhớ/weight thế nào?
5. Caller có quyền truy cập file không?
6. Có lỗi `IOException` và vòng đời file descriptor nào cần xử lý?

Không cache trực tiếp những đối tượng `AutoCloseable` nếu chưa có **quy tắc sở hữu và đóng khi eviction**, nhất là khi nhiều caller đang dùng cùng tài nguyên. Memoization hàm thuần không thay thế quản lý tài nguyên.

## 24. Phạm vi cache: mỗi phép tính, mỗi request hay toàn process?

| Scope | Lợi ích | Rủi ro |
| --- | --- | --- |
| Một phép tính | Dễ giải phóng, không lẫn request | Không tận dụng giữa các lần gọi |
| Một request | Dùng lại trong một workflow | Cần gắn với lifecycle request |
| Một service instance | Hit được giữa các request | Cần giới hạn thời gian sống instance |
| Toàn process | Dùng chung rộng, hit rate có thể cao | Memory/concurrency/tenant isolation |
| Phân tán | Dùng chung giữa nhiều node | Network, serialization, consistency, quyền |

Với Fibonacci trong một lời gọi, cache cục bộ thường đã giảm được số bài toán con. Với một phép phân tích tài liệu đắt CPU lặp giữa nhiều request, cache theo process có thể đáng giá, nhưng cần trọng lượng và quyền dữ liệu rõ.

**Cache sống càng lâu thì càng phải quan tâm vòng đời, invalidation và truy cập đồng thời.**

## 25. Chi phí, hit rate và quyết định có nên cache không

Giả sử:

- `C_f`: chi phí tính hàm trực tiếp.
- `C_l`: chi phí tra cache.
- `h`: tỷ lệ hit từ 0 đến 1.
- `C_e`: overhead trung bình cho quản lý cache (eviction, lock, GC, v.v.).

Mô hình đơn giản:

\[
C_{\text{cache}}\approx C_l+(1-h)C_f+C_e.
\]

Trong khi:

\[
C_{\text{direct}}\approx C_f.
\]

Cache có lợi về chi phí trung bình theo mô hình này nếu:

\[
hC_f>C_l+C_e.
\]

Ví dụ `C_f=10ms`, `C_l=0.1ms` và `h=0.8`, chưa tính eviction:

\[
C_{\text{cache}}\approx 0.1+0.2\cdot 10=2.1ms.
\]

So với 10 ms mỗi lời gọi trực tiếp, đây là một trường hợp có tiềm năng. Nhưng số thực tế còn phụ thuộc phân bố key, thời gian tính khác nhau, GC, contention, điều kiện tải, kích thước value và độ trễ tail latency.

**Hit rate cao không tự nghĩa là nhanh hơn.** Nếu hàm mất vài nano-giây mà tra Map đắt hơn, cache có thể là tối ưu âm.

## 26. Đo và kiểm thử cache một cách có ý nghĩa

Nên theo dõi:

- **Hit/miss rate:** mức tái sử dụng kết quả.
- **Current entries / estimated weight:** lượng dữ liệu còn giữ.
- **Evictions / expirations:** tại sao entry bị loại.
- **Load success/failure:** phép tính khi miss có lỗi không.
- **Load latency:** thời gian tính lại.
- **Lock contention / waiting:** tác động khi đa luồng.
- **Allocation/GC/heap:** chi phí bộ nhớ thực tế.
- **Staleness** khi cache dữ liệu từ I/O, nếu nghiệp vụ quan tâm tuổi dữ liệu.
- **Throughput và p95/p99 latency** khi workload lớn.

Các test cần kiểm tra đúng **kết quả và policy**, không chỉ tốc độ:

| Tình huống | Kỳ vọng |
| --- | --- |
| Cùng key, cùng đầu vào | Kết quả memoize bằng hàm trực tiếp |
| Hai key khác nghĩa | Không trả nhầm value |
| Capacity LRU 2 | Không giữ hơn 2 entry sau thao tác |
| Truy cập lại key nóng | Key ít dùng bị loại trước |
| TTL chưa đến hạn | Trả value cũ |
| TTL vừa đến hạn | Tính lại theo expire-after-write |
| Đổi rule version | Không dùng value của version trước |
| Function ném exception | Lỗi không bị biến thành value hợp lệ |
| Mutable object | Key/value được bảo vệ theo hợp đồng |
| Nhiều thread | Không race trên Map hoặc deadlock ở đường tính |

Ví dụ dùng lớp ở mục 12:

~~~java
BoundedMemoizerDemo.BoundedMemoizer<Integer, Integer> memo =
        new BoundedMemoizerDemo.BoundedMemoizer<>(
                2, n -> n * n
        );

assert memo.get(2) == 4;  // miss
assert memo.get(3) == 9;  // miss
assert memo.get(2) == 4;  // hit, làm mới thứ tự
assert memo.get(4) == 16; // loại 3
assert memo.get(3) == 9;  // miss

assert memo.size() == 2;
assert memo.hits() == 1;
assert memo.misses() == 4;
~~~

Java `assert` cần bật bằng cờ `-ea`, hoặc dùng JUnit assertion trong test suite.

Ví dụ kiểm thử TTL **không dùng sleep**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong clock = new AtomicLong(0L);
AtomicInteger count = new AtomicInteger(0);

TtlMemoizerDemo.TtlMemoizer<String, Integer> memo =
        new TtlMemoizerDemo.TtlMemoizer<>(
                10L,
                clock::get,
                key -> count.incrementAndGet()
        );

assert memo.get("A") == 1;
clock.set(9L);
assert memo.get("A") == 1;
clock.set(10L);
assert memo.get("A") == 2;
assert count.get() == 2;
~~~

`AtomicInteger` trong fixture giúp quan sát **số lần tính**. Đừng đưa side effect đo đạc như thế vào hàm nghiệp vụ thuần mà không có lý do.

### Kiểm thử đa luồng có giới hạn

Một unit test tuần tự không chứng minh thread-safety. Các ca cạnh tranh nên thử:

1. Hai thread cùng miss một key.
2. Một thread đọc khi thread khác evict.
3. Invalidation xảy ra khi tính cache miss.
4. Computation lỗi trong khi nhiều request chờ.
5. Bị gọi lại sau timeout nhưng không có state hung.
6. Dung lượng vẫn không vượt policy sau tải cạnh tranh.

Kiểm thử stress không gặp race **không chứng minh không có race**. Hợp đồng đồng bộ và review cấu trúc dữ liệu vẫn rất quan trọng.

## 27. Lựa chọn công cụ: có cần thư viện cache chuyên dụng?

Nếu chỉ memoize các trạng thái đệ quy trong một lời gọi, một `HashMap` cục bộ hoặc mảng có thể là giải pháp tốt nhất.

Nếu cần đồng thời những chức năng sau:

- Maximum weight/entries.
- Expire-after-write/access.
- Statistics, eviction listener và cleanup.
- Single-flight, refresh hoặc async loading.
- Quản lý concurrency với throughput cao.
- Dữ liệu quá lớn hoặc cần tách cache theo tenant.

thì một thư viện cache chuyên dụng có thể đáng dùng. Ví dụ hệ sinh thái Java có **Caffeine**, nhưng phải chọn version tương thích JDK, kiểm tra tài liệu/hợp đồng API và benchmark đúng workload trước khi sử dụng. Bài này không phụ thuộc vào một version cụ thể.

Thư viện giúp thực thi policy, **không thể tự quyết định khóa có đủ ngữ nghĩa hay không**. Khóa thiếu phiên bản hoặc tenant vẫn sai dù thư viện cache được tối ưu rất tốt.

## 28. Những lỗi thiết kế cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Memoization chỉ cần `Map.computeIfAbsent`.” | Cần thiết kế khóa, bộ nhớ, eviction và thread-safety. |
| “Hàm gọi database cũng thuần nếu kết quả trả về giống kiểu.” | Trạng thái ngoài thay đổi, cần freshness và lỗi riêng. |
| “Khóa chỉ cần SKU.” | Số lượng, giá, policy, tenant có thể đổi output. |
| “Hai key chung hash chắc trả nhầm.” | `HashMap` còn dùng `equals`; sai nghĩa khóa mới nguy hiểm. |
| “Record bảo đảm immutable sâu.” | Object lồng bên trong vẫn có thể mutable. |
| “100 entry chắc nhỏ hơn 100 KB.” | Một value có thể giữ hàng chục MB. |
| “LRU luôn tốt nhất.” | Scan lớn có thể đẩy key nóng khỏi cache. |
| “TTL tự xóa mọi key hết hạn.” | Lazy expiration có thể giữ entry không ai truy cập. |
| “TTL bảo đảm luôn mới nhất.” | Dữ liệu có thể stale trước TTL. |
| “Đổi policy version tự xóa entry cũ.” | Entry version cũ vẫn chiếm bộ nhớ. |
| “ConcurrentHashMap có LRU/TTL sẵn.” | Nó không tự có eviction. |
| “computeIfAbsent có thể tự gọi chính Map đệ quy vô hạn.” | Recursive update có thể lỗi hoặc gây vòng lặp. |
| “Atomic counter khiến hàm đang cache thành thuần.” | Atomicity khác tính xác định. |
| “Có thể cache Stream đọc file để dùng lại.” | Stream one-shot và cần quản lý đóng tài nguyên. |
| “Optional.empty là cache miss.” | Một value Optional rỗng có thể là entry đã lưu. |
| “Hit rate cao đồng nghĩa hiệu năng tốt hơn.” | Phải đo lookup, contention, GC và thời gian tính. |
| “Cache giải quyết exactly-once khi gửi email.” | Cache không thay transaction/idempotency. |
| “Cache dùng chung không cần tenant trong key.” | Có nguy cơ lộ dữ liệu và sai phạm vi quyền. |

## 29. Checklist thiết kế trước khi memoize

1. **Hàm có thuần không?** Nếu không, xác định snapshot, độ mới và trạng thái ngoài.
2. **Mức độ lặp input thế nào?** Đo số key khác nhau và hit rate dự kiến.
3. **Hàm có tốn đủ chi phí không?** So với tạo khóa, hash/equality và lookup.
4. **Khóa có đầy đủ thông tin không?** Bao gồm rule revision, locale, ngày, tenant nếu ảnh hưởng.
5. **Khóa/value có thực sự bất biến không?** Dùng defensive copy/deep immutable khi cần.
6. **Cache sống trong phạm vi nào?** Một phép tính, request, service, process hay phân tán?
7. **Giới hạn bộ nhớ ra sao?** Max entries và/hoặc weight; xử lý entry quá lớn.
8. **Khi nào loại kết quả?** LRU/LFU/FIFO, TTL, versioning, invalidation.
9. **Có nhiều thread không?** Chọn giải pháp đồng bộ và giới hạn computation.
10. **Xử lý thiếu/lỗi thế nào?** Phân biệt negative caching và hạ tầng thất bại.
11. **Có tài nguyên sống trong value không?** Không cache Stream/connection khi chưa quản lý lifecycle.
12. **Có test và metrics không?** Đảm bảo đúng giá trị trước khi tối ưu thời gian.
13. **Có kế hoạch tắt cache không?** Khi đo benchmark hoặc điều tra sự cố, có đường chạy trực tiếp giúp đối chiếu.

## 30. Bài tập vận dụng

**Bài 1 — điều kiện khóa đúng.** Phân tích điều kiện `k(a)=k(b) => f(a)=f(b)`. Vì sao chỉ dùng SKU làm khóa cho hàm tính tổng giá phụ thuộc quantity là sai?

**Bài 2 — Fibonacci.** Viết memoization top-down bằng Map, so sánh số trạng thái phải tính với đệ quy ngây thơ tại `n=35`. Khi nào cache cục bộ là đủ?

**Bài 3 — caching dữ liệu ngoài.** Hàm lấy thời tiết hiện tại qua HTTP có thuần không? Nếu cache, cần chính sách độ mới và lỗi nào?

**Bài 4 — key composite.** Thiết kế `record` gồm SKU, số lượng, tiền tệ, policyVersion và ngày hiệu lực. Hậu quả khi bỏ version hoặc currency?

**Bài 5 — dư thừa trường.** Hàm chỉ phụ thuộc hai số, nhưng cache key có thêm random requestId. Điều gì xảy ra với hit rate và memory?

**Bài 6 — mutable key.** Vì sao `record BadKey(List<String> items)` vẫn có thể khiến hash thay đổi? Sửa bằng `List.copyOf` và giải thích giới hạn sao chép nông.

**Bài 7 — LRU.** Capacity 3, thực hiện put A, put B, put C, get A, put D. Key nào bị loại? Tại sao?

**Bài 8 — giới hạn trọng lượng.** Có 50 entry, mỗi value là mảng 20 MB. Tại sao `maxEntries=100` không đủ để giới hạn dưới 500 MB? Đề xuất maxWeight.

**Bài 9 — TTL.** Expire-after-write TTL 5 giây. Ghi A tại t=0, hit t=4, đọc lại t=5. Khi nào tính lại? Nếu kéo dài hạn trên hit, gọi là chính sách gì?

**Bài 10 — cleanup.** Một triệu key hết hạn nhưng không được truy cập lại. Lazy expiry có giải phóng hết bộ nhớ ngay không? Cần kết hợp gì?

**Bài 11 — versioning.** Có entry cùng key logic nhưng policy revision 1 và 2. Vì sao versioning giữ đúng kết quả mà vẫn cần eviction?

**Bài 12 — race invalidation.** Thread A tính kết quả theo v1 trong khi thread B đổi v2 và xóa cache. Điều gì xảy ra nếu A ghi lại v1 sau invalidation? Thiết kế cách phòng tránh.

**Bài 13 — concurrent miss.** Hai thread cùng miss key K rất tốn CPU. So sánh lock toàn bộ cache và single-flight theo key.

**Bài 14 — negative caching.** Phân biệt `Map.get(k)==null` với `Map.get(k)==Optional.empty()`. Có nên cache lỗi timeout như “không tìm thấy” không?

**Bài 15 — mutable value.** Cache trả một `ArrayList`, caller thêm phần tử. Lần gọi sau bị ảnh hưởng ra sao? Đề xuất contract dữ liệu bất biến.

**Bài 16 — tài nguyên.** Tại sao không cache trực tiếp `Stream<String>` từ `Files.lines`? Nêu thiết kế snapshot và cách xác định file đã đổi.

**Bài 17 — tính chi phí.** Cho `C_f=10ms`, `C_l=0.1ms`, `h=0.8` và bỏ qua `C_e`. Tính chi phí trung bình khi dùng cache và so sánh với tính trực tiếp.

**Bài 18 — kiểm thử.** Viết test cho LRU capacity 2 và TTL bằng fake clock, có counter quan sát số lần function được gọi. Khi nào nên chạy integration/concurrency test?

**Bài 19 — dữ liệu đa tenant.** Một hàm phân tích tài liệu đắt CPU phụ thuộc ruleVersion và tenant. Value có thể 5 MB. Chọn key, scope, maxWeight, eviction và kiểm soát dữ liệu nhạy cảm.

**Bài 20 — nên memoize không?** Một API xử lý 100.000 request, hầu hết key chỉ xuất hiện đúng một lần; hàm tính mất 50 ns nhưng tạo key/hash mất 200 ns. Đề xuất lựa chọn và cách xác minh bằng benchmark.

### Gợi ý đối chiếu

1. Cùng key phải cho cùng output; quantity làm output khác.
2. Dùng Map theo `n`, số bài toán con tỷ lệ `O(n)`; cache có thể chỉ sống trong lời gọi.
3. Không thuần; cần TTL/refresh/invalidation và lỗi I/O rõ.
4. Đưa đủ các trường ảnh hưởng output; bỏ một chiều có thể trả sai kết quả.
5. RequestId ngẫu nhiên làm phân mảnh cache, giảm hit rate và tăng entry.
6. `record` không deep immutable; `List.copyOf` chỉ bảo vệ cấu trúc list khi phần tử bất biến.
7. B bị loại vì A mới được dùng gần đây.
8. Payload có thể khoảng 1 GB, chưa overhead; dùng maxWeight và bỏ entry vượt ngân sách.
9. Tại t=5 hết hạn; expire-after-access có thể kéo dài sau hit.
10. Không; cần cleanup và giới hạn dung lượng.
11. Entry version cũ vẫn tồn tại cho tới khi evict hoặc clear.
12. V1 có thể tái xuất hiện; version trong key hoặc kiểm tra generation khi publish.
13. Lock toàn bộ dễ đúng nhưng tắc key khác; single-flight cho phép key độc lập cùng tiến.
14. Null biểu thị không có entry; Optional.empty biểu thị cached absence; timeout là lỗi khác.
15. Kết quả cache bị caller làm đổi; dùng immutable value/defensive copy.
16. Stream dùng một lần và giữ tài nguyên; dùng try-with-resources tạo snapshot và invalidation khi nguồn đổi.
17. `0.1 + 0.2*10 = 2.1ms`, so với 10ms; overhead/GC và tải thực có thể đổi kết luận.
18. Fake clock và counter tạo test xác định; concurrency và I/O cần test riêng.
19. Key phải phân biệt tenant, rule version và định danh nội dung; giới hạn weight và quyền truy cập.
20. Không nên mặc định cache: lookup đã đắt hơn phép tính và hit thấp; benchmark theo workload thật.

---

**Ghi nhớ:** Memoization là tối ưu dành cho **phép tính có kết quả dùng lại được**, lý tưởng nhất là hàm thuần trên đầu vào bất biến. Muốn cache đúng, **khóa phải chứa đủ các biến ảnh hưởng kết quả**; muốn an toàn tài nguyên, phải đặt **giới hạn entry/weight, vòng đời và chính sách eviction**. LRU điều tiết độ gần đây, TTL điều tiết tuổi dữ liệu, version/invalidation điều tiết ngữ nghĩa khi quy tắc đổi; chúng không thay thế nhau. Khi nhiều thread dùng chung cache, cần thiết kế đồng bộ, tránh stampede, phân biệt giá trị rỗng với lỗi và không cache tài nguyên sống tùy tiện. Luôn kiểm tra **tính đúng trước hiệu năng**, sau đó đo hit rate, chi phí tra cứu, CPU, contention và bộ nhớ trên workload thật.



