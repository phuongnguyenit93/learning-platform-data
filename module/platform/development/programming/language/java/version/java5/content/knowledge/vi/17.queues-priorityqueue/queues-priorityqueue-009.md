# Độ phức tạp của thêm, lấy và tìm phần tử trong Queue và PriorityQueue

## 1. Mục tiêu bài học

Trong Java, `Queue<E>` biểu diễn một hợp đồng thao tác với hàng đợi; còn `PriorityQueue<E>` là một cách triển khai hàng đợi có thứ tự **ưu tiên** dựa trên heap. Hai khái niệm thường bị nhầm: gọi là “queue” không đồng nghĩa mọi thao tác đều có chi phí `O(1)`, và gọi là “priority queue” không đồng nghĩa có thể tìm bất kỳ phần tử nào bằng `O(log n)`.

Các câu hỏi thực tế:

- Nếu cần thêm hàng triệu tác vụ có độ ưu tiên, `offer` tốn bao nhiêu chi phí?
- Nếu chỉ cần biết tác vụ ưu tiên cao nhất, nên dùng `peek` hay `poll`?
- Nếu cần kiểm tra một tác vụ có đang ở hàng đợi hoặc hủy một tác vụ theo mã định danh, `contains` và `remove(Object)` có nhanh không?
- Khi nào nên chọn `PriorityQueue`, `ArrayDeque`, `TreeSet` hay một cấu trúc kết hợp?
- Khi có nhiều thread cùng thao tác thì độ phức tạp có còn là vấn đề duy nhất không?

Bài tập trung vào **độ phức tạp của thêm, lấy và tìm phần tử**, đồng thời phân biệt bảo đảm của giao diện và đặc tính của implementation. `PriorityQueue` cùng Generics và `Queue` trở thành nền tảng quan trọng từ Java 5, và các nguyên tắc này vẫn áp dụng cho Java hiện đại.

**Kết luận trước:** Với `java.util.PriorityQueue`, thông thường `offer/add` và `poll/remove()` có độ phức tạp heap `O(log n)`; `peek/element` và `size` là `O(1)`; `contains` và `remove(Object)` là `O(n)`. Chi phí mở rộng mảng bên dưới có thể làm một lần thêm cụ thể tốn thêm `O(n)`, nên cần hiểu phép phân tích theo mô hình amortized và đặc điểm cấp phát.

## 2. Đọc ký hiệu độ phức tạp đúng ngữ cảnh

Gọi `n` là số phần tử **hiện có** trong cấu trúc dữ liệu.

| Ký hiệu | Cách hiểu | Ví dụ |
|---|---|---|
| `O(1)` | Chi phí không tăng theo `n` trong mô hình phân tích | Đọc phần tử đầu heap bằng `peek()` |
| `O(log n)` | Chi phí tăng theo số mức của cây cân bằng | Đẩy phần tử lên/xuống trong binary heap |
| `O(n)` | Có thể phải duyệt lần lượt phần tử | Tìm phần tử theo `equals` |
| `O(n log n)` | Thường xuất hiện khi sắp xếp hoặc lần lượt rút `n` phần tử khỏi heap | Rút hết phần tử bằng `poll()` |

Đây là **độ phức tạp tiệm cận**, không phải thời gian thực tế đo bằng mili giây. Một comparator đắt, số lần cấp phát bộ nhớ, kích thước phần tử, cache CPU và GC đều ảnh hưởng thời gian chạy thực tế.

Khi nói `offer` của priority queue là `O(log n)`, ta đang phân tích phần **điều chỉnh heap**. Do `PriorityQueue` dùng cấu trúc lưu trữ có thể tăng dung lượng, một lần thêm đúng lúc phải mở rộng mảng có thể phải sao chép `O(n)` tham chiếu. Trong sử dụng thông thường, chi phí mở rộng này được phân bổ qua nhiều lần thêm; còn độ phức tạp heap của thao tác vẫn là `O(log n)`.

## 3. Queue là interface: không có bảng độ phức tạp chung cho mọi hàng đợi

Giao diện `java.util.Queue<E>` định nghĩa các thao tác thêm, lấy và xem phần tử ở đầu hàng đợi. Nó **không** quy định mọi implementation phải dùng linked list, mảng vòng hay heap.

```java
import java.util.ArrayDeque;
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> fifo = new ArrayDeque<>();
Queue<Integer> byPriority = new PriorityQueue<>();

fifo.offer(30);
fifo.offer(10);
fifo.offer(20);

byPriority.offer(30);
byPriority.offer(10);
byPriority.offer(20);

System.out.println(fifo.poll());       // 30: vào trước, ra trước
System.out.println(byPriority.poll()); // 10: nhỏ nhất theo thứ tự tự nhiên
```

Hai biến có cùng kiểu giao diện `Queue<Integer>`, nhưng **ngữ nghĩa thứ tự** và **độ phức tạp** của từng thao tác khác nhau.

- `ArrayDeque` phù hợp cho hàng đợi FIFO trong một thread, thao tác ở hai đầu với chi phí thường là `O(1)` amortized.
- `PriorityQueue` ưu tiên phần tử đứng đầu theo thứ tự tự nhiên hoặc `Comparator`, điều chỉnh heap theo `O(log n)`.
- Các implementation hàng đợi đồng thời như `PriorityBlockingQueue` có thêm đặc tính về đồng bộ và chờ dữ liệu.

**Nguyên tắc:** Muốn phân tích hiệu năng, cần biết implementation thực sự, không chỉ đọc tên interface `Queue`.

## 4. Sáu phương thức Queue dễ nhầm

`Queue` cung cấp ba cặp thao tác có ý nghĩa gần nhau nhưng khác khi thất bại:

| Nhu cầu | Phương thức báo tình trạng bằng giá trị | Phương thức ném exception khi thất bại |
|---|---|---|
| Thêm phần tử | `offer(e)` trả `boolean` | `add(e)` có thể ném `IllegalStateException` nếu bị giới hạn dung lượng và không thể thêm |
| Lấy và xóa đầu hàng đợi | `poll()` trả `null` nếu rỗng | `remove()` ném `NoSuchElementException` nếu rỗng |
| Chỉ xem đầu hàng đợi | `peek()` trả `null` nếu rỗng | `element()` ném `NoSuchElementException` nếu rỗng |

Với `PriorityQueue` không giới hạn dung lượng theo hợp đồng, `offer` và `add` có cùng hành vi thêm về mặt thứ tự heap; các lỗi không liên quan sức chứa, ví dụ phần tử không hợp lệ, vẫn có thể gây exception.

```java
import java.util.PriorityQueue;
import java.util.Queue;

Queue<Integer> queue = new PriorityQueue<>();

System.out.println(queue.peek()); // null
System.out.println(queue.poll()); // null

queue.offer(4);
queue.offer(1);
queue.offer(3);

System.out.println(queue.element()); // 1
System.out.println(queue.remove());  // 1
System.out.println(queue.poll());    // 3
```

**Đừng nhầm `remove()` không tham số với `remove(Object)`:** phương thức thứ nhất xóa **đầu hàng đợi**, phương thức thứ hai tìm và xóa **một phần tử bằng phép so sánh bằng nhau**. Hai thao tác có độ phức tạp rất khác nhau trong `PriorityQueue`.

## 5. PriorityQueue dùng binary heap, không phải danh sách đã sắp xếp

`PriorityQueue` của JDK được biểu diễn bằng **priority heap**. Với cách diễn giải phổ biến là min-heap:

- Giá trị ở **gốc** là phần tử đứng đầu theo thứ tự ưu tiên.
- Mỗi nút cha không đứng sau con của nó theo comparator: với thứ tự tự nhiên tăng dần, `parent <= child`.
- Không có yêu cầu mọi phần tử ở mức trên đều nhỏ hơn mọi phần tử ở mức dưới.
- Không có yêu cầu toàn bộ mảng lưu trữ được sắp xếp tăng dần.

Ví dụ một heap hợp lệ:

```text
                 2
             /       \
            5         4
           / \       / \
          9   7     8   6

Mảng biểu diễn heap có thể là:
[2, 5, 4, 9, 7, 8, 6]
```

Nhìn mảng sẽ thấy `5` nằm trước `4` dù `4` nhỏ hơn `5`. Điều này **không vi phạm heap property**, vì hai phần tử là anh em, không phải cha-con.

Với mảng heap đánh chỉ số từ 0, quan hệ chỉ số:

```text
parent(i)     = (i - 1) / 2  (lấy phần nguyên, i > 0)
leftChild(i)  = 2 * i + 1
rightChild(i) = 2 * i + 2
```

Cây gần đầy, cao khoảng `log2(n)`. Thêm hoặc rút gốc chỉ cần khôi phục tính chất heap dọc một đường lên/xuống có tối đa khoảng `O(log n)` mức, thay vì sắp xếp lại mọi phần tử.

**Điểm mấu chốt:** Heap tối ưu **truy xuất phần tử ưu tiên nhất**, không tối ưu **tìm một phần tử bất kỳ theo giá trị**.

## 6. Thêm phần tử: offer(e) và add(e) là O(log n) cho thao tác heap

Khi thêm một phần tử mới, heap thường đặt nó vào vị trí cuối rồi **đẩy lên** (*sift up*) nếu nó đứng trước nút cha theo `Comparator` hoặc `Comparable`.

Ví dụ:

```text
Heap ban đầu:
            2
          /   \
         5     4
        / \
       9   7

Thêm giá trị 1 ở cuối:
            2
          /   \
         5     4
        / \   /
       9   7 1

Đẩy 1 lên qua 4, rồi qua 2:
            1
          /   \
         5     2
        / \   /
       9   7 4
```

Trong tình huống xấu nhất, phần tử đi từ lá tới gốc: khoảng `O(log n)` lần so sánh/hoán đổi hoặc di chuyển tham chiếu.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();

pq.offer(9);
pq.offer(3);
pq.offer(7);
pq.offer(1);

System.out.println(pq.peek()); // 1
```

### 6.1. Phân biệt độ phức tạp heap với chi phí tăng dung lượng

`PriorityQueue` lưu phần tử trong một vùng chứa có thể tăng kích thước. Nếu tại lần `offer` nào đó vùng lưu trữ đã đầy, hệ thống cần cấp phát bộ nhớ lớn hơn và sao chép các tham chiếu trước khi sắp lại heap.

- **Điều chỉnh heap:** tối đa `O(log n)` phép so sánh trong mô hình comparator có chi phí hằng số.
- **Lần phải mở rộng mảng:** có thể thêm chi phí `O(n)` cho cấp phát/sao chép.
- **Nhiều lần thêm liên tiếp:** chi phí mở rộng được phân bổ qua chuỗi thao tác (*amortized*); thường phân tích `offer` theo `O(log n)`.

Đừng ghi “mọi lời gọi `offer` chắc chắn chạy `O(log n)` kể cả chi phí cấp phát”. Đối với hệ thống nhạy độ trễ, cần đo đạc và cân nhắc chọn dung lượng khởi tạo phù hợp:

```java
int expectedCount = 50_000;
PriorityQueue<Integer> pq = new PriorityQueue<>(expectedCount);
```

Đây là **initial capacity**, không phải giới hạn cứng về số phần tử. Nếu số phần tử vượt quá, queue vẫn có thể tiếp tục mở rộng.

## 7. Lấy phần tử ưu tiên nhất: poll() và remove() là O(log n)

Phần tử đứng đầu ở vị trí gốc. Khi gọi `poll()` hoặc `remove()` không tham số trên queue không rỗng, heap:

1. Lưu phần tử gốc để trả về.
2. Chuyển phần tử cuối vào vị trí gốc.
3. Giảm kích thước heap.
4. Đẩy phần tử mới ở gốc xuống theo nhánh có độ ưu tiên thích hợp (*sift down*) để khôi phục heap property.

```text
Trước khi poll:
            1
          /   \
         5     2
        / \   /
       9   7 4

Lấy 1, đưa 4 về gốc:
            4
          /   \
         5     2
        / \
       9   7

Đổi chỗ 4 và 2:
            2
          /   \
         5     4
        / \
       9   7
```

Chi phí sửa heap phụ thuộc chiều cao: `O(log n)`. Lấy `k` phần tử bằng `poll()` lặp lại có chi phí tối đa theo kích thước hiện tại là `O(k log n)`; lấy hết `n` phần tử khoảng `O(n log n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(9);
pq.offer(4);
pq.offer(1);
pq.offer(7);

while (!pq.isEmpty()) {
    System.out.println(pq.poll());
}
// 1
// 4
// 7
// 9
```

`poll()` **xóa** phần tử; đừng dùng để “xem thử” nếu tác vụ chưa sẵn sàng xử lý. Để xem mà không xóa, dùng `peek()`.

## 8. Chỉ xem đầu: peek() và element() là O(1)

Trong heap, phần tử ưu tiên nhất luôn ở gốc, tức phần tử đầu của vùng lưu trữ. Do đó `peek()` và `element()` không phải duyệt cây hay sắp xếp lại heap: chi phí truy xuất cơ bản là `O(1)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(20);
pq.offer(5);
pq.offer(12);

System.out.println(pq.peek()); // 5
System.out.println(pq.peek()); // 5, queue không đổi
System.out.println(pq.size()); // 3
System.out.println(pq.poll()); // 5, queue giảm còn 2
```

Cần nhớ:

- `peek()` trả `null` khi rỗng.
- `element()` ném `NoSuchElementException` khi rỗng.
- `size()` là `O(1)` vì queue duy trì số lượng phần tử.
- `isEmpty()` cũng là phép kiểm tra đơn giản, không cần tìm kiếm.

**Mẹo lựa chọn:** Khi cần liên tục kiểm tra mức ưu tiên cao nhất trước khi quyết định có thực thi hay không, hãy dùng `peek()`. Chỉ `poll()` khi thực sự quyết định lấy phần tử ra khỏi queue.

## 9. Tìm phần tử: contains(Object) là O(n)

Đây là phần dễ gây nhầm nhất. Một số người cho rằng heap là cây nhị phân nên tìm một giá trị phải mất `O(log n)`. Điều đó **không đúng** với heap.

Binary search tree giữ quan hệ thứ tự đủ mạnh để quyết định đi trái hay phải khi tìm khóa. Binary heap chỉ bảo đảm quan hệ **cha và con**, nên biết gốc nhỏ nhất **không** chỉ ra một giá trị tùy ý nằm trong nhánh nào.

Ví dụ heap:

```text
           1
         /   \
        3     2
       / \   / \
      8   7 6   5

Tìm 7:
- Gốc 1 không cho biết 7 nằm bên trái hay bên phải.
- Nút 3 không chỉ ra duy nhất nhánh có 7.
- Có thể cần kiểm tra từng phần tử.
```

Trong `PriorityQueue`, `contains(Object target)` tìm theo quan hệ `equals` với các phần tử trong queue. Trường hợp xấu nhất cần xem tối đa `n` phần tử: `O(n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<String> pq = new PriorityQueue<>();
pq.offer("urgent");
pq.offer("normal");
pq.offer("low");

System.out.println(pq.contains("normal")); // true
System.out.println(pq.contains("missing")); // false
```

**Thực tế:** Nếu mỗi request đều gọi `contains` trên queue có hàng trăm nghìn phần tử, độ phức tạp tuyến tính có thể trở thành điểm nghẽn ngay cả khi `offer` và `poll` khá nhanh.

### 9.1. contains dùng equals, không phải comparator để tìm khóa

`Comparator` hoặc `Comparable` quyết định **thứ tự ưu tiên**. Trong khi đó, `contains` và `remove(Object)` tìm đối tượng theo **bằng nhau**, thông thường dựa vào `equals`; chúng không thực hiện tìm kiếm có thứ tự theo comparator.

Ví dụ hai tác vụ có cùng priority nhưng mã khác nhau là **hai đối tượng khác nhau**:

```java
record Task(String id, int priority) {}

PriorityQueue<Task> pq = new PriorityQueue<>(
        java.util.Comparator.comparingInt(Task::priority));

pq.offer(new Task("A", 10));
pq.offer(new Task("B", 10));

System.out.println(pq.contains(new Task("A", 10))); // true
System.out.println(pq.contains(new Task("C", 10))); // false
```

Ở đây `record` (Java 16+) sinh `equals` dựa trên các thành phần `id` và `priority`. Đoạn code minh họa được thiết kế cho Java hiện đại, không phải source Java 5. Ngay cả khi comparator coi hai tác vụ là ngang nhau theo `priority`, `contains` vẫn phân biệt chúng nhờ `equals`.

## 10. Xóa đầu khác xóa một phần tử bất kỳ

Tên `remove` dễ gây nhầm vì có hai chữ ký:

| Cú pháp | Mục đích trên PriorityQueue | Độ phức tạp heap điển hình |
|---|---|---|
| `remove()` | Xóa và trả về **đầu queue** | `O(log n)`; ném exception nếu rỗng |
| `poll()` | Xóa và trả về **đầu queue** | `O(log n)`; trả `null` nếu rỗng |
| `remove(Object value)` | Tìm và xóa **một phần tử bằng value** | `O(n)` |
| `contains(Object value)` | Tìm theo bằng nhau, không xóa | `O(n)` |

Khi thực hiện `remove(Object)`:

1. Cấu trúc phải **tìm phần tử** (có thể `O(n)`).
2. Khi thấy vị trí, nó thay bằng một phần tử phù hợp và sửa heap (`O(log n)`).
3. Tổng chi phí `O(n + log n) = O(n)`.

```java
import java.util.PriorityQueue;

PriorityQueue<Integer> pq = new PriorityQueue<>();
pq.offer(8);
pq.offer(2);
pq.offer(5);
pq.offer(9);

boolean removed = pq.remove(Integer.valueOf(8));
System.out.println(removed);   // true
System.out.println(pq.peek()); // 2

int head = pq.remove();        // Xóa đầu queue, không phải tìm giá trị 8.
System.out.println(head);      // 2
```

**Cảnh báo về overload:** `remove(Integer.valueOf(8))` thể hiện rõ ý định xóa **giá trị 8**. Với `PriorityQueue<Integer>`, `remove(8)` cũng chọn `remove(Object)` vì không có phương thức `remove(int index)`; nhưng với API như `List<Integer>`, cách viết `remove(8)` lại có thể được hiểu là xóa theo chỉ số. Viết rõ khi dạy hoặc sửa mã giúp tránh nhầm lẫn giữa các collection.

Nếu nhu cầu hủy tác vụ theo ID diễn ra liên tục, chỉ dùng `PriorityQueue` thường chưa đủ.

## 11. Bảng tổng hợp độ phức tạp PriorityQueue

Giả sử `n` là số phần tử và phép so sánh có chi phí hằng số trong mô hình thông thường.

| Thao tác | Độ phức tạp điển hình | Giải thích |
|---|---|---|
| `offer(e)`, `add(e)` | `O(log n)` cho heap | `sift up`; đôi khi thêm chi phí `O(n)` do mở rộng mảng |
| `poll()`, `remove()` | `O(log n)` | Rút gốc, `sift down` |
| `peek()`, `element()` | `O(1)` | Truy cập gốc |
| `size()`, `isEmpty()` | `O(1)` | Đọc trạng thái kích thước |
| `contains(o)` | `O(n)` | Tìm theo `equals` |
| `remove(o)` | `O(n)` | Duyệt tìm cộng sửa heap |
| Duyệt bằng iterator | `O(n)` cho một lượt duyệt | **Không bảo đảm thứ tự ưu tiên** |
| Lấy hết bằng `poll()` | `O(n log n)` | Lấy lần lượt và sửa heap |
| Xây heap từ `n` phần tử đã có bằng thuật toán heapify | `O(n)` | Điều chỉnh từ các nút trong lên, khác với thêm từng phần tử |

**Lưu ý về xây dựng heap:** Khi thuật toán *bottom-up heapify* dùng được, việc tạo heap từ mảng/collection đã có đạt `O(n)`. Một loạt `n` lần `offer` độc lập thường được đánh giá `O(n log n)`. Độ phức tạp của các constructor cụ thể còn phụ thuộc đường khởi tạo và nguồn dữ liệu, nên hãy kiểm tra API nếu tối ưu khâu khởi tạo là yêu cầu quan trọng.

Độ phức tạp bộ nhớ của một `PriorityQueue` chứa `n` phần tử là `O(n)` tham chiếu và vùng cấp phát cho heap, chưa tính bộ nhớ của chính các đối tượng được queue tham chiếu.

## 12. So sánh PriorityQueue với ArrayDeque và một cấu trúc có thứ tự

| Cấu trúc | `offer/add` ở vị trí phù hợp | Lấy đầu | `peek` | Tìm tùy ý | Tình huống phù hợp |
|---|---|---|---|---|---|
| `PriorityQueue` | `O(log n)` cho heap | `O(log n)` | `O(1)` | `O(n)` | Liên tục lấy phần tử ưu tiên nhất |
| `ArrayDeque` dùng như FIFO | `O(1)` amortized | `O(1)` amortized | `O(1)` | `O(n)` | Hàng đợi vào trước ra trước |
| `TreeSet` | `O(log n)` | Lấy+xóa nhỏ nhất bằng `pollFirst()`: `O(log n)` | `first()`: `O(log n)` | `O(log n)` theo thứ tự so sánh | Cần tập có thứ tự và tra cứu/xóa theo khóa |

**Không coi các cấu trúc trên là hoàn toàn thay thế cho nhau:**

- `TreeSet` là `Set`: nếu comparator coi hai phần tử bằng nhau (`compare(a,b) == 0`), phần tử thứ hai **không được thêm như một bản ghi khác**. `PriorityQueue` cho phép nhiều phần tử có cùng độ ưu tiên.
- `TreeSet.contains` dùng logic so sánh theo `Comparator`/`Comparable`, không nhất thiết là `equals`, vì vậy comparator cần được thiết kế nhất quán với ý nghĩa duy nhất của khóa.
- `ArrayDeque` là lựa chọn thường hợp lý khi chỉ cần FIFO, không cần ưu tiên.
- Cả `PriorityQueue` và `ArrayDeque` thông thường đều **không thread-safe** khi nhiều thread thay đổi cùng queue mà không có phối hợp.

Đừng dùng `TreeSet` chỉ vì bảng có `contains = O(log n)` nếu bài toán cần lưu nhiều task có cùng priority mà chưa có quy tắc phân biệt ID.

## 13. Ví dụ thực tế: hàng đợi tác vụ theo mức ưu tiên

Xét tác vụ có mã và mức ưu tiên, quy ước số **càng lớn** thì mức ưu tiên càng cao. `PriorityQueue` mặc định lấy **phần tử nhỏ nhất**, vì vậy cần comparator đảo chiều.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class TaskQueueDemo {
    record WorkItem(String id, int priority) {}

    public static void main(String[] args) {
        PriorityQueue<WorkItem> queue = new PriorityQueue<>(
                Comparator.comparingInt(WorkItem::priority).reversed());

        queue.offer(new WorkItem("report", 3));
        queue.offer(new WorkItem("incident", 10));
        queue.offer(new WorkItem("backup", 1));

        System.out.println(queue.peek().id()); // incident

        while (!queue.isEmpty()) {
            WorkItem next = queue.poll();
            System.out.println(next.id() + ": " + next.priority());
        }
        // incident: 10
        // report: 3
        // backup: 1
    }
}
```

Bản demo dùng `record` (Java 16+) để tạo đối tượng tác vụ bất biến. Nếu chỉ học API Java 5, có thể thay bằng class với các trường `private final`. Cơ chế `PriorityQueue` và các độ phức tạp không đổi.

**Không hiểu sai:** comparator đảo chiều thay đổi **phần tử đứng đầu**, chứ không biến `contains` thành phép tìm theo chỉ số hay làm `offer` giảm xuống `O(1)`.

### 13.1. Comparator quyết định “ưu tiên nhất” là gì

- `new PriorityQueue<Integer>()`: đầu queue là **số nhỏ nhất**.
- `new PriorityQueue<>(Comparator.reverseOrder())`: đầu queue là **số lớn nhất**.
- `new PriorityQueue<>(Comparator.comparingInt(WorkItem::priority))`: đầu queue là task có `priority` nhỏ nhất.
- `...reversed()`: đầu queue là task có `priority` lớn nhất.

Mỗi lần gọi `offer` hoặc `poll` có thể thực hiện nhiều phép so sánh theo comparator. Nếu comparator truy cập mạng, đọc file hoặc thực hiện phép tính đắt, chi phí thực tế sẽ không còn gần với phép phân tích `O(log n)` theo số lần so sánh đơn giản. Comparator nên **nhanh, ổn định, xác định và ít tác dụng phụ**.

## 14. Phần tử có cùng độ ưu tiên: không bảo đảm FIFO

`PriorityQueue` **không phải hàng đợi ổn định** theo nghĩa cùng mức ưu tiên thì luôn ra theo đúng thứ tự thêm vào. Khi comparator cho kết quả bằng nhau đối với hai phần tử, JDK không bảo đảm phần tử nào sẽ đứng đầu.

```java
import java.util.Comparator;
import java.util.PriorityQueue;

record Job(String id, int priority) {}

PriorityQueue<Job> jobs = new PriorityQueue<>(
        Comparator.comparingInt(Job::priority));

jobs.offer(new Job("first", 2));
jobs.offer(new Job("second", 2));

// Không được khẳng định jobs.poll().id() luôn là "first".
```

Nếu yêu cầu nghiệp vụ **ưu tiên trước, FIFO trong cùng ưu tiên**, hãy thêm khóa phụ tăng dần:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

public class StablePriorityDemo {
    record Job(String id, int priority, long order) {}

    public static void main(String[] args) {
        Comparator<Job> byPriorityThenOrder =
                Comparator.comparingInt(Job::priority)
                          .reversed()
                          .thenComparingLong(Job::order);

        PriorityQueue<Job> jobs = new PriorityQueue<>(byPriorityThenOrder);
        jobs.offer(new Job("first", 5, 1L));
        jobs.offer(new Job("second", 5, 2L));
        jobs.offer(new Job("urgent", 9, 3L));

        while (!jobs.isEmpty()) {
            System.out.println(jobs.poll().id());
        }
        // urgent
        // first
        // second
    }
}
```

Trong ứng dụng thực, `order` cần duy nhất và tăng theo thứ tự nhận tác vụ để giữ được đặc tính FIFO khi hòa điểm; nếu nhiều thread cùng tạo số thứ tự, có thể dùng `AtomicLong` hoặc cơ chế đồng bộ phù hợp.

Thêm khóa phụ không thay đổi bản chất chi phí heap `O(log n)`, miễn comparator chạy trong thời gian hằng số.

## 15. Duyệt và in PriorityQueue không đồng nghĩa danh sách đã sắp xếp

Một lỗi phổ biến:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(7);
queue.offer(1);
queue.offer(5);
queue.offer(3);

for (Integer item : queue) {
    System.out.println(item);
}
```

**Không được suy ra** vòng `for-each` luôn in `1, 3, 5, 7`. Iterator của `PriorityQueue` **không bảo đảm đi theo thứ tự ưu tiên**. Các thứ tự khác nhau có thể xuất hiện tùy cấu trúc heap.

Muốn xử lý theo thứ tự ưu tiên, dùng `poll`:

```java
while (!queue.isEmpty()) {
    System.out.println(queue.poll());
}
```

Nhưng thao tác này **làm rỗng queue**. Nếu cần giữ nguyên queue, có hai cách đơn giản:

**Cách A — sao chép queue rồi poll bản sao:**

```java
PriorityQueue<Integer> copy = new PriorityQueue<>(queue);
while (!copy.isEmpty()) {
    System.out.println(copy.poll());
}
```

**Cách B — sao chép phần tử ra List và sắp xếp bằng comparator tương ứng:**

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> sorted = new ArrayList<>(queue);
sorted.sort(queue.comparator()); // null nghĩa là thứ tự tự nhiên.

System.out.println(sorted);
```

`List.sort` có từ Java 8, vẫn phù hợp với Java hiện đại. Cả hai cách đều có thêm bộ nhớ khoảng `O(n)` và chi phí sắp thứ tự khoảng `O(n log n)`. Với comparator tùy biến, hãy dùng đúng comparator của queue để biểu diễn cùng ưu tiên; thứ tự các phần tử hòa điểm vẫn không được tự bảo đảm.

## 16. Khi phải tìm hoặc hủy một task theo ID rất thường xuyên

Giả sử một scheduler nội bộ có queue chứa một triệu task. Bên ngoài gửi yêu cầu hủy theo ID hàng nghìn lần mỗi giây.

Nếu chỉ dùng `PriorityQueue<Task>`:

```java
Task target = new Task("job-123", 10);
boolean found = queue.contains(target); // O(n)
boolean removed = queue.remove(target); // O(n)
```

Ví dụ giả định `Task` có `equals/hashCode` nhất quán với ý nghĩa khóa cần tìm. Nếu là một class thường không override `equals`, việc tạo `new Task(...)` sẽ không tự khớp phần tử cũ.

Khi yêu cầu **tra cứu theo ID** thường xuyên, có thể kết hợp:

- `PriorityQueue` để lấy task ưu tiên nhất.
- `HashMap<ID, Task>` để tra cứu task theo ID trong `O(1)` trung bình.

Nhưng chỉ thêm `HashMap` **không khiến `queue.remove(task)` thành `O(1)`**: heap vẫn phải tìm vị trí trong cấu trúc riêng của nó. Cần thêm chiến lược phù hợp.

### 16.1. Phương án A: lazy invalidation (đánh dấu hết hiệu lực)

Thay vì xóa ngay khỏi heap, lưu trạng thái task còn hợp lệ trong map. Mỗi phần tử heap có một `version` hoặc mã định danh duy nhất. Khi cần hủy hay cập nhật:

1. Cập nhật map để bản ghi cũ trở thành **stale**.
2. Không quét heap tìm và xóa bản ghi cũ.
3. Khi `peek/poll` nhìn thấy bản ghi hết hiệu lực ở đầu, bỏ nó bằng `poll` rồi tiếp tục.
4. Khi thêm bản ghi mới, dùng `offer` với khóa ưu tiên đã cập nhật.

Một mẫu rút gọn cho tác vụ có `id` duy nhất:

```java
import java.util.Comparator;
import java.util.HashMap;
import java.util.Map;
import java.util.PriorityQueue;

public class LazyTaskQueue {
    record Entry(String id, int priority, long version) {}

    private final PriorityQueue<Entry> heap = new PriorityQueue<>(
            Comparator.comparingInt(Entry::priority)
                      .reversed()
                      .thenComparingLong(Entry::version));

    private final Map<String, Long> currentVersion = new HashMap<>();
    private long nextVersion = 0;

    public void upsert(String id, int priority) {
        long version = ++nextVersion;
        currentVersion.put(id, version);
        heap.offer(new Entry(id, priority, version));
    }

    public void cancel(String id) {
        currentVersion.remove(id);
    }

    public Entry pollValid() {
        while (!heap.isEmpty()) {
            Entry candidate = heap.poll();
            Long expected = currentVersion.get(candidate.id());

            if (expected != null
                    && expected.longValue() == candidate.version()) {
                currentVersion.remove(candidate.id());
                return candidate;
            }
        }
        return null;
    }
}
```

Ví dụ sử dụng:

```java
LazyTaskQueue queue = new LazyTaskQueue();
queue.upsert("A", 2);
queue.upsert("B", 5);
queue.upsert("A", 8); // Bản A(priority=2) cũ hết hiệu lực.
queue.cancel("B");

System.out.println(queue.pollValid().id()); // A với priority=8
System.out.println(queue.pollValid());      // null
```

Ưu điểm: `cancel` chỉ cập nhật map, và `upsert` thêm vào heap theo `O(log n)` (cộng thao tác map trung bình `O(1)`). Các phần tử stale được loại bỏ dần khi xuất hiện ở đầu.

Giới hạn quan trọng:

- Heap có thể tạm chứa **nhiều bản ghi stale**, nên `heap.size()` không nhất thiết bằng số task đang hợp lệ.
- Một lần `pollValid` có thể bỏ nhiều bản ghi stale, không còn `O(log n)` cho mọi lời gọi riêng lẻ.
- Cần chiến lược dọn định kỳ/tái tạo heap nếu tỉ lệ stale tăng cao.
- Ví dụ chỉ dành cho **một thread**; sử dụng đồng thời cần đồng bộ phù hợp.
- `nextVersion` giả định không tràn `long` trong vòng đời ví dụ; hệ thống tồn tại rất lâu cần chính sách ID/version an toàn.

Đây là giải pháp thiết kế dựa trên heap thường gặp, **không** phải tính năng có sẵn của `PriorityQueue`.

### 16.2. Phương án B: indexed heap nếu cần cập nhật/xóa thật sự nhanh

Một cấu trúc chuyên biệt có thể duy trì:

- Mảng heap chứa task.
- `Map<ID, Integer>` trỏ từ ID tới vị trí trong heap.
- Mỗi lần đổi chỗ hai nút, cập nhật lại hai vị trí trong map.

Khi đó có thể tra ID trung bình `O(1)`, xóa phần tử đã biết vị trí với phần sửa heap `O(log n)`, và cập nhật priority theo `O(log n)`. Nhưng Java `PriorityQueue` chuẩn **không cung cấp API cập nhật chỉ số nội bộ**. Muốn làm thế phải dùng thư viện phù hợp hoặc tự cài đặt, kiểm thử cẩn thận invariant và trường hợp trùng ID.

## 17. Đổi độ ưu tiên của đối tượng đang ở trong heap là sai lầm khó thấy

`PriorityQueue` **không tự tổ chức lại heap** khi một trường bên trong phần tử thay đổi.

Ví dụ gây sai thứ tự:

```java
import java.util.Comparator;
import java.util.PriorityQueue;

class MutableJob {
    final String id;
    int priority;

    MutableJob(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

PriorityQueue<MutableJob> queue = new PriorityQueue<>(
        Comparator.comparingInt(job -> job.priority));

MutableJob first = new MutableJob("A", 10);
MutableJob second = new MutableJob("B", 20);

queue.offer(first);
queue.offer(second);

second.priority = 1; // Không kích hoạt sift up!
System.out.println(queue.peek().id);
// Không được kỳ vọng chắc chắn là "B"; heap có thể chưa được sửa.
```

Heap property được duy trì **khi thao tác với queue**, không phải tự cập nhật theo thay đổi của mọi đối tượng có thể chỉnh sửa.

Để tránh:

1. Ưu tiên **khóa ưu tiên bất biến**, ví dụ `record WorkItem(String id, int priority)`.
2. Khi cần thay đổi priority, có thể `remove(old)` rồi `offer(updated)`, nhưng `remove(Object)` có chi phí `O(n)`.
3. Nếu cập nhật nhiều, cân nhắc **lazy invalidation** hoặc **indexed heap**.
4. Không dùng comparator phụ thuộc vào giá trị tự thay đổi theo thời gian, trạng thái mạng hoặc dữ liệu mutable bên ngoài mà không xây lại heap.

Đây là vấn đề về **tính đúng đắn**, không chỉ hiệu năng: một tác vụ ưu tiên cao có thể không được lấy ra đúng lúc.

## 18. Giới hạn khác ảnh hưởng lựa chọn cấu trúc

### 18.1. Không chấp nhận null

`PriorityQueue` không cho phép phần tử `null`. Dùng `null` làm “không có công việc” chỉ là tín hiệu trả về từ `peek` và `poll` khi rỗng, không phải một phần tử hợp lệ:

```java
PriorityQueue<String> queue = new PriorityQueue<>();

// Ném NullPointerException:
// queue.offer(null);
```

### 18.2. Phần tử phải so sánh được

Nếu không truyền comparator, các phần tử phải tương thích với thứ tự tự nhiên (`Comparable`). Khi chúng không so sánh được, phép thêm có thể gây `ClassCastException`.

```java
record Event(String id, int priority) {}

PriorityQueue<Event> queue = new PriorityQueue<>(
        java.util.Comparator.comparingInt(Event::priority));

queue.offer(new Event("A", 2)); // Hợp lệ nhờ comparator.
```

### 18.3. Không thread-safe

`PriorityQueue` chuẩn không được thiết kế để nhiều thread cùng thay đổi không có đồng bộ. Khi nhiều producer/consumer thao tác đồng thời, cân nhắc `java.util.concurrent.PriorityBlockingQueue` hoặc một cơ chế điều phối phù hợp.

`PriorityBlockingQueue` hỗ trợ thứ tự ưu tiên và thao tác đồng thời, nhưng là **hàng đợi về mặt logic không giới hạn dung lượng**. Nó không tự cung cấp backpressure bằng giới hạn kích thước, nên ứng dụng có tải lớn cần cơ chế kiểm soát tốc độ và bộ nhớ riêng.

Nếu bài toán chỉ cần **FIFO concurrent**, các `BlockingQueue` khác có thể phù hợp hơn. Nếu cần **tác vụ chạy ở thời điểm trong tương lai**, hãy đánh giá `ScheduledThreadPoolExecutor`; `PriorityQueue` một mình chỉ chọn thứ tự phần tử, không tự theo dõi thời điểm hay tự chạy task.

### 18.4. Độ phức tạp không nói hết chi phí

- Comparator phức tạp có thể làm tăng chi phí mỗi `sift`.
- Tác vụ có cùng ưu tiên chưa chắc được xử lý FIFO.
- Mảng heap có thể tăng dung lượng, làm đột biến chi phí một lần thêm.
- Heap có nhiều phần tử stale có thể tốn bộ nhớ và tạo nhiều lần `poll` để dọn.
- Tần suất gọi `contains/remove(Object)` lớn có thể chi phối tổng chi phí, dù `offer/poll` là logarit.

## 19. Đọc số liệu Big-O một cách có ý nghĩa

Giả sử có một queue với khoảng một triệu phần tử. Không cần benchmark để thấy sự khác biệt về số thao tác tiệm cận:

| Thao tác | Ước lượng bậc lớn |
|---|---|
| `peek` | Một lần truy xuất gốc, `O(1)` |
| `offer` hoặc `poll` | Khoảng `log2(1_000_000) ≈ 20` mức heap, `O(log n)` |
| `contains` phần tử không tồn tại | Có thể duyệt khoảng `1_000_000` phần tử, `O(n)` |
| `remove(Object)` phần tử nằm gần cuối | Có thể tìm gần hết heap rồi sửa một đường ngắn, tổng `O(n)` |

Số `20` và `1_000_000` chỉ là **minh họa kích thước đầu vào**, không phải số phép CPU thực tế hoặc thời gian chạy được đo. Chi phí phụ thuộc comparator, đối tượng, JVM và bộ nhớ.

Đây là lý do `PriorityQueue` thường rất tốt cho bài toán “liên tục lấy phần tử ưu tiên nhất”, nhưng chưa chắc phù hợp nếu yêu cầu chính là “kiểm tra một ID có trong hàng đợi hay không”.

### 19.1. Bộ câu hỏi giúp chọn cấu trúc dữ liệu

1. **Có cần thứ tự ưu tiên không?** Nếu chỉ cần FIFO, `ArrayDeque` thường đơn giản hơn.
2. **Có thường xuyên tìm/xóa theo ID?** Nếu có, xem xét chỉ mục map, tập có thứ tự hoặc indexed heap.
3. **Có nhiều phần tử cùng độ ưu tiên không?** Nếu có, thiết kế tie-breaker khi cần ổn định.
4. **Có cập nhật độ ưu tiên sau khi thêm không?** Nếu có, tránh mutable key trong heap.
5. **Có nhiều thread hoặc cần chặn/chờ khi rỗng không?** Nếu có, chọn cấu trúc concurrent phù hợp.
6. **Có yêu cầu giới hạn bộ nhớ và backpressure không?** Đừng đồng nhất `PriorityBlockingQueue` với queue bounded.

## 20. Bài thực hành: chọn đúng cấu trúc và giải thích chi phí

### Bài 1 — Đọc đúng thao tác

Cho mã:

```java
PriorityQueue<Integer> queue = new PriorityQueue<>();
queue.offer(12);
queue.offer(3);
queue.offer(7);

int a = queue.peek();
int b = queue.poll();
boolean c = queue.contains(12);
boolean d = queue.remove(Integer.valueOf(7));
```

Hãy trả lời:

1. `a` và `b` là bao nhiêu?
2. Sau khi gọi `peek`, `size` thay đổi không?
3. Chỉ ra độ phức tạp heap của từng lời gọi `offer`, `peek`, `poll`, `contains` và `remove(Object)`.
4. Tại sao `contains(12)` không dùng binary search trên heap?

### Bài 2 — So sánh với FIFO

Viết cùng một chuỗi dữ liệu `5, 1, 3` bằng:

- `Queue<Integer> fifo = new ArrayDeque<>();`
- `Queue<Integer> priority = new PriorityQueue<>();`

Dùng `poll` để lấy hết và so sánh thứ tự. Giải thích vì sao cả hai cùng cài đặt `Queue` nhưng khác ngữ nghĩa và chi phí.

### Bài 3 — Chọn comparator, xử lý tie

Tạo `Job(id, priority, order)` với quy ước priority số lớn đứng trước. Đảm bảo khi cùng priority, `order` nhỏ hơn sẽ được lấy trước. Ghi rõ độ phức tạp `offer` và `poll` và giải thích vì sao tie-breaker cần ổn định.

### Bài 4 — Hủy task theo ID

Đặt tình huống có `n = 100_000` task, và yêu cầu hủy theo ID chiếm phần lớn lưu lượng:

1. Chỉ dùng `PriorityQueue.remove(task)` có độ phức tạp gì?
2. Thêm `HashMap<ID, Task>` có làm thao tác xóa khỏi heap tự chuyển thành `O(1)` không?
3. So sánh lazy invalidation và indexed heap về độ phức tạp, bộ nhớ và mức độ phức tạp triển khai.
4. Nêu tình huống nào nên chuyển hẳn sang cấu trúc khác.

### Bài 5 — Phát hiện bug do mutable priority

Tạo hai task với priority `10` và `20`, thêm vào min-heap rồi đổi task thứ hai thành priority `1` mà không sửa heap. Kiểm tra `peek` và giải thích lý do kết quả có thể sai kỳ vọng. Sửa bằng cách tạo phần tử mới bất biến và cập nhật queue theo chiến lược an toàn.

### Bài 6 — Đánh giá Big-O

Cho ba nhu cầu độc lập và chọn giải pháp phù hợp:

- Bộ xử lý log cần FIFO, không có mức ưu tiên.
- Bộ chọn tác vụ thường xuyên lấy tác vụ có priority cao nhất, rất ít thao tác tìm tùy ý.
- Bộ lập lịch có hàng triệu tác vụ, thường xuyên thay đổi/hủy theo ID, cần biết tác vụ nào đang được quản lý.

Mỗi câu trả lời cần chỉ ra thao tác chi phối và độ phức tạp của giải pháp, không chỉ nêu tên class.

## 21. Tổng kết

Bảng ngắn cần nhớ cho `PriorityQueue`:

| Phương thức | Độ phức tạp cốt lõi |
|---|---|
| `offer(e)` / `add(e)` | `O(log n)` cho heap; có thể phát sinh cấp phát lại `O(n)` ở một lần thêm |
| `poll()` / `remove()` | `O(log n)` |
| `peek()` / `element()` | `O(1)` |
| `size()` | `O(1)` |
| `contains(o)` | `O(n)` |
| `remove(o)` | `O(n)` |

**Ý tưởng cốt lõi:** Heap giữ phần tử ưu tiên nhất ở gốc, nên xem gốc rất nhanh; thêm và rút gốc chỉ sửa một đường cao `O(log n)`; nhưng tìm đối tượng bất kỳ vẫn có thể phải duyệt cả heap.

Khi thiết kế Java hiện đại, hãy cân đối **ngữ nghĩa thứ tự**, **tần suất thao tác**, **tính ổn định của comparator**, **bộ nhớ**, **đồng thời** và **nhu cầu cập nhật/xóa theo khóa**. Đừng chọn cấu trúc chỉ vì nhìn thấy `O(log n)` ở một cột rồi giả định mọi thao tác cũng nhanh như vậy.

### Tài liệu tham khảo chuẩn

- [Java SE API — PriorityQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PriorityQueue.html)
- [Java SE API — Queue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Queue.html)
- [Java SE API — ArrayDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayDeque.html)
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Java SE API — PriorityBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/PriorityBlockingQueue.html)
- [Java SE API — Comparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Comparator.html)
