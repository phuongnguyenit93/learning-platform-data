# Phân biệt kiểm chứng thực nghiệm với chứng minh tổng quát

Một chương trình vượt qua hàng nghìn ca kiểm thử vẫn có thể sai ở một đầu vào hợp lệ chưa được thử. Một chứng minh thuật toán đúng cũng không tự bảo đảm bản mã đã gõ không bị lệch chỉ số, tràn số hoặc đọc sai đầu vào.

Trong lập trình thi đấu, kiểm chứng thực nghiệm và chứng minh tổng quát có vai trò bổ sung cho nhau. Kiểm thử tìm bằng chứng cụ thể về hành vi của chương trình. Chứng minh giải thích vì sao kết quả phải đúng trên toàn bộ miền đầu vào đã phát biểu. Biết rõ giới hạn của từng cách giúp bạn sửa lỗi có cơ sở và đánh giá đúng ý nghĩa của kết quả từ hệ thống chấm.

Sau bài học, bạn cần có khả năng:

- Phân biệt một tập ví dụ đúng với một lập luận bao phủ mọi đầu vào hợp lệ.
- Dùng phản ví dụ để bác bỏ một thuật toán hoặc một giả thiết trong chứng minh.
- Thiết kế kiểm thử biên, đối chiếu với vét cạn và kiểm tra quan hệ giữa các đầu vào.
- Giải thích khi nào duyệt hết một miền hữu hạn có thể là chứng minh bằng xét hết trường hợp.
- Kết hợp chứng minh, kiểm thử và phân tích tài nguyên thành một quy trình nộp bài.

## 1. Khác biệt nằm ở phạm vi của khẳng định

Gọi `D` là tập mọi đầu vào hợp lệ. Giả sử với đầu vào `x`, đặc tả yêu cầu kết quả `F(x)` và chương trình trả về `A(x)`.

Khẳng định tính đúng tổng quát là:

```text
Với mọi x thuộc D: A(x) = F(x).
```

Khi kiểm thử một tập `T` nằm trong `D`, ta mới quan sát được:

```text
Với mọi x đã kiểm tra trong T: A(x) = F(x).
```

Nếu `T` chỉ là một phần của `D`, khẳng định thứ hai chưa suy ra khẳng định thứ nhất. Số lượng ca thử lớn không tự lấp được khoảng cách logic này.

Ngược lại, để bác bỏ tính đúng tổng quát, chỉ cần tìm:

```text
Một x thuộc D sao cho A(x) khác F(x).
```

Đó là lý do một phản ví dụ nhỏ có thể quyết định hơn hàng triệu lần chạy thành công.

### Ví dụ về phạm vi

Đề cho `1 ≤ n ≤ 200000`, nhưng bộ sinh kiểm thử chỉ tạo `n ≤ 8`. Dù thử hết mọi dãy trong phạm vi nhỏ với một số giá trị đã chọn, vẫn chưa kiểm tra các lỗi chỉ xuất hiện khi:

- `n` lớn hơn kích thước mảng đã cấp phát;
- tổng vượt giới hạn số nguyên 32 bit;
- đệ quy quá sâu;
- thuật toán có độ phức tạp quá lớn;
- một nhánh đặc biệt chỉ chạy ở kích thước lớn.

Các thử nghiệm nhỏ rất có ích, nhưng kết luận phải gắn với miền thực sự được kiểm tra.

## 2. Chứng minh tổng quát cần những gì?

Một chứng minh tính đúng thường gồm:

1. **Đặc tả:** xác định đầu vào hợp lệ và điều kiện kết quả phải thỏa.
2. **Mô hình hoặc bất biến:** nêu ý nghĩa các trạng thái, biến hoặc tập ứng viên.
3. **Lập luận bao phủ:** quy nạp, phân tích trường hợp, phản chứng, trao đổi hoặc một kỹ thuật phù hợp khác.
4. **Điều kiện dừng:** chỉ ra thuật toán kết thúc trên mọi đầu vào hợp lệ.
5. **Sự tương ứng với cài đặt:** kiểm tra mã thực sự thực hiện thuật toán đã chứng minh, trong miền kiểu số cho phép.

Một lập luận dùng từ “hiển nhiên” ở đúng phần khó nhất chưa được hoàn thiện chỉ vì chương trình vượt qua nhiều ca kiểm thử. Cũng không thể dùng chính kết quả của chương trình đang cần kiểm tra làm căn cứ duy nhất cho đáp án mong đợi.

Chứng minh luôn gắn với giả thiết. Nếu chứng minh dùng trọng số không âm nhưng đề có trọng số âm, kết luận không áp dụng được. Nếu chứng minh giả sử phép cộng số nguyên chính xác nhưng mã bị tràn kiểu số, chứng minh về mô hình toán học chưa bảo đảm hành vi của mã đó.

## 3. Ví dụ xuyên suốt: tổng đoạn con lớn nhất

### 3.1. Đặc tả

Cho dãy `a₁, a₂, …, aₙ`, với:

- `1 ≤ n ≤ 200000`;
- `|aᵢ| ≤ 10⁹`.

Tìm tổng lớn nhất của một **đoạn con liên tiếp không rỗng**. Một đoạn được xác định bởi `1 ≤ l ≤ r ≤ n`, có tổng:

```text
S(l, r) = aₗ + aₗ₊₁ + ... + aᵣ
```

Không được chọn đoạn rỗng. Đây là một phần của đặc tả, không phải chi tiết triển khai.

### 3.2. Một thuật toán sai nhưng dễ vượt qua ví dụ thông thường

```text
current = 0
best = 0
for mỗi x trong dãy:
    current = max(0, current + x)
    best = max(best, current)
return best
```

Thuật toán này có thể cho đúng trên các ví dụ có đoạn tổng dương. Nhưng với dãy `[-5, -2, -7]`, nó trả `0`, trong khi đáp án đúng là `-2`, ứng với đoạn chỉ có phần tử thứ hai.

Phản ví dụ nhỏ hơn là dãy `[-1]`: chỉ có một đoạn không rỗng, nên đáp án phải là `-1`.

Lỗi bắt nguồn từ mô hình: thuật toán trên cho phép chọn đoạn rỗng có tổng `0`. Nếu đề cho phép đoạn rỗng thì cách diễn giải khác có thể hợp lệ; với đặc tả hiện tại, nó sai.

Nếu bộ sinh chỉ tạo số dương, thử thêm hàng triệu dãy cũng không phát hiện lỗi này. Vấn đề không nằm ở số lượng ca mà ở phần miền đầu vào đã bị bỏ qua.

### 3.3. Thuật toán đúng

Gọi:

- `E(i)` là tổng lớn nhất của một đoạn không rỗng kết thúc **đúng tại vị trí `i`**.
- `B(i)` là tổng lớn nhất của một đoạn không rỗng nằm trong tiền tố `1..i`.

Cơ sở:

```text
E(1) = a₁
B(1) = a₁
```

Với `i ≥ 2`:

```text
E(i) = max(aᵢ, E(i - 1) + aᵢ)
B(i) = max(B(i - 1), E(i))
```

Cài đặt hàm C++17:

```cpp
long long maximum_subarray(const vector<long long>& a) {
    // Tien dieu kien: a khong rong.
    long long ending = a[0];
    long long best = a[0];

    for (int i = 1; i < static_cast<int>(a.size()); ++i) {
        ending = max(a[i], ending + a[i]);
        best = max(best, ending);
    }
    return best;
}
```

### 3.4. Chứng minh tổng quát

**Cơ sở.** Trong tiền tố chỉ có phần tử đầu, đoạn không rỗng duy nhất là `[1, 1]`. Vì vậy cả `E(1)` và `B(1)` đều bằng `a₁`.

**Công thức cho `E(i)`.** Mọi đoạn không rỗng kết thúc ở `i` thuộc đúng một trong hai dạng:

1. Đoạn chỉ có phần tử `aᵢ`, tổng bằng `aᵢ`.
2. Đoạn có ít nhất hai phần tử. Bỏ phần tử cuối, ta được một đoạn không rỗng kết thúc ở `i - 1`. Tổng của phần đó không vượt `E(i - 1)`, nên tổng ban đầu không vượt `E(i - 1) + aᵢ`.

Hai ứng viên đều đạt được: chọn riêng `aᵢ`, hoặc nối `aᵢ` vào một đoạn đạt `E(i - 1)`. Vì thế công thức cho `E(i)` đúng.

**Công thức cho `B(i)`.** Một đoạn tốt nhất trong `1..i` hoặc kết thúc trước `i`, hoặc kết thúc đúng ở `i`. Giá trị tốt nhất của hai nhóm lần lượt là `B(i - 1)` và `E(i)`, nên lấy giá trị lớn hơn là đúng.

**Quy nạp theo tiền tố.** Giả sử trước khi xử lý phần tử `i`, hai biến đang bằng `E(i - 1)` và `B(i - 1)`. Hai phép cập nhật áp dụng đúng các công thức đã chứng minh, nên sau bước đó chúng bằng `E(i)` và `B(i)`. Kết hợp cơ sở, sau phần tử cuối, `best = B(n)` là đáp án.

Vòng lặp tăng chỉ số từ `1` đến `n - 1`, nên dừng sau hữu hạn bước. Như vậy thuật toán đúng với mọi dãy thỏa đặc tả, bao gồm dãy toàn âm; không cần liệt kê riêng mọi tổ hợp giá trị.

### 3.5. Giới hạn cài đặt

Mọi tổng đoạn có trị tuyệt đối không vượt `n · 10⁹ ≤ 2 · 10¹⁴`, nên `long long` có dấu đủ chứa, còn `int` 32 bit có thể không đủ.

Thuật toán dùng `O(n)` thời gian và `O(1)` bộ nhớ phụ trợ ngoài dãy đầu vào. Nếu lưu toàn bộ dãy trong `vector`, tổng bộ nhớ còn bao gồm `O(n)` cho dãy đó.

Hàm giả sử dãy không rỗng, đúng với `n ≥ 1` của đề. Một bài khác cho phép `n = 0` sẽ cần quy định rõ kết quả hoặc báo không tồn tại đoạn trước khi gọi hàm.

## 4. Kiểm thử vẫn cần thiết sau khi có chứng minh

Chứng minh trên giải thích công thức. Kiểm thử mã còn giúp tìm các lỗi như:

- Gõ `min` thay cho `max`.
- Khởi tạo `best = 0` thay vì phần tử đầu.
- Bắt đầu vòng lặp từ sai chỉ số.
- Dùng kiểu số quá nhỏ.
- In sai định dạng hoặc không đặt lại biến giữa nhiều bộ test.
- Viết một bản tối ưu khác với thuật toán đã chứng minh.

Mỗi lỗi làm đứt một liên hệ giữa đặc tả, thuật toán và cài đặt. Khi có ca thất bại, cần xác định liên hệ nào sai thay vì kết luận rằng bản thân quy nạp hoặc công thức chắc chắn sai.

Kiểm thử cũng có thể làm lộ một chỗ chứng minh chưa đầy đủ. Dãy toàn âm buộc ta đọc lại ý nghĩa “đoạn không rỗng” và xem cơ sở đã mô tả đúng yêu cầu chưa.

## 5. Các loại kiểm chứng thực nghiệm và điều chúng cho biết

| Cách kiểm tra | Mục đích chính | Giới hạn của kết luận |
|---|---|---|
| Ví dụ đề bài | Kiểm tra cách hiểu và định dạng cơ bản | Chỉ bao phủ vài đầu vào |
| Ca biên có chủ đích | Tấn công cơ sở, dấu bằng, số âm, giới hạn | Có thể bỏ sót những tổ hợp biên khác |
| Vét cạn miền nhỏ | Duyệt mọi đầu vào trong miền nhỏ đã định nghĩa | Không tự mở rộng sang kích thước hoặc giá trị lớn hơn |
| Đối chiếu với lời giải tham chiếu | Phát hiện bất đồng giữa hai cách tính | Lời giải tham chiếu và cách so sánh cũng có thể sai |
| Kiểm thử ngẫu nhiên | Khám phá nhiều tổ hợp tự động | Khả năng phát hiện phụ thuộc bộ sinh và phân phối |
| Kiểm tra quan hệ giữa các đầu vào | Phát hiện vi phạm tính chất phải bảo toàn | Thỏa các quan hệ chưa chắc cho đúng đáp án |
| Kiểm tra hiệu năng | Đánh giá thời gian, bộ nhớ và độ ổn định | Một vài lần chạy không thay thế phân tích độ phức tạp |

Các cách kiểm tra này trả lời những câu hỏi khác nhau. Một bản mã chạy nhanh trên dữ liệu lớn nhưng không được đối chiếu đáp án mới chỉ có bằng chứng về hành vi tài nguyên trên dữ liệu đó.

## 6. Đối chiếu với một lời giải chậm, dễ kiểm tra

### 6.1. Lời giải tham chiếu cho dãy ngắn

Với bài tổng đoạn con, có thể duyệt mọi cặp đầu mút. Khi cố định đầu trái, tăng dần đầu phải và cộng thêm phần tử mới:

```cpp
long long brute_force(const vector<long long>& a) {
    long long best = a[0];
    int n = static_cast<int>(a.size());

    for (int left = 0; left < n; ++left) {
        long long sum = 0;
        for (int right = left; right < n; ++right) {
            sum += a[right];
            best = max(best, sum);
        }
    }
    return best;
}
```

Mỗi đoạn không rỗng tương ứng đúng một cặp `left ≤ right`, và hai vòng lặp duyệt mọi cặp đó. Tổng được cập nhật đúng cho đoạn hiện tại. Vì vậy hàm lấy cực đại của toàn bộ các đoạn hợp lệ.

Thời gian là `O(n²)`, phù hợp để làm đối chứng khi `n` nhỏ, nhưng không phù hợp với `n = 200000`.

Lời giải tham chiếu nên có cấu trúc đơn giản và khác với thuật toán cần kiểm tra. Nếu sao chép cùng công thức và cùng lỗi khởi tạo sang cả hai bản, chúng có thể đồng ý trên mọi lần chạy mà vẫn cùng sai.

### 6.2. Chương trình kiểm thử mẫu

Đoạn mã dưới đây gồm cả hai hàm, duyệt hết các dãy độ dài từ `1` đến `8` trên tập giá trị `{-1, 0, 1}`, rồi đối chiếu thêm các dãy ngẫu nhiên ngắn.

```cpp
#include <algorithm>
#include <iostream>
#include <random>
#include <vector>
using namespace std;

long long maximum_subarray(const vector<long long>& a) {
    long long ending = a[0];
    long long best = a[0];
    for (int i = 1; i < static_cast<int>(a.size()); ++i) {
        ending = max(a[i], ending + a[i]);
        best = max(best, ending);
    }
    return best;
}

long long brute_force(const vector<long long>& a) {
    long long best = a[0];
    int n = static_cast<int>(a.size());
    for (int left = 0; left < n; ++left) {
        long long sum = 0;
        for (int right = left; right < n; ++right) {
            sum += a[right];
            best = max(best, sum);
        }
    }
    return best;
}

bool check(const vector<long long>& a) {
    long long expected = brute_force(a);
    long long actual = maximum_subarray(a);
    if (actual == expected) return true;

    cerr << "Mismatch\n";
    cerr << a.size() << '\n';
    for (long long x : a) cerr << x << ' ';
    cerr << "\nExpected: " << expected;
    cerr << "\nActual: " << actual << '\n';
    return false;
}

bool enumerate_arrays(int pos, vector<long long>& a, int& checked) {
    if (pos == static_cast<int>(a.size())) {
        ++checked;
        return check(a);
    }
    for (int x = -1; x <= 1; ++x) {
        a[pos] = x;
        if (!enumerate_arrays(pos + 1, a, checked)) return false;
    }
    return true;
}

int main() {
    int checked = 0;
    for (int n = 1; n <= 8; ++n) {
        vector<long long> a(n);
        if (!enumerate_arrays(0, a, checked)) return 1;
    }

    const unsigned int seed = 20261215u;
    mt19937 rng(seed);
    uniform_int_distribution<int> length_dist(1, 8);
    uniform_int_distribution<int> value_dist(-5, 5);

    for (int test = 1; test <= 10000; ++test) {
        int n = length_dist(rng);
        vector<long long> a(n);
        for (long long& x : a) x = value_dist(rng);
        if (!check(a)) {
            cerr << "Seed: " << seed << '\n';
            cerr << "Random test: " << test << '\n';
            return 1;
        }
    }

    cout << "Passed " << checked
         << " exhaustive cases and 10000 random cases\n";
}
```

Số dãy ở phần duyệt hết là:

```text
3¹ + 3² + ... + 3⁸ = 9840
```

Nếu chương trình chạy đến thông báo cuối, kết luận trực tiếp là hai cách tính đồng ý trên các ca đã chạy. Kết hợp với tính đúng của lời giải tham chiếu, đó là xác nhận kết quả trên miền đã duyệt và các mẫu ngẫu nhiên, chưa phải xác nhận toàn bộ miền đề bài.

Hạt giống giúp tái tạo phép thử trong cùng môi trường. Vẫn nên in và lưu chính đầu vào thất bại: cách ánh xạ của bộ phân phối ngẫu nhiên có thể khác giữa các môi trường thư viện, và thay đổi số lần gọi bộ sinh cũng làm chuỗi ca thử thay đổi.

Không dùng lời giải `O(n²)` để đối chiếu trên kích thước cực đại. Với các ca lớn, có thể dùng dữ liệu có đáp án đã biết từ cấu trúc, hoặc kiểm tra một số tính chất độc lập.

## 7. Tạo ca kiểm thử từ các điểm trong chứng minh

Với bài tổng đoạn con lớn nhất, mỗi phần của lập luận gợi ý một nhóm ca:

| Điều cần kiểm tra | Dữ liệu | Đáp án |
|---|---|---:|
| Cơ sở một phần tử âm | `[-1]` | -1 |
| Cơ sở một phần tử bằng không | `[0]` | 0 |
| Cơ sở một phần tử dương | `[7]` | 7 |
| Không được chọn đoạn rỗng | `[-5, -2, -7]` | -2 |
| Bắt đầu lại ở vị trí hiện tại | `[-10, 4, 3]` | 7 |
| Mở rộng đoạn trước | `[3, 2, -1, 4]` | 8 |
| Đoạn tốt nhất kết thúc trước phần tử cuối | `[5, -100]` | 5 |
| Đoạn tốt nhất không phải cả dãy | `[-8, 4, 5, -20]` | 9 |
| Tràn số nguyên 32 bit | `[10⁹, 10⁹, 10⁹]` | 3000000000 |

Để kiểm tra tài nguyên và kiểu số ở giới hạn, có thể dùng dãy dài `200000` phần tử đều bằng `10⁹`; đáp án là `200000000000000`. Không cần lời giải vét cạn để biết đáp án của ca có cấu trúc này.

Các nhóm trên giúp phát hiện những lỗi khác nhau. Chúng không tạo thành một chứng minh cho mọi dãy, nhưng có lý do rõ ràng hơn việc chọn vài đầu vào tùy ý.

## 8. Kiểm tra quan hệ khi khó biết đáp án trực tiếp

Đôi khi khó tính đáp án của một ca lớn, nhưng biết một phép biến đổi đầu vào phải làm đáp án thay đổi như thế nào. Đây là cách kiểm tra quan hệ giữa các ca, thường gọi là kiểm thử biến hình.

Với `M(a)` là tổng đoạn con lớn nhất không rỗng:

### Đảo ngược dãy

```text
M(reverse(a)) = M(a)
```

Mỗi đoạn trong dãy ban đầu tương ứng một đoạn trong dãy đảo, có cùng các phần tử theo thứ tự đảo và cùng tổng. Quan hệ là hai chiều nên cực đại không đổi.

### Nhân mọi phần tử với số dương

Với số nguyên `k > 0`, nếu dữ liệu và các phép tính vẫn nằm trong giới hạn:

```text
M(k · a) = k · M(a)
```

Tổng của mỗi đoạn được nhân với cùng số dương, nên thứ tự so sánh được giữ nguyên. Điều kiện `k > 0` là cần thiết; nhân với số âm không giữ thứ tự cực đại.

### Nối thêm phần tử

Nếu dãy mới được tạo bằng cách nối thêm phần tử vào cuối dãy không rỗng `a`, thì:

```text
M(dãy mới) ≥ M(a)
```

Mọi đoạn của dãy cũ vẫn tồn tại trong dãy mới. Đây là một quan hệ bất đẳng thức, không cho biết chính xác đáp án mới.

### Một quan hệ tưởng đúng nhưng sai

Không thể nói rằng cộng `c` vào mọi phần tử sẽ làm đáp án tăng đúng `c · n`. Đoạn tối ưu không nhất thiết có độ dài `n`, và đoạn tối ưu cũng có thể đổi sau phép biến đổi.

Chẳng hạn `a = [3, -4, 3]` có đáp án `3`. Cộng `2` vào mỗi phần tử được `[5, -2, 5]`, có đáp án `8`, khác `3 + 2 · 3 = 9`.

Các quan hệ dùng để kiểm thử cũng cần được chứng minh từ đặc tả. Hơn nữa, một hàm sai có thể tình cờ thỏa nhiều quan hệ. Ví dụ, hàm luôn trả `0` thỏa cả quan hệ đảo ngược và nhân với số dương, nhưng sai với hầu hết đầu vào. Do đó cách kiểm tra này bổ sung cho đối chiếu đáp án và chứng minh, không thay thế chúng.

## 9. Khi nào duyệt hết là một chứng minh?

Không nên phát biểu tuyệt đối rằng “kiểm tra từng trường hợp không bao giờ là chứng minh”. Nếu miền cần chứng minh là một tập hữu hạn và thực sự xét hết mọi phần tử của miền đó, đây có thể là chứng minh bằng vét cạn.

Ví dụ, nếu đề riêng biệt chỉ cho dãy có độ dài từ `1` đến `8` và phần tử thuộc `{-1, 0, 1}`, thì `9840` dãy ở trên chính là toàn bộ miền đầu vào của đề nhỏ đó.

Để kết luận cho một phép kiểm chứng bằng máy như vậy, vẫn cần bảo đảm:

- Bộ liệt kê bao phủ toàn bộ miền đã phát biểu.
- Đáp án tham chiếu hoặc điều kiện kiểm tra là đúng.
- Phép so sánh áp dụng đúng yêu cầu của bài toán.
- Quá trình thực thi thực sự hoàn tất, không bỏ qua ca hoặc dừng sớm mà bị hiểu nhầm là thành công.

Nếu chỉ kiểm tra đến kích thước `8` trong khi đề cho đến `200000`, đó là chứng minh hoặc xác nhận cho miền con, không tự chuyển thành chứng minh cho toàn miền.

Dù miền đầu vào của một chương trình có giới hạn thường là hữu hạn, số đầu vào vẫn có thể quá lớn để duyệt hết. Chứng minh cấu trúc cho phép bao phủ chúng bằng một lập luận ngắn, thay vì phải thực thi từng đầu vào.

Các phương pháp kiểm chứng hình thức bằng máy cũng cần được phân biệt với kiểm thử lấy mẫu. Chúng có thể chứng minh một tính chất trong một mô hình hoặc trong một giới hạn đã xác định. Muốn hiểu kết luận, phải đọc đúng thuộc tính, giả thiết và phạm vi được kiểm chứng; từ “đã dùng công cụ” tự nó không xác định phạm vi đó.

## 10. Vì sao nhiều ca ngẫu nhiên chưa tạo ra bảo đảm chung?

Khả năng phát hiện lỗi phụ thuộc vào bộ sinh. Nếu lỗi chỉ xuất hiện trên dãy toàn âm, bộ sinh chỉ dùng số dương có xác suất phát hiện bằng `0`, bất kể chạy bao nhiêu lần.

Nếu mỗi phép thử độc lập có xác suất `p` rơi vào tập đầu vào gây lỗi, thì xác suất không phát hiện sau `k` phép thử là:

```text
(1 - p)^k
```

Công thức này cần giả thiết độc lập và một mô hình xác suất phù hợp. Trong thực tế, `p` thường chưa biết vì chưa biết tập gây lỗi. Không thể nhìn thấy nhiều lần chạy thành công rồi tự kết luận một mức xác suất đúng cho mọi đầu vào.

Ngoài ra, “đều ngẫu nhiên” không chỉ có một nghĩa. Chọn đều kích thước, rồi chọn đều từng giá trị không tạo cùng phân phối với chọn đều trên một tập các đầu vào có kích thước khác nhau. Nhiều lỗi quan trọng nằm ở các cấu trúc hiếm: mọi phần tử bằng nhau, tổng vừa vượt giới hạn kiểu số, hoặc một trường hợp dấu bằng rất cụ thể.

Vì vậy, hãy kết hợp ngẫu nhiên với các nhóm dữ liệu có chủ đích. Mục tiêu thực tế là tìm phản ví dụ hiệu quả, không biến số lượng ca đã chạy thành một chứng minh không có căn cứ.

## 11. Đọc kết quả của hệ thống chấm đúng mức

**Accepted** cho biết bài nộp đã đáp ứng những kiểm tra mà hệ thống chấm áp dụng. Đó là bằng chứng thực nghiệm quan trọng đối với bài nộp và bộ kiểm tra đó, nhưng không tự cung cấp một chứng minh toán học mà người đọc có thể kiểm tra cho toàn miền đầu vào.

**Wrong Answer** cho biết có sự không phù hợp với yêu cầu trên ít nhất một phần kiểm tra, nhưng chưa nói nguyên nhân là công thức, kiểu số, khởi tạo hay định dạng. Cần tìm lại một ca cụ thể và đọc cả đặc tả lẫn mã.

**Time Limit Exceeded** hoặc **Memory Limit Exceeded** cho biết bản cài đặt không đáp ứng giới hạn tài nguyên trong quá trình chấm. Một chứng minh kết quả đúng không giải quyết riêng các giới hạn này. Cần phân tích số phép toán, số trạng thái, kích thước dữ liệu và cấu trúc cài đặt.

Khi chỉ biết kết quả chấm mà không biết ca thất bại, hãy dùng các giả thiết trong chứng minh để thiết kế ca tấn công: dữ liệu cực trị, dấu bằng, trạng thái không thể đạt và những nhánh chưa từng được thử.

## 12. Quy trình kết hợp để hoàn thiện một lời giải

1. **Chốt đặc tả.** Viết rõ miền đầu vào, quyền chọn tập hoặc đoạn rỗng, điều kiện tối ưu và định dạng kết quả.
2. **Đề xuất thuật toán.** Xác định ý nghĩa trạng thái, lựa chọn và công thức chuyển.
3. **Viết chứng minh.** Kiểm tra cơ sở, các trường hợp, bước suy luận và điều kiện dừng.
4. **Phân tích tài nguyên.** Đối chiếu thời gian, bộ nhớ và kiểu số với giới hạn đề bài.
5. **Tạo lời giải tham chiếu cho miền nhỏ.** Ưu tiên một cách đơn giản, có thể kiểm tra độc lập.
6. **Chạy ca có chủ đích, duyệt hết miền nhỏ và ngẫu nhiên.** Luôn in đầu vào khi có bất đồng.
7. **Thu nhỏ phản ví dụ.** Thử bỏ phần tử hoặc giảm độ lớn giá trị nhưng giữ nguyên lỗi và điều kiện hợp lệ.
8. **Sửa đúng nguyên nhân.** Nếu đặc tả hoặc trạng thái bị hiểu sai, sửa lại cả lập luận; nếu mã lệch thuật toán, sửa mã và giữ ca lỗi làm kiểm thử hồi quy.
9. **Kiểm tra bản cuối.** Xem lại định dạng, nhiều bộ test nếu đề có, và sự tương ứng giữa mã được nộp với mã đã kiểm tra.

Một phản ví dụ thu nhỏ như `[-1]` thường giúp hiểu lỗi tốt hơn một dãy ngẫu nhiên dài hàng trăm phần tử. Tuy nhiên, việc thu nhỏ phải giữ đầu vào hợp lệ: không được biến bài toán yêu cầu dãy không rỗng thành dãy rỗng rồi coi đó là phản ví dụ.

## 13. Bài tập tự luyện

### Bài 1 — Kết luận nào được phép?

Bạn kiểm tra `100000` dãy, tất cả phần tử đều thuộc `1..10`, và thuật toán tổng đoạn con trả cùng kết quả với vét cạn. Có thể kết luận thuật toán xử lý đúng dãy toàn âm không? Hãy nêu một thuật toán sai mà bộ sinh này không phân biệt được với thuật toán đúng.

### Bài 2 — Miền được duyệt hết

Bạn đã duyệt mọi dãy độ dài `1..8` trên tập `{-1, 0, 1}`. Hãy viết chính xác miền mà kết quả này bao phủ. Nêu hai loại lỗi vẫn có thể xuất hiện với giới hạn `n ≤ 200000`, `|aᵢ| ≤ 10⁹`.

### Bài 3 — Tìm phản ví dụ cho quan hệ kiểm thử

Một bạn cho rằng nếu nhân mọi phần tử của dãy với `-1`, tổng đoạn con lớn nhất cũng chỉ đổi dấu. Tìm phản ví dụ ngắn và giải thích vì sao lập luận “mọi tổng đều đổi dấu” chưa đủ.

### Bài 4 — Đánh giá lời giải tham chiếu

Hai chương trình đều khởi tạo `best = 0` cho bài tổng đoạn con không rỗng. Một chương trình dùng hai vòng lặp vét cạn, chương trình kia dùng một vòng lặp. Chúng đồng ý trên mọi dữ liệu đã thử. Tại sao chưa thể dùng sự đồng ý đó để bảo đảm đáp án đúng?

### Bài 5 — Chứng minh và đo thời gian

Một thuật toán `O(n²)` chạy nhanh khi thử với `n = 100`. Đề cho `n = 200000`. Nhận xét “đã chạy thử và thấy nhanh” thiếu điều gì? Khi đổi sang thuật toán `O(n)`, vì sao vẫn cần kiểm thử bản mã mới dù đã có chứng minh công thức?

## 14. Gợi ý tự đối chiếu

**Bài 1.** Không thể kết luận cho dãy toàn âm. Thuật toán cho phép đoạn rỗng, khởi tạo `current = best = 0`, vẫn đúng với dãy toàn dương nhưng trả `0` cho `[-1]`, thay vì `-1`.

**Bài 2.** Miền được duyệt là mọi dãy không rỗng có độ dài không quá `8` và mỗi phần tử chỉ nhận một trong ba giá trị đã nêu. Lỗi tràn số ở tổng lớn, lỗi cấp phát khi `n` lớn hoặc thời gian tăng quá nhanh đều có thể chưa xuất hiện trong miền này.

**Bài 3.** Dãy `[1, -2]` có tổng đoạn lớn nhất là `1`. Đổi dấu được `[-1, 2]`, có đáp án `2`, không phải `-1`. Phép nhân với số âm đảo thứ tự so sánh: cực đại của các số đã đổi dấu liên quan đến cực tiểu trước đó, không phải chỉ đổi dấu cực đại.

**Bài 4.** Hai chương trình có thể cùng sai vì chia sẻ lỗi mô hình. Với `[-1]`, cả hai trả `0` nếu luôn giữ đáp án không âm. Lời giải tham chiếu cần được lập luận đúng theo cùng đặc tả; độ chậm hoặc số vòng lặp không tự làm nó đáng tin.

**Bài 5.** Cần phân tích tăng trưởng số phép toán và đối chiếu giới hạn lớn nhất, thay vì suy rộng từ một phép đo nhỏ. Bản `O(n)` vẫn có thể sai khởi tạo, lệch chỉ số, tràn số hoặc xử lý đầu vào sai. Chứng minh thuật toán và kiểm thử cài đặt giải quyết các lớp vấn đề có liên quan nhưng không trùng nhau.

## 15. Tự kiểm tra cách phát biểu kết quả

Khi báo cáo một lời giải, hãy dùng câu khớp với bằng chứng đang có:

- “Đã kiểm tra với các ví dụ và các ca biên sau” nếu mới thực hiện những lần chạy đó.
- “Đã đối chiếu toàn bộ miền nhỏ này với vét cạn” nếu thực sự liệt kê đủ miền đó.
- “Thuật toán đúng vì bất biến sau được duy trì…” khi có lập luận bao phủ toàn miền đặc tả.
- “Bản cài đặt dùng kiểu số đủ rộng và có độ phức tạp phù hợp…” khi đã đối chiếu các giới hạn liên quan.

Một lời giải vững có cả lập luận tổng quát lẫn kiểm tra thực tế có mục đích. Chứng minh cho biết vì sao phương pháp đúng; kiểm thử giúp phát hiện nơi đặc tả, lập luận và chương trình chưa khớp nhau.