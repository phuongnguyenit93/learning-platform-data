# AtomicStampedReference và AtomicMarkableReference

## 1. Vì sao CAS đôi khi cần thêm stamp hoặc mark?

`AtomicReference<V>` cho phép thay một tham chiếu bằng CAS: cập nhật chỉ thành công khi tham chiếu hiện tại vẫn là đúng object đã quan sát. Cách này giải quyết nhiều race condition, nhưng có một giới hạn: CAS chỉ nhìn trạng thái hiện tại của tham chiếu.

Một tình huống có thể xảy ra:

1. Thread A đọc tham chiếu A.
2. Thread B thay A thành B.
3. Thread B thay B trở lại A.
4. Thread A CAS với expected A và có thể thành công.

Tham chiếu hiện tại đã quay lại đúng object A, nhưng trạng thái từng thay đổi trong khoảng giữa. Đây là vấn đề **ABA**. Nếu tính đúng đắn của thuật toán phụ thuộc vào việc trạng thái chưa từng thay đổi, chỉ so sánh reference là chưa đủ.

Java cung cấp hai kiểu atomic reference có metadata:

- `AtomicStampedReference<V>` ghép tham chiếu với một stamp kiểu `int`. CAS kiểm tra cả identity của tham chiếu và stamp.
- `AtomicMarkableReference<V>` ghép tham chiếu với một mark kiểu `boolean`. CAS kiểm tra cả identity của tham chiếu và trạng thái đánh dấu.

Cả hai thuộc `java.util.concurrent.atomic`, có từ Java 5 và vẫn được dùng trong Java hiện đại. Chúng hữu ích cho state machine và thuật toán đồng thời cần gắn version hoặc cờ trạng thái với một tham chiếu.

## 2. Cặp trạng thái được cập nhật nguyên tử

Hai lớp đều quản lý một cặp logic:

```text
AtomicStampedReference<V>
    (reference, stamp:int)

AtomicMarkableReference<V>
    (reference, mark:boolean)
```

Điểm cốt lõi là CAS thao tác trên **cả cặp**:

- Với stamped reference, expected reference và expected stamp phải cùng khớp.
- Với markable reference, expected reference và expected mark phải cùng khớp.
- Nếu một thành phần không khớp, thao tác thất bại và không cập nhật cặp trạng thái.
- Reference được so sánh theo identity, không theo `equals()`.

Metadata đi kèm tham chiếu cho phép thuật toán phát hiện một số thay đổi trung gian mà `AtomicReference` đơn thuần không phát hiện được.

Không nên hiểu stamp hoặc mark là cơ chế tự động khóa object. Chúng chỉ mở rộng điều kiện CAS của một ô tham chiếu; ứng dụng vẫn phải thiết kế quy tắc chuyển trạng thái, vòng đời object và xử lý contention.

## 3. AtomicStampedReference: reference kèm version stamp

`AtomicStampedReference<V>` lưu một tham chiếu và một số nguyên stamp. Stamp thường được dùng như version hoặc generation của tham chiếu.

Khởi tạo:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "state-A";

AtomicStampedReference<String> state =
        new AtomicStampedReference<String>(initial, 0);
```

Hai thành phần ban đầu là:

- Reference: object `initial`.
- Stamp: `0`.

Khi trạng thái thay đổi, ứng dụng thường tăng stamp theo một quy ước nhất quán:

```java
state.set("state-B", 1);
```

`set(reference, stamp)` thay cặp trạng thái một cách nguyên tử. Nó không kiểm tra expected state; nếu nhiều thread cần cập nhật có điều kiện, hãy dùng `compareAndSet`.

Stamp không tự tăng. Chính code ứng dụng quyết định giá trị stamp tiếp theo và phải bảo đảm mọi đường cập nhật tuân thủ cùng quy tắc.

## 4. Đọc reference và stamp nhất quán bằng get(holder)

API cung cấp phương thức:

```java
V get(int[] stampHolder)
```

Phương thức trả reference hiện tại và ghi stamp tương ứng vào phần tử đầu tiên của mảng được truyền vào.

```java
int[] stampHolder = new int[1];

String reference = state.get(stampHolder);
int stamp = stampHolder[0];
```

Đây là cách đọc cặp reference/stamp trong cùng một thao tác nhất quán. Tránh đọc riêng:

```java
String reference = state.getReference();
int stamp = state.getStamp();
```

Nếu thread khác thay cặp giữa hai lời gọi, reference có thể thuộc version này còn stamp thuộc version khác. Khi cần một cặp dùng làm expected cho CAS, dùng `get(stampHolder)`.

`getReference()` và `getStamp()` vẫn hữu ích khi chỉ cần một thành phần riêng lẻ; chúng không nên được ghép thành snapshot logic bằng hai lần đọc độc lập dưới concurrent updates.

## 5. compareAndSet kiểm tra cả reference và stamp

Chữ ký khái quát:

```java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        int expectedStamp,
        int newStamp)
```

CAS chỉ thành công khi:

1. Reference hiện tại đúng là `expectedReference` theo identity.
2. Stamp hiện tại bằng `expectedStamp`.
3. Thao tác thay cặp sang `(newReference, newStamp)` được thực hiện nguyên tử.

Ví dụ:

```java
Object first = new Object();
Object second = new Object();

AtomicStampedReference<Object> ref =
        new AtomicStampedReference<Object>(first, 10);

boolean changed = ref.compareAndSet(
        first,
        second,
        10,
        11);
```

Nếu thread khác đã đổi stamp thành 12, dù reference vẫn là `first`, CAS trên vẫn thất bại. Nếu reference đổi sang object khác nhưng stamp vẫn là 10, CAS cũng thất bại.

Điều này cho phép phân biệt hai trạng thái có cùng reference nhưng khác generation.

## 6. Ví dụ ABA: reference quay lại nhưng stamp đã đổi

Đoạn code sau minh họa một chuỗi chuyển trạng thái xác định:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

public class StampedAbaDemo {
    public static void main(String[] args) {
        Object a = new Object();
        Object b = new Object();

        AtomicStampedReference<Object> ref =
                new AtomicStampedReference<Object>(a, 0);

        int[] holder = new int[1];
        Object observedReference = ref.get(holder);
        int observedStamp = holder[0];

        // Mô phỏng thread khác thực hiện A -> B -> A.
        boolean firstChange = ref.compareAndSet(a, b, 0, 1);
        boolean secondChange = ref.compareAndSet(b, a, 1, 2);

        // Thread cũ dùng cặp đã đọc trước khi có hai thay đổi.
        boolean staleUpdate = ref.compareAndSet(
                observedReference,
                new Object(),
                observedStamp,
                3);

        System.out.println(firstChange);  // true
        System.out.println(secondChange); // true
        System.out.println(staleUpdate);  // false
    }
}
```

Thread cũ đọc cặp `(a, 0)`. Sau chuỗi cập nhật, trạng thái hiện tại là `(a, 2)`. Reference đã quay lại cùng object `a`, nhưng stamp khác nên CAS cũ thất bại.

Nếu chỉ dùng `AtomicReference`, CAS với expected `a` có thể thành công sau khi reference quay lại A. Stamp giúp phát hiện chuỗi chuyển trạng thái trong ví dụ này.

## 7. Stamp phải được quản lý như version của giao thức

`AtomicStampedReference` không tự tăng stamp khi reference đổi. Ứng dụng cần quy định:

- Khi nào stamp tăng.
- Có cho phép giữ nguyên stamp khi reference thay đổi hay không.
- Những trạng thái nào được coi là một generation mới.
- Thread nào có quyền tạo version tiếp theo.
- Cách xử lý overflow và wrap-around.

Một quy ước phổ biến là mỗi lần chuyển trạng thái có ý nghĩa đều tăng stamp:

```java
for (;;) {
    int[] holder = new int[1];
    Config current = configRef.get(holder);
    int oldStamp = holder[0];

    Config updated = current.withNewOption();

    if (configRef.compareAndSet(
            current, updated, oldStamp, oldStamp + 1)) {
        break;
    }
}
```

Nếu CAS thất bại, phải đọc lại cả reference lẫn stamp rồi tính lại. Không tái sử dụng stamp cũ với reference mới.

Đoạn code trên giả định `Config` có thể tạo phiên bản mới bằng `withNewOption()` và thao tác này không có side effect không thể lặp lại.

## 8. Giới hạn của stamp kiểu int

Stamp là `int` có dấu 32-bit. Nếu ứng dụng tăng stamp liên tục, nó có thể wrap từ giá trị lớn nhất sang giá trị nhỏ nhất rồi cuối cùng quay lại một giá trị cũ.

Vì vậy, stamp không phải version vô hạn. Cơ chế này giảm nguy cơ ABA khi giao thức bảo đảm stamp không thể quay lại cùng giá trị trong khoảng sống của một thao tác CAS đang giữ expected state.

Nếu wrap-around có thể xảy ra trong khoảng thời gian một thread giữ snapshot cũ, cặp reference/stamp cũ có thể xuất hiện lại và ABA vẫn có thể xảy ra.

Một số lựa chọn thiết kế:

- Đánh giá tốc độ thay đổi và khoảng thời gian tối đa một thao tác có thể giữ expected state.
- Dùng generation có phạm vi đủ lớn và quy tắc tăng nhất quán.
- Nếu cần version rộng hơn, có thể lưu một object version bất biến chứa `long generation` bên trong `AtomicReference`; vẫn phải tính tới overflow về mặt lý thuyết.
- Giảm thời gian giữ snapshot cũ và không để thao tác CAS bị treo lâu.

Đừng dùng stamp như timestamp lịch. Nó là metadata version của state, không phải thời gian thực.

## 9. attemptStamp: đổi stamp khi reference vẫn khớp

`attemptStamp(expectedReference, newStamp)` thử thay stamp nếu reference hiện tại vẫn là expected reference:

```java
boolean stamped = ref.attemptStamp(currentReference, nextStamp);
```

Phương thức này không thay reference. Nó hữu ích khi giao thức cần đánh dấu generation mới cho cùng một object reference.

Tuy nhiên, `attemptStamp` chỉ kiểm tra reference, không nhận expected stamp. Nếu nhiều thread có thể cập nhật stamp cạnh tranh, cần hiểu rằng thao tác không xác nhận stamp cũ mà caller đã quan sát. Khi phải xác nhận cả cặp state trước khi chuyển, dùng `compareAndSet(expectedReference, newReference, expectedStamp, newStamp)`.

Ví dụ:

```java
int[] holder = new int[1];
Config current = ref.get(holder);
int currentStamp = holder[0];

boolean changed = ref.compareAndSet(
        current, current, currentStamp, currentStamp + 1);
```

Ở đây CAS kiểm tra cả reference lẫn stamp, rồi giữ nguyên reference nhưng tăng version.

## 10. AtomicMarkableReference: reference kèm một bit mark

`AtomicMarkableReference<V>` lưu một tham chiếu cùng một cờ boolean. Mark thường biểu diễn một trạng thái nhị phân như:

- Chưa đánh dấu / đã đánh dấu.
- Còn hợp lệ / đã bị đánh dấu loại bỏ.
- Chưa logically deleted / đã logically deleted.

Khởi tạo:

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

Node node = new Node();

AtomicMarkableReference<Node> next =
        new AtomicMarkableReference<Node>(node, false);
```

Trong ví dụ, cặp trạng thái là `(node, false)`. Khi cần đánh dấu:

```java
next.set(node, true);
```

`set` thay cả reference và mark một cách nguyên tử. Nếu cần cập nhật có điều kiện, dùng `compareAndSet` hoặc `attemptMark`.

Khác với stamp, mark chỉ có hai giá trị. Nó biểu diễn một cờ trạng thái, không phải generation counter.

## 11. Đọc reference và mark nhất quán bằng get(holder)

API có phương thức:

```java
V get(boolean[] markHolder)
```

Cách đọc cặp:

```java
boolean[] markHolder = new boolean[1];

Node reference = next.get(markHolder);
boolean marked = markHolder[0];
```

Phương thức trả reference và ghi mark tương ứng vào phần tử đầu tiên của mảng.

Nếu đọc riêng `getReference()` rồi `isMarked()`, một thread khác có thể thay cặp giữa hai lần gọi. Khi cần một snapshot nhất quán của cặp reference/mark để ra quyết định CAS, dùng `get(markHolder)`.

`getReference()` và `isMarked()` phù hợp khi chỉ cần quan sát một thành phần; không ghép chúng thành cặp state nguyên tử bằng hai lần đọc riêng.

## 12. compareAndSet kiểm tra reference và mark

Chữ ký khái quát:

```java
boolean compareAndSet(
        V expectedReference,
        V newReference,
        boolean expectedMark,
        boolean newMark)
```

Thao tác thành công khi reference hiện tại đúng identity với expected reference và mark hiện tại bằng expected mark. Cặp mới được công bố nguyên tử.

Ví dụ:

```java
Node node = new Node();

AtomicMarkableReference<Node> ref =
        new AtomicMarkableReference<Node>(node, false);

boolean marked = ref.compareAndSet(
        node,
        node,
        false,
        true);
```

Reference vẫn là cùng object `node`, nhưng mark chuyển từ false sang true. CAS chỉ thành công nếu trạng thái trước đó đúng là `(node, false)`.

Nếu thread khác đã đánh dấu trước, CAS với expected mark false thất bại. Nếu reference đã đổi sang node khác, CAS cũng thất bại.

## 13. attemptMark: chỉ cập nhật cờ khi reference còn khớp

`attemptMark(expectedReference, newMark)` thử cập nhật mark nếu reference hiện tại vẫn là expected reference:

```java
boolean changed = ref.attemptMark(node, true);
```

Nó không thay reference và không nhận expected mark. Do đó, phương thức phù hợp khi mục tiêu chỉ là thử gắn cờ cho đúng reference hiện tại.

Nếu logic yêu cầu xác nhận rằng cặp cũ vẫn là `(node, false)` trước khi chuyển thành `(node, true)`, hãy dùng `compareAndSet(node, node, false, true)`.

Đây là khác biệt quan trọng khi nhiều thread cùng đánh dấu, bỏ đánh dấu hoặc thay reference.

## 14. Ví dụ logically delete trong cấu trúc liên kết

Trong một số cấu trúc dữ liệu lock-free, một node có thể được **đánh dấu xóa về mặt logic** trước khi bị gỡ khỏi cấu trúc vật lý. Mark được gắn vào tham chiếu next để các thread khác biết node không còn hợp lệ.

Ví dụ mô hình đơn giản:

```java
import java.util.concurrent.atomic.AtomicMarkableReference;

final class Node {
    final String value;
    final AtomicMarkableReference<Node> next;

    Node(String value, Node successor) {
        this.value = value;
        this.next = new AtomicMarkableReference<Node>(
                successor, false);
    }
}

public final class MarkNodeDemo {
    public static void main(String[] args) {
        Node successor = new Node("B", null);
        Node current = new Node("A", successor);

        boolean[] markHolder = new boolean[1];
        Node observedNext = current.next.get(markHolder);
        boolean observedMark = markHolder[0];

        // Đánh dấu liên kết của node A là logically deleted.
        boolean deleted = current.next.compareAndSet(
                observedNext,
                observedNext,
                observedMark,
                true);

        System.out.println(deleted);
        System.out.println(current.next.isMarked());
    }
}
```

Ví dụ chỉ minh họa việc gắn mark vào liên kết. Một thuật toán linked list lock-free hoàn chỉnh còn phải xử lý việc predecessor bỏ qua node đã đánh dấu, nhiều thread cùng unlink, retry khi CAS thất bại và quản lý vòng đời node. Không thể coi hai dòng đánh dấu là toàn bộ thuật toán xóa an toàn.

## 15. Mark không phải version: giới hạn với ABA

Markable reference có một bit, vì vậy nó chỉ phân biệt hai trạng thái. Nếu mark chuyển false → true → false trong khi reference vẫn là A, một thread giữ snapshot `(A, false)` cũ có thể lại CAS thành công khi cặp hiện tại quay về `(A, false)`.

Tương tự, nếu giao thức thay reference A → B → A và đồng thời đưa mark trở lại giá trị ban đầu, cặp có thể lặp lại.

```text
Thread A: read (A, false) ---------------- CAS
Thread B:             (A,false)
                           |
                           v
                       (A,true)
                           |
                           v
                       (A,false)

Cặp quay lại trạng thái cũ:
CAS của A có thể thành công.
```

Vì vậy:

- MarkableReference hữu ích khi cần một cờ logical state.
- StampedReference phù hợp hơn khi cần phân biệt các generation liên tiếp.
- MarkableReference không phải cách thay thế đầy đủ cho version counter.
- Cả hai chỉ giúp phát hiện ABA nếu metadata được cập nhật theo giao thức không cho phép cặp cũ quay lại trong cửa sổ thao tác cần bảo vệ.

## 16. Đọc cặp state và kiểm tra mark trước khi xử lý

Một consumer có thể lấy cặp reference/mark bằng một thao tác:

```java
boolean[] markHolder = new boolean[1];
Node node = ref.get(markHolder);

if (node != null && !markHolder[0]) {
    process(node);
}
```

Tuy nhiên, sau khi đọc và trước khi xử lý, thread khác vẫn có thể đánh dấu hoặc thay reference. Snapshot chỉ nhất quán tại thời điểm đọc; nó không khóa object hay ngăn thay đổi sau đó.

Nếu việc xử lý chỉ được phép khi node vẫn chưa bị đánh dấu, cần một giao thức claim hoặc CAS chuyển state để giành quyền xử lý. Chỉ kiểm tra mark rồi gọi process không tạo ra quyền sở hữu độc quyền.

Ví dụ, một trạng thái có thể chuyển từ unclaimed sang claimed bằng CAS mark false → true. Nhưng ý nghĩa của mark phải được định nghĩa rõ: nếu mark có nghĩa deleted thì không thể đồng thời dùng nó làm claimed. Với nhiều trạng thái, dùng một state object/version riêng thay vì cố nhồi nhiều ý nghĩa vào một bit.

## 17. Memory visibility và công bố state

Hai lớp atomic reference cung cấp memory consistency effects theo hợp đồng của package atomic. Khi thread tạo object, khởi tạo state rồi công bố tham chiếu qua thao tác atomic, thread đọc qua atomic reference có thể nhìn thấy trạng thái được công bố theo quan hệ bộ nhớ tương ứng.

Ví dụ:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicStampedReference<Config> configRef =
        new AtomicStampedReference<Config>(
                new Config("https://old", 1000), 0);

// Writer
Config next = new Config("https://new", 1500);
configRef.set(next, 1);

// Reader
int[] stampHolder = new int[1];
Config observed = configRef.get(stampHolder);
int version = stampHolder[0];
```

Reader nhận một cặp reference/version nhất quán. Các field final của Config được khởi tạo trong constructor và object không bị sửa sau khi công bố.

Nếu object được tham chiếu tiếp tục bị mutate sau publication, stamp/mark không tự đồng bộ các field đó. Hãy dùng immutable state hoặc đồng bộ riêng cho mutable data.

## 18. So sánh AtomicReference, StampedReference và MarkableReference

| Cơ chế | Metadata | CAS kiểm tra | Mục tiêu điển hình |
|---|---|---|---|
| `AtomicReference<V>` | Không có | Reference identity | Thay một tham chiếu có điều kiện |
| `AtomicStampedReference<V>` | `int stamp` | Reference identity + stamp | Theo dõi generation/version, giảm ABA |
| `AtomicMarkableReference<V>` | `boolean mark` | Reference identity + mark | Cờ trạng thái, logical deletion |

Chọn theo ý nghĩa nghiệp vụ:

- Chỉ cần thay reference nếu nó chưa đổi: AtomicReference.
- Cần phát hiện một hoặc nhiều lần chuyển generation: AtomicStampedReference.
- Chỉ cần một bit đánh dấu trạng thái: AtomicMarkableReference.
- Cần nhiều trường trạng thái hoặc transition phức tạp: cân nhắc immutable state object với AtomicReference hoặc lock.

Đừng dùng stamp cho mọi trường hợp. Metadata bổ sung làm giao thức phức tạp hơn và đòi hỏi mọi writer cập nhật đúng quy tắc.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đọc reference và stamp bằng hai getter riêng | Có thể ghép hai version khác nhau | Dùng get(stampHolder) |
| Đọc reference và mark bằng hai getter riêng | Có thể quan sát cặp không đồng nhất | Dùng get(markHolder) |
| Nghĩ stamp tự tăng | Các lần cập nhật có thể giữ nguyên version | Tự định nghĩa và cập nhật stamp nhất quán |
| Tái sử dụng stamp cũ | ABA vẫn có thể xảy ra | Tăng generation mỗi transition cần phân biệt |
| Bỏ qua int wrap-around | Version có thể quay về giá trị cũ | Phân tích tốc độ cập nhật và cửa sổ CAS |
| Dùng mark như version counter | false → true → false có thể lặp cặp state | Dùng stamped reference khi cần generation |
| Nghĩ mark tự xóa node khỏi linked list | Node vẫn còn trong cấu trúc vật lý | Thực hiện logical deletion và physical unlink theo thuật toán |
| Chỉ đọc mark rồi xử lý | Thread khác có thể đổi state sau lần đọc | Dùng CAS claim hoặc giao thức đồng bộ |
| Dùng attemptStamp/attemptMark khi cần xác nhận metadata cũ | Chỉ reference được kiểm tra | Dùng compareAndSet để kiểm tra cả cặp |
| Nghĩ atomic reference làm object thread-safe | Mutable fields vẫn có data race | Immutable object hoặc đồng bộ riêng |
| Nhiều writer cập nhật metadata không cùng quy tắc | Stamp/mark mất ý nghĩa | Chuẩn hóa mọi đường transition |

## 20. Bài thực hành

**Bối cảnh:** Một cấu trúc dữ liệu đồng thời giữ tham chiếu tới phiên bản cấu hình hoặc node. Thread có thể thay state trong khi thread khác đang chuẩn bị CAS.

### Bài A — Phát hiện ABA bằng stamp

1. Tạo một object A và B.
2. Đặt AtomicStampedReference ở (A, 0).
3. Thread quan sát đọc cả reference và stamp.
4. Mô phỏng A → B → A với stamp tăng mỗi lần.
5. Dùng expected pair cũ để CAS và xác minh thất bại.

### Bài B — Mark cho logical deletion

1. Tạo node có AtomicMarkableReference tới successor.
2. Đọc cặp reference/mark bằng get(boolean[]).
3. CAS mark false → true mà giữ nguyên reference.
4. Cho hai thread cùng thử đánh dấu; chỉ một thread có thể chuyển từ false sang true.
5. Phân biệt logical deletion với physical unlink.

### Bài C — So sánh attempt và compare

1. Thử attemptStamp với expected reference.
2. Cho thread khác đổi stamp trước thao tác.
3. Quan sát attemptStamp không xác nhận stamp cũ.
4. Lặp lại bằng compareAndSet với expected stamp.
5. Giải thích khi nào cần xác nhận toàn bộ cặp state.

### Bài D — Giới hạn mark một bit

1. Đọc cặp (A, false).
2. Thay mark false → true → false.
3. Thử CAS với expected pair ban đầu.
4. Giải thích vì sao cặp có thể lặp lại.
5. Thay markable reference bằng stamped reference và tăng generation.

### Bài E — Thiết kế protocol

Chọn một use case như session state, node deletion hoặc cấu hình runtime. Xác định:

- Reference đại diện cho object nào.
- Stamp hoặc mark có ý nghĩa gì.
- Mọi transition nào phải cập nhật metadata.
- Cách xử lý CAS thất bại.
- Điều gì ngăn cặp state cũ quay lại trong khoảng thao tác.
- Ai chịu trách nhiệm cleanup resource hoặc unlink node.

**Tiêu chí hoàn thành:** giải thích đúng CAS trên cặp reference/metadata, đọc cặp nhất quán, phân biệt stamp với mark, nhận diện giới hạn ABA và thiết kế được giao thức cập nhật metadata nhất quán.

## 21. Ghi nhớ trọng tâm

- AtomicStampedReference lưu cặp (reference, int stamp); CAS kiểm tra cả reference identity và stamp.
- AtomicMarkableReference lưu cặp (reference, boolean mark); CAS kiểm tra cả reference identity và mark.
- Dùng get(int[]) hoặc get(boolean[]) để đọc cặp trạng thái trong một thao tác; không ghép hai getter riêng khi cần snapshot nhất quán.
- Stamp là version do ứng dụng quản lý; nó không tự tăng và có giới hạn wrap-around của int.
- Mark là một bit trạng thái, không phải generation counter; false → true → false có thể tạo lại cặp cũ.
- StampedReference phù hợp khi cần phân biệt các lần chuyển generation; MarkableReference phù hợp với cờ logical state như đánh dấu node.
- attemptStamp và attemptMark chỉ xác nhận expected reference; dùng compareAndSet khi cần kiểm tra cả metadata cũ.
- Metadata chỉ giúp phát hiện ABA khi mọi đường cập nhật tuân thủ cùng quy tắc và cặp state cũ không quay lại trong cửa sổ CAS.
- Atomic reference không khóa object được tham chiếu; immutable state giúp đơn giản hóa visibility và reasoning.
- Marking một node không đồng nghĩa đã unlink node khỏi cấu trúc; thuật toán phải hoàn thành các bước cấu trúc và cleanup cần thiết.
- Khi chỉ cần cập nhật một tham chiếu, AtomicReference đơn giản hơn; chỉ thêm stamp/mark khi semantics nghiệp vụ thực sự cần metadata.

### Tài liệu tham khảo chuẩn

- [Java SE API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html)
- [Java SE API — AtomicMarkableReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicMarkableReference.html)
- [Java SE API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [Java SE API — java.util.concurrent.atomic package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
