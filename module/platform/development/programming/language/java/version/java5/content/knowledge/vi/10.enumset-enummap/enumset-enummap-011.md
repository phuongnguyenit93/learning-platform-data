# Chia sẻ `EnumSet` và `EnumMap` giữa các luồng một cách an toàn

`EnumSet<E>` và `EnumMap<K, V>` là hai cấu trúc dữ liệu chuyên dụng cho kiểu `enum`. `EnumSet` lưu một tập các hằng enum; `EnumMap` ánh xạ từng hằng enum sang một giá trị. Chúng gọn, dễ dùng và phù hợp với các tập trạng thái, quyền hạn, loại sự kiện hoặc cấu hình có số lựa chọn cố định. Tuy nhiên, **cả `EnumSet` lẫn `EnumMap` đều không tự bảo đảm an toàn khi nhiều luồng đồng thời thay đổi cùng một đối tượng**.

Trong chương **EnumSet và EnumMap** của module `JAVA_VERSION_JAVA5`, bài học này tập trung vào những cách chia sẻ dữ liệu vẫn có ý nghĩa trong Java hiện đại: **khởi tạo một lần rồi công bố an toàn, đồng bộ hóa truy cập, sử dụng bản chụp bất biến và cập nhật nguyên tử**. Các cách này dựa trên Java Collections, `java.util.concurrent` và các nguyên tắc Java Memory Model, đều còn áp dụng hiện nay.

## 1. Vì sao cần quan tâm đến an toàn luồng?

Xét tập tính năng được chia sẻ giữa các request:

```java
enum Feature {
    SEARCH, DOWNLOAD, EXPORT, ADMIN
}

EnumSet<Feature> enabled = EnumSet.of(Feature.SEARCH);
```

Nếu một luồng gọi `enabled.add(Feature.EXPORT)` trong lúc luồng khác gọi `enabled.remove(Feature.SEARCH)` hoặc duyệt tập này, các thao tác có thể xen kẽ nhau mà không có cơ chế phối hợp. Với `EnumMap`, tình huống tương tự xuất hiện khi một luồng thay đổi giá trị còn luồng khác đọc hoặc lặp qua các entry.

Có **ba yêu cầu khác nhau** cần phân biệt:

1. **An toàn khi cập nhật:** tránh data race và trạng thái bị mất hoặc sai do thao tác đồng thời.
2. **Công bố an toàn:** bảo đảm luồng khác nhìn thấy đối tượng đã khởi tạo đầy đủ và các bản cập nhật được công bố hợp lệ theo Java Memory Model.
3. **Tính nhất quán của một chuỗi thao tác:** ví dụ "nếu đã có quyền READ thì thêm quyền EXPORT" hoặc "đọc rồi tăng bộ đếm" cần xét như **một giao dịch logic**, không chỉ đồng bộ hóa từng lệnh đơn lẻ.

Ví dụ phép tăng sau đây **không an toàn** khi dùng chung một `EnumMap` mà không đồng bộ:

```java
enum EventType {
    LOGIN, LOGOUT
}

EnumMap<EventType, Integer> counts = new EnumMap<>(EventType.class);
counts.put(EventType.LOGIN, 0);

// Hai luồng cùng thực hiện:
int oldValue = counts.get(EventType.LOGIN);
counts.put(EventType.LOGIN, oldValue + 1);
```

Hai luồng có thể đều đọc `0` và đều ghi `1`, dù đáng lẽ kết quả sau hai lần tăng là `2`. Đây là lỗi **lost update**. Sự cố không được giải quyết bằng cách chọn enum làm khóa; `EnumMap` chỉ tối ưu cho kiểu khóa đó, chứ không trở thành concurrent map.

### Hành vi iterator không phải cơ chế đồng bộ

Iterator của `EnumSet` và `EnumMap` có tính chất *weakly consistent*: chúng không ném `ConcurrentModificationException` để báo sửa đổi đồng thời và có thể phản ánh hoặc bỏ qua những thay đổi trong lúc duyệt. Điều này **không có nghĩa** toàn bộ các thao tác đồng thời trên chúng an toàn, cũng không bảo đảm iterator nhìn thấy một ảnh chụp nhất quán. Muốn có kết quả xác định, hãy chọn một chiến lược đồng bộ hóa hoặc snapshot rõ ràng.

## 2. Chọn chiến lược theo cách sử dụng

| Tình huống | Cách làm phù hợp | Điểm cần nhớ |
| --- | --- | --- |
| Mỗi luồng có tập/bản đồ riêng | Tạo `EnumSet`/`EnumMap` cục bộ | Không cần chia sẻ hoặc khóa |
| Tạo một lần, nhiều luồng chỉ đọc | Bản sao riêng + `Collections.unmodifiableSet/Map` + công bố an toàn | Không được giữ tham chiếu có thể sửa tới dữ liệu bên trong |
| Đọc và ghi chung, số thao tác vừa phải | `Collections.synchronizedSet/Map` | Phải khóa ngoài cho thao tác gồm nhiều bước và khi duyệt |
| Nhiều luồng đọc, ít lần cập nhật cấu hình | Snapshot bất biến + `AtomicReference` | Mỗi lần ghi tạo bản sao, cập nhật nguyên tử bằng CAS |
| Cập nhật nhiều, cần thao tác theo khóa đồng thời | `ConcurrentHashMap` hoặc cấu trúc concurrent phù hợp | Không còn đặc tính lưu trữ và thứ tự duyệt chuyên dụng của `EnumMap` |
| Hai cấu trúc phải thay đổi như một đơn vị | Một khóa chung bảo vệ cả hai, hoặc một snapshot chung | Không thể bảo đảm bất biến liên cấu trúc bằng hai khóa độc lập |

Chiến lược nên dựa vào **tần suất đọc/ghi** và mức nhất quán nghiệp vụ yêu cầu. Việc một collection chứa enum không thay thế cho quyết định thiết kế về đồng thời.

## 3. Trường hợp chỉ đọc: tạo bản sao, bọc bất biến và công bố an toàn

Đây là trường hợp đơn giản nhất. Nếu danh sách quyền hoặc bảng cấu hình cố định sau khi khởi tạo, hãy xây dựng chúng ở một nơi, không để lộ collection gốc có thể sửa và chia sẻ dưới dạng dữ liệu chỉ đọc.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

public final class FeatureCatalog {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT, ADMIN
    }

    private static final Set<Feature> DEFAULT_FEATURES =
        Collections.unmodifiableSet(
            EnumSet.of(Feature.SEARCH, Feature.DOWNLOAD)
        );

    private static final Map<Feature, Integer> DEFAULT_LIMITS;

    static {
        EnumMap<Feature, Integer> limits = new EnumMap<>(Feature.class);
        limits.put(Feature.SEARCH, 100);
        limits.put(Feature.DOWNLOAD, 10);
        DEFAULT_LIMITS = Collections.unmodifiableMap(limits);
    }

    private FeatureCatalog() {
    }

    public static boolean enabled(Feature feature) {
        return DEFAULT_FEATURES.contains(feature);
    }

    public static int dailyLimit(Feature feature) {
        return DEFAULT_LIMITS.getOrDefault(feature, 0);
    }
}
```

Các trường `static final` được khởi tạo trong quá trình khởi tạo lớp; cơ chế khởi tạo lớp của Java bảo đảm công bố an toàn các giá trị đã thiết lập. Không có mã nào sau đó thay đổi các collection gốc. Vì vậy, nhiều luồng có thể gọi `enabled` và `dailyLimit` đồng thời mà không cần khóa bổ sung.

**Phân biệt quan trọng:** `Collections.unmodifiableSet` và `Collections.unmodifiableMap` tạo **view không cho sửa qua view đó**, không đóng băng đối tượng gốc. Nếu mã khác vẫn giữ `EnumSet` hoặc `EnumMap` ban đầu và sửa chúng, view có thể thay đổi theo. Trong ví dụ trên, các đối tượng gốc chỉ tồn tại trong quá trình khởi tạo và không bị lộ ra ngoài. Nếu nhận một tập/bản đồ từ bên ngoài, hãy sao chép trước khi bọc:

```java
EnumSet<FeatureCatalog.Feature> external = EnumSet.of(
    FeatureCatalog.Feature.SEARCH
);

Set<FeatureCatalog.Feature> snapshot =
    Collections.unmodifiableSet(EnumSet.copyOf(external));

external.add(FeatureCatalog.Feature.EXPORT);
System.out.println(snapshot); // [SEARCH]
```

Với `EnumMap`, tạo `new EnumMap<>(KeyType.class)`, sau đó `putAll(source)` trước khi bọc. Cách làm này xử lý được cả bản đồ nguồn rỗng.

Nếu giá trị của `EnumMap<K, V>` là **đối tượng có thể thay đổi**, bản sao bản đồ chỉ sao chép các tham chiếu tới giá trị, không biến các đối tượng giá trị thành bất biến. Để chia sẻ chỉ đọc thực sự, dùng giá trị bất biến (ví dụ `String`, `Integer`, record chứa dữ liệu bất biến), hoặc tạo bản sao thích hợp cho từng giá trị.

## 4. Trường hợp có thay đổi: `Collections.synchronizedSet`

Nếu cần một `EnumSet` có thể cấp hoặc thu hồi quyền từ nhiều luồng, có thể bọc nó bằng `Collections.synchronizedSet`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class SharedPermissions {
    public enum Permission {
        READ, WRITE, EXPORT, ADMIN
    }

    private final Set<Permission> granted =
        Collections.synchronizedSet(
            EnumSet.noneOf(Permission.class)
        );

    public void grant(Permission permission) {
        granted.add(Objects.requireNonNull(permission));
    }

    public void revoke(Permission permission) {
        granted.remove(permission);
    }

    public boolean has(Permission permission) {
        return granted.contains(permission);
    }

    public boolean hasBoth(Permission first, Permission second) {
        synchronized (granted) {
            return granted.contains(first) && granted.contains(second);
        }
    }

    public Set<Permission> snapshot() {
        synchronized (granted) {
            EnumSet<Permission> copy =
                EnumSet.noneOf(Permission.class);
            copy.addAll(granted);
            return Collections.unmodifiableSet(copy);
        }
    }
}
```

Những gì được bảo đảm:

- Mỗi lời gọi đơn như `granted.add(...)` hoặc `granted.contains(...)` thực hiện dưới khóa của wrapper.
- `hasBoth(...)` khóa toàn bộ hai lần kiểm tra để có **một kết quả nhất quán tại thời điểm giữ khóa**.
- `snapshot()` sao chép dữ liệu trong lúc giữ khóa, rồi trả về một tập không thể chỉnh sửa qua tham chiếu trả về. Các cập nhật sau đó không thay đổi snapshot.

Vì trường có kiểu `Set<Permission>`, không thể áp dụng `EnumSet.copyOf(granted)` một cách tùy tiện khi wrapper đang rỗng: overload nhận `Collection` không suy ra được kiểu enum từ collection rỗng và có thể ném `IllegalArgumentException`. Mẫu `EnumSet.noneOf(Permission.class)` rồi `addAll(granted)` tránh lỗi đó.

### Duyệt phần tử cũng phải giữ khóa

Nếu cần thực hiện thao tác trên một view đang thay đổi, việc tạo iterator hoặc dùng `for-each` tự nó **không khóa toàn bộ vòng lặp**. Với wrapper đồng bộ, phải đồng bộ thủ công trên chính wrapper:

```java
// Ví dụ đặt bên trong SharedPermissions:
public void printGranted() {
    synchronized (granted) {
        for (Permission permission : granted) {
            System.out.println(permission);
        }
    }
}
```

Không nên thực hiện các tác vụ chậm như truy vấn mạng, I/O lâu hoặc gọi mã bên ngoài không kiểm soát khi đang giữ khóa. Nếu cần xử lý phức tạp, hãy gọi `snapshot()` để lấy bản sao nhất quán rồi xử lý bản sao **bên ngoài khóa**.

## 5. `Collections.synchronizedMap` cho `EnumMap`

Tương tự, có thể bảo vệ `EnumMap` bằng wrapper đồng bộ. Điểm dễ sai nhất là ghép hai lời gọi riêng lẻ thành một phép cập nhật kiểu **đọc rồi ghi**.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

public final class SharedEventCounts {
    public enum EventType {
        LOGIN, LOGOUT, PURCHASE
    }

    private final Map<EventType, Integer> counts =
        Collections.synchronizedMap(
            new EnumMap<>(EventType.class)
        );

    public void record(EventType event) {
        Objects.requireNonNull(event);

        synchronized (counts) {
            int oldCount = counts.getOrDefault(event, 0);
            counts.put(event, oldCount + 1);
        }
    }

    public int count(EventType event) {
        return counts.getOrDefault(event, 0);
    }

    public Map<EventType, Integer> snapshot() {
        synchronized (counts) {
            EnumMap<EventType, Integer> copy =
                new EnumMap<>(EventType.class);
            copy.putAll(counts);
            return Collections.unmodifiableMap(copy);
        }
    }
}
```

Nếu viết `counts.put(event, counts.getOrDefault(event, 0) + 1)` mà không có khối `synchronized`, hai lời gọi `getOrDefault` và `put` được khóa **riêng từng lần**, nhưng toàn bộ phép tăng không nguyên tử: luồng khác có thể chen vào giữa. Khối `synchronized (counts)` ngăn lỗi lost update trong ví dụ.

Khi cần duyệt `entrySet()`, cũng phải giữ khóa trên **đối tượng map wrapper** trong suốt vòng lặp:

```java
// Ví dụ đặt bên trong SharedEventCounts:
public void printAll() {
    synchronized (counts) {
        for (Map.Entry<EventType, Integer> entry
                : counts.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
```

Trong `SharedEventCounts`, giá trị là `Integer` bất biến nên snapshot của map đủ để chia sẻ an toàn. Nếu giá trị là một đối tượng có trạng thái thay đổi, phải xem xét thêm việc đồng bộ hóa hoặc sao chép đối tượng giá trị.

### Một bất biến liên quan nhiều collection cần chung một khóa

Giả sử hệ thống quy định "chỉ tính hạn mức cho tính năng đang được bật" và lưu trạng thái bằng cả `EnumSet` lẫn `EnumMap`. Hai wrapper đồng bộ riêng biệt **không bảo đảm** việc cập nhật hai cấu trúc là nguyên tử như một đơn vị. Khi cần đọc và sửa cả hai theo cùng quy tắc, dùng **một khóa chung**:

```java
import java.util.EnumMap;
import java.util.EnumSet;

final class FeaturePolicy {
    enum Feature {
        SEARCH, EXPORT
    }

    private final Object lock = new Object();
    private final EnumSet<Feature> enabled =
        EnumSet.noneOf(Feature.class);
    private final EnumMap<Feature, Integer> limits =
        new EnumMap<>(Feature.class);

    public void enableWithLimit(Feature feature, int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be >= 0");
        }
        synchronized (lock) {
            enabled.add(feature);
            limits.put(feature, limit);
        }
    }

    public boolean canUse(Feature feature) {
        synchronized (lock) {
            return enabled.contains(feature)
                && limits.getOrDefault(feature, 0) > 0;
        }
    }
}
```

Mọi đường truy cập tới `enabled` và `limits` trong lớp này phải tuân thủ cùng quy ước khóa; nếu thêm phương thức truy cập mới mà bỏ khóa, bất biến có thể bị phá vỡ.

## 6. Đọc nhiều, ghi ít: snapshot bất biến qua `AtomicReference`

`Collections.synchronizedSet/Map` phù hợp khi mỗi thao tác có thể chấp nhận việc chờ khóa. Nhưng nếu dữ liệu là **cấu hình đọc thường xuyên, cập nhật hiếm**, có thể dùng mô hình **copy-on-write**:

1. Người đọc lấy một snapshot bất biến đã công bố và dùng nó mà không cần khóa.
2. Người ghi tạo **bản sao mới**, chỉnh sửa bản sao.
3. Người ghi thay thế tham chiếu đang công bố bằng một thao tác nguyên tử.

Ví dụ quản lý các tính năng đang bật bằng `AtomicReference<Set<Feature>>`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.atomic.AtomicReference;

public final class FeatureSnapshotStore {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT
    }

    private final AtomicReference<Set<Feature>> current =
        new AtomicReference<>(
            Collections.unmodifiableSet(
                EnumSet.noneOf(Feature.class)
            )
        );

    public Set<Feature> snapshot() {
        return current.get();
    }

    public void enable(Feature feature) {
        Objects.requireNonNull(feature);

        current.updateAndGet(oldSnapshot -> {
            EnumSet<Feature> next = EnumSet.noneOf(Feature.class);
            next.addAll(oldSnapshot);
            next.add(feature);
            return Collections.unmodifiableSet(next);
        });
    }

    public void disable(Feature feature) {
        Objects.requireNonNull(feature);

        current.updateAndGet(oldSnapshot -> {
            EnumSet<Feature> next = EnumSet.noneOf(Feature.class);
            next.addAll(oldSnapshot);
            next.remove(feature);
            return Collections.unmodifiableSet(next);
        });
    }

    public boolean isEnabled(Feature feature) {
        return current.get().contains(feature);
    }
}
```

Điểm mạnh của cách này là mỗi lời gọi `snapshot()` trả về **một phiên bản nhất quán**, ngay cả khi luồng khác đang cập nhật. Nếu hai thao tác `enable` chạy đồng thời cho hai hằng khác nhau, `updateAndGet` sử dụng compare-and-set (CAS) để thử lại khi có xung đột, nhờ đó tránh làm mất một thay đổi.

**Lưu ý:** lambda truyền vào `updateAndGet` **có thể được gọi lại nhiều lần** khi có cạnh tranh. Lambda chỉ nên dựng snapshot mới từ tham số nhận được; không gửi thông báo, ghi cơ sở dữ liệu hay thực hiện tác dụng phụ bên ngoài trong lambda. Không được thay đổi một snapshot đã công bố.

`AtomicReference.updateAndGet` được bổ sung từ Java 8 và vẫn được sử dụng trong Java hiện đại. Sự thay thế tham chiếu bảo đảm khả năng nhìn thấy dữ liệu theo Java Memory Model; người đọc không cần thêm `synchronized` cho snapshot đã được xây dựng đúng cách.

### Áp dụng cùng nguyên tắc với `EnumMap`

Khi lưu bảng hạn mức mà giá trị là `Integer` bất biến, có thể dùng một snapshot `Map`:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public final class LimitSnapshotStore {
    public enum Feature {
        SEARCH, DOWNLOAD, EXPORT
    }

    private final AtomicReference<Map<Feature, Integer>> current =
        new AtomicReference<>(
            Collections.unmodifiableMap(
                new EnumMap<>(Feature.class)
            )
        );

    public int getLimit(Feature feature) {
        return current.get().getOrDefault(feature, 0);
    }

    public Map<Feature, Integer> snapshot() {
        return current.get();
    }

    public void setLimit(Feature feature, int newLimit) {
        if (newLimit < 0) {
            throw new IllegalArgumentException("newLimit must be >= 0");
        }

        current.updateAndGet(oldSnapshot -> {
            EnumMap<Feature, Integer> next =
                new EnumMap<>(Feature.class);
            next.putAll(oldSnapshot);
            next.put(feature, newLimit);
            return Collections.unmodifiableMap(next);
        });
    }
}
```

Việc tạo `new EnumMap<>(Feature.class)` rồi `putAll` xử lý tốt cả map nguồn rỗng. Dùng constructor `new EnumMap<>(Map)` với map nguồn rỗng không phải `EnumMap` có thể gây `IllegalArgumentException` vì không suy ra được kiểu khóa enum.

Snapshot hữu ích khi yêu cầu gồm **nhiều lần đọc trên cùng một phiên bản**: gọi `Map<Feature, Integer> snapshot = store.snapshot()` đúng một lần, rồi đọc các trường cần thiết từ biến `snapshot`. Nếu gọi `getLimit` nhiều lần độc lập trong lúc có cập nhật, mỗi lần có thể đọc một phiên bản khác.

## 7. Khi ghi nhiều: cân nhắc `ConcurrentHashMap`

Snapshot copy-on-write phải sao chép tập hoặc bảng mỗi lần cập nhật. Nếu có rất nhiều luồng thường xuyên tăng bộ đếm, cơ chế sao chép có thể gây chi phí cấp phát và cạnh tranh CAS. Khi đó, một `ConcurrentHashMap<EnumKey, Value>` thường phù hợp hơn `EnumMap` dùng chung.

Ví dụ đếm số sự kiện theo enum:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

public final class ConcurrentEventCounter {
    public enum EventType {
        LOGIN, LOGOUT, PURCHASE
    }

    private final ConcurrentHashMap<EventType, LongAdder> counts =
        new ConcurrentHashMap<>();

    public void record(EventType event) {
        counts.computeIfAbsent(event, ignored -> new LongAdder())
              .increment();
    }

    public long count(EventType event) {
        LongAdder counter = counts.get(event);
        return counter == null ? 0L : counter.sum();
    }
}
```

`LongAdder` hỗ trợ tăng đếm với mức tranh chấp cao, nhưng `sum()` **không phải một ảnh chụp nguyên tử** khi các luồng khác vẫn đang tăng. Đây là lựa chọn hợp lý cho thống kê hoặc metric gần thời gian thực; nếu cần đảm bảo thứ tự nguyên tử chính xác cho một phép cập nhật theo khóa, có thể dùng `ConcurrentHashMap.merge` hoặc `compute` với giá trị bất biến.

Ví dụ tăng chính xác theo từng khóa:

```java
ConcurrentHashMap<EventType, Integer> exactCounts =
    new ConcurrentHashMap<>();

exactCounts.merge(EventType.LOGIN, 1, Integer::sum);
```

`merge` thực hiện cập nhật nguyên tử cho khóa tương ứng; tuy vậy, nếu cần ảnh chụp **nhất quán trên tất cả các khóa cùng lúc** trong lúc các luồng vẫn đang ghi, việc duyệt `ConcurrentHashMap` đơn thuần không tạo ra một giao dịch toàn bản đồ.

`ConcurrentHashMap` không giữ cam kết về thứ tự duyệt theo thứ tự khai báo enum như `EnumMap`, và không tối ưu biểu diễn bộ khóa enum như `EnumMap`. Chọn nó vì nhu cầu cập nhật đồng thời, không chỉ vì "muốn an toàn" trong mọi trường hợp.

Với tập enum cần đồng thời thêm/xóa liên tục, có thể xem xét `ConcurrentHashMap.newKeySet()` để có tập khóa concurrent; đổi lại, tập này không có cách biểu diễn chuyên biệt và thứ tự duyệt của `EnumSet`.

## 8. Công bố an toàn và giới hạn của `volatile`

Java Memory Model quy định cách các luồng nhìn thấy việc ghi vào bộ nhớ. Một đối tượng chỉ đọc vẫn cần được **công bố an toàn**. Các cách phổ biến gồm:

- Khởi tạo một snapshot bất biến trong trường `static final` ở quá trình khởi tạo lớp.
- Khởi tạo dữ liệu đầy đủ trong constructor, không để `this` thoát ra khi chưa khởi tạo xong, rồi công bố qua cơ chế phù hợp, chẳng hạn trường `final` của đối tượng được sử dụng đúng cách.
- Công bố snapshot bằng trường `volatile` hoặc `AtomicReference`.
- Ghi/đọc dưới cùng một khóa `synchronized`.

**`volatile` chỉ bảo đảm khả năng nhìn thấy các lần gán tham chiếu, không làm cho mọi thao tác trên đối tượng được tham chiếu trở thành nguyên tử.** Ví dụ dưới đây vẫn có vấn đề:

```java
// Không an toàn:
private volatile EnumSet<Feature> shared =
    EnumSet.noneOf(Feature.class);

public void enable(Feature feature) {
    shared.add(feature); // Đang sửa nội dung tập hiện có!
}
```

Ở đây `shared` là một tham chiếu `volatile` nhưng `add` vẫn thay đổi một đối tượng `EnumSet` có thể bị nhiều luồng truy cập. Nếu thay hẳn snapshot bằng `volatile` mà nhiều luồng cùng thực hiện "đọc, sao chép, ghi", các cập nhật cũng có thể **ghi đè nhau**. Muốn tránh lost update khi nhiều người ghi, dùng khóa hoặc cập nhật CAS như `AtomicReference.updateAndGet`.

## 9. Những lỗi thường gặp khi chia sẻ `EnumSet` và `EnumMap`

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chia sẻ `EnumSet`/`EnumMap` thô rồi vừa đọc vừa sửa | Data race, kết quả khó đoán | Đồng bộ hoặc snapshot |
| Cho rằng iterator không ném lỗi nghĩa là an toàn | Kết quả duyệt có thể thiếu/thừa thay đổi | Khóa vòng lặp hoặc duyệt snapshot |
| Bọc `synchronizedMap` nhưng dùng `get` rồi `put` ngoài khóa | Mất lần cập nhật | Khóa toàn bộ thao tác hoặc dùng map concurrent |
| Duyệt `entrySet`/`keySet` của wrapper không giữ khóa | Không có ảnh chụp ổn định | `synchronized(wrapper)` khi duyệt |
| Trả ra view `unmodifiable` của collection gốc còn được sửa | View có thể thay đổi bất ngờ | Sao chép riêng trước khi bọc |
| Dùng `EnumSet.copyOf` với wrapper đang rỗng | `IllegalArgumentException` do không biết kiểu enum | `noneOf(EnumType.class)` rồi `addAll` |
| Lưu đối tượng giá trị có thể sửa trong map được coi là bất biến | Trạng thái giá trị vẫn bị thay đổi | Giá trị bất biến hoặc sao chép sâu phù hợp |
| Tưởng `volatile EnumSet` làm `add/remove` an toàn | Chỉ tham chiếu có quy tắc visibility | Thay cả snapshot hoặc khóa sửa đổi |
| Dùng hai khóa cho dữ liệu có bất biến chung | Đọc được trạng thái lệch giữa hai cấu trúc | Một khóa chung hoặc snapshot chứa cả hai |

### Tránh lộ tham chiếu tới đối tượng có thể sửa

Nếu một lớp có trường `private final EnumSet<Permission>` nhưng getter trả trực tiếp trường đó, người gọi vẫn có thể sửa nó. `private` và `final` không khiến nội dung của collection trở nên bất biến. Tương tự, trả trực tiếp `values()` hay `entrySet()` từ một `EnumMap` đang thay đổi có thể làm người dùng phụ thuộc vào view sống của map.

Ưu tiên API thể hiện rõ ý định: `hasPermission(...)`, `grant(...)`, `revoke(...)`, `snapshot()`, `getLimit(...)`. Những phương thức này giúp lớp sở hữu collection kiểm soát việc khóa, công bố và kiểm tra bất biến.

## 10. Bài thực hành kiểm tra tư duy đồng thời

**Bài 1 — Phân tích lỗi:** một lớp có:

```java
private final Map<EventType, Integer> counts =
    Collections.synchronizedMap(
        new EnumMap<>(EventType.class)
    );

void record(EventType type) {
    int value = counts.getOrDefault(type, 0);
    counts.put(type, value + 1);
}
```

Câu hỏi: khi hai luồng cùng gọi `record(LOGIN)`, liệu kết quả có chắc chắn tăng đúng hai lần? **Đáp án: không.** Mỗi lời gọi `getOrDefault` và `put` được đồng bộ riêng, nhưng phép đọc–tăng–ghi chưa phải một thao tác nguyên tử. Bao toàn bộ thân hàm bằng `synchronized (counts)` hoặc chọn một map concurrent với phép cập nhật nguyên tử.

**Bài 2 — Kiểm tra snapshot:** chương trình sau có thể cho kết quả gì?

```java
EnumSet<Feature> original = EnumSet.of(Feature.SEARCH);
Set<Feature> view = Collections.unmodifiableSet(original);
original.add(Feature.EXPORT);
System.out.println(view);
```

**Đáp án:** `[SEARCH, EXPORT]` theo thứ tự khai báo enum. View không cho sửa **thông qua nó**, nhưng vẫn phản ánh thay đổi của `original`. Nếu muốn snapshot không đổi, hãy tạo `Collections.unmodifiableSet(EnumSet.copyOf(original))` **trước khi** sửa `original`.

**Bài 3 — Chọn giải pháp:** một bảng cấu hình gồm 15 khóa enum, được đọc bởi nhiều request và chỉ cập nhật vài lần mỗi ngày. Một bảng đếm số sự kiện enum lại tăng hàng nghìn lần trong thời gian ngắn. **Gợi ý:** bảng cấu hình phù hợp với snapshot bất biến + `AtomicReference`; bộ đếm có thể dùng `ConcurrentHashMap` kết hợp `LongAdder` nếu mục đích là thống kê. Với yêu cầu tính toán nghiệp vụ cần kết quả hoàn toàn nhất quán, cần lựa chọn đồng bộ và ranh giới cập nhật tương ứng.

## 11. Quy tắc áp dụng trong Java hiện đại

1. Giữ `EnumSet` và `EnumMap` **cục bộ theo luồng hoặc bất biến** khi có thể; đây là thiết kế dễ suy luận nhất.
2. Với dữ liệu đọc chung, tạo **bản sao riêng**, chỉ công bố sau khi xây dựng xong; không cho phép mã ngoài sửa collection gốc hoặc các đối tượng giá trị bên trong.
3. Nếu dùng `Collections.synchronizedSet` hoặc `Collections.synchronizedMap`, khóa trên **wrapper** cho vòng lặp và cho mọi chuỗi thao tác cần tính nguyên tử.
4. Nếu nhiều cấu trúc phải duy trì một bất biến, thiết kế **một ranh giới đồng bộ chung**.
5. Với cấu hình đọc nhiều/ghi ít, cân nhắc `AtomicReference` chứa snapshot bất biến; hàm cập nhật phải không có tác dụng phụ vì CAS có thể thử lại.
6. Với tải cập nhật theo khóa cao, chọn cấu trúc concurrent và xác định rõ mức nhất quán của thao tác đọc hoặc thống kê.

`EnumSet` và `EnumMap` vẫn là lựa chọn tốt cho các kiểu enum cố định. Khi được chia sẻ qua nhiều luồng, điều quyết định tính đúng đắn là **quy tắc sở hữu dữ liệu, công bố an toàn, đồng bộ hóa và ranh giới của một thao tác nghiệp vụ**. Chọn cơ chế phù hợp giúp giữ được ưu điểm của các collection này mà tránh lỗi đồng thời khó tái hiện.
