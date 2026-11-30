# Đa ánh xạ và nhiều giá trị cho cùng một khóa

**Ánh xạ** (*map*) thường được giới thiệu là cấu trúc lưu các cặp **khóa – giá trị** (*key–value*) để tra cứu giá trị từ một khóa. Nhưng không phải bài toán nào cũng có đúng một giá trị cho mỗi khóa. Một tác giả có thể viết nhiều cuốn sách; một từ khóa có thể xuất hiện trong nhiều tài liệu; một đỉnh của đồ thị có thể nối tới nhiều đỉnh khác. Khi đó, ta cần một **đa ánh xạ** (*multimap*): **một khóa gắn với không, một hoặc nhiều giá trị**.

Bài học thuộc chương **Tập hợp và ánh xạ** trong mô-đun cấu trúc dữ liệu. Ta sẽ học cách đặc tả multimap, phân biệt các lựa chọn **danh sách / tập hợp / đa tập giá trị**, tổ chức dữ liệu bằng **map chứa collection** hoặc **các cặp khóa–giá trị lặp khóa**, duy trì bất biến và tính chi phí thời gian, bộ nhớ. Các ví dụ liên hệ bảng băm, cây tìm kiếm, mảng động, danh sách liên kết và biểu diễn danh sách kề của đồ thị để giúp chọn cấu trúc phù hợp với phép toán chủ đạo.

Sau bài này, bạn có thể:

1. Phân biệt **map thông thường**, **multimap**, **map tới tập hợp** và **map tới danh sách**.
2. Xác định rõ có **cho phép giá trị trùng cho cùng khóa** hay không, và có cần bảo toàn thứ tự chèn hay không.
3. Cài đặt các thao tác thêm cặp, lấy tất cả giá trị của một khóa, xóa một cặp và xóa toàn bộ khóa.
4. Phân tích độ phức tạp theo **số khóa khác nhau**, **tổng số cặp** và **số giá trị của một khóa**.
5. Chọn biểu diễn thích hợp cho nhóm dữ liệu, chỉ mục ngược, quan hệ nhiều–nhiều và đồ thị.

## 1. Vì sao một khóa có thể cần nhiều giá trị?

Giả sử một hệ thống quản lý ghi nhận quan hệ giữa **mã học phần** và **mã sinh viên**:

| Học phần (khóa) | Sinh viên (giá trị) |
| --- | --- |
| `CTDL` | `SV01` |
| `CTDL` | `SV02` |
| `CSDL` | `SV01` |
| `CTDL` | `SV03` |
| `LTNC` | `SV04` |

Ta muốn truy vấn “những sinh viên nào thuộc học phần CTDL?”. Kết quả đúng là **SV01, SV02, SV03**. Nếu dùng một map chỉ lưu một giá trị cho mỗi khóa:

```python
students_by_course = {}
students_by_course["CTDL"] = "SV01"
students_by_course["CTDL"] = "SV02"
students_by_course["CTDL"] = "SV03"

print(students_by_course)  # {'CTDL': 'SV03'}
```

Mỗi phép gán đã **thay thế giá trị cũ** của cùng một khóa. Đây là hành vi đúng của map thông thường, nhưng **không đúng với yêu cầu giữ nhiều liên kết**.

Ta cần biểu diễn như:

```text
CTDL ──→ [ SV01, SV02, SV03 ]
CSDL ──→ [ SV01 ]
LTNC ──→ [ SV04 ]
```

Hoặc giữ từng cặp riêng:

```text
(CTDL, SV01)
(CTDL, SV02)
(CSDL, SV01)
(CTDL, SV03)
(LTNC, SV04)
```

Hai cách lưu có thể cho **cùng nội dung logic** nếu API quy định giống nhau, nhưng khác cách truy cập, xóa, cấp phát bộ nhớ và biểu diễn các giá trị trùng.

### Một khóa nhiều giá trị không giống một giá trị có nhiều trường

Ví dụ, map `person_id → Person(name, age, address)` vẫn chỉ ánh xạ một ID tới **một bản ghi Person**, dù bản ghi có nhiều thuộc tính. Multimap mô tả **nhiều liên kết riêng** từ một khóa tới nhiều giá trị, với các phép toán như lấy tất cả giá trị hoặc loại bỏ một liên kết. Cần phân biệt hai dạng ngay từ đặc tả dữ liệu.

## 2. Đặc tả toán học và các ngữ nghĩa cần quyết định

Với tập khóa `K` và tập giá trị `V`, một map đơn thông thường có thể được xem là **hàm riêng phần**:

\[
f:K\rightharpoonup V,
\]

nghĩa là mỗi khóa có **tối đa một** giá trị đang được lưu. Một đa ánh xạ có thể được xem là:

\[
M:K\rightarrow\mathcal{C}(V),
\]

trong đó `\mathcal{C}(V)` là kiểu **bộ sưu tập các giá trị** được chọn: danh sách, tập hợp, đa tập hoặc cấu trúc chuyên biệt. Với biểu diễn không cho phép cặp trùng, cũng có thể coi dữ liệu là **quan hệ** `R\subseteq K\times V`. Nếu cho phép cùng một cặp lặp nhiều lần, mô hình phải mang thêm **bội số** (*multiplicity*), chứ một tập hợp cặp đơn thuần không biểu đạt đủ.

**Ba quyết định quan trọng nhất** là:

1. **Có cho phép cặp (khóa, giá trị) trùng không?** Ví dụ `(CTDL, SV01)` có được thêm hai lần không?
2. **Thứ tự các giá trị có quan trọng không?** Ví dụ sự kiện theo thời gian cần giữ thứ tự phát sinh; nhóm thành viên có thể không cần.
3. **Lấy/xóa một giá trị nghĩa là gì?** Xóa một lần xuất hiện, xóa mọi lần xuất hiện hay xóa cả khóa?

| Ngữ nghĩa nhóm giá trị | Có giữ giá trị trùng? | Có thứ tự theo vị trí? | Ví dụ phù hợp |
| --- | --- | --- | --- |
| **Danh sách** (*list*) | Có | Có, nếu cài đặt giữ thứ tự chèn | Các lần truy cập theo thứ tự thời gian; các dòng sự kiện |
| **Tập hợp** (*set*) | Không | Không mặc định; có thể dùng tập có sắp xếp | Mỗi sinh viên chỉ được đăng ký một lần vào học phần |
| **Đa tập** (*multiset/bag*) | Có, theo số lần xuất hiện | Không nhất thiết | Đếm số lần một cặp khóa–giá trị được ghi nhận |
| **Danh sách đã sắp xếp** | Tùy đặc tả | Theo thứ tự so sánh giá trị | Truy vấn giá trị theo khoảng; cần chi phí duy trì thứ tự |

**Không có một ngữ nghĩa trùng lặp chung cho mọi thứ được gọi là multimap.** Một số thư viện cho phép nhiều cặp có cùng cả khóa lẫn giá trị, trong khi một `Map<K, Set<V>>` cố ý loại bỏ cặp trùng. Phải ghi rõ yêu cầu thay vì chỉ dựa vào tên.

### Đếm cái gì: khóa hay cặp?

Đặt:

- `U`: số **khóa phân biệt** có ít nhất một liên kết.
- `P`: tổng số **cặp (khóa, giá trị)** được lưu, tính cả bản sao trùng nếu biểu diễn cho phép.
- `k_x`: số giá trị đang gắn với một khóa cụ thể `x`.

Với dữ liệu học phần ở mục 1, `U=3` và `P=5`; `k_{CTDL}=3`. Hai hàm `key_count()` và `pair_count()` không thể dùng thay cho nhau. Luôn có:

\[
P=\sum_{x\in\text{keys}} k_x,
\]

với giả định mỗi khóa được lưu có ít nhất một giá trị và `k_x` tính đúng số cặp.

## 3. Giao diện thao tác và ý nghĩa của xóa

Một API multimap có thể cung cấp:

| Thao tác | Ý nghĩa | Điều kiện và câu hỏi cần trả lời |
| --- | --- | --- |
| `add(key, value)` | Gắn thêm một giá trị với khóa | Có được thêm cặp trùng không? |
| `get_all(key)` | Lấy mọi giá trị của khóa | Trả bản sao, view hay iterator? Thứ tự nào? |
| `contains_key(key)` | Khóa có ít nhất một giá trị không? | Có giữ khóa rỗng không? |
| `contains_pair(key, value)` | Cặp này có hiện diện không? | Một hay nhiều lần xuất hiện không ảnh hưởng bool |
| `count(key)` | Có bao nhiêu giá trị gắn với khóa? | Có tính các lần trùng không? |
| `remove_one(key, value)` | Xóa đúng một lần xuất hiện của cặp | Không tìm thấy thì trả gì? |
| `remove_all_values(key, value)` | Xóa mọi lần xuất hiện của giá trị dưới khóa đó | Có phải phép toán riêng không? |
| `remove_key(key)` | Xóa **toàn bộ** cặp có khóa này | Không đồng nghĩa xóa một cặp |
| `keys()` / `items()` | Duyệt khóa hoặc toàn bộ cặp | Thứ tự khóa và giá trị được quy định thế nào? |

Giả sử:

```text
color ──→ [ red, blue, red ]
shape ──→ [ circle ]
```

Các kết quả khác nhau:

1. `remove_one(color, red)` → `color → [blue, red]`; chỉ xóa **một** lần xuất hiện.
2. `remove_all_values(color, red)` → `color → [blue]`; xóa **tất cả** lần xuất hiện của red.
3. `remove_key(color)` → không còn khóa color hoặc cặp nào thuộc nó; khóa shape vẫn giữ nguyên.

Trong một map tới set, chỉ có tối đa một red dưới color, nên `remove_one` và `remove_all_values` có thể cho cùng kết quả. Trong list hoặc multiset, chúng là hai thao tác khác nhau.

### Bất biến logic của một multimap

Nếu chọn chính sách **không lưu nhóm rỗng**, các bất biến thường gồm:

- Mỗi khóa trong map có **ít nhất một giá trị**.
- Tổng `pair_count`, nếu lưu riêng, bằng tổng kích thước mọi nhóm giá trị.
- `add` thành công tăng tổng số cặp **một đơn vị** nếu cho phép bản sao trùng; với set thì chỉ tăng khi cặp chưa có.
- `remove_one` thành công giảm tổng số cặp **một đơn vị**; nếu nhóm thành rỗng, xóa luôn khóa khỏi map.
- `remove_key` giảm `pair_count` đúng bằng số giá trị của khóa trước khi xóa.
- Nếu thứ tự chèn là một phần hợp đồng, các giá trị còn lại **không được bị đảo hoặc xáo trộn** sau khi xóa.

Chọn chính sách **cho phép lưu nhóm rỗng** cũng có thể hợp lệ, nhưng lúc đó `contains_key(x)` và `count(x)>0` **không tương đương**. Bài học sử dụng quy ước **không lưu khóa có nhóm rỗng** để API dễ suy luận.

## 4. Biểu diễn bằng map chứa các bộ sưu tập giá trị

Cách trực quan là `Map<K, Collection<V>>`: một cấu trúc map ngoài lưu **mỗi khóa một lần**, còn giá trị của nó là một nhóm:

```text
                  Map ngoài
             ┌─────────────────┐
             │ "CTDL"          │ ──→ [ SV01, SV02, SV03 ]
             ├─────────────────┤
             │ "CSDL"          │ ──→ [ SV01 ]
             ├─────────────────┤
             │ "LTNC"          │ ──→ [ SV04 ]
             └─────────────────┘

U = 3 khóa, P = 5 cặp.
```

**Map ngoài** có thể là bảng băm hoặc cây tìm kiếm cân bằng; **nhóm bên trong** có thể là mảng động, danh sách liên kết, hash set, cây set, multiset hoặc bộ đếm. Như vậy, cùng một giao diện multimap có thể được triển khai bằng nhiều cấu trúc nền tảng.

### Map tới danh sách

Ưu điểm:

- Ghi nhận từng lần thêm, kể cả giá trị trùng.
- Với mảng động như Python `list`, thêm cuối thường `O(1)` **khấu hao**.
- Giữ thứ tự giá trị nếu chỉ thêm cuối và khi xóa duy trì thứ tự các phần tử còn lại.
- Duyệt toàn bộ `k_x` giá trị của một khóa liên tiếp thường thuận tiện.

Đánh đổi:

- Tìm một giá trị trong nhóm chưa sắp xếp thường mất `O(k_x)`.
- Xóa một phần tử theo giá trị trong list thường mất `O(k_x)`, gồm tìm và dịch phần đuôi.
- Cần tránh trả trực tiếp list nội bộ cho mã bên ngoài nếu không muốn người dùng phá bất biến.

### Map tới set

Ưu điểm:

- Đảm bảo mỗi cặp `(key,value)` chỉ xuất hiện **tối đa một lần**.
- Với hash set, kiểm tra/tạo liên kết thường `O(1)` **kỳ vọng/trung bình** nếu hàm băm và phân bố khóa phù hợp.
- Với tree set cân bằng, thao tác tìm/thêm/xóa trong nhóm có thể `O(log k_x)` và duyệt theo thứ tự giá trị.

Đánh đổi:

- **Không biểu diễn được các bản sao trùng** nếu chúng có ý nghĩa.
- Hash set thường không cam kết thứ tự chèn hoặc thứ tự tăng dần.
- Tốn bộ nhớ metadata cho cấu trúc set, đôi khi lớn hơn list với nhóm rất nhỏ.

### Map tới đa tập hoặc bộ đếm

Nếu điều quan trọng là **mỗi giá trị xuất hiện bao nhiêu lần**, ta có thể lưu `Map<K, Counter<V>>`:

```text
color ──→ { red: 2, blue: 1 }
shape ──→ { circle: 1 }
```

Biểu diễn này tiết kiệm chỗ nếu cùng giá trị lặp rất nhiều, và dễ truy cập bội số. Nhưng nó **không lưu thứ tự từng sự kiện**: `[red, blue, red]` và `[red, red, blue]` đều tạo cùng Counter. Nếu phải tái hiện dòng sự kiện, nên dùng list hoặc một cấu trúc có thứ tự.

## 5. Biểu diễn bằng tập các cặp lặp khóa

Một hướng khác là lưu **mỗi liên kết thành một cặp riêng**, thay vì một khóa trỏ tới collection:

```text
PairMultimap:
    (CTDL, SV01)
    (CTDL, SV02)
    (CTDL, SV03)
    (CSDL, SV01)
    (LTNC, SV04)
```

Ở mô hình này, cùng một khóa được ghi nhiều lần. Các triển khai phổ biến:

| Biểu diễn | Cách tìm các giá trị của khóa x | Cách thêm liên kết | Phù hợp khi |
| --- | --- | --- | --- |
| **Cây tìm kiếm cân bằng trên khóa, chứa từng cặp** | Tìm khoảng các cặp có khóa x, rồi duyệt | Chèn một nút cho mỗi cặp | Muốn duyệt khóa theo thứ tự, tìm khoảng theo khóa |
| **Bảng băm multimap** | Băm x tới các cặp tương đương | Thêm cặp vào cấu trúc băm | Chủ yếu tìm chính xác khóa, không yêu cầu sắp xếp |
| **Mảng các cặp đã sắp xếp theo khóa** | Tìm biên bằng tìm kiếm nhị phân rồi duyệt đoạn | Chèn có thể cần dịch nhiều phần tử | Ít cập nhật, nhiều truy vấn đọc, lưu trữ gọn |
| **Danh sách cặp chưa đánh chỉ mục** | Quét toàn bộ P cặp | Thêm cuối dễ | Dữ liệu rất nhỏ hoặc log ghi trước khi lập chỉ mục |

### Khác nhau giữa hai kiểu biểu diễn

`Map<K,List<V>>` lưu **U mục trong map ngoài**, mỗi mục chứa một nhóm giá trị. Một cấu trúc multimap lưu cặp riêng có thể chứa **P nút/cặp** trong chỉ mục. Với dữ liệu một khóa gắn nhiều giá trị, hai cách có tỷ lệ metadata và đặc điểm cache khác nhau; không có lựa chọn tối ưu cho mọi tình huống.

Cả hai đều có thể triển khai API `add, get_all, remove_one, remove_key`, nhưng **chi phí khác nhau**. Ví dụ xóa một cặp theo khóa và giá trị có thể phải quét list trong map ngoài, còn multimap dựa trên cây tìm được **khoảng khóa** trước rồi cần kiểm tra các giá trị trong khoảng đó.

## 6. Cài đặt Python: Map tới List với ngữ nghĩa cho phép trùng

Ví dụ sau chủ động định nghĩa một multimap với những quyết định:

- **Cho phép** cùng một cặp khóa–giá trị xuất hiện nhiều lần.
- Giữ **thứ tự thêm giá trị của từng khóa**.
- Không lưu khóa có nhóm rỗng.
- `get_all` trả một **tuple độc lập** để người gọi không thể sửa trực tiếp list nội bộ.
- `remove_one` chỉ xóa **một** lần xuất hiện; `remove_key` xóa toàn bộ cặp thuộc khóa.

```python
class MultiMap:
    def __init__(self):
        self._groups = {}     # key -> list[value]
        self._pair_count = 0

    def add(self, key, value):
        if key not in self._groups:
            self._groups[key] = []
        self._groups[key].append(value)
        self._pair_count += 1

    def get_all(self, key):
        # Không tạo khóa rỗng và không trả list nội bộ.
        return tuple(self._groups.get(key, ()))

    def count(self, key):
        return len(self._groups.get(key, ()))

    def contains_key(self, key):
        return key in self._groups

    def contains_pair(self, key, value):
        return value in self._groups.get(key, ())

    def remove_one(self, key, value):
        group = self._groups.get(key)
        if group is None:
            return False
        try:
            group.remove(value)   # Xóa lần xuất hiện đầu tiên.
        except ValueError:
            return False

        self._pair_count -= 1
        if not group:
            del self._groups[key]
        return True

    def remove_key(self, key):
        group = self._groups.pop(key, None)
        if group is None:
            return 0
        removed = len(group)
        self._pair_count -= removed
        return removed

    def key_count(self):
        return len(self._groups)

    def pair_count(self):
        return self._pair_count

    def items(self):
        # Duyệt từng cặp theo thứ tự khóa được đưa vào dict,
        # rồi theo thứ tự của list giá trị của khóa đó.
        for key, group in self._groups.items():
            for value in group:
                yield key, value


m = MultiMap()
m.add("CTDL", "SV01")
m.add("CTDL", "SV02")
m.add("CSDL", "SV01")
m.add("CTDL", "SV01")  # Cặp trùng: cố ý được giữ lại.

print(m.get_all("CTDL"))             # ('SV01', 'SV02', 'SV01')
print(m.count("CTDL"))               # 3
print(m.key_count(), m.pair_count()) # 2 4

print(m.remove_one("CTDL", "SV01"))   # True
print(m.get_all("CTDL"))             # ('SV02', 'SV01')
print(m.pair_count())                # 3

print(m.remove_key("CTDL"))          # 2 (xóa mọi giá trị còn lại)
print(list(m.items()))               # [('CSDL', 'SV01')]
print(m.key_count(), m.pair_count()) # 1 1
print(m.get_all("UNKNOWN"))          # ()
```

### Vì sao không trả thẳng list nội bộ?

Nếu `get_all` trả `self._groups[key]`, người dùng có thể gọi `append` hoặc `clear` trực tiếp trên list ấy mà không cập nhật `_pair_count`. Khi đó metadata tổng số cặp trở nên sai. Trả `tuple(...)` tạo một **snapshot nông**: không cho thêm/xóa phần tử qua tuple, nhưng **không sao chép sâu** đối tượng giá trị mutable được chứa bên trong.

Snapshot cho một khóa có `k` giá trị phải tạo tuple dài `k`, tốn **O(k)** thời gian và vùng chứa mới. Một API tối ưu có thể cung cấp iterator hoặc view chỉ đọc để tránh sao chép, nhưng phải quy định rõ điều gì xảy ra khi multimap bị sửa trong lúc iterator còn tồn tại.

### Vì sao không dùng truy cập tạo khóa ngầm khi chỉ đọc?

Trong Python, có thể dùng `defaultdict(list)` rất tiện khi xây dữ liệu:

```python
from collections import defaultdict

groups = defaultdict(list)
groups["CTDL"].append("SV01")
groups["CTDL"].append("SV02")
print(groups["CTDL"])  # ['SV01', 'SV02']
```

Tuy nhiên, đọc `groups["UNKNOWN"]` ở đây sẽ **tự tạo** nhóm rỗng. Nếu bất biến của API là **không giữ khóa có nhóm rỗng**, nên dùng `groups.get("UNKNOWN", ())` cho truy vấn hoặc bao gói logic như lớp `MultiMap` ở trên. Với `dict` thông thường, `setdefault(key, [])` cũng có thể tạo khóa rỗng trước khi thêm.

## 7. Multimap trong C++: nhiều cặp có khóa tương đương

Thư viện chuẩn C++ cung cấp `std::multimap<Key, Value>`: mỗi phần tử của container là **một cặp khóa–giá trị**, và **nhiều cặp có thể có các khóa tương đương** theo bộ so sánh được dùng. Các phần tử được duyệt theo thứ tự khóa của cây; nó khác `std::map`, nơi mỗi khóa tương đương chỉ có tối đa một phần tử.

Ví dụ C++17:

```cpp
#include <iostream>
#include <map>
#include <string>

int main() {
    std::multimap<std::string, std::string> course_students;

    course_students.emplace("CTDL", "SV01");
    course_students.emplace("CTDL", "SV02");
    course_students.emplace("CSDL", "SV01");
    course_students.emplace("CTDL", "SV01"); // Cho phép cặp trùng.

    // equal_range trả về hai iterator chỉ biên của nhóm khóa CTDL.
    auto range = course_students.equal_range("CTDL");
    for (auto it = range.first; it != range.second; ++it) {
        std::cout << it->first << ": " << it->second << "\n";
    }

    std::cout << "So cap CTDL: "
              << course_students.count("CTDL") << "\n"; // 3

    // erase(iterator) loại đúng MỘT phần tử cụ thể.
    auto one = course_students.find("CTDL");
    if (one != course_students.end()) {
        course_students.erase(one);
    }

    std::cout << "Sau erase(iterator): "
              << course_students.count("CTDL") << "\n"; // 2

    // erase(key) loại TOÀN BỘ cặp có khóa tương đương.
    auto removed = course_students.erase("CTDL");
    std::cout << "So cap vua xoa: " << removed << "\n"; // 2
    std::cout << "So cap con lai: "
              << course_students.size() << "\n"; // 1
}
```

**Chú ý đặc biệt:** `erase(iterator)` và `erase(key)` không tương đương. Với `std::multimap`, xóa bằng khóa sẽ loại **mọi phần tử có khóa tương đương**, không chỉ phần tử đầu tiên. Muốn xóa một cặp **có cả giá trị cụ thể**, phải duyệt khoảng khóa, kiểm tra giá trị và xóa đúng iterator mong muốn:

```cpp
// Xóa đúng một cặp ("CTDL", "SV01") nếu tìm thấy.
auto range = course_students.equal_range("CTDL");
for (auto it = range.first; it != range.second; ++it) {
    if (it->second == "SV01") {
        course_students.erase(it);
        break;
    }
}
```

Đoạn cuối là minh họa **cú pháp đặt trong cùng ngữ cảnh chương trình có biến course_students**; nó không nối tiếp trực tiếp ví dụ trước theo nghĩa dữ liệu còn tồn tại, bởi ví dụ trước đã xóa hết các cặp CTDL. Khi sử dụng thực tế, hãy chạy đoạn xóa cặp **trước** thao tác `erase("CTDL")`.

### So sánh với map của vector trong C++

Nếu muốn một khóa được lưu **một lần** và có một vector giá trị:

```cpp
#include <map>
#include <string>
#include <vector>

std::map<std::string, std::vector<std::string>> groups;
groups["CTDL"].push_back("SV01");
groups["CTDL"].push_back("SV02");
groups["CTDL"].push_back("SV01");  // Giữ bản sao trùng.

auto it = groups.find("CTDL");
if (it != groups.end()) {
    for (const auto& student : it->second) {
        // Xử lý từng student.
    }
}
```

`std::map` sắp xếp các khóa; `std::vector` giữ thứ tự các giá trị trong một nhóm và có thể tăng dung lượng động. Toán tử `groups[key]` tự tạo một vector rỗng nếu key chưa tồn tại; vì vậy, khi **chỉ muốn kiểm tra** một khóa, dùng `find` sẽ tránh việc tạo nhóm rỗng ngoài ý muốn.

Một lựa chọn khác là `std::unordered_multimap`, tập trung vào tra cứu khóa dựa trên **bảng băm**. Khác `std::multimap`, nó không cung cấp thứ tự tăng dần theo khóa. Việc duyệt không nên được coi là thứ tự thời gian chèn nếu API không cam kết điều ấy. Cả hai kiểu đều cho phép khóa lặp, nên phải hiểu đúng `equal_range` và quy tắc xóa.

## 8. Độ phức tạp: phải phân biệt U, P và k

Ký hiệu:

- `U` là số khóa phân biệt có dữ liệu;
- `P` là tổng số cặp được lưu;
- `k` là số giá trị của khóa đang truy vấn, với `0 ≤ k ≤ P`.

**Lấy tất cả k giá trị** luôn cần ít nhất `Ω(k)` thời gian để **xuất đủ k giá trị** nếu API thực sự sao chép/duyệt và trả chúng cho người dùng. Tra cứu địa chỉ một nhóm có thể O(1), nhưng **không có nghĩa vật liệu hóa cả nhóm là O(1)**.

### Bảng so sánh các biểu diễn điển hình

Trong bảng này, bảng băm được phân tích theo **chi phí kỳ vọng/trung bình trong điều kiện băm phù hợp**; cây giả định **cân bằng**; vector và list giả định chi phí xử lý một phần tử là hằng số:

| Biểu diễn | Tìm nhóm khóa | Thêm một cặp | Lấy/duyệt k giá trị | Xóa một cặp bằng khóa + giá trị |
| --- | --- | --- | --- | --- |
| **HashMap<K, List<V>>** | O(1) trung bình | O(1) khấu hao trung bình khi thêm cuối | O(k) để duyệt/sao chép | O(k) do tìm và dịch trong list |
| **TreeMap<K, List<V>>** | O(log U) | O(log U) để tra khóa, thêm cuối O(1) khấu hao | O(log U + k) tính từ lúc tra khóa | O(log U + k) |
| **HashMap<K, HashSet<V>>** | O(1) trung bình | O(1) trung bình nếu cặp chưa có | O(k) để duyệt, không bảo đảm thứ tự | O(1) trung bình khi đã có key và value |
| **TreeMap<K, TreeSet<V>>** | O(log U) | O(log U + log(k+1)) | O(log U + k), theo thứ tự set | O(log U + log(k+1)) |
| **`std::multimap` dạng cây cân bằng** | O(log P) để xác định khoảng khóa | O(log P) mỗi cặp | O(log P + k) gồm tìm biên và duyệt | O(log P + k) nếu phải quét k giá trị cùng khóa |
| **Mảng cặp sắp xếp theo khóa** | O(log P) để tìm biên | O(P) trường hợp xấu do dịch phần tử | O(log P + k) | O(P) trường hợp xấu do tìm và dịch |

**Các ghi chú cần đọc cùng bảng:**

1. Chi phí `HashMap<K, List<V>>` của thao tác thêm giả định `hash/equals` của khóa không tốn quá nhiều và thêm cuối list động có chi phí khấu hao O(1). Một lần tăng dung lượng list hoặc bảng băm có thể tốn tuyến tính ở kích thước tương ứng.
2. Đối với `HashMap<K, HashSet<V>>`, **cặp trùng không làm tăng số giá trị** và việc duy trì set có metadata riêng. Bảng ghi chi phí xóa cặp với ngữ nghĩa set, không phải xóa một bản sao trùng.
3. `std::multimap` được tổ chức theo khóa; nếu muốn tìm một giá trị cụ thể trong nhóm khóa, vẫn có thể phải kiểm tra tới k cặp. Nếu đã **có iterator tới đúng phần tử**, bước gỡ phần tử có chi phí khác với bước tìm kiếm nó.
4. Bảng băm có thể rơi vào trường hợp xấu **O(P)** nếu các khóa va chạm nghiêm trọng; không nên tuyên bố O(1) tuyệt đối cho mọi đầu vào.
5. Nếu `hash`, so sánh giá trị hoặc sao chép payload phức tạp, phải cộng thêm chi phí của chúng. Bảng nói về cấu trúc và xem thao tác trên khóa/giá trị đơn giản có chi phí hằng số.

### Chi phí xóa cả khóa

Với `HashMap<K,List<V>>`, tìm và gỡ **mục khóa** trong bảng băm thường O(1) trung bình; nhưng **giải phóng hoặc hủy k giá trị** trong nhóm có thể cần O(k). Với `std::multimap`, xóa tất cả các cặp có một khóa có độ phức tạp **O(log P + k)** theo số cặp tương đương bị xóa, trong mô hình cây cân bằng. Không nên che giấu chi phí hủy dữ liệu chỉ vì thao tác bỏ tham chiếu khỏi map ngoài trông rất ngắn.

### Không gian lưu trữ

`Map<K,List<V>>` thông thường cần lưu **U khóa** và tổng cộng **P vị trí giá trị**, nên bộ nhớ dữ liệu và metadata cơ bản là **O(U+P)**, chưa tính kích thước payload được tham chiếu, phần capacity dự phòng và chi phí cấp phát. Một multimap cây lưu riêng P cặp có số nút **O(P)**, với chi phí liên kết và metadata tại từng nút.

Nếu một khóa có cực nhiều giá trị, chi phí của một truy vấn trả tất cả giá trị có thể chi phối thời gian hơn cả việc tìm khóa. Ví dụ, tìm nhóm theo bảng băm mất O(1) trung bình nhưng trả một triệu giá trị phải xử lý khoảng một triệu phần tử.

## 9. Bất biến, quyền sở hữu và những sai sót thường gặp

Ngoài bất biến đếm đúng số cặp, cách cài đặt multimap còn có những ràng buộc về **khóa**, **giá trị**, **thứ tự** và **vòng đời**:

| Ràng buộc | Vì sao quan trọng? | Lỗi thường gặp |
| --- | --- | --- |
| Khóa được so sánh/băm nhất quán | Map cần biết hai khóa có được coi là bằng nhau không | Đổi trạng thái một đối tượng đang làm khóa khiến hash/equality thay đổi |
| Không lưu nhóm rỗng nếu API yêu cầu | Giúp `contains_key` tương đương với `count>0` | Xóa giá trị cuối nhưng quên xóa khóa |
| Tổng số cặp nhất quán | `pair_count = tổng kích thước nhóm` | Trả trực tiếp list nội bộ, người gọi tự append hoặc clear |
| Giữ đúng ngữ nghĩa trùng | List cho phép bản sao, set không | Dùng set cho dữ liệu cần đếm lần xuất hiện |
| Giữ đúng thứ tự nếu đã cam kết | Nhật ký và lịch sử cần trình tự chính xác | Dùng hash set rồi giả định thứ tự chèn được giữ |
| Quản lý lifetime của view/iterator | Sửa map hoặc nhóm có thể vô hiệu hóa iterator | Dùng iterator/con trỏ sau khi nhóm bị xóa hoặc buffer vector tăng dung lượng |
| Xử lý thất bại cấp phát/ngoại lệ | Tránh cập nhật một nửa và sai metadata | Tăng bộ đếm cặp trước khi append thành công |

### Khóa mutable: đặc biệt nguy hiểm trong bảng băm

Trong bảng băm, thuật toán chọn vị trí lưu dựa trên giá trị băm của khóa. Nếu dùng một đối tượng làm khóa mà thay đổi các thuộc tính có ảnh hưởng tới `hash`/`equals` khi khóa đang ở trong bảng, việc tìm lại có thể thất bại hoặc vi phạm hợp đồng container. Nên dùng khóa **không đổi về mặt so sánh và băm** (ví dụ chuỗi bất biến, ID ổn định) trong thời gian chúng nằm trong map.

### Giá trị mutable và bản sao nông

Trả `tuple(values)` bảo vệ **cấu trúc danh sách nhóm** khỏi thêm/xóa ngoài ý muốn, nhưng nếu giá trị là một object có thể sửa, tuple vẫn giữ **tham chiếu tới chính object ấy**. Thay đổi thuộc tính của object có thể ảnh hưởng dữ liệu mà những nơi khác nhìn thấy. Nếu yêu cầu cách ly hoàn toàn, cần chính sách **copy sâu**, dữ liệu bất biến hoặc phân quyền sửa.

### Thứ tự khóa và thứ tự giá trị là hai yêu cầu độc lập

Map ngoài có thể giữ thứ tự chèn khóa, sắp xếp theo khóa hoặc không cam kết thứ tự. Collection bên trong lại có thể giữ thứ tự thêm giá trị, sắp theo giá trị hoặc hoàn toàn không có thứ tự. Ví dụ `std::map<K,std::vector<V>>` sắp khóa theo bộ so sánh nhưng giữ thứ tự thêm trong vector; `dict<K,list<V>>` của Python hiện đại giữ thứ tự chèn khóa trong khi list giữ thứ tự phần tử. Không được coi “multimap có thứ tự” là một đặc tính mơ hồ mà không nói **thứ tự của cái gì**.

### Khi nhiều luồng cùng thêm/xóa

Các ví dụ trước là **một luồng**. Nếu hai luồng đồng thời thêm vào cùng một nhóm hoặc một luồng đang duyệt trong khi luồng khác xóa, các thao tác trên map/list và bộ đếm cặp có thể bị đua dữ liệu hoặc tạo kết quả không nhất quán. Cần đồng bộ, cấu trúc đồng thời chuyên dụng hoặc thiết kế snapshot/phiên bản tùy yêu cầu. Việc mỗi thao tác bảng băm trung bình O(1) **không có nghĩa** thao tác đó tự an toàn khi chạy đồng thời.

## 10. Các ứng dụng điển hình và chọn đúng ngữ nghĩa

### 10.1. Chỉ mục ngược: từ từ khóa tới nhiều tài liệu

Một công cụ tìm kiếm có thể xây **inverted index**:

```text
"graph" ──→ {doc_2, doc_5, doc_8}
"array" ──→ {doc_1, doc_5}
"stack" ──→ {doc_3, doc_8}
```

Nếu mục tiêu chỉ biết **tài liệu nào chứa một từ**, `Map<Word, Set<DocumentId>>` tránh trùng doc ID không cần thiết. Nếu cần thống kê **vị trí mỗi lần xuất hiện**, giá trị có thể là danh sách các vị trí hoặc một cấu trúc posting phức tạp; chỉ lưu set ID sẽ làm mất dữ liệu đó.

### 10.2. Đồ thị: danh sách kề là một cách đa ánh xạ

Với đồ thị có đỉnh A, B, C và các cạnh có hướng A→B, A→C, B→C, ta có:

```text
A ──→ [B, C]
B ──→ [C]
C ──→ []
```

Đây là ánh xạ **đỉnh → các đỉnh kề**, thường cài bằng map hoặc mảng chỉ số tới list/set giá trị. Cần lưu ý: đỉnh C dù không có cạnh đi ra vẫn có thể phải được giữ là một **đỉnh tồn tại** trong đồ thị. Vì thế, **quy ước không lưu nhóm rỗng của ví dụ multimap ở mục 3 không thể tự động áp dụng cho danh sách đỉnh đầy đủ**. Mô hình đồ thị có thể cần một tập đỉnh riêng, hoặc cho phép lưu `C → []` để giữ thông tin đỉnh.

Nếu đồ thị cho phép nhiều cạnh song song từ A tới B, dùng list có thể biểu diễn nhiều lần B; nếu là đồ thị đơn và chỉ cần biết có cạnh hay không, dùng set để loại bỏ trùng. Những yêu cầu này quyết định cả cấu trúc nền tảng và thuật toán xóa cạnh.

### 10.3. Nhóm dữ liệu theo thuộc tính

Khi xử lý một bảng bản ghi, ta có thể nhóm theo thành phố:

```python
people = [
    ("An", "Ha Noi"),
    ("Binh", "Da Nang"),
    ("Chi", "Ha Noi"),
    ("Dung", "Da Nang"),
]

groups = {}
for name, city in people:
    groups.setdefault(city, []).append(name)

print(groups["Ha Noi"])  # ['An', 'Chi']
print(groups["Da Nang"]) # ['Binh', 'Dung']
```

Map tới list thuận tiện vì mỗi bản ghi tạo thêm một giá trị trong nhóm. Nếu một người có thể xuất hiện ở nhiều dòng và ứng dụng cần giữ đúng các dòng đầu vào, list sẽ phù hợp hơn set. Nếu yêu cầu danh sách người **không trùng**, set có thể tốt hơn.

### 10.4. Lịch sử sự kiện và số lần xuất hiện

Với ánh xạ `user_id → các sự kiện theo thời gian`, list giữ được lịch sử:

```text
user_7 ──→ [login, view, view, logout]
```

Đổi sang set sẽ chỉ còn các tên sự kiện riêng biệt, làm mất **sự kiện view thứ hai** và thứ tự thời gian. Đổi sang Counter giữ được số lần xuất hiện nhưng không phục hồi đầy đủ thứ tự `login → view → view → logout`. Cần chọn bộ sưu tập theo điều ứng dụng thực sự cần truy vấn.

### 10.5. Quan hệ một–nhiều và nhiều–nhiều trong cơ sở dữ liệu

Một hệ quản trị cơ sở dữ liệu quan hệ thường lưu các liên kết trong bảng các cặp, ví dụ:

```sql
CREATE TABLE Enrollment (
    student_id VARCHAR(20) NOT NULL,
    course_id  VARCHAR(20) NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

SELECT student_id
FROM Enrollment
WHERE course_id = 'CTDL'
ORDER BY student_id;
```

Khóa chính ghép ở đây **cấm một sinh viên đăng ký trùng cùng học phần**; vậy tập cặp có ngữ nghĩa gần `Map<Course, Set<Student>>`. Nếu nghiệp vụ cho phép ghi nhiều **lần đăng ký riêng** cho cùng cặp, cần định danh từng lần hoặc một khóa chính khác. Cơ sở dữ liệu **không bảo đảm thứ tự kết quả nếu thiếu ORDER BY**; đây là khác biệt quan trọng giữa xem nhiều giá trị như một list có thứ tự và xem chúng như quan hệ không có thứ tự.

## 11. Quy trình quyết định biểu diễn

Khi gặp yêu cầu “một khóa có nhiều giá trị”, đừng vội chọn tên kiểu dữ liệu. Hãy lần lượt trả lời:

1. **Khóa có thể trùng nhưng cặp có được trùng không?** Nếu không, dùng set bên trong hoặc cấu trúc có ràng buộc unique.
2. **Thứ tự giá trị có quan trọng không?** Nếu cần lịch sử, ưu tiên list hoặc cấu trúc theo thời gian; nếu cần thứ tự theo giá trị, cân nhắc tree set/list sắp xếp.
3. **Phép toán nào chiếm ưu thế?** Thêm nhiều, truy vấn tất cả, kiểm tra cặp tồn tại, xóa một bản sao hay xóa toàn bộ nhóm?
4. **Quy mô phân bố thế nào?** Có nhiều khóa với nhóm rất nhỏ hay vài khóa có nhóm rất lớn? Biến `U` và `k` có thể quan trọng hơn `P` đơn thuần.
5. **Có cần truy vấn khoảng khóa hoặc duyệt theo thứ tự khóa không?** Nếu có, cây cân bằng/sắp xếp có ích; nếu chỉ tra chính xác khóa, bảng băm thường đơn giản hơn.
6. **Có cần iterator/view ổn định không?** Nếu mã bên ngoài giữ tham chiếu vào vector/list hoặc vào các cặp, phải xét cấp phát lại và xóa.
7. **Quy ước khóa rỗng là gì?** Xóa khóa khi nhóm rỗng hay giữ để biểu diễn một thực thể vẫn tồn tại, như đỉnh đồ thị không có cạnh?
8. **Đã đo hiệu năng thực tế chưa?** Với nhiều cặp và nhóm lớn, cần tính chi phí sao chép khi trả toàn bộ giá trị, metadata cho mỗi nút, cache và hiệu năng hash/equality.

### Bảng quyết định nhanh

| Nhu cầu chủ đạo | Biểu diễn nên cân nhắc | Lý do |
| --- | --- | --- |
| Giữ mọi lần xuất hiện, duyệt theo thứ tự thêm | `HashMap<K, List<V>>` | List bảo toàn bản sao trùng và vị trí tương đối. |
| Mỗi cặp chỉ được lưu một lần | `HashMap<K, HashSet<V>>` | Khử trùng và tra cứu cặp nhanh trung bình. |
| Sắp khóa và duyệt nhóm theo khóa | `TreeMap<K, List<V>>` hoặc `std::multimap` | Khóa được tổ chức có thứ tự. |
| Chủ yếu tìm khóa trong dữ liệu gần như bất biến | Mảng các cặp đã sắp xếp | Dữ liệu liên tiếp, tìm bằng nhị phân, giảm nhiều metadata. |
| Bản sao trùng nhiều, chỉ quan tâm bội số | `Map<K, Counter<V>>` | Gom các bản sao giống nhau thành bộ đếm. |
| Cần biểu diễn nhiều cạnh song song trong đồ thị | Danh sách kề dùng list các cạnh | Mỗi cạnh xuất hiện là một liên kết riêng. |

## 12. Bài tập tự kiểm tra

### Bài 1 — Đếm khóa và cặp

Cho các cặp: `(A,1), (A,2), (B,1), (A,1), (C,3)`. Nếu cho phép cặp trùng, có bao nhiêu khóa phân biệt, bao nhiêu cặp và bao nhiêu giá trị gắn với A?

**Đáp án:** `U=3` khóa (A, B, C); `P=5` cặp; `k_A=3` gồm `[1,2,1]` nếu giữ thứ tự thêm.

### Bài 2 — List hay set?

Một hệ thống cần lưu từng lần người dùng nhấn nút “Thích”, kể cả nhiều lần nhấn của cùng người, để phân tích lịch sử tương tác. Nên dùng `Map<User, List<Event>>` hay `Map<User, Set<Event>>`?

**Đáp án:** List hoặc bản ghi sự kiện có thời gian/ID phù hợp hơn vì cần giữ **từng lần xuất hiện**, gồm cả bản sao trùng. Set làm mất thông tin số lần và thứ tự.

### Bài 3 — Xóa một cặp và xóa cả khóa

Đa ánh xạ có `A → [3, 5, 3]` và `B → [7]`. Sau `remove_one(A,3)` rồi `remove_key(B)`, dữ liệu còn gì và `P` bằng bao nhiêu?

**Đáp án:** Còn `A → [5,3]`, khóa B biến mất, `P=2`. Xóa một lần xuất hiện không xóa tất cả giá trị 3.

### Bài 4 — Lỗi metadata

Một lớp multimap lưu tổng số cặp trong biến `pair_count` nhưng trả thẳng list nội bộ của khóa A cho người gọi. Người gọi gọi `clear()` trên list đó. Bất biến nào bị phá?

**Đáp án:** `pair_count` không còn bằng tổng số phần tử các nhóm; nếu nhóm A rỗng mà khóa vẫn được giữ, còn vi phạm quy ước **không giữ nhóm rỗng**.

### Bài 5 — Chi phí trả tất cả giá trị

Giả sử hash map tìm khóa A có chi phí O(1) trung bình, nhưng A có một triệu giá trị. Việc tạo một list mới chứa toàn bộ giá trị của A có là O(1) không?

**Đáp án:** Không. Việc sao chép/duyệt một triệu giá trị mất **Θ(k)** theo kích thước nhóm `k`, dù tìm tham chiếu đến nhóm nhanh.

### Bài 6 — C++ xóa bằng khóa

Một `std::multimap` có ba cặp khóa A và hai cặp khóa B. Sau `erase("A")`, bao nhiêu cặp có khóa A còn lại? Vì sao `erase(iterator)` khác?

**Đáp án:** Còn **0** cặp khóa A; `erase("A")` loại tất cả các cặp có khóa tương đương A. `erase(iterator)` chỉ loại đúng **một cặp** ở vị trí được chỉ định.

### Bài 7 — Đồ thị và khóa rỗng

Đồ thị có ba đỉnh A, B, C; A nối tới B, B nối tới A, còn C không có cạnh đi ra. Nếu xóa mọi nhóm rỗng khỏi map danh sách kề, tại sao không nên coi C là “đỉnh không tồn tại”?

**Đáp án:** Multimap cạnh đi ra không lưu giá trị cho C chỉ nói **C không có cạnh đi ra**, không có nghĩa C không thuộc tập đỉnh. Cần lưu tập đỉnh riêng hoặc giữ mục `C → []` trong biểu diễn đồ thị.

### Bài 8 — Chọn cấu trúc cho chỉ mục ngược

Hệ thống tìm kiếm cần lưu mỗi từ khóa gắn với những ID tài liệu chứa nó, không muốn ID tài liệu trùng dưới cùng một từ khóa. Cần trả nhanh tập các tài liệu chứa một từ. Nên chọn nhóm giá trị dạng list hay set?

**Đáp án:** `Map<Word, Set<DocumentId>>` thường phù hợp vì khử trùng và hỗ trợ kiểm tra liên kết nhanh; nếu cần vị trí từng lần xuất hiện của từ, phải lưu thêm cấu trúc biểu diễn vị trí.

### Bài 9 — So sánh cách biểu diễn

Một khóa `hot` có 100.000 giá trị, còn hàng nghìn khóa khác chỉ có một giá trị. Tại sao một cây multimap lưu mỗi cặp thành nút riêng có thể tốn nhiều metadata hơn `Map<K, List<V>>`? Có phải vì vậy cách sau luôn tốt hơn?

**Gợi ý đáp án:** Cây theo cặp có nhiều nút và liên kết quản lý cho 100.000 cặp cùng khóa; map tới list thường lưu khóa một lần rồi nhóm giá trị trong một buffer có khả năng cục bộ tốt. Tuy nhiên, thứ tự khóa, thao tác xóa/duyệt và yêu cầu địa chỉ/iterator ổn định có thể khiến cây multimap phù hợp hơn.

---

**Ghi nhớ:** **Multimap** mô tả quan hệ **một khóa tới nhiều giá trị**, nhưng **ngữ nghĩa của nhóm giá trị** quyết định liệu cặp trùng và thứ tự có được giữ hay không. `Map<K,List<V>>` thuận lợi cho lịch sử và bản sao trùng; `Map<K,Set<V>>` thuận lợi cho liên kết duy nhất; multimap lưu từng cặp phù hợp những API và chỉ mục khác. Khi phân tích chi phí, hãy phân biệt **U khóa phân biệt**, **P cặp tổng cộng** và **k giá trị cần truy vấn**, đồng thời xác định rõ **xóa một cặp hay xóa toàn bộ khóa** trước khi chọn biểu diễn.
