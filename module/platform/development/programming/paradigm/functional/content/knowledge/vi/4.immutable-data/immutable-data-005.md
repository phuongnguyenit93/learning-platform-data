# Sao chép phòng vệ khi nhận hoặc trả về dữ liệu có thể thay đổi

Một object có thể khai báo tất cả trường là `final`, nhưng nếu nó **giữ tham chiếu tới một danh sách, mảng hoặc đối tượng có thể sửa**, dữ liệu bên trong vẫn có thể thay đổi sau khi object được tạo. Tương tự, một getter trả thẳng collection hay mảng nội bộ có thể vô tình trao quyền sửa trạng thái cho caller. Đây là lý do **sao chép phòng vệ** (*defensive copying*) là một kỹ thuật cốt lõi khi thiết kế dữ liệu bất biến trong Java.

Bài thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là nắm tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, cách suy luận về tác dụng phụ và những đánh đổi khi dùng phong cách hàm. Sao chép phòng vệ giúp giảm **aliasing** và cô lập trách nhiệm, tạo nền để các phép biến đổi hành xử như hàm thuần. Tuy nhiên, nó không tự bảo đảm bất biến sâu, tính nguyên tử của snapshot hoặc an toàn đồng thời.

**Sau bài học, bạn có thể:** nhận diện aliasing khi nhận/trả dữ liệu mutable; phân biệt `unmodifiable view`, snapshot và deep copy; sử dụng `List.copyOf`, `Map.copyOf`, `Set.copyOf`, `clone`/`Arrays.copyOf` và constructor sao chép đúng hợp đồng; bảo vệ `record` chứa List, array hay `Date`; thiết kế kiểu dữ liệu tổng hợp chỉ phơi ra giá trị bất biến; kiểm thử dữ liệu không đổi trước và sau khi caller sửa nguồn hoặc kết quả getter; biết khi nào cần đồng bộ và khi nào việc copy quá đắt.

> **Quy tắc nền tảng:** Nếu một bên khác còn giữ **quyền sửa object** và object ấy nằm trong trạng thái bạn muốn coi là bất biến, cần **cắt đường alias** bằng snapshot, chuyển sang kiểu dữ liệu bất biến thật, hoặc thiết kế hợp đồng sở hữu rõ ràng. Cần bảo vệ **cả lúc nhận** lẫn **lúc trả** nếu ranh giới API còn để lộ tham chiếu mutable.

## 1. Vấn đề gốc: hai tham chiếu cùng trỏ tới một object

Xét một class quản lý giỏ hàng:

~~~java
import java.util.List;

final class ShoppingCartBad {
    private final List<String> items;

    ShoppingCartBad(List<String> items) {
        this.items = items;
    }

    List<String> items() {
        return items;
    }
}
~~~

Từ khóa `final` ở trường `items` chỉ có nghĩa không thể gán lại **tham chiếu trường ấy** sau khi khởi tạo. Nó **không** cấm `items.add(...)` hoặc `items.clear()`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("A"));
ShoppingCartBad cart = new ShoppingCartBad(input);

input.add("B"); // Caller sửa object gốc.
System.out.println(cart.items()); // [A, B]

cart.items().clear(); // Caller sửa state qua getter.
System.out.println(input); // []
~~~

Mỗi lần trên là một thay đổi có thể quan sát được, dù chính class `ShoppingCartBad` không có setter.

~~~text
         input --------+
                       |
                       v
                   ArrayList ["A"]
                       ^
                       |
         cart.items ---+

Caller và class cùng sở hữu đường dẫn đến một vùng nhớ mutable.
~~~

Đó là **aliasing**: nhiều tham chiếu cùng chỉ đến một object. Khi một bên sửa object, bên khác nhìn thấy cùng thay đổi. Trong FP, điều này làm suy luận về giá trị và thời điểm trở nên khó khăn, kể cả khi giao diện nhìn giống một value object.

## 2. Vì sao aliasing phá giả định bất biến và tính thuần?

Giả sử class chỉ cung cấp:

~~~java
int count() {
    return items.size();
}
~~~

Về mặt chữ ký, `count()` không có tham số và chỉ đọc trạng thái. Nhưng với implementation xấu ở mục 1:

~~~text
cart.count()  -> 1
input.add("B")
cart.count()  -> 2
~~~

Giá trị đã thay đổi mà **không có thao tác nào được gọi trên `cart` để thể hiện việc thay trạng thái**. Nếu `cart` được dùng làm input cho một phép tính cần tính xác định, hai lần gọi với cùng tham chiếu object có thể cho kết quả khác nhau.

Hệ quả thực tế:

- Test có thể pass riêng lẻ nhưng fail khi một fixture dùng chung bị sửa.
- `equals`/`hashCode` của value object dựa trên collection có thể đổi theo thời gian.
- Cache theo key mutable có thể không tìm lại được entry.
- Nhiều thread có thể quan sát trạng thái không nhất quán.
- Một snapshot cấu hình bị chỉnh sau khi truyền vào lõi tính toán.
- Debug khó xác định **ai có quyền sửa** và sửa tại thời điểm nào.

**Sao chép phòng vệ** không phải để làm mọi object vật lý không bao giờ thay đổi. Nó nhằm tạo **ranh giới sở hữu**: state được quan sát từ bên ngoài không thể bị đổi qua những tham chiếu mutable mà API đã vô tình chia sẻ.

## 3. Hai hướng tấn công vào bất biến: lúc nhận và lúc trả

Có hai đường phổ biến dẫn tới bug:

~~~text
       (A) Alias đầu vào             (B) Alias đầu ra

Caller -> Mutable input -> Object -> Internal mutable -> Caller
          còn giữ ref     giữ ref       getter trả ref     sửa ref
          sửa về sau                                trực tiếp
~~~

### A. Khi nhận dữ liệu

Caller xây `ArrayList`, truyền vào constructor rồi sửa nó sau đó. Nếu constructor lưu trực tiếp danh sách, “snapshot” của object mới bị thay đổi ngoài ý muốn.

### B. Khi trả dữ liệu

Class lưu `ArrayList` nội bộ, getter trả chính nó. Caller đọc xong có thể gọi `add`/`clear` trên reference ấy, sửa trực tiếp trạng thái của class.

Cả hai hướng đều phải được xem xét. Chỉ copy lúc nhận **không đủ** nếu getter trả ra một object nội bộ vẫn mutable. Chỉ copy khi trả **không đủ** nếu constructor đã giữ alias từ bên ngoài.

## 4. Copy-on-input: nhận một danh sách rồi giữ snapshot riêng

Với các phần tử bất biến như `String`, `List.copyOf` là lựa chọn ngắn gọn:

~~~java
import java.util.List;
import java.util.Objects;

final class ShoppingCartSnapshot {
    private final List<String> items;

    ShoppingCartSnapshot(List<String> items) {
        Objects.requireNonNull(items, "items");
        this.items = List.copyOf(items);
    }

    List<String> items() {
        return items;
    }

    int count() {
        return items.size();
    }
}
~~~

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> input = new ArrayList<>(List.of("A"));
ShoppingCartSnapshot cart = new ShoppingCartSnapshot(input);

input.add("B");

System.out.println(cart.items()); // [A]
System.out.println(cart.count()); // 1
~~~

Hợp đồng đạt được:

1. List được lưu **không thể sửa qua API** của nó.
2. Những thao tác sửa `input` sau constructor không ảnh hưởng snapshot.
3. Vì các phần tử là `String` bất biến, không có đường sửa nội dung phần tử.
4. Getter có thể trả `items` trực tiếp vì đó là một **value view an toàn theo hợp đồng**.

**Điểm tinh tế:** `List.copyOf` có thể **tái sử dụng** instance nếu đối số đã là List unmodifiable phù hợp. Nó không hứa luôn cấp phát một object khác; điều được bảo đảm là danh sách trả về không sửa qua API và các thay đổi cấu trúc của collection nguồn mutable không được phản ánh vào kết quả. Với **phần tử mutable**, ngữ nghĩa snapshot nội dung sâu chưa đạt.

### Vì sao không dùng `new ArrayList<>(items)` rồi trả getter trực tiếp?

`new ArrayList<>(items)` tạo một bản copy cấu trúc độc lập nhưng **bản copy ấy vẫn sửa được**:

~~~java
List<String> copied = new ArrayList<>(input);
copied.add("C"); // Hợp lệ.
~~~

Nếu bạn giữ nó private và mọi đường truy cập đều được kiểm soát, điều đó có thể chấp nhận. Nhưng khi muốn **value object bất biến**, `List.copyOf` thường rõ ý định hơn: vừa tách khỏi nguồn mutable, vừa chặn thay đổi qua danh sách trả ra.

## 5. Unmodifiable view không đồng nghĩa snapshot

Một lỗi phổ biến là dùng `Collections.unmodifiableList` và tưởng dữ liệu đã được sao chép:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(original);

original.add("B");

System.out.println(view); // [A, B]
~~~

`view.add("C")` sẽ ném `UnsupportedOperationException`, nhưng **original vẫn có thể sửa và view sẽ nhìn thấy thay đổi đó**. Đây là **read-only wrapper/view sống**, không phải snapshot.

Đối chiếu:

~~~java
List<String> original =
        new ArrayList<>(List.of("A"));

List<String> liveView =
        Collections.unmodifiableList(original);

List<String> snapshot = List.copyOf(original);

original.add("B");

System.out.println(liveView); // [A, B]
System.out.println(snapshot); // [A]
~~~

| Cách tạo | Có thể sửa qua kết quả? | Nguồn mutable sửa sau đó có phản ánh? |
| --- | --- | --- |
| `sameList = original` | Có | Có |
| `new ArrayList<>(original)` | Có | Không, đối với cấu trúc list |
| `Collections.unmodifiableList(original)` | Không qua wrapper | **Có** |
| `List.copyOf(original)` | Không | Không, đối với cấu trúc list |
| `List.of("A","B")` | Không | Không có nguồn list mutable trong ví dụ |

**Kết luận:** cần phân biệt **quyền sửa qua tham chiếu** với **khả năng dữ liệu nền thay đổi vì một alias khác**. Một *unmodifiable view* không đồng nghĩa *immutable snapshot*.

### Nếu dùng unmodifiable wrapper trên bản copy?

~~~java
List<String> isolated =
        Collections.unmodifiableList(
                new ArrayList<>(original)
        );
~~~

Cách này vừa copy cấu trúc, vừa chặn sửa qua wrapper. Nó hữu ích trong những môi trường Java cũ hoặc khi cần kiểm soát implementation chi tiết; với Java 17 và collection không chứa null, `List.copyOf` thường ngắn gọn hơn.

## 6. Các API List, Set, Map dùng để sao chép phòng vệ

Java 17 cung cấp các phương thức:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> names = List.copyOf(
        List.of("An", "Binh")
);

Set<Integer> ids = Set.copyOf(
        Set.of(1, 2, 3)
);

Map<String, Integer> scores = Map.copyOf(
        Map.of("A", 10, "B", 20)
);
~~~

Các kết quả này là collection **unmodifiable**: các thao tác thêm, xóa, cập nhật qua API sẽ bị từ chối. Nhưng cần hiểu ranh giới:

- `List.copyOf` không chấp nhận phần tử `null`.
- `Set.copyOf` không chấp nhận `null`; nếu đầu vào có phần tử trùng thì bản Set chỉ chứa giá trị phân biệt.
- `Map.copyOf` không chấp nhận key hoặc value `null`.
- Các thao tác này chủ yếu copy **cấu trúc/tham chiếu**, không deep-copy phần tử hay key/value.
- Đối với List, thứ tự phần tử được giữ. Với Set/Map không nên suy đoán thứ tự duyệt ngoài hợp đồng của kiểu được chọn.
- Nếu đầu vào đã là collection unmodifiable phù hợp, implementation có thể tối ưu bằng cách trả lại chính instance; đừng viết test đòi `copy != source`.

Ví dụ lỗi khi dữ liệu chứa null:

~~~java
import java.util.Arrays;
import java.util.List;

List<String> withNull =
        Arrays.asList("A", null, "B");

// Ném NullPointerException vì phần tử null:
// List.copyOf(withNull);
~~~

**Không nên biến mọi `null` thành “chuỗi rỗng” một cách âm thầm** chỉ để `List.copyOf` không throw. Nếu dữ liệu thiếu hợp lệ trong miền, cần dùng một kiểu như `Optional<T>` hoặc một biến thể dữ liệu rõ ràng; nếu không hợp lệ, hãy báo lỗi tiền điều kiện.

## 7. Bất biến nông và bất biến sâu

Một `List` không sửa được vẫn có thể chứa object có thể sửa:

~~~java
import java.util.ArrayList;
import java.util.List;

final class Note {
    private String text;

    Note(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    void setText(String value) {
        text = value;
    }
}

Note note = new Note("Ban đầu");

List<Note> original =
        new ArrayList<>(List.of(note));

List<Note> snapshot =
        List.copyOf(original);

note.setText("Đã sửa");

System.out.println(snapshot.get(0).text());
// "Đã sửa"
~~~

`List.copyOf` chặn việc `snapshot.add(...)` và tách cấu trúc list khỏi `original`. Nhưng phần tử `Note` vẫn là **cùng tham chiếu**.

~~~text
original List ----------+
                       |
                       +-----> Note mutable
                       |
snapshot List ----------+
~~~

Đó là **shallow copy** (*sao chép nông*). Muốn snapshot sâu đúng nghĩa, cần xác định và sao chép **tất cả tầng mutable có ý nghĩa** hoặc thay những tầng ấy bằng kiểu giá trị bất biến.

| Cấp độ | Cắt được alias nào? | Còn rủi ro |
| --- | --- | --- |
| Copy tham chiếu | Không cắt alias | Cả cấu trúc và nội dung đều mutable |
| Copy List cấu trúc | Cắt alias tới cấu trúc List | Item bên trong vẫn có thể mutable |
| Copy phần tử thành value object | Cắt alias tới phần tử đã chuyển | Item chứa object mutable sâu hơn nếu không xử lý |
| Deep immutable graph | Cắt mọi đường mutate có thể quan sát | Phức tạp, tốn bộ nhớ và cần xử lý chu trình |
| Persistent immutable structure | Chia sẻ node bất biến an toàn | Cần thiết kế kiểu dữ liệu riêng, chi phí khác |

**Bất biến sâu là thuộc tính của toàn bộ đồ thị dữ liệu có thể quan sát**, không phải của một container hoặc một từ khóa đơn lẻ.

## 8. Sao chép sâu theo miền bằng snapshot record

Thay vì cố “clone mọi thứ” một cách tổng quát, ta có thể chuyển đối tượng mutable sang một **kiểu dữ liệu giá trị**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class MutableLine {
    private String sku;
    private int quantity;

    MutableLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    String sku() {
        return sku;
    }

    int quantity() {
        return quantity;
    }

    void setQuantity(int quantity) {
        this.quantity = quantity;
    }
}

record LineSnapshot(String sku, int quantity) {
    LineSnapshot {
        Objects.requireNonNull(sku);
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Dòng hàng không hợp lệ");
        }
    }
}

static List<LineSnapshot> snapshotLines(
        List<MutableLine> lines
) {
    Objects.requireNonNull(lines);

    List<LineSnapshot> result =
            new ArrayList<>(lines.size());

    for (MutableLine line : lines) {
        Objects.requireNonNull(line);
        result.add(new LineSnapshot(
                line.sku(), line.quantity()
        ));
    }

    return List.copyOf(result);
}
~~~

Trong ví dụ, `LineSnapshot` chỉ chứa `String` và `int`, là các giá trị bất biến. Sau khi copy, việc caller gọi `MutableLine.setQuantity(...)` không ảnh hưởng các `LineSnapshot` đã tạo.

**Giới hạn:** nếu `MutableLine` bị sửa **đồng thời ngay lúc** ta đọc `sku` và `quantity`, snapshot có thể chứa kết hợp giá trị ở các thời điểm khác nhau. Copy không thay thế đồng bộ; vấn đề nhất quán thời điểm sẽ được phân tích ở phần concurrency.

### Tại sao thích “snapshot theo miền” hơn clone sâu tự động?

Một object mutable có thể chứa cache, listener, lock, connection, timer, con trỏ vòng hoặc dữ liệu không cần thiết. “Deep clone” toàn bộ graph có thể:

- Tốn rất nhiều bộ nhớ.
- Clone nhầm tài nguyên không thể clone.
- Mất hoặc thay đổi quan hệ danh tính giữa các node.
- Tạo vòng đệ quy vô hạn với graph có chu trình.
- Mang theo bí mật hoặc field không thuộc hợp đồng dữ liệu.

Một **snapshot DTO/value object** chỉ chứa các thuộc tính thật sự cần dùng cho tính toán thường an toàn và dễ kiểm thử hơn.

## 9. Record không tự phòng vệ với mảng hoặc collection

Java record giúp viết model dữ liệu gọn, nhưng record **chỉ cố định tham chiếu tới các trường**. Các trường có kiểu mutable vẫn mutable:

~~~java
record PayloadBad(byte[] bytes) {}

byte[] original = {1, 2, 3};
PayloadBad payload = new PayloadBad(original);

original[0] = 99;
System.out.println(payload.bytes()[0]); // 99

payload.bytes()[1] = 88;
System.out.println(original[1]); // 88
~~~

Một record đúng hơn phải copy **cả khi nhận và khi trả**:

~~~java
import java.util.Arrays;
import java.util.Objects;

record PayloadSafe(byte[] bytes) {
    PayloadSafe {
        Objects.requireNonNull(bytes);
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

~~~java
byte[] bytes = {1, 2, 3};
PayloadSafe p = new PayloadSafe(bytes);

bytes[0] = 99;
System.out.println(p.bytes()[0]); // 1

byte[] exposed = p.bytes();
exposed[1] = 88;
System.out.println(p.bytes()[1]); // 2
~~~

**Điểm rất quan trọng về `record equals/hashCode` với mảng:** record mặc định so sánh trường mảng bằng `equals` của array (danh tính), không phải `Arrays.equals` (theo nội dung). Hai `PayloadSafe` cùng các byte nhưng tạo từ hai mảng khác nhau **không mặc nhiên bằng nhau theo giá trị**.

Nếu cần value equality trên byte array, phải tự cài `equals`/`hashCode` bằng `Arrays.equals`/`Arrays.hashCode`, hoặc chọn một kiểu dữ liệu bất biến có value equality phù hợp. Sao chép phòng vệ và thiết kế equality là **hai quyết định riêng**.

## 10. Tại sao phải nghĩ tới dữ liệu khi trả từ getter?

Khi lưu mảng, dù đã clone ở constructor, getter trả trực tiếp mảng nội bộ vẫn trao quyền sửa:

~~~java
import java.util.Objects;

final class MessageBadGetter {
    private final byte[] bytes;

    MessageBadGetter(byte[] source) {
        this.bytes =
                Objects.requireNonNull(source).clone();
    }

    byte[] bytes() {
        return bytes; // LỘ THAM CHIẾU MUTABLE!
    }
}
~~~

~~~java
MessageBadGetter message =
        new MessageBadGetter(new byte[] {1, 2, 3});

message.bytes()[0] = 44;
// Internal state đã bị sửa qua getter.
~~~

Sửa bằng trả bản sao:

~~~java
byte[] bytes() {
    return bytes.clone();
}
~~~

Hoặc thay hẳn API để **không bao giờ trả tham chiếu mutable**:

~~~java
int byteAt(int index) {
    return Byte.toUnsignedInt(bytes[index]);
}

int length() {
    return bytes.length;
}
~~~

Lựa chọn thứ hai giảm việc copy liên tục nếu caller chỉ cần đọc vài phần tử. Nhưng nếu cung cấp nhiều phương thức đọc trạng thái, cũng cần xác định hợp đồng snapshot/atomicity khi object là mutable; trong ví dụ mảng private không bị sửa sau constructor, truy vấn riêng lẻ ổn định.

## 11. Java 17 hoàn chỉnh: một snapshot hóa đơn an toàn

Ta xây một object chứa ba loại dữ liệu: danh sách `Item`, mảng `byte[]` minh họa checksum và `java.util.Date` (kiểu thời gian cũ có thể sửa). Caller có thể sửa các object nguồn sau khi truyền vào. Caller cũng có thể sửa dữ liệu lấy từ getter. Object phải giữ một **ảnh chụp ổn định** trước cả hai cách sửa.

Đặt đoạn mã sau vào `ImmutableInvoiceDemo.java`; mã dùng duy nhất JDK 17:

~~~java
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Objects;

public final class ImmutableInvoiceDemo {
    private ImmutableInvoiceDemo() {}

    record Item(String sku, int quantity, long unitPriceCents) {
        Item {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                        "Dòng hàng sai miền");
            }
        }
    }

    static final class InvoiceSnapshot {
        private final List<Item> items;
        private final byte[] checksum;
        private final Date issuedAt;

        InvoiceSnapshot(
                List<Item> sourceItems,
                byte[] sourceChecksum,
                Date sourceIssuedAt
        ) {
            Objects.requireNonNull(sourceItems, "sourceItems");
            Objects.requireNonNull(
                    sourceChecksum, "sourceChecksum");
            Objects.requireNonNull(
                    sourceIssuedAt, "sourceIssuedAt");

            List<Item> copied = List.copyOf(sourceItems);
            if (copied.isEmpty()) {
                throw new IllegalArgumentException(
                        "Hóa đơn không được rỗng");
            }
            if (sourceChecksum.length != 4) {
                // Định dạng 4 byte chỉ để minh họa.
                throw new IllegalArgumentException(
                        "Checksum phải có 4 byte");
            }

            this.items = copied;
            this.checksum = sourceChecksum.clone();
            this.issuedAt =
                    new Date(sourceIssuedAt.getTime());
        }

        List<Item> items() {
            // An toàn vì List và Item đều bất biến.
            return items;
        }

        byte[] checksum() {
            return checksum.clone();
        }

        Date issuedAt() {
            return new Date(issuedAt.getTime());
        }

        long totalCents() {
            long total = 0L;
            for (Item item : items) {
                long line = Math.multiplyExact(
                        item.unitPriceCents(),
                        (long) item.quantity()
                );
                total = Math.addExact(total, line);
            }
            return total;
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<Item> source = new ArrayList<>(List.of(
                new Item("A", 2, 12_000L),
                new Item("B", 1, 8_000L)
        ));
        byte[] digest = {1, 2, 3, 4};
        Date created = new Date(1_700_000_000_000L);

        InvoiceSnapshot invoice =
                new InvoiceSnapshot(source, digest, created);
        long expectedEpoch = created.getTime();

        // Tấn công alias đầu vào.
        source.clear();
        digest[0] = 99;
        created.setTime(0L);

        check(invoice.items().size() == 2,
                "List nguồn ảnh hưởng snapshot");
        check(invoice.checksum()[0] == 1,
                "Mảng nguồn ảnh hưởng snapshot");
        check(invoice.issuedAt().getTime() == expectedEpoch,
                "Date nguồn ảnh hưởng snapshot");

        // Tấn công getter của List.
        boolean rejected = false;
        try {
            invoice.items().clear();
        } catch (UnsupportedOperationException expected) {
            rejected = true;
        }
        check(rejected, "items getter bị sửa được");

        // Tấn công getter của mảng.
        byte[] exposedDigest = invoice.checksum();
        exposedDigest[1] = 77;
        check(invoice.checksum()[1] == 2,
                "checksum getter lộ mảng nội bộ");

        // Tấn công getter của Date.
        Date exposedDate = invoice.issuedAt();
        exposedDate.setTime(0L);
        check(invoice.issuedAt().getTime() == expectedEpoch,
                "issuedAt getter lộ Date nội bộ");

        check(invoice.totalCents() == 32_000L,
                "Tổng tiền phải không đổi");

        System.out.println("PASS: defensive copying");
    }
}
~~~

**Điểm mấu chốt của ví dụ:**

- `List.copyOf` tách cấu trúc danh sách và trả List unmodifiable. Vì `Item` là record chỉ chứa String và primitive, không có phần tử mutable cần deep-copy thêm.
- `checksum.clone()` ở constructor ngăn alias từ mảng nguồn; `checksum()` trả bản clone mới mỗi lần để ngăn alias đi ngược từ getter.
- `new Date(source.getTime())` ở cả hai chiều cô lập Date mutable. Một API mới thường nên dùng `Instant` bất biến thay vì Date.
- Phép tính tổng dùng `Math.multiplyExact` và `Math.addExact` để tránh overflow âm thầm; lỗi tràn cần được quy định như một phần của hợp đồng.
- Không yêu cầu bản getter luôn có identity khác đối với List, vì dữ liệu List đã unmodifiable và các Item bất biến.
- Chuỗi byte 4 phần tử chỉ để kiểm tra copy, **không đại diện cho checksum mật mã đáng tin**.

Ví dụ đảm bảo snapshot ổn định **sau khi constructor tạo thành công**, với giả định caller không sửa source đồng thời *ngay trong lúc copy*. Sao chép không tự bảo đảm lấy nhiều nguồn khác nhau ở cùng một thời điểm nguyên tử.

## 12. Mảng một chiều và mảng lồng nhau

Mảng trong Java luôn có thể sửa phần tử:

~~~java
import java.util.Arrays;

int[] source = {1, 2, 3};
int[] one = source.clone();
int[] two = Arrays.copyOf(source, source.length);

source[0] = 99;

System.out.println(one[0]); // 1
System.out.println(two[0]); // 1
~~~

Với mảng primitive một chiều, `clone`/`Arrays.copyOf` tách dữ liệu phần tử. Nhưng `matrix.clone()` trên `int[][]` chỉ copy **mảng ngoài**:

~~~java
int[][] matrix = {{1, 2}, {3, 4}};
int[][] shallow = matrix.clone();

matrix[0][0] = 500;
System.out.println(shallow[0][0]); // 500
~~~

Sao chép cả từng hàng:

~~~java
import java.util.Arrays;

static int[][] snapshotMatrix(int[][] source) {
    int[][] copied = new int[source.length][];

    for (int i = 0; i < source.length; i++) {
        copied[i] = Arrays.copyOf(
                source[i],
                source[i].length
        );
    }
    return copied;
}
~~~

Hàm này giả định mỗi hàng khác null. Nếu `int[][]` được thay bằng `MutableItem[][]`, sao chép hai cấp mảng vẫn **giữ chung các MutableItem**; cần tiếp tục copy từng phần tử hoặc chuyển sang value object.

**Đừng coi mọi phương thức `clone()` là deep copy.** Hợp đồng của từng class mới quyết định liệu object lồng bên trong có được tách hay không. Với graph phức tạp, copy constructor và DTO snapshot theo miền thường rõ ràng, dễ kiểm thử hơn.

## 13. Date/Calendar cũ và việc thay bằng kiểu java.time

`java.util.Date` là mutable: có thể gọi `setTime`; `Calendar` cũng có nhiều setter. Một getter trả chính Date nội bộ có thể làm thay đổi thời gian của object mà không qua setter trên object.

Copy Date theo timestamp:

~~~java
import java.util.Date;

static Date defensiveDate(Date source) {
    return new Date(source.getTime());
}
~~~

Cần copy **lúc nhận** và **khi trả** nếu class vẫn lưu Date:

~~~java
// Constructor:
this.createdAt = new Date(inputDate.getTime());

// Getter:
Date createdAt() {
    return new Date(createdAt.getTime());
}
~~~

Trong API Java mới, thường có thể dùng `java.time.Instant`:

~~~java
import java.time.Instant;

record AuditEntry(String action, Instant createdAt) {}

Date oldDate = new Date();
Instant pointInTime = oldDate.toInstant();

oldDate.setTime(0L); // Không sửa pointInTime.
~~~

`Instant` là kiểu bất biến; không cần clone Instant ở hai chiều. Tương tự, `LocalDate`, `LocalDateTime` và `ZoneId` được thiết kế theo hướng giá trị bất biến ở JDK.

**Bất biến của thời điểm khác tính thuần của nguồn thời gian:** `Instant.now()` vẫn đọc đồng hồ môi trường. Một hàm thuần nên nhận giá trị `Instant` đã được lấy ở ranh giới có hiệu ứng.

## 14. ByteBuffer: read-only chưa chắc đã là snapshot

`ByteBuffer.asReadOnlyBuffer()` chặn sửa nội dung qua view đó, nhưng **không tách backing storage**:

~~~java
import java.nio.ByteBuffer;

byte[] bytes = {1, 2, 3};
ByteBuffer buffer = ByteBuffer.wrap(bytes);
ByteBuffer readOnly = buffer.asReadOnlyBuffer();

bytes[0] = 99;

System.out.println(readOnly.get(0)); // 99
~~~

Tạo snapshot của **các byte remaining** mà không đổi `position` của nguồn:

~~~java
import java.nio.ByteBuffer;
import java.util.Objects;

static ByteBuffer readOnlySnapshot(ByteBuffer source) {
    Objects.requireNonNull(source, "source");

    ByteBuffer view = source.asReadOnlyBuffer();
    byte[] snapshot = new byte[view.remaining()];
    view.get(snapshot);

    return ByteBuffer.wrap(snapshot).asReadOnlyBuffer();
}
~~~

Bản trả về giữ một mảng riêng không lộ ra ngoài, nên các thay đổi trong `source` sau đó không sửa content của snapshot. Tuy vậy:

- `position`, `limit` và `mark` của một ByteBuffer **vẫn mutable**, ngay cả khi buffer read-only về content.
- `slice`, `duplicate` và `asReadOnlyBuffer` là view chia sẻ dữ liệu nền nếu chưa copy.
- Copy buffer lớn/direct buffer có chi phí bộ nhớ và CPU; nên xác định ownership/lifecycle.
- Không coi cả `ByteBuffer` là một value object bất biến tuyệt đối chỉ vì không sửa được byte qua API.

Khi chỉ cần lưu nội dung dài hạn, một kiểu snapshot byte có accessor theo chỉ số hoặc method trả bản sao có thể có hợp đồng rõ hơn trả ByteBuffer.

## 15. Map lồng List cần copy từng tầng mutable

Giả sử nhận bảng tên nhóm → các quyền:

~~~java
Map<String, List<String>> permissions = ...;
~~~

`Map.copyOf(permissions)` làm Map ngoài unmodifiable nhưng không copy các List bên trong.

Một cách tách cấu trúc hai tầng:

~~~java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

static Map<String, List<String>> snapshotPermissions(
        Map<String, ? extends List<String>> source
) {
    Objects.requireNonNull(source, "source");

    Map<String, List<String>> copy =
            new LinkedHashMap<>();

    for (var entry : source.entrySet()) {
        String group = Objects.requireNonNull(
                entry.getKey(), "group"
        );
        List<String> rights = Objects.requireNonNull(
                entry.getValue(), "rights"
        );
        copy.put(group, List.copyOf(rights));
    }

    return Collections.unmodifiableMap(copy);
}
~~~

Cách này đủ sâu cho `Map<String,List<String>>` vì `String` bất biến, Map ngoài được copy và List trong được copy. `LinkedHashMap` giữ thứ tự insertion khi cần; `Map.copyOf` không hứa thứ tự duyệt phù hợp cho logic nghiệp vụ.

Cẩn trọng:

- `Collections.unmodifiableMap(copy)` ở đây an toàn **vì bản `copy` là private, không còn alias mutable ngoài nào giữ nó**.
- `Map.copyOf(source)` **không** làm bất biến các value List.
- Nếu value là `List<MutablePermission>`, còn phải snapshot từng phần tử.
- Nếu source bị sửa đồng thời trong lúc duyệt, bản copy có thể thiếu nhất quán.
- Với Map từ nguồn có phần tử/giá trị null, cần định nghĩa rõ từ chối hoặc mô hình hóa giá trị thiếu trước khi copy.

## 16. Mutable key phá HashMap, Set và cache

Để dùng làm key, một object nên giữ `equals/hashCode` ổn định theo những trường tham gia tính key.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

record BadKey(List<String> tags) {}

List<String> tags =
        new ArrayList<>(List.of("A"));

BadKey key = new BadKey(tags);

Map<BadKey, String> cache = new HashMap<>();
cache.put(key, "computed");

tags.add("B"); // Key đã đổi nội dung tham gia hash/equals.

// Không còn bảo đảm tra key ổn định:
System.out.println(cache.get(key));
~~~

Sửa bằng:

~~~java
import java.util.List;

record GoodKey(List<String> tags) {
    GoodKey {
        tags = List.copyOf(tags);
    }
}
~~~

Với List các String bất biến, `GoodKey` giữ hash/equality ổn định. Nếu phần tử là MutableItem, một lần copy cấu trúc list chưa đủ.

Với `TreeMap`/`TreeSet`, key sửa theo các trường dùng cho `Comparator`/thứ tự tự nhiên cũng có thể làm hỏng invariant thứ tự. Còn **va chạm `hashCode` đơn thuần không có nghĩa HashMap trả sai entry**: Map còn dùng `equals` để phân biệt key.

## 17. Copy trước khi validate để kiểm tra cùng một snapshot

Một constructor nhận list từ bên ngoài thường cần kiểm tra số lượng, nội dung và các quan hệ giữa phần tử. Nếu validate **trên nguồn mutable** rồi lưu lại chính nguồn đó, các điều kiện có thể không còn đúng sau khi caller sửa.

Phản ví dụ:

~~~java
// Ý tưởng sai nếu vẫn giữ alias mutable:
// if (input.size() <= 100) {
//     this.items = input;
// }
~~~

Caller có thể thêm phần tử ngay sau khi qua kiểm tra `size()`; object “đã hợp lệ” nhưng lại chứa hơn 100 item.

Một mẫu rõ ràng:

~~~java
import java.util.List;
import java.util.Objects;

static List<String> validatedSnapshot(
        List<String> input
) {
    List<String> snapshot =
            List.copyOf(Objects.requireNonNull(input));

    if (snapshot.size() > 100) {
        throw new IllegalArgumentException(
                "Tối đa 100 phần tử");
    }

    for (String value : snapshot) {
        if (value.isBlank()) {
            throw new IllegalArgumentException(
                    "Phần tử không được trắng");
        }
    }

    return snapshot;
}
~~~

Ta dùng **cùng một bản snapshot** để validate và để lưu/trả. Sau khi `List.copyOf` thành công và source không bị sửa ngay trong quá trình copy, thay đổi bên ngoài sẽ không ảnh hưởng kết quả.

**Nhưng “copy trước” không phải giải pháp cho mọi race:**

- Nếu thread khác sửa source **ngay trong lúc copy**, `List.copyOf` trên collection mutable thông thường không hứa một snapshot nguyên tử.
- Nếu list chứa `MutableItem`, kiểm tra trên object phần tử vẫn có thể bị tác động bởi alias ngoài.
- Nếu input rất lớn, copy vô hạn trước khi áp giới hạn là rủi ro bộ nhớ; tầng nhập liệu cần giới hạn kích thước tin cậy và luồng đọc.
- Nếu các field đến từ nhiều nguồn độc lập, phải có cơ chế lấy snapshot **nhất quán cùng phiên bản** khi nghiệp vụ yêu cầu.

Đừng dùng sao chép phòng vệ như một cách tránh thiết kế concurrency.

## 18. Multi-thread: bất biến sau publish khác nguyên tử khi snapshot

Một `ArrayList` mutable bị sửa đồng thời trong lúc ta gọi `List.copyOf` có thể cho kết quả không nhất quán hoặc ném exception. Bản snapshot **sau khi được tạo** có thể bất biến, nhưng quá trình tạo nó vẫn phải đọc nguồn.

Nếu nguồn là `Collections.synchronizedList`, có thể chụp dưới cùng lock:

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> shared =
        Collections.synchronizedList(
                new ArrayList<>()
        );

// Giả định các thread khác chỉ thao tác qua shared
// và không sửa backing list qua alias khác.
List<String> snapshot;

synchronized (shared) {
    snapshot = List.copyOf(shared);
}
~~~

Lock chỉ có ích khi **tất cả bên sửa** dùng chung giao thức đồng bộ. Một thread giữ alias tới backing `ArrayList` và sửa nó không qua wrapper vẫn có thể phá sự nhất quán.

### Publish một snapshot bất biến qua AtomicReference

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record ShippingRule(String region, int rate) {}

AtomicReference<List<ShippingRule>> active =
        new AtomicReference<>(List.of());

List<ShippingRule> next = List.of(
        new ShippingRule("A", 10),
        new ShippingRule("B", 15)
);

// Bản next bất biến, mọi ShippingRule cũng bất biến.
active.set(List.copyOf(next));

// Một reader lấy toàn bộ reference tới một snapshot.
List<ShippingRule> observed = active.get();
~~~

`AtomicReference.set/get` giúp thay **cả tham chiếu snapshot** theo Java Memory Model. Các reader không cần sửa list đã xuất bản, có thể tiếp tục dùng snapshot cũ trong lúc publisher tạo snapshot mới.

Nếu quy tắc gồm ba collection phải nhất quán cùng revision, không nên publish ba `AtomicReference` riêng và tưởng một reader luôn thấy cùng phiên bản. Có thể đóng gói cả ba trong một **record snapshot bất biến duy nhất** rồi publish **một tham chiếu**.

### Những giới hạn thường bị bỏ sót

- `ConcurrentHashMap` cho phép truy cập concurrent nhưng việc duyệt không mặc nhiên cung cấp một snapshot transaction nhất quán.
- `CopyOnWriteArrayList` hợp với trường hợp đọc nhiều, ghi ít; mỗi lần ghi có thể copy mảng nội bộ, và iterator có semantics snapshot.
- `Collections.unmodifiableList` không làm list nền thread-safe.
- `List.copyOf` không thay đồng bộ cho source đang bị sửa đồng thời.
- Bất biến của **nội dung snapshot** không bảo đảm sự đúng đắn của **transaction I/O** tiếp theo.

## 19. Builder mutable và thời điểm “đóng băng”

Trong nhiều thiết kế, việc xây một object dùng mutation cục bộ là bình thường. Quan trọng là **không lộ mutable state ra ngoài khi publish**.

~~~java
import java.util.ArrayList;
import java.util.List;

final class CartBuilder {
    private final List<String> items = new ArrayList<>();

    CartBuilder add(String value) {
        items.add(value);
        return this;
    }

    List<String> buildSnapshot() {
        return List.copyOf(items);
    }
}
~~~

~~~java
CartBuilder builder = new CartBuilder();

builder.add("A");
List<String> first = builder.buildSnapshot();

builder.add("B");
List<String> second = builder.buildSnapshot();

System.out.println(first);  // [A]
System.out.println(second); // [A, B]
~~~

Nếu `buildSnapshot()` chỉ trả `Collections.unmodifiableList(items)`, `first` sẽ là một **view sống**, và sau khi add B nó cũng hiển thị [A,B]. Đó là lỗi hợp đồng snapshot.

Một cách viết hàm thuần theo hành vi vẫn có thể dùng `ArrayList` nội bộ:

~~~java
import java.util.ArrayList;
import java.util.List;

static List<Integer> doubled(List<Integer> input) {
    List<Integer> result = new ArrayList<>();

    for (int x : input) {
        result.add(x * 2);
    }

    return List.copyOf(result);
}
~~~

Mutation trong `result` là **cục bộ, không có alias ngoài**, và kết quả trả ra không sửa được. Khi input ổn định, phép tính có thể được xem là thuần theo quan sát. Đây là một đánh đổi thực dụng: dùng mutation **tạm thời** để xây dữ liệu hiệu quả, nhưng giữ API bất biến.

## 20. Ownership: khi nào cần copy và khi nào có thể chia sẻ?

Một API cần nói rõ ai **sở hữu dữ liệu** và ai **có quyền sửa**.

| Mô hình | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| Borrowed mutable view | Nhiều bên nhìn cùng dữ liệu có thể sửa | Aliasing, race, thứ tự cập nhật |
| Read-only live view | Caller không sửa qua view, owner khác vẫn sửa | Không phải snapshot; giá trị thay đổi |
| Owned immutable snapshot | Caller không thể sửa dữ liệu đã publish | Tốn copy nếu đầu vào lớn |
| Transfer ownership | Caller giao quyền sở hữu và cam kết không sửa | Java không có ownership type tổng quát để compiler cưỡng chế |
| Persistent immutable structure | Các version chia sẻ node **bất biến** | Cần thư viện/cấu trúc phù hợp |
| Copy-on-write | Ghi tạo bản mới, đọc thường ít phải copy | Tốn chi phí nếu số lần ghi lớn |

Một API public giữa các module/team thường an toàn hơn khi **giữ snapshot theo hợp đồng**. Chỉ tối ưu bỏ copy khi thật sự có cơ chế hạn chế alias hoặc ràng buộc sở hữu rõ ràng.

### Không đồng nhất “trả tham chiếu” với “nguy hiểm”

Trả `List<String>` nội bộ đã tạo bằng `List.copyOf` là an toàn về mặt nội dung khi `String` bất biến và không còn đường thay đổi cấu trúc. Không cần tạo một List mới cho **mỗi getter**.

Ngược lại, nếu internal field là `byte[]` hoặc `Date` mutable, trả thẳng tham chiếu sẽ lộ quyền sửa; clone hoặc đổi API là cần thiết. **Copy khi nhận hay trả phải phù hợp loại dữ liệu thực**, không phải công thức luôn copy mọi object.

## 21. Sao chép phòng vệ ảnh hưởng như thế nào tới hiệu năng?

Một phép copy collection có `n` phần tử thường cần thời gian `O(n)` để duyệt/copy cấu trúc và bộ nhớ bổ sung `O(n)` cho các tham chiếu. Với deep copy một graph, chi phí còn phụ thuộc tổng object được copy và độ phức tạp quan hệ.

Ví dụ một API getter luôn tạo bản mới:

~~~java
import java.util.Arrays;

byte[] snapshot() {
    return Arrays.copyOf(
            internalBytes,
            internalBytes.length
    );
}
~~~

Nếu `internalBytes` là mảng 50 MB và một request gọi getter 20 lần, mỗi lần sẽ tạo thêm một bản 50 MB tạm thời (trừ khi JVM hoặc kiến trúc cho phép tối ưu rất đặc biệt). Điều này có thể tăng áp lực heap/GC.

Lựa chọn tối ưu theo truy cập:

- **Nếu đọc ít và cần toàn bộ snapshot:** copy-on-get có thể phù hợp.
- **Nếu đọc liên tục:** cân nhắc expose một interface đọc từng phần tử, iterator snapshot, hoặc một value model bất biến được tạo một lần.
- **Nếu ghi hiếm, đọc nhiều:** dùng cấu trúc kiểu copy-on-write/persistent immutable.
- **Nếu dữ liệu lớn nhưng chỉ cần vài trường:** chuyển sang snapshot DTO **chỉ chứa phần cần dùng**.
- **Nếu không thể copy mọi request:** thiết kế ownership/lifecycle hoặc giao thức truy cập đồng bộ rõ ràng.

Không nên tối ưu bằng cách lộ mảng mutable nếu hậu quả là dữ liệu bị sửa ngầm hoặc rò rỉ thông tin. Đo hiệu năng của workload thật rồi quyết định, kể cả tốc độ GC và lượng bộ nhớ retained, không chỉ thời gian của một `clone` nhỏ.

## 22. Structural sharing và persistent data structures

Một cấu trúc dữ liệu bất biến **không nhất thiết phải sao chép toàn bộ** khi “cập nhật” một phần tử. Các **persistent data structures** có thể tạo version mới, **chia sẻ những node vốn bất biến** với version cũ.

~~~text
Version 1: [A]---[B]---[C]---[D]
                  \
Version 2:         [B']---[C]---[D]

Chỉ node trên đường thay đổi cần được thay thế
(theo thiết kế của cấu trúc cụ thể).
~~~

Hình trên mang tính ý tưởng, không phải sơ đồ pointer cố định cho mọi persistent list/tree.

Ưu điểm có thể có:

- Tránh deep copy toàn bộ dữ liệu khi thay đổi nhỏ.
- Giữ nhiều version để so sánh, undo/redo hoặc snapshot.
- Dễ chia sẻ giữa các luồng **khi mọi node thật sự bất biến**.

Đánh đổi:

- Có thêm object/node và các phép tra cứu cập nhật theo cấu trúc cụ thể.
- Có thể giữ tham chiếu tới version cũ khiến bộ nhớ không được giải phóng.
- Chi phí chuyển qua lại với API Java mutable có thể đáng kể.
- Nếu vô tình đặt `MutableItem` bên trong, structural sharing lại chia sẻ **nguồn mutation**, không còn an toàn.

**Structural sharing chỉ an toàn khi những phần được chia sẻ không thể bị sửa**. Nó không phải cái cớ để cho nhiều snapshot tham chiếu một `ArrayList` mutable.

## 23. Clone, copy constructor, serialization: chọn cách có hợp đồng

Một số kỹ thuật copy thường gặp:

| Cách | Ưu điểm | Lưu ý |
| --- | --- | --- |
| `array.clone()` | Gọn cho mảng primitive | Với object[] chỉ copy tham chiếu phần tử |
| `Arrays.copyOf` | Có thể chọn length, dùng cho mảng | Vẫn nông với phần tử object |
| `new ArrayList<>(source)` | Copy cấu trúc List | Kết quả vẫn mutable |
| `List.copyOf(source)` | Snapshot cấu trúc unmodifiable | Không deep copy phần tử; cấm null |
| `Collections.unmodifiableList(source)` | Trả view không sửa qua nó | Không tách source mutable |
| Copy constructor | Mô tả rõ field cần copy | Phải cập nhật khi model đổi |
| Static snapshot factory | Có thể validate và chuẩn hóa | Cần đặt tên/hợp đồng rõ |
| `clone()` trên object | Có thể tái sử dụng nếu class định nghĩa đúng | Không mặc nhiên deep copy, khó quản lý graph |
| Serialization round-trip | Có thể copy graph được hỗ trợ | Nặng, rủi ro bảo mật, không phải deep-copy API tổng quát |

**Đừng dùng serialization làm deep clone “tiện tay” cho dữ liệu không tin cậy**, hoặc cho graph chứa tài nguyên sống, class tùy biến và dữ liệu nhạy cảm. Deserialization có bề mặt rủi ro riêng, và cơ chế nào copy được còn phụ thuộc format/hợp đồng serializer.

Nếu dữ liệu của bạn có mười field, chỉ hai field mutable, một copy constructor tường minh hai trường đó có thể **dễ audit và nhanh hơn** một phương pháp clone sâu mù.

## 24. API trả live view đôi khi là chủ đích, nhưng phải đặt tên và hợp đồng

Không phải mọi trường hợp view sống đều sai. Một hệ thống UI có thể cần danh sách đọc-only **phản ánh tức thời** sau khi model thay đổi. Khi đó `Collections.unmodifiableList` có thể đáp ứng mục đích, nhưng API phải nêu rằng đây là *live view*.

~~~java
final class LiveDashboard {
    private final List<String> internal =
            new java.util.ArrayList<>();

    // Live view: caller không được sửa qua kết quả,
    // nhưng thấy thay đổi từ owner.
    List<String> liveItems() {
        return java.util.Collections.unmodifiableList(
                internal
        );
    }

    // Snapshot: giữ nội dung tại lúc gọi.
    List<String> snapshotItems() {
        return List.copyOf(internal);
    }
}
~~~

Cả hai phương thức trên chỉ là ví dụ tuần tự, **không bảo đảm thread-safe** nếu `internal` bị ghi/đọc đồng thời. Nếu muốn hỗ trợ concurrency, cần một giao thức riêng.

Đừng đặt tên getter là `snapshotItems()` mà thực tế trả live view, hoặc nói API immutable rồi để người khác sửa underlying List qua một alias khác.

### Khi cần copy-on-get mà không cho sửa kết quả

Nếu internal List mutable nhưng cần trả snapshot, `List.copyOf(internal)` sẽ copy cấu trúc (trừ trường hợp source đã phù hợp và implementation tái sử dụng), đồng thời chặn caller sửa. `new ArrayList<>(internal)` cũng tách cấu trúc, nhưng kết quả **mutable**; nếu hợp đồng cho phép người gọi sửa bản riêng, đó là lựa chọn hợp lý.

## 25. Security: bất biến không phải mã hóa và không phải zeroization

Có những byte array chứa token, key hoặc dữ liệu xác thực. Copy phòng vệ có thể ngăn một caller sửa payload của object khác, nhưng:

- **Sao chép tạo thêm bản dữ liệu nhạy cảm trong bộ nhớ.** Đây là chi phí bảo mật/retention cần cân nhắc.
- Dù bạn `Arrays.fill(secret, (byte)0)` ở một mảng, vẫn có thể còn **những bản copy khác** do JVM/thư viện tạo. Không thể tự cam kết mọi bản secret đã bị xóa khỏi heap.
- `String` là bất biến nhưng thường không thuận lợi nếu cần xóa bí mật khỏi bộ nhớ; lựa chọn kiểu phải dựa vào yêu cầu bảo mật.
- Một getter trả `byte[]` copy vẫn **tiết lộ nội dung cho caller** nếu caller không có quyền đọc. Copy chống sửa nội bộ, **không phải cơ chế kiểm soát quyền truy cập**.
- Không log `Arrays.toString(secretBytes)` hoặc serialize dữ liệu nhạy cảm chỉ để debug defensive copy.

Một API an toàn cần kết hợp **access control, phạm vi sống dữ liệu, quyền và logging**, không chỉ bất biến/defensive copy. Với buffer từ native/library ngoài heap, còn cần hợp đồng sở hữu và giải phóng tài nguyên.

## 26. Kiểm thử sao chép phòng vệ: đừng chỉ nhìn kết quả ngay sau constructor

Nếu chỉ test:

~~~java
List<String> original = new ArrayList<>(
        List.of("A")
);

ShoppingCartSnapshot cart =
        new ShoppingCartSnapshot(original);

assert cart.items().equals(List.of("A"));
~~~

test chưa chứng minh được constructor **không giữ alias mutable**. Một implementation sai lưu thẳng `original` cũng có thể pass.

Một bộ test mạnh cần chủ động “tấn công” cả hai chiều:

### Test A: sửa input sau khi truyền vào

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> callerList =
        new ArrayList<>(List.of("A"));

ShoppingCartSnapshot snapshot =
        new ShoppingCartSnapshot(callerList);

callerList.add("B");

if (!snapshot.items().equals(List.of("A"))) {
    throw new AssertionError(
            "Snapshot bị ảnh hưởng bởi input mutable");
}
~~~

### Test B: thử sửa giá trị trả từ getter

~~~java
boolean rejected = false;

try {
    snapshot.items().add("C");
} catch (UnsupportedOperationException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError(
            "Getter phơi ra List sửa được");
}
~~~

Ở đây ta đã định nghĩa getter trả **List unmodifiable**, nên việc từ chối sửa là một phần hợp đồng. Nếu API chủ ý trả một **mutable copy độc lập**, test phải thử sửa bản sao rồi xác minh state object vẫn không đổi; không nên ép mọi getter phải ném exception.

### Test C: mảng getter phải trả bản sao

~~~java
PayloadSafe p = new PayloadSafe(
        new byte[] {10, 20, 30}
);

byte[] returned = p.bytes();
returned[0] = 99;

if (p.bytes()[0] != 10) {
    throw new AssertionError(
            "Getter lộ mảng nội bộ");
}
~~~

### Test D: collection lồng nhau

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

List<String> rights =
        new ArrayList<>(List.of("READ"));

Map<String, List<String>> input =
        new HashMap<>();

input.put("admin", rights);

Map<String, List<String>> snapshot =
        snapshotPermissions(input);

rights.add("WRITE");
input.remove("admin");

if (!snapshot.get("admin").equals(
        List.of("READ"))) {
    throw new AssertionError(
            "Nested snapshot còn alias mutable");
}
~~~

**Lưu ý bố cục mã:** `ShoppingCartSnapshot`, `PayloadSafe` và `snapshotPermissions` được định nghĩa ở các mục trước. Các test ngắn trên là những đoạn **đặt cạnh class tương ứng hoặc trong test cùng package**, không phải những file độc lập có thể compile nếu copy nguyên một đoạn duy nhất.

## 27. Property-based testing cho bất biến qua nhiều phép sửa

Thay vì chỉ test một `ArrayList` chứa ["A"], ta có thể sinh nhiều danh sách và nhiều thao tác sửa, sau đó kiểm tra **snapshot không đổi**.

Một property tổng quát:

\[
\forall xs,\; \forall m,\quad
\operatorname{snapshot}(xs)
=
\operatorname{snapshot}(m(xs))
\quad\text{nếu }m\text{ chỉ sửa bản nguồn sau khi snapshot đã tạo}.
\]

Để tránh gây hiểu sai, viết cụ thể hơn:

- Tạo `source` mutable với nội dung `xs`.
- Gọi `snapshot = List.copyOf(source)`.
- Chụp `expected = List.copyOf(snapshot)`.
- Sửa `source` bằng add/remove/clear/set trong miền hợp lệ.
- Kiểm tra `snapshot.equals(expected)`.

Ví dụ jqwik 1.x có thể viết trong test source set, khi đã cấu hình jqwik với JUnit Platform:

~~~java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import java.util.ArrayList;
import java.util.List;

class DefensiveCopyProperties {

    @Provide
    Arbitrary<List<Integer>> numbers() {
        return Arbitraries.integers()
                .between(-100, 100)
                .list()
                .ofMinSize(0)
                .ofMaxSize(30);
    }

    @Property(tries = 200)
    void sourceMutationDoesNotChangeSnapshot(
            @ForAll("numbers") List<Integer> initial
    ) {
        List<Integer> mutable =
                new ArrayList<>(initial);

        List<Integer> snapshot =
                List.copyOf(mutable);

        List<Integer> expected =
                List.copyOf(snapshot);

        mutable.add(999);
        mutable.clear();

        if (!snapshot.equals(expected)) {
            throw new AssertionError(
                    "Source mutation leaked into snapshot");
        }
    }

    @Property(tries = 200)
    void snapshotCannotBeModifiedViaGetter(
            @ForAll("numbers") List<Integer> initial
    ) {
        List<Integer> mutable =
                new ArrayList<>(initial);

        ShoppingCartForIntegers cart =
                new ShoppingCartForIntegers(mutable);

        boolean rejected = false;
        try {
            cart.items().add(999);
        } catch (UnsupportedOperationException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError("Getter mutable");
        }
    }

    record ShoppingCartForIntegers(
            List<Integer> items
    ) {
        ShoppingCartForIntegers {
            items = List.copyOf(items);
        }
    }
}
~~~

Đoạn property này kiểm thử **sao chép cấu trúc List<Integer>**, khi `Integer` bất biến. Nếu danh sách chứa item mutable, generator phải tạo object mutable rồi chủ động sửa **nội dung item sau copy** để kiểm tra ranh giới deep copy. Đừng chỉ tăng `tries` và giả định vấn đề aliasing sâu đã được kiểm tra.

### Shrinking phải còn giữ tình huống aliasing

Nếu một lỗi chỉ xảy ra với `List<List<Integer>>` có hai tầng, shrinker không được “thu nhỏ” tới một List chỉ gồm các Integer bất biến rồi kết luận bug không tái hiện. Phản ví dụ có ích thường là:

~~~text
source = [[1]]
snapshot = shallowCopy(source)
source[0].add(2)

expected snapshot = [[1]]
actual snapshot   = [[1, 2]]
~~~

Đây là một phản ví dụ **nhỏ nhưng vẫn giữ alias mutable ở tầng lồng nhau**. Shrinker của property test phải tìm mẫu mà điều kiện gây lỗi còn tồn tại, không chỉ một đầu vào ít phần tử nhất.

### Một test có thể pass mà vẫn chưa chứng minh thread-safe

Test sửa input **sau khi constructor đã trả về** kiểm tra aliasing theo thời gian. Nó không chứng minh rằng copy khi một thread khác đang sửa source là snapshot nguyên tử. Concurrency cần test và thiết kế đồng bộ riêng; không thể suy ra thread-safety từ việc chạy 200 mẫu tuần tự.

## 28. JavaScript/TypeScript: rủi ro bất biến nông tương tự

Mặc dù ví dụ chính của bài dùng Java 17, aliasing là một khái niệm xuyên ngôn ngữ. Trong JavaScript:

~~~ts
type MutableLine = {
  sku: string;
  quantity: number;
};

const line: MutableLine = {
  sku: "A",
  quantity: 1
};

const source = [line];
const shallow = [...source];

line.quantity = 5;

console.log(shallow[0].quantity); // 5
~~~

Spread `[...source]` tạo một mảng mới nhưng **không copy object phần tử**.

`Object.freeze` cũng có tính chất nông:

~~~ts
const order = Object.freeze({
  metadata: { note: "old" }
});

order.metadata.note = "new";

console.log(order.metadata.note); // "new"
~~~

Trong TypeScript, `Readonly<T>` giúp kiểm tra thuộc tính ở **mức kiểu tĩnh** nhưng không tự đóng băng runtime và cũng không deep-freeze toàn bộ graph.

Một thiết kế snapshot theo miền:

~~~ts
type MutableItem = {
  sku: string;
  quantity: number;
};

type ItemSnapshot = Readonly<{
  sku: string;
  quantity: number;
}>;

function snapshotItems(
  source: readonly MutableItem[]
): readonly ItemSnapshot[] {
  const copy = source.map(item =>
    Object.freeze({
      sku: item.sku,
      quantity: item.quantity
    })
  );

  return Object.freeze(copy);
}
~~~

Các item trong ví dụ chỉ chứa string/number nên copy từng field là đủ. Nếu item chứa nested object, phải tiếp tục xử lý nested data. `structuredClone` có thể sao chép nhiều kiểu dữ liệu được hỗ trợ nhưng không phải “deep immutable” tự động; nó có giới hạn với một số object/function/resource và kết quả clone thường vẫn mutable. Vì vậy cần **copy rồi kiểm soát quyền sửa**, không chỉ chọn một API clone.

## 29. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`final List` nghĩa list không đổi.” | Final giữ tham chiếu trường, không khóa nội dung List. |
| “Không có setter thì object bất biến.” | Constructor/getter có thể lộ alias mutable. |
| “`Collections.unmodifiableList` là snapshot.” | Nó có thể là live view trên nguồn mutable. |
| “`List.copyOf` luôn tạo instance mới.” | Có thể tái sử dụng List unmodifiable phù hợp. |
| “`List.copyOf` deep-copy phần tử.” | Nó copy cấu trúc, không deep-copy item. |
| “Record luôn bất biến sâu.” | Trường array/List/Date vẫn có thể mutable. |
| “Getter luôn phải copy List.” | Nếu List và item đều bất biến thì trả trực tiếp thường an toàn. |
| “Getter trả array không có vấn đề nếu field final.” | Caller có thể sửa mảng qua reference. |
| “`byte[].clone()` có value equality.” | Array equals/hashCode mặc định dựa trên identity. |
| “Clone mảng 2 chiều là deep copy.” | Clone mảng ngoài vẫn chia sẻ các hàng. |
| “Read-only ByteBuffer đã tách backing array.” | View có thể nhìn thấy dữ liệu do alias khác sửa. |
| “Copy trước validate giải quyết race.” | Không nếu nguồn đang bị sửa **trong lúc copy**. |
| “AtomicReference làm mọi field cùng nguyên tử.” | Chỉ thay một tham chiếu; cần snapshot chung để nhất quán nhiều field. |
| “Map.copyOf bảo vệ mọi List value.” | List value mutable vẫn bị chia sẻ. |
| “Không thể dùng mutation trong hàm thuần.” | Mutation cục bộ không lộ ra có thể phù hợp tính thuần quan sát được. |
| “Snapshot luôn rẻ.” | Copy dữ liệu lớn lặp nhiều có thể tốn heap/GC. |
| “Copy-on-write/persistent nghĩa không cần kiểm tra item.” | Chia sẻ item mutable vẫn có nguy cơ alias. |
| “Copy giúp caller có quyền truy cập dữ liệu bí mật.” | Copy chống sửa nội bộ, không thay thế kiểm soát quyền. |
| “Xóa một mảng byte là xóa mọi bí mật.” | Các bản copy khác có thể còn trong bộ nhớ. |
| “Mọi object AutoCloseable có thể deep-clone để cache.” | Tài nguyên sống cần lifecycle/ownership riêng. |

## 30. Checklist thiết kế API dữ liệu bất biến

Trước khi xuất bản một kiểu dữ liệu, hãy xem:

1. **Bất biến cần bảo vệ là gì?** Chỉ cấu trúc collection hay toàn bộ nội dung?
2. **Những field nào mutable?** Array, Date, Calendar, Buffer, List, Map, custom model...
3. **Constructor đang nhận dữ liệu của ai?** Caller có thể sửa tiếp không?
4. **Có tạo snapshot ngay khi nhận không?** Dữ liệu được copy vào vùng sở hữu riêng?
5. **Có validate trên cùng snapshot sẽ lưu không?** Tránh kiểm tra nguồn rồi lưu alias.
6. **Getter trả gì?** Immutable value, unmodifiable snapshot, mutable copy hay live view?
7. **Một getter có lộ tham chiếu mutable nội bộ không?** Nếu có, đổi API/copy.
8. **Phần tử/nested map có mutable không?** Copy đủ tầng có thể sửa.
9. **Có alias mutable qua static/cache/builder không?** Không để rò qua đường phụ.
10. **equals/hashCode có ổn định không?** Đặc biệt với array và key của Map.
11. **Có nhiều thread cùng sửa nguồn lúc copy không?** Cần đồng bộ/atomic snapshot.
12. **Có dữ liệu quá lớn không?** Đặt ngân sách, đo allocation/GC và cân nhắc structural sharing.
13. **Có dữ liệu nhạy cảm không?** Copy không thay quyền truy cập/zeroization.
14. **Có tài nguyên cần close không?** Thiết kế lifecycle riêng, không clone một cách cơ học.
15. **Đã có test mutation ở cả hai chiều chưa?** Sửa input sau constructor, sửa output getter, sửa nested elements.
16. **Có regression test từ bug aliasing thật chưa?** Ưu tiên phản ví dụ nhỏ và dễ tái hiện.

## 31. Bài tập vận dụng

**Bài 1 — tham chiếu `final`.** Giải thích tại sao trường `private final List<String> items` vẫn có thể bị thay đổi nội dung nếu constructor lưu trực tiếp input.

**Bài 2 — copy khi nhận.** Viết class chứa `List<String>`. Caller thêm phần tử vào List gốc sau khi tạo object. Bảo đảm object vẫn hiển thị dữ liệu cũ.

**Bài 3 — unmodifiable view.** Dùng `Collections.unmodifiableList(original)` rồi sửa original. Vì sao view nhìn thấy thay đổi dù `view.add(...)` bị cấm?

**Bài 4 — List.copyOf.** Phân biệt `new ArrayList<>(source)`, `List.copyOf(source)` và `Collections.unmodifiableList(source)`.

**Bài 5 — nullable collection.** `List.copyOf(Arrays.asList("A", null))` xảy ra điều gì? Nếu nghiệp vụ cho phép giá trị thiếu, nên mô hình hóa thế nào?

**Bài 6 — record có mảng.** Tạo record `Payload(byte[] bytes)` copy khi nhận/trả. Vì sao không nên mặc định `equals` theo nội dung trên array?

**Bài 7 — mảng hai chiều.** Cho `int[][]`, giải thích tại sao `matrix.clone()` chưa đủ; viết `copyMatrix` có copy từng hàng.

**Bài 8 — object mutable trong List.** `List.copyOf(List<MutableLine>)` có bảo vệ quantity của từng item không? Chọn cách tạo `LineSnapshot`.

**Bài 9 — Date.** Viết getter trả bản sao của `java.util.Date` và thay phiên bản API mới bằng `Instant`.

**Bài 10 — ByteBuffer.** Cho một writable ByteBuffer và read-only view trên cùng backing array. Sửa source rồi giải thích kết quả; tạo bản sao read-only tách bộ nhớ.

**Bài 11 — Map lồng List.** Thiết kế `snapshotPermissions(Map<String,List<String>>)` đủ để caller sửa Map và List nguồn mà snapshot không đổi.

**Bài 12 — cache key.** `record Key(List<String> tags)` được đưa vào HashMap, sau đó caller sửa List. Tại sao tìm lại entry có thể thất bại? Sửa constructor.

**Bài 13 — builder.** `build()` trả `Collections.unmodifiableList(builder.items)`. Sau khi builder thêm item mới, snapshot trước thay đổi thế nào? Viết lại.

**Bài 14 — thời điểm validate.** Vì sao không nên kiểm tra `input.size() <= 100` rồi lưu chính input? Giải thích vai trò của snapshot trước validate.

**Bài 15 — concurrency.** `List.copyOf(sharedArrayList)` có bảo đảm snapshot nguyên tử nếu thread khác đang sửa source không? Đề xuất hai cách thiết kế tốt hơn.

**Bài 16 — persistent data.** Vì sao structural sharing chỉ an toàn nếu node chia sẻ là bất biến? So sánh chi phí với deep copy toàn bộ.

**Bài 17 — API thiết kế.** Một getter mảng 50 MB bị gọi 20 lần. Nêu đánh đổi nếu copy mỗi lần, và một phương án tránh lộ dữ liệu mà không luôn copy toàn bộ.

**Bài 18 — property testing.** Viết property sinh List<Integer>, snapshot rồi sửa nguồn bằng add/clear. Vì sao test này chưa chứng minh sâu với `List<MutableItem>`?

**Bài 19 — security.** Sao chép mảng secret tránh sửa nội bộ nhưng có làm secret không thể bị lộ hay bảo đảm zeroization không? Giải thích.

**Bài 20 — kiến trúc.** Thiết kế model đơn hàng chứa items bất biến, ảnh đại diện byte array, thời điểm Instant và các quyền theo Map<String,List<String>>. Chỉ rõ copy ở constructor/getter và những nơi có thể tránh copy.

### Gợi ý đối chiếu

1. `final` chỉ khóa tham chiếu; một List mutable có thể bị sửa qua alias.
2. `List.copyOf(input)` ở constructor, element String bất biến; getter trả snapshot.
3. Wrapper không cho sửa qua view nhưng vẫn phản chiếu list nền đang sống.
4. ArrayList copy cấu trúc nhưng mutable; List.copyOf copy cấu trúc unmodifiable; unmodifiableList(source) là live view.
5. Ném NullPointerException; dùng kiểu biểu diễn thiếu rõ như Option/Optional hoặc loại dữ liệu hợp đồng khác.
6. Clone lúc nhận/trả; array mặc định so sánh identity, muốn nội dung dùng `Arrays.equals/hashCode`.
7. `clone` ngoài chia sẻ hàng; phải copy từng `int[]`.
8. Không; tạo value object từ trường cần dùng rồi List.copyOf.
9. `new Date(stored.getTime())`; `Instant` là value immutable.
10. Read-only view còn chia sẻ backing; muốn snapshot thì copy bytes rồi tạo read-only buffer trên bản copy.
11. Copy Map ngoài và List trong, các String vốn bất biến; chỉ lộ wrapper trên Map đã copy.
12. Hash/equality của key thay đổi sau put; copy cấu trúc List trong compact constructor.
13. “Snapshot” cũ hiển thị item mới vì view sống; dùng `List.copyOf(items)` khi build.
14. Alias cho phép sửa sau kiểm tra; dùng một snapshot để validate và lưu, nhưng concurrency vẫn cần giao thức.
15. Không; lock chung và copy, hoặc publish snapshot bất biến qua AtomicReference.
16. Node bất biến chia sẻ an toàn; clone sâu toàn bộ tốn CPU/memory.
17. Copy-on-get tốn heap/GC; cung cấp các accessor đọc chọn lọc hoặc value snapshot bất biến phù hợp.
18. Chỉ kiểm tra copy cấu trúc List<Integer>; phải chủ động mutate item lồng nhau để test deep copy.
19. Không; còn bản copy khác, quyền đọc và retained memory cần được quản lý.
20. Items record bất biến: List.copyOf; byte[] clone hai chiều; Instant không cần clone; Map quyền copy Map+List theo miền.

## 32. Tổng kết: sao chép phòng vệ là một hợp đồng sở hữu

Có thể tóm tắt toàn bộ bài bằng ba câu hỏi:

~~~text
Khi NHẬN dữ liệu:
  Ai còn giữ đường sửa tới object này?
      |
      +-- Có --> Copy/snapshot những tầng mutable cần thiết.
      '-- Không --> Xác định ownership rõ rồi mới quyết định.

Khi TRẢ dữ liệu:
  Kết quả có dẫn tới state mutable nội bộ không?
      |
      +-- Có --> Trả bản copy, snapshot hoặc API chỉ đọc.
      '-- Không --> Có thể chia sẻ value bất biến.

Khi CÓ CONCURRENCY:
  Snapshot có được chụp/publish nhất quán không?
      |
      +-- Không --> Cần đồng bộ hoặc immutable snapshot protocol.
      '-- Có ----> Reader có thể suy luận trên dữ liệu ổn định.
~~~

**Ghi nhớ:** Sao chép phòng vệ giúp cắt **alias mutable** tại ranh giới object, hỗ trợ thiết kế hàm thuần và dữ liệu bất biến, nhưng phải làm **đúng chiều, đúng tầng và đúng hợp đồng**. `Collections.unmodifiableList` có thể chỉ tạo live view; `List.copyOf` bảo vệ cấu trúc nhưng không copy sâu phần tử; `record` và `final` không tự đóng băng array, Date hay Buffer. Bất biến sau khi copy **không thay thế snapshot nguyên tử khi nhiều thread cùng sửa**, cũng không tự giải quyết chi phí memory, security hoặc tài nguyên sống. Thiết kế tốt xác định rõ **ownership, dữ liệu có thể sửa, thời điểm chụp và API có thể quan sát**, rồi kiểm thử bằng cách cố sửa cả input lẫn kết quả getter.







