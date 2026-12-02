# Duy trì giá trị nhỏ nhất hoặc lớn nhất cùng ngăn xếp

Một **ngăn xếp** (*stack*) hỗ trợ đưa phần tử lên đỉnh (**push**) và lấy phần tử trên đỉnh ra (**pop**) theo nguyên tắc **vào sau, ra trước** (*LIFO*). Nhưng nếu ứng dụng còn thường xuyên hỏi **“giá trị nhỏ nhất hoặc lớn nhất đang nằm trong stack là bao nhiêu?”**, cách duyệt toàn bộ phần tử ở mỗi lượt truy vấn sẽ trở nên tốn kém. Ta có thể duy trì thông tin cực trị **ngay khi push/pop**, để truy vấn nhỏ nhất/lớn nhất được thực hiện nhanh mà vẫn giữ nguyên thứ tự LIFO.

Bài học thuộc chương **Ngăn xếp** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta tìm hiểu cách thiết kế **Min Stack**, **Max Stack** và **Min–Max Stack**, chứng minh bất biến, xử lý phần tử trùng lặp, lựa chọn cách lưu thông tin phụ và phân tích thời gian/bộ nhớ. Những kỹ thuật này gắn với kiến thức mảng, mảng động, danh sách liên kết, queue, bảng băm, cây, heap và đồ thị: mỗi cấu trúc giải quyết một kiểu truy cập khác nhau, và cách chọn đúng phụ thuộc thao tác thực tế.

## 1. Đặc tả: stack có thêm truy vấn cực trị

Với stack chứa các giá trị có thể so sánh được, ta thường cần các thao tác:

| Thao tác | Ý nghĩa | Hành vi với stack rỗng |
| --- | --- | --- |
| **push(x)** | Đưa x lên đỉnh stack | Được phép; stack có một phần tử sau khi push lần đầu. |
| **pop()** | Lấy và loại bỏ phần tử mới được push gần đây nhất còn tồn tại | Phải có hợp đồng rõ ràng: ném lỗi hoặc trả kết quả tùy chọn. |
| **top()/peek()** | Xem phần tử trên đỉnh mà không xóa | Không có kết quả hợp lệ khi rỗng. |
| **get_min()** | Trả về giá trị nhỏ nhất trong các phần tử hiện còn ở stack | Không có cực tiểu khi rỗng. |
| **get_max()** | Trả về giá trị lớn nhất trong các phần tử hiện còn ở stack | Không có cực đại khi rỗng. |
| **size()/is_empty()** | Xem số phần tử hoặc kiểm tra rỗng | Luôn xác định được. |

Ví dụ với stack **[5, 2, 7, 2]**, ghi theo thứ tự **đáy → đỉnh**:

~~~text
              ĐỈNH
               │
              [2]        min = 2, max = 7
              [7]
              [2]
              [5]
              ───
              ĐÁY

pop() -> 2
Stack còn [5, 2, 7], min vẫn là 2.
pop() -> 7
Stack còn [5, 2], min = 2, max = 5.
pop() -> 2
Stack còn [5], min = max = 5.
~~~

**Điểm khó:** cực trị có thể thuộc về phần tử bị pop. Nếu chỉ giữ một biến **current_min** hoặc **current_max**, sau khi loại bỏ cực trị, ta chưa biết cực trị mới là gì nếu không có thông tin về **những phần tử bên dưới**.

## 2. Cách đơn giản: quét mỗi khi hỏi min/max

Nếu dùng mảng động để biểu diễn stack:

~~~python
items = [5, 2, 7, 2]  # Đáy -> đỉnh.

def get_min_by_scanning(items):
    if not items:
        raise IndexError("Stack rỗng")
    return min(items)
~~~

Phương án này dễ viết, không cần bộ nhớ phụ đáng kể cho thông tin min, nhưng mỗi lần **get_min** phải quét **n** phần tử, tốn **O(n)** thời gian. Tương tự cho **get_max**.

Giả sử có **n** lượt push, rồi **q** lượt hỏi min, không pop. Cách quét có thể tốn **O(qn)** cho các truy vấn, ngoài chi phí push. Nếu q và n đều lớn, đây là điểm nghẽn.

Ta cần một cấu trúc phụ nhớ được **cực trị của phần tiền tố stack sau từng lần push**. Khi pop, chỉ việc loại bỏ bản ghi tương ứng, nên luôn biết cực trị của các phần tử còn lại.

## 3. Ý tưởng chính: lưu cực trị của từng tiền tố

Giữ song song với stack dữ liệu một **stack cực tiểu**:

- **values[i]** là phần tử được push thứ **i + 1** còn trong stack.
- **mins[i]** là giá trị nhỏ nhất của **values[0..i]**.
- Tại mọi thời điểm, **len(values) = len(mins)**.

Ví dụ push lần lượt **5, 2, 7, 2, 6**:

~~~text
Chỉ mục i:     0    1    2    3    4
values:       [5]  [2]  [7]  [2]  [6]
mins:         [5]  [2]  [2]  [2]  [2]
maxs:         [5]  [5]  [7]  [7]  [7]
                                 ▲
                            đỉnh các stack
~~~

Tại đỉnh, **mins[-1]** luôn bằng min của toàn bộ stack hiện tại; **maxs[-1]** luôn bằng max. Khi pop, cả ba stack đồng thời bỏ đi một mục:

~~~text
Trước pop: values=[5,2,7,2,6]; mins=[5,2,2,2,2]; maxs=[5,5,7,7,7]
Sau pop:   values=[5,2,7,2];   mins=[5,2,2,2];   maxs=[5,5,7,7]
                                                      ▲
                                             cực trị vẫn đúng
~~~

Từ đó có công thức cập nhật:

\[
\mathrm{mins}_{i}=\min(\mathrm{mins}_{i-1},\mathrm{values}_{i}),\qquad
\mathrm{maxs}_{i}=\max(\mathrm{maxs}_{i-1},\mathrm{values}_{i})
\]

với **i > 0**; khi **i = 0**, cả min và max đều bằng phần tử duy nhất. Trong các công thức, **min/max** được hiểu theo **quan hệ thứ tự đã thống nhất** với kiểu dữ liệu, không nhất thiết chỉ áp dụng cho số.

Để hỗ trợ **chỉ get_min**, chỉ cần **values + mins**. Nếu hỗ trợ cả min lẫn max, thêm **maxs** hoặc lưu cả ba thông tin trong một bản ghi cho từng lần push.

## 4. Cài đặt Min–Max Stack đầy đủ bằng Python

Dưới đây là cách cài đặt dùng ba danh sách Python để biểu diễn ba stack song song. Tất cả thao tác với phần tử trên đỉnh đều rõ ràng và có thể kiểm tra bằng bất biến:

~~~python
class MinMaxStack:
    def __init__(self):
        self._values = []
        self._mins = []
        self._maxs = []

    def __len__(self):
        return len(self._values)

    def is_empty(self):
        return not self._values

    def push(self, value):
        if self._values:
            next_min = min(value, self._mins[-1])
            next_max = max(value, self._maxs[-1])
        else:
            next_min = next_max = value

        self._values.append(value)
        self._mins.append(next_min)
        self._maxs.append(next_max)

    def pop(self):
        if self.is_empty():
            raise IndexError("pop từ stack rỗng")

        self._mins.pop()
        self._maxs.pop()
        return self._values.pop()

    def top(self):
        if self.is_empty():
            raise IndexError("top của stack rỗng")
        return self._values[-1]

    def get_min(self):
        if self.is_empty():
            raise IndexError("min của stack rỗng")
        return self._mins[-1]

    def get_max(self):
        if self.is_empty():
            raise IndexError("max của stack rỗng")
        return self._maxs[-1]


stack = MinMaxStack()
for value in [5, 2, 7, 2, 6]:
    stack.push(value)

assert len(stack) == 5
assert stack.top() == 6
assert stack.get_min() == 2
assert stack.get_max() == 7

assert stack.pop() == 6
assert stack.get_min() == 2 and stack.get_max() == 7
assert stack.pop() == 2
assert stack.get_min() == 2 and stack.get_max() == 7
assert stack.pop() == 7
assert stack.get_min() == 2 and stack.get_max() == 5
assert stack.pop() == 2
assert stack.get_min() == stack.get_max() == 5
assert stack.pop() == 5
assert stack.is_empty()
~~~

**Vì sao pop không cần tính min/max lại?** Bởi bản ghi **mins[i-1]** chính là cực tiểu của phần còn lại sau khi bỏ phần tử ở chỉ mục i. Khi xóa mục cuối của **mins** và **maxs**, đỉnh mới chứa sẵn đáp án.

Trong ví dụ này, việc đồng bộ ba stack là trách nhiệm của **một lớp duy nhất**. Không nên cho người gọi trực tiếp sửa **_values** mà bỏ qua hai stack phụ; nếu ba cấu trúc không còn cùng độ dài, kết quả truy vấn có thể sai.

### Một biến thể: gộp thông tin vào từng bản ghi

Nếu muốn tránh quản lý ba danh sách riêng, có thể lưu mỗi phần tử dưới dạng **(value, min_so_far, max_so_far)**:

~~~python
class MinMaxStackWithRecords:
    def __init__(self):
        self._entries = []

    def push(self, value):
        if self._entries:
            _, previous_min, previous_max = self._entries[-1]
            self._entries.append((
                value,
                min(previous_min, value),
                max(previous_max, value),
            ))
        else:
            self._entries.append((value, value, value))

    def pop(self):
        if not self._entries:
            raise IndexError("Stack rỗng")
        return self._entries.pop()[0]

    def get_min(self):
        if not self._entries:
            raise IndexError("Stack rỗng")
        return self._entries[-1][1]

    def get_max(self):
        if not self._entries:
            raise IndexError("Stack rỗng")
        return self._entries[-1][2]
~~~

Hai thiết kế có **cùng bản chất**: lưu cực trị **tương ứng với trạng thái sau mỗi lần push**. Một bản ghi gộp giúp tránh lệch chiều dài giữa các stack; ba stack riêng dễ quan sát bất biến tiền tố khi học thuật toán.

## 5. Chứng minh bất biến đúng bằng quy nạp

Bất biến của Min–Max Stack:

> Sau mỗi thao tác hợp lệ, **values**, **mins**, **maxs** có cùng độ dài n. Với mọi **0 ≤ i < n**, **mins[i]** là phần tử nhỏ nhất trong **values[0..i]**, và **maxs[i]** là lớn nhất trong đoạn đó.

### Khởi tạo

Stack vừa tạo có n = 0. Các danh sách đều rỗng; bất biến đúng vì không có tiền tố nào phải xét.

### Push

Giả sử bất biến đúng trước khi push x:

- Nếu stack đang rỗng, phần tử duy nhất là x nên cực tiểu và cực đại đều là x.
- Nếu stack có n mục, min của **n + 1** mục là **min(min của n mục, x)**. Max được suy luận tương tự.
- Việc thêm đúng một bản ghi vào mỗi stack giữ **độ dài bằng nhau** và tạo đúng extrema cho tiền tố mới. Các tiền tố cũ không đổi.

Do đó bất biến tiếp tục đúng sau push.

### Pop

Giả sử stack có n > 0. Pop loại bỏ phần tử cuối **values[n-1]** và hai bản ghi cực trị **mins[n-1]**, **maxs[n-1]**. Tất cả tiền tố **[0..i]** với i < n - 1 không đổi, và các extrema tương ứng còn nguyên trong stack phụ. Với n = 1, cả ba cùng trở về rỗng.

Do đó bất biến vẫn đúng sau pop. Theo bất biến, khi stack không rỗng, đỉnh của **mins/maxs** chính là cực trị của tất cả phần tử hiện có.

**Điều kiện then chốt:** phần tử phải được đưa vào và lấy ra **chỉ ở đỉnh theo LIFO**. Nếu có API xóa tùy ý phần tử nằm giữa, những bản ghi cực trị phía trên có thể không còn đúng; khi đó cần thiết kế thuật toán cập nhật khác.

## 6. Dùng ví dụ để thấy vì sao phải giữ các extrema cũ

Chỉ lưu một biến **current_min** sẽ gặp khó khăn khi giá trị nhỏ nhất bị lấy đi:

~~~text
push(8): stack=[8],          current_min=8
push(3): stack=[8,3],        current_min=3
push(6): stack=[8,3,6],      current_min=3
pop() -> 6: stack=[8,3],     current_min=3 (vẫn đúng)
pop() -> 3: stack=[8],       current_min=? (phải nhớ 8)
~~~

Nếu từ đầu giữ lịch sử **mins=[8,3,3]**, sau hai lần pop còn **mins=[8]**; lấy ngay được 8 mà không phải duyệt.

Tương tự cho cực đại:

~~~text
push(4): max=4
push(9): max=9
push(2): max=9
pop() -> 2: max=9
pop() -> 9: max=4
~~~

**Thông tin phụ đi theo trạng thái stack.** Khi phần tử trên đỉnh rời khỏi stack, bản ghi về min/max tạo bởi lần push đó cũng phải rời khỏi stack.

## 7. Phần tử trùng lặp: trường hợp dễ làm sai

Giả sử ta chỉ lưu các giá trị **mới trở thành cực tiểu** trong một stack phụ, không lưu min tiền tố của mọi độ sâu:

~~~text
push(5)     min_stack=[5]
push(2)     min_stack=[5,2]
push(2)     nếu bỏ qua lần 2 trùng nhau, min_stack vẫn=[5,2]
pop() -> 2  nếu thấy pop đúng min và bỏ 2 khỏi min_stack,
            min_stack=[5] dù stack còn [5,2] -> SAI.
~~~

Có ba cách phổ biến để tránh:

1. **Lưu min tiền tố tại mọi độ sâu:** **mins[i] = min(values[0..i])**. Đây là cách ở mục 4, trùng lặp đã được xử lý tự nhiên.
2. **Ghi một bản ghi mỗi khi x ≤ min hiện tại:** kể cả khi x bằng min. Khi pop một x bằng min đỉnh, bỏ một bản ghi min.
3. **Lưu cặp (giá trị cực trị, số lần xuất hiện đang còn):** khi x bằng min, tăng bộ đếm; khi pop x bằng min, giảm bộ đếm và chỉ bỏ bản ghi nếu bộ đếm về 0.

Điều quan trọng là **phải phản ánh đủ số phần tử cùng bằng min/max còn sống**. Chỉ ghi một bản ghi cho giá trị nhỏ nhất rồi loại ngay khi gặp một pop trùng sẽ làm mất thông tin.

## 8. Biến thể gọn hơn: chỉ giữ các mốc cực tiểu

Nếu **get_min** là truy vấn duy nhất, việc lưu một min cho **mỗi** phần tử có thể dư thừa. Ta có thể duy trì:

- **values**: stack dữ liệu đầy đủ.
- **minima**: stack các **mốc cực tiểu giảm nghiêm ngặt**, mỗi mốc có bộ đếm số lần bằng cực tiểu đó đã được push và chưa pop.

~~~text
push lần lượt: 8, 5, 7, 5, 3, 3, 9

values: [8, 5, 7, 5, 3, 3, 9]
minima: [(8,1), (5,2), (3,2)]

7 và 9 không tạo mốc mới vì lớn hơn min hiện hành.
Hai lần xuất hiện của 5 và 3 được gom trong bộ đếm.
~~~

Lưu ý, các mốc trong **minima** đại diện **cực tiểu lịch sử đang còn hiệu lực**, không chỉ là tập giá trị phân biệt của toàn bộ stack. Phần tử 8 chỉ quay lại làm min khi tất cả các phần tử 5 và 3 nhỏ hơn nó đã được pop theo LIFO.

### Cài đặt Min Stack có đếm phần tử trùng

~~~python
class CompactMinStack:
    def __init__(self):
        self._values = []
        self._minima = []  # Mỗi mục [min_value, count].

    def push(self, value):
        if not self._minima or value < self._minima[-1][0]:
            self._minima.append([value, 1])
        elif value == self._minima[-1][0]:
            self._minima[-1][1] += 1

        self._values.append(value)

    def pop(self):
        if not self._values:
            raise IndexError("Stack rỗng")

        value = self._values.pop()
        if value == self._minima[-1][0]:
            self._minima[-1][1] -= 1
            if self._minima[-1][1] == 0:
                self._minima.pop()
        return value

    def get_min(self):
        if not self._values:
            raise IndexError("Stack rỗng")
        return self._minima[-1][0]


s = CompactMinStack()
for x in [8, 5, 7, 5, 3, 3, 9]:
    s.push(x)

assert s.get_min() == 3
assert s.pop() == 9 and s.get_min() == 3
assert s.pop() == 3 and s.get_min() == 3
assert s.pop() == 3 and s.get_min() == 5
assert s.pop() == 5 and s.get_min() == 5
assert s.pop() == 7 and s.get_min() == 5
assert s.pop() == 5 and s.get_min() == 8
assert s.pop() == 8
~~~

**Vì sao bộ đếm đúng?** Mỗi lần push tạo min mới hoặc bằng min hiện tại được ghi nhận. Khi pop một giá trị bằng min đang hoạt động, ta giảm đúng một lần xuất hiện; chỉ khi toàn bộ bản ghi của min đó biến mất mới quay về mốc trước.

**Giới hạn bộ nhớ:** ít dữ liệu ghi mốc thì stack phụ nhỏ hơn, nhưng trong trường hợp push một dãy **giảm nghiêm ngặt**, mỗi giá trị đều tạo min mới, nên **minima** vẫn có n bản ghi. Do đó bộ nhớ phụ trường hợp xấu vẫn **O(n)**. Đối với Max Stack, đổi điều kiện **value < current_min** thành **value > current_max** và dùng mốc cực đại tăng nghiêm ngặt.

**Giới hạn so sánh:** mẫu này giả định quan hệ **<**, **==** là nhất quán, có thứ tự toàn phần phù hợp và giá trị không tự biến đổi theo thời gian. Nếu dùng đối tượng tùy biến, bộ so sánh hoặc quy tắc bằng nhau bất nhất có thể phá dữ liệu mốc.

## 9. Chọn giữa ba chiến lược lưu cực trị

| Chiến lược | Dữ liệu phụ | Push / pop / get_min | Bộ nhớ phụ trường hợp xấu | Phù hợp khi |
| --- | --- | --- | --- | --- |
| **Min tiền tố song song** | Một min cho từng phần tử | O(1) mỗi thao tác theo mô hình stack, push/pop phân bổ nếu mảng động | O(n) | Ưu tiên đơn giản, dễ chứng minh và kiểm thử. |
| **Bản ghi (value,min,max)** | Lưu cực trị cùng từng mục | O(1) mỗi thao tác theo giả định trên | O(n) | Muốn hỗ trợ min + max đồng thời và tránh lệch stack phụ. |
| **Stack các mốc với bộ đếm** | Chỉ ghi min mới hoặc bằng min hiện hành | O(1) mỗi thao tác theo giả định trên | O(n), thường ít mốc hơn trong một số phân bố | Có nhiều phần tử lớn hơn min hoặc nhiều cực trị trùng. |
| **Quét dữ liệu khi hỏi** | Không cần lịch sử min | Push/pop O(1) phân bổ; mỗi get_min O(n) | O(1) | Stack nhỏ hoặc rất hiếm khi hỏi cực trị. |

Con số O(1) của các thao tác dùng cấu trúc dựa trên mảng động thường hiểu là **O(1) phân bổ** đối với push/pop khi có mở rộng/thu hẹp bộ đệm; một lần tăng dung lượng riêng lẻ có thể mất O(n). Nếu cài stack bằng danh sách liên kết và đã giữ con trỏ đầu, thao tác thêm/xóa đỉnh thường O(1) trong mô hình RAM, đổi lại có chi phí nút/tham chiếu.

Nếu **get_min** và **get_max** đều phổ biến, hai stack mốc (minima và maxima) cũng là một lựa chọn, nhưng cần duy trì cả hai theo mỗi push/pop. Không thể chỉ lấy min của các mốc max hoặc ngược lại để suy ra cực trị còn lại.

## 10. Phân tích chi phí theo chuỗi thao tác

Đặt **n** là số phần tử đang có, **m** là số push/pop được thực hiện, **q** là số truy vấn min/max.

### Không duy trì lịch sử

Nếu mỗi truy vấn quét n phần tử, tổng chi phí có thể là:

\[
T = O(m) + \sum_{j=1}^{q}O(n_j),
\]

trong đó **nᵢ** là số phần tử đang tồn tại ở lượt truy vấn thứ i. Nếu stack thường có kích thước gần N, phần truy vấn có thể là **O(qN)**.

### Duy trì min/max đồng thời

Mỗi lần push chỉ so sánh số lần hằng số với đỉnh của stack phụ; mỗi pop loại một mục tương ứng; get_min/get_max đọc đỉnh:

\[
T_{\text{min-max}}=O(m+q)
\]

theo mô hình mỗi phép so sánh và cập nhật đỉnh có chi phí O(1), với tính chất **phân bổ** nếu dùng mảng động cho các stack.

**Bộ nhớ:** n phần tử dữ liệu và tối đa O(n) bản ghi cực trị. Một thiết kế giữ ba danh sách có khoảng **3n tham chiếu/phần tử cấp container** trong mô hình đơn giản, nhưng số byte thật còn phụ thuộc biểu diễn object, bộ đệm dự phòng, tuple/list và runtime. Nếu **mins/maxs** giữ tham chiếu tới những đối tượng vốn đã nằm trong **values**, thường không sao chép toàn bộ payload; vẫn có overhead cho các tham chiếu và bản ghi.

### Tối ưu theo yêu cầu độ trễ

Với hệ thống cần độ trễ từng thao tác thấp, cần phân biệt **cực trị O(1)** với **append của mảng động O(1) phân bổ**. Lần cấp phát lại buffer có thể tốn O(n). Có thể cấp trước dung lượng, dùng cấu trúc nút hoặc cơ chế lưu trữ khác nếu yêu cầu hạn chế độ trễ đỉnh. Đổi lại, danh sách liên kết có thể phát sinh cấp phát từng nút và kém cục bộ bộ nhớ hơn.

## 11. Vì sao heap không tự thay thế được Min Stack?

**Min-heap** hỗ trợ xem phần tử nhỏ nhất O(1), thêm và lấy cực tiểu O(log n), nhưng **pop của stack** phải lấy **phần tử được đưa vào gần đây nhất**, không phải phần tử nhỏ nhất. Nếu chỉ dùng min-heap, ta sẽ thay đổi ngữ nghĩa LIFO.

Ví dụ:

~~~text
Lần lượt push: 5, 1, 8

Stack phải pop() -> 8.
Min-heap lấy min -> 1.
~~~

Có thể duy trì đồng thời một stack và một heap để hỗ trợ nhiều loại thao tác hơn, nhưng khi pop theo LIFO phải xóa đúng mục đó khỏi heap. Việc xóa tùy ý trong heap thường cần **chỉ mục phụ**, đánh dấu xóa lười hoặc cấu trúc khác; hệ thống phức tạp hơn và có chi phí bảo trì.

Tương tự, **cây tìm kiếm cân bằng** hỗ trợ min/max và xóa theo khóa trong O(log n), nhưng Min–Max Stack chỉ cần thao tác ở **đỉnh**, cho phép ta khai thác lịch sử tiền tố để get_min/get_max O(1).

Vì vậy cấu trúc phù hợp phụ thuộc **hợp đồng thao tác**, không chỉ số liệu get_min riêng lẻ.

## 12. Ứng dụng: tính min trong hàng đợi bằng hai Min Stack

Một **queue FIFO** khác stack ở thứ tự lấy phần tử. Tuy nhiên có thể tạo queue bằng **hai stack**, mỗi stack có lịch sử min:

- **in_stack** nhận các phần tử mới bằng push.
- **out_stack** chứa phần tử cũ nhất trên đỉnh để dequeue.
- Nếu **out_stack** rỗng khi cần dequeue, chuyển toàn bộ phần tử từ in_stack sang out_stack bằng các lượt pop/push. Đảo thứ tự một lần làm phần tử đến trước nằm trên đỉnh out_stack.
- Min của queue là **min(min của in_stack, min của out_stack)** khi cả hai không rỗng; nếu một phía rỗng, lấy min từ phía còn lại.

~~~text
enqueue(4), enqueue(2), enqueue(7):
in_stack:  [4, 2, 7]   (đáy -> đỉnh)
out_stack: []
queue:     4, 2, 7

Khi dequeue, chuyển:
in_stack:  []
out_stack: [7, 2, 4]   (đỉnh = 4)

dequeue() -> 4
out_stack: [7, 2]
queue:     2, 7
get_min() -> 2
~~~

Ví dụ cài đặt sử dụng **MinMaxStack** ở mục 4 nhưng chỉ cần phương thức **get_min**:

~~~python
class MinQueue:
    def __init__(self):
        self._incoming = MinMaxStack()
        self._outgoing = MinMaxStack()

    def enqueue(self, value):
        self._incoming.push(value)

    def _transfer_if_needed(self):
        if self._outgoing.is_empty():
            while not self._incoming.is_empty():
                self._outgoing.push(self._incoming.pop())

    def dequeue(self):
        self._transfer_if_needed()
        if self._outgoing.is_empty():
            raise IndexError("Queue rỗng")
        return self._outgoing.pop()

    def get_min(self):
        if self._incoming.is_empty():
            return self._outgoing.get_min()
        if self._outgoing.is_empty():
            return self._incoming.get_min()
        return min(self._incoming.get_min(), self._outgoing.get_min())


queue = MinQueue()
queue.enqueue(4)
queue.enqueue(2)
queue.enqueue(7)
assert queue.get_min() == 2
assert queue.dequeue() == 4
assert queue.get_min() == 2
queue.enqueue(1)
assert queue.get_min() == 1
assert queue.dequeue() == 2
assert queue.dequeue() == 7
assert queue.get_min() == 1
assert queue.dequeue() == 1
~~~

**Chi phí:** một phần tử đi vào incoming đúng một lần, được chuyển sang outgoing tối đa một lần rồi lấy ra. Vì vậy **enqueue/dequeue O(1) phân bổ**, dù một lượt chuyển riêng có thể O(n); **get_min O(1)** nếu các min của hai stack có thể đọc ở đỉnh. Bộ nhớ tổng **O(n)** cho n phần tử còn trong queue cùng thông tin cực trị.

Đây là ví dụ về **thiết kế cấu trúc phức hợp từ những bất biến nhỏ hơn**: mỗi stack duy trì min của chính nó, queue chỉ tổng hợp min của hai nhóm phần tử.

## 13. Khi nào không nên dùng Min Stack?

| Nhu cầu thực tế | Cấu trúc nên cân nhắc | Lý do |
| --- | --- | --- |
| Chỉ **push/pop ở đỉnh**, hỏi min/max liên tục | Min–Max Stack | Phù hợp LIFO, min/max O(1) theo giả định trên. |
| **Xóa một phần tử bất kỳ** khỏi tập, hỏi min/max | Cây cân bằng, heap có chỉ mục phụ hoặc multiset | Không còn tuân theo LIFO; lịch sử min tiền tố không đủ. |
| **Lấy min rồi xóa chính min** | Min-heap | Thao tác chính dựa trên thứ tự ưu tiên, không phải thời điểm thêm. |
| **Hỏi min trong cửa sổ trượt** và bỏ phần tử cũ nhất | Monotonic deque hoặc queue hai Min Stack | Cửa sổ bỏ đầu theo FIFO, không phải pop LIFO. |
| Chỉ hỏi min một hai lần trên stack nhỏ | Quét trực tiếp | Đỡ metadata/công bảo trì, tùy kích thước tải thực tế. |
| Muốn truy vấn min/max trên nhiều phiên bản bất biến của stack | Persistent stack có gắn min/max mỗi nút | Mỗi phiên bản có thể chia sẻ đuôi bất biến, truy vấn ở đỉnh. |

**Monotonic stack** là một cấu trúc khác dù tên gần giống. Monotonic stack thường **loại bỏ các phần tử không còn hữu ích** theo một quan hệ để tìm phần tử lớn hơn/nhỏ hơn gần nhất hoặc xử lý dãy. **Min Stack** ở đây phải **giữ nguyên mọi phần tử** vì pop vẫn phải trả lại đúng dữ liệu theo LIFO. Nếu lấy phần tử không phải min ra khỏi stack chỉ để tiết kiệm bộ nhớ, ta đã thay đổi đặc tả.

## 14. Một biến thể: stack bất biến có gắn cực trị ở mỗi nút

Khi cần nhiều phiên bản cùng tồn tại, có thể lưu mỗi nút bất biến gồm **value**, **min_so_far**, **max_so_far** và **next**. Push tạo **nút mới trỏ vào head cũ**; pop trả về **head.next** như một phiên bản stack mới, không sửa nút cũ.

~~~text
Phiên bản S1:  head ─► [5|min=5|max=5] ─► null

Phiên bản S2:  head ─► [2|min=2|max=5] ─┐
                                        ▼
                              [5|min=5|max=5] ─► null

Phiên bản S3:  head ─► [7|min=2|max=7] ─┐
                                        ▼
                              [2|min=2|max=5] ─► [5|min=5|max=5] ─► null
~~~

Các phiên bản chia sẻ các nút đuôi. Đây là một dạng **persistent stack**, phù hợp khi thuật toán cần giữ snapshot hoặc nhánh lịch sử mà không sao chép toàn bộ stack.

~~~python
from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class StackNode:
    value: int
    min_so_far: int
    max_so_far: int
    next: Optional["StackNode"] = None


def push_version(head, value):
    if head is None:
        return StackNode(value, value, value)
    return StackNode(
        value,
        min(value, head.min_so_far),
        max(value, head.max_so_far),
        head,
    )


s0 = None
s1 = push_version(s0, 5)
s2 = push_version(s1, 2)
s3 = push_version(s2, 7)

assert s1.min_so_far == 5
assert s2.min_so_far == 2
assert s3.min_so_far == 2 and s3.max_so_far == 7
assert s3.next is s2
assert s2.next is s1
~~~

**Chi phí:** mỗi lần push tạo một nút mới O(1), pop lấy head.next O(1), xem min/max ở head O(1). Tổng bộ nhớ cho một đường lịch sử gồm n lần push là O(n); nhiều phiên bản có thể chia sẻ các đoạn bất biến, nên không nhất thiết sao chép toàn bộ khi tạo phiên bản mới. Muốn đảm bảo tính bất biến từ đầu đến cuối, **payload cũng cần bất biến hoặc chính sách sao chép phù hợp**, vì một đối tượng được tham chiếu từ nhiều phiên bản vẫn có thể bị sửa.

## 15. Những bẫy về miền giá trị và quy tắc so sánh

Một thuật toán min/max đúng về mặt con trỏ vẫn có thể sai nếu **định nghĩa “nhỏ nhất/lớn nhất” không rõ ràng**.

### Số âm, số 0 và giá trị trùng

Các giá trị này không đòi hỏi xử lý đặc biệt nếu toán tử so sánh có thứ tự toàn phần:

~~~python
s = MinMaxStack()
for x in [0, -3, -3, 10, 0]:
    s.push(x)

assert s.get_min() == -3
assert s.get_max() == 10
assert s.pop() == 0
assert s.pop() == 10
assert s.get_min() == -3
assert s.get_max() == 0
~~~

Không nên khởi tạo min bằng **0** hoặc max bằng **0** như một giá trị canh gác cố định: nếu tất cả số đều dương hoặc đều âm, kết quả có thể sai. Trên stack rỗng, nên **báo không có cực trị** thay vì trả một con số được đoán là đủ lớn/nhỏ.

### NaN và giá trị không so sánh được

Với số thực IEEE 754, **NaN** không tuân theo quy tắc so sánh thông thường: **NaN < x** và **NaN > x** đều sai, thậm chí **NaN == NaN** cũng sai. Nếu cho phép NaN, các kết quả min/max có thể phụ thuộc hành vi của API và thứ tự đối số.

Nên định nghĩa rõ một trong các chính sách: **từ chối NaN**, bỏ qua NaN theo quy tắc riêng, hoặc định nghĩa một **thứ tự tổng quát** có vị trí cụ thể cho NaN. Với các đối tượng không so sánh được, Python có thể ném **TypeError**; không thể mặc định Min Stack hỗ trợ mọi kiểu dữ liệu.

### Giá trị mutable và khóa xếp thứ tự

Giả sử một đối tượng có **priority** và chương trình thay đổi priority sau khi push. Nếu min được duy trì theo priority cũ, các bản ghi min lưu từ lúc push không còn bảo đảm đúng.

Có thể chọn cách lưu **khóa ưu tiên bất biến/snapshot** trong từng bản ghi, hoặc cấm chỉnh sửa trường ảnh hưởng so sánh khi đối tượng đang trong stack. Nếu cần cập nhật priority tùy ý, có thể phải dùng cấu trúc hỗ trợ cập nhật khóa như heap có chỉ mục, tùy đặc tả.

### Chi phí phép so sánh

Kết luận **O(1) cho mỗi lần push/get_min** giả định phép so sánh giá trị có chi phí O(1). Nếu một lần so sánh phải duyệt chuỗi dài L hoặc tính khóa đắt, chi phí push có thể là O(L) hoặc cao hơn. Với đối tượng lớn, nên cân nhắc **tính và lưu khóa so sánh một lần** khi push, miễn là khóa đó không thay đổi.

## 16. Dọn bộ nhớ, stack rỗng và tính nhất quán

Min–Max Stack có thể được cài bằng mảng động hoặc danh sách liên kết. Hai phương án đều phải giữ **bất biến tham chiếu**:

- Nếu **values** có n mục thì **mins/maxs** trong thiết kế song song cũng có n mục.
- Khi **pop**, xóa bản ghi tương ứng khỏi cả stack dữ liệu và thông tin phụ; không để một stack phụ tiếp tục giữ đối tượng đã không còn thuộc stack.
- Nếu dùng **buffer tự quản lý có capacity > size**, ô ngoài phạm vi logic không nên giữ tham chiếu đến phần tử đã loại bỏ. Với Python list thông thường, phương thức **list.pop** đã xử lý phần tử trong container; không cần và không thể truy cập trực tiếp “ô dự phòng” ở cấp Python list.
- Khi **clear**, phải làm rỗng cả stack dữ liệu và tất cả stack phụ; chỉ đặt **size = 0** trong lớp tự quản lý mà để các tham chiếu nằm trong buffer có thể khiến đối tượng bị giữ lại không cần thiết.

Phần tử **None** có thể là dữ liệu hợp lệ của một stack nếu API cho phép, nhưng **min(None, 3)** không xác định với phép so sánh mặc định trong Python 3. Cần lựa chọn miền dữ liệu và bộ so sánh phù hợp. Không sử dụng **None** vừa làm một phần tử hợp lệ vừa làm dấu “không có phần tử” trong kết quả **pop** mà không có cách phân biệt.

### Khi có lỗi giữa quá trình cập nhật

Ở ví dụ **MinMaxStack**, các phép **min/max** được thực hiện **trước** khi thêm vào các stack, nên lỗi do giá trị không thể so sánh thường xảy ra trước khi thay đổi trạng thái. Tuy nhiên, trong môi trường có lỗi cấp phát bộ nhớ hay các ngoại lệ khác, ba thao tác append riêng biệt không tự tạo một giao dịch nguyên tử. Một cách gộp thông tin thành **một bản ghi (value,min,max)** giúp dễ giữ nhất quán hơn; với hệ thống yêu cầu bảo đảm ngoại lệ chặt chẽ, cần thiết kế rollback/transaction theo khả năng của ngôn ngữ.

Nếu nhiều luồng cùng push/pop/get_min trên một Min–Max Stack mutable, một luồng có thể quan sát trạng thái cập nhật dở của các stack phụ. Thao tác chỉ an toàn đồng thời khi có **cơ chế đồng bộ phù hợp** hoặc cài đặt đã cung cấp bảo đảm tương ứng.

## 17. Kiểm tra tính đúng đắn bằng chuỗi thao tác

Để kiểm thử Min–Max Stack, so sánh với một **mô hình tham chiếu đơn giản** chỉ dùng Python list. Việc quét min/max trong bộ kiểm thử chấp nhận O(n), vì mục đích là kiểm tra kết quả của cài đặt được tối ưu.

~~~python
def check_stack_with_reference(operations):
    reference = []
    actual = MinMaxStack()

    for operation in operations:
        if operation[0] == "push":
            value = operation[1]
            reference.append(value)
            actual.push(value)
        elif operation[0] == "pop":
            if reference:
                assert actual.pop() == reference.pop()
        else:
            raise ValueError("Thao tác không hợp lệ")

        assert len(actual) == len(reference)
        assert actual.is_empty() == (not reference)
        if reference:
            assert actual.top() == reference[-1]
            assert actual.get_min() == min(reference)
            assert actual.get_max() == max(reference)


check_stack_with_reference([
    ("push", 4),
    ("push", 1),
    ("push", 1),
    ("push", 8),
    ("pop",),
    ("pop",),
    ("push", -2),
    ("pop",),
    ("pop",),
    ("pop",),
    ("push", 0),
])
~~~

Những chuỗi cần thử thêm:

1. **Rỗng → push một giá trị → pop → rỗng:** get_min/get_max phải báo lỗi khi rỗng.
2. **Nhiều giá trị bằng nhau:** push 2, 2, 2 rồi pop lần lượt; min còn là 2 cho đến pop cuối.
3. **Tăng nghiêm ngặt:** push 1, 2, 3, 4; min luôn là 1 và max giảm dần khi pop.
4. **Giảm nghiêm ngặt:** push 4, 3, 2, 1; min tăng trở lại sau mỗi pop, max luôn là 4 khi còn dữ liệu.
5. **Âm, dương, 0 xen kẽ:** kiểm tra cả hai cực trị.
6. **Chuỗi dài trộn push và pop:** so sánh thường xuyên với mô hình tham chiếu sau mỗi bước.

### Thuộc tính hữu ích

Với mỗi trạng thái không rỗng, các kết quả phải thỏa:

\[
\mathrm{getMin}(S)\le x\le\mathrm{getMax}(S)
\quad\text{với mọi phần tử }x\in S.
\]

Khi chỉ **push(x)**, min mới không thể lớn hơn min cũ, và max mới không thể nhỏ hơn max cũ. Khi **pop**, min có thể giữ nguyên hoặc **tăng**, còn max có thể giữ nguyên hoặc **giảm**. Những tính chất này giúp phát hiện sớm lỗi cập nhật extrema.

## 18. Lỗi điển hình và cách tránh

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| get_min phải duyệt toàn bộ stack | Chỉ giữ dữ liệu, không giữ lịch sử | Dùng stack min tiền tố hoặc stack mốc. |
| Sau pop cực tiểu, min không cập nhật | Chỉ giữ một biến current_min | Lưu cực trị của trạng thái trước đó. |
| Pop một trong hai giá trị nhỏ nhất làm min nhảy sai | Bỏ qua bản sao cực trị trùng khi ghi lịch sử | Lưu min tiền tố đầy đủ, hoặc đếm số lần trùng. |
| Các stack có độ dài khác nhau | Một thao tác push/pop chỉ cập nhật values | Gom cập nhật vào một lớp, kiểm tra bất biến hoặc lưu bản ghi chung. |
| get_min trên stack rỗng trả giá trị giả | Không định nghĩa underflow | Dùng lỗi rõ ràng hoặc kiểu kết quả tùy chọn. |
| Dùng 0 làm giá trị min ban đầu | Giả định sai về miền số | Lấy phần tử được push đầu tiên làm min/max. |
| Dùng min mặc định trên NaN/đối tượng không so sánh được | Không có thứ tự phù hợp | Xác định miền dữ liệu và quy tắc so sánh. |
| Thay đổi khóa so sánh sau push | Lịch sử min/max giữ thông tin cũ | Lưu snapshot khóa bất biến hoặc dùng cấu trúc hỗ trợ update. |
| Tưởng min-heap tương đương Min Stack | Nhầm LIFO với ưu tiên | Chọn theo ngữ nghĩa pop. |
| Tưởng stack phụ làm push tệ hơn O(1) vì có hai lần append | Nhầm số thao tác hằng số với bậc tăng | O(1) phân bổ với mảng động; xem thêm các lần mở rộng bộ đệm. |
| Xóa dữ liệu nhưng stack phụ còn giữ tham chiếu | Không dọn đồng bộ | Loại bản ghi metadata khi pop/clear. |

## 19. Quy trình thiết kế Min/Max Stack cho bài toán mới

Khi đề bài yêu cầu một ngăn xếp có truy vấn cực trị:

1. **Chốt hợp đồng:** có chỉ push/pop ở đỉnh không? Cần min, max hay cả hai? Có cần trả vị trí/phần tử hay chỉ giá trị cực trị?
2. **Xác định miền giá trị:** số nguyên, số thực có NaN, chuỗi, đối tượng theo priority? Phép so sánh có nhất quán và chi phí bao nhiêu?
3. **Chọn biểu diễn:** mảng động, danh sách liên kết hoặc stack bất biến; có thể tích hợp extrema vào từng bản ghi.
4. **Viết bất biến:** mỗi trạng thái có đúng min/max của mọi phần tử còn lại; nếu dùng stack song song, độ dài của chúng phải đồng bộ.
5. **Thiết kế push trước:** tính cực trị mới từ **cực trị cũ và phần tử mới**, rồi lưu bản ghi.
6. **Thiết kế pop:** loại phần tử mới nhất cùng thông tin cực trị gắn với trạng thái đó; xử lý underflow rõ ràng.
7. **Kiểm thử trùng lặp và ranh giới:** giá trị min xuất hiện nhiều lần, stack trở lại rỗng, lần push tiếp theo, dãy tăng và dãy giảm.
8. **Đánh giá chi phí toàn bộ:** push/pop, số lần truy vấn, bộ nhớ của metadata, chính sách tăng dung lượng và yêu cầu độ trễ.

### Câu hỏi tự kiểm tra

1. Sau các thao tác **push(6), push(2), push(5), push(2), pop(), pop()**, get_min và get_max phải là bao nhiêu? Vì sao?
2. Vì sao một biến **current_min** không đủ để đảm bảo get_min O(1) sau mọi lượt pop?
3. Phát biểu và chứng minh bất biến của **mins[i]** trong cài đặt stack song song.
4. Nếu chỉ lưu min mới nhỏ hơn nghiêm ngặt min cũ, lỗi nào xuất hiện khi push các giá trị trùng? Cách khắc phục?
5. Với dãy push giảm nghiêm ngặt 100.000 phần tử, stack mốc min có tiết kiệm được O(n) bộ nhớ phụ trong trường hợp xấu không?
6. Vì sao dùng min-heap để trả phần tử nhỏ nhất không thể thay thế **pop theo LIFO**?
7. Trong queue dùng hai Min Stack, vì sao chuyển toàn bộ phần tử từ incoming sang outgoing vẫn cho **dequeue O(1) phân bổ**?
8. Nếu một giá trị object thay đổi trường priority khi đang ở stack, bản ghi min đã tính trước có còn đáng tin cậy không?
9. Một Min–Max Stack dựa trên mảng động có thể có **get_min O(1)** nhưng **một lần push O(n)** không? Giải thích.
10. Khi nào nên chọn quét trực tiếp thay vì duy trì lịch sử min/max?

**Ghi nhớ:** cực trị có thể được cập nhật từ **cực trị trước đó và phần tử vừa push**; khi pop, khôi phục extrema của trạng thái trước bằng thông tin đã lưu. Duy trì **min/max của mỗi tiền tố** hoặc **các mốc cực trị có xử lý trùng lặp** giúp Min–Max Stack thực hiện **get_min/get_max O(1)**, trong khi push/pop vẫn O(1) theo mô hình stack (thường là **O(1) phân bổ** nếu dùng mảng động). Phải giữ đúng LIFO, bất biến giữa dữ liệu và thông tin phụ, và xác định rõ miền giá trị để nhận được kết quả chính xác.
