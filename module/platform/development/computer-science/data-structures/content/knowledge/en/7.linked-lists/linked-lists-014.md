# So sánh chi phí cấp phát, bộ nhớ đệm và dịch chuyển dữ liệu với mảng

Trong chương **Danh sách liên kết** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta đã biết mảng và danh sách liên kết đều có thể biểu diễn một dãy phần tử. Tuy nhiên, hai cấu trúc được lưu trong bộ nhớ theo cách khác nhau, nên dù có cùng độ phức tạp Big-O ở một số thao tác, chúng vẫn có thể khác biệt lớn về thời gian chạy và bộ nhớ thực tế.

Bài này đối chiếu ba nhóm chi phí cốt lõi:

1. **Cấp phát và giải phóng bộ nhớ:** mảng dùng một vùng chứa liên tiếp; danh sách liên kết thường cấp phát nhiều nút riêng lẻ.
2. **Bộ nhớ đệm CPU (CPU cache) và tính cục bộ dữ liệu:** cách các phần tử nằm trong bộ nhớ ảnh hưởng tới tốc độ đọc/duyệt.
3. **Dịch chuyển dữ liệu khi cập nhật:** mảng thường phải dời phần tử để giữ thứ tự; danh sách liên kết thường chỉ đổi một số liên kết khi đã biết vị trí.

Từ đó, ta học cách phân biệt chi phí **tìm vị trí**, **cấp phát**, **thay đổi cấu trúc** và **duyệt dữ liệu**, đồng thời liên hệ đến mảng động, stack, queue, bảng băm, cây, heap và đồ thị để chọn đúng cấu trúc theo thao tác và ràng buộc thời gian/bộ nhớ.

## 1. Hai cách biểu diễn một dãy phần tử

Cho dãy logic `[10, 20, 30, 40]`.

### 1.1. Mảng lưu các ô theo thứ tự liên tiếp

Với mảng chứa phần tử có kích thước cố định `w`, các ô được đặt nối tiếp trong vùng nhớ:

```text
Địa chỉ tượng trưng: base   base+w base+2w base+3w
Chỉ số:              0       1       2       3
                    ┌──────┬──────┬──────┬──────┐
                    │  10  │  20  │  30  │  40  │
                    └──────┴──────┴──────┴──────┘
```

Địa chỉ phần tử thứ `i` có thể tính theo công thức:

\[
\operatorname{address}(a[i]) = \operatorname{base} + i \cdot w.
\]

Bởi vậy, đọc hoặc ghi `a[i]` theo chỉ số hợp lệ có **O(1)** thời gian trên mô hình truy cập ngẫu nhiên. Khi duyệt `a[0], a[1], a[2], ...`, chương trình thường truy cập các vị trí gần nhau trong bộ nhớ.

**Điều kiện của sơ đồ:** ví dụ minh họa một mảng **chứa trực tiếp các giá trị cố định kích thước**. Trong Python, `list` là một mảng động chứa các **tham chiếu đối tượng**; các ô tham chiếu được quản lý liên tiếp, nhưng các đối tượng mà chúng trỏ đến có thể nằm rải rác. Do đó, không phải lúc nào “mảng liên tiếp” cũng đồng nghĩa **mọi dữ liệu bên trong đối tượng** nằm liên tiếp.

### 1.2. Danh sách liên kết nối các nút bằng tham chiếu

Một danh sách liên kết đơn (*singly linked list*) gồm các nút. Mỗi nút chứa giá trị và tham chiếu tới nút tiếp theo:

```text
        head
         │
         ▼
       ┌──────┬──────┐       ┌──────┬──────┐       ┌──────┬──────┐
       │ 10   │ next ├──────►│ 20   │ next ├──────►│ 30   │ next ├──┐
       └──────┴──────┘       └──────┴──────┘       └──────┴──────┘  │
          0x1000                0x9000                0x3000        │
                                                                    ▼
                                                                   None
```

Các địa chỉ trong sơ đồ chỉ là **ví dụ giả định** để thấy các nút không cần nằm cạnh nhau. Muốn đi từ `10` tới `20` phải đọc trường `next` của nút `10`, chứ không thể dựa vào phép cộng địa chỉ theo chỉ số.

Nếu cài đặt danh sách liên kết đôi (*doubly linked list*), mỗi nút thường có cả `prev` và `next`. Điều này hỗ trợ di chuyển về hai hướng khi đã giữ con trỏ đến nút hiện tại, nhưng làm tăng bộ nhớ liên kết và số con trỏ phải cập nhật.

### 1.3. Invariant quan trọng của hai cấu trúc

| Cấu trúc | Điều kiện phải luôn đúng sau thao tác công khai |
|---|---|
| Mảng động | `0 <= size <= capacity`; các phần tử logic nằm trong `[0, size)`; không đọc/ghi vượt vùng đã cấp phát. |
| Danh sách liên kết đơn tuyến tính | Từ `head` đi theo `next` tới đúng các nút trong danh sách và kết thúc bằng `None`; nếu giữ `tail` thì `tail.next is None`; nếu giữ `size`, số nút duyệt được bằng `size`. |
| Danh sách liên kết đôi tuyến tính | Ngoài điều kiện trên, các cặp nút kề nhau phải có quan hệ `next/prev` nhất quán; `head.prev` và `tail.next` là `None` trong biến thể không dùng sentinel. |

**Invariant** là điều kiện đúng về cấu trúc, không đồng nghĩa đối tượng bất biến (*immutable*). Một danh sách liên kết khả biến vẫn phải giữ mọi invariant mỗi khi thêm, xóa hoặc đổi liên kết.

## 2. So sánh chi phí cấp phát ban đầu

### 2.1. Mảng: cấp phát vùng chứa liên tục

Nếu biết trước cần `n` phần tử, một mảng có thể xin bộ nhớ chứa `n` ô trong một lần cấp phát. Khi dùng vùng này, các phần tử được lưu cạnh nhau và không cần cấu trúc con trỏ `next`.

Cần phân biệt:

- **Yêu cầu cấp phát một vùng** không mặc nhiên có thời gian O(1) trong mọi môi trường. Bộ cấp phát có công việc quản lý riêng; nếu phải khởi tạo `n` ô, bước khởi tạo có thể mất O(n).
- **Xây nội dung từ `n` phần tử** luôn phải đọc/ghi hoặc nhận dữ liệu của `n` phần tử, nên thường có tổng công ít nhất Ω(n).
- **Mảng cố định** không tự tăng capacity; nếu vượt sức chứa, ứng dụng phải từ chối thêm hoặc tạo vùng khác.
- **Mảng động** quản lý `size` và `capacity`; có thể giữ các ô dự phòng để tránh cấp phát lại ở mỗi lần `append`.

Nếu mảng lưu giá trị trực tiếp và kích thước mỗi giá trị là `w` byte, bộ đệm chứa `capacity` ô có kích thước dữ liệu khoảng `capacity × w` byte, chưa kể metadata và yêu cầu căn chỉnh. Trong mảng tham chiếu như `list` Python, `w` ở đây là kích thước mỗi ô tham chiếu, còn object đích có bộ nhớ riêng.

### 2.2. Danh sách liên kết: cấp phát theo nút

Trong cài đặt đơn giản, mỗi lần thêm phần tử tạo một **nút** mới:

```text
allocate Node(value=10, next=None)
allocate Node(value=20, next=None)
allocate Node(value=30, next=None)
link nodes in order
```

Nếu tạo `n` nút bằng `n` yêu cầu cấp phát riêng, tổng số **lần cấp phát** là `n`, so với một lần xin buffer của mảng đã biết đủ capacity. Trên mô hình thuật toán giả định cấp phát một nút mất O(1), tổng công xây dựng danh sách là O(n); tuy nhiên **hệ số chi phí** có thể lớn vì mỗi lần cấp phát liên quan đến metadata của allocator, căn chỉnh, kiểm tra vùng nhớ và quản lý vòng đời từng nút.

Không phải mọi danh sách liên kết đều phải yêu cầu allocator một lần cho mỗi nút: **arena**, **object pool** hoặc vùng cấp phát nút hàng loạt có thể làm các nút nằm gần nhau và giảm overhead. Vì vậy, không nên khẳng định mọi linked list chắc chắn thực hiện đúng `n` syscall hoặc `n` lần xin bộ nhớ trực tiếp từ hệ điều hành. Một lệnh cấp phát đối tượng ở cấp ngôn ngữ thường được phục vụ bởi allocator ở cấp runtime.

### 2.3. Mảng động tăng capacity: cấp phát lại đôi lúc

Ví dụ mảng động đang có `size = capacity = 4`. Thêm phần tử thứ năm mà cài đặt tăng capacity lên 8 có thể dẫn tới:

```text
Buffer cũ:     [A B C D]                   size=4, capacity=4
                    │
      cấp phát buffer có 8 ô
                    ▼
Buffer mới:    [A B C D E - - -]           size=5, capacity=8
```

Nếu cần tạo buffer mới và sao chép bốn phần tử cũ, **lần `append` đó mất O(n)** với `n` là kích thước trước mở rộng, thay vì O(1) như những lần còn chỗ. Nhưng nếu capacity tăng theo hệ số cố định lớn hơn 1, tổng công sao chép do mở rộng sau `n` lần `append` từ mảng rỗng là **O(n)**, dẫn tới `append` **O(1) khấu hao**.

Khi tăng gấp đôi từ capacity 1, số phần tử cũ phải chép ở các lần mở rộng là:

\[
1+2+4+\cdots < 2n.
\]

Trong khi đó, nếu **mỗi lần đầy chỉ tăng capacity thêm một ô rồi chép tất cả**, tổng công sao chép là:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Vì vậy, sự khác biệt cấp phát giữa mảng động và linked list phải xét **chính sách tăng dung lượng của mảng** và **cơ chế quản lý nút của danh sách**, không thể chỉ gắn một nhãn “mảng luôn cấp phát chậm” hay “list luôn cấp phát nhanh”.

## 3. Bộ nhớ đệm CPU (cache): vì sao vị trí lưu trữ quan trọng?

**Bộ nhớ đệm CPU** là vùng nhớ nhanh giúp bộ xử lý tái sử dụng dữ liệu đã đọc gần đây hoặc dữ liệu gần vùng đang truy cập. Cache thường đưa dữ liệu vào theo các **dòng cache** (*cache line*), mỗi dòng bao phủ một đoạn địa chỉ liên tiếp; kích thước dòng cụ thể phụ thuộc kiến trúc.

**Lưu ý về thuật ngữ:** “bộ nhớ đệm CPU” trong phần này là **cache phần cứng**. Nó khác với **capacity dự phòng** của mảng động: capacity chứa các ô chưa dùng để thêm phần tử, còn CPU cache giữ bản dữ liệu được phần cứng đưa tới gần bộ xử lý.

### 3.1. Tính cục bộ không gian (spatial locality)

Khi duyệt mảng liên tiếp, đọc `a[i]` rồi `a[i+1]` thường là truy cập hai vùng gần nhau. Một dòng cache chứa `a[i]` có thể đồng thời chứa thêm các phần tử kế tiếp. Vì vậy, nhiều lần đọc liên tục có thể sử dụng dữ liệu đã được đưa vào cache.

```text
Mảng liên tiếp:
Địa chỉ tăng ─────────────────────────────────►

Cache line X          Cache line Y
┌──────────────────┐  ┌──────────────────┐
│ a[0] a[1] a[2]  │  │ a[3] a[4] a[5]  │
└──────────────────┘  └──────────────────┘
   ↑   ↑   ↑             ↑   ↑   ↑
   nhiều lần đọc có thể dùng cùng dòng cache
```

Số phần tử trong một cache line thay đổi theo kích thước phần tử và cách căn chỉnh. Sơ đồ minh họa ý tưởng, không giả định mọi máy có ba phần tử trên một dòng.

### 3.2. Pointer chasing trong danh sách liên kết

Với linked list, muốn biết địa chỉ nút kế tiếp phải đọc trường `next` của nút hiện tại:

```text
Đọc node A
   │
   └─ đọc A.next → mới biết địa chỉ B
                       │
                       └─ đọc B.next → mới biết địa chỉ C
                                          │
                                          └─ ...
```

Nếu các nút nằm rải rác, mỗi nút có thể thuộc một vùng cache khác nhau. Việc lấy nút tiếp theo có **phụ thuộc dữ liệu** vào việc đọc con trỏ nút trước, nên bộ xử lý thường khó dự đoán và nạp trước bằng cách truy cập tuần tự đơn giản như đối với mảng.

Hai hiện tượng thường gặp:

- **Cache miss:** dữ liệu nút cần đọc chưa có trong mức cache đang dùng, phải tải từ mức bộ nhớ chậm hơn.
- **Pointer chasing:** mỗi bước cần biết con trỏ từ bước trước, làm hạn chế khả năng xử lý nhiều lần đọc độc lập cùng lúc.

Cả mảng lẫn linked list đều cần **O(n)** bước logic để duyệt hết `n` phần tử nếu mỗi nút/phần tử xử lý O(1). Nhưng ở nhiều khối lượng công việc, duyệt mảng nhanh hơn đáng kể vì khả năng tận dụng cache và trình tự truy cập bộ nhớ.

### 3.3. Tính cục bộ thời gian (temporal locality)

Tính cục bộ **thời gian** là khả năng truy cập lại dữ liệu vừa sử dụng. Linked list cũng có thể tận dụng điều này: nếu luôn thao tác ở `head`, một vài nút đầu có thể nằm sẵn trong cache, giúp thêm/xóa đầu nhanh.

Tương tự, một mảng cực lớn được truy cập ngẫu nhiên có thể có tỉ lệ cache miss cao dù các ô lưu liên tiếp. **Cách truy cập thực tế** quyết định tính cục bộ, không chỉ tên cấu trúc.

### 3.4. Các trường hợp cần thận trọng

- **Mảng các con trỏ:** bộ đệm con trỏ liên tiếp nhưng những object chúng trỏ tới có thể phân tán; lợi thế locality phụ thuộc việc xử lý con trỏ hay đọc sâu vào object.
- **Linked list dùng memory pool:** các nút có thể nằm sát nhau, giảm cache miss và overhead cấp phát.
- **Nút lớn:** nếu mỗi nút chứa một khối dữ liệu lớn, chi phí đọc payload có thể lấn át chi phí của trường `next`.
- **Mẫu truy cập:** nếu liên tục chèn vào giữa sau con trỏ đã biết, chi phí dịch phần tử của mảng có thể lớn hơn lợi thế cache khi duyệt.
- **Thành phần khác:** TLB, phân trang bộ nhớ, prefetcher, kích thước working set, tối ưu trình biên dịch và cách cấp phát cũng ảnh hưởng kết quả thực nghiệm.

Bởi vậy, **Big-O không đủ để kết luận tốc độ tuyệt đối**. Khi hai phương án có cùng O(n) cho một vòng duyệt, cần xem locality và đo với tải đại diện.

## 4. Dịch chuyển dữ liệu khi chèn vào giữa

Giả sử dãy logic `[10, 20, 30, 40]` và muốn chèn `25` giữa `20` và `30`.

### 4.1. Mảng: phải tạo chỗ cho phần tử mới

Nếu cần bảo toàn thứ tự phần tử, mảng phải dời các phần tử phía sau vị trí chèn sang phải:

```text
Trước:  [10 20 30 40 -]
Chèn 25 tại chỉ số 2:
                ┌─ dời 40 sang ô 4
             ┌──┴─ dời 30 sang ô 3
Sau:    [10 20 25 30 40]
```

Nếu mảng đã có đủ capacity, chèn tại chỉ số `i` trong dãy dài `n` thường cần dời `n - i` phần tử. Khi chèn đầu, có thể dời tới `n` phần tử; chèn cuối thì không cần dời phần tử cũ.

\[
T_{\text{insert-array}}(n,i)=O(n-i+1),
\]

trong đó số hạng `1` tính thao tác ghi phần tử mới. Trường hợp xấu nhất là **O(n)** ngay cả khi **không phải cấp phát lại**.

Nếu buffer đã đầy, còn có thể phải cấp phát vùng mới và chép dữ liệu. Chi phí của lần chèn đặc biệt này vẫn là O(n) trong mô hình bộ đệm phẳng, nhưng có thể có **hai nguyên nhân** cần tách: cấp phát lại và việc sắp xếp vị trí các phần tử.

### 4.2. Danh sách liên kết: thay đường dẫn giữa các nút

Giả sử đã giữ con trỏ `before` tới nút chứa `20`. Chèn nút mới `25` sau nút này:

```text
Trước:
[10] ──► [20] ──────────────► [30] ──► [40]
           ▲
         before

Tạo nút new=[25] với new.next = before.next:
                            ┌───────┐
                            ▼       │
[10] ──► [20]             [25] ───► [30] ──► [40]

Đổi before.next = new:
[10] ──► [20] ──► [25] ──► [30] ──► [40]
```

Khi **đã biết `before`** và việc cấp phát một nút được xem O(1), chỉ cần tạo một nút và sửa số lượng **hằng số** liên kết: **O(1)** thời gian, **O(1)** bộ nhớ bổ sung cho nút mới.

Tuy nhiên, nếu yêu cầu “chèn vào chỉ số `i`” mà ta chỉ giữ `head`, phải **duyệt từ đầu tới nút thứ `i-1`**: O(i). Tổng thao tác theo chỉ số vẫn O(i + 1), tương đương O(n) trong trường hợp xấu nhất.

**Chi phí thay liên kết O(1) chỉ đúng khi đã biết đúng vị trí.** Nếu chưa có con trỏ `before`, không được bỏ qua chi phí tìm kiếm.

### 4.3. Chèn ở đầu và ở cuối

| Thao tác | Mảng động | Danh sách liên kết đơn |
|---|---|---|
| Chèn ở đầu, giữ thứ tự | O(n) do phải dời `n` phần tử. | O(1): tạo nút mới trỏ tới `head` cũ rồi đổi `head`. |
| Chèn ở cuối | O(1) khấu hao với tăng capacity theo hệ số; một lần mở rộng O(n). | O(1) nếu lưu `tail` và cấp phát nút O(1); nếu không lưu `tail`, phải duyệt O(n) để tìm cuối. |
| Chèn sau nút/vị trí đã biết | O(n) trong trường hợp xấu nhất để giữ thứ tự. | O(1) nếu có con trỏ tới nút đứng trước vị trí chèn. |
| Chèn theo chỉ số khi chưa có con trỏ nút | O(n) để dịch phần tử; truy cập vị trí O(1). | O(n) do phải duyệt tới vị trí; đổi liên kết sau đó O(1). |

Ở trường hợp chèn cuối của linked list, cấp phát nút đơn lẻ vẫn có thể là thao tác tốn chi phí thực tế và khó bảo đảm thời gian cực đại nếu allocator không có giới hạn rõ ràng.

## 5. Xóa phần tử: dịch mảng hay đổi liên kết?

### 5.1. Xóa khỏi mảng có yêu cầu giữ thứ tự

Xóa `20` khỏi `[10, 20, 30, 40]`:

```text
Trước:  [10 20 30 40]
Xóa chỉ số 1:
                  ┌── dời 30 về chỉ số 1
                     dời 40 về chỉ số 2
Sau:    [10 30 40]
```

Các phần tử phía sau phải dịch sang trái. Với mảng có `n` phần tử, xóa tại vị trí `i` và giữ nguyên thứ tự còn lại thường cần dời `n-i-1` phần tử: **O(n)** trong trường hợp xấu nhất; xóa cuối thường O(1).

### 5.2. Xóa khỏi linked list khi biết nút đứng trước

Nếu đã biết `before` trỏ đến `10`, để xóa nút `20`:

```text
Trước:
[10] ──► [20] ──► [30] ──► [40]
  ▲
before

Thực hiện before.next = before.next.next

Sau:
[10] ──────────► [30] ──► [40]
```

Bỏ một nút khỏi chuỗi liên kết thường chỉ sửa O(1) tham chiếu. Tuy nhiên:

- Với danh sách liên kết **đơn**, nếu **chỉ có con trỏ tới nút cần xóa** mà không có con trỏ nút trước, không thể mặc định xóa mọi nút trong O(1), nhất là nút cuối.
- Với danh sách liên kết **đôi**, nếu có con trỏ tới nút cần xóa và các liên kết `prev/next` hợp lệ, có thể nối hai nút xung quanh trong O(1).
- Nếu chỉ biết **giá trị hoặc ID** cần xóa nhưng chưa biết nút, việc đi tìm trong linked list thông thường có thể mất O(n).
- Nếu một nút đang được tham chiếu từ nơi khác, việc xóa khỏi danh sách không tự làm mọi bí danh “quên” nút; vòng đời bộ nhớ phụ thuộc ngôn ngữ và cơ chế quản lý tài nguyên.

### 5.3. Mảng không cần giữ thứ tự có thể xóa O(1)

Có một ngoại lệ rất quan trọng trong so sánh: nếu **thứ tự phần tử không quan trọng**, mảng cũng có thể xóa nhanh khi **đã biết chỉ số**.

```python
def remove_unordered(a: list[int], i: int) -> int:
    if not 0 <= i < len(a):
        raise IndexError("Chỉ số không hợp lệ")

    removed = a[i]
    a[i] = a[-1]   # Đưa phần tử cuối về vị trí i.
    a.pop()         # Xóa cuối.
    return removed

values = [10, 20, 30, 40]
print(remove_unordered(values, 1))  # 20
print(values)                       # [10, 40, 30]
```

Cách xóa “thay bằng phần tử cuối” (*swap-with-last*) là **O(1)** cho thao tác đã có chỉ số; nó **không bảo toàn thứ tự vị trí**. Nếu ứng dụng giữ bảng ID → chỉ số, phải cập nhật chỉ số cho phần tử vừa được chuyển tới ô mới.

Do đó, lập luận “xóa mảng luôn O(n), xóa linked list luôn O(1)” là thiếu điều kiện. Phải hỏi **có được đổi thứ tự không, đã biết vị trí chưa và cần duy trì cấu trúc phụ nào**.

## 6. Ví dụ Python: thay liên kết và dời phần tử

### 6.1. Cài linked list đơn tối giản

Ví dụ dùng nút và hai con trỏ `head/tail`; các phương thức thay liên kết yêu cầu nút `previous` thực sự thuộc danh sách và không bị chia sẻ theo cách phá invariant.

```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterator


@dataclass(slots=True)
class Node:
    value: int
    next: Node | None = None


class LinkedList:
    def __init__(self) -> None:
        self.head: Node | None = None
        self.tail: Node | None = None
        self.size = 0

    def append(self, value: int) -> Node:
        new_node = Node(value)
        if self.tail is None:
            self.head = new_node
        else:
            self.tail.next = new_node
        self.tail = new_node
        self.size += 1
        return new_node

    def insert_after(self, previous: Node, value: int) -> Node:
        new_node = Node(value, previous.next)
        previous.next = new_node
        if self.tail is previous:
            self.tail = new_node
        self.size += 1
        return new_node

    def delete_after(self, previous: Node) -> int:
        victim = previous.next
        if victim is None:
            raise IndexError("Không có nút phía sau")
        previous.next = victim.next
        if self.tail is victim:
            self.tail = previous
        self.size -= 1
        victim.next = None
        return victim.value

    def __iter__(self) -> Iterator[int]:
        node = self.head
        while node is not None:
            yield node.value
            node = node.next


linked = LinkedList()
first = linked.append(10)
linked.append(30)
linked.append(40)

middle = linked.insert_after(first, 20)
assert list(linked) == [10, 20, 30, 40]
assert linked.size == 4

assert linked.delete_after(first) == 20
assert list(linked) == [10, 30, 40]
assert linked.size == 3
```

Các thao tác `insert_after` và `delete_after` chỉ đổi một số liên kết, không dời các nút `30` và `40`. Trong ứng dụng sản xuất, cần thiết kế thêm quy tắc sở hữu nút, kiểm tra tham chiếu hợp lệ và xử lý trường hợp xóa đầu, xóa cuối, danh sách rỗng, vòng tham chiếu, đồng thời nếu có. Đây là cài đặt tối thiểu nhằm giải thích chi phí.

### 6.2. Mảng và số vị trí cần dời

Với mảng có `n` phần tử, số ô bị dời khi chèn hoặc xóa tại chỉ số `i` có thể tính trực tiếp:

```python
def shifts_to_insert(n: int, i: int) -> int:
    if not 0 <= i <= n:
        raise ValueError("Chỉ số chèn không hợp lệ")
    return n - i


def shifts_to_delete(n: int, i: int) -> int:
    if not 0 <= i < n:
        raise ValueError("Chỉ số xóa không hợp lệ")
    return n - i - 1


assert shifts_to_insert(4, 2) == 2  # Dời hai phần tử cuối.
assert shifts_to_delete(4, 1) == 2  # Dời hai phần tử còn lại.
assert shifts_to_insert(4, 4) == 0  # Thêm cuối không dời.
assert shifts_to_delete(4, 3) == 0  # Xóa cuối không dời.
```

Đây là **mô hình đếm số ô bị dịch** trong buffer liên tiếp khi bảo toàn thứ tự, không phải benchmark thời gian CPU. Một lệnh dịch cả đoạn bộ nhớ có thể được tối ưu mạnh ở mức thấp, nhưng số phần tử cần chuyển vẫn tăng tuyến tính theo chiều dài đoạn.

### 6.3. Thao tác đúng trong API có thể khác với “O(1) trên giấy”

Trong ví dụ linked list, ta đã giữ con trỏ `first` từ trước. Nếu bài toán chỉ cho `value = 20` và hỏi “hãy xóa nút chứa 20”, cần **duyệt tìm nút đứng trước**. Khi đó tổng chi phí không còn O(1).

Tương tự, một mảng có thể được dùng kèm **bảng băm ID → chỉ số** để tìm chỉ số nhanh; nhưng nếu chèn/xóa có làm dời các phần tử, nhiều chỉ số có thể cần cập nhật. Chi phí toàn hệ thống phải tính cả chỉ mục phụ và invariant liên quan.

## 7. Bảng so sánh thời gian theo thao tác

Các ký hiệu: `n` là số phần tử; `i` là chỉ số; danh sách liên kết đơn có `head` và `tail`; danh sách đôi có cả `prev`. Chi phí cập nhật “ở nút đã biết” không tính việc tìm nút. Với mảng động, giả định chính sách tăng capacity theo hệ số thích hợp.

| Thao tác | Mảng động | Linked list đơn | Linked list đôi |
|---|---:|---:|---:|
| Xây `n` phần tử khi biết trước số lượng | Θ(n) để tạo/ghi các ô | Θ(n) để tạo và nối các nút (giả định cấp phát nút O(1)) | Tương tự, nhiều liên kết hơn |
| Duyệt hết `n` phần tử | Θ(n), thường có locality tốt | Θ(n), phải theo con trỏ | Θ(n), có thể duyệt thuận/ngược |
| Đọc phần tử theo chỉ số bất kỳ | O(1) | O(n) trường hợp xấu nhất | O(n) trường hợp xấu nhất |
| Thêm cuối | O(1) khấu hao, lần mở rộng O(n) | O(1) khi giữ tail | O(1) khi giữ tail |
| Thêm đầu và giữ thứ tự | O(n) | O(1) | O(1) |
| Chèn giữa khi **đã biết vị trí thích hợp** | O(n) trường hợp xấu nhất vì dời ô | O(1) khi có nút trước | O(1) khi có nút thích hợp |
| Xóa giữa và giữ thứ tự | O(n) trường hợp xấu nhất | O(1) nếu có nút trước | O(1) nếu có nút cần xóa |
| Xóa theo chỉ số mà chưa có con trỏ nút | O(n) giữ thứ tự; O(1) swap-with-last nếu được đổi chỗ | O(n) để đi tới vị trí | O(n) trường hợp xấu nhất |
| Tìm giá trị trong dãy chưa sắp | O(n) | O(n) | O(n) |
| Đọc head / tail đã lưu | O(1) | O(1) | O(1) |

**Cảnh báo về cận thời gian:** chi phí cấp phát nút, thu gom rác và đồng bộ không có bảo đảm hằng số trong mọi runtime. Bảng mô tả mô hình thao tác cấu trúc chuẩn, với các giả định đã nêu; thời gian thực tế cần được đo.

### 7.1. Một lần O(n) và tổng nhiều lần có thể O(n²)

Nếu liên tục chèn phần tử vào đầu mảng đang tăng từ 0 tới `n` phần tử và phải dời tất cả các phần tử cũ ở mỗi lần, tổng số ô bị dịch là:

\[
0 + 1 + 2 + \dots + (n-1) = \Theta(n^2).
\]

Với linked list đơn, chèn đầu chỉ cần tạo nút mới, đặt `new.next = head` và đổi `head`; theo mô hình cấp phát nút O(1), tổng `n` lần chèn đầu là **Θ(n)**.

Nhưng nếu liên tục chèn vào **vị trí thứ `i` tìm bằng cách duyệt từ head**, tổng có thể tăng khác đi. Nếu mỗi lần phải đi tới gần cuối, duyệt `1 + 2 + \dots + (n-1)` nút cũng là **Θ(n²)**. Ưu thế của linked list nằm ở **đổi liên kết khi đã xác định vị trí**, không phải mọi phép chèn theo số thứ tự.

## 8. Bộ nhớ: so sánh bằng một mô hình định lượng

Độ phức tạp bộ nhớ của mảng và linked list đều thường **O(n)**, nhưng số byte thực tế có thể chênh lệch.

Giả sử để minh họa có:

- `n` phần tử, mỗi giá trị lưu **trực tiếp** trong 8 byte.
- Máy có con trỏ 8 byte.
- Nút singly linked list chứa `value` 8 byte và `next` 8 byte.
- Nút doubly linked list chứa `value` 8 byte, `prev` 8 byte, `next` 8 byte.
- Tạm **chưa tính** padding, header object, overhead của allocator, GC, metadata container hoặc chi phí cấp phát.

Khi đó:

| Biểu diễn | Số byte cho phần tử/nút trong mô hình | Tổng cho `n` phần tử |
|---|---:|---:|
| Mảng có `capacity = n` | 8 byte / phần tử | `8n` byte |
| Mảng động với `capacity < 2n` | 8 byte / ô chứa | `< 16n` byte cho buffer |
| Danh sách liên kết đơn | 8 byte giá trị + 8 byte `next` | `16n` byte |
| Danh sách liên kết đôi | 8 byte giá trị + 16 byte liên kết | `24n` byte |

Ví dụ `n = 100.000`:

- Mảng chứa đúng số phần tử: khoảng **800.000 byte** dữ liệu.
- Mảng động có capacity dưới gấp đôi size: dưới **1.600.000 byte** buffer.
- Linked list đơn: ít nhất khoảng **1.600.000 byte** nút theo mô hình.
- Linked list đôi: ít nhất khoảng **2.400.000 byte** nút theo mô hình.

**Đây là phép tính giả định, không phải kích thước thật của Python `list`, Java `LinkedList` hay C++ `std::list`.** Trên runtime quản lý đối tượng, mỗi node hoặc value có thể là object riêng với header, căn chỉnh và phí allocator; mảng có thể chứa tham chiếu thay vì giá trị. Các hệ số cần được đo theo loại phần tử và runtime cụ thể.

### 8.1. Dung lượng dự phòng của mảng động

Mảng động thường giữ `capacity > size` để thêm cuối nhanh. Những ô dự phòng chiếm RAM nhưng giảm số lần mở rộng và sao chép. Nếu tăng capacity gấp đôi trong mô hình chuẩn, ở các trạng thái đã có phần tử:

\[
n \le capacity < 2n.
\]

Do đó, buffer hiện hành vẫn chỉ tốn **O(n)** bộ nhớ, dù có thể có các ô chưa dùng. Linked list không có một `capacity` tổng quát như vậy, nhưng mỗi nút thêm lại mang overhead con trỏ và cấp phát.

### 8.2. Bộ nhớ đỉnh khi mảng cấp phát lại

Trong lần mảng mở rộng, có thể tạm phải giữ **cả buffer cũ và buffer mới**. Nếu capacity cũ là `c` và capacity mới là `2c`, tổng số ô buffer cùng tồn tại có thể khoảng `3c` ô tại thời điểm sao chép, trước khi giải phóng buffer cũ.

Linked list khi thêm một nút thường chỉ cần thêm bộ nhớ của nút đó. Tuy nhiên, một bộ cấp phát có thể dự trữ nhiều block, phân mảnh vùng nhớ hoặc chưa trả lại bộ nhớ ngay sau khi xóa nút. Vì vậy, **bộ nhớ đỉnh** không thể suy đơn giản từ kích thước logic hiện tại của linked list.

### 8.3. Phân mảnh và overhead cấp phát

Nhiều nút nhỏ cấp phát riêng có thể gây:

- **External fragmentation** ở một số kiểu allocator: còn tổng dung lượng trống nhưng các vùng trống không thuận tiện cho yêu cầu mới.
- **Metadata/đệm căn chỉnh** trên từng allocation, làm một node chứa vài byte dữ liệu vẫn dùng nhiều byte thực tế.
- **Chi phí quản lý vòng đời** của các node: thu gom rác, giải phóng, tìm đối tượng đã bị loại bỏ.
- **Khả năng tăng cache/TLB miss** nếu nút nằm rải rác.

Ngược lại, mảng lớn phải có một vùng **địa chỉ liên tiếp** đủ cho buffer. Nếu không có vùng địa chỉ hoặc không cấp phát được vì giới hạn bộ nhớ, mở rộng có thể thất bại. Cấp phát một buffer lớn không có nghĩa hệ điều hành luôn cần trang vật lý liên tiếp; vùng địa chỉ ảo liên tục có thể ánh xạ tới nhiều trang vật lý khác nhau.

### 8.4. Khi nào object pool giúp linked list?

Một **pool** cấp phát nhiều nút từ những block lớn và tái sử dụng nút đã xóa, giúp giảm số lần gọi allocator tổng quát và có thể cải thiện tính gần nhau của các nút. Tuy nhiên, pool cần thêm logic quản lý danh sách nút rảnh, giải phóng block, vòng đời con trỏ và an toàn đồng thời nếu có.

Linked list dùng pool có thể gần mảng hơn về locality, nhưng vẫn thường phải **đọc `next`** để tìm nút kế tiếp; không tự có khả năng tính địa chỉ nút thứ `i` như mảng.

## 9. Vấn đề tham chiếu ổn định khi di chuyển dữ liệu

Trong hệ thống có nhiều thành phần giữ tham chiếu tới phần tử, **cập nhật có làm thay đổi vị trí vật lý hoặc danh tính phần tử không?** là câu hỏi quan trọng.

### 9.1. Mảng động và địa chỉ phần tử

Với mảng chứa giá trị trực tiếp như `std::vector<T>` của C++, khi buffer phải cấp phát lại, các phần tử có thể được chuyển sang vùng mới. Con trỏ, tham chiếu và iterator trỏ tới phần tử trong buffer cũ có thể **bị vô hiệu hóa** theo quy tắc của container.

Chèn hoặc xóa ở giữa cũng có thể làm iterator/tham chiếu tại những vị trí nhất định bị vô hiệu hóa theo hợp đồng container. Khi viết C++, phải đọc quy tắc vô hiệu hóa của đúng container và thao tác, không giả định mọi tham chiếu còn hiệu lực.

Ngược lại, với Python `list`, buffer chứa **tham chiếu đến object**. Việc mảng nội bộ mở rộng không tự tạo bản sao sâu các object đang được trỏ tới:

```python
record = {"score": 10}
items = [record]

alias = record
items.extend({"score": i} for i in range(100))

alias["score"] = 99
print(items[0]["score"])  # 99
```

Các object được tham chiếu vẫn có thể là cùng object. Nhưng **chỉ số** hoặc vị trí trong list có thể thay đổi khi chèn/xóa, nên một bảng ID → index riêng vẫn cần được cập nhật.

### 9.2. Linked list và danh tính nút

Chèn một nút mới vào giữa linked list thường **không cần di chuyển các nút cũ**. Địa chỉ của các nút cũ có thể giữ nguyên trong mô hình node cấp phát độc lập. Điều này hữu ích khi các thành phần khác lưu con trỏ đến nút.

Tuy nhiên:

- Xóa nút có thể làm con trỏ đến **nút bị xóa** trở nên không còn hợp lệ, đặc biệt trong ngôn ngữ quản lý bộ nhớ thủ công.
- Nếu object nút vẫn còn tham chiếu từ nơi khác, nút có thể tiếp tục tồn tại nhưng không còn thuộc danh sách; không được mặc định “có tham chiếu” nghĩa là “nút vẫn nằm trong danh sách”.
- Nếu các nút được chia sẻ giữa nhiều danh sách khả biến, sửa `next` có thể ảnh hưởng đồng thời nhiều đường đi. Cần quy tắc sở hữu và bất biến rõ ràng.

Do đó, **tránh dịch chuyển dữ liệu** là một lợi ích riêng của linked list, nhưng không thay thế thiết kế an toàn vòng đời và quyền sở hữu nút.

## 10. Chi phí thời gian thực tế: Big-O và hệ số hằng

Giả sử một tác vụ chỉ **duyệt tuần tự và tính tổng** của `n` số nguyên:

- Mảng chứa giá trị liên tiếp: Θ(n) thao tác logic.
- Linked list: Θ(n) thao tác logic, cộng việc đọc `next` ở mỗi nút.

Về bậc tăng trưởng, cả hai đều Θ(n). Nhưng kết quả thực tế có thể khác vì:

1. Mảng có thể nạp nhiều giá trị trong một số cache line ít hơn.
2. CPU có thể nạp trước dữ liệu truy cập theo bước đều đặn.
3. Linked list thường cần đọc con trỏ để biết địa chỉ lần đọc tiếp theo.
4. Các node có overhead lớn hơn payload, tăng khối lượng bộ nhớ cần mang vào cache.
5. Các thao tác phụ như tính toán nặng trên từng phần tử có thể lấn át chênh lệch truy cập.

Độ phức tạp không mô tả tự động hiệu ứng cache, phân trang, allocator hoặc trình biên dịch. Kết luận kỹ thuật nên dựa trên **đặc tả thao tác** và **phép đo có kiểm soát**; không gán số lần nhanh/chậm cố định cho mọi thiết bị.

### 10.1. Phép đo nên quan sát những gì?

Một benchmark hữu ích cần đo tách riêng:

- **Thời gian xây dựng:** cấp phát/khởi tạo đủ `n` phần tử.
- **Thời gian duyệt:** đọc hoặc xử lý cùng tập dữ liệu ở cả hai cấu trúc.
- **Thời gian chèn/xóa:** phân biệt đã có vị trí hay phải tìm, ở đầu/giữa/cuối, có phải giữ thứ tự không.
- **Bộ nhớ cấp phát và bộ nhớ đỉnh:** RAM của payload, node, capacity dự phòng, buffer tạm và allocator.
- **Tỷ lệ cache miss hoặc thông số phần cứng:** nếu có profiler phù hợp; không suy ra trực tiếp từ thời gian chạy.
- **Độ trễ lần cập nhật xấu nhất:** chú ý các lần mảng phải cấp phát lại và hệ thống có yêu cầu thời gian thực.

Nên lặp phép đo, dùng dữ liệu đại diện và tách chi phí khởi tạo khỏi vòng thao tác cần đo. Không nên so sánh một cài đặt Python thuần với một thư viện tối ưu bằng C rồi kết luận đó là chênh lệch bản chất của hai cấu trúc dữ liệu.

## 11. Các tình huống lựa chọn cấu trúc

### 11.1. Duyệt hàng triệu số nhiều lần

Hệ thống lưu một tập số và liên tục duyệt toàn bộ để thống kê. Mảng liên tiếp thường là lựa chọn mạnh vì **duyệt O(n)**, chi phí thấp trên mỗi phần tử và locality tốt. Linked list cũng O(n) nhưng có thể mang thêm overhead của node, allocator và pointer chasing mà không tạo lợi ích rõ rệt.

Nếu cần giá trị theo chỉ số `i`, mảng còn có O(1) cho truy cập ngẫu nhiên; linked list có thể phải đi O(n).

### 11.2. Hàng đợi tác vụ với thêm cuối, lấy đầu

Một queue thường thêm tác vụ ở đuôi và lấy từ đầu, không cần truy cập theo chỉ số giữa dãy. Linked list đơn có `head` và `tail` hỗ trợ hai thao tác trong O(1) theo mô hình cấp phát nút thích hợp.

Nhưng **mảng vòng (circular buffer)** hoặc deque dùng bộ đệm cũng có thể đạt O(1) mỗi thao tác trong điều kiện phù hợp và thường tận dụng cache tốt. Nếu cần giới hạn capacity cứng, ring buffer cố định có thể tránh cấp phát sau khi khởi tạo. Không nên kết luận linked list luôn tối ưu chỉ vì queue cần thao tác hai đầu.

### 11.3. Danh sách phát với nút hiện tại

Ứng dụng giữ trực tiếp nút bài hát hiện tại. Chuyển sang bài kế hoặc bài trước trong danh sách đôi chỉ cần theo `next/prev`, O(1); thêm/xóa ngay cạnh nút hiện tại cũng có thể O(1). Nếu người dùng thường nhảy đến bài thứ 10.000 bằng chỉ số, mảng động có lợi hơn.

Nếu phần lớn thao tác là duyệt tuần tự và chèn ngay cạnh cursor, hãy cân bằng lợi ích đổi liên kết với overhead của node và locality.

### 11.4. Danh sách tác vụ cần xóa theo ID

Nếu chỉ có linked list và biết ID, tìm nút có thể O(n). Tạo thêm bảng băm ID → nút giúp tìm theo ID thường O(1) kỳ vọng, nhưng cần duy trì ánh xạ khi thêm/xóa và có thêm chi phí bộ nhớ.

Một mảng không yêu cầu thứ tự, có bảng băm ID → index và dùng **swap-with-last**, cũng có thể xóa theo ID với chi phí O(1) kỳ vọng trong mô hình thích hợp, kèm cập nhật chỉ số phần tử bị chuyển. Khi đó lợi ích của linked list về xóa giữa không còn hiển nhiên.

### 11.5. Đồ thị thưa với nhiều danh sách kề

Trong đồ thị thưa, danh sách kề có thể được cài bằng mảng động hoặc linked list cho các hàng xóm của mỗi đỉnh. Duyệt tất cả hàng xóm đều O(deg(v)); mảng thường lợi thế locality. Linked list có thể phù hợp nếu cần thêm/xóa cạnh thường xuyên **tại vị trí đã có nút** mà không phải dời các phần tử còn lại. Nếu phải tìm cạnh theo ID, chi phí tìm kiếm vẫn cần được tính.

Một số thuật toán còn cần tra cứu cạnh nhanh theo cặp đỉnh; khi đó tập hợp băm hoặc biểu diễn khác có thể hợp lý hơn, đổi lại bộ nhớ và chi phí duy trì.

### 11.6. Heap và cây

**Binary heap** thường lưu bằng mảng để từ chỉ số `i` tính được chỉ số con `2i+1`, `2i+2`; việc truy cập theo chỉ số O(1) giúp sửa invariant heap theo đường cha/con. Danh sách liên kết tuyến tính không hỗ trợ cách nhảy theo chỉ số này hiệu quả.

**Cây tìm kiếm cân bằng** lưu các nút liên kết nhưng lợi dụng invariant tìm kiếm và chiều cao O(log n) để tra khóa O(log n). Vì vậy, không thể suy từ việc “dùng con trỏ” rằng cây cũng có chi phí tìm kiếm O(n) như linked list thông thường: **hình dạng và invariant của cấu trúc** mới quyết định đường truy cập.

### 11.7. Stack và thao tác đầu/cuối

Stack chỉ yêu cầu LIFO, có thể triển khai bằng mảng động hoặc linked list. Cả hai đều có `push/pop` O(1) trong điều kiện thích hợp; mảng động thường O(1) **khấu hao** cho thêm cuối, linked list thường O(1) cho đổi liên kết ở đầu với giả định cấp phát nút O(1).

Nếu `n` có thể rất lớn và thao tác liên tục, cần so sánh bộ nhớ, allocator, độ trễ mở rộng mảng và locality, thay vì chỉ so sánh Big-O.

## 12. Một bảng quyết định ngắn

| Yêu cầu nổi bật | Thường nên thử trước | Lý do chính |
|---|---|---|
| Đọc theo chỉ số và duyệt tuần tự rất thường xuyên | **Mảng động** | O(1) truy cập theo chỉ số và locality tốt. |
| Nhiều lần thêm cuối, ít sửa giữa | **Mảng động** | O(1) khấu hao cho append, ít allocation riêng. |
| Liên tục chèn/xóa sau một nút **đã giữ tham chiếu** | **Linked list** | Đổi O(1) liên kết, không dịch các nút còn lại. |
| Chèn/xóa đầu khi vẫn giữ thứ tự phần tử | **Linked list** hoặc **deque** | Tránh dời toàn bộ dãy như mảng phẳng chèn đầu. |
| Thêm cuối và lấy đầu liên tục | **Ring buffer/deque** hoặc linked queue | Đều có thể O(1) với thiết kế phù hợp; quyết định theo giới hạn bộ nhớ và overhead. |
| Xóa theo ID không cần giữ thứ tự | **Mảng + bảng băm chỉ số**, hoặc cấu trúc khác theo workload | Dùng swap-with-last để tránh dời phần đuôi; cần cập nhật chỉ mục phụ. |
| Cần ít overhead bộ nhớ cho nhiều phần tử nhỏ | **Mảng lưu giá trị trực tiếp** | Không cần `next/prev` trên từng phần tử. |
| Cần giữ vị trí các node khi chèn/xóa lân cận | **Linked list có quản lý ownership** | Không phải di chuyển các node không bị xóa. |

Bảng là điểm khởi đầu cho phân tích. Những tính chất như cache locality, hệ số bộ nhớ và giá allocator phụ thuộc môi trường cụ thể; cần kiểm chứng bằng dữ liệu thật.

## 13. Sai lầm thường gặp

1. **“Linked list chèn/xóa O(1) ở mọi vị trí.”** Chỉ đúng khi đã có con trỏ nút thích hợp và đã đáp ứng tiền điều kiện. Tìm nút từ khóa/chỉ số thường O(n).
2. **“Mảng luôn phải cấp phát lại khi chèn.”** Nếu còn capacity, mảng không cần buffer mới; chèn giữa vẫn có thể phải **dời phần tử**.
3. **“Mảng luôn xóa O(n).”** Xóa cuối O(1); xóa bằng swap-with-last theo chỉ số cũng O(1) nếu không cần giữ thứ tự.
4. **“Linked list luôn tiết kiệm bộ nhớ.”** Mỗi node chứa con trỏ, padding và có thể có overhead cấp phát; O(n) không cho biết hệ số.
5. **“Mảng luôn nhanh hơn mọi thao tác vì cache.”** Lợi thế locality có thể bị lấn át bởi O(n) dời phần tử khi chèn/xóa ở giữa.
6. **“Duyệt hai cấu trúc đều O(n) nên tốc độ bằng nhau.”** Big-O không tính cache miss, pointer chasing, metadata nút hoặc prefetch.
7. **“Linked list luôn có một allocation hệ điều hành cho mỗi nút.”** Allocator/pool có thể quản lý nhiều nút trong block chung.
8. **“Mảng tham chiếu chứa mọi object liên tiếp.”** Python `list` lưu các tham chiếu liên tiếp, object được trỏ tới có thể ở nơi khác.
9. **“Mọi tham chiếu tới phần tử mảng còn hợp lệ sau reallocation.”** Điều này tùy ngôn ngữ và container; C++ vector có quy tắc vô hiệu hóa cần tuân thủ.
10. **“Đã xóa node thì mọi nơi hết tham chiếu tới node đó.”** Một node có thể còn bí danh bên ngoài hoặc trở thành tham chiếu không hợp lệ sau giải phóng; phải thiết kế vòng đời dữ liệu.
11. **“Giữ tail làm truy cập linked list theo chỉ số O(1).”** Tail giúp thao tác cuối, nhưng không cung cấp địa chỉ tất cả nút trung gian.
12. **“Chỉ cần đo thời gian tổng là biết nguyên nhân.”** Nên tách chi phí dựng, duyệt, cấp phát lại, dời phần tử, tìm vị trí và sử dụng bộ nhớ.

## 14. Tự kiểm tra

**Câu 1.** Hai cấu trúc cùng chứa một triệu số. Vì sao duyệt mảng thường có lợi thế so với linked list dù cả hai đều O(n)?

**Đáp án:** Mảng thường giữ dữ liệu hoặc ô tham chiếu liên tiếp, tận dụng spatial locality và prefetch tốt hơn. Linked list cần đọc `next` và các nút có thể nằm rải rác, tăng pointer chasing và cache miss. Kết quả thực tế còn tùy cách lưu phần tử và môi trường.

**Câu 2.** Một mảng động có `size = 6`, `capacity = 10`. Chèn một giá trị ở chỉ số 2 và giữ thứ tự có phải cấp phát lại không? Có phải dời dữ liệu không?

**Đáp án:** Không cần cấp phát lại nếu buffer còn đủ chỗ. Nhưng phải dời `6 - 2 = 4` phần tử cũ sang phải để tạo chỗ, nên chi phí O(n) trường hợp xấu nhất.

**Câu 3.** Linked list đơn đã có con trỏ `before` tới nút ngay trước vị trí chèn. Vì sao chèn có thể O(1)?

**Đáp án:** Tạo nút mới rồi cập nhật `new.next` và `before.next`, cùng metadata liên quan, chỉ cần số thao tác liên kết hằng số. Kết luận giả định cấp phát nút O(1) và `before` hợp lệ.

**Câu 4.** Nếu chỉ biết một giá trị cần xóa trong linked list, có thể khẳng định xóa O(1) không?

**Đáp án:** Không. Có thể phải duyệt tìm giá trị và nút đứng trước, tốn O(n), rồi mới đổi liên kết O(1).

**Câu 5.** Mảng không cần giữ thứ tự vị trí. Đã biết chỉ số cần xóa. Có cách xóa O(1) không?

**Đáp án:** Có. Chuyển phần tử cuối vào vị trí cần xóa rồi bỏ phần tử cuối. Nhưng phải chấp nhận thứ tự thay đổi và cập nhật chỉ mục phụ nếu có.

**Câu 6.** Trong mô hình giá trị 8 byte và con trỏ 8 byte, một node linked list đơn cần tối thiểu bao nhiêu byte trước khi tính overhead khác?

**Đáp án:** Khoảng 16 byte gồm 8 byte giá trị và 8 byte con trỏ `next`. Kích thước thực tế có thể cao hơn do padding và allocator.

**Câu 7.** Tăng capacity gấp đôi có khiến lần mở rộng mảng nào cũng O(1) không?

**Đáp án:** Không. Một lần mở rộng có thể phải chép O(n) phần tử. Nhưng tổng công sao chép của `n` lần thêm từ rỗng là O(n), nên append O(1) **khấu hao**.

**Câu 8.** Tại sao một linked list dùng object pool có thể tận dụng cache tốt hơn linked list dùng allocator rải rác?

**Đáp án:** Pool có thể đặt nhiều node trong các block gần nhau, giảm khoảng cách địa chỉ và số cache line/trang nhớ phải truy cập. Tuy nhiên việc theo `next` vẫn là pointer chasing, và lợi ích phụ thuộc mẫu truy cập.

**Câu 9.** Vì sao C++ `std::vector` cần được xem xét về tính hợp lệ con trỏ khi mở rộng, trong khi Python `list` chứa object lại có cách hiểu khác?

**Đáp án:** Vector có thể chuyển các **giá trị lưu trực tiếp** sang buffer mới, làm vô hiệu các con trỏ/iterator theo quy tắc container. Python list lưu **tham chiếu tới object**; đổi buffer tham chiếu không tự sao chép hay di chuyển sâu các object đó, dù vị trí theo chỉ số có thể thay đổi.

**Câu 10.** Hệ thống xử lý hàng đợi rất dài, yêu cầu thêm cuối và lấy đầu nhưng không tìm phần tử giữa. Có buộc phải dùng linked list không?

**Đáp án:** Không. Ring buffer hoặc deque được thiết kế tốt cũng có thể có O(1) thao tác hai đầu, thường có locality tốt. Quyết định theo giới hạn capacity, số lần cấp phát, độ trễ và bộ nhớ thực tế.

## Ghi nhớ

- **Mảng** sử dụng bộ đệm liên tiếp, hỗ trợ truy cập theo chỉ số O(1), thường tận dụng CPU cache tốt; mảng động có thể cấp phát lại khi hết capacity.
- **Danh sách liên kết** dùng các nút nối bằng tham chiếu, có overhead cấp phát và con trỏ, nhưng có thể **chèn/xóa O(1) khi đã biết nút thích hợp**, không phải dịch các nút còn lại.
- **Dịch chuyển dữ liệu** trong mảng khi chèn/xóa giữ thứ tự và **đi theo liên kết** để tìm vị trí trong linked list là **hai nguồn chi phí khác nhau**; cần tính đủ cả hai.
- **Big-O chưa nói hết hiệu năng:** locality/cache, pointer chasing, allocator, capacity dự phòng và bộ nhớ đỉnh có thể quyết định lựa chọn trong thực tế.
- Luôn bắt đầu từ **đặc tả thao tác, bất biến, kiểu phần tử, cách xác định vị trí, tần suất đọc/ghi và giới hạn thời gian/bộ nhớ**; đo trên workload đại diện trước khi kết luận cấu trúc nào phù hợp.
