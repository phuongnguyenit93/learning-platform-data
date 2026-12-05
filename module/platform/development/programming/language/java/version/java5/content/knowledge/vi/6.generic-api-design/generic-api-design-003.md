# Thiết kế hàm sao chép dữ liệu giữa các collection

## 1. Mục tiêu và bối cảnh

Khi xây dựng một thư viện Java, yêu cầu “sao chép dữ liệu từ collection A sang collection B” có thể chỉ nhiều hành vi khác nhau: **nối thêm** phần tử vào B, **ghi đè** các phần tử đã có trong B, hoặc **tạo một collection mới** từ A. Chọn đúng kiểu generic và hợp đồng thao tác sẽ giúp API vừa linh hoạt vừa an toàn.

Bài học nằm trong chương **Thiết kế API generic** của module `JAVA_VERSION_JAVA5`. Các nền tảng generic và wildcard từ Java 5 vẫn được sử dụng trong `Collection`, `List`, `Collections` và API Java hiện đại. Trọng tâm ở đây là cách **thiết kế hợp đồng sao chép hoàn chỉnh**, bao gồm chữ ký kiểu, hành vi thay đổi dữ liệu, ngoại lệ và giới hạn thực tế.

Sau bài học, bạn có thể:

- Phân biệt ba thao tác nối thêm, ghi đè và tạo bản sao khi thiết kế API.
- Viết chữ ký `<T> void appendAll(Iterable<? extends T>, Collection<? super T>)`, giải thích vì sao an toàn kiểu.
- Biết khi nào dùng trực tiếp `Collection.addAll`, `Collections.copy`, `new ArrayList<>(source)` hoặc `List.copyOf`.
- Xác định chính sách về collection không thể sửa, `null`, phần tử trùng, nguồn và đích có quan hệ cùng dữ liệu, lỗi giữa chừng.
- Giải thích “sao chép collection” thông thường là **sao chép tham chiếu phần tử**, không tự động sao chép sâu đối tượng.
- Dùng `Function` để chuyển đổi phần tử khi nguồn và kết quả phải mang các kiểu khác nhau.

## 2. Xác định nghĩa của “copy” trước khi viết code

Ba hợp đồng dưới đây khác nhau ngay cả khi tất cả đều mang tên “copy” trong giao tiếp thông thường:

| Nhu cầu | Hành vi | Công cụ phù hợp |
| --- | --- | --- |
| **Nối thêm (append)** | Giữ phần tử hiện có ở đích, thêm các phần tử từ nguồn | `Collection.addAll` hoặc hàm `appendAll` |
| **Ghi đè theo vị trí (replace)** | Thay giá trị ở các chỉ số đã có của danh sách đích | `Collections.copy` |
| **Tạo collection mới (snapshot)** | Tạo container độc lập với nguồn và nạp các phần tử nguồn | `new ArrayList<>(source)` hoặc hàm trả về `List<T>` |

Ví dụ với `source = [1, 2]` và `destination = [9, 9, 9]`:

~~~text
append:  destination = [9, 9, 9, 1, 2]
replace: destination = [1, 2, 9]
new copy: result = [1, 2]; destination vẫn [9, 9, 9]
~~~

**Quyết định công khai trong API:** Hàm có thay đổi collection được truyền vào không? Giá trị trả về là gì? Sau khi chạy, kích thước, thứ tự và các phần tử trùng được xử lý ra sao? Tên phương thức cần làm rõ hành vi đó.

## 3. Thiết kế chữ ký generic theo luồng dữ liệu

Xét yêu cầu: “Đọc phần tử từ nguồn và thêm từng phần tử vào đích”.

~~~java
public static <T> void appendAll(
        Iterable<? extends T> source,
        Collection<? super T> destination)
~~~

Đây là cách áp dụng nguyên tắc **PECS** (*Producer Extends, Consumer Super*) vào giao diện hàm sao chép:

- `source` **sản xuất** các phần tử được đọc dưới dạng `T`. Kiểu `Iterable<? extends T>` chấp nhận nguồn có phần tử `T` hoặc kiểu con của `T`.
- `destination` **tiêu thụ** các phần tử `T` qua `add`. Kiểu `Collection<? super T>` chấp nhận đích có phần tử kiểu `T` hoặc kiểu cha của `T`.
- `<T>` là **tham số kiểu của phương thức**, liên kết hai đầu bằng kiểm tra tại biên dịch.

Ví dụ quan hệ kiểu hợp lệ:

~~~java
List<Integer> integers = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>();
List<Object> objects = new ArrayList<>();

appendAll(integers, numbers); // Hợp lệ.
appendAll(integers, objects); // Hợp lệ.
~~~

`Integer` là kiểu con của `Number` và `Object` nên cả hai đích đều nhận được giá trị từ nguồn. Ngược lại:

~~~java
List<Object> arbitrary = List.of("Java", 10);
List<Integer> target = new ArrayList<>();

// appendAll(arbitrary, target); // Lỗi biên dịch.
~~~

Nguồn `Object` có thể chứa chuỗi hoặc bất kỳ đối tượng nào; không thể bảo đảm từng phần tử đều là `Integer` để đưa vào `List<Integer>`.

### Vì sao không khai báo hai tham số là `Collection<T>`?

~~~java
static <T> void tooNarrow(
        Collection<T> source,
        Collection<T> destination) {
    destination.addAll(source);
}
~~~

Về mặt suy luận kiểu, chữ ký trên có thể làm người dùng phải chọn một `T` chung mà hai kiểu collection cụ thể không thỏa được. Chẳng hạn, `Collection<Integer>` và `Collection<Number>` không thể cùng là `Collection<T>` với một `T` vì kiểu generic trong Java **bất biến** (*invariant*).

Với `<? extends T>` và `<? super T>`, hợp đồng diễn đạt chính xác điều hàm cần: **đọc được `T` từ nguồn và ghi được `T` vào đích**, không cần hai collection có cùng tham số kiểu.

### Vì sao `Iterable` ở nguồn, `Collection` ở đích?

`Iterable` chỉ đòi hỏi khả năng lặp, nên hàm có thể đọc từ nhiều loại nguồn khác ngoài `List`. `Collection` cung cấp phương thức `add` để nối thêm. Nếu thuật toán cần truy cập bằng chỉ số và ghi đè bằng `set`, hãy dùng `List` cho cả hai vai trò liên quan.

## 4. Xây dựng một hàm `appendAll` có hợp đồng rõ ràng

Phiên bản đơn giản có thể được viết:

~~~java
import java.util.Collection;
import java.util.Objects;

public static <T> void appendAll(
        Iterable<? extends T> source,
        Collection<? super T> destination) {
    Objects.requireNonNull(source, "source");
    Objects.requireNonNull(destination, "destination");
    for (T item : source) {
        destination.add(item);
    }
}
~~~

Đây là cấu trúc phù hợp nếu **bên gọi bảo đảm nguồn có thể duyệt an toàn trong khi thêm vào đích**. Hàm sử dụng vòng `for-each` vì nguồn có giao diện `Iterable`, đồng thời không ép kiểu thủ công.

### Những quyết định phải nêu trong hợp đồng

1. **Có thay đổi đích:** thêm lần lượt các phần tử; đích phải hỗ trợ `add`. Một collection không sửa được có thể ném `UnsupportedOperationException`.
2. **Thứ tự:** hàm thêm theo thứ tự iterator của nguồn. Kết quả quan sát được còn phụ thuộc loại đích, ví dụ `HashSet` không bảo đảm thứ tự lặp.
3. **Phần tử trùng:** `List` có thể chứa phần tử trùng; `Set` có thể từ chối phần tử đã có. `Collection.add` trả về `false` khi collection không thay đổi do thêm phần tử, tùy hợp đồng triển khai.
4. **Giá trị `null`:** hàm truyền nguyên giá trị từ nguồn. Đích có thể cho phép hoặc từ chối `null`. Cần xác định chính sách cụ thể nếu API yêu cầu không có `null`.
5. **Thất bại một phần:** nếu `add` ném ngoại lệ sau khi đã thêm vài phần tử, những thay đổi trước đó có thể vẫn tồn tại.
6. **Nguồn và đích liên quan nhau:** nếu đích cũng là nguồn hoặc hai collection là các view cùng dữ liệu nền, duyệt và thêm có thể gây `ConcurrentModificationException`, lặp không kết thúc hoặc hành vi không mong muốn tùy implementation. Cần một hợp đồng riêng cho trường hợp này.

Nếu hệ thống chỉ cần nối thêm từ một `Collection`, hãy ưu tiên API có sẵn:

~~~java
List<Integer> source = List.of(1, 2, 3);
List<Number> destination = new ArrayList<>();
destination.addAll(source);
~~~

Chữ ký của `Collection<E>.addAll` đã nhận `Collection<? extends E>` và thực hiện đúng nhu cầu nối thêm. Không cần tạo phương thức mới chỉ để bọc một lời gọi chuẩn nếu không bổ sung được hành vi có ý nghĩa.

## 5. Ghi đè vị trí hiện có: `Collections.copy`

Khi đích là **danh sách đã có các vị trí cần thay**, API chuẩn:

~~~java
public static <T> void copy(
        List<? super T> destination,
        List<? extends T> source);
~~~

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Integer> ids = List.of(7, 8, 9);
List<Number> target = new ArrayList<>(Arrays.asList(-1, -1, -1, 99));

Collections.copy(target, ids);
System.out.println(target); // [7, 8, 9, 99]
~~~

`Collections.copy` **không nối thêm** và không thay đổi kích thước đích. Nó ghi đè `source.size()` phần tử đầu tiên bằng thao tác phù hợp với `List.set`. Những phần tử phía sau, nếu có, vẫn giữ nguyên.

**Điều kiện:** `destination.size() >= source.size()`; nếu nhỏ hơn, phương thức ném `IndexOutOfBoundsException`. Một danh sách đích cũng cần hỗ trợ thao tác `set`. Danh sách chỉ hỗ trợ đọc có thể ném `UnsupportedOperationException`.

### Phân biệt kích thước với dung lượng

~~~java
List<Number> wrongSize = new ArrayList<>(3);
List<Integer> ids = List.of(7, 8, 9);

// Collections.copy(wrongSize, ids);
// Ném IndexOutOfBoundsException: wrongSize.size() == 0.
~~~

`new ArrayList<>(3)` tạo **dung lượng ban đầu** (*capacity*) để lưu tối đa vài phần tử trước khi cần mở rộng, nhưng kích thước (*size*) lúc đầu là `0`. Nếu muốn ghi đè ba vị trí, phải có ba phần tử trước; nếu muốn nối thêm vào danh sách rỗng, dùng `addAll`.

### Khi nào nên tự viết bản `replace`?

Chỉ nên có thêm phương thức nếu nghiệp vụ yêu cầu những hành vi khác biệt, ví dụ:

- Chỉ cho phép ghi đè khi đích chứa đủ vị trí và đáp ứng ràng buộc riêng.
- Sao chép vào một vùng chỉ số khác vị trí đầu tiên.
- Xử lý chuyển đổi phần tử hoặc thông báo lỗi theo hợp đồng của hệ thống.

Việc tự viết `for` + `set` không làm thuật toán tự động an toàn hơn `Collections.copy`. Đặc biệt phải xử lý trường hợp các danh sách hoặc view dùng chung dữ liệu nền; một API chung cần ghi rõ có hỗ trợ các trường hợp chồng lấn hay không.

## 6. Trả về một bản sao mới: chọn tính có thể sửa và null

Nếu mục tiêu là tạo ra collection mới, có thể viết:

~~~java
public static <T> List<T> toMutableList(Iterable<? extends T> source) {
    Objects.requireNonNull(source, "source");
    List<T> result = new ArrayList<>();
    for (T item : source) {
        result.add(item);
    }
    return result;
}
~~~

Phương thức nhận bất kỳ nguồn `Iterable` và tạo **`ArrayList` mới có thể sửa**, với các phần tử cùng kiểu được kiểm tra ở compile time.

~~~java
List<Integer> ids = List.of(1, 2, 3);
List<Number> numbers = toMutableList(ids);
numbers.add(4.5); // Hợp lệ: kết quả là List<Number> có thể sửa.
~~~

`T` có thể được suy luận là `Number` theo kiểu đích, còn nguồn `Integer` thỏa `? extends Number`. Những phần tử được sao chép vẫn là chính các đối tượng `Integer` ban đầu.

Nếu nguồn chắc chắn là `Collection<? extends T>`, có thể dùng constructor chuẩn:

~~~java
List<Integer> source = List.of(1, 2);
List<Number> copy = new ArrayList<>(source);
~~~

`new ArrayList<>(source)` đã nhận nguồn có phần tử kiểu con phù hợp, tạo một danh sách mới có thể sửa và không cần phương thức trợ giúp.

### Nếu muốn collection kết quả không sửa được

~~~java
List<Integer> source = new ArrayList<>(List.of(1, 2));
List<Integer> snapshot = List.copyOf(source);
source.add(3);

System.out.println(snapshot); // [1, 2]
// snapshot.add(4); // UnsupportedOperationException nếu gọi.
~~~

`List.copyOf` (Java 10+) trả về danh sách **không thể sửa** và giữ thứ tự phần tử ở thời điểm tạo. Nó **không cho phép phần tử `null`** trong nguồn. Với nguồn phù hợp, implementation có thể tái sử dụng một danh sách đã không thể sửa thay vì tạo đối tượng danh sách hoàn toàn mới; hợp đồng chính là kết quả không sửa được và không chịu thay đổi cấu trúc về sau của nguồn có thể sửa.

Lựa chọn giữa `new ArrayList<>(source)` và `List.copyOf(source)` nên dựa trên **hợp đồng mutability, khả năng chấp nhận null và quyền sở hữu dữ liệu**. Cả hai thường là *shallow copy*: nội dung phần tử có thể là tham chiếu tới cùng một đối tượng.

## 7. Ví dụ Java hoàn chỉnh: ba kiểu sao chép và một kiểu chuyển đổi

Đoạn sau biên dịch và chạy với JDK hiện đại, không cần thư viện bên ngoài.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.function.Function;

public final class CollectionCopyDesignDemo {
    private CollectionCopyDesignDemo() {}

    // Nối thêm: lấy T từ nguồn, đưa T vào đích.
    public static <T> void appendAll(
            Iterable<? extends T> source,
            Collection<? super T> destination) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(destination, "destination");
        if (source == destination) {
            throw new IllegalArgumentException(
                    "Nguồn và đích không được là cùng đối tượng");
        }
        for (T item : source) {
            destination.add(item);
        }
    }

    // Tạo một ArrayList mới có thể sửa.
    public static <T> List<T> toMutableList(
            Iterable<? extends T> source) {
        Objects.requireNonNull(source, "source");
        List<T> result = new ArrayList<>();
        for (T item : source) {
            result.add(item);
        }
        return result;
    }

    // Thay đổi kiểu phần tử theo hàm chuyển đổi.
    public static <S, R> List<R> mapToList(
            Iterable<? extends S> source,
            Function<? super S, ? extends R> mapper) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(mapper, "mapper");
        List<R> result = new ArrayList<>();
        for (S item : source) {
            result.add(mapper.apply(item));
        }
        return result;
    }

    public static void main(String[] args) {
        List<Integer> ids = List.of(7, 8, 9);

        // 1. Nối thêm vào Collection<Number>.
        List<Number> appended = new ArrayList<>(List.of(100));
        appendAll(ids, appended);
        System.out.println(appended); // [100, 7, 8, 9]

        // 2. Tạo một danh sách mới, không thay đổi nguồn.
        List<Number> copied = toMutableList(ids);
        copied.add(2.5);
        System.out.println(copied);   // [7, 8, 9, 2.5]
        System.out.println(ids);      // [7, 8, 9]

        // 3. Ghi đè các vị trí đầu tiên, đích phải đủ size.
        List<Number> replaced =
                new ArrayList<>(Arrays.asList(-1, -1, -1, 99));
        Collections.copy(replaced, ids);
        System.out.println(replaced); // [7, 8, 9, 99]

        // 4. Chuyển kiểu thành chuỗi trong quá trình sao chép.
        List<String> labels = mapToList(ids, id -> "ID-" + id);
        System.out.println(labels);   // [ID-7, ID-8, ID-9]
    }
}
~~~

Lưu đoạn mã vào `CollectionCopyDesignDemo.java` và chạy:

~~~bash
javac CollectionCopyDesignDemo.java
java CollectionCopyDesignDemo
~~~

Ví dụ dùng `List.of` (Java 9+) và `Function`, lambda (Java 8+) vì chúng vẫn thông dụng. Những quy tắc generic và wildcard làm nền tảng cho chữ ký đã có từ Java 5.

**Lưu ý về ví dụ `appendAll`:** Kiểm tra `source == destination` chỉ chặn tình huống cùng một instance được đưa vào cả hai tham số. Nếu hai view hoặc wrapper khác nhau lại cùng sửa một cấu trúc nền, kiểm tra ấy không phát hiện được. Hợp đồng của hàm vẫn yêu cầu nguồn ổn định trong khi đích được thêm dữ liệu.

## 8. Nếu cần biến đổi phần tử, đây là phép map chứ không chỉ copy

Một API sao chép thông thường giữ nguyên **các phần tử** về mặt tham chiếu hoặc giá trị. Nếu muốn đổi `Integer` sang `String`, hãy mô tả việc biến đổi tường minh:

~~~java
static <S, R> List<R> mapToList(
        Iterable<? extends S> source,
        java.util.function.Function<? super S, ? extends R> mapper)
~~~

Tham số kiểu và wildcard có vai trò rõ ràng:

1. `S` là kiểu nguồn; `R` là kiểu kết quả.
2. `Iterable<? extends S>` là **nguồn cung cấp** những đối tượng dùng được như `S`.
3. `Function<? super S, ? extends R>` **tiêu thụ** `S` rồi **cung cấp** `R`.
4. `List<R>` giữ thông tin kiểu kết quả: bên gọi nhận danh sách chuỗi nếu mapper trả `String`, không cần ép kiểu.

Phân biệt với **sao chép sâu**: mapper có thể tạo đối tượng độc lập nếu được viết như vậy, nhưng generic không tự tạo bản sao sâu. Ví dụ `Function.identity()` sẽ trả cùng tham chiếu; mapper khởi tạo bản sao đối tượng có thể tạo dữ liệu mới tùy logic.

## 9. Shallow copy, defensive copy và quyền sở hữu phần tử

Giả sử đối tượng lưu trong danh sách có trạng thái thay đổi được:

~~~java
final class Counter {
    int value;

    Counter(int value) {
        this.value = value;
    }
}

List<Counter> source = new ArrayList<>();
source.add(new Counter(1));

List<Counter> copy = new ArrayList<>(source);
copy.get(0).value = 99;

System.out.println(source.get(0).value); // 99
~~~

`source` và `copy` là hai **đối tượng danh sách khác nhau**, nhưng đều giữ tham chiếu tới **cùng một đối tượng `Counter`**. `List.copyOf(source)` cũng không tự sao chép sâu `Counter`.

Nếu API cần tách hoàn toàn trạng thái phần tử, phải định nghĩa cách nhân bản theo loại dữ liệu cụ thể, ví dụ:

~~~java
List<Counter> independent = mapToList(
        source, original -> new Counter(original.value));
~~~

Trong ví dụ này, mapper tạo `Counter` mới cho từng phần tử. Với object graph phức tạp, “deep copy” có thể cần xử lý tham chiếu vòng, đối tượng dùng chung, danh tính và tài nguyên hệ thống. Không có generic method đơn giản nào tự bảo đảm deep copy cho mọi `T`.

**Defensive copy** là biện pháp tách **cấu trúc collection** được công khai:

~~~java
final class Registry<T> {
    private final List<T> items;

    Registry(Collection<? extends T> input) {
        this.items = List.copyOf(input);
    }

    List<T> items() {
        return items;
    }
}
~~~

Ở đây, `Registry` lưu danh sách không sửa được, đồng thời ngăn sự thay đổi cấu trúc từ collection nguồn sau khi tạo. Nếu `T` là đối tượng mutable, người có tham chiếu đến phần tử vẫn có thể sửa trạng thái của phần tử đó. Do đó, không nên mô tả `Registry<T>` trên là “deeply immutable”.

## 10. Trường hợp biên: quyết định và kiểm soát rủi ro

### 10.1. Nguồn và đích cùng collection

~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));
// appendAll(values, values); // Bị hàm ví dụ chặn chủ động.
~~~

Thêm phần tử vào chính danh sách đang được duyệt thường làm iterator phát hiện thay đổi cấu trúc và ném `ConcurrentModificationException`. Nhưng không nên dựa vào ngoại lệ đó để làm cơ chế kiểm soát mọi thay đổi đồng thời: các iterator có hợp đồng khác nhau. Với `Set`, phần tử trùng có thể không làm cấu trúc thay đổi; điều này cũng không biến thao tác tự sao chép thành một hợp đồng API rõ ràng.

Nếu muốn **cho phép sao chép một collection vào chính nó**, trước tiên lấy snapshot của nguồn rồi append:

~~~java
List<Integer> values = new ArrayList<>(List.of(1, 2, 3));
List<Integer> snapshot = new ArrayList<>(values);
values.addAll(snapshot);

System.out.println(values); // [1, 2, 3, 1, 2, 3]
~~~

Snapshot bảo vệ quá trình duyệt khỏi thay đổi **do chính thao tác ghi vào đích** gây ra. Nó không tự giải quyết việc luồng khác thay đổi nguồn đồng thời.

### 10.2. Đích từ chối thao tác hoặc phần tử

~~~java
List<Integer> source = List.of(1, 2);
List<Number> destination = List.of(0, 0);

// destination.addAll(source); // UnsupportedOperationException.
~~~

Một `Collection<? super T>` được đảm bảo **hợp lệ về kiểu của `T`**; nó không được đảm bảo có thể sửa. `Set` có thể loại trùng; một số collection không chấp nhận `null`; một số collection có quy tắc hạn chế phần tử. Hợp đồng API cần ghi rõ những giới hạn mà mã phía gọi phải đáp ứng.

### 10.3. Lỗi giữa chừng và vấn đề atomicity

~~~java
for (T item : source) {
    destination.add(item); // Có thể thành công nhiều lần rồi mới thất bại.
}
~~~

Việc một phương thức có chữ ký generic đúng không làm thao tác **nguyên tử (atomic)**. Nếu thêm phần tử thứ tư thất bại, ba phần tử đầu có thể đã được ghi. Tương tự, `Collection.addAll` không mặc định cung cấp giao dịch cho mọi implementation.

Nếu yêu cầu tất cả hoặc không có thay đổi, hãy thiết kế cơ chế riêng, như làm việc trên bản sao tạm, kiểm tra điều kiện trước, rồi công bố kết quả mới thay vì sửa collection được truyền vào. Tuy nhiên, **sao chép tạm không làm một loạt `add` lên đích trở thành atomic**; muốn cập nhật nguyên tử cho dữ liệu chia sẻ cần cơ chế đồng bộ, thay thế tham chiếu hoặc giao dịch phù hợp với kiến trúc.

### 10.4. Nhiều luồng cùng truy cập

`List<T>`, wildcard và generic không cung cấp bảo đảm thread safety. Nếu luồng khác sửa `ArrayList` trong lúc đang duyệt, chương trình có thể thất bại hoặc cho kết quả không nhất quán. Chọn cấu trúc dữ liệu, snapshot và cách đồng bộ phù hợp nếu thao tác diễn ra đồng thời.

### 10.5. Giá trị `null` và collection đặc biệt

`ArrayList` cho phép phần tử `null`; `List.of` và `List.copyOf` từ chối `null`. Một hàm copy có thể chọn:

- **Giữ nguyên `null`** và để collection đích quyết định có chấp nhận hay không.
- **Từ chối `null`** ngay khi đọc phần tử bằng `Objects.requireNonNull`.
- **Bỏ qua `null`** nếu nghiệp vụ yêu cầu, nhưng phải ghi rõ vì đây là thao tác lọc dữ liệu.

Không nên âm thầm thay đổi chính sách `null` chỉ vì chuyển từ API này sang API khác.

## 11. Hiệu năng và lựa chọn API tiêu chuẩn

Độ phức tạp của quá trình đọc và thêm `n` phần tử thường là **O(n)** nếu thao tác `add` ở đích có chi phí trung bình O(1), chẳng hạn `ArrayList` được nối thêm tuần tự (với chi phí mở rộng bộ nhớ tính theo trung bình). Nếu dùng cấu trúc có chi phí `add` khác, tổng chi phí sẽ thay đổi; generic không quyết định hiệu năng của collection.

Khi mục tiêu là tạo danh sách mới từ `Collection` có sẵn, `new ArrayList<>(source)` là biểu thức rõ ràng và thường thuận lợi vì implementation có thể tận dụng kích thước và khả năng sao chép từ collection. Không nên viết lại vòng lặp chỉ để “tối ưu” khi chưa có yêu cầu riêng.

| Bài toán | API chuẩn nên kiểm tra trước |
| --- | --- |
| Nối thêm từ một `Collection<? extends E>` | `destination.addAll(source)` |
| Ghi đè các vị trí đầu tiên trong hai `List` | `Collections.copy(destination, source)` |
| Tạo danh sách mới có thể sửa từ `Collection` | `new ArrayList<>(source)` |
| Tạo danh sách kết quả không sửa được, không chứa `null` | `List.copyOf(source)` |
| Chỉ đọc từ `Iterable` rồi append sang `Collection` | Hàm trợ giúp với PECS nếu API chuẩn chưa đáp ứng |
| Biến đổi phần tử trước khi thu về danh sách | `Function`/`map` hoặc pipeline Stream phù hợp |

Ngoài các API generic có từ Java 5, Java hiện đại có `Stream.map` và `Stream.toList` (Java 16+) để tạo danh sách kết quả không sửa được từ một pipeline. Việc chọn Stream hay vòng lặp nên dựa trên yêu cầu về khả năng đọc, dễ bảo trì và cách xử lý dữ liệu; không có quy tắc rằng Stream luôn nhanh hơn.

## 12. Checklist đánh giá một hàm sao chép generic

Trước khi công khai hàm trong thư viện, trả lời rõ:

1. **Hợp đồng copy là gì?** Nối thêm, ghi đè vị trí hay trả collection mới?
2. **Luồng kiểu có chính xác không?** Nguồn là `<? extends T>`, đích là `<? super T>` khi cần; có giữ được quan hệ kiểu giữa hai tham số?
3. **Hợp đồng thay đổi dữ liệu ra sao?** Đích phải hỗ trợ `add` hoặc `set`? Có giữ được thứ tự và phần tử trùng không?
4. **Nguồn/đích có thể chia sẻ dữ liệu không?** API có cho phép hoặc phát hiện trường hợp cùng instance, view và alias không?
5. **Chính sách null và lỗi thế nào?** Ghi rõ exception có thể xảy ra và việc cập nhật một phần.
6. **Bản sao sâu hay nông?** Nếu phần tử mutable, đối tượng mới và đối tượng nguồn có còn dùng chung tham chiếu không?
7. **Có API chuẩn thay thế không?** Chỉ tạo abstraction riêng khi nó thể hiện thêm một hợp đồng hữu ích.
8. **Có yêu cầu truy cập đồng thời không?** Generic không tự đáp ứng tính đồng thời hoặc tính nguyên tử.

## 13. Bài tập thực hành

### Bài 1 — Dự đoán kết quả

~~~java
List<Integer> source = List.of(1, 2);
List<Number> target = new ArrayList<>(List.of(9, 9, 9));

target.addAll(source);
System.out.println(target); // (A)

Collections.copy(target, source);
System.out.println(target); // (B)
~~~

**Đáp án:** (A) là `[9, 9, 9, 1, 2]` vì `addAll` nối thêm. (B) là `[1, 2, 9, 1, 2]` vì `Collections.copy` chỉ ghi đè hai vị trí đầu.

### Bài 2 — Kiểm tra chữ ký kiểu

Với:

~~~java
List<Integer> ids = List.of(1, 2);
List<Number> numbers = new ArrayList<>();
List<String> words = new ArrayList<>();

appendAll(ids, numbers); // (1)
// appendAll(ids, words); // (2)
~~~

(1) hợp lệ. (2) không biên dịch vì `Integer` không thể thêm an toàn vào `List<String>`. Hãy giải thích bằng `? extends T` / `? super T` và xác định kiểu `T` phù hợp cho lời gọi (1).

### Bài 3 — Collection không cho phép sửa

Tạo một `List<Integer>` từ `List.of(1, 2, 3)` rồi thử dùng `Collections.copy` để ghi vào danh sách ấy. Vì sao chữ ký generic đúng nhưng thao tác vẫn thất bại khi chạy? **Gợi ý:** `List.of` trả về danh sách không thể sửa; `Collections.copy` cần đích hỗ trợ `set`.

### Bài 4 — Thiết kế hàm sao chép có biến đổi

Viết:

~~~java
static <S, R> void transformInto(
        Iterable<? extends S> source,
        Collection<? super R> destination,
        java.util.function.Function<? super S, ? extends R> mapper) {
    // Viết phần kiểm tra đầu vào và vòng lặp.
}
~~~

Kiểm thử `List<Integer>` với hàm `id -> "ID-" + id` và đích `Collection<CharSequence>`. Phân tích nếu mapper ném ngoại lệ ở phần tử thứ ba: hai phần tử trước có thể đã được thêm chưa?

### Bài 5 — Đề xuất thiết kế khi có đối tượng mutable

Một API trả `List<Customer>` từ danh sách nội bộ nhưng không cho phép người gọi thay đổi dữ liệu nội bộ. Giải thích vì sao chỉ dùng `List.copyOf` có thể chưa đủ nếu `Customer` mutable. Hãy đề xuất chuyển sang dữ liệu đầu ra bất biến hoặc tạo bản sao độc lập cho từng `Customer` trước khi trả về.

## 14. Ghi nhớ

- **Thiết kế hàm sao chép bắt đầu từ hợp đồng hành vi:** nối thêm, ghi đè hoặc tạo collection mới.
- **`<T>` kết hợp `? extends T` cho nguồn và `? super T` cho đích** cho phép sao chép an toàn từ collection phần tử kiểu con sang collection phần tử kiểu cha phù hợp.
- **`addAll`, `Collections.copy`, `new ArrayList<>(source)` và `List.copyOf` có hành vi khác nhau**; cần chọn đúng theo nhu cầu thay đổi dữ liệu, kích thước đích và khả năng sửa.
- **Generic bảo đảm quan hệ kiểu ở compile time**, không tự quyết định tính đồng thời, atomicity, cách xử lý `null` hay mức sao chép sâu.
- **Sao chép collection thường là shallow copy**: cấu trúc collection có thể độc lập, còn phần tử là những tham chiếu được chia sẻ.

Khi có thể, hãy sử dụng API chuẩn của Java; khi cần xây dựng hàm chung riêng, biểu diễn chính xác luồng dữ liệu bằng generic và mô tả rõ các giới hạn vận hành để người gọi sử dụng an toàn.
