# Phân biệt `List<?>` và `List<Object>`

`List<?>` và `List<Object>` trông giống nhau vì khi đọc phần tử, cả hai đều có thể cho kết quả dưới kiểu `Object`. Tuy nhiên, chúng biểu diễn **hai hợp đồng kiểu khác nhau**:

- `List<?>` là danh sách có **kiểu phần tử chưa biết**. Danh sách thực tế có thể là `List<String>`, `List<Integer>`, `List<Object>` hoặc kiểu tham chiếu khác. Dấu `?` được gọi là *unbounded wildcard* (wildcard không giới hạn tường minh).
- `List<Object>` là danh sách có **kiểu phần tử được khai báo cụ thể là `Object`**. Người sử dụng biến kiểu này có thể thêm những giá trị tham chiếu thuộc nhiều lớp khác nhau, nếu danh sách cho phép thay đổi.

Sự khác biệt này xuất phát từ *generics* của Java 5 và vẫn quan trọng trong mọi phiên bản Java hiện đại. Hiểu đúng giúp thiết kế phương thức tái sử dụng được cho nhiều danh sách mà vẫn giữ an toàn kiểu khi biên dịch.

## 1. Nhắc lại: `List<T>` không tự động biến thành `List<Object>`

Trong Java, `String` kế thừa `Object`:

```java
String name = "Java";
Object value = name; // Hợp lệ: String là một Object
```

Nhưng **`List<String>` không phải kiểu con của `List<Object>`**, dù `String` là kiểu con của `Object`. Các kiểu generic như `List<T>` mặc định có tính **bất biến** (*invariance*) theo tham số kiểu:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");

// Không biên dịch:
// List<Object> objects = names;

// Hợp lệ:
List<?> unknownElements = names;
```

Vì sao phép gán `List<Object> objects = names` phải bị cấm? Nếu được phép, chúng ta có thể thêm `Integer` qua biến `objects`, trong khi danh sách gốc yêu cầu mọi phần tử là `String`:

```java
// Giả sử phép gán trên được cho phép (thực tế Java từ chối):
// List<Object> objects = names;
// objects.add(Integer.valueOf(42));
// String first = names.get(1); // Vi phạm hợp đồng List<String>
```

`List<?>` giải quyết nhu cầu **nhận danh sách với mọi kiểu phần tử** mà không cho phép thêm tùy tiện một giá trị sai kiểu vào danh sách đó.

## 2. `List<?>`: danh sách có kiểu phần tử chưa được xác định

Với `List<?>`, trình biên dịch biết mỗi phần tử thuộc một kiểu tham chiếu nào đó, nhưng **không biết chính xác kiểu ấy là gì** tại nơi sử dụng biến. Vì thế, ta có thể gán nhiều loại danh sách cho cùng một biến:

```java
import java.util.ArrayList;
import java.util.List;

List<String> strings = new ArrayList<String>();
List<Integer> integers = new ArrayList<Integer>();
List<Object> objects = new ArrayList<Object>();

List<?> items;
items = strings;  // Hợp lệ
items = integers; // Hợp lệ
items = objects;  // Hợp lệ
```

### 2.1. Đọc phần tử qua `List<?>`

Ta có thể gọi `get`, duyệt vòng lặp và xử lý phần tử ở mức `Object`:

```java
import java.util.List;

public static void printValues(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Đây là phương thức hữu ích khi việc xử lý không phụ thuộc vào kiểu phần tử cụ thể. Cùng phương thức có thể nhận `List<String>`, `List<Integer>` hoặc `List<Object>`.

```java
import java.util.Arrays;

printValues(Arrays.asList("Java", "Generics"));
printValues(Arrays.asList(10, 20, 30));
```

Kiểu tĩnh của `values.get(0)` là `Object`. Không thể tự suy ra đó là `String` chỉ vì ở một lời gọi cụ thể ta đã truyền `List<String>`:

```java
public static void inspect(List<?> values) {
    Object first = values.get(0); // Hợp lệ nếu danh sách không rỗng

    // Không biên dịch:
    // String text = values.get(0);
}
```

Lưu ý `get(0)` sẽ ném `IndexOutOfBoundsException` khi danh sách rỗng. Wildcard kiểm soát quan hệ kiểu, không bảo đảm danh sách có phần tử.

### 2.2. Vì sao không thể thêm một phần tử bất kỳ?

Xem đoạn mã sau:

```java
public static void tryAdding(List<?> values) {
    // Không biên dịch:
    // values.add("Java");
    // values.add(Integer.valueOf(10));
    // values.add(new Object());
}
```

Nếu danh sách đang trỏ tới `List<Integer>`, việc thêm `"Java"` sẽ phá vỡ hợp đồng kiểu của danh sách. Nếu danh sách đang trỏ tới `List<String>`, việc thêm `Integer` hoặc `Object` cũng sai. Do trình biên dịch không biết kiểu phần tử thực tế, nó không cho thêm một đối tượng tham chiếu bất kỳ.

**Ngoại lệ về mặt kiểu:** lời gọi `values.add(null)` được phép biên dịch vì `null` có thể gán cho mọi kiểu tham chiếu. Điều này **không bảo đảm thao tác sẽ thành công khi chạy**: danh sách không thể thay đổi có thể ném `UnsupportedOperationException`, và một số cách triển khai có thể từ chối `null`.

### 2.3. `List<?>` không đồng nghĩa danh sách bất biến

Wildcard giới hạn các phép **ghi giá trị có kiểu cụ thể**, chứ không biến một danh sách có thể thay đổi thành danh sách chỉ đọc. Những thao tác dưới đây vẫn hợp lệ về mặt kiểu:

```java
import java.util.List;

public static void removeFirstIfPresent(List<?> values) {
    if (!values.isEmpty()) {
        values.remove(0); // Có thể xóa phần tử
    }
}

public static void clearIfSupported(List<?> values) {
    values.clear(); // Có thể xóa tất cả phần tử
}
```

`remove(Object)`, `remove(int)`, `clear()` và trong trường hợp thích hợp `set(index, null)` cũng không bị cấm chỉ vì wildcard. Kết quả runtime còn tùy vào danh sách cụ thể: chẳng hạn danh sách trả về từ `Arrays.asList(...)` cho phép `set` nhưng không cho phép thay đổi số phần tử.

Nếu mục tiêu là ngăn sửa dữ liệu, cần thiết kế API và đối tượng danh sách theo yêu cầu về **tính bất biến/không thể thay đổi**, thay vì dựa vào `?`.

## 3. `List<Object>`: danh sách thực sự có tham số kiểu là `Object`

Với `List<Object>`, trình biên dịch biết kiểu phần tử được khai báo là `Object`. Do mọi lớp Java thông thường đều là kiểu con của `Object`, một danh sách có thể thay đổi loại này chấp nhận nhiều giá trị tham chiếu khác nhau:

```java
import java.util.ArrayList;
import java.util.List;

List<Object> records = new ArrayList<Object>();
records.add("An");
records.add(Integer.valueOf(25));
records.add(Boolean.TRUE);
records.add(new Object());

Object item = records.get(1);
```

Các kiểu nguyên thủy như `int` không thể làm đối số kiểu trực tiếp. Tuy vậy, Java 5 hỗ trợ *autoboxing*, vì vậy `records.add(25)` cũng hợp lệ và sẽ đóng hộp giá trị `int` thành `Integer`.

Phương thức sau nhận một danh sách được khai báo chính xác là `List<Object>` và thêm sự kiện mới vào đó:

```java
import java.util.List;

public static void appendEvent(List<Object> events, Object event) {
    events.add(event);
}
```

```java
import java.util.ArrayList;
import java.util.List;

List<Object> events = new ArrayList<Object>();
appendEvent(events, "CREATED");
appendEvent(events, Integer.valueOf(200));

List<String> names = new ArrayList<String>();
// Không biên dịch:
// appendEvent(names, "CREATED");
```

Không nên đổi mọi tham số `List<?>` thành `List<Object>` chỉ vì cả hai đều đọc phần tử dưới kiểu `Object`. Làm vậy sẽ vô tình loại bỏ những lời gọi hợp lệ với `List<String>`, `List<Integer>`, `List<Customer>` và các danh sách có kiểu khác.

## 4. Bảng đối chiếu các thao tác

Giả sử `unknown` có kiểu `List<?>`, `objects` có kiểu `List<Object>` và cả hai đều tham chiếu một danh sách có thể thay đổi. Bảng sau nói về **kiểm tra kiểu khi biên dịch**; sự hỗ trợ thay đổi dữ liệu tại runtime vẫn do danh sách cụ thể quyết định.

| Câu hỏi hoặc thao tác | `List<?>` | `List<Object>` |
| --- | --- | --- |
| Nhận tham chiếu từ `List<String>`? | **Có** | **Không** |
| Nhận tham chiếu từ `List<Integer>`? | **Có** | **Không** |
| Nhận tham chiếu từ `List<Object>`? | **Có** | **Có** |
| Gán `get(0)` cho biến `Object`? | **Có** | **Có** |
| Gọi `add("hello")`? | **Không** | **Có** |
| Gọi `add(new Object())`? | **Không** | **Có** |
| Gọi `add(null)`? | **Có** | **Có** |
| Gọi `size()`, `contains(...)`? | **Có** | **Có** |
| Gọi `remove(0)` hoặc `clear()`? | **Có** | **Có** |
| Kiểu phần tử được khai báo là gì? | Một kiểu tham chiếu **chưa biết** | **`Object`** |

Điểm cốt lõi là sự khác biệt ở **quyền thêm dữ liệu có kiểu và phạm vi kiểu danh sách có thể tiếp nhận**, không nằm ở việc cả hai trả về `Object` khi gọi `get`.

## 5. Chọn kiểu tham số cho phương thức: trường hợp thực tế

### 5.1. Chỉ cần đọc hoặc duyệt mà không cần giữ kiểu phần tử: chọn `List<?>`

```java
import java.util.List;

public static int countNonNull(List<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

Chữ ký này thể hiện rõ rằng phương thức đếm phần tử mà không quan tâm danh sách đang chứa `String`, `Integer` hay kiểu nào khác. Không có lý do để buộc người gọi chuyển dữ liệu sang `List<Object>`.

### 5.2. Cần thêm nhiều loại đối tượng vào một danh sách: chọn `List<Object>` khi đúng hợp đồng

```java
import java.util.List;

public static void appendMetadata(List<Object> destination) {
    destination.add("source=api");
    destination.add(Integer.valueOf(202));
}
```

Hàm này cần một danh sách nhận được cả chuỗi lẫn số nguyên. `List<Object>` là cách diễn đạt trực tiếp, mặc dù trong thiết kế miền nghiệp vụ thực tế, một lớp dữ liệu chuyên biệt hoặc kiểu bản ghi có cấu trúc thường dễ kiểm tra và bảo trì hơn việc trộn mọi thứ dưới `Object`.

### 5.3. Cần giữ kiểu phần tử ở đầu ra: dùng tham số kiểu `<T>`

Nếu cần nhận `List<String>` để trả về `String`, `List<Integer>` để trả về `Integer`, thì cả `List<?>` lẫn `List<Object>` đều không mô tả trọn vẹn quan hệ đó. Khai báo tham số kiểu riêng:

```java
import java.util.List;
import java.util.NoSuchElementException;

public static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new NoSuchElementException("Danh sach rong");
    }
    return values.get(0);
}
```

```java
import java.util.Arrays;

String name = first(Arrays.asList("An", "Binh"));
Integer number = first(Arrays.asList(10, 20));
```

Ở đây, `T` xuất hiện cả trong kiểu tham số `List<T>` và kiểu trả về `T`, nên giữ được quan hệ kiểu khi gọi phương thức. Với `List<?>`, kiểu trả về trực tiếp của `get` chỉ là `Object`.

## 6. Wildcard có cận khi cần một họ kiểu cụ thể

`List<?>` rất linh hoạt, nhưng cũng chỉ bảo đảm ta đọc được phần tử như `Object`. Nếu phương thức cần thao tác với `Number` thì `List<? extends Number>` là lựa chọn chính xác hơn:

```java
import java.util.List;

public static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}
```

```java
import java.util.Arrays;

double a = sum(Arrays.asList(1, 2, 3));
double b = sum(Arrays.asList(1.5, 2.5));
```

`List<? extends Number>` nhận `List<Integer>` và `List<Double>`, và cho phép đọc các phần tử như `Number`; không thể thêm một `Number` tùy ý vào danh sách vì kiểu phần tử cụ thể chưa được biết.

Khi mục tiêu là đưa các giá trị `Integer` vào một danh sách đích, dùng cận dưới `? super Integer`:

```java
import java.util.List;

public static void addDefaults(List<? super Integer> destination) {
    destination.add(Integer.valueOf(10));
    destination.add(Integer.valueOf(20));
}
```

Chữ ký này nhận được `List<Integer>`, `List<Number>` hoặc `List<Object>`. Ngược lại, khi đọc dữ liệu từ `List<? super Integer>`, ta chỉ biết kết quả an toàn ở mức `Object`.

Như vậy, có ba tình huống cần phân biệt:

| Mục tiêu thiết kế | Kiểu phù hợp |
| --- | --- |
| Chỉ quan tâm các phần tử như những đối tượng bất kỳ | `List<?>` |
| Cần đọc giá trị thuộc `Number` hoặc lớp con | `List<? extends Number>` |
| Cần thêm `Integer` vào đích có kiểu phù hợp | `List<? super Integer>` |

Quy tắc **PECS** (*Producer Extends, Consumer Super*) giúp ghi nhớ khi danh sách đóng vai trò nguồn tạo ra phần tử hoặc đích nhận phần tử. Đây là quy tắc thiết kế hữu ích, không thay thế việc xem xét hợp đồng cụ thể của từng phương thức.

## 7. Ví dụ về wildcard capture: vẫn có thể thao tác an toàn với phần tử cùng kiểu

Đối số `?` được trình biên dịch xem như một kiểu chưa biết nhưng có thể được **nắm bắt** (*capture*) thành tham số kiểu riêng trong một phương thức trợ giúp. Nhờ đó, ta có thể đổi vị trí hai phần tử của `List<?>` mà không cần biết chúng thuộc lớp nào:

```java
import java.util.List;

public final class ListTools {
    private ListTools() {
    }

    public static void swapFirstTwo(List<?> values) {
        if (values.size() < 2) {
            return;
        }
        swapCaptured(values);
    }

    private static <T> void swapCaptured(List<T> values) {
        T first = values.get(0);
        values.set(0, values.get(1));
        values.set(1, first);
    }
}
```

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Binh", "Chi"));
ListTools.swapFirstTwo(names);
System.out.println(names); // [Binh, An, Chi]
```

Tại phương thức public, `List<?>` cho phép nhận bất kỳ kiểu danh sách nào. Trong phương thức private, `<T>` giữ nguyên kiểu phần tử khi đọc và ghi lại các giá trị của **chính danh sách đó**. Điều này không cho phép `swapFirstTwo` thêm `Integer` tùy ý vào `List<String>`. Việc gọi `set` vẫn cần một danh sách hỗ trợ thay đổi phần tử. Cũng có thể dùng `Collections.swap(List<?>, int, int)` của thư viện chuẩn cho bài toán đổi chỗ trong thực tế.

## 8. Những nhầm lẫn cần tránh

### 8.1. `List<?>` không phải là `List<Object>` viết tắt

`?` không mang nghĩa “phần tử có kiểu chính xác là `Object`”. Nó diễn đạt “một kiểu chưa xác định” và vì vậy có thể đại diện cho danh sách phần tử `String`, `Number`, một lớp miền nghiệp vụ hoặc `Object`.

### 8.2. Đọc được `Object` không có nghĩa là được phép ghi `Object`

Đọc phần tử từ `List<?>` luôn an toàn khi gán cho `Object`, bởi mọi kiểu tham chiếu đều tương thích với `Object`. Nhưng ghi một `Object` bất kỳ vào danh sách có thể phá vỡ kiểu phần tử thực, nên trình biên dịch từ chối.

### 8.3. Wildcard không thay thế được hợp đồng về khả năng thay đổi

`List<?>` vẫn có những phương thức thay đổi cấu trúc danh sách. Khi triển khai API chỉ quan sát dữ liệu, hãy giữ thân phương thức không sửa danh sách; nếu cần công bố một danh sách không cho phép sửa từ bên ngoài, phải sử dụng một cơ chế phù hợp với hợp đồng đó.

### 8.4. Không thể overload chỉ bằng `List<?>` và `List<Object>`

Hai phương thức cùng tên và cùng số tham số dưới đây **không thể cùng tồn tại** trong một lớp:

```java
// Không biên dịch nếu khai báo cả hai:
// void process(List<?> values) { }
// void process(List<Object> values) { }
```

Do *type erasure*, hai chữ ký đều bị xóa về cùng dạng tham số `List`, gây xung đột chữ ký phương thức. Thông tin generic kiểm soát kiểu ở thời điểm biên dịch, nhưng không tạo ra hai overload riêng ở bytecode cho trường hợp này.

### 8.5. Tránh raw type `List`

Viết `List` mà không có đối số kiểu là sử dụng **raw type**. Cú pháp này được giữ vì tương thích với mã cũ nhưng làm yếu việc kiểm tra kiểu và có thể sinh cảnh báo. Nếu chỉ cần tiếp nhận mọi kiểu danh sách, hãy dùng `List<?>`. Nếu cần danh sách thực sự chứa các tham chiếu `Object` có thể thêm mới, hãy khai báo `List<Object>`.

## 9. Chương trình Java 5 hoàn chỉnh

Đặt đoạn mã sau vào file `WildcardVsObject.java` để quan sát khác biệt giữa hai kiểu. Các cú pháp được sử dụng đều có từ Java 5.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class WildcardVsObject {
    public static void printAll(List<?> values) {
        for (Object value : values) {
            System.out.println(value);
        }
    }

    public static void appendMixedValues(List<Object> values) {
        values.add("Java");
        values.add(Integer.valueOf(5));
    }

    public static <T> T first(List<T> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("List must not be empty");
        }
        return values.get(0);
    }

    public static void main(String[] args) {
        List<String> languages = new ArrayList<String>(
                Arrays.asList("Java", "Kotlin"));

        List<Integer> years = new ArrayList<Integer>(
                Arrays.asList(2004, 2005));

        // List<?> nhận được các danh sách có kiểu phần tử khác nhau.
        printAll(languages);
        printAll(years);

        String language = first(languages);
        Integer year = first(years);

        List<Object> mixed = new ArrayList<Object>();
        appendMixedValues(mixed);
        printAll(mixed);

        System.out.println(language); // Java
        System.out.println(year);     // 2004

        // Không biên dịch nếu bỏ //:
        // List<Object> invalid = languages;
        // appendMixedValues(languages);

        List<?> view = languages;
        Object element = view.get(0);
        System.out.println(element); // Java

        // Không biên dịch nếu bỏ //:
        // view.add("Go");
    }
}
```

Phương thức `printAll` cho thấy tính linh hoạt của `List<?>`; `appendMixedValues` thể hiện khi nào `List<Object>` phù hợp; `first` giữ được kiểu đầu ra thông qua `<T>`. Ba chữ ký phục vụ ba nhu cầu khác nhau và không nên dùng thay thế cho nhau một cách máy móc.

## 10. Câu hỏi tự kiểm tra

1. Vì sao `List<String>` gán được cho `List<?>` nhưng không gán được cho `List<Object>`? Hãy dùng tình huống thêm `Integer` để giải thích.
2. Trong `void inspect(List<?> values)`, kiểu tĩnh của `values.get(0)` là gì? Vì sao không được gọi `values.add(new Object())`?
3. `values.add(null)` có thể biên dịch với `List<?>` hay không? Nó có chắc chắn chạy thành công với mọi cách triển khai `List` hay không?
4. Tại sao `List<?>` vẫn có thể gọi `clear()` nhưng không nên gọi nó là danh sách chỉ đọc?
5. Nếu yêu cầu nhận cả `List<Integer>` và `List<Double>` để tính tổng, nên dùng `List<?>`, `List<Object>` hay `List<? extends Number>`? Giải thích khả năng gọi `doubleValue()`.
6. Hãy viết `<T> T last(List<T> values)` trả về phần tử cuối, và giải thích vì sao phương thức giữ được kiểu cụ thể cho người gọi tốt hơn so với phương thức trả về `Object`.

**Ghi nhớ:** `List<?>` là lựa chọn tự nhiên khi **chưa biết và không cần cố định kiểu phần tử**; `List<Object>` biểu diễn một danh sách có **kiểu phần tử được khai báo là `Object`**, có thể thêm các đối tượng thuộc nhiều lớp khi danh sách cho phép sửa. Khi cần giữ mối liên hệ giữa kiểu đầu vào và kiểu đầu ra, hãy dùng tham số kiểu có tên như `<T>`; khi cần chỉ đọc hoặc ghi trong một hệ phân cấp kiểu, xem xét wildcard có cận `extends` hoặc `super`.
