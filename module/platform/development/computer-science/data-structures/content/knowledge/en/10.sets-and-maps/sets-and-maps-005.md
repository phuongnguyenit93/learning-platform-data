# Đa tập hợp và lưu số lần xuất hiện

Giả sử một giỏ hàng chứa **ba quả táo và hai quả cam**. Nếu dùng tập hợp (*set*) thông thường, ta chỉ biết giỏ có hai loại hàng: **{táo, cam}**. Nhưng khi tính tiền, kiểm kho hay đối chiếu đơn hàng, thông tin **táo xuất hiện ba lần, cam xuất hiện hai lần** mới là điều quan trọng. Cấu trúc dữ liệu biểu diễn chính xác tình huống này là **đa tập hợp** (*multiset*, còn gọi là *bag*).

Đa tập hợp lưu **số lần xuất hiện của mỗi giá trị**, chứ không coi các bản sao giống nhau là những khóa riêng biệt. Một cách cài đặt tự nhiên là dùng **ánh xạ từ phần tử đến số đếm** (*frequency map*). Tư duy quản lý số đếm giúp giải bài toán so sánh các dãy không xét thứ tự, tìm hoán vị chuỗi, phân tích nhật ký, đếm trạng thái cửa sổ trượt, quản lý tồn kho và biểu diễn cạnh song song của đồ thị.

Bài thuộc chương **Tập hợp và ánh xạ** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta học đặc tả, bất biến, phép toán, cài đặt và chi phí thời gian/bộ nhớ của multiset, đồng thời phân biệt nó với mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị để chọn đúng cấu trúc cho từng thao tác.

## 1. Set, list, map và multiset khác nhau ở đâu?

Xét dãy đầu vào:

~~~text
Input:       [A, B, A, C, A, B]

List:        [A, B, A, C, A, B]
             Giữ thứ tự và mọi lần xuất hiện.

Set:         {A, B, C}
             Chỉ giữ các giá trị phân biệt.

Frequency map:
             A -> 3
             B -> 2
             C -> 1

Multiset:    {A×3, B×2, C×1}
             Chỉ quan tâm số bản sao, không quan tâm thứ tự.
~~~

| Cấu trúc | Cho phép trùng lặp? | Giữ thứ tự xuất hiện? | Phục vụ truy vấn chính |
| --- | --- | --- | --- |
| **Mảng / danh sách** | Có | Có | Phần tử tại vị trí, chuỗi thao tác theo vị trí |
| **Set** | Không lưu bội số | Tùy API; không thuộc ngữ nghĩa tập hợp toán học | Một giá trị có tồn tại hay không |
| **Map** | Khóa duy nhất | Tùy loại map | Giá trị gắn với một khóa |
| **Multiset** | Có, thông qua số đếm | Không | Giá trị xuất hiện bao nhiêu lần |

**Map là cách biểu diễn; multiset là kiểu dữ liệu trừu tượng.** Nếu biểu diễn bằng map, khóa là mỗi giá trị phân biệt, còn giá trị của map là số nguyên dương ghi bội số. Một map giá sản phẩm (mã hàng → giá tiền) không phải multiset, vì giá tiền không phải số lần xuất hiện.

Multiset cũng không nhất thiết là **list đã sắp xếp**. List đã sắp xếp vẫn giữ từng bản sao tại một vị trí; map số đếm có thể gộp một triệu bản sao A vào đúng một mục **A → 1.000.000**.

## 2. Đặc tả toán học: hàm bội số

Cho miền giá trị \(U\), đa tập hợp \(M\) được mô tả bằng hàm:

\[
c_M: U\to\mathbb{N}_0,\qquad
c_M(x)=\text{số lần xuất hiện của }x,\qquad
\mathbb{N}_0=\{0,1,2,\ldots\}.
\]

Một multiset hữu hạn chỉ có hữu hạn giá trị có số đếm dương. Ví dụ:

\[
M=\{a,a,a,b,c,c\},\quad
c_M(a)=3,\ c_M(b)=1,\ c_M(c)=2,\ c_M(z)=0.
\]

Ba đại lượng cần phân biệt:

- **Tập đỡ (support):** \(\operatorname{supp}(M)=\{x:c_M(x)>0\}\), tức set chứa mọi giá trị phân biệt.
- **Tổng kích thước có tính trùng lặp:** \(|M|=\sum_x c_M(x)\).
- **Số giá trị phân biệt:** \(d=|\operatorname{supp}(M)|\).

Với M trên, **|M| = 6**, nhưng **d = 3**. Khi một bài toán hỏi **bao nhiêu phần tử**, phải xác định đang hỏi **tổng bản sao** hay **số loại khác nhau**.

Hai multiset bằng nhau nếu **mọi giá trị có cùng số đếm**:

\[
M=N \iff \forall x,\ c_M(x)=c_N(x).
\]

Vì vậy hai dãy **[a, b, a, c]** và **[c, a, a, b]** biểu diễn cùng multiset, còn **[a, b, c]** thì không. Multiset mất thông tin về **thứ tự xuất hiện**, nhưng giữ thông tin **bội số**.

## 3. Bất biến khi lưu multiset bằng frequency map

Biểu diễn thông dụng:

~~~text
counts = {
    "apple": 3,
    "orange": 2,
    "banana": 1
}

total    = 6  (số bản sao)
distinct = 3  (số khóa phân biệt)
~~~

Một cách lưu **chuẩn hóa/canonical** đặt các bất biến:

1. Mỗi khóa được lưu có **count là số nguyên dương**, tức **count > 0**.
2. **Không có khóa** nghĩa là số lần xuất hiện bằng **0**.
3. Khi count giảm về **0**, phải **xóa hẳn khóa** thay vì giữ mục với giá trị 0.
4. Nếu duy trì biến **total** thì luôn có **total = tổng các count**.
5. **Số phần tử phân biệt** bằng **số khóa** trong map.

Tại sao cần xóa khóa 0? Vì nếu giữ khóa đã hết, **len(counts)** sẽ không còn là số giá trị đang tồn tại; các thuật toán xét số giá trị phân biệt hoặc duyệt support dễ bị sai. Mặt khác, nếu mục tiêu là **lưu danh mục SKU kể cả khi hết hàng**, ta có thể cố ý giữ SKU → 0. Khi ấy map biểu diễn **danh mục và tồn kho**, không còn đúng bất biến lưu trữ thưa của multiset chuẩn.

**Lưu ý:** giá trị **None**, **0** hoặc chuỗi rỗng vẫn có thể là **phần tử cần đếm** nếu kiểu khóa và hợp đồng cho phép. Chúng khác với **số đếm bằng 0**.

## 4. Những thao tác cơ bản

Với \(M=\{A\times2,B\times1\}\):

| Phép toán | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **add(x)** | Thêm một bản sao | add(A) làm count(A) từ 2 thành 3 |
| **add(x, k)** | Thêm k bản sao, k > 0 | add(C, 3) tạo C×3 |
| **count(x)** | Lấy số lần xuất hiện | count(A) = 2 trước khi thêm |
| **contains(x)** | Kiểm tra count(x) > 0 | contains(B) = True |
| **remove(x, k)** | Xóa đúng k bản sao; lỗi nếu không đủ | remove(A, 2) xóa khóa A |
| **discard(x, k)** | Xóa tối đa k bản sao, không lỗi vì thiếu | discard(B, 5) xóa 1 bản sao |
| **remove_all(x)** | Xóa mọi bản sao của x | Còn {B×1} sau remove_all(A) |
| **total()** | Tổng bội số | 3 ở trạng thái ban đầu |
| **distinct_count()** | Số khóa có count > 0 | 2 ở trạng thái ban đầu |
| **elements()** | Duyệt đủ các bản sao | A, A, B theo một thứ tự không bắt buộc |

Từng API phải nêu rõ hành vi khi **x vắng mặt**, **k không dương**, hay số lượng cần xóa **lớn hơn count hiện tại**. Đặc biệt, **remove** và **discard** không nhất thiết đồng nghĩa: một phương thức báo lỗi nếu thiếu, phương thức kia có thể xóa được bao nhiêu thì xóa.

## 5. Cài đặt Multiset với dictionary Python

Ví dụ sau dùng map **phần tử → số đếm** và giữ biến tổng để **total() O(1)**. Số lượng thêm/xóa là số nguyên dương, và không có khóa có số đếm không dương.

~~~python
class MultiSet:
    def __init__(self, iterable=()):
        self._counts = {}
        self._total = 0
        for item in iterable:
            self.add(item)

    @staticmethod
    def _require_positive(amount):
        if type(amount) is not int or amount <= 0:
            raise ValueError("amount phải là số nguyên dương")

    def add(self, item, amount=1):
        self._require_positive(amount)
        self._counts[item] = self._counts.get(item, 0) + amount
        self._total += amount

    def count(self, item):
        return self._counts.get(item, 0)

    def contains(self, item):
        return self.count(item) > 0

    def remove(self, item, amount=1):
        self._require_positive(amount)
        old = self.count(item)
        if old < amount:
            raise ValueError("Không có đủ bản sao để xóa")
        new = old - amount
        if new == 0:
            del self._counts[item]
        else:
            self._counts[item] = new
        self._total -= amount

    def discard(self, item, amount=1):
        self._require_positive(amount)
        removed = min(amount, self.count(item))
        if removed == 0:
            return 0
        new = self._counts[item] - removed
        if new == 0:
            del self._counts[item]
        else:
            self._counts[item] = new
        self._total -= removed
        return removed

    def remove_all(self, item):
        removed = self._counts.pop(item, 0)
        self._total -= removed
        return removed

    def total(self):
        return self._total

    def distinct_count(self):
        return len(self._counts)

    def elements(self):
        for item, times in self._counts.items():
            for _ in range(times):
                yield item

    def assert_invariants(self):
        assert all(
            type(c) is int and c > 0 for c in self._counts.values()
        )
        assert self._total == sum(self._counts.values())
        assert self._total >= len(self._counts)


bag = MultiSet(["táo", "cam", "táo"])
bag.add("táo", 2)
assert bag.count("táo") == 4
assert bag.count("cam") == 1
assert bag.total() == 5
assert bag.distinct_count() == 2

bag.remove("táo", 3)
assert bag.count("táo") == 1
assert bag.discard("cam", 10) == 1
assert not bag.contains("cam")
bag.assert_invariants()

assert list(bag.elements()) == ["táo"]
bag.remove_all("táo")
assert bag.total() == bag.distinct_count() == 0
bag.assert_invariants()
~~~

**Giả định khóa:** các phần tử phải dùng được làm khóa dict, tức có **hash/equality ổn định, nhất quán** trong thời gian lưu trữ. List Python không hashable; nếu cần đếm một dãy như khóa, có thể chuyển thành tuple của các giá trị hashable, nếu đó là quy tắc định danh của bài toán.

### Vì sao có biến _total?

Nếu không lưu tổng, mỗi lần hỏi tổng phải cộng các số đếm, mất O(d) với d khóa. Biến **_total** giúp hỏi O(1), nhưng phải cập nhật **chính xác** ở mọi thao tác. Đây là một đánh đổi thường gặp: **dữ liệu phụ giảm chi phí truy vấn, đổi lại thêm bất biến phải bảo trì**.

### Xóa sai số lượng không được sửa dở trạng thái

Nếu chỉ còn một quả táo, **remove("táo", 100)** phải báo lỗi và **giữ nguyên** count cũng như total. Trong ví dụ, điều kiện **old < amount** được kiểm tra trước khi cập nhật, nên không gây số đếm âm. **discard("táo", 100)** lại xóa tối đa số hiện có rồi trả số thực đã xóa.

## 6. collections.Counter: tiện lợi nhưng linh hoạt hơn multiset chuẩn

Python có **collections.Counter**, là một kiểu dictionary chuyên đếm tần suất:

~~~python
from collections import Counter

events = ["A", "B", "A", "C", "A", "B"]
freq = Counter(events)

assert freq["A"] == 3
assert freq["B"] == 2
assert freq["C"] == 1
assert freq["Z"] == 0  # Khóa chưa có được đọc như count 0.

freq.update(["B", "B"])
assert freq["B"] == 4
assert sum(freq.values()) == 8
assert freq.most_common(1) == [("B", 4)]
~~~

Nhưng **Counter có thể giữ cả số đếm 0 và âm**, không tự bảo đảm bất biến của multiset chỉ gồm số nguyên dương:

~~~python
from collections import Counter

counts = Counter({"A": 2, "B": 1})
counts.subtract(["A", "A", "A", "B"])

assert counts["A"] == -1
assert counts["B"] == 0
assert len(counts) == 2       # Hai khóa vẫn tồn tại.
assert list(counts.elements()) == []

normalized = +counts          # Giữ lại những count dương.
assert normalized == Counter()
~~~

Phải phân biệt:

- **counter[x]** trả 0 khi thiếu khóa nhưng không nhất thiết thêm khóa mới.
- **len(counter)** đếm những khóa còn được **lưu**, kể cả count 0/âm; không luôn bằng số giá trị có bội số dương.
- **sum(counter.values())** hoặc **Counter.total()** (có từ Python 3.10) là tổng đại số; nếu count âm, đây **không phải lực lượng của một multiset hợp lệ**.
- **elements()** chỉ sinh các phần tử có số đếm **dương**.

Vì vậy, Counter vừa tiện cho **multiset**, vừa dùng được cho **map chênh lệch có số âm**. Khi cần loại bỏ số đếm không dương, phải chuẩn hóa hoặc tự áp đặt bất biến.

## 7. Phép toán trên đa tập hợp: cộng, hợp, giao, hiệu

Cho:

\[
A=\{a\times2,b\times1\},\qquad B=\{a\times1,c\times2\}.
\]

| Phép toán | Công thức số đếm cho mỗi x | Kết quả |
| --- | --- | --- |
| **Cộng (bag sum)** | \(c_{A+B}(x)=c_A(x)+c_B(x)\) | {a×3, b×1, c×2} |
| **Hợp theo max** | \(c_{A\cup B}(x)=\max(c_A(x),c_B(x))\) | {a×2, b×1, c×2} |
| **Giao theo min** | \(c_{A\cap B}(x)=\min(c_A(x),c_B(x))\) | {a×1} |
| **Hiệu cắt tại 0** | \(c_{A\setminus B}(x)=\max(c_A(x)-c_B(x),0)\) | {a×1, b×1} |
| **Bao hàm** | \(A\subseteq B\iff \forall x,c_A(x)\le c_B(x)\) | Sai: A có hai a, B chỉ có một a |

**Cộng và hợp không giống nhau.** Với a có bội số 2 ở A và 1 ở B, cộng cho **3 bản sao**, còn hợp cho **2 bản sao**. Muốn gộp nhu cầu của hai đơn hàng thì **cộng số đếm**; muốn biết số lượng tối đa cần có để thỏa **một trong hai đơn** thì có thể dùng **hợp theo max**.

Counter cung cấp các phép toán tương ứng:

~~~python
from collections import Counter

a = Counter({"a": 2, "b": 1})
b = Counter({"a": 1, "c": 2})

assert a + b == Counter({"a": 3, "b": 1, "c": 2})
assert a | b == Counter({"a": 2, "b": 1, "c": 2})
assert a & b == Counter({"a": 1})
assert a - b == Counter({"a": 1, "b": 1})
~~~

Với các phép toán multiset của Counter, kết quả chỉ giữ các mục có số đếm dương. Riêng **a - b** bỏ những count không dương; trong khi **a.subtract(b)** là cập nhật chênh lệch và có thể giữ 0/âm. Không trộn hai ngữ nghĩa này trong một thuật toán.

## 8. Vì sao bất biến được giữ sau add/remove?

Ta chứng minh ngắn bằng quy nạp theo chuỗi thao tác:

**Khởi tạo:** map rỗng, total = 0. Không có khóa mang số đếm không dương, và tổng đúng.

**Thêm k > 0 bản sao x:** nếu x chưa có, tạo khóa với count = k; nếu đã có count = c > 0, thay bằng c + k > 0. Tăng total đúng k. Bất biến tiếp tục đúng.

**Xóa k bản sao x khi đủ:** nếu c > k thì giữ khóa với count = c - k > 0; nếu c = k thì xóa khóa. Giảm total đúng k. Nếu **c < k**, báo lỗi **trước khi cập nhật**, nên trạng thái cũ được bảo toàn.

**Cộng/hợp/giao/hiệu:** tính số đếm mới theo công thức mục 7; chỉ đưa khóa có kết quả dương vào map. Kết quả tiếp tục là một multiset hợp lệ.

**Trường hợp biên:** khi xóa bản sao cuối của khóa cuối cùng, **total = 0** và **distinct_count = 0**. Nếu còn mục với count = 0, kết quả đếm tổng có thể bằng 0 nhưng biểu diễn không còn ở dạng chuẩn.

## 9. Mảng đếm, hash map và cây cân bằng

Đặt **N** là tổng phần tử được xử lý, **d** là số giá trị phân biệt đang có, **U** là kích thước miền ID hữu hạn đã biết (ví dụ các số 0..U−1).

| Biểu diễn | Hỏi count(x) | Thêm/xóa một bản sao | Không gian cho số đếm | Phù hợp khi |
| --- | --- | --- | --- | --- |
| **Mảng tần suất** độ dài U | O(1) nếu ID hợp lệ | O(1) | O(U) | ID nguyên nhỏ, miền dày và biết trước |
| **Hash map** khóa → count | O(1) kỳ vọng | O(1) kỳ vọng | O(d) mục + overhead băm | Khóa đa dạng, miền lớn hoặc thưa |
| **Cây tìm kiếm cân bằng** khóa → count | O(log d) | O(log d) | O(d) nút + liên kết | Muốn duyệt khóa có thứ tự, tìm cận |
| **Mảng cặp (khóa, count) đã sắp xếp** | O(log d) bằng tìm nhị phân | O(d) do dịch phần tử | O(d) | Ít cập nhật, dữ liệu chủ yếu đọc |
| **Danh sách cặp chưa sắp xếp** | O(d) | O(d) để tìm khóa | O(d) | d rất nhỏ, ưu tiên đơn giản |

**Hash map không bảo đảm O(1) trường hợp xấu cho mọi đầu vào.** Va chạm băm, phân phối khóa hoặc kiểu cài đặt có thể khiến thao tác chậm; cần dùng **O(1) kỳ vọng** và nêu giả định phù hợp. Cây cân bằng thường có bảo đảm **O(log d)** theo phép so sánh, đổi lại chi phí lưu nút và con trỏ.

Mảng tần suất thích hợp nếu **U = 256** cho các mã byte. Nếu U lên tới hàng tỷ nhưng chỉ có vài trăm ID, cấp một mảng độ dài U sẽ lãng phí; nên dùng map hoặc ánh xạ ID về miền liên tục.

~~~python
data = [1, 3, 1, 4, 3, 3]
universe_size = 5
freq = [0] * universe_size

for item in data:
    if not (0 <= item < universe_size):
        raise ValueError("ID ngoài miền")
    freq[item] += 1

assert freq == [0, 2, 0, 3, 1]
assert sum(freq) == 6
assert sum(value > 0 for value in freq) == 3
~~~

Trong mảng đếm, **các ô count bằng 0 luôn có thể tồn tại** do cấu trúc lưu đủ U vị trí. Đây là một quy ước khác với **map thưa chỉ lưu khóa dương**, nên không thể lấy **len(freq)** làm số loại đã xuất hiện.

## 10. Chi phí xử lý: phân biệt N và d

Với hash map và giả định hash/equality có chi phí kỳ vọng O(1):

| Tác vụ | Chi phí thường gặp |
| --- | --- |
| Xây map từ N phần tử | O(N) kỳ vọng |
| count, add, remove một khóa | O(1) kỳ vọng |
| Hỏi distinct bằng kích thước map | O(1) |
| Hỏi total bằng biến duy trì sẵn | O(1) |
| Tính lại total bằng cộng d số đếm | O(d) |
| Duyệt mọi khóa phân biệt | O(d) |
| Sinh tuần tự mọi bản sao bằng elements() | O(N) thời gian, O(1) bộ nhớ trạng thái iterator ngoài dữ liệu gốc |
| Tạo list của tất cả N bản sao | O(N) thời gian và O(N) bộ nhớ kết quả |
| Gộp hai map số đếm | Thường O(d₁ + d₂) kỳ vọng |

Một multiset gồm **một triệu lần "A"** có thể chỉ cần **một mục** trong map, nhưng nếu người dùng yêu cầu **in cả triệu phần tử**, chương trình vẫn phải làm ít nhất một triệu đơn vị công việc. Nén số bản sao bằng bộ đếm giúp tiết kiệm lưu trữ, không xóa được chi phí đầu ra.

Nếu khóa là chuỗi rất dài hoặc đối tượng có phép hash/so sánh đắt, chi phí tìm kiếm phải tính thêm theo **độ dài/độ phức tạp của khóa**. Ký hiệu O(1) ở đây không có nghĩa mọi phép so sánh khóa đều miễn phí.

## 11. Ví dụ: hai dãy có cùng multiset hay không?

Bài toán: hai dãy có phải **hoán vị của nhau**, không xét thứ tự? Đây là bài toán so sánh **số lần xuất hiện**, không chỉ so các tập khóa.

~~~text
A = [1, 2, 2, 3]
B = [2, 3, 2, 1]  -> Cùng multiset.
C = [1, 2, 3, 3]  -> Khác multiset.

set(A) == set(C)  -> True, nhưng A và C khác số đếm.
~~~

~~~python
from collections import Counter

def same_multiset(first, second):
    return Counter(first) == Counter(second)


assert same_multiset([1, 2, 2, 3], [2, 3, 2, 1])
assert not same_multiset([1, 2, 2, 3], [1, 2, 3, 3])
~~~

Xây các map từ tổng N phần tử tốn **O(N) kỳ vọng** và bộ nhớ O(d) cho số khóa phân biệt. So bằng cách **sắp xếp hai dãy** cũng có thể đúng, nhưng thường mất O(N log N) thời gian theo mô hình so sánh và yêu cầu các giá trị sắp thứ tự được. Với khóa không hashable hoặc có yêu cầu thứ tự riêng, lựa chọn biểu diễn phải thay đổi tương ứng.

### Anagram và Unicode

Đối với hai chuỗi Unicode, **Counter của Python đếm code point**, không tự đếm **ký tự hiển thị (grapheme cluster)**. Khi nghiệp vụ xem hai dạng Unicode tương đương là cùng một ký tự, cần chuẩn hóa trước khi đếm:

~~~python
import unicodedata
from collections import Counter

def same_code_point_multiset(a, b):
    left = unicodedata.normalize("NFC", a)
    right = unicodedata.normalize("NFC", b)
    return Counter(left) == Counter(right)


assert same_code_point_multiset("éa", "ae\u0301")
~~~

Đây là quy tắc so **đa tập hợp code point sau NFC**, không phải phép so sánh từ vựng theo tiếng Việt, cũng không tự xử lý mọi cụm grapheme. Nếu yêu cầu thật sự là anagram theo những ký tự người dùng nhận biết, cần dùng thuật toán phân tách grapheme phù hợp rồi đếm từng cụm.

## 12. Ví dụ: giỏ hàng và quản lý tồn kho

Giả sử tồn kho có **5 áo M**, **2 áo L**, còn đơn hàng cần **3 áo M**, **1 áo L**:

~~~python
from collections import Counter

inventory = Counter({"shirt-M": 5, "shirt-L": 2})
order = Counter({"shirt-M": 3, "shirt-L": 1})

def can_fulfill(in_stock, requested):
    return all(
        amount > 0 and in_stock[item] >= amount
        for item, amount in requested.items()
    )


assert can_fulfill(inventory, order)

remaining = inventory - order
assert remaining == Counter({"shirt-M": 2, "shirt-L": 1})
~~~

Với các đơn hàng khác nhau, phải chọn đúng phép toán:

- **Cộng số đếm** để tính tổng số hàng mà tất cả đơn yêu cầu.
- **Giao theo min** nếu hỏi mỗi loại hàng có thể ghép được ít nhất bao nhiêu ở cả hai giỏ.
- **Hiệu cắt về 0** nếu tính phần tồn còn lại **sau khi đã chắc chắn đủ hàng**.
- **Hợp theo max** nếu hỏi số lượng tối đa của từng loại cần chuẩn bị để đáp ứng **bất kỳ một trong hai đơn**, không phải đáp ứng đồng thời cả hai.

Trong hệ thống thật, số lượng **âm/0** trong đơn đặt cần được xác thực theo quy tắc nghiệp vụ. Một SKU có số tồn bằng 0 vẫn có thể cần lưu trong danh mục sản phẩm; bảng danh mục SKU **khác** với multiset chuẩn chỉ giữ các khóa còn bản sao.

**Chú ý vấn đề đồng thời:** khi hai khách hàng cùng đọc số tồn 2 rồi đều đặt 2, nếu không có giao dịch/nguyên tử, hệ thống có thể bán quá số lượng thực. Frequency map tự nó không bảo đảm tính nhất quán cho nhiều luồng hay nhiều máy.

## 13. Ví dụ: cửa sổ trượt với nhiều nhất k giá trị phân biệt

Cho một dãy, tìm **đoạn liên tiếp dài nhất** chứa không quá **k giá trị khác nhau**. Đây là tình huống phải tăng count khi một phần tử vào cửa sổ và giảm count khi phần tử ra khỏi cửa sổ.

~~~text
items = [A, B, A, C, C, B], k = 2

[A, B, A] có 2 giá trị phân biệt, độ dài 3.
[B, A, C] có 3 giá trị phân biệt, không hợp lệ.
[C, C, B] có 2 giá trị phân biệt, độ dài 3.
~~~

~~~python
def longest_at_most_k_distinct(items, k):
    if k < 0:
        raise ValueError("k phải không âm")

    counts = {}
    left = 0
    best_start = best_end = 0

    for right, value in enumerate(items):
        counts[value] = counts.get(value, 0) + 1

        while len(counts) > k:
            departing = items[left]
            counts[departing] -= 1
            if counts[departing] == 0:
                del counts[departing]
            left += 1

        if right + 1 - left > best_end - best_start:
            best_start = left
            best_end = right + 1

    return best_start, best_end  # Khoảng nửa mở.


data = ["A", "B", "A", "C", "C", "B"]
start, end = longest_at_most_k_distinct(data, 2)
assert data[start:end] == ["A", "B", "A"]
assert end - start == 3
assert longest_at_most_k_distinct(data, 0) == (0, 0)
~~~

**Bất biến:** sau mỗi lượt thu hẹp, map chứa đúng số lần xuất hiện của các mục trong **items[left:right+1]**; các count dương và **len(counts) ≤ k**. Một khóa chỉ còn count 0 phải bị xóa. Nếu không xóa, số khóa đã gặp trong quá khứ có thể tăng dù cửa sổ hiện tại đã hết giá trị đó, khiến điều kiện **len(counts) > k** sai.

Mỗi phần tử vào cửa sổ một lần và bị đưa ra tối đa một lần. Vì thế tổng thời gian **O(N) kỳ vọng**, bộ nhớ cho map **O(min(d,k+1))** trong quá trình cập nhật nếu có d khóa phân biệt toàn bộ. Kết quả chỉ giữ hai chỉ mục nên không cần sao chép tất cả phần tử của đoạn tốt nhất.

Đây là điểm kết nối với **mảng**: mảng giữ thứ tự và cho phép dùng hai chỉ mục left/right, trong khi map số đếm bổ sung thông tin **bao nhiêu giá trị phân biệt đang nằm trong đoạn**.

## 14. Ví dụ: phần tử phổ biến nhất và top-k

Sau khi đếm, ta có thể hỏi:

- **Mode (mốt):** một giá trị có tần suất lớn nhất.
- **Top-k frequent:** k giá trị có số lần xuất hiện nhiều nhất.

~~~python
from collections import Counter

labels = ["bug", "feature", "bug", "task", "feature", "bug"]
counts = Counter(labels)

assert counts.most_common(1) == [("bug", 3)]
top_two = counts.most_common(2)
assert top_two[0] == ("bug", 3)
assert len(top_two) == 2
~~~

Sau khi xây map trong O(N) kỳ vọng:

| Nhu cầu | Giải pháp | Chi phí trên d khóa |
| --- | --- | --- |
| Một giá trị có count lớn nhất | Quét map, giữ ứng viên tốt nhất | O(d) |
| Top-k, k nhỏ | Min-heap kích thước k | O(d log k) thường gặp, O(k) bộ nhớ phụ |
| Sắp xếp toàn bộ khóa theo tần suất | Sort d cặp (key,count) | O(d log d) theo mô hình so sánh |
| Truy vấn count của khóa cụ thể | Hash map | O(1) kỳ vọng, không cần heap |

Phân biệt **count theo khóa** với **chọn giá trị theo thứ tự ưu tiên**. Map tối ưu hóa cách tìm count(x); heap giúp chọn những giá trị có count lớn nhất khi có nhiều khóa.

Nếu nhiều mục có tần suất bằng nhau, kết quả top-k cần quy tắc **phá hòa**: theo khóa, thứ tự xuất hiện đầu tiên, ID hoặc quy tắc nghiệp vụ. Không nên mặc định mọi loại map trả ra cùng thứ tự khi tần suất trùng nhau.

## 15. Ví dụ: đa đồ thị có cạnh song song

Trong **đa đồ thị** (*multigraph*), giữa cùng một cặp đỉnh có thể có **nhiều cạnh song song**:

~~~text
A --e1--> B
A --e2--> B
A --e3--> C

Map đếm số cạnh:
    (A, B) -> 2
    (A, C) -> 1
~~~

Nếu chỉ cần biết **bao nhiêu cạnh** nối u đến v, có thể dùng một frequency map theo cặp **(u,v)**. Nếu từng cạnh có trọng số, nhãn, thời điểm hoặc định danh riêng, chỉ lưu count sẽ làm mất thông tin; khi ấy cần **danh sách/đối tượng cạnh** hoặc cấu trúc phức hợp.

Với đồ thị **không hướng**, cặp (u,v) và (v,u) thường cần được chuẩn hóa thành cùng một khóa; với đồ thị **có hướng**, hai cặp có thể là hai loại cạnh khác nhau. Quy tắc về **self-loop** và cách tính **bậc đỉnh** cũng phải được xác định: trong đồ thị không hướng, một vòng tự nối thường đóng góp 2 vào bậc đỉnh.

Trong BFS/DFS, **set visited** chỉ cần trả lời “đã thăm chưa”, không cần multiset. Nhưng nếu cần đếm **số cạnh trùng, số lần đi qua hoặc số lần phát sinh sự kiện**, map số đếm có thể là dữ liệu bổ sung phù hợp.

## 16. Định danh khóa và ngữ nghĩa “giống nhau”

Multiset không tự quyết định hai giá trị có giống nhau hay không. Việc đếm phụ thuộc **quy tắc tạo khóa**.

### Đếm sự kiện theo ID

~~~python
from collections import Counter

events = [
    {"user_id": 101, "action": "open"},
    {"user_id": 202, "action": "open"},
    {"user_id": 101, "action": "open"},
]

per_user = Counter(event["user_id"] for event in events)
assert per_user[101] == 2
assert per_user[202] == 1
~~~

Các dict sự kiện không dùng trực tiếp làm khóa băm được, nhưng **user_id** là khóa ổn định cho câu hỏi “mỗi người mở bao nhiêu lần”. Nếu câu hỏi đổi thành “mỗi cặp (user_id, action) xảy ra bao nhiêu lần”, khóa phải là tuple **(user_id, action)**. Chọn sai khóa dẫn tới **số đếm chính xác về kỹ thuật nhưng sai về nghiệp vụ**.

### Chuỗi Unicode và chuẩn hóa

Hai chuỗi trông giống “é” có thể được mã hóa khác nhau thành **U+00E9** hoặc **U+0065 U+0301**. Nếu nhiệm vụ cần coi chúng là cùng khóa, phải chọn một cách chuẩn hóa như NFC trước khi thêm và tra cứu. Nếu cần bỏ qua khác biệt hoa/thường thì thêm quy tắc phù hợp; nhưng không được tự ý bỏ dấu/casefold nếu nghiệp vụ cần phân biệt.

### Khóa thay đổi được

Hash map yêu cầu hash/equality **ổn định trong khi khóa được lưu**. Thay đổi thuộc tính ảnh hưởng hash có thể khiến khóa không còn tra cứu đúng vị trí. Thường nên dùng **ID, tuple, string hoặc giá trị khóa bất biến** thay vì tham chiếu đến một đối tượng mà thuộc tính định danh có thể đổi.

### Số thực và các quy tắc đặc biệt

Với float, cần hiểu **NaN**, số âm 0 và quy tắc so sánh của ngôn ngữ. Nếu muốn coi hai số “gần bằng” là cùng loại, phải chọn quy tắc **lượng tử hóa** (chẳng hạn chia theo khoảng giá trị) hoặc định danh khác rõ ràng, thay vì mong cơ chế hash của float tự xử lý yêu cầu đó.

## 17. Số đếm âm, tràn số và tính đồng thời

### Số đếm âm không thuộc multiset chuẩn

Một map chênh lệch có thể lưu:

~~~text
delta[A] = +3  (thêm ba lần)
delta[B] = -2  (giảm hai lần)
~~~

Đây là **signed frequency map**, không phải multiset toán học vì bội số của B âm. Nó hữu ích để thống kê biến động, nhưng khi áp dụng vào số tồn thực, cần kiểm tra kết quả không âm theo hợp đồng dữ liệu.

### Tràn số

Trong môi trường lưu count bằng số nguyên 32 bit, số lần xuất hiện rất lớn có thể vượt phạm vi kiểu. Python int hỗ trợ số nguyên lớn tùy bộ nhớ, nhưng ở nhiều ngôn ngữ phải chọn **64 bit**, kiểm tra trước phép cộng hoặc dùng số nguyên độ chính xác tùy ý. Nếu số đếm bị tràn về âm, bất biến multiset hỏng và kết quả tài chính/thống kê có thể sai nghiêm trọng.

### Race condition khi nhiều luồng cùng cập nhật

Thao tác tăng count thường chứa nhiều bước:

~~~text
counts[x] = counts.get(x, 0) + 1

Ban đầu count(A) = 5.
Luồng 1 đọc 5       Luồng 2 đọc 5
Luồng 1 tính 6      Luồng 2 tính 6
Luồng 1 ghi 6       Luồng 2 ghi 6

Kết quả 6 thay vì 7 -> mất một lượt tăng.
~~~

Dictionary/Counter trong bộ nhớ không tự bảo đảm **toàn bộ thao tác đọc–tính–ghi** là một giao dịch nguyên tử. Khi có cập nhật đồng thời, cần cơ chế khóa, thao tác nguyên tử, transaction ở cơ sở dữ liệu hoặc chuyển các sự kiện qua queue tới một bộ xử lý có quyền sở hữu trạng thái.

Trong hệ thống phân tán, còn cần xử lý **sự kiện lặp lại, sự kiện đến muộn, idempotency và khả năng thất bại giữa chừng**; frequency map đơn thuần chỉ là cấu trúc lưu kết quả, chưa giải quyết cơ chế xử lý sự kiện.

## 18. Khi dữ liệu lớn: đếm chính xác hay xấp xỉ?

Một frequency map cần O(d) mục, với d là số khóa phân biệt. Nếu có **N = 10 triệu sự kiện nhưng chỉ d = 100 loại**, map thường nhỏ. Nếu phần lớn các sự kiện có khóa riêng, d gần N và bộ nhớ có thể tăng mạnh.

Một số hướng giải quyết:

- **Mảng đếm:** dùng khi miền khóa có thể ánh xạ về một khoảng số nguyên nhỏ và dày.
- **Đếm theo lô rồi gộp:** mỗi luồng/lô tạo map cục bộ; sau đó cộng các số đếm tương ứng. Cần xác định rõ ranh giới các lô để không bỏ sót hay đếm hai lần.
- **Đếm trên lưu trữ ngoài RAM:** ghi các cặp khóa–count vào hệ thống lưu trữ hỗ trợ truy vấn/cộng dồn khi d vượt khả năng bộ nhớ.
- **Cấu trúc xấp xỉ:** Count–Min Sketch và các phương pháp theo dõi heavy hitters dùng bộ nhớ giới hạn để ước lượng tần suất hoặc tìm các khóa nổi bật, chấp nhận sai số theo bảo đảm thuật toán.

**Đánh đổi:** multiset/map số đếm chính xác cho count nếu cập nhật đúng và không tràn số. Cấu trúc xấp xỉ không phù hợp với các nghiệp vụ **phải khớp từng đơn vị** như tiền thanh toán, kiểm toán hoặc tồn kho có ràng buộc không âm.

## 19. Các lỗi điển hình và cách tránh

| Lỗi | Vì sao sai? | Cách phòng tránh |
| --- | --- | --- |
| Chỉ so **set** để kết luận hai dãy là hoán vị | Set mất bội số | So frequency map/Counter |
| Dùng **len(map)** như tổng bản sao | Len map là số khóa | Duy trì total hoặc sum(counts.values()) |
| Để khóa count = 0 rồi coi len(map) là distinct | Mục đã hết vẫn được tính | Xóa khóa 0 hoặc chỉ đếm khóa dương |
| Xóa quá số hiện có làm count âm | Phá bất biến multiset | Kiểm tra trước, phân biệt remove/discard |
| Nhầm hợp và cộng đa tập hợp | Hợp dùng max, cộng dùng tổng | Viết công thức số đếm rõ ràng |
| Dùng **Counter.subtract** rồi nghĩ mọi count đều dương | Có thể có 0 và âm | Chuẩn hóa hoặc kiểm tra bất biến |
| Dùng khóa mutable/unhashable | Tra cứu lỗi hoặc khóa đổi hash | Trích xuất khóa bất biến, nhất quán |
| Đếm chuỗi không chuẩn hóa dù nghiệp vụ muốn gộp | Hai dạng Unicode thành hai khóa | Định nghĩa quy tắc chuẩn hóa |
| Tưởng hash map luôn O(1) trong trường hợp xấu | Có thể gặp va chạm | Nêu giả định, cân nhắc cây cân bằng |
| Tưởng elements() sinh N bản sao mất O(d) | Bản thân đầu ra có N mục | Tính O(N) công việc xuất |
| Cập nhật count từ nhiều luồng không đồng bộ | Lost update | Dùng khóa/nguyên tử/transaction |
| Dùng multiset cho dữ liệu bắt buộc có thứ tự | Thông tin vị trí bị mất | Kết hợp list/queue với map hoặc chọn cấu trúc khác |

## 20. Quy trình thiết kế và kiểm thử

Khi bài toán chứa những từ như **“bao nhiêu lần”**, **“phần tử trùng”**, **“đếm theo loại”**, hãy đi theo trình tự:

1. **Xác định yêu cầu:** chỉ cần tồn tại hay cần số lần xuất hiện, có cần thứ tự và vị trí không?
2. **Định nghĩa phần tử/khóa:** ID, chuỗi đã chuẩn hóa, tuple hay đối tượng có bộ so sánh? Hai giá trị nào được coi là bằng nhau?
3. **Chọn biểu diễn:** miền nhỏ/dày dùng mảng đếm; khóa thưa/đa dạng dùng hash map; cần thứ tự dùng cây cân bằng hoặc cấu trúc phù hợp.
4. **Chốt bất biến:** count nguyên dương đối với khóa đang lưu; khóa thiếu là 0; total bằng tổng count.
5. **Thiết kế thao tác:** add/count/remove/discard; xác định cách xử lý xóa quá số hiện có và xóa bản sao cuối.
6. **Viết đúng phép gộp:** tổng, max, min hoặc hiệu cắt về 0 theo mục đích.
7. **Phân tích chi phí:** tổng phần tử N, số khóa d, kích thước miền U, chi phí hash/equality và số truy vấn.
8. **Kiểm tra tải thực tế:** sự phân bố tần suất, khóa rất phổ biến, cập nhật đồng thời, số đếm lớn và vòng đời dữ liệu.

### Kiểm thử dựa trên mô hình tham chiếu

Với quy mô nhỏ, có thể dùng một list để lưu từng lần xuất hiện. Dù thao tác xóa trên list chậm hơn, nó dễ dùng để kiểm tra cài đặt multiset:

~~~python
from collections import Counter

bag = MultiSet()
reference = []

for item in ["A", "B", "A", "C", "A"]:
    bag.add(item)
    reference.append(item)
    bag.assert_invariants()
    assert Counter(bag.elements()) == Counter(reference)

bag.remove("A")
reference.remove("A")
bag.assert_invariants()
assert Counter(bag.elements()) == Counter(reference)

bag.remove_all("B")
reference = [item for item in reference if item != "B"]
bag.assert_invariants()
assert Counter(bag.elements()) == Counter(reference)
~~~

Để kiểm thử mạnh hơn, sau **mỗi thao tác** nên xác minh: số bản sao của mọi khóa, tổng phần tử, số giá trị phân biệt, việc xóa khóa có count = 0 và tình huống **remove không đủ số lượng** không làm trạng thái thay đổi.

### Câu hỏi tự kiểm tra

1. Với **[A, B, A, C, A, B]**, total và distinct lần lượt bằng bao nhiêu?
2. Vì sao set **{A, B, C}** không đủ để mô tả đơn hàng gồm **3 A và 2 B**?
3. Tại sao nên xóa khóa khỏi frequency map khi count của nó về 0?
4. Cho A = {a×2, b×1}, B = {a×1, c×2}. Hãy tính **cộng, hợp, giao và hiệu**.
5. **Counter.subtract** khác **Counter trừ bằng dấu -** ra sao khi kết quả có count âm?
6. Khi miền ID chỉ gồm các byte 0..255, vì sao một mảng 256 bộ đếm có thể phù hợp hơn hash map?
7. Vì sao truy vấn count trong hash map được gọi là O(1) **kỳ vọng**?
8. Trong cửa sổ trượt, không xóa khóa khi count về 0 sẽ gây sai ở điều kiện nào?
9. Vì sao xuất một triệu lần giá trị A phải cần ít nhất O(1.000.000) thời gian dù map có một khóa?
10. Khi nào nên dùng heap để khai thác frequency map?
11. Nếu hai luồng cùng tăng count từ 5, không đồng bộ có thể xảy ra kết quả nào?

**Ghi nhớ:** đa tập hợp giữ **bội số**, không giữ **thứ tự**. Frequency map biểu diễn nó bằng **khóa → số nguyên dương**, với các bất biến **không lưu khóa 0**, **tổng số đếm bằng tổng số phần tử**, và **số khóa bằng số giá trị phân biệt**. Dùng mảng đếm khi miền nhỏ, hash map khi khóa đa dạng và cần thao tác kỳ vọng O(1), hoặc cây cân bằng khi cần duyệt theo thứ tự. Mọi phép thêm, xóa và kết hợp phải nhất quán với số đếm; nhờ đó bài toán kiểm kho, đối chiếu dãy, cửa sổ trượt, thống kê và đồ thị được giải chính xác, dễ phân tích và dễ kiểm thử.
