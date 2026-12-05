# Thứ tự tự nhiên và Comparator tùy chỉnh

## 1. PriorityQueue lấy phần tử nào ra trước?

`Queue` là giao diện mô tả cấu trúc nhận và lấy phần tử ở một đầu hàng đợi. Tuy nhiên, **không phải mọi `Queue` đều tuân theo FIFO** (*first in, first out*). `PriorityQueue<E>` trong Java chọn **phần tử nhỏ nhất theo quan hệ thứ tự đang được cấu hình** làm phần tử đầu (*head*).

Quan hệ thứ tự đó có thể được xác định theo hai cách:

1. **Thứ tự tự nhiên** (*natural ordering*), do chính kiểu phần tử định nghĩa thông qua `Comparable<E>`.
2. **Thứ tự tùy chỉnh**, do một đối tượng `Comparator<? super E>` cung cấp khi khởi tạo hàng đợi.

`PriorityQueue` có từ Java 5 và vẫn hữu ích trong Java hiện đại, ví dụ để xử lý yêu cầu theo độ ưu tiên, lập danh sách những công việc có điểm số tốt nhất, hoặc chọn sự kiện có thời hạn sớm nhất. Bài học tập trung vào **cách thiết kế thứ tự**, không nhầm nó với hàng đợi FIFO hay bộ lập lịch thời gian thực.

Mục tiêu sau bài:

- Giải thích rõ quan hệ giữa `Comparable`, `Comparator` và phần tử đầu của `PriorityQueue`.
- Tạo hàng đợi theo thứ tự tăng dần, giảm dần hoặc nhiều tiêu chí.
- Dùng `Comparator.comparingInt`, `reversed` và `thenComparing` để xây dựng thứ tự rõ ràng, tránh phép trừ gây tràn số.
- Dự đoán chính xác kết quả của `peek()` và `poll()`, kể cả khi có nhiều phần tử cùng mức ưu tiên.
- Tránh các lỗi về tính nhất quán của comparator, khóa ưu tiên mutable, duyệt heap và truy cập nhiều luồng.

## 2. Phân biệt Queue FIFO và PriorityQueue

Giả sử lần lượt thêm các số `30`, `5` và `20`:

| Cấu trúc | Quy tắc lấy ra | Thứ tự nhận được |
| --- | --- | --- |
| `ArrayDeque<Integer>` dùng như queue | Thứ tự thêm vào (FIFO) | `30, 5, 20` |
| `PriorityQueue<Integer>` mặc định | Số nhỏ nhất trước | `5, 20, 30` |
| `PriorityQueue<Integer>` với `Comparator.reverseOrder()` | Số lớn nhất trước | `30, 20, 5` |

Minh họa:

```text
Đưa vào theo thứ tự:       30      5      20

ArrayDeque (FIFO):          30  ->  5  ->  20
PriorityQueue tự nhiên:     5   -> 20  ->  30
PriorityQueue đảo ngược:   30   -> 20  ->   5
```

`PriorityQueue` được triển khai bằng **priority heap** (*binary heap*). Nó duy trì đủ thông tin để chọn phần tử đầu theo ưu tiên, **không sắp xếp toàn bộ phần tử thành một danh sách có thứ tự để duyệt trực tiếp**.

Điểm cần ghi nhớ: `peek()` và `poll()` làm việc với *head* theo comparator. Ngược lại, iterator và `toArray()` **không cam kết** trả phần tử theo thứ tự ưu tiên.

## 3. Thứ tự tự nhiên với Comparable

Một kiểu có **thứ tự tự nhiên** khi nó có thể được so sánh thông qua `Comparable`. Ví dụ, `Integer` so sánh theo giá trị số; `String` sử dụng thứ tự từ điển dựa trên giá trị ký tự Unicode (không phải quy tắc sắp xếp ngôn ngữ tự nhiên tùy địa phương).

### 3.1. Tạo PriorityQueue mặc định

Ví dụ sau là một chương trình độc lập, lưu tại `NaturalOrderDemo.java`:

```java
import java.util.PriorityQueue;

public class NaturalOrderDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> numbers = new PriorityQueue<>();

        numbers.offer(30);
        numbers.offer(5);
        numbers.offer(20);
        numbers.offer(5);

        System.out.println(numbers.peek()); // 5, chưa lấy khỏi queue

        while (!numbers.isEmpty()) {
            System.out.println(numbers.poll());
        }
    }
}
```

Kết quả:

```text
5
5
5
20
30
```

Dòng `peek()` đầu tiên in `5`, rồi vòng lặp `poll()` tiếp tục in `5, 5, 20, 30` vì `peek()` **không xóa** phần tử. Hàng đợi chấp nhận các phần tử trùng nhau; nó không tự loại bỏ bản sao như `Set`.

Nếu tạo `new PriorityQueue<>()` mà không truyền comparator, các phần tử cần **có khả năng so sánh lẫn nhau** theo thứ tự tự nhiên. Nếu đưa các đối tượng không tương thích vào hàng đợi, `ClassCastException` có thể xuất hiện khi cấu trúc phải thực hiện phép so sánh.

### 3.2. Kiểu nghiệp vụ định nghĩa thứ tự tự nhiên

Một lớp tự định nghĩa có thể cài đặt `Comparable<Job>`:

```java
final class Job implements Comparable<Job> {
    private final String id;
    private final int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public int compareTo(Job other) {
        // Số nhỏ hơn có ưu tiên xử lý cao hơn.
        int byPriority = Integer.compare(priority, other.priority);
        return byPriority != 0 ? byPriority : id.compareTo(other.id);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }
}
```

Sử dụng:

```java
PriorityQueue<Job> queue = new PriorityQueue<>();
queue.offer(new Job("B", 2));
queue.offer(new Job("A", 1));
queue.offer(new Job("C", 1));

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
// A:1
// C:1
// B:2
```

Ở đây thứ tự tự nhiên được thiết kế là **ưu tiên theo số tăng dần, rồi theo ID tăng dần**. `compareTo` trả một số âm khi đối tượng đứng trước, số 0 khi ngang nhau theo quan hệ so sánh, số dương khi đứng sau.

Lưu ý: `compareTo` chỉ quy định thứ tự. Nếu lớp này được dùng thêm trong các collection có yêu cầu liên quan đến equality, cần xem xét mối quan hệ giữa `compareTo`, `equals` và `hashCode`. Không mặc định rằng hai đối tượng so sánh bằng 0 cũng phải bằng nhau theo `equals`.

## 4. Comparator tùy chỉnh: không cần sửa lớp dữ liệu

`Comparable` phù hợp khi một kiểu có **một thứ tự mặc định rõ ràng và ổn định**. Trong thực tế, cùng một kiểu dữ liệu có thể được xếp theo nhiều tiêu chí: công việc có mức độ nghiêm trọng cao nhất, hạn xử lý sớm nhất, hoặc thời gian tiếp nhận lâu nhất.

`Comparator<E>` tách quan hệ so sánh ra khỏi kiểu đối tượng:

```java
Comparator<Integer> descending = Comparator.reverseOrder();
PriorityQueue<Integer> largestFirst = new PriorityQueue<>(descending);

largestFirst.offer(10);
largestFirst.offer(50);
largestFirst.offer(20);

System.out.println(largestFirst.poll()); // 50
System.out.println(largestFirst.poll()); // 20
System.out.println(largestFirst.poll()); // 10
```

`Comparator.reverseOrder()` đảo ngược thứ tự tự nhiên của `Integer`, nên phần tử đầu của heap là số lớn nhất theo thứ tự số học thông thường. Vẫn có quy tắc thống nhất: **head luôn là phần tử nhỏ nhất theo comparator đã cấu hình**.

### 4.1. Comparator cho số nguyên: tránh phép trừ

Một comparator viết theo kiểu sau không an toàn:

```java
// KHÔNG NÊN:
// (left, right) -> left - right
```

Khi `left` và `right` có độ lớn chênh lệch đủ lớn, phép trừ `int` có thể **tràn số**, làm dấu kết quả sai và gây vi phạm hợp đồng comparator.

Cách viết đúng:

```java
Comparator<Integer> ascending = Integer::compare;
Comparator<Integer> descending = (a, b) -> Integer.compare(b, a);

PriorityQueue<Integer> minFirst = new PriorityQueue<>(ascending);
PriorityQueue<Integer> maxFirst = new PriorityQueue<>(descending);
```

Hoặc dùng `Comparator.naturalOrder()` và `Comparator.reverseOrder()` khi kiểu phần tử có thứ tự tự nhiên.

## 5. Ví dụ ứng dụng hoàn chỉnh: ưu tiên xử lý sự cố

Giả sử một hệ thống có các sự cố cần xử lý theo chính sách:

1. **Severity càng lớn thì xử lý càng sớm**.
2. Nếu severity bằng nhau, **sequence tiếp nhận nhỏ hơn thì xử lý trước**.
3. Nếu cả severity và sequence bằng nhau, dùng **ID tăng dần** làm tiêu chí tiếp theo để bảo đảm kết quả có thể dự đoán với dữ liệu thử nghiệm.

Đây là một ví dụ về `Comparator` nhiều tiêu chí. Tạo tệp `IncidentPriorityDemo.java`, sử dụng `record` (Java 16+) cho dữ liệu bất biến và các API comparator hiện đại (các phương thức fluent này có từ Java 8). Cơ chế `PriorityQueue` vẫn là nền tảng có từ Java 5.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class IncidentPriorityDemo {
    record Incident(String id, int severity, long arrivalSequence) {
    }

    private static final Comparator<Incident> ORDER =
            Comparator.comparingInt(Incident::severity)
                      .reversed()
                      .thenComparingLong(Incident::arrivalSequence)
                      .thenComparing(Incident::id);

    public static void main(String[] args) {
        PriorityQueue<Incident> pending = new PriorityQueue<>(ORDER);

        pending.offer(new Incident("INC-A", 2, 1));
        pending.offer(new Incident("INC-B", 5, 3));
        pending.offer(new Incident("INC-C", 5, 2));
        pending.offer(new Incident("INC-D", 2, 4));

        System.out.println("Next: " + pending.peek().id()); // INC-C

        while (!pending.isEmpty()) {
            Incident current = pending.poll();
            System.out.println(
                    current.id() + " severity=" + current.severity());
        }
    }
}
```

Kết quả:

```text
Next: INC-C
INC-C severity=5
INC-B severity=5
INC-A severity=2
INC-D severity=2
```

Giải thích comparator từng lớp:

| Tiêu chí | Cú pháp | Ý nghĩa |
| --- | --- | --- |
| Severity | `Comparator.comparingInt(Incident::severity).reversed()` | Đảo thứ tự tăng dần để severity **lớn hơn** đứng trước |
| Thứ tự tiếp nhận | `thenComparingLong(Incident::arrivalSequence)` | Severity bằng nhau thì sequence **nhỏ hơn** đứng trước |
| ID | `thenComparing(Incident::id)` | Hai tiêu chí trước bằng nhau thì ID theo thứ tự tự nhiên |

Trong ví dụ, `INC-C` và `INC-B` đều có severity 5, nhưng sequence của `INC-C` là 2 nên nó được lấy ra trước `INC-B` có sequence 3.

Nếu phải chạy ví dụ trên Java 8–15, hãy thay `record Incident(...)` bằng một lớp bất biến `final class Incident` với các trường `final`, constructor và phương thức getter. `PriorityQueue` và cách tổ chức comparator vẫn giữ nguyên.

### 5.1. Vị trí gọi reversed() ảnh hưởng kết quả

Đoạn này **chỉ đảo severity** rồi mới thêm các tiêu chí phụ:

```java
Comparator<Incident> correct =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

Còn nếu đảo sau khi đã kết hợp hai tiêu chí:

```java
Comparator<Incident> different =
        Comparator.comparingInt(Incident::severity)
                  .thenComparingLong(Incident::arrivalSequence)
                  .reversed();
```

thì **toàn bộ quan hệ thứ tự** bị đảo: severity lớn trước **và** sequence lớn trước khi severity bằng nhau. Đây không phải chính sách FIFO trong cùng mức ưu tiên. Khi soạn comparator phức tạp, hãy viết rõ ý nghĩa từng tiêu chí và kiểm tra ít nhất một trường hợp bằng nhau ở tiêu chí chính.

## 6. Đồng hạng ưu tiên và tính ổn định

Nếu comparator chỉ so sánh severity:

```java
Comparator<Incident> onlySeverity =
        Comparator.comparingInt(Incident::severity).reversed();
```

thì hai sự cố có severity giống nhau được so sánh bằng **0**. `PriorityQueue` **không bảo đảm FIFO hoặc thứ tự ổn định** giữa những phần tử đồng hạng đó. Nó có thể lấy bất kỳ phần tử nào trong nhóm cùng mức ưu tiên trước.

```text
So sánh theo severity:
INC-B (5) và INC-C (5) => compare(...) == 0
=> Không có cam kết B hay C được poll trước.

Thêm arrivalSequence:
INC-C (5, 2) < INC-B (5, 3) theo comparator đã cấu hình
=> INC-C được poll trước INC-B.
```

Nếu nghiệp vụ yêu cầu **FIFO trong từng mức ưu tiên**, nên thêm một sequence đơn điệu và bất biến ở thời điểm tiếp nhận. Dùng `thenComparingLong` để làm tiêu chí phụ. Đừng tin rằng thứ tự `offer()` tự cung cấp điều đó.

Nếu sequence có thể trùng, comparator cần một tiêu chí kết thúc khác để có thứ tự xác định, ví dụ ID duy nhất. **Comparator tạo thứ tự xác định không đồng nghĩa tự sinh ID hoặc sequence duy nhất**; việc cấp ID, cấp sequence và chính sách trùng phải do ứng dụng xử lý.

Một hệ thống xử lý nhiều luồng cần cấp sequence bằng cơ chế thread-safe, ví dụ `AtomicLong.getAndIncrement()`, nếu chính sách yêu cầu thứ tự tiếp nhận thống nhất. Tuy vậy, bản thân `PriorityQueue` vẫn **không thread-safe** chỉ vì sequence được cấp an toàn.

## 7. Những phương thức Queue thường dùng

`PriorityQueue` triển khai `Queue<E>` nên có những nhóm thao tác quen thuộc:

| Tác vụ | Không ném exception khi queue rỗng/không thành công theo giao diện | Biến thể ném exception |
| --- | --- | --- |
| Thêm phần tử | `offer(value)` | `add(value)` |
| Xem đầu, không xóa | `peek()` trả `null` nếu rỗng | `element()` ném `NoSuchElementException` nếu rỗng |
| Lấy và xóa đầu | `poll()` trả `null` nếu rỗng | `remove()` không tham số ném `NoSuchElementException` nếu rỗng |

`PriorityQueue` **không chấp nhận phần tử `null`**. Gọi `offer(null)` hoặc `add(null)` sẽ ném `NullPointerException`, ngay cả khi comparator có khả năng so sánh `null`.

Ví dụ xử lý đến khi queue rỗng:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(10);
queue.offer(3);

Integer next;
while ((next = queue.poll()) != null) {
    System.out.println(next);
}
// 3
// 10
```

Vòng lặp này hợp lệ vì `PriorityQueue` không cho phép phần tử `null`, nên giá trị trả về `null` từ `poll()` là dấu hiệu queue đã rỗng.

### 7.1. Xem comparator đang được sử dụng

```java
PriorityQueue<Integer> natural = new PriorityQueue<>();
System.out.println(natural.comparator() == null); // true

PriorityQueue<Integer> reversed =
        new PriorityQueue<>(Comparator.reverseOrder());
System.out.println(reversed.comparator() != null); // true
```

`comparator()` trả về `null` nếu queue sử dụng thứ tự tự nhiên. `null` ở đây **không có nghĩa queue thiếu thứ tự**; nó chỉ có nghĩa không có một đối tượng comparator tường minh.

## 8. Duyệt PriorityQueue không đồng nghĩa lấy theo thứ tự ưu tiên

Một sai lầm phổ biến là thấy `PriorityQueue` có phần tử đầu nhỏ nhất rồi cho rằng vòng `for-each` cũng in toàn bộ phần tử đã sắp xếp:

```java
PriorityQueue<Integer> values = new PriorityQueue<>();
values.offer(40);
values.offer(10);
values.offer(30);
values.offer(20);

System.out.println(values.peek()); // 10

for (Integer value : values) {
    System.out.println(value); // KHÔNG có cam kết thứ tự 10, 20, 30, 40
}
```

Iterator, `toArray()` và cách duyệt thông thường phản ánh cấu trúc heap nội bộ chứ không cam kết một dãy đã sắp xếp. Không dựa vào thứ tự quan sát được từ một lần chạy để làm hợp đồng của ứng dụng.

**Muốn xử lý theo mức ưu tiên:** dùng `poll()` liên tiếp.

**Muốn xem bản sao đã xếp ưu tiên mà không xóa queue gốc:** tạo queue sao chép rồi poll bản sao:

```java
PriorityQueue<Integer> original = new PriorityQueue<>();
original.add(40);
original.add(10);
original.add(30);
original.add(20);

PriorityQueue<Integer> snapshot = new PriorityQueue<>(original);
while (!snapshot.isEmpty()) {
    System.out.println(snapshot.poll());
}
// 10
// 20
// 30
// 40

System.out.println(original.size()); // 4
```

Bản sao này tách biệt **cấu trúc queue**, nhưng các phần tử là đối tượng tham chiếu vẫn được chia sẻ nếu không bất biến. Với đối tượng có khóa xếp hạng mutable, việc tạo bản sao không khắc phục bản chất rủi ro đó.

Ngoài ra, `PriorityQueue` không loại bỏ các bản sao. Hai đối tượng khác nhau có comparator trả `0` vẫn có thể tồn tại như hai entry riêng biệt.

## 9. Hợp đồng Comparator và các lỗi tinh vi

Một comparator đúng phải tạo quan hệ so sánh nhất quán. Về nguyên tắc, khi áp dụng `compare(a,b)`:

- Kết quả âm: `a` đứng trước `b`.
- Kết quả bằng 0: `a` và `b` cùng thứ hạng theo comparator.
- Kết quả dương: `a` đứng sau `b`.

Quan hệ cần tuân thủ các quy tắc như tính phản đối xứng về dấu, tính bắc cầu và nhất quán khi so sánh với phần tử thứ ba. Nếu không, cấu trúc heap có thể không đáp ứng thứ tự nghiệp vụ mà người viết mong đợi.

### 9.1. Tránh overflow, so sánh từng tiêu chí rõ ràng

Không nên:

```java
// Comparator<Integer> unsafe = (a, b) -> a - b;
```

Nên dùng:

```java
Comparator<Integer> safe = Integer::compare;
```

Với nhiều trường, ưu tiên các factory:

```java
Comparator<Incident> bySeverityThenArrival =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

`comparingInt` và `thenComparingLong` cũng giúp tránh boxing không cần thiết khi so sánh khóa nguyên thủy.

### 9.2. Không thay đổi khóa ưu tiên sau khi đã offer

`PriorityQueue` không tự điều chỉnh heap khi một thuộc tính được comparator đọc **thay đổi bên trong đối tượng đã thêm**.

Ví dụ thiết kế không an toàn:

```java
class MutableTask {
    int priority;
    MutableTask(int priority) {
        this.priority = priority;
    }
}

Comparator<MutableTask> byPriority =
        Comparator.comparingInt(task -> task.priority);
PriorityQueue<MutableTask> pending = new PriorityQueue<>(byPriority);

MutableTask task = new MutableTask(10);
pending.offer(task);
task.priority = -100; // Không có bước tự "reheapify" khi field thay đổi.
```

Với nhiều phần tử, thứ tự `peek()` hoặc `poll()` sau khi thay thuộc tính có thể không còn đúng chính sách dự kiến. Tốt nhất dùng **khóa ưu tiên bất biến**. Nếu bắt buộc điều chỉnh ưu tiên, cần áp dụng chiến lược có kiểm soát, ví dụ xóa entry cũ và thêm lại, hoặc dựng lại queue khi nhiều khóa thay đổi.

Lưu ý `remove(Object)` tìm phần tử bằng `equals` và thường phải tìm tuyến tính, nên việc sửa ưu tiên rất thường xuyên có thể khiến `PriorityQueue` không còn là cấu trúc phù hợp.

### 9.3. Comparator và equals là hai hợp đồng khác nhau

`compare(a,b)==0` nghĩa là hai phần tử có **cùng vị trí trong quan hệ sắp xếp**, không nhất thiết `a.equals(b)`.

`PriorityQueue` **không phải `TreeSet`**: hai phần tử đồng hạng vẫn có thể được lưu đồng thời. `contains(Object)` và `remove(Object)` dùng ngữ nghĩa `equals` để tìm phần tử, **không dùng comparator như tiêu chuẩn bằng nhau**.

Vì thế:

- Không dùng `contains(x)` để hỏi “đã có phần tử nào cùng priority hay chưa”.
- Không trông đợi `offer` loại trùng chỉ vì comparator trả 0.
- Nếu cần định danh nhiệm vụ, hãy thiết kế ID và cách quản lý trạng thái riêng.

### 9.4. Xử lý trường nullable khác với phần tử null

Queue không chứa được **phần tử null**, nhưng một đối tượng trong queue có thể có **trường** mang giá trị null. Nếu comparator so sánh trường đó, cần chính sách rõ ràng:

```java
record WorkItem(String owner, int priority) {}

Comparator<WorkItem> byOwner =
        Comparator.comparing(
                WorkItem::owner,
                Comparator.nullsLast(Comparator.naturalOrder()));

PriorityQueue<WorkItem> items = new PriorityQueue<>(byOwner);
items.offer(new WorkItem(null, 1));     // đối tượng không null
items.offer(new WorkItem("alice", 2));
```

`nullsLast` ở đây áp dụng cho **giá trị trường `owner`**, không cho phép `items.offer(null)`. Phân biệt hai trường hợp giúp tránh nhầm về chính sách null của `PriorityQueue`.

## 10. Độ phức tạp và các giới hạn vận hành

Theo hợp đồng triển khai của `PriorityQueue`, các thao tác thường gặp có độ phức tạp:

| Thao tác | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| `offer(e)` / `add(e)` | `O(log n)` | Duy trì bất biến heap khi thêm |
| `poll()` / `remove()` đầu queue | `O(log n)` | Lấy phần tử ưu tiên nhất |
| `peek()` / `element()` | `O(1)` | Chỉ xem đầu |
| `contains(x)` | `O(n)` | Không có index tìm kiếm theo khóa của phần tử |
| `remove(x)` theo đối tượng | `O(n)` | Tìm phần tử bằng equals trước khi điều chỉnh heap |

Một số giới hạn quan trọng:

1. **Không thread-safe.** Nếu nhiều luồng cùng thêm/lấy, cần đồng bộ ngoài hoặc chọn cấu trúc đồng thời phù hợp, ví dụ `PriorityBlockingQueue` cho một số mô hình producer/consumer.
2. **Không có cơ chế fairness tự động.** Những việc có ưu tiên thấp có thể liên tục phải đợi nếu luôn có việc ưu tiên cao hơn.
3. **Không bảo đảm thời điểm chạy theo đồng hồ.** Nếu cần lên lịch chính xác theo deadline, còn phải có cơ chế chờ/đánh thức và đồng hồ; dùng riêng `PriorityQueue` không tạo thành scheduler.
4. **Không phải queue giới hạn dung lượng mặc định.** `PriorityQueue` tăng dung lượng khi cần theo giới hạn tài nguyên hệ thống. Nếu muốn backpressure, cần thiết kế giới hạn số phần tử và chính sách tiếp nhận.

`PriorityBlockingQueue` cung cấp hỗ trợ đồng thời nhưng mặc định có dung lượng logic không giới hạn; nó không tự tạo backpressure theo sức chứa cố định và cũng không cam kết FIFO cho các phần tử đồng hạng.

## 11. Khi nào nên dùng Comparable, Comparator hoặc cấu trúc khác?

| Yêu cầu | Cách chọn | Lý do |
| --- | --- | --- |
| Kiểu dữ liệu có một thứ tự chuẩn, ví dụ `Integer` | `PriorityQueue<>` theo thứ tự tự nhiên | Đơn giản, không cần comparator |
| Kiểu nghiệp vụ có một thứ tự mặc định nhất quán | Cài đặt `Comparable<T>` | Hành vi so sánh gắn với kiểu dữ liệu |
| Cùng một kiểu có nhiều chính sách ưu tiên | Truyền `Comparator<T>` vào constructor | Thay chính sách mà không sửa lớp dữ liệu |
| Cần severity cao trước và FIFO trong cùng severity | `Comparator.comparingInt(...).reversed().thenComparingLong(...)` | Thể hiện rõ thứ tự chính và phụ |
| Chỉ cần FIFO | `ArrayDeque` | Tránh chi phí so sánh/heap không cần thiết |
| Cần thứ tự ưu tiên trong producer/consumer nhiều luồng | Xem xét `PriorityBlockingQueue` và các chính sách đồng thời | `PriorityQueue` không thread-safe |
| Cần thay đổi priority của rất nhiều entry đang chờ | Cân nhắc cấu trúc có index/handle hoặc cách lập lại lịch phù hợp | `PriorityQueue` không hỗ trợ decrease-key hiệu quả trực tiếp |

Việc chọn cấu trúc dữ liệu nên dựa trên **ngữ nghĩa cần bảo đảm**, không chỉ dựa trên từ “queue”. Một queue ưu tiên có thể phù hợp cho bài toán chọn việc cần xử lý tiếp theo nhưng không phù hợp khi mọi yêu cầu bắt buộc được phục vụ theo thứ tự đến.

## 12. Bài tập tự kiểm tra

### Bài 1: Dự đoán thứ tự poll

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(1);
queue.offer(7);
queue.offer(3);

while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
```

**Đáp án:** `1, 3, 7, 7`. Hàng đợi dùng thứ tự tự nhiên và giữ cả hai phần tử mang giá trị 7.

### Bài 2: Comparator đảo ngược

```java
PriorityQueue<Integer> queue =
        new PriorityQueue<>(Comparator.reverseOrder());
queue.offer(2);
queue.offer(9);
queue.offer(4);
```

**Câu hỏi:** `peek()` và ba lần `poll()` trả gì?

**Đáp án:** `peek()` trả `9` mà không xóa; ba lần `poll()` lần lượt trả `9`, `4`, `2`.

### Bài 3: Đồng hạng có giữ FIFO?

Một comparator chỉ dùng `Comparator.comparingInt(Task::priority)`. Hai tác vụ A và B có cùng priority, được `offer` theo thứ tự A rồi B. Có thể khẳng định A được `poll` trước không?

**Đáp án:** Không. Comparator coi hai tác vụ đồng hạng và `PriorityQueue` không bảo đảm thứ tự FIFO giữa chúng. Thêm sequence tiếp nhận bất biến vào comparator nếu cần cam kết này.

### Bài 4: Vì sao không dùng phép trừ để so sánh?

```java
Comparator<Integer> unsafe = (a, b) -> a - b;
```

**Câu hỏi:** Sai ở đâu và nên thay bằng gì?

**Đáp án:** Phép trừ `int` có thể tràn, khiến dấu kết quả sai và vi phạm hợp đồng comparator. Thay bằng `Integer::compare` hoặc `Integer.compare(a, b)`.

### Bài 5: Thứ tự nhiều tiêu chí

Đối với các sự cố:

| ID | Severity | Arrival sequence |
| --- | ---: | ---: |
| A | 3 | 4 |
| B | 5 | 9 |
| C | 5 | 2 |
| D | 1 | 1 |

Hãy viết comparator xử lý severity cao trước, cùng severity thì sequence thấp trước.

**Đáp án tham khảo:**

```java
Comparator<Incident> order =
        Comparator.comparingInt(Incident::severity)
                  .reversed()
                  .thenComparingLong(Incident::arrivalSequence);
```

Thứ tự `poll()` sẽ là `C, B, A, D`. Nếu muốn xác định thứ tự khi cả severity và sequence trùng, thêm `thenComparing(Incident::id)` hoặc một ID duy nhất phù hợp.

### Bài 6: Duyệt hay poll?

Một lập trình viên viết:

```java
for (Incident incident : pending) {
    process(incident);
}
```

và tin rằng các sự cố đã được xử lý theo thứ tự comparator. Niềm tin này có chính xác không?

**Đáp án:** Không. Iterator của `PriorityQueue` không cam kết sắp xếp. Muốn xử lý theo ưu tiên thì `poll()` liên tiếp; nếu không muốn thay đổi hàng đợi gốc, tạo bản sao rồi `poll()` bản sao. `process` ở đây tượng trưng cho hàm xử lý nghiệp vụ của ứng dụng.

## 13. Tài liệu đối chiếu

- [Java SE 25 API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): head, natural ordering, comparator, độ phức tạp và iterator.
- [Java SE 25 API — Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): `offer`, `peek`, `poll` và các biến thể ném exception.
- [Java SE 25 API — Comparable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Comparable.html): hợp đồng thứ tự tự nhiên.
- [Java SE 25 API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): `comparingInt`, `reversed`, `thenComparing` và hợp đồng so sánh.
- [Java SE 25 API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): lựa chọn đồng thời và giới hạn về thứ tự của phần tử đồng hạng.
- [Java SE 25 API — ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html): lựa chọn phù hợp cho queue FIFO không đồng bộ.

**Ghi nhớ:** `PriorityQueue` không phải FIFO mặc định. Nó lấy **phần tử nhỏ nhất theo thứ tự tự nhiên hoặc comparator** ở mỗi lần `poll()`. Hãy thiết kế quan hệ so sánh đúng hợp đồng, thêm tiêu chí phụ nếu cần ổn định giữa các mức ưu tiên bằng nhau, và đừng nhầm thứ tự của iterator với thứ tự lấy phần tử từ heap.
