# Memoization trong môi trường đa luồng và dữ liệu đầu vào có thể thay đổi

Một hàm tính giá khuyến mại có thể phải duyệt hàng nghìn dòng hàng, chuẩn hóa mã sản phẩm và tra bảng giá. Nếu nhiều yêu cầu sử dụng **cùng đầu vào**, lưu kết quả đã tính giúp tránh làm lại công việc. Kỹ thuật này là **memoization**: ghi nhớ kết quả của phép tính để tái sử dụng khi gặp **cùng đối số theo nghĩa giá trị**.

Vấn đề xuất hiện khi **nhiều luồng gọi hàm cùng lúc**, hoặc **đầu vào thay đổi sau khi đã đưa vào cache**:

~~~java
// Ý tưởng, không phải implementation an toàn cho mọi trường hợp:
// if (cache.containsKey(input)) return cache.get(input);
// Result result = expensiveCalculation(input);
// cache.put(input, result);
// return result;
~~~

Với `HashMap` dùng chung, các thao tác đọc/ghi đồng thời không được bảo vệ. Ngay cả khi thay `HashMap` bằng `ConcurrentHashMap`, ta vẫn phải trả lời: **“Cùng khóa” có thực sự đồng nghĩa với cùng dữ liệu và cùng kết quả không?** Nếu khóa là `List` hoặc object mutable, câu trả lời có thể là không.

Bài này thuộc chương **Hiệu năng và tài nguyên**, module **FUNCTIONAL_PROGRAMMING**. Bên cạnh cải thiện tốc độ, chúng ta sẽ vận dụng tư duy **pure function**, **dữ liệu bất biến**, **hàm bậc cao**, **hợp thành**, cách lý giải về **tác dụng phụ**, và những đánh đổi khi đem kỹ thuật functional vào hệ thống Java nhiều luồng.

Sau bài học, bạn có thể:

- Mô tả điều kiện để memoization giữ nguyên **ý nghĩa phép tính**, khác biệt giữa memoization và một cache có cơ chế hết hạn.
- Nhận ra lỗi khi dùng **mutable key**, mutable value, `equals`/`hashCode` không ổn định, hoặc hàm tính dựa vào clock, database và trạng thái ngoài.
- Phân tích **atomic cache population**, `computeIfAbsent`, cache stampede, visibility, publication, recursion và exception.
- Thiết kế **snapshot bất biến**, **versioned key**, **content-addressed key**, và chính sách invalidation khi nguồn thay đổi.
- Phân biệt **thread-safety của container** với tính đúng đắn về nghiệp vụ và tính nhất quán của snapshot.
- Đánh giá tốc độ, latency, bộ nhớ, lock contention, TTL, eviction và chi phí sao chép dữ liệu.
- Viết chương trình **Java 17** có cache đa luồng và các kiểm thử JUnit cho same-key concurrency, mutation sau khi cache, key thay đổi, lỗi tính toán và kết quả không chia sẻ mutable reference.

Ví dụ dùng Java 17. Các đoạn mã ngắn có thể là snippet độc lập theo phần; một **chương trình hoàn chỉnh** và bộ kiểm thử được trình bày ở phần case study. Không nên xem benchmark hoặc giá trị timing minh họa là số đo của một môi trường production cụ thể.

## 1. Memoization là gì và không phải là gì?

Giả sử một hàm:

\[
f : X \rightarrow Y
\]

được gọi nhiều lần với cùng `x`. Memoization cố gắng tránh tính lại `f(x)` bằng cách lưu một ánh xạ:

~~~text
call f(x)
   |
   v
  cache contains key(x)?
     | yes                | no
     v                    v
return cached y      calculate y=f(x)
                           |
                           v
                       store key -> y
                           |
                           v
                       return y
~~~

Nếu `f` là **hàm thuần**, một cache ẩn đúng cách có thể thay đổi **chi phí tính toán** mà không đổi **giá trị trả về**. Tuy nhiên, trạng thái nội bộ của cache vẫn là state mutable ở mức runtime: việc hàm memoized có hành vi tương đương pure function phụ thuộc vào **khóa đúng, bất biến, không rò state** và các điều kiện về lỗi/tài nguyên.

### 1.1. Memoization khác cache dữ liệu bên ngoài

| Khía cạnh | Memoization của phép tính | Cache dữ liệu từ nguồn ngoài |
| --- | --- | --- |
| Giá trị được lưu | Kết quả `f(x)` | Bản sao/trạng thái của database, HTTP, file... |
| Phụ thuộc | Chủ yếu vào đối số và logic hàm | Phụ thuộc trạng thái nguồn và thời điểm lấy |
| Invalidation | Có thể không cần nếu đầu vào và thuật toán thực sự ổn định | Thường cần TTL, version, sự kiện thay đổi, hoặc nhất quán theo giao thức |
| Rủi ro chính | Khóa mutable, giá trị mutable, thiếu dependency trong key | Staleness, race với cập nhật nguồn, invalidation thất bại |

Một hàm đọc giá cổ phiếu hiện tại từ API là **hàm có I/O và phụ thuộc thời gian**. Ghi nhớ kết quả của nó mà không đưa thời điểm/phiên bản dữ liệu vào hợp đồng không còn là memoization theo nghĩa thay thế một hàm thuần.

### 1.2. Memoization không đồng nghĩa lazy evaluation

**Lazy evaluation** trì hoãn phép tính tới lúc cần. **Memoization** tái sử dụng kết quả sau khi đã tính. Có hệ thống kết hợp cả hai (*call-by-need*), nhưng Java lambda, `Supplier<T>` hoặc Stream không mặc nhiên cache kết quả qua nhiều lần sử dụng.

~~~java
java.util.function.Supplier<Integer> supplier = () -> 2 * 3;

System.out.println(supplier.get()); // 6
System.out.println(supplier.get()); // 6
// Supplier.get() có thể thực hiện phép tính hai lần.
~~~

Muốn *lazy + memoized*, cần một implementation lưu trạng thái đã khởi tạo, có chính sách thread-safety và lỗi rõ ràng.

## 2. Điều kiện đúng đắn: “cùng khóa” phải cho cùng kết quả

Một cache đúng đòi hỏi tính chất:

\[
\operatorname{key}(x_1)=\operatorname{key}(x_2)
\quad\Rightarrow\quad
f(x_1)=f(x_2)
\]

ở phạm vi **các phụ thuộc đã cố định**. Đây là điều kiện cốt lõi: nếu hai trạng thái đầu vào có **khóa bằng nhau nhưng kết quả cần khác nhau**, cache sẽ trả kết quả cũ sai.

Chiều ngược lại **không bắt buộc**: hai khóa khác nhau có thể tình cờ cho cùng kết quả. Điều này chỉ làm tăng miss/bộ nhớ, không nhất thiết phá tính đúng đắn.

### 2.1. Đưa mọi phụ thuộc có ảnh hưởng đến kết quả vào khóa

Ví dụ:

~~~java
long calculatePrice(String productId, int quantity) {
    return quantity * currentCatalog.priceFor(productId);
}
~~~

Kết quả không chỉ phụ thuộc `productId` và `quantity`, mà còn phụ thuộc **bảng giá đang hiện hành**. Cache theo `(productId, quantity)` sẽ sai sau khi bảng giá thay đổi.

Các lựa chọn:

- Thêm **catalog version** có hợp đồng độc nhất theo mỗi lần cập nhật vào khóa.
- Truyền **ảnh chụp bảng giá bất biến** như một phần của đối số/khóa.
- Vô hiệu hóa mọi entry bị ảnh hưởng khi bảng giá đổi, với giao thức đồng bộ phù hợp.
- Chọn rõ chính sách **chấp nhận dữ liệu cũ trong một thời hạn** nếu nghiệp vụ cho phép.

Không có một tên phương thức `memoize` nào tự hiểu những phụ thuộc ẩn này.

### 2.2. Phân biệt giá trị đầu vào và danh tính object

~~~text
Order@A: sku="JAVA", quantity=2
Order@B: sku="JAVA", quantity=2
~~~

Nếu hàm chỉ phụ thuộc vào `sku`, `quantity`, hai object ở hai địa chỉ khác nhau có cùng **giá trị nghiệp vụ**. Cache theo **reference identity** sẽ bỏ lỡ khả năng tái sử dụng. Ngược lại, nếu một object bị đổi từ quantity 2 thành 3 mà khóa vẫn dựa trên identity, entry cũ có thể được dùng sai.

Chọn khóa theo **tập dữ liệu cần thiết và đầy đủ**, không đơn giản theo reference hoặc `toString()`.

## 3. Vì sao một khóa mutable làm hỏng HashMap?

Một ví dụ dễ tái hiện là dùng `ArrayList` làm key:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> key = new ArrayList<>(List.of("A"));
Map<List<String>, Integer> cache = new HashMap<>();

cache.put(key, 10);
System.out.println(cache.get(key)); // 10

key.add("B");
// KHÔNG CÒN HỢP ĐỒNG ỔN ĐỊNH cho key trong HashMap.
// cache.get(key) có thể trả null, dù vẫn dùng cùng object key.
~~~

`List.hashCode()` phụ thuộc các phần tử. Khi thay đổi list sau `put`, hashCode mới có thể khác hashCode đã dùng khi entry được đặt vào bucket. Việc truy vấn có thể tìm sai bucket; các thao tác xóa, cập nhật cũng trở nên khó dự đoán.

**Điều cần nhớ:** cache không nhất thiết ném exception để cảnh báo. Nó có thể chỉ miss bất ngờ, tính lại và lưu thêm entry, gây tăng bộ nhớ và kết quả sai.

### 3.1. Thay HashMap bằng ConcurrentHashMap không chữa mutable key

~~~java
java.util.concurrent.ConcurrentHashMap<List<String>, Integer> cache =
    new java.util.concurrent.ConcurrentHashMap<>();

List<String> key = new ArrayList<>(List.of("A"));
cache.put(key, 10);
key.add("B"); // Vẫn sai hợp đồng hash/equality ổn định.
~~~

`ConcurrentHashMap` bảo vệ **cấu trúc map trong môi trường đồng thời**, không đóng băng object được dùng làm key. Để cache đúng, cần bảo đảm key **không thay đổi ở các trường tham gia equality/hash** trong suốt vòng đời entry.

### 3.2. HashMap còn có vấn đề thread-safety độc lập

Một `HashMap` dùng chung được nhiều thread gọi `get`/`put` khi có ghi đồng thời mà không đồng bộ hóa có thể cho kết quả không nhất quán. **Hai tầng lỗi độc lập**:

1. **Container race**: nhiều thread cập nhật map không có giao thức đồng bộ.
2. **Semantic race**: dữ liệu làm key bị sửa, dù map dùng concurrent collection.

Sửa tầng 1 **không tự sửa** tầng 2.

## 4. `equals`/`hashCode`: điều kiện sống còn của cache key

Đối với khóa dùng trong hashed map:

- Hai khóa được `equals` coi bằng nhau phải có `hashCode` bằng nhau.
- Giá trị `hashCode` và kết quả `equals` phải ổn định theo những trường cấu thành khóa **trong thời gian khóa nằm trong map**.
- Comparator, chuẩn hóa dữ liệu, nullability và danh tính miền phải có quy tắc nhất quán.

Ví dụ sai:

~~~java
final class MutableKey {
    String sku;
    int quantity;

    MutableKey(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && sku.equals(that.sku)
            && quantity == that.quantity;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(sku, quantity);
    }
}
~~~

Vì `sku` và `quantity` có thể đổi, key không an toàn nếu caller vẫn giữ reference.

Ví dụ tốt hơn với record chỉ chứa giá trị immutable:

~~~java
record PriceKey(String sku, int quantity, long catalogVersion) {
    PriceKey {
        java.util.Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0 || catalogVersion < 0) {
            throw new IllegalArgumentException("Invalid key");
        }
    }
}
~~~

`record` sinh equality/hash theo component. Vì các component trên là `String`, `int`, `long` và không cho setter, khóa ổn định theo giá trị.

### 4.1. `record` chứa mutable collection vẫn nguy hiểm

~~~java
record BadKey(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("java"));
BadKey key = new BadKey(tags);

tags.add("fp"); // key.tags() đã đổi nội dung.
~~~

`record` có field final nhưng không tự deep-copy dữ liệu được tham chiếu. Hãy dùng compact constructor để copy:

~~~java
record TagKey(List<String> tags) {
    TagKey {
        java.util.Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}
~~~

Trong trường hợp List chứa `String` bất biến, đây là snapshot đủ cho cấu trúc/giá trị. Nếu danh sách chứa các phần tử mutable, vẫn cần chuyển **từng phần tử** thành kiểu bất biến.

### 4.2. Không dùng `System.identityHashCode` làm dấu vân tay dữ liệu

Identity hash chỉ dựa trên danh tính object trong một runtime, không biểu diễn nội dung. Nếu nội dung thay đổi mà identity giữ nguyên, cache theo identity sẽ có nguy cơ stale; nếu tạo object mới cùng nội dung, có thể bị miss.

Một **content hash** cũng cần chính sách chống collision nếu được dùng như khóa duy nhất: không thể giả định một digest hữu hạn tuyệt đối không trùng. Với dữ liệu có yêu cầu tính đúng đắn nghiêm ngặt, cần key đủ thông tin, so giá trị bổ sung, hoặc cơ chế version có hợp đồng rõ.

## 5. Snapshot bất biến: cắt liên hệ với input mutable

Một chiến lược thực tế:

~~~text
MutableRequest (caller vẫn có thể sửa)
             |
             | đọc và chụp giá trị
             v
ImmutableRequestSnapshot
             |
             | equals/hash ổn định
             v
ConcurrentHashMap<Snapshot, Result>
~~~

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.List;

record LineSnapshot(String sku, int quantity) {}
record BasketKey(List<LineSnapshot> lines) {
    BasketKey {
        lines = List.copyOf(lines);
    }
}

final class DraftLine {
    String sku;
    int quantity;
    DraftLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }
}

List<DraftLine> draft = new ArrayList<>(List.of(
    new DraftLine("A", 2),
    new DraftLine("B", 3)
));

BasketKey key = new BasketKey(draft.stream()
    .map(x -> new LineSnapshot(x.sku, x.quantity))
    .toList());

draft.get(0).quantity = 100;
System.out.println(key.lines().get(0).quantity()); // 2
~~~

`LineSnapshot` chỉ chứa `String` và primitive; `BasketKey` chụp cấu trúc List. Mutation của `DraftLine` sau khi tạo key không làm thay đổi các giá trị đã chụp.

### 5.1. Snapshot sâu tới đâu?

Nếu `LineSnapshot` chứa `List<MutableDiscount>` thì `List.copyOf` chỉ sao chép cấu trúc list, còn từng `MutableDiscount` có thể tiếp tục thay đổi. Cần chụp các trường có ý nghĩa thành `DiscountSnapshot` bất biến.

### 5.2. Snapshot có thể đã không nhất quán từ lúc tạo

Nếu một thread đang thay `sku` và `quantity` trong khi thread khác chụp chúng, snapshot có thể kết hợp giá trị **trước/sau hai lần cập nhật khác nhau**. `List.copyOf` không phải primitive đồng bộ hóa và không đảm bảo **atomic snapshot** của toàn object graph.

Để chụp nhất quán:

- Đọc dưới **cùng lock** mà mọi writer bắt buộc dùng.
- Hoặc đọc một **immutable object snapshot** đã được publish an toàn (ví dụ qua `AtomicReference`).
- Hoặc dùng version/protocol đọc nhất quán đã được thiết kế chính xác.
- Hoặc chụp trong transaction có isolation phù hợp nếu nguồn là database.

**Một key không đổi sau khi tạo** và **một key mô tả trạng thái nhất quán tại một thời điểm** là hai thuộc tính khác nhau.

## 6. Mutable value: đúng key vẫn có thể trả sai kết quả

Giả sử cache lưu một `List` được trả lại trực tiếp cho caller:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, List<String>> cache = new ConcurrentHashMap<>();
cache.put("A", new ArrayList<>(List.of("x", "y")));

List<String> first = cache.get("A");
first.add("MUTATION");

System.out.println(cache.get("A")); // [x, y, MUTATION]
~~~

Key `"A"` hoàn toàn bất biến, map thread-safe, nhưng một caller đã **sửa chính object value mà cache đang lưu**.

### 6.1. Các chiến lược an toàn

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Lưu `List.copyOf(values)` | Không cho sửa cấu trúc | Không deep-copy phần tử mutable |
| Chuyển sang record/DTO bất biến | Tách alias tới nguồn, dễ so theo giá trị | Có chi phí cấp phát/chuyển đổi |
| Defensive copy **mỗi lần get** | Caller có thể sửa bản riêng | Copy liên tục; phải copy đủ sâu |
| Copy-on-write/persistent structure | Chia sẻ cấu trúc bất biến hiệu quả | Cần thiết kế/thư viện phù hợp |
| Không cache kết quả chứa resource/handle | Giảm lỗi lifecycle | Có thể mất lợi ích caching |

Không nên cache trực tiếp một object có lifecycle như `ResultSet`, stream một lần, connection, entity ORM lazy proxy hoặc request-scoped object rồi chia sẻ giữa nhiều luồng nếu chưa có hợp đồng rõ ràng về thread-safety và tài nguyên.

### 6.2. Immutable value không đồng nghĩa `final` reference

`final List<Item>` chỉ ngăn gán lại tham chiếu, không ngăn `add`, `remove` hoặc sửa `Item`. Cần test cả **cấu trúc collection** và **mutable element** bên trong.

## 7. `HashMap`, `synchronizedMap` và `ConcurrentHashMap`

Ba lựa chọn thường gặp:

| Cấu trúc | Đồng thời | Dùng cho memoization |
| --- | --- | --- |
| `HashMap<K,V>` | Không an toàn khi nhiều thread ghi/đọc+ghi không đồng bộ | Phù hợp scope một thread hoặc được bảo vệ hoàn toàn bằng lock |
| `Collections.synchronizedMap(map)` | Đồng bộ hóa từng method theo wrapper | Tổ hợp `containsKey` + `put` không tự atomic; cần lock đúng phạm vi |
| `ConcurrentHashMap<K,V>` | Các thao tác hỗ trợ truy cập đồng thời | Có atomic `computeIfAbsent`, nhưng không bảo vệ key/value mutable và dependency ngoài |

**Điểm dễ sai**:

~~~java
if (!cache.containsKey(key)) {
    cache.put(key, expensiveCalculation(key));
}
return cache.get(key);
~~~

Ngay cả khi `cache` là `ConcurrentHashMap`, hai thread có thể **cùng thấy absent**, rồi **cùng tính**. Các thao tác riêng lẻ thread-safe **không làm toàn bộ chuỗi check-then-act atomic**.

### 7.1. Dùng `computeIfAbsent` cho một phép tính đồng bộ

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<PriceKey, Long> cache = new ConcurrentHashMap<>();

PriceKey key = new PriceKey("JAVA", 2, 10L);
long total = cache.computeIfAbsent(
    key,
    k -> Math.multiplyExact(150L, k.quantity())
);
~~~

Với `ConcurrentHashMap`, `computeIfAbsent` thực hiện việc xác định/ghi entry theo hợp đồng atomic, thay vì tự ghép `containsKey` và `put`. Điều kiện: **mapping function** phải nhỏ gọn, đúng nghĩa, không sửa map một cách đệ quy và không gây side effect mà ứng dụng bắt buộc thực hiện đúng một lần xuyên qua mọi lỗi.

## 8. `computeIfAbsent`: hợp đồng thực tế và những giới hạn

Với `ConcurrentHashMap<K,V>`:

- Khi key đã có non-null value, trả value mà **không gọi mapping function**.
- Khi key chưa có, thao tác tạo mapping được thực hiện **atomic**. Với một phép tính hoàn tất thành công trả non-null, ứng dụng không phải tự giải quyết hai thread cùng chèn hai value khác nhau cho cùng key.
- Một số thao tác cập nhật của thread khác có thể bị chặn trong lúc computation đang chạy; mapping function nên **ngắn, đơn giản**, không block lâu nếu tránh được.
- Nếu mapping function **trả `null`**, không có mapping mới được lưu. `ConcurrentHashMap` không cho `null` key/value.
- Nếu mapping function **ném unchecked exception**, mapping không được thiết lập bởi lần gọi đó; những lần sau có thể gọi tính lại.
- Cập nhật **đệ quy** vào chính map trong mapping function không an toàn và có thể bị phát hiện bằng `IllegalStateException`.

### 8.1. Sơ đồ hai thread cùng key

~~~text
Thread A: computeIfAbsent(K, compute)
             | absent
             v
          compute(K) -----> cached V

Thread B: computeIfAbsent(K, compute)
             | chờ/tham gia theo hợp đồng map
             v
           nhận cached V
~~~

Điều này giúp tránh duplicate calculation **trong phạm vi một instance map/JVM** đối với cùng key, khi computation thành công. Không phải **distributed exactly-once** giữa nhiều process, không giải quyết crash hoặc side effect ngoại vi.

### 8.2. Không cache `null`: biểu diễn vắng mặt có chủ ý

Ví dụ:

~~~java
ConcurrentHashMap<String, java.util.Optional<String>> cache =
    new ConcurrentHashMap<>();

java.util.Optional<String> name = cache.computeIfAbsent(
    "missing-user",
    id -> java.util.Optional.empty()
);
~~~

Nếu “không tìm thấy” là kết quả hợp lệ và muốn ghi nhớ nó, có thể lưu **`Optional.empty()` như một object non-null** (gọi là *negative caching*). Nhưng khi dữ liệu nguồn có thể thay đổi, một entry empty cũng **có nguy cơ stale** sau khi entity được tạo mới. Negative caching cần version/TTL/invalidation riêng.

### 8.3. Không dùng `computeIfAbsent` để gửi email

~~~java
// Anti-pattern:
// cache.computeIfAbsent(orderId, id -> {
//     mailClient.sendConfirmation(id);
//     return "done";
// });
~~~

Trong một JVM, cache hit có thể khiến email không gửi lần nữa; nhưng khi cache bị xóa, process restart, mapper ném exception, hoặc hệ thống có nhiều node, side effect có thể được lặp hoặc mất. **Memoization không phải cơ chế idempotency hay giao dịch I/O.**

### 8.4. Ánh xạ khóa cần tách khỏi trạng thái ngoài

~~~java
PriceKey key = new PriceKey(sku, quantity, version);
long total = cache.computeIfAbsent(
    key,
    k -> pricingService.currentPrice(k.sku()) * k.quantity()
);
~~~

Ở đây key có `version`, nhưng mapper vẫn đọc **giá hiện tại** có thể đổi. Nếu không bảo đảm pricing service trả giá **ứng với đúng version trong khóa**, cache có thể lưu một kết quả gán nhầm phiên bản. Tốt hơn là **chụp snapshot bảng giá bất biến** trước, đồng thời dùng nó trong **key và computation**.

## 9. Các kiểu dữ liệu làm key: identity, value, version và digest

| Loại key | Ví dụ | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| Identity | reference của object | Khi identity thật sự định nghĩa kết quả và object có lifecycle rõ | Mutation nội dung không làm key đổi |
| Value snapshot | `record Key(String sku,int qty)` | Hàm phụ thuộc giá trị được chụp | Chi phí chụp/hashing |
| Versioned key | `(entityId, revision)` | Mỗi revision định nghĩa dữ liệu bất biến được giữ lại | Version bị tái sử dụng/wrap, mapper đọc nhầm revision |
| Content-based key | Băm nội dung chuẩn hóa + kiểm tra tương đương | Dữ liệu lớn, chia sẻ qua nhiều nơi | Collision, canonicalization không thống nhất |
| Composite key | `(inputSnapshot, rulesVersion, catalogSnapshot)` | Hàm có nhiều phụ thuộc | Key lớn, hashing tốn chi phí, bộ nhớ |

**Không tồn tại một lựa chọn tối ưu chung.** Nếu phép tính rẻ hơn `hashCode` của một key rất lớn, memoization có thể làm chậm thay vì nhanh.

### 9.1. Version phải đại diện cho một trạng thái nhất quán

Nếu `catalogVersion=42` nhưng bảng giá bị cập nhật in-place mà vẫn giữ version 42, cache không có cách phân biệt cũ/mới. Hợp đồng cần bảo đảm **mỗi version không bị tái sử dụng cho nội dung khác** trong phạm vi hiệu lực cache, và computation dùng đúng snapshot tương ứng.

### 9.2. Immutable data + version giúp suy luận

~~~text
PriceBookSnapshot(version=42, immutable prices)
              |
              +--> cache key chứa snapshot/version ổn định
              |
              +--> computation đọc đúng snapshot đó

Atomic publish PriceBookSnapshot(version=43)
              |
              v
New key -> recompute khi cần
~~~

Với cách này, “kết quả cũ có đúng không?” được trả lời trong **ngữ cảnh phiên bản 42**. Một kết quả đã tính cho phiên bản cũ vẫn đúng cho phép tính với phiên bản đó, dù giao diện người dùng hiện tại cần phiên bản mới.

## 10. Thread-safety không đồng nghĩa tính đúng đắn nghiệp vụ

Một lời khẳng định “cache này thread-safe” có thể mang nhiều nghĩa:

1. **Không làm hỏng cấu trúc map** khi các luồng truy cập đồng thời.
2. **Không tính trùng một key** khi nhiều luồng cùng cache miss.
3. **Mọi người đọc nhìn thấy value đã publish an toàn** theo Java Memory Model.
4. **Không có key hoặc value mutable bị thay đổi không đồng bộ**.
5. **Một key luôn tương ứng cùng kết quả nghiệp vụ**, kể cả dữ liệu tham chiếu thay đổi.
6. **Có chính sách cập nhật, hết hạn và lỗi** phù hợp với yêu cầu.

`ConcurrentHashMap` hỗ trợ mạnh ở lớp 1 và cơ chế atomic của `computeIfAbsent` giải quyết nhiều bài toán lớp 2; **không có lớp nào tự động kéo theo tất cả các lớp khác**.

### 10.1. Ba lỗi với cùng tên “race”

~~~text
Container race:
  Thread A put(K,V1)
  Thread B put(K,V2)
  Map thường không có đồng bộ

Snapshot race:
  Thread A đọc sku rồi quantity
  Thread B cập nhật cả sku và quantity ở giữa
  Key chụp thành tổ hợp không hợp lệ

Invalidation race:
  Thread A đang tính từ bảng giá cũ
  Thread B đổi bảng giá và xóa cache
  Thread A ghi kết quả cũ trở lại sau khi xóa
~~~

Ba lỗi cần **ba loại giải pháp**: container concurrent/atomic, snapshot nhất quán và giao thức version/invalidation có kiểm soát.

### 10.2. Thread-safe nhưng vẫn trả stale

Một cache của dữ liệu thời gian thực có thể hoàn toàn không bị data race mà vẫn trả **giá cũ theo hợp đồng không cho phép**. Đó là lỗi **freshness/consistency**, không đơn thuần là lỗi thread-safety.

Việc lựa chọn giữa “luôn mới nhất”, “mới tại thời điểm bắt đầu request” và “có thể cũ tối đa một thời hạn” phải được đưa thành **hợp đồng**, có thể kiểm thử.

## 11. Java Memory Model: visibility và safe publication

Ngay cả khi một thread đã tính xong `Result`, thread khác cần một cơ chế **công bố an toàn** để thấy trạng thái được khởi tạo đúng.

`ConcurrentHashMap` có các bảo đảm đồng bộ hóa cho việc truy cập và truy xuất value đã đưa vào map. Một `put` hoặc thao tác tính để đặt mapping hợp lệ tạo quan hệ happens-before thích hợp cho thread sau lấy được value liên quan. Tuy nhiên:

- Điều này chỉ bảo đảm **publication của trạng thái đã xây dựng đúng** trước khi đưa vào map.
- Nếu value là mutable và một thread tiếp tục sửa **sau khi publish** mà không có đồng bộ hóa, các thread đọc vẫn có thể thấy trạng thái không nhất quán.
- Nếu constructor để `this` thoát ra khi chưa hoàn tất, hoặc key/value chứa object được sửa bởi bên ngoài, map không thể chữa thiết kế sở hữu sai.

### 11.1. Tạo xong rồi mới publish

~~~java
record Score(String userId, long value) {}

java.util.concurrent.ConcurrentHashMap<String, Score> cache =
    new java.util.concurrent.ConcurrentHashMap<>();

Score score = new Score("U1", 42);
cache.put("U1", score);
~~~

`Score` là record chứa `String`/`long`, không còn mutable component. Nó phù hợp làm value của cache. Nếu value chứa `ArrayList` đã tạo nhưng còn bị caller khác sửa, không thể chỉ dựa vào tính concurrent của map.

### 11.2. `volatile` không tạo snapshot nhiều trường

~~~java
final class MutablePrice {
    volatile long priceCents;
    volatile long version;
}
~~~

Hai field `volatile` riêng bảo đảm một số thuộc tính visibility/ordering cho **từng truy cập**, nhưng không tự biến việc đọc `(priceCents, version)` thành một giao dịch atomic hai trường. Một thread có thể đọc **giá ở phiên bản khác** nếu writer cập nhật giữa hai lần đọc.

Một lựa chọn dễ suy luận:

~~~java
record PriceSnapshot(long version, long priceCents) {}

java.util.concurrent.atomic.AtomicReference<PriceSnapshot> current =
    new java.util.concurrent.atomic.AtomicReference<>(
        new PriceSnapshot(1, 100)
    );

PriceSnapshot observed = current.get(); // Một object bất biến nhất quán.
current.set(new PriceSnapshot(2, 120)); // Publish một snapshot mới.
~~~

`AtomicReference.get()` đọc một reference được publish an toàn. Reader lấy **một PriceSnapshot hoàn chỉnh**, không trộn giá và version từ hai object khác nhau.

## 12. Cache stampede và single-flight

**Cache stampede** xảy ra khi nhiều yêu cầu cùng gặp cache miss và cùng thực hiện phép tính đắt tiền. Nếu calculation truy cập một dịch vụ ngoài, số yêu cầu đồng thời có thể tăng mạnh.

~~~text
100 threads -> cùng miss key K
           -> 100 calls tính F(K)
           -> cùng tranh tài nguyên
~~~

Có hai mục tiêu khác nhau:

- **Cache kết quả:** các lần gọi **sau khi thành công** được tái sử dụng.
- **Single-flight:** các lần gọi **đồng thời trong khi đang tính** cùng đợi một computation.

`ConcurrentHashMap.computeIfAbsent` có thể kết hợp hai mục tiêu cho một computation đồng bộ trả non-null, nhưng mapping function dài có thể chặn một số thao tác cập nhật khác của map. Với phép tính nhiều I/O, timeout hoặc cần hủy, dùng cơ chế future/task riêng cho phép kiểm soát lifecycle rõ hơn.

### 12.1. Cache một Future thay vì một giá trị chưa được tính

Ý tưởng:

~~~text
Map<K, Future<V>>

Thread A: tạo Future cho K -> đặt vào map -> tính -> complete
Thread B: thấy Future của K -> await kết quả
Thread C: thấy Future của K -> await kết quả
~~~

Map chỉ lưu **đại diện cho công việc** trước khi calculation chạy; các caller không phải giữ khóa map trong suốt computation.

### 12.2. Ví dụ single-flight giữ lại kết quả thành công

~~~java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;

final class SingleFlightCache<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> values =
        new ConcurrentHashMap<>();
    private final Function<? super K, ? extends V> computation;

    SingleFlightCache(Function<? super K, ? extends V> computation) {
        this.computation = Objects.requireNonNull(computation);
    }

    V get(K key) {
        Objects.requireNonNull(key, "key");
        CompletableFuture<V> fresh = new CompletableFuture<>();
        CompletableFuture<V> existing = values.putIfAbsent(key, fresh);

        if (existing != null) {
            // Nếu computation lỗi, join ném CompletionException.
            return existing.join();
        }

        try {
            V result = Objects.requireNonNull(
                computation.apply(key), "computation result"
            );
            fresh.complete(result);
            return result;
        } catch (RuntimeException | Error failure) {
            fresh.completeExceptionally(failure);
            // Chỉ xóa entry nếu nó vẫn là chính Future này.
            values.remove(key, fresh);
            throw failure;
        }
    }
}
~~~

**Ý nghĩa và giới hạn:**

- `putIfAbsent` chọn **một creator** cho key khi entry chưa tồn tại.
- Các caller khác nhận `CompletableFuture` đã đăng ký và đợi completion.
- Kết quả **thành công** vẫn được cache cho các lần gọi sau.
- Khi calculation lỗi, entry lỗi được xóa; caller tới sau có thể thử lại.
- Caller đang đợi có thể nhận `CompletionException` bọc nguyên nhân; hệ thống thật phải thống nhất cách chuẩn hóa lỗi.
- Trong khoảng ngắn ngay sau khi xóa entry lỗi, một attempt mới có thể bắt đầu dù caller cũ còn đang xử lý exception; không có cam kết “mỗi lỗi chỉ được thử một lần trên toàn thời gian”.
- Nếu computation bị treo mãi, future có thể làm caller đợi không giới hạn vì ví dụ dùng `join`; production cần timeout, cancellation và chính sách phục hồi.

**Đặc biệt:** nếu computation của key K lại gọi `get(K)` trên chính cache rồi đợi future của K, thread có thể tự chờ vô hạn. Phải cấm **đệ quy cùng key** hoặc có cơ chế phát hiện cycle.

Ví dụ này tập trung vào **phép tính đồng bộ không ném checked exception** và giữ cache thành công lâu dài. Nó không phải replacement tổng quát cho thư viện cache có eviction, timeout, monitoring và lifecycle.

### 12.3. Không nhầm single-flight với exactly-once bên ngoài process

Khi process restart hoặc hai node khác nhau cùng xử lý một key, mỗi node có cache riêng. Một external write được gọi trong computation vẫn có thể lặp. Nếu công việc phải **exactly-once theo khóa nghiệp vụ**, cần thiết kế idempotency/transaction ở hệ thống đích, không chỉ một map trong bộ nhớ.

## 13. Reentrancy và đệ quy trong memoization

Đệ quy là một nội dung quan trọng của FP: Fibonacci, dynamic programming và tính trên cây thường memoize những kết quả trung gian. Nhưng cache dùng `computeIfAbsent` phải được thiết kế tránh **recursive map update** không hợp lệ.

Ví dụ không nên:

~~~java
// CẢNH BÁO: không dùng recursive computeIfAbsent trên cùng map
// mà không chứng minh an toàn với từng key và implementation.
//
// ConcurrentHashMap<Integer, Long> memo = new ConcurrentHashMap<>();
// long fib(int n) {
//     return memo.computeIfAbsent(n, k ->
//         k < 2 ? (long) k : fib(k - 1) + fib(k - 2));
// }
~~~

Trong recursive mapping, các call lồng nhau có thể cố cập nhật cùng `ConcurrentHashMap` trong lúc một computation còn hoạt động. Hợp đồng `ConcurrentHashMap.computeIfAbsent` yêu cầu mapping function **không cố cập nhật các mapping khác của cùng map**; trường hợp này có thể gây `IllegalStateException` hoặc block theo điều kiện triển khai.

### 13.1. Cách an toàn: bài toán thuần + chiến lược lưu riêng

Các lựa chọn:

- Dùng dynamic programming **bottom-up** với một mảng/local map trong phạm vi một lời gọi, rồi trả giá trị bất biến.
- Dùng cấu trúc cache có **giao thức đệ quy được hỗ trợ rõ**, phát hiện cycle và tránh lock per-key không phù hợp.
- Tách tính toán con thành futures với DAG phụ thuộc, quản lý vòng lặp và timeout.
- Với đầu vào nhỏ, chấp nhận phép tính tuần tự không cache nếu phức tạp đồng bộ vượt lợi ích.

Không phải mọi kỹ thuật memoization dùng được trên một thread đều có thể chép nguyên `HashMap` thành `ConcurrentHashMap.computeIfAbsent`.

### 13.2. Đệ quy cùng key vs đệ quy sang key khác

Đệ quy `K -> K` thường là cycle trực tiếp. Đệ quy `K -> K-1 -> ...` có thể là DAG hợp lệ về thuật toán, nhưng cơ chế concurrent cache **vẫn phải hỗ trợ cập nhật lồng nhau một cách an toàn**. Hợp đồng map và lifecycle của computation quan trọng không kém công thức toán học.

## 14. Những kết quả nào được cache: null, empty, lỗi và timeout?

Một phép tính có thể:

~~~text
Success(value)
Success(no value)
Failure(validation)
Failure(network timeout)
Cancelled
~~~

Chính sách cache phải quyết định từng trường hợp:

| Kết quả | Có nên cache? | Lý do |
| --- | --- | --- |
| Giá trị immutable tính thuần thành công | Thường có | Có thể tái sử dụng ổn định |
| “Không tìm thấy” là kết quả thuần của snapshot phiên bản cố định | Có thể | Negative cache đúng theo phiên bản |
| “Không tìm thấy” từ database live | Chỉ theo TTL/invalidation phù hợp | Dữ liệu có thể được tạo thêm |
| Lỗi validation cố định theo input | Có thể, nếu error là giá trị miền được định nghĩa | Không trộn với exception hạ tầng |
| Timeout/network lỗi tạm thời | Thường không cache dài hạn | Tránh khóa lỗi tạm thành kết quả lâu dài |
| Cancellation do một caller | Không nên tự coi là kết quả toàn cục | Caller khác có thể vẫn cần computation |

### 14.1. Exception làm mapping không được ghi

~~~java
ConcurrentHashMap<Integer, Integer> cache = new ConcurrentHashMap<>();

// Giả sử k=0 thì phép chia ném ArithmeticException:
// cache.computeIfAbsent(0, k -> 100 / k);
// Entry cho 0 không được lưu sau khi mapping ném exception.
~~~

Nếu caller gọi lại cùng key 0, phép tính có thể chạy lại và lại ném. Khi lỗi thực sự **deterministic** theo input, có thể định nghĩa `Result<Value,Error>` như một **giá trị immutable** và cache nó; nhưng cần xét kích thước, chính sách lỗi, không lộ thông tin nhạy cảm và việc thay đổi rule.

### 14.2. `Optional.empty` như một giá trị được cache

~~~java
ConcurrentHashMap<String, java.util.Optional<String>> cache =
    new ConcurrentHashMap<>();

java.util.Optional<String> value = cache.computeIfAbsent(
    "K",
    key -> java.util.Optional.empty()
);
~~~

Key K lúc này **có entry**, value là `Optional.empty` (một object non-null). Tuy nhiên, khi lookup là nguồn thay đổi theo thời gian, cache empty vĩnh viễn có thể làm người dùng **không nhìn thấy record mới**.

### 14.3. Lỗi có thể làm side effect xảy ra nhiều lần

Nếu một mapper vừa ghi database vừa tính toán, rồi ném exception **sau khi ghi**, map không ghi cache entry nhưng database đã thay đổi. Retry có thể ghi lần nữa. Hãy giữ mapper là **phép tính thuần**, tách I/O ra khỏi memoization hoặc thiết kế giao thức idempotency ở tầng dịch vụ.

## 15. Invalidation: xóa cache không đủ nếu computation cũ còn chạy

Giả sử cache key chỉ là `productId` và computation đọc bảng giá live:

~~~text
T1: computeIfAbsent("A") bắt đầu tính giá cũ 100
T2: bảng giá đổi thành 120
T2: cache.remove("A")  // có thể chưa có entry
T1: computation hoàn tất, lưu 100 vào cache
T3: lookup "A" trả 100 dù hiện tại 120
~~~

**Xóa entry khi cập nhật** chưa chắc giải quyết được **in-flight calculation**. Cần xác định giao thức invalidation và thời điểm dữ liệu được chụp.

### 15.1. Versioned key tránh ghi đè đúng nghĩa phiên bản

~~~text
T1 đọc PriceBookSnapshot v10 -> cache key (A, v10) -> result 100
T2 publish snapshot v11     -> cache key (A, v11) -> result 120

Entry v10 vẫn đúng cho câu hỏi "giá ở v10".
Request cần dữ liệu mới phải dùng snapshot v11.
~~~

Nếu toàn hệ thống đọc **một snapshot bất biến** rồi dùng chính snapshot đó trong key và computation, kết quả cũ không làm bẩn key của phiên bản mới.

Điều này giải quyết **tính nhất quán của phép tính theo snapshot**; ứng dụng vẫn cần quyết định khi nào request chuyển sang snapshot mới, và khi nào dọn các entry phiên bản cũ.

### 15.2. Eviction/invalidation là state transition có race riêng

Một thread có thể xóa entry trong khi thread khác đang đọc hoặc tạo một entry mới. Nếu cần bảo đảm “không có kết quả cũ sau thời điểm commit T”, cần giao thức có điểm tuyến tính hóa (*linearization point*) rõ, hoặc đọc/ghi dưới version protocol. Không nên chỉ viết `cache.clear()` rồi khẳng định mọi request đang chạy đều dùng phiên bản mới.

## 16. TTL, LRU, giới hạn kích thước và bộ nhớ

Memoization chưa có eviction có thể phát triển theo **số lượng đầu vào khác nhau**:

~~~text
100 distinct keys  -> 100 entries
1,000,000 keys     -> tới 1,000,000 entries
Số lượng tăng mãi   -> áp lực heap và GC
~~~

Với key chứa `List`/Map lớn và result lớn, mỗi entry có thể giữ nguyên cả object graph, khiến bộ nhớ tăng mạnh. Không được gọi memoization không giới hạn là “tối ưu hiệu năng” nếu workload có không gian khóa khổng lồ.

### 16.1. Chiến lược eviction

| Chiến lược | Tác dụng | Giới hạn |
| --- | --- | --- |
| Maximum size | Giới hạn gần đúng số entry | Entry rất lớn có thể làm bộ nhớ vượt dự kiến |
| Maximum weight | Gán trọng số theo kích thước/chi phí | Cần ước lượng đúng weight |
| LRU / recency | Ưu tiên giữ entry truy cập gần đây | Metadata/đồng bộ có chi phí |
| TTL / expire-after-write | Xóa dữ liệu sau tuổi thọ nhất định | Không đảm bảo luôn mới trước TTL |
| Expire-after-access | Giữ entry được dùng thường xuyên | Một key nóng stale có thể tồn tại lâu nếu không có version |
| Explicit invalidation | Chủ động bỏ entry khi dữ liệu cập nhật | Race với computation còn chạy |
| Weak/soft references | Tạo cơ hội GC thu hồi trong một số thiết kế | Không có ranh giới chính xác về thời điểm/khả năng còn tồn tại |

Một cache production có thể dùng thư viện được duy trì với **maximum size/weight, expiration, thống kê hit/miss, eviction**, ví dụ Caffeine trong hệ sinh thái Java; API và hành vi cụ thể phải được xác nhận theo phiên bản sử dụng. Bài học không yêu cầu cài thêm thư viện hay sửa project.

### 16.2. TTL không thay thế version

Nếu bảng giá đổi sau 1 giây nhưng TTL là 10 phút, key chỉ theo `productId` có thể trả giá cũ trong phần lớn thời gian TTL. Điều này **chỉ đúng** nếu hợp đồng nghiệp vụ chấp nhận stale tối đa như vậy.

Nếu yêu cầu “giá phải đúng theo bản cập nhật đã commit”, versioned snapshot và invalidation có giao thức là lựa chọn phù hợp hơn. TTL có thể bổ trợ **dọn bộ nhớ**, không tự chứng minh freshness.

### 16.3. Đồng hồ và tính thuần

TTL thường phụ thuộc clock, làm hành vi “hit/miss” thay đổi theo thời gian. Điều này không nhất thiết làm **giá trị trả về** khác nếu computation thuần, nhưng khiến **chi phí và thời điểm tính** phụ thuộc ngoại cảnh. Nếu result lấy từ nguồn live, clock còn có thể ảnh hưởng **giá trị**.

Kiểm thử TTL nên dùng **clock có thể điều khiển** ở thành phần cache khi framework hỗ trợ, tránh `Thread.sleep` lâu và test flaky.

## 17. Chi phí thực tế: hash, copy, contention và GC

Đặt:

~~~text
C = chi phí tính f(x) nếu không cache
H = chi phí tạo key + hash/equals + lookup
M = chi phí bộ nhớ/GC/eviction tính bình quân
p = tỷ lệ cache hit
~~~

Một mô hình đơn giản cho mỗi lời gọi:

\[
T_\text{cache}
\approx H + M + (1-p)C
\]

so với không cache:

\[
T_\text{direct} \approx C.
\]

Cache có ích khi:

\[
pC > H + M.
\]

**Đây là mô hình xấp xỉ**, chưa kể contention, lock, stalled misses, latency tail, TTL/eviction, thay đổi locality hoặc compilation/JIT.

### 17.1. Ví dụ minh họa bằng số giả định

Nếu:

~~~text
C = 5 ms
H = 0.1 ms
M = 0.05 ms
p = 0.8
~~~

thì:

~~~text
T_cache ≈ 0.1 + 0.05 + 0.2 × 5 = 1.15 ms
T_direct ≈ 5.00 ms
~~~

Trong mô hình lý tưởng này cache có ích. Nhưng nếu `C=0.01 ms` còn **snapshot/hash** tốn 0.1 ms, việc memoize có thể chậm hơn rất nhiều.

### 17.2. Hit ratio không đủ để đo latency tail

Giả sử 99% request hit nhanh, 1% miss phải gọi dịch vụ mất vài giây và **blocking cùng nhóm key**. Hit ratio cao có thể đi cùng **p99 latency rất xấu**. Khi đánh giá cần đo:

- Throughput, p50, p95, p99 latency.
- Hit/miss/load success/load failure.
- Số load đang chạy và số caller chờ.
- Chi phí copy/key hashing.
- Heap, GC, churn, số entry/weight.
- Tác động của eviction burst và khi cold start.

### 17.3. Tránh benchmark một lần

JIT, GC, CPU scaling, phân phối key và tranh chấp giữa thread khiến `System.nanoTime()` đo một lần khó khái quát. Với microbenchmark Java, JMH hỗ trợ warmup, fork, kiểm soát dead-code elimination và thử nhiều thread; cần đối chiếu kết quả thật, không chỉ số đo thời gian.

## 18. Kiểm tra tính thuần: memoize có che một tác dụng phụ không?

Ví dụ:

~~~java
AtomicInteger ids = new AtomicInteger();
Function<String, Integer> allocate = key -> ids.incrementAndGet();
~~~

Với cùng key `"A"`, `allocate("A")` trả các số tăng dần. Memoize nó sẽ làm những lần gọi sau trả **một số cũ**, thay đổi chính ý nghĩa hàm. Đây không còn là tối ưu giữ nguyên hành vi; đây là **đổi nghiệp vụ cấp ID**.

Tương tự:

- `now()` phụ thuộc thời gian.
- `random()` phụ thuộc trạng thái PRNG nếu seed/state không là input.
- `database.getCurrentBalance(accountId)` phụ thuộc trạng thái database.
- `log()` và `sendEmail()` có side effect.
- `getConfig(key)` phụ thuộc phiên bản cấu hình.

### 18.1. Chuyển phụ thuộc ẩn thành tham số

Thay vì:

~~~java
long discount(String sku) {
    return pricingApi.currentDiscount(sku);
}
~~~

hãy tách:

~~~java
record PricingSnapshot(long version, Map<String, Long> discounts) {
    PricingSnapshot {
        discounts = Map.copyOf(discounts);
    }
}

static long discount(PricingSnapshot prices, String sku) {
    return prices.discounts().getOrDefault(sku, 0L);
}
~~~

`discount(prices,sku)` có hành vi thuần khi `PricingSnapshot` là immutable, map chứa `String`/`Long` bất biến và không có mutable state ẩn. Chỗ **đọc giá hiện hành** từ API được thực hiện ở ranh giới khác, rồi tạo snapshot.

### 18.2. Cache là tối ưu, không phải nguồn sự thật

Nên có một hàm tính độc lập với cache:

~~~text
pureCompute(inputSnapshot, policySnapshot) -> immutableResult

Memoized wrapper:
  snapshot -> key -> lookup or pureCompute -> result
~~~

Mọi bất biến nghiệp vụ phải được kiểm bằng chính hàm tính; cache chỉ hỗ trợ tránh tính lại. Điều này giúp:

- Test tính đúng đắn không phụ thuộc hit/miss.
- Có thể tắt cache khi debug mà không đổi nghiệp vụ.
- So sánh cached/uncached trên cùng bộ dữ liệu.
- Thử chiến lược cache khác mà không sửa domain calculation.

## 19. Chiến lược khóa: full snapshot hay version định danh?

Một câu hỏi kiến trúc quan trọng: **key chứa cả dữ liệu hay chỉ mã phiên bản?**

~~~text
Option A: key = (orderSnapshot, completePriceBookSnapshot)
Option B: key = (orderSnapshot, immutablePriceBookVersion)
Option C: key = contentHash(orderSnapshot, priceBook)
~~~

### 19.1. Khóa chứa snapshot đầy đủ

Ưu điểm:

- Hai nội dung khác nhau thường không bị coi cùng key chỉ vì lỡ dùng lại version.
- Dễ giải thích với `record`/`equals`: khóa là chính các giá trị mà tính toán phụ thuộc.
- Trong một JVM, thích hợp cho demo và các tập dữ liệu nhỏ.

Đánh đổi:

- `hashCode()` của một Map hoặc List lớn có thể tốn thời gian mỗi lần lookup.
- Entry có thể giữ reference tới nhiều nội dung immutable, làm tăng heap.
- Hai bảng giá có nội dung tương đương nhưng object khác có thể vẫn `equals`, tuy nhiên so nhiều trường có chi phí.

### 19.2. Khóa theo phiên bản bất biến

Ưu điểm:

- Key nhỏ, hash nhanh và ít giữ object graph trong map.
- Dễ dọn theo version hoặc tenant.

**Điều kiện bắt buộc:**

1. Version không được dùng lại cho hai bộ dữ liệu khác nhau khi các entry cũ còn tồn tại.
2. Phép tính được thực hiện trên **đúng snapshot ứng với version của key**.
3. Việc publish version và snapshot phải đồng bộ, không đọc version mới kèm dữ liệu cũ.
4. Có chính sách memory/invalidation cho version không còn dùng.

Nếu bất kỳ điều kiện nào không được bảo đảm, `(productId, version)` chỉ là **một nhãn trông ổn định** chứ không phải key đúng về nghiệp vụ.

### 19.3. Hash nội dung không phải chữ ký phép màu

Một digest SHA-256 có xác suất va chạm cực nhỏ khi dùng đúng, nhưng đó không phải **bảo đảm toán học tuyệt đối không collision**. Muốn dùng digest làm key công khai hoặc dữ liệu cần chứng minh chính xác, phải chọn canonical serialization, version thuật toán và chính sách xác minh tương đương phù hợp. Đừng dùng `Object.hashCode()` như content digest bền vững qua nhiều process.

## 20. Case study: giỏ hàng mutable, bảng giá snapshot, báo cáo được memoize

### 20.1. Bài toán

Một giỏ hàng đang soạn có thể thay đổi `sku` hoặc `quantity` theo thao tác người dùng. Mỗi request cần tính báo cáo tiền theo **một trạng thái giỏ hàng nhất quán** và **một bảng giá bất biến**. Cùng hai snapshot thì có thể tái sử dụng kết quả.

Yêu cầu:

1. `DraftOrder` là mutable ở **lớp biên**, nhưng mọi thao tác sửa và tạo snapshot đều cùng sử dụng lock của chính object.
2. `OrderSnapshot` chứa `List<Line>` với `Line` là record bất biến; snapshot phải **cắt alias** với các dòng mutable.
3. `PriceBook` là immutable snapshot, sao chép map giá; component `version` được giữ để truy vết phiên bản.
4. `CacheKey` dùng **toàn bộ `OrderSnapshot` và `PriceBook`** để không dựa hoàn toàn vào giả định version là duy nhất.
5. `computePure(key)` tính số tiền từ những giá trị trong key; không đọc global current price, đồng hồ hay I/O.
6. `MemoizedPricing` dùng `ConcurrentHashMap.computeIfAbsent`, lưu `Receipt` bất biến, không rò mutable list hoặc object.
7. Nguồn thay đổi sau một lần gọi sẽ tạo snapshot/key mới; kết quả cũ vẫn là giá trị hợp lệ cho snapshot cũ.
8. Với **same key, successful non-null computation**, các caller concurrent của cùng map chia sẻ kết quả đã lưu.
9. Tổng dùng `BigInteger` để không overflow `long` khi cộng nhiều dòng; giá đơn vị giữ bằng `long` non-negative.

### 20.2. Chương trình Java 17 hoàn chỉnh

~~~java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class MemoizedPricingDemo {

    // Snapshot dòng hàng: chỉ giữ giá trị immutable.
    record Line(String sku, int quantity) {
        Line {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);

            if (sku.isEmpty() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record OrderSnapshot(List<Line> lines) {
        OrderSnapshot {
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    // Mutable source nhưng không lộ direct List/line references.
    static final class DraftOrder {
        private static final class MutableLine {
            String sku;
            int quantity;

            MutableLine(String sku, int quantity) {
                this.sku = sku;
                this.quantity = quantity;
            }
        }

        private final List<MutableLine> lines = new ArrayList<>();

        synchronized void addLine(String sku, int quantity) {
            Line checked = new Line(sku, quantity);
            lines.add(new MutableLine(
                checked.sku(), checked.quantity()
            ));
        }

        synchronized void changeQuantity(int index, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity <= 0");
            }
            lines.get(index).quantity = quantity;
        }

        synchronized void changeSku(int index, String sku) {
            Line checked = new Line(sku, lines.get(index).quantity);
            lines.get(index).sku = checked.sku();
        }

        // Mọi writer phải đi qua cùng lock này.
        synchronized OrderSnapshot snapshot() {
            List<Line> captured = lines.stream()
                .map(x -> new Line(x.sku, x.quantity))
                .toList();
            return new OrderSnapshot(captured);
        }
    }

    record PriceBook(long version, Map<String, Long> prices) {
        PriceBook {
            if (version < 0) {
                throw new IllegalArgumentException("version < 0");
            }
            Objects.requireNonNull(prices, "prices");

            for (Map.Entry<String, Long> e : prices.entrySet()) {
                String sku = Objects.requireNonNull(
                    e.getKey(), "price sku"
                );
                Long cents = Objects.requireNonNull(
                    e.getValue(), "price cents"
                );
                if (sku.isEmpty()
                        || !sku.equals(sku.strip().toUpperCase(Locale.ROOT))
                        || cents < 0) {
                    throw new IllegalArgumentException("Invalid price book");
                }
            }

            // Snapshot cấu trúc map; String/Long là immutable.
            prices = Map.copyOf(prices);
        }
    }

    // Key bao gồm chính dữ liệu tính toán, không chỉ ID mutable.
    record CacheKey(OrderSnapshot order, PriceBook priceBook) {
        CacheKey {
            Objects.requireNonNull(order, "order");
            Objects.requireNonNull(priceBook, "priceBook");
        }
    }

    record LineTotal(
        String sku,
        int quantity,
        long unitPriceCents,
        BigInteger lineAmountCents
    ) {
        LineTotal {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(lineAmountCents, "lineAmountCents");
        }
    }

    record Receipt(
        List<LineTotal> lines,
        BigInteger totalCents
    ) {
        Receipt {
            Objects.requireNonNull(lines, "lines");
            Objects.requireNonNull(totalCents, "totalCents");
            lines = List.copyOf(lines);
        }
    }

    // Functional core: không biết cache, lock, I/O hay thời gian.
    static Receipt computePure(CacheKey key) {
        List<LineTotal> amounts = key.order().lines().stream()
            .map(line -> {
                Long price = key.priceBook().prices().get(line.sku());
                if (price == null) {
                    throw new IllegalArgumentException(
                        "Unknown SKU: " + line.sku()
                    );
                }
                BigInteger lineAmount = BigInteger
                    .valueOf(price)
                    .multiply(BigInteger.valueOf(line.quantity()));

                return new LineTotal(
                    line.sku(), line.quantity(), price, lineAmount
                );
            })
            .toList();

        BigInteger total = amounts.stream()
            .map(LineTotal::lineAmountCents)
            .reduce(BigInteger.ZERO, BigInteger::add);

        return new Receipt(amounts, total);
    }

    // Cache là optimization wrapper, không mang quy tắc giá.
    static final class MemoizedPricing {
        private final ConcurrentHashMap<CacheKey, Receipt> cache =
            new ConcurrentHashMap<>();
        private final AtomicInteger computationCount =
            new AtomicInteger();

        Receipt price(DraftOrder draft, PriceBook priceBook) {
            Objects.requireNonNull(draft, "draft");
            Objects.requireNonNull(priceBook, "priceBook");

            // Snapshot trước: không dùng DraftOrder làm key.
            OrderSnapshot frozen = draft.snapshot();
            CacheKey key = new CacheKey(frozen, priceBook);

            return cache.computeIfAbsent(key, stable -> {
                // Counter chỉ để quan sát số lần computation.
                computationCount.incrementAndGet();
                return computePure(stable);
            });
        }

        int computationCount() {
            return computationCount.get();
        }

        int cacheSize() {
            return cache.size();
        }
    }

    public static void main(String[] args) {
        DraftOrder draft = new DraftOrder();
        draft.addLine(" java ", 2);
        draft.addLine("FP", 1);

        Map<String, Long> mutablePrices = new HashMap<>();
        mutablePrices.put("JAVA", 100L);
        mutablePrices.put("FP", 200L);

        PriceBook bookV1 = new PriceBook(1L, mutablePrices);
        MemoizedPricing memoized = new MemoizedPricing();

        Receipt first = memoized.price(draft, bookV1);
        Receipt repeated = memoized.price(draft, bookV1);

        System.out.println(first.totalCents());      // 400
        System.out.println(repeated.totalCents());   // 400
        System.out.println(memoized.computationCount()); // 1

        // Thay nguồn mutable SAU khi chốt snapshot đầu.
        draft.changeQuantity(0, 3);
        Receipt changedOrder = memoized.price(draft, bookV1);
        System.out.println(changedOrder.totalCents()); // 500
        System.out.println(first.totalCents());        // 400

        // Sửa nguồn map KHÔNG làm đổi PriceBook đã tạo.
        mutablePrices.put("JAVA", 900L);
        System.out.println(bookV1.prices().get("JAVA")); // 100

        // Publish một PriceBook snapshot khác.
        PriceBook bookV2 = new PriceBook(
            2L, Map.of("JAVA", 150L, "FP", 200L)
        );
        Receipt changedPrices = memoized.price(draft, bookV2);
        System.out.println(changedPrices.totalCents()); // 650
        System.out.println(memoized.computationCount()); // 3
    }
}
~~~

### 20.3. Vì sao key đúng khi DraftOrder đổi?

Trước mutation:

~~~text
OrderSnapshot([(JAVA,2),(FP,1)])
  + PriceBook(version=1, JAVA=100, FP=200)
  -> CacheKey A -> Receipt total=400
~~~

Sau `draft.changeQuantity(0,3)`:

~~~text
OrderSnapshot([(JAVA,3),(FP,1)])
  + PriceBook(version=1, JAVA=100, FP=200)
  -> CacheKey B != A -> Receipt total=500
~~~

Điểm quan trọng: **cache không giữ `DraftOrder` mutable**, chỉ giữ `OrderSnapshot` với các `Line` bất biến. Key A không đổi sau khi DraftOrder được sửa, nên entry cũ vẫn có nghĩa là “giá của giỏ trước lúc sửa”.

### 20.4. Vì sao thay bảng giá không ô nhiễm entry cũ?

`PriceBook` chụp `Map` bằng `Map.copyOf` và các phần tử `String`/`Long` đều immutable. Việc sau đó sửa `mutablePrices` không làm `bookV1` thay đổi. `bookV2` là object có giá trị khác; key chứa toàn `PriceBook`, nên key mới **không trùng** key cũ ngay cả khi nội dung book đổi mà version vô tình bị giữ nguyên.

**Đánh đổi:** khi một bảng giá có hàng trăm nghìn SKU, đưa cả Map vào `CacheKey.equals/hashCode` có thể rất tốn kém. Bản production có thể dùng **ID phiên bản bất biến được đảm bảo duy nhất** và một kho snapshot theo version, nhưng phải duy trì chính xác hợp đồng đã phân tích ở mục 19.

### 20.5. Vì sao synchronized snapshot có nghĩa?

Mọi method thay `DraftOrder.lines` và `DraftOrder.snapshot()` đều **synchronized trên cùng instance**. Khi một thread tạo snapshot, writer qua các method ấy không thể sửa list trong lúc snapshot đang đọc. Nhờ đó `sku` và `quantity` của mỗi dòng được đọc trong một **critical section chung**.

Không được cho caller truy cập trực tiếp `MutableLine` hoặc `List<MutableLine>` để viết mà không lấy lock; nếu mở API như vậy thì chứng minh này không còn đúng.

### 20.6. Giá trị Receipt không cho sửa cấu trúc

`Receipt` chứa `List.copyOf` của `LineTotal`. Mỗi `LineTotal` chỉ chứa `String`, `int`, `long` và `BigInteger`, đều là giá trị bất biến theo cách dùng trong bài. Vì thế caller không thể sửa Receipt bằng cách thay `DraftOrder`, sửa map giá cũ hay gọi `receipt.lines().add(...)`.

Một `Report` khác chứa `List<MutableDiscount>` sẽ đòi deep-copy/chuyển kiểu phần tử bổ sung, không thể chỉ lặp lại `List.copyOf`.

### 20.7. Computation counter không phải nghiệp vụ

`AtomicInteger` trong wrapper chỉ để **quan sát số lần cache miss được tính**. Nó có side effect đo lường; vì thế toàn bộ wrapper không phải một hàm thuần ở cấp triển khai. Nhưng **giá trị Receipt** vẫn bằng kết quả của `computePure` với cùng key khi cache hoạt động đúng.

Trên production, metric cũng cần có chi phí thấp và chính sách đo rõ; không được dùng counter này làm **ID duy nhất**, phí thanh toán hoặc chứng cứ exactly-once.

## 21. Một lần gọi và một snapshot: chọn semantics “as of”

Nếu người dùng sửa giỏ hàng **ngay trong lúc** giá đang được tính, hai lời gọi có thể chụp hai snapshot khác nhau:

~~~text
Thread A: draft.snapshot() -> quantity=2
Thread B: changeQuantity(3)
Thread C: draft.snapshot() -> quantity=3

Thread A tính với snapshot quantity=2
Thread C tính với snapshot quantity=3
~~~

Đây **không nhất thiết là lỗi**. Mỗi lời gọi đã tính nhất quán theo snapshot tại thời điểm nó có lock. Nhưng nếu API hứa **“kết quả phải phản ánh thay đổi vừa commit trước khi trả response”**, cần thêm một **giao thức kiểm version sau tính, retry hoặc transaction**.

### 21.1. Quy tắc chấp nhận snapshot cũ

Một hợp đồng hợp lý:

> Mỗi phép tính dùng một ảnh chụp giỏ hàng và bảng giá tại lúc bắt đầu xử lý; nếu người dùng sửa giỏ sau thời điểm chụp, yêu cầu tiếp theo sẽ tính theo ảnh chụp mới.

Với hợp đồng này, cache theo snapshot là đúng và dễ kiểm thử. Nếu cần tuyến tính hóa với một giao dịch cập nhật khác, phải thiết kế hơn mức `ConcurrentHashMap`.

### 21.2. Khi cần “latest only”

Có thể gắn một `revision` tăng mỗi khi draft đổi dưới lock, rồi sau khi tính **kiểm revision** còn giống lúc bắt đầu hay không; nếu khác, chụp/tính lại theo giới hạn retry. Nhưng:

- Phải bảo đảm revision và dữ liệu cập nhật **cùng giao thức đồng bộ**.
- Các retry có thể không kết thúc nếu nguồn liên tục thay đổi.
- Cần policy timeout/abort và semantics response.

Không nên mô tả một check “đọc version trước và sau” là atomic snapshot nếu các writer không tuân theo cùng giao thức.

## 22. JUnit: kiểm cùng khóa, mutable input và dữ liệu giá

Đặt class test **cùng package** với `MemoizedPricingDemo`. Ví dụ dưới dùng JUnit Jupiter 5; dependency và runner cần được cấu hình tại dự án thực tế.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class MemoizedPricingDemoTest {

    static MemoizedPricingDemo.DraftOrder draft() {
        var order = new MemoizedPricingDemo.DraftOrder();
        order.addLine(" java ", 2);
        order.addLine("FP", 1);
        return order;
    }

    static MemoizedPricingDemo.PriceBook prices() {
        return new MemoizedPricingDemo.PriceBook(
            1L, Map.of("JAVA", 100L, "FP", 200L)
        );
    }

    @Test
    void sameSnapshotReusesResult() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var first = memo.price(order, book);
        var second = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), first.totalCents());
        assertEquals(first, second);
        assertEquals(1, memo.computationCount());
        assertEquals(1, memo.cacheSize());
    }

    @Test
    void changingMutableInputCreatesDifferentKey() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var before = memo.price(order, book);
        order.changeQuantity(0, 3);
        var after = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), before.totalCents());
        assertEquals(BigInteger.valueOf(500), after.totalCents());
        assertEquals(2, memo.computationCount());
        assertEquals(2, memo.cacheSize());
    }

    @Test
    void changingSourceMapDoesNotChangePriceSnapshot() {
        Map<String, Long> mutable = new HashMap<>();
        mutable.put("JAVA", 100L);
        mutable.put("FP", 200L);

        var book = new MemoizedPricingDemo.PriceBook(1L, mutable);
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();

        var first = memo.price(order, book);
        mutable.put("JAVA", 900L);
        var second = memo.price(order, book);

        assertEquals(BigInteger.valueOf(400), second.totalCents());
        assertEquals(first, second);
        assertEquals(Long.valueOf(100), book.prices().get("JAVA"));
        assertEquals(1, memo.computationCount());
    }

    @Test
    void newPriceBookCreatesNewCacheEntry() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();

        var before = memo.price(order, prices());
        var version2 = new MemoizedPricingDemo.PriceBook(
            2L, Map.of("JAVA", 150L, "FP", 200L)
        );
        var after = memo.price(order, version2);

        assertEquals(BigInteger.valueOf(400), before.totalCents());
        assertEquals(BigInteger.valueOf(500), after.totalCents());
        assertEquals(2, memo.computationCount());
    }

    @Test
    void equalValueSnapshotsAreEqualKeys() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var a = draft();
        var b = draft();

        assertNotSame(a, b);
        assertEquals(a.snapshot(), b.snapshot());
        assertEquals(
            memo.price(a, prices()),
            memo.price(b, prices())
        );
        assertEquals(1, memo.computationCount());
    }

    @Test
    void cachedReceiptCannotBeModifiedViaCollection() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var receipt = memo.price(draft(), prices());

        assertThrows(
            UnsupportedOperationException.class,
            () -> receipt.lines().add(
                new MemoizedPricingDemo.LineTotal(
                    "X", 1, 1, BigInteger.ONE
                )
            )
        );
        assertEquals(BigInteger.valueOf(400), receipt.totalCents());
    }

    @Test
    void exceptionDoesNotBecomeCachedSuccess() {
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = new MemoizedPricingDemo.DraftOrder();
        order.addLine("UNKNOWN", 2);
        var book = prices();

        assertThrows(
            IllegalArgumentException.class,
            () -> memo.price(order, book)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> memo.price(order, book)
        );

        assertEquals(2, memo.computationCount());
        assertEquals(0, memo.cacheSize());
    }

    @Test
    void manyThreadsShareOneSuccessfulComputation()
            throws Exception {
        final int workers = 12;
        var memo = new MemoizedPricingDemo.MemoizedPricing();
        var order = draft();
        var book = prices();

        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Future<MemoizedPricingDemo.Receipt>> jobs =
                new ArrayList<>();

            for (int i = 0; i < workers; i++) {
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return memo.price(order, book);
                }));
            }

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();

            var expected = jobs.get(0).get(30, TimeUnit.SECONDS);
            for (var job : jobs) {
                assertEquals(
                    expected,
                    job.get(30, TimeUnit.SECONDS)
                );
            }

            assertEquals(BigInteger.valueOf(400), expected.totalCents());
            assertEquals(1, memo.computationCount());
            assertEquals(1, memo.cacheSize());
        } finally {
            start.countDown();  // Không bỏ worker chờ nếu test lỗi.
            pool.shutdownNow();
        }
    }

    @Test
    void pureComputeAndCachedComputeAgree() {
        var order = draft();
        var book = prices();
        var key = new MemoizedPricingDemo.CacheKey(
            order.snapshot(), book
        );

        var expected = MemoizedPricingDemo.computePure(key);
        var actual = new MemoizedPricingDemo.MemoizedPricing()
            .price(order, book);

        assertEquals(expected, actual);
    }
}
~~~

### 22.1. Những test trên chứng minh điều gì?

- `sameSnapshotReusesResult`: cùng giá trị đầu vào không tạo load mới sau lần thành công.
- `changingMutableInputCreatesDifferentKey`: thay input rồi gọi lại không nhận tổng cũ.
- `changingSourceMapDoesNotChangePriceSnapshot`: constructor bảo vệ alias map.
- `newPriceBookCreatesNewCacheEntry`: giá mới có key mới.
- `equalValueSnapshotsAreEqualKeys`: key dựa trên **giá trị**, không identity DraftOrder.
- `cachedReceiptCannotBeModifiedViaCollection`: không sửa được list của receipt.
- `exceptionDoesNotBecomeCachedSuccess`: mapper lỗi không được xem là cached success.
- `manyThreadsShareOneSuccessfulComputation`: các lời gọi cùng key trong một cache instance trả kết quả và count computation như mong đợi.
- `pureComputeAndCachedComputeAgree`: cache không làm đổi giá trị thuật toán.

### 22.2. Vì sao dùng CountDownLatch?

Nếu gửi 12 tác vụ rồi chạy lần lượt từng `future.get()`, nhiều tác vụ có thể thực hiện sau khi cache đã nóng; test sẽ không tạo đủ cơ hội tranh chấp. `ready` đảm bảo mỗi tác vụ tới điểm chờ, còn `start` phát tín hiệu đồng loạt.

Tuy nhiên, **một test concurrency pass không chứng minh mọi lịch chạy đều an toàn**. Nó là phép kiểm tra hữu ích của hợp đồng, cần được kết hợp với reasoning dựa trên API concurrency và với stress tests khi có yêu cầu.

### 22.3. Tránh test flaky

- Dùng **thời hạn đợi hữu hạn** cho `CountDownLatch` và `Future.get`.
- Giải phóng start latch trong `finally` ngay cả khi assertion trước đó lỗi.
- `shutdownNow` ở `finally` để không để rò executor của test.
- Không assert **thread name** hoặc thứ tự scheduler.
- Không assert milliseconds chính xác như một thuộc tính nghiệp vụ.
- Tách những test liên quan `Thread.sleep`, TTL, clock khỏi test logic thuần.

### 22.4. Kết quả không alias với mutable input

Test cho `Receipt` có thể còn mạnh hơn bằng cách **lưu expected bằng giá trị literal**, thay đổi DraftOrder/giá nguồn rồi assert tất cả field:

~~~java
var order = draft();
var book = prices();
var memo = new MemoizedPricingDemo.MemoizedPricing();
var receipt = memo.price(order, book);

order.changeSku(0, "OTHER");
order.changeQuantity(1, 50);

assertEquals("JAVA", receipt.lines().get(0).sku());
assertEquals(2, receipt.lines().get(0).quantity());
assertEquals(BigInteger.valueOf(400), receipt.totalCents());
~~~

Đây là dạng kiểm thử “sửa nguồn sau khi cache” chứng minh **snapshot không rò alias**. Nếu chỉ `assertEquals(receipt, receipt)`, test sẽ vô nghĩa vì cùng object reference.

## 23. Kiểm thử race với cập nhật: phân biệt hai loại nhất quán

`DraftOrder.snapshot()` đã synchronized, nên test với writer thread có thể kiểm rằng mỗi snapshot tương ứng **một trạng thái hoàn chỉnh được publish bởi các method đồng bộ**.

Ví dụ nếu một thao tác nghiệp vụ cần thay **cả SKU và quantity** một lần, nên cung cấp:

~~~java
// Sơ đồ method trên DraftOrder nếu cần một cập nhật nguyên tử:
// synchronized void changeLine(int i, String sku, int quantity) {
//     // validate cả hai trước
//     // sửa cả sku và quantity trong cùng critical section
// }
~~~

Nếu caller thực hiện `changeSku` rồi `changeQuantity` qua **hai lần gọi riêng**, snapshot có thể nhìn thấy trạng thái **ở giữa hai method**. Lock vẫn hoạt động đúng; lỗi nằm ở **định nghĩa transaction nghiệp vụ**. Một phép cập nhật hai trường cần atomicity thì phải gom vào cùng một operation.

### 23.1. Test lịch thực thi với bản ghi phiên bản

Khi cần chắc chắn rằng snapshot chỉ có những tổ hợp `(sku,qty)` hợp lệ, hãy thiết kế fake DraftOrder có method `changeLine` atomic rồi chạy writer/reader nhiều lần. Assert snapshot thuộc tập:

~~~text
("JAVA", 2)
("FP", 3)
~~~

không phải tổ hợp lai:

~~~text
("JAVA", 3)
("FP", 2)
~~~

Nếu implementation thực sự có một operation atomic đổi cả hai, reader dùng cùng lock sẽ không quan sát trạng thái lai.

### 23.2. “Luôn dữ liệu mới nhất” là hợp đồng mạnh hơn

Ngay cả khi `snapshot()` nhất quán, một request có thể bắt đầu trước lần publish mới rồi hoàn thành sau. Nếu hệ thống cần loại bỏ mọi response “cũ” sau commit, phải dùng một **protocol kiểm phiên bản/linearizable read** thay vì hy vọng test scheduler sẽ luôn chạy theo thứ tự mong muốn.

### 23.3. Bộ test hiệu năng không được ảnh hưởng trực tiếp correctness test

Nếu đặt một `Thread.sleep(20)` trong computation để “bắt race”, test có thể chậm và vẫn không kiểm đủ interleavings. Dùng barrier/latch để điều phối các điểm quan trọng, kiểm thuộc tính sau khi kết thúc; chỉ dùng delay ngắn khi thực sự có nguyên nhân được ghi rõ, không làm oracle chính.

## 24. Property-based và metamorphic tests cho memoization

Một case study có thể có nhiều triệu cách kết hợp SKU, quantity, bảng giá, phiên bản. Property-based testing giúp kiểm những quan hệ tổng quát hơn một fixture cố định.

### 24.1. Property 1: cached/uncached equivalence

\[
\operatorname{memoized}(x,p)
=\operatorname{pureCompute}(\operatorname{snapshot}(x),p)
\]

với input và price book hợp lệ, **được cố định khi so**. Hàm cached có thể có state nội bộ, nhưng **giá trị Receipt** phải bằng.

### 24.2. Property 2: ổn định trước mutation sau khi chụp

~~~text
s1 = snapshot(draft)
r1 = memoized.price(draft, book)
mutate(draft)

assert r1 unchanged
assert s1 unchanged
assert memoized.price(draft, book) == pureCompute(snapshot(draft), book)
~~~

Với các input đã thay đổi nhưng **giá trị cuối tình cờ giống**, có thể không có entry mới; điều đó vẫn đúng nếu key và result theo equality ổn định. Không đặt một property sai rằng **mỗi lời gọi setter luôn phải làm tăng cache size**.

### 24.3. Property 3: thứ tự đầu vào

Trong case study, `Receipt.lines` giữ thứ tự dòng hàng theo snapshot. Do đó:

~~~text
price([(A,1),(B,1)],book).lines
    có thể khác
price([(B,1),(A,1)],book).lines
~~~

Ngay cả khi `totalCents` giống nhau. Không khẳng định hoán vị đầu vào giữ **toàn bộ Receipt** bằng nhau nếu thứ tự dòng là một phần hợp đồng.

Nếu cần coi giỏ hàng là **multiset**, hãy chuẩn hóa thứ tự dòng trước khi tạo key và đảm bảo xử lý duplicate SKU đúng với quy tắc nghiệp vụ. Nhưng đó là một **thay đổi mô hình**, không chỉ tối ưu cache.

### 24.4. Property 4: bảng giá khác nhưng version giống

Vì `CacheKey` chứa `PriceBook` **đầy đủ**, hai PriceBook có cùng `version=1` nhưng giá khác nhau vẫn tạo key khác trong ví dụ. Đây là test tốt để bắt mutant “bỏ map khỏi key, chỉ giữ version” khi chưa có bảo đảm version duy nhất.

### 24.5. Property 5: lỗi không trở thành giá trị giả

Với SKU không có trong bảng giá, `computePure` ném `IllegalArgumentException`. Wrapper phải không cache một Receipt mặc định tổng 0 hoặc chuyển lỗi thành `Optional.empty()` nếu hợp đồng yêu cầu báo lỗi.

### 24.6. Property 6: gọi song song

Cho N caller cùng một immutable key, mọi caller hoàn thành thành công phải nhận **giá trị tương đương**. Với implementation `computeIfAbsent` không eviction và mapping trả non-null, `computationCount` cho key đầu tiên từ cache rỗng là 1 sau khi tất cả caller hoàn tất.

Khi có eviction/TTL, property “tính đúng một lần” **không còn đúng trên toàn vòng đời**; phải định nghĩa theo **một đợt concurrent miss** hoặc thời gian tồn tại entry.

## 25. Các sai lầm có tính hệ thống khi triển khai cache

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Dùng `HashMap` global không đồng bộ | Race khi nhiều thread đọc/ghi | Dùng cache thích hợp, lock hoặc `ConcurrentHashMap` |
| Dùng `containsKey` rồi `put` trên concurrent map | Hai thread cùng tính khi miss | Dùng `computeIfAbsent` hoặc single-flight |
| Dùng `List`/POJO mutable làm key | Hash/equality đổi sau khi insert | Chụp key bất biến |
| Dùng `record` chứa List mutable không copy | Key vẫn có alias mutable | Copy collection, chuyển mutable elements |
| Dùng `this`/object identity làm key khi kết quả phụ thuộc content | Mutation có thể khiến cache trả stale | Key theo giá trị đủ phụ thuộc |
| Key chỉ có ID nhưng computation đọc cấu hình hiện tại | Cấu hình đổi mà cache vẫn trả cũ | Đưa version/snapshot vào key |
| Key version mới nhưng mapper đọc dữ liệu live khác version | Ghi kết quả nhầm phiên bản | Tính trực tiếp từ immutable snapshot |
| Value là `ArrayList` trả trực tiếp | Caller làm bẩn cache chung | Lưu immutable value hoặc copy khi get |
| Dùng TTL để bảo đảm chính xác ngay sau update | Stale cho tới lúc hết TTL | Version/invalidation với giao thức rõ |
| Gọi `cache.clear()` giữa in-flight computations rồi tin cache sạch | Computation cũ có thể ghi lại | Versioned keys/generation hoặc protocol |
| Cache mọi exception mãi mãi | Lỗi transient trở thành hỏng kéo dài | Error policy, eviction/short retry, Result có kiểu |
| Cache `Optional.empty()` từ database live mãi | Không thấy record vừa được tạo | Negative-cache TTL/version/invalidation |
| Mapper làm I/O dài trong `computeIfAbsent` | Contention và block cập nhật | Single-flight future + executor/lifecycle phù hợp |
| Mapper cập nhật đệ quy cùng map | Có thể lỗi hoặc deadlock | Không recursive map update; cache hỗ trợ cycle |
| Cache vô hạn số key | Memory leak dạng logic, GC pressure | Maximum size/weight/expiry |
| Chỉ nhìn hit ratio | Che miss latency và blocking | Đo p95/p99/load duration/memory |
| Dùng kết quả memoized để cấp ID | Đổi nghiệp vụ không có tính thuần | Tách side effect, đừng memoize |
| Dùng `computeIfAbsent` làm exactly-once payment | Cache không có distributed transaction | Idempotency/transaction ở external system |
| Dùng cache key không chứa tenant/locale/currency | Rò dữ liệu hoặc áp sai quy tắc | Include context ảnh hưởng giá trị |
| Kiểm test “same object reference” thay vì giá trị | Bỏ sót alias hoặc kết quả sai | So immutable value, kiểm nguồn |
| Benchmark hot key bằng loop duy nhất | Không phản ánh key distribution thực | Đo cold/hot/mixed, concurrency, eviction |

### 25.1. Ngữ cảnh bảo mật và quyền truy cập cũng là dependency

Ví dụ một hàm tạo báo cáo cho user:

~~~java
Report reportFor(String documentId, UserContext currentUser);
~~~

Nếu kết quả đã được **lọc theo quyền của currentUser**, cache chỉ theo `documentId` có thể trả **báo cáo của user A cho user B**. Cần:

- Xác định tài liệu gốc có thực sự độc lập quyền không.
- Phân lớp cache dữ liệu công khai và cache kết quả đã được cấp quyền.
- Đưa context **ảnh hưởng đến kết quả** vào key hoặc kiểm tra lại quyền ở tầng thích hợp.
- Có chính sách thu hồi khi quyền, vai trò hoặc policy đổi.

Memoization của dữ liệu chứa thông tin người dùng là một quyết định **security boundary**, không chỉ là tối ưu CPU.

### 25.2. Locale, timezone và rounding policy

Hàm format có thể phụ thuộc:

~~~text
format(amount, currency, locale, roundingMode, policyVersion)
~~~

Nếu key chỉ chứa `amount`, cùng giá trị số có thể tạo các chuỗi hiển thị khác nhau theo locale/currency. Thời gian cũng vậy: timezone, calendar, DST policy có thể ảnh hưởng. Một phép tính chỉ được coi là thuần **khi mọi phụ thuộc đã được đưa thành input bất biến**.

### 25.3. Thay đổi mã nguồn thuật toán cũng thay đổi hàm

Một cache có vòng đời vượt qua **nhiều bản deploy** (ví dụ Redis hoặc persistent cache) có thể giữ kết quả của thuật toán cũ. Cần một `algorithmVersion`/schema version hoặc chiến lược migration/invalidation nếu cách tính đã đổi.

Trong cache in-memory đơn JVM, restart thường xóa entries, nhưng không nên áp dụng giả định đó cho cache phân tán.

## 26. Khi nào không nên memoize?

Memoization có lợi khi **cùng input gặp lặp lại**, phép tính đủ đắt, đầu vào tương đối dễ chụp giá trị, kết quả có thể lưu an toàn và bộ nhớ cho phép.

Không nên mặc định bật nếu:

- Hàm cực rẻ, còn chi phí hashing/snapshot lớn hơn chi phí tính.
- Không gian khóa gần như vô hạn và tỉ lệ hit thấp.
- Kết quả lớn hoặc giữ object graph/tài nguyên đắt đỏ.
- Input/logic phụ thuộc trạng thái thay đổi liên tục mà chưa có version/invalidation.
- Side effect là một phần bắt buộc của mỗi lời gọi.
- Kết quả chứa mutable entity/lazy ORM hoặc đối tượng request-bound.
- Tính đúng đắn yêu cầu always-fresh theo transaction mà cache layer không có protocol hỗ trợ.
- Lỗi retry/cancellation/timeout của computation quá phức tạp so với lợi ích.

### 26.1. Quyết định theo dữ liệu đo được

Trước khi memoize, hãy đo:

~~~text
Without cache:
  calls/second, time per calculation, GC

With cache:
  hit rate
  cost to snapshot/hash key
  number of distinct keys
  memory per entry
  hit latency vs miss latency
  contention on same/hot keys
  eviction/expiration behavior
  correctness with mutable source and version updates
~~~

Một cache tăng throughput nhưng làm p99 latency tăng hoặc giữ bản ghi stale ngoài chính sách vẫn **không đạt yêu cầu sản phẩm**.

### 26.2. Khi dữ liệu đổi quá thường xuyên

Nếu cứ sau mỗi lần gọi lại phải invalidate tất cả entries, memoization ít có cơ hội hit. Khi đó có thể tốt hơn nếu:

- Tính toán trực tiếp.
- Gom/batch cùng loại request để chỉ tính một lần trong một transaction.
- Tạo snapshot theo chu kỳ đã định nghĩa rồi tính trên bản snapshot ấy.
- Tái cấu trúc thuật toán, dùng incremental computation hoặc precomputation với semantics rõ.

### 26.3. Giữ API tách bạch

Một thiết kế dễ kiểm thử:

~~~java
// Pure core: không biết cache.
static long square(long x) {
    return Math.multiplyExact(x, x);
}

// Wrapper: state cache là optimization riêng.
static java.util.function.LongUnaryOperator memoizedSquares() {
    java.util.concurrent.ConcurrentHashMap<Long, Long> cache =
        new java.util.concurrent.ConcurrentHashMap<>();

    return x -> cache.computeIfAbsent(
        x,
        key -> square(key)
    );
}
~~~

Wrapper ở đây có cache **mỗi lần gọi factory tạo một instance riêng**. Với một key `long` rất nhiều giá trị khác nhau, boxing và tăng bộ nhớ có thể khiến ví dụ kém hiệu quả hơn gọi thẳng `square`. Nó minh họa ranh giới thiết kế, **không phải tối ưu được khuyến nghị cho hàm bình phương**.

### 26.4. Đánh đổi giữa độ chính xác và hiệu năng

Một key nhỏ `(id,version)` có thể nhanh hơn key snapshot đầy đủ, nhưng chỉ đúng nếu version đảm bảo **mỗi state bất biến một identity duy nhất** trong phạm vi cache. Nếu không chứng minh được giao thức version, việc giữ snapshot đầy đủ và chịu chi phí hash có thể hợp lý hơn cho một module nhỏ.

Mục tiêu không phải cache nhanh bằng mọi giá mà là **cache giữ nguyên nghĩa của hàm**; sau đó tối ưu dựa trên benchmark.

## 27. Bài tập thực hành có lời giải

### Bài 1 — Phân biệt memoization và cache dữ liệu live

Hàm `multiply(x,y)` trả tích số nguyên và hàm `currentBalance(accountId)` truy vấn database. Hàm nào phù hợp với memoization trực tiếp hơn?

**Lời giải:** `multiply` nếu miền số học/overflow được định nghĩa và phép tính đủ đắt để đáng cache, bởi kết quả chỉ phụ thuộc hai đối số. `currentBalance` phụ thuộc trạng thái database, nên cần snapshot/version, TTL và hợp đồng freshness hoặc không cache. Memoize số học rẻ cũng có thể **không hiệu quả về tốc độ**, dù đúng về ngữ nghĩa.

### Bài 2 — Một key mutable trong HashMap

~~~java
List<String> key = new ArrayList<>(List.of("A"));
Map<List<String>, Integer> cache = new HashMap<>();
cache.put(key, 10);
key.add("B");
~~~

**Câu hỏi:** vì sao `cache.get(key)` có thể không còn thấy entry?

**Lời giải:** `List.hashCode()` phụ thuộc nội dung. Thêm phần tử có thể đổi hash sau `put`, làm khóa rơi vào bucket không tương ứng với hash mới. Dùng `List.copyOf(key)` làm key trong lúc đưa vào cache và không giữ mutable element trong list.

### Bài 3 — Dùng ConcurrentHashMap có sửa được key mutable?

Nếu đổi `HashMap` thành `ConcurrentHashMap`, bài 2 có hết lỗi không?

**Lời giải:** **Không.** ConcurrentHashMap bảo vệ cấu trúc map khi truy cập nhiều luồng, nhưng không đóng băng List dùng làm key. Phải tạo **khóa bất biến theo giá trị**.

### Bài 4 — Record chứa List

~~~java
record Key(List<String> tags) {}
~~~

**Câu hỏi:** Key có tự bất biến vì là record không?

**Lời giải:** Không. Component reference là final, nhưng List có thể thay đổi. Dùng:

~~~java
record Key(List<String> tags) {
    Key {
        tags = List.copyOf(tags);
    }
}
~~~

Với `String` immutable, khóa ổn định ở mức cấu trúc và phần tử. Với `List<MutableTag>`, phải chụp từng Tag thành kiểu bất biến.

### Bài 5 — Mất dependency trong key

Một hàm giá phụ thuộc `(sku, quantity, catalogVersion)`, nhưng key chỉ là `(sku, quantity)`. Khi giá đổi, điều gì xảy ra?

**Lời giải:** Hai đầu vào có giá cần trả khác nhau bị coi **cùng key**, nên cache có thể trả giá cũ. Đưa version/snapshot bảng giá vào key và tính từ đúng snapshot đó, hoặc dùng invalidation có giao thức đảm bảo.

### Bài 6 — Version đúng nhưng computation sai

Key `(sku,quantity,version=10)`, mapper đọc `catalog.getCurrentPrice(sku)` sau khi giá đã lên version 11. Key ổn định đã đủ đúng chưa?

**Lời giải:** Chưa. Kết quả ghi dưới key version 10 có thể lấy từ dữ liệu version 11. Cần truy xuất **giá của đúng snapshot version 10**, không đọc trạng thái live không ràng buộc với key.

### Bài 7 — Snapshot không atomic

Một writer cập nhật `sku` rồi `quantity` trong hai field khác nhau; reader đọc tuần tự để tạo record key. Dù record bất biến sau constructor, vấn đề gì vẫn còn?

**Lời giải:** Record có thể chứa tổ hợp **chưa từng là trạng thái hợp lệ của một giao dịch**, nếu writer xen vào giữa. Phải chụp dưới lock chung, immutable snapshot được publish an toàn hoặc transaction/version protocol chính xác.

### Bài 8 — Mutable value

~~~java
ConcurrentHashMap<String, List<Integer>> cache =
    new ConcurrentHashMap<>();
cache.put("K", new ArrayList<>(List.of(1, 2)));
cache.get("K").add(3);
~~~

**Lời giải:** Caller đã thay đổi chính value lưu trong cache. Map thread-safe không bảo vệ List. Dùng `List.copyOf` khi lưu hoặc trả defensive copy phù hợp, và kiểm từng mutable element nếu có.

### Bài 9 — Check-then-act

Tại sao chuỗi `if (!cache.containsKey(k)) cache.put(k, f(k))` có thể tính `f(k)` hai lần dù `cache` là ConcurrentHashMap?

**Lời giải:** Hai thread có thể cùng nhìn thấy `k` absent trước khi thread nào put; **toàn bộ chuỗi không atomic**. Dùng `computeIfAbsent(k, ...)` hoặc single-flight khi cần một computation cho concurrent miss.

### Bài 10 — `computeIfAbsent` trả null

Nếu mapping function trả `null`, ConcurrentHashMap có lưu entry cho key không?

**Lời giải:** **Không.** ConcurrentHashMap không cho null value. Nếu muốn cache “không tìm thấy” như một trạng thái bình thường, có thể dùng `Optional.empty()` **làm một value non-null**, kèm freshness policy.

### Bài 11 — Exception trong mapping function

Một mapper ném `IllegalArgumentException` cho SKU không tồn tại. Lần gọi sau cùng key có thể tính lại không?

**Lời giải:** Có. Mapping không được tạo do exception, nên lần gọi sau có thể thực hiện computation mới. Trong case study, hai lần lỗi cùng key làm `computationCount` tăng hai lần và `cacheSize` vẫn 0.

### Bài 12 — Negative caching có vấn đề gì?

Hôm nay user `"U9"` chưa tồn tại, nên cache lưu `Optional.empty()`. Ngày mai user U9 được tạo, cache vẫn trả empty. Sai ở đâu?

**Lời giải:** Một kết quả vắng mặt được lấy từ **nguồn live** đã bị lưu quá lâu mà không có invalidation/TTL/version. Negative caching cần chính sách freshness như caching giá trị có mặt.

### Bài 13 — Cache stampede

100 threads gọi một hàm rất đắt cùng key khi cache còn rỗng. `ConcurrentHashMap.get` rồi `put` có bảo đảm chỉ tính một lần không?

**Lời giải:** Không. Dùng `computeIfAbsent` cho computation đồng bộ không quá dài hoặc **single-flight Future** để mọi caller cùng đợi một computation. Cần định nghĩa xử lý error/timeout/cancellation.

### Bài 14 — Có phải một cache single-flight luôn exactly-once?

Một process dùng `ConcurrentHashMap<K,Future<V>>` để gửi email. Có thể kết luận mọi email trên toàn cluster được gửi đúng một lần không?

**Lời giải:** Không. Cache chỉ kiểm soát các caller thuộc cùng instance/process trong phạm vi hiệu lực. Crash, restart, node khác hoặc retry có thể gửi lặp; cần idempotency key và giao thức giao dịch ở hệ thống gửi email.

### Bài 15 — Đệ quy và `computeIfAbsent`

Đoạn `memo.computeIfAbsent(n,k -> fib(k-1)+fib(k-2))` có an toàn tự động trên ConcurrentHashMap không?

**Lời giải:** Không nên giả định. Mapping function không được cập nhật đệ quy map theo cách trái hợp đồng; đệ quy lồng nhau có thể gây `IllegalStateException`, block hoặc lỗi logic. Dùng dynamic programming local hoặc cơ chế cache được thiết kế hỗ trợ recursion/cycle.

### Bài 16 — Invalidation race

Thread A đang tính giá cũ, thread B đổi giá và gọi `cache.remove(key)`, sau đó A chèn kết quả cũ. `remove` đã đủ chưa?

**Lời giải:** Chưa. In-flight computation có thể ghi lại stale value. Dùng key theo snapshot/version, generation hoặc một giao thức invalidation có điểm đồng bộ rõ; request mới phải dùng snapshot mới.

### Bài 17 — Cache size tăng không giới hạn

Một service nhận request với ID ngẫu nhiên hầu như không lặp. Cache có hit ratio gần 0 nhưng vẫn lưu mỗi result. Có nên memoize không?

**Lời giải:** Thường không hiệu quả: chi phí key/hash/memory/GC có thể vượt lợi ích. Cần đánh giá workload thực, giới hạn size/weight/TTL nếu vẫn cache, hoặc tính trực tiếp.

### Bài 18 — TTL không bảo đảm freshness tức thì

TTL 5 phút, bảng giá đổi sau 10 giây. Yêu cầu giá mới bắt buộc áp dụng ngay sau commit. TTL đã đủ chưa?

**Lời giải:** Không. TTL chỉ giới hạn **tuổi thọ entry** theo chính sách; entry vẫn có thể stale trong 4 phút 50 giây. Cần versioned snapshot hoặc invalidation/transaction protocol đáp ứng đúng yêu cầu.

### Bài 19 — Safe publication

Một thread khởi tạo mutable `Result`, put vào ConcurrentHashMap, rồi tiếp tục sửa một `ArrayList` bên trong Result. Thread khác đọc có chắc luôn thấy snapshot ổn định không?

**Lời giải:** Không. Publication qua map giúp nhìn thấy trạng thái được xây dựng trước put, không biến các mutation **sau publication** thành thread-safe. Hoàn thiện immutable result trước khi publish hoặc đồng bộ đầy đủ các read/write sau đó.

### Bài 20 — Cùng một DraftOrder khác thời điểm

Trong case study, `DraftOrder` có quantity 2, tính Receipt 400. Sau `changeQuantity(0,3)` tính lại ra 500. Vì sao không cần xóa key cũ ngay để đảm bảo đúng?

**Lời giải:** Key cache là **OrderSnapshot bất biến**, không phải tham chiếu tới DraftOrder. Snapshot cũ và mới là hai key khác nhau; entry cũ vẫn đúng cho snapshot cũ. Tuy vậy, phải **dọn bộ nhớ** khi các snapshot cũ không còn hữu ích.

### Bài 21 — Hai PriceBook cùng version nhưng khác giá

Hai bảng giá đều `version=7`, nhưng `"JAVA"` lần lượt có giá 100 và 150. Case study có thể phân biệt không?

**Lời giải:** Có, vì `CacheKey` chứa **toàn bộ PriceBook** gồm version và map immutable. Nếu production chỉ lưu version trong key, phải bảo đảm một version không bao giờ trỏ tới hai bảng giá khác nhau trong phạm vi cache.

### Bài 22 — Test đa luồng có tính quyết định không?

Một test gọi `memo.price` 12 lần và thấy kết quả đúng. Có cần assert **thread số 1 phải tính trước thread số 2** không?

**Lời giải:** Không. Lịch scheduler không phải hợp đồng. Test nên assert **giá trị Receipt bằng nhau**, cache chứa một entry và có một computation thành công cho cùng key; dùng barrier để tăng cơ hội concurrent miss và thời hạn đợi hữu hạn.

### Bài 23 — Đầu ra có thứ tự

`OrderSnapshot` dùng `List<Line>` theo thứ tự nhập. Hai giỏ có cùng dòng nhưng thứ tự ngược nhau có thể có `Receipt.equals` khác. Có phải cache sai?

**Lời giải:** Không nếu **thứ tự dòng là một phần hợp đồng** của Receipt. Nếu nghiệp vụ coi giỏ là multiset, cần canonicalize order/merge duplicate theo một quy tắc riêng. Đừng đổi định nghĩa equality chỉ để tăng hit ratio khi chưa đổi domain semantics.

### Bài 24 — Test cached so pure

Đề xuất một property test quan trọng nhất cho memoization.

**Lời giải:** Với mọi `CacheKey` hợp lệ, `memoized(key)` phải trả **giá trị tương đương `computePure(key)`**, kể cả sau những chuỗi truy cập cache khác, miễn các dependency trong key đã cố định. Bổ sung test key snapshot không đổi sau source mutation, kết quả immutable và lỗi không biến thành thành công.

### Bài 25 — Phụ thuộc theo user

Một hàm `renderDashboard(documentId, userRole)` lọc thông tin khác nhau cho role `"admin"` và `"viewer"`. Cache chỉ theo `documentId` có nguy cơ gì?

**Lời giải:** Rò dữ liệu hoặc trả sai dashboard giữa quyền truy cập khác nhau. Phải đưa **context quyền ảnh hưởng đến output** vào key hoặc phân tách cache và kiểm quyền ở ranh giới phù hợp; policy đổi cần version/invalidation.

### Bài 26 — Mô hình chi phí

Giả sử `C=5 ms`, `H=0.1 ms`, `M=0.05 ms` và hit ratio `p=0.8`. Trong mô hình đơn giản của mục 17, thời gian bình quân với cache là bao nhiêu?

**Lời giải:**

\[
H+M+(1-p)C
=0.1+0.05+0.2\times5
=1.15\text{ ms}.
\]

Đây chỉ là một **ước lượng lý tưởng**. Khi nhiều thread tranh cùng key hoặc miss đụng I/O chậm, p99 và throughput có thể khác nhiều.

## 28. Checklist thiết kế và kiểm thử memoization an toàn

### 28.1. Đúng đắn về giá trị

1. **Phép tính có thực sự thuần trong miền đầu vào đã mô tả không?** Có clock, random, database, cấu hình live hoặc trạng thái global ẩn?
2. **Key chứa đủ mọi phụ thuộc quyết định output chưa?** Tenant, locale, currency, pricing policy, algorithm version?
3. **Cùng key có luôn dẫn tới cùng output theo snapshot đã định nghĩa không?**
4. **Có phân biệt input object identity với input value không?**
5. **Key có stable `equals`/`hashCode` trong vòng đời entry không?**
6. **Có nested mutable collection/element bên trong record key không?** Đã copy đủ sâu?
7. **Snapshot đầu vào có nhất quán không?** Mọi writer có tuân thủ lock/transaction/version?
8. **Computation có đọc đúng snapshot tương ứng key không?** Hay vẫn đọc live service?
9. **Output có immutable không?** Có rò `List`, `Map`, array hoặc entity mutable không?
10. **Result error/absence có mô hình có kiểu rõ chưa?** Không che lỗi thành cache hit sai.

### 28.2. Đúng đắn khi đa luồng

11. **Dùng concurrent map/lock phù hợp chưa?** Có race do check-then-act?
12. **Có cần single-flight khi cùng key miss không?** `computeIfAbsent` hay Future phù hợp?
13. **Computation có blocking lâu trong mapping function không?** Có contention trên map?
14. **Có phép cập nhật đệ quy vào cùng cache không?** Có nguy cơ cycle/deadlock?
15. **Value có được tạo xong trước khi publish không?** Có mutation sau publish không đồng bộ?
16. **In-flight computation có thể ghi stale entry sau invalidation không?**
17. **Version/policy snapshot có được publish atomically và dùng đồng nhất không?**
18. **Thời điểm request được phép nhìn snapshot cũ đã được định nghĩa chưa?**
19. **Exception, cancellation, timeout của waiting callers có chính sách riêng không?**
20. **Có tránh dùng cache làm cơ chế exactly-once cho I/O bắt buộc không?**

### 28.3. Tài nguyên và kiểm thử

21. **Không gian khóa lớn bao nhiêu?** Có maximum size/weight/TTL/eviction?
22. **Số entry theo các version cũ được dọn thế nào?**
23. **Có kiểm soát kích thước key/value và retained object graph không?**
24. **Đã đo chi phí snapshot/hash/equality chưa?** Cache có thực sự rẻ hơn tính lại?
25. **Hit ratio có phản ánh workload thực không?** Hot/cold/mixed keys và concurrency?
26. **Có theo dõi p95/p99, load time, failures, contention, heap và GC không?**
27. **Có test same-key multi-thread với barrier và timeout hữu hạn không?**
28. **Có test mutable input sau khi cache không?** Key cũ và result cũ phải giữ nguyên.
29. **Có test mutable source map sau khi tạo PriceBook không?**
30. **Có test fail không ghi entry và retry policy không?**
31. **Có test cached vs pure output và equality của hai snapshot khác object nhưng cùng giá trị không?**
32. **Có thử mutation test bỏ defensive copy hoặc bỏ component khỏi key không?**
33. **Nếu cache TTL/version đổi, có test freshness theo thời gian/phiên bản không?**
34. **Có tách correctness test khỏi benchmark và stress test không?**
35. **Có tài liệu hóa mọi đánh đổi về consistency, memory và latency không?**

## 29. Tổng kết: hiệu năng chỉ có giá trị khi giữ nguyên ngữ nghĩa

Memoization là một trong những kỹ thuật nối kết **Functional Programming** với **thiết kế hệ thống hiệu năng cao**: một phép tính thuần trên dữ liệu bất biến có thể được tính một lần và tái sử dụng, giúp giảm CPU, bộ nhớ trung gian và độ trễ trong các workload có input lặp lại.

Nhưng khi chuyển vào Java đa luồng với nguồn dữ liệu có thể thay đổi, cần suy luận theo **ba tầng độc lập**:

~~~text
1. SEMANTICS
   Pure computation + full dependencies
   cùng key  => cùng giá trị kết quả
                 |
                 v
2. OWNERSHIP
   Immutable key snapshot + immutable value
   không có mutable alias ngoài
                 |
                 v
3. CONCURRENCY / LIFECYCLE
   Atomic insertion + safe publication
   single-flight, errors, invalidation, bounds
                 |
                 v
   Cache trả kết quả đúng, dùng tài nguyên có kiểm soát
~~~

`ConcurrentHashMap.computeIfAbsent` là công cụ tốt để tránh nhiều thread tự tạo mapping cho cùng key thành công; nó **không tự đảm bảo** key/value bất biến, snapshot nhất quán, tính thuần của phép tính, độ mới của dữ liệu, TTL, memory bound, hay exactly-once cho I/O ngoài JVM.

Để tránh sai sót, hãy **đặt tất cả dependency vào dữ liệu bất biến**: chụp đầu vào dưới một giao thức nhất quán, chuyển mutable objects thành immutable value records, đưa snapshot hoặc version thực sự hợp lệ vào key, tính result không có side effect, và publish result bất biến. Nếu nguồn thay đổi, **key mới phản ánh trạng thái mới**; entry cũ vẫn có nghĩa theo snapshot cũ nhưng cần chính sách dọn bộ nhớ.

Cuối cùng, đo đúng bài toán thực: tốc độ tính, chi phí hash/snapshot, hit ratio, contention, tail latency và GC. Memoization chỉ là **một lựa chọn tối ưu**, không phải nguyên tắc phải áp dụng mọi nơi. Nền tảng bền vững là **hàm dễ suy luận, dữ liệu được sở hữu rõ, đồng bộ hóa đúng hợp đồng và tài nguyên được quản lý có chủ đích**.





