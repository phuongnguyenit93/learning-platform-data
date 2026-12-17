# Chứng minh bằng quy nạp và phân tích các trường hợp

Trong lập trình thi đấu, một lời giải phải đúng với mọi đầu vào hợp lệ trong giới hạn đề bài. Chạy thử giúp tìm phản ví dụ; chứng minh giải thích vì sao không tồn tại phản ví dụ trong miền đầu vào đã xác định.

Hai kỹ thuật thường đi cùng nhau là **quy nạp** và **phân tích các trường hợp**. Quy nạp cho phép suy ra tính đúng trên bài toán lớn từ những bài toán nhỏ hơn. Phân tích trường hợp cho phép tách một khẳng định thành các nhánh bao phủ mọi khả năng. Chúng xuất hiện trong đệ quy, quy hoạch động, vòng lặp và cả những câu lệnh `if` tưởng như đơn giản.

Sau bài học, bạn cần có khả năng:

- Viết mệnh đề quy nạp chính xác, kèm biến quy nạp và miền giá trị.
- Chọn quy nạp thông thường hoặc quy nạp mạnh theo quan hệ phụ thuộc của thuật toán.
- Chia trường hợp đầy đủ, xử lý cả dấu bằng và các đầu vào biên.
- Chứng minh một công thức tìm giá trị tối ưu bằng hai chiều lập luận.
- Đối chiếu chứng minh với mã nguồn, điều kiện dừng, kiểu số và độ phức tạp.

## 1. Xác định điều phải chứng minh

Trước khi viết “ta chứng minh bằng quy nạp”, hãy làm rõ ba phần:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tiền điều kiện | Đầu vào nào được phép? Có số âm, mảng rỗng hoặc giá trị trùng nhau không? |
| Hậu điều kiện | Chương trình phải trả về giá trị nào? Một nghiệm bất kỳ, giá trị tối ưu hay số lượng nghiệm? |
| Thước đo tiến triển | Đại lượng nguyên không âm nào giảm khi đệ quy hoặc tăng đến cận khi lặp? |

Ví dụ, yêu cầu “chọn các phần tử không kề nhau sao cho tổng lớn nhất” còn thiếu một điều quan trọng: **có được chọn tập rỗng không?** Nếu có, mảng `[-4, -2]` có đáp án `0`. Nếu buộc chọn ít nhất một phần tử, đáp án là `-2`. Một chứng minh dùng cơ sở `F(0) = 0` và luôn cho phép bỏ hết phần tử phải phù hợp với phiên bản cho chọn tập rỗng.

Ngoài ra, cần phân biệt:

- **Đúng đắn bộ phận:** nếu thuật toán kết thúc thì kết quả thỏa yêu cầu.
- **Dừng:** thuật toán kết thúc với mọi đầu vào hợp lệ.
- **Đúng đắn toàn phần:** thuật toán vừa dừng vừa trả kết quả đúng.

Trong bài thi, thuật toán còn phải chạy trong giới hạn thời gian và bộ nhớ. Đúng về toán học không tự bảo đảm không tràn số, không vượt chỉ số hoặc không hết bộ nhớ khi triển khai.

## 2. Quy nạp thông thường

Giả sử cần chứng minh mệnh đề `P(k)` đúng với mọi số nguyên `k ≥ k₀`.

1. **Cơ sở:** chứng minh `P(k₀)`.
2. **Giả thiết quy nạp:** với một `k > k₀` bất kỳ, giả sử `P(k - 1)` đúng.
3. **Bước quy nạp:** từ giả thiết đó và định nghĩa bài toán, suy ra `P(k)`.
4. **Kết luận:** `P(k)` đúng với mọi `k ≥ k₀`.

Điểm cốt lõi là bước quy nạp phải đúng với **một chỉ số bất kỳ**, không chỉ với vài chỉ số cụ thể.

### Ví dụ: tổng của một tiền tố

Với dãy số nguyên `a₁, a₂, …, aₙ`, xét thuật toán:

```text
s = 0
for k = 1..n:
    s = s + a[k]
return s
```

Chọn mệnh đề:

> `P(k)`: sau khi xử lý đúng `k` phần tử đầu, `s = a₁ + … + aₖ`.

Ở `k = 0`, tổng của dãy rỗng được quy ước bằng `0`, đúng với khởi tạo `s = 0`.

Giả sử sau `k - 1` phần tử, `s = a₁ + … + aₖ₋₁`. Vòng lặp tiếp theo cộng đúng `aₖ`, nên giá trị mới là `a₁ + … + aₖ`. Vậy `P(k)` đúng.

Khi vòng lặp kết thúc, đã xử lý `n` phần tử, nên kết quả là tổng cả dãy. Vòng lặp thực hiện đúng `n` lần nên dừng.

Đây cũng là cách chứng minh một **bất biến vòng lặp**: mệnh đề đúng trước hoặc sau mỗi bước lặp nhờ quy nạp theo số bước đã thực hiện. Khi viết, phải nói rõ đang xét thời điểm trước hay sau bước lặp, để tránh lệch chỉ số.

Chứng minh trên dùng phép cộng số nguyên chính xác. Với C++, cần chọn kiểu chứa được mọi tổng trung gian mà thuật toán có thể tạo ra. Nếu dùng số thực, còn phải xét sai số theo yêu cầu đề bài.

## 3. Quy nạp mạnh và cách chọn biến quy nạp

Quy nạp mạnh dùng giả thiết rộng hơn:

> Khi chứng minh `P(k)`, được giả sử `P(j)` đúng với mọi chỉ số hợp lệ `j < k`.

Quy nạp thông thường và quy nạp mạnh có cùng sức mạnh về mặt logic. Trong thực hành, hãy chọn cách diễn đạt phù hợp với phụ thuộc của thuật toán:

| Thuật toán phụ thuộc vào | Cách trình bày thuận tiện |
|---|---|
| Trạng thái ngay trước đó | Quy nạp thông thường |
| Hai hoặc nhiều trạng thái nhỏ hơn | Quy nạp mạnh, hoặc một mệnh đề đồng thời về các trạng thái cần dùng |
| Lời gọi có kích thước `⌊n/2⌋` | Quy nạp mạnh theo `n` |
| Các cây con | Quy nạp theo số đỉnh hoặc cấu trúc cây |
| Các bước cập nhật của vòng lặp | Quy nạp theo số bước đã xử lý |

Không nhất thiết phải quy nạp theo biến có tên `n`. Cần một thứ tự sao cho mọi đối tượng mà bước hiện tại phụ thuộc vào đều đứng trước nó.

Ví dụ, đệ quy trên đoạn `[l, r]` thường dùng độ dài đoạn làm thước đo. Quy hoạch động trên lưới có thể dùng tổng chỉ số `i + j` nếu mỗi chuyển tiếp đi từ trái hoặc từ trên xuống.

Nếu một trạng thái phụ thuộc vào chính nó mà không có cơ chế giải riêng, giả thiết quy nạp không cho phép coi nó đã đúng. Viết “các trạng thái trước đã đúng” chỉ có ý nghĩa sau khi xác định thứ tự xử lý cụ thể.

## 4. Ví dụ đầy đủ: lũy thừa nhanh

### 4.1. Đặc tả

Cho các số nguyên:

- `0 ≤ a ≤ 10⁹`;
- `0 ≤ n ≤ 10¹⁸`;
- `2 ≤ m ≤ 10⁹ + 7`.

Tính phần dư chuẩn hóa trong `[0, m - 1]` của `aⁿ` khi chia cho `m`. Với `n = 0`, dùng quy ước tích rỗng `a⁰ = 1`, kể cả đầu vào `a = 0` trong bài toán này.

Dựa trên tính chẵn lẻ của `n`:

- Nếu `n = 2q`, thì `aⁿ = (aᑫ)²`.
- Nếu `n = 2q + 1`, thì `aⁿ = (aᑫ)² · a`.

### 4.2. Cài đặt C++17

```cpp
#include <iostream>
using namespace std;

// Dieu kien: 0 <= a < m, n >= 0, 2 <= m <= 1e9 + 7.
long long power_mod(long long a, long long n, long long m) {
    if (n == 0) return 1;

    long long half = power_mod(a, n / 2, m);
    long long result = half * half % m;

    if (n % 2 == 1) {
        result = result * a % m;
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long a, n, m;
    cin >> a >> n >> m;
    a %= m;
    cout << power_mod(a, n, m) << '\n';
}
```

### 4.3. Chứng minh bằng quy nạp mạnh

Với `a` và `m` bất kỳ thỏa tiền điều kiện của hàm, đặt:

> `P(n)`: hàm `power_mod(a, n, m)` trả về một số trong `[0, m - 1]` đồng dư với `aⁿ` theo modulo `m`.

**Cơ sở `n = 0`.** Hàm trả về `1`. Vì `m ≥ 2`, giá trị này thuộc `[0, m - 1]` và bằng phần dư của `a⁰ = 1`.

**Giả thiết quy nạp.** Với một `n > 0` bất kỳ, giả sử `P(j)` đúng cho mọi `0 ≤ j < n`.

Đặt `q = ⌊n/2⌋`. Vì `n > 0`, có `0 ≤ q < n`; do đó áp dụng được giả thiết quy nạp cho lời gọi con. Gọi kết quả của lời gọi đó là `half`; ta có `half ≡ aᑫ (mod m)`.

Xét hai trường hợp:

1. **`n` chẵn:** `n = 2q`. Hàm trả về `half² mod m`, đồng dư với `a²ᑫ = aⁿ`.
2. **`n` lẻ:** `n = 2q + 1`. Hàm trả về `(half² mod m) · a mod m`, đồng dư với `a²ᑫ⁺¹ = aⁿ`.

Mọi số nguyên không âm đều chẵn hoặc lẻ, nên hai trường hợp bao phủ mọi `n > 0`. Mỗi kết quả đều qua phép `% m` trên số không âm nên nằm trong `[0, m - 1]`. Vậy `P(n)` đúng.

Kết hợp cơ sở và bước quy nạp, hàm cho kết quả đúng với mọi số mũ hợp lệ.

### 4.4. Dừng, kiểu số và tài nguyên

Mỗi lời gọi với `n > 0` chuyển sang `⌊n/2⌋`, một số nguyên không âm nhỏ hơn `n`. Sau hữu hạn bước, số mũ về `0`, nên đệ quy dừng.

Có một lời gọi con ở mỗi mức và một số phép toán hằng số. Thời gian là `O(1 + log(n + 1))`; ngăn xếp đệ quy cũng là `O(1 + log(n + 1))`. Với `n ≤ 10¹⁸`, số khung gọi hàm nhỏ hơn `64`.

Các toán hạng của phép nhân đã được giảm về nhỏ hơn `m`. Tích lớn nhất không vượt `(m - 1)²`, nhỏ hơn `2⁶³ - 1` theo ràng buộc trên, nên `long long` có dấu đủ chứa. Nếu đề cho `m` gần giới hạn của `long long`, kết luận này không còn đúng; cần phép nhân modulo phù hợp với miền dữ liệu mới.

Một lỗi triển khai ảnh hưởng độ phức tạp là gọi lại lời gọi con hai lần:

```cpp
// Gia tri toan hoc co the dung, nhung lap lai cung mot cong viec.
long long result = power_mod(a, n / 2, m)
                 * power_mod(a, n / 2, m) % m;
```

Khi đó truy hồi thời gian có hai nhánh thay vì một: `T(n) = 2T(⌊n/2⌋) + O(1)`, dẫn đến `O(n)` theo giá trị số mũ. Chứng minh kết quả đúng cần được đọc cùng phân tích thời gian của đúng mã nguồn sẽ nộp.

## 5. Phân tích các trường hợp sao cho đầy đủ

Phân tích trường hợp bắt đầu bằng một tiêu chí chia rõ ràng. Ví dụ:

- Tính chẵn lẻ: chẵn hoặc lẻ.
- So sánh hai số: nhỏ hơn, bằng hoặc lớn hơn.
- Một vị trí có được chọn trong nghiệm hay không: chọn hoặc không chọn.
- Một đoạn có rỗng hay không: rỗng hoặc không rỗng.

Một phép chia cần **bao phủ mọi khả năng**. Các trường hợp rời nhau thường giúp lập luận dễ kiểm tra; nếu có chồng lấn thì phải kiểm soát hệ quả của chồng lấn đó.

### 5.1. Khi nào chồng lấn gây sai?

Trong chứng minh một tính chất đúng/sai, hai trường hợp có thể giao nhau nếu hợp của chúng bao phủ miền cần xét và từng lập luận đều đúng.

Trong bài toán đếm, cộng trực tiếp số đối tượng của các trường hợp giao nhau sẽ đếm lặp. Khi đó phải chia thành các nhóm rời nhau hoặc dùng phương pháp xử lý phần giao. Trong bài toán tối ưu dùng `min` hoặc `max`, một ứng viên xuất hiện nhiều lần không làm đổi giá trị cực trị, nhưng mỗi ứng viên vẫn phải hợp lệ.

### 5.2. Dấu bằng phải có chỗ đứng

Xét yêu cầu in số lớn hơn trong hai số nguyên `x`, `y`:

```cpp
if (x > y) cout << x;
else if (x < y) cout << y;
```

Hai nhánh đều hợp lý riêng lẻ nhưng chương trình không in gì khi `x == y`. Phân tích trường hợp đã bỏ sót một phần miền đầu vào.

Có thể viết:

```cpp
if (x >= y) cout << x;
else cout << y;
```

Giờ đây hai nhánh tương ứng `x ≥ y` và `x < y`, rời nhau và bao phủ mọi cặp số nguyên.

### 5.3. Trường hợp phải tương ứng với hành vi thực tế

Nếu chứng minh nói “khi `n` lẻ, nhân thêm `a`” thì mã phải kiểm tra tính lẻ của **số mũ ở lời gọi hiện tại**. Dùng nhầm `n / 2` trong điều kiện sẽ phá vỡ lập luận dù cấu trúc chương trình trông gần giống.

Ngược lại, nếu mã có một nhánh đặc biệt cho dữ liệu rỗng, chứng minh phải xử lý nhánh đó hoặc giải thích vì sao nó nằm trong một trường hợp đã chứng minh.

## 6. Kết hợp quy nạp và chia trường hợp trong quy hoạch động

### 6.1. Đề bài

Cho dãy `a₁, a₂, …, aₙ`, trong đó:

- `0 ≤ n ≤ 2 · 10⁵`;
- `|aᵢ| ≤ 10⁹`;
- Được chọn một tập chỉ số bất kỳ, kể cả tập rỗng.
- Không được chọn hai chỉ số liên tiếp.

Hãy tìm tổng giá trị lớn nhất có thể đạt được.

Ví dụ, với `[4, -1, 5, 3, 1]`, có thể chọn các vị trí `1, 3, 5`, thu được tổng `10`. Cần chứng minh không có lựa chọn hợp lệ nào có tổng lớn hơn.

### 6.2. Định nghĩa trạng thái trước khi viết công thức

Gọi `F(k)` là tổng lớn nhất của một tập chỉ số hợp lệ chỉ lấy trong `1..k`.

Hai cơ sở:

```text
F(0) = 0
F(1) = max(0, a₁)       nếu n ≥ 1
```

Với `k ≥ 2`, xét việc có chọn vị trí `k` hay không:

```text
F(k) = max(F(k - 1), F(k - 2) + aₖ)
```

Công thức này cần được chứng minh, không thể chỉ biện luận rằng “chọn lớn hơn trong hai phương án thì tối ưu”. Phải giải thích vì sao hai phương án bao phủ mọi nghiệm và vì sao giá trị của mỗi phương án có thể đạt được.

### 6.3. Chứng minh công thức bằng hai chiều

Đặt `M = max(F(k - 1), F(k - 2) + aₖ)`.

**Chiều thứ nhất: mọi nghiệm hợp lệ có giá trị không vượt `M`.**

Lấy một tập chỉ số hợp lệ bất kỳ trong `1..k`.

- Nếu tập đó không chọn `k`, nó là nghiệm hợp lệ trên `1..k - 1`, nên tổng không vượt `F(k - 1)`.
- Nếu tập đó chọn `k`, nó không thể chọn `k - 1`. Bỏ `k` khỏi tập, các chỉ số còn lại nằm trong `1..k - 2` và vẫn hợp lệ. Tổng phần còn lại không vượt `F(k - 2)`, nên tổng ban đầu không vượt `F(k - 2) + aₖ`.

Hai trường hợp “chọn `k`” và “không chọn `k`” rời nhau và bao phủ mọi nghiệm. Vì vậy mọi nghiệm có tổng không vượt `M`, suy ra `F(k) ≤ M`.

**Chiều thứ hai: có nghiệm hợp lệ đạt `M`.**

- Một nghiệm đạt `F(k - 1)` vẫn hợp lệ trong `1..k` nếu không chọn thêm `k`.
- Lấy một nghiệm đạt `F(k - 2)` và thêm vị trí `k`. Tập mới hợp lệ vì mọi chỉ số cũ đều không lớn hơn `k - 2`. Tổng của nó là `F(k - 2) + aₖ`.

Có hữu hạn tập chỉ số, nên các giá trị tối ưu nêu trên đều được một tập cụ thể đạt tới. Chọn ứng viên lớn hơn tạo ra nghiệm đạt `M`, suy ra `F(k) ≥ M`.

Từ hai chiều, `F(k) = M`. Đây là bước chứng minh cấu trúc của công thức chuyển.

### 6.4. Chứng minh thuật toán tính đúng các trạng thái

Gọi `dp[k]` là giá trị thuật toán tính được. Ta cần chứng minh `dp[k] = F(k)`.

**Cơ sở.** `dp[0] = 0 = F(0)`. Nếu có phần tử thứ nhất, `dp[1] = max(0, a₁) = F(1)` vì hai lựa chọn duy nhất là bỏ hoặc chọn nó.

**Bước quy nạp mạnh.** Với `k ≥ 2`, giả sử mọi trạng thái có chỉ số nhỏ hơn `k` đã được tính đúng. Đặc biệt:

```text
dp[k - 1] = F(k - 1)
dp[k - 2] = F(k - 2)
```

Thuật toán đặt:

```text
dp[k] = max(dp[k - 1], dp[k - 2] + aₖ)
      = max(F(k - 1), F(k - 2) + aₖ)
      = F(k)
```

Đẳng thức cuối dùng công thức vừa chứng minh. Vì các trạng thái được xử lý theo thứ tự tăng dần, các giá trị cần dùng đều sẵn có. Vậy trạng thái cuối là đáp án đúng.

Lưu ý hai công việc khác nhau trong lập luận này: trước tiên chứng minh công thức mô tả đúng bài toán, sau đó chứng minh thuật toán tính đúng công thức.

### 6.5. Cài đặt dùng bộ nhớ hằng số

Chỉ cần giữ hai trạng thái trước. Mã sau đọc `n`, tiếp theo là `n` số nguyên của dãy:

```cpp
#include <algorithm>
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    if (n == 0) {
        cout << 0 << '\n';
        return 0;
    }

    long long first;
    cin >> first;
    long long previous2 = 0;                 // F(0)
    long long previous1 = max(0LL, first);    // F(1)

    for (int k = 2; k <= n; ++k) {
        long long value;
        cin >> value;

        long long current = max(previous1, previous2 + value);
        previous2 = previous1;
        previous1 = current;
    }

    cout << previous1 << '\n';
}
```

Trước lần lặp xử lý vị trí `k`, có bất biến:

```text
previous2 = F(k - 2)
previous1 = F(k - 1)
```

Khởi tạo đúng khi `k = 2`. Công thức tính `current` cho `F(k)`, rồi hai phép gán chuẩn bị đúng trạng thái cho lần lặp tiếp theo. Nếu `n = 1`, vòng lặp không chạy và `previous1` đã là đáp án. Nếu `n = 0`, nhánh đầu trả đúng `F(0)`.

Thứ tự cập nhật có ý nghĩa. Nếu ghi đè `previous2` bằng `previous1` **trước khi tính `current`**, công thức sẽ sử dụng sai trạng thái và có thể cộng hai phần tử kề nhau.

Thời gian là `O(n)` và bộ nhớ phụ trợ là `O(1)` vì dữ liệu được đọc lần lượt, không lưu cả dãy. Tổng dương tối đa không vượt `n · 10⁹ ≤ 2 · 10¹⁴`, nên `long long` đủ chứa cả đáp án và giá trị chuyển trạng thái; `int` 32 bit không đủ trong trường hợp tổng lớn.

### 6.6. Tự chạy một ví dụ

Với dãy `[4, -1, 5, 3, 1]`:

| `k` | `aₖ` | Không chọn `k`: `F(k - 1)` | Chọn `k`: `F(k - 2) + aₖ` | `F(k)` |
|---:|---:|---:|---:|---:|
| 0 | — | — | — | 0 |
| 1 | 4 | 0 | 4, xử lý theo cơ sở | 4 |
| 2 | -1 | 4 | -1 | 4 |
| 3 | 5 | 4 | 9 | 9 |
| 4 | 3 | 9 | 7 | 9 |
| 5 | 1 | 9 | 10 | 10 |

Hàng `k = 1` dùng cơ sở riêng; không cần định nghĩa một trạng thái có chỉ số âm.

## 7. Những lập luận dễ sai

### Chỉ đưa ví dụ rồi kết luận tổng quát

“Đúng với `n = 1, 2, 3`, vậy đúng với mọi `n`” chưa có bước quy nạp. Các ví dụ không liên kết được trường hợp bất kỳ với trường hợp nhỏ hơn.

### Giả sử ngay điều cần chứng minh

“Giả sử đáp án ở `k` là tối ưu, ta suy ra thuật toán tối ưu ở `k`” là lập luận vòng tròn. Trong quy nạp mạnh theo `k`, chỉ được sử dụng các trường hợp **nhỏ hơn** `k`.

### Thiếu cơ sở cho công thức nhiều bước

Nếu công thức dùng cả `k - 1` và `k - 2` từ `k = 2`, phải định nghĩa và chứng minh được các trạng thái `0`, `1`. Không được dùng `dp[-1]` chỉ vì công thức viết gọn trông hợp lý.

### Giả thiết quy nạp quá hẹp

Nếu thuật toán xử lý mọi đoạn con nhưng mệnh đề chỉ nói về tiền tố của mảng ban đầu, lời gọi trên đoạn con có thể không thuộc phạm vi giả thiết. Cần phát biểu mệnh đề bao phủ mọi đầu vào con mà thuật toán thực sự tạo ra.

### Chứng minh mọi nghiệm bị chặn nhưng không chứng minh đạt được

Trong bài toán tối đa hóa, chỉ chứng minh “mọi nghiệm có tổng không vượt `M`” chưa đủ để kết luận đáp án bằng `M`. Có thể `M` là một cận trên không đạt được. Cần thêm cách tạo ra một nghiệm hợp lệ có giá trị `M`.

### Bỏ qua điều kiện dừng

Một lời gọi có kết quả đúng nếu nó trả về chưa đủ. Ví dụ, đổi lời gọi con của lũy thừa nhanh từ `n / 2` thành `n` làm mất tính giảm của thước đo và gây đệ quy vô hạn khi `n > 0`.

## 8. Dùng chứng minh để thiết kế kiểm thử

Không thể dùng vài ca kiểm thử thay thế chứng minh cho miền dữ liệu lớn. Tuy nhiên, từng phần của chứng minh gợi ý các nhóm kiểm thử có mục đích:

| Phần lập luận | Ca nên kiểm tra |
|---|---|
| Cơ sở | Kích thước `0`, `1` và kích thước nhỏ nhất áp dụng công thức chuyển |
| Chia chẵn/lẻ | Số mũ dương chẵn, lẻ và số mũ `0` |
| Chọn hoặc bỏ phần tử | Dãy mà chọn phần tử cuối tốt hơn; dãy mà bỏ nó tốt hơn |
| Hai ứng viên bằng nhau | Dãy `[2, 2]` có nhiều nghiệm cùng đạt giá trị `2` |
| Miền có số âm | Dãy toàn âm có đáp án `0` khi được chọn tập rỗng |
| Giới hạn kiểu số | Dãy dài có nhiều giá trị `10⁹` |
| Dừng và độ phức tạp | Số mũ lớn; kích thước dãy sát giới hạn |

Với bài chọn phần tử không kề nhau, có thể tự viết một lời giải vét cạn cho `n` nhỏ: duyệt mọi tập chỉ số, bỏ tập chứa hai chỉ số liên tiếp, lấy tổng lớn nhất kể cả tập rỗng. So sánh kết quả với quy hoạch động trên nhiều dãy ngắn giúp phát hiện lỗi cập nhật trạng thái hoặc khởi tạo.

Khi hệ thống chấm trả kết quả:

- **Wrong Answer:** kiểm tra đặc tả, cơ sở, trường hợp bị bỏ sót và sự tương ứng giữa công thức với mã.
- **Time Limit Exceeded:** kiểm tra số lần gọi hoặc số chuyển trạng thái thực tế; ví dụ gọi hai lần cùng bài toán con của lũy thừa nhanh.
- **Runtime Error:** kiểm tra chỉ số, độ sâu đệ quy và các phép toán không hợp lệ.

Tên kết quả chấm chỉ là dấu hiệu ban đầu, không xác định duy nhất nguyên nhân. Tràn số chẳng hạn có thể biểu hiện thành kết quả sai mà không báo lỗi rõ ràng.

## 9. Bài tập tự luyện

Hãy viết mệnh đề, cơ sở, bước quy nạp và điều kiện dừng trước khi xem gợi ý.

### Bài 1 — Đếm cách lát bảng

Một bảng `2 × n`, với `0 ≤ n ≤ 40`, được lát kín bằng các viên domino `2 × 1`. Được xoay viên domino; không được chồng lấn hoặc để hở. Hai cách khác nhau nếu vị trí hoặc hướng của ít nhất một viên khác nhau. Bảng rỗng có đúng một cách lát: không dùng viên nào.

Gọi `T(n)` là số cách lát. Hãy chứng minh:

```text
T(0) = 1
T(1) = 1
T(n) = T(n - 1) + T(n - 2), với n ≥ 2
```

Phép chia trường hợp nào bảo đảm không đếm lặp?

### Bài 2 — Tìm lỗi cập nhật trạng thái

Trong mã giải bài không chọn hai vị trí kề nhau, một bạn viết:

```cpp
previous2 = previous1;
previous1 = max(previous1, previous2 + value);
```

Với dãy `[4, 5]`, chương trình trả gì? Bất biến nào đã bị phá vỡ?

### Bài 3 — Phát hiện thiếu nhánh

Một hàm định tính `aⁿ mod m` bằng cách lấy kết quả ở số mũ `⌊n/2⌋`, bình phương rồi trả về luôn, không kiểm tra chẵn lẻ. Tìm phản ví dụ thỏa `a = 2`, `m = 100` với số mũ dương nhỏ nhất. Nêu đúng đẳng thức mà hàm đã áp dụng sai.

### Bài 4 — Thay đổi đặc tả

Vẫn là bài chọn các phần tử không kề nhau, nhưng `n ≥ 1` và **bắt buộc chọn ít nhất một phần tử**. Vì sao không thể giữ nguyên lời giải có khởi tạo và đáp án như bài học? Dùng dãy `[-4, -2, -7]` để giải thích. Nếu xây dựng một trạng thái mới, hãy nói rõ trạng thái đó cho phép hay cấm tập rỗng.

## 10. Gợi ý tự đối chiếu

**Bài 1.** Xét ô trên cùng bên trái. Nếu nó thuộc một viên dọc, cả cột đầu được phủ bởi viên đó và phần còn lại là bảng `2 × (n - 1)`. Nếu nó thuộc một viên ngang, ô dưới cùng bên trái cũng buộc thuộc một viên ngang: nó không thể thuộc viên dọc vì ô phía trên đã bị chiếm. Hai viên ngang phủ hai cột đầu, để lại bảng `2 × (n - 2)`. Hai nhóm rời nhau theo hướng viên chứa ô trên cùng bên trái. Ghép cấu hình đầu cố định với một cách lát phần còn lại là một tương ứng một-một, nên số cách được cộng mà không đếm lặp. Quy nạp mạnh xác nhận cách tính từ hai cơ sở.

**Bài 2.** Sau khởi tạo, `previous2 = 0`, `previous1 = 4`. Dòng đầu đổi `previous2` thành `4`; dòng sau tính `max(4, 4 + 5) = 9`. Kết quả đúng phải là `5`. Tại lúc tính trạng thái cho vị trí `2`, biến dùng làm `F(0)` đã bị ghi đè thành `F(1)`, cho phép cộng hai phần tử kề nhau.

**Bài 3.** `n = 1` đã sai: lời gọi con trả `1`, bình phương vẫn là `1`, trong khi `2¹ mod 100 = 2`. Đẳng thức `aⁿ = (a⌊ⁿ/²⌋)²` chỉ đúng theo dạng đang dùng khi `n` chẵn; với `n` lẻ còn thiếu thừa số `a`.

**Bài 4.** Lời giải cũ trả `0`, tương ứng tập rỗng, trong khi đáp án mới là `-2`. Một cách sửa là định nghĩa `G(k)` là tổng tốt nhất trên `k` phần tử đầu với tập chọn không rỗng. Đặt `G(1) = a₁`; với `k ≥ 2`:

```text
G(k) = max(G(k - 1), aₖ, aₖ + G(k - 2))
```

Ứng viên cuối chỉ dùng khi `k ≥ 3`, vì `G(0)` không có nghiệm hợp lệ. Ba ứng viên lần lượt là bỏ vị trí `k`, chọn riêng vị trí `k`, hoặc chọn `k` cùng một tập không rỗng ở tiền tố `1..k - 2`. Khi cài đặt, có thể xử lý riêng `k = 2` thay vì cộng với một giá trị giả biểu diễn “không tồn tại”.

## 11. Khung tự kiểm tra trước khi nộp

Một chứng minh quy nạp và chia trường hợp có thể viết ngắn nhưng cần đủ các mắt xích:

1. Phát biểu chính xác kết quả cần chứng minh và miền đầu vào.
2. Chọn biến hoặc thứ tự quy nạp khớp với phụ thuộc thực tế.
3. Xử lý mọi cơ sở cần thiết trước khi dùng công thức chuyển.
4. Chỉ dùng giả thiết cho các trường hợp đã đứng trước trong thứ tự đó.
5. Chia các khả năng sao cho bao phủ đầy đủ; kiểm tra dấu bằng và đầu vào biên.
6. Với công thức tối ưu, chứng minh cả cận và khả năng đạt được cận.
7. Chỉ ra thuật toán dừng và thứ tự cập nhật giữ đúng ý nghĩa trạng thái.
8. Kiểm tra giới hạn kiểu số, thời gian, bộ nhớ của đúng bản cài đặt.

Nếu một bước không giải thích được bằng các định nghĩa đã viết, hãy quay lại sửa mô hình hoặc thuật toán. Một chứng minh rõ ràng thường chỉ ra chính xác cần tạo ca kiểm thử nào khi lời giải bị hệ thống chấm từ chối.