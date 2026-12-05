# Comparator đảo thứ tự bằng Collections.reverseOrder

## 1. Khi nào cần đảo thứ tự so sánh?

Trong Java, nhiều collection có thể sắp xếp hoặc truy xuất phần tử theo một thứ tự xác định. Ví dụ, danh sách điểm thường được sắp xếp tăng dần, nhưng màn hình xếp hạng lại cần điểm cao đứng trước. Một `TreeSet` có thể cần duyệt khóa từ lớn xuống nhỏ, hoặc `PriorityQueue` cần lấy giá trị lớn nhất trước.

Nếu phần tử đã hỗ trợ thứ tự tự nhiên qua `Comparable`, ta có thể dùng `Collections.reverseOrder()` để tạo comparator theo thứ tự ngược. Nếu đã có comparator nghiệp vụ, `Collections.reverseOrder(comparator)` tạo một comparator đảo ngược thứ tự đó.

Hai overload này được cung cấp từ Java 5 và vẫn hữu ích trong Java hiện đại. Chúng giúp tái sử dụng quy tắc so sánh hiện có, không phải viết lại thuật toán so sánh chỉ để đổi chiều.

Bài thuộc chương **Tiện ích collection** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào cách đảo thứ tự đúng, sự khác biệt với việc đảo vị trí phần tử, tác động lên các collection có thứ tự, quy tắc xử lý giá trị bằng nhau và `null`, cùng những lỗi thường gặp khi thiết kế `Comparator`.

## 2. Hai overload của Collections.reverseOrder

Lớp tiện ích `java.util.Collections` cung cấp hai phương thức chính:

```java
// Đảo thứ tự tự nhiên của các phần tử Comparable.
public static <T extends Comparable<? super T>>
Comparator<T> reverseOrder()

// Đảo thứ tự của comparator đã cung cấp.
public static <T> Comparator<T>
Comparator<T> reverseOrder(Comparator<T> cmp)
```

Cách dùng:

```java
Comparator<Integer> descendingNumbers = Collections.<Integer>reverseOrder();

Comparator<String> descendingNames =
        Collections.reverseOrder(String.CASE_INSENSITIVE_ORDER);
```

Ý nghĩa:

| Phương thức | Đầu vào | Kết quả |
| --- | --- | --- |
| `Collections.reverseOrder()` | Không cần comparator; phần tử phải có thứ tự tự nhiên | Comparator đảo ngược thứ tự tự nhiên |
| `Collections.reverseOrder(cmp)` | Một comparator có sẵn | Comparator đảo ngược kết quả so sánh của `cmp` |

Với một comparator `cmp`, có thể hiểu thứ tự đảo là:

```java
reverse.compare(a, b) == cmp.compare(b, a)
```

Nói cách khác, nếu `cmp` xếp `a` trước `b` thì comparator đảo sẽ xếp `b` trước `a`. Nếu `cmp` cho hai phần tử bằng nhau (trả về `0`), comparator đảo cũng xem chúng bằng nhau.

### 2.1. Đảo thứ tự tự nhiên

Các kiểu như `Integer`, `Long`, `String` và nhiều kiểu thư viện chuẩn đã triển khai `Comparable`. Với các kiểu đó, không cần tự viết comparator tăng dần:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Integer> scores = new ArrayList<Integer>();
scores.add(72);
scores.add(95);
scores.add(81);
scores.add(95);

Collections.sort(scores, Collections.<Integer>reverseOrder());

System.out.println(scores); // [95, 95, 81, 72]
```

`Collections.reverseOrder()` trả về comparator để `Collections.sort` dùng khi sắp xếp. Danh sách `scores` được sắp xếp lại tại chỗ; comparator không tự tạo một danh sách mới.

### 2.2. Đảo một comparator tùy chỉnh

Nếu thứ tự phụ thuộc quy tắc nghiệp vụ, hãy định nghĩa comparator thuận trước rồi đảo nó:

```java
import java.util.Comparator;

class Ticket {
    final int priority;
    final String code;

    Ticket(int priority, String code) {
        this.priority = priority;
        this.code = code;
    }
}

Comparator<Ticket> byPriorityAscending =
        new Comparator<Ticket>() {
    @Override
    public int compare(Ticket a, Ticket b) {
        if (a.priority < b.priority) return -1;
        if (a.priority > b.priority) return 1;
        return a.code.compareTo(b.code);
    }
};

Comparator<Ticket> byPriorityDescending =
        Collections.reverseOrder(byPriorityAscending);
```

Trong ví dụ, comparator thuận xếp ưu tiên nhỏ trước; comparator đảo xếp ưu tiên lớn trước. Quy tắc so sánh mã ticket cũng bị đảo vì toàn bộ comparator được đảo.

Nếu muốn ưu tiên lớn trước nhưng mã ticket vẫn tăng dần, cần thiết kế comparator theo đúng yêu cầu thứ tự, ví dụ:

```java
Comparator<Ticket> byPriorityDescendingThenCodeAscending =
        new Comparator<Ticket>() {
    @Override
    public int compare(Ticket a, Ticket b) {
        if (a.priority > b.priority) return -1;
        if (a.priority < b.priority) return 1;
        return a.code.compareTo(b.code);
    }
};
```

Đừng giả định đảo comparator nhiều tiêu chí chỉ đảo tiêu chí đầu tiên. `Collections.reverseOrder(comparator)` đảo **toàn bộ quan hệ thứ tự** mà comparator đó mô tả.

## 3. Dùng reverseOrder để sắp xếp List

`Collections.sort(list, comparator)` sắp xếp danh sách theo comparator. Có thể dùng overload không cần viết comparator mới:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Minh");
names.add("Binh");

Collections.sort(names, Collections.<String>reverseOrder());

System.out.println(names); // [Minh, Binh, An]
```

Ở đây `String.compareTo` xác định thứ tự từ điển tự nhiên; comparator đảo đưa chuỗi lớn hơn theo thứ tự từ điển lên trước. Đây là thứ tự theo mã Unicode của `String`, không phải quy tắc ngôn ngữ tự nhiên hoặc thứ tự chữ cái theo locale.

### 3.1. Dùng với List.sort trong Java hiện đại

Từ Java 8, `List` có phương thức `sort`:

```java
names.sort(Collections.reverseOrder());
```

Cách viết này vẫn dùng cùng comparator. Nếu cần giữ mã tương thích với Java 5, dùng `Collections.sort(list, comparator)`; không cần thay API cũ đang hoạt động chỉ vì có cú pháp mới hơn.

### 3.2. Sắp xếp ổn định khi comparator xem hai phần tử bằng nhau

`Collections.sort` là thuật toán sắp xếp **ổn định** (*stable*): các phần tử mà comparator xem là bằng nhau sẽ giữ thứ tự tương đối ban đầu.

Ví dụ, nếu comparator chỉ so sánh điểm, hai học viên có cùng điểm được xem là bằng nhau theo comparator. Khi sắp xếp ổn định, thứ tự tương đối ban đầu của hai học viên đó được giữ lại.

Đảo comparator không làm thay đổi điều kiện bằng nhau:

```java
int result = comparator.compare(a, b);
int reversed = Collections.reverseOrder(comparator).compare(a, b);

// Nếu result == 0 thì reversed cũng == 0.
```

Nếu cần thứ tự xác định cho các phần tử cùng điểm, hãy thêm tiêu chí phụ như mã định danh. Nếu không, sort ổn định giữ thứ tự đầu vào, còn các cấu trúc như `PriorityQueue` không cam kết FIFO khi comparator trả `0`.

## 4. Phân biệt Collections.reverseOrder và Collections.reverse

Hai tên phương thức gần nhau nhưng giải quyết **hai việc hoàn toàn khác**:

| Phương thức | Làm gì? | Có thay đổi collection ngay không? |
| --- | --- | --- |
| `Collections.reverseOrder()` | Tạo comparator đảo thứ tự tự nhiên | Không |
| `Collections.reverseOrder(cmp)` | Tạo comparator đảo thứ tự của `cmp` | Không |
| `Collections.reverse(list)` | Đảo vị trí các phần tử hiện có trong một List | Có, thay đổi danh sách tại chỗ |

Ví dụ:

```java
List<Integer> values = new ArrayList<Integer>();
values.add(3);
values.add(1);
values.add(2);

Collections.reverse(values);
System.out.println(values); // [2, 1, 3]
```

`Collections.reverse(values)` không sắp xếp tăng hay giảm. Nó chỉ hoán đổi phần tử ở hai đầu, rồi tiếp tục vào trong. Với đầu vào `[3, 1, 2]`, kết quả là `[2, 1, 3]`; đây không phải danh sách giảm dần.

Nếu mục tiêu là sắp xếp giảm dần:

```java
Collections.sort(values, Collections.<Integer>reverseOrder());
System.out.println(values); // [3, 2, 1]
```

Một cách khác trong Java hiện đại là sắp xếp tăng dần rồi gọi `Collections.reverse`, nhưng thường nên biểu đạt trực tiếp thứ tự mong muốn bằng comparator. Dùng comparator cũng cho phép tái sử dụng cùng quy tắc trong `TreeSet`, `TreeMap` hoặc `PriorityQueue`.

## 5. Dùng comparator đảo trong TreeSet và TreeMap

Các collection có thứ tự như `TreeSet` và `TreeMap` nhận comparator trong constructor. Vì vậy có thể duy trì thứ tự giảm dần ngay khi thêm phần tử, không cần sắp xếp lại sau mỗi lần cập nhật.

### 5.1. TreeSet

```java
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

Set<Integer> descending = new TreeSet<Integer>(
        Collections.<Integer>reverseOrder());

descending.add(10);
descending.add(30);
descending.add(20);

System.out.println(descending); // [30, 20, 10]
```

`TreeSet` duy trì các phần tử theo comparator. Duyệt từ đầu đến cuối cho kết quả theo thứ tự giảm dần vì comparator được đảo.

### 5.2. TreeMap

```java
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

Map<String, Integer> counts = new TreeMap<String, Integer>(
        Collections.<String>reverseOrder());

counts.put("alpha", 1);
counts.put("gamma", 3);
counts.put("beta", 2);

System.out.println(counts.keySet()); // [gamma, beta, alpha]
```

Các khóa được duyệt theo comparator giảm dần. Giá trị map không bị đảo; chỉ **thứ tự khóa** thay đổi.

### 5.3. Comparator còn quyết định tính duy nhất của TreeSet/TreeMap

Với `TreeSet` và `TreeMap`, hai phần tử/khóa được xem là cùng vị trí nếu comparator trả `0`. Điều này có nghĩa comparator không chỉ quyết định thứ tự, mà còn ảnh hưởng việc một phần tử hoặc khóa mới có được thêm vào hay thay thế giá trị tại khóa hiện có hay không.

Ví dụ, comparator chỉ so sánh độ dài chuỗi:

```java
Comparator<String> byLength =
        new Comparator<String>() {
    @Override
    public int compare(String a, String b) {
        if (a.length() < b.length()) return -1;
        if (a.length() > b.length()) return 1;
        return 0;
    }
};

Set<String> words = new TreeSet<String>(byLength);
words.add("cat");
words.add("dog");

System.out.println(words.size()); // 1
```

`"cat"` và `"dog"` khác nhau theo `equals` nhưng comparator trả `0` vì cùng độ dài. Do đó `TreeSet` chỉ giữ một phần tử theo quan hệ thứ tự này. Đảo comparator bằng `Collections.reverseOrder(byLength)` vẫn trả `0` cho cặp đó, nên không làm thay đổi quy tắc duy nhất.

Khi dùng comparator cho sorted set/map, nên bảo đảm thứ tự nhất quán với `equals` nếu muốn hành vi phù hợp với hợp đồng chung của `Set`/`Map`. Nếu chủ đích dùng tiêu chí tương đương khác `equals`, hãy hiểu rõ tác động và ghi rõ trong API.

## 6. Dùng reverseOrder với PriorityQueue

`PriorityQueue` dùng comparator để xác định phần tử đứng đầu heap. Theo hợp đồng, phần tử đầu là phần tử **nhỏ nhất theo thứ tự của queue**. Vì vậy, đảo comparator tự nhiên sẽ đưa phần tử lớn nhất theo thứ tự tự nhiên lên đầu:

```java
import java.util.Collections;
import java.util.PriorityQueue;

PriorityQueue<Integer> maxFirst =
        new PriorityQueue<Integer>(11, Collections.<Integer>reverseOrder());

maxFirst.offer(10);
maxFirst.offer(30);
maxFirst.offer(20);

System.out.println(maxFirst.peek()); // 30
System.out.println(maxFirst.poll()); // 30
System.out.println(maxFirst.poll()); // 20
System.out.println(maxFirst.poll()); // 10
```

Đây là cách thường dùng để mô phỏng **max-heap** từ `PriorityQueue`, vốn mặc định lấy phần tử nhỏ nhất trước.

Cần nhớ:

- `peek` và `poll` làm việc theo đầu heap.
- Iterator của `PriorityQueue` **không đảm bảo duyệt theo thứ tự ưu tiên**.
- Nếu cần lấy toàn bộ theo thứ tự, lặp `poll` trên queue bản sao hoặc sao chép sang danh sách rồi sort bằng comparator.
- Comparator phải nhất quán và không phụ thuộc trạng thái mutable thay đổi khi phần tử còn nằm trong heap.

`Collections.reverseOrder()` chỉ đổi hướng so sánh. Nó không biến `PriorityQueue` thành cấu trúc thread-safe và không tạo một API sắp xếp toàn bộ iterator.

## 7. Đảo comparator nhiều tiêu chí đúng cách

Một comparator có thể kết hợp nhiều tiêu chí. Khi đảo cả comparator, tất cả tiêu chí đều bị đảo. Điều này đôi khi không khớp yêu cầu nghiệp vụ.

Giả sử muốn sắp xếp nhân viên theo:

1. Điểm đánh giá giảm dần.
2. Tên tăng dần nếu điểm bằng nhau.

Có thể viết comparator theo thứ tự mong muốn ngay từ đầu:

```java
class Employee {
    final int rating;
    final String name;

    Employee(int rating, String name) {
        this.rating = rating;
        this.name = name;
    }
}

Comparator<Employee> byRatingDescThenNameAsc =
        new Comparator<Employee>() {
    @Override
    public int compare(Employee a, Employee b) {
        if (a.rating > b.rating) return -1;
        if (a.rating < b.rating) return 1;
        return a.name.compareTo(b.name);
    }
};
```

Từ Java 8, có thể dùng comparator kết hợp:

```java
Comparator<Employee> order =
        Comparator.comparingInt((Employee e) -> e.rating)
                  .reversed()
                  .thenComparing(e -> e.name);
```

Điểm quan trọng: `reversed()` được gọi **trước** `thenComparing`, nên chỉ tiêu chí rating bị đảo; tiêu chí name vẫn tăng dần.

Nếu viết:

```java
Comparator<Employee> order =
        Comparator.comparingInt((Employee e) -> e.rating)
                  .thenComparing(e -> e.name)
                  .reversed();
```

thì toàn bộ thứ tự kết hợp bị đảo: rating giảm dần **và** name giảm dần khi rating bằng nhau.

`Collections.reverseOrder(order)` cũng đảo toàn bộ comparator `order`. Hãy xác định rõ muốn đảo **một tiêu chí** hay **toàn bộ thứ tự** trước khi chọn cách viết.

Đối với mã cần tương thích Java 5, viết comparator tường minh như ví dụ đầu tiên. Các API `Comparator.comparingInt`, `thenComparing` và `reversed()` là lựa chọn hiện đại từ Java 8, vẫn được hỗ trợ trong Java ngày nay.

## 8. Null và comparator đảo thứ tự

`Collections.reverseOrder()` đảo thứ tự tự nhiên của các phần tử `Comparable`. Thứ tự tự nhiên thông thường không được định nghĩa cho `null`, nên không nên truyền phần tử null rồi kỳ vọng comparator tự quyết định vị trí. Với các kiểu như `String` và `Integer`, phép so sánh với null thường dẫn đến `NullPointerException`.

Nếu nghiệp vụ cho phép null, hãy định nghĩa rõ null đứng đầu hay cuối. Từ Java 8, có thể dùng `Comparator.nullsFirst` hoặc `Comparator.nullsLast` rồi đảo comparator:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add(null);
names.add("Binh");

Comparator<String> nullFirstAscending =
        Comparator.nullsFirst(Comparator.naturalOrder());

names.sort(Collections.reverseOrder(nullFirstAscending));

System.out.println(names); // [Binh, An, null]
```

Ban đầu `nullsFirst` đặt null trước các chuỗi; đảo toàn bộ comparator làm null xuống cuối và chuỗi theo thứ tự giảm dần.

Nếu cần tương thích Java 5, có thể tự viết comparator xử lý null:

```java
Comparator<String> nullLastDescending =
        new Comparator<String>() {
    @Override
    public int compare(String a, String b) {
        if (a == b) return 0;
        if (a == null) return 1;  // null ở cuối.
        if (b == null) return -1;
        return b.compareTo(a);   // Đảo thứ tự tự nhiên.
    }
};
```

Chính sách null phải nhất quán trên mọi lần so sánh. Không trộn một comparator chấp nhận null với một comparator khác không chấp nhận null trong cùng cấu trúc có thứ tự.

## 9. Hợp đồng Comparator vẫn phải được tuân thủ

`Collections.reverseOrder(cmp)` không sửa một comparator vốn sai. Nó chỉ đảo chiều thứ tự mà comparator cung cấp.

Một comparator phải đáp ứng các tính chất quan trọng:

- **Phản đối xứng về dấu:** dấu của `compare(a, b)` phải đối lập với dấu của `compare(b, a)`.
- **Bắc cầu:** nếu `a` đứng trước `b` và `b` đứng trước `c` thì `a` phải đứng trước `c`.
- **Tính nhất quán khi bằng nhau:** nếu `compare(a, b) == 0` thì việc so sánh `a` và `c` phải có dấu tương thích với việc so sánh `b` và `c`.
- Comparator không nên thay đổi kết quả bất thường giữa các lần gọi trên cùng trạng thái dữ liệu.

Ví dụ sai thường gặp là trừ trực tiếp hai số nguyên:

```java
Comparator<Integer> unsafe =
        new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a - b; // Có thể tràn số.
    }
};
```

Khi giá trị lớn và nhỏ cách xa nhau, phép trừ có thể tràn số và làm sai dấu so sánh. Khi đó, đảo comparator cũng không thể khôi phục thứ tự đúng.

Dùng phương pháp so sánh an toàn:

```java
Comparator<Integer> ascending =
        new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a.compareTo(b);
    }
};

Comparator<Integer> descending = Collections.reverseOrder(ascending);
```

Trong Java 7 trở lên có thể dùng `Integer.compare(a, b)`; từ Java 8 có thể dùng các factory/composition API của `Comparator`.

### 9.1. Không thay đổi khóa so sánh khi đang ở collection có thứ tự

Nếu comparator dựa trên một trường mutable và trường đó thay đổi trong lúc phần tử còn nằm trong `TreeSet`, `TreeMap` hoặc `PriorityQueue`, cấu trúc nội bộ có thể không còn phù hợp với thứ tự mới. Việc đảo comparator không giải quyết vấn đề này.

Thiết kế an toàn hơn là dùng khóa so sánh bất biến, hoặc loại phần tử ra khỏi cấu trúc rồi thêm lại sau khi thay đổi dữ liệu theo một quy trình được kiểm soát.

### 9.2. Không dùng comparator để thay đổi dữ liệu

Comparator chỉ nên **so sánh**. Không sửa phần tử, ghi dữ liệu nghiệp vụ hoặc thực hiện I/O trong `compare`. Một lần sắp xếp có thể gọi comparator rất nhiều lần và theo thứ tự không nên được ứng dụng giả định. Comparator có tác dụng phụ có thể làm kết quả khó dự đoán và phá hợp đồng.

## 10. Hiệu năng và khả năng tái sử dụng

`Collections.reverseOrder(cmp)` tạo một comparator đảo thứ tự dựa trên comparator đã cho. Nên tái sử dụng comparator nếu ứng dụng thường xuyên dùng cùng một quy tắc, thay vì tạo nhiều comparator tương đương ở các điểm gọi khác nhau.

Ví dụ:

```java
private static final Comparator<Integer> DESCENDING_INTEGERS =
        Collections.<Integer>reverseOrder();

// Nhiều nơi có thể dùng chung:
Collections.sort(firstScores, DESCENDING_INTEGERS);
Collections.sort(secondScores, DESCENDING_INTEGERS);
```

Không cần cache comparator một cách phức tạp nếu việc tạo comparator không nằm trên đường nóng; điều quan trọng hơn là quy tắc so sánh rõ ràng, nhất quán và không phụ thuộc trạng thái thay đổi.

Chi phí chính của sắp xếp vẫn đến từ thuật toán sắp xếp và số lần gọi comparator. `reverseOrder` không làm dữ liệu được sắp xếp sẵn; nó chỉ cung cấp quy tắc so sánh để collection sử dụng.

## 11. Ví dụ tổng hợp chạy được

Ví dụ sau dùng cú pháp tương thích Java 5 cho phần comparator, sau đó minh họa sort, TreeSet và PriorityQueue. Lưu thành `ReverseOrderDemo.java`:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeSet;

public class ReverseOrderDemo {
    static final class Task {
        final int priority;
        final String name;

        Task(int priority, String name) {
            this.priority = priority;
            this.name = name;
        }

        @Override
        public String toString() {
            return name + "(p" + priority + ")";
        }
    }

    static final Comparator<Task> BY_PRIORITY_ASC =
            new Comparator<Task>() {
        @Override
        public int compare(Task a, Task b) {
            if (a.priority < b.priority) return -1;
            if (a.priority > b.priority) return 1;
            return a.name.compareTo(b.name);
        }
    };

    public static void main(String[] args) {
        List<Integer> scores = new ArrayList<Integer>();
        scores.add(72);
        scores.add(95);
        scores.add(81);

        Collections.sort(scores, Collections.<Integer>reverseOrder());
        System.out.println("scores=" + scores);

        Comparator<Task> byPriorityDesc =
                Collections.reverseOrder(BY_PRIORITY_ASC);

        Set<Task> orderedTasks = new TreeSet<Task>(byPriorityDesc);
        orderedTasks.add(new Task(1, "email"));
        orderedTasks.add(new Task(3, "payment"));
        orderedTasks.add(new Task(2, "report"));
        System.out.println("treeSet=" + orderedTasks);

        PriorityQueue<Integer> maxFirst =
                new PriorityQueue<Integer>(11, Collections.<Integer>reverseOrder());
        maxFirst.offer(10);
        maxFirst.offer(30);
        maxFirst.offer(20);

        System.out.print("priorityQueue=");
        while (!maxFirst.isEmpty()) {
            System.out.print(maxFirst.poll());
            if (!maxFirst.isEmpty()) {
                System.out.print(",");
            }
        }
        System.out.println();
    }
}
```

Biên dịch và chạy:

```bash
javac ReverseOrderDemo.java
java ReverseOrderDemo
```

Kết quả:

```text
scores=[95, 81, 72]
treeSet=[payment(p3), report(p2), email(p1)]
priorityQueue=30,20,10
```

Phân tích:

1. Danh sách số nguyên dùng `Collections.reverseOrder()` để đảo thứ tự tự nhiên.
2. `TreeSet` dùng comparator nghiệp vụ đã đảo, nên ưu tiên 3 đứng trước ưu tiên 2 và 1.
3. `PriorityQueue` lấy phần tử lớn nhất trước vì comparator của queue đã đảo thứ tự tự nhiên.
4. Comparator của `TreeSet` so sánh cả priority và name; hai task chỉ bị xem là bằng nhau khi cả hai tiêu chí đều bằng nhau theo comparator.
5. `PriorityQueue` không cung cấp iterator có thứ tự ưu tiên; ví dụ dùng `poll()` để lấy lần lượt các phần tử theo đầu heap.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Dùng `Collections.reverse(list)` để sắp xếp giảm dần | Chỉ đảo vị trí hiện có, không so sánh giá trị | Dùng `Collections.sort(list, Collections.reverseOrder())` |
| Gọi `Collections.reverseOrder()` với phần tử không `Comparable` | Không có thứ tự tự nhiên để đảo | Truyền comparator phù hợp bằng overload nhận `cmp` |
| Nghĩ reverseOrder chỉ đảo tiêu chí đầu | Nó đảo toàn bộ comparator được cung cấp | Tạo comparator nhiều tiêu chí theo đúng hướng từng tiêu chí |
| Nghĩ comparator đảo sẽ tự xử lý null | Thứ tự tự nhiên không định nghĩa null | Dùng comparator có chính sách null rõ ràng |
| Nghĩ phần tử cùng comparator sẽ giữ FIFO trong PriorityQueue | Queue không bảo đảm FIFO khi comparator trả 0 | Thêm tie-breaker nếu cần thứ tự xác định |
| Dùng comparator trừ số nguyên | Có thể tràn số | Dùng `compareTo` hoặc phép so sánh không tràn |
| Thay đổi trường dùng để so sánh khi phần tử ở TreeSet/TreeMap/PriorityQueue | Cấu trúc đã sắp xếp không tự tổ chức lại | Dùng khóa bất biến hoặc xóa rồi thêm lại |
| Cho rằng reverseOrder sửa comparator sai hợp đồng | Nó chỉ đảo dấu/chiều thứ tự | Sửa comparator gốc trước |
| Dùng iterator của PriorityQueue để mong thứ tự giảm dần | Iterator không đảm bảo thứ tự ưu tiên | Dùng `poll` hoặc snapshot rồi sort |

## 13. Bài tập tự kiểm tra

Cho danh sách và comparator:

```java
List<Integer> values = new ArrayList<Integer>();
values.add(4);
values.add(1);
values.add(7);
values.add(2);

Comparator<Integer> ascending = new Comparator<Integer>() {
    @Override
    public int compare(Integer a, Integer b) {
        return a.compareTo(b);
    }
};
```

Hãy dự đoán kết quả trước khi xem đáp án:

1. Sau `Collections.sort(values, Collections.reverseOrder())`, danh sách có thứ tự nào?
2. Nếu tiếp tục gọi `Collections.reverse(values)`, danh sách có thứ tự nào?
3. `Collections.reverseOrder(ascending)` khác gì với `Collections.reverse(values)`?
4. Nếu dùng `new TreeSet<Integer>(Collections.reverseOrder())`, phần tử nào được duyệt đầu tiên?
5. Nếu dùng `new PriorityQueue<Integer>(11, Collections.reverseOrder())`, `peek()` trả về phần tử nào?
6. Nếu comparator nghiệp vụ so sánh hai task chỉ theo priority, hai task cùng priority có được đảm bảo FIFO trong `PriorityQueue` không?
7. Nếu comparator kết hợp priority giảm dần và tên tăng dần rồi gọi `Collections.reverseOrder(comparator)`, hướng của tên khi cùng priority sẽ thay đổi ra sao?

**Đáp án:**

1. `[7, 4, 2, 1]`.
2. `[1, 2, 4, 7]` vì `Collections.reverse` đảo vị trí hiện tại.
3. `reverseOrder(ascending)` tạo comparator mới, không sửa collection; `Collections.reverse(values)` sửa thứ tự phần tử của danh sách ngay lập tức.
4. `7` vì TreeSet duyệt theo comparator giảm dần.
5. `7` vì đầu PriorityQueue là phần tử nhỏ nhất theo comparator đảo, tương ứng giá trị tự nhiên lớn nhất.
6. Không. Cần tie-breaker như sequence hoặc mã duy nhất nếu muốn thứ tự xác định.
7. Cả priority và tên đều bị đảo: priority tăng dần và tên giảm dần trong nhóm cùng priority.

## 14. Tài liệu tham khảo

- [Java SE API — Collections.reverseOrder()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#reverseOrder()): đảo thứ tự tự nhiên của phần tử.
- [Java SE API — Collections.reverseOrder(Comparator)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#reverseOrder(java.util.Comparator)): đảo thứ tự do comparator cung cấp.
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): hợp đồng comparator, composition và `reversed()`.
- [Java SE API — Collections.sort](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#sort(java.util.List,java.util.Comparator)): sắp xếp danh sách theo comparator và tính ổn định.
- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): thứ tự đầu heap và giới hạn iterator.
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html) và [TreeMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeMap.html): collection duy trì thứ tự theo comparator.

**Ghi nhớ:** `Collections.reverseOrder()` đảo thứ tự tự nhiên; `Collections.reverseOrder(cmp)` đảo toàn bộ comparator đã có. Hai phương thức chỉ tạo **quy tắc so sánh**, không đảo danh sách tại chỗ như `Collections.reverse(list)`. Hãy kiểm soát null, tie-breaker, tính nhất quán của comparator và hiểu rằng TreeSet/TreeMap dùng kết quả so sánh `0` để xác định phần tử hoặc khóa tương đương.
