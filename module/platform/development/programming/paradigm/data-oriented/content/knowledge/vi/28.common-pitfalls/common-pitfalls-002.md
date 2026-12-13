# Nhầm Java record hoặc trường final với bất biến sâu

## Mục tiêu bài học

Một lập trình viên chuyển `class Order` sang `record Order(...)`, đổi các trường thành `final` rồi kết luận: “Dữ liệu đơn hàng đã bất biến, có thể dùng làm khóa cache, chia sẻ cho nhiều worker và đọc đồng thời mà không cần suy nghĩ thêm”. Kết luận đó **có thể sai** khi một component là `List`, mảng, `Map`, `Date`, `StringBuilder` hoặc một object khác có trạng thái thay đổi được.

Trong Java, **`final` chặn việc gán lại một biến/trường tham chiếu**, còn **`record` cung cấp một kiểu dữ liệu mang giá trị với các component field `private final` và một số phương thức được sinh tự động**. Cả hai **không tự động đóng băng toàn bộ object graph** mà chúng trỏ tới. Tên lỗi trong chương **Lỗi thường gặp** là **“Nhầm Java record hoặc trường final với bất biến sâu”**.

Trong **Data Oriented Programming (DOP)**, ta muốn biểu diễn hợp đồng dữ liệu rõ ràng, giảm trạng thái biến đổi lan truyền không kiểm soát, tách phép biến đổi khỏi cấu trúc lưu trữ và biết chính xác **ai sở hữu dữ liệu được ghi**. Vì vậy, việc lựa chọn `record`, `final` hay bộ sưu tập bất biến phải đi cùng **kiểm soát alias, defensive copy, thiết kế value type, snapshot và kiểm thử**. Khi làm ECS, SoA, batch, SIMD hoặc pipeline đồng thời, tư duy sở hữu này càng quan trọng.

Sau bài học, bạn có thể:

1. Phân biệt **final reference**, **unmodifiable API**, **shallow immutability**, **deep immutability**, **snapshot** và **thread safety**.
2. Giải thích Java `record` tự sinh constructor, accessor, `equals`, `hashCode`, `toString` như thế nào và các giới hạn liên quan.
3. Tự tạo ví dụ cho thấy `final List` và record chứa `byte[]` vẫn đổi nội dung qua alias.
4. So sánh `Collections.unmodifiableList`, `List.copyOf`, `List.of` và một bản sao phần tử lồng nhau.
5. Viết record hợp đồng an toàn bằng **compact canonical constructor**, validate input và defensive copy.
6. Bảo vệ mảng bằng **copy khi nhận vào lẫn copy khi trả ra** và hiểu bẫy equality của record chứa mảng.
7. Nhận diện khóa `HashMap` có `hashCode` thay đổi do trường mutable và hậu quả của nó.
8. Dùng các kiểu value bền vững như `String`, `Instant` và record lồng nhau được thiết kế đúng.
9. Tạo snapshot mới với `with...`/hàm biến đổi thuần, hoặc công bố qua `AtomicReference` theo quyền sở hữu rõ.
10. Cân nhắc chi phí copy, structural sharing, hot/cold data, AoS/SoA và buffer lifecycle.
11. Thiết kế test chứng minh dữ liệu không đổi dù nguồn và giá trị từ accessor bị cố gắng sửa.
12. Biết khi nào **được phép dùng vùng nhớ mutable có kiểm soát** mà không nhầm điều đó với bất biến sâu.

> **Phạm vi:** ví dụ dùng Java 17; các API `record`, `List.copyOf`, `Map.copyOf` và `java.time.Instant` đã có ở phiên bản này. Mọi đoạn mẫu chỉ là minh họa/logic kiến thức, không tuyên bố đã biên dịch hoặc benchmark trong bài. Các đoạn code độc lập có thể cần ghép đúng `import` và tên file khi thực hành.

## 1. Bất biến ở cấp nào?

**Bất biến (*immutability*)** là cam kết rằng một giá trị không bị thay đổi theo cách mà các bên giữ tham chiếu có thể quan sát. Nhưng có nhiều cấp độ:

| Khái niệm | Điều được bảo đảm | Điều **không** tự bảo đảm |
| --- | --- | --- |
| Biến cục bộ `final` | Biến ấy không được gán lại sau khi đã gán | Object được trỏ tới không đổi |
| Trường `final List<T>` | Trường không trỏ sang List khác sau khởi tạo hợp lệ | Các phần tử List không thể bị thêm/xóa/sửa |
| `record` | Component field `private final`; accessor và value-method được tạo theo thành phần | Component object không mutable |
| `Collections.unmodifiableList(list)` | Không sửa thông qua **wrapper** ấy | Không ai sửa được `list` nguồn; phần tử không đổi |
| `List.copyOf(list)` | Có một List **unmodifiable** tách khỏi thay đổi cấu trúc của collection nguồn thông thường | Object phần tử bên trong không mutable |
| Defensive copy mảng | Bản sao byte tách khỏi mảng đầu vào/đầu ra | Semantics equality của record được tự đổi thành so nội dung |
| Bất biến sâu (*deep*) | Toàn bộ trạng thái có thể quan sát được qua object graph đều ổn định | Mọi phép tính trên graph tự nhanh hay không cần đồng bộ khi còn nguồn mutable khác |
| Snapshot bất biến | Reader thấy một phiên bản dữ liệu không đổi trong vòng đời snapshot | Mọi reader đều nhìn thấy phiên bản **mới nhất** hoặc cập nhật nhiều aggregate là nguyên tử |

Một cách hiểu thực dụng về **bất biến sâu**: từ object được công bố, không có đường truy cập hợp lệ nào, kể cả alias đã giữ từ trước, có thể thay đổi **trạng thái mà người đọc quan sát qua object đó**. Các object lồng nhau phải bất biến thực sự hoặc được **sao chép/cô lập và không rò quyền ghi**.

Điều này **khác** với “không có setter trong lớp ngoài”. Một setter trên object **bên trong** cũng có thể thay đổi những gì record ngoài trả ra.

### Sơ đồ alias nguy hiểm

~~~mermaid
flowchart TD
    A["List mutable nguồn"] --> B["record Order: final lines reference"]
    A --> C["Producer giữ alias"]
    B --> D["Reader gọi lines()"]
    C -->|"thêm / sửa phần tử"| A
    D -->|"quan sát thay đổi"| A
~~~

Trường của record không bị gán lại, nhưng **object mà trường trỏ tới đã bị sửa**. Record chưa hề là snapshot độc lập.

## 2. Từ khóa final không đóng băng object được tham chiếu

Ví dụ tối thiểu:

~~~java
import java.util.ArrayList;
import java.util.List;

class FinalReferenceDemo {
    static void run() {
        final List<String> labels = new ArrayList<>();
        labels.add("todo");
        labels.add("urgent");    // Hợp lệ: sửa nội dung object List.

        // labels = new ArrayList<>(); // Lỗi biên dịch: gán lại final.

        final int[] counts = { 1, 2, 3 };
        counts[0] = 99;          // Hợp lệ: sửa phần tử mảng.

        // counts = new int[] { 4 };  // Lỗi biên dịch: gán lại final.
    }
}
~~~

`final` áp dụng lên **biến hoặc field**, không đệ quy vào những gì nó tham chiếu. Với một kiểu nguyên thủy như `final long x = 42L`, giá trị của biến không thể bị gán lại, nên thường trông giống “bất biến”. Với `final MutableBox box`, địa chỉ mà biến trỏ tới cố định nhưng `box.setValue(...)` vẫn có thể được gọi.

Một lớp `final class` cũng chỉ chặn kế thừa lớp ấy. Nó không tự cấm trường mutable, setter, static mutable state hoặc alias tới collection bên ngoài.

## 3. Record thực sự mang lại điều gì?

Xét một record đơn giản:

~~~java
record Measurement(int sensorId, double valueC) { }
~~~

Java cung cấp một representation rõ: hai component, các field tương ứng `private final`, constructor, accessor `sensorId()`/`valueC()` và các phương thức `equals`, `hashCode`, `toString` được suy từ component. Một record là class **ngầm `final`**, không thể kế thừa từ một class bất kỳ; nó có thể implement interface.

Từ Java, ta dùng:

~~~java
Measurement m = new Measurement(101, 20.5);
System.out.println(m.sensorId()); // 101
System.out.println(m.valueC());   // 20.5

// m.sensorId = 102; // Không hợp lệ: component field là private final.
~~~

Với hai component **primitive**, không có object lồng nhau mutable ở các thành phần ấy. Nhưng đổi `double valueC` thành `List<Double> valuesC` sẽ thay đổi câu chuyện ngay lập tức.

### Record là cách mô tả dữ liệu, không phải “deep freeze”

~~~java
import java.util.List;

record Samples(List<Integer> values) { }
~~~

Accessor `values()` mặc định trả về **chính tham chiếu List** được lưu. Constructor mặc định giữ tham chiếu đầu vào; không có phép sao chép sâu tự động. Nếu List đầu vào mutable, cả bên tạo lẫn bên nhận accessor đều có thể sửa.

Record cũng không tự xác minh rằng `values` không null, không rỗng, phần tử hợp lệ hay đơn vị đo thống nhất. **Hợp đồng miền phải được viết tường minh.**

## 4. Hai con đường sửa record chứa List

Trước hết, lỗi:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeBasket(List<String> items) { }

class BasketDemo {
    static void run() {
        List<String> source = new ArrayList<>();
        source.add("P-01");

        UnsafeBasket basket = new UnsafeBasket(source);
        source.add("P-02");

        System.out.println(basket.items()); // [P-01, P-02]

        basket.items().clear();
        System.out.println(source.size());   // 0
    }
}
~~~

Có hai đường mutation:

1. **Bên nguồn** còn giữ `source` và sửa List mà record cũng tham chiếu.
2. **Bên đọc** gọi `basket.items()`, nhận List và sửa nó.

`record` và field `final` không đóng một trong hai đường đó.

### Sai cách 1: chỉ bọc unmodifiable view

~~~java
import java.util.Collections;
import java.util.List;

record ViewBasket(List<String> items) {
    public ViewBasket {
        items = Collections.unmodifiableList(items);
    }
}
~~~

Người dùng accessor không thể gọi `add/remove` qua wrapper. Nhưng `Collections.unmodifiableList(items)` là **view** trên List nguồn. Nếu producer còn giữ một `ArrayList` và sửa nó, nội dung của `basket.items()` vẫn đổi.

### Đúng ở cấp danh sách: List.copyOf

~~~java
import java.util.List;
import java.util.Objects;

record ListBasket(List<String> items) {
    public ListBasket {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
~~~

Trong *compact canonical constructor*:

- Parameter `items` là đầu vào.
- `items = List.copyOf(items)` thay giá trị parameter bằng một List **không sửa được qua API** và **không phản ánh sửa đổi cấu trúc của List nguồn**.
- Sau khi khối constructor kết thúc, Java gán các parameter đã chuẩn hóa vào component field tương ứng.
- Accessor mặc định `items()` trả List đó; vì List không hỗ trợ mutation, **không cần copy thêm ở accessor** nếu các phần tử của nó cũng bất biến.

**Cần lưu ý:** `List.copyOf` là **shallow copy theo phần tử**. Nó có thể tái sử dụng một instance List đã đủ điều kiện không sửa được, nên đừng suy luận về identity của kết quả. Điều quan trọng là hợp đồng unmodifiable và việc thay đổi cấu trúc collection nguồn thông thường không đi vào snapshot.

### Tương tự: Map và Set

`Map.copyOf(map)` tạo map không sửa được, `Set.copyOf(set)` tạo set không sửa được. Tuy nhiên **key/value hoặc phần tử là object mutable thì vẫn có thể đổi trạng thái**. `Map.copyOf` không hứa thứ tự iteration tương ứng với thứ tự map nguồn; nếu thứ tự có nghĩa nghiệp vụ, phải chọn một representation lưu thứ tự rõ ràng và có hợp đồng riêng.

**Null policy:** `List.copyOf` không chấp nhận phần tử `null`, còn `Map.copyOf` không chấp nhận key/value null; cả hai đều từ chối collection nguồn null. Vì vậy, thay code cũ bằng `copyOf` có thể gây lỗi với dữ liệu lịch sử chứa null. Cần **quyết định rõ null/absent policy**, không tự âm thầm lọc bỏ dữ liệu.

## 5. Bảng so sánh các cách tạo danh sách “chỉ đọc”

Giả sử ta có:

~~~java
List<String> source = new ArrayList<>(List.of("A"));
~~~

| Cách làm | Có sửa trực tiếp qua kết quả? | Khi sửa `source` sau đó? | Phần tử mutable được đóng băng? |
| --- | --- | --- | --- |
| `source` | Có | Kết quả đổi theo | Không |
| `Collections.unmodifiableList(source)` | Không | **Kết quả vẫn đổi theo** | Không |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Không | Không phản ánh sửa đổi cấu trúc `source` | Không |
| `List.copyOf(source)` | Không | Không phản ánh sửa đổi cấu trúc `source` | Không |
| `List.of("A","B")` | Không | Không có List nguồn mutable được dùng trong ví dụ này | Không nếu phần tử được cung cấp là object mutable |
| `source.stream().toList()` (Java 16+) | Không | Không phản ánh sửa đổi cấu trúc `source` đối với kết quả được tạo | Không |

Điểm quan trọng: **“unmodifiable” chỉ nói về các thao tác sửa qua reference đó**. Nó không tự chứng minh rằng giá trị bên trong không đổi được qua một alias khác.

### Thí nghiệm phân biệt view với snapshot

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class ListSnapshotDemo {
    public static void main(String[] args) {
        var source = new ArrayList<>(List.of("A"));
        var view = Collections.unmodifiableList(source);
        var snapshot = List.copyOf(source);

        source.add("B");

        System.out.println(view);     // [A, B]
        System.out.println(snapshot); // [A]

        // view.add("X");     // Ném UnsupportedOperationException.
        // snapshot.add("X"); // Ném UnsupportedOperationException.
    }
}
~~~

**Một snapshot danh sách bất biến nông** không nhất thiết là một **snapshot object graph** bất biến sâu. Muốn bất biến sâu, phải xem **từng loại phần tử**.

## 6. Một record đơn hàng có hợp đồng bất biến rõ ràng

Đầu tiên, hãy chọn các **value component** không chứa tham chiếu mutable.

- `String sku` và `String id` là kiểu bất biến.
- `int quantity` và `long unitPriceVnd` là primitive.
- Mỗi `Line` là record có các component bất biến.
- `Order` nắm một List các `Line`, được snapshot bằng `List.copyOf`.
- Công thức tính tiền dùng `Math.multiplyExact` và `Math.addExact` để không lặng lẽ tràn `long`.

### Ví dụ Java 17 đầy đủ có thể đặt trong OrderDemo.java

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Line(String sku, int quantity, long unitPriceVnd) {
    public Line {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku rỗng");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Dòng không hợp lệ");
        }
    }

    public long subtotalVnd() {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

record Order(String id, List<Line> lines) {
    public Order {
        Objects.requireNonNull(id, "id");
        if (id.isBlank()) {
            throw new IllegalArgumentException("id rỗng");
        }

        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Đơn phải có dòng");
        }

        // Các phần tử Line cũng đã là value type bất biến.
        lines = List.copyOf(lines);
    }

    public long totalVnd() {
        long total = 0L;
        for (Line line : lines) {
            total = Math.addExact(total, line.subtotalVnd());
        }
        return total;
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        List<Line> input = new ArrayList<>();
        input.add(new Line("P-01", 2, 120_000L));
        input.add(new Line("P-02", 1, 80_000L));

        Order order = new Order("O-101", input);
        input.clear(); // Sửa List nguồn sau khi Order đã được dựng.

        System.out.println(order.lines().size()); // 2
        System.out.println(order.totalVnd());     // 320000

        Order same = new Order("O-101", List.of(
            new Line("P-01", 2, 120_000L),
            new Line("P-02", 1, 80_000L)
        ));
        System.out.println(order.equals(same));   // true

        try {
            order.lines().clear();
            throw new AssertionError("Lẽ ra không được xóa");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Danh sách đã được bảo vệ");
        }
    }
}
~~~

Kết quả `320.000 VND` là tính theo giá lịch sử của các dòng: `2×120.000 + 1×80.000 = 320.000`. Trường `unitPriceVnd` ở ví dụ là **số nguyên không âm tính theo VND**, không phải `double` với một đơn vị tiền tùy ý.

Với đúng graph `Order → List<Line> → String, primitive` và không tồn tại alias mutable tới các component ấy, ta có thể coi **trạng thái miền của `Order` là bất biến sâu** trong phạm vi hợp đồng này.

### Vì sao List.copyOf ở Order là cần thiết?

Nếu bỏ `lines = List.copyOf(lines)`, bên tạo vẫn giữ `input` và có thể `clear/add` sau khi Order đã được dựng. Nếu giữ `List.copyOf` mà đổi `Line` thành một class có setter, Order vẫn **không bất biến sâu**. Không thể suy trạng thái của graph chỉ từ lớp ngoài cùng.

### Sản phẩm thật còn cần gì?

Bài không xây một hệ thanh toán hoàn chỉnh: có thể cần giới hạn số dòng, quy tắc thuế, chiết khấu, tiền tệ, cấm SKU trùng, trạng thái đơn và phân quyền. Điểm học ở đây là: **kiểm tra invariant trong constructor và lưu bản sao an toàn**, chứ không biến record thành một lớp “bất biến” chỉ bằng từ khóa.

## 7. List.copyOf không làm object lồng nhau bất biến

Xem một phần tử được phép thay đổi:

~~~java
import java.util.List;

record BadAliases(List<StringBuilder> labels) {
    public BadAliases {
        labels = List.copyOf(labels);
    }
}

class NestedAliasDemo {
    static void run() {
        StringBuilder sourceLabel = new StringBuilder("Lan");
        BadAliases x = new BadAliases(List.of(sourceLabel));

        sourceLabel.append(" Anh");
        System.out.println(x.labels().get(0)); // "Lan Anh"

        x.labels().get(0).append("!");
        System.out.println(sourceLabel);        // "Lan Anh!"
    }
}
~~~

List không thể thêm/xóa phần tử qua accessor, nhưng **chính phần tử** là `StringBuilder`, có phương thức thay đổi trạng thái. Hơn nữa, nguồn còn giữ alias tới nó.

### Cách sửa 1: chuyển sang value element bất biến

~~~java
import java.util.List;
import java.util.Objects;

record UserLabels(List<String> values) {
    public UserLabels {
        Objects.requireNonNull(values);
        values = List.copyOf(values);
    }
}

class ValueElementDemo {
    static void run() {
        StringBuilder builder = new StringBuilder("Lan");
        UserLabels result = new UserLabels(List.of(builder.toString()));

        builder.append(" Anh");
        System.out.println(result.values()); // [Lan]
    }
}
~~~

`String` bất biến, còn `builder.toString()` tạo một giá trị chuỗi từ trạng thái tại thời điểm gọi. Bên ngoài không thể dùng setter làm thay đổi chính chuỗi đó.

### Cách sửa 2: phòng vệ ở từng cấp lồng nhau

Giả sử mỗi contact có danh sách email:

~~~java
import java.util.List;
import java.util.Objects;

record Contact(String name, List<String> emails) {
    public Contact {
        Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("Tên rỗng");
        }
        emails = List.copyOf(
            Objects.requireNonNull(emails, "emails")
        );
    }
}

record ContactBook(List<Contact> contacts) {
    public ContactBook {
        contacts = List.copyOf(
            Objects.requireNonNull(contacts, "contacts")
        );
    }
}
~~~

Đường dữ liệu `ContactBook → List<Contact> → Contact → List<String> → String` ổn định vì **mỗi cấp có component bất biến hoặc được copy**. Nếu thay `String email` bằng một object mutable mà không phòng vệ, lại xuất hiện đường mutation.

### Khi nguồn là class mutable có sẵn

Không phải lúc nào cũng sửa được mã thư viện. Khi phải nhận `MutableAddress` có setter, một giải pháp là **trích xuất dữ liệu nguyên thủy và chuỗi** thành value type riêng:

~~~java
class MutableAddress {
    private String city;

    MutableAddress(String city) { this.city = city; }
    String getCity() { return city; }
    void setCity(String city) { this.city = city; }
}

record AddressValue(String city) {
    public AddressValue {
        Objects.requireNonNull(city, "city");
    }

    static AddressValue from(MutableAddress src) {
        Objects.requireNonNull(src, "src");
        return new AddressValue(src.getCity());
    }
}
~~~

Nếu một thread khác **đang sửa MutableAddress trong lúc copy**, chỉ gọi getter không tự bảo đảm snapshot nhất quán của nhiều trường. Cần một **giao thức đồng bộ/ownership khi đọc nguồn**, rồi chuyển sang value representation ổn định. Copy giúp cắt alias **sau khi** đã nhận một đầu vào hợp lệ và nhất quán; nó không thay thế concurrency control.

## 8. Map lồng List: Map.copyOf cũng chỉ bảo vệ lớp ngoài

Ví dụ nguy hiểm:

~~~java
import java.util.List;
import java.util.Map;

record WrongSettings(Map<String, List<String>> groups) {
    public WrongSettings {
        groups = Map.copyOf(groups);
    }
}
~~~

Người dùng không thể `put` thêm key qua `groups()`, nhưng nếu `groups.get("tags")` là `ArrayList` mutable, danh sách bên trong vẫn thay đổi. Một snapshot phải copy tới **cấp có mutable state**.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Settings(Map<String, List<String>> groups) {
    public Settings {
        Objects.requireNonNull(groups, "groups");

        Map<String, List<String>> copy = new HashMap<>();
        for (var entry : groups.entrySet()) {
            String key = Objects.requireNonNull(entry.getKey());
            List<String> values = List.copyOf(
                Objects.requireNonNull(entry.getValue())
            );
            copy.put(key, values);
        }
        groups = Map.copyOf(copy);
    }
}
~~~

Trong graph này, `String` và các List con đã unmodifiable, `Map` ngoài cũng unmodifiable. Vì vậy việc sửa `Map` nguồn hoặc một List bên trong không đi vào `Settings` sau khi constructor hoàn tất — **với điều kiện quá trình sao chép đọc nguồn từ trạng thái nhất quán**.

Nếu nghiệp vụ cần **thứ tự key**, `HashMap`/`Map.copyOf` không phải lựa chọn phù hợp để bảo toàn thứ tự. Phải đưa thứ tự vào một kiểu có hợp đồng (ví dụ một List các entry value đã được sắp hoặc một collection có thứ tự được bảo vệ bằng bản sao).

## 9. Mảng: phải copy ở cả đầu vào và accessor

Mảng Java luôn có thể thay đổi phần tử, bất kể mảng được giữ bởi trường `final` hay record component.

~~~java
record UnsafePacket(byte[] payload) { }

class UnsafePacketDemo {
    static void run() {
        byte[] input = { 1, 2, 3 };
        UnsafePacket p = new UnsafePacket(input);

        input[0] = 9;         // Sửa qua alias nguồn.
        p.payload()[1] = 8;   // Sửa qua accessor.
        System.out.println(p.payload()[0]); // 9
        System.out.println(p.payload()[1]); // 8
    }
}
~~~

### Record mảng có defensive copy hai chiều

~~~java
import java.util.Objects;

record Packet(byte[] payload) {
    public Packet {
        Objects.requireNonNull(payload, "payload");
        payload = payload.clone(); // Cắt alias đầu vào.
    }

    public byte[] payload() {
        return payload.clone();    // Không rò alias đầu ra.
    }
}

class PacketDemo {
    static void run() {
        byte[] source = { 1, 2, 3 };
        Packet p = new Packet(source);

        source[0] = 9;
        byte[] returned = p.payload();
        returned[1] = 8;

        System.out.println(p.payload()[0]); // 1
        System.out.println(p.payload()[1]); // 2
    }
}
~~~

**Vì sao cần cả hai?** Chỉ copy lúc dựng vẫn cho accessor rò mảng nội bộ; chỉ copy khi đọc vẫn để nguồn sửa mảng nội bộ sau khi record được dựng.

`byte[].clone()` sao chép **phần tử primitive** nên đủ bảo vệ payload byte. Nhưng `MutableCell[].clone()` chỉ sao chép **mảng các tham chiếu**, các `MutableCell` vẫn được chia sẻ. Với mảng object mutable, phải tạo bản sao từng phần tử hoặc chuyển sang value type phù hợp.

### Cẩn thận với ByteBuffer và read-only view

`ByteBuffer.asReadOnlyBuffer()` trả một view không thể ghi **qua view đó**, nhưng có thể **chia sẻ backing bytes** với buffer gốc. Nếu owner cũ còn ghi vào buffer, reader có thể thấy thay đổi. Đây là unmodifiable view, **không phải defensive copy**. Khi cần snapshot, phải bảo đảm quyền sở hữu hoặc copy byte sang vùng riêng.

### Chi phí của accessor trả mảng mới

Mỗi lần gọi `p.payload()` cấp phát một mảng mới độ dài payload. Điều đó có thể đúng ở **ranh giới công khai API**, nhưng rất đắt trong vòng lặp nóng. Một API tốt có thể cung cấp thao tác đọc đã kiểm soát, byte buffer chỉ đọc với ownership chắc chắn, hoặc copy một lần thành snapshot; không được đổi sang trả alias mutable chỉ vì benchmark nhanh hơn nếu hợp đồng đòi bất biến.

## 10. Record equals/hashCode với mảng và dữ liệu mutable

Java record được sinh `equals`/`hashCode` theo các component. Với **array component**, Java array không định nghĩa content equality; hai mảng có byte giống nhau nhưng là hai object riêng **không được so bằng nội dung** trong generated record equality.

~~~java
byte[] a = { 1, 2, 3 };
byte[] b = { 1, 2, 3 };

UnsafePacket x = new UnsafePacket(a);
UnsafePacket y = new UnsafePacket(b);

System.out.println(java.util.Arrays.equals(a, b)); // true
System.out.println(x.equals(y));                    // false
~~~

Ngay cả `Packet` đã **defensive copy hai chiều**, generated `equals` vẫn so array theo identity. Copy bảo vệ **trạng thái**, không tự sửa **ngữ nghĩa so sánh**. Generated `toString` cũng không tự in đẹp nội dung byte như một chuỗi hex.

Nếu thật sự cần value equality cho mảng, có thể **override `equals` và `hashCode` bằng `Arrays.equals`/`Arrays.hashCode`**, trên trạng thái mảng nội bộ đã được bảo vệ khỏi mutation:

~~~java
import java.util.Arrays;
import java.util.Objects;

record BytesValue(byte[] data) {
    public BytesValue {
        Objects.requireNonNull(data, "data");
        data = data.clone();
    }

    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other ||
            other instanceof BytesValue b &&
            Arrays.equals(data, b.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
~~~

Trong thân record `BytesValue`, trường `b.data` có thể được đọc bởi một instance cùng class; không cần đi qua accessor trả clone cho mỗi lần so. **Nếu cho lộ mảng nội bộ qua con đường khác**, hash của object có thể thay đổi sau khi dùng làm khóa, phá hợp đồng `Map`. Cách override chỉ đúng khi invariant “mảng nội bộ không bị sửa sau construction” thật sự được giữ.

### Bẫy còn lớn hơn: component là List mutable

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record MutableKey(List<String> parts) { }

class MutableKeyDemo {
    static void run() {
        List<String> parts = new ArrayList<>(List.of("tenant", "101"));
        MutableKey key = new MutableKey(parts);

        Map<MutableKey, String> cache = new HashMap<>();
        cache.put(key, "value");

        parts.add("v2"); // Đổi nội dung List mà key đang trỏ tới.

        // hashCode và equals có thể khác so với lúc put.
        // Lookup có thể thất bại hoặc hành vi trở nên khó dự đoán.
        System.out.println(cache.get(key));
    }
}
~~~

`List.equals`/`hashCode` phụ thuộc nội dung phần tử. Khi List đổi, record `MutableKey` có thể đổi hash theo và **không còn ở bucket tra cứu phù hợp**. Không nên lấy một record có component mutable làm `HashMap` key rồi trông chờ từ khóa `record` đảm bảo ổn định.

Cách sửa:

~~~java
record StableKey(List<String> parts) {
    public StableKey {
        parts = List.copyOf(parts);
    }
}
~~~

Điều kiện: ở đây phần tử là `String` bất biến. Với một List chứa custom mutable object, vẫn phải phòng vệ sâu hơn.

## 11. Bất biến sâu không đồng nghĩa “không có thay đổi trong hệ thống”

Một record bất biến **không phải** một entity không bao giờ có phiên bản mới. Ví dụ đơn hàng có revision `7` được cập nhật thành revision `8`. Thiết kế DOP có thể tạo **một giá trị mới** thay vì sửa record cũ:

~~~mermaid
flowchart LR
    A["Order snapshot v7"] --> B["Hàm transform thuần"]
    C["Command: addLine"] --> B
    B --> D["Order snapshot v8"]
    A --> E["Reader v7 vẫn thấy dữ liệu cũ"]
    D --> F["Reader mới thấy v8 khi công bố"]
~~~

Nếu mỗi snapshot chỉ trỏ tới những value object thực sự bất biến, việc dùng lại một `Line` cũ trong cả v7 và v8 là **structural sharing an toàn**. Nếu `Line` có List mutable chưa copy, dùng lại reference đó khiến snapshot cũ có thể thay đổi theo.

Bất biến sâu là tính chất **của một snapshot đã công bố**, không có nghĩa toàn hệ không nhận command, không ghi DB hoặc không thay đổi `AtomicReference` trỏ tới snapshot hiện hành. Phân biệt **state thay đổi giữa các phiên bản** với **state bị sửa sau lưng các reader đã giữ một phiên bản**.

## 12. Cập nhật bằng một record mới, không sửa snapshot cũ

Nếu `Order` và `Line` ở mục 6 đã bất biến thực sự, một command có thể được xử lý như **phép biến đổi thuần**: nhận snapshot hiện tại, xác minh yêu cầu và trả snapshot mới. Không có setter trên `Order` cũ và không sửa List đã được công bố.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record VersionedOrder(long revision, Order order) {
    public VersionedOrder {
        if (revision <= 0) {
            throw new IllegalArgumentException("revision");
        }
        Objects.requireNonNull(order, "order");
    }
}

class OrderOperations {
    static VersionedOrder addLine(
        VersionedOrder current,
        Line added
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(added, "added");

        // Vùng mutable chỉ tồn tại cục bộ trong phép biến đổi.
        List<Line> nextLines =
            new ArrayList<>(current.order().lines());
        nextLines.add(added);

        // Order constructor lại tạo unmodifiable snapshot.
        Order nextOrder = new Order(
            current.order().id(),
            nextLines
        );
        return new VersionedOrder(
            Math.addExact(current.revision(), 1L),
            nextOrder
        );
    }
}
~~~

Một bản v7 có hai dòng và tổng **320.000 VND**. Thêm dòng `("P-03", 1, 50.000)` tạo v8 tổng **370.000 VND**; v7 vẫn có tổng 320.000 VND.

~~~java
VersionedOrder v7 = new VersionedOrder(7L,
    new Order("O-101", List.of(
        new Line("P-01", 2, 120_000L),
        new Line("P-02", 1, 80_000L)
    ))
);
VersionedOrder v8 = OrderOperations.addLine(
    v7, new Line("P-03", 1, 50_000L)
);

System.out.println(v7.order().totalVnd()); // 320000
System.out.println(v8.order().totalVnd()); // 370000
System.out.println(v7.revision());          // 7
System.out.println(v8.revision());          // 8
~~~

`new ArrayList<>(old.lines())` copy **tham chiếu** tới các `Line` cũ, không deep copy mọi Line. Đây là **structural sharing an toàn** vì mỗi Line chứa `String` và primitive bất biến. Nếu `Line` là một mutable class thì cùng một cách làm **không bảo vệ** hai snapshot.

**Chi phí:** với List có M dòng, tạo `ArrayList` mới rồi `List.copyOf` có công việc và bộ nhớ tham chiếu bậc O(M), dù các Line được chia sẻ. Nếu M cực lớn và cập nhật thường xuyên, có thể dùng cấu trúc persistent chuyên dụng hoặc biểu diễn khác. **Record không tự cung cấp persistent collection.**

## 13. Đa luồng: final field không thay thế ownership và publication

Hai trường hợp cần phân biệt:

**A. Snapshot đã bất biến sâu.** Nhiều thread có thể đọc cùng một snapshot mà không cần khóa để bảo vệ snapshot khỏi mutation, miễn là snapshot được **công bố đúng cách** và không có alias ghi vào graph.

**B. Record chứa `final List<MutableThing>` hoặc `final int[]` còn alias ghi.** Java Memory Model có những bảo đảm đặc biệt về khởi tạo field `final` nếu constructor tuân thủ quy tắc, nhưng điều đó **không đóng băng nội dung object được tham chiếu và không bảo vệ mutation về sau**. Race, đọc dữ liệu trộn phiên bản hoặc lỗi đọc vẫn có thể xảy ra.

### Công bố một aggregate bằng AtomicReference

~~~java
import java.util.concurrent.atomic.AtomicReference;

class CurrentOrder {
    private final AtomicReference<VersionedOrder> current;

    CurrentOrder(VersionedOrder initial) {
        this.current = new AtomicReference<>(initial);
    }

    VersionedOrder read() {
        return current.get();
    }

    VersionedOrder append(Line line) {
        return current.updateAndGet(
            old -> OrderOperations.addLine(old, line)
        );
    }
}
~~~

`updateAndGet` dùng compare-and-set và có thể **gọi lại hàm biến đổi nhiều lần** khi có writer cạnh tranh. Vì vậy, hàm được truyền vào phải **không tạo side effects bên ngoài**: không gửi email, ghi DB, cập nhật counter toàn cục hoặc publish event bên trong lambda. `OrderOperations.addLine` chỉ tạo object mới dựa trên tham số đầu vào nên phù hợp với tình huống thử lại.

Một reader giữ v7 vẫn thấy v7 ổn định khi một reader khác thấy v8. Đây là **snapshot consistency trong phạm vi một aggregate reference**, không tự bảo đảm tính nguyên tử xuyên nhiều order, inventory, database và message broker.

### AtomicReference không sửa những lỗ hổng nào?

- Nếu `VersionedOrder` chứa object mutable, AtomicReference chỉ bảo vệ **reference swap**, không bảo vệ mọi component lồng nhau.
- Nếu dữ liệu được copy từ nguồn đang bị sửa đồng thời mà không có synchronization, bản copy có thể thiếu tính nhất quán.
- Nếu request cần đọc phiên bản mới nhất, phải có hợp đồng **read-your-writes**, token/version hoặc transaction phù hợp.
- Revision phải thực sự được tăng và kiểm tra nguyên tử khi ghi storage; chỉ có trường `revision` trong một record là chưa đủ.
- Việc gọi một hàm thuần nhiều lần an toàn về side effects, nhưng việc tăng revision phải gắn với đúng snapshot mà CAS chấp nhận.

## 14. Java Date, Instant, ByteBuffer và các kiểu “trông bất biến”

Không chỉ List/array, các kiểu Java khác cũng có mức bảo vệ khác nhau.

| Kiểu | Có mutable state quan sát được? | Cách dùng phù hợp |
| --- | --- | --- |
| `String` | Không | Value component ổn định |
| `java.time.Instant` | Không | Mốc thời gian bất biến |
| `java.time.LocalDate` | Không | Ngày không có múi giờ |
| `java.util.Date` | Có `setTime` | Chuyển sang Instant hoặc copy hai chiều |
| `StringBuilder` | Có `append` | Chuyển sang String khi publish |
| `List.copyOf(...)` | Structure không sửa qua List trả ra | Phải xem kiểu phần tử |
| `Map.copyOf(...)` | Key/value có thể còn mutable | Copy hoặc chuyển kiểu các value |
| `Optional<MutableThing>` | Wrapper không deep freeze thing | Value type hoặc copy |
| `byte[]` / `float[]` | Ghi được từng phần tử | Copy hoặc owner/lease |
| `ByteBuffer.asReadOnlyBuffer()` | Không ghi qua view, có thể thấy backing đổi | Copy hoặc bảo vệ backing bytes |
| Record chứa record khác | Phụ thuộc graph lồng nhau | Rà soát từng component |

### Mutable Date bên trong record

~~~java
import java.time.Instant;
import java.util.Date;

record UnsafeEvent(Date happenedAt) { }
record Event(Instant happenedAt) { }

class EventDemo {
    static void run() {
        Date source = new Date(1_700_000_000_000L);
        UnsafeEvent old = new UnsafeEvent(source);
        source.setTime(0L);
        System.out.println(old.happenedAt().getTime()); // 0

        Instant timestamp =
            Instant.ofEpochMilli(1_700_000_000_000L);
        Event safe = new Event(timestamp);
        // timestamp.plusSeconds(5) trả Instant mới;
        // nó không sửa giá trị mà safe đang giữ.
    }
}
~~~

Nếu phải dùng `Date` do thư viện cũ, cần copy lúc nhận lẫn lúc trả:

~~~java
import java.util.Date;
import java.util.Objects;

record LegacyDateSnapshot(Date happenedAt) {
    public LegacyDateSnapshot {
        happenedAt = new Date(
            Objects.requireNonNull(happenedAt).getTime()
        );
    }

    public Date happenedAt() {
        return new Date(happenedAt.getTime());
    }
}
~~~

Điểm cần nhớ: một constructor không tự bảo đảm **snapshot nhất quán giữa nhiều field** của source mutable nếu source đang bị thread khác sửa đồng thời. Phải có giao thức đồng bộ/ownership khi lấy dữ liệu. `Instant` cũng không làm record tự từ chối null; cần validation miền khi cần.

## 15. Serialization và DTO: record type không thay thế validation

Khi Java nhận JSON, Avro, protobuf hay dữ liệu từ ORM, các tầng decode có thể tạo List/mảng/object mutable hoặc đối tượng có thể thiếu field. Bất biến sâu ở runtime cần được chứng minh **sau khi dữ liệu được giải mã**.

~~~mermaid
flowchart TD
    A["Untrusted bytes / DB rows"] --> B["Decode theo schema version"]
    B --> C["Validate null, range, invariant"]
    C --> D["Defensive copy / value normalization"]
    D --> E["Immutable domain Order"]
    E --> F["Pure transformation"]
    F --> G["Versioned snapshot mới"]
    G --> H["Encode / commit / publish"]
~~~

Các câu hỏi cần kiểm tra trong code review:

1. Library deserializer đang dùng có đi qua canonical constructor/factory với validation và copy không? Phải kiểm chứng theo **version và cấu hình thực tế**.
2. Nếu wire có `null`, trường thiếu, mảng rỗng, mảng chứa null hoặc field không biết, **hợp đồng từng version** xử lý ra sao?
3. Caller hoặc tầng decode có giữ alias tới List/array được truyền vào record không?
4. Accessor có lộ handle mutable hay clone lớn nhiều lần khi serializer gọi getter không?
5. Record có component array cần so **nội dung** hay identity? Generated `equals` có đáp ứng nghĩa miền không?
6. Command/record có `revision`, `schemaVersion` và quy tắc migration cho dữ liệu cũ không?

**Một dữ liệu v1 có `null` mang nghĩa “chưa biết” không thể âm thầm bị xóa khi `List.copyOf` từ chối phần tử null.** Trước khi đổi model, hãy chọn chính sách migration, tagged union hoặc từ chối có mã lỗi; test các trường hợp absent/null một cách tường minh.

## 16. DOP và hiệu năng: mutable nội bộ không đồng nghĩa thiết kế sai

Data Oriented Programming **không yêu cầu** deep copy mọi array ở mỗi bước xử lý. Điều cần thiết là **phạm vi sở hữu của dữ liệu có thể thay đổi** và ranh giới công bố snapshot được xác định rõ.

Một worker tính chuyển động có thể nắm độc quyền `float[] x, y, vx, vy`, cập nhật hàng triệu phần tử theo lô và chỉ công bố kết quả sau khi validate toàn frame. Khi đang tính, các mảng ấy **mutable theo chủ ý**. Nhưng biến chúng thành `record Frame(float[] x, float[] y)` rồi gửi cho renderer **không biến chúng thành snapshot bất biến**.

~~~java
record Frame(long revision, float[] x, float[] y) { }
~~~

Những rủi ro:

- Producer còn giữ `x/y` và tiếp tục ghi sau khi publish.
- Reader gọi `frame.x()[0] = ...` làm đổi buffer đang đọc.
- `x.length` khác `y.length`, hoặc hai cột có slot khác nhau.
- Revision không đổi trong khi phần tử của array đã bị ghi.
- Reader nhìn thấy x mới/y cũ do write bị chia tách.
- Generated `equals` dùng array identity, không so nội dung vị trí.

### Chiến lược để quản lý lifecycle

| Phương án | Hợp đồng chính | Chi phí/đánh đổi |
| --- | --- | --- |
| **Defensive copy khi publish** | Reader nhận buffer riêng không bị producer sửa | O(N) copy, RAM/băng thông/GC |
| **Double buffering + ownership** | Writer chỉ ghi buffer chưa publish; reader có lease đến khi xong | Nhiều buffer sống, cần lease/generation |
| **Immutable/persistent collection** | Node bất biến cho phép structural sharing an toàn | Node overhead, indirection và chi phí update tùy cấu trúc |
| **Batched mutable nội bộ** | Một owner ghi vào hot buffers, không lộ alias writable | Không được gọi đó là immutable snapshot trước khi publish |

**SoA** có thể giúp locality khi system chỉ chạm vài cột; **ECS** có thể nhóm entity theo component; **SIMD** có thể hỗ trợ phép tính số đều nhau khi runtime/thuật toán phù hợp. Không kỹ thuật nào tự sửa lỗ hổng ownership. Một phép đo chỉ ra xử lý mảng nhanh hơn phải đi cùng kiểm tra **ID/slot, revision, quyền ghi và output**.

### Tránh copy quá thường xuyên

Sao chép một `float[]` 100 MiB ở **mỗi accessor trong hot loop** có thể tốn lớn và làm tăng GC. Trái lại, một copy ở ranh giới API có thể rẻ hơn nguy cơ race hoặc data corruption. Chọn **thời điểm chuyển quyền sở hữu**, đừng lấy mục tiêu “ít copy nhất” làm tiêu chí duy nhất.

Chi phí toàn pipeline cần đo cả `T_copy`, `T_transform`, `T_publish`, allocation, GC, sync và tốc độ đọc; một microbenchmark chỉ đo vòng lặp số không đủ.

## 17. Deep copy không phải phép màu chung cho mọi đồ thị

“Cứ deep copy toàn bộ object graph” nghe có vẻ là giải pháp tổng quát, nhưng nó gặp những trường hợp khó:

- **Chi phí thời gian và RAM:** duyệt/cấp phát mọi node và dữ liệu con có thể tốn O(số node + byte payload).
- **Graph có chu trình:** `A → B → A` làm một thuật toán đệ quy không lưu những node đã thấy lặp vô hạn.
- **Chia sẻ identity:** hai component cùng trỏ tới một object; deep copy sai có thể tạo hai object khác nhau và làm mất quan hệ chia sẻ có ý nghĩa.
- **External resources:** socket, connection, lock, native handle hoặc file descriptor không có “value copy” đơn giản.
- **Bảo mật/phân quyền:** một reference tới entity khác có thể là khóa truy cập được kiểm soát, không phải object tùy ý để clone.
- **Concurrent mutation:** copy từ một nguồn đang đổi có thể tạo snapshot chứa những field chưa từng cùng tồn tại trong một phiên bản.
- **Kiểu số và chuẩn hóa:** clone không tự kiểm tra tiền âm, quá giới hạn, version xung đột hay dữ liệu không hợp lệ.
- **Collection lồng nhau:** `Map.copyOf` và `List.copyOf` giải quyết từng cấp, không tự đi hết graph.

Vì vậy, DOP thường chọn **value types theo miền** và copy **tới đúng cấp cần bảo vệ** thay vì một hàm `deepCopy(Object)` không biết hợp đồng. Với một `Order → List<Line>` gồm Line bất biến, copy List là đủ. Với `Order → List<MutableLine>`, phải đổi mỗi MutableLine sang value representation hoặc dùng cơ chế snapshot/owner khác.

Đối với graph rất lớn cần update từng phần, có thể thử **persistent collections/structural sharing**. Nhưng graph node dùng chung chỉ an toàn khi bản thân các node ấy không thay đổi sau khi đã được công bố.

## 18. Test phá alias: kiểm tra thứ gì có thể bị sửa

Một bài test chỉ kiểm tra `new Order(...).totalVnd()` là chưa đủ. Phải chủ động thử những đường mutation có thể phá bất biến:

1. **Sau constructor:** sửa List nguồn, sửa mảng nguồn, sửa object phần tử nguồn.
2. **Sau accessor:** gọi `add/remove` trên List, thay byte trong mảng lấy ra, sửa object lồng nhau.
3. **Value semantics:** hai instance khác nhau chứa cùng dữ liệu miền có so bằng nhau không? Hash có tương thích không?
4. **Hash stability:** sau khi record đã là khóa `HashMap`, có alias nào làm đổi hash không?
5. **Snapshot stability:** giữ v7, tạo v8 và xác minh mọi trường v7 vẫn ổn định.
6. **Validation:** thử `null`, phần tử null, chuỗi rỗng, overflow/giá âm, ID không hợp lệ.
7. **Concurrency:** producer/consumer có trộn frame hoặc record version không? Copy từ nguồn mutable có được đồng bộ?
8. **Data layout:** khi chuyển object graph thành SoA/ECS, thứ tự, ID/slot và giá trị có giữ nguyên không?

### Một test Java không phụ thuộc vào cờ -ea

Đoạn sau giả định các record `Line`, `Order`, `Packet`, `BytesValue` và `VersionedOrder` ở trên được đặt trong cùng package khi biên dịch; đây là mã kiểm tra riêng `ImmutableOrderChecks.java`.

~~~java
import java.util.ArrayList;
import java.util.List;

public class ImmutableOrderChecks {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void mustReject(Runnable action, String message) {
        try {
            action.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Line> source = new ArrayList<>();
        source.add(new Line("P-01", 2, 120_000L));
        source.add(new Line("P-02", 1, 80_000L));

        Order first = new Order("O-101", source);
        source.clear();

        check(first.lines().size() == 2, "Nguồn làm đổi List");
        check(first.totalVnd() == 320_000L, "Sai tổng");
        mustReject(
            () -> first.lines().add(new Line("X", 1, 1L)),
            "List accessor có thể sửa"
        );

        Order same = new Order("O-101", List.of(
            new Line("P-01", 2, 120_000L),
            new Line("P-02", 1, 80_000L)
        ));

        check(first.equals(same), "Value equality");
        check(first.hashCode() == same.hashCode(), "Hash contract");

        byte[] raw = { 1, 2, 3 };
        Packet packet = new Packet(raw);
        raw[0] = 99;
        byte[] copied = packet.payload();
        copied[1] = 88;

        check(packet.payload()[0] == 1, "Lộ alias đầu vào");
        check(packet.payload()[1] == 2, "Lộ alias accessor");

        BytesValue a = new BytesValue(new byte[] { 1, 2, 3 });
        BytesValue b = new BytesValue(new byte[] { 1, 2, 3 });
        check(a.equals(b), "Byte content equality");
        check(a.hashCode() == b.hashCode(), "Byte content hash");

        VersionedOrder v7 = new VersionedOrder(7L, first);
        VersionedOrder v8 = OrderOperations.addLine(
            v7, new Line("P-03", 1, 50_000L)
        );
        check(v7.order().totalVnd() == 320_000L, "v7 bị sửa");
        check(v8.order().totalVnd() == 370_000L, "v8 sai");
        check(v8.revision() == 8L, "revision sai");

        System.out.println("PASS: immutable snapshots");
    }
}
~~~

Java `assert` chỉ chạy khi JVM bật assertions bằng `-ea`. Để test chống alias không bị bỏ qua do thiếu tùy chọn runtime, mã trên dùng `check` luôn ném `AssertionError` khi kết quả sai.

### Property-based và mutation testing

- Tạo nhiều List<Line> hợp lệ, tạo Order rồi `clear/add` List nguồn; số dòng và tổng phải giữ nguyên.
- Tạo nhiều mảng byte, copy vào `BytesValue` rồi sửa cả nguồn và mảng trả ra; giá trị và hash phải ổn định.
- Với Map/List lồng nhau, thử sửa ở mỗi cấp của object graph.
- Giữ snapshot v7 và tạo v8 nhiều lần, kể cả command bị retry; v7 không bị sửa.
- So AoS và SoA trên cùng snapshot, kiểm tra từng giá trị, ID và revision chứ không chỉ checksum tổng.
- Test concurrency riêng với writer và reader theo ownership protocol. Unit test một thread **không chứng minh** absence of data races.

Không một test đơn lẻ nào chứng minh bất biến sâu của mọi đối tượng trong JVM; hãy kiểm thử **những đường alias khả dĩ của mô hình cụ thể**.

## 19. Bảng kiểm trước khi công bố record “immutable”

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Mỗi component là primitive hay reference? | Liệt kê loại và phạm vi mutable thực |
| List/Map được copy hay chỉ bọc view? | Constructor/fixture cho source mutation |
| Tất cả phần tử lồng nhau có bất biến không? | Rà soát type ở từng cấp |
| Mảng có copy ở cả vào và ra không? | Test sửa byte từ hai phía |
| Có shared alias tới object mutable ngoài graph không? | Ownership audit, test mutation |
| Constructor validate invariant và null? | Test valid/invalid input |
| `equals`/`hashCode` đúng ngữ nghĩa không? | Test hai instance độc lập; array value case |
| Record có dùng làm khóa Map/cache không? | Hash ổn định suốt vòng đời khóa |
| Source có thể sửa trong lúc copy không? | Lock/transaction/snapshot protocol |
| Snapshot được publish với happens-before phù hợp? | AtomicReference/volatile/lock hoặc cơ chế hạ tầng |
| Có yêu cầu read-your-writes? | Revision/token và hợp đồng stale |
| Buffer hot có owner/lease không? | Không trả alias mutable khi contract cấm |
| JSON/ORM/codec đi qua validation? | Integration test theo version/library |
| Chi phí copy và GC đã được đo? | Profile allocation, latency và peak RAM |
| Có thể dùng structural sharing an toàn? | Chỉ share node value bất biến |
| Test chống alias đã viết? | Source, accessor, nested, hash, version |

Nếu một component mutable **phải** tồn tại, hãy mô tả record đó là một **container tham chiếu với các quyền ghi cần kiểm soát**, thay vì gọi nhầm nó là deep immutable và thread-safe.

## 20. Những lỗi triển khai thường gặp

1. **Gọi `final List` là danh sách không thể đổi.** Final chỉ chặn gán lại reference.
2. **Tưởng record mặc định copy sâu component.** Constructor mặc định giữ reference.
3. **Chỉ bọc `Collections.unmodifiableList`**, bỏ ngỏ đường ghi qua source.
4. **Dùng `List.copyOf` cho `List<MutableThing>` rồi gọi graph là immutable.**
5. **Copy mảng ở constructor nhưng getter trả mảng thật.**
6. **Clone mảng object mà không copy phần tử mutable.**
7. **Giả định generated `equals` của record chứa byte[] so nội dung.**
8. **Làm khóa HashMap bằng record có List mutable**, khiến hash không ổn định.
9. **Cho rằng `final` bảo đảm thread safety** khi một thread khác còn setter/alias.
10. **Dùng `AtomicReference` với hàm update có side effects**, dù CAS có thể retry.
11. **Không kiểm tra null ở constructor** vì nghĩ record tự validate.
12. **Dùng deep copy đệ quy không xử lý graph có chu trình/shared identity.**
13. **Gọi `ByteBuffer.asReadOnlyBuffer()` là bản copy độc lập.**
14. **Clone mảng lớn ở mỗi accessor trong hot loop**, gây cấp phát/GC lớn.
15. **Tránh mọi mutable nội bộ**, dù worker có owner độc quyền và chỉ publish snapshot.
16. **Quên version khi chia sẻ snapshot giữa reader/writer**, làm dữ liệu stale.
17. **Tin class tên Immutable là đủ** mà không thử sửa nested state.
18. **Đổi null policy khi thêm List.copyOf**, gây lỗi migration dữ liệu lịch sử.
19. **Thay đổi layout AoS/SoA rồi chỉ đo vòng số**, quên chi phí conversion/ownership.
20. **Không đo tình huống nhiều worker**, dù cache bandwidth, GC và contention có thể khác.

## 21. Bài tập vận dụng

**Bài 1 — Final reference.** Cho `final List<String> tags = new ArrayList<>()`. `tags.add("x")` có hợp lệ không? `tags = new ArrayList<>()` có hợp lệ không? Giải thích sự khác biệt.

**Bài 2 — Record chứa List.** Viết `record Basket(List<String> items)`, truyền `ArrayList` và sửa nguồn sau khi dựng. Kết quả accessor là gì? Sửa bằng compact constructor và `List.copyOf`.

**Bài 3 — View khác snapshot.** Tạo `Collections.unmodifiableList(source)` và `List.copyOf(source)`. Thêm một phần tử vào source; so nội dung view/snapshot. Vì sao wrapper chỉ đọc không phải bất biến sâu?

**Bài 4 — Nested mutable element.** Dùng `record Labels(List<StringBuilder> labels)` với `List.copyOf`. Thử gọi `append` từ source và accessor. Đổi kiểu phần tử để giữ nội dung tại thời điểm tạo.

**Bài 5 — Record lồng nhau.** Với `ContactBook(List<Contact>)` và `Contact(String,List<String>)`, nêu các cấp phải copy. Nếu một email được thay bằng custom class có setter, cần sửa gì?

**Bài 6 — Mảng hai chiều.** Viết `record Packet(byte[] payload)` copy mảng lúc dựng và lúc trả. Viết test sửa cả input và output, kiểm tra snapshot không đổi.

**Bài 7 — Array equality.** Hai `UnsafePacket` chứa byte[] khác instance nhưng cùng byte có generated `equals` trả gì? Viết `BytesValue` có `Arrays.equals`/`Arrays.hashCode` và phòng vệ alias.

**Bài 8 — HashMap key.** Dùng `record Key(List<String> parts)` làm khóa rồi sửa List nguồn. Vì sao lookup có thể thất bại? Test bản sửa dùng `List.copyOf` với các String immutable.

**Bài 9 — Date và Instant.** Giải thích vì sao `record Event(Date happenedAt)` không bất biến sâu, sửa bằng Instant hoặc copy hai chiều. Thử sửa source Date và kết quả accessor.

**Bài 10 — Tiền và invariant.** Dùng `Line`/`Order` tính `2×120.000 + 1×80.000`. Thử quantity 0, giá âm và `Math.multiplyExact` overflow; nêu exception cần có.

**Bài 11 — Structural sharing.** Từ snapshot v7 hai dòng, tạo v8 thêm dòng giá 50.000. Những phần tử Line nào có thể chia sẻ an toàn? Vì sao List cũ và mới phải được bảo vệ độc lập?

**Bài 12 — AtomicReference.** Thêm command cập nhật vào `CurrentOrder`. Vì sao lambda `updateAndGet` không nên gửi email hoặc ghi DB? `AtomicReference` có đóng băng các mảng trong Order không?

**Bài 13 — Hot buffers trong ECS.** `record Frame(long revision,float[] x,float[] y)` có bốn lỗ hổng nào? Đề xuất double buffering có lease hoặc snapshot copy rõ quyền đọc/ghi.

**Bài 14 — Map lồng List.** `Map<String,List<String>>` cần copy tới cấp nào để source list mutation không đi vào snapshot? Viết test tương ứng.

**Bài 15 — Test matrix.** Thiết kế phép thử source mutation, accessor mutation, nested mutation, equality, hash stability và versioned snapshot. Một test chỉ gọi `get` ngay sau constructor bỏ sót lỗi nào?

**Bài 16 — Hiệu năng.** Với một triệu entity, so clone mọi `float[]` mỗi getter với batch mutable có owner và snapshot theo frame. Đo copy, CPU, GC, locality, synchronization và memory footprint.

**Bài 17 — Cycle.** Đồ thị A→B→A khiến deep copy đệ quy ngây thơ gặp gì? Trong tình huống nào nên biểu diễn quan hệ bằng ID và snapshot data thay vì clone graph?

**Bài 18 — Code review.** Đội dự án viết `record Config(Map<String,Object> options)` và cho rằng `Map.copyOf` đã đủ deep immutable. Hãy chỉ ra các rủi ro về object value mutable, null, type contract, serialize và ownership; đề xuất kiểu có schema chặt chẽ hơn.

## Ghi nhớ

**`final` cố định reference; `record` cố định component fields của record; còn bất biến sâu là hợp đồng ổn định của toàn bộ object graph có thể quan sát.** Một record chứa `List`, mảng, `Date` hoặc phần tử có setter vẫn có thể thay đổi từ bên ngoài. `Collections.unmodifiableList` thường chỉ là view; `List.copyOf` bảo vệ cấp danh sách nhưng **không tự sao chép sâu object phần tử**.

Cách làm theo **Data Oriented Programming** là: **xác định hợp đồng dữ liệu → chọn value type phù hợp → validate và defensive copy đúng ranh giới → không rò alias writable → bảo đảm equality/hashCode ổn định → quản lý quyền sở hữu, snapshot và revision → đo chi phí toàn pipeline**. Mutable buffers bên trong một worker hoặc ECS batch có thể phù hợp khi quyền ghi được kiểm soát; nhưng **không được dùng từ khóa record hay final để che giấu những thay đổi mà reader vẫn quan sát được**.
