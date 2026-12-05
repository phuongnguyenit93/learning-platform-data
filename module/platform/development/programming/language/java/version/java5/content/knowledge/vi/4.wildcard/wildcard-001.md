# Wildcard không giới hạn với dấu `?`

> **Chương:** Wildcard  
> **Phạm vi:** Dấu `?` không giới hạn (*unbounded wildcard*) trong Java Generics, được giới thiệu từ Java 5 và vẫn là thành phần thiết yếu của Java hiện đại.

## 1. Vấn đề cần giải quyết

Giả sử ứng dụng có các danh sách:

```java
List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();
```

Ta muốn viết một phương thức có thể in các phần tử của **bất kỳ danh sách nào**, không phụ thuộc kiểu phần tử. Có thể thử:

```java
static void printAll(List<Object> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Tuy `String` và `Integer` đều là kiểu con của `Object`, các lời gọi sau **không biên dịch**:

```java
printAll(names);   // Lỗi: List<String> không phải List<Object>
printAll(scores);  // Lỗi: List<Integer> không phải List<Object>
```

Lý do: **generic type của Java bất biến** (*invariant*). `List<String>` không phải kiểu con của `List<Object>`. Nếu được phép coi `List<String>` như `List<Object>`, một phương thức có thể thêm `Integer` vào danh sách vốn phải chứa `String`, phá vỡ an toàn kiểu.

Trong trường hợp phương thức chỉ quan sát các phần tử như những `Object`, ta không cần biết kiểu phần tử chính xác. Cách diễn đạt phù hợp là:

```java
static void printAll(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Bây giờ cả `printAll(names)` và `printAll(scores)` đều hợp lệ. Đó là mục đích chính của **wildcard không giới hạn `?`**.

## 2. `?` có nghĩa gì?

Trong biểu thức kiểu `List<?>`, dấu `?` có nghĩa:

> Đây là một `List` có **một kiểu phần tử nào đó**, nhưng mã đang sử dụng tham chiếu này **không biết chính xác kiểu ấy**.

Ví dụ:

```java
List<String> words = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

List<?> first = words;
List<?> second = numbers;
```

Cả hai phép gán hợp lệ. Tuy nhiên:

- `first` vẫn trỏ tới **chính đối tượng** danh sách `words`; phép gán không chuyển từng phần tử thành `Object` và không tạo danh sách mới.
- Trình biên dịch biết `first` là danh sách của *một kiểu chưa xác định*. Nó không được giả định rằng kiểu đó là `String` chỉ vì ta đang đọc qua tham chiếu `List<?>`.
- Có thể lấy một phần tử từ `List<?>` và lưu dưới dạng `Object` vì mọi kiểu đối tượng hợp lệ làm đối số generic đều kế thừa `Object`.
- Không thể tự do thêm một giá trị có kiểu `Object` hoặc `String` vào `List<?>` vì kiểu phần tử thật có thể khác.

Sơ đồ trực quan:

```text
List<String>  ─┐
List<Integer> ─┼──>  tham chiếu List<?>  ──> đọc phần tử dưới dạng Object
List<User>    ─┘                              không biết kiểu để thêm phần tử

List<String>  -X->  List<Object>       (không có quan hệ kế thừa như vậy)
```

**Unbounded** nghĩa là ta không tự khai báo giới hạn `extends` hay `super` cho wildcard. Kiểu chưa biết có giới hạn trên ngầm định là `Object`. Đây là một *đối số kiểu* (`type argument`) trong những kiểu tham số hóa như `List<?>`, **không phải** tên một kiểu độc lập để khai báo biến theo cú pháp `? item`.

Dấu `?` có thể xuất hiện ở nhiều vị trí:

| Kiểu | Cách hiểu | Tình huống thường gặp |
|---|---|---|
| `List<?>` | Danh sách có kiểu phần tử chưa biết | Đọc, đếm hoặc hiển thị danh sách bất kỳ |
| `Collection<?>` | Tập hợp có kiểu phần tử chưa biết | Duyệt, kiểm tra rỗng, tính kích thước |
| `Set<?>` | Tập hợp không trùng lặp có kiểu phần tử chưa biết | Tra cứu thành viên, duyệt |
| `Map<?, ?>` | Cả kiểu khóa và kiểu giá trị đều chưa biết | In thông tin ánh xạ hoặc thống kê |
| `Class<?>` | Đối tượng `Class` biểu diễn một kiểu chưa biết trước | Đọc tên kiểu, kiểm tra thông tin lớp |

Ví dụ với `Map<?, ?>`:

```java
static void showMap(Map<?, ?> map) {
    for (Map.Entry<?, ?> entry : map.entrySet()) {
        Object key = entry.getKey();
        Object value = entry.getValue();
        System.out.println(key + " = " + value);
    }
}
```

Ta có thể đọc khóa và giá trị như `Object`, nhưng không được suy ra rằng mọi ánh xạ nhận tham số này đều có khóa `String` hay giá trị `Integer`.

## 3. Điều gì đọc được và điều gì ghi được qua `List<?>`?

### Đọc phần tử an toàn

```java
static void inspect(List<?> items) {
    int size = items.size();
    boolean empty = items.isEmpty();

    for (Object item : items) {
        System.out.println(item);
    }

    if (!empty) {
        Object first = items.get(0);
        System.out.println("first = " + first);
    }

    System.out.println("size = " + size);
}
```

`get(0)` trả về một giá trị có kiểu chưa biết, nhưng vẫn gán được vào `Object`. Muốn gọi phương thức dành riêng cho `String`, phải có cơ sở kiểm tra hoặc truyền loại danh sách với kiểu đủ cụ thể; không thể mặc định mọi phần tử là `String`.

### Không thêm phần tử tùy ý

```java
static void tryAdd(List<?> items) {
    // items.add("Java");            // Không biên dịch
    // items.add(Integer.valueOf(3)); // Không biên dịch
    // items.add(new Object());       // Không biên dịch
}
```

Tại sao? Giả sử người gọi truyền `List<Integer>` thì việc thêm `"Java"` sẽ sai. Trình biên dịch không biết đối số kiểu thật nên từ chối các giá trị không đảm bảo phù hợp.

**Ngoại lệ về mặt kiểu:** `items.add(null)` là lời gọi *hợp lệ ở thời điểm biên dịch*, vì `null` tương thích với mọi kiểu tham chiếu. Dù vậy, không nên xem đây là cách thêm dữ liệu thông thường: một triển khai danh sách có thể không cho phép thêm phần tử, không cho phép `null` hoặc có quy tắc riêng; lời gọi có thể ném ngoại lệ khi chạy.

### `List<?>` không đồng nghĩa danh sách bất biến

Mặc dù không thể thêm giá trị khác `null` bằng `add`, tham chiếu `List<?>` vẫn có thể dùng các thao tác **không cần biết kiểu phần tử**:

```java
List<String> text = new ArrayList<String>();
text.add("A");
text.add("B");

List<?> unknown = text;

System.out.println(unknown.get(0)); // A
System.out.println(unknown.size()); // 2

unknown.remove("A");  // Hợp lệ với ArrayList mutable
unknown.clear();      // Hợp lệ với ArrayList mutable

System.out.println(text.isEmpty()); // true
```

Cả `text` lẫn `unknown` tham chiếu cùng đối tượng. Việc xóa dữ liệu qua `unknown` làm thay đổi danh sách gốc. Phương thức như `remove(Object)`, `remove(int)` hoặc `clear()` có thể hoạt động nếu triển khai hỗ trợ sửa đổi.

Vì vậy:

- **Giới hạn ghi do generics:** trình biên dịch ngăn thêm giá trị khác `null` khi không biết kiểu phần tử.
- **Khả năng sửa đổi của đối tượng:** phụ thuộc triển khai danh sách và API được gọi. `ArrayList` sửa đổi được, còn một danh sách không cho phép sửa đổi có thể ném `UnsupportedOperationException`.
- **Bất biến về giao diện:** `List<?>` không phải một kiểu `List` bất biến. Nếu cần ngăn thay đổi dữ liệu, hãy dùng API tạo danh sách không cho phép sửa đổi và thiết kế quyền truy cập phù hợp.

Có thể viết `unknown.set(0, null)` nếu danh sách cho phép thay thế phần tử, nhưng thường đây không phải thao tác mang ý nghĩa nghiệp vụ tốt. Việc thử `unknown.set(0, unknown.get(0))` cũng có thể gặp lỗi biên dịch do **wildcard capture**; xem mục 6.

## 4. Phân biệt `List<?>`, `List<Object>` và raw `List`

Ba cách viết có ý nghĩa rất khác nhau:

| Kiểu khai báo | Nhận `List<String>`? | Có thể đọc phần tử thành `Object`? | Có thể thêm `"abc"`? | Mức an toàn |
|---|---:|---:|---:|---|
| `List<?>` | Có | Có | Không | An toàn kiểu, nhưng không biết kiểu phần tử |
| `List<Object>` | Không | Có | Có (khi danh sách cho phép thêm) | An toàn kiểu, phần tử khai báo là `Object` |
| `List` (raw type) | Có thể gán với cảnh báo/kiểm tra hạn chế | Có | Có thể gọi nhưng thường phát sinh cảnh báo unchecked | Dễ bỏ qua kiểm tra kiểu |

So sánh:

```java
List<String> strings = new ArrayList<String>();
strings.add("hello");

List<?> any = strings;       // Hợp lệ

List<Object> objects = new ArrayList<Object>();
objects.add("hello");        // Hợp lệ: String là Object
objects.add(Integer.valueOf(10));

// List<Object> wrong = strings;   // Không biên dịch
// any.add("world");               // Không biên dịch
```

Tham chiếu `List<?>` là lựa chọn thông dụng khi **không quan tâm đến kiểu phần tử nhưng vẫn muốn giữ kiểm tra kiểu**. Raw type `List` là cú pháp tương thích với mã cũ, làm mất nhiều kiểm tra kiểu của generics; không nên dùng để “sửa nhanh” lỗi `List<String>` không tương thích `List<Object>`.

Một chi tiết cần nhớ: `List<Object>` vẫn hữu ích khi **chính danh sách được thiết kế để chứa nhiều loại đối tượng**. Chỉ dùng `List<?>` khi kiểu phần tử được phép chưa biết ở phía mã sử dụng.

## 5. Ví dụ Java hoàn chỉnh

Tạo tệp `UnboundedWildcardDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class UnboundedWildcardDemo {

    // Chỉ đọc phần tử nên không cần biết kiểu T.
    private static void printAll(List<?> items) {
        for (Object item : items) {
            System.out.println(item);
        }
    }

    private static int countNonNull(List<?> items) {
        int count = 0;
        for (Object item : items) {
            if (item != null) {
                count++;
            }
        }
        return count;
    }

    private static void printMap(Map<?, ?> map) {
        for (Map.Entry<?, ?> entry : map.entrySet()) {
            System.out.println(entry.getKey() + " -> " + entry.getValue());
        }
    }

    // Phương thức public dùng wildcard khi không cần biết kiểu phần tử.
    private static void swapFirstTwo(List<?> items) {
        if (items.size() < 2) {
            return;
        }
        swapCaptured(items);
    }

    // Helper generic giúp giữ cùng một kiểu phần tử trong hai lần set().
    private static <T> void swapCaptured(List<T> items) {
        T first = items.get(0);
        items.set(0, items.get(1));
        items.set(1, first);
    }

    public static void main(String[] args) {
        List<String> words =
                new ArrayList<String>(Arrays.asList("Java", "Generics"));
        List<Integer> ids =
                new ArrayList<Integer>(Arrays.asList(10, 20));

        printAll(words);
        printAll(ids);

        System.out.println("non-null = " + countNonNull(words));

        List<?> unknown = words;
        System.out.println("first = " + unknown.get(0));

        swapFirstTwo(unknown);
        System.out.println("after swap = " + words);

        Map<String, Integer> stock = new LinkedHashMap<String, Integer>();
        stock.put("pen", 3);
        stock.put("notebook", 5);
        printMap(stock);
    }
}
```

Kết quả:

```text
Java
Generics
10
20
non-null = 2
first = Java
after swap = [Generics, Java]
pen -> 3
notebook -> 5
```

Ý nghĩa của ví dụ:

1. `printAll(List<?>)` nhận cả `List<String>` và `List<Integer>`. Khi duyệt, mỗi phần tử chỉ cần được xem là `Object`.
2. `countNonNull(List<?>)` không cần biết kiểu phần tử để đếm; phần tử có thể là bất kỳ kiểu tham chiếu nào.
3. `Map<?, ?>` giúp in khóa/giá trị của một ánh xạ có kiểu tổng quát bất kỳ.
4. `swapFirstTwo(List<?>)` gọi một helper `<T>` để hoán đổi hai phần tử có **cùng kiểu chưa biết** mà không phải ép kiểu nguy hiểm. Đây là ví dụ hữu ích về *wildcard capture*.
5. `words` thay đổi sau lời gọi `swapFirstTwo(unknown)`, cho thấy wildcard **không tự làm dữ liệu trở thành bất biến**.

Mã mẫu dùng `ArrayList` nên hỗ trợ `set`; với danh sách không hỗ trợ thay thế phần tử, helper có thể ném `UnsupportedOperationException`. Trên Java hiện đại có thể dùng cú pháp khởi tạo ngắn hơn, nhưng nguyên tắc generic từ Java 5 vẫn giữ nguyên.

## 6. Wildcard capture: tại sao đôi khi cần helper `<T>`?

Khi trình biên dịch gặp `List<?>`, nó thường mô hình hóa kiểu phần tử chưa biết bằng một kiểu nội bộ tạm thời, hay thấy trong lỗi là `CAP#1` (*capture of ?*).

Hãy xem đoạn mã:

```java
static void replaceWithItself(List<?> items) {
    // items.set(0, items.get(0)); // Không biên dịch
}
```

Người đọc có thể nghĩ: “Lấy phần tử từ chính danh sách rồi đặt lại thì có gì sai?” Vấn đề là trình biên dịch không thể tùy tiện kết luận hai biểu thức sử dụng wildcard sẽ khớp với **cùng một kiểu có thể ghi** tại lời gọi `set`.

Cách thường dùng là đưa wildcard vào một phương thức generic:

```java
static void replaceWithItself(List<?> items) {
    if (!items.isEmpty()) {
        replaceCaptured(items);
    }
}

private static <T> void replaceCaptured(List<T> items) {
    T value = items.get(0);
    items.set(0, value);
}
```

Phương thức `replaceCaptured` khai báo một tham số kiểu `T`. Khi gọi nó với `List<?>`, trình biên dịch thực hiện **capture conversion**: kiểu chưa biết được gán một tên tạm thời để `get` và `set` cùng làm việc với `T` đó.

Đây không phải cách “phá rào” an toàn kiểu: helper **không tự tạo phần tử sai kiểu**; nó chỉ dùng lại phần tử đã lấy từ chính danh sách. Phương thức generic với `<T>` khác wildcard `?` ở chỗ `T` là một tên kiểu có thể được dùng để nối kết các vị trí trong cùng khai báo.

**Khi nào cần capture helper?** Khi cần thao tác giữa những giá trị phải có *cùng kiểu phần tử chưa biết*, ví dụ đổi chỗ, sắp xếp lại hoặc xử lý phần tử bên trong một danh sách. Nếu chỉ duyệt, đếm, in hoặc kiểm tra rỗng thì thường không cần.

## 7. Chọn wildcard `?` hay tham số kiểu `<T>` cho API?

`?` diễn đạt “chỉ cần nhận một kiểu generic bất kỳ”. `<T>` diễn đạt “tôi cần gọi tên kiểu đó để kết nối nhiều vị trí”.

Ví dụ chỉ đọc:

```java
static void show(Collection<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Ở đây khai báo `<T> void show(Collection<T> values)` cũng có thể biên dịch, nhưng tham số kiểu `T` xuất hiện chỉ một lần và không mang thêm quan hệ hữu ích. `Collection<?>` ngắn hơn, thể hiện đúng ý định là không quan tâm đến kiểu phần tử.

Ngược lại, phương thức sau cần kiểu `T` để biểu diễn quan hệ giữa đầu vào và kết quả:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

List<String> names = Arrays.asList("An", "Bình");
String name = first(names);      // Trả về String
Integer number = first(Arrays.asList(10, 20)); // Trả về Integer
```

Nếu viết `static Object first(List<?> values)`, phương thức vẫn đọc được phần tử nhưng phía gọi sẽ mất thông tin kết quả cụ thể là `String` hay `Integer`.

| Mục tiêu của API | Lựa chọn thường phù hợp |
|---|---|
| Chỉ duyệt, in, đếm hoặc kiểm tra một collection bất kỳ | `Collection<?>` |
| Nhận một danh sách bất kỳ để xem metadata | `List<?>` |
| Giữ kiểu phần tử từ tham số đến kiểu trả về | `<T> T first(List<T>)` |
| Kết nối kiểu giữa nhiều tham số | Tham số kiểu có tên `<T>` phù hợp |
| Cần thêm phần tử có kiểu xác định | Kiểu cụ thể hoặc wildcard có giới hạn phù hợp, không dùng `List<?>` để thêm tùy ý |
| Trả về danh sách mà phía gọi phải biết kiểu phần tử | Thường dùng `List<Domain>` hoặc `List<T>` thay vì `List<?>` |

**Lưu ý thiết kế:** Mặc dù việc trả về `List<?>` hợp lệ, nó làm bên gọi chỉ đọc được phần tử như `Object`. Hãy dùng nó khi việc che giấu kiểu phần tử là chủ ý thiết kế; nếu kiểu phần tử là một phần quan trọng của hợp đồng API, nên khai báo cụ thể.

## 8. Wildcard không giới hạn và các biến thể có giới hạn

Dấu `?` có thể xuất hiện với ràng buộc, nhưng ba dạng có mục đích khác nhau:

| Dạng | Ý nghĩa | Ví dụ cần giải quyết |
|---|---|---|
| `List<?>` | Danh sách chứa phần tử thuộc một kiểu **chưa biết** | In mọi phần tử, chỉ cần `Object` |
| `List<? extends Number>` | Danh sách có kiểu phần tử nào đó là kiểu con của `Number` | Đọc phần tử dưới dạng `Number` để cộng, tính trung bình |
| `List<? super Integer>` | Danh sách có kiểu phần tử là `Integer` hoặc một kiểu cha của nó | Ghi giá trị `Integer` vào nơi chấp nhận chúng |

Nếu cần lấy giá trị số để tính toán, `List<?>` không đủ để gọi `doubleValue()` vì đối tượng đọc được chỉ bảo đảm là `Object`:

```java
static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

Đây là lúc ràng buộc `extends Number` mang ý nghĩa nghiệp vụ rõ ràng. Ngược lại, nếu phương thức chỉ đếm số phần tử và không cần biết chúng có phải số hay không, `List<?>` đơn giản hơn.

Không nên dùng `?` thay thế mọi kiểu có tên. Hãy chọn giới hạn khi mã thực sự cần khả năng đọc/ghi phù hợp với giới hạn đó.

## 9. `?` tồn tại ở compile time, không tạo kiểu runtime riêng

Generics trong Java dùng **type erasure**. Wildcard giúp trình biên dịch kiểm tra phép gán và thao tác; nó không tạo một lớp `List<?>` riêng khi JVM chạy.

```java
List<String> words = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(words.getClass() == numbers.getClass()); // true
```

Hai đối tượng trên cùng là `ArrayList` ở runtime. Tương tự, đối tượng tham chiếu bởi `List<?>` vẫn giữ kiểu runtime của đối tượng thực mà nó trỏ đến.

Trong phép kiểm tra kiểu, `List<?>` có thể dùng với `instanceof` vì nó là một dạng kiểu tham số hóa mà mọi đối số kiểu đều là wildcard không giới hạn (*reifiable* theo quy tắc ngôn ngữ):

```java
Object candidate = new ArrayList<String>();

if (candidate instanceof List<?>) {
    List<?> values = (List<?>) candidate;
    System.out.println("Kích thước: " + values.size());
}
```

Tuy nhiên, kiểm tra này **chỉ xác nhận đối tượng là một `List`**, không chứng minh kiểu phần tử là `String`. Vì vậy:

```java
// if (candidate instanceof List<String>) { } // Không hợp lệ
```

Reflection có thể đọc **thông tin generic trên một số khai báo** (trường, phương thức) nếu metadata có sẵn, nhưng không thể từ một đối tượng danh sách bất kỳ suy ra đầy đủ rằng nó chứa `String` chỉ nhờ `getClass()`.

## 10. Những lỗi thường gặp

### Lỗi A — Đồng nhất `List<?>` với `List<Object>`

```java
static void acceptAny(List<?> values) { }

List<String> names = Arrays.asList("Lan", "Minh");
acceptAny(names); // Hợp lệ

// List<Object> wrong = names; // Sai: generics invariant
```

**Cách sửa:** Khi không cần kiểu phần tử, dùng `List<?>`; khi cần thật sự lưu `Object` vào danh sách do mình sở hữu, dùng `List<Object>`.

### Lỗi B — Cho rằng wildcard cho phép thêm đối tượng bất kỳ

```java
List<?> unknown = new ArrayList<String>();
// unknown.add("A"); // Sai ở compile time
```

**Cách sửa:** Nếu nghiệp vụ cần thêm `String`, giữ tham chiếu có kiểu `List<String>`. Wildcard không giới hạn được dùng khi mã **không biết** kiểu phần tử để ghi.

### Lỗi C — Viết `new ArrayList<?>()`

```java
// List<?> invalid = new ArrayList<?>(); // Sai: không thể dùng wildcard làm đối số khi khởi tạo kiểu

List<?> ok = new ArrayList<String>();
```

**Cách sửa:** Chỉ định một đối số kiểu thực khi tạo đối tượng, hoặc dùng toán tử kim cương `<>` khi đã có ngữ cảnh suy luận kiểu (có từ Java 7). Ví dụ `List<?> ok = new ArrayList<String>()` luôn rõ ràng với phạm vi kiến thức Java 5.

### Lỗi D — Xem `List<?>` là cơ chế chống thay đổi dữ liệu

```java
List<String> source = new ArrayList<String>();
source.add("A");
List<?> view = source;

view.clear();          // Hợp lệ và làm source rỗng
```

**Cách sửa:** Hợp đồng “không được sửa đổi” phải do thiết kế API hoặc danh sách không cho phép sửa đổi đảm bảo, không dựa vào wildcard.

### Lỗi E — Dùng raw type để tránh lỗi generic

```java
// List raw = new ArrayList<String>(); // Raw type làm mất kiểm tra kiểu hữu ích
List<?> safe = new ArrayList<String>();
```

**Cách sửa:** Ưu tiên wildcard và phương thức generic được khai báo đúng. Raw type có thể đưa lỗi sai kiểu từ biên dịch sang lúc chạy.

### Lỗi F — Ép kiểu không có kiểm tra

```java
static void unsafe(List<?> values) {
    // List<String> text = (List<String>) values; // Ép kiểu unchecked, không chứng minh phần tử là String
}
```

**Cách sửa:** Nếu cần `String`, yêu cầu `List<String>` trong tham số ngay từ đầu hoặc kiểm tra/chuyển đổi từng phần tử với hợp đồng rõ ràng. Không dựa vào ép kiểu generic unchecked để “khôi phục” thông tin bị che giấu.

## 11. Bài tập thực hành

**Bài 1 — Duyệt danh sách bất kỳ.** Viết `static int countNulls(Collection<?> values)` để đếm số phần tử `null`. Gọi với một `List<String>` và một `List<Integer>` có chứa `null`. Không dùng raw type và không ép kiểu.

**Bài 2 — Tìm điểm sai.** Xác định dòng nào không biên dịch và giải thích:

```java
List<String> strings = new ArrayList<String>();
List<?> any = strings;
Object a = any.get(0);
any.add(null);
any.add("hi");
any.clear();
```

Đừng nhầm “biên dịch được” với “chạy chắc chắn thành công” trong mọi loại danh sách.

**Bài 3 — Wildcard capture.** Viết `static void repeatFirst(List<?> values)` có nhiệm vụ chép phần tử đầu vào vị trí thứ hai của **cùng danh sách**, khi danh sách có ít nhất hai phần tử. Dùng helper generic `<T>` và kiểm tra bằng `ArrayList<String>`.

**Bài 4 — Thiết kế API.** Với hai phương thức dự định dưới đây, hãy chọn `?` hoặc `<T>`:

1. Nhận một `Collection` bất kỳ và trả về số lượng phần tử khác `null`.
2. Nhận một `List` bất kỳ và trả về phần tử cuối cùng sao cho người gọi vẫn nhận đúng kiểu `String`, `Integer`... tương ứng.

### Đáp án tham khảo

Bài 1:

```java
static int countNulls(Collection<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value == null) {
            count++;
        }
    }
    return count;
}
```

Bài 2: `any.add("hi")` **không biên dịch** vì không thể thêm `String` vào danh sách có kiểu phần tử chưa biết. `get` và `clear` hợp lệ về kiểu; `add(null)` cũng biên dịch, nhưng khả năng thêm thực tế phụ thuộc triển khai danh sách.

Bài 3:

```java
static void repeatFirst(List<?> values) {
    if (values.size() >= 2) {
        repeatFirstCaptured(values);
    }
}

private static <T> void repeatFirstCaptured(List<T> values) {
    T first = values.get(0);
    values.set(1, first);
}
```

Bài 4: Trường hợp 1 dùng `Collection<?>` vì không cần biết kiểu phần tử; trường hợp 2 dùng `<T> T last(List<T> values)` để giữ quan hệ giữa kiểu phần tử đầu vào và kiểu kết quả.

## 12. Ghi nhớ để áp dụng

- `List<?>` nói rằng danh sách có kiểu phần tử **nào đó**, nhưng mã hiện tại không biết kiểu ấy. Nó nhận được `List<String>`, `List<Integer>` và nhiều danh sách tham số hóa khác.
- Đọc phần tử thành `Object` được; thêm giá trị cụ thể như `String` hoặc `Integer` qua tham chiếu `List<?>` bị chặn bởi compiler. `null` là ngoại lệ về kiểu, nhưng không có nghĩa thao tác luôn thành công khi chạy.
- Wildcard không giới hạn **không tạo bản sao, không chuyển kiểu phần tử và không làm danh sách bất biến**. Những thao tác không phụ thuộc kiểu phần tử vẫn có thể sửa đối tượng nếu nó cho phép.
- Dùng `<?>` khi phương thức không cần biết kiểu phần tử; dùng `<T>` khi cần **liên kết** kiểu đầu vào, đầu ra hoặc nhiều tham số.
- Khi cần di chuyển phần tử trong một `List<?>` mà compiler không chấp nhận phép ghi, dùng một **helper generic** để capture kiểu chưa biết thay vì ép kiểu unchecked.
- Các quy tắc này có nguồn gốc từ Java 5 và vẫn đúng với generics trên các bản Java hiện đại.

### Tài liệu tham khảo

- [Java Language Specification — Type Arguments and Wildcards (4.5.1)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1).
- [Java Language Specification — Capture Conversion (5.1.10)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10).
- [Java API — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html), [`Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html) và [`Map<K, V>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html).
