# Giới hạn khi cần chỉ số, duyệt ngược hoặc xóa phần tử

> **Chương:** Vòng lặp for-each  
> **Bối cảnh:** Vòng lặp *enhanced for* (thường gọi là `for-each`) được đưa vào từ Java 5 và vẫn là cú pháp quan trọng trong Java hiện đại khi duyệt mảng, collections và những đối tượng triển khai `Iterable`. Bài học tập trung vào **những trường hợp for-each không biểu đạt đủ thao tác**: cần chỉ số thực, cần duyệt từ cuối lên đầu, hoặc cần xóa phần tử an toàn trong lúc duyệt.  
> **Phạm vi phiên bản:** Các ví dụ dùng những nền tảng Java 5 vẫn có ích và một số API chuẩn ra đời sau đó nhưng đang được khuyến nghị sử dụng, như `Collection.removeIf` (Java 8). Hãy thực hành với JDK còn được nhà cung cấp hỗ trợ, chẳng hạn JDK 21 hoặc 25; không cần sử dụng JDK 5.

## 1. Mục tiêu

Sau bài học, bạn có thể:

1. Biết chính xác thông tin mà `for-each` cung cấp, và phân biệt việc duyệt **mảng** với duyệt **`Iterable`**.
2. Chọn `for` theo chỉ số khi cần truy cập vị trí của mảng hoặc một `List` có hỗ trợ truy cập ngẫu nhiên hiệu quả.
3. Duyệt ngược `List` bằng `ListIterator`, đặc biệt với `LinkedList`, mà không cần gọi `get(index)` nhiều lần.
4. Xóa phần tử đúng cách bằng `Iterator.remove()`, `ListIterator.remove()` hoặc `Collection.removeIf(...)`.
5. Giải thích `ConcurrentModificationException` và lý do không nên dựa vào cơ chế *fail-fast* để bảo đảm an toàn đa luồng.
6. Nhận biết các trường hợp danh sách không cho thêm/xóa phần tử, và các khác biệt về hiệu năng.

## 2. For-each làm được gì và thiếu thông tin nào?

Với mảng:

```java
int[] scores = {80, 90, 100};

for (int score : scores) {
    System.out.println(score);
}
```

Với `Iterable`, chẳng hạn `List<String>`:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

for (String name : names) {
    System.out.println(name);
}
```

Cú pháp chung:

```java
for (ElementType element : arrayOrIterable) {
    // Dùng element.
}
```

`for-each` giúp loại bỏ nhiều thao tác lặp thường gặp: khởi tạo biến đếm, lấy phần tử ở mỗi bước, kiểm tra giới hạn hoặc tự gọi `next()`. Đó là lựa chọn tốt khi mục tiêu chỉ là **đọc, tổng hợp hoặc xử lý từng phần tử**.

Nhưng có ba giới hạn cần nhớ:

- **Không cung cấp sẵn chỉ số.** Biến `element` đại diện cho **giá trị phần tử** của lượt duyệt hiện tại, không phải vị trí `0, 1, 2, ...`.
- **Không có cú pháp đổi hướng duyệt.** Trên mảng, for-each duyệt từ phần tử đầu đến cuối. Với `Iterable`, thứ tự do `iterator()` của đối tượng xác định; cú pháp for-each không yêu cầu duyệt từ cuối lên đầu.
- **Không cung cấp trực tiếp đối tượng `Iterator`.** Trong thân vòng lặp, bạn không có tham chiếu đến chính iterator do for-each sử dụng để gọi `remove()` cho phần tử hiện tại.

Một giới hạn liên quan: phép **gán lại biến vòng lặp** không thay thế phần tử đang nằm trong mảng hay collection:

```java
int[] values = {1, 2, 3};

for (int value : values) {
    value *= 10; // Chỉ thay đổi biến cục bộ value.
}

// values vẫn là {1, 2, 3}.
```

Đối với một danh sách chứa tham chiếu đối tượng, `item = other` cũng chỉ gán lại biến cục bộ; nhưng gọi phương thức làm thay đổi **trạng thái của chính đối tượng** mà `item` tham chiếu có thể tác động lên đối tượng được chia sẻ. Phân biệt **gán lại biến** với **thay đổi trạng thái đối tượng**.

## 3. For-each được hiểu như thế nào khi biên dịch?

### 3.1. Với mảng: một lần lấy từng phần tử theo chỉ số tăng

Về mặt ý nghĩa, đoạn:

```java
String[] letters = {"A", "B", "C"};

for (String letter : letters) {
    System.out.println(letter);
}
```

tương ứng với việc đi qua mảng từ `0` đến `length - 1`:

```java
for (int i = 0; i < letters.length; i++) {
    String letter = letters[i];
    System.out.println(letter);
}
```

Đây là cách diễn giải hành vi; chi tiết bytecode do compiler tạo có thể khác. Phần tử đầu tiên có chỉ số `0`; nếu muốn biết **chỉ số của lượt duyệt hiện tại**, vòng `for` thông thường biểu đạt trực tiếp hơn.

### 3.2. Với Iterable: dùng Iterator

Đoạn:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

for (String name : names) {
    System.out.println(name);
}
```

tương đương về cách duyệt với:

```java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Ở dạng `while`, ta **giữ được tham chiếu đến iterator** và có thể gọi các phương thức trên nó, bao gồm `remove()` nếu iterator hỗ trợ.

`for-each` hoạt động với **mảng hoặc đối tượng triển khai `Iterable`**. Một `Map<K, V>` thông thường không trực tiếp triển khai `Iterable`, nên phải chọn một khung nhìn như `entrySet()`, `keySet()` hoặc `values()` trước khi duyệt:

```java
Map<Integer, String> map = new LinkedHashMap<Integer, String>();
map.put(1, "A");
map.put(2, "B");

for (Map.Entry<Integer, String> entry : map.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

Khi dùng `HashMap`, không mặc định suy ra thứ tự duyệt là thứ tự chèn. Nếu thứ tự là một phần yêu cầu nghiệp vụ, phải chọn collection có hợp đồng thứ tự phù hợp.

## 4. Khi cần chỉ số: sử dụng vòng lặp for truyền thống

Nếu yêu cầu là hiển thị số thứ tự, cập nhật phần tử theo vị trí hoặc so sánh với phần tử đứng trước/sau, **chỉ số thực** là thông tin thiết yếu.

### 4.1. Với mảng

```java
int[] prices = {120, 80, 150};

for (int i = 0; i < prices.length; i++) {
    System.out.println("price[" + i + "] = " + prices[i]);
}
```

Kết quả:

```text
price[0] = 120
price[1] = 80
price[2] = 150
```

Có thể sửa đúng phần tử trong mảng bằng vị trí:

```java
for (int i = 0; i < prices.length; i++) {
    if (prices[i] < 100) {
        prices[i] = 100;
    }
}
```

Sau vòng lặp, `prices` chứa `{120, 100, 150}`. For-each không thuận tiện cho việc thay thế phần tử như vậy.

### 4.2. Với ArrayList

```java
List<String> tasks = new ArrayList<String>();
tasks.add("draft");
tasks.add("review");
tasks.add("publish");

for (int i = 0; i < tasks.size(); i++) {
    System.out.println(i + ": " + tasks.get(i));
}
```

Đây là cách phù hợp cho `ArrayList` khi cần chỉ số: `get(i)` có thời gian truy cập ngẫu nhiên hiệu quả, thường là `O(1)` cho mỗi lần đọc.

**Đừng áp dụng cùng cách cho mọi `List`.** `LinkedList.get(i)` phải đi từ đầu hoặc cuối danh sách đến phần tử ở vị trí `i`, vì vậy duyệt toàn bộ `LinkedList` bằng `get(0), get(1), ..., get(n-1)` có thể tốn `O(n²)`. Trong trường hợp này, dùng `Iterator` hoặc `ListIterator` có thể duyệt tuần tự trong `O(n)`.

### 4.3. Biến đếm thủ công trong for-each: được, nhưng có giới hạn

```java
int position = 0;
for (String task : tasks) {
    System.out.println(position + ": " + task);
    position++;
}
```

Cách này hữu dụng nếu bạn chỉ cần **đếm số lượt duyệt** mà không cần truy cập hay cập nhật theo index. Nó không cung cấp khả năng `tasks.set(position, ...)` một cách trực tiếp từ vòng lặp, và biến đếm có thể sai khi bạn cập nhật nó không nhất quán.

Với `Set` hoặc `Iterable` tùy ý, biến `position` chỉ biểu thị **thứ tự do iterator cung cấp trong lượt duyệt đó**; nó không phải chỉ số được hợp đồng của collection bảo đảm như với `List`.

### 4.4. Chọn theo đặc tính collection

| Dữ liệu | Cần chỉ số? | Cách thường phù hợp | Ghi chú |
| --- | --- | --- | --- |
| `int[]`, `String[]` | Có | `for (int i = 0; i < array.length; i++)` | Truy cập trực tiếp phần tử theo vị trí. |
| `ArrayList<T>` | Có | `for` với `get(i)` | Truy cập ngẫu nhiên hiệu quả. |
| `LinkedList<T>` | Chỉ cần số thứ tự để in | `for-each` + bộ đếm, hoặc `ListIterator` | Tránh gọi `get(i)` trong mỗi lượt. |
| `List<T>` bất kỳ, cần vị trí và duyệt tuần tự | Có | `ListIterator` và `nextIndex()` | Tránh giả định mọi `List` truy cập ngẫu nhiên nhanh. |
| `Set<T>` | Thường không có chỉ số | `for-each` hoặc `Iterator` | Nếu cần thứ tự ổn định, chọn loại set có hợp đồng thứ tự phù hợp. |

`RandomAccess` là **marker interface** giúp một số thuật toán thư viện xác định list nào hỗ trợ truy cập ngẫu nhiên nhanh. `ArrayList` triển khai `RandomAccess`, còn `LinkedList` không. Khi viết API cho `List` bất kỳ, có thể chọn thuật toán phù hợp thay vì mặc định rằng `get(i)` luôn rẻ.

## 5. Khi cần duyệt ngược: không dùng for-each trực tiếp

### 5.1. Mảng: đi từ chỉ số cuối

```java
String[] events = {"created", "approved", "closed"};

for (int i = events.length - 1; i >= 0; i--) {
    System.out.println(events[i]);
}
```

Kết quả:

```text
closed
approved
created
```

Nếu mảng rỗng, `events.length - 1` bằng `-1` nên điều kiện `i >= 0` sai ngay từ đầu; không cần thao tác đặc biệt. Mã duyệt ngược theo chỉ số có nghĩa trực tiếp với mảng vì kích thước cố định và truy cập vị trí hiệu quả.

### 5.2. ArrayList: vòng for lùi chỉ số

```java
List<String> steps = new ArrayList<String>();
steps.add("prepare");
steps.add("execute");
steps.add("verify");

for (int i = steps.size() - 1; i >= 0; i--) {
    System.out.println(steps.get(i));
}
```

Cách này dễ đọc và hiệu quả khi `get(i)` rẻ, như với `ArrayList`.

### 5.3. LinkedList và List bất kỳ: ListIterator từ cuối

`ListIterator<E>` là iterator hai chiều dành cho `List<E>`. Nó có cả `hasNext()/next()` lẫn `hasPrevious()/previous()`, vì vậy cho phép duyệt ngược **mà không phải gọi `get(i)` liên tục**.

```java
List<String> history = new LinkedList<String>();
history.add("received");
history.add("validated");
history.add("stored");

ListIterator<String> cursor = history.listIterator(history.size());

while (cursor.hasPrevious()) {
    String event = cursor.previous();
    System.out.println(event);
}
```

Kết quả:

```text
stored
validated
received
```

Giải thích: `listIterator(history.size())` tạo con trỏ tại vị trí **sau phần tử cuối**; mỗi `previous()` di chuyển con trỏ về trước một phần tử và trả về phần tử đó. Không phải dùng `Collections.reverse(history)`, vốn **đảo thứ tự phần tử của chính list** và thay đổi dữ liệu gốc.

Nếu cần biết **chỉ số phần tử đang được trả về khi duyệt ngược**, có thể lấy `previousIndex()` trước khi gọi `previous()`:

```java
ListIterator<String> it = history.listIterator(history.size());

while (it.hasPrevious()) {
    int index = it.previousIndex();
    String value = it.previous();
    System.out.println(index + ": " + value);
}
```

Với list gồm ba phần tử, chỉ số được in lần lượt là `2, 1, 0`. `previousIndex()` cho biết chỉ số của phần tử sẽ được `previous()` trả về tại thời điểm gọi.

### 5.4. Không phải mọi Iterable đều có thể đảo ngược

Một biến kiểu `Iterable<T>` chỉ hứa hẹn cung cấp `Iterator<T>` đi theo một thứ tự do nó định nghĩa. Nó **không** có API chung cho thao tác “lấy phần tử trước” hoặc “bắt đầu từ cuối”.

Nếu nghiệp vụ cần xử lý dữ liệu theo thứ tự ngược:

- Với `List`: dùng `ListIterator`.
- Với `Deque`: có thể dùng `descendingIterator()` khi hợp đồng dữ liệu và cách triển khai phù hợp.
- Với `NavigableSet`: có `descendingIterator()` theo thứ tự sắp xếp ngược.
- Với `Iterable` chung: nếu dữ liệu hữu hạn và bộ nhớ cho phép, sao chép các phần tử sang một `List` rồi duyệt ngược bản sao; việc sao chép có chi phí bộ nhớ tương ứng.

Không giả định có thể lấy “phần tử cuối” của một nguồn dữ liệu streaming một lượt hoặc vô hạn mà không có cấu trúc lưu trữ hay API hỗ trợ.

## 6. Tại sao xóa trực tiếp trong for-each có thể gây lỗi?

Xét một `ArrayList` thông thường:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");
names.add("Chi");

for (String name : names) {
    if ("An".equals(name)) {
        names.remove(name); // Không phải cách xóa an toàn khi dùng for-each.
    }
}
```

For-each trên `ArrayList` sử dụng một `Iterator` nội bộ. Nếu bạn thay đổi **cấu trúc list** bằng `names.remove(name)` trong lúc iterator đang được sử dụng, lần thao tác tiếp theo trên iterator **có thể** phát hiện việc chỉnh sửa ngoài iterator và ném `ConcurrentModificationException`.

Khái niệm quan trọng:

- **Structural modification** là thay đổi số phần tử hoặc làm thay đổi cấu trúc danh sách theo nghĩa implementation; `add` hoặc `remove` là ví dụ thường gặp.
- Những iterator **fail-fast** như của `ArrayList` cố phát hiện chỉnh sửa cấu trúc không hợp lệ khi đang duyệt, nhưng cơ chế này chỉ là **best effort**, không phải bảo đảm sẽ luôn ném ngoại lệ.
- Một vài tình huống có thể kết thúc vòng lặp sớm mà không ném ngoại lệ; việc “chạy thử không lỗi” không chứng minh thao tác an toàn.
- `ConcurrentModificationException` có thể xảy ra **ngay trên một luồng**, không chỉ khi nhiều luồng cùng thao tác.
- Iterator của những collection khác có hợp đồng khác nhau: một số collection đồng thời có iterator **weakly consistent** hoặc snapshot. Không suy ra hành vi của mọi collection từ `ArrayList`.

**Quy tắc:** Trong quá trình duyệt collection thông thường, nếu muốn xóa **phần tử hiện tại**, dùng cơ chế xóa do iterator cung cấp hoặc một thao tác bulk đã được collection định nghĩa rõ.

## 7. Xóa phần tử bằng Iterator.remove()

`Iterator<E>` có phương thức `remove()` để xóa **phần tử được trả về bởi lần gọi `next()` gần nhất**, nếu iterator và collection hỗ trợ thao tác này.

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");
names.add("Chi");

Iterator<String> it = names.iterator();

while (it.hasNext()) {
    String name = it.next();

    if (name.length() <= 2) {
        it.remove();
    }
}

System.out.println(names); // [Binh, Chi]
```

Tại đây, `it.remove()` đồng bộ trạng thái xóa với iterator đang duyệt, khác với việc gọi `names.remove(name)` từ bên ngoài iterator.

### Quy tắc trạng thái của Iterator.remove()

1. Phải có một lời gọi `next()` hợp lệ trước khi gọi `remove()`.
2. Không được gọi `remove()` **hai lần liên tiếp** mà không có `next()` mới.
3. Nếu gọi sai thứ tự, iterator ném `IllegalStateException`.
4. `Iterator.remove()` là **thao tác tùy chọn**. Những iterator không hỗ trợ sẽ ném `UnsupportedOperationException`.
5. Iterator không cho phép bạn xóa **phần tử bất kỳ theo chỉ số**: nó chỉ thao tác trên phần tử vừa được iterator trả về.

Ví dụ sai thứ tự:

```java
Iterator<String> iterator = names.iterator();

// iterator.remove(); // IllegalStateException: chưa có next().
if (iterator.hasNext()) {
    iterator.next();
    iterator.remove(); // Hợp lệ nếu collection cho phép.
    // iterator.remove(); // IllegalStateException: gọi lần hai.
}
```

Trong `Map` có thể xóa entry khi duyệt bằng iterator lấy từ `entrySet()`, nếu view/iterator hỗ trợ:

```java
Map<Integer, String> map = new LinkedHashMap<Integer, String>();
map.put(1, "keep");
map.put(2, "delete");

Iterator<Map.Entry<Integer, String>> entries =
        map.entrySet().iterator();

while (entries.hasNext()) {
    Map.Entry<Integer, String> entry = entries.next();
    if ("delete".equals(entry.getValue())) {
        entries.remove();
    }
}
```

Không thay `entries.remove()` bằng `map.remove(entry.getKey())` trong vòng lặp trên `LinkedHashMap` vì đó là thay đổi cấu trúc map bên ngoài iterator.

## 8. Duyệt ngược và xóa trong cùng thao tác: ListIterator.remove()

Khi cần duyệt từ cuối về đầu **và** xóa phần tử, `ListIterator` kết hợp hai khả năng:

```java
List<String> events = new LinkedList<String>();
events.add("ok-1");
events.add("drop-2");
events.add("ok-3");
events.add("drop-4");

ListIterator<String> it = events.listIterator(events.size());

while (it.hasPrevious()) {
    String event = it.previous();

    if (event.startsWith("drop-")) {
        it.remove();
    }
}

System.out.println(events); // [ok-1, ok-3]
```

`ListIterator.remove()` xóa phần tử vừa được `next()` hoặc `previous()` trả về, nếu thao tác được hỗ trợ. Sau `remove()`, không được tiếp tục gọi `remove()` hay `set()` ngay khi chưa có một `next()` hoặc `previous()` hợp lệ khác. Ngoài `remove()`, `ListIterator` còn hỗ trợ `set` và `add` theo quy tắc trạng thái riêng; chỉ sử dụng những thao tác thực sự cần thiết.

**Khi nào nên dùng cách này?** Khi cần xử lý các phần tử **theo thứ tự ngược** (ví dụ rollback các bước xử lý) đồng thời loại bỏ một số phần tử, và list cần hỗ trợ một iterator cập nhật cấu trúc.

## 9. Xóa bằng chỉ số từ cuối lên đầu

Với một `ArrayList`, đôi khi yêu cầu vừa cần **chỉ số** vừa cần xóa. Vòng lặp ngược theo chỉ số là một lựa chọn dễ hiểu:

```java
List<String> items = new ArrayList<String>();
items.add("A");
items.add("remove-B");
items.add("C");
items.add("remove-D");

for (int i = items.size() - 1; i >= 0; i--) {
    if (items.get(i).startsWith("remove-")) {
        items.remove(i);
    }
}

System.out.println(items); // [A, C]
```

**Tại sao không bỏ sót phần tử?** Khi xóa phần tử ở chỉ số `i`, các phần tử đứng **sau** nó dịch trái một vị trí, còn các phần tử đứng **trước** `i` không đổi chỉ số. Vòng lặp tiếp tục tại `i - 1` nên không bỏ qua các phần tử chưa được kiểm tra.

Nếu duyệt tiến rồi dùng `remove(i)`, cần điều chỉnh `i` cẩn thận để không bỏ qua phần tử vừa bị dồn vào vị trí `i`.

**Nhược điểm:** Trong `ArrayList`, mỗi lần `remove(i)` có thể phải dồn nhiều phần tử về trước. Nếu phải loại bỏ rất nhiều phần tử, lặp lại thao tác này có thể có tổng chi phí `O(n²)` trong trường hợp xấu. Với `LinkedList`, việc `get(i)` trong mỗi lượt cũng có chi phí lớn. Nếu chỉ cần lọc theo điều kiện, `removeIf` hoặc `Iterator.remove()` thường là lựa chọn rõ ràng hơn.

Không áp dụng việc xóa bằng chỉ số vào **mảng**; độ dài mảng không thể thay đổi. Nếu cần kết quả ít phần tử hơn, hãy tạo mảng mới hoặc chuyển sang collection phù hợp.

## 10. Xóa theo điều kiện với Collection.removeIf()

Từ Java 8, `Collection.removeIf(Predicate<? super E> filter)` cung cấp cách ngắn gọn để xóa các phần tử thỏa điều kiện:

```java
List<String> tasks = new ArrayList<String>();
tasks.add("todo-1");
tasks.add("done-2");
tasks.add("done-3");
tasks.add("todo-4");

tasks.removeIf(task -> task.startsWith("done-"));

System.out.println(tasks); // [todo-1, todo-4]
```

Đây là API hiện đại thích hợp khi bài toán chỉ cần **giữ hoặc loại phần tử theo một predicate**, không cần thực hiện xử lý khác phụ thuộc thứ tự hay chỉ số.

### Điều cần lưu ý

- `removeIf` là **phương thức của Collection**, nên hành vi xóa phụ thuộc khả năng hỗ trợ thay đổi cấu trúc của collection cụ thể. Với list không cho xóa, nó có thể ném `UnsupportedOperationException` khi có phần tử cần xóa.
- Không nên dùng predicate để **tự sửa chính collection đó**. Predicate nên quyết định dựa trên phần tử và trạng thái liên quan một cách nhất quán.
- Độ phức tạp phụ thuộc implementation. Trên `ArrayList` hiện đại, `removeIf` có thể loại nhiều phần tử hiệu quả hơn rất nhiều so với gọi `remove(i)` lặp lại.
- `removeIf` không tự bảo đảm thao tác **nguyên tử hoặc thread-safe** cho mọi collection. Nếu nhiều luồng cùng sử dụng dữ liệu, cần chọn collection/cơ chế đồng bộ đúng hợp đồng.

### Với nguồn không thể sửa

`Arrays.asList(...)` cho ra list có **kích thước cố định**: hỗ trợ `set(index, value)` nhưng không hỗ trợ thao tác thay đổi kích thước như `add` hoặc `remove`.

```java
List<String> fixedSize = Arrays.asList("A", "B", "C");

// fixedSize.remove(0); // UnsupportedOperationException.
fixedSize.set(0, "X");   // Hợp lệ.

List<String> mutable = new ArrayList<String>(fixedSize);
mutable.removeIf(value -> "B".equals(value));
System.out.println(mutable); // [X, C]
```

`List.of(...)` (từ Java 9) tạo **list không thể thay đổi qua API**; `remove` hoặc `removeIf` không phải cách cập nhật nó. Với nguồn chỉ đọc hoặc danh sách không hỗ trợ xóa, hãy **tạo collection mới** bằng cách lọc và sao chép các phần tử cần giữ.

```java
List<String> source = Arrays.asList("A", "skip", "B");
List<String> kept = new ArrayList<String>();

for (String item : source) {
    if (!"skip".equals(item)) {
        kept.add(item);
    }
}

System.out.println(kept); // [A, B]
```

Trong ví dụ này, for-each vẫn hoàn toàn phù hợp vì ta **không thay đổi nguồn đang duyệt**; ta chỉ thêm phần tử vào một list **khác**.

## 11. Ví dụ hoàn chỉnh: so sánh các cách duyệt và xóa

Lưu chương trình sau vào tệp **`EnhancedForLimitsDemo.java`**. Các ví dụ sử dụng cú pháp rõ ràng để dễ phân biệt từng kỹ thuật.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import java.util.ListIterator;

public final class EnhancedForLimitsDemo {

    private EnhancedForLimitsDemo() {
    }

    private static void printIndexes(int[] values) {
        for (int i = 0; i < values.length; i++) {
            System.out.println("Array[" + i + "]=" + values[i]);
        }
    }

    private static String reverseArrayList(List<String> values) {
        StringBuilder result = new StringBuilder();

        for (int i = values.size() - 1; i >= 0; i--) {
            if (result.length() > 0) {
                result.append(", ");
            }
            result.append(values.get(i));
        }

        return result.toString();
    }

    private static String reverseWithListIterator(List<String> values) {
        StringBuilder result = new StringBuilder();
        ListIterator<String> it = values.listIterator(values.size());

        while (it.hasPrevious()) {
            if (result.length() > 0) {
                result.append(", ");
            }
            result.append(it.previous());
        }

        return result.toString();
    }

    private static void removeWithIterator(List<String> values) {
        Iterator<String> it = values.iterator();

        while (it.hasNext()) {
            if ("B".equals(it.next())) {
                it.remove();
            }
        }
    }

    private static void removeBackward(List<String> values) {
        ListIterator<String> it = values.listIterator(values.size());

        while (it.hasPrevious()) {
            String current = it.previous();

            if ("C".equals(current)) {
                it.remove();
            }
        }
    }

    public static void main(String[] args) {
        int[] array = {10, 20, 30};
        printIndexes(array);

        List<String> list = new ArrayList<String>(
                Arrays.asList("A", "B", "C", "D"));

        System.out.println("Reverse ArrayList: "
                + reverseArrayList(list));

        List<String> linked = new LinkedList<String>(list);
        System.out.println("Reverse LinkedList: "
                + reverseWithListIterator(linked));

        removeWithIterator(list);
        System.out.println("After Iterator.remove: " + list);

        removeBackward(linked);
        System.out.println("After backward remove: " + linked);

        List<String> statuses = new ArrayList<String>(
                Arrays.asList("keep-1", "drop-2", "drop-3"));

        statuses.removeIf(value -> value.startsWith("drop-"));
        System.out.println("After removeIf: " + statuses);

        List<String> source = Arrays.asList("A", "skip", "B");
        List<String> filtered = new ArrayList<String>();

        for (String value : source) {
            if (!"skip".equals(value)) {
                filtered.add(value);
            }
        }
        System.out.println("New filtered list: " + filtered);
    }
}
```

### Biên dịch và chạy bằng JDK hiện đại

Kiểm tra phiên bản JDK:

```sh
java -version
javac -version
```

Từ thư mục chứa tệp `EnhancedForLimitsDemo.java`:

```sh
javac -encoding UTF-8 --release 8 -Xlint:all EnhancedForLimitsDemo.java
java EnhancedForLimitsDemo
```

`--release 8` là mức tương thích còn được hỗ trợ bởi các JDK hiện đại như 21/25 cho những ví dụ này. Vòng `for-each` có từ Java 5, còn `removeIf` và cú pháp lambda thuộc Java 8; chúng đều tiếp tục được sử dụng hiện nay. Không cần chọn `--release 5` trên JDK mới. Đối với phần mềm chạy trên một runtime cụ thể, cần chọn mức `--release` phù hợp và kiểm thử trực tiếp trên runtime đó.

**Kết quả dự kiến:**

```text
Array[0]=10
Array[1]=20
Array[2]=30
Reverse ArrayList: D, C, B, A
Reverse LinkedList: D, C, B, A
After Iterator.remove: [A, C, D]
After backward remove: [A, B, D]
After removeIf: [keep-1]
New filtered list: [A, B]
```

Hai lời gọi xóa trên `list` và `linked` là hai tình huống riêng: ban đầu cả hai cùng chứa `[A, B, C, D]`, nhưng list thứ nhất xóa `B` bằng `Iterator.remove()`, còn list thứ hai xóa `C` khi duyệt ngược bằng `ListIterator.remove()`.

### Kiến thức thể hiện trong chương trình

| Đoạn mã | Nhu cầu | Công cụ được chọn |
| --- | --- | --- |
| `printIndexes` | Cần chính xác vị trí từng phần tử mảng | Vòng `for` tăng `i` |
| `reverseArrayList` | Duyệt ngược một `ArrayList` | Vòng `for` giảm `i` |
| `reverseWithListIterator` | Duyệt ngược `LinkedList` hiệu quả | `ListIterator.previous()` |
| `removeWithIterator` | Xóa phần tử đang được đọc | `Iterator.remove()` |
| `removeBackward` | Vừa duyệt ngược vừa xóa | `ListIterator.remove()` |
| `statuses.removeIf` | Lọc trực tiếp danh sách có thể thay đổi | `Collection.removeIf` |
| `filtered` | Giữ nguồn cố định, tạo kết quả mới | For-each và danh sách đích |

## 12. Khi nào loại bỏ bằng chỉ số, iterator hoặc removeIf?

| Yêu cầu | Lựa chọn thích hợp | Vì sao |
| --- | --- | --- |
| Chỉ đọc mọi phần tử theo thứ tự bình thường | `for (T item : values)` | Ít cú pháp, rõ ý. |
| Cần vị trí chính xác trong mảng | `for (int i = 0; ... )` | Có index để truy cập/cập nhật. |
| Cần vị trí trong `ArrayList` | `for` theo chỉ số | `get(i)` nhanh. |
| Cần duyệt ngược `LinkedList` | `ListIterator(list.size())` + `previous()` | Tránh `get(i)` lặp lại. |
| Xóa phần tử hiện tại khi duyệt | `Iterator.remove()` | Xóa qua chính iterator đang sử dụng. |
| Duyệt ngược rồi xóa | `ListIterator.remove()` | Hỗ trợ duyệt hai chiều và xóa. |
| Xóa nhiều phần tử theo một điều kiện đơn giản | `removeIf(predicate)` | Diễn đạt ý định lọc rõ ràng. |
| Nguồn không được sửa hoặc không hỗ trợ xóa | For-each + collection kết quả mới | Không tác động nguồn. |
| Cần xóa theo chỉ số và biết vị trí ban đầu | Vòng `for` đi lùi, trên list phù hợp | Dịch trái không làm bỏ qua phần tử chưa xử lý. |

Không có một cú pháp duy nhất tối ưu cho mọi collection. Cách chọn phụ thuộc vào **những thao tác cần thực hiện**, **hợp đồng thay đổi dữ liệu** và **chi phí truy cập** của cấu trúc dữ liệu.

## 13. Các lỗi thường gặp và cách phòng tránh

### 13.1. Thay đổi list trực tiếp trong for-each

```java
for (String value : list) {
    if (shouldRemove(value)) {
        list.remove(value); // Không nên với ArrayList trong for-each.
    }
}
```

**Sửa:** chọn `list.removeIf(...)` nếu chỉ lọc; dùng `Iterator.remove()` nếu cần logic khác trong từng lượt.

### 13.2. Tưởng gán lại biến vòng lặp sẽ cập nhật phần tử

```java
for (String value : list) {
    value = value.trim(); // Không thay thế chuỗi trong list.
}
```

**Sửa:** với list có thể thay đổi, dùng `ListIterator.set(...)` hoặc vòng chỉ số kèm `list.set(i, ...)`; với danh sách không cho thay đổi, tạo bản sao mới. Ví dụ:

```java
ListIterator<String> it = list.listIterator();

while (it.hasNext()) {
    String value = it.next();
    it.set(value.trim()); // Nếu list hỗ trợ set.
}
```

### 13.3. Duyệt LinkedList bằng chỉ số trong mọi lượt

```java
for (int i = 0; i < linked.size(); i++) {
    System.out.println(linked.get(i)); // Có thể tốn O(n^2).
}
```

**Sửa:** dùng for-each khi chỉ cần phần tử; dùng `ListIterator` khi cần vị trí, duyệt ngược hoặc thay đổi phần tử.

### 13.4. Dựa vào ConcurrentModificationException như công cụ đồng bộ

`ConcurrentModificationException` không thay thế khóa, cấu trúc concurrent hoặc chính sách chia sẻ dữ liệu. Việc iterator phát hiện sai phạm là **best effort**. Nếu ứng dụng đa luồng sửa một `ArrayList` khi luồng khác duyệt, hậu quả không được kiểm soát chỉ bằng việc “bắt” ngoại lệ này.

Khi có nhiều luồng, chọn cơ chế phù hợp với mô hình truy cập, như đồng bộ hóa, collection concurrent hoặc bản chụp dữ liệu. Iterator của `CopyOnWriteArrayList` có đặc tính snapshot; iterator của `ConcurrentHashMap` là weakly consistent. Đây là **những hợp đồng riêng** cần đọc trước khi dựa vào hành vi của chúng.

### 13.5. Nhầm xóa phần tử với xóa mảng

`int[]` hoặc `String[]` có kích thước cố định. Không có thao tác làm giảm `length` của một mảng hiện có. Khi muốn “xóa phần tử”, phải tạo mảng mới, dùng collection có thể thay đổi hoặc biểu diễn phần tử bị loại theo yêu cầu hệ thống.

### 13.6. Không xét quyền thay đổi dữ liệu

Một `List` trong chữ ký phương thức chỉ mô tả giao diện; nó **không cam kết** hỗ trợ `add`, `remove` hoặc `set`. `Arrays.asList` có kích thước cố định; `List.of` không thể thay đổi; `Collections.unmodifiableList` là khung nhìn không cho sửa qua wrapper. Trước khi thiết kế hàm xóa phần tử, xác định rõ đối số có thể sửa hay phải tạo kết quả mới.

## 14. Bài tập thực hành

### Bài 1 — Chỉ số và thay thế

Cho:

```java
int[] data = {4, 9, 16, 25};
```

Viết chương trình in ra `index -> value`, rồi thay mọi phần tử ở **chỉ số lẻ** thành `0`. Giải thích vì sao for-each không giúp truy cập chỉ số trực tiếp.

**Kết quả sau thay đổi:** `{4, 0, 16, 0}`.

### Bài 2 — Duyệt ngược trên LinkedList

Cho:

```java
List<String> stages = new LinkedList<String>(
        Arrays.asList("start", "validate", "save", "finish"));
```

Dùng `ListIterator` để in ngược tên và chỉ số của từng phần tử. Không gọi `get(i)` trong mỗi lượt. Kết quả chỉ số phải là `3, 2, 1, 0`.

### Bài 3 — Xóa theo điều kiện

Cho:

```java
List<Integer> numbers = new ArrayList<Integer>(
        Arrays.asList(1, 2, 3, 4, 5, 6));
```

Triển khai **hai cách** xóa các số chẵn: (a) `Iterator.remove()`; (b) `removeIf(n -> n % 2 == 0)`. Cả hai phải tạo kết quả `[1, 3, 5]`. Không gọi `numbers.remove(...)` bên trong for-each.

### Bài 4 — Xóa ngược và giữ thứ tự

Cho:

```java
List<String> logs = new LinkedList<String>(
        Arrays.asList("OK-A", "ERR-B", "OK-C", "ERR-D"));
```

Duyệt ngược bằng `ListIterator` và xóa những dòng bắt đầu bằng `"ERR-"`. List cuối cùng phải còn `[OK-A, OK-C]` với thứ tự ban đầu của các phần tử được giữ lại.

### Bài 5 — Dữ liệu không thể xóa trực tiếp

Cho:

```java
List<String> labels = Arrays.asList("ok", "remove", "ok");
```

Giải thích vì sao `labels.remove(1)` không được hỗ trợ. Viết cách tạo `ArrayList<String>` mới chỉ gồm hai chuỗi `"ok"` mà không sửa list gốc.

### Bài 6 — So sánh chi phí

Giả sử có một `LinkedList` chứa rất nhiều phần tử. So sánh:

```java
for (int i = list.size() - 1; i >= 0; i--) {
    use(list.get(i));
}
```

và:

```java
ListIterator<T> it = list.listIterator(list.size());
while (it.hasPrevious()) {
    use(it.previous());
}
```

Đoạn trên là **mẫu thuật toán**, với `T` và `use(...)` đại diện cho kiểu và thao tác trong một phương thức cụ thể. Hãy giải thích vì sao cách thứ hai thường là `O(n)` cho việc duyệt toàn bộ `LinkedList`, còn cách đầu có thể thành `O(n²)`.

## 15. Checklist tự đánh giá

| Câu hỏi | Điểm cần nắm |
| --- | --- |
| Enhanced for có đưa ra index không? | Không. Nó cung cấp giá trị phần tử của từng lượt. |
| Enhanced for có cho duyệt ngược trực tiếp không? | Không. Chọn cấu trúc và iterator/vòng chỉ số phù hợp. |
| Với `ArrayList` cần chỉ số, nên dùng gì? | Vòng `for` theo index. |
| Với `LinkedList` cần duyệt ngược, nên dùng gì? | `ListIterator` bắt đầu từ `listIterator(size)`. |
| Xóa phần tử hiện tại khi đang duyệt collection bằng gì? | `Iterator.remove()` nếu được hỗ trợ, hoặc `ListIterator.remove()` khi duyệt hai chiều. |
| Nếu chỉ cần lọc danh sách có thể sửa? | `Collection.removeIf(...)` là lựa chọn rõ ràng trên Java 8+. |
| For-each có thể tạo danh sách kết quả mới mà không sửa nguồn? | Có; duyệt nguồn và thêm vào collection khác. |
| ConcurrentModificationException có chắc chắn được ném khi sửa sai không? | Không; fail-fast chỉ là best effort. |
| Xóa được phần tử khỏi mảng để giảm `length` không? | Không; độ dài mảng cố định. |
| `List` có luôn hỗ trợ remove không? | Không; phải xét implementation và hợp đồng cập nhật. |

## 16. Tài liệu chính thức

- [Java Language Specification `14.14.2 — Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): ý nghĩa của for-each trên mảng và `Iterable`.
- [API `Iterable<T>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): hợp đồng iterator và khả năng duyệt.
- [API `Iterator<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html): `hasNext`, `next`, `remove` và các điều kiện sử dụng.
- [API `ListIterator<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ListIterator.html): duyệt hai chiều, chỉ số và sửa collection.
- [API `Collection<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): `removeIf` và tính tùy chọn của thao tác sửa đổi.
- [API `ArrayList<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html): truy cập ngẫu nhiên, chỉnh sửa và fail-fast iterator.
- [API `LinkedList<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedList.html): danh sách liên kết và iterator.
- [API `ConcurrentModificationException` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ConcurrentModificationException.html): giới hạn của cơ chế fail-fast.

**Điều cần áp dụng:** For-each từ Java 5 vẫn là cách duyệt đơn giản, dễ đọc khi chỉ cần phần tử. Khi bài toán đòi hỏi **vị trí, thứ tự ngược hoặc xóa**, hãy chuyển sang vòng chỉ số, `ListIterator`, `Iterator.remove()` hoặc `removeIf` theo đúng khả năng của collection. Chọn công cụ theo yêu cầu xử lý và đặc tính dữ liệu sẽ giúp tránh lỗi đồng thời giữ mã Java hiện đại rõ ràng, hiệu quả.
