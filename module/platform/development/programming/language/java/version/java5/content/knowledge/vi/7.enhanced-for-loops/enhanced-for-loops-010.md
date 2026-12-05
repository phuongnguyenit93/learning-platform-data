# ConcurrentModificationException và việc sửa collection trong lúc duyệt

Vòng lặp **for-each** (*enhanced for*) được đưa vào Java 5 để duyệt mảng và các đối tượng triển khai `Iterable` bằng cú pháp ngắn gọn. Trong Java hiện đại, đây vẫn là lựa chọn phổ biến khi xử lý `List`, `Set`, `Map.entrySet()` và những cấu trúc tương tự. Một lỗi đặc biệt dễ gặp là **`ConcurrentModificationException` (CME)** khi chương trình thay đổi cấu trúc của một collection trong lúc iterator đang duyệt collection đó.

Điểm quan trọng là tên ngoại lệ có chữ *Concurrent*, nhưng **không nhất thiết có nhiều luồng**. Ngay trong một luồng, việc dùng `list.remove(...)` bên trong vòng lặp for-each trên chính danh sách ấy cũng có thể gây CME. Ngược lại, không phải mọi thay đổi khi duyệt đều gây CME: thay đổi giá trị phần tử, dùng phương thức của chính iterator, hoặc chọn collection có hợp đồng duyệt khác có thể hợp lệ.

Bài học này tập trung vào những cơ chế từ Java 5 **vẫn còn áp dụng** và các lựa chọn hiện đại như `removeIf` (Java 8), `CopyOnWriteArrayList`, `ConcurrentHashMap`. Mục tiêu là hiểu **điều gì đang bị thay đổi**, **ai quản lý iterator**, **hợp đồng của collection cho phép thao tác nào** và **nên dùng cách nào để sửa dữ liệu an toàn**.

## 1. Hiện tượng: lỗi ngay trong một luồng

Xét danh sách tên cần loại bỏ các phần tử có tiền tố `"Tạm"`:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("An");
names.add("Tạm-01");
names.add("Bình");
names.add("Chi");

for (String name : names) {
    if (name.startsWith("Tạm")) {
        names.remove(name); // Sửa trực tiếp collection đang được iterator duyệt
    }
}
```

Với `ArrayList` thông thường, sau khi `names.remove(name)` thay đổi cấu trúc danh sách, iterator của vòng for-each có thể phát hiện trạng thái đã thay đổi và ném:

```text
java.util.ConcurrentModificationException
```

Không có thread phụ nào trong ví dụ. Vấn đề là **thao tác `remove` đi vòng qua iterator đang duyệt**. Lỗi thường xuất hiện khi iterator cố lấy phần tử kế tiếp, không nhất thiết tại chính lời gọi `names.remove(...)`.

**Không nên dùng việc chương trình có ném CME hay không để kết luận rằng thao tác sửa là an toàn.** Bộ phát hiện lỗi thường hoạt động theo cơ chế *fail-fast* trên cơ sở *best effort*; một số kiểu sửa hoặc một số thời điểm kết thúc vòng lặp có thể không kích hoạt ngoại lệ dù mã đã vi phạm hợp đồng duyệt.

## 2. Vì sao for-each liên quan đến `Iterator`?

Đối với một `Iterable<T>`, vòng for-each:

```java
for (String item : names) {
    System.out.println(item);
}
```

được hiểu gần tương đương:

```java
for (java.util.Iterator<String> it = names.iterator(); it.hasNext(); ) {
    String item = it.next();
    System.out.println(item);
}
```

Trình biên dịch tạo và sử dụng iterator ở bên trong cú pháp for-each. Vì thế, phần thân vòng lặp **không có biến `it` để gọi `it.remove()`**.

Luồng thực thi có thể hình dung:

```text
          names.iterator()
                │
                ▼
       iterator có trạng thái duyệt
                │
                ▼
      hasNext() / next() ─────► phần tử hiện tại
                │                     │
                │                     └── names.remove(...) trực tiếp
                │                                  │
                │                           cấu trúc names đổi
                │                                  │
                └──────── next() tiếp theo ◄───────┘
                                  │
                  iterator fail-fast có thể ném CME
```

Với **mảng**, enhanced for có cách hoạt động khác: duyệt qua chỉ số, không sử dụng `Iterator` của collection. Mảng có kích thước cố định; thay đổi giá trị ô mảng trong khi duyệt không gây `ConcurrentModificationException` từ iterator:

```java
int[] values = {1, 2, 3};
for (int value : values) {
    values[0] = 99; // Không có iterator fail-fast của collection
    System.out.println(value);
}
```

Ví dụ trên không minh họa cách xử lý dữ liệu nên dùng trong mọi trường hợp, nhưng giúp phân biệt **for-each trên mảng** với **for-each trên Iterable**. Nếu cần cập nhật mảng theo vị trí, vòng `for` có chỉ số thường rõ ý nghĩa hơn.

## 3. “Structural modification” là gì?

Trong những collection như `ArrayList`, **thay đổi cấu trúc** (*structural modification*) thường bao gồm thao tác làm thay đổi số phần tử hoặc tác động đến cấu trúc duyệt. Các ví dụ điển hình:

| Thao tác trên `ArrayList` đang được for-each duyệt | Có thay đổi cấu trúc? | Tác động điển hình |
| --- | --- | --- |
| `list.add(value)` | Có | Iterator fail-fast có thể ném CME. |
| `list.remove(index)` / `list.remove(value)` khi thực sự xóa phần tử | Có | Iterator fail-fast có thể ném CME. |
| `list.clear()` khi làm thay đổi nội dung | Có | Iterator fail-fast có thể ném CME. |
| `list.set(index, newValue)` | Không đổi số lượng, thường không phải structural modification của `ArrayList` | Thường không gây CME chỉ vì gọi `set`. |
| Đọc `list.get(index)` / `list.size()` | Không | Không sửa collection. |
| Sửa thuộc tính của một đối tượng đang nằm trong `List` | Không phải sửa cấu trúc của bản thân `List` | Không mặc nhiên gây CME; có thể phát sinh vấn đề khác về dữ liệu. |
| `Iterator.remove()` trên chính iterator đang duyệt | Đúng cách thay đổi qua iterator | Hợp lệ nếu iterator hỗ trợ `remove` và tuân thủ trình tự gọi. |

**Không thể suy diễn bảng này cho mọi collection.** Mỗi implementation có thể có cách duyệt và hợp đồng riêng. Với `HashMap`, thêm hoặc xóa ánh xạ thường là thay đổi cấu trúc; thay giá trị của một khóa đã có thường không làm tăng số ánh xạ. Với `LinkedHashMap` ở chế độ thứ tự truy cập (*access order*), ngay cả việc truy cập một mục có thể thay đổi thứ tự duyệt và ảnh hưởng iterator.

Đổi **trạng thái bên trong phần tử** cũng có rủi ro: nếu một đối tượng đã nằm trong `HashSet` hoặc được dùng làm khóa `HashMap`, sửa những trường tham gia `equals`/`hashCode` có thể làm hỏng khả năng tìm kiếm bằng khóa. CME không phải công cụ phát hiện vấn đề ấy.

## 4. Cách sửa đúng khi cần xóa: `Iterator.remove()`

Khi cần **vừa duyệt vừa xóa phần tử hiện tại**, hãy lấy iterator tường minh và dùng phương thức `remove()` của chính nó:

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class IteratorRemoveDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Tạm-01");
        names.add("Bình");
        names.add("Tạm-02");

        for (Iterator<String> it = names.iterator(); it.hasNext(); ) {
            String name = it.next();
            if (name.startsWith("Tạm")) {
                it.remove();
            }
        }

        System.out.println(names); // [An, Bình]
    }
}
```

Ở đây `it.remove()` loại bỏ **phần tử cuối cùng mà `it.next()` đã trả về**. Iterator biết mình vừa thực hiện thay đổi và cập nhật trạng thái nội bộ phù hợp, nên tiếp tục duyệt đúng cách nếu collection hỗ trợ thao tác.

Điều kiện sử dụng:

1. Phải gọi `next()` thành công trước `remove()`.
2. Không được gọi `remove()` lần thứ hai cho cùng lần `next()` nếu chưa có bước duyệt tiếp theo; nếu vi phạm sẽ nhận `IllegalStateException`.
3. Không phải iterator nào cũng hỗ trợ `remove()`; nếu không hỗ trợ, lời gọi có thể ném `UnsupportedOperationException`.
4. Không thực hiện thêm một thay đổi cấu trúc trực tiếp trên collection trong lúc vẫn dùng iterator đó, trừ khi hợp đồng implementation cho phép.

Ví dụ sử dụng sai:

```java
Iterator<String> it = names.iterator();
// it.remove(); // IllegalStateException: chưa gọi next().

if (it.hasNext()) {
    it.next();
    it.remove();
    // it.remove(); // IllegalStateException: đã remove sau lần next() này.
}
```

**Khi cần xóa trong một vòng for-each hiện có**, thông thường hãy chuyển chính vòng đó sang iterator tường minh. Không tạo một iterator phụ rồi xóa bằng iterator phụ trong khi vẫn để vòng for-each ban đầu tiếp tục chạy: hai iterator không tự đồng bộ trạng thái duyệt cho nhau.

## 5. Cách hiện đại cho bài toán lọc: `removeIf` từ Java 8

Nếu yêu cầu chỉ là **loại bỏ mọi phần tử thỏa một điều kiện**, `Collection.removeIf(Predicate)` thường rõ ràng hơn vòng lặp thủ công:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("An", "Tạm-01", "Bình", "Tạm-02"));

names.removeIf(name -> name.startsWith("Tạm")); // Java 8+
System.out.println(names); // [An, Bình]
```

`removeIf` có từ **Java 8**, trong khi for-each và `Iterator.remove()` có trước đó. Với `ArrayList` trong các JDK hiện đại, `removeIf` có triển khai riêng giúp lọc hiệu quả, nhất là khi cần xóa nhiều phần tử.

### 5.1. Không sửa cùng collection ngay bên trong predicate

Ví dụ sau tạo ra thao tác có tác động phụ khó kiểm soát:

```java
// KHÔNG NÊN:
// names.removeIf(name -> {
//     names.add("Mới");
//     return name.startsWith("Tạm");
// });
```

Predicate dùng cho `removeIf` nên chỉ **quyết định phần tử có cần xóa hay không**. Việc tự `add`/`remove` trên cùng collection từ bên trong predicate là can thiệp vào quá trình duyệt/lọc, có thể dẫn đến CME hoặc hành vi không đáp ứng kỳ vọng. Nếu cần thêm phần tử mới dựa trên kết quả, hãy thu thập chúng riêng và thêm sau khi kết thúc bước lọc.

### 5.2. `removeIf` không làm collection trở nên chỉnh sửa được

```java
List<String> fixed = Arrays.asList("A", "B"); // Kích thước cố định
// fixed.removeIf(s -> s.equals("A")); // UnsupportedOperationException
```

`Arrays.asList` cho phép thay thế phần tử qua `set` nhưng không hỗ trợ xóa làm thay đổi kích thước. Tương tự, các danh sách không sửa được từ `List.of(...)` (**Java 9+**) không phù hợp với thao tác xóa.

Nếu cần xử lý một nguồn không sửa được, tạo danh sách kết quả mới hoặc sao chép sang `ArrayList` rồi gọi `removeIf`.

## 6. Khi cần thay thế hoặc chèn phần tử: `ListIterator`

`Iterator.remove()` chỉ giải quyết thao tác xóa phần tử được duyệt. Với `List`, `ListIterator<E>` còn hỗ trợ thay thế `set(E)`, thêm `add(E)` và duyệt theo hai chiều, tùy khả năng của danh sách.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> tasks = new ArrayList<String>(
        Arrays.asList("build", "review"));

ListIterator<String> it = tasks.listIterator();
while (it.hasNext()) {
    String task = it.next();

    if ("build".equals(task)) {
        it.set("build:done");     // Thay thế phần tử vừa đọc.
        it.add("test");           // Chèn đúng cách thông qua iterator.
    }
}

System.out.println(tasks); // [build:done, test, review]
```

`ListIterator` theo dõi vị trí duyệt nên các thao tác `set` và `add` của nó có hợp đồng phù hợp với lần duyệt hiện tại.

| Mong muốn | API thông dụng | Điều kiện |
| --- | --- | --- |
| Xóa phần tử đang duyệt | `Iterator.remove()` | Iterator hỗ trợ xóa; đã có `next()`/`previous()` phù hợp. |
| Thay phần tử vừa duyệt | `ListIterator.set(E)` | Iterator hỗ trợ thay thế và tuân thủ trạng thái gọi. |
| Chèn phần tử tại vị trí iterator | `ListIterator.add(E)` | Danh sách/iterator hỗ trợ thêm. |
| Xóa theo một predicate | `Collection.removeIf(...)` | Java 8+; collection hỗ trợ xóa. |
| Tạo dữ liệu đã biến đổi mà không sửa nguồn | Duyệt và ghi vào collection mới | Phù hợp khi muốn giữ dữ liệu nguồn. |

Không gọi `list.add(...)` trực tiếp thay cho `it.add(...)` khi `it` đang duyệt `list` và collection có iterator fail-fast. Dù nhìn giống nhau về kết quả mong muốn, hai phương thức không có cùng cơ chế cập nhật trạng thái iterator.

## 7. Thay giá trị có khác thay cấu trúc không?

Trong `ArrayList`, `set(index, value)` thay một phần tử tại vị trí có sẵn, không thay đổi kích thước danh sách. Ví dụ:

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("a", "b", "c"));

int index = 0;
for (String value : values) {
    values.set(index, value.toUpperCase());
    index++;
}
System.out.println(values); // [A, B, C]
```

Đoạn mã này hoạt động với `ArrayList` vì việc `set` không phải thay đổi cấu trúc theo hợp đồng của nó. Tuy nhiên, cách viết này buộc người đọc theo dõi hai trạng thái `value` và `index`, trong khi vòng chỉ số đơn giản hơn:

```java
for (int i = 0; i < values.size(); i++) {
    values.set(i, values.get(i).toLowerCase());
}
```

Với Java 8+, `List.replaceAll(UnaryOperator)` thể hiện trực tiếp ý định thay thế từng phần tử:

```java
values.replaceAll(String::toUpperCase); // Java 8+
```

Những thao tác này vẫn có thể ném `UnsupportedOperationException` trên danh sách không hỗ trợ thay thế, và tính đúng đắn còn phụ thuộc vào khả năng truy cập đồng thời. Không nên coi “không thay số phần tử” là bảo đảm tuyệt đối rằng mọi iterator của mọi implementation đều hoạt động giống `ArrayList`.

### 7.1. Vòng for-each không tự thay phần tử trong collection

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("a", "b"));

for (String value : values) {
    value = value.toUpperCase(); // Chỉ gán biến cục bộ value.
}
System.out.println(values); // [a, b]
```

Biến `value` là biến cục bộ nhận giá trị của phần tử trong lần duyệt. Gán lại biến đó **không gọi `List.set`** và không cập nhật phần tử nguồn. Với kiểu tham chiếu mutable, việc gọi phương thức sửa trạng thái trên chính đối tượng phần tử có thể làm đối tượng thay đổi; đó là thao tác khác với gán lại biến vòng lặp.

## 8. Vòng for theo chỉ số: linh hoạt nhưng cần tránh bỏ sót

Một cách xóa phần tử của `ArrayList` là dùng chỉ số, nhưng xóa làm các phần tử phía sau **dịch sang trái**. Vòng sau dễ bỏ sót:

```java
List<Integer> numbers = new ArrayList<Integer>(
        Arrays.asList(2, 4, 5));

for (int i = 0; i < numbers.size(); i++) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}

System.out.println(numbers); // [4, 5] — số 4 bị bỏ sót.
```

Sau khi xóa `2` ở chỉ số 0, `4` chuyển về chỉ số 0; nhưng vòng tăng `i` lên 1, nên không kiểm tra lại `4`.

Nếu thật sự cần vòng chỉ số, có thể điều chỉnh:

```java
for (int i = 0; i < numbers.size(); ) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i); // Không tăng i sau khi xóa.
    } else {
        i++;
    }
}
```

Hoặc duyệt từ cuối về đầu:

```java
for (int i = numbers.size() - 1; i >= 0; i--) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}
```

Các cách trên không dùng iterator nên không tự phát sinh CME vì vi phạm iterator trong **chính vòng đó**; tuy nhiên, chúng vẫn có thể sai nếu collection đồng thời bị luồng khác thay đổi mà không có hợp đồng đồng bộ phù hợp. Với yêu cầu lọc đơn giản, `removeIf` vẫn dễ đọc hơn.

Về hiệu năng, `ArrayList.remove(index)` thường phải dời các phần tử phía sau. Nếu xóa nhiều phần tử, thuật toán xóa từng lần có thể tốn chi phí đáng kể; `removeIf` hoặc lọc sang danh sách mới thường phù hợp hơn. Không áp đặt cùng một kết luận độ phức tạp cho mọi loại `List`.

## 9. Duyệt `Set` và `Map`: quy tắc vẫn tương tự

Không chỉ `ArrayList`, nhiều iterator của `HashSet`, `HashMap` và `LinkedHashMap` cũng dùng cách phát hiện thay đổi cấu trúc kiểu fail-fast.

### 9.1. Xóa phần tử khỏi `Set`

```java
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

Set<String> tags = new HashSet<String>();
tags.add("java");
tags.add("temporary");
tags.add("collections");

for (Iterator<String> it = tags.iterator(); it.hasNext(); ) {
    String tag = it.next();
    if ("temporary".equals(tag)) {
        it.remove();
    }
}
```

`HashSet` không bảo đảm thứ tự duyệt, nhưng thao tác xóa qua iterator vẫn phù hợp với hợp đồng của nó. Từ Java 8, có thể dùng:

```java
tags.removeIf(tag -> "temporary".equals(tag));
```

### 9.2. Xóa ánh xạ khỏi `Map`

`Map` không trực tiếp triển khai `Iterable`; ta duyệt các *view* như `entrySet()`, `keySet()` hoặc `values()`. Khi cần xóa mục theo điều kiện ở cả khóa và giá trị:

```java
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;

Map<String, Integer> stock = new HashMap<String, Integer>();
stock.put("pen", 5);
stock.put("paper", 0);
stock.put("folder", 2);

for (Iterator<Map.Entry<String, Integer>> it =
        stock.entrySet().iterator(); it.hasNext(); ) {
    Map.Entry<String, Integer> entry = it.next();
    if (entry.getValue() == 0) { // Integer được unbox thành int.
        it.remove();            // Xóa ánh xạ mà iterator vừa trả về.
    }
}

System.out.println(stock.containsKey("paper")); // false
```

Tránh cách sau khi dùng iterator fail-fast:

```java
// for (String key : stock.keySet()) {
//     if (key.equals("paper")) {
//         stock.remove(key); // Sửa trực tiếp Map qua một view đang được duyệt.
//     }
// }
```

Từ Java 8, với các map có `entrySet()` hỗ trợ loại bỏ, có thể viết:

```java
stock.entrySet().removeIf(e -> e.getValue() == 0); // Java 8+
```

### 9.3. Thay giá trị của khóa đã có

Đối với `HashMap`, thay **giá trị** của một khóa đã tồn tại không phải thay đổi số ánh xạ:

```java
for (Map.Entry<String, Integer> entry : stock.entrySet()) {
    entry.setValue(entry.getValue() + 1);
}
```

Đây là một cách hợp lý để cập nhật giá trị qua từng `Map.Entry` khi implementation hỗ trợ `setValue`. Với Java 8+, `Map.replaceAll((key, value) -> ...)` cũng có thể diễn đạt thao tác cập nhật.

Không áp dụng máy móc với mọi `Map`: một số map không cho sửa, map sắp xếp theo thứ tự truy cập có ngữ nghĩa duyệt riêng, và việc các luồng khác cùng ghi vẫn phải tuân thủ hợp đồng đồng thời của collection.

## 10. Cần phân biệt `ConcurrentModificationException` với an toàn đa luồng

Trong các collection như `ArrayList` và `HashMap`, iterator fail-fast thường so sánh trạng thái cấu trúc dự kiến với trạng thái hiện tại của collection. Trong cách triển khai của `ArrayList`, một bộ đếm thay đổi cấu trúc như `modCount` được dùng để phát hiện trường hợp không khớp.

Đó là **cơ chế phát hiện lỗi khi sử dụng iterator**, không phải một cơ chế khóa, giao dịch hoặc kiểm tra mọi cuộc đua dữ liệu.

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| CME chỉ xảy ra khi hai thread sửa dữ liệu cùng lúc. | Sai | Một thread tự gọi `list.remove` khi đang for-each cũng có thể gây CME. |
| Không thấy CME nghĩa là chương trình an toàn khi nhiều thread cùng truy cập. | Sai | Fail-fast không có nghĩa bảo đảm phát hiện mọi race condition. |
| `Iterator.remove` loại bỏ mọi rủi ro đồng thời. | Sai | Nó giúp sửa qua iterator đúng hợp đồng trong ngữ cảnh phù hợp; không tự đồng bộ với thread khác. |
| Collection đồng thời thường không có iterator fail-fast kiểu `ArrayList`. | Tùy implementation | Cần đọc hợp đồng nhất quán khi duyệt của từng collection cụ thể. |
| Nên `catch (ConcurrentModificationException)` rồi tiếp tục duyệt như bình thường. | Thường sai | Nên khắc phục cách sửa collection; bắt ngoại lệ không tự phục hồi trạng thái iterator. |

**CME không bảo đảm tính đúng đắn của thuật toán**. Nếu hai thread cùng làm việc với một `ArrayList` chưa được đồng bộ, chương trình có thể gặp CME, có thể không gặp CME mà vẫn đọc kết quả sai, hoặc gặp lỗi khác. Việc thiếu ngoại lệ không phải bằng chứng không có data race.

## 11. `Collections.synchronizedList`: vẫn phải khóa khi duyệt

`Collections.synchronizedList(...)` cung cấp wrapper đồng bộ hóa những thao tác đi qua wrapper, nhưng khi duyệt bằng iterator, người gọi phải đồng bộ hóa bên ngoài theo đúng khóa của wrapper:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;

List<String> shared = Collections.synchronizedList(
        new ArrayList<String>());
shared.add("A");
shared.add("B");

synchronized (shared) {
    for (Iterator<String> it = shared.iterator(); it.hasNext(); ) {
        String value = it.next();
        if ("A".equals(value)) {
            it.remove();
        }
    }
}
```

Các tác vụ khác phải tuân thủ cùng một kỷ luật đồng bộ và làm việc qua wrapper để đảm bảo không có thay đổi cạnh tranh trong thời gian giữ khóa. Khóa ngoài giúp **ổn định quá trình duyệt trước các thao tác từ luồng khác dùng cùng khóa**. Còn `it.remove()` giải quyết đúng cách xóa phần tử **bởi chính luồng đang duyệt**.

Không thay `it.remove()` bằng `shared.remove(value)` chỉ vì đang ở bên trong `synchronized`. Việc nắm khóa không làm iterator tự cập nhật trạng thái nội bộ sau khi collection bị thay đổi cấu trúc qua đường khác.

## 12. Collection có hợp đồng duyệt khác: chọn theo nhu cầu

### 12.1. `CopyOnWriteArrayList`: iterator dùng ảnh chụp

`CopyOnWriteArrayList` có từ Java 5, thuộc `java.util.concurrent`. Iterator của nó duyệt **ảnh chụp (*snapshot*) của mảng tại lúc iterator được tạo**, vì vậy các thay đổi lên danh sách sau đó không làm iterator đó ném CME.

```java
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> messages =
        new CopyOnWriteArrayList<String>();
messages.add("A");
messages.add("B");

for (String message : messages) {
    if ("A".equals(message)) {
        messages.remove(message); // Không làm iterator snapshot ném CME.
    }
    System.out.println(message);
}

System.out.println(messages); // [B]
```

Vòng lặp trên vẫn in `A` và `B` vì ảnh chụp của iterator chứa cả hai phần tử. Sau vòng lặp, danh sách hiện tại chỉ còn `B`.

Đặc điểm và giới hạn:

- Iterator **không phản ánh** những cập nhật xảy ra sau lúc tạo ảnh chụp.
- Các thao tác `Iterator.remove`, `Iterator.set` và `Iterator.add` không được hỗ trợ bởi iterator kiểu snapshot; với `Iterator` thông thường chỉ có `remove`.
- Mỗi lần sửa thường phải tạo một bản sao của mảng nền, nên chi phí cao khi **ghi liên tục** hoặc danh sách lớn.
- Phù hợp hơn khi **đọc nhiều, ghi ít**, ví dụ danh sách listener hoặc subscriber; không phải lựa chọn mặc định cho mọi collection.

### 12.2. `ConcurrentHashMap`: iterator *weakly consistent*

`ConcurrentHashMap` cũng có từ Java 5, hỗ trợ thao tác đồng thời giữa các luồng. Các iterator trên những view của nó được mô tả là **weakly consistent**: chúng không ném CME kiểu fail-fast trong khi map được cập nhật, và có thể phản ánh một phần những thay đổi diễn ra sau khi iterator được tạo.

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

Map<String, Integer> counters =
        new ConcurrentHashMap<String, Integer>();
counters.put("a", 1);
counters.put("b", 2);

for (Map.Entry<String, Integer> entry : counters.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

Trong hệ thống đa luồng, iterator này không hứa đưa ra **một ảnh chụp nguyên tử** của toàn bộ map. Nếu cần một báo cáo có trạng thái nhất quán tại một thời điểm, phải thiết kế cơ chế snapshot/giao dịch hoặc đồng bộ hóa phù hợp với yêu cầu nghiệp vụ.

`ConcurrentHashMap` cũng có các phương thức nguyên tử như `putIfAbsent` (từ Java 5), và `compute`/`merge` (Java 8+). Khi cập nhật một giá trị dựa trên giá trị cũ trong môi trường đồng thời, các phương thức nguyên tử thường phù hợp hơn chuỗi `get` rồi `put` tách rời. `ConcurrentHashMap` không chấp nhận khóa hoặc giá trị `null`.

### 12.3. So sánh các chiến lược

| Lựa chọn | Kiểu duyệt | Điểm mạnh | Cần lưu ý |
| --- | --- | --- | --- |
| `ArrayList`, `HashMap` thông thường | Thường có iterator fail-fast | Đơn giản, phù hợp truy cập một luồng hoặc đã đồng bộ đúng | Không sửa cấu trúc trực tiếp trong lúc iterator duyệt. |
| `Iterator.remove` | Xóa theo chính iterator | Xóa phần tử đang duyệt đúng hợp đồng | Không hỗ trợ trên mọi iterator; không tự giải quyết multi-thread. |
| `removeIf` | Lọc theo predicate | Ngắn, rõ và thường hiệu quả | Java 8+; collection phải hỗ trợ xóa. |
| `Collections.synchronizedList` + khóa ngoài | Duyệt trong vùng đồng bộ | Có thể ngăn luồng khác thay đổi khi giữ đúng khóa | Không nên giữ khóa quá lâu; vẫn dùng iterator.remove khi cần xóa trong vòng. |
| `CopyOnWriteArrayList` | Snapshot iterator | Đọc nhiều, ghi ít; không CME do cập nhật danh sách | Iterator không thấy cập nhật mới; ghi tốn chi phí; không có iterator.remove. |
| `ConcurrentHashMap` | Weakly consistent iterator | Map cho truy cập đồng thời; không CME fail-fast | Không cung cấp snapshot nhất quán nguyên tử toàn map. |

## 13. Ví dụ hoàn chỉnh: lọc, thay thế và hoán đổi

Đoạn dưới đây minh họa ba công việc khác nhau: xóa bằng iterator, thay giá trị bằng `ListIterator` và xóa qua `removeIf`. Hai cơ chế iterator đã tồn tại từ Java 5; `removeIf` yêu cầu Java 8 trở lên.

Lưu mã thành `CollectionModificationDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

public final class CollectionModificationDemo {
    private CollectionModificationDemo() {
    }

    public static void main(String[] args) {
        List<String> tasks = new ArrayList<String>(
                Arrays.asList("todo:build", "todo:test", "skip:old"));

        // 1. Xóa khi duyệt bằng chính Iterator.
        for (Iterator<String> it = tasks.iterator(); it.hasNext(); ) {
            String task = it.next();
            if (task.startsWith("skip:")) {
                it.remove();
            }
        }
        System.out.println(tasks); // [todo:build, todo:test]

        // 2. Thay thế và chèn thông qua ListIterator.
        ListIterator<String> it = tasks.listIterator();
        while (it.hasNext()) {
            String task = it.next();
            if ("todo:build".equals(task)) {
                it.set("done:build");
                it.add("todo:review");
            }
        }
        System.out.println(tasks);
        // [done:build, todo:review, todo:test]

        // 3. Java 8+: lọc theo predicate.
        tasks.removeIf(task -> task.startsWith("todo:"));
        System.out.println(tasks); // [done:build]
    }
}
```

Kết quả:

```text
[todo:build, todo:test]
[done:build, todo:review, todo:test]
[done:build]
```

Ba bước tương ứng với ba mục đích khác nhau:

1. **Xóa phần tử đang duyệt:** `it.remove()` dùng cùng iterator.
2. **Chỉnh sửa vị trí của danh sách:** `ListIterator.set` và `ListIterator.add` thực hiện thay đổi qua đối tượng duyệt.
3. **Lọc hàng loạt:** `removeIf` diễn đạt điều kiện chọn phần tử cần loại bỏ.

Đối với dự án chỉ hỗ trợ Java 5–7, thay bước `removeIf` bằng vòng `Iterator.remove` tương ứng. Trong Java hiện đại, `removeIf` thường là lựa chọn gọn nhất cho một phép lọc đơn giản.

## 14. Những lỗi dễ gặp

| Tình huống | Vấn đề thực sự | Cách sửa |
| --- | --- | --- |
| `for (E e : list) { list.remove(e); }` | Sửa cấu trúc qua collection trong lúc iterator ngầm đang duyệt. | Dùng `Iterator.remove()` hoặc `removeIf`. |
| `for (E e : list) { list.add(x); }` | Thêm trực tiếp vào collection đang duyệt. | Thu thập phần tử để thêm sau vòng hoặc dùng `ListIterator.add` khi thích hợp. |
| `it.remove()` trước `it.next()` | Không có phần tử hiện tại để xóa. | Gọi `next()` trước; chỉ `remove` đúng một lần mỗi bước duyệt. |
| `it.remove()` trên iterator không hỗ trợ xóa | Ném `UnsupportedOperationException`. | Dùng collection cho phép chỉnh sửa hoặc tạo collection kết quả mới. |
| `list.remove(i)` rồi luôn tăng `i` | Các phần tử bị dịch vị trí, có thể bỏ sót phần tử kế tiếp. | Không tăng `i` sau lần xóa hoặc duyệt từ cuối. |
| `list.remove(1)` trên `List<Integer>` | Ưu tiên overload `remove(int index)`, có thể xóa theo vị trí thay vì theo giá trị. | Dùng `list.remove(Integer.valueOf(1))` nếu muốn xóa giá trị `1`. |
| `for (E e : list) { e = changed; }` | Chỉ thay biến vòng lặp cục bộ. | Dùng `ListIterator.set`, vòng chỉ số hoặc `replaceAll`. |
| `catch (ConcurrentModificationException)` rồi bỏ qua | Che dấu vi phạm hợp đồng duyệt; dữ liệu có thể bị xử lý dở. | Sửa cách duyệt và cách thay đổi cấu trúc. |
| Dùng `CopyOnWriteArrayList` rồi mong vòng lặp thấy ngay phần tử mới | Iterator snapshot dùng dữ liệu từ lúc được tạo. | Chọn lại collection hoặc bắt đầu vòng duyệt mới theo yêu cầu. |
| Dùng `ConcurrentHashMap` rồi xem kết quả duyệt như snapshot nguyên tử | Iterator weakly consistent không bảo đảm nhìn thấy một trạng thái duy nhất. | Thiết kế cơ chế snapshot nhất quán khi nghiệp vụ cần. |
| Chỉ thêm `synchronized` rồi vẫn `list.remove` trong vòng for-each | Khóa không cập nhật trạng thái của iterator ngầm. | Duyệt bằng iterator và dùng `it.remove` trong vùng khóa. |
| Dùng `removeIf` với `Arrays.asList` hay danh sách không sửa được | Không hỗ trợ thao tác xóa làm thay đổi kích thước. | Sao chép sang `ArrayList` hoặc tạo danh sách kết quả. |

## 15. Tự kiểm tra

### Câu 1. Vì sao không cần hai luồng?

```java
List<String> values = new ArrayList<String>(
        Arrays.asList("A", "remove", "C", "D"));

for (String value : values) {
    if ("remove".equals(value)) {
        values.remove(value);
    }
}
```

**Đáp án:** For-each dùng iterator nội bộ; `values.remove(value)` sửa cấu trúc danh sách mà không đi qua iterator đó. Với `ArrayList`, khi iterator tiếp tục duyệt nó thường phát hiện thay đổi và ném CME. Một luồng cũng đủ tạo lỗi. Không nên dựa vào việc ngoại lệ có xuất hiện ở một lần chạy cụ thể hay không.

### Câu 2. Cách nào xóa đúng?

```java
for (Iterator<String> it = values.iterator(); it.hasNext(); ) {
    String value = it.next();
    if ("remove".equals(value)) {
        it.remove();
    }
}
```

**Đáp án:** Đúng với `ArrayList`. `it.remove()` xóa phần tử cuối cùng do `next()` trả về và cập nhật trạng thái của chính iterator. Trường hợp chỉ cần lọc, `values.removeIf(v -> "remove".equals(v))` (Java 8+) diễn đạt ngắn hơn.

### Câu 3. Tại sao vòng chỉ số bỏ sót?

```java
List<Integer> values = new ArrayList<Integer>(
        Arrays.asList(2, 4, 6));

for (int i = 0; i < values.size(); i++) {
    if (values.get(i) % 2 == 0) {
        values.remove(i);
    }
}
```

**Đáp án:** Sau mỗi lần xóa, các phần tử sau nó dịch sang trái. Vòng tăng `i` nên bỏ qua phần tử vừa dịch vào vị trí hiện tại. Trường hợp trên không xóa hết số chẵn. Có thể giữ nguyên `i` sau khi xóa, duyệt ngược, dùng iterator hoặc `removeIf`.

### Câu 4. Vì sao `CopyOnWriteArrayList` vẫn in phần tử đã xóa?

**Đáp án:** Iterator của `CopyOnWriteArrayList` dựa vào snapshot được tạo lúc bắt đầu vòng lặp. Thao tác xóa cập nhật danh sách hiện tại nhưng không thay đổi snapshot mà iterator đang duyệt. Đây là chủ đích thiết kế để hỗ trợ kiểu truy cập đọc nhiều, ghi ít.

### Câu 5. Muốn cập nhật số lượng trong `HashMap` thì sao?

```java
for (Map.Entry<String, Integer> e : stock.entrySet()) {
    e.setValue(e.getValue() + 1);
}
```

**Đáp án:** Với `HashMap` có thể chỉnh sửa, `Map.Entry.setValue` là cách cập nhật giá trị của mục hiện tại mà không thay đổi số lượng ánh xạ. Nếu mục đích là **xóa khóa**, dùng `Iterator<Map.Entry<K, V>>` và `it.remove()`, hoặc `entrySet().removeIf(...)` từ Java 8.

## 16. Ghi nhớ để áp dụng

Trước khi sửa collection trong lúc duyệt, hãy xác định: **vòng lặp đang duyệt qua mảng hay iterator**, **thao tác dự định là đọc, thay giá trị, thêm hay xóa**, và **collection có cho phép thay đổi đó không**. Với `ArrayList` hoặc `HashMap`, việc thêm/xóa trực tiếp trong một vòng for-each có thể làm iterator fail-fast ném `ConcurrentModificationException`, kể cả chỉ có một luồng.

Nếu cần xóa phần tử hiện tại, dùng `Iterator.remove()`; nếu chỉ lọc theo điều kiện trong Java 8+, ưu tiên `removeIf`; nếu muốn thay hoặc chèn vào `List` khi duyệt, xem xét `ListIterator`. Khi cần đa luồng, lựa chọn `CopyOnWriteArrayList`, `ConcurrentHashMap` hoặc cơ chế đồng bộ phải dựa trên hợp đồng duyệt và yêu cầu nhất quán dữ liệu. **CME là tín hiệu về cách sử dụng iterator, không phải bộ kiểm tra an toàn đa luồng.**
