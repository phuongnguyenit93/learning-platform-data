# Mảng nhiều chiều và cách trải phẳng theo hàng hoặc theo cột

Khi nhìn một bảng điểm, hình ảnh hay ma trận, ta thường hình dung dữ liệu gồm **hàng** và **cột**. Tuy nhiên, một vùng bộ nhớ liên tiếp có địa chỉ tăng theo một chiều. Để lưu mảng nhiều chiều vào vùng nhớ đó, chương trình cần quy tắc chuyển tọa độ như `(hàng, cột)` thành **vị trí tuyến tính**. Hai quy tắc kinh điển là **trải phẳng theo hàng (row-major order)** và **trải phẳng theo cột (column-major order)**.

Bài học thuộc chương **Mảng** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần cung cấp nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, chúng ta tìm hiểu cách biểu diễn mảng nhiều chiều, tính chính xác vị trí và địa chỉ, đồng thời hiểu vì sao **thứ tự duyệt dữ liệu** ảnh hưởng đến hiệu năng dù độ phức tạp Big-O không đổi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **hình dạng logic (shape)** và **thứ tự lưu trữ vật lý (memory layout)**.
2. Tính vị trí của phần tử `A[i][j]` khi lưu theo hàng và theo cột, kể cả khi chỉ số không bắt đầu từ `0`.
3. Tính ngược từ vị trí tuyến tính về tọa độ hàng/cột và mở rộng sang mảng ba hoặc nhiều chiều.
4. Sử dụng **stride/bước nhảy** để mô tả mảng liên tiếp, mảng có padding và lát cắt (view).
5. Phân biệt mảng chữ nhật liên tiếp với mảng các hàng có độ dài khác nhau và mảng con trỏ.
6. Giải thích vai trò của **tính cục bộ bộ nhớ (cache locality)** khi chọn thứ tự vòng lặp.
7. Viết các hàm trải phẳng/khôi phục mảng mà vẫn giữ đúng giá trị, hình dạng và giới hạn truy cập.

## 2. Mảng nhiều chiều là gì?

**Mảng một chiều** dùng một chỉ số, ví dụ `a[k]`. **Mảng hai chiều** dùng hai chỉ số, ví dụ `A[i][j]`, với `i` là hàng và `j` là cột. **Mảng ba chiều** dùng `T[i][j][k]`; nhiều chiều hơn cũng tuân theo cùng nguyên tắc.

Ví dụ, ma trận có **2 hàng và 3 cột**:

```text
          cột j
          0    1    2
       ┌────┬────┬────┐
hàng 0 │ 10 │ 11 │ 12 │
  i    ├────┼────┼────┤
     1 │ 20 │ 21 │ 22 │
       └────┴────┴────┘

Shape = (2, 3); tổng số phần tử = 2 × 3 = 6
```

Đối với mảng chữ nhật (*rectangular array*), mọi hàng có cùng số cột. Khi ký hiệu `R` là số hàng, `C` là số cột và các chỉ số bắt đầu từ `0`, chỉ số hợp lệ phải thỏa:

\[
0\le i<R,\qquad 0\le j<C.
\]

**Shape `(R, C)`** là mô tả logic về số chiều và kích thước từng chiều. **Layout** cho biết phần tử nào được đặt kế tiếp phần tử nào trong bộ nhớ. Hai mảng có cùng shape và giá trị hoàn toàn có thể có layout khác nhau.

> Quy ước xuyên suốt bài: dùng chỉ số bắt đầu từ `0`, lưu các phần tử có kích thước cố định, và trước hết giả sử bộ đệm **liên tiếp, không có khoảng đệm**. Các biến thể có chỉ số gốc khác, padding hoặc view sẽ được xét riêng.

## 3. Vì sao phải trải phẳng?

Một vùng nhớ liên tiếp chứa các phần tử dưới dạng một dãy tuyến tính:

```text
vị trí tuyến tính p:   0    1    2    3    4    5
                    ┌────┬────┬────┬────┬────┬────┐
bộ nhớ liên tiếp:   │    │    │    │    │    │    │
                    └────┴────┴────┴────┴────┴────┘
```

**Trải phẳng (flattening)** có hai ý nghĩa liên quan:

- **Ánh xạ chỉ số:** tính `p` từ `(i, j)` để biết phần tử nằm ở đâu trong bộ đệm. Việc này có thể chỉ cần phép nhân/cộng và **không tạo bản sao dữ liệu**.
- **Tạo dãy một chiều:** đọc các phần tử theo một quy tắc và tạo một danh sách/bộ đệm 1D mới. Nếu sao chép toàn bộ `R × C` phần tử thì thời gian là `Θ(RC)` và bộ nhớ mới thường là `Θ(RC)`.

Một số API cho phép tạo **view** một chiều dùng chung bộ nhớ với mảng gốc khi layout thích hợp; một số trường hợp phải sao chép. Vì vậy, từ “flatten” **không tự nói lên** liệu dữ liệu có được cấp phát mới hay không.

## 4. Trải phẳng theo hàng — row-major

**Row-major** đặt toàn bộ phần tử hàng `0` trước, rồi đến hàng `1`, tiếp tục đến hàng cuối. Trong mỗi hàng, phần tử được lưu từ trái sang phải.

```text
Mảng 2 × 3:               Bộ đệm row-major:
┌────┬────┬────┐          ┌────┬────┬────┬────┬────┬────┐
│ 10 │ 11 │ 12 │     →    │ 10 │ 11 │ 12 │ 20 │ 21 │ 22 │
├────┼────┼────┤          └────┴────┴────┴────┴────┴────┘
│ 20 │ 21 │ 22 │             0    1    2    3    4    5
└────┴────┴────┘
```

Vì mỗi hàng có đúng `C` phần tử, để đến hàng `i` phải đi qua `i × C` phần tử. Sau đó đi thêm `j` phần tử trong hàng. Công thức:

\[
\boxed{p_{\mathrm{row}}(i,j)=iC+j}.
\]

Ví dụ với `R = 2`, `C = 3`:

- `A[0][2] = 12` nằm ở `0 × 3 + 2 = 2`.
- `A[1][0] = 20` nằm ở `1 × 3 + 0 = 3`.
- `A[1][2] = 22` nằm ở `1 × 3 + 2 = 5`.

Nếu mỗi phần tử chiếm `s` byte và địa chỉ đầu tiên là `base`, địa chỉ phần tử là:

\[
\boxed{\mathrm{addr}_{\mathrm{row}}(i,j)=\mathrm{base}+(iC+j)s}.
\]

Với số nguyên 4 byte và `base = 1000` (đơn vị byte), `A[1][2]` ở địa chỉ `1000 + 5 × 4 = 1020`. Địa chỉ này là ví dụ số học về offset, không phải địa chỉ thật của chương trình.

### Tính ngược từ vị trí tuyến tính

Khi biết `p` trong khoảng `0 ≤ p < R × C` và `C > 0`:

\[
i=\left\lfloor\frac{p}{C}\right\rfloor,\qquad j=p\bmod C.
\]

Ví dụ, trong mảng 2 × 3, `p = 4` tương ứng `i = 4 // 3 = 1`, `j = 4 % 3 = 1`, tức `A[1][1]`.

## 5. Trải phẳng theo cột — column-major

**Column-major** đặt toàn bộ phần tử cột `0` trước, rồi đến cột `1`, tiếp tục đến cột cuối. Trong mỗi cột, phần tử được lưu từ trên xuống dưới.

```text
Mảng 2 × 3:               Bộ đệm column-major:
┌────┬────┬────┐          ┌────┬────┬────┬────┬────┬────┐
│ 10 │ 11 │ 12 │     →    │ 10 │ 20 │ 11 │ 21 │ 12 │ 22 │
├────┼────┼────┤          └────┴────┴────┴────┴────┴────┘
│ 20 │ 21 │ 22 │             0    1    2    3    4    5
└────┴────┴────┘
```

Vì mỗi cột có `R` phần tử, để đến cột `j` phải đi qua `j × R` phần tử. Sau đó đi thêm `i` phần tử trong cột. Công thức:

\[
\boxed{p_{\mathrm{col}}(i,j)=jR+i}.
\]

Ví dụ với `R = 2`, `C = 3`:

- `A[1][0] = 20` nằm ở `0 × 2 + 1 = 1`.
- `A[0][2] = 12` nằm ở `2 × 2 + 0 = 4`.
- `A[1][2] = 22` nằm ở `2 × 2 + 1 = 5`.

Địa chỉ byte khi kích thước phần tử là `s`:

\[
\boxed{\mathrm{addr}_{\mathrm{col}}(i,j)=\mathrm{base}+(jR+i)s}.
\]

### Tính ngược từ vị trí tuyến tính

Khi biết `p` trong khoảng `0 ≤ p < R × C` và `R > 0`:

\[
i=p\bmod R,\qquad j=\left\lfloor\frac{p}{R}\right\rfloor.
\]

Với bộ đệm column-major ở trên, `p = 4` tương ứng `(i, j) = (0, 2)`, tức `A[0][2]`.

### Đặt hai cách cạnh nhau

| Tọa độ | Giá trị | Vị trí row-major | Vị trí column-major |
|---|---:|---:|---:|
| `(0, 0)` | `10` | `0` | `0` |
| `(0, 1)` | `11` | `1` | `2` |
| `(0, 2)` | `12` | `2` | `4` |
| `(1, 0)` | `20` | `3` | `1` |
| `(1, 1)` | `21` | `4` | `3` |
| `(1, 2)` | `22` | `5` | `5` |

**Kết luận quan trọng:** cả hai cách lưu trữ đều chứa **đủ sáu giá trị** và có thể biểu diễn **cùng một ma trận logic**. Điều thay đổi là **thứ tự các giá trị trong bộ nhớ**, nên công thức truy cập phải khớp với layout thực tế.

## 6. Viết hàm ánh xạ và khôi phục mảng hai chiều

Ví dụ Python dưới đây chủ động phân biệt hai thứ tự. Nó kiểm tra mảng chữ nhật, chỉ số hợp lệ và kích thước cần khôi phục.

```python
def row_major_offset(i, j, rows, cols):
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Chỉ số ngoài phạm vi")
    return i * cols + j


def column_major_offset(i, j, rows, cols):
    if not (0 <= i < rows and 0 <= j < cols):
        raise IndexError("Chỉ số ngoài phạm vi")
    return j * rows + i


def flatten_2d(matrix, order="row"):
    rows = len(matrix)
    cols = len(matrix[0]) if rows else 0
    if any(len(row) != cols for row in matrix):
        raise ValueError("Các hàng phải có cùng độ dài")

    if order == "row":
        return [matrix[i][j] for i in range(rows) for j in range(cols)]
    if order == "column":
        return [matrix[i][j] for j in range(cols) for i in range(rows)]
    raise ValueError("order phải là 'row' hoặc 'column'")


def unflatten_2d(flat, rows, cols, order="row"):
    if rows < 0 or cols < 0 or len(flat) != rows * cols:
        raise ValueError("Kích thước không khớp dữ liệu")
    if order not in ("row", "column"):
        raise ValueError("order không hợp lệ")

    result = [[None for _ in range(cols)] for _ in range(rows)]
    for i in range(rows):
        for j in range(cols):
            p = i * cols + j if order == "row" else j * rows + i
            result[i][j] = flat[p]
    return result


matrix = [[10, 11, 12], [20, 21, 22]]
row_flat = flatten_2d(matrix, "row")
column_flat = flatten_2d(matrix, "column")

print(row_flat)     # [10, 11, 12, 20, 21, 22]
print(column_flat)  # [10, 20, 11, 21, 12, 22]
print(unflatten_2d(column_flat, 2, 3, "column"))
# [[10, 11, 12], [20, 21, 22]]
```

**Bất biến của phép trải phẳng/khôi phục:** với mọi chỉ số hợp lệ `(i, j)`, phần tử tại `flat[offset(i,j)]` phải bằng `matrix[i][j]`. Đổi `order` khi khôi phục mà không đổi dữ liệu trong `flat` sẽ làm sai cách hiểu các vị trí, dù số phần tử vẫn đúng.

Các hàm tạo danh sách mới ở trên thực hiện `R × C` lần truy cập/ghi, nên có **thời gian `Θ(RC)`** và **bộ nhớ phụ `Θ(RC)`** cho danh sách kết quả. Riêng phép tính `offset(i,j)` chỉ tốn `O(1)` phép toán số học dưới giả định kích thước chỉ số vừa trong từ máy. Với mảng chứa các đối tượng Python, dãy mới chứa **tham chiếu** tới các đối tượng phần tử; nó không tự thực hiện sao chép sâu các đối tượng lồng nhau.

**Trường hợp có chiều bằng 0:** nếu `R = 0` hoặc `C = 0`, tổng số phần tử bằng 0 và kết quả trải phẳng là dãy rỗng. Từ dãy rỗng không thể tự suy ra shape là `(0, 5)`, `(3, 0)` hay `(0, 0)`. Muốn khôi phục chính xác phải **lưu shape riêng**. Hàm Python trên trả một mảng rỗng cho `R = 0`, và có thể tạo `R` hàng rỗng khi `C = 0`.

## 7. Mảng ba chiều và công thức tổng quát N chiều

Mảng ba chiều có shape `(D₀, D₁, D₂)` và phần tử `T[i₀][i₁][i₂]`. Có thể hình dung nó như `D₀` lớp, mỗi lớp chứa ma trận `D₁ × D₂`. Một cách trải phẳng phải quy định chiều nào thay đổi nhanh nhất trong bộ nhớ.

### Row-major trong 3 chiều

Chiều **cuối cùng** `i₂` thay đổi nhanh nhất, tiếp theo là `i₁`, cuối cùng là `i₀`:

\[
\boxed{p_{\mathrm{row}}=i_0(D_1D_2)+i_1D_2+i_2
=((i_0D_1)+i_1)D_2+i_2}.
\]

Nếu shape là `(2, 3, 4)`, tọa độ `(1, 0, 2)` có vị trí:

\[
p_{\mathrm{row}}=1(3\times4)+0\times4+2=14.
\]

### Column-major trong 3 chiều

Chiều **đầu tiên** `i₀` thay đổi nhanh nhất, tiếp theo là `i₁`, cuối cùng là `i₂`:

\[
\boxed{p_{\mathrm{col}}=i_0+D_0i_1+(D_0D_1)i_2
=i_0+D_0(i_1+D_1i_2)}.
\]

Với cùng shape `(2, 3, 4)` và tọa độ `(1, 0, 2)`:

\[
p_{\mathrm{col}}=1+2\times0+(2\times3)\times2=13.
\]

Cùng tọa độ logic nhưng nằm ở hai vị trí khác nhau trong hai cách trải phẳng.

### Tổng quát hóa

Với shape `D = (D₀, D₁, …, Dₖ₋₁)`, tọa độ `i = (i₀, i₁, …, iₖ₋₁)`, và mọi `Dₜ > 0`, ta có:

\[
\boxed{p_{\mathrm{row}}=\sum_{t=0}^{k-1}i_t\prod_{u=t+1}^{k-1}D_u},
\]

\[
\boxed{p_{\mathrm{col}}=\sum_{t=0}^{k-1}i_t\prod_{u=0}^{t-1}D_u}.
\]

Tích trên tập chỉ số rỗng được quy ước là `1`. Số phần tử là tích `N = D₀ × D₁ × … × Dₖ₋₁`. Với mảng nhiều chiều, **không cần khởi tạo bảng ánh xạ sẵn**; có thể tính vị trí bằng các phép nhân và cộng.

```python
def flat_offset(indices, shape, order="row"):
    if len(indices) != len(shape) or not shape:
        raise ValueError("Cần chỉ số cho từng chiều")
    if any(d <= 0 for d in shape):
        raise ValueError("Ví dụ này yêu cầu kích thước mỗi chiều > 0")
    if any(i < 0 or i >= d for i, d in zip(indices, shape)):
        raise IndexError("Chỉ số ngoài shape")

    if order == "row":
        offset = 0
        for i, d in zip(indices, shape):
            offset = offset * d + i
        return offset

    if order == "column":
        offset = 0
        stride = 1
        for i, d in zip(indices, shape):
            offset += i * stride
            stride *= d
        return offset

    raise ValueError("order phải là 'row' hoặc 'column'")


print(flat_offset((1, 0, 2), (2, 3, 4), "row"))     # 14
print(flat_offset((1, 0, 2), (2, 3, 4), "column"))  # 13
```

Với `k` chiều, tính vị trí từ đầu bằng vòng lặp cần `O(k)` phép toán. Trong đa số ứng dụng thực tế, `k` nhỏ và cố định, nên thường được xem là **chi phí hằng số theo số phần tử N**. Các phép tính chỉ số phải được kiểm tra tràn số trong ngôn ngữ dùng số nguyên có kích thước cố định.

## 8. Stride: cách mô tả layout linh hoạt hơn

**Stride** hay **bước nhảy** của một chiều là độ dời trong bộ nhớ khi tăng chỉ số của chiều đó lên `1` và giữ nguyên các chiều còn lại. Stride có thể đo bằng **số phần tử** hoặc **số byte**; cần ghi rõ đơn vị.

Với mảng `R × C` liên tiếp, không padding:

| Layout | Stride hàng, tính theo phần tử | Stride cột, tính theo phần tử | Offset phần tử `(i,j)` |
|---|---:|---:|---|
| Row-major | `C` | `1` | `i × C + j` |
| Column-major | `1` | `R` | `i + j × R` |

Cách diễn đạt tổng quát cho mảng `k` chiều là:

\[
\boxed{\mathrm{offset}=\sum_{t=0}^{k-1}i_tS_t},
\]

trong đó `Sₜ` là stride của chiều `t` tính theo phần tử. Nếu stride tính theo byte là `Bₜ` thì địa chỉ:

\[
\boxed{\mathrm{addr}=\mathrm{base}+\sum_{t=0}^{k-1}i_tB_t}.
\]

Đối với row-major ba chiều `(D₀,D₁,D₂)`, vector stride theo phần tử là `(D₁D₂, D₂, 1)`. Với column-major, vector stride là `(1, D₀, D₀D₁)`.

### Khi mỗi hàng có padding

Giả sử mỗi hàng logic có `3` số `int` bốn byte, nhưng vùng đệm cấp phát dành **16 byte cho mỗi hàng** (12 byte dữ liệu và 4 byte padding). Khi đó:

```text
hàng 0: [a00][a01][a02][pad]   16 byte
hàng 1: [a10][a11][a12][pad]   16 byte
```

Stride theo byte có thể là `(16, 4)`; địa chỉ `A[i][j] = base + 16i + 4j`. Sử dụng công thức row-major chặt `base + (i × 3 + j) × 4` sẽ **sai** cho hàng thứ hai vì công thức này bỏ qua padding.

Padding thường xuất hiện trong đệm ảnh với *row pitch*, dữ liệu theo yêu cầu căn chỉnh bộ nhớ, hay vùng nhớ do thư viện/hardware cấp phát. Vì thế, khi nhận dữ liệu từ API ngoài, hãy sử dụng **stride/pitch do API cung cấp**, không tự giả định `số cột × kích thước phần tử`.

### Khi cắt lát hoặc chuyển vị

Một **view** có thể đổi cách diễn giải vùng nhớ mà không sao chép các phần tử. Ví dụ:

- Lát cắt lấy cách một cột có stride theo cột lớn hơn `1`.
- Lát cắt theo thứ tự đảo ngược có thể có stride **âm** trong thư viện hỗ trợ.
- Phép **chuyển vị (transpose)** có thể chỉ hoán đổi shape và stride của hai trục, tạo view với cách truy cập khác.

Do đó, **mảng hai chiều không nhất thiết liên tiếp về mặt logic của view**. Đọc `view[i,j]` vẫn có thể dùng phép tính offset, nhưng thao tác làm phẳng thành một dãy liên tiếp theo thứ tự mới đôi khi cần **cấp phát và sao chép**. Một view có stride âm phải dùng đúng điểm gốc của view; không thể luôn dùng địa chỉ đầu của bộ đệm gốc làm `base`.

## 9. Ví dụ trong C: mảng hai chiều và mảng một chiều

Trong C, khai báo mảng chữ nhật `int grid[2][3]` tạo **mảng 2 phần tử**, mỗi phần tử lại là **mảng 3 số nguyên**. Các mảng con được lưu liên tiếp theo thứ tự hàng: `grid[0][0]`, `grid[0][1]`, `grid[0][2]`, rồi hàng kế tiếp. Mảng C như vậy dùng **row-major**.

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int grid[2][3] = {
        {10, 11, 12},
        {20, 21, 22}
    };

    // Truy cập đúng theo cú pháp mảng hai chiều C.
    for (size_t i = 0; i < 2; ++i) {
        for (size_t j = 0; j < 3; ++j) {
            printf("%d ", grid[i][j]);
        }
    }
    // In: 10 11 12 20 21 22
    return 0;
}
```

Nếu quản lý **một bộ đệm phẳng** trong C và muốn tùy chọn layout, có thể dùng cách truy cập sau:

```c
#include <stddef.h>

size_t index_row(size_t i, size_t j, size_t rows, size_t cols) {
    (void)rows;              // Đã kiểm tra i < rows, j < cols ở nơi gọi.
    return i * cols + j;
}

size_t index_col(size_t i, size_t j, size_t rows, size_t cols) {
    (void)cols;
    return j * rows + i;
}

// Ví dụ một vùng nhớ phẳng chứa hai hàng và ba cột:
int row_flat[6] = {10, 11, 12, 20, 21, 22};
int col_flat[6] = {10, 20, 11, 21, 12, 22};

// Cùng giá trị logic A[1][0] = 20 ở hai cách lưu:
// row_flat[index_row(1, 0, 2, 3)] == 20;  // index = 3
// col_flat[index_col(1, 0, 2, 3)] == 20;  // index = 1
```

Hai hàm trên **giả định nơi gọi đã kiểm tra chỉ số và kích thước**, đồng thời các phép nhân/cộng không tràn `size_t`. Để cấp phát an toàn cho `R × C` phần tử có kích thước `s`, chương trình phải kiểm tra `R × C × s` có vượt `SIZE_MAX` không trước khi nhân/cấp phát. Công thức chính xác không ngăn lỗi truy cập ngoài biên nếu dữ liệu `i,j` không hợp lệ.

**Phân biệt kiểu con trỏ:** `int grid[2][3]` khi truyền vào hàm thường suy biến thành con trỏ đến **mảng 3 số nguyên**, tức `int (*)[3]`, chứ không phải `int **`. Trong khi đó, một cấu trúc `int **` thường là bảng các con trỏ tới những hàng được cấp phát riêng; các hàng **không bắt buộc** nằm liên tiếp trong bộ nhớ. Không ép kiểu một cách tùy tiện giữa hai biểu diễn này.

### Mảng chữ nhật và mảng răng cưa (jagged array)

```text
Chữ nhật:               Răng cưa:
row 0: [1][2][3]        row 0: [1][2][3]
row 1: [4][5][6]        row 1: [4]
row 2: [7][8][9]        row 2: [5][6]
```

Với mảng răng cưa, không có một số `C` cố định cho tất cả hàng. Công thức `iC + j` **không áp dụng trực tiếp**. Nếu vẫn muốn lưu dữ liệu thành một dãy phẳng, có thể dùng **mảng độ dài hàng** hoặc **mảng offset bắt đầu từng hàng**. Ví dụ các hàng có độ dài `[3,1,2]` thì offset đầu hàng lần lượt `[0,3,4]`, phần tử thứ `j` ở hàng `i` nằm tại `start[i] + j`, với điều kiện `j < length[i]`. Cách biểu diễn này rất gần với nguyên tắc *compressed sparse row* (CSR) trong lưu đồ thị/ma trận thưa, nhưng bài toán lưu thưa còn cần quản lý các chỉ số phù hợp.

## 10. Ví dụ với NumPy: order và stride có thể quan sát được

NumPy giúp trực quan hóa shape, stride và việc nhìn dữ liệu theo các thứ tự khác nhau. Trong NumPy, `order="C"` thường chỉ cách duyệt trong đó **chỉ số cuối thay đổi nhanh nhất**; `order="F"` là cách duyệt **chỉ số đầu thay đổi nhanh nhất**, theo quy ước từ C và Fortran.

```python
import numpy as np

a = np.array([[10, 11, 12], [20, 21, 22]], dtype=np.int32)

print(a.shape)               # (2, 3)
print(a.strides)             # Thường là (12, 4) byte với mảng C-contiguous.
print(a.ravel(order="C"))   # [10 11 12 20 21 22]
print(a.ravel(order="F"))   # [10 20 11 21 12 22]

b = np.array(a, order="F")  # Tạo mảng với bố trí Fortran-contiguous.
print(b.shape)               # (2, 3)
print(b.strides)             # Thường là (4, 8) byte với int32.
print(b[1, 0])               # 20: tọa độ logic không đổi.

t = a.T                      # Chuyển vị: thường là view có đổi shape/strides.
print(t.shape)               # (3, 2)
print(t.strides)             # Thường là (4, 12) byte.
```

Các con số stride trên giả định phần tử `int32` 4 byte và mảng gốc được cấp phát **C-contiguous** như trong ví dụ; không phải mọi mảng NumPy đều có cùng stride. Có thể kiểm tra bằng `a.flags.c_contiguous`, `b.flags.f_contiguous` và xem `array.strides`.

Cần tách ba khái niệm:

1. **Layout vật lý:** các phần tử thực sự nằm đâu, được thể hiện qua stride và vùng nhớ chứa dữ liệu.
2. **Thứ tự duyệt:** tham số `order` trong một thao tác như `ravel` quy định thứ tự lấy các phần tử theo chỉ số; kết quả có thể là view hoặc bản sao tùy layout.
3. **Shape logic:** cách diễn giải thành `(R,C)`, vẫn giữ nguyên giá trị `a[i,j]` khi tạo bản sao với một layout khác.

Tham số `order` trong `reshape` liên quan đến **quy tắc đọc/điền phần tử theo chỉ số**, nên **không nên mặc định** rằng chỉ định `order="F"` sẽ luôn bảo đảm bộ nhớ của mọi kết quả là Fortran-contiguous. Nếu cần yêu cầu layout vật lý cụ thể cho thư viện bên ngoài, phải kiểm tra hoặc chuyển đổi mảng theo API tương ứng.

## 11. Thứ tự truy cập và tính cục bộ bộ nhớ

**Cache locality** mô tả lợi ích khi chương trình truy cập những địa chỉ gần nhau trong khoảng thời gian ngắn. Bộ xử lý thường tải dữ liệu từ RAM vào cache theo **khối (cache line)**, nên truy cập tuần tự thường có lợi hơn việc nhảy qua khoảng cách lớn. Hiệu quả thực tế còn tùy kích thước mảng, cách triển khai, trình biên dịch, tiền nạp dữ liệu, kiến trúc máy và thứ tự xử lý.

Với mảng **row-major** `R × C`, các phần tử `A[i][j]` và `A[i][j+1]` thường nằm kế nhau. Do đó kiểu duyệt *hàng ngoài, cột trong* đi theo các địa chỉ liên tiếp:

```python
# Tư duy duyệt tuần tự cho vùng lưu row-major.
for i in range(rows):
    for j in range(cols):
        process(a[i][j])
```

Ngược lại, nếu duyệt *cột ngoài, hàng trong*, một bước tăng `i` có thể nhảy `C` phần tử, làm giảm tính cục bộ với mảng đủ lớn:

```python
# Với row-major, tăng i thường nhảy qua C phần tử.
for j in range(cols):
    for i in range(rows):
        process(a[i][j])
```

Với mảng **column-major**, thứ tự thân thiện hơn thường là **cột ngoài, hàng trong** bởi chiều hàng có stride `1`.

| Layout bộ nhớ | Chiều có stride `1` | Thứ tự duyệt thường thuận lợi |
|---|---|---|
| Row-major | Cột `j` | `for i` bên ngoài, `for j` bên trong |
| Column-major | Hàng `i` | `for j` bên ngoài, `for i` bên trong |

Ví dụ, một mảng 2D có 1024 cột, mỗi phần tử 8 byte: trong row-major, tăng `j` đi thêm **8 byte**, còn tăng `i` khi giữ nguyên `j` đi thêm **8192 byte**. Khoảng cách này giải thích vì sao thứ tự vòng lặp có thể tác động lớn đến số lần nạp dữ liệu vào cache.

**Big-O vẫn có thể giống nhau:** cả hai cách duyệt đều thăm `R × C` phần tử, nên thời gian trên mô hình mỗi lần truy cập có chi phí hằng số vẫn là `Θ(RC)`. Khác biệt là chi phí thực tế mỗi truy cập, đặc biệt khi mảng lớn hơn các mức cache. Không thể kết luận một thứ tự vòng lặp luôn nhanh hơn trong mọi ngôn ngữ và mọi bài toán: ví dụ danh sách lồng nhau của Python vốn không tương đương mảng số liên tiếp như C/NumPy.

### Duyệt theo khối (tiling/blocking)

Một số thuật toán như **nhân ma trận** truy cập dữ liệu theo nhiều chiều và thường cần tái sử dụng các phần tử. Chia ma trận thành các **khối nhỏ** giúp tăng khả năng dữ liệu đang xử lý vẫn nằm trong cache. Cách tối ưu này thường gọi là **blocking/tiling**. Tuy nhiên, kích thước khối hiệu quả phụ thuộc phần cứng và layout; cần đo thực nghiệm, đồng thời bảo toàn thứ tự phép toán nếu ứng dụng yêu cầu tính toán số học với ràng buộc riêng.

## 12. Khi nào cần chuyển đổi layout?

Một hệ thống có thể đọc dữ liệu row-major nhưng thư viện tính toán khác mong đợi column-major. Có hai lựa chọn:

**Lựa chọn A — giữ nguyên bộ nhớ, thay công thức/stride truy cập.** Phù hợp nếu thư viện hỗ trợ truyền shape và stride hoặc chấp nhận view. Việc tạo view thường có chi phí nhỏ, nhưng các phép toán sau đó phải hiểu layout không liên tiếp.

**Lựa chọn B — sao chép/sắp xếp lại dữ liệu sang bộ đệm khác.** Nếu cần bộ nhớ liên tiếp theo layout đích, phải chuyển mỗi phần tử đến đúng offset mới:

```python
def row_buffer_to_column_buffer(row_flat, rows, cols):
    if rows < 0 or cols < 0 or len(row_flat) != rows * cols:
        raise ValueError("Shape không hợp lệ")

    column_flat = [None] * (rows * cols)
    for i in range(rows):
        for j in range(cols):
            column_flat[j * rows + i] = row_flat[i * cols + j]
    return column_flat


print(row_buffer_to_column_buffer([10, 11, 12, 20, 21, 22], 2, 3))
# [10, 20, 11, 21, 12, 22]
```

Với dữ liệu có `N = R × C` phần tử, phép chuyển bộ đệm như trên mất **`Θ(N)` thời gian** và tạo **`Θ(N)` bộ nhớ** cho bộ đệm mới; chưa tính kích thước nội dung của từng đối tượng nếu cần sao chép sâu. Nếu chỉ chuyển một lần để thực hiện rất nhiều phép toán liên tiếp theo layout đích, chi phí chuyển có thể được bù lại. Nếu chỉ cần truy cập vài phần tử, **không nhất thiết** phải sao chép toàn bộ.

### Chuyển vị không đồng nghĩa đổi layout

**Chuyển vị ma trận (transpose)** biến shape `(R,C)` thành `(C,R)` với `T[j,i] = A[i,j]`. **Đổi row-major sang column-major** có thể vẫn giữ shape `(R,C)` và **giữ nguyên `A[i,j]`**, chỉ thay vị trí vật lý của phần tử. Cả hai có thể liên quan đến việc đổi stride, nhưng yêu cầu logic khác nhau.

Ví dụ, ma trận ban đầu `[[10,11,12],[20,21,22]]` có chuyển vị là `[[10,20],[11,21],[12,22]]` với shape `(3,2)`. Trong khi đó, **cùng ma trận ban đầu nhưng lưu column-major** vẫn có shape `(2,3)` và `A[1,0]` vẫn bằng `20`. Đừng nhầm các chuỗi byte sau chuyển đổi với shape và cách diễn giải chúng.

## 13. Các lỗi thường gặp khi dùng mảng nhiều chiều

| Lỗi | Vì sao sai? | Cách phòng tránh |
|---|---|---|
| Dùng `iR+j` cho row-major | Bước nhảy hàng phải bằng **số cột `C`** | Dùng `iC+j` |
| Dùng `jC+i` cho column-major | Bước nhảy cột phải bằng **số hàng `R`** | Dùng `jR+i` |
| Hiểu dữ liệu column-major bằng công thức row-major | Các byte bị diễn giải thành giá trị ở tọa độ khác | Truyền kèm layout/stride và shape |
| Quên kiểm tra chỉ số | Offset có thể vượt bộ đệm | Xác minh `0≤i<R`, `0≤j<C` |
| Quên kiểm tra tràn số | `R×C×s` có thể vượt giới hạn số nguyên | Kiểm tra trước cấp phát và trước tính offset |
| Mặc định mọi hàng nằm liên tiếp | Mảng con trỏ/jagged có thể cấp phát riêng | Xác định cách biểu diễn thực tế |
| Bỏ qua padding/row pitch | `iC+j` không phản ánh bước nhảy byte của hàng | Dùng stride/pitch do API cung cấp |
| Nhầm transpose với đổi order | Transpose đổi shape logic; đổi layout giữ nguyên shape | Viết rõ phép biến đổi và kiểm tra `A[i,j]` |
| Mất shape khi flatten | Một dãy `N` phần tử có thể thuộc nhiều shape | Lưu shape và order cùng bộ đệm |
| Giả định flatten luôn rẻ `O(1)` | Một số API phải tạo bản sao `Θ(N)` | Kiểm tra view/copy và bộ nhớ phụ |

Lưu ý thêm: khi truy cập mảng trong môi trường có kiểm tra biên, chỉ số âm hoặc ngoài phạm vi có thể gây exception; trong C/C++, truy cập ngoài biên thường dẫn đến **hành vi không xác định**, không được trông chờ luôn có thông báo lỗi. Khi dùng GPU, SIMD hoặc vùng nhớ chia sẻ, còn phải tuân thủ yêu cầu căn chỉnh, thứ tự luồng và quy tắc truy cập của nền tảng đó.

## 14. Lựa chọn cách biểu diễn theo nhu cầu

Việc chọn row-major hoặc column-major nên dựa trên **cách dữ liệu sẽ được truy cập chủ yếu**, khả năng tương thích với thư viện và chi phí chuyển đổi:

- **Xử lý ảnh theo từng hàng:** row-major có thể thuận lợi cho nhiều thuật toán quét ảnh và các định dạng đệm theo hàng; nhưng cần kiểm tra `row pitch` vì ảnh có thể có padding.
- **Tính toán tuyến tính với thư viện kỳ vọng dữ liệu Fortran-style:** column-major có thể giúp tránh sao chép khi giao tiếp với API tương ứng.
- **Mảng nhiều chiều dùng trong học máy:** ngoài layout, cần phân biệt **thứ tự các trục** như `(N,C,H,W)` và `(N,H,W,C)`. Thay đổi thứ tự trục logic và thay đổi thứ tự lưu vật lý là hai quyết định khác nhau.
- **Dữ liệu từng hàng có độ dài khác nhau:** mảng răng cưa hoặc bộ đệm phẳng kèm offset có thể hợp lý hơn một mảng chữ nhật đầy các ô rỗng.
- **Truy cập qua nhiều trục với tần suất cân bằng:** cân nhắc tiling, cấu trúc theo khối hoặc bố trí chuyên dụng; không có layout tuyến tính đơn giản nào tối ưu mọi kiểu truy cập.

Khi thiết kế API mảng, nên ghi rõ **shape**, **kiểu phần tử**, **stride (theo byte hay theo phần tử)**, **layout liên tiếp hay view**, **quyền sở hữu bộ đệm** và **cách xử lý biên**. Đây là những bất biến của biểu diễn dữ liệu mà thuật toán cần dựa vào.

## 15. Bài tập vận dụng

**Bài 1 — Tính vị trí 2D.** Mảng `A` có `R = 3` hàng, `C = 4` cột. Tính offset của `A[2][1]` theo row-major và column-major. Nếu mỗi phần tử 8 byte, offset byte là bao nhiêu?

**Đáp án gợi ý:** Row-major `2×4+1=9` phần tử, tức `72` byte. Column-major `1×3+2=5` phần tử, tức `40` byte.

**Bài 2 — Khôi phục tọa độ.** Một mảng `4 × 5` lưu row-major. Phần tử ở `p = 13` có tọa độ nào? Nếu bộ đệm ấy lưu column-major thì tọa độ nào?

**Đáp án gợi ý:** Row-major `(13//5, 13%5) = (2,3)`. Column-major `(13%4, 13//4) = (1,3)`.

**Bài 3 — Mảng 3D.** Với shape `(2,3,4)` và tọa độ `(1,0,2)`, tính offset theo hai layout.

**Đáp án gợi ý:** Row-major `14`; column-major `13`. Đây là hai vị trí của cùng tọa độ logic trong hai bộ đệm khác layout.

**Bài 4 — Bước nhảy và padding.** Một hình ảnh có `100` hàng, `3` kênh byte mỗi pixel và `200` pixel mỗi hàng. Mỗi hàng được căn chỉnh để chiếm `640` byte. Địa chỉ pixel tại hàng `i`, cột `j` tính thế nào, nếu các kênh của mỗi pixel được lưu liền nhau?

**Đáp án gợi ý:** `base + 640i + 3j` là địa chỉ byte của kênh đầu tiên của pixel `(i,j)`, với `0≤i<100`, `0≤j<200`. Công thức `base + (200i+j)×3` sai nếu bỏ qua `40` byte padding mỗi hàng.

**Bài 5 — Duyệt và độ phức tạp.** Hai vòng lặp cùng đọc `R×C` phần tử trên một mảng row-major, một cách duyệt theo hàng và một cách duyệt theo cột. Big-O có khác không? Vì sao thời gian chạy có thể khác?

**Đáp án gợi ý:** Đều thăm `RC` phần tử nên `Θ(RC)` theo mô hình truy cập hằng số. Duyệt theo hàng thường truy cập địa chỉ liên tiếp, tận dụng cache tốt hơn; duyệt theo cột có thể nhảy `C` phần tử mỗi lần khi hàng thay đổi.

**Bài 6 — Chuyển vị hay đổi layout?** Cho `[[1,2,3],[4,5,6]]`. Viết: (a) bộ đệm column-major giữ nguyên shape `(2,3)`, (b) ma trận chuyển vị và shape của nó.

**Đáp án gợi ý:** (a) bộ đệm `[1,4,2,5,3,6]`, vẫn là ma trận logic `2×3`; (b) ma trận `[[1,4],[2,5],[3,6]]`, shape `(3,2)`.

## 16. Tổng kết

Mảng nhiều chiều có **tọa độ logic** nhưng bộ nhớ liên tiếp được đánh địa chỉ **một chiều**. Với mảng `R×C` và chỉ số từ `0`, công thức cốt lõi là:

\[
\boxed{\text{row-major: }p=iC+j\qquad\text{column-major: }p=jR+i}.
\]

Với nhiều chiều hơn, row-major cho **chiều cuối** thay đổi nhanh nhất; column-major cho **chiều đầu** thay đổi nhanh nhất. **Stride** mở rộng công thức để diễn tả padding, lát cắt, chuyển vị và các view không liên tiếp. Việc tạo một bộ đệm phẳng mới thường phải chạm tới toàn bộ phần tử, trong khi chỉ **tính offset** là thao tác số học đơn giản.

Chọn layout phù hợp giúp thuật toán khai thác tính cục bộ bộ nhớ và tránh những lần chuyển đổi không cần thiết. Quan trọng nhất là luôn giữ nhất quán **shape, stride, thứ tự lưu trữ, giới hạn chỉ số và quyền sở hữu vùng nhớ**: đó là các điều kiện để thao tác trên mảng vừa **đúng về kết quả** vừa **hiệu quả về thời gian và bộ nhớ**.
