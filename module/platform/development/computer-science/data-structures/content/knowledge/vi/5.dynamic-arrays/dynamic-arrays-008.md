# Thu nhỏ dung lượng và tránh tăng–giảm liên tục quanh ngưỡng

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Mảng động

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **số phần tử đang có (size/length)** với **dung lượng đã cấp phát (capacity)** và lý do mảng động có thể giữ vùng nhớ trống sau khi xóa phần tử.
2. Giải thích khi nào nên **thu nhỏ vùng lưu trữ**, vì sao thu nhỏ quá sớm dẫn đến **dao động cấp phát (resize thrashing)**.
3. Thiết kế quy tắc **tăng gấp đôi khi đầy; giảm một nửa khi số phần tử còn tối đa một phần tư capacity**, đồng thời giữ các bất biến quan trọng.
4. Phân biệt chi phí **O(n) cho một lần cấp phát lại** với **O(1) trung bình phân bổ (amortized)** cho một chuỗi thao tác thêm/xóa cuối.
5. Cân nhắc bộ nhớ, độ trễ, locality, khả năng dự đoán tải và chính sách của thư viện trước khi quyết định tự động thu nhỏ hay giữ capacity.

## 1. Bài toán: đã xóa dữ liệu, vì sao bộ nhớ vẫn lớn?

Giả sử ứng dụng thu thập nhật ký có lúc giữ tới một triệu phần tử. Sau đợt cao điểm, phần lớn phần tử được xóa, chỉ còn 10.000 bản ghi.

~~~text
Lúc cao điểm:
size = 1.048.576, capacity = 1.048.576
[x][x][x][x][x][x][x][x] ... [x]

Sau khi xóa phần lớn, nếu KHÔNG thu nhỏ:
size = 10.000, capacity = 1.048.576
[x][x] ... [x][ ][ ][ ][ ] ... [ ]
           |<----- rất nhiều slot đã dự trữ ----->|
~~~

Các slot trống giúp mảng thêm phần tử mới mà chưa cần cấp phát lại. Nhưng nếu lượng dữ liệu sẽ duy trì thấp trong thời gian dài, việc giữ nguyên vùng dự trữ lớn có thể không hợp lý.

Vấn đề đặt ra: **Thu nhỏ mảng khi nào để tiết kiệm bộ nhớ mà không phải cấp phát và sao chép lại quá thường xuyên?**

## 2. Size và capacity: hai đại lượng khác nhau

Đối với một mảng động điển hình:

- **size (n):** Số phần tử logic hiện đang lưu. Chỉ số phần tử hợp lệ là **0 ≤ i < n**.
- **capacity (C):** Số slot mà vùng lưu trữ đã cấp phát có thể chứa trước khi cần tăng dung lượng. Thông thường **0 ≤ n ≤ C**.
- **Slack/unused capacity:** Số slot chưa có phần tử, bằng **C − n**.
- **Hệ số sử dụng (load/occupancy):** Nếu C > 0, đặt **α = n / C**.

Ví dụ:

| n | C | Slot chưa sử dụng C − n | Mức sử dụng α |
| ---: | ---: | ---: | ---: |
| 8 | 8 | 0 | 100% |
| 9 | 16 | 7 | 56,25% |
| 4 | 16 | 12 | 25% |
| 4 | 8 | 4 | 50% |
| 0 | 4 | 4 | 0% |

Đối với mảng tự mở rộng, **capacity có thể lớn hơn size** để giảm số lần cấp phát. Tùy cách cài đặt, phần tử có thể được lưu trực tiếp trong slot hoặc slot giữ **tham chiếu/con trỏ** đến đối tượng khác. Vì thế, phần bộ nhớ tính từ capacity chưa nhất thiết là toàn bộ bộ nhớ của đối tượng.

### Bất biến cần duy trì

Một cách cài đặt đơn giản có thể chọn **capacity tối thiểu C_min = 4** và cam kết:

~~~text
C >= C_min > 0
0 <= n <= C
Các phần tử hợp lệ nằm tại chỉ số 0, 1, ..., n-1.
Thứ tự các phần tử được giữ nguyên khi cấp phát lại.
Các slot từ n đến C-1 không thuộc dãy phần tử logic.
~~~

Đây là bất biến nội bộ. Sau mỗi lần **append** hoặc **pop** thành công, cấu trúc phải tiếp tục thỏa tất cả điều kiện trên.

## 3. Vì sao mảng động phải cấp phát lại?

Giả sử mảng đầy: **n = C = 8**. Muốn thêm phần tử thứ chín, cấu trúc cần vùng lưu trữ đủ lớn.

Một chính sách tăng dung lượng phổ biến:

1. Cấp phát bộ đệm mới có **capacity = 2C = 16**.
2. Sao chép hoặc chuyển **n = 8** phần tử hiện có sang bộ đệm mới.
3. Thêm phần tử thứ chín tại chỉ số 8.
4. Chuyển sang bộ đệm mới và giải phóng bộ đệm cũ theo cách quản lý bộ nhớ tương ứng.

~~~text
Trước append: n=8, C=8
[0][1][2][3][4][5][6][7]

Sau append(8): n=9, C=16
[0][1][2][3][4][5][6][7][8][ ][ ][ ][ ][ ][ ][ ]
~~~

Một lần mở rộng có thể tốn **O(n)** thời gian vì phải di chuyển n phần tử; các lần append không mở rộng chỉ ghi vào một slot, thường **O(1)**. Xét một chuỗi nhiều append với hệ số tăng cố định lớn hơn 1, tổng số phần tử từng phải di chuyển được khống chế bởi cấp số nhân, dẫn tới **O(1) trung bình phân bổ cho mỗi append**.

Nếu mỗi lần đầy chỉ tăng capacity thêm đúng **1 slot**, chuỗi n lần thêm có thể sao chép khoảng **1 + 2 + ... + (n − 1) = O(n²)** phần tử. Đây là lý do chính sách tăng theo tỷ lệ hình học thường hiệu quả hơn.

## 4. Xóa phần tử cuối không bắt buộc phải thu nhỏ

Với thao tác **pop()** ở cuối, phần tử cuối được loại khỏi dãy logic: **n mới = n cũ − 1**. Có hai cách quản lý capacity.

**Cách A — Giữ nguyên capacity:** Chỉ giảm size, giải phóng hoặc xóa tham chiếu đến phần tử đã bỏ. Ưu điểm là không phát sinh việc chuyển toàn bộ dữ liệu; lần thêm tiếp theo có thể tận dụng slot trống.

**Cách B — Thu nhỏ capacity khi cần:** Sau khi giảm size, nếu vùng dự trữ đang quá lớn, cấp phát bộ đệm nhỏ hơn và di chuyển các phần tử còn lại. Ưu điểm là giảm lượng slot giữ lại; nhược điểm là tốn thêm thời gian, băng thông bộ nhớ và có thể gây độ trễ lớn trong một lần pop cụ thể.

Không có quy tắc “cứ pop là giảm capacity”. **Giảm size** là thay đổi logic; **giảm capacity** là một quyết định quản lý vùng lưu trữ.

### Vì sao không thu nhỏ đến vừa đúng size?

Giả sử chính sách tự thu nhỏ sao cho **C = n** sau mỗi lần xóa:

~~~text
Ban đầu:  n=100, C=100
pop():    n= 99, C= 99  -> có thể phải cấp phát lại và sao chép 99 phần tử
pop():    n= 98, C= 98  -> lại sao chép 98 phần tử
...
~~~

Nếu mỗi bước thực sự cấp phát lại, chuỗi xóa có thể tốn **O(n²)** tổng công sao chép. Khi ứng dụng lại thêm một phần tử, mảng sẽ đầy rất nhanh. Vì vậy, muốn tự động thu nhỏ thì cần **chừa vùng dự trữ** và **không thu nhỏ trong mọi lần pop**.

## 5. Hiện tượng tăng–giảm liên tục quanh ngưỡng

Giả sử có chính sách:

- **Tăng gấp đôi** khi mảng đầy và cần append.
- **Giảm một nửa** ngay khi size còn tối đa **một nửa capacity**, tức **n ≤ C/2**.

Tưởng tượng mảng vừa có **n = C = 8**:

~~~text
Ban đầu:            n=8, C=8
append(x) khi đầy:  n=9, C=16 -> cấp phát, sao chép 8 phần tử
pop():              n=8, C= 8 -> vì n<=16/2, lại cấp phát, sao chép 8 phần tử
append(x):          n=9, C=16 -> lại cấp phát và sao chép
pop():              n=8, C= 8 -> lại cấp phát và sao chép
...
~~~

Hai thao tác **append, pop** luân phiên giữ số phần tử quanh 8–9, nhưng mỗi thao tác lại sao chép khoảng 8 phần tử. Khi quy mô là N, một chuỗi Θ(N) thao tác dao động như vậy có thể tốn **Θ(N²)** tổng thời gian trong cấu hình bất lợi tương ứng.

Hiện tượng này gọi là **resize thrashing**: hệ thống liên tục cấp phát, sao chép và giải phóng bộ đệm vì hai ngưỡng nằm quá sát nhau.

**Nguyên nhân:** Sau khi mở rộng từ 8 lên 16, mức sử dụng vừa vào khoảng **9/16 ≈ 56%**. Chỉ cần pop một lần, mức sử dụng còn **8/16 = 50%**, chạm đúng ngưỡng thu nhỏ. Thu nhỏ về 8 lại khiến mảng đầy, nên append tiếp theo buộc phải mở rộng.

Điều cần sửa là **chính sách ngưỡng**, không phải bản thân thao tác pop.

## 6. Tách hai ngưỡng bằng hysteresis

**Hysteresis** có nghĩa là chọn các điều kiện tăng và giảm cách nhau đủ xa để hệ thống không liên tục đổi trạng thái do những thay đổi nhỏ ở cùng một ranh giới.

Chính sách tham khảo:

1. **Append:** Nếu trước khi thêm có **n = C**, tăng capacity lên **2C**, rồi thêm.
2. **Pop:** Xóa phần tử cuối, giảm size. Nếu **C > C_min** và **n ≤ C/4**, thu nhỏ capacity xuống **max(C_min, C/2)**.
3. Sau mỗi lần thay đổi, giữ **0 ≤ n ≤ C** và không làm mất thứ tự dữ liệu.

~~~text
                    MẢNG ĐỘNG

append khi đầy                 pop rồi còn rất thưa
n == C                         n <= C/4
   |                               |
   v                               v
capacity *= 2                 capacity /= 2
   |                               |
   +-------------+-----------------+
                 |
                 v
            Giữ 0 <= n <= C
~~~

**Ngưỡng 1/4** thấp hơn rõ rệt mức sử dụng khoảng **1/2** ngay sau khi co. Vì vậy, một vài lần pop/append ngay sát thời điểm vừa co/giãn không đủ khiến capacity đổi ngược trở lại.

### Tại sao sau khi co, mảng không lập tức phải co tiếp?

Giả sử **C = 16**, sau pop còn **n = 4**. Điều kiện **n ≤ C/4** đúng nên co **C từ 16 xuống 8**. Lúc này:

~~~text
n = 4, C = 8, alpha = 4/8 = 1/2
~~~

Muốn co tiếp từ 8 xuống 4, cần giảm **n đến 2 hoặc ít hơn**. Muốn tăng từ 8 lên 16, phải thêm đến đủ 8 rồi thực hiện append tiếp theo. Ta đã tạo được một **khoảng an toàn** giữa các lần đổi capacity.

### Theo dõi từng thao tác

Giả sử capacity tối thiểu là 4:

| Thao tác | size sau thao tác | capacity sau thao tác | Giải thích |
| --- | ---: | ---: | --- |
| Bắt đầu với 8 phần tử | 8 | 8 | Đang đầy |
| **append(x)** | 9 | 16 | Đầy trước append nên tăng 8 → 16 |
| **pop()** | 8 | 16 | 8 > 16/4, chưa co |
| **pop()** | 7 | 16 | Chưa co |
| **pop()** | 6 | 16 | Chưa co |
| **pop()** | 5 | 16 | Chưa co |
| **pop()** | 4 | 8 | 4 ≤ 16/4, co 16 → 8 |
| **append(y)** | 5 | 8 | Còn chỗ, không giãn |
| **pop()** | 4 | 8 | 4 > 8/4, không co |
| **pop()** | 3 | 8 | Chưa co |
| **pop()** | 2 | 4 | 2 ≤ 8/4, co 8 → 4 |

Một **append, pop** ngay sau khi co **không** gây co/giãn lặp lại. Tuy vậy, các phép cấp phát vẫn có thể xảy ra khi dữ liệu thật sự tăng hoặc giảm đủ nhiều.

## 7. Ví dụ cài đặt bằng Python: mô phỏng quản lý capacity

Python **list** tự quản lý capacity theo chi tiết cài đặt riêng; lớp dưới đây **cố ý mô phỏng** mảng động bằng một list đóng vai trò vùng đệm. Nó cho phép quan sát rõ size, capacity và thời điểm sao chép.

~~~python
class DynamicArrayModel:
    MIN_CAPACITY = 4

    def __init__(self):
        self._size = 0
        self._buffer = [None] * self.MIN_CAPACITY
        self.resize_count = 0
        self.moved_items = 0  # Số phần tử logic đã sao chép khi resize

    @property
    def size(self):
        return self._size

    @property
    def capacity(self):
        return len(self._buffer)

    def _resize(self, new_capacity):
        if new_capacity < max(self._size, self.MIN_CAPACITY):
            raise ValueError("new capacity is too small")

        new_buffer = [None] * new_capacity
        for i in range(self._size):
            new_buffer[i] = self._buffer[i]

        self.moved_items += self._size
        self.resize_count += 1
        self._buffer = new_buffer

    def append(self, value):
        if self._size == self.capacity:
            self._resize(2 * self.capacity)

        self._buffer[self._size] = value
        self._size += 1

    def pop(self):
        if self._size == 0:
            raise IndexError("pop from empty dynamic array")

        value = self._buffer[self._size - 1]
        self._size -= 1
        self._buffer[self._size] = None  # Bỏ tham chiếu tới phần tử đã lấy

        if (self.capacity > self.MIN_CAPACITY
                and self._size <= self.capacity // 4):
            self._resize(max(self.MIN_CAPACITY, self.capacity // 2))

        return value

    def to_list(self):
        return self._buffer[:self._size]


arr = DynamicArrayModel()
for x in range(8):
    arr.append(x)

assert (arr.size, arr.capacity) == (8, 8)
arr.append(8)
assert (arr.size, arr.capacity) == (9, 16)

assert arr.pop() == 8
assert (arr.size, arr.capacity) == (8, 16)  # Không co ngay

for _ in range(4):
    arr.pop()
assert (arr.size, arr.capacity) == (4, 8)    # Co khi còn 1/4
assert arr.to_list() == [0, 1, 2, 3]

arr.append(99)
assert (arr.size, arr.capacity) == (5, 8)    # Không giãn ngay
assert arr.pop() == 99
assert (arr.size, arr.capacity) == (4, 8)    # Không co ngay
~~~

### Giải thích các quyết định trong mô hình

- **_buffer** chứa capacity slot, còn **_size** quyết định số phần tử logic hợp lệ.
- Chỉ khi **_size == capacity** mới cần tăng vùng đệm trước append.
- Sau pop, **xóa tham chiếu** ở slot vừa bỏ để vùng đệm không giữ đối tượng đã không còn thuộc cấu trúc (nếu còn tham chiếu ở nơi khác, đối tượng vẫn tồn tại).
- Khi co, **chỉ sao chép _size phần tử còn sống**; không sao chép các slot dư.
- Thu nhỏ **không được giảm capacity xuống dưới _size**, và có sàn **MIN_CAPACITY** để không phải tính toán trên vùng đệm có 0 slot.

Hàm **to_list()** chỉ để quan sát nội dung; việc cắt list ở đây tạo danh sách mới với chi phí **O(n)**. Nó không phải một phần của chi phí append/pop.

Đây là **mô hình giáo dục**, không nhằm vượt hiệu năng của list chuẩn trong Python: mỗi lần _resize dùng một list mới và sao chép các **tham chiếu** đến đối tượng, không tự sao chép sâu đối tượng. Trong ngôn ngữ lưu phần tử theo giá trị, chi phí sao chép/chuyển đối tượng có thể khác.

## 8. Phân tích độ phức tạp: chi phí đơn lẻ và trung bình phân bổ

Gọi **n** là size trước hoặc sau thao tác và **C** là capacity hiện hành.

| Thao tác | Chi phí thường gặp | Trường hợp có resize | Bộ nhớ |
| --- | --- | --- | --- |
| Truy cập a[i] hợp lệ | **O(1)** | Không cần đổi capacity | **O(1)** phụ |
| append khi còn chỗ | **O(1)** | Không | **O(1)** phụ |
| append khi đầy | Có thể **O(n)** | Tăng capacity, di chuyển n phần tử | Bộ đệm mới O(n) |
| pop không kích hoạt co | **O(1)** | Không | **O(1)** phụ |
| pop kích hoạt co | Có thể **O(n)** | Tạo vùng nhỏ hơn, di chuyển các phần tử còn lại | Bộ đệm mới O(n) |
| Chuỗi append/pop với chính sách nhân đôi và co ở 1/4 | **O(1) trung bình phân bổ mỗi thao tác** | Một số thao tác đơn lẻ vẫn O(n) | Không gian lưu trữ O(n + C_min) trong mô hình này |

### Vì sao được gọi là O(1) trung bình phân bổ?

**Phân tích trung bình phân bổ (amortized analysis)** đánh giá **tổng chi phí của cả chuỗi thao tác**, kể cả những thao tác đắt, rồi phân bổ chi phí đó lên chuỗi. Nó **không** có nghĩa thao tác bất kỳ sẽ luôn O(1), cũng **không** cần giả định thao tác đầu vào là ngẫu nhiên.

Với chính sách trên, ta có thể lập luận:

1. **Sau khi tăng** capacity từ C lên 2C vì mảng đầy, mảng có khoảng một nửa slot trống. Muốn phải tăng lần nữa, cần thêm Θ(C) phần tử. Muốn giảm xuống C, phải xóa đủ để size xuống tối đa **(2C)/4 = C/2**, tức cũng cần Θ(C) lần pop kể từ thời điểm vừa tăng.
2. **Sau khi giảm** capacity từ C xuống C/2 tại size khoảng C/4, mức sử dụng mới quanh **1/2**. Muốn tăng lại, cần Θ(C) append để lấp đầy C/2 slot; muốn giảm thêm, cũng cần thêm Θ(C) pop để đi xuống ngưỡng một phần tư của capacity mới.
3. Một lần resize chỉ di chuyển **O(C)** phần tử. Vì giữa các lần thay đổi capacity tương ứng có đủ nhiều thao tác thường **O(1)**, chi phí sao chép có thể được “trả” bằng những thao tác đó.

Do đó, với các giả định về cấp phát và di chuyển phần tử có chi phí O(1) mỗi phần tử, **một chuỗi m thao tác append/pop từ trạng thái rỗng có tổng chi phí O(m)**; chi phí trung bình phân bổ là **O(1)** cho mỗi thao tác.

Đây là kết luận cho **chính sách có ngưỡng tách biệt**, không phải mọi chính sách co giãn. Nếu co ngay tại **n ≤ C/2**, chuỗi append/pop luân phiên ở phần 5 không có bảo đảm tương tự.

### Có thể giải thích bằng "tín dụng" thế nào?

Hãy hình dung mỗi append/pop rẻ góp một số đơn vị công vào **quỹ sao chép**. Sau khi thay đổi capacity, thuật toán phải đi qua một khoảng số lượng phần tử đủ lớn trước khi thay đổi capacity tiếp theo; các thao tác đi qua khoảng đó tích lũy đủ tín dụng để trả cho lần sao chép đắt.

Đây là trực giác của **phương pháp kế toán (accounting method)** trong amortized analysis. Chứng minh hình thức cũng có thể dùng **hàm thế năng (potential method)**, nhưng mục tiêu của bài này là thấy rõ nguyên nhân: **khoảng cách giữa các ngưỡng** giúp tránh hiện tượng cứ thay đổi một phần tử lại chuyển toàn bộ mảng.

## 9. Đánh đổi bộ nhớ: giữ lại bao nhiêu dung lượng?

Với chính sách co xuống một nửa khi **n ≤ C/4**, sau khi ổn định sau mỗi thao tác, nếu **C > C_min** thì mức sử dụng thông thường lớn hơn **1/4** và không vượt quá 1. Nói cách khác, khi n dương và capacity chưa chạm sàn, **C < 4n**; ở capacity tối thiểu, bộ nhớ còn bị chi phối bởi C_min.

Do đó, dung lượng cấp phát cho các slot của mô hình là:

~~~text
capacity = O(n + C_min)
slack = capacity - n
~~~

**Lưu ý:** Đây là cận theo số slot, chưa bao gồm độ lớn đối tượng được tham chiếu, metadata của vùng cấp phát và bộ nhớ tạm trong lúc resize. Khi cấp phát lại, **bộ đệm cũ và mới có thể cùng tồn tại tạm thời**, làm mức sử dụng bộ nhớ tức thời cao hơn trạng thái ổn định.

### Ví dụ với dữ liệu co từ đỉnh cao xuống thấp

Giả sử trước đó có **1.048.576 slot**, sau xóa chỉ còn **10.000 phần tử**. Với chính sách giảm một nửa khi size ≤ một phần tư capacity, capacity cuối cùng có thể là **32.768 slot**:

~~~text
1.048.576 -> 524.288 -> 262.144 -> ... -> 65.536 -> 32.768

n = 10.000
C = 32.768
alpha ≈ 30,5%
~~~

Nếu mỗi slot chỉ chứa một **tham chiếu 8 byte** (giả định của ví dụ):

| Chính sách | Capacity | Bộ nhớ slot minh họa |
| --- | ---: | ---: |
| Giữ nguyên vùng dự trữ sau đỉnh tải | 1.048.576 | **8 MiB** |
| Tự co theo ngưỡng 1/4 | 32.768 | **256 KiB** |

Con số chỉ là **bộ nhớ các slot**; không phải tổng RAM của chương trình, không bao gồm bộ nhớ bản thân đối tượng, allocator hay dữ liệu khác. **32.768** cũng không phải capacity nhỏ nhất có thể chứa 10.000 phần tử; nó là kết quả phù hợp với **ngưỡng 1/4 và hệ số co 2**.

### Vì sao không đặt ngưỡng nhỏ hơn nữa?

Có thể dùng ngưỡng **1/8** hoặc giữ capacity cao hơn để tránh cấp phát trong workload thường xuyên tăng trở lại. Đổi lại, hệ số bộ nhớ dự trữ có thể lớn hơn.

Ngưỡng **1/4** là một chính sách dễ phân tích, không phải hằng số tối ưu cho mọi ứng dụng. Chọn ngưỡng thấp hơn ưu tiên **ổn định và tái sử dụng vùng dự trữ**; chọn ngưỡng cao hơn ưu tiên **giải phóng RAM sớm**, nhưng cần kiểm tra tránh thrashing với ngưỡng tăng.

## 10. Khi nào không nên tự động thu nhỏ?

### 10.1. Tải có tính chu kỳ

Một hàng đợi hoặc bộ đệm xử lý công việc có thể đạt đỉnh mỗi giờ, rồi giảm gần về 0. Nếu ứng dụng biết rằng đợt tiếp theo sẽ sớm đến và RAM chưa bị áp lực, giữ capacity có thể tránh nhiều lần cấp phát.

### 10.2. Có yêu cầu độ trễ chặt

Một lần pop đơn giản về logic có thể bỗng phải sao chép hàng trăm nghìn phần tử nếu kích hoạt co. Nếu đường đi xử lý có giới hạn độ trễ nghiêm ngặt, việc thu nhỏ tại đúng thời điểm pop có thể không phù hợp. Một số hệ thống chọn **chỉ thu nhỏ khi rảnh**, xử lý theo đợt, dùng vùng lưu trữ khác hoặc không tự động thu nhỏ.

### 10.3. Di chuyển phần tử đắt hoặc có ràng buộc tham chiếu

Trong các cấu trúc lưu đối tượng trực tiếp, resize có thể liên quan tới **copy/move constructor**; đối tượng lớn hoặc không thể di chuyển tùy ý làm chi phí tăng. Với **std::vector**, khi có tái cấp phát, con trỏ, tham chiếu và iterator trỏ vào các phần tử trước đó có thể bị vô hiệu. Cần tuân thủ quy tắc của thư viện và thiết kế mã gọi.

### 10.4. Bộ nhớ được quản lý bởi runtime

Trả một vùng đệm về allocator **không bảo đảm hệ điều hành ngay lập tức hiển thị RAM của tiến trình giảm tương ứng**. Allocator hoặc runtime có thể giữ vùng nhớ để tái sử dụng. Phải phân biệt **capacity của cấu trúc**, **bộ nhớ allocator đang giữ** và **chỉ số RAM của tiến trình**.

### 10.5. Chỉ xóa phần tử mà không cần giảm RSS

Nếu mục tiêu chỉ là bỏ tham chiếu đến các đối tượng đã xóa, việc giảm size và xóa các slot logic có thể đủ. Có thể giải phóng nhiều đối tượng được tham chiếu mà vẫn giữ mảng slot dự trữ. Chính sách phù hợp phụ thuộc vào chi phí phần tử, bộ cấp phát và áp lực bộ nhớ thật.

## 11. Chính sách của thư viện: đừng suy đoán từ tên thao tác

Những API phổ biến không cam kết tất cả cùng áp dụng chính sách "co khi 1/4".

| Công cụ | Size/capacity | Điều cần nhớ khi thu nhỏ |
| --- | --- | --- |
| **Python list** | **len(list)** cho số phần tử; capacity là chi tiết cài đặt | List có thể cấp phát dư, thu hồi hoặc tái sử dụng theo chiến lược của runtime; Python không cung cấp một API chuẩn kiểu **list.shrink_to_fit()** |
| **C++ std::vector** | **size()**, **capacity()**, **reserve()** | **pop_back()** giảm size; **shrink_to_fit()** là yêu cầu thu nhỏ **không ràng buộc** theo chuẩn; không nên giả định luôn giảm tới size |
| **Java ArrayList** | **size()** có trong API, mảng bên trong là chi tiết cài đặt | **trimToSize()** yêu cầu giảm lưu trữ gần về số phần tử, nhưng cần cân nhắc việc mở rộng trở lại |
| **Mô hình trong bài** | Size và capacity được quản lý tường minh | Co từ C xuống C/2 khi n ≤ C/4, có sàn tối thiểu |

**Chi tiết cài đặt thư viện có thể thay đổi theo phiên bản và môi trường.** Để thiết kế phần mềm có ràng buộc cụ thể, hãy đọc hợp đồng API và đo bằng công cụ phù hợp. Không dùng các giả định về capacity nội bộ của Python list để chứng minh độ đúng của thuật toán.

### Ví dụ với std::vector

~~~cpp
#include <cstddef>
#include <vector>

void example() {
    std::vector<int> values;
    values.reserve(1000);

    for (int i = 0; i < 100; ++i) {
        values.push_back(i);
    }

    // values.size() == 100; capacity() >= 1000.
    values.pop_back();           // size còn 99.

    values.shrink_to_fit();      // Yêu cầu co; không cam kết capacity==size.

    // Không dùng con trỏ/iterator cũ sau một lần thực sự tái cấp phát.
    std::size_t current_size = values.size();
    std::size_t current_capacity = values.capacity();
    (void)current_size;
    (void)current_capacity;
}
~~~

Nếu biết ứng dụng sẽ sớm thêm nhiều phần tử, **reserve()** có thể tránh nhiều lần tăng capacity; nếu chắc chắn vùng dự trữ lâu dài không còn cần, có thể cân nhắc thu nhỏ vào lúc chi phí phù hợp.

## 12. Cách chọn ngưỡng cho một hệ thống cụ thể

Trước khi đặt hệ số tăng/co và ngưỡng, hãy trả lời:

1. **Đường đi thao tác chủ đạo là gì?** Chỉ append/pop cuối hay thường xuyên chèn/xóa giữa? Chèn/xóa giữa mảng động vẫn có thể **O(n)** vì dịch chuyển phần tử, dù không cần resize.
2. **Dữ liệu tăng giảm theo đợt hay dao động từng phần tử?** Với tải dao động sát ngưỡng, cần khoảng cách giữa điều kiện co và giãn.
3. **Bộ nhớ có hạn mức cứng không?** Giữ vùng trống giúp tốc độ thêm, nhưng tốn RAM; co quá nhiều có thể làm tăng latency.
4. **Thời gian sao chép một phần tử bao nhiêu?** Sao chép con trỏ rẻ hơn di chuyển đối tượng phức tạp; cả hai chịu ảnh hưởng locality và allocator.
5. **Có thể thu nhỏ ngoài đường đi xử lý chính không?** Có thể trì hoãn đến thời điểm tải thấp nếu ứng dụng cho phép.
6. **Các tham chiếu/iterator bên ngoài có còn hợp lệ sau resize không?** Phải đọc hợp đồng cụ thể của container.

### Một quy trình thiết kế gọn

**Bước 1 — Định nghĩa bất biến:** 0 ≤ n ≤ C, C ≥ C_min, các phần tử từ 0 đến n − 1 giữ nguyên thứ tự.

**Bước 2 — Chọn tăng theo hình học:** Ví dụ tăng gấp đôi capacity khi đầy.

**Bước 3 — Chọn ngưỡng co thấp hơn đáng kể mức sử dụng sau tăng:** Ví dụ co tại **n ≤ C/4**, co xuống **C/2**.

**Bước 4 — Bảo đảm hậu điều kiện:** Sau co vẫn có C ≥ n; không làm mất phần tử, không giữ tham chiếu không còn hợp lệ, không giảm dưới capacity tối thiểu.

**Bước 5 — Đánh giá theo hai chỉ tiêu:** Tổng thời gian chuỗi thao tác và **độ trễ lớn nhất một thao tác**; bộ nhớ slot ổn định và **mức dùng bộ nhớ đỉnh lúc cấp phát lại**.

**Bước 6 — Kiểm tra workload đại diện:** Tải tăng đều, tải giảm đều, dao động quanh ngưỡng, đợt cao điểm lặp lại, mảng rỗng và một phần tử.

## 13. Các sai lầm cần tránh

1. **“Sau pop thì capacity phải giảm.”** Không. Pop giảm size; giảm capacity là chính sách riêng.
2. **“Co ngay khi n ≤ C/2 chắc chắn tối ưu RAM.”** Có thể gây co/giãn mỗi lần append/pop quanh ngưỡng, làm sao chép liên tục.
3. **“Append/pop của mảng động luôn O(1).”** Không đúng cho trường hợp xấu nhất của từng thao tác có resize; nhận định đúng thường là **O(1) trung bình phân bổ** với chính sách thích hợp.
4. **“O(1) trung bình phân bổ nghĩa là mỗi thao tác đều nhanh như nhau.”** Không. Một lần resize vẫn có thể mất O(n) và tạo đỉnh độ trễ.
5. **“Capacity là số phần tử tồn tại.”** Sai. Chỉ số hợp lệ vẫn dựa trên size, không dựa trên capacity.
6. **“Thu nhỏ luôn làm RAM của tiến trình giảm ngay.”** Không chắc. Allocator/runtime có thể giữ bộ nhớ để tái sử dụng.
7. **“Sao chép mảng luôn là sao chép sâu đối tượng.”** Không. Với mảng tham chiếu, thường chỉ chuyển hoặc sao chép tham chiếu; ngữ nghĩa khác giữa các ngôn ngữ.
8. **“Ngưỡng 1/4 bắt buộc đúng cho mọi thư viện.”** Không. Đó là một thiết kế có phân tích tốt, không phải hợp đồng chung của mọi dynamic array.
9. **“Thu nhỏ tới C=n sau mỗi pop là tiết kiệm nhất nên luôn tốt.”** Tiết kiệm slot ở thời điểm đó nhưng có thể tạo chi phí O(n²) cho chuỗi xóa và cấp phát lại thường xuyên.

## 14. Tự kiểm tra

**Câu 1.** Mảng động có size = 7, capacity = 16. Các chỉ số phần tử hợp lệ là gì? Có thể đọc phần tử ở chỉ số 10 chỉ vì vùng nhớ đã được dự trữ không?

**Câu 2.** Nếu đang có size = 8 và capacity = 8, thêm một phần tử với chính sách nhân đôi tạo size và capacity mới bằng bao nhiêu?

**Câu 3.** Với chính sách co tại n ≤ C/2, vì sao chuỗi **append, pop, append, pop** quanh size = 8 và capacity = 8 có thể gây thrashing?

**Câu 4.** Với chính sách co tại n ≤ C/4, từ size = 9 và capacity = 16, cần pop bao nhiêu lần để lần đầu tiên co về capacity = 8?

**Câu 5.** Sau khi co từ C = 16 về C = 8 tại n = 4, cần size giảm tới bao nhiêu để co tiếp về C = 4?

**Câu 6.** Hai lần pop liên tiếp có thể có thời gian thực tế rất khác nhau dù cùng là thao tác bỏ phần tử cuối. Tại sao?

**Câu 7.** Nếu mảng có n = 10.000, C = 32.768, một slot lưu tham chiếu 8 byte, bộ nhớ phần slot đang được giữ là bao nhiêu KiB? Đây đã là tổng RAM của mảng và các đối tượng chưa?

**Câu 8.** Vì sao tổng thời gian của m thao tác append/pop với chính sách nhân đôi và co ở 1/4 có thể là O(m), dù một lần co cụ thể có thể O(n)?

**Câu 9.** Trong C++, gọi **std::vector::shrink_to_fit()** có bảo đảm capacity sau đó bằng size không?

**Câu 10.** Ứng dụng xử lý lượng dữ liệu tăng mạnh mỗi giờ rồi gần như rỗng trong vài phút. Có nên luôn co mảng ngay khi xuống ngưỡng 1/4 không? Hãy nêu hai yếu tố cần cân nhắc.

<details>
<summary>Gợi ý đáp án</summary>

1. Chỉ số hợp lệ là **0..6**; **10** không hợp lệ vì capacity không tạo thêm phần tử logic.
2. Sau append: **size = 9**, **capacity = 16**.
3. Append khiến C tăng 8 → 16 tại n = 9; pop về n = 8 chạm ngưỡng 16/2 và co 16 → 8; append tiếp lại phải tăng. Mỗi bước có thể sao chép nhiều phần tử.
4. **5 lần pop**: 9 → 8 → 7 → 6 → 5 → 4. Tại n = 4 mới thỏa n ≤ 16/4.
5. Size phải xuống **2 hoặc ít hơn** vì ngưỡng kế tiếp là 8/4 = 2.
6. Một pop chỉ giảm size trong O(1), pop khác có thể kích hoạt cấp phát lại và sao chép các phần tử còn sống, mất O(n).
7. **32.768 × 8 = 262.144 byte = 256 KiB** cho phần slot. Chưa bao gồm đối tượng được tham chiếu, metadata, allocator và bộ nhớ tạm.
8. Sau mỗi lần đổi capacity theo các ngưỡng tách biệt, cần đủ nhiều thao tác rẻ trước lần đổi tiếp theo; chúng phân bổ được chi phí sao chép O(n).
9. **Không**. Đây là yêu cầu thu nhỏ không ràng buộc theo chuẩn.
10. Cần cân nhắc **độ dài khoảng tải thấp, khả năng sắp tăng lại, giới hạn RAM, độ trễ được phép và chi phí cấp phát/copy**; có thể giữ vùng dự trữ hoặc thu nhỏ vào lúc ít tải.

</details>

## Ghi nhớ

**Mảng động có size là số phần tử đang tồn tại, capacity là số slot được dự trữ.** Xóa phần tử làm size giảm nhưng không bắt buộc phải giảm capacity. Thu nhỏ giúp giảm vùng trống, song nếu co quá sớm tại ngưỡng một nửa rồi tăng gấp đôi khi đầy, thao tác thêm/xóa sát ngưỡng có thể liên tục tạo bản sao dữ liệu.

Một chính sách dễ phân tích là **nhân đôi capacity khi đầy** và **giảm một nửa khi size còn tối đa một phần tư capacity**, với capacity tối thiểu phù hợp. Khoảng cách giữa hai ngưỡng chống dao động, cho **O(1) trung bình phân bổ** trên chuỗi append/pop dưới các giả định thông thường; mỗi lần resize riêng lẻ vẫn có thể **O(n)**. Khi áp dụng, hãy cân nhắc cả bộ nhớ, độ trễ, bất biến, đặc tính của thư viện và tải thực tế để chọn cấu trúc dữ liệu phù hợp.
