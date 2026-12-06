# Thứ tự duyệt phụ thuộc cấu trúc dữ liệu

> **Chương:** Vòng lặp for-each  
> **Phạm vi:** Hiểu thứ tự phần tử được duyệt bằng enhanced `for` trong Java 5 và Java hiện đại; phân biệt cấu trúc giữ thứ tự chèn, thứ tự theo chỉ số, thứ tự sắp xếp và cấu trúc không cam kết thứ tự.  
> **Nguyên tắc xuyên suốt:** Vòng lặp `for-each` **không tự sắp xếp** dữ liệu; thứ tự quan sát được đến từ mảng, `Iterable` và hợp đồng của cấu trúc dữ liệu được duyệt.

Java 5 giới thiệu vòng lặp enhanced `for` (thường gọi là **for-each**) để duyệt mảng và các đối tượng triển khai `Iterable`. Đây vẫn là cú pháp rất phổ biến trong Java hiện đại. Tuy nhiên, nhìn một đoạn `for (T value : collection)` **không đủ để kết luận** các giá trị xuất hiện theo thứ tự nào. Muốn biết thứ tự, cần xem loại dữ liệu thực tế và đặc tả của nó.

Ví dụ, cả ba vòng lặp bên dưới đều hợp lệ, nhưng có hợp đồng khác nhau:

```java
for (String name : namesList) { /* ... */ }
for (String name : namesHashSet) { /* ... */ }
for (String name : namesTreeSet) { /* ... */ }
```

Với `List`, vòng lặp đi theo thứ tự phần tử trong danh sách; với `HashSet`, thứ tự duyệt **không được bảo đảm**; với `TreeSet`, thứ tự duyệt tuân theo bộ so sánh của tập. Kiến thức này ảnh hưởng trực tiếp tới kết quả hiển thị, tạo báo cáo, kiểm thử, xuất dữ liệu và cách thiết kế API.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao cùng một cú pháp for-each lại cho thứ tự khác nhau với `List`, `Set`, `Map` và các cấu trúc khác.
2. Phân biệt **thứ tự theo vị trí**, **thứ tự chèn**, **thứ tự truy cập**, **thứ tự sắp xếp** và **thứ tự không cam kết**.
3. Dự đoán kết quả duyệt của mảng, `ArrayList`, `LinkedHashSet`, `TreeSet`, `LinkedHashMap` và `TreeMap`.
4. Duyệt `Map` đúng cách qua `entrySet()`, `keySet()` hoặc `values()` mà không ngộ nhận mọi map có thứ tự.
5. Nhận biết những ngoại lệ dễ nhầm: `PriorityQueue`, `Set.of(...)`, `Map.of(...)`, access-order map và cấu trúc đồng thời.
6. Chọn cấu trúc và viết kiểm thử phù hợp khi chương trình thực sự yêu cầu thứ tự ổn định.

## 2. For-each duyệt như thế nào?

### 2.1. Mảng: thứ tự chỉ số từ đầu tới cuối

Với mảng, enhanced `for` duyệt phần tử theo thứ tự chỉ số tăng dần, bắt đầu từ `0`:

```java
int[] scores = {30, 10, 20};

for (int score : scores) {
    System.out.print(score + " ");
}
// 30 10 20
```

Thứ tự này do **mảng** quyết định, không phải vì for-each sắp xếp các điểm. Nếu viết vòng lặp truyền thống tương đương về thứ tự, ta sẽ đi từ chỉ số `0` tới `scores.length - 1`:

```java
for (int i = 0; i < scores.length; i++) {
    System.out.print(scores[i] + " ");
}
```

Nếu cần duyệt **ngược**, enhanced for-each không cung cấp chỉ số hay chế độ đảo chiều; hãy dùng vòng `for` theo chỉ số hoặc tạo cách duyệt đảo phù hợp.

### 2.2. `Iterable`: thứ tự đến từ `Iterator`

Đối với đối tượng triển khai `Iterable<T>`, for-each dựa vào iterator mà đối tượng cung cấp. Có thể hiểu ở mức ý tưởng:

```java
for (String name : names) {
    System.out.println(name);
}

// Về mặt duyệt, tương đương:
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
```

Đây là minh họa, trong một chương trình đầy đủ cần khai báo `names` và import `java.util.Iterator`. Trình biên dịch xử lý mảng khác với `Iterable`, nhưng **không tự đổi thứ tự** của iterator.

Một lớp tự triển khai `Iterable<T>` có thể cung cấp iterator đi từ cuối về đầu, đi theo BFS/DFS hoặc đi theo một quy ước miền dữ liệu. Vì vậy, `Iterable` **định nghĩa khả năng duyệt**, chứ không tự cam kết thứ tự chèn hay thứ tự tăng dần.

### 2.3. Không phải đối tượng nào cũng dùng trực tiếp được for-each

```java
Map<String, Integer> ages = Map.of("An", 20);

// for (var item : ages) { } // Không hợp lệ: Map không phải Iterable

for (Map.Entry<String, Integer> item : ages.entrySet()) {
    System.out.println(item.getKey() + ": " + item.getValue());
}
```

`Map` có thể được duyệt thông qua những collection view như `entrySet()` hoặc `keySet()`. **Thứ tự của view phụ thuộc vào hợp đồng thứ tự của map**, không phải do cú pháp for-each.

## 3. Bốn nhóm thứ tự dễ nhầm lẫn

| Kiểu thứ tự | Ý nghĩa | Cấu trúc tiêu biểu |
| --- | --- | --- |
| **Thứ tự theo chỉ số/vị trí** | Phần tử được duyệt theo vị trí hiện có từ đầu danh sách tới cuối | Mảng, `List` như `ArrayList` |
| **Thứ tự chèn** (*insertion order*) | Phần tử/khóa mới được đưa vào trước sẽ được duyệt trước; có quy tắc riêng khi thay thế hoặc xóa/chèn lại | `LinkedHashSet`, `LinkedHashMap` ở chế độ mặc định |
| **Thứ tự sắp xếp** (*sorted order*) | Phần tử/khóa được duyệt theo natural ordering hoặc `Comparator` | `TreeSet`, `TreeMap` |
| **Không cam kết thứ tự** (*unspecified order*) | API không hứa về thứ tự; kết quả quan sát được có thể khác giữa môi trường, lần chạy hoặc sau khi cấu trúc thay đổi | `HashSet`, `HashMap`, `Set.of(...)` |

**Không cam kết thứ tự không đồng nghĩa với ngẫu nhiên.** Một `HashSet` có thể nhiều lần in ra đúng cùng một dãy trong một môi trường nhất định; điều đó vẫn **không phải** là bảo đảm của API. Không nên lấy thứ tự quan sát được trong thử nghiệm làm hợp đồng chương trình.

Ngoài ra, **thứ tự chèn** khác **thứ tự sắp xếp**. Dữ liệu được thêm vào theo thứ tự `["C", "A", "B"]` có thể được duyệt đúng `C, A, B` trong cấu trúc giữ thứ tự chèn nhưng thành `A, B, C` trong cấu trúc sắp xếp tự nhiên.

## 4. Mảng và `List`: thứ tự duyệt theo vị trí

Các triển khai phổ biến của `List` như `ArrayList` và `LinkedList` duy trì thứ tự phần tử theo chỉ số. Phần tử có thể trùng nhau, và phương thức như `add(index, element)` có thể thay đổi vị trí các phần tử tiếp theo.

Ví dụ hoàn chỉnh trong `ListOrderDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class ListOrderDemo {
    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>();
        tasks.add("Kiểm tra");
        tasks.add("Triển khai");
        tasks.add("Theo dõi");

        for (String task : tasks) {
            System.out.println(task);
        }
        // Kiểm tra
        // Triển khai
        // Theo dõi

        tasks.add(1, "Duyệt thay đổi");
        System.out.println(tasks);
        // [Kiểm tra, Duyệt thay đổi, Triển khai, Theo dõi]
    }
}
```

`List` cam kết thứ tự theo vị trí phần tử, nhưng **không cam kết luôn theo thời điểm thêm** nếu chương trình chủ động chèn ở vị trí khác, sắp xếp danh sách hay xóa phần tử. Cụ thể, `Collections.sort(...)` hoặc `List.sort(...)` thay đổi thứ tự theo bộ so sánh; for-each lần sau đi theo **thứ tự mới của danh sách**.

### Khi cần đảo chiều

Với `List`, cách trực tiếp và rõ ràng là dùng chỉ số:

```java
for (int i = tasks.size() - 1; i >= 0; i--) {
    System.out.println(tasks.get(i));
}
```

Cách trên phù hợp cho danh sách truy cập ngẫu nhiên hiệu quả như `ArrayList`. Với danh sách liên kết lớn, gọi `get(i)` lặp đi lặp lại có thể tốn chi phí; có thể dùng `ListIterator` từ cuối:

```java
ListIterator<String> cursor = tasks.listIterator(tasks.size());
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
```

Đoạn trên cần import `java.util.ListIterator` và một biến `tasks` đã có. Điểm chính: muốn thứ tự khác, hãy chọn **cách duyệt phù hợp** thay vì giả định for-each sẽ tự hiểu ý định.

## 5. `Set`: không trùng lặp không có nghĩa là có thứ tự

`Set` bảo đảm không có hai phần tử bằng nhau theo quy tắc của nó; **interface `Set` tự nó không xác định một thứ tự duyệt chung**. Các triển khai khác nhau cung cấp hợp đồng khác nhau.

### 5.1. `HashSet`: không dựa vào thứ tự quan sát được

```java
Set<String> tags = new HashSet<>();
tags.add("java");
tags.add("api");
tags.add("generic");

for (String tag : tags) {
    System.out.println(tag);
}
// Không nên ghi một thứ tự đầu ra cố định cho đoạn này.
```

Ví dụ giả định có import `java.util.Set` và `java.util.HashSet`. `HashSet` không hứa thứ tự của iterator; thứ tự có thể phụ thuộc cách phân bố phần tử trong cấu trúc băm và thay đổi theo điều kiện triển khai.

Việc phần tử có hash code hoặc chuỗi được thêm theo một thứ tự nào đó **không cấp cho iterator một bảo đảm sắp xếp**. Khi yêu cầu nghiệp vụ cần xuất dữ liệu lặp lại một cách ổn định, không nên dùng trực tiếp thứ tự của `HashSet`.

### 5.2. `LinkedHashSet`: thứ tự chèn

`LinkedHashSet` duy trì thứ tự lần đầu các phần tử được chèn vào tập. Thêm lại phần tử đã có không làm nó nhảy xuống cuối.

Ví dụ hoàn chỉnh trong `SetOrderDemo.java`:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.TreeSet;

public class SetOrderDemo {
    public static void main(String[] args) {
        Set<String> insertion = new LinkedHashSet<>();
        insertion.add("C");
        insertion.add("A");
        insertion.add("B");
        insertion.add("A"); // Đã có, không tạo phần tử mới

        System.out.println(insertion); // [C, A, B]

        Set<String> sorted = new TreeSet<>(insertion);
        System.out.println(sorted);    // [A, B, C]
    }
}
```

Nếu xóa `"A"` rồi thêm lại, phần tử đó sẽ xuất hiện ở cuối thứ tự chèn của `LinkedHashSet`. Điều này hữu ích khi cần loại trùng nhưng vẫn giữ **thứ tự xuất hiện lần đầu** trong dữ liệu đầu vào.

### 5.3. `TreeSet`: thứ tự theo comparator hoặc natural ordering

`TreeSet` là một `NavigableSet` có sắp xếp. Với `String`, nếu không truyền comparator, nó dùng thứ tự tự nhiên của chuỗi (theo cách `String.compareTo` xác định), **không phải thứ tự từ điển theo ngôn ngữ người dùng**.

```java
Set<Integer> values = new TreeSet<>();
values.add(20);
values.add(5);
values.add(10);

for (Integer value : values) {
    System.out.print(value + " ");
}
// 5 10 20
```

Có thể thay quy tắc bằng comparator:

```java
Set<Integer> descending = new TreeSet<>(
        java.util.Comparator.reverseOrder());
descending.add(20);
descending.add(5);
descending.add(10);
System.out.println(descending); // [20, 10, 5]
```

Với sorted set, **bộ so sánh còn ảnh hưởng tới việc xem hai phần tử có trùng hay không**: nếu comparator trả `0` cho hai giá trị thì tập coi chúng như cùng một phần tử theo quy tắc sắp xếp. Vì vậy comparator không nhất quán với `equals` có thể tạo hành vi bất ngờ. Không thay đổi thuộc tính dùng để sắp xếp của phần tử đang nằm trong `TreeSet`.

### 5.4. `EnumSet`: thứ tự khai báo enum

`EnumSet` (xuất hiện từ Java 5) là một tập chuyên biệt cho một kiểu enum và duyệt phần tử theo **thứ tự khai báo các hằng enum**, bất kể thứ tự gọi `add`:

```java
import java.util.EnumSet;

enum Stage { DRAFT, REVIEW, APPROVED }

public class EnumSetOrderDemo {
    public static void main(String[] args) {
        EnumSet<Stage> stages = EnumSet.noneOf(Stage.class);
        stages.add(Stage.APPROVED);
        stages.add(Stage.DRAFT);
        stages.add(Stage.REVIEW);

        for (Stage stage : stages) {
            System.out.println(stage);
        }
        // DRAFT
        // REVIEW
        // APPROVED
    }
}
```

Đây là quy tắc đáng dùng khi biểu diễn một tập các trạng thái/khả năng được định nghĩa bằng enum; không cần tự chuyển qua `TreeSet` để lấy thứ tự khai báo.

## 6. `Map`: duyệt theo khóa, giá trị hoặc cặp khóa–giá trị

`Map` không trực tiếp triển khai `Iterable`, nhưng cung cấp những collection view:

- `keySet()`: tập khóa, dùng khi chỉ cần khóa.
- `values()`: collection các giá trị, có thể chứa giá trị trùng nhau.
- `entrySet()`: tập các `Map.Entry<K,V>`, dùng khi cần đồng thời khóa và giá trị.

Ví dụ duyệt map trong `MapIterationDemo.java`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class MapIterationDemo {
    public static void main(String[] args) {
        Map<String, Integer> stock = new LinkedHashMap<>();
        stock.put("C", 30);
        stock.put("A", 10);
        stock.put("B", 20);

        for (Map.Entry<String, Integer> entry : stock.entrySet()) {
            System.out.println(entry.getKey() + "=" + entry.getValue());
        }
        // C=30
        // A=10
        // B=20

        for (String key : stock.keySet()) {
            System.out.println(key);
        }
        // C, A, B (mỗi dòng một khóa)

        for (Integer quantity : stock.values()) {
            System.out.println(quantity);
        }
        // 30, 10, 20 (mỗi dòng một giá trị)
    }
}
```

Ba view của cùng `LinkedHashMap` có thứ tự tương ứng với thứ tự duyệt các mục của map. Đối với một map **không cam kết thứ tự** như `HashMap`, gọi `entrySet()` không làm dữ liệu trở nên có thứ tự.

Thông thường, nếu cần cả khóa lẫn giá trị, nên dùng `entrySet()` để có sẵn hai giá trị trong mỗi lượt lặp, thay vì duyệt `keySet()` rồi gọi `map.get(key)` lặp lại.

## 7. `HashMap`, `LinkedHashMap` và `TreeMap`

Các lớp đều hiện thực `Map<K,V>` nhưng có quy tắc thứ tự khác nhau.

| Triển khai | Thứ tự khi duyệt `entrySet()` | Ứng dụng thường gặp |
| --- | --- | --- |
| `HashMap` | **Không cam kết** | Tra cứu khóa–giá trị khi thứ tự không quan trọng |
| `LinkedHashMap` mặc định | **Thứ tự chèn** của các khóa | Báo cáo hoặc xử lý cần tái hiện thứ tự thêm vào |
| `LinkedHashMap` cấu hình access-order | **Thứ tự truy cập**, từ ít được truy cập gần đây tới mới được truy cập gần đây | Nền tảng cho một số mô hình cache |
| `TreeMap` | **Thứ tự sắp xếp các khóa** theo natural ordering hoặc comparator | Bảng thống kê, tra cứu theo khoảng khóa, xuất dữ liệu có sắp xếp |
| `EnumMap` | **Thứ tự khai báo hằng enum** | Ánh xạ sử dụng enum làm khóa |

### 7.1. `HashMap`: không kiểm thử dựa trên thứ tự in

```java
Map<String, Integer> map = new HashMap<>();
map.put("C", 3);
map.put("A", 1);
map.put("B", 2);

for (Map.Entry<String, Integer> entry : map.entrySet()) {
    System.out.println(entry.getKey());
}
// Không có thứ tự được API bảo đảm.
```

Việc các khóa tình cờ được in theo thứ tự chữ cái trong một lần chạy không chứng minh rằng `HashMap` luôn sắp xếp. Thay đổi dữ liệu, kích thước bảng băm hoặc cách triển khai có thể làm thứ tự thay đổi.

### 7.2. `LinkedHashMap` mặc định: thứ tự chèn khóa

```java
Map<String, Integer> events = new LinkedHashMap<>();
events.put("LOGIN", 1);
events.put("UPDATE", 2);
events.put("LOGOUT", 3);
events.put("LOGIN", 4); // Cập nhật giá trị, không đổi vị trí khóa

System.out.println(events.keySet());
// [LOGIN, UPDATE, LOGOUT]
```

Nếu xóa `"LOGIN"` rồi chèn lại, khóa này trở thành một mục mới ở cuối thứ tự chèn.

### 7.3. `LinkedHashMap` ở access-order: thao tác đọc cũng ảnh hưởng thứ tự

Đây là trường hợp dễ gây lỗi logic nếu mã đang giả định rằng một map “giữ thứ tự” luôn là insertion-order:

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class AccessOrderDemo {
    public static void main(String[] args) {
        Map<String, Integer> cache = new LinkedHashMap<>(
                16, 0.75f, true); // true: access-order

        cache.put("A", 1);
        cache.put("B", 2);
        cache.put("C", 3);
        System.out.println(cache.keySet()); // [A, B, C]

        cache.get("A"); // A vừa được truy cập
        System.out.println(cache.keySet()); // [B, C, A]
    }
}
```

Ở chế độ access-order, những thao tác phù hợp như `get` có thể đưa mục được truy cập về cuối thứ tự; đặc biệt, việc `get` một khóa trong lúc đang duyệt map có thể thay đổi cấu trúc thứ tự và làm iterator fail-fast báo `ConcurrentModificationException`. Vì vậy, không nên vừa duyệt bằng `entrySet()` vừa truy cập lại các khóa bằng `get` trên chính access-order map.

### 7.4. `TreeMap`: thứ tự theo khóa

```java
import java.util.Map;
import java.util.TreeMap;

public class TreeMapOrderDemo {
    public static void main(String[] args) {
        Map<Integer, String> byYear = new TreeMap<>();
        byYear.put(2026, "Hoàn thành");
        byYear.put(2024, "Khởi động");
        byYear.put(2025, "Triển khai");

        for (Map.Entry<Integer, String> entry : byYear.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
        // 2024: Khởi động
        // 2025: Triển khai
        // 2026: Hoàn thành
    }
}
```

`TreeMap` sắp xếp **theo khóa**, không theo giá trị. Muốn sắp xếp các mục theo giá trị, hãy tạo danh sách entry và áp dụng comparator thích hợp; bản thân `TreeMap` không giải quyết yêu cầu này bằng `entrySet()`.

### 7.5. `EnumMap`: thứ tự khai báo hằng enum

`EnumMap` (Java 5) là map chuyên biệt cho khóa kiểu enum, và các view được duyệt theo thứ tự hằng enum khai báo:

```java
import java.util.EnumMap;
import java.util.Map;

enum Level { LOW, MEDIUM, HIGH }

public class EnumMapOrderDemo {
    public static void main(String[] args) {
        Map<Level, String> labels = new EnumMap<>(Level.class);
        labels.put(Level.HIGH, "Cao");
        labels.put(Level.LOW, "Thấp");

        for (Map.Entry<Level, String> entry : labels.entrySet()) {
            System.out.println(entry.getKey());
        }
        // LOW
        // HIGH
    }
}
```

## 8. `Queue` và `Deque`: thứ tự duyệt có thể khác thứ tự lấy phần tử

Một nhầm lẫn rất phổ biến là cho rằng `PriorityQueue` luôn được duyệt theo mức ưu tiên vì `poll()` lấy phần tử theo ưu tiên. Đây là **hai hợp đồng khác nhau**.

### 8.1. `PriorityQueue`: iterator không được bảo đảm theo ưu tiên

```java
import java.util.PriorityQueue;
import java.util.Queue;

public class PriorityQueueOrderDemo {
    public static void main(String[] args) {
        Queue<Integer> queue = new PriorityQueue<>();
        queue.add(30);
        queue.add(10);
        queue.add(20);

        // Chỉ minh họa: không được giả định for-each in 10, 20, 30.
        for (Integer value : queue) {
            System.out.println(value);
        }

        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 10 20 30
    }
}
```

`PriorityQueue` dùng cấu trúc heap. Iterator của nó **không cam kết** trình tự phần tử tăng dần theo comparator; `peek()` và `poll()` mới gắn với quy tắc ưu tiên. Nếu chỉ cần xem thứ tự ưu tiên mà không làm cạn hàng đợi gốc, có thể tạo một bản sao `PriorityQueue` rồi liên tiếp `poll()` từ bản sao. Nếu cần thứ tự được sắp xếp và duyệt nhiều lần, cân nhắc cấu trúc sorted collection phù hợp với yêu cầu trùng lặp.

### 8.2. `ArrayDeque`: từ đầu tới cuối deque

`ArrayDeque` có iterator duyệt từ **đầu (head) đến cuối (tail)**, còn `descendingIterator()` duyệt ngược lại.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

public class DequeOrderDemo {
    public static void main(String[] args) {
        Deque<String> pending = new ArrayDeque<>();
        pending.addLast("B");
        pending.addFirst("A");
        pending.addLast("C");

        for (String item : pending) {
            System.out.print(item + " ");
        }
        // A B C

        System.out.println();
        Iterator<String> backwards = pending.descendingIterator();
        while (backwards.hasNext()) {
            System.out.print(backwards.next() + " ");
        }
        // C B A
    }
}
```

**Kết luận từ hai ví dụ:** không thể suy từ “đây là Queue” rằng iterator sẽ luôn đi theo cùng thứ tự với `poll()`. Cần đọc hợp đồng của từng implementation.

## 9. Factory collections hiện đại: `List.of` khác `Set.of` và `Map.of`

Các factory method `List.of(...)`, `Set.of(...)` và `Map.of(...)` được giới thiệu từ Java 9; chúng rất phổ biến hiện nay. Quy tắc thứ tự của chúng **không giống nhau**:

```java
List<String> list = List.of("C", "A", "B");
Set<String> set = Set.of("C", "A", "B");
Map<String, Integer> map = Map.of("C", 3, "A", 1, "B", 2);

System.out.println(list); // [C, A, B]
// Không giả định thứ tự in của set hoặc map.
```

| API | Cam kết thứ tự duyệt | Lưu ý |
| --- | --- | --- |
| `List.of(...)` | Giữ thứ tự phần tử theo vị trí đối số | Không cho sửa cấu trúc; không nhận `null` |
| `Set.of(...)` | Không cam kết | Không cho sửa; không nhận `null` hoặc phần tử trùng |
| `Map.of(...)` | Không cam kết | Không cho sửa; không nhận khóa/giá trị `null` hoặc khóa trùng |
| `List.copyOf(collection)` | Tạo list có thứ tự theo lượt duyệt collection nguồn tại thời điểm copy | Nếu nguồn không có thứ tự xác định, list kết quả cũng không có quy luật thứ tự mong đợi từ nguồn |
| `Set.copyOf(collection)` | Không cam kết | Có thể loại phần tử trùng; thứ tự của nguồn không trở thành cam kết |
| `Map.copyOf(map)` | Không cam kết | Không tự giữ hợp đồng thứ tự chèn của `LinkedHashMap` |

Ví dụ, `List.copyOf(hashSet)` tạo một danh sách có thứ tự **cố định theo những phần tử đã đọc trong lượt copy đó**, nhưng vì `HashSet` không cam kết thứ tự duyệt nên không được coi kết quả là danh sách đã sắp xếp. Nếu cần xuất theo thứ tự cố định, hãy **sắp xếp rõ ràng** sau khi sao chép hoặc dùng nguồn có hợp đồng thứ tự đáp ứng yêu cầu.

## 10. For-each và thay đổi collection trong lúc duyệt

Thứ tự duyệt có nghĩa khi collection có trạng thái ổn định trong lượt duyệt. Nhiều iterator của collections thông thường là **fail-fast**, có thể ném `ConcurrentModificationException` nếu collection bị sửa cấu trúc theo cách không được iterator hỗ trợ trong lúc đang duyệt:

```java
List<String> names = new ArrayList<>(List.of("A", "B", "C"));

// Không nên làm:
// for (String name : names) {
//     if (name.equals("B")) {
//         names.remove(name); // Có thể gây ConcurrentModificationException
//     }
// }
```

Khi muốn xóa phần tử theo điều kiện, có thể dùng API hiện đại `removeIf` (Java 8) nếu collection hỗ trợ:

```java
names.removeIf("B"::equals);
System.out.println(names); // [A, C]
```

Hoặc dùng chính `Iterator.remove()` khi iterator đó hỗ trợ:

```java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    if (iterator.next().equals("A")) {
        iterator.remove();
    }
}
```

Hai ví dụ trên cần import các loại dữ liệu tương ứng; phương thức `removeIf` và method reference là những bổ sung từ Java 8. Fail-fast là cơ chế giúp phát hiện lỗi trong những tình huống thường gặp, **không phải** bảo đảm phát hiện mọi sửa đổi đồng thời. Để xử lý đa luồng cần cách đồng bộ hoặc collection được thiết kế cho truy cập đồng thời.

**Lưu ý về thứ tự:** thay đổi cấu trúc khi duyệt không chỉ có nguy cơ ném ngoại lệ; còn có thể làm giả định “đang duyệt một danh sách cố định” trở nên không đúng. Với `LinkedHashMap` access-order, ngay cả `get()` cũng có thể cập nhật thứ tự và tác động đến iterator đang hoạt động.

## 11. Collection đồng thời: đừng nhầm thứ tự với snapshot và tính nhất quán

Các API `java.util.concurrent` do Java 5 giới thiệu tiếp tục giữ vai trò quan trọng. Tuy nhiên, **mỗi kiểu collection đồng thời có quy tắc iterator riêng**:

- `ConcurrentHashMap`: không cam kết thứ tự duyệt; iterator **weakly consistent**, có thể phản ánh một số thay đổi đồng thời và không ném `ConcurrentModificationException` theo cơ chế fail-fast thông thường.
- `CopyOnWriteArrayList`: có thứ tự theo vị trí phần tử như một `List`, nhưng iterator dùng **snapshot mảng** tại thời điểm tạo iterator; những thay đổi sau đó không xuất hiện trong lượt duyệt ấy.
- `ConcurrentSkipListMap`: map đồng thời có sắp xếp theo khóa; iterator weakly consistent và duyệt theo quy tắc sắp xếp của map.

Ví dụ về snapshot iteration:

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public class SnapshotIteratorDemo {
    public static void main(String[] args) {
        CopyOnWriteArrayList<String> values = new CopyOnWriteArrayList<>();
        values.add("A");
        values.add("B");

        Iterator<String> snapshot = values.iterator();
        values.add("C");

        while (snapshot.hasNext()) {
            System.out.print(snapshot.next() + " ");
        }
        // A B

        System.out.println();
        for (String value : values) {
            System.out.print(value + " ");
        }
        // A B C
    }
}
```

Đối với xử lý đồng thời, một iterator có thứ tự sắp xếp hoặc thứ tự theo vị trí chưa chắc cho thấy **mọi thay đổi trong lúc duyệt**. Cần phân biệt ba câu hỏi:

1. Phần tử có thứ tự so sánh hoặc thứ tự vị trí hay không?
2. Iterator quan sát những phiên bản dữ liệu nào?
3. Collection có cho phép truy cập/sửa đổi đồng thời và cam kết nhất quán như thế nào?

Không nên suy diễn rằng dùng `ConcurrentHashMap` thì for-each sẽ in theo thứ tự chèn, hoặc rằng nó sẽ phản ánh đúng cùng một snapshot dữ liệu khi có nhiều luồng cùng cập nhật.

## 12. So sánh for-each với Stream và yêu cầu thứ tự

Java 8 bổ sung Stream API. Dù `for-each` và `stream().forEach(...)` trông giống nhau, **không nên coi chúng là một cơ chế thứ tự giống hệt nhau**, đặc biệt khi chạy song song.

```java
List<String> values = List.of("C", "A", "B");

for (String value : values) {
    System.out.print(value + " ");
}
// C A B: List có thứ tự theo vị trí.

System.out.println();
values.parallelStream().forEach(System.out::print);
// KHÔNG bảo đảm thứ tự C A B.

System.out.println();
values.parallelStream().forEachOrdered(System.out::print);
// CAB: giữ encounter order của nguồn List.
```

`forEachOrdered` có ý nghĩa khi nguồn stream có **encounter order**. Nếu nguồn là `HashSet` hoặc `HashMap` không cam kết thứ tự, gọi `forEachOrdered` không tự tạo thứ tự tăng dần hay thứ tự chèn cho nguồn.

Nếu muốn sắp xếp thực sự, hãy sử dụng `sorted()` trên stream hoặc tạo một bản sao list và gọi `sort(...)` với comparator phù hợp:

```java
List<String> ordered = values.stream()
        .sorted()
        .toList(); // Stream.toList(): Java 16+
System.out.println(ordered); // [A, B, C]
```

**Phân biệt ba khái niệm:** `for-each` là cú pháp duyệt; stream có *encounter order* tùy nguồn và các bước trung gian; `sorted()` là thao tác **chủ động sắp xếp**.

## 13. Chọn cấu trúc khi yêu cầu nghiệp vụ cần thứ tự

Không có một cấu trúc duy nhất tốt nhất cho mọi bài toán. Hãy chọn theo **hợp đồng đầu ra** trước khi chọn cách duyệt:

| Yêu cầu | Lựa chọn phù hợp | Vì sao |
| --- | --- | --- |
| Giữ nguyên thứ tự các mục và cho phép trùng | `ArrayList<T>` hoặc `List<T>` thích hợp | Có thứ tự theo vị trí; giữ trùng lặp |
| Loại trùng nhưng giữ lần xuất hiện đầu tiên | `LinkedHashSet<T>` | Giữ thứ tự chèn; phần tử lặp không được thêm lần nữa |
| Chỉ cần tập duy nhất, không quan tâm thứ tự | `HashSet<T>` | Không phải duy trì hợp đồng thứ tự |
| Tập phần tử luôn được duyệt theo comparator | `TreeSet<T>` | Duyệt theo thứ tự sắp xếp |
| Tra cứu map và xuất theo thứ tự nhập khóa | `LinkedHashMap<K,V>` mặc định | Giữ thứ tự chèn |
| Map duyệt theo khóa từ nhỏ tới lớn / comparator | `TreeMap<K,V>` | Sorted map |
| Tập hoặc map với khóa enum | `EnumSet<E>` hoặc `EnumMap<E,V>` | Duyệt theo thứ tự khai báo enum |
| Xử lý các phần tử theo mức ưu tiên | `PriorityQueue<T>` với `poll()` | Thao tác lấy phần tử mới tuân thứ tự ưu tiên |
| Chỉ cần sắp xếp khi xuất báo cáo | Tạo bản sao `List<T>` và gọi `sort(...)` | Tránh biến dữ liệu nguồn thành cấu trúc khác khi không cần |

### Ví dụ thực tế: xuất danh sách mã duy nhất theo thứ tự nhận được

Một dịch vụ nhận các mã yêu cầu: `["REQ-3", "REQ-1", "REQ-3", "REQ-2"]`. Nếu yêu cầu là **loại trùng và giữ thứ tự xuất hiện lần đầu**, `LinkedHashSet` khớp trực tiếp:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class RequestOrderDemo {
    public static void main(String[] args) {
        List<String> input = List.of(
                "REQ-3", "REQ-1", "REQ-3", "REQ-2");

        Set<String> unique = new LinkedHashSet<>(input);

        for (String code : unique) {
            System.out.println(code);
        }
        // REQ-3
        // REQ-1
        // REQ-2
    }
}
```

Nếu nghiệp vụ thay đổi thành **xuất theo thứ tự tăng dần mã yêu cầu**, có thể dùng `TreeSet` hoặc sắp xếp một danh sách đã loại trùng. Đừng chỉ đổi cách viết vòng lặp: cần đổi **cách biểu diễn hoặc xử lý dữ liệu** để đáp ứng hợp đồng mới.

## 14. Các lỗi tư duy thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “For-each tự duyệt theo thứ tự tăng dần.” | Sai: nó theo thứ tự chỉ số mảng hoặc iterator của đối tượng. |
| “Vì `HashSet` in theo A, B, C nên nó sắp xếp.” | Không được dựa vào trật tự quan sát; API không cam kết. |
| “`Set` luôn không có thứ tự.” | Sai: `LinkedHashSet` giữ thứ tự chèn, `TreeSet` sắp xếp và `EnumSet` theo khai báo enum. |
| “`LinkedHashMap` luôn giữ thứ tự chèn.” | Cần kiểm tra cấu hình; access-order có thể đổi thứ tự khi truy cập. |
| “Dùng `Map.entrySet()` bảo đảm thứ tự map.” | Không; view tuân hợp đồng của map gốc. |
| “Duyệt `PriorityQueue` sẽ ra thứ tự `poll()`.” | Sai: iterator không cam kết theo ưu tiên; `poll()` mới dùng quy tắc ưu tiên. |
| “`Set.of` giữ thứ tự đối số giống `List.of`.” | Không có bảo đảm; khác với `List.of`. |
| “Thứ tự duyệt ổn định một lần nghĩa là bảo đảm mọi lần.” | Sai: cần dựa vào hợp đồng API, không dựa trên một kết quả chạy thử. |
| “`parallelStream().forEach(...)` tương đương thứ tự với for-each.” | Sai: `forEach` của parallel stream không bảo đảm encounter order. |
| “Iterator fail-fast luôn phát hiện mọi thay đổi đồng thời.” | Sai: fail-fast là cơ chế cố gắng phát hiện lỗi, không phải bảo đảm an toàn luồng. |

## 15. Bài tập thực hành

### Bài 1 — Dự đoán thứ tự

```java
List<String> list = new ArrayList<>(List.of("B", "A", "C"));
Set<String> hash = new HashSet<>(list);
Set<String> linked = new LinkedHashSet<>(list);
Set<String> tree = new TreeSet<>(list);
```

**Yêu cầu:** Cho biết cấu trúc nào có thể khẳng định thứ tự khi duyệt bằng for-each; giải thích kết quả, không nêu một thứ tự cố định cho `hash`.

**Gợi ý đáp án:** `list` → B, A, C; `linked` → B, A, C; `tree` → A, B, C; `hash` không có hợp đồng thứ tự.

### Bài 2 — Loại trùng theo thứ tự xuất hiện

Đầu vào là `List.of("API", "Java", "API", "Enum", "Java")`. Viết mã loại các mục trùng nhau nhưng giữ thứ tự xuất hiện lần đầu. Sau đó giải thích vì sao `HashSet` không phải lựa chọn thể hiện rõ yêu cầu.

**Gợi ý:**

```java
List<String> input = List.of("API", "Java", "API", "Enum", "Java");
Set<String> uniqueInOrder = new LinkedHashSet<>(input);
System.out.println(uniqueInOrder); // [API, Java, Enum]
```

### Bài 3 — Duyệt `Map` theo khóa

Bạn nhận một `Map<Integer, String>` với các khóa `30`, `10`, `20`. Hãy tạo một view/cấu trúc thích hợp để in mỗi cặp khóa–giá trị theo thứ tự khóa tăng dần, dù map nguồn không cam kết thứ tự.

**Gợi ý:**

```java
Map<Integer, String> source = new HashMap<>();
source.put(30, "C");
source.put(10, "A");
source.put(20, "B");

Map<Integer, String> sortedByKey = new TreeMap<>(source);
for (Map.Entry<Integer, String> entry : sortedByKey.entrySet()) {
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
// 10=A, 20=B, 30=C (mỗi mục một dòng)
```

### Bài 4 — Mức ưu tiên có giống thứ tự duyệt?

Tạo một `PriorityQueue<Integer>` và thêm `9`, `1`, `5`. So sánh thứ tự for-each với chuỗi kết quả `poll()`. Kết luận nào là hợp đồng ổn định?

**Gợi ý đáp án:** Không được khẳng định thứ tự từ for-each. Với bộ so sánh tự nhiên, các lần `poll()` lần lượt trả 1, 5, 9.

### Bài 5 — Vì sao access-order đổi thứ tự?

Khởi tạo `new LinkedHashMap<String, Integer>(16, 0.75f, true)`, thêm A, B, C, rồi `get("A")`. Dự đoán `keySet()`. Giải thích vì sao việc đọc lại một khóa ngay trong vòng lặp có thể không an toàn.

**Gợi ý đáp án:** Thứ tự sau truy cập là B, C, A. Lệnh truy cập có thể thay đổi cấu trúc thứ tự, làm iterator đang hoạt động bị vô hiệu và gây `ConcurrentModificationException`.

### Bài 6 — Kiểm thử đúng một yêu cầu thứ tự

Viết kiểm thử cho hàm trả danh sách mã theo thứ tự xuất hiện đầu tiên, đồng thời viết một kiểm thử cho hàm chỉ trả **tập** mã không trùng và **không có yêu cầu thứ tự**. Hai kiểm thử nên so sánh dữ liệu như thế nào?

**Gợi ý đáp án:** Với API cam kết thứ tự, kiểm tra cả thứ tự và phần tử, chẳng hạn so sánh `List` mong đợi. Với API không cam kết thứ tự, so sánh tập phần tử hoặc số lượng và tính thuộc tập; không viết assertion dựa vào thứ tự in của `HashSet`.

## 16. Checklist trước khi đi tiếp

- [ ] Tôi biết for-each đi theo thứ tự chỉ số đối với mảng và theo iterator đối với `Iterable`.
- [ ] Tôi phân biệt thứ tự vị trí, thứ tự chèn, thứ tự truy cập và thứ tự sắp xếp.
- [ ] Tôi không suy ra thứ tự ổn định từ `HashSet`, `HashMap`, `Set.of` hoặc `Map.of`.
- [ ] Tôi biết `LinkedHashSet` và `LinkedHashMap` mặc định giữ thứ tự chèn, còn `TreeSet` và `TreeMap` duyệt theo comparator.
- [ ] Tôi biết `EnumSet` và `EnumMap` duyệt theo thứ tự khai báo hằng enum.
- [ ] Tôi hiểu `Map` phải duyệt qua collection view và thứ tự của view đến từ map gốc.
- [ ] Tôi không nhầm thứ tự iterator của `PriorityQueue` với thứ tự `poll()`.
- [ ] Tôi kiểm tra cấu hình access-order của `LinkedHashMap` trước khi cho rằng thao tác đọc không ảnh hưởng thứ tự.
- [ ] Tôi phân biệt lỗi sửa collection khi lặp với vấn đề thứ tự duyệt, và nhận diện iterator có snapshot/weakly consistent trong môi trường đồng thời.
- [ ] Tôi chọn cấu trúc dựa trên **yêu cầu thứ tự của API** trước khi viết vòng for-each hoặc phép kiểm thử.

## Tài liệu tham khảo

- [Java Language Specification — §14.14.2 Enhanced for Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.14.2): cách ngôn ngữ định nghĩa enhanced for với mảng và `Iterable`.
- [Java SE API — `Iterable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html): hợp đồng iterator.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): collection có thứ tự theo vị trí.
- [Java SE API — `HashSet`, `LinkedHashSet` và `TreeSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashSet.html): các hợp đồng thứ tự khác nhau của set; xem thêm tài liệu từng lớp.
- [Java SE API — `HashMap`, `LinkedHashMap` và `TreeMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html): thứ tự chèn và thứ tự truy cập; xem thêm tài liệu từng lớp.
- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) và [`EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): thứ tự enum khai báo.
- [Java SE API — `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): phân biệt iterator và `poll()`.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) và [`CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): tính nhất quán iterator khi có truy cập đồng thời.
- [Java SE API — `Stream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html): encounter order, `forEach`, `forEachOrdered` và `sorted`.

> **Ghi nhớ:** **For-each chỉ duyệt; cấu trúc dữ liệu mới quyết định thứ tự mà chương trình có quyền dựa vào.** Nếu yêu cầu nghiệp vụ cần thứ tự xác định, hãy chọn collection có hợp đồng tương ứng hoặc sắp xếp tường minh trước khi xuất kết quả.
