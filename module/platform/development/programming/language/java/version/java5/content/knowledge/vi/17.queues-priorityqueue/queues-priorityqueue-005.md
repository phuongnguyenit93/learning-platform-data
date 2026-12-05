# PriorityQueue và cấu trúc heap ưu tiên

## 1. PriorityQueue giải quyết vấn đề gì?

Trong nhiều chương trình, phần tử được xử lý tiếp theo không nhất thiết là phần tử vào hàng đợi sớm nhất. Ví dụ, hệ thống có thể cần xử lý tác vụ khẩn cấp trước, chọn yêu cầu có hạn chót gần nhất hoặc liên tục lấy số nhỏ nhất trong một tập dữ liệu đang thay đổi.

**`PriorityQueue<E>`** là cấu trúc hàng đợi ưu tiên trong thư viện `java.util`, xuất hiện từ **Java 5** và vẫn được sử dụng trong Java hiện đại. Nó thực thi giao diện `Queue<E>` và dựa trên **priority heap** để giữ phần tử có độ ưu tiên cao nhất theo quan hệ sắp xếp ở đầu hàng đợi.

Trong triển khai mặc định, Java dùng **min-heap**: phần tử được coi là *nhỏ nhất* theo `Comparable` hoặc `Comparator` sẽ được lấy ra trước. "Nhỏ nhất" không nhất thiết là số nhỏ; quy tắc so sánh có thể coi một tác vụ khẩn cấp là đứng trước các tác vụ thông thường.

Bài học thuộc chương **Queue và PriorityQueue** của module **JAVA_VERSION_JAVA5**, tập trung vào cơ chế heap, cách Java chọn phần tử ưu tiên, chi phí các thao tác, giới hạn của thứ tự duyệt và cách dùng đúng trong chương trình hiện đại. Các ví dụ cốt lõi dùng cú pháp và API còn phù hợp với Java 5 trở lên.

### Phân biệt hàng đợi thường và hàng đợi ưu tiên

| Cấu trúc | Phần tử được lấy ra trước | Tình huống |
|---|---|---|
| `ArrayDeque` khi dùng như FIFO queue | Phần tử được thêm trước | Xử lý công việc theo thứ tự đến |
| `PriorityQueue` | Phần tử có thứ tự ưu tiên cao nhất theo comparator hoặc thứ tự tự nhiên | Chọn việc cần xử lý trước |
| `PriorityBlockingQueue` | Cũng theo ưu tiên; hỗ trợ thao tác chờ khi rỗng | Nhiều luồng cần lấy công việc theo ưu tiên |

`PriorityQueue` **không tự đồng bộ giữa nhiều luồng**, không giới hạn kích thước theo một dung lượng cố định và không có thao tác chờ phần tử kiểu `take()`. Nếu yêu cầu xử lý theo thời điểm đến, hãy dùng một FIFO queue thay vì áp quy tắc ưu tiên không cần thiết.

## 2. Heap ưu tiên là gì?

**Heap nhị phân** (*binary heap*) là một cây nhị phân **gần đầy đủ** (*complete binary tree*): các mức trước mức cuối được lấp đầy, còn các nút ở mức cuối được điền từ trái sang phải. Cây đáp ứng **bất biến heap** (*heap invariant*).

Với **min-heap**, mọi nút cha có độ ưu tiên **không lớn hơn** các nút con theo quan hệ so sánh:

`parent <= child`.

Với **max-heap**, điều kiện đảo chiều: `parent >= child`.

Ví dụ cây min-heap hợp lệ:

~~~text
           2
         /   \
        5     3
       / \   /
      11  8 7
~~~

Đây là min-heap vì:

- `2 <= 5` và `2 <= 3`.
- `5 <= 11` và `5 <= 8`.
- `3 <= 7`.

**Điều heap bảo đảm:** phần tử nhỏ nhất nằm ở **gốc cây**. Điều heap **không** bảo đảm: toàn bộ các phần tử theo duyệt từ trái sang phải hoặc theo thứ tự mảng đã được sắp xếp.

Chẳng hạn, số `5` nằm ở con trái của gốc còn số `3` nằm ở con phải: điều này vẫn hợp lệ. Heap không phải cây tìm kiếm nhị phân (*binary search tree*), nên không có điều kiện "mọi giá trị bên trái nhỏ hơn mọi giá trị bên phải".

### Biểu diễn cây bằng mảng

Binary heap có thể lưu gọn trong mảng mà không cần từng đối tượng nút:

~~~text
Chỉ số:       0   1   2   3   4   5
Giá trị:      2   5   3  11   8   7
~~~

Với chỉ số bắt đầu từ `0`:

| Quan hệ | Công thức chỉ số |
|---|---|
| Cha của nút `i > 0` | `(i - 1) / 2` (chia nguyên) |
| Con trái của nút `i` | `2 * i + 1` |
| Con phải của nút `i` | `2 * i + 2` |
| Gốc cây | `0` |

Nhờ tính chất cây gần đầy đủ, chiều cao của heap có bậc `O(log n)`. Đây là nền tảng cho chi phí chèn và lấy phần tử ưu tiên.

**Ghi nhớ:** mô hình mảng trên giải thích thuật toán; không sử dụng chi tiết bố trí nội bộ của `PriorityQueue` để xây dựng logic nghiệp vụ. API Java chỉ cam kết các thao tác và ngữ nghĩa tương ứng.

## 3. Heap duy trì thứ tự ưu tiên như thế nào?

### Chèn phần tử bằng thao tác đẩy lên (*sift up*)

Khi chèn phần tử vào min-heap:

1. Đặt phần tử mới ở vị trí cuối để giữ hình dạng cây gần đầy đủ.
2. So sánh với nút cha.
3. Nếu phần tử mới có thứ tự nhỏ hơn nút cha, hoán đổi và tiếp tục đi lên.
4. Dừng khi đã tới gốc hoặc bất biến heap được thỏa mãn.

Với min-heap ở phần trước, chèn `1`:

~~~text
Trước:  [2, 5, 3, 11, 8, 7]
Thêm:   [2, 5, 3, 11, 8, 7, 1]

Đổi 1 với 3:
        [2, 5, 1, 11, 8, 7, 3]

Đổi 1 với 2:
        [1, 5, 2, 11, 8, 7, 3]
~~~

Khi các phép so sánh đưa phần tử đi lên tối đa chiều cao cây, chi phí chèn có bậc `O(log n)`.

### Lấy gốc bằng thao tác đẩy xuống (*sift down*)

Khi lấy phần tử ưu tiên nhất ra khỏi heap:

1. Lấy giá trị ở gốc làm kết quả.
2. Đưa phần tử cuối về vị trí gốc và giảm kích thước heap.
3. So sánh với nút con có thứ tự nhỏ hơn.
4. Nếu cần, hoán đổi với nút con đó và tiếp tục đi xuống.

Ví dụ lấy `1` từ heap vừa tạo:

~~~text
Heap trước:       [1, 5, 2, 11, 8, 7, 3]
Lấy gốc 1:
Đưa 3 lên gốc:    [3, 5, 2, 11, 8, 7]
Đẩy 3 xuống:      [2, 5, 3, 11, 8, 7]

Giá trị lấy ra: 1
~~~

Phần tử `2` trở thành gốc mới. Chi phí lấy gốc và khôi phục bất biến heap có bậc `O(log n)`.

### Đọc đầu hàng đợi mà không xóa

Nếu chỉ cần **xem** phần tử đang ưu tiên nhất, có thể đọc gốc của heap mà không phải đẩy lên hay đẩy xuống. Vì vậy thao tác nhìn đầu hàng đợi có chi phí `O(1)`.

Những quy tắc này được phản ánh trực tiếp qua ba phương thức chính của `PriorityQueue`: `offer`, `peek` và `poll`.

## 4. Tạo PriorityQueue theo thứ tự tự nhiên

Ví dụ đơn giản nhất là hàng đợi các số nguyên. `Integer` có thứ tự tự nhiên tăng dần:

~~~java
import java.util.PriorityQueue;
import java.util.Queue;

public class NaturalOrderDemo {
    public static void main(String[] args) {
        Queue<Integer> numbers = new PriorityQueue<Integer>();

        numbers.offer(40);
        numbers.offer(10);
        numbers.offer(30);
        numbers.offer(20);

        System.out.println(numbers.peek()); // 10

        while (!numbers.isEmpty()) {
            System.out.println(numbers.poll());
        }
    }
}
~~~

Kết quả khi lấy lần lượt bằng `poll()`:

~~~text
10
10
20
30
40
~~~

Ở đây dòng đầu tiên là kết quả `peek()`, còn bốn dòng sau là bốn lần `poll()`. `peek()` không xóa phần tử, nên số `10` xuất hiện hai lần trong toàn bộ đầu ra.

Các giá trị được thêm theo thứ tự `40, 10, 30, 20`, nhưng được lấy ra theo thứ tự `10, 20, 30, 40`. `PriorityQueue` ưu tiên **giá trị nhỏ hơn theo thứ tự tự nhiên**, không ưu tiên vị trí thêm sớm hơn.

Dùng `Queue<Integer>` làm kiểu biến là một lựa chọn tốt khi bên gọi chỉ cần các thao tác hàng đợi. Khi cần sử dụng khả năng đặc thù của `PriorityQueue` hoặc một số constructor, vẫn có thể khai báo `PriorityQueue<Integer>` trực tiếp.

### Không phải kiểu nào cũng có thứ tự tự nhiên

Với constructor không có comparator, các phần tử phải có khả năng so sánh tương thích theo thứ tự tự nhiên, ví dụ `Integer`, `String` hoặc lớp triển khai `Comparable`.

Nếu một lớp nghiệp vụ không có thứ tự tự nhiên phù hợp, hãy cung cấp `Comparator`. Nếu sử dụng các phần tử không thể so sánh một cách tương thích, thao tác thêm phần tử có thể ném `ClassCastException`.

## 5. Các phương thức Queue quan trọng

Giao diện `Queue` cung cấp hai nhóm phương thức cho mỗi thao tác cơ bản: một nhóm trả về giá trị đặc biệt khi không thể thực hiện và một nhóm có thể ném ngoại lệ.

| Ý nghĩa | Cách thường dùng | Cách có thể ném ngoại lệ | Với `PriorityQueue` |
|---|---|---|---|
| Thêm phần tử | `offer(e)` | `add(e)` | Chèn theo ưu tiên; `offer` trả `true` khi chèn thành công |
| Xem phần tử đầu | `peek()` | `element()` | Lấy phần tử ưu tiên nhất, không xóa |
| Lấy và xóa đầu | `poll()` | `remove()` | Loại phần tử ưu tiên nhất |

Khi hàng đợi rỗng:

- `peek()` trả về `null`.
- `poll()` trả về `null`.
- `element()` ném `NoSuchElementException`.
- `remove()` **không đối số** ném `NoSuchElementException`.

Ví dụ xử lý rỗng rõ ràng:

~~~java
Queue<Integer> queue = new PriorityQueue<Integer>();

Integer next = queue.poll();
if (next == null) {
    System.out.println("Không có công việc");
}
~~~

`PriorityQueue` không chấp nhận phần tử `null`. Vì vậy giá trị `null` do `poll()` trả về không bị nhầm với một phần tử hợp lệ.

**Phân biệt hai overload `remove`:**

~~~java
Queue<Integer> queue = new PriorityQueue<Integer>();
queue.offer(5);
queue.offer(2);
queue.offer(5);

System.out.println(queue.remove(Integer.valueOf(5))); // true: xóa một phần tử bằng 5
System.out.println(queue.remove()); // 2: lấy và xóa đầu hàng đợi
~~~

`remove(Object)` tìm và xóa **một phần tử bằng đối số**, không nhất thiết là đầu heap; `remove()` không đối số luôn lấy phần tử ưu tiên nhất.

Một hàng đợi ưu tiên có thể chứa **các giá trị trùng nhau**. Nó khác `Set`: chèn `5` hai lần tạo hai phần tử trong hàng đợi.

## 6. Tạo max-heap bằng Comparator

Theo thứ tự tự nhiên của `Integer`, phần tử nhỏ nhất xuất hiện ở đầu. Nếu muốn số lớn nhất ra trước, cung cấp comparator theo thứ tự đảo ngược:

~~~java
import java.util.Collections;
import java.util.PriorityQueue;
import java.util.Queue;

public class MaxQueueDemo {
    public static void main(String[] args) {
        Queue<Integer> highestFirst =
            new PriorityQueue<Integer>(11, Collections.reverseOrder());

        highestFirst.offer(10);
        highestFirst.offer(30);
        highestFirst.offer(20);

        while (!highestFirst.isEmpty()) {
            System.out.println(highestFirst.poll());
        }
    }
}
~~~

Kết quả:

~~~text
30
20
10
~~~

`Collections.reverseOrder()` có từ lâu và vẫn phù hợp khi muốn đảo ngược thứ tự tự nhiên. `PriorityQueue` lúc này vẫn sử dụng heap, nhưng theo quan hệ so sánh đã đảo: giá trị **đứng trước theo comparator** sẽ ở gốc.

Trong constructor ở ví dụ:

- `11` là **dung lượng ban đầu** (*initial capacity*), không phải giới hạn tối đa số phần tử.
- `Collections.reverseOrder()` là quy tắc sắp xếp.
- Hàng đợi vẫn có thể mở rộng dung lượng khi thêm nhiều phần tử.

Với Java hiện đại, cũng có thể viết comparator bằng lambda hoặc các factory của `Comparator`. Những ví dụ sau tiếp tục dùng anonymous class để chạy được trên nền tảng cú pháp Java 5.

## 7. Ưu tiên theo thuộc tính của đối tượng nghiệp vụ

Một ứng dụng có thể định nghĩa mức khẩn cấp bằng số nguyên: **số càng nhỏ càng khẩn cấp**. Nếu lớp `Job` không triển khai `Comparable`, phải cung cấp comparator khi tạo `PriorityQueue<Job>`.

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class JobQueueDemo {

    static final class Job {
        private final String id;
        private final int priority;

        Job(String id, int priority) {
            if (id == null || priority < 1) {
                throw new IllegalArgumentException("Dữ liệu tác vụ không hợp lệ");
            }
            this.id = id;
            this.priority = priority;
        }

        public String getId() {
            return id;
        }

        public int getPriority() {
            return priority;
        }
    }

    public static void main(String[] args) {
        Comparator<Job> byPriority = new Comparator<Job>() {
            public int compare(Job a, Job b) {
                if (a.getPriority() < b.getPriority()) {
                    return -1;
                }
                if (a.getPriority() > b.getPriority()) {
                    return 1;
                }
                return 0;
            }
        };

        Queue<Job> jobs = new PriorityQueue<Job>(11, byPriority);

        jobs.offer(new Job("daily-report", 3));
        jobs.offer(new Job("restore-service", 1));
        jobs.offer(new Job("update-dashboard", 2));

        while (!jobs.isEmpty()) {
            Job job = jobs.poll();
            System.out.println(job.getId() + ": " + job.getPriority());
        }
    }
}
~~~

Kết quả:

~~~text
restore-service: 1
update-dashboard: 2
daily-report: 3
~~~

Ở đây, comparator định nghĩa **thứ tự**; heap dùng thứ tự đó để chọn phần tử ra trước. `Job` không cần triển khai `Comparable` vì `PriorityQueue` đã được cung cấp comparator.

### Tại sao không dùng phép trừ đơn giản trong comparator?

Cách viết sau dễ thấy nhưng có thể sai khi giá trị gần các giới hạn của `int`:

~~~java
// Tránh với số nguyên có thể rất lớn hoặc rất nhỏ:
// return a.getPriority() - b.getPriority();
~~~

Phép trừ có thể **tràn số nguyên**, khiến dấu của kết quả sai và vi phạm quy tắc so sánh. Ví dụ `Integer.MAX_VALUE - (-1)` tràn `int`.

Trong ví dụ dùng cú pháp Java 5, so sánh bằng `<` và `>` tránh lỗi này. Từ Java 7 có thể dùng `Integer.compare(a, b)`; trong mã Java hiện đại còn có `Comparator.comparingInt(Job::getPriority)`. Cả hai cách mới đều biểu đạt cùng ý nghĩa, nhưng không cần thiết để hiểu cơ chế heap từ Java 5.

### Comparator cần có quan hệ so sánh nhất quán

Một comparator nên có các tính chất cần thiết cho thứ tự, chẳng hạn tính phản đối xứng về dấu, tính bắc cầu và kết quả nhất quán khi những trường được so sánh chưa đổi. Nếu comparator không nhất quán, không thể kỳ vọng heap duy trì đúng ưu tiên mong muốn.

Điều này là hợp đồng của `Comparator`, độc lập với việc ứng dụng dùng số, enum hay đối tượng nghiệp vụ.

## 8. Khi nhiều phần tử có cùng ưu tiên

`PriorityQueue` **không bảo đảm giữ thứ tự chèn** giữa các phần tử được comparator xem là bằng nhau.

~~~java
// comparator trả về 0 khi hai Job có cùng priority.
Queue<Job> jobs = new PriorityQueue<Job>(11, byPriority);

jobs.offer(new Job("job-A", 1));
jobs.offer(new Job("job-B", 1));
jobs.offer(new Job("job-C", 1));
~~~

Không được suy luận rằng ba lần `poll()` sẽ lần lượt trả `job-A`, `job-B`, `job-C`. Tài liệu API chỉ bảo đảm một trong các phần tử có thứ tự tối thiểu sẽ ở đầu, còn cách xử lý **đồng hạng** không được quy định theo FIFO.

Nếu nghiệp vụ yêu cầu **cùng độ ưu tiên thì xử lý theo thứ tự nhận vào**, cần đưa thứ tự đó thành điều kiện so sánh thứ hai (*tie-breaker*).

### Comparator có thứ tự phụ: độ ưu tiên rồi số thứ tự

Ví dụ độc lập sau có thể chạy với cú pháp Java 5:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class StablePriorityDemo {

    static final class Task {
        final String name;
        final int priority;
        final long sequence;

        Task(String name, int priority, long sequence) {
            this.name = name;
            this.priority = priority;
            this.sequence = sequence;
        }
    }

    public static void main(String[] args) {
        Comparator<Task> order = new Comparator<Task>() {
            public int compare(Task a, Task b) {
                if (a.priority < b.priority) {
                    return -1;
                }
                if (a.priority > b.priority) {
                    return 1;
                }
                if (a.sequence < b.sequence) {
                    return -1;
                }
                if (a.sequence > b.sequence) {
                    return 1;
                }
                return 0;
            }
        };

        Queue<Task> tasks = new PriorityQueue<Task>(11, order);

        tasks.offer(new Task("report", 2, 0));
        tasks.offer(new Task("urgent-A", 1, 1));
        tasks.offer(new Task("urgent-B", 1, 2));
        tasks.offer(new Task("cleanup", 3, 3));

        while (!tasks.isEmpty()) {
            Task task = tasks.poll();
            System.out.println(task.name);
        }
    }
}
~~~

Kết quả:

~~~text
urgent-A
urgent-B
report
cleanup
~~~

**Vì sao thứ tự này được bảo đảm trong ví dụ?** Mức ưu tiên `1` được xếp trước `2`, `3`; khi cùng ưu tiên `1`, số `sequence = 1` được xếp trước `sequence = 2`. Mỗi tác vụ trong ví dụ có một số thứ tự duy nhất.

`sequence` cần được cấp tăng dần khi tác vụ được nhận vào. Nếu ứng dụng đa luồng tạo tác vụ, việc cấp số thứ tự cũng phải bảo đảm an toàn luồng và tính duy nhất. Không suy ra "ổn định FIFO" từ bản thân `PriorityQueue`; chính **comparator** đã định nghĩa quy tắc phụ.

## 9. Duyệt PriorityQueue không tương đương lấy theo ưu tiên

Một nhầm lẫn phổ biến là cho rằng khi lặp bằng `for-each`, `iterator()` hoặc `toArray()`, các phần tử sẽ xuất hiện theo đúng thứ tự ưu tiên.

~~~java
PriorityQueue<Integer> values = new PriorityQueue<Integer>();

values.offer(40);
values.offer(10);
values.offer(30);
values.offer(20);

// Không dựa vào thứ tự của vòng lặp:
for (Integer value : values) {
    System.out.println(value);
}
~~~

**Java không cam kết iterator của `PriorityQueue` duyệt các phần tử theo thứ tự đã sắp xếp.** Tương tự, `toArray()` không trả về mảng đã được sắp xếp theo comparator.

Heap chỉ duy trì quan hệ **cha trước con**, đủ để đọc gốc nhanh, chứ không giữ toàn bộ cấu trúc ở thứ tự tuyến tính.

### Cách đúng để lấy ra từng phần tử theo ưu tiên

Nếu được phép tiêu thụ hàng đợi:

~~~java
while (!values.isEmpty()) {
    System.out.println(values.poll());
}
// Theo thứ tự: 10, 20, 30, 40.
~~~

Nếu cần **giữ nguyên hàng đợi ban đầu**, tạo một bản sao trước rồi lấy từ bản sao:

~~~java
PriorityQueue<Integer> original = new PriorityQueue<Integer>();
original.offer(40);
original.offer(10);
original.offer(30);
original.offer(20);

PriorityQueue<Integer> snapshot =
    new PriorityQueue<Integer>(original);

while (!snapshot.isEmpty()) {
    System.out.println(snapshot.poll());
}

System.out.println(original.size()); // 4
~~~

Constructor `PriorityQueue(Collection<? extends E>)` chấp nhận `PriorityQueue` nguồn. Với nguồn thực sự là `PriorityQueue`, quy tắc so sánh tương ứng được giữ lại. Bản sao tạo ra chứa các tham chiếu phần tử hiện có; đây là bản sao cấu trúc hàng đợi, không phải sao chép sâu mỗi đối tượng.

Lấy bằng `poll()` trên bản sao là cách rõ ràng để có chuỗi đã sắp xếp mà vẫn giữ nguyên cấu trúc gốc. Chi phí lấy hết `n` phần tử bằng cách này có bậc `O(n log n)`.

## 10. Độ phức tạp thời gian và bộ nhớ

Với `n` phần tử trong một `PriorityQueue` dựa trên binary heap:

| Thao tác | Chi phí thường dùng để phân tích | Giải thích |
|---|---|---|
| `offer(e)` / `add(e)` | `O(log n)` | Thêm cuối rồi đẩy lên |
| `peek()` / `element()` | `O(1)` | Đọc gốc của heap |
| `poll()` / `remove()` | `O(log n)` | Lấy gốc, đẩy phần tử thay thế xuống |
| `contains(x)` | `O(n)` | Có thể phải tìm tuyến tính |
| `remove(Object x)` | `O(n)` | Tìm phần tử; sau đó sửa heap |
| `size()` | `O(1)` | Đọc số lượng phần tử |
| Duyệt toàn bộ bằng iterator | `O(n)` | Thăm các phần tử nhưng **không theo ưu tiên** |
| Lấy hết bằng `poll()` | `O(n log n)` | `n` lần lấy đầu |
| Tạo heap từ collection | `O(n)` cho xây heap từ dữ liệu đầu vào | Có thể heapify từ các phần tử |

`PriorityQueue` thường dùng **`O(n)` bộ nhớ** cho `n` phần tử, ngoài chính các đối tượng được tham chiếu. Bảng thể hiện bậc độ phức tạp, không phải cam kết thời gian tuyệt đối; comparator đắt đỏ hoặc tải hệ thống lớn vẫn ảnh hưởng thời gian thực tế.

### Vì sao không dùng heap khi cần tìm kiếm tùy ý liên tục?

Heap rất nhanh khi cần **phần tử đầu ưu tiên**, nhưng tìm một phần tử theo ID hoặc xóa phần tử ở vị trí bất kỳ thường cần duyệt. Nếu ứng dụng liên tục hỏi “tác vụ mã X đang ở đâu?”, `PriorityQueue` đơn độc có thể không phải cấu trúc tối ưu.

Một thiết kế có thể dùng thêm `Map` tra cứu ID. Tuy nhiên, map này không tự giúp xóa phần tử khỏi heap trong thời gian hằng số bằng API chuẩn `PriorityQueue`; cần thiết kế cơ chế cập nhật nhất quán với heap hoặc chiến lược đánh dấu vô hiệu phù hợp.

## 11. Không tự thay đổi dữ liệu dùng để tính ưu tiên

Giả sử phần tử trong heap có trường `priority` và comparator dùng trường đó để so sánh. Nếu thay đổi trường sau khi đã thêm đối tượng, heap **không tự sắp xếp lại**.

~~~java
class MutableTask {
    int priority;

    MutableTask(int priority) {
        this.priority = priority;
    }
}
~~~

Nếu một `MutableTask` đang nằm trong heap bị đổi từ ưu tiên `5` thành `1`, phần tử đó không được bảo đảm nhảy lên gốc ngay. Các thao tác trên hàng đợi có thể cho kết quả trái với thứ tự ưu tiên mà ứng dụng tưởng là đang có.

**Thiết kế nên ưu tiên:** các trường tham gia comparator là `final` và không thay đổi trong suốt thời gian phần tử nằm trong heap.

Khi cần đổi mức ưu tiên, các lựa chọn thường gặp là:

1. **Xóa phần tử, tạo phần tử mới với ưu tiên mới rồi thêm lại.** Với API chuẩn, `remove(Object)` tìm tuyến tính, nên một lần cập nhật không mặc nhiên có chi phí `O(log n)`.
2. **Dùng cơ chế phiên bản hoặc đánh dấu vô hiệu:** thêm một bản ghi mới và bỏ qua bản ghi cũ khi lấy ra. Cách này cần kiểm tra phiên bản/ID và chiến lược dọn bản ghi cũ.
3. **Chọn cấu trúc khác** nếu nghiệp vụ thường xuyên cần thao tác giảm khóa (*decrease-key*) hoặc thay đổi độ ưu tiên theo ID.

Không nên dựa vào việc gọi `peek()` hoặc `size()` để kích hoạt heap tự sắp xếp lại. Chúng không có hợp đồng cập nhật vị trí của những đối tượng đã bị sửa.

### Dữ liệu thời gian thực cũng cần chú ý

Một comparator dựa vào `System.currentTimeMillis()` để thứ tự giữa các phần tử thay đổi theo thời gian mà không cập nhật heap có thể dẫn đến thứ tự không nhất quán. Hãy gắn một **giá trị ưu tiên ổn định khi chèn** (ví dụ hạn chót cụ thể) hoặc sử dụng một cấu trúc/luồng xử lý phù hợp với yêu cầu chờ theo thời gian.

`PriorityQueue` chọn phần tử theo thứ tự ưu tiên; nó **không tự chờ đến hạn thực thi**. Với tác vụ cần chờ tới thời điểm sẵn sàng, có thể nghiên cứu `DelayQueue` trong `java.util.concurrent` theo đúng hợp đồng của bài toán.

## 12. Phần tử null, trùng nhau và lỗi so sánh

### Không chấp nhận null

~~~java
PriorityQueue<String> names = new PriorityQueue<String>();

names.offer("An");
// names.offer(null); // NullPointerException
~~~

Vì `peek` và `poll` dùng `null` để báo hàng đợi rỗng, `null` không thể là phần tử hợp lệ trong `PriorityQueue`.

### Chấp nhận phần tử bằng nhau hoặc đồng hạng

~~~java
PriorityQueue<Integer> numbers = new PriorityQueue<Integer>();

numbers.offer(4);
numbers.offer(4);
numbers.offer(1);

System.out.println(numbers.size()); // 3
System.out.println(numbers.poll()); // 1
System.out.println(numbers.poll()); // 4
System.out.println(numbers.poll()); // 4
~~~

`PriorityQueue` không phải `Set`. Giá trị trùng có thể xuất hiện nhiều lần; thứ tự tương đối giữa các đối tượng đồng hạng không được bảo đảm.

### Phải so sánh được

Nếu không cung cấp comparator, kiểu phần tử phải có thứ tự tự nhiên phù hợp. Với các đối tượng nghiệp vụ không triển khai `Comparable`, cần chọn comparator rõ ràng. Không đưa các kiểu không thể so sánh lẫn nhau vào cùng hàng đợi rồi kỳ vọng Java tự quyết định ưu tiên.

### Chi tiết về `equals` và comparator

`contains(x)` và `remove(Object x)` tìm theo **`equals`**, trong khi vị trí ưu tiên được xác định bởi **`compareTo` hoặc `Comparator.compare`**.

Hai đối tượng có thể cùng ưu tiên theo comparator (kết quả so sánh `0`) nhưng **không bằng nhau theo `equals`**. Khi đó:

- Cả hai vẫn có thể ở trong hàng đợi.
- Không có bảo đảm phần tử nào trong nhóm đồng hạng sẽ được lấy trước.
- `remove(x)` dựa vào điều kiện bằng nhau của đối tượng cần xóa, không phải đơn thuần tìm phần tử có cùng mức ưu tiên.

Do vậy, thiết kế `equals` theo danh tính hoặc nội dung nghiệp vụ và thiết kế comparator theo quy tắc ưu tiên cần có chủ đích riêng.

## 13. PriorityQueue trong mã đa luồng

`PriorityQueue` **không thread-safe**. Không cho nhiều luồng cùng thêm/xóa trên cùng một instance mà không có cơ chế phối hợp an toàn.

Khi cần nhiều luồng làm việc với hàng đợi ưu tiên, Java cung cấp **`PriorityBlockingQueue`** trong `java.util.concurrent` (từ Java 5). Ví dụ giới thiệu ngắn:

~~~java
import java.util.concurrent.PriorityBlockingQueue;

PriorityBlockingQueue<Integer> queue =
    new PriorityBlockingQueue<Integer>();

queue.offer(30);
queue.offer(10);

Integer first = queue.take(); // 10; chờ nếu hàng đợi đang rỗng
~~~

Ví dụ đặt trong phương thức đã khai báo `throws InterruptedException` hoặc xử lý ngoại lệ này. `PriorityBlockingQueue` có thứ tự ưu tiên tương tự, nhưng cung cấp hành vi luồng an toàn và phương thức `take()` chờ khi rỗng.

**Cẩn trọng:** `PriorityBlockingQueue` cũng là hàng đợi **không bị giới hạn dung lượng** theo cách thông thường; nó không tự tạo backpressure khi công việc đến nhanh hơn công việc xử lý. Với bài toán cần giới hạn công việc chờ, phải chọn chính sách và cấu trúc phù hợp.

Với chương trình đơn luồng, hoặc nơi dữ liệu luôn được bảo vệ bằng cùng một cơ chế đồng bộ, `PriorityQueue` vẫn là lựa chọn trực tiếp và gọn.

## 14. Tình huống thực tế: xử lý yêu cầu theo mức khẩn cấp

Giả sử một bộ phận vận hành nhận yêu cầu hỗ trợ, mỗi yêu cầu có mức khẩn cấp `1` (rất cao), `2` (cao), `3` (thông thường). Các yêu cầu cùng mức được xử lý theo thứ tự tiếp nhận.

Ta cần:

- Chọn mức khẩn cấp trước.
- Với cùng mức khẩn cấp, chọn yêu cầu được nhận sớm hơn.
- Giữ dữ liệu ưu tiên bất biến sau khi thêm.
- Không phụ thuộc vào thứ tự của iterator.

Đây chính là trường hợp dùng comparator hai tiêu chí đã minh họa, với trường `priority` và `sequence`.

Một ví dụ tổng hợp:

~~~java
import java.util.Comparator;
import java.util.PriorityQueue;
import java.util.Queue;

public class SupportTicketDemo {

    static final class Ticket {
        final String id;
        final int level;
        final long arrivalOrder;

        Ticket(String id, int level, long arrivalOrder) {
            if (id == null || level < 1 || level > 3 || arrivalOrder < 0) {
                throw new IllegalArgumentException("Ticket không hợp lệ");
            }
            this.id = id;
            this.level = level;
            this.arrivalOrder = arrivalOrder;
        }
    }

    static final Comparator<Ticket> PRIORITY_ORDER = new Comparator<Ticket>() {
        public int compare(Ticket left, Ticket right) {
            if (left.level < right.level) {
                return -1;
            }
            if (left.level > right.level) {
                return 1;
            }
            if (left.arrivalOrder < right.arrivalOrder) {
                return -1;
            }
            if (left.arrivalOrder > right.arrivalOrder) {
                return 1;
            }
            return 0;
        }
    };

    public static void main(String[] args) {
        Queue<Ticket> pending =
            new PriorityQueue<Ticket>(11, PRIORITY_ORDER);

        pending.offer(new Ticket("T-001", 3, 0));
        pending.offer(new Ticket("T-002", 1, 1));
        pending.offer(new Ticket("T-003", 2, 2));
        pending.offer(new Ticket("T-004", 1, 3));

        while (!pending.isEmpty()) {
            Ticket ticket = pending.poll();
            System.out.println(ticket.id + " (mức " + ticket.level + ")");
        }
    }
}
~~~

Đầu ra:

~~~text
T-002 (mức 1)
T-004 (mức 1)
T-003 (mức 2)
T-001 (mức 3)
~~~

Yêu cầu `T-002` được xử lý trước `T-004` vì có cùng mức `1` nhưng được tiếp nhận sớm hơn. Khi khác mức, mức khẩn cấp quyết định thứ tự trước khi xét thứ tự tiếp nhận.

Trong một hệ thống thực, mã xử lý ticket còn phải giải quyết tính duy nhất của `arrivalOrder`, lưu trữ bền vững nếu cần khôi phục sau lỗi, retry, quyền truy cập và vòng đời dữ liệu. `PriorityQueue` chỉ cung cấp **cấu trúc chọn phần tử ưu tiên kế tiếp**.

## 15. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng iterator duyệt theo ưu tiên | Hiển thị hoặc xử lý sai thứ tự | Dùng `poll()` trên hàng đợi hoặc bản sao |
| Cho rằng cùng ưu tiên sẽ FIFO | Đơn hàng/tác vụ đồng hạng có thể đảo thứ tự | Thêm `sequence` vào comparator |
| Thay đổi trường ưu tiên sau `offer` | Heap không tự sắp xếp lại | Giữ trường bất biến; xóa/thêm lại hoặc dùng chiến lược cập nhật |
| Dùng `a.priority - b.priority` | Có thể tràn `int` | So sánh bằng điều kiện hoặc API compare an toàn |
| Dùng `PriorityQueue` cho nhiều luồng không đồng bộ | Race condition, kết quả không tin cậy | Đồng bộ hoặc dùng cấu trúc concurrent phù hợp |
| Dùng `contains` liên tục và kỳ vọng `O(log n)` | Mất hiệu năng vì tìm kiếm tuyến tính | Đánh giá kết hợp map và cơ chế cập nhật |
| Tưởng `PriorityQueue` không cho phép trùng | Xử lý sai số lượng phần tử | Nhớ đây là queue, không phải set |
| Truyền `null` làm phần tử | `NullPointerException` | Không đưa `null` vào hàng đợi |
| Dựa vào số `11` trong constructor như giới hạn kích thước | Hàng đợi vẫn có thể lớn thêm | Tách yêu cầu giới hạn dung lượng khỏi initial capacity |
| Dùng `PriorityQueue` để chờ đến thời điểm định trước | Hàng đợi không tự trì hoãn theo đồng hồ | Xem cấu trúc chuyên cho delayed scheduling |

## 16. Bài tập tự kiểm tra

### Bài 1 — Dự đoán thứ tự `poll`

Cho chương trình:

~~~java
PriorityQueue<Integer> q = new PriorityQueue<Integer>();

q.offer(9);
q.offer(2);
q.offer(7);
q.offer(2);

while (!q.isEmpty()) {
    System.out.print(q.poll() + " ");
}
~~~

**Đáp án:** `2 2 7 9`. Queue dùng thứ tự tự nhiên tăng dần và chấp nhận giá trị trùng.

### Bài 2 — Phân biệt peek và poll

~~~java
PriorityQueue<String> names = new PriorityQueue<String>();

names.offer("B");
names.offer("A");

System.out.println(names.peek());
System.out.println(names.size());
System.out.println(names.poll());
System.out.println(names.size());
~~~

**Đáp án theo từng dòng:** `A`, `2`, `A`, `1`. `peek` chỉ đọc phần tử đầu, trong khi `poll` đọc và xóa nó.

### Bài 3 — Duyệt có sắp xếp hay không?

Cho `PriorityQueue<Integer>` chứa `5, 1, 4, 2`, một lập trình viên viết:

~~~java
for (Integer value : queue) {
    System.out.println(value);
}
~~~

Có thể kết luận đầu ra sẽ là `1, 2, 4, 5` không?

**Đáp án:** Không. `iterator` không bảo đảm thứ tự đã sắp xếp. Nếu muốn lấy số theo ưu tiên mà giữ queue gốc, tạo `new PriorityQueue<Integer>(queue)` rồi gọi `poll` trên bản sao.

### Bài 4 — Tạo max-heap

Viết `PriorityQueue<Integer>` để phần tử lớn nhất được lấy ra trước, sử dụng API phù hợp với Java 5.

**Gợi ý:**

~~~java
PriorityQueue<Integer> highest =
    new PriorityQueue<Integer>(11, java.util.Collections.reverseOrder());

highest.offer(4);
highest.offer(10);
highest.offer(7);

System.out.println(highest.poll()); // 10
~~~

### Bài 5 — Sửa comparator để tránh tràn số nguyên

Comparator sau có thể sai vì sao?

~~~java
public int compare(Job a, Job b) {
    return a.getPriority() - b.getPriority();
}
~~~

**Đáp án:** phép trừ `int` có thể tràn khi hai độ ưu tiên rất lớn và khác dấu, khiến kết quả đảo ngược thứ tự mong muốn. Hãy dùng ba nhánh so sánh `<`, `>`, `==` như ví dụ `JobQueueDemo` hoặc dùng `Integer.compare` khi sử dụng Java 7 trở lên.

### Bài 6 — Cùng mức ưu tiên và ổn định thứ tự

Ba yêu cầu có độ ưu tiên `1` và được nhận lần lượt theo `sequence` `10`, `11`, `12`. Chỉ so sánh trường `priority` có bảo đảm xử lý theo thứ tự đến không?

**Đáp án:** Không. Comparator phải xét tiếp `sequence` khi `priority` bằng nhau. Nếu `sequence` duy nhất và tăng theo thứ tự nhận, các yêu cầu đồng mức được lấy theo thứ tự đó.

### Bài 7 — Chọn cấu trúc phù hợp

Xem ba yêu cầu:

1. Luôn lấy số nhỏ nhất từ một tập đang tăng dần về kích thước.
2. Duyệt mọi phần tử theo đúng thứ tự đã thêm và xử lý FIFO.
3. Nhiều worker cần chờ tác vụ ưu tiên khi queue đang rỗng.

**Gợi ý:** (1) `PriorityQueue` theo thứ tự tự nhiên; (2) FIFO queue như `ArrayDeque`; (3) `PriorityBlockingQueue` nếu đặc tính unbounded và các quy tắc ưu tiên phù hợp với nghiệp vụ. Cả ba đều là công cụ còn hữu ích trong Java hiện đại, nhưng mỗi cấu trúc có hợp đồng khác nhau.

## 17. Ghi nhớ

`PriorityQueue` sử dụng **binary heap** để chọn nhanh phần tử **nhỏ nhất theo quy tắc so sánh**. Với min-heap, bất biến cốt lõi là nút cha không lớn hơn các nút con; điều này giúp `peek()` có chi phí `O(1)`, còn `offer()` và `poll()` thường có chi phí `O(log n)`. Heap **không** lưu toàn bộ phần tử theo thứ tự đã sắp xếp, nên không dựa vào `iterator()` hoặc `toArray()` để xử lý theo ưu tiên.

Khi dùng đối tượng nghiệp vụ, hãy định nghĩa comparator rõ ràng, ổn định, tránh tràn số, giữ các trường so sánh bất biến và bổ sung tiêu chí thứ hai nếu cần xử lý FIFO giữa các phần tử đồng hạng. `PriorityQueue` là lựa chọn hiệu quả cho xử lý ưu tiên trong một luồng; ứng dụng đa luồng, cần chờ theo thời gian hoặc cần giới hạn dung lượng phải chọn thêm cơ chế phù hợp với yêu cầu thực tế.
