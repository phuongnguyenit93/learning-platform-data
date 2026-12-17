# Tính mex và giá trị Sprague–Grundy trong điều kiện phù hợp

## 1. Khi nào cần một số thay cho nhãn thắng/thua?

Trong bài toán trò chơi, quy hoạch động `win[s]` cho biết người sắp đi ở trạng thái `s` có chiến thuật thắng hay không. Tuy nhiên, nếu đề cho nhiều trò chơi độc lập và mỗi lượt được chọn một trò để đi, chỉ biết từng trò thắng hay thua là chưa đủ để kết hợp chúng.

Giá trị Sprague–Grundy, viết tắt là SG hoặc `g(s)`, gán cho mỗi trạng thái một số nguyên không âm. Với các điều kiện phù hợp:

- Một trạng thái riêng lẻ là thế thua khi và chỉ khi `g(s) = 0`.
- Với nhiều thành phần độc lập, giá trị của toàn bộ trạng thái bằng XOR các giá trị SG.
- Từ một trạng thái có XOR khác `0`, ta có thể tìm một nước đi đưa XOR về `0`.

Mục tiêu trong lập trình thi đấu là xác định đúng mô hình, sinh đủ nước đi, tính mex trong giới hạn thời gian và bộ nhớ, rồi kiểm tra cả kết quả thắng/thua lẫn nước đi được dựng.

## 2. Kiểm tra điều kiện trước khi áp dụng

Bài này xét trò chơi thỏa tất cả các điều kiện sau:

| Điều kiện | Ý nghĩa cần kiểm tra trong đề |
|---|---|
| Hai người luân phiên | Mỗi lượt có đúng một người thực hiện một nước đi. |
| Thông tin đầy đủ, không có ngẫu nhiên | Trạng thái hiện tại và các nước đi hợp lệ đều được xác định. |
| Vô tư, hay impartial | Tại cùng một trạng thái, hai người có cùng tập nước đi hợp lệ; luật không phụ thuộc danh tính người chơi. |
| Luật normal play | Người không còn nước đi hợp lệ sẽ thua. |
| Trò chơi kết thúc | Không tồn tại chuỗi nước đi vô hạn. Trong mô hình hữu hạn đang xét, đồ thị trạng thái phải không có chu trình. |

Ví dụ: một đống có `n` viên, mỗi lượt được lấy `1`, `3` hoặc `4` viên nếu còn đủ. Số viên giảm sau mỗi lượt, hai người có cùng lựa chọn và người gặp đống rỗng thua. Đây là mô hình phù hợp.

Các trường hợp không được dùng máy móc công thức trong bài:

- **Misère:** người lấy viên cuối cùng thua. Trạng thái không còn nước đi không còn là thế thua theo quy ước normal play.
- **Trò chơi thiên vị:** hai người có các loại nước đi khác nhau, như một người chỉ đi ngang còn người kia chỉ đi dọc.
- **Có chu trình và có thể hòa:** đệ quy SG thông thường không tự giải quyết được vòng lặp.
- **Tối ưu điểm số, có bốc thăm hoặc thông tin ẩn:** mục tiêu và mô hình không còn là trò chơi thắng/thua đang xét.

Một biến `visited` chỉ giúp phát hiện hoặc tránh lặp trong chương trình, không biến một trò chơi có chu trình thành trò chơi hợp lệ cho SG. Nếu luật có một bộ đếm giảm dần làm trò chơi luôn kết thúc, phải đưa bộ đếm đó vào trạng thái khi nó ảnh hưởng đến nước đi.

## 3. Mex: số nguyên không âm nhỏ nhất còn thiếu

Với một tập hữu hạn số nguyên không âm `S`, định nghĩa:

\[
\operatorname{mex}(S)=\min\{x\in\mathbb{Z}_{\ge 0}:x\notin S\}.
\]

Mex là viết tắt của *minimum excluded value*.

| Tập `S` | `mex(S)` | Giải thích |
|---|---:|---|
| `∅` | `0` | Chưa có số nào, nên thiếu `0`. |
| `{1, 2, 4}` | `0` | Có nhiều số nhưng không có `0`. |
| `{0}` | `1` | `0` đã có, `1` chưa có. |
| `{0, 1, 3}` | `2` | `0`, `1` đã có; số thiếu đầu tiên là `2`. |
| `{0, 1, 2, 3}` | `4` | Đã đủ các số từ `0` đến `3`. |

Số lần xuất hiện không ảnh hưởng: mex của danh sách `0, 1, 1, 3` vẫn là `2`.

### Giới hạn quan trọng khi cài đặt

Nếu có `d` phần tử trong danh sách đầu vào, kể cả phần tử trùng, thì:

\[
0\le \operatorname{mex}(S)\le d.
\]

Để mex lớn hơn `d`, tập phải chứa cả `d + 1` số khác nhau `0, 1, ..., d`, điều không thể có với chỉ `d` phần tử.

Vì vậy, chỉ cần một mảng đánh dấu `seen[0..d]`. Các giá trị lớn hơn `d` không thể ảnh hưởng đến mex và có thể bỏ qua:

```text
mex(values):
    d = số phần tử của values
    seen[0..d] = false
    for x in values:
        if 0 <= x <= d:
            seen[x] = true
    answer = 0
    while seen[answer]:
        answer += 1
    return answer
```

Với tiền điều kiện trên, luôn có một ô chưa được đánh dấu trong đoạn `0..d`, nên vòng lặp dừng trong mảng. Thời gian và bộ nhớ phụ đều là `O(d)`.

## 4. Định nghĩa giá trị Sprague–Grundy

Gọi `Next(s)` là tập các trạng thái có thể đi tới từ `s` bằng **đúng một nước đi hợp lệ**. Khi đó:

\[
g(s)=\operatorname{mex}\bigl(\{g(t):t\in Next(s)\}\bigr).
\]

Nếu `s` không có nước đi thì:

\[
g(s)=\operatorname{mex}(\varnothing)=0.
\]

Cần phân biệt hai phép toán:

- **Mex** kết hợp các lựa chọn nước đi từ cùng một trạng thái.
- **XOR** kết hợp các thành phần trò chơi độc lập đang cùng tồn tại.

Không lấy XOR tất cả trạng thái kế tiếp để thay cho mex. Các trạng thái kế tiếp là những lựa chọn loại trừ nhau, không phải các trò chơi được chơi đồng thời.

### Hai tính chất trực tiếp từ mex

Nếu `g(s) = k` thì:

1. Không có nước đi từ `s` tới trạng thái có giá trị đúng bằng `k`.
2. Với mỗi số `h` thỏa `0 ≤ h < k`, có ít nhất một nước đi tới trạng thái có giá trị `h`.

Tính chất thứ hai không khẳng định rằng có thể đi tới mọi số lớn hơn `k`. Một số giá trị lớn hơn vẫn có thể xuất hiện trong các lựa chọn, nhưng điều đó không làm thay đổi mex.

### Vì sao SG bằng 0 tương ứng thế thua?

Do trò chơi kết thúc, có thể suy luận từ các trạng thái cuối ngược lên:

- Nếu `g(s) = 0`, không có trạng thái kế tiếp nào có SG bằng `0`. Mọi nước đi đều trao cho đối thủ một thế thắng.
- Nếu `g(s) > 0`, tập giá trị kế tiếp phải chứa `0`. Người đang đi có thể chuyển sang một thế thua cho đối thủ.

Đây cũng là công thức quy hoạch động thắng/thua quen thuộc, nhưng SG lưu nhiều thông tin hơn một biến Boolean.

## 5. Ví dụ đầy đủ: được lấy 1, 3 hoặc 4 viên

Trạng thái một đống được mô tả chỉ bằng số viên `n`. Các nước đi là:

\[
n\to n-1,\quad n\to n-3,\quad n\to n-4,
\]

chỉ giữ những nước không làm số viên âm. Do đó:

\[
g(0)=0,
\qquad
g(n)=\operatorname{mex}\{g(n-d):d\in\{1,3,4\},\ d\le n\}.
\]

Tính theo thứ tự `n` tăng dần:

| `n` | Các giá trị SG có thể đi tới, đã bỏ trùng | `g(n)` | Kết luận cho một đống |
|---:|---|---:|---|
| 0 | `∅` | 0 | Thua |
| 1 | `{0}` | 1 | Thắng |
| 2 | `{1}` | 0 | Thua |
| 3 | `{0}` | 1 | Thắng |
| 4 | `{0, 1}` | 2 | Thắng |
| 5 | `{0, 1, 2}` | 3 | Thắng |
| 6 | `{0, 1, 3}` | 2 | Thắng |
| 7 | `{1, 2}` | 0 | Thua |
| 8 | `{0, 2, 3}` | 1 | Thắng |
| 9 | `{1, 2, 3}` | 0 | Thua |
| 10 | `{0, 2}` | 1 | Thắng |

Hai hàng đáng chú ý:

- `n = 5`: đi tới `4`, `2`, `1`, có SG lần lượt là `2`, `0`, `1`. Có đủ `0`, `1`, `2`, nên mex là `3`.
- `n = 7`: đi tới `6`, `4`, `3`, có SG là `2`, `2`, `1`. Dù có ba nước đi, chỉ có hai giá trị khác nhau; thiếu `0`, nên SG bằng `0`.

Ở đây luôn có không quá ba nước đi, nên mọi `g(n)` thuộc đoạn `0..3`. Không được suy ra `g(n) = n`: điều đó đúng cho một đống Nim với quyền lấy số viên dương tùy ý, không đúng cho mọi luật lấy viên.

Cũng không nên đoán công thức tuần hoàn chỉ từ một bảng ngắn rồi áp dụng cho `n` rất lớn. Nếu giới hạn không cho phép tính tuần tự, cần một chứng minh phù hợp với bộ nước đi và trạng thái của đề.

## 6. Kết hợp các thành phần độc lập bằng XOR

Giả sử trạng thái gồm `s₁, s₂, ..., sₖ`. Muốn dùng định lý tổng Sprague–Grundy, phải kiểm tra thêm:

1. Mỗi lượt chọn đúng một thành phần và thực hiện đúng một nước đi trong thành phần đó.
2. Nước đi không thay đổi trạng thái hoặc tập nước đi của các thành phần còn lại.
3. Không có tài nguyên hay điều kiện toàn cục làm các thành phần phụ thuộc nhau.
4. Toàn bộ trò chơi vẫn tuân theo normal play.

Khi đó:

\[
G=g(s_1)\oplus g(s_2)\oplus\cdots\oplus g(s_k),
\]

với `⊕` là XOR theo bit. Người sắp đi thắng khi và chỉ khi `G ≠ 0`.

Ví dụ, nhiều đống cùng dùng luật lấy `1`, `3`, `4` viên là các thành phần độc lập nếu người chơi chọn đúng một đống trong mỗi lượt. Ngược lại, nếu mỗi lượt được lấy đồng thời ở hai đống, hoặc tất cả đống dùng chung một số lần lấy đặc biệt, không thể áp dụng trực tiếp phép XOR này.

### SG là giá trị tương đương, không phải số nước đi

Định lý Sprague–Grundy cho biết một trạng thái có SG bằng `k` tương đương với một đống Nim `k` viên khi ghép với các trò chơi phù hợp khác. Điều này không có nghĩa trạng thái gốc có đúng `k` nước đi, kéo dài `k` lượt, hoặc chứa `k` viên.

Ví dụ `g(5) = 3` trong luật lấy `1`, `3`, `4`, dù đống thực tế có năm viên.

### Không được chỉ đếm số thành phần thắng

Một đống kích thước `4` và một đống kích thước `6` đều có SG bằng `2`. Tổng của chúng là:

\[
2\oplus 2=0,
\]

nên người đi trước thua.

Trong khi đó, các đống kích thước `4` và `5` cũng đều là thế thắng riêng lẻ, nhưng:

\[
2\oplus 3=1\ne0,
\]

nên tổng lại là thế thắng. Cùng có hai thành phần thắng nhưng kết quả khác nhau. Nhãn thắng/thua không đủ để ghép trò chơi.

## 7. Vì sao XOR cho chiến thuật thắng?

Lập luận sau giải thích cả phép kiểm tra kết quả lẫn cách dựng nước đi.

### Trường hợp tổng bằng 0

Một nước đi chỉ đổi một thành phần từ giá trị `a` sang `b`. Theo tính chất mex, `a ≠ b`. Giá trị mới của toàn bộ trò chơi là:

\[
G'=0\oplus a\oplus b=a\oplus b\ne0.
\]

Vậy từ tổng bằng `0`, mọi nước đi đều đưa đối thủ sang tổng khác `0`.

### Trường hợp tổng khác 0

Gọi `p` là vị trí bit `1` cao nhất của `G`. Có ít nhất một thành phần với giá trị `a` có bit `p` bằng `1`, vì XOR tại bit đó đang bằng `1`.

Đặt:

\[
b=a\oplus G.
\]

Các bit cao hơn `p` không đổi, còn bit `p` của `a` đổi từ `1` thành `0`, nên `b < a`. Theo tính chất mex, thành phần đó có một nước đi tới giá trị `b`. Sau nước đi:

\[
G'=G\oplus a\oplus b=0.
\]

Kết hợp với việc trò chơi luôn kết thúc, chiến thuật liên tục trả tổng về `0` buộc đối thủ là người đầu tiên không còn nước đi.

### Tìm nước đi trên trạng thái thật

Công thức cho giá trị đích không thay thế việc sinh nước đi hợp lệ. Ta vẫn phải tìm một trạng thái kế tiếp có đúng SG cần thiết:

```text
G = XOR SG của tất cả thành phần
nếu G == 0:
    không có nước đi bảo đảm thắng khi đối thủ chơi tối ưu
ngược lại:
    duyệt từng thành phần i:
        target = g(s[i]) XOR G
        duyệt các nước đi hợp lệ s[i] -> t:
            nếu g(t) == target:
                chọn nước đi này
                dừng
```

Định lý bảo đảm tồn tại ít nhất một nước đi được tìm thấy khi `G ≠ 0`. Không phải mọi thành phần đều có thể đạt giá trị đích của nó.

Với ba đống `4, 5, 7`, ta có `G = 2 XOR 3 XOR 0 = 1`. Chọn đống thứ hai, lấy một viên để `5 → 4`. Giá trị mới là `2 XOR 2 XOR 0 = 0`.

## 8. Chọn thứ tự và cách tính theo ràng buộc

### Trạng thái có đại lượng giảm dần

Nếu mỗi nước đi giảm số viên, độ dài hoặc một đại lượng nguyên không âm, hãy dùng đại lượng đó để sắp thứ tự tính. Bài lấy viên ở trên tính `g(0), g(1), ..., g(N)` vì mỗi trạng thái chỉ phụ thuộc số nhỏ hơn.

Với tối đa `r` lựa chọn mỗi trạng thái, cách đánh dấu mex theo số lựa chọn có thời gian `O(Nr)`. Cần tính cả chi phí sinh các lựa chọn; một công thức mex ngắn không làm giảm chi phí duyệt hàng triệu nước đi.

### Đồ thị trạng thái cho sẵn là DAG

Nếu cạnh `u → v` nghĩa là từ `u` đi tới `v`, cần tính SG của `v` trước SG của `u`. Có thể:

1. Sắp xếp topo đồ thị.
2. Duyệt thứ tự topo theo chiều ngược lại.
3. Với mỗi đỉnh, lấy mex các SG của đỉnh kề theo cạnh đi ra.

```text
order = thứ tự topo của đồ thị
nếu không lấy được đủ tất cả đỉnh:
    đồ thị có chu trình; không dùng trực tiếp cách tính này

for u in reverse(order):
    values = [g(v) với mọi cạnh u -> v]
    g(u) = mex(values)
```

Nếu có `V` trạng thái và `E` cạnh, việc duyệt đồ thị và tính mex bằng đánh dấu theo bậc ra tốn `O(V + E)` thời gian. Bộ nhớ lưu đồ thị và giá trị là `O(V + E)`.

Có thể dùng DFS có nhớ trên đồ thị không chu trình, nhưng phải lưu kết quả SG, không chỉ cờ đã thăm. Một đường đi rất sâu còn có thể làm tràn ngăn xếp; DP lặp hoặc topo thường an toàn hơn trong trường hợp đó.

### Khi một nước đi tách thành nhiều trò con

Nếu một nước đi tạo ra các phần thật sự độc lập, giá trị của **lựa chọn đó** là XOR SG các phần. Sau đó mới lấy mex qua các lựa chọn.

Ví dụ một đoạn dài `L`, mỗi lượt bỏ đúng một ô rồi hai đoạn còn lại được chơi độc lập:

\[
g(0)=0,
\qquad
g(L)=\operatorname{mex}\{g(i)\oplus g(L-1-i):0\le i<L\}.
\]

Vòng XOR nằm bên trong vòng mex. Công thức này chỉ đúng nếu luật trên hai đoạn không còn ảnh hưởng lẫn nhau. Cách tính trực tiếp đến độ dài `N` tốn `O(N²)` thời gian, không phải `O(N)` chỉ vì có `N` giá trị SG.

## 9. Bài lập trình mẫu và lời giải C++17

### Đề bài

Có `k` đống, đống thứ `i` có `aᵢ` viên. Hai người luân phiên; mỗi lượt chọn một đống và lấy đúng `1`, `3` hoặc `4` viên, không được lấy quá số viên đang có. Người không đi được thua. Cả hai chơi tối ưu.

Ràng buộc:

- `1 ≤ k ≤ 200000`.
- `0 ≤ aᵢ ≤ 1000000`.

**Đầu vào:** dòng đầu chứa `k`; dòng tiếp theo chứa `k` số `aᵢ`.

**Đầu ra:**

- Nếu người đi trước thua, in `SECOND`.
- Nếu người đi trước thắng, in `FIRST`, rồi ở dòng tiếp theo in chỉ số đống đánh số từ `1` và số viên cần lấy cho một nước đi thắng. Nếu có nhiều đáp án, in bất kỳ đáp án hợp lệ nào.

Ví dụ:

```text
Input
3
4 5 7

Output
FIRST
2 1
```

### Phân tích ràng buộc

Đặt `N = max(aᵢ)`. Chỉ cần tính một bảng SG dùng chung đến `N`, không tính lại cho từng đống.

Mỗi trạng thái có tối đa ba nước đi, nên mex nằm trong `0..3`. Mảng bốn phần tử đủ để đánh dấu. Tính bảng, tính tổng XOR và duyệt tìm một nước đi đều có chi phí phù hợp:

- Thời gian: `O(N + k)` vì số lựa chọn luôn là ba.
- Bộ nhớ: `O(N + k)` để lưu bảng SG và các đống.
- `vector<int>` của bảng và danh sách đống chiếm khoảng `4(N + 1 + k)` byte nếu `int` là 4 byte, khoảng 4,8 MB ở giới hạn lớn nhất, chưa tính phần phụ nhỏ.

Không được giải bằng cách duyệt toàn bộ tổ hợp `(a₁, a₂, ..., aₖ)`: số trạng thái tích có thể cực lớn dù từng đống có công thức chuyển đơn giản.

### Mã nguồn

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int k;
    cin >> k;
    vector<int> a(k);
    int N = 0;
    for (int &x : a) {
        cin >> x;
        N = max(N, x);
    }

    const array<int, 3> moves = {1, 3, 4};
    vector<int> g(N + 1, 0);  // g[0] = 0

    for (int n = 1; n <= N; ++n) {
        array<bool, 4> seen{};
        for (int d : moves) {
            if (d <= n) {
                seen[g[n - d]] = true;
            }
        }

        int value = 0;
        while (value < 4 && seen[value]) {
            ++value;
        }
        // Toi da 3 lua chon, nen mex khong the vuot qua 3.
        g[n] = value;
    }

    int total = 0;
    for (int x : a) {
        total ^= g[x];
    }

    if (total == 0) {
        cout << "SECOND\n";
        return 0;
    }

    for (int i = 0; i < k; ++i) {
        int target = g[a[i]] ^ total;
        for (int d : moves) {
            if (d <= a[i] && g[a[i] - d] == target) {
                cout << "FIRST\n";
                cout << i + 1 << ' ' << d << '\n';
                return 0;
            }
        }
    }

    // Khong the toi day voi dau vao hop le va bang SG dung.
    assert(false);
}
```

Mảng `seen` được tạo lại bằng `false` cho mỗi `n`. Việc truy cập `seen[g[n-d]]` an toàn do quy nạp: `g(0) = 0`, và mex của tối đa ba lựa chọn không vượt quá `3`.

Nếu đổi bộ luật sang nhiều nước đi hơn, phải đổi kích thước mảng mex tương ứng. Không giữ nguyên bốn ô chỉ vì chương trình mẫu dùng bốn ô.

## 10. Tự tạo ca kiểm thử và đọc phản hồi từ hệ thống chấm

### Các ca nhỏ có thể tự đối chiếu

Mỗi hàng sau là một lần chạy độc lập theo cùng định dạng đầu vào:

| Các đống | XOR SG | Kết quả mong đợi |
|---|---:|---|
| `[0]` | `0` | `SECOND`, trạng thái kết thúc ngay. |
| `[0, 0, 0]` | `0` | `SECOND`, kiểm tra nhiều đống rỗng. |
| `[1]` | `1` | `FIRST`; chọn đống `1`, lấy `1`. |
| `[2]` | `0` | `SECOND`; chỉ có thể đưa đối thủ về đống `1`. |
| `[4, 6]` | `2 XOR 2 = 0` | `SECOND`, dù mỗi đống riêng đều thắng. |
| `[4, 5, 7]` | `2 XOR 3 XOR 0 = 1` | `FIRST`; đống `2`, lấy `1` là một đáp án. |
| `[7, 7]` | `0 XOR 0 = 0` | `SECOND`, hai thành phần đều có nước đi nhưng SG bằng `0`. |

Với câu trả lời `FIRST`, đừng chỉ so sánh chuỗi đầu ra với một đáp án mẫu. Có thể có nhiều nước đi thắng. Hãy kiểm tra:

1. Chỉ số đống nằm trong `1..k`.
2. Số lấy thuộc `{1, 3, 4}` và không vượt số viên của đống đó.
3. Sau nước đi, XOR SG của tất cả đống bằng `0`.

### Đối chiếu với vét cạn độc lập

Trên bộ nhỏ, chẳng hạn tối đa ba đống và mỗi đống không quá sáu viên, có thể viết một bộ giải thắng/thua cho toàn bộ bộ trạng thái:

```text
win(state):
    nếu không có nước đi hợp lệ:
        return false
    nếu đã lưu kết quả của state:
        return kết quả đã lưu
    for next_state trong tất cả nước đi hợp lệ:
        nếu win(next_state) == false:
            lưu và return true
    lưu và return false
```

So sánh kết quả này với điều kiện XOR khác `0`. Bộ đối chiếu không dùng SG, nên có thể phát hiện lỗi trong mex, bảng SG hoặc cách ghép các đống. Chỉ dùng vét cạn ở miền nhỏ vì số bộ trạng thái tăng theo tích kích thước các đống.

### Khoanh vùng theo phản hồi chấm

- **Wrong Answer:** kiểm tra lại normal play hay misère, giới hạn nước đi, `g(0)`, việc xóa mảng `seen`, phép XOR thay vì cộng, và chỉ số đống khi in nước đi.
- **Runtime Error:** kiểm tra kích thước mảng mex, truy cập `g[n-d]` khi `d > n`, và độ sâu đệ quy nếu dùng DFS.
- **Time Limit Exceeded:** kiểm tra có tính lại bảng cho từng đống hoặc xét cả tích trạng thái không. Với bài mẫu, chỉ tính một lần tới `max(aᵢ)`.
- **Memory Limit Exceeded:** kiểm tra có lưu toàn bộ đồ thị tích, hay lưu cả danh sách cạnh dù có thể sinh ba nước đi trực tiếp.

Chỉ tối ưu sau khi xác định đúng mô hình. Một chương trình tính XOR rất nhanh vẫn sai nếu các thành phần không độc lập hoặc đề dùng luật người lấy cuối thua.

## 11. Bài tập tự luyện

### Câu hỏi

1. Tính mex của các tập `∅`, `{0, 2, 2, 5}`, `{1, 2, 3}` và `{0, 1, 2}`.
2. Trong luật lấy `1`, `3`, `4`, tự tính `g(11)` và `g(12)` từ bảng đã có.
3. Với hai đống `6` và `8`, người đi trước thắng hay thua? Nếu thắng, tìm một nước đi đưa tổng SG về `0`.
4. Mỗi lượt được chọn một đống và lấy `1`, `3`, `4` viên, nhưng toàn bộ ván chỉ được lấy `4` viên đúng một lần. Có thể giữ nguyên mô hình XOR từng đống chỉ theo số viên không? Vì sao?
5. Một trạng thái có hai lựa chọn: lựa chọn thứ nhất tạo hai trò con độc lập có SG `1` và `2`; lựa chọn thứ hai đi tới trạng thái SG `0`. Tính SG của trạng thái ban đầu.

### Tự đối chiếu

1. Lần lượt là `0`, `1`, `0`, `3`.
2. `g(11) = mex({g(10), g(8), g(7)}) = mex({1, 1, 0}) = 2`. Tương tự `g(12) = mex({g(11), g(9), g(8)}) = mex({2, 0, 1}) = 3`.
3. `g(6) XOR g(8) = 2 XOR 1 = 3`, nên người đi trước thắng. Lấy `4` viên ở đống `8`, biến nó thành `4`; tổng mới là `2 XOR 2 = 0`.
4. Không. Quyền lấy `4` là tài nguyên chung; dùng nó ở một đống làm thay đổi nước đi của các đống khác. Trạng thái toàn cục phải phản ánh quyền còn hay hết, và chưa có cơ sở ghép bằng XOR độc lập như trên.
5. Giá trị lựa chọn thứ nhất là `1 XOR 2 = 3`; lựa chọn thứ hai là `0`. Vậy SG ban đầu bằng `mex({3, 0}) = 1`, không phải `1 XOR 2 XOR 0`.

## 12. Checklist trước khi nộp

- [ ] Trò chơi vô tư, normal play và chắc chắn kết thúc.
- [ ] Trạng thái chứa đủ mọi dữ kiện ảnh hưởng đến nước đi.
- [ ] Danh sách trạng thái kế tiếp đúng với một nước đi hợp lệ.
- [ ] `g(s)` được tính sau mọi trạng thái mà `s` phụ thuộc.
- [ ] Mex bắt đầu tìm từ `0`, xử lý được tập rỗng và bỏ qua giá trị trùng.
- [ ] Mảng đánh dấu được làm sạch đúng cách và có kích thước theo số lựa chọn.
- [ ] Chỉ XOR những thành phần thực sự độc lập.
- [ ] Nếu cần dựng nước đi, nước đi hợp lệ và làm XOR mới bằng `0`.
- [ ] Độ phức tạp tính cả sinh nước đi, không chỉ số trạng thái.
- [ ] Đã đối chiếu các trạng thái nhỏ, biên rỗng và trường hợp hai SG bằng nhau.

**Cốt lõi cần nhớ:** mex dùng để đánh giá các nước đi thay thế nhau; XOR dùng để ghép những trò chơi độc lập. Điều kiện áp dụng quan trọng ngang với công thức.

