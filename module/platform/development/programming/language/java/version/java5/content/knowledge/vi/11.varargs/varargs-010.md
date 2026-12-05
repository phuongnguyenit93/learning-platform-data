# Tác động khi phương thức thay đổi hoặc làm lộ mảng tham số

Từ Java 5, **varargs** (variable-length arguments) cho phép phương thức nhận số lượng đối số linh hoạt với cú pháp `T...`. Cách viết này rất tiện cho các phương thức xử lý một nhóm giá trị, nhưng bên trong phương thức, tham số varargs **vẫn là một mảng `T[]` có thể thay đổi**. Nếu mã sửa các phần tử mảng hoặc giữ/trả lại tham chiếu mảng, thay đổi đó có thể tác động trực tiếp đến dữ liệu của bên gọi.

Đây là một vấn đề thiết kế API vẫn quan trọng trong Java hiện đại: hợp đồng của phương thức có cho phép sửa dữ liệu đầu vào hay không, đối tượng có được bảo vệ khỏi chỉnh sửa từ ngoài hay không, và làm thế nào để ngăn chia sẻ tham chiếu không mong muốn. Với generic varargs, việc làm lộ mảng còn có thể dẫn đến **heap pollution** và lỗi kiểu dữ liệu lúc chạy.

**Mục tiêu bài học:** hiểu mảng được tạo và truyền thế nào khi gọi varargs; nhận diện việc thay đổi mảng đầu vào, làm lộ mảng và giữ tham chiếu; áp dụng **defensive copy** khi cần; sử dụng collection một cách phù hợp; và nhận biết điều kiện an toàn của `@SafeVarargs`.

> Phạm vi: varargs là tính năng từ Java 5; bài tập trung vào các cách dùng còn phù hợp hiện nay. Những API bổ trợ xuất hiện sau Java 5, chẳng hạn `Objects.requireNonNull` (Java 7), `@SafeVarargs` (Java 7) và `List.copyOf` (Java 10), được ghi rõ khi sử dụng.

## 1. Varargs là mảng thật, không phải một collection đặc biệt

Phương thức:

```java
static void show(String... values) {
    System.out.println(values.getClass().isArray()); // true nếu values != null
    System.out.println(values.length);
}
```

Có thể gọi bằng nhiều cách:

```java
show();                              // 0 phần tử
show("A");                           // 1 phần tử
show("A", "B", "C");                 // 3 phần tử
show(new String[] {"A", "B", "C"});  // 3 phần tử
```

Trong thân phương thức, `values` luôn có **kiểu khai báo `String[]`**. Điều quan trọng nằm ở nguồn gốc của mảng:

| Cách gọi | Mảng mà phương thức nhận được | Quan hệ với bên gọi |
| --- | --- | --- |
| `show()` | Mảng rỗng phục vụ lời gọi varargs | Caller không truyền một mảng sẵn có |
| `show("A", "B")` | Mảng được tạo để chứa các đối số varargs | Thường là mảng tạm dành cho lời gọi này |
| `show(existing)` với `existing` là `String[]` | Chính mảng `existing` được truyền vào | Caller và callee cùng giữ một tham chiếu mảng |
| `show((String[]) null)` | Tham chiếu mảng `null` | Không có mảng để đọc hoặc sửa |
| `show((String) null)` | Mảng một phần tử chứa `null` | Khác với truyền cả mảng `null` |

Trong ngữ nghĩa của Java, lời gọi với nhiều đối số riêng lẻ được thực hiện thông qua mảng varargs tương ứng. JVM/JIT có thể tối ưu một số cấp phát, nên không nên suy từ cú pháp rằng luôn có một chi phí cấp phát cụ thể ở runtime. **Cơ chế chia sẻ tham chiếu** vẫn phải được xét theo cách truyền đối số.

### Ví dụ chứng minh hai cách gọi khác nhau

```java
class VarargsArrayDemo {
    static void replaceFirst(String... values) {
        if (values.length > 0) {
            values[0] = "REPLACED";
        }
    }

    public static void main(String[] args) {
        String[] source = {"A", "B"};
        replaceFirst(source);
        System.out.println(source[0]); // REPLACED

        String first = "A";
        replaceFirst(first, "B");
        System.out.println(first);     // A
    }
}
```

Lần gọi `replaceFirst(source)` chuyển trực tiếp tham chiếu đến `source`. Việc gán `values[0]` sửa chính mảng đó. Lần gọi `replaceFirst(first, "B")` dùng một mảng varargs tạo cho lời gọi; biến `first` chỉ giữ tham chiếu tới chuỗi ban đầu, không phải một ô của mảng varargs. Việc gán phần tử mảng **không gán lại biến `first`**.

## 2. Sửa phần tử khác với gán lại tham số

Trong Java, tham số phương thức được truyền **theo giá trị**. Với kiểu tham chiếu, giá trị được sao chép vào tham số là **tham chiếu đến đối tượng**. Do đó:

- Sửa một phần tử `values[i]` tác động đến **nội dung mảng** mà tham số trỏ tới.
- Gán `values = new String[] {...}` chỉ thay **tham chiếu cục bộ trong phương thức**; không thay tham chiếu của biến bên gọi.

Ví dụ:

```java
static void tryChanges(String... values) {
    values[0] = "changed element";    // Sửa mảng ban đầu.
    values = new String[] {"local"};  // Chỉ đổi tham chiếu cục bộ.
    values[0] = "changed local";       // Sửa mảng mới.
}

String[] items = {"original"};
tryChanges(items);
System.out.println(items[0]); // changed element
```

Nếu thay `values[0]` trước khi gán lại bằng một giá trị khác, bên gọi sẽ nhìn thấy giá trị đó khi truyền sẵn mảng. Hai thao tác này không thể được coi là tương đương.

**Lưu ý về đối tượng phần tử:** ngay cả khi không thay phần tử mảng, phương thức vẫn có thể sửa **đối tượng mà phần tử trỏ tới** nếu đối tượng đó có thể thay đổi.

```java
static void appendSuffix(StringBuilder... builders) {
    for (StringBuilder builder : builders) {
        builder.append("-done");
    }
}

StringBuilder task = new StringBuilder("task");
appendSuffix(task);
System.out.println(task); // task-done
```

Ở đây, dù `task` được đưa vào một mảng varargs tạm, chính **đối tượng `StringBuilder`** được dùng chung giữa caller và callee. Sao chép mảng chỉ sao chép **tham chiếu phần tử**, không tự sao chép sâu các đối tượng.

## 3. Làm lộ mảng tham số: aliasing và lỗi đóng gói

**Aliasing** xảy ra khi nhiều nơi giữ tham chiếu tới cùng một đối tượng có thể thay đổi. Với varargs, lỗi phổ biến là lưu trực tiếp mảng đầu vào vào trường của một đối tượng hoặc trả trực tiếp mảng nội bộ ra ngoài.

Xét một lớp cấu hình:

```java
final class UnsafeTagConfig {
    private final String[] tags;

    UnsafeTagConfig(String... tags) {
        this.tags = tags; // Giữ nguyên tham chiếu của bên gọi.
    }

    String[] tags() {
        return tags; // Làm lộ mảng nội bộ.
    }
}
```

Mã gọi có thể thay đổi cấu hình **sau khi đã tạo đối tượng**:

```java
String[] input = {"read", "export"};
UnsafeTagConfig config = new UnsafeTagConfig(input);

input[0] = "delete";
System.out.println(config.tags()[0]); // delete

config.tags()[1] = "admin";
System.out.println(input[1]);         // admin
```

Hai đường thay đổi đều tồn tại:

1. **Đầu vào:** constructor giữ tham chiếu `input`, nên caller sửa `input` sau đó sẽ đổi trạng thái bên trong `config`.
2. **Đầu ra:** getter trả chính `tags`, nên caller sửa kết quả getter sẽ đổi trạng thái `config`.

Đặc biệt, từ khóa `final` trên trường `tags` **chỉ ngăn gán lại tham chiếu trường**. Nó không ngăn bất kỳ ai sửa nội dung của mảng được tham chiếu.

Sơ đồ chia sẻ:

```text
Caller: input ---------+
                       |
UnsafeTagConfig.tags --+----> String[] { "read", "export" }
                                 ^           ^
                                 |           |
                     input[0] = ...    tags()[1] = ...
```

Lỗi này rất khó truy tìm nếu đối tượng cấu hình được xem là bất biến hoặc được chia sẻ giữa nhiều thành phần.

## 4. Phòng vệ bằng cách sao chép mảng hai chiều

Một lớp chỉ cần lưu tập các **chuỗi không thể thay đổi** (`String` là immutable) có thể bảo vệ trạng thái bằng cách **sao chép mảng lúc nhận và lúc trả**.

```java
import java.util.Objects;

public final class TagConfig {
    private final String[] tags;

    public TagConfig(String... tags) {
        Objects.requireNonNull(tags, "tags");
        this.tags = tags.clone(); // Sao chép mảng khi nhận.

        for (String tag : this.tags) {
            Objects.requireNonNull(tag, "tag");
        }
    }

    public String[] tags() {
        return tags.clone(); // Trả bản sao, không lộ mảng nội bộ.
    }

    public boolean hasTag(String tag) {
        Objects.requireNonNull(tag, "tag");
        for (String current : tags) {
            if (current.equals(tag)) {
                return true;
            }
        }
        return false;
    }
}
```

Sử dụng:

```java
String[] original = {"read", "export"};
TagConfig config = new TagConfig(original);

original[0] = "delete";
System.out.println(config.hasTag("read"));   // true
System.out.println(config.hasTag("delete")); // false

String[] returned = config.tags();
returned[1] = "admin";
System.out.println(config.hasTag("export")); // true
System.out.println(config.hasTag("admin"));  // false
```

Hai thao tác `clone()` tạo **hai mảng mới** tương ứng, nhưng không clone từng phần tử. Với `String`, điều này đủ cho ví dụ vì không thể thay đổi nội dung chuỗi sau khi tạo. Với kiểu phần tử có thể thay đổi như `StringBuilder` hoặc một POJO mutable, cần cân nhắc **sao chép phần tử**, dùng kiểu bất biến hoặc không cho phép caller sửa phần tử.

### Sao chép lúc nào?

| Ranh giới | Sao chép khi | Mục đích |
| --- | --- | --- |
| **Nhận vào** | Mảng được đưa vào constructor hoặc setter và sẽ được giữ lại | Ngăn caller sửa trạng thái nội bộ về sau |
| **Trả ra** | Getter hoặc API trả dữ liệu mảng nội bộ | Ngăn caller thay đổi trạng thái qua tham chiếu trả về |
| **Trước xử lý có sửa mảng** | Phương thức muốn sắp xếp, chuẩn hóa, ghi đè hoặc lọc phần tử | Tránh sửa dữ liệu caller sở hữu |
| **Dữ liệu phần tử mutable** | Khi còn chia sẻ các đối tượng có thể đổi trạng thái | Sao chép mảng là chưa đủ; cần xét sâu hơn |

Đối với phương thức xử lý dữ liệu thuần túy, chỉ cần tạo bản sao **trước thao tác làm thay đổi dữ liệu**, không nhất thiết sao chép mọi đầu vào nếu phương thức chỉ đọc và không giữ tham chiếu. Quy tắc chọn dựa trên **quyền sở hữu dữ liệu và hợp đồng API**.

## 5. Tránh sửa mảng đầu vào khi sắp xếp hoặc chuẩn hóa

Các thao tác như `Arrays.sort` hoặc gán `values[i]` làm thay đổi mảng được đưa vào. Nếu tham số là varargs, caller có thể không ngờ mảng sẵn có của họ bị thay đổi.

### Ví dụ có tác dụng phụ không mong muốn

```java
import java.util.Arrays;

static String joinSorted(String... words) {
    Arrays.sort(words);            // Sửa mảng nhận vào.
    return String.join(",", words);
}

String[] names = {"zeta", "alpha"};
String result = joinSorted(names);

System.out.println(result);              // alpha,zeta
System.out.println(Arrays.toString(names)); // [alpha, zeta]
```

`String.join` có từ Java 8; ý nghĩa thay đổi mảng đến từ `Arrays.sort` và cách truyền varargs, không phụ thuộc phiên bản của `String.join`.

### Phiên bản không sửa dữ liệu caller

```java
import java.util.Arrays;
import java.util.Objects;

static String joinSortedSafely(String... words) {
    Objects.requireNonNull(words, "words");

    String[] copy = words.clone();
    for (String word : copy) {
        Objects.requireNonNull(word, "word");
    }

    Arrays.sort(copy);
    return String.join(",", copy);
}

String[] names = {"zeta", "alpha"};
String result = joinSortedSafely(names);

System.out.println(result);             // alpha,zeta
System.out.println(Arrays.toString(names)); // [zeta, alpha]
```

Đây là ví dụ **defensive copy tại điểm sửa dữ liệu**. Nếu API chủ ý sắp xếp trực tiếp mảng của caller để tránh bộ nhớ bổ sung, hãy thể hiện hành vi đó trong tên/hợp đồng như `sortInPlace` hoặc nhận rõ một tham số `String[]`.

## 6. `null`: mảng null và một phần tử null là hai trường hợp khác nhau

Varargs không bảo đảm tham số mảng khác `null`:

```java
static void inspect(String... values) {
    if (values == null) {
        System.out.println("null array");
    } else {
        System.out.println("length=" + values.length);
    }
}

inspect();                    // length=0
inspect((String[]) null);     // null array
inspect((String) null);       // length=1
inspect(new String[] {null}); // length=1
```

`inspect(null)` không có ép kiểu thường được hiểu là **lời gọi dạng mảng** với tham số mảng bằng `null`; compiler có thể cảnh báo nên ép kiểu để làm rõ ý định.

Nếu phương thức gọi `values.clone()` hoặc `values.length` trên mảng null, nó ném `NullPointerException`. Thiết kế hợp đồng nên chọn nhất quán:

- **Cấm mảng null:** `Objects.requireNonNull(values, "values")` tại đầu phương thức.
- **Cho phép mảng rỗng:** `inspect()` hoặc truyền `new String[0]` là những lời gọi rõ ràng.
- **Cho phép phần tử null:** quyết định rõ cách xử lý từng phần tử. Có thể cho phép hoặc từ chối; đây là quy tắc độc lập với việc mảng có null hay không.

Ví dụ `TagConfig` ở phần 4 từ chối **cả mảng null lẫn phần tử null**. Chính sách này giúp tránh trạng thái khó diễn giải khi tập tag phải chứa chuỗi hợp lệ.

## 7. Trả về view chỉ đọc chưa chắc đã tạo một snapshot độc lập

Với các varargs kiểu tham chiếu, một phương thức có thể biến mảng thành danh sách bằng `Arrays.asList`:

```java
import java.util.Arrays;
import java.util.List;

static List<String> toListView(String... values) {
    return Arrays.asList(values);
}

String[] input = {"A", "B"};
List<String> view = toListView(input);

input[0] = "CHANGED";
System.out.println(view.get(0)); // CHANGED

view.set(1, "UPDATED");
System.out.println(input[1]);   // UPDATED
```

`Arrays.asList(values)` tạo danh sách có **kích thước cố định được hỗ trợ bởi mảng đầu vào**. Không thể `add` hoặc `remove` để thay kích thước, nhưng `set` vẫn thay phần tử mảng. Đây không phải một bản sao độc lập, cũng không phải một collection bất biến.

### Vì sao chỉ bọc unmodifiable view có thể chưa đủ?

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

static List<String> readOnlyView(String... values) {
    return Collections.unmodifiableList(Arrays.asList(values));
}

String[] input = {"A"};
List<String> view = readOnlyView(input);

// view.set(0, "X"); // UnsupportedOperationException.
input[0] = "Y";
System.out.println(view.get(0)); // Y
```

`Collections.unmodifiableList(...)` chặn thao tác sửa **thông qua view**, nhưng không tách nó khỏi mảng nguồn. Nếu caller vẫn giữ mảng đó, view vẫn phản ánh các thay đổi từ nguồn.

### Tạo danh sách độc lập

Một cách dùng được với API Java 5 là **sao chép qua `ArrayList`**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

static List<String> snapshot(String... values) {
    if (values == null) {
        throw new NullPointerException("values");
    }
    return Collections.unmodifiableList(
            new ArrayList<String>(Arrays.asList(values))
    );
}
```

Danh sách trả về độc lập với **mảng nguồn** ở mức phần tử tham chiếu, và caller không thể thêm, xóa hoặc thay phần tử của danh sách. Nó vẫn là **sao chép nông**: nếu phần tử là đối tượng mutable, nội dung đối tượng vẫn có thể thay đổi từ nơi khác.

Trên Java 10 trở lên, có thể viết gọn:

```java
import java.util.Arrays;
import java.util.List;

static List<String> immutableSnapshot(String... values) {
    return List.copyOf(Arrays.asList(values));
}
```

`List.copyOf` trả một danh sách không thể sửa, từ chối phần tử null và không giữ mảng của caller làm backing storage. Nó vẫn không sao chép sâu các đối tượng phần tử. Hãy chọn cách xử lý null theo hợp đồng thực tế; không thay thế view bằng snapshot mà bỏ qua các yêu cầu về null hoặc tính năng chỉnh sửa danh sách.

## 8. Varargs với mảng kiểu con: nguy cơ `ArrayStoreException`

Mảng tham chiếu Java có tính **covariant**: `String[]` là kiểu con của `Object[]`, dù mỗi phần tử thực tế chỉ có thể chứa `String`.

```java
static void overwrite(Object... values) {
    values[0] = Integer.valueOf(42);
}

String[] words = {"hello"};

// Có thể biên dịch, nhưng ném ArrayStoreException lúc chạy:
overwrite(words);
```

`overwrite(words)` truyền **chính `String[]`** vào tham số `Object[]` của phương thức (compiler có thể cảnh báo về lời gọi varargs). Ở runtime, `values` vẫn trỏ tới một mảng thực có kiểu `String[]`. JVM từ chối ghi `Integer` vào mảng này nên ném `ArrayStoreException`.

Kiểu tham số là `Object...` không có nghĩa callee được quyền thay mọi phần tử bằng bất cứ đối tượng nào khi caller có thể đưa vào một mảng kiểu con.

Nếu cần thay phần tử tùy ý, hãy làm việc trên một mảng `Object[]` độc lập có kiểu runtime phù hợp:

```java
static Object[] changedCopy(Object... values) {
    if (values == null) {
        throw new NullPointerException("values");
    }
    Object[] copy = new Object[values.length];
    System.arraycopy(values, 0, copy, 0, values.length);
    if (copy.length > 0) {
        copy[0] = Integer.valueOf(42);
    }
    return copy;
}
```

Ở ví dụ này, việc tạo `new Object[]` bảo đảm kiểu runtime của mảng kết quả là `Object[]`. Nếu chỉ gọi `values.clone()` khi `values` thực tế là `String[]`, mảng clone vẫn có kiểu runtime `String[]`; thay phần tử bằng `Integer` vẫn có thể ném `ArrayStoreException`.

## 9. Generic varargs, heap pollution và `@SafeVarargs`

Vấn đề trở nên nghiêm trọng hơn khi tham số varargs có kiểu generic, ví dụ `List<String>...`. Java không thể tạo mảng có kiểu phần tử reifiable là `List<String>` một cách đầy đủ do **type erasure**; trình biên dịch phải xử lý với thông tin kiểu bị xóa và cảnh báo về khả năng **heap pollution**.

**Heap pollution** xảy ra khi một biến có kiểu tham số hóa đang tham chiếu tới đối tượng không đúng với kiểu dữ liệu mà biến khai báo, thường do tương tác giữa generic, mảng hoặc thao tác raw/unchecked.

Ví dụ minh họa **không an toàn**:

```java
import java.util.Arrays;
import java.util.List;

static void unsafe(List<String>... groups) {
    Object[] array = groups;
    array[0] = Arrays.asList(Integer.valueOf(123));

    // Lúc đọc, trình biên dịch kỳ vọng String:
    String value = groups[0].get(0);
    System.out.println(value);
}

// unsafe(Arrays.asList("A"));
// Có thể ném ClassCastException khi đọc phần tử.
```

Vì mảng runtime chứa các `List`, phép gán một `List<Integer>` vào phần tử mảng có thể qua kiểm tra runtime của mảng. Tuy nhiên, lời gọi `groups[0].get(0)` về mặt kiểu tĩnh có kết quả `String`; việc lấy `Integer` gây lỗi `ClassCastException`.

### Làm lộ mảng generic làm mất kiểm soát

Ngay cả phương thức không tự ghi phần tử sai kiểu cũng có thể nguy hiểm nếu nó **trả mảng varargs ra ngoài**:

```java
import java.util.List;

static <T> T[] expose(T... values) {
    return values; // Làm lộ mảng tham số.
}

// Lời gọi với generic container có thể phải dựa vào array type bị xóa.
// Không nên dùng phương thức này để bảo đảm mảng trả về có kiểu
// runtime chính xác cho mọi T.
```

Caller hoặc mã khác có thể giữ và sửa cùng một mảng mà phương thức đang dùng hoặc lưu lại. Với generic varargs không reifiable, kiểu runtime của mảng còn có thể khác kỳ vọng do erasure. **Không được gắn `@SafeVarargs` chỉ để che cảnh báo khi phương thức đang làm lộ mảng có thể bị sửa ngoài kiểm soát.**

### Khi `@SafeVarargs` phù hợp

`@SafeVarargs` (Java 7) cho phép tác giả cam kết rằng phần thân phương thức dùng generic varargs một cách an toàn. Một ví dụ chỉ **đọc các danh sách đầu vào** và sao chép phần tử sang danh sách kết quả riêng:

```java
import java.util.ArrayList;
import java.util.List;

@SafeVarargs
static <T> List<T> merge(List<? extends T>... groups) {
    List<T> result = new ArrayList<T>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

Phương thức này không gán phần tử vào mảng `groups`, không ghi giá trị khác kiểu vào các danh sách và không làm lộ mảng `groups` cho caller. Nó tạo một danh sách mới chứa **tham chiếu tới các phần tử** của các danh sách nguồn. Nếu bản thân phần tử là mutable, `merge` không cam kết sao chép sâu phần tử.

**Không hiểu sai về annotation:** `@SafeVarargs` chỉ tác động tới một số cảnh báo của compiler; nó không thay đổi khả năng ghi mảng, không cưỡng chế type safety ở runtime và không tự động sao chép dữ liệu. Chỉ dùng sau khi tự xác nhận phần thân an toàn. Annotation này áp dụng được cho constructor và các phương thức `static`/`final` phù hợp; Java 9 bổ sung khả năng dùng cho phương thức instance `private`. Không dùng nó cho phương thức instance có thể bị override.

Khi không cần cú pháp varargs, nhận `List<T>` hoặc `Collection<T>` trực tiếp thường giúp API tránh được nhiều vấn đề mảng generic.

## 10. Có cần sao chép mọi lời gọi varargs không?

**Không.** Sao chép nhằm ngăn một tương tác dữ liệu không mong muốn, còn việc sao chép cũng cần cấp phát mảng và thao tác sao chép phần tử. Hãy phân biệt:

| Hành vi phương thức | Có cần phòng vệ không? | Hướng xử lý |
| --- | --- | --- |
| Chỉ đọc `int...` để tính tổng và trả một `long` | Thông thường không cần sao chép | Không sửa và không lưu tham chiếu mảng |
| Nhận mảng rồi sắp xếp trực tiếp theo hợp đồng | Chủ ý sửa đầu vào | Ghi rõ in-place behavior; phù hợp khi caller cho phép |
| Nhận mảng rồi chuẩn hóa nhưng hợp đồng không sửa đầu vào | Có | Clone/copy trước khi sửa |
| Constructor giữ mảng để sử dụng về sau | Thường có | Defensive copy khi nhận |
| Getter trả mảng nội bộ có thể sửa | Có | Trả bản sao hoặc giao diện dữ liệu phù hợp |
| Trả unmodifiable view dựa trên mảng caller còn giữ | Có nếu cần snapshot độc lập | Sao chép dữ liệu trước khi bọc |
| Generic varargs có ghi/thoát mảng | Nguy cơ type safety | Thiết kế lại API hoặc loại bỏ thao tác không an toàn |

### Vòng lặp chỉ đọc có thể dùng varargs đơn giản

```java
static long sum(int... values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}

int[] numbers = {2, 4, 6};
System.out.println(sum(numbers)); // 12
```

`sum` không sửa mảng và không giữ tham chiếu. Trong tình huống này, việc sao chép mảng chỉ để bảo vệ caller thường không đem lại lợi ích. Vẫn cần xử lý `null` nếu hợp đồng có thể nhận đầu vào đó.

### Thay đổi chữ ký `T[]` và `T...` ảnh hưởng API ra sao?

Vì `T...` được biểu diễn bằng `T[]` trong chữ ký ở JVM, không thể khai báo đồng thời `f(String[])` và `f(String...)` để tạo hai overload. Việc sửa khai báo `f(String[])` thành `f(String...)` vẫn dùng cùng dạng tham số ở mức bytecode, nhưng thay đổi những cú pháp nguồn caller có thể viết:

```java
// Khai báo dùng mảng:
static void sendArray(String[] items) { }

// Khai báo dùng varargs:
static void sendVarargs(String... items) { }

sendArray(new String[] {"A", "B"});
sendVarargs(new String[] {"A", "B"});
sendVarargs("A", "B"); // Chỉ cú pháp varargs cho phép cách gọi này.
```

Nếu thay varargs bằng tham số mảng thường, **các lời gọi nguồn đang trải nhiều đối số sẽ không còn biên dịch**; cần chuyển sang truyền mảng. Với các thư viện có overload khác cùng tên, việc thêm overload cũng có thể thay đổi kết quả phân giải lúc **biên dịch lại**. Kiểm tra tính tương thích API khi thay đổi hợp đồng, ngoài việc kiểm tra phương thức có sửa hoặc làm lộ mảng hay không.

## 11. Bài tập thực hành

### Bài 1 — Dự đoán tác dụng phụ

```java
static void change(String... values) {
    values[0] = "X";
}

String[] source = {"A", "B"};
change(source);
System.out.println(source[0]);

String first = "A";
change(first, "B");
System.out.println(first);
```

**Đáp án:** in `X` rồi `A`. Lời gọi với `source` chia sẻ cùng một mảng; lời gọi với hai đối số riêng dùng mảng varargs cho lần gọi và không gán lại biến `first`.

### Bài 2 — Tìm hai lỗi đóng gói

```java
final class Settings {
    private final String[] flags;

    Settings(String... flags) {
        this.flags = flags;
    }

    String[] flags() {
        return flags;
    }
}
```

**Yêu cầu:** xác định hai đường caller có thể thay đổi trạng thái; đề xuất cách sửa khi phần tử là `String`.

**Đáp án:** caller sửa mảng đã truyền vào constructor, hoặc sửa mảng trả về từ getter. Sửa bằng `flags.clone()` lúc nhận và `this.flags.clone()` lúc trả, kèm chính sách null rõ ràng.

### Bài 3 — Vì sao unmodifiable list không đủ?

```java
String[] items = {"one"};
List<String> view =
        Collections.unmodifiableList(Arrays.asList(items));

items[0] = "two";
System.out.println(view.get(0));
```

**Đáp án:** in `two`. Mặc dù caller không thể gọi `view.set(...)`, view vẫn dựa trên mảng `items`. Muốn snapshot độc lập ở mức tham chiếu phần tử, dùng `new ArrayList<>(Arrays.asList(items))` rồi bọc unmodifiable hoặc `List.copyOf(...)` trên JDK hiện đại khi dữ liệu không chứa null.

### Bài 4 — Tại sao có thể có `ArrayStoreException`?

```java
static void setFirst(Object... values) {
    values[0] = 10;
}

String[] names = {"A"};
// setFirst(names);
```

**Đáp án:** `names` là mảng `String[]` và được truyền trực tiếp qua tham số `Object[]`. Thao tác ghi một `Integer` vào mảng runtime `String[]` là bất hợp lệ. Cách giải quyết tùy hợp đồng: chỉ đọc, hoặc tạo mảng `Object[]` độc lập trước khi ghi.

### Bài 5 — Generic varargs

**Câu hỏi:** một phương thức `static <T> T[] expose(T... items)` trả trực tiếp `items` có nên được gắn `@SafeVarargs` để bỏ cảnh báo không? Khi nào nhận `List<T>` sẽ rõ ràng hơn?

**Gợi ý:** Không nên sử dụng `@SafeVarargs` làm công cụ che cảnh báo cho phương thức làm lộ mảng generic không an toàn. Khi dữ liệu vốn là một tập hợp hoặc cần lưu/trao đổi collection, dùng `List<T>` với hợp đồng sở hữu và tính thay đổi tường minh sẽ dễ kiểm soát hơn.

## Ghi nhớ

- `T...` là mảng `T[]`. Truyền **mảng có sẵn** cho varargs có thể làm caller và callee chia sẻ **cùng một mảng**; phương thức sửa phần tử có thể sửa dữ liệu caller.
- Gán lại **tham số** và sửa **phần tử mảng** là hai thao tác khác nhau. Sao chép mảng là **sao chép nông**, không tự sao chép các đối tượng phần tử mutable.
- Không lưu trực tiếp mảng có thể bị sửa từ ngoài hoặc trả trực tiếp mảng nội bộ nếu muốn bảo toàn trạng thái. Dùng defensive copy tại ranh giới cần thiết.
- `Arrays.asList` là view được hỗ trợ bởi mảng, và unmodifiable wrapper không tự tạo snapshot. Chọn copy hoặc collection bất biến phù hợp với chính sách null và quyền sở hữu.
- Với `Object...` hoặc generic varargs, chú ý `ArrayStoreException`, heap pollution và nguy cơ làm lộ mảng; `@SafeVarargs` là cam kết của tác giả, không phải cơ chế bảo vệ runtime.
- Thiết kế API dựa trên hợp đồng rõ ràng: **có sửa đầu vào không, có giữ tham chiếu không, có trả bản sao không**. Đo chi phí nếu cần tối ưu đường xử lý nóng, nhưng luôn ưu tiên tính đúng đắn ở ranh giới dữ liệu.
