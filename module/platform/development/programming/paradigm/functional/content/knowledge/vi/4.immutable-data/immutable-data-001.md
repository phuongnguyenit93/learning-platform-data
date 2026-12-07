# Bất biến (immutability) là gì và khác biến chỉ được gán một lần ra sao?

Một đoạn mã Java có thể khiến người đọc tin rằng dữ liệu đã “đóng băng” chỉ vì nó dùng từ khóa `final`:

```java
import java.util.ArrayList;
import java.util.List;

final List<String> names = new ArrayList<>();

names.add("An");
names.add("Bình");

System.out.println(names); // [An, Bình]
```

Biến `names` **không thể được gán lại** tới một đối tượng List khác, nhưng **đối tượng ArrayList mà nó tham chiếu vẫn có thể thay đổi**. Đây là khác biệt nền tảng giữa **bất biến của một binding** (*không gán lại biến/tham chiếu*) và **bất biến của một giá trị hoặc đối tượng** (*không thể thay đổi trạng thái quan sát được sau khi tạo*).

Sự phân biệt này đặc biệt quan trọng trong lập trình hàm: **hàm thuần**, **hợp thành hàm**, **lazy evaluation**, **đệ quy**, các phép `map`/`flatMap` và cấu trúc Functor/Monad đều dễ suy luận hơn khi đầu vào được hiểu là các **giá trị ổn định**, không bị sửa ngầm bởi một nơi khác. Nhưng Java là một ngôn ngữ đa mô hình: có cả `final`, các object mutable, record, collection không sửa được và các thư viện persistent data structure. Vì vậy, phải biết **mình đang bất biến hóa phần nào** và **ai còn quyền giữ/sửa tham chiếu**.

Bài học thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ khảo sát bất biến ở mức mô hình ngôn ngữ và thiết kế, áp dụng với Java 17+ ở các ví dụ chính, phân biệt nó với lời hứa về thread safety, khả năng sao chép sâu và ranh giới hiệu ứng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa **immutability** theo trạng thái quan sát được và phân biệt nó với việc chỉ gán biến một lần.
2. Phân biệt **immutable value**, **immutable object**, **immutable binding**, **read-only view** và **snapshot copy**.
3. Giải thích ý nghĩa của `final` đối với biến cục bộ, tham số, field và tham chiếu.
4. Nhận diện `effectively final` trong lambda và lý do nó **không đóng băng đối tượng được capture**.
5. Phân tích tại sao `record` có final components nhưng không tự bảo đảm **bất biến sâu**.
6. So sánh `List.of`, `List.copyOf`, `Collections.unmodifiableList`, `Stream.toList` và mutable collection.
7. Dùng **defensive copy** khi nhận hoặc trả array, Date, List, Map và các đối tượng mutable.
8. Phân biệt **shallow copy**, **deep copy** và **structural sharing**.
9. Thiết kế cập nhật kiểu hàm: **trả giá trị mới thay vì sửa giá trị cũ**.
10. Hiểu lợi ích cho **referential transparency**, hàm thuần, cache, equality, hash key và concurrency.
11. Biết giới hạn: đối tượng bất biến vẫn có thể stale; tính bất biến không tự chứng minh safe publication, atomicity hoặc dữ liệu nguồn nhất quán.
12. Đánh giá chi phí sao chép, cấp phát, persistent collections và ownership trước khi tối ưu.
13. Viết ví dụ Java 17 hoàn chỉnh cùng kiểm thử JUnit 5 chứng minh các bất biến thiết kế quan trọng.

## 2. Năm khái niệm dễ bị gọi chung là “bất biến”

Cùng một từ “immutable”, người viết có thể đang nói về các thuộc tính rất khác:

| Khái niệm | Định nghĩa ngắn | Ví dụ |
| --- | --- | --- |
| **Binding không gán lại** | Tên biến luôn trỏ đến cùng tham chiếu trong phạm vi đó | `final List<String> xs = ...` |
| **Đối tượng bất biến** | Trạng thái quan sát được của đối tượng không thể đổi sau tạo | `String`, `Instant` |
| **Đồ thị bất biến sâu** | Các object con quan sát được cũng không bị đổi qua alias | `record` chứa chỉ primitive/String/records bất biến |
| **Read-only / unmodifiable view** | Một API không cho sửa qua reference đang giữ | `Collections.unmodifiableList(backing)` |
| **Snapshot copy** | Giá trị được chụp ở một thời điểm, tách khỏi thay đổi tiếp theo của nguồn (đến mức độ copy) | `List.copyOf(source)` với phần tử bất biến |

**Cảnh báo:** unmodifiable view có thể vẫn **phản ánh các thay đổi từ collection gốc**; snapshot copy thường không còn phụ thuộc vào **cấu trúc list gốc**, nhưng vẫn chia sẻ các phần tử nếu chúng là tham chiếu.

Câu hỏi đầu tiên khi đọc code là: **“Tính bất biến được cam kết ở lớp vỏ, ở từng phần tử hay ở toàn bộ đồ thị đối tượng?”**

## 3. Tính bất biến nói về trạng thái, không nói riêng cú pháp

Một giá trị bất biến có thể được dùng lại ở nhiều nơi mà không lo một caller sửa giá trị ấy làm kết quả phía khác đổi.

```java
String first = "Java";
String second = first;

String upper = first.toUpperCase();

System.out.println(first);  // Java
System.out.println(second); // Java
System.out.println(upper);  // JAVA
```

`String.toUpperCase` trả một giá trị String theo hợp đồng; nó không sửa nội dung String gốc. Runtime có thể tối ưu và đôi khi trả lại cùng instance nếu phù hợp, nhưng người gọi không cần dựa vào identity.

Ngược lại:

```java
StringBuilder builder = new StringBuilder("Java");
StringBuilder alias = builder;

builder.append(" FP");

System.out.println(alias); // Java FP
```

Hai biến cùng trỏ tới một `StringBuilder` mutable, nên alias quan sát sự thay đổi.

### Bất biến không có nghĩa không thể tạo giá trị mới

```java
java.time.Instant start =
    java.time.Instant.parse("2026-12-07T00:00:00Z");

java.time.Instant later = start.plusSeconds(60);

System.out.println(start); // 2026-12-07T00:00:00Z
System.out.println(later); // 2026-12-07T00:01:00Z
```

`plusSeconds` không “cập nhật” `start`; nó biểu diễn một giá trị thời gian khác. **Cập nhật theo phong cách hàm** nghĩa là tạo kết quả mới, giữ giá trị cũ có thể sử dụng.

## 4. `final` đối với biến cục bộ: không gán lại reference

`final` trên biến cục bộ ngăn gán lại biến **sau khi đã được gán giá trị hợp lệ một lần**.

```java
final int limit = 10;

// Không biên dịch:
// limit = 20;
```

Với tham chiếu:

```java
final java.util.ArrayList<String> messages =
    new java.util.ArrayList<>();

messages.add("A"); // Được phép.

// Không biên dịch:
// messages = new java.util.ArrayList<>();
```

**Điểm mấu chốt:** `final` kiểm soát **phép gán vào tên biến**, không kiểm soát mọi phương thức có thể gọi trên object.

### Biến `final` có thể được gán sau khi khai báo

```java
final int result;

if (System.currentTimeMillis() > 0) {
    result = 1;
} else {
    result = 2;
}

System.out.println(result);
```

Ví dụ này có **đọc đồng hồ** để quyết định giá trị, nên đoạn điều khiển không thuần theo nghĩa chỉ phụ thuộc vào input. Nhưng `result` vẫn được gán đúng một lần trên mỗi nhánh thực thi; đó là thuộc tính **definite assignment** do trình biên dịch kiểm tra.

Một biến `final` có thể được xác định từ kết quả I/O hoặc random. Vì vậy **“được gán một lần” cũng không đồng nghĩa “giá trị được xác định theo input thuần”**.

## 5. `final` đối với field: reference cố định, object con chưa chắc

```java
import java.util.ArrayList;
import java.util.List;

final class Group {
    private final List<String> members =
        new ArrayList<>();

    void add(String name) {
        members.add(name);
    }

    List<String> members() {
        return members;
    }
}
```

Field `members` không thể được gán lại sau khởi tạo đối tượng, nhưng list vẫn thay đổi qua `add`. Hơn nữa, `members()` trả alias của list mutable, nên caller có thể sửa nó mà không cần đi qua method `add`.

```java
Group group = new Group();

group.add("An");
group.members().clear(); // Sửa state từ bên ngoài.
```

Để thiết kế đối tượng bất biến, chỉ thêm `final` là chưa đủ. Cần kiểm soát:

- Các thành phần có mutable không?
- Có method nào sửa nội dung object không?
- Getter/accessor có để lộ tham chiếu mutable không?
- Constructor có giữ alias từ bên ngoài không?
- Một object con có thể thay đổi qua tham chiếu khác không?
- Trạng thái quan sát được có phụ thuộc clock, DB, cache hoặc shared variable không?

## 6. `effectively final` trong lambda

Trong Java, một biến cục bộ được lambda capture phải **final hoặc effectively final**: không bị gán lại sau phép gán ban đầu.

```java
import java.util.function.IntUnaryOperator;

int multiplier = 3;

IntUnaryOperator multiply =
    n -> n * multiplier;

System.out.println(multiply.applyAsInt(4)); // 12
```

Biến `multiplier` không ghi `final` nhưng không được gán lại, nên effectively final.

```java
// Không biên dịch nếu cố gán lại multiplier sau khi capture:
// multiplier = 5;
```

### Effectively final không đóng băng object được capture

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

List<String> data = new ArrayList<>();
Supplier<Integer> currentSize = () -> data.size();

data.add("A");
System.out.println(currentSize.get()); // 1

data.add("B");
System.out.println(currentSize.get()); // 2
```

Ở đây `data` không bị gán lại, nhưng list được sửa. Lambda vẫn **đọc trạng thái mutable** và có thể trả kết quả khác khi gọi với cùng đối số rỗng.

**Kết luận:** effectively final là một **quy tắc capture biến cục bộ** của ngôn ngữ Java. Nó không tự bảo đảm bất biến sâu, tính thuần của callback hay an toàn đa luồng.

## 7. Tham số phương thức `final` cũng chỉ cấm gán lại tên

```java
import java.util.List;

static void renameLocal(final List<String> names) {
    names.set(0, "Updated"); // Hợp lệ nếu List mutable.
}
```

Khai báo `final List<String> names` ngăn:

```java
// Không hợp lệ trong method khi names là final:
// names = List.of("Other");
```

Nhưng không chặn `set`/`add`/`clear`. Một API nhận `final` parameter **không tự cam kết không sửa dữ liệu caller**.

Muốn bảo vệ dữ liệu caller:

- Viết contract không mutation và **tuân thủ trong implementation**.
- Với dữ liệu có thể bị chia sẻ, dùng snapshot/value object tại boundary.
- Trả kết quả mới thay vì sửa input.
- Kiểm thử rằng input còn nguyên.
- Nếu cần phép sửa tại chỗ, công bố rõ qua tên/hợp đồng, ví dụ `sortInPlace`.

## 8. `final class` không đồng nghĩa object bất biến

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
```

`final class` nghĩa là class không được kế thừa; nó vẫn có thể chứa state mutable và mutator.

Ngược lại, một **non-final class** đôi khi có trạng thái private không thay đổi, nhưng việc cho phép subclass override hành vi có thể khiến các bảo đảm về bất biến trở nên khó kiểm soát ở cấp API.

Một công thức thiết kế lớp giá trị thường gồm:

1. Lớp không bị override theo cách phá bất biến (ví dụ `final class` hoặc record).
2. Field private và final cho dữ liệu cốt lõi.
3. Constructor kiểm tra bất biến, không làm rò `this`.
4. Thành phần tham chiếu mutable được snapshot/defensive copy.
5. Không có setter hay method làm thay đổi trạng thái quan sát được.
6. Accessor không lộ dữ liệu mutable có thể sửa từ ngoài.
7. `equals`/`hashCode` thể hiện ngữ nghĩa giá trị ổn định nếu kiểu được dùng làm key.

Đây là **hướng dẫn thiết kế**, không phải một annotation Java có thể tự động chứng minh mọi điều kiện.

## 9. Record giúp mô hình hóa giá trị nhưng chỉ bất biến nông

Record thường rất thuận tiện:

```java
record Point(int x, int y) {}

Point original = new Point(3, 4);
Point next = new Point(original.x() + 1, original.y());

System.out.println(original); // Point[x=3, y=4]
System.out.println(next);     // Point[x=4, y=4]
```

Các component của `Point` là primitive, nên không có tham chiếu mutable bên trong. Kết quả được mô hình hóa theo giá trị, với `equals` và `hashCode` được record cung cấp theo các component.

Nhưng record chứa một `List`:

```java
import java.util.ArrayList;
import java.util.List;

record Team(List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");

System.out.println(team.members()); // [An, Bình]
```

Dù field component của record là `final`, object `List` mà field trỏ tới **vẫn mutable**. Record **không tự defensive copy các component**.

### Một record với constructor phòng vệ

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        members = List.copyOf(
            Objects.requireNonNull(members, "members")
        );
    }
}
```

Vì phần tử là `String` immutable, việc tạo snapshot cấu trúc List thường đủ để giữ nghĩa bất biến theo trường `members`. Nếu phần tử là JavaBean mutable, phải xử lý sâu hơn.

## 10. Aliasing: cùng đối tượng, nhiều đường sửa

**Alias** là hai hoặc nhiều tham chiếu tới cùng một object.

```mermaid
flowchart TD
  A["Biến source"] --> L["ArrayList mutable"]
  B["Field Team.members"] --> L
  C["Biến otherAlias"] --> L
  L --> E["Phần tử String A"]
```

Chỉ cần một nơi còn quyền gọi `add`/`remove` trên `ArrayList`, mọi alias còn lại sẽ quan sát cùng thay đổi cấu trúc.

### Phản ví dụ

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
List<String> alias = source;

alias.add("Bình");

System.out.println(source); // [An, Bình]
```

Không có “hai giá trị List độc lập” ở đây; đó là **hai đường đi đến một vùng trạng thái**.

### Thay alias bằng snapshot

```java
List<String> stable = List.copyOf(source);

source.add("Chi");

System.out.println(stable); // [An, Bình]
System.out.println(source); // [An, Bình, Chi]
```

Snapshot `stable` không phản ánh thay đổi cấu trúc sau này của `source`. Nhưng điều kiện phần tử bất biến vẫn quan trọng, như phần tiếp theo.

## 11. Bất biến nông và bất biến sâu

**Bất biến nông** (*shallow immutability*) nghĩa là lớp vỏ không thể sửa theo API đang có, nhưng object con có thể mutable.

**Bất biến sâu** (*deep immutability*) nghĩa là toàn bộ trạng thái có thể quan sát từ object không bị sửa qua alias.

```java
import java.util.ArrayList;
import java.util.List;

final class Task {
    String title;

    Task(String title) {
        this.title = title;
    }
}

Task item = new Task("Draft");
List<Task> source = new ArrayList<>(List.of(item));
List<Task> readonly = List.copyOf(source);

item.title = "Published";

System.out.println(readonly.get(0).title); // Published
```

`List.copyOf` bảo vệ cấu trúc List, **không deep-copy Task**. Cùng object `Task` vẫn được cả `source` và `readonly` tham chiếu.

### Chuyển bean thành giá trị bất biến

```java
record TaskValue(String title) {
    TaskValue {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Invalid title");
        }
    }
}

List<TaskValue> snapshot = source.stream()
    .map(task -> new TaskValue(task.title))
    .toList();
```

Nếu `task.title` là String bất biến, `snapshot` chụp giá trị tên tại lúc map. Nếu thread khác sửa `task.title` trong lúc chụp, phải có điều kiện nhất quán/đồng bộ phù hợp; **chuyển thành record không tự biến phép đọc từ nguồn mutable thành atomic**.

## 12. `List.of`: collection không sửa được từ lúc tạo

`List.of` tạo List không cho phép thêm, xóa hoặc thay phần tử qua List API:

```java
import java.util.List;

List<String> languages = List.of(
    "Java", "Kotlin", "Scala"
);

// Ném UnsupportedOperationException:
// languages.add("Haskell");
// languages.set(0, "Go");
```

`List.of` không cho `null` làm phần tử.

```java
// Ném NullPointerException:
// List<String> invalid = List.of("Java", null);
```

Lưu ý:

- Không có cam kết concrete class hoặc identity đặc biệt của List.
- Không nên dùng `==` để kiểm tra hai danh sách giá trị bằng nhau.
- Không nên giả định List này thread-safe nếu các phần tử chứa object mutable.
- Với phần tử immutable, nó là cấu trúc rất thuận tiện cho hợp thành hàm.

### `List.of` vẫn chỉ bất biến ở phần tử tham chiếu?

```java
StringBuilder builder = new StringBuilder("A");
List<StringBuilder> list = List.of(builder);

builder.append("B");

System.out.println(list.get(0)); // AB
```

Collection không cho thay slot tham chiếu, nhưng `StringBuilder` mà slot giữ vẫn mutable. Một “list unmodifiable” và “đồ thị dữ liệu bất biến” là hai yêu cầu khác nhau.

## 13. `List.copyOf`: chụp cấu trúc và bỏ quyền sửa qua list

```java
import java.util.ArrayList;
import java.util.List;

List<String> mutable = new ArrayList<>(
    List.of("A", "B")
);

List<String> snapshot = List.copyOf(mutable);

mutable.add("C");

System.out.println(mutable);  // [A, B, C]
System.out.println(snapshot); // [A, B]
```

`List.copyOf` không cho phần tử null. Nó có thể tái sử dụng instance đầu vào trong một số trường hợp unmodifiable phù hợp; **không có bảo đảm luôn tạo một object List mới**. Điều quan trọng là hợp đồng snapshot cấu trúc và không thể sửa qua API của List kết quả.

### Shallow copy vẫn chia sẻ phần tử

```java
import java.util.ArrayList;

ArrayList<StringBuilder> original = new ArrayList<>();
StringBuilder mutableElement = new StringBuilder("One");
original.add(mutableElement);

List<StringBuilder> copied = List.copyOf(original);

mutableElement.append(" Two");
System.out.println(copied.get(0)); // One Two
```

Nếu thiết kế cần sâu hơn một cấp, chuyển từng phần tử thành value object trước khi gọi `copyOf`.

### Không lạm dụng `copyOf`

Nếu đầu vào đã là một collection bất biến, việc gọi `List.copyOf` có thể đơn giản hóa contract mà không cần tạo lại dữ liệu thật. Nhưng không nên dựa vào object identity, số allocation hay thời điểm GC để chứng minh tính bất biến.

## 14. `Collections.unmodifiableList`: view không sửa được nhưng có thể “sống”

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>(
    List.of("An")
);

List<String> view =
    Collections.unmodifiableList(backing);

backing.add("Bình");

System.out.println(view); // [An, Bình]
```

Caller không thể gọi `view.add(...)` thành công, nhưng `view` **được hỗ trợ bởi backing list**, nên nó phản ánh thay đổi qua alias `backing`.

### So sánh trực tiếp

```java
List<String> snapshot = List.copyOf(backing);

backing.add("Chi");

System.out.println(view);     // [An, Bình, Chi]
System.out.println(snapshot); // [An, Bình]
```

Đây là một khác biệt lớn:

| Cơ chế | Có cho sửa qua reference kết quả? | Phản ánh sửa cấu trúc từ nguồn? |
| --- | --- | --- |
| `new ArrayList<>(source)` | Có | Không cho sửa cấu trúc nguồn sau khi copy |
| `Collections.unmodifiableList(source)` | Không | **Có**, nếu backing nguồn bị sửa |
| `List.copyOf(source)` | Không | Không cho sửa cấu trúc nguồn sau khi copy |
| `List.of(values...)` | Không | Không có backing mutable được truyền theo nghĩa Collection |
| `source.stream().toList()` | Không | Kết quả là collection đã materialize |

**Mọi lựa chọn trên vẫn cần xét mutability của từng phần tử**. `Collections.unmodifiableList` phù hợp khi muốn cấp một **view chỉ đọc** phản ánh nguồn đang thay đổi theo hợp đồng. Nó không phù hợp nếu yêu cầu là **snapshot bất biến không thay đổi**.

## 15. `Stream.toList` và Collector không phải một cam kết giống nhau

Kể từ Java 16, `Stream.toList()` trả List không cho các thao tác sửa cấu trúc:

```java
import java.util.List;

List<Integer> squares = List.of(1, 2, 3)
    .stream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9]

// Ném UnsupportedOperationException:
// squares.add(16);
```

Trong khi đó:

```java
import java.util.stream.Collectors;

List<Integer> result = List.of(1, 2, 3)
    .stream()
    .collect(Collectors.toList());
```

Hợp đồng `Collectors.toList()` không cam kết kiểu triển khai, khả năng sửa hay thread safety của List kết quả. Nếu cần bảo đảm rõ, dùng collector thích hợp như `Collectors.toUnmodifiableList()` (Java 10+) hoặc chuyển sang `List.copyOf` nếu điều kiện null/phần tử phù hợp.

### Null vẫn cần hợp đồng riêng

`Stream.toList()` cho phép lưu phần tử null trong các triển khai Java tuân API, còn `List.of`, `List.copyOf` và `Collectors.toUnmodifiableList()` không cho null. Đừng đổi `toList()` sang `List.copyOf` mà mặc định dữ liệu có null vẫn xử lý giống nhau.

### Kết quả Stream không tự “deep immutable”

Nếu Stream trả bean mutable, danh sách có thể không sửa cấu trúc nhưng bean vẫn bị thay đổi thông qua một reference khác. Do đó, muốn dữ liệu miền bất biến, hãy **`map` mỗi bean sang value object bất biến** trước khi materialize.

## 16. `Set.of` và `Map.of`: bất biến cấu trúc không phải thứ tự hay bất biến sâu

```java
import java.util.Map;
import java.util.Set;

Set<String> skills = Set.of("java", "sql");
Map<String, Integer> counts =
    Map.of("A", 1, "B", 2);
```

Những collection này không cho thay đổi cấu trúc qua các API chuẩn, không cho null. `Set.of` không cho phần tử trùng theo equality; `Map.of` không cho key trùng.

### Không dựa vào thứ tự duyệt

Không được xem thứ tự iteration của `Set.of` hay `Map.of` là thứ tự nghiệp vụ. Nếu yêu cầu display/sort theo một thứ tự cụ thể, hãy **sắp xếp rõ ràng** hoặc chọn representation phù hợp.

### `Map.copyOf` không đóng băng value mutable

```java
import java.util.HashMap;
import java.util.Map;

StringBuilder value = new StringBuilder("x");
Map<String, StringBuilder> original =
    new HashMap<>();

original.put("key", value);

Map<String, StringBuilder> copied =
    Map.copyOf(original);

value.append("y");

System.out.println(copied.get("key")); // xy
```

`Map.copyOf` bảo vệ tập key-value association ở mức map; nó **không tạo bản sao sâu của các value mutable**.

### Mutable key trong HashMap là bẫy lớn

Nếu một key mutable đổi các field dùng cho `equals`/`hashCode` **sau khi đưa vào map**, việc tra cứu có thể không còn hoạt động như mong đợi. Vì vậy các kiểu value bất biến với hash ổn định rất thích hợp để làm key.

## 17. Array: field final vẫn có thể thay phần tử

Mảng Java luôn có thể thay phần tử:

```java
final int[] values = {1, 2, 3};

values[0] = 99; // Hợp lệ.
System.out.println(values[0]); // 99

// Không biên dịch:
// values = new int[] {4, 5, 6};
```

Một kiểu như:

```java
final class Scores {
    private final int[] values;

    Scores(int[] values) {
        this.values = values; // Giữ alias mutable: nguy hiểm.
    }

    int[] getValues() {
        return values; // Lộ alias mutable: nguy hiểm.
    }
}
```

không phải immutable, dù field là `final`.

### Defensive copy cả đầu vào lẫn đầu ra

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutableScores {
    private final int[] values;

    ImmutableScores(int[] source) {
        Objects.requireNonNull(source, "source");
        values = source.clone();
    }

    int[] values() {
        return values.clone();
    }

    int size() {
        return values.length;
    }

    int at(int index) {
        return values[index];
    }
}
```

`clone` trên mảng primitive tạo bản sao cấu trúc và giá trị; vì từng phần tử là `int` nên không có object con mutable phải copy sâu.

```java
int[] original = {1, 2, 3};
ImmutableScores scores = new ImmutableScores(original);

original[0] = 99;
int[] exposed = scores.values();
exposed[1] = 77;

System.out.println(scores.at(0)); // 1
System.out.println(scores.at(1)); // 2
```

Hai phép sửa bên ngoài không thay đổi state nội bộ của `scores`. Nếu đây là `MutableBean[]`, `clone` chỉ copy các **tham chiếu phần tử**, chưa đủ để tạo bất biến sâu.

## 18. `Date` mutable và `Instant` immutable

`java.util.Date` là một kiểu mutable:

```java
import java.util.Date;

Date createdAt = new Date(1000L);
Date alias = createdAt;

createdAt.setTime(2000L);

System.out.println(alias.getTime()); // 2000
```

Nếu một class nhận và lưu trực tiếp `Date`, nó có thể bị caller sửa gián tiếp.

### Phòng vệ nếu buộc dùng Date

```java
import java.util.Date;
import java.util.Objects;

final class LegacyEvent {
    private final Date occurredAt;

    LegacyEvent(Date when) {
        Objects.requireNonNull(when);
        occurredAt = new Date(when.getTime());
    }

    Date occurredAt() {
        return new Date(occurredAt.getTime());
    }
}
```

Cách này tạo bản sao lúc nhận và lúc trả, nhưng có chi phí cấp phát. Khi có quyền chọn API mới, `Instant` trong `java.time` là lựa chọn immutable thường rõ nghĩa hơn cho thời điểm:

```java
record Event(java.time.Instant occurredAt) {
    Event {
        java.util.Objects.requireNonNull(occurredAt);
    }
}
```

Dù `Instant` immutable, **hàm tự gọi `Instant.now()` vẫn không thuần** vì đọc đồng hồ ngoài. Immutability của giá trị không tự loại bỏ hiệu ứng lúc lấy giá trị đó.

## 19. Bất biến sâu là hợp đồng của toàn bộ đồ thị

Một class có thể giữ List của records, mỗi record lại có Map hoặc Date:

```text
Portfolio
  └── List<Account>
        ├── Account.id : String
        └── Account.positions : Map<String, MutablePosition>
                                 └── quantity có setter
```

`final Portfolio.accounts` hoặc `List.copyOf(accounts)` chưa khóa được `MutablePosition.quantity`. Muốn gọi `Portfolio` là **bất biến sâu theo hợp đồng**, phải theo đến tận các thành phần quan sát được.

### Sơ đồ ownership

```mermaid
flowchart LR
  A["Caller: mutable accounts"] --> B["[Boundary] copy + map"]
  B --> C["List<AccountValue>"]
  C --> D["AccountValue"]
  D --> E["Map<Symbol,PositionValue>"]
  E --> F["Primitive/String/value only"]
```

Một quy trình thường áp dụng:

1. Xác định **trạng thái miền** thực sự cần giữ.
2. Ánh xạ bean mutable thành record/final value class.
3. Tạo bản sao collection ngoài.
4. Với Map/Set/List lồng nhau, tiếp tục snapshot từng lớp cần thiết.
5. Không để setter, array hoặc `Date` mutable đi xuyên vào lõi.
6. Không để accessor trả reference có thể sửa state nội bộ.
7. Kiểm thử thay đổi dữ liệu nguồn và dữ liệu trả ra đều không ảnh hưởng value snapshot.

### Vấn đề chu kỳ và shared reference

Deep copy cả một object graph lớn, có chu kỳ hoặc shared reference có thể phức tạp: phải bảo toàn hay phá alias theo contract, xử lý vòng lặp và tránh sao chép dư. **Bất biến không đòi deep-copy một cách mù quáng**; thiết kế tốt thường **chuyển thành một value model nhỏ hơn**, chỉ giữ field cần cho nghiệp vụ.

## 20. Cập nhật theo phong cách hàm: tạo giá trị mới

Trong mô hình mutable, một thao tác thường sửa object đã có:

```java
final class MutableBalance {
    long cents;

    void deposit(long amountCents) {
        cents += amountCents;
    }
}
```

Hai biến cùng tham chiếu `MutableBalance` sẽ thấy số dư đổi. Với mô hình immutable, thao tác trả về **một giá trị khác**:

```java
record Balance(long cents) {
    Balance {
        if (cents < 0) {
            throw new IllegalArgumentException("Negative balance");
        }
    }

    Balance deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Balance(Math.addExact(cents, amount));
    }
}
```

Dùng:

```java
Balance before = new Balance(1_000L);
Balance after = before.deposit(500L);

System.out.println(before.cents()); // 1000
System.out.println(after.cents());  // 1500
```

`deposit` ở đây là **phép biến đổi giá trị số dư**, không phải thao tác gửi tiền vào ngân hàng thật. Nếu cần cập nhật tài khoản trong database, phần đọc/ghi và kiểm tra concurrency vẫn thuộc một boundary effectful.

### Phân biệt update value với thay đổi tên biến

```java
Balance current = new Balance(1_000L);
current = current.deposit(500L);
```

`current` bị **gán lại** để trỏ đến một đối tượng giá trị khác, nhưng **giá trị Balance cũ không bị sửa**. Do đó:

- **Immutability** không bắt buộc mọi biến trong chương trình đều là `final`.
- Một chương trình có thể dùng local variable được gán lại để điều phối nhiều giá trị bất biến.
- Điều quan trọng là không sửa state được chia sẻ ngầm giữa các caller.

Nếu muốn truyền rõ các phiên bản:

```java
final Balance initial = new Balance(1_000L);
final Balance updated = initial.deposit(500L);
```

Cách thứ hai có thể dễ truy dấu hơn trong logic nghiệp vụ, nhưng không phải luôn cần thiết.

## 21. “Wither” và copy-on-write ở value object

Một cách cập nhật record là tạo record mới với một field được thay:

```java
record Profile(String name, String city, int rank) {
    Profile {
        if (name == null || name.isBlank()
                || city == null || city.isBlank()
                || rank < 0) {
            throw new IllegalArgumentException("Invalid profile");
        }
    }

    Profile withCity(String newCity) {
        return new Profile(name, newCity, rank);
    }

    Profile promote() {
        return new Profile(name, city, Math.addExact(rank, 1));
    }
}
```

Ví dụ:

```java
Profile oldProfile = new Profile("An", "Hà Nội", 2);
Profile moved = oldProfile.withCity("Đà Nẵng");

System.out.println(oldProfile.city()); // Hà Nội
System.out.println(moved.city());      // Đà Nẵng
```

Đây đôi khi được gọi là **wither**: thay vì setter `setCity`, phương thức `withCity` trả giá trị mới.

### Khi nào phù hợp?

- Giá trị dùng làm snapshot, cache key hoặc dữ liệu sự kiện.
- Mô hình cần so sánh trước/sau.
- Nhiều hàm miền cùng sử dụng dữ liệu mà không muốn thay đổi ngầm.
- Trạng thái cần được truyền tường minh trong một chuỗi phép biến đổi.

### Khi nào cần cân nhắc?

Nếu object có hàng trăm field, viết thủ công quá nhiều `withX` có thể tốn mã và dễ lỗi. Có thể nhóm dữ liệu theo value object nhỏ hơn, dùng builder tạo snapshot, hoặc thư viện code generation phù hợp. **Không đổi sang mutable bean chỉ vì một record dài**, nhưng cũng không dựng một đồ thị đối tượng bất biến quá rườm rà khi nghiệp vụ không cần.

## 22. Copy-on-write và chi phí sao chép collection

Một cách cập nhật List bất biến là tạo List mới:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> appendName(
        List<String> original, String newName) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException("Blank name");
    }

    ArrayList<String> copy = new ArrayList<>(original);
    copy.add(newName);

    return List.copyOf(copy);
}
```

`appendName` giữ `original` không thay đổi và trả một List mới. Với List kích thước \(n\), cách trên phải sao chép cấu trúc khoảng \(O(n)\) phần tử tham chiếu.

```java
List<String> before = List.of("An", "Bình");
List<String> after = appendName(before, "Chi");

System.out.println(before); // [An, Bình]
System.out.println(after);  // [An, Bình, Chi]
```

### Đổi chi phí lấy khả năng suy luận

Một List được dùng lâu dài và chỉ cập nhật thỉnh thoảng có thể hoàn toàn phù hợp với copy-on-write.

Ngược lại, nếu mỗi bước thêm một phần tử vào List dài rồi copy lại toàn bộ, nhiều lần append có thể trở nên rất tốn CPU và bộ nhớ:

```java
List<Integer> values = List.of();

for (int n = 0; n < 10_000; n++) {
    ArrayList<Integer> next = new ArrayList<>(values);
    next.add(n);
    values = List.copyOf(next);
}
```

Ví dụ này minh họa **chi phí sao chép lặp lại**, không phải cách được khuyến nghị cho tập dữ liệu lớn. Nếu hàm cần dựng một List kết quả, hãy dùng **mutable builder cục bộ** rồi tạo snapshot **một lần** ở cuối.

## 23. Mutation cục bộ không rò có thể phục vụ API bất biến

Một hàm không nhất thiết phải viết mọi phép tính bằng đệ quy hoặc nhiều bước `map` để có ngữ nghĩa thuần ở cấp API.

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> source) {
    ArrayList<Integer> local = new ArrayList<>();

    for (int value : source) {
        local.add(Math.multiplyExact(value, value));
    }

    return List.copyOf(local);
}
```

`local` có thể được sửa trong lúc tính nhưng:

- Nó được tạo trong phạm vi hàm.
- Không tham chiếu tới một collection có thể sửa của caller.
- Không bị lộ ra trước khi biến thành kết quả không sửa được.
- Hàm không sửa `source`.
- Với nguồn ổn định và số trong miền hợp lệ, kết quả xác định theo input.

Điều này phù hợp tinh thần **functional core**: giao diện và nghĩa của phép tính không lộ side effect ngoài. **Mutation nội bộ có ownership rõ** có thể là một kỹ thuật hiệu quả.

### Mutation được phép và không được phép

```java
// Được nếu chỉ dùng trong phạm vi local:
ArrayList<String> builder = new ArrayList<>();

// Không nên trong pure core:
sharedGlobalList.add("processed");

// Không nên khi đây là dữ liệu của caller:
inputList.sort(...);

// Không nên trong callback Stream với state chia sẻ:
stream.map(x -> {
    externalCounter.incrementAndGet();
    return x * 2;
});
```

Phải phân biệt **phép sửa object cục bộ** với **tác dụng phụ quan sát được ở bên ngoài**.

## 24. Persistent data structure và structural sharing

Một **persistent data structure** giữ được phiên bản cũ sau khi tạo phiên bản mới, thường bằng cách **chia sẻ các phần cấu trúc không đổi** thay vì sao chép mọi phần tử.

```text
Phiên bản A: Root A ── Node 1 ── Node 2 ── Node 3
                          │
                          └── Branch X

Phiên bản B: Root B ── Node 1' ── Node 2' ── Node 3
                                             (chia sẻ)
                          │
                          └── Branch X
                              (chia sẻ)
```

Trong một cây cân bằng hoặc vector trie persistent, cập nhật một phần tử thường tạo vài node mới trên đường tới phần tử đó, còn phần lớn node khác có thể được dùng chung theo hợp đồng immutable.

### Ưu và nhược

| Tiêu chí | Copy toàn bộ List | Persistent collection |
| --- | --- | --- |
| Giữ bản cũ | Có | Có |
| Số tham chiếu cần sao chép mỗi lần thay đổi | Thường \(O(n)\) trong cách copy List | Thường ít hơn nếu cấu trúc được thiết kế phù hợp |
| Truy cập tuần tự | Thường hiệu quả, bộ nhớ liên tục hơn | Phụ thuộc cấu trúc thư viện |
| Random access | ArrayList thường \(O(1)\) | Tùy loại cấu trúc và độ sâu |
| Allocation | Thường một collection/buffer mới lớn | Nhiều node nhỏ trên đường cập nhật |
| Dependency | Java SE | Có thể cần thư viện ngoài |
| Độ đơn giản API | Rất quen thuộc | Cần học contract/thao tác |

**Không có bảo đảm persistent collection luôn nhanh hơn**. Cần xét pattern truy cập (append, random access, lookup, iteration), tỷ lệ đọc/ghi, memory footprint và sự trưởng thành của thư viện.

### Structural sharing an toàn khi nào?

Chia sẻ một node chỉ an toàn cho bất biến nếu **node đó không bị sửa qua một alias khác**. Nếu persistent list giữ một JavaBean mutable làm phần tử, version A và B vẫn có thể quan sát bean đổi. Bản thân persistence cấu trúc collection không làm object con bất biến.

## 25. Bất biến và hàm thuần: mối liên hệ, không đồng nhất

Hàm thuần có hai điều kiện: đầu ra chỉ phụ thuộc giá trị input; gọi hàm không có side effect quan sát được.

Một giá trị bất biến giúp bảo đảm input **không đổi sau khi được tạo**, khiến việc suy luận dễ hơn. Nhưng bất biến **không tự làm mọi phương thức thành thuần**.

```java
import java.time.Instant;

record AuditStamp(String id, Instant createdAt) {}

static AuditStamp makeStamp(String id) {
    // Không thuần dù AuditStamp là immutable.
    return new AuditStamp(id, Instant.now());
}
```

`makeStamp` đọc đồng hồ hệ thống, nên cùng `id` có thể trả các `createdAt` khác nhau.

Biến thành phép tính thuần:

```java
static AuditStamp makeStamp(String id, Instant now) {
    return new AuditStamp(id, now);
}
```

`now` được lấy ở tầng có hiệu ứng rồi truyền vào phần lõi như một giá trị.

### Hàm thuần không buộc return đúng một instance

```java
record Vector2(int x, int y) {}

static Vector2 shift(Vector2 v, int dx, int dy) {
    return new Vector2(
        Math.addExact(v.x(), dx),
        Math.addExact(v.y(), dy)
    );
}
```

Mỗi lần có thể tạo object mới nhưng kết quả tương đương theo `equals` cho cùng input. **Không được lấy `==` giữa hai value object làm quy tắc miền** khi mục tiêu là referential transparency theo giá trị.

## 26. Bất biến và hợp thành hàm

Khi các bước nhận và trả giá trị bất biến, ta dễ ghép mà không sợ bước sau làm thay đổi dữ liệu đầu vào của bước trước:

```java
import java.util.function.Function;

record TextValue(String content) {
    TextValue {
        if (content == null) {
            throw new IllegalArgumentException("Null text");
        }
    }
}

Function<TextValue, TextValue> trim =
    text -> new TextValue(text.content().strip());

Function<TextValue, TextValue> upper =
    text -> new TextValue(text.content().toUpperCase(
        java.util.Locale.ROOT
    ));

Function<TextValue, TextValue> pipeline =
    trim.andThen(upper);

TextValue source = new TextValue("  java  ");
TextValue result = pipeline.apply(source);

System.out.println(source.content()); // "  java  "
System.out.println(result.content()); // JAVA
```

Ở đây:

- `trim` tạo một `TextValue` mới.
- `upper` nhận kết quả bước trước và tạo giá trị mới.
- Không bước nào sửa `source`.
- Caller có thể test từng hàm và pipeline tổng.

### Functor, Monad và các giá trị bất biến

Trong kiểu container như `Optional<T>`:

```java
java.util.Optional<TextValue> maybe =
    java.util.Optional.of(source);

java.util.Optional<TextValue> transformed =
    maybe.map(trim).map(upper);
```

Các phép `map` và `flatMap` mô tả **cách biến đổi giá trị trong ngữ cảnh**. Chúng không tự biến callback có side effect thành thuần; và `Optional<TextValue>` không tự bảo đảm bất biến sâu nếu `TextValue` chứa phần tử mutable.

Các luật Functor/Monad giúp suy luận về hợp thành **khi callback và kiểu dữ liệu tuân hợp đồng phù hợp**. Tính bất biến làm những giả định này dễ thực hiện và kiểm chứng hơn.

## 27. Bất biến và đệ quy/đánh giá lười

Một hàm đệ quy có thể truyền trạng thái như giá trị thay vì sửa biến dùng chung:

```java
static long factorial(int n) {
    if (n < 0 || n > 20) {
        throw new IllegalArgumentException("Invalid n");
    }
    return n <= 1 ? 1L : Math.multiplyExact(n, factorial(n - 1));
}
```

Không có counter global; các bước dựa trên input ở từng lời gọi. Tuy nhiên, Java **không cam kết tail-call optimization** và đệ quy sâu có thể tràn stack. Sử dụng vòng lặp với accumulator cục bộ cũng có thể giữ hợp đồng thuần.

### Lazy evaluation không xóa rủi ro mutable source

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> mutable = new ArrayList<>(
    List.of(1, 2, 3)
);

var pipeline = mutable.stream()
    .map(n -> n * 2);

mutable.add(4);

List<Integer> result = pipeline.toList();
```

Kết quả có thể quan sát List đã bị sửa **trước khi terminal operation khởi động**, tùy cơ chế tạo nguồn và các đặc điểm Stream; không nên coi việc tạo pipeline là chụp snapshot các giá trị. Nếu pipeline chạy trong khi source bị sửa không đúng hợp đồng, có thể xảy ra hành vi không xác định theo Stream API, bao gồm ngoại lệ hoặc kết quả khó dự đoán.

Muốn có đầu vào ổn định cho pipeline:

```java
List<Integer> snapshot = List.copyOf(mutable);

List<Integer> stableResult = snapshot.stream()
    .map(n -> n * 2)
    .toList();
```

Ở ví dụ này, `Integer` bất biến nên snapshot cấu trúc List đủ giúp biểu diễn giá trị ổn định. **Đừng giấu I/O hoặc mutation trong callback `map`/`peek`** vì lazy/short-circuit có thể làm chúng không chạy theo số lần kỳ vọng.

## 28. Bất biến hỗ trợ concurrency nhưng không thay transaction

Một value object thực sự bất biến có thể được **đọc đồng thời** mà không cần khóa để bảo vệ việc thay đổi chính object ấy.

```java
record Point(int x, int y) {}

Point shared = new Point(2, 3);

// Sau khi object được công bố an toàn, nhiều thread
// có thể đọc x, y mà không gây race trên các field đó.
```

Tuy nhiên, **bất biến của object** và **an toàn công bố object (safe publication)** là hai vấn đề liên quan nhưng không giống nhau.

### Java Memory Model và final field

Trong Java, `final` field có những bảo đảm đặc biệt về khởi tạo khi object được xây đúng cách, đặc biệt nếu không để `this` escape khỏi constructor. Nhưng điều đó không thay mọi quy tắc **happens-before** cần thiết cho việc chia sẻ reference, và không khiến object mà final field trỏ đến trở thành immutable.

Để công bố dữ liệu mới cho các thread khác, sử dụng cơ chế phù hợp như `volatile` reference, synchronization hoặc các tiện ích trong `java.util.concurrent`.

```java
final class ConfigHolder {
    private volatile Config current =
        new Config(10, "standard");

    record Config(int retries, String mode) {}

    Config current() {
        return current;
    }

    void replace(Config next) {
        current = java.util.Objects.requireNonNull(next);
    }
}
```

Ý nghĩa:

- Mỗi `Config` là một value record bất biến.
- Reader lấy **một snapshot reference** rồi dùng nó.
- Writer thay reference `volatile`; reader có thể thấy một Config cũ hoặc mới theo thứ tự bộ nhớ được phép.
- Không có thao tác sửa từng field của Config cũ.

`volatile` phù hợp cho công bố và đọc một snapshot reference. Nó không tự tạo một transaction nhiều thực thể, không bảo đảm cập nhật có điều kiện trước writer cạnh tranh và không thay thế cơ chế snapshot nhất quán của database.

## 29. Bất biến không đồng nghĩa dữ liệu luôn mới nhất

Một snapshot từ DB có thể là giá trị bất biến nhưng **đã cũ ngay sau khi đọc**.

```text
T0: Reader lấy Snapshot(version=7, price=100)
T1: Writer cập nhật DB thành version=8, price=120
T2: Reader vẫn tính toán trên Snapshot(version=7, price=100)
```

Phép tính trên snapshot có thể **thuần và xác định**, nhưng quyết định ghi dựa trên snapshot ấy có thể không còn hợp lệ.

Sơ đồ thiết kế cần thể hiện:

```mermaid
flowchart LR
  A["[R] DB load"] --> B["[V] Snapshot version 7"]
  B --> C["[P] Decide"]
  C --> D["[W] Save if version still 7"]
  D --> E{"[C] Compare version"}
  E -->|Matched| F["Committed"]
  E -->|Mismatch| G["Conflict / reload"]
```

Ghi có điều kiện cần được thực hiện **nguyên tử ở nơi lưu trữ**. Nếu check version rồi update không điều kiện ở hai bước riêng, một writer khác có thể chen vào giữa.

**Tính bất biến làm rõ tính toán; consistency cần hợp đồng đọc/ghi riêng.**

## 30. Bất biến và giá trị dùng làm Map key

Một giá trị bất biến có `equals`/`hashCode` ổn định rất thích hợp làm key:

```java
import java.util.HashMap;
import java.util.Map;

record Coordinate(int row, int column) {}

Map<Coordinate, String> labels = new HashMap<>();

Coordinate position = new Coordinate(2, 3);
labels.put(position, "Desk-A");

System.out.println(
    labels.get(new Coordinate(2, 3))
); // Desk-A
```

Hai record `Coordinate` khác instance nhưng bằng nhau theo giá trị, nên cùng key logic.

### Key mutable gây lỗi khó tìm

```java
final class MutableKey {
    int id;

    MutableKey(int id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
            && id == other.id;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(id);
    }
}
```

`MutableKey` có thể biên dịch trong Java 17+. Nếu đưa key vào `HashMap` rồi sửa `id`, hash code thay đổi và map có thể không tìm được key tại vị trí đã lưu trước đó. **Không sửa các field dùng cho equality/hash sau khi đưa object vào hashed collection.**

### Comparator và thứ tự

Một `TreeSet`/`TreeMap` dùng comparator thay vì hash. Nếu comparator đọc field mutable, thứ tự nội bộ có thể không còn phù hợp sau khi field thay đổi. Dùng value object bất biến giúp giữ thứ tự ổn định, nhưng comparator vẫn phải tuân tính đối xứng dấu, bắc cầu và những luật hợp đồng khác.

## 31. Bất biến và caching/memoization

Với hàm thuần:

\[
f(x)=y,
\]

kết quả có thể được tái sử dụng cho cùng giá trị `x` mà không cần đọc lại trạng thái ngoài.

```java
import java.util.HashMap;
import java.util.Map;

final class SquareCache {
    private final Map<Integer, Long> memo =
        new HashMap<>();

    long square(int n) {
        return memo.computeIfAbsent(
            n,
            value -> (long) value * value
        );
    }
}
```

Cache bên trong là mutable nên method `square` **không phải phép toán hoàn toàn không có state mutation khi xét toàn implementation**; nhưng nếu cache là chi tiết đóng gói an toàn và chỉ ảnh hưởng chi phí, ngữ nghĩa giá trị có thể vẫn giống hàm thuần `(long)n*n`.

### Không memoize hàm đọc môi trường bằng key thiếu thông tin

```java
// Không phải pure function nếu giá lấy từ trạng thái DB hiện tại:
// priceCache.computeIfAbsent(productId, repository::loadPrice);
```

Khi giá DB thay đổi, cùng `productId` không còn tương ứng một giá trị cố định. Cache cần version, TTL, invalidation hoặc chính sách nhất quán thích hợp.

Ngoài ra, cache có thể tăng **retained heap**, cần thread safety và xử lý đối tượng key/value mutable. Không dùng memoization như một bằng chứng rằng hàm đã được làm thuần.

## 32. Ranh giới mô hình miền và hạ tầng

Một entity của ORM, đối tượng request framework hoặc SDK bean có thể mutable để phục vụ lifecycle.

```text
HTTP / Database / SDK (có thể mutable, I/O)
                |
                v
       [Boundary] đọc + validate
                |
                v
      [Value] Domain snapshot
                |
                v
      [Pure] calculate / decide
                |
                v
      [Value] New snapshot / command
                |
                v
       [Boundary] save / publish
```

Mô hình này thường gọi là **Functional Core / Imperative Shell**:

- **Core**: giá trị immutable, hàm thuần, phép hợp thành, domain invariants.
- **Shell**: đọc clock, random, DB, file, HTTP, logging, transaction, retry.
- **Boundary**: chuyển mutable/live state thành snapshot có ownership rõ.

### Không mâu thuẫn với OOP

OOP vẫn hữu ích cho encapsulation, polymorphism và phân chia trách nhiệm. Một class immutable với method `withX` là một đối tượng theo OOP, đồng thời phù hợp với phong cách hàm.

Không bắt buộc mọi class nghiệp vụ là record; đôi khi cần một class có constructor private, factory, validation và method kiểm soát invariants. **Tính bất biến là đặc tính thiết kế, không phải đặc quyền một cú pháp.**

## 33. Chương trình Java 17 hoàn chỉnh: giỏ hàng bất biến

Bài lab dưới đây tạo một giỏ hàng **bất biến theo giá trị**. Có thể đặt toàn bộ vào file `ImmutableBasketDemo.java` và biên dịch bằng Java 17+.

### Hợp đồng

- SKU không trống, `quantity` dương, `unitPriceCents` không âm.
- `Basket.lines` giữ List không sửa được và các phần tử `Line` bất biến.
- Cập nhật số lượng trả **Basket mới**.
- Giỏ hàng cũ **không đổi**.
- Tính tổng bằng `Math.multiplyExact`/`Math.addExact` để không âm thầm tràn `long`.
- Bộ lọc/tổng hợp không đọc đồng hồ hay database và không sửa shared state.
- Khi xây giỏ từ nguồn mutable, việc sửa nguồn sau đó không ảnh hưởng snapshot.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class ImmutableBasketDemo {

    record Line(
            String sku,
            int quantity,
            long unitPriceCents) {

        Line {
            sku = Objects.requireNonNull(sku, "sku").strip();

            if (sku.isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }

        Line withQuantity(int nextQuantity) {
            return new Line(sku, nextQuantity, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Basket(String id, List<Line> lines) {
        Basket {
            id = Objects.requireNonNull(id, "id").strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("Blank id");
            }

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );

            Set<String> seen = new java.util.HashSet<>();
            for (Line line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }
        }

        Basket withQuantity(String sku, int nextQuantity) {
            Objects.requireNonNull(sku, "sku");
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }

            ArrayList<Line> updated =
                new ArrayList<>(lines.size());
            boolean found = false;

            for (Line line : lines) {
                if (line.sku().equals(sku)) {
                    updated.add(
                        line.withQuantity(nextQuantity)
                    );
                    found = true;
                } else {
                    updated.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
                );
            }

            return new Basket(id, updated);
        }

        Basket add(Line newLine) {
            Objects.requireNonNull(newLine, "newLine");

            ArrayList<Line> updated =
                new ArrayList<>(lines);
            updated.add(newLine);

            // Constructor sẽ validate duplicate SKU.
            return new Basket(id, updated);
        }

        long totalCents() {
            long total = 0L;

            for (Line line : lines) {
                total = Math.addExact(
                    total,
                    line.amountCents()
                );
            }

            return total;
        }
    }

    public static void main(String[] args) {
        ArrayList<Line> mutableSource =
            new ArrayList<>();

        mutableSource.add(new Line("BOOK", 2, 15_000L));
        mutableSource.add(new Line("PEN", 1, 10_000L));

        Basket original = new Basket(
            "B-1", mutableSource
        );

        // Caller thay đổi nguồn sau khi Basket đã tạo.
        mutableSource.clear();

        System.out.println(original.lines().size()); // 2
        System.out.println(original.totalCents());    // 40000

        Basket changed =
            original.withQuantity("BOOK", 3);

        System.out.println(original.totalCents()); // 40000
        System.out.println(changed.totalCents());  // 55000

        Basket extended =
            changed.add(new Line("RULER", 1, 5_000L));

        System.out.println(extended.totalCents()); // 60000
        System.out.println(original.lines().size()); // 2
        System.out.println(changed.lines().size());  // 2
        System.out.println(extended.lines().size()); // 3

        // Nếu gọi original.lines().clear(), sẽ ném
        // UnsupportedOperationException.
    }
}
```

### Vì sao demo bất biến theo mô hình miền?

- `Line` chỉ chứa `String` và primitive; không có field mutable.
- `Basket` chỉ chứa `String` và List snapshot các `Line` bất biến.
- `Basket` không có setter; mọi thao tác cập nhật trả Basket mới.
- `List.copyOf` ngăn caller sửa cấu trúc qua accessor `lines()`.
- `mutableSource.clear()` không đổi List bên trong Basket.
- `withQuantity` và `add` chỉ sửa `ArrayList` mới được tạo cục bộ, không chạm `original.lines`.
- `Math.*Exact` làm tràn `long` trở thành ngoại lệ thay vì âm thầm đổi tổng.

### Những điều demo không hứa

- Không thực hiện transaction; một Basket mới không tự được lưu vào DB.
- Không bảo đảm snapshot mới nhất nếu dữ liệu nguồn từ cache/ORM thay đổi.
- Không giải quyết xung đột khi hai writer cập nhật cùng giỏ hàng.
- Không tự tạo idempotency cho lệnh thanh toán hoặc gửi sự kiện.
- Không loại bỏ mọi allocation; mỗi cập nhật có thể cần List mới.
- Nếu thêm một component mutable vào `Line`, phải xem lại bất biến sâu.

## 34. JUnit 5: kiểm thử bất biến và aliasing

JUnit 5 là thư viện kiểm thử **ngoài Java SE**, cần dependency tương ứng trong dự án. Test minh họa giả định cùng package với `ImmutableBasketDemo`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableBasketDemoTest {

    @Test
    void sourceMutationDoesNotChangeBasket() {
        ArrayList<ImmutableBasketDemo.Line> input =
            new ArrayList<>();

        input.add(
            new ImmutableBasketDemo.Line("BOOK", 2, 100L)
        );

        var basket = new ImmutableBasketDemo.Basket(
            "B-1", input
        );

        input.clear();

        assertEquals(1, basket.lines().size());
        assertEquals(200L, basket.totalCents());
    }

    @Test
    void updateDoesNotModifyOriginal() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "BOOK", 2, 100L
                )
            )
        );

        var updated = basket.withQuantity("BOOK", 3);

        assertEquals(200L, basket.totalCents());
        assertEquals(300L, updated.totalCents());
        assertNotSame(basket, updated);
        assertEquals(1, basket.lines().size());
    }

    @Test
    void accessorDoesNotExposeMutableList() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line("A", 1, 5L)
            )
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> basket.lines().clear()
        );

        assertEquals(5L, basket.totalCents());
    }

    @Test
    void duplicateSkuIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new ImmutableBasketDemo.Basket(
                "B-1",
                List.of(
                    new ImmutableBasketDemo.Line("A", 1, 5L),
                    new ImmutableBasketDemo.Line("A", 2, 7L)
                )
            )
        );
    }

    @Test
    void arithmeticOverflowIsDetected() {
        var basket = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "A", 2, Long.MAX_VALUE
                )
            )
        );

        assertThrows(
            ArithmeticException.class,
            basket::totalCents
        );
    }
}
```

### Bốn lớp kiểm thử cần phân biệt

1. **Giá trị:** kết quả phép tính đúng và ổn định với cùng input.
2. **Không sửa nguồn:** bản Basket cũ và List input vẫn giữ nội dung như trước.
3. **Không rò mutable state:** sửa collection nhận từ accessor bị từ chối, hoặc không ảnh hưởng object.
4. **Bất biến miền:** SKU trùng, số lượng âm/0, giá âm và overflow đều được xử lý theo contract.

Một test lặp lại hàm hai lần và nhận cùng output **không đủ để chứng minh purity** nếu hàm vẫn có thể ghi log hoặc tăng counter. Cần xét cả tác dụng phụ và dependency của implementation.

## 35. Property-based testing và các luật cập nhật

Với một thao tác cập nhật không sửa bản cũ, có thể kiểm tra:

\[
update(original,change) = updated
\]

và đồng thời:

\[
observe(original)_{\text{sau}}=
observe(original)_{\text{trước}}.
\]

Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class BasketLawTest {
    @Test
    void updatingOneLineDoesNotChangeOtherLine() {
        var original = new ImmutableBasketDemo.Basket(
            "B-1",
            List.of(
                new ImmutableBasketDemo.Line(
                    "A", 1, 10L
                ),
                new ImmutableBasketDemo.Line(
                    "B", 2, 20L
                )
            )
        );

        var snapshot = List.copyOf(original.lines());
        var next = original.withQuantity("A", 3);

        assertEquals(snapshot, original.lines());
        assertEquals(2, next.lines().get(1).quantity());
        assertEquals(1, original.lines().get(0).quantity());
        assertEquals(3, next.lines().get(0).quantity());
    }
}
```

### Dùng generator có giới hạn hợp lệ

Một property-based framework như jqwik có thể sinh Basket với các SKU duy nhất, số lượng dương và giá trong miền không gây tràn. Khi có overflow, cần kiểm tra **nhánh lỗi đúng**, không tự xem exception là lỗi implementation.

Các property hữu ích:

- Cập nhật một SKU không đổi các SKU khác.
- Tổng sau cập nhật bằng tổng cũ trừ tiền dòng cũ cộng tiền dòng mới, trong miền số học chính xác.
- Xóa hoặc thêm phần tử ở một phiên bản không làm phiên bản cũ đổi.
- Cùng snapshot và cùng thao tác trả kết quả `equals`.
- Constructor không giữ alias cho phép sửa cấu trúc.
- Các bản sao có equality/hashCode ổn định theo component.

**Lưu ý:** generator sinh dữ liệu không hợp lệ chỉ kiểm tra validation, không kiểm tra luật cập nhật. Cần generator cho cả hai loại test, mỗi loại có mục tiêu riêng.

## 36. Những đánh đổi cần đánh giá trước khi chọn immutable

| Khía cạnh | Giá trị bất biến | Mutable object có kiểm soát |
| --- | --- | --- |
| Suy luận và debug | Dễ theo dõi phiên bản trước/sau | Cần biết ai đã sửa và khi nào |
| Hợp thành hàm | Thường dễ an toàn hơn | Có nguy cơ callback sửa input |
| Caching và Map key | Hash/equality ổn định nếu thiết kế đúng | Key có thể đổi sau lưu |
| Concurrency | Giảm nhu cầu khóa trên state của value | Cần ownership/đồng bộ |
| Cập nhật | Tạo giá trị/cấu trúc mới | Sửa tại chỗ có thể ít copy |
| Allocation | Có thể cao với copy toàn bộ | Có thể thấp hơn cho cập nhật lặp |
| Truyền dữ liệu qua tầng | Snapshot rõ ràng | Rủi ro alias/lazy state |
| Dữ liệu rất lớn | Persistent structure/chunking có thể phù hợp | Buffer mutable cục bộ có thể hiệu quả |
| ORM/SDK | Thường cần adapter mapping | Entity lifecycle có thể được framework hỗ trợ trực tiếp |
| Bảo trì | Ít trạng thái ẩn hơn | Cần quy tắc sửa và quản lý vòng đời rõ |

**Không có lựa chọn đúng cho mọi use case**. Một thuật toán xây dữ liệu lớn trong một thread có thể dùng builder mutable cục bộ rồi đóng băng ở ranh giới. Một cache tối ưu hiệu năng có thể giữ mutable state được đồng bộ rõ. Mục tiêu là **giữ hiệu ứng có chủ đích, tránh chia sẻ quyền sửa không kiểm soát**.

### Có cần tối ưu ngay?

Trước khi thay List copy bằng một persistent collection:

1. Xác định bottleneck thực: throughput, latency, GC hay retained heap.
2. Đo số lần cập nhật và kích thước collection.
3. So sánh các lựa chọn trên cùng workload.
4. Kiểm tra correctness và hợp đồng bất biến vẫn giữ.
5. Cân nhắc dependency và độ rõ code.

Tối ưu phần mềm bằng số liệu, không bằng nhãn “functional luôn nhanh” hoặc “immutable luôn tốn tài nguyên”.

## 37. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`final List` là List không sửa được” | Chỉ reference biến không gán lại; list vẫn có thể mutable |
| “`final class` là class bất biến” | Class có thể chứa field mutable và mutator |
| “`record` mặc nhiên deep immutable” | Record component reference có thể trỏ tới object mutable |
| “`effectively final` làm callback thuần” | Lambda vẫn có thể sửa object capture hoặc gọi I/O |
| “Không có setter thì không thể bị sửa” | Accessor có thể trả alias mutable |
| “`Collections.unmodifiableList` là snapshot” | Nó là view có thể phản ánh backing list thay đổi |
| “`List.copyOf` deep-copy mọi phần tử” | Chỉ snapshot cấu trúc List, không clone bean |
| “`List.copyOf` luôn tạo object mới” | Có thể tái sử dụng immutable input phù hợp |
| “`Stream.toList` giống `Collectors.toList` mọi mặt” | Hai API có hợp đồng khả năng sửa và null khác nhau |
| “`List.of` luôn có encounter order nghiệp vụ bất kỳ” | List giữ thứ tự phần tử; nhưng đừng suy thứ tự từ Set/Map |
| “`Map.copyOf` làm value mutable bất biến” | Value mutable vẫn có thể thay đổi qua alias |
| “`StringBuilder` là bất biến vì String bất biến” | StringBuilder mutable; chỉ `toString` tạo String value |
| “Mọi mutation bên trong đều làm mất purity miền” | Local mutation kín có thể phù hợp với hợp đồng giá trị |
| “Cập nhật immutable nghĩa là không thể gán lại biến” | Có thể gán biến sang object mới mà không sửa object cũ |
| “Immutable không thể chia sẻ cấu trúc” | Persistent structures chia sẻ node bất biến an toàn |
| “Immutable luôn an toàn đa luồng trong mọi hệ thống” | Cần safe publication và consistency với state ngoài |
| “Đối tượng bất biến là dữ liệu mới nhất” | Snapshot có thể stale |
| “Dùng immutable thì không còn transaction” | DB writes vẫn cần isolation/version/idempotency |
| “Immutable tự làm mọi hàm thành pure” | Hàm có thể đọc clock, random, DB hoặc ghi log |
| “Immutable luôn nhanh hơn/chậm hơn” | Phụ thuộc workload và cấu trúc dữ liệu |
| “Value record dùng `==` thay `equals` được” | `==` so tham chiếu; `equals` thường diễn đạt giá trị |
| “Không dùng `final` nghĩa là object mutable” | Binding có thể đổi nhưng các value được trỏ tới vẫn bất biến |

## 38. Checklist khi thiết kế một value object bất biến

- [ ] Các field có `private` và `final` hoặc nằm trong record?
- [ ] Class có thể bị subclass phá contract không?
- [ ] Constructor có kiểm tra null, miền số, trùng lặp và invariant?
- [ ] Có giữ alias tới List/Map/Set/array/Date/bean mutable đầu vào không?
- [ ] Các phần tử bên trong collection đã là giá trị bất biến chưa?
- [ ] Getter/accessor có lộ array/Date/List mutable không?
- [ ] `List.copyOf` được dùng đúng chỗ; có nhầm với unmodifiable view không?
- [ ] Có xem xét `Collections.unmodifiableList` vẫn phản ánh backing list không?
- [ ] Các thao tác cập nhật có trả object mới thay vì sửa object gốc?
- [ ] Mutation nội bộ, nếu có, có được giới hạn ownership và không rò không?
- [ ] `equals`/`hashCode` có ổn định để dùng làm key/cache không?
- [ ] Nếu share giữa thread, có safe publication và nguồn đầu vào nhất quán?
- [ ] Nếu dùng snapshot DB, có version/isolation khi ghi lại không?
- [ ] Nếu phép tính cần clock/random/I/O, chúng có được đưa ra boundary?
- [ ] Các callback Stream có thuần và không can thiệp state shared?
- [ ] Đã test thay đổi nguồn sau khi tạo và thay đổi dữ liệu accessor trả ra?
- [ ] Đã đo chi phí copy/GC khi xử lý tập dữ liệu lớn?

## 39. Bài tập thực hành

### Bài 1 — `final` và ArrayList

```java
final java.util.List<Integer> xs =
    new java.util.ArrayList<>();

xs.add(3);
```

Câu lệnh `add` có hợp lệ không? Vì sao?

**Đáp án:** Có. `final` ngăn gán lại biến `xs` nhưng List là ArrayList mutable.

### Bài 2 — `final` và mảng

```java
final int[] xs = {1, 2};
xs[0] = 9;
```

Giá trị mảng có thay đổi không?

**Đáp án:** Có. `final` không khóa phần tử mảng.

### Bài 3 — Effectively final

Một lambda capture `List<String> names` rồi gọi `names.add("A")`. Biến `names` không gán lại, callback có pure không?

**Đáp án:** Không. Nó sửa object được capture nên tạo side effect quan sát được.

### Bài 4 — Record và mutable List

`record Team(List<String> members) {}` giữ trực tiếp ArrayList của caller. Sau khi tạo Team, caller thêm phần tử. `team.members()` có đổi không?

**Đáp án:** Có thể đổi vì cả record và caller cùng trỏ tới List mutable. Record không tự defensive copy.

### Bài 5 — Unmodifiable view

Với `view = Collections.unmodifiableList(source)`, nếu `source.add(x)` thì `view` thế nào?

**Đáp án:** View phản ánh thay đổi backing list. Nó không phải snapshot.

### Bài 6 — Snapshot và deep copy

`List.copyOf(List<MutableBean>)` đã đủ để đảm bảo bean không đổi chưa?

**Đáp án:** Chưa. Nó chỉ bảo vệ cấu trúc List. Cần chuyển mỗi bean thành value bất biến hoặc đảm bảo ownership của bean.

### Bài 7 — Array phòng vệ

Một class lưu `final int[] scores` và trả trực tiếp `scores` trong getter. Viết lại để caller không sửa state bên trong.

**Đáp án:** Clone array tại constructor và clone khi trả getter; hoặc chỉ cung cấp accessor trả từng phần tử/summary.

### Bài 8 — Date và Instant

Tại sao `Instant` thường phù hợp hơn `Date` cho immutable domain model?

**Đáp án:** `Instant` bất biến; `Date` mutable và cần defensive copy nếu nhận/trả từ class giá trị.

### Bài 9 — Cập nhật value object

Có `record Point(int x,int y)`. Viết `moveRight` trả Point mới mà không sửa gốc.

**Đáp án:** `Point moveRight(Point p) { return new Point(p.x()+1, p.y()); }`, có thể dùng `Math.addExact` để bắt tràn nếu cần.

### Bài 10 — Gán lại biến nhưng không sửa object

```java
Balance current = new Balance(100);
current = current.deposit(10);
```

Có vi phạm bất biến của `Balance` không?

**Đáp án:** Không. Tên biến được gán lại sang value mới; object cũ vẫn không bị sửa.

### Bài 11 — Local mutation

Một hàm thuần nghiệp vụ có được dùng `ArrayList` cục bộ để tích lũy rồi trả `List.copyOf` không?

**Đáp án:** Có, nếu không rò mutation/shared state và output xác định theo input. Nó có thể là implementation hiệu quả của một phép biến đổi giá trị.

### Bài 12 — Persistent collection

Điểm mạnh của structural sharing là gì? Có tự làm bean mutable bên trong thành bất biến không?

**Đáp án:** Giữ phiên bản cũ và tái sử dụng phần cấu trúc không đổi thay vì sao chép toàn bộ. Nó không thay đổi tính mutable của phần tử.

### Bài 13 — Safe publication

Một object có field `final` nhưng một thread khác đọc tham chiếu chưa được công bố đúng cách. Có nên khẳng định toàn bộ hệ thống không có race không?

**Đáp án:** Không. Cần hiểu Java Memory Model, quy tắc construction và safe publication; hơn nữa source ngoài và các thao tác ghi vẫn có thể race.

### Bài 14 — Snapshot stale

Một DTO bất biến lấy từ DB version 7, sau đó DB thành version 8. Tính toán trên DTO có thể thuần không? Ghi lại có tự an toàn không?

**Đáp án:** Tính toán có thể thuần theo snapshot. Ghi lại cần version check hoặc transaction phù hợp để tránh stale update.

### Bài 15 — HashMap key

Vì sao không nên dùng key mutable mà `hashCode` phụ thuộc field có thể đổi?

**Đáp án:** Sau khi key đổi, hash khác vị trí đã lưu và tra cứu có thể sai. Immutable key giúp hash/equality ổn định.

### Bài 16 — Memoization

Một hàm tính tỷ giá hiện tại theo cặp tiền có pure không? Cache chỉ theo cặp tiền có luôn đúng không?

**Đáp án:** Không thuần nếu đọc tỷ giá live từ DB/API; cache theo cặp tiền thiếu thông tin thời điểm/version, có thể stale. Cần chính sách freshness rõ.

### Bài 17 — Bộ lọc Stream

Một Stream trên List mutable được tạo hôm qua nhưng terminal hôm nay. Có thể coi source đã snapshot từ hôm qua không?

**Đáp án:** Không. Stream thường lazy và không tự tạo snapshot lúc khai báo pipeline. Muốn ổn định, chụp value trước rồi xây Stream từ snapshot.

### Bài 18 — Kiểm thử giỏ hàng

Với `ImmutableBasketDemo`, hãy thêm test chứng minh `withQuantity("BOOK", 3)` không sửa Basket trước đó.

**Đáp án:** Tạo Basket cũ, gọi withQuantity, assert tổng cũ vẫn 40_000 và tổng mới 55_000; cũng so List/Line của bản cũ với snapshot trước cập nhật.

### Bài 19 — Thêm phần tử

Dùng `Basket.add` để thêm SKU trùng SKU đã có. Kết quả mong đợi là gì?

**Đáp án:** Constructor của Basket mới từ chối duplicate SKU bằng `IllegalArgumentException`. Basket cũ không đổi.

### Bài 20 — Đánh đổi hiệu năng

Một chương trình cập nhật một phần tử trong List một triệu phần tử mỗi 5 ms, nhưng mỗi lần đều `new ArrayList<>(original)`. Có nên mặc định giữ copy-on-write toàn bộ?

**Đáp án:** Không. Cần đo allocation/latency, cân nhắc persistent structure, cấu trúc dữ liệu thích hợp, batch update hoặc ownership mutable cục bộ. Vẫn phải bảo toàn hợp đồng dữ liệu và concurrency.

## 40. Tổng kết

**Immutability** nói về **sự ổn định của trạng thái quan sát được**, còn một biến “chỉ được gán một lần” nói về **quy tắc binding của tên biến/tham chiếu**. Trong Java, `final` trên biến, tham số hoặc field ngăn gán lại reference tương ứng nhưng không tự ngăn thay đổi `ArrayList`, mảng, `Date` hoặc bean ở phía sau reference. `final class` và `record` cũng không tự bảo đảm bất biến sâu khi chứa các component mutable.

Để thiết kế value object bất biến, cần **kiểm soát toàn bộ đồ thị tham chiếu và ownership**: validate trong constructor, snapshot dữ liệu mutable khi nhận, không lộ mutable reference khi trả, và cập nhật bằng cách tạo giá trị mới. Phân biệt `List.copyOf` với `Collections.unmodifiableList`; hiểu rằng mọi copy collection thông thường đều là **shallow với phần tử tham chiếu**. Một cấu trúc persistent có thể chia sẻ các node bất biến, nhưng không thể khóa một JavaBean mutable chỉ bằng structural sharing.

Bất biến giúp suy luận về **pure function**, hợp thành, đệ quy, Stream, Functor/Monad, equality, caching và nhiều bài toán concurrency. Nhưng nó **không làm mọi hàm thuần**, không bảo đảm input snapshot được đọc nhất quán, không tự giải quyết safe publication, transaction hoặc dữ liệu stale. Tại ranh giới I/O, clock, random và database vẫn phải có chính sách hiệu ứng rõ ràng.

**Nguyên tắc cuối cùng:** đừng chỉ hỏi “biến có `final` không?”. Hãy hỏi **“giá trị nào thực sự không thể đổi; có ai còn alias để sửa không; bản sao bảo vệ được tới đâu; và thao tác cập nhật tạo giá trị mới hay sửa state dùng chung?”**. Trả lời rõ bốn câu hỏi đó là nền tảng để áp dụng dữ liệu bất biến một cách đúng đắn và thực dụng trong Java.


