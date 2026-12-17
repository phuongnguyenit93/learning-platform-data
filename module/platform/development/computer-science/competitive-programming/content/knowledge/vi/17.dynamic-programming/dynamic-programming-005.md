# Phân tích ba lô 0/1, không giới hạn và có số lượng giới hạn

Ba dạng ba lô thường có dữ liệu gần giống nhau: mỗi loại vật có khối lượng và giá trị, ba lô có sức chứa, cần tối đa tổng giá trị. Khác biệt quyết định là **mỗi loại được lấy bao nhiêu lần**.

- **Ba lô 0/1:** lấy một lần hoặc không lấy.
- **Ba lô không giới hạn:** có thể lấy bao nhiêu bản sao cũng được, miễn vừa sức chứa.
- **Ba lô có số lượng giới hạn:** loại thứ `i` được lấy không quá `b_i` bản sao.

Khác biệt đó xuất hiện trực tiếp trong công thức chuyển và hướng duyệt của bảng một chiều. Chỉ đổi vòng lặp mà không hiểu đang đọc lớp trạng thái nào rất dễ biến bài 0/1 thành bài không giới hạn hoặc dùng quá số lượng cho phép.

Bài học phân tích ba dạng trên bằng cùng một định nghĩa trạng thái, triển khai tách nhị phân cho dạng giới hạn và chỉ ra khi nào phải đổi cách khởi tạo vì đề yêu cầu lấp đầy chính xác.

## 1. Mô hình chung và những giả thiết cần chốt

Có `n` loại vật. Loại `i` có:

- Khối lượng nguyên dương `w_i`.
- Giá trị `v_i`.
- Số lượng tối đa `b_i` nếu thuộc bài có giới hạn.

Ba lô có sức chứa nguyên không âm `W`. Trong mô hình chính của bài:

- Tổng khối lượng được phép **không vượt `W`**.
- Không bắt buộc sử dụng hết sức chứa.
- Được chọn không lấy gì, khi đó giá trị bằng `0`.
- Mỗi vật được lấy nguyên bản sao, không chia nhỏ.
- Giá trị các vật cộng được độc lập với nhau.
- Các khối lượng đều lớn hơn `0`.

Với biến `x_i` là số bản sao loại `i`, mục tiêu là:

\[
\max\sum_{i=1}^{n}x_iv_i
\quad\text{với}\quad
\sum_{i=1}^{n}x_iw_i\le W.
\]

Miền của `x_i` tạo ra ba biến thể:

| Dạng | Miền số lượng |
|---|---|
| 0/1 | `x_i ∈ {0,1}` |
| Không giới hạn | `x_i` là số nguyên không âm |
| Có giới hạn | `0 ≤ x_i ≤ b_i`, nguyên |

Khối lượng dương làm số bản sao có thể dùng bị chặn bởi sức chứa. Nếu bài không giới hạn cho một loại có khối lượng `0` và giá trị dương, mục tiêu có thể tăng vô hạn; đó không còn là bài hữu hạn theo mô hình đang xét.

## 2. Một ví dụ cho thấy ba bài không giống nhau

Cho sức chứa `W=10` và hai loại:

| Loại | Khối lượng | Giá trị | Giới hạn trong bài hữu hạn |
|---|---:|---:|---:|
| A | 2 | 3 | 2 |
| B | 3 | 4 | 1 |

Ba đáp án là:

| Dạng | Một cách chọn tối ưu | Giá trị |
|---|---|---:|
| 0/1 | Một A và một B, khối lượng 5 | 7 |
| Không giới hạn | Năm A, khối lượng 10 | 15 |
| Có giới hạn | Hai A và một B, khối lượng 7 | 10 |

Trong bài có giới hạn, để trống `3` đơn vị sức chứa vẫn là hợp lệ. Không được lấy thêm B chỉ vì nó còn vừa ba lô: số lượng B đã dùng hết.

Các con số `7`, `15`, `10` là đáp án cho ba mô hình độc lập, không phải ba giai đoạn của cùng một bài.

## 3. Trạng thái hai chiều để nhìn rõ các lớp

Đặt:

\[
F_i(c)=\text{giá trị lớn nhất khi chỉ dùng các loại 1..i, tổng khối lượng không vượt }c.
\]

Cơ sở:

\[
F_0(c)=0\quad\text{với mọi }0\le c\le W.
\]

Điều này đúng vì không lấy gì là một phương án hợp lệ với mọi mức sức chứa.

Chỉ số `c` là **giới hạn sức chứa**, không phải khẳng định phương án đã dùng đúng `c` khối lượng. Đây là lý do mọi giá trị cơ sở đều có thể bằng `0`.

Sau khi xử lý xong tất cả loại, đáp án là `F_n(W)`.

Nếu lưu mọi lớp `i`, bảng có kích thước `O(nW)`. Ta thường giảm còn một mảng `dp[c]`, nhưng trước hết phải hiểu công thức cần đọc lớp cũ hay lớp hiện tại.

## 4. Ba lô 0/1: chỉ đọc lớp trước

Với loại `i`, có hai khả năng.

### Không lấy loại i

Giá trị là:

\[
F_{i-1}(c).
\]

### Lấy đúng một bản sao

Nếu `c≥w_i`, phần còn lại chỉ được dùng các loại trước, với sức chứa `c-w_i`:

\[
F_{i-1}(c-w_i)+v_i.
\]

Vì vậy:

\[
F_i(c)=\max\bigl(F_{i-1}(c),F_{i-1}(c-w_i)+v_i\bigr)
\]

khi vật vừa; nếu không vừa thì giữ `F_{i-1}(c)`.

### Nén thành một chiều

```cpp
for (const Item& item : items) {
    for (int c = capacity; c >= item.weight; --c) {
        dp[c] = max(dp[c], dp[c - item.weight] + item.value);
    }
}
```

Đoạn mã giả định `dp[0..capacity]` ban đầu bằng `0`, `Item` có các trường khối lượng và giá trị phù hợp.

**Phải duyệt `c` giảm dần.** Khi xử lý một sức chứa `c`, vị trí nhỏ hơn `c-w_i` chưa được cập nhật ở lượt của loại hiện tại. Nó vẫn chứa `F_{i-1}(c-w_i)`.

Do đó bản sao loại `i` không được lấy lại từ chính kết quả vừa cập nhật của cùng lượt.

### Phản ví dụ nếu duyệt tăng

Một vật có khối lượng `2`, giá trị `3`, sức chứa `4`.

- Tại `c=2`, cập nhật `dp[2]=3`.
- Nếu tiếp tục tăng tới `c=4`, đọc `dp[2]=3` vừa được cập nhật và tạo `dp[4]=6`.

Như vậy đã lấy vật hai lần, trái với 0/1. Đáp án đúng phải là `3`.

### Độ phức tạp

Có `n` lượt loại vật, mỗi lượt nhiều nhất `W` sức chứa:

- Thời gian: `O(nW)`.
- Bộ nhớ DP một chiều: `O(W)`.

## 5. Ba lô không giới hạn: được đọc lại lớp hiện tại

Với loại `i`, có thể không lấy nó hoặc lấy ít nhất một bản sao.

Nếu lấy một bản sao cuối cùng, phần còn lại **vẫn được dùng loại i**. Do đó:

\[
F_i(c)=\max\bigl(F_{i-1}(c),F_i(c-w_i)+v_i\bigr)
\]

khi `c≥w_i`.

Điểm khác biệt là `F_i` ở vế phải, thay vì `F_{i-1}`.

### Nén thành một chiều

```cpp
for (const Item& item : items) {
    for (int c = item.weight; c <= capacity; ++c) {
        dp[c] = max(dp[c], dp[c - item.weight] + item.value);
    }
}
```

**Duyệt `c` tăng dần.** Khi cần `dp[c-w_i]`, trạng thái đó đã được xử lý cho loại hiện tại nếu có thể dùng nó. Nó biểu diễn `F_i(c-w_i)`, cho phép lấy thêm một bản sao.

Với vật `(w=2,v=3)` và `W=4`:

- `dp[2]=3`.
- `dp[4]=dp[2]+3=6`.

Lần tái sử dụng này là đúng với bài không giới hạn.

### Vì sao khối lượng dương quan trọng?

`w_i>0` đảm bảo `c-w_i<c`, nên thứ tự tăng đã có sẵn mọi phụ thuộc của lớp hiện tại. Nếu `w_i=0`, phụ thuộc quay lại chính sức chứa đang tính và phải phân tích lại mô hình.

### Độ phức tạp

- Thời gian: `O(nW)`.
- Bộ nhớ DP một chiều: `O(W)`.

Hai dạng 0/1 và không giới hạn có cùng cận này, nhưng công thức và ý nghĩa cập nhật khác nhau. Cùng độ phức tạp không có nghĩa chúng có thể dùng chung hướng duyệt.

## 6. Ba lô giới hạn: thử số bản sao ở lớp trước

Với loại `i`, chọn `t` bản sao:

\[
0\le t\le\min\left(b_i,\left\lfloor\frac c{w_i}\right\rfloor\right).
\]

Phần còn lại chỉ được dùng các loại trước, nên:

\[
F_i(c)=
\max_t\left(F_{i-1}(c-tw_i)+tv_i\right).
\]

Đây là công thức trực tiếp của ba lô có giới hạn.

Nếu thử mọi `t` tại mọi `c`, số lần xét có thể lớn. Một cận đơn giản theo giới hạn lớn nhất `B` là `O(nW(B+1))`, dù sức chứa có thể làm giảm số lượng thực sự cần thử.

### Có thể duyệt giảm và thử mọi t không?

Có, nếu mọi nguồn `dp[c-tw_i]` với `t≥1` vẫn thuộc lớp trước. Duyệt sức chứa giảm đảm bảo các chỉ số nhỏ hơn chưa được cập nhật cho loại hiện tại.

Tuy nhiên, cách này vẫn thử nhiều số lượng tại mỗi sức chứa và có thể quá chậm.

### Vì sao duyệt tăng không tự giữ được giới hạn b?

Một loại có `w=2`, `v=3`, `b=2`, sức chứa `6`.

Nếu duyệt tăng và dùng nguồn đã cập nhật:

- `dp[2]=3`.
- `dp[4]=6`.
- Tại `c=6`, chỉ cần thử thêm một bản sao từ `dp[4]` cũng tạo `9`.

Tổng đã là ba bản sao, vượt `b=2`, dù vòng thử số lượng cục bộ không vượt `2`.

Giới hạn phải áp dụng cho toàn bộ số bản sao loại hiện tại, không chỉ số được thêm ở một phép chuyển cuối.

## 7. Chặn số lượng vô ích theo sức chứa

Không phương án nào dùng quá:

\[
\left\lfloor\frac W{w_i}\right\rfloor
\]

bản sao loại `i`. Vì vậy có thể thay giới hạn ban đầu bằng:

\[
b'_i=\min\left(b_i,\left\lfloor\frac W{w_i}\right\rfloor\right).
\]

Việc chặn này giữ nguyên tập phương án hợp lệ.

Ví dụ `W=10`, `w_i=3`, `b_i=10^9`. Dù số lượng khai báo rất lớn, chỉ cần quan tâm tối đa `3` bản sao.

Nếu `w_i>W` hoặc `b_i=0`, ta có `b'_i=0` và loại này không đóng góp vật nào cho lời giải.

Đây là bước hữu ích trước khi tách nhóm: nó tránh tạo các gói mà bản thân đã nặng hơn cả ba lô và làm giới hạn số nhóm phụ thuộc vào phần số lượng thực sự dùng được.

## 8. Tách nhị phân để chuyển thành các gói 0/1

Thay `b'_i` bản sao cùng loại bằng một số gói. Gói chứa `t` bản sao có:

\[
weight=t w_i,
\qquad value=t v_i.
\]

Mỗi gói được chọn tối đa một lần, nên xử lý như vật 0/1.

Cách tách:

```text
remaining = b'_i
block = 1
trong khi remaining > 0:
    take = min(block, remaining)
    tạo gói chứa take bản sao
    remaining -= take
    block *= 2
```

Với `b'_i=13`, các nhóm là:

\[
1,2,4,6.
\]

Tổng số bản sao trong các nhóm bằng `13`. Một số lượng cần lấy có thể biểu diễn bằng cách chọn các nhóm phù hợp:

- `5=1+4`.
- `8=2+6`.
- `10=4+6`.
- `13=1+2+4+6`.

### Chứng minh biểu diễn đủ mọi số lượng

Giả sử những nhóm đã tạo biểu diễn được mọi số lượng từ `0` đến `S`. Nếu nhóm tiếp theo có kích thước `g≤S+1`, thì:

- Không lấy nhóm mới: tạo được `0..S`.
- Lấy nhóm mới: tạo được `g..g+S`.

Hai khoảng không có lỗ hổng vì `g≤S+1`. Vậy biểu diễn được mọi số từ `0` tới `S+g`.

Các nhóm lũy thừa `1,2,4,...` thỏa đúng điều kiện này. Nhóm dư cuối không lớn hơn lũy thừa kế tiếp, nên cũng thỏa.

Sau khi tổng nhóm bằng `b'_i`, mọi số lượng `0..b'_i` đều tạo được. Đồng thời không cách chọn nhóm nào vượt `b'_i` vì tổng tất cả nhóm đã chỉ bằng giới hạn đó.

### Vì sao bảo toàn bài tối ưu?

- Mỗi số lượng hợp lệ của loại gốc biểu diễn được bằng một tập gói.
- Mỗi tập gói tạo ra một số lượng hợp lệ của loại gốc.
- Khối lượng và giá trị của tập gói đúng bằng số lượng đó nhân khối lượng và giá trị đơn vị.

Do đó tập giá trị mục tiêu khả thi không đổi và đáp án cực đại được bảo toàn.

Không cần mỗi số lượng có một biểu diễn gói duy nhất. Ví dụ với nhóm `1,2,4,6`, số `6` có thể lấy nhóm `6` hoặc lấy `2+4`. Sự không duy nhất không ảnh hưởng phép lấy `max`, nhưng là lý do không chuyển nguyên cách này sang bài đếm số cách mà không kiểm tra đếm trùng.

## 9. Hướng duyệt sau khi tách vẫn là giảm dần

Mỗi gói chỉ được dùng một lần, dù loại ban đầu có nhiều bản sao. Vì vậy từng gói được xử lý bằng công thức 0/1:

```cpp
for (int c = capacity; c >= packageWeight; --c) {
    dp[c] = max(dp[c], dp[c - packageWeight] + packageValue);
}
```

Nếu duyệt tăng, một gói có thể được dùng lặp lại và phá giới hạn số lượng ban đầu.

Tách thành các gói không có nghĩa mỗi gói là một loại không giới hạn. Gói là một quyết định chọn hoặc không chọn, đại diện một phần số bản sao đã được chia ra.

### Số nhóm và độ phức tạp

Loại `i` tạo `O(log(b'_i+1))` nhóm; nếu `b'_i=0` thì không tạo nhóm nào.

Gọi tổng số nhóm là:

\[
M=\sum_i O(\log(b'_i+1)).
\]

Khi đó:

- Thời gian xử lý gói: `O(MW)`.
- Bộ nhớ DP: `O(W)`.

Vì `b'_i≤W` khi khối lượng nguyên dương, có cận gộp `O(nW log(W+1))` cho phần xử lý, ngoài chi phí đọc dữ liệu.

Nếu không tách nhị phân mà biến từng bản sao thành một vật 0/1, thời gian là `O(W·Σb'_i)`. Tách nhóm thay số lượng bản sao bằng số nhóm tăng theo logarit.

## 10. Bài toán mẫu cho dạng có giới hạn

Có `n` loại vật. Loại `i` có khối lượng `w_i`, giá trị `v_i` và số lượng tối đa `b_i`. Chọn các vật nguyên bản sao sao cho tổng khối lượng không vượt `W` và tổng giá trị lớn nhất.

Giới hạn:

- `0 ≤ n ≤ 100`.
- `0 ≤ W ≤ 20000`.
- `1 ≤ w_i ≤ 10^9`.
- `0 ≤ v_i ≤ 10^9`.
- `0 ≤ b_i ≤ 10^9`.

Được chọn tập rỗng. Không bắt buộc lấp đầy ba lô.

### Đầu vào và đầu ra

Dòng đầu chứa `n W`. Mỗi dòng tiếp theo chứa `w_i v_i b_i`. In tổng giá trị lớn nhất.

```text
Input
2 10
2 3 2
3 4 1

Output
10
```

Chọn hai vật loại đầu và một vật loại sau, tổng khối lượng `7`, giá trị `10`.

## 11. Cài đặt C++17 tách nhị phân

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, capacity;
    cin >> n >> capacity;

    vector<long long> dp(capacity + 1, 0);

    for (int i = 0; i < n; ++i) {
        int weight;
        long long value, quantity;
        cin >> weight >> value >> quantity;

        long long usefulCount = capacity / weight;
        long long remaining = min(quantity, usefulCount);

        for (long long block = 1; remaining > 0; block *= 2) {
            long long take = min(block, remaining);
            int packageWeight = static_cast<int>(take * weight);
            long long packageValue = take * value;

            for (int c = capacity; c >= packageWeight; --c) {
                dp[c] = max(dp[c], dp[c - packageWeight] + packageValue);
            }

            remaining -= take;
        }
    }

    cout << dp[capacity] << '\n';
    return 0;
}
```

### Các chi tiết gắn với giới hạn

`weight>0` nên phép chia `capacity/weight` hợp lệ. Nếu vật không vừa hoặc số lượng bằng `0`, `remaining=0`, vòng tạo gói không chạy.

Vì `take≤floor(W/weight)`, khối lượng mỗi gói không vượt `W`. Tích được tính với `take` kiểu `long long` rồi mới chuyển sang `int`, phù hợp giới hạn `W≤20000`.

Mỗi phương án dùng nhiều nhất `W` vật đơn vị vì mỗi vật nặng ít nhất `1`. Do đó tổng giá trị không vượt:

\[
W\cdot10^9\le2\cdot10^{13}.
\]

`packageValue` và `dp` cần `long long`. Một bảng `int` có thể tràn dù `W` chỉ bằng `20000`.

Sau bước chặn số lượng, `remaining≤20000`, nên các giá trị `block` sinh trong vòng lặp này nằm xa giới hạn `long long`. Nếu dùng cách tách tương tự với một giới hạn lớn khác mà không chặn, phải kiểm tra cả phép nhân đôi `block` theo giới hạn mới.

### Bộ nhớ và công việc thực hiện

Mã xử lý từng loại ngay khi đọc, không lưu mọi gói. Bộ nhớ là `O(W)`.

Với `n≤100`, mỗi loại có số nhóm theo `log(W+1)`, nên tổng lượt cập nhật có cận theo `nW log(W+1)`. Đây là phân tích bậc tăng trưởng, không phải kết quả benchmark trên một máy cụ thể.

## 12. Nếu đề yêu cầu tổng khối lượng đúng bằng W

Đây là một thay đổi về ý nghĩa trạng thái, không chỉ thay dòng lấy đáp án.

Đặt:

\[
G_i(c)=\text{giá trị lớn nhất với khối lượng đúng bằng }c.
\]

Khi chưa dùng vật nào:

\[
G_0(0)=0,
\qquad
G_0(c)=-\infty\text{ với }c>0.
\]

Những khối lượng chưa tạo được phải khác các khối lượng tạo được với giá trị `0`.

Ví dụ 0/1 một vật `(w=3,v=5)`, `W=4`:

- Không vượt `4`: đáp án là `5`, lấy một vật khối lượng `3`.
- Đúng bằng `4`: không có phương án.

Nếu khởi tạo mọi `dp[c]=0` cho bài đúng khối lượng, trạng thái `dp[1]=0` giả sẽ cho phép lấy vật khối lượng `3` để tạo `dp[4]=5`, dù không có cách tạo phần khối lượng `1` trước đó.

### Mẫu cập nhật 0/1 cho đúng khối lượng

```cpp
const long long NEG = -4000000000000000000LL;
vector<long long> dp(capacity + 1, NEG);
dp[0] = 0;

for (const Item& item : items) {
    for (int c = capacity; c >= item.weight; --c) {
        if (dp[c - item.weight] != NEG) {
            dp[c] = max(dp[c], dp[c - item.weight] + item.value);
        }
    }
}
```

`NEG` phải nằm ngoài mọi kết quả hợp lệ và cần kiểm tra trạng thái nguồn trước khi cộng. Đáp án đúng khối lượng là `dp[W]`; nếu vẫn bằng `NEG`, không thể lấp đầy.

Với không giới hạn, giữ ý nghĩa đúng khối lượng và dấu bất khả thi nhưng đổi hướng sức chứa sang tăng. Với dạng giới hạn tách nhóm, mỗi gói vẫn cập nhật giảm.

Nếu dùng trạng thái đúng khối lượng để giải mục tiêu không vượt `W`, có thể lấy `max(dp[0..W])`. Đó là một cách biểu diễn khác, cần giữ nhất quán với cách khởi tạo và lấy đáp án.

## 13. Một tối ưu khác cho giới hạn: cửa sổ theo phần dư

Tách nhị phân không phải cách duy nhất. Khi cần cận `O(nW)`, có thể biến công thức giới hạn thành bài lấy cực đại trên một cửa sổ trượt.

Với một loại có khối lượng `w`, giá trị `v`, số lượng `b`, xét riêng các sức chứa có cùng phần dư `r` modulo `w`:

\[
c=r+tw.
\]

Công thức là:

\[
F_i(r+tw)
=\max_{0\le k\le\min(b,t)}
\left(F_{i-1}(r+(t-k)w)+kv\right).
\]

Đặt `j=t-k`:

\[
F_i(r+tw)
=tv+\max_{\max(0,t-b)\le j\le t}
\left(F_{i-1}(r+jw)-jv\right).
\]

Đối với mỗi phần dư, ta cần cực đại của một dãy biến đổi trong cửa sổ dài tối đa `b+1`. Một deque đơn điệu có thể duy trì cực đại khi `t` tăng.

Mỗi mức sức chứa được thêm và bỏ khỏi deque nhiều nhất một lần theo cách duy trì phù hợp, nên xử lý một loại có thể tốn `O(W)`, tổng `O(nW)`.

Hai điểm không được bỏ qua:

- Giá trị trong cửa sổ phải lấy từ lớp `F_{i-1}`, không vô tình dùng kết quả mới của `F_i`.
- Chỉ xét các phần dư có sức chứa nằm trong `0..W`; nếu `w>W`, loại vật đó không dùng được và có thể bỏ qua, không lặp tới `w-1` khi `w` rất lớn.

Cách deque cần thêm bất biến cửa sổ và thứ tự cực đại. Mã hoàn chỉnh của bài dùng tách nhị phân để giữ việc kiểm tra giới hạn số lượng trực tiếp; không ghép hai cách tối ưu mà không xác định lại lớp dữ liệu đang đọc.

## 14. Chọn biến thể và đánh giá giới hạn

Một quy trình khi đọc đề:

1. Xác định mỗi loại được dùng `0/1`, không giới hạn hay tối đa một số lượng cho trước.
2. Chốt tổng khối lượng được phép không vượt hay phải đúng bằng sức chứa.
3. Viết định nghĩa trạng thái và cơ sở.
4. Viết công thức hai chiều để biết nguồn nằm ở lớp trước hay lớp hiện tại.
5. Chỉ sau đó nén bộ nhớ và chọn hướng duyệt.
6. Với giới hạn số lượng, tính số bản sao thực sự có thể dùng và số gói sau tách.
7. Kiểm tra cả thời gian lẫn kiểu số của giá trị.

Bảng đối chiếu nhanh:

| Dạng | Nguồn khi thêm một vật hoặc gói | Hướng c một chiều | Cận thông dụng |
|---|---|---|---|
| 0/1 | Lớp trước | Giảm | `O(nW)` |
| Không giới hạn | Cùng lớp hiện tại ở sức chứa nhỏ hơn | Tăng | `O(nW)` |
| Giới hạn thử số lượng | Lớp trước với mọi số bản sao hợp lệ | Cần giữ lớp trước | Phụ thuộc tổng số lượng thử |
| Giới hạn tách nhị phân | Mỗi gói là quyết định 0/1 | Giảm cho từng gói | `O(W·Σlog(b'_i+1))` |
| Giới hạn theo deque | Lớp trước trong cửa sổ theo phần dư | Theo cách duy trì riêng | `O(nW)` |

Các cận theo `W` là **giả đa thức**: chúng phụ thuộc giá trị số của sức chứa, không chỉ số bit cần để ghi nó trong đầu vào.

Nếu `W` rất lớn, như `10^12`, việc có ít loại vật không tự làm mảng `W+1` khả thi. Có thể cần đổi trục DP hoặc chọn một hướng khác dựa trên giới hạn còn lại. Không quyết định dùng DP theo sức chứa chỉ từ việc nhận ra tên bài ba lô.

## 15. Các lỗi dễ làm lẫn ba mô hình

### Duyệt tăng trong 0/1

Đọc lại giá trị đã có loại hiện tại và lấy cùng vật nhiều lần. Ca một vật `(2,3)`, `W=4` phân biệt ngay đáp án `3` với `6`.

### Duyệt giảm trong không giới hạn

Nguồn vẫn ở lớp trước, nên mỗi loại chỉ được dùng một lần trong lượt đó. Chương trình vô tình giải dạng 0/1.

### Chỉ giới hạn số lượng ở một lần chuyển

Nếu nguồn đã chứa nhiều bản sao loại hiện tại, thử thêm không quá `b` bản sao vẫn có thể làm tổng số lượng vượt `b`.

### Tách dư nhưng làm tổng nhóm vượt số lượng

Với `b=13`, không thể lấy các nhóm `1,2,4,8` như bốn gói độc lập vì tổng là `15`. Cần lấy phần dư cuối `6` sau các nhóm `1,2,4`.

### Xử lý gói bằng vòng tăng

Mỗi gói khi đó có thể bị lấy nhiều lần. Việc loại gốc có nhiều bản sao không cho phép lặp lại một gói đã đại diện một phần số lượng hữu hạn.

### Khởi tạo 0 cho bài đúng khối lượng

Tạo ra các khối lượng giả được xem như đã có giá trị `0`. Cần phân biệt không tới được với đạt được nhưng giá trị bằng `0`.

### Cố lấp đầy khi đề chỉ yêu cầu không vượt

Một phương án tốt có thể để trống. Trong ví dụ giới hạn có sức chứa `10`, phương án tối ưu dùng khối lượng `7`, giá trị `10`.

### Chỉ dùng int vì khối lượng nhỏ

Giá trị tối ưu có thể vượt 32 bit. Khối lượng, số lượng và tổng giá trị là các miền số cần đánh giá riêng.

### Dùng tách nhóm để đếm cách mà không xét trùng biểu diễn

Một số lượng có thể có nhiều cách chọn nhóm. Tách nhị phân bảo toàn tính khả thi và cực đại, không tự bảo toàn số cách chọn vật của bài gốc.

## 16. Ca kiểm tra để tự đối chiếu

### Phân biệt 0/1 và không giới hạn

| Loại vật `(w,v)` | W | Đáp án 0/1 | Đáp án không giới hạn |
|---|---:|---:|---:|
| `(2,3)` | 4 | 3 | 6 |
| `(2,3)` | 6 | 3 | 9 |
| `(2,3)`, `(3,4)` | 10 | 7 | 15 |
| `(5,10)` | 4 | 0 | 0 |
| Không có vật | 10 | 0 | 0 |

### Dạng có giới hạn

Mỗi hàng là một trường hợp độc lập; mỗi loại ghi `(w,v,b)`.

| Các loại vật | W | Giá trị lớn nhất | Điều cần kiểm tra |
|---|---:|---:|---|
| Không có loại | 10 | 0 | Tập rỗng |
| `(2,3,0)` | 4 | 0 | Số lượng bằng 0 |
| `(2,3,1)` | 4 | 3 | Giới hạn một bản sao |
| `(2,3,2)` | 4 | 6 | Được lấy đủ hai bản sao |
| `(2,3,2)` | 6 | 6 | Không được lấy bản sao thứ ba |
| `(3,5,1000000000)` | 10 | 15 | Chặn số lượng theo sức chứa |
| `(5,10,2)` | 4 | 0 | Vật không vừa |
| `(2,3,2)`, `(3,4,1)` | 10 | 10 | Ví dụ đầy đủ và để trống sức chứa |
| `(1,2,13)` | 13 | 26 | Nhóm dư sau tách nhị phân |
| `(1,2,13)` | 14 | 26 | Không được dùng quá số lượng dù còn chỗ |
| `(1,1000000000,20000)` | 20000 | 20000000000000 | Tổng giá trị cần 64 bit |
| `(2,3,10)` | 0 | 0 | Sức chứa bằng 0 |

### Bộ đối chiếu nhỏ

Với ít loại và sức chứa nhỏ, có thể liệt kê số lượng của từng loại:

- 0/1: thử `0` và `1`.
- Không giới hạn: thử từ `0` tới phần sức chứa còn lại chia cho `w_i`.
- Có giới hạn: chặn thêm bởi `b_i`.

Duyệt mọi tổ hợp hợp lệ, cộng tổng giá trị và lấy lớn nhất. Cách này có thể tăng rất nhanh theo số loại, nên chỉ dùng làm đối chiếu trên dữ liệu nhỏ.

Nên so sánh riêng ba mô hình với cùng dữ liệu trọng lượng–giá trị. Một lỗi hướng duyệt thường làm đáp án của chương trình trùng với một biến thể khác, giúp xác định chính xác nơi mô hình đã bị đổi.

Các ca và phương pháp đối chiếu trong bài được trình bày để tự kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy mã, đo thời gian hoặc nhận một kết quả AC.

## 17. Tính chất có thể dùng để kiểm tra thêm

Với mục tiêu không vượt sức chứa và được phép chọn rỗng:

- Tăng `W` không thể làm đáp án giảm.
- Thêm một loại vật không thể làm đáp án giảm.
- Tăng giới hạn `b_i` không thể làm đáp án giới hạn giảm.
- Nếu mọi `b_i=1`, bài giới hạn phải cho cùng đáp án với 0/1.
- Nếu mọi `b_i=0`, bài giới hạn có đáp án `0`.
- Nếu mọi `b_i≥floor(W/w_i)`, bài giới hạn phải cho cùng đáp án với không giới hạn.
- Thay `b_i` bằng `min(b_i,floor(W/w_i))` không đổi đáp án.

Các tính chất này giúp kiểm tra mô hình, nhưng không thay thế đối chiếu và chứng minh. Chẳng hạn một chương trình sai vẫn có thể cho đáp án không giảm theo `W`.

Không áp dụng nguyên tính chất tăng sức chứa cho bài phải đúng khối lượng: một sức chứa có thể tạo được còn sức chứa lớn hơn một đơn vị lại không thể tạo được.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Dấu hiệu nào trong công thức quyết định hướng duyệt của 0/1 và không giới hạn?

**Gợi ý giải:** 0/1 đọc `F_{i-1}(c-w_i)`, nên phải giữ nguồn ở lớp trước bằng vòng giảm. Không giới hạn đọc `F_i(c-w_i)`, nên vòng tăng cho phép dùng kết quả cùng lớp ở sức chứa nhỏ hơn.

### Câu 2: Một vật `(w=2,v=3)`, W=4 cho đáp án 6 trong chương trình được gọi là 0/1. Nên kiểm tra gì đầu tiên?

**Gợi ý giải:** Kiểm tra có duyệt sức chứa tăng hay không. Nếu đọc `dp[2]` vừa cập nhật để tính `dp[4]`, cùng vật đã bị lấy hai lần.

### Câu 3: Vì sao có thể chặn b_i theo W/w_i trước khi tách?

**Gợi ý giải:** Dù không lấy bất kỳ loại khác, số bản sao vượt `floor(W/w_i)` đã không vừa ba lô. Loại bỏ phần số lượng ấy không loại bỏ một phương án hợp lệ nào.

### Câu 4: Với b=13, vì sao nhóm 1,2,4,6 hợp lệ còn 1,2,4,8 không hợp lệ như bốn gói 0/1 độc lập?

**Gợi ý giải:** Nhóm đầu có tổng đúng 13 và biểu diễn đủ mọi số lượng 0..13. Nhóm sau có tổng 15, cho phép chọn cả bốn gói và dùng quá giới hạn.

### Câu 5: Sau tách nhị phân, có được xử lý từng gói bằng cách không giới hạn không?

**Gợi ý giải:** Không. Mỗi gói đại diện một phần hữu hạn của số lượng và chỉ được chọn tối đa một lần. Vòng sức chứa phải giảm.

### Câu 6: Vì sao mọi dp[c]=0 đúng cho trạng thái không vượt c nhưng sai cho trạng thái đúng c?

**Gợi ý giải:** Với giới hạn không vượt `c`, chọn rỗng là phương án hợp lệ ở mọi `c`. Với khối lượng đúng `c>0`, chọn rỗng không đạt yêu cầu; trạng thái chưa tạo được phải được đánh dấu bất khả thi.

### Câu 7: Có thể dùng tách nhóm này cho bài đếm số cách mà không thay đổi gì không?

**Gợi ý giải:** Không bảo đảm. Một số lượng có thể có nhiều biểu diễn bằng nhóm, như `6` từ nhóm `6` hoặc từ `2+4`. Cần phân tích lại đối tượng được đếm.

### Câu 8: Tại sao O(nW) chưa chắc khả thi chỉ vì n nhỏ?

**Gợi ý giải:** Chi phí phụ thuộc giá trị số của `W`. Nếu `W` rất lớn, cả thời gian lẫn mảng `W+1` đều có thể vượt giới hạn. Cần đánh giá các ràng buộc khác để chọn trạng thái hoặc thuật toán phù hợp.