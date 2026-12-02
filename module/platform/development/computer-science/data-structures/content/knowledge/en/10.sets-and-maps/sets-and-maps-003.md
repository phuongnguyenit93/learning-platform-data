# Thêm mới, cập nhật, tra cứu và xóa theo khóa

> **Chương:** Tập hợp và ánh xạ  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Khi quản lý điểm của học sinh, trạng thái đơn hàng hoặc danh sách mã đã xử lý, ta thường cần trả lời các câu hỏi: “Khóa này đã tồn tại chưa?”, “Giá trị tương ứng là gì?”, “Nếu khóa đã có thì sửa thế nào?”, “Nếu muốn bỏ một khóa, kết quả sau thao tác phải ra sao?”. Đó là những câu hỏi cốt lõi của **tập hợp** (*set*) và **ánh xạ** (*map*, *dictionary*).

Thao tác “thêm mới” **không nhất thiết giống** thao tác “cập nhật”, và cả hai cũng khác thao tác “thêm hoặc ghi đè” (*upsert*). Một API có thể từ chối khóa trùng; API khác âm thầm ghi đè; API thứ ba trả về tín hiệu cho biết khóa đã tồn tại. Nếu không hiểu rõ hợp đồng, chương trình có thể mất dữ liệu hoặc không phân biệt được giá trị vắng mặt với giá trị hợp lệ bằng `None`.

Trong học phần `COMPUTER_SCIENCE_DATA_STRUCTURES`, nội dung này nối kết cấu trúc mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Mục tiêu của bài là **đặc tả đúng bốn thao tác theo khóa**, hiểu bất biến biểu diễn, phân tích thời gian/bộ nhớ và chọn giữa bảng băm, cây cân bằng, mảng sắp xếp hoặc đánh địa chỉ trực tiếp.

## 1. Tập hợp và ánh xạ khác nhau ở điều gì?

### 1.1. Tập hợp: chỉ quan tâm một khóa có thuộc tập hay không

Một tập hợp `S` là một tập các phần tử **khác nhau**. Thao tác cốt lõi là:

```text
contains(S, key)  → true hoặc false
add(S, key)       → đưa key vào tập
remove(S, key)    → loại key khỏi tập
```

Ví dụ:

```text
S = {"CS101", "CS102", "CS103"}

contains(S, "CS102") = true
contains(S, "CS999") = false

add(S, "CS102")
S vẫn là {"CS101", "CS102", "CS103"}
```

Thêm một khóa đã có **không tạo thêm phần tử trùng**. Tập hợp là lựa chọn tốt khi câu hỏi cần trả lời chỉ là **“có hay không?”**, chẳng hạn danh sách tài khoản đã đăng nhập hoặc tập đỉnh đã thăm của một thuật toán đồ thị.

### 1.2. Ánh xạ: một khóa xác định một giá trị

Một ánh xạ `M` là một ánh xạ *từng phần* từ tập khóa `K` sang tập giá trị `V`:

\[
M: K \rightharpoonup V.
\]

Tại một thời điểm, mỗi khóa **đang tồn tại** được liên kết với **đúng một giá trị**. Một ánh xạ có thể được biểu diễn dưới dạng các cặp:

```text
M = {
    "CS101": 25,
    "CS102": 30,
    "CS103": 18
}
```

Ở đây `"CS101"` là **khóa**, còn `25` là **giá trị**. Khóa là đối tượng dùng để xác định mục cần thao tác; giá trị là dữ liệu mà mục lưu. Hai khóa khác nhau **có thể** có cùng giá trị:

```text
"CS101" → 25
"CS104" → 25
```

Khóa phải duy nhất **trong ánh xạ**, nhưng **giá trị không bắt buộc duy nhất**.

### 1.3. Miền xác định và độ dài

Ký hiệu `dom(M)` là tập các khóa mà ánh xạ đang lưu:

\[
\operatorname{dom}(M)=\{k\in K\mid M(k)\text{ được xác định}\}.
\]

Số mục của map là `n = |dom(M)|`. Một khóa có thể thuộc tập khóa khả dĩ `K` nhưng **chưa nằm trong** `dom(M)`. Khi ấy thao tác đọc map theo khóa phải có hợp đồng xử lý “không tìm thấy”.

**Ví dụ:** học sinh mới có thể có mã hợp lệ `"HS900"` nhưng chưa được ghi vào bảng điểm. Điều này không có nghĩa điểm của em ấy tự động bằng 0; nó có nghĩa khóa **chưa tồn tại** trong map.

| Cấu trúc | Lưu gì? | Số phần tử là gì? | Câu hỏi chính |
|---|---|---|---|
| Set `S` | Các khóa/phần tử phân biệt | `|S|` | “`k` có thuộc `S` không?” |
| Map `M` | Cặp khóa → giá trị | `|dom(M)|` | “`M[k]` là gì, nếu `k` có mặt?” |
| Multiset / multimap | Một khóa có thể đi kèm nhiều lần xuất hiện hoặc nhiều giá trị, theo API | Theo chính sách riêng | “Có bao nhiêu lần/mấy giá trị?” |

Bài này chủ yếu nói về **set và map không có khóa trùng**. Các container `multimap` hoặc cấu trúc lưu danh sách giá trị cho mỗi khóa có hợp đồng khác, không nên trộn lẫn khi phân tích.

## 2. “Theo khóa” nghĩa là xác định mục nào?

Ta cần phân biệt **khóa** và **vị trí lưu vật lý**. Trong mảng, một phần tử thường được tìm trực tiếp qua chỉ số nguyên `i`. Trong map, thao tác:

```text
lookup("CS102")
```

không yêu cầu người gọi biết mục đó đang nằm ở bucket nào, nút cây nào hoặc vị trí nào của mảng. **ADT map che giấu chi tiết biểu diễn**: chỉ đưa khóa vào, nhận kết quả hoặc tín hiệu lỗi.

### 2.1. Quy tắc bằng nhau của khóa

Để set/map hoạt động đúng, phải định nghĩa khi nào hai khóa được coi là **cùng một khóa**.

Ví dụ, nếu khóa là chuỗi phân biệt chữ hoa chữ thường:

```text
"abc"  khác "ABC"
```

Nếu hệ thống muốn coi chúng là một, phải **chuẩn hóa khóa** nhất quán trước khi ghi và tra cứu, ví dụ dùng `casefold()` cho một chính sách không phân biệt hoa/thường phù hợp. Không nên tự mặc định mọi hệ thống đều xem chúng như nhau.

Với **bảng băm**, còn có điều kiện quan trọng:

\[
a=b \implies hash(a)=hash(b).
\]

Chiều ngược lại **không bắt buộc**: hai khóa khác nhau có thể có cùng mã băm (*hash collision*). Vì vậy mã băm không phải định danh duy nhất, và thuật toán phải kiểm tra bằng nhau theo quy tắc khóa sau khi xác định nhóm ứng viên.

Với **cây tìm kiếm có thứ tự**, phép so sánh khóa phải tạo một quan hệ thứ tự nhất quán (ví dụ thứ tự toàn phần hoặc bộ so sánh phù hợp hợp đồng của container). Khóa không nên bị sửa theo cách làm thay đổi thứ tự của nó khi đang nằm trong cây.

### 2.2. Không nhầm khóa với giá trị

Giả sử:

```text
M = {
    "A": 100,
    "B": 100,
    "C": 200
}
```

Thao tác `remove(M, "B")` xóa mục có **khóa "B"**, không phải mọi mục có giá trị bằng `100`. Sau xóa:

```text
M = {"A": 100, "C": 200}
```

Nếu bài toán yêu cầu “tìm mọi mục có giá trị 100”, map bình thường **không tự có chỉ mục theo giá trị**. Có thể phải duyệt `O(n)` mục hoặc tạo thêm một chỉ mục phụ `value → tập khóa`. Chỉ mục phụ tăng bộ nhớ và phải cập nhật khi giá trị thay đổi.

## 3. Bốn thao tác cơ bản và hợp đồng của chúng

Để không mơ hồ, bài học tách **thêm mới**, **cập nhật**, **tra cứu** và **xóa** theo khóa. Một số thư viện có một thao tác gộp, nhưng khi phân tích phải nói rõ ngữ nghĩa.

Giả sử map hiện tại là `M`, khóa cần thao tác là `k` và giá trị mới là `v`.

### 3.1. Thêm mới chỉ khi khóa vắng mặt — `insert_if_absent(k, v)`

**Tiền điều kiện** cho phiên bản “chỉ thêm nếu chưa có”: `k ∉ dom(M)`.

**Hậu điều kiện** sau khi thành công:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\cup\{k\},
\quad M'[k]=v.
\]

Với mọi khóa cũ `j ∈ dom(M)`, `M'[j]=M[j]`. Không được vì thêm một khóa mà vô tình ghi đè các giá trị khác.

Ví dụ:

```text
Trước: {"A": 10, "B": 20}
insert_if_absent("C", 30)
Sau:   {"A": 10, "B": 20, "C": 30}
```

Nếu `k` **đã có**, cần chính sách rõ:

- **Từ chối** và giữ nguyên map, có thể ném lỗi.
- **Không làm gì** và trả `False` để báo không tạo mục mới.
- **Chuyển sang ghi đè** — nhưng khi ấy không còn là “insert-if-absent” thuần túy; đó là *upsert*.

### 3.2. Cập nhật giá trị của khóa đã tồn tại — `update_existing(k, v)`

**Tiền điều kiện:** `k ∈ dom(M)`.

**Hậu điều kiện:**

\[
\operatorname{dom}(M')=\operatorname{dom}(M),\quad M'[k]=v.
\]

Mọi khóa khác `j ≠ k` giữ nguyên giá trị. Đây là thao tác **thay giá trị của mục đang tồn tại**, không làm tăng số mục.

```text
Trước: {"A": 10, "B": 20}
update_existing("B", 99)
Sau:   {"A": 10, "B": 99}

|dom(M)| vẫn bằng 2
```

Nếu khóa `"B"` chưa tồn tại, một hàm *update-existing* nên báo “không tìm thấy” hoặc trả tín hiệu thất bại; **không tự tạo khóa mới**, trừ khi hợp đồng đã nói khác.

### 3.3. Gộp thêm hoặc cập nhật — `upsert(k, v)`

`Upsert` nghĩa là: khóa chưa có thì **insert**, khóa đã có thì **update**.

```text
Trước: {"A": 10}

upsert("A", 15) → {"A": 15}          # cập nhật
upsert("B", 20) → {"A": 15, "B": 20}  # thêm mới
```

Phép gán `d[k] = v` trong Python `dict` và `insert_or_assign` trong C++ `std::map` / `std::unordered_map` (C++17 trở lên) có ngữ nghĩa rất gần với upsert.

**Chú ý ngôn ngữ API:** tên `dict.update(...)` của Python **không** có nghĩa “chỉ sửa khóa đã tồn tại”; nó **gộp thêm hoặc thay các cặp** từ dữ liệu đầu vào, tức có thể tạo khóa mới. Vì vậy phải hiểu ngữ nghĩa từng API thay vì suy từ tên hàm.

### 3.4. Tra cứu — `lookup(k)`

Tra cứu lý tưởng **không thay đổi ánh xạ**:

```text
lookup(M, k):
    nếu k thuộc dom(M):
        trả về (found=True, value=M[k])
    nếu không:
        trả về (found=False, ...)
    không thay đổi M
```

Một API khác có thể ném `KeyError` khi vắng mặt, hoặc trả một giá trị mặc định. Nhưng phải phân biệt **giá trị được lưu thật** với **giá trị chỉ được tạo ra để báo không tìm thấy**.

Ví dụ:

```text
M = {"A": None}

lookup("A")  → có khóa, giá trị None
lookup("B")  → không có khóa
```

Nếu dùng cách `M.get(k) is None` để suy ra “không tồn tại”, ta sẽ nhầm hai trường hợp này.

### 3.5. Xóa — `erase(k)`

Nếu `k ∈ dom(M)`, xóa thành công tạo ánh xạ mới với:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\setminus\{k\}.
\]

Mọi mục có khóa khác `k` giữ nguyên giá trị logic. Số mục giảm đúng một. Một số API trả lại **giá trị đã xóa**, số lượng mục bị xóa, hoặc boolean thành công.

Nếu khóa vắng mặt, có hai hợp đồng thông dụng:

- **Xóa nghiêm ngặt:** báo lỗi, ví dụ `del d[k]` và `set.remove(k)` trong Python.
- **Xóa nếu có:** không làm gì, ví dụ `set.discard(k)` hoặc `dict.pop(k, default)`.

Trong map không có khóa trùng, một lần xóa theo khóa thành công loại **tối đa một mục**.

### 3.6. Bảng so sánh bốn nhóm thao tác

| Thao tác | Khóa phải có trước? | Khi thành công, số mục `n` | Có thay giá trị cũ? |
|---|---|---|---|
| Insert-if-absent | **Không** | Tăng 1 | Không |
| Update-existing | **Có** | Không đổi | Có, tại đúng khóa |
| Upsert | Không bắt buộc | Tăng 1 nếu mới, không đổi nếu đã có | Có thể |
| Lookup | Không bắt buộc | Không đổi | Không |
| Erase | Thường có nếu dùng phiên bản nghiêm ngặt | Giảm 1 nếu tìm thấy | Loại bỏ mục |
| Contains-key | Không bắt buộc | Không đổi | Không |

Với **set**, không có “giá trị gắn với khóa” riêng, nên “cập nhật một phần tử theo khóa” không phải phép nguyên thủy như map. Nếu muốn đổi khóa `a` thành `b`, thường phải loại `a` rồi thêm `b`, đồng thời xử lý trường hợp `b` đã tồn tại.

## 4. Ví dụ theo dõi trạng thái từng bước

Giả sử một map lưu số lượng tồn kho theo mã sản phẩm:

```text
inventory = {
    "P01": 8,
    "P02": 3
}
```

Cùng một tập thao tác sẽ cho kết quả khác nhau tùy hợp đồng:

| Thao tác | Trạng thái sau (nếu thành công) | Kết quả |
|---|---|---|
| `insert_if_absent("P03", 5)` | `{P01:8, P02:3, P03:5}` | Thêm mới, `n=3` |
| `insert_if_absent("P01", 99)` | Giữ nguyên | Khóa trùng: từ chối hoặc trả `False` |
| `update_existing("P02", 7)` | `{P01:8, P02:7, P03:5}` | Sửa giá trị cũ, `n=3` |
| `lookup("P02")` | Giữ nguyên | Trả `7` |
| `lookup("P99")` | Giữ nguyên | Báo không có khóa |
| `upsert("P04", 10)` | Thêm `P04:10` | `n=4` |
| `upsert("P01", 6)` | Thay `P01:6` | `n=4` |
| `erase("P03")` | Bỏ `P03` | `n=3` |

Bảng diễn giải **theo thứ tự từ trên xuống**. Các thao tác tra cứu không đổi map. Khi một thao tác bị từ chối, bài học giả định nó không thay trạng thái; một API thực tế cần cam kết về ngoại lệ và tính nhất quán theo cách riêng.

### 4.1. Bất biến về số lượng

Với map không hỗ trợ khóa trùng, sau mỗi thao tác:

```text
size = số khóa khác nhau đang tồn tại
insert khóa mới thành công  → size tăng 1
update khóa đã có          → size giữ nguyên
upsert khóa cũ             → size giữ nguyên
upsert khóa mới            → size tăng 1
delete khóa đang có        → size giảm 1
lookup / contains          → size giữ nguyên
```

Đây là một trong những phép kiểm tra đầu tiên khi tự cài map hoặc set.

## 5. Python `dict`: thêm, cập nhật, đọc, xóa theo khóa

Trong Python, `dict` là kiểu ánh xạ khóa → giá trị, còn `set` lưu các phần tử duy nhất. Những ví dụ sau tập trung vào **ngữ nghĩa**, không dựa vào chi tiết bucket nội bộ của Python.

### 5.1. Ngữ nghĩa của thao tác thông dụng

| Cú pháp / phương thức | Khóa vắng mặt | Khóa đã tồn tại |
|---|---|---|
| `d[k] = v` | **Tạo** `k → v` | **Thay** giá trị thành `v` |
| `d[k]` | Ném `KeyError` | Trả giá trị |
| `d.get(k, default)` | Trả `default`, không chèn | Trả giá trị |
| `k in d` | `False` | `True` |
| `d.setdefault(k, default)` | Chèn `k → default` rồi trả `default` | Trả giá trị cũ, không ghi đè |
| `d.update(other)` | Có thể thêm khóa mới | Ghi đè khóa trùng từ `other` |
| `del d[k]` | Ném `KeyError` | Xóa khóa |
| `d.pop(k)` | Ném `KeyError` | Xóa và trả giá trị cũ |
| `d.pop(k, default)` | Trả `default` | Xóa và trả giá trị cũ |

**Quan trọng:** `d[k] = v` là **upsert**, không phải “update-existing” nghiêm ngặt. Tương tự, `setdefault` chỉ đặt mặc định **nếu chưa có**, không cập nhật giá trị cũ.

Ví dụ:

```python
scores: dict[str, int] = {}

scores["A"] = 10             # insert
scores["A"] = 20             # update
assert len(scores) == 1      # khóa A không xuất hiện hai lần

scores.setdefault("A", 99)   # không thay giá trị A=20
scores.setdefault("B", 30)   # tạo B=30
assert scores == {"A": 20, "B": 30}

assert scores.get("missing", -1) == -1
assert "missing" not in scores

removed_value = scores.pop("B")
assert removed_value == 30
assert scores == {"A": 20}
```

### 5.2. Phân biệt khóa vắng mặt với giá trị `None`

Đây là một lỗi logic rất phổ biến:

```python
profile = {"nickname": None}

assert profile.get("nickname") is None
assert profile.get("phone") is None

# Không thể kết luận hai khóa đều vắng mặt.
assert "nickname" in profile
assert "phone" not in profile
```

Có hai cách an toàn:

**Cách 1 — kiểm tra khóa:**

```python
if "nickname" in profile:
    value = profile["nickname"]  # có thể chính là None
else:
    # xử lý khóa không tồn tại
    pass
```

**Cách 2 — dùng sentinel riêng:**

```python
_MISSING = object()

value = profile.get("nickname", _MISSING)
assert value is None            # có khóa, giá trị None

value = profile.get("phone", _MISSING)
assert value is _MISSING        # không có khóa
```

Dùng một đối tượng sentinel riêng cho phép phân biệt chính xác **“không tồn tại”** với **“tồn tại và có giá trị bằng None”**. Với `pop` có giá trị mặc định cũng cần lưu ý tương tự: nếu chọn `None` làm mặc định, giá trị `None` bị xóa sẽ không phân biệt được với việc không có khóa thông qua **giá trị trả về đơn thuần**.

### 5.3. Một lớp thể hiện rõ hợp đồng insert-only / update-only / upsert

Đoạn mã sau minh họa cách xây API rõ ràng trên nền `dict`. Giá trị `None` là dữ liệu hợp lệ; khóa là chuỗi; phương thức `create` chỉ thêm mới, `replace` chỉ cập nhật khóa đã có, `put` cho phép cả hai.

```python
from __future__ import annotations


class KeyValueStore:
    def __init__(self) -> None:
        self._data: dict[str, int | None] = {}

    def __len__(self) -> int:
        return len(self._data)

    def contains(self, key: str) -> bool:
        return key in self._data

    def create(self, key: str, value: int | None) -> None:
        """Chỉ thêm khi key chưa tồn tại."""
        if key in self._data:
            raise KeyError(f"duplicate key: {key}")
        self._data[key] = value

    def replace(self, key: str, value: int | None) -> None:
        """Chỉ sửa khi key đã tồn tại."""
        if key not in self._data:
            raise KeyError(f"missing key: {key}")
        self._data[key] = value

    def put(self, key: str, value: int | None) -> bool:
        """Upsert; trả True nếu vừa tạo khóa mới."""
        created = key not in self._data
        self._data[key] = value
        return created

    def read(self, key: str) -> int | None:
        """Đọc giá trị; nếu thiếu khóa sẽ ném KeyError."""
        return self._data[key]

    def delete(self, key: str) -> int | None:
        """Xóa và trả giá trị cũ; nếu thiếu sẽ ném KeyError."""
        return self._data.pop(key)


store = KeyValueStore()
store.create("A", 10)
store.create("B", None)

assert len(store) == 2
assert store.contains("B")
assert store.read("B") is None
assert not store.contains("C")

store.replace("A", 15)
assert store.read("A") == 15
assert len(store) == 2

assert store.put("A", 20) is False   # cập nhật
assert store.put("C", 30) is True    # tạo mới
assert len(store) == 3

assert store.delete("B") is None    # đã xóa đúng khóa B
assert not store.contains("B")
assert len(store) == 2

try:
    store.create("A", 99)
except KeyError:
    pass
else:
    raise AssertionError("create phải từ chối khóa trùng")

try:
    store.replace("B", 99)
except KeyError:
    pass
else:
    raise AssertionError("replace phải từ chối khóa không tồn tại")
```

Bất biến chính của lớp là `len(store) == số khóa đang có`, khóa không trùng, và các thao tác chỉ thay đổi **đúng mục được chỉ định**. Do phương thức `create` kiểm tra `key in d` trước khi gán, đoạn mã là mô hình **đơn luồng**; thao tác “kiểm tra rồi ghi” không tự nguyên tử nếu nhiều luồng hoặc tác nhân có thể sửa cùng dữ liệu đồng thời.

Không nên coi ví dụ là thư viện lưu trữ hoàn chỉnh: nó chưa có kiểm tra kiểu runtime, đồng bộ, ghi xuống đĩa, giao dịch hay xử lý lỗi cấp phát theo ứng dụng cụ thể.

## 6. Python `set`: thêm/xóa phần tử mà không có giá trị đi kèm

Với tập hợp, khóa **chính là phần tử**. Một số thao tác thường gặp:

```python
visited: set[str] = set()

visited.add("A")
visited.add("B")
visited.add("A")             # không tạo thêm mục trùng
assert len(visited) == 2
assert "A" in visited

visited.discard("A")         # xóa nếu có
visited.discard("A")         # lần hai không báo lỗi
assert "A" not in visited

try:
    visited.remove("A")      # nghiêm ngặt: thiếu khóa
except KeyError:
    pass
else:
    raise AssertionError("remove phải ném KeyError")

visited.add("C")
assert visited == {"B", "C"}
```

| Thao tác `set` | Ý nghĩa |
|---|---|
| `s.add(x)` | Bảo đảm `x` thuộc tập; nếu đã có thì không thêm bản sao |
| `x in s` | Kiểm tra có mặt |
| `s.discard(x)` | Loại `x` nếu có, không báo lỗi khi vắng |
| `s.remove(x)` | Loại `x`; báo `KeyError` nếu vắng |
| `s.pop()` | Lấy bỏ **một phần tử bất kỳ**, không phải phần tử đầu/cuối theo thứ tự bảo đảm |
| `len(s)` | Số phần tử khác nhau |

**Đừng nhầm `set.pop()` với `stack.pop()` hoặc `queue.dequeue()`.** Set thường không hứa một thứ tự lấy cụ thể. Trong Python, `dict` giữ thứ tự chèn như một bảo đảm ngôn ngữ từ Python 3.7, nhưng **đó không phải thứ tự sắp xếp theo khóa**; `set` không bảo đảm thứ tự duyệt theo nghĩa logic.

## 7. C++: phân biệt `insert`, `insert_or_assign`, `at` và `erase`

C++ cung cấp cả `std::unordered_map` (thường dựa trên bảng băm) và `std::map` (thường dựa trên cây tìm kiếm cân bằng). Hai container có cách tổ chức khác nhau nhưng cùng tinh thần lưu **mỗi khóa duy nhất**.

Ví dụ với C++17 trở lên:

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> score;

    auto [it1, inserted1] = score.emplace("A", 10);
    assert(inserted1);
    assert(score.at("A") == 10);

    // emplace không ghi đè khi khóa A đã có.
    auto [it2, inserted2] = score.emplace("A", 99);
    assert(!inserted2);
    assert(it2->second == 10);

    // Gộp thêm hoặc thay giá trị.
    auto [it3, inserted3] = score.insert_or_assign("A", 20);
    assert(!inserted3);
    assert(score.at("A") == 20);

    auto [it4, inserted4] = score.insert_or_assign("B", 30);
    assert(inserted4);
    assert(score.size() == 2);

    // Chỉ sửa khóa có sẵn: at() báo lỗi nếu không tồn tại.
    score.at("B") = 35;
    assert(score.at("B") == 35);

    // Chỉ kiểm tra có mặt, không làm thay đổi map.
    assert(score.find("missing") == score.end());

    // Xóa theo khóa, trả số mục bị xóa (0 hoặc 1).
    assert(score.erase("A") == 1);
    assert(score.erase("A") == 0);
    assert(score.size() == 1);

    // Chú ý: score["C"] sẽ tạo khóa C với int mặc định = 0
    // nếu C chưa tồn tại. Không dùng operator[] để "đọc thử"
    // khi muốn bảo đảm thao tác tra cứu không thay đổi map.
}
```

Các phân biệt quan trọng:

- `emplace` có thể **không ghi đè** mục có khóa tương đương đã tồn tại; kết quả cho biết có chèn mới hay không.
- `insert_or_assign` thực hiện **upsert**.
- `at(key)` trả tham chiếu tới giá trị đang có hoặc ném `std::out_of_range` khi khóa vắng mặt.
- `operator[](key)` của map C++ có thể **tạo phần tử mới** khi đọc khóa vắng mặt, nếu loại giá trị hỗ trợ khởi tạo cần thiết.
- `erase(key)` trả số mục bị xóa; trong map khóa duy nhất, số đó bằng 0 hoặc 1.

Với `std::map`, các khóa được duyệt theo thứ tự so sánh; với `std::unordered_map`, không có bảo đảm duyệt theo thứ tự khóa hoặc theo thứ tự chèn. Sự khác biệt này ảnh hưởng trực tiếp đến việc chọn cấu trúc cho truy vấn theo khoảng khóa.

## 8. Vì sao cùng một API theo khóa có thể có chi phí khác nhau?

Cấu trúc set/map là **giao diện logic**. Các loại biểu diễn khác nhau mang đến chi phí khác nhau cho `contains`, `insert`, `update` và `erase`.

### 8.1. Hash map / hash set: trung bình nhanh nếu hàm băm phù hợp

Bảng băm tính mã băm của khóa, đưa khóa tới một bucket hoặc vị trí ứng viên, rồi dùng kiểm tra bằng nhau để tìm đúng mục. Ví dụ:

```text
key = "CS101"
       │
       ▼
   hash(key)
       │
       ▼
 bucket/slot ứng viên
       │
       └── so sánh khóa thật để xác định mục
```

Khi có va chạm, nhiều khóa khác nhau có thể rơi vào cùng bucket. Bảng băm cần cơ chế xử lý như **chaining** (danh sách/nhóm các mục cùng bucket) hoặc **open addressing** (thăm dò các slot ứng viên).

Với giả định hàm băm phân bố hợp lý, hệ số tải được kiểm soát và việc tính hash/so sánh khóa có chi phí hằng số, các thao tác tra cứu, thêm và xóa thường có thời gian **kỳ vọng `O(1)`**.

Nhưng trường hợp xấu nhất của bảng băm thông dụng có thể lên tới `O(n)`, chẳng hạn nhiều khóa gây va chạm hoặc phân bố băm bất lợi. Một lần **rehash** khi mở rộng bảng có thể chuyển `O(n)` mục; vì vậy thêm có thể là **khấu hao** hiệu quả chứ không bảo đảm mỗi lần thao tác đều `O(1)`.

### 8.2. Bất biến của bảng băm

Các bất biến điển hình bao gồm:

1. Mỗi khóa logic xuất hiện đúng một lần.
2. Mỗi mục có thể được tìm bằng cùng quy tắc băm/so sánh dùng khi chèn.
3. Nếu hai khóa được xem là bằng nhau, giá trị hash của chúng tương thích với quy tắc bằng nhau.
4. Trạng thái slot đang dùng, trống hoặc đã xóa được phân biệt đúng theo cơ chế xử lý va chạm.
5. Số mục logic `size` bằng số khóa đang lưu, không tự đồng nhất với số bucket/capacity.

Với **open addressing**, xóa mục có thể cần đánh dấu *tombstone* thay vì biến slot ngay thành “chưa từng dùng”, vì chuỗi thăm dò của các khóa khác có thể đi qua slot vừa xóa. Làm sai điều này sẽ khiến tra cứu báo không tồn tại dù khóa vẫn nằm trong bảng.

### 8.3. Mối liên hệ với cây cân bằng

Một **cây tìm kiếm nhị phân cân bằng** (chẳng hạn cây đỏ–đen) giữ các khóa theo thứ tự và có chiều cao `O(log n)`. Tra cứu, chèn và xóa có thể đạt `O(log n)` trong trường hợp xấu nhất nếu bất biến cân bằng được bảo đảm.

Ưu điểm so với bảng băm:

- Hỗ trợ duyệt khóa **theo thứ tự**.
- Có thể tìm khóa nhỏ nhất/lớn nhất, khóa tiền nhiệm/kế nhiệm.
- Truy vấn khóa trong một **khoảng** có thể thực hiện hiệu quả, chẳng hạn `O(log n + k)` để lấy `k` mục trong khoảng với iterator phù hợp.

Đổi lại, mỗi nút cây thường lưu các liên kết và metadata cân bằng; theo chỉ số mảng không trực tiếp, và chi phí so sánh/di chuyển theo nút có thể khác bảng băm. **Tính có thứ tự** là lợi ích thực sự khi ứng dụng cần nó, không phải chỉ để đổi `O(1)` kỳ vọng lấy `O(log n)`.

### 8.4. Mảng khóa sắp xếp và tra cứu trực tiếp

Nếu số khóa gần như không đổi, có thể lưu các cặp `(key,value)` theo thứ tự trong **mảng sắp xếp**:

- Tra cứu bằng tìm kiếm nhị phân: `O(log n)`.
- Thêm/xóa mà phải giữ thứ tự: `O(n)` vì dịch phần tử.
- Duyệt toàn bộ: `O(n)` và thường có **tính cục bộ bộ nhớ** tốt hơn cấu trúc cấp phát từng nút.

Nếu khóa là số nguyên trong miền nhỏ, liên tiếp `0..U-1`, có thể dùng **mảng đánh địa chỉ trực tiếp**:

```text
data[key]  → slot tương ứng với khóa
present[key] → trạng thái có/không có mục (nếu cần)
```

Các thao tác theo khóa có thể `O(1)`, nhưng bộ nhớ phụ thuộc **miền `U`** chứ không phải chỉ số khóa đang dùng `n`. Khi khóa cực thưa trong miền rất lớn, mảng trực tiếp lãng phí bộ nhớ; bảng băm hoặc cây có thể hợp lý hơn.

## 9. Bảng độ phức tạp và bộ nhớ

Đặt `n` là số khóa hiện có và `U` là kích thước miền khóa nguyên liên tiếp nếu dùng bảng trực tiếp. Bảng giả định thao tác hash, so sánh khóa và thao tác với một giá trị có chi phí `O(1)`; nếu khóa là chuỗi rất dài hoặc giá trị lớn cần sao chép, phải cộng thêm chi phí đó.

| Biểu diễn | Tra cứu theo khóa | Thêm mới | Cập nhật giá trị khóa đã biết | Xóa theo khóa | Bộ nhớ |
|---|---|---|---|---|---|
| **Hash map/set** | `O(1)` kỳ vọng | `O(1)` kỳ vọng, có thể rehash | `O(1)` kỳ vọng | `O(1)` kỳ vọng | `O(n)` mục và dung lượng/bucket dự phòng |
| **Cây tìm kiếm cân bằng** | `O(log n)` xấu nhất | `O(log n)` xấu nhất | `O(log n)` để tìm rồi thay | `O(log n)` xấu nhất | `O(n)` nút |
| **Mảng cặp khóa–giá trị sắp xếp** | `O(log n)` | `O(n)` xấu nhất | `O(log n)` để tìm, thay một slot | `O(n)` xấu nhất | `O(n)` nếu lưu đúng quy mô và capacity tương ứng |
| **Mảng đánh địa chỉ trực tiếp** | `O(1)` | `O(1)` trong miền có chỗ | `O(1)` | `O(1)` | `O(U)` slot hoặc bit dấu |
| **Danh sách liên kết không có chỉ mục** | `O(n)` | Có thể `O(1)` khi đã biết nơi nối, nhưng phải kiểm tra trùng khóa | `O(n)` nếu phải tìm theo khóa | `O(n)` nếu phải tìm theo khóa | `O(n)` nút + liên kết |

**Lưu ý quan trọng về “thêm mới” vào danh sách liên kết:** nếu set/map yêu cầu **khóa duy nhất**, không thể đơn giản chèn một nút trong `O(1)` rồi tuyên bố thao tác insert-if-absent đúng. Trước đó phải biết khóa chưa tồn tại (thường cần tìm tuyến tính), hoặc phải duy trì **chỉ mục bổ trợ**. Ưu thế `O(1)` của linked list chỉ áp dụng cho bước **nối nút đã biết vị trí**.

Bảng cũng cho thấy một phân biệt cốt lõi: **tìm bằng khóa** và **sửa giá trị sau khi đã có handle/nút tương ứng** là hai bài toán khác nhau. Khi tính độ phức tạp toàn thao tác theo khóa, phải tính cả bước tìm khóa.

### 9.1. Chi phí băm và so sánh khóa không phải lúc nào cũng hằng số

Với khóa nguyên kích thước máy, việc tính hash và so sánh thường có thể coi là `O(1)`. Với khóa là chuỗi dài `m` ký tự, tạo mã băm mới hoặc so sánh khi cần có thể phải xử lý nhiều ký tự, tốn tới `O(m)`. Một số runtime cache giá trị hash, nhưng không nên coi đó là bảo đảm cho mọi kiểu khóa.

Vì vậy câu “hash map tra cứu `O(1)` kỳ vọng” cần đọc đầy đủ: `O(1)` **theo số mục `n`**, **nếu chi phí xử lý khóa được xem là hằng số** và điều kiện phân bố băm phù hợp.

### 9.2. Bộ nhớ và dữ liệu giá trị

Map lưu cả khóa và giá trị, không chỉ một bit có/không. Với bảng băm, còn có bucket, khoảng trống phục vụ hệ số tải và metadata. Với cây, mỗi mục thường có nút chứa liên kết cha/con và metadata cân bằng. Với mảng sắp xếp, dữ liệu liên tiếp giảm một số overhead nhưng cập nhật có thể phải dịch nhiều mục.

Nếu giá trị là tham chiếu tới đối tượng lớn, bộ nhớ của các **đối tượng được tham chiếu** phải được tính riêng. Cấp phát trong map không nhất thiết sao chép toàn bộ nội dung đối tượng theo mọi ngôn ngữ/kiểu dữ liệu.

## 10. Tính đúng đắn: bất biến và điều kiện bảo toàn mục khác

Một API map đúng không chỉ trả ra giá trị mong đợi tại khóa `k`. Nó còn cần cam kết **không phá các mục khác**.

Với thao tác cập nhật thành công:

\[
M'[k]=v,\quad \operatorname{dom}(M')=\operatorname{dom}(M),
\]

và với mọi khóa `j≠k` có trong map:

\[
M'[j]=M[j].
\]

Với xóa thành công:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\setminus\{k\},
\]

còn giá trị của những khóa khác vẫn giữ nguyên. Đây là **frame condition**, điều kiện bảo toàn phần trạng thái không bị thao tác nhắm tới.

### 10.1. Định nghĩa trạng thái hợp lệ

Đối với map dùng bảng băm, một số bất biến logic là:

```text
size >= 0
size = số khóa phân biệt thực sự tồn tại

mọi khóa trong map có đúng một giá trị
không có hai mục được xem là cùng khóa nhưng lưu thành hai bản ghi

lookup(k) trả đúng giá trị hiện thời khi k tồn tại
lookup(k) không làm thay đổi dom(M) hoặc giá trị các mục
```

Khi dùng một cấu trúc cây, phải bổ sung bất biến thứ tự và cân bằng. Khi dùng bảng trực tiếp, phải bảo đảm chỉ khóa trong miền có chỉ số hợp lệ và bit/slot đánh dấu hiện diện khớp dữ liệu thực.

### 10.2. Trạng thái vắng mặt khác giá trị mặc định

Giả sử map lưu số lượt mua hàng:

```text
M["customer-A"] = 0
`"customer-B"` chưa tồn tại
```

Hai trạng thái có ý nghĩa kinh doanh khác nhau:

- `customer-A` **đã có hồ sơ**, với số lượt mua hiện tại bằng `0`;
- `customer-B` **chưa có hồ sơ**.

Nếu thao tác đọc trả 0 khi khóa vắng mặt, người gọi có thể dùng kết quả đó cho **phép tính**, nhưng không được kết luận khóa chắc chắn đã tồn tại. Muốn hỏi về sự tồn tại, hãy dùng `contains_key` hoặc sentinel phân biệt.

### 10.3. Thay đổi khóa khác với thay đổi giá trị

Một map tìm kiếm các mục dựa trên **khóa đã dùng để lập chỉ mục**. Đổi giá trị của khóa đang có thường không đổi vị trí logic trong tập khóa. Nhưng nếu muốn “đổi tên khóa” từ `old_key` sang `new_key`, thường phải:

1. Kiểm tra `old_key` có tồn tại.
2. Xác định chính sách nếu `new_key` đã tồn tại.
3. Tạo mục dưới khóa mới với giá trị mong muốn.
4. Xóa mục dưới khóa cũ, bảo đảm không mất dữ liệu khi xảy ra lỗi.

Đây là một chuỗi thao tác có các trạng thái trung gian. Nếu yêu cầu đổi khóa phải **nguyên tử**, một giải pháp cần giao dịch/khóa hoặc cơ chế cập nhật chuyên biệt. Không nên sửa trực tiếp trường bên trong một đối tượng khóa đang dùng để hash hoặc sắp xếp.

## 11. Khóa có thể thay đổi và các lỗi tinh vi

### 11.1. Khóa trong bảng băm cần ổn định khi đang được lưu

Trong Python, các đối tượng làm khóa `dict` hoặc phần tử `set` phải **hashable** và đáp ứng quan hệ nhất quán giữa hash và bằng nhau. Các kiểu như `int`, `str`, `tuple` chứa toàn thành phần hashable thường dùng được làm khóa. `list` và `dict` không dùng trực tiếp làm khóa vì chúng có thể thay đổi và không hashable.

```python
cache: dict[tuple[int, int], str] = {}
cache[(2, 5)] = "cell"
assert cache[(2, 5)] == "cell"

# Sai: list không phải kiểu khóa hashable trong dict.
# cache[[2, 5]] = "cell"   # TypeError: unhashable type: 'list'
```

Một đối tượng do lập trình viên tự định nghĩa có thể được dùng làm khóa nếu định nghĩa hash và equality phù hợp. **Nếu các trường ảnh hưởng đến hash/equality bị sửa sau khi chèn**, map có thể không tìm được mục dưới cùng đối tượng như trước hoặc phát sinh hành vi không đúng kỳ vọng. Thiết kế khóa **bất biến về mặt logic** là lựa chọn an toàn.

### 11.2. Va chạm hash không đồng nghĩa khóa bằng nhau

```text
hash(k1) = 42
hash(k2) = 42
k1 != k2
```

Hai mục này vẫn phải được lưu như **hai khóa riêng biệt**. Nếu cài set bằng cách chỉ lưu hash mà không kiểm tra khóa thật, ta có thể xóa nhầm hoặc báo sai rằng một khóa đã tồn tại.

Cơ chế băm mạnh và phân bố tốt giúp hiệu năng; tính đúng đắn của một hash map chính xác vẫn dựa trên **kiểm tra khóa theo equality** và cách xử lý va chạm.

### 11.3. Không thay đổi cấu trúc trong lúc đang duyệt nếu API cấm

Ví dụ Python:

```python
scores = {"A": 10, "B": 20}

# Không nên thay đổi số khóa trong khi duyệt trực tiếp dict.
# for key in scores:
#     if scores[key] < 15:
#         del scores[key]  # RuntimeError: dictionary changed size during iteration

# Nếu cần, duyệt trên ảnh chụp danh sách khóa.
for key in list(scores):
    if scores[key] < 15:
        del scores[key]

assert scores == {"B": 20}
```

Các thư viện khác có quy tắc **iterator invalidation** khác nhau. Với bảng băm dạng vector/bucket, rehash có thể vô hiệu hóa iterator; với cây cân bằng, một số iterator có thể ổn định qua chèn nhưng không còn hợp lệ sau khi nút tương ứng bị xóa. Phải theo đúng hợp đồng container, không suy diễn từ ADT set/map.

## 12. Bốn tình huống ứng dụng

### 12.1. Đếm tần suất xuất hiện

Bài toán: đọc một dãy mã và đếm mỗi mã xuất hiện bao nhiêu lần.

Cần **map từ mã tới số đếm**, không chỉ set:

```python
items = ["A", "B", "A", "C", "B", "A"]
counts: dict[str, int] = {}

for key in items:
    counts[key] = counts.get(key, 0) + 1

assert counts == {"A": 3, "B": 2, "C": 1}
```

Mỗi lần gặp mã, ta **upsert**: khóa chưa có thì coi số đếm trước đó bằng 0, khóa đã có thì tăng số đếm. Kết quả trả về mặc định 0 ở đây phù hợp vì **bài toán cho phép** hiểu khóa chưa xuất hiện như số đếm 0; không được áp dụng mặc định ấy tùy tiện cho mọi map.

Với hash map và hash/so sánh khóa có chi phí phù hợp, tổng thời gian kỳ vọng `O(m)` cho `m` phần tử đầu vào và bộ nhớ `O(n)` theo số khóa phân biệt. Với `n≪m`, bộ nhớ thấp hơn lưu mọi lần xuất hiện.

### 12.2. Tập đỉnh đã thăm trong BFS/DFS

Thuật toán đồ thị cần tránh xử lý lại những đỉnh đã đi qua. Với ID đỉnh rời rạc hoặc chuỗi, **set** là cấu trúc tự nhiên:

```python
visited: set[str] = set()
queue = ["A"]

while queue:
    node = queue.pop(0)  # chỉ là minh họa logic FIFO; list.pop(0) O(n)
    if node in visited:
        continue
    visited.add(node)
    # đưa láng giềng của node vào queue theo hợp đồng thuật toán
```

Trong ứng dụng hiệu năng, nên dùng `collections.deque` cho hàng đợi FIFO thay vì `list.pop(0)` vì thao tác xóa đầu list phải dịch phần tử. Còn nhiệm vụ của **set** là trả lời câu hỏi “đỉnh này đã gặp chưa?”. Nếu ID đỉnh là số nguyên liên tiếp trong miền nhỏ, **bitset hoặc mảng boolean** có thể tiết kiệm bộ nhớ hơn set.

### 12.3. Tra cứu sản phẩm theo mã

Nếu ứng dụng có mã sản phẩm khác nhau và cần đọc/sửa/xóa theo mã hàng, map phù hợp:

```text
sku → {name, price, quantity}
```

Nếu yêu cầu chính là **tìm nhanh một SKU**, hash map là lựa chọn thường gặp. Nếu cần liệt kê sản phẩm **theo khoảng mã tăng dần** hoặc lấy mã gần nhất, cây tìm kiếm có thứ tự hoặc mảng khóa sắp xếp có thể tốt hơn.

Khi sửa tồn kho, phải xác định là **update-existing** hay **upsert**. Không nên vô tình tạo sản phẩm mới chỉ vì nhập sai mã trong thao tác điều chỉnh tồn kho của sản phẩm đã có.

### 12.4. Cache tra cứu

Một cache có thể dùng map `key → cached_value` để tìm dữ liệu nhanh. Nhưng nếu cache còn cần **loại mục ít được sử dụng gần đây** (*LRU*), map một mình không tự theo dõi thứ tự sử dụng hiệu quả. Một thiết kế thông dụng kết hợp **hash map + danh sách liên kết kép**:

- Hash map ánh xạ khóa đến nút, cho tra cứu kỳ vọng `O(1)` dưới giả định thích hợp.
- Danh sách liên kết kép giúp di chuyển hoặc xóa nút đã biết trong `O(1)`.
- Hai biểu diễn phải giữ bất biến nhất quán: không có khóa trong map trỏ tới nút đã xóa, và danh sách chứa đúng các mục của cache.

Ứng dụng có thể dùng heap nếu chính sách loại dựa trên **độ ưu tiên** hoặc thời hạn khác; khi ấy phải cân nhắc cập nhật độ ưu tiên và việc xóa theo khóa cần chỉ mục phụ.

## 13. Xử lý lỗi và truy cập đồng thời

Một chương trình đơn luồng có thể thực hiện:

```python
if key not in table:
    table[key] = value
```

Nhưng trong môi trường nhiều thread, tiến trình hoặc máy chủ, có thể xảy ra:

```text
Tác nhân 1: kiểm tra key chưa tồn tại
Tác nhân 2: kiểm tra key chưa tồn tại
Tác nhân 1: tạo key → v1
Tác nhân 2: tạo key → v2
Kết quả: mất cập nhật hoặc sai điều kiện "chỉ tạo một lần"
```

Đây là tình huống **check-then-act race**. Dù hash map đơn lẻ tra cứu/thêm rất nhanh, một **chuỗi** gồm kiểm tra rồi ghi không tự trở thành thao tác nguyên tử. Nếu dữ liệu chia sẻ, nên dùng khóa, giao dịch, hoặc một API nguyên tử có hợp đồng rõ như “insert if absent”, “compare-and-swap”, hay ràng buộc khóa duy nhất của cơ sở dữ liệu.

Tương tự, thao tác “cập nhật điểm từ 10 lên 11” theo các bước `read → +1 → write` có thể bị **lost update** khi nhiều tác nhân thực hiện đồng thời. Độ phức tạp Big-O không thay thế việc thiết kế đồng bộ.

Các API cũng có thể có quy tắc khác về ngoại lệ, bộ nhớ, ghi log và rollback khi thao tác lỗi. Trước khi sử dụng trong môi trường quan trọng, cần biết:

- Nếu insert thất bại, map có giữ nguyên trạng thái không?
- Nếu khóa đã tồn tại, có ghi đè hay không?
- Nếu xóa khóa vắng mặt, báo lỗi hay bỏ qua?
- Nếu đang duyệt, thao tác thêm/xóa có làm mất hiệu lực iterator không?
- Nếu các giá trị là đối tượng có thể thay đổi, ai giữ quyền sở hữu và ai chịu trách nhiệm đồng bộ?

## 14. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Set lưu nhiều bản sao nếu thêm cùng khóa nhiều lần.” | Set chỉ giữ một phần tử cho mỗi khóa tương đương. |
| “Map chỉ cho phép các giá trị khác nhau.” | **Khóa** phải duy nhất; nhiều khóa có thể có cùng giá trị. |
| “Thêm mới và cập nhật là một thao tác.” | Insert-if-absent và update-existing có tiền điều kiện khác nhau; upsert là thao tác gộp. |
| “`d[k] = v` chỉ sửa khóa đã có.” | Trong Python dict, phép gán này có thể **tạo khóa mới**. |
| “`dict.update()` không thêm khóa.” | Nó có thể thêm khóa vắng và ghi đè khóa trùng. |
| “`d.get(k) is None` nghĩa là `k` không tồn tại.” | Khóa có thể tồn tại với giá trị `None`. |
| “Tra cứu luôn không làm thay đổi map.” | Hợp đồng logic lookup nên như vậy, nhưng một số API có **lookup mang tác dụng chèn**, như `operator[]` của C++ map. |
| “Hash bằng nhau nghĩa là hai khóa bằng nhau.” | Va chạm hash có thể xảy ra; còn phải kiểm tra equality. |
| “Hash map bảo đảm tất cả thao tác `O(1)` trong mọi trường hợp.” | Thường `O(1)` kỳ vọng với giả định phù hợp; trường hợp xấu nhất hoặc rehash có thể cao hơn. |
| “Linked list chèn `O(1)` nên là map nhanh.” | Cần tìm khóa và kiểm tra trùng, thường `O(n)` nếu không có chỉ mục. |
| “Map không có thứ tự nên không thể duyệt theo thứ tự.” | Có **ordered map** bằng cây; hash map thông thường không bảo đảm thứ tự khóa. |
| “Xóa một khóa sẽ xóa mọi mục có cùng giá trị.” | Thao tác xóa theo khóa chỉ nhắm đến khóa đã chỉ định. |
| “Khóa có thể đổi tùy ý khi đang nằm trong hash map/cây.” | Thay đổi thuộc tính dùng để hash/so sánh có thể phá khả năng tìm khóa hoặc bất biến thứ tự. |
| “Một lệnh kiểm tra rồi chèn luôn nguyên tử.” | Trong truy cập đồng thời cần cơ chế đồng bộ hoặc API nguyên tử phù hợp. |

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Miền xác định.** Cho `M={"A":2, "B":0, "C":2}`. Hãy tìm `dom(M)`, `|dom(M)|`, và giải thích vì sao `M["B"]=0` khác với việc `"B"` không tồn tại.

*Gợi ý:* `dom(M)={"A","B","C"}`, số mục bằng 3. Giá trị 0 được lưu thực sự là một trạng thái hợp lệ.

**Bài 2 — Khóa trùng.** Bắt đầu với `M={"A":10}`, thực hiện `insert_if_absent("A",99)`. Với hợp đồng “không ghi đè khóa cũ”, map sau thao tác là gì? Nếu thay bằng upsert thì khác ra sao?

*Gợi ý:* Insert-if-absent thất bại và giữ `A:10`; upsert đổi thành `A:99`.

**Bài 3 — Cập nhật nghiêm ngặt.** Bảng tồn kho chỉ có `P01` và `P02`. Người dùng yêu cầu cập nhật số lượng của `P99`. Vì sao không nên tự tạo `P99` chỉ vì dùng cú pháp gán map?

*Gợi ý:* Hợp đồng nghiệp vụ là cập nhật **mục đã có**. Khóa sai phải được báo không tìm thấy, tránh tạo sản phẩm giả.

**Bài 4 — Vắng mặt hay giá trị None.** Cho `d={"phone":None}`. Viết hai cách xác định `"phone"` có phải khóa tồn tại không và giải thích hạn chế của `d.get("phone") is None`.

*Gợi ý:* Dùng `"phone" in d` hoặc một sentinel riêng cho `get`. `None` có thể là giá trị dữ liệu.

**Bài 5 — Python set.** Với `s={"A","B"}`, thực hiện `s.add("B")`, `s.discard("C")`, rồi `s.remove("C")`. Số phần tử trước lời gọi cuối là bao nhiêu? Lời gọi cuối gây gì?

*Gợi ý:* Vẫn có hai phần tử; `remove("C")` ném `KeyError` vì `C` vắng.

**Bài 6 — Độ phức tạp.** Nêu điều kiện cần để hash map tra cứu có thời gian kỳ vọng `O(1)` theo số mục. Khi nào trường hợp xấu nhất có thể thành `O(n)`?

*Gợi ý:* Hash phân bố phù hợp, kiểm soát hệ số tải, chi phí xử lý khóa hằng số. Va chạm tập trung hoặc cách xử lý va chạm bất lợi có thể khiến phải xét nhiều mục.

**Bài 7 — Chọn cấu trúc.** Bài toán cần quản lý một triệu khóa số nguyên nhưng chỉ vài nghìn khóa thực sự xuất hiện, giá trị khóa có thể tới hàng tỷ. Nên chọn mảng trực tiếp hay hash map/cây?

*Gợi ý:* Mảng trực tiếp cần dung lượng theo **miền khóa**; biểu diễn thưa dùng bộ nhớ theo số khóa thực tế, thường phù hợp hơn.

**Bài 8 — Ordered map.** Một hệ thống cần tìm tất cả khóa nằm trong khoảng `[L,H]` theo thứ tự tăng. Vì sao cây tìm kiếm cân bằng có thể phù hợp hơn hash map?

*Gợi ý:* Cây hỗ trợ thứ tự, lower bound và duyệt từ vị trí bắt đầu; với `k` kết quả có thể `O(log n + k)`.

**Bài 9 — Bất biến thay đổi khóa.** Một đối tượng được dùng làm khóa hash map, sau khi insert thì một trường góp phần tạo mã băm bị sửa. Rủi ro gì xảy ra?

*Gợi ý:* Hash mới không còn dẫn đến vị trí lưu ban đầu; thao tác tra cứu/xóa có thể không tìm được mục. Nên dùng khóa bất biến.

**Bài 10 — Phân biệt tra cứu và xóa.** Nếu `M={"A":10,"B":20}`, hãy viết hậu điều kiện sau `lookup("A")` và sau `erase("A")`, bao gồm việc bảo toàn mục `B`.

*Gợi ý:* Lookup trả 10, map không đổi. Erase làm miền khóa còn `{"B"}`, giá trị `B` vẫn 20.

**Bài 11 — Đồng thời.** Hai tác nhân đều thực hiện “nếu chưa có khóa K thì tạo”. Vì sao ngay cả khi `contains` và `insert` riêng lẻ rất nhanh, toàn thao tác vẫn có thể sai?

*Gợi ý:* Hai tác nhân có thể cùng thấy khóa vắng trước khi một tác nhân ghi; cần insert-if-absent **nguyên tử** hoặc giao dịch/khóa.

**Bài 12 — Chỉ mục bổ trợ.** Một map lưu `id → score` nhưng ứng dụng thường xuyên hỏi “tất cả ID có score 100”. Vì sao chỉ dùng map theo ID có thể phải quét `O(n)`, và chỉ mục phụ nào có thể giúp?

*Gợi ý:* Map tối ưu tra cứu **theo khóa id**, không phải theo score; có thể tạo `score → set[id]` nhưng phải cập nhật cả hai chiều khi sửa/xóa.

---

**Điểm cần nắm:** **Set** biểu diễn sự có mặt của khóa, còn **map** gắn đúng một giá trị với mỗi khóa đang tồn tại. **Insert-if-absent** chỉ tạo khóa mới, **update-existing** chỉ sửa khóa cũ, **upsert** làm một trong hai tùy trạng thái, **lookup** nên phân biệt khóa vắng với giá trị hợp lệ, và **erase** phải nêu rõ cách xử lý khóa không tồn tại. Khi phân tích hiệu năng, nhớ rằng hash map thường có chi phí theo khóa **`O(1)` kỳ vọng**, cây cân bằng có `O(log n)` trong trường hợp xấu nhất, còn mảng trực tiếp đánh đổi bộ nhớ theo kích thước miền. Bất biến **khóa duy nhất, equality/hash nhất quán và không làm thay đổi mục khác** là nền tảng để thao tác đúng.
