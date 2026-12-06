# Tự xây dựng lớp có thể duyệt bằng for-each

## Mục tiêu học tập

**Vòng lặp for-each** (*enhanced for*) được đưa vào từ Java 5 và vẫn được dùng thường xuyên trong Java hiện đại. Ngoài việc duyệt mảng và các collection chuẩn, bạn có thể thiết kế **lớp của chính mình** để sử dụng trong cú pháp này bằng cách triển khai `Iterable<T>`.

Sau bài này, bạn có thể:

1. Giải thích quan hệ giữa `Iterable<T>`, `Iterator<T>` và vòng lặp `for (T item : source)`.
2. Tự tạo một lớp sinh dãy số theo yêu cầu bằng cách triển khai `Iterable<Integer>` và `Iterator<Integer>`.
3. Thiết kế container generic `Catalog<E>` có thể duyệt bằng cách **ủy quyền** cho iterator của collection nội bộ.
4. Xử lý đúng `hasNext()`, `next()`, `NoSuchElementException`, quy tắc tạo iterator mới và phương thức `remove()` tùy chọn.
5. Phân biệt **duyệt phần tử** với **sửa collection**, tránh các lỗi liên quan tới thay đổi dữ liệu trong lúc duyệt và chia sẻ iterator.
6. Chọn giữa for-each, `Iterator` thủ công, `Iterable.forEach` và Stream API theo nhu cầu thực tế, đồng thời hiểu giới hạn về hiệu năng và an toàn luồng.

**Phạm vi module:** Đây là chủ đề thuộc chương **Vòng lặp for-each** của `JAVA_VERSION_JAVA5`. Bài dùng những cơ chế Java 5 vẫn có giá trị hiện nay: generics, `Iterable<T>`, enhanced for và autoboxing. Các API bổ sung trong Java 8/10 được ghi rõ khi xuất hiện; không giới thiệu các kỹ thuật đã lỗi thời.

## 1. Điều kiện để một đối tượng dùng được trong for-each

Vòng lặp:

```java
for (String name : names) {
    System.out.println(name);
}
```

sử dụng được khi biểu thức `names` có kiểu phù hợp với một trong hai nhóm:

- **Mảng** như `String[]`, `int[]`; Java duyệt các phần tử dựa trên chỉ số của mảng.
- Một kiểu **triển khai `java.lang.Iterable`**, thường viết `Iterable<T>`; Java lấy một `Iterator<T>` rồi lần lượt hỏi còn phần tử và nhận phần tử tiếp theo.

Không bắt buộc phải kế thừa `Collection` hay `List` để dùng for-each. Một lớp chỉ cần triển khai đúng giao diện `Iterable<T>` là có thể duyệt:

```java
public final class Names implements Iterable<String> {
    @Override
    public java.util.Iterator<String> iterator() {
        // Trả về iterator có khả năng duyệt các String của Names.
        throw new UnsupportedOperationException("Chua cai dat");
    }
}
```

Đoạn trên chỉ là **khung chữ ký**, chưa sử dụng được trong thực tế vì `iterator()` đang ném ngoại lệ. Các mục tiếp theo sẽ triển khai hoàn chỉnh.

**Phân biệt dễ nhầm:** Một lớp tự định nghĩa phương thức tên `iterator()` nhưng **không triển khai `Iterable`** thì không tự nhiên trở thành đối tượng hợp lệ ở vị trí sau dấu `:` trong enhanced for. Hợp đồng kiểu mà cú pháp ngôn ngữ yêu cầu là mảng hoặc `Iterable`.

### Hai giao diện giữ hai trách nhiệm khác nhau

| Thành phần | Nhiệm vụ | Ví dụ phương thức |
| --- | --- | --- |
| `Iterable<T>` | Đại diện cho **nguồn có thể duyệt**; cung cấp iterator | `Iterator<T> iterator()` |
| `Iterator<T>` | Đại diện cho **một lượt duyệt có trạng thái** | `boolean hasNext()`, `T next()` |
| Enhanced for | Cú pháp sử dụng iterator do nguồn tạo ra | `for (T x : source) { ... }` |

Một `Iterable<T>` nên cho phép lấy được iterator mới cho mỗi lần cần duyệt nếu bản chất dữ liệu có thể duyệt nhiều lần. Iterator giữ vị trí hiện tại của **một lượt**; hai vòng lặp độc lập thường cần hai iterator độc lập.

## 2. Hợp đồng của `Iterator<T>`

Muốn tự cài đặt việc duyệt, trước hết phải hiểu hai phương thức cốt lõi:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    // Còn có remove() và các phương thức khác trong API hiện đại.
}
```

| Phương thức | Hợp đồng cần giữ |
| --- | --- |
| `hasNext()` | Trả `true` nếu một lần gọi `next()` tiếp theo có thể trả phần tử; `false` khi đã hết |
| `next()` | Trả phần tử tiếp theo **và tiến trạng thái duyệt**; khi hết, phải ném `NoSuchElementException` |
| `remove()` | Thao tác **tùy chọn** để xóa phần tử cuối vừa trả; nếu iterator không hỗ trợ thì ném `UnsupportedOperationException` |
| `forEachRemaining(...)` | Tiện ích từ **Java 8** để xử lý lần lượt các phần tử còn lại |

**Những quy tắc quan trọng khi tự viết:**

- `hasNext()` nên là thao tác chỉ quan sát, không tự ý bỏ qua phần tử. Gọi `hasNext()` hai lần liên tiếp không nên làm mất hai phần tử.
- `next()` cần thực hiện bước tiến **đúng một lần** sau khi xác định còn phần tử.
- Không dùng `null` làm dấu hiệu “hết dãy”. Một `Iterator<T>` có thể hợp lệ trả `null` như một phần tử; khi thực sự hết, `next()` phải ném `NoSuchElementException`.
- Một iterator đã đi đến cuối không tự động quay về đầu. Muốn duyệt lại, yêu cầu `Iterable.iterator()` tạo iterator khác.
- `remove()` không bắt buộc được hỗ trợ. Trong JDK hiện đại, phương thức mặc định của `Iterator` ném `UnsupportedOperationException`. Nếu không muốn cho phép xóa, có thể giữ mặc định này.
- Tránh dùng chung một instance iterator cho mọi lời gọi `iterator()` khi nguồn cần được duyệt lại hoặc duyệt lồng nhau.

Ví dụ lỗi thường gặp:

```java
// Sai về hợp đồng: hasNext() làm tăng vị trí.
@Override
public boolean hasNext() {
    return ++position < data.size();
}
```

Nếu client gọi `hasNext()` nhiều hơn một lần trước `next()`, một số phần tử có thể bị bỏ qua. Trong for-each, trình biên dịch sử dụng `hasNext()` và `next()` theo một quy trình cụ thể; hợp đồng iterator vẫn phải chính xác với **mọi caller**, không chỉ một vòng lặp mẫu.

## 3. Tự xây dựng nguồn dữ liệu: `IntRange implements Iterable<Integer>`

Một ví dụ thích hợp để học cách tự tạo iterator là dãy số nguyên **từ `startInclusive` (bao gồm) đến `endExclusive` (không bao gồm)**.

Ta muốn code phía người dùng trông tự nhiên:

```java
for (int number : new IntRange(2, 5)) {
    System.out.println(number);
}
```

Kết quả mong đợi là lần lượt `2`, `3`, `4`.

### 3.1. Cài đặt hoàn chỉnh

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntRange implements Iterable<Integer> {
    private final int startInclusive;
    private final int endExclusive;

    public IntRange(int startInclusive, int endExclusive) {
        if (endExclusive < startInclusive) {
            throw new IllegalArgumentException(
                    "endExclusive must be >= startInclusive");
        }
        this.startInclusive = startInclusive;
        this.endExclusive = endExclusive;
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            private int current = startInclusive;

            @Override
            public boolean hasNext() {
                return current < endExclusive;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return current++;
            }
        };
    }
}
```

Đặc điểm của lớp:

1. `IntRange` triển khai `Iterable<Integer>`, vì vậy biểu thức `new IntRange(2, 5)` đủ điều kiện đứng sau dấu `:` trong for-each.
2. `iterator()` trả **một `Iterator<Integer>` mới mỗi lần gọi**. Trường `current` nằm **trong iterator**, không nằm trong `IntRange`.
3. `hasNext()` chỉ so sánh `current < endExclusive`; gọi nhiều lần không làm thay đổi vị trí.
4. `next()` kiểm tra giới hạn trước, rồi trả `current++`. Giá trị `int` được **autoboxing** thành `Integer` theo kiểu trả về.
5. Khi hết dãy, `next()` ném `NoSuchElementException`, đúng hợp đồng `Iterator`.
6. `new IntRange(5, 5)` là dãy rỗng; vòng for-each không chạy lần nào.
7. Nếu `endExclusive < startInclusive`, constructor từ chối tham số không hợp lệ ngay khi khởi tạo.

Dùng `int` cho `current` an toàn với quy tắc *exclusive upper bound* trên kiểu `int`: giá trị lớn nhất có thể trả là `endExclusive - 1`, sau đó tăng đến `endExclusive` và dừng. Chẳng hạn với `endExclusive = Integer.MAX_VALUE`, phần tử cuối có thể trả là `Integer.MAX_VALUE - 1`, không cần tăng quá `Integer.MAX_VALUE`.

**Giới hạn API có chủ ý:** Lớp ở trên chỉ hỗ trợ dãy tăng từng đơn vị và không bao gồm cận trên. Nếu muốn hỗ trợ bước âm, bước tùy ý hoặc dãy chứa cả `Integer.MAX_VALUE`, cần thiết kế rõ điều kiện dừng và xử lý tràn số; không nên âm thầm mở rộng hợp đồng này.

### 3.2. Kiểm tra kết quả và trường hợp rỗng

```java
IntRange range = new IntRange(2, 5);

for (Integer number : range) {
    System.out.println(number);
}

for (Integer number : new IntRange(3, 3)) {
    System.out.println("Khong bao gio in: " + number);
}
```

Dãy có ba phần tử in `2`, `3`, `4`. Dãy rỗng không in gì.

Khi dùng `for (int number : range)`, Java **unboxing** `Integer` thành `int` trong mỗi lượt duyệt. Vì `IntRange` không sinh giá trị `null`, việc unboxing này an toàn. Với một `Iterable<Integer>` khác có thể trả `null`, vòng lặp `for (int number : iterable)` sẽ ném `NullPointerException` tại phần tử `null`.

### 3.3. Chứng minh mỗi lượt duyệt có trạng thái riêng

```java
IntRange range = new IntRange(1, 3);

for (int left : range) {
    for (int right : range) {
        System.out.println(left + ":" + right);
    }
}
```

Kết quả:

```text
1:1
1:2
2:1
2:2
```

Vòng lặp ngoài có iterator riêng. Mỗi lần vòng lặp trong bắt đầu, `range.iterator()` tạo **iterator mới**, nên nó luôn bắt đầu lại từ `1`.

Nếu lớp chỉ trả về **cùng một đối tượng iterator** ở mọi lần gọi, vòng lặp lồng nhau có thể tiêu thụ mất trạng thái của vòng lặp ngoài và tạo kết quả sai. Đây là lỗi thiết kế thường gặp khi lưu vị trí duyệt trực tiếp trong `Iterable`.

## 4. For-each sử dụng Iterator như thế nào?

Với kiểu `Iterable<Integer>`, mã:

```java
for (Integer number : range) {
    System.out.println(number);
}
```

về ý tưởng gần tương đương:

```java
Iterator<Integer> iterator = range.iterator();

while (iterator.hasNext()) {
    Integer number = iterator.next();
    System.out.println(number);
}
```

Đây là **mô hình đọc hiểu**, không phải cam kết về việc compiler sinh chính xác các biến và câu lệnh nguồn trên. Quy tắc ngôn ngữ được mô tả trong **JLS §14.14.2**.

Điểm cần nhớ:

- Biểu thức nguồn `range` được đánh giá cho vòng lặp; `iterator()` được gọi để lấy iterator cho lượt duyệt đó.
- Trước mỗi lần lấy phần tử, iterator được kiểm tra bằng `hasNext()`.
- Khi `hasNext()` trả `false`, vòng lặp dừng.
- Khi `next()` ném ngoại lệ, for-each **không tự động nuốt hoặc chuyển ngoại lệ thành kết thúc vòng lặp**.
- `break` thoát khỏi vòng lặp hiện tại; `continue` tiếp tục lượt kế tiếp.
- Vòng lặp for-each không tự quản lý việc đóng tài nguyên bên ngoài. Nếu nguồn dữ liệu có file/socket cần đóng, cần thiết kế cơ chế quản lý tài nguyên riêng (chẳng hạn `try-with-resources` ở phạm vi phù hợp).

### Một khác biệt cần phân biệt: duyệt mảng

```java
int[] values = {3, 5, 7};

for (int value : values) {
    System.out.println(value);
}
```

Mảng **không cần** triển khai `Iterable<int>` hay `Iterable<Integer>` để dùng enhanced for. Java xử lý mảng qua cơ chế chỉ số. `Iterable<int>` cũng **không hợp lệ** vì type argument của generics phải là kiểu tham chiếu.

Bởi vậy khi tạo lớp `IntRange implements Iterable<Integer>`, mỗi phần tử kiểu `int` được boxing thành `Integer` ở ngữ cảnh iterator. Nếu dữ liệu là luồng số nguyên khối lượng rất lớn và hiệu năng boxing quan trọng, các API chuyên biệt cho primitive như `IntStream` (Java 8+) có thể phù hợp hơn; nhưng `IntStream` không tự là `Iterable<Integer>`.

## 5. Cách thường dùng trong dự án: ủy quyền cho iterator của collection nội bộ

Không phải lớp nào cũng cần tự viết các bước `hasNext()` và `next()`. Nếu dữ liệu đang nằm trong `List<E>`, việc triển khai `Iterable<E>` có thể **ủy quyền** cho `List.iterator()`.

Ví dụ lớp `Catalog<E>` giữ một bản sao các phần tử đầu vào và chỉ công khai quyền duyệt:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class Catalog<E> implements Iterable<E> {
    private final List<E> elements;

    public Catalog(Collection<? extends E> source) {
        Objects.requireNonNull(source, "source");

        List<E> copy = new ArrayList<>(source);
        this.elements = Collections.unmodifiableList(copy);
    }

    public int size() {
        return elements.size();
    }

    @Override
    public Iterator<E> iterator() {
        return elements.iterator();
    }
}
```

Cách dùng:

```java
import java.util.Arrays;

Catalog<String> languages =
        new Catalog<>(Arrays.asList("Java", "Kotlin"));

for (String language : languages) {
    System.out.println(language);
}
```

Kết quả:

```text
Java
Kotlin
```

Giải thích thiết kế:

- `Catalog<E>` biểu diễn danh sách phần tử kiểu `E`; generic giữ **kiểm tra kiểu khi biên dịch**.
- Constructor nhận `Collection<? extends E>` để chấp nhận nguồn có phần tử `E` hoặc subtype của `E`. Đây là phía **producer** của quy tắc PECS.
- `new ArrayList<>(source)` tạo bản sao **cấu trúc danh sách**, tránh việc caller thêm/xóa phần tử ở collection nguồn làm thay đổi catalog.
- `Collections.unmodifiableList(copy)` ngăn thay đổi cấu trúc danh sách qua view mà catalog giữ và trả iterator. Iterator của view này không cho xóa phần tử bằng `remove()`.
- `iterator()` trả iterator của `elements`. Mỗi lời gọi lấy được iterator mới trên danh sách đã tạo.
- `Catalog` **không cần implements `Collection<E>`**: chỉ dùng `Iterable<E>` vì hợp đồng công khai của nó là cho phép duyệt, không phải cung cấp toàn bộ API collection.

**Lưu ý về bất biến:** Bản sao chỉ tách **cấu trúc danh sách**. Nếu phần tử `E` là đối tượng mutable, đối tượng đó có thể thay đổi qua các tham chiếu khác. Vì vậy catalog không mặc nhiên bất biến sâu.

**Lưu ý về phiên bản:** `Objects.requireNonNull` có từ Java 7; có thể thay bằng kiểm tra trực tiếp nếu dự án bị ràng buộc phiên bản thấp hơn. `Iterable<E>`, generics và enhanced for đã xuất hiện từ Java 5 và vẫn là cơ chế nền tảng hiện nay.

### Tại sao việc ủy quyền thường là lựa chọn phù hợp?

Một iterator của `ArrayList`/view chuẩn đã có hợp đồng duyệt được thư viện kiểm chứng rộng rãi. Ủy quyền giúp code ít hơn, đơn giản hơn và tránh lỗi lệch chỉ số hoặc sai `NoSuchElementException`. Chỉ tự viết `Iterator<T>` khi **cách sinh phần tử** hoặc **thứ tự duyệt** có quy tắc riêng như `IntRange`, cây dữ liệu, hoặc kết quả tính toán từng phần tử theo nhu cầu.

## 6. Lựa chọn giữa live iterator, unmodifiable view và snapshot

Một lớp chứa dữ liệu có thể thay đổi cần định nghĩa **điều gì xảy ra khi dữ liệu bị sửa trong lúc duyệt**. `Iterable<T>` tự nó **không bảo đảm** tính bất biến hoặc an toàn luồng.

Ba lựa chọn thường gặp:

| Chiến lược | Mã ý tưởng | Tính chất và hệ quả |
| --- | --- | --- |
| Iterator trực tiếp trên list mutable | `return items.iterator();` | Có thể cho phép `iterator.remove()` sửa dữ liệu nếu implementation hỗ trợ; phải quản lý quy tắc sửa |
| Iterator trên unmodifiable view | `return Collections.unmodifiableList(items).iterator();` | Ngăn sửa qua iterator này; nếu nơi khác vẫn sửa `items` thì nội dung đang duyệt vẫn có thể bị ảnh hưởng |
| Iterator trên bản sao | `return Collections.unmodifiableList(new ArrayList<>(items)).iterator();` | Mỗi lần gọi tạo snapshot cấu trúc mới; tốn thời gian/bộ nhớ O(n) cho bản sao, không sao chép sâu phần tử |

Trong `Catalog<E>` mục 5, bản sao được tạo **một lần ở constructor**; lớp không công khai phương thức thêm/xóa, nên có thể ủy quyền cho danh sách đã bảo vệ. Cách này tránh phải sao chép O(n) mỗi lần `iterator()`.

### 6.1. Thay đổi collection trong lúc duyệt

Giả sử đang dùng một `ArrayList` mutable:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<>(
        Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    // names.remove(name); // Không nên sửa cấu trúc danh sách theo cách này
    System.out.println(name);
}
```

Việc sửa cấu trúc danh sách trực tiếp trong quá trình duyệt có thể khiến iterator của `ArrayList` phát hiện thay đổi và ném `ConcurrentModificationException`. Đó là cơ chế **fail-fast theo best effort** của nhiều iterator collection chuẩn, **không phải** một bảo đảm phát hiện tất cả sửa đổi hoặc một cơ chế đồng bộ giữa các luồng.

Nếu thực sự cần xóa phần tử trong lúc duyệt, sử dụng API được thiết kế cho việc đó:

```java
Iterator<String> it = names.iterator();

while (it.hasNext()) {
    if (it.next().startsWith("B")) {
        it.remove(); // ArrayList iterator hỗ trợ remove()
    }
}
```

Hoặc dùng `removeIf` (Java 8+) khi điều kiện xóa có thể biểu diễn thành predicate:

```java
names.removeIf(name -> name.startsWith("B"));
```

Không nên gọi `remove()` nếu iterator đang duyệt view không cho sửa hoặc đã khai báo không hỗ trợ thao tác đó. Phương thức `remove()` trong interface `Iterator` là **tùy chọn**, còn mức độ hỗ trợ tùy implementation.

### 6.2. Bất biến có nghĩa gì với iterator?

Một đối tượng `Catalog<E>` như mục 5 bảo vệ cấu trúc danh sách, nhưng:

```java
StringBuilder text = new StringBuilder("A");
List<StringBuilder> source = new ArrayList<>();
source.add(text);

Catalog<StringBuilder> catalog = new Catalog<>(source);
text.append("B");

for (StringBuilder item : catalog) {
    System.out.println(item); // AB
}
```

Phần tử được chia sẻ tham chiếu, nên vẫn thay đổi được. Muốn bất biến sâu, cần sử dụng các kiểu phần tử bất biến hoặc chính sách sao chép riêng phù hợp với nghiệp vụ. Generic `E` không cho phép tự động tạo bản sao sâu của mọi kiểu đối tượng.

### 6.3. Quy tắc an toàn luồng

Vòng for-each **không tự đồng bộ**. Một iterator đọc collection trong khi luồng khác sửa có thể gặp trạng thái không mong muốn; cần chiến lược phối hợp rõ ràng.

Tùy yêu cầu, có thể dùng:

- **Bất biến cấu trúc và công bố an toàn** của đối tượng để nhiều luồng chỉ đọc.
- **Đồng bộ hóa** khi cùng chia sẻ collection mutable.
- Một kiểu collection đồng thời phù hợp từ `java.util.concurrent`, với hợp đồng iterator riêng của kiểu đó.

Không coi `ConcurrentModificationException` là cơ chế thread safety. Muốn kết luận iterator cụ thể có bảo đảm gì khi có concurrent writes, phải đọc Javadoc của implementation đó.

## 7. Thiết kế lớp generic có thể duyệt: quy tắc API

Khi đối tượng của bạn lưu dữ liệu kiểu `T` và cần hỗ trợ for-each, chữ ký tự nhiên là:

```java
public final class DataSource<T> implements Iterable<T> {
    @Override
    public Iterator<T> iterator() {
        // ...
    }
}
```

Cách thiết kế này có một số lợi ích:

- Người gọi viết `for (T value : dataSource)` và được kiểm tra kiểu khi biên dịch.
- Không cần cast từ `Object` cho mỗi phần tử.
- Mã client có thể nhận interface chung `Iterable<T>`, không phụ thuộc class cụ thể.
- Một API chỉ cần duyệt có thể công khai kiểu `Iterable<? extends T>` để chấp nhận các nguồn phần tử thuộc subtype của `T`.

Ví dụ đọc các loại số:

```java
static double total(Iterable<? extends Number> source) {
    double sum = 0;

    for (Number number : source) {
        sum += number.doubleValue();
    }

    return sum;
}
```

Phương thức có thể nhận `List<Integer>`, `List<Double>`, `Catalog<Integer>` hoặc bất kỳ `Iterable` nào có phần tử thuộc `Number` hay subtype của `Number`.

Ví dụ:

```java
List<Integer> values = java.util.Arrays.asList(1, 2, 3);
System.out.println(total(values)); // 6.0
```

Vì mục tiêu chỉ **đọc** từ nguồn, wildcard `? extends Number` là phù hợp. Không cần `<T extends Number>` nếu không có quan hệ kiểu bổ sung cần diễn đạt giữa nhiều tham số hoặc kết quả.

### 7.1. Không cần triển khai `Iterable<Object>` để chứa mọi kiểu

Một lớp có tham số kiểu nên dùng `Iterable<T>` thay vì `Iterable<Object>`, vì `Iterable<Object>` làm mất thông tin kiểu cụ thể ở phía người gọi.

```java
// Phù hợp:
class Letters implements Iterable<Character> {
    @Override
    public Iterator<Character> iterator() {
        return java.util.Arrays.asList('A', 'B').iterator();
    }
}
```

Client có thể dùng `for (char c : new Letters())` và Java tự unbox `Character` sang `char`.

Nếu lớp chỉ sinh một loại phần tử cố định, như `Letters` hoặc `IntRange`, không nhất thiết phải khai báo generic class. Triển khai `Iterable<Character>` hoặc `Iterable<Integer>` đã đủ diễn đạt kiểu dữ liệu.

### 7.2. Phương thức nhận nguồn tổng quát nên cần `Iterable` hay `Collection`?

| Nhu cầu của phương thức | Kiểu tham số phù hợp |
| --- | --- |
| Chỉ duyệt tuần tự và xử lý từng phần tử | `Iterable<? extends T>` |
| Cần `size()`, `contains()` hay các thao tác collection | `Collection<? extends T>` |
| Cần truy cập theo chỉ số `get(index)` | `List<? extends T>` |
| Cần đi từng bước, tạm dừng và tiếp tục trên **cùng lượt duyệt** | `Iterator<? extends T>` |
| Cần đường ống xử lý lazily với filter/map/reduce | `Stream<T>` từ Java 8+ khi phù hợp |

**Thiết kế theo nhu cầu tối thiểu:** nếu phương thức chỉ cần for-each, nhận `Iterable<T>` thường linh hoạt hơn ép người gọi cung cấp `List<T>`. Tuy nhiên, `Iterable` không hứa hẹn `size()` hay khả năng duyệt lặp lại; hãy ghi rõ nếu thuật toán cần duyệt nguồn nhiều lần.

## 8. For-each và Iterator thủ công: chọn đúng công cụ

Cả hai vẫn hữu ích:

```java
// For-each: chỉ quan tâm từng giá trị.
for (String name : names) {
    System.out.println(name);
}
```

```java
// Iterator thủ công: cần quyền điều khiển một lượt duyệt.
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    String first = iterator.next();
    System.out.println(first);
}

// Sau đó có thể tiếp tục chính iterator này.
while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Ưu tiên **for-each** khi mục tiêu là xử lý lần lượt mọi phần tử và không cần điều khiển iterator chi tiết. Dùng **Iterator thủ công** khi cần tạm dừng rồi tiếp tục, hoặc xóa phần tử bằng `Iterator.remove()` ở implementation hỗ trợ.

### 8.1. Cần vị trí phần tử?

For-each không tự cung cấp chỉ số. Nếu bài toán phụ thuộc vào chỉ số của `List` và cần sửa theo vị trí, vòng lặp với chỉ số có thể rõ ràng hơn:

```java
for (int i = 0; i < values.size(); i++) {
    System.out.println(i + ": " + values.get(i));
}
```

Nhưng cách này chỉ phù hợp khi kiểu dữ liệu **có API truy cập chỉ số** và chi phí `get(i)` đáp ứng mục tiêu (đối với `LinkedList`, truy cập lặp theo chỉ số có thể làm tăng chi phí đáng kể). For-each dựa trên iterator thường phù hợp hơn khi chỉ duyệt tuần tự.

### 8.2. Có thể biến đổi biến vòng lặp để sửa collection không?

```java
List<String> words = new ArrayList<>(
        java.util.Arrays.asList("a", "b"));

for (String word : words) {
    word = word.toUpperCase();
}

System.out.println(words); // [a, b]
```

Gán lại `word` chỉ thay đổi **biến cục bộ của vòng lặp**, không thay phần tử tương ứng trong danh sách. Nếu phần tử là **đối tượng mutable**, gọi phương thức thay đổi trạng thái của đối tượng qua tham chiếu đó có thể làm biến đổi đối tượng được chứa. Đây là hai thao tác khác nhau.

## 9. Các tiện ích hiện đại trên `Iterable`

Java 8 bổ sung các phương thức mặc định hữu ích cho `Iterable` và `Iterator`. Với `Catalog<E>` hay `IntRange` đã triển khai đúng `iterator()`, những phương thức này có thể được sử dụng trực tiếp.

### 9.1. `Iterable.forEach` — Java 8+

```java
IntRange range = new IntRange(1, 4);
range.forEach(System.out::println);
```

Kết quả là `1`, `2`, `3` trên các dòng riêng. `forEach(Consumer<? super T>)` là phương thức mặc định có từ Java 8, thường tương đương việc lấy iterator và áp dụng action cho từng phần tử, trừ khi implementation có cách thực thi khác được định nghĩa trong hợp đồng.

Phân biệt:

- `for (T x : iterable) { ... }` là **cú pháp ngôn ngữ** ra đời trong Java 5.
- `iterable.forEach(action)` là **phương thức API** được bổ sung từ Java 8, nhận một `Consumer<? super T>`.
- Cả hai có thể hỗ trợ xử lý tuần tự; method reference/lambda dùng trong `forEach` cũng có từ Java 8.

### 9.2. `Iterable.spliterator` — Java 8+

```java
java.util.Spliterator<Integer> spliterator =
        new IntRange(1, 4).spliterator();
```

`Iterable` có phương thức mặc định `spliterator()`. Với một `Iterable` chỉ cài đặt `iterator()`, spliterator mặc định được xây từ iterator và có ít đặc tính được biết trước; việc **chia việc song song** có thể không tối ưu.

Nếu muốn Stream trên một `Iterable<T>` bất kỳ:

```java
import java.util.stream.StreamSupport;

long count = StreamSupport
        .stream(new IntRange(1, 4).spliterator(), false)
        .count();

System.out.println(count); // 3
```

`StreamSupport.stream(..., false)` tạo stream tuần tự (Java 8+). Một `Iterable` bất kỳ không bắt buộc phải có phương thức `stream()`; `Collection` có `stream()` riêng. Không suy luận rằng mọi nguồn `Iterable` tự động chia nhỏ hiệu quả cho parallel stream.

Trong ví dụ nguồn `IntRange` hữu hạn, việc tạo Stream có thể hữu ích khi cần filter/map/reduce. Nếu chỉ in các phần tử, for-each thường dễ đọc hơn.

### 9.3. Trường hợp thật sự cần iterator cho dữ liệu quá lớn

`IntRange` sinh từng giá trị mà **không lưu trước toàn bộ dãy**. Một iterator chỉ giữ biến `current`, nên lượng bộ nhớ bổ sung cho một iterator là **O(1)**, trong khi tổng số lượt xử lý là **O(n)**.

Ngược lại, nếu dựng sẵn `List<Integer>` với hàng triệu phần tử rồi mới duyệt, việc lưu dữ liệu phát sinh chi phí bộ nhớ tương ứng số phần tử, cộng chi phí boxing và đối tượng.

Tuy nhiên, với xử lý số nguyên nguyên thủy có tần suất cao, `Iterable<Integer>` phát sinh boxing/unboxing. API primitive chuyên dụng như `IntStream` có thể được cân nhắc nếu đo đạc cho thấy chi phí này đáng kể. Khả năng duyệt bằng enhanced for không tự bảo đảm hiệu năng tối ưu cho mọi bài toán.

## 10. Ví dụ hoàn chỉnh có thể chạy: hai cách xây dựng Iterable

Tạo tệp `EnhancedForCustomDemo.java`. Bản dưới đây đặt hai lớp cần thử dưới dạng nested classes để toàn bộ mã có thể biên dịch và chạy trong một tệp.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public class EnhancedForCustomDemo {

    // Cách 1: Tự cài đặt Iterator cho một dãy sinh theo nhu cầu.
    static final class IntRange implements Iterable<Integer> {
        private final int startInclusive;
        private final int endExclusive;

        IntRange(int startInclusive, int endExclusive) {
            if (endExclusive < startInclusive) {
                throw new IllegalArgumentException(
                        "endExclusive must be >= startInclusive");
            }
            this.startInclusive = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            return new Iterator<Integer>() {
                private int current = startInclusive;

                @Override
                public boolean hasNext() {
                    return current < endExclusive;
                }

                @Override
                public Integer next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException();
                    }
                    return current++;
                }
            };
        }
    }

    // Cách 2: Container generic ủy quyền cho Iterator của List.
    static final class Catalog<E> implements Iterable<E> {
        private final List<E> elements;

        Catalog(Collection<? extends E> source) {
            Objects.requireNonNull(source, "source");

            List<E> copy = new ArrayList<>(source);
            this.elements = Collections.unmodifiableList(copy);
        }

        int size() {
            return elements.size();
        }

        @Override
        public Iterator<E> iterator() {
            return elements.iterator();
        }
    }

    public static void main(String[] args) {
        IntRange range = new IntRange(2, 5);

        List<Integer> collected = new ArrayList<>();
        for (int value : range) {
            collected.add(value);
        }
        System.out.println("Range: " + collected);

        int pairCount = 0;
        for (int left : range) {
            for (int right : range) {
                pairCount++;
            }
        }
        System.out.println("Pairs: " + pairCount);

        Catalog<String> catalog =
                new Catalog<>(Arrays.asList("Java", "Kotlin"));

        StringBuilder joined = new StringBuilder();
        for (String name : catalog) {
            if (joined.length() > 0) {
                joined.append(", ");
            }
            joined.append(name);
        }
        System.out.println("Catalog: " + joined);

        Iterator<Integer> iterator = range.iterator();
        while (iterator.hasNext()) {
            iterator.next();
        }

        try {
            iterator.next();
        } catch (NoSuchElementException expected) {
            System.out.println("End: NoSuchElementException");
        }
    }
}
```

Biên dịch bằng JDK có hỗ trợ `--release 17`:

```sh
javac --release 17 -Xlint:unchecked,rawtypes EnhancedForCustomDemo.java
java EnhancedForCustomDemo
```

Đầu ra dự kiến:

```text
Range: [2, 3, 4]
Pairs: 9
Catalog: Java, Kotlin
End: NoSuchElementException
```

### Phân tích kết quả

1. `Range: [2, 3, 4]` — for-each sử dụng iterator do `IntRange.iterator()` sinh ra; cận trên `5` không được đưa vào.
2. `Pairs: 9` — có 3 phần tử trong vòng ngoài; mỗi vòng trong tạo iterator độc lập và duyệt đủ 3 phần tử nên có `3 × 3 = 9` cặp.
3. `Catalog: Java, Kotlin` — `Catalog<E>` vẫn dùng for-each dù không kế thừa `Collection<E>`, nhờ triển khai `Iterable<E>`.
4. `End: NoSuchElementException` — gọi `next()` sau khi iterator đi hết phần tử phát sinh đúng loại ngoại lệ được hợp đồng quy định.
5. Không có raw type hoặc unchecked cast trong ví dụ; trình biên dịch giữ kiểu của các phần tử nhờ generics.

**Giới hạn ví dụ:** `IntRange` nhận dãy tăng và cho phép dãy rỗng; `Catalog` chụp bản sao cấu trúc của danh sách. Không ví dụ nào hứa hẹn bất biến sâu đối với các đối tượng phần tử hoặc an toàn thao tác đồng thời trên nguồn dữ liệu mutable bên ngoài.

## 11. Những lỗi phổ biến và cách sửa

### Lỗi 1 — Lớp có `iterator()` nhưng không implements `Iterable`

```java
class WrongNames {
    public java.util.Iterator<String> iterator() {
        return java.util.Collections.singletonList("Java").iterator();
    }
}

// for (String name : new WrongNames()) { ... }
// Không hợp lệ: WrongNames chưa triển khai Iterable<String>.
```

Sửa bằng `implements Iterable<String>` và `@Override` đúng chữ ký `iterator()`.

### Lỗi 2 — Trả về iterator dùng chung

```java
class WrongRange implements Iterable<Integer> {
    private final Iterator<Integer> shared =
            java.util.Arrays.asList(1, 2, 3).iterator();

    @Override
    public Iterator<Integer> iterator() {
        return shared; // Một lượt duyệt sẽ tiêu thụ trạng thái chung.
    }
}
```

Vòng lặp thứ hai có thể không còn phần tử; vòng lặp lồng nhau có thể cho kết quả sai. Với nguồn có thể duyệt lại, trả **iterator mới mỗi lần**.

Một vài nguồn **chỉ sử dụng một lần** được thiết kế khác biệt và có thể là `Iterable` theo hợp đồng riêng. Tuy nhiên, khi công bố API như vậy phải nói rõ và không hứa khả năng duyệt lại; với dữ liệu collection hoặc range thông thường, nên cho phép nhiều lượt độc lập.

### Lỗi 3 — `next()` trả `null` khi hết

```java
@Override
public Integer next() {
    if (!hasNext()) {
        return null; // SAI: không phải tín hiệu kết thúc theo hợp đồng
    }
    return current++;
}
```

Sửa bằng `throw new NoSuchElementException();`. `null` vẫn có thể là **phần tử hợp lệ** của một iterator khác, nên không thể dùng nó làm dấu kết thúc chung.

### Lỗi 4 — `hasNext()` làm thay đổi vị trí duyệt

```java
@Override
public boolean hasNext() {
    current++; // SAI: hỏi còn phần tử nhưng đã tiến trạng thái
    return current < endExclusive;
}
```

Sửa bằng kiểm tra thuần `return current < endExclusive;`. Chỉ `next()` tiến trạng thái.

### Lỗi 5 — Dùng `Iterator` thay vì `Iterable` trong for-each

```java
Iterator<Integer> iterator = new IntRange(1, 3).iterator();

// for (int number : iterator) { ... }
// Không hợp lệ: Iterator<Integer> tự nó không phải Iterable<Integer>.
```

Có thể dùng `while (iterator.hasNext())`, hoặc lưu nguồn `IntRange` rồi dùng for-each trên chính nguồn đó.

### Lỗi 6 — Tưởng rằng for-each cho phép tự động xóa phần tử

```java
for (String name : names) {
    // names.remove(name);
}
```

Sửa collection mutable trong lúc enhanced for có thể làm mất tính hợp lệ của iterator. Cần xóa an toàn thì sử dụng `Iterator.remove()` khi implementation hỗ trợ, hoặc `Collection.removeIf(...)` từ Java 8 theo hợp đồng của collection.

### Lỗi 7 — Nghĩ rằng for-each luôn duyệt theo “thứ tự thêm”

`Iterable<T>` **không tự quy định thứ tự duyệt**. Thứ tự do implementation quyết định:

- `List` thường duyệt theo thứ tự chỉ số.
- `LinkedHashSet` duy trì thứ tự lặp theo cách được Javadoc định nghĩa, thường là thứ tự chèn.
- `HashSet` **không bảo đảm** thứ tự duyệt ổn định.
- `IntRange` ở đây tự định nghĩa thứ tự tăng dần.

Khi thứ tự quan trọng đối với API của lớp riêng, hãy mô tả rõ thứ tự trong hợp đồng và kiểm thử hành vi đó.

### Lỗi 8 — Hiểu `Iterable<T>` đồng nghĩa với “có thể duyệt vô hạn lần”

Interface không bảo đảm nguồn có thể duyệt lại nhiều lần, kích thước hữu hạn, hoặc loại trừ nguồn chỉ đọc một lượt. Một `Iterable` có thể mô tả nguồn sinh lazily; nếu nguồn có thể vô hạn, for-each không tự dừng nếu `hasNext()` không bao giờ trả `false`. Hãy thiết kế giới hạn hoặc điều kiện dừng thích hợp.

### Lỗi 9 — Cho rằng `Iterable<T>` tự an toàn luồng

Không có bảo đảm như vậy trong hợp đồng `Iterable`. Các vấn đề concurrent modification, visibility và synchronization phải được xử lý theo cấu trúc dữ liệu và yêu cầu ứng dụng. Không dựa vào ngoại lệ fail-fast để đồng bộ.

### Lỗi 10 — Dùng `Iterable<int>`

```java
// class Numbers implements Iterable<int> { ... } // Không hợp lệ.
class Numbers implements Iterable<Integer> {
    @Override
    public Iterator<Integer> iterator() {
        return java.util.Arrays.asList(1, 2).iterator();
    }
}
```

Generics Java yêu cầu **kiểu tham chiếu**, nên dùng `Integer` và autoboxing/unboxing cho kiểu primitive `int`.

## 12. Khi nào nên tự xây dựng Iterable thay vì dùng collection chuẩn?

Một lớp có khả năng duyệt riêng thường có ý nghĩa nếu nó:

- **Đại diện cho dữ liệu sinh theo công thức**, như `IntRange`, mà không cần lưu toàn bộ phần tử.
- **Đóng gói bất biến hoặc quy tắc nghiệp vụ**, chỉ công khai quyền duyệt thay vì toàn bộ thao tác chỉnh sửa trên `List`.
- **Chọn một thứ tự duyệt có ý nghĩa** cho cấu trúc dữ liệu riêng.
- **Ẩn representation** của dữ liệu: client chỉ cần `Iterable<T>`, không cần biết nó dùng mảng, list hay thuật toán sinh phần tử.

Nếu chỉ cần một danh sách giá trị thông thường, `List<E>` hoặc `Set<E>` chuẩn thường đã đủ và vốn triển khai `Iterable<E>`. Việc tạo wrapper mới cũng mang thêm trách nhiệm mô tả thứ tự, mutability, null policy, hiệu năng và vòng đời của iterator.

**So sánh chi phí:**

| Thiết kế | Bộ nhớ bổ sung cho iterator | Chi phí duyệt toàn bộ | Lưu ý |
| --- | --- | --- | --- |
| `IntRange` tự sinh giá trị | O(1) mỗi iterator | O(n) | Có boxing từ `int` sang `Integer` khi trả về |
| `Catalog<E>` với danh sách copy khi khởi tạo | O(1) mỗi iterator thông thường | O(n) | Sao chép cấu trúc O(n) một lần khi tạo Catalog |
| Mỗi lần `iterator()` đều copy lại list | O(n) cho mỗi lượt khởi tạo iterator | O(n) cho lượt duyệt, cộng O(n) để copy | Hợp lý khi cần snapshot mới tại từng lượt, có chi phí bổ sung |

Các ký hiệu độ phức tạp trên phản ánh **cấu trúc ví dụ**, không phải cam kết hiệu năng cho mọi implementation hoặc môi trường chạy.

## 13. Bài tập thực hành

### Bài 1 — Hoàn thiện `StepRange`

Viết một lớp triển khai `Iterable<Integer>` với constructor `StepRange(int startInclusive, int endExclusive, int step)`, trong đó `step > 0`.

Yêu cầu:

- Với `new StepRange(2, 10, 3)`, for-each cho `2, 5, 8`.
- `step <= 0` phải bị từ chối bằng `IllegalArgumentException`.
- `iterator()` tạo một iterator mới cho mỗi lượt.
- `next()` ném `NoSuchElementException` khi hết.
- Tránh tràn số khi tăng bước gần `Integer.MAX_VALUE`.

**Gợi ý một cách triển khai an toàn:** giữ biến trạng thái bên trong iterator kiểu `long`, khởi tạo bằng `startInclusive`, tăng bằng `step` dưới phép tính `long`; kiểm tra `current < (long) endExclusive`. Kiểu `long` đủ rộng cho phép cộng hai giá trị `int` mà không tràn. Nếu cần trả giá trị `int`, chỉ ép về `int` khi điều kiện `current < endExclusive` vẫn đúng và dãy đã được thiết kế hợp lệ.

### Bài 2 — Chọn API đúng

Cho lớp lưu danh sách tên và chỉ muốn người dùng đọc từng tên qua for-each. Chọn giữa:

```java
class Names implements Iterable<String> { ... }

class Names implements Iterator<String> { ... }

class Names extends ArrayList<String> { ... }
```

**Đáp án gợi ý:** Ưu tiên `implements Iterable<String>`. Nó diễn đạt quyền **duyệt** và không công khai các phương thức sửa/kế thừa hành vi collection mà API chưa có nhu cầu.

### Bài 3 — Phân biệt iterator mới và iterator chung

Cho:

```java
Iterable<Integer> numbers = new IntRange(1, 4);

Iterator<Integer> first = numbers.iterator();
Iterator<Integer> second = numbers.iterator();

System.out.println(first.next());
System.out.println(first.next());
System.out.println(second.next());
```

**Đáp án:** lần lượt `1`, `2`, `1`. `first` và `second` có vị trí duyệt riêng.

### Bài 4 — Tìm lỗi hợp đồng

```java
class Wrong implements Iterable<String> {
    private final java.util.List<String> items =
            java.util.Arrays.asList("A", "B");

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            int index = 0;

            @Override
            public boolean hasNext() {
                return ++index < items.size();
            }

            @Override
            public String next() {
                return items.get(index);
            }
        };
    }
}
```

Tại sao vòng for-each có thể bỏ qua phần tử? Cần sửa những gì?

**Gợi ý đáp án:** `hasNext()` sai vì tăng `index` trước khi kiểm tra. Sửa thành `return index < items.size();`; `next()` phải kiểm tra `hasNext()`, ném `NoSuchElementException` khi hết, rồi trả `items.get(index++)`. Bắt đầu `index = 0`.

### Bài 5 — Diễn giải từ góc độ caller

Một phương thức chỉ cần đọc phần tử và tính tổng, không quan tâm đến kiểu collection. Hãy giải thích vì sao nên nhận:

```java
static double sum(Iterable<? extends Number> source)
```

thay vì:

```java
static double sum(ArrayList<Number> source)
```

**Đáp án gợi ý:** `Iterable<? extends Number>` chấp nhận nhiều nguồn: `List<Integer>`, `List<Double>`, `Catalog<Integer>` hoặc nguồn sinh số lazily. Phương thức chỉ dùng quyền duyệt cần thiết, đồng thời đọc phần tử an toàn như `Number`.

### Bài 6 — Khi nào cần `removeIf`?

Cho `ArrayList<String>` chứa `"apple"`, `"banana"` và `"apricot"`. Yêu cầu xóa các phần tử bắt đầu bằng `"a"`.

**Đáp án (Java 8+):**

```java
List<String> words = new ArrayList<>(
        java.util.Arrays.asList("apple", "banana", "apricot"));

words.removeIf(word -> word.startsWith("a"));
System.out.println(words); // [banana]
```

Hoặc sử dụng iterator của `ArrayList` cùng `remove()` trong vòng `while`. Không trực tiếp xóa khỏi list bằng `words.remove(...)` từ bên trong for-each.

## 14. Checklist hoàn thành một lớp có thể duyệt bằng for-each

Trước khi đưa một lớp `Iterable<T>` vào thư viện nội bộ, kiểm tra:

1. **Đúng giao diện:** lớp `implements Iterable<T>` với `@Override public Iterator<T> iterator()`.
2. **Đúng phần tử:** `T` diễn đạt kiểu thật sự trả về; không cần raw type hoặc ép kiểu không kiểm tra.
3. **Đúng trạng thái:** mỗi iterator quản lý vị trí riêng; `hasNext()` không làm mất phần tử.
4. **Đúng kết thúc:** `next()` ném `NoSuchElementException` khi đã hết.
5. **Rõ chính sách sửa:** iterator có cho phép `remove()` không; dữ liệu có thể bị chỉnh sửa trong lúc duyệt không?
6. **Rõ khả năng duyệt lại:** mỗi lần `iterator()` có tạo lượt mới không; nguồn có cho phép duyệt nhiều lần không?
7. **Rõ thứ tự và kích thước:** phần tử được duyệt theo thứ tự nào, có hữu hạn không, có thể `null` không?
8. **Rõ ownership:** dữ liệu collection có được copy hay giữ tham chiếu; có bất biến sâu không?
9. **Rõ concurrency:** việc chia sẻ nguồn giữa các luồng có được hỗ trợ không và theo hợp đồng nào?
10. **Đúng JDK đích:** generics/enhanced for/`Iterable` thuộc Java 5; `forEach`, `spliterator` và Stream thuộc Java 8+; kiểm tra phiên bản tối thiểu khi biên dịch.

## Tài liệu tham khảo chính thức

1. [Java Language Specification — Java SE 25, §14.14.2 The Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): điều kiện nguồn là mảng hoặc `Iterable` và quy tắc thực thi.
2. [Java SE 25 API — `Iterable<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): `iterator()`, `forEach()`, `spliterator()` và hợp đồng của nguồn có thể duyệt.
3. [Java SE 25 API — `Iterator<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): `hasNext()`, `next()`, `remove()` và `forEachRemaining()`.
4. [Java SE 25 API — `NoSuchElementException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html): ngoại lệ khi không còn phần tử.
5. [Java SE 25 API — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html), [`List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) và [`Collections`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): những implementation và cách tạo unmodifiable view.
6. [Java SE 25 API — `StreamSupport`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/StreamSupport.html): chuyển từ spliterator sang Stream khi sử dụng Java 8+.
7. [Java SE 25 API — `ConcurrentModificationException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ConcurrentModificationException.html): ý nghĩa và giới hạn của phát hiện concurrent modification.
8. [Java Language Specification — Java SE 25, §4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): kiểu tham số hóa và wildcard.
9. [Java SE 25 — `javac`](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release` và các tùy chọn kiểm tra biên dịch theo phiên bản JDK mục tiêu.

**Ghi nhớ:** Để một lớp riêng dùng được trong `for (T item : source)`, hãy triển khai `Iterable<T>` và trả về một `Iterator<T>` tuân thủ hợp đồng. Chọn tự viết iterator khi cần điều khiển quy tắc sinh phần tử; chọn ủy quyền cho collection khi đã có cấu trúc lưu trữ chuẩn. Cả hai cách vẫn là những kỹ thuật thiết thực trong Java hiện đại.
