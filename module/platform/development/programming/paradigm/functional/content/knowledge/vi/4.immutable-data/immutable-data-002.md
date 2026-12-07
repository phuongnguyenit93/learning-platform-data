# Bất biến nông, bất biến sâu và đồ thị đối tượng

Trong lập trình hàm, **dữ liệu bất biến** (*immutable data*) giúp chúng ta suy luận rằng một giá trị đã được tạo ra sẽ không âm thầm thay đổi giữa các bước xử lý. Tuy nhiên, một lớp Java có các trường `final`, một `record`, hay một `List` không cho phép gọi `add` **chưa chắc đã bất biến sâu**. Nếu một thuộc tính còn trỏ tới mảng, danh sách, bản đồ hoặc đối tượng mutable khác, nội dung có thể tiếp tục biến đổi qua một đường tham chiếu khác.

Để hiểu đúng, ta phải nhìn dữ liệu như một **đồ thị đối tượng**: các object là các đỉnh; mỗi trường tham chiếu hoặc phần tử collection là một cạnh. Tính bất biến của một object không chỉ phụ thuộc việc **đỉnh gốc** có setter hay không, mà còn phụ thuộc **những đỉnh có thể đi tới từ nó**, quyền sở hữu của các tham chiếu và khả năng có ai đó thay đổi trạng thái được quan sát qua đồ thị.

Bài thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Nội dung gắn với hàm thuần, referential transparency, tránh tác dụng phụ, chia sẻ cấu trúc dữ liệu, thiết kế value object và những đánh đổi về sao chép, bộ nhớ, đồng thời và hiệu năng.

> **Phạm vi:** Ví dụ dùng Java 17 trở lên (`record`, `sealed interface` nếu cần); các API `List.copyOf`/`Map.copyOf` có từ Java 10, `Stream.toList` từ Java 16. Chúng ta xét **bất biến theo hợp đồng API và ngữ nghĩa chương trình thông thường**, không dựa vào reflection phá đóng gói, `Unsafe` hay việc biến đổi object ngoài hợp đồng. Những đoạn code đánh dấu *phản mẫu* dùng để giải thích lỗi, không phải thiết kế nên áp dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến không thể gán lại**, **tham chiếu không thể gán lại**, **đối tượng không thể sửa**, **bất biến nông** và **bất biến sâu**.
2. Vẽ hoặc mô tả đồ thị các object, đường tham chiếu (*reachability*) và các trường hợp **aliasing**.
3. Giải thích vì sao `final`, `record`, `Collections.unmodifiableList` hoặc `List.copyOf` **không tự bảo vệ mọi object lồng nhau**.
4. Xây các value object bất biến bằng **defensive copy**, **API không làm lộ mutable state** và kiểm tra invariant ở constructor/factory.
5. Phân biệt **bản sao nông**, **bản sao sâu**, **snapshot**, **read-only view** và **persistent structural sharing**.
6. Hiểu vai trò của **DAG**, chu trình tham chiếu, identity và việc biểu diễn quan hệ đồ thị bằng **ID bất biến**.
7. Tránh nhầm giữa **bất biến sâu** với **thread safety** hoặc **safe publication**.
8. Kiểm chứng những tình huống **sửa nguồn sau khi tạo snapshot**, **sửa dữ liệu trả về**, **sửa phần tử lồng nhau** và **chia sẻ giữa phiên bản**.
9. Đánh giá chi phí thời gian/bộ nhớ của sao chép sâu so với chia sẻ node/giá trị bất biến.
10. Chọn độ sâu bất biến phù hợp yêu cầu, không lạm dụng sao chép hoặc loại bỏ mutation cục bộ một cách máy móc.

## 2. Ba khái niệm dễ bị dùng lẫn

Giả sử một biến Java tham chiếu tới một danh sách:

~~~java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();
names.add("An");    // Hợp lệ.
names.add("Bình");  // Hợp lệ.

// names = new ArrayList<>(); // Không biên dịch: biến final.
~~~

Ở đây:

- **Biến `names` không thể gán lại** cho một reference khác sau khi khởi tạo.
- **Đối tượng `ArrayList` vẫn sửa được** bằng `add`, `remove` hoặc `set`.
- **Các giá trị `String` bất biến**, nhưng cấu trúc danh sách đang giữ chúng vẫn thay đổi.

| Cụm từ | Phạm vi bảo đảm | Điều không được suy ra |
|---|---|---|
| `final` cho biến cục bộ | Không gán lại biến | Đối tượng được trỏ tới không tự đóng băng |
| `final` cho trường instance | Sau khởi tạo hợp lệ không gán trường sang reference mới bằng mã thông thường | Target và object con có thể mutable |
| **Unmodifiable collection** | Không cho sửa qua API của collection được công bố | Phần tử có thể mutable; view còn phụ thuộc backing object |
| **Shallow immutability** | Không thể sửa trực tiếp trạng thái/top-level structure qua API đã đóng | Các object reachable có thể sửa |
| **Deep immutability** | Không thể thay đổi giá trị quan sát được qua toàn bộ đồ thị được bảo vệ | Không tự loại bỏ I/O/đồng hồ hoặc bảo đảm mọi hoạt động đều thuần |

**Quy tắc nền tảng:** `final reference` và `immutable object` là **hai khẳng định khác nhau**.

## 3. Dữ liệu là một đồ thị, không chỉ là một object

Xét cấu trúc:

~~~java
record Address(String city) {}

record Profile(String name, java.util.List<Address> addresses) {}
~~~

Đồ thị có thể trông như sau:

~~~mermaid
flowchart LR
    P["Profile<br/>name='An'"] --> L["List&lt;Address&gt;"]
    P --> N["String 'An'"]
    L --> A1["Address 'Hà Nội'"]
    L --> A2["Address 'Đà Nẵng'"]
    A1 --> S1["String 'Hà Nội'"]
    A2 --> S2["String 'Đà Nẵng'"]
~~~

Các cạnh biểu diễn reference từ:

- `Profile` đến đối tượng `List`.
- `List` đến các `Address`.
- `Address` đến `String`.

Nếu danh sách được tạo bằng `new ArrayList<>()` và một phần khác của chương trình cũng giữ reference tới nó, phần khác ấy có thể thêm địa chỉ. **Record gốc không đổi reference**, nhưng `profile.addresses()` trả dữ liệu khác sau mutation.

### Reachability: điều gì nằm trong đồ thị cần bảo vệ?

Một object \(y\) **reachable** từ root \(x\) nếu có đường đi qua không hoặc nhiều trường tham chiếu/phần tử collection từ \(x\) tới \(y\). Bất biến sâu của một **giá trị tổng hợp** cần xác định chính xác những phần reachable nào **thuộc giá trị** và cần được bảo vệ.

Điều này không có nghĩa mọi object ngẫu nhiên được một field tham chiếu tới phải bị cấm thay đổi trong cả hệ thống. Ví dụ, một service object có thể giữ logger hoặc clock theo **dependency**, nhưng khi đó ta không nên tự coi **toàn bộ service graph** là một value object bất biến sâu. **Ranh giới ngữ nghĩa** quan trọng.

## 4. Bất biến nông nghĩa là gì?

Một object **bất biến nông** (*shallowly immutable*) giữ các field/đầu mối cấu trúc ổn định nhưng không bảo đảm giá trị của những object được tham chiếu cũng ổn định.

~~~java
import java.util.ArrayList;
import java.util.List;

record Team(String name, List<String> members) {}

List<String> aliases = new ArrayList<>(List.of("An"));
Team team = new Team("A", aliases);

aliases.add("Bình");

System.out.println(team.name());    // A
System.out.println(team.members()); // [An, Bình]
~~~

`Team.name` không đổi; `Team.members` vẫn cùng reference ban đầu, nhưng danh sách đã thêm phần tử.

**Lỗi suy luận phổ biến:** thấy record không có setter rồi cho rằng toàn bộ object là một snapshot. Record sinh ra **component field final**, accessor, `equals`/`hashCode`/`toString`, nhưng không tự deep-copy dữ liệu được truyền vào.

## 5. Bất biến sâu là một hợp đồng bắc cầu

Khi nói một giá trị tổng hợp **bất biến sâu** (*deeply immutable*), ta mong những quan sát giá trị thuộc toàn bộ đồ thị của nó **không thay đổi** sau khi đã tạo và công bố.

Giả sử:

~~~java
record City(String name) {}
record ImmutableTeam(String name, List<City> members) {
    ImmutableTeam {
        members = List.copyOf(members);
    }
}
~~~

Nếu các component là `String`/`City` chứa `String` bất biến, và caller không thể sửa list qua accessor, các dữ liệu **thuộc giá trị `ImmutableTeam`** là bất biến theo API thông thường.

~~~java
List<City> source = new ArrayList<>(
    List.of(new City("Hà Nội"))
);
ImmutableTeam frozen = new ImmutableTeam("Nhóm A", source);

source.add(new City("Huế"));

System.out.println(frozen.members().size()); // 1
// frozen.members().add(new City("Huế")); // UnsupportedOperationException.
~~~

Ở đây kết quả ổn định vì:

1. Constructor tạo snapshot cấu trúc `List` thay vì giữ mutable alias.
2. Phần tử `City` là value object chứa `String` bất biến.
3. Getter trả list không sửa được; không có đường công khai để mutate list.

Điểm 2 **quyết định tính sâu**. Thay `City` bằng một object có mảng mutable có thể làm ví dụ mất bất biến sâu dù constructor vẫn gọi `List.copyOf`.

## 6. Tính bất biến cần được phát biểu theo hành vi quan sát

Giả sử gọi:

~~~java
int before = frozen.members().size();
// Ở nơi khác, source bị thêm nhiều phần tử.
int after = frozen.members().size();
~~~

Nếu thiết kế đảm bảo bất biến sâu, `before == after` theo giá trị đang xét. Không cần biết người gọi giữ reference hay không; quan sát qua `frozen` phải ổn định.

Ta có thể biểu diễn:

\[
\forall t_1,t_2 \text{ sau khi công bố},\quad
\operatorname{value}(snapshot,t_1)=
\operatorname{value}(snapshot,t_2).
\]

Điều này là phát biểu về **giá trị mà snapshot biểu diễn**, không có nghĩa:

- Mọi phương thức trên object đều thuần nếu nó có thể đọc clock hoặc làm I/O.
- Chương trình không thể tạo một **snapshot mới** với dữ liệu khác.
- Runtime không có bất kỳ mutation nội bộ nào (ví dụ cache vô hình dưới abstraction).
- Một hệ thống ngoài JVM như database được snapshot theo chỉ vì object có một field `id`.

## 7. final khóa field, không khóa đồ thị con

~~~java
final class CounterHolder {
    private final java.util.concurrent.atomic.AtomicInteger value =
        new java.util.concurrent.atomic.AtomicInteger(0);

    int increment() {
        return value.incrementAndGet();
    }

    int current() {
        return value.get();
    }
}
~~~

Trường `value` là `final`; nhưng đối tượng `AtomicInteger` vẫn thay đổi mỗi lần gọi `increment`. Hơn nữa, `AtomicInteger` là **thread-safe cho các thao tác riêng của nó**, nhưng điều đó không khiến `CounterHolder` bất biến.

### final và cú pháp gán

~~~java
final StringBuilder text = new StringBuilder("A");
text.append("B"); // Hợp lệ, dữ liệu object thay đổi.

// text = new StringBuilder("C"); // Không biên dịch.
~~~

`StringBuilder` là mutable object. Đưa nó vào field final của record hoặc class **không biến nó thành String**.

## 8. Record không phải công cụ deep freeze

~~~java
import java.util.ArrayList;
import java.util.List;

record BadOrder(String id, List<String> items) {}

List<String> items = new ArrayList<>(List.of("Bút"));
BadOrder before = new BadOrder("O-1", items);

items.add("Sách");
System.out.println(before.items()); // [Bút, Sách]
~~~

Vẫn có một reference tới `items` bên ngoài object. Đó là **aliasing**.

Một biến thể sâu hơn:

~~~java
record BadBatch(List<StringBuilder> labels) {}

StringBuilder label = new StringBuilder("A");
BadBatch batch = new BadBatch(List.of(label));
label.append("B");
System.out.println(batch.labels().get(0)); // AB
~~~

Ở đây **cấu trúc list không thay đổi**, nhưng **phần tử bên trong** biến đổi. Vì vậy không thể suy từ việc list không cho `add` rằng mọi quan sát qua list đều ổn định.

## 9. Aliasing làm một mutation lan qua nhiều đường tham chiếu

~~~java
List<String> shared = new ArrayList<>(List.of("A"));

record Box(List<String> values) {}

Box left = new Box(shared);
Box right = new Box(shared);

shared.add("B");

System.out.println(left.values());  // [A, B]
System.out.println(right.values()); // [A, B]
~~~

Trong đồ thị:

~~~text
left  -> shared ArrayList <- right
                  ^
                  |
              caller variable
~~~

Một thao tác `shared.add("B")` làm cả hai `Box` cùng thay đổi quan sát. Điều này có thể phá:

- Tính trong suốt tham chiếu của một phép tính trên `Box`.
- Snapshot undo/redo.
- So sánh `equals` giữa các thời điểm.
- Tính đúng của cache, map key hoặc dữ liệu được xử lý đồng thời.

### Sửa một alias không làm «hai đối tượng gốc nhập làm một»

`left != right` vẫn là hai record instance riêng. Chúng **dùng chung một node con mutable**. Để tìm bug, phải theo dõi **đường tham chiếu**, không chỉ identity của root.

## 10. Unmodifiable view khác snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.set(0, "X");

System.out.println(view); // [X, B]
// view.add("C"); // UnsupportedOperationException.
~~~

`Collections.unmodifiableList(source)` chỉ bọc **đường sửa qua wrapper**. Nó **không sao chép** dữ liệu và không tước quyền sửa của người khác đang giữ `source`.

Đây là **read-only view** chứ không phải immutable snapshot độc lập.

Một ví dụ rủi ro trong API:

~~~java
final class UnsafeRegistry {
    private final List<String> items = new ArrayList<>();

    List<String> view() {
        return Collections.unmodifiableList(items);
    }

    void register(String item) {
        items.add(item);
    }
}
~~~

Người gọi không thể gọi `view().add`, nhưng cùng một view sẽ hiển thị các mục mới sau `register`. Điều đó **có thể là thiết kế có chủ đích** cho live view; chỉ sai khi API đã hứa *snapshot bất biến*.

## 11. List.copyOf tạo snapshot cấu trúc, không deep-copy phần tử

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]
~~~

`List.copyOf` (Java 10+) tạo một list **unmodifiable** thể hiện các phần tử của nguồn tại thời điểm lấy snapshot cấu trúc (với nguồn mutable hợp lệ, không có mutation đồng thời). Nó không deep-copy từng phần tử:

~~~java
StringBuilder builder = new StringBuilder("A");
List<StringBuilder> source = new ArrayList<>(List.of(builder));
List<StringBuilder> snapshot = List.copyOf(source);

builder.append("B");
System.out.println(snapshot.get(0)); // AB
~~~

**Sự thật cần nhớ:** danh sách **không đổi cấu trúc**, nhưng object `StringBuilder` trong danh sách **có thể thay đổi nội dung**.

### Những chi tiết hợp đồng

- `List.copyOf` không cho phần tử `null`; null gây `NullPointerException`.
- Nếu đối số vốn là một list không sửa được theo điều kiện implementation cho phép, API có thể **dùng lại instance** thay vì cấp phát bản mới; **không kiểm tính bất biến bằng `a != b`**.
- Không bảo đảm việc copy từ một collection đang bị mutate đồng thời mà không có đồng bộ sẽ tạo snapshot nhất quán.
- `List.of(...)` tạo collection unmodifiable nhưng **không** deep-copy các object phần tử.
- `Stream.toList()` trả list unmodifiable (Java 16+) nhưng **không** biến phần tử mutable thành immutable.

## 12. Mảng cần sao chép cả khi nhận lẫn khi trả

Mảng Java là mutable:

~~~java
byte[] bytes = {1, 2, 3};
bytes[0] = 99;
~~~

Phản mẫu:

~~~java
record BadPacket(byte[] payload) {}

byte[] input = {1, 2};
BadPacket packet = new BadPacket(input);

input[0] = 9;
System.out.println(packet.payload()[0]); // 9
~~~

Một API có snapshot payload thực sự:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class PacketSnapshot {
    private final byte[] payload;

    PacketSnapshot(byte[] source) {
        Objects.requireNonNull(source, "source");
        this.payload = Arrays.copyOf(source, source.length);
    }

    byte[] copyPayload() {
        return Arrays.copyOf(payload, payload.length);
    }

    int size() {
        return payload.length;
    }
}
~~~

Sao chép khi nhận tránh caller sửa nguồn làm thay snapshot. Sao chép khi trả tránh caller sửa mảng getter trả ra.

~~~java
byte[] source = {1, 2, 3};
PacketSnapshot frozen = new PacketSnapshot(source);
source[0] = 99;

byte[] exported = frozen.copyPayload();
exported[1] = 88;

System.out.println(frozen.copyPayload()[0]); // 1
System.out.println(frozen.copyPayload()[1]); // 2
~~~

**Đánh đổi:** hai lượt sao chép có chi phí theo kích thước mảng \(O(n)\). Nếu dữ liệu lớn và cần xử lý nhiều lần, hãy cân nhắc một abstraction immutable, ownership rõ ràng hoặc chia sẻ dữ liệu thật sự đã đóng băng.

## 13. Getter trả collection mutable là lỗ hổng phổ biến

~~~java
final class UnsafeCatalog {
    private final List<String> products =
        new ArrayList<>(List.of("Bút"));

    List<String> products() {
        return products; // Làm lộ state nội bộ.
    }
}
~~~

Caller có thể:

~~~java
UnsafeCatalog catalog = new UnsafeCatalog();
catalog.products().clear();
~~~

Mặc dù field `products` là `private final`, caller vẫn sửa được **đối tượng** mà field trỏ tới.

Một lựa chọn:

~~~java
final class CatalogSnapshot {
    private final List<String> products;

    CatalogSnapshot(List<String> source) {
        products = List.copyOf(source);
    }

    List<String> products() {
        return products; // Được: các String bất biến.
    }
}
~~~

Đây là ví dụ thích hợp **trả trực tiếp list unmodifiable** khi **phần tử cũng bất biến**. Không cần copy list mỗi lần getter nếu API đã bảo đảm cấu trúc và nội dung ổn định.

## 14. List.copyOf không sửa được sai lầm về các object lồng nhau

~~~java
import java.util.ArrayList;
import java.util.List;

final class EditableLine {
    private String title;

    EditableLine(String title) {
        this.title = title;
    }

    void rename(String next) {
        title = next;
    }

    String title() {
        return title;
    }
}

record ShallowInvoice(List<EditableLine> lines) {
    ShallowInvoice {
        lines = List.copyOf(lines);
    }
}

EditableLine line = new EditableLine("Bút");
ShallowInvoice invoice = new ShallowInvoice(List.of(line));
line.rename("Sách");

System.out.println(invoice.lines().get(0).title()); // Sách
~~~

`ShallowInvoice` đã **đóng băng cấu trúc list**, nhưng không đóng băng `EditableLine`. Đồ thị vẫn có một node mutable reachable.

Giải pháp là **chuyển dữ liệu mutable thành giá trị bất biến**:

~~~java
record LineSnapshot(String title) {}

record ImmutableInvoice(List<LineSnapshot> lines) {
    ImmutableInvoice {
        lines = List.copyOf(lines);
    }
}

List<LineSnapshot> lines = List.of(
    new LineSnapshot(line.title())
);
ImmutableInvoice snapshot = new ImmutableInvoice(lines);
~~~

Nếu `LineSnapshot.title` là `String` và không chứa mutable reference khác, snapshot này không phụ thuộc việc `line.rename(...)` được gọi ở tương lai.

**Phải bảo vệ cả phần tử lẫn cấu trúc:** copy list chứa object mutable vẫn không đủ.

## 15. Map, Set và những bẫy tương tự

`Map.copyOf` và `Set.copyOf` tạo container unmodifiable nhưng **không deep-copy key/value hoặc phần tử**.

~~~java
import java.util.Map;

StringBuilder mutableValue = new StringBuilder("A");
Map<String, StringBuilder> snapshot =
    Map.copyOf(Map.of("k", mutableValue));

mutableValue.append("B");

System.out.println(snapshot.get("k")); // AB
~~~

Nếu dùng key có `equals`/`hashCode` phụ thuộc mutable state, việc sửa key có thể phá khả năng tra cứu của hash map/set ngay cả khi **chính container không cho put/remove**.

| API | Container có sửa qua reference được không? | Tạo deep immutable graph? |
|---|---|---|
| `List.copyOf(source)` | Không | Không, chỉ bảo vệ cấu trúc phần tử |
| `Set.copyOf(source)` | Không | Không, phần tử vẫn có thể mutable |
| `Map.copyOf(source)` | Không | Không, key/value vẫn có thể mutable |
| `Collections.unmodifiableMap(map)` | Không qua wrapper | Không; còn là view của backing map |
| Bản dựng từ immutable keys/values + copy cấu trúc | Không theo API đã thiết kế | Có thể, nếu mọi thành phần reachable thuộc giá trị đều immutable |

**Lưu ý Java:** các factory `copyOf` nêu trên không chấp nhận null theo hợp đồng. `Set.copyOf` có thể loại các phần tử trùng theo equality; `Map.copyOf` không cam kết thứ tự duyệt. Không dùng chúng khi hợp đồng nghiệp vụ yêu cầu giữ thứ tự cụ thể mà chưa kiểm representation.

## 16. Snapshot cấu trúc và snapshot ngữ nghĩa

Hai câu hỏi khác nhau:

1. **Cấu trúc container có tách khỏi nguồn không?** `List.copyOf` trả lời có đối với collection mutable hợp lệ.
2. **Giá trị được biểu diễn qua container có ổn định không?** Cần xem từng phần tử và những object reachable qua chúng.

~~~text
Nguồn:
MutableList -> MutableAddress("A")

List.copyOf:
ImmutableList -> CÙNG MutableAddress("A")

sourceAddress.rename("B")

Quan sát qua ImmutableList: MutableAddress("B")
~~~

Trong mô hình này, **copy cấu trúc là nông**, không phải snapshot đầy đủ của nội dung địa chỉ.

Một snapshot **ngữ nghĩa** của địa chỉ:

~~~java
record AddressSnapshot(String city) {}

static AddressSnapshot snapshotOf(EditableAddress source) {
    return new AddressSnapshot(source.city());
}
~~~

Ở ví dụ minh họa này, `EditableAddress` là kiểu mutable giả định có phương thức `city()` trả `String`. Điểm chính là **chụp giá trị `String`** đang được quan sát, thay vì giữ lại reference mutable `EditableAddress`.

## 17. Deep copy khác deep immutability

**Deep copy** là **quá trình** tạo những object mới cho các phần cần sao chép trong đồ thị. **Deep immutability** là **thuộc tính/hợp đồng** của kết quả.

~~~text
Đồ thị nguồn mutable:
root0 -> list0 -> item0

Deep copy thành các object mới nhưng vẫn mutable:
root1 -> list1 -> item1

Ngay sau copy: hai đồ thị độc lập.
Sau này: item1 vẫn có thể bị sửa!
~~~

Một deep copy có thể trả đối tượng **mutable độc lập**; như vậy nó không tự là giá trị bất biến.

Ngược lại, hai phiên bản immutable có thể **chia sẻ cùng một node bất biến**, không cần deep-copy tất cả node.

### Bảng so sánh

| Chiến lược | Tạo object mới | Đường sửa còn tồn tại? | Cách dùng |
|---|---|---|---|
| Alias `b = a` | Không | Có nếu `a` mutable | Không phải snapshot |
| Shallow copy | Top-level; có thể giữ child references | Có thể qua child | Cần kiểm graph |
| Deep copy mutable | Nhiều node theo đồ thị | Có, qua bản copy riêng | Tách quyền sở hữu |
| Deep immutable snapshot | Bảo vệ mọi phần của giá trị | Không qua API hợp lệ | Stable value, pure core |
| Persistent structural sharing | Tạo node mới cho phần thay đổi, dùng chung node bất biến | Không trên node được chia sẻ | Nhiều version hiệu quả |

**Điểm cốt lõi:** số object được sao chép và mức độ bất biến **không đồng nghĩa**.

## 18. Cùng một object con có thể xuất hiện ở nhiều nhánh

Một đồ thị không nhất thiết là cây. Một node có thể được **hai parent cùng tham chiếu**:

~~~text
         root
        /    \
      left   right
        \    /
         shared
~~~

Nếu `shared` bất biến, việc **chia sẻ đúng một instance** thường an toàn và có thể tiết kiệm bộ nhớ.

~~~java
record Tag(String label) {}

Tag shared = new Tag("IMPORTANT");
List<Tag> left = List.of(shared);
List<Tag> right = List.of(shared);

System.out.println(left.get(0) == right.get(0)); // true
~~~

Nếu `shared` mutable, hai nhánh cùng có thể thấy mutation:

~~~java
StringBuilder sharedText = new StringBuilder("A");
List<StringBuilder> left = List.of(sharedText);
List<StringBuilder> right = List.of(sharedText);

sharedText.append("B");
System.out.println(left.get(0));  // AB
System.out.println(right.get(0)); // AB
~~~

**Sao chép sâu có thể thay đổi quan hệ identity:** nếu một thuật toán clone tạo **hai bản copy khác nhau** cho cùng object con, đồ thị đích không còn giữ quan hệ `left.child == right.child`. Điều đó có thể đúng khi mục tiêu là **giá trị độc lập**, nhưng sai nếu identity/chia sẻ là một phần của ý nghĩa nghiệp vụ.

Muốn clone một đồ thị giữ quan hệ alias, thuật toán thường cần **bảng ghi nhớ identity từ node nguồn sang node đích** (ví dụ `IdentityHashMap`) và quy trình xử lý node được gặp nhiều lần.

## 19. Chu trình tham chiếu làm deep copy khó hơn

Đồ thị object có thể có chu trình:

~~~java
final class MutableNode {
    MutableNode next;
}

MutableNode a = new MutableNode();
MutableNode b = new MutableNode();
a.next = b;
b.next = a;
~~~

~~~text
a -> b
^    |
|____|
~~~

Một hàm clone đệ quy ngây thơ:

~~~java
// Phản mẫu ý tưởng:
// Node clone(Node n) {
//     Node copy = new Node();
//     copy.next = clone(n.next);
//     return copy;
// }
~~~

có thể đệ quy vô hạn hoặc `StackOverflowError` trên chu trình. Một thuật toán sao chép đồ thị thật phải:

1. Nhận diện các node đã gặp **theo identity**, không chỉ theo `equals`.
2. Có cơ chế tạo node đích và đăng ký ánh xạ trước khi duyệt cạnh tiếp.
3. Xử lý nhiều cạnh cùng trỏ tới một node.
4. Xác định cách giữ/bỏ chu trình theo **mô hình miền**.

Đừng nhầm với việc **cấm mọi chu trình** trong cấu trúc bất biến. Ta có thể biểu diễn quan hệ chu trình bằng **ID bất biến** thay vì yêu cầu các object final phải giữ reference trực tiếp vòng tròn.

## 20. Biểu diễn đồ thị có chu trình bằng ID bất biến

Ví dụ quan hệ:

~~~text
Node 1 --link--> Node 2
Node 2 --link--> Node 1
~~~

Ta có thể biểu diễn bằng:

~~~java
record NodeValue(
    int id,
    String label,
    List<Integer> linkIds
) {
    NodeValue {
        linkIds = List.copyOf(linkIds);
    }
}
~~~

`NodeValue` không cần trỏ trực tiếp tới một `NodeValue` khác. Các cạnh là **ID**, mỗi node là một value object bất biến (nếu `label` là `String` và ID không null).

Một snapshot đồ thị có thể giữ:

~~~java
Map<Integer, NodeValue> nodesById;
~~~

và xác thực rằng:

- Không có ID trùng lặp.
- Mỗi liên kết tới ID tồn tại, hoặc có chính sách rõ cho liên kết ngoài.
- Không có null nếu hợp đồng cấm.
- Sau khi freeze, không có API mutate map, list cạnh hoặc nội dung node.

**Ưu điểm:** quan hệ có chu trình nhưng đồ thị các **tham chiếu Java giữa các value object** không cần tạo chu trình. Đó là cách tách **đồ thị miền** khỏi **đồ thị reference trong heap**.

## 21. Ví dụ Java 17 hoàn chỉnh: snapshot đồ thị bất biến sâu

Đoạn code dưới là một chương trình **độc lập**, có thể biên dịch với tên lớp `ImmutableGraphDemo`. Nó chụp snapshot từ các bản ghi đầu vào có danh sách cạnh mutable, validate liên kết và duyệt đồ thị có chu trình mà không sửa snapshot.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;

public final class ImmutableGraphDemo {
    private ImmutableGraphDemo() {}

    // Nguồn có thể giữ một list mutable từ bên ngoài.
    record NodeInput(int id, String label, List<Integer> linkIds) {}

    // Mỗi node trong snapshot là một value object bất biến.
    record NodeSnapshot(int id, String label, List<Integer> linkIds) {
        NodeSnapshot {
            Objects.requireNonNull(label, "label");
            linkIds = List.copyOf(
                Objects.requireNonNull(linkIds, "linkIds")
            );
        }
    }

    static final class GraphSnapshot {
        private final Map<Integer, NodeSnapshot> nodes;

        GraphSnapshot(List<NodeInput> inputs) {
            Objects.requireNonNull(inputs, "inputs");
            Map<Integer, NodeSnapshot> draft = new HashMap<>();

            for (NodeInput input : inputs) {
                Objects.requireNonNull(input, "node input");
                NodeSnapshot frozen = new NodeSnapshot(
                    input.id(),
                    input.label(),
                    input.linkIds()
                );
                NodeSnapshot previous = draft.putIfAbsent(
                    frozen.id(), frozen
                );
                if (previous != null) {
                    throw new IllegalArgumentException(
                        "Duplicate node ID: " + frozen.id()
                    );
                }
            }

            // Mọi cạnh phải trỏ tới ID đã có trong snapshot.
            for (NodeSnapshot node : draft.values()) {
                for (int targetId : node.linkIds()) {
                    if (!draft.containsKey(targetId)) {
                        throw new IllegalArgumentException(
                            "Missing target: " + targetId
                        );
                    }
                }
            }

            this.nodes = Map.copyOf(draft);
        }

        Optional<NodeSnapshot> node(int id) {
            return Optional.ofNullable(nodes.get(id));
        }

        int size() {
            return nodes.size();
        }

        Set<Integer> reachableFrom(int startId) {
            if (!nodes.containsKey(startId)) {
                return Set.of();
            }

            // Mutation chỉ nằm trong các biến cục bộ của phép duyệt.
            Set<Integer> visited = new HashSet<>();
            ArrayDeque<Integer> pending = new ArrayDeque<>();
            pending.addLast(startId);

            while (!pending.isEmpty()) {
                int currentId = pending.removeFirst();
                if (visited.add(currentId)) {
                    for (int linkedId :
                            nodes.get(currentId).linkIds()) {
                        pending.addLast(linkedId);
                    }
                }
            }

            return Set.copyOf(visited);
        }
    }

    public static void main(String[] args) {
        List<Integer> linksOfOne = new ArrayList<>(List.of(2));
        List<NodeInput> input = new ArrayList<>(List.of(
            new NodeInput(1, "A", linksOfOne),
            new NodeInput(2, "B", List.of(1))
        ));

        GraphSnapshot snapshot = new GraphSnapshot(input);

        // Sửa cả list cạnh và nguồn sau khi snapshot đã tạo.
        linksOfOne.add(1);
        input.clear();

        System.out.println(snapshot.size()); // 2
        System.out.println(
            snapshot.node(1).orElseThrow().linkIds()
        ); // [2], không phải [2, 1].

        System.out.println(
            snapshot.reachableFrom(1).equals(Set.of(1, 2))
        ); // true, dù quan hệ miền có chu trình 1 <-> 2.

        // Bị từ chối qua API công bố:
        // snapshot.node(1).orElseThrow().linkIds().add(3);
    }
}
~~~

### Vì sao snapshot này bất biến sâu theo mô hình đã chọn?

- `GraphSnapshot.nodes` là một map `private final` được tạo từ bản sao cấu trúc.
- Mỗi `NodeSnapshot` chứa `int`, `String` và `List<Integer>` được bảo vệ bằng `List.copyOf`.
- `Integer` và `String` là các value objects bất biến theo cách sử dụng thông thường.
- `node` trả `NodeSnapshot` bất biến; không có setter và không làm lộ mutable list.
- `reachableFrom` chỉ mutate `visited`/`pending` cục bộ rồi trả một `Set.copyOf`.
- Các cạnh chỉ là ID, nên quan hệ chu trình **không** bắt buộc có reference mutable giữa các node.

### Giới hạn thực tế

Constructor duyệt nguồn rồi copy. Nếu **một thread khác sửa nguồn đồng thời trong lúc freeze**, ví dụ chưa có đồng bộ/ownership, ta không được hứa snapshot nhất quán. Ví dụ đặt **tiền điều kiện nguồn ổn định trong suốt quá trình dựng**.

Thứ tự duyệt `Map.copyOf` và `Set.copyOf` **không được cam kết**; phép kiểm ở `main` dùng equality của `Set` thay vì suy đoán thứ tự in.

## 22. Sao chép sâu một đồ thị tổng hợp nhiều tầng

Khi dữ liệu có dạng:

~~~text
Report
  -> Map<String,List<TaskInput>>
       -> TaskInput
            -> List<String> tags
~~~

việc chỉ gọi `Map.copyOf(source)` **không đủ**. Nếu value của map là list mutable hoặc `TaskInput.tags` là list mutable, snapshot vẫn chứa đường tới state có thể thay đổi.

Ta cần **chuyển từng tầng mutable thành giá trị bất biến**:

~~~java
record TaskInput(String name, List<String> tags) {}

record TaskValue(String name, List<String> tags) {
    TaskValue {
        java.util.Objects.requireNonNull(name, "name");
        tags = List.copyOf(tags);
    }
}

record ReportSnapshot(Map<String, List<TaskValue>> groups) {
    ReportSnapshot {
        Map<String, List<TaskValue>> draft = new java.util.HashMap<>();

        for (Map.Entry<String, List<TaskValue>> e : groups.entrySet()) {
            draft.put(e.getKey(), List.copyOf(e.getValue()));
        }
        groups = Map.copyOf(draft);
    }
}
~~~

Đoạn này giả định `TaskValue` đã được tạo đúng bằng constructor của nó, và `Map`/`List` không chứa null. Để chuyển dữ liệu mutable nguồn:

~~~java
static TaskValue freeze(TaskInput input) {
    return new TaskValue(
        input.name(),
        List.copyOf(input.tags())
    );
}
~~~

Từ `Map<String,List<TaskInput>>` nguồn, phải ánh xạ **từng `TaskInput` sang `TaskValue`**, gom thành `Map<String,List<TaskValue>>`, rồi dựng `ReportSnapshot`.

**Bài học:** không có một câu thần chú `copyOf` tự động đi xuống mọi tầng dữ liệu. Ta cần biết **đường cạnh nào thuộc giá trị** và **kiểu của từng node**.

## 23. Cơ chế đóng băng: mutable builder rồi công bố snapshot

Mutation cục bộ không trái với mục tiêu dữ liệu bất biến nếu nó được **bao kín** trước khi công bố:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeTags(List<String> raw) {
    List<String> builder = new ArrayList<>(raw.size());

    for (String tag : raw) {
        builder.add(tag.trim().toLowerCase(java.util.Locale.ROOT));
    }

    return List.copyOf(builder);
}
~~~

**Điều kiện:**

1. `builder` do đúng lần gọi tạo ra và không bị chia sẻ bên ngoài.
2. Không có code khác mutate `raw` giữa các lượt đọc nếu hàm giả định input ổn định.
3. Sau khi tạo kết quả, không có tham chiếu mutable nào còn sửa được dữ liệu thuộc output.
4. Các phần tử `String` bất biến; không dùng `StringBuilder` làm payload đã đóng băng.

Ở góc nhìn người gọi, `normalizeTags` có thể là một hàm thuần trên miền input hợp lệ. **Mutation cục bộ không quan sát được** khác **side effect lên state chia sẻ**.

## 24. Builder có quyền sở hữu riêng không đồng nghĩa deep immutable

Ví dụ:

~~~java
import java.util.ArrayList;

List<StringBuilder> builder = new ArrayList<>();
StringBuilder item = new StringBuilder("A");
builder.add(item);

List<StringBuilder> result = List.copyOf(builder);
item.append("B");

System.out.println(result.get(0)); // AB
~~~

Mặc dù `builder` là local, **item có alias bên ngoài và mutable**. Kết quả không có ngữ nghĩa deep immutable.

Muốn sửa:

~~~java
List<String> result = builder.stream()
    .map(StringBuilder::toString)
    .toList();
~~~

`StringBuilder.toString` chụp giá trị chuỗi tại thời điểm chuyển; các `String` kết quả không thay đổi khi `item.append(...)` được gọi sau đó. Với Stream đọc nguồn trong khi người khác mutate `StringBuilder` đồng thời, vẫn cần quy tắc ownership/đồng bộ để bảo đảm snapshot nhất quán.

## 25. Persistent data structures: bất biến sâu có thể chia sẻ node

Không nên đồng nhất *bất biến sâu* với *sao chép toàn bộ*.

Một danh sách liên kết bất biến có thể dùng lại phần đuôi:

~~~java
sealed interface PList<T> permits Nil, Cons {}
record Nil<T>() implements PList<T> {}
record Cons<T>(T head, PList<T> tail) implements PList<T> {}

PList<String> original = new Cons<>("B", new Nil<>());
PList<String> newer = new Cons<>("A", original);
~~~

~~~text
newer    -> Cons("A") --+
                        |
original -> Cons("B") <-+
                 |
                 v
                Nil
~~~

`newer` và `original` cùng dùng **các node bất biến**. Việc `newer` xuất hiện không sửa `original`. Với phép prepend trên kiểu danh sách này:

- Tạo một node mới.
- Dùng lại toàn bộ tail cũ.
- Chi phí node mới \(O(1)\).

**Điều kiện quan trọng:** `T` phải là một kiểu giá trị không thể bị mutate qua alias nếu muốn toàn bộ `PList<T>` có **bất biến sâu**. Với `PList<StringBuilder>`, node bất biến nhưng payload không bất biến.

## 26. Shallow sharing là an toàn khi node được chia sẻ bất biến

Với hai snapshot:

~~~text
version v0 -> root0 -> left0 / sharedRight
version v1 -> root1 -> left1 / sharedRight
~~~

Chia sẻ `sharedRight` hoàn toàn ổn nếu:

- Node và mọi giá trị thuộc nhánh ấy không thể mutate.
- Việc cập nhật v1 chỉ dựng các node mới trên đường cần thay đổi.
- Không có đường vòng «lén sửa» child của v0.

Đây là nguyên tắc **structural sharing** của persistent trees, vector và maps. Nó cho phép snapshot bất biến mà không trả chi phí deep copy toàn bộ dữ liệu sau mỗi cập nhật.

Nếu giữ nhiều phiên bản, những node reachable từ bất kỳ root nào vẫn chiếm bộ nhớ. **Chia sẻ cấu trúc tiết kiệm cấp phát phần không đổi, không loại bỏ chi phí quản lý lịch sử, payload hoặc GC**.

## 27. equals/hashCode có thể bị phá bởi phần tử mutable

Xét record dùng list mutable làm một component:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(tags);

Map<BadKey, String> lookup = new HashMap<>();
lookup.put(key, "matched");

tags.add("B"); // Thay giá trị tham gia equals/hashCode.

// Sau mutation, lookup.get(key) có thể không tìm thấy mục.
~~~

Hash-based collection giả định key có **equality/hash ổn định trong thời gian dùng làm key**. Khi các component được dùng bởi `record.hashCode()` thay đổi, hash lookup có thể tìm nhầm bucket.

**Không khẳng định mọi lần đều trả null:** giá trị hash mới có thể tình cờ thuộc bucket cũ; điều đúng là hợp đồng key đã bị phá và hành vi tìm kiếm không còn đáng tin.

Thay bằng:

~~~java
record SafeKey(List<String> tags) {
    SafeKey {
        tags = List.copyOf(tags);
    }
}
~~~

Khi các phần tử là `String`, `SafeKey` có các component ổn định qua API thông thường.

### Record chứa mảng có một bẫy khác

~~~java
record RawHash(byte[] bytes) {}

RawHash a = new RawHash(new byte[] {1, 2});
RawHash b = new RawHash(new byte[] {1, 2});

System.out.println(a.equals(b)); // false (mảng so sánh theo reference).
~~~

Record không tự làm *deep equals* cho mảng. Nếu cần giá trị byte với equality theo nội dung, hãy thiết kế wrapper có copy phòng vệ và dùng `Arrays.equals`/`Arrays.hashCode` phù hợp. **Deep immutable** và **value equality** là hai hợp đồng liên quan nhưng không tự thay thế nhau.

## 28. Nested value object nên bảo vệ invariant ở biên

~~~java
record OrderLine(String sku, long unitCents, int quantity) {
    OrderLine {
        java.util.Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("invalid order line");
        }
    }
}

record OrderSnapshot(String id, List<OrderLine> lines) {
    OrderSnapshot {
        java.util.Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("blank order id");
        }
        lines = List.copyOf(lines);
    }
}
~~~

Ở đây:

- `OrderLine` chỉ chứa `String` và các số nguyên có kiểm invariant.
- `OrderSnapshot` dùng `List.copyOf` cho cấu trúc.
- Người dùng không thể mutate danh sách hoặc các `OrderLine` qua API public.
- Một đơn hàng mới được biểu diễn bằng một **record mới** với danh sách mới, không sửa đối tượng trước.

Chú ý: constructor `OrderLine` đang ném exception khi nhập không hợp lệ. Nếu dữ liệu người dùng thường xuyên sai, bước parse/validate ở biên có thể trả **`Result<OrderLine,ValidationError>`** để mô tả lỗi nghiệp vụ thay vì dựa vào exception chung chung.

## 29. Đưa dependency vào hàm: bất biến sâu hỗ trợ tính thuần

Một hàm nhận value object ổn định:

~~~java
static long totalQuantity(OrderSnapshot order) {
    return order.lines().stream()
        .mapToLong(OrderLine::quantity)
        .sum();
}
~~~

Với `OrderSnapshot` bất biến sâu và miền số học phù hợp, lời gọi dễ suy luận và lặp lại. Nó không đọc global state hoặc mutate input.

Nhưng:

~~~java
static long totalQuantityWithRate(OrderSnapshot order) {
    return totalQuantity(order) * GlobalConfig.currentRate();
}
~~~

`GlobalConfig` ở đây là một dependency bên ngoài **giả định**, có thể thay đổi. Mặc dù `order` bất biến sâu, hàm vẫn **có dependency ẩn** và không nhất thiết thuần.

**Bất biến sâu giúp xây hàm thuần, nhưng không tự bảo đảm purity**. Cần xét toàn bộ việc đọc/ghi, thời gian, RNG, exception và tài nguyên ngoài.

## 30. Chia sẻ snapshot giữa thread: hai điều kiện riêng

Một immutable graph thuận lợi cho việc **nhiều reader đọc mà không khóa node**, nhưng còn phải **công bố reference đúng theo Java Memory Model**.

~~~text
Writer:
  mutable builder
       |
       v
  freeze thành GraphSnapshot
       |
       v
  publish root qua kênh đồng bộ
       |
       +--> Reader A giữ root v1
       +--> Reader B giữ root v1
~~~

Yêu cầu:

1. **Object graph bất biến sau công bố:** không có thread nào mutate node hoặc payload được chia sẻ.
2. **Safe publication/visibility:** reader nhìn thấy object đã được khởi tạo và reference mới theo cơ chế đúng.

Một cách công bố root:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<ImmutableGraphDemo.GraphSnapshot> published =
    new AtomicReference<>(initialSnapshot);

ImmutableGraphDemo.GraphSnapshot oldVersion = published.get();
published.set(newSnapshot);

// Reader cũ vẫn có thể đọc oldVersion.
~~~

`initialSnapshot` và `newSnapshot` là các snapshot được tạo trước theo ví dụ; đoạn trên minh họa cơ chế trao đổi reference.

**Tại sao không chỉ dùng một biến instance thường?** Nếu một thread ghi root mới còn thread khác đọc mà không có đồng bộ thích hợp, chương trình có thể có vấn đề visibility/race về **biến giữ root**. Bất biến của object **không** tự giải quyết việc công bố reference ở những thời điểm khác nhau.

### final field semantics

Java có các quy tắc memory model đặc biệt cho **final fields được khởi tạo đúng**, với điều kiện object không để `this` thoát ra ngoài trong constructor. Chúng hỗ trợ việc quan sát giá trị đã khởi tạo, nhưng không thay thế mọi cơ chế phối hợp khi root phiên bản được cập nhật nhiều lần. `AtomicReference`/`volatile`/khóa vẫn hữu ích cho kênh công bố và thứ tự phiên bản.

## 31. Immutable object không đồng nghĩa thread-safe workflow

Ngay cả khi mỗi snapshot bất biến:

~~~text
Thread A: đọc snapshot v1, quyết định gửi email.
Thread B: công bố snapshot v2.
Thread A: gửi email dựa trên v1.
~~~

Không có mutation trên snapshot nhưng **quyết định nghiệp vụ** vẫn có thể stale so với phiên bản mới nhất.

Muốn bảo đảm quy tắc như «chỉ gửi nếu revision hiện hành vẫn là v1», cần cơ chế **compare-and-set, version check hoặc transaction** tại điểm thực hiện tác dụng phụ. Dữ liệu bất biến giúp ổn định input của phép tính, **không tự giải quyết race giữa quyết định và hiệu ứng ngoài hệ thống**.

## 32. Nguy cơ rò this trong constructor

Không nên công bố một object khi constructor chưa hoàn tất:

~~~java
// Phản mẫu ý tưởng:
// final class BadPublish {
//     private final List<String> values;
//
//     BadPublish(EventBus bus, List<String> source) {
//         bus.register(this); // this thoát ra quá sớm.
//         this.values = List.copyOf(source);
//     }
// }
~~~

Ở đây `EventBus` là dependency minh họa. Reader khác có thể quan sát object **trước khi các field đã được thiết lập đầy đủ**. Hãy tạo và validate snapshot xong rồi mới công bố nó qua cơ chế phù hợp.

Đây là lý do **bất biến theo thiết kế**, **constructor hoàn tất** và **safe publication** phải được xem như những ràng buộc bổ sung cho nhau.

## 33. Bất biến sâu và dữ liệu bên ngoài heap

Ví dụ một value object giữ ID file:

~~~java
record FileReference(java.nio.file.Path path) {}
~~~

Reference này có thể không đổi, nhưng **nội dung file tại path có thể đổi**. Tương tự:

- URL cố định không có nghĩa response HTTP cố định.
- Database row ID cố định không có nghĩa row không bị cập nhật.
- Một handle socket không snapshot các message sẽ nhận.
- `Clock` injected nhưng vẫn đọc giờ hệ thống không làm giá trị thời gian cố định.

**Deep immutable graph trên heap không đồng nghĩa snapshot môi trường ngoài JVM.**

Nếu nghiệp vụ cần giá trị ổn định, đọc dữ liệu ở biên (có chính sách I/O và resource) rồi chuyển thành value objects bất biến. Nếu cần nhất quán giao dịch, phải sử dụng transaction/snapshot isolation hoặc cơ chế tương ứng của nguồn dữ liệu.

## 34. Snapshot của nhiều field cần nhất quán tại thời điểm chụp

Giả sử đối tượng nguồn mutable giữ hai field liên quan:

~~~java
final class EditableBalance {
    long incoming;
    long outgoing;
}

record BalanceSnapshot(long incoming, long outgoing) {}
~~~

Nếu một thread cập nhật cả hai field trong khi thread khác đọc riêng từng field, đoạn:

~~~java
// Phản mẫu nếu source đang bị mutate đồng thời:
// new BalanceSnapshot(source.incoming, source.outgoing);
~~~

có thể lấy **hai giá trị từ hai thời điểm khác nhau**. Kết quả là một record bất biến, nhưng **nội dung snapshot có thể đã không nhất quán từ đầu**.

Một chính sách đúng phải có **ranh giới chụp**:

- Dùng khóa chung giữa writer và snapshot reader.
- Chụp một immutable root đã được công bố nguyên tử.
- Dùng version check và retry theo một giao thức đúng.
- Với database, dùng transaction/snapshot isolation phù hợp.

**Bất biến sau khi tạo** không tự chứng minh snapshot đại diện cho một trạng thái nhất quán **trong khi đang tạo**.

## 35. Vấn đề TOCTOU: kiểm rồi dùng khi dữ liệu đổi

*Time-of-check to time-of-use* (TOCTOU) xuất hiện khi kiểm một điều kiện rồi sau đó dùng một state có thể đã bị sửa:

~~~java
// Phản mẫu nếu mutableOrder bị chia sẻ:
// if (mutableOrder.approved()) {
//     paymentGateway.charge(mutableOrder.amount());
// }
~~~

Nếu một thread khác đổi `approved` hoặc `amount` giữa hai thao tác, chương trình có thể sử dụng trạng thái không còn khớp với điều kiện vừa kiểm.

Đưa dữ liệu ra một immutable snapshot:

~~~java
record PaymentDecision(String orderId, long cents) {}

static java.util.Optional<PaymentDecision> decidePayment(
    OrderSnapshot order,
    boolean approved
) {
    if (!approved) {
        return java.util.Optional.empty();
    }
    long total = order.lines().stream()
        .mapToLong(line ->
            Math.multiplyExact(line.unitCents(), line.quantity())
        )
        .reduce(0L, Math::addExact);
    return java.util.Optional.of(
        new PaymentDecision(order.id(), total)
    );
}
~~~

Hàm này chỉ ra quyết định từ các giá trị được truyền vào, **không tự gọi thanh toán**. Phần shell thực hiện giao dịch và cần kiểm version/idempotency nếu điều kiện nghiệp vụ có thể thay đổi ngoài hệ thống.

### Chú ý kiểu số

`Math.multiplyExact` và `Math.addExact` ném ngoại lệ nếu tràn miền `long`. Điều đó **không làm thay đổi snapshot**; nhưng nếu yêu cầu xử lý mọi input giá trị lớn, hãy chọn kiểu `BigInteger` hoặc trả một `Result` mô tả lỗi số học.

## 36. Lợi ích của bất biến sâu đối với việc suy luận chương trình

Với một `OrderSnapshot` thực sự bất biến:

~~~java
long first = totalQuantity(order);
long second = totalQuantity(order);
~~~

Ta có thể suy luận rằng hai lần tính cho **cùng input** có cùng kết quả khi:

- Không có side effect hoặc dependency ẩn trong `totalQuantity`.
- Không có thay đổi trong đồ thị của `order`.
- Các điều kiện về miền số học giống nhau.

Vì vậy bất biến sâu hỗ trợ:

1. **Referential transparency**: dễ thay lời gọi bằng kết quả tương đương.
2. **Memoization**: khóa cache/value không đổi sau khi tính.
3. **Đọc song song**: không có mutation xung đột trên những node bất biến.
4. **Test tái lập**: input không biến đổi ngoài ý muốn sau khi tạo.
5. **Time travel/undo**: giữ một snapshot cũ có nội dung không bị phiên bản mới sửa.
6. **Chia sẻ cấu trúc**: nhiều root dùng chung những node immutable an toàn.

**Không tự suy kết luận quá mạnh:** hàm có side effect vẫn có thể nhận immutable input, và một chương trình có immutable objects vẫn có thể sai logic.

## 37. Các phép biến đổi nên trả phiên bản mới

Thay vì sửa một `OrderSnapshot`:

~~~java
static OrderSnapshot appendLine(
    OrderSnapshot original,
    OrderLine added
) {
    List<OrderLine> builder =
        new java.util.ArrayList<>(original.lines());
    builder.add(added);
    return new OrderSnapshot(original.id(), builder);
}
~~~

Ví dụ:

~~~java
OrderSnapshot v0 = new OrderSnapshot(
    "O-1",
    List.of(new OrderLine("A", 100L, 2))
);

OrderSnapshot v1 = appendLine(
    v0, new OrderLine("B", 500L, 1)
);

System.out.println(v0.lines().size()); // 1
System.out.println(v1.lines().size()); // 2
~~~

Hàm dựng list mới rồi constructor bảo vệ bằng `List.copyOf`. Đây là **bất biến qua phiên bản**, nhưng vẫn phải copy cấu trúc list, thường \(O(n)\) theo số dòng đơn.

Đối với dữ liệu rất lớn cập nhật điểm liên tục, cân nhắc persistent vector/tree có **structural sharing**. Không cần đưa cấu trúc đó vào mọi dự án khi bản copy nhỏ, ít xảy ra và dễ hiểu.

## 38. Chi phí bộ nhớ và CPU của các chiến lược

Giả sử một collection có \(n\) phần tử và cần giữ \(m\) phiên bản, mỗi phiên bản sửa rất ít dữ liệu:

| Chiến lược | Chi phí điển hình của cập nhật nhỏ | Bộ nhớ khi giữ nhiều version | Đánh đổi |
|---|---|---|---|
| Mutation tại chỗ | Có thể \(O(1)\) | Ít bản sao | Mất snapshot cũ, aliasing và đồng thời khó hơn |
| Copy toàn bộ list/mảng | \(O(n)\) thao tác sao chép cấu trúc | Có thể \(O(mn)\) vị trí/tham chiếu | Dễ hiểu, locality tốt |
| Deep copy cả payload | Phụ thuộc tổng kích thước đồ thị | Có thể lớn hơn nhiều | Tách ownership nhưng đắt |
| Persistent path-copy tree cân bằng | Thường \(O(\log n)\) node mới cho một update điểm | Thường \(O(n+m\log n)\) node trong mô hình đơn giản | Nhiều node/indirection, phải quản lý root |
| Chia sẻ immutable value objects | Không copy lại payload không đổi | Tiết kiệm phần được chia sẻ | Đòi hỏi value objects thực sự ổn định |

Các ước lượng là **mô hình đơn giản**, không phải bảo đảm cho mọi thư viện hoặc mọi phép biến đổi. Cây không cân bằng có thể có chiều cao \(O(n)\); operation bulk có thể thay phần lớn node; object overhead và cache locality cũng ảnh hưởng thời gian thực.

### Chi phí chụp đồ thị

Với một đồ thị gồm \(V\) node và \(E\) cạnh, nếu cần sao chép **mỗi node một lần** và **mỗi cạnh một lần**, việc dựng snapshot typed graph điển hình mất khoảng \(O(V+E)\) thời gian và dữ liệu cấu trúc mới. Điều này giả định các payload nhỏ hoặc chi phí copy payload được cộng riêng.

Ví dụ `ImmutableGraphDemo` tạo `NodeSnapshot` mới và `List<Integer>` mới cho các cạnh, rồi map snapshot. Nó tránh copy đệ quy theo mọi đường đi trong đồ thị: một ID chỉ có một node value trong map.

## 39. GC và vòng đời của snapshot

Snapshot bất biến **không tự được giải phóng** chỉ vì đã có phiên bản mới.

~~~text
history -> [root0, root1, root2]
current --------------------> root2

root0 -> node cũ
root1 -> node cũ + nhánh shared
root2 -> nhánh shared + node mới
~~~

Nếu còn root cũ trong:

- Lịch sử undo.
- Cache.
- Closure.
- Task đang chờ.
- Request dài hạn.

thì các node reachable từ nó có thể còn được giữ. Một root rất nhỏ có thể gián tiếp giữ nhiều object lớn.

**Phân biệt ba phép đo:**

- **Allocated bytes:** tổng dữ liệu đã cấp phát trong quá trình xử lý.
- **Live/retained bytes:** dữ liệu còn reachable.
- **Peak heap:** mức heap cao nhất, gồm cả các object GC chưa thu hồi.

Không nên coi việc có garbage collector là lý do không cần retention policy. Nếu ứng dụng giữ 1 triệu snapshot, **dữ liệu được cố ý giữ** không phải «memory leak» theo nghĩa một object vô tình thất lạc; nhưng nó vẫn có thể là **thiết kế tốn bộ nhớ ngoài ngân sách**.

## 40. Khi nào tránh sao chép sâu?

Sao chép sâu mọi object sau mỗi thao tác thường không cần thiết nếu:

1. Các phần tử đã là **String, Integer, BigInteger, record chứa toàn value objects** hoặc giá trị bất biến phù hợp.
2. Có một **persistent collection** dùng chung các node immutable.
3. Quyền sở hữu mutable được chuyển giao rõ và không còn đường mutate sau khi freeze, theo hợp đồng phù hợp.
4. Dữ liệu nhỏ và chỉ cần snapshot cấu trúc, phần tử được quản lý hoàn toàn bên ngoài như immutable ID.

Ngược lại, cần snapshot sâu hơn nếu:

- Input chứa mảng, `StringBuilder`, `Date` mutable hoặc DTO có setter.
- Các collection lồng nhau có thể bị mutate qua alias.
- Kết quả phải là snapshot ổn định độc lập với nguồn.
- Một phần khác của hệ thống sẽ tiếp tục sửa object nguồn.

**Chọn độ sâu đúng với ranh giới ngữ nghĩa.** Không deep-copy một service object chỉ vì nó được truyền vào một hàm đọc cấu hình; nên chuyển phần dữ liệu cần quyết định thành value snapshot có phạm vi rõ.

## 41. So sánh các kỹ thuật trong một bảng quyết định

| Nhu cầu | Lựa chọn thường phù hợp | Cần kiểm thêm |
|---|---|---|
| Không cho caller thay đổi một list đang được service cập nhật | `Collections.unmodifiableList` nếu thật sự muốn **live view** | Caller thấy thay đổi từ service; thread safety |
| Cần snapshot cấu trúc của `List<String>` | `List.copyOf` | Null và nguồn không bị mutate đồng thời |
| Cần snapshot `List<MutableItem>` | Chuyển mỗi item thành immutable value rồi `List.copyOf` | Không rò reference mutable |
| Cần đóng gói `byte[]` | Copy khi nhận và khi xuất | Chi phí copy, API trích xuất |
| Cần snapshot nested Map/List | Copy/convert từng tầng, `Map.copyOf`/`List.copyOf` | Key/value immutable và invariant |
| Cần đồ thị có chu trình | Node value + ID cạnh, map đã validate | ID tồn tại, uniqueness, cycle-safe traversal |
| Cần giữ nhiều phiên bản tương tự | Persistent tree/vector/map | Retention, node sharing, hiệu năng |
| Cần nhiều reader, ít writer | Root immutable + safe publication | Phiên bản stale, CAS/transaction |
| Cần làm việc với hệ thống ngoài | Functional core xử lý snapshot, imperative shell I/O | Resource, consistency, retry |

## 42. Những ngộ nhận thường gặp

| Ngộ nhận | Giải thích đúng |
|---|---|
| «Field final = object bất biến» | Final khóa reference; target vẫn có thể mutate |
| «Record tự bảo vệ mọi component» | Record không deep-copy arrays/collections |
| «Không có setter = bất biến sâu» | Getter có thể trả mutable alias |
| «UnmodifiableList là snapshot» | Wrapper là view, backing list có thể thay đổi |
| «List.copyOf đóng băng mọi thứ» | Nó chỉ tạo container unmodifiable, không deep-copy item |
| «Collection.of chứa mutable item thì vẫn deep immutable» | Phần tử vẫn có thể mutate |
| «Deep copy luôn tạo immutable object» | Clone có thể vẫn mutable |
| «Deep immutable luôn cần deep copy» | Có thể chia sẻ node/value bất biến |
| «Đồ thị bất biến không thể có chu trình» | Đồ thị miền có thể dùng ID cạnh và cycles |
| «Clone đệ quy dễ dùng trên mọi object graph» | Aliasing/cycles cần identity tracking |
| «Record.hashCode ổn định dù component mutable» | Mutable component có thể đổi hash |
| «Record có array tự so nội dung byte» | Array equality theo reference |
| «Immutable nghĩa là thread-safe workflow» | Vẫn cần publish, version checks, I/O coordination |
| «AtomicReference khiến node mutable an toàn» | Atomic root không khóa mutation trong graph |
| «Dữ liệu snapshot file reference là snapshot file» | File bên ngoài có thể đổi |
| «Nhiều snapshot dùng chung node phải copy mới an toàn» | Shared immutable node là an toàn và tiết kiệm |
| «GC sẽ lập tức thu mọi bản cũ» | Node còn reachable từ root/history không được thu |
| «Mutation cục bộ luôn phá tính thuần» | Mutation bao kín builder có thể không quan sát được |

## 43. Kiểm thử bất biến nông và sâu

Một bài kiểm **không chỉ gọi `list.add` và chờ exception**. Ta cần thử mọi đường mutation có thể xuất hiện qua API.

### Thử sửa nguồn sau khi tạo snapshot

~~~java
static void testConstructionIsolation() {
    List<String> source = new java.util.ArrayList<>(
        List.of("A")
    );

    CatalogSnapshot snapshot = new CatalogSnapshot(source);
    source.add("B");

    if (!snapshot.products().equals(List.of("A"))) {
        throw new AssertionError("source mutation leaked");
    }
}
~~~

### Thử sửa dữ liệu do getter trả

~~~java
static void testGetterIsolation() {
    CatalogSnapshot snapshot = new CatalogSnapshot(
        List.of("A")
    );

    try {
        snapshot.products().add("B");
        throw new AssertionError("getter exposed a mutable list");
    } catch (UnsupportedOperationException expected) {
        // Đúng hợp đồng: list không cho sửa.
    }
}
~~~

Trong bài test thứ hai, `try/catch` chỉ phục vụ kiểm **API không cho sửa cấu trúc**. Nó **chưa chứng minh sâu** nếu phần tử không phải `String` bất biến.

### Thử mutation của phần tử lồng nhau

~~~java
static void testNestedIsolation() {
    EditableLine mutable = new EditableLine("A");
    ImmutableInvoice snapshot = new ImmutableInvoice(
        List.of(new LineSnapshot(mutable.title()))
    );

    mutable.rename("B");

    if (!snapshot.lines().get(0).title().equals("A")) {
        throw new AssertionError("nested mutation leaked");
    }
}
~~~

### Thử đóng gói mảng cả hai chiều

~~~java
static void testByteArrayIsolation() {
    byte[] source = {1, 2, 3};
    PacketSnapshot snapshot = new PacketSnapshot(source);

    source[0] = 9;
    byte[] exported = snapshot.copyPayload();
    exported[1] = 8;

    byte[] actual = snapshot.copyPayload();
    if (actual[0] != 1 || actual[1] != 2) {
        throw new AssertionError("byte array mutation leaked");
    }
}
~~~

Khi dùng các đoạn test độc lập, đặt chúng cùng package/lớp phù hợp với phạm vi truy cập của những kiểu minh họa. Trong dự án, JUnit với các assertions rõ giúp tích hợp tốt vào CI.

## 44. Kiểm thử đồ thị có chu trình và bảo toàn dữ liệu

Với `ImmutableGraphDemo`:

~~~java
static void testFrozenCycle() {
    List<Integer> aEdges = new java.util.ArrayList<>(
        List.of(2)
    );
    List<ImmutableGraphDemo.NodeInput> input = List.of(
        new ImmutableGraphDemo.NodeInput(1, "A", aEdges),
        new ImmutableGraphDemo.NodeInput(2, "B", List.of(1))
    );

    ImmutableGraphDemo.GraphSnapshot graph =
        new ImmutableGraphDemo.GraphSnapshot(input);

    aEdges.add(1); // Source thay đổi sau freeze.

    if (!graph.node(1).orElseThrow().linkIds()
            .equals(List.of(2))) {
        throw new AssertionError("graph captured mutable edge list");
    }
    if (!graph.reachableFrom(1).equals(
            java.util.Set.of(1, 2))) {
        throw new AssertionError("cycle traversal incorrect");
    }
}
~~~

Ở đây, snapshot giữ **hai node và hai cạnh** như lúc dựng, còn nguồn ban đầu được tự do chỉnh sửa sau đó. Phép duyệt dùng `visited` không chạy vô hạn qua chu trình.

### Các trường hợp nên thử thêm

- Đồ thị rỗng.
- Một node tự trỏ tới chính nó.
- Hai node tạo chu trình.
- Một node được nhiều node khác trỏ tới.
- ID trùng: constructor phải từ chối.
- Cạnh tới ID không tồn tại: constructor phải từ chối.
- `null` trong list cạnh: `List.copyOf` phải từ chối.
- Sau freeze, sửa các list nguồn và list đầu vào không làm đổi snapshot.

**Một test thành công không chứng minh mọi đối tượng trong JVM bất biến.** Nó chứng minh các **hợp đồng cụ thể** của API ta đang thiết kế.

## 45. Property-based testing và phát biểu bất biến

Với một hàm `freeze` chụp từ input hợp lệ, ta có thể phát biểu:

\[
\forall input,\quad
snapshot=freeze(input)
\implies
observe(snapshot)=observe(snapshot)\text{ sau mutation nguồn}.
\]

Đây là cách viết ý tưởng. Trong test thực tế:

1. Sinh một đồ thị nguồn có ID hợp lệ và cạnh hợp lệ.
2. Tạo snapshot.
3. Lưu kết quả quan sát của snapshot, như tập ID, nhãn, danh sách cạnh, reachability.
4. Mutate **nguồn mutable** theo các cách được generator sinh.
5. Quan sát snapshot lần nữa và so.

Các property có ích:

- **Construction isolation:** sửa nguồn sau freeze không đổi snapshot.
- **Getter isolation:** không thể mutate state của snapshot qua reference getter.
- **Graph preservation:** node/cạnh đúng theo dữ liệu lúc freeze.
- **Cycle termination:** traversal kết thúc với graph hữu hạn có chu trình.
- **Version preservation:** tạo snapshot mới không sửa snapshot cũ.
- **Determinism:** cùng dữ liệu đầu vào theo một model ổn định tạo các giá trị snapshot tương đương.

**Hạn chế:** Test dựa vào `equals` của record có array chưa chắc kiểm giá trị nội dung. Hãy chọn oracle đúng semantics (ví dụ `Arrays.equals` cho byte arrays) và tránh để test **chia sẻ cùng lỗi** với implementation.

## 46. Cách rà soát một API đang tuyên bố «immutable»

Trước khi đánh dấu một kiểu dữ liệu là immutable, hãy lập **bản đồ đồ thị**:

~~~text
Root:
  field A: String                  -> immutable
  field B: List<String>            -> copy on construction
  field C: List<MutableAddress>    -> CHƯA immutable
  field D: byte[]                  -> defensive copy in/out
  field E: Map<Key,Value>          -> inspect Key and Value
  field F: FileHandle             -> external resource, not a value
~~~

Sau đó đặt câu hỏi:

- Object nào có thể bị sửa thông qua **constructor input aliases**?
- Object nào có thể bị sửa thông qua **getter/output aliases**?
- Node nào được **nhiều parent/phiên bản chia sẻ**?
- Có **chu trình**, field chứa array, mutable key, collection lồng nhau không?
- Có cần giữ **identity** hay chỉ cần giá trị?
- Có cần snapshot nhất quán khi nguồn đang có concurrent writers không?
- Có bao nhiêu version sẽ cùng sống và ai giữ root?

Không có cách đo bằng số setter đơn thuần nào thay được việc hiểu **đồ thị và ownership**.

## 47. Bài tập vận dụng

**Bài 1 — final không có nghĩa immutable.** Với `final List<String> values = new ArrayList<>();`, thao tác nào bị cấm: `values = new ArrayList<>()` hay `values.add("A")`? Vì sao?

**Bài 2 — Record nông.** Cho `record Team(String name, List<String> members) {}`. Người gọi truyền vào một `ArrayList`, sau đó gọi `add` trên list nguồn. Quan sát qua record có thể thay đổi không?

**Bài 3 — Live view.** So sánh `Collections.unmodifiableList(source)` và `List.copyOf(source)` khi `source` bị sửa sau khi hai giá trị đã được tạo. Khi nào dùng live view có thể là chủ đích?

**Bài 4 — Phần tử mutable.** `List.copyOf(List.of(new StringBuilder("A")))` có bất biến sâu không? Dự đoán điều gì xảy ra nếu `StringBuilder.append("B")` được gọi sau đó.

**Bài 5 — Đường tham chiếu.** Hãy vẽ đồ thị `Root -> List -> MutableItem`, trong đó một biến caller cũng trỏ tới `MutableItem`. Chỉ ra đường mutation làm thay đổi giá trị quan sát qua root.

**Bài 6 — Constructor phòng vệ.** Viết một record `TagGroup(List<String> tags)` để mutation lên list nguồn không ảnh hưởng snapshot; định nghĩa hợp đồng xử lý null.

**Bài 7 — Getter rò state.** Vì sao `return internalArray;` trong getter của một lớp có field `private final byte[] internalArray` phá tính bất biến sâu? Sửa getter.

**Bài 8 — Hai chiều sao chép.** Một class copy mảng trong constructor nhưng getter trả chính mảng nội bộ. Nó đã an toàn chưa? Viết hai test kiểm input alias và output alias.

**Bài 9 — Map lồng nhau.** Với `Map<String,List<String>>` mutable, tại sao `Map.copyOf(source)` chưa đủ để tạo snapshot cấu trúc độc lập? Cần sao chép những tầng nào?

**Bài 10 — Mutable map key.** Vì sao dùng record chứa `List<String>` mutable làm key trong `HashMap` có thể dẫn đến tra cứu sai sau khi list thay đổi?

**Bài 11 — Array equality.** Hai record `RawHash(new byte[]{1,2})` có `equals` bằng nhau không nếu mỗi record được tạo với một mảng khác nhau? Vì sao?

**Bài 12 — Deep copy vs deep immutability.** Một thuật toán deep-copy tất cả node của một đồ thị mutable rồi trả những node copy vẫn có setter. Kết quả có bất biến sâu không? Nó đạt lợi ích gì?

**Bài 13 — Chia sẻ object con.** Hai nhánh trỏ cùng một object con. Điều kiện nào cho phép chia sẻ an toàn? Nếu clone tạo hai object con khác nhau, sự khác biệt identity có thể quan trọng không?

**Bài 14 — Chu trình.** Cho `a.next=b` và `b.next=a`. Vì sao clone đệ quy không ghi nhớ node đã thăm có thể không kết thúc?

**Bài 15 — Đồ thị ID.** Biểu diễn quan hệ `1→2`, `2→1` bằng hai value records và `Map<Integer,Node>` bất biến. Làm thế nào duyệt từ 1 mà không lặp vô hạn?

**Bài 16 — Snapshot hợp lệ.** `ImmutableGraphDemo.GraphSnapshot` nên làm gì khi có hai node cùng ID hoặc một cạnh tới ID không tồn tại? Vì sao phải kiểm trước công bố?

**Bài 17 — Mutation cục bộ.** Một hàm dùng `ArrayList` cục bộ để dựng `List<String>` và trả `List.copyOf(builder)`. Có bắt buộc xem mutation của builder là side effect quan sát được không?

**Bài 18 — Persistent sharing.** Giả sử hai phiên bản cùng dùng một subtree bất biến. Vì sao không cần deep-copy subtree đó sau mỗi cập nhật?

**Bài 19 — Chi phí.** Một cây cân bằng có \(n\) node, giữ \(m\) version, mỗi version sửa một leaf bằng path copying. So sánh số node mới với full copy, nêu giả định của mô hình.

**Bài 20 — Deep immutable và purity.** Một hàm nhận `OrderSnapshot` bất biến nhưng đọc `LocalDate.now()` bên trong. Nó có phải hàm thuần chỉ vì input bất biến không?

**Bài 21 — Safe publication.** Vì sao việc công bố `GraphSnapshot` mới giữa các thread cần kênh phối hợp phù hợp, dù mỗi graph đã bất biến?

**Bài 22 — Snapshot nhất quán.** Một thread đang cập nhật hai trường liên quan, thread khác đọc từng trường rồi tạo record immutable. Vì sao record kết quả có thể không đại diện cho trạng thái nào nhất quán?

**Bài 23 — TOCTOU.** Hệ thống kiểm `approved` từ mutable order rồi sau đó đọc `amount` để thanh toán. Đề xuất cách dùng immutable snapshot và version check để hạn chế lỗi.

**Bài 24 — Kiểm thử isolation.** Hãy nêu bốn phép thử độc lập: mutate nguồn, mutate kết quả getter, mutate phần tử lồng và thử graph có chu trình.

**Bài 25 — External reference.** Một record chứa `Path` tới file có bất biến sâu về **nội dung file** không? Nếu cần snapshot nội dung, tầng nào phải thực hiện I/O?

**Bài 26 — Thiết kế tổng hợp.** Xây API cho `OrderSnapshot(id, List<OrderLine>)` với `OrderLine(sku,unitCents,quantity)`. Yêu cầu không sửa được từ nguồn/getter, có invariant hợp lệ và hỗ trợ `appendLine` trả phiên bản mới.

### Gợi ý đáp án

1. `values = ...` bị cấm vì biến `final` không thể gán lại. `values.add("A")` vẫn hợp lệ vì đối tượng `ArrayList` mutable.
2. Có. Record giữ cùng tham chiếu list nguồn; nếu backing list thay đổi, `team.members()` có thể quan sát danh sách mới.
3. Unmodifiable wrapper là **live view**; copyOf tách cấu trúc snapshot của nguồn mutable. Live view hợp lý nếu API muốn người đọc **theo dõi thay đổi** từ chủ sở hữu nhưng không được tự sửa.
4. Không. `StringBuilder` vẫn mutable; nếu giữ reference tới builder và append, phần tử trong list sẽ hiển thị `AB`.
5. `Root -> List -> MutableItem <- caller`; caller gọi setter của `MutableItem`, và người đọc qua `Root` nhìn thấy giá trị mới.
6. `record TagGroup(List<String> tags) { TagGroup { tags = List.copyOf(tags); } }`. Với chính sách này, null list hoặc null phần tử bị từ chối bằng `NullPointerException`; mỗi phần tử `String` bất biến.
7. Getter trả alias tới mảng nội bộ, caller có thể gọi `copy[0]=...` trên chính mảng ấy. Trả `Arrays.copyOf(internalArray, internalArray.length)`.
8. Chưa. Constructor copy chặn source alias nhưng getter vẫn rò mutable state. Test mutate nguồn sau tạo và mutate mảng getter trả, sau mỗi lượt đọc lại snapshot.
9. `Map.copyOf` chỉ tách map, vẫn giữ reference tới các list value mutable. Cần tạo list copy cho **từng value**, rồi dựng map copy; nếu item là mutable object, phải chụp item nữa.
10. `record.equals/hashCode` phụ thuộc component list. Nếu list thay đổi, hash có thể khác lúc `put` và `get` không tìm đúng bucket.
11. Không bằng nhau theo `record.equals` mặc định, vì component mảng dùng `equals` theo reference, không theo nội dung byte.
12. Không. Bản clone vẫn có setter và mutable state. Deep copy có thể tách quyền sở hữu và giảm ảnh hưởng mutation nguồn, nhưng không tự tạo immutable API.
13. Chia sẻ an toàn nếu node và toàn bộ phần giá trị liên quan không có đường mutate hợp lệ. Tách một shared node thành hai instance có thể đổi quan hệ identity nếu miền quan tâm alias/object identity.
14. Clone cứ theo `next` sẽ chạy `a→b→a→...`. Cần bảng node đã gặp theo identity và cơ chế tạo bản sao trước khi đi tiếp.
15. Ví dụ `NodeValue(1,"A",List.of(2))` và `NodeValue(2,"B",List.of(1))`; lưu trong map đã copy; duyệt với `Set<Integer> visited`.
16. Từ chối bằng lỗi validation rõ. Nếu cho phép ID trùng/cạnh treo không có chính sách, snapshot có thể thiếu nhất quán; kiểm trước khi publish giúp giữ invariant.
17. Không bắt buộc. Nếu builder chỉ nằm trong scope, không rò tham chiếu, input ổn định và phần tử output bất biến, mutation cục bộ là chi tiết implementation không quan sát được.
18. Vì subtree bất biến nên mọi phiên bản đọc cùng nội dung; chỉ cần tạo node mới cho đường thay đổi. Deep-copy nhánh không đổi vừa tốn bộ nhớ vừa không tăng độ an toàn.
19. Full copy mỗi update có thể tạo \(O(n)\) node, \(m\) lượt là \(O(mn)\). Path copying trên cây cân bằng tạo \(O(\log n)\) node mỗi update, tổng thêm \(O(m\log n)\) node, cộng cây gốc. Phải giả định cây cân bằng, update nhỏ và nội dung node có thể chia sẻ.
20. Không. Hàm vẫn phụ thuộc đồng hồ môi trường; đưa `LocalDate` vào tham số của lõi thuần, đọc clock tại shell.
21. Immutable node không bảo đảm một biến root thường được nhiều luồng đọc/ghi có visibility và thứ tự đúng. Dùng `AtomicReference`, `volatile`, khóa hoặc cơ chế publication tương đương.
22. Reader có thể lấy một field trước update và field kia sau update, tạo một tổ hợp chưa từng là trạng thái hợp lệ; cần khóa, immutable root được công bố nguyên tử hoặc version protocol.
23. Dựng một snapshot quyết định chứa revision, trạng thái duyệt và số tiền, kiểm invariant cùng một version. Shell khi thanh toán cần kiểm revision/transaction hoặc idempotency phù hợp.
24. Copy hoặc freeze, rồi lần lượt sửa input list, thử sửa getter output, sửa item nguồn qua alias, và kiểm duyệt graph cycle với visited. Snapshot vẫn phải cho dữ liệu ban đầu và phép duyệt kết thúc.
25. Không. Record có thể giữ Path ổn định nhưng nội dung file vẫn thay đổi. Tầng I/O phải đọc/chụp bytes hoặc text, xử lý đóng tài nguyên/lỗi rồi trả value snapshot.
26. Bảo vệ `sku` nonblank, `unitCents>=0`, `quantity>0` trong `OrderLine`; `OrderSnapshot` giữ ID hợp lệ và `List.copyOf(lines)`; dùng value objects immutable. `appendLine` tạo list mới rồi dựng `OrderSnapshot` mới, giữ version cũ.

## 48. Bài tự kiểm tra có thực sự hiểu đồ thị chưa?

Hãy suy nghĩ về một kiểu dữ liệu đang dùng trong dự án:

~~~text
Record/Class Root
   ├─ String ID
   ├─ List<Entity>
   │    ├─ Entity.metadata : Map<String,Object>
   │    └─ Entity.payload  : byte[]
   └─ Cache / Service reference
~~~

Trả lời:

1. Những field nào thuộc **giá trị nghiệp vụ**, những field nào là **dependency runtime**?
2. Ai có thể sửa `Entity`, `metadata`, từng value của map và `payload`?
3. Có API getter nào làm lộ trực tiếp array/collection mutable không?
4. Nếu tạo `List.copyOf(entities)`, những đường mutable nào vẫn tồn tại?
5. Có nên thiết kế `EntitySnapshot` chỉ chứa value objects, còn cache/service nằm ngoài nó?
6. Nếu snapshot dùng giữa nhiều thread, root được công bố thế nào?
7. Nếu giữ 10.000 phiên bản, loại node và payload nào có thể bị giữ lâu?
8. Các test nào chứng minh **giá trị cũ không đổi sau mutation nguồn**?

Không nhất thiết trả lời «deep copy mọi thứ». Câu trả lời tốt là một **ranh giới giá trị rõ**, có ownership, deep immutability đúng những phần cần thiết và chính sách hiệu năng/đồng thời hợp lý.

## 49. Checklist thiết kế dữ liệu bất biến sâu

1. **Ranh giới giá trị:** Những node nào thuộc snapshot, những reference nào chỉ là dependency?
2. **Root:** Có setter, method mutate hoặc lộ mutable field không?
3. **final/record:** Có bị nhầm khóa reference với khóa object con không?
4. **Constructor input:** Caller có giữ mutable alias tới object được lưu không?
5. **Getter output:** Có trả array/list/map nội bộ sửa được không?
6. **Collection:** Đã phân biệt unmodifiable view với snapshot copy chưa?
7. **Nested values:** Phần tử của list, key/value map và các object con đã được kiểm chưa?
8. **Arrays:** Có sao chép khi nhận và khi trả nếu cần bất biến không?
9. **Null:** `List.copyOf`, `Set.copyOf`, `Map.copyOf` có phù hợp chính sách null?
10. **Equality:** Kiểu component mutable có phá `equals/hashCode` không?
11. **Object identity:** Deep copy có làm mất quan hệ alias có ý nghĩa không?
12. **Graph cycles:** Có thuật toán freeze/clone hỗ trợ cycle, hoặc mô hình cạnh bằng ID không?
13. **Graph validity:** ID trùng hoặc cạnh tới node không tồn tại có được xử lý?
14. **Source consistency:** Nguồn có bị sửa đồng thời trong lúc snapshot đang dựng không?
15. **Ownership:** Ai có quyền mutate builder, và thời điểm freeze diễn ra khi nào?
16. **Publication:** Snapshot có được công bố sau constructor và qua kênh đồng bộ phù hợp không?
17. **Versions:** Bản mới có làm thay bản cũ không? Có structural sharing an toàn?
18. **Retention:** Root cũ còn bị giữ trong cache/history/task nào?
19. **External state:** Có nhầm Path, URL, DB ID với snapshot của tài nguyên ngoài?
20. **Pure core:** Các hàm trên immutable value có tránh dependency ẩn và side effect không?
21. **Failure:** Validation, overflow và null có hợp đồng lỗi rõ không?
22. **Tests:** Đã sửa input, getter output, nested payload và so snapshot trước/sau chưa?
23. **Performance:** Cần deep-copy payload hay chỉ copy collection cấu trúc?
24. **Abstraction:** Có thể tạo immutable value objects nhỏ, rõ nghĩa thay vì một deep clone tổng quát không?

## 50. Tổng kết

**Bất biến nông** bảo vệ các trường hoặc cấu trúc ở một tầng, nhưng **không tự bảo vệ những đối tượng có thể đi tới qua tham chiếu**. Trong Java, `final` khóa phép gán lại reference; `record` có các component field final; `Collections.unmodifiableList` chỉ tạo một view không cho sửa qua wrapper; `List.copyOf` tạo snapshot cấu trúc. Không điều nào trong số đó tự động **deep-copy hoặc đóng băng** `StringBuilder`, mảng hay các DTO mutable nằm bên trong.

**Bất biến sâu là hợp đồng về toàn bộ giá trị được biểu diễn bởi đồ thị đối tượng.** Ta xây hợp đồng ấy bằng value objects thật sự bất biến, sao chép phòng vệ ở ranh giới nhận/trả, constructor/factory bảo vệ invariant, ownership rõ ràng và thiết kế không làm lộ mutable alias. Với đồ thị có nhiều parent hoặc chu trình, cần quan tâm identity và reachability; một mô hình **node immutable + ID cạnh** có thể biểu diễn quan hệ vòng tròn mà không đòi các object final trực tiếp tham chiếu vòng tròn.

Trong tư duy lập trình hàm, bất biến sâu giúp các phép biến đổi trở nên **dễ suy luận, kiểm thử, hợp thành và chia sẻ an toàn**. Tuy nhiên, nó không loại bỏ nhu cầu quản lý I/O, safe publication, giao dịch, lỗi hay ngân sách bộ nhớ. **Deep immutable không đồng nghĩa deep copy:** khi node đã bất biến, nhiều phiên bản có thể dùng chung bằng *structural sharing*. Thiết kế tốt là chọn **đúng độ sâu, đúng ranh giới giá trị và đúng quyền sở hữu**, để tính đúng được bảo vệ mà hiệu năng vẫn phù hợp với bài toán.
