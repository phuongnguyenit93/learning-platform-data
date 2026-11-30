# Đặc tả kiểu dữ liệu trừu tượng bằng tập phép toán

Trong một chương trình, ta thường cần lưu dữ liệu rồi thực hiện các thao tác như thêm, lấy, tìm kiếm hoặc xóa. Cùng một nhu cầu có thể được cài đặt bằng mảng, danh sách liên kết, bảng băm, cây hay heap. Trước khi chọn cách lưu trữ, cần trả lời câu hỏi quan trọng hơn: **đối tượng dữ liệu phải cho phép làm gì và mỗi thao tác có ý nghĩa gì?**

Đó là vai trò của **kiểu dữ liệu trừu tượng** (*Abstract Data Type*, viết tắt **ADT**). Bài học thuộc phần **Đặc tả và chi phí** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**: xây dựng nền tảng cấu trúc dữ liệu từ mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap đến đồ thị; hiểu bất biến, thao tác và chi phí thời gian, bộ nhớ để chọn cấu trúc phù hợp với bài toán.

Sau bài này, bạn có thể:

- Phân biệt **đặc tả ADT** với **cấu trúc dữ liệu cài đặt ADT**.
- Mô tả ADT bằng tập trạng thái, tập phép toán, đầu vào/đầu ra, tiền điều kiện, hậu điều kiện và bất biến.
- Đặc tả được một stack và vận dụng cách làm tương tự cho queue, tập hợp, ánh xạ, hàng đợi ưu tiên và đồ thị.
- Đọc bảng chi phí thao tác để chọn cách cài đặt mà vẫn giữ nguyên hợp đồng hành vi của ADT.

## 1. ADT là hợp đồng hành vi, không phải cách lưu dữ liệu

Một ADT quy định **người sử dụng có thể quan sát và thực hiện những gì** đối với một loại dữ liệu. Đặc tả tốt trả lời được bốn nhóm câu hỏi:

1. **Trạng thái hợp lệ:** Dữ liệu đang biểu diễn điều gì? Những trạng thái nào được phép tồn tại?
2. **Phép toán:** Có thể tạo, truy vấn, cập nhật hoặc loại bỏ phần tử bằng những phép toán nào?
3. **Ngữ nghĩa:** Mỗi phép toán có đầu vào, kết quả và ảnh hưởng đến trạng thái ra sao? Điều gì xảy ra với đầu vào không hợp lệ?
4. **Giới hạn và cam kết:** Có cho phép phần tử trùng, khóa trùng, trạng thái rỗng, giá trị `null`, thứ tự duyệt, dung lượng tối đa hay không? Có yêu cầu nào về độ phức tạp không?

Ví dụ, **stack (ngăn xếp)** có quy tắc *vào sau, ra trước* (LIFO). Người dùng chỉ cần biết `push(x)` đặt `x` lên đỉnh và `pop()` lấy phần tử ở đỉnh. Đặc tả không bắt buộc stack phải dùng mảng động hay danh sách liên kết.

| Góc nhìn | ADT | Cấu trúc dữ liệu/cài đặt |
| --- | --- | --- |
| Quan tâm | Tập phép toán và hành vi quan sát được | Cách bố trí phần tử và tổ chức bộ nhớ |
| Ví dụ với stack | `push`, `pop`, `peek`, `isEmpty` và quy tắc LIFO | Mảng động; danh sách liên kết đơn |
| Ví dụ với map | Gán giá trị cho khóa, tra cứu, xóa khóa | Bảng băm; cây tìm kiếm cân bằng |
| Tiêu chí đúng | Phép toán tuân thủ hợp đồng | Mọi đường đi của mã đều bảo toàn hợp đồng và bất biến cài đặt |
| Tiêu chí hiệu quả | Nêu nhu cầu hiệu năng nếu cần | Đo và phân tích thời gian, bộ nhớ theo kích thước dữ liệu |

**Lưu ý:** Tên phương thức có thể thay đổi theo ngôn ngữ hoặc thư viện (`push`/`append`, `peek`/`top`). Tên gọi không tự quyết định ADT; **hành vi đã cam kết** mới là căn cứ.

## 2. Các thành phần của một đặc tả bằng tập phép toán

Có thể mô hình hóa một ADT bằng tập trạng thái trừu tượng \(S\), một trạng thái khởi tạo \(s_0\) và tập phép toán \(O\). Mỗi phép toán nhận trạng thái hiện tại \(s\) cùng đối số \(x\), rồi xác định trạng thái tiếp theo \(s'\) và kết quả trả về \(y\):

\[
o(s,x)=(s',y).
\]

Đây là **mô hình đặc tả**; một API hướng đối tượng có thể thay đổi đối tượng tại chỗ và chỉ trả về `y`, thay vì trả về cả `s'`. Hai cách biểu diễn vẫn có cùng ngữ nghĩa nếu chuỗi phép toán cho ra những quan sát tương đương.

Một phép toán cần được mô tả ít nhất qua các phần sau:

| Thành phần | Câu hỏi cần trả lời | Minh họa với `pop` của stack |
| --- | --- | --- |
| Chữ ký (*signature*) | Nhận gì, trả gì? | `pop() -> T` với `T` là kiểu phần tử |
| Tiền điều kiện (*precondition*) | Khi nào phép toán hợp lệ? | Stack đang có ít nhất một phần tử |
| Hậu điều kiện (*postcondition*) | Sau khi chạy đúng, điều gì phải đúng? | Trả về đỉnh cũ và bỏ đúng phần tử ấy khỏi stack |
| Trạng thái thay đổi | Dữ liệu biến đổi thế nào? | Kích thước giảm một; phần tử còn lại giữ nguyên thứ tự |
| Lỗi/ngoại lệ | Xử lý đầu vào không hợp lệ thế nào? | `pop()` trên stack rỗng ném lỗi `EmptyStack` hoặc trả `Result` lỗi theo hợp đồng đã chọn |
| Bất biến (*invariant*) | Điều gì phải đúng ở mọi trạng thái hợp lệ? | Kích thước không âm; phần tử trên đỉnh là phần tử được đẩy vào gần nhất mà chưa bị lấy ra |

### 2.1. Ba loại phép toán thường gặp

- **Khởi tạo:** `create`, `empty`, `fromItems` tạo một trạng thái ban đầu hợp lệ.
- **Truy vấn:** `size`, `isEmpty`, `peek`, `contains` đọc thông tin nhưng không làm thay đổi trạng thái trừ khi hợp đồng nói rõ khác đi.
- **Cập nhật:** `insert`, `push`, `dequeue`, `remove`, `put` làm thay đổi tập phần tử hoặc quan hệ giữa chúng.

Một phương thức có thể vừa cập nhật vừa trả kết quả: `pop()` xóa một phần tử và trả về phần tử đó. Vì thế việc phân loại không thay cho đặc tả đầu vào, đầu ra và tác dụng phụ.

### 2.2. Tiền điều kiện khác với quy ước báo lỗi

Viết “`pop` yêu cầu stack không rỗng” mới chỉ xác định **miền đầu vào hợp lệ**. Để người dùng triển khai và kiểm thử thống nhất, cần chọn một trong các hợp đồng rõ ràng:

- **Phép toán từng phần:** `pop` chỉ được gọi khi `isEmpty() == false`; gọi sai tiền điều kiện nằm ngoài hành vi được đặc tả.
- **Phép toán có xử lý lỗi:** `pop` trả về kết quả thành công hoặc lỗi `EmptyStack`; trạng thái giữ nguyên khi lỗi xảy ra.

Không nên vừa tuyên bố `pop` trên stack rỗng trả `null` vừa cho phép lưu `null` như một phần tử, vì khi đó người dùng khó phân biệt “đỉnh thực sự là `null`” với “không có phần tử”. Một kiểu kết quả phân biệt rõ *thành công/thất bại* hoặc một ngoại lệ cụ thể sẽ tránh nhập nhằng.

### 2.3. Bất biến ở mức trừu tượng và mức cài đặt

**Bất biến trừu tượng** mô tả ý nghĩa dữ liệu. Với map, mỗi khóa hiện diện gắn với đúng một giá trị hiện thời; với set, một giá trị không xuất hiện nhiều lần theo quy tắc so sánh bằng nhau của tập hợp.

**Bất biến cài đặt** phụ thuộc cấu trúc cụ thể. Stack dùng mảng có thể phải duy trì `0 <= count <= capacity`; stack dùng danh sách liên kết cần bảo đảm các nút nối đúng hướng và không tạo chu trình ngoài ý muốn. Người sử dụng ADT không cần biết các bất biến nội bộ, nhưng mã cài đặt phải duy trì chúng sau mỗi phép toán.

## 3. Đặc tả đầy đủ ví dụ: Stack\<T\>

Giả sử stack chứa phần tử kiểu `T`. Ta mô tả **trạng thái trừu tượng** bằng một dãy hữu hạn \([a_1,a_2,\ldots,a_n]\), viết từ **đáy đến đỉnh**. Dãy rỗng \([]\) là trạng thái khởi tạo; phần tử cuối \(a_n\) là đỉnh khi \(n>0\). Trạng thái phải tuân thủ quy tắc LIFO: phép lấy ra luôn chọn phần tử được thêm vào gần nhất mà chưa bị lấy ra.

### 3.1. Tập phép toán

| Phép toán | Đầu vào → đầu ra | Điều kiện và ngữ nghĩa |
| --- | --- | --- |
| `create()` | Không có → `Stack<T>` | Tạo stack rỗng |
| `push(x)` | `T` → không có | Thêm `x` làm đỉnh mới; kích thước tăng một |
| `peek()` | Không có → `T` | Trả về đỉnh hiện tại, không làm thay đổi stack; báo lỗi nếu rỗng |
| `pop()` | Không có → `T` | Trả về rồi xóa đỉnh; báo lỗi nếu rỗng |
| `size()` | Không có → số nguyên | Trả số phần tử hiện có; không thay đổi trạng thái |
| `isEmpty()` | Không có → boolean | Đúng khi và chỉ khi `size() == 0` |

Trong bảng này, `push`, `pop` là các phép toán thay đổi đối tượng tại chỗ; khi báo lỗi `peek`/`pop`, ta chọn quy ước **stack không đổi**. Với một stack có giới hạn dung lượng, còn phải đặc tả `push` khi đầy. Ở đây ta dùng stack có thể tăng kích thước cho đến khi hết tài nguyên thực thi.

### 3.2. Quy tắc chuyển trạng thái và phương trình đặc tả

Gọi \(S\) là một dãy trạng thái hợp lệ, \(x\) là phần tử, và \(S\mathbin{+\!+}[x]\) là thao tác nối thêm `x` vào cuối dãy:

\[
\begin{aligned}
\mathrm{create}() &= [],\\
\mathrm{push}(S,x) &= S\mathbin{+\!+}[x],\\
\mathrm{peek}(S\mathbin{+\!+}[x]) &= x,\\
\mathrm{pop}(S\mathbin{+\!+}[x]) &= (S,x),\\
\mathrm{size}(S) &= |S|,\\
\mathrm{isEmpty}(S) &= (|S|=0).
\end{aligned}
\]

Ở đây `pop` được viết dưới dạng toán học `(trạng thái mới, phần tử trả về)`. Phương trình `pop(push(S, x)) = (S, x)` nói rằng thêm `x` rồi lấy ngay đỉnh sẽ lấy đúng `x` và khôi phục trạng thái trừu tượng ban đầu. Nó không khẳng định vùng nhớ hoặc địa chỉ các phần tử phải giống hệt như trước.

**Ví dụ theo chuỗi thao tác:**

```text
Ban đầu:              []             size = 0
push(12):             [12]           size = 1
push(27):             [12, 27]       size = 2
peek() -> 27:        [12, 27]       không thay đổi
pop()  -> 27:        [12]           size = 1
push(35):             [12, 35]       size = 2
pop()  -> 35:        [12]           size = 1
pop()  -> 12:        []             size = 0
pop()  -> EmptyStack: []             trạng thái giữ nguyên
```

Chuỗi này kiểm tra cả **giá trị trả về**, **thứ tự LIFO**, **số phần tử**, **tính bất biến của truy vấn** và **cách xử lý trường hợp rỗng**. Chỉ kiểm tra `size()` sau mỗi lần gọi là chưa đủ: một cài đặt lấy nhầm phần tử đáy vẫn có thể trả đúng kích thước.

### 3.3. Một cài đặt thỏa đặc tả

Python `list` có thao tác thêm và lấy phần tử ở cuối, nên có thể cài đặt stack như sau:

```python
from typing import Generic, TypeVar

T = TypeVar("T")


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, value: T) -> None:
        self._items.append(value)

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("peek trên stack rỗng")
        return self._items[-1]

    def pop(self) -> T:
        if self.is_empty():
            raise IndexError("pop trên stack rỗng")
        return self._items.pop()

    def size(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return not self._items


stack = Stack[int]()
stack.push(12)
stack.push(27)
assert stack.peek() == 27
assert stack.pop() == 27
assert stack.pop() == 12
assert stack.is_empty()
```

Tên `is_empty` tuân theo phong cách đặt tên Python nhưng có cùng ngữ nghĩa với `isEmpty` trong bảng đặc tả. `IndexError` là lựa chọn báo lỗi của **cài đặt minh họa**; API thực tế có thể định nghĩa một ngoại lệ `EmptyStack` riêng. Phần tử `_items` là chi tiết nội bộ, không thuộc hợp đồng công khai của ADT.

Với cách cài đặt trên, `peek`, `pop` ở cuối mảng, `size` và `is_empty` có thời gian \(O(1)\); `push` có **thời gian khấu hao** \(O(1)\), nhưng lần mảng động cần cấp phát lại và sao chép có thể tốn \(O(n)\). Bộ nhớ chứa \(n\) phần tử là \(O(n)\), chưa kể phần dung lượng dự trữ của mảng động.

## 4. Đặc tả các ADT khác bằng cách đặt câu hỏi về phép toán

Mỗi ADT có một quy tắc truy cập khác nhau. Hãy bắt đầu bằng **ngữ nghĩa nghiệp vụ**, rồi mới quyết định cấu trúc lưu trữ.

| ADT | Trạng thái trừu tượng | Phép toán cốt lõi | Quy tắc phải nói rõ |
| --- | --- | --- | --- |
| **Sequence/List** | Dãy có thứ tự, có thể trùng | `get(i)`, `set(i,x)`, `insert(i,x)`, `removeAt(i)`, `size()` | Chỉ số bắt đầu từ 0 hay 1; khi `i` ngoài phạm vi |
| **Stack** | Dãy quan sát qua đỉnh | `push(x)`, `pop()`, `peek()` | LIFO; xử lý stack rỗng |
| **Queue** | Dãy có đầu và cuối | `enqueue(x)`, `dequeue()`, `front()` | FIFO; khi hàng đợi rỗng |
| **Deque** | Dãy cho phép truy cập hai đầu | `addFirst`, `addLast`, `removeFirst`, `removeLast` | Hai đầu độc lập; xử lý rỗng |
| **Set** | Tập giá trị phân biệt | `add(x)`, `remove(x)`, `contains(x)` | Quy tắc bằng nhau; thêm trùng có tác dụng gì |
| **Map/Dictionary** | Tập cặp khóa–giá trị, khóa duy nhất | `put(k,v)`, `get(k)`, `remove(k)`, `containsKey(k)` | `put` khi khóa đã tồn tại; tra khóa vắng mặt |
| **Priority Queue** | Tập mục có độ ưu tiên | `insert(x,p)`, `peekMin()`, `extractMin()` | Ưu tiên thấp nhất hay cao nhất được lấy trước; cách xử lý đồng mức ưu tiên |
| **Graph** | Tập đỉnh và tập cạnh | `addVertex(v)`, `addEdge(u,v)`, `neighbors(v)`, `hasEdge(u,v)` | Có hướng/vô hướng; có cho cạnh song song, khuyên, trọng số không |

### 4.1. Phân biệt FIFO và ưu tiên

Với queue FIFO, nếu gọi `enqueue(A)`, `enqueue(B)`, `enqueue(C)` thì ba lần `dequeue()` hợp lệ lần lượt trả `A`, `B`, `C`. Ngay cả khi `C` “quan trọng hơn”, một queue thông thường vẫn không tự đổi thứ tự.

Với priority queue kiểu **min-priority**, nếu thêm `(A, 5)`, `(B, 2)`, `(C, 4)`, thì `extractMin()` trả `B` trước. Nếu hai phần tử cùng mức ưu tiên, đặc tả cần nói rõ liệu chúng có được giữ thứ tự đến trước hay có thể lấy ra theo bất kỳ thứ tự nào. **Heap nhị phân** là một cách triển khai priority queue, chứ từ “heap” không tự quy định toàn bộ hợp đồng về các mục đồng ưu tiên.

### 4.2. Map cần quy định thế nào là “cùng khóa”

Xét chuỗi thao tác:

```text
put("user-7", "An")
put("user-7", "Bình")
get("user-7")      -> "Bình"
size()             -> 1
remove("user-7")
containsKey("user-7") -> false
```

Đây là đặc tả **map với phép ghi đè khi khóa đã tồn tại**. Nếu bài toán yêu cầu một khóa có nhiều giá trị, cần chọn ADT khác, chẳng hạn *multimap*, thay vì âm thầm sửa cách hiểu của `put`.

Quy tắc so sánh và băm khóa cũng phải nhất quán với khái niệm “cùng khóa”. Khi dùng bảng băm, hai khóa được xem là bằng nhau phải có mã băm tương thích; khóa thay đổi giá trị tham gia so sánh/băm trong thời gian lưu có thể làm hỏng khả năng tìm lại phần tử. Đây là yêu cầu của cài đặt bảng băm nhằm thực thi đúng ngữ nghĩa map.

### 4.3. Đồ thị cần xác định mô hình cạnh trước khi viết mã

Một API `addEdge(u, v)` vẫn chưa đủ rõ. Giả sử `V = {A, B, C}` và thêm cạnh `(A, B)`:

- Với **đồ thị vô hướng**, `hasEdge(A, B)` và `hasEdge(B, A)` đều đúng.
- Với **đồ thị có hướng**, chỉ có cung `A -> B`; cung `B -> A` không tự xuất hiện.
- Nếu cho phép **cạnh song song**, `addEdge(A, B)` hai lần có thể tạo hai cạnh phân biệt; nếu là *simple graph*, phép thêm thứ hai có thể không thay đổi đồ thị.
- Nếu `u` hoặc `v` chưa tồn tại, API phải quy định tự thêm đỉnh hay báo lỗi.

Với `neighbors(v)`, cần nói rõ kết quả là tập, dãy, bộ lặp hay tập các cạnh; thứ tự trả về có ý nghĩa hay không. Khi chuyển từ danh sách kề sang ma trận kề, các quyết định trên **không được tự ý thay đổi** nếu vẫn tuyên bố thực thi cùng một ADT.

## 5. Liên hệ đặc tả với chi phí thời gian và bộ nhớ

Một ADT có thể có nhiều cài đặt hợp lệ với chi phí khác nhau. Sau khi xác định phép toán cần dùng và tần suất sử dụng, ta mới so sánh độ phức tạp của các cách cài đặt.

Quy ước: \(n\) là số phần tử; \(V\) là số đỉnh; \(E\) là số cạnh; \(\deg(v)\) là số cạnh kề đỉnh \(v\). Chi phí dưới đây mô tả **các cài đặt điển hình**, không phải bảo đảm mặc định của tên ADT.

| Nhu cầu/ADT | Cài đặt thường gặp | Chi phí thao tác tiêu biểu | Chi phí bộ nhớ và điểm cần lưu ý |
| --- | --- | --- | --- |
| Truy cập theo chỉ số của sequence | Mảng động | `get(i)` \(O(1)\); chèn/xóa giữa dãy \(O(n)\) | \(O(n)\), có thể dự trữ thêm dung lượng |
| Chèn/xóa cạnh nút đã biết | Danh sách liên kết đơn | Chèn/xóa sau nút đã biết \(O(1)\); tìm nút hoặc truy cập vị trí \(O(n)\) | \(O(n)\), tốn thêm liên kết cho mỗi nút |
| Stack LIFO | Mảng động hoặc danh sách liên kết tại đầu | `push`/`pop` \(O(1)\) khấu hao với mảng động; \(O(1)\) với danh sách liên kết đầu | Đều \(O(n)\); khác nhau về cấp phát và tính cục bộ bộ nhớ |
| Queue FIFO | Mảng vòng hoặc danh sách liên kết có con trỏ hai đầu | `enqueue`/`dequeue` \(O(1)\) khấu hao với mảng vòng động; \(O(1)\) với danh sách hai đầu | \(O(n)\); tránh dịch chuyển toàn bộ phần tử khi lấy đầu |
| Map/Set cần tra cứu nhanh | Bảng băm | Thêm/tìm/xóa thường \(O(1)\) **kỳ vọng/trung bình**, trường hợp xấu có thể \(O(n)\) | \(O(n)\) trung bình về vùng lưu trữ, thêm vùng trống cho bảng |
| Map/Set cần giữ thứ tự khóa | Cây tìm kiếm cân bằng | Tìm/thêm/xóa \(O(\log n)\) trường hợp xấu | \(O(n)\); có thể duyệt khóa theo thứ tự |
| Priority queue | Heap nhị phân | `peekMin` \(O(1)\), `insert` và `extractMin` \(O(\log n)\) | \(O(n)\); không hỗ trợ tìm kiếm bất kỳ khóa nào ở \(O(1)\) |
| Đồ thị thưa | Danh sách kề | Duyệt `neighbors(v)` \(O(\deg(v))\); dò một cạnh có thể \(O(\deg(v))\) | \(O(V+E)\) |
| Đồ thị dày hoặc kiểm tra cạnh nhiều | Ma trận kề | `hasEdge(u,v)` \(O(1)\); duyệt tất cả láng giềng của một đỉnh \(O(V)\) | \(O(V^2)\) |

Chi phí trong bảng cần được hiểu đúng:

- **Trường hợp xấu (*worst case*)** là giới hạn khi đầu vào gây ra công việc nhiều nhất theo mô hình xét đến. Tìm kiếm trong bảng băm có thể suy giảm nếu va chạm nghiêm trọng.
- **Khấu hao (*amortized*)** tính trung bình trên cả một chuỗi thao tác. Một lần thêm vào mảng động có thể phải sao chép \(n\) phần tử, nhưng tổng chi phí của nhiều lần thêm liên tiếp vẫn cho ra \(O(1)\) khấu hao mỗi lần khi chính sách tăng dung lượng phù hợp.
- **Kỳ vọng (*expected*)** dựa trên giả thiết xác suất, ví dụ về hàm băm/phân bố khóa. Đó không phải bảo đảm tất cả các đầu vào đều nhanh.
- **Bộ nhớ** cũng là một phần của quyết định: bảng băm dành vùng trống để giảm va chạm; danh sách liên kết mang thêm con trỏ; ma trận kề cấp phát theo bình phương số đỉnh ngay cả khi ít cạnh.

Không thể kết luận “ADT map là \(O(1)\)” khi chưa nói map được triển khai bằng gì, thao tác nào, giả định nào và đang xét kỳ vọng hay trường hợp xấu. Tương tự, một queue cài bằng `list.pop(0)` của Python phải dịch chuyển các phần tử phía sau và tốn \(O(n)\) mỗi lần lấy đầu; `collections.deque.popleft()` phù hợp hơn cho nhu cầu FIFO vì lấy đầu \(O(1)\).

## 6. Quy trình viết đặc tả từ một yêu cầu thực tế

Giả sử một hệ thống cần **xử lý yêu cầu theo thứ tự nhận được**. Không nên chọn ngay mảng hay danh sách liên kết. Hãy đi lần lượt qua các bước:

1. **Nêu hành vi quan sát:** yêu cầu đến trước phải được xử lý trước (FIFO); yêu cầu đang chờ không tự đổi vị trí.
2. **Định nghĩa trạng thái:** một dãy yêu cầu chưa xử lý, từ đầu hàng đến cuối hàng.
3. **Chọn phép toán tối thiểu:** `enqueue(request)`, `dequeue()`, `front()`, `size()`, `isEmpty()`.
4. **Ghi hợp đồng:** `enqueue(x)` nối `x` ở cuối; `dequeue()` trả và xóa phần tử ở đầu; `front()` chỉ đọc phần tử đầu; lấy đầu khi rỗng phải cho kết quả lỗi được định nghĩa.
5. **Xác định ranh giới:** có giới hạn độ dài hàng đợi không; xử lý khi đầy thế nào; nhiều luồng có gọi đồng thời không; có cần lưu bền sau khi tắt hệ thống không.
6. **Đặt mục tiêu chi phí:** nếu số thao tác vào/ra lớn, cần `enqueue` và `dequeue` gần \(O(1)\); nếu thường truy cập yêu cầu ở vị trí bất kỳ thì queue đơn thuần chưa chắc là giao diện đủ dùng.
7. **Chọn và kiểm chứng cài đặt:** mảng vòng hoặc deque là ứng viên; kiểm thử chuỗi thao tác và trường hợp rỗng/đầy, sau đó đo tải thực tế nếu hiệu năng quan trọng.

Ví dụ kiểm tra hành vi độc lập với cấu trúc bên dưới:

```text
enqueue(R1)          trạng thái: [R1]
enqueue(R2)          trạng thái: [R1, R2]
front() -> R1        trạng thái: [R1, R2]
dequeue() -> R1      trạng thái: [R2]
enqueue(R3)          trạng thái: [R2, R3]
dequeue() -> R2      trạng thái: [R3]
```

Nếu sau này chuyển từ danh sách liên kết sang mảng vòng, chuỗi kết quả này vẫn phải giữ nguyên. Đó là lợi ích thực tiễn của một **hợp đồng ADT ổn định**.

## 7. Những điểm dễ nhầm khi viết đặc tả

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “ADT là một class.” | Class là phương tiện cài đặt/gói API trong một số ngôn ngữ; ADT là khái niệm và hợp đồng hành vi độc lập ngôn ngữ. |
| “Có tên hàm là đã đủ đặc tả.” | `remove(x)` còn phải xác định xóa một hay tất cả bản sao, kết quả khi không tìm thấy, và trạng thái sau thao tác. |
| “Stack phải dùng mảng.” | Stack cũng có thể dùng danh sách liên kết; yêu cầu chính là LIFO và hợp đồng của các phép toán. |
| “Set là list không cho phép phần tử trùng.” | Set không mặc định cung cấp thứ tự vị trí hay truy cập theo chỉ số; phải xác định rõ phép so sánh phần tử. |
| “Hash table là ADT map.” | Hash table là một cách triển khai map hoặc set, với giả định và chi phí riêng. |
| “Priority queue luôn FIFO với phần tử đồng ưu tiên.” | Chỉ đúng khi hợp đồng yêu cầu ổn định thứ tự và cài đặt bảo đảm điều đó. |
| “Phép toán nhanh nhất luôn tốt nhất.” | Cần xét *tập thao tác*, tần suất sử dụng, bảo đảm trường hợp xấu, chi phí bộ nhớ và tính đơn giản của hệ thống. |

Khi viết một đặc tả, hãy tự kiểm tra rằng hai người cài đặt độc lập có thể đọc cùng tài liệu và thống nhất: **đầu vào nào hợp lệ, kết quả nào phải xuất hiện, trạng thái đổi như thế nào, và trường hợp biên được xử lý ra sao**. Nếu chưa thống nhất được, tài liệu còn thiếu ngữ nghĩa.

## 8. Bài tập tự kiểm tra

**Bài 1 — Hành vi stack.** Bắt đầu với stack rỗng, lần lượt gọi `push(4)`, `push(9)`, `pop()`, `push(2)`, `peek()`. Hãy cho biết giá trị trả về của `pop`, `peek` và trạng thái cuối (đáy → đỉnh).

**Bài 2 — Hợp đồng map.** Viết hậu điều kiện của `put(k, v)` khi khóa `k` đã tồn tại, theo quy ước ghi đè. `size()` có thay đổi không? Vì sao?

**Bài 3 — Chọn cài đặt.** Một dịch vụ lưu hàng triệu khóa, cần truy vấn chính xác nhanh và không cần duyệt khóa theo thứ tự. Một dịch vụ khác phải thường xuyên liệt kê khóa theo thứ tự tăng dần. Bạn sẽ cân nhắc bảng băm hay cây tìm kiếm cân bằng cho mỗi dịch vụ? Nêu giả định về chi phí.

**Bài 4 — Đồ thị.** Hãy bổ sung hợp đồng cho `addEdge(u,v)` và `neighbors(v)` trong một đồ thị **có hướng, không cho cạnh song song**. Cần quy định thêm gì khi `u` hoặc `v` chưa có trong tập đỉnh?

<details>
<summary>Gợi ý đáp án</summary>

1. `pop()` trả `9`; `peek()` trả `2`; trạng thái cuối là `[4, 2]`.
2. Giá trị gắn với `k` được thay bằng `v`, các khóa khác giữ nguyên; `size()` không đổi vì số khóa phân biệt không tăng.
3. Trường hợp đầu thường cân nhắc bảng băm với tra cứu \(O(1)\) kỳ vọng; trường hợp sau thường cân nhắc cây tìm kiếm cân bằng với thao tác \(O(\log n)\) và duyệt khóa có thứ tự. Còn phải xem tải, phân bố khóa và bộ nhớ.
4. Chẳng hạn: `addEdge(u,v)` chỉ thêm cung `u -> v` nếu chưa có; `neighbors(v)` trả tập các đỉnh đích của cung xuất phát từ `v`. Phải chọn rõ chính sách tự tạo đỉnh thiếu hoặc báo lỗi; cũng cần nêu cách xử lý khuyên `v -> v` và việc thứ tự duyệt có được bảo đảm không.

</details>

## 9. Ghi nhớ

**Đặc tả ADT đi từ phép toán đến ngữ nghĩa.** Trước khi chọn mảng, danh sách liên kết, bảng băm, cây, heap hay biểu diễn đồ thị, hãy xác định các trạng thái hợp lệ; chữ ký, tiền điều kiện, hậu điều kiện, lỗi và bất biến của từng phép toán. Sau đó mới phân tích chi phí cho những chuỗi thao tác thực sự xuất hiện trong bài toán. Một cài đặt tốt phải vừa **giữ đúng hợp đồng**, vừa đáp ứng **mục tiêu thời gian và bộ nhớ**.
