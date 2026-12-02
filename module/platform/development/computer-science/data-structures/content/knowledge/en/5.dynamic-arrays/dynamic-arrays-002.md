# Biểu diễn mảng động bằng bộ đệm, kích thước và dung lượng

Một **mảng động** (*dynamic array*) lưu các phần tử theo chỉ số trong một vùng nhớ liên tiếp, giống mảng thông thường, nhưng có thể **tăng sức chứa** khi cần thêm phần tử. Để làm điều đó, cấu trúc thường quản lý ba thành phần: **bộ đệm** (*buffer*), **kích thước** (*size*) và **dung lượng** (*capacity*). Hiểu đúng ba thành phần là chìa khóa để giải thích vì sao truy cập theo chỉ số nhanh, thêm cuối thường nhanh nhưng đôi khi tốn kém, còn chèn giữa vẫn phải dịch phần tử.

Đây là bài thuộc chương **Mảng động** trong mô-đun cấu trúc dữ liệu. Các nguyên tắc về bất biến, thao tác và chi phí thời gian/bộ nhớ của mảng động cũng giúp bạn hiểu việc cài đặt stack, queue vòng, heap hoặc các bảng lưu phần tử trong những cấu trúc dữ liệu khác. Mảng động không thay thế bảng băm, cây hay đồ thị: nó là **một kiểu biểu diễn** có thế mạnh riêng, cần được lựa chọn theo bài toán.

Sau bài này, bạn có thể:

1. Phân biệt chính xác **số phần tử đang có** với **số vị trí đã cấp phát**.
2. Vẽ trạng thái bộ đệm trước và sau khi `append`, `remove`, `reserve` hoặc mở rộng.
3. Nêu bất biến `0 ≤ size ≤ capacity` và các quy tắc giữ trạng thái hợp lệ.
4. Giải thích chi phí `O(1)` khấu hao của thêm cuối với chính sách tăng dung lượng theo cấp số nhân.
5. Cài đặt mô hình mảng động đơn giản, xử lý lỗi cấp phát và biết khi nào tham chiếu vào vùng đệm không còn hợp lệ.

## 1. Ba thành phần của mảng động

Một biểu diễn điển hình có dạng:

```text
DynamicArray<T>
├── buffer:  vùng nhớ chứa các ô phần tử kiểu T
├── size:    số phần tử logic đang tồn tại
└── capacity: số ô phần tử đã được cấp phát trong buffer
```

Giả sử mảng động lưu các số nguyên `[12, 25, 8]`, với `size = 3` và `capacity = 5`:

```text
                   Các ô đã cấp phát trong buffer
                 ┌──────┬──────┬──────┬──────┬──────┐
Chỉ số:          │  0   │  1   │  2   │  3   │  4   │
                 ├──────┼──────┼──────┼──────┼──────┤
buffer:          │  12  │  25  │  8   │  --  │  --  │
                 └──────┴──────┴──────┴──────┴──────┘
                   ▲                  ▲             ▲
                   └── size = 3 ─────┘             │
                   └────── capacity = 5 ───────────┘

Các ô [0, 3)  : phần tử hợp lệ của mảng động
Các ô [3, 5)  : vùng dung lượng dự phòng
```

Các dấu `--` chỉ **vị trí dự phòng**, không có nghĩa chúng chứa số `0` hoặc một giá trị hợp lệ. Với bộ đệm cấp phát thô trong C, các ô chưa được khởi tạo có thể có dữ liệu không xác định; với mảng lưu đối tượng, các vị trí dự phòng có thể chưa có đối tượng được xây dựng.

| Thành phần | Ý nghĩa | Ví dụ trên |
| --- | --- | --- |
| **`buffer`** | Vùng lưu các ô phần tử, thường là dãy địa chỉ liền nhau | Năm ô liên tiếp |
| **`size`** | Số phần tử ứng dụng được phép truy cập, đánh chỉ số `0` đến `size - 1` | `3` |
| **`capacity`** | Số ô tối đa có thể sử dụng **mà chưa cần cấp phát lại bộ đệm** | `5` |
| **`capacity - size`** | Số ô còn trống để thêm phần tử | `2` |

Nếu mỗi ô có kích thước `w` byte và bộ đệm lưu trực tiếp các giá trị kiểu cố định, **dung lượng dành cho các ô** là `capacity × w` byte, còn phần tương ứng với các phần tử logic là `size × w` byte. Tổng bộ nhớ thực tế có thể còn gồm metadata, padding, thông tin bộ cấp phát và đối tượng nằm ngoài vùng buffer.

### Mảng động khác gì mảng có độ dài cố định?

Một mảng cố định đã cấp đúng `n` ô thường không tự tăng kích thước khi thêm phần tử. Mảng động lưu thêm `size` và `capacity` để quyết định **khi nào có thể thêm tại chỗ** và **khi nào phải tạo vùng chứa lớn hơn**. Dù kích thước logic có thể thay đổi, bộ đệm tại từng thời điểm vẫn là một khối liên tiếp có sức chứa hữu hạn.

**Không đồng nhất `size` với `capacity`:**

- `size = 3`, `capacity = 5`: có ba phần tử, còn hai ô dự phòng.
- `size = 5`, `capacity = 5`: bộ đệm đầy; thêm phần tử tiếp theo cần tăng dung lượng.
- `size = 0`, `capacity = 5`: mảng logic rỗng, nhưng có thể giữ sẵn bộ đệm để dùng lại.
- `size = 0`, `capacity = 0`: trạng thái khởi tạo rỗng phổ biến; bộ đệm có thể chưa được cấp phát.

## 2. Bất biến của bộ đệm, kích thước và dung lượng

**Bất biến** là điều kiện phải đúng trước và sau mỗi thao tác công khai thành công. Với mảng động, những điều kiện chính gồm:

\[
\boxed{0 \le \text{size} \le \text{capacity}}
\]

1. **Phạm vi hợp lệ:** chỉ các chỉ số `0 ≤ i < size` mới đại diện cho phần tử logic có thể đọc, sửa hoặc xóa.
2. **Bộ đệm đủ chỗ:** nếu `capacity > 0`, vùng lưu phần tử phải chứa được ít nhất `capacity` ô theo cách cài đặt; nếu `capacity = 0`, `size` bắt buộc bằng `0`.
3. **Các phần tử đang tồn tại được khởi tạo:** phần đầu `buffer[0..size-1]` chứa các phần tử hợp lệ; phần sau chưa thuộc mảng logic.
4. **Thứ tự phần tử được giữ:** thêm ở cuối không thay đổi thứ tự những phần tử đã có; chèn/xóa phải dịch các phần tử đúng vị trí.
5. **Metadata đồng bộ với bộ đệm:** không được tăng `capacity` khi cấp phát thất bại; không được tăng `size` trước khi đã bảo đảm ô mới có thể sử dụng.

Ví dụ, trạng thái `size = 7`, `capacity = 5` là **không hợp lệ**: nó khẳng định có bảy phần tử logic trong bộ đệm chỉ đủ năm ô. Trạng thái `size = 3`, `capacity = 5` nhưng `buffer` không trỏ tới vùng nhớ có thể sử dụng cũng không hợp lệ.

Một lỗi khác tinh vi hơn: sau khi xóa phần tử ở giữa, mã giảm `size` nhưng **không dịch phần tử phía sau**. Bất biến số lượng vẫn đúng, song dữ liệu logic và thứ tự mong đợi đã sai. Bởi vậy, bất biến liên quan cả **metadata** lẫn **nội dung và thứ tự phần tử**.

## 3. Thêm cuối khi vẫn còn dung lượng

Giả sử đang có `size = 3`, `capacity = 5`, phần tử mới là `40`. Vì `size < capacity`, ô `buffer[3]` còn trống:

```text
Trước append(40):
size=3, capacity=5
┌────┬────┬────┬────┬────┐
│ 12 │ 25 │  8 │ -- │ -- │
└────┴────┴────┴────┴────┘

Ghi buffer[size] = 40, sau đó tăng size:
size=4, capacity=5
┌────┬────┬────┬────┬────┐
│ 12 │ 25 │  8 │ 40 │ -- │
└────┴────┴────┴────┴────┘
```

Mô hình thuật toán:

```text
append(x):
    if size == capacity:
        grow_buffer()
    buffer[size] = x
    size = size + 1
```

Ở trường hợp **không mở rộng**, số thao tác không phụ thuộc vào số phần tử đang có: kiểm tra sức chứa, ghi một ô và tăng biến đếm. Vì vậy, thời gian thường là **`O(1)`** theo số phần tử, giả định sao chép/di chuyển một phần tử có chi phí hằng số. Với phần tử là đối tượng phức tạp, phải tính cả chi phí xây dựng hoặc sao chép đối tượng.

**Tiền điều kiện:** phần tử có kiểu hợp lệ và bộ đệm ở trạng thái nhất quán. **Hậu điều kiện:** `size` tăng một, phần tử mới ở chỉ số cũ `size`, các phần tử cũ không đổi thứ tự, `capacity` giữ nguyên nếu chưa đầy.

## 4. Điều gì xảy ra khi bộ đệm đầy?

Khi `size == capacity`, không có ô trống để ghi phần tử mới. Một cách triển khai phổ biến là **cấp phát bộ đệm lớn hơn, chuyển các phần tử đang có sang bộ đệm mới, rồi cập nhật metadata**.

Ví dụ, bộ đệm đầy với bốn phần tử và được tăng gấp đôi lên tám ô:

```text
Ban đầu: size=4, capacity=4
buffer cũ:  [ 12 ][ 25 ][  8 ][ 40 ]

1. Cấp phát vùng mới capacity=8
buffer mới: [ -- ][ -- ][ -- ][ -- ][ -- ][ -- ][ -- ][ -- ]

2. Sao chép/di chuyển 4 phần tử
buffer mới: [ 12 ][ 25 ][  8 ][ 40 ][ -- ][ -- ][ -- ][ -- ]

3. Thêm 55 vào ô số 4; size tăng thành 5
buffer mới: [ 12 ][ 25 ][  8 ][ 40 ][ 55 ][ -- ][ -- ][ -- ]

Kết thúc: size=5, capacity=8
```

Khi mở rộng, có thể xảy ra các bước:

1. Tính dung lượng mới theo **chính sách tăng trưởng** (ví dụ gấp đôi hoặc nhân khoảng `1,5`).
2. Kiểm tra nhân `new_capacity × sizeof(T)` có tràn số nguyên không, đồng thời xử lý trường hợp không đủ bộ nhớ.
3. Cấp phát bộ đệm mới đủ sức chứa.
4. Sao chép hoặc di chuyển `size` phần tử đang có theo thứ tự cũ.
5. Khi các bước chuẩn bị thành công, thay bộ đệm cũ bằng bộ đệm mới, cập nhật `capacity`, rồi chèn phần tử mới và tăng `size`.

Đây là mô hình khái niệm. Trong C, `realloc` có thể mở rộng vùng hiện tại hoặc chuyển sang vùng khác và sao chép dữ liệu; chương trình không được dựa vào việc con trỏ sẽ giữ nguyên. Trong ngôn ngữ có đối tượng cần khởi tạo/hủy, các bước di chuyển, xử lý ngoại lệ và giải phóng vùng cũ phải bảo đảm không rò rỉ và không làm mất đối tượng.

### Ví dụ chuỗi tăng trưởng

Giả sử mảng khởi đầu `size=0`, `capacity=0`; lần thêm đầu cấp `4` ô; các lần mở rộng tiếp theo gấp đôi dung lượng.

| Thao tác | `size` sau thao tác | `capacity` sau thao tác | Có phải chuyển phần tử cũ? |
| --- | ---: | ---: | --- |
| Khởi tạo | `0` | `0` | Không |
| `append(10)` | `1` | `4` | Không có phần tử cũ |
| `append(20)` | `2` | `4` | Không |
| `append(30)` | `3` | `4` | Không |
| `append(40)` | `4` | `4` | Không |
| `append(50)` | `5` | `8` | Có: bốn phần tử |
| `append(60)` | `6` | `8` | Không |
| `pop_back()` | `5` | `8` | Thường không thu nhỏ ngay |
| `reserve(12)` | `5` | `16` | Có thể phải chuyển năm phần tử |

Ở hàng `reserve(12)`, **chính sách gấp đôi** lần lượt xét `8 → 16`, nên có thể cấp 16 ô dù chỉ yêu cầu ít nhất 12. Đây là **ví dụ về một chính sách**, không phải quy tắc của mọi thư viện.

## 5. Vì sao `append` là `O(1)` khấu hao?

Một lần thêm cuối đúng lúc bộ đệm đầy có thể phải chuyển toàn bộ `n` phần tử cũ, nên thời gian **trường hợp xấu của một lần `append` là `O(n)`**. Tuy nhiên, khi dung lượng tăng theo tỉ lệ cố định lớn hơn `1` (ví dụ gấp đôi), các lần mở rộng ngày càng thưa.

Giả sử dung lượng lần đầu là `1` và sau đó gấp đôi:

```text
Các mức dung lượng: 1 → 2 → 4 → 8 → 16 → ...

Số phần tử phải chuyển mỗi lần tăng:
                       1 + 2 + 4 + 8 + ...
```

Sau khi thực hiện `n` lần thêm, tổng số phần tử đã phải di chuyển ở **các lần tăng dung lượng** nhỏ hơn `2n` với cách tăng gấp đôi này. Cộng với `n` lần ghi phần tử mới, tổng lượng thao tác là **`O(n)`** cho cả chuỗi `n` lần thêm.

\[
T(n)=\underbrace{n}_{\text{ghi phần tử mới}}
    +\underbrace{(1+2+4+\dots)}_{\text{sao chép khi mở rộng}}
    =O(n)
\]

Chia tổng chi phí cho `n` lần thêm, ta có **`O(1)` khấu hao** (*amortized*) cho một lần `append`. Khấu hao là bảo đảm trên **một chuỗi thao tác**, không phải dự đoán xác suất về thời gian của một lần ngẫu nhiên.

| Phép toán thêm cuối | Chi phí theo `n` (phần tử cố định) | Giải thích |
| --- | --- | --- |
| `append` khi còn ô trống | `O(1)` | Ghi vào `buffer[size]`. |
| `append` làm tăng dung lượng | `O(n)` | Có thể phải sao chép/di chuyển `n` phần tử. |
| Mỗi `append` trong chuỗi nhiều lần thêm, tăng dung lượng theo tỉ lệ | `O(1)` **khấu hao** | Chi phí chuyển phần tử được phân bổ cho nhiều lần thêm. |

### Tại sao chỉ tăng thêm một ô là kém hiệu quả?

Nếu mỗi lần đầy ta chỉ cấp thêm **một ô**, lần thêm thứ hai phải chuyển một phần tử, lần thứ ba chuyển hai phần tử, ... Với `n` phần tử, số phần tử được chuyển có thể lên đến:

\[
1+2+\cdots +(n-1)=\frac{n(n-1)}{2}=\Theta(n^2)
\]

Như vậy, `n` lần thêm có thể tốn `Θ(n²)` công việc, trung bình khấu hao `Θ(n)` cho mỗi lần, dưới mô hình phải sao chép khi tăng sức chứa. Đây là lý do mảng động thường tăng dung lượng **theo tỉ lệ**, dù chính sách cụ thể khác nhau giữa các triển khai.

## 6. Dung lượng dự phòng đổi lấy hiệu năng

Mở rộng gấp đôi làm giảm số lần cấp phát và sao chép, nhưng có thể dành ra nhiều ô chưa dùng. Với mảng vừa tăng từ 8 lên 16 ô để chứa phần tử thứ 9, ta có `size=9`, `capacity=16`; **7 ô** đang dự phòng.

Những đánh đổi thường gặp:

| Chính sách | Lợi ích thường gặp | Chi phí / rủi ro |
| --- | --- | --- |
| Tăng gấp đôi | Ít lần cấp phát và chuyển phần tử; dễ chứng minh `O(1)` khấu hao | Có lúc giữ nhiều ô dự phòng hơn cần thiết. |
| Tăng theo tỉ lệ nhỏ hơn (ví dụ `1,5×`) | Có thể giảm phần dung lượng dư tại một thời điểm | Thường mở rộng thường xuyên hơn và phải chuyển tổng cộng nhiều phần tử hơn. |
| Tăng thêm hằng số ô | Dễ hình dung, ít dự phòng cho một lần tăng | Có thể khiến tổng chi phí thêm `n` phần tử thành `Θ(n²)`. |
| Cấp đúng bằng kích thước mới mỗi lần | Không giữ ô dự phòng sau mở rộng | Nhiều lần cấp phát và sao chép nếu liên tục thêm. |

Với hệ số tăng trưởng cố định `g > 1`, một chiến lược hình học thông thường vẫn có tổng chi phí thêm `n` phần tử là `O(n)` khi chi phí chuyển mỗi phần tử là hằng số. Hằng số ẩn trong thời gian và dung lượng dự phòng phụ thuộc `g`, bộ cấp phát và kiểu phần tử.

### Dùng `reserve` khi biết trước quy mô

Nếu biết sẽ thêm khoảng `100.000` phần tử, chương trình có thể **đặt trước dung lượng** đủ lớn để tránh nhiều lần mở rộng. Ý nghĩa của `reserve(k)` là *bảo đảm sức chứa ít nhất `k`*, **không phải** làm cho mảng có ngay `k` phần tử logic.

```text
Ban đầu: size=0, capacity=0
reserve(100)  → size=0, capacity>=100
append(7)     → size=1, capacity>=100
```

Trong nhiều API, `resize(k)` lại có ý nghĩa **đổi số phần tử logic thành `k`**: tăng bằng cách khởi tạo phần tử mới hoặc giảm bằng cách hủy/bỏ các phần tử cuối. Vì vậy, **`reserve` và `resize` là hai thao tác khác nhau**; cần xem hợp đồng cụ thể của ngôn ngữ/thư viện.

## 7. Xóa, chèn và thu nhỏ dung lượng

### Xóa phần tử cuối

Với mảng `[10, 20, 30, 40, 50]`, `size=5`, `capacity=8`, `pop_back()` có thể trả `50` rồi giảm `size` xuống `4`. Không cần dịch các phần tử còn lại, nên thao tác thường mất `O(1)` khi **không thu nhỏ bộ đệm**.

```text
Trước: size=5, capacity=8
[ 10 ][ 20 ][ 30 ][ 40 ][ 50 ][ -- ][ -- ][ -- ]

Sau pop_back(): size=4, capacity=8
[ 10 ][ 20 ][ 30 ][ 40 ][ -- ][ -- ][ -- ][ -- ]
```

Trong mảng chứa đối tượng, việc bỏ phần tử phải thực hiện đúng quy tắc hủy/giải phóng tham chiếu. Nếu chỉ giảm `size` mà vẫn giữ tham chiếu mạnh tới đối tượng ở ô cuối, một cài đặt quản lý rác có thể vô tình giữ đối tượng đó lâu hơn cần thiết.

### Chèn/xóa ở vị trí bất kỳ

Chèn `99` vào chỉ số `2` của `[10, 20, 30, 40]` phải tạo chỗ trống bằng cách dịch phần đuôi sang phải:

```text
Trước:              [10][20][30][40][--]
Dịch từ phải sang:  [10][20][30][30][40]
Ghi phần tử mới:    [10][20][99][30][40]
```

Phải dịch **từ phải sang trái** để không ghi đè dữ liệu chưa di chuyển. Với `size = n` và chèn ở chỉ số `i`, có `n-i` phần tử phải dịch; chi phí trong trường hợp xấu là `O(n)` kể cả khi `capacity > size`. Nếu bộ đệm đầy, còn có chi phí mở rộng.

Xóa tại chỉ số `i` thường phải dịch `n-i-1` phần tử từ phải sang trái, rồi giảm `size` đi một. Xóa cuối thì không cần dịch; xóa đầu trong mảng động thông thường có thể cần dịch gần `n` phần tử.

### Có nên thu nhỏ bộ đệm sau mỗi lần xóa?

Không nên mặc định thu nhỏ về đúng `size` sau **mỗi** lần xóa: nếu người dùng liên tục thêm rồi xóa ở gần ngưỡng, chương trình có thể cấp phát và chuyển dữ liệu lặp lại (*thrashing*).

Một chính sách có thể là:

- Giữ nguyên `capacity` sau các lần xóa thông thường.
- Chỉ xem xét thu nhỏ khi `size` giảm xuống một phần nhỏ của `capacity`, ví dụ `size ≤ capacity/4`, rồi giảm dung lượng xuống khoảng một nửa.
- Bảo đảm dung lượng mới vẫn `≥ size` và xử lý an toàn nếu cấp phát/di chuyển thất bại.

Ngưỡng `1/4` và tỉ lệ `1/2` là **ví dụ minh họa** giúp tránh mở rộng/thu nhỏ qua lại quá thường xuyên. Không có yêu cầu mọi thư viện đều tự thu nhỏ. Việc chọn chính sách phụ thuộc cả bộ nhớ dự phòng, chi phí cấp phát và mô hình thao tác.

## 8. Cài đặt tối giản bằng C: `buffer`, `size`, `capacity`

Ví dụ dưới đây biểu diễn mảng động chứa `int` bằng vùng nhớ do `malloc`/`realloc` quản lý. Chính sách: lần mở rộng đầu cấp 4 ô, sau đó tăng gấp đôi cho tới khi đủ chỗ. Các thao tác `reserve` và `push_back` trả `false` nếu không thể cấp phát; trạng thái cũ vẫn được giữ khi `realloc` thất bại.

```c
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int *buffer;
    size_t size;
    size_t capacity;
} IntVector;

static void vector_init(IntVector *v) {
    v->buffer = NULL;
    v->size = 0;
    v->capacity = 0;
}

/* Tăng capacity lên ít nhất minimum; không thay đổi size. */
static bool vector_reserve(IntVector *v, size_t minimum) {
    if (minimum <= v->capacity) {
        return true;
    }

    const size_t max_elements = SIZE_MAX / sizeof *v->buffer;
    if (minimum > max_elements) {
        return false; /* Tránh tràn phép nhân số byte. */
    }

    size_t next = v->capacity ? v->capacity : 4;
    if (next > max_elements) {
        next = max_elements;
    }

    while (next < minimum) {
        /* Không để next * 2 vượt giới hạn. */
        if (next > max_elements / 2) {
            next = max_elements;
        } else {
            next *= 2;
        }
    }

    int *new_buffer = realloc(v->buffer,
                              next * sizeof *v->buffer);
    if (new_buffer == NULL) {
        return false;
    }

    v->buffer = new_buffer;
    v->capacity = next;
    return true;
}

static bool vector_push_back(IntVector *v, int value) {
    const size_t max_elements = SIZE_MAX / sizeof *v->buffer;
    if (v->size == max_elements) {
        return false;
    }

    if (v->size == v->capacity &&
        !vector_reserve(v, v->size + 1)) {
        return false;
    }

    v->buffer[v->size] = value;
    v->size += 1;
    return true;
}

/* false khi rỗng; out phải trỏ đến một int hợp lệ. */
static bool vector_pop_back(IntVector *v, int *out) {
    if (v->size == 0) {
        return false;
    }

    v->size -= 1;
    *out = v->buffer[v->size];
    return true;
}

static void vector_destroy(IntVector *v) {
    free(v->buffer);
    v->buffer = NULL;
    v->size = 0;
    v->capacity = 0;
}

int main(void) {
    IntVector v;
    vector_init(&v);

    for (int x = 10; x <= 50; x += 10) {
        if (!vector_push_back(&v, x)) {
            fputs("Khong du bo nho de them phan tu\n", stderr);
            vector_destroy(&v);
            return EXIT_FAILURE;
        }
        printf("Them %d: size=%zu, capacity=%zu\n",
               x, v.size, v.capacity);
    }

    int removed;
    if (vector_pop_back(&v, &removed)) {
        printf("Lay %d: size=%zu, capacity=%zu\n",
               removed, v.size, v.capacity);
    }

    vector_destroy(&v);
    return EXIT_SUCCESS;
}
```

Một kết quả mong đợi theo chính sách đã cài:

```text
Them 10: size=1, capacity=4
Them 20: size=2, capacity=4
Them 30: size=3, capacity=4
Them 40: size=4, capacity=4
Them 50: size=5, capacity=8
Lay 50: size=4, capacity=8
```

### Những điểm quan trọng trong mã

- Khởi tạo bằng `buffer = NULL`, `size = capacity = 0`; `realloc(NULL, n)` có thể được dùng như một lần cấp phát với `n > 0`.
- Kiểm tra `minimum > SIZE_MAX / sizeof *buffer` **trước khi nhân** để tránh yêu cầu cấp phát với kích thước bị tràn.
- Gọi `realloc` qua biến tạm `new_buffer`: nếu thất bại, `buffer` cũ vẫn hợp lệ và chưa bị mất tham chiếu.
- Chỉ thay `buffer` và `capacity` khi mở rộng thành công; chỉ tăng `size` sau khi có vị trí ghi hợp lệ.
- Xóa cuối trong ví dụ giảm `size`, không giảm `capacity`, nên ô cuối không còn là phần tử logic dù byte cũ có thể vẫn tồn tại.
- `vector_destroy` giải phóng vùng nhớ và đưa cấu trúc về trạng thái rỗng để tránh giữ con trỏ treo.

Đoạn mã là **mô hình học tập một luồng** cho kiểu `int`. Nó không triển khai truy cập có kiểm tra biên, chèn/xóa giữa, thu nhỏ dung lượng, đồng bộ giữa các luồng hay cơ chế khởi tạo/hủy đối tượng phức tạp. Khi xây thư viện thực tế, cần đặc tả các thao tác và chính sách lỗi tương ứng.

## 9. Địa chỉ phần tử và vòng đời của bộ đệm

Trong C, nếu `buffer` là `int *` và `0 ≤ i < size`, biểu thức `buffer + i` trỏ đến phần tử có chỉ số `i`. Ở mức byte, với phần tử có kích thước `w = sizeof(int)`, địa chỉ tương ứng cách địa chỉ đầu `i × w` byte.

**Truy cập theo chỉ số `O(1)`** vì không phải duyệt qua các phần tử trước đó. Mảng động kế thừa lợi thế cục bộ dữ liệu khi duyệt tuần tự một vùng phần tử liên tiếp; CPU có thể tận dụng các cache line đã nạp. Tuy nhiên, địa chỉ cụ thể của bộ đệm **không nhất thiết ổn định qua lần mở rộng**.

```text
Trước tăng dung lượng:
buffer ──→ [10][20][30][40]
           ▲
           p = &buffer[1]

Sau khi cấp phát vùng mới ở nơi khác:
buffer ───────────→ [10][20][30][40][--][--][--][--]

Địa chỉ p cũ không còn dùng để truy cập phần tử 20.
Muốn lấy phần tử thứ 1, phải tính lại &buffer[1] từ buffer hiện tại.
```

Trong C, khi `realloc` thành công, con trỏ chỉ vào vùng cũ không được tiếp tục sử dụng, **kể cả khi số địa chỉ in ra dường như không đổi**; các con trỏ/tham chiếu đã giữ vào phần tử phải được xử lý theo hợp đồng của cấu trúc. Ngược lại, nếu `realloc` thất bại, vùng cũ vẫn còn và hàm ở ví dụ giữ nguyên `buffer` cùng `capacity`.

Với thư viện cấp cao, việc thêm phần tử cũng có thể làm mất hiệu lực iterator, pointer hoặc reference theo quy tắc riêng. Ví dụ, `std::vector` trong C++ có thể vô hiệu hóa tất cả iterator/tham chiếu khi cấp phát lại; nên đọc rõ quy tắc của API thay vì suy từ Big-O.

## 10. So sánh chi phí các thao tác

Gọi `n = size`, giả định mỗi phần tử có chi phí sao chép/di chuyển hằng số và dùng chính sách tăng dung lượng theo tỉ lệ. Bảng sau phản ánh **một mảng động thông dụng**, không bao gồm thời gian của các tác vụ nghiệp vụ riêng như xử lý chuỗi rất dài hoặc gọi I/O.

| Thao tác | Thời gian tiêu biểu / cận cần nhớ | Giải thích |
| --- | --- | --- |
| Đọc/ghi phần tử `a[i]` hợp lệ | `O(1)` | Tính trực tiếp địa chỉ theo chỉ số. |
| Lấy `size`, `capacity` | `O(1)` | Đọc metadata được lưu sẵn. |
| Thêm cuối khi chưa đầy | `O(1)` | Một lần ghi và tăng `size`. |
| Thêm cuối khi phải mở rộng | `O(n)` trường hợp xấu | Chuyển tối đa `n` phần tử cũ. |
| Thêm cuối qua chuỗi thao tác | `O(1)` khấu hao | Tăng dung lượng hình học. |
| Xóa cuối, không thu nhỏ | `O(1)` | Giảm `size`, xử lý phần tử cuối. |
| Chèn tại vị trí `i` | `O(n-i)` dịch phần tử, có thể thêm chi phí mở rộng | Cần giữ thứ tự phần đuôi. |
| Xóa tại vị trí `i` | `O(n-i-1)` dịch phần tử | Cần lấp khoảng trống. |
| Tìm theo giá trị trong mảng chưa sắp xếp | `O(n)` trường hợp xấu | Có thể phải xem toàn bộ `n` phần tử. |
| Duyệt tất cả phần tử | `Θ(n)` | Mỗi phần tử được xử lý một lần. |
| `reserve(k)` khi cần tăng sức chứa | `O(n)` để chuyển các phần tử cũ | Cấp phát có thể thất bại; không làm tăng `size`. |

### Bộ nhớ dùng bao nhiêu?

Với phần tử kích thước `w` byte, **phần bộ đệm** có sức chứa `capacity × w` byte; ba biến metadata thường tốn thêm `O(1)` từ máy. Tổng bộ nhớ của vùng chứa tính theo số ô là `O(capacity)`; nếu tăng theo tỉ lệ và sau một chuỗi chỉ thêm phần tử thì `capacity = O(n)` với `n > 0`, nên tổng bộ nhớ bộ đệm là `O(n)`.

**Cần phân biệt** tổng bộ nhớ của cấu trúc với **bộ nhớ phụ khi mở rộng**: nếu phải cấp phát vùng mới trước khi bỏ vùng cũ, đỉnh sử dụng bộ nhớ tạm thời có thể chứa cả hai bộ đệm, tức thêm `O(n)` byte phần tử trong giai đoạn sao chép. Một `realloc` mở rộng tại chỗ có thể không cần vùng sao chép riêng lớn như vậy, nhưng không thể bảo đảm cách xử lý của bộ cấp phát.

## 11. So sánh với các cấu trúc khác và các thư viện thường gặp

| Lựa chọn | Khi thường phù hợp | Đánh đổi so với mảng động |
| --- | --- | --- |
| **Mảng cố định** | Kích thước đã biết, không thay đổi | Không cần cơ chế mở rộng; kém linh hoạt khi số phần tử tăng. |
| **Mảng động** | Cần truy cập chỉ số, duyệt tuần tự, thêm/xóa ở cuối | Có thể cấp phát lại và giữ dung lượng dự phòng; chèn/xóa giữa tốn dịch phần tử. |
| **Danh sách liên kết** | Thường xuyên chèn/xóa khi đã có tham chiếu tới nút và liên kết liên quan | Không có truy cập theo chỉ số `O(1)`; có thêm con trỏ và ít cục bộ hơn khi nút rải rác. |
| **Queue dạng mảng vòng** | Thêm cuối/lấy đầu theo FIFO | Dùng chỉ số đầu/cuối và quấn vòng; tránh dịch hàng loạt khi lấy đầu. |
| **Heap lưu bằng mảng động** | Cần lấy phần tử ưu tiên cao nhất/thấp nhất | Mượn bộ đệm linh hoạt nhưng phải giữ thêm bất biến heap sau các cập nhật. |

Một số thư viện phổ biến thể hiện ý tưởng này:

- **C++ `std::vector<T>`:** có khái niệm `size()` và `capacity()`; `reserve()` yêu cầu tăng dung lượng tối thiểu mà không đổi số phần tử. Với phần tử được lưu trực tiếp, các phần tử đang tồn tại nằm liên tiếp.
- **Java `ArrayList<E>`:** có kích thước logic và thường dùng mảng lưu tham chiếu ở bên trong. Dung lượng nội bộ và quy tắc tăng trưởng là chi tiết triển khai, không được suy thành một hợp đồng API cố định.
- **Python `list`:** trong triển khai CPython phổ biến, danh sách được cấp dư sức chứa để thêm cuối hiệu quả; dãy ô chứa **tham chiếu đến đối tượng**, không có nghĩa mọi đối tượng Python nằm liên tiếp.

Không nên viết mã phụ thuộc vào công thức như "mọi `append` làm capacity tăng đúng gấp đôi": tốc độ tăng trưởng và khả năng quan sát capacity phụ thuộc thư viện và phiên bản. Các thuật ngữ *size* và *capacity* giúp lý giải cơ chế, nhưng hành vi cụ thể phải dựa trên hợp đồng của API đang dùng.

## 12. Quy trình lựa chọn và kiểm tra một mảng động

Trước khi chọn hoặc tự cài đặt, hãy lần lượt trả lời:

1. **Phép toán chủ đạo là gì?** Đọc theo chỉ số và thêm cuối có thường xuyên hơn chèn/xóa đầu hoặc giữa không?
2. **Bộ đệm lưu gì?** Giá trị kích thước cố định, tham chiếu tới đối tượng hay đối tượng phải gọi hàm tạo/hủy khi di chuyển?
3. **Phạm vi chỉ số ra sao?** Có kiểm tra `0 ≤ i < size` và xử lý mảng rỗng trước `pop`/`get` không?
4. **Chính sách dung lượng nào phù hợp?** Tăng theo tỉ lệ bao nhiêu, có `reserve` hay không, bao giờ cân nhắc thu nhỏ?
5. **Tình huống lỗi được xử lý thế nào?** Không đủ bộ nhớ, vượt giới hạn `size_t`, ngoại lệ khi chuyển đối tượng hoặc thất bại nửa chừng.
6. **Các tham chiếu có cần ổn định không?** Nếu mã bên ngoài giữ địa chỉ phần tử, việc cấp phát lại có thể phá vỡ giả định ấy.
7. **Đã đo trên khối lượng công việc thực tế chưa?** Cần xem cả số lần mở rộng, lượng bộ nhớ dự phòng, thời gian truy cập, chèn/xóa và ảnh hưởng của cache.

### Bài tập tự kiểm tra

**Bài 1 — Đọc trạng thái.** Một mảng có `size = 6`, `capacity = 10`. Có bao nhiêu phần tử hợp lệ, bao nhiêu ô dự phòng? Có được đọc `buffer[7]` như phần tử mảng không?

*Đáp án:* Có sáu phần tử hợp lệ với chỉ số `0..5`; bốn ô dự phòng. `buffer[7]` nằm trong vùng đã cấp nhưng **không phải phần tử logic hợp lệ**.

**Bài 2 — Theo dõi tăng dung lượng.** Bắt đầu `size=0`, `capacity=0`. Lần thêm đầu cấp 2 ô; mỗi lần đầy sau đó tăng gấp đôi. Sau khi thêm lần lượt `A, B, C, D, E`, `size` và `capacity` là bao nhiêu?

*Đáp án:* Sau hai lần thêm: `size=2`, `capacity=2`. Thêm `C` mở rộng lên 4; thêm `E` mở rộng lên 8. Kết thúc `size=5`, `capacity=8`.

**Bài 3 — Khấu hao.** Vì sao một lần thêm cuối có thể tốn `O(n)` nhưng `n` lần thêm vẫn chỉ tốn tổng `O(n)` khi dung lượng tăng gấp đôi? Điều gì thay đổi nếu chỉ tăng thêm 1 ô mỗi lần?

*Gợi ý:* Số phần tử chuyển qua các lần mở rộng theo cấp số nhân: `1+2+4+...`; tăng một ô tạo tổng `1+2+...+(n-1)`.

**Bài 4 — Reserve hay resize?** Sau `reserve(50)` trên mảng rỗng, có được truy cập phần tử chỉ số `49` không? Vì sao?

*Đáp án:* Không. `reserve` chỉ tăng sức chứa; `size` vẫn bằng `0` nên chưa có phần tử logic nào để truy cập.

**Bài 5 — Sửa lỗi mở rộng.** Trong C, đoạn `buffer = realloc(buffer, new_bytes); if (!buffer) return false;` có rủi ro gì khi cấp phát thất bại?

*Đáp án:* Con trỏ cũ bị ghi đè bởi `NULL`, làm mất khả năng truy cập/giải phóng vùng nhớ cũ. Hãy nhận vào con trỏ tạm, kiểm tra thành công rồi mới gán lại `buffer`.

**Bài 6 — Chèn ở giữa.** Mảng `[3, 5, 7, 9]` có `size=4`, `capacity=6`. Chèn `6` tại chỉ số `2` cần dịch bao nhiêu phần tử, và vì sao cần dịch từ phải sang trái?

*Đáp án:* Cần dịch hai phần tử (`7` và `9`). Dịch từ phải sang trái giúp không ghi đè giá trị `7` trước khi chuyển nó.

---

**Ghi nhớ:** Mảng động là **một bộ đệm liên tiếp** được quản lý bởi `size` (số phần tử đang có) và `capacity` (số ô đã cấp). Luôn giữ `0 ≤ size ≤ capacity`; chỉ truy cập các chỉ số nhỏ hơn `size`. Dung lượng dự phòng giúp `append` thường `O(1)`; tăng dung lượng theo tỉ lệ làm chi phí `append` đạt `O(1)` **khấu hao**, đổi lại bộ nhớ dự phòng và nguy cơ đổi địa chỉ khi cấp phát lại. Hiểu những bất biến và đánh đổi này giúp chọn cấu trúc phù hợp với các phép toán thực tế.
