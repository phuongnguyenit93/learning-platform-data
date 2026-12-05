# Phương thức trợ giúp cho wildcard capture

Khi làm việc với generics, Java cho phép một phương thức nhận `List<?>`, `List<? extends Number>` hoặc những kiểu có wildcard khác để sử dụng cùng một API cho nhiều kiểu phần tử. Vấn đề xuất hiện khi ta cần **lấy một phần tử rồi đưa chính phần tử đó trở lại cấu trúc dữ liệu**: trình biên dịch thấy wildcard biểu thị một kiểu chưa biết, nên có thể từ chối phép ghi dù lập trình viên biết thao tác đó giữ nguyên kiểu.

**Wildcard capture** là cơ chế trình biên dịch tạm gán một kiểu nội bộ cho wildcard trong ngữ cảnh kiểm tra kiểu. **Phương thức trợ giúp** (*helper method*) là cách tận dụng cơ chế đó: một phương thức công khai nhận wildcard để thuận tiện cho người gọi, sau đó chuyển đối số cho một phương thức generic có tham số kiểu riêng. Trong phương thức trợ giúp, các vị trí dùng cùng tham số kiểu được kiểm tra nhất quán.

Kỹ thuật này đã có từ **Java 5** và vẫn hữu ích trong Java hiện đại, đặc biệt khi viết API thao tác với `List<?>`, `Iterable<? extends T>` và các thư viện generic. Bài học tập trung vào cơ chế còn áp dụng hiện nay, các ví dụ biên dịch được và giới hạn an toàn kiểu cần tôn trọng.

## 1. Vì sao wildcard lại gây khó khi ghi dữ liệu?

Giả sử ta có một phương thức muốn thay phần tử đầu tiên của danh sách bằng chính giá trị đang ở vị trí đó:

```java
import java.util.List;

public static void resetFirst(List<?> items) {
    if (!items.isEmpty()) {
        // items.set(0, items.get(0)); // Lỗi biên dịch
    }
}
```

Với `List<?>`, trình biên dịch chỉ biết phần tử có một **kiểu tham chiếu nào đó chưa xác định**. `items.get(0)` có thể đọc thành `Object`, nhưng `items.set(0, ...)` yêu cầu giá trị thuộc đúng kiểu phần tử mà wildcard đang đại diện.

Điều này có vẻ lạ vì ta đọc và ghi trên cùng một danh sách. Tuy nhiên, ở mức kiểm tra kiểu, kiểu kết quả của một biểu thức và kiểu yêu cầu ở một biểu thức khác không nhất thiết được liên kết như một tham số kiểu có tên. Trình biên dịch có thể hiển thị thông báo với các tên như `CAP#1` hoặc `CAP#2`: đó là **các kiểu capture nội bộ**, không phải tên kiểu được lập trình viên khai báo.

Ngược lại, đoạn mã sau hợp lệ:

```java
public static <E> void resetFirstTyped(List<E> items) {
    if (!items.isEmpty()) {
        E first = items.get(0);
        items.set(0, first);
    }
}
```

Lý do: `E` là **một tham số kiểu có tên**, được dùng đồng thời cho đầu ra của `get` và đầu vào của `set`. Trình biên dịch có thể chứng minh giá trị `first` tương thích với vị trí nhận `E`.

> Mục đích của ví dụ `resetFirst` là giải thích giới hạn kiểu; phép gán lại cùng giá trị không đem lại tác dụng nghiệp vụ. Ví dụ hoán đổi phần tử ở phần tiếp theo thể hiện một ứng dụng thực tế.

### Phân biệt `List<?>` và `List<Object>`

`List<?>` có thể tham chiếu `List<String>`, `List<Integer>` và nhiều danh sách có kiểu khác. `List<Object>` chỉ chấp nhận danh sách có tham số kiểu `Object`; `List<String>` **không phải** kiểu con của `List<Object>`.

```java
List<String> names = new java.util.ArrayList<String>();
List<?> anyList = names;        // Hợp lệ
// List<Object> objects = names; // Không hợp lệ
```

Trong `List<?>`, ta có thể đọc phần tử dưới dạng `Object`, kiểm tra số lượng phần tử, duyệt, hoặc gọi các thao tác không đòi hỏi tạo phần tử mới. Không thể tự ý thêm `String`, `Integer` hay một `Object` bất kỳ; **`null` là giá trị duy nhất có thể truyền vào vị trí thêm theo quy tắc kiểu**, nhưng thao tác thực tế vẫn có thể không được collection hỗ trợ.

## 2. Giải pháp: chuyển wildcard vào một phương thức generic

Ta giữ giao diện công khai nhận `List<?>`, sau đó dùng phương thức `private static <E>` để liên kết các lần đọc và ghi:

```java
import java.util.List;

public final class ListHelpers {
    private ListHelpers() {
    }

    public static void swapAny(List<?> items, int i, int j) {
        swapCaptured(items, i, j);
    }

    private static <E> void swapCaptured(List<E> items, int i, int j) {
        E first = items.get(i);
        E second = items.get(j);
        items.set(i, second);
        items.set(j, first);
    }
}
```

Ví dụ sử dụng:

```java
List<String> labels = new java.util.ArrayList<String>();
labels.add("A");
labels.add("B");

List<?> unknown = labels;
ListHelpers.swapAny(unknown, 0, 1);
System.out.println(labels); // [B, A]
```

### Trình biên dịch xử lý thế nào?

```text
Người gọi có List<String>, List<Integer>, List<?> ...
                       │
                       ▼
     swapAny(List<?> items, int i, int j)
                       │
              wildcard capture
                       ▼
   swapCaptured(List<E> items, int i, int j)
                       │
       get() trả E; set() nhận E
                       ▼
         Hoán đổi đúng hai phần tử
```

1. Ở `swapAny`, `?` có nghĩa là một kiểu phần tử chưa biết, nên phương thức tiếp nhận được nhiều `List<T>` khác nhau.
2. Khi truyền `items` cho `swapCaptured`, quá trình **capture conversion** cho phép suy luận tham số kiểu `E` là kiểu đã được capture của danh sách trong lời gọi đó.
3. Bên trong `swapCaptured`, cả `get` và `set` đều sử dụng **cùng một `E`**, nên hoán đổi hợp lệ mà không cần ép kiểu không kiểm tra (*unchecked cast*).
4. Ở runtime, generics chủ yếu hoạt động thông qua **type erasure**. Không có lớp runtime riêng được sinh ra cho mỗi `E`, và phương thức trợ giúp không tự biến đổi kiểu dữ liệu.

**Lưu ý quan trọng:** `swapCaptured` có thể thao tác trên `ArrayList` và những danh sách cho phép `set`. Với danh sách không hỗ trợ `set`, lời gọi có thể ném `UnsupportedOperationException`; generic helper chỉ giải quyết **kiểm tra kiểu**, không thay đổi khả năng chỉnh sửa của collection.

Trong ứng dụng thực tế, nếu chỉ cần hoán đổi hai phần tử thì nên dùng sẵn:

```java
java.util.Collections.swap(unknown, 0, 1);
```

Phương thức `Collections.swap(List<?>, int, int)` được thư viện chuẩn cung cấp. Ví dụ tự viết ở trên nhằm giải thích cách thiết kế một API cần xử lý giá trị thuộc kiểu phần tử chưa biết.

## 3. Phương thức trợ giúp chỉ cần một tham số kiểu có tên

Mẫu khai báo phổ biến gồm một lớp vỏ (*wrapper*) và một helper:

```java
public static void operation(List<?> values) {
    operationCaptured(values);
}

private static <T> void operationCaptured(List<T> values) {
    // Các giá trị đọc từ values có kiểu T.
    // Có thể ghi lại chính các giá trị kiểu T vào values,
    // nếu collection hỗ trợ thao tác ghi.
}
```

Hai chữ ký có nhiệm vụ khác nhau:

| Thành phần | Chữ ký | Mục đích |
| --- | --- | --- |
| API nhận wildcard | `operation(List<?>)` | Không buộc người gọi biết hay đặt tên kiểu phần tử cụ thể. |
| Helper generic | `<T> operationCaptured(List<T>)` | Đặt tên cho kiểu đã capture để nhiều biểu thức dùng cùng một `T`. |
| Lời gọi bên trong | `operationCaptured(values)` | Trình biên dịch suy luận `T` từ capture của đối số. |

**Không phải lúc nào cũng cần helper.** Khi chỉ đọc `List<?>`, `Object item = values.get(0)` đã đủ. Khi API vốn có thể khai báo trực tiếp `<T> void operation(List<T>)`, một phương thức generic công khai cũng có thể phù hợp. Helper đặc biệt hữu ích khi muốn giữ **chữ ký wildcard rõ ràng cho người gọi** nhưng cần thực hiện thao tác nội bộ sử dụng tính nhất quán của một kiểu phần tử.

### Phương thức generic là nơi ghi lại giá trị đã đọc

Ví dụ nghiệp vụ dễ hình dung hơn là chuyển phần tử đầu danh sách xuống cuối:

```java
public static void moveFirstToEnd(List<?> items) {
    moveFirstToEndCaptured(items);
}

private static <E> void moveFirstToEndCaptured(List<E> items) {
    if (items.size() > 1) {
        E first = items.remove(0);
        items.add(first);
    }
}
```

Không có một phần tử mới với kiểu tùy ý nào được đưa vào. `E first` chính là phần tử lấy từ danh sách, nên việc thêm lại vào cùng `List<E>` an toàn về kiểu.

Ví dụ này đòi hỏi danh sách hỗ trợ **thay đổi số lượng phần tử**. `Arrays.asList(...)` cho phép `set` nhưng không cho phép `remove`/`add` làm thay đổi kích thước; danh sách từ `List.of(...)` (Java 9+) không hỗ trợ các thao tác chỉnh sửa này. Vì vậy, `moveFirstToEnd` phù hợp với `ArrayList` có thể thay đổi, trong khi `swapAny` có thể dùng với một số danh sách kích thước cố định còn hỗ trợ `set`.

## 4. Capture với wildcard có cận trên: `? extends T`

`List<? extends Number>` cho phép đọc phần tử dưới dạng `Number` nhưng không cho phép tự ý thêm một `Number` mới vào danh sách. Bởi danh sách thực tế có thể là `List<Integer>` hoặc `List<Double>`:

```java
List<Integer> integers = new java.util.ArrayList<Integer>();
integers.add(10);
integers.add(20);

List<? extends Number> numbers = integers;
Number first = numbers.get(0); // Hợp lệ
// numbers.add(3.5);             // Không hợp lệ: có thể là List<Integer>
// numbers.set(0, 99);           // Không hợp lệ: không biết kiểu chính xác
```

Tuy nhiên, có thể **hoán đổi các phần tử đã nằm trong chính danh sách đó** thông qua helper:

```java
public static void swapNumbers(List<? extends Number> numbers, int i, int j) {
    swapNumbersCaptured(numbers, i, j);
}

private static <N extends Number> void swapNumbersCaptured(
        List<N> numbers, int i, int j) {
    N first = numbers.get(i);
    numbers.set(i, numbers.get(j));
    numbers.set(j, first);
}
```

Ở lời gọi helper, `N` được suy luận từ wildcard đã capture và có ràng buộc `N extends Number`. Nhờ đó, một danh sách chứa `Integer` vẫn được xử lý theo đúng kiểu phần tử của chính nó. Việc ghi trả lại phần tử có kiểu `N` không cho phép trộn thêm `Double` tùy ý vào một `List<Integer>`.

Trong ví dụ hoán đổi đơn thuần, helper `<E> void swapCaptured(List<E>, ...)` ở mục trước cũng dùng được cho `List<? extends Number>`. Thêm `extends Number` vào helper chỉ cần thiết nếu phần thân của helper thực sự sử dụng khả năng đặc thù của `Number`, chẳng hạn `doubleValue()`.

### Wildcard có cận trên không đồng nghĩa với danh sách bất biến

`List<? extends Number>` hạn chế những giá trị mà **mã nguồn hiện tại được phép ghi thông qua tham chiếu đó**. Nó không đảm bảo danh sách gốc là bất biến: một `ArrayList<Integer>` vẫn có thể thay đổi qua tham chiếu `List<Integer>` phù hợp, và helper có thể sắp xếp lại các phần tử hiện có. Tính bất biến là một đặc tính riêng của collection hoặc cách thiết kế API.

## 5. Capture và wildcard cận dưới: `? super T`

Với `List<? super Integer>`, trình biên dịch biết rằng danh sách có thể **nhận giá trị `Integer`**:

```java
List<Number> numbers = new java.util.ArrayList<Number>();
List<? super Integer> destination = numbers;

destination.add(10);        // Hợp lệ: Integer được boxing từ int
destination.add(Integer.valueOf(20));
Object item = destination.get(0); // Chỉ đảm bảo đọc thành Object
```

Trường hợp này **không cần helper chỉ để thêm một `Integer`**: chính cận dưới đã cung cấp bảo đảm kiểu cần thiết. Ngược lại, khi đọc từ `List<? super Integer>`, ta chỉ được đảm bảo kết quả là `Object`, không được tự coi đó là `Integer`.

| Kiểu tham chiếu | Đọc được đảm bảo | Ghi giá trị mới được đảm bảo | Nhu cầu capture thường gặp |
| --- | --- | --- | --- |
| `List<?>` | `Object` | Chỉ `null` xét về kiểu | Lấy phần tử rồi ghi lại theo đúng kiểu chưa biết. |
| `List<? extends Number>` | `Number` | Chỉ `null` xét về kiểu | Sắp xếp/đảo vị trí các phần tử sẵn có. |
| `List<? super Integer>` | `Object` | `Integer` hoặc `null` | Thường không cần helper nếu chỉ thêm `Integer`. |
| `List<E>` | `E` | `E` hoặc `null` | Kiểu đã có tên nên thường không cần bước capture. |

Các quyền ghi trong bảng chỉ là **quyền tại thời điểm kiểm tra kiểu**. Collection có thể từ chối cập nhật ở runtime, và các chính sách riêng như không cho phép `null` vẫn cần được tôn trọng.

## 6. Capture không cho phép ghép hai wildcard khác nhau

Đây là giới hạn quan trọng nhất để tránh dùng helper sai mục đích. Hai biến `List<?>` **không mặc nhiên có cùng kiểu phần tử**:

```java
public static void unsafeCopy(List<?> source, List<?> destination) {
    if (!source.isEmpty()) {
        // destination.add(source.get(0)); // Lỗi biên dịch
    }
}
```

`source` có thể là `List<String>`, trong khi `destination` có thể là `List<Integer>`. Chuyển cả hai vào helper có cùng một tham số kiểu `T` cũng không tự chứng minh được rằng hai kiểu phần tử bằng nhau:

```java
private static <T> void copySameType(List<T> source, List<T> destination) {
    if (!source.isEmpty()) {
        destination.add(source.get(0));
    }
}

public static void stillInvalid(List<?> source, List<?> destination) {
    // copySameType(source, destination); // Không đảm bảo cùng T
}
```

Mỗi wildcard có thể tạo ra một capture khác nhau. Helper tạo quan hệ kiểu **chỉ khi các đối số thực sự thỏa ràng buộc**; nó không hợp thức hóa việc ghi phần tử của danh sách này vào danh sách khác với kiểu chưa biết.

### API đúng khi cần sao chép giữa các kiểu có quan hệ

Khi muốn lấy phần tử từ một nguồn rồi thêm vào nơi nhận, hãy dùng nguyên tắc **PECS — Producer Extends, Consumer Super**:

```java
public static <T> void appendFirst(
        List<? extends T> source,
        List<? super T> destination) {

    if (!source.isEmpty()) {
        T value = source.get(0);
        destination.add(value);
    }
}
```

Ví dụ:

```java
List<Integer> integers = new java.util.ArrayList<Integer>();
integers.add(7);

List<Number> numbers = new java.util.ArrayList<Number>();
appendFirst(integers, numbers); // Hợp lệ: Integer là Number
System.out.println(numbers);    // [7]
```

`source` **sản xuất** giá trị có kiểu phù hợp `T`, còn `destination` **tiêu thụ** giá trị `T`. Hai wildcard có vai trò khác nhau, nhưng quan hệ qua `T` cho phép trình biên dịch kiểm tra phép chuyển dữ liệu.

Với một đích `List<String>` và nguồn `List<Integer>`, lời gọi không có quan hệ kiểu phù hợp để thêm `Integer` vào `String`, nên bị từ chối. Đây là giới hạn an toàn cần giữ nguyên.

## 7. Khi nào nên thiết kế API bằng wildcard và helper?

Cách triển khai thường gặp:

```java
// Cửa vào công khai: chấp nhận danh sách có bất kỳ kiểu phần tử nào.
public static void reorder(List<?> list) {
    reorderCaptured(list);
}

// Chi tiết nội bộ: liên kết mọi lần đọc/ghi bằng cùng một E.
private static <E> void reorderCaptured(List<E> list) {
    // Thuật toán chỉ sắp xếp lại các phần tử E sẵn có.
}
```

Chọn mẫu này khi:

1. API bên ngoài **không cần bộc lộ kiểu phần tử** trong giá trị trả về hay các tham số khác.
2. Phần thân cần **di chuyển, hoán đổi hoặc ghi lại giá trị lấy từ chính collection đó**.
3. Cùng một wildcard cần được dùng nhất quán ở nhiều thao tác đọc/ghi trong phạm vi helper.

Nếu kiểu phần tử tham gia vào **quan hệ giữa nhiều tham số hoặc kiểu trả về**, một phương thức generic công khai thường diễn đạt hợp đồng tốt hơn:

```java
public static <T> T firstOrDefault(
        List<? extends T> values, T fallback) {
    return values.isEmpty() ? fallback : values.get(0);
}
```

Ở đây `T` liên kết dữ liệu từ nguồn, giá trị mặc định và kết quả. Viết `List<?>` rồi cố ép về `T` sẽ làm mất quan hệ kiểu đó.

**Nguyên tắc thiết kế:** Dùng wildcard khi tên kiểu không tạo thêm thông tin cho người gọi; dùng tham số kiểu có tên khi cần giữ quan hệ kiểu giữa hai hoặc nhiều vị trí trong API. Helper là cầu nối cho các thao tác nội bộ an toàn.

## 8. Những giới hạn không thể giải quyết bằng wildcard capture

### 8.1. Không bỏ qua type erasure

Generics trong Java chủ yếu sử dụng **type erasure**, nên capture không thể khôi phục một kiểu cụ thể tại runtime. Ví dụ, không thể viết:

```java
private static <T> void invalid(List<T> list) {
    // T item = new T();       // Sai: không thể khởi tạo T trực tiếp
    // if (list instanceof List<String>) { } // Sai: không kiểm tra được kiểu tham số hóa
}
```

Nếu API cần biết kiểu runtime thực tế, hãy truyền thông tin kiểu thích hợp như `Class<T>` hoặc một factory. Capture phục vụ **kiểm tra quan hệ kiểu lúc biên dịch**, không phải nhận diện kiểu phần tử khi chương trình chạy.

### 8.2. Không cho phép tạo phần tử mới tùy ý

Trong helper `<E> void process(List<E>)`, biết tên kiểu `E` **không đồng nghĩa biết cách tạo một đối tượng `E`**. Không thể thêm `new Object()` vào một `List<E>` hoặc giả định `E = String`.

```java
private static <E> void cannotInventElement(List<E> list) {
    E existing = list.get(0);
    list.set(0, existing); // Hợp lệ nếu danh sách hỗ trợ set

    // list.add(new Object()); // Không hợp lệ: Object không chắc là E
}
```

### 8.3. Không khiến collection trở nên chỉnh sửa được

Các phương thức `set`, `add` và `remove` có thể bị từ chối khi runtime. Ví dụ:

```java
List<String> fixed = java.util.Arrays.asList("A", "B");
ListHelpers.swapAny(fixed, 0, 1); // Hợp lệ: Arrays.asList hỗ trợ set

// moveFirstToEnd(fixed); // UnsupportedOperationException do remove/add
```

Với `List.of(...)` từ **Java 9**, danh sách không hỗ trợ thay đổi phần tử hoặc cấu trúc. Capture không làm mất thuộc tính đó. Nếu cần biến đổi độc lập với nguồn, hãy tạo bản sao phù hợp, ví dụ `new ArrayList<String>(fixed)` hoặc dùng cấu trúc kết quả mới.

### 8.4. Không bảo đảm an toàn đa luồng

Capture không khóa dữ liệu và không thiết lập quan hệ *happens-before* giữa các luồng. Nếu nhiều luồng cùng đọc/ghi một collection, vẫn cần chọn giải pháp đồng bộ hoặc collection có hợp đồng truy cập đồng thời phù hợp. Đây là vấn đề của **Java Memory Model** và thiết kế đồng thời, độc lập với wildcard capture.

## 9. Ví dụ hoàn chỉnh: thao tác với danh sách không biết kiểu phần tử

Tệp `WildcardCaptureDemo.java` sau dùng cú pháp tương thích **Java 5**, thể hiện helper hoán đổi, helper di chuyển phần tử và API sao chép theo PECS.

```java
import java.util.ArrayList;
import java.util.List;

public final class WildcardCaptureDemo {
    private WildcardCaptureDemo() {
    }

    // API bên ngoài không cần biết kiểu phần tử.
    public static void swapAny(List<?> items, int left, int right) {
        swapCaptured(items, left, right);
    }

    private static <E> void swapCaptured(
            List<E> items, int left, int right) {
        E oldLeft = items.get(left);
        E oldRight = items.get(right);
        items.set(left, oldRight);
        items.set(right, oldLeft);
    }

    public static void moveFirstToEnd(List<?> items) {
        moveCaptured(items);
    }

    private static <E> void moveCaptured(List<E> items) {
        if (items.size() > 1) {
            E first = items.remove(0);
            items.add(first);
        }
    }

    // Liên kết kiểu giữa hai collection bằng T.
    public static <T> void appendFirst(
            List<? extends T> source, List<? super T> destination) {
        if (!source.isEmpty()) {
            destination.add(source.get(0));
        }
    }

    public static void main(String[] args) {
        List<String> labels = new ArrayList<String>();
        labels.add("A");
        labels.add("B");
        labels.add("C");

        List<?> view = labels;
        swapAny(view, 0, 1);
        System.out.println(labels); // [B, A, C]

        moveFirstToEnd(view);
        System.out.println(labels); // [A, C, B]

        List<Integer> integers = new ArrayList<Integer>();
        integers.add(10);
        integers.add(20);

        List<Number> numbers = new ArrayList<Number>();
        appendFirst(integers, numbers);
        System.out.println(numbers); // [10]
    }
}
```

Phân tích từng bước:

1. `view` có kiểu `List<?>` nhưng thực tế tham chiếu `labels` là `List<String>`.
2. `swapAny(view, 0, 1)` gọi `swapCaptured`. Tham số `E` trong helper là kiểu đã capture cho danh sách đó; hoán đổi hai phần tử vẫn giữ đúng kiểu.
3. `moveFirstToEnd(view)` chuyển phần tử đầu xuống cuối bằng cách lưu nó trong biến `E first`, sau đó đưa lại vào cùng `List<E>`. Phép thay đổi cấu trúc thành công vì `labels` là `ArrayList`.
4. `appendFirst(integers, numbers)` dùng `Integer` làm kiểu phù hợp cho `T`, đọc từ `List<Integer>` và thêm vào `List<Number>` một cách an toàn.
5. Không cần ép kiểu về `String` hoặc `Integer` từ `Object` và không có `@SuppressWarnings("unchecked")`. Các ràng buộc kiểu được thể hiện trực tiếp bằng generic helper hoặc PECS.

Nếu nhiệm vụ của ứng dụng chỉ là đổi vị trí phần tử, gọi `Collections.swap(...)` sẽ ngắn gọn và dễ đọc hơn; ở đây việc tự triển khai nhằm minh họa quan hệ giữa wildcard capture và phương thức generic.

## 10. Các lỗi thường gặp

| Tình huống | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `list.set(0, list.get(0))` với `List<?>` | Các thao tác qua wildcard không cung cấp một tên kiểu chung đủ để kiểm tra phép ghi. | Đưa danh sách vào helper `<E> void helper(List<E>)`. |
| `list.add("A")` với `List<?>` | Chưa biết kiểu phần tử thực tế. | Chỉ thêm phần tử mới khi API biết một kiểu chấp nhận được; không ép kiểu để vượt kiểm tra. |
| `source` và `target` cùng là `List<?>` rồi chép phần tử trực tiếp | Hai wildcard có thể mang hai kiểu khác nhau. | Dùng hợp đồng `<T>` cùng `? extends T` / `? super T` nếu có quan hệ kiểu phù hợp. |
| Dùng `List<Object>` thay `List<?>` để giải quyết lỗi | `List<String>` không gán được cho `List<Object>`. | Giữ `List<?>` ở API; dùng capture helper bên trong khi cần. |
| `<E> void helper(List<E>)` rồi gọi `new E()` | Erasure và Java không hỗ trợ khởi tạo tham số kiểu trực tiếp. | Nhận factory, giá trị hoặc `Class<E>` nếu cần tạo dữ liệu. |
| Capture thành công nhưng `List.of(...)` ném `UnsupportedOperationException` | Type safety không quyết định quyền chỉnh sửa collection. | Chọn một danh sách sửa được hoặc tạo bản sao. |
| Viết helper cho đoạn mã chỉ đọc `List<?>` | Không cần liên kết kiểu cho thao tác đọc thông thường. | Dùng `Object` hoặc for-each trực tiếp. |
| Dùng raw type và ép kiểu không kiểm tra | Có thể che giấu lỗi kiểu tới runtime. | Tạo helper generic, không bỏ kiểm tra kiểu. |
| Dùng `? extends Number` nhưng tự thêm một `Double` | Danh sách thực tế có thể là `List<Integer>`. | Chỉ đọc, hoặc thao tác lại những phần tử đã có bằng helper. |
| Cho rằng helper bảo vệ khỏi truy cập đồng thời | Capture chỉ liên quan kiểm tra kiểu. | Thiết kế đồng bộ/collection đồng thời riêng. |

## 11. Tự kiểm tra và vận dụng

### Bài 1: Vì sao cần helper?

Đoạn mã sau có biên dịch được không?

```java
static void duplicateFirst(List<?> values) {
    if (!values.isEmpty()) {
        // values.add(values.get(0));
    }
}
```

**Đáp án:** Nếu bỏ chú thích ở lời gọi `add` thì không biên dịch, vì `List<?>` không cho phép ghi một giá trị có kiểu chưa được liên kết rõ. Có thể viết:

```java
static void duplicateFirst(List<?> values) {
    duplicateFirstCaptured(values);
}

private static <E> void duplicateFirstCaptured(List<E> values) {
    if (!values.isEmpty()) {
        E first = values.get(0);
        values.add(first);
    }
}
```

Phép thêm thành công về kiểu, nhưng vẫn cần danh sách hỗ trợ `add` tại runtime.

### Bài 2: Hai capture có giống nhau không?

```java
static void transfer(List<?> a, List<?> b) {
    // b.add(a.get(0));
}
```

**Đáp án:** Không được coi hai capture là cùng kiểu. `a` và `b` có thể lần lượt chứa `String` và `Integer`. Một helper `<T>` không thể ép chúng thành cùng kiểu nếu không có ràng buộc hợp lệ từ tham số và đối số. Nên thiết kế API chuyển dữ liệu với `<T>`, `List<? extends T>` và `List<? super T>` khi kiểu nguồn/đích có quan hệ phù hợp.

### Bài 3: Có cần helper trong trường hợp này?

```java
static void showAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

**Đáp án:** Không. Vòng lặp chỉ đọc các phần tử và kiểu `Object` đã đủ để in chúng. Helper chỉ làm phức tạp mã nếu không có thao tác nào đòi hỏi bảo toàn quan hệ kiểu khi ghi hoặc khi truyền dữ liệu.

### Bài 4: Phân biệt kiểm tra kiểu với khả năng chỉnh sửa

```java
List<String> immutable = java.util.Collections.unmodifiableList(
        java.util.Arrays.asList("A", "B"));
ListHelpers.swapAny(immutable, 0, 1);
```

**Đáp án:** Lời gọi hợp lệ khi biên dịch vì helper xử lý được kiểu phần tử. Nhưng `unmodifiableList` từ chối `set` tại runtime bằng `UnsupportedOperationException`. Nếu cần hoán đổi, tạo `new ArrayList<String>(immutable)` trước.

## 12. Ghi nhớ để áp dụng

Khi xuất hiện lỗi wildcard capture, hãy kiểm tra xem chương trình đang **đọc một giá trị rồi ghi lại vào cùng một collection**, hay đang **chuyển giá trị giữa các collection chưa rõ quan hệ kiểu**. Trường hợp thứ nhất thường có thể giải quyết bằng phương thức trợ giúp `private static <E> ... (List<E>)`: capture làm cho cùng một kiểu phần tử được dùng nhất quán. Trường hợp thứ hai cần một hợp đồng kiểu thật sự, thường là phương thức generic với `? extends T` cho nguồn và `? super T` cho nơi nhận.

Wildcard capture không tạo thêm khả năng sửa đổi collection, không bỏ qua ràng buộc generic và không khôi phục kiểu đã bị erasure tại runtime. Dùng helper ở nơi có quan hệ kiểu cần giữ, dùng sẵn các API chuẩn như `Collections.swap` khi đáp ứng đúng yêu cầu, và giữ cho giao diện công khai đơn giản, dễ hiểu. Đó là cách áp dụng thiết thực kỹ thuật generics từ Java 5 trong Java hiện đại.
