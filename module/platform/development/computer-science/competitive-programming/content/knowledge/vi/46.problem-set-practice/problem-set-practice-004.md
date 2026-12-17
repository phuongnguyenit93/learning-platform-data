# Chuyển từ CSES 1646 sang CSES 1648 khi xuất hiện phép gán giá trị tại một vị trí

Trong [CSES 1646](https://cses.fi/problemset/task/1646), mảng không đổi nên có thể tính tổng tiền tố một lần rồi trả lời mỗi truy vấn trong O(1). [CSES 1648](https://cses.fi/problemset/task/1648) giữ yêu cầu tính tổng đoạn nhưng cho phép **gán lại một phần tử** giữa các truy vấn. Chỉ thay đổi nhỏ trong đề đã làm phương án tổng tiền tố cũ không còn đủ nhanh khi có nhiều lần cập nhật.

Bài này tập trung vào một bước chuyển: dùng cây Fenwick để hỗ trợ phép gán tại một vị trí và truy vấn tổng đoạn, đồng thời giữ đúng chỉ số, giá trị hiện tại và kiểu số. Mục tiêu là tự giải thích được lời giải, cài đặt trong C++ hoặc Python, rồi đối chiếu với bản duyệt trực tiếp trước khi dùng hệ thống chấm.

## 1. Đọc đúng hai loại thao tác

Ta dùng chỉ số từ 1. Mảng hiện tại là `a[1], a[2], ..., a[n]`.

| Dòng thao tác trong CSES 1648 | Ý nghĩa |
|---|---|
| `1 k u` | Gán `a[k] = u` |
| `2 l r` | In tổng `a[l] + a[l+1] + ... + a[r]` |

Hai đầu đoạn đều được tính. Điều kiện chỉ số là `1 ≤ k ≤ n` và `1 ≤ l ≤ r ≤ n`. Mỗi truy vấn tổng phải nhìn thấy tất cả phép gán xuất hiện trước nó trong đầu vào.

Định dạng dùng trong bài:

- Dòng đầu: hai số `n q`, lần lượt là số phần tử và số thao tác.
- Tiếp theo là `n` giá trị ban đầu.
- Tiếp theo là `q` thao tác theo một trong hai dạng trên.
- Chỉ thao tác loại 2 tạo ra một dòng kết quả.

Khác với CSES 1646, mỗi dòng truy vấn của CSES 1648 có thêm mã loại thao tác ở đầu. Khi chuyển lời giải, phải sửa cả phần đọc dữ liệu, không chỉ thay cấu trúc lưu tổng.

Trước khi nộp, đọc lại giới hạn và định dạng trên trang đề tương ứng, cùng phiên bản ngôn ngữ mà hệ thống chấm cung cấp. Không lấy thời gian chạy ở máy cá nhân làm cam kết về kết quả chấm.

## 2. Vì sao tổng tiền tố tĩnh không còn phù hợp?

Với mảng không đổi, đặt:

```text
P[0] = 0
P[i] = a[1] + a[2] + ... + a[i]
sum(l, r) = P[r] - P[l - 1]
```

Công thức lấy hiệu hai tổng tiền tố vẫn đúng sau khi có phép gán. Vấn đề nằm ở việc duy trì các tổng tiền tố đó.

Xét mảng:

```text
a = [1000000000, 1000000000, 1000000000, 7, 2]
```

Các giá trị tiền tố ban đầu là:

```text
P = [0, 1000000000, 2000000000, 3000000000,
     3000000007, 3000000009]
```

Sau phép gán `a[2] = 4`, tổng của đoạn `[1,3]` phải là:

```text
1000000000 + 4 + 1000000000 = 2000000004
```

Nếu chỉ sửa `a[2]` mà giữ nguyên `P`, truy vấn vẫn trả về `3000000000`. Nếu sửa mọi tổng tiền tố bị ảnh hưởng, phải cộng `4 - 1000000000` vào tất cả `P[2], P[3], ..., P[n]`. Một phép gán có thể tốn O(n).

| Cách lưu | Khởi tạo | Gán một phần tử | Tổng một đoạn |
|---|---:|---:|---:|
| Mảng và duyệt trực tiếp | O(n) | O(1) | O(n) |
| Tổng tiền tố dạng mảng | O(n) | O(n) trong trường hợp xấu nhất | O(1) |
| Cây Fenwick | O(n log n) với cách xây trong bài | O(log n) | O(log n) |

Nếu chỉ có vài lần cập nhật, dựng lại tiền tố có thể là một phương án đơn giản. Khi cả số thao tác lẫn kích thước mảng đều lớn, cần đánh giá tổng chi phí, không chỉ tốc độ của riêng truy vấn tổng.

Cây đoạn cũng giải được bài này. Cây Fenwick phù hợp ở đây vì thao tác cần hỗ trợ chỉ là cập nhật một điểm và tổng đoạn, với cài đặt ngắn và bộ nhớ tuyến tính.

## 3. Bước mấu chốt: đổi phép gán thành phép cộng chênh lệch

Fenwick cơ bản cung cấp thao tác:

```text
add(k, delta): cộng delta vào phần tử tại vị trí k
```

Nhưng đề yêu cầu gán `a[k] = u`, không yêu cầu cộng `u`. Muốn dùng Fenwick, phải biết giá trị cũ:

```text
old = a[k]
delta = u - old
add(k, delta)
a[k] = u
```

Ví dụ:

```text
Giá trị cũ: 1000000000
Giá trị mới: 4
delta:      -999999996
```

Mỗi tổng có chứa vị trí đó phải giảm `999999996`. Dù dữ liệu của đề là số dương, phần chênh lệch vẫn có thể âm. Vì vậy, không dùng kiểu không dấu cho `delta`.

### Vì sao phải giữ mảng giá trị hiện tại?

Fenwick không lưu trực tiếp `a[k]` ở mọi ô. Ô cây thường lưu tổng của cả một đoạn. Không được lấy `bit[k]` làm giá trị cũ của `a[k]`.

Có thể tìm giá trị hiện tại bằng `prefix(k) - prefix(k-1)`, nhưng lưu thêm mảng `a` giúp lấy giá trị cũ trong O(1) và làm ý nghĩa phép gán rõ ràng hơn. Sau mỗi lần cập nhật, `a[k]` phải là giá trị mới nhất, không phải giá trị đầu vào ban đầu.

### Phép gán lặp là phép thử quan trọng

Sau khi đã gán `a[2] = 4`, gán tiếp `a[2] = 4` phải tạo:

```text
delta = 4 - 4 = 0
```

Tổng không đổi. Đây là ca ngắn để phát hiện hai lỗi:

- Gọi `add(k, u)`, biến phép gán thành phép cộng.
- Tính chênh lệch với giá trị ban đầu vì quên sửa `a[k]` sau lần gán trước.

Có thể bỏ qua `add` khi `delta = 0`. Đây chỉ là tối ưu nhỏ, không thay đổi tính đúng.

## 4. Fenwick thực sự lưu những gì?

Với số nguyên dương `i`, đặt:

```text
lowbit(i) = i & (-i)
```

Đây là giá trị của bit 1 thấp nhất trong biểu diễn nhị phân của `i`. Ví dụ:

| i | Nhị phân | lowbit(i) | Đoạn do bit[i] lưu |
|---:|---|---:|---|
| 1 | 001 | 1 | [1,1] |
| 2 | 010 | 2 | [1,2] |
| 3 | 011 | 1 | [3,3] |
| 4 | 100 | 4 | [1,4] |
| 5 | 101 | 1 | [5,5] |
| 6 | 110 | 2 | [5,6] |
| 7 | 111 | 1 | [7,7] |
| 8 | 1000 | 8 | [1,8] |

Bất biến của cây là:

```text
bit[i] = tổng các a[j] với i - lowbit(i) + 1 ≤ j ≤ i
```

Mảng `bit` dùng chỉ số 1 đến `n`; ô 0 không tham gia cập nhật.

### Tính tổng tiền tố

Để tính tổng từ 1 đến `i`:

```text
result = 0
while i > 0:
    result += bit[i]
    i -= lowbit(i)
```

Ví dụ, `prefix(7)` lấy ba đoạn:

```text
bit[7]: [7,7]
bit[6]: [5,6]
bit[4]: [1,4]
```

Các đoạn rời nhau và ghép đúng thành `[1,7]`, không thiếu và không đếm lặp. Mỗi bước xóa một bit 1 thấp nhất của chỉ số nên số bước là O(log n).

Quy ước `prefix(0) = 0` giúp xử lý `l = 1` mà không cần nhánh đặc biệt:

```text
sum(l, r) = prefix(r) - prefix(l - 1)
```

Không dùng `prefix(r) - prefix(l)`, vì biểu thức đó bỏ mất phần tử ở đầu trái.

### Cộng vào một vị trí

Để cộng `delta` vào phần tử `k`:

```text
i = k
while i <= n:
    bit[i] += delta
    i += lowbit(i)
```

Dãy chỉ số `i, i + lowbit(i), ...` lần lượt đi qua các ô Fenwick chứa vị trí cần sửa. Với `n = 8`, cập nhật vị trí 5 đi qua `5 → 6 → 8`; cập nhật vị trí 2 đi qua `2 → 4 → 8`.

Mỗi ô được cộng đúng một lần. Các ô không chứa vị trí đó không thay đổi. Số bước là O(log n).

**Không gọi cập nhật với chỉ số 0.** Khi đó `lowbit(0) = 0`, vòng lặp `i += lowbit(i)` sẽ không tiến lên.

## 5. Ca thực hành: cùng mảng cũ, thêm phép gán

### Đề tự kiểm tra

Chạy lời giải với đầu vào sau. Trước khi mở phần đối chiếu, tự ghi lại mảng sau mỗi phép gán và kết quả của từng truy vấn tổng.

```text
5 7
1000000000 1000000000 1000000000 7 2
2 1 3
1 2 4
2 1 3
1 2 4
2 2 2
1 5 10
2 4 5
```

Cần kiểm tra riêng:

1. Tổng ban đầu có vượt giới hạn số nguyên 32 bit có dấu không?
2. Sau phép gán đầu tiên, vị trí 2 đang là bao nhiêu?
3. Phép gán thứ hai vào vị trí 2 có làm tổng thay đổi không?
4. Truy vấn một phần tử `[2,2]` có cho đúng giá trị hiện tại không?
5. Cập nhật ở vị trí cuối cùng có bị bỏ sót không?

### Tự đối chiếu

Kết quả chuẩn cho ca cục bộ này:

```text
3000000000
2000000004
4
17
```

| Bước | Thao tác | Chênh lệch khi gán | Mảng sau thao tác gán hoặc tổng trả lời |
|---:|---|---:|---|
| 1 | `2 1 3` | Không áp dụng | Tổng = 3000000000 |
| 2 | `1 2 4` | -999999996 | [1000000000, 4, 1000000000, 7, 2] |
| 3 | `2 1 3` | Không áp dụng | Tổng = 2000000004 |
| 4 | `1 2 4` | 0 | [1000000000, 4, 1000000000, 7, 2] |
| 5 | `2 2 2` | Không áp dụng | Tổng = 4 |
| 6 | `1 5 10` | 8 | [1000000000, 4, 1000000000, 7, 10] |
| 7 | `2 4 5` | Không áp dụng | Tổng = 7 + 10 = 17 |

Với `n = 5`, sau khi xây cây, các ô ban đầu là:

```text
bit[1] = 1000000000
bit[2] = 2000000000
bit[3] = 1000000000
bit[4] = 3000000007
bit[5] = 2
```

Phép gán tại vị trí 2 làm thay đổi `bit[2]` và `bit[4]`. Phép gán tại vị trí 5 chỉ làm thay đổi `bit[5]`, vì chỉ số kế tiếp là 6 đã lớn hơn `n`. Đây vẫn là cập nhật hợp lệ, không cần kích thước mảng là lũy thừa của 2.

## 6. Lập luận tính đúng

Có thể trình bày lời giải bằng ba ý, không cần chứng minh lại từng dòng mã.

### Khởi tạo đúng bất biến

Ban đầu tất cả ô Fenwick bằng 0. Với mỗi vị trí `k`, ta gọi `add(k, a[k])`. Mỗi giá trị được đưa vào đúng các ô có đoạn chứa vị trí của nó. Sau khi xử lý hết mảng, mỗi `bit[i]` là tổng của đoạn mà nó đại diện.

### Phép gán giữ đúng bất biến

Giả sử trước thao tác, mảng `a` và cây đều biểu diễn cùng trạng thái. Khi gán `a[k] = u`, đặt `delta = u - a[k]`.

- Mỗi đoạn chứa `k` phải tăng tổng thêm đúng `delta`.
- Mỗi đoạn không chứa `k` phải giữ nguyên tổng.
- `add(k, delta)` thực hiện đúng hai yêu cầu trên.
- Sau khi lưu `a[k] = u`, mảng và cây lại biểu diễn cùng trạng thái.

Lập luận này vẫn đúng khi `delta` âm hoặc bằng 0, và khi một vị trí được gán nhiều lần.

### Truy vấn trả đúng tổng cần tìm

Theo bất biến, các ô được chọn trong `prefix(x)` là những đoạn rời nhau ghép thành `[1,x]`. Do đó `prefix(x)` trả đúng tổng tiền tố của trạng thái hiện tại.

Lấy `prefix(r) - prefix(l-1)` loại bỏ đúng các phần tử trước `l`, để lại tổng từ `l` đến `r`, tính cả hai đầu. Kết hợp với tính đúng của cập nhật, mọi truy vấn loại 2 đều đúng theo thứ tự đầu vào.

## 7. Kiểu số và chi phí tài nguyên

### Đủ lớn ngay từ phép toán trung gian

Ca thực hành đã có tổng `3000000000`, lớn hơn `2147483647`, là giá trị tối đa của số nguyên 32 bit có dấu. Trong C++, dùng `long long` cho:

- Giá trị mảng và giá trị mới khi gán.
- Các ô Fenwick.
- Chênh lệch `delta`.
- Biến tích lũy tổng và kết quả truy vấn.

Chỉ số và mã thao tác có thể dùng `int`.

Không chỉ nhìn kiểu của biến nhận kết quả. Ví dụ, nếu hai toán hạng là `int`, phép cộng được thực hiện trong kiểu `int` trước khi gán sang `long long`:

```cpp
int x = 2000000000;
int y = 1000000000;
// Sai: phép cộng int có thể tràn trước khi gán.
long long bad = x + y;

// Đúng: phép cộng được thực hiện ở kiểu long long.
long long good = 1LL * x + y;
```

Trong C++, tràn số nguyên có dấu là hành vi không xác định; không dựa vào việc máy cụ thể có vẻ cho ra một số âm. Cách an toàn nhất trong bài là lưu tổng và các toán hạng liên quan bằng `long long` ngay từ đầu. Khi phân tích một đề khác, vẫn cần kiểm tra chặn trên của tổng, chẳng hạn `n × giá trị lớn nhất`, thay vì mặc định 64 bit luôn đủ.

Số nguyên Python có độ chính xác tùy ý nên không bị tràn 32 bit như trên. Tuy nhiên, các đối tượng số và danh sách Python có chi phí bộ nhớ riêng; không ước lượng bộ nhớ Python đơn giản bằng số phần tử nhân 8 byte.

### Độ phức tạp của mã trong bài

- Xây bằng `n` lần gọi `add`: O(n log n).
- Mỗi phép gán: O(log n).
- Mỗi truy vấn tổng: hai lần lấy tiền tố, vẫn là O(log n).
- Toàn bộ: O((n + q) log n).
- Hai mảng `a` và `bit`: O(n) bộ nhớ.

Có cách xây Fenwick tuyến tính, nhưng không cần dùng để hiểu bước chuyển từ truy vấn tĩnh sang động. Không ghi thời gian khởi tạo là O(n) nếu mã vẫn gọi `add` cho từng phần tử.

## 8. Lời giải C++

Mã dưới đây dùng chỉ số từ 1, lưu lại giá trị hiện tại và chỉ in kết quả của thao tác loại 2.

```cpp
#include <iostream>
#include <vector>
using namespace std;

struct Fenwick {
    int n;
    vector<long long> bit;

    explicit Fenwick(int size) : n(size), bit(size + 1, 0) {}

    void add(int i, long long delta) {
        while (i <= n) {
            bit[i] += delta;
            i += i & -i;
        }
    }

    long long prefix(int i) const {
        long long result = 0;
        while (i > 0) {
            result += bit[i];
            i -= i & -i;
        }
        return result;
    }

    long long range_sum(int l, int r) const {
        return prefix(r) - prefix(l - 1);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) return 0;

    vector<long long> a(n + 1, 0);
    Fenwick fw(n);

    for (int i = 1; i <= n; ++i) {
        cin >> a[i];
        fw.add(i, a[i]);
    }

    for (int j = 0; j < q; ++j) {
        int type;
        cin >> type;

        if (type == 1) {
            int k;
            long long u;
            cin >> k >> u;
            long long delta = u - a[k];
            fw.add(k, delta);
            a[k] = u;
        } else {
            int l, r;
            cin >> l >> r;
            cout << fw.range_sum(l, r) << '\n';
        }
    }

    return 0;
}
```

Nhánh `else` dựa trên đầu vào hợp lệ của đề, nơi chỉ có loại 1 và 2. Nếu tự viết bộ kiểm tra định dạng, hãy kiểm tra mã loại thay vì lặng lẽ xem mọi giá trị khác 1 là truy vấn tổng.

## 9. Lời giải Python

Bản này đọc số theo từng dòng qua bộ đệm, không tạo trước một danh sách chứa mọi số của toàn bộ đầu vào. Kết quả được xuất theo lô tối đa 4096 dòng để không giữ O(q) chuỗi kết quả đến cuối chương trình.

```python
import sys


def integers():
    for line in sys.stdin.buffer:
        for token in line.split():
            yield int(token)


class Fenwick:
    def __init__(self, n):
        self.n = n
        self.bit = [0] * (n + 1)

    def add(self, i, delta):
        bit = self.bit
        n = self.n
        while i <= n:
            bit[i] += delta
            i += i & -i

    def prefix(self, i):
        bit = self.bit
        result = 0
        while i > 0:
            result += bit[i]
            i -= i & -i
        return result

    def range_sum(self, l, r):
        return self.prefix(r) - self.prefix(l - 1)


def main():
    data = integers()
    try:
        n = next(data)
    except StopIteration:
        return
    q = next(data)

    a = [0] * (n + 1)
    fw = Fenwick(n)

    for i in range(1, n + 1):
        a[i] = next(data)
        fw.add(i, a[i])

    output = []
    write = sys.stdout.write

    for _ in range(q):
        kind = next(data)
        x = next(data)
        y = next(data)

        if kind == 1:
            delta = y - a[x]
            fw.add(x, delta)
            a[x] = y
        else:
            output.append(str(fw.range_sum(x, y)))
            if len(output) >= 4096:
                write("\n".join(output) + "\n")
                output.clear()

    if output:
        write("\n".join(output) + "\n")


if __name__ == "__main__":
    main()
```

Bộ sinh số vẫn tách các token của dòng hiện tại, nên bộ nhớ đọc còn phụ thuộc độ dài dòng đầu vào. Với cách xuống dòng theo định dạng bài, số giá trị ban đầu trên một dòng có thể là O(n); cùng hai mảng và lô xuất cố định, bộ nhớ tổng vẫn là O(n). Không nên diễn giải việc dùng bộ đọc theo dòng thành “không tốn bộ nhớ đọc”.

Ở cả hai ngôn ngữ, việc cập nhật `a[k]` xuất hiện sau khi tính `delta`. Nếu ghi đè giá trị cũ trước, biểu thức `u - a[k]` sẽ luôn bằng 0.

## 10. Đối chiếu với bản chậm, không chỉ xem vài kết quả mẫu

Bản duyệt trực tiếp rất có ích làm lời giải tham chiếu cho dữ liệu nhỏ:

```text
slow = bản sao mảng ban đầu, cũng dùng chỉ số từ 1

với từng thao tác:
    nếu là 1 k u:
        slow[k] = u
    nếu là 2 l r:
        expected = 0
        với i từ l đến r:
            expected += slow[i]
        so expected với câu trả lời Fenwick
```

Bản chậm phải giữ đúng ý nghĩa **gán**, không dùng chung hàm cập nhật của bản nhanh. Nếu cùng sao chép một lỗi sang hai chương trình, việc chúng cho cùng kết quả không chứng minh được gì.

### Một ca biên tối thiểu

```text
1 5
1000000000
2 1 1
1 1 1000000000
2 1 1
1 1 3
2 1 1
```

Tự đối chiếu:

```text
1000000000
1000000000
3
```

Ca này đồng thời chạm `l = r = 1`, cập nhật vị trí cuối, gán lại cùng giá trị và giảm giá trị.

### Những nhóm ca cần thêm

| Nhóm ca | Lỗi muốn phát hiện |
|---|---|
| Truy vấn `[1,n]` sau mỗi lần gán | Cập nhật thiếu một ô cây hoặc tổng toàn mảng sai |
| Truy vấn `[k,k]` ngay sau gán tại `k` | Gán nhầm thành cộng, hoặc quên lưu giá trị hiện tại |
| Gán nhiều lần cùng một vị trí | Dùng giá trị ban đầu để tính mọi chênh lệch |
| Gán ở vị trí 1 và vị trí n | Sai điều kiện vòng lặp hoặc nhầm chỉ số 0 và 1 |
| Xen kẽ tăng, giảm, giữ nguyên giá trị | Không xử lý đúng chênh lệch âm hoặc bằng 0 |
| Nhiều phần tử bằng 1000000000 | Tràn kiểu tổng hoặc phép toán trung gian |
| Kích thước không phải lũy thừa của 2 | Giả định sai về hình dạng Fenwick |
| Chỉ truy vấn hoặc chỉ cập nhật | Đọc nhầm số thao tác, in thừa kết quả |

### Đối chiếu ngẫu nhiên có thể tái hiện

Dùng seed 17 cho một bộ sinh độc lập. Sinh 100 bộ nhỏ, mỗi bộ có từ 1 đến 30 phần tử và đúng 60 thao tác. Có thể chọn giá trị trong `[1, 1000000000]`; với truy vấn, luôn sinh `1 ≤ l ≤ r ≤ n`.

Một quy trình có ích:

1. Tạo mảng ban đầu và chuỗi thao tác bằng bộ sinh riêng.
2. Chủ động chèn các phép gán cùng giá trị và truy vấn một phần tử; không chỉ trông chờ ngẫu nhiên gặp ca cần thử.
3. Lưu chính đầu vào đã sinh. Cả C++ và Python phải đọc cùng các tệp đó, thay vì mỗi ngôn ngữ tự sinh dữ liệu từ cùng một seed.
4. Chạy bản trực tiếp và bản Fenwick, so số lượng dòng rồi so từng tổng.
5. Khi có sai lệch, lưu đầu vào, kết quả mong đợi, kết quả thực tế, chỉ số thao tác và thứ tự truy vấn tổng sai đầu tiên.
6. Cắt bỏ các thao tác sau lỗi đầu tiên, rồi thử bỏ dần các thao tác trước đó mà vẫn giữ được sai lệch. Mỗi lần rút gọn phải tính lại kết quả tham chiếu.
7. Chỉ sửa mã sau khi đã hiểu ca rút gọn; sau đó chạy lại cả bộ ca cũ.

Cùng seed không bảo đảm hai bộ sinh ở hai ngôn ngữ tạo cùng chuỗi. Lưu tệp đầu vào mới là cách đảm bảo phép so sánh dùng đúng cùng dữ liệu.

CSES 1648 nhận một bộ dữ liệu trong mỗi lần chạy, không có số lượng test ở đầu. Khi kiểm tra nhiều bộ liên tiếp, hãy chạy chương trình riêng cho từng tệp hoặc viết một bộ kiểm thử ngoài gọi lại hàm giải với trạng thái mới. Đừng ghép nhiều tệp thành một đầu vào rồi cho rằng đó là định dạng của đề. Nếu tái sử dụng đối tượng trong bộ kiểm thử, phải xóa mảng cũ, cây cũ và danh sách kết quả.

## 11. Từ kiểm tra đúng đến đánh giá thời gian, bộ nhớ

Sau khi vượt qua các ca nhỏ, mới kiểm tra ở giới hạn dữ liệu của trang đề.

- Ghi phiên bản trình biên dịch hoặc trình thông dịch và lệnh chạy.
- Ghi `n`, `q`, tỉ lệ cập nhật so với truy vấn và cách tạo dữ liệu.
- Khi đo cục bộ, tách thời gian đọc, xây cây, xử lý thao tác và xuất kết quả nếu có thể.
- Ghi bộ nhớ tối đa bằng cùng một công cụ đo để so sánh các phiên bản.
- Không in nhật ký gỡ lỗi vào đầu ra dùng để chấm. Nếu cần đo bên trong mã, gửi thông tin đo sang luồng lỗi chuẩn hoặc dùng bản đo riêng.
- Không so bản tối ưu của một ngôn ngữ với bản bật kiểm tra gỡ lỗi của ngôn ngữ khác rồi kết luận chỉ từ một lần chạy.

Nếu sai kết quả, ưu tiên kiểm tra chênh lệch khi gán, chỉ số đoạn và kiểu số. Nếu quá thời gian, kiểm tra xem có còn vòng lặp O(n) trong mỗi thao tác hoặc vô tình dựng lại cây sau mỗi lần gán không. Chỉ tối ưu đọc/ghi sau khi đã loại các lỗi về độ phức tạp.

Kết quả tự kiểm tra và kết quả hệ thống chấm là hai dữ kiện khác nhau. Chỉ ghi đã được chấp nhận khi thực sự có phản hồi tương ứng từ hệ thống; nếu chưa nộp, ghi rõ mới kiểm tra cục bộ.

## 12. Tự kiểm tra trước khi chuyển bài

Bạn nên tự trả lời được mà không nhìn mã:

- Vì sao `prefix(r) - prefix(l-1)` vẫn đúng trong bài động?
- Vì sao tổng tiền tố tĩnh không còn duy trì đủ nhanh khi cập nhật thường xuyên?
- Vì sao `add(k, u)` không phải là phép gán `a[k] = u`?
- Vì sao gán cùng giá trị hai lần phải không làm tổng thay đổi?
- Một ô `bit[i]` lưu đoạn nào, và vì sao không phải lúc nào cũng bằng `a[i]`?
- Vì sao cập nhật không được bắt đầu ở chỉ số 0?
- Kiểu của biểu thức trung gian có quan trọng dù biến nhận kết quả là 64 bit không?
- Khi hai lời giải khác nhau ở truy vấn thứ 20, bạn sẽ lưu gì để tái hiện lỗi?

Điểm cần mang sang các bài tiếp theo: **công thức truy vấn có thể không đổi, nhưng khi dữ liệu bắt đầu thay đổi, cấu trúc duy trì thông tin phải thay đổi theo**. Trong bước chuyển này, mấu chốt là giữ giá trị hiện tại, đổi phép gán thành chênh lệch, và dùng Fenwick để cập nhật đúng các tổng cần thiết.
