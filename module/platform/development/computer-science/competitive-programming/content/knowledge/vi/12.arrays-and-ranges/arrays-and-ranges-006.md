# Sử dụng đóng góp của từng phần tử để tính tổng toàn cục

Nhiều bài yêu cầu cộng một đại lượng trên tất cả đoạn con, mọi cặp hoặc mọi tập con. Cách trực tiếp là duyệt từng đối tượng rồi tính giá trị của nó. Một hướng khác là đổi góc nhìn: với mỗi phần tử, đếm nó xuất hiện trong bao nhiêu đối tượng và đóng góp bao nhiêu lần vào tổng cuối.

Kỹ thuật này thường được gọi là **tính theo đóng góp**. Nó dựa trên việc đổi thứ tự cộng hoặc phân chia mỗi hạng tử cho một đối tượng đại diện rõ ràng. Lợi ích có thể rất lớn: tổng trên số lượng đoạn bậc hai có thể được tính bằng một lượt quét tuyến tính nếu số lần xuất hiện của từng vị trí có công thức.

Điều cần chứng minh là mỗi phần đóng góp được tính đúng số lần, không thiếu và không trùng. Đồng thời, số lượng nhân với giá trị có thể lớn hơn rất nhiều từng phần tử đầu vào, nên phân tích kiểu số là một phần của lời giải.

## 1. Đổi thứ tự cộng: từ đối tượng sang phần tử

Giả sử có một tập đối tượng `S`, và giá trị của mỗi đối tượng là tổng giá trị những phần tử nằm trong nó:

```text
value(s) = tổng a[i] với mọi vị trí i thuộc s.
```

Khi cộng trên mọi đối tượng:

```text
Tổng toàn cục = tổng trên s của tổng trên i thuộc s của a[i].
```

Vì đây là một tổng hữu hạn, có thể nhóm theo vị trí i:

```text
Tổng toàn cục = tổng a[i] × count[i],
```

trong đó `count[i]` là số đối tượng chứa vị trí i.

Mỗi cặp `(đối tượng, vị trí nằm trong đối tượng)` tạo một hạng tử. Cách tính trực tiếp nhóm các cặp theo đối tượng; cách đóng góp nhóm theo vị trí. Tập hạng tử không thay đổi, chỉ thứ tự cộng thay đổi.

### Khi nào công thức đơn giản này chưa đủ?

Nếu giá trị đối tượng là phần tử nhỏ nhất, giá trị tuyệt đối của tổng hoặc tích của các phần tử, không thể mặc định mỗi phần tử xuất hiện là đóng góp chính nó một lần. Các hàm ấy không tách thành tổng phần tử theo cùng công thức.

Vẫn có thể dùng ý tưởng đóng góp sau một biến đổi hoặc một quy tắc đại diện khác, nhưng phải xây lại điều kiện đóng góp. Không lấy một công thức đếm sự xuất hiện để thay thế một hàm phi tuyến chưa được phân tích.

## 2. Ví dụ nền: tổng của tổng mọi đoạn con không rỗng

### Đặc tả

Cho dãy `a[0], ..., a[n-1]`. Tính tổng các tổng của mọi đoạn con liên tiếp không rỗng.

```text
answer = tổng sum(l, r) trên mọi 0 ≤ l ≤ r < n.
```

Đoạn được xác định bằng cặp đầu mút. Hai đoạn chứa các giá trị giống nhau nhưng ở vị trí khác vẫn là hai đối tượng khác nhau.

Ví dụ `a = [2, -1, 3]`, các đoạn và tổng:

| Đoạn chỉ số | Giá trị | Tổng |
| --- | --- | --- |
| `[0,0]` | `[2]` | 2 |
| `[1,1]` | `[-1]` | -1 |
| `[2,2]` | `[3]` | 3 |
| `[0,1]` | `[2,-1]` | 1 |
| `[1,2]` | `[-1,3]` | 2 |
| `[0,2]` | `[2,-1,3]` | 4 |

Tổng cuối là:

```text
2 − 1 + 3 + 1 + 2 + 4 = 11.
```

Nếu dùng tổng tiền tố, mỗi đoạn được tính nhanh nhưng vẫn có `n(n+1)/2` đoạn. Độ phức tạp còn bậc hai. Tính theo đóng góp tìm cách bỏ luôn vòng duyệt các đoạn, không chỉ giảm chi phí tính từng đoạn.

## 3. Đếm số đoạn chứa một vị trí

Một đoạn `[l,r]` chứa vị trí i khi:

```text
0 ≤ l ≤ i ≤ r < n.
```

Số lựa chọn đầu trái:

```text
i + 1, từ 0 đến i.
```

Số lựa chọn đầu phải:

```text
n − i, từ i đến n − 1.
```

Mọi lựa chọn trái có thể ghép với mọi lựa chọn phải, vì tự động có `l ≤ i ≤ r`. Không có một điều kiện khác liên kết hai lựa chọn trong bài này.

Do đó:

```text
count[i] = (i + 1) × (n − i).
```

Đóng góp của vị trí i là:

```text
a[i] × (i + 1) × (n − i).
```

Cộng qua mọi i cho:

```text
answer = Σ a[i](i + 1)(n − i).
```

### Áp dụng ví dụ

| Vị trí | Giá trị | Chọn đầu trái | Chọn đầu phải | Số đoạn chứa | Đóng góp |
| --- | --- | --- | --- | --- | --- |
| 0 | 2 | 1 | 3 | 3 | 6 |
| 1 | -1 | 2 | 2 | 4 | -4 |
| 2 | 3 | 3 | 1 | 3 | 9 |

Tổng là `6 - 4 + 9 = 11`, khớp cách liệt kê.

Số âm không làm công thức mất hiệu lực. Đóng góp có thể âm vì chính các tổng đoạn cũng có các hạng tử âm. Không lấy trị tuyệt đối từng đóng góp nếu đề yêu cầu tổng đại số.

## 4. Chứng minh bằng cặp đầu mút

Với mỗi vị trí i, ánh xạ:

```text
Một cặp (l,r) với l ≤ i ≤ r
    ↔ một đoạn chứa i.
```

Mỗi cặp hợp lệ tạo đúng một đoạn; mỗi đoạn chứa i cho đúng một cặp như vậy. Vì đầu trái và đầu phải được chọn độc lập trong các miền đã nêu, có `(i+1)(n-i)` cặp.

Một đoạn có k phần tử xuất hiện trong việc cộng đóng góp đúng k lần, mỗi lần thông qua một vị trí khác nhau trong đoạn. Điều đó là mong muốn: tổng của đoạn vốn gồm đúng k hạng tử ấy.

Không cần mỗi đoạn chỉ xuất hiện một lần trong toàn bộ phép tính theo vị trí. Cần mỗi **hạng tử của từng đoạn** xuất hiện đúng một lần. Đây là điểm cần phân biệt khi dùng thuật ngữ đếm trùng.

Nếu đề đổi thành đếm số đoạn, thay vì tổng các tổng, việc cộng một lần cho mỗi vị trí sẽ đếm mỗi đoạn theo độ dài và sai mục tiêu. Mô hình đóng góp luôn phải gắn với đại lượng thật cần tính.

## 5. Cài đặt C++17 và cận số học

### Đặc tả minh họa tự chứa

Đọc n và n số nguyên, in tổng của tổng mọi đoạn không rỗng.

```text
1 ≤ n ≤ 200000
|a[i]| ≤ 1000
```

Giới hạn giá trị được chọn để đáp án vừa số nguyên có dấu 64 bit trong ví dụ. Nếu một đề khác cho cận lớn hơn, phải tính lại kiểu số hoặc làm theo yêu cầu modulo.

```cpp
#include <cstdint>
#include <iostream>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::int64_t answer = 0;
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        std::int64_t left_choices = i + 1;
        std::int64_t right_choices = n - i;
        answer += value * left_choices * right_choices;
    }

    std::cout << answer << '\n';
    return 0;
}
```

Mã không cần giữ cả dãy vì đóng góp của một vị trí chỉ phụ thuộc giá trị vừa đọc, chỉ số i và n. Thời gian `O(n)`, bộ nhớ phụ `O(1)` ngoài bộ đệm vào/ra.

### Tính cận tổng, không chỉ một hạng tử

Tổng số lần xuất hiện của vị trí trong mọi đoạn là:

```text
Σ (i+1)(n-i) = n(n+1)(n+2)/6.
```

Nó cũng là tổng độ dài của mọi đoạn con không rỗng. Với `|a[i]| ≤ A`, trị tuyệt đối của đáp án được chặn bởi:

```text
A × n(n+1)(n+2)/6.
```

Với `n = 200000`, tổng hệ số là `1333353333400000`. Nhân `A = 1000` cho cận:

```text
1333353333400000000.
```

Giá trị này nhỏ hơn số lớn nhất của số nguyên có dấu 64 bit. Cận cũng bao phủ trị tuyệt đối của mọi tổng cộng dồn theo thứ tự khi dùng bất đẳng thức tổng các trị tuyệt đối.

Đặt toán hạng kiểu rộng **trước** khi nhân. Nếu tính `(i+1)*(n-i)` bằng `int` rồi mới gán, tích có thể vượt 32 bit ngay cả khi biến nhận là 64 bit. Trong mã, các biến số lựa chọn đã là kiểu 64 bit nên tránh được lỗi ấy.

## 6. Chọn đầu mút không phải lúc nào cũng độc lập

Công thức tích số lựa chọn đúng vì mọi đầu trái và đầu phải từ hai miền đều ghép được. Khi thêm điều kiện độ dài, số lượng hoặc trọng số, hai phía có thể bị ràng buộc với nhau.

Ví dụ chỉ xét đoạn có đúng k phần tử. Một đầu trái l xác định duy nhất đầu phải `l + k - 1`; không thể nhân toàn bộ số trái với toàn bộ số phải như trước.

Đoạn dài k chứa i khi:

```text
l ≤ i ≤ l + k − 1.
0 ≤ l ≤ n − k.
```

Kết hợp:

```text
max(0, i − k + 1) ≤ l ≤ min(i, n − k).
```

Đặt L, R là hai cận ấy, số đoạn độ dài k chứa i là:

```text
max(0, R − L + 1).
```

Tổng của tổng mọi đoạn đúng độ dài k vẫn tính được bằng `Σ a[i] × count_k[i]`.

Với `n = 5`, `k = 3`, số lần xuất hiện theo vị trí là:

```text
1, 2, 3, 2, 1.
```

Tổng hệ số bằng 9, khớp 3 đoạn, mỗi đoạn có 3 phần tử. Tính độc lập là điều phải chứng minh trong bài cụ thể, không phải đặc tính tự có của mọi bài đóng góp.

## 7. Đoạn có độ dài lẻ: tách lựa chọn theo parity

Một đoạn chứa i có thể được mô tả bằng:

```text
u = i − l: số bước mở rộng về trái.
v = r − i: số bước mở rộng về phải.
Độ dài = u + v + 1.
```

Độ dài lẻ khi u và v cùng chẵn hoặc cùng lẻ.

Gọi:

```text
L = i + 1: số lựa chọn u từ 0 đến i.
R = n − i: số lựa chọn v từ 0 đến n − i − 1.
```

Trong L giá trị liên tiếp bắt đầu từ 0 có `ceil(L/2)` số chẵn, `floor(L/2)` số lẻ. Tương tự với R. Vì vậy:

```text
count_odd[i]
= ceil(L/2) × ceil(R/2)
+ floor(L/2) × floor(R/2).
```

Với L, R là số nguyên dương, có thể rút thành:

```text
count_odd[i] = floor((L × R + 1)/2).
```

Bước rút gọn dựa vào việc phân bố parity của hai miền bắt đầu từ 0, không phải quy tắc “chia đôi rồi làm tròn” cho mọi điều kiện về độ dài.

Nếu dùng công thức trong kiểu cố định, tích `L × R` và phép cộng 1 phải nằm trong phạm vi. Giữ các toán hạng đủ rộng trước khi tính. Tổng cuối vẫn cần kiểm tra theo cận giá trị và số đối tượng.
## 8. Đóng góp có trọng số: mỗi đoạn nhân với độ dài

Giả sử cần tính:

```text
answer = tổng length(l,r) × sum(l,r) trên mọi đoạn không rỗng.
```

Một phần tử a[i] không chỉ được cộng một lần cho mỗi đoạn chứa nó; nó được nhân với độ dài của đoạn đó. Vì vậy, hệ số đóng góp là **tổng độ dài của mọi đoạn chứa i**.

Đặt:

```text
L = i + 1.
R = n − i.
u = i − l + 1, chạy từ 1 đến L.
v = r − i + 1, chạy từ 1 đến R.
```

Độ dài đoạn là `u + v - 1`, vì vị trí i bị tính trong cả u và v. Tổng hệ số:

```text
Σu Σv (u + v − 1)
= R × L(L+1)/2 + L × R(R+1)/2 − LR
= LR(L+R)/2.
```

Do `L + R = n + 1`, đóng góp có thể viết:

```text
a[i] × L × R × (n+1) / 2.
```

Đây là một ví dụ về việc đếm trọng số thay vì chỉ đếm số đối tượng. Phép chia cho 2 cần được thực hiện chính xác; tích có tính chẵn theo công thức, nhưng biểu thức trung gian vẫn có thể lớn.

Cận đáp án của biến thể này khác bài không trọng số và có thể vượt kiểu 64 bit ở những giới hạn trước. Không dùng lại bảo đảm kiểu số của bài gốc mà chưa tính thêm yếu tố độ dài.

Với `n = 3`, vị trí giữa có L = R = 2, hệ số độ dài là `2×2×4/2 = 8`. Bốn đoạn chứa vị trí ấy có độ dài 1, 2, 2, 3, tổng 8, khớp công thức.

## 9. Tổng khoảng cách của mọi cặp sau khi sắp xếp

### 9.1. Bài toán

Cho n giá trị, tính:

```text
Σ |a[i] − a[j]| với mọi i < j.
```

Ở đây đối tượng là cặp chỉ số, không phải đoạn liên tiếp. Sắp xếp các lần xuất hiện thành dãy không giảm `b` không làm thay đổi tổng trên mọi cặp không thứ tự: mọi cặp phần tử gốc vẫn tương ứng một cặp phần tử sau hoán vị.

Với `i < j` trong dãy đã sắp:

```text
|b[j] − b[i]| = b[j] − b[i].
```

Mỗi b[i] có hai vai trò:

- Là phần tử lớn hơn hoặc bằng trong i cặp với các vị trí bên trái: đóng góp dương i lần.
- Là phần tử nhỏ hơn hoặc bằng trong `n-i-1` cặp với các vị trí bên phải: đóng góp âm số lần ấy.

Hệ số tổng là:

```text
i − (n−i−1) = 2i − n + 1.
```

Do đó:

```text
answer = Σ b[i] × (2i − n + 1).
```

Giá trị trùng không gây vấn đề: một cặp bằng nhau đóng góp 0, nhưng các lần xuất hiện vẫn được giữ là các phần tử riêng. Không cần bỏ trùng trước khi tính.

### 9.2. Ví dụ

Với `[1, 4, 6]`, các khoảng cách là 3, 5, 2, tổng 10. Hệ số theo vị trí là -2, 0, 2:

```text
1 × (−2) + 4 × 0 + 6 × 2 = 10.
```

Một số đóng góp có thể âm, dù đáp án tổng khoảng cách không âm. Đó là kết quả của việc tách hiệu theo vai trò, không phải bằng chứng công thức sai.

### 9.3. Phần cài đặt lõi

Giả sử `b` là `vector` số nguyên 64 bit, đã được đọc và mọi phép tính theo cận bài đều vừa kiểu:

```cpp
std::sort(b.begin(), b.end());
std::int64_t answer = 0;
int n = static_cast<int>(b.size());
for (int i = 0; i < n; ++i) {
    std::int64_t coefficient = 2LL * i - n + 1;
    answer += b[i] * coefficient;
}
```

Với ví dụ giới hạn `n ≤ 200000`, `|a[i]| ≤ 10^6`, mỗi khoảng cách không vượt `2×10^6`; số cặp không vượt `19999900000`, nên một cận tổng là `39999800000000000`, vừa số nguyên có dấu 64 bit.

Thời gian `O(n log n)` do sắp, phần quét `O(n)`. Bộ nhớ phụ của sắp và vùng lưu dãy cần được tính theo cách cài. Không áp dụng phép sắp này nguyên xi cho một tổng chỉ xét những cặp có quan hệ vị trí gốc đặc biệt mà bạn đã bỏ mất khi hoán vị.

## 10. Mọi tập con và tập con có số phần tử cố định

### 10.1. Tổng của tổng mọi tập con vị trí

Có n vị trí. Một vị trí i nằm trong bao nhiêu tập con? Khi đã quyết định phải chọn i, mỗi trong `n-1` vị trí khác có hai lựa chọn độc lập.

```text
count[i] = 2^(n−1).
```

Do đó:

```text
Tổng của tổng mọi tập con = (Σ a[i]) × 2^(n−1), với n ≥ 1.
```

Tập rỗng có tổng 0, nên đưa nó vào hay loại nó khỏi phép cộng không thay kết quả này. Nhưng nếu đang đếm số tập con, việc có tập rỗng lại ảnh hưởng số lượng và phải đọc riêng.

Ví dụ `[2, -1, 3]` có tổng phần tử 4. Mỗi vị trí xuất hiện trong 4 tập con, nên tổng các tổng là 16.

Các giá trị trùng vẫn có danh tính theo vị trí. Nếu bài định nghĩa tập hợp giá trị phân biệt thay vì tập con vị trí, không thể dùng nguyên `2^(n-1)` mà chưa phân tích lại đối tượng được đếm.

### 10.2. Chọn đúng k vị trí

Muốn tập con có đúng k phần tử và bắt buộc chứa i, cần chọn thêm `k-1` vị trí từ `n-1` vị trí còn lại:

```text
count_k[i] = C(n−1, k−1), với 1 ≤ k ≤ n.
```

Tổng các tổng của những tập con đó là:

```text
(Σ a[i]) × C(n−1, k−1).
```

Cách tính tổ hợp và kiểu số cần theo giới hạn. Nếu chỉ cần kết quả modulo, có thể dùng một kỹ thuật tổ hợp phù hợp điều kiện modulo; không mặc định mọi mẫu số đều có nghịch đảo.

Một ràng buộc liên quan giá trị, chẳng hạn tổng không vượt T, có thể phá tính đối xứng giữa các vị trí. Khi ấy mỗi vị trí không còn xuất hiện cùng số lần trong tập phương án hợp lệ và công thức tổ hợp đơn giản chưa đủ.

## 11. Khi giá trị là cực tiểu: cần quy tắc đại diện

Xét tổng phần tử nhỏ nhất của mọi đoạn. Một vị trí i nằm trong một đoạn không có nghĩa a[i] là giá trị nhỏ nhất của đoạn đó. Công thức đếm mọi đoạn chứa i sẽ cộng cả những phần tử không đóng vai trò cực tiểu.

Ý tưởng đóng góp vẫn có thể dùng nếu **mỗi đoạn được giao cho đúng một vị trí đạt giá trị nhỏ nhất**. Giá trị đoạn bằng giá trị tại vị trí đại diện, và cần đếm số đoạn được giao cho từng i.

### 11.1. Trường hợp có giá trị trùng

Với `[2,2]`, các đoạn là:

```text
[0,0], [1,1], [0,1].
```

Đoạn `[0,1]` có hai vị trí cùng đạt nhỏ nhất. Nếu cả hai tự nhận nó, đếm trùng; nếu cả hai từ chối vì có phần tử bằng bên cạnh, có thể bỏ sót.

Một quy tắc là giao đoạn cho **vị trí nhỏ nhất nằm ngoài cùng bên phải** trong đoạn. Với quy tắc ấy:

- Vị trí 0 nhận `[0,0]`.
- Vị trí 1 nhận `[1,1]` và `[0,1]`.

Tổng đóng góp là `2×1 + 2×2 = 6`, đúng tổng các giá trị nhỏ nhất của ba đoạn.

### 11.2. Biên theo quan hệ chặt và không chặt

Đặt:

```text
L[i]: vị trí gần nhất bên trái có giá trị nhỏ hơn a[i],
      hoặc -1 nếu không có.
R[i]: vị trí gần nhất bên phải có giá trị nhỏ hơn hoặc bằng a[i],
      hoặc n nếu không có.
```

Một đoạn do i đại diện theo quy tắc trên có:

```text
L[i] < l ≤ i ≤ r < R[i].
```

Số lựa chọn là:

```text
(i − L[i]) × (R[i] − i).
```

Bên trái được phép có phần tử bằng a[i], vì i vẫn ở bên phải chúng. Bên phải không được có phần tử bằng a[i], vì khi đó i không còn là vị trí nhỏ nhất ngoài cùng bên phải.

Những biên này có thể được tìm bằng cấu trúc ngăn xếp đơn điệu phù hợp, nhưng quy tắc chặt và không chặt phải được giữ nhất quán. Phần quan trọng ở đây là chứng minh mỗi đoạn có đúng một chủ sở hữu trước khi tối ưu cách tìm biên.

Đổi sang giao cho vị trí ngoài cùng bên trái sẽ đảo vai trò dấu bằng. Không kết hợp hai phía cùng một quan hệ rồi mong luôn đếm đúng khi có phần tử trùng.

## 12. Phân biệt tuyến tính với những biểu thức chưa tách được

| Đại lượng trên mỗi đối tượng | Có dùng ngay đếm sự xuất hiện không? | Điều cần bổ sung |
| --- | --- | --- |
| Tổng phần tử | Có | Đếm số đối tượng chứa từng vị trí |
| Tổng có trọng số theo vị trí | Có thể | Giữ đúng trọng số của mỗi lần xuất hiện |
| Tổng nhân độ dài | Có thể sau biến đổi | Tính tổng độ dài các đối tượng chứa vị trí |
| Phần tử nhỏ nhất hoặc lớn nhất | Chưa | Quy tắc đại diện và miền mỗi vị trí làm cực trị |
| Giá trị tuyệt đối của tổng | Chưa | Phân tích dấu hoặc cấu trúc khác |
| Tích các phần tử | Chưa | Một phân rã phù hợp khác, nếu có |
| Bình phương tổng | Chưa theo công thức đơn giản | Khai triển thành các hạng đơn và hạng cặp, rồi đếm đúng |

Ví dụ `(x+y)² = x² + 2xy + y²` có thêm hạng tương tác giữa hai vị trí. Chỉ đếm số lần từng phần tử xuất hiện mà bỏ các tích chéo sẽ sai.

Không phải bài nào cũng cần đưa về đóng góp. Nếu số đối tượng đã nhỏ, duyệt trực tiếp có thể rõ ràng. Nếu cấu trúc yêu cầu cập nhật, truy vấn động hoặc ràng buộc phức tạp, một bảng hoặc cấu trúc dữ liệu khác có thể phù hợp hơn.

## 13. Modulo và phép chia trong hệ số

Khi đáp án lớn, đề có thể yêu cầu modulo M. Phép cộng và nhân tương thích với việc lấy modulo, nhưng phép chia thông thường không thể được thay tùy ý bằng chia sau modulo.

Ví dụ công thức có `L×R×(n+1)/2`. Nếu biết tích chắc chắn chẵn và các thừa số được giữ chính xác đủ phạm vi, có thể chia một thừa số chẵn cho 2 trước khi nhân rồi giảm modulo. Cách này dựa vào tính chia hết trên số nguyên.

Nếu dùng nghịch đảo modulo của 2 hoặc các mẫu số khác, cần kiểm tra nó tồn tại. Với modulo chẵn, 2 không có nghịch đảo; với modulo tổng quát, cần điều kiện nguyên tố cùng nhau tương ứng. Không coi “đề có modulo” là bảo đảm được chia mọi mẫu bằng một công thức quen.

### Giá trị âm

Đóng góp có thể âm trong bài có số âm hoặc công thức hiệu. Cần đưa kết quả về đại diện mà đề yêu cầu, thường là `0..M-1` với M dương.

Trong C++, phần dư của một số âm có thể âm. Chuẩn hóa bằng một cách đủ phạm vi, chẳng hạn lấy phần dư rồi cộng M khi nó âm. Không để một đầu ra âm ngoài quy ước chỉ vì biểu thức toán học đã được lấy `%`.

### Phép nhân trung gian

Ngay cả khi hai số sau modulo nhỏ hơn M, tích của chúng có thể không vừa kiểu đang dùng nếu M lớn. Tính cận và chọn kiểu hoặc thuật toán nhân phù hợp. Lấy modulo sau một phép nhân tràn không sửa được biểu thức đã sai.

Các ví dụ modulo phải được thiết kế theo ràng buộc cụ thể. Bài minh họa C++ ở mục 5 tính số nguyên chính xác trong cận 64 bit, không âm thầm áp modulo để làm nhỏ một kết quả mà đề muốn in nguyên vẹn.
## 14. Dùng mảng đơn vị để kiểm tra hệ số đóng góp

Một cách kiểm thử rất hữu ích cho công thức tuyến tính là đặt đúng một vị trí bằng 1, mọi vị trí khác bằng 0. Khi đó đáp án phải bằng hệ số của vị trí ấy.

Ví dụ `n = 4`:

```text
[1,0,0,0] → 4.
[0,1,0,0] → 6.
[0,0,1,0] → 6.
[0,0,0,1] → 4.
```

Với bài tổng mọi đoạn, các hệ số là `4,6,6,4`. Ca này tách việc đếm vị trí khỏi tác động của nhiều giá trị, giúp phát hiện nhầm chỉ số 0 với 1 hoặc bỏ một đầu đoạn.

Nếu đổi giá trị duy nhất thành c, đáp án phải là c nhân hệ số. Nếu c âm, dấu phải đổi theo phép nhân. Đây là kiểm tra quan hệ tuyến tính của lời giải, không chỉ kiểm tra một đầu ra rời rạc.

### Mảng toàn 1 kiểm tra tổng hệ số

Khi mọi phần tử bằng 1, tổng mỗi đoạn bằng độ dài của nó. Vì vậy:

```text
answer = tổng độ dài mọi đoạn = n(n+1)(n+2)/6.
```

Có thể tính theo độ dài để kiểm tra độc lập:

```text
Với mỗi length từ 1 đến n:
    Có n − length + 1 đoạn dài length.
    Cộng length × (n − length + 1).
```

Hai cách phải cho cùng kết quả. Đừng dùng duy nhất đúng công thức đang kiểm tra để tạo đáp án tham chiếu rồi kết luận công thức đã được xác nhận độc lập.

### Đảo dãy

Trong bài tổng mọi đoạn, hệ số vị trí i bằng hệ số vị trí `n-1-i`. Đảo dãy tạo tương ứng giữa các đoạn nên giữ đáp án. Nếu bản mã cho kết quả khác sau đảo trên một ca hợp lệ, có thể công thức hoặc chỉ số bị lệch.

Tính chất này thuộc bài đang xét. Không tự dùng nó cho một tổng có trọng số theo hướng trái, phải hoặc quan hệ vị trí không đối xứng.

## 15. Đối chiếu với lời giải chậm trên miền nhỏ

Để kiểm tra công thức tổng các tổng, có thể liệt kê các đoạn và cộng tăng dần theo đầu phải:

```python
def direct_total(a):
    answer = 0
    for left in range(len(a)):
        current = 0
        for right in range(left, len(a)):
            current += a[right]
            answer += current
    return answer


def contribution_total(a):
    n = len(a)
    answer = 0
    for i, value in enumerate(a):
        answer += value * (i + 1) * (n - i)
    return answer
```

Bản trực tiếp có `O(n²)` thời gian và không dùng hệ số công thức, nên thích hợp làm đối chứng cho nhiều dãy nhỏ. Bản đóng góp có `O(n)` thời gian.

Dùng các ca:

```text
[5]       → 5.
[0]       → 0.
[-3]      → -3.
[2,-1,3]  → 11.
[1,1,1]   → 10.
[1,-1]    → 0.
```

Với `[1,1,1]`, có ba đoạn độ dài 1, hai đoạn độ dài 2, một đoạn độ dài 3, tổng `3 + 4 + 3 = 10`.

Sau đó sinh dãy ngắn có âm, 0, trùng và các kiểu thứ tự khác nhau. Nếu lệch, lưu chính đầu vào, hai kết quả và bản mã, rồi dừng ở ca đầu để tìm nguyên nhân.

Python dùng số nguyên theo mô hình độ lớn tùy ý trong giới hạn tài nguyên, nên có thể giúp đối chiếu các giá trị vượt 32 bit. Nhưng một bản Python nhanh vẫn có thể cùng sai công thức với bản C++; cần nguồn trực tiếp và những ca tính tay.

Các ca nhỏ không thay thế kiểm tra số học ở cận lớn. Một công thức chỉ được chạy với n = 5 chưa làm lộ phép nhân hai chỉ số kiểu `int` khi n = 200000.

## 16. Kiểm thử vai trò, dấu và quy tắc trùng

| Loại bài đóng góp | Ca cần chú ý | Lý do |
| --- | --- | --- |
| Tổng mọi đoạn | Một phần tử, mảng đơn vị, toàn 1, toàn âm | Khởi tạo và hệ số vị trí |
| Đúng độ dài k | k = 1, k = n, phần tử sát biên | Đầu mút bị liên kết, cận số điểm bắt đầu |
| Độ dài lẻ | n chẵn, lẻ và vị trí giữa | Phân bố parity trái, phải |
| Mọi cặp khoảng cách | Giá trị trùng, âm, đảo thứ tự | Vai trò lớn, nhỏ và việc sắp không mất cặp |
| Mọi tập con | Giá trị trùng theo vị trí | Không nhầm tập giá trị phân biệt |
| Tổng cực tiểu đoạn | Nhiều giá trị nhỏ nhất bằng nhau | Giao mỗi đoạn cho đúng một vị trí |

Với bài cực tiểu, `[2,2]` là một ca nền quan trọng. Nếu dùng biên “nhỏ hơn nghiêm ngặt” ở cả hai phía và đếm mọi phần tử bằng nhau như đại diện, đoạn gồm cả hai có thể được giao hai lần. Nếu dùng “nhỏ hơn hoặc bằng” ở cả hai phía theo cách chặn đồng thời, đoạn đó có thể không được giao cho vị trí nào.

Không đổi dấu bằng chỉ để một ca chạy đúng. Trước hết chọn rõ đại diện là ngoài cùng trái hay ngoài cùng phải, rồi suy điều kiện mỗi phía từ quy tắc đó.

Với tổng khoảng cách, không bỏ trùng các giá trị trước khi tính. Dãy `[1,1,4]` có hai cặp khoảng cách 3, nên tổng là 6; tập giá trị `[1,4]` chỉ còn một cặp và cho 3, sai đối tượng ban đầu.

## 17. Những nguồn tràn số trong lời giải đóng góp

Có thể kiểm tra theo ba tầng:

### Số lần xuất hiện

Ngay cả khi không nhân với giá trị, `(i+1)(n-i)` có thể vượt 32 bit. Số tập con `2^(n-1)` còn tăng nhanh hơn và thường cần modulo hoặc một biểu diễn khác theo bài.

### Một đóng góp

Giá trị nhỏ nhân số lần lớn tạo hạng tử lớn. Kiểu của các toán hạng quyết định phép nhân trước khi gán. Trong C++, giữ các thừa số đủ rộng ngay từ đầu hoặc dùng một cách ép kiểu có cận rõ.

### Tổng mọi đóng góp

Mỗi hạng tử vừa kiểu chưa đủ chứng minh tổng vừa kiểu. Cần một cận cho tổng trị tuyệt đối hoặc một lập luận phù hợp kiểm soát các bước cộng dồn.

Nếu các đóng góp có dấu trái nhau, đáp án cuối nhỏ vẫn không bảo đảm tổng trung gian hoặc các tích đều nhỏ. Ví dụ một công thức hiệu có thể cộng nhiều hạng lớn rồi mới triệt tiêu. Không chọn kiểu chỉ từ vài đầu ra mẫu.

Không tự dùng số thực để tránh tràn khi đề cần số nguyên chính xác. Số thực thông dụng không biểu diễn chính xác mọi số nguyên lớn; một kết quả lệch đơn vị vẫn có thể sai. Chọn biểu diễn nguyên đủ rộng, modulo đúng đặc tả hoặc một cách tính tương đương được chứng minh.

## 18. Từ yêu cầu đề đến công thức đóng góp

Một quy trình làm việc:

1. **Nêu đối tượng được cộng:** đoạn, cặp, tập con hay một cấu hình khác.
2. **Viết giá trị của một đối tượng:** có thể tách thành các hạng tử nào?
3. **Chọn đơn vị đóng góp:** một vị trí, một cặp vị trí, một cạnh hoặc một đại diện cực trị.
4. **Đếm miền hợp lệ:** những lựa chọn nào làm đơn vị ấy xuất hiện với vai trò đang xét?
5. **Kiểm tra độc lập:** có thật được nhân số lựa chọn hay các phía còn ràng buộc nhau?
6. **Xử lý trùng:** phần tử bằng nhau có phân biệt vị trí không; mỗi hạng tử được giao đúng mấy lần?
7. **Chứng minh tương ứng:** từ đối tượng gốc sang đóng góp và chiều ngược.
8. **Tính tài nguyên:** thời gian đếm hệ số, tổng công việc, dữ liệu cần giữ và phạm vi số.
9. **Đối chiếu nhỏ:** mảng đơn vị, cấu trúc đặc biệt và nguồn trực tiếp.

Một bản ghi cho bài tổng đoạn:

```text
Đối tượng: mọi đoạn không rỗng [l,r].
Hạng tử: a[i] với l ≤ i ≤ r.
Đơn vị đóng góp: vị trí i.
Đếm: i+1 đầu trái, n-i đầu phải, độc lập.
Hệ số: (i+1)(n-i).
Trùng: mỗi hạng tử thuộc một đoạn và một vị trí được tính đúng một lần.
Thời gian: O(n), có thể đọc rồi cộng ngay.
Kiểu số: kiểm tra tích chỉ số, tích giá trị và tổng hệ số.
```

Khi không đếm được hệ số bằng công thức đơn giản, vẫn có thể dùng cấu trúc dữ liệu để tìm các biên hoặc số lựa chọn. Kỹ thuật đóng góp là cách tổ chức tổng, không phải một cam kết rằng mọi bài sẽ thành một vòng O(n).

## 19. Các nhầm lẫn cần tránh

| Nhầm lẫn | Vì sao sai |
| --- | --- |
| Cần cộng trên mọi đoạn nên bắt buộc có hai vòng | Có thể nhóm hạng tử theo vị trí thay vì đoạn |
| Có tổng tiền tố thì tổng mọi đoạn đã tuyến tính | Tiền tố chỉ làm mỗi truy vấn O(1), số đoạn vẫn bậc hai |
| Hai phía đều có số lựa chọn nên luôn nhân được | Có thể có điều kiện độ dài hoặc ràng buộc chéo |
| Mỗi đoạn chỉ được gặp một lần trong toàn phép cộng | Với tổng phần tử, một đoạn có nhiều hạng tử theo các vị trí |
| Giá trị trùng có thể bỏ | Vị trí có thể là đối tượng phân biệt cần đếm |
| Đóng góp âm là lỗi vì đáp án không âm | Một công thức hiệu có các phần âm nhưng tổng đúng |
| Cực tiểu đoạn bằng tổng đóng góp của mọi vị trí trong đoạn | Chỉ vị trí đại diện cực tiểu mới mang giá trị đoạn |
| Có phép chia trong công thức thì lấy modulo rồi chia | Phép chia cần xử lý tính chia hết hoặc nghịch đảo hợp lệ |
| Biến nhận rộng là đủ | Phép nhân kiểu hẹp có thể đã tràn trước khi gán |
| Đạt ca nhỏ chứng minh không vượt giới hạn | Cần phân tích cận và kiểm tra miền lớn phù hợp |

## 20. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Đếm đoạn.** Với n = 6, vị trí i = 2 theo chỉ số từ 0, có bao nhiêu đoạn không rỗng chứa i? Hãy liệt kê miền đầu trái, đầu phải và giải thích vì sao được nhân.

**Bài 2 — Tính theo đóng góp.** Tính tổng của tổng mọi đoạn của `[2,-1,3]` bằng hệ số từng vị trí. Vì sao đóng góp -4 không cần đổi thành số dương?

**Bài 3 — Kiểm tra hệ số.** Với n = 4, đặt chỉ vị trí i = 1 bằng 1, còn lại bằng 0. Đáp án phải là bao nhiêu? Nếu mọi ô bằng 1, tổng là bao nhiêu?

**Bài 4 — Độ dài cố định.** Với n = 5, k = 3, vị trí i = 1, các đầu trái nào tạo đoạn dài k chứa i? Vì sao công thức `(i+1)(n-i)` không còn là hệ số đúng của biến thể này?

**Bài 5 — Parity.** Với n = 3, vị trí giữa i = 1 có bao nhiêu đoạn độ dài lẻ chứa nó? Hãy tính bằng lựa chọn khoảng mở rộng chẵn, lẻ ở hai phía.

**Bài 6 — Mọi cặp.** Với `[1,1,4]`, tổng khoảng cách mọi cặp bằng bao nhiêu? Nếu bỏ các giá trị trùng trước khi tính thì sai ở thông tin nào?

**Bài 7 — Tập con.** Với n = 4, một vị trí cố định xuất hiện trong bao nhiêu tập con vị trí? Nếu chỉ chọn tập có đúng 2 phần tử, số lần ấy là bao nhiêu?

**Bài 8 — Cực tiểu.** Với `[2,2]`, quy tắc giao đoạn cho vị trí đạt nhỏ nhất ngoài cùng bên phải cho vị trí 0 và 1 bao nhiêu đoạn? Tổng giá trị nhỏ nhất là bao nhiêu?

**Bài 9 — Biểu thức trung gian.** Trong C++, `long long count = (i+1)*(n-i);` có tự bảo đảm tích được tính bằng 64 bit không nếu i, n là int? Cần thay gì và kiểm tra thêm cận nào sau đó?

**Bài 10 — Chọn mô hình.** Đề yêu cầu tổng giá trị tuyệt đối của tổng mọi đoạn. Có thể dùng ngay `Σ |a[i]|(i+1)(n-i)` không? Dãy `[1,-1]` cho một phản ví dụ như thế nào?

### Gợi ý tự đối chiếu

1. Đầu trái có 0,1,2: 3 cách; đầu phải có 2,3,4,5: 4 cách. Mọi cặp đều thỏa l ≤ i ≤ r, nên có 12 đoạn.
2. Hệ số 3,4,3 tạo `2×3 + (-1)×4 + 3×3 = 11`. Đây là tổng đại số, các hạng tử âm thuộc đúng những đoạn gốc.
3. Vị trí 1 có hệ số `2×3=6`. Mảng toàn 1 cho `4×5×6/6=20`, là tổng độ dài các đoạn.
4. Đầu trái là 0 hoặc 1, nên có 2 đoạn. Độ dài cố định liên kết đầu trái và đầu phải; không còn chọn độc lập mọi cặp bao quanh i.
5. Hai đoạn là đoạn riêng vị trí giữa và cả dãy. Mỗi phía có một khoảng mở rộng chẵn 0, một lẻ 1; số cách là `1×1 + 1×1 = 2`.
6. Hai cặp 1 với 4 mỗi cặp góp 3, cặp hai số 1 góp 0, tổng 6. Bỏ trùng làm mất hai vị trí khác nhau và số lần xuất hiện trong các cặp.
7. Có `2^3=8` tập con chứa vị trí đó. Với đúng 2 phần tử, chọn thêm 1 từ 3 vị trí còn lại, có 3 cách.
8. Vị trí 0 nhận 1 đoạn, vị trí 1 nhận 2 đoạn. Tổng là `2×1 + 2×2 = 6`.
9. Không. Phép nhân có thể thực hiện bằng int trước khi gán. Đưa thừa số hoặc các biến lựa chọn sang kiểu đủ rộng trước phép nhân, rồi kiểm tra cả tích với a[i] và tổng cộng dồn.
10. Không. Các đoạn có tổng 1, -1, 0 nên tổng trị tuyệt đối là 2. Công thức thay phần tử bằng trị tuyệt đối tạo `1×2 + 1×2 = 4`, khác yêu cầu vì trị tuyệt đối không phân phối qua phép cộng có dấu như vậy.

Tính theo đóng góp giúp thay đổi cách tổ chức một tổng lớn mà vẫn giữ nguyên các hạng tử cần cộng. Hãy xác định đúng vai trò của mỗi phần tử, đếm miền lựa chọn hợp lệ, xử lý giá trị trùng và chứng minh không thiếu hoặc trùng hạng tử. Khi hệ số đã có căn cứ, kiểm tra kiểu số và đối chiếu nhỏ sẽ giúp chuyển công thức thành một lời giải đủ nhanh và chính xác.