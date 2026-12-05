# Thứ tự duyệt so với thứ tự lấy phần tử trong `PriorityQueue`

## 1. Vì sao hai thứ tự này khác nhau?

`Queue` và `PriorityQueue` là những API collection thiết thực từ Java 5 và tiếp tục được dùng trong Java hiện đại. `PriorityQueue` dành cho tình huống **phần tử cần được lấy ra theo độ ưu tiên**, chẳng hạn công việc có mức độ khẩn cấp, yêu cầu cần xử lý trước hoặc thuật toán luôn cần phần tử nhỏ nhất theo một quy tắc so sánh.

Điều dễ nhầm là: **một `PriorityQueue` không duyệt các phần tử theo thứ tự ưu tiên chỉ vì nó lấy phần tử ra theo thứ tự ưu tiên**.

Hai thao tác cần tách biệt:

- **Duyệt (`iterator`, `for-each`, `toArray()`, `stream()`):** quan sát các phần tử còn trong hàng đợi, không lấy chúng ra. `PriorityQueue` **không bảo đảm** thứ tự duyệt là thứ tự ưu tiên.
- **Lấy phần tử đầu (`peek`, `poll`, `remove()` không có đối số):** truy cập phần tử đang ở đầu hàng đợi theo quy tắc ưu tiên. `peek()` không xóa; `poll()` và `remove()` không có đối số xóa phần tử đầu. Gọi `poll()` liên tiếp trên hàng đợi không bị thay đổi bởi thao tác khác sẽ lấy ra các phần tử theo thứ tự ưu tiên.

Mục tiêu của bài: hiểu nguyên nhân khác biệt, dự đoán hành vi của các API, tạo một bản xem đã sắp xếp mà không làm mất dữ liệu, xử lý mức ưu tiên bằng nhau và tránh những giả định sai trong ứng dụng.

## 2. Cấu trúc heap và phần tử đầu hàng đợi

`PriorityQueue` được triển khai bằng **priority heap**. Với thứ tự tự nhiên, phần tử đầu (`head`) là **phần tử nhỏ nhất** theo `Comparable`. Nếu truyền `Comparator`, phần tử đầu là phần tử **nhỏ nhất theo comparator đó**.

Ví dụ:

```java
import java.util.PriorityQueue;

public class MinPriorityDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(8);
        queue.offer(2);
        queue.offer(6);
        queue.offer(1);
        queue.offer(4);

        System.out.println(queue.peek()); // 1
        System.out.println(queue.size()); // 5: peek() không lấy ra

        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 1 2 4 6 8
    }
}
```

Một heap chỉ cần duy trì bất biến cần thiết để **phần tử ưu tiên nhất đứng ở gốc**. Nó không cần sắp xếp toàn bộ các nút theo thứ tự tăng dần như một danh sách đã sort.

Ví dụ minh họa về **một cách bố trí heap hợp lệ** cho các số `1, 2, 4, 6, 8`:

```text
          1
        /   \
       2     4
      / \
     8   6

Gốc là 1, mỗi nút cha không lớn hơn các con.
Nhưng khi đi qua các vị trí lưu trữ, các số không nhất thiết tăng dần.
```

Sơ đồ chỉ minh họa tính chất heap; **không phải lời cam kết về cấu trúc bên trong hoặc kết quả iterator của một phiên bản JDK**. Cách bố trí heap cụ thể có thể thay đổi khi thêm, xóa phần tử và theo cách cài đặt.

Khi gọi `poll()`, heap loại bỏ gốc rồi tổ chức lại phần còn lại để gốc mới tiếp tục là phần tử ưu tiên nhất. Đó là lý do **chuỗi kết quả `poll()` có thứ tự** dù các phần tử còn nằm trong bộ nhớ không được sắp xếp hoàn toàn.

## 3. Duyệt bằng `for-each` không có bảo đảm đã sắp xếp

`for-each` trên `PriorityQueue` dùng iterator:

```java
import java.util.PriorityQueue;

public class IteratorOrderDemo {
    public static void main(String[] args) {
        PriorityQueue<Integer> queue = new PriorityQueue<>();
        queue.offer(5);
        queue.offer(1);
        queue.offer(4);
        queue.offer(2);
        queue.offer(3);

        System.out.println("Duyệt:");
        for (Integer number : queue) {
            System.out.print(number + " ");
        }
        // Mỗi số 1, 2, 3, 4, 5 xuất hiện một lần.
        // Thứ tự in ra KHÔNG được API bảo đảm.

        System.out.println("\nLấy ra:");
        while (!queue.isEmpty()) {
            System.out.print(queue.poll() + " ");
        }
        // 1 2 3 4 5
    }
}
```

Ví dụ không cố định chuỗi đầu ra của vòng `for`, vì làm như vậy có thể khiến người học tin nhầm vào thứ tự duyệt của một JDK cụ thể. Điều được `PriorityQueue` bảo đảm là **thứ tự lấy phần tử đầu**, không phải thứ tự iterator.

| Cách truy cập | Có loại bỏ phần tử? | Thứ tự ưu tiên có được bảo đảm? |
| --- | --- | --- |
| `queue.iterator()` | Không, nếu chỉ duyệt. | **Không**. |
| `for (E item : queue)` | Không. | **Không**. |
| `queue.toArray()` | Không. | **Không**; thứ tự các phần tử không được quy định là đã sort. |
| `queue.toString()` | Không. | **Không**; không thể dùng kết quả in để suy ra thứ tự `poll()`. |
| `queue.stream()` | Không nếu chỉ đọc. | **Không**, trừ khi chủ động áp dụng sắp xếp. |
| `queue.peek()` | Không. | Có: trả phần tử ở đầu theo comparator/thứ tự tự nhiên. |
| `queue.poll()` | **Có**, nếu không rỗng. | Có: trả và loại bỏ phần tử ở đầu. |
| `queue.remove()` (không đối số) | **Có**. | Có: lấy và loại bỏ phần tử ở đầu; ném lỗi khi rỗng. |

**Chú ý cách đặt tên:** `queue.remove()` (không đối số) lấy phần tử **đầu**; `queue.remove(object)` tìm và loại bỏ **một phần tử bằng đối tượng cho trước**, không phải thao tác lấy đầu theo ưu tiên.

### Các trường hợp queue rỗng

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();

System.out.println(queue.peek()); // null
System.out.println(queue.poll()); // null
// queue.element(); // NoSuchElementException
// queue.remove();  // NoSuchElementException
```

`PriorityQueue` **không chấp nhận phần tử `null`**, nên `null` trả về từ `peek()`/`poll()` có thể được dùng để nhận biết hàng đợi rỗng. Với hàng đợi chứa giá trị kiểu tham chiếu có thể trùng hoặc có mức ưu tiên bằng nhau, không có cam kết về thứ tự giữa các phần tử được comparator coi là tương đương.

## 4. Thứ tự tự nhiên và `Comparator` quyết định phần tử được lấy

Nếu phần tử triển khai `Comparable`, constructor không nhận comparator sẽ dùng **thứ tự tự nhiên**. Khi muốn ưu tiên số lớn hơn, truyền comparator đảo ngược:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

PriorityQueue<Integer> highestFirst =
        new PriorityQueue<>(Comparator.reverseOrder());

highestFirst.offer(10);
highestFirst.offer(30);
highestFirst.offer(20);

System.out.println(highestFirst.peek()); // 30

while (!highestFirst.isEmpty()) {
    System.out.print(highestFirst.poll() + " ");
}
// 30 20 10
```

Ở đoạn trên, `reverseOrder()` định nghĩa thứ tự sao cho số lớn đứng trước. Câu nói “`PriorityQueue` là min-heap” cần hiểu là **heap luôn lấy phần tử nhỏ nhất *theo comparator đang dùng***; comparator có thể đảo thứ tự số học, khiến giá trị số lớn được lấy trước.

Với phần tử không triển khai `Comparable`, hãy truyền `Comparator` phù hợp từ lúc tạo `PriorityQueue`. Nếu phần tử không thể so sánh, các thao tác chèn có thể gây `ClassCastException`. Comparator nên tạo **một thứ tự nhất quán, ổn định trong thời gian phần tử nằm trong hàng đợi**.

## 5. Khi nào cần danh sách đã sắp xếp để hiển thị?

Khi cần xuất báo cáo, hiển thị thứ tự công việc hoặc xác minh ưu tiên mà **không muốn lấy hết phần tử khỏi hàng đợi gốc**, có hai cách phổ biến.

### Cách A: Sao chép queue rồi gọi `poll()` trên bản sao

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(2);
queue.offer(5);
queue.offer(1);

PriorityQueue<Integer> copy = new PriorityQueue<>(queue);

while (!copy.isEmpty()) {
    System.out.print(copy.poll() + " ");
}
// 1 2 5 7

System.out.println("\nQueue gốc vẫn có: " + queue.size()); // 4
```

Constructor sao chép từ `PriorityQueue` giữ quy tắc comparator của queue nguồn, nên đây là cách thuận tiện để lấy thứ tự ưu tiên mà vẫn giữ lại **các phần tử trong queue gốc**.

Tuy nhiên, đây là **bản sao của cấu trúc tập hợp**, không tự động nhân bản sâu các đối tượng phần tử. Nếu phần tử là một đối tượng mutable và bị thay đổi từ nơi khác, cả hai queue có thể nhìn thấy sự thay đổi của đối tượng đó.

### Cách B: Sao chép sang `List` rồi sắp xếp bằng đúng comparator

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

PriorityQueue<Integer> queue = new PriorityQueue<>(
        Comparator.reverseOrder());
queue.offer(3);
queue.offer(8);
queue.offer(5);

List<Integer> sorted = new ArrayList<>(queue);
sorted.sort(queue.comparator()); // Cùng quy tắc như queue

System.out.println(sorted);      // [8, 5, 3]
System.out.println(queue.size()); // 3, không thay đổi
```

Nếu queue dùng **thứ tự tự nhiên**, `queue.comparator()` trả về `null`. Trong trường hợp đó, có thể gọi `sorted.sort(null)` (nghĩa là sắp xếp theo thứ tự tự nhiên) hoặc `sorted.sort(Comparator.naturalOrder())` khi kiểu phần tử đáp ứng `Comparable`.

Khi queue dùng comparator tùy chỉnh, phải **sắp xếp bản xem bằng cùng quy tắc**. Nếu lấy queue dạng max-heap rồi lại gọi `Collections.sort(list)` theo thứ tự tự nhiên, kết quả có thể **ngược** với thứ tự của `poll()`.

### Cách C: Dùng Stream để có kết quả đã sắp xếp

```java
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.stream.Collectors;

PriorityQueue<Integer> queue =
        new PriorityQueue<>(Comparator.reverseOrder());
queue.offer(3);
queue.offer(8);
queue.offer(5);

List<Integer> sorted = queue.stream()
        .sorted(queue.comparator())
        .collect(Collectors.toList());

System.out.println(sorted); // [8, 5, 3]
```

`stream()` tự nó **không cam kết thứ tự ưu tiên**. Chỉ khi gọi `sorted(...)` với comparator thích hợp, chuỗi kết quả mới được sắp theo quy tắc đó. Cũng như cách B, đây là hoạt động trên một nguồn đang được đọc; nếu có luồng khác sửa queue trong lúc xử lý, cần phối hợp đồng bộ phù hợp.

| Cách cần kết quả | Ưu điểm | Điều cần nhớ |
| --- | --- | --- |
| Gọi `poll()` trên queue gốc | Đơn giản, luôn lấy phần tử ưu tiên nhất hiện tại. | Làm thay đổi queue gốc. |
| `new PriorityQueue<>(queue)` rồi `poll()` | Giữ queue gốc, dùng đúng comparator. | Bản sao nông; cần tạo snapshot trong điều kiện không bị sửa đồng thời. |
| `new ArrayList<>(queue)` rồi `sort(...)` | Tiện hiển thị hoặc truyền một danh sách đã sort. | Phải dùng comparator tương thích với queue. |
| `queue.stream().sorted(...)` | Kết hợp lọc, chuyển đổi và sắp xếp. | `stream()` riêng lẻ không đủ; tránh sửa queue trong lúc đọc. |

## 6. Khi nhiều phần tử có cùng mức ưu tiên

Theo hợp đồng `PriorityQueue`, nếu nhiều phần tử đồng mức theo comparator hoặc `compareTo` thì **không có bảo đảm phần tử nào trong nhóm đó sẽ đứng đầu trước**. `PriorityQueue` **không phải cấu trúc stable** theo thứ tự chèn.

Ví dụ:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

final class Job {
    final String id;
    final int priority;

    Job(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

// Đặt các câu lệnh sau trong một phương thức:
PriorityQueue<Job> jobs =
        new PriorityQueue<>(Comparator.comparingInt(job -> job.priority));

jobs.offer(new Job("A", 1));
jobs.offer(new Job("B", 1));
jobs.offer(new Job("C", 2));

// A và B đều được ưu tiên hơn C.
// Nhưng không được dựa vào giả định A chắc chắn được poll trước B.
```

Nếu nghiệp vụ cần **ưu tiên thấp nhất trước, và các tác vụ đồng mức theo thứ tự gửi vào**, hãy thêm một **khóa phụ** không đổi, chẳng hạn số thứ tự tăng dần.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class StablePriorityDemo {
    static final class Job {
        final String id;
        final int priority;
        final long sequence;

        Job(String id, int priority, long sequence) {
            this.id = id;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> byPriorityThenSequence =
                Comparator.comparingInt((Job job) -> job.priority)
                        .thenComparingLong(job -> job.sequence);

        PriorityQueue<Job> queue =
                new PriorityQueue<>(byPriorityThenSequence);

        queue.offer(new Job("A", 1, 0));
        queue.offer(new Job("B", 1, 1));
        queue.offer(new Job("C", 0, 2));

        while (!queue.isEmpty()) {
            System.out.println(queue.poll().id);
        }
        // C
        // A
        // B
    }
}
```

Vì `sequence` phân biệt các công việc đồng mức, comparator tạo thứ tự xác định: `C` có độ ưu tiên số `0` cao nhất theo quy tắc “số nhỏ trước”; sau đó `A` rồi `B` theo số thứ tự.

**Điều kiện:** `sequence` cần được cấp phát theo trật tự bạn muốn duy trì. Nếu nhiều luồng đưa công việc vào queue, việc tạo số thứ tự và thêm công việc phải được thiết kế nhất quán. Bản thân `PriorityQueue` không thread-safe. Phương thức `Comparator.comparingInt` và `thenComparingLong` được bổ sung sau Java 5, nhưng là cú pháp tiêu chuẩn, thiết thực trong Java hiện đại.

## 7. Các lỗi thường gặp khi làm việc với thứ tự

### 7.1. Dùng `for-each` để thực thi các công việc theo ưu tiên

```java
// Sai về giả định thứ tự:
for (Job job : jobs) {
    process(job); // Không bảo đảm chạy theo độ ưu tiên.
}

// Đúng khi cần lấy lần lượt và xóa khỏi queue:
while (!jobs.isEmpty()) {
    process(jobs.poll());
}
```

`process(job)` ở đây là hàm nghiệp vụ minh họa. Với queue có thể được thay đổi bởi nơi khác, kiểm tra `isEmpty()` rồi `poll()` không tạo thao tác đồng bộ nguyên tử; xem mục 8 khi có nhiều luồng.

Nếu không muốn xóa queue, hãy sử dụng bản sao ở mục 5. Không sửa phần tử trong heap giữa các lần gọi nếu sửa đổi ấy làm thay đổi quy tắc sắp xếp.

### 7.2. Dựa vào `toString()` để khẳng định `PriorityQueue` đã sort

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(4);
queue.offer(1);
queue.offer(3);

System.out.println(queue); // Chỉ in tập phần tử, không cam kết đã sort.
System.out.println(queue.peek()); // 1
```

Trong kiểm thử, không nên so sánh `queue.toString()` với chuỗi `"[1, 3, 4]"`. Để kiểm tra tính đúng đắn của thứ tự, tạo queue từ dữ liệu kiểm thử rồi gọi `poll()`, so sánh **dãy được lấy ra** với dãy ưu tiên kỳ vọng.

### 7.3. Thay đổi thuộc tính dùng để so sánh sau khi thêm vào queue

```java
// Ví dụ không an toàn về mặt bất biến heap:
// Job có trường priority có thể sửa.
// queue.offer(job);
// job.priority = 0; // Heap không tự tổ chức lại vị trí của job.
```

`PriorityQueue` không tự biết thuộc tính ưu tiên của phần tử đã thay đổi ở nơi khác. Nếu dữ liệu ưu tiên có thể đổi, hãy dùng phần tử bất biến hoặc **loại bỏ phần tử rồi thêm lại** sau khi cập nhật, có đồng bộ phù hợp. Lưu ý `remove(Object)` không phải thao tác `O(log n)` trong trường hợp tổng quát; tìm phần tử có thể tốn `O(n)`.

### 7.4. Giả định mọi `Queue` đều FIFO

`Queue` là một **giao diện** và các triển khai có thứ tự lấy khác nhau:

| Cấu trúc | Quy tắc lấy phần tử | Lưu ý |
| --- | --- | --- |
| `ArrayDeque` dùng `offer`/`poll` ở hai đầu mặc định | FIFO theo thứ tự thêm cuối và lấy đầu. | Thích hợp hàng đợi thông thường không cần ưu tiên. |
| `PriorityQueue` | Theo `Comparable` hoặc `Comparator`. | Không cam kết FIFO; iterator không sort. |
| `PriorityBlockingQueue` | Theo độ ưu tiên, hỗ trợ truy cập đồng thời. | Iterator cũng không cam kết đã sort; phần tử đồng mức không có thứ tự FIFO mặc định. |

Nếu yêu cầu là “ai đến trước xử lý trước” thì dùng hàng đợi FIFO thích hợp. Nếu yêu cầu là “việc ưu tiên cao xử lý trước” thì `PriorityQueue` phù hợp trong môi trường đơn luồng hoặc được đồng bộ đúng cách. Nếu cần xử lý song song, chọn một cấu trúc đồng thời và cơ chế tiêu thụ tương ứng.

### 7.5. Cho rằng `PriorityQueue` tự động thực thi công việc theo thời điểm

`PriorityQueue` chỉ tổ chức **thứ tự truy xuất phần tử**, không tự chạy `Runnable` và không tự đợi đến một thời điểm nào đó. Nếu cần tác vụ chạy theo lịch thời gian, hãy đánh giá `ScheduledExecutorService` hoặc `DelayQueue` theo ngữ nghĩa thời gian cụ thể, thay vì chỉ xếp các timestamp vào `PriorityQueue` và kỳ vọng chúng tự được thực thi.

## 8. Thứ tự, iterator và truy cập đồng thời

`PriorityQueue` **không được thiết kế để truy cập và sửa đổi đồng thời mà thiếu đồng bộ**. Iterator và spliterator của nó là **fail-fast trên cơ sở best-effort**: nếu queue bị sửa cấu trúc không thông qua chính iterator trong khi đang duyệt, chúng có thể ném `ConcurrentModificationException`; không được dùng ngoại lệ này làm cơ chế bảo đảm an toàn luồng.

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(2);
queue.offer(1);

for (Integer value : queue) {
    // Không sửa trực tiếp queue bằng offer/poll từ nơi khác
    // khi đang dựa vào vòng duyệt này.
    System.out.println(value);
}
```

Một số lưu ý khi có producer/consumer:

- Trong code đơn luồng, lặp `poll()` là cách dùng đúng khi phải xử lý theo ưu tiên và loại bỏ công việc khỏi queue.
- Nếu có nhiều luồng cùng thêm/lấy, dùng cấu trúc đồng thời phù hợp như `PriorityBlockingQueue`, hoặc bảo vệ các thao tác trên `PriorityQueue` bằng cùng một cơ chế đồng bộ.
- Với `PriorityBlockingQueue`, thao tác `take()` có thể đợi khi queue rỗng và lấy phần tử ưu tiên nhất có sẵn ở thời điểm lấy; **iterator vẫn không được bảo đảm sắp xếp**.
- Bản xem đã sort hoặc bản sao cũng phải được tạo khi dữ liệu ổn định hay có cơ chế đồng bộ phù hợp; việc chỉ tạo `new PriorityQueue<>(queue)` không tự biến `PriorityQueue` nguồn thành thread-safe.

Khi nhiều công việc có mức ưu tiên khác nhau liên tục được thêm vào, phần tử ưu tiên thấp có thể phải chờ lâu. Nếu yêu cầu có fairness, deadline hoặc giới hạn thời gian chờ, cần thiết kế thêm chính sách xử lý thay vì coi độ ưu tiên của heap là giải pháp đầy đủ.

## 9. Độ phức tạp và lựa chọn phù hợp

Với `PriorityQueue` triển khai trên heap:

| Thao tác | Độ phức tạp điển hình | Vai trò |
| --- | --- | --- |
| `peek()`, `element()` | `O(1)` | Xem phần tử đầu theo ưu tiên. |
| `offer()`, `add()` | `O(log n)` | Chèn một phần tử, giữ bất biến heap. |
| `poll()`, `remove()` không đối số | `O(log n)` | Lấy phần tử đầu, tổ chức lại heap. |
| `contains(Object)`, `remove(Object)` | `O(n)` | Tìm kiếm hoặc xóa một phần tử cụ thể. |
| Duyệt toàn bộ bằng iterator | `O(n)` cho một lượt | Nhìn thấy các phần tử, **không bảo đảm đã sort**. |
| Sao chép và lấy hết bằng `poll()` | `O(n log n)` cho bước lấy ra | Tạo một chuỗi theo ưu tiên mà giữ queue gốc. |
| Sao chép sang danh sách rồi `sort` | `O(n log n)` cho bước sort | Tạo danh sách hiển thị theo quy tắc comparator. |

Không nên duyệt `PriorityQueue` và cố dựa vào vị trí phần tử thứ `i` như thứ hạng ưu tiên thứ `i`. Nếu cần truy cập phần tử ở một thứ hạng bất kỳ nhiều lần, có thể cân nhắc cấu trúc dữ liệu hoặc chiến lược lưu trữ khác; `PriorityQueue` được tối ưu cho **truy cập phần tử đầu**.

## 10. Tự kiểm tra

**Câu 1.** Với `PriorityQueue<Integer>` theo thứ tự tự nhiên chứa `5, 1, 3`, vòng `for-each` có luôn in `1 3 5` không?

**Đáp án:** Không. Iterator không có cam kết sắp xếp. Tuy nhiên, ba lần `poll()` liên tiếp, khi không có thay đổi khác, cho `1, 3, 5`.

**Câu 2.** Khi in `System.out.println(queue)` thấy các số không tăng dần, `PriorityQueue` có bị hỏng không?

**Đáp án:** Không. Cấu trúc heap chỉ bảo đảm phần tử ưu tiên nhất ở đầu; `toString()` không phải API trả danh sách đã sort.

**Câu 3.** Muốn hiển thị tất cả công việc theo ưu tiên mà không làm thay đổi queue gốc, làm thế nào?

**Đáp án:** Sao chép bằng `new PriorityQueue<>(original)` rồi lấy lần lượt bằng `poll()` trên bản sao, hoặc sao chép sang `List` và sắp xếp bằng cùng `Comparator`.

**Câu 4.** Hai công việc `A` và `B` đều có `priority = 1`, trong đó `A` được thêm trước. `poll()` có chắc trả `A` trước không?

**Đáp án:** Không. Nếu comparator xem chúng ngang nhau, `PriorityQueue` không bảo đảm thứ tự chèn. Dùng khóa phụ `sequence` nếu cần ổn định.

**Câu 5.** Queue dùng `Comparator.reverseOrder()` chứa số `3, 8, 5`. Chuỗi `poll()` có giá trị gì?

**Đáp án:** `8, 5, 3`; đó là thứ tự ưu tiên do comparator đã chọn.

**Câu 6.** Tại sao việc đổi thuộc tính `priority` của đối tượng đã nằm trong queue có thể làm kết quả sai?

**Đáp án:** Heap không tự tái tổ chức khi trường bên trong phần tử bị đổi. Dùng dữ liệu ưu tiên bất biến hoặc cập nhật thông qua loại bỏ và thêm lại với đồng bộ đúng cách.

**Câu 7.** `PriorityBlockingQueue` có bảo đảm iterator được sắp xếp không?

**Đáp án:** Không. Cấu trúc này giải quyết truy cập đồng thời và lấy phần tử theo ưu tiên; thứ tự duyệt của iterator vẫn không được bảo đảm.

## Ghi nhớ

`PriorityQueue` giữ một **heap**, không phải một danh sách được sắp xếp toàn bộ. `peek()` cho biết phần tử ưu tiên nhất hiện tại; mỗi `poll()` lấy và xóa phần tử đó, nên chuỗi `poll()` thể hiện thứ tự ưu tiên khi queue không bị thay đổi ngoài các lần lấy. Ngược lại, **`iterator`, `for-each`, `toArray`, `toString` và `stream` không cam kết thứ tự ưu tiên**. Muốn hiển thị có thứ tự, hãy sao chép rồi `poll()` hoặc sắp xếp danh sách bằng đúng comparator. Để xử lý các phần tử đồng mức theo FIFO, dùng khóa phụ như `sequence`. Và khi có nhiều luồng, chọn đúng cơ chế đồng bộ thay vì dùng trực tiếp `PriorityQueue` không được bảo vệ.

### Tài liệu tham khảo

- [Java SE API — `PriorityQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html): định nghĩa head, thứ tự iterator, độ phức tạp, hành vi với `null` và đồng bộ.
- [Java SE API — `Queue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html): phân biệt `add/offer`, `remove/poll`, `element/peek`.
- [Java SE API — `PriorityBlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html): truy cập đồng thời và thứ tự iterator.
- [Java SE API — `Comparator`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html): quy tắc so sánh, `comparingInt` và `thenComparingLong`.
