# Kết hợp các trò chơi độc lập bằng phép XOR

Một bài toán có nhiều đống đá, nhiều quân cờ hoặc nhiều bàn chơi không nhất thiết đòi hỏi duyệt mọi tổ hợp trạng thái. Nếu mỗi lượt chỉ thay đổi một trò chơi con độc lập, ta có thể giải từng trò chơi con rồi kết hợp bằng XOR các **giá trị Grundy**.

Bài học này xét trò chơi hai người trong lập trình thi đấu: không có yếu tố ngẫu nhiên, hai bên biết toàn bộ trạng thái và đều chơi tối ưu. Mục tiêu là xác định người thắng, tìm một nước đi thắng, đồng thời kiểm soát thời gian và bộ nhớ.

## 1. Khi nào được ghép các trò chơi bằng XOR?

Định lý Sprague–Grundy áp dụng cho trò chơi có các tính chất sau:

- **Công bằng theo người chơi (impartial):** tại cùng một trạng thái, tập nước đi hợp lệ giống nhau cho cả hai người. Luật không phụ thuộc vào danh tính người đang đi.
- **Luật chơi thường (normal play):** người đến lượt mà không còn nước đi hợp lệ thì thua.
- **Kết thúc hữu hạn:** mọi ván chơi đều kết thúc; trong các bài có không gian trạng thái hữu hạn, đồ thị chuyển trạng thái phải không có chu trình.
- **Không ngẫu nhiên, không thông tin ẩn:** không có tung xúc xắc hay dữ kiện riêng chỉ một bên biết.

Để kết hợp các thành phần, cần thêm điều kiện **độc lập**:

> Mỗi lượt chọn đúng một thành phần và thực hiện một nước đi hợp lệ trong thành phần đó. Các thành phần còn lại giữ nguyên; luật và các nước đi hợp lệ của chúng không thay đổi.

Trò chơi tổng chỉ kết thúc khi **không thành phần nào còn nước đi**, chứ không phải khi một thành phần kết thúc.

Ví dụ hợp lệ: có nhiều đống đá; mỗi lượt chọn một đống và lấy 1, 3 hoặc 4 viên, miễn đống đó còn đủ đá. Việc lấy đá ở đống này không thay đổi những lượng được phép lấy ở đống khác.

Các tình huống không được áp dụng công thức một cách máy móc:

| Luật bổ sung | Điều kiện bị phá vỡ |
|---|---|
| Mỗi lượt phải lấy đá từ hai đống | Một nước đi thay đổi nhiều thành phần |
| Cả bàn chỉ được dùng thao tác “lấy 4” một lần | Các thành phần dùng chung tài nguyên |
| Người đi cuối cùng thua | Không còn là normal play |
| Hai người có tập thao tác khác nhau | Không còn impartial |
| Được quay lại trạng thái cũ vô hạn và có thể hòa | Không còn mô hình kết thúc hữu hạn đang xét |

Không phải mọi trò có nhiều đống đều là Nim, và không phải mọi trò trên nhiều bàn đều là tổng độc lập.

## 2. Giá trị Grundy của một trò chơi con

Ký hiệu `g(s)` là giá trị Grundy của trạng thái `s`:

```text
g(s) = mex({g(t) | có một nước đi hợp lệ từ s đến t})
```

`mex` là số nguyên không âm nhỏ nhất không xuất hiện trong tập:

```text
mex({})        = 0
mex({0})       = 1
mex({1, 2})    = 0
mex({0, 1, 3}) = 2
```

Trạng thái kết thúc có giá trị 0 vì không có trạng thái kế tiếp.

Hai tính chất quan trọng suy ra trực tiếp từ định nghĩa:

1. Không nước đi nào từ `s` dẫn đến một trạng thái có Grundy bằng `g(s)`.
2. Với mọi số `v < g(s)`, có ít nhất một nước đi từ `s` đến trạng thái có Grundy bằng `v`.

Tính chất thứ hai nói về **giá trị Grundy đích**, không phải số đá đích. Muốn tìm nước đi thực tế, vẫn phải tìm một trạng thái kế tiếp có giá trị đó.

### 2.1. Ý nghĩa thắng và thua

Với một trò chơi con đứng riêng:

- `g(s) = 0`: người đến lượt ở thế thua nếu đối thủ chơi tối ưu.
- `g(s) != 0`: người đến lượt có một nước đi đưa đối thủ về thế thua.

**Grundy bằng 0 không có nghĩa là hết nước đi.** Có thể còn nhiều nước đi, nhưng tất cả đều trao cho đối phương một thế thắng.

### 2.2. Vì sao chỉ lưu thắng/thua là chưa đủ?

Khi ghép thành phần, hai trạng thái đều thắng có thể triệt tiêu nhau hoặc không:

```text
Grundy 2 và 2:  2 XOR 2 = 0  → tổng là thế thua
Grundy 2 và 3:  2 XOR 3 = 1  → tổng là thế thắng
```

Trong cả hai dòng, từng thành phần riêng lẻ đều là thế thắng. Một biến boolean không giữ đủ thông tin để phân biệt hai tổng này.

Grundy có thể được hiểu là “kích thước đống Nim tương đương” của trạng thái khi ghép với các trò chơi impartial khác. Đây là sự tương đương về kết quả chơi, không phải khẳng định trạng thái thật có từng ấy quân hay từng ấy nước đi.

## 3. Định lý kết hợp bằng XOR

Giả sử bàn chơi gồm các trạng thái độc lập:

```text
s1, s2, ..., sk
```

Giá trị Grundy của tổng là:

```text
G = g(s1) XOR g(s2) XOR ... XOR g(sk)
```

Vì thế:

- `G = 0`: người đang đi thua nếu hai bên tối ưu.
- `G != 0`: người đang đi có chiến lược thắng.

Trong C++, phép XOR số nguyên là `^`. Không dùng `+`, `|`, `&` hay `pow`.

### 3.1. Những quy tắc XOR cần nhớ

XOR thao tác riêng trên từng bit. Hai bit khác nhau cho kết quả 1; hai bit giống nhau cho kết quả 0.

```text
a XOR 0 = a
a XOR a = 0
a XOR b = b XOR a

(a XOR b) XOR c = a XOR (b XOR c)
```

Ví dụ:

```text
  2 = 010
  1 = 001
  3 = 011
------------
XOR = 000
```

Mỗi bit của kết quả bằng 1 khi số thành phần có bit đó bằng 1 là số lẻ.

Nhờ tính chất tự triệt tiêu, nếu một thành phần đổi từ Grundy `a` sang `b`, tổng mới là:

```text
G_moi = G_cu XOR a XOR b
```

Ta không cần tính lại XOR của toàn bộ bàn sau mỗi nước đi.

## 4. Vì sao XOR xác định đúng người thắng?

Đặt `gi = g(si)` và `X = g1 XOR ... XOR gk`.

### 4.1. Từ tổng XOR bằng 0 không thể đi sang tổng XOR bằng 0

Một lượt chỉ đổi thành phần thứ `i`, từ `gi` sang `hi`.

Theo định nghĩa mex, `hi != gi`. Khi `X = 0`:

```text
X_moi = 0 XOR gi XOR hi
      = gi XOR hi
      != 0
```

Vì vậy mọi nước đi từ tổng 0 đều sang tổng khác 0.

### 4.2. Từ tổng XOR khác 0 luôn có nước đi về 0

Giả sử `X != 0`. Chọn bit 1 cao nhất của `X`, gọi là bit `b`.

Vì XOR tại bit `b` bằng 1, có ít nhất một thành phần `gi` có bit `b` bằng 1. Chọn một thành phần như vậy, rồi đặt:

```text
target = gi XOR X
```

Ở những bit cao hơn `b`, `X` bằng 0 nên `gi` và `target` giống nhau. Tại bit `b`, `gi` từ 1 trở thành 0. Do đó:

```text
target < gi
```

Theo tính chất của mex, tồn tại nước đi của thành phần này đến một trạng thái có Grundy bằng `target`. Sau nước đi:

```text
X_moi = X XOR gi XOR target
      = X XOR gi XOR (gi XOR X)
      = 0
```

Kết hợp hai phần với việc mọi ván đều kết thúc:

- Từ tổng khác 0, ta có thể trao tổng 0 cho đối thủ.
- Đối thủ buộc phải đưa tổng trở lại khác 0.
- Ta tiếp tục đưa về 0.
- Trạng thái không còn nước đi có tổng 0, nên cuối cùng đối thủ là người không thể đi.

Đây là chiến lược, không chỉ là một công thức dự đoán kết quả.

### 4.3. Vì sao Grundy của tổng bằng chính XOR?

Hai lập luận trên đã đủ để xác định thắng/thua. Để thấy công thức còn cho đúng **toàn bộ giá trị Grundy**, có thể xét quy nạp theo chiều dài ván chơi còn lại.

Giả sử các trạng thái kế tiếp của tổng đã được tính đúng bằng XOR:

- Không trạng thái kế tiếp nào có XOR bằng `X`, vì chỉ một thành phần đổi sang một Grundy khác.
- Với mọi `r < X`, xét bit cao nhất mà `r` và `X` khác nhau. Ở bit đó, `X` là 1 còn `r` là 0. Chọn thành phần `gi` có bit đó bằng 1 và đặt `target = gi XOR X XOR r`.
- Khi ấy `target < gi`, nên có nước đi tới Grundy này; XOR của tổng mới bằng `r`.

Như vậy các Grundy kế tiếp chứa mọi số từ 0 đến `X - 1` và không chứa `X`. Mex của chúng đúng bằng `X`.

## 5. Ví dụ xuyên suốt: mỗi lượt lấy 1, 3 hoặc 4 viên

Có nhiều đống đá. Một lượt chọn đúng một đống, rồi lấy một lượng thuộc tập `{1, 3, 4}`, không được lấy quá số đá của đống.

Với một đống có `n` viên:

```text
g(0) = 0

g(n) = mex({g(n - d) | d thuộc {1, 3, 4} và d <= n})
```

Bảng nhỏ:

| n | Tập Grundy có thể đi tới | g(n) |
|---:|---|---:|
| 0 | rỗng | 0 |
| 1 | {0} | 1 |
| 2 | {1} | 0 |
| 3 | {0} | 1 |
| 4 | {0, 1} | 2 |
| 5 | {0, 1, 2} | 3 |
| 6 | {0, 1, 3} | 2 |
| 7 | {1, 2} | 0 |
| 8 | {0, 2, 3} | 1 |
| 9 | {1, 2, 3} | 0 |
| 10 | {0, 2} | 1 |

Ví dụ, từ `n = 6` ta có thể đến:

- `5` viên, Grundy 3;
- `3` viên, Grundy 1;
- `2` viên, Grundy 0.

Vì thế `g(6) = mex({3, 1, 0}) = 2`.

Lưu ý: số đá luôn giảm nhưng Grundy có thể tăng. Nước đi từ 6 xuống 5 viên đổi Grundy từ 2 lên 3.

### 5.1. Một tổng là thế thua

Với hai đống `4` và `6` viên:

```text
g(4) XOR g(6) = 2 XOR 2 = 0
```

Người đi trước thua nếu đối phương tối ưu, dù từng đống riêng lẻ đều là thế thắng.

Nếu XOR trực tiếp số đá thì `4 XOR 6 = 2`, dẫn đến kết luận sai. Công thức XOR số đá chỉ đúng với Nim thông thường, nơi có thể lấy bất kỳ số dương viên nào từ một đống và do đó `g(n) = n`.

### 5.2. Một tổng là thế thắng và nước đi cụ thể

Xét ba đống:

```text
Số đá:     6   9   10
Grundy:    2   0    1

X = 2 XOR 0 XOR 1 = 3
```

Bit 1 cao nhất của `X = 3` là bit có giá trị 2. Đống thứ nhất có Grundy 2 chứa bit đó.

```text
target = 2 XOR 3 = 1
```

Từ đống 6 viên, lấy 3 viên để còn 3 viên, mà `g(3) = 1`. Tổng mới:

```text
g(3) XOR g(9) XOR g(10)
= 1 XOR 0 XOR 1
= 0
```

Vậy nước đi thắng là **chọn đống thứ nhất, lấy 3 viên**.

Ta không lấy “3 viên vì XOR bằng 3”. Lượng lấy được suy ra bằng cách tìm một trạng thái kế tiếp có Grundy đích.

## 6. Từ phân tích ràng buộc đến thuật toán

Giả sử đề bài cho:

- `1 <= k <= 200000` đống;
- `0 <= a[i] <= 1000000`;
- mỗi lượt lấy 1, 3 hoặc 4 viên từ đúng một đống;
- cần in người thắng và, nếu người đi trước thắng, một nước đi thắng.

Đặt `M = max(a[i])`.

Không nên duyệt trạng thái toàn bàn `(a[1], ..., a[k])`: số tổ hợp có thể quá lớn. Thay vào đó:

1. Quy hoạch động `g[0..M]` cho **một đống**.
2. Tính `X = XOR g[a[i]]`.
3. Nếu `X = 0`, báo người thứ hai thắng.
4. Nếu `X != 0`, duyệt các nước đi hợp lệ và tìm nước làm tổng mới bằng 0.

Một trạng thái một đống có nhiều nhất ba nước đi, nên Grundy không vượt quá 3: mex của một tập có nhiều nhất ba phần tử không thể lớn hơn 3.

Do đó:

- Tính bảng Grundy: `O(3M)`.
- Tính XOR: `O(k)`.
- Tìm một nước đi thắng: tối đa `O(3k)`.
- Tổng thời gian: `O(M + k)` vì số lượng lấy cho phép là hằng số.
- Bộ nhớ: `O(M + k)` để lưu bảng Grundy và các đống.

Chỉ xây một bảng dùng chung, không tính lại cho từng đống có cùng luật.

Nếu tập lượng lấy có `D` phần tử, cách làm tương tự có thời gian `O(MD + kD)` với phép tính mex tuyến tính theo `D`. Không được giữ kết luận tuyến tính theo `M` khi `D` cũng lớn.

### Hai cách tìm nước đi thắng

**Cách A: duyệt nước đi và kiểm tra XOR mới.** Dễ cài đặt, phù hợp khi mỗi thành phần có ít nước đi:

```text
với mỗi thành phần i:
    với mỗi trạng thái kế tiếp t hợp lệ:
        nếu X XOR g(si) XOR g(t) bằng 0:
            chọn nước đi si -> t
```

**Cách B: chọn thành phần bằng bit cao nhất.** Tìm một `i` thỏa `(g(si) XOR X) < g(si)`, rồi tìm nước đi tới Grundy đích đó.

Cách B chỉ rõ thành phần cần sửa, nhưng không tự giải quyết việc tìm trạng thái đích. Với đồ thị lớn, có thể cần lưu một nước đi đại diện cho các Grundy đích trong quá trình quy hoạch động.

## 7. Cài đặt C++17 hoàn chỉnh

Quy ước vào/ra cho ví dụ:

- Dòng đầu chứa `k`.
- Dòng thứ hai chứa `k` số đá.
- In `SECOND` nếu người đi trước thua.
- Nếu người đi trước thắng, in `FIRST`, rồi in chỉ số đống từ 1 và số viên lấy.

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int k;
    cin >> k;

    vector<int> a(k);
    int M = 0;
    for (int &x : a) {
        cin >> x;
        M = max(M, x);
    }

    const array<int, 3> take = {1, 3, 4};
    vector<int> grundy(M + 1, 0);

    for (int n = 1; n <= M; ++n) {
        bool seen[4] = {false, false, false, false};

        for (int d : take) {
            if (d <= n) {
                seen[grundy[n - d]] = true;
            }
        }

        int value = 0;
        while (value < 4 && seen[value]) {
            ++value;
        }
        // Co nhieu nhat 3 trang thai ke tiep, nen value <= 3.
        grundy[n] = value;
    }

    int total = 0;
    for (int x : a) {
        total ^= grundy[x];
    }

    if (total == 0) {
        cout << "SECOND\n";
        return 0;
    }

    for (int i = 0; i < k; ++i) {
        for (int d : take) {
            if (d > a[i]) continue;

            int nextTotal =
                total ^ grundy[a[i]] ^ grundy[a[i] - d];

            if (nextTotal == 0) {
                cout << "FIRST\n";
                cout << i + 1 << ' ' << d << '\n';
                return 0;
            }
        }
    }

    // Khong the den day neu luat va bang Grundy dung.
    assert(false);
}
```

Ví dụ đầu vào:

```text
3
6 9 10
```

Đầu ra của chương trình:

```text
FIRST
1 3
```

Một bài chấm tự động cụ thể có thể chỉ yêu cầu tên người thắng, hoặc quy định cách in khác. Khi nộp bài, giữ nguyên logic nhưng phải tuân theo đúng định dạng của đề.

## 8. Tự tạo ca kiểm thử có mục tiêu

### 8.1. Các ca nhỏ cần biết trước đáp án

Mỗi dòng dưới đây là một ván độc lập, không cộng dồn các đống giữa các dòng.

| Các đống | Dãy Grundy | XOR | Kết quả |
|---|---|---:|---|
| [0] | [0] | 0 | SECOND, không còn nước đi |
| [2] | [0] | 0 | SECOND, vẫn có nước đi nhưng là thế thua |
| [1] | [1] | 1 | FIRST, lấy 1 viên |
| [1, 1] | [1, 1] | 0 | SECOND |
| [4, 6] | [2, 2] | 0 | SECOND |
| [4, 5] | [2, 3] | 1 | FIRST, lấy 1 viên ở đống thứ hai |
| [6, 9, 10] | [2, 0, 1] | 3 | FIRST, lấy 3 viên ở đống thứ nhất |

Ca `[2]` phân biệt rõ “thua” với “hết nước đi”. Ca `[4, 6]` phát hiện lỗi XOR số đá. Ca `[4, 5]` phát hiện lối suy luận sai “hai thành phần thắng thì tổng thua”.

### 8.2. Các tính chất để tự kiểm tra

Có thể dùng những tính chất sau khi viết bộ kiểm thử riêng:

- Hoán vị các đống không đổi kết quả thắng/thua.
- Thêm một đống rỗng không đổi XOR.
- Thêm hai đống giống nhau không đổi XOR vì hai Grundy bằng nhau triệt tiêu.
- Nếu chương trình in nước đi thắng, nước đó phải hợp lệ và XOR sau nước đi phải bằng 0.
- Với trạng thái có XOR 0, mọi nước đi hợp lệ phải tạo XOR khác 0.
- Với số đống và số đá rất nhỏ, có thể viết một bộ giải vét cạn toàn trạng thái để đối chiếu cách ghép XOR.

Bộ giải vét cạn độc lập có thể chỉ lưu thắng/thua cho **toàn bộ bàn nhỏ**: một trạng thái thắng nếu có nước đi sang trạng thái thua. Điều này không mâu thuẫn với việc cần Grundy để ghép các thành phần; ở đây ta đang giải trực tiếp cả bàn để kiểm chứng.

Để kiểm tra giới hạn, dùng thêm nhiều đống bằng 0, nhiều đống trùng nhau, đống lớn nhất bằng `1000000`, và `k` bằng `200000`. Những ca này kiểm tra kích thước mảng và độ phức tạp, không thay thế các ca nhỏ có đáp án rõ ràng.

### 8.3. Đọc phản hồi từ hệ thống chấm

- **Wrong Answer:** kiểm tra điều kiện áp dụng, cách tính mex, có dùng `g(a[i])` thay vì `a[i]` không, và định dạng người thắng.
- **Runtime Error:** kiểm tra truy cập `n - d` khi âm, kích thước mảng đánh dấu mex, và đệ quy quá sâu nếu dùng DFS.
- **Time Limit Exceeded:** kiểm tra có duyệt tích trạng thái toàn bàn hoặc tính lại cùng bảng Grundy cho từng đống không.
- **Memory Limit Exceeded:** kiểm tra có lưu tất cả tổ hợp đống hoặc tạo bảng riêng cho từng thành phần dù chúng dùng cùng luật không.

Phản hồi từ hệ thống chấm là dấu hiệu để khoanh vùng, không tự chỉ ra lỗi duy nhất.

## 9. Những nhầm lẫn quan trọng

### XOR trạng thái thay vì XOR Grundy

Chỉ XOR số đá nếu đã chứng minh `g(n) = n`. Đây là tính chất của Nim thông thường, không phải của mọi trò lấy đá.

### Thay XOR bằng tổng hoặc đếm số thành phần thắng

`2 XOR 2 = 0`, còn `2 + 2 = 4`. Giá trị tổng và số thành phần thắng không bảo toàn thông tin từng bit cần cho chiến lược.

### Nghĩ rằng Grundy phải giảm sau mọi nước đi

Chỉ tài nguyên bảo đảm kết thúc phải giảm theo mô hình đã chọn. Grundy có thể tăng, như nước đi 6 → 5 viên ở ví dụ. Điều định nghĩa mex bảo đảm là **không đi tới cùng Grundy**, và **có thể đi tới mọi Grundy nhỏ hơn giá trị hiện tại**.

### Dùng XOR bằng 0 như dấu hiệu kết thúc

XOR bằng 0 là thế thua với lối chơi tối ưu, không phải điều kiện dừng ván. Vẫn phải xác định nước đi hợp lệ theo luật thật.

### Áp dụng nguyên xi cho misère hoặc trò có tài nguyên chung

Thay đổi điều kiện thua hay thêm ràng buộc toàn cục có thể làm công thức không còn đúng. Phải mô hình hóa lại trước khi viết code.

## 10. Bài tập tự đối chiếu

Giữ nguyên luật lấy 1, 3 hoặc 4 viên.

1. Với các đống `[5, 6, 8]`, người đi trước thắng hay thua?
2. Với `[4, 5, 7]`, hãy tìm một nước đi thắng.
3. Thêm hai đống 6 viên vào một bàn bất kỳ có đổi XOR của bàn không?
4. Với một bàn đang có XOR bằng 0, có nên chọn một đống riêng lẻ đang thắng rồi “đưa đống đó về thua” không?

### Lời giải đối chiếu

1. Các Grundy là `[3, 2, 1]`; `3 XOR 2 XOR 1 = 0`. Người đi trước thua khi đối phương tối ưu.
2. Các Grundy là `[2, 3, 0]`, tổng bằng 1. Lấy 1 viên ở đống thứ hai: nó từ 5 xuống 4 viên, Grundy từ 3 xuống 2. Tổng mới là `2 XOR 2 XOR 0 = 0`.
3. Không. Hai đống mới đóng góp `g(6) XOR g(6) = 2 XOR 2 = 0`.
4. Không có nước đi nào giữ tổng bằng 0. Một đống chuyển về Grundy 0 không bảo đảm toàn bàn trở thành thế thua cho đối phương; cần xét XOR của tất cả thành phần.

## Tóm tắt

Với tổng độc lập của các trò chơi impartial, kết thúc hữu hạn và theo normal play:

```text
Grundy toàn bàn = XOR các Grundy thành phần

XOR = 0  → người đang đi thua nếu hai bên tối ưu
XOR != 0 → có nước đi đưa XOR về 0
```

Quy trình giải bài là: **kiểm tra tính độc lập → tính Grundy từng loại trạng thái → XOR → tìm nước đi về 0 nếu cần → kiểm thử cả luật và giới hạn**. Phần tiết kiệm lớn nhất là không phải duyệt tích trạng thái của toàn bàn.
