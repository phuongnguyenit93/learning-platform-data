# Băm cuckoo và chuỗi di chuyển khóa khi chèn

## 1. Tình huống: tìm kiếm nhanh nhưng chèn có thể phải “đuổi” nhiều khóa

Trong một bảng băm thông thường, hai khóa có thể va chạm ở cùng vị trí. **Separate chaining** đặt nhiều khóa trong một bucket; **linear probing** lần lượt dò các ô khác. **Băm cuckoo** (*cuckoo hashing*) dùng một ý tưởng khác: **mỗi khóa có một số ít vị trí hợp lệ đã định trước**, và khi vị trí muốn dùng đã có khóa, khóa mới **đẩy khóa cũ** sang vị trí thay thế của nó.

Tên gọi gợi hình ảnh loài chim cuckoo đẩy trứng khác khỏi tổ. Trong thuật toán, một lần chèn có thể tạo ra **chuỗi di chuyển khóa** (*displacement/kick-out chain*):

```text
Chèn khóa K:

ô ứng viên của K đang chứa A
    └─ K chiếm ô đó, đẩy A đi
          └─ vị trí thay thế của A đang chứa B
                └─ A chiếm chỗ, đẩy B đi
                      └─ vị trí thay thế của B còn trống
                            └─ đặt B, chèn thành công
```

Điểm đặc biệt là **tìm kiếm rất dễ dự đoán**: trong biến thể có hai hàm băm, muốn tìm khóa `k` chỉ cần kiểm tra **tối đa hai ô ứng viên**. Đổi lại, việc **chèn khóa mới** có thể kích hoạt nhiều lần dời khóa, thậm chí phải xây lại bảng khi gặp chu trình không giải quyết được.

Trong chương **Biến thể bảng băm** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào **bất biến vị trí, thao tác tìm/chèn/xóa, độ phức tạp thời gian và chi phí bộ nhớ** để hiểu khi nào cuckoo hashing phù hợp hơn chaining, open addressing hay các cấu trúc khác như mảng, danh sách liên kết, stack, queue, cây, heap và đồ thị.

**Sau bài học, bạn có thể:**

1. Phát biểu bất biến “mỗi khóa phải ở một trong các ô ứng viên” của cuckoo hashing.
2. Theo dõi một chuỗi dời khóa qua hai bảng, không làm mất khóa bị đẩy ra.
3. Giải thích vì sao **tìm kiếm và xóa** chỉ cần kiểm tra một số ô cố định, còn **chèn** có thể kéo dài.
4. Phân biệt **chu trình di chuyển**, **bố trí không khả thi**, giới hạn số lần đẩy và **rehash**.
5. Phân tích hệ số tải theo **tổng số ô**, chi phí kỳ vọng/amortized, bộ nhớ đỉnh và các biến thể nâng cao.

## 2. Mô hình cơ sở: hai bảng, hai hàm băm

Xét biến thể giáo dục phổ biến có:

- Hai mảng `T1` và `T2`, mỗi mảng có `m` ô.
- Hai hàm băm `h1(k)` và `h2(k)`, trả chỉ số trong `0..m-1`.
- Mỗi ô trống hoặc chứa **tối đa một mục khóa–giá trị**.
- `n` là số khóa phân biệt đang tồn tại.

**Bất biến quan trọng nhất:**

\[
\forall k\text{ đang lưu},\qquad
k\text{ nằm tại }T_1[h_1(k)]
\quad\text{hoặc}\quad
T_2[h_2(k)].
\]

Nếu `k` là khóa của map, giá trị đi kèm luôn **đi cùng khóa khi di chuyển**. Nếu là set, chỉ cần lưu khóa.

```text
                         h1(k)
                    ┌────────────┐
                    ▼            │
                  T1[i]          │
                    ▲            │
Khóa k ─────────────┤            │
                    ▼            │
                  T2[j]          │
                    ▲            │
                    └────────────┘
                         h2(k)

K chỉ được lưu ở một trong hai vị trí ứng viên, không phải cả hai.
```

Sơ đồ trên mô tả **hai lựa chọn vị trí**. Ta không cần một danh sách dài các mục trong một bucket hay quét nhiều ô kế tiếp để tìm một khóa đang tồn tại.

### 2.1. Bảng đơn với hai vị trí có được không?

Có những biến thể cuckoo dùng **một bảng** với nhiều hàm băm, hoặc dùng **bucket** chứa nhiều ô. Bài này chọn **hai bảng tách biệt** để phân biệt rõ vị trí thứ nhất và thứ hai. Hai cách diễn đạt có thể khác nhau về cấu trúc bộ nhớ, ngưỡng tải và quy tắc dịch chuyển; không nên lấy bất biến của một biến thể áp dụng nguyên xi cho biến thể khác.

### 2.2. Hai hàm băm cần có vai trò gì?

Về mặt thiết kế, hai hàm băm nên cung cấp các lựa chọn vị trí **đủ phân tán và ít phụ thuộc** với phân bố khóa dự kiến. Nếu mọi khóa cùng có cặp vị trí giống nhau, hai ô đó không thể chứa nhiều hơn hai khóa, dù phần còn lại của bảng trống.

Ví dụ:

```text
h1(A) = h1(B) = h1(C) = 2
h2(A) = h2(B) = h2(C) = 4

Chỉ có hai ô ứng viên:
T1[2] hoặc T2[4]

Ba khóa A, B, C không thể cùng tồn tại trong hai ô này.
```

Đổi capacity hoặc **đổi họ hàm băm/seed** có thể tạo các vị trí ứng viên khác. Chỉ lặp lại đúng hai hàm băm cũ trên bảng cùng kích thước sẽ không giải quyết một cấu hình bất khả thi.

## 3. Tìm kiếm: tối đa hai vị trí ứng viên

Đối với khóa `k`:

```text
FIND(k):
    i = h1(k)
    if T1[i] chứa khóa bằng k:
        return mục ở T1[i]

    j = h2(k)
    if T2[j] chứa khóa bằng k:
        return mục ở T2[j]

    return NOT_FOUND
```

**Tính đúng** dựa trực tiếp trên bất biến: nếu `k` đang tồn tại, nó buộc phải ở `T1[h1(k)]` hoặc `T2[h2(k)]`. Khi hai vị trí đều không chứa `k`, ta kết luận khóa vắng mặt.

Ví dụ với `m=5`:

```text
h1(k) = k mod 5
h2(k) = floor(k / 5) mod 5

T1[1] = 1
T2[2] = 11

Tìm 11:
    Kiểm tra T1[h1(11)=1] = 1   → không khớp
    Kiểm tra T2[h2(11)=2] = 11 → tìm thấy
```

Ở đây `h1` và `h2` chỉ là **hàm đơn giản để minh họa với khóa nguyên không âm**; chúng không phải lựa chọn băm được khuyên dùng cho triển khai sản xuất.

### 3.1. Chi phí tìm kiếm

Nếu tính hash và so sánh khóa là `O(1)`:

- Tìm thấy trong `T1`: tối đa một ô.
- Tìm thấy trong `T2`: tối đa hai ô.
- Không tìm thấy: cũng tối đa hai ô.

Vì vậy **số vị trí được truy cập bị chặn bởi hằng số**, kể cả khi hai vị trí đó đều bận. Đây là ưu điểm rất rõ cho hệ thống có nhiều **truy vấn khóa vắng mặt**.

Nhưng cần tách **số ô tra cứu** khỏi **thời gian xử lý khóa**: tính hash của một chuỗi rất dài hoặc so sánh hai khóa phức tạp có thể tốn nhiều hơn `O(1)`. Nếu phải truy cập bộ nhớ ngoài, hai lượt truy cập ngẫu nhiên vẫn có chi phí thực tế đáng kể.

## 4. Xóa khóa: không cần tombstone trong mô hình hai ô ứng viên

Muốn xóa `k`, ta kiểm tra hai vị trí ứng viên; nếu tìm được thì đưa ô đó về trạng thái trống và giảm `size`.

```text
DELETE(k):
    if T1[h1(k)] chứa k:
        làm trống ô đó
        size = size - 1
        return true

    if T2[h2(k)] chứa k:
        làm trống ô đó
        size = size - 1
        return true

    return false
```

**Vì sao không cần tombstone như linear probing?** Trong linear probing, nếu xóa một ô ở giữa chuỗi dò và biến thành `EMPTY`, những khóa nằm phía sau có thể không còn tìm thấy. Trong cuckoo hashing hai vị trí, tìm kiếm **luôn đi thẳng tới các ô ứng viên** theo hash của từng khóa; nó không cần đi qua ô của khóa đã xóa. Do đó làm trống ô vừa xóa **không chặn đường tìm** của khóa khác.

Với mô hình đang xét, tìm và xóa đều `O(1)` số vị trí kiểm tra. Cần bảo đảm không có khóa trùng và mục thực sự được lấy ra. **Xóa không làm các khóa khác phải di chuyển**, trừ khi implementation chủ động có chính sách tái tổ chức riêng.

## 5. Chèn: chuỗi di chuyển khóa bắt đầu như thế nào?

Với một khóa mới `k`, ta có thể thử đặt nó tại `T1[h1(k)]`:

1. Nếu ô trống, ghi `k` và kết thúc.
2. Nếu ô chứa khóa `x`, ghi `k` vào ô đó, **giữ lại `x`** làm khóa cần di chuyển.
3. Chuyển `x` sang vị trí thay thế `T2[h2(x)]`.
4. Nếu `T2` đó lại chứa `y`, ghi `x`, đẩy `y` sang `T1[h1(y)]`.
5. Lặp lại cho tới khi gặp ô trống **hoặc** đạt điều kiện phải dừng và xây lại bảng.

```text
insert(k):
    thử T1[h1(k)]
        nếu bận, đẩy x
    thử T2[h2(x)]
        nếu bận, đẩy y
    thử T1[h1(y)]
        nếu bận, đẩy z
    ...
```

Điểm dễ sai là sau khi ghi đè một ô, **khóa vừa bị đẩy ra phải được giữ lại** và tiếp tục xử lý. Nếu ghi đè mà không lưu khóa cũ, dữ liệu sẽ bị mất ngay.

### 5.1. Vì sao có thể gọi là “kick-out chain”?

Mỗi lần chuyển khóa có thể khiến một khóa khác mất chỗ. Vì thế một thao tác chèn **không chỉ chạm vào khóa mới**, mà thay đổi vị trí của nhiều khóa đã tồn tại. Điều này làm cho cuckoo hashing có tính chất đặc trưng:

- **Tìm kiếm:** số ô tra cứu cố định.
- **Xóa:** số ô tra cứu cố định.
- **Chèn:** số lần di chuyển có thể thay đổi lớn theo cấu hình.

Đây không phải thao tác dịch cả một đoạn liên tục như mảng động; các ô bị thay đổi có thể nằm **rải rác** ở hai bảng.

## 6. Ví dụ chèn bốn khóa tạo chuỗi đẩy nhiều bước

Chọn hai bảng `T1`, `T2`, mỗi bảng `m=5` ô, và quy tắc:

\[
h_1(k)=k\bmod5,\qquad
h_2(k)=\left\lfloor\frac{k}{5}\right\rfloor\bmod5.
\]

Ta lần lượt chèn **1, 11, 0, 5**. Chính sách minh họa: **khóa mới luôn thử `T1` trước**; khóa bị đẩy ra sẽ chuyển sang bảng còn lại.

### Bước 1 — Chèn 1

`h1(1)=1`, `T1[1]` đang trống, nên ghi `1`.

```text
Chỉ số:    0    1    2    3    4
T1:       [·,   1,   ·,   ·,   ·]
T2:       [·,   ·,   ·,   ·,   ·]
```

### Bước 2 — Chèn 11

`h1(11)=1`. Ô `T1[1]` đang chứa `1`:

1. Ghi `11` vào `T1[1]`, đẩy `1` ra.
2. Khóa `1` có `h2(1)=0`; `T2[0]` trống, ghi `1`.

```text
Chỉ số:    0    1    2    3    4
T1:       [·,  11,   ·,   ·,   ·]
T2:       [1,   ·,   ·,   ·,   ·]
```

### Bước 3 — Chèn 0

`h1(0)=0`, `T1[0]` trống. Ghi `0`:

```text
Chỉ số:    0    1    2    3    4
T1:       [0,  11,   ·,   ·,   ·]
T2:       [1,   ·,   ·,   ·,   ·]
```

### Bước 4 — Chèn 5 và quan sát chuỗi dời

Khóa `5` có `h1(5)=0`, nhưng `T1[0]` chứa `0`. Các bước:

| Lượt | Khóa cần đặt | Vị trí được thử | Khóa bị đẩy | Kết quả tạm thời |
| ---: | ---: | --- | ---: | --- |
| 1 | 5 | `T1[0]` | 0 | `T1[0]=5` |
| 2 | 0 | `T2[h2(0)=0]` | 1 | `T2[0]=0` |
| 3 | 1 | `T1[h1(1)=1]` | 11 | `T1[1]=1` |
| 4 | 11 | `T2[h2(11)=2]` | Không có | `T2[2]=11`, chèn thành công |

```text
Trạng thái cuối:

Chỉ số:    0    1    2    3    4
T1:       [5,   1,   ·,   ·,   ·]
T2:       [0,   ·,  11,   ·,   ·]

Đường di chuyển:
   5 → T1[0] → đẩy 0
   0 → T2[0] → đẩy 1
   1 → T1[1] → đẩy 11
  11 → T2[2] → ô trống
```

Sau khi chèn, mọi khóa vẫn có mặt đúng một lần. Ví dụ `11` chuyển từ `T1[h1(11)=1]` sang `T2[h2(11)=2]` — cả hai đều hợp lệ.

**Nhận xét:** `T2[h2(5)=1]` vốn trống; một chiến lược chủ động kiểm tra cả hai ứng viên của khóa mới có thể đặt `5` vào `T2[1]` mà không cần chuỗi đẩy trên. Ví dụ cố ý **luôn bắt đầu ở `T1`** để thấy cách chuỗi di chuyển phát sinh; số lần di chuyển phụ thuộc chính sách chèn, không chỉ vào tập khóa.

### 6.1. Đếm đúng số khóa và hệ số tải

Hai bảng có tổng `2m=10` ô, chứa `n=4` khóa. Hệ số tải theo **toàn bộ sức chứa** là:

\[
\alpha_{\text{total}}=\frac{n}{2m}=\frac{4}{10}=0{,}4.
\]

Không được nhầm `4/5=0{,}8` với tỷ lệ sử dụng cả hai bảng: đó là `n/m` nếu `m` chỉ kích thước **mỗi bảng**, không phải tổng số slot.

## 7. Giả mã chèn với giới hạn số lần đẩy

Nếu cứ tiếp tục đẩy khóa mãi, thuật toán có thể rơi vào chu trình. Do đó một thiết kế thực tế cần giới hạn `MAX_KICKS` hoặc phát hiện chu trình và thực hiện **rehash/rebuild**.

```text
INSERT_NEW(k):
    yêu cầu k chưa tồn tại
    lưu trạng thái cần thiết để có thể phục hồi nếu chèn thất bại

    carry = k
    side = 1

    lặp tối đa MAX_KICKS lượt:
        i = h1(carry) nếu side = 1, ngược lại h2(carry)

        nếu T[side][i] trống:
            T[side][i] = carry
            size = size + 1
            return SUCCESS

        trao đổi carry và T[side][i]
        side = bảng còn lại

    phục hồi trạng thái hoặc đưa tất cả khóa đang có vào bộ nhớ tạm
    REHASH với vị trí ứng viên mới, bao gồm khóa cần chèn
```

**Giải thích biến `carry`:** nó luôn là khóa **đang không có chỗ trong hai bảng tại thời điểm hiện tại**. Khi trao đổi với ô đã bận, khóa trong ô bị đẩy ra trở thành `carry` mới; khóa vừa được đặt không bị mất.

**Quan trọng về tính nguyên tử:** nếu đạt giới hạn dời khóa, trạng thái tạm thời có thể đã ghi đè nhiều ô. Không được đơn giản ném lỗi và bỏ qua `carry`, vì khi đó một khóa đang có có thể bị mất. Có hai hướng:

1. **Rollback:** lưu những thay đổi cần thiết và phục hồi các ô ban đầu trước khi báo thất bại.
2. **Rebuild:** gom đầy đủ các khóa–giá trị sống, kể cả khóa đang bị đẩy và khóa mới, rồi xây bảng mới; chỉ công bố bảng mới khi thành công.

Với map thật, khi chèn một khóa **đã tồn tại**, cần **kiểm tra hai ô ứng viên trước** rồi cập nhật giá trị, không tạo bản sao trùng khóa và không tăng `size`.

## 8. Cài đặt Python giáo dục: hai bảng và rollback khi không chèn được

Lớp dưới đây lưu **set các số nguyên không âm**, không lưu value, để tập trung vào bất biến vị trí và di chuyển. Hai hàm `h1/h2` cố ý đơn giản; lớp **không tự rehash**, mà phục hồi trạng thái và báo lỗi khi chuỗi đẩy vượt giới hạn. Phần tiếp theo sẽ trình bày cách hoàn thiện bằng rebuild.

```python
class CuckooIntSet:
    _EMPTY = object()

    def __init__(self, slots_per_table=5):
        if slots_per_table < 2:
            raise ValueError("Mỗi bảng cần ít nhất 2 slot")
        self.m = slots_per_table
        self.t1 = [self._EMPTY] * self.m
        self.t2 = [self._EMPTY] * self.m
        self.size = 0

    def _check_key(self, key):
        if type(key) is not int or key < 0:
            raise TypeError("Ví dụ chỉ hỗ trợ int không âm")

    def h1(self, key):
        return key % self.m

    def h2(self, key):
        return (key // self.m) % self.m

    def contains(self, key):
        self._check_key(key)
        return (
            self.t1[self.h1(key)] == key
            or self.t2[self.h2(key)] == key
        )

    def add(self, key):
        self._check_key(key)
        if self.contains(key):
            return False

        # Giữ bản chụp để không mất khóa nếu chuỗi đẩy thất bại.
        before_t1 = self.t1[:]
        before_t2 = self.t2[:]

        carry = key
        side = 0                       # Bắt đầu ở T1.
        max_kicks = 2 * self.m

        for _ in range(max_kicks):
            table = self.t1 if side == 0 else self.t2
            index = self.h1(carry) if side == 0 else self.h2(carry)

            if table[index] is self._EMPTY:
                table[index] = carry
                self.size += 1
                return True

            table[index], carry = carry, table[index]
            side = 1 - side            # Chuyển sang bảng còn lại.

        # Phục hồi, không đánh rơi khóa cũ và không tăng size.
        self.t1 = before_t1
        self.t2 = before_t2
        raise RuntimeError(
            "Không đặt được khóa với cấu hình hash hiện tại; cần rehash"
        )

    def discard(self, key):
        self._check_key(key)
        i = self.h1(key)
        if self.t1[i] == key:
            self.t1[i] = self._EMPTY
            self.size -= 1
            return True

        j = self.h2(key)
        if self.t2[j] == key:
            self.t2[j] = self._EMPTY
            self.size -= 1
            return True
        return False

    def snapshot(self):
        def visible(table):
            return [
                None if value is self._EMPTY else value
                for value in table
            ]
        return visible(self.t1), visible(self.t2)

    def check_invariants(self):
        keys = set()
        for i, key in enumerate(self.t1):
            if key is self._EMPTY:
                continue
            assert self.h1(key) == i
            assert key not in keys
            keys.add(key)

        for i, key in enumerate(self.t2):
            if key is self._EMPTY:
                continue
            assert self.h2(key) == i
            assert key not in keys
            keys.add(key)

        assert len(keys) == self.size


s = CuckooIntSet(5)
for key in (1, 11, 0, 5):
    assert s.add(key)
    s.check_invariants()

print(s.snapshot())
# ([5, 1, None, None, None], [0, None, 11, None, None])

print(s.contains(11))   # True
print(s.contains(99))   # False
print(s.add(11))        # False: không thêm khóa trùng
print(s.discard(0))     # True
print(s.discard(0))     # False: đã không còn khóa đó
s.check_invariants()
```

Trong `snapshot()`, `None` chỉ dùng để **in ô trống**; tập không chấp nhận `None` làm khóa. Marker nội bộ `_EMPTY` được so sánh bằng **danh tính `is`**, tránh nhầm với một khóa hợp lệ.

### 8.1. Cố ý tạo tình huống không thể chứa cả ba khóa

Với `m=5` và các hàm của ví dụ, ba khóa `0`, `25`, `50` đều chỉ có **hai vị trí ứng viên** `T1[0]` hoặc `T2[0]`:

```python
small = CuckooIntSet(5)
assert small.add(0)
assert small.add(25)

before = small.snapshot()
try:
    small.add(50)
except RuntimeError as error:
    print(type(error).__name__)  # RuntimeError

assert small.snapshot() == before
assert small.size == 2
assert small.contains(0)
assert small.contains(25)
assert not small.contains(50)
small.check_invariants()
```

Đây là ví dụ **bố trí không khả thi** tại hai hàm băm hiện tại, chứ không phải do bảng tổng thể đã đầy: tổng cộng vẫn có 10 ô và trước khi thử khóa thứ ba chỉ dùng hai ô. **Tải thấp không đảm bảo mọi tập khóa đều chèn được**.

### 8.2. Giới hạn của mã minh họa

- `h1(k)=k%m` và `h2(k)=(k//m)%m` **không đủ độc lập**, không kháng đầu vào cố ý gây va chạm. Chỉ dùng để theo dõi bằng tay.
- Bản chụp `before_t1` và `before_t2` tốn thêm `O(m)` bộ nhớ và thời gian **cho mỗi lần chèn**, nên **không đạt chi phí chèn kỳ vọng `O(1)`** của một cài đặt cuckoo hashing được tối ưu. Đây là lựa chọn có chủ ý để đảm bảo rollback dễ hiểu.
- Chỉ giới hạn `2m` lần đẩy: nó có thể dừng một chuỗi dài **dù tồn tại bố trí hợp lệ**. Khi gặp giới hạn, một bản sản xuất cần thử chiến lược khác, rehash hoặc báo lỗi có kiểm soát.
- Không có hỗ trợ phát triển table, xóa thu hẹp, concurrency, iterator, lưu giá trị map hay cơ chế chống tấn công hash.
- Nếu dùng khóa kiểu đối tượng trong map thực, phải bảo đảm **hash và equality nhất quán** và di chuyển cả mục `(key,value)`, không chỉ khóa.

## 9. Nhìn bằng đồ thị: khóa là cạnh nối hai vị trí

Một cách hiểu sâu hơn của cuckoo hashing là **đồ thị lưỡng phân** (*bipartite graph*):

- Mỗi slot `T1[i]` là một đỉnh ở phía trái.
- Mỗi slot `T2[j]` là một đỉnh ở phía phải.
- Mỗi khóa `k` là một **cạnh nối** `T1[h1(k)]` với `T2[h2(k)]`.
- Lưu khóa `k` tại một ô tương đương **gán cạnh đó cho một trong hai đỉnh đầu mút**, với mỗi đỉnh giữ tối đa một cạnh.

```text
Phía T1                         Phía T2

   T1[0] ─── khóa 0 ────────── T2[0]
      │                         │
      └────── khóa 5 ─────── T2[1]

   T1[1] ─── khóa 1 ────────── T2[0]
      │
      └────── khóa 11 ─────── T2[2]
```

Chuỗi đẩy khóa có thể xem là **đảo lựa chọn đầu mút** của các cạnh trên một đường đi cho tới khi gặp đỉnh chưa giữ khóa.

### 9.1. Khi nào bố trí là không thể?

Nếu một nhóm gồm `r` khóa chỉ có thể dùng chung tổng cộng `s` vị trí ứng viên **khác nhau**, mà `r>s`, chắc chắn không thể chứa hết nhóm. Ví dụ ba khóa `0,25,50` có đúng hai vị trí ứng viên nên `r=3>s=2`.

Trong mô hình đồ thị hai bảng, mỗi thành phần liên thông chỉ có thể sắp các cạnh vào các đỉnh nếu cấu trúc đáp ứng điều kiện phù hợp; đặc biệt, một thành phần có **nhiều cạnh hơn số đỉnh** thì chắc chắn bất khả thi. Với đồ thị giả vô hướng không có các ràng buộc khác ngoài “mỗi cạnh chọn một đầu mút, mỗi đỉnh giữ một cạnh”, điều kiện mỗi thành phần có **không quá một chu trình độc lập** là đủ cho một cách đặt.

**Phân biệt hai tình huống:**

- **Chuỗi đẩy của một thuật toán bị lặp:** chính sách chọn vị trí có thể đi vòng và không tiến triển.
- **Không tồn tại bất kỳ cách đặt hợp lệ nào:** các vị trí ứng viên bị ràng buộc quá chặt.

Một **chu trình đơn trong đồ thị không nhất thiết khiến bảng bất khả thi**: các cạnh của chu trình có thể được gán lần lượt cho những đỉnh tương ứng. Không được kết luận “hễ thấy chu trình là bắt buộc thất bại”. Một chiến lược tìm đường tăng (*augmenting path*) hoặc lựa chọn dời khác có thể thành công dù cách đẩy ban đầu bị giới hạn.

## 10. Hồi phục sau chuỗi đẩy thất bại: rehash và rebuild

Khi số lần dời vượt ngưỡng, một cài đặt cuckoo động thường:

1. Thu thập **toàn bộ mục đang có** và mục mới chưa chèn được. Với map, giữ cả `key` lẫn `value`.
2. Chọn **hai hàm băm mới** hoặc seed mới; tùy chính sách có thể tăng kích thước bảng.
3. Tạo hai bảng mới và lần lượt đặt các mục theo cặp vị trí ứng viên mới.
4. Nếu thất bại tiếp, thử lại với seed/capacity khác trong **giới hạn số lần được thiết kế**.
5. Chỉ công bố bảng mới khi tất cả mục được đặt thành công, để thao tác lỗi không làm mất trạng thái đang dùng.

```mermaid
flowchart TD
    A[Chèn khóa mới] --> B{Một ô ứng viên trống?}
    B -->|Có| C[Đặt khóa và kết thúc]
    B -->|Không| D[Đuổi khóa theo chuỗi dời]
    D --> E{Gặp ô trống?}
    E -->|Có| C
    E -->|Không, quá giới hạn| F[Phục hồi hoặc gom đầy đủ mục sống]
    F --> G[Đổi hash seed và/hoặc tăng capacity]
    G --> H[Rebuild vào bảng mới]
    H --> I{Đặt được tất cả?}
    I -->|Có| J[Công bố bảng mới]
    I -->|Không| K[Thử seed/kích thước khác hoặc báo lỗi có kiểm soát]
```

**Rehash không chỉ là sao chép nguyên vị trí cũ.** Khi hash function hoặc `m` thay đổi, vị trí `h1(k)` và `h2(k)` có thể thay đổi. Mọi mục phải được **tính lại vị trí ứng viên** và đặt theo bất biến của bảng mới.

### 10.1. Chi phí của rebuild

Một lần rebuild có thể phải:

- Khởi tạo `2m'` slot mới: `O(m')`.
- Duyệt các mục cũ và chèn lại `n` mục: chi phí tùy số lần dời và khả năng thành công.
- Giữ bảng cũ và bảng mới đồng thời: tạo **đỉnh bộ nhớ** cao hơn trạng thái ổn định.

Trong mô hình ngẫu nhiên phù hợp và tải đủ thấp, phân tích trung bình có thể cho tổng chi phí rebuild được phân bổ theo chuỗi chèn. Tuy nhiên, **không thể hứa mọi lần rebuild đều thành công ở lần đầu**, và không thể lấy kết quả kỳ vọng đó áp dụng cho hàm băm yếu hoặc khóa do đối thủ chủ động chọn.

### 10.2. Khi nào cần thay seed, khi nào cần tăng bảng?

Nếu các khóa có chung hai vị trí vì hàm băm kém, **đổi seed hoặc họ hàm băm** có thể thay đổi cấu trúc va chạm. Nếu bảng đang gần ngưỡng tải của biến thể, **tăng số slot** giúp cải thiện xác suất tồn tại cách đặt.

Trên thực tế thường kết hợp cả hai. Nếu bị ràng buộc về bộ nhớ, có thể thử seed mới trước; nếu đã nhiều lần thất bại hoặc tải lớn, cần tăng capacity hay chuyển chiến lược. Phải giới hạn số lần retry hoặc có cơ chế báo lỗi để tránh treo ứng dụng.

## 11. Hệ số tải của cuckoo hashing: tính theo tổng số ô

Với **hai bảng mỗi bảng `m` slot**, số slot vật lý là `2m`. Định nghĩa rõ:

\[
\alpha=\frac{n}{2m}.
\]

Đây là hệ số tải tính theo **tổng capacity**; một số tài liệu chọn `m` làm **tổng số slot** hoặc dùng `n/m` khi `m` là số slot của một bảng. Khi so sánh con số, phải kiểm tra **mẫu số** trước.

| `n` khóa | `m` slot mỗi bảng | Tổng slot | `α=n/(2m)` |
| ---: | ---: | ---: | ---: |
| 4 | 5 | 10 | 0,40 |
| 6 | 8 | 16 | 0,375 |
| 8 | 10 | 20 | 0,40 |
| 9 | 10 | 20 | 0,45 |

### 11.1. Vì sao không được lấp đầy tới 100%?

Khác linear probing có thể còn slot trống ở vài nơi, cuckoo hashing chỉ cho mỗi khóa **hai vị trí ứng viên**. Một thành phần va chạm có thể không thể bố trí được **ngay khi toàn bảng còn nhiều ô trống**. Khi tải tăng, xác suất gặp những cụm ràng buộc quá chặt cũng tăng.

Với **băm cuckoo cổ điển hai lựa chọn, hai bảng, hàm băm đủ ngẫu nhiên và không có stash/bucket mở rộng**, ngưỡng tải khả thi điển hình nằm **gần 50% tổng slot** trong mô hình lý thuyết khi kích thước lớn. Con số này **không phải ngưỡng áp dụng cứng cho mọi implementation**: hash thực tế, chính sách giới hạn dời, kỹ thuật chọn đường dời và các biến thể ảnh hưởng tỷ lệ chèn thành công.

Nếu cần mức sử dụng cao hơn, có thể cân nhắc **thêm lựa chọn hash**, **bucket nhiều ô** hoặc **stash** nhỏ, mỗi cách lại đổi bất biến và độ phức tạp.

### 11.2. Tải thấp vẫn có thể thất bại

Ví dụ ba khóa cùng hai vị trí ứng viên với mười slot tổng thể chỉ cần tải `3/10=0{,}3`, nhưng vẫn **không có cách đặt** cho cả ba. Vì thế không thể dùng riêng `α` để đảm bảo thành công: chất lượng phân bố cặp hàm băm cũng là yếu tố thiết yếu.

## 12. Phân tích độ phức tạp

Xét bảng có `n` khóa sống, hai bảng `m` slot, giả định tính hash và so sánh khóa độ dài cố định có chi phí `O(1)`.

| Thao tác | Số ô truy cập / chi phí trong mô hình | Lưu ý |
| --- | --- | --- |
| `find(k)` | Tối đa 2 ô, **`O(1)` trường hợp xấu nhất về số ô** | Không tính hash/equality trên khóa dài |
| `contains(k)` | Tối đa 2 ô, `O(1)` về số ô | Bao gồm cả truy vấn thất bại |
| `delete(k)` | Tối đa 2 ô, `O(1)` về số ô | Không cần dời chuỗi như linear probing |
| `update(k, v)` khi khóa đã có | Tối đa 2 ô, `O(1)` về số ô | Không đổi `n` |
| Chèn khi một vị trí ứng viên trống | `O(1)` | Đặt mục trực tiếp |
| Chèn có `k` lần đẩy | `O(k+1)` | Có thể gây nhiều lần ghi rải rác |
| Chèn phải rebuild | Có thể `O(m+n)` hoặc cao hơn ở một lần | Có thể nhiều lần thử seed/capacity |
| Truy cập tất cả phần tử | Thường `O(m+n)` hoặc `O(m)` quét slot | Không có thứ tự khóa tự nhiên |

**Một thao tác chèn riêng lẻ không có bảo đảm `O(1)` trường hợp xấu nhất.** Với giả định hash độc lập phù hợp, tải nằm dưới ngưỡng an toàn và chính sách rebuild hợp lý, các phân tích lý thuyết của cuckoo hashing có thể cho **thời gian chèn kỳ vọng hoặc amortized `O(1)`**. Cần ghi rõ loại bảo đảm và giả định; một cách cài có giới hạn kick-out, rollback sao chép cả bảng hoặc retry không giới hạn có chi phí thực tế khác.

### 12.1. Bộ nhớ

Hai bảng dùng `2m` slot cộng metadata, nên bộ nhớ vùng chứa là **`O(m)`**. Nếu có thêm các mục đối tượng cấp phát riêng, hãy cộng bộ nhớ cho khóa/giá trị và con trỏ tương ứng.

Vì load factor cổ điển có thể cần giữ dưới khoảng 0,5 theo **tổng số ô**, cấu trúc có nhiều slot trống tương đối so với số khóa. Đây là đánh đổi để nhận lại số ô tra cứu cố định. Khi rebuild, bảng cũ và mới có thể đồng thời tồn tại, làm tăng bộ nhớ đỉnh.

### 12.2. So sánh với một số bảng băm khác

| Tiêu chí | Separate chaining | Linear probing | Cuckoo hai bảng |
| --- | --- | --- | --- |
| Đặt khóa | Bucket chứa nhiều mục | Dò qua chuỗi slot | Một trong hai slot ứng viên |
| Tìm khóa | Phụ thuộc độ dài bucket | Phụ thuộc số probe | Tối đa hai ứng viên |
| Chèn | Thường không phải đẩy mục của bucket khác | Tìm slot trong chuỗi dò | Có thể đẩy dây chuyền nhiều khóa |
| Xóa | Xóa mục trong bucket | Cần tombstone hoặc thuật toán dồn phù hợp | Làm trống ô chứa khóa |
| Tăng tải | Chuỗi bucket dài hơn | Cụm dò dài hơn | Dễ gặp thành phần không thể bố trí |
| Mặt trái | Metadata node/độ phân tán | Clustering, tombstone | Chuỗi dời dài, rebuild và nhiều ô dự phòng |

Không có cấu trúc nào “nhanh nhất” cho mọi workload. Nếu ứng dụng bị giới hạn độ trễ **tra cứu**, cuckoo đáng cân nhắc; nếu có chèn thường xuyên ở tải cao và cần đơn giản hóa thao tác, một biến thể bảng băm khác có thể phù hợp hơn.

## 13. Những biến thể nâng cao

### 13.1. Nhiều hơn hai hàm băm

Cho mỗi khóa `d≥3` vị trí ứng viên. Điều này có thể giảm khả năng rơi vào cấu hình không bố trí được ở cùng tải, nhưng tìm kiếm phải kiểm tra **tối đa `d` vị trí**, và chèn có nhiều lựa chọn cần quản lý hơn. Khi `d` là hằng số, số ô tra cứu vẫn `O(1)`.

### 13.2. Bucketized cuckoo hashing

Thay vì một slot mỗi vị trí, mỗi vị trí ứng viên là **bucket có `b` ô**. Khóa có thể ở một ô trong một trong các bucket ứng viên. Điều này có thể nâng mức sử dụng vùng chứa, nhưng tìm kiếm phải kiểm tra các mục trong bucket: với `d` bucket và `b` ô mỗi bucket, số vị trí kiểm tra tối đa khoảng `d×b`, nếu `d,b` cố định vẫn là hằng số.

### 13.3. Stash

Một **stash** nhỏ giữ các khóa tạm thời không thể đặt vào các vị trí chính. Tìm kiếm cần kiểm tra thêm stash (hoặc dùng cấu trúc hỗ trợ nó). Stash giúp giảm xác suất rebuild, nhưng làm tăng bộ nhớ và thay đổi giới hạn số vị trí kiểm tra.

### 13.4. Chọn đường đẩy bằng tìm kiếm

Thay vì luôn đẩy một khóa theo chuỗi duy nhất, một số implementation tìm **đường tăng** từ vị trí ứng viên tới một ô trống, có thể dùng BFS trên mạng các vị trí phụ thuộc nhau. Ý tưởng này có thể giảm số lần dời hoặc tìm một bố trí hợp lệ mà cách đẩy ngây thơ không tìm được, nhưng tốn chi phí tìm đường và metadata tạm.

Các biến thể này đều có **bất biến riêng**; không được kết luận đặc tính “chỉ kiểm tra đúng hai ô” vẫn đúng nếu thêm bucket, stash hoặc nhiều hàm băm.

## 14. Ứng dụng và cách lựa chọn

### 14.1. Tập khóa có nhiều truy vấn vắng mặt

Giả sử dịch vụ phải kiểm tra một mã định danh có nằm trong tập cấp phép hay không. Với cuckoo hai lựa chọn, kể cả mã không tồn tại, kiểm tra chỉ cần xem hai ô ứng viên. Điều này hữu ích khi cần **giới hạn số lần truy cập bộ nhớ** cho một thao tác tra cứu.

Tuy nhiên, tính hash có thể là chi phí đáng kể nếu khóa là chuỗi dài; để đảm bảo độ trễ thực tế cần đo cả tính hash, equality, truy cập cache và hoạt động đồng thời.

### 14.2. Bảng tra trong đường xử lý nhạy độ trễ

Trong các hệ thống phân loại gói tin, lọc sự kiện hay tra mã, tính dễ dự đoán của **lookup** có thể đáng giá hơn chi phí **insert** lâu hơn. Cần cân nhắc:

- Tỷ lệ tìm thành công và thất bại.
- Tần suất thêm/xóa khóa.
- Giới hạn thời gian chèn tối đa có thể chấp nhận.
- Mức RAM dự phòng và thời gian rebuild.
- Hành vi khi hash gặp đầu vào đối kháng.

### 14.3. Khi nào nên cân nhắc cấu trúc khác?

- Nếu cần duyệt khóa theo thứ tự hoặc truy vấn khoảng: **cây tìm kiếm cân bằng**.
- Nếu khóa thuộc miền số nguyên liên tục và không quá lớn: **mảng đánh dấu/bitset** có thể đơn giản hơn.
- Nếu có nhiều chèn ở tải rất cao: **chaining** hoặc một biến thể open addressing khác có thể giảm tỷ lệ rebuild.
- Nếu cần lấy phần tử có ưu tiên lớn nhất: **heap/priority queue**, không phải bảng băm đơn thuần.
- Nếu chỉ cần LIFO/FIFO: **stack/queue**, không cần hash nếu không tra cứu theo khóa.

## 15. Lỗi thường gặp khi cài cuckoo hashing

| Lỗi | Hậu quả | Nguyên tắc phòng tránh |
| --- | --- | --- |
| Chỉ kiểm tra một hash khi tìm | Bỏ sót khóa ở bảng còn lại | Luôn kiểm tra đủ các vị trí ứng viên |
| Ghi đè khóa cũ mà không giữ lại | Mất dữ liệu | Trao đổi với biến `carry` |
| Đẩy khóa cũ về lại bảng vừa rời | Có thể lặp vô hạn | Chuyển sang **vị trí thay thế** đúng |
| Không giới hạn số lần đẩy | Có thể không kết thúc | Đặt giới hạn/đánh dấu chu trình và fallback |
| Chèn thất bại nhưng không rollback/rebuild | Bảng mất một khóa | Bảo đảm phục hồi hoặc chuyển đủ mục sang bảng mới |
| Chèn lại khóa đã tồn tại | Tạo khóa trùng, sai `size` | Lookup hai vị trí trước khi thêm |
| Xóa rồi để lại khóa ở vị trí không hợp lệ | Tìm kiếm sai | Xóa đúng ô ứng viên của khóa |
| Rehash bằng cách chép nguyên mảng | Khóa sai vị trí theo hash mới | Tính lại các vị trí của mọi mục |
| Nhầm `n/m` với `n/(2m)` | So sánh load factor sai | Định nghĩa rõ `m` là mỗi bảng hay tổng |
| Coi có chu trình là chắc chắn vô nghiệm | Rebuild không cần thiết | Phân biệt đường đẩy lặp với cấu hình không thể đặt |
| Chọn hai hash phụ thuộc mạnh | Nhiều khóa tranh cùng cặp vị trí | Chọn họ hash/seed phù hợp |
| Quên mang theo giá trị map khi dời | Khóa–giá trị bị ghép sai | Di chuyển **toàn mục** `(key,value)` |
| Dùng khóa khả biến | Vị trí hash thay đổi khi khóa đổi | Giữ hash/equality ổn định |
| Truy cập đồng thời không đồng bộ | Reader thấy trạng thái chèn dở | Sử dụng thiết kế concurrent hoặc đồng bộ |

### 15.1. Thận trọng khi có nhiều luồng

Trong lúc đuổi khóa, các ô có thể thay đổi qua nhiều bước. Nếu một luồng tìm khóa trong khi luồng khác đang chèn mà **không có giao thức đồng bộ hóa**, luồng đọc có thể tạm thời không thấy khóa đang nằm trong biến `carry`, dù khóa đó đã tồn tại trước khi chèn. **Lookup hai ô không tự đồng nghĩa với thread safety**. Những triển khai concurrent cần thiết kế riêng cho tính nhất quán, khóa, cơ chế versioning hay biện pháp tương đương.

## 16. Kiểm thử và chứng minh bất biến

### 16.1. Bất biến sau thao tác thành công

Với biến thể hai bảng:

1. Mọi khóa sống xuất hiện **đúng một lần**.
2. Nếu `k` nằm ở `T1[i]`, phải có `i=h1(k)`.
3. Nếu `k` nằm ở `T2[j]`, phải có `j=h2(k)`.
4. `size` bằng số ô chứa mục sống.
5. `0≤size≤2m`.
6. Thao tác thất bại không làm mất khóa cũ hoặc để bộ nhớ ở trạng thái nửa chèn dở.

### 16.2. Kiểm thử kết quả với tập tham chiếu

```python
def test_basic_cuckoo():
    s = CuckooIntSet(5)
    reference = set()

    for key in (1, 11, 0, 5):
        assert s.add(key) == (key not in reference)
        reference.add(key)
        s.check_invariants()

    for key in (0, 1, 5, 11, 20):
        assert s.contains(key) == (key in reference)

    for key in (11, 0):
        assert s.discard(key) == (key in reference)
        reference.discard(key)
        s.check_invariants()

    assert s.size == len(reference)


test_basic_cuckoo()
```

Mã kiểm thử giả định lớp `CuckooIntSet` đã được định nghĩa trong cùng chương trình. Cũng nên thử các nhóm khóa có cùng cặp hash để xác nhận **lỗi chèn dẫn tới rollback đúng**, thay vì làm mất phần tử.

### 16.3. Các trường hợp biên

- Tập rỗng: tìm/xóa khóa chưa có.
- Một khóa: thêm rồi tìm, xóa, thêm lại.
- Hai khóa cùng vị trí `h1` nhưng khác `h2`.
- Ba khóa chỉ tranh đúng hai ô ứng viên.
- Chuỗi đẩy chạm đúng giới hạn.
- Khóa đã tồn tại được thêm lần nữa: không tăng `size`.
- Khóa gây chuỗi đẩy rồi chèn thành công: mọi khóa cũ vẫn tồn tại.
- Rehash với seed/capacity mới: mọi mục phải tìm được theo hai hash mới.
- Map có giá trị `None`/`0`/chuỗi rỗng: không được nhầm với marker ô trống.
- Với ứng dụng concurrent, kiểm tra hợp đồng đồng bộ hóa và trạng thái trong khi rebuild.

## 17. Bài tập tự kiểm tra

**Bài 1 — Hai vị trí.** Với `m=7`, `h1(k)=k mod 7` và `h2(k)=⌊k/7⌋ mod 7`, hãy tính hai vị trí ứng viên cho khóa `10, 17, 24, 31`. Khóa có thể nằm ngoài hai vị trí đó không?

**Bài 2 — Theo dấu chuỗi đẩy.** Dùng `m=5`, `h1(k)=k mod 5` và `h2(k)=⌊k/5⌋ mod 5`. Lần lượt chèn `1, 11, 0, 5`, luôn bắt đầu tại `T1`. Ghi trạng thái bảng sau mỗi lần chèn và chỉ ra bốn bước dời ở lần cuối.

**Bài 3 — Tìm và xóa.** Trên bảng cuối của Bài 2, cần kiểm tra các ô nào để tìm `11`? Nếu xóa `0`, phải thay đổi ô nào? Có cần tombstone không?

**Bài 4 — Bố trí không khả thi.** Với `m=5`, ba khóa `0,25,50` có chung hai vị trí ứng viên nào? Vì sao bảng có 10 slot vẫn không chứa được cả ba?

**Bài 5 — Hệ số tải.** Hai bảng, mỗi bảng có 1.024 slot và tổng cộng 850 khóa. Tính `α_total` theo tổng slot. Nếu một tài liệu khác dùng `850/1024`, khác biệt nằm ở cách định nghĩa mẫu số nào?

**Bài 6 — Chu trình và vô nghiệm.** Hãy giải thích vì sao gặp lại một vị trí trong quá trình đẩy không tự chứng minh không tồn tại cách đặt khác. Phân biệt điều kiện “đường đẩy bị lặp” với nhóm `r` khóa chỉ có `s<r` ô ứng viên.

**Bài 7 — Độ phức tạp.** Vì sao số vị trí tra cứu của cuckoo hashing hai bảng là `O(1)`, nhưng lần chèn riêng lẻ vẫn có thể rất chậm? Nêu các giả định cần để phát biểu thời gian chèn kỳ vọng/amortized.

**Bài 8 — Rehash an toàn.** Một lần chèn đã đẩy ba khóa nhưng chưa tìm được ô trống. Liệt kê những dữ liệu phải bảo toàn trước khi xây lại bảng và giải thích tại sao chỉ sao chép các ô hiện đang còn khóa trong hai bảng có thể làm mất một khóa.

**Bài 9 — Cuckoo map.** Mở rộng lớp `CuckooIntSet` thành `CuckooIntMap` lưu cả giá trị. Viết đặc tả cho `put` khi khóa đã có, `get` khi khóa vắng mặt và cách dời cặp `(key,value)`.

**Bài 10 — Lựa chọn cấu trúc.** So sánh ba workload: (a) đọc nhiều, chèn rất ít và cần số ô tìm kiếm có giới hạn; (b) cập nhật dồn dập ở tải cao; (c) cần truy vấn khóa nằm trong khoảng. Nêu cấu trúc phù hợp và lý do.

### Gợi ý đáp án chọn lọc

- **Bài 1:** `10→(T1[3],T2[1])`; `17→(T1[3],T2[2])`; `24→(T1[3],T2[3])`; `31→(T1[3],T2[4])`.
- **Bài 2:** cuối cùng `T1=[5,1,·,·,·]`, `T2=[0,·,11,·,·]`; các khóa bị đẩy lần lượt là `0,1,11`.
- **Bài 3:** tìm `11` thử `T1[1]` rồi `T2[2]`; xóa `0` ở `T2[0]`, không cần tombstone.
- **Bài 4:** tất cả chỉ được ở `T1[0]` hoặc `T2[0]`; ba khóa tranh hai ô.
- **Bài 5:** `α_total=850/(2×1024)≈0{,}415`; `850/1024≈0{,}830` dùng `m` là số slot **mỗi bảng** chứ không phải tổng slot.

## 18. Ghi nhớ

**Băm cuckoo** giữ bất biến mỗi khóa chỉ nằm trong **một số ít vị trí ứng viên**, ví dụ `T1[h1(k)]` hoặc `T2[h2(k)]`. Nhờ đó **tìm kiếm và xóa** chỉ cần kiểm tra tối đa hai ô trong mô hình hai bảng, không phải duyệt bucket hoặc chuỗi linear probing. **Chèn** có thể tạo chuỗi đẩy khóa qua lại; gặp chuỗi lặp hoặc vượt giới hạn cần **rollback, thử đường dời khác hoặc rehash** mà không đánh rơi khóa cũ. Một cách đặt có thể bất khả thi dù bảng còn nhiều ô trống, vì các khóa tranh cùng vị trí ứng viên. Tốc độ chèn kỳ vọng, hệ số tải an toàn, chi phí bộ nhớ và ngưỡng rebuild phụ thuộc **họ hàm băm, chính sách dời và biến thể cuckoo cụ thể**. Hãy chọn cuckoo khi lợi ích của việc **giới hạn số vị trí tra cứu** xứng đáng với độ phức tạp của chèn và tái cấu trúc bảng.
