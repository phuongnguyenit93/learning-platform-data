# Sửa lời giải Wrong Answer bằng thu nhỏ phản ví dụ

Một ca kiểm thử dài cho biết lời giải sai, nhưng chưa cho biết vì sao. Thu nhỏ phản ví dụ là quá trình bỏ bớt dữ liệu và đơn giản hóa các giá trị, trong khi vẫn giữ được sự khác biệt giữa lời giải đang kiểm tra và đáp án đúng. Mục tiêu là biến một kết quả **Wrong Answer (WA)** thành một lỗi có thể giải thích bằng vài dòng dữ liệu.

Bài này thuộc phần thực hành tổng hợp của lập trình thi đấu: tìm ca sai, xây lời giải đối chiếu, thu nhỏ ca đó, xác định giả định hỏng, sửa chương trình rồi kiểm thử lại trong giới hạn thời gian và bộ nhớ.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Viết điều kiện xác nhận một đầu vào là phản ví dụ hợp lệ.
- Thu nhỏ đầu vào bằng cách xóa đoạn, giảm số lượng và đơn giản hóa giá trị.
- Phân biệt phản ví dụ nhỏ với phản ví dụ nhỏ nhất.
- Dùng phản ví dụ để tìm lỗi bản chất, thay vì vá riêng một ca.
- Giữ ca sai thành kiểm thử hồi quy sau khi sửa.

Quy trình cốt lõi:

```text
Có ca nghi ngờ
      ↓
Xác nhận đầu vào hợp lệ và đáp án đối chiếu đáng tin
      ↓
Thử một phép thu nhỏ
      ↓
Vẫn cùng loại sai? ── Không → bỏ thay đổi
      │
      Có
      ↓
Giữ ca mới và tiếp tục
      ↓
Giải thích nguyên nhân → sửa → kiểm thử hồi quy
```

## 2. Phản ví dụ phải được định nghĩa chính xác

Gọi:

- `C(x)`: kết quả của chương trình cần kiểm tra trên đầu vào `x`.
- `B(x)`: kết quả của lời giải đối chiếu đáng tin cậy.
- `valid(x)`: đầu vào thỏa toàn bộ ràng buộc đề bài.

Với bài có một đáp án số nguyên duy nhất:

```text
fails(x) = valid(x) và C(x) khác B(x)
```

Một phép biến đổi chỉ được chấp nhận khi đầu vào mới vẫn hợp lệ và `fails` vẫn đúng.

### Không đồng nhất mọi lỗi với WA

Nếu chương trình đang sai đáp án, nhưng ca sau khi sửa dữ liệu lại làm chương trình truy cập bộ nhớ sai hoặc vượt thời gian, bạn đã đổi loại lỗi đang điều tra. Hãy ghi riêng các hiện tượng đó; đừng tự động coi chúng là cùng một phản ví dụ WA.

Trong chương trình chấm thử chạy tiến trình riêng, cần kiểm tra cả mã thoát, thời gian chạy và khả năng đọc kết quả. Với bài có nhiều đáp án hợp lệ, so sánh chuỗi đầu ra với một đáp án mẫu là không đủ: phải dùng bộ kiểm tra tính hợp lệ và giá trị mục tiêu.

## 3. Bài thực hành: đếm cặp có tổng bằng K

### Đề bài

Cho mảng `a` gồm `n` số nguyên và một số nguyên `K`. Đếm số cặp **chỉ số** `(i, j)` sao cho:

- `1 ≤ i < j ≤ n`.
- `a[i] + a[j] = K`.

Các phần tử bằng nhau ở những vị trí khác nhau vẫn tạo ra các cặp khác nhau.

**Ràng buộc:**

- `1 ≤ n ≤ 200000`.
- `-10^9 ≤ a[i] ≤ 10^9`.
- `-2 × 10^9 ≤ K ≤ 2 × 10^9`.

**Đầu vào:** dòng đầu chứa `n K`; dòng tiếp theo chứa `n` phần tử.

**Đầu ra:** một số nguyên là số cặp thỏa mãn.

### Chương trình nghi ngờ

Ý tưởng là quét từ trái sang phải, lưu những giá trị đã gặp:

```cpp
#include <bits/stdc++.h>
using namespace std;

long long suspect(const vector<long long>& a, long long k) {
    set<long long> seen;
    long long ans = 0;
    for (long long x : a) {
        if (seen.count(k - x)) {
            ++ans;
        }
        seen.insert(x);
    }
    return ans;
}
```

Lời giải có vẻ hợp lý vì chỉ ghép phần tử hiện tại với các phần tử đứng trước. Tuy nhiên, cần kiểm chứng xem cấu trúc dữ liệu có giữ đủ thông tin mà đề bài yêu cầu không.

## 4. Viết lời giải vét cạn làm đối chiếu

Với mảng nhỏ, duyệt mọi cặp chỉ số là cách kiểm tra độc lập, dễ đọc:

```cpp
long long brute(const vector<long long>& a, long long k) {
    long long ans = 0;
    int n = static_cast<int>(a.size());
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            if (a[i] + a[j] == k) {
                ++ans;
            }
        }
    }
    return ans;
}
```

Hàm này tốn `O(n²)` thời gian và `O(1)` bộ nhớ phụ. Nó chỉ dùng cho ca nhỏ khi kiểm thử, không phải lời giải nộp với `n = 200000`.

Các phần tử trong mã đều là `long long`, nên phép cộng được thực hiện bằng số nguyên 64 bit. Nếu mảng dùng `int`, cần ép kiểu trước phép cộng, chẳng hạn `1LL * a[i] + a[j]`. Đừng để cả chương trình nghi ngờ và chương trình đối chiếu cùng mắc một lỗi số học.

Trước khi tin lời giải đối chiếu, kiểm tra tay vài ca:

| Mảng | K | Đáp án | Lý do |
|---|---:|---:|---|
| `[5]` | 10 | 0 | Không có hai chỉ số khác nhau |
| `[1, 1]` | 2 | 1 | Chỉ có cặp `(1, 2)` |
| `[1, 1, 1]` | 2 | 3 | Có ba cách chọn hai vị trí |
| `[-2, 2, 0]` | 0 | 1 | Chỉ có cặp `-2, 2` |
| `[0, 0, 0, 0]` | 0 | 6 | Có `4 × 3 / 2` cặp |

## 5. Tìm một ca sai rồi giảm dần

Có thể phát hiện ca sai bằng kiểm thử vi sai: sinh đầu vào nhỏ, chạy cả `suspect` và `brute`, dừng khi kết quả khác nhau.

Một cách sinh phù hợp với bài này:

- Chọn `n` trong khoảng 1 đến 12.
- Chọn mỗi phần tử trong khoảng `[-3, 3]`.
- Chọn `K` trong khoảng `[-6, 6]`.
- Dùng hạt giống cố định và lưu nguyên ca đầu tiên sai.

Miền giá trị nhỏ làm các phần tử trùng nhau xuất hiện thường xuyên. Chỉ sinh các số ngẫu nhiên trên một miền rất rộng dễ bỏ sót lỗi liên quan đến tần suất.

Giả sử đã lưu được ca sau:

```text
7 2
8 1 4 1 1 7 9
```

Ba số `1` tạo ra ba cặp đúng. `brute` trả về `3`, còn `suspect` trả về `2`.

### 5.1. Xóa các phần không cần thiết

Mỗi khi xóa phần tử, phải cập nhật `n` trong đầu vào. Giữ nguyên thứ tự tương đối của các phần tử còn lại.

| Thử nghiệm | K | Đúng | Chương trình | Quyết định |
|---|---:|---:|---:|---|
| `[8, 1, 4, 1, 1, 7, 9]` | 2 | 3 | 2 | Ca sai ban đầu |
| `[1, 4, 1, 1]` | 2 | 3 | 2 | Giữ, lỗi còn |
| `[1, 1, 1]` | 2 | 3 | 2 | Giữ, lỗi còn |
| `[1, 1]` | 2 | 1 | 1 | Bỏ thay đổi, lỗi đã mất |

Ca ba phần tử đã loại bỏ các giá trị gây nhiễu. Nếu chỉ nhìn ca dài, bạn có thể nghi ngờ thứ tự hoặc những số lớn. Ca ngắn cho thấy lỗi gắn với giá trị lặp.

### 5.2. Đơn giản hóa giá trị nhưng không làm mất lỗi

Thử thay riêng số `1` đầu tiên thành `0`:

```text
3 2
0 1 1
```

Đáp án đúng và đáp án chương trình đều là `1`. Phải bỏ thay đổi này.

Tuy nhiên, có thể biến đổi đồng thời:

```text
a'[i] = a[i] - 1
K'    = K - 2
```

Quan hệ tổng được bảo toàn vì:

```text
a'[i] + a'[j] = K'
⇔ a[i] + a[j] - 2 = K - 2
⇔ a[i] + a[j] = K
```

Với ca hiện tại, đầu vào mới vẫn nằm trong ràng buộc:

```text
3 0
0 0 0
```

Đáp án đúng vẫn là `3`, chương trình vẫn in `2`. Đây là ca ngắn, giá trị đơn giản, dễ kiểm tra tay.

Dù một phép biến đổi bảo toàn đáp án toán học, vẫn cần chạy lại chương trình nghi ngờ: chương trình sai có thể phản ứng khác sau phép biến đổi.

## 6. Tự động hóa bước xóa dữ liệu

Thuật toán dưới đây tìm ca không thể giảm thêm bằng cách xóa **một phần tử**:

```text
reduce_by_single_deletion(x):
    assert valid(x) and fails(x)

    repeat:
        changed = false

        for i from 0 to length(x.a) - 1:
            y = bản sao của x
            xóa phần tử thứ i khỏi y.a
            cập nhật y.n

            if valid(y) and fails(y):
                x = y
                changed = true
                break  // duyệt lại từ đầu với ca mới

        if not changed:
            return x
```

Điều kiện `valid(y)` chặn trường hợp xóa phần tử cuối cùng làm `n = 0`. Sau một lần xóa thành công phải duyệt lại: một phần tử chưa xóa được trước đó có thể xóa được trong ca mới.

### 6.1. Xóa theo khối để giảm nhanh hơn

Với ca dài, thử từng phần tử ngay từ đầu có thể tốn nhiều lần chạy:

1. Chia dãy thành một số khối liên tiếp.
2. Thử xóa từng khối và kiểm tra phần còn lại.
3. Nếu còn sai, nhận ca mới rồi lặp lại.
4. Nếu không khối nào xóa được, tăng độ chia nhỏ.
5. Khi đã thử đến khối một phần tử, thực hiện một lượt xóa đơn đến khi ổn định.

Đó là tinh thần của delta debugging: tìm phần dữ liệu có thể bỏ bằng các phép thử có hệ thống. Không nên giả định rằng cứ xóa nhiều hơn thì chắc chắn vẫn sai; tính chất gây lỗi thường không đơn điệu.

Đặt ngân sách số lần chạy hoặc tổng thời gian cho bộ thu nhỏ. Khi hết ngân sách, lưu ca nhỏ nhất đã tìm được theo tiêu chí đã chọn, thay vì mất toàn bộ tiến độ.

### 6.2. Không tạo vòng lặp khi giảm giá trị

Nếu thêm các phép đổi giá trị, hãy chọn một thứ tự ưu tiên giảm rõ ràng, ví dụ:

```text
(n, max(|K|, |a[1]|, ..., |a[n]|), |K| + tổng |a[i]|)
```

So sánh từ trái sang phải. Chỉ nhận ca mới nếu nó vẫn sai và bộ tiêu chí nhỏ hơn. Nhờ đó, bộ thu nhỏ không liên tục đổi qua lại giữa hai ca tương đương.

Đây là một tiêu chí thực dụng, không phải định nghĩa duy nhất của độ nhỏ. Ca ít đỉnh nhưng nhãn lớn có thể dễ đọc hơn ca nhiều đỉnh có nhãn nhỏ.

## 7. Ca tối giản không nhất thiết nhỏ nhất toàn cục

Một ca **tối giản theo phép xóa đơn** nghĩa là: xóa bất kỳ một phần tử nào cũng làm đầu vào không hợp lệ hoặc làm mất lỗi. Nó không bảo đảm rằng:

- Không thể xóa đồng thời hai phần tử.
- Không thể đổi giá trị rồi xóa tiếp.
- Không tồn tại một ca khác ngắn hơn gây cùng lỗi.

Kết quả phụ thuộc vào các phép biến đổi và thứ tự thử. Sau khi giảm giá trị, nên thử xóa lại; sau khi xóa, nên thử giảm giá trị lại.

Trong ví dụ này, ta còn có thể chứng minh độ dài ba là nhỏ nhất đối với lỗi đang xét:

- Với một phần tử, cả hai hàm đều trả về `0`.
- Với hai phần tử, khi xét phần tử thứ hai, tập hợp chứa đúng giá trị của phần tử thứ nhất. Chương trình đếm `1` đúng khi cặp duy nhất có tổng bằng `K`.
- Với ba số `0` và `K = 0`, chương trình đã sai.

Chứng minh riêng này mạnh hơn kết luận “bộ thu nhỏ không tìm được ca nhỏ hơn”.

## 8. Đọc phản ví dụ để tìm nguyên nhân

Truy vết ca `[0, 0, 0]`, `K = 0`:

| Phần tử đang xét | Số phần tử 0 đã gặp | Số cặp mới đúng | Số cặp mới chương trình cộng |
|---|---:|---:|---:|
| Thứ nhất | 0 | 0 | 0 |
| Thứ hai | 1 | 1 | 1 |
| Thứ ba | 2 | 2 | 1 |
| Tổng | | 3 | 2 |

Lỗi không nằm ở công thức `K - x` hoặc thứ tự duyệt. Lỗi là `set` chỉ lưu **có hay không**, trong khi bài toán cần **có bao nhiêu**.

Phát biểu đúng trước mỗi bước phải là:

> Với mỗi giá trị v, cần biết số lần v xuất hiện ở những vị trí đã duyệt.

Một sửa chữa như “nếu cả ba phần tử bằng nhau thì in 3” chỉ vá biểu hiện. Mảng bốn số `0` hoặc mảng có nhiều nhóm giá trị vẫn sai. Cần thay thông tin được lưu, không thêm ngoại lệ cho phản ví dụ.

## 9. Sửa lời giải và kiểm tra độ phức tạp

Dùng bảng tần suất. Khi đọc giá trị `x` ở vị trí hiện tại, mỗi phần tử trước đó có giá trị `K - x` tạo ra đúng một cặp mới.

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long k;
    cin >> n >> k;

    map<long long, long long> freq;
    long long ans = 0;

    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;

        auto it = freq.find(k - x);
        if (it != freq.end()) {
            ans += it->second;
        }

        ++freq[x];  // cập nhật sau khi đếm
    }

    cout << ans << '\n';
    return 0;
}
```

### Vì sao phải đếm trước khi tăng tần suất?

Nếu tăng `freq[x]` trước, trường hợp `2 × x = K` sẽ tính cả việc ghép phần tử hiện tại với chính nó. Với `n = 1, a = [0], K = 0`, lỗi này sẽ cho `1` thay vì `0`.

### Chứng minh ngắn

Trước khi xét vị trí `j`, `freq[v]` là số chỉ số `i < j` có `a[i] = v`. Vì vậy, `freq[K - a[j]]` chính là số cặp hợp lệ có chỉ số thứ hai bằng `j`.

Mỗi cặp hợp lệ được cộng đúng một lần khi duyệt chỉ số thứ hai của nó. Không cặp nào dùng cùng một vị trí hai lần.

### Tài nguyên

Với `d` là số giá trị phân biệt:

- Thời gian: `O(n log(d + 1))` với `std::map`.
- Bộ nhớ phụ: `O(d)`.
- Có thể đọc từng phần tử, không cần lưu toàn bộ mảng trong lời giải nộp.

Số cặp tối đa là `n(n - 1)/2`. Với `n = 200000`, giá trị này bằng `19999900000`, vượt kiểu số nguyên 32 bit có dấu. Biến đáp án phải dùng `long long`; các phép tính `K - x` cũng dùng kiểu này.

## 10. Kiểm thử sau khi sửa: không chỉ chạy lại ca tối giản

Giữ cả ca gốc và ca thu nhỏ. Ca gốc bảo vệ bối cảnh đã phát hiện lỗi; ca thu nhỏ giúp hiểu và định vị lỗi nhanh.

Bộ kiểm thử hồi quy tối thiểu:

| Đầu vào logic | Đáp án |
|---|---:|
| `a = [0], K = 0` | 0 |
| `a = [1, 1], K = 2` | 1 |
| `a = [0, 0, 0], K = 0` | 3 |
| `a = [0, 0, 0, 0], K = 0` | 6 |
| `a = [1, 1, 2, 2], K = 3` | 4 |
| `a = [-2, -2, 2, 2], K = 0` | 4 |
| `a = [1, 2, 3], K = 10` | 0 |
| `a = [8, 1, 4, 1, 1, 7, 9], K = 2` | 3 |
| 200000 số `0`, `K = 0` | 19999900000 |

Tiếp theo:

1. Chạy lại kiểm thử vi sai với nhiều hạt giống, trên các mảng nhỏ.
2. Liệt kê có hệ thống một miền rất nhỏ, chẳng hạn `n = 1..7`, `a[i] ∈ {-1, 0, 1}`, `K = -2..2`.
3. Chạy ca biên lớn để kiểm tra thời gian, bộ nhớ và tràn số.
4. Chỉ dùng vét cạn cho ca nhỏ; không chạy vòng lặp `O(n²)` trên ca 200000 phần tử.

Vượt qua những kiểm thử này chưa thay thế chứng minh đúng. Nó giúp kiểm tra xem phần cài đặt có thực hiện đúng lập luận hay không.

## 11. Thu nhỏ các kiểu đầu vào khác

Phép giảm phải tôn trọng cấu trúc của đề:

| Kiểu dữ liệu | Phép giảm thường dùng | Điều kiện cần giữ |
|---|---|---|
| Nhiều test độc lập | Bỏ bớt test, cập nhật `T` | Giữ thứ tự nếu nghi có trạng thái sót giữa test |
| Mảng, chuỗi | Xóa đoạn, giảm độ dài, giảm bảng ký tự | Cập nhật độ dài; giữ điều kiện không rỗng nếu có |
| Đồ thị | Bỏ cạnh hoặc bỏ đỉnh rồi đánh lại nhãn | Giữ miền nhãn, tính liên thông, hướng cạnh theo đề |
| Cây | Bỏ lá và cạnh kề, đánh lại nhãn | Vẫn là cây hợp lệ, không xóa tùy tiện cạnh trong cây |
| Truy vấn động | Bỏ nhóm thao tác | Không truy vấn phần tử chưa tạo hoặc xóa đối tượng không tồn tại |
| Hoán vị | Giảm số phần tử và chuẩn hóa hạng | Các giá trị vẫn là hoán vị của miền mới |

Không áp dụng nén tọa độ một cách máy móc. Nó có thể bảo toàn so sánh thứ tự nhưng không bảo toàn tổng, hiệu hoặc khoảng cách. Với bài đếm tổng bằng `K`, thay các giá trị bằng thứ hạng có thể thay đổi hoàn toàn đáp án.

Nếu một ca chỉ sai khi chạy sau ca khác, hãy giữ cả chuỗi test cần thiết. Thu nhỏ từng test tách rời có thể làm mất lỗi do chưa xóa dữ liệu toàn cục.

## 12. Những bẫy khiến quá trình thu nhỏ thất bại

### Lời giải đối chiếu cũng sai

Hãy dùng cách làm đơn giản và độc lập. Nếu cả hai bản đều dùng cùng công thức suy luận chưa được chứng minh, việc chúng cho kết quả giống nhau không có nhiều ý nghĩa.

### Phản ví dụ không tái hiện ổn định

Chạy lại cùng một đầu vào. Nếu kết quả thay đổi, ưu tiên điều tra biến chưa khởi tạo, truy cập ngoài mảng, trạng thái toàn cục hoặc phụ thuộc môi trường. Chưa nên kết luận một phép thu nhỏ “làm mất lỗi” chỉ từ một lần chạy không ổn định.

### Bộ sinh tạo đầu vào ngoài đề

Một cây mất liên thông, một chỉ số ngoài miền hoặc số truy vấn không khớp khai báo không phải phản ví dụ hợp lệ cho lời giải trong phạm vi đề.

### Giảm mã nguồn đồng thời với đầu vào

Khi đang thu nhỏ đầu vào, giữ nguyên phiên bản chương trình nghi ngờ và bản đối chiếu. Sửa mã giữa chừng làm thay đổi điều kiện `fails`, khiến lịch sử thử nghiệm khó giải thích.

### Coi ca tối giản là toàn bộ đặc tả

Ca `[0, 0, 0]` chỉ giúp nhìn rõ vấn đề. Bản sửa vẫn phải đúng cho số âm, nhiều nhóm giá trị, không có cặp và số lượng cặp lớn.

## 13. Bài tự luyện và phần tự đối chiếu

### Yêu cầu

Không xem phần gợi ý ngay, hãy làm ba việc:

1. Với `a = [6, 2, 2, 9, 2]`, `K = 4`, tính hai kết quả của `brute` và `suspect`. Thu nhỏ bằng xóa phần tử, rồi đơn giản hóa giá trị.
2. Một bản sửa tăng `freq[x]` trước khi cộng `freq[K - x]`. Tìm ca sai có độ dài nhỏ nhất và giải thích.
3. Sau khi tìm thấy ca không xóa đơn được nữa, bạn có được tuyên bố đó là ca nhỏ nhất toàn cục không? Cần thêm điều gì để tuyên bố mạnh hơn?

### Tự đối chiếu

1. Có ba số `2`, nên đáp án đúng là `3`; bản dùng tập hợp trả về `2`. Bỏ `6` và `9` được `[2, 2, 2]`, `K = 4`. Trừ `2` khỏi từng phần tử và trừ `4` khỏi `K` được `[0, 0, 0]`, `K = 0`, vẫn sai.
2. Một phần tử `0`, `K = 0`: đáp án đúng là `0`, bản sửa sai trả về `1` vì tự ghép với chính nó. Không thể có ca hợp lệ ngắn hơn do `n ≥ 1`.
3. Không. Bạn mới có tính tối giản đối với tập phép giảm đã thử. Muốn kết luận nhỏ nhất cần một chứng minh loại trừ mọi ca nhỏ hơn, hoặc tìm kiếm đầy đủ một không gian hữu hạn đã xác định rõ.

## 14. Checklist trước khi kết thúc một lần sửa WA

- [ ] Ca gốc được lưu và tái hiện ổn định.
- [ ] Đầu vào gốc lẫn đầu vào thu nhỏ đều hợp lệ.
- [ ] Đáp án đúng được xác nhận bằng vét cạn, kiểm tra tay hoặc bộ kiểm tra đáng tin.
- [ ] Mọi phép thu nhỏ được nhận đều giữ lỗi đang điều tra.
- [ ] Phân biệt rõ “không giảm thêm bằng phép đã thử” với “nhỏ nhất”.
- [ ] Nguyên nhân được mô tả bằng thông tin hoặc bất biến bị vi phạm.
- [ ] Bản sửa xử lý nguyên nhân chung, không nhận dạng riêng ca sai.
- [ ] Ca tối giản trở thành kiểm thử hồi quy.
- [ ] Đã kiểm thử lại ca ngẫu nhiên, ca biên và giới hạn tài nguyên.

**Điểm cần nhớ:** Phản ví dụ tốt không chỉ làm chương trình sai. Nó loại bỏ đủ nhiễu để bạn chỉ ra được giả định nào sai, rồi chứng minh bản sửa đã thay thế giả định đó bằng điều đúng.
