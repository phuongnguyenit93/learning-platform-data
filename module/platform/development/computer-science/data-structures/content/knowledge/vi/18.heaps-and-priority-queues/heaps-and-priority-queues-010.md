# Heap d-nhánh và đánh đổi chiều cao với số phép so sánh

**Heap d-nhánh** (*d-ary heap*) là một heap mà mỗi nút có tối đa d con. Nó mở rộng binary heap bằng cách cho phép một nút có nhiều con hơn, nhưng vẫn giữ hình dạng **cây hoàn chỉnh** và thường được lưu gọn trong mảng. Khi tăng d, cây thấp hơn; đổi lại, mỗi lần đi xuống phải xem xét nhiều con hơn để chọn nút cần đổi chỗ.

Đây là một đánh đổi quan trọng khi thiết kế hàng đợi ưu tiên (*priority queue*). Nếu ứng dụng thường xuyên chèn phần tử hoặc giảm khóa, heap có nhiều nhánh có thể giảm số tầng phải đi qua. Nếu ứng dụng thường xuyên lấy phần tử có độ ưu tiên tốt nhất, mỗi tầng có nhiều con khiến bước chọn con tốt nhất tốn thêm phép so sánh.

Bài này dùng **min-heap** làm ví dụ: khóa ở cha nhỏ hơn hoặc bằng khóa ở mọi con. Với max-heap, ta đảo chiều so sánh. Ta sẽ xác định công thức chỉ số, tính chiều cao theo d, phân tích số phép so sánh của sift-up và sift-down, rồi cài đặt một d-ary min-heap bằng Python.

Sau bài học, bạn có thể:

1. Mô tả bất biến heap và hình dạng complete d-ary tree.
2. Tính chỉ số cha/con trong mảng 0-based và 1-based.
3. Giải thích chiều cao giảm theo log cơ số d.
4. Phân tích vì sao insert thường có O(log_d n) phép so sánh, còn extract-min có O(d log_d n).
5. Giải thích build-heap bottom-up có thời gian O(n).
6. Chọn d phù hợp với tỷ lệ insert, decrease-key và extract-min của workload.

## 1. Heap d-nhánh là gì?

Heap là cây có hai đặc điểm:

- **Hình dạng:** cây hoàn chỉnh (*complete tree*): mọi mức trừ mức cuối đều đầy; mức cuối được lấp từ trái sang phải.
- **Thứ tự heap:** mỗi nút thỏa quan hệ ưu tiên với các con trực tiếp.

Với min-heap:

\[
key(parent(v)) \le key(v).
\]

Với max-heap, dấu so sánh đảo lại:

\[
key(parent(v)) \ge key(v).
\]

Trong d-ary heap, một nút có tối đa **d con**. Binary heap là trường hợp d=2; ternary heap có d=3; 4-ary heap có d=4.

Ví dụ min-heap 3-nhánh:

~~~text
                 2
           /     |     \
          5      4      8
        / | \  / | \  / | \
       9  7  6 11 10 12 15 13 18
~~~

Mỗi nút cha nhỏ hơn hoặc bằng từng con. Heap **không yêu cầu** mọi phần tử ở một tầng nhỏ hơn mọi phần tử ở tầng sâu hơn theo thứ tự toàn cục; chỉ quan hệ cha–con được bảo đảm. Vì thế, mảng heap không được sắp xếp tăng dần hoàn toàn.

### Heap d-nhánh và hàng đợi ưu tiên

Priority queue cần lấy phần tử có độ ưu tiên nhỏ nhất hoặc lớn nhất. Min-heap cung cấp:

- `peek`: xem phần tử nhỏ nhất ở gốc mà không xóa.
- `push`: thêm phần tử.
- `pop_min`: lấy và xóa phần tử nhỏ nhất.
- `decrease_key`: giảm độ ưu tiên/khóa của một phần tử đã biết vị trí.

Heap d-nhánh giữ các thao tác này hiệu quả bằng cách chỉ điều chỉnh một đường từ nút thay đổi lên hoặc xuống.

## 2. Biểu diễn bằng mảng và công thức chỉ số

Vì cây complete, ta lưu các nút theo thứ tự level-order trong mảng liên tiếp. Không cần cấp phát đối tượng nút hoặc lưu riêng con trỏ cha/con.

### Mảng 0-based

Với nút ở chỉ số i:

\[
parent(i)=\left\lfloor\frac{i-1}{d}\right\rfloor,\quad i>0
\]

Các con có chỉ số:

\[
child_j(i)=di+j+1,\quad 0\le j<d.
\]

Tức là nhóm chỉ số con nằm trong khoảng:

\[
[di+1,\;di+d].
\]

Chỉ những chỉ số nhỏ hơn n (độ dài mảng) mới tồn tại.

Ví dụ d=3:

| Nút ở index | Cha | Nhóm chỉ số con |
| ---: | ---: | --- |
| 0 | Không có | 1, 2, 3 |
| 1 | 0 | 4, 5, 6 |
| 2 | 0 | 7, 8, 9 |
| 3 | 0 | 10, 11, 12 |
| 4 | 1 | 13, 14, 15 |

Với d=3, nút ở index 2 có các con 7, 8, 9; nút ở index 8 có cha `floor((8−1)/3)=2`.

### Mảng 1-based

Nếu dành index 0 làm ô không dùng, công thức là:

\[
parent(i)=\left\lfloor\frac{i-2}{d}\right\rfloor+1,\quad i>1
\]

\[
child_j(i)=d(i-1)+j+2,\quad 0\le j<d.
\]

Nhóm chỉ số con nằm trong:

\[
[d(i-1)+2,\;d(i-1)+d+1].
\]

Đối với d=2, công thức 1-based trở thành cha i//2, con trái 2i, con phải 2i+1 như binary heap quen thuộc.

### Vì sao mảng không có khoảng trống?

Một cây d-ary heap luôn complete. Do đó các nút được đánh số liên tục theo level-order: không thể có một vị trí trống ở giữa rồi lại có nút ở vị trí sau. Điều này khác với biểu diễn cây nhị phân tùy ý bằng công thức vị trí, vốn có thể cần placeholder khi cây thưa.

## 3. Chiều cao giảm theo cơ số d

Ở mức 0 có tối đa 1 nút; mức 1 có tối đa d nút; mức 2 có tối đa d² nút; nói chung mức k có tối đa d^k nút.

Tổng số nút tối đa từ mức 0 đến h là:

\[
1+d+d^2+\cdots+d^h
=\frac{d^{h+1}-1}{d-1}.
\]

Vì vậy, chiều cao của complete d-ary heap có n nút là:

\[
h=\left\lfloor\log_d((d-1)(n-1)+1)\right\rfloor
=O(\log_d n).
\]

Với n=1, h=0. Khi d tăng, số tầng cần thiết cho cùng n nút giảm.

Ví dụ n xấp xỉ 1.000:

| Số nhánh d | Số mức gần đúng | Chiều cao gần đúng |
| ---: | ---: | ---: |
| 2 | 10 | 9 |
| 3 | 7 | 6 |
| 4 | 6 | 5 |
| 8 | 5 | 4 |

Các con số là minh họa cho độ lớn; số mức thực tế còn phụ thuộc phần tử cuối có lấp đầy đến đâu.

### Chiều cao thấp hơn có nghĩa là ít so sánh hơn?

Không phải cho mọi thao tác. Khi đi **lên**, mỗi tầng chỉ cần so sánh với một cha. Ít tầng hơn thường đồng nghĩa ít so sánh hơn. Khi đi **xuống**, phải tìm con tốt nhất trong tối đa d con ở mỗi tầng. Số tầng giảm nhưng số ứng viên mỗi tầng tăng.

Đây là điểm cốt lõi của bài: cần phân tích cả **chiều cao** lẫn **số phép so sánh tại mỗi tầng**.

## 4. Sift-up: đi lên qua một cha

Khi chèn phần tử mới:

1. Thêm phần tử vào cuối mảng, giữ tính complete.
2. So sánh nó với cha.
3. Nếu vi phạm thứ tự heap, đổi chỗ với cha.
4. Tiếp tục cho đến khi quan hệ heap được khôi phục hoặc tới gốc.

Với min-heap, nếu phần tử mới nhỏ hơn cha thì đổi chỗ. Mỗi tầng chỉ cần **một phép so sánh** giữa phần tử đang đi lên và cha của nó.

~~~text
Min-heap 3-nhánh trước khi chèn 1:

                 2
              /  |  \
             5   4   8

Thêm 1 vào cuối:

                 2
              /  |  \
             5   4   8
            /
           1

Sift-up: so sánh 1 với 5, đổi chỗ:

                 2
              /  |  \
             1   4   8
            /
           5

So sánh 1 với 2, đổi chỗ:

                 1
              /  |  \
             2   4   8
            /
           5
~~~

Phần tử mới đi lên tối đa h tầng. Do đó:

\[
T_{insert}=O(h)=O(\log_d n).
\]

Số phép so sánh trong sift-up cũng O(log_d n), tối đa một phép so sánh ở mỗi tầng (bỏ qua kiểm tra biên).

`decrease_key` trong min-heap có cùng hướng điều chỉnh: khi khóa giảm, nút có thể vi phạm với cha, nên sift-up có O(log_d n) tầng và O(log_d n) phép so sánh. Với max-heap, `increase_key` là thao tác đối xứng.

## 5. Sift-down: phải chọn trong tối đa d con

Khi lấy phần tử nhỏ nhất:

1. Lưu phần tử ở gốc để trả về.
2. Lấy phần tử cuối mảng thay vào gốc rồi bỏ ô cuối.
3. Xét tối đa d con của nút hiện tại, tìm con nhỏ nhất.
4. Nếu con nhỏ nhất nhỏ hơn nút hiện tại, đổi chỗ.
5. Tiếp tục tại vị trí mới cho đến khi thứ tự heap hợp lệ.

Khác với sift-up, ở mỗi tầng sift-down cần so sánh nhiều con:

- Có tối đa d con.
- Để tìm con nhỏ nhất trong d ứng viên, cần tối đa d−1 phép so sánh.
- Cần thêm một phép so sánh giữa con nhỏ nhất và nút hiện tại.

Vì vậy, một tầng tốn tối đa khoảng **d phép so sánh**. Sift-down đi qua tối đa h tầng:

\[
T_{extract\_min}=O(dh)=O(d\log_d n).
\]

### Minh họa chọn con tốt nhất

Giả sử nút hiện tại có khóa 20 và ba con có khóa 9, 5, 12. Với min-heap, phải chọn con có khóa 5 để đổi chỗ với 20. Chọn con đầu tiên mà không so sánh cả nhóm có thể làm heap sai nếu một con khác nhỏ hơn.

~~~text
                 20
             /   |   \
            9    5    12

Chọn min(9, 5, 12) = 5 rồi đổi:

                  5
             /   |   \
            9   20    12
~~~

Khi nút có ít hơn d con (thường ở tầng cuối), chỉ xét những con thực sự tồn tại.

## 6. Bảng độ phức tạp theo d

Gọi n là số phần tử, d là số nhánh tối đa, h=O(log_d n). Bảng dưới mô tả min-heap d-nhánh lưu bằng mảng:

| Thao tác | Cách thực hiện | Thời gian |
| --- | --- | --- |
| Xem min (`peek`) | Đọc gốc | O(1) |
| Chèn (`push`) | Thêm cuối + sift-up | O(log_d n) |
| Lấy min (`pop_min`) | Thay gốc bằng cuối + sift-down | O(d log_d n) |
| Giảm khóa (`decrease_key`) | Sift-up | O(log_d n) |
| Tìm một giá trị bất kỳ | Quét mảng | O(n) |
| Xây heap từ mảng (`heapify`) | Sift-down từ các nút trong theo thứ tự ngược | O(n) |
| Bộ nhớ | Lưu n phần tử trong mảng | O(n) |

Với d là hằng số, nhiều bảng độ phức tạp giản lược ghi insert và extract-min đều O(log n). Nhưng khi **so sánh số phép so sánh theo d**, phải giữ hệ số d trong sift-down: O(d log_d n).

### Số phép so sánh ở từng thao tác

| Thao tác | Số tầng tối đa | So sánh mỗi tầng | Tổng so sánh |
| --- | ---: | ---: | ---: |
| Sift-up | O(log_d n) | 1 | O(log_d n) |
| Sift-down | O(log_d n) | tối đa d | O(d log_d n) |

Các cận này mô tả số phép so sánh khóa theo trường hợp xấu; chi phí đổi chỗ và truy cập bộ nhớ cần được đo riêng trong triển khai thực tế.

## 7. Vì sao build-heap bottom-up là O(n)?

Một cách dễ nghĩ nhưng kém hiệu quả là chèn lần lượt n phần tử vào heap: O(n log_d n) theo cận trên đơn giản. **Bottom-up heapify** tận dụng việc phần lớn nút nằm gần lá:

1. Các lá đã là heap vì không có con.
2. Duyệt các nút trong theo thứ tự từ cuối mảng về gốc.
3. Sift-down từng nút; khi xử lý một nút, các cây con của nó đã là heap.

Một nút ở độ cao k tính từ lá chỉ có thể đi xuống tối đa k tầng. Số nút có thể đi xuống ít nhất k tầng giảm theo cấp số nhân theo k; mỗi tầng có tối đa d phép so sánh. Cộng chi phí trên tất cả nút cho kết quả O(n) với d cố định, không phải O(n log_d n).

Một trực giác khác: rất nhiều nút chỉ có thể sift-down một hoặc hai bước; chỉ một số ít nút gần gốc mới có thể đi qua nhiều tầng. Có thể chặn tổng công việc bởi:

\[
O\left(dn\sum_{k\ge1}\frac{1}{d^k}\right)=O(n),\quad d\ge2.
\]

Với d cố định, tổng chuỗi hình học hội tụ; tổng chiều dài các đường sift-down trong build-heap là tuyến tính theo số nút.

## 8. Đánh đổi d: ít tầng hơn hay nhiều so sánh hơn?

Tăng d có hai tác động ngược chiều:

| Khi tăng d | Tác động |
| --- | --- |
| Mỗi nút có thể có nhiều con hơn | Cây thấp hơn, h giảm |
| Sift-up đi qua ít tầng hơn | Insert và decrease-key thường cần ít so sánh hơn |
| Sift-down phải xem xét nhiều con hơn mỗi tầng | Extract-min cần nhiều so sánh để chọn con tốt nhất |
| Nhóm con nằm liên tiếp trong mảng | Có thể tận dụng tính cục bộ bộ nhớ khi quét các con |
| Một nút có nhiều nhánh hơn | Có thể tăng chi phí so sánh, nhánh điều kiện và tải dữ liệu tại mỗi tầng |

Ta có thể nhìn cận số so sánh:

\[
C_{up}=O(\log_d n)
\]

\[
C_{down}=O(d\log_d n).
\]

Vì `\log_d n=\frac{\ln n}{\ln d}`, tăng d làm số tầng giảm theo 1/ln d, nhưng hệ số d của sift-down tăng. Do đó không có một giá trị d tốt nhất cho mọi workload.

### Một mô hình so sánh đơn giản

Nếu bỏ qua cache, nhánh điều kiện và chi phí đổi chỗ, ta có thể ước lượng:

- Insert: tỷ lệ với `\ln n/\ln d`.
- Extract-min: tỷ lệ với `d\ln n/\ln d`.

Trong mô hình này, d lớn có lợi rõ cho insert; extract-min có xu hướng thích d vừa phải vì số con cần quét tăng. Đây chỉ là mô hình đếm phép so sánh; nó không thay thế benchmark trên dữ liệu và phần cứng thật.

## 9. Chọn d theo workload

Hãy đếm tỷ lệ thao tác trong ứng dụng trước khi chọn d.

| Workload | Xu hướng lựa chọn | Lý do |
| --- | --- | --- |
| Nhiều insert, ít pop-min | Thử d lớn hơn 2 | Sift-up có ít tầng hơn |
| Nhiều decrease-key, thỉnh thoảng pop-min | Thử d=4 hoặc d lớn hơn | Decrease-key chỉ đi lên một cha mỗi tầng |
| Pop-min liên tục | Thử d=2 hoặc d vừa phải | Sift-down phải quét nhóm con ở mỗi tầng |
| Insert và pop-min cân bằng | Benchmark vài giá trị như 2, 3, 4, 8 | Cần cân bằng chiều cao và số con được quét |
| Heap nhỏ | d ít ảnh hưởng | Chi phí cố định và cache có thể lấn át khác biệt số tầng |

### Ví dụ: hàng đợi ưu tiên trong Dijkstra

Thuật toán Dijkstra với heap thường có hai thao tác đáng chú ý:

- `extract-min`: lấy đỉnh có khoảng cách tạm thời nhỏ nhất.
- `decrease-key`: cập nhật khoảng cách khi tìm được đường tốt hơn.

Trong Dijkstra, số lần giảm khóa phụ thuộc số cạnh được relax và có thể tới O(m), còn số lần lấy min tối đa O(n), với n là số đỉnh và m là số cạnh. Heap d-nhánh với d lớn hơn 2 có thể giảm chiều cao cho các thao tác đi lên; tuy nhiên, mỗi `extract-min` phải quét nhiều con. Giá trị d phù hợp phụ thuộc mật độ đồ thị, cách triển khai decrease-key và chi phí truy cập bộ nhớ.

Nếu dùng priority queue không hỗ trợ decrease-key trực tiếp mà chèn bản ghi mới mỗi lần cập nhật rồi bỏ qua bản ghi cũ khi pop, tỷ lệ thao tác thay đổi. Khi đó phải benchmark theo đúng cách cài đặt thực tế.

## 10. Cài đặt Python: d-ary min-heap

Lớp dưới đây hỗ trợ:

- Chọn d khi khởi tạo (mặc định 2).
- Xây heap bottom-up từ một iterable.
- `push`, `peek`, `pop_min`.
- `decrease_key` theo chỉ số hiện tại trong mảng.
- Kiểm tra bất biến min-heap.
- Đếm phép so sánh khóa để quan sát chi phí.

~~~python
class DaryMinHeap:
    def __init__(self, d=2, values=()):
        if not isinstance(d, int) or d < 2:
            raise ValueError("d phải >= 2")
        self.d = d
        self.data = list(values)
        self.comparisons = 0

        # Heapify bottom-up: bắt đầu từ nút trong cuối cùng.
        last_parent = (len(self.data) - 2) // self.d
        for index in range(last_parent, -1, -1):
            self._sift_down(index)

    def __len__(self):
        return len(self.data)

    def _less(self, a, b):
        self.comparisons += 1
        return a < b

    def peek(self):
        if not self.data:
            raise IndexError("peek từ heap rỗng")
        return self.data[0]

    def push(self, value):
        self.data.append(value)
        self._sift_up(len(self.data) - 1)

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // self.d
            if not self._less(self.data[index], self.data[parent]):
                break
            self.data[index], self.data[parent] = (
                self.data[parent],
                self.data[index],
            )
            index = parent

    def _sift_down(self, index):
        size = len(self.data)

        while True:
            first_child = self.d * index + 1
            if first_child >= size:
                return

            end_child = min(first_child + self.d, size)
            best_child = first_child

            # Tìm con nhỏ nhất trong nhóm con hiện có.
            for child in range(first_child + 1, end_child):
                if self._less(self.data[child], self.data[best_child]):
                    best_child = child

            # Chỉ đổi chỗ nếu con tốt nhất nhỏ hơn nút hiện tại.
            if not self._less(self.data[best_child], self.data[index]):
                return

            self.data[index], self.data[best_child] = (
                self.data[best_child],
                self.data[index],
            )
            index = best_child

    def pop_min(self):
        if not self.data:
            raise IndexError("pop_min từ heap rỗng")

        minimum = self.data[0]
        last = self.data.pop()

        if self.data:
            self.data[0] = last
            self._sift_down(0)

        return minimum

    def decrease_key(self, index, new_value):
        if not 0 <= index < len(self.data):
            raise IndexError("index nằm ngoài heap")
        if self._less(self.data[index], new_value):
            raise ValueError("new_value phải <= giá trị hiện tại")

        self.data[index] = new_value
        self._sift_up(index)

    def validate(self):
        for index in range(1, len(self.data)):
            parent = (index - 1) // self.d
            if self.data[index] < self.data[parent]:
                return False
        return True


heap = DaryMinHeap(d=3, values=[9, 4, 7, 1, 6, 2, 8])
assert heap.validate()
print(heap.peek())
# 1

ordered = []
while heap:
    ordered.append(heap.pop_min())

print(ordered)
# [1, 2, 4, 6, 7, 8, 9]
~~~

### Đọc các hàm chính

- `_sift_up` dùng cha `(index - 1) // d`; mỗi vòng so sánh một cặp khóa.
- `_sift_down` tính con đầu tiên `d * index + 1`, rồi giới hạn cuối nhóm con bằng kích thước mảng.
- `_sift_down` tìm con nhỏ nhất trước khi so sánh với nút hiện tại.
- `pop_min` thay gốc bằng phần tử cuối, sau đó chỉ cần sift-down.
- `validate` kiểm tra mỗi nút không nhỏ hơn cha của nó.

Bộ đếm `comparisons` tăng mỗi khi thuật toán gọi `_less`; nó đếm phép so sánh khóa trong heapify, sift-up, sift-down và kiểm tra tham số của decrease-key. Hàm `validate` dùng phép so sánh trực tiếp nên không cộng vào bộ đếm.

### Lưu ý về decrease-key và chỉ số

`decrease_key(index, value)` nhận **vị trí hiện tại** của phần tử trong mảng. Sau khi sift-up đổi chỗ, vị trí của phần tử thay đổi. Nếu ứng dụng cần giữ handle ổn định tới một phần tử (ví dụ Dijkstra), hãy lưu thêm bản đồ `item_id -> array_index` và cập nhật bản đồ trong mọi lần swap.

Mã minh họa dùng số có phép so sánh `<`; có thể mở rộng thành heap tổng quát bằng comparator. Nếu muốn max-heap, đảo chiều comparator hoặc bọc khóa sao cho phần tử ưu tiên lớn nhất được xem là nhỏ nhất theo comparator.

## 11. Theo dõi các chỉ số trong một heap 3-nhánh

Giả sử mảng level-order:

~~~text
Index:  0  1  2  3  4  5  6  7  8  9
Value:  2  5  4  8  9  7  6 11 10 12
~~~

Với d=3:

- Nút index 0 (giá trị 2) có con ở index 1, 2, 3 (giá trị 5, 4, 8).
- Nút index 1 (giá trị 5) có con ở index 4, 5, 6 (giá trị 9, 7, 6).
- Nút index 2 (giá trị 4) có con ở index 7, 8, 9 (giá trị 11, 10, 12).

Cha của index 8:

\[
\left\lfloor\frac{8-1}{3}\right\rfloor=2.
\]

Đúng là phần tử index 8 (10) có cha ở index 2 (4). Tất cả quan hệ cha–con đều thỏa min-heap.

### Chèn một phần tử

Với mảng có 10 phần tử, phần tử mới được thêm tại index 10. Cha của nó là:

\[
\left\lfloor\frac{10-1}{3}\right\rfloor=3.
\]

Nó được thêm làm con tiếp theo của nút index 3. Sau đó chỉ cần sift-up theo dãy cha:

\[
10 \rightarrow 3 \rightarrow 0
\]

(đây là các **chỉ số** trên đường lên, không phải giá trị khóa).

### Lấy phần tử nhỏ nhất

Sau khi thay gốc bằng phần tử cuối, sift-down phải xét nhóm con hiện tại. Với d=3, mỗi tầng có thể cần tối đa ba so sánh khóa để:

1. Tìm con nhỏ nhất trong tối đa ba con.
2. So sánh con đó với nút hiện tại.

Nếu nút nhỏ nhất trong nhóm không nhỏ hơn nút hiện tại, dừng ngay.

## 12. Tối ưu thực tế và giới hạn của mô hình Big-O

### Tính cục bộ bộ nhớ

Heap mảng lưu các con của cùng một nút ở các chỉ số liên tiếp. Khi d tăng, việc quét một nhóm con có thể tận dụng cache line và prefetch tốt hơn, tùy kích thước phần tử và nền tảng. Mặt khác, nếu nhóm con quá lớn, ta đọc và so sánh nhiều khóa hơn mức cần thiết.

### Phép so sánh không phải chi phí duy nhất

Hiệu năng còn phụ thuộc:

- Chi phí của comparator (ví dụ so sánh chuỗi hoặc tuple lớn).
- Số lần đổi chỗ và ghi mảng.
- Cache miss và độ trễ bộ nhớ.
- Branch prediction trong vòng lặp chọn con.
- Cách lưu handle/index khi cần decrease-key.
- Kích thước heap và phân bố dữ liệu thực tế.

Do đó, hãy đo các giá trị d đại diện như 2, 3, 4, 8 trên workload thật. Đếm phép so sánh giúp giải thích xu hướng, nhưng benchmark mới cho biết cấu hình nào nhanh hơn trong môi trường triển khai.

### Heap d-nhánh không thay thế mọi cấu trúc ưu tiên

- Nếu cần tìm nhanh một khóa bất kỳ, heap không phù hợp vì tìm kiếm tổng quát là O(n).
- Nếu cần lấy min và max cùng lúc với yêu cầu mạnh, cân nhắc min-max heap hoặc hai heap phối hợp.
- Nếu cần truy vấn theo khoảng hoặc tìm predecessor/successor tùy ý, cây tìm kiếm có thứ tự có thể phù hợp hơn.
- Nếu cần giảm khóa thường xuyên, phải có cách tìm đúng vị trí phần tử (handle hoặc index map).

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng công thức binary heap cho d>2 | Tính sai cha/con | Dùng `parent=(i-1)//d`, nhóm con `d*i+1..d*i+d` |
| Quên chỉ số cuối mảng | Đọc ngoài phạm vi khi nút có ít hơn d con | Giới hạn nhóm con bằng `min(first_child+d, n)` |
| Chọn con đầu tiên thay vì con tốt nhất | Có thể vi phạm heap-order | So sánh toàn bộ con hiện có để chọn min/max |
| Nghĩ heap là mảng đã sắp xếp | Tìm kiếm nhị phân không hợp lệ | Chỉ quan hệ cha–con được sắp theo heap-order |
| Cho rằng d lớn luôn nhanh hơn | Bỏ qua chi phí quét d con khi sift-down | Chọn d theo tỷ lệ thao tác và benchmark |
| Cho rằng build-heap là O(n log n) | Bỏ qua việc đa số nút gần lá | Phân tích tổng chiều cao các nút trong bottom-up heapify |
| Dùng index cũ sau sift-up | decrease-key tác động nhầm phần tử | Dùng index hiện tại hoặc duy trì map handle |
| Không xử lý heap rỗng | Truy cập index 0 không hợp lệ | Kiểm tra rỗng trước peek/pop |
| Nhầm min-heap và max-heap | Lấy sai phần tử ưu tiên | Chốt comparator và bất biến ngay từ đầu |
| Đếm d phép so sánh cho mọi tầng cuối | Ước lượng quá cao hoặc code đọc ngoài mảng | Chỉ xét số con thực sự tồn tại |

## 14. Bài tập tự kiểm tra

### Bài 1 — Công thức cha/con

Với d=4 và nút ở index 13 trong mảng 0-based, cha của nó ở index nào? Các con có chỉ số nào?

**Đáp án:** Cha là `(13−1)//4=3`. Các con có thể ở index `4×13+1..4×13+4`, tức **53, 54, 55, 56**.

### Bài 2 — Chỉ số 1-based

Với d=3, nút ở index 5 (1-based) có cha và các con ở đâu?

**Đáp án:** Cha là `floor((5−2)/3)+1=2`. Các con là `3(5−1)+2` đến `3(5−1)+4`, tức **14, 15, 16**.

### Bài 3 — Số con thực tế

Một heap 3-nhánh có n=8 phần tử. Nút index 2 có những con nào?

**Đáp án:** Các chỉ số lý thuyết là 7, 8, 9; chỉ index **7** nhỏ hơn n=8 nên nút chỉ có một con.

### Bài 4 — Chiều cao

Với cùng n, tăng d từ 2 lên 4 ảnh hưởng thế nào tới chiều cao?

**Đáp án:** Chiều cao giảm vì mỗi tầng có sức chứa tăng theo lũy thừa của d. Cả hai đều có chiều cao O(log n) nếu d là hằng số, nhưng cơ số log lớn hơn làm số tầng ít hơn.

### Bài 5 — So sánh trong sift-up

Một phần tử mới được chèn ở độ sâu 4. Tối đa cần bao nhiêu phép so sánh khóa trong sift-up?

**Đáp án:** Tối đa **4** phép so sánh với cha, một phép ở mỗi cạnh trên đường lên (không tính kiểm tra biên).

### Bài 6 — So sánh trong sift-down

Một nút có đủ d=5 con. Tối đa cần bao nhiêu phép so sánh để chọn con nhỏ nhất rồi so sánh với nút hiện tại?

**Đáp án:** 4 phép để tìm min trong 5 con, cộng 1 phép so sánh min đó với nút hiện tại, tổng **5**.

### Bài 7 — Độ phức tạp extract-min

Vì sao extract-min của d-ary heap có cận O(d log_d n)?

**Đáp án:** Nút thay thế đi xuống tối đa O(log_d n) tầng; mỗi tầng phải tìm con tốt nhất trong tối đa d con, tốn O(d) so sánh.

### Bài 8 — Workload insert-heavy

Một hệ thống chèn rất nhiều phần tử nhưng chỉ thỉnh thoảng pop-min. Vì sao có thể thử heap với d lớn hơn 2?

**Đáp án:** Insert chủ yếu sift-up và mỗi tầng chỉ so sánh với một cha. d lớn làm cây thấp hơn, giảm số tầng và số so sánh trên đường đi lên.

### Bài 9 — Workload pop-heavy

Một hệ thống liên tục lấy phần tử nhỏ nhất. Vì sao không nên tăng d quá lớn mà không benchmark?

**Đáp án:** Mỗi tầng sift-down phải quét nhiều con hơn để tìm min. Chiều cao giảm nhưng số so sánh mỗi tầng tăng; d quá lớn có thể làm extract-min chậm hơn.

### Bài 10 — Build-heap

Vì sao bottom-up heapify có O(n) thay vì O(n log_d n)?

**Đáp án:** Phần lớn nút nằm gần lá và chỉ có thể sift-down rất ít tầng. Chỉ số ít nút gần gốc cần đi sâu; tổng chi phí trên mọi nút là tuyến tính.

### Bài 11 — Tìm kiếm tùy ý

Heap có 1.000 phần tử. Muốn tìm một khóa bất kỳ không biết trước vị trí, có thể dùng binary search trên mảng heap không?

**Đáp án:** Không. Heap chỉ bảo đảm quan hệ giữa cha và con, không bảo đảm toàn bộ mảng tăng dần. Tìm tổng quát cần O(n) trong trường hợp xấu.

### Bài 12 — Handle khi decrease-key

Vì sao một ứng dụng giữ index của phần tử rồi gọi decrease-key có thể gặp lỗi sau một lần sift-up?

**Đáp án:** Sift-up đổi chỗ phần tử với cha, nên index cũ không còn thuộc về phần tử đó. Cần cập nhật bản đồ `item_id -> index` trong mỗi lần swap hoặc dùng handle ổn định.

---

**Ghi nhớ:** d-ary heap là complete tree có tối đa d con mỗi nút. Với mảng 0-based, cha là **(i−1)//d**, nhóm con là **d·i+1 đến d·i+d**. Chiều cao là O(log_d n). Sift-up chỉ so sánh với một cha mỗi tầng nên insert/decrease-key có O(log_d n) phép so sánh; sift-down phải chọn trong tối đa d con nên extract-min có O(d log_d n). Bottom-up heapify vẫn O(n). Chọn d theo tỷ lệ thao tác thực tế: d lớn thường có lợi cho đường đi lên, còn d vừa phải thường giảm số so sánh khi đi xuống. Benchmark và kiểm tra bất biến heap trước khi chốt cấu hình.
