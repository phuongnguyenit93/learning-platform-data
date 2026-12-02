# Thực hành cài đặt cùng một kiểu dữ liệu trừu tượng bằng nhiều cấu trúc

Trong chương **Kiểm chứng và thực hành** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta luyện cách chọn và kiểm chứng cấu trúc dữ liệu dựa trên hợp đồng thao tác, bất biến và độ phức tạp thời gian, bộ nhớ. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời giúp ta đánh giá cấu trúc nào phù hợp với từng bài toán.

Một **kiểu dữ liệu trừu tượng** (*Abstract Data Type — ADT*) mô tả dữ liệu có ý nghĩa gì và người dùng được phép thực hiện những thao tác nào. ADT không bắt buộc một cách lưu trữ cụ thể. Cùng một hàng đợi (queue) có thể được cài đặt bằng mảng vòng, danh sách liên kết hoặc hai stack. Các cách cài đặt phải cho cùng hành vi quan sát được, dù chúng có bất biến nội bộ và chi phí khác nhau.

Bài thực hành này dùng queue làm ví dụ xuyên suốt. Ta xác định hợp đồng, cài đặt ba cách biểu diễn, phân tích chi phí, rồi xây dựng cách kiểm thử đối chiếu để phát hiện sai khác. Cuối bài, ta áp dụng cùng phương pháp cho stack, priority queue và tập hợp.

## 1. Bắt đầu từ hợp đồng ADT

Queue là cấu trúc dữ liệu tuân theo nguyên tắc **FIFO** (*First In, First Out*): phần tử được thêm trước sẽ được lấy ra trước. Người dùng queue không cần biết phần tử nằm trong mảng, node hay hai stack.

Một hợp đồng đơn giản có thể gồm:

| Thao tác | Ý nghĩa | Kết quả |
|---|---|---|
| **enqueue(x)** | Thêm x vào cuối hàng đợi | Không có giá trị trả về hoặc trả trạng thái thành công |
| **dequeue()** | Lấy và loại phần tử ở đầu | Phần tử đầu; báo rỗng nếu queue không có phần tử |
| **peek()** | Xem phần tử đầu nhưng không loại bỏ | Phần tử đầu; báo rỗng nếu queue rỗng |
| **isEmpty()** | Kiểm tra queue có rỗng không | Boolean |
| **size()** | Đếm số phần tử hiện có | Số nguyên không âm |

Trước khi viết mã, cần quyết định hành vi khi queue rỗng. Ví dụ, dequeue và peek có thể trả về Option/Maybe, ném ngoại lệ, hoặc trả một cặp gồm trạng thái và giá trị. Không nên dùng một giá trị đặc biệt như -1 làm dấu hiệu rỗng nếu -1 cũng là phần tử hợp lệ.

Trong bài này, ta giả định hai thao tác lấy phần tử trả về Option<T>: Some(x) nếu có phần tử và None nếu queue rỗng. Queue cho phép phần tử trùng lặp và giữ nguyên thứ tự thêm.

Hợp đồng cũng phải làm rõ:

- peek không thay đổi queue.
- dequeue giảm size đúng một khi thành công.
- enqueue(x) tăng size đúng một.
- Sau khi queue rỗng, isEmpty() trả true và size() bằng 0.
- Nếu API hỗ trợ clear(), thao tác này đưa queue về trạng thái rỗng.

Hợp đồng là chuẩn để so sánh các cách cài đặt. Nếu mỗi phiên bản tự chọn cách xử lý queue rỗng hoặc phần tử trùng lặp khác nhau, ta không còn so sánh cùng một ADT.

## 2. Tách giao diện khỏi cách biểu diễn

Ta có thể định nghĩa giao diện chung:

~~~text
interface Queue<T>:
    enqueue(value: T)
    dequeue() -> Option<T>
    peek() -> Option<T>
    isEmpty() -> Boolean
    size() -> Integer
~~~

Mỗi cách cài đặt phải cung cấp các thao tác này. Phần gọi queue chỉ phụ thuộc giao diện; phần cài đặt quyết định dữ liệu được lưu ra sao.

Ví dụ, mã sử dụng có thể viết:

~~~text
q.enqueue("A")
q.enqueue("B")
q.enqueue("C")

q.dequeue()  // Some("A")
q.peek()     // Some("B")
q.size()     // 2
~~~

Đoạn mã này không thay đổi khi q được tạo từ CircularArrayQueue, LinkedQueue hay TwoStackQueue.

Đây là lợi ích quan trọng của ADT: ta có thể thay đổi biểu diễn để phù hợp workload mà không buộc mọi nơi sử dụng phải hiểu cấu trúc nội bộ. Tuy vậy, nếu API để lộ node, chỉ số mảng hoặc con trỏ nội bộ, việc đổi cách cài đặt có thể phá vỡ tính đóng gói.

## 3. Cách 1: queue bằng mảng vòng

### Ý tưởng

Nếu dùng mảng thông thường và luôn dịch tất cả phần tử về đầu sau mỗi lần dequeue(), thao tác lấy phần tử có thể tốn O(n). Ta có thể tránh việc dịch bằng cách xem mảng như một vòng tròn.

Ta lưu:

- buffer: vùng chứa có dung lượng capacity.
- head: vị trí phần tử đầu queue.
- count: số phần tử hiện có.

Vị trí cuối để ghi phần tử mới được tính bằng:

\[
tail = (head + count) \bmod capacity
\]

Sau khi lấy phần tử đầu, cập nhật:

\[
head = (head + 1) \bmod capacity
\]

Dùng count giúp phân biệt rõ queue rỗng (count = 0) và queue đầy (count = capacity), kể cả khi head và tail có cùng chỉ số.

### Bất biến

Mảng vòng phải giữ các điều kiện:

1. 0 <= count <= capacity.
2. capacity > 0.
3. Nếu queue không rỗng, phần tử đầu nằm tại buffer[head].
4. Các phần tử logic của queue chiếm count vị trí liên tiếp theo vòng tròn, bắt đầu từ head.
5. size() luôn bằng count.

### Pseudocode

~~~text
class CircularArrayQueue<T>:
    buffer = new array(capacity)
    head = 0
    count = 0

    size():
        return count

    isEmpty():
        return count == 0

    enqueue(x):
        if count == capacity:
            grow()

        tail = (head + count) mod capacity
        buffer[tail] = x
        count = count + 1

    peek():
        if count == 0:
            return None
        return Some(buffer[head])

    dequeue():
        if count == 0:
            return None

        value = buffer[head]
        buffer[head] = EMPTY_SLOT
        head = (head + 1) mod capacity
        count = count - 1

        if count == 0:
            head = 0

        return Some(value)
~~~

EMPTY_SLOT ở đây là ký hiệu nội bộ để giải phóng tham chiếu hoặc đánh dấu ô không còn chứa phần tử. Nếu kiểu T cho phép lưu mọi giá trị, kể cả null, trạng thái ô trống phải được biểu diễn riêng hoặc được quản lý bằng count; không được nhầm null hợp lệ với ô trống.

### Mở rộng dung lượng

Nếu queue đầy, có thể tăng dung lượng, thường gấp đôi. Phải sao chép các phần tử theo thứ tự logic từ head sang mảng mới bắt đầu ở chỉ số 0:

~~~text
grow():
    newCapacity = max(1, capacity * 2)
    newBuffer = new array(newCapacity)

    for i from 0 to count - 1:
        oldIndex = (head + i) mod capacity
        newBuffer[i] = buffer[oldIndex]

    buffer = newBuffer
    capacity = newCapacity
    head = 0
~~~

Việc sao chép tốn O(n), nhưng không xảy ra ở mỗi lần thêm. Với chiến lược tăng dung lượng theo cấp số nhân, chi phí enqueue là O(1) khấu hao trong một chuỗi thao tác. Một lần enqueue cụ thể vẫn có thể tốn O(n) khi phải mở rộng mảng.

### Ví dụ trạng thái

Giả sử mảng có dung lượng 5:

~~~text
Ban đầu:
buffer = [ _, _, _, _, _ ]
head = 0, count = 0

enqueue(A), enqueue(B), enqueue(C):
buffer = [ A, B, C, _, _ ]
head = 0, count = 3

dequeue() lấy A:
buffer = [ _, B, C, _, _ ]
head = 1, count = 2

enqueue(D), enqueue(E), enqueue(F):
buffer = [ F, B, C, D, E ]
head = 1, count = 5
Thứ tự logic: B -> C -> D -> E -> F
~~~

Mảng vật lý trông không theo thứ tự từ trái sang phải, nhưng thứ tự logic vẫn được xác định bởi head và count.

## 4. Cách 2: queue bằng danh sách liên kết đơn

### Ý tưởng

Mỗi node chứa giá trị và con trỏ next. Queue giữ hai con trỏ:

- head: node đầu, nơi dequeue lấy phần tử.
- tail: node cuối, nơi enqueue nối thêm node mới.

Nếu duy trì đúng cả hai con trỏ, thêm cuối và lấy đầu đều không cần duyệt toàn danh sách.

### Bất biến

1. Queue rỗng khi và chỉ khi head == null và tail == null.
2. Nếu queue không rỗng, head và tail đều khác null.
3. tail.next == null.
4. Từ head lần theo next sẽ tới tail.
5. size bằng số node có thể đi tới từ head.

### Pseudocode

~~~text
class Node<T>:
    value
    next = null

class LinkedQueue<T>:
    head = null
    tail = null
    count = 0

    size():
        return count

    isEmpty():
        return head == null

    enqueue(x):
        node = new Node(x)

        if tail == null:
            head = node
            tail = node
        else:
            tail.next = node
            tail = node

        count = count + 1

    peek():
        if head == null:
            return None
        return Some(head.value)

    dequeue():
        if head == null:
            return None

        value = head.value
        oldHead = head
        head = head.next
        count = count - 1

        if head == null:
            tail = null

        release(oldHead)
        return Some(value)
~~~

release(oldHead) biểu thị việc kết thúc quyền sở hữu node trong mô hình quản lý bộ nhớ thủ công; trong ngôn ngữ có garbage collector, node sẽ được thu hồi khi không còn tham chiếu.

Điểm dễ sai nhất là trường hợp queue chỉ có một node. Khi dequeue lấy node đó, head trở thành null và phải đặt tail về null. Nếu quên cập nhật tail, lần enqueue kế tiếp có thể nối vào node cũ hoặc làm hỏng cấu trúc.

### Chi phí

- enqueue: O(1).
- dequeue: O(1).
- peek: O(1).
- size: O(1) nếu lưu count.
- Bộ nhớ: O(n) cho n node, cộng overhead con trỏ và metadata cấp phát.

Ưu điểm là không cần sao chép toàn bộ dữ liệu khi queue tăng kích thước. Nhược điểm là mỗi node cần cấp phát riêng, tốn thêm bộ nhớ cho con trỏ và có thể làm giảm tính cục bộ cache.

## 5. Cách 3: queue bằng hai stack

### Ý tưởng

Stack tuân theo LIFO (*Last In, First Out*). Ta có thể dùng hai stack để tạo hành vi FIFO:

- input: nhận mọi phần tử mới bằng push.
- output: cung cấp phần tử cũ nhất bằng pop.

Khi output còn phần tử, lấy trực tiếp từ output. Chỉ khi output rỗng mới chuyển toàn bộ phần tử từ input sang output. Thứ tự bị đảo một lần khi chuyển, khiến phần tử được thêm sớm nhất nằm trên đỉnh output.

### Pseudocode

~~~text
class TwoStackQueue<T>:
    input = new Stack<T>()
    output = new Stack<T>()

    size():
        return input.size() + output.size()

    isEmpty():
        return input.isEmpty() and output.isEmpty()

    enqueue(x):
        input.push(x)

    refillOutput():
        if output.isEmpty():
            while not input.isEmpty():
                output.push(input.pop())

    peek():
        refillOutput()

        if output.isEmpty():
            return None

        return Some(output.top())

    dequeue():
        refillOutput()

        if output.isEmpty():
            return None

        return Some(output.pop())
~~~

Điều kiện if output.isEmpty() là thiết yếu. Nếu chuyển phần tử mỗi lần gọi dequeue, thứ tự có thể sai hoặc chi phí tăng không cần thiết.

### Ví dụ

~~~text
enqueue(A), enqueue(B), enqueue(C)

input:  [A, B, C]   (C ở đỉnh)
output: []

Lần dequeue đầu:
chuyển C, B, A từ input sang output

input:  []
output: [C, B, A]  (A ở đỉnh)

dequeue() -> A
dequeue() -> B

enqueue(D):
input:  [D]
output: [C]

dequeue() -> C

dequeue tiếp:
output rỗng nên chuyển D sang output
dequeue() -> D
~~~

Queue vẫn trả về A, B, C, D theo đúng thứ tự thêm.

### Chi phí khấu hao

enqueue luôn O(1). Một lần dequeue có thể O(n) nếu phải chuyển n phần tử từ input sang output. Nhưng mỗi phần tử chỉ được:

1. Push vào input một lần.
2. Pop khỏi input và push vào output tối đa một lần.
3. Pop khỏi output một lần.

Vì vậy, với m thao tác trên queue, tổng số lần thao tác stack tỷ lệ với số phần tử được thêm và lấy ra. Chi phí khấu hao của dequeue là O(1), dù chi phí tệ nhất của một lần gọi riêng lẻ có thể là O(n).

Đây là khác biệt quan trọng giữa **worst-case per operation** và **amortized complexity**. Nếu ứng dụng cần giới hạn độ trễ cho từng lần lấy, một thao tác chuyển hàng loạt có thể gây đỉnh độ trễ. Nếu mục tiêu là tổng thông lượng trên chuỗi thao tác, chi phí khấu hao thường là thước đo phù hợp hơn.

## 6. So sánh ba cách cài đặt queue

| Tiêu chí | Mảng vòng | Danh sách liên kết | Hai stack |
|---|---|---|---|
| enqueue | O(1) khấu hao; có lần O(n) khi grow | O(1) | O(1) |
| dequeue | O(1) | O(1) | O(1) khấu hao; có lần O(n) khi refill |
| peek | O(1) | O(1) | O(1) khấu hao do có thể refill |
| Bộ nhớ | O(capacity), có thể còn chỗ trống | O(n), mỗi node có overhead | O(n), lưu ở hai stack |
| Cấp phát | Theo từng lần tăng mảng | Thường theo từng node | Phụ thuộc cách cài stack |
| Tính cục bộ cache | Thường tốt | Có thể kém do node rải rác | Tùy cách cài stack; mảng stack thường tốt |
| Độ trễ từng thao tác | Có đỉnh khi mở rộng | Tương đối đều, nhưng có cấp phát | Có đỉnh khi chuyển stack |
| Phù hợp | Queue kích thước biến động, thao tác FIFO thường xuyên | Cần kích thước linh hoạt và tránh sao chép mảng | Muốn tận dụng stack để tạo queue, chấp nhận độ trễ khấu hao |

Không có cách nào thắng trong mọi trường hợp. Mảng vòng thường là lựa chọn tốt khi cần hiệu năng và tính cục bộ. Danh sách liên kết hữu ích khi muốn tránh resize và chấp nhận overhead node. Hai stack có giá trị sư phạm và hữu ích khi stack là thành phần sẵn có, nhưng cần hiểu độ trễ chuyển phần tử.

## 7. Kiểm thử cùng một hợp đồng bằng mô hình tham chiếu

Cách hiệu quả để kiểm tra nhiều cài đặt là dùng một mô hình đơn giản, dễ tin cậy làm **reference model**. Với queue, có thể dùng một mảng hoặc danh sách tuần tự trong bộ kiểm thử. Mỗi lệnh được áp dụng lên cả queue đang kiểm tra và mô hình; kết quả phải giống nhau.

Ví dụ, bộ lệnh:

~~~text
enqueue(10)
enqueue(20)
peek()
dequeue()
enqueue(30)
dequeue()
dequeue()
dequeue()
~~~

Kết quả mong đợi:

~~~text
peek()    -> Some(10)
dequeue() -> Some(10)
dequeue() -> Some(20)
dequeue() -> Some(30)
dequeue() -> None
size()    -> 0
~~~

Một hàm kiểm thử khái quát:

~~~text
runSequence(queue, reference, commands):
    for command in commands:
        actual = apply(queue, command)
        expected = apply(reference, command)

        assert actual == expected
        assert queue.size() == reference.size()
        assert queue.isEmpty() == reference.isEmpty()
~~~

Không chỉ kiểm tra kết quả trả về. Sau mỗi thao tác, cần kiểm tra cả trạng thái quan sát được như size() và isEmpty(). Với cài đặt có thể truy cập trạng thái nội bộ trong test, có thể kiểm tra thêm bất biến riêng của từng biểu diễn.

## 8. Những trường hợp biên cần kiểm tra

Một bộ kiểm thử tốt phải bao phủ các trường hợp thường gây lỗi:

1. Gọi dequeue() trên queue rỗng.
2. Gọi peek() trên queue rỗng.
3. Thêm một phần tử rồi lấy ra ngay.
4. Thêm nhiều phần tử và lấy hết theo FIFO.
5. Thêm phần tử trùng lặp.
6. Lưu các giá trị đặc biệt như 0, số âm hoặc null nếu kiểu dữ liệu cho phép.
7. Thêm sau khi queue đã trở về rỗng.
8. Với mảng vòng, cho head chạy qua cuối mảng rồi tiếp tục thêm để kiểm tra wrap-around.
9. Với mảng vòng, kích hoạt grow khi dữ liệu đang nằm vắt qua cuối và đầu buffer.
10. Với danh sách liên kết, xóa node cuối cùng rồi thêm lại để kiểm tra cả head và tail.
11. Với hai stack, thêm nhiều phần tử, chuyển một phần sang output, rồi thêm phần tử mới vào input.
12. Gọi size() nhiều lần trong các trạng thái khác nhau để phát hiện bộ đếm bị lệch.

Một chuỗi ngắn nhưng có thể bắt lỗi mảng vòng:

~~~text
enqueue(A), enqueue(B), enqueue(C)
dequeue() -> A
enqueue(D), enqueue(E)
dequeue() -> B
enqueue(F)
dequeue() -> C
dequeue() -> D
dequeue() -> E
dequeue() -> F
~~~

Nếu buffer có dung lượng nhỏ, chuỗi này buộc chỉ số ghi đi qua cuối mảng. Nó giúp phát hiện lỗi tính tail hoặc cập nhật head.

## 9. Kiểm thử ngẫu nhiên và kiểm thử thuộc tính

Sau khi kiểm thử các ví dụ cố định, có thể tạo hàng nghìn chuỗi thao tác ngẫu nhiên. Mỗi thao tác được chọn từ enqueue, dequeue, peek, size và isEmpty. Kết quả của cài đặt phải khớp reference model sau mỗi bước.

Các thuộc tính cần giữ:

- Kết quả dequeue() là phần tử được thêm sớm nhất trong số phần tử chưa lấy.
- peek() trả cùng phần tử mà dequeue() sẽ lấy, nhưng không thay đổi trạng thái.
- size() bằng số lần enqueue thành công trừ số lần dequeue thành công.
- isEmpty() đúng khi và chỉ khi size() == 0.
- Nếu queue rỗng, dequeue() và peek() tuân theo quy tắc rỗng đã định nghĩa.
- Một chuỗi enqueue x1, x2, ..., xn rồi dequeue n lần phải trả x1, x2, ..., xn.

Pseudocode tạo chuỗi ngẫu nhiên:

~~~text
for seed in testSeeds:
    q = implementation()
    model = referenceQueue()

    repeat many times:
        command = randomCommand()

        actual = apply(q, command)
        expected = apply(model, command)

        assert actual == expected
        assert q.size() == model.size()
        assert q.isEmpty() == model.isEmpty()
~~~

Lưu seed và chuỗi lệnh khi thất bại để có thể tái hiện lỗi. Nếu một test ngẫu nhiên phát hiện lỗi, hãy rút gọn chuỗi lệnh thành ví dụ nhỏ nhất có thể tái hiện; một lỗi wrap-around có thể chỉ cần vài lần enqueue và dequeue.

## 10. Áp dụng phương pháp cho các ADT khác

Cùng một cách làm có thể áp dụng cho stack, priority queue và set/map.

### Stack: mảng động và danh sách liên kết

Hợp đồng stack gồm push, pop, top, isEmpty và size. Cả mảng động lẫn danh sách liên kết đều có thể cài đặt push/pop ở đỉnh với O(1) khấu hao hoặc O(1) tương ứng. Mảng có lợi thế cục bộ cache; danh sách liên kết không cần resize nhưng cấp phát node riêng.

Bất biến của stack là phần tử được pop tiếp theo phải là phần tử được push gần nhất chưa bị lấy ra. Test cần kiểm tra chuỗi push xen kẽ pop, pop trên stack rỗng, và nhiều giá trị trùng nhau.

### Priority queue: mảng đã sắp xếp và binary heap

Priority queue trả về phần tử có độ ưu tiên cao nhất hoặc thấp nhất tùy hợp đồng.

- Mảng đã sắp xếp có thể lấy phần tử ưu tiên nhất ở O(1), nhưng chèn thường O(n).
- Binary heap cho chèn và lấy phần tử ưu tiên nhất O(log n), xem phần tử đầu O(1).

Nếu workload chủ yếu chèn rồi lấy một lần, mảng chưa sắp xếp cũng có thể hợp lý: chèn O(1), tìm và lấy phần tử tốt nhất O(n). Một ADT có thể có nhiều biểu diễn với trade-off khác nhau.

### Set: danh sách, bảng băm và cây

Set lưu các phần tử duy nhất. Hợp đồng thường có add, remove, contains và size.

- Danh sách tuyến tính dễ cài đặt, contains O(n).
- Bảng băm có contains O(1) kỳ vọng.
- Cây tìm kiếm cân bằng có contains O(log n) và hỗ trợ duyệt theo thứ tự.

Khi so sánh, phải kiểm tra thuộc tính duy nhất: thêm một phần tử đã tồn tại không làm tăng size nếu hợp đồng quy định set không chứa bản sao. Với cây, cần kiểm tra thứ tự duyệt; với bảng băm, không được giả định thứ tự phần tử ổn định nếu API không cam kết.

## 11. Đọc kết quả đo và chọn biểu diễn

Sau khi các cài đặt vượt qua cùng bộ kiểm thử, mới so sánh hiệu năng. Dùng cùng dữ liệu, cùng chuỗi thao tác và cùng môi trường chạy. Đo riêng workload thiên enqueue, thiên dequeue, đọc peek nhiều, hoặc hỗn hợp.

Các chỉ số hữu ích:

- Thời gian trung vị và p95/p99 của từng thao tác.
- Thông lượng tổng thể.
- Bộ nhớ đỉnh và bộ nhớ trên mỗi phần tử.
- Số lần cấp phát và giải phóng.
- Số lần grow của mảng vòng.
- Số phần tử được chuyển trong các lần refill của queue hai stack.

Đừng chỉ đo tổng thời gian của một chuỗi ngắn. Mảng vòng có thể chậm ở lần grow nhưng nhanh ở phần lớn thao tác; queue hai stack có thể có một lần dequeue đắt khi refill; danh sách liên kết có thể tốn chi phí cấp phát nhưng giữ độ trễ thao tác đều hơn.

Lựa chọn dựa trên workload:

- Queue có giới hạn dung lượng đã biết và cần độ trễ đều: mảng vòng cố định có thể phù hợp.
- Queue thay đổi kích thước và muốn truy cập tuần tự: mảng vòng có mở rộng thường hợp lý.
- Cần thêm/lấy đầu-cuối với node ổn định hoặc kích thước không biết trước: danh sách liên kết có thể phù hợp.
- Muốn xây queue từ hai stack có sẵn: hai stack là cách cài đặt rõ ràng, nhưng cần chấp nhận lần refill có chi phí O(n).

## 12. Checklist khi cài đặt cùng một ADT nhiều lần

Trước khi hoàn tất một phiên bản, hãy kiểm tra:

- [ ] Các phiên bản dùng cùng một hợp đồng thao tác.
- [ ] Quy tắc xử lý rỗng và giá trị đặc biệt được thống nhất.
- [ ] Mỗi cách biểu diễn có bất biến được viết rõ.
- [ ] Mọi thao tác cập nhật đều giữ bất biến sau khi hoàn tất.
- [ ] Trường hợp một phần tử và chuyển từ rỗng sang không rỗng được kiểm tra.
- [ ] Trường hợp quay vòng, mở rộng hoặc chuyển stack được kiểm tra.
- [ ] Các phiên bản được chạy qua cùng test suite và reference model.
- [ ] Test ngẫu nhiên có seed để tái hiện lỗi.
- [ ] Benchmark dùng workload đại diện và đo cả thời gian lẫn bộ nhớ.
- [ ] Quyết định cuối cùng nêu rõ trade-off, thay vì chỉ nêu Big-O.

## 13. Tự kiểm tra

1. ADT mô tả điều gì và vì sao nó không nên phụ thuộc vào cách lưu trữ?
2. Vì sao queue bằng mảng thường cần mảng vòng thay vì dịch phần tử sau mỗi lần dequeue?
3. Bất biến nào giúp phân biệt queue rỗng và đầy trong cài đặt mảng vòng dùng count?
4. Vì sao phải đặt tail = null khi dequeue node cuối cùng trong queue liên kết?
5. Vì sao queue bằng hai stack chỉ chuyển phần tử khi stack output rỗng?
6. Phân biệt worst-case O(n) của một lần dequeue với chi phí khấu hao O(1) của queue hai stack.
7. Hãy viết một chuỗi thao tác có thể phát hiện lỗi wrap-around trong mảng vòng.
8. Làm thế nào dùng reference model để kiểm tra nhiều cài đặt cùng một hợp đồng?
9. Nếu queue cần giới hạn độ trễ cho từng thao tác, yếu tố nào có thể khiến mảng động hoặc hai stack không phù hợp?
10. Hãy chọn một ADT khác và đề xuất hai cách biểu diễn, bất biến và bộ test chung cho chúng.

Thực hành nhiều cách cài đặt cùng một ADT giúp ta tách biệt hành vi mà người dùng cần với cấu trúc dữ liệu bên trong. Khi hợp đồng và bộ kiểm thử được giữ cố định, ta có thể so sánh công bằng các biểu diễn, hiểu rõ trade-off và chọn cách phù hợp với workload thay vì dựa vào trực giác.
