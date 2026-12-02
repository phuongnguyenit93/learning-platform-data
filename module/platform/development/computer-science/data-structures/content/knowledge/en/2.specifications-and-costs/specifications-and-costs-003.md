# Phân biệt giao diện sử dụng với chi tiết lưu trữ

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Đặc tả và chi phí

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giao diện sử dụng (API)**, **đặc tả hành vi**, **kiểu dữ liệu trừu tượng (ADT)** và **biểu diễn lưu trữ/cài đặt**.
2. Mô tả một phép toán bằng **đầu vào, kết quả, tiền điều kiện, hậu điều kiện, trường hợp lỗi** mà không phụ thuộc mảng hay danh sách liên kết.
3. Nhận diện **bất biến biểu diễn** và giải thích vì sao phải giữ bất biến sau mỗi thao tác.
4. Minh họa hai cài đặt khác nhau có cùng hành vi quan sát được; biết khi nào việc thay thế cài đặt có thể ảnh hưởng hiệu năng.
5. Đánh giá lựa chọn cài đặt dựa trên độ phức tạp **thời gian, bộ nhớ** và đặc tính truy cập thực tế.

## 1. Cùng một nhu cầu, nhiều cách lưu dữ liệu

Giả sử trình soạn thảo cần chức năng **Hoàn tác (Undo)**. Mỗi lần người dùng thực hiện thao tác, hệ thống ghi nhận thao tác đó; khi nhấn Hoàn tác, hệ thống lấy ra thao tác **mới nhất còn lưu**.

Người viết chức năng Undo chỉ cần biết hai hành động:

- **push(action):** Ghi thêm thao tác mới.
- **pop():** Lấy ra và loại bỏ thao tác mới nhất còn lưu.

Đó là **hành vi mong muốn**. Việc thông tin nằm trong một mảng động, một chuỗi nút liên kết hay một bộ nhớ chuyên biệt là quyết định **cài đặt**. Miễn hai cách cài đặt trả về cùng kết quả và xử lý lỗi theo cùng quy tắc, mã sử dụng chúng có thể giữ nguyên.

~~~text
              MÃ SỬ DỤNG STACK
           push(A)  push(B)  pop()
                      |
                      v
             GIAO DIỆN + ĐẶC TẢ
          pop() phải trả về B (LIFO)
                 /          \
                v            v
       Stack bằng mảng    Stack bằng nút liên kết
           [A, B]          top -> B -> A -> null
~~~

**Ý chính:** Giao diện trả lời câu hỏi **“được gọi thao tác nào, với ý nghĩa gì?”**; chi tiết lưu trữ trả lời **“dữ liệu được sắp đặt và thao tác ấy được thực hiện bên trong như thế nào?”**.

## 2. Bốn lớp khái niệm cần tách rõ

| Lớp | Câu hỏi | Ví dụ với stack |
| --- | --- | --- |
| **Giao diện sử dụng (API)** | Người gọi dùng những phương thức nào, tham số và kiểu kết quả là gì? | push(x), pop(), peek(), is_empty() |
| **Đặc tả/ADT** | Mỗi thao tác **phải có ý nghĩa gì** và đảm bảo điều gì? | pop() lấy phần tử được thêm gần nhất chưa bị lấy ra |
| **Biểu diễn (representation)** | Trạng thái trừu tượng được lưu bằng các thành phần nội bộ nào? | Một danh sách có phần tử cuối là đỉnh, hoặc một con trỏ đến nút đầu |
| **Cài đặt (implementation)** | Lệnh nào thay đổi các thành phần nội bộ để đáp ứng đặc tả? | append()/pop() của list; tạo nút và cập nhật liên kết next |

### 2.1. Giao diện là điểm tiếp xúc của mã sử dụng

Giao diện nêu ra những thành phần công khai mà mã bên ngoài có thể gọi: tên thao tác, đối số, kết quả, ngoại lệ, đôi khi là kiểu và ràng buộc hiệu năng. Một giao diện **chỉ liệt kê tên phương thức** chưa đủ làm đặc tả hoàn chỉnh. Ví dụ, tên **pop()** chưa cho biết nó lấy đầu, cuối, giá trị nhỏ nhất hay phần tử bất kỳ.

### 2.2. Đặc tả mô tả hành vi quan sát được

Đặc tả nói rõ điều gì phải đúng khi sử dụng giao diện. Với stack, trạng thái trừu tượng có thể hiểu là một **dãy các phần tử theo thứ tự được thêm**:

~~~text
Ban đầu:            []
push("A")       ->  ["A"]
push("B")       ->  ["A", "B"]
peek()          ->  trả "B", trạng thái vẫn ["A", "B"]
pop()           ->  trả "B", trạng thái còn ["A"]
pop()           ->  trả "A", trạng thái còn []
~~~

Ta có thể mô tả chính xác các quy tắc này mà **chưa cần biết bất kỳ địa chỉ bộ nhớ hay loại nút nào**.

### 2.3. Kiểu dữ liệu trừu tượng (ADT) tập trung vào quy tắc thao tác

**ADT (abstract data type)** là mô hình mô tả tập giá trị trừu tượng và các thao tác hợp lệ trên chúng. Stack, queue, map, set và priority queue là những ví dụ quen thuộc.

ADT không đồng nhất với một lớp cụ thể của Python/Java: một **ADT stack** có thể có nhiều lớp cài đặt khác nhau; ngược lại, cùng một mảng có thể được dùng để cài đặt nhiều ADT. Vì thế, khi chọn ADT, hãy ưu tiên **quy tắc nghiệp vụ cần bảo đảm**; khi chọn cách cài đặt ADT, hãy ưu tiên **chi phí thao tác và lưu trữ**.

### 2.4. Biểu diễn là quyết định nội bộ

Hai biểu diễn của cùng một stack:

~~~text
Mảng động (đỉnh ở cuối):
index     0     1     2
       [ "A", "B", "C" ]
                       ^ đỉnh

Danh sách liên kết đơn (đỉnh ở đầu):
_top -> ["C" | next] -> ["B" | next] -> ["A" | null]
~~~

Mã bên ngoài không nên phải biết **_top** hay **_items**. Nếu phải truy cập trực tiếp những trường này để thực hiện một tác vụ thông thường, ranh giới trừu tượng có thể đang bị thiết kế thiếu hoặc sử dụng sai.

## 3. Viết hợp đồng thao tác trước khi cài đặt

Một giao diện tốt nên đi kèm **hợp đồng (contract)**: thao tác nhận gì, làm gì, trả gì, khi nào lỗi. Giả sử ta chọn quy tắc cho stack như sau:

| Thao tác | Tiền điều kiện | Kết quả và hậu điều kiện | Chi tiết phải che giấu |
| --- | --- | --- | --- |
| **push(x)** | x là giá trị được phép lưu | Thêm x thành phần tử ở đỉnh; số phần tử tăng 1 | Chèn vào cuối mảng hay tạo nút mới |
| **pop()** | Stack không rỗng | Trả và bỏ phần tử ở đỉnh; số phần tử giảm 1 | Di chuyển phần tử, nối lại liên kết |
| **peek()** | Stack không rỗng | Trả phần tử ở đỉnh; **không thay đổi** trạng thái | Đọc phần tử cuối hay đọc nút đầu |
| **is_empty()** | Không có | Trả True khi không có phần tử; không thay đổi trạng thái | So chiều dài hay kiểm tra con trỏ |
| **len(stack)** | Không có | Trả số phần tử hiện có; không thay đổi trạng thái | Lưu biến đếm hay đo chiều dài |

Trong ví dụ này, ta quy định **pop()** và **peek()** khi stack rỗng sẽ phát sinh **IndexError**. Đây là **lựa chọn của đặc tả cụ thể đang xây dựng**, không phải mọi API stack trên thế giới đều bắt buộc dùng ngoại lệ ấy; một thiết kế khác có thể trả giá trị tùy chọn hoặc trạng thái lỗi.

**Tiền điều kiện** mô tả điều được giả định trước khi thực hiện thao tác; **hậu điều kiện** mô tả trạng thái hoặc kết quả phải đạt được sau thao tác thành công. Đặc tả lỗi nêu rõ hành vi khi điều kiện không thỏa mãn. Việc ghi rõ cả ba giúp người gọi tránh phụ thuộc vào những chi tiết tình cờ của từng cài đặt.

### Đặc tả bằng trạng thái trừu tượng

Gọi S là dãy phần tử hiện có từ đáy đến đỉnh, và x là giá trị mới:

- **push(x):** S trở thành S nối thêm x ở cuối.
- **pop():** Với S không rỗng, trả phần tử cuối và thay S bằng dãy bỏ phần tử cuối.
- **peek():** Với S không rỗng, trả phần tử cuối, giữ S nguyên vẹn.
- **is_empty():** Trả kết quả của điều kiện S có độ dài bằng 0.
- **len():** Trả độ dài của S.

Đây là một **mô hình logic**. Nó không yêu cầu S phải được lưu thật dưới dạng mảng.

## 4. Cài đặt thứ nhất: stack bằng mảng động

Trong Python, **list** hỗ trợ thao tác thêm và bỏ phần tử ở cuối, nên có thể cài đặt stack bằng mảng động như sau:

~~~python
class ArrayStack:
    def __init__(self):
        self._items = []

    def push(self, value):
        self._items.append(value)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._items.pop()

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._items[-1]

    def is_empty(self):
        return len(self._items) == 0

    def __len__(self):
        return len(self._items)
~~~

**Quy ước biểu diễn:** Phần tử cuối của **_items** là đỉnh stack. Sau push("A") và push("B"), trạng thái nội bộ là ["A", "B"]. Khi pop(), **list.pop()** ở cuối trả "B".

Bất biến biểu diễn quan trọng ở đây là **_items** luôn là một list hợp lệ và **thứ tự của list** luôn khớp với thứ tự phần tử từ đáy đến đỉnh. Không có biến đếm riêng phải cập nhật. Mọi thao tác công khai giữ được quy ước này.

## 5. Cài đặt thứ hai: stack bằng danh sách liên kết

Cùng giao diện và đặc tả trên, ta có thể dùng các nút liên kết:

~~~python
class _Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class LinkedStack:
    def __init__(self):
        self._top = None
        self._size = 0

    def push(self, value):
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self):
        if self.is_empty():
            raise IndexError("pop from empty stack")
        value = self._top.value
        self._top = self._top.next
        self._size -= 1
        return value

    def peek(self):
        if self.is_empty():
            raise IndexError("peek from empty stack")
        return self._top.value

    def is_empty(self):
        return self._top is None

    def __len__(self):
        return self._size
~~~

Ở cách này, **_top** giữ tham chiếu đến nút trên cùng. Khi push, nút mới trỏ đến nút đỉnh cũ; khi pop, **_top** chuyển sang nút kế tiếp. **_size** là số nút đang thuộc stack.

Biểu diễn này có bất biến riêng:

1. Nếu **_top** là None thì **_size** bằng 0; nếu stack không rỗng, **_top** là nút hợp lệ.
2. Lần theo trường **next** từ **_top** sẽ đi qua đúng **_size** nút rồi kết thúc ở None.
3. Chuỗi nút của một stack hợp lệ **không tạo chu trình**.
4. Thứ tự từ **_top** đi xuống là từ phần tử được thêm gần nhất đến phần tử được thêm sớm nhất còn lưu.

Các quy tắc nội bộ khác với mảng động, nhưng **người dùng vẫn nhận cùng kết quả** khi gọi push, pop, peek, is_empty hoặc len.

### Dùng chung một đoạn mã cho cả hai cài đặt

Hai lớp đã cung cấp cùng tên phương thức và cùng hành vi:

~~~python
def run_undo_example(stack):
    stack.push("gõ chữ A")
    stack.push("gõ chữ B")
    print("Sắp hoàn tác:", stack.peek())
    print("Hoàn tác:", stack.pop())
    print("Còn lại:", len(stack))
    print("Hoàn tác:", stack.pop())
    print("Rỗng:", stack.is_empty())


run_undo_example(ArrayStack())
run_undo_example(LinkedStack())
~~~

Mỗi lời gọi hàm đều in ra cùng chuỗi kết quả:

~~~text
Sắp hoàn tác: gõ chữ B
Hoàn tác: gõ chữ B
Còn lại: 1
Hoàn tác: gõ chữ A
Rỗng: True
~~~

Hàm **run_undo_example** không kiểm tra kiểu của **_items** hay **_top**, không cần biết phần tử đang nằm ở địa chỉ nào và không thay đổi khi đổi cách cài đặt. Đây là **tính thay thế được** ở mức hợp đồng đã định nghĩa.

> **Lưu ý về Python:** Dấu gạch dưới đầu tên như **_items** hay **_top** thể hiện quy ước “thành phần nội bộ”, không chặn tuyệt đối mã khác truy cập. Người sử dụng cần tôn trọng ranh giới giao diện; trong ngôn ngữ khác có thể dùng cơ chế **private** chặt chẽ hơn.

## 6. Hàm trừu tượng hóa và bất biến biểu diễn

Muốn giải thích sâu hơn vì sao hai cài đặt trên đúng, ta tách **trạng thái trừu tượng** (điều người dùng quan sát) khỏi **trạng thái cụ thể** (dữ liệu nội bộ).

**Hàm trừu tượng hóa (abstraction function)** là cách diễn giải một trạng thái lưu trữ thành giá trị logic của ADT:

- Với **ArrayStack**, đọc **_items** từ đầu đến cuối chính là dãy trừu tượng từ đáy lên đỉnh.
- Với **LinkedStack**, lần theo các nút từ **_top** đến cuối rồi đảo chiều thứ tự thu được dãy trừu tượng từ đáy lên đỉnh.

Ví dụ:

~~~text
Trạng thái logic:      [A, B, C] (C là đỉnh)

ArrayStack._items:     [A, B, C]
LinkedStack._top:       C -> B -> A -> null

Hai biểu diễn  ----->  cùng một giá trị trừu tượng
~~~

Một thao tác được cài đặt đúng khi:

1. Nó nhận trạng thái cụ thể **thỏa bất biến**.
2. Nó thực hiện thay đổi và trả kết quả tương ứng với đặc tả trừu tượng.
3. Trạng thái cụ thể sau thao tác **vẫn thỏa bất biến**.

Chẳng hạn, nếu **LinkedStack.pop()** chuyển **_top** đến nút tiếp theo nhưng quên giảm **_size**, trạng thái biểu diễn đã không nhất quán: **len(stack)** báo sai, dù pop() có thể vừa trả đúng một phần tử. Việc bảo toàn bất biến quan trọng không kém việc trả đúng kết quả của một lời gọi đơn lẻ.

**Đóng gói (encapsulation)** giúp ngăn mã bên ngoài tự sửa các liên kết hoặc biến đếm, từ đó giữ lời hứa của đặc tả. Không nên trả trực tiếp tham chiếu có thể chỉnh sửa đến bộ nhớ nội bộ nếu người gọi có thể phá vỡ quy tắc cấu trúc.

## 7. Hành vi giống nhau không đồng nghĩa chi phí giống nhau

Hai cài đặt stack trả cùng kết quả nhưng có mô hình lưu trữ khác nhau. Gọi **n** là số phần tử hiện có:

| Thao tác/đặc tính | Mảng động (list) | Danh sách liên kết đơn |
| --- | --- | --- |
| **push(x)** | **O(1) trung bình phân bổ**; đôi khi **O(n)** khi mở rộng sức chứa | **O(1)** theo mô hình thao tác trên nút |
| **pop()** ở đỉnh | **O(1) trung bình phân bổ**; thay đổi dung lượng có thể phát sinh sao chép | **O(1)** khi đã có con trỏ đỉnh |
| **peek()** | **O(1)** | **O(1)** |
| **is_empty()**, **len()** | **O(1)** | **O(1)** vì đã lưu biến _size |
| **Bộ nhớ tổng** | **O(n)**, có thể có ô dự trữ chưa dùng | **O(n)**, mỗi nút có thêm tham chiếu next |
| **Đặc tính thực tế** | Thường thuận lợi cho locality/cache; đôi khi phải tái cấp phát | Không phải dịch chuyển cả dãy lúc thêm đỉnh; cần cấp phát và quản lý nhiều nút |

Trong bảng, **O(1) trung bình phân bổ (amortized)** nghĩa là trên một chuỗi dài thao tác, tổng chi phí chia trung bình cho mỗi thao tác vẫn là hằng số, dù có lần đơn lẻ tốn **O(n)**. Với list, một lần mở rộng dung lượng có thể cần sao chép các tham chiếu hiện có.

Ngược lại, khi nói thao tác liên kết tại đỉnh mất **O(1)**, ta đang dùng **mô hình độ phức tạp thuật toán** mà tạo nút và cập nhật một số tham chiếu là các bước có chi phí hằng số. Thời gian thực tế còn phụ thuộc bộ cấp phát bộ nhớ, trình thông dịch và bộ nhớ đệm CPU.

**Không thể kết luận danh sách liên kết luôn nhanh hơn mảng động** chỉ từ con số O(1). Hai cài đặt cùng bậc độ phức tạp có thể có hệ số thời gian và chi phí bộ nhớ rất khác. Trong nhiều bài toán Python, **list** là lựa chọn gọn và hiệu quả cho stack; danh sách liên kết giúp minh họa cơ chế liên kết và bất biến biểu diễn.

### Độ phức tạp có phải là một phần của giao diện?

Cần phân biệt:

- **Hợp đồng chức năng:** push/pop trả kết quả nào, giữ thứ tự nào, phản ứng ra sao khi rỗng. Nếu giữ hợp đồng này, mã ứng dụng có thể thay cách cài đặt mà không đổi ý nghĩa.
- **Yêu cầu phi chức năng:** ngân sách bộ nhớ, giới hạn độ trễ, khả năng mở rộng hoặc cam kết độ phức tạp. Đổi cách cài đặt có thể giữ đúng kết quả **nhưng không còn đáp ứng yêu cầu hiệu năng**.

Ví dụ, nếu tài liệu thiết kế yêu cầu **push phải O(1) trong trường hợp xấu nhất theo mô hình cấp phát được giả định**, cài đặt mảng động có lần mở rộng O(n) không đáp ứng yêu cầu đó. Vì thế, **“thay thế được về kết quả” không tự động nghĩa là “thay thế được về hiệu năng”**.

## 8. Cùng một ADT, khác biệt cài đặt ở các cấu trúc khác

### 8.1. Queue: cùng FIFO, chi phí lấy đầu có thể khác

ADT queue đảm bảo phần tử **vào trước ra trước (FIFO)**. Giao diện đơn giản có thể gồm **enqueue(x)**, **dequeue()** và **front()**.

| Biểu diễn | enqueue ở cuối | dequeue ở đầu | Điểm cần chú ý |
| --- | --- | --- | --- |
| Python **list** với append và pop(0) | O(1) trung bình phân bổ | **O(n)** | pop(0) phải dịch chuyển các phần tử còn lại |
| **collections.deque** | **O(1)** ở hai đầu | **O(1)** ở hai đầu | Hợp với thêm/lấy đầu-cuối, không tối ưu cho truy cập chỉ số giữa |
| Danh sách liên kết có cả head và tail | **O(1)** | **O(1)** | Phải cập nhật đúng head/tail khi queue chuyển giữa rỗng và không rỗng |
| Mảng vòng (circular buffer) đủ dung lượng | **O(1)** nếu còn chỗ | **O(1)** | Cần quy tắc cho đầy/rỗng; nếu tự mở rộng, thao tác mở rộng có thể O(n) |

Mã nghiệp vụ dùng enqueue/dequeue theo FIFO có thể giữ nguyên khi đổi biểu diễn. Tuy nhiên, nếu ban đầu cài queue bằng **list.pop(0)** và lưu nhiều phần tử, hiệu năng có thể giảm mạnh dù kết quả vẫn đúng.

### 8.2. Map: tra cứu theo khóa có thể dùng bảng băm hoặc cây

ADT map ánh xạ **khóa duy nhất → giá trị**. Một giao diện có thể gồm **put(key, value)**, **get(key)** và **remove(key)**.

- **Bảng băm:** Tìm/chèn/xóa theo khóa thường **O(1) trung bình**, có thể chậm hơn trong trường hợp va chạm bất lợi; có bộ nhớ cho bảng và không tự duy trì thứ tự **sắp xếp khóa**.
- **Cây tìm kiếm cân bằng:** Tìm/chèn/xóa theo khóa thường **O(log n)**, có thể duyệt khóa tăng dần hiệu quả; cần duy trì liên kết và cân bằng.

Nếu hợp đồng chỉ yêu cầu **lấy giá trị theo khóa**, cả hai là ứng viên. Nếu cần **truy vấn khoảng khóa, lấy khóa nhỏ nhất hoặc duyệt theo thứ tự tăng dần**, phải đưa những khả năng đó vào đặc tả và chọn cài đặt hỗ trợ phù hợp.

**Đừng nhầm thứ tự chèn với thứ tự sắp xếp:** dictionary của Python hiện duy trì thứ tự chèn khi duyệt, nhưng điều đó không có nghĩa các khóa được sắp tăng dần.

### 8.3. Graph: quan hệ không đổi, cách lưu cạnh khác nhau

Một đồ thị có thể cung cấp thao tác **add_edge(u, v)**, **has_edge(u, v)** và **neighbors(u)**. Đặc tả phải nói rõ đồ thị có hướng hay vô hướng, có cho cạnh trùng/cạnh tự nối không, và xử lý đỉnh chưa tồn tại như thế nào.

| Biểu diễn đồ thị | Bộ nhớ | Kiểm tra cạnh u–v | Lấy danh sách đỉnh kề u |
| --- | --- | --- | --- |
| **Danh sách kề** bằng các danh sách thường | **O(V + E)** | **O(deg(u))** nếu dò tuyến tính | **O(deg(u))** để duyệt các hàng xóm đã lưu |
| **Ma trận kề** | **O(V²)** | **O(1)** với chỉ số đỉnh đã biết | **O(V)** để quét một hàng |

V là số đỉnh, E là số cạnh, **deg(u)** là số đỉnh kề của u theo biểu diễn tương ứng. Nếu danh sách kề dùng **tập băm (set)** cho từng đỉnh, kiểm tra cạnh có thể đạt **O(1) trung bình**, đổi lấy bộ nhớ cho cấu trúc băm. Các mức chi phí trên giả định chỉ số đỉnh hoặc cách xác định hàng tương ứng đã có sẵn.

Điều bất biến ở mức đồ thị là **cạnh và quan hệ phải đúng theo đặc tả**; ma trận và danh sách kề chỉ là hai cách biểu diễn khác nhau.

### 8.4. Priority queue: hành vi lấy ưu tiên không buộc phải dùng heap

Một **priority queue** cam kết phép lấy ra trả phần tử có độ ưu tiên cao nhất (theo quy ước so sánh). Có thể dùng:

- Danh sách không sắp xếp: thêm thường **O(1)**; tìm và lấy phần tử ưu tiên có thể **O(n)**.
- Heap nhị phân: xem phần tử ưu tiên nhất **O(1)**, thêm và lấy bỏ thường **O(log n)**.

Nếu độ ưu tiên bằng nhau, đặc tả cần nói rõ có bắt buộc **FIFO giữa các phần tử cùng ưu tiên** hay không. Một heap thông thường **không mặc nhiên bảo đảm** tính ổn định đó; cài đặt có thể gắn số thứ tự tăng dần để thực hiện yêu cầu.

## 9. Thiết kế API đủ rõ để có thể thay cài đặt

### 9.1. Những câu hỏi phải được trả lời trong đặc tả

1. **Trạng thái logic là gì?** Dãy có thứ tự, tập hợp không trùng, ánh xạ khóa–giá trị hay tập đỉnh–cạnh?
2. **Các thao tác công khai là gì?** Tham số, kết quả, cách xác định “đầu”, “cuối” và “ưu tiên”?
3. **Lỗi và dữ liệu biên được xử lý ra sao?** Rỗng, khóa không tồn tại, khóa trùng, chỉ số vượt phạm vi, đỉnh chưa tạo?
4. **Thứ tự có ý nghĩa không?** FIFO, LIFO, tăng dần, thứ tự chèn hay hoàn toàn không cam kết?
5. **Có yêu cầu thời gian/bộ nhớ không?** Ví dụ đọc thường xuyên theo chỉ số, cập nhật hàng triệu lần, phải giữ giới hạn bộ nhớ?
6. **Cấu trúc có cho truy cập hoặc sửa trực tiếp bộ nhớ nội bộ không?** Nếu có, làm sao vẫn bảo đảm bất biến?

### 9.2. Một lỗi thiết kế thường gặp: làm rò rỉ chi tiết lưu trữ

Giả sử lớp stack công khai trả thẳng **_items** cho mã sử dụng. Mã bên ngoài có thể tự sắp xếp, xóa hoặc chèn vào giữa danh sách này. Khi đó:

- Quy tắc chỉ được thêm/lấy ở đỉnh bị đi vòng qua.
- Cài đặt dựa trên nút liên kết sẽ phải giả lập một danh sách nội bộ vốn không tồn tại.
- Khi đổi cách lưu trữ, mã gọi có thể hỏng vì đã phụ thuộc vào một dạng dữ liệu cụ thể.

Cách thiết kế dễ bảo trì là **công khai những thao tác thật sự thuộc hợp đồng**, đồng thời giữ quyền quản lý biểu diễn bên trong lớp hoặc mô-đun. Nếu cần xuất toàn bộ dữ liệu, hãy thiết kế một thao tác riêng và nói rõ nó trả **bản sao, trình lặp hay khung nhìn chỉ đọc**, cùng quy tắc thứ tự.

### 9.3. Một lỗi khác: chỉ kiểm tra kết quả, quên bất biến

Ví dụ cài LinkedStack.pop() vẫn trả phần tử đúng nhưng quên giảm biến **_size**. Một phép kiểm thử chỉ nhìn giá trị pop sẽ bỏ sót lỗi; kiểm tra **len()** sau đó hoặc đối chiếu bất biến sẽ phát hiện.

Khi xây cấu trúc dữ liệu, có thể dùng các tình huống sau để đối chiếu đặc tả: trạng thái rỗng, một phần tử, thêm/xóa lặp lại, gọi peek không được thay đổi dữ liệu, thao tác gây ngoại lệ phải giữ trạng thái hợp lệ. Đây là các **gợi ý xác minh thiết kế**, không thay thế vòng QA chuyên sâu.

## 10. Quy trình thực hành từ đặc tả đến lựa chọn lưu trữ

**Bước 1 — Mô tả nhu cầu nghiệp vụ.** Ví dụ: “Mỗi lần Hoàn tác phải lấy thao tác mới nhất còn lưu”.

**Bước 2 — Định nghĩa trạng thái trừu tượng và hợp đồng.** Chọn ADT stack, viết rõ push, pop, peek, trường hợp rỗng và cách diễn giải độ dài.

**Bước 3 — Chọn biểu diễn ứng viên.** Mảng động hoặc danh sách liên kết; lưu ý phương thức nào sẽ được gọi thường xuyên.

**Bước 4 — Xác định bất biến cho từng biểu diễn.** Với mảng là quy ước đỉnh ở cuối; với linked list là con trỏ đỉnh, chuỗi nút không chu trình và biến đếm nhất quán.

**Bước 5 — Cài đặt để bảo toàn đặc tả và bất biến.** Sau mỗi thao tác thành công, trạng thái cụ thể phải tiếp tục biểu diễn đúng trạng thái logic.

**Bước 6 — Đánh giá chi phí.** So sánh chi phí của các thao tác chủ đạo, lượng bộ nhớ phụ, chi phí cấp phát và tình huống dữ liệu xấu nhất cần đáp ứng.

**Bước 7 — Kiểm chứng bằng cách gọi qua giao diện công khai.** Dùng cùng tập tình huống cho các cài đặt ứng viên; tách riêng việc kiểm tra **tính đúng** khỏi đo **hiệu năng**.

## 11. Tự kiểm tra

**Câu 1.** Một stack dùng mảng động và một stack dùng danh sách liên kết đều hỗ trợ push/pop theo LIFO. Điểm nào thuộc đặc tả, điểm nào thuộc chi tiết lưu trữ?

**Câu 2.** Một queue dùng Python list.pop(0) và một queue dùng collections.deque đều trả phần tử theo FIFO. Có thể kết luận hai queue sẽ có cùng hiệu năng không? Vì sao?

**Câu 3.** Trong LinkedStack, sau khi thêm ba phần tử, biến _size là 3 nhưng chuỗi next chỉ có hai nút. Điều gì đã sai?

**Câu 4.** Ứng dụng cần tìm người dùng theo ID và đồng thời phải liệt kê ID theo thứ tự tăng dần. Vì sao chỉ nói “cần giao diện get(id)” là chưa đủ?

**Câu 5.** Nếu người gọi truy cập trực tiếp trường _items rồi sắp xếp danh sách, việc thay ArrayStack bằng LinkedStack sẽ gặp vấn đề gì?

<details>
<summary>Gợi ý đáp án</summary>

1. **push/pop và quy tắc LIFO** là đặc tả hành vi; **mảng động, nút liên kết, con trỏ và bố trí bộ nhớ** là chi tiết biểu diễn/cài đặt.
2. Không. Với list.pop(0), lấy đầu thường **O(n)** do dịch chuyển phần tử; với deque, lấy đầu thường **O(1)**.
3. **Bất biến biểu diễn bị vi phạm**: biến đếm không phản ánh đúng số nút thực tế; cần sửa thao tác cập nhật _size hoặc chuỗi liên kết.
4. Vì yêu cầu **duyệt theo thứ tự tăng dần** cũng phải được ghi vào đặc tả. Bảng băm thuận tra cứu đúng khóa; cây tìm kiếm cân bằng có thể thuận cho truy vấn theo thứ tự.
5. Mã gọi đã phụ thuộc vào biểu diễn cụ thể. LinkedStack không có cùng danh sách _items; hơn nữa việc sửa nội bộ có thể đi vòng qua hợp đồng và phá vỡ quy tắc stack.

</details>

## Ghi nhớ

**Giao diện và đặc tả** xác định những gì cấu trúc dữ liệu phải cung cấp cho mã sử dụng; **biểu diễn và cài đặt** quyết định cấu trúc thực hiện các lời hứa đó bằng cách nào. Hai cài đặt có thể **tương đương về hành vi** nhưng khác **độ phức tạp thời gian, bộ nhớ và đặc tính hiệu năng thực tế**. Muốn thiết kế cấu trúc có thể thay thế và kiểm chứng, hãy viết rõ **hợp đồng thao tác**, giữ **bất biến biểu diễn**, rồi lựa chọn cách lưu trữ theo khối lượng công việc cần xử lý.
