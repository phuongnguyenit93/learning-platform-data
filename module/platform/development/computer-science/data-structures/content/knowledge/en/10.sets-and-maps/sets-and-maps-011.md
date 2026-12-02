# Khung nhìn khóa, giá trị, cặp khóa–giá trị và thay đổi trên cấu trúc gốc

Một **ánh xạ (map/dictionary)** liên kết mỗi khóa với một giá trị. Khi làm việc với ánh xạ, đôi lúc ta chỉ cần xem **tập khóa**, đôi lúc cần duyệt **các giá trị**, và đôi lúc phải xử lý **từng cặp khóa–giá trị**. Nhiều ngôn ngữ cung cấp những giao diện gọi là **khung nhìn (view)** cho ba nhu cầu ấy.

Điểm quan trọng: một khung nhìn thường **không phải bản sao độc lập**. Trong Python, `d.keys()`, `d.values()` và `d.items()` trả về các **dictionary view objects** phản ánh trạng thái **hiện tại** của cùng dictionary `d`. Nếu chương trình thêm khóa mới, xóa khóa cũ hoặc gán lại giá trị trong dictionary gốc, khung nhìn sẽ thể hiện thay đổi ở lần đọc tiếp theo. Điều này tiện cho việc quan sát dữ liệu, nhưng cũng tạo ra bẫy khi duyệt và sửa cùng một ánh xạ.

Bài thuộc chương **Tập hợp và ánh xạ** trong mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này làm rõ **khung nhìn khóa, giá trị, cặp khóa–giá trị và mối liên hệ của chúng với cấu trúc gốc**, lấy Python `dict` làm mô hình chính, rồi đối chiếu với các cách dùng set/map trong thiết kế dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **set** lưu phần tử duy nhất với **map** lưu ánh xạ từ khóa duy nhất sang giá trị; nhận ra giá trị của map được phép trùng.
2. Nêu ý nghĩa của `keys()`, `values()`, `items()` và giải thích chúng là **view động**, không phải danh sách đã sao chép.
3. Dự đoán chính xác khung nhìn sẽ thể hiện gì sau khi **thêm khóa**, **xóa khóa**, **gán lại giá trị** hoặc **thay đổi nội dung một đối tượng giá trị**.
4. Phân biệt **view**, **iterator**, **snapshot**, **bản sao nông** và **bản sao sâu**.
5. Sử dụng phép thuộc `in`, phép toán tập hợp trên key view và item view khi thích hợp; không xem value view là set.
6. Nhận biết trường hợp **không an toàn khi thay đổi kích thước dictionary trong lúc đang duyệt**, và áp dụng các cách thay thế.
7. Phân tích chi phí tạo view, duyệt, tra cứu, sao chép và kết hợp hai khung nhìn.
8. Chọn giữa quan sát trực tiếp và chụp ảnh trạng thái cho các tình huống thống kê, đồng bộ cấu hình, so sánh dữ liệu và kiểm toán.

## 2. Từ set và map tới các khung nhìn

### 2.1. Set chỉ giữ các phần tử phân biệt

**Tập hợp (set)** mô hình hóa một tập phần tử không trùng theo quan hệ bằng nhau đã định nghĩa:

~~~python
topics = {"mảng", "heap", "mảng", "cây"}

assert topics == {"mảng", "heap", "cây"}
assert "heap" in topics
assert len(topics) == 3
~~~

Mỗi phần tử chỉ xuất hiện một lần về mặt ngữ nghĩa tập hợp. Set hữu ích cho câu hỏi **“x có thuộc tập không?”**, loại trùng, giao/hợp/hiệu các tập, và theo dõi các đối tượng đã thăm trong thuật toán đồ thị.

Trong Python, phần tử của `set` cần **hashable**. Không nên suy ra từ đó rằng set có thứ tự chỉ số như mảng; một `set` thông thường không hỗ trợ `set[0]`.

### 2.2. Map lưu cặp khóa–giá trị

**Map/dictionary** liên kết mỗi khóa duy nhất với một giá trị:

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

assert scores["An"] == 8
assert scores["Chi"] == 8
assert len(scores) == 3
~~~

Khóa `"An"`, `"Bình"`, `"Chi"` là duy nhất trong dictionary; **giá trị 8 xuất hiện hai lần là hoàn toàn hợp lệ**. Nếu gán lại `scores["An"] = 10`, đó là **thay giá trị của khóa đang có**, không phải thêm một cặp với khóa An lần thứ hai.

Cấu trúc logic:

~~~text
Map scores
+-----------+---------+
| Khóa      | Giá trị |
+-----------+---------+
| "An"      |   8     |
| "Bình"    |   9     |
| "Chi"     |   8     |
+-----------+---------+

keys   -> "An", "Bình", "Chi"
values ->   8,     9,     8
items  -> ("An",8), ("Bình",9), ("Chi",8)
~~~

Với `dict` Python, khóa phải hashable và thỏa tính nhất quán giữa phép bằng nhau và giá trị hash. Giá trị có thể là số, chuỗi, danh sách, dictionary khác hoặc đối tượng tùy ý.

### 2.3. Một ánh xạ, ba cách quan sát

Khung nhìn cho phép chương trình nhìn vào **cùng trạng thái map** dưới những góc độ khác nhau:

| Góc nhìn | Python | Phần tử nhận được khi duyệt | Nhu cầu thường gặp |
| --- | --- | --- | --- |
| Khóa | `d.keys()` | Từng khóa `k` | Kiểm tra khóa tồn tại, đối chiếu tập ID |
| Giá trị | `d.values()` | Từng giá trị `v` | Tính tổng, thống kê, lọc theo thuộc tính |
| Cặp khóa–giá trị | `d.items()` | Từng bộ `(k, v)` | Xử lý đồng thời định danh và dữ liệu |

Đừng đồng nhất “khung nhìn khóa” với “tạo một set mới”, hay “khung nhìn giá trị” với “tạo một list mới”. Hai nhóm phép toán có vẻ giống nhau khi in hoặc duyệt, nhưng khác về **bộ nhớ, tính cập nhật và cách sửa đổi**.

## 3. Ba view của Python dict

### 3.1. keys(), values(), items() không materialize toàn bộ dữ liệu

~~~python
courses = {
    "DS-01": "Mảng",
    "DS-02": "Stack",
    "DS-03": "Queue",
}

key_view = courses.keys()
value_view = courses.values()
item_view = courses.items()

assert list(key_view) == ["DS-01", "DS-02", "DS-03"]
assert list(value_view) == ["Mảng", "Stack", "Queue"]
assert list(item_view) == [
    ("DS-01", "Mảng"),
    ("DS-02", "Stack"),
    ("DS-03", "Queue"),
]
~~~

Trong Python 3.7 trở lên, thứ tự chèn khóa vào `dict` là một phần của đặc tả ngôn ngữ. Vì thế, việc duyệt ba view trên cùng dictionary không bị sửa trong lúc duyệt sẽ phản ánh thứ tự khóa đang lưu. **Tính có thứ tự theo chèn không đồng nghĩa sắp xếp theo khóa hay giá trị**; `dict` không tự sắp theo chữ cái hay theo số.

Các lệnh `list(key_view)`, `list(value_view)`, `list(item_view)` ở ví dụ mới thực sự tạo các **danh sách độc lập ở tầng ngoài** để tiện quan sát. Bản thân ba view không phải những danh sách đã sao chép.

### 3.2. View không hỗ trợ truy cập vị trí như list

Một key view có thể duyệt và kiểm tra thành viên, nhưng không có ý nghĩa “phần tử thứ i” như mảng:

~~~python
d = {"x": 1, "y": 2}

keys = d.keys()
assert "x" in keys
assert len(keys) == 2

# Không hợp lệ:
# first = keys[0]  # TypeError: dict_keys không hỗ trợ indexing.

# Nếu thật sự cần một danh sách có chỉ số:
key_list = list(keys)
assert key_list[0] == "x"
~~~

Không nên chuyển sang list chỉ để hỏi một khóa có tồn tại không; hãy dùng `key in d` hoặc `key in d.keys()`. Việc chuyển view sang list cần đi qua **toàn bộ n phần tử** và tốn O(n) thời gian/bộ nhớ.

### 3.3. View không phải một iterator dùng một lần

~~~python
d = {"a": 1, "b": 2}
keys = d.keys()

assert list(keys) == ["a", "b"]
assert list(keys) == ["a", "b"]  # Có thể duyệt lại view.

it = iter(keys)
assert next(it) == "a"
assert next(it) == "b"
~~~

`keys` là **view có thể được dùng để tạo iterator mới**. Còn `it = iter(keys)` là **iterator đang đi qua một lượt duyệt cụ thể**. Khi dictionary gốc thay đổi trong lúc iterator đang hoạt động, lần duyệt ấy có thể không an toàn. Tính “live” của view **không** có nghĩa iterator cũ tự thích nghi hoàn hảo với mọi biến đổi.

## 4. Khung nhìn động: sửa dictionary gốc thì điều gì thay đổi?

### 4.1. Thêm khóa mới

~~~python
lessons = {"DS-01": "Mảng"}
keys = lessons.keys()
values = lessons.values()
items = lessons.items()

lessons["DS-02"] = "Danh sách liên kết"

assert list(keys) == ["DS-01", "DS-02"]
assert list(values) == ["Mảng", "Danh sách liên kết"]
assert list(items) == [
    ("DS-01", "Mảng"),
    ("DS-02", "Danh sách liên kết"),
]
~~~

Ba view được tạo **trước khi** thêm `"DS-02"`. Tuy nhiên, khi duyệt view **sau thao tác thêm**, ta nhận được khóa mới, giá trị mới và cặp mới. Không cần gọi lại `lessons.keys()` để lấy một view cập nhật.

### 4.2. Gán lại giá trị của khóa đã tồn tại

~~~python
d = {"x": 10, "y": 20}

keys = d.keys()
values = d.values()
items = d.items()

d["x"] = 99

assert list(keys) == ["x", "y"]
assert list(values) == [99, 20]
assert list(items) == [("x", 99), ("y", 20)]
assert len(keys) == 2
~~~

**Tập khóa và số phần tử không đổi**, nhưng value view và item view phản ánh giá trị mới. Điều này khác với việc thêm một khóa mới: cập nhật giá trị không làm thay đổi `len(d)`, và trong Python cũng không thay vị trí chèn của khóa `"x"`.

### 4.3. Xóa khóa và clear

~~~python
d = {"a": 1, "b": 2, "c": 3}
keys = d.keys()
values = d.values()
items = d.items()

del d["b"]

assert list(keys) == ["a", "c"]
assert list(values) == [1, 3]
assert list(items) == [("a", 1), ("c", 3)]

d.clear()

assert list(keys) == []
assert list(values) == []
assert list(items) == []
~~~

Xóa một khóa làm **cặp khóa–giá trị** của nó không còn thuộc map. Vì value view là view của map, giá trị tương ứng cũng không còn xuất hiện **ở vị trí của khóa đã xóa**. Nhưng nếu một khóa khác có cùng giá trị, giá trị đó vẫn có thể xuất hiện qua khóa khác.

### 4.4. View gắn với đúng đối tượng map, không gắn với tên biến

Một điểm tinh tế là **gán lại biến `d` sang một dictionary khác** không làm view cũ chuyển sang đối tượng mới:

~~~python
d = {"old": 1}
keys = d.keys()

d = {"new": 2}  # Biến d tham chiếu tới dict khác.

assert list(keys) == ["old"]
assert list(d.keys()) == ["new"]
~~~

Khung nhìn `keys` vẫn gắn với **dictionary ban đầu**. Nó phản ánh **thay đổi trên đối tượng ban đầu**, không phản ánh việc một biến Python tình cờ mang tên `d` được gán sang đối tượng khác.

## 5. Sơ đồ tham chiếu: view, bản gốc và bản sao

Dùng sơ đồ tham chiếu để hình dung:

~~~text
Biến d ------------------+
                         |
                         v
                  +---------------+
                  | dict gốc      |
                  | a -> 1        |
                  | b -> 2        |
                  +---------------+
                    ^     ^     ^
                    |     |     |
        keys view --+     |     +-- items view
                          |
                    values view

list(d.keys()) -> ["a", "b"]  (danh sách mới ở tầng ngoài)
~~~

Khi thêm `"c":3` vào dict gốc, các view nhìn thấy phần tử mới khi duyệt sau đó; danh sách đã tạo bởi `list(d.keys())` **không tự dài thêm**.

~~~python
d = {"a": 1, "b": 2}

key_view = d.keys()
key_snapshot = list(d.keys())

d["c"] = 3

assert "c" in key_view
assert "c" not in key_snapshot
assert len(key_view) == 3
assert len(key_snapshot) == 2
~~~

Điểm quan trọng: **snapshot ở tầng ngoài** không nhất thiết là bản sao sâu của toàn bộ giá trị lồng nhau. Phần sau sẽ phân biệt rõ.

## 6. View khóa gần với set, nhưng không phải set độc lập

### 6.1. Khóa có tính duy nhất

Mỗi khóa trong dictionary chỉ xuất hiện một lần theo quan hệ bằng nhau và hash:

~~~python
d = {"a": 10, "b": 20}

assert "a" in d
assert "a" in d.keys()
assert "z" not in d
~~~

Trong Python, `k in d` **kiểm tra khóa**, không kiểm tra giá trị:

~~~python
d = {"a": 10}

assert "a" in d
assert 10 not in d        # 10 không phải khóa.
assert 10 in d.values()   # 10 là giá trị.
~~~

Nếu bài toán yêu cầu tìm bằng giá trị, đừng dùng trực tiếp phép `in` với dictionary rồi mặc định nó tìm trong cột giá trị.

### 6.2. Phép toán set-like trên keys view

Các key view của Python hỗ trợ những phép toán tập hợp như **giao**, **hợp**, **hiệu**, **hiệu đối xứng**:

~~~python
before = {
    "DS-01": "Mảng",
    "DS-02": "Stack",
    "DS-03": "Queue",
}

after = {
    "DS-02": "Ngăn xếp",
    "DS-03": "Queue",
    "DS-04": "Heap",
}

removed = before.keys() - after.keys()
added = after.keys() - before.keys()
common = before.keys() & after.keys()
all_ids = before.keys() | after.keys()

assert removed == {"DS-01"}
assert added == {"DS-04"}
assert common == {"DS-02", "DS-03"}
assert all_ids == {"DS-01", "DS-02", "DS-03", "DS-04"}
~~~

Các kết quả `removed`, `added`, `common`, `all_ids` ở trên là **các set mới**, không phải những view tiếp tục phản ánh thay đổi của `before` hoặc `after`.

~~~python
after["DS-05"] = "Đồ thị"

assert "DS-05" in after.keys()
assert "DS-05" not in added  # added là kết quả đã tính trước đó.
~~~

Muốn có tập hiệu **mới nhất**, phải tính lại phép toán sau khi map thay đổi.

### 6.3. Set-like không đồng nghĩa có thể thêm/xóa trực tiếp qua key view

~~~python
d = {"a": 1}
keys = d.keys()

# Không hợp lệ:
# keys.add("b")
# keys.remove("a")

d["b"] = 2  # Sửa map gốc theo API của dictionary.
assert "b" in keys
~~~

Key view cho phép **đọc/duyệt và các phép toán tập hợp** nhưng **không phải một set có thể thay đổi độc lập**. Muốn thay đổi ánh xạ Python, hãy sửa chính `d` hoặc một API quản lý map có kiểm soát.

## 7. Value view không phải set

Map có thể gán cùng một giá trị cho nhiều khóa:

~~~python
statuses = {
    "DS-01": "published",
    "DS-02": "draft",
    "DS-03": "published",
}

values = statuses.values()

assert list(values) == ["published", "draft", "published"]
assert len(values) == 3
assert list(values).count("published") == 2
~~~

Một `set(values)` sẽ loại trùng:

~~~python
unique_statuses = set(statuses.values())

assert unique_statuses == {"draft", "published"}
assert len(unique_statuses) == 2
~~~

Nhưng `set(values)` là **tập mới** được tạo tại thời điểm đó, không phải value view ban đầu. Nếu sau này thêm trạng thái `"archived"`:

~~~python
statuses["DS-04"] = "archived"

assert "archived" in values
assert "archived" not in unique_statuses
~~~

Value view **không hỗ trợ đầy đủ phép toán set-like** bởi các giá trị có thể trùng và có thể **không hashable**, như `list` hoặc `dict`.

~~~python
records = {
    "A": [1, 2],
    "B": [1, 2],
}

assert len(records.values()) == 2
assert list(records.values()) == [[1, 2], [1, 2]]

# Không thể tạo set trực tiếp từ các list:
# set(records.values())  # TypeError: unhashable type: 'list'
~~~

Nếu muốn lấy danh sách giá trị không trùng, trước hết phải xác định **quy tắc bằng nhau** và chọn một cách biểu diễn khóa phù hợp, thay vì mặc định mọi giá trị đều cho vào set được.

### 7.1. Tìm một giá trị thường khác tìm một khóa

~~~python
d = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

assert "An" in d              # Kiểm tra khóa.
assert 8 in d.values()         # Tìm trong các giá trị.
assert ("An", 8) in d.items()  # Kiểm tra cặp.
~~~

Trong `dict` được triển khai bằng bảng băm, kiểm tra **khóa** có chi phí O(1) kỳ vọng dưới giả định hash và so sánh khóa tốn O(1) trung bình. Nhưng tìm **một giá trị bất kỳ** qua `d.values()` có thể phải quét n giá trị, nên O(n) ở trường hợp xấu nhất.

Khi hệ thống cần tìm hàng nghìn lần theo giá trị, có thể xây **chỉ mục ngược** từ giá trị/thuộc tính sang tập khóa. Chỉ mục đó đổi lấy O(n) hoặc nhiều hơn bộ nhớ, thời gian xây dựng và công duy trì đồng bộ khi map thay đổi.

## 8. Item view: khung nhìn của các cặp khóa–giá trị

### 8.1. Duyệt đồng thời khóa và giá trị

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

for name, score in scores.items():
    print(name, score)
~~~

Mỗi lượt duyệt nhận một **bộ hai phần tử `(key, value)`**. Phần tử đầu của bộ là khóa, phần tử thứ hai là giá trị ứng với khóa tại thời điểm lượt duyệt đọc mục đó.

Không nhầm `dict.items()` với **tập các giá trị**. Nó mô tả **quan hệ ghép cặp**:

~~~python
d = {"a": 1, "b": 1}

assert list(d.items()) == [("a", 1), ("b", 1)]
assert len(d.items()) == 2
~~~

Hai giá trị bằng nhau không khiến hai cặp trở thành một cặp duy nhất, vì **khóa khác nhau**.

### 8.2. Item view cũng là live view

~~~python
d = {"a": 1}
items = d.items()

d["a"] = 7
d["b"] = 2

assert list(items) == [("a", 7), ("b", 2)]

del d["a"]
assert list(items) == [("b", 2)]
~~~

Item view nhìn lại ánh xạ mới nhất khi được duyệt. Nó không giữ một bản danh sách cặp bất biến từ lúc gọi `d.items()`.

### 8.3. Phép toán tập hợp của item view có điều kiện

Nếu **các cặp `(key, value)` hashable**, item view có thể được dùng cho các phép toán set-like:

~~~python
previous = {"a": 1, "b": 2}
current = {"a": 1, "b": 9}

unchanged_pairs = previous.items() & current.items()
assert unchanged_pairs == {("a", 1)}
~~~

Một cặp `("a", [1, 2])` lại **không hashable** vì giá trị là `list`. Các phép toán set-like cần hash phần tử có thể gây `TypeError` trong trường hợp như vậy; không được mặc định `items()` luôn chuyển được thành set.

Ngay cả khi hai map có cùng khóa, item view chỉ coi một cặp là chung nếu **cả khóa lẫn giá trị tương ứng** cùng bằng nhau theo phép so sánh liên quan. Nếu muốn tìm khóa thay đổi giá trị, có thể so sánh trên **giao hai key view**, rồi xét giá trị:

~~~python
old = {"a": 1, "b": 2, "c": 3}
new = {"a": 1, "b": 20, "d": 4}

changed = {
    key
    for key in old.keys() & new.keys()
    if old[key] != new[key]
}

assert changed == {"b"}
~~~

Cách này cũng hoạt động với nhiều kiểu giá trị không hashable, miễn phép `!=` có ngữ nghĩa phù hợp.

## 9. Có ba loại “thay đổi dữ liệu” cần phân biệt

Các view đều gắn với map gốc, nhưng điều xảy ra trong mã còn phụ thuộc loại thay đổi.

### 9.1. Thay đổi cấu trúc ánh xạ: thêm hoặc xóa khóa

~~~python
d = {"A": 1, "B": 2}
keys = d.keys()
items = d.items()

d["C"] = 3   # Thêm khóa.
del d["A"]   # Xóa khóa.

assert list(keys) == ["B", "C"]
assert list(items) == [("B", 2), ("C", 3)]
~~~

Cả **số mục** và **tập khóa** đã đổi. Những iterator đang hoạt động trên dictionary lúc đó có thể bị ảnh hưởng; không nên vừa duyệt vừa thay đổi kích thước map.

### 9.2. Gán lại giá trị của khóa có sẵn

~~~python
d = {"A": 1, "B": 2}
keys = d.keys()
items = d.items()

d["A"] = 99

assert list(keys) == ["A", "B"]
assert list(items) == [("A", 99), ("B", 2)]
~~~

Tập khóa và `len(d)` không đổi. Với Python `dict`, cập nhật giá trị ở một khóa đang có **không đưa khóa ấy xuống cuối thứ tự chèn**. Đây là khác biệt với xóa khóa rồi thêm lại nó.

### 9.3. Sửa đối tượng giá trị có thể thay đổi

Một map có thể chứa **tham chiếu tới đối tượng mutable**, như list:

~~~python
d = {"An": ["mảng"]}
values = d.values()
items = d.items()

d["An"].append("stack")

assert list(values) == [["mảng", "stack"]]
assert list(items) == [("An", ["mảng", "stack"])]
~~~

Ở đây ta **không thay mapping của khóa An**. `d["An"]` vẫn trỏ tới cùng list, nhưng nội dung của list đã đổi. Value view và item view nhìn thấy nội dung mới vì chúng tham chiếu tới chính các đối tượng giá trị.

Điều đó không có nghĩa mọi khung nhìn tự theo dõi “sự kiện thay đổi” hoặc tự phát notification. Live view chỉ bảo đảm **khi truy cập/duyệt lại, nó phản ánh dữ liệu hiện tại** theo cơ chế của map.

## 10. View, iterator, snapshot, shallow copy và deep copy

Đây là phần quan trọng nhất khi dùng khung nhìn trong ứng dụng có dữ liệu biến đổi.

### 10.1. Bảng phân biệt

| Cách tạo | Bản chất | Nếu thêm khóa vào dict gốc sau đó? | Nếu sửa đối tượng giá trị lồng nhau? |
| --- | --- | --- | --- |
| `d.keys()` | Live key view | Khóa mới xuất hiện khi duyệt lại | Không trực tiếp hiển thị giá trị |
| `d.values()` | Live value view | Giá trị mới xuất hiện khi duyệt lại | Có thể thấy nội dung giá trị đã sửa |
| `d.items()` | Live item view | Cặp mới xuất hiện khi duyệt lại | Có thể thấy đối tượng giá trị đã sửa |
| `iter(d.items())` | Iterator của một lượt duyệt | Không bảo đảm an toàn nếu đổi kích thước trong lúc duyệt | Tùy thời điểm đọc từng mục |
| `list(d.items())` | List mới chứa các cặp được tạo tại thời điểm đó | Không tự thêm cặp mới | Giá trị mutable trong cặp vẫn có thể được chia sẻ |
| `dict(d)` hoặc `d.copy()` | Bản sao nông của mapping | Không tự thêm khóa mới | Đối tượng giá trị mutable thường vẫn được chia sẻ |
| `copy.deepcopy(d)` | Sao chép sâu theo quy tắc của Python | Không tự thêm khóa mới | Nhiều đối tượng mutable lồng nhau được tạo bản sao riêng; có ngoại lệ theo kiểu |

**Không nên nhầm “đã sao chép container” với “đã sao chép đệ quy toàn bộ object graph”.** Hai mức độc lập ấy là hai yêu cầu khác nhau.

### 10.2. Snapshot của khóa và cặp

~~~python
d = {"a": 1, "b": 2}

keys_view = d.keys()
keys_snapshot = list(d.keys())
items_snapshot = list(d.items())

d["c"] = 3
d["a"] = 99

assert list(keys_view) == ["a", "b", "c"]
assert keys_snapshot == ["a", "b"]
assert items_snapshot == [("a", 1), ("b", 2)]
~~~

`items_snapshot` ở đây chứa các bộ `(key, value)` được tạo từ **giá trị số nguyên bất biến** tại thời điểm snapshot. Vì vậy gán lại `d["a"] = 99` không làm bộ `("a", 1)` đã có đổi thành `("a", 99)`.

### 10.3. Snapshot nông vẫn chia sẻ các giá trị mutable

~~~python
d = {"a": [1]}
items_snapshot = list(d.items())
mapping_copy = d.copy()

d["a"].append(2)

assert items_snapshot[0][1] == [1, 2]
assert mapping_copy["a"] == [1, 2]

d["a"] = [9]

assert list(d.items()) == [("a", [9])]
assert items_snapshot[0][1] == [1, 2]
assert mapping_copy["a"] == [1, 2]
~~~

Giải thích theo hai thao tác:

1. `d["a"].append(2)` sửa **cùng list** mà bản gốc, snapshot và bản sao nông đang tham chiếu, nên tất cả nhìn thấy `[1,2]`.
2. `d["a"] = [9]` gán khóa a sang **list mới**, nên chỉ mapping gốc đổi liên kết; snapshot cặp và shallow copy tiếp tục giữ tham chiếu tới list cũ `[1,2]`.

### 10.4. Khi nào dùng deepcopy?

~~~python
from copy import deepcopy

original = {"A": {"tags": ["intro"]}}
independent = deepcopy(original)

original["A"]["tags"].append("data")

assert original["A"]["tags"] == ["intro", "data"]
assert independent["A"]["tags"] == ["intro"]
~~~

`deepcopy` thích hợp khi cần snapshot tương đối độc lập với các đối tượng mutable lồng nhau mà cơ chế sao chép kiểu dữ liệu hỗ trợ. Nó có thể tốn thời gian/bộ nhớ theo **kích thước đồ thị đối tượng reachable**, có xử lý cho các kiểu đặc biệt và không phải giải pháp mặc định cho mọi dữ liệu lớn. Nếu yêu cầu snapshot cho kiểm toán hoặc giao dịch, đôi khi cần **serialization**, cơ sở dữ liệu có snapshot isolation hoặc cơ chế versioning, không chỉ `deepcopy`.

## 11. Duyệt view trong lúc sửa dictionary: trường hợp nguy hiểm

### 11.1. Thêm/xóa khóa trong vòng lặp

Đây là mẫu mã không an toàn:

~~~python
d = {"a": 1, "b": 2, "c": 3}

# KHÔNG dùng mẫu này:
# for key in d.keys():
#     if d[key] % 2 == 0:
#         del d[key]
~~~

Thao tác `del d[key]` **làm thay đổi kích thước dictionary** trong lúc iterator của `d.keys()` đang chạy. Trên Python, điều này có thể gây `RuntimeError: dictionary changed size during iteration` hoặc dẫn tới hành vi duyệt không như mong đợi trong các biến thể thay đổi cấu trúc. Đừng thiết kế logic dựa vào việc vòng lặp “có vẻ chạy được” ở một tình huống cụ thể.

View phản ánh map mới sau thay đổi **không có nghĩa là iterator đang chạy được phép thay đổi cấu trúc map tùy ý**.

### 11.2. Cách 1: duyệt snapshot khóa rồi xóa trên map gốc

~~~python
d = {"a": 1, "b": 2, "c": 3, "d": 4}

for key in list(d.keys()):
    if d[key] % 2 == 0:
        del d[key]

assert d == {"a": 1, "c": 3}
~~~

`list(d.keys())` tạo danh sách khóa độc lập ở tầng ngoài. Vì vòng lặp duyệt **list**, việc xóa khỏi dict không thay đổi container đang được duyệt. Tuy nhiên, nếu có một luồng khác đồng thời xóa khóa đang duyệt, việc truy cập `d[key]` vẫn có thể gặp `KeyError`; snapshot không tự giải quyết bài toán đồng bộ đa luồng.

### 11.3. Cách 2: tạo dictionary mới bằng comprehension

~~~python
d = {"a": 1, "b": 2, "c": 3, "d": 4}

filtered = {
    key: value
    for key, value in d.items()
    if value % 2 != 0
}

assert filtered == {"a": 1, "c": 3}
assert len(d) == 4
~~~

Phương án này **không sửa map gốc** và tạo một dictionary mới, nên có bộ nhớ bổ sung O(n) theo số phần tử được xây. Nếu cần thay toàn bộ map, có thể gán biến sang dict mới sau khi tạo xong, với lưu ý các view cũ vẫn tham chiếu tới **dict gốc**, như đã phân tích ở mục 4.4.

### 11.4. Thay giá trị của khóa đã có khi đang duyệt

Khi chỉ **cập nhật giá trị** mà không thêm/xóa khóa, ta có thể viết:

~~~python
scores = {"An": 5, "Bình": 7, "Chi": 8}

for name in scores:
    scores[name] += 1

assert scores == {"An": 6, "Bình": 8, "Chi": 9}
~~~

Ở đây tập khóa không đổi và thứ tự khóa không bị sắp xếp lại. Tuy vậy, nếu đang duyệt `items()` và thay đổi giá trị, hãy hiểu rõ **giá trị nào được lấy tại thời điểm nào**; một iterator không cung cấp snapshot nhất quán cho các thay đổi phức tạp, đặc biệt khi có thread khác cùng sửa map.

### 11.5. Muốn đọc nhất quán khi có cập nhật đồng thời?

Một live view không phải cơ chế **transaction**, **lock** hay **snapshot isolation**. Nếu hai luồng cùng truy cập và sửa một map, các bước “kiểm tra rồi sửa” hoặc “lấy danh sách khóa rồi dùng các khóa” có thể chứng kiến trạng thái khác nhau giữa các lệnh. Cần thiết kế đồng bộ riêng, ví dụ dùng lock bảo vệ toàn bộ thao tác liên quan, bản sao trạng thái được phát hành theo phiên bản hoặc cấu trúc concurrent thích hợp.

## 12. Thứ tự chèn: view thay đổi thế nào theo cập nhật?

Python `dict` bảo toàn **thứ tự chèn**. Điều này ảnh hưởng cả ba view:

~~~python
d = {"a": 1, "b": 2, "c": 3}
keys = d.keys()

d["b"] = 99   # Gán lại giá trị, không đổi thứ tự.
assert list(keys) == ["a", "b", "c"]

del d["a"]
d["a"] = 11   # Xóa rồi thêm lại -> a xuất hiện cuối.

assert list(keys) == ["b", "c", "a"]
assert list(d.values()) == [99, 3, 11]
assert list(d.items()) == [
    ("b", 99),
    ("c", 3),
    ("a", 11),
]
~~~

Đây là thứ tự **đã chèn vào dictionary**, không phải **thứ tự sắp xếp**. Nếu cần sắp theo khóa, phải tạo thứ tự mới:

~~~python
d = {"b": 2, "a": 1}

sorted_keys = sorted(d.keys())
assert sorted_keys == ["a", "b"]

# sorted_keys là list đã tạo, không phải view live.
d["c"] = 3
assert sorted_keys == ["a", "b"]
~~~

Sắp xếp thường tốn O(n log n) thời gian với mô hình so sánh thông dụng. Không nên mặc định việc duyệt keys view được sắp theo giá trị khóa.

## 13. Read-only view không biến map gốc thành bất biến

Tạo `keys()` không cung cấp phương thức `add` hoặc `remove`, nhưng **dictionary gốc vẫn thay đổi được**. Ngoài ra, Python có thể tạo **read-only mapping proxy** để hạn chế chỉnh sửa map qua một đường truy cập cụ thể.

~~~python
from types import MappingProxyType

source = {
    "version": 1,
    "tags": ["new"],
}

proxy = MappingProxyType(source)

assert proxy["version"] == 1

# Không được sửa mapping qua proxy:
# proxy["version"] = 2  # TypeError

source["version"] = 2
assert proxy["version"] == 2  # Proxy cũng là góc nhìn động.

proxy["tags"].append("active")
assert source["tags"] == ["new", "active"]
~~~

Có hai mức “không được sửa” khác nhau:

- **Read-only mapping**: không thể thêm/xóa/gán mục qua proxy, nhưng dictionary nguồn vẫn có thể đổi.
- **Bất biến sâu của dữ liệu**: kể cả các đối tượng giá trị lồng nhau cũng không được sửa. Read-only proxy **không tự cung cấp** điều này.

Trong Python hiện đại, các dictionary view có thuộc tính `mapping` trả về một proxy chỉ đọc của map bên dưới:

~~~python
d = {"x": 1}
proxy = d.keys().mapping

assert proxy["x"] == 1

d["y"] = 2
assert proxy["y"] == 2
~~~

Đừng hiểu `mapping` là snapshot; nó cho phép **đọc ánh xạ hiện tại** nhưng không cấp quyền sửa qua proxy. Nếu yêu cầu dữ liệu không đổi theo thời gian, phải bảo vệ cả nguồn gốc và các tham chiếu khác, hoặc xây một biểu diễn snapshot thích hợp.

## 14. Độ phức tạp thời gian và bộ nhớ

Gọi n là số cặp khóa–giá trị trong map. Bảng dưới giả định `dict` Python triển khai kiểu bảng băm, tính hash/so sánh khóa có chi phí cơ bản hợp lý, và phân biệt **kỳ vọng** với **trường hợp xấu nhất**.

| Thao tác | Thời gian điển hình | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- |
| Tạo `d.keys()`, `d.values()`, `d.items()` | **O(1)** | **O(1)** cho mỗi view | Không sao chép n phần tử |
| `len(d.keys())` hoặc `len(d.items())` | **O(1)** | **O(1)** | Lấy kích thước map |
| `k in d` hoặc `k in d.keys()` | **O(1) kỳ vọng** | **O(1)** | Tra khóa qua hash, có thể chậm hơn ở trường hợp xấu nhất |
| `v in d.values()` | **O(n)** trường hợp xấu nhất | **O(1)** | Có thể phải kiểm tra từng giá trị |
| `(k,v) in d.items()` | **O(1) kỳ vọng** khi hash khóa và so sánh giá trị O(1) | **O(1)** | Tra cặp dựa trên khóa rồi so giá trị; không cần quét hết map |
| Duyệt toàn bộ một view | **O(n)** | **O(1)** ngoài iterator và dữ liệu trả ra | Không tự tạo list n mục |
| `list(d.keys())` / `list(d.values())` | **O(n)** | **O(n)** | Tạo list snapshot tầng ngoài |
| `list(d.items())` | **O(n)** | **O(n)** | Tạo list và cặp tuple, giá trị mutable vẫn có thể được chia sẻ |
| `d.copy()` hoặc `dict(d)` | **O(n)** | **O(n)** | Sao chép n liên kết khóa→giá trị, không deep-copy đối tượng |
| `copy.deepcopy(d)` | Phụ thuộc kích thước và cấu trúc object graph | Phụ thuộc dữ liệu | Không thể chặn bằng O(n) chỉ theo số khóa nếu giá trị lớn |
| `a.keys() & b.keys()` | **O(n+m) kỳ vọng** | Tối đa O(min(n,m)) cho giao, tùy cách cài | Tạo set kết quả, n và m là kích thước hai map |
| Gán thêm hoặc cập nhật `d[k]=v` | **O(1) kỳ vọng/khấu hao** | Tùy cấp phát/tái băm | Có thể có lần mở rộng bảng O(n) |
| Xóa `del d[k]` | **O(1) kỳ vọng** | **O(1)** | Giả định key hợp lệ và thao tác hash/so sánh đơn giản |

Phép `in` trên value view có thể dừng sớm khi gặp giá trị cần tìm; nhưng **trường hợp xấu nhất** vẫn O(n). Phép `(k,v) in d.items()` phụ thuộc cả chi phí so sánh `v`; với một giá trị là danh sách dài, một phép so sánh `==` có thể không còn O(1).

**Khung nhìn động không làm thuật toán tự nhanh hơn.** Nó giảm việc sao chép dữ liệu **để có một giao diện quan sát**, còn thao tác trên từng phần tử vẫn có chi phí riêng. Nếu cần tính tổng mọi giá trị, dù dùng `sum(d.values())` vẫn cần duyệt n giá trị, tức O(n).

## 15. Ứng dụng: đồng bộ danh mục bài học

Giả sử một nền tảng học tập lưu bài theo ID:

~~~python
lessons = {
    "DS-001": {"title": "Mảng", "state": "ready"},
    "DS-002": {"title": "Stack", "state": "draft"},
    "DS-003": {"title": "Queue", "state": "ready"},
}
~~~

### 15.1. Hiển thị các ID hiện tại

Nếu giao diện cần xem **các ID đang tồn tại**, key view cho phép quan sát trực tiếp:

~~~python
ids = lessons.keys()

assert "DS-002" in ids

lessons["DS-004"] = {"title": "Heap", "state": "draft"}
assert "DS-004" in ids
~~~

Khung nhìn `ids` vẫn phản ánh dictionary gốc. Nếu một phần khác của chương trình sửa `lessons` giữa các bước hiển thị, những lần đọc khác nhau có thể cho trạng thái khác nhau. Do đó với một **bản xuất ổn định**, nên chọn snapshot có thời điểm rõ ràng.

### 15.2. Tính thống kê trạng thái

~~~python
from collections import Counter

state_counts = Counter(
    record["state"]
    for record in lessons.values()
)

assert state_counts == {
    "ready": 2,
    "draft": 2,
}
~~~

`lessons.values()` ở đây dùng để duyệt dữ liệu, không tạo một set vì nhiều bài cùng trạng thái `"ready"` hoặc `"draft"`. `Counter` tạo **thống kê tại thời điểm duyệt**, không tự cập nhật nếu `lessons` thay đổi sau đó.

### 15.3. So sánh danh mục cũ và mới

~~~python
before = {
    "DS-001": {"title": "Mảng"},
    "DS-002": {"title": "Stack"},
}

after = {
    "DS-002": {"title": "Stack"},
    "DS-003": {"title": "Queue"},
}

added_ids = after.keys() - before.keys()
removed_ids = before.keys() - after.keys()

assert added_ids == {"DS-003"}
assert removed_ids == {"DS-001"}
~~~

Các set kết quả là **snapshot của phép tính hiệu tại thời điểm đó**, khác với hai key view động. Nếu muốn danh sách bài **đã thay tiêu đề**, phải so sánh các giá trị trên phần giao khóa, không chỉ hiệu tập khóa:

~~~python
old = {
    "DS-001": {"title": "Mảng"},
    "DS-002": {"title": "Stack"},
}
new = {
    "DS-001": {"title": "Mảng động"},
    "DS-002": {"title": "Stack"},
}

changed_titles = {
    lesson_id
    for lesson_id in old.keys() & new.keys()
    if old[lesson_id]["title"] != new[lesson_id]["title"]
}

assert changed_titles == {"DS-001"}
~~~

### 15.4. Bất biến và tránh việc sửa ngoài ý muốn

Một map `lesson_id → record` nên duy trì:

1. **Khóa định danh** mỗi bài là duy nhất, ổn định và hashable.
2. Mỗi `record` có cấu trúc cần thiết; ví dụ có trường `title` và `state`.
3. Nếu có các chỉ mục phụ như `state → set(lesson_id)`, chúng phải đồng bộ với map gốc sau khi thay đổi trạng thái.
4. Nếu một giao diện trả view cho các thành phần khác, phải hiểu **view sẽ phản ánh sửa đổi**; nếu cần đọc bất biến theo phiên bản, phải cung cấp snapshot hoặc API kiểm soát phiên bản.
5. Khi dùng iterator đang chạy, không thêm/xóa khóa trên map một cách tùy ý.

Những bất biến này không do `keys()/values()/items()` tự bảo đảm. View chỉ đưa ra một cách **quan sát** mapping hiện tại.

## 16. Đối chiếu với một số ngôn ngữ và cấu trúc khác

### 16.1. View của Java Map là khung nhìn được “backed” bởi map

Trong Java, `Map<K,V>` có các phương thức `keySet()`, `values()`, `entrySet()`. Chúng cũng là những khung nhìn **gắn với map gốc**, nhưng **quy tắc sửa qua view có thể khác Python**.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public class MapViewsDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 8);

        Set<String> keys = scores.keySet();

        scores.put("Binh", 9);
        assert keys.contains("Binh");

        keys.remove("An");  // Với HashMap, xóa qua keySet làm đổi map.
        assert !scores.containsKey("An");
    }
}
~~~

Trong Python, `d.keys()` **không có** `remove` để xóa khóa; trong Java, `keySet().remove` của map có hỗ trợ có thể xóa cặp khỏi map gốc. Vì vậy, không chuyển nguyên xi API và quyền sửa từ một ngôn ngữ sang ngôn ngữ khác.

Một số iterator của Java map có cơ chế **fail-fast** khi map bị sửa cấu trúc trái hợp đồng trong lúc duyệt, nhưng đó là biện pháp phát hiện lỗi **best-effort**, không phải bảo đảm đồng bộ luồng. Tương tự Python, cần thiết kế cách sửa trong lúc duyệt dựa trên tài liệu của **chính loại map** đang sử dụng.

### 16.2. Hash map khác ordered map

Map trong các thư viện có thể được triển khai bằng bảng băm, cây cân bằng hoặc cấu trúc khác:

- **Hash map** ưu tiên tra theo khóa O(1) kỳ vọng, nhưng thứ tự duyệt tùy hợp đồng ngôn ngữ/thư viện. Python `dict` có thứ tự chèn; Java `HashMap` không hứa giữ thứ tự chèn.
- **Balanced tree map** có thể tra/chèn/xóa O(log n), đồng thời cung cấp thứ tự khóa và truy vấn khoảng.
- **Array of pairs** có thể biểu diễn các cặp đơn giản nhưng tìm khóa thường O(n) nếu chưa sắp/chưa có chỉ mục.

Khung nhìn `keys/values/items` là **góc nhìn của ADT map**; hiệu năng và quy tắc duyệt vẫn phụ thuộc cấu trúc bên dưới. Không được suy ra rằng mọi map dùng bảng băm, hay mọi key view luôn có cùng độ phức tạp.

## 17. Lỗi tư duy phổ biến

**Lỗi 1 — “Gọi `keys()` là tạo ra một set riêng.”** Với Python `dict`, đó là live view; kết quả phép toán set-like mới thường là set mới.

**Lỗi 2 — “Khung nhìn không đổi khi map gốc sửa.”** Thêm/xóa khóa và gán lại giá trị được phản ánh khi duyệt lại view của đúng dict gốc.

**Lỗi 3 — “Một view sẽ theo biến `d` sang dict mới.”** View gắn với **đối tượng dictionary ban đầu**, không theo tên biến khi biến được gán lại.

**Lỗi 4 — “`x in d` kiểm tra cả giá trị.”** Trong Python, `x in d` chỉ kiểm tra **khóa**. Tìm giá trị phải dùng `d.values()` hoặc chỉ mục phụ.

**Lỗi 5 — “Value view là set vì nhìn giống một tập các giá trị.”** Giá trị có thể trùng và không hashable; `values()` không cung cấp cùng các phép toán tập hợp như key view.

**Lỗi 6 — “Item view là một bảng cặp đã chụp.”** `d.items()` động; `list(d.items())` mới tạo snapshot tầng ngoài.

**Lỗi 7 — “Snapshot list/dict copy là bất biến sâu.”** Danh sách/đối tượng mutable lồng nhau có thể vẫn được chia sẻ giữa bản sao và nguồn.

**Lỗi 8 — “View động nên được phép xóa khóa trong vòng lặp trên view.”** Thay đổi cấu trúc map trong lúc iterator hoạt động có thể gây lỗi hoặc hành vi không mong đợi.

**Lỗi 9 — “Hai giá trị giống nhau phải bị loại bớt.”** Map yêu cầu **khóa duy nhất**, không yêu cầu **giá trị duy nhất**.

**Lỗi 10 — “Thứ tự duyệt dictionary luôn là thứ tự khóa được sắp.”** Python `dict` duy trì thứ tự chèn, không tự sắp xếp; các loại map khác có hợp đồng khác.

**Lỗi 11 — “Read-only proxy làm mọi dữ liệu lồng nhau bất biến.”** Proxy chỉ hạn chế sửa mục qua proxy, không tự đóng băng các đối tượng giá trị.

**Lỗi 12 — “Tạo view O(1) thì kiểm tra giá trị hoặc tính tổng cũng O(1).”** Tạo view O(1), nhưng quét n giá trị vẫn là O(n).

## 18. Bài tập vận dụng có đáp án

### Bài 1 — Dự đoán thay đổi của live view

Cho:

~~~python
d = {"a": 1, "b": 2}
keys = d.keys()
values = d.values()

d["c"] = 3
d["a"] = 10
del d["b"]
~~~

Hãy cho biết `list(keys)` và `list(values)` sau các thao tác.

**Đáp án:** `list(keys) == ["a", "c"]`, `list(values) == [10, 3]`. Khung nhìn phản ánh bản gốc, không chụp trạng thái tại lúc tạo.

### Bài 2 — Set và value view

Cho `d={"A":5, "B":5, "C":7}`. Hãy giải thích tại sao `len(d.values()) == 3`, nhưng `len(set(d.values())) == 2`.

**Đáp án:** value view có một giá trị ứng với **mỗi khóa** nên giữ ba lượt xuất hiện `[5,5,7]`. Set loại trùng nên chỉ còn `{5,7}`. Phần tử map được phân biệt theo **khóa**, không theo giá trị.

### Bài 3 — Giao khóa và giao cặp

Cho:

~~~python
a = {"x": 1, "y": 2}
b = {"x": 1, "y": 9}
~~~

Tính `a.keys() & b.keys()` và `a.items() & b.items()`.

**Đáp án:** giao khóa là `{"x","y"}`. Giao cặp là `{("x",1)}` vì khóa `"y"` ở hai map có giá trị khác nhau.

### Bài 4 — View khác snapshot

Cho:

~~~python
d = {"a": 1}
v = d.keys()
snapshot = list(v)
d["b"] = 2
~~~

`"b" in v` và `"b" in snapshot` lần lượt là gì?

**Đáp án:** `True` và `False`. Khung nhìn động phản ánh map gốc, còn snapshot list chỉ chứa các khóa ở thời điểm được tạo.

### Bài 5 — Sửa map khi đang duyệt

Vì sao không nên viết:

~~~python
for key in d:
    if should_remove(key):
        del d[key]
~~~

Hãy nêu hai cách sửa.

**Gợi ý đáp án:** thay đổi số khóa trong lúc iterator đang chạy có thể gây `RuntimeError` hoặc làm vòng duyệt không đúng. Có thể `for key in list(d): ... del d[key]` hoặc tạo `filtered = {k:v for k,v in d.items() if ...}` rồi dùng dict mới.

### Bài 6 — Snapshot nông và nested list

~~~python
d = {"A": [1]}
snapshot = list(d.items())

d["A"].append(2)
d["A"] = [9]
~~~

Sau đó `snapshot[0][1]` là gì?

**Đáp án:** `[1,2]`. Snapshot giữ tham chiếu tới **list cũ**; thao tác append sửa list ấy, nhưng gán lại `d["A"]` không làm cặp đã tạo trỏ sang list mới.

### Bài 7 — Truy cập theo khóa và theo giá trị

Map có n khóa, các phép hash và so sánh cơ bản O(1). So sánh độ phức tạp của `key in d` với `target in d.values()` trên dictionary bảng băm.

**Đáp án:** kiểm tra khóa O(1) kỳ vọng; kiểm tra giá trị có thể phải quét n mục, O(n) trường hợp xấu nhất. Nếu truy vấn theo giá trị rất nhiều, cân nhắc chỉ mục ngược.

### Bài 8 — Read-only không phải snapshot

~~~python
from types import MappingProxyType

source = {"tags": ["new"]}
proxy = MappingProxyType(source)
source["tags"].append("active")
~~~

`proxy["tags"]` chứa gì? Có thể kết luận dữ liệu là immutable sâu không?

**Đáp án:** `["new","active"]`. Proxy hạn chế gán/xóa qua nó nhưng vẫn nhìn dữ liệu nguồn và đối tượng mutable lồng nhau; không phải bất biến sâu.

### Bài 9 — Cần so sánh danh mục cũ và mới

Cho:

~~~python
old = {"A": 1, "B": 2, "C": 3}
new = {"B": 20, "C": 3, "D": 4}
~~~

Hãy tìm ba tập: khóa **thêm**, khóa **xóa**, khóa **giữ nguyên tên nhưng đổi giá trị**.

**Đáp án:**

~~~python
added = new.keys() - old.keys()
removed = old.keys() - new.keys()
changed = {
    k for k in old.keys() & new.keys()
    if old[k] != new[k]
}

assert added == {"D"}
assert removed == {"A"}
assert changed == {"B"}
~~~

### Bài 10 — Giữ nguyên thứ tự hay sắp xếp?

Cho `d={"b":2,"a":1}`. `list(d.keys())` và `sorted(d.keys())` khác gì? Sau `d["c"]=3`, danh sách đã tạo bằng `sorted` có cập nhật không?

**Đáp án:** `list(d.keys()) == ["b","a"]` theo thứ tự chèn; `sorted(d.keys()) == ["a","b"]`. Kết quả `sorted` là list mới, không tự thêm `"c"`.

## 19. Tổng kết

Các khung nhìn `keys()`, `values()` và `items()` của Python là **ba giao diện quan sát cùng một dictionary gốc**:

- **Key view:** các khóa duy nhất, hỗ trợ tra thành viên và các phép toán set-like; không phải set mutable độc lập.
- **Value view:** các giá trị theo từng khóa, **có thể trùng** và không nhất thiết hashable; không có đầy đủ các phép toán tập hợp.
- **Item view:** các cặp `(key,value)`, phù hợp để duyệt và so sánh nội dung mapping; phép toán set-like có điều kiện liên quan đến khả năng hash của các cặp.

**View là động**: sửa trực tiếp dictionary gốc làm nội dung quan sát ở những lần duyệt sau thay đổi. Nhưng **view không phải snapshot** và cũng không bảo đảm iterator an toàn trước việc thêm/xóa khóa trong lúc đang duyệt. Khi cần dữ liệu cố định tại một thời điểm, hãy chụp snapshot thích hợp; khi giá trị là mutable, cần phân biệt bản sao nông với bản sao sâu.

Để chọn đúng cách xử lý ánh xạ, hãy tự hỏi: **đang làm việc với khóa, giá trị hay cặp**, **cần trạng thái mới nhất hay ảnh chụp ổn định**, **có sửa map trong lúc duyệt không**, **giá trị có trùng hoặc mutable không**, và **chi phí tra/sao chép của dữ liệu là bao nhiêu**. Hiểu rõ các bất biến và ranh giới giữa **view**, **bản gốc** và **bản sao** giúp dùng set/map hiệu quả mà không gây lỗi dữ liệu khó phát hiện.
