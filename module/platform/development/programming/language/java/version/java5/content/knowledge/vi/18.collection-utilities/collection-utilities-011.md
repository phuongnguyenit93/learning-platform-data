# Giới hạn của lớp bọc khi collection gốc vẫn có thể bị sửa trực tiếp

## 1. Lớp bọc không làm collection gốc trở nên bất biến

Java cung cấp các phương thức như `Collections.unmodifiableList`, `unmodifiableSet` và `unmodifiableMap` để tạo **view chỉ đọc** (unmodifiable view) trên một collection có sẵn. Những API này vẫn được dùng trong Java hiện đại để giới hạn quyền sửa dữ liệu khi công khai API hoặc chia sẻ cấu trúc dữ liệu giữa các thành phần.

Điểm cần hiểu chính xác: lớp bọc chặn thao tác sửa **thông qua tham chiếu lớp bọc**, nhưng không tự loại bỏ các tham chiếu khác đang trỏ đến collection gốc. Nếu mã khác vẫn giữ tham chiếu mutable đến collection nền, mã đó có thể sửa collection; lớp bọc sẽ nhìn thấy thay đổi này.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class UnmodifiableViewDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("Java");
        source.add("Collections");

        List<String> view = Collections.unmodifiableList(source);

        System.out.println(view); // [Java, Collections]

        source.add("Concurrency"); // Sửa qua tham chiếu gốc
        System.out.println(view);  // [Java, Collections, Concurrency]

        // view.add("Reflection");
        // UnsupportedOperationException
    }
}
```

Ở đây, `view` không phải bản sao độc lập. Nó là một **lớp bọc nhìn xuyên qua collection gốc**:

- `view.add(...)` bị chặn.
- `source.add(...)` vẫn thành công.
- Sau khi `source` thay đổi, truy vấn `view` phản ánh trạng thái mới của `source`.

Vì vậy, câu “trả về một `unmodifiableList` là đã bảo vệ dữ liệu” chỉ đúng nếu yêu cầu là **người nhận tham chiếu này không thể sửa qua API đó**. Nó không đủ nếu yêu cầu là “không thành phần nào có thể làm thay đổi nội dung mà người nhận đang quan sát”.

## 2. Phân biệt view chỉ đọc và bản sao không cho sửa

Hai nhu cầu thường bị nhầm:

1. **View chỉ đọc trên dữ liệu đang được quản lý ở nơi khác:** người nhận không được sửa, nhưng cần nhìn thấy thay đổi hợp lệ từ chủ sở hữu dữ liệu.
2. **Snapshot chỉ đọc tại thời điểm tạo:** người nhận không được sửa và cũng không bị ảnh hưởng bởi các thay đổi cấu trúc về sau trên collection nguồn.

`Collections.unmodifiableList(source)` đáp ứng nhu cầu thứ nhất. Muốn nhu cầu thứ hai, cần **sao chép dữ liệu trước khi bọc**, hoặc dùng API tạo collection không cho sửa có sẵn trong Java hiện đại.

| Cách tạo | Người nhận sửa qua kết quả? | Thay đổi cấu trúc ở nguồn có phản ánh vào kết quả? | Mục đích |
| --- | --- | --- | --- |
| `Collections.unmodifiableList(source)` | Không | **Có** | View chỉ đọc, vẫn quan sát nguồn |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Không | **Không** | Bản sao cấu trúc rồi bọc |
| `List.copyOf(source)` (Java 10+) | Không | **Không** | Bản sao không cho sửa theo hợp đồng API |
| `new ArrayList<>(source)` | Có | Không | Bản sao mutable để người nhận tự quản lý |

Ví dụ cùng một nguồn:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class ViewAndSnapshotDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");

        List<String> view = Collections.unmodifiableList(source);
        List<String> copiedView = Collections.unmodifiableList(
                new ArrayList<>(source)
        );
        List<String> snapshot = List.copyOf(source);

        source.add("B");

        System.out.println(view);       // [A, B]
        System.out.println(copiedView); // [A]
        System.out.println(snapshot);   // [A]
    }
}
```

`List.copyOf`, `Set.copyOf` và `Map.copyOf` được bổ sung từ **Java 10**. Chúng là lựa chọn hiện đại khi cần một collection không cho sửa và không muốn kết quả phản ánh thay đổi cấu trúc về sau của nguồn.

Không nên chọn snapshot hay view theo tên gọi chung chung “read-only”. Hãy quyết định rõ người nhận có cần nhìn thấy cập nhật mới hay cần một trạng thái cố định.

## 3. Tham chiếu alias: nguồn gốc của giới hạn

Một đối tượng collection có thể được nhiều biến cùng tham chiếu. Trong ví dụ:

```java
List<String> source = new ArrayList<>();
List<String> view = Collections.unmodifiableList(source);
```

cả hai biến trỏ tới **cùng một đối tượng dữ liệu nền**, nhưng `view` trỏ qua lớp bọc.

```text
source ───────────────────────┐
                              v
                       +-------------+
                       | ArrayList   |
                       | ["A", "B"]  |
                       +-------------+
                              ^
                              |
view ──> UnmodifiableList ────┘
          (chặn thao tác sửa
           qua view)
```

Lớp bọc không thể thu hồi các tham chiếu `source` đã được cấp trước đó. Nó cũng không thể ngăn một thành phần khác sửa dữ liệu qua một alias khác.

Đây là vấn đề **aliasing** (nhiều tham chiếu cùng truy cập một đối tượng). Khi thiết kế API, cần quản lý quyền sở hữu dữ liệu và các tham chiếu có khả năng sửa, chứ không chỉ đổi kiểu trả về thành `List` hay bọc collection.

### 3.1. View được tạo từ view khác vẫn phụ thuộc nguồn

Nếu tạo một view con, ví dụ `subList`, từ một unmodifiable view, thao tác sửa qua view con cũng bị chặn. Tuy nhiên, view con vẫn liên hệ với cấu trúc nền và có thể phản ánh thay đổi từ nguồn theo quy tắc của collection.

```java
List<String> source = new ArrayList<>(
        List.of("A", "B", "C", "D")
);

List<String> readOnly = Collections.unmodifiableList(source);
List<String> section = readOnly.subList(1, 3);

System.out.println(section); // [B, C]

source.set(1, "B2");
System.out.println(section); // [B2, C]
```

Ví dụ dùng `List.of` (Java 9+) để khởi tạo dữ liệu đầu vào cho `ArrayList`; bản thân `source` vẫn là mutable. Nếu nguồn bị thay đổi cấu trúc như thêm hoặc xóa phần tử, các view dựa trên `subList` có thể trở nên không còn hợp lệ theo hợp đồng `List.subList`, và các thao tác tiếp theo có thể ném `ConcurrentModificationException` hoặc hành vi không xác định theo tài liệu của view. Không dùng một view con lâu dài khi cấu trúc nguồn có thể bị sửa ngoài dự kiến.

## 4. Lớp bọc chặn những thao tác nào?

Các lớp bọc `Collections.unmodifiable...` được thiết kế để từ chối thao tác sửa thông qua API lớp bọc. Điều này không chỉ áp dụng cho `add` hoặc `remove`, mà còn bao gồm các đường sửa thông qua iterator, list iterator, map entry và các phương thức mặc định của collection.

Ví dụ với `List`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;

public class UnmodifiableMutationDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");
        source.add("B");

        List<String> view = Collections.unmodifiableList(source);

        try {
            view.add("C");
        } catch (UnsupportedOperationException ex) {
            System.out.println("add bị chặn");
        }

        try {
            view.remove("A");
        } catch (UnsupportedOperationException ex) {
            System.out.println("remove bị chặn");
        }

        try {
            ListIterator<String> iterator = view.listIterator();
            iterator.next();
            iterator.set("A2");
        } catch (UnsupportedOperationException ex) {
            System.out.println("listIterator.set bị chặn");
        }

        System.out.println(source); // [A, B]
    }
}
```

Các thao tác sửa thường gặp bị chặn:

| Nhóm | Ví dụ | Hành vi qua view |
| --- | --- | --- |
| Thêm | `add`, `addAll` | Ném `UnsupportedOperationException` |
| Xóa | `remove`, `removeAll`, `retainAll`, `clear`, `removeIf` | Ném `UnsupportedOperationException` |
| Sửa phần tử của List | `set`, `replaceAll`, `sort` | Ném `UnsupportedOperationException` |
| Sửa qua iterator | `Iterator.remove`, `ListIterator.add/set` | Ném `UnsupportedOperationException` |
| Sửa giá trị Map | `put`, `putAll`, `replace`, `compute`, `merge` | Ném `UnsupportedOperationException` |
| Sửa qua view Map | `entry.setValue`, sửa qua `keySet`, `values`, `entrySet` | Không cho sửa qua view |

Lưu ý: các phương thức sửa có thể ném `UnsupportedOperationException` ngay cả khi lời gọi không làm thay đổi dữ liệu, tùy hợp đồng của phương thức và cách triển khai. Không dựa vào việc “danh sách đang rỗng nên `addAll(empty)` chắc chắn thành công”.

Một số thao tác đọc như `get`, `contains`, `size`, `iterator` và duyệt phần tử vẫn hoạt động bình thường. Lớp bọc không biến collection thành một kiểu khác với các khả năng đọc bị mất.

## 5. Với Map: entry cũng phải được bảo vệ

Một `Map` có các view như `keySet()`, `values()` và `entrySet()`. Nếu trả về một map không cho sửa, các đường sửa qua những view này cũng cần bị chặn.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

public class UnmodifiableMapDemo {
    public static void main(String[] args) {
        Map<String, Integer> source = new HashMap<>();
        source.put("A", 1);

        Map<String, Integer> view = Collections.unmodifiableMap(source);

        try {
            view.put("B", 2);
        } catch (UnsupportedOperationException ex) {
            System.out.println("put bị chặn");
        }

        try {
            Map.Entry<String, Integer> entry =
                    view.entrySet().iterator().next();
            entry.setValue(100);
        } catch (UnsupportedOperationException ex) {
            System.out.println("entry.setValue bị chặn");
        }

        source.put("B", 2);
        System.out.println(view); // {A=1, B=2}
    }
}
```

Có hai điều cần phân biệt:

- `entry.setValue(...)` qua entry lấy từ **unmodifiable map view** bị chặn.
- `source.put(...)` qua tham chiếu gốc vẫn thay đổi map nền, và view đọc được kết quả.

Nếu API trả về `Map` chỉ đọc, không được để lộ `source` hoặc một entry mutable khác của map nền. Với dữ liệu cần snapshot, hãy sao chép map trước khi bọc hoặc dùng `Map.copyOf` (Java 10+).

## 6. Lớp bọc không tạo deep immutability

Ngay cả khi collection không cho thêm, xóa hoặc thay thế phần tử, **đối tượng nằm bên trong vẫn có thể mutable**. Lớp bọc bảo vệ cấu trúc collection, không tự biến từng phần tử thành bất biến.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class User {
    private String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    void rename(String newName) {
        this.displayName = newName;
    }

    @Override
    public String toString() {
        return displayName;
    }
}

public class ShallowUnmodifiableDemo {
    public static void main(String[] args) {
        User user = new User("An");

        List<User> source = new ArrayList<>();
        source.add(user);

        List<User> view = Collections.unmodifiableList(source);

        user.rename("An Nguyen");

        System.out.println(view); // [An Nguyen]
        // view.add(new User("Binh")); // UnsupportedOperationException
    }
}
```

Mặc dù `view` không cho sửa cấu trúc, nó vẫn chứa **cùng đối tượng `User`** mà biến `user` tham chiếu. Khi đối tượng đó thay đổi, trạng thái nhìn thấy qua view cũng thay đổi.

Ngay cả `List.copyOf(source)` cũng chỉ tạo bản sao **nông** (shallow copy): danh sách kết quả không phản ánh thay đổi cấu trúc của nguồn, nhưng các tham chiếu phần tử vẫn là những đối tượng cũ.

Nếu cần dữ liệu bất biến sâu, cần thiết kế cả phần tử bất biến hoặc tạo bản sao/biểu diễn bất biến cho từng phần tử theo mô hình miền. Không có một lớp bọc collection tổng quát nào tự động đóng băng toàn bộ đồ thị đối tượng.

## 7. Chọn giữa unmodifiable view, defensive copy và collection factory

Ba cách phổ biến có hợp đồng khác nhau:

### 7.1. Trả về view chỉ đọc

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsView() {
    return Collections.unmodifiableList(internalItems);
}
```

Phù hợp khi lớp sở hữu `internalItems` và muốn người gọi **quan sát trạng thái hiện tại** mà không sửa trực tiếp. Chủ sở hữu có thể tiếp tục cập nhật qua phương thức riêng; view sẽ nhìn thấy thay đổi.

Tuy nhiên, nếu `internalItems` được chia sẻ cho mã khác, hoặc một phương thức khác trả về chính danh sách mutable, giới hạn của view bị vô hiệu hóa đối với những alias đó.

### 7.2. Sao chép rồi bọc để trả snapshot

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsSnapshot() {
    return Collections.unmodifiableList(
            new ArrayList<>(internalItems)
    );
}
```

Cách này tạo bản sao cấu trúc tại thời điểm gọi rồi bọc bản sao. Thay đổi cấu trúc của `internalItems` về sau không làm thay đổi snapshot đã trả.

Đây là mẫu tương thích với các Java phiên bản cũ hơn và vẫn có ích khi muốn tự quyết định kiểu bản sao hoặc xử lý dữ liệu trước khi công khai.

### 7.3. Dùng `copyOf` trên Java hiện đại

```java
private final List<String> internalItems = new ArrayList<>();

public List<String> itemsSnapshot() {
    return List.copyOf(internalItems);
}
```

`List.copyOf` có từ Java 10; tương tự có `Set.copyOf` và `Map.copyOf`. Kết quả không cho sửa và không phản ánh các thay đổi cấu trúc về sau của collection nguồn.

| Tiêu chí | Unmodifiable view | Defensive copy + unmodifiable wrapper | `copyOf` |
| --- | --- | --- | --- |
| Ngăn sửa qua kết quả | Có | Có | Có |
| Phản ánh thay đổi cấu trúc nguồn | Có | Không | Không |
| Tạo bản sao cấu trúc | Không | Có | Có theo hợp đồng |
| Cho phép phần tử/giá trị `null` | Phụ thuộc collection nền | Phụ thuộc collection bản sao và wrapper | Không |
| Có từ | Java 2 Collections Framework | Java 2 Collections Framework | Java 10 |

**Chọn theo hợp đồng API**, không chỉ theo độ ngắn của cú pháp. Nếu cần view luôn cập nhật, dùng unmodifiable view; nếu cần snapshot không cho sửa, dùng defensive copy hoặc `copyOf`.

## 8. Những giới hạn của snapshot và `copyOf`

`List.copyOf`, `Set.copyOf`, `Map.copyOf` không có nghĩa mọi đối tượng bên trong đều được sao chép sâu. Ngoài ra, chúng từ chối `null`:

```java
import java.util.ArrayList;
import java.util.List;

public class CopyOfDemo {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>();
        source.add("A");

        List<String> snapshot = List.copyOf(source);
        source.add("B");

        System.out.println(snapshot); // [A]
        System.out.println(source);   // [A, B]

        // List.copyOf(List.of("A", null));
        // Ném NullPointerException vì copyOf không chấp nhận null.
    }
}
```

Các điểm cần nhớ:

- `List.copyOf` tạo kết quả không cho sửa và không phản ánh thay đổi cấu trúc sau đó của nguồn.
- Nếu nguồn đã là một collection không cho sửa thích hợp, triển khai có thể tái sử dụng kết quả thay vì tạo bản sao mới; **không dựa vào danh tính đối tượng** hoặc giả định luôn có một allocation.
- `Set.copyOf` tạo một tập không cho sửa; nếu đầu vào có phần tử trùng, kết quả vẫn là set nên chỉ còn một lần xuất hiện.
- `Map.copyOf` không chấp nhận khóa hoặc giá trị `null`.
- Các phần tử mutable vẫn có thể thay đổi nội dung qua alias bên ngoài.

Nếu nghiệp vụ cho phép `null`, không thể thay thế máy móc mọi `Collections.unmodifiable... ` bằng `copyOf`. Hãy xác định rõ hợp đồng dữ liệu rồi chọn cách sao chép phù hợp.

## 9. Lớp bọc không tự bảo đảm an toàn luồng

Unmodifiable view chỉ ngăn các thao tác sửa qua chính view; nó **không đồng bộ hóa** collection nền. Nếu một luồng đọc view trong khi luồng khác sửa nguồn, chương trình vẫn có thể gặp race condition, dữ liệu không nhất quán hoặc `ConcurrentModificationException` tùy collection và cách truy cập.

```java
List<String> source = new ArrayList<>();
List<String> view = Collections.unmodifiableList(source);

// Luồng A đọc view
// Luồng B thêm/xóa qua source
// Việc đọc và sửa không tự động được đồng bộ chỉ vì view là unmodifiable.
```

Nếu cần chia sẻ cấu trúc dữ liệu giữa nhiều luồng, hãy thiết kế cơ chế đồng bộ hoặc dùng cấu trúc dữ liệu đồng thời phù hợp. Một snapshot được tạo an toàn sau khi nguồn đã ổn định có thể giúp người đọc có dữ liệu riêng để quan sát, nhưng thao tác tạo snapshot cũng cần đồng bộ nếu nguồn đang bị sửa đồng thời.

### 9.1. Kết hợp với synchronized wrapper không giải quyết alias cũ

`Collections.synchronizedList(source)` cung cấp wrapper đồng bộ cho các thao tác thông qua wrapper. Tuy nhiên, nếu vẫn giữ và sử dụng `source` trực tiếp, thao tác qua alias đó không đi qua khóa của wrapper.

```java
List<String> source = new ArrayList<>();
List<String> synchronizedView = Collections.synchronizedList(source);

synchronizedView.add("A"); // Đi qua wrapper đồng bộ
source.add("B");           // Bỏ qua cơ chế khóa của wrapper
```

Nếu mọi luồng đều truy cập thông qua cùng synchronized wrapper, các thao tác được wrapper đồng bộ theo hợp đồng. Khi duyệt, tài liệu Java yêu cầu **tự đồng bộ trên wrapper**:

```java
synchronized (synchronizedView) {
    for (String item : synchronizedView) {
        System.out.println(item);
    }
}
```

Bài học chung cho cả unmodifiable và synchronized wrapper: **wrapper chỉ kiểm soát các đường truy cập đi qua nó**. Các tham chiếu trực tiếp đến đối tượng nền có thể làm mất bảo đảm mà người thiết kế API mong muốn.

## 10. Ví dụ hoàn chỉnh: đóng gói collection trong API

Một lớp quản lý danh sách thành viên có thể giữ quyền sở hữu collection và chỉ cung cấp các thao tác có kiểm soát:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Team {
    private final List<String> members = new ArrayList<>();

    public void addMember(String name) {
        members.add(Objects.requireNonNull(name, "name"));
    }

    public boolean removeMember(String name) {
        return members.remove(name);
    }

    // View cập nhật theo trạng thái hiện tại, nhưng không cho caller sửa.
    public List<String> membersView() {
        return java.util.Collections.unmodifiableList(members);
    }

    // Snapshot độc lập về cấu trúc tại thời điểm gọi.
    public List<String> membersSnapshot() {
        return List.copyOf(members);
    }

    public static void main(String[] args) {
        Team team = new Team();
        team.addMember("An");
        team.addMember("Binh");

        List<String> view = team.membersView();
        List<String> snapshot = team.membersSnapshot();

        team.addMember("Chi");

        System.out.println(view);     // [An, Binh, Chi]
        System.out.println(snapshot); // [An, Binh]

        // view.add("Dung"); // UnsupportedOperationException
        // snapshot.add("Dung"); // UnsupportedOperationException
    }
}
```

Lớp `Team` không trả trực tiếp `members`, do đó caller không có alias mutable để sửa danh sách nội bộ. `membersView()` cho phép quan sát cập nhật mới; `membersSnapshot()` cung cấp trạng thái cấu trúc tại thời điểm gọi.

Nếu dùng `List.copyOf` trong ví dụ, dự án cần chạy Java 10 trở lên. Khi cần tương thích Java 8, có thể viết:

```java
public List<String> membersSnapshot() {
    return java.util.Collections.unmodifiableList(
            new ArrayList<>(members)
    );
}
```

Mẫu này tạo defensive copy trước khi bọc. Nếu nhiều luồng có thể gọi `addMember` và `membersSnapshot` đồng thời, cần bổ sung đồng bộ hoặc lựa chọn cấu trúc phù hợp; việc trả snapshot không tự làm thao tác sao chép an toàn khi nguồn đang biến đổi.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `unmodifiableList(source)` tạo bản sao | Thay đổi từ nguồn vẫn xuất hiện trong view | Sao chép trước khi bọc nếu cần snapshot |
| Trả view chỉ đọc nhưng vẫn công khai alias mutable khác | Caller có thể sửa dữ liệu nền qua alias | Giữ quyền sở hữu collection trong lớp |
| Nghĩ phần tử bên trong cũng bất biến | Đối tượng mutable vẫn có thể đổi trạng thái | Dùng phần tử bất biến hoặc sao chép sâu theo mô hình |
| Dùng `copyOf` khi nguồn có `null` | `NullPointerException` | Làm rõ hợp đồng null; chọn defensive copy phù hợp nếu cần |
| Nghĩ unmodifiable view là thread-safe | Race condition vẫn xảy ra khi nguồn bị sửa đồng thời | Đồng bộ hoặc dùng cấu trúc concurrent |
| Dùng synchronized wrapper nhưng sửa qua collection gốc | Thao tác gốc bỏ qua khóa wrapper | Chỉ công khai và sử dụng cùng wrapper |
| Cho rằng snapshot bảo vệ được đối tượng phần tử | Chỉ cấu trúc collection được tách, object vẫn chia sẻ | Dùng object bất biến hoặc bản sao phần tử |
| Giữ view `subList` lâu dài khi nguồn thay đổi cấu trúc | View có thể mất tính hợp lệ hoặc phát sinh lỗi khi truy cập | Tạo snapshot khi cần vùng dữ liệu ổn định |
| Bắt `UnsupportedOperationException` để đoán collection có mutable không | Không xác định được hợp đồng một cách tin cậy và có thể che lỗi | Thiết kế API công khai rõ loại collection và quyền sửa |

## 12. Bài tập thực hành

**Bài tập 1 — Quan sát backed view.** Tạo một `ArrayList<String>`, bọc bằng `Collections.unmodifiableList`, rồi thêm một phần tử qua danh sách gốc. Ghi lại vì sao view nhìn thấy phần tử mới dù không cho gọi `add`.

**Bài tập 2 — Tạo snapshot.** Tạo ba kết quả từ cùng nguồn: view chỉ đọc, `Collections.unmodifiableList(new ArrayList<>(source))` và `List.copyOf(source)`. Sửa nguồn sau đó, so sánh nội dung từng kết quả.

**Bài tập 3 — Thử với Map.** Bọc một `HashMap` bằng `Collections.unmodifiableMap`. Thử `put`, `entry.setValue`, rồi sửa map gốc. Giải thích đường nào bị chặn và đường nào vẫn làm thay đổi view.

**Bài tập 4 — Phần tử mutable.** Tạo `List<User>`, bọc bằng unmodifiable view, rồi đổi trường tên của một `User` thông qua tham chiếu riêng. Vì sao danh sách không thay đổi kích thước nhưng nội dung hiển thị lại đổi?

**Bài tập 5 — Thiết kế API.** Viết lớp `Configuration` sở hữu một `Map<String, String>`. Cung cấp một phương thức trả view chỉ đọc và một phương thức trả snapshot. Quyết định rõ khi nào caller cần thấy cập nhật và khi nào cần trạng thái ổn định.

## 13. Ghi nhớ

- `Collections.unmodifiable...` tạo **view chỉ đọc**, không mặc nhiên tạo bản sao và không biến collection gốc thành bất biến.
- Nếu còn alias mutable đến collection nền, thay đổi qua alias đó vẫn thành công và được phản ánh trong unmodifiable view.
- Muốn snapshot cấu trúc, hãy tạo **defensive copy rồi bọc**, hoặc dùng `List.copyOf`, `Set.copyOf`, `Map.copyOf` trên Java 10+.
- Snapshot bằng `copyOf` vẫn là **sao chép nông**: đối tượng phần tử mutable có thể thay đổi qua tham chiếu khác; các API `copyOf` cũng không chấp nhận `null`.
- Các đường sửa qua wrapper, iterator và view của Map bị chặn; điều đó không bảo vệ các tham chiếu gốc hoặc các object nằm bên trong.
- Unmodifiable wrapper không tự thread-safe. Muốn bảo vệ dữ liệu phải kiểm soát quyền sở hữu, alias, khả năng thay đổi phần tử và đồng bộ hóa theo đúng hợp đồng API.

