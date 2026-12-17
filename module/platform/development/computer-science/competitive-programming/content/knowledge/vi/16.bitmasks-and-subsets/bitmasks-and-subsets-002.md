# Thao tác bật, tắt, đảo và kiểm tra một bit

Một bit có hai trạng thái `0` và `1`. Khi mỗi bit đại diện cho một đối tượng, một số nguyên có thể lưu một tập các đối tượng đang được chọn, đã thăm hoặc được bật. Các phép toán bit cho phép thay đổi một trạng thái mà giữ nguyên những trạng thái khác.

Để dùng đúng trong lập trình thi đấu, cần phân biệt bật, tắt và đảo; chọn kiểu số phù hợp; và bảo đảm vị trí dịch nằm trong độ rộng của kiểu. Một công thức bit ngắn vẫn có thể sai nếu nó dùng nhầm phép cộng, phép trừ hoặc dịch một literal quá hẹp.

Bài học dùng chỉ số bit từ `0`, với bit `0` là bit thấp nhất ở bên phải khi viết nhị phân.

## 1. Một số nguyên biểu diễn tập trạng thái

Giả sử có năm đối tượng, đánh số `0..4`. Dùng năm bit thấp:

```text
Chỉ số bit:  4 3 2 1 0
mask:        0 1 0 0 1
```

`mask = 01001₂ = 9` biểu diễn các đối tượng `0` và `3` đang bật.

Bit vị trí `i` có giá trị trọng số `2ⁱ`. Vì vậy số chỉ có bit `i` bật là:

```text
bit = 1 dịch trái i vị trí
```

Trong C++ với kiểu không dấu 64 bit:

```cpp
using Mask = std::uint64_t;
Mask bit = Mask{1} << i;
```

Tiền điều kiện là `0 ≤ i < 64` trên kiểu đã chọn. `Mask{1}` làm toán hạng trái có đúng kiểu rộng ngay trước phép dịch.

Bitmask là một biểu diễn, không tự biến mọi thuật toán trên tập thành hiệu quả. Dù có thể lưu một tập trong một số, duyệt mọi tập con của `n` phần tử vẫn có `2ⁿ` trạng thái.

## 2. Bốn phép logic bit cơ bản

Các toán tử bit làm việc trên từng cặp bit tương ứng.

| Bit `a` | Bit `b` | `a & b` | `a | b` | `a ^ b` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 |

- AND `&` chỉ giữ bit có ở cả hai.
- OR `|` bật bit có ở ít nhất một phía.
- XOR `^` bật bit khi hai phía khác nhau.
- NOT `~` đảo từng bit trong độ rộng kiểu số C++ đang xét sau các quy tắc kiểu liên quan.

Với kiểu `Mask` không dấu đã chọn, `~bit` có bit `i` bằng `0`, mọi bit khác trong 64 bit bằng `1`. Nó là công cụ để tắt đúng một bit qua AND.

Các toán tử `&&`, `||`, `!` là toán tử logic điều kiện, không thay thế các phép toán từng bit trên một mask nhiều trạng thái.

## 3. Bật một bit bằng OR

Muốn bảo đảm bit `i` bằng `1`:

```cpp
mask |= Mask{1} << i;
```

Tại vị trí `i`, OR với `1` cho `1` dù trạng thái trước là gì. Các vị trí khác OR với `0` nên giữ nguyên.

Ví dụ với `mask = 01001₂`, bật bit `2`:

```text
  01001
| 00100
-------
  01101
```

Bật lại bit `2` vẫn là `01101₂`. Đây là tính **lũy đẳng** của thao tác bật: thực hiện nhiều lần liên tiếp có cùng tác dụng như một lần.

### Vì sao không dùng cộng?

```cpp
mask += Mask{1} << i;
```

chỉ có thể tình cờ giống bật khi bit đó trước đang tắt. Nếu bit đã bật, phép cộng có thể gây nhớ sang bit khác.

Ví dụ `mask = 00001₂`, muốn bật bit `0` lần nữa. OR giữ `00001₂`, còn cộng thêm `1` thành `00010₂`, vừa tắt bit `0` vừa bật bit `1` sai ý nghĩa.

Cộng là một phép toán số học; OR là phép hợp các trạng thái. Không dùng chúng thay nhau nếu tiền điều kiện không được bảo đảm rõ.

## 4. Tắt một bit bằng AND với mặt nạ đảo

Muốn bảo đảm bit `i` bằng `0`:

```cpp
mask &= ~(Mask{1} << i);
```

Mặt nạ phụ chỉ có vị trí `i` bằng `0`. AND làm bit đó tắt, giữ mọi vị trí khác.

Ví dụ với năm bit thấp:

```text
  01101
& 10111
-------
  00101
```

Đó là tắt bit `3`. Trong kiểu 64 bit, mặt nạ thật còn có nhiều bit `1` phía cao; bảng chỉ hiển thị năm bit đang quan tâm.

Tắt lại bit đã tắt không làm thay đổi mask. Thao tác tắt cũng lũy đẳng.

### Vì sao không dùng trừ?

```cpp
mask -= Mask{1} << i;
```

không phải cách tổng quát để tắt. Nếu bit `i` đang tắt, phép trừ có thể mượn từ các vị trí cao hơn và làm đổi nhiều bit, hoặc quay vòng theo số học không dấu.

Ví dụ `mask = 01000₂`, trừ `00100₂` cho `00100₂`. Nhưng tắt bit `2`, vốn đã tắt, phải giữ nguyên `01000₂`.

Một phép trừ chỉ nên được dùng theo một đẳng thức số học đã có tiền điều kiện, không thay thao tác tập hợp một cách máy móc.

## 5. Đảo một bit bằng XOR

Muốn đổi `0` thành `1`, `1` thành `0` tại vị trí `i`:

```cpp
mask ^= Mask{1} << i;
```

XOR với `1` đảo bit đích; XOR với `0` giữ các bit khác.

Ví dụ:

```text
  01001
^ 01000
-------
  00001
```

Đảo bit `3` lần nữa khôi phục `01001₂`.

Thao tác đảo không lũy đẳng. Nó có tính tự hoàn tác:

```text
(mask XOR bit) XOR bit = mask
```

Dùng XOR để “bật nếu chưa bật” sẽ tắt một bit vốn đã bật. Nếu đề yêu cầu gán trạng thái bật, dùng OR; nếu đề yêu cầu chuyển trạng thái, dùng XOR.

Trong quay lui, XOR có thể tiện để đảo rồi đảo lại khi bạn kiểm soát đúng số lần thao tác. Nhưng nếu có nhánh thoát sớm hoặc cùng bit bị thay đổi bởi nhiều lớp, phải giữ cơ chế hoàn tác rõ; một thao tác ngắn không tự bảo đảm vòng đời trạng thái đúng.

## 6. Kiểm tra một bit và gán theo giá trị logic

Kiểm tra bit `i` có bật không:

```cpp
bool is_on = (mask & (Mask{1} << i)) != 0;
```

AND giữ lại chỉ bit đích. Kết quả bằng `0` khi tắt và bằng `2ⁱ` khi bật.

### Không luôn so với 1

```cpp
(mask & (Mask{1} << i)) == 1
```

chỉ có thể đúng theo ý kiểm tra bật ở bit `0`. Với bit `3` bật, giá trị phép AND là `8`, không phải `1`.

Có thể dùng cách dịch phải trên kiểu không dấu:

```cpp
bool is_on = ((mask >> i) & Mask{1}) != 0;
```

Vẫn cần `i` nằm trong miền dịch hợp lệ.

### Gán bit thành một giá trị cho trước

Nếu `enabled` là một điều kiện logic:

```cpp
Mask bit = Mask{1} << i;
if (enabled) {
    mask |= bit;
} else {
    mask &= ~bit;
}
```

Đây là gán, không phải toggle. Cách viết nhánh rõ ràng thường dễ kiểm tra hơn một biểu thức số học rút gọn khi mới học.

### Luôn đặt ngoặc để thể hiện ý định

Dùng:

```cpp
if ((mask & bit) == 0) {
    // Bit dang tat.
}
```

Không viết một biểu thức thiếu ngoặc rồi dựa vào việc người đọc nhớ toàn bộ độ ưu tiên của toán tử so sánh và toán tử bit. Một kết quả so sánh logic bị AND nhầm có thể làm mã biên dịch được nhưng kiểm tra sai.

## 7. Bảng công thức thống nhất

Với `bit = Mask{1} << i`:

| Yêu cầu | Biểu thức |
|---|---|
| Bật bit i | `mask |= bit` |
| Tắt bit i | `mask &= ~bit` |
| Đảo bit i | `mask ^= bit` |
| Kiểm tra bật | `(mask & bit) != 0` |
| Kiểm tra tắt | `(mask & bit) == 0` |
| Gán bật/tắt | OR nếu bật, AND với NOT nếu tắt |

Các phép này thay đúng bit mục tiêu và giữ mọi bit khác, theo bảng chân trị.

Những tính chất nên dùng để tự kiểm tra:

```text
set(set(mask,i),i) = set(mask,i)
clear(clear(mask,i),i) = clear(mask,i)
flip(flip(mask,i),i) = mask
has(set(mask,i),i) = true
has(clear(mask,i),i) = false
```

Thao tác trên hai bit khác nhau có thể đổi thứ tự mà giữ kết quả theo các phép độc lập tương ứng. Nhưng bật rồi tắt **cùng một bit** có kết quả khác tắt rồi bật; hành vi cuối do thao tác cuối quyết định.

## 8. C++: độ rộng toán hạng trái quyết định phép dịch

Một bẫy phổ biến:

```cpp
std::uint64_t bit = 1 << i;
```

Literal `1` có kiểu `int`. Phép dịch được thực hiện theo kiểu của toán hạng và các quy tắc thăng hạng trước khi gán sang 64 bit. Biến đích rộng không tự làm phép dịch trước đó rộng lên.

Trong môi trường `int` 32 bit, dịch với số vị trí từ `32` trở lên không hợp lệ cho toán hạng đã thăng hạng rộng `32` bit. Các phép dịch liên quan dấu cũng có quy tắc cần tránh phụ thuộc ngoài ý định.

Dùng ngay từ đầu:

```cpp
std::uint64_t bit = std::uint64_t{1} << i;
```

và kiểm tra `0 ≤ i < 64`.

### Không dịch bằng độ rộng kiểu

```cpp
Mask{1} << 64
```

không phải cách tạo một bit cao hơn của kiểu 64 bit. Số vị trí dịch phải nhỏ hơn độ rộng toán hạng sau thăng hạng. Dịch một số vị trí âm cũng không hợp lệ.

Với kiểu không dấu rộng `64`, vị trí `63` vẫn có thể là một bit đích hợp lệ. Số cần in dưới dạng thập phân hoặc chuyển sang kiểu có dấu phải được đánh giá theo hợp đồng riêng, không tự coi bit cao nhất là một lỗi chỉ vì nó không vừa số có dấu cùng độ rộng.

### Vì sao ưu tiên kiểu không dấu cho mask?

Mask biểu diễn một tập bit cố định, không cần ý nghĩa số âm. Dùng kiểu không dấu giúp tránh phải diễn giải dấu và các phép dịch số âm trong các bài tập hợp thông thường.

Điều đó không bỏ tiền điều kiện của phép dịch hoặc tạo thêm bộ nhớ. Một mask 64 bit vẫn chỉ có các vị trí `0..63`, không lưu được tùy ý nhiều đối tượng trong một biến đó.

## 9. Đảo trong toàn bộ kiểu khác đảo trong một tập n bit

Giả sử chỉ có `n = 5` đối tượng. `~mask` trên kiểu 64 bit đảo cả những bit cao không thuộc năm đối tượng.

Để lấy phần bù trong vũ trụ năm bit, cần một mặt nạ có đúng năm bit thấp bật:

```text
full = 11111₂
complement = full AND NOT mask
```

Tổng quát với kiểu `Mask` 64 bit và `0 ≤ n ≤ 64`:

```cpp
Mask full;
if (n == 64) {
    full = ~Mask{0};
} else {
    full = (Mask{1} << n) - 1;
}
Mask complement = full & ~mask;
```

Khi `n = 0`, nhánh sau cho `full = 0`, đúng tập vũ trụ rỗng. Khi `n = 64`, xử lý riêng tránh phép dịch bằng `64` không hợp lệ.

Nếu đã chứng minh mask không có bit ngoài vũ trụ, cũng có:

```cpp
Mask complement = full ^ mask;
```

Nhưng nếu mask chứa bit cao ngoài miền, XOR với `full` vẫn giữ các bit cao đó. Biểu thức `full & ~mask` chỉ giữ phần thuộc vũ trụ theo định nghĩa.

Đừng nhầm NOT của mặt nạ một bit trong thao tác tắt với phần bù của cả tập. `mask &= ~bit` không tạo thêm bit cao mới, vì AND chỉ giữ các bit vốn đã có trong mask.

## 10. Chương trình C++17 quản lý trạng thái

### Đặc tả

Có `1 ≤ n ≤ 64` đối tượng, ban đầu đều tắt, số thứ tự từ `0` đến `n - 1`. Có `0 ≤ q ≤ 200000` lệnh:

```text
SET i:   bật i
CLEAR i: tắt i
FLIP i:  đảo i
HAS i:   in 1 nếu bật, 0 nếu tắt
```

Đầu vào bảo đảm lệnh thuộc bốn loại trên và chỉ số hợp lệ. Chỉ `HAS` tạo dòng kết quả.

```cpp
#include <cstdint>
#include <iostream>
#include <string>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;
    using Mask = std::uint64_t;
    Mask mask = 0;

    for (int query = 0; query < q; ++query) {
        string command;
        int index;
        cin >> command >> index;

        Mask bit = Mask{1} << index;
        if (command == "SET") {
            mask |= bit;
        } else if (command == "CLEAR") {
            mask &= ~bit;
        } else if (command == "FLIP") {
            mask ^= bit;
        } else {
            cout << ((mask & bit) != 0 ? 1 : 0) << '\n';
        }
    }
}
```

Ca tự đối chiếu:

```text
5 9
SET 0
SET 3
HAS 3
FLIP 0
HAS 0
FLIP 3
HAS 3
CLEAR 3
HAS 3
```

Đầu ra:

```text
1
0
0
0
```

`CLEAR 3` ở cuối thực hiện trên một bit đã tắt và phải giữ nguyên trạng thái. Đây là ca minh họa để tự chạy, không phải báo cáo chương trình đã được thực thi.

### Chứng minh theo số lệnh

Ban đầu mask bằng `0`, đúng mọi đối tượng tắt. Mỗi lệnh thay hoặc kiểm tra đúng vị trí theo các bảng chân trị, giữ các bit khác. Vì vậy sau mỗi lệnh, bit `i` biểu diễn đúng trạng thái của đối tượng `i`.

Các vị trí cập nhật đều trong `0..n - 1`, nên không tạo bit ngoài vũ trụ. Mỗi thao tác bit trên kiểu máy cố định có chi phí hằng số trong mô hình bài này; tổng xử lý `O(q)`, bộ nhớ trạng thái `O(1)` ngoài các phần nhập xuất.

Nếu API nhận chỉ số chưa được bảo đảm, phải kiểm tra miền **trước** khi tạo `bit`. Kiểm tra sau phép dịch không ngăn được một phép dịch không hợp lệ đã xảy ra.

## 11. Python: cùng công thức, nhưng số nguyên không có độ rộng cố định

Các thao tác:

```python
bit = 1 << index
mask |= bit       # bat
mask &= ~bit      # tat
mask ^= bit       # dao
is_on = (mask & bit) != 0
```

Công thức làm việc thuận tiện với một mask không âm, các chỉ số hợp lệ. Một giao diện đơn giản:

```python
def set_bit(mask, index):
    return mask | (1 << index)


def clear_bit(mask, index):
    return mask & ~(1 << index)


def flip_bit(mask, index):
    return mask ^ (1 << index)


def has_bit(mask, index):
    return (mask & (1 << index)) != 0
```

Các hàm giả sử `index ≥ 0`, và bộ gọi còn phải kiểm tra `index < n` nếu chỉ có `n` đối tượng.

Python có thể tạo số nguyên với bit cao hơn `63`, nhưng nó vẫn ngoài vũ trụ nếu bài chỉ có `n` đối tượng. Khả năng biểu diễn số không thay yêu cầu đúng miền của bài.

### NOT trong Python

Python không dùng một độ rộng máy cố định cho số nguyên theo cách một `uint64_t` dùng. Có đẳng thức:

```text
~mask = -mask - 1
```

Với `mask = 5`, `~mask = -6`, không phải một mask năm bit tùy ý.

Muốn phần bù trong `n` bit:

```python
full = (1 << n) - 1
complement = full & ~mask
```

Nếu mask đã được giới hạn trong `full`, có thể dùng `full ^ mask`.

Các phép bit của số âm cần cách diễn giải mở rộng dấu; trong bài biểu diễn tập hữu hạn cơ bản, giữ mask không âm và hạn chế vào vũ trụ giúp hợp đồng đơn giản hơn.

### Chi phí với mask rất dài

Với số nguyên Python có nhiều bit, một phép toán có thể phải xử lý nhiều phần của biểu diễn, không luôn có chi phí hằng số độc lập số bit. Khi `n` nhỏ cố định như ví dụ `64`, mô hình thao tác nhanh phù hợp thực hành; khi mask có hàng triệu bit, cần tính chi phí theo độ dài biểu diễn và số thao tác.

## 12. Từ thao tác từng bit đến phép toán tập hợp

Nếu hai mask `A`, `B` cùng biểu diễn tập con của một vũ trụ:

```text
Hợp:               A | B
Giao:              A & B
Khác nhau:         A ^ B
Phần thuộc A bỏ B: A & ~B
```

Kiểm tra `A` là tập con của `B`:

```cpp
bool subset = (A & B) == A;
```

hoặc kiểm tra không có bit thuộc A mà không thuộc B:

```cpp
bool subset = (A & ~B) == 0;
```

Các biểu thức cần cùng hợp đồng về vũ trụ và kiểu. Nếu một mask có bit cao ngoài miền, kết luận tập hợp có thể không theo ý nghĩa mà bộ gọi muốn, dù biểu thức máy vẫn tính được.

Phép gộp XOR không phải hợp khi A và B có phần chung: bit có ở cả hai bị tắt. Chỉ khi hai tập rời nhau mới có `A ^ B = A | B`.

Tương tự, cộng hai mask không phải phép hợp tổng quát. Khi có bit trùng, nhớ số học có thể tạo trạng thái khác.

## 13. Một số hệ quả nhỏ từ thao tác bit

### Xóa bit bật thấp nhất

Với mask không dấu khác `0`:

```cpp
mask &= mask - 1;
```

làm tắt đúng bit bật thấp nhất. Phép trừ `1` đảo chuỗi bit `0` phía thấp thành `1` và đổi bit `1` thấp nhất thành `0`; AND với mask cũ giữ các bit cao, xóa các thay đổi thấp.

Ví dụ:

```text
mask     = 10100
mask - 1 = 10011
AND      = 10000
```

Đây là một đẳng thức có mục đích riêng. Nó không thay công thức `mask &= ~bit` khi muốn tắt một vị trí tùy ý.

### Đếm số bit bật bằng cách xóa dần

```cpp
int count_on_bits(Mask mask) {
    int count = 0;
    while (mask != 0) {
        mask &= mask - 1;
        ++count;
    }
    return count;
}
```

Hàm nhận bản sao để không làm mất mask của bộ gọi. Số lần lặp bằng số bit bật, không vượt `64` với kiểu của bài. Trạng thái rỗng trả `0` vì không vào vòng.

### Kiểm tra chỉ có một bit bật

```cpp
bool exactly_one = (mask != 0) && ((mask & (mask - 1)) == 0);
```

Cần điều kiện khác `0`. Không có nó, mask rỗng có thể bị diễn giải sai là có đúng một bit.

Những hệ quả này hữu ích cho xử lý tập con, nhưng vẫn cần kiểm tra tiền điều kiện và ý nghĩa trước khi ghép vào một thuật toán lớn hơn.

## 14. Kiểm thử theo thuộc tính và ca biên

Các ca nên có:

| Ca | Điều cần kiểm tra |
|---|---|
| Mask bằng `0` | Bật bit đầu tiên, tắt bit vốn tắt |
| Mọi bit trong vũ trụ bật | Bật lặp không đổi, tắt một bit không ảnh hưởng khác |
| Bit `0` | Tránh nhầm vị trí bắt đầu từ `1` |
| Bit cao nhất hợp lệ | Độ rộng toán hạng dịch, không dùng literal hẹp |
| Bật cùng bit hai lần | Phân biệt OR với cộng và XOR |
| Tắt cùng bit hai lần | Phân biệt AND-NOT với trừ |
| Đảo hai lần | Khôi phục trạng thái ban đầu |
| Thao tác hai bit khác nhau | Không đổi nhầm các bit còn lại |
| Phần bù với `n = 0`, `n = 64` ở API tương ứng | Xử lý độ rộng mà không dịch bằng `64` |

Với `n` nhỏ, có thể duyệt mọi mask trong `0..2ⁿ - 1` và mọi chỉ số hợp lệ, so thao tác bit với một danh sách cờ hoặc một tập chỉ số trực tiếp.

Oracle trực tiếp không cần dùng lại cùng công thức bit. Ví dụ, chuyển mask thành tập theo cách đã kiểm tra, dùng `add`, `discard` và kiểm tra thành viên, rồi chuyển lại theo một cách độc lập khi cần.

Không dùng chỉ số `64` để bác bỏ một hàm có hợp đồng `0..63`. Nó là ca kiểm tra việc bộ gọi chặn dữ liệu ngoài miền nếu API cam kết chặn, không phải một đầu vào hợp lệ của phép dịch theo miền cũ.

## 15. Khoanh vùng lỗi từ hệ thống chấm

Nếu Wrong Answer:

- Đề yêu cầu bật hay đảo trạng thái?
- Bit đánh số từ `0` hay `1`?
- Có so kết quả AND với `1` thay vì khác `0` không?
- Có dùng cộng/trừ khi trạng thái cũ không được bảo đảm không?
- Có nhầm phép hợp với XOR không?
- Có đảo cả kiểu mà quên giới hạn vũ trụ `n` bit không?
- Có đọc hoặc xuất kiểu có dấu làm thay ý nghĩa bit cao không?

Nếu lỗi chỉ xuất hiện ở chỉ số cao, kiểm tra literal `1`, độ rộng toán hạng trái và cận phép dịch trước. Nếu C++ có hành vi khác giữa cấu hình, một phép dịch không hợp lệ là một khả năng cần điều tra, không phải điều kiện có thể dựa vào việc một máy vẫn cho ra số mong muốn.

Nếu chương trình dùng mask cho quy hoạch động hoặc vét cạn mà quá thời gian, nhớ rằng thao tác một bit nhanh không làm số tập `2ⁿ` nhỏ đi. Cần tính số trạng thái và số chuyển tiếp thực sự, không chỉ chi phí phép OR.

Giữ ca nhỏ cùng biểu diễn nhị phân trước–sau giúp tìm đúng bit bị đổi. Khi in để gỡ lỗi, ghi rõ bạn đang nhìn bao nhiêu bit thấp để không nhầm các bit bị lược ở phần hiển thị.

## 16. Bài tập tự luyện

### Bài 1 — Bốn thao tác

Với năm bit thấp `mask = 01001₂`, hãy tính riêng kết quả khi bật bit `2`, tắt bit `3`, đảo bit `0` và kiểm tra bit `4`. Mỗi thao tác bắt đầu lại từ mask gốc.

### Bài 2 — Bật không phải cộng

Mask đang bằng `00001₂`. Bật bit `0` bằng OR cho gì? Cộng thêm `1` cho gì? Vì sao khác ý nghĩa?

### Bài 3 — Kiểm tra khác không

Mask chỉ có bit `3` bật. Giá trị của `mask & (1 << 3)` về số học là bao nhiêu trong miền dịch hợp lệ? Vì sao so bằng `1` sai?

### Bài 4 — Literal hẹp

Trong môi trường `int` 32 bit, vì sao gán `1 << 40` vào một biến 64 bit không làm phép dịch trở thành hợp lệ? Viết cách tạo bit `40` phù hợp.

### Bài 5 — Vũ trụ hữu hạn

Với `n = 5`, mask `01001₂`, phần bù trong năm bit là gì? Vì sao `~mask` của kiểu 64 bit có nhiều bit cao không thuộc vũ trụ?

### Bài 6 — Ranh giới 64 bit

Muốn tạo mask có `64` bit thấp bật bằng kiểu 64 bit, vì sao không dùng `(Mask{1} << 64) - 1`? Nêu một cách xử lý riêng hợp lệ.

### Bài 7 — Thuộc tính đảo

Vì sao XOR cùng một bit hai lần khôi phục mask? Nếu yêu cầu là bật chắc chắn, tại sao dùng XOR một lần vẫn có thể sai?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Bật bit `2` cho `01101₂`; tắt bit `3` cho `00001₂`; đảo bit `0` cho `01000₂`; bit `4` đang tắt. Các kết quả không nối tiếp nhau vì mỗi câu bắt đầu từ mask gốc.

**Bài 2.** OR giữ `00001₂`; cộng thành `00010₂`. Phép cộng gây nhớ do bit đích đã bật, trong khi yêu cầu bật phải giữ trạng thái đó.

**Bài 3.** Kết quả bằng `8`. Kiểm tra bit dùng khác `0`, không cần chuẩn hóa nó về giá trị trọng số `1` trước khi suy ra logic.

**Bài 4.** Phép dịch được tính trên toán hạng trái kiểu `int` trước khi gán; số vị trí vượt độ rộng đó. Dùng `std::uint64_t{1} << 40` với kiểu và miền phù hợp.

**Bài 5.** Phần bù là `10110₂`. NOT đảo toàn độ rộng kiểu, không biết chỉ có năm đối tượng; cần AND với `11111₂` hoặc XOR trong vũ trụ đã giới hạn đúng.

**Bài 6.** Dịch bằng độ rộng kiểu không hợp lệ. Khi `n == 64`, dùng `~Mask{0}`; các `n` nhỏ hơn mới dùng công thức dịch tương ứng.

**Bài 7.** XOR với `1` đảo trạng thái, đảo lần nữa trở lại ban đầu. Nếu bit vốn bật, XOR một lần tắt nó, trái yêu cầu bật; OR mới là thao tác gán bật.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Đối tượng và bit có cùng quy ước chỉ số từ `0` hoặc đã chuyển đúng từ đề chưa?
2. Vị trí dịch đã được kiểm tra trước thao tác và nhỏ hơn độ rộng kiểu chưa?
3. Toán hạng `1` có đúng kiểu rộng ngay tại phép dịch không?
4. Bật, tắt, đảo và kiểm tra có dùng đúng OR, AND-NOT, XOR và AND không?
5. Có so kết quả kiểm tra với khác `0` thay vì luôn bằng `1` không?
6. Các biểu thức có ngoặc để thể hiện rõ ý nghĩa và độ ưu tiên không?
7. NOT hoặc phần bù có được giới hạn theo vũ trụ khi cần không?
8. Mask có giữ đúng trạng thái không âm hoặc không dấu theo thiết kế không?
9. Bit cao nhất, thao tác lặp và mask rỗng đã được thử chưa?
10. Tổng số trạng thái của thuật toán dùng mask có phù hợp giới hạn không?

Thao tác từng bit đúng dựa trên một mặt nạ có đúng một vị trí được chọn và một phép logic phù hợp mục tiêu. Khi kiểm soát được kiểu số, miền dịch và vũ trụ bit, các công thức ngắn này trở thành những phép cập nhật tập trạng thái rõ ràng và dễ kiểm chứng.