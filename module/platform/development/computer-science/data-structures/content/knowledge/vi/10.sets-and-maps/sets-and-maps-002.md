# Ánh xạ khóa–giá trị và tính duy nhất của khóa

Một ứng dụng bán hàng có thể lưu tên sản phẩm theo mã: `"SP001" → "Bút bi"`, `"SP002" → "Sổ tay"`. Khi biết mã `"SP001"`, ta muốn lấy đúng tên sản phẩm mà **không phải duyệt toàn bộ danh sách**. **Ánh xạ (map/dictionary)** mô hình hóa quan hệ này bằng những cặp **khóa–giá trị (key–value)**.

Khác với một danh sách cặp bất kỳ, map thông thường duy trì **tính duy nhất của khóa**: trong cùng một map, mỗi khóa logic chỉ gắn với **một giá trị tại một thời điểm**. Gán giá trị mới cho khóa đã tồn tại nghĩa là **cập nhật** cặp hiện có, không tạo thêm một cặp có khóa trùng. Đây là bất biến nền tảng, nhưng cách xác định “hai khóa có trùng nhau hay không” còn phụ thuộc **quy tắc bằng nhau hoặc so sánh** của cấu trúc.

Bài thuộc chương **Tập hợp và ánh xạ** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào **bản chất của map**, tính duy nhất của khóa, cách cài đặt và những lựa chọn thiết kế khi quản lý dữ liệu thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **map**, **set**, danh sách các cặp và **multimap**.
2. Phát biểu bất biến “mỗi khóa có tối đa một giá trị” theo một **quan hệ tương đương khóa** rõ ràng.
3. Dự đoán kết quả của thao tác **thêm mới, cập nhật, tra cứu, kiểm tra tồn tại và xóa**.
4. Phân biệt **khóa trùng** với **va chạm hàm băm**, đồng thời nêu quy tắc tương thích giữa `hash` và `equality`.
5. Giải thích vì sao khóa cần ổn định trong thời gian được dùng để tra cứu, và khi nào cần khóa ghép.
6. Phân tích chi phí thao tác với bảng băm, cây tìm kiếm cân bằng và danh sách cặp.
7. Thiết kế cách xử lý bản ghi trùng khóa thay vì vô tình ghi đè dữ liệu quan trọng.

## 2. Map là gì?

Trong toán học, có thể xem map như một **hàm bộ phận**:

\[
M:K\rightharpoonup V,
\]

trong đó `K` là miền khóa, `V` là miền giá trị, và chỉ một số khóa thuộc `K` đang có ánh xạ đến giá trị. Với một khóa `k` nằm trong map, ký hiệu `M[k]` chỉ **giá trị duy nhất được gắn với khóa đó**.

Ví dụ:

```text
           MAP: product_id → product_name

              KEY              VALUE
          ┌──────────┐      ┌─────────────┐
          │ "SP001"  │ ───▶ │ "Bút bi"    │
          ├──────────┤      ├─────────────┤
          │ "SP002"  │ ───▶ │ "Sổ tay"    │
          ├──────────┤      ├─────────────┤
          │ "SP003"  │ ───▶ │ "Bút bi"    │
          └──────────┘      └─────────────┘
```

Ba khóa trong hình là khác nhau; **hai giá trị `"Bút bi"` được phép lặp**. Quy tắc duy nhất áp dụng cho **khóa**, không phải giá trị.

### Map khác gì danh sách cặp?

Một danh sách cặp có thể là:

```python
pairs = [
    ("SP001", "Bút bi"),
    ("SP001", "Bút chì"),
    ("SP002", "Sổ tay"),
]
```

Danh sách này chứa **hai cặp có cùng khóa `"SP001"`**. Nếu yêu cầu “tra khóa `SP001` nhận một giá trị”, danh sách cặp chưa cho biết nên nhận `"Bút bi"` hay `"Bút chì"`. Muốn biến nó thành map, phải có **quy tắc xử lý trùng khóa**: ghi đè, giữ bản ghi đầu tiên, từ chối dữ liệu, hoặc gom nhiều giá trị thành một danh sách.

**Bất biến cốt lõi của map:** với mỗi khóa logic `k`, có **tối đa một mục** trong cấu trúc tương ứng với `k`. Map không nhất thiết có khóa ở mọi phần tử của miền `K`: khóa không tồn tại là trạng thái hoàn toàn hợp lệ.

## 3. Những thao tác cơ bản trên map

Giả sử `M` là một map đang lưu hai khóa `A` và `B`:

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| `put(k, v)` / `M[k] = v` | Thêm khóa mới hoặc cập nhật giá trị nếu khóa đã có | `M["C"] = 30` |
| `get(k)` / `M[k]` | Lấy giá trị theo khóa | `M["A"] → 10` |
| `contains(k)` | Kiểm tra có khóa hay không | `"B" in M → True` |
| `remove(k)` / `del M[k]` | Xóa ánh xạ của khóa | Bỏ cặp của `"A"` |
| `size()` / `len(M)` | Đếm **số khóa khác nhau** đang được lưu | `2` trước khi thêm `"C"` |
| Duyệt `keys/values/items` | Xem khóa, giá trị hoặc cặp | Duyệt toàn bộ `n` mục |

Để tránh nhầm lẫn, gọi `n` là **số mục đang có trong map**, cũng là số **khóa logic phân biệt** theo quy tắc so sánh khóa của nó. Việc thêm một khóa chưa tồn tại làm `n` tăng một. Việc **ghi đè giá trị của khóa đã có không làm `n` tăng**.

### Minh họa bằng Python

```python
prices = {
    "SP001": 12000,
    "SP002": 25000,
}

print(len(prices))           # 2
print(prices["SP001"])       # 12000

prices["SP001"] = 15000      # Cập nhật, không thêm khóa thứ hai.
print(prices)                # {'SP001': 15000, 'SP002': 25000}
print(len(prices))           # 2

prices["SP003"] = 18000      # Khóa mới.
print(len(prices))           # 3

print("SP002" in prices)     # True
del prices["SP002"]          # Xóa một ánh xạ.
print("SP002" in prices)     # False
```

Tính duy nhất của khóa được thực thi bởi **kiểu `dict`**, không phụ thuộc việc giá trị là số nguyên hay một đối tượng phức tạp. Hai khóa có thể cùng trỏ đến **một đối tượng giá trị**, nhưng chúng vẫn là hai khóa khác nhau nếu quy tắc bằng nhau xác định chúng khác nhau.

## 4. “Cùng khóa” được định nghĩa như thế nào?

Khi thấy hai chuỗi giống nhau trên màn hình, ta thường nghĩ chúng là cùng khóa. Nhưng đối với cấu trúc dữ liệu, **tính duy nhất phải dựa trên một quan hệ so sánh được xác định rõ**.

Trong một **hash map**, hai khóa được xem như cùng khóa dựa trên quy tắc **equality** của kiểu khóa (kết hợp với quy tắc hash tương thích). Trong một **map theo thứ tự** cài bằng cây so sánh, một bộ so sánh có thể xác định hai khóa là tương đương khi **không khóa nào nhỏ hơn khóa kia** theo thứ tự đã chọn.

### Bằng nhau về giá trị không phải cùng một đối tượng

Trong Python:

```python
a = "".join(["ma", "-01"])
b = "ma-01"

print(a == b)       # True: nội dung giống nhau.
print(a is b)       # Không nên dựa vào kết quả: identity là khái niệm khác.

index = {a: "Hồ sơ A"}
index[b] = "Hồ sơ B"

print(len(index))   # 1: a và b là cùng khóa theo equality.
print(index[a])     # Hồ sơ B
```

Toán tử `==` so sánh theo ngữ nghĩa bằng nhau của giá trị; `is` kiểm tra **đồng nhất đối tượng**. Map thường cần ngữ nghĩa khóa theo **giá trị**, không phải vị trí của đối tượng trong bộ nhớ.

### Trông giống nhau chưa chắc cùng khóa

```python
codes = {"abc": 1}
codes["ABC"] = 2

print(len(codes))    # 2: chuỗi Python phân biệt hoa/thường.
```

Nếu yêu cầu nghiệp vụ coi `"abc"` và `"ABC"` là cùng mã, hãy **chuẩn hóa khóa trước khi lưu và tra cứu**, ví dụ dùng `casefold()` khi phù hợp:

```python
def key_for_lookup(raw_code: str) -> str:
    return raw_code.strip().casefold()

codes = {}
codes[key_for_lookup("  AbC  ")] = 1
codes[key_for_lookup("abc")] = 2

print(len(codes))    # 1
print(codes["abc"])  # 2
```

Chuẩn hóa là **quy tắc nghiệp vụ**, không phải lúc nào cũng đúng. Với mã định danh phân biệt chữ hoa/chữ thường hoặc cho phép dấu cách có nghĩa, tự động `strip`/`casefold` có thể **làm hai khóa hợp lệ khác nhau bị gộp sai**. Nếu dùng Unicode, còn cần cân nhắc quy tắc chuẩn hóa ký tự, ngôn ngữ và bảo toàn dữ liệu gốc. Điều quan trọng nhất là **cùng quy tắc chuẩn hóa ở lúc ghi và lúc đọc**.

### Một ví dụ dễ bất ngờ trong Python

```python
sample = {True: "flag"}
sample[1] = "number"

print(True == 1)       # True
print(len(sample))     # 1
print(sample[True])    # number
```

Trong Python, `bool` là kiểu con của `int`, và `True` bằng `1` theo quy tắc equality/hash. Vì vậy, **hai biểu thức khóa có kiểu khác nhau vẫn có thể đại diện cho cùng một khóa logic**. Khi thiết kế mã định danh, đừng dựa vào “khác kiểu” như bảo đảm hai khóa luôn khác nhau.

## 5. Tính duy nhất của khóa không cấm giá trị trùng nhau

Map mô hình hóa ánh xạ **một khóa → tối đa một giá trị**. Nó **không đòi hỏi** quan hệ ngược **một giá trị → một khóa**.

```python
department_by_employee = {
    "E001": "Engineering",
    "E002": "Engineering",
    "E003": "Support",
}

print(len(department_by_employee))  # 3 khóa
```

Ở đây, hai nhân viên cùng thuộc `"Engineering"` là hoàn toàn hợp lệ.

Nếu bài toán cần tìm **những khóa nào có cùng giá trị**, không thể giả định tra ngược bằng chính map trên cũng nhanh. Có thể:

1. **Duyệt tất cả `n` cặp**, lọc theo giá trị: `O(n)`.
2. Duy trì **chỉ mục ngược (reverse index)**, ví dụ `department → list[employee_id]`. Tra theo phòng ban sẽ hiệu quả hơn, nhưng phải cập nhật chỉ mục khi một nhân viên đổi phòng.

```python
employees_by_department = {}

for employee_id, department in department_by_employee.items():
    employees_by_department.setdefault(department, []).append(employee_id)

print(employees_by_department["Engineering"])  # ['E001', 'E002']
```

Map ngược vẫn có **khóa duy nhất** (mỗi tên phòng ban ứng với một mục), nhưng **giá trị của mục đó là một danh sách**, có thể chứa nhiều nhân viên.

## 6. Cập nhật khóa hiện có khác với thêm khóa mới

Hãy xét map lưu số lượng tồn kho:

```text
Trước:
"SP001" → 20
"SP002" → 15

put("SP001", 21)

Sau:
"SP001" → 21      (đã cập nhật giá trị)
"SP002" → 15

Số khóa trước = 2
Số khóa sau   = 2
```

Trong các API khác nhau, thao tác thêm có thể có hợp đồng khác:

- **Upsert/assignment:** nếu khóa đã có thì thay giá trị; nếu chưa có thì tạo mục mới.
- **Insert only:** chỉ thêm nếu khóa chưa tồn tại; khi trùng khóa thì báo lỗi hoặc trả trạng thái “đã có”.
- **Update only:** chỉ cập nhật nếu khóa đang tồn tại; khi không có thì báo lỗi hoặc không làm gì.

Ba hành vi này **không đồng nghĩa**. Một màn hình “sửa giá sản phẩm” có thể cần `update only`; một lệnh “thêm sản phẩm mới” có thể cần `insert only` để ngăn ghi đè hồ sơ cũ.

### Thử với một API Python đơn giản

```python
def insert_new(index, key, value):
    if key in index:
        raise ValueError(f"Khóa đã tồn tại: {key!r}")
    index[key] = value


def update_existing(index, key, value):
    if key not in index:
        raise KeyError(key)
    index[key] = value


inventory = {"SP001": 20}
insert_new(inventory, "SP002", 15)
update_existing(inventory, "SP001", 21)
print(inventory)  # {'SP001': 21, 'SP002': 15}
```

**Giới hạn đồng thời:** đoạn mã trên minh họa hành vi logic trong chương trình đơn luồng. Khi nhiều tác vụ cùng ghi map, bước “kiểm tra tồn tại” rồi “gán giá trị” có thể bị xen ngang; nếu cần **chèn chỉ khi chưa tồn tại một cách nguyên tử**, phải dùng cơ chế đồng bộ hoặc API nguyên tử của kho lưu trữ, chẳng hạn ràng buộc unique trong cơ sở dữ liệu.

## 7. Khi không tìm thấy khóa: thiếu khóa khác với giá trị None

Giá trị của một khóa có thể là `None`, `0`, chuỗi rỗng hoặc `False` — tất cả có thể là **dữ liệu hợp lệ**. Do đó không nên suy từ `get` trả `None` rằng khóa chắc chắn không tồn tại.

```python
settings = {"timeout": None, "retries": 0}

print(settings.get("timeout"))       # None: có khóa.
print(settings.get("not_present"))   # None: thiếu khóa.

print("timeout" in settings)         # True
print("not_present" in settings)     # False
```

Nếu cần phân biệt rõ hai trạng thái mà không tra cứu hai lần, có thể dùng một sentinel **riêng**:

```python
MISSING = object()

value = settings.get("timeout", MISSING)
if value is MISSING:
    print("Không có khóa")
else:
    print("Có khóa, giá trị:", value)  # Có khóa, giá trị: None
```

Với Python, `index[key]` phát sinh `KeyError` khi thiếu khóa; `index.get(key, default)` trả giá trị mặc định đã chọn. Việc chọn hợp đồng báo thiếu khóa ảnh hưởng **tính đúng đắn của nghiệp vụ**, không chỉ cách viết cú pháp.

## 8. Map và set: giống và khác

**Set (tập hợp)** lưu các **phần tử duy nhất**. **Map** lưu các **khóa duy nhất gắn với giá trị**. Khóa của map đóng vai trò tương tự phần tử trong set.

| Đặc điểm | Set | Map |
|---|---|---|
| Dữ liệu lưu ở mức logic | Phần tử `x` | Cặp `(key, value)` |
| Bất biến duy nhất | Mỗi `x` khác nhau xuất hiện tối đa một lần | Mỗi `key` logic xuất hiện tối đa một lần |
| Truy vấn chính | `contains(x)` | `get(key)`, `contains(key)` |
| Thêm dữ liệu đã có | Không làm tăng số phần tử | Thường cập nhật giá trị, không tăng số khóa |
| Giá trị đi kèm | Không bắt buộc | Có một giá trị cho mỗi khóa đang tồn tại |
| Ví dụ | Danh sách mã sản phẩm phân biệt | Giá/ tên theo mã sản phẩm |

Trong Python:

```python
unique_codes = set(["SP001", "SP002", "SP001"])
print(unique_codes == {"SP001", "SP002"})  # True

price_by_code = {"SP001": 12000, "SP002": 25000}
print("SP001" in price_by_code)            # True
```

Nếu chỉ cần biết một mã có tồn tại hay không, **set** diễn đạt ý định rõ hơn map có giá trị giả như `True`. Nếu cần lưu số lượng, giá hoặc trạng thái, **map** phù hợp hơn.

Một cách nhìn khái niệm: set có thể được biểu diễn bằng một map từ khóa sang một giá trị đánh dấu hằng số, nhưng điều đó không có nghĩa mọi cài đặt set đều chứa đầy đủ các giá trị giả giống map.

## 9. Nếu một khóa cần nhiều giá trị: multimap hoặc map của danh sách

Trong một thư viện, một tác giả có thể viết nhiều cuốn sách. Nếu lập `author → title` bằng map thông thường, lần gán thứ hai **thay** tiêu đề thứ nhất:

```python
book_by_author = {}
book_by_author["Nguyễn An"] = "Nhập môn A"
book_by_author["Nguyễn An"] = "Nâng cao B"

print(book_by_author["Nguyễn An"])  # Nâng cao B
```

Nếu yêu cầu nghiệp vụ là **một tác giả → nhiều sách**, hãy biểu diễn mỗi giá trị thành **một tập hợp hoặc danh sách**, hoặc dùng một cấu trúc **multimap** cho phép nhiều cặp có cùng khóa.

```python
books_by_author = {}

for author, title in [
    ("Nguyễn An", "Nhập môn A"),
    ("Nguyễn An", "Nâng cao B"),
    ("Lê Bình", "Thực hành C"),
]:
    books_by_author.setdefault(author, []).append(title)

print(books_by_author["Nguyễn An"])
# ['Nhập môn A', 'Nâng cao B']
```

**Map vẫn có khóa duy nhất:** `"Nguyễn An"` xuất hiện một lần trong cấu trúc; giá trị tương ứng là danh sách gồm hai tiêu đề. Nếu cần mỗi tiêu đề cũng duy nhất, có thể dùng `set` làm giá trị thay vì `list`.

Sự lựa chọn cần rõ ràng:

- **Một–một hoặc nhiều–một** về mặt khóa → giá trị: map thông thường.
- **Một–nhiều**: map tới danh sách/tập hợp, hoặc multimap.
- **Đa tập (multiset/bag)**: cho phép nhiều bản sao của cùng một phần tử, thường biểu diễn bằng đếm số lần xuất hiện, ví dụ `value → count`.

Không nên cố giải quyết bài toán một–nhiều bằng cách **gán nhiều lần cùng một khóa** và hy vọng map giữ đủ các bản ghi.

## 10. Bảng băm bảo đảm tính duy nhất như thế nào?

Một **hash map** dùng hàm băm `h(key)` để tính vị trí hoặc nhóm ứng viên trong bảng. Khi thêm hoặc tìm một khóa:

1. Tính mã băm của khóa.
2. Từ mã băm, xác định vùng cần kiểm tra theo chiến lược bảng.
3. So sánh khóa cần tìm với những khóa đang ở vùng liên quan bằng **quy tắc equality**.
4. Nếu tìm được khóa tương đương, **cập nhật/trả về mục đó**.
5. Nếu không có khóa tương đương, tạo một mục mới theo chính sách chèn.

```text
               hash(key)
                   │
                   ▼
            ┌────────────────┐
bucket 0    │ ...            │
bucket 1    │ key A → value1 │
bucket 2    │ key B → value2 │  ◀── có thể có nhiều ứng viên
            │ key C → value3 │      vì cùng vị trí băm
bucket 3    │ ...            │
            └────────────────┘

Nếu B và C có cùng vị trí băm nhưng B != C,
chúng vẫn được giữ thành HAI khóa phân biệt.
```

### Va chạm băm không phải trùng khóa

**Va chạm băm (hash collision)** xảy ra khi hai khóa **khác nhau** có mã băm hoặc vị trí trong bảng trùng nhau. Do tập giá trị băm có giới hạn, va chạm là điều bình thường và cần cơ chế xử lý như **chaining** hoặc **open addressing**.

**Trùng khóa** xảy ra khi hai biểu thức khóa được cấu trúc coi là **tương đương theo quy tắc so sánh**. Trùng khóa và va chạm băm là hai hiện tượng khác nhau:

| Trường hợp | Hash | Equality | Kết quả logic trong map |
|---|---|---|---|
| Hai biểu thức chỉ cùng một khóa | Phải tương thích | Bằng nhau | Một mục, ghi có thể cập nhật |
| Hai khóa khác nhau nhưng va chạm | Có thể giống nhau | Không bằng nhau | Hai mục riêng biệt |
| Hai khóa khác nhau, hash khác nhau | Khác nhau | Không bằng nhau | Hai mục riêng biệt |

Một hash map đúng phải giữ quy tắc **nếu `a == b` thì `hash(a) == hash(b)`** theo định nghĩa bằng nhau của khóa được chấp nhận. Điều ngược lại **không đúng**: hai khóa có cùng hash vẫn có thể khác nhau.

### Hệ số tải và hiệu năng

Đặt `n` là số mục trong bảng, `m` là số ô/nhóm lưu trữ. **Hệ số tải** thường được mô tả bởi:

\[
\alpha=\frac{n}{m}.
\]

Khi hệ số tải cao hoặc dữ liệu gây nhiều va chạm, thời gian kiểm tra các khóa trong vùng ứng viên có thể tăng. Nhiều hash map duy trì sức chứa phù hợp và thay kích thước bảng để giữ chi phí tìm/thêm/xóa **kỳ vọng hoặc trung bình `O(1)`** dưới những giả định về hàm băm và dữ liệu.

Tuy vậy, một lần tìm có thể mất **`O(n)`** trong trường hợp xấu ở các mô hình hash table thông dụng. Không nên viết “hash map tra cứu luôn `O(1)`” mà bỏ qua giả định về va chạm, tải và chi phí tính hash/so sánh khóa.

## 11. Khóa phải ổn định khi đang nằm trong map

Một hash map xác định vị trí lưu trữ dựa vào giá trị băm của khóa tại lúc chèn. Nếu một khóa **bị thay đổi** theo cách làm đổi `hash` hoặc `equality` mà map không được cập nhật tương ứng, lần tra cứu sau có thể tìm sai vị trí hoặc vi phạm bất biến.

Trong Python, khóa của `dict` phải là đối tượng **hashable**. Những kiểu thường phù hợp gồm `int`, `str` và tuple chứa **chỉ các phần tử hashable**. `list` và `dict` có thể thay đổi nội dung nên không dùng trực tiếp làm khóa `dict` thông thường:

```python
index = {}
index[("VN", "007")] = "Hồ sơ 7"
print(index[("VN", "007")])   # Hồ sơ 7

# index[["VN", "007"]] = "Sai"
# TypeError: unhashable type: 'list'
```

**Hashable không chỉ có nghĩa “không thay đổi mọi thuộc tính”.** Một kiểu tùy chỉnh có thể cho phép sửa thuộc tính không tham gia `hash/equality` mà vẫn an toàn về khóa; ngược lại, một đối tượng có thể được khai báo hashable nhưng bị triển khai sai nếu các trường dùng để so sánh thay đổi sau khi đưa vào map.

### Ví dụ về lỗi thiết kế kiểu khóa tùy chỉnh

```python
class MutableKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return isinstance(other, MutableKey) and self.code == other.code


key = MutableKey("A")
lookup = {key: "value-A"}

key.code = "B"  # Sai quy tắc sử dụng: hash/equality của khóa đã thay đổi.
# Đừng dựa vào kết quả lookup[key] sau khi sửa code.
```

Trong ngôn ngữ khác như Java, nếu dùng một đối tượng làm khóa `HashMap`, các phương thức `equals` và `hashCode` cũng phải tương thích và các trường tham gia xác định danh tính khóa cần được giữ ổn định khi đối tượng nằm trong bảng.

**Khuyến nghị thiết kế:** sử dụng **mã định danh bất biến** như chuỗi ID, số nguyên hoặc khóa ghép bất biến; cập nhật **giá trị** của map khi thuộc tính nghiệp vụ thay đổi, thay vì âm thầm thay đổi đối tượng khóa.

## 12. Khóa ghép và tính duy nhất trong phạm vi thích hợp

Một mã `"007"` có thể trùng giữa hai chi nhánh. Nếu chỉ dùng số thứ tự làm khóa thì các bản ghi khác nhau sẽ ghi đè nhau:

```text
chi nhánh "HN": nhân viên "007"
chi nhánh "HCM": nhân viên "007"

Khóa chỉ là "007" → không phân biệt được hai bản ghi.
```

Khi tính duy nhất chỉ được bảo đảm **trong phạm vi từng chi nhánh**, có thể dùng **khóa ghép (composite key)**:

```python
employees = {
    ("HN", "007"): "Nhân viên Hà Nội",
    ("HCM", "007"): "Nhân viên TP.HCM",
}

print(len(employees))              # 2
print(employees[("HN", "007")])     # Nhân viên Hà Nội
```

Tuple giúp giữ ranh giới giữa các thành phần khóa. Ghép chuỗi một cách thiếu quy tắc có thể mơ hồ: `("ab", "c")` và `("a", "bc")` đều thành `"abc"` nếu nối trực tiếp. Nếu cần serialize khóa ghép, phải có quy tắc phân cách/escape/độ dài không gây nhập nhằng.

**Đừng tự chuyển mã ID thành số nguyên nếu số 0 ở đầu có ý nghĩa.** Hai mã `"007"` và `"7"` có thể là hai định danh khác nhau trong hệ thống, dù `int("007") == int("7")`.

## 13. Khi dữ liệu nguồn có khóa trùng: không ghi đè âm thầm

Giả sử nhập một bảng sản phẩm từ tệp:

```python
records = [
    {"id": "SP001", "name": "Bút bi"},
    {"id": "SP002", "name": "Sổ tay"},
    {"id": "SP001", "name": "Bút chì"},
]
```

Nếu chỉ viết:

```python
index = {row["id"]: row for row in records}
print(len(index))          # 2, không phải 3.
print(index["SP001"])      # Bản ghi "Bút chì": giá trị cuối cùng được giữ.
```

Thao tác này **lặng lẽ làm mất bản ghi có cùng khóa xuất hiện trước**. Trong một số bài toán, “bản ghi sau ghi đè bản ghi trước” là chính sách đúng; nhưng trong một thao tác nhập dữ liệu cần phát hiện trùng mã, đó có thể là **lỗi dữ liệu quan trọng**.

### Cài đặt import từ chối mã trùng

```python
def index_unique_records(records):
    result = {}

    for row_number, record in enumerate(records, start=1):
        key = record["id"]
        if key in result:
            raise ValueError(
                f"Trùng mã {key!r} tại bản ghi thứ {row_number}"
            )
        result[key] = record

    return result


valid_records = [
    {"id": "SP001", "name": "Bút bi"},
    {"id": "SP002", "name": "Sổ tay"},
]

print(index_unique_records(valid_records)["SP002"]["name"])
# Sổ tay

# index_unique_records(records)
# ValueError: Trùng mã 'SP001' tại bản ghi thứ 3
```

Quy tắc “khóa hợp lệ và duy nhất” là **bất biến dữ liệu nghiệp vụ**. Trước khi quyết định gộp, từ chối hay ghi đè, cần xác định:

1. Khóa có được phép thiếu hoặc rỗng không?
2. Có cần chuẩn hóa khóa trước khi so trùng không?
3. Nếu hai bản ghi cùng khóa nhưng nội dung khác nhau, bản ghi nào đáng tin?
4. Có cần lưu **lịch sử thay đổi** thay vì chỉ giữ giá trị mới nhất không?
5. Cần báo cáo những bản ghi trùng để người dùng xử lý hay tự động gộp?

### Khóa trùng trong JSON không phải một multimap

Ví dụ:

```json
{"id": "SP001", "id": "SP002"}
```

Một đối tượng JSON có **hai tên trường giống nhau** không phải cách đáng tin cậy để biểu diễn nhiều giá trị cho cùng khóa. Các bộ phân tích có thể **giữ giá trị đầu, giữ giá trị cuối hoặc coi đó là lỗi**; vì vậy không nên dựa vào đối tượng có tên trường trùng để chuyển dữ liệu giữa hệ thống.

Nếu cần nhiều giá trị cho một khóa, dùng **mảng** `["SP001","SP002"]` ở một trường được định nghĩa rõ, hoặc nhiều bản ghi trong một mảng JSON. Khi tải một nguồn dữ liệu phải bảo đảm khóa duy nhất, nên kiểm tra trùng **trước khi** chuyển đổi mất thông tin sang map.

## 14. So sánh cách cài đặt map và độ phức tạp

Map là một **ADT**: “khóa duy nhất và có giá trị tương ứng” không quyết định bắt buộc phải cài bằng bảng băm. Có nhiều biểu diễn với các bảo đảm khác nhau.

Giả sử map có `n` mục, mỗi lần so sánh/hash khóa tốn `O(1)` trong mô hình cơ bản:

| Biểu diễn | Tra cứu khóa | Thêm/cập nhật | Xóa | Thứ tự duyệt khóa |
|---|---|---|---|---|
| Danh sách cặp không sắp xếp | `O(n)` trường hợp xấu | `O(n)` nếu phải tìm trùng; có thể `O(1)` để nối cặp **sau khi biết chắc khóa chưa có** | `O(n)` để tìm; còn tùy cách xóa | Theo cách lưu/dữ liệu |
| Mảng cặp được sắp xếp theo khóa | `O(\log n)` bằng tìm nhị phân | `O(n)` do có thể phải dịch phần tử | `O(n)` do dịch phần tử | Tăng dần theo khóa |
| Bảng băm (hash map) | Kỳ vọng `O(1)`; có thể `O(n)` worst case | Kỳ vọng `O(1)`; có thể `O(n)` khi va chạm hoặc tái băm | Kỳ vọng `O(1)`; có thể `O(n)` | Không mặc nhiên được sắp xếp theo khóa |
| Cây tìm kiếm tự cân bằng | `O(\log n)` worst case | `O(\log n)` worst case | `O(\log n)` worst case | Theo thứ tự khóa nếu duyệt inorder |

**Bộ nhớ:** mọi biểu diễn lưu `n` cặp đều cần `\Omega(n)` để lưu các cặp kích thước cố định. Bảng băm có thêm bộ nhớ cho sức chứa dư và metadata; cây có liên kết và metadata cân bằng; mảng liên tiếp có thể tận dụng cache tốt nhưng cần dịch phần tử khi chèn/xóa giữa.

**Lưu ý về khóa không có chi phí hằng số:** băm hoặc so sánh chuỗi dài có thể tốn `O(L)` theo chiều dài `L` của khóa. Các nhãn `O(1)` ở bảng là theo mô hình **mỗi thao tác băm/so sánh khóa là hằng số** hoặc khóa có độ dài bị chặn. Khi lựa chọn cấu trúc, cần xem chi phí tạo hash, so sánh, cấp phát và số truy vấn thật.

### Map theo thứ tự không giống hash map giữ thứ tự chèn

Một số map duy trì **thứ tự sắp xếp theo khóa**, thường thông qua cây so sánh. Một số hash map có thể giữ **thứ tự chèn** vì thiết kế riêng (ví dụ `dict` trong Python hiện đại duyệt theo thứ tự chèn), nhưng **thứ tự chèn không phải thứ tự từ điển của khóa**.

```python
scores = {"C": 3, "A": 1, "B": 2}
print(list(scores))          # ['C', 'A', 'B']: thứ tự chèn.
print(sorted(scores))        # ['A', 'B', 'C']: thứ tự được sắp xếp.
```

Nếu yêu cầu các thao tác như “tìm khóa gần nhất lớn hơn `k`” hay “duyệt khóa trong đoạn `[a,b]`”, một cấu trúc **có thứ tự khóa** thường phù hợp hơn hash map đơn thuần.

## 15. Bất biến trong cây map: khóa duy nhất theo bộ so sánh

Với map được xây dựng trên **cây tìm kiếm cân bằng**, đường đi tìm khóa dựa trên **bộ so sánh**. Nếu `compare(a,b) == 0` được hiểu là hai khóa tương đương, hai đối tượng `a` và `b` có thể đại diện cho **cùng một khóa** ngay cả khi các trường dữ liệu của chúng không hoàn toàn giống nhau.

Ví dụ, bộ so sánh **không phân biệt chữ hoa/thường** có thể coi `"abc"` và `"ABC"` là cùng khóa. Bất biến của tree map lúc đó là:

- Mỗi lớp tương đương theo **bộ so sánh** có tối đa một mục.
- Các khóa ở nhánh trái/nhánh phải tuân theo **quan hệ thứ tự hợp lệ**.
- Các thao tác cập nhật phải giữ bất biến **thứ tự** và **cân bằng**.

Một bộ so sánh không nhất quán, phụ thuộc dữ liệu thay đổi hoặc không thỏa tính chất thứ tự cần thiết có thể khiến thao tác tìm/chèn cho kết quả sai. Vì vậy, **tính duy nhất của khóa không tồn tại tách rời quy tắc so sánh được chọn**.

## 16. Tình huống ứng dụng: xây chỉ mục tra cứu theo ID

Giả sử có danh sách người dùng với `user_id` duy nhất và cần phục vụ nhiều truy vấn:

```python
users = [
    {"id": "U01", "name": "An", "department": "ENG"},
    {"id": "U02", "name": "Bình", "department": "SALES"},
    {"id": "U03", "name": "Chi", "department": "ENG"},
]

user_by_id = index_unique_records(users)  # Hàm ở mục 13.

print(user_by_id["U03"]["name"])  # Chi
```

Nếu dùng **duyệt tuyến tính** cho mỗi truy vấn, tìm trong danh sách `n` người dùng mất `O(n)` ở trường hợp xấu. Nếu có `q` lần truy vấn, tổng có thể lên tới `O(nq)`.

Với **hash map** và giả định hàm băm/hệ số tải phù hợp:

1. Xây map từ `n` bản ghi: **kỳ vọng `O(n)`**.
2. Tra `q` lần theo ID: **kỳ vọng `O(q)`**.
3. Tổng: **kỳ vọng `O(n+q)`**, đổi lại lưu thêm **`O(n)`** mục trong chỉ mục.

Nếu yêu cầu **bảo đảm worst-case** cho mỗi truy vấn, một cây tìm kiếm cân bằng có thể là lựa chọn với `O(\log n)` mỗi lần tìm, chèn, xóa trong mô hình khóa so sánh hằng số.

### Khi bản ghi được sửa hoặc xóa

Map phải được giữ **đồng bộ với dữ liệu nguồn**:

- Nếu người dùng `U02` đổi tên, cập nhật giá trị tương ứng `user_by_id["U02"]`.
- Nếu `U02` bị xóa, cần xóa mục trong chỉ mục hoặc định nghĩa rõ chính sách lưu trữ mềm.
- Nếu ID của bản ghi phải đổi, thường **xóa khóa cũ và chèn khóa mới**, kiểm tra trùng với ID đích trước khi hoàn tất.
- Nếu có **nhiều chỉ mục phụ** như `department → list[user_id]`, phải cập nhật các chỉ mục liên quan khi giá trị nghiệp vụ thay đổi.

**Một index tra cứu nhanh nhưng stale vẫn có thể trả kết quả sai.** Bất biến duy nhất chỉ là một phần của tính đúng đắn; ứng dụng còn cần nhất quán giữa bản ghi, khóa và các chỉ mục.

## 17. Đếm tần suất: ví dụ map từ phần tử sang số lần xuất hiện

Một ứng dụng khác của map là **frequency table**:

```python
words = ["a", "b", "a", "c", "b", "a"]
count_by_word = {}

for word in words:
    count_by_word[word] = count_by_word.get(word, 0) + 1

print(count_by_word)  # {'a': 3, 'b': 2, 'c': 1}
```

Ở đây, mỗi từ chỉ có **một khóa**, còn **giá trị** là số lần xuất hiện. Mỗi lần thấy từ đã có, ta cập nhật số đếm thay vì thêm một mục trùng khóa. Nếu có `N` phần tử đầu vào và `U` từ phân biệt, chương trình dùng **`O(U)` bộ nhớ** cho map và **kỳ vọng `O(N)` thao tác tra/gán** theo mô hình hash tốt, chưa tính chi phí xử lý ký tự của từng từ.

Nếu chỉ cần loại phần tử trùng, dùng `set`. Nếu cần **đếm số lần trùng**, dùng map từ phần tử sang số đếm. Nếu cần lưu **mọi vị trí xuất hiện**, dùng map từ phần tử sang danh sách vị trí.

```python
positions = {}
for index, word in enumerate(words):
    positions.setdefault(word, []).append(index)

print(positions["a"])  # [0, 2, 5]
```

Ba yêu cầu khác nhau dẫn đến ba **kiểu giá trị** và **giao diện truy vấn** khác nhau, dù đều dựa trên tính duy nhất của khóa.

## 18. Những lỗi dễ mắc

| Ngộ nhận/lỗi | Vì sao sai? | Cách xử lý |
|---|---|---|
| “Map cho phép hai mục có cùng khóa nếu giá trị khác nhau” | Map thông thường duy trì một mục trên mỗi khóa logic | Dùng multimap hoặc map tới collection nếu cần nhiều giá trị |
| “Không thể có hai khóa khác nhau với cùng giá trị” | Tính duy nhất áp dụng cho **khóa**, không áp dụng cho giá trị | Cho phép nhiều khóa cùng tham chiếu/giữ cùng giá trị |
| “Khóa trùng và hash collision là một” | Khóa trùng do equality; collision do hash/vị trí băm | Khi va chạm, vẫn so sánh khóa để phân biệt |
| “Đã gọi `put` thì `size` chắc chắn tăng” | Ghi khóa có sẵn thường là update | Kiểm tra trước/sau hoặc dùng API insert-only |
| “`get` trả `None` nghĩa là thiếu khóa” | `None` có thể là giá trị hợp lệ | Kiểm tra membership hoặc dùng sentinel riêng |
| “Hai khóa khác kiểu luôn khác nhau” | Equality có thể coi chúng tương đương, như `True` và `1` trong Python | Chọn kiểu khóa nhất quán và quy tắc nghiệp vụ rõ |
| “Hash giống nhau nghĩa là cùng khóa” | Va chạm hash giữa hai khóa khác nhau là bình thường | Dùng equality để phân biệt |
| “Có thể sửa thuộc tính dùng để hash của khóa sau khi thêm” | Map có thể không tìm thấy khóa ở vị trí cũ | Dùng khóa ổn định, thay khóa theo thao tác xóa/chèn |
| “Dùng dict comprehension sẽ báo lỗi mã trùng” | Giá trị sau có thể ghi đè giá trị trước | Kiểm tra trùng trước khi gán nếu cần dữ liệu duy nhất |
| “Hash map luôn có worst-case `O(1)`” | Va chạm và tải có thể làm thời gian tăng | Nêu giả định expected/average và cân nhắc cây cân bằng |
| “Thứ tự chèn đồng nghĩa thứ tự sắp xếp theo khóa” | Hai thứ tự khác nhau | Chọn cấu trúc có thứ tự hoặc sắp xếp rõ ràng |
| “Chỉ cần unique trong bộ nhớ là đủ cho dữ liệu đa luồng” | Hai thao tác kiểm tra/thêm có thể xen kẽ | Dùng đồng bộ hoặc ràng buộc unique nguyên tử ở tầng lưu trữ |

## 19. Bài tập vận dụng

**Bài 1 — Trạng thái và số khóa.** Cho `M = {"A": 1, "B": 2}`. Thực hiện `M["A"] = 9`, `M["C"] = 2`, `del M["B"]`. Map còn những cặp nào và có bao nhiêu khóa?

**Gợi ý:** `{"A": 9, "C": 2}`; có **2 khóa**. Giá trị `2` được phép giống giá trị từng có của khóa `"B"`.

**Bài 2 — Khóa trùng khác va chạm băm.** Hai khóa `k1` và `k2` có cùng `hash` nhưng `k1 != k2`. Hash map có được lưu cả hai không? Tại sao?

**Gợi ý:** Có. Hash chỉ xác định vùng cần kiểm tra; `equality` phân biệt hai khóa. Cần có chiến lược xử lý collision.

**Bài 3 — Bất ngờ về equality.** Trong Python, sau `d = {True: "yes"}; d[1] = "one"`, `len(d)` bằng bao nhiêu? Vì sao?

**Gợi ý:** Bằng **1**; `True == 1` và hai giá trị có hash tương thích, nên được xem là cùng khóa.

**Bài 4 — Khóa ghép.** Hai cửa hàng cùng có sản phẩm mã `"001"`. Đề xuất khóa để lưu giá theo **cửa hàng và mã sản phẩm** mà không làm mất bản ghi.

**Gợi ý:** Dùng tuple như `("HN","001")` và `("HCM","001")`. Không ghép chuỗi thiếu phân cách hoặc ép mã `"001"` thành số khi số 0 có ý nghĩa.

**Bài 5 — Nhập dữ liệu.** Cho danh sách mã `["A","B","A","C"]`. Nếu mục tiêu là từ chối dữ liệu trùng mã, hãy mô tả cách thực hiện bằng set/map.

**Gợi ý:** Duyệt lần lượt, kiểm tra mã đã có trong `seen` chưa; nếu có thì báo vị trí lỗi, nếu chưa thì thêm vào. Với hash set tốt, chi phí kỳ vọng `O(n)`.

**Bài 6 — Một khóa nhiều giá trị.** Cần lưu danh sách lớp học mà mỗi sinh viên tham dự. Vì sao `student_id → course_id` với một giá trị đơn không đủ?

**Gợi ý:** Gán lần thứ hai sẽ ghi đè lớp trước. Dùng `student_id → set[course_id]` để lưu nhiều lớp phân biệt hoặc map tới danh sách nếu cần giữ thứ tự/trùng lặp.

**Bài 7 — Chọn biểu diễn.** Dữ liệu có `n` khóa; cần rất nhiều tra cứu chính xác theo ID nhưng không yêu cầu thứ tự. Nên cân nhắc hash map hay mảng cặp chưa sắp xếp? Khi nào cây cân bằng lại hữu ích?

**Gợi ý:** Hash map thường cho tra cứu kỳ vọng `O(1)` sau khi dựng chỉ mục, tốt hơn duyệt tuyến tính `O(n)` khi số truy vấn nhiều. Cây cân bằng hữu ích nếu cần thứ tự, truy vấn theo khoảng hoặc worst-case `O(\log n)`.

**Bài 8 — Giá trị None.** Map chứa `{"A": None}`. Làm sao phân biệt `"A"` với `"B"` khi cả hai lần `get` đều có thể trả `None`?

**Gợi ý:** Kiểm tra `"A" in d` và `"B" in d`, hoặc dùng một sentinel độc lập qua `get(key, MISSING)`.

**Bài 9 — Chỉ mục ngược.** Có map `employee_id → department`. Muốn nhanh chóng lấy tất cả ID của một phòng ban, nên duyệt hay tạo cấu trúc nào?

**Gợi ý:** Duyệt toàn bộ `O(n)` hoặc duy trì thêm `department → set/list[employee_id]`. Nếu duy trì chỉ mục ngược, phải sửa cả hai cấu trúc khi nhân viên chuyển phòng.

## 20. Checklist khi thiết kế map

Trước khi chọn cách lưu khóa–giá trị, hãy kiểm tra:

1. **Danh tính khóa:** trường nào định danh duy nhất? Phạm vi duy nhất là toàn hệ thống hay chỉ trong một nhóm?
2. **Equality/comparator:** hai khóa như thế nào được xem là trùng? Có cần phân biệt hoa/thường, chuẩn hóa Unicode hoặc xử lý mã có số 0 ở đầu không?
3. **Hashing:** nếu dùng hash map, các khóa bằng nhau có hash tương thích không? Hash/equality có ổn định không?
4. **Thao tác ghi:** ghi khóa có sẵn là cập nhật, báo lỗi hay gộp giá trị? Hợp đồng này có được thể hiện rõ trong API không?
5. **Trường hợp thiếu khóa:** giá trị `None`/`null` có hợp lệ không? Làm sao phân biệt với “không tồn tại”?
6. **Số giá trị trên một khóa:** nghiệp vụ cần một giá trị, một danh sách, một tập hợp hay multimap?
7. **Chi phí:** chủ yếu tra cứu chính xác, duyệt theo thứ tự hay truy vấn khoảng? Có yêu cầu worst-case hoặc giới hạn bộ nhớ không?
8. **Dữ liệu nguồn:** có kiểm tra trùng khóa trước khi import không? Có nguy cơ ghi đè âm thầm không?
9. **Tính nhất quán:** khi khóa/bản ghi thay đổi, mọi chỉ mục liên quan có được cập nhật?
10. **Đồng thời:** khi nhiều tác vụ cùng sửa, việc kiểm tra và thêm khóa có cần tính nguyên tử không?

## 21. Tổng kết

**Map là cấu trúc ánh xạ khóa–giá trị có bất biến mỗi khóa logic gắn với tối đa một giá trị tại một thời điểm.** Thêm khóa chưa có sẽ tạo mục mới; ghi khóa đã tồn tại thường **cập nhật giá trị**, không tạo mục trùng. **Giá trị có thể lặp lại** giữa nhiều khóa, và nếu một khóa thực sự cần nhiều giá trị thì phải dùng **collection làm giá trị** hoặc một dạng multimap thích hợp.

Điều kiện “khóa duy nhất” chỉ có ý nghĩa khi ta nói rõ **khóa nào được coi là bằng nhau**. Trong hash map, quy tắc `equality` và `hash` phải tương thích, còn **va chạm băm không đồng nghĩa trùng khóa**. Trong tree map, bộ so sánh xác định tính tương đương và thứ tự. Khóa cần ổn định khi được dùng để tra cứu; dữ liệu nguồn có khóa trùng phải được xử lý theo chính sách chứ không ghi đè một cách vô tình.

Khi chọn giữa danh sách cặp, bảng băm và cây cân bằng, hãy xét **loại truy vấn, bất biến dữ liệu, chi phí thời gian/bộ nhớ và yêu cầu cập nhật đồng bộ**. Hiểu rõ những điểm này giúp dùng map đúng trong tra cứu sản phẩm, lập chỉ mục theo ID, đếm tần suất, quản lý cache và nhiều ứng dụng cấu trúc dữ liệu khác.
