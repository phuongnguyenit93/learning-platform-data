# AtomicReference và cập nhật tham chiếu

## 1. AtomicReference giải quyết vấn đề gì?

Một ứng dụng nhiều thread đôi khi cần thay thế một tham chiếu dùng chung theo cách nguyên tử: công bố cấu hình mới, thay thế trạng thái cache, cài đặt một handler duy nhất hoặc chuyển trạng thái của một đối tượng. Nếu dùng phép đọc rồi ghi riêng rẽ, hai thread có thể cùng đọc giá trị cũ và ghi đè kết quả của nhau.

`AtomicReference<V>` cung cấp một ô chứa một tham chiếu có thể được đọc, ghi và cập nhật bằng các thao tác nguyên tử. Các thao tác như `compareAndSet` cho phép thread chỉ cập nhật khi giá trị hiện tại vẫn đúng như giá trị mà nó đã quan sát.

Ví dụ, chỉ một thread được quyền cài đặt handler nếu ô tham chiếu đang rỗng:

```java
AtomicReference<Handler> handlerRef =
        new AtomicReference<Handler>();

boolean installed = handlerRef.compareAndSet(null, new Handler());
```

Nếu nhiều thread cùng thực hiện, chỉ một thao tác có thể đổi tham chiếu từ `null` sang handler của nó; những thread còn lại nhận `false` và có thể dùng handler đã được cài.

`AtomicReference` thuộc `java.util.concurrent.atomic`, được đưa vào từ Java 5 và vẫn là API chuẩn trong Java hiện đại. Nó hữu ích khi đơn vị cập nhật là **một tham chiếu**. Nó không tự làm cho object được tham chiếu trở thành thread-safe và cũng không thay thế transaction cho nhiều biến độc lập.

## 2. Khởi tạo và các thao tác cơ bản

Có thể tạo một AtomicReference với giá trị ban đầu hoặc để nó chứa `null`:

```java
AtomicReference<String> name =
        new AtomicReference<String>("initial");

AtomicReference<Config> configRef =
        new AtomicReference<Config>();

String current = name.get();
name.set("updated");

String previous = name.getAndSet("replacement");
```

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| `get()` | Đọc tham chiếu hiện tại |
| `set(value)` | Ghi tham chiếu mới |
| `getAndSet(value)` | Thay tham chiếu và trả tham chiếu cũ |
| `compareAndSet(expected, update)` | Chỉ cập nhật nếu tham chiếu hiện tại đúng bằng expected |
| `updateAndGet(function)` | Tính và công bố giá trị mới, trả giá trị mới |
| `getAndUpdate(function)` | Tính và công bố giá trị mới, trả giá trị cũ |
| `accumulateAndGet(value, function)` | Kết hợp giá trị hiện tại với một giá trị đầu vào |

`get()` và `set()` phù hợp khi chỉ cần đọc/ghi một tham chiếu. Khi cần điều kiện hóa việc cập nhật trên giá trị đã đọc, dùng CAS hoặc các hàm update nguyên tử.

## 3. compareAndSet: cập nhật có điều kiện

Chữ ký khái quát:

```java
boolean compareAndSet(V expectedValue, V newValue)
```

Phương thức so sánh tham chiếu hiện tại với `expectedValue`. Nếu chúng là cùng một tham chiếu, phép cập nhật sang `newValue` được thực hiện nguyên tử và trả về `true`; nếu không, tham chiếu không đổi và phương thức trả về `false`.

Điểm rất quan trọng: **AtomicReference so sánh identity của tham chiếu, không gọi `equals()` để so sánh nội dung object.**

```java
String expected = new String("ready");
String another = new String("ready");

AtomicReference<String> ref =
        new AtomicReference<String>(expected);

System.out.println(expected.equals(another)); // true
System.out.println(ref.compareAndSet(another, "done")); // false
System.out.println(ref.compareAndSet(expected, "done")); // true
```

Hai chuỗi có nội dung bằng nhau nhưng là hai object khác nhau. CAS yêu cầu đúng tham chiếu đã quan sát, vì vậy phép so sánh với `another` thất bại.

Nếu nghiệp vụ muốn so sánh theo giá trị, hãy đọc tham chiếu, kiểm tra nội dung, tạo trạng thái mới và CAS bằng chính tham chiếu đã đọc. Không thay CAS identity bằng `equals` rồi ghi riêng rẽ vì giữa lúc kiểm tra và ghi có thể có thread khác thay đổi state.

## 4. Vì sao đọc rồi set có thể mất cập nhật?

Giả sử một tham chiếu giữ trạng thái cấu hình và hai thread cùng thay đổi nó:

```java
Config current = configRef.get();
Config updated = current.withFeature("audit", true);
configRef.set(updated);
```

Nếu hai thread cùng đọc một object `current`, mỗi thread tạo ra một phiên bản mới dựa trên cùng trạng thái cũ. Thread ghi sau có thể ghi đè cập nhật của thread ghi trước.

Sơ đồ:

```text
Ban đầu: state S0

Thread A: get S0 -------- tạo S1 -------- set S1
Thread B:      get S0 -------- tạo S2 -------- set S2

Kết quả cuối: S2
Cập nhật tạo ra S1 có thể bị mất.
```

Dùng CAS để chỉ công bố phiên bản mới nếu trạng thái vẫn là phiên bản đã đọc:

```java
for (;;) {
    Config current = configRef.get();
    Config updated = current.withFeature("audit", true);

    if (configRef.compareAndSet(current, updated)) {
        break;
    }
    // Thread khác đã thay state; đọc lại và tính lại.
}
```

Nếu CAS thất bại, thread không được tiếp tục dùng kết quả dựa trên state cũ. Nó đọc state mới và tính lại.

## 5. CAS loop và cập nhật trạng thái bất biến

Một mẫu cập nhật tổng quát:

```java
public Config enableFeature(String feature) {
    for (;;) {
        Config current = configRef.get();
        Config updated = current.withFeature(feature, true);

        if (configRef.compareAndSet(current, updated)) {
            return updated;
        }
    }
}
```

CAS loop có ba bước:

1. Đọc tham chiếu hiện tại.
2. Tạo trạng thái kế tiếp dựa trên giá trị vừa đọc.
3. Thử thay thế tham chiếu nếu nó vẫn trỏ tới đúng object đã đọc.

Nếu một thread khác thắng trước, CAS trả `false`; vòng lặp thử lại với state mới. Cách này tránh ghi đè cập nhật đã được công bố bởi thread khác.

Mẫu này đặc biệt phù hợp với **immutable state**: thay vì sửa object hiện tại, tạo object mới chứa toàn bộ trạng thái mong muốn rồi thay một tham chiếu duy nhất.

Không đặt thao tác có side effect không thể lặp lại vào phần tính `updated`: CAS có thể thất bại và khiến vòng lặp chạy lại nhiều lần.

## 6. Ví dụ đầy đủ: công bố cấu hình bất biến

```java
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

final class Config {
    private final long version;
    private final Set<String> enabledFeatures;

    Config(long version, Set<String> enabledFeatures) {
        this.version = version;
        this.enabledFeatures = Collections.unmodifiableSet(
                new HashSet<String>(enabledFeatures));
    }

    long getVersion() {
        return version;
    }

    boolean isEnabled(String feature) {
        return enabledFeatures.contains(feature);
    }

    Config withFeature(String feature, boolean enabled) {
        Set<String> copy = new HashSet<String>(enabledFeatures);

        if (enabled) {
            copy.add(feature);
        } else {
            copy.remove(feature);
        }

        return new Config(version + 1, copy);
    }
}

public final class ConfigStore {
    private final AtomicReference<Config> current =
            new AtomicReference<Config>(
                    new Config(0, Collections.<String>emptySet()));

    public Config get() {
        return current.get();
    }

    public Config setFeature(String feature, boolean enabled) {
        for (;;) {
            Config oldConfig = current.get();
            Config newConfig = oldConfig.withFeature(feature, enabled);

            if (current.compareAndSet(oldConfig, newConfig)) {
                return newConfig;
            }
        }
    }
}
```

Mỗi phiên bản `Config` không thay đổi sau khi tạo. Writer tạo một bản mới và CAS tham chiếu; reader chỉ cần lấy một lần `current.get()` rồi sử dụng phiên bản đó mà không cần khóa để ngăn object bị sửa giữa chừng.

Trong ví dụ, tập feature được sao chép và bọc bằng `Collections.unmodifiableSet`; điều này tránh việc bên ngoài sửa cấu trúc tập hợp sau khi cấu hình đã công bố. Nếu phần tử bên trong tập hợp là object mutable, vẫn phải bảo vệ trạng thái của chính các object đó.

## 7. getAndSet: thay tham chiếu và nhận lại giá trị cũ

`getAndSet(newValue)` thực hiện một thao tác read-modify-write nguyên tử: thay giá trị hiện tại rồi trả về tham chiếu cũ.

```java
AtomicReference<Connection> connectionRef =
        new AtomicReference<Connection>(initialConnection);

Connection previous =
        connectionRef.getAndSet(replacementConnection);

closeIfOwned(previous);
```

Một số tình huống sử dụng:

- Thay thế một handler hoặc strategy.
- Hoán đổi snapshot cấu hình.
- Lấy quyền sở hữu một tham chiếu cũ để dọn dẹp.
- Đặt trạng thái về giá trị mới trong một bước nguyên tử.

Cần cẩn thận với vòng đời object. Sau khi `getAndSet` công bố tham chiếu mới, thread khác có thể bắt đầu sử dụng object mới. Việc đóng object cũ chỉ an toàn nếu giao thức ownership bảo đảm không còn thread nào đang sử dụng object đó; AtomicReference không tự quản lý reference counting hay resource lifecycle.

## 8. updateAndGet và getAndUpdate

Java 8 bổ sung các hàm cập nhật dựa trên một `UnaryOperator<V>`:

```java
AtomicReference<Integer> count =
        new AtomicReference<Integer>(0);

Integer newValue = count.updateAndGet(value -> value + 1);
Integer oldValue = count.getAndUpdate(value -> value + 1);
```

- `updateAndGet(f)` trả về giá trị mới sau cập nhật.
- `getAndUpdate(f)` trả về giá trị trước cập nhật.

Có thể dùng với state object:

```java
Config updated = configRef.updateAndGet(
        current -> current.withFeature("metrics", true));
```

Các phương thức này tiện hơn việc tự viết CAS loop, nhưng có một quy tắc quan trọng: hàm cập nhật có thể được gọi lại nếu tranh chấp khiến CAS thất bại. Vì vậy, hàm nên thuần (pure) hoặc ít nhất không có side effect không thể lặp lại.

Không gửi email, ghi database, tăng counter bên ngoài hoặc tạo resource chỉ một lần bên trong lambda update nếu việc retry có thể thực hiện side effect nhiều lần. Hãy tính state mới trong lambda; thực hiện side effect sau khi biết cập nhật đã thành công, với giao thức idempotency phù hợp.

## 9. accumulateAndGet: kết hợp state với một đầu vào

`accumulateAndGet(x, accumulator)` kết hợp giá trị hiện tại với một giá trị đầu vào và công bố kết quả:

```java
AtomicReference<String> latest =
        new AtomicReference<String>("");

String combined = latest.accumulateAndGet(
        "event-A",
        (current, incoming) ->
                current.isEmpty() ? incoming : current + "," + incoming);
```

`getAndAccumulate` tương tự nhưng trả giá trị cũ.

Với kiểu dữ liệu phức tạp, accumulator vẫn có thể được đánh giá lại khi có contention. Không đặt side effect vào accumulator. Nếu phép kết hợp không giao hoán hoặc thứ tự đầu vào có ý nghĩa, hãy xác định rõ rằng kết quả phụ thuộc thứ tự CAS thành công, không phải thứ tự thread bắt đầu gọi phương thức.

## 10. CAS so sánh identity, không so sánh equals

Đây là quy tắc cần nhớ khi làm việc với object:

```java
final class Token {
    final String value;

    Token(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Token)) {
            return false;
        }
        return value.equals(((Token) other).value);
    }
}

Token first = new Token("A");
Token second = new Token("A");

AtomicReference<Token> ref =
        new AtomicReference<Token>(first);

System.out.println(first.equals(second)); // true
System.out.println(ref.compareAndSet(second, new Token("B"))); // false
```

CAS dùng identity vì nó cần xác nhận tham chiếu chưa bị thay thế kể từ lúc thread đọc nó. Nếu chỉ dùng `equals`, một object khác có nội dung tương đương có thể khiến thread cập nhật dựa trên một phiên bản mà nó chưa thực sự quan sát.

Nếu trạng thái nghiệp vụ có equality theo giá trị, hãy biểu diễn phiên bản bằng object bất biến và dùng CAS trên tham chiếu cụ thể đã đọc.

## 11. AtomicReference không làm object bên trong tự thread-safe

AtomicReference bảo vệ thao tác thay đổi **tham chiếu được lưu trong ô atomic**. Nó không tự đồng bộ mọi field của object được tham chiếu.

Ví dụ không an toàn:

```java
final class MutableState {
    int counter;
}

AtomicReference<MutableState> ref =
        new AtomicReference<MutableState>(new MutableState());

ref.get().counter++; // Không nguyên tử chỉ vì ref là AtomicReference.
```

Hai thread có thể cùng đọc một object rồi tăng `counter`; phép tăng gồm đọc, cộng và ghi riêng rẽ nên có thể mất cập nhật.

Các cách thiết kế:

- Dùng object bất biến và thay toàn bộ tham chiếu bằng CAS.
- Dùng `AtomicInteger` hoặc atomic field phù hợp cho field cần cập nhật.
- Dùng lock/synchronized nếu invariant liên quan nhiều field hoặc nhiều thao tác.
- Dùng cấu trúc dữ liệu đồng thời chuyên biệt nếu bài toán là map, queue hoặc set.

AtomicReference phù hợp khi đơn vị nhất quán là một tham chiếu tới một phiên bản state, không phải khi cần tự động khóa object graph.

## 12. Memory visibility và Java Memory Model

Các thao tác atomic cung cấp memory effects được định nghĩa trong API và package concurrency. Đặc biệt, `get()`/`set()` của AtomicReference có semantics tương ứng truy cập volatile; các thao tác CAS có hiệu ứng bộ nhớ mạnh để công bố cập nhật nguyên tử.

Ví dụ:

```java
final class Settings {
    final String endpoint;
    final int timeoutMillis;

    Settings(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Settings> settingsRef =
        new AtomicReference<Settings>();

// Thread cấu hình
Settings settings = new Settings("https://service", 1500);
settingsRef.set(settings);

// Thread sử dụng
Settings observed = settingsRef.get();
if (observed != null) {
    call(observed.endpoint, observed.timeoutMillis);
}
```

Khi object được khởi tạo xong rồi công bố qua thao tác atomic, thread đọc tham chiếu qua atomic có thể quan sát trạng thái được công bố theo memory consistency guarantee. Các field `final` cũng giúp xây dựng object bất biến dễ reasoning hơn.

Tuy nhiên, nếu sau khi công bố một thread tiếp tục sửa mutable field mà không có đồng bộ, thao tác atomic trên tham chiếu không tự làm những lần sửa field đó an toàn. Cần một giao thức đồng bộ riêng cho mọi mutation sau publication.

## 13. Vấn đề ABA

CAS kiểm tra tham chiếu hiện tại có còn đúng bằng tham chiếu đã đọc không. Điều này dẫn tới một vấn đề gọi là **ABA**:

1. Thread A đọc tham chiếu A.
2. Thread B thay A thành B.
3. Thread B lại thay B về đúng tham chiếu A.
4. Thread A thực hiện CAS với expected A; CAS thành công vì tham chiếu hiện tại lại là A.

Thread A không nhận biết trạng thái đã đi qua B. Nếu logic chỉ quan tâm giá trị tham chiếu hiện tại, điều này có thể chấp nhận. Nhưng nếu cần phát hiện mọi lần thay đổi hoặc một chuỗi chuyển trạng thái trung gian quan trọng, ABA có thể làm CAS thành công dựa trên giả định cũ.

Sơ đồ:

```text
Thread A: read A ---------------------- CAS(A -> C)
                         |
Thread B:                A -> B -> A
                         |
Kết quả: CAS của A có thể thành công,
dù state đã thay đổi rồi quay về A.
```

ABA thường được nhắc tới trong thuật toán stack/queue lock-free và state machine dùng CAS. Không phải mọi ứng dụng AtomicReference đều cần xử lý ABA; chỉ cần khi tính đúng đắn phụ thuộc vào việc tham chiếu chưa từng thay đổi giữa hai lần quan sát.

## 14. AtomicStampedReference: ghép tham chiếu với version stamp

`AtomicStampedReference<V>` lưu một cặp tham chiếu và stamp nguyên. CAS chỉ thành công nếu cả reference lẫn stamp đều khớp.

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> ref =
        new AtomicStampedReference<String>(initial, 0);

int[] stampHolder = new int[1];
String observed = ref.get(stampHolder);
int observedStamp = stampHolder[0];

boolean changed = ref.compareAndSet(
        observed,
        "B",
        observedStamp,
        observedStamp + 1);
```

Nếu tham chiếu đi A → B → A nhưng stamp tăng qua từng lần chuyển, thread đang giữ stamp cũ sẽ không CAS thành công dù tham chiếu quay lại A.

Stamp là số nguyên 32-bit; nếu hệ thống tăng stamp đủ nhiều để quay vòng, vẫn có khả năng tái xuất hiện cùng cặp reference/stamp. Với hầu hết ứng dụng, wrap-around không thực tế trong khoảng đời một thao tác, nhưng thiết kế cần biết giới hạn này.

## 15. AtomicMarkableReference: gắn một cờ với tham chiếu

`AtomicMarkableReference<V>` lưu cặp tham chiếu và một boolean mark. Nó hữu ích khi trạng thái cần một cờ đánh dấu đơn giản, ví dụ node đã được đánh dấu xóa hay chưa.

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

Node initialNode = new Node();
AtomicMarkableReference<Node> ref =
        new AtomicMarkableReference<Node>(initialNode, false);

boolean[] markHolder = new boolean[1];
Node observed = ref.get(markHolder);

boolean marked = ref.compareAndSet(
        observed,
        observed,
        false,
        true);
```

Khác với stamp có thể mang version, mark chỉ có hai trạng thái. Nó giúp phân biệt tham chiếu cùng identity nhưng trạng thái đánh dấu khác nhau. Nếu cần phát hiện nhiều lần thay đổi liên tiếp, stamp thường phù hợp hơn.

## 16. compareAndSet với null và cài đặt một lần

AtomicReference có thể chứa `null`. Một mẫu phổ biến là chỉ cho phép một thread cài giá trị đầu tiên:

```java
AtomicReference<Service> serviceRef =
        new AtomicReference<Service>();

Service candidate = createService();

if (!serviceRef.compareAndSet(null, candidate)) {
    candidate.close();
}

Service service = serviceRef.get();
```

CAS đảm bảo chỉ một thread có thể thay `null` bằng candidate đầu tiên. Các thread thua cuộc cần xử lý candidate mà chúng đã tạo nhưng không công bố, ví dụ giải phóng resource.

Nếu tạo candidate có chi phí cao hoặc side effect, cân nhắc cơ chế lazy initialization khác. AtomicReference chỉ giải quyết việc công bố một tham chiếu thắng cuộc; nó không tự dọn các candidate thua.

## 17. AtomicReference so với volatile, synchronized và ConcurrentHashMap

| Cơ chế | Bảo đảm chính | Khi nên dùng |
|---|---|---|
| `volatile T` | Visibility và thứ tự truy cập cho một biến tham chiếu; đọc/ghi đơn lẻ | Chỉ cần công bố/thay tham chiếu, không cần CAS có điều kiện |
| `AtomicReference<T>` | Atomic get/set, CAS và update trên một tham chiếu | Cần cập nhật có điều kiện hoặc read-modify-write nguyên tử |
| `synchronized` / Lock | Bảo vệ vùng tới hạn, có thể duy trì invariant nhiều biến/thao tác | Cần phối hợp nhiều field hoặc nhiều bước |
| `ConcurrentHashMap` | Các thao tác map đồng thời và atomic theo key qua API phù hợp | Dữ liệu dạng key-value được truy cập đồng thời |

Không nên thay mọi lock bằng AtomicReference. CAS loop có thể retry nhiều lần khi contention cao; lock có thể đơn giản hơn nếu cần cập nhật nhiều biến như một đơn vị nhất quán.

Tương tự, `volatile` không thay thế CAS cho mẫu “chỉ cập nhật nếu giá trị vẫn là giá trị tôi đã đọc”. `volatile` bảo đảm visibility nhưng chuỗi đọc-kiểm tra-ghi vẫn không phải một thao tác nguyên tử.

## 18. Một AtomicReference không tạo transaction cho nhiều tham chiếu

Nếu một nghiệp vụ phải cập nhật hai AtomicReference cùng lúc, mỗi CAS chỉ nguyên tử trên một ô riêng. Thread khác có thể quan sát trạng thái mới của ô thứ nhất và trạng thái cũ của ô thứ hai.

Ví dụ:

```java
AtomicReference<Account> fromRef = new AtomicReference<Account>();
AtomicReference<Account> toRef = new AtomicReference<Account>();

// Cập nhật hai ô riêng rẽ không phải một transaction chung.
fromRef.set(updatedFrom);
toRef.set(updatedTo);
```

Nếu cần công bố một trạng thái gồm nhiều thành phần cùng lúc, gom chúng vào một object bất biến:

```java
final class TransferState {
    final Account from;
    final Account to;

    TransferState(Account from, Account to) {
        this.from = from;
        this.to = to;
    }
}

AtomicReference<TransferState> stateRef =
        new AtomicReference<TransferState>(initialState);
```

Sau đó CAS một tham chiếu tới toàn bộ snapshot. Nếu invariant trải rộng qua external database, resource hoặc nhiều hệ thống, AtomicReference trong bộ nhớ không thay thế transaction phân tán hay transaction của database.

## 19. Hiệu năng và contention

CAS không có nghĩa mọi update đều thành công ngay lần đầu. Khi nhiều thread cùng cập nhật một AtomicReference:

- Nhiều thread có thể cùng đọc một phiên bản.
- Chỉ một thread CAS thành công với expected reference đó.
- Những thread thua cuộc phải đọc lại và tính lại.
- Chi phí retry tăng khi contention cao.

Một số nguyên tắc:

- Giữ hàm tính state mới ngắn và không có side effect.
- Không thực hiện I/O trong CAS loop.
- Đo contention và số lần retry trước khi tối ưu.
- Nếu state gồm nhiều biến, cân nhắc lock để đơn giản hóa invariant.
- Nếu cần bộ đếm số nguyên dưới contention cao, xem xét `LongAdder` thay vì đặt mọi thread tranh một AtomicReference chứa số.

AtomicReference cung cấp atomicity theo hợp đồng API; không nên suy diễn rằng thuật toán dùng nó luôn wait-free hoặc luôn nhanh hơn synchronized. Hiệu năng phụ thuộc workload, JVM, phần cứng và mức tranh chấp.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ CAS dùng equals | CAS thất bại với object khác identity dù equals true | So sánh theo đúng tham chiếu đã đọc |
| Đọc rồi set khi cần read-modify-write | Mất cập nhật giữa các thread | Dùng CAS loop hoặc updateAndGet |
| Sửa object bên trong rồi nghĩ AtomicReference bảo vệ field | Data race trên mutable state | Dùng immutable object, atomic field hoặc lock |
| Có side effect trong update lambda | Side effect có thể chạy nhiều lần khi retry | Giữ hàm thuần, thực hiện side effect sau commit |
| Bỏ qua CAS thất bại | Kết quả dựa trên state cũ bị bỏ hoặc ghi sai | Đọc lại và tính lại |
| Không xét ABA | CAS có thể thành công sau A → B → A | Dùng AtomicStampedReference khi cần version |
| Dùng nhiều AtomicReference cho một invariant | Thread khác thấy trạng thái nửa cũ nửa mới | Gom state vào một immutable holder |
| Tạo candidate có resource rồi CAS thất bại nhưng không cleanup | Rò rỉ resource | Dọn candidate thua cuộc |
| Dùng CAS loop cho contention rất cao mà không đo | Retry và CPU tăng | Benchmark, cân nhắc Lock hoặc cấu trúc khác |
| Dùng AtomicReference thay ConcurrentHashMap | Tự phải quản lý toàn bộ cập nhật map | Chọn collection đồng thời theo cấu trúc dữ liệu |

## 21. Bài thực hành

**Bối cảnh:** Một service công bố cấu hình runtime. Nhiều thread có thể yêu cầu bật/tắt feature; reader cần lấy một phiên bản cấu hình nhất quán mà không khóa trong lúc sử dụng.

### Bài A — Cài đặt CAS cơ bản

1. Tạo `AtomicReference<Config>` với cấu hình ban đầu.
2. Đọc tham chiếu bằng `get()`.
3. Dùng `compareAndSet` thay phiên bản mới.
4. Tạo hai thread cùng cập nhật từ một phiên bản và quan sát một CAS có thể thất bại.
5. Viết CAS loop để retry dựa trên state mới.

### Bài B — Kiểm tra identity và equals

1. Tạo hai object khác nhau nhưng `equals()` trả true.
2. Đặt object thứ nhất vào AtomicReference.
3. Dùng object thứ hai làm expected trong CAS.
4. Giải thích vì sao CAS thất bại.
5. Thay expected bằng chính tham chiếu đã đọc và kiểm tra kết quả.

### Bài C — Update function có retry

1. Dùng `updateAndGet` để thay đổi cấu hình.
2. Tăng contention bằng nhiều writer.
3. Đếm số lần lambda được gọi và số lần cập nhật thành công.
4. Đặt một side effect thử nghiệm trong lambda để quan sát nó có thể lặp.
5. Di chuyển side effect ra sau khi cập nhật thành công.

### Bài D — Minh họa ABA

1. Thread A đọc tham chiếu A.
2. Thread B đổi A → B → A.
3. Thread A CAS expected A.
4. Quan sát CAS có thể thành công.
5. Lặp lại bằng AtomicStampedReference và tăng stamp ở mỗi lần chuyển.

### Bài E — Snapshot bất biến

1. Tạo class Config với các field final.
2. Mỗi update tạo object Config mới thay vì sửa object cũ.
3. Công bố phiên bản mới bằng CAS.
4. Cho nhiều reader lấy một lần get rồi sử dụng snapshot.
5. Chứng minh một reader không thấy nửa cấu hình cũ/nửa cấu hình mới.

**Tiêu chí hoàn thành:** giải thích đúng CAS theo identity, viết được CAS loop, hiểu update lambda có thể retry, phân biệt tham chiếu atomic với object thread-safe, và biết khi nào cần xử lý ABA hoặc gom state vào immutable holder.

## 22. Ghi nhớ trọng tâm

- `AtomicReference<V>` quản lý một tham chiếu và cung cấp các thao tác đọc/ghi/cập nhật nguyên tử.
- `compareAndSet(expected, update)` so sánh identity của tham chiếu (`==`), không dùng `equals()`.
- CAS loop đọc state, tính state mới, rồi chỉ công bố nếu tham chiếu vẫn là phiên bản đã đọc.
- `getAndSet` thay tham chiếu nguyên tử và trả về giá trị cũ.
- `updateAndGet`, `getAndUpdate`, `accumulateAndGet` tiện lợi nhưng hàm cập nhật có thể được gọi lại khi contention; không đặt side effect không lặp được vào đó.
- AtomicReference cung cấp memory visibility cho tham chiếu và công bố state; nó không tự làm mutable object bên trong thread-safe.
- Immutable state giúp reader lấy một snapshot qua một lần get và tránh quan sát object bị sửa giữa chừng.
- ABA xảy ra khi tham chiếu đi A → B → A; dùng AtomicStampedReference hoặc AtomicMarkableReference nếu cần thêm metadata cho CAS.
- Nhiều AtomicReference riêng rẽ không tạo transaction chung; gom invariant vào một immutable holder nếu cần công bố đồng thời.
- Volatile đủ cho đọc/ghi tham chiếu đơn giản; AtomicReference cần thiết khi phải cập nhật có điều kiện; Lock phù hợp với invariant nhiều thao tác.
- CAS có thể retry dưới contention; không mặc định rằng nó luôn nhanh hơn lock hoặc luôn wait-free.

### Tài liệu tham khảo chuẩn

- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [Java SE API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html)
- [Java SE API — AtomicMarkableReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicMarkableReference.html)
- [Java SE API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [Java SE API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE API — java.util.concurrent.atomic package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
