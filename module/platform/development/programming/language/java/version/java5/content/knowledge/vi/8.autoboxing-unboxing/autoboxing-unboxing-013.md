# Phân biệt `remove(int)` và `remove(Object)` của `List<Integer>`

Trong Java, `List<Integer>` có **hai phương thức cùng tên `remove` nhưng mang ý nghĩa khác nhau**: một phương thức xóa phần tử theo **vị trí**, phương thức còn lại xóa theo **giá trị**. Khi làm việc với `Integer`, việc tự động boxing/unboxing khiến hai cách gọi nhìn rất giống nhau, dễ tạo ra lỗi logic hoặc ngoại lệ lúc chạy.

Đây là một tình huống quan trọng của chủ đề **Boxing và unboxing** trong module `JAVA_VERSION_JAVA5`. Dù autoboxing và generics được giới thiệu từ Java 5, quy tắc chọn overload này vẫn áp dụng trong Java hiện đại và xuất hiện thường xuyên khi sử dụng Collections.

## 1. Hai overload khác nhau ở tham số, giá trị trả về và tác dụng

Với `List<E>`, hai khai báo có dạng:

```java
E remove(int index);       // Xóa phần tử ở vị trí index (đếm từ 0)
boolean remove(Object o);  // Xóa lần xuất hiện đầu tiên của phần tử bằng o
```

Khi `E` là `Integer`, có thể hiểu như sau:

| Cách gọi trên `List<Integer>` | Overload được chọn | Ý nghĩa | Giá trị trả về |
| --- | --- | --- | --- |
| `list.remove(2)` | `remove(int index)` | Xóa phần tử **ở chỉ số 2** | `Integer` vừa bị xóa |
| `list.remove(Integer.valueOf(2))` | `remove(Object o)` | Xóa **giá trị 2** đầu tiên, nếu có | `boolean`: có xóa được hay không |
| `list.remove((Object) 2)` | `remove(Object o)` | Boxing `2` thành `Integer` rồi tìm theo giá trị | `boolean` |
| `list.remove(null)` | `remove(Object o)` | Xóa phần tử `null` đầu tiên, nếu có | `boolean` |

**Lưu ý:** `remove(Object)` vẫn nhận tham số kiểu `Object`, kể cả khi danh sách có kiểu `List<Integer>`. Generics giới hạn kiểu phần tử được thêm và giúp kiểm tra kiểu lúc biên dịch; chúng không biến phương thức này thành `remove(Integer)`.

## 2. Ví dụ chạy được: xóa theo chỉ số khác với xóa theo giá trị

```java
import java.util.ArrayList;
import java.util.List;

public class RemoveIntegerDemo {
    public static void main(String[] args) {
        List<Integer> byIndex = new ArrayList<>(List.of(10, 20, 30, 20));
        Integer removedElement = byIndex.remove(2);

        System.out.println(removedElement); // 30
        System.out.println(byIndex);         // [10, 20, 20]

        List<Integer> byValue = new ArrayList<>(List.of(10, 20, 30, 20));
        boolean removed = byValue.remove(Integer.valueOf(20));

        System.out.println(removed);         // true
        System.out.println(byValue);         // [10, 30, 20]
    }
}
```

Ở ví dụ đầu, đối số `2` là `int`, nên Java gọi `remove(int)` để xóa **phần tử thứ ba** (`30`). Ở ví dụ sau, `Integer.valueOf(20)` có kiểu `Integer`, nên Java gọi `remove(Object)` để xóa **lần xuất hiện đầu tiên** của giá trị `20`; giá trị `20` còn lại vẫn được giữ.

`List.of(...)` được dùng để tạo dữ liệu ban đầu, sau đó bọc bằng `new ArrayList<>(...)` để có một danh sách cho phép xóa. Gọi trực tiếp `remove` trên danh sách không cho phép sửa đổi, chẳng hạn danh sách do `List.of(...)` tạo, sẽ ném `UnsupportedOperationException`.

## 3. Vì sao autoboxing/unboxing không tự chuyển `remove(2)` thành xóa giá trị?

Java xác định **overload tại thời điểm biên dịch**, dựa trên **kiểu của biểu thức truyền vào**. Nó không nhìn các giá trị bên trong danh sách để đoán người lập trình muốn xóa theo chỉ số hay theo giá trị.

Khi đối số là `int`:

```java
list.remove(2); // int -> remove(int): khớp trực tiếp
```

`remove(int)` áp dụng ngay mà không cần chuyển kiểu. Muốn gọi `remove(Object)`, Java phải boxing `int` thành `Integer` trước. Vì thế `remove(int)` được chọn.

Khi đối số là `Integer`:

```java
Integer target = 2;
list.remove(target); // Integer -> Object: mở rộng tham chiếu
```

`Integer` có thể được truyền cho tham số `Object` qua chuyển đổi tham chiếu (widening reference conversion) mà không cần unboxing. Ngược lại, `remove(int)` đòi hỏi unboxing `Integer` thành `int`. Theo quy tắc phân giải overload, Java xét các phương thức áp dụng được **không cần boxing/unboxing trước**, nên `remove(Object)` được chọn.

Ví dụ so sánh trực tiếp:

```java
List<Integer> first = new ArrayList<>(List.of(10, 20, 30));
int indexOrValue = 1;
first.remove(indexOrValue);          // Xóa theo chỉ số 1 -> [10, 30]

List<Integer> second = new ArrayList<>(List.of(10, 20, 30));
Integer indexOrValueBoxed = 1;
second.remove(indexOrValueBoxed);   // Tìm giá trị 1 -> false, danh sách giữ nguyên
```

Điều này cũng giải thích vì sao thay kiểu biến từ `int` sang `Integer` (hoặc ngược lại) có thể **thay đổi hành vi của chương trình**, mặc dù giá trị số vẫn giống nhau.

## 4. Lỗi phổ biến và cách xử lý

### 4.1. Muốn xóa giá trị nhưng vô tình truyền một `int`

```java
List<Integer> numbers = new ArrayList<>(List.of(5, 10, 15));

numbers.remove(10); // Sai mục đích: xóa chỉ số 10, không phải giá trị 10
                     // Ném IndexOutOfBoundsException
```

Đúng là:

```java
boolean removed = numbers.remove(Integer.valueOf(10));
System.out.println(removed); // true
System.out.println(numbers); // [5, 15]
```

`remove(int)` sẽ ném `IndexOutOfBoundsException` nếu chỉ số nằm ngoài phạm vi `0` đến `size() - 1`. `remove(Object)` trả về `false` khi không tìm thấy phần tử phù hợp, không ném ngoại lệ chỉ vì giá trị không tồn tại.

### 4.2. Muốn xóa theo chỉ số nhưng lại truyền một `Integer`

```java
List<Integer> numbers = new ArrayList<>(List.of(10, 20, 30));
Integer index = 1;

numbers.remove(index); // Tìm giá trị 1, không xóa phần tử ở chỉ số 1
```

Nếu thực sự muốn dùng biến `Integer` làm chỉ số, hãy chuyển nó thành `int` một cách tường minh:

```java
Integer index = 1;
Integer removed = numbers.remove(index.intValue()); // Xóa phần tử 20
```

Trong trường hợp này, `index` phải khác `null`, vì `index.intValue()` sẽ ném `NullPointerException` nếu biến không trỏ đến đối tượng nào. Với chỉ số, nên ưu tiên dùng `int` ngay từ đầu nếu không cần biểu diễn trạng thái vắng mặt.

### 4.3. Nhầm kiểu trả về của hai phương thức

```java
List<Integer> numbers = new ArrayList<>(List.of(4, 8, 12));

Integer removedAtIndex = numbers.remove(0);           // 4
boolean removedByValue = numbers.remove(Integer.valueOf(8)); // true
```

Hai phương thức trả về những thứ khác nhau: phần tử đã bị xóa và trạng thái có xóa được hay không. Ví dụ, `boolean found = numbers.remove(0)` **không biên dịch** đối với `List<Integer>` vì `remove(0)` trả về `Integer`, không phải `boolean`.

### 4.4. Chỉ xóa phần tử đầu tiên khi cần xóa tất cả

```java
List<Integer> numbers = new ArrayList<>(List.of(7, 9, 7, 7));

numbers.remove(Integer.valueOf(7)); // [9, 7, 7]
```

Nếu yêu cầu là xóa **mọi** phần tử có giá trị `7`, dùng `removeIf`:

```java
numbers.removeIf(value -> Integer.valueOf(7).equals(value));
System.out.println(numbers); // [9]
```

`removeIf` duyệt và loại bỏ mọi phần tử thỏa điều kiện. Biểu thức `Integer.valueOf(7).equals(value)` cũng an toàn nếu danh sách chứa `null`; trái lại, `value == 7` có thể gây `NullPointerException` do unboxing `value` khi nó là `null`. `removeIf` là API còn được dùng trong Java hiện đại, dù được bổ sung sau Java 5.

## 5. Các tình huống biên đáng kiểm tra

| Tình huống | Hành vi |
| --- | --- |
| `remove(0)` | Luôn yêu cầu xóa phần tử đầu danh sách, bất kể nó có giá trị gì. |
| `remove(Integer.valueOf(0))` | Tìm và xóa giá trị `0` đầu tiên, có thể trả về `false`. |
| `remove(-1)` | Gọi `remove(int)` và ném `IndexOutOfBoundsException`. |
| `remove(Integer.valueOf(-1))` | Gọi `remove(Object)`; chỉ xóa nếu có phần tử bằng `-1`. |
| `remove(null)` | Gọi `remove(Object)`; có thể xóa phần tử `null` trong danh sách cho phép chứa `null`. |
| `remove((Object) Integer.valueOf(2))` | Ép kiểu tường minh để thể hiện ý định xóa giá trị `2`. |

Với danh sách không cho phép thay đổi kích thước, như `Arrays.asList(...)`, thao tác xóa có thể ném `UnsupportedOperationException`; cần danh sách cho phép chỉnh sửa khi thực hành. Với `ArrayList`, xóa theo chỉ số còn phải dồn các phần tử phía sau về trước, nên thường có chi phí tuyến tính theo số phần tử phải dịch chuyển. Xóa theo giá trị thường phải tìm phần tử trước khi xóa.

## 6. Bài thực hành kiểm tra cách chọn overload

Hãy dự đoán kết quả trước khi chạy:

```java
import java.util.ArrayList;
import java.util.List;

public class RemoveQuiz {
    public static void main(String[] args) {
        List<Integer> values = new ArrayList<>(List.of(0, 1, 2, 1));

        System.out.println(values.remove(1));
        System.out.println(values);

        System.out.println(values.remove(Integer.valueOf(1)));
        System.out.println(values);

        System.out.println(values.remove(Integer.valueOf(99)));
        System.out.println(values);
    }
}
```

Kết quả:

```text
1
[0, 2, 1]
true
[0, 2]
false
[0, 2]
```

Giải thích: lệnh đầu xóa **phần tử ở chỉ số 1** và trả về chính phần tử vừa xóa (`1`). Lệnh thứ hai xóa **giá trị 1** còn lại và trả về `true`. Lệnh cuối tìm giá trị `99` không tồn tại nên trả về `false`, danh sách không đổi.

## 7. Quy tắc áp dụng khi viết code thực tế

1. **Xóa theo vị trí:** dùng `remove(int index)` với biến chỉ số kiểu `int` và kiểm tra phạm vi chỉ số khi cần.
2. **Xóa theo giá trị số:** dùng `remove(Integer.valueOf(value))` hoặc đối số có kiểu `Integer`/`Object` để thể hiện rõ overload mong muốn.
3. **Xóa mọi phần tử khớp điều kiện:** dùng `removeIf(...)` với predicate an toàn cho `null` nếu danh sách có thể chứa `null`.
4. **Khi review code:** đọc **kiểu tĩnh của đối số**, không chỉ nhìn giá trị số hoặc kiểu phần tử của `List<Integer>`. Đồng thời kiểm tra xem danh sách có hỗ trợ xóa hay không.

Việc hiểu đúng `remove(int)` và `remove(Object)` giúp tránh lỗi xóa nhầm phần tử, lỗi chỉ số vượt phạm vi và những thay đổi hành vi âm thầm khi refactor giữa `int` và `Integer`. Quy tắc này vẫn có ý nghĩa đối với Java hiện đại vì nó xuất phát từ cơ chế overload, boxing/unboxing và hợp đồng của Collections.
