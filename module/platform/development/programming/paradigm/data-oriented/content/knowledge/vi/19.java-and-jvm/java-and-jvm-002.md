# Record pattern và switch theo kiểu trong mô hình nhiều biến thể

Một ứng dụng thường nhận dữ liệu thuộc **nhiều biến thể có cấu trúc khác nhau**: lệnh tạo thực thể cần vị trí ban đầu, lệnh di chuyển cần tọa độ đích, lệnh gây sát thương cần lượng sát thương, còn lệnh xóa chỉ cần ID. Nếu dùng một đối tượng chứa tất cả trường tùy chọn hoặc một `Map<String, Object>`, mã xử lý phải liên tục hỏi trường nào có mặt, ép kiểu và kiểm tra những tổ hợp trạng thái không hợp lệ.

Java hiện đại cung cấp ba công cụ bổ sung nhau: **record** mô tả một sản phẩm dữ liệu có tên trường rõ ràng; **sealed interface/class** giới hạn tập biến thể hợp lệ; **record pattern** và **pattern matching for switch** giúp phân rã và chọn cách xử lý theo kiểu của biến thể. Những công cụ ấy hữu ích trong **Data Oriented Programming (DOP)** vì tạo ra hợp đồng dữ liệu tường minh và cho phép tách phép xử lý khỏi cấu trúc lưu dữ liệu.

Bài thuộc chương **Java và JVM** của module **DATA_ORIENTED_PROGRAMMING**. Theo định hướng module, chúng ta cân nhắc sự rõ nghĩa của dữ liệu, hạn chế mutation và tách xử lý khỏi mô hình cùng những vấn đề về bố trí bộ nhớ, locality, ECS, xử lý theo lô và SIMD. Điều quan trọng: **record pattern và switch theo kiểu hỗ trợ thiết kế dữ liệu logic, nhưng không tự tối ưu bố trí vật lý trong RAM hoặc tự tạo SIMD**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa dữ liệu nhiều biến thể bằng **sealed hierarchy kết hợp record** thay vì nhiều trường `null` không liên quan.
2. Phân biệt **type pattern** và **record pattern**, đọc được cú pháp phân rã lồng nhau.
3. Viết `switch` theo kiểu với các nhánh `case` có dữ liệu được gán kiểu rõ ràng, không cần ép kiểu thủ công.
4. Giải thích **tính đầy đủ (exhaustiveness)**, **dominance**, `when` guard, phạm vi biến pattern và hành vi với `null`.
5. Viết mã mẫu Java 21 kiểm tra bất biến ở constructor và xử lý dữ liệu qua một hàm tách biệt.
6. Biết cách chọn giữa `sealed record`, `enum`, polymorphism, visitor, DTO thông thường và bảng dữ liệu theo cột.
7. Tránh nhầm **bất biến ở mức tham chiếu** với bất biến sâu, hoặc cho rằng mã có pattern matching mặc nhiên chạy nhanh.
8. Kiểm thử các biến thể, dữ liệu sai và đánh đổi về hiệu năng khi xử lý hàng triệu bản ghi trên JVM.

## 2. Phiên bản Java: điểm mốc cần xác định trước

Các ví dụ chính trong bài nhắm tới **Java 21**, nơi những tính năng liên quan dưới đây đã là tính năng chính thức, không cần bật preview:

| Tính năng | Mốc Java chính thức | Vai trò trong bài |
| --- | --- | --- |
| `record` | **Java 16** (JEP 395) | Định nghĩa bản ghi dữ liệu với các component có tên. |
| `sealed class/interface` | **Java 17** (JEP 409) | Giới hạn những kiểu được phép kế thừa/triển khai trực tiếp. |
| **Record patterns** | **Java 21** (JEP 440) | Phân rã record thành các giá trị thành phần. |
| **Pattern matching for switch** | **Java 21** (JEP 441) | Chọn nhánh theo kiểu và gán biến pattern, hỗ trợ guard và xử lý `null` có chủ đích. |

Những tính năng này đã trải qua các phiên bản preview trước khi trở thành chính thức. Mã được viết bằng cú pháp Java 21 **không mặc nhiên biên dịch trên Java 17** chỉ vì `record` và `sealed` đã tồn tại ở Java 17.

Để chạy ví dụ đầy đủ, dùng **JDK 21 hoặc mới hơn có hỗ trợ mức ngôn ngữ Java 21**. Với JDK 21:

~~~bash
java --version
javac --version
javac --release 21 VariantDemo.java
java VariantDemo
~~~

Chạy `javac` trên một JDK cũ hơn 21 sẽ không thể chọn `--release 21`. Đối với Gradle/Maven hoặc IDE, cần cấu hình source level/toolchain phù hợp. Bài không dựa trên các tính năng chỉ có ở những bản Java sau 21, chẳng hạn một số cú pháp unnamed pattern mới hơn.

## 3. Bài toán: dữ liệu có nhiều hình dạng hợp lệ

Giả sử hệ mô phỏng nhận bốn lệnh:

- **Spawn:** tạo một thực thể ở vị trí ban đầu, với lượng máu ban đầu.
- **Move:** đặt vị trí đích cho một thực thể.
- **Damage:** áp dụng một lượng sát thương lên thực thể.
- **Despawn:** xóa thực thể khỏi world.

Các lệnh có chung **một khái niệm “Command”**, nhưng dữ liệu cần thiết khác nhau:

| Biến thể | Dữ liệu bắt buộc | Dữ liệu không áp dụng |
| --- | --- | --- |
| Spawn | `entityId`, `position`, `initialHealth` | Lượng sát thương. |
| Move | `entityId`, `destination` | Máu ban đầu và lượng sát thương. |
| Damage | `entityId`, `amount` | Tọa độ. |
| Despawn | `entityId` | Tọa độ, máu ban đầu, sát thương. |

Một cách mô hình hóa thiếu chặt chẽ là:

~~~java
// Ví dụ phản diện: nhiều trạng thái không có nghĩa.
record LooseCommand(
    String kind,
    long entityId,
    Double x,
    Double y,
    Integer initialHealth,
    Integer damage
) {}
~~~

Với cấu trúc này, chương trình có thể tạo `kind="DAMAGE"` nhưng `damage=null`, hoặc `kind="DESPAWN"` nhưng lại có tọa độ. Các trường tùy chọn không diễn đạt được những **tổ hợp bắt buộc**; xử lý phải tự phát hiện lỗi ở nhiều nơi.

Thay vào đó, một mô hình nhiều biến thể nên làm rõ:

1. **Có những biến thể nào?**
2. **Mỗi biến thể mang những trường bắt buộc nào?**
3. **Bất biến của từng biến thể được kiểm tra ở đâu?**
4. **Một phép xử lý biết phải làm gì với từng biến thể bằng cách nào?**

## 4. Record: mô tả dữ liệu theo thành phần

Ví dụ đơn giản:

~~~java
record Position(double x, double y) {}
~~~

Record khai báo hai **record components** `x` và `y`. Java tự cung cấp constructor chuẩn, accessor `x()`/`y()`, `equals`, `hashCode` và `toString` phù hợp với các component. Không cần tự viết getter `getX()` hay setter cho mô hình giá trị đơn giản.

~~~java
Position p = new Position(3.0, 4.0);
System.out.println(p.x());             // 3.0
System.out.println(p.y());             // 4.0
System.out.println(p);                 // Position[x=3.0, y=4.0]
System.out.println(p.equals(
    new Position(3.0, 4.0)));          // true
~~~

Một record là một **lớp final** theo nghĩa thông thường và có các field thành phần `private final`; nó **không có setter** cho các component. Nhưng điều đó chưa chứng minh mọi đối tượng được tham chiếu bên trong đều bất biến.

### 4.1. Kiểm tra hợp đồng bằng compact constructor

~~~java
record Position(double x, double y) {
    Position {
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException(
                "Tọa độ phải hữu hạn"
            );
        }
    }
}
~~~

Đây là **compact canonical constructor**: không khai báo lại danh sách tham số; Java tự gán các tham số vào component fields sau khi thân constructor thực hiện xong. Ví dụ cấm tọa độ `NaN` và `Infinity` ngay tại điểm tạo giá trị.

Record cũng có thể có phương thức hoặc constructor bổ sung, nhưng nên tránh biến nó thành một object chứa quá nhiều hành vi không liên quan nếu mục tiêu là dùng record làm **hợp đồng dữ liệu**.

### 4.2. Record không mặc nhiên bất biến sâu

~~~java
record Tags(java.util.List<String> names) {}

java.util.List<String> mutable =
    new java.util.ArrayList<>(java.util.List.of("new"));
Tags tags = new Tags(mutable);
mutable.add("updated");
System.out.println(tags.names()); // [new, updated]
~~~

Trường `names` của record không thể được gán sang một list khác sau khi xây dựng, nhưng **đối tượng list mà nó trỏ tới vẫn có thể thay đổi**. Để có snapshot ổn định:

~~~java
record SafeTags(java.util.List<String> names) {
    SafeTags {
        names = java.util.List.copyOf(
            java.util.Objects.requireNonNull(names)
        );
    }
}
~~~

`List.copyOf` tạo một danh sách không cho sửa cấu trúc qua API list và từ chối phần tử `null`, nhưng **không sao chép sâu** các object có thể thay đổi bên trong. Với mảng, cần cân nhắc copy lúc nhận và lúc trả, vì Java array là mutable; `List.copyOf` chỉ là ví dụ cho list.

## 5. Sealed hierarchy: giới hạn tập biến thể

Một `sealed interface` định nghĩa những kiểu nào được phép triển khai trực tiếp:

~~~java
sealed interface Command
    permits Spawn, Move, Damage, Despawn {}

record Spawn(long entityId, Position at, int initialHealth)
    implements Command {}

record Move(long entityId, Position destination)
    implements Command {}

record Damage(long entityId, int amount)
    implements Command {}

record Despawn(long entityId)
    implements Command {}
~~~

Mỗi record là một kiểu dữ liệu riêng và là một biến thể hợp lệ của `Command`. Vì record là final, chúng thỏa yêu cầu phân loại của các kiểu con trực tiếp trong sealed hierarchy. Trong một hierarchy khác, kiểu con có thể là `final`, `sealed` hoặc `non-sealed` với những quy tắc Java tương ứng.

**Lưu ý phạm vi `permits`:** sealed giới hạn **kiểu con trực tiếp**. Nếu cho phép một kiểu con `non-sealed`, tập kiểu hậu duệ thực tế có thể mở rộng; không còn đồng nghĩa rằng mọi giá trị đều chỉ thuộc một vài lớp final như ví dụ.

### Dưới góc nhìn mô hình dữ liệu

Record là một kiểu **product**: một giá trị Spawn gồm đồng thời ID, vị trí và máu ban đầu.

Sealed hierarchy là một kiểu **sum/choice**: một Command phải mang hình dạng của **một trong những biến thể** hợp lệ.

~~~text
Command
  ├── Spawn(entityId, Position, initialHealth)
  ├── Move(entityId, Position)
  ├── Damage(entityId, amount)
  └── Despawn(entityId)

Position = (x, y)
~~~

Kết hợp hai cấu trúc này giúp **mô tả rõ trạng thái có thể biểu diễn**. Nó không tự bảo đảm tất cả giá trị đều hợp lệ — ví dụ `new Damage(-1, -20)` vẫn cần constructor kiểm tra, nếu miền không cho phép số âm.

## 6. Pattern theo kiểu: chọn biến thể mà không ép kiểu thủ công

Trong mã truyền thống, ta thường thấy:

~~~java
static String describeOld(Command command) {
    if (command instanceof Spawn) {
        Spawn spawn = (Spawn) command;
        return "Spawn " + spawn.entityId();
    }
    if (command instanceof Move) {
        Move move = (Move) command;
        return "Move " + move.entityId();
    }
    if (command instanceof Damage) {
        Damage damage = (Damage) command;
        return "Damage " + damage.amount();
    }
    if (command instanceof Despawn) {
        Despawn despawn = (Despawn) command;
        return "Despawn " + despawn.entityId();
    }
    throw new IllegalStateException("Command không hỗ trợ");
}
~~~

Pattern matching rút gọn việc kiểm tra và ép kiểu:

~~~java
static String describeByType(Command command) {
    return switch (command) {
        case Spawn spawn ->
            "Spawn " + spawn.entityId();
        case Move move ->
            "Move " + move.entityId();
        case Damage damage ->
            "Damage " + damage.amount();
        case Despawn despawn ->
            "Despawn " + despawn.entityId();
    };
}
~~~

Ở nhánh `case Spawn spawn`, biến `spawn` đã có kiểu `Spawn`. Không phải cast từ `Command` sang `Spawn` lần nữa.

**Lợi thế quan trọng không chỉ là cú pháp ngắn:** vì `Command` là sealed và bốn kiểu con là final, compiler có thể kiểm tra `switch` đã bao phủ tập biến thể đã biết hay chưa.

## 7. Record pattern: phân rã giá trị thành component

**Type pattern** lấy toàn bộ object:

~~~java
if (command instanceof Move move) {
    System.out.println(move.destination().x());
}
~~~

**Record pattern** có thể lấy trực tiếp các thành phần của record:

~~~java
if (command instanceof Move(long id, Position destination)) {
    System.out.println(id);
    System.out.println(destination.x());
}
~~~

Ở đây:

- `Move(...)` kiểm tra giá trị có dạng record `Move` và phân rã hai thành phần.
- `long id` và `Position destination` là các pattern thành phần được gán tên.
- Các biến chỉ được dùng ở vùng mà compiler biết phép khớp đã thành công.

### 7.1. Record pattern lồng nhau

`Position` bản thân cũng là record, nên có thể phân rã tiếp:

~~~java
if (command instanceof
        Move(long id, Position(double x, double y))) {
    System.out.println(
        "Entity " + id + " đến (" + x + ", " + y + ")"
    );
}
~~~

Đây là một **nested record pattern**: `Move` chứa `Position`, và `Position` chứa hai số `double`.

### 7.2. `var` trong record pattern

Khi kiểu đã suy ra rõ từ thành phần record:

~~~java
if (command instanceof Move(var id, var destination)) {
    // id có kiểu long; destination có kiểu Position.
    System.out.println(destination.y());
}
~~~

Dùng `var` giúp giảm việc lặp tên kiểu, nhưng **không làm biến mất hợp đồng kiểu**. Khi bài học hoặc code review cần làm nổi bật đơn vị và kiểu số, viết `long` hay `Position` tường minh có thể dễ hiểu hơn.

### 7.3. Cần phân biệt phân rã với tạo bản sao

Record pattern **đọc các component** để gán vào biến tương ứng; nó **không tự sao chép sâu** các object. Nếu component là mutable list, pattern có thể cho bạn một tham chiếu đến list đó. Vì vậy cần bảo vệ ownership ở constructor hoặc ranh giới dữ liệu, không trông cậy record pattern sẽ làm dữ liệu bất biến.

## 8. Pattern matching for switch: một bước xử lý theo biến thể

Giả sử cần xuất một dòng mô tả cho log có cấu trúc:

~~~java
static String describe(Command command) {
    return switch (command) {
        case Spawn(long id, Position p, int health) ->
            "spawn id=" + id + " at=" + p + " hp=" + health;

        case Move(long id, Position destination) ->
            "move id=" + id + " to=" + destination;

        case Damage(long id, int amount) ->
            "damage id=" + id + " amount=" + amount;

        case Despawn(long id) ->
            "despawn id=" + id;
    };
}
~~~

Mỗi nhánh có **hình dạng dữ liệu** tương ứng với record. Không cần chuyển `Command` sang `Map<String,Object>` rồi lấy `"kind"` và cast các trường.

### Switch expression và switch statement

`switch` **expression** trả về giá trị và phải đầy đủ đối với những giá trị có thể được xử lý:

~~~java
String label = switch (command) {
    case Spawn s -> "spawn";
    case Move m -> "move";
    case Damage d -> "damage";
    case Despawn d -> "despawn";
};
~~~

`switch` **statement** thường dùng khi mục tiêu là điều khiển các tác động:

~~~java
switch (command) {
    case Spawn s ->
        System.out.println("Tạo " + s.entityId());
    case Move m ->
        System.out.println("Di chuyển " + m.entityId());
    case Damage d ->
        System.out.println("Gây sát thương " + d.entityId());
    case Despawn d ->
        System.out.println("Xóa " + d.entityId());
}
~~~

Với pattern switch thuộc nhóm **enhanced switch** của Java hiện đại, compiler áp dụng các yêu cầu về tính đầy đủ thích hợp; không nên giả định rằng chỉ `switch expression` mới đáng quan tâm về exhaustiveness. `switch expression` thường thuận lợi hơn nếu ta muốn tách **tính toán một giá trị** khỏi **áp dụng side effect**.

## 9. Tính đầy đủ: sealed hierarchy tạo lợi ích gì?

Với `Command permits Spawn, Move, Damage, Despawn`, compiler biết toàn bộ những kiểu con trực tiếp được phép trong mô hình này. Một `switch` có case bao phủ bốn kiểu có thể là **exhaustive** mà không cần `default`.

~~~java
static String category(Command command) {
    return switch (command) {
        case Spawn s -> "lifecycle";
        case Move m -> "movement";
        case Damage d -> "combat";
        case Despawn d -> "lifecycle";
    };
}
~~~

Nếu sau đó thêm biến thể mới:

~~~java
record Heal(long entityId, int amount)
    implements Command {}
~~~

thì phải cập nhật khai báo `permits`. Khi biên dịch lại code `switch`, compiler có thể báo **chưa xử lý đủ biến thể**, buộc người viết xác định hành vi cho `Heal` thay vì âm thầm cho nó đi vào nhánh mặc định.

### Vì sao không nên thêm `default` chỉ để hết lỗi?

~~~java
// Dễ che khuất việc thêm biến thể mới:
return switch (command) {
    case Spawn s -> "spawn";
    case Move m -> "move";
    default -> "other";
};
~~~

Đoạn code có thể hợp lệ, nhưng khi thêm `Heal` hoặc `Damage`, giá trị mới dễ rơi vào `"other"` mà không khiến người phát triển suy nghĩ về nghiệp vụ. **Không có `default`** là một lợi thế trong mô hình sealed đóng, nếu mọi biến thể được thiết kế để có xử lý riêng.

Tuy nhiên, **`default` vẫn cần thiết** trong các bài toán thực sự mở hoặc có chính sách fallback có nghĩa: ví dụ nhận kiểu không biết từ một thư viện bên ngoài và cần ghi nhận sự kiện không được hỗ trợ. Quyết định phải căn cứ vào hợp đồng.

### Giới hạn cần nhớ

Compiler kiểm tra theo **kiểu Java có thể thấy lúc biên dịch**, không chứng minh rằng mọi dữ liệu đến từ mạng đã đúng schema. Thay đổi sealed hierarchy giữa lúc biên dịch và lúc chạy có thể gây lỗi tương thích nhị phân nếu code cũ gặp biến thể mới mà nó không biết; không dùng tính đầy đủ lúc biên dịch để thay cho versioning/deployment có kiểm soát.

## 10. Record pattern lồng nhau và vấn đề `null`

Xét một lệnh di chuyển:

~~~java
record Move(long entityId, Position destination)
    implements Command {}
~~~

Record pattern lồng:

~~~java
if (command instanceof
        Move(long id, Position(double x, double y))) {
    System.out.println(x + y);
}
~~~

Nếu `destination` là `null`, pattern `Position(double x,double y)` **không khớp**. Nó không tự diễn giải `null` thành tọa độ mặc định, cũng không cho phép bạn bỏ qua kiểm tra dữ liệu.

Một cách an toàn là **cấm null ở constructor**:

~~~java
record Move(long entityId, Position destination)
    implements Command {

    Move {
        if (entityId <= 0) {
            throw new IllegalArgumentException("ID phải dương");
        }
        java.util.Objects.requireNonNull(
            destination, "destination"
        );
    }
}
~~~

Nếu dữ liệu null **có ý nghĩa hợp lệ** trong miền, hãy biểu diễn nó bằng một biến thể/loại dữ liệu có nghĩa thay vì ngầm định pattern lồng đã phủ hết. Chẳng hạn, `ClearDestination` có thể là một lệnh riêng nếu “xóa đích di chuyển” là thao tác nghiệp vụ có thật.

### Một cạm bẫy về exhaustiveness

Giả sử chỉ viết một nhánh phân rã lồng nhau cho `Move` trong `switch`. Với một mô hình không cấm null, nhánh này có thể **không phủ mọi giá trị Move**, vì `destination` có thể là `null`.

Một nhánh theo kiểu `case Move move -> ...` rộng hơn nhánh `case Move(long id, Position(...))`. Nếu cần cả hai, đặt nhánh **cụ thể trước, tổng quát sau**, hoặc cấm giá trị null ở ranh giới tạo record rồi dùng nhánh tổng quát để xử lý rõ dữ liệu không phù hợp.

## 11. `switch` và selector `null`

Với pattern switch trong Java 21, có thể viết một nhánh `case null` tường minh:

~~~java
static String describeNullable(Command command) {
    return switch (command) {
        case null -> "không có lệnh";
        case Spawn s -> "spawn";
        case Move m -> "move";
        case Damage d -> "damage";
        case Despawn d -> "despawn";
    };
}
~~~

Nếu **không có nhánh xử lý null phù hợp**, `switch` trên một giá trị selector bằng `null` thường ném `NullPointerException`. Việc xử lý tất cả biến thể sealed **không có nghĩa** đã tự xử lý null.

**Đừng thêm `case null` chỉ vì muốn tránh exception.** Nếu hợp đồng yêu cầu một lệnh luôn có mặt, có thể chọn:

~~~java
java.util.Objects.requireNonNull(command, "command");
~~~

ở đầu hàm, rồi dùng `switch` exhaustive cho các giá trị không null. Nếu null có nghĩa “không gửi lệnh”, việc cho nó một nhánh riêng là hợp lý. Quan trọng là **trường hợp null phải có ý nghĩa được công bố**, không phải lỗi bị che giấu.

### `default` cũng không tự có nghĩa “đã xử lý null”

Đừng cho rằng chỉ có `default` thì chắc chắn sẽ xử lý selector `null` theo cách mong đợi. Nếu muốn định nghĩa hành vi null, nên viết `case null` rõ ràng hoặc kiểm tra null trước `switch`.

## 12. Guard `when`: điều kiện trên giá trị đã phân rã

Pattern cho biết biến thể và trích các trường; **guard** quyết định dựa trên giá trị của chúng.

~~~java
static String damageLevel(Command command) {
    return switch (command) {
        case Damage(long id, int amount) when amount >= 100 ->
            "large damage to " + id;
        case Damage(long id, int amount) ->
            "ordinary damage to " + id;
        case Spawn s -> "not damage";
        case Move m -> "not damage";
        case Despawn d -> "not damage";
    };
}
~~~

Nhánh đầu chỉ nhận `Damage` có `amount >= 100`, nhánh thứ hai nhận những `Damage` còn lại.

**Guard phải đứng sau pattern bằng `when`**, không dùng cú pháp `case Damage d && d.amount() > 0` của các biến thể preview cũ.

### Guard không thay thế hợp đồng constructor

Nếu miền quy định `Damage.amount > 0`, hãy kiểm tra điều đó **khi tạo Damage**, không chỉ trong một nhánh hiển thị. Nếu không, một phần khác của ứng dụng vẫn có thể nhận `Damage(-10)` và ghi dữ liệu sai.

Guard phù hợp để chọn **cách xử lý khác nhau với những giá trị vốn đã hợp lệ**, ví dụ mức sát thương lớn/nhỏ, ngưỡng hiển thị hoặc chính sách ưu tiên.

### Thứ tự các case có ý nghĩa

~~~java
return switch (command) {
    case Damage(long id, int amount) when amount >= 100 ->
        "large";
    case Damage d -> "ordinary";
    case Spawn s -> "spawn";
    case Move m -> "move";
    case Despawn d -> "despawn";
};
~~~

Nếu đặt `case Damage d` **trước** nhánh Damage có guard, nhánh tổng quát có thể bao trùm nhánh cụ thể và compiler báo lỗi dominance.

## 13. Dominance: không được để case rộng che case hẹp

Với pattern switch, Java kiểm tra những trường hợp một case **luôn khớp trước** một case phía sau, khiến case sau không thể được chọn.

~~~java
// Lỗi biên dịch về dominance:
static String broken(Command command) {
    return switch (command) {
        case Command any -> "all commands";
        case Move m -> "move";
        default -> "other";
    };
}
~~~

`case Command any` đã khớp mọi Command không null; `case Move m` phía sau không còn đường thực thi.

Sắp thứ tự hợp lý là **cụ thể trước, tổng quát sau**:

~~~java
static String withFallback(Command command) {
    return switch (command) {
        case Move m -> "move";
        case Command any -> "other command";
    };
}
~~~

Trong ví dụ, `case Command any` phủ các biến thể còn lại của `Command`. Selector `null` vẫn cần quy tắc riêng nếu được phép truyền vào.

### Type pattern khác guard

`case Move m` ràng buộc **kiểu runtime**. `case Move m when m.entityId() > 100` thêm **điều kiện giá trị**. Hai nguyên nhân rẽ nhánh khác nhau; khi tối ưu, cần xem tần suất biến thể và phân bố giá trị.

Không cố gắng xóa mọi case để “có một switch nhanh nhất”. Pattern matching ưu tiên **độ rõ nghĩa và kiểm tra ở mức biên dịch**. Nếu thật sự có bottleneck, xem phần đánh đổi về layout và batching phía sau.

## 14. Phạm vi biến pattern và tính chắc chắn của phép khớp

Biến được khai báo trong pattern có phạm vi theo **luồng điều khiển nơi compiler biết pattern khớp**.

~~~java
if (command instanceof Damage(long id, int amount)) {
    System.out.println(id + ": " + amount);
}
// id và amount không được dùng ở đây.
~~~

Trong một `case`:

~~~java
String summary = switch (command) {
    case Move(long id, Position p) ->
        "Move " + id + " to " + p;
    case Spawn s -> "Spawn " + s.entityId();
    case Damage d -> "Damage " + d.entityId();
    case Despawn d -> "Despawn " + d.entityId();
};
~~~

Biến `id` và `p` của nhánh Move không phải biến dùng chung ở nhánh Damage. Điều này hạn chế các cast và truy cập thuộc tính sai biến thể.

**Đổi tên biến pattern không làm thay đổi cấu trúc record.** Thứ tự pattern con phải đúng với **thứ tự khai báo record components**, không phải với tên của biến trong mẫu.

Ví dụ `record Move(long entityId, Position destination)` cần pattern đầu cho ID rồi pattern thứ hai cho Position. Không thể đảo thứ tự cho đẹp mà vẫn mong compiler tự đoán bằng tên biến.

## 15. Ví dụ Java 21 hoàn chỉnh: mô hình lệnh có hợp đồng

Ví dụ dưới đây là **một chương trình tự chứa**. Lưu thành `VariantDemo.java` rồi biên dịch/chạy bằng JDK 21. Các type được đặt lồng trong một lớp để tránh tạo nhiều tệp. Chúng minh họa:

- Sealed hierarchy gồm bốn biến thể.
- Record với compact constructor kiểm tra dữ liệu.
- `switch` theo kiểu **không dùng default**.
- Record pattern và nested record pattern.
- Guard `when`.
- Kết quả đầu ra chỉ đọc, không sửa trạng thái world.

~~~java
import java.util.List;
import java.util.Objects;

public final class VariantDemo {
    sealed interface Command
            permits Spawn, Move, Damage, Despawn {}

    record Position(double x, double y) {
        Position {
            if (!Double.isFinite(x) || !Double.isFinite(y)) {
                throw new IllegalArgumentException(
                    "Position phải hữu hạn"
                );
            }
        }
    }

    record Spawn(
            long entityId,
            Position position,
            int initialHealth
    ) implements Command {
        Spawn {
            checkEntityId(entityId);
            Objects.requireNonNull(position, "position");
            if (initialHealth < 0) {
                throw new IllegalArgumentException(
                    "initialHealth không được âm"
                );
            }
        }
    }

    record Move(long entityId, Position destination)
            implements Command {
        Move {
            checkEntityId(entityId);
            Objects.requireNonNull(
                destination, "destination"
            );
        }
    }

    record Damage(long entityId, int amount)
            implements Command {
        Damage {
            checkEntityId(entityId);
            if (amount <= 0) {
                throw new IllegalArgumentException(
                    "amount phải dương"
                );
            }
        }
    }

    record Despawn(long entityId) implements Command {
        Despawn {
            checkEntityId(entityId);
        }
    }

    static void checkEntityId(long id) {
        if (id <= 0) {
            throw new IllegalArgumentException(
                "entityId phải dương"
            );
        }
    }

    static String label(Command command) {
        Objects.requireNonNull(command, "command");
        return switch (command) {
            case Spawn spawn ->
                "spawn:" + spawn.entityId();
            case Move move ->
                "move:" + move.entityId();
            case Damage damage ->
                "damage:" + damage.entityId();
            case Despawn despawn ->
                "despawn:" + despawn.entityId();
        };
    }

    // Record pattern gồm cả bản ghi lồng nhau.
    static String destination(Command command) {
        Objects.requireNonNull(command, "command");
        if (command instanceof
                Move(long id, Position(double x, double y))) {
            return id + " -> (" + x + ", " + y + ")";
        }
        return "không phải lệnh Move";
    }

    static String severity(Command command) {
        Objects.requireNonNull(command, "command");
        return switch (command) {
            case Damage(long id, int amount)
                    when amount >= 100 ->
                "large damage:" + id;
            case Damage(long id, int amount) ->
                "damage:" + id + ":" + amount;
            case Spawn s -> "no damage";
            case Move m -> "no damage";
            case Despawn d -> "no damage";
        };
    }

    public static void main(String[] args) {
        List<Command> commands = List.of(
            new Spawn(7, new Position(1.0, 2.0), 100),
            new Move(7, new Position(3.0, 4.0)),
            new Damage(7, 20),
            new Despawn(7)
        );

        for (Command command : commands) {
            System.out.println(label(command));
        }
        System.out.println(destination(commands.get(1)));
        System.out.println(severity(
            new Damage(7, 120)
        ));

        // Hợp đồng: Position luôn có số hữu hạn.
        try {
            new Position(Double.NaN, 1.0);
            throw new AssertionError("Phải từ chối NaN");
        } catch (IllegalArgumentException expected) {
            System.out.println("Rejected invalid Position");
        }
    }
}
~~~

**Kết quả minh họa:**

~~~text
spawn:7
move:7
damage:7
despawn:7
7 -> (3.0, 4.0)
large damage:7
Rejected invalid Position
~~~

Chương trình trên **mô tả** các lệnh, chưa áp dụng chúng lên một world có trạng thái. Đó là chủ ý: việc **giải mã/hợp lệ hóa một command**, **phân loại command** và **commit thay đổi vào world** nên có các ranh giới trách nhiệm riêng.

## 16. Từ dữ liệu command đến các phép biến đổi độc lập

Trong DOP, việc có một sealed hierarchy không có nghĩa phải nhét mọi nghiệp vụ vào phương thức của từng record. Ta có thể tổ chức:

~~~mermaid
flowchart LR
    A["Input ngoài: JSON / event"] --> B["Decode + validate"]
    B --> C["Sealed Command records"]
    C --> D{"Pattern switch / dispatch"}
    D --> E["Spawn handling"]
    D --> F["Move handling"]
    D --> G["Damage handling"]
    D --> H["Despawn handling"]
    E --> I["Validated changes"]
    F --> I
    G --> I
    H --> I
    I --> J["World commit có quyền ghi"]
    J --> K["Snapshot / output"]
~~~

**Ranh giới đầu vào:** parser nhận dữ liệu không tin cậy, kiểm tra schema và kiểu, rồi tạo `Spawn`, `Move`, `Damage` hoặc `Despawn` hợp lệ. Không nên cast thẳng một map không được kiểm tra sang một record.

**Ranh giới xử lý:** một `switch` xác định thuật toán phù hợp với biến thể. Các hàm xử lý có thể nhận snapshot/DTO hoặc interface truy cập dữ liệu có hợp đồng, thay vì truy cập biến global.

**Ranh giới cập nhật:** một bước commit kiểm tra quyền sở hữu, phiên bản và bất biến có liên quan đến trạng thái. Record là dữ liệu rõ ràng, nhưng **không tự cung cấp transaction hoặc an toàn luồng**.

### Ví dụ handler trả về kết quả, không thay đổi world

Giả sử chỉ cần chuyển `Command` thành dữ liệu audit:

~~~java
record Audit(long entityId, String action, String detail) {}

static Audit toAudit(Command command) {
    return switch (command) {
        case Spawn(long id, Position p, int health) ->
            new Audit(id, "spawn",
                "position=" + p + ", health=" + health);
        case Move(long id, Position destination) ->
            new Audit(id, "move",
                "destination=" + destination);
        case Damage(long id, int amount) ->
            new Audit(id, "damage",
                "amount=" + amount);
        case Despawn(long id) ->
            new Audit(id, "despawn", "");
    };
}
~~~

Đây là một **ví dụ snippet bổ sung**: đặt các định nghĩa vào cùng phạm vi chứa `Command` hoặc điều chỉnh modifier/phạm vi truy cập cho phù hợp nếu tách ra tệp riêng. Cấu trúc biến thể giúp hàm trả về `Audit` có kiểu rõ, không dựa vào tên trường stringly-typed.

## 17. Record pattern lồng nhau sâu: chọn độ sâu vừa đủ

Giả sử:

~~~java
record Point2D(double x, double y) {}
record Bounds(Point2D min, Point2D max) {}
record Resize(long entityId, Bounds bounds) {}
~~~

Một pattern lồng có thể diễn đạt trực tiếp cấu trúc:

~~~java
if (value instanceof
        Resize(long id,
               Bounds(Point2D(double minX, double minY),
                      Point2D(double maxX, double maxY)))) {
    System.out.println(
        id + ": [" + minX + "," + minY +
        "] to [" + maxX + "," + maxY + "]"
    );
}
~~~

Đây là ví dụ độc lập có biến `value` thuộc kiểu tham chiếu phù hợp, chẳng hạn `Object`. Record pattern có thể lồng nhiều cấp nếu cấu trúc record cho phép.

**Đừng phân rã tối đa chỉ vì cú pháp cho phép.** Nếu chỉ cần `Bounds`, pattern `Resize(long id, Bounds bounds)` sẽ rõ hơn. Pattern rất sâu làm code khó đọc, và với component tham chiếu có thể `null`, việc khớp lồng có những điều kiện dễ bị bỏ qua.

Quy tắc lựa chọn:

- Chỉ trích những trường **phép biến đổi thực sự đọc**.
- Nếu một giá trị con có bất biến riêng, giữ nó thành **record có tên** thay vì phân rã vô điều kiện.
- Kiểm tra dữ liệu ở constructor/decoder, không lặp các nhánh lỗi ở mọi switch.
- Với thuật toán phức tạp, chuyển từ switch sang một hàm xử lý có tên; switch chỉ đóng vai trò **dispatch**.

## 18. Sealed records, enum, tag và polymorphism

Không phải mọi mô hình có nhiều giá trị đều cần sealed record. Chọn theo **biến thể có mang hình dạng dữ liệu khác nhau hay không**.

| Thiết kế | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| **`enum`** | Tập lựa chọn hữu hạn nhưng không cần nhiều trường dữ liệu khác nhau theo từng lựa chọn. | Nếu phải thêm nhiều trường tùy chọn theo enum, có thể tạo trạng thái không hợp lệ. |
| **Sealed interface + records** | Mỗi biến thể có trường bắt buộc khác nhau; muốn compiler kiểm tra exhaustive switch. | Mỗi biến thể là một kiểu, tăng số khai báo và yêu cầu bảo trì mô hình khi thêm variant. |
| **Một record + tag** | Hình dạng dữ liệu tương đồng và khác biệt chỉ là giá trị trạng thái. | Nếu tag quyết định các tập trường bắt buộc khác nhau, constructor phải gánh nhiều validation. |
| **Polymorphism/virtual methods** | Muốn đặt cách xử lý sát với kiểu và thêm kiểu mới mà không sửa các consumer hiện có. | Có thể khó tập trung mọi phép biến đổi độc lập trong một chỗ; tradeoff tùy kiến trúc. |
| **Visitor** | Cần tách hành vi, tương thích với nhiều phiên bản Java hoặc quy ước library. | Nhiều boilerplate hơn pattern switch; thêm visitor/variant cần điều phối tương ứng. |
| **Map/JSON động** | Biên transport không biết đầy đủ schema hoặc cần biểu diễn dữ liệu ngoài. | Phải decode và validate trước khi vào logic miền; lỗi kiểu dễ xuất hiện muộn. |

### Ví dụ `enum` là đủ

~~~java
enum Direction {
    NORTH, SOUTH, EAST, WEST
}

static int deltaX(Direction direction) {
    return switch (direction) {
        case EAST -> 1;
        case WEST -> -1;
        case NORTH, SOUTH -> 0;
    };
}
~~~

Ở đây các lựa chọn không mang payload khác nhau. Tạo bốn record final và sealed interface riêng có thể chỉ làm thiết kế khó hiểu hơn.

### Khi sealed records có lợi thế

Nếu `PaymentCreated` có `transactionId, amount` còn `PaymentCanceled` chỉ có `transactionId, reason`, tách thành hai record tránh phải giữ `amount=null` trong một đối tượng canceled. **Mỗi biến thể mang hợp đồng riêng**; compiler giúp dẫn người viết code tới đúng trường của biến thể đó.

### Bài toán mở cho plugin

Nếu hệ thống phải chấp nhận **kiểu mới do plugin bên ngoài định nghĩa ở runtime**, sealed hierarchy đóng có thể không phù hợp ở ranh giới mở đó. Có thể dùng interface không sealed, registry handler hoặc decode dữ liệu ngoài thành các lệnh nội bộ đã được kiểm soát. Đừng cố áp mô hình đóng lên một điểm mở rộng không thể biết trước.

## 19. Record patterns có thay thế trạng thái dữ liệu tùy chọn không?

Giả sử một phần dữ liệu có thể **chưa biết vị trí**. Hai mô hình khác nhau:

~~~java
record Actor(long id, Position position) {}
~~~

Nếu cho phép `position=null`, mọi code đọc `position` phải cân nhắc điều đó. Có thể:

1. Dùng một kiểu dữ liệu tùy chọn có hợp đồng, ví dụ `Optional<Position>` tại ranh giới thích hợp.
2. Dùng **hai biến thể** như `LocatedActor` và `UnlocatedActor` nếu chúng có hành vi và trường bắt buộc khác nhau thật sự.
3. Chọn một record với **trạng thái rõ nghĩa** nếu vị trí chưa biết chỉ là dữ liệu tạm và không cần tách thành biến thể.

**Không dùng sealed hierarchy chỉ để né mọi null** nếu làm tăng số biến thể một cách vô ích. Và không dùng `null` để trộn lẫn các nghĩa “chưa biết”, “không áp dụng”, “đã bị xóa” và “đặt mặc định”.

### Trường hợp nested record pattern không khớp

~~~java
Object value = new Actor(1, null);

if (value instanceof
        Actor(long id, Position(double x, double y))) {
    // Không vào nhánh này vì Position đang null.
}
~~~

Đây không phải exception từ cú pháp `instanceof`; nó chỉ là **pattern không khớp**. Nhưng nếu switch chỉ thiết kế cho trường hợp có vị trí mà không có fallback phù hợp, xử lý có thể không đầy đủ hoặc lỗi khi chạy tùy dạng switch và hierarchy.

**Giải pháp ưu tiên:** biểu diễn đúng ý nghĩa dữ liệu ở mô hình và kiểm tra đầu vào, không mong pattern matching giải quyết hộ bất biến.

## 20. Type switch và ECS: hai tầng quyết định khác nhau

Trong một hệ ECS, ta có thể nhận **nhiều loại command** ở biên:

~~~text
Spawn / Move / Damage / Despawn
          |
          v
pattern switch ở ranh giới lệnh
          |
          v
world / ECS component stores
          |
          v
MovementSystem đọc Position + Velocity
DamageSystem đọc Health + DamageEvents
RenderSystem đọc Position + Sprite
~~~

**Sealed records** ở đầu vào giúp xác định **loại lệnh và payload**. **ECS** tổ chức **trạng thái thực thể và phép xử lý theo tập component**. Đây không phải cùng một việc:

- Một `Move` command là **một giá trị dữ liệu** mô tả ý định.
- `Position`/`Velocity` là component **trạng thái** có vòng đời.
- `MovementSystem` có thể chạy hàng triệu phần tử theo batch; nó không nhất thiết phải switch trên một object command cho mỗi entity mỗi tick.

Như vậy có thể dùng pattern switch **một lần ở ranh giới**, rồi đưa dữ liệu vào những cột số/chunk để kernel nóng chạy mà không phải lặp lại phân loại kiểu trong từng lượt.

### Tránh tạo object cho mỗi phép tính nhỏ chỉ vì có record

Một record rất tiện cho tính rõ nghĩa, nhưng một `List<Position>` trong Java thông thường là **mảng các tham chiếu đến những object Position**, không phải một mảng primitive `double` liên tiếp. Nếu cần tính toán hàng triệu tọa độ mỗi frame, hãy kiểm tra:

- Số object, áp lực cấp phát và thu gom rác.
- Truy cập thông qua tham chiếu và locality của dữ liệu.
- Cơ hội tối ưu của JIT, escape analysis hoặc scalar replacement trong ngữ cảnh cụ thể; không nên giả định chúng luôn xảy ra.
- Chi phí chuyển từ object record sang các cột primitive.
- Tính đúng của ID/entity mapping khi tái sắp xếp dữ liệu.

**Thiết kế logic rõ và bố trí vật lý tốt là hai mục tiêu cần phối hợp**, không phải lựa chọn loại trừ nhau.

## 21. Khi vòng lặp nóng cần layout theo cột

Giả sử cần cập nhật một triệu vị trí theo vận tốc, không cần kiểm tra biến thể lệnh tại từng bước. Thay vì một mảng record:

~~~java
record Motion(long entityId, double x, double vx) {}
~~~

có thể dùng một buffer cột cho kernel:

~~~java
final class MotionColumns {
    final long[] entityIds;
    final double[] x;
    final double[] vx;

    MotionColumns(long[] entityIds, double[] x, double[] vx) {
        if (entityIds == null || x == null || vx == null ||
            entityIds.length != x.length ||
            x.length != vx.length) {
            throw new IllegalArgumentException(
                "Các cột không có cùng số hàng"
            );
        }
        // Trong ví dụ, constructor sao chép để giữ snapshot riêng.
        this.entityIds = entityIds.clone();
        this.x = x.clone();
        this.vx = vx.clone();
    }
}

static void integrate(MotionColumns columns, double dt) {
    if (!Double.isFinite(dt) || dt < 0) {
        throw new IllegalArgumentException("dt không hợp lệ");
    }
    for (int i = 0; i < columns.x.length; i++) {
        double next = columns.x[i] + columns.vx[i] * dt;
        if (!Double.isFinite(next)) {
            throw new ArithmeticException("Vị trí không hữu hạn");
        }
        columns.x[i] = next;
    }
}
~~~

Đây là một snippet minh họa độc lập, có thể đặt trong một lớp Java phù hợp. Phần cột dùng **primitive arrays liên tiếp**; mỗi hàng `i` trong `entityIds`, `x` và `vx` phải thuộc cùng entity.

**Giới hạn ownership:** các mảng vẫn là mutable, field `final` chỉ ngăn đổi tham chiếu field. Ví dụ clone ở constructor để không dùng chung mảng nguồn, nhưng vẫn cho hàm `integrate` ghi vào `x`. Muốn bất biến sâu phải có thiết kế khác (snapshot, copy-on-write, API hạn chế ghi). Phép kiểm tra `Double.isFinite` trong loop cũng có thể ảnh hưởng auto-vectorization; muốn tối ưu hơn phải giữ hợp đồng kết quả tương đương và đo trên JVM thực tế.

### Phân nhóm theo biến thể trước khi xử lý số học

Một pipeline có thể:

1. Dùng `switch` để phân loại `Command` thành Spawn/Move/Damage/Despawn.
2. Thu thập những phép xử lý **độc lập và tương đương về thứ tự** thành batch.
3. Chuyển trường số cần dùng sang SoA hoặc chunk khi thật sự có lợi.
4. Chạy kernel và ghi kết quả kèm ID/sequence.
5. Commit theo đúng thứ tự và quy tắc nghiệp vụ.

**Không tự gom lại những command có side effect phụ thuộc thứ tự.** Ví dụ Move rồi Despawn của cùng entity không thể hoán đổi tùy ý; xử lý lệnh theo batch phải bảo vệ sequence và snapshot state có thẩm quyền.

## 22. Phân biệt tối ưu phân nhánh và tối ưu dữ liệu

`switch` theo kiểu có thể giúp **diễn đạt dispatch** rõ hơn một chuỗi `if (x instanceof ...)`. Nhưng hiệu năng thực tế phụ thuộc:

| Mối quan tâm | Câu hỏi cần hỏi |
| --- | --- |
| **Số lần dispatch** | Một command khi nhận request, hay mỗi entity trong một triệu lượt? |
| **Phân bố biến thể** | Loại nào phổ biến, có dữ liệu đã phân nhóm không? |
| **Bộ nhớ object** | Bao nhiêu record, chúng còn sống bao lâu, GC có thành bottleneck không? |
| **Mẫu truy cập** | Vòng lặp đọc toàn record hay chỉ hai số trong nhiều record? |
| **JIT compiler** | Có inline, devirtualize hoặc tự vector hóa trong trường hợp cụ thể không? |
| **Phân nhóm** | Có thể gom những biến thể cùng cách tính mà không đổi thứ tự nghiệp vụ không? |
| **Chuyển layout** | Copy/pack/scatter có đáng hơn lợi ích kernel không? |
| **SIMD** | Dữ liệu primitive liên tiếp, phép toán độc lập và compiler/runtime hỗ trợ đến đâu? |

Không nên khẳng định rằng `switch` theo kiểu **luôn nhanh hơn** virtual dispatch, hoặc record luôn chậm hơn class thủ công. Mã bytecode, tối ưu JIT, phân bố dữ liệu, vị trí cấp phát và vòng đời object có thể làm khác kết quả. **JMH** hoặc bộ đo thích hợp giúp kiểm chứng microbenchmark; profiling end-to-end mới cho biết lợi ích đối với sản phẩm.

### JVM không tự đổi `List<Record>` thành SoA

Một Java record có component primitive nhưng vẫn là một object bình thường theo mô hình lập trình Java. Mảng `Position[]` lưu **tham chiếu**, không bảo đảm các field `x/y` của mọi record nằm thành hai cột vật lý liên tiếp. Nếu muốn locality theo cột, phải **thiết kế layout phù hợp** (ví dụ primitive arrays, buffer, chunk) và đo lại.

Tương tự, vector hóa tự động không được suy ra chỉ từ cú pháp record pattern. Java còn có những API vector chuyên biệt ở các mức phát triển theo phiên bản; bài này không dựa vào chúng và không coi mọi runtime đều cung cấp cùng khả năng vector hóa.

## 23. Tính đúng khi xử lý nhiều biến thể theo lô hoặc đồng thời

Sealed records có thể giúp dữ liệu mỗi lệnh rõ nghĩa, nhưng **đồng thời** tạo những yêu cầu khác:

- **Ai sở hữu state?** Một thread xử lý lệnh cho entity, hay nhiều thread cùng cập nhật?
- **Thứ tự theo ID?** Hai lệnh cùng `entityId` có được đảo thứ tự không?
- **ID còn hợp lệ?** Entity có thể đã bị despawn khi lệnh đến.
- **Kết quả từ snapshot nào?** Tính toán trên state phiên bản 10 có được commit khi world đã ở phiên bản 11?
- **Có cần transaction?** Nhiều field/component phải thay đổi như một thao tác có thẩm quyền.
- **Retry có an toàn?** Một lệnh Damage xử lý lại có thể trừ máu hai lần nếu không có event ID/idempotency.

Một lịch minh họa:

~~~mermaid
flowchart TD
    A["Nhận lệnh có messageId + sequence"] --> B["Decode thành sealed record"]
    B --> C["Validate + phân nhóm theo entityId"]
    C --> D["Tính kế hoạch trên snapshot"]
    D --> E["Kiểm tra version và ràng buộc"]
    E --> F["Commit theo quyền sở hữu"]
    F --> G["Xuất bản snapshot / event"]
~~~

`record` không làm đối tượng tham chiếu bên trong tự bất biến sâu; `sealed` không tự ngăn race; `switch` không tự bảo đảm ordering. Tất cả những vấn đề này cần **hợp đồng về ownership, snapshot, thứ tự và commit**.

## 24. Serialization và ranh giới dữ liệu bên ngoài

Một dữ liệu bên ngoài thường trông như:

~~~json
{
  "type": "move",
  "entityId": 7,
  "destination": { "x": 3.0, "y": 4.0 }
}
~~~

**JSON không tự trở thành `Move` chỉ vì cấu trúc trông giống record.** Bước decoder cần:

1. Xác định `type` được cho phép và phiên bản schema.
2. Đọc `entityId` theo miền giá trị; không trộn ID và chỉ mục mảng.
3. Kiểm tra `destination` có đủ `x/y`, đúng kiểu và hữu hạn.
4. Tạo `new Move(id, new Position(x,y))` để constructor xác thực.
5. Trả lỗi có cấu trúc với loại/đường dẫn trường không hợp lệ.

Khi gửi dữ liệu ra ngoài, chọn **tag trong wire format** như `"move"` theo hợp đồng versioned, không dựa vào `Class.getName()` hoặc tên class Java nội bộ làm schema công khai bất biến.

### Mở rộng nhiều biến thể và tương thích

Khi thêm lệnh `Heal` trong ứng dụng:

- Compiler có thể yêu cầu cập nhật các exhaustive switch sau khi đổi sealed hierarchy.
- Decoder/API cần biết wire tag mới, kiểm tra cấu trúc của nó.
- Consumer cũ có thể không hiểu message mới: cần chiến lược versioning, khả năng từ chối hoặc tiến hóa tương thích.
- Event log đã ghi có thể chứa phiên bản cũ: cần chính sách chuyển đổi/di trú.

**Exhaustive switch là trợ giúp biên dịch trong mã Java, không phải cơ chế đàm phán schema giữa nhiều dịch vụ.**

## 25. Cạm bẫy và cách xử lý

| Cạm bẫy | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Mọi biến thể dùng một record với nhiều trường `null` | Nhiều tổ hợp dữ liệu không hợp lệ | Tách sealed records nếu biến thể mang payload khác nhau. |
| Nghĩ `record` tự đảm bảo mọi giá trị hợp lệ | ID âm, `NaN` và null vẫn lọt qua | Compact constructor/decoder kiểm tra hợp đồng. |
| Nghĩ record bất biến sâu | List/array trong record vẫn bị mutate | Defensive copy và chính sách ownership. |
| Dùng nested record pattern với component có thể null | Nhánh không khớp như dự kiến | Kiểm tra/cấm null hoặc có fallback đúng nghĩa. |
| Thêm `default` cho mọi sealed switch | Che lỗi bỏ sót biến thể mới | Ưu tiên các case exhaustive nếu miền đóng. |
| Case tổng quát đứng trước case cụ thể | Dominance/unreachable case | Đặt guarded/specific case trước general case. |
| Guard trở thành nơi duy nhất validate payload | Phần khác vẫn nhận giá trị sai | Validate khi tạo record, guard chỉ phân loại hành vi. |
| Dùng preview syntax trên Java 21 | Code không biên dịch | Dùng record patterns/switch đã chính thức của Java 21. |
| Tin `switch` theo kiểu tự tạo SIMD | Kết luận sai về hiệu năng | Dùng dữ liệu cột và đo compiler/JIT/runtime. |
| Xử lý hàng triệu record objects mà không profiling | Có thể tốn GC/cache do nhiều tham chiếu | So với primitive arrays/SoA/batch khi có bottleneck. |
| Gom lệnh theo loại rồi áp dụng sai thứ tự | Thay đổi nghĩa nghiệp vụ | Giữ ID, sequence, snapshot và commit đúng thứ tự. |
| Lộ class name Java làm wire tag | Khó tiến hóa API và tương thích | Dùng schema/enum tag công khai và decoder rõ. |
| Coi sealed hierarchy là plugin extensibility tự do | Cản kiểu mở rộng ngoài danh sách cho phép | Dùng registry/interface mở ở ranh giới phù hợp. |

## 26. Bài tập thực hành

### Bài tập 1 — Chọn hình dạng dữ liệu

Hệ thống có ba thông báo:

~~~text
Started(jobId, startedAt)
Progress(jobId, percent)
Finished(jobId, success, outputUri?)
~~~

**Yêu cầu:** Đề xuất sealed hierarchy với ba record, mỗi record có thành phần phù hợp. Trường `outputUri` chỉ có nghĩa khi thành công? Hãy quyết định rõ giá trị không có và lý do.

*Gợi ý:* Không đặt tất cả trường vào một `JobMessage` với `type` và nhiều `null`. Nếu `Finished` thành công/thất bại có payload rất khác nhau, cân nhắc hai biến thể `Succeeded` và `Failed`; nếu chênh lệch nhỏ, record với hợp đồng validation rõ cũng có thể đủ.

### Bài tập 2 — Record pattern lồng

Cho:

~~~java
record Point(int x, int y) {}
record Rectangle(Point topLeft, Point bottomRight) {}
~~~

**Yêu cầu:** Viết `instanceof` record pattern lấy trực tiếp `left`, `top`, `right`, `bottom` từ một biến `Object value`.

**Đáp án gợi ý:**

~~~java
if (value instanceof
        Rectangle(Point(int left, int top),
                  Point(int right, int bottom))) {
    System.out.println(
        left + "," + top + " -> " + right + "," + bottom
    );
}
~~~

*Câu hỏi thêm:* Nếu `bottomRight` là null, pattern có khớp không? Không: nested `Point` pattern không khớp với null.

### Bài tập 3 — Exhaustive switch

Một `sealed interface Notification permits Email, Sms` và hai record tương ứng. Viết `switch` trả về tên kênh **không có `default`**. Sau đó thêm biến thể `Push` vào danh sách `permits`.

*Định hướng:* Sau khi cập nhật mô hình và biên dịch lại, switch chưa xử lý Push sẽ phải được cập nhật để giữ tính đầy đủ. Đây là ưu điểm của mô hình đóng khi phát triển nhiều phép xử lý khác nhau.

### Bài tập 4 — Guard và dominance

Cho `record Temperature(double celsius)`. Viết hai nhánh switch cho `Temperature`: giá trị từ 40°C trở lên là cảnh báo; các giá trị còn lại là bình thường. Vì sao `case Temperature t` phải đứng **sau** case có `when`?

**Định hướng:** Case tổng quát phủ mọi Temperature không null; nếu đứng trước, case cảnh báo không thể chạy. Guard phân loại giá trị **hợp lệ**; kiểm tra `Double.isFinite` nên nằm ở constructor.

### Bài tập 5 — Lựa chọn `enum` hay sealed

Một bộ điều khiển chỉ có hướng `NORTH, SOUTH, EAST, WEST`. Một bộ khác nhận `MoveTo(x,y)`, `Rotate(angle)` và `Stop()`.

**Câu hỏi:** Trường hợp nào phù hợp `enum`, trường hợp nào phù hợp sealed records?

**Đáp án:** Tập hướng không mang payload khác nhau phù hợp `enum`. Các lệnh có hình dạng và trường bắt buộc khác nhau phù hợp sealed hierarchy cùng records.

### Bài tập 6 — Record không bất biến sâu

Cho:

~~~java
record Scores(java.util.List<Integer> values) {}
~~~

Bạn tạo `Scores` từ một `ArrayList`, rồi sửa list gốc. Giá trị trong record có thay đổi không? Hãy bổ sung compact constructor dùng `List.copyOf`, đồng thời nêu giới hạn.

**Định hướng:** Tham chiếu tới cùng list khiến thay đổi có thể quan sát qua record. `List.copyOf` tạo snapshot danh sách không sửa được qua API, nhưng không sao chép sâu object mutable bên trong.

### Bài tập 7 — Tối ưu vòng lặp số

Một hệ có 5 triệu record `Position(x,y)` và mỗi tick chỉ cần cộng `vx`/`vy` vào vị trí. Đội ngũ đề xuất chỉ đổi từ `if/else` sang pattern switch.

**Câu hỏi:** Vì sao chưa đủ để khẳng định có lợi về hiệu năng?

*Định hướng:* Dispatch không phải vấn đề duy nhất; `List<Position>` chứa object references, có thể bị hạn chế bởi locality/GC. Hãy đo kernel, phân bố nhánh, cache, allocation và chi phí chuyển sang `double[] x/y/vx/vy` hoặc chunk. Không bỏ qua tính đúng và ID mapping.

### Bài tập 8 — Ranh giới commit và thứ tự

Hai command cho cùng entity tới theo thứ tự `Move(id, target)` rồi `Despawn(id)`. Một bước xử lý theo nhóm đã gom mọi `Despawn` chạy trước mọi `Move`.

**Câu hỏi:** Kết quả có còn tương đương không?

*Định hướng:* Không thể mặc định tương đương. Khi Despawn chạy trước, Move có thể trở thành lỗi hoặc vô tác dụng. Cần giữ thứ tự theo ID/sequence hoặc chứng minh phép biến đổi giao hoán, xử lý commit và idempotency.

### Bài tập 9 — Null ở ranh giới API

Client gửi `{"type":"move","entityId":7,"destination":null}`. Thiết kế domain đã cấm destination null. Phải sửa `switch` để mặc định tọa độ 0 hay từ chối request?

**Định hướng:** Từ chối hoặc trả lỗi validation có cấu trúc theo hợp đồng. Không tự thay null thành (0,0), trừ khi yêu cầu nghiệp vụ quy định rõ đó là giá trị mặc định. Record constructor giúp chặn dữ liệu không hợp lệ.

### Bài tập 10 — Thiết kế mở

Một API plugin cho phép thư viện bên ngoài tự định nghĩa hàng trăm loại sự kiện mà ứng dụng host không biết lúc biên dịch. Có phù hợp dùng một sealed interface đóng toàn bộ kiểu sự kiện không?

**Định hướng:** Không nhất thiết. Có thể dùng interface mở và registry handler ở tầng plugin, rồi decode/normalize những giá trị cần xử lý vào tập command nội bộ sealed. Ranh giới ngoài và bên trong có mục tiêu tiến hóa khác nhau.

## 27. Checklist áp dụng

Trước khi đưa record patterns và pattern switch vào code sản xuất:

1. **Phiên bản Java:** dự án đã dùng mức ngôn ngữ Java 21 trở lên cho cú pháp này chưa?
2. **Biến thể:** mỗi variant có hình dạng dữ liệu thật sự khác không, hay `enum`/một record là đủ?
3. **Tập mở hay đóng:** sealed có phù hợp với cách thêm kiểu mới và hệ plugin không?
4. **Bất biến:** constructor/decoder kiểm tra ID, `null`, phạm vi số, units và giá trị thiếu chưa?
5. **Bất biến sâu:** có List, Map, array hoặc object mutable trong record không? Ai sở hữu?
6. **Exhaustiveness:** switch có đủ case cho các biến thể và có cần `default` theo hợp đồng không?
7. **Null:** selector `null` hoặc record component null có ý nghĩa gì và được xử lý ở đâu?
8. **Guard/dominance:** case cụ thể có đứng trước case tổng quát, không có nhánh bị che?
9. **Bước xử lý:** switch chỉ phân loại, hay đang trộn thêm IO/DB/commit khiến khó kiểm thử?
10. **Thứ tự:** có được gom các command theo loại không, hay thứ tự theo entity/event là bắt buộc?
11. **Hiệu năng:** đã đo code hiện tại và xác định bottleneck là dispatch, allocation hay memory layout?
12. **Ranh giới API:** wire tag/schema/version có độc lập với tên class và runtime Java không?

Chỉ khi các hợp đồng được giữ, việc thay một chuỗi `instanceof` bằng `switch` mới là một bước cải thiện **đúng về thiết kế**. Tối ưu hiệu năng là quyết định bổ sung dựa trên số liệu.

## 28. Tổng kết

- **Record** biểu diễn một giá trị có những thành phần dữ liệu được đặt tên; compact constructor giúp kiểm tra bất biến tại nơi tạo giá trị.
- **Sealed hierarchy** giới hạn tập biến thể; kết hợp với record tạo mô hình **sum of products** rõ ràng cho command, event và dữ liệu miền có nhiều hình dạng.
- **Record pattern** phân rã record, kể cả lồng nhau; **pattern matching for switch** chọn cách xử lý theo kiểu và ràng buộc biến mà không cần cast thủ công.
- **Exhaustiveness, guard, dominance và null** là các chi tiết quan trọng để switch đúng: case mới nên được xem xét khi hierarchy thay đổi, case cụ thể đặt trước case tổng quát và null có hợp đồng riêng.
- **Record không mặc nhiên bất biến sâu**; sealed và pattern switch không thay thế validation, quyền sở hữu, transaction, ordering hay kiểm tra vòng đời entity.
- **Mô hình dữ liệu logic và bố trí vật lý là hai tầng khác nhau.** Record giúp API miền dễ hiểu; vòng lặp nóng có thể cần primitive arrays, SoA, chunk, ECS hoặc batching để có locality.
- **Java 21 là mốc thực hành ổn định** cho record patterns và pattern switch của bài; kiểm tra toolchain, benchmark trên JVM mục tiêu và giữ baseline đúng tính năng.

**Câu hỏi chốt:** Với một mô hình có nhiều biến thể, bạn có thể chỉ rõ **kiểu nào là biến thể hợp lệ, trường nào bắt buộc cho mỗi kiểu, switch có bao phủ đủ trường hợp/null không, quyền cập nhật nằm ở đâu và dữ liệu có cần đổi layout khi đi vào vòng lặp nóng** hay không?
