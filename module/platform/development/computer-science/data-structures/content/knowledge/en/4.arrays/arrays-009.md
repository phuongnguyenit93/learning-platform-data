# Lát cắt, khung nhìn và quan hệ với mảng gốc

Khi cần xử lý một đoạn trong mảng, ta thường viết thao tác **lát cắt** (*slice*): chọn các phần tử từ một vị trí đến vị trí khác. Nhưng biểu thức lấy lát cắt có thể tạo **mảng mới chứa các phần tử được sao chép** hoặc **khung nhìn (*view*) cùng sử dụng vùng lưu trữ của mảng gốc**. Hai kết quả có thể cho cùng giá trị khi đọc, song hành vi khi ghi, sử dụng bộ nhớ và vòng đời dữ liệu rất khác nhau.

Bài học thuộc chương **Mảng** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, tập trung vào cách biểu diễn dữ liệu, bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ. Nắm rõ copy và view sẽ giúp tránh lỗi cập nhật ngoài ý muốn, chọn cách xử lý đoạn dữ liệu hiệu quả và hiểu quan hệ giữa mảng với các cấu trúc như stack, queue hoặc các bộ đệm dùng để cài đặt thuật toán.

## 1. Ba khái niệm nền tảng

- **Mảng gốc (*source/original array*)**: đối tượng hoặc vùng lưu trữ chứa các phần tử ban đầu.
- **Lát cắt (*slice*)**: tập con có thứ tự của các phần tử được chọn theo khoảng vị trí, đôi khi có thêm bước nhảy (*step*). Từ “slice” có thể chỉ **thao tác chọn** hoặc **kết quả**, nên chưa cho biết dữ liệu có được sao chép hay không.
- **Khung nhìn (*view*)**: đối tượng mô tả một vùng hoặc một cách truy cập dữ liệu đã tồn tại, thường chia sẻ **bộ nhớ nền (*backing storage*)** với mảng gốc, thay vì cấp phát bản sao toàn bộ các phần tử.

Hình dung một mảng có năm phần tử:

~~~text
Mảng gốc A:
chỉ mục       0      1      2      3      4
           ┌──────┬──────┬──────┬──────┬──────┐
A          │  10  │  20  │  30  │  40  │  50  │
           └──────┴──────┴──────┴──────┴──────┘

Chọn đoạn A[1:4] = [20, 30, 40]

Kết quả là bản sao:            Kết quả là khung nhìn:
┌──────┬──────┬──────┐          ┌────────────────────┐
│  20  │  30  │  40  │          │ base=A, offset=1   │
└──────┴──────┴──────┘          │ length=3, stride=1 │
      bộ nhớ riêng              └─────────┬──────────┘
                                        │
                               A[1], A[2], A[3]
~~~

**Điểm cốt lõi:** “có cùng các giá trị” không có nghĩa là “cùng đối tượng”, cũng không có nghĩa là “cùng vùng nhớ”. Muốn biết điều gì xảy ra sau khi sửa một phía, phải xem **ngữ nghĩa cụ thể của API và kiểu dữ liệu**.

## 2. Xác định phần tử nào thuộc lát cắt

Một quy ước phổ biến trong Python, JavaScript và nhiều API khác là khoảng **nửa mở**: bắt đầu tại **start**, kết thúc **trước stop**.

~~~text
Chỉ mục       0    1    2    3    4    5
Giá trị      [A,   B,   C,   D,   E,   F]
                  └──────────┘
                [1:4] = [B, C, D]
~~~

Với bước nhảy dương **step = 1**, đoạn **[start:stop]** gồm các vị trí:

\[
start,\ start+1,\ \ldots,\ stop-1
\]

nếu các chỉ số hợp lệ và **start < stop**. Số phần tử là **stop - start** trong trường hợp đó. Nếu có **step > 1**, ta chỉ chọn một số vị trí:

~~~python
a = [10, 20, 30, 40, 50, 60]

assert a[1:4] == [20, 30, 40]
assert a[0:6:2] == [10, 30, 50]
assert a[:3] == [10, 20, 30]
assert a[3:] == [40, 50, 60]
assert a[2:2] == []
assert a[::-1] == [60, 50, 40, 30, 20, 10]
~~~

Các ví dụ trên mô tả **cú pháp slice của Python**. Python hỗ trợ chỉ mục âm và bước nhảy âm, đồng thời chuẩn hóa những ranh giới vượt biên theo quy tắc của slice; **step = 0** gây lỗi. API ở ngôn ngữ khác có thể không hỗ trợ step, xử lý ranh giới vượt biên khác hoặc dùng khoảng đóng. Không chuyển nguyên giả định chỉ mục từ một API sang API khác.

Với slice có bước nhảy khác 1, số phần tử không còn đơn giản là **stop - start**. Chẳng hạn **a[0:6:2]** có ba phần tử tại các chỉ mục 0, 2, 4; **a[::-1]** đảo thứ tự đọc. Cần phân biệt **vị trí logic trong lát cắt** với **vị trí thực trong mảng gốc**.

## 3. Cơ chế thứ nhất: tạo bản sao (*copy*)

Khi thao tác slice trả về **một container mới**, container mới giữ chuỗi mục được chọn. Sửa **ô chứa phần tử** của bản sao thông thường không thay đổi ô tương ứng trong mảng gốc.

Ví dụ với **Python list**:

~~~python
original = [10, 20, 30, 40, 50]
segment = original[1:4]    # Python list slicing tạo list mới.

assert segment == [20, 30, 40]
assert segment is not original

segment[0] = 999
assert segment == [999, 30, 40]
assert original == [10, 20, 30, 40, 50]

original[2] = -1
assert original == [10, 20, -1, 40, 50]
assert segment == [999, 30, 40]
~~~

Với **k** phần tử được chọn, tạo bản sao bằng cách chép **k** phần tử/tham chiếu thường tốn **O(k) thời gian** và **O(k) bộ nhớ cho container mới**. Khi đã tạo xong, truy cập phần tử của bản sao bằng chỉ mục vẫn thường O(1).

**Không được suy ra rằng bản sao là bản sao sâu (*deep copy*)**. Với một danh sách các đối tượng thay đổi được, Python list slicing tạo **bản sao nông (*shallow copy*)**: danh sách mới được tạo, nhưng các phần tử là **tham chiếu tới cùng đối tượng bên trong**.

~~~python
rows = [
    {"id": 1, "tags": ["new"]},
    {"id": 2, "tags": ["sale"]},
]
selected = rows[:1]

assert selected is not rows
assert selected[0] is rows[0]  # Đối tượng dict bên trong được chia sẻ.

selected[0]["tags"].append("hot")
assert rows[0]["tags"] == ["new", "hot"]

selected[0] = {"id": 99, "tags": []}
assert rows[0]["id"] == 1     # Đổi một ô của list mới không đổi ô list gốc.
~~~

Đây là hai mức chia sẻ khác nhau:

1. **Chia sẻ bộ nhớ nền của container**: hai tên truy cập cùng các ô/vị trí lưu trữ.
2. **Chia sẻ đối tượng được tham chiếu**: hai container riêng vẫn có thể trỏ đến cùng một đối tượng con.

Muốn có một **ảnh chụp dữ liệu hoàn toàn độc lập** khi bên trong chứa đối tượng thay đổi được, phải xem xét bản sao sâu hoặc thiết kế dữ liệu bất biến. *Shallow copy* chỉ tách các vị trí của container ngoài.

## 4. Cơ chế thứ hai: khung nhìn (*view*) dùng chung bộ nhớ

Khung nhìn thường chỉ lưu một ít thông tin mô tả, chẳng hạn:

| Thành phần | Ý nghĩa |
| --- | --- |
| **base / buffer** | Nơi dữ liệu thực được lưu. |
| **offset** | Vị trí phần tử đầu của view trong bộ nhớ nền. |
| **length / shape** | Số phần tử hoặc kích thước từng chiều được view biểu diễn. |
| **stride / step** | Khoảng dịch giữa hai phần tử liên tiếp theo thứ tự logic của view. |
| **dtype / itemsize** | Kiểu và kích thước một phần tử khi hệ thống dùng bộ đệm nhị phân. |
| **read-only flag** | View có được phép ghi vào vùng dữ liệu đang nhìn hay không. |

Trong mô hình mảng một chiều với stride tính bằng **số phần tử**, vị trí logic **i** của view tương ứng với:

\[
\text{index}_{\text{base}}(i)=offset+i\cdot stride,\quad 0\le i<length.
\]

Ở các API dùng **byte stride**, địa chỉ được tính bằng:

\[
\text{address}(i)=\text{baseAddress}+\text{byteOffset}+i\cdot\text{byteStride}.
\]

Hai công thức là mô hình khái quát: cần chú ý stride đang đo bằng **phần tử hay byte**. Với mảng nhiều chiều, công thức tổng quát trở thành tổng các thành phần chỉ mục và stride theo từng chiều.

~~~text
base:        [10][20][30][40][50][60]
index:        0   1   2   3   4   5

view: offset=1, length=3, stride=2
logic i:      0       1       2
              │       │       │
              ▼       ▼       ▼
base index:   1       3       5
value:       20      40      60
~~~

Vì không cần sao chép tất cả các phần tử, việc tạo view từ một đoạn mảng thường là **O(1) thời gian** và **O(1) bộ nhớ metadata** đối với mô hình có số chiều cố định. Đọc một phần tử theo chỉ mục của view thường O(1) nhờ phép tính địa chỉ. Tuy vậy, **duyệt toàn bộ k phần tử vẫn cần O(k)**; bước nhảy lớn có thể làm giảm hiệu quả cache so với đoạn liên tục.

### Ví dụ view trên bộ đệm bằng Python memoryview

**memoryview** có thể tạo view trên đối tượng hỗ trợ giao thức buffer như **bytearray**:

~~~python
buffer = bytearray([10, 20, 30, 40, 50])
view = memoryview(buffer)[1:4]

assert list(view) == [20, 30, 40]
view[0] = 99
assert list(buffer) == [10, 99, 30, 40, 50]

buffer[2] = 77
assert list(view) == [99, 77, 40]

independent = bytes(view)  # Tạo bản sao bất biến của nội dung hiện tại.
buffer[1] = 11
assert independent == bytes([99, 77, 40])
assert list(view) == [11, 77, 40]
~~~

Ví dụ cho thấy hai chiều:

- **Ghi qua view** làm thay đổi phần tử tương ứng trong buffer gốc nếu buffer và view cho phép ghi.
- **Ghi qua buffer** cũng hiển thị qua view khi chúng cùng tham chiếu đến vùng dữ liệu đó.

Khung nhìn trên bộ đệm **không nhất thiết có thể thay đổi độ dài**. Với Python, **memoryview** không hỗ trợ thao tác thêm/xóa làm thay đổi kích thước view. Trong khi một memoryview còn xuất vùng đệm của **bytearray**, các thao tác cần thay đổi kích thước bytearray có thể gây **BufferError**. Những chi tiết này là quy tắc cụ thể của Python, không phải thuộc tính chung của mọi API view.

## 5. Khác nhau giữa bản sao và view khi sửa dữ liệu

Giả sử ban đầu **A = [5, 10, 15, 20]** và ta chọn đoạn chỉ mục 1 đến trước 3.

| Tình huống | Bản sao của A[1:3] | View của A[1:3] |
| --- | --- | --- |
| Đọc ngay sau khi tạo | [10, 15] | [10, 15] |
| Ghi phần tử đầu của kết quả thành 99 | A thường giữ [5, 10, 15, 20] | Nếu view ghi được, A thành [5, 99, 15, 20] |
| Sau khi A[2] thành 77 | Bản sao vẫn giữ giá trị cũ ở ô tương ứng | View thấy 77 ở phần tử thứ hai |
| Dung lượng tăng thêm để tạo kết quả dài k | O(k) cho container mới | Thường O(1) metadata |
| Quyền sở hữu dữ liệu | Container mới sở hữu vùng chứa của mình | Phụ thuộc vùng nhớ/đối tượng nguồn |
| Thời gian tạo | Thường O(k) | Thường O(1) |
| Thời gian duyệt k phần tử | O(k) | O(k), có thể khác hiệu quả cache |

Các dòng mô tả **cùng một mức ô dữ liệu**. Với bản sao nông chứa các tham chiếu đến đối tượng con, việc sửa **bên trong** đối tượng con vẫn có thể được quan sát từ cả hai phía.

**View không mặc nhiên ghi được:** có view chỉ đọc, view trên dữ liệu bất biến hoặc view có quy tắc kiểm tra quyền ghi riêng. Đồng thời, một số API dùng **copy-on-write**: ban đầu chia sẻ dữ liệu nhưng tự tạo bản sao khi ghi. Vì vậy “view” trong tài liệu của thư viện cụ thể cần được kiểm tra về quyền ghi, thời điểm sao chép và hành vi khi nguồn thay đổi.

## 6. Cùng tên “slice”, ngữ nghĩa phụ thuộc kiểu dữ liệu và thư viện

Không nên học thuộc “slice luôn copy” hoặc “slice luôn view”. Một số API thông dụng:

| Ngôn ngữ/API | Biểu thức ví dụ | Kết quả |
| --- | --- | --- |
| Python **list** | **a[1:4]** | List mới, **bản sao nông** của các phần tử được chọn. |
| Python **tuple** | **t[1:4]** | Tuple biểu diễn đoạn được chọn; dữ liệu bất biến ở cấp tuple, không nên suy luận có thể ghi qua view. |
| Python **bytearray** | **b[1:4]** | Bytearray mới có các byte được sao chép. |
| Python **memoryview** | **memoryview(b)[1:4]** | View trên buffer chia sẻ dữ liệu, tùy khả năng ghi của nguồn. |
| **NumPy ndarray** | **a[1:4]** (basic slicing) | Thường trả view chia sẻ dữ liệu; **advanced indexing** thường tạo bản sao. |
| JavaScript **Array** | **a.slice(1, 4)** | Array mới chứa các giá trị/tham chiếu được sao chép nông. |
| JavaScript **TypedArray** | **a.subarray(1, 4)** | View mới trên cùng **ArrayBuffer**. |
| JavaScript **TypedArray** | **a.slice(1, 4)** | TypedArray mới chứa dữ liệu được sao chép. |
| Java **Arrays.copyOfRange** | **Arrays.copyOfRange(a, 1, 4)** | Mảng mới chứa đoạn sao chép. |
| C++ **std::span** | **std::span(a).subspan(1, 3)** | View mượn dữ liệu, không sở hữu vùng lưu trữ. |
| Rust **slice** | **&a[1..4]** | Tham chiếu lát cắt, mượn vùng dữ liệu và được kiểm soát bằng hệ thống borrow/lifetime. |

**Chú ý:** hai loại “bản sao” trong bảng có thể khác nhau ở mức phần tử. Mảng số nguyên thường sao chép giá trị; mảng chứa đối tượng có thể sao chép **tham chiếu**. Các API cũng khác nhau ở hành vi nếu **start/stop** vượt giới hạn.

### JavaScript: Array.slice so với TypedArray.subarray

~~~javascript
const list = [10, 20, 30, 40];
const copied = list.slice(1, 3);
copied[0] = 999;
console.assert(list[1] === 20); // Array.slice: bản sao nông.

const original = new Uint8Array([10, 20, 30, 40]);
const viewed = original.subarray(1, 3);
const detachedCopy = original.slice(1, 3);

viewed[0] = 77;
console.assert(original[1] === 77);
console.assert(detachedCopy[0] === 20);

original[2] = 88;
console.assert(viewed[1] === 88);
console.assert(detachedCopy[1] === 30);
~~~

Ở đây **subarray** và **slice** đều mô tả cùng khoảng chỉ mục, nhưng một bên chia sẻ **ArrayBuffer**, một bên cấp phát bộ đệm riêng. Khi làm việc với buffer có khả năng **detach/resize**, phải đọc thêm hợp đồng của từng kiểu view vì tình trạng bộ đệm nguồn có thể ảnh hưởng tính hợp lệ hoặc độ dài view.

### NumPy: basic slicing, advanced indexing và stride

Trong thư viện NumPy, cú pháp trông rất giống Python list nhưng cách chia sẻ bộ nhớ khác:

~~~python
# Cần cài NumPy để chạy ví dụ này.
import numpy as np

a = np.array([10, 20, 30, 40, 50, 60])
view = a[1:6:2]       # Basic slicing: view gồm a[1], a[3], a[5].
copy = a[[1, 3, 5]]   # Advanced indexing: tạo bản sao.

assert np.shares_memory(a, view)
assert not np.shares_memory(a, copy)

view[1] = 999
assert a[3] == 999
assert copy[1] == 40

isolated = a[1:4].copy()
assert not np.shares_memory(a, isolated)
~~~

Một view NumPy có thể **không liên tục trong bộ nhớ**, chẳng hạn khi dùng bước nhảy 2, đảo chiều hoặc lấy một cột từ ma trận lưu theo hàng. Truy cập từng phần tử vẫn thực hiện được nhờ stride; tuy nhiên thuật toán cần vùng liên tục đôi khi phải tạo bản sao. Cách kiểm tra thực tế nên dùng **np.shares_memory** hoặc cơ chế tương ứng; thuộc tính **.base** không nhất thiết trỏ trực tiếp tới biến mảng gốc ban đầu vì có thể tồn tại chuỗi nhiều view.

## 7. Slice assignment khác slice expression

Trong Python, điều quan trọng là phân biệt **lấy lát cắt rồi ghi vào bản sao** với **gán trực tiếp vào lát cắt ở vế trái**.

~~~python
a = [10, 20, 30, 40]

part = a[1:3]        # Tạo list mới: [20, 30].
part[0] = 99
assert a == [10, 20, 30, 40]

a[1:3] = [70, 80]    # Thay trực tiếp đoạn trong a.
assert a == [10, 70, 80, 40]

a[1:3] = [5]         # Slice assignment có thể đổi độ dài list.
assert a == [10, 5, 40]
~~~

Biểu thức **a[1:3]** ở vế phải của phép gán tạo **list mới**; cú pháp **a[1:3] = ...** ở vế trái yêu cầu **cập nhật chính list a**. Không thể dùng kết luận “list slicing tạo bản sao” để suy ra việc gán lát cắt ở vế trái không sửa mảng gốc.

Với lát cắt có bước nhảy khác 1, Python yêu cầu số phần tử gán vào **bằng đúng** số vị trí được chọn:

~~~python
a = [0, 1, 2, 3, 4, 5]
a[::2] = [10, 20, 30]
assert a == [10, 1, 20, 3, 30, 5]

# a[::2] = [100, 200] -> ValueError: số phần tử không khớp.
~~~

Phép gán đoạn có thể làm dịch chuyển phần tử phía sau và thay đổi kích thước list, nên thường phải xét chi phí **O(n + k)** theo độ dài list và số mục thêm/thay; kết quả chi tiết phụ thuộc trường hợp và cài đặt. Với một view cố định độ dài như **memoryview**, không thể dùng kiểu gán này để tùy ý làm dài/ngắn buffer.

## 8. Lát cắt nhiều chiều và tính liên tục bộ nhớ

Mảng hai chiều có thể được biểu diễn theo **hàng liên tục** hoặc **cột liên tục** trong bộ nhớ. Với mảng lưu theo hàng (*row-major*), phần tử tiếp theo trên **cùng hàng** thường sát nhau hơn phần tử tiếp theo trên **cùng cột**.

~~~text
Ma trận 3 × 4:
             c0  c1  c2  c3
        r0  [ 1,  2,  3,  4 ]
        r1  [ 5,  6,  7,  8 ]
        r2  [ 9, 10, 11, 12 ]

Lưu row-major dạng phẳng:
[1][2][3][4][5][6][7][8][9][10][11][12]

Lấy cột c1: [2, 6, 10]
  Các giá trị cách nhau 4 phần tử trong vùng lưu trữ.
~~~

Một view của cột có thể giữ **offset** đến phần tử đầu và **stride = độ dài hàng**. Không cần sao chép dữ liệu chỉ để biểu diễn cột, nhưng việc duyệt cột có thể chạm nhiều dòng cache hơn việc duyệt một hàng liên tục.

Ví dụ NumPy:

~~~python
import numpy as np

matrix = np.arange(12).reshape(3, 4)
column = matrix[:, 1]          # View chứa [1, 5, 9].

assert column.tolist() == [1, 5, 9]
assert np.shares_memory(matrix, column)

column[0] = -1
assert matrix[0, 1] == -1

continuous = column.copy()    # Bản sao để xử lý riêng.
continuous[0] = 777
assert matrix[0, 1] == -1
~~~

Trong một ndarray, địa chỉ phần tử hai chiều thường được tính theo:

\[
\text{address}(i,j)=\text{baseAddress}+\text{offset}+i\cdot s_0+j\cdot s_1,
\]

với **s₀**, **s₁** là stride theo **byte**. Một phép **chuyển vị (transpose)** thường có thể tạo view bằng cách hoán đổi shape và strides, nhưng không phải mọi phép biến đổi kích thước đều đảm bảo không sao chép. Việc **reshape** có thể tạo view hoặc copy tùy bố cục dữ liệu và điều kiện của API.

Khi chọn giữa view và bản sao, cân nhắc hai chi phí: **thời gian sao chép ngay lúc tạo** và **chi phí truy cập nhiều lần sau đó**. Sao chép một lần sang vùng liên tục đôi khi có lợi nếu thuật toán duyệt lại rất nhiều lần trên đoạn không liên tục; với một lượt đọc ngắn, view thường tiết kiệm công hơn.

## 9. Vòng đời mảng gốc, aliasing và tính hợp lệ của view

**Aliasing** xảy ra khi nhiều tên/đối tượng truy cập cùng một vùng dữ liệu. Đây là thuộc tính mạnh của view nhưng cũng là nguồn lỗi:

~~~text
               ┌──────────────┐
 view_1 ───────►│              │
               │  BUFFER GỐC  │
 view_2 ───────►│              │
               └──────────────┘

Thay đổi qua view_1 có thể làm view_2 quan sát được dữ liệu mới.
~~~

Khi dùng view, cần trả lời rõ:

- **Ai sở hữu vùng nhớ?** View chỉ mượn bộ nhớ hay giữ tham chiếu mạnh để nguồn không bị thu hồi?
- **Mảng gốc có thể đổi kích thước không?** Thêm phần tử làm cấp phát lại có khiến view trỏ vào vùng đã cũ?
- **View có thể sửa dữ liệu không?** Nếu có, những thành phần nào khác sẽ quan sát sự thay đổi?
- **Có nhiều luồng cùng đọc/ghi không?** View không tự đảm bảo đồng bộ hóa hoặc tránh *data race*.
- **Có cần lưu kết quả lâu dài không?** Nếu dữ liệu gốc sẽ bị tái sử dụng hoặc bị giải phóng, bản sao có thể là lựa chọn an toàn hơn.

### Ví dụ về vòng đời trong C++ và Rust

**std::span** trong C++ là khung nhìn không sở hữu. Ví dụ sau hợp lệ khi vector không thay đổi dung lượng trong khoảng đang sử dụng span:

~~~cpp
#include <span>
#include <vector>

std::vector<int> values{10, 20, 30, 40};
std::span<int> view(values.data() + 1, 2);

view[0] = 99;          // values[1] trở thành 99.
// Không gọi thao tác có thể làm vector cấp phát lại
// trong khi vẫn truy cập view cũ.
~~~

Nếu **std::vector** phải **cấp phát lại** sau thao tác như **push_back**, con trỏ/span trỏ vào vùng lưu trữ cũ bị vô hiệu; tiếp tục truy cập qua nó là hành vi không hợp lệ. Nếu vector chỉ bị gán các giá trị mới mà vùng lưu trữ và vị trí tương ứng còn hợp lệ, span vẫn nhìn thấy giá trị mới. **std::span** không quản lý vòng đời bộ nhớ thay cho người dùng.

Trong Rust, một **slice** như **&a[1..3]** mượn dữ liệu, còn trình biên dịch kiểm soát quy tắc mượn và vòng đời trong mã Rust an toàn; các thao tác thay đổi kích thước container có thể bị cấm khi còn một phép mượn không tương thích. Điều này giúp ngăn một lớp lỗi con trỏ treo ngay ở thời điểm biên dịch, nhưng vẫn cần hiểu quy tắc sở hữu và những trường hợp dùng mã unsafe/FFI.

Python **memoryview** thường giữ nguồn buffer theo cơ chế giao thức buffer, đồng thời đối tượng cung cấp buffer có thể bị hạn chế thay đổi kích thước. Các cơ chế khác nhau này cùng nhằm xử lý câu hỏi **view còn hợp lệ khi dữ liệu nguồn thay đổi hay không**.

### View nhỏ có thể giữ bộ đệm lớn tồn tại

Giả sử một bộ đệm lớn chứa hàng triệu byte, nhưng hệ thống chỉ cần giữ lại đoạn 16 byte. Nếu lưu một view tham chiếu về buffer, **toàn bộ vùng bộ nhớ nguồn có thể tiếp tục được giữ sống** dù chỉ dùng 16 byte. Sao chép 16 byte sang một vùng nhỏ riêng đôi khi **tiết kiệm bộ nhớ dài hạn** hơn giữ một view.

Đây là một đánh đổi không hiển hiện nếu chỉ nhìn O(1) bộ nhớ phụ của view: **metadata nhỏ** không đồng nghĩa **tổng bộ nhớ đang bị giữ sống nhỏ**.

## 10. Lát cắt chồng lấn và thao tác cập nhật

Hai view có thể trỏ đến các đoạn **chồng lấn** của cùng mảng gốc:

~~~text
A       [ 0 ][ 1 ][ 2 ][ 3 ][ 4 ][ 5 ]
view X       [ 1 ][ 2 ][ 3 ]
view Y             [ 2 ][ 3 ][ 4 ]
                         ↑
                X và Y cùng nhìn vị trí 2, 3
~~~

Ghi vào phần giao nhau qua view X có thể đổi những gì view Y đọc được. Lỗi tinh vi xuất hiện nếu thuật toán **vừa đọc vùng nguồn, vừa ghi vùng đích chồng lấn** mà giả định dữ liệu nguồn không thay đổi.

Ví dụ, ý định “dịch phải một đoạn một vị trí”:

~~~text
Ban đầu:  [1, 2, 3, 4, 5]
Mục tiêu: [1, 1, 2, 3, 5]

Nếu đi từ trái qua phải và ghi đè trực tiếp:
  A[2] = A[1]
  A[3] = A[2]   <- A[2] đã bị thay!
  kết quả có thể sai.

Phải chọn thứ tự ghi phù hợp (từ phải qua trái),
hoặc dùng vùng tạm / API có ngữ nghĩa xử lý overlap rõ ràng.
~~~

Trường hợp này liên quan đến **copying semantics**: các API như **memmove** trong C có ngữ nghĩa xử lý vùng nguồn/đích chồng lấn; **memcpy** yêu cầu vùng không chồng lấn theo hợp đồng của nó. Tương tự, NumPy hoặc các thư viện khác có thể tạo vùng tạm cho một số biểu thức gán, nhưng không nên suy ra mọi phép toán với view đều tự bảo vệ khỏi hiệu ứng chồng lấn.

Trong Python list, thao tác **a[1:4] = a[0:3]** có vế phải tạo list mới trước khi thay đoạn, vì vậy có ảnh chụp tạm của ba ô ở cấp container:

~~~python
a = [1, 2, 3, 4, 5]
a[1:4] = a[0:3]
assert a == [1, 1, 2, 3, 5]
~~~

Khi chuyển thuật toán sang view chia sẻ vùng nhớ, phải kiểm tra lại thứ tự cập nhật và hợp đồng xử lý chồng lấn.

## 11. Đánh giá độ phức tạp: chi phí tạo và chi phí sử dụng

Giả sử mảng gốc có **n** phần tử, đoạn được chọn có **k** phần tử và view có số chiều cố định.

| Thao tác | Tạo bản sao đoạn k phần tử | Tạo view đoạn k phần tử |
| --- | --- | --- |
| **Khởi tạo kết quả** | O(k) thời gian | Thường O(1) thời gian |
| **Bộ nhớ tăng thêm lúc tạo** | O(k) cho phần tử/tham chiếu được sao chép | Thường O(1) metadata |
| **Đọc một phần tử theo chỉ mục hợp lệ** | O(1) | Thường O(1) nếu biểu diễn bằng offset/stride |
| **Ghi một phần tử** | O(1) vào bản sao, nếu ghi được | Thường O(1) vào vùng chung, nếu ghi được |
| **Duyệt tất cả k phần tử** | O(k) | O(k) |
| **Tách hẳn dữ liệu khỏi nguồn** | Container đã tách ở mức ô lưu trữ, nhưng có thể còn chia sẻ đối tượng con | Cần tạo bản sao thực sự để tách vùng dữ liệu |
| **Truy cập theo stride lớn** | Có thể liên tục sau khi sao chép | Có thể kém cục bộ cache dù Big-O không đổi |

**Giả định quan trọng:** bảng mô tả các API slice/view thông dụng. Không phải view bất kỳ nào cũng có truy cập O(1): một khung nhìn được định nghĩa bằng thuật toán lọc/biến đổi tùy ý có thể có chi phí khác. Việc sao chép phần tử phức tạp cũng có thể đắt hơn một thao tác gán cố định. Khi phân tích, cần nêu rõ kiểu dữ liệu và mô hình chi phí.

### Ví dụ quyết định theo số lượt dùng

Giả sử cần lấy một cột gồm **k = 100.000** số từ ma trận và xử lý:

- **Một lần duyệt**: view tránh một lần sao chép O(k); có thể thích hợp nếu truy cập đủ nhanh.
- **Một nghìn lần duyệt**: nếu cột cách nhau nhiều byte, bản sao liên tục có thể cải thiện tính cục bộ của nhiều lần duyệt, đủ để bù chi phí sao chép ban đầu.
- **Cần sửa cột của ma trận gốc**: view ghi được phù hợp với ý định; bản sao đòi hỏi bước ghi ngược lại.
- **Cần giữ kết quả sau khi giải phóng/đổi buffer nguồn**: bản sao độc lập giúp quản lý vòng đời dễ hơn.

Không thể kết luận phương án nào nhanh hơn chỉ dựa vào Big-O: cả một nghìn lượt duyệt đều là O(1000k), trong khi hằng số phụ thuộc stride, cache, kích thước kiểu dữ liệu và cách thư viện tối ưu. **Đo với tải thật** là bước tiếp theo sau phân tích.

## 12. Ứng dụng thực tế trong thuật toán và cấu trúc dữ liệu

### 12.1. Chia để trị trên mảng

Trong một thuật toán xử lý đoạn, có thể đệ quy trên nửa trái và nửa phải. Nếu ở mỗi tầng lại **sao chép** lát cắt, tổng thời gian và số lần cấp phát có thể cao hơn cách chỉ **truyền cặp chỉ mục (lo, hi)**.

Ví dụ hàm tìm tổng theo chia để trị bằng khoảng nửa mở:

~~~python
def sum_range(a, lo, hi):
    """Tính tổng a[lo:hi] mà không tạo list con."""
    if hi <= lo:
        return 0
    if hi - lo == 1:
        return a[lo]
    mid = lo + (hi - lo) // 2
    return sum_range(a, lo, mid) + sum_range(a, mid, hi)


data = [1, 2, 3, 4, 5, 6]
assert sum_range(data, 0, len(data)) == 21
assert sum_range(data, 1, 4) == 9
~~~

Mỗi nút đệ quy truyền **hai chỉ số**, nên không phải cấp phát mảng chứa đoạn dữ liệu. Ví dụ trên không phải cách tính tổng nhanh hơn **sum(a)** trong Python; nó chỉ minh họa ý nghĩa của việc biểu diễn **đoạn bằng ranh giới**, hữu ích ở một số thuật toán chia để trị, tìm kiếm nhị phân hoặc thao tác trên buffer.

### 12.2. Cửa sổ trượt (*sliding window*)

Nếu tính tổng mọi cửa sổ dài **k** của mảng dài **n** bằng cách liên tục tạo **a[i:i+k]**, mỗi cửa sổ có thể phát sinh O(k) sao chép, dẫn đến O(nk) công việc cho các cửa sổ (và tổng số phần tử được cấp phát theo các lần tạo).

Nếu chỉ cần **tổng**, giữ một tổng chạy:

~~~python
def window_sums(a, k):
    if not (1 <= k <= len(a)):
        raise ValueError("k phải nằm trong [1, len(a)]")

    current = sum(a[:k])
    result = [current]
    for right in range(k, len(a)):
        current += a[right] - a[right - k]
        result.append(current)
    return result

assert window_sums([1, 2, 3, 4, 5], 3) == [6, 9, 12]
~~~

Hàm trên vẫn tạo một **lát cắt đầu tiên a[:k]** có O(k) phần tử để tính tổng. Có thể tránh bản sao đầu bằng **sum(a[i] for i in range(k))** hoặc **sum** trên một iterator phù hợp, nếu cần tối ưu cấp phát. Khi đã có tổng ban đầu, mỗi cửa sổ kế tiếp cập nhật O(1); tổng thời gian O(n), bộ nhớ cho kết quả O(n - k + 1).

Nếu thuật toán thực sự cần truy cập đủ **k phần tử của mỗi cửa sổ**, một view hoặc cặp chỉ mục có thể tránh cấp phát bản sao lặp lại, nhưng không xóa được chi phí xử lý các phần tử.

### 12.3. Phân tích gói tin, ảnh và dữ liệu nhị phân

Một hệ thống đọc gói tin có thể dùng **memoryview** để trích phần header và payload trong buffer; bộ giải mã ảnh có thể dùng view của một vùng pixel để xử lý không sao chép. Những bài toán này hưởng lợi khi chuyển nhiều đoạn dữ liệu lớn qua các tầng xử lý.

Tuy nhiên, nếu bộ đệm nguồn sẽ được **tái sử dụng để nhận gói mới** sau khi hàm trả về, giữ một view lâu dài có thể khiến kết quả bị thay đổi ngoài ý muốn (khi hệ thống cho phép tái sử dụng). Khi cần lưu kết quả bền vững, hãy tạo bản sao ở ranh giới thích hợp.

### 12.4. Stack, queue và mảng vòng

Stack cài bằng mảng có thể biểu diễn phần tử đang dùng bằng **[0, size)**, còn queue vòng có thể có dữ liệu trải qua **cuối và đầu buffer**. Với queue vòng, đoạn logic liên tiếp chưa chắc là một lát cắt vật lý liên tiếp trong bộ nhớ:

~~~text
Buffer vật lý:   [C][D][ ][ ][A][B]
Chỉ mục:          0  1  2  3  4  5

Queue logic: A, B, C, D
              └── đầu ở 4, sau đó vòng về 0
~~~

Một view liên tục đơn giản chưa chắc biểu diễn được toàn bộ phần tử hợp lệ của queue trong trường hợp vòng qua cuối. Có thể xử lý thành **hai đoạn** hoặc dùng giao diện iterator che giấu sự phân mảnh logic. Bất biến của queue (head, size, capacity) quyết định cách ánh xạ vị trí logic sang chỉ mục vật lý.

## 13. Những nhầm lẫn cần tránh

| Phát biểu dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “Cắt mảng luôn tạo bản sao.” | Phụ thuộc kiểu và API: Python list slicing tạo list mới, NumPy basic slicing thường tạo view. |
| “Slice và view là một.” | Slice là thao tác/đoạn được chọn; view là một cách biểu diễn kết quả, có chia sẻ bộ nhớ. |
| “Bản sao không thể ảnh hưởng mảng gốc.” | Bản sao nông vẫn có thể chia sẻ đối tượng con; sửa đối tượng con có thể thấy từ cả hai phía. |
| “View luôn cho phép ghi.” | View có thể chỉ đọc hoặc chịu ràng buộc của nguồn. |
| “View O(1) nên mọi phép xử lý đều O(1).” | Thường chỉ việc **tạo view** O(1); duyệt k phần tử vẫn O(k). |
| “View nhỏ luôn tiết kiệm bộ nhớ nhất.” | View nhỏ có thể giữ sống một buffer gốc lớn; bản sao nhỏ đôi khi tiết kiệm hơn nếu lưu lâu dài. |
| “Hai view không chồng lấn nếu là hai đối tượng khác nhau.” | Chúng có thể cùng trỏ đến một vùng bộ nhớ; phải xét offset/stride/buffer nền. |
| “Lấy slice Python rồi sửa phần tử sẽ sửa list gốc.” | Với list, **part = a[1:3]** tạo list mới. Nhưng **a[1:3] = ...** gán trực tiếp vào list gốc. |
| “Thay đổi kích thước mảng gốc không ảnh hưởng view.” | Trong C++ có thể làm view mất hiệu lực; Python memoryview có thể hạn chế resize; tùy API. |
| “Đoạn chỉ mục liên tục nghĩa là dữ liệu vật lý liên tục.” | Trong view nhiều chiều, stride hoặc queue vòng có thể khiến dữ liệu không liên tục trong bộ nhớ. |

## 14. Quy trình lựa chọn copy hay view

Khi nhận yêu cầu “xử lý phần tử từ i đến j”, hãy quyết định theo trình tự:

1. **Chốt ngữ nghĩa đoạn:** khoảng nửa mở hay đóng? Có bước nhảy, chỉ mục âm, nhiều chiều không? Kiểm tra **0 ≤ i ≤ j ≤ n** khi dùng khoảng nửa mở không có bước nhảy trong API yêu cầu chỉ mục hợp lệ.
2. **Xác định API trả gì:** một container mới, view mượn bộ nhớ hay kết quả chia sẻ đối tượng con? Đọc hợp đồng kiểu dữ liệu thay vì suy từ tên **slice**.
3. **Xác định quyền thay đổi:** muốn cập nhật mảng gốc hay cần kết quả riêng? Nếu chỉ đọc, view chỉ đọc có thể phù hợp.
4. **Xác định vòng đời:** nguồn có thể bị cấp phát lại, tái sử dụng hay giải phóng trước khi xử lý xong không? View có giữ nguồn sống không?
5. **Ước lượng chi phí:** số phần tử **k**, số lần sử dụng, stride, tính liên tục và bộ nhớ bị giữ lại. So sánh chi phí copy ban đầu với lợi ích khi truy cập sau đó.
6. **Kiểm tra các trường hợp biên:** đoạn rỗng, đoạn một phần tử, chồng lấn, chỉ mục sát ranh giới, thay đổi nguồn và phần tử là đối tượng mutable.

### Ví dụ quyết định

Một chương trình nhận **bytearray** chứa dữ liệu, cần đọc 32 byte header và lưu 32 byte này trong lịch sử nhiều ngày:

- Trong lúc phân tích ngay trên bộ đệm gốc, **memoryview(buffer)[:32]** có thể tránh sao chép.
- Khi lưu lịch sử và buffer gốc sẽ được tái sử dụng, **bytes(view)** tạo bản sao bất biến, tránh giữ cả buffer và tránh thay đổi nội dung lịch sử.
- Nếu muốn chỉnh sửa chính bộ đệm gốc, dùng view ghi được và bảo đảm phép ghi nằm trong phạm vi hợp lệ.

Nhu cầu khác nhau trong từng giai đoạn có thể dẫn đến **dùng view trước, copy tại ranh giới lưu trữ**.

## 15. Câu hỏi tự kiểm tra

1. Với **a = [10, 20, 30, 40]**, sau **b = a[1:3]** rồi **b[0] = 99**, giá trị **a[1]** là bao nhiêu trong Python? Vì sao?
2. Với **a = [{"x": 1}]**, sau **b = a[:]** rồi **b[0]["x"] = 2**, có thể quan sát điều gì từ **a**? Điều này nói gì về bản sao nông?
3. Nếu một view có **offset = 2**, **length = 3**, **stride = 2**, thì ba vị trí logic của nó ứng với những chỉ mục nào trong buffer gốc?
4. Một đoạn có một triệu phần tử, cần truyền qua một hàm chỉ đọc một lần. Vì sao view có thể hợp lý hơn copy? Có rủi ro vòng đời nào?
5. Vì sao một view chứa 16 byte có thể khiến mức sử dụng bộ nhớ của ứng dụng lớn hơn việc sao chép 16 byte đó?
6. Vì sao cần kiểm tra vùng nguồn/đích chồng lấn khi dịch chuyển phần tử bằng view?
7. Trong Python, vì sao **a[1:3] = [7]** có thể thay đổi độ dài list, còn thay đổi một memoryview thường không thể?
8. Tại sao queue vòng đôi khi cần hai đoạn vật lý để biểu diễn một dãy phần tử logic liên tục?
9. Khi nào nên cân nhắc sao chép một cột không liên tục của ma trận sang vùng nhớ liên tục?

**Ghi nhớ:** lát cắt nói **chọn phần tử nào**, còn **copy hay view** quyết định **dữ liệu được sở hữu và chia sẻ thế nào**. Bản sao thường mất O(k) để tạo nhưng tách các ô lưu trữ; view thường tạo O(1) nhờ metadata nhưng có thể chia sẻ thay đổi, phụ thuộc vòng đời buffer và bố cục stride. Trong mỗi thuật toán, hãy kiểm tra **ngữ nghĩa API**, **bất biến của mảng gốc**, **khả năng aliasing** và **chi phí toàn bộ chuỗi thao tác**, thay vì chỉ nhìn vào cú pháp slice.
