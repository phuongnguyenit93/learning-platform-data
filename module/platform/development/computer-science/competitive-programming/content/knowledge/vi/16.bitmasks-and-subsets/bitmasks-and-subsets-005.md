# Duyệt submask, supermask và phân tích số lần lặp

Một mask biểu diễn một tập các vị trí bit. Khi đã cố định một tập `mask`, nhiều bài chỉ cần xét những tập con của nó thay vì mọi mask của toàn vũ trụ. Công thức `(sub - 1) & mask` cho phép đi qua đúng các tập con đó mà không thử những bit nằm ngoài.

Hướng ngược lại là duyệt những tập chứa `mask`, thường gọi là supermask. Hai dạng có quan hệ qua phần bù của một vũ trụ hữu hạn. Muốn dùng đúng, cần xử lý tập rỗng, giới hạn bit và đếm tổng số lượt khi đặt vòng duyệt bên trong một vòng mask khác.

Sau bài học, bạn cần có khả năng:

- Phân biệt submask, proper submask và supermask.
- Duyệt có hoặc không có mask rỗng mà không tạo vòng lặp vô hạn.
- Sinh supermask qua các bit tự do của vũ trụ.
- Chứng minh một mask có `k` bit bật có `2ᵏ` submask.
- Giải thích vì sao duyệt mọi mask và mọi submask của nó có tổng `3ⁿ` lượt, không phải mặc định `4ⁿ`.
- Đánh giá giới hạn và nhận ra khi một phép tổng hợp cần thuật toán khác nhanh hơn.

## 1. Quan hệ bao hàm trên các bit

Với hai mask không âm trong cùng vũ trụ, `sub` là submask của `mask` khi mọi bit bật của `sub` cũng bật trong `mask`:

```text
(sub & mask) = sub
```

Tương đương không có bit thuộc `sub` nằm ngoài `mask`.

Ví dụ năm bit:

```text
mask = 10110₂
```

Các bit được phép dùng là `1`, `2`, `4`. Một số submask:

```text
10110, 10100, 10010, 10000, 00110, 00100, 00010, 00000
```

Mask `01010₂` không phải submask vì bật bit `3`, trong khi `mask` không có bit đó.

### Các khái niệm dễ nhầm

- `mask` chính nó là một submask.
- `0` là submask của mọi mask.
- Proper submask là submask khác chính `mask`; nó vẫn có thể bằng `0` nếu không bị cấm riêng.
- Nonempty submask là submask khác `0`; nó vẫn có thể bằng `mask`.

Khi đề nói “tập con thực sự, không rỗng”, cả hai điều kiện khác `mask` và khác `0` đều cần.

Supermask của `mask` là một mask `super` thỏa:

```text
(super & mask) = mask
```

Nó chứa mọi bit bắt buộc của `mask` và có thể thêm các bit khác trong vũ trụ.

## 2. Duyệt submask không rỗng

Một mẫu C++:

```cpp
for (Mask sub = mask; sub != 0; sub = (sub - 1) & mask) {
    process(sub);
}
```

Ở đây `Mask` là kiểu nguyên không dấu đủ chứa các bit, chẳng hạn `std::uint32_t` với miền bit được giới hạn thích hợp.

Mẫu bắt đầu bằng chính `mask`, đi theo giá trị số giảm dần và không xử lý `0`. Nếu `mask == 0`, thân không chạy, đúng vì không có submask không rỗng nào.

Với `mask = 10110₂`, thứ tự là:

```text
10110
10100
10010
10000
00110
00100
00010
```

Không phải thứ tự tăng số bit bật hoặc thứ tự từ điển của danh sách phần tử. Nếu bài cần một thứ tự xử lý phụ thuộc trạng thái, phải kiểm tra quan hệ phụ thuộc với thứ tự thực tế này.

## 3. Vì sao công thức sub-1 rồi AND đi tới tập con kế tiếp?

Xét một submask khác `0`. Khi trừ `1`:

- Bit bật thấp nhất chuyển thành `0`.
- Các bit thấp hơn nó chuyển thành `1`.
- Các bit cao hơn giữ nguyên.

Sau đó AND với `mask` xóa những bit `1` mới tạo ở vị trí không được phép, giữ lại những vị trí tự do thuộc `mask`.

Có thể hình dung chỉ những bit bật của `mask` là các chữ số của một bộ đếm nhị phân nhỏ hơn. Công thức đang giảm bộ đếm đó một đơn vị, bỏ qua mọi vị trí bit không thuộc vũ trụ con.

Vì thế:

- Trạng thái mới vẫn là submask.
- Giá trị giảm nghiêm ngặt khi trạng thái cũ khác `0`.
- Không lặp lại trạng thái.
- Không bỏ qua một tổ hợp nào của các bit được phép.

Lặp đến `0` sẽ đi qua mọi submask theo thứ tự giảm.

### Một bước cụ thể

```text
mask = 10110
sub  = 10000
sub - 1 = 01111
AND mask = 00110
```

Sau khi bỏ bit `4`, các bit thấp được phép là `2` và `1` đều bật, nên trạng thái kế tiếp là `00110₂`, không phải chỉ một số giảm ở một vị trí duy nhất.

## 4. Duyệt cả submask rỗng

Một mẫu an toàn:

```cpp
Mask sub = mask;
while (true) {
    process(sub);
    if (sub == 0) break;
    sub = (sub - 1) & mask;
}
```

Mẫu xử lý chính `mask` và kết thúc sau khi xử lý `0`. Nếu `mask == 0`, thân chạy đúng một lần cho tập rỗng rồi dừng.

### Vì sao phải dừng trước khi giảm tiếp từ 0?

Với kiểu không dấu, `0 - 1` quay vòng thành giá trị có mọi bit trong kiểu bật. AND với `mask` tạo lại chính `mask`.

Nếu sau `0` vẫn cập nhật và tiếp tục, vòng có thể quay về đầu:

```text
mask → ... → 0 → mask → ...
```

Với kiểu có dấu, quy tắc số học và biểu diễn cũng không phải lý do để bỏ điều kiện dừng; hợp đồng vòng vẫn cần kết thúc đúng sau trạng thái rỗng.

Không dùng điều kiện `sub >= 0` cho một kiểu không dấu rồi mong nó dừng sau khi giảm qua `0`.

### Nếu cần proper submask

Có thể dùng vòng gồm cả `0` rồi chỉ xử lý khi `sub != mask`. Nhưng lưu ý `mask = 0` không có proper submask nào: trạng thái duy nhất cũng chính là mask gốc.

Không khởi tạo `(mask - 1) & mask` mà quên xử lý riêng `mask = 0`, vì phép cập nhật từ `0` trong kiểu không dấu trở lại `0`, làm một mẫu lặp không được thiết kế đúng dễ bị kẹt.

## 5. Một mask có bao nhiêu submask?

Nếu `mask` có `k` bit bật, mỗi bit đó có hai lựa chọn độc lập trong `sub`: bật hoặc tắt. Những bit không có trong `mask` bắt buộc tắt.

Do đó:

```text
Có tính rỗng:       2ᵏ submask
Không tính rỗng:    2ᵏ - 1 submask
Proper:             2ᵏ - 1 submask
Không rỗng, proper: 2ᵏ - 2 khi k ≥ 1
```

Với `mask = 0`, số submask không rỗng, proper đều bằng `0`; không dùng công thức cuối để tạo một số âm như số lượng tập.

`mask = 10110₂` có ba bit bật nên có `8` submask, trong đó `7` không rỗng.

Nếu mỗi lần `process` làm công việc hằng số, thời gian của một lượt duyệt theo mask cố định là `O(2ᵏ)`. Nếu mỗi submask còn quét `n` bit, thời gian có thêm hệ số `n`; công thức duyệt nhanh không làm công việc bên trong biến mất.

## 6. Supermask phải có một vũ trụ hữu hạn

Nếu không giới hạn số vị trí bit có thể thêm, một tập hữu hạn có vô hạn cách mở rộng. Trong bài dùng mask, cần biết vũ trụ gồm `n` bit thấp.

Với kiểu không dấu và `n` nhỏ hơn độ rộng kiểu:

```cpp
Mask limit = Mask{1} << n;
Mask full = limit - 1;
```

Tiền điều kiện:

```text
0 ≤ n < độ rộng kiểu
mask chỉ chứa các bit thuộc full
```

Không tính `Mask{1} << 32` trên kiểu 32 bit hoặc `<< 64` trên kiểu 64 bit. Số vị trí dịch phải nhỏ hơn độ rộng của toán hạng sau các quy tắc kiểu.

Trong các ví dụ liệt kê toàn vũ trụ, `n` được giữ nhỏ vì số trạng thái đã là hàm mũ, nên không cần tới miền độ rộng cực đại. Nếu một API chỉ thao tác một mask 64 bit mà cho `n = 64`, phải tạo `full` bằng cách riêng, không dùng công thức dịch qua hết độ rộng.

### Các bit tự do

```text
free_bits = full XOR mask
```

Mỗi supermask được tạo duy nhất bằng:

```text
super = mask OR extra
```

trong đó `extra` là một submask của `free_bits`.

Các bit bắt buộc của `mask` và các bit tự do rời nhau, nên đây là một tương ứng một-một.

## 7. Duyệt supermask qua phần bù

Mẫu tổng quát trong một vũ trụ đã xác định:

```cpp
Mask free_bits = full ^ mask;
Mask extra = free_bits;
while (true) {
    Mask super = mask | extra;
    process(super);
    if (extra == 0) break;
    extra = (extra - 1) & free_bits;
}
```

Mẫu này duyệt mọi supermask trong vũ trụ, từ `full` tới `mask` theo thứ tự tương ứng với extra giảm.

Ví dụ `n = 4`, `mask = 0101₂`:

```text
full      = 1111
free_bits = 1010
extra: 1010,1000,0010,0000
super: 1111,1101,0111,0101
```

Có hai bit bắt buộc và hai bit tự do, nên có `2² = 4` supermask.

Nếu mask đã bằng `full`, `free_bits = 0`: vòng xử lý đúng một supermask là chính nó. Nếu mask bằng `0`, mọi mask của vũ trụ đều là supermask.

Nếu mask có bit ngoài `full`, công thức `full ^ mask` không còn biểu diễn chỉ các bit tự do trong vũ trụ. Phải bảo đảm hoặc kiểm tra tiền điều kiện trước, không âm thầm diễn giải một mask ngoài miền như dữ liệu hợp lệ.

## 8. Một công thức supermask tăng dần và giới hạn của nó

Khi `limit = 2ⁿ` biểu diễn được và `n` nhỏ hơn độ rộng kiểu, có thể dùng:

```cpp
for (Mask super = mask; super < limit; super = (super + 1) | mask) {
    process(super);
}
```

Cộng `1` chuyển tới tổ hợp bit lớn hơn, OR khôi phục mọi bit bắt buộc. Công thức đi qua các supermask tăng dần và kết thúc khi giá trị vượt miền `n` bit.

Nhưng cận `limit` là phần thiết yếu. Nếu bỏ cận và chỉ đợi `super` quay về một giá trị nào đó, tràn không dấu có thể làm vòng lặp không dừng như mong muốn.

Không chép công thức này sang vũ trụ chiếm toàn bộ độ rộng kiểu khi `2ⁿ` không còn biểu diễn được bằng chính kiểu đó. Dạng duyệt submask của phần tự do với điều kiện dừng tường minh thường dễ quản lý những biên này hơn, miễn tạo được `full` đúng.

Với một mask có `k` bit bật trong vũ trụ `n` bit, số supermask là `2ⁿ⁻ᵏ`.

## 9. Duyệt mọi mask và mọi submask: tổng 3ⁿ

Xét:

```cpp
for (Mask mask = 0; mask < limit; ++mask) {
    Mask sub = mask;
    while (true) {
        process(mask, sub);
        if (sub == 0) break;
        sub = (sub - 1) & mask;
    }
}
```

Không phải mọi mask ngoài đều có `2ⁿ` submask. Mask ít bit bật có ít submask hơn.

### Chứng minh theo ba trạng thái mỗi bit

Với một cặp `(mask,sub)` thỏa `sub ⊆ mask`, mỗi bit có đúng ba khả năng:

1. Không thuộc `mask`, nên cũng không thuộc `sub`.
2. Thuộc `mask` nhưng không thuộc `sub`.
3. Thuộc cả `mask` và `sub`.

Các bit độc lập, nên có tổng `3ⁿ` cặp. Đây là số lần thân xử lý khi tính cả mọi mask và submask rỗng.

### Chứng minh bằng tổng theo số bit bật

Có `C(n,k)` mask có đúng `k` bit bật, mỗi mask có `2ᵏ` submask. Do đó:

```text
Tổng = Σ C(n,k)·2ᵏ, k = 0..n
      = (1 + 2)ⁿ
      = 3ⁿ
```

Hai cách giải thích cùng một lượng công việc. Cách ba trạng thái thường dễ mở rộng sang các bài phân loại phần tử vào nhiều tập rời nhau.

### Khi bỏ tập rỗng

Nếu vòng trong chỉ duyệt submask không rỗng, mỗi mask ngoài bỏ đúng một lượt `sub = 0`. Có `2ⁿ` mask ngoài, nên tổng là:

```text
3ⁿ - 2ⁿ
```

Bỏ rỗng không đổi bậc tăng trưởng chính. Nếu mỗi `process` tốn `O(n)`, cận tổng là `O(n·3ⁿ)`, không chỉ `O(3ⁿ)`.

## 10. Ví dụ đầy đủ: tổng giá trị trên mọi tập con của mask

### Đặc tả

Có vũ trụ `n` bit, `0 ≤ n ≤ 15`. Với mỗi mask từ `0` tới `2ⁿ - 1`, cho một giá trị nguyên `f[mask]`, trị tuyệt đối không quá `10⁹`.

Cần in:

```text
g[mask] = tổng f[sub] trên mọi submask của mask, có tính sub = 0
```

Đầu vào gồm `n`, sau đó là đúng `2ⁿ` giá trị theo thứ tự mask tăng. Đầu ra có `2ⁿ` dòng, cùng thứ tự mask.

### C++17

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    using Mask = std::uint32_t;
    Mask limit = Mask{1} << n;

    vector<long long> f(limit);
    for (long long& value : f) cin >> value;

    for (Mask mask = 0; mask < limit; ++mask) {
        long long total = 0;
        Mask sub = mask;
        while (true) {
            total += f[sub];
            if (sub == 0) break;
            sub = (sub - 1) & mask;
        }
        cout << total << '\n';
    }
}
```

Ca tự đối chiếu:

```text
2
10 20 30 40
```

Diễn giải và kết quả:

| `mask` | Các submask | `g[mask]` |
|---|---|---:|
| `00` | `00` | 10 |
| `01` | `01,00` | 30 |
| `10` | `10,00` | 40 |
| `11` | `11,10,01,00` | 100 |

Đầu ra:

```text
10
30
40
100
```

Đây là ca để tự chạy, không phải báo cáo chương trình đã được thực thi.

### Chứng minh và tài nguyên

Với mỗi mask, vòng trong duyệt mọi submask đúng một lần theo công thức đã chứng minh. Cộng giá trị của chúng cho đúng `g`.

Tổng thời gian phần cộng là `O(3ⁿ)`, thêm `O(2ⁿ)` đọc và xuất không làm đổi cận chính. Bộ nhớ `O(2ⁿ)` cho `f`; mã xuất từng kết quả nên không giữ thêm bảng `g`.

Mỗi tổng có tối đa `2ⁿ` số hạng. Với `n ≤ 15`, trị tuyệt đối không vượt `32768·10⁹`, phù hợp `long long`. Kiểu của `f` và biến cộng đều rộng ngay ở phép tính.

`n = 0` vẫn có một mask là `0`, một giá trị đầu vào và một kết quả. Không nhầm vũ trụ rỗng với không có tập con nào.

## 11. Vì sao ví dụ tổng chưa phải cách nhanh nhất cho n lớn?

Bài tính tổng trên mọi submask có cấu trúc cộng cho phép dùng một phép biến đổi tập con, thường gọi là SOS DP, trong `O(n·2ⁿ)` thời gian.

Điều đó không làm vòng `3ⁿ` sai. Bản duyệt trực tiếp vẫn có giá trị:

- Hiểu đúng các tập được cộng.
- Làm oracle cho một cách biến đổi nhanh trên miền nhỏ.
- Dùng trong các bài mà đóng góp phụ thuộc đồng thời vào `mask` và `sub`, không chỉ một giá trị cộng tách được.

Nếu một công thức là:

```text
answer[mask] = tổng combine(mask,sub) với sub ⊆ mask
```

không được chỉ thay bằng SOS DP vì đã thấy một vòng submask. Phải chứng minh hàm `combine` có cấu trúc tổng hợp phù hợp.

Ngược lại, khi bài chỉ cần đúng các tổng như ví dụ, `n` lớn hơn có thể khiến `3ⁿ` quá đắt. Nhận ra giới hạn của cách liệt kê là một phần lựa chọn thuật toán, không cố tối ưu vài phép bit để bỏ qua tăng trưởng số lượt.

Một vài lượng trạng thái theo mô hình:

| `n` | `2ⁿ` | `3ⁿ` |
|---:|---:|---:|
| 10 | 1024 | 59049 |
| 15 | 32768 | 14348907 |
| 20 | 1048576 | 3486784401 |

Đây là số lượng toán học, không phải thời gian đo. Chi phí thực còn nhân công việc mỗi lượt và phụ thuộc môi trường.

## 12. Ứng dụng chia một tập thành hai phần

Với `sub ⊆ mask`, phần còn lại là:

```text
remaining = mask XOR sub
```

Vì `sub` không có bit ngoài `mask`, XOR xóa đúng các bit của `sub`, tạo `mask \ sub`. Trong hợp đồng này cũng có thể dùng phép tương ứng khác, nhưng XOR thể hiện rõ phân hoạch các bit.

Hai phần rời nhau và hợp đúng `mask`, nên có thể duyệt các cách tách bằng vòng submask.

### Cẩn thận nhãn của hai phía

Nếu phần thứ nhất và phần thứ hai có vai trò khác nhau, `(sub,remaining)` và `(remaining,sub)` có thể là hai lựa chọn khác nhau cần xét.

Nếu hai phần không có nhãn và toàn bộ mục tiêu đối xứng, hai hướng có thể biểu diễn cùng một phép chia. Có thể chọn một đại diện bằng cách buộc một bit cố định của `mask` thuộc phía `sub`, với điều kiện `mask` không rỗng.

Nhưng nếu cần hai phần đều không rỗng, phải loại `sub = 0` và `sub = mask`. Nếu cho một phía rỗng, luật đại diện và trường hợp mask rỗng cần xử lý theo định nghĩa.

Không tự chia mọi số đếm cho `2` mà không xác nhận hai phía thật sự hoán đổi được, các trường hợp rỗng và trọng số hoặc ràng buộc phụ vẫn được giữ.

## 13. Ứng dụng cặp tập rời nhau

Muốn duyệt mọi cặp có thứ tự `(A,B)` trong vũ trụ `n` bit với:

```text
A & B = 0
```

có thể duyệt `A`, rồi duyệt `B` là submask của phần bù `full ^ A`.

Mỗi bit có ba khả năng:

- Thuộc A.
- Thuộc B.
- Không thuộc cả hai.

Tổng cặp là `3ⁿ`, nếu có tính các tập rỗng. Đây là cùng cấu trúc đếm ba trạng thái với vòng mask–submask, nhưng diễn giải tập khác nhau.

Nếu cần ít nhất một tập không rỗng, cấm giao hoặc có vai trò phụ, phải hiệu chỉnh số lượng đúng theo các điều kiện. Không dùng tên gọi “hai mask” rồi mặc định `4ⁿ`, vì điều kiện rời nhau đã loại một khả năng mỗi bit.

Ngược lại, nếu không có ràng buộc rời nhau, mỗi bit có thể ở A, B, cả hai hoặc không bên nào, cho `4ⁿ` cặp. Số vòng thật được quyết định bởi quan hệ giữa các mask.

## 14. Python: tránh lặp qua rỗng vô hạn

Duyệt mọi submask gồm rỗng:

```python
def submasks(mask):
    sub = mask
    while True:
        yield sub
        if sub == 0:
            break
        sub = (sub - 1) & mask
```

Tiền điều kiện là mask không âm. Với `mask = 0`, hàm sinh đúng `0` một lần.

Duyệt supermask trong `n` bit:

```python
def supermasks(mask, n):
    full = (1 << n) - 1
    if n < 0 or mask < 0 or (mask & full) != mask:
        raise ValueError("mask is outside the universe")
    free_bits = full ^ mask
    for extra in submasks(free_bits):
        yield mask | extra
```

Trong một API nhận `n` chưa biết hợp lệ, cần kiểm tra `n ≥ 0` trước khi thực hiện phép dịch. Mẫu nên viết theo thứ tự bảo vệ đó khi dùng với dữ liệu không có tiền điều kiện:

```python
def supermasks_checked(mask, n):
    if n < 0 or mask < 0:
        raise ValueError("negative size or mask")
    full = (1 << n) - 1
    if (mask & full) != mask:
        raise ValueError("mask is outside the universe")
    for extra in submasks(full ^ mask):
        yield mask | extra
```

Số nguyên Python có thể lớn hơn một kiểu máy cố định, nhưng số kết quả vẫn tăng theo hàm mũ. Với mask rất dài, một phép toán bit còn có chi phí theo biểu diễn, không tự là hằng số độc lập số bit.

Không dùng `~mask` đơn độc làm phần tự do của một vũ trụ hữu hạn: trong Python nó là số âm theo quy tắc số nguyên, còn trong C++ nó có cả những bit cao của kiểu. Dùng `full ^ mask` sau khi xác nhận mask nằm trong vũ trụ, hoặc một phép phần bù được chặn tương đương.

## 15. Thứ tự duyệt và phụ thuộc trong quy hoạch động

Vòng submask giảm dần theo giá trị số. Điều đó không có nghĩa mọi công thức DP dùng submask đều có thể cập nhật tại chỗ theo thứ tự đó.

Cần xác định:

- Đang đọc trạng thái của một mask nhỏ hơn đã tính hay một bản dữ liệu cố định?
- Có đọc chính `mask` trong công thức của nó không?
- Tập rỗng có tạo một chuyển tiếp tự quay lại trạng thái không?
- `sub` và phần còn lại có đều cần không rỗng để kích thước giảm không?

Ví dụ, một công thức phân hoạch:

```text
dp[mask] = min(cost[sub] + dp[mask XOR sub])
```

nếu cho `sub = 0`, phần còn lại vẫn là `mask`, tạo phụ thuộc vào chính trạng thái đang tính. Có thể loại chuyển tiếp đó khi bài không có nhóm rỗng và chứng minh mọi chuyển tiếp dùng tập con thật sự nhỏ hơn.

Nếu `sub = mask`, phần còn lại là `0`, có thể là một trường hợp cơ sở hợp lệ: lấy toàn bộ thành một nhóm. Không loại nó chỉ vì muốn tránh phụ thuộc tự thân; nó không giống `sub = 0` trong công thức trên.

Tên biến giống nhau không xác định chuyển tiếp nào an toàn. Viết rõ kích thước trạng thái giảm theo nhánh nào trước khi chọn thứ tự ngoài của `mask`.

## 16. Kiểm thử bằng cách quét mọi mask của vũ trụ

Với `n` nhỏ, một oracle đơn giản cho submask:

```text
Duyệt candidate từ 0 đến 2ⁿ - 1.
Giữ candidate nếu (candidate & mask) == candidate.
```

So tập kết quả đó với công thức nhanh. Kiểm tra thêm không có phần tử lặp và số lượng bằng `2^popcount(mask)`.

Với supermask, giữ candidate nếu `(candidate & mask) == mask`. So tập với cách duyệt phần tự do.

Các ca quan trọng:

| Ca | Điều kiểm tra |
|---|---|
| `mask = 0` | Một submask có tính rỗng, không submask không rỗng |
| `mask = full` | Một supermask, nhiều submask nhất |
| Mask có đúng một bit | Hai submask, xử lý rỗng rõ ràng |
| Bit cách xa nhau | Không vô tình sinh bit ngoài mask |
| `n = 0` | Vũ trụ rỗng vẫn có mask `0` |
| Mask chỉ có bit cao trong miền | Kiểu của literal dịch và biểu diễn |
| Mọi cặp mask–submask nhỏ | Đếm tổng bằng `3ⁿ` |

Nếu tính một tổng hoặc DP, kiểm tra không chỉ tập mask sinh mà cả giá trị cuối với bản trực tiếp. Một vòng duyệt đúng có thể được đặt vào một công thức sai hoặc bỏ nhầm giá trị `f[0]`.

Lưu ca đầu tiên vi phạm, số bit của vũ trụ, mask và thứ tự trạng thái đã đi qua. Một vòng lặp không dừng thường lộ ngay chu kỳ quay từ `0` về `mask`.

## 17. Khoanh vùng lỗi từ hệ thống chấm

Nếu Wrong Answer:

- Đề cần submask không rỗng, proper hay có tính cả hai biên?
- Có xử lý `mask = 0` theo đúng định nghĩa không?
- Supermask có bị giới hạn trong đúng `n` bit không?
- Có dùng XOR phần còn lại khi `sub` chưa thật sự thuộc `mask` không?
- Hai phần có nhãn hay không, có đang đếm đôi hoặc bỏ đôi sai không?
- Thứ tự duyệt có đáp ứng phụ thuộc DP không?

Nếu Time Limit Exceeded, ngoài vòng lặp vô hạn ở `0`, hãy tính lại `3ⁿ` và công việc bên trong. `n = 20` có số cặp hơn ba tỷ trong vòng toàn mask–submask, nên một công thức ngắn vẫn có thể không phù hợp.

Nếu Runtime Error hoặc hành vi khác giữa cấu hình C++, kiểm tra độ rộng literal, phép dịch bằng hoặc vượt độ rộng, kích thước bảng `2ⁿ` và truy cập mask ngoài vũ trụ. Cấp được một số nguyên chứa mask không có nghĩa cấp được bảng cho mọi mask đó.

Không đổi điều kiện dừng một cách thử nghiệm mà chưa viết danh sách những trạng thái phải xuất hiện. Ca vài bit cho phép đối chiếu toàn bộ đường duyệt bằng mắt.

## 18. Bài tập tự luyện

### Bài 1 — Liệt kê

Với `mask = 1010₂`, viết mọi submask theo thứ tự của `(sub - 1) & mask`, gồm cả `0`. Có bao nhiêu lượt?

### Bài 2 — Tập rỗng

Mẫu `for (sub = mask; sub; sub = ...)` có xử lý `0` không? Với `mask = 0`, chạy bao nhiêu lần? Muốn tổng có cả `f[0]`, cần mẫu nào?

### Bài 3 — Chu kỳ từ 0

Với kiểu không dấu, vì sao cập nhật tiếp từ `sub = 0` bằng `(sub - 1) & mask` tạo lại mask ban đầu? Điều kiện dừng nên nằm trước hay sau phép cập nhật đó?

### Bài 4 — Supermask

Trong bốn bit, mask `0101₂` có những supermask nào? Phần tự do là gì và số lượng được tính theo số bit nào?

### Bài 5 — Tổng số lượt

Giải thích `3ⁿ` bằng ba khả năng cho mỗi bit của cặp `(mask,sub)`. Nếu bỏ submask rỗng cho mọi mask ngoài, tổng còn bao nhiêu?

### Bài 6 — Phân hoạch

Trong công thức `dp[mask]` từ `cost[sub] + dp[mask XOR sub]`, tại sao `sub = 0` có thể tạo phụ thuộc tự thân, còn `sub = mask` có thể là một chuyển tiếp cơ sở hợp lệ?

### Bài 7 — Tính độ phức tạp đủ

Nếu mỗi lượt mask–submask còn quét toàn bộ `n` bit để tính một chi phí, thời gian có còn chỉ `O(3ⁿ)` không? Nếu `cost[sub]` có thể tiền xử lý, cơ hội giảm phần nào?

## 19. Gợi ý tự đối chiếu

**Bài 1.** Thứ tự `1010`, `1000`, `0010`, `0000`, có `4` lượt vì mask có hai bit bật.

**Bài 2.** Không xử lý rỗng; với mask `0`, thân không chạy. Dùng vòng xử lý trước, dừng khi `sub == 0`, rồi mới cập nhật ở các trạng thái khác `0`.

**Bài 3.** `0 - 1` theo không dấu có mọi bit bật; AND mask cho lại mask. Phải xử lý và dừng ở `0` trước khi cập nhật tiếp để tránh chu kỳ.

**Bài 4.** Supermask là `0101`, `0111`, `1101`, `1111`. Phần tự do `1010` có hai bit, nên có `2² = 4` cách thêm.

**Bài 5.** Một bit ngoài mask, trong mask nhưng ngoài sub, hoặc trong cả hai. Có `3ⁿ` tổ hợp; bỏ đúng một trạng thái rỗng trong từng `2ⁿ` mask ngoài cho `3ⁿ - 2ⁿ`.

**Bài 6.** Sub rỗng để phần còn lại vẫn là mask đang tính. Sub bằng mask để phần còn lại rỗng, có thể dùng `dp[0]` đã định nghĩa; tính hợp lệ còn theo yêu cầu nhóm của bài.

**Bài 7.** Cận thành `O(n·3ⁿ)`. Tiền xử lý giá trị chỉ phụ thuộc sub có thể làm phần đọc chi phí tại từng lượt hằng số, nhưng vẫn phải duyệt `3ⁿ` cặp nếu không có cấu trúc tổng hợp khác.

## 20. Danh sách tự kiểm tra trước khi nộp

1. Quan hệ cần duyệt là submask, proper submask hay supermask trong vũ trụ nào?
2. Tập rỗng và chính mask có được tính theo đúng đề không?
3. Vòng có dừng trước khi cập nhật tiếp từ `0` không?
4. Kiểu và literal dịch có đủ rộng, số vị trí dịch có hợp lệ không?
5. Phần bù có được giới hạn trong đúng `n` bit không?
6. Mask đầu vào có chắc không chứa bit ngoài vũ trụ không?
7. Tổng số lượt có được tính theo số bit bật hoặc `3ⁿ` đúng ngữ cảnh không?
8. Công việc bên trong mỗi lượt và lượng đầu ra đã được nhân vào cận chưa?
9. Các phép phân hoạch có giữ vai trò hai phía và tránh phụ thuộc tự thân không?
10. Đã đối chiếu toàn bộ mask của một miền nhỏ để kiểm tra thiếu, trùng và thứ tự dừng chưa?

Duyệt submask và supermask hiệu quả vì chỉ đi qua những cấu hình thuộc đúng quan hệ bao hàm. Khi tập rỗng, vũ trụ và tổng số trạng thái được quản lý rõ, các công thức bit ngắn có thể trở thành nền tảng đáng tin cho vét cạn và quy hoạch động trên tập con.