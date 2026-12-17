# Đếm bit, tìm bit thấp nhất và sử dụng hàm hỗ trợ

Một mặt nạ bit có thể biểu diễn một tập phần tử, nhưng nhiều lời giải cần hơn phép kiểm tra một bit riêng lẻ: tập đang có bao nhiêu phần tử, phần tử có chỉ số nhỏ nhất là ai và làm thế nào chỉ duyệt những phần tử đang được chọn.

Ba đại lượng thường bị nhầm là:

- **Số bit 1:** có bao nhiêu vị trí đang bật.
- **Giá trị bit 1 thấp nhất:** một mặt nạ chỉ còn bit 1 ở vị trí nhỏ nhất.
- **Chỉ số bit 1 thấp nhất:** vị trí nguyên của bit đó, thường đánh số từ `0`.

Ví dụ `44 = 00101100₂` có `3` bit 1; bit 1 thấp nhất có giá trị `4`, ở chỉ số `2`. Ba kết quả `3`, `4`, `2` phục vụ ba mục đích khác nhau.

Bài học sử dụng mặt nạ không dấu 64 bit, giải thích các công thức, giới thiệu hàm hỗ trợ và triển khai một bài xử lý tập con mà không liệt kê toàn bộ `2^n` trạng thái.

## 1. Quy ước về vị trí và kiểu dữ liệu

Đánh số bit từ phải sang trái, bắt đầu tại `0`:

```text
Chỉ số: 7 6 5 4 3 2 1 0
Bit:    0 0 1 0 1 1 0 0
```

Các bit 1 của `44` ở vị trí `2`, `3`, `5`. Nếu bit `i` biểu diễn phần tử `i`, mặt nạ này tương ứng với tập `{2,3,5}`.

Trong C++ dùng:

```cpp
#include <cstdint>
using Mask = std::uint64_t;
```

Các chỉ số bit hợp lệ là `0..63`. Tạo mặt nạ cho bit `i` bằng:

```cpp
Mask bit = Mask{1} << i;  // dieu kien: 0 <= i < 64
```

Không dùng `1 << i` cho một vị trí lớn rồi mới gán vào biến 64 bit. Phép dịch được thực hiện theo kiểu của toán hạng bên trái trước khi gán; hằng `1` thường có kiểu `int` với độ rộng nhỏ hơn.

Cũng không dịch một từ 64 bit đi `64` vị trí. Số lần dịch phải nhỏ hơn độ rộng của kiểu, ngay cả khi bạn muốn tạo một mặt nạ gồm đủ 64 bit 1.

Dùng kiểu không dấu giúp phép trừ và lấy đối của mặt nạ tuân theo số học modulo `2^64`. Không cần dựa vào việc số có dấu xử lý tràn hoặc dịch như thế nào.

## 2. Đếm số bit 1 bằng cách quét các vị trí

Một cách trực tiếp là kiểm tra mọi bit:

```cpp
int countBitsByScanning(Mask x) {
    int result = 0;
    for (int i = 0; i < 64; ++i) {
        if ((x & (Mask{1} << i)) != 0) {
            ++result;
        }
    }
    return result;
}
```

Hàm trả số trong khoảng `0..64`. Với `x=0`, không có vị trí nào bật nên kết quả là `0`.

Nếu gọi độ rộng từ là `W`, cách này dùng `Θ(W)` lần kiểm tra. Với kiểu cố định 64 bit, số bước bị chặn bởi `64`, nhưng vẫn có ích khi phân biệt nó với cách chỉ thực hiện một lượt cho mỗi bit 1.

Đối với một tập con nằm trong `n` bit thấp, có thể chỉ quét `0..n-1` nếu đã bảo đảm ngoài miền đó không có bit bật.

## 3. Xóa bit 1 thấp nhất bằng x & (x-1)

Giả sử `x` khác `0`. Gọi `t` là vị trí bit 1 thấp nhất. Dạng nhị phân của nó có thể viết:

```text
x:      P 1 0 0 ... 0
x - 1:  P 0 1 1 ... 1
```

Có đúng `t` số 0 ở cuối `x`. Khi trừ `1`:

- Bit 1 thấp nhất trở thành 0.
- Các bit 0 phía sau nó trở thành 1.
- Phần tiền tố `P` giữ nguyên.

Vì vậy:

```cpp
x & (x - 1)
```

giữ nguyên mọi bit 1 khác và xóa đúng bit 1 thấp nhất.

### Ví dụ với 44

```text
x     = 00101100 = 44
x - 1 = 00101011 = 43
AND   = 00101000 = 40
```

Lặp tiếp:

```text
44 -> 40 -> 32 -> 0
```

Có ba lần xóa, tương ứng ba bit 1 ban đầu.

### Đếm bit theo cách Kernighan

```cpp
int countBitsPortable(Mask x) {
    int result = 0;
    while (x != 0) {
        x &= x - Mask{1};
        ++result;
    }
    return result;
}
```

Nếu mặt nạ có `k` bit 1, thân vòng lặp chạy đúng `k` lần. Chi phí là `Θ(k)` cho `k>0`, và hằng số khi `x=0`.

Không dùng `do...while` nếu muốn mặt nạ 0 có số bit bằng 0: thực hiện thân ít nhất một lần có thể làm bộ đếm tăng sai ngay trên tập rỗng.

## 4. Tách giá trị bit 1 thấp nhất

Đặt:

```cpp
Mask lowestBit(Mask x) {
    return x & (Mask{0} - x);
}
```

Với kiểu không dấu 64 bit, `Mask{0}-x` là đối theo modulo `2^64`. Công thức thường được viết ngắn là `x & -x`, nhưng cách ghi ở trên thể hiện rõ phép toán không dấu.

Nếu `x` khác 0 và có `t` bit 0 tận cùng, kết quả là:

\[
lowbit(x)=2^t.
\]

Có thể hiểu đối không dấu bằng phép đảo các bit rồi cộng `1`. Các bit thấp hơn `t` vẫn là 0; bit `t` là 1; các bit cao hơn có mẫu đối với phần tương ứng của `x`. Khi AND với `x`, chỉ còn bit `t`.

Ví dụ:

```text
x        = ...00101100
0 - x    = ...11010100
AND      = ...00000100
```

Vậy `lowestBit(44)=4`, không phải `2`.

### Trường hợp x = 0

Công thức cho kết quả `0`. Điều này biểu diễn “không có bit 1 để tách”, không phải một bit ở vị trí nào đó.

Không suy từ `lowbit=0` ra một chỉ số hợp lệ để truy cập mảng.

### Ba cách xóa cùng một bit

Với `x != 0`, nếu `bit = lowestBit(x)` thì ba biểu thức sau cùng cho mặt nạ sau khi xóa bit 1 thấp nhất:

```cpp
x & (x - Mask{1})
x ^ bit
x - bit
```

Ở đây `bit` chắc chắn đang bật trong `x`. Nếu XOR với một bit chưa bật, thao tác sẽ bật nó lên thay vì xóa; tính tương đương không được áp dụng tùy ý cho mọi mặt nạ `bit`.

## 5. Từ giá trị bit sang chỉ số bit

Giá trị bit `4` tương ứng với chỉ số `2` vì `4=2²`. Để truy cập phần tử của tập, cần chỉ số, không dùng trực tiếp giá trị bit làm chỉ số mảng.

Một hàm C++17 thuần dùng vòng dịch có thể viết:

```cpp
int lowestBitIndexPortable(Mask x) {
    if (x == 0) {
        return -1;
    }

    int index = 0;
    while ((x & Mask{1}) == 0) {
        x >>= 1;
        ++index;
    }
    return index;
}
```

Hàm trả:

- `-1` nếu không có bit 1.
- Chỉ số `0..63` nếu mặt nạ khác `0`.

Số lần dịch bằng số bit 0 tận cùng. Có thể phải dịch tới `63` lần nếu chỉ bit cao nhất bật.

Đại lượng này chính là số bit 0 ở cuối biểu diễn nhị phân, thường gọi là **trailing zeros**. Với `44`, có hai bit 0 ở cuối nên chỉ số bit 1 thấp nhất là `2`.

Không nhầm với số bit 0 ở đầu biểu diễn hoặc chỉ số bit 1 cao nhất. Với `44`, chỉ số thấp nhất là `2`, cao nhất là `5`, số bit 1 là `3`.

Dùng phép toán nguyên hoặc hàm đếm số 0 tận cùng diễn đạt trực tiếp mục tiêu. Không cần chuyển sang số thực để tính `log2(lowbit)`, đồng thời vẫn phải xử lý riêng trường hợp không có bit 1.

## 6. Hàm hỗ trợ của GCC và Clang

Trong môi trường C++17 dùng GCC hoặc Clang, các hàm tích hợp thường gặp gồm:

| Hàm | Kiểu đối số tương ứng | Ý nghĩa | Với đối số 0 |
|---|---|---|---|
| `__builtin_popcount` | `unsigned int` | Số bit 1 | Trả `0` |
| `__builtin_popcountll` | `unsigned long long` | Số bit 1 | Trả `0` |
| `__builtin_ctz` | `unsigned int` | Số bit 0 tận cùng | Không có kết quả được định nghĩa để sử dụng |
| `__builtin_ctzll` | `unsigned long long` | Số bit 0 tận cùng | Không có kết quả được định nghĩa để sử dụng |

Đây là phần mở rộng của các bộ dịch đó, không phải tên hàm chuẩn được bảo đảm bởi riêng tiêu chuẩn C++17.

### Bọc hàm để có quy ước an toàn cho mặt nạ 0

```cpp
int countBitsFast(Mask x) {
    return __builtin_popcountll(static_cast<unsigned long long>(x));
}

int lowestBitIndexFast(Mask x) {
    if (x == 0) {
        return -1;
    }
    return __builtin_ctzll(static_cast<unsigned long long>(x));
}
```

Điều kiện `x==0` phải được kiểm tra **trước khi** gọi `__builtin_ctzll`. Không gọi hàm rồi mới xem kết quả có hợp lý không.

### Chọn đúng độ rộng

Trên các môi trường phổ biến có `unsigned int` 32 bit, truyền một mặt nạ 64 bit vào `__builtin_popcount` làm mất các bit cao khi chuyển đối số sang kiểu của hàm.

Ví dụ:

```cpp
Mask x = Mask{1} << 40;
```

Mặt nạ này có đúng `1` bit 1, ở vị trí `40`. Phải dùng phiên bản đủ rộng như `__builtin_popcountll` và `__builtin_ctzll`, thay vì dựa vào kiểu của biến nhận kết quả.

Ép kết quả sang `long long` sau khi đã gọi sai phiên bản không khôi phục các bit đã bị mất ở đối số.

### Có phải luôn là một lệnh CPU?

Trong mô hình phân tích với từ máy độ rộng cố định, thường coi các hàm hỗ trợ trên là thao tác `O(1)`. Số lệnh thực tế còn phụ thuộc bộ dịch, lựa chọn biên dịch và kiến trúc đích.

Không cần giả định máy chấm có một lệnh phần cứng cụ thể để chứng minh tính đúng đắn. Cũng không suy thời gian thực chỉ từ tên `builtin` mà bỏ qua số lần gọi trong thuật toán.

## 7. Hàm chuẩn trong C++20

Nếu môi trường cho phép C++20, header `<bit>` cung cấp các hàm chuẩn cho kiểu số nguyên không dấu:

```cpp
#include <bit>
#include <cstdint>

std::uint64_t x = 44;
int count = std::popcount(x);       // 3
int trailing = std::countr_zero(x); // 2
bool single = std::has_single_bit(x); // false
```

Cần phân biệt quy ước khi đối số bằng `0`:

| Hàm trên `std::uint64_t` | Kết quả với 0 |
|---|---:|
| `std::popcount` | 0 |
| `std::countr_zero` | 64 |
| `std::has_single_bit` | `false` |

`std::countr_zero(0)` trả độ rộng kiểu, không trả chỉ số bit 1. Nếu muốn cùng hợp đồng `-1` cho mặt nạ rỗng:

```cpp
int lowestBitIndexStandard(std::uint64_t x) {
    return x == 0 ? -1 : std::countr_zero(x);
}
```

Đoạn này cần C++20. Chỉ thêm `<bit>` không biến một chương trình đang biên dịch theo C++17 thành chương trình được bảo đảm có các hàm C++20.

Khi chọn cách viết, chốt cả phiên bản ngôn ngữ lẫn bộ dịch của môi trường chấm. Phần chương trình hoàn chỉnh ở dưới dùng C++17 trên GCC/Clang và ghi rõ các hàm mở rộng tương ứng.

## 8. Chỉ duyệt các bit đang bật

Để xử lý các phần tử của một tập con, không nhất thiết kiểm tra mọi vị trí:

```cpp
for (Mask remaining = mask; remaining != 0;
     remaining &= remaining - Mask{1}) {
    int index = lowestBitIndexFast(remaining);
    // Xu ly phan tu index.
}
```

Mỗi lượt:

1. Xác định chỉ số bit 1 thấp nhất còn lại.
2. Xử lý phần tử đó.
3. Xóa đúng bit vừa xử lý.

Nếu mặt nạ có `k` bit 1, thân vòng lặp chạy đúng `k` lần. `remaining` là bản sao nên mặt nạ gốc không bị mất thông tin.

Với `mask=44`:

| remaining trước lượt | Bit thấp nhất | Chỉ số xử lý | remaining sau lượt |
|---:|---:|---:|---:|
| 44 | 4 | 2 | 40 |
| 40 | 8 | 3 | 32 |
| 32 | 32 | 5 | 0 |

Với `mask=0`, thân vòng lặp không chạy, nên không có lần gọi tìm chỉ số trên mặt nạ rỗng.

### Không truy cập bằng giá trị bit

Nếu `bit=32`, phần tử tương ứng có chỉ số `5`, không phải `32`. Những câu lệnh dạng `weight[bit]` thường sai nếu mảng được đánh số theo vị trí bit.

Giá trị bit thích hợp để bật, xóa hoặc kiểm tra trên mặt nạ. Chỉ số bit thích hợp để truy cập mảng dữ liệu gắn với phần tử.

## 9. Bài toán mẫu: thông tin của các tập phần tử được chọn

Có `n` phần tử, đánh số `0..n-1`, phần tử `i` có trọng số `w_i`. Mỗi truy vấn cho một mặt nạ `mask` biểu diễn tập được chọn.

Với mỗi truy vấn, in ba giá trị:

1. Số phần tử được chọn.
2. Tổng trọng số các phần tử được chọn.
3. Chỉ số nhỏ nhất được chọn; in `-1` nếu tập rỗng.

### Giới hạn và quy ước

- `0 ≤ n ≤ 64`.
- `1 ≤ q ≤ 200000`.
- `-10^9 ≤ w_i ≤ 10^9`.
- Nếu `n<64`, mặt nạ chỉ có thể bật các bit `0..n-1`.
- Nếu `n=64`, có thể sử dụng mọi bit của số không dấu 64 bit.
- Nếu `n=0`, mọi mặt nạ truy vấn đều bằng `0`.
- Mặt nạ được nhập dưới dạng số nguyên không âm ở hệ thập phân.

Bài chỉ xử lý những mặt nạ được cho. Dù có thể biểu diễn tập của `64` phần tử, thuật toán không liệt kê `2^64` tập con.

### Đầu vào

Dòng đầu chứa `n q`. Tiếp theo là `n` trọng số, rồi `q` mặt nạ. Các số có thể được ngăn cách bằng khoảng trắng hoặc xuống dòng.

### Ví dụ

```text
Input
6 4
3 -2 5 7 1 -4
44
0
1
63

Output
3 8 2
0 0 -1
1 3 0
6 10 0
```

Giải thích truy vấn `44`:

- Chọn các phần tử `2`, `3`, `5`.
- Có `3` phần tử.
- Tổng là `5+7-4=8`.
- Chỉ số nhỏ nhất là `2`.

Mặt nạ `63=111111₂` chọn toàn bộ sáu phần tử, tổng trọng số bằng `10`.

## 10. Chương trình C++17 trên GCC/Clang

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

using Mask = uint64_t;

int countBits(Mask x) {
    return __builtin_popcountll(static_cast<unsigned long long>(x));
}

int lowestBitIndex(Mask x) {
    if (x == 0) {
        return -1;
    }
    return __builtin_ctzll(static_cast<unsigned long long>(x));
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> weight(n);
    for (long long& value : weight) {
        cin >> value;
    }

    for (int query = 0; query < q; ++query) {
        Mask mask;
        cin >> mask;

        int count = countBits(mask);
        int firstIndex = lowestBitIndex(mask);
        long long sum = 0;

        for (Mask remaining = mask; remaining != 0;
             remaining &= remaining - Mask{1}) {
            int index = lowestBitIndex(remaining);
            sum += weight[index];
        }

        cout << count << ' ' << sum << ' ' << firstIndex << '\n';
    }
    return 0;
}
```

Đề đã bảo đảm không bật bit ngoài `0..n-1`, nên `weight[index]` là hợp lệ trong vòng lặp. Với `n=0`, mặt nạ bằng `0`; `firstIndex=-1` chỉ được in, không được dùng để truy cập mảng.

Tổng trọng số có trị tuyệt đối không vượt:

\[
64\cdot10^9=64000000000,
\]

nên dùng `long long`. Mặt nạ dùng kiểu không dấu vì có thể bật bit `63`; không lưu toàn bộ miền mặt nạ này trong một biến `long long` có dấu.

### Nếu cần C++17 không dùng hàm mở rộng

Có thể thay phần thân `countBits` bằng vòng xóa bit ở mục 3 và phần thân `lowestBitIndex` bằng vòng dịch ở mục 5. Phần còn lại của chương trình giữ cùng hợp đồng.

Bản vòng dịch có thể kiểm tra tới `63` vị trí trong mỗi lần tìm chỉ số. Đây là khác biệt về lượng công việc thực tế so với dùng hàm hỗ trợ, dù trong mô hình từ cố định 64 bit mọi lần gọi đều có một cận hằng số.

### Độ phức tạp

Gọi `k_j` là số bit 1 của mặt nạ truy vấn thứ `j`. Với các hàm hỗ trợ được xem là thao tác từ máy hằng số:

\[
T=O\left(n+q+\sum_{j=1}^{q}k_j\right).
\]

Vì `k_j ≤ 64`, cận thô là `O(n+64q)`. Bộ nhớ là `O(n)` cho các trọng số; các truy vấn được đọc và xử lý lần lượt.

Không có mảng gồm `2^n` trạng thái, nên việc dùng `n=64` không tạo ra yêu cầu bộ nhớ theo số tập con.

## 11. Các ứng dụng trực tiếp của ba thao tác

### Đếm số phần tử của tập

Nếu bit `i` biểu diễn phần tử `i`, số phần tử là `popcount(mask)`. Không dùng giá trị số học của mặt nạ làm kích thước tập.

Mặt nạ `32` chỉ có một phần tử, dù giá trị thập phân lớn hơn mặt nạ `7`, vốn có ba phần tử.

### Kiểm tra đúng một bit 1

```cpp
bool isSingleBit(Mask x) {
    return x != 0 && (x & (x - Mask{1})) == 0;
}
```

Phải có điều kiện `x!=0`. Với số không dấu, biểu thức `0 & (0-1)` vẫn bằng `0`; chỉ kiểm tra vế thứ hai sẽ nhận nhầm tập rỗng là tập một phần tử.

### Chọn phần tử có chỉ số nhỏ nhất

Tách `lowbit` nếu cần tiếp tục thao tác trên mặt nạ, hoặc lấy chỉ số bằng hàm trailing-zero nếu cần truy cập dữ liệu của phần tử đó.

Việc chọn chỉ số nhỏ nhất chỉ là thao tác trên biểu diễn. Nó không tự trở thành một lựa chọn tham lam tối ưu cho mọi bài toán trên tập con.

### Thu nhỏ một trạng thái tập con

Với `mask!=0`, đặt `previous=mask & (mask-1)`. Trạng thái `previous` bỏ đúng một phần tử, nên có thể dùng trong công thức:

\[
S[mask]=S[previous]+w_{index(lowbit(mask))},
\]

với `S[0]=0`.

Đây là quan hệ để tính tổng trọng số tập con nếu bài thật sự cần các trạng thái đó. Việc có công thức tiện không làm cho mảng `2^n` khả thi khi `n` quá lớn; phải kiểm tra giới hạn trước khi cấp phát.

## 12. Giới hạn mặt nạ vào n phần tử hợp lệ

Phép NOT `~mask` đảo mọi bit của kiểu 64 bit, không chỉ `n` bit đang biểu diễn tập hợp.

Nếu cần mặt nạ các phần tử chưa chọn, trước hết tạo `full` gồm `n` bit thấp bằng 1:

```cpp
Mask fullMask(int n) {
    // Dieu kien: 0 <= n <= 64.
    if (n == 64) {
        return ~Mask{0};
    }
    return (Mask{1} << n) - Mask{1};
}
```

- `n=0`: kết quả là `0`.
- `n=64`: xử lý riêng, không thực hiện phép dịch `1 << 64`.

Sau đó:

```cpp
Mask unused = fullMask(n) & ~mask;
```

Ví dụ `n=5`, `mask=00101₂` có hai phần tử được chọn. Phần chưa chọn là `11010₂`, có ba phần tử.

Nếu đếm bit của `~mask` trực tiếp theo từ 64 bit, kết quả là `62`, vì cả những bit từ vị trí `5` trở lên cũng bị đảo thành 1. Điều đó không phải số phần tử còn lại trong tập gồm năm phần tử.

`full ^ mask` cũng biểu diễn phần chưa chọn khi đã bảo đảm `mask` chỉ chứa bit thuộc `full`. Dạng `full & ~mask` thể hiện trực tiếp phép lấy phần bù trong miền hợp lệ.

## 13. Những lỗi thường gặp và cách nhận ra

### Nhầm giá trị bit với chỉ số

`lowestBit(44)=4`, nhưng chỉ số cần để truy cập mảng là `2`.

**Ca nhỏ:** dùng trọng số khác nhau ở vị trí `2` và `4`; mặt nạ chỉ bật bit `2` sẽ làm lỗi rõ ràng hơn mảng toàn giá trị bằng nhau.

### Gọi ctz trên 0

`__builtin_ctzll(0)` không có kết quả hợp lệ để dựa vào. Một máy cụ thể có thể biểu hiện theo một cách nhưng chương trình không được dùng điều đó làm hợp đồng.

**Ca nhỏ:** mặt nạ `0`, và kiểm tra hàm trả chỉ số `-1` mà không truy cập mảng.

### Dùng nhầm phiên bản 32 bit

Một mặt nạ có bit `40` hoặc `63` có thể bị cắt khi chuyển vào hàm nhận `unsigned int` trên môi trường 32 bit cho kiểu đó.

**Ca nhỏ:** chỉ bật một bit cao. Các mặt nạ chỉ dùng bit `0..10` không làm lộ lỗi này.

### Tạo bit bằng hằng sai kiểu

Gán kết quả của `1 << 40` vào biến 64 bit không khiến phép dịch ban đầu trở nên hợp lệ trên kiểu `int` 32 bit.

Dùng `Mask{1} << 40` ngay tại toán hạng trái.

### Nhận nhầm 0 là lũy thừa của 2

Điều kiện `(x & (x-1))==0` cần đi kèm `x!=0` nếu mục tiêu là đúng một bit 1.

### Xóa bit ngay trên biến còn cần giữ

Nếu dùng vòng `while(mask)` rồi cập nhật `mask &= mask-1`, mặt nạ gốc trở thành `0` sau khi duyệt.

Nếu còn cần nó cho kiểm tra hoặc xuất kết quả, duyệt trên bản sao `remaining`.

### Đếm bit của số có dấu mà không chốt ý nghĩa

“Bao nhiêu bit 1 của một số âm” chỉ có nghĩa khi đã chốt độ rộng và biểu diễn được xét. Chuyển `-1` sang mặt nạ không dấu 64 bit cho giá trị có cả `64` bit bật, không phải mặt nạ của trị tuyệt đối `1`.

Trong bài tập hợp, biểu diễn trực tiếp bằng kiểu không dấu giúp tránh trộn ý nghĩa số âm với ý nghĩa phần tử được chọn.

### Coi mặt nạ 64 bit là lý do để duyệt 2^64 trạng thái

Lưu được một tập và liệt kê được mọi tập là hai yêu cầu khác nhau. Bài mẫu chỉ xử lý `q` mặt nạ được nhập nên dùng được miền `64` bit mà không sinh toàn bộ tập con.

## 14. Ca đối chiếu cho các hàm hỗ trợ

Các số dưới đây là giá trị không dấu. Chỉ số bit đánh từ `0`, hàm tìm chỉ số trả `-1` cho mặt nạ rỗng.

| x | Số bit 1 | lowbit(x) | Chỉ số thấp nhất | x sau khi xóa bit thấp nhất |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | -1 | 0 |
| 1 | 1 | 1 | 0 | 0 |
| 8 | 1 | 8 | 3 | 0 |
| 12 | 2 | 4 | 2 | 8 |
| 44 | 3 | 4 | 2 | 40 |
| 63 | 6 | 1 | 0 | 62 |
| 9223372036854775808 | 1 | 9223372036854775808 | 63 | 0 |
| 18446744073709551615 | 64 | 1 | 0 | 18446744073709551614 |

Hai hàng cuối kiểm tra bit cao nhất và mặt nạ đủ 64 bit 1. Khi tự viết hằng trong C++, có thể tạo chúng bằng `Mask{1} << 63` và `~Mask{0}` để thể hiện rõ kiểu và ý nghĩa.

### Ca cho bài tổng trọng số

Ngoài ví dụ đầy đủ, nên tự đối chiếu:

- `n=0`, mặt nạ `0`: in `0 0 -1`.
- Chỉ chọn một phần tử có trọng số âm: số lượng vẫn là `1`, tổng âm và chỉ số đúng vị trí.
- Chọn tất cả phần tử: số lượng bằng `n`, tổng bằng tổng trọng số.
- Một mặt nạ thưa có bit thấp và bit cao: kiểm tra không bỏ các vị trí trên `31`.
- `n=64`, chỉ bật bit `63`: chỉ số phải là `63`, không phải `-1` hoặc `0`.

Đối với `n` nhỏ, có thể đối chiếu mỗi truy vấn bằng cách quét mọi chỉ số `i` và kiểm tra bit thứ `i`, thay vì dùng cùng một vòng xóa bit như thuật toán cần kiểm tra.

## 15. Kiểm tra bằng tính chất

Những tính chất sau giúp phát hiện sai sót mà không cần viết sẵn đáp án cho mọi mặt nạ.

### Mỗi lần xóa giảm số bit đúng một

Với `x!=0`:

\[
popcount(x)=1+popcount(x\mathbin{\&}(x-1)).
\]

Nếu vòng duyệt kết thúc, số lượt phải bằng số bit 1 ban đầu.

### Lowbit là một tập con một phần tử

Với `x!=0`, đặt `b=lowbit(x)`:

- `b!=0`.
- `(b & x)==b`.
- `b` có đúng một bit 1.
- Xóa `b` khỏi `x` cho cùng kết quả với `x & (x-1)`.

Với `x=0`, không áp dụng mệnh đề “đúng một bit 1”; `lowbit(0)=0`.

### Kiểm tra chỉ số tìm được

Nếu `index>=0`:

\[
Mask\{1\}\ll index=lowbit(x).
\]

Phải bảo đảm `index<64` trước phép dịch. Nếu quy ước trả `-1` cho mặt nạ rỗng, không dịch theo giá trị âm đó.

### Tổng qua một phần tử bị bỏ

Nếu `b` là bit thấp nhất đang bật và `i` là chỉ số của nó:

\[
sum(x)=sum(x\mathbin{\oplus}b)+w_i.
\]

Tính chất này giúp kiểm tra việc ánh xạ từ giá trị bit sang chỉ số dữ liệu.

Các cách đối chiếu và bảng kết quả là thiết kế kiểm thử để tự luyện. Bài không cung cấp benchmark, lần chạy chương trình hoặc verdict từ hệ thống chấm đã thực hiện.

## 16. Câu hỏi tự kiểm tra

### Câu 1: Với x = 40, ba đại lượng chính là gì?

**Gợi ý giải:** `40=101000₂` có hai bit 1 ở vị trí `3` và `5`. Số bit 1 là `2`, lowbit có giá trị `8`, chỉ số thấp nhất là `3`. Sau khi xóa bit thấp nhất còn `32`.

### Câu 2: Vì sao x & (x-1) không xóa tất cả bit 1?

**Gợi ý giải:** Trừ `1` chỉ đổi bit 1 thấp nhất thành 0 và đổi các bit 0 phía sau thành 1. Các bit cao hơn giữ nguyên. AND với `x` chỉ loại bit 1 thấp nhất.

### Câu 3: Tại sao lowestBitIndexFast phải kiểm tra x = 0 trước lời gọi ctzll?

**Gợi ý giải:** Hàm tích hợp không định nghĩa một kết quả để sử dụng cho đối số 0. Quy ước `-1` là hợp đồng của hàm bọc, phải được xử lý trước khi gọi hàm tích hợp.

### Câu 4: std::countr_zero(0) trên uint64_t có trả -1 không?

**Gợi ý giải:** Không. Trong C++20, nó trả độ rộng kiểu là `64`. Nếu muốn `-1`, cần tự kiểm tra rỗng. Không dùng `64` làm chỉ số truy cập phần tử của tập 64 phần tử.

### Câu 5: Một mặt nạ có giá trị 32 có nhiều phần tử hơn mặt nạ 7 không?

**Gợi ý giải:** Không. `32=100000₂` có một phần tử, còn `7=111₂` có ba phần tử. Giá trị số học và số phần tử của tập không tăng giảm cùng nhau.

### Câu 6: Với n = 5, tại sao popcount(~mask) có thể không bằng số phần tử chưa chọn?

**Gợi ý giải:** Phép NOT đảo toàn bộ 64 bit. Cần lấy phần bù trong năm bit hợp lệ bằng `fullMask(5) & ~mask`, rồi mới đếm.

### Câu 7: Nếu i = 63, viết Mask bit = 1 << i có đủ an toàn vì biến bit là 64 bit không?

**Gợi ý giải:** Không. Kiểu phép dịch do toán hạng trái quyết định trước khi gán. Viết `Mask{1} << i` và bảo đảm `0≤i<64`.

### Câu 8: Lưu được mặt nạ n = 64 có nghĩa là dùng được một mảng dp cho mọi tập con không?

**Gợi ý giải:** Không. Một mặt nạ chỉ chiếm một từ 64 bit, còn số trạng thái là `2^64`. Phải phân tích số mặt nạ thật sự được xử lý và bộ nhớ của thuật toán, không chỉ độ rộng của một mặt nạ.