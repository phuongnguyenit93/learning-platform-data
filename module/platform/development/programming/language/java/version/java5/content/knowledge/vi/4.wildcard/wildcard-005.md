# Quy tắc đọc và thêm phần tử đối với từng loại wildcard trong Java

## 1. Mục tiêu và bối cảnh

Trong Java, generics giúp trình biên dịch kiểm tra kiểu phần tử của collection. Tuy nhiên, kiểu generic thông thường có tính **bất biến** (*invariance*): mặc dù `Integer` là kiểu con của `Number`, `List<Integer>` **không** phải kiểu con của `List<Number>`. Java 5 đã đưa vào **wildcard** để có thể viết API nhận nhiều kiểu collection liên quan mà vẫn bảo đảm an toàn kiểu. Các quy tắc này vẫn được sử dụng trong Java hiện đại, đặc biệt ở `List`, `Collection`, `Comparator` và các API generic.

Ví dụ:

```java
List<Integer> integers = new ArrayList<>();
List<Number> numbers = new ArrayList<>();

// numbers = integers; // Lỗi biên dịch: List<Integer> không là List<Number>.

List<? extends Number> readable = integers; // Hợp lệ.
List<? super Integer> writable = numbers;    // Hợp lệ.
List<?> unknown = integers;                  // Hợp lệ.
```

Ba cách viết `?`, `? extends T` và `? super T` **không cho cùng quyền đọc và thêm phần tử**. Muốn hiểu chính xác, hãy luôn hỏi:

1. **Trình biên dịch biết chắc phần tử đọc ra có kiểu tối thiểu nào?**
2. **Trình biên dịch có thể bảo đảm giá trị muốn thêm phù hợp với mọi kiểu thực tế mà wildcard cho phép hay không?**

> Trong bài này, “đọc” chủ yếu nghĩa là gọi `get(...)` hoặc duyệt collection rồi gán giá trị cho một biến có kiểu xác định; “thêm” nghĩa là gọi `add(...)` với một phần tử. Các thao tác xóa, thay thế bằng `null`, sao chép và vấn đề collection có thể chỉnh sửa hay không sẽ được phân biệt riêng.

## 2. Bảng quy tắc cốt lõi

| Kiểu biến | Có thể đọc từng phần tử dưới kiểu nào? | Có thể `add` giá trị không phải `null` nào? | `add(null)` có hợp lệ về kiểu? |
| --- | --- | --- | --- |
| `List<Number>` | `Number` | `Number` hoặc kiểu con, như `Integer`, `Double` | Có |
| `List<? extends Number>` | `Number` | **Không có kiểu nào được bảo đảm an toàn** | Có |
| `List<? super Number>` | `Object` | `Number` hoặc kiểu con, như `Integer`, `Double` | Có |
| `List<?>` | `Object` | **Không có kiểu nào được bảo đảm an toàn** | Có |
| `List<Object>` | `Object` | Bất kỳ giá trị có kiểu tham chiếu nào | Có |

Quy tắc dễ nhớ: **PECS — Producer Extends, Consumer Super**.

- `? extends T`: collection thường được dùng làm **nguồn cung cấp** (*producer*) giá trị đọc dưới kiểu `T`.
- `? super T`: collection thường được dùng làm **đích nhận** (*consumer*) giá trị kiểu `T` hoặc kiểu con của `T`.
- `?`: collection có kiểu phần tử **chưa biết**; đọc được dưới kiểu `Object` nhưng không thể thêm giá trị khác `null` một cách an toàn.

Đây là quy tắc **an toàn kiểu lúc biên dịch**. Nó không nói rằng một đối tượng collection thực tế chắc chắn hỗ trợ thao tác thay đổi dữ liệu. Chẳng hạn `List.of(...)` hoặc `Collections.unmodifiableList(...)` không cho phép thêm phần tử dù lời gọi `add(...)` hợp lệ về mặt kiểu.

## 3. Vì sao `List<Integer>` không phải `List<Number>`?

Giả sử Java cho phép gán như sau:

```java
List<Integer> integers = new ArrayList<>();

// Giả sử phép gán này hợp lệ (thực tế Java sẽ từ chối):
// List<Number> numbers = integers;
// numbers.add(3.14); // Nếu được phép, sẽ đưa Double vào List<Integer>.
```

Khi đó danh sách `Integer` sẽ chứa một `Double`, phá vỡ hợp đồng kiểu. Vì vậy, Java giữ riêng các kiểu `List<Integer>` và `List<Number>`, rồi cung cấp wildcard để diễn đạt những quyền sử dụng có thể bảo đảm an toàn.

Đừng nhầm việc **đưa phần tử con vào danh sách cha** với **gán cả danh sách kiểu con cho danh sách kiểu cha**:

```java
List<Number> values = new ArrayList<>();
values.add(Integer.valueOf(10)); // Hợp lệ: Integer là Number.
values.add(Double.valueOf(2.5)); // Hợp lệ: Double là Number.

// List<Number> wrong = new ArrayList<Integer>(); // Không hợp lệ.
```

## 4. Wildcard không giới hạn: `List<?>`

`List<?>` diễn đạt “một danh sách có kiểu phần tử cụ thể nào đó, nhưng hiện tại ta không biết kiểu đó là gì”. Nó có thể tham chiếu tới `List<String>`, `List<Integer>`, `List<Person>` và nhiều kiểu khác:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Bình"));
List<Integer> ids = new ArrayList<>(Arrays.asList(10, 20));

List<?> first = names;
List<?> second = ids;
```

### 4.1. Đọc từ `List<?>`

```java
Object item = first.get(0); // Hợp lệ: chỉ chắc chắn là Object.
System.out.println(item);   // An

// String text = first.get(0);
// Lỗi biên dịch: phần tử được biết dưới kiểu Object, không phải String.
```

Mặc dù tại thời điểm chạy `first` đang tham chiếu đến một `List<String>`, **kiểu khai báo** `List<?>` không cho phép trình biên dịch khẳng định phần tử đọc ra là `String`. Mọi kiểu tham chiếu đều là kiểu con của `Object`, nên đọc dưới kiểu `Object` là an toàn.

Đọc để xử lý các đặc tính không phụ thuộc loại phần tử cũng hợp lý:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

### 4.2. Thêm vào `List<?>`

```java
// first.add("Mai");               // Lỗi biên dịch.
// first.add(Integer.valueOf(1));  // Lỗi biên dịch.
// first.add(new Object());        // Lỗi biên dịch.

first.add(null); // Hợp lệ về kiểu; chỉ chạy được nếu list thực sự hỗ trợ add.
```

Vì `?` có thể đại diện cho `String`, `Integer` hoặc bất kỳ kiểu tham chiếu nào, không có giá trị không phải `null` nào được bảo đảm phù hợp với tất cả. `null` tương thích với mọi kiểu tham chiếu nên được chấp nhận về mặt kiểm tra kiểu.

**Không nên dùng `List<?>` như một đích để tích lũy phần tử.** Hãy khai báo kiểu phần tử cụ thể hoặc một phương thức generic có tham số kiểu khi cần thêm giá trị.

### 4.3. `List<?>` không có nghĩa là bất biến

“Không thể thêm phần tử khác `null`” **khác** “collection là read-only”. Các thao tác không đòi hỏi biết kiểu của phần tử vẫn có thể biên dịch:

```java
List<?> editable = new ArrayList<>(Arrays.asList("A", "B"));

int size = editable.size();
boolean hasA = editable.contains("A");
Object removed = editable.remove(0);
editable.clear();
editable.add(null);
```

`remove`, `clear` và một số thao tác khác có thể thay đổi collection. Nếu đối tượng đích không hỗ trợ thao tác, nó có thể ném `UnsupportedOperationException` lúc chạy. **Quyền của kiểu generic** và **khả năng chỉnh sửa của đối tượng collection** là hai vấn đề khác nhau.

## 5. Wildcard giới hạn trên: `List<? extends T>`

`List<? extends Number>` nghĩa là một danh sách có kiểu phần tử **nào đó thuộc `Number` hoặc một kiểu con của `Number`**. Trình biên dịch không biết đó chính xác là `Number`, `Integer`, `Double` hay một lớp con khác.

```java
List<Integer> ids = new ArrayList<>(Arrays.asList(1, 2, 3));
List<Double> prices = new ArrayList<>(Arrays.asList(1.5, 2.75));

List<? extends Number> source = ids;
source = prices; // Cả hai cách gán đều hợp lệ.
```

### 5.1. Đọc dưới kiểu giới hạn trên

```java
Number n = source.get(0);   // Hợp lệ.
Object value = source.get(0); // Cũng hợp lệ.
double amount = source.get(0).doubleValue();

// Integer onlyInteger = source.get(0); // Lỗi biên dịch.
```

Mọi phần tử của bất kỳ danh sách `? extends Number` đều có thể xem là `Number` khi đọc. Vì vậy, có thể gọi các phương thức của `Number`, như `doubleValue()`. Tuy nhiên, không thể khẳng định đó là `Integer`; trong ví dụ trên, `source` cuối cùng đang trỏ tới một danh sách `Double`.

Ví dụ tổng quát:

```java
static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

double a = sum(Arrays.asList(1, 2, 3));   // 6.0
double b = sum(Arrays.asList(1.5, 2.5)); // 4.0
```

`sum` nhận được cả danh sách `Integer` và `Double` mà không cần ép kiểu.

### 5.2. Vì sao không thể thêm `Number` hay `Integer`?

```java
List<? extends Number> values = new ArrayList<Integer>();

// values.add(Integer.valueOf(5)); // Lỗi biên dịch.
// values.add(Double.valueOf(5.5)); // Lỗi biên dịch.
// values.add((Number) 5);          // Lỗi biên dịch.

values.add(null); // Hợp lệ về kiểu nếu đối tượng hỗ trợ add.
```

Trình biên dịch chỉ biết kiểu phần tử là **một kiểu cụ thể chưa biết** nằm dưới `Number`. Nếu danh sách thực sự là `List<Integer>`, thêm `Double` sẽ sai. Nếu nó là `List<Double>`, thêm `Integer` cũng sai. Ngay cả giá trị có kiểu `Number` cũng không chắc phù hợp với kiểu con thực tế đó.

Điều cấm này xuất phát từ **ẩn đi kiểu phần tử thực tế**, không phải vì `Number` không thể chứa kiểu con.

### 5.3. Giới hạn trên có thể là interface

```java
static void printLengths(List<? extends CharSequence> values) {
    for (CharSequence value : values) {
        System.out.println(value.length());
    }
}

printLengths(Arrays.asList("Java", "Generics"));
```

`CharSequence` là interface. Từ khóa `extends` trong wildcard có thể dùng với cả lớp và interface; khi đọc, ta được bảo đảm các thao tác khai báo trong `CharSequence`.

## 6. Wildcard giới hạn dưới: `List<? super T>`

`List<? super Number>` nghĩa là danh sách có kiểu phần tử **nào đó là `Number` hoặc kiểu cha của `Number`**. Chẳng hạn:

```java
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

List<? super Number> target = numbers;
target = objects; // Hợp lệ: Object là kiểu cha của Number.
```

### 6.1. Thêm giá trị kiểu `T` hoặc kiểu con của `T`

```java
List<? super Number> destination = new ArrayList<Object>();

destination.add(Integer.valueOf(10)); // Hợp lệ.
destination.add(Double.valueOf(2.5)); // Hợp lệ.
Number score = Integer.valueOf(7);
destination.add(score);              // Hợp lệ: biến có kiểu Number.
destination.add(null);               // Hợp lệ về kiểu.

// destination.add("text");           // Lỗi: String không phải Number.
```

Khi đích thực tế là `List<Number>` hoặc `List<Object>`, giá trị `Number` và mọi kiểu con của nó đều phù hợp. Vì vậy `? super Number` an toàn cho việc **nhận** những giá trị ấy.

Với `List<? super Integer>`, ta có thể thêm `Integer`; kiểu thực tế của danh sách có thể là `List<Integer>`, `List<Number>` hoặc `List<Object>`:

```java
List<? super Integer> integerSink = new ArrayList<Number>();
integerSink.add(42); // int được boxing thành Integer.

// integerSink.add(3.14); // Lỗi: Double không là Integer.
```

### 6.2. Vì sao chỉ đọc chắc chắn được `Object`?

```java
Object value = destination.get(0); // Hợp lệ.

// Number number = destination.get(0); // Lỗi biên dịch.
// Integer integer = destination.get(0); // Lỗi biên dịch.
```

`? super Number` có thể đại diện cho `Object`. Danh sách `Object` được phép chứa các giá trị khác `Number` từ trước; do đó, đọc ra rồi gán thẳng cho `Number` không an toàn.

Đặc biệt, **giới hạn dưới không bảo đảm kiểu đọc là giới hạn dưới**. Đây là điểm dễ nhầm nhất khi mới học wildcard: `? super Number` cho phép **thêm Number**, nhưng không bảo đảm **đọc Number**.

Ví dụ minh họa dữ liệu có sẵn:

```java
List<Object> mixed = new ArrayList<>();
mixed.add("đã có từ trước");
List<? super Number> sink = mixed;

sink.add(10);
Object first = sink.get(0); // Thực tế là String, nên chỉ đọc chắc chắn Object.
```

## 7. So sánh trực diện cùng một giá trị

Giả sử có:

```java
List<Integer> integers = new ArrayList<>(Arrays.asList(10, 20));
List<Number> numbers = new ArrayList<>(Arrays.asList(1.5, 2.5));
List<Object> objects = new ArrayList<>(Arrays.asList("hi", true));
```

Những dòng dưới đây hợp lệ:

```java
List<?> any = integers;
Object a = any.get(0);

List<? extends Number> source = integers;
Number b = source.get(0);

List<? super Integer> destination = numbers;
destination.add(99);
Object c = destination.get(0);

List<? super Number> broadDestination = objects;
broadDestination.add(3.14);
Object d = broadDestination.get(0);
```

Những dòng sau bị từ chối ngay khi biên dịch:

```java
// any.add(99);                   // Không biết kiểu phần tử của List<?>.
// source.add(99);                // Không biết kiểu con cụ thể của Number.
// Integer x = source.get(0);     // Chỉ biết chắc Number.
// Number y = destination.get(0); // Chỉ biết chắc Object.
// destination.add(3.14);         // Double không tương thích với Integer.
// List<Number> bad = integers;   // Generic bất biến.
```

Một cách tự kiểm tra là tưởng tượng **mọi kiểu thực tế có thể đứng sau wildcard**. Nếu một thao tác đúng cho tất cả các kiểu đó, trình biên dịch có cơ sở chấp nhận.

## 8. Quy tắc PECS trong thiết kế API

Giả sử cần chuyển một loạt giá trị từ nguồn sang đích. Nguồn chỉ được đọc; đích nhận phần tử mới:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.List;

public class CopyIntoDemo {
    static <T> void appendAll(
            Collection<? super T> destination,
            Collection<? extends T> source) {
        destination.addAll(source);
    }

    public static void main(String[] args) {
        List<Integer> ids = Arrays.asList(1, 2, 3);
        List<Number> values = new ArrayList<>();

        appendAll(values, ids);
        System.out.println(values); // [1, 2, 3]
    }
}
```

Phân tích:

- `Collection<? extends T> source`: lấy ra phần tử như `T`; nguồn có thể là `Collection<Integer>` khi `T` phù hợp với `Integer` hoặc một kiểu cha thích hợp.
- `Collection<? super T> destination`: có thể đưa giá trị `T` vào đích; đích có thể là `Collection<Number>` hoặc `Collection<Object>` khi phù hợp.
- Trình biên dịch kết hợp hai ràng buộc để suy luận `T` cho lời gọi `appendAll(values, ids)`.

Đây là ví dụ trực tiếp của **Producer Extends, Consumer Super**. Có thể thay `Collection` bằng `List` khi cần thao tác theo chỉ số, nhưng nên dùng interface trừu tượng nhất đủ đáp ứng chức năng của phương thức.

### 8.1. API chuẩn áp dụng cùng nguyên tắc

`Collections.copy` có chữ ký tương đương:

```java
public static <T> void copy(
        List<? super T> dest,
        List<? extends T> src)
```

Ví dụ:

```java
List<Integer> source = Arrays.asList(7, 8);
List<Number> destination = new ArrayList<>(Arrays.asList(0, 0, 0));

Collections.copy(destination, source);
System.out.println(destination); // [7, 8, 0]
```

Khác với `appendAll` ở trên, `Collections.copy` **ghi đè các vị trí hiện có** của danh sách đích; đích phải có ít nhất số phần tử bằng danh sách nguồn, nếu không sẽ xảy ra `IndexOutOfBoundsException`. Kiểu generic bảo đảm tính tương thích của phần tử, nhưng không tự bảo đảm điều kiện kích thước và khả năng chỉnh sửa của danh sách.

`Collection.addAll` trong Java hiện đại cũng sử dụng wildcard giới hạn trên (`Collection<? extends E>`) cho các phần tử nhập vào. Nhờ đó, một danh sách `Number` có thể nhận tất cả phần tử từ `Collection<Integer>`.

### 8.2. Nếu vừa đọc vừa thêm thì sao?

Khi phương thức phải đọc **và** ghi giá trị cùng một kiểu xác định, hãy cân nhắc khai báo một **tham số kiểu đặt tên**:

```java
static <T> void duplicateFirst(List<T> items) {
    if (!items.isEmpty()) {
        items.add(items.get(0));
    }
}

List<String> words = new ArrayList<>(Arrays.asList("A", "B"));
duplicateFirst(words);
System.out.println(words); // [A, B, A]
```

`T` ràng buộc kiểu phần tử được đọc và thêm vào **cùng một kiểu**. Wildcard phù hợp khi giao diện chỉ cần một chiều đọc/ghi; tham số kiểu thường phù hợp hơn khi API cần liên kết nhiều vị trí hoặc chiều thao tác bằng một quan hệ kiểu.

## 9. Ngoại lệ quan trọng: `null`, xóa và thay phần tử

Nói “`? extends T` chỉ đọc” là một **quy tắc ghi nhớ**, không phải một lệnh cấm mọi phương thức có thể thay đổi collection. Những ví dụ sau đều hợp lệ về kiểu:

```java
List<? extends Number> upper =
        new ArrayList<Integer>(Arrays.asList(1, 2));
List<?> unknown = new ArrayList<String>(Arrays.asList("A", "B"));

upper.add(null);   // Hợp lệ về kiểu.
upper.set(0, null); // Hợp lệ về kiểu.
upper.remove(1);   // Hợp lệ về kiểu.

unknown.add(null);   // Hợp lệ về kiểu.
unknown.set(0, null); // Hợp lệ về kiểu.
unknown.clear();      // Hợp lệ về kiểu.
```

**Giải thích:**

- `null` tương thích với mọi kiểu tham chiếu, kể cả kiểu phần tử bị ẩn sau wildcard.
- `remove(int)` và `clear()` không đưa một phần tử sai kiểu mới vào collection nên không cần biết kiểu phần tử.
- `set(index, null)` cũng không đưa vào một giá trị có kiểu không tương thích.
- Nếu collection không thể chỉnh sửa, các thao tác vẫn có thể ném `UnsupportedOperationException` khi chạy.

Không nên thêm `null` chỉ vì trình biên dịch cho phép: nhiều API hiện đại như `List.of(...)` không chấp nhận `null`, và `null` có thể gây lỗi về sau. Các ví dụ trên phục vụ việc giải thích ranh giới **kiểm tra kiểu**, không phải khuyến nghị thiết kế dữ liệu.

## 10. Wildcard capture: vì sao đôi khi đọc và ghi cùng kiểu vẫn cần trợ giúp?

Giả sử ta muốn ghi lại phần tử đầu tiên vào đúng vị trí của nó. Với một `List<?>`:

```java
static void attempt(List<?> items) {
    if (!items.isEmpty()) {
        // items.set(0, items.get(0)); // Lỗi biên dịch.
    }
}
```

Ở lời gọi `get`, giá trị đọc ra được nhìn như `Object` trong mã nguồn, còn `set` cần đúng kiểu phần tử **chưa biết** của list. Trình biên dịch không thể chấp nhận một `Object` tùy ý làm phần tử đầu vào.

Ta có thể dùng **capture helper**: một phương thức generic riêng đặt tên kiểu phần tử của chính danh sách đó.

```java
static void replaceFirstWithItself(List<?> items) {
    replaceFirstWithItselfCaptured(items);
}

private static <T> void replaceFirstWithItselfCaptured(List<T> items) {
    if (!items.isEmpty()) {
        items.set(0, items.get(0)); // Cùng một T.
    }
}

List<String> names = new ArrayList<>(Arrays.asList("An", "Bình"));
replaceFirstWithItself(names);
```

Trình biên dịch có thể *capture* kiểu ẩn sau `?` khi suy luận lời gọi `replaceFirstWithItselfCaptured(...)`. Bên trong helper, `get` và `set` dùng cùng tham số kiểu `T`, nên phép ghi là an toàn.

Điểm cần nhớ:

- Wildcard **không làm mất** kiểu phần tử thực tế; nó giới hạn những gì mã đang giữ tham chiếu được phép giả định.
- Phương thức generic đặt tên kiểu ẩn để biểu diễn mối liên hệ giữa các thao tác trong cùng một lời gọi.
- Capture helper chỉ giải quyết ràng buộc kiểu, không tự biến danh sách không thể chỉnh sửa thành danh sách có thể chỉnh sửa.

Trong thư viện chuẩn, `Collections.swap(List<?>, int, int)` cũng hỗ trợ hoán đổi hai phần tử của danh sách với kiểu phần tử bất kỳ, minh họa rằng một thao tác an toàn trên cùng danh sách không nhất thiết phải bị loại chỉ vì API nhận `List<?>`.

## 11. Tính an toàn kiểu khác tính bất biến của đối tượng

Java phân biệt **kiểu của tham chiếu** với **khả năng chỉnh sửa thực sự của đối tượng**.

```java
List<? super Number> editable = new ArrayList<Number>();
editable.add(10); // Biên dịch và chạy được.

List<? super Number> immutable = List.<Number>of(1, 2);
// immutable.add(3); // Biên dịch được, nhưng nếu chạy sẽ ném
// UnsupportedOperationException.
```

`List.of` có từ Java 9, trả về danh sách không thể chỉnh sửa. Việc ghi `List<? super Number>` chỉ nói rằng **nếu** thao tác thêm được thực hiện thì giá trị `Number` tương thích với kiểu phần tử, chứ không nói đối tượng hỗ trợ `add`.

Ngược lại, biến kiểu `List<? extends Number>` có thể đang trỏ tới một `ArrayList<Integer>` hoàn toàn có thể chỉnh sửa. Hạn chế thêm `Integer` qua biến đó vẫn tồn tại vì **trình biên dịch không được phép giả định kiểu phần tử ẩn là `Integer`**.

| Khía cạnh | Cơ chế chi phối | Ví dụ |
| --- | --- | --- |
| Có được phép truyền giá trị vào `add` hay không? | Kiểu tĩnh và quy tắc generic | `List<? extends Number>` cấm thêm `Integer`. |
| Lời gọi `add` có chạy thành công hay không? | Hợp đồng và trạng thái đối tượng runtime | `List.of(...)` không hỗ trợ `add` dù biến có kiểu `List<Number>`. |
| Có thể đọc phần tử là `Number` hay không? | Kiểu tĩnh và giới hạn wildcard | `List<? super Number>` chỉ bảo đảm `Object`. |
| Có phần tử `null` hay không? | Hợp đồng collection và dữ liệu thực tế | `ArrayList` có thể chứa `null`; `List.of` không. |

## 12. Vì sao không dùng raw type hoặc ép kiểu để “vượt” wildcard?

`List<?>` là một kiểu tham số hóa có kiểm tra kiểu. **Raw type** `List` là kiểu bỏ qua thông tin tham số generic nhằm hỗ trợ tương thích với mã cũ. Dùng raw type hoặc ép kiểu không được kiểm tra có thể làm mất khả năng phát hiện lỗi lúc biên dịch.

```java
List<String> words = new ArrayList<>();
words.add("Java");

// List raw = words;
// raw.add(123); // Có thể biên dịch kèm cảnh báo unchecked.
// String word = words.get(1); // Sau đó có thể gây ClassCastException.
```

Không nên xử lý lỗi kiểu như `source.add(...)` trên `List<? extends Number>` bằng cách ép sang raw `List`. Nếu cần ghi vào collection, hãy xem lại **hợp đồng API**: dùng `List<Number>` nếu thật sự có danh sách `Number`, `List<? super Number>` nếu muốn nhận mọi `Number`, hoặc thêm thao tác thông qua một phương thức generic thích hợp.

## 13. Ví dụ hoàn chỉnh có thể biên dịch và chạy

Chương trình dưới đây tập hợp ba loại wildcard trong một bài toán thu thập điểm số. Chạy được trên Java 8+ và chỉ dùng các API generic vẫn thông dụng hiện nay:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class WildcardReadWriteDemo {
    // Nguồn: chỉ cần lấy Number ra để tính toán.
    static double average(List<? extends Number> scores) {
        if (scores.isEmpty()) {
            throw new IllegalArgumentException("Danh sách điểm trống");
        }
        double sum = 0;
        for (Number score : scores) {
            sum += score.doubleValue();
        }
        return sum / scores.size();
    }

    // Đích: cần thêm các giá trị Number vào nơi nhận.
    static void addSamples(List<? super Number> output) {
        output.add(8);    // Integer, boxing từ int.
        output.add(9.5);  // Double, boxing từ double.
    }

    // Không cần biết kiểu phần tử: chỉ thống kê và hiển thị.
    static void printSummary(List<?> values) {
        System.out.println("Số phần tử: " + values.size());
        for (Object value : values) {
            System.out.println("  " + value);
        }
    }

    public static void main(String[] args) {
        List<Integer> classA = Arrays.asList(7, 8, 9);
        List<Double> classB = Arrays.asList(7.5, 8.0, 9.5);

        System.out.println(average(classA)); // 8.0
        System.out.println(average(classB)); // 8.333333333333334

        List<Number> stored = new ArrayList<>();
        addSamples(stored);
        printSummary(stored);

        // Hai cách dùng wildcard trên cùng một List<Integer>.
        List<? extends Number> reader = classA;
        Number first = reader.get(0);
        // reader.add(10); // Lỗi biên dịch.

        List<? super Integer> writer = new ArrayList<Number>();
        writer.add(10); // Hợp lệ.
        Object saved = writer.get(0); // Chỉ đảm bảo Object.

        System.out.println("Đọc: " + first + ", lưu: " + saved);
    }
}
```

Đoạn mã dùng `Arrays.asList` và `ArrayList` đều là những API Java còn được sử dụng. `Arrays.asList` trả về danh sách có kích thước cố định nên không hỗ trợ thay đổi số phần tử qua `add` hay `remove`; chương trình chỉ đọc từ danh sách nguồn nên không gặp vấn đề đó.

Lưu tệp `WildcardReadWriteDemo.java` rồi chạy:

```bash
javac WildcardReadWriteDemo.java
java WildcardReadWriteDemo
```

Kết quả tương ứng:

```text
8.0
8.333333333333334
Số phần tử: 2
  8
  9.5
Đọc: 7, lưu: 10
```

### Cách sửa chữ ký một API khi nhu cầu thay đổi

Ban đầu, hàm chỉ dùng để in thông tin:

```java
static void print(List<?> data) {
    for (Object item : data) {
        System.out.println(item);
    }
}
```

Khi nhu cầu thay đổi thành “thêm điểm số số học vào danh sách”, chữ ký thích hợp là:

```java
static void addScore(List<? super Number> data, Number score) {
    data.add(score);
}
```

Khi chỉ cần tổng hợp điểm số bất kể đầu vào là `Integer` hay `Double`:

```java
static double sumScores(List<? extends Number> data) {
    double sum = 0;
    for (Number item : data) {
        sum += item.doubleValue();
    }
    return sum;
}
```

Chọn wildcard theo **vai trò của collection trong phương thức**, thay vì dựa vào việc hiện tại đang truyền danh sách nào.

## 14. Lỗi thường gặp và cách khắc phục

| Lỗi hoặc nhầm lẫn | Nguyên nhân | Hướng sửa |
| --- | --- | --- |
| `List<? extends Number> src; src.add(1);` | Kiểu phần tử thực tế có thể là `Double` hoặc một kiểu con khác. | Chỉ đọc dưới kiểu `Number`; chuyển mục đích ghi sang `List<Number>` hoặc `List<? super Number>`. |
| `Number x = list.get(0);` với `List<? super Number>` | Đối tượng đích có thể là `List<Object>` và chứa giá trị bất kỳ. | Đọc dưới kiểu `Object`; xác thực kiểu thực tế nếu cần. |
| `list.add("A")` với `List<?>` | Wildcard không cho biết kiểu phần tử thực tế. | Đặt tên tham số kiểu `<T>` nếu thao tác cần liên kết các giá trị cùng kiểu. |
| Dùng `List<Object>` để nhận `List<String>` | `List<String>` không phải subtype của `List<Object>`. | Dùng `List<?>` nếu chỉ cần thao tác độc lập kiểu phần tử. |
| Nghĩ `List<? extends T>` hoàn toàn không thể thay đổi | Các thao tác như xóa phần tử, `clear`, `add(null)` có thể hợp lệ về kiểu. | Phân biệt quyền kiểm tra kiểu với hợp đồng thay đổi collection. |
| Thấy `add` biên dịch rồi cho rằng luôn chạy thành công | Collection có thể không hỗ trợ `add`. | Kiểm tra hợp đồng của implementation; sử dụng collection có thể thay đổi khi cần. |
| Ép kiểu sang raw `List` để gọi `add` | Mất an toàn kiểu, có thể gây lỗi runtime. | Định nghĩa đúng chiều dữ liệu với `extends`/`super` hoặc dùng generic helper. |
| Dùng `? extends T` vì thấy class có `extends` | Wildcard diễn đạt quan hệ *đầu vào* của API, không phải khai báo kế thừa lớp. | Xác định method cần đọc hay thêm phần tử. |

## 15. Tự luyện tập

**Bài 1 — Xác định kiểu đọc và quyền thêm.** Với mỗi biến sau, hãy cho biết kiểu an toàn nhất có thể đọc dưới dạng gán thẳng và liệu `add(1)` có hợp lệ không:

```java
List<?> a = new ArrayList<Integer>();
List<? extends Number> b = new ArrayList<Integer>();
List<? super Number> c = new ArrayList<Object>();
List<Number> d = new ArrayList<Number>();
```

**Đáp án:** `a` đọc `Object`, không thêm `1`; `b` đọc `Number`, không thêm `1`; `c` đọc `Object`, thêm `1` được; `d` đọc `Number` và thêm `1` được. `1` là `int` nhưng có thể boxing thành `Integer`.

**Bài 2 — Sửa chữ ký.** Một phương thức cần nhận `List<Integer>` hoặc `List<Double>` để tính tổng bằng `doubleValue()`. Chữ ký nào hợp lý?

```java
static double sum(List<? extends Number> source)
```

Hướng giải: nguồn chỉ cung cấp `Number` để đọc, nên `? extends Number` phù hợp. Không cần gán nó thành `List<Number>`.

**Bài 3 — Thiết kế một điểm nhận dữ liệu.** Muốn phương thức thêm cả `Integer` và `Double` vào đích là `List<Number>` hoặc `List<Object>`, hãy chọn:

```java
static void fill(List<? super Number> target) {
    target.add(10);
    target.add(2.5);
}
```

**Bài 4 — Phân biệt lỗi kiểu với lỗi runtime.** Vì sao `List<? super Number> list = List.<Number>of(1); list.add(2);` vẫn biên dịch nhưng ném ngoại lệ lúc chạy?

**Đáp án:** Wildcard cho phép thêm `Number` về mặt kiểu; tuy nhiên đối tượng `List.of` không hỗ trợ thay đổi danh sách.

## Ghi nhớ

1. **`List<?>`:** đọc phần tử dưới kiểu `Object`; không thêm được giá trị khác `null` một cách an toàn.
2. **`List<? extends T>`:** đọc phần tử dưới kiểu `T`; không thêm được giá trị khác `null` một cách an toàn.
3. **`List<? super T>`:** thêm được giá trị kiểu `T` và các kiểu con; khi đọc chỉ chắc chắn được `Object`.
4. **`List<T>`:** vừa đọc ra `T`, vừa thêm `T` và các kiểu con của `T`, khi ta biết rõ tham số kiểu `T` trong hợp đồng.
5. **PECS:** nguồn cung cấp dữ liệu → `extends`; nơi nhận dữ liệu → `super`. Nếu vừa đọc vừa ghi cùng một kiểu, cân nhắc tham số kiểu đặt tên như `<T>`.
6. **Wildcard là kiểm tra kiểu lúc biên dịch**; `null` và các thao tác xóa là những ngoại lệ cần hiểu đúng. Collection có thể chỉnh sửa hay không là hợp đồng runtime độc lập.

### Tài liệu tham khảo

- [Java Language Specification — Wildcards (mục 4.5.1)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1)
- [Java Language Specification — Capture Conversion (mục 5.1.10)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10)
- [Oracle Java Tutorials — Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/wildcards.html)
- [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html)
- [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html)
- [Oracle Java Tutorials — Wildcard Capture and Helper Methods](https://docs.oracle.com/javase/tutorial/java/generics/capture.html)
