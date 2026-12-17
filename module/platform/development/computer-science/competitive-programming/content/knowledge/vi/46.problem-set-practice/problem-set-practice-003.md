# Giải CSES 1646 bằng tổng tiền tố và thử truy vấn một phần tử ở hai đầu mảng

## Mục tiêu của lượt luyện

Bài **CSES 1646 – Static Range Sum Queries** yêu cầu trả lời nhiều truy vấn tổng trên một mảng không thay đổi. Sau bài này, bạn cần tự giải thích được vì sao tổng tiền tố biến mỗi truy vấn thành hai lần đọc mảng, cài đặt bằng C++ và Python, đồng thời phát hiện lỗi chỉ số bằng hai truy vấn `[1, 1]` và `[n, n]`.

Đây là một lượt luyện trong chương **Luyện đề theo mã bài**: đọc ràng buộc, chọn thuật toán, chứng minh, cài đặt rồi kiểm tra cục bộ trước khi nộp. Trang đề để đối chiếu định dạng và giới hạn hiện hành: [CSES 1646](https://cses.fi/problemset/task/1646). Nội dung dưới đây không ghi nhận một lần nộp hay kết quả chấm thực tế.

## 1. Đề bài và ca cần tự giải

Cho mảng `x[1..n]` và `q` truy vấn. Mỗi truy vấn gồm hai chỉ số `a, b`, với `1 ≤ a ≤ b ≤ n`. Hãy in:

```text
x[a] + x[a+1] + ... + x[b]
```

Chỉ số bắt đầu từ **1**, và đoạn lấy **cả hai đầu**. Các truy vấn không gán lại hay cộng thêm vào phần tử nào.

### Định dạng

- Dòng đầu: `n q`.
- Tiếp theo: `n` số nguyên của mảng.
- Tiếp theo: `q` cặp `a b`.
- Đầu ra: một tổng cho mỗi truy vấn, mỗi tổng trên một dòng.

Với ràng buộc của bài, `n, q ≤ 200000` và `1 ≤ x[i] ≤ 10^9`. Trước khi nộp, vẫn cần đọc giới hạn thời gian, bộ nhớ và các lựa chọn ngôn ngữ trên trang đề.

### Ca kiểm tra chính

```text
5 4
1000000000 1000000000 1000000000 7 2
1 1
5 5
1 3
2 5
```

Trước khi đọc phần tự đối chiếu, hãy làm ba việc:

1. Tính bằng tay tổng của cả bốn truy vấn.
2. Viết mảng tổng tiền tố, gồm cả phần tử ở chỉ số `0`.
3. Chỉ ra truy vấn nào làm lộ lỗi dùng kiểu số nguyên 32 bit có dấu.

Hai truy vấn đầu không phải ca trang trí: chúng buộc công thức xử lý được một phần tử ở sát mỗi đầu mảng.

## 2. Vì sao không cộng lại từ đầu cho từng truy vấn?

Cách trực tiếp duyệt các phần tử từ `a` đến `b` cần `O(b-a+1)` thời gian. Nếu mỗi truy vấn đều hỏi cả mảng, tổng thời gian là `O(nq)`.

Với `n = q = 200000`, cách này có thể phải cộng khoảng `40000000000` phần tử. Đọc nhanh hơn không loại bỏ được lượng công việc đó.

Mảng **tĩnh** là điều kiện quyết định: tổng của các đoạn đầu mảng không thay đổi trong suốt quá trình trả lời. Ta tính chúng một lần rồi dùng lại. Không cần cấu trúc hỗ trợ cập nhật như cây Fenwick cho bài này.

## 3. Tổng tiền tố và quy ước chỉ số

Đặt `prefix[i]` là tổng của đúng `i` phần tử đầu tiên:

```text
prefix[0] = 0
prefix[i] = prefix[i-1] + x[i], với 1 ≤ i ≤ n
```

`prefix[0]` biểu diễn đoạn rỗng, không phải phần tử đầu tiên của mảng dữ liệu. Mảng `prefix` vì vậy cần `n + 1` ô.

Để tính tổng đoạn `[a, b]`, lấy tổng đến `b` rồi bỏ phần nằm trước `a`:

```text
sum(a, b) = prefix[b] - prefix[a-1]
```

Phần bị trừ chỉ chứa các vị trí `1..a-1`. Nếu trừ `prefix[a]`, bạn đã bỏ cả `x[a]` và vô tình tính đoạn `[a+1, b]`.

### Hai đầu mảng có gì đặc biệt?

| Truy vấn | Công thức | Kết quả phải là |
|---|---|---|
| `[1, 1]` | `prefix[1] - prefix[0]` | `x[1]` |
| `[n, n]` | `prefix[n] - prefix[n-1]` | `x[n]` |
| `[1, n]` | `prefix[n] - prefix[0]` | Tổng cả mảng |
| `[k, k]` | `prefix[k] - prefix[k-1]` | `x[k]` |

Không cần nhánh `if (a == 1)`. Chính ô `prefix[0] = 0` giúp công thức dùng thống nhất.

### Chứng minh ngắn gọn

Ban đầu `prefix[0] = 0` đúng là tổng của không phần tử nào. Nếu `prefix[i-1]` đã là tổng `x[1]..x[i-1]`, việc cộng thêm `x[i]` cho ta đúng tổng `x[1]..x[i]`. Do đó mọi tổng tiền tố được xây dựng đúng.

`prefix[b]` chứa các phần tử `x[1]..x[b]`, còn `prefix[a-1]` chứa đúng `x[1]..x[a-1]`. Khi lấy hiệu, các phần tử trước `a` triệt tiêu, chỉ còn `x[a]..x[b]`. Vì mảng không thay đổi, kết luận này đúng cho mọi truy vấn.

## 4. Kiểu dữ liệu và phép cộng trung gian

Mỗi phần tử có thể vừa với số nguyên 32 bit có dấu, nhưng tổng thì không. Trong ca chính, chỉ ba phần tử đầu đã có tổng `3000000000`, lớn hơn `2147483647`.

Tổng lớn nhất theo các ràng buộc trên là:

```text
200000 × 1000000000 = 200000000000000
```

C++ cần dùng kiểu 64 bit, chẳng hạn `long long`, cho các tổng tiền tố và kết quả. Phải kiểm tra cả **kiểu của biểu thức trước khi gán**, không chỉ kiểu biến nhận kết quả.

Ví dụ không an toàn trong C++:

```cpp
int u = 1000000000, v = 1000000000, w = 1000000000;
long long total = u + v + w; // Biểu thức được cộng bằng int trước khi gán.
```

Tràn số nguyên có dấu trong C++ là hành vi không xác định; không được dựa vào một giá trị âm cụ thể để nhận diện nó. Có thể sửa bằng cách nâng kiểu ngay từ toán hạng đầu:

```cpp
long long total = 1LL * u + v + w;
```

Trong lời giải bên dưới, `prefix[i-1]` đã có kiểu `long long`, nên phép cộng với `value` được thực hiện bằng kiểu phù hợp. Python dùng số nguyên có độ lớn tùy ý, không gặp giới hạn 32 bit này, nhưng vẫn phải quản lý thời gian và bộ nhớ.

## 5. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long value;
        cin >> value;
        prefix[i] = prefix[i - 1] + value;
    }

    for (int i = 0; i < q; ++i) {
        int a, b;
        cin >> a >> b;
        cout << prefix[b] - prefix[a - 1] << '\n';
    }
    return 0;
}
```

Không cần giữ riêng mảng ban đầu: sau khi cộng một giá trị vào tổng tiền tố, mọi thông tin cần để trả lời truy vấn đã nằm trong `prefix`.

- Xây dựng: `O(n)` thời gian.
- Mỗi truy vấn: `O(1)` thời gian.
- Cả chương trình: `O(n + q)` thời gian, `O(n)` bộ nhớ phụ.

Đây là bộ nhớ của cấu trúc lời giải, không phải toàn bộ chi phí của tiến trình chạy.

## 6. Cài đặt Python 3

```python
import sys


def solve():
    tokens = iter(map(int, sys.stdin.buffer.read().split()))
    n = next(tokens)
    q = next(tokens)

    prefix = [0] * (n + 1)
    for i in range(1, n + 1):
        prefix[i] = prefix[i - 1] + next(tokens)

    answers = []
    for _ in range(q):
        a = next(tokens)
        b = next(tokens)
        answers.append(str(prefix[b] - prefix[a - 1]))

    sys.stdout.write('\n'.join(answers))


if __name__ == '__main__':
    solve()
```

Bộ đọc trên tách theo khoảng trắng nên không phụ thuộc vào việc các số bị ngắt dòng ở đâu. Gom kết quả rồi ghi một lần giúp tránh nhiều lần gọi xuất dữ liệu.

Thời gian vẫn là `O(n + q)`. Riêng mảng `prefix` cần `O(n)` bộ nhớ, nhưng **toàn bộ cách cài đặt Python này dùng `O(n + q)` bộ nhớ** vì đọc sẵn các token và giữ các dòng kết quả. `map` chuyển từng token thành số khi được yêu cầu; nó không làm cho danh sách token do `split()` tạo ra biến mất. Nếu giới hạn bộ nhớ chặt, cần cân nhắc bộ đọc theo dòng và ghi đầu ra theo từng nhóm, thay vì chỉ nhìn vào kích thước `prefix`.

## 7. Tự đối chiếu ca chính

Phần này là đáp án để kiểm tra sau khi đã tự tính.

### Mảng tiền tố

| Chỉ số `i` | `x[i]` | `prefix[i]` |
|---|---:|---:|
| 0 | Không có | 0 |
| 1 | 1000000000 | 1000000000 |
| 2 | 1000000000 | 2000000000 |
| 3 | 1000000000 | 3000000000 |
| 4 | 7 | 3000000007 |
| 5 | 2 | 3000000009 |

### Từng truy vấn

| Truy vấn | Cộng trực tiếp | Lấy hiệu tiền tố | Kết quả |
|---|---|---|---:|
| `[1, 1]` | `1000000000` | `prefix[1] - prefix[0]` | 1000000000 |
| `[5, 5]` | `2` | `prefix[5] - prefix[4]` | 2 |
| `[1, 3]` | `1000000000 + 1000000000 + 1000000000` | `prefix[3] - prefix[0]` | 3000000000 |
| `[2, 5]` | `1000000000 + 1000000000 + 7 + 2` | `prefix[5] - prefix[1]` | 2000000009 |

Đầu ra chính xác, không có dấu phân cách hàng nghìn:

```text
1000000000
2
3000000000
2000000009
```

Truy vấn thứ ba phơi bày giới hạn 32 bit dù từng giá trị đầu vào riêng lẻ đều nhỏ hơn giới hạn đó. Truy vấn cuối cũng kiểm tra việc loại bỏ đúng phần tử đầu tiên, không loại bỏ luôn phần tử thứ hai.

## 8. Bộ kiểm tra cục bộ có chủ đích

### Mảng chỉ có một phần tử

```text
1 3
7
1 1
1 1
1 1
```

Kết quả là ba dòng, mỗi dòng bằng `7`. Lúc này hai đầu mảng trùng nhau. Ca này phát hiện truy cập ngoài mảng, đọc nhầm chỉ số `0` và việc vô tình thay đổi dữ liệu sau truy vấn.

### Bổ sung truy vấn nhưng giữ nguyên mảng chính

Tạo một tệp đầu vào độc lập với `n = 5`, `q = 4`, cùng năm giá trị ban đầu và bốn truy vấn sau:

```text
1 5
2 2
4 5
3 3
```

Tự tính trước rồi đối chiếu với các kết quả theo thứ tự: `3000000009`, `1000000000`, `9`, `1000000000`. Đừng chỉ nối bốn dòng truy vấn vào tệp cũ mà quên sửa `q`.

### So với lời giải chậm trên các bộ nhỏ

Giữ một bản tính trực tiếp làm lời giải tham chiếu. Nếu mảng `x` của bản kiểm tra dùng chỉ số Python từ `0`, công thức tham chiếu là:

```python
expected = sum(x[a - 1:b])
```

Cận phải của lát cắt Python không được lấy, nên `b` ở đây tương ứng với vị trí `b` trong đề có chỉ số từ `1`.

Với nhiều mảng nhỏ, chẳng hạn `1 ≤ n ≤ 30`, hãy duyệt **mọi** cặp `1 ≤ a ≤ b ≤ n` và so sánh tổng trực tiếp với `prefix[b] - prefix[a-1]`. Có thể dùng seed `17` để sinh dữ liệu lặp lại được. Lưu chính đầu vào đã sinh nếu muốn hai chương trình C++ và Python đọc cùng dữ liệu; không nên giả định hai bộ sinh của hai ngôn ngữ tự tạo ra cùng dãy chỉ vì dùng cùng seed.

Nếu có sai lệch, lưu mảng, cặp `a b` sai đầu tiên, kết quả mong đợi và kết quả thực tế. Rút gọn mảng hoặc số truy vấn nhưng vẫn giữ được lỗi, rồi mới sửa. Không cần đưa các thao tác cập nhật vào bộ sinh của bài tĩnh này.

## 9. Đọc lỗi theo dấu hiệu

| Dấu hiệu | Nguyên nhân cần kiểm tra đầu tiên |
|---|---|
| Truy vấn `[1, 1]` ra `0` | Có đang trừ `prefix[a]` thay vì `prefix[a-1]` không? |
| Truy vấn ở đầu mảng gây lỗi | Có tạo và khởi tạo `prefix[0]` không? |
| Truy vấn `[n, n]` sai hoặc lỗi truy cập | Mảng tiền tố có đủ `n+1` ô và đã tính đến `n` chưa? |
| Các tổng nhỏ đúng, tổng lớn sai trong C++ | Kiểu của tổng tiền tố và phép cộng trung gian có đủ lớn không? |
| Kết quả lệch sau truy vấn đầu tiên | Có vô tình sửa `prefix` khi trả lời không? |
| Chạy quá lâu với truy vấn dài | Có còn vòng lặp từ `a` đến `b` trong mỗi truy vấn không? |
| Số dòng kết quả không bằng `q` | Có đọc đúng `n` giá trị và đúng `q` cặp chỉ số không? |

Nếu hệ thống chấm báo sai đáp án, đừng đoán ngay là vấn đề tốc độ đọc. Trước hết hãy chạy lại hai truy vấn một phần tử ở hai đầu và ca tổng vượt 32 bit. Nếu báo quá thời gian, kiểm tra độ phức tạp trước khi tối ưu cú pháp.

## 10. Chốt lượt luyện

Trước khi coi bài đã hoàn thành, tự trả lời:

- Tôi có giải thích được `prefix[0]` và phần bị trừ trong công thức không?
- Hai truy vấn `[1, 1]`, `[n, n]` có trả đúng giá trị ban đầu không?
- C++ có cộng bằng kiểu 64 bit ngay trong biểu thức không?
- Hai bản C++ và Python có cho cùng kết quả trên cùng tệp kiểm tra không?
- Tôi có phân biệt bộ nhớ của tổng tiền tố với bộ nhớ do cách đọc và ghi tạo ra không?

Khi chạy thử, lưu phiên bản trình biên dịch hoặc trình thông dịch, lệnh chạy và bộ nhớ tối đa của môi trường. Với dữ liệu lớn, tách thời gian đọc, xây dựng tiền tố và trả lời truy vấn nếu cần tìm nút thắt; không trộn phần đo đạc vào đầu ra nộp bài.

Nhật ký lượt luyện nên ghi mã **CSES 1646**, các ca biên đã thử, lỗi đầu tiên và cách sửa. Chỉ ghi kết quả chấm khi thực sự đã nộp và nhận được kết quả. Điểm cần nhớ không phải một đoạn mã mẫu, mà là quyết định: **mảng tĩnh, nhiều tổng đoạn → tiền xử lý một lần, lấy hiệu hai tổng tiền tố cho mỗi truy vấn**.

