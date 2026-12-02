# Cách tính địa chỉ phần tử trong bộ nhớ liên tiếp

Mảng là cấu trúc dữ liệu nền tảng để hiểu cách máy tính lưu trữ và truy cập các phần tử. Với một **mảng thực sự lưu các phần tử cùng kích thước trong một vùng bộ nhớ liên tiếp**, máy tính có thể tính địa chỉ của phần tử bất kỳ chỉ từ **địa chỉ bắt đầu**, **chỉ số** và **kích thước mỗi phần tử**. Đó là cơ sở của thao tác truy cập theo chỉ số có độ phức tạp `O(1)`.

Bài học thuộc chương **Mảng** trong mô-đun cấu trúc dữ liệu. Khi hiểu cách bố trí địa chỉ, bạn sẽ dễ phân tích sự khác nhau giữa mảng và danh sách liên kết, nhận biết lợi ích của tính cục bộ bộ nhớ, cũng như đánh giá chi phí thời gian, bộ nhớ và các bất biến của những cấu trúc như stack, queue, heap, bảng băm, cây và đồ thị khi chúng được cài đặt trên mảng.

Sau bài này, bạn có thể:

1. Tính địa chỉ phần tử trong mảng một chiều có chỉ số bắt đầu bằng `0` hoặc một cận dưới bất kỳ.
2. Tính địa chỉ trong mảng hai chiều theo **row-major** và **column-major**, rồi mở rộng sang mảng nhiều chiều.
3. Giải thích **stride**, **row pitch**, sự căn chỉnh và vùng đệm ảnh hưởng đến công thức địa chỉ ra sao.
4. Liên hệ công thức với cú pháp truy cập mảng và số học con trỏ trong C, đồng thời phân biệt mảng giá trị với mảng tham chiếu.
5. Phát hiện lỗi chỉ số, sai kích thước phần tử, nhầm kiểu bố trí và những giả định không đúng về bộ nhớ liên tiếp.

## 1. Mô hình bộ nhớ dùng để tính địa chỉ

Trong mô hình thường dùng để giải thích mảng, bộ nhớ là một dãy **byte có địa chỉ**. Một giá trị có thể chiếm nhiều byte liên tiếp; địa chỉ phần tử là địa chỉ byte đầu tiên của vùng chứa giá trị đó.

Giả sử mảng `A` gồm `n` phần tử có cùng kích thước `w` byte, được lưu sát nhau. Gọi `B` là địa chỉ của phần tử đầu tiên, `A[0]`:

```text
Địa chỉ tăng dần ──────────────────────────────────────────────→

 B            B+w          B+2w          B+3w
 │             │             │             │
 ▼             ▼             ▼             ▼
┌─────────────┬─────────────┬─────────────┬─────────────┬─────┐
│    A[0]     │    A[1]     │    A[2]     │    A[3]     │ ... │
└─────────────┴─────────────┴─────────────┴─────────────┴─────┘
      w byte        w byte        w byte        w byte
```

Ta có ba đại lượng cần phân biệt:

| Ký hiệu | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| `B` | Địa chỉ byte đầu của `A[0]` (base address) | Địa chỉ |
| `i` | Chỉ số logic của phần tử | Phần tử, không phải byte |
| `w` | Số byte dành cho một phần tử | Byte/phần tử |
| `n` | Tổng số phần tử của mảng | Phần tử |

Trong một mảng có `n` phần tử kích thước `w`, vùng chứa các phần tử chiếm `n × w` byte. Địa chỉ đầu vùng **ngay sau phần tử cuối** theo mô hình là `B + n × w`; địa chỉ đó không thuộc phần tử nào của mảng.

**Phạm vi giả định:** công thức này áp dụng trực tiếp khi mỗi phần tử có kích thước cố định và được lưu liên tiếp. Trong ngôn ngữ có mảng chứa **tham chiếu tới đối tượng**, chỉ các ô tham chiếu có thể liên tiếp; bản thân đối tượng được tham chiếu có thể nằm ở nơi khác.

## 2. Công thức cho mảng một chiều

Với chỉ số bắt đầu từ `0`, công thức địa chỉ là:

\[
\boxed{\operatorname{ADDR}(A[i]) = B + i\times w}
\]

Lý do: trước `A[i]` có chính xác `i` phần tử, mỗi phần tử dài `w` byte, nên khoảng cách tính bằng byte từ `A[0]` tới `A[i]` là `i × w`.

### Ví dụ: tính địa chỉ của `A[3]`

Một mảng gồm `6` số nguyên, giả sử mỗi số chiếm **4 byte** và `A[0]` có địa chỉ giả định `0x1000`:

```text
n = 6             w = 4 byte
B = 0x1000       i = 3

ADDR(A[3]) = 0x1000 + 3 × 4
           = 0x1000 + 12 (hệ thập phân)
           = 0x100C (hệ thập lục phân)
```

| Phần tử | Offset từ `B` (byte) | Địa chỉ giả định |
| --- | ---: | --- |
| `A[0]` | `0` | `0x1000` |
| `A[1]` | `4` | `0x1004` |
| `A[2]` | `8` | `0x1008` |
| `A[3]` | `12` | `0x100C` |
| `A[4]` | `16` | `0x1010` |
| `A[5]` | `20` | `0x1014` |

Vùng dữ liệu trải từ byte `0x1000` đến hết byte `0x1017`. `0x1018` là vị trí ngay sau vùng dữ liệu, không phải địa chỉ của `A[6]` hợp lệ để đọc hoặc ghi. Với mảng có `n = 6`, chỉ số hợp lệ chỉ là `0` đến `5`.

**Không được mặc định mọi `int` luôn dài 4 byte.** Độ rộng của `int` phụ thuộc nền tảng và triển khai ngôn ngữ. Trong C, dùng `sizeof(int)` hoặc `sizeof A[0]` để lấy kích thước đúng trong môi trường đang chạy.

### Bất biến địa chỉ của mảng

Với mảng phần tử kích thước cố định, các tính chất cốt lõi là:

- `ADDR(A[0]) = B`.
- `ADDR(A[i+1]) - ADDR(A[i]) = w` cho hai phần tử kề nhau hợp lệ.
- `ADDR(A[j]) - ADDR(A[i]) = (j-i) × w` theo đơn vị byte, với `i`, `j` hợp lệ.
- Các phần tử nằm theo thứ tự chỉ số trong một vùng liên tiếp, và không có phần tử ngoài khoảng `[0, n-1]`.

Những tính chất này giải thích cả khả năng truy cập trực tiếp lẫn giới hạn: tính địa chỉ không cần đi qua các phần tử trước đó, nhưng chương trình **phải kiểm tra hoặc bảo đảm chỉ số hợp lệ** trước khi truy cập.

## 3. Nếu chỉ số đầu tiên không phải `0`

Một số ngôn ngữ hoặc mô hình thuật toán cho phép mảng có cận dưới `L`, ví dụ `A[-2]`, `A[-1]`, `A[0]`, `A[1]`, `A[2]`. Khi `B` là địa chỉ của phần tử có chỉ số `L`, ta có:

\[
\boxed{\operatorname{ADDR}(A[i])=B+(i-L)\times w}
\]

Trong đó `L ≤ i ≤ U`, và số phần tử `n = U-L+1`. Việc trừ `L` chuyển **chỉ số logic** sang **vị trí tính từ phần tử đầu**.

Ví dụ: mảng `A[-2..2]` có `w = 8` byte, `ADDR(A[-2]) = 0x2000`:

```text
ADDR(A[1]) = 0x2000 + (1 - (-2)) × 8
           = 0x2000 + 24
           = 0x2018
```

Nếu nhầm `B` là địa chỉ `A[0]`, kết quả sẽ sai. Vì vậy, khi giải bài toán địa chỉ, câu đầu tiên phải hỏi là **"`B` chỉ phần tử nào?"**. Trong mảng C thông thường, cận dưới luôn là `0`.

## 4. C liên hệ công thức với số học con trỏ như thế nào?

Trong C, với mảng `int a[N]`, biểu thức `a + i` dùng **số học con trỏ theo đơn vị phần tử**: C tự nhân `i` với `sizeof(int)` khi xác định địa chỉ. Chương trình không cần tự nhân `i` với số byte rồi ép về `int *` để đọc dữ liệu.

Các biểu thức sau cùng trỏ tới một phần tử `a[i]` khi `i` hợp lệ:

```c
&a[i]
a + i

/* Và giá trị của phần tử: */
a[i]
*(a + i)
```

Chương trình C nhỏ có thể chạy để quan sát:

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int a[] = {10, 20, 30, 40, 50, 60};
    size_t n = sizeof a / sizeof a[0];
    size_t i = 3;

    if (i < n) {
        size_t byte_offset = i * sizeof a[0];

        printf("n = %zu\n", n);
        printf("sizeof a[0] = %zu byte\n", sizeof a[0]);
        printf("Offset A[%zu] = %zu byte\n", i, byte_offset);
        printf("&a[0] = %p\n", (void *)&a[0]);
        printf("&a[%zu] = %p\n", i, (void *)&a[i]);
        printf("a + i = %p\n", (void *)(a + i));
        printf("a[%zu] = %d\n", i, a[i]);
    }

    return 0;
}
```

Địa chỉ `%p` thực tế phụ thuộc cách chương trình được nạp, hệ điều hành và cơ chế phân bổ bộ nhớ; không cần trùng `0x1000` trong ví dụ minh họa. Điểm cần kiểm chứng là `&a[i]` và `a + i` cho cùng địa chỉ, còn `byte_offset` bằng `i × sizeof a[0]`.

**Phân biệt các biểu thức dễ nhầm:**

| Biểu thức | Ý nghĩa |
| --- | --- |
| `a[i]` | Giá trị/phần tử thứ `i`. |
| `&a[i]` | Địa chỉ phần tử thứ `i`. |
| `a + i` | Con trỏ dịch `i` **phần tử**, không phải `i` byte. |
| `sizeof a[0]` | Kích thước một phần tử, tính bằng byte. |
| `sizeof a` | Tổng kích thước đối tượng mảng tại nơi `a` thực sự là mảng, không phải con trỏ. |

Trong tham số hàm khai báo `void f(int a[])`, tham số `a` được điều chỉnh thành con trỏ `int *`; khi đó `sizeof a` là kích thước **con trỏ**, không còn là kích thước cả mảng. Muốn biết số phần tử, thường phải truyền riêng `n`.

**Ranh giới truy cập:** có thể tạo con trỏ `a + n` tới vị trí ngay sau mảng, nhưng không được giải tham chiếu `*(a + n)`. Truy cập `a[-1]` hoặc `a[n]` trên mảng C là hành vi không xác định; phép tính địa chỉ trên giấy không biến truy cập ngoài biên thành hợp lệ.

## 5. Mảng hai chiều: bố trí theo hàng (row-major)

Mảng hai chiều có `R` hàng và `C` cột với phần tử kích thước `w` byte. Trong kiểu **row-major**, toàn bộ phần tử của hàng `0` được lưu trước, rồi đến hàng `1`, và cứ thế:

```text
A có 3 hàng × 4 cột (row-major)

Chỉ số logic:
           c=0     c=1     c=2     c=3
   r=0    A[0,0]  A[0,1]  A[0,2]  A[0,3]
   r=1    A[1,0]  A[1,1]  A[1,2]  A[1,3]
   r=2    A[2,0]  A[2,1]  A[2,2]  A[2,3]

Thứ tự lưu tuyến tính:
A[0,0], A[0,1], A[0,2], A[0,3],
A[1,0], A[1,1], A[1,2], A[1,3],
A[2,0], A[2,1], A[2,2], A[2,3]
```

Muốn tới phần tử `A[r][c]` phải bỏ qua `r` hàng đầy đủ, mỗi hàng có `C` phần tử, rồi thêm `c` phần tử trong hàng hiện tại. Vì thế:

\[
\boxed{\operatorname{ADDR}_{row}(A[r][c])=B+(r\times C+c)\times w}
\]

Trong đó `0 ≤ r < R`, `0 ≤ c < C`, `B` là địa chỉ `A[0][0]`. **Độ dài hàng là `C`**, vì `C` cho biết mỗi lần tăng `r` cần bỏ qua bao nhiêu phần tử; không được thay `C` bằng `R`.

### Ví dụ tính địa chỉ trong ma trận 3 × 4

Giả sử `R=3`, `C=4`, `w=4` byte, `B=0x2000`. Địa chỉ `A[1][2]`:

```text
Vị trí tuyến tính = 1 × 4 + 2 = 6
Offset           = 6 × 4 = 24 byte
Địa chỉ          = 0x2000 + 24 = 0x2018
```

Một số địa chỉ để đối chiếu:

| Phần tử | Vị trí tuyến tính | Offset (byte) | Địa chỉ |
| --- | ---: | ---: | --- |
| `A[0][0]` | `0` | `0` | `0x2000` |
| `A[0][3]` | `3` | `12` | `0x200C` |
| `A[1][0]` | `4` | `16` | `0x2010` |
| `A[1][2]` | `6` | `24` | `0x2018` |
| `A[2][3]` | `11` | `44` | `0x202C` |

Trong C, `int a[3][4]` là **mảng gồm 3 phần tử, mỗi phần tử là một mảng 4 số `int`**. Các hàng được lưu nối tiếp, nên `sizeof a[0] == 4 * sizeof a[0][0]`. Địa chỉ `&a[r][c]` tuân theo thứ tự row-major; chương trình có thể sử dụng nó trực tiếp mà không cần biến đổi thủ công qua con trỏ byte.

```c
#include <stdio.h>
#include <stddef.h>

int main(void) {
    int a[3][4] = {
        { 1,  2,  3,  4},
        { 5,  6,  7,  8},
        { 9, 10, 11, 12}
    };

    size_t r = 1, c = 2;
    size_t cols = sizeof a[0] / sizeof a[0][0];
    size_t ordinal = r * cols + c;
    size_t offset_bytes = ordinal * sizeof a[0][0];

    printf("a[%zu][%zu] = %d\n", r, c, a[r][c]);
    printf("Thu tu trong bo nho: %zu\n", ordinal);
    printf("Offset: %zu byte\n", offset_bytes);
    printf("Dia chi phan tu: %p\n", (void *)&a[r][c]);

    /* Truy cập qua con trỏ tới một HÀNG 4 phần tử. */
    int (*rows)[4] = a;
    printf("Gia tri qua rows: %d\n", rows[r][c]);
    return 0;
}
```

`int (*rows)[4]` là con trỏ tới hàng có 4 số nguyên; nó khác hoàn toàn kiểu `int **`. Cả hai không thể được thay cho nhau để biểu diễn tùy ý một mảng C `int[3][4]`.

## 6. Mảng hai chiều: bố trí theo cột (column-major)

Trong kiểu **column-major**, tất cả phần tử cột `0` được lưu trước, tiếp theo là cột `1`, rồi tới các cột khác:

```text
A có 3 hàng × 4 cột (column-major)

Thứ tự lưu tuyến tính:
A[0,0], A[1,0], A[2,0],
A[0,1], A[1,1], A[2,1],
A[0,2], A[1,2], A[2,2],
A[0,3], A[1,3], A[2,3]
```

Muốn tới `A[r][c]` phải bỏ qua `c` cột đầy đủ, mỗi cột có `R` phần tử, rồi thêm `r` phần tử:

\[
\boxed{\operatorname{ADDR}_{col}(A[r][c])=B+(c\times R+r)\times w}
\]

Với cùng `R=3`, `C=4`, `w=4`, `B=0x2000` và phần tử `A[1][2]`:

```text
Vị trí tuyến tính = 2 × 3 + 1 = 7
Offset           = 7 × 4 = 28 byte
Địa chỉ          = 0x2000 + 28 = 0x201C
```

Địa chỉ này **khác `0x2018` của row-major** dù ma trận logic giống hệt. Sự khác nhau không nằm ở giá trị phần tử mà nằm ở **quy tắc sắp các phần tử vào bộ nhớ**.

| Tiêu chí | Row-major | Column-major |
| --- | --- | --- |
| Đơn vị liên tiếp theo chiều nhỏ nhất | Các cột trong cùng hàng | Các hàng trong cùng cột |
| Vị trí tuyến tính của `A[r][c]` | `r × C + c` | `c × R + r` |
| Tăng `c` thêm 1 | Dịch `w` byte | Dịch `R × w` byte |
| Tăng `r` thêm 1 | Dịch `C × w` byte | Dịch `w` byte |
| Ví dụ thông dụng | Mảng nhiều chiều trong C | Mảng Fortran; một số cấu hình thư viện số |

Các công thức trên mô tả **mảng phần tử cùng kích thước, được lưu sát nhau**, với cận chỉ số bằng `0`. Không nên suy ra thư viện hoặc ngôn ngữ bất kỳ luôn dùng một thứ tự cố định: cần kiểm tra quy ước lưu trữ của đối tượng cụ thể.

### Nếu hàng và cột có cận dưới khác `0`

Giả sử hàng bắt đầu ở `L_r`, cột bắt đầu ở `L_c`, có `R` hàng và `C` cột, `B = ADDR(A[L_r][L_c])`. Khi đó:

\[
\operatorname{ADDR}_{row}(A[r][c])
= B + \big((r-L_r)\times C+(c-L_c)\big)\times w
\]

\[
\operatorname{ADDR}_{col}(A[r][c])
= B + \big((c-L_c)\times R+(r-L_r)\big)\times w
\]

Việc trừ cận dưới cần được thực hiện cho **cả hai chỉ số**. Chỉ một sai lệch ở cận dưới cũng khiến địa chỉ tính được đi sang phần tử khác.

## 7. Mảng ba chiều và tổng quát nhiều chiều

Với mảng `A[D][R][C]` có ba chiều theo thứ tự **tầng – hàng – cột**, lưu row-major liên tiếp, phần tử `A[d][r][c]` có vị trí tuyến tính:

\[
k = d\times (R\times C)+r\times C+c
\]

Do đó:

\[
\boxed{\operatorname{ADDR}(A[d][r][c])=B+\big((d\times R+r)\times C+c\big)\times w}
\]

Ví dụ mảng `2 × 3 × 4`, `w = 2` byte. `A[1][2][3]` có vị trí `1×12 + 2×4 + 3 = 23`, nên cách `A[0][0][0]` đúng `46` byte. Đây là phần tử cuối của tổng cộng `2×3×4 = 24` phần tử.

Trong column-major với cùng thứ tự chiều `D, R, C`, chiều đầu tiên thay đổi nhanh nhất:

\[
\operatorname{ADDR}_{col}(A[d][r][c])
=B+\big(d+D\times(r+R\times c)\big)\times w
\]

### Công thức row-major tổng quát cho `k` chiều

Với kích thước các chiều `n_0, n_1, ..., n_{k-1}` và các chỉ số `i_0, i_1, ..., i_{k-1}` đều bắt đầu từ `0`, vị trí tuyến tính là:

\[
\operatorname{index} = \sum_{j=0}^{k-1}
\left(i_j \prod_{t=j+1}^{k-1}n_t\right)
\]

Tích rỗng của chiều cuối được hiểu bằng `1`. Địa chỉ byte bằng `B + index × w`. Với các cận dưới khác `0`, thay từng `i_j` bằng `i_j - L_j`.

Trong thực hành, thay vì ghi một công thức tổng dài, ta thường dùng dạng **Horner** để tuyến tính hóa chỉ số và giảm lỗi:

```text
Mảng 3 chiều [D][R][C]:
index = ((d * R) + r) * C + c

Mảng 4 chiều [A][B][C][D]:
index = (((i * B) + j) * C + k) * D + l
```

Điểm quan trọng là chiều **thay đổi nhanh nhất trong bộ nhớ** có bước dịch nhỏ nhất.

## 8. Stride: mô hình tổng quát hơn phép nhân với `w`

**Stride** là số byte mà địa chỉ thay đổi khi một chỉ số tăng thêm `1` và các chỉ số khác giữ nguyên. Với mảng 2D, gọi `s_r` là stride theo hàng, `s_c` là stride theo cột:

\[
\boxed{\operatorname{ADDR}(A[r][c])=B+r\times s_r+c\times s_c}
\]

Đây là công thức **theo đơn vị byte** và giả định `B` trỏ tới phần tử logic `A[0][0]`. Với mảng lưu liên tiếp thông thường:

| Kiểu bố trí | `s_r` | `s_c` |
| --- | --- | --- |
| Row-major, `C` cột | `C × w` | `w` |
| Column-major, `R` hàng | `w` | `R × w` |

### Ví dụ có đệm cuối mỗi hàng (row pitch)

Giả sử mỗi hàng logic có `3` pixel, mỗi pixel dài `4` byte, nhưng một hệ thống ảnh yêu cầu **mỗi hàng vật lý dài 16 byte** vì có vùng đệm:

```text
Hàng 0: [p00:4 B][p01:4 B][p02:4 B][đệm:4 B]
Hàng 1: [p10:4 B][p11:4 B][p12:4 B][đệm:4 B]
                                  tổng 16 B/hàng
```

Lúc này `s_r = 16`, `s_c = 4`. Với `B=0x3000`, địa chỉ pixel `A[1][2]`:

```text
ADDR(A[1][2]) = 0x3000 + 1×16 + 2×4
              = 0x3000 + 24
              = 0x3018
```

Nếu dùng công thức row-major không đệm `B + (1×3+2)×4`, kết quả sẽ là `0x3014` và **sai 4 byte**. Vì thế, với ảnh, tensor, vùng nhớ thiết bị hoặc cấu trúc dữ liệu có padding, cần dùng **stride thực tế** do API cung cấp.

**Cần phân biệt:** một mảng C khai báo `int a[R][C]` có các hàng mảng con nối tiếp với `sizeof a[0] = C × sizeof a[0][0]`; phần đệm giữa các hàng ở ví dụ ảnh xuất hiện vì **định dạng hoặc API biểu diễn riêng**, không phải vì C tự chèn một hàng đệm bí mật vào mảng thông thường.

### View, slice và bước nhảy lớn hơn 1

Một *view* có thể tham chiếu dữ liệu gốc mà không sao chép. Ví dụ, lấy mỗi cột thứ hai trong một ma trận row-major có 6 cột, `w=4` byte:

```text
Ma trận gốc (stride hàng 24 B, stride cột 4 B)
Chọn các cột gốc: 0, 2, 4

View mới có:
  stride hàng = 24 byte
  stride cột  = 8 byte
```

Các phần tử của view không liên tiếp dù chúng có thể được truy cập bằng cú pháp hai chỉ số. Một số hệ thống còn hỗ trợ stride âm để duyệt đảo chiều; khi đó địa chỉ gốc của view phải được điều chỉnh phù hợp để mọi truy cập hợp lệ vẫn nằm trong vùng dữ liệu được cấp phát.

**Không phải mọi lát cắt đều liên tiếp**, và không phải mọi tensor hỗ trợ chỉ số `A[r][c]` đều có địa chỉ `B+(r×C+c)×w`.

## 9. Kích thước phần tử, căn chỉnh và biểu diễn gián tiếp

### Phần tử có kích thước cố định không nhất thiết bằng tổng kích thước trường

Với một mảng các `struct` trong C, phần tử cũng được lưu liền nhau. Tuy nhiên, một `struct` có thể chứa **byte đệm (padding)** để bảo đảm căn chỉnh trường và phần tử kế tiếp.

```c
#include <stddef.h>

struct Record {
    char tag;
    int value;
};

struct Record data[10];

/* Khoảng cách byte giữa data[i] và data[i+1]
   chính là sizeof(struct Record), có thể lớn hơn
   sizeof(char) + sizeof(int). */

/* offsetof(struct Record, value) cho offset của trường value. */
```

Do vậy, công thức đúng cho mảng bản ghi là:

\[
\operatorname{ADDR}(data[i])=B+i\times\operatorname{sizeof}(\texttt{struct Record})
\]

Và địa chỉ trường `value` trong bản ghi thứ `i` là địa chỉ bản ghi cộng `offsetof(struct Record, value)` byte. Không tự đoán padding hay căn chỉnh từ một máy rồi áp dụng cho mọi nền tảng.

### Mảng con trỏ và mảng đối tượng

```c
int values[3] = {10, 20, 30};  /* ba giá trị int liền nhau */
int *ptrs[3];                  /* ba con trỏ liền nhau */
```

Với `values`, `w = sizeof(int)`; còn với `ptrs`, `w = sizeof(int *)`. Việc `ptrs[i]` nằm kề `ptrs[i+1]` **không nói gì** về vị trí của `*ptrs[i]` và `*ptrs[i+1]`. Các con trỏ có thể trỏ tới những đối tượng hoàn toàn khác nhau, hoặc chưa được khởi tạo nếu chưa gán giá trị cho chúng.

Tương tự, `list` trong Python lưu một dãy **tham chiếu tới các đối tượng**. Truy cập phần tử theo chỉ số vẫn thường có thời gian `O(1)`, nhưng các đối tượng Python không bắt buộc nằm liên tiếp như các số nguyên trong mảng C. Một danh sách các chuỗi có độ dài khác nhau càng không thể tính địa chỉ ký tự của mọi chuỗi bằng một `w` cố định.

### Giá trị có độ dài biến đổi

Một vùng byte chứa các bản ghi độ dài khác nhau có thể vẫn liên tiếp, nhưng nếu bản ghi `i` dài `w_i` byte thì địa chỉ bắt đầu bản ghi thứ `k` là:

\[
B+\sum_{i=0}^{k-1}w_i
\]

Không thể thay tổng đó bằng `k×w` nếu không có kích thước `w` chung. Muốn truy cập bản ghi bất kỳ nhanh, hệ thống thường lưu **bảng offset** hoặc chỉ mục phụ. Đây là ví dụ cho thấy bố trí byte liên tiếp **chưa đủ** để bảo đảm truy cập ngẫu nhiên `O(1)` nếu vị trí phần tử không tính được bằng công thức cố định.

## 10. Công thức địa chỉ có liên quan gì tới độ phức tạp?

Với mảng lưu phần tử kích thước cố định, để lấy `A[i]` chương trình chỉ cần một số hữu hạn phép cộng/nhân hoặc biến đổi địa chỉ, **không phải lần theo `i` phần tử trước đó**. Trong mô hình RAM với từ máy đủ lớn và phép tính địa chỉ chi phí hằng, truy cập theo chỉ số là `O(1)`.

Tuy nhiên, cần tách ba câu hỏi:

| Câu hỏi | Kết luận |
| --- | --- |
| Tính offset của `A[i]` cần bao nhiêu thao tác theo `n`? | `O(1)` với phần tử cố định và số chiều cố định. |
| Đọc byte tại địa chỉ đó mất bao lâu trên CPU thật? | Phụ thuộc cache hit/miss, TLB, bộ nhớ chính, tranh chấp và nhiều yếu tố phần cứng. |
| Chèn phần tử vào giữa mảng có nhanh `O(1)` vì tính được địa chỉ không? | Không. Các phần tử phía sau thường phải dịch, nên mất `O(n)` trong trường hợp xấu. |

### Tính cục bộ bộ nhớ

Khi duyệt `A[0]`, `A[1]`, `A[2]`, ... trên mảng chứa giá trị trực tiếp, các địa chỉ kề nhau. CPU có thể sử dụng nhiều phần tử trong cùng một **cache line** và dự đoán dữ liệu sắp đọc, nhờ vậy duyệt tuần tự thường hiệu quả.

Với ma trận row-major, duyệt cột ở vòng trong thường thuận lợi:

```c
for (size_t r = 0; r < R; ++r) {
    for (size_t c = 0; c < C; ++c) {
        use(a[r][c]);  /* Các cột kề nhau trong một hàng. */
    }
}
```

Nếu đảo vòng lặp thành cột ngoài, hàng trong, bước dịch giữa hai lần truy cập kế tiếp thường là `C × w` byte, có thể làm giảm tính cục bộ. Hai kiểu duyệt vẫn đọc `R×C` phần tử (`Θ(RC)`), nhưng thời gian thực tế có thể khác. `use` ở đây là hàm minh họa, không phải hàm có sẵn của C; cần định nghĩa khi đưa đoạn mã vào chương trình.

### Mảng động có thể đổi địa chỉ gốc

Một mảng động giữ hai số thường gặp: `size` (số phần tử đang dùng) và `capacity` (số phần tử có thể chứa trước khi phải mở rộng). Khi `size` đạt `capacity`, một thao tác thêm có thể phải cấp phát vùng lớn hơn và sao chép dữ liệu, khiến **địa chỉ gốc `B` thay đổi**. Công thức `B + i×w` vẫn đúng trong **vùng mảng hiện tại**, nhưng không được dùng địa chỉ cũ sau khi vùng cũ không còn hợp lệ.

Ví dụ, trong C, `realloc` thành công làm con trỏ cũ trở nên không hợp lệ để tiếp tục sử dụng, kể cả nếu giá trị địa chỉ mới trông giống trước. Trong các ngôn ngữ cấp cao, cơ chế quản lý vùng nhớ có thể khác; điều quan trọng là không suy ra tính ổn định của địa chỉ từ khả năng truy cập theo chỉ số.

### Lưu ý về địa chỉ ảo và số học vượt giới hạn

Các địa chỉ như `0x1000` hoặc `0x2000` trong bài chỉ là ví dụ mô hình. Chương trình người dùng thường thao tác trên **địa chỉ ảo**; cách ánh xạ sang RAM vật lý do hệ điều hành và phần cứng quản lý. Tính liên tiếp theo địa chỉ ảo không có nghĩa các trang RAM vật lý bắt buộc cũng nằm kề nhau.

Khi tính `n×w` hoặc `i×w`, cần tránh **tràn số nguyên**. Trong C, nếu dùng `size_t`, phép nhân có thể tràn theo modulo và tạo kích thước cấp phát nhỏ hơn dự kiến; các hệ thống cấp phát an toàn nên kiểm tra giới hạn trước phép nhân. Công thức toán học đúng không thay thế việc kiểm tra khả năng biểu diễn kết quả trong kiểu số của chương trình.

## 11. Quy trình giải bài toán tính địa chỉ

Bạn có thể làm theo sáu bước sau:

1. **Xác định địa chỉ gốc `B`:** địa chỉ phần tử đầu tiên hay một phần tử khác? Đó là địa chỉ giả định hay địa chỉ thực do chương trình cung cấp?
2. **Xác định đơn vị byte:** kích thước phần tử là `w` hay `sizeof` kiểu thực tế? Bài toán có padding, stride hay con trỏ gián tiếp không?
3. **Xác định kích thước và cận:** một chiều `n`, hai chiều `R×C`, nhiều chiều `n_0×...×n_{k-1}`; các chỉ số bắt đầu bằng bao nhiêu?
4. **Xác định kiểu bố trí:** row-major, column-major hoặc stride do hệ thống cung cấp.
5. **Tính vị trí tuyến tính hoặc offset byte:** áp dụng đúng công thức, kiểm tra chỉ số trong phạm vi và kết quả số học không tràn.
6. **Cộng vào địa chỉ gốc và đối chiếu:** kiểm tra địa chỉ tăng bao nhiêu giữa các phần tử liền kề, liệu địa chỉ có nằm trong vùng dữ liệu hợp lệ hay không.

Một lỗi phổ biến là dùng đúng phép nhân nhưng **sai đại lượng**: lấy số hàng `R` thay vì số cột `C` trong row-major, lấy chỉ số thay vì offset byte, hoặc coi `B` là địa chỉ của `A[0]` trong khi đề bài nói `B` thuộc phần tử có cận dưới khác `0`.

## 12. Bài tập tự kiểm tra

### Bài 1 — Mảng một chiều

Mảng `A` có `10` phần tử, mỗi phần tử `8` byte, `ADDR(A[0])=0x4000`. Tính `ADDR(A[7])`. Chỉ số `10` có hợp lệ để đọc dữ liệu không?

**Đáp án:** offset `7×8=56` byte (`0x38`), nên địa chỉ `0x4038`. Chỉ số `10` không hợp lệ; chỉ số hợp lệ là `0..9`.

### Bài 2 — Mảng có cận dưới khác `0`

Mảng `A[5..12]` gồm các phần tử `2` byte. Địa chỉ `A[5]` là `1000` (hệ thập phân). Tính địa chỉ `A[9]`.

**Đáp án:** `1000 + (9-5)×2 = 1008` (hệ thập phân).

### Bài 3 — Row-major và column-major

Ma trận `A` có `4` hàng, `5` cột, mỗi phần tử `4` byte, `B=0x5000`. Tính offset byte của `A[2][3]` cho cả hai kiểu bố trí.

**Đáp án:** row-major: `(2×5+3)×4=52` byte. Column-major: `(3×4+2)×4=56` byte. Địa chỉ tương ứng là `0x5034` và `0x5038`.

### Bài 4 — Row pitch có padding

Một ảnh có `5` pixel mỗi hàng, mỗi pixel dài `3` byte nhưng `row_pitch = 16` byte. `B=0x6000`. Tính địa chỉ pixel `(r=2, c=4)`.

**Đáp án:** `0x6000 + 2×16 + 4×3 = 0x6000 + 44 = 0x602C`. Nếu dùng `5×3=15` làm stride hàng, địa chỉ sẽ sai vì đã bỏ qua byte đệm.

### Bài 5 — Con trỏ và kích thước phần tử

Trong C có `double a[20]`. Vì sao `a + 3` thường không tăng địa chỉ đúng `3` byte? Khi truyền `a` vào hàm nhận `double *p`, tại sao `sizeof p / sizeof p[0]` không phải cách xác định số phần tử của mảng gốc?

**Đáp án:** `a + 3` tăng theo **ba phần tử `double`**, tức `3×sizeof(double)` byte. Trong hàm, `p` chỉ là một con trỏ, nên `sizeof p` là kích thước con trỏ, không phải tổng số byte của mảng `a`; cần truyền độ dài riêng.

### Bài 6 — Ba chiều và phạm vi

Mảng row-major `A[2][3][4]`, mỗi phần tử `2` byte, địa chỉ gốc `B=10000` (hệ thập phân). Tính `ADDR(A[1][1][2])`.

**Đáp án:** `index = (1×3+1)×4+2 = 18`, offset `18×2=36`, địa chỉ `10036` (hệ thập phân). Có tổng cộng `24` phần tử, nên chỉ số `(1,1,2)` nằm trong phạm vi hợp lệ.

---

**Ghi nhớ:** Đối với mảng có các phần tử kích thước cố định được lưu liên tiếp, **địa chỉ = địa chỉ gốc + offset byte**. Mảng một chiều dùng `i×w`; mảng hai chiều row-major dùng `(r×C+c)×w`, column-major dùng `(c×R+r)×w`; biểu diễn tổng quát dùng **stride theo từng chiều**. Hãy luôn xác định đúng cận chỉ số, kích thước phần tử, quy tắc bố trí và vùng nhớ hợp lệ trước khi tính hoặc truy cập địa chỉ.
