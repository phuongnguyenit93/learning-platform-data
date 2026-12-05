# Vai trò của `Iterable<T>` và `Iterator<T>`

## 1. Mục tiêu và bối cảnh

Vòng lặp **for-each** (*enhanced for*) được đưa vào Java 5 nhằm giúp duyệt lần lượt các phần tử mà không cần tự quản lý chỉ số hoặc gọi `hasNext()` và `next()` trong mọi vòng lặp. Để làm được điều đó với các cấu trúc dữ liệu do lập trình viên định nghĩa, Java sử dụng hai giao diện có vai trò riêng:

- **`Iterable<T>`**: đại diện cho một đối tượng **có thể cung cấp cách duyệt** các phần tử kiểu `T`.
- **`Iterator<T>`**: đại diện cho **một lượt duyệt cụ thể**, giữ trạng thái vị trí hiện tại và trả về phần tử tiếp theo.

Đây là phần kiến thức thuộc chương **Vòng lặp for-each** của module `JAVA_VERSION_JAVA5`. `Iterable<T>` và phiên bản generic của `Iterator<T>` vẫn là nền tảng cho Collections Framework cũng như nhiều API Java hiện đại.

Sau bài học, bạn có thể:

1. Giải thích vì sao `for (T item : source)` hoạt động với `Iterable<T>`.
2. Phân biệt **nguồn dữ liệu có thể duyệt** với **con trỏ của một lần duyệt**.
3. Tự xây dựng một lớp `implements Iterable<T>` có `Iterator<T>` đúng hợp đồng.
4. Chọn for-each hoặc thao tác trực tiếp với iterator khi cần xóa phần tử một cách hợp lệ.
5. Nhận ra các giới hạn liên quan đến mảng, `Map`, collection không thể sửa, thay đổi cấu trúc, duyệt một lần và truy cập đồng thời.
6. Dùng các phương thức `forEach`, `forEachRemaining` và `spliterator` được bổ sung ở các phiên bản Java sau trong trường hợp phù hợp.

## 2. Hai giao diện, hai trách nhiệm

### 2.1. `Iterable<T>`: cung cấp iterator

Phần cốt lõi của giao diện được mô tả bằng chữ ký:

~~~java
public interface Iterable<T> {
    Iterator<T> iterator();
    // Java 8+ còn có các phương thức default forEach(...) và spliterator().
}
~~~

Một đối tượng `Iterable<T>` có thể được duyệt bằng for-each vì trình biên dịch biết cách lấy một `Iterator<T>` thông qua `iterator()`.

~~~java
List<String> languages = List.of("Java", "Kotlin", "Scala");

for (String language : languages) {
    System.out.println(language);
}
~~~

`List<E>` kế thừa `Collection<E>`, còn `Collection<E>` kế thừa `Iterable<E>`. Vì vậy `List<String>` đáp ứng hợp đồng `Iterable<String>` và có thể xuất hiện sau dấu `:` của for-each.

Một đối tượng có `iterator()` **không tự động** dùng được với for-each chỉ vì tình cờ có phương thức cùng tên; kiểu của biểu thức phải là mảng hoặc tương thích với `Iterable` theo quy tắc ngôn ngữ Java.

### 2.2. `Iterator<T>`: quản lý một lượt duyệt

Các phương thức quan trọng:

~~~java
interface Iterator<T> {
    boolean hasNext(); // Còn phần tử tiếp theo không?
    T next();          // Trả phần tử tiếp theo và tiến vị trí.
    // remove(), forEachRemaining(...) cũng có trong API thực tế.
}
~~~

`Iterator<T>` là một đối tượng **có trạng thái**. Sau mỗi lần gọi `next()`, nó tiến tới vị trí kế tiếp. Khi đã hết phần tử, `hasNext()` trả `false` và gọi `next()` sẽ ném `NoSuchElementException` theo hợp đồng.

~~~java
import java.util.Iterator;
import java.util.List;

List<String> languages = List.of("Java", "Kotlin");
Iterator<String> cursor = languages.iterator();

System.out.println(cursor.hasNext()); // true
System.out.println(cursor.next());    // Java
System.out.println(cursor.next());    // Kotlin
System.out.println(cursor.hasNext()); // false
// cursor.next(); // NoSuchElementException.
~~~

**So sánh nhanh:**

| Tiêu chí | `Iterable<T>` | `Iterator<T>` |
| --- | --- | --- |
| Định nghĩa vai trò | Một đối tượng cung cấp khả năng duyệt | Một đối tượng đại diện cho tiến trình duyệt |
| Phương thức chủ chốt | `iterator()` | `hasNext()`, `next()` |
| Vị trí hiện tại | Không bắt buộc tự lưu vị trí | Có trạng thái tiến độ của lần duyệt |
| Dùng trực tiếp với `for (T x : ...)` | Có | Không, trừ khi được bọc trong `Iterable` |
| Khả năng duyệt lại | Phụ thuộc cách cài đặt `iterator()` | Một iterator đã dùng hết không tự quay lại |
| Xóa phần tử hiện tại | Không có phương thức `remove` riêng trên giao diện | `remove()` có thể được hỗ trợ tùy iterator |

## 3. Cơ chế vận hành của for-each

Với biểu thức kiểu `Iterable<String>`, mã:

~~~java
for (String item : languages) {
    System.out.println(item);
}
~~~

về mặt ý nghĩa tương đương với:

~~~java
for (Iterator<String> it = languages.iterator(); it.hasNext(); ) {
    String item = it.next();
    System.out.println(item);
}
~~~

Từ đó có thể suy ra:

1. Mỗi khi bắt đầu thực thi một vòng for-each trên `Iterable`, mã gọi `iterator()` để lấy iterator.
2. `hasNext()` xác định có tiếp tục vòng lặp hay không.
3. `next()` cung cấp một phần tử và tiến trạng thái của iterator.
4. Thứ tự quan sát được là **thứ tự duyệt của iterator**, không nhất thiết là thứ tự được sắp xếp.
5. Một vòng `break` dừng việc gọi tiếp `hasNext()`/`next()`; không có thao tác “đóng iterator” tự động chỉ vì thoát vòng lặp.

Với **mảng**, enhanced for được xử lý theo cách duyệt chỉ số tương ứng; mảng không cần `Iterator` và bản thân kiểu mảng **không triển khai `Iterable`**:

~~~java
int[] numbers = {10, 20, 30};

for (int number : numbers) {
    System.out.println(number);
}

// Iterable<Integer> iterable = numbers; // Không hợp lệ.
~~~

Phân biệt này rất hữu ích khi định nghĩa phương thức nhận `Iterable<T>`: không thể truyền trực tiếp mảng `int[]` vào một tham số `Iterable<Integer>`.

## 4. Ví dụ Java đầy đủ: tự triển khai `Iterable<Integer>`

Ta xây dựng một kiểu biểu diễn **dãy số nguyên từ `startInclusive` đến trước `endExclusive`**. Thay vì cấp phát sẵn danh sách các số, iterator tạo từng phần tử khi được yêu cầu. Đây là một ví dụ rõ ràng về duyệt **lười** (*lazy iteration*).

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IterableIteratorDemo {
    private IterableIteratorDemo() {}

    static final class IntRange implements Iterable<Integer> {
        private final int startInclusive;
        private final int endExclusive;

        IntRange(int startInclusive, int endExclusive) {
            if (startInclusive > endExclusive) {
                throw new IllegalArgumentException("start > end");
            }
            this.startInclusive = startInclusive;
            this.endExclusive = endExclusive;
        }

        @Override
        public Iterator<Integer> iterator() {
            // Mỗi lần gọi tạo một trạng thái duyệt độc lập.
            return new Iterator<>() {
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
                // remove() dùng hành vi mặc định: UnsupportedOperationException.
            };
        }
    }

    // Iterable<? extends Number> là nguồn cung cấp các giá trị số.
    static int sumAsInt(Iterable<? extends Number> source) {
        Objects.requireNonNull(source, "source");
        int total = 0;
        for (Number number : source) {
            total = Math.addExact(
                    total,
                    Objects.requireNonNull(number, "number").intValue());
        }
        return total;
    }

    // Minh họa thao tác remove đúng qua Iterator của ArrayList.
    static void removeShortWords(List<String> words) {
        Iterator<String> it = words.iterator();
        while (it.hasNext()) {
            String word = it.next();
            if (word.length() < 4) {
                it.remove();
            }
        }
    }

    public static void main(String[] args) {
        IntRange range = new IntRange(2, 6); // 2, 3, 4, 5.

        StringBuilder output = new StringBuilder();
        for (int number : range) {
            if (output.length() > 0) {
                output.append(' ');
            }
            output.append(number);
        }
        System.out.println(output);       // 2 3 4 5
        System.out.println(sumAsInt(range)); // 14

        // Hai iterator độc lập bắt đầu cùng một giá trị.
        Iterator<Integer> first = range.iterator();
        Iterator<Integer> second = range.iterator();
        System.out.println(first.next());  // 2
        System.out.println(first.next());  // 3
        System.out.println(second.next()); // 2

        List<String> words =
                new ArrayList<>(List.of("An", "Java", "C#", "Kotlin"));
        removeShortWords(words);
        System.out.println(words); // [Java, Kotlin]
    }
}
~~~

Lưu mã vào `IterableIteratorDemo.java` rồi chạy với JDK hiện đại:

~~~bash
javac IterableIteratorDemo.java
java IterableIteratorDemo
~~~

**Đọc thiết kế:**

- `IntRange implements Iterable<Integer>` cho phép dùng `IntRange` trực tiếp với enhanced for, dù nó không phải `List` hay `Collection`.
- `iterator()` trả về một đối tượng `Iterator<Integer>` mới mỗi lần. Trạng thái `current` nằm **trong iterator**, nên hai lượt duyệt không ảnh hưởng vị trí của nhau.
- `hasNext()` chỉ kiểm tra còn phần tử. `next()` kiểm tra điều kiện, trả phần tử hiện tại rồi tăng `current`.
- `new IntRange(5, 5)` là một dãy rỗng; gọi `next()` ngay lập tức ném `NoSuchElementException`.
- Dãy được tạo lười, không cần cấp phát một mảng có tất cả các giá trị; mỗi số `int` được **boxing thành `Integer`** khi cần trả qua `Iterator<Integer>`.
- `sumAsInt` nhận mọi nguồn số phù hợp với `Iterable<? extends Number>`. Phương thức dùng `Math.addExact` để phát hiện tổng vượt phạm vi `int`; `Number.intValue()` vẫn có thể làm mất phần thập phân nếu nguồn là `Double`, nên hợp đồng phương thức cần rõ khi áp dụng ngoài ví dụ.

`List.of` xuất hiện ở Java 9, `new Iterator<>()` với kiểu anonymous class qua diamond được hỗ trợ từ Java 9, và `Objects.requireNonNull` có từ Java 7. Những tiện ích hiện đại này làm ví dụ ngắn gọn; bản chất `Iterable<T>`/`Iterator<T>` và for-each đã được Java 5 hỗ trợ.

## 5. Mỗi lần gọi `iterator()` có phải bắt đầu lại từ đầu?

Với collection thông thường như `ArrayList`, `iterator()` cung cấp một lượt duyệt mới. Một lớp `Iterable` tự xây dựng cũng nên làm vậy nếu định công khai nó là **nguồn có thể duyệt lại**:

~~~java
IntRange range = new IntRange(1, 4);

for (int value : range) {
    System.out.println(value); // 1, 2, 3.
}

for (int value : range) {
    System.out.println(value); // Lại là 1, 2, 3.
}
~~~

Tuy nhiên, **bản thân hợp đồng `Iterable` không bảo đảm mọi implementation đều duyệt lại được**, ví dụ một adapter bọc một nguồn đọc một lần có thể dùng chung iterator:

~~~java
Iterator<String> singleCursor = List.of("A", "B").iterator();
Iterable<String> oneShot = () -> singleCursor;

for (String value : oneShot) {
    System.out.println(value); // A rồi B.
}

for (String value : oneShot) {
    System.out.println(value); // Không còn phần tử.
}
~~~

Đoạn này hợp lệ về kiểu nhưng không hỗ trợ **lặp lại**. Vì vậy, một API nhận `Iterable<T>` không được mặc định cho rằng có thể duyệt hai lần mà vẫn thấy cùng dữ liệu. Nếu thật sự cần duyệt lại, hãy ghi rõ yêu cầu, hoặc sao chép dữ liệu vào một collection khi phù hợp với dung lượng và hợp đồng nguồn.

Tương tự, gọi hai iterator độc lập từ cùng một **collection có thể sửa** không có nghĩa chúng được cách ly khỏi những thay đổi dữ liệu: iterator thường đọc trạng thái dữ liệu nền, trừ khi implementation chọn cơ chế snapshot.

## 6. Khi nào dùng for-each, khi nào trực tiếp dùng `Iterator`?

| Nhu cầu | Lựa chọn | Lý do |
| --- | --- | --- |
| Duyệt tuần tự, đọc dữ liệu, gọi hàm cho từng phần tử | `for (T item : iterable)` | Ít mã, thể hiện rõ ý định |
| Chủ động quyết định lúc nào lấy phần tử tiếp theo | `Iterator<T>` trực tiếp | Kiểm soát `hasNext()` và `next()` |
| Xóa phần tử hiện tại khi duyệt một collection hỗ trợ xóa | `Iterator.remove()` | Cập nhật qua chính iterator của lượt duyệt |
| Cần biết chỉ số hoặc thay phần tử ở chỉ số xác định | Vòng lặp theo chỉ số hoặc `ListIterator` | Phù hợp với khả năng truy cập và chỉnh sửa của `List` |
| Cần duyệt ngược một `List` | `ListIterator` hoặc vòng theo chỉ số | `Iterator` thường chỉ tiến về phía trước |
| Cần thao tác trên mọi phần tử của `Iterable` bằng lambda | `Iterable.forEach(...)` | Thể hiện hành vi áp dụng cho từng phần tử |
| Duyệt nguồn có tài nguyên cần đóng | API có quản lý tài nguyên rõ ràng | For-each không tự đóng iterator/nguồn |

Ví dụ kiểm tra điều kiện rồi dừng sớm:

~~~java
for (String name : List.of("An", "Bình", "Lan")) {
    if (name.equals("Bình")) {
        break;
    }
    System.out.println(name);
}
~~~

For-each vẫn hỗ trợ `break` và `continue`. Không cần chuyển sang Iterator chỉ để dừng vòng lặp.

## 7. Xóa phần tử an toàn trong quá trình duyệt

Một lỗi phổ biến là sửa cấu trúc của `ArrayList` qua chính danh sách khi đang duyệt bằng for-each:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

// Không dùng cách này:
// for (String name : names) {
//     if (name.equals("An")) {
//         names.remove(name); // Có thể gây ConcurrentModificationException.
//     }
// }
~~~

For-each đang duyệt qua iterator. Thay đổi cấu trúc list từ bên ngoài iterator có thể làm iterator thất bại. Trình tự kiểm tra lỗi phụ thuộc implementation; **không được dựa vào việc nó chắc chắn ném ngoại lệ ở mọi trường hợp**.

### Dùng `Iterator.remove()`

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

Iterator<String> it = names.iterator();
while (it.hasNext()) {
    if (it.next().length() <= 2) {
        it.remove(); // ArrayList hỗ trợ remove trên iterator.
    }
}

System.out.println(names); // [Bình, Lan]
~~~

`Iterator.remove()` là thao tác **tùy chọn**. Theo hợp đồng iterator:

- Nó xóa phần tử cuối cùng được `next()` trả về khi implementation hỗ trợ.
- Không được gọi trước `next()` hoặc gọi hai lần liên tiếp cho cùng một `next()`; khi implementation hỗ trợ `remove()`, các trường hợp này gây `IllegalStateException`.
- Với iterator không hỗ trợ xóa, `remove()` mặc định ném `UnsupportedOperationException`.
- Với những cấu trúc không thể sửa như `List.of(...)`, không thể xóa bằng iterator.

### Khi phù hợp, dùng `removeIf`

Với collection có thể sửa và cần lọc theo một điều kiện:

~~~java
List<String> names =
        new ArrayList<>(List.of("An", "Bình", "Lan"));

names.removeIf(name -> name.length() <= 2);
System.out.println(names); // [Bình, Lan]
~~~

`Collection.removeIf` có từ Java 8, thường diễn đạt việc lọc đơn giản rõ hơn vòng iterator thủ công. Nó vẫn yêu cầu collection hỗ trợ xóa; không nên giả định nó an toàn khi những luồng khác đang sửa collection đồng thời.

## 8. Trường hợp đặc biệt: mảng và `Map`

### Mảng tham gia for-each nhưng không triển khai `Iterable`

~~~java
String[] names = {"An", "Bình"};
for (String name : names) {
    System.out.println(name);
}

// Nhận một mảng tham chiếu dưới dạng List:
List<String> asList = java.util.Arrays.asList(names);
for (String name : asList) {
    System.out.println(name);
}
~~~

`Arrays.asList(names)` trả về một danh sách **có kích thước cố định và được hỗ trợ bởi mảng**. Nó không phải snapshot độc lập: thay đổi phần tử qua `set` hoặc trực tiếp ở mảng sẽ được phản ánh ở phía còn lại. Nếu muốn một danh sách mới có thể sửa về cấu trúc:

~~~java
List<String> independent = new ArrayList<>(java.util.Arrays.asList(names));
independent.add("Lan");
~~~

Với mảng nguyên thủy `int[]`, `Arrays.asList(intArray)` không tạo `List<Integer>` mà tạo danh sách chứa **một phần tử là cả mảng `int[]`**. Có thể dùng vòng for-each trên mảng, hoặc `IntStream.of(intArray).boxed()` khi thật sự cần đối tượng `Integer`/collection.

### `Map<K, V>` không trực tiếp là `Iterable`

~~~java
java.util.Map<String, Integer> scores =
        java.util.Map.of("An", 8, "Bình", 9);

for (java.util.Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}

for (String name : scores.keySet()) {
    System.out.println(name);
}
~~~

`entrySet()`, `keySet()` và `values()` trả về các **view dạng collection** và vì thế có iterator để dùng với for-each. Thứ tự duyệt phụ thuộc implementation của `Map`, không nên suy ra từ thứ tự biểu diễn literal `Map.of`. Nếu cần xử lý khóa và giá trị mà không cần iterator hiển thị, Java hiện đại còn có `Map.forEach((key, value) -> ...)`.

## 9. Các phương thức hiện đại trên `Iterable` và `Iterator`

### `Iterable.forEach(Consumer<? super T>)` — Java 8+

~~~java
Iterable<String> names = List.of("An", "Bình", "Lan");
names.forEach(System.out::println);
~~~

`forEach` gọi action cho từng phần tử. Đây là một **default method** trên `Iterable`; cách cài đặt mặc định duyệt các phần tử để áp dụng action. Khi muốn dừng sớm theo `break` hoặc cần điều khiển rõ luồng thực thi, for-each dạng câu lệnh thường dễ hiểu hơn.

Không nên coi `Iterable.forEach` và `Stream.forEach` là hoàn toàn tương đương: Stream có thêm ngữ nghĩa pipeline, khả năng thực thi song song và những quy tắc riêng về thứ tự.

### `Iterator.forEachRemaining(Consumer<? super T>)` — Java 8+

~~~java
Iterator<String> it = List.of("An", "Bình", "Lan").iterator();
System.out.println(it.next()); // An.

it.forEachRemaining(System.out::println);
// In Bình rồi Lan; iterator hiện đã ở cuối.
~~~

`forEachRemaining` áp dụng action cho **các phần tử còn lại của chính iterator hiện tại**. Nó không tạo một iterator mới. Với iterator dùng một lần, lần gọi sau sẽ không còn phần tử nếu đã duyệt hết.

### `Iterable.spliterator()` — Java 8+

`spliterator()` trả về một `Spliterator<T>` dùng để duyệt phần tử, và có thể hỗ trợ chia công việc tùy implementation. Có thể tạo một stream tuần tự cho một đối tượng chỉ công khai `Iterable`:

~~~java
Iterable<Integer> source = new IntRange(1, 5);

long count = java.util.stream.StreamSupport
        .stream(source.spliterator(), false)
        .count();

System.out.println(count); // 4.
~~~

`Iterable` không có phương thức `stream()` trực tiếp; `Collection` mới cung cấp các phương thức `stream()` và `parallelStream()`. Nếu một lớp `Iterable` có đặc tính thứ tự/kích thước/splitting đặc biệt và hiệu năng quan trọng, có thể cân nhắc triển khai `spliterator()` phù hợp. Không phải mọi `Iterable` đều chia công việc hiệu quả cho xử lý song song.

## 10. Hành vi khi cấu trúc dữ liệu thay đổi

### Iterator *fail-fast* không thay thế đồng bộ

Nhiều iterator từ collection như `ArrayList` và `HashMap` có hành vi **fail-fast**: chúng có thể ném `ConcurrentModificationException` khi nhận thấy collection đã bị thay đổi cấu trúc ngoài cách được phép trong lúc duyệt. Điều này có thể xảy ra **ngay trong một luồng**, không chỉ khi có nhiều luồng.

Tuy nhiên, cơ chế phát hiện là **best effort**, không bảo đảm phát hiện mọi thay đổi; nó chỉ hỗ trợ phát hiện lỗi lập trình. Không được dùng ngoại lệ này làm giao thức đồng bộ hoặc kiểm tra tính đúng đắn khi đồng thời.

### Mỗi loại collection có hợp đồng iterator riêng

- `ArrayList`: iterator thường phát hiện thay đổi cấu trúc ngoài iterator theo cách fail-fast; hỗ trợ `Iterator.remove()`.
- `CopyOnWriteArrayList`: iterator duyệt một **snapshot** khi iterator được tạo; không phản ánh các thay đổi sau đó; các thao tác chỉnh sửa qua iterator như `remove()` không được hỗ trợ.
- `ConcurrentHashMap`: iterator thường có tính **weakly consistent**, có thể quan sát một phần các thay đổi đồng thời mà không yêu cầu snapshot cố định; thứ tự không được bảo đảm.
- `List.of(...)`: danh sách không thể sửa, nên thao tác chỉnh sửa (kể cả qua iterator) không được hỗ trợ.

Các collection chuyên dụng trên đều có ứng dụng hiện nay. Hãy dựa vào **tài liệu hợp đồng của implementation thực tế**, không suy ra chính sách đồng thời hay khả năng chỉnh sửa chỉ từ kiểu `Iterable<T>`.

## 11. Tài nguyên, tính lười và hợp đồng khi thiết kế API

### Duyệt lười tiết kiệm bộ nhớ nhưng có ràng buộc

`IntRange` không lưu toàn bộ dãy vào danh sách. Mỗi `next()` tính một giá trị mới, hữu ích khi dữ liệu lớn hoặc được sinh theo nhu cầu.

Nếu tự thiết kế một `Iterable<T>` đọc từ tệp, kết nối hoặc dữ liệu phân trang, hãy quyết định rõ:

1. Gọi `iterator()` nhiều lần có tạo được lượt đọc độc lập không?
2. Duyệt chưa hết có gây rò rỉ tài nguyên đang mở không?
3. Ai chịu trách nhiệm đóng tài nguyên và khi nào?
4. Có thể duyệt an toàn khi dữ liệu nguồn thay đổi không?
5. Việc gọi `hasNext()` và `next()` có thể tốn chi phí I/O, truy vấn từ xa hoặc ném ngoại lệ nào?

`Iterator` và `Iterable` **không tự mở rộng `AutoCloseable`**. Câu lệnh for-each không tự gọi `close()` khi thoát hoặc khi ném ngoại lệ. Với nguồn dữ liệu cần đóng, hãy thiết kế API quản lý vòng đời rõ ràng, ví dụ bao quanh nguồn ở một tài nguyên `AutoCloseable` và dùng `try-with-resources` ở phạm vi sở hữu tài nguyên. Đừng giả định `break` sẽ giải phóng kết nối.

### Kiểu dữ liệu và wildcard cho API chỉ đọc

Một phương thức chỉ cần duyệt các giá trị số có thể khai báo:

~~~java
static double sum(Iterable<? extends Number> values) {
    double total = 0.0;
    for (Number value : values) {
        total += value.doubleValue();
    }
    return total;
}
~~~

`Iterable<? extends Number>` cho phép truyền `List<Integer>`, `List<Double>` và những nguồn số khác. Đây là ứng dụng của nguyên tắc **Producer Extends**: nguồn cung cấp phần tử phù hợp với `Number`. Không cần yêu cầu `Iterable<Number>` vì generic của Java bất biến.

Nếu thuật toán chỉ quan sát các phần tử mà không cần biết kiểu cụ thể:

~~~java
static void printAll(Iterable<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
~~~

`Iterable<?>` diễn đạt ý định rõ ràng hơn việc tạo một tham số kiểu `<T>` chỉ dùng ở đúng một vị trí, khi không có mối quan hệ kiểu nào cần giữ.

## 12. Những lỗi và hiểu nhầm cần tránh

| Hiểu nhầm | Thực tế |
| --- | --- |
| “`Iterable` chính là iterator” | `Iterable` cung cấp `iterator()`; `Iterator` quản lý một lượt duyệt |
| “Mọi `Iterator` đều dùng được ở vế phải `:`” | For-each cần mảng hoặc `Iterable`; không nhận trực tiếp `Iterator` |
| “Có `iterator()` là đủ để dùng for-each” | Kiểu của biểu thức phải tương thích với `Iterable` |
| “Gọi for-each lần hai luôn duyệt lại từ đầu” | Chỉ đúng nếu `iterator()` cung cấp lượt duyệt mới/thích hợp; nguồn có thể một lần |
| “`hasNext()` tự di chuyển tới phần tử tiếp theo” | `hasNext()` hỏi còn phần tử; `next()` trả phần tử và tiến iterator |
| “`for (T x : list) { x = value; }` sửa phần tử của list” | Đổi biến vòng lặp không thay cấu trúc hoặc ô phần tử trong list |
| “`Iterator.remove()` luôn được hỗ trợ” | Đây là thao tác tùy chọn, có thể ném `UnsupportedOperationException` |
| “`ConcurrentModificationException` luôn xuất hiện khi sửa list sai cách” | Phát hiện fail-fast là best effort; không thể dựa vào nó làm bảo đảm |
| “For-each tự đóng nguồn tài nguyên” | Không có quy tắc tự đóng cho `Iterable`/`Iterator` |
| “`Map` trực tiếp foreach được như `List`” | Duyệt qua `entrySet()`, `keySet()` hoặc `values()` |

Một chi tiết dễ nhầm với biến vòng lặp:

~~~java
List<String> names = new ArrayList<>(List.of("An", "Lan"));

for (String name : names) {
    name = "Khác"; // Chỉ gán lại biến cục bộ của vòng lặp.
}

System.out.println(names); // [An, Lan].
~~~

Nếu muốn thay thế phần tử trong `List` theo điều kiện, hãy dùng `ListIterator.set(...)`, `List.replaceAll(...)` hoặc thao tác theo chỉ số phù hợp với hợp đồng collection. Với mảng, dùng phép gán thông qua chỉ số nếu mục tiêu là cập nhật ô mảng.

## 13. Bài tập thực hành

### Bài 1 — Dự đoán đầu ra

~~~java
List<String> items = List.of("A", "B", "C");
Iterator<String> it = items.iterator();

System.out.println(it.next());
System.out.println(it.hasNext());
it.forEachRemaining(System.out::println);
System.out.println(it.hasNext());
~~~

**Đáp án:** lần lượt in `A`, `true`, `B`, `C`, `false`. `forEachRemaining` tiếp tục từ vị trí hiện tại, không bắt đầu lại từ đầu.

### Bài 2 — Tự viết `Iterable<T>`

Xây dựng `Countdown implements Iterable<Integer>` nhận số `start` không âm và trả các giá trị `start, start-1, ..., 0`. Mỗi lần gọi `iterator()` phải trả một iterator độc lập.

Gợi ý:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Iterator<>() {
        private int current = start;

        @Override
        public boolean hasNext() {
            return current >= 0;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return current--;
        }
    };
}
~~~

Thử hai vòng for-each liên tiếp và kiểm tra cả hai có tạo ra cùng dãy số. Với `start = 0`, iterator trả đúng một giá trị `0` rồi kết thúc.

### Bài 3 — Chọn đúng công cụ khi lọc phần tử

Cho `ArrayList<Integer>` chứa `[1, 2, 3, 4, 5, 6]`. Hãy xóa các số chẵn bằng (a) `Iterator.remove()` và (b) `removeIf(x -> x % 2 == 0)`. Giải thích vì sao gọi `numbers.remove(x)` bên trong for-each có thể gây lỗi hoặc hành vi ngoài dự kiến.

### Bài 4 — Hiểu hợp đồng duyệt một lần

Với `Iterable<String> oneShot = () -> iteratorDuocTaoTruoc`, vòng for-each lần đầu đã đọc hết iterator. Điều gì xảy ra ở vòng lặp thứ hai? Hãy sửa thiết kế để mỗi `iterator()` tạo một iterator mới từ dữ liệu gốc nếu dữ liệu có thể đọc lại.

### Bài 5 — Thiết kế API nhận nhiều kiểu nguồn

Viết phương thức `static double sumPositive(Iterable<? extends Number> source)` chỉ cộng các phần tử có `doubleValue() > 0`, bỏ qua số không và số âm. Xác định chính sách `null` của phần tử đầu vào. Kiểm thử với `List<Integer>` và `List<Double>`. Giải thích vì sao không cần ép kiểu giữa hai loại danh sách.

## 14. Ghi nhớ

- **`Iterable<T>` là hợp đồng cung cấp cách duyệt** qua `iterator()`; **`Iterator<T>` là tiến trình duyệt cụ thể** qua `hasNext()` và `next()`.
- For-each trên `Iterable` dùng một iterator cho mỗi lần thực thi vòng lặp; với mảng, Java duyệt theo chỉ số và không yêu cầu mảng triển khai `Iterable`.
- Một lớp tự định nghĩa chỉ cần triển khai đúng `Iterable<T>` để hỗ trợ for-each; hãy tạo iterator có trạng thái độc lập nếu muốn dữ liệu được duyệt lại.
- Khi cần loại bỏ phần tử trong lúc duyệt một collection có thể sửa, cân nhắc `Iterator.remove()` hoặc `Collection.removeIf(...)`; tránh sửa cấu trúc trực tiếp ngoài iterator đang hoạt động.
- **Thứ tự duyệt, khả năng chỉnh sửa, việc phát hiện thay đổi đồng thời, tính lười và vòng đời tài nguyên** đều phụ thuộc loại dữ liệu và hợp đồng cụ thể.

Hiểu rõ sự phân công giữa `Iterable<T>` và `Iterator<T>` giúp bạn viết for-each đúng cách, xây dựng nguồn dữ liệu có thể duyệt theo yêu cầu và lựa chọn API Java hiện đại với những bảo đảm phù hợp.
