# Tập hợp, ánh xạ và các hợp đồng về tính duy nhất, thứ tự

Một nền tảng học tập phải giải quyết những câu hỏi tưởng chừng đơn giản: «Mã bài học này đã tồn tại chưa?», «Mỗi mã học viên ứng với hồ sơ nào?», «Học viên này đã đăng ký những khóa học nào?» và «Các khóa học phải hiển thị theo thứ tự nào?». Cùng một danh sách dữ liệu, nhưng các yêu cầu đó cần **những hợp đồng khác nhau** về **tính duy nhất**, **khả năng tra cứu** và **thứ tự**.

**Tập hợp** (*set*) biểu diễn tập các phần tử **không trùng nhau** theo quy tắc bằng nhau đã chọn. **Ánh xạ** (*map/dictionary*) biểu diễn các cặp **khóa → giá trị**, trong đó **mỗi khóa có tối đa một giá trị gắn với nó** tại một thời điểm. Cả hai giúp giảm công việc tìm kiếm trong nhiều bài toán. Tuy nhiên, **không trùng** không có nghĩa **có thứ tự**; **khóa duy nhất** cũng không có nghĩa **giá trị duy nhất**.

Bài học thuộc chương **Cấu trúc dữ liệu** của nền tảng khoa học máy tính: đi từ tập hợp và hàm trong toán học, qua cấu trúc dữ liệu và thuật toán, tới thiết kế API, cơ sở dữ liệu, tính toàn vẹn và những lỗi thực tế khi xử lý dữ liệu đồng thời.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **danh sách**, **tập hợp**, **đa tập** và **ánh xạ** theo ý nghĩa, không chỉ theo cú pháp.
2. Giải thích đúng các hợp đồng: **phần tử duy nhất trong set**, **khóa duy nhất trong map**, **giá trị có thể lặp**, **thứ tự chèn** và **thứ tự sắp xếp**.
3. Dùng `set` và `dict` trong Python để kiểm tra thành viên, loại trùng, gom nhóm, tra cứu và xác thực khóa.
4. Hiểu vai trò của **phép bằng nhau**, **hash**, **va chạm hash** và điều kiện khóa phải phù hợp với cấu trúc bảng băm.
5. Phân tích độ phức tạp trung bình, chi phí mở rộng bảng băm, trường hợp xấu và nhu cầu dùng cấu trúc có thứ tự.
6. Chuyển các quy tắc duy nhất và thứ tự sang **JSON**, **SQL**, API và thiết kế dữ liệu có nhiều yêu cầu đồng thời.
7. Chứng minh một thuật toán loại trùng giữ thứ tự và xây dựng các trường hợp kiểm thử sát hợp đồng.

## 1. Bốn kiểu cấu trúc khác nhau: list, set, multiset và map

Trước khi chọn cấu trúc dữ liệu, hãy trả lời: «Một phần tử có thể xuất hiện hai lần không?» và «Vị trí xuất hiện có ý nghĩa không?».

| Cấu trúc | Điều được lưu | Cho phép lặp? | Thứ tự là một phần hợp đồng? | Dùng khi |
| --- | --- | --- | --- | --- |
| **Dãy/danh sách (sequence/list)** | Các phần tử theo vị trí | Có | **Có** đối với dãy | Thứ tự bài học, nhật ký các sự kiện, hàng hiển thị |
| **Tập hợp (set)** | Các phần tử phân biệt | **Không** theo quan hệ bằng nhau | **Không** theo khái niệm tập hợp | Kiểm tra đã tồn tại, tập quyền, ID duy nhất |
| **Đa tập (multiset/bag)** | Phần tử kèm số lần xuất hiện | Có, **số lần lặp có ý nghĩa** | Không nhất thiết | Thống kê tần suất, số lượt xuất hiện |
| **Ánh xạ (map/dict)** | Các cặp `key → value` | **Khóa không lặp**, giá trị có thể lặp | Phụ thuộc loại map và hợp đồng | Tra cứu hồ sơ theo ID, đếm theo mã |

Ví dụ:

```text
Danh sách: [7, 8, 7]             ba vị trí, có hai lần số 7
Tập hợp:  {7, 8}                hai phần tử phân biệt
Đa tập:   {7: 2 lần, 8: 1 lần}  ghi nhận tần suất
Ánh xạ:   {101: "Lan", 102: "Minh"}  mỗi ID ứng một giá trị
```

Không được mặc định chuyển **danh sách đăng ký** sang set nếu nghiệp vụ cần biết **một người đăng ký lại bao nhiêu lần**. Cũng không được dùng list chỉ vì quen tay khi mục tiêu cốt lõi là kiểm tra một khóa đã xuất hiện hay chưa.

### 1.1. Cấu trúc dữ liệu và hợp đồng dữ liệu

Một **hợp đồng** (*contract*) nói rõ điều gì phải luôn đúng. Ví dụ:

- Mã khóa học phải **duy nhất trong toàn bộ hệ thống**.
- Một mã học viên luôn ánh xạ đến **tối đa một hồ sơ hiện hành**.
- Một học viên chỉ có **tối đa một đăng ký còn hiệu lực cho mỗi khóa**.
- Danh sách bài học phải hiển thị theo **`thu_tu` tăng dần**, không phải theo thứ tự bất kỳ.

Các hợp đồng là **quy tắc nghiệp vụ**, còn `set`, `dict`, bảng SQL hay chỉ mục là **công cụ hiện thực**. Cấu trúc dữ liệu chỉ bảo đảm phần quy tắc mà chính nó định nghĩa.

## 2. Tập hợp về mặt toán học: thành viên và tính duy nhất

Một tập hợp `A` gồm các phần tử phân biệt; cách viết `x∈A` nghĩa là «`x` thuộc tập `A`». Thứ tự liệt kê và số lần viết lại một phần tử không thay đổi tập:

$$
\{1,2,1\}=\{2,1\}=\{1,2\}.
$$

Hai tập bằng nhau khi chúng có **chính xác cùng các phần tử**:

$$
A=B
\quad\Longleftrightarrow\quad
\forall x,\ (x\in A\Leftrightarrow x\in B).
$$

Các phép toán thường gặp:

| Phép toán | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Hợp | `A∪B` | Thuộc `A` hoặc `B` |
| Giao | `A∩B` | Đồng thời thuộc `A` và `B` |
| Hiệu | `A\setminus B` | Thuộc `A` nhưng không thuộc `B` |
| Hiệu đối xứng | `A△B` | Chỉ thuộc một trong hai tập |
| Tập con | `A⊆B` | Mọi phần tử của `A` đều thuộc `B` |

Ví dụ với những mã bài học cần hoàn thành và đã hoàn thành:

```text
required = {71, 72, 73}
done     = {71, 73, 90}

required ∩ done = {71, 73}      bài đã xong và được yêu cầu
required \ done = {72}          bài còn thiếu
done \ required = {90}          bài hoàn thành ngoài danh sách yêu cầu
```

**Hợp đồng duy nhất** của tập hợp chỉ trả lời «có thành viên hay không». Nó **không lưu lý do xuất hiện**, **không lưu số lần xuất hiện**, và **không có vị trí đầu/cuối theo định nghĩa tập hợp**.

## 3. Ánh xạ là tập các cặp có khóa duy nhất

Về toán học, một ánh xạ hữu hạn có thể được xem là một tập các cặp `(k,v)`, trong đó **không có hai cặp khác nhau cùng khóa nhưng giá trị khác nhau**.

Cho tập khóa `K` và miền giá trị `V`. Một ánh xạ từng phần `M` có thể viết:

$$
M:K\rightharpoonup V.
$$

Ký hiệu mũi tên móc diễn tả rằng **không nhất thiết mọi khóa trong `K` đều được gán giá trị**. Khi một khóa đã xuất hiện trong ánh xạ, nó liên hệ với **đúng một giá trị**.

Ví dụ:

```text
M = {
  101 -> "Lan",
  102 -> "Minh",
  103 -> "Lan"
}
```

Map có **ba khóa duy nhất** (`101, 102, 103`), nhưng hai khóa có **cùng giá trị** `"Lan"`. Điều này hoàn toàn hợp lệ.

### 3.1. Khóa duy nhất không đồng nghĩa giá trị duy nhất

| Điều kiện | Ánh xạ thông thường có bảo đảm không? |
| --- | --- |
| Mỗi khóa có tối đa một giá trị đang gắn | **Có** |
| Hai khóa khác nhau không thể có cùng giá trị | **Không** |
| Mỗi giá trị phải được một khóa nào đó sử dụng | **Không** |
| Các khóa luôn được xuất theo thứ tự tăng dần | **Không** |
| Map chứa mọi khóa hợp lệ có thể tồn tại | **Không** |

Nếu bài toán đòi **mỗi giá trị cũng duy nhất**, ta đang yêu cầu ánh xạ **đơn ánh** (*injective*) trên miền khóa được lưu. Đó là **ràng buộc bổ sung**, không phải bản chất của mọi map.

Ví dụ: «mỗi mã học viên có một tên hiển thị» không có nghĩa «mỗi tên hiển thị chỉ thuộc một học viên». Dùng tên hiển thị làm khóa thay ID dễ làm mất dữ liệu khi hai học viên cùng tên.

### 3.2. Map không nhất thiết là một hàm toàn phần

Với hệ thống có `K={101,102,103,104}`, map chỉ chứa ba ID đầu không có giá trị cho ID `104`. Vì vậy, cần phân biệt:

- **Khóa chưa có:** không tồn tại cặp gắn với `104`.
- **Khóa đã có, giá trị là null/None:** tồn tại cặp nhưng giá trị được ghi là thiếu/chưa biết theo hợp đồng.
- **Khóa đã có, giá trị rỗng:** tồn tại cặp với chuỗi rỗng, tập rỗng hoặc danh sách rỗng tùy kiểu.

Ba trạng thái này có thể dẫn đến cách xử lý nghiệp vụ khác nhau.

### 3.3. Một key có thể trỏ tới danh sách nhiều giá trị

Ánh xạ thông thường yêu cầu **một giá trị cho mỗi khóa**, nhưng **giá trị đó có thể là một tập hoặc danh sách**:

```text
course_to_learners = {
  7 -> {101, 102},
  8 -> {101}
}
```

Đây là cách biểu diễn **một-nhiều** từ khóa học đến tập học viên trong bộ nhớ. Nó không vi phạm hợp đồng map: mỗi khóa `7`, `8` vẫn chỉ gắn với **một tập giá trị**.

## 4. «Thứ tự» có ít nhất ba nghĩa cần phân biệt

Trong thiết kế dữ liệu, câu «cấu trúc có thứ tự» không đủ rõ. Thường phải phân biệt:

1. **Thứ tự vị trí của dãy:** phần tử thứ nhất, thứ hai, thứ ba có ý nghĩa.
2. **Thứ tự chèn:** duyệt phần tử/khóa theo lần đầu chúng được đưa vào cấu trúc.
3. **Thứ tự sắp xếp:** duyệt theo quy tắc so sánh như ID tăng dần, tên theo một phép đối chiếu hoặc thời gian giảm dần.

Hai thứ tự sau **không giống nhau**:

```text
Thứ tự chèn khóa:    30, 10, 20
Thứ tự sắp xếp tăng: 10, 20, 30
```

### 4.1. Hợp đồng của từng cấu trúc Python

| Cấu trúc | Tính duy nhất | Thứ tự quan sát/duyệt |
| --- | --- | --- |
| `list` | Không tự loại trùng | **Giữ thứ tự vị trí** |
| `tuple` | Không tự loại trùng | **Giữ thứ tự vị trí** |
| `set` | Phần tử duy nhất theo bằng nhau/hash | **Không bảo đảm thứ tự chèn hay thứ tự sắp xếp** |
| `dict` (Python 3.7+) | Khóa duy nhất | **Giữ thứ tự chèn của khóa** khi duyệt |
| `sorted(...)` | Không tự loại trùng | Trả danh sách **theo khóa sắp xếp** |

Trong Python hiện đại, **`dict` giữ thứ tự chèn** là một bảo đảm của ngôn ngữ (từ Python 3.7). Khi gán lại giá trị cho **khóa đã tồn tại**, vị trí duyệt của khóa đó **không tự chuyển về cuối**. Khi xóa một khóa rồi chèn lại, nó xuất hiện ở cuối thứ tự chèn.

Ngược lại, `set` không cam kết thứ tự; không được coi thứ tự kết quả `print(my_set)` là thứ tự nghiệp vụ, kể cả khi một lần chạy tình cờ trông có vẻ đã sắp xếp.

### 4.2. Khi cần cả duy nhất và thứ tự chèn

Một cách giữ **lần xuất hiện đầu tiên** của mỗi phần tử là lưu **list đầu ra** và một **set đã gặp**. Với các giá trị dùng được làm phần tử set, Python còn có thể dùng:

```python
ids = [30, 10, 30, 20, 10]

giu_lan_dau = list(dict.fromkeys(ids))
print(giu_lan_dau)  # [30, 10, 20]

sap_xep_tang = sorted(set(ids))
print(sap_xep_tang)  # [10, 20, 30]
```

Hai kết quả khác nhau vì phục vụ **hai hợp đồng khác nhau**. Không nên tự sắp xếp một danh sách bài học nếu yêu cầu là giữ **thứ tự do tác giả đặt**, hoặc giữ thứ tự chèn khi giao diện cần **xếp theo ngày đăng tải**.

### 4.3. Thứ tự phải được định nghĩa theo thuộc tính nghiệp vụ

Nếu bài học có `thu_tu`, khóa học có `published_at` và người dùng có `ten_hien_thi`, ta phải chọn đúng tiêu chí hiển thị:

- `ORDER BY thu_tu ASC`: thứ tự bài học do nội dung quy định.
- `ORDER BY published_at DESC, id DESC`: bài mới trước, có ID phá hòa khi trùng thời điểm.
- Sắp xếp theo tên: còn cần xác định **quy tắc so sánh**, xử lý chữ hoa/thường, dấu tiếng Việt và ngôn ngữ.

Thứ tự chèn trong một `dict` hoặc danh sách **không thay thế** tiêu chí sắp xếp nghiệp vụ khi dữ liệu đến từ nhiều nguồn hoặc nhiều lần chạy.

## 5. Phép bằng nhau và hash quyết định «trùng» theo nghĩa nào

Với **hash set/hash map**, việc xác định một phần tử hay khóa đã tồn tại thường dựa vào:

1. **Hàm băm** (*hash function*) chuyển khóa thành một giá trị hash để định vị vùng lưu trữ.
2. **Phép bằng nhau** (*equality*) để quyết định hai khóa có thực sự là **cùng khóa** hay không.

Hợp đồng quan trọng trong Python:

> Nếu `a == b` và cả hai được dùng làm khóa/hashable, thì `hash(a) == hash(b)` phải đúng.

Chiều ngược lại **không bắt buộc**: `hash(a) == hash(b)` **không có nghĩa** `a == b`. Hai khóa khác nhau có thể va chạm hash (*hash collision*); cấu trúc bảng băm vẫn cần kiểm tra bằng nhau để phân biệt chúng.

### 5.1. Không phải mọi giá trị đều dùng trực tiếp làm khóa

```python
ok = {(101, 7), (101, 8)}  # Tuple gồm các số nguyên hashable.

# Giá trị list có thể thay đổi nên không hashable:
# khong_duoc = {[101, 7]}
# TypeError: unhashable type: 'list'

# Tuple chứa list vẫn không hashable:
# khong_duoc = {([101], 7)}
```

Trong Python, `str`, `int` và tuple của các thành phần hashable thường dùng được làm khóa; `list`, `dict` và `set` thường không dùng được làm khóa trực tiếp. `frozenset` có thể dùng nếu các thành phần của nó hashable.

Một đối tượng tùy chỉnh có thể hashable hoặc không tùy cách định nghĩa `__eq__` và `__hash__`. **Tính bất biến của giá trị là điều kiện thiết kế quan trọng nhưng chưa phải mô tả đầy đủ mọi quy tắc hash trong mọi lớp Python.**

### 5.2. Trùng theo phép bằng nhau có thể gây bất ngờ

Trong Python, các giá trị sau so sánh bằng nhau:

```python
print(True == 1)   # True
print(1 == 1.0)    # True

s = {1, True, 1.0}
print(len(s))      # 1
```

Nếu nghiệp vụ cần **phân biệt kiểu dữ liệu**, ví dụ mã `1` và cờ `True` là hai loại khóa khác nhau, phải thiết kế khóa có **nhãn kiểu** hoặc chuẩn hóa đầu vào trước khi chèn:

```python
keys = {("course", 1), ("feature_flag", True)}
print(len(keys))  # 2
```

Ngược lại, với ID chỉ được phép là **số nguyên không âm**, nên kiểm tra kiểu ở biên ứng dụng thay vì để `True` đi vào nơi chấp nhận `1` do Python xem `bool` là lớp con của `int`.

### 5.3. Khóa dựa trên đối tượng có thể thay đổi là nguy hiểm

Nếu hash hoặc quan hệ bằng nhau của một khóa thay đổi **sau khi khóa được đưa vào set/dict**, cấu trúc có thể không còn tra cứu nó đúng cách. Vì vậy:

- Ưu tiên khóa **ổn định về giá trị**, như ID không thay đổi hoặc tuple từ các trường định danh bất biến.
- Đừng dùng các thuộc tính có thể sửa (tên hiển thị, trạng thái đăng ký) làm thành phần của khóa nếu chúng làm thay đổi nhận diện.
- Nếu khóa cần thay đổi, thường an toàn hơn là **xóa liên kết cũ và tạo liên kết mới** theo hợp đồng.

## 6. Thao tác tập hợp bằng Python

### 6.1. Tạo, tra cứu, thêm và xóa

```python
required = {71, 72, 73}
done = {71, 73, 90}

print(71 in required)      # True
print(75 in required)      # False

required.add(72)           # Đã có: tập không thêm một bản sao thứ hai.
print(len(required))       # 3

required.add(74)
print(74 in required)      # True

required.discard(999)      # Không có vẫn không lỗi.
# required.remove(999)     # KeyError nếu phần tử không tồn tại.
```

Ở đây, `add` có tính **idempotent** đối với nội dung tập: chèn cùng một giá trị lặp lại không làm tăng số phần tử. Tuy nhiên, điều đó **không có nghĩa** mọi thao tác có sử dụng set trong hệ thống đều idempotent; nếu đồng thời ghi log, gửi thông báo hoặc thay đổi dữ liệu khác, các hiệu ứng ấy có thể vẫn xảy ra nhiều lần.

### 6.2. Tập hợp phục vụ kiểm tra tiến độ học tập

```python
required = {71, 72, 73}
done = {71, 73, 90}

missing = required - done
completed_required = required & done
extra = done - required

print(sorted(missing))             # [72]
print(sorted(completed_required))  # [71, 73]
print(sorted(extra))               # [90]

print(required <= done)  # False: chưa hoàn thành tất cả bài bắt buộc.
```

`required <= done` kiểm tra **tập con**. Đây là một cách diễn đạt rõ hơn việc đếm «đã xong bao nhiêu bài» rồi suy ra «đã xong tất cả», vì số lượng bằng nhau chưa chắc các **ID tương ứng** đã khớp.

### 6.3. Set không lưu số lần xuất hiện

```python
events = [7, 8, 7, 7, 8]

print(len(events))     # 5 sự kiện
print(len(set(events)))  # 2 giá trị phân biệt
```

Nếu mục tiêu là «có bao nhiêu **sự kiện**», dùng `len(set(events))` là sai. Nó chỉ trả số giá trị **phân biệt**.

## 7. Ánh xạ bằng Python: thêm, tra cứu, cập nhật và khóa thiếu

### 7.1. Thao tác cơ bản với `dict`

```python
student_names: dict[int, str] = {
    101: "Lan",
    102: "Minh",
}

student_names[103] = "Lan"   # Giá trị trùng vẫn hợp lệ.
student_names[101] = "Lan Anh"  # Ghi đè giá trị của khóa đã tồn tại.

print(student_names[101])     # Lan Anh
print(101 in student_names)    # True: kiểm tra KHÓA.
print("Lan" in student_names)  # False: không kiểm tra các giá trị.
print(len(student_names))      # 3 khóa.
print(list(student_names))     # [101, 102, 103] theo thứ tự chèn.
```

Phép `in` trên dict kiểm tra **key**, không phải value. Muốn kiểm tra giá trị, có thể xét `student_names.values()`, nhưng tra cứu theo giá trị thường không có cùng độ phức tạp và hợp đồng như tra cứu theo khóa.

### 7.2. Gán trùng khóa: ghi đè chứ không tạo bản ghi thứ hai

```python
data = {"A": 1}
data["A"] = 2

print(data)       # {'A': 2}
print(len(data))  # 1
```

Hành vi này có thể đúng nếu yêu cầu là **cập nhật giá trị hiện hành**. Nhưng nếu đang nhập danh sách khóa học và **cấm ID trùng**, việc gán trực tiếp sẽ **âm thầm xóa dấu vết bản ghi trước**.

Vì vậy, hợp đồng «mỗi ID duy nhất» cần quyết định:

- **Reject:** báo lỗi khi ID đã tồn tại.
- **Replace:** bản ghi mới thay thế bản ghi trước.
- **Merge:** gộp có quy tắc, ví dụ cộng số lượng hoặc kết hợp tập thuộc tính.
- **Keep first:** giữ bản ghi đầu tiên và bỏ qua các bản ghi sau.

Đó là bốn chính sách **khác nhau**, không thể tự suy ra từ việc dùng `dict`.

### 7.3. Thiếu khóa và giá trị `None`

`dict.get(key)` trả `None` khi khóa không tồn tại nếu không cung cấp giá trị mặc định. Nhưng một khóa có thể **thực sự lưu `None`**:

```python
profiles: dict[int, str | None] = {
    101: None,
    102: "Đang học thuật toán",
}

print(profiles.get(101))  # None: khóa TỒN TẠI.
print(profiles.get(999))  # None: khóa KHÔNG TỒN TẠI.

print(101 in profiles)    # True
print(999 in profiles)    # False
```

Nếu cần phân biệt hai trường hợp, dùng `key in mapping` hoặc **sentinel** riêng:

```python
missing = object()
value = profiles.get(999, missing)

if value is missing:
    print("Chưa có khóa")
elif value is None:
    print("Khóa có tồn tại nhưng chưa có hồ sơ")
else:
    print(value)
```

**Không** dùng `if not mapping.get(key):` để quyết định khóa có tồn tại hay không: chuỗi rỗng, số 0, `False` và `None` đều có thể là **giá trị hợp lệ** nhưng được xem là false trong điều kiện Boolean.

## 8. Thuật toán loại trùng mà vẫn giữ thứ tự xuất hiện đầu tiên

**Đề bài:** từ một danh sách ID có thể lặp, tạo danh sách không trùng nhưng giữ **thứ tự xuất hiện lần đầu**.

```text
Đầu vào: [8, 7, 8, 9, 7, 10]
Đầu ra:  [8, 7, 9, 10]
```

### 8.1. Thuật toán dùng list và set

```python
def unique_in_first_seen_order(values: list[int]) -> list[int]:
    seen: set[int] = set()
    result: list[int] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)

    return result


print(unique_in_first_seen_order([8, 7, 8, 9, 7, 10]))
# [8, 7, 9, 10]

print(unique_in_first_seen_order([]))       # []
print(unique_in_first_seen_order([5, 5, 5])) # [5]
```

`seen` phục vụ **tra cứu nhanh**, còn `result` giữ **thứ tự vị trí**. Nếu trả `list(seen)` thay vì `result`, chương trình **mất bảo đảm thứ tự lần đầu**.

### 8.2. Bảng lần vết

| Lần đọc | `value` | Đã có trong `seen`? | `result` sau lần đọc |
| ---: | ---: | --- | --- |
| 1 | 8 | Chưa | `[8]` |
| 2 | 7 | Chưa | `[8,7]` |
| 3 | 8 | Có | `[8,7]` |
| 4 | 9 | Chưa | `[8,7,9]` |
| 5 | 7 | Có | `[8,7,9]` |
| 6 | 10 | Chưa | `[8,7,9,10]` |

### 8.3. Chứng minh bằng bất biến

Sau khi xử lý `i` phần tử đầu tiên:

1. `seen` chứa **đúng tập các giá trị phân biệt** đã xuất hiện trong tiền tố đó.
2. `result` chứa mỗi giá trị ấy **đúng một lần**, theo **thứ tự lần đầu xuất hiện**.

**Khởi tạo:** khi chưa đọc phần tử nào, cả hai đều rỗng nên bất biến đúng.

**Duy trì:** nếu `value` đã trong `seen`, bỏ qua nó, nên tập và thứ tự lần đầu không đổi. Nếu chưa có, thêm nó vào `seen` và nối vào cuối `result`, đúng vì đây là **lần đầu** giá trị xuất hiện.

**Kết thúc:** sau khi đọc cả danh sách, bất biến bảo đảm `result` đúng với đặc tả.

Với hash set có phép băm và tra cứu trung bình chi phí hằng số, thời gian trung bình kỳ vọng theo giả định hash phù hợp là **`O(n)`**, bộ nhớ phụ **`O(u)`** với `u` giá trị phân biệt, `u≤n`. Đây **không phải bảo đảm tệ nhất `O(n)`** khi tồn tại nhiều va chạm hash bất lợi.

### 8.4. Nếu phần tử không hashable?

Nếu danh sách chứa các list hoặc dict, không thể đưa thẳng chúng vào `set`. Một số hướng:

- Chọn một **khóa nhận diện hashable**, ví dụ `record["id"]`, nếu đó đúng là tiêu chuẩn duy nhất.
- Biến đổi thành dạng biểu diễn chuẩn hóa ổn định trước khi tra cứu, nếu phép biến đổi giữ đúng ngữ nghĩa.
- Dùng so sánh tuyến tính giữa các phần tử để loại trùng khi dữ liệu nhỏ và không có khóa hashable phù hợp; có thể tốn **`O(n²)`**.

Không nên tự biến một đối tượng phức tạp thành chuỗi tùy tiện nếu nhiều đối tượng khác nhau có thể nhận cùng chuỗi hoặc cùng đối tượng có thể được xuất thành chuỗi khác nhau.

## 9. Xây dựng chỉ mục ánh xạ mà không nuốt mất ID trùng

**Đề bài:** một tập bản ghi khóa học có `id` duy nhất. Cần tra cứu khóa học theo ID, nhưng đầu vào có thể chứa hai bản ghi cùng ID do lỗi tích hợp.

### 9.1. Định nghĩa bản ghi

```python
from dataclasses import dataclass
from collections.abc import Iterable


@dataclass(frozen=True)
class Course:
    id: int
    title: str


def index_courses(rows: Iterable[Course]) -> dict[int, Course]:
    result: dict[int, Course] = {}

    for course in rows:
        if type(course.id) is not int or course.id <= 0:
            raise ValueError("ID khóa học phải là số nguyên dương")
        if course.id in result:
            raise ValueError(f"Trùng mã khóa học: {course.id}")
        result[course.id] = course

    return result


catalog = index_courses([
    Course(7, "CS Fundamentals"),
    Course(8, "Data Structures"),
])
print(catalog[7].title)  # CS Fundamentals
```

Lệnh `if course.id in result` thể hiện **chính sách từ chối trùng**, còn `result[course.id] = course` tạo ánh xạ dùng để tra cứu.

Nếu dùng ngay:

```python
catalog = {course.id: course for course in rows}
```

với một `rows` nào đó chứa ID trùng, bản ghi đến sau **thay thế** bản ghi đến trước. Cú pháp comprehension ngắn nhưng **không hiện thực hợp đồng phải báo lỗi khi trùng**.

### 9.2. Khi nào «giữ bản ghi sau» lại đúng?

Nếu dữ liệu là **các lần cập nhật trạng thái theo thời gian**, chính sách «giữ mới nhất» có thể hợp lệ. Tuy nhiên, cần xác định **mới nhất theo trường thời gian hay phiên bản nào**, không chỉ dựa vào thứ tự đến của gói tin.

Ví dụ hai sự kiện:

```text
version=12, status="ACTIVE"
version=11, status="PENDING"
```

Nếu sự kiện phiên bản 11 đến **sau**, gán đè theo thứ tự nhận sẽ làm trạng thái **đi lùi**. Trong trường hợp này phải so sánh phiên bản và giữ bản ghi có **version lớn hơn**, theo một quy tắc được đặc tả.

## 10. Ánh xạ một–nhiều và nhiều–nhiều

Trong nền tảng học tập:

- Một khóa học có thể có **nhiều bài học**.
- Một học viên có thể tham gia **nhiều khóa học**.
- Một khóa học có thể có **nhiều học viên**.

Một ánh xạ `key → scalar` là chưa đủ để giữ **nhiều giá trị cho một khóa**. Có thể dùng `dict[int, list[int]]` hoặc `dict[int, set[int]]` theo hợp đồng.

### 10.1. Gom nhóm nhưng vẫn giữ thứ tự bài học

```python
lessons = [
    (7, 72),
    (7, 71),
    (8, 81),
    (7, 73),
]

by_course: dict[int, list[int]] = {}
for course_id, lesson_id in lessons:
    by_course.setdefault(course_id, []).append(lesson_id)

print(by_course[7])  # [72, 71, 73] theo thứ tự nguồn vào.
```

Danh sách con **giữ thứ tự và cho phép trùng**. Nếu thứ tự mong muốn là `thu_tu` của bài học, phải **sắp xếp theo thuộc tính đó** hoặc đưa dữ liệu vào đã có thứ tự được bảo đảm; không nên tự xem thứ tự nhận là thứ tự dạy học.

### 10.2. Gom nhóm chỉ cần thành viên duy nhất

```python
enrollments = [
    (101, 7),
    (101, 8),
    (101, 7),
    (102, 8),
]

courses_by_student: dict[int, set[int]] = {}
students_by_course: dict[int, set[int]] = {}

for student_id, course_id in enrollments:
    courses_by_student.setdefault(student_id, set()).add(course_id)
    students_by_course.setdefault(course_id, set()).add(student_id)

print(courses_by_student[101] == {7, 8})  # True
print(students_by_course[8] == {101, 102})  # True
```

Ở ví dụ này, cặp `(101,7)` xuất hiện hai lần trong nguồn nhưng chỉ được giữ **một lần về mặt thành viên**. Nếu nghiệp vụ coi mỗi bản ghi là một **lần đăng ký có ý nghĩa**, cách biểu diễn này đã **làm mất thông tin**.

### 10.3. Bảng liên kết vẫn cần thiết khi quan hệ có thuộc tính

Nếu một đăng ký có `ngay_dang_ky`, `trang_thai`, `diem` hoặc `dot_hoc`, chỉ lưu `student_id → set(course_id)` không đủ. Có thể thiết kế:

```text
DangKy(
    student_id,
    course_id,
    term_id,
    status,
    enrolled_at
)
```

Khóa duy nhất lúc đó có thể là `(student_id, course_id, term_id)` **nếu** mỗi học viên được đăng ký tối đa một lần trong một đợt. Không có một quy tắc khóa duy nhất phù hợp với tất cả hệ thống, nhất là khi cần lưu lịch sử đăng ký lại.

## 11. Hợp đồng về thứ tự khi trao đổi JSON và truy vấn SQL

Một cấu trúc có thứ tự trong **bộ nhớ Python** không có nghĩa thứ tự đó tồn tại tự động ở mọi **ranh giới hệ thống**.

### 11.1. JSON: mảng có thứ tự, đối tượng là ánh xạ có tên trường

JSON có hai hình thức hữu ích:

```json
{
  "courseId": 7,
  "title": "CS Fundamentals",
  "lessonIds": [72, 71, 73]
}
```

- `lessonIds` là **mảng**: thứ tự các phần tử có ý nghĩa trong biểu diễn JSON.
- Đối tượng ở ngoài chứa các **thành viên được đặt tên**; về ngữ nghĩa JSON, không nên dựa vào **thứ tự xuất hiện của các tên trường** để quyết định nghiệp vụ.
- Tên trường của đối tượng JSON **nên là duy nhất**; khi trùng tên, các bộ phân tích có thể xử lý không giống nhau (lấy giá trị đầu, giá trị cuối hoặc báo lỗi), gây vấn đề tương tác.
- Key của đối tượng JSON là **chuỗi**, không tự bảo toàn kiểu khóa số nguyên của một dict Python. Nếu cần trao đổi một map có khóa phức tạp, nên đặc tả dạng mảng các bản ghi cặp khóa–giá trị.

Ví dụ **không nên sinh**:

```json
{
  "courseId": 7,
  "courseId": 8
}
```

Đây không phải cách hợp lệ để biểu diễn «một khóa học có hai ID». Hai tên trường trùng có thể khiến dữ liệu bị ghi đè hoặc bị từ chối tùy bộ phân tích; phải thiết kế dữ liệu theo đúng ý nghĩa, ví dụ một **mảng ID** nếu có nhiều khóa.

### 11.2. SQL: hàng bảng không mặc nhiên có thứ tự

Trong cơ sở dữ liệu quan hệ, một bảng có thể có nhiều hàng nhưng **thứ tự trả về của truy vấn không được bảo đảm nếu thiếu `ORDER BY`**:

```sql
SELECT id, title
FROM course
ORDER BY published_at DESC, id DESC;
```

Nếu một số khóa có cùng `published_at`, dùng thêm `id` làm khóa phá hòa giúp tạo thứ tự **xác định** khi `id` duy nhất. Điều này quan trọng với phân trang, cache, xuất dữ liệu và kiểm thử.

### 11.3. SQL có thể giữ hàng trùng

SQL thường có **ngữ nghĩa đa tập (*bag*)** ở kết quả truy vấn:

```sql
SELECT course_id
FROM enrollment;
```

Nếu nhiều học viên cùng học một khóa, cột `course_id` sẽ lặp nhiều lần. Muốn tập **mã khóa học phân biệt**:

```sql
SELECT DISTINCT course_id
FROM enrollment
ORDER BY course_id;
```

`DISTINCT` tác động đến các cột được chọn trong kết quả. Nó không thay thế ràng buộc **`UNIQUE`/khóa chính** trên dữ liệu gốc để ngăn các bản ghi liên kết trùng theo quy tắc nghiệp vụ.

### 11.4. Ràng buộc duy nhất ở cơ sở dữ liệu

Ví dụ một bảng đăng ký:

```sql
CREATE TABLE learner (
    id BIGINT PRIMARY KEY
);

CREATE TABLE course (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollment (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (learner_id, course_id),
    FOREIGN KEY (learner_id) REFERENCES learner(id),
    FOREIGN KEY (course_id) REFERENCES course(id)
);
```

`PRIMARY KEY (learner_id, course_id)` bảo đảm **mỗi cặp chỉ có một bản ghi**, đồng thời các khóa ngoại bảo đảm ID được tham chiếu có thật. Nếu cần nhiều lần đăng ký trong lịch sử, khóa chính phải thay đổi theo **định nghĩa của một lần đăng ký**.

Với các cột có thể `NULL`, ý nghĩa «duy nhất» còn phụ thuộc quy tắc của hệ quản trị cơ sở dữ liệu. Tránh giả định tất cả hệ quản trị xử lý nhiều giá trị `NULL` trong ràng buộc `UNIQUE` giống nhau.

## 12. Hiệu năng: tại sao set/map thường tra cứu nhanh?

Một cách hiện thực phổ biến của set/map là **bảng băm** (*hash table*). Từ hash của khóa, cấu trúc xác định vị trí lưu trữ và xử lý va chạm khi các khóa khác nhau có hash chung hoặc rơi vào cùng vùng.

Theo giả định **hàm băm phân bố phù hợp**, hệ số tải được quản lý và chi phí băm/so sánh khóa được xem là hằng số:

| Thao tác | List | Hash set | Hash dict/map |
| --- | --- | --- | --- |
| Kiểm tra phần tử/khóa có tồn tại | `O(n)` tuyến tính | `O(1)` trung bình/kỳ vọng | `O(1)` trung bình/kỳ vọng cho khóa |
| Thêm phần tử/khóa | `O(1)` khấu hao nếu append vào list động | `O(1)` trung bình, có thể phải mở rộng | `O(1)` trung bình, có thể phải mở rộng |
| Xóa theo giá trị/khóa | `O(n)` để tìm/di chuyển trong nhiều trường hợp | `O(1)` trung bình | `O(1)` trung bình |
| Duyệt toàn bộ `n` mục | `O(n)` | `O(n)` | `O(n)` |
| Lấy mục theo vị trí `i` | `O(1)` | Không có chỉ số vị trí theo hợp đồng set | Không có chỉ số vị trí số học như list |
| Xuất dữ liệu đã sắp xếp | Thường `O(n log n)` khi sắp xếp | Thường `O(n log n)` khi sắp xếp | Thường `O(n log n)` khi sắp xếp khóa |

**Không nên đọc `O(1)` là bảo đảm mọi phép tra cứu mất đúng một thao tác.** Bảng băm có thể gặp va chạm, phải mở rộng vùng lưu trữ và tính hash của đối tượng khóa. Trường hợp bất lợi có thể làm chi phí một phép tra cứu/chèn tăng đến `O(n)`.

### 12.1. «Trung bình», «khấu hao» và «tệ nhất» là các ý khác nhau

- **Trung bình/kỳ vọng cho hash table** phụ thuộc đặc điểm hash, sự phân bố khóa và giả định phân tích.
- **Khấu hao** xét **tổng chi phí qua một chuỗi thao tác**, ví dụ khi bảng băm thỉnh thoảng tăng dung lượng.
- **Tệ nhất từng thao tác** vẫn có thể cao do va chạm hoặc tái cấu trúc.

Vì thế, phát biểu «dict tra cứu `O(1)`» nên được hiểu **trong mô hình và điều kiện điển hình**, không phải cam kết độ trễ cố định tuyệt đối. Nếu đầu vào có thể bị điều khiển bởi tác nhân không tin cậy, cần tính cả rủi ro **tấn công tạo nhiều va chạm hash** và các biện pháp của runtime.

### 12.2. Khi cần truy vấn theo khoảng hoặc thứ tự

Hash map giỏi tra cứu bằng **khóa chính xác**, nhưng không có ưu điểm tự nhiên khi hỏi:

- «Liệt kê mọi khóa trong khoảng `[100,200]`».
- «Lấy khóa nhỏ nhất đang có».
- «Duyệt các khóa đã sắp xếp mà không sort lại».

Một **cấu trúc cây tìm kiếm cân bằng** có thể hỗ trợ tìm/thêm/xóa theo khóa với `O(log n)` tệ nhất và duyệt theo thứ tự với `O(n)`, tùy mô hình và cách hiện thực. Các hệ quản trị cơ sở dữ liệu thường dùng những cấu trúc chỉ mục như **B-tree/B+tree** để hỗ trợ tra cứu theo khóa và quét phạm vi.

Python chuẩn có `dict` giữ **thứ tự chèn**, nhưng **không cung cấp một sorted-map tổng quát được bảo đảm `O(log n)` như một kiểu xây sẵn**. Nếu thường xuyên cần dữ liệu có thứ tự sắp xếp và cập nhật, hãy chọn cấu trúc/phương án phù hợp thay vì gọi `sorted(mapping)` trước mọi thao tác mà không xét chi phí.

### 12.3. Chi phí bộ nhớ cũng là một hợp đồng thiết kế

Hash set/map phải lưu cấu trúc tra cứu, khoảng trống dự trữ và thông tin khóa; chúng thường dùng **nhiều bộ nhớ phụ hơn một list đơn giản** chứa cùng số phần tử. Đổi lại, ta có tra cứu thành viên/khóa nhanh hơn trong nhiều trường hợp.

Một hệ thống phục vụ hàng triệu ID nên đo **bộ nhớ đỉnh**, **phân bố kích thước key/value**, **độ trễ mở rộng**, và **mẫu tra cứu**, không chỉ nhìn Big-O.

## 13. Duy nhất trong bộ nhớ khác duy nhất khi nhiều yêu cầu cùng ghi

Một `set` trong một tiến trình giúp ngăn **hai bản sao cùng giá trị bên trong chính set đó**. Nhưng nó **không tự đồng bộ hóa** với những tiến trình khác, máy chủ khác hay cơ sở dữ liệu khác.

### 13.1. Tình huống cạnh tranh khi đăng ký khóa học

Hai yêu cầu HTTP cùng nhận đăng ký `(learner_id=101, course_id=7)`:

```text
Yêu cầu A: SELECT -> chưa có cặp (101,7).
Yêu cầu B: SELECT -> chưa có cặp (101,7).
Yêu cầu A: INSERT (101,7).
Yêu cầu B: INSERT (101,7).
```

Nếu chỉ kiểm tra `if key not in local_seen`, kết quả phụ thuộc vào **những phiên làm việc và những bản sao dữ liệu**. Phần mềm có thể tạo hai bản ghi cùng cặp nếu tầng dữ liệu không có ràng buộc thích hợp.

Một `PRIMARY KEY` hoặc `UNIQUE` trên bộ khóa nghiệp vụ giúp cơ sở dữ liệu **từ chối bản ghi trùng**, kể cả khi nhiều thao tác cùng chạy. Ứng dụng phải xử lý xung đột: báo «đã có», trả kết quả tương đương cho retry hoặc yêu cầu người dùng xác nhận nếu hai thao tác có ý nghĩa khác nhau.

### 13.2. Tính idempotent phụ thuộc vào ý nghĩa của thao tác

- «Đảm bảo học viên nằm trong tập thành viên của khóa học» có thể được thiết kế **idempotent**: lặp lại cùng yêu cầu không tạo thêm thành viên.
- «Ghi nhận một lần thanh toán mới» không được phép coi mọi bản ghi giống nhau là cùng giao dịch nếu thiếu **định danh giao dịch**.
- «Tăng số lượt xem» có thể cần **đếm mọi sự kiện**, không dùng set để loại các sự kiện trông giống nhau.

Do đó phải định nghĩa **đơn vị duy nhất**: người dùng, cặp người dùng–khóa học, sự kiện theo `event_id`, phiên thanh toán hay cửa sổ thời gian.

### 13.3. Khóa idempotency có phạm vi và thời hạn

API thường nhận `Idempotency-Key` hoặc một định danh tương đương để tránh lặp một thao tác do retry. Nhưng «cùng khóa» chỉ có nghĩa khi xác định:

- Nó thuộc **người dùng/tenant nào**?
- Phạm vi áp dụng là **loại thao tác** nào?
- Thời gian lưu khóa và kết quả kéo dài bao lâu?
- Nếu cùng khóa nhưng **payload khác**, hệ thống trả lỗi hay xử lý thế nào?

Một map cache ở ứng dụng không tự bảo đảm tính duy nhất toàn hệ thống nếu thao tác và kiểm tra không được phối hợp với tầng ghi dữ liệu bền vững.

## 14. Chuẩn hóa dữ liệu: thế nào được coi là cùng một khóa?

Ngay cả khi cấu trúc dùng đúng `set` hoặc `dict`, kết quả có thể sai nếu **quan hệ bằng nhau** không khớp định nghĩa nghiệp vụ.

### 14.1. Khoảng trắng và chữ hoa/thường

Hai chuỗi:

```text
"CS101"
" cs101 "
```

có thể được coi là **cùng mã khóa** nếu hệ thống quy định mã **không phân biệt chữ hoa/thường và bỏ khoảng trắng ngoài cùng**. Nhưng có miền dữ liệu mà chữ hoa/thường **có ý nghĩa**, nên không nên tự động đổi mọi khóa thành chữ thường.

Một chính sách minh họa:

```python
def normalize_course_code(code: str) -> str:
    if not isinstance(code, str):
        raise TypeError("Mã khóa học phải là chuỗi")
    normalized = code.strip().casefold()
    if not normalized:
        raise ValueError("Mã khóa học không được rỗng")
    return normalized


print(normalize_course_code(" CS101 "))  # cs101
print(normalize_course_code("cs101"))    # cs101
```

Điều này hợp lệ **chỉ khi hợp đồng định nghĩa như vậy**. Không nên dùng chính sách này một cách mặc định cho mọi loại định danh, mật khẩu, chuỗi ký số hoặc địa chỉ/định danh của hệ thống ngoài.

### 14.2. Unicode và giá trị hiển thị giống nhau

Hai chuỗi có thể trông giống nhau nhưng được mã hóa bằng **chuỗi code point khác nhau**, ví dụ ký tự có dấu được biểu diễn theo dạng dựng sẵn hoặc dạng kết hợp. Với một số miền dữ liệu, cần chính sách chuẩn hóa Unicode như NFC trước khi so sánh; với miền khác, cần giữ nguyên byte hoặc mã định danh ban đầu.

Chọn chuẩn hóa phải dựa trên **đặc tả và khả năng tương tác**, không dựa trên suy nghĩ «người dùng nhìn giống nhau thì chắc chắn là một khóa».

### 14.3. Định danh là số hay chuỗi?

Nếu mã `"0012"` mang ý nghĩa nghiệp vụ khác `"12"`, chuyển cả hai thành số nguyên `12` sẽ **làm mất khác biệt**. Khi mã có số 0 ở đầu hoặc ký tự đặc biệt, nên cân nhắc giữ **kiểu chuỗi** và áp dụng quy tắc chuẩn hóa phù hợp.

Tương tự, trong JSON các tên trường là chuỗi, nên dùng key `1` trong dict Python rồi serialize thành tên trường có thể không bảo toàn toàn bộ **ngữ nghĩa kiểu khóa** khi truyền sang hệ thống khác.

## 15. Kiểm thử hợp đồng thay vì chỉ kiểm tra một ví dụ thành công

### 15.1. Hợp đồng của set

Với một tập `S`:

1. Sau khi `S.add(x)`, phải có `x in S`.
2. Thêm lại `x` (theo phép bằng nhau của cấu trúc) **không làm tăng kích thước**.
3. Không được suy ra thứ tự chèn từ kết quả duyệt `S`.

### 15.2. Hợp đồng của map

Với ánh xạ `M`:

1. Mỗi khóa chỉ có một giá trị đang gắn.
2. Gán giá trị mới cho khóa đã tồn tại **thay** giá trị cũ theo hợp đồng `dict`.
3. Hai khóa khác nhau **có thể** trỏ tới cùng giá trị.
4. `M.get(k) is None` **không đủ** kết luận `k` vắng mặt.
5. Thứ tự duyệt `dict` Python 3.7+ là thứ tự chèn, **không phải** thứ tự tăng dần theo khóa.

### 15.3. Kiểm thử với dữ liệu nhỏ nhưng sát biên

| Đầu vào | Điều cần kiểm tra |
| --- | --- |
| `[]` | Kết quả rỗng, không truy cập phần tử không tồn tại |
| `[7]` | Duy nhất một phần tử |
| `[7,7,7]` | Set có kích thước 1, multiset vẫn ghi tần suất 3 |
| `[30,10,30,20]` | Loại trùng giữ thứ tự ra `[30,10,20]` |
| Map có khóa `1` và `True` | Có thể xem là cùng khóa trong Python nếu không chuẩn hóa kiểu |
| Map chứa `101: None` | Phân biệt khóa có giá trị `None` với khóa vắng mặt |
| Hai bản ghi cùng ID nhưng dữ liệu khác | Theo chính sách phải báo lỗi, ghi đè hoặc giải quyết xung đột rõ ràng |
| Dữ liệu chèn theo `[30,10,20]` | Không nhầm thứ tự chèn với thứ tự sắp xếp |
| Cùng một đăng ký được gửi hai lần đồng thời | Ràng buộc duy nhất ở tầng lưu trữ vẫn có hiệu lực |

### 15.4. Các phép kiểm tra tự động

```python
def check_unique_stable():
    cases = [
        ([], []),
        ([7], [7]),
        ([7, 7, 7], [7]),
        ([30, 10, 30, 20], [30, 10, 20]),
    ]

    for values, expected in cases:
        actual = unique_in_first_seen_order(values)
        assert actual == expected
        assert len(actual) == len(set(actual))
        assert set(actual) == set(values)


# Gọi sau khi đã định nghĩa unique_in_first_seen_order.
```

Những kiểm tra này giúp phát hiện lỗi triển khai, nhưng một tập ca thử hữu hạn **không thay thế** lập luận bằng bất biến cho **mọi đầu vào hợp lệ**.

## 16. Lựa chọn cấu trúc theo thao tác cần hỗ trợ

Thay vì hỏi «set hay map cái nào tốt hơn?», hãy bắt đầu từ **hợp đồng và kiểu thao tác**:

| Nhu cầu | Cấu trúc nên cân nhắc | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Kiểm tra ID đã tồn tại | Set | Duy nhất theo ID nào, ở phạm vi nào? |
| Tra hồ sơ bằng ID | Map `ID → Record` | Khi trùng ID thì lỗi hay cập nhật? |
| Giữ thứ tự bài học có thể trùng mã | List | Trùng có hợp lệ không? |
| Loại trùng nhưng giữ lần đầu | List + set, hoặc dict theo thứ tự chèn | Quan hệ bằng nhau đã rõ chưa? |
| Đếm số lần xuất hiện | Multiset/`Counter` hoặc map `key → count` | Mỗi lần xuất hiện có ý nghĩa không? |
| Gom nhiều giá trị theo một key | Map `key → list/set` | Có cần thứ tự và trùng ở danh sách con không? |
| Duyệt mọi khóa theo thứ tự tăng | Cấu trúc có thứ tự hoặc sắp xếp khóa khi xuất | Tần suất cập nhật so với đọc? |
| Tìm theo khoảng khóa | Chỉ mục/cây có thứ tự | Có cần bảo đảm độ trễ tệ nhất? |
| Bảo đảm cặp ID duy nhất giữa nhiều máy | Ràng buộc UNIQUE/PK ở hệ lưu trữ | Giao dịch và retry xử lý thế nào? |
| Xuất dữ liệu API có thứ tự | JSON array với thứ tự được đặc tả | Đang xếp theo cột nào, xử lý hòa thế nào? |

### Quy trình quyết định

```mermaid
flowchart TD
    A["Xác định ý nghĩa của một bản ghi"] --> B{"Có cần ghi nhận số lần lặp?"}
    B -- "Có" --> C["List / multiset / event log"]
    B -- "Không" --> D{"Cần tra cứu theo khóa?"}
    D -- "Không" --> E["Set cho tập thành viên"]
    D -- "Có" --> F["Map: khóa -> giá trị"]
    C --> G{"Có yêu cầu thứ tự?"}
    E --> G
    F --> G
    G -- "Có" --> H["Quy định thứ tự chèn / vị trí / sắp xếp"]
    G -- "Không" --> I["Không dựa vào thứ tự quan sát tình cờ"]
    H --> J["Ràng buộc lưu trữ, kiểm thử và xử lý đồng thời"]
    I --> J
```

Sơ đồ chỉ là **khung quyết định**: trong thực tế một hệ thống có thể sử dụng **nhiều cấu trúc đồng thời** cho những góc nhìn khác nhau, chẳng hạn cơ sở dữ liệu làm nguồn sự thật, map làm chỉ mục bộ nhớ, set để kiểm tra thành viên, list để tạo phản hồi có thứ tự.

## 17. Bài tập thực hành có đáp án gợi ý

### Bài 1 — Phân biệt list và set

Cho `values=[4,2,4,3,2]`. Hãy viết tập các giá trị phân biệt và danh sách loại trùng giữ thứ tự xuất hiện đầu tiên. Hai kết quả có giống nhau về hợp đồng không?

**Đáp án:** tập phân biệt là `{2,3,4}`; danh sách giữ lần đầu là `[4,2,3]`. Về thành viên chúng tương đương, nhưng **danh sách có thứ tự**, còn tập hợp không có hợp đồng thứ tự.

### Bài 2 — Khóa duy nhất, giá trị lặp

Ánh xạ `{101:"Lan",102:"Minh",103:"Lan"}` có bao nhiêu khóa và bao nhiêu giá trị phân biệt? Nó có vi phạm nguyên tắc map không?

**Đáp án:** 3 khóa; 2 giá trị phân biệt. Không vi phạm vì map chỉ yêu cầu **khóa duy nhất**, không yêu cầu giá trị duy nhất.

### Bài 3 — Thao tác tập hợp

Với `required={1,2,3,4}` và `done={1,3,5}`, hãy tính các bài còn thiếu, các bài đã hoàn thành nhưng không yêu cầu, và xác định đã hoàn tất mọi bài bắt buộc chưa.

**Đáp án:** thiếu `{2,4}`, ngoài yêu cầu `{5}`; `required <= done` là `False`.

### Bài 4 — Map và None

Cho `profiles={101:None,102:"Tôi yêu thuật toán"}`. Viết một điều kiện phân biệt `101` với `999` dù `profiles.get(...)` của cả hai đều trả `None`.

**Đáp án:** dùng `101 in profiles` (đúng), `999 in profiles` (sai), hoặc `get` với một sentinel riêng.

### Bài 5 — Ghi đè dữ liệu trùng

Danh sách nhập có `Course(7,"A")` rồi `Course(7,"B")`. Nếu dùng `catalog[course.id]=course` trong vòng lặp, bản ghi cuối là gì? Nếu hợp đồng yêu cầu mỗi ID chỉ xuất hiện một lần, phải thay đổi điều gì?

**Đáp án:** ID 7 nhận bản ghi `"B"`; mã không tạo hai khóa. Nếu **cấm bản ghi đầu vào trùng**, cần kiểm tra `if course.id in catalog: raise ...` trước khi gán.

### Bài 6 — Hash và equality

Vì sao không thể dùng trực tiếp `[101,7]` làm phần tử `set` trong Python? Hai khóa khác nhau có cùng hash có nhất thiết là một khóa không?

**Đáp án:** list là kiểu không hashable. Hai giá trị khác nhau **có thể va chạm hash**; cấu trúc vẫn dùng phép bằng nhau để phân biệt. Với cặp ID nguyên ổn định, tuple `(101,7)` là một lựa chọn phù hợp.

### Bài 7 — Thứ tự chèn và thứ tự sắp xếp

Cho:

```python
d = {30: "c", 10: "a", 20: "b"}
d[10] = "A"
```

Hãy dự đoán `list(d)` và `sorted(d)` trong Python 3.7+.

**Đáp án:** `list(d)` là `[30,10,20]`; `sorted(d)` là `[10,20,30]`. Cập nhật giá trị ở khóa 10 không tự chuyển khóa đó tới cuối.

### Bài 8 — N:M và tính duy nhất

Đầu vào có các cặp `(101,7),(101,7),(101,8),(102,7)`. Nếu mô hình chỉ cần biết **tập học viên thuộc từng khóa**, hãy xây map `course_id → set(learner_id)`. Nếu cần giữ **mọi lượt đăng ký**, kết quả set có còn đủ không?

**Đáp án:** `{7:{101,102},8:{101}}`. Set không lưu số lần xuất hiện của `(101,7)` nên không đủ nếu hai lần xuất hiện là hai sự kiện hợp lệ khác nhau.

### Bài 9 — Đếm đúng trong SQL

Bảng `enrollment` có ba hàng với `course_id` lần lượt là `7,7,8`. `SELECT course_id FROM enrollment` trả bao nhiêu hàng; `SELECT DISTINCT course_id FROM enrollment` trả bao nhiêu mã? Làm sao yêu cầu thứ tự tăng dần?

**Đáp án:** truy vấn đầu trả 3 hàng, truy vấn `DISTINCT` trả 2 mã phân biệt. Thêm `ORDER BY course_id` để có thứ tự tăng dần được đặc tả.

### Bài 10 — Xác thực đồng thời

Hai yêu cầu cùng kiểm tra một cặp `(learner_id, course_id)` chưa có rồi cùng chèn bản ghi. Vì sao một set trong mỗi tiến trình không đủ? Cần ràng buộc nào ở cơ sở dữ liệu?

**Đáp án:** các bản sao set không đồng bộ và việc kiểm tra–chèn không tự nguyên tử giữa các tiến trình. Cần ràng buộc duy nhất như `PRIMARY KEY (learner_id, course_id)` nếu nghiệp vụ cấm cặp trùng; ứng dụng xử lý kết quả xung đột phù hợp.

### Bài 11 — Tính độ phức tạp

So sánh cách tìm một ID trong list dài `n` với việc kiểm tra thành viên trong hash set. Điều kiện nào cần nêu khi phát biểu `O(1)` cho set?

**Đáp án:** list thường tìm tuyến tính `O(n)`, còn hash set có tra cứu **`O(1)` trung bình/kỳ vọng** theo giả định hash và phép so sánh phù hợp. Không nên tuyên bố mọi trường hợp xấu đều `O(1)`.

### Bài 12 — Chuẩn hóa khóa

Một hệ thống quy định mã khóa học **không phân biệt chữ hoa/chữ thường** và bỏ khoảng trắng hai đầu. Hai đầu vào `" CS101 "` và `"cs101"` phải được xử lý thành mấy khóa? Nếu hệ thống khác quy định ID phân biệt hoa/thường, ta có thể áp dụng cùng cách xử lý không?

**Đáp án:** theo hợp đồng đầu tiên, cả hai chuẩn hóa về một mã `"cs101"`, nên có **một khóa**. Không tự áp dụng cho hệ thống thứ hai vì có thể làm hai ID hợp lệ bị gộp nhầm.

## 18. Bảng kiểm trước khi dùng set hoặc map trong hệ thống

1. **Đơn vị duy nhất:** phần tử, khóa, cặp ID hay sự kiện được xem là trùng khi nào?
2. **Quan hệ bằng nhau:** đã xác định kiểu khóa, chuẩn hóa Unicode, chữ hoa/thường và khoảng trắng phù hợp chưa?
3. **Kiểu cấu trúc:** cần list, set, multiset, map hay phối hợp nhiều kiểu?
4. **Khóa và giá trị:** có nhớ rằng **khóa map duy nhất nhưng giá trị có thể trùng** không?
5. **Chính sách trùng:** gặp dữ liệu đầu vào cùng khóa thì reject, replace, merge hay keep-first?
6. **Giá trị thiếu:** có phân biệt không có khóa với khóa đã có giá trị `None`/null/rỗng không?
7. **Thứ tự:** cần vị trí, thứ tự xuất hiện đầu tiên, thứ tự chèn hay thứ tự sắp xếp?
8. **Tương tác hệ thống:** JSON array/object, SQL `ORDER BY` và `DISTINCT` có tuân đúng hợp đồng khi truyền dữ liệu không?
9. **Dữ liệu đa trị:** `map → set` có làm mất tần suất, trạng thái, thời điểm hoặc lịch sử không?
10. **Hiệu năng:** có phân biệt hash `O(1)` trung bình với trường hợp xấu, thời gian sort và bộ nhớ dự trữ không?
11. **Bền vững và đồng thời:** ràng buộc `UNIQUE`/`PRIMARY KEY` có được áp dụng tại nguồn sự thật, không chỉ trong bộ nhớ không?
12. **Kiểm chứng:** đã thử đầu vào rỗng, dữ liệu lặp, khóa khác cùng giá trị, khóa thiếu, thứ tự không tăng và cập nhật cạnh tranh chưa?

**Ghi nhớ:** **tập hợp** trả lời «phần tử nào thuộc tập» và loại bản sao trùng theo quan hệ bằng nhau; **ánh xạ** trả lời «khóa này gắn với giá trị nào» và giữ **mỗi khóa tối đa một giá trị**, nhưng **không cấm các khóa khác nhau cùng giá trị**. **Tính duy nhất** và **thứ tự** là hai hợp đồng độc lập: cần nói rõ trùng theo tiêu chuẩn nào, giữ thứ tự chèn hay sắp xếp theo thuộc tính nào, rồi thực hiện nhất quán trong cấu trúc dữ liệu, thuật toán, JSON, SQL và các cập nhật đồng thời.
