# Lựa chọn bất biến toàn phần hoặc thay đổi cục bộ có đóng gói

Trong lập trình hàm, **dữ liệu bất biến** giúp ta suy luận dễ hơn: cùng một giá trị không bất ngờ thay đổi giữa hai lần đọc, một hàm thuần không âm thầm sửa dữ liệu của nơi gọi, và việc tái cấu trúc phép tính thường ít gây lỗi do aliasing. Nhưng từ đó không suy ra rằng **mọi biến tạm, bộ đệm hay đối tượng trong toàn bộ hệ thống đều phải bị cấm thay đổi**.

Giả sử cần tính tổng giá trị của một đơn hàng. Hai cách sau có thể biểu diễn cùng một phép biến đổi:

~~~java
long totalCents = lines.stream()
    .mapToLong(line -> Math.multiplyExact(
        line.unitPriceCents(), line.quantity()
    ))
    .reduce(0L, Math::addExact);
~~~

~~~java
long totalCents = 0L;
for (OrderLine line : lines) {
    long lineTotal = Math.multiplyExact(
        line.unitPriceCents(), line.quantity()
    );
    totalCents = Math.addExact(totalCents, lineTotal);
}
~~~

Trong ví dụ, `OrderLine` là một record miền bất biến có các accessor `unitPriceCents()` và `quantity()`. Biến `totalCents` trong vòng lặp thứ hai **được gán lại**, nhưng nếu nó nằm trong phương thức, không bị lộ ra ngoài, và kết quả chỉ phụ thuộc input, thì **hàm bao ngoài vẫn có thể thuần từ góc nhìn caller**. Trái lại, một pipeline `stream.map(...)` trông rất “functional” nhưng gọi `repository.save(...)` hoặc sửa danh sách dùng chung trong callback vẫn có tác dụng phụ.

Bài thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**, trong đó ta học tư duy hàm ở mức mô hình ngôn ngữ: pure function, bất biến, hàm bậc cao, hợp thành, lazy evaluation và ranh giới hiệu ứng. Trọng tâm ở đây là **chọn đúng ranh giới bất biến**: khi nào cần một mô hình hoàn toàn bất biến có thể chia sẻ, khi nào thay đổi cục bộ có đóng gói là lựa chọn đúng đắn và cách chứng minh rằng dữ liệu quan sát được vẫn an toàn.

Ví dụ chính dùng **Java 17** với `record`, `List.copyOf`, `Math.*Exact`, `Stream` và `AtomicReference`. Các đoạn ví dụ rời là những minh họa theo ngữ cảnh; một chương trình tự chứa có lệnh chạy được trình bày ở phần thực hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **bất biến của giá trị**, **không gán lại tham chiếu**, **bất biến nông**, **bất biến sâu** và **không thể sửa qua một API cụ thể**.
- Giải thích vì sao `final`, `record` và `Collections.unmodifiableList` không tự bảo đảm mọi dữ liệu con bất biến.
- Nhận diện **aliasing**, **ownership** và điều kiện khiến mutation cục bộ bị lộ qua input, output, callback hoặc asynchronous task.
- Thiết kế kiểu miền có constructor kiểm tra bất biến và **defensive copy** đúng tại ranh giới.
- Dùng biến mutable cục bộ, builder và accumulator để tính toán nhưng **không để state mutable thoát ra ngoài**.
- Viết hai implementation — bất biến theo từng bước và mutable cục bộ — **có cùng hợp đồng quan sát được**.
- Phân biệt **structural sharing/persistent collection** với copy toàn bộ collection hoặc chỉ bọc unmodifiable view.
- Hiểu khác biệt giữa **immutable snapshot**, **mutable state có đồng bộ**, **atomic reference** và transaction.
- Đánh giá đánh đổi về allocation, memory footprint, GC, copy cost, concurrency và độ dễ test.
- Đưa ra quyết định thiết kế dựa trên **vòng đời dữ liệu, phạm vi chia sẻ, yêu cầu consistency và tải thực tế**, không dựa trên khẩu hiệu “mutation luôn xấu”.

**Kết quả cần đạt:** thiết kế được một `Cart` bất biến, phép cập nhật tạo snapshot mới và một builder dùng mutation cục bộ nhưng chỉ trả ra dữ liệu an toàn; đồng thời giải thích vì sao dùng một danh sách mutable được chia sẻ sẽ làm mất cam kết ấy.

## 2. Định nghĩa: “bất biến” đang nói về điều gì?

Có ít nhất bốn mức độ thường bị lẫn:

| Thuật ngữ | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Không gán lại biến** | Biến/tham chiếu có thể trỏ sang object khác không? | `final List<String> names` |
| **Object bất biến** | Trạng thái quan sát được của object có đổi sau khi tạo không? | `String` |
| **Bất biến nông** | Các field/reference trực tiếp có bị thay không? | Record có field `List<MutableItem>` |
| **Bất biến sâu, theo đồ thị được sở hữu** | Có con đường nào sửa trạng thái có thể quan sát bên trong cấu trúc không? | Record chỉ chứa value objects bất biến và collection snapshot |

Trong mô hình FP, điều thường mong muốn là **giá trị logic** có thể dùng lại, chia sẻ hoặc so sánh mà không bị thay đổi ngoài ý muốn. Điều đó phụ thuộc cả vào **dữ liệu bên trong** và **quyền truy cập từ bên ngoài**, không chỉ từ khóa.

### Một tiêu chí quan sát thực tế

Giả sử có hàm:

\[
f: Input\rightarrow Output
\]

Nếu một người gọi khác có thể làm `Input` đổi nội dung giữa lúc `f` chạy, hoặc có thể sửa `Output` sau khi `f` trả, ta phải xem xét liệu hàm đang vận hành trên **giá trị ổn định** hay một **đối tượng trạng thái được chia sẻ**.

Không phải mọi mutable object đều sai: một `StringBuilder` mới được tạo và chỉ dùng bên trong một lời gọi hoàn toàn khác với một `ArrayList` được trả ra rồi tiếp tục bị sửa bởi mã khác.

## 3. `final` chỉ giữ tham chiếu, không đóng băng object

~~~java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();

names.add("An");
names.add("Bình");

// names = new ArrayList<>(); // Lỗi biên dịch: không gán lại names.
System.out.println(names); // [An, Bình]
~~~

`final` cấm gán lại biến `names`, nhưng **không cấm gọi phương thức sửa object** được biến ấy tham chiếu. Phải phân biệt:

- **Binding/variable immutability:** tên biến không được gán tham chiếu mới.
- **Object/value immutability:** nội dung object không bị thay đổi qua bất kỳ alias nào có quyền.

Nếu một phương thức nhận `final List<String> input`, caller vẫn có thể sửa list trong lúc hàm hoạt động. `final` trên tham số không trao quyền sở hữu dữ liệu cho hàm.

### Không đánh đồng tính thuần với việc dùng `final`

~~~java
static long sum(List<Long> values) {
    long total = 0L;
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
~~~

`total` thay đổi nhiều lần nhưng chỉ tồn tại trong stack của lời gọi. Với một đầu vào ổn định, không có mutation nào bị lộ và không đọc nguồn ngoài, hàm có tính **tham chiếu trong suốt** theo kết quả: có thể thay lời gọi bằng kết quả trong những điều kiện mà hợp đồng đã định.

## 4. `record` giúp mô hình giá trị nhưng mặc định chỉ bất biến nông

~~~java
import java.util.List;

record Team(String name, List<String> members) {}
~~~

`Team` không có setter cho `name` hay `members`, nhưng record component `members` chỉ giữ **tham chiếu**. Nếu tạo record từ một `ArrayList` mutable, caller vẫn có thể làm nội dung danh sách đổi:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(
    List.of("An", "Bình")
);

Team team = new Team("Support", input);
input.add("Chi");

System.out.println(team.members().size()); // 3
~~~

Đây là **aliasing**: hai con đường tham chiếu đến **cùng một object**.

~~~text
input ─────────┐
               ▼
         ArrayList mutable
               ▲
team.members ──┘
~~~

Không sửa `team` nhưng trạng thái quan sát qua `team.members()` đã thay. Vì vậy không thể tự gọi mọi record là **deeply immutable**.

### Bất biến không có nghĩa “mỗi lần truy cập tạo object mới”

Một value object bất biến có thể được chia sẻ an toàn bằng tham chiếu. Ta chỉ cần **cắt các đường sửa ngoài ý muốn**, không nhất thiết copy lại toàn bộ dữ liệu sau mỗi lần đọc nếu các giá trị đã thực sự bất biến.

## 5. Defensive copy tại đầu vào

Ta có thể sửa mô hình `Team`:

~~~java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    public Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(members);
    }
}
~~~

Khi đó:

~~~java
List<String> source = new java.util.ArrayList<>();
source.add("An");

Team team = new Team("Support", source);
source.add("Bình");

System.out.println(team.members()); // [An]
~~~

`List.copyOf` tạo **một snapshot không thể sửa qua API List**. Nó có thể **tái sử dụng object đầu vào** khi collection đã là một dạng không thể sửa phù hợp; vì vậy đừng mặc định nó luôn cấp phát một array mới. Điều quan trọng là **hợp đồng snapshot**, không phải identity của collection trả về.

### Đầu vào null và phần tử null

`List.copyOf(null)` ném `NullPointerException`. `List.copyOf` cũng từ chối phần tử `null`. Nếu miền cho phép null, phải quyết định một **kiểu dữ liệu khác** hoặc chính sách chuyển đổi rõ; không chỉ dùng `copyOf` rồi hy vọng null biến thành một giá trị hợp lệ.

### Copy tại constructor không tự làm phần tử bất biến

Danh sách `String` ở đây an toàn vì `String` là immutable. Nếu phần tử chứa state mutable, `List.copyOf` chỉ copy cấu trúc collection ở mức ngoài; vấn đề **bất biến sâu** còn tồn tại.

## 6. Unmodifiable view khác immutable snapshot

Đây là một bẫy Java phổ biến:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
List<String> view = Collections.unmodifiableList(source);

source.add("Bình");
System.out.println(view); // [An, Bình]

// view.add("Chi"); // UnsupportedOperationException
~~~

`Collections.unmodifiableList(source)` trả về **view không cho sửa thông qua nó**, nhưng vẫn quan sát thay đổi do alias `source` thực hiện.

So với:

~~~java
List<String> source = new ArrayList<>(List.of("An"));
List<String> snapshot = List.copyOf(source);

source.add("Bình");
System.out.println(snapshot); // [An]
~~~

| Tính chất | `unmodifiableList(source)` | `List.copyOf(source)` |
| --- | --- | --- |
| Gọi `add` trên kết quả | Bị từ chối | Bị từ chối |
| Thấy sửa đổi vào source sau đó | **Có**, vì là view | **Không**, snapshot |
| Chấp nhận phần tử null trong source | Có thể có | Không |
| Copy nội dung collection lúc gọi | Không bắt buộc, thường chỉ wrapper view | Snapshot theo hợp đồng |
| Bảo đảm phần tử bên trong bất biến | Không | Không |

**“Không thể gọi setter ở bên ngoài” khác “giá trị không thể thay đổi qua alias khác”.** Khi xuất dữ liệu cho mã không tin cậy, hãy kiểm tra cả hai chiều.

## 7. Bất biến sâu: phần tử mutable vẫn có thể phá hợp đồng

~~~java
import java.util.ArrayList;
import java.util.List;

final class MutableItem {
    private int quantity;

    MutableItem(int quantity) {
        this.quantity = quantity;
    }

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}

List<MutableItem> source =
    new ArrayList<>(List.of(new MutableItem(2)));

List<MutableItem> snapshot = List.copyOf(source);
source.get(0).setQuantity(99);

System.out.println(snapshot.get(0).quantity()); // 99
~~~

`List.copyOf` **không clone từng phần tử**. Nếu element có method sửa state, snapshot vẫn giữ tham chiếu tới element đó.

### Ba hướng giải quyết

1. **Dùng element type bất biến:** `record OrderLine(...)` với component không mutable.
2. **Copy từng element theo hợp đồng miền:** chuyển `MutableItem` thành `ImmutableItem`.
3. **Giữ mutable element sau boundary kín:** không trả reference hoặc callback cho caller làm thay đổi element.

Ví dụ:

~~~java
record ImmutableItem(int quantity) {
    ImmutableItem {
        if (quantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
    }
}

List<ImmutableItem> frozen = source.stream()
    .map(item -> new ImmutableItem(item.quantity()))
    .toList();
~~~

`Stream.toList()` (Java 16+) cho một list không thể sửa qua API; ở đây các element là record chỉ chứa `int`, nên không có state mutable bên trong. Nếu mã khác còn giữ `source`, thay đổi ở đó **không** làm các `ImmutableItem` trong kết quả đổi.

## 8. Array và các đối tượng mutable thường gặp

Một record như:

~~~java
record Payload(byte[] bytes) {}
~~~

**Không bất biến sâu**, dù field của record là final. Array mutable, và accessor `bytes()` trả tham chiếu tới cùng array.

Muốn trả snapshot:

~~~java
import java.util.Arrays;
import java.util.Objects;

record Payload(byte[] bytes) {
    public Payload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

~~~java
byte[] source = {1, 2, 3};
Payload payload = new Payload(source);
source[0] = 9;
byte[] extracted = payload.bytes();
extracted[1] = 9;

System.out.println(Arrays.toString(payload.bytes()));
// [1, 2, 3]
~~~

**Cần copy cả lúc nhận lẫn lúc trả.** Chỉ copy trong constructor nhưng trả array gốc qua accessor vẫn làm lộ quyền sửa.

### Một số kiểu cần xem xét

| Kiểu | Bất biến theo cách dùng? | Cảnh báo |
| --- | --- | --- |
| `String` | Có | Có thể chia sẻ |
| `BigDecimal` | Có | Chú ý scale/rounding, không phải state mutable |
| `LocalDate` / `Instant` | Có | API `java.time` thường bất biến |
| `java.util.Date` | Không | Cần copy hoặc chuyển sang `Instant` |
| `byte[]`, `int[]` | Không | Clone/copy khi qua boundary |
| `StringBuilder` | Không | Phù hợp làm bộ đệm cục bộ |
| `ArrayList<T>` | Không | Có alias, dễ sửa |
| `List.copyOf(...)` | Snapshot collection | Không tự deep-copy element |
| `AtomicInteger` | Có state mutable | Atomic operations không biến nó thành value object |

**Bất biến phải được đánh giá trên đồ thị dữ liệu và API quan sát**, không chỉ tên lớp.

## 9. Khi nào nên chọn bất biến toàn phần?

Một **mô hình giá trị hoàn toàn bất biến** đặc biệt có lợi khi:

- Đối tượng biểu diễn **sự thật tại một thời điểm**: báo giá, hóa đơn đã phát hành, trạng thái command đã xác thực.
- Nhiều hàm/callback cần cùng đọc một giá trị mà không phối hợp quyền sửa.
- Cần **lưu lịch sử phiên bản, undo/redo, audit hoặc so sánh old/new**.
- Nhiều thread đọc đồng thời mà không muốn object bị sửa giữa chừng.
- Cần memoization/cache theo khóa là **giá trị ổn định**.
- Muốn kiểm tra sự thay đổi bằng cách so hai snapshot.
- Cần suy luận về pipeline thuần và refactor theo các luật hàm.

Ví dụ `InvoiceSnapshot` nên chứa dữ liệu bất biến và không cho một bộ xử lý khác tự đổi tiền sau khi hóa đơn đã được xuất:

~~~java
record InvoiceLine(
    String sku,
    long quantity,
    long unitPriceCents
) {}

record InvoiceSnapshot(
    String invoiceId,
    List<InvoiceLine> lines,
    long totalCents
) {
    public InvoiceSnapshot {
        lines = List.copyOf(lines);
    }
}
~~~

Đoạn này mới thể hiện **shape**, chưa kiểm tra tổng tiền khớp các dòng hoặc số lượng/giá không âm. Một value object nghiệp vụ đúng cần constructor/factory **bảo vệ bất biến miền**; bất biến cấu trúc không tự đồng nghĩa dữ liệu hợp lệ.

## 10. Vì sao “mọi bước đều copy” không phải lúc nào cũng tốt?

Một cách cực đoan để giữ tính bất biến là tạo một collection mới ở **mọi bước nhỏ**:

~~~java
List<String> current = List.of();

for (String name : sourceNames) {
    List<String> next = new ArrayList<>(current);
    next.add(name);
    current = List.copyOf(next);
}
~~~

Với `n` phần tử, lần thứ `k` phải copy khoảng `k` phần tử. Tổng số reference được copy theo cấp số cộng:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}=O(n^2).
\]

Đây là **chi phí của cách cài đặt copy toàn bộ mỗi lần thêm**, không phải kết luận rằng mọi cấu trúc bất biến đều có chi phí bậc hai. Persistent data structures có thể dùng structural sharing để tránh nhiều phép copy.

### Thay đổi cục bộ có thể tránh copy liên tục

~~~java
List<String> working = new ArrayList<>();

for (String name : sourceNames) {
    working.add(name);
}

List<String> result = List.copyOf(working);
~~~

Mutation xảy ra **trong một collection riêng của lời gọi**; chỉ một lần tạo snapshot khi hoàn tất. Với nguồn và phần tử ổn định, đây thường là hướng vừa dễ đọc vừa hiệu quả.

**Bất biến ở boundary không buộc ta phải cấm mutation trong implementation.**

## 11. Đổi góc nhìn: bất biến của giá trị, không phải bất biến của mọi bước CPU

Ta cần phân biệt hai mệnh đề:

**Mệnh đề A — trạng thái logic không thay đổi qua alias:** một `Cart` sau khi tạo có cùng nội dung bất kể code khác đang xử lý gì. Mọi cập nhật trả về `Cart` mới.

**Mệnh đề B — không phép gán nào xảy ra trong implementation:** thậm chí biến tổng, chỉ số vòng lặp và builder cục bộ cũng không được cập nhật.

Phần lớn lợi ích thiết kế của FP đến từ **A** cùng một ranh giới hiệu ứng rõ, không đòi hỏi tuyệt đối **B**. Có những thuật toán dùng vòng lặp và accumulator cục bộ mà caller không thể phát hiện bất cứ mutation nào; về mặt input/output chúng tương đương một phiên bản đệ quy hay `fold` thuần.

### Quan sát qua boundary

~~~text
Caller cung cấp value Input bất biến
               │
               ▼
         pure-looking API
          ┌───────────┐
          │ local var │ ← có thể sửa cục bộ
          │ builder   │ ← có thể cập nhật tạm
          │ accumulator│
          └───────────┘
               │ snapshot/freeze
               ▼
Caller nhận value Output bất biến
~~~

Nếu không đọc global mutable state, không gây I/O và không để reference mutable thoát, người dùng có thể suy luận theo:

\[
f(x) = y
\]

trong mọi lần gọi với cùng input hợp lệ. **Đây là lý do “mutation cục bộ có đóng gói” có thể cùng tồn tại với lõi tính toán thuần.**

## 12. Ví dụ xuyên suốt: mô hình `Cart` bất biến

Giỏ hàng có các dòng sản phẩm và một số phiên bản `revision`. Mỗi dòng có SKU, số lượng dương và đơn giá tính theo cent không âm.

~~~java
import java.util.List;
import java.util.Objects;

record CartLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity <= 0 ||
            unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "invalid cart line"
            );
        }
    }
}

record Cart(List<CartLine> lines, long revision) {
    Cart {
        lines = List.copyOf(lines);
        if (revision < 0L) {
            throw new IllegalArgumentException(
                "negative revision"
            );
        }
    }
}
~~~

Với mô hình này:

- `CartLine` chỉ chứa `String` và primitive, không chứa object mutable bên trong.
- `Cart` bảo vệ list tại lúc tạo; code ngoài không thể sửa danh sách đã lưu qua alias của nguồn.
- `revision` giúp phân biệt các snapshot tuần tự trong một luồng thay đổi.
- Một list rỗng là hợp lệ: `new Cart(List.of(),0L)`.

**Chưa có tác dụng phụ lưu vào database.** `revision` chỉ là giá trị logic; nó không tự cung cấp uniqueness, transaction isolation hoặc bảo đảm chống mất cập nhật giữa các request.

## 13. Cập nhật bất biến bằng copy-on-write

Thao tác thêm một dòng vào giỏ:

~~~java
import java.util.ArrayList;
import java.util.Objects;

static Cart addLine(Cart current, CartLine added) {
    Objects.requireNonNull(current, "current");
    Objects.requireNonNull(added, "added");

    List<CartLine> next = new ArrayList<>(current.lines());
    next.add(added);

    long nextRevision = Math.addExact(
        current.revision(), 1L
    );
    return new Cart(next, nextRevision);
}
~~~

Quan sát:

~~~java
Cart before = new Cart(List.of(), 0L);

Cart after = addLine(
    before,
    new CartLine("SKU-A", 2, 1_000L)
);

System.out.println(before.lines().size()); // 0
System.out.println(after.lines().size());  // 1
System.out.println(after.revision());      // 1
~~~

Trong implementation, `ArrayList next` **được sửa**. Nhưng `before` không đổi, `next` chưa hề được trả trực tiếp và constructor `Cart` tạo snapshot. Caller chỉ thấy **một giá trị `Cart` mới**.

### Đánh đổi cần nêu

`new ArrayList<>(current.lines())` copy khoảng `n` reference khi giỏ có `n` dòng; `List.copyOf(next)` cũng có chi phí snapshot theo collection. Với giỏ vài chục dòng, cách này có thể đơn giản và chấp nhận được. Với cập nhật liên tục trên collection cực lớn, cần đánh giá **persistent structures, batching hoặc state store**.

### Không có phép “sửa Cart cũ”

API `addLine` là:

\[
addLine: Cart\times CartLine\rightarrow Cart
\]

Nó không thực hiện `current.lines().add(...)`. Nếu caller còn tham chiếu `before` để audit, undo hoặc so sánh, dữ liệu đó vẫn ổn định.

## 14. Thay đổi cục bộ để tạo hàng loạt dữ liệu

Giả sử nhận 1.000 dòng nhập từ một file. Cách tạo snapshot sau **mỗi** dòng có thể gây nhiều copy:

~~~java
Cart cart = new Cart(List.of(), 0L);
for (CartLine line : importedLines) {
    cart = addLine(cart, line);
}
~~~

Nếu mỗi lần gọi `addLine` copy toàn bộ những dòng hiện có, chi phí copy cộng dồn có thể tăng bậc hai khi kích thước input tăng.

Nếu đây là **một thao tác tạo giỏ hàng duy nhất**, một builder cục bộ có thể rõ hơn:

~~~java
static Cart importCart(
    List<CartLine> importedLines,
    long startingRevision
) {
    Objects.requireNonNull(importedLines, "importedLines");

    List<CartLine> working = new ArrayList<>(
        importedLines.size()
    );

    for (CartLine line : importedLines) {
        working.add(Objects.requireNonNull(line, "line"));
    }

    return new Cart(
        working,
        Math.addExact(startingRevision, 1L)
    );
}
~~~

Ở đây số phiên bản tăng **một lần cho một sự kiện import**, không tăng theo số dòng. Đây là chính sách của ví dụ: nếu nghiệp vụ yêu cầu mỗi dòng là một sự kiện độc lập, việc gom vào một thao tác như thế sẽ **thay đổi ngữ nghĩa**, dù nhanh hơn.

**Không tối ưu bằng cách gộp các bước khi contract cần ghi nhận lịch sử của từng bước.**

## 15. Builder có trạng thái: cho phép mutation nhưng kiểm soát lifetime

Một builder giúp thu thập dữ liệu rồi xuất snapshot:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class CartBuilder {
    private final List<CartLine> working = new ArrayList<>();
    private boolean built;

    public CartBuilder add(CartLine line) {
        ensureOpen();
        working.add(Objects.requireNonNull(line, "line"));
        return this;
    }

    public Cart build(long revision) {
        ensureOpen();
        Cart cart = new Cart(working, revision);
        built = true;
        return cart;
    }

    private void ensureOpen() {
        if (built) {
            throw new IllegalStateException(
                "builder has already been used"
            );
        }
    }
}
~~~

Cách dùng:

~~~java
Cart result = new CartBuilder()
    .add(new CartLine("A", 2, 1_000L))
    .add(new CartLine("B", 3, 500L))
    .build(1L);
~~~

**Builder không bất biến.** Nó được phép sửa `working`. Nhưng `Cart` tạo snapshot khi `build`, và không có accessor trả `working` ra bên ngoài. Đối với kiểu builder ở đây, lần gọi `build` thành công đánh dấu không cho tái sử dụng.

### Điều kiện sử dụng an toàn

- Mỗi builder có **chủ sở hữu rõ ràng**, tốt nhất trong một request/lời gọi.
- Không chia sẻ builder giữa threads nếu không có thiết kế đồng bộ.
- Không truyền builder cho callback async tiếp tục sửa sau khi đã build.
- Không trả `working` hoặc mutable element cho code ngoài.
- Constructor của value object đầu ra tiếp tục kiểm tra/copy dữ liệu.
- Xác định hành vi nếu validation hoặc build thất bại.

Việc trả `CartBuilder` từ `add` không vi phạm nguyên tắc cục bộ nếu builder chỉ ở trong scope có kiểm soát. Nhưng trả builder từ một **public API bất biến** rồi cho caller giữ lâu dài là một hợp đồng khác, cần tài liệu hóa.

## 16. “Không thoát ra ngoài” nghĩa là gì trong thực tế?

Một mutable object **escape** khi một phần tham chiếu tới nó có thể được sử dụng ngoài vùng mà ta tin rằng mình kiểm soát. Những đường escape hay bị bỏ sót:

| Đường escape | Ví dụ | Hậu quả |
| --- | --- | --- |
| **Return** | `return working;` | Caller tự sửa kết quả |
| **Field** | `this.lastAccumulator = working;` | State tồn tại qua nhiều lời gọi |
| **Callback** | `listener.accept(working);` | Listener có thể giữ/sửa reference |
| **Future/task** | `executor.submit(() -> working.add(x));` | Thời gian sống vượt lời gọi ban đầu |
| **Global cache** | `cache.put(id,working);` | Nhiều request thấy chung object |
| **Container** | `return List.of(working);` | Mutable state thoát qua một wrapper |
| **Mutable child** | `return List.copyOf(mutableItems);` | List snapshot nhưng element vẫn sửa được |

### Phản ví dụ: bọc danh sách không đủ

~~~java
static List<List<String>> wrongResult() {
    List<String> internal = new ArrayList<>();
    internal.add("A");

    return List.of(internal);
}
~~~

`List.of(internal)` không cho thêm/bỏ **list bên ngoài**, nhưng caller vẫn có thể sửa `internal`:

~~~java
List<List<String>> output = wrongResult();
output.get(0).add("B"); // Hợp lệ: list bên trong mutable.
~~~

Nếu chỉ muốn trả một danh sách tên, hãy dùng `List.copyOf(internal)` trực tiếp. Nếu cần cấu trúc lồng, phải tạo snapshot tại **mọi lớp mutable liên quan**, hoặc dùng immutable element type.

## 17. Ownership: một quy tắc thực dụng hơn “cấm mọi mutation”

**Ownership** là câu hỏi “ai được phép sửa đối tượng này, trong bao lâu, và ai biết về nó?”.

Ba kiểu ownership phổ biến:

1. **Dữ liệu sở hữu riêng:** một hàm tạo accumulator, chỉ hàm ấy giữ reference. Mutation cục bộ dễ kiểm soát.
2. **Dữ liệu chuyển quyền:** sau khi giao cho một owner khác, owner cũ không được tiếp tục sửa (cần hợp đồng rõ hoặc kiểu hỗ trợ).
3. **Dữ liệu chia sẻ:** nhiều component có reference; mutation cần đồng bộ và hợp đồng consistency.

Java không có hệ thống ownership/borrow checker như một số ngôn ngữ khác. Ta phải dùng **encapsulation, defensive copy, API discipline và test** để bảo vệ hợp đồng.

### Ví dụ chuyển quyền không tự được compiler kiểm tra

~~~java
List<String> mutable = new ArrayList<>();
mutable.add("A");

SomeService service = new SomeService(mutable);

mutable.add("B"); // Java cho phép nếu mutable vẫn còn reference.
~~~

`SomeService` là kiểu minh họa. Nếu constructor giả định đã “nhận quyền sở hữu” nhưng không copy hoặc không có quy tắc rõ, caller có thể vi phạm giả định. Trong Java API công khai, **defensive copy thường dễ tin cậy hơn chỉ viết comment yêu cầu caller không sửa**.

## 18. Bất biến của API và mutation trong thuật toán là hai lớp khác nhau

Ví dụ tính tổng theo hai cách:

~~~java
static long sumPureStyle(List<CartLine> lines) {
    return lines.stream()
        .mapToLong(line -> Math.multiplyExact(
            line.unitPriceCents(), line.quantity()
        ))
        .reduce(0L, Math::addExact);
}
~~~

~~~java
static long sumWithLocalMutation(List<CartLine> lines) {
    long total = 0L;

    for (CartLine line : lines) {
        long amount = Math.multiplyExact(
            line.unitPriceCents(), line.quantity()
        );
        total = Math.addExact(total, amount);
    }

    return total;
}
~~~

Hai hàm:

- Không sửa `lines` hoặc các `CartLine`.
- Không đọc hay ghi state toàn cục.
- Có cùng công thức và cùng chính sách overflow.
- Trả cùng kết quả hoặc ném `ArithmeticException` tương ứng trên input ổn định (phải xét thứ tự xử lý nếu input gây nhiều lỗi).

Ta có thể dùng **một contract test chung** để kiểm tra cả hai. Khi optimization có ý nghĩa, JMH mới trả lời liệu chi phí Stream khác vòng lặp ra sao trên workload được chọn.

**Sự hiện diện của `var`, `for` hoặc phép gán cục bộ không tự quyết định một hàm có purity ở boundary hay không.**

## 19. Mutation cục bộ trong phép fold hoặc collector

Java Stream có thể dùng **accumulator mutable** để xây collection:

~~~java
List<String> skus = lines.stream()
    .map(CartLine::sku)
    .toList();
~~~

`Stream.toList()` trả danh sách không thể sửa qua API của nó (Java 17). Nhưng bên dưới, implementation có thể dùng bộ đệm thay đổi trong quá trình thu thập. Điều đó **không mâu thuẫn với hợp đồng kết quả bất biến**.

Một collector cũng có thể dùng bộ đệm cục bộ:

~~~java
List<String> skus = lines.stream()
    .map(CartLine::sku)
    .collect(java.util.stream.Collectors.toCollection(
        ArrayList::new
    ));
~~~

Kết quả của `toCollection(ArrayList::new)` **mutable**. Nếu muốn phát hành snapshot:

~~~java
List<String> safeSkus = List.copyOf(skus);
~~~

### Quy tắc quan trọng với parallel stream

Collector có supplier/accumulator/combiner/finisher. Việc dùng mutable container **không tự sai**, nhưng phải tuân thủ hợp đồng của Collector: mỗi container đang được tích lũy phải được dùng đúng theo cơ chế stream, combiner phải hợp lệ và không lấy một `ArrayList` dùng chung không đồng bộ cho mọi worker.

Phản ví dụ:

~~~java
List<String> shared = new ArrayList<>();

lines.parallelStream().forEach(
    line -> shared.add(line.sku())
);
~~~

`ArrayList` không thread-safe; callbacks chạy đồng thời có thể tạo race và kết quả sai. `synchronizedList` hoặc `ConcurrentLinkedQueue` cũng không tự đảm bảo **thứ tự encounter order**, và shared mutation có thể làm giảm throughput.

Muốn gom an toàn, hãy dùng collector phù hợp hoặc để Stream xử lý kết quả:

~~~java
List<String> safe = lines.parallelStream()
    .map(CartLine::sku)
    .toList();
~~~

Không phải cứ viết `parallel()` là nhanh hơn. Dữ liệu nhỏ và chi phí chia/gộp có thể khiến nó chậm hơn, kể cả khi code đúng.

## 20. Side effect bên trong `map` không phải mutation có đóng gói

Một lambda trông thuần nhưng lén sửa input:

~~~java
List<MutableItem> items = getMutableItems();

List<Integer> quantities = items.stream()
    .map(item -> {
        item.setQuantity(item.quantity() + 1);
        return item.quantity();
    })
    .toList();
~~~

`getMutableItems` là hàm minh họa. Callback thay đổi **object được chia sẻ bởi input**; caller giữ `items` có thể quan sát trạng thái mới. Nếu pipeline được chạy lại hoặc xử lý song song, hành vi có thể khác.

So với:

~~~java
record ItemSnapshot(String id, int quantity) {}

List<ItemSnapshot> updated = oldItems.stream()
    .map(item -> new ItemSnapshot(
        item.id(),
        Math.addExact(item.quantity(), 1)
    ))
    .toList();
~~~

`oldItems` là danh sách các `ItemSnapshot` bất biến. Mỗi phần tử kết quả là một giá trị mới; không sửa list/element đầu vào. Việc allocation tăng hay giảm so với một giải pháp khác là **câu hỏi hiệu năng**, không phải lý do bỏ qua hợp đồng dữ liệu.

### `peek` không phải giải pháp kiểm soát hiệu ứng

Stream có thể trì hoãn và tối ưu việc duyệt; một số terminal operation có thể không gọi tất cả callbacks. Vì vậy không dùng `peek(auditService::record)` làm **bằng chứng audit đã được ghi**. Hãy tách quyết định thuần và thao tác ghi ở imperative shell với hợp đồng retry/transaction rõ.

## 21. Value equality và rủi ro dùng mutable object làm khóa

Khi coi object là giá trị, khả năng so sánh dựa trên **nội dung ổn định** rất hữu ích. Record tạo `equals`/`hashCode` dựa trên các component:

~~~java
record ProductKey(String sku, String warehouseId) {}

ProductKey a = new ProductKey("SKU-1", "WH-01");
ProductKey b = new ProductKey("SKU-1", "WH-01");

System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

Nếu dùng một object mutable làm khóa `HashMap`, sau khi đưa vào map mà sửa field được dùng để tính `hashCode`, ta có thể không tìm được key đó bằng lookup thông thường:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(code, that.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

MutableKey key = new MutableKey("A");
Map<MutableKey, Integer> counts = new HashMap<>();
counts.put(key, 10);

key.code = "B"; // Phá giả định khóa ổn định khi nằm trong map.
~~~

Hậu quả cụ thể phụ thuộc implementation và trạng thái map; **không cần dựa vào một output tình cờ** để xác định thiết kế này sai. Hợp đồng `Map`/hashing mong khóa có equality/hash ổn định trong thời gian lưu.

### Record cũng có thể chứa reference mutable

~~~java
record ArrayKey(int[] values) {}
~~~

Array dùng `equals` theo identity nếu không tự định nghĩa nội dung sâu. Record không tự biến array thành một khóa value-equality theo các phần tử. Nếu cần giá trị từ array, hãy đóng gói **copy ở hai chiều và định nghĩa equals/hashCode theo nội dung**, hoặc chuyển sang dạng value types bất biến phù hợp.

**Chỉ dùng record không đủ để bảo đảm value semantics đúng với mọi component.**

## 22. Snapshot bất biến giúp chia sẻ đọc, không tự bảo đảm mọi thao tác đồng thời

Nếu một `Cart` đã được xây dựng hoàn chỉnh với toàn bộ component bất biến, nhiều thread có thể **đọc cùng snapshot mà không cần lock chỉ để chống sửa dữ liệu**.

Nhưng phải phân biệt:

- **Dữ liệu snapshot không bị mutate**: đọc cùng object an toàn về mặt trạng thái bên trong.
- **Publication/visibility**: thread khác phải nhận được reference qua một cơ chế publish có bảo đảm bộ nhớ phù hợp.
- **Cập nhật một biến tham chiếu chung**: nhiều writer cần coordination để tránh lost update.
- **Tính nguyên tử của nghiệp vụ**: có thể cần đồng bộ nhiều tài nguyên hoặc quy tắc transaction phức tạp hơn.

### Không lưu reference dùng chung một cách tùy tiện

~~~java
final class UnsafeCartHolder {
    private Cart current = new Cart(List.of(), 0L);

    Cart snapshot() {
        return current;
    }

    void replace(Cart replacement) {
        current = replacement;
    }
}
~~~

Nếu nhiều thread gọi `snapshot`/`replace` mà không có cơ chế đồng bộ phù hợp, **data race** trên field `current` làm cho việc quan sát cập nhật không được bảo đảm như mong muốn. Bản thân `Cart` bất biến không khiến **việc thay reference** trở nên tự đồng bộ.

### Publication và mutation là hai câu hỏi khác nhau

Một final field hoặc constructor của immutable record hỗ trợ xây object nhất quán, nhưng nếu reference lưu vào **shared mutable field** thì vẫn phải thiết kế việc publish/update. `volatile`, `synchronized`, `AtomicReference` hoặc một actor/mailbox phù hợp có thể bảo đảm một số thuộc tính cần thiết, tùy mẫu truy cập.

## 23. AtomicReference: cập nhật snapshot bất biến giữa các thread

Với một aggregate lưu trong bộ nhớ, một lựa chọn là thay **toàn bộ snapshot** bằng một lần cập nhật reference nguyên tử:

~~~java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class CartStore {
    private final AtomicReference<Cart> state =
        new AtomicReference<>(new Cart(List.of(), 0L));

    public Cart snapshot() {
        return state.get();
    }

    public Cart add(CartLine line) {
        Objects.requireNonNull(line, "line");

        return state.updateAndGet(
            current -> addLine(current, line)
        );
    }
}
~~~

`addLine` là hàm từ mục 13. `AtomicReference.updateAndGet` có thể gọi lại hàm cập nhật nếu gặp tranh chấp CAS (*compare-and-set*), nên lambda bắt buộc **không có side effect không được phép lặp**.

### Điều gì được bảo đảm?

- Mỗi lần update thành công thay reference tới **một Cart snapshot hoàn chỉnh**.
- `get` thấy một reference được publish theo cơ chế atomic/volatile phù hợp.
- Hai thread cùng thêm dòng không đơn giản ghi đè nhau bằng mẫu `get→set` không đồng bộ; CAS retry dùng snapshot mới.
- Caller giữ bản snapshot cũ vẫn có thể đọc nó mà không bị bản mới sửa.

### Điều gì không được bảo đảm?

- Không có transaction qua database, Kafka hoặc payment provider.
- Không bảo đảm chỉ gọi lambda cập nhật **đúng một lần**.
- Không bảo đảm các hành động khác được thực hiện atomically cùng Cart.
- Không tự xử lý persistence/recovery sau restart.
- Không tự ngăn mọi race về **những object khác** nằm ngoài state.

### Phản ví dụ với side effect trong hàm cập nhật

~~~java
// Không nên:
state.updateAndGet(current -> {
    paymentClient.charge(card, amountCents);
    return addLine(current, line);
});
~~~

`paymentClient`, `card`, `amountCents` là dữ liệu/dependency minh họa. Khi CAS thất bại, updater có thể được gọi lại và **charge hai lần**. Hãy giữ updater là phép chuyển trạng thái thuần; điều phối payment bằng workflow có idempotency key và trạng thái bền vững riêng.

## 24. Lost update và version: hai snapshot cũ không tạo phép hợp nhất tự động

Xét hai request đọc cùng giỏ:

~~~text
T0: current = Cart(revision=4, lines=[A])

Request 1 đọc revision 4 ──► muốn thêm B
Request 2 đọc revision 4 ──► muốn thêm C

Request 1 tạo Cart(revision=5, lines=[A,B])
Request 2 tạo Cart(revision=5, lines=[A,C])
~~~

Nếu cả hai chỉ dùng `set` trên shared reference hoặc `UPDATE` DB không có điều kiện revision, request đến sau có thể **ghi đè** bản trước. Bất biến snapshot không ngăn lost update.

### Dùng compare-and-set có điều kiện

~~~java
static boolean tryReplaceCart(
    java.util.concurrent.atomic.AtomicReference<Cart> state,
    Cart expected,
    Cart replacement
) {
    return state.compareAndSet(
        expected,
        replacement
    );
}
~~~

Caller phải quyết định retry/merge/reject khi CAS thất bại. `compareAndSet` dùng **identity của expected reference**, không so `Cart.equals`; điều này phù hợp với nhiều snapshot store trong bộ nhớ nhưng phải nêu rõ.

Ở DB, optimistic locking có thể dùng câu lệnh dạng:

~~~sql
UPDATE carts
SET payload = ?, revision = revision + 1
WHERE cart_id = ? AND revision = ?
~~~

Sau đó kiểm tra số row được cập nhật để phát hiện conflict. Đây là **minh họa SQL theo hợp đồng**, không phải đoạn có thể dùng y nguyên cho mọi database/schema. Tăng revision và payload cần nằm trong transaction phù hợp.

**Immutable state transition ≠ cơ chế đồng bộ mọi writer.** Đây là hai tầng thiết kế phối hợp với nhau.

## 25. Mutation được đóng gói trong service đồng bộ

Không phải mọi service phải dùng `AtomicReference<Cart>`. Đôi khi có một stateful component, thay đổi nội bộ được bảo vệ bằng lock:

~~~java
final class CartSession {
    private Cart current = new Cart(List.of(), 0L);

    public synchronized Cart snapshot() {
        return current;
    }

    public synchronized Cart add(CartLine line) {
        current = addLine(current, line);
        return current;
    }
}
~~~

Caller chỉ nhận `Cart` bất biến; component mutable giữ field `current` riêng, mọi truy cập tới field đều được đồng bộ trong ví dụ.

So sánh:

| Cách triển khai | Phù hợp khi | Cần cẩn thận |
| --- | --- | --- |
| `AtomicReference.updateAndGet` | Snapshot transition có thể chạy lại, muốn CAS | Updater phải thuần/idempotent dưới retry |
| `synchronized` + field | Logic ngắn, cần critical section rõ | Không giữ lock khi I/O lâu hoặc gọi code ngoài thiếu kiểm soát |
| Actor/single owner | Một luồng/actor sở hữu state, message tuần tự | Queue, ordering, failure/restart policy |
| Transaction DB | Nhiều worker/process, state bền vững | Isolation, conflicts, retry và schema |

**Đóng gói mutation** nghĩa là caller không có quyền sửa đối tượng nội bộ tùy ý và mọi thay đổi được thực hiện qua một API có quy tắc. Nó không có nghĩa component phải là pure function hoặc không còn concurrency concerns.

## 26. Cache: mutable nội bộ vẫn có thể an toàn với API bất biến

Một cache là state mutable có chủ đích. Ví dụ:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class ProductCatalogCache {
    private final Map<String, ProductView> cache =
        new ConcurrentHashMap<>();

    ProductView get(String sku) {
        return cache.get(sku);
    }

    void put(ProductView value) {
        cache.put(value.sku(), value);
    }
}
~~~

`ProductView` ở đây **phải là value object thực sự bất biến** (ví dụ record chỉ chứa immutable fields). Nếu `ProductView` giữ `List<MutablePrice>`, ConcurrentHashMap chỉ bảo vệ cấu trúc map chứ không bảo đảm nội dung value không thay đổi.

### Cache mutation không nhất thiết là một vi phạm nghiệp vụ

Một hàm đọc domain có thể gọi cache để tối ưu. Nhưng nếu kết quả của nó phụ thuộc trực tiếp vào cache có thể stale/evict và không có hợp đồng về consistency, không nên tự gọi toàn bộ lời gọi ấy là **pure function** theo nghĩa nghiêm ngặt.

Có thể tách:

~~~text
loadPriceFromRepository (I/O, cache)
             │
             ▼
        PriceSnapshot
             │
             ▼
calculateDiscount (pure)
             │
             ▼
       DiscountedPrice
~~~

Đặt cache ở **imperative shell**, và đưa snapshot bất biến vào **functional core**. Cách này giữ đúng cả yêu cầu hiệu năng lẫn khả năng kiểm thử của phép tính.

## 27. Mutation cục bộ với async: lifetime của state có thể kéo dài

Một mảng/danh sách tạo trong phương thức có vẻ là local, nhưng nếu được capture bởi lambda bất đồng bộ, nó có thể **thoát khỏi phạm vi thời gian của lời gọi**:

~~~java
static java.util.concurrent.CompletableFuture<Integer> badAsync() {
    List<Integer> working = new ArrayList<>();

    var future = java.util.concurrent.CompletableFuture
        .supplyAsync(() -> working.size());

    working.add(10);
    return future;
}
~~~

Đoạn này có **data race** trên `ArrayList`: tác vụ có thể đọc trước hoặc sau lời gọi `add`, trong khi không có đồng bộ phù hợp. Một biến `working` là local trong source code không có nghĩa object mà nó tham chiếu **chỉ được dùng bởi một thread**.

### Snapshot trước khi phát đi

~~~java
static java.util.concurrent.CompletableFuture<Integer> goodAsync() {
    List<Integer> working = new ArrayList<>();
    working.add(10);

    List<Integer> snapshot = List.copyOf(working);
    return java.util.concurrent.CompletableFuture
        .supplyAsync(snapshot::size);
}
~~~

Task chỉ đọc một snapshot đã hoàn thiện và không còn sửa; không có quyền sửa list từ task. Nếu element bên trong mutable, vẫn phải bảo vệ sâu hơn.

### Async không tự giúp thread-safe

`CompletableFuture` điều phối completion của tác vụ nhưng không biến mọi object capture thành immutable. Phải thiết kế:

- Dữ liệu **được chụp tại lúc nào**.
- Ai sở hữu state sau khi submit.
- Có callback nào sửa chung object không.
- Task có thể bị retry/cancel không.
- Resource được đóng bởi ai và khi nào.

Hãy suy luận theo **vòng đời tham chiếu và boundary đồng thời**, không chỉ theo vị trí khai báo biến.

## 28. Exception và partial mutation: ranh giới an toàn khi lỗi xảy ra

Nếu thao tác sửa một aggregate dùng chung theo từng bước:

~~~java
void wrongBatchUpdate(List<CartLine> shared, List<CartLine> incoming) {
    for (CartLine line : incoming) {
        shared.add(line);
        validateSomethingThatCanThrow(line);
    }
}
~~~

`validateSomethingThatCanThrow` là hàm minh họa; nếu lỗi ở dòng thứ ba, danh sách `shared` đã chứa hai dòng mới. Caller có thể quan sát **trạng thái nửa chừng** dù nghiệp vụ yêu cầu “import toàn bộ hoặc không nhập gì”.

Một cách với staging cục bộ:

~~~java
static Cart validateThenImport(
    Cart before,
    List<CartLine> incoming
) {
    Objects.requireNonNull(before, "before");
    Objects.requireNonNull(incoming, "incoming");

    List<CartLine> candidate = new ArrayList<>(before.lines());
    for (CartLine line : incoming) {
        validateLine(line);
        candidate.add(line);
    }

    long revision = Math.addExact(
        before.revision(), 1L
    );
    return new Cart(candidate, revision);
}
~~~

Trong ví dụ, `validateLine` là quy tắc kiểm tra bổ sung do ứng dụng định nghĩa; code chỉ minh họa **cấu trúc staging**. Nếu validation ném lỗi, biến `candidate` bị bỏ và `before` không đổi.

### Quan hệ với transaction

Staging cục bộ tạo tính **atomic theo giá trị trả về**: hoặc có snapshot hoàn chỉnh, hoặc caller nhận lỗi và không có output mới. Nó **không tự rollback** các hành động I/O đã xảy ra trước lỗi (DB, email, payment).

Nếu thao tác còn gọi database, cần transaction/outbox/idempotency theo yêu cầu. Dù một hàm trả `Cart` bất biến, điều đó không làm mọi tài nguyên bên ngoài trở nên nguyên tử.

## 29. Persistent data structures và structural sharing

Khi cập nhật một giá trị bất biến, không nhất thiết phải copy toàn bộ graph. Một **persistent data structure** giữ phiên bản cũ có thể sử dụng **structural sharing**: phiên bản mới tái sử dụng những nhánh không thay đổi.

Ví dụ cập nhật một node trong cây:

~~~text
Trước:                     Sau:
          Root                      Root'
         /    \                    /     \
       A       B                 A       B'
      / \     / \               / \     / \
     C   D   E   F             C   D   E   F'

A, C, D, E có thể là các node được chia sẻ.
Chỉ root/những node trên đường tới F' cần thay.
~~~

Với cây cân bằng, cập nhật một nhánh có thể cần tạo số node tỷ lệ với chiều cao thay vì sao chép toàn bộ. Các vector/map persistent có cơ chế tương tự nhưng **cấu trúc, chi phí và bảo đảm riêng**; không suy rằng mọi thao tác đều `O(log n)`.

### Structural sharing chỉ an toàn nếu phần được chia sẻ không mutable

Nếu hai snapshot cùng trỏ tới một node mutable, sửa node ấy làm **cả hai bản** có thể đổi. Persistent structure cần bảo vệ những phần được tái sử dụng, hoặc bảo đảm không thể ghi vào chúng sau khi phát hành.

### Lựa chọn thực dụng

- **List nhỏ, ít cập nhật:** `List.copyOf` hoặc record copy thường đủ.
- **Batch tạo giá trị:** builder mutable cục bộ rồi freeze.
- **Nhiều phiên bản của collection lớn:** cân nhắc persistent vector/map/tree.
- **Chỉ một owner sửa state với tần suất cao:** mutable representation có đóng gói có thể hợp lý hơn, miễn hợp đồng quan sát vẫn rõ.

Không nên đưa một thư viện persistent collection vào hệ thống chỉ vì một `ArrayList` 10 phần tử cần thêm một item.

## 30. Hiệu năng: số lần copy, allocation và thời gian sống

Hãy so một vài chiến lược trong cùng workload:

| Chiến lược | Chi phí điển hình cần chú ý | Lợi ích |
| --- | --- | --- |
| Copy toàn bộ sau mỗi update | O(n) theo kích thước, nhiều lần copy | Dễ suy luận, snapshot độc lập |
| Builder mutable local + freeze một lần | Bộ đệm O(n), copy/freeze cuối | Tốt cho batch, ít snapshot trung gian |
| Persistent collection | Node mới theo phần thay đổi, thêm indirection | Nhiều version, sharing |
| Mutable aggregate + lock/actor | Ít copy, chi phí đồng bộ và ownership | Update thường xuyên, một owner rõ |
| Atomic immutable snapshot | Copy/state transition + CAS retry khi contention | Reader snapshot ổn định, update nguyên tử một reference |

Không thể lấy bảng này làm xếp hạng tốc độ cố định. Những yếu tố ảnh hưởng:

- Kích thước và hình dạng dữ liệu.
- Tỷ lệ đọc/ghi, số thread tranh chấp.
- Tần suất giữ lại snapshot cũ.
- HotSpot JIT, escape analysis, GC, cache locality.
- Chi phí validation hoặc tính toán nghiệp vụ ở mỗi update.
- Dữ liệu element là primitive, wrapper hay object lớn.

### Allocation rate khác retained memory

Một thuật toán có thể tạo nhiều object ngắn hạn được thu gom nhanh; một thuật toán khác tạo ít object hơn nhưng giữ chúng rất lâu trong cache. **B/op**, GC và heap footprint là các thước đo khác nhau.

Nếu performance quan trọng, hãy dùng **JMH** cho bước xử lý thuần có workload đại diện và **load test** cho service nhiều request đồng thời. Tạo hai implementation **cùng ngữ nghĩa và cùng input** rồi đo; không kết luận từ việc thấy từ khóa `new` hay `Stream` trong code.

## 31. Thiết kế API để biết thao tác nào tạo giá trị mới

Một API đọc tốt nên cho người dùng biết nó:

- **Trả snapshot**: `cart.snapshot()`, `currentCart()`, `readState()`.
- **Tạo giá trị mới**: `cart.withLineAdded(line)`, `calculateTotals(cart)`.
- **Thay state được sở hữu**: `store.add(line)`, `repository.save(cart)`.
- **Thực hiện side effect**: `publishOrderCreated(event)`, `chargePayment(request)`.

Ví dụ:

~~~java
Cart updated = addLine(existing, line);
~~~

cho thấy input và output là hai giá trị; ngược lại:

~~~java
cartStore.add(line);
~~~

có thể cập nhật trạng thái nội bộ của store. Tên không đủ để chứng minh hợp đồng, nhưng giảm nguy cơ **người gọi nghĩ một query không sửa trạng thái trong khi nó thật sự là command**.

### Tránh tên làm mờ ownership

| Tên mơ hồ | Lỗi suy luận | Tên/hợp đồng rõ hơn |
| --- | --- | --- |
| `getItems()` trả mutable list nội bộ | Caller có thể sửa state của aggregate | `itemsSnapshot()` hoặc kiểu bất biến |
| `updateCart(cart,line)` | Không biết sửa cart hay trả cart mới | `withLineAdded`, hoặc `cartStore.addLine` |
| `calculateTotal` sửa trường `cachedTotal` dùng chung | Query có side effect ẩn | Tách tính toán thuần và caching có owner |
| `merge` có đột biến input | Caller không biết bản nào đổi | Định nghĩa `mergeToNewValue` hoặc command rõ |
| `createImmutableView` bọc nguồn mutable | “Immutable” dễ hiểu thành snapshot | `unmodifiableViewOf` nếu đúng là view |

Tránh áp dụng máy móc hậu tố `Immutable` cho mọi class. Nếu object có field mutable và chỉ được bảo vệ bằng cách không lộ reference, hãy mô tả **encapsulation/ownership** thay vì gọi toàn bộ đồ thị là bất biến sâu.

## 32. Functional core / imperative shell: hai tầng phối hợp

Một hệ thống thực tế **phải có thay đổi**: nhận request, ghi database, gửi event, cập nhật metrics. Mục tiêu của FP không phải loại bỏ toàn bộ thay đổi trong thế giới thật, mà là **tách phép tính thuần và vùng điều phối hiệu ứng**.

~~~text
HTTP request / message
         │
         ▼
      Imperative shell
   ├── đọc dependency và Clock
   ├── lấy snapshot từ repository
   │
   ▼
      Functional core
   ├── validate input
   ├── calculate totals
   ├── derive next Cart snapshot
   └── build command/event values
         │
         ▼
      Imperative shell
   ├── optimistic lock / transaction
   ├── lưu trạng thái / outbox
   └── gửi response
~~~

Trong **functional core**, có thể sử dụng mutable accumulator bên trong một helper mà **không làm lộ mutation**. Trong **imperative shell**, các thành phần như repository/cache/connection pool vẫn mutable theo thiết kế, nhưng phải có hợp đồng consistency và ownership.

### Đừng nghĩ shell chỉ là nơi gọi `println`

Imperative shell phải xử lý những vấn đề có thật:

- Retry với điều kiện và số lần hữu hạn.
- Deadline/timeout và cancellation.
- Transaction boundary và lỗi hạ tầng.
- Idempotency khi thao tác có thể lặp lại.
- Resource acquire–use–release.
- Metrics, tracing và redaction.

Các cơ chế ấy **không tự được giải quyết** bằng một phép cập nhật immutable value. Ta cần vừa mô hình hóa giá trị rõ ràng vừa thiết kế hiệu ứng an toàn.

## 33. Chương trình Java 17 hoàn chỉnh: snapshot + local builder + state store

Đây là một phiên bản **tự chứa**, có thể lưu thành `ImmutableChoiceLab.java`. Nó minh họa bốn lớp trách nhiệm:

1. `Line`, `Cart`, `Totals` là **giá trị bất biến**.
2. `addLine` là **phép chuyển trạng thái thuần** trả Cart mới.
3. `CartBuilder` dùng **mutation cục bộ** và chỉ phát hành snapshot.
4. `CartStore` giữ một **reference mutable có đồng bộ CAS** đến trạng thái bất biến.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class ImmutableChoiceLab {
    private ImmutableChoiceLab() {}

    record Line(String sku, int quantity, long unitPriceCents) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0 ||
                unitPriceCents < 0L) {
                throw new IllegalArgumentException("invalid line");
            }
        }
    }

    record Cart(List<Line> lines, long revision) {
        Cart {
            lines = List.copyOf(lines);
            if (revision < 0L) {
                throw new IllegalArgumentException(
                    "negative revision"
                );
            }
        }
    }

    record Totals(long payableCents, long totalQuantity) {}

    static Cart addLine(Cart before, Line line) {
        Objects.requireNonNull(before, "before");
        Objects.requireNonNull(line, "line");

        List<Line> next = new ArrayList<>(before.lines());
        next.add(line);
        return new Cart(
            next,
            Math.addExact(before.revision(), 1L)
        );
    }

    static Totals summarizeWithLocalMutation(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long payableCents = 0L;
        long quantity = 0L;

        for (Line line : cart.lines()) {
            payableCents = Math.addExact(
                payableCents,
                Math.multiplyExact(
                    line.unitPriceCents(),
                    line.quantity()
                )
            );
            quantity = Math.addExact(
                quantity,
                (long) line.quantity()
            );
        }

        return new Totals(payableCents, quantity);
    }

    static Totals summarizeWithStreams(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long amount = cart.lines().stream()
            .mapToLong(line -> Math.multiplyExact(
                line.unitPriceCents(),
                line.quantity()
            ))
            .reduce(0L, Math::addExact);

        long quantity = cart.lines().stream()
            .mapToLong(Line::quantity)
            .reduce(0L, Math::addExact);

        return new Totals(amount, quantity);
    }

    static final class CartBuilder {
        private final List<Line> working = new ArrayList<>();
        private boolean built;

        CartBuilder add(Line line) {
            ensureOpen();
            working.add(Objects.requireNonNull(line, "line"));
            return this;
        }

        Cart build(long revision) {
            ensureOpen();
            Cart result = new Cart(working, revision);
            built = true;
            return result;
        }

        private void ensureOpen() {
            if (built) {
                throw new IllegalStateException(
                    "builder already finalized"
                );
            }
        }
    }

    static final class CartStore {
        private final AtomicReference<Cart> current =
            new AtomicReference<>(
                new Cart(List.of(), 0L)
            );

        Cart snapshot() {
            return current.get();
        }

        Cart add(Line line) {
            Objects.requireNonNull(line, "line");
            return current.updateAndGet(
                before -> addLine(before, line)
            );
        }
    }

    private static void check(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        Line a = new Line("A", 2, 1_000L);
        Line b = new Line("B", 3, 500L);

        List<Line> input = new ArrayList<>();
        input.add(a);

        Cart before = new Cart(input, 0L);
        input.add(b); // Không thể làm thay đổi before.
        check(before.lines().size() == 1, "copy on input");

        Cart after = addLine(before, b);
        check(before.lines().size() == 1, "old snapshot");
        check(after.lines().size() == 2, "new snapshot");
        check(after.revision() == 1L, "revision");

        Totals expected = new Totals(3_500L, 5L);
        check(
            summarizeWithLocalMutation(after).equals(expected),
            "local mutation summary"
        );
        check(
            summarizeWithStreams(after).equals(expected),
            "stream summary"
        );

        boolean outputIsUnmodifiable = false;
        try {
            after.lines().add(a);
        } catch (UnsupportedOperationException ex) {
            outputIsUnmodifiable = true;
        }
        check(outputIsUnmodifiable, "immutable output list");

        CartBuilder builder = new CartBuilder();
        Cart built = builder.add(a).add(b).build(1L);
        check(built.equals(after), "builder snapshot");

        boolean builderIsClosed = false;
        try {
            builder.add(a);
        } catch (IllegalStateException ex) {
            builderIsClosed = true;
        }
        check(builderIsClosed, "builder ownership");

        CartStore store = new CartStore();
        Cart oldStoreSnapshot = store.snapshot();
        Cart newStoreSnapshot = store.add(a);
        check(oldStoreSnapshot.lines().isEmpty(), "store old");
        check(newStoreSnapshot.lines().size() == 1, "store new");

        System.out.println("payableCents = " +
            expected.payableCents());
        System.out.println("totalQuantity = " +
            expected.totalQuantity());
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Biên dịch và chạy với **JDK 17**:

~~~bash
javac --release 17 ImmutableChoiceLab.java
java ImmutableChoiceLab
~~~

Kết quả mong đợi:

~~~text
payableCents = 3500
totalQuantity = 5
ALL CHECKS PASSED
~~~

**Không cần dependency ngoài hoặc preview features.** Đoạn mẫu giải thích cơ chế, không phải thư viện production đã xử lý persistence, transaction hoặc mọi tình huống đồng thời.

### Tại sao hai hàm tổng hợp là cùng một nghiệp vụ?

`summarizeWithLocalMutation` và `summarizeWithStreams` dùng cùng đơn giá, số lượng và phép tính kiểm tra overflow. Khác biệt là **cách cài đặt**, không phải công thức miền. Nếu benchmark một phiên bản nhanh hơn, ta mới có quyền cân nhắc hiệu năng sau khi đã chứng minh **cùng kết quả và cùng lỗi trên tập input hợp lệ/biên**.

### Vì sao demo có `CartStore` mutable?

Hệ thống phải lưu **bản giỏ hiện tại** ở một nơi nào đó. Lựa chọn giữ reference mutable ở một component riêng nhưng để các `Cart` là immutable giúp tách **“giá trị đang là gì?”** khỏi **“ai được phép quyết định chuyển sang bản mới?”**.

## 34. Cách kiểm thử hợp đồng bất biến và ownership

Một số lỗi thiết kế không bị bắt chỉ bằng assert kết quả tổng bằng 3500. Cần kiểm tra **ai còn quyền sửa dữ liệu** và snapshot có ổn định không.

### Nhóm A — đầu vào không thể làm đổi snapshot

~~~java
List<Line> source = new ArrayList<>();
source.add(new Line("A", 1, 100L));

Cart cart = new Cart(source, 0L);
source.add(new Line("B", 1, 200L));

if (cart.lines().size() != 1) {
    throw new AssertionError("input alias leaked");
}
~~~

### Nhóm B — không được sửa qua kết quả trả về

~~~java
try {
    cart.lines().clear();
    throw new AssertionError("list should be unmodifiable");
} catch (UnsupportedOperationException expected) {
    // Đúng hợp đồng List snapshot.
}
~~~

### Nhóm C — cập nhật không làm thay giá trị cũ

~~~java
Cart newer = addLine(
    cart,
    new Line("C", 1, 300L)
);

if (cart.lines().size() != 1 ||
    newer.lines().size() != 2) {
    throw new AssertionError("snapshots are not independent");
}
~~~

### Nhóm D — tính toán thuần không đổi input

~~~java
Cart savedBefore = cart;
Totals first = summarizeWithLocalMutation(cart);
Totals second = summarizeWithLocalMutation(cart);

if (!first.equals(second) ||
    !cart.equals(savedBefore)) {
    throw new AssertionError("unexpected change");
}
~~~

Kiểm tra `cart.equals(savedBefore)` riêng lẻ khá yếu vì đây là **cùng một tham chiếu**. Bằng chứng tốt hơn là định nghĩa `Cart` như value object bất biến, kiểm tra các giá trị đã biết và **không có đường sửa** qua component. Nếu thử với một lớp mutable khác, cần tạo **deep snapshot độc lập** của trạng thái trước lời gọi.

### Nhóm E — lỗi không để lại trạng thái nửa chừng

Hãy dựng một batch có ba dòng, trong đó dòng cuối vi phạm policy. Gọi `validateThenImport` và xác minh:

- Hàm ném hoặc trả lỗi theo contract.
- Giỏ `before` vẫn giữ giá trị ban đầu.
- Không có snapshot mới được phát hành.
- Nếu đã có I/O trước lỗi, cần test riêng transaction/compensation; không suy rằng staging cục bộ tự rollback.

### Nhóm F — concurrency có cùng kết quả cuối

Với `CartStore`, có thể cho hai thread thêm hai dòng khác nhau, dùng `CountDownLatch` làm điểm xuất phát chung, rồi đợi hoàn tất và kiểm tra snapshot cuối chứa **cả hai dòng**. Test đó mạnh hơn việc chỉ đếm callback, vì nó kiểm tra **trạng thái cuối**. Tuy nhiên, một test concurrency chạy pass không phải bằng chứng hình thức rằng mọi lịch xen kẽ đều đúng; kiến trúc CAS và hợp đồng updater thuần mới là cơ sở chính.

## 35. API contracts và property tests cho hai chiến lược

Khi so **bất biến toàn phần** và **mutation cục bộ có đóng gói**, hãy viết các thuộc tính độc lập với implementation.

### Luật 1 — không thay đổi input

\[
before = snapshot,\quad after = addLine(before,line)
\]

thì:

\[
before.lines = snapshot.lines
\]

theo giá trị, sau lời gọi thành công.

### Luật 2 — thêm đúng một dòng

Với `n` dòng trước khi thêm, `after` có `n+1` dòng và dòng mới nằm ở cuối (theo hợp đồng của ví dụ).

### Luật 3 — tổng tiền bằng tổng từng dòng

\[
payableCents(cart) =
\sum_{line\in cart.lines}
line.quantity \times line.unitPriceCents
\]

trong phạm vi số học không bị overflow; khi overflow, phải trả lỗi có chủ đích thay vì wrap.

### Luật 4 — hai cách cài cùng một phép toán

\[
summarizeWithLocalMutation(cart)=
summarizeWithStreams(cart)
\]

với mọi `Cart` hợp lệ mà phép tính thành công; các ca overflow cũng cần nhất quán về **loại lỗi**.

### Luật 5 — builder và copy-on-write cùng cho một giá trị

Nếu builder thêm các dòng `a,b,c` rồi build với revision đúng, kết quả phải bằng việc khởi tạo một Cart mới từ `List.of(a,b,c)` với cùng revision.

**Property-based testing** có thể sinh nhiều số lượng/đơn giá và kích thước list, nhưng generator phải loại trừ hoặc xử lý rõ những ca overflow, null và SKU không hợp lệ. Một property sai tiền đề có thể báo “bug” không tồn tại.

## 36. Ma trận quyết định: chọn bất biến hoàn toàn hay mutable cục bộ?

Đặt các câu hỏi theo thứ tự từ **ngữ nghĩa** đến **tối ưu**:

| Câu hỏi | Tín hiệu nên ưu tiên bất biến | Tín hiệu mutation cục bộ có đóng gói hợp lý |
| --- | --- | --- |
| Dữ liệu có là value snapshot công khai? | Nhiều reader, lịch sử, cache theo giá trị | Builder chỉ sống trước lúc phát hành |
| Có ai khác giữ alias? | Có, khó kiểm soát người sửa | Không; owner duy nhất rõ ràng |
| Có cần giữ phiên bản cũ? | Undo/audit/optimistic update | Chỉ cần kết quả cuối của một batch |
| Có concurrency? | Đọc chia sẻ nhiều, snapshot an toàn | Mutation ở một actor/lock hoặc thread cục bộ |
| Kích thước collection lớn? | Persistent structure hữu ích nếu nhiều version | Builder một lần có thể rẻ hơn copy mỗi bước |
| Có nhiều lần update liên tiếp? | Copy-on-write theo event nếu mỗi event có nghĩa | Batch khi contract chỉ cần một commit |
| Có exception giữa chừng? | Snapshot cũ tự ổn định | Staging rồi commit một lần |
| Có I/O/transaction? | Dữ liệu quyết định có thể immutable | Command/store mutable phải có transaction |
| Dữ liệu có mutable child? | Cần deep freeze hoặc immutable element | Giữ private và không lộ reference |
| Cần tối ưu CPU/GC? | Đo trên workload của cấu trúc bất biến | Đo cả giải pháp mutable local, không phỏng đoán |

### Quy tắc lựa chọn ngắn

**Ưu tiên bất biến cho những giá trị đi qua boundary hoặc được chia sẻ.** Cho phép **mutation trong vùng sở hữu duy nhất, ngắn hạn và không quan sát được từ ngoài**, đặc biệt khi xây dựng dữ liệu hoặc tổng hợp. Nếu một đối tượng **bắt buộc có trạng thái thay đổi lâu dài**, hãy đóng gói nó trong service/actor/store có giao thức đồng bộ và chỉ phát hành những snapshot an toàn khi thích hợp.

Điều đó không buộc mọi dự án xây thêm lớp `ImmutableCartBuilderFactoryStrategy` hay dùng một thư viện FP mới. Chọn **abstraction nhỏ nhất đủ diễn đạt hợp đồng**.

## 37. Những ngộ nhận và sai lầm thường gặp

| Nhận định/sai lầm | Vì sao chưa đúng? | Cách sửa |
| --- | --- | --- |
| “Có `final` là object bất biến.” | Final chỉ ngăn gán lại reference | Xem API sửa state và alias |
| “Record mặc định bất biến sâu.” | Component có thể chứa array/list/object mutable | Defensive copy và immutable elements |
| “`unmodifiableList` là snapshot.” | View có thể thấy thay đổi của source | `List.copyOf` khi cần snapshot |
| “`List.copyOf` luôn deep-copy.” | Chỉ snapshot collection ngoài | Freeze/copy từng element mutable |
| “`List.copyOf` luôn tạo object mới.” | Có thể tái sử dụng collection unmodifiable phù hợp | Dựa vào hợp đồng, không identity |
| “Không sửa qua accessor là đã bất biến.” | Có thể sửa qua alias caller đang giữ | Copy ở input và output khi cần |
| “Array trong record đã an toàn.” | Array mutable, accessor lộ reference | Clone ở cả hai chiều |
| “Không có setter thì chắc chắn bất biến.” | Có thể có mutable child, callback hoặc native resource | Xem toàn bộ đồ thị trạng thái |
| “Record equals so array theo nội dung.” | Component array dùng equality tham chiếu nếu không tùy biến | Value representation hoặc custom equality |
| “Mọi phép gán làm mất tính thuần.” | Mutable accumulator cục bộ có thể không quan sát được | Phân biệt implementation và boundary |
| “Cứ dùng Stream là pure.” | Callback có thể sửa shared state hoặc làm I/O | Tách functional core khỏi effects |
| “Bắt buộc copy list ở mọi bước.” | Có thể tạo chi phí O(n²) cho batch | Builder cục bộ + freeze một lần |
| “Mutation cục bộ luôn an toàn.” | Reference có thể escape qua callback/future/field | Kiểm tra ownership và lifetime |
| “Biến local không thể có data race.” | Object local có thể được capture bởi task đồng thời | Chụp snapshot hoặc đồng bộ |
| “Có snapshot bất biến là không cần đồng bộ.” | Shared reference vẫn cần publication/update có luật | volatile/AtomicReference/lock/actor |
| “AtomicReference làm mọi thao tác nguyên tử.” | Nó chỉ điều phối reference theo contract | Transaction cho nhiều tài nguyên |
| “`updateAndGet` chỉ gọi lambda một lần.” | CAS retry có thể gọi lại function | Updater thuần, không payment/log side effects |
| “CAS retry cũng retry HTTP tự động.” | Không có retry semantics cho I/O ngoài | Điều phối riêng với idempotency |
| “Revision tăng nghĩa là không thể lost update.” | Hai request có thể tạo cùng revision từ bản cũ | Conditional update/version check |
| “ConcurrentHashMap làm mọi value thread-safe.” | Value mutable vẫn có thể bị sửa không đồng bộ | Lưu immutable value/snapshot |
| “Bất biến làm biến mất mọi lỗi.” | Overflow, data validity, stale cache vẫn tồn tại | Hợp đồng lỗi và tests |
| “Staging cục bộ rollback DB.” | Chỉ rollback thay đổi chưa phát hành trong bộ nhớ | Transaction/compensation/outbox |
| “Đổi snapshot trong store = exactly once.” | Retry/timeout/network có thể giao lại command | Idempotency và xử lý trạng thái |
| “Persistent structure copy toàn bộ mỗi lần.” | Structural sharing có thể tái sử dụng nhánh | Đánh giá đúng implementation |
| “Structural sharing an toàn với node mutable.” | Shared node đổi làm hai snapshot đổi | Chia sẻ chỉ phần bất biến |
| “Ít object hơn luôn nhanh hơn.” | CPU, cache, GC và lifetime cùng ảnh hưởng | Đo bằng workload thực |
| “JMH chứng minh latency API tốt hơn.” | Microbenchmark không gồm I/O, queue và network | Load test end-to-end khi cần |
| “`Collections.unmodifiableList` từ source null vẫn xử lý tốt.” | Không tự xử lý null source; view có hợp đồng riêng | Xác định null policy rõ |
| “Không giữ reference tới state cũ là không cần immutable.” | Callback/monitoring/audit có thể vẫn giữ | Xác định lifecycle và consumers |
| “Mọi thay đổi trong hệ thống là dấu hiệu FP thất bại.” | Hệ thống thực phải tạo effect | Thiết kế boundary và ownership rõ |

**Tên lớp, từ khóa và cú pháp không tạo ra bất biến một cách thần kỳ.** Tính đúng đắn nằm ở việc mọi đường sửa đều bị **ngăn chặn, cô lập hoặc điều phối theo một hợp đồng rõ**.

## 38. Bài tập thực hành

Các bài dùng **Java 17**. Với mỗi bài, hãy nêu **kiểu input/output, quyền sở hữu dữ liệu, hành vi sau lỗi và bằng chứng kiểm thử**. Khi muốn tối ưu, giữ cùng ngữ nghĩa rồi mới đo hiệu năng.

### Bài 1 — `final` và mutable object

Tạo `final List<String> names = new ArrayList<>()`. Thêm hai phần tử rồi thử gán reference mới. Giải thích vì sao `names.add(...)` hợp lệ còn gán lại `names` không hợp lệ, và vì sao không nên đồng nhất “biến final” với “object immutable”.

### Bài 2 — Record có field List

Viết `record Team(String name,List<String> members)` không defensive copy. Tạo Team từ một `ArrayList`, sửa list nguồn, quan sát giá trị qua record. Sau đó bổ sung compact constructor `members = List.copyOf(members)` và viết test chứng minh snapshot không đổi.

### Bài 3 — Unmodifiable view và copy

Cho một `ArrayList<Integer>`, tạo:

~~~java
List<Integer> view =
    java.util.Collections.unmodifiableList(source);
List<Integer> snapshot = List.copyOf(source);
~~~

Sửa `source`, rồi viết assertion cho hai kết quả. Tại sao cả hai đều từ chối `add` nhưng chỉ một cái có nghĩa snapshot?

### Bài 4 — Phần tử mutable bên trong snapshot

Tạo `List<MutableItem>`, gọi `List.copyOf`, rồi sửa trường `quantity` của một element qua reference cũ. Thiết kế `ImmutableItem` để snapshot bảo toàn giá trị; viết test chứng minh lượng hàng không đổi sau mutation nguồn.

### Bài 5 — Array trong record

Viết `record Payload(byte[] bytes)`, thử đổi array trước/sau khi dựng record. Chỉnh record để clone ở constructor và accessor. Kiểm tra cả hai hướng aliasing. Nếu byte array có hàng trăm MB, thảo luận chi phí copy và khả năng đưa quyền sở hữu vào một component giới hạn.

### Bài 6 — Giá trị bất biến với invariant miền

Viết `CartLine(String sku,int quantity,long unitPriceCents)`. Từ chối SKU blank, quantity không dương, đơn giá âm. Giải thích vì sao chỉ viết record không tự xác minh các quy tắc này.

### Bài 7 — Copy-on-write và lịch sử

Viết `Cart addLine(Cart before,CartLine line)`. Cho `before` một dòng, gọi hai lần để tạo hai phiên bản khác nhau. Kiểm tra snapshot cũ không bị sửa, các revision đúng và thứ tự dòng đúng. Không dùng `before.lines().add(...)`.

### Bài 8 — Bài toán copy O(n²)

Tạo `n` tên sản phẩm bằng hai cách:

1. Mỗi lượt copy toàn bộ list rồi thêm một tên.
2. Dùng `ArrayList` cục bộ và `List.copyOf` một lần.

Đếm số phần tử/reference phải duyệt/copy theo `n`; suy ra công thức tổng ở mục 10. Không cần benchmark để nhận ra giới hạn độ phức tạp của thuật toán cụ thể.

### Bài 9 — Builder chỉ dùng một lần

Triển khai `CartBuilder` từ mục 15. Thử gọi `add` sau `build` và bảo đảm bị từ chối. Bổ sung test build lỗi và nêu builder còn mở hay đóng sau lỗi theo policy do bạn lựa chọn. Vì sao constructor Cart vẫn nên defensive-copy dù builder chỉ dùng một lần?

### Bài 10 — Mutable local accumulator

Viết hai hàm tính tổng giỏ:

~~~java
Totals summarizeWithStreams(Cart cart);
Totals summarizeWithLocalMutation(Cart cart);
~~~

Kiểm tra cùng giá trị trên danh sách rỗng, một dòng, nhiều dòng và overflow. Vì sao biến `total` thay đổi trong hàm thứ hai **không** đồng nghĩa Cart bị mutate?

### Bài 11 — Stream callback không thuần

Cho `List<MutableItem>` và một pipeline `map` vừa cộng số lượng vừa gọi `setQuantity`. Hãy chỉ ra tác dụng phụ quan sát được. Viết lại thành `ItemSnapshot` bất biến; so kết quả và nêu trường hợp việc tạo nhiều snapshot mới có thể tốn bộ nhớ hơn.

### Bài 12 — Mutable collector trong parallel stream

Giải thích tại sao:

~~~java
List<String> shared = new ArrayList<>();
items.parallelStream().forEach(
    item -> shared.add(item.id())
);
~~~

có data race. Viết lại bằng `map(...).toList()` hoặc collector phù hợp. Nếu kết quả yêu cầu đúng thứ tự ban đầu, điều kiện nào của Stream nguồn phải được giữ?

### Bài 13 — Escape qua callback

Một helper tạo `ArrayList` rồi truyền nó cho `Consumer<List<String>> callback` trước khi freeze. Nếu callback giữ reference và sửa sau này, bất biến nào bị đe dọa? Sửa API để callback nhận snapshot hoặc dữ liệu có kiểu bất biến.

### Bài 14 — Escape qua CompletableFuture

Viết một tác vụ `supplyAsync` đọc một danh sách được caller tiếp tục sửa sau submit. Giải thích vì sao biến local không loại data race. Tạo snapshot trước submit và nêu giới hạn khi element bên trong vẫn mutable.

### Bài 15 — AtomicReference và updater thuần

Tạo `CartStore` dùng `AtomicReference<Cart>`. Hai thread cùng gọi `addLine` với hai SKU khác nhau. Kiểm tra snapshot cuối có đủ hai dòng và revision tăng hai lần. Giải thích vì sao không được đặt `paymentClient.charge(...)` vào updater.

### Bài 16 — Lost update với revision

Hai request cùng đọc revision 5 rồi tạo hai snapshot revision 6. Mô tả nguy cơ nếu dùng lệnh DB `UPDATE` không kiểm tra revision. Thiết kế điều kiện update optimistic locking và phản hồi khi phát hiện conflict.

### Bài 17 — Cache chứa immutable value

Tạo một `ConcurrentHashMap<String,ProductView>`, với `ProductView` là record có `List<String> tags`. Thử đưa một list mutable vào record không copy, sau đó sửa nguồn. Thiết kế lại ProductView để cache trả snapshot ổn định.

### Bài 18 — Exception và atomicity cục bộ

Cho ba dòng nhập, dòng cuối vi phạm validation. So:

1. Thêm từng dòng vào list chia sẻ trước khi validate.
2. Validate vào list staging riêng rồi mới tạo Cart.

Kiểm tra trạng thái sau lỗi. Tại sao staging không tự rollback SQL hoặc một email đã gửi?

### Bài 19 — Persistent tree và structural sharing

Vẽ cây bất biến có bảy node. Cập nhật một lá bằng cách tạo lại chỉ node trên đường từ gốc tới lá. Chỉ ra những node còn được chia sẻ giữa phiên bản cũ và mới. Giải thích tại sao một node được chia sẻ mà mutable sẽ phá cả hai snapshot.

### Bài 20 — Equality của record có array

So hai `record ArrayKey(int[] values)` chứa hai array khác object nhưng có nội dung giống nhau. Vì sao mặc định `equals` không phải so sâu theo nội dung array? Đề xuất value type thay thế và test equality/hash code ổn định trong `HashMap`.

### Bài 21 — Chọn cách cập nhật theo tần suất đọc/ghi

Một hệ thống có 10.000 request đọc/giây, 2 lần cập nhật danh mục/giây và cần giữ 20 phiên bản cũ. Chọn một hướng giữa full copy, persistent data structure, mutable protected store và atomic snapshot; nêu trade-off về memory và publication. Không tự khẳng định phương án thắng khi chưa biết kích thước và dạng dữ liệu.

### Bài 22 — Một owner nhưng nhiều thread

Một actor sở hữu một map mutable, nhận message và trả `List.copyOf` cho caller. Hãy xác định những điều kiện cần có để snapshot an toàn: mailbox tuần tự, không lộ mutable children, snapshot được xây hoàn chỉnh, không gọi callback sửa state sai thời điểm. So với `synchronized` và CAS.

### Bài 23 — Từ pure core đến database transaction

Một service nhận command cập nhật giỏ và cần ghi Cart mới cùng outbox event. Thiết kế:

- Hàm thuần `calculateNextCart(before,command)`.
- Service điều phối đọc phiên bản hiện tại.
- Transaction lưu Cart + outbox.
- Retry khi optimistic conflict.

Giải thích vì sao pure transition và immutable snapshot **không tự** bảo đảm đúng-một-lần phát event.

### Bài 24 — Báo cáo quyết định thiết kế

Chọn một case trong dự án của bạn: nhập dữ liệu batch, state UI, cache, giỏ hàng hoặc bộ đếm. Viết một đề xuất ngắn trả lời:

1. Dữ liệu nào phải bất biến và vì sao?
2. Mutation nào được phép trong vùng cục bộ/owner nào?
3. Reference nào có thể escape qua API/async?
4. Cần đồng bộ/transaction hay chỉ snapshot?
5. Chi phí copy/GC nào đáng đo?
6. Những test nào chứng minh old/new snapshots và failure behavior?

Không chọn phương án chỉ vì cú pháp dùng nhiều `map` hoặc vì có ít phép gán.

## 39. Checklist trước khi phát hành một API có trạng thái

1. **Giá trị gì cần giữ ổn định?** Snapshot, event, view, cache key, hay chỉ một biến tạm?
2. **`final` có đang bị hiểu nhầm là immutable không?** Object có phương thức sửa không?
3. **Record có chứa mutable components không?** List, map, array, buffer hoặc object có setter?
4. **Constructor có tạo defensive copy khi cần không?** Không tin caller sẽ không sửa nguồn.
5. **Accessor có trả reference mutable không?** Đặc biệt với array hoặc nested collection.
6. **`unmodifiable view` có bị gọi nhầm thành snapshot không?**
7. **`List.copyOf`/`Map.copyOf` có đúng null policy không?**
8. **Các element bên trong có thực sự immutable không?** Copy ngoài có thể chưa đủ.
9. **Có invariant miền không?** Giá, số lượng, SKU, revision, timezone, currency?
10. **Ai sở hữu mutable state?** Một lời gọi, một builder, một actor, một service hay cả process?
11. **Mutation có thể escape không?** Return, field, callback, cache, future, nested object?
12. **Dữ liệu có bị dùng sau khi builder finalize không?** Có lifecycle rule rõ?
13. **Input có ổn định khi đang đọc không?** Có concurrent writer ngoài ý muốn không?
14. **Nếu có exception, state nửa chừng có bị lộ không?** Dùng staging hoặc transaction đúng mức.
15. **Giá trị old/new có thể cùng tồn tại không?** Có mutation vào shared subtree không?
16. **Có tham chiếu được publish giữa threads không?** Cơ chế visibility/safe publication nào?
17. **Update nhiều writer có tránh lost update không?** Lock, CAS, actor, optimistic transaction?
18. **CAS updater có thuần và có thể được gọi lại không?** Không có payment/I/O bên trong.
19. **Mutable cache có chứa value objects ổn định không?** ConcurrentHashMap không deep-freeze.
20. **Async lambda có capture object mutable không?** Snapshot được tạo vào lúc nào?
21. **Shared mutable collector có được dùng trong parallel stream không?** Nếu có, sửa thiết kế.
22. **Operation có cần đúng thứ tự/commit từng phần không?** Batch có thay đổi ngữ nghĩa?
23. **Persistent data structure có được dùng khi thật cần không?** Có measure size/version frequency?
24. **Object lớn có bị copy lặp vô ích không?** Có thể dùng builder/freeze hoặc sharing?
25. **Allocation và retained memory có được phân biệt không?** Không suy từ số lượng `new`.
26. **Đã kiểm tra equality/hash code khi làm key chưa?** Không dùng mutable key tùy tiện.
27. **Test có dùng oracle độc lập không?** Không chỉ kiểm tra hai implementation cùng một lỗi.
28. **Có test source alias, output mutation, failure, overflow và concurrency không?**
29. **Sự kiện/I/O có cần transaction hoặc idempotency không?** Immutable value không thay thế.
30. **Cách chọn có giúp người bảo trì suy luận dễ hơn không?** Có thể giải thích rõ ownership trong vài câu?

## 40. Ghi nhớ

**Bất biến toàn phần và thay đổi cục bộ có đóng gói không phải hai thái cực bắt buộc loại trừ nhau.** Bất biến quan trọng nhất ở nơi **dữ liệu trở thành giá trị được quan sát, chia sẻ, lưu làm snapshot hoặc dùng để suy luận theo hợp đồng**. Một biến tổng, bộ đệm hoặc builder mutable chỉ sống trong một lời gọi vẫn có thể là chi tiết triển khai của một hàm thuần nếu nó không ảnh hưởng trạng thái ngoài và không để alias có quyền sửa thoát ra.

**Java 17 không tự deep-freeze dữ liệu chỉ nhờ `final` hoặc `record`.** Cần hiểu aliasing, defensive copy, sự khác nhau giữa unmodifiable view và immutable snapshot, cùng tính bất biến của các phần tử lồng nhau. Dữ liệu bất biến giúp nhiều reader chia sẻ an toàn nhưng **cập nhật reference và trạng thái hệ thống** vẫn cần publication, CAS, lock, actor hoặc transaction theo phạm vi.

**Đánh đổi hiệu năng phải được lựa chọn theo workload.** Copy-on-write đơn giản có thể phù hợp với dữ liệu nhỏ; builder cục bộ rồi freeze thường hợp lý cho batch; persistent data structures có thể giảm copy khi giữ nhiều phiên bản lớn; còn mutable store có owner rõ có thể tốt cho state được cập nhật dày đặc. Không có lựa chọn chiến thắng mọi trường hợp nếu chưa biết size, frequency, lifetime, memory và concurrency.

Trong **FUNCTIONAL_PROGRAMMING**, mục tiêu không phải đếm số câu lệnh gán ít nhất mà là **giữ dữ liệu và tác dụng phụ trong những ranh giới có thể hiểu, kiểm tra và thay thế một cách an toàn**. Khi ranh giới bất biến được thiết kế đúng, ta có thể tận dụng cả **khả năng suy luận của hàm thuần** lẫn **hiệu quả của mutation cục bộ**, mà không đánh đổi tính đúng đắn hay khả năng bảo trì.
