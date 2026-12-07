# Bí danh tham chiếu (aliasing) và thay đổi qua một đường truy cập khác

Bạn viết một hàm chỉ **đọc** danh sách đơn hàng và tin rằng kết quả không thể thay đổi. Nhưng ở nơi khác trong chương trình, một đoạn code gọi `add` lên chính danh sách ấy. Hàm đọc bỗng nhận dữ liệu khác dù bản thân nó không có dòng lệnh sửa nào. Đó là một dạng lỗi cốt lõi mà **dữ liệu bất biến** và tư duy **lập trình hàm** muốn giúp chúng ta kiểm soát: **bí danh tham chiếu** (*aliasing*).

Aliasing xảy ra khi **hai hoặc nhiều đường truy cập cùng dẫn tới một đối tượng hoặc một vùng trạng thái có thể thay đổi**. Một đường thực hiện mutation; đường còn lại quan sát thấy thay đổi ấy. Vấn đề không phụ thuộc vào việc các biến có cùng tên, được khai báo `final` hay nằm trong các hàm khác nhau. Nếu chúng cùng trỏ đến một trạng thái mutable, hành vi có thể phụ thuộc vào **ai sửa trước, ai đọc sau, và ở đâu**.

Trong module **FUNCTIONAL_PROGRAMMING**, ta học pure function, dữ liệu bất biến, hàm bậc cao và hợp thành. Tất cả đều dựa vào khả năng suy luận về **giá trị** thay vì truy tìm lịch sử sửa đổi bí mật ở nhiều nơi. Bài này giải thích aliasing ở cấp mô hình ngôn ngữ, cách nó xuất hiện trong Java và TypeScript, các kỹ thuật bảo vệ dữ liệu, cũng như đánh đổi khi thực sự áp dụng vào thiết kế phần mềm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **biến**, **tham chiếu**, **đối tượng**, **giá trị** và **đường truy cập**.
2. Nhận diện aliasing trực tiếp và gián tiếp qua tham số, field, collection, closure và API trả về.
3. Giải thích tại sao mutation qua một alias có thể làm thay đổi kết quả của code không hề thực hiện mutation.
4. Phân biệt **đổi tham chiếu** với **đổi trạng thái của đối tượng được tham chiếu**.
5. Phân biệt **bất biến cấu trúc**, **bất biến sâu** (*deep immutability*), **view chỉ đọc** và **snapshot**.
6. Hiểu `final` trong Java, `readonly` trong TypeScript và `Object.freeze` trong JavaScript giải quyết những vấn đề khác nhau.
7. Sử dụng **defensive copy** đúng ranh giới nhận/trả dữ liệu; nhận ra giới hạn của shallow copy.
8. Thiết kế value object không lộ mảng, danh sách hoặc đối tượng con mutable.
9. Phân tích quan hệ giữa aliasing, pure function và **referential transparency**.
10. Hiểu vì sao **ownership**, snapshot, persistent data structures và structural sharing giúp giảm mutation ngoài ý muốn.
11. Nhận diện rủi ro race, safe publication và snapshot không nhất quán khi nhiều thread cùng truy cập.
12. Viết test chứng minh dữ liệu không bị thay đổi **qua một đường khác** sau khi API trả kết quả.

## 1. Mô hình tư duy: biến tham chiếu không phải chính đối tượng

Giả sử ta có:

```java
import java.util.ArrayList;
import java.util.List;

List<String> first = new ArrayList<>();
first.add("An");

List<String> second = first;
```

Trong Java, `first` và `second` là **hai biến tham chiếu**. Phép gán `second = first` sao chép **giá trị tham chiếu** — không tạo một `ArrayList` mới.

```text
   first  ─────────┐
                   │
                   ▼
             ArrayList object
                ["An"]
                   ▲
                   │
   second ─────────┘
```

Khi thực hiện:

```java
second.add("Bình");

System.out.println(first);  // [An, Bình]
System.out.println(second); // [An, Bình]
```

`first` không được gán lại và không gọi `first.add(...)`, nhưng nó vẫn nhìn thấy phần tử mới. Vì **cùng một đối tượng** đã bị thay đổi qua một đường truy cập khác.

### 1.1. Năm khái niệm cần tách bạch

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Biến** | Tên dùng để giữ một giá trị, có thể là tham chiếu | `first`, `second` |
| **Tham chiếu** | Giá trị cho phép truy cập một đối tượng | Kết quả của `new ArrayList<>()` được gán vào biến |
| **Đối tượng** | Instance có trạng thái và hành vi | Một `ArrayList` thực tế |
| **Đường truy cập** | Chuỗi biểu thức dẫn đến trạng thái | `first.get(0)`, `order.customer().address()` |
| **Bí danh (alias)** | Nhiều đường truy cập đến cùng trạng thái | `first` và `second` cùng trỏ một list |

Aliasing **không mặc nhiên là lỗi**. Đối với dữ liệu thật sự bất biến, nhiều alias cùng đọc một đối tượng thường rất hữu ích. Vấn đề xuất hiện khi **trạng thái có thể thay đổi và sự thay đổi đó không được kiểm soát theo hợp đồng**.

### 1.2. Không nhầm giá trị với đồng nhất tham chiếu

```java
import java.util.ArrayList;
import java.util.List;

List<String> left = new ArrayList<>(List.of("A"));
List<String> right = new ArrayList<>(List.of("A"));

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // true
```

Hai list này **khác đối tượng** nhưng có **cùng nội dung** theo `List.equals`. Nếu sửa `left`, `right` không bị sửa vì không có alias chung đến list ngoài cùng.

Ngược lại:

```java
List<String> alias = left;
System.out.println(alias == left); // true
```

`==` so sánh tham chiếu đối với object, còn `equals` có thể định nghĩa so sánh giá trị. Không dùng `==` để chứng minh hai value object có nội dung giống nhau, cũng không dùng `equals` để chứng minh chúng không chia sẻ đối tượng con.

### 1.3. Một cách nói chính xác hơn

Thay vì “`second` là bản sao của `first`”, hãy nói:

> “`second` được gán **cùng tham chiếu** mà `first` đang giữ.”

Câu nói ấy làm rõ tại sao mutation qua một biến có thể được quan sát từ biến khác.

## 2. Đổi tham chiếu khác với sửa đối tượng

Một nhầm lẫn phổ biến là tưởng gán lại biến và sửa object là cùng một hành động.

```java
import java.util.ArrayList;
import java.util.List;

List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;

a = new ArrayList<>(List.of("X"));

System.out.println(a); // [X]
System.out.println(b); // [A]
```

Lần này `a = new ArrayList<>(...)` làm `a` trỏ tới **đối tượng mới**; `b` vẫn trỏ đối tượng cũ.

```text
Trước khi gán lại:
  a ──┐
      ├──> list-1 ["A"]
  b ──┘

Sau khi gán lại a:
  a ──────> list-2 ["X"]
  b ──────> list-1 ["A"]
```

Nếu thay câu lệnh gán bằng `a.add("X")` thì **cùng list-1** bị sửa và cả hai alias đều quan sát thay đổi.

### 2.1. `final` chỉ cấm gán lại tham chiếu

```java
import java.util.ArrayList;
import java.util.List;

final List<String> items = new ArrayList<>();
items.add("A"); // Hợp lệ.
items.add("B"); // Hợp lệ.

// items = new ArrayList<>(); // Lỗi biên dịch: final variable.
```

`final` bảo đảm biến `items` không bị gán lại sau khi khởi tạo; **nó không ngăn mutation đối tượng `ArrayList`**. Một field `private final List<...>` cũng có thể giữ reference tới list mutable.

### 2.2. Java truyền tham số theo giá trị, kể cả tham chiếu

```java
import java.util.ArrayList;
import java.util.List;

class ArgumentExample {
    static void mutate(List<String> input) {
        input.add("B");
    }

    static void reassign(List<String> input) {
        input = new ArrayList<>(List.of("X"));
    }

    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));

        mutate(source);
        System.out.println(source); // [A, B]

        reassign(source);
        System.out.println(source); // [A, B]
    }
}
```

Java là **pass-by-value**: tham số `input` nhận bản sao của **giá trị tham chiếu**. Phương thức có thể sửa đối tượng chung qua tham chiếu ấy. Nhưng gán lại `input` chỉ đổi biến cục bộ trong phương thức, không đổi biến `source` ở caller.

Điều này đặc biệt quan trọng khi đánh giá một hàm có thuần không: chữ ký `void mutate(List<T>)` không nói ra mọi thông tin cần thiết; **hiệu ứng sửa object được truyền vào** là một phần hành vi.

## 3. Aliasing có thể đến từ nhiều đường, không chỉ hai biến liền kề

Trong ứng dụng thật, hai tham chiếu thường nằm ở **hai hàm, hai lớp hoặc hai tầng** khác nhau. Các nguồn aliasing thường gặp:

1. **Gán tham chiếu:** `b = a`.
2. **Truyền tham số:** phương thức nhận tham chiếu đến object caller sở hữu.
3. **Lưu vào field:** constructor nhận danh sách rồi giữ nguyên reference.
4. **Trả về field:** getter trả reference tới collection mutable nội bộ.
5. **Container chứa object mutable:** hai danh sách khác nhau cùng chứa một phần tử.
6. **View trên bộ chứa:** `subList` hoặc `Collections.unmodifiableList` phản ánh backing collection.
7. **Closure/lambda capture:** hàm được tạo trước nhưng giữ reference tới state thay đổi về sau.
8. **Cache hoặc singleton:** nhiều nơi giữ cùng object được dùng chung.
9. **Hệ thống nhiều thread:** các worker đọc/ghi chung một instance.

### 3.1. Alias qua constructor: rò rỉ quyền sở hữu đầu vào

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeTeam {
    private final List<String> members;

    UnsafeTeam(List<String> members) {
        this.members = members; // Giữ nguyên alias.
    }

    List<String> members() {
        return members; // Trả alias ra ngoài lần nữa.
    }
}

class ConstructorAliasDemo {
    public static void main(String[] args) {
        List<String> source =
            new ArrayList<>(List.of("An"));

        UnsafeTeam team = new UnsafeTeam(source);
        source.add("Bình");
        System.out.println(team.members()); // [An, Bình]

        team.members().add("Chi");
        System.out.println(source); // [An, Bình, Chi]
    }
}
```

Có hai đường mutation **độc lập về vị trí code**:

- Caller sửa `source` sau khi tạo `team`.
- Một caller khác lấy `team.members()` rồi sửa danh sách của team.

`private final` không bảo vệ vì tham chiếu được giữ và xuất bản mà không có hợp đồng sở hữu.

### 3.2. Alias gián tiếp qua getter

Một API `getItems()` không tự nói rằng caller được phép sửa output hay output có phải snapshot. Nếu trả mutable list nội bộ, bên gọi có thể vô tình phá bất biến:

```java
// Phản mẫu API:
// public List<OrderLine> items() {
//     return internalMutableItems;
// }
```

Trong thiết kế rõ ràng hơn, method nên trả **giá trị an toàn theo hợp đồng**: snapshot bất biến khi caller cần một ảnh chụp, hoặc view có giới hạn nếu API chủ động công bố *live view* và người dùng hiểu nó sẽ thay đổi.

### 3.3. Alias qua hàm bậc cao và closure

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Supplier;

class ClosureAlias {
    public static void main(String[] args) {
        List<String> state =
            new ArrayList<>(List.of("A"));

        Supplier<Integer> size = state::size;

        System.out.println(size.get()); // 1
        state.add("B");
        System.out.println(size.get()); // 2
    }
}
```

`Supplier<Integer>` không có tham số, nhưng **không phải pure function**: output phụ thuộc state bên ngoài thay đổi qua alias `state`. Việc dùng hàm bậc cao hay lambda không tự loại bỏ side effect hoặc sự phụ thuộc vào trạng thái.

### 3.4. Alias ẩn qua static cache

```java
// Phản mẫu nếu caller được quyền sửa map trả về:
// static final Map<String, Integer> CACHE = new HashMap<>();
//
// static Map<String, Integer> cacheView() {
//     return CACHE;
// }
```

Nhiều caller có thể quan sát và sửa cùng `CACHE`. Dù tên method chứa `View`, nó đang trả reference mutable. Đây là dạng **shared mutable state** làm code khó suy luận, đặc biệt khi kết hợp với concurrency.

## 4. Quan hệ với pure function và referential transparency

Hãy xét hàm:

```java
import java.util.List;

static long total(List<Integer> values) {
    return values.stream()
        .mapToLong(Integer::longValue)
        .sum();
}
```

Hàm không sửa list và không có I/O. Nếu `values` là một **giá trị ổn định trong suốt lời gọi và giữa các lần so sánh**, cùng nội dung sẽ cho cùng kết quả.

Nhưng:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> input = new ArrayList<>(List.of(2, 3));

System.out.println(total(input)); // 5
input.add(10);
System.out.println(total(input)); // 15
```

Hai lần gọi có **cùng object reference** nhưng **khác trạng thái đầu vào ở hai thời điểm**. Không nên nói “hàm thuần bị lỗi vì cùng reference ra hai kết quả”. Tiền đề đúng là **cùng giá trị đầu vào**; ở đây giá trị của collection đã thay đổi.

Aliasing khiến **việc giữ giá trị đầu vào không đổi** khó bảo đảm, vì một nơi khác có thể sửa nó mà hàm hiện tại không biết. Do đó thiết kế immutable data giúp:

- Tránh phải truy lịch sử mutation để hiểu kết quả.
- Tạo snapshot có thể tái sử dụng và kiểm thử.
- Giảm sai lệch giữa những lần đọc trong pipeline.
- Cho phép suy luận hợp thành hàm dễ hơn.
- Giảm nguy cơ race khi nhiều nơi chỉ đọc.

### 4.1. Tương đương biểu thức cần tiền đề về trạng thái

Trong FP, tính **referential transparency** có nghĩa một biểu thức có thể được thay bằng giá trị của nó mà không thay đổi hành vi chương trình trong bối cảnh tương ứng.

Với `f(x)`, suy luận “thay mọi lần gọi bằng một giá trị đã tính trước” chỉ đúng khi **toàn bộ dữ kiện xác định kết quả** không thay đổi:

```java
// Không tương đương nếu sharedList có thể bị sửa giữa hai lần gọi:
// int a = f(sharedList);
// externalMutation(sharedList);
// int b = f(sharedList);
```

Nếu không có mutation hoặc đầu vào là snapshot bất biến, quá trình thay thế biểu thức theo giá trị đơn giản hơn nhiều.

### 4.2. Mutation cục bộ khác mutation qua alias từ bên ngoài

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> input) {
    List<Integer> local = new ArrayList<>(input.size());
    for (int x : input) {
        local.add(Math.multiplyExact(x, x));
    }
    return List.copyOf(local);
}
```

Code dùng `add` nhưng chỉ sửa **buffer được tạo riêng cho lời gọi**. Không có đường truy cập bên ngoài tới buffer trước khi đóng băng. Với input ổn định và hợp lệ, nó có thể giữ hành vi thuần theo giá trị: cùng input → cùng danh sách kết quả hoặc cùng lỗi overflow, không sửa nguồn.

Ngược lại:

```java
// Phản mẫu:
// static List<Integer> squaresInPlace(List<Integer> input) {
//     for (int i = 0; i < input.size(); i++) {
//         input.set(i, input.get(i) * input.get(i));
//     }
//     return input;
// }
```

Hàm sửa list mà caller có thể giữ alias. Bên ngoài có thể quan sát tác dụng phụ, và một lời gọi lặp lại không còn đơn giản tương đương.

**Không phải mọi mutation đều vi phạm tư duy hàm:** vấn đề chính là **mutation có thể được quan sát qua alias khác** hoặc làm ảnh hưởng giá trị đầu vào không được kiểm soát.

## 5. Một đồ thị đối tượng có thể có alias ở nhiều cấp

Không nhất thiết hai biến trỏ cùng **danh sách ngoài cùng** mới có alias. Chúng có thể chứa reference tới **cùng một phần tử mutable**.

```java
import java.util.ArrayList;
import java.util.List;

final class MutableAddress {
    String city;
    MutableAddress(String city) {
        this.city = city;
    }
}

MutableAddress address = new MutableAddress("Hà Nội");
List<MutableAddress> first = new ArrayList<>(List.of(address));
List<MutableAddress> second = new ArrayList<>(first);

System.out.println(first == second);        // false
System.out.println(first.get(0) == second.get(0)); // true

second.get(0).city = "Đà Nẵng";
System.out.println(first.get(0).city);       // Đà Nẵng
```

Hai list ngoài cùng là **hai object khác nhau**, nhưng phần tử bên trong được chia sẻ.

```text
    first ────> List A ──────┐
                            │
                            ▼
                     MutableAddress
                       city: "Hà Nội"
                            ▲
                            │
    second ───> List B ──────┘
```

Một mutation ở `second.get(0).city` làm thay đổi kết quả của `first.get(0).city`. Đây là **aliasing qua cấu trúc lồng nhau**.

### 5.1. Shallow copy chỉ nhân đôi vỏ chứa

```java
List<MutableAddress> copied = new ArrayList<>(first);
```

`new ArrayList<>(first)` tạo một list mới và sao chép **các reference phần tử**; nó không tạo `MutableAddress` mới. Ta gọi đây là **shallow copy**.

| Thao tác | Tạo list mới? | Tạo phần tử mới? | Sửa object con qua alias có ảnh hưởng copy? |
| --- | --- | --- | --- |
| `other = original` | Không | Không | Có |
| `new ArrayList<>(original)` | Có | Không | Có |
| `List.copyOf(original)` | Snapshot cấu trúc theo hợp đồng | Không | Có nếu element mutable |
| Copy từng phần tử sang value object | Có | Có cho phần tử được chuyển | Không nếu toàn bộ giá trị mới bất biến |

### 5.2. Không suy rằng collection bất biến kéo theo object graph bất biến

```java
import java.util.List;

MutableAddress a = new MutableAddress("Hà Nội");
List<MutableAddress> snapshot = List.copyOf(List.of(a));

a.city = "Huế";
System.out.println(snapshot.get(0).city); // Huế
```

`List.copyOf` giúp caller không thể `add`/`remove` thông qua list output và bảo vệ cấu trúc trước mutation của nguồn list mutable; **nó không deep-copy các phần tử**.

### 5.3. “Bất biến” cần nói rõ ở tầng nào

Có ít nhất ba mức thường bị trộn:

- **Tham chiếu bất biến:** một biến/field không bị gán lại.
- **Cấu trúc bất biến:** không sửa được số phần tử, khóa hoặc thứ tự thông qua API collection.
- **Giá trị quan sát sâu bất biến:** mọi dữ liệu có ý nghĩa reachable từ object đều không đổi qua các đường truy cập hợp lệ.

Một API có thể đạt mức một mà chưa đạt mức hai, hoặc đạt mức hai mà chưa đạt mức ba.

## 6. Unmodifiable view và snapshot: giống nhau khi đọc, khác nhau theo thời gian

Hai API Java rất hay bị hiểu nhầm:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> view =
    Collections.unmodifiableList(source);
List<String> snapshot =
    List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

Tại thời điểm tạo ban đầu, `view` và `snapshot` đều có `["A"]`, và đều từ chối `add` qua reference kết quả. Nhưng chúng có **hợp đồng theo thời gian khác nhau**:

- `Collections.unmodifiableList(source)` tạo **view không cho sửa qua chính view**, nhưng `source` vẫn có thể thay đổi và view phản ánh trạng thái mới.
- `List.copyOf(source)` tạo **snapshot cấu trúc không cho sửa** độc lập với mutation tiếp theo của `source`; JDK có thể tái sử dụng một số danh sách unmodifiable phù hợp theo API, không nhất thiết luôn copy vật lý.
- Cả hai **đều không làm immutable những phần tử mutable được tham chiếu bên trong**.

### 6.1. Phản ví dụ: view “chỉ đọc” vẫn thay đổi

```java
import java.util.List;
import java.util.ArrayList;
import java.util.Collections;

List<String> backing = new ArrayList<>(List.of("A"));
List<String> readonly = Collections.unmodifiableList(backing);

try {
    readonly.add("B");
} catch (UnsupportedOperationException expected) {
    System.out.println("Cannot mutate through readonly");
}

backing.add("C");
System.out.println(readonly); // [A, C]
```

Từ chối mutation **qua một đường truy cập** chưa đủ chứng minh giá trị không thay đổi được **qua đường khác**. Đây chính là điểm mấu chốt của aliasing.

### 6.2. Snapshot cũng có điều kiện

`List.copyOf` có hợp đồng từ chối phần tử `null`. Nó là snapshot **cấu trúc**, không bảo đảm giá trị của từng phần tử immutable. Nếu nguồn bị thread khác sửa trong khi đang copy, không được mặc định snapshot là một **ảnh chụp nguyên tử**; phải có đồng bộ hoặc nguồn ổn định.

### 6.3. Chọn đúng công cụ theo yêu cầu

| Mục đích | Chiến lược thích hợp | Điều kiện |
| --- | --- | --- |
| Chỉ muốn người gọi không sửa trực tiếp qua view, chấp nhận dữ liệu live | `Collections.unmodifiableList(backing)` | Backing list có thể thay đổi; mô tả rõ |
| Muốn kết quả không đổi cấu trúc khi nguồn đổi sau lời gọi | `List.copyOf(source)` | Phần tử mutable vẫn cần xử lý |
| Muốn snapshot theo giá trị đến mọi cấp | Copy/convert các phần tử thành value objects immutable | Cần hiểu object graph và chi phí |
| Muốn đóng băng sau một lượt xây | Mutable local builder rồi freeze một lần | Không để builder thoát ra trước freeze |
| Muốn nhiều phiên bản với sharing | Persistent immutable structure | Các thành phần chia sẻ không được sửa |

### 6.4. Map và Set cũng có bẫy tương tự

`Collections.unmodifiableMap(mutableMap)` chỉ là view lên map gốc. `Map.copyOf(mutableMap)` tạo cấu trúc unmodifiable độc lập theo semantics, nhưng **không có bảo đảm duy trì insertion order**. Nếu hợp đồng cần cả snapshot và thứ tự, phải thiết kế representation phù hợp thay vì đổi API một cách máy móc.

```java
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> source = new LinkedHashMap<>();
source.put("B", 2);
source.put("A", 1);

Map<String, Integer> orderedSnapshot =
    Collections.unmodifiableMap(
        new LinkedHashMap<>(source)
    );
```

Đối với `String` và `Integer` bất biến, snapshot có thể được duyệt theo insertion order của `LinkedHashMap`. Nếu value là mutable object, rủi ro alias ở cấp value vẫn tồn tại.

## 7. Java record: ngắn gọn không đồng nghĩa deep immutable

Record giúp định nghĩa **cấu trúc dữ liệu có các component cố định** và tự tạo accessor, constructor, `equals`/`hashCode`/`toString`. Nhưng record có thể chứa tham chiếu tới object mutable:

```java
import java.util.List;

record UnsafeBasket(List<String> items) {}
```

`items` là component được giữ trong final field của record, nhưng điều đó không tự sao chép List.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
UnsafeBasket basket = new UnsafeBasket(source);

source.add("B");
System.out.println(basket.items()); // [A, B]

basket.items().add("C");
System.out.println(source); // [A, B, C]
```

Ta đã vô tình cho cả caller và bản thân record **cùng quyền mutation đối với một collection**.

### 7.1. Copy ở constructor để chặn alias đi vào

```java
import java.util.List;
import java.util.Objects;

record Basket(List<String> items) {
    Basket {
        Objects.requireNonNull(items, "items");
        items = List.copyOf(items);
    }
}
```

Trong **compact constructor** của record, gán lại tham số `items` để chuẩn hóa trước khi Java gán nó vào field. Bên ngoài có thể giữ `source` và sửa source, nhưng `basket.items()` vẫn là snapshot cấu trúc của thời điểm khởi tạo.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
Basket basket = new Basket(source);

source.add("B");
System.out.println(basket.items()); // [A]

// basket.items().add("C"); // UnsupportedOperationException.
```

Điều này phù hợp vì `String` bất biến. Với `List<MutableAddress>`, `List.copyOf` chưa đủ — cần chuyển phần tử sang một loại giá trị không sửa được, như `record Address(String city)`.

### 7.2. Mảng cần copy ở cả constructor và accessor

Mảng Java mutable và accessor mặc định của record sẽ trả cùng reference:

```java
record UnsafeBytes(byte[] data) {}
```

Cả caller giữ input array và caller nhận `data()` đều có thể sửa buffer. Cách chặn:

```java
import java.util.Objects;

record ByteSnapshot(byte[] data) {
    ByteSnapshot {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }
}
```

Lý do phải **copy hai chiều**:

1. Nếu chỉ clone ở constructor, caller vẫn có thể sửa field bằng array accessor trả ra.
2. Nếu chỉ clone ở accessor, caller vẫn có thể sửa chính mảng đã truyền ban đầu sau khi constructor chạy.

```java
byte[] original = {1, 2};
ByteSnapshot snapshot = new ByteSnapshot(original);

original[0] = 99;
System.out.println(snapshot.data()[0]); // 1

byte[] exposed = snapshot.data();
exposed[1] = 77;
System.out.println(snapshot.data()[1]); // 2
```

### 7.3. Lưu ý đặc biệt về equality của record chứa array

Mặc định `equals` của record với component `byte[]` so sánh array theo **tham chiếu**, không phải so nội dung như `Arrays.equals`. Vì accessor `data()` cũng clone, hai `ByteSnapshot` có dữ liệu byte giống nhau **không nhất thiết `equals` như một value object mong muốn**.

Nếu API cần **value equality** theo nội dung, có thể ghi đè `equals` và `hashCode` nhất quán:

```java
import java.util.Arrays;
import java.util.Objects;

record ValueBytes(byte[] data) {
    ValueBytes {
        data = Objects.requireNonNull(data, "data").clone();
    }

    @Override
    public byte[] data() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ValueBytes v
            && Arrays.equals(this.data, v.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

Hãy cân nhắc chi phí copy và equality tùy yêu cầu. Nếu dữ liệu lớn, có thể dùng một kiểu wrapper có API đọc có kiểm soát hoặc một representation bất biến khác; không nên gọi một record có array là **bất biến theo giá trị** nếu chưa xử lý alias và equality thích hợp.

## 8. View và alias đặc biệt: `subList`, array view, buffer

Một số API trông giống tạo collection mới nhưng thực chất tạo một **cửa sổ nhìn vào bộ nhớ gốc**.

### 8.1. `subList` là một view

```java
import java.util.ArrayList;
import java.util.List;

List<String> source =
    new ArrayList<>(List.of("A", "B", "C"));

List<String> slice = source.subList(0, 2);
slice.set(0, "X");

System.out.println(source); // [X, B, C]
```

`subList` chia sẻ backing list theo contract. Nếu backing list bị sửa **cấu trúc ngoài đường view**, semantics của `subList` có các giới hạn; không được dựa vào nó như một snapshot ổn định.

Muốn snapshot cấu trúc của đoạn:

```java
List<String> independent = List.copyOf(source.subList(0, 2));
```

Thao tác này bảo vệ khỏi thay đổi tiếp theo của list nguồn về mặt cấu trúc; nếu phần tử mutable, vẫn cần xử lý nested alias.

### 8.2. `Arrays.asList` thường backed bởi array

```java
import java.util.Arrays;
import java.util.List;

String[] data = {"A", "B"};
List<String> view = Arrays.asList(data);

data[0] = "X";
System.out.println(view.get(0)); // X

view.set(1, "Y");
System.out.println(data[1]); // Y
```

Danh sách `Arrays.asList` có kích thước cố định, nhưng **cho sửa `set`** và phản ánh array nguồn. Không nhầm fixed-size với immutable snapshot.

### 8.3. `ByteBuffer.asReadOnlyBuffer` không có nghĩa dữ liệu bên dưới bất biến

```java
import java.nio.ByteBuffer;

ByteBuffer mutable = ByteBuffer.allocate(2);
mutable.put(0, (byte) 10);

ByteBuffer readonly = mutable.asReadOnlyBuffer();
mutable.put(0, (byte) 50);

System.out.println(readonly.get(0)); // 50
```

`asReadOnlyBuffer` ngăn ghi **qua buffer chỉ đọc**, nhưng có thể chia sẻ nội dung backing với buffer mutable gốc. Nó không mặc định tạo deep snapshot. Đây là ví dụ rõ về việc “API chỉ đọc” và “giá trị không thể thay đổi ở bất kỳ đâu” là **hai hợp đồng khác nhau**.

### 8.4. Một danh sách bất biến có thể giữ reference tới tài nguyên mutable

Một `List<ByteBuffer>` unmodifiable không tự làm những buffer thành dữ liệu bất biến. Nếu một buffer được tái sử dụng trong networking hoặc được giải phóng theo một lifetime riêng, snapshot danh sách còn có vấn đề **ownership tài nguyên**, không chỉ mutation.

Trong hệ thống xử lý dữ liệu lớn, zero-copy/view có thể giảm allocation nhưng đòi hỏi API rất rõ về lifetime, quyền ghi và thời điểm dữ liệu hợp lệ.

## 9. TypeScript/JavaScript: `const`, `readonly` và `Object.freeze` không giống nhau

Bài học về aliasing là **mô hình ngôn ngữ**, không chỉ một đặc điểm Java. TypeScript và JavaScript thể hiện cùng vấn đề:

```ts
const first = { city: "Hà Nội" };
const second = first;

second.city = "Huế";
console.log(first.city); // Huế
```

`const` ngăn **gán lại tên `first`**, không làm object bất biến.

### 9.1. TypeScript `readonly` là ràng buộc kiểu, không phải khóa runtime

```ts
type Profile = {
  readonly name: string;
};

const mutable: { name: string } = { name: "An" };
const readonlyView: Profile = mutable;

mutable.name = "Bình";
console.log(readonlyView.name); // Bình
```

`readonly` giúp TypeScript từ chối gán `readonlyView.name = ...` trong code được type-check. Nhưng object runtime vẫn có thể sửa qua **alias mutable khác**. Ngoài ra, JavaScript chạy thực tế không có cơ chế đóng băng tự động chỉ vì type TypeScript có `readonly`.

### 9.2. `ReadonlyArray<T>` không biến đối tượng con thành immutable

```ts
type Item = { quantity: number };

const item: Item = { quantity: 1 };
const values: ReadonlyArray<Item> = [item];

// values.push(item); // Lỗi TypeScript.
item.quantity = 9;

console.log(values[0].quantity); // 9
```

Ở đây **cấu trúc array** được biểu diễn chỉ đọc trong type, nhưng phần tử bên trong có thể đổi qua alias `item`.

### 9.3. `Object.freeze` chỉ đóng băng nông

```js
"use strict";

const original = {
  address: { city: "Hà Nội" }
};

Object.freeze(original);
original.address.city = "Huế";

console.log(original.address.city); // Huế
```

`Object.freeze` trên root ngăn thêm/xóa/ghi các property của **root** (với lỗi/behavior tùy strict mode), nhưng **không tự freeze object lồng nhau**. Muốn bất biến sâu bằng freezing, phải thực hiện đệ quy có xử lý vòng lặp tham chiếu và giới hạn của các object loại đặc biệt; TypeScript `readonly` không thay thế bước runtime này.

### 9.4. Spread operator là shallow copy

```js
const a = {
  city: "Hà Nội",
  tags: ["new"]
};

const b = { ...a };
b.city = "Huế";
b.tags.push("vip");

console.log(a.city); // Hà Nội
console.log(a.tags); // ["new", "vip"]
```

`b.city` là property riêng của object mới, nhưng `b.tags` vẫn trỏ tới **cùng array** với `a.tags`. Đây là shallow copy ở cấp object.

### 9.5. `structuredClone` không phải lời giải cho mọi thứ

Trong runtime JavaScript hỗ trợ `structuredClone`, nó có thể sao chép nhiều cấu trúc dữ liệu lồng nhau và cả vòng tham chiếu phù hợp:

```js
const a = { nested: { count: 1 } };
const b = structuredClone(a);

b.nested.count = 9;
console.log(a.nested.count); // 1
```

Nhưng không thể giả định **mọi đối tượng** đều clone được (ví dụ function, resource handle hoặc một số class/object đặc biệt), hay clone sẽ giữ nguyên toàn bộ prototype/behavior. Deep cloning cũng có chi phí thời gian, bộ nhớ và có thể làm mất semantics identity quan trọng.

**Nguyên tắc chung:** hãy biết **đường truy cập nào còn ghi được tới cùng trạng thái**, thay vì chỉ nhìn những từ như `readonly`, `freeze`, `const` hoặc `copy`.

## 10. Lỗi nghiệp vụ điển hình: dữ liệu bị đổi sau khi tính toán

Một báo cáo tính tổng tiền từ một danh sách dòng hàng:

```java
import java.util.List;

record Line(String sku, long cents) {}

static long total(List<Line> lines) {
    return lines.stream()
        .mapToLong(Line::cents)
        .sum();
}
```

Với `Line` record chứa `String` và `long`, **phần tử** có thể được xem là value object bất biến phù hợp. Nhưng nếu **danh sách ngoài** được thay đổi sau khi report tính xong, dữ liệu report và danh sách của caller không còn cùng thời điểm:

```java
import java.util.ArrayList;
import java.util.List;

List<Line> source = new ArrayList<>(List.of(
    new Line("BOOK", 1_000L)
));

long reported = total(source); // 1_000
source.add(new Line("PEN", 200L));
long current = total(source);  // 1_200
```

Không có lỗi trong phép `sum`; **dữ liệu đầu vào đã đổi**. Vấn đề xuất hiện khi hệ thống cần một báo cáo gắn với **phiên bản dữ liệu cụ thể**, nhưng không mô tả snapshot/version.

### 10.1. Đừng trộn dữ liệu ở hai thời điểm mà gọi là một báo cáo

Giả sử service đọc danh sách đơn hàng, tính total, rồi nhiều phút sau đọc lại metadata khách hàng cho cùng báo cáo. Nếu cả hai nguồn có thể thay đổi, báo cáo không nhất thiết là snapshot nhất quán theo thời gian.

Tùy yêu cầu:

- Có thể **capture một snapshot bất biến** của dữ liệu cần dùng trong phép tính.
- Có thể gắn **version/timestamp** cho các dữ kiện quan trọng.
- Có thể dùng **transaction/snapshot isolation** của cơ sở dữ liệu khi cần tính nhất quán tại nguồn.
- Có thể chấp nhận dữ liệu gần đúng, nhưng phải công bố freshness/consistency rõ ràng.

### 10.2. Defensive copy không tự tạo transaction ở database

Nếu lấy nhiều truy vấn database ở các thời điểm khác nhau rồi `List.copyOf` từng kết quả, mỗi danh sách có thể độc lập với mutation của Java caller, **nhưng các danh sách chưa chắc cùng một ảnh chụp database**. Bất biến của dữ liệu **sau khi đọc** không giải quyết tính nhất quán của **quy trình đọc**.

## 11. Ownership: ai thực sự được phép sửa?

Aliasing không bắt buộc phải loại bỏ hoàn toàn. Một mô hình khác là xác định rõ **quyền sở hữu dữ liệu** (*ownership*): chỉ một nơi có quyền sửa, các nơi khác chỉ đọc snapshot hoặc dùng giá trị tách biệt.

```text
        Input / caller
             |
        copy khi nhận
             |
             v
     Module sở hữu state
     (có thể mutable nội bộ)
             |
      freeze / snapshot
             |
             v
        Reader / caller
        chỉ giữ giá trị
```

### 11.1. API “nhận rồi giữ nguyên tham chiếu” có thể đòi hợp đồng ownership mạnh

Nếu constructor nhận `ArrayList` và tuyên bố “caller không bao giờ được sửa sau khi chuyển giao”, đó là một kiểu **chuyển quyền sở hữu**. Những ngôn ngữ hoặc hệ thống kiểu dữ liệu có cơ chế ownership/borrowing mạnh có thể kiểm tra một phần luật này; Java/TypeScript thông thường **không tự cưỡng chế** luật đó bằng `final` hoặc `readonly`.

Nếu caller vẫn có alias và vẫn sửa, hợp đồng bằng lời bị vi phạm. Với public API cần an toàn trước caller khó kiểm soát, **defensive copy** thường dễ bảo đảm hơn.

### 11.2. Borrowing chỉ an toàn khi giới hạn rõ thời gian và quyền

Một phương thức có thể mượn một danh sách mutable để **chỉ đọc trong một scope**, nhưng phải có tiền đề:

- Không có writer bất đồng bộ trong lúc đọc hoặc có đồng bộ thích hợp.
- Method không giữ alias quá thời hạn đã định.
- Không trả nested references mutable mà caller sẽ sửa sau.
- Caller và callee cùng tuân thủ contract.

Nếu không thể bảo đảm, hãy tạo snapshot hoặc thiết kế giao diện value object.

### 11.3. Local mutation không phải shared mutation

Một builder có thể sửa `HashMap`/`ArrayList` trong một hàm:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

static Map<String, Long> aggregate(List<String> names) {
    Map<String, Long> counts = new LinkedHashMap<>();
    for (String name : names) {
        counts.merge(name, 1L, Math::addExact);
    }
    return Map.copyOf(counts);
}
```

Ở đây map mutable **không thoát ra** khỏi hàm trước khi đóng băng; không có alias khác tới buffer. Nhưng output `Map.copyOf` **không cam kết iteration order**: nếu order của key là hợp đồng, cần representation khác. Hợp đồng ngữ nghĩa quan trọng hơn việc chỉ thấy `Map.copyOf`.

### 11.4. “Không lộ reference” là một bất biến thiết kế

Với một object cần làm việc như value object, hãy xét từng cửa:

| Cửa | Câu hỏi | Cách bảo vệ khi cần |
| --- | --- | --- |
| Constructor | Có giữ nguyên input mutable không? | Defensive copy/convert |
| Setter | Có nhận object mutable và lưu alias không? | Sao chép hoặc ownership rõ |
| Accessor/getter | Có trả reference mutable nội bộ không? | Snapshot/immutable value |
| Collection element | Phần tử bên trong có mutable không? | Deep value conversion |
| Callback | Có trao reference cho code lạ có thể sửa không? | Expose giá trị an toàn |
| Async task | Có writer khác cùng giữ reference không? | Snapshot, synchronization, ownership |
| Cache | Có trả cùng mutable value cho nhiều caller không? | Cache immutable values, copy có chủ đích |

## 12. Dữ liệu bất biến và xử lý đồng thời: chia sẻ an toàn hơn, nhưng không miễn phí

Aliasing trở nên nguy hiểm hơn khi hai thread **đọc và ghi cùng object mutable**. Trong một thread, vấn đề có thể là kết quả phụ thuộc thứ tự lời gọi. Trong nhiều thread, còn có thêm **data race, visibility và tính nguyên tử**.

```java
import java.util.ArrayList;
import java.util.List;

List<String> shared = new ArrayList<>();

// Ý tưởng sai nếu chạy trên hai thread không có đồng bộ:
// Thread 1: shared.add("A");
// Thread 2: int count = shared.size();
```

Không có đảm bảo rằng hai thao tác trên `ArrayList` được đồng bộ đúng. Nếu nhiều writer cùng thêm, trạng thái bên trong `ArrayList` có thể bị ảnh hưởng ngoài hợp đồng thread safety. Không thể sửa vấn đề chỉ bằng cách khai báo `final List<String> shared`.

### 12.1. Immutable snapshot giảm số đường mutation phải xét

```text
                         immutable S1
                      /       |        \
                reader A  reader B   reader C
                     (không ai sửa S1)

writer sở hữu buffer riêng
          |
          v
      immutable S2
          |
      publish S2
          |
       reader mới
```

Nếu snapshot **thực sự bất biến sâu đối với dữ liệu được chia sẻ**, reader không cần khóa **để ngăn writer sửa chính snapshot ấy**, vì không có writer có quyền sửa nó.

Tuy nhiên:

1. Đối tượng phải được xây xong và **công bố an toàn** (*safe publication*) giữa thread.
2. Những phần tử được chia sẻ phải immutable hoặc có quy tắc ownership tương ứng.
3. Nếu writer muốn tạo phiên bản mới, việc **chọn đúng phiên bản** và **cập nhật nguyên tử** là bài toán khác với bất biến nội dung.
4. Snapshot cũ có thể vẫn sống do reader giữ tham chiếu, ảnh hưởng memory retention.

### 12.2. Công bố snapshot bằng `AtomicReference`

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class RuleBook {
    private final AtomicReference<List<String>> current =
        new AtomicReference<>(List.of());

    List<String> snapshot() {
        return current.get();
    }

    void replace(List<String> newRules) {
        Objects.requireNonNull(newRules, "newRules");
        current.set(List.copyOf(newRules));
    }
}
```

`current.set(...)` công bố reference mới theo cơ chế đồng bộ của `AtomicReference`. Với danh sách `String` bất biến và source được giữ ổn định trong lúc copy, mỗi reader nhận một **snapshot cấu trúc**.

Nếu dùng `List<MutableRule>` và chỉ `List.copyOf`, writer khác vẫn có thể sửa một rule object đã được chia sẻ; bất biến cấu trúc **không làm nội dung rule immutable**.

### 12.3. Đọc hai field độc lập không tạo snapshot chung

```java
// Phản mẫu logic nếu cả hai cần tương ứng cùng version:
// volatile List<String> rules;
// volatile long version;
//
// Writer: rules = newRules; version++;
// Reader: List<String> r = rules; long v = version;
```

Reader có thể quan sát `rules` và `version` của **hai lần publish khác nhau**. Mỗi field volatile riêng không biến cả cặp thành một giao dịch nguyên tử.

Thay bằng một value object:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record RuleSnapshot(long version, List<String> rules) {
    RuleSnapshot {
        rules = List.copyOf(rules);
    }
}

final class VersionedRules {
    private final AtomicReference<RuleSnapshot> state =
        new AtomicReference<>(
            new RuleSnapshot(0L, List.of())
        );

    RuleSnapshot snapshot() {
        return state.get();
    }

    void replace(List<String> rules) {
        List<String> safe = List.copyOf(rules);
        state.updateAndGet(old ->
            new RuleSnapshot(
                Math.addExact(old.version(), 1L),
                safe
            )
        );
    }
}
```

Giờ một lần `snapshot()` trả **cặp version/rules tương ứng** theo một tham chiếu nguyên tử. Nó không tự cung cấp transaction database hoặc cơ chế phân tán, nhưng đơn giản hóa consistency của state **trong JVM**.

### 12.4. Callback `updateAndGet` phải tránh side effect

`AtomicReference.updateAndGet` có thể **đánh giá lại hàm updater** khi nhiều writer tranh chấp. Vì vậy:

```java
// Sai nếu gửi thông báo bắt buộc đúng một lần:
// state.updateAndGet(old -> {
//     sendEmail("Version changed"); // Có thể chạy lặp!
//     return nextSnapshot(old);
// });
```

Hàm updater nên là biến đổi trạng thái **không hiệu ứng bên ngoài**. Ghi audit/thông báo cần được điều phối với idempotency/transaction/outbox nếu nghiệp vụ đòi đúng số lần.

### 12.5. Read-only ≠ thread-safe nếu state vẫn mutable

`Collections.unmodifiableList(backing)` ngăn sửa qua reference wrapper, nhưng thread khác còn giữ `backing` và có thể sửa nó. Khi nhiều thread đọc wrapper và sửa backing không đồng bộ, **không có bảo đảm an toàn** chỉ nhờ tên “unmodifiable”.

## 13. Một snapshot không tự giải quyết TOCTOU

*Time-of-check to time-of-use* (TOCTOU) xảy ra khi điều kiện được kiểm tra ở một thời điểm nhưng dữ liệu cần dùng thay đổi **trước khi thực hiện hành động**.

```java
// Sơ đồ:
// if (inventory.getAvailable() >= requested) {
//     // Thread khác có thể đổi inventory ở đây.
//     inventory.reserve(requested);
// }
```

Giả sử `inventory` mutable được chia sẻ qua nhiều alias. Hai request có thể cùng thấy còn đủ hàng rồi cùng trừ số lượng. Thậm chí nếu mỗi request **đọc một immutable snapshot**, việc commit dựa trên snapshot cũ mà không kiểm tra phiên bản vẫn có thể gây lost update.

### 13.1. Phân biệt ba tầng

1. **Snapshot:** dữ liệu sử dụng cho một lần quyết định không đổi trong lúc tính.
2. **Decision:** hàm thuần từ snapshot + request tới kế hoạch có thể thực hiện.
3. **Atomic commit:** chỉ áp dụng kế hoạch khi state hiện tại vẫn thỏa điều kiện, thường với khóa/transaction/compare-and-swap/version check.

```text
Request ──> Snapshot(v=7) ──> pure decide ──> Plan
                |                              |
                |  state có thể đổi thành v=8  |
                +------------------------------+
                                               |
                                         atomic commit
                                         check version
                                               |
                                    success hoặc conflict
```

**Kết luận:** dữ liệu bất biến giúp quyết định **có thể tái hiện và dễ kiểm thử**, nhưng không thay thế cơ chế đồng bộ/transaction khi nhiều writer thay đổi cùng một trạng thái bên ngoài.

### 13.2. Không dựa vào reference identity như version nghiệp vụ

Hai snapshot có thể là object khác nhau nhưng cùng giá trị; hoặc một mutable object giữ cùng reference nhưng nội dung bị đổi. Vì vậy, nếu domain cần optimistic concurrency, hãy dùng **version rõ ràng và quy tắc tăng version khi mọi dữ kiện ảnh hưởng quyết định thay đổi**, hoặc cơ chế tương đương của storage.

## 14. Persistent data structures và structural sharing

Một phản ứng tự nhiên khi thấy aliasing là **deep-copy toàn bộ dữ liệu** trước mỗi lần sửa. Điều đó có thể bảo vệ độc lập giá trị nhưng tốn nhiều CPU/bộ nhớ khi đồ thị lớn.

Một kỹ thuật quan trọng của FP là **persistent data structure**: thao tác “cập nhật” tạo một **phiên bản logic mới**, trong khi phiên bản cũ vẫn có thể dùng. Các nút thực sự không thay đổi có thể được **chia sẻ** giữa nhiều phiên bản — gọi là *structural sharing*.

```text
      Version V1              Version V2
          root                    root'
         /    \                  /     \
        A      B                A       B'
       / \    / \              / \     / \
      C   D  E   F            C   D   E   F'

  A, C, D, E có thể được chia sẻ nếu bất biến.
  Chỉ nhánh cần thay đổi tạo nút mới.
```

Quan trọng: các nút **được chia sẻ phải không bị sửa**. Nếu `A` là object mutable và code khác thay đổi nó, cả V1 và V2 có thể cùng bị ảnh hưởng, phá tính “phiên bản cũ vẫn nguyên vẹn”.

### 14.1. Không nhầm persistent với lưu trên đĩa

Trong ngữ cảnh cấu trúc dữ liệu của FP, *persistent* nghĩa là **giữ các phiên bản cũ sau update**. Nó không mặc định có nghĩa “đã ghi bền xuống filesystem/database”.

### 14.2. Ví dụ tư duy cập nhật một đường dẫn

Giả sử có tree bất biến:

```text
root
  ├─ left
  │   ├─ A
  │   └─ B
  └─ right
      ├─ C
      └─ D
```

Khi sửa logic `D` thành `D'`:

- Không chỉnh object `D` cũ.
- Tạo `right'` trỏ tới `C` cũ và `D'` mới.
- Tạo `root'` trỏ tới `left` cũ và `right'` mới.
- Giữ `root` để reader đang dùng V1 tiếp tục thấy `D`.

Không cần copy `A`/`B`/`C` nếu chúng bất biến và có thể chia sẻ.

### 14.3. Chi phí phụ thuộc cấu trúc cụ thể

- Một linked list bất biến thường tạo **head mới** để prepend với sharing phần tail; append ở cuối có thể tốn nhiều hơn.
- Một persistent balanced tree thường cập nhật trên **đường đi từ root đến lá**.
- Một vector trie có đặc điểm truy cập và cập nhật khác list liên kết.
- Một `CopyOnWriteArrayList` Java thường copy toàn array khi ghi, **không phải persistent tree có structural sharing theo đường dẫn**.

Không có quy tắc “mọi persistent data structure update \(O(\log n)\)” đúng cho tất cả cấu trúc. Chọn theo workload và benchmark.

### 14.4. Sharing an toàn có thể tăng retention

Nếu giữ hàng trăm phiên bản, nhiều nút chung phải tiếp tục sống cho tới khi không còn phiên bản nào tham chiếu tới chúng. Structural sharing có thể giảm số nút phải cấp phát so với deep-copy, nhưng **không làm bộ nhớ miễn phí**. Cần cân nhắc số snapshot giữ lại, cách xóa history/cache và peak live heap.

## 15. Copy-on-write và snapshot theo tỷ lệ đọc/ghi

Một cấu trúc copy-on-write (COW) cho phép reader giữ phiên bản cũ trong khi writer chuẩn bị bản mới. `CopyOnWriteArrayList` là ví dụ trong Java, phù hợp với tình huống **đọc nhiều, viết hiếm**.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> listeners =
    new CopyOnWriteArrayList<>();
listeners.add("A");
listeners.add("B");

Iterator<String> snapshotIterator = listeners.iterator();
listeners.add("C");

while (snapshotIterator.hasNext()) {
    System.out.println(snapshotIterator.next());
}
// Iterator snapshot chỉ thấy A, B.
```

Iterator của `CopyOnWriteArrayList` nhìn thấy snapshot array ở thời điểm tạo iterator; việc thêm `C` sau đó không làm iterator phải theo dõi array mới. Đây là một loại **snapshot semantics** được thiết kế sẵn.

### 15.1. Không nhầm COW collection với immutable value

`CopyOnWriteArrayList` vẫn là collection **mutable**: caller có thể gọi `add`/`remove` và state logic của collection thay đổi giữa những lần lấy snapshot. Các phần tử mutable cũng không tự được deep-copy.

### 15.2. Khi nào không nên dùng COW?

Nếu mỗi request thêm một mục vào danh sách có hàng triệu phần tử, mỗi thao tác ghi thường phải copy array lớn, tạo chi phí CPU, băng thông bộ nhớ và GC. Với workload write-heavy, có thể chọn builder mutable có owner, concurrent collection, batching hoặc persistent structure khác.

### 15.3. View sống và snapshot phục vụ mục đích khác nhau

Một dashboard cần **giá trị hiện tại liên tục** có thể dùng live view với contract thay đổi được chấp nhận. Một quyết định nghiệp vụ cần **cùng dữ kiện trong suốt phép tính** cần snapshot/version. Đừng chọn một loại chỉ theo tên API mà bỏ qua nhu cầu consistency.

## 16. Deep copy có những giới hạn thực tế

“Cứ clone toàn bộ object graph là xong” không phải một chiến lược mặc định tốt cho mọi ứng dụng.

### 16.1. Graph có thể có chu trình

```text
    Person A ──friend──> Person B
        ▲                  |
        └────friend────────┘
```

Một hàm deep-copy đệ quy ngây thơ có thể **đi lặp vô hạn** nếu không đánh dấu những object đã thăm. Nó cũng có thể vô tình nhân đôi những node lẽ ra phải được chia sẻ.

### 16.2. Identity có thể là một phần ngữ nghĩa

Giả sử hai field cùng trỏ tới một object `Address` duy nhất, và nghiệp vụ cố ý dùng identity để biết chúng là **cùng địa chỉ thực thể**. Deep-copy mỗi field độc lập có thể tạo hai object khác nhau và làm mất alias theo nghĩa identity. Việc phá alias như vậy có thể **đúng** khi tạo value snapshot, nhưng **sai** nếu hệ thống dựa vào identity. Cần mô tả hợp đồng trước khi deep-copy.

### 16.3. Resource handles không phải dữ liệu value dễ clone

Database connection, socket, file descriptor, thread, lock hoặc GPU buffer có **vòng đời và quyền sở hữu**. Không thể xem chúng như object chỉ cần clone đệ quy là có “snapshot bất biến” đúng nghĩa. Thường nên chuyển dữ liệu cần lưu thành **DTO/value object** và để tài nguyên ở tầng quản lý riêng.

### 16.4. Tránh copy thứ không cần copy

`String`, boxed số nguyên, enum và các value object thật sự bất biến có thể được chia sẻ an toàn theo hợp đồng. Không cần tạo một `String` mới cho mỗi field chỉ để “deep-copy toàn đồ thị”.

Hướng thiết kế tốt hơn là:

1. Xác định **dữ liệu nào cần giữ nguyên theo thời gian**.
2. Dùng representation **immutable-by-design** cho phần đó.
3. Chỉ copy các biên mutable cần tách ownership.
4. Dùng structural sharing khi cần nhiều phiên bản.
5. Đo chi phí sao chép, heap retention và cache locality khi hiệu năng quan trọng.

## 17. Case study Java 17: giỏ hàng bị thay đổi qua alias sau khi đã báo giá

Một hệ thống bán hàng có giỏ hàng đang được chỉnh sửa và cần tạo **bản báo giá** cố định. Yêu cầu:

1. Mỗi dòng hàng có SKU, đơn giá tính bằng cents và số lượng hợp lệ.
2. Giỏ hàng có thể tiếp tục được thêm dòng sau khi tạo bản báo giá.
3. Bản báo giá cũ **không được đổi** khi giỏ hàng hiện tại thay đổi.
4. Bên nhận bản báo giá không thể sửa nội dung thông qua accessor.
5. Tổng cents phải đúng với những dòng trong **chính bản báo giá đó**.
6. Nếu phép nhân/cộng số tiền tràn `long`, **phải báo lỗi**, không được trả số sai.
7. Logic dựng báo giá không làm I/O, không phụ thuộc đồng hồ hay trạng thái toàn cục.

### 17.1. Phản mẫu: API làm lộ danh sách mutable nội bộ

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeCart {
    private final List<String> skus = new ArrayList<>();

    void add(String sku) {
        skus.add(sku);
    }

    List<String> items() {
        return skus; // Lộ alias mutable!
    }
}

class UnsafeCartDemo {
    public static void main(String[] args) {
        UnsafeCart cart = new UnsafeCart();
        cart.add("BOOK");

        List<String> quoteItems = cart.items();
        cart.add("PEN");

        System.out.println(quoteItems); // [BOOK, PEN]
        quoteItems.clear();

        System.out.println(cart.items()); // []
    }
}
```

`quoteItems` không phải snapshot. Nó chỉ là **một tên khác** để truy cập `cart.skus`. Việc thêm dòng sau khi tạo “báo giá” làm báo giá thay đổi, và người nhận báo giá có thể xóa ngược nội dung giỏ hàng.

### 17.2. Chọn value object bất biến cho từng dòng

```java
import java.util.Objects;

record LineItem(String sku, long unitCents, int quantity) {
    LineItem {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid line");
        }
    }

    long amountCents() {
        return Math.multiplyExact(unitCents, (long) quantity);
    }
}
```

Ở đây `String` và primitive là các giá trị không sửa được theo API. Không có `byte[]`, `List<MutableItem>` hay nested object mutable trong `LineItem`, nên record là một representation phù hợp cho giá trị dòng hàng.

### 17.3. Chương trình đầy đủ: chỉ xuất bản `Quote` bất biến

Đặt nội dung sau vào file `QuoteSnapshotDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QuoteSnapshotDemo {
    private QuoteSnapshotDemo() {}

    record LineItem(String sku, long unitCents, int quantity) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line item");
            }
        }

        long amountCents() {
            return Math.multiplyExact(
                unitCents, (long) quantity
            );
        }
    }

    record Quote(
        String quoteId,
        List<LineItem> lines,
        long totalCents
    ) {
        Quote {
            Objects.requireNonNull(quoteId, "quoteId");
            if (quoteId.isBlank()) {
                throw new IllegalArgumentException("Blank quoteId");
            }

            // Ngăn alias mutable từ constructor caller.
            lines = List.copyOf(lines);

            // Bảo vệ bất biến: tổng phải khớp snapshot.
            long actual = 0L;
            for (LineItem line : lines) {
                actual = Math.addExact(
                    actual, line.amountCents()
                );
            }
            if (actual != totalCents) {
                throw new IllegalArgumentException(
                    "Total does not match line items"
                );
            }
        }
    }

    static final class Cart {
        private final List<LineItem> mutableLines =
            new ArrayList<>();

        void add(LineItem line) {
            mutableLines.add(
                Objects.requireNonNull(line, "line")
            );
        }

        Quote createQuote(String quoteId) {
            // Chụp lại cấu trúc của giỏ hàng.
            List<LineItem> snapshot =
                List.copyOf(mutableLines);

            // Tính trên đúng snapshot vừa chụp.
            long total = 0L;
            for (LineItem line : snapshot) {
                total = Math.addExact(
                    total, line.amountCents()
                );
            }

            return new Quote(quoteId, snapshot, total);
        }
    }

    public static void main(String[] args) {
        Cart cart = new Cart();
        cart.add(new LineItem("BOOK", 1_000L, 2));

        Quote first = cart.createQuote("Q-1");

        // Giỏ hàng vẫn được phép thay đổi sau khi tạo Q-1.
        cart.add(new LineItem("PEN", 200L, 3));
        Quote second = cart.createQuote("Q-2");

        System.out.println(first.totalCents());  // 2000
        System.out.println(first.lines().size()); // 1

        System.out.println(second.totalCents()); // 2600
        System.out.println(second.lines().size()); // 2

        // Không thể sửa cấu trúc Quote thông qua accessor.
        try {
            first.lines().add(
                new LineItem("HACK", 1L, 1)
            );
            throw new AssertionError("Quote must be immutable");
        } catch (UnsupportedOperationException expected) {
            // Đúng hợp đồng.
        }

        // Constructor Quote cũng tự kiểm tra consistency.
        try {
            new Quote(
                "BAD",
                List.of(new LineItem("A", 100L, 1)),
                999L
            );
            throw new AssertionError("Expected rejection");
        } catch (IllegalArgumentException expected) {
            // Không chấp nhận tổng không khớp.
        }

        System.out.println("PASS");
    }
}
```

### 17.4. Vì sao phương án này ngăn được aliasing?

- `Cart.mutableLines` chỉ là trạng thái cục bộ bên trong giỏ hàng; không có getter trả chính nó.
- `createQuote` tạo `snapshot = List.copyOf(mutableLines)`, nên thêm dòng vào giỏ hàng sau đó không thay đổi `snapshot`.
- Mỗi `LineItem` là record chỉ chứa những giá trị bất biến, nên không có mutation qua nested alias bên trong dòng.
- `Quote` copy danh sách ở constructor để **bảo vệ ngay cả khi được khởi tạo trực tiếp từ một List mutable khác**.
- `Quote.lines()` trả list unmodifiable; bên gọi không thể `add`, `remove` hoặc `set`.
- `totalCents` được tính từ **cùng snapshot** được gắn vào báo giá, và constructor xác minh bất biến.

Một bản copy trong `Cart` và bước `List.copyOf` trong record có thể được JDK xử lý tối ưu nếu source đã unmodifiable phù hợp, nhưng không được phụ thuộc vào reference identity hoặc giả định chắc chắn có/không có allocation. Ở đây **tính đúng của hợp đồng** quan trọng hơn tối ưu một bản copy nhỏ.

### 17.5. Những giới hạn của ví dụ

1. `Cart` chưa được thiết kế cho **nhiều writer thread đồng thời**. Một thread sửa trong khi thread khác copy `mutableLines` đòi đồng bộ/ownership phù hợp.
2. `createQuote` tạo một **snapshot trong bộ nhớ**, chưa có quote ID unique bảo đảm bởi database và chưa commit giá hàng tồn.
3. Nếu giá sản phẩm thay đổi bên ngoài, snapshot báo giá đã chứa **đơn giá tại thời điểm dựng**, không tự cập nhật. Đây có thể là điều mong muốn, nhưng chính sách báo giá có thể yêu cầu thời hạn/version.
4. `LineItem.amountCents` và tổng dùng `Math.addExact`/`multiplyExact`; dữ liệu quá lớn sẽ báo lỗi thay vì trả số tràn.
5. Code mô phỏng giá trị đã được validate; khởi tạo từ JSON/network cần decode và kiểm tra dữ liệu không đáng tin ở ranh giới.

**Tóm lại:** thiết kế tránh đưa alias mutable vào kết quả nghiệp vụ, nhưng không giả vờ giải quyết transaction, concurrency hoặc logic giá hàng ngoài hệ thống.

## 18. Kiểm thử aliasing: không chỉ test kết quả ngay lúc tạo

Lỗi aliasing thường **không lộ ở phép đọc đầu tiên**. Nó lộ khi **ai đó sửa object sau khi kết quả được tạo**. Vì vậy một bộ test tốt cần kiểm tra **hai thời điểm**.

### 18.1. Test sau khi sửa input của constructor

```java
import java.util.ArrayList;
import java.util.List;

class BasketTest {
    public static void main(String[] args) {
        List<String> source =
            new ArrayList<>(List.of("A"));

        Basket basket = new Basket(source);
        source.add("B");

        if (!basket.items().equals(List.of("A"))) {
            throw new AssertionError("Input alias escaped");
        }
    }
}
```

`Basket` là record đã định nghĩa ở mục 7, cần được đặt trong cùng package hoặc file phù hợp.

### 18.2. Test sau khi sửa collection từ accessor

```java
import java.util.List;

Basket basket = new Basket(List.of("A"));
try {
    basket.items().add("B");
    throw new AssertionError("Accessor exposed mutation");
} catch (UnsupportedOperationException expected) {
    // Bảo đảm không thể sửa collection qua accessor.
}
```

Đây là test **mutation qua một đường truy cập khác**: nếu API trả trực tiếp `ArrayList` mutable, test sẽ phát hiện.

### 18.3. Test nested alias

```java
import java.util.List;

MutableAddress address = new MutableAddress("A");
List<MutableAddress> snapshot =
    List.copyOf(List.of(address));

address.city = "B";

if (!snapshot.get(0).city.equals("B")) {
    throw new AssertionError("Unexpected deep copy");
}
```

Đây là một **test minh họa rủi ro**, không phải test của một API tốt: nó cho thấy `List.copyOf` không tạo snapshot giá trị sâu. Test của một API hứa deep immutability phải **assert điều ngược lại** sau khi conversion sang value object bất biến.

### 18.4. Test record chứa array tại cả hai ranh giới

```java
byte[] input = {1, 2};
ByteSnapshot value = new ByteSnapshot(input);

input[0] = 50;
if (value.data()[0] != 1) {
    throw new AssertionError("Constructor alias leak");
}

byte[] exposed = value.data();
exposed[1] = 99;
if (value.data()[1] != 2) {
    throw new AssertionError("Accessor alias leak");
}
```

Kiểm thử cả **mutation bên gọi giữ trước constructor** lẫn **mutation qua accessor**. Chỉ kiểm một chiều có thể bỏ sót nửa vấn đề.

### 18.5. Test tính nhất quán giá trị tổng

Với `QuoteSnapshotDemo.Quote`:

```java
QuoteSnapshotDemo.Cart cart = new QuoteSnapshotDemo.Cart();
cart.add(new QuoteSnapshotDemo.LineItem("A", 100L, 2));

QuoteSnapshotDemo.Quote old = cart.createQuote("Q");
cart.add(new QuoteSnapshotDemo.LineItem("B", 200L, 1));

if (old.totalCents() != 200L ||
    old.lines().size() != 1) {
    throw new AssertionError("Quote changed via cart alias");
}
```

Ngữ cảnh ở đây là code cùng package với `QuoteSnapshotDemo`, như đã khai báo ở mục 17.

### 18.6. Differential/property-based tests

Ngoài ví dụ cố định, hãy sinh các danh sách dòng hợp lệ với seed cố định rồi kiểm tra:

- Tổng từ `Quote.lines()` đúng bằng `Quote.totalCents()`.
- Với cùng snapshot, kết quả không đổi khi cart được thêm dòng sau đó.
- Những SKU/dòng trùng vẫn giữ đúng bội số và encounter order của snapshot.
- Dữ liệu không hợp lệ bị từ chối; không biến lỗi overflow thành tổng tiền âm giả.
- Caller không thể thay đổi cấu trúc `Quote.lines()`.

Các phép test ngẫu nhiên **không chứng minh mọi trạng thái**, nhưng giúp phát hiện những trường hợp boundary mà các test ví dụ ít gặp.

### 18.7. Race test và quyền sở hữu

Với concurrency, không nên chỉ chạy hai thread một lần rồi kết luận “không có race”. Bản có shared mutable state cần cơ chế đồng bộ đúng theo Java Memory Model; test cạnh tranh bổ sung bằng chứng, không thay chứng minh thiết kế. Dùng synchronization/atomic snapshot và test version consistency, lost updates, immutable child objects.

## 19. Lỗi thiết kế thường gặp khi cố “làm dữ liệu bất biến”

| Phản mẫu | Vì sao sai hoặc chưa đủ? | Hướng sửa |
| --- | --- | --- |
| `final List<T> items` | Chỉ cố định reference | Dùng representation bất biến/defensive copy |
| Record chứa `ArrayList` đầu vào | Caller còn alias vào list | Copy trong constructor |
| Getter trả mutable field | Caller có thể sửa state nội bộ | Snapshot/immutable value |
| `Collections.unmodifiableList(backing)` khi cần snapshot | Mutation backing vẫn nhìn thấy | `List.copyOf`/copy thích hợp |
| `List.copyOf(List<MutableItem>)` rồi gọi deep immutable | Phần tử vẫn chia sẻ reference | Chuyển phần tử sang value object bất biến |
| `new ArrayList<>(list)` rồi tin nested graph độc lập | Shallow copy | Copy/convert nested mutable data |
| `Arrays.asList(array)` rồi coi là immutable | View backed bởi array, `set` được | Snapshot mới |
| `subList` dùng như snapshot lịch sử | Chia sẻ backing list | Copy phần cần giữ |
| `asReadOnlyBuffer` rồi bỏ qua writer alias | Backing bytes có thể đổi | Ownership hoặc copy dữ liệu |
| `final`, `const`, `readonly` được xem là deep freeze | Khác mức bảo đảm | Kiểm tra compiler và runtime semantics |
| `Object.freeze(root)` mà nested object còn mutable | Shallow freeze | Deep conversion/freeze có kiểm soát |
| Spread `{...obj}` rồi sửa nested array | Shallow copy | Copy nested đúng tầng |
| Deep-copy graph không theo dõi node đã thăm | Có thể lặp vô hạn ở cycle | Identity map/graph-aware copy |
| Deep-copy tất cả tài nguyên | Resource handle có lifecycle/identity | Tách DTO và resource ownership |
| Shared mutable `HashMap` trong parallel callback | Data race/lost updates | Collector phù hợp, owned state hoặc concurrent design |
| Không dùng version khi nhiều writer commit | Snapshot có thể đã stale | Atomic commit/version checking |
| Copy hai field ở hai thời điểm khác nhau | Không phải một snapshot nhất quán | Một value object/transaction phù hợp |
| Cache object mutable dùng chung | Caller có thể phá state cache | Cache immutable values hoặc giới hạn quyền |
| Trả mutable builder để tránh copy | Buffer thoát scope, alias mới xuất hiện | Freeze ở boundary |
| Deep copy toàn bộ sau mỗi bước | Tốn CPU/heap, tăng GC không cần thiết | Persistent sharing/local builder tùy workload |
| Chỉ test dữ liệu ngay sau constructor | Không thấy mutation sau này | Test input/output aliases sau khi tạo |
| Nhầm `==` với `equals` | Identity khác value equality | Xác định semantics mong muốn |
| Nhầm snapshot bất biến với database transaction | Không giải quyết consistency upstream | Storage isolation/atomic update |
| Tin rằng API đọc ở nhiều thread tự động an toàn | Có thể chia sẻ mutable backing | Safe publication và immutable graph |

## 20. Đánh đổi hiệu năng: bất biến là công cụ để kiểm soát trạng thái

Aliasing có thể khiến bug khó tìm, nhưng loại bỏ bằng cách **copy mọi object sau mỗi thao tác** cũng không phải giải pháp luôn tốt. Một thiết kế thực tế phải cân bằng **tính đúng, lượng bộ nhớ, CPU, GC, latency và độ dễ suy luận**.

### 20.1. So sánh các chiến lược

| Chiến lược | Ưu điểm | Rủi ro/chi phí | Phù hợp khi |
| --- | --- | --- | --- |
| **Immutable value objects** | Ít đường mutation, dễ cache/test/chia sẻ | Phải tạo giá trị mới khi cập nhật | Dữ liệu miền, command/result, DTO |
| **Mutable local accumulator rồi freeze** | Giảm copy lặp, output ổn định | Phải tránh để buffer thoát phạm vi | Batch transform, tổng hợp một lần |
| **Defensive copy ở biên** | Chặn alias caller giữ | Copy có CPU/heap cost | Public API, đối tượng sống dài |
| **Unmodifiable live view** | Không copy toàn backing | Backing thay đổi, có thể khó suy luận | Chủ động cần dữ liệu live |
| **Persistent structural sharing** | Giữ nhiều version với sharing | Nút mới, pointer chasing, retained heap | Undo/history, state versioning |
| **Copy-on-write** | Reader có snapshot rẻ, tránh lock quanh đọc dữ liệu | Viết copy, GC/memory | Read-heavy, write-rare |
| **Owner mutable state + synchronization** | Giảm copy trong write-heavy | Concurrency/ownership phức tạp | Bộ đếm/cache/worker nội bộ |
| **Deep copy toàn graph** | Tách nhiều alias khi triển khai đúng | Đắt, có cycle/identity/resource issues | Chỉ khi yêu cầu snapshot sâu thực sự |

### 20.2. Một ví dụ chi phí dễ nhận diện

Nếu xây danh sách \(n\) phần tử bằng cách tạo bản sao toàn bộ sau mỗi append, số reference được sao chép xấp xỉ:

\[
0+1+\cdots +(n-1)=\frac{n(n-1)}{2}=O(n^2).
\]

Trong khi đó, một buffer `ArrayList` mutable riêng rồi `List.copyOf` một lần thường có tổng công việc **tuyến tính theo số phần tử** trong mô hình ArrayList thông thường. Nếu ứng dụng cần tất cả phiên bản sau mỗi append, đó lại là bài toán khác, có thể cân nhắc persistent structure.

### 20.3. Số lượng alias là một biến của độ khó suy luận

Chi phí không chỉ đo bằng CPU. Một mutable object có 20 alias nằm ở các module khác nhau có nhiều nơi có thể sửa nó, khiến:

- Khi đọc một giá trị sai, khó tìm ra ai sửa.
- Unit test dễ lệ thuộc thứ tự chạy và fixture chia sẻ.
- Concurrency tạo thêm các lịch thực thi.
- Cache/memoization không còn bảo đảm ổn định theo key.
- API thay đổi implementation có thể làm lộ bug ở nơi khác.

Một bản defensive copy ở đúng boundary có thể đáng chi phí vì nó **giảm coupling và phạm vi phải suy luận**, dù tạo thêm object.

### 20.4. Benchmark phải giữ cùng hợp đồng

Không công bằng khi so:

- Bản A trả list mutable gốc mà caller còn quyền sửa.
- Bản B tạo immutable snapshot độc lập.

Rồi gọi A “nhanh hơn” mà bỏ qua rằng nó **không thực hiện cùng hợp đồng an toàn**. Nếu muốn so performance, hãy bảo đảm cả hai phương án đều đáp ứng cùng yêu cầu về giá trị, thứ tự, mutability, lỗi và version.

### 20.5. Không tối ưu khi chưa biết workload

Với danh sách 20 listener cập nhật mỗi ngày vài lần, copy-on-write có thể đủ đơn giản. Với hàng triệu sự kiện được append liên tục, copy array sau mỗi event có thể rất đắt. Với cây tài liệu có 100 phiên bản undo, structural sharing có thể giảm tổng chi phí. Với một báo cáo duy nhất, mutable local builder rồi freeze có thể hợp lý hơn.

**Thử nghiệm, đo đạc và contract tests** là cách đánh giá phương án, không phải một khẩu hiệu “immutable luôn nhanh hơn” hay “mutable luôn rẻ hơn”.

## 21. Bài tập thực hành có lời giải

### Bài 1 — hai biến hay hai đối tượng?

```java
List<String> a = new ArrayList<>(List.of("X"));
List<String> b = a;
b.add("Y");
```

**Hỏi:** `a` có bao nhiêu phần tử?

**Đáp án:** Hai: `["X","Y"]`. `b` là alias của `a` đối với cùng `ArrayList`, không phải một list mới.

### Bài 2 — gán lại và mutation

```java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = a;
a = new ArrayList<>(List.of("B"));
b.add("C");
```

**Hỏi:** cuối cùng `a` và `b` chứa gì?

**Đáp án:** `a` chứa `["B"]`, `b` chứa `["A","C"]`. Gán lại `a` đổi reference riêng của nó; mutation qua `b` chỉ tác động object cũ.

### Bài 3 — `final` có bảo vệ list không?

```java
final List<Integer> items = new ArrayList<>();
items.add(5);
```

**Hỏi:** code có hợp lệ không?

**Đáp án:** Có. `final` ngăn gán lại `items`, không ngăn gọi method sửa đối tượng được tham chiếu. Nếu muốn list không cho sửa, cần API unmodifiable và bảo vệ các alias mutable còn tồn tại.

### Bài 4 — Java pass-by-value

```java
static void replace(List<String> values) {
    values = new ArrayList<>(List.of("NEW"));
}
```

**Hỏi:** gọi `replace(original)` có làm biến `original` của caller trỏ tới list mới không?

**Đáp án:** Không. Method nhận **bản sao của giá trị tham chiếu**; phép gán lại `values` chỉ đổi biến local. Nếu method gọi `values.add(...)`, nó có thể sửa object caller đang trỏ tới.

### Bài 5 — đồng nhất và bằng nhau

```java
List<String> a = new ArrayList<>(List.of("A"));
List<String> b = new ArrayList<>(List.of("A"));
```

**Hỏi:** `a == b` và `a.equals(b)`?

**Đáp án:** `a == b` là false vì hai list khác reference; `a.equals(b)` là true vì `List.equals` so nội dung theo thứ tự. Không lấy `equals` làm bằng chứng không có nested alias.

### Bài 6 — shallow copy

```java
MutableAddress address = new MutableAddress("A");
List<MutableAddress> first = List.of(address);
List<MutableAddress> second = new ArrayList<>(first);
address.city = "B";
```

**Hỏi:** `second.get(0).city` là gì?

**Đáp án:** `"B"`. `second` là list mới nhưng vẫn chứa reference `address` cũ. Đây là shallow copy.

### Bài 7 — unmodifiable view hay snapshot?

```java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);
source.add("B");
```

**Hỏi:** hai kết quả có gì?

**Đáp án:** `view` là `["A","B"]`, `snapshot` là `["A"]`. View phản ánh backing list; snapshot cấu trúc không phản ánh mutation của source mutable về sau.

### Bài 8 — `List.copyOf` có deep-copy không?

```java
MutableAddress a = new MutableAddress("A");
List<MutableAddress> values = List.copyOf(List.of(a));
a.city = "B";
```

**Đáp án:** `values.get(0).city` là `"B"`. `List.copyOf` giữ reference tới phần tử mutable; cần value conversion nếu muốn deep immutability.

### Bài 9 — thiết kế record bất biến với List

Cho record:

```java
record Team(List<String> names) {}
```

**Hỏi:** sửa để caller không thể đổi danh sách sau khi xây `Team`.

**Đáp án:**

```java
record Team(List<String> names) {
    Team {
        names = List.copyOf(names);
    }
}
```

Vì `String` bất biến, record này có snapshot semantics phù hợp. `List.copyOf` từ chối list null và phần tử null, giúp policy rõ nhưng cần được mô tả trong hợp đồng.

### Bài 10 — mảng trong record

```java
record Packet(byte[] data) {}
```

**Hỏi:** vì sao chưa là immutable value? Nêu hai đường sửa.

**Đáp án:** (1) Caller giữ mảng input và sửa sau constructor; (2) caller gọi `packet.data()` rồi sửa array nhận được. Cần copy tại **constructor và accessor**. Nếu muốn value equality theo nội dung array, cần `equals`/`hashCode` tương ứng.

### Bài 11 — `subList` có copy không?

```java
List<String> source =
    new ArrayList<>(List.of("A", "B", "C"));
List<String> slice = source.subList(0, 2);
slice.set(0, "X");
```

**Đáp án:** `source` trở thành `["X","B","C"]` vì `subList` là view trên backing list. Muốn snapshot phần cắt, dùng `List.copyOf(source.subList(0,2))` với các phần tử immutable phù hợp.

### Bài 12 — `Arrays.asList`

```java
String[] array = {"A", "B"};
List<String> values = Arrays.asList(array);
array[0] = "C";
```

**Đáp án:** `values.get(0)` là `"C"`. List này backed bởi array; cố định độ dài không phải immutable. `values.set(1, "D")` cũng sửa array gốc.

### Bài 13 — `const` trong JavaScript

```js
const a = { count: 1 };
const b = a;
b.count = 2;
```

**Đáp án:** `a.count` là `2`. `const` cấm gán lại biến `a` nhưng không cấm sửa object qua alias `b`.

### Bài 14 — `readonly` TypeScript

```ts
type Item = { readonly name: string };
const mutable = { name: "A" };
const view: Item = mutable;
mutable.name = "B";
```

**Đáp án:** `view.name` là `"B"`. `readonly` được TypeScript kiểm tra ở đường truy cập typed đó; object runtime vẫn mutable qua alias `mutable`.

### Bài 15 — spread và nested alias

```js
const a = { tags: ["A"] };
const b = { ...a };
b.tags.push("B");
```

**Đáp án:** `a.tags` là `["A","B"]`. Spread tạo object ngoài mới nhưng giữ reference tới nested array.

### Bài 16 — `Object.freeze` nông

```js
const profile = Object.freeze({
  preferences: { theme: "light" }
});
profile.preferences.theme = "dark";
```

**Đáp án:** Nested `preferences.theme` có thể thành `"dark"` vì root-only freeze không tự freeze object con. Cần deep immutable design nếu contract yêu cầu.

### Bài 17 — closure và purity

```java
List<Integer> state = new ArrayList<>(List.of(1));
Supplier<Integer> f = state::size;
int first = f.get();
state.add(2);
int second = f.get();
```

**Đáp án:** `first == 1`, `second == 2`. `Supplier` đọc state ngoài qua alias, nên dù không có tham số, nó **không thuần theo nghĩa giá trị cố định**.

### Bài 18 — mutation local có làm mất FP không?

```java
static List<Integer> doubles(List<Integer> input) {
    List<Integer> local = new ArrayList<>();
    for (int x : input) local.add(x * 2);
    return List.copyOf(local);
}
```

**Đáp án:** Không nhất thiết. Buffer local không thoát scope dưới dạng mutable; nếu input ổn định và không có I/O/global state, hàm có hành vi thuần theo input. Nếu output bị sửa qua alias khác thì thiết kế mới có vấn đề; với `Integer` bất biến, `List.copyOf` bảo vệ cấu trúc.

### Bài 19 — alias trong cache

Một cache trả `Map<String, MutableUser>` trực tiếp cho caller. Sau đó caller sửa `user.status`. Những request khác đọc cache có thể thấy gì?

**Đáp án:** Có thể thấy trạng thái mới dù chúng không tự gọi lệnh sửa. Cache đã phát tán aliases tới object mutable. Dùng immutable values, copy khi trả hoặc thiết kế quyền sở hữu/cập nhật qua API được kiểm soát.

### Bài 20 — thread safety

```java
final List<String> shared = new ArrayList<>();
```

Hai thread cùng gọi `shared.add(...)`. `final` đã làm nó thread-safe chưa?

**Đáp án:** Chưa. `final` chỉ cố định field/reference; `ArrayList` không hỗ trợ nhiều writer không đồng bộ. Cần synchronization, concurrent collection hoặc ownership/immutable snapshots phù hợp.

### Bài 21 — snapshot và transaction

Một request đọc snapshot inventory v=7, tính được còn đủ hàng, nhưng writer khác commit v=8 trước khi request thực hiện reserve. Chỉ có immutable snapshot đã đủ không?

**Đáp án:** Chưa. Snapshot cho quyết định nhất quán **trên v=7**, nhưng commit cần kiểm tra version/trạng thái hiện tại và áp dụng atomically hoặc trả conflict. Bất biến không tự ngăn TOCTOU.

### Bài 22 — nhiều field cần consistency

Một object có `volatile List<Rule> rules` và `volatile long version` được writer cập nhật riêng. Reader có được bảo đảm cặp cùng phiên bản?

**Đáp án:** Không. Hai field riêng không phải cập nhật nguyên tử chung. Gói thành `RuleSnapshot(version,rules)` bất biến rồi publish một reference, hoặc dùng synchronization/transaction phù hợp.

### Bài 23 — callback CAS

`AtomicReference.updateAndGet` được dùng để tăng version. Có nên gọi `sendEmail` bên trong updater?

**Đáp án:** Không, nếu email bắt buộc gửi đúng một lần; updater có thể được đánh giá lại khi CAS tranh chấp. Đặt pure state transition trong updater và thực hiện hiệu ứng theo cơ chế idempotency/transaction được thiết kế riêng.

### Bài 24 — structural sharing

Một cây bất biến V2 thay đổi một lá so với V1. Có thể chia sẻ những nhánh nào?

**Đáp án:** Có thể chia sẻ các **nút bất biến không nằm trên đường cập nhật**, còn các nút từ lá thay đổi đến root cần tạo phiên bản mới theo cấu trúc được dùng. Nếu nút được chia sẻ vẫn mutable thì update qua alias có thể phá cả V1 và V2.

### Bài 25 — chọn chiến lược

Ba workload:

1. Có 40 listener, đọc liên tục nhưng cập nhật mỗi ngày vài lần.
2. Có hàng triệu event được gộp vào một báo cáo cuối.
3. Một trình biên tập cần giữ hàng trăm phiên bản cây để undo.

**Đáp án:** (1) COW/snapshot là ứng viên đáng thử; (2) mutable local accumulator rồi freeze output hoặc streaming/batch phù hợp; (3) persistent structure với structural sharing. Vẫn cần đo kích thước thực, tỷ lệ đọc/ghi, memory retention và hợp đồng thứ tự/lỗi.

## 22. Checklist thiết kế và kiểm thử để tránh mutation qua alias khác

### 22.1. Kiểm tra mô hình dữ liệu

1. **Có phân biệt biến tham chiếu với object không?** `b = a` không đồng nghĩa copy object.
2. **Có phân biệt reassign với mutation không?** Đổi biến local khác với sửa object được nhiều nơi giữ.
3. **Có phân biệt identity với value equality không?** `==` và `equals` trả lời câu hỏi khác nhau.
4. **Có xác định đường truy cập cùng trỏ tới một object không?** Theo dõi cả field, getter, tham số và collection element.
5. **Có object mutable lồng nhau không?** Snapshot cấu trúc chưa chắc snapshot giá trị.
6. **Có closure/callback capture state ngoài không?** Function type không bắt buộc pure.
7. **Có shared static/cache state không?** Xem ai được sửa và ai có thể quan sát.
8. **`final`, `const`, `readonly` có bị hiểu như deep immutable không?** Kiểm tra đúng mức bảo đảm.

### 22.2. Kiểm tra biên constructor và accessor

9. **Constructor có giữ reference mutable do caller đưa vào không?** Cân nhắc defensive copy hoặc ownership.
10. **Getter có trả mutable internal field không?** Tránh lộ alias.
11. **Record có chứa `List`, `Map`, `byte[]` hoặc object con mutable không?** Record không tự deep-copy.
12. **Mảng có copy ở cả hai chiều không?** Constructor nhận và accessor trả đều có thể lộ alias.
13. **Có yêu cầu value equality cho array không?** Chú ý `Arrays.equals`/`hashCode`.
14. **Có dùng `List.copyOf` cho list chứa mutable elements không?** Cần đánh giá sâu hơn.
15. **Có chính sách cho `null` không?** `List.copyOf` từ chối null và phần tử null.
16. **Có yêu cầu thứ tự không?** `Map.copyOf` không cam kết insertion order.

### 22.3. Kiểm tra view và snapshot

17. **API trả live view hay snapshot?** Đừng đặt tên “readonly” rồi mặc định dữ liệu không đổi theo thời gian.
18. **Có `Collections.unmodifiableList` bọc backing mutable không?** Mutation qua backing vẫn nhìn thấy.
19. **Có dùng `subList` như bản copy không?** `subList` là view.
20. **Có dùng `Arrays.asList` như immutable collection không?** Backed bởi array và cho `set`.
21. **Có read-only `ByteBuffer` dùng chung backing mutable không?** Read-only không có nghĩa dữ liệu bên dưới cố định.
22. **Có alias giữa các phần tử của nhiều collection khác nhau không?** Shallow copy vẫn giữ chúng.
23. **Snapshot có được tạo từ source ổn định không?** Copy không tự là transaction khi source bị sửa đồng thời.
24. **Có chỉ giữ dữ liệu cần thiết không?** Tránh giữ resource handle/lifetime dài vô ích.

### 22.4. Kiểm tra FP, concurrency và tính nhất quán

25. **Pure function có phụ thuộc vào mutable object bên ngoài không?** Nếu có, đầu ra có thể đổi theo thời gian.
26. **Có thể đặt mutation trong local scope và freeze ở biên không?** Tránh phát tán builder.
27. **Reader và writer có dùng chung mutable object không?** Thiết kế ownership/synchronization.
28. **Immutable snapshot có được safe-publish giữa thread không?** Dùng primitive đồng bộ đúng hợp đồng Java Memory Model.
29. **Nhiều field có phải một phiên bản nhất quán không?** Cân nhắc một immutable snapshot object.
30. **CAS updater có side effect không?** Tránh hiệu ứng bắt buộc đúng một lần trong callback có thể bị gọi lại.
31. **Quyết định dựa trên snapshot cũ có được kiểm tra tại commit không?** Tránh TOCTOU và lost update.
32. **Có giữ nhiều phiên bản không?** Cần kiểm soát history/cache và memory retained.
33. **Structural sharing có dùng các node bất biến thực sự không?** Không cho mutation làm thay đổi phiên bản cũ.

### 22.5. Kiểm tra chi phí và bằng chứng

34. **Có deep-copy quá mức không?** Chỉ copy mutable boundary thực sự cần.
35. **Có copy toàn collection sau mỗi append không?** Cân nhắc \(O(n^2)\).
36. **Có workload read-heavy hay write-heavy?** COW và mutable ownership phù hợp khác nhau.
37. **Có test mutation sau khi constructor trả không?** Thử sửa input gốc.
38. **Có test mutation qua getter không?** Thử sửa output và xác minh trạng thái gốc không đổi.
39. **Có test nested alias không?** Thử sửa phần tử qua một collection khác.
40. **Có test giá trị tổng hợp vẫn đúng sau khi nguồn đổi không?** Kết quả snapshot phải cố định theo version.
41. **Có test concurrency/atomicity theo contract không?** Không chỉ dựa vào một lần chạy may mắn.
42. **Benchmark có so cùng semantics không?** Output mutable và output immutable không phải hai implementation tương đương nếu API hứa snapshot.

## 23. Tóm tắt bằng một phép kiểm tra tư duy

Trước khi tin rằng một cấu trúc dữ liệu “không đổi”, hãy tự hỏi:

> “Nếu tôi không sửa nó ở đây, **có đường truy cập nào khác vẫn sửa được chính trạng thái mà tôi sẽ đọc không?**”

Nếu câu trả lời là **có**, dữ liệu chưa thực sự bất biến theo hợp đồng bạn đang cần — ngay cả khi biến là `final`, type là `readonly`, collection được bọc `unmodifiable`, hoặc một record giữ field cuối cùng.

Điểm khác biệt quan trọng:

```text
       Cùng reference
       /           \
    Reader       Writer
       \           /
         mutable data
       => kết quả phụ thuộc mutation

       Snapshot bất biến
       /           \
    Reader A      Reader B
          cùng giá trị
       => dễ suy luận theo dữ liệu
```

Một **value object bất biến** làm việc như một giá trị, không phải như một hộp trạng thái mà bất kỳ alias nào cũng có thể sửa. **Defensive copy** bảo vệ biên nhận/trả; **ownership** làm rõ ai được quyền thay đổi; **structural sharing** cho phép tái sử dụng dữ liệu bất biến giữa các phiên bản; **snapshot/version/atomic commit** giúp xử lý nhất quán khi nhiều writer có thể cạnh tranh.

Điều đó không có nghĩa phải tránh mọi biến mutable. Một **buffer cục bộ**, không có alias bên ngoài, được dùng để xây kết quả rồi đóng băng có thể vừa hiệu quả vừa giữ **hành vi thuần**. Vấn đề đáng loại bỏ là **mutation ngoài ý muốn qua một đường truy cập khác**, vì nó làm suy yếu khả năng dự đoán, kiểm thử và hợp thành hàm.

**Kết luận:** Aliasing là hiện tượng nhiều đường truy cập cùng dẫn đến một trạng thái. Khi trạng thái ấy mutable, một dòng code không hề sửa dữ liệu vẫn có thể nhìn thấy dữ liệu thay đổi. Muốn thiết kế theo tư duy lập trình hàm, hãy làm rõ **giá trị, tham chiếu, thời điểm snapshot, quyền sở hữu và biên hiệu ứng**. Khi mọi đường mutation được kiểm soát, dữ liệu trở nên đáng tin cậy để suy luận, tái sử dụng và chia sẻ — cả trong chương trình tuần tự lẫn hệ thống nhiều thành phần.





