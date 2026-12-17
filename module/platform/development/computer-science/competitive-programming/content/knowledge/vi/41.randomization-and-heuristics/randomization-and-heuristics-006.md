# Xây dựng hàm đánh giá, phép chuyển và chiến lược khởi tạo

Trong một bài tối ưu hóa lập trình thi đấu, biết “dùng tìm kiếm cục bộ” chưa đủ để có lời giải tốt. Chất lượng kết quả phụ thuộc vào ba thiết kế gắn chặt với nhau:

- **Hàm đánh giá:** trạng thái nào đáng giữ lại?
- **Phép chuyển:** từ trạng thái hiện tại, có thể thử những trạng thái nào với chi phí bao nhiêu?
- **Khởi tạo:** bắt đầu ở đâu để không lãng phí ngân sách tìm kiếm?

Bài này hướng dẫn thiết kế cả ba qua một bài phân công công việc, sau đó ghép chúng thành một chương trình C++17 hoàn chỉnh, có ngân sách hữu hạn và có thể tái hiện bằng seed.

## 1. Xác định đúng loại kết quả hệ thống chấm cần

Heuristic tìm lời giải tốt bằng những quy tắc có triển vọng, nhưng thông thường không chứng minh lời giải tìm được là tối ưu toàn cục.

Cần phân biệt:

| Loại bài | Điều cần đạt |
| --- | --- |
| Bài yêu cầu đáp án tối ưu chính xác | Một đáp án gần tối ưu vẫn có thể bị Wrong Answer |
| Bài chấm điểm theo chất lượng | Cần nghiệm hợp lệ, rồi cải thiện giá trị mục tiêu trong giới hạn tài nguyên |
| Dùng heuristic hỗ trợ thuật toán chính xác | Heuristic có thể tạo cận hoặc thứ tự thử; tính đúng phải đến từ phần thuật toán chính xác |

Không dùng “chạy nhiều lần đều giống nhau” làm chứng minh tối ưu. Ngay cả trong bài chấm điểm, một nghiệm rất tốt nhưng vi phạm điều kiện đầu ra vẫn có thể không nhận được điểm.

Trước khi thiết kế, viết riêng ba câu:

1. Một trạng thái lưu những gì?
2. Điều kiện nào khiến trạng thái hợp lệ?
3. Hệ thống chấm tối ưu đại lượng nào, theo chiều tăng hay giảm?

## 2. Bài toán xuyên suốt: phân công công việc cho máy

Có `n >= 1` công việc, công việc `i` có thời gian nguyên dương `p[i]`. Có `m >= 1` máy giống nhau. Mỗi công việc phải được giao nguyên vẹn cho đúng một máy, không chia nhỏ.

Nếu `a[i]` là máy nhận công việc `i`, tải của máy `j` là:

```text
L[j] = tổng p[i] của các công việc có a[i] = j
```

Mục tiêu là giảm thời điểm hoàn tất toàn bộ công việc:

```text
C = max L[j]
```

Giả sử không có thêm ràng buộc về số công việc, dung lượng hay loại máy. Khi đó mọi vector `a` có đúng `n` phần tử trong `[0, m-1]` đều hợp lệ.

### Biểu diễn trạng thái

Ta lưu:

- `a[i]`: công việc `i` đang ở máy nào.
- `L[j]`: tổng tải của máy `j`.
- Giá trị đánh giá của trạng thái.

`L` là dữ liệu phụ để đánh giá nhanh, không phải một quyết định độc lập. Bất biến phải luôn đúng:

```text
L[j] = sum(p[i] với a[i] == j)
sum(L[j]) = sum(p[i]) = P
```

Nếu cập nhật `a` mà quên cập nhật `L`, chương trình có thể in một phân công khác hoàn toàn với điểm số nó tưởng đã tìm được.

### Một cận dưới để đối chiếu

Mọi phân công đều thỏa:

```text
C >= max(max(p[i]), ceil(P / m))
```

Lý do: công việc dài nhất phải chạy trọn trên một máy; đồng thời máy có tải lớn nhất không thể thấp hơn tải trung bình.

Cận này giúp đánh giá khoảng cách còn lại. Nếu đạt đúng cận dưới thì đã chứng minh tối ưu cho mô hình này. Nếu chưa đạt cận, không được kết luận rằng chắc chắn còn một phép chuyển đơn giản có thể cải thiện.

## 3. Xây dựng hàm đánh giá: đúng mục tiêu trước, dẫn đường sau

### 3.1. Điểm chính phải khớp với đề bài

Với bài toán trên, điểm chính là `C`, càng nhỏ càng tốt.

Một sai lầm là tối ưu tổng tải `sum L[j]`. Đại lượng đó luôn bằng `P`, nên mọi trạng thái đều được chấm như nhau. Một đại lượng dễ tính chưa chắc là đại lượng hữu ích.

Một sai lầm khác là thay hoàn toàn `C` bằng “độ cân bằng” mà không đối chiếu. Hai trạng thái:

```text
A: tải (10, 10, 0)  => C = 10, tổng bình phương = 200
B: tải (11, 5, 4)   => C = 11, tổng bình phương = 162
```

Tối thiểu tổng bình phương sẽ thích B, dù mục tiêu thực của đề thích A. Hai phân công này có thể cùng xuất hiện với bộ công việc `10, 5, 4, 1`: A gom `5+4+1`, còn B gom `10+1`.

### 3.2. Điểm phụ để phân biệt các trạng thái cùng điểm chính

Nếu chỉ nhận bước làm `C` giảm, tìm kiếm dễ đứng yên trên vùng bằng phẳng: nhiều trạng thái lân cận có cùng `C`.

Ta thêm:

```text
Q = sum(L[j] * L[j])
score = (C, Q)
```

So sánh theo thứ tự từ điển:

1. `C` nhỏ hơn luôn tốt hơn.
2. Chỉ khi hai `C` bằng nhau mới chọn `Q` nhỏ hơn.

Với tổng tải cố định, giảm `Q` khuyến khích phân phối tải đều hơn. Quan trọng hơn, thứ tự từ điển không cho điểm phụ “mua” một mức tăng của điểm chính.

Ví dụ, đang có tải `(12, 11, 7)`. Máy thứ hai gồm hai công việc `9` và `2`; chuyển công việc `2` sang máy thứ ba:

```text
Trước: (12, 11, 7), C = 12, Q = 314
Sau:   (12,  9, 9), C = 12, Q = 306
```

Đây là một bước tốt theo `(C, Q)`, dù chưa thay đổi kết quả chính. Nó có thể mở ra bước tiếp theo, nhưng không bảo đảm sẽ dẫn đến nghiệm tốt hơn về `C`.

### 3.3. Vì sao không cộng trọng số tùy ý?

Công thức `F = C + 0.001 * Q` làm thay đổi ưu tiên theo quy mô đầu vào. Với tải lớn, điểm phụ có thể lấn át điểm chính; với tải nhỏ, nó gần như không có tác dụng.

Nếu mọi đại lượng là số nguyên và biết cận chắc chắn của `Q`, có thể mã hóa ưu tiên bằng một hệ số đủ lớn. Tuy nhiên cách đó tăng nguy cơ tràn số và làm code khó đọc. So sánh cặp `(C, Q)` trực tiếp đơn giản hơn.

Nếu thuật toán dùng xác suất chấp nhận hoặc nhiệt độ, cần một đại lượng vô hướng và cách chuẩn hóa phù hợp riêng. Không lấy một cặp thứ tự từ điển rồi tự coi nó là một “khoảng cách số học”.

### 3.4. Nếu bài có trạng thái không hợp lệ

Trong mô hình đang học, phép chuyển được thiết kế để luôn hợp lệ. Đây thường là lựa chọn tốt nhất: tránh phải đoán mức phạt.

Ở bài khác, có thể cần cho phép trạng thái vi phạm để di chuyển qua vùng khó. Khi đó phải phân biệt:

- Mục tiêu chính thức của đề.
- Điểm phạt dùng để dẫn đường tìm kiếm.
- Nghiệm hợp lệ tốt nhất dùng để xuất kết quả.

Nếu ưu tiên tính hợp lệ tuyệt đối bằng một cặp như `(mức_vi_phạm, chi_phí)`, thuật toán sẽ không chấp nhận tăng vi phạm dù giảm chi phí nhiều. Ngược lại, tổng có trọng số có thể chấp nhận nghiệm không hợp lệ. Chọn cách nào phải khớp với chiến lược tìm kiếm, và luôn kiểm tra nghiệm cuối bằng điều kiện thật của đề.

## 4. Xây dựng phép chuyển: có ích, hợp lệ, đánh giá rẻ

Một phép chuyển phải trả lời bốn câu hỏi:

1. Nó thay đổi quyết định nào?
2. Nó có giữ tính hợp lệ không?
3. Có thể tính điểm mới mà không dựng lại toàn bộ trạng thái không?
4. Có thể đi đến những vùng nghiệm cần thiết bằng các phép chuyển này không?

### 4.1. Chuyển một công việc sang máy khác

Chọn công việc có thời gian `w`, đang ở máy `a`, rồi chuyển sang máy `b != a`.

Chỉ hai tải thay đổi:

```text
A = L[a], B = L[b]
L'[a] = A - w
L'[b] = B + w
```

Tính hợp lệ được bảo toàn: công việc vẫn thuộc đúng một máy. Máy rỗng được phép tồn tại.

Phần chênh lệch điểm phụ là:

```text
deltaQ = (A-w)^2 + (B+w)^2 - A^2 - B^2
       = 2*w*(B-A+w)
```

Do đó tính `Q'` chỉ mất `O(1)`.

Để tính `C'`, cách đơn giản và an toàn là quét `m` máy, dùng tải mới cho hai máy bị tác động. Chi phí một lần đánh giá là `O(m)`, thay vì quét toàn bộ `n` công việc.

Không cập nhật cực đại bằng `max(C, L'[a], L'[b])`: công thức này không thể làm `C` giảm khi máy từng lớn nhất bị giảm tải.

### 4.2. Đổi chỗ hai công việc

Chọn công việc `i` ở máy `a`, công việc `j` ở máy `b != a`. Đặt:

```text
u = p[i], v = p[j], d = v - u
L'[a] = L[a] + d
L'[b] = L[b] - d
deltaQ = 2*d*(L[a]-L[b]) + 2*d*d
```

Phép đổi chỗ cũng bảo toàn tính hợp lệ. Nó hữu ích khi việc chuyển riêng từng công việc đều làm tình hình xấu đi, nhưng đổi cả hai lại cải thiện.

Ví dụ với hai máy:

```text
Máy A: 6 + 4 + 3 = 13
Máy B: 5 + 3 + 3 = 11
```

Chuyển bất kỳ công việc nào từ A sang B đều tạo tải lớn nhất ít nhất 14. Chuyển từ B sang A cũng không giảm được 13. Nhưng đổi `6` ở A với `5` ở B cho tải `(12, 12)`, tốt hơn.

### 4.3. Khả năng tiếp cận quan trọng hơn số lượng phép chuyển

Nếu cho phép mọi phép chuyển một công việc, từ một phân công có thể đến bất kỳ phân công đích nào bằng cách sửa máy của từng công việc, tối đa `n` bước.

Tuy nhiên, điều đó chỉ nói về **không gian phép chuyển**, không phải các bước được thuật toán chấp nhận. Nếu chỉ nhận bước tốt hơn, những đường đi cần tạm thời xấu đi vẫn bị chặn.

Nếu chỉ dùng đổi chỗ, số công việc trên mỗi máy không thay đổi. Khi đó nhiều phân công không thể đến được từ khởi tạo, dù chạy bao lâu. Đặc biệt, một máy rỗng không nhận được việc chỉ bằng đổi chỗ.

Phối hợp chuyển và đổi chỗ thường đáng thử hơn việc chỉ tăng số vòng lặp của một tập phép chuyển quá hẹp.

### 4.4. Chọn ứng viên ngẫu nhiên hay có định hướng?

Một số cách lấy mẫu:

| Cách lấy mẫu | Điểm mạnh | Điểm cần đề phòng |
| --- | --- | --- |
| Chọn ngẫu nhiên công việc và máy đích | Dễ cài đặt, tiếp cận nhiều vùng | Có thể thử nhiều bước ít hứa hẹn |
| Ưu tiên công việc ở máy tải lớn | Tập trung vào điểm nghẽn hiện tại | Có thể bỏ lỡ việc chuẩn bị ở máy khác |
| Ưu tiên máy đích tải nhỏ | Dễ cân bằng tải | Không thay thế được việc đánh giá điểm thật |
| Trộn chuyển, đổi chỗ và một phần mẫu đều | Cân bằng khai thác và đa dạng | Tỉ lệ trộn vẫn cần đo bằng thực nghiệm |

Không cần một tỉ lệ “chuẩn” cho mọi đề. Trước hết tạo một đường cơ sở đơn giản; chỉ thêm độ phức tạp nếu phép đo chất lượng và thời gian cho thấy có lợi.

Đừng quên các ứng viên vô tác dụng: chuyển sang chính máy cũ, đổi hai công việc cùng máy, hoặc đổi hai công việc bằng thời gian. Có thể bỏ qua sớm, nhưng vẫn tính chúng vào ngân sách đề xuất nếu muốn thời gian chạy được khống chế rõ ràng.

## 5. Đánh giá thử mà không làm hỏng trạng thái

Một mẫu cài đặt dễ kiểm soát là **đọc trước, ghi sau**:

```text
1. Chọn một phép chuyển.
2. Tính hai tải mới, chưa sửa a và L.
3. Tính score mới từ trạng thái giả định.
4. Nếu được chấp nhận:
       cập nhật a;
       cập nhật hai phần tử L;
       gán score mới.
   Nếu bị từ chối:
       không thay đổi gì.
```

Mẫu này tránh lỗi quên hoàn tác sau một ứng viên bị từ chối. Nếu dùng cách sửa rồi hoàn tác để đạt tốc độ cao hơn trong bài khác, phải lưu đủ dữ liệu cũ của mọi cấu trúc phụ.

### Ví dụ tính tay đầy đủ

Cho `p = [8, 7, 6, 5, 4]`, `m = 3`, trạng thái:

| Máy | Công việc | Tải |
| --- | --- | ---: |
| 0 | 8, 7 | 15 |
| 1 | 6, 5 | 11 |
| 2 | 4 | 4 |

Ta có `C = 15`, `Q = 225 + 121 + 16 = 362`.

Thử chuyển công việc `7` từ máy 0 sang máy 2:

```text
Tải mới = (8, 11, 11)
C' = 11
deltaQ = 2*7*(4-15+7) = -56
Q' = 362 - 56 = 306
```

Điểm mới `(11, 306)` tốt hơn `(15, 362)`, nên nhận bước này.

Cận dưới tải trung bình là `ceil(30/3) = 10`, nhưng chưa thể dùng nó để khẳng định nghiệm 11 là tối ưu. Với bộ dữ liệu nhỏ này, có thể chứng minh thêm: nếu muốn mọi tải không quá 10, công việc 8 phải đứng một mình vì công việc nhỏ nhất còn lại là 4. Bốn công việc còn lại có tổng 22, không thể nằm trong hai máy mỗi máy tải tối đa 10. Vậy 11 mới là tối ưu. Chứng minh bổ sung này đến từ cấu trúc dữ liệu, không đến từ việc heuristic đã dừng.

## 6. Khởi tạo: chất lượng ban đầu và độ đa dạng

### 6.1. Khởi tạo ngẫu nhiên hoàn toàn

Gán từng công việc vào một máy ngẫu nhiên.

Ưu điểm: rất đơn giản, tạo được nhiều phân công khác nhau. Nhược điểm: có thể có máy quá tải ngay từ đầu, khiến nhiều vòng lặp chỉ để sửa một trạng thái yếu.

Cách này hợp lý như một đường cơ sở hoặc một phần nhỏ các lần khởi động, không mặc nhiên là cách tốt nhất vì bài nằm trong chương “ngẫu nhiên”.

### 6.2. Tham lam theo công việc dài trước

Một khởi tạo mạnh cho bài đang học:

1. Sắp xếp công việc theo thời gian giảm dần.
2. Mỗi lần giao công việc tiếp theo cho máy đang có tải nhỏ nhất.

Dùng hàng đợi ưu tiên để tìm máy tải nhỏ nhất. Chi phí là `O(n log n + n log m + m)`.

Với `[8, 7, 6, 5, 4]`, lần lượt nhận được các tải:

```text
(8,0,0) -> (8,7,0) -> (8,7,6) -> (8,7,11) -> (8,11,11)
```

Một khởi tạo tốt đã có thể đạt ngay trạng thái mà tìm kiếm từ khởi tạo yếu phải mất nhiều bước mới tới.

### 6.3. Xáo thứ tự rồi vẫn phân công tham lam

Để đa dạng hóa, xáo trộn danh sách công việc, nhưng vẫn đưa từng việc vào máy tải nhỏ nhất.

Cách này giữ một phần ưu điểm của tham lam và tạo nhiều điểm xuất phát hơn. Nó khác với gán máy ngẫu nhiên cho từng công việc.

Một cấu hình đơn giản:

- Lần đầu dùng thứ tự giảm dần để có nghiệm nền đáng tin.
- Những lần sau dùng thứ tự được xáo trộn.
- Từ mỗi nghiệm, chạy cùng một thủ tục cải thiện.
- Giữ nghiệm tốt nhất qua tất cả lần khởi động.

Chỉ đổi seed nhưng luôn chạy một khởi tạo tất định giống hệt nhau thì không làm các điểm xuất phát khác nhau. Tương tự, xáo thứ tự các công việc bằng nhau có thể không tạo được khác biệt đáng kể.

### 6.4. Nhiễu một nghiệm tốt

Có thể lấy nghiệm tốt nhất hiện tại và thực hiện một số chuyển ngẫu nhiên, rồi chạy cải thiện lại.

Ở bước tạo nhiễu, được phép tạo trạng thái kém hơn, nhưng phải giữ bản sao nghiệm tốt nhất riêng. Nếu chỉ nhận nhiễu cải thiện, ta có thể không bao giờ thoát được vùng đang đứng.

Không có mức nhiễu đúng cho mọi dữ liệu: quá ít có thể quay lại cùng một cực trị cục bộ, quá nhiều gần giống khởi tạo lại hoàn toàn. Chương trình mẫu bên dưới dùng đa khởi tạo để giữ cơ chế đơn giản, chưa dùng nhiễu.

## 7. Ghép ba thành phần thành thuật toán

Ta chọn một cấu hình rõ ràng:

- Biểu diễn: máy của từng công việc và tải mỗi máy.
- Đánh giá: tối thiểu cặp `(C, Q)`.
- Phép chuyển: trộn chuyển một công việc với đổi chỗ hai công việc.
- Chấp nhận: chỉ nhận điểm tốt hơn theo thứ tự từ điển.
- Khởi tạo: một lần tham lam giảm dần, các lần còn lại xáo thứ tự rồi tham lam.
- Dừng: mỗi lần khởi động có số đề xuất tối đa.
- Kết quả: nghiệm tốt nhất trong các lần khởi động.

Số trạng thái là hữu hạn và mỗi bước được nhận đều làm điểm giảm nghiêm ngặt, nên không quay lại đúng một trạng thái cũ trong cùng một lần chạy. Nhưng số trạng thái có thể rất lớn. Không được dựa vào tính hữu hạn để bảo đảm không quá thời gian; vẫn phải có ngân sách.

Sau một số vòng ngẫu nhiên không cải thiện, chỉ nên nói “chưa tìm được bước tốt hơn trong các mẫu đã thử”. Chưa duyệt hết lân cận thì chưa chứng minh đó là cực trị cục bộ, càng chưa phải tối ưu toàn cục.

## 8. Chương trình minh họa C++17

### Hợp đồng dữ liệu của ví dụ

Đây là một chương trình học tập độc lập, không gắn với định dạng của một đề thi có sẵn.

- Dòng đầu: `n m`, với `1 <= n <= 20000`, `1 <= m <= 50`.
- Dòng tiếp theo: `n` số nguyên dương `p[i]`.
- Giả sử `P = sum p[i] <= 10^9`.
- Đầu ra: dòng đầu là tải lớn nhất; dòng sau là máy nhận từng công việc, đánh số từ 1.

Do `Q <= P^2 <= 10^18`, `long long` đủ cho các giá trị trong chương trình. Khi đề có cận lớn hơn, phải tính lại cận số học, không giữ kiểu dữ liệu theo thói quen.

```cpp
#include <bits/stdc++.h>
using namespace std;

using ll = long long;

struct Score {
    ll c, q;
};

bool better(const Score& x, const Score& y) {
    if (x.c != y.c) return x.c < y.c;
    return x.q < y.q;
}

struct State {
    vector<int> at;
    vector<ll> load;
    Score score;
};

Score fullScore(const vector<ll>& load) {
    Score ans{0, 0};
    for (ll x : load) {
        ans.c = max(ans.c, x);
        ans.q += x * x;
    }
    return ans;
}

State initialize(const vector<ll>& p, int m,
                 bool longestFirst, mt19937_64& rng) {
    int n = (int)p.size();
    vector<int> order(n);
    iota(order.begin(), order.end(), 0);

    if (longestFirst) {
        sort(order.begin(), order.end(), [&](int i, int j) {
            if (p[i] != p[j]) return p[i] > p[j];
            return i < j;
        });
    } else {
        shuffle(order.begin(), order.end(), rng);
    }

    State s;
    s.at.resize(n);
    s.load.assign(m, 0);

    using Node = pair<ll, int>;
    priority_queue<Node, vector<Node>, greater<Node>> pq;
    for (int j = 0; j < m; ++j) pq.push({0, j});

    for (int i : order) {
        auto [oldLoad, machine] = pq.top();
        pq.pop();
        s.at[i] = machine;
        s.load[machine] = oldLoad + p[i];
        pq.push({s.load[machine], machine});
    }
    s.score = fullScore(s.load);
    return s;
}

// a != b; na, nb la tai gia dinh sau phep chuyen.
// Ham chi doc trang thai, khong can hoan tac.
Score hypothetical(const State& s, int a, int b, ll na, ll nb) {
    Score ans;
    ans.q = s.score.q
          - s.load[a] * s.load[a]
          - s.load[b] * s.load[b]
          + na * na + nb * nb;
    ans.c = 0;

    for (int k = 0; k < (int)s.load.size(); ++k) {
        ll x = s.load[k];
        if (k == a) x = na;
        if (k == b) x = nb;
        ans.c = max(ans.c, x);
    }
    return ans;
}

void improve(State& s, const vector<ll>& p,
             int proposals, mt19937_64& rng) {
    int n = (int)p.size();
    int m = (int)s.load.size();
    if (m == 1) return;

    uniform_int_distribution<int> job(0, n - 1);
    uniform_int_distribution<int> otherMachine(0, m - 2);
    uniform_int_distribution<int> kind(0, 3);

    for (int step = 0; step < proposals; ++step) {
        int i = job(rng);
        int a = s.at[i];
        int b, j = -1;
        ll na, nb;
        bool useSwap = (kind(rng) == 0 && n >= 2);

        if (useSwap) {
            j = job(rng);
            b = s.at[j];
            if (a == b) continue;
            ll d = p[j] - p[i];
            na = s.load[a] + d;
            nb = s.load[b] - d;
        } else {
            // Lay deu mot may khac a, khong lap den khi gap may khac.
            b = otherMachine(rng);
            if (b >= a) ++b;
            na = s.load[a] - p[i];
            nb = s.load[b] + p[i];
        }

        Score candidate = hypothetical(s, a, b, na, nb);
        if (!better(candidate, s.score)) continue;

        s.at[i] = b;
        if (useSwap) s.at[j] = a;
        s.load[a] = na;
        s.load[b] = nb;
        s.score = candidate;
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;
    vector<ll> p(n);
    for (ll& x : p) cin >> x;

    // Seed co dinh de de tai hien. Khi do nhieu seed, doi gia tri nay.
    mt19937_64 rng(20261214ULL);
    const int RESTARTS = 8;
    const int PROPOSALS = 20000;

    State best;
    for (int r = 0; r < RESTARTS; ++r) {
        State current = initialize(p, m, r == 0, rng);
        improve(current, p, PROPOSALS, rng);

        // Moi buoc duoc nhan deu tot hon, nen chi can luu o cuoi luot.
        if (r == 0 || better(current.score, best.score)) {
            best = std::move(current);
        }
    }

    cout << best.score.c << endl;
    for (int i = 0; i < n; ++i) {
        if (i) cout << ' ';
        cout << best.at[i] + 1;
    }
    cout << endl;
}
```

### Đọc đúng những gì code bảo đảm

- Luôn giữ phân công hợp lệ theo mô hình đã nêu.
- Không sửa trạng thái khi ứng viên bị từ chối.
- Điểm không xấu đi trong từng lần cải thiện.
- Có số đề xuất hữu hạn; ứng viên bị bỏ qua vẫn tiêu tốn một lượt.
- Không bảo đảm đạt tối ưu.
- Các hằng số `8` và `20000` là cấu hình minh họa, không phải lời hứa phù hợp với mọi giới hạn chấm.

Seed cố định giúp tái hiện trong cùng môi trường chương trình. Thứ tự xáo và cách ánh xạ phân phối có thể khác giữa các thư viện C++ khác nhau; nếu cần tái hiện tuyệt đối, lưu cả đầu vào, seed, phiên bản chương trình và môi trường biên dịch.

### Độ phức tạp

Gọi `R` là số lần khởi động, `K` là ngân sách đề xuất mỗi lần:

- Sắp xếp ở lần đầu: `O(n log n)`.
- Tạo thứ tự, dựng heap và phân công qua các lần: `O(R(n + m + n log m))`.
- Đánh giá các đề xuất: tối đa `O(R K m)`.
- Sao chép nghiệm tốt nhất: tối đa `O(R(n + m))`.
- Bộ nhớ: `O(n + m)`.

Nếu `m` rất lớn, quét toàn bộ máy ở mỗi đề xuất có thể quá chậm. Khi đó có thể dùng cấu trúc lưu đa tập tải hoặc cây lưu cực đại và cập nhật hai vị trí. Nhưng cơ chế đánh giá thử và hoàn tác cũng phức tạp hơn. Chỉ tối ưu phần này khi ràng buộc và phép đo cho thấy nó là nút thắt.

## 9. Tự tạo ca kiểm thử và đọc kết quả

### 9.1. Các ca nhỏ có kỳ vọng rõ ràng

| Ca | Dữ liệu | Điều cần đối chiếu |
| --- | --- | --- |
| Một máy | `p=[3,5,2], m=1` | Kết quả 10; không tạo phân phối ngẫu nhiên có miền rỗng |
| Một công việc | `p=[9], m=4` | Kết quả 9; nhiều máy rỗng vẫn hợp lệ |
| Nhiều máy hơn việc | `p=[2,7], m=5` | Kết quả 7; không giả định máy nào cũng có việc |
| Mọi công việc bằng nhau | `p=[5,5,5,5], m=2` | Có nghiệm tải `(10,10)`; nhiều bước đổi chỗ không thay đổi điểm |
| Ví dụ xuyên suốt | `p=[8,7,6,5,4], m=3` | Nghiệm khởi tạo đầu tiên đạt 11 |
| Cần phép đổi chỗ | Phân công `(6+4+3, 5+3+3)` | Đổi 6 với 5 giảm tải lớn nhất từ 13 xuống 12 |
| Kiểm tra kiểu số | `p=[500000000,500000000], m=2` | Bình phương và tổng bình phương không dùng `int` 32 bit |

Ca “cần phép đổi chỗ” dùng để thử trực tiếp hàm chuyển trên trạng thái được chỉ định, không phải kỳ vọng hàm khởi tạo tự sinh đúng trạng thái đó.

### 9.2. Kiểm tra chênh lệch điểm

Khi tự phát triển lời giải, với nhiều trạng thái nhỏ:

1. Chọn một phép chuyển hợp lệ.
2. Tính điểm bằng công thức nhanh.
3. Tạo bản sao, thực hiện phép chuyển trên bản sao.
4. Tính lại tải và điểm từ vector phân công.
5. Hai kết quả phải giống nhau hoàn toàn.

Kiểm tra cả chuyển vào máy rỗng, chuyển hết việc khỏi một máy, nhiều máy cùng cực đại và đổi hai công việc bằng thời gian. Với số nguyên, không cần sai số cho phép.

Thực hiện việc này trong chế độ kiểm thử, không đặt một lần tính lại toàn bộ `n` công việc sau mọi đề xuất trong bản nộp cuối nếu nó làm vượt thời gian.

### 9.3. So với đáp án chính xác trên dữ liệu rất nhỏ

Với `n` đủ nhỏ, liệt kê `m^n` phân công để lấy giá trị tối ưu. Đây là công cụ đối chiếu, không phải thuật toán nộp cho dữ liệu lớn.

Đo riêng:

- Tính hợp lệ của kết quả.
- Điểm chính heuristic tìm được.
- Điểm tối ưu của bộ giải vét cạn.
- Thời gian hoặc số đề xuất đã dùng.

Nếu heuristic không đạt tối ưu trên một ca nhỏ, chưa chắc có lỗi cài đặt. Nếu điểm báo cáo không khớp với phân công được in, đó là lỗi cần sửa ngay.

### 9.4. Chất lượng phải được đo cùng ngân sách

Khi so hai thiết kế, dùng cùng tập dữ liệu, cùng ngân sách thời gian hoặc số đề xuất, và nhiều seed. Theo dõi cả điểm của khởi tạo lẫn điểm sau tìm kiếm.

Các câu hỏi có ích:

- Thêm điểm phụ có giúp cải thiện điểm chính sau cùng không?
- Thêm đổi chỗ có đáng với chi phí đánh giá không?
- Tăng số lần khởi động tốt hơn hay tăng số bước mỗi lần tốt hơn?
- Phần cải thiện đến từ chiến lược mới hay chỉ do chạy lâu hơn?
- Một phương án có điểm trung bình tốt nhưng đôi lúc rất kém không?

Cùng số đề xuất chưa chắc cùng thời gian nếu các phép chuyển có chi phí khác nhau. Với bài bị chặn bởi thời gian, kết luận cuối cần dựa trên ngân sách thời gian thực tế trong môi trường phù hợp.

### 9.5. Diễn giải phản hồi từ hệ thống chấm

- **Wrong Answer:** kiểm tra định dạng, miền chỉ số và điều kiện hợp lệ trước. Với bài chính xác, nghiệm chưa tối ưu cũng có thể là nguyên nhân.
- **Time Limit Exceeded:** kiểm tra chi phí mỗi đề xuất, số lần khởi động và việc tính lại toàn bộ điểm.
- **Điểm thấp nhưng đầu ra hợp lệ:** đo lại khởi tạo, tập phép chuyển và chiến lược chấp nhận; không vội tăng số vòng.
- **Kết quả khó tái hiện:** lưu seed cùng đầu vào và phiên bản chương trình.

Không diễn giải mọi lần bị chấm sai là “ngẫu nhiên chưa may mắn”. Ngẫu nhiên không miễn trừ yêu cầu đúng về cấu trúc và số học.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Có tải `(14,10,6)`. Chuyển một công việc dài `4` từ máy đầu sang máy cuối. Hãy tính `C`, `Q` trước và sau.
2. Với tải `(13,11)`, đổi một công việc dài `6` ở máy đầu với công việc dài `5` ở máy sau. Hãy tính hai tải mới và `deltaQ`.
3. Vì sao chỉ dùng đổi chỗ không đủ để tìm mọi phân công?
4. Giả sử mọi đề xuất trong 10000 lượt đều bị từ chối. Có thể kết luận gì?
5. Nếu chuyển sang chiến lược đôi khi nhận bước xấu hơn, tại sao không còn đủ để lưu nghiệm chỉ ở cuối mỗi lần chạy?

### Tự đối chiếu

1. Trước: `C=14`, `Q=196+100+36=332`. Sau: tải `(10,10,10)`, `C=10`, `Q=300`, `deltaQ=-32`.
2. `d=5-6=-1`; tải mới `(12,12)`. `Q` từ `169+121=290` xuống `288`, nên `deltaQ=-2`.
3. Đổi chỗ bảo toàn số công việc của từng máy; các phân công có số lượng khác không nằm trong cùng vùng tiếp cận.
4. Chỉ biết chưa lấy mẫu được bước cải thiện. Không chứng minh đã duyệt hết lân cận, không chứng minh tối ưu.
5. Trạng thái cuối có thể kém hơn một trạng thái đã gặp giữa chừng. Khi đó phải lưu bản sao nghiệm tốt nhất ngay lúc tìm thấy, tách khỏi trạng thái đang khám phá.

## 11. Checklist thiết kế trước khi nộp

- Mục tiêu chính có đúng với đề và đúng chiều tối ưu không?
- Có đại lượng đánh giá nào thực ra luôn không đổi không?
- Điểm phụ có đang lấn át điểm chính không?
- Mỗi phép chuyển có giữ tính hợp lệ và cập nhật đủ dữ liệu phụ không?
- Có phép chuyển cho phép vượt qua hạn chế của các phép chuyển còn lại không?
- Điểm giả định có khớp với điểm tính lại từ đầu không?
- Khởi tạo nhiều lần có thực sự tạo trạng thái khác nhau không?
- Có xử lý một máy, một công việc và máy rỗng không?
- Kiểu số có đủ cho tích và bình phương ở mọi biểu thức trung gian không?
- Ngân sách có hữu hạn và đã được đo trên đầu vào lớn không?
- Nghiệm tốt nhất có được giữ độc lập với trạng thái đang thử không?
- Có phân biệt “nghiệm tốt đã tìm được” với “nghiệm tối ưu đã chứng minh” không?

Một heuristic tốt không chỉ là nhiều vòng ngẫu nhiên. Nó là sự phối hợp giữa một hàm đánh giá trung thành với mục tiêu, những phép chuyển đủ mạnh nhưng rẻ, và các điểm xuất phát vừa tốt vừa đa dạng.
