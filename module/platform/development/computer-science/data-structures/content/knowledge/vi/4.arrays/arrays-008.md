# Mảng răng cưa và biểu diễn nhiều chiều không đều

## 1. Khi dữ liệu có nhiều chiều nhưng mỗi hàng không dài bằng nhau

Một **mảng răng cưa** (*jagged array* hoặc *ragged array*) là cấu trúc có nhiều hàng, trong đó **mỗi hàng có thể chứa số phần tử khác nhau**. Ta có thể hiểu đơn giản đó là một mảng ngoài chứa nhiều mảng con. Khác với ma trận chữ nhật, mảng răng cưa không yêu cầu mọi hàng có cùng số cột.

Ví dụ một lớp học có bốn nhóm, số học viên từng nhóm lần lượt là 3, 1, 4 và 0:

```text
Nhóm 0: [An, Bình, Chi]             (3 phần tử)
Nhóm 1: [Dung]                      (1 phần tử)
Nhóm 2: [Hà, Khôi, Lan, Minh]       (4 phần tử)
Nhóm 3: []                          (0 phần tử)
```

Không có lý do gì phải dành đủ bốn vị trí cho mọi nhóm nếu một nhóm chỉ có một học viên. Mảng răng cưa cho phép biểu diễn trực tiếp độ dài từng nhóm:

```python
groups = [
    ["An", "Bình", "Chi"],
    ["Dung"],
    ["Hà", "Khôi", "Lan", "Minh"],
    [],
]

print(len(groups))                 # 4 hàng
print([len(row) for row in groups]) # [3, 1, 4, 0]
print(groups[2][1])                # Khôi
```

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, nội dung về mảng răng cưa kết nối kiến thức mảng với danh sách liên kết, stack, queue, bảng băm, cây, heap và đặc biệt là **đồ thị**. Mục tiêu không chỉ là viết được chỉ số `a[i][j]`, mà còn phải hiểu **bất biến về độ dài mỗi hàng**, cách biểu diễn trong bộ nhớ và đánh đổi thời gian–bộ nhớ khi lựa chọn cấu trúc dữ liệu.

Sau bài học, bạn có thể:

1. Phân biệt mảng chữ nhật, mảng răng cưa và biểu diễn thưa.
2. Truy cập, duyệt và thay đổi các hàng có độ dài khác nhau mà không truy cập vượt phạm vi.
3. Ước lượng dung lượng lưu trữ và độ phức tạp cho những thao tác thường gặp.
4. Chuyển mảng răng cưa thành **mảng một chiều cộng bảng offset** khi cần bố trí dữ liệu liên tục.
5. Chọn biểu diễn phù hợp cho danh sách kề của đồ thị, dữ liệu hình tam giác và các nhóm phần tử có kích thước khác nhau.

## 2. Mô hình logic: hàng ngoài, hàng trong và chỉ số

Giả sử mảng răng cưa có `R` hàng. Gọi `L_i` là số phần tử của hàng `i` và:

\[
N=\sum_{i=0}^{R-1} L_i
\]

Trong đó `N` là **tổng số phần tử thực tế** trong mọi hàng. Một phần tử hợp lệ phải thỏa **đồng thời**:

\[
0\le i<R,\qquad 0\le j<L_i
\]

Hai chỉ số `i` và `j` lần lượt chọn **hàng** và **vị trí bên trong hàng đó**. Không tồn tại một giới hạn cột chung dùng được cho tất cả hàng, trừ khi chúng vô tình có độ dài bằng nhau.

Với `rows = [[4, 7], [], [8, 9, 10]]`:

```text
                Chỉ số cột
                0   1   2
Hàng 0         [4,  7]             L₀ = 2
Hàng 1         []                  L₁ = 0
Hàng 2         [8,  9, 10]         L₂ = 3

R = 3; N = 2 + 0 + 3 = 5
rows[0][1] = 7
rows[2][2] = 10
rows[1][0] không hợp lệ
```

Độ dài **từng hàng** là phần của đặc tả dữ liệu. Một hàng rỗng là hợp lệ khi ứng dụng cho phép nhóm không có phần tử; điều đó không giống với việc hàng bị thiếu hoặc có giá trị `None`.

### 2.1. Cấu trúc trong bộ nhớ

Trong các ngôn ngữ sử dụng mảng con như đối tượng riêng (ví dụ `list` lồng nhau ở Python, `int[][]` ở Java), mảng ngoài thường giữ các **tham chiếu** tới các hàng; các hàng có thể được cấp phát ở những vị trí khác nhau:

```text
Mảng ngoài
┌─────────┬─────────┬─────────┐
│ ref 0   │ ref 1   │ ref 2   │
└────┬────┴────┬────┴────┬────┘
     │         │         │
     ▼         ▼         ▼
   [4, 7]     []       [8, 9, 10]
```

Sơ đồ mô tả **liên kết logic**, không cam kết về địa chỉ hay kích thước byte. Một mảng hai chiều chữ nhật cũng có thể được cài bằng mảng các tham chiếu; vì thế cần phân biệt **hình dạng logic** với **cách cài đặt trên máy**.

Trong Python, `list` chứa tham chiếu tới đối tượng; nó không tự đóng gói các số nguyên thành một mảng số nguyên 64-bit liên tục. Nếu cần bố cục liên tục và kích cỡ phần tử cố định, hãy cân nhắc kiểu mảng chuyên dụng hoặc bộ đệm phẳng.

### 2.2. Bất biến cần duy trì

Một mảng răng cưa hợp lệ theo ví dụ Python dưới đây duy trì:

- Mảng ngoài có chính xác `R` hàng.
- Mỗi phần tử của mảng ngoài là một container hàng được chấp nhận, kể cả container rỗng.
- Chỉ số cột chỉ được dùng khi `0 <= j < len(rows[i])`.
- Nếu quy tắc ứng dụng yêu cầu **mỗi hàng độc lập**, hai vị trí hàng khác nhau không được vô tình trỏ đến cùng một list khả biến.
- Nếu có bảng offset hoặc metadata tổng số phần tử, chúng phải được cập nhật nhất quán mỗi khi độ dài hàng thay đổi.

Đây là những bất biến về **biểu diễn**. Ứng dụng còn có thể đặt thêm bất biến nghiệp vụ, chẳng hạn mỗi hàng được sắp xếp, các ID không trùng lặp hoặc hàng thứ `i` luôn chứa đúng `i + 1` phần tử.

## 3. Phân biệt ba cách tổ chức dữ liệu nhiều chiều

| Đặc điểm | Ma trận chữ nhật (*rectangular*) | Mảng răng cưa (*jagged*) | Biểu diễn thưa (*sparse*) |
| --- | --- | --- | --- |
| Số cột mỗi hàng | Bằng nhau theo đặc tả | Có thể khác nhau | Thường biểu diễn miền chỉ số logic lớn nhưng chỉ lưu ô có giá trị cần thiết |
| Dữ liệu lưu | Có thể dành ô cho toàn bộ `R × C` | Lưu phần tử thực tế của từng hàng | Chỉ lưu ô khác giá trị mặc định hoặc các mục được khai báo |
| Đặc điểm truy cập | Giới hạn cột thống nhất | Phải kiểm tra độ dài hàng tương ứng | Có thể cần tra chỉ số hoặc tìm trong mục lưu |
| Ví dụ | Ảnh có chiều rộng, cao cố định | Danh sách học viên của nhiều nhóm | Ma trận có rất nhiều ô bằng 0 |
| Chi phí nổi bật | Phần tử `R × C` nếu lưu đặc | Phần tử `N`, thông tin hàng | Giá trị cùng metadata xác định tọa độ ô |

**Mảng răng cưa không đồng nghĩa với ma trận thưa.** Ví dụ, một hàng dài 1.000 vị trí và có 999 số 0 vẫn có thể được lưu đầy đủ như một hàng của mảng răng cưa. Biểu diễn thưa có thể chỉ lưu phần tử khác 0 kèm chỉ số vị trí. Hai khái niệm có thể kết hợp trong những cấu trúc chuyên biệt, nhưng giải quyết hai vấn đề khác nhau.

Mảng răng cưa cũng **khác với list chứa các hàng được đệm bằng giá trị 0 hoặc `None`**. Dữ liệu đệm có thể bị nhầm với một giá trị hợp lệ; nếu dùng đệm, cần ghi rõ kích thước thật của từng hàng hoặc có một dấu hiệu phân biệt đáng tin cậy.

### Ví dụ: tiết kiệm bao nhiêu ô so với ma trận chữ nhật?

Cho bốn hàng có độ dài `[2, 5, 0, 3]`:

- Tổng phần tử thực: `N = 2 + 5 + 0 + 3 = 10`.
- Nếu đệm thành ma trận chữ nhật `4 × 5`, cần `20` vị trí.
- Có `20 - 10 = 10` vị trí đệm, bằng `50%` số ô của ma trận chữ nhật.

Mảng răng cưa có thể giảm số **ô dữ liệu**, nhưng còn chi phí mảng ngoài, header từng hàng và vùng nhớ dư nếu mỗi hàng là mảng động. Vì vậy không thể kết luận tổng byte trong RAM luôn thấp hơn từ phép đếm ô trên.

## 4. Truy cập và duyệt an toàn

### 4.1. Kiểm tra cả hai chiều

Trong Python, một chỉ số âm thường truy cập phần tử tính từ cuối list. Nếu đặc tả ứng dụng **chỉ chấp nhận chỉ số không âm**, cần kiểm tra rõ điều này thay vì dựa vào lỗi `IndexError`.

```python
rows = [[4, 7], [], [8, 9, 10]]

def at(rows, i, j):
    if not 0 <= i < len(rows):
        raise IndexError(f"Hàng {i} không tồn tại")
    if not 0 <= j < len(rows[i]):
        raise IndexError(f"Cột {j} không tồn tại trong hàng {i}")
    return rows[i][j]

print(at(rows, 0, 1))       # 7
print(at(rows, 2, 2))       # 10
# at(rows, 1, 0)          # IndexError: hàng 1 rỗng
```

Không nên dùng một biến `columns = len(rows[0])` để duyệt mọi hàng. Hàng đầu có thể ngắn nhất, dài nhất, rỗng hoặc thậm chí không tồn tại.

### 4.2. Duyệt theo độ dài từng hàng

```python
rows = [[4, 7], [], [8, 9, 10]]

total = 0
for i, row in enumerate(rows):
    for j, value in enumerate(row):
        print(f"rows[{i}][{j}] = {value}")
        total += value

print(total)                  # 38
```

Trong ví dụ, vòng lặp ngoài thăm `R` hàng và vòng lặp trong thăm `N` phần tử. Tổng độ phức tạp thời gian là:

\[
T=O(R+N)
\]

Nếu mỗi hàng không rỗng thì `N >= R` và có thể viết gọn thành `O(N)`; nhưng khi rất nhiều hàng rỗng, chi phí duyệt qua các hàng vẫn tồn tại, nên `O(R+N)` mô tả đầy đủ hơn.

### 4.3. Thống kê từng hàng và kiểm tra hình dạng

```python
def describe(rows):
    lengths = [len(row) for row in rows]
    return {
        "rows": len(rows),
        "lengths": lengths,
        "elements": sum(lengths),
        "max_length": max(lengths, default=0),
        "rectangular": len(set(lengths)) <= 1,
    }

print(describe([[1, 2], [], [3]]))
# {'rows': 3, 'lengths': [2, 0, 1],
#  'elements': 3, 'max_length': 2, 'rectangular': False}
```

Ở đây `rectangular` chỉ nói **các hàng có cùng độ dài**. Trường hợp không có hàng được coi là thỏa điều kiện đồng độ dài theo quy ước của hàm, không hàm ý tồn tại một ma trận có kích cỡ cột xác định.

## 5. Tạo và cập nhật mảng răng cưa

### 5.1. Tạo hàng độc lập: tránh lỗi aliasing

Trong Python, phép nhân list lặp lại **tham chiếu** đến cùng phần tử. Vì vậy:

```python
# Sai nếu ba hàng phải độc lập.
bad = [[]] * 3
bad[0].append(42)
print(bad)                    # [[42], [42], [42]]
print(bad[0] is bad[1])       # True

# Đúng: mỗi lần lặp tạo một list mới.
good = [[] for _ in range(3)]
good[0].append(42)
print(good)                   # [[42], [], []]
print(good[0] is good[1])     # False
```

Tương tự, nếu tạo ma trận chữ nhật bằng `[[0] * c] * r`, các hàng cũng có thể dùng chung list. Hãy dùng list comprehension tạo riêng từng hàng.

### 5.2. Thêm, xóa và thay đổi độ dài hàng

```python
groups = [["An", "Bình"], [], ["Chi"]]

groups[1].append("Dung")        # Hàng 1 từ độ dài 0 thành 1
groups.append(["Hà", "Lan"])     # Thêm hàng mới
groups[0].insert(1, "Khôi")     # Chèn vào giữa hàng 0
removed = groups[2].pop()       # Lấy phần tử cuối hàng 2

print(removed)                 # Chi
print(groups)
# [['An', 'Khôi', 'Bình'], ['Dung'], [], ['Hà', 'Lan']]
```

Với cách cài các hàng bằng mảng động, phân tích thường gặp:

| Thao tác | Thời gian điển hình | Giải thích |
| --- | --- | --- |
| Đọc `rows[i][j]` với chỉ số hợp lệ | `O(1)` | Truy cập trực tiếp hai mức mảng |
| Xem `len(rows[i])` | `O(1)` | Container lưu hoặc xác định nhanh độ dài |
| Thêm phần tử cuối hàng bằng `append` | `O(1)` amortized | Đôi khi phải cấp phát lại và chép hàng, lần đó `O(L_i)` |
| Chèn/xóa ở giữa hàng `i` | `O(L_i)` | Có thể phải dời các phần tử còn lại |
| Thêm hàng vào cuối mảng ngoài | `O(1)` amortized | Mảng ngoài đôi lúc phải mở rộng |
| Chèn hàng vào giữa mảng ngoài | `O(R)` | Phải dời các tham chiếu hàng |
| Duyệt toàn bộ các hàng và phần tử | `O(R+N)` | Thăm từng hàng, từng phần tử |

Các mức trên áp dụng cho **container kiểu mảng động** với thao tác cơ bản; không suy ra y hệt cho mọi ngôn ngữ hoặc mọi cách lưu trữ. Nếu một hàng là danh sách liên kết, việc truy cập theo chỉ số có thể tốn `O(L_i)`.

### 5.3. Một điểm quan trọng về sao chép

Sao chép nông mảng ngoài bằng `rows.copy()` tạo list ngoài mới nhưng giữ nguyên các **hàng con**:

```python
original = [[1], [2, 3]]
shallow = original.copy()
shallow[0].append(9)

print(original)                # [[1, 9], [2, 3]]
```

Nếu cần các hàng độc lập nhưng **phần tử bên trong mỗi hàng được phép chia sẻ**, có thể sao chép từng hàng:

```python
copied_rows = [row.copy() for row in original]
copied_rows[0].append(10)
print(original[0])             # [1, 9]
```

Nếu phần tử là **đối tượng khả biến lồng nhau** và cũng phải độc lập, cần thêm chính sách sao chép sâu hoặc sao chép có chọn lọc. Sao chép càng nhiều thì chi phí thời gian, bộ nhớ và mức dùng RAM đỉnh càng cao.

## 6. Ví dụ bằng Java: `int[][]` là mảng các mảng

Trong Java, `int[][]` có thể biểu diễn mảng răng cưa vì mỗi `int[]` bên trong có độ dài riêng. Đối với phần tử nguyên thủy `int`, dữ liệu của từng hàng nằm trong mảng con kiểu `int[]`, còn mảng ngoài giữ tham chiếu đến các mảng con.

```java
public class JaggedExample {
    public static void main(String[] args) {
        int[][] scores = new int[3][];
        scores[0] = new int[] {8, 9, 7};
        scores[1] = new int[] {};
        scores[2] = new int[] {10};

        int sum = 0;
        for (int i = 0; i < scores.length; i++) {
            for (int j = 0; j < scores[i].length; j++) {
                sum += scores[i][j];
            }
        }
        System.out.println(sum);  // 34
    }
}
```

Lưu ý: sau `new int[3][]`, các tham chiếu hàng ban đầu là `null` cho tới khi được gán. Phải khởi tạo từng hàng trước khi gọi `scores[i].length` hoặc truy cập `scores[i][j]`. **Hàng rỗng** (mảng có độ dài 0) là một trạng thái hợp lệ và khác với **hàng `null`**.

Nếu tất cả hàng có cùng độ dài `C`, Java cũng cho phép `new int[R][C]`; cách cài này tạo những hàng với cùng độ dài ban đầu nhưng vẫn là một mảng chứa các mảng con. Do đó không nên đánh đồng “độ dài hiện tại bằng nhau” với “một khối nhớ hai chiều liên tục duy nhất”.

## 7. Biểu diễn phẳng: mảng giá trị + bảng offset

Mảng các mảng có thể thuận tiện khi từng hàng thay đổi độc lập, nhưng nhiều container nhỏ có chi phí quản lý và cấp phát riêng. Khi dữ liệu được **xây dựng một lần rồi đọc nhiều**, ta có thể trải tất cả phần tử thành một mảng một chiều liên tục và lưu **offset bắt đầu của từng hàng**.

Ví dụ:

```text
rows = [[4, 7], [], [8, 9, 10]]

values  = [4, 7, 8, 9, 10]
offsets = [0, 2, 2, 5]
           │  │  │  └── hết hàng 2
           │  │  └───── bắt đầu hàng 2
           │  └──────── bắt đầu hàng 1 (rỗng)
           └─────────── bắt đầu hàng 0

Hàng i = values[offsets[i] : offsets[i + 1]]
```

Với `R` hàng, bảng offset cần **`R + 1` số nguyên**. Các bất biến:

\[
\begin{aligned}
&\text{offsets}[0] = 0,\\
&0\le \text{offsets}[i]\le \text{offsets}[i+1],\\
&\text{offsets}[R] = N,\\
&L_i=\text{offsets}[i+1]-\text{offsets}[i].
\end{aligned}
\]

Hai offset liên tiếp bằng nhau có nghĩa là hàng tương ứng rỗng.

### 7.1. Chuyển sang biểu diễn phẳng

```python
rows = [[4, 7], [], [8, 9, 10]]

values = []
offsets = [0]
for row in rows:
    values.extend(row)
    offsets.append(len(values))

print(values)                 # [4, 7, 8, 9, 10]
print(offsets)                # [0, 2, 2, 5]

def get_flat(values, offsets, i, j):
    row_count = len(offsets) - 1
    if not 0 <= i < row_count:
        raise IndexError("Chỉ số hàng không hợp lệ")
    first, after_last = offsets[i], offsets[i + 1]
    if not 0 <= j < after_last - first:
        raise IndexError("Chỉ số cột không hợp lệ")
    return values[first + j]

print(get_flat(values, offsets, 2, 1))  # 9
```

Khi truy cập một ô bằng `offsets[i] + j`, việc tìm vị trí là `O(1)` nếu cả `values` và `offsets` hỗ trợ đọc chỉ số hằng số. Muốn duyệt hàng `i`, dùng khoảng **nửa mở** từ `offsets[i]` đến `offsets[i + 1]`; việc lấy lát cắt kiểu `values[a:b]` trong Python tạo ra một list mới và sao chép các tham chiếu, nên nếu muốn tiết kiệm bộ nhớ tạm, hãy duyệt bằng chỉ số.

### 7.2. Chi phí và giới hạn

| Đặc điểm | Mảng các hàng riêng | Mảng phẳng + offsets |
| --- | --- | --- |
| Bộ nhớ tiệm cận | `O(R+N)` | `O(R+N)` |
| Cấp phát | Có thể cấp phát riêng cho nhiều hàng | Ít khối lưu trữ lớn hơn nếu dùng buffer phù hợp |
| Duyệt liên tục nhiều phần tử | Các hàng có thể nằm rải rác | Dữ liệu có thể liên tục, thuận lợi cho locality |
| Đọc ô `(i, j)` | `O(1)` nếu mỗi hàng là mảng truy cập trực tiếp | `O(1)` sau khi kiểm tra offsets |
| Thêm cuối một hàng bất kỳ | Thường `O(1)` amortized theo mảng động của hàng | Có thể phải dời dữ liệu sau hàng đó và cập nhật offsets |
| Dữ liệu ít thay đổi, đọc nhiều | Thuận tiện | Có thể phù hợp để giảm overhead và truyền dữ liệu theo khối |

Để chèn `k` phần tử vào giữa `values`, trong biểu diễn phẳng thông thường có thể phải dời `O(N)` phần tử và cập nhật `O(R)` offset. Nếu dữ liệu luôn tăng ở **hàng cuối**, việc bổ sung vào cuối `values` và cập nhật offset cuối dễ hơn; nhưng vẫn phải xem chính sách quản lý capacity.

**Liên hệ với CSR (*Compressed Sparse Row*):** CSR của ma trận thưa cũng dùng `row_ptr`/offsets để chia dữ liệu theo hàng, nhưng cần thêm **chỉ số cột** cho những mục được lưu vì nhiều cột logic bị bỏ qua. Mảng răng cưa thông thường lưu đủ các vị trí `j=0..L_i-1` trong từng hàng nên không cần mảng chỉ số cột bổ sung. Hai ý tưởng về ranh giới hàng gần nhau, còn ý nghĩa dữ liệu khác nhau.

## 8. Ứng dụng 1: danh sách kề của đồ thị

Một đồ thị có `V` đỉnh thường có số hàng xóm ở mỗi đỉnh khác nhau. Danh sách kề là một ví dụ tự nhiên của mảng răng cưa:

```text
Đỉnh A → [B, C]
Đỉnh B → [D]
Đỉnh C → [B, D, E]
Đỉnh D → []
Đỉnh E → [A]
```

Đồ thị có hướng được mã hóa bằng chỉ số nguyên:

```python
# 0=A, 1=B, 2=C, 3=D, 4=E
adj = [
    [1, 2],       # A → B, C
    [3],          # B → D
    [1, 3, 4],    # C → B, D, E
    [],           # D không có cạnh đi
    [0],          # E → A
]

for vertex, neighbors in enumerate(adj):
    print(vertex, "->", neighbors)
```

Nếu `E` là số cạnh có hướng, danh sách kề lưu tổng cộng `E` mục hàng xóm trên `V` hàng: bộ nhớ `O(V+E)`, chưa tính overhead đối tượng/cấp phát. Trong đồ thị vô hướng, một cạnh thường được ghi ở danh sách kề của **cả hai đỉnh**, nên tổng số mục có thể là `2E`.

So với ma trận kề dùng `O(V^2)` ô, danh sách kề có lợi với **đồ thị thưa**. Nhưng tra cứu xem đỉnh `u` có cạnh sang `v` bằng cách tìm trong list hàng xóm thông thường tốn `O(\deg(u))`; dùng `set` cho từng hàng có thể cải thiện tra cứu kỳ vọng thành `O(1)`, đổi lại tốn thêm overhead bảng băm. Chọn cách biểu diễn phải xét **thao tác chủ đạo**, không chỉ đếm ô lưu trữ.

### Duyệt BFS trên danh sách kề

```python
from collections import deque

def bfs(adj, start):
    if not 0 <= start < len(adj):
        raise IndexError("Đỉnh bắt đầu không hợp lệ")

    visited = [False] * len(adj)
    visited[start] = True
    queue = deque([start])
    result = []

    while queue:
        u = queue.popleft()
        result.append(u)
        for v in adj[u]:
            if not visited[v]:
                visited[v] = True
                queue.append(v)
    return result

print(bfs(adj, 0))             # [0, 1, 2, 3, 4]
```

Với giả định mọi chỉ số đỉnh trong danh sách kề đều hợp lệ và mỗi đỉnh được đánh dấu khi đưa vào queue, BFS trên toàn thành phần đạt `O(V + E)` thời gian trong giới hạn trường hợp xấu nhất và dùng `O(V)` bộ nhớ phụ cho `visited`, queue và kết quả. Mảng răng cưa là cấu trúc lưu hàng xóm; queue hỗ trợ thứ tự xử lý FIFO.

## 9. Ứng dụng 2: dữ liệu tam giác và quy hoạch động

Trong nhiều bài toán quy hoạch động, hàng thứ `i` chỉ có `i + 1` trạng thái. Ta có thể biểu diễn **tam giác Pascal** bằng mảng răng cưa mà không cấp phát các ô vô nghĩa của ma trận vuông.

```python
def pascal(height):
    if height < 0:
        raise ValueError("height phải không âm")
    triangle = []
    for i in range(height):
        row = [1] * (i + 1)
        if i >= 2:
            previous = triangle[i - 1]
            for j in range(1, i):
                row[j] = previous[j - 1] + previous[j]
        triangle.append(row)
    return triangle

for row in pascal(5):
    print(row)
# [1]
# [1, 1]
# [1, 2, 1]
# [1, 3, 3, 1]
# [1, 4, 6, 4, 1]
```

Với chiều cao `h`, số ô thực tế là:

\[
N=1+2+\cdots+h=\frac{h(h+1)}{2}.
\]

Nếu dùng ma trận vuông `h × h`, số ô là `h^2`; số ô dư là `h(h-1)/2`. Cả hai cách vẫn có bộ nhớ tiệm cận `O(h^2)`, nhưng mảng răng cưa tiết kiệm các ô bị đệm ở mức hệ số hằng và thể hiện rõ miền trạng thái hợp lệ.

Để tối ưu hơn nếu bài toán chỉ cần **hàng trước để tính hàng sau**, có thể chỉ giữ hai hàng hoặc một mảng cập nhật theo thứ tự đúng. Đây là lựa chọn khác về **bộ nhớ thuật toán**: không còn lưu được toàn bộ tam giác nếu đã bỏ các hàng cũ.

## 10. Ứng dụng 3: dữ liệu theo nhóm và nhiều chiều không đều

Không chỉ 2 chiều: một lớp có thể có nhiều **khóa học**, mỗi khóa học nhiều **nhóm**, mỗi nhóm có số bài đã nộp khác nhau:

```python
submissions = [
    [                  # Khóa học 0
        [2, 1, 0],      # Nhóm 0: ba người
        [3],            # Nhóm 1: một người
    ],
    [                  # Khóa học 1
        [],             # Nhóm 0: chưa có người
        [1, 4],         # Nhóm 1: hai người
        [2],            # Nhóm 2: một người
    ],
]

for course_index, course in enumerate(submissions):
    for group_index, group in enumerate(course):
        print(course_index, group_index, len(group))
```

Tại mỗi chiều, giới hạn của chỉ số tiếp theo **phụ thuộc nhánh đã chọn**. Không thể giả định có một bộ kích thước `D_0 × D_1 × D_2` cố định như mảng đa chiều chữ nhật. Khi truyền dữ liệu qua API hoặc lưu vào tệp, cần ghi rõ cấu trúc phân nhóm hoặc lưu các offset đủ để phục hồi ranh giới ở từng cấp.

Với dữ liệu có hình dạng rất phức tạp, có thể cân nhắc đối tượng với tên trường rõ ràng thay vì lồng quá nhiều cấp list khó đọc. Mảng răng cưa phù hợp nhất khi các cấp lồng nhau thực sự mang ý nghĩa **dãy có thứ tự**.

## 11. Những lỗi thường gặp và cách phòng tránh

### Lỗi 1 — Duyệt theo độ dài của hàng đầu

```python
rows = [[1], [2, 3, 4]]
# Sai: bỏ sót phần tử của hàng thứ hai.
for row in rows:
    for j in range(len(rows[0])):
        print(row[j])

# Đúng: duyệt theo chính hàng đang xét.
for row in rows:
    for value in row:
        print(value)
```

### Lỗi 2 — Tin rằng mọi hàng đều có ít nhất một phần tử

`rows[i][0]` gây lỗi nếu hàng `i` rỗng. Trước khi lấy phần tử đầu/cuối, kiểm tra `if rows[i]: ...` hoặc đặt quy tắc rằng hàng không được rỗng và xác thực dữ liệu ngay từ đầu.

### Lỗi 3 — Dùng chung một hàng khả biến

`rows = [[]] * R` chia sẻ một list; việc sửa bất kỳ hàng nào ảnh hưởng tất cả. Dùng `[[] for _ in range(R)]` để tạo hàng độc lập.

### Lỗi 4 — Nhầm phần đệm với dữ liệu thật

Giá trị `0`, chuỗi rỗng hoặc `None` có thể là dữ liệu hợp lệ. Nếu sử dụng ma trận chữ nhật có đệm, phải lưu **độ dài thật** hoặc một mask riêng, không tự động loại bỏ mọi giá trị bằng 0.

### Lỗi 5 — Coi mảng con luôn liên tục với nhau

Trong mảng của các mảng, mỗi hàng có thể được cấp phát riêng. Không thể coi toàn bộ là một khối liên tục để truyền thẳng như ma trận chữ nhật đặc nếu chưa xác minh bố cục hoặc chưa chuyển đổi sang buffer phẳng.

### Lỗi 6 — Quên cập nhật offset khi số phần tử hàng thay đổi

Trong biểu diễn `values + offsets`, nếu chèn phần tử vào hàng `i` thì các offset của những hàng tiếp theo phải được điều chỉnh. Để dữ liệu không ở trạng thái nửa cập nhật, nên đóng gói thao tác thay đổi trong một hàm/lớp quản lý cả hai mảng.

### Lỗi 7 — Đánh giá bộ nhớ chỉ theo Big-O

Mảng các hàng và mảng phẳng + offsets cùng có `O(R + N)` bộ nhớ, nhưng có thể khác nhau về số lần cấp phát, header, padding, capacity dư và locality. Đo trên dữ liệu đại diện trước khi kết luận giải pháp nào tiết kiệm hoặc nhanh hơn.

## 12. Cách lựa chọn biểu diễn phù hợp

Khi thiết kế hệ thống, hãy trả lời lần lượt:

1. **Dữ liệu có thật sự không đều?** Nếu mọi hàng cùng độ dài và xử lý theo khối là chủ yếu, ma trận chữ nhật có thể đơn giản hơn.
2. **Hàng có thay đổi độc lập thường xuyên không?** Nếu có, mảng các hàng giúp mở rộng, thêm/xóa từng nhóm thuận tiện hơn.
3. **Có cần quét liên tục hàng triệu phần tử không?** Một buffer phẳng với offsets có thể cải thiện locality và giảm overhead của nhiều container nhỏ.
4. **Bộ nhớ bị giới hạn ở mức nào?** Đếm `N`, `R`, sức chứa dư, đối tượng phần tử, chỉ mục, overhead cấp phát và RAM đỉnh khi xây dựng lại cấu trúc.
5. **Bất biến nào phải luôn đúng?** Ví dụ: mỗi hàng độc lập; offsets không giảm; mọi cạnh đi tới đỉnh hợp lệ; chiều dài hàng đúng miền trạng thái quy hoạch động.
6. **Cần các truy vấn gì?** Truy cập theo chỉ số, thêm cuối hàng, chèn giữa hàng, tra hàng xóm hay tìm phần tử? Cân nhắc chi phí của đúng thao tác đang dùng.

**Gợi ý thực hành:** bắt đầu bằng biểu diễn đơn giản, rõ bất biến và dễ kiểm thử; đổi sang biểu diễn phẳng hoặc cấu trúc chuyên dụng khi phép đo thực tế cho thấy chi phí bộ nhớ/cấp phát đáng kể.

## 13. Bài tập tự kiểm tra

1. Cho `rows = [[5, 6], [], [7, 8, 9], [10]]`. Xác định `R`, từng `L_i`, tổng `N` và liệt kê các chỉ số hợp lệ của hàng 2. Giải thích vì sao `rows[1][0]` không hợp lệ.
2. Với `R = 5` và độ dài hàng `[1, 0, 4, 2, 3]`, nếu chuyển thành ma trận chữ nhật đệm đến độ dài hàng lớn nhất, có bao nhiêu ô đệm? Vì sao kết quả này chưa cho biết chính xác chênh lệch RAM?
3. Viết hàm `count_even(rows)` đếm số số chẵn bằng cách duyệt đúng các phần tử thực, xử lý được hàng rỗng. Phân tích thời gian theo `R` và `N`.
4. Vì sao `[[]] * 4` không phù hợp để tạo bốn danh sách kề của đồ thị nếu các danh sách phải độc lập? Hãy viết cách tạo đúng.
5. Chuyển `[[10, 11, 12], [], [20], [30, 31]]` sang `values` và `offsets`. Tính vị trí trong `values` tương ứng với hàng 3, cột 1.
6. Giải thích đánh đổi khi dùng danh sách kề thay ma trận kề cho đồ thị thưa. Nếu một ứng dụng liên tục kiểm tra cạnh `u → v`, có thể thay đổi cấu trúc lưu hàng xóm như thế nào?
7. Một mảng răng cưa có mỗi hàng thay đổi độ dài rất thường xuyên, nhưng một bản khác được dùng để phân tích chỉ đọc. Bạn sẽ dùng cùng một cách biểu diễn cho cả hai hay chọn khác nhau? Nêu bất biến và chi phí cần xem xét.

## 14. Ghi nhớ

**Mảng răng cưa** biểu diễn các hàng có độ dài riêng; tổng phần tử thực là `N = ΣL_i` và truy cập `rows[i][j]` hợp lệ khi `0 <= i < R`, `0 <= j < L_i`. Với mảng các hàng, việc thêm/xóa trong một hàng thuận tiện nhưng cần kiểm soát tham chiếu chia sẻ và chi phí cấp phát. Với **buffer phẳng + offsets**, dữ liệu có thể liên tục và tiết kiệm overhead, nhưng cập nhật giữa các hàng có thể tốn công dời phần tử và duy trì offsets. Lựa chọn cuối cùng phải dựa trên **bất biến, thao tác, độ phức tạp thời gian và bộ nhớ** của bài toán.
