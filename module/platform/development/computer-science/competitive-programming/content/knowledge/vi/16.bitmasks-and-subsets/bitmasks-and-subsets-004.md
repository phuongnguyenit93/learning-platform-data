# Mã hóa tập hợp bằng bitmask và duyệt mọi tập con

Khi số đối tượng đủ nhỏ, có thể dùng một số nguyên để biểu diễn một tập các đối tượng: bit thứ `i` bằng 1 nếu đối tượng `i` được chọn. Nhờ đó, mỗi cách chọn tương ứng một mặt nạ, và một vòng lặp trên các mặt nạ có thể thay cho nhiều nhánh “chọn hoặc không chọn”.

Cách biểu diễn này gọn và thuận tiện, nhưng không làm biến mất số lượng tập con. Với `n` đối tượng độc lập, vẫn có `2^n` cách chọn. Khi giải bài trong giới hạn thời gian và bộ nhớ, cần tách rõ chi phí lưu một tập, số tập phải duyệt và công việc thực hiện cho mỗi tập.

Bài này trình bày cách xây dựng ánh xạ giữa tập hợp và bitmask, duyệt tất cả tập con của một vũ trụ nhỏ, duyệt các tập con của một mặt nạ cho trước, và kiểm tra tính đúng của lời giải bằng những trường hợp nhỏ.

## 1. Xác định vũ trụ và gán chỉ số

Giả sử vũ trụ các đối tượng là:

```text
U = {0, 1, ..., n - 1}
```

Mỗi đối tượng có một chỉ số cố định. Một tập con `S` của `U` được mã hóa bởi:

```text
mask(S) = tổng 2^i với mọi i thuộc S
```

Hay tương đương:

```text
Bit i của mask bằng 1 khi và chỉ khi i thuộc S.
```

Ví dụ `n = 5`, xét tập `{0, 2, 4}`:

```text
Chỉ số:       4 3 2 1 0
Có mặt:       1 0 1 0 1
Mặt nạ:       10101₂ = 16 + 4 + 1 = 21
```

Các vị trí bit được đếm từ phải sang trái, bắt đầu tại 0. Khi viết chuỗi nhị phân từ trái sang phải, đối tượng có chỉ số lớn nhất xuất hiện ở phía trái.

### 1.1. Đối tượng không cần có tên là số

Nếu các đối tượng là `A, B, C, D`, có thể quy ước:

| Đối tượng | Chỉ số | Mặt nạ đơn bit |
|---|---:|---:|
| A | 0 | `0001₂` |
| B | 1 | `0010₂` |
| C | 2 | `0100₂` |
| D | 3 | `1000₂` |

Tập `{A, C, D}` tương ứng `1101₂ = 13`. Phải dùng cùng một bảng chỉ số trong mọi thao tác kiểm tra, cập nhật và giải mã.

Nếu nhãn đầu vào là các số lớn hoặc các chuỗi, có thể ánh xạ chúng sang các chỉ số liên tiếp trước. Chỉ số bit biểu diễn danh tính đối tượng theo ánh xạ ấy, không nhất thiết bằng giá trị nhãn ban đầu.

### 1.2. Phân biệt tập chỉ số với tập giá trị

Cho mảng:

```text
a = [5, 5, 9]
```

Trong bài chọn các phần tử theo vị trí, có ba đối tượng: vị trí 0, vị trí 1 và vị trí 2. Hai phần tử có giá trị 5 vẫn là hai lựa chọn khác nhau.

```text
mask = 001₂ chọn vị trí 0
mask = 010₂ chọn vị trí 1
```

Hai tập chỉ số này khác nhau dù cùng tạo ra dãy giá trị `[5]` và cùng có tổng 5.

Nếu đề yêu cầu đếm các tập giá trị phân biệt, đa tập phân biệt hoặc các dãy kết quả phân biệt, không được tự động lấy số mặt nạ làm số kết quả. Cần đọc rõ đối tượng được coi là khác nhau trong bài toán.

## 2. Vì sao có đúng 2^n mặt nạ?

Mỗi đối tượng có hai trạng thái độc lập: không chọn hoặc chọn. Nhân số lựa chọn qua `n` đối tượng được:

```text
2 * 2 * ... * 2 = 2^n
```

Mặt nạ chỉ sử dụng `n` bit thấp, nên giá trị nằm trong:

```text
0, 1, 2, ..., 2^n - 1
```

Ánh xạ giữa mặt nạ và tập con là một song ánh:

- Mỗi mặt nạ xác định duy nhất các vị trí có bit 1, nên xác định duy nhất một tập con.
- Mỗi tập con xác định duy nhất bit nào bằng 1, nên có duy nhất một mặt nạ.

Vì vậy, duyệt mọi số nguyên từ 0 đến `2^n - 1` sẽ không thiếu và không lặp tập con nào.

### 2.1. Mặt nạ rỗng và mặt nạ đầy đủ

```text
Tập rỗng:       mask = 0
Toàn bộ vũ trụ: mask = 2^n - 1
```

Với `n = 4`:

```text
0000₂ = 0   biểu diễn {}
1111₂ = 15  biểu diễn {0, 1, 2, 3}
```

Nếu `n = 0`, vũ trụ không có đối tượng nhưng vẫn có một tập con: tập rỗng. Khi đó `2^0 = 1`, mặt nạ duy nhất là 0.

Cần phân biệt “không có tập con nào thỏa yêu cầu” với “tập rỗng là một lời giải hợp lệ”. Trong bài tổng tập con bằng 0, tập rỗng thường thỏa điều kiện nếu đề không cấm.

### 2.2. Đủ bit để lưu chưa chắc đủ thời gian để duyệt

| `n` | Số tập con `2^n` | Nếu xét n vị trí mỗi tập: `n * 2^n` |
|---:|---:|---:|
| 10 | 1024 | 10240 |
| 20 | 1048576 | 20971520 |
| 25 | 33554432 | 838860800 |
| 30 | 1073741824 | 32212254720 |

Bảng thể hiện số lượng công việc theo mô hình, không phải bảo đảm thời gian chạy trên một máy cụ thể. Phần việc trong vòng lặp, thao tác xuất dữ liệu và giới hạn chấm đều có ảnh hưởng.

Một kiểu 64 bit có thể lưu trạng thái chọn của 64 đối tượng. Điều đó không làm việc liệt kê `2^64` tập con trở nên khả thi. Khả năng biểu diễn và khả năng vét cạn là hai vấn đề khác nhau.

## 3. Chọn kiểu số và tạo mặt nạ an toàn

Các ví dụ thao tác bit trong bài dùng số nguyên không dấu. Với `uint64_t` trên môi trường cung cấp kiểu 64 bit chính xác:

```cpp
#include <cstdint>

std::uint64_t bit = std::uint64_t{1} << i;
```

Tiền điều kiện là `0 <= i < 64`. Toán hạng trái đã có kiểu đủ rộng trước khi dịch.

Không viết `1 << i` rồi cho rằng phép dịch trở thành 64 bit vì kết quả được gán vào biến `uint64_t`. Phép dịch được thực hiện trước phép gán; hằng số 1 có kiểu `int` và có thể không đủ rộng.

Để tạo số lượng mặt nạ bằng phép dịch:

```cpp
std::uint64_t total = std::uint64_t{1} << n;
```

phải có `0 <= n < 64`. Không được dịch 64 vị trí trên một toán hạng rộng 64 bit. Trường hợp `n = 64` cũng không có giá trị `2^64` biểu diễn được trong `uint64_t` để dùng làm cận trên kiểu này.

Trong thực tế duyệt toàn bộ tập con thường chỉ dùng `n` nhỏ hơn rất nhiều, như các giới hạn `n <= 20` trong chương trình minh họa dưới đây.

Không dùng `pow(2, n)` để tạo cận nguyên. Hàm lũy thừa số thực không cần thiết cho phép tính này, còn phép dịch thể hiện trực tiếp số lượng mẫu bit khi điều kiện về độ rộng đã được bảo đảm.

## 4. Các thao tác tập hợp bằng phép bit

Giả sử `A`, `B` là hai mặt nạ của cùng một vũ trụ; `bit = uint64_t{1} << i`.

| Thao tác trên tập | Biểu thức C++ | Ý nghĩa |
|---|---|---|
| Kiểm tra có i không | `(A & bit) != 0` | Xem bit i có bật |
| Thêm i | `A |= bit` | Đảm bảo bit i bằng 1 |
| Xóa i | `A &= ~bit` | Đảm bảo bit i bằng 0 |
| Đổi trạng thái i | `A ^= bit` | Đảo bit i |
| Giao hai tập | `A & B` | Có mặt ở cả hai |
| Hợp hai tập | `A | B` | Có mặt ở ít nhất một tập |
| Hiệu A trừ B | `A & ~B` | Có trong A nhưng không trong B |
| Có tập con chung khác rỗng? | `(A & B) != 0` | Có ít nhất một phần tử chung |
| Hai tập rời nhau? | `(A & B) == 0` | Không có phần tử chung |
| A là tập con của B? | `(A & B) == A` | Mọi bit 1 của A đều có trong B |

Hai dạng kiểm tra tập con tương đương trong cùng miền bit là:

```cpp
(A & B) == A
(A & ~B) == 0
```

Không dùng phép so sánh số `A <= B` để kiểm tra quan hệ tập con. Ví dụ `A = 3 = 0011₂`, `B = 4 = 0100₂`: giá trị 3 nhỏ hơn 4 nhưng `{0, 1}` không là tập con của `{2}`.

### 4.1. Phần bù phải có vũ trụ

Với `0 <= n < 64`, mặt nạ toàn bộ vũ trụ là:

```cpp
std::uint64_t full = (std::uint64_t{1} << n) - 1;
std::uint64_t complement = (~A) & full;
```

Nếu `A` được bảo đảm chỉ chứa `n` bit thấp, cũng có thể dùng:

```cpp
std::uint64_t complement = full ^ A;
```

NOT đơn thuần `~A` còn bật các bit phía trên miền `n` đối tượng. Vì vậy không được coi mọi bit 1 trong `~A` là một đối tượng có thật của bài toán.

### 4.2. Bật và đảo không giống nhau

Nếu thao tác yêu cầu thêm một đối tượng đã có sẵn, tập hợp không thay đổi. OR đáp ứng điều đó. XOR sẽ xóa đối tượng nếu bit vốn đã bật.

Vì vậy, câu lệnh “thêm i vào tập” thường dùng `|=`, còn “đổi trạng thái của i” mới dùng `^=`. Khi dựng mặt nạ từ các chỉ số được bảo đảm không lặp, XOR có thể tình cờ cho kết quả giống OR, nhưng OR thể hiện đúng ý nghĩa thêm vào tập và không phụ thuộc bảo đảm ấy.

## 5. Duyệt mọi tập con của cả vũ trụ

Mẫu cơ bản:

```cpp
std::uint64_t total = std::uint64_t{1} << n;
for (std::uint64_t mask = 0; mask < total; ++mask) {
    // Xu ly tap con duoc bieu dien boi mask.
}
```

Điều kiện độ rộng là `0 <= n < 64`, ngoài ra `n` phải đủ nhỏ để số vòng lặp thực sự khả thi.

Với `n = 3`, thứ tự là:

| Mặt nạ | Nhị phân 3 bit | Tập chỉ số |
|---:|---|---|
| 0 | `000` | `{}` |
| 1 | `001` | `{0}` |
| 2 | `010` | `{1}` |
| 3 | `011` | `{0, 1}` |
| 4 | `100` | `{2}` |
| 5 | `101` | `{0, 2}` |
| 6 | `110` | `{1, 2}` |
| 7 | `111` | `{0, 1, 2}` |

Đây là thứ tự tăng theo giá trị mặt nạ, không phải tăng theo số phần tử của tập. Chẳng hạn, tập hai phần tử `{0, 1}` xuất hiện trước tập một phần tử `{2}`.

Nếu bài toán yêu cầu xử lý theo kích thước tập hoặc một thứ tự phụ thuộc riêng, phải chứng minh thứ tự số có đáp ứng hay không; không tự suy ra từ vòng lặp trên.

### 5.1. Giải mã một mặt nạ

```cpp
for (int i = 0; i < n; ++i) {
    if ((mask & (std::uint64_t{1} << i)) != 0) {
        // Doi tuong i duoc chon.
    }
}
```

Nếu in các đối tượng theo `i` tăng dần, ta được một cách trình bày thống nhất cho mỗi tập. Đừng đọc dãy ký tự nhị phân từ trái sang phải rồi gán trực tiếp phần tử đầu vào từ 0: hướng chỉ số bit sẽ bị đảo.

Để duyệt mọi mặt nạ và xét tất cả `n` vị trí trong mỗi mặt nạ, thời gian là `O(n * 2^n)`. Nếu chỉ cần xử lý một mặt nạ bằng số phép bit hằng số, phần duyệt là `O(2^n)`.

### 5.2. Bỏ tập rỗng hoặc toàn bộ tập

- Duyệt tập con không rỗng: bắt đầu từ `mask = 1`.
- Bỏ tập toàn bộ: loại `mask == total - 1`.
- Chỉ nhận tập có điều kiện riêng: kiểm tra điều kiện trong vòng lặp.

Các thay đổi ấy không được áp dụng chỉ vì muốn “đỡ một trường hợp”. Tập rỗng và tập đầy đủ có hợp lệ hay không phải xuất phát từ đề bài.
## 6. Ví dụ hoàn chỉnh: đếm tập con có tổng bằng đích

### 6.1. Đề bài và các quy ước

Cho `n` số nguyên `a[0], ..., a[n - 1]` và một tổng đích `target`. Đếm số tập con **chỉ số** có tổng giá trị được chọn bằng `target`.

Quy định:

```text
0 <= n <= 20
|a[i]| <= 10^9
|target| <= 2 * 10^10
Tập rỗng được phép; tổng tập rỗng bằng 0.
Hai cách chọn khác vị trí được tính riêng, kể cả khi giá trị trùng nhau.
```

Dữ liệu gồm `n target`, rồi `n` số của mảng. In số tập con thỏa mãn.

Với:

```text
a = [2, -1, 2], target = 2
```

Có hai tập chỉ số thỏa mãn: `{0}` và `{2}`. Tập `{0, 1, 2}` có tổng 3, nên không được tính.

### 6.2. Cách tính trực tiếp trên mỗi mặt nạ

Với mỗi `mask`, khởi tạo tổng bằng 0, rồi cộng `a[i]` nếu bit `i` đang bật. Cuối cùng so sánh tổng với `target`.

Số âm không gây trở ngại cho cách vét cạn này: mỗi tập được tính đúng tổng theo định nghĩa. Không có điều kiện tham lam hay giả thiết tổng tăng dần.

### 6.3. C++17

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;

    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    uint64_t total = uint64_t{1} << n;
    uint64_t answer = 0;

    for (uint64_t mask = 0; mask < total; ++mask) {
        long long sum = 0;
        for (int i = 0; i < n; ++i) {
            if ((mask & (uint64_t{1} << i)) != 0) {
                sum += a[i];
            }
        }
        if (sum == target) ++answer;
    }

    cout << answer << '\n';
}
```

### 6.4. Chứng minh tính đúng

Mỗi tập con chỉ số có duy nhất một mặt nạ trong đoạn `[0, 2^n)`, nên vòng lặp ngoài xét mọi tập đúng một lần.

Trong một vòng lặp, vòng trong cộng đúng những giá trị có chỉ số thuộc tập được mã hóa. Do đó biến `sum` là tổng của tập ấy. Chương trình tăng đáp án khi và chỉ khi tổng bằng đích.

Vì không thiếu, không lặp và không đếm tập không thỏa mãn, kết quả cuối cùng bằng số tập con cần tìm.

### 6.5. Thời gian, bộ nhớ và miền số

Thời gian là `O(n * 2^n)` khi `n >= 1`; trường hợp `n = 0` vẫn thực hiện một lần xử lý mặt nạ rỗng. Có thể viết cận thống nhất `O((n + 1) * 2^n)`. Bộ nhớ lưu mảng là `O(n)`, ngoài ra chỉ cần số biến hằng số; không lưu danh sách toàn bộ tập con.

Tổng của một tập có trị tuyệt đối không quá `20 * 10^9`, vượt miền `int` 32 bit có dấu nhưng nằm an toàn trong `long long`. Số tập được đếm không vượt `2^20`, cũng nằm trong kiểu đáp án đang dùng.

Nếu bài toán thay giới hạn thành `n` lớn hơn, phải tính lại cả độ phức tạp và miền số. Chỉ đổi kiểu mặt nạ từ 32 lên 64 bit không giải quyết được thời gian vét cạn.

### 6.6. Vì sao không dừng khi tổng tạm vượt target?

Với số âm, tổng có thể giảm ở những phần tử được chọn phía sau. Chẳng hạn, `a = [7, -5]`, `target = 2`, tập `{0, 1}` là một lời giải. Nếu bỏ tập ngay khi tổng đang là 7, chương trình sẽ bỏ sót.

Ngay cả khi mọi phần tử không âm, một quy tắc cắt nhánh phải được gắn với cách duyệt cụ thể và chứng minh không loại lời giải. Chương trình cơ bản ở trên không cần cắt nhánh để đúng.

## 7. Tính tổng mọi tập con bằng cách xây thêm từng đối tượng

Nếu nhiều thao tác sau cần tổng của từng tập, có thể lưu một bảng `sum[mask]`. Tính lại toàn bộ `n` vị trí cho mỗi mặt nạ không phải cách duy nhất.

### 7.1. Phân đôi theo đối tượng mới

Giả sử đã biết tổng của mọi tập con dùng các chỉ số `0..i - 1`. Khi thêm đối tượng `i`, các tập mới gồm hai nhóm:

- Không chọn `i`: chính là các tập cũ, giữ nguyên tổng.
- Có chọn `i`: lấy một tập cũ rồi thêm `i`, tổng tăng thêm `a[i]`.

Đặt `base = 2^i`. Mọi `mask < base` chỉ sử dụng các bit thấp hơn `i`, nên bit `i` chưa bật:

```text
sum[mask | base] = sum[mask] + a[i]
```

Các chỉ số đích nằm trong đoạn `[base, 2 * base)`, khác các chỉ số nguồn `[0, base)`. Vì thế việc điền các ô mới không làm hỏng dữ liệu nguồn đang dùng.

### 7.2. C++17 cho cùng bài đếm tổng

Chương trình sau dùng đúng quy định đầu vào của mục trước, gồm cả tập rỗng và các phần tử trùng giá trị theo vị trí.

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long target;
    cin >> n >> target;

    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    uint64_t total = uint64_t{1} << n;
    vector<long long> sum(total, 0);

    for (int i = 0; i < n; ++i) {
        uint64_t base = uint64_t{1} << i;
        for (uint64_t mask = 0; mask < base; ++mask) {
            sum[mask | base] = sum[mask] + a[i];
        }
    }

    uint64_t answer = 0;
    for (uint64_t mask = 0; mask < total; ++mask) {
        if (sum[mask] == target) ++answer;
    }

    cout << answer << '\n';
}
```

### 7.3. Tính đúng và số phép cập nhật

Ban đầu `sum[0] = 0`, đúng cho tập rỗng. Giả sử các tổng của tập dùng `i` đối tượng đầu đã đúng. Mỗi tập có chọn đối tượng `i` được tạo duy nhất từ tập không chứa `i` bằng cách thêm `i`, nên công thức gán đúng tổng của nó. Các tập không chọn `i` giữ kết quả đúng cũ. Quy nạp cho thấy sau khi xử lý hết `n` đối tượng, mọi tổng đều đúng.

Số phép gán tạo tập mới là:

```text
1 + 2 + 4 + ... + 2^(n - 1) = 2^n - 1
```

Cộng cả việc khởi tạo và duyệt bảng, thời gian là `O(2^n)`. Bộ nhớ là `O(2^n)` cho bảng tổng, ngoài mảng đầu vào.

Với `n = 20`, riêng dữ liệu của `2^20` giá trị 64 bit chiếm `8388608` byte, tức 8 MiB. Cần cộng thêm mảng đầu vào, quản lý container và các phần bộ nhớ khác khi so với giới hạn chấm.

Lời giải thứ hai nhanh hơn về bậc thời gian cho công việc tính tổng tất cả tập, nhưng trả giá bằng bộ nhớ. Nếu chỉ xử lý rất ít tập hoặc bộ nhớ hạn chế, cách trực tiếp không lưu bảng có thể phù hợp hơn.

## 8. Duyệt các phần tử đang được chọn

Vòng lặp qua toàn bộ `n` bit dễ hiểu và hoàn toàn phù hợp khi `n` nhỏ. Khi mặt nạ có ít bit 1, có thể chỉ duyệt những bit đang bật.

Với số nguyên không dấu `remaining` khác 0:

```cpp
remaining &= remaining - 1;
```

xóa bit 1 thấp nhất đang bật. Ví dụ:

```text
remaining       10110000
remaining - 1   10101111
AND             10100000
```

Một hàm đếm số phần tử theo C++17 chuẩn:

```cpp
int countBits(std::uint64_t mask) {
    int count = 0;
    while (mask != 0) {
        mask &= mask - 1;
        ++count;
    }
    return count;
}
```

Số vòng lặp bằng số bit 1, thường ký hiệu `popcount(mask)`. Trong kiểu 64 bit cố định, nó bị chặn bởi 64, nhưng khi phân tích theo `n` đối tượng có thể nói chi phí là `O(popcount(mask))`, không quá `O(n)` với mặt nạ hợp lệ.

Để lấy riêng bit 1 thấp nhất trong số không dấu 64 bit, có thể dùng:

```cpp
std::uint64_t lowBit = mask & (std::uint64_t{0} - mask);
```

Phép trừ không dấu tuân theo số học mô-đun, nên biểu thức hợp lệ trong miền kiểu. Khi `mask = 0`, kết quả cũng bằng 0, nhưng 0 không phải một mặt nạ đơn bit để suy ra chỉ số.

Một số môi trường biên dịch cung cấp hàm tìm vị trí bit 1 thấp nhất. Nếu dùng hàm không chuẩn của trình biên dịch, cần biết quy định của hàm, đặc biệt trường hợp đối số 0. Không nên gọi một hàm yêu cầu đối số khác 0 rồi mới kiểm tra kết quả sau.

### 8.1. Chỉ duyệt bit 1 không loại bỏ bản chất hàm mũ

Qua tất cả tập con của một vũ trụ `n >= 1`, mỗi đối tượng xuất hiện trong đúng `2^(n - 1)` tập. Do đó tổng số phần tử được liệt kê là:

```text
n * 2^(n - 1)
```

Vì thế nếu cần in rõ mọi phần tử của mọi tập, tổng lượng dữ liệu đã có bậc `n * 2^n`. Duyệt riêng bit 1 có thể giảm công việc trên một mặt nạ thưa, nhưng không biến việc liệt kê toàn bộ danh sách phần tử của mọi tập thành `O(2^n)` với đầu ra tường minh.
## 9. Duyệt mọi tập con của một tập đã cho

Đến đây, ta đã duyệt mọi tập con của toàn vũ trụ `U`. Một nhu cầu khác là: cho một mặt nạ `mask`, chỉ duyệt các mặt nạ `sub` biểu diễn tập con của tập ấy.

Điều kiện hợp lệ là:

```text
(sub & mask) == sub
```

Ví dụ `mask = 10110₂` biểu diễn `{1, 2, 4}` trong vũ trụ năm đối tượng. Các tập con của nó chỉ được chọn từ ba vị trí này; không được có bit 0 hoặc bit 3.

Nếu gọi `k = popcount(mask)`, có đúng `2^k` tập con, không phải luôn là `2^n`.

### 9.1. Cách lọc từ toàn bộ vũ trụ

Một cách đúng nhưng có thể làm nhiều công việc thừa là:

```cpp
for (std::uint64_t sub = 0; sub < total; ++sub) {
    if ((sub & mask) == sub) {
        // sub la tap con cua mask.
    }
}
```

Cách này xét `2^n` ứng viên dù `mask` có ít phần tử. Khi cần lặp cho nhiều mặt nạ, nên dùng một cách trực tiếp hơn.

### 9.2. Công thức chuyển giữa các mặt nạ con

Với `sub` là một mặt nạ con khác 0 của `mask`, mặt nạ con tiếp theo theo thứ tự số giảm dần là:

```cpp
sub = (sub - 1) & mask;
```

Duyệt các tập con **không rỗng**:

```cpp
for (std::uint64_t sub = mask; sub != 0; sub = (sub - 1) & mask) {
    // Xu ly sub khac rong.
}
```

Duyệt **cả tập rỗng**:

```cpp
std::uint64_t sub = mask;
while (true) {
    // Xu ly sub, ke ca sub = 0.
    if (sub == 0) break;
    sub = (sub - 1) & mask;
}
```

Khi `mask = 0`, mẫu thứ hai xử lý tập rỗng đúng một lần rồi dừng. Mẫu thứ nhất không xử lý tập nào, đúng với yêu cầu chỉ duyệt tập con không rỗng.

### 9.3. Ví dụ từng bước

Với `mask = 10110₂ = 22`, vòng lặp có cả tập rỗng tạo ra:

| Thứ tự | `sub` nhị phân | Giá trị | Tập chỉ số |
|---:|---|---:|---|
| 1 | `10110` | 22 | `{1, 2, 4}` |
| 2 | `10100` | 20 | `{2, 4}` |
| 3 | `10010` | 18 | `{1, 4}` |
| 4 | `10000` | 16 | `{4}` |
| 5 | `00110` | 6 | `{1, 2}` |
| 6 | `00100` | 4 | `{2}` |
| 7 | `00010` | 2 | `{1}` |
| 8 | `00000` | 0 | `{}` |

Có 8 tập, đúng bằng `2^3` vì mặt nạ gốc có ba bit 1.

### 9.4. Vì sao công thức không thiếu, không lặp?

Xét các vị trí bit 1 của `mask`, xếp từ thấp đến cao. Một mặt nạ con được xác định bởi việc chọn hay bỏ từng vị trí trong danh sách ấy. Nếu nén những vị trí được phép này thành `k` bit liền nhau, mọi mặt nạ con tương ứng một số từ 0 đến `2^k - 1`.

Với `sub != 0`, phép `sub - 1` thực hiện quy tắc giảm nhị phân:

- Bit 1 thấp nhất của `sub` trở thành 0.
- Các bit thấp hơn nó trở thành 1.
- Các bit cao hơn không đổi.

Sau đó AND với `mask` xóa những vị trí không thuộc vũ trụ được phép. Trong các vị trí được phép, đây chính là thao tác giảm đi 1 trên mã `k` bit đã nén.

Bắt đầu từ `sub = mask` tương ứng mã nén toàn 1, rồi giảm lần lượt về 0. Vì vậy mọi tập con xuất hiện đúng một lần theo thứ tự số giảm dần, không có tập chứa bit ngoài `mask`.

### 9.5. Vì sao phải dừng ở 0?

Với số không dấu, `0 - 1` cho mẫu toàn bit 1 của kiểu. Khi đó:

```text
(0 - 1) & mask = mask
```

Nếu tiếp tục cập nhật sau khi đã xử lý `sub = 0`, vòng lặp quay lại mặt nạ ban đầu và bắt đầu chu kỳ mới. Do đó phải dừng ở 0 trước bước cập nhật tiếp theo, như mẫu `while (true)` ở trên.

Không dùng điều kiện `sub >= 0` cho một biến không dấu để mong dừng khi nó âm: số không dấu không có giá trị âm, nên điều kiện luôn đúng.

### 9.6. Độ phức tạp cho một mặt nạ

Nếu mỗi tập con chỉ cần một số thao tác hằng số, duyệt đầy đủ các mặt nạ con của `mask` có thời gian:

```text
O(2^popcount(mask))
```

Bộ nhớ bổ sung là `O(1)` nếu xử lý xong từng tập rồi bỏ, không lưu tất cả kết quả.

Nếu mỗi tập con còn được giải mã bằng cách quét cả `n` vị trí, phải nhân thêm `n` cho phần việc đó. Công thức chuyển nhanh giữa các mặt nạ không làm công việc bên trong vòng lặp trở thành hằng số một cách tự động.

## 10. Một mặt nạ và phần còn lại của nó

Nếu `sub` là tập con của `mask`, phần còn lại của `mask` sau khi lấy `sub` có thể tính bằng:

```cpp
std::uint64_t rest = mask ^ sub;
```

Hoặc:

```cpp
std::uint64_t rest = mask & ~sub;
```

Hai biểu thức bằng nhau **nhờ điều kiện sub là tập con của mask**. Nếu `sub` chứa bit ngoài `mask`, XOR còn bật các bit ngoài ấy và không còn là phép hiệu tập hợp.

Ví dụ:

```text
mask = 11101₂ = {0, 2, 3, 4}
sub  = 01001₂ = {0, 3}
rest = 10100₂ = {2, 4}
```

Khi đó `sub` và `rest` rời nhau, hợp của chúng bằng `mask`.

### 10.1. Hai nhóm có nhãn hay không có nhãn?

Nếu đang chia `mask` thành nhóm trái và nhóm phải **có vai trò khác nhau**, cặp `(sub, rest)` và `(rest, sub)` có thể là hai phương án khác nhau.

Nếu chỉ chia thành hai nhóm không có nhãn, cùng một phân hoạch thường xuất hiện hai lần khi duyệt mọi `sub`: một lần chọn nhóm thứ nhất làm `sub`, một lần chọn nhóm thứ hai làm `sub`.

Không chia đôi đáp án theo thói quen. Trước hết phải xét:

- Hai nhóm có được rỗng không?
- Vai trò hai nhóm có thực sự hoán đổi được không?
- Mọi cấu hình có xuất hiện đúng hai lần không?
- Có trường hợp đặc biệt nào như `mask = 0` không?

Một cách chọn đại diện cho `mask != 0` là yêu cầu `sub` chứa một đối tượng cố định của `mask`, chẳng hạn bit 1 thấp nhất. Với mỗi cặp nhóm bù nhau không có nhãn, đúng một phía chứa đối tượng cố định ấy. Nếu yêu cầu hai nhóm đều không rỗng, còn phải loại `sub = mask`.

Đó là một quy tắc loại trùng có lý do rõ ràng. Nó chỉ được áp dụng khi hai nhóm có thể hoán đổi mà vẫn là cùng một lời giải theo định nghĩa đề bài.

## 11. Duyệt mặt nạ rồi duyệt mọi mặt nạ con: vì sao là 3^n?

Mẫu sau xuất hiện trong các thuật toán kết hợp thông tin giữa tập và các tập con:

```cpp
for (std::uint64_t mask = 0; mask < total; ++mask) {
    std::uint64_t sub = mask;
    while (true) {
        // Xu ly cap (mask, sub), voi sub la tap con cua mask.
        if (sub == 0) break;
        sub = (sub - 1) & mask;
    }
}
```

Không nên kết luận ngay là `O(4^n)` chỉ vì có hai vòng duyệt tập con. Vòng trong không luôn có `2^n` lượt; nó có `2^popcount(mask)` lượt.

Đếm số cặp `(mask, sub)` bằng cách nhìn từng đối tượng. Với điều kiện `sub` là tập con của `mask`, mỗi đối tượng có đúng ba trạng thái:

1. Không thuộc `mask`.
2. Thuộc `mask` nhưng không thuộc `sub`.
3. Thuộc cả `mask` lẫn `sub`.

Các đối tượng lựa chọn độc lập, nên tổng số cặp là `3^n`. Tương đương:

```text
Tổng theo mọi mask của 2^popcount(mask)
= Tổng theo k từ 0 đến n của C(n, k) * 2^k
= 3^n
```

Nếu bỏ tập con rỗng trong mỗi `mask`, số lượt là `3^n - 2^n`, vẫn có bậc `3^n` khi `n` tăng. Nếu công việc xử lý mỗi cặp tốn `O(n)`, thời gian sẽ là `O(n * 3^n)`.

Ví dụ `n = 20`:

```text
2^20 = 1048576
3^20 = 3486784401
```

Một lời giải đủ nhanh khi chỉ duyệt mọi `mask` có thể trở nên quá chậm khi thêm vòng lặp mọi `sub`. Phải phân tích lại sau khi cấu trúc vòng lặp thay đổi.

## 12. So sánh với đệ quy chọn hoặc bỏ

Duyệt tập con cũng có thể viết bằng đệ quy:

```text
search(i, tap_dang_chon):
    nếu i == n:
        xử lý tập đang chọn
        kết thúc

    search(i + 1, không chọn i)
    search(i + 1, có chọn i)
```

Mỗi đường từ gốc đến lá quyết định đúng một lần cho từng đối tượng. Có `2^n` lá tương ứng các mặt nạ.

| Cách duyệt | Điểm thuận tiện | Điều cần theo dõi |
|---|---|---|
| Mặt nạ từ 0 đến `2^n - 1` | Trạng thái là một số; dễ dùng làm chỉ số bảng | Chi phí giải mã và giới hạn phép dịch |
| Đệ quy chọn hoặc bỏ | Dễ giữ tổng, số lượng, ràng buộc từng phần | Ngăn xếp, khôi phục trạng thái, tính đúng của cắt nhánh |
| Duyệt mặt nạ con `(sub - 1) & mask` | Chỉ xét các tập nằm trong mặt nạ được cho | Dừng ở 0 và phân biệt tập rỗng |

Nếu đệ quy mang theo tổng và mỗi nhánh cập nhật tổng trong `O(1)`, số nút toàn cây là `O(2^n)`; không cần tính lại tổng từ đầu tại từng lá. Vì vậy, khác biệt `O(n * 2^n)` và `O(2^n)` trong các ví dụ không phải do cú pháp vòng lặp hay đệ quy, mà do lượng công việc bị lặp lại.

Đệ quy có thể cắt bỏ những nhánh đã được chứng minh không thể cho đáp án. Tuy nhiên, khi không có cận hiệu quả, trường hợp xấu nhất vẫn phải xét toàn bộ tập con. Mặt nạ là một cách mã hóa trạng thái, không phải một cam kết về độ nhanh của thuật toán sử dụng nó.
## 13. Lọc tập con theo các điều kiện của bài toán

Mã hóa một tập bằng mặt nạ chưa giải quyết xong bài toán. Vẫn cần xác định điều kiện hợp lệ và mục tiêu khi xử lý một mặt nạ.

### 13.1. Chọn đúng k đối tượng

Có thể dùng:

```cpp
if (countBits(mask) == k) {
    // Xu ly cac tap co dung k phan tu.
}
```

Nếu vẫn duyệt tất cả mặt nạ rồi lọc, số ứng viên trước khi lọc vẫn là `2^n`. Không được ghi thời gian là `O(C(n, k))` chỉ vì cuối cùng có đúng `C(n, k)` tập được chấp nhận.

Nếu `k` nhỏ hoặc gần `n`, một cách sinh trực tiếp các tổ hợp có thể tránh xét nhiều tập không cần thiết. Đó là một thay đổi về thuật toán sinh ứng viên, cần được phân tích riêng.

### 13.2. Bắt buộc có hoặc không có một số đối tượng

Gọi `required` là các đối tượng bắt buộc có, `forbidden` là các đối tượng không được chọn:

```cpp
bool valid = ((mask & required) == required)
          && ((mask & forbidden) == 0);
```

Nếu `required` và `forbidden` có phần tử chung, không tồn tại tập hợp hợp lệ. Có thể nhận ra ngay bằng:

```cpp
(required & forbidden) != 0
```

Cũng có thể chỉ duyệt tập con của các đối tượng còn tự do, rồi hợp với `required`. Nếu các mặt nạ đều nằm trong vũ trụ, đặt:

```cpp
std::uint64_t freeMask = full & ~(required | forbidden);
```

Sau khi xác nhận `required` và `forbidden` không xung đột, mỗi tập hợp hợp lệ có dạng duy nhất:

```text
required | extra, với extra là tập con của freeMask
```

Nếu có `f` đối tượng tự do, chỉ cần duyệt `2^f` tập `extra`. Đây là ví dụ khai thác điều kiện đề bài để giảm số trạng thái thực sự phải xét, thay vì chỉ đổi cách viết vòng lặp.

### 13.3. Không được chọn đồng thời một số cặp

Giả sử `conflict[i]` là mặt nạ những đối tượng xung đột với đối tượng `i`. Một tập hợp hợp lệ cần bảo đảm rằng với mọi đối tượng `i` được chọn:

```cpp
(mask & conflict[i]) == 0
```

Nếu dùng quy ước không đối tượng nào xung đột với chính nó, bit `i` trong `conflict[i]` phải bằng 0. Có thể quét các đối tượng đã chọn và dừng ngay khi tìm thấy vi phạm.

Phần biểu diễn bằng mặt nạ giúp kiểm tra cùng lúc nhiều quan hệ xung đột của một đối tượng trong một phép AND. Tuy vậy, nếu kiểm tra tối đa `n` đối tượng cho mỗi mặt nạ, cận thời gian vẫn là `O(n * 2^n)` trong mô hình một từ máy.

## 14. Quy trình xây dựng lời giải bằng bitmask

### Bước 1: Xác định đối tượng được chọn

Đề đang chọn vị trí, giá trị phân biệt, công việc hay đỉnh đồ thị? Các đối tượng có cùng dữ liệu có được coi là khác nhau không? Ghi rõ một bit đại diện cho điều gì.

### Bước 2: Tính số lượng tập cần duyệt

Nếu là toàn bộ `n` đối tượng, có `2^n` tập. Nếu chỉ các đối tượng trong `mask`, có `2^popcount(mask)` tập. Nếu duyệt cả cặp mặt nạ và mặt nạ con, tính lại tổng như mục `3^n`.

Đối chiếu con số với giới hạn trước khi viết các vòng lặp dài.

### Bước 3: Xác định tập rỗng và toàn bộ tập

Kiểm tra chúng có hợp lệ không. Với chia nhóm, còn phải xét vai trò các nhóm và tính trùng của một phân hoạch.

### Bước 4: Chọn cách tính thông tin mỗi tập

Có thể tính lại từ đầu, cập nhật khi xây thêm đối tượng, dùng bảng tổng hoặc khai thác một quan hệ khác giữa các tập. Chọn cách phù hợp với thời gian và bộ nhớ.

Không nhất thiết lưu mọi tập chỉ để tính một đáp án tổng hợp. Với bài đếm, có thể tăng một biến đếm rồi bỏ mặt nạ; với bài tối ưu, có thể giữ giá trị tốt nhất và mặt nạ tạo ra nó.

### Bước 5: Chứng minh không thiếu và không đếm lặp

Cần giải thích ánh xạ giữa một lời giải của bài toán và mặt nạ được duyệt. Nếu nhiều mặt nạ có thể cho cùng một kết quả theo định nghĩa đề, phải có cách xử lý trùng phù hợp.

### Bước 6: Phân tích kiểu số

Xét riêng kiểu mặt nạ, kiểu tổng hoặc chi phí, và kiểu đáp án đếm. Chúng có thể cần độ rộng khác nhau. Một mặt nạ vừa trong 32 bit không làm tổng các giá trị cũng vừa trong 32 bit.

### Bước 7: Đối chiếu bằng dữ liệu nhỏ

Tự liệt kê tập con khi `n` chỉ bằng 2 hoặc 3, rồi so sánh đủ danh sách, không chỉ đáp án cuối. Kiểm tra tập rỗng, phần tử trùng giá trị và các bit có chỉ số khác nhau.

## 15. Các lỗi thường gặp

| Lỗi hoặc triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Mặt nạ 13 bị giải mã thành sai đối tượng | Đánh số bit từ trái sang phải | Bit i có trọng số `2^i`, đếm từ phải bắt đầu tại 0 |
| Đếm thiếu khi tổng đích bằng 0 | Bỏ qua mặt nạ 0 dù tập rỗng hợp lệ | Bắt đầu từ 0 theo đúng đề bài |
| Đếm trùng các giá trị bằng nhau không như mong muốn | Đề hỏi tập giá trị nhưng mã hóa tập vị trí | Xác định lại danh tính đối tượng và khái niệm kết quả phân biệt |
| Chọn sai toán tử kiểm tra | Dùng `&&` thay cho `&` | Dùng phép bit để lấy giao các bit |
| Kiểm tra bit cao luôn sai | Viết `(mask & bit) == 1` | So sánh khác 0 hoặc bằng chính mặt nạ đơn bit |
| Quan hệ tập con bị tính sai | Dùng so sánh số `sub <= mask` | Dùng `(sub & mask) == sub` |
| Mặt nạ có đối tượng ngoài vũ trụ | Lấy `~mask` mà không giới hạn | AND với `full` của đúng vũ trụ |
| Kết quả sai ở bit chỉ số lớn | Dùng `1 << i` với kiểu int không đủ rộng | Dùng toán hạng trái kiểu rộng trước khi dịch |
| Vòng lặp mặt nạ con chạy mãi | Cập nhật từ 0 rồi quay lại `mask` | Dừng sau khi xử lý 0, trước lần cập nhật tiếp |
| Vòng lặp không bao giờ thấy sub âm | Dùng `sub >= 0` với kiểu không dấu | Dùng mẫu vòng lặp có điểm dừng rõ ràng |
| Chạy đúng nhưng quá chậm | Chỉ nhìn `2^n`, bỏ qua công việc mỗi tập hoặc vòng mặt nạ con | Phân tích cả `n * 2^n`, `3^n` hay chi phí thực tế liên quan |
| Tổng hoặc đáp án đổi bất thường ở dữ liệu lớn | Kiểu tổng hoặc bộ đếm không đủ rộng | Suy cận giá trị từ ràng buộc, dùng kiểu thích hợp |

Các phép so sánh như `(mask & bit) != 0` nên có ngoặc đầy đủ. Trong C++, biểu thức `mask & bit != 0` không được hiểu như người đọc thường mong muốn vì độ ưu tiên toán tử; nó có thể trở thành phép AND với kết quả của `bit != 0`.

Nếu mặt nạ được dùng để truy cập mảng `dp[mask]`, phải bảo đảm kích thước mảng bao phủ mọi giá trị có thể dùng và mọi bit đều nằm trong vũ trụ. Một mặt nạ có bit lạ không chỉ làm sai ý nghĩa tập hợp mà còn có thể tạo chỉ số ngoài mảng.

## 16. Bộ kiểm thử nhỏ để tự đối chiếu

Các kết quả sau là giá trị đối chiếu suy ra từ định nghĩa. Chúng không phải báo cáo đã chạy chương trình hoặc đã được hệ thống chấm chấp nhận.

### 16.1. Kiểm tra số lượng và danh sách tập con

| Trường hợp | Số tập cần có | Điều cần kiểm tra |
|---|---:|---|
| Vũ trụ 0 đối tượng, có tính tập rỗng | 1 | Mặt nạ duy nhất là 0 |
| Vũ trụ 1 đối tượng | 2 | Có cả `{}` và `{0}` |
| Vũ trụ 3 đối tượng | 8 | Đúng các mặt nạ 0 đến 7 |
| Tập cho trước có mặt nạ `00000₂` | 1 nếu tính rỗng | Vòng mặt nạ con dừng ngay sau một lượt |
| Tập cho trước có mặt nạ `10000₂` | 2 | Chỉ có chính nó và 0 |
| Tập cho trước có mặt nạ `10110₂` | 8 | Không xuất hiện bit 0 hoặc bit 3 |

Với vòng lặp mặt nạ con của một `mask` nhỏ, có thể lưu các mặt nạ đã thấy vào một cấu trúc kiểm tra rồi xác nhận:

- Mọi `sub` đều thỏa `(sub & mask) == sub`.
- Không có `sub` xuất hiện hai lần.
- Nếu tính cả tập rỗng, số lượng là `2^popcount(mask)`.
- Thứ tự giảm nghiêm ngặt cho đến 0.

Các kiểm tra này phù hợp cho lúc tự xác minh trên miền nhỏ; không cần lưu toàn bộ danh sách khi chương trình chính chỉ xử lý từng tập một.

### 16.2. Kiểm tra bài đếm tổng tập con

| Mảng | Đích | Số tập chỉ số thỏa mãn, có tính rỗng | Giải thích |
|---|---:|---:|---|
| `[]` | 0 | 1 | Tập rỗng |
| `[]` | 1 | 0 | Không có tổng 1 |
| `[0]` | 0 | 2 | Không chọn hoặc chọn phần tử 0 |
| `[0, 0, 0]` | 0 | 8 | Mọi tập con đều có tổng 0 |
| `[5, 5]` | 5 | 2 | Chọn vị trí 0 hoặc vị trí 1 |
| `[2, -1, 2]` | 2 | 2 | Hai tập một phần tử giá trị 2 |
| `[1, -1]` | 0 | 2 | Tập rỗng và tập cả hai phần tử |
| `[7, -5]` | 2 | 1 | Cần giữ cả hai phần tử, không cắt sớm ở tổng 7 |
| `[1000000000, 1000000000, 1000000000]` | 3000000000 | 1 | Tổng vượt miền int 32 bit có dấu |

Với ba số 0, một chương trình dùng `set` để chỉ giữ các tổng khác nhau sẽ thấy duy nhất tổng 0. Nhưng bài toán hỏi số tập chỉ số, nên đáp án là 8. Giữ các tổng phân biệt không phải cách đếm mọi tập tạo ra chúng.

### 16.3. Các quan hệ giúp phát hiện lỗi

Với hàm đếm tập con theo vị trí, tính cả tập rỗng:

- Hoán vị mảng không làm đổi số tập đạt một tổng đích.
- Thêm một phần tử bằng 0 làm số tập đạt mỗi tổng đích tăng gấp đôi.
- Tổng số lượng tập qua tất cả các giá trị tổng có thể có bằng `2^n`.
- Với mỗi tập `S`, tập bù có tổng bằng `totalSum - sum(S)`. Vì vậy số tập có tổng `target` bằng số tập có tổng `totalSum - target`.

Quan hệ cuối đúng cả khi các giá trị âm hoặc trùng nhau vì lấy phần bù là một song ánh trên tập chỉ số. Nếu bài loại tập rỗng hoặc loại toàn bộ tập, phải xét lại quan hệ sau khi thay miền lời giải.

Để kiểm tra cách duyệt bitmask bằng một phương pháp khác, có thể viết đệ quy chọn hoặc bỏ trên `n` rất nhỏ. So sánh danh sách các tập hoặc bảng đếm tổng. Hai cách cùng sai một quy ước về tập rỗng vẫn có thể cho cùng đáp án, nên cần có thêm các ca giải tay trong bảng.

## 17. Đọc phản hồi từ hệ thống chấm

**Wrong Answer:** kiểm tra trước tiên đề đếm tập chỉ số hay kết quả phân biệt, tập rỗng có được tính không, và số âm có làm một điều kiện cắt nhánh trở nên sai không. Nếu chỉ sai một số trường hợp, in danh sách mặt nạ trên một đầu vào nhỏ và đối chiếu trực tiếp.

**Time Limit Exceeded:** tính tổng số vòng lặp thực sự. Một lớp kiểm tra thêm `n` vị trí biến `O(2^n)` thành `O(n * 2^n)`. Một vòng mặt nạ con cho mỗi mặt nạ dẫn tới `O(3^n)` nếu tính cả mọi cặp hợp lệ. Việc mỗi phép AND rất nhanh không bù được số lượng ứng viên quá lớn.

**Memory Limit Exceeded:** kiểm tra có đang lưu cả danh sách phần tử của từng tập hay không. Lưu `2^n` tổng đã tốn nhiều bộ nhớ; lưu thêm tối đa `n` chỉ số trong từng tập còn tăng mạnh hơn. Nếu chỉ cần đếm hoặc tối ưu, xử lý từng mặt nạ rồi bỏ có thể tránh lưu toàn bộ kết quả.

**Runtime Error hoặc biểu hiện không ổn định ở giới hạn:** kiểm tra lượng dịch, cận mảng và kiểu của toán hạng trước phép dịch. Cũng xem vòng mặt nạ con có đi qua 0 rồi quay lại mặt nạ ban đầu không; trường hợp này thường gây lặp không kết thúc thay vì lỗi ngay.

Nếu ràng buộc `n` vượt khả năng vét cạn, cần thay đổi chiến lược. Tùy bài toán có thể tận dụng cấu trúc, dùng quy hoạch động theo tổng, chia đôi tập đối tượng rồi kết hợp hoặc một cách khác. Bitmask tiếp tục có thể là công cụ biểu diễn, nhưng không bắt buộc thuật toán phải duyệt đủ mọi tập con.

## 18. Bài tập tự kiểm tra

### Câu 1

Có sáu đối tượng chỉ số từ 0 đến 5. Tập `{1, 3, 5}` có mặt nạ nhị phân và giá trị thập phân là gì? Mặt nạ 19 biểu diễn tập nào?

### Câu 2

Với `n = 3` và `a = [1, 2, 3]`, hãy liệt kê mọi tập con có tổng bằng 3. Tập rỗng có ảnh hưởng đến đáp án ở đích này không?

### Câu 3

Với `a = [0, 0, 1]`, hãy đếm số tập chỉ số có tổng bằng 1. Nếu chỉ giữ các tổng phân biệt, vì sao không thể dùng số lượng tổng ấy làm đáp án?

### Câu 4

Duyệt các tập con của `mask = 10101₂` theo công thức `(sub - 1) & mask`, có tính tập rỗng. Hãy ghi đủ thứ tự mặt nạ.

### Câu 5

Một vòng lặp dùng biến không dấu và điều kiện `sub >= 0`, cập nhật `sub = (sub - 1) & mask`. Vì sao điều kiện ấy không làm vòng lặp dừng? Sửa mẫu vòng lặp để xử lý tập rỗng đúng một lần.

### Câu 6

Nếu duyệt mọi `mask` trong vũ trụ `n` đối tượng rồi duyệt mọi `sub` là tập con của `mask`, có bao nhiêu cặp khi tính cả tập rỗng? Hãy giải thích theo ba trạng thái của mỗi đối tượng.

### Câu 7

Có bốn đối tượng, bắt buộc chọn `{0}`, cấm chọn `{3}`, các đối tượng còn lại tùy ý. Có bao nhiêu tập hợp lệ? Viết chúng bằng mặt nạ.

### Câu 8

Một chương trình chỉ lưu số lượng tập con có đúng `k` phần tử nhưng vẫn duyệt mọi mặt nạ và đếm bit từng mặt nạ. Có thể nói chương trình chỉ xét `C(n, k)` ứng viên không? Vì sao?

## 19. Đáp án tự đối chiếu

### Câu 1

Tập `{1, 3, 5}` có mặt nạ `101010₂ = 2 + 8 + 32 = 42`.

`19 = 010011₂ = 16 + 2 + 1`, nên biểu diễn `{0, 1, 4}` trong vũ trụ sáu đối tượng.

### Câu 2

Hai tập chỉ số là `{2}` và `{0, 1}`, tương ứng mặt nạ `100₂ = 4` và `011₂ = 3`. Tập rỗng có tổng 0 nên không được đếm ở đích 3. Với đích 0, việc cho phép tập rỗng sẽ cần được xét riêng.

### Câu 3

Phải chọn vị trí 2, còn hai vị trí có giá trị 0 được chọn tùy ý. Có `2^2 = 4` tập: `{2}`, `{0, 2}`, `{1, 2}`, `{0, 1, 2}`.

Chỉ có hai tổng phân biệt trong toàn bài là 0 và 1, nhưng mỗi tổng có nhiều tập tạo ra. Số tổng phân biệt không phải số tập chỉ số đạt tổng đích.

### Câu 4

```text
10101₂ = 21
10100₂ = 20
10001₂ = 17
10000₂ = 16
00101₂ = 5
00100₂ = 4
00001₂ = 1
00000₂ = 0
```

Có 8 tập vì mặt nạ gốc có ba bit 1.

### Câu 5

Biến không dấu luôn không âm. Sau `sub = 0`, phép trừ không dấu rồi AND đưa giá trị trở lại `mask`. Dùng:

```cpp
std::uint64_t sub = mask;
while (true) {
    // Xu ly sub.
    if (sub == 0) break;
    sub = (sub - 1) & mask;
}
```

### Câu 6

Có `3^n` cặp. Mỗi đối tượng hoặc không thuộc `mask`, hoặc thuộc `mask` mà không thuộc `sub`, hoặc thuộc cả hai. Không có khả năng thuộc `sub` nhưng không thuộc `mask` vì điều kiện tập con.

### Câu 7

Hai đối tượng tự do là 1 và 2, nên có bốn tập:

```text
0001₂ = {0}
0011₂ = {0, 1}
0101₂ = {0, 2}
0111₂ = {0, 1, 2}
```

Có thể duyệt `extra` là tập con của `0110₂`, rồi hợp với mặt nạ bắt buộc `0001₂`.

### Câu 8

Không. Vòng lặp ngoài vẫn tạo `2^n` ứng viên, còn `C(n, k)` chỉ là số tập được giữ lại sau khi lọc. Muốn thời gian phụ thuộc trực tiếp vào số tổ hợp được sinh, cần một cách sinh các tập đúng kích thước thay vì duyệt toàn bộ rồi loại.