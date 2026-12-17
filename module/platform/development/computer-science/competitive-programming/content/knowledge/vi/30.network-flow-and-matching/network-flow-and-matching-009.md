# Giải bài toán phân công bằng mô hình thích hợp

Một đề có người, công việc và những cặp phù hợp chưa đủ để chọn ngay một thuật toán. Ghép được nhiều cặp nhất, giao đủ mọi công việc với tổng chi phí nhỏ nhất và phân vào nhóm có nhiều chỗ là ba mô hình gần nhau nhưng có những ràng buộc khác nhau.

Trước khi cài đặt, cần xác định:

- Mỗi đối tượng được dùng tối đa một lần hay nhiều lần?
- Bắt buộc phân đủ phía nào, đúng K cặp hay chỉ cần nhiều nhất?
- Có chi phí hoặc điểm thưởng không, và số lượng có được ưu tiên trước chi phí không?
- Những cặp không được phép có phải bị loại hoàn toàn?
- Công việc là một đơn vị không chia nhỏ hay có kích thước khác nhau?

Bài học dùng mô hình phân công một-một có trọng số làm ví dụ chính: mọi người phải nhận đúng một công việc phù hợp, mỗi công việc dùng tối đa một lần, có thể còn công việc chưa giao. Thuật toán Hungarian cho ma trận chữ nhật tìm chi phí nhỏ nhất, xử lý cả chi phí âm và cặp bị cấm mà không cần giả chi phí cấm bằng một hằng số lớn tùy ý.

## 1. Phân loại yêu cầu trước khi vẽ đồ thị

Gọi bên trái là người, bên phải là công việc. Một cạnh trái–phải biểu diễn một cặp được phép. Không tạo cạnh cho cặp bị cấm, trừ khi đã có một biểu diễn riêng giữ rõ ý nghĩa không được chọn.

| Yêu cầu | Mô hình thường phù hợp | Điều cần kiểm tra |
|---|---|---|
| Chọn nhiều cặp nhất, mỗi đối tượng tối đa một lần | Ghép cặp hai phía cực đại | Cây ghép cực đại theo nghĩa không thêm được một cạnh ngay chưa chắc có số cặp lớn nhất |
| Phân đủ mọi người, công việc tối đa một lần, tổng chi phí nhỏ nhất | Phân công một-một có trọng số; Hungarian là một lựa chọn | Số người không vượt số việc và các cặp phù hợp cho phép phân đủ |
| Phân được nhiều người nhất rồi giảm tổng chi phí | Ghép cặp theo thứ tự hai mục tiêu hoặc min-cost max-flow | Không chọn nghiệm ít người hơn chỉ vì rẻ hơn |
| Nhóm nhận nhiều người với giới hạn chỗ | Mạng luồng có sức chứa | Một đơn vị phải biểu diễn đúng một người hoặc một suất |
| Tối thiểu tổng chi phí với hạn ngạch theo nhiều tầng | Min cost flow khi mạng biểu diễn được các ràng buộc | Không phải mọi tập hạn ngạch chồng lấn đều là một đường qua các tầng đơn giản |
| Chỉ nhỏ nhất hóa chi phí lớn nhất của một cặp được chọn | Kiểm tra ghép đủ theo ngưỡng, có thể kết hợp tìm kiếm | Khác tổng chi phí; cần tính đơn điệu của điều kiện ngưỡng |
| Mỗi tác vụ có kích thước riêng và phải giao nguyên khối | Cần phân tích thêm cấu trúc bài | Luồng nguyên theo từng đơn vị tài nguyên không tự giữ nguyên toàn bộ tác vụ |

Bảng là hướng nhận diện, không thay việc chứng minh mô hình. Ví dụ một người có thể làm hai việc không còn là một hàng chỉ được chọn một cột; một công việc đòi đồng thời hai người tương thích cũng không tự là một cột nhận tối đa một hàng.

### Ghép cặp tối đại khác ghép cặp cực đại

Một cách ghép không thể thêm ngay một cặp mà giữ nguyên mọi cặp cũ được gọi là tối đại theo quan hệ bao hàm. Nó vẫn có thể có ít cặp hơn một cách ghép khác cần đổi những lựa chọn trước.

Ví dụ người 1 làm được việc A hoặc B, người 2 chỉ làm được A. Giữ cặp 1-A thì không thêm riêng cặp nào nữa, nhưng đổi thành 1-B,2-A cho hai cặp.

Nếu đề tối đa số cặp, cần thuật toán có thể tìm đường tăng hoặc một cách tương đương, không dừng ở một bộ cặp không thêm trực tiếp được.

## 2. Mô hình phân công chữ nhật của bài chính

Có n người và m công việc. Mỗi người i phải được giao đúng một việc j được phép. Một việc không được giao cho hai người. Nếu m>n, một số việc sẽ không được sử dụng.

Gọi x[i][j] bằng 1 nếu chọn cặp, bằng 0 nếu không. Các điều kiện là:

\[
\sum_j x[i][j]=1\quad\text{cho mọi người }i,
\]

\[
\sum_i x[i][j]\le1\quad\text{cho mọi việc }j,
\]

\[
x[i][j]=0\quad\text{nếu cặp bị cấm}.
\]

Chi phí cần tối thiểu:

\[
\sum_{i,j}c[i][j]x[i][j].
\]

Chi phí là giá của một cặp, không phải dung lượng. Nó có thể âm, 0 hoặc dương. Mỗi nghiệm đủ người chọn đúng n cặp, không có sự đánh đổi số lượng với chi phí trong bài chính.

### Số người không vượt số việc chỉ là điều kiện cần

Nếu n>m, không đủ công việc phân biệt để nhận mọi người. Nếu n<=m, vẫn có thể không phân đủ vì các cặp bị cấm.

Ví dụ ba người và ba việc, cả ba người chỉ được làm hai việc A,B. Mỗi người đều có lựa chọn và tổng số việc bằng số người, nhưng không thể chọn ba cột khác nhau.

Mọi tập người R phải có ít nhất |R| công việc khác nhau mà họ có thể nhận nếu muốn phân đủ. Đây là cách nhìn qua điều kiện Hall. Thuật toán tìm ghép đủ sẽ phát hiện những vùng thiếu lựa chọn, không chỉ kiểm tra từng hàng có một cạnh.

### Không giả một cặp bị cấm có giá 0

Giá 0 có thể là một cặp phù hợp miễn phí. Nếu dùng 0 cho cả không có cạnh và phí miễn phí, chương trình có thể nhận một cặp bị cấm như lựa chọn rẻ nhất.

Bản cài đặt giữ hai ma trận: cost và allowed. Ô không được phép không tham gia các phép so sánh chi phí. Không cần chọn một hằng số giả đủ lớn rồi hy vọng nó không được dùng.

Nếu một phương pháp khác dùng chi phí lớn cho ô cấm, phải có cận hợp lệ, kiểu số an toàn và kiểm tra nghiệm cuối không chọn ô cấm. Đặt một số lớn tùy ý không tự giải bài có thể không tồn tại phân công.

## 3. Vì sao chọn cặp rẻ nhất lần lượt có thể sai?

Ma trận chi phí đầy đủ:

| Người | Việc A | Việc B |
|---|---:|---:|
| 1 | 1 | 2 |
| 2 | 1 | 100 |

Nếu chốt người 1 vào A, người 2 phải vào B, tổng 101. Phân 1-B,2-A có tổng 3.

Chọn một cặp rẻ nhất toàn bảng rồi xóa hàng,cột của nó vẫn có thể rơi vào lựa chọn 1-A khi hòa giá 1. Một quy tắc phá hòa theo số hiệu không có bảo đảm tổng tối ưu.

Cả Hungarian và min cost flow đều có cơ chế thay những lựa chọn cũ bằng một đường xen kẽ. Không chỉ thêm cặp cuối cùng vào những cột còn trống mà giữ nguyên mọi người đã phân trước.

### Không tối ưu từng hàng độc lập

Tổng giá nhỏ nhất của mỗi hàng là một cận dưới, nhưng các giá nhỏ nhất có thể dùng chung cột. Chúng chưa tạo một nghiệm thật.

Ngược lại, một nghiệm thật có thể phải nhận một cặp không phải nhỏ nhất ở riêng hàng đó để nhường việc cần thiết cho người khác. Các ràng buộc cột nối những lựa chọn hàng với nhau.

## 4. Nhìn Hungarian qua thế năng và chi phí rút gọn

Gán thế năng u[i] cho mỗi hàng và v[j] cho mỗi cột. Duy trì với mọi cặp được phép:

\[
u[i]+v[j]\le c[i][j].
\]

Chi phí rút gọn:

\[
r[i][j]=c[i][j]-u[i]-v[j]\ge0.
\]

Cặp được gọi là chặt khi r[i][j]=0. Thuật toán giữ một bộ ghép chỉ dùng những cặp chặt và thay đổi thế năng để xuất hiện thêm lựa chọn chặt khi cần.

Với bài chữ nhật mỗi cột dùng tối đa một lần, còn giữ:

\[
v[j]\le0.
\]

Các cột chưa được ghép sẽ có v[j]=0 trong cách cài của bài. Điều kiện này có vai trò khi chứng minh một nghiệm đủ hàng đạt được cận dưới về chi phí.

### Khởi tạo hợp lệ cả khi chi phí âm

Với mỗi hàng có ít nhất một cặp được phép, đặt:

\[
u[i]=\min_{j\text{ được phép}}c[i][j],
\qquad v[j]=0.
\]

Khi ấy r>=0 ngay từ đầu, kể cả giá nhỏ nhất của một hàng là âm. Nếu một hàng không có cặp được phép, bài không khả thi và có thể dừng.

Không cần cộng một hằng số lớn để làm mọi cost không âm trong bản cài này. Những giá trị ban đầu của u đã thể hiện một cận dưới phù hợp cho từng hàng.

### Cận dưới từ thế năng

Với bất kỳ phân công đủ hàng hợp lệ M:

\[
\sum_{(i,j)\in M}c[i][j]
\ge\sum_i u[i]+\sum_{j\text{ được dùng}}v[j]
\ge\sum_i u[i]+\sum_{j=1}^{m}v[j].
\]

Bất đẳng thức cuối đúng vì những v ở cột chưa dùng không dương: thêm chúng vào chỉ làm vế phải nhỏ hơn hoặc bằng.

Nếu bộ ghép cuối chỉ dùng cạnh chặt và mọi cột không dùng có v=0, tổng chi phí thật bằng chính cận dưới cuối. Không có phân công nào rẻ hơn, nên nghiệm tối ưu.

Đây là một cách chứng minh vừa cho cận dưới vừa cho nghiệm đạt cận. Không bắt buộc đã học quy hoạch tuyến tính để theo dõi các bất đẳng thức này.

## 5. Cây xen kẽ và việc mở thêm cột

Hungarian xử lý từng hàng chưa được ghép. Bắt đầu ở hàng i cần giao việc. Từ những hàng đã đạt tới, tìm các cột có chi phí rút gọn nhỏ.

- Nếu tìm được một cột chưa ghép, có thể đổi các cặp dọc đường xen kẽ để ghép thêm hàng i.
- Nếu cột đã ghép với hàng k, thêm hàng k vào vùng tìm kiếm: muốn dùng cột ấy cho một người khác thì phải tìm việc thay thế cho k.

Cây tìm kiếm gồm các bước hàng->cột và cột đang ghép->hàng. Nó không sao chép một hàng vào nhiều công việc trong nghiệm cuối; các bước được dùng để tìm một chuỗi chuyển chỗ.

### Ý nghĩa của minv và way

Với mỗi cột j chưa được đưa vào cây tìm kiếm, giữ:

\[
\operatorname{minv}[j]
=\min_{i\text{ là hàng đã đạt tới}}r[i][j]
\]

trên các cặp được phép. Nếu không hàng nào đã đạt tới được phép nhận j, giữ minv[j]=INF.

Way[j] nhớ cột trước trên đường xen kẽ tạo minv tốt nhất. Khi mở hàng đang ghép với một cột, các cạnh từ hàng ấy có thể cải thiện minv của nhiều cột ngoài cây.

Minv không chỉ mô tả các cạnh của **hàng vừa mở gần nhất**. Một cột có thể đã có ứng viên tốt từ một hàng trước trong cây dù hàng hiện tại bị cấm với nó. Khi chọn minv nhỏ nhất, phải xem mọi cột ngoài cây có giá trị hữu hạn.

### Điều chỉnh thế năng bằng delta nhỏ nhất

Lấy delta là minv nhỏ nhất ở các cột chưa dùng trong cây. Nếu delta hữu hạn:

- Tăng u của mọi hàng đang trong cây thêm delta.
- Giảm v của mọi cột đã vào cây thêm delta.
- Giảm minv hữu hạn của các cột ngoài cây thêm delta.

Các cạnh giữa hàng và cột đã ở trong cây có tổng u+v không đổi. Tới cột ngoài cây, độ chùng giảm không quá minv nhỏ nhất nên không âm. Những hàng ngoài cây tới cột trong cây chỉ được tăng độ chùng vì v giảm.

Do đó mọi bất đẳng thức u+v<=cost vẫn giữ. Ít nhất một cột ngoài cây trở thành chặt với một hàng trong cây, cho phép tiến thêm mà không phá tính hợp lệ của thế năng.

V trong các cột thật chỉ giảm hoặc giữ, nên vẫn không dương. Cột được chọn mà còn trống kết thúc tìm đường trước khi bị đánh dấu mở rộng; nó chưa nhận một lần giảm v của vùng cột đã ghép.

### Không tìm thấy minv hữu hạn

Khi mọi cột ngoài cây đều có minv=INF, những hàng đã đạt tới không có một cặp được phép nào ra ngoài các cột đã nằm trong cây. Gọi các tập đó là R và C.

R gồm hàng mới chưa ghép và các hàng đang ghép với từng cột trong C, nên |R|=|C|+1. Mọi việc phù hợp của R đều nằm trong C, không đủ số cột cho tất cả các hàng ấy.

Đây là một chứng nhận không thể phân đủ, không phải lý do tạo một cạnh giả rất đắt để tiếp tục. Bản cài sẽ trả IMPOSSIBLE khi gặp tình huống này.
## 6. Bài toán hoàn chỉnh: phân đủ người với cặp bị cấm

Có n người và m công việc. Cho A cặp được phép, mỗi cặp (i,j) có chi phí nguyên c[i][j]. Mọi người phải nhận đúng một công việc được phép. Mỗi công việc được dùng tối đa một lần.

Hãy tìm tổng chi phí nhỏ nhất và in một cách phân. Nếu không thể giao đủ việc cho mọi người, in IMPOSSIBLE. Các công việc không được sử dụng không tạo thêm chi phí.

Ràng buộc:

\[
1\le n\le300,\qquad 1\le m\le600,
\qquad 0\le A\le nm,
\]

\[
-10^9\le c[i][j]\le10^9.
\]

Mỗi cặp chỉ xuất hiện một lần. Không bảo đảm n<=m hay tồn tại một phân công đủ. Người hoặc công việc có thể không xuất hiện trong danh sách A cặp.

### Dữ liệu vào

Dòng đầu chứa n,m,A. Tiếp theo là A dòng i,j,c, với 1<=i<=n và 1<=j<=m.

Cặp không có trong danh sách là bị cấm, không phải một cặp miễn phí. Mọi người và công việc đều có số hiệu riêng trong phía của mình.

### Dữ liệu ra

Nếu không khả thi, in một dòng:

```text
IMPOSSIBLE
```

Nếu có, in hai dòng:

1. Tổng chi phí nhỏ nhất.
2. N số assigned[1],...,assigned[n], là công việc được giao cho từng người.

Mọi assigned phải thuộc cặp được phép và không có hai người nhận cùng một công việc. Có thể in bất kỳ nghiệm tối ưu nào.

### Ví dụ ma trận chữ nhật

Dữ liệu vào:

```text
3 4 7
1 1 4
1 2 1
2 1 2
2 3 5
3 2 2
3 3 1
3 4 -2
```

Kết quả:

```text
1
2 1 4
```

Người 1 làm việc 2 giá 1, người 2 làm việc 1 giá 2, người 3 làm việc 4 giá -2. Tổng 1. Việc 3 không được dùng, hoàn toàn hợp lệ vì có nhiều việc hơn người.

### Ví dụ mỗi hàng có lựa chọn nhưng vẫn không thể

Dữ liệu vào:

```text
3 3 4
1 1 5
2 1 0
3 1 -1
3 2 2
```

Kết quả:

```text
IMPOSSIBLE
```

Người 1 và 2 chỉ nhận được việc 1. Không thể giao hai người khác nhau cùng công việc ấy, dù công việc 3 còn trống. Không thêm cặp tới 3 chỉ vì cần lấp một ô ma trận.

## 7. Các biến của cài đặt Hungarian

Dùng chỉ số hàng 1 tới n, cột 1 tới m. Thêm cột giả 0 để bắt đầu đường tăng mà không cần nhiều trường hợp riêng.

| Biến | Ý nghĩa |
|---|---|
| p[j] | Hàng đang ghép với cột j; bằng 0 nếu cột thật j chưa ghép |
| p[0] | Hàng mới đang tìm việc trong lượt hiện tại |
| u[i],v[j] | Thế năng hàng và cột |
| used[j] | Cột đã được mở trong cây tìm kiếm hiện tại |
| minv[j] | Độ chùng nhỏ nhất tới cột ngoài cây từ các hàng đã đạt tới |
| way[j] | Cột trước dùng để khôi phục chuỗi đổi ghép |
| j0 | Cột vừa mở; hàng cần xét là p[j0] |

V[0] là một biến kỹ thuật của cập nhật đồng bộ, không phải thế năng của một công việc thật. Bản giải tính tổng cuối từ những cặp thật, không đọc riêng -v[0] làm đáp án khi đã chọn cách khởi tạo thế năng hàng khác 0.

### Khi tìm được cột trống

Giả sử cột j0 vừa được đưa tới bằng một cạnh chặt và p[j0]=0. Đi ngược way để tăng bộ ghép:

```text
j1 = way[j0]
p[j0] = p[j1]
j0 = j1
lặp tới khi j0 = 0
```

Một cột nhận hàng từ cột trước, hàng ấy rời công việc cũ để nhường vị trí trên đường. Cột giả 0 cuối cùng cung cấp hàng mới, không phải một việc được giao.

Sau bước này, số hàng đã ghép tăng đúng 1, các hàng xử lý trước vẫn có việc và các cột vẫn được dùng tối đa một lần. Không cần ghi lại một phần phân công đã cũ rồi cộng cả hai phần vào đáp án.

### Minv hữu hạn cũ vẫn là ứng viên

Khi mở hàng i0=p[j0], chỉ cập nhật minv[j] theo cạnh i0-j nếu allowed[i0][j] đúng. Tuy nhiên việc chọn delta phải xét minv[j] đang có ngay cả khi i0 không được phép nhận j.

Một minv hữu hạn có thể tới từ hàng khác đã ở trong cây. Bỏ qua cột j chỉ vì hàng vừa mở bị cấm với j sẽ làm thuật toán mất một đường chuyển hợp lệ đã tìm trước đó.

Trong mã, điều kiện allowed chỉ bao nhánh nới lỏng, không bao toàn bộ nhánh chọn minv nhỏ nhất.

## 8. Cài đặt C++17 có hỗ trợ ô bị cấm

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

using ll = long long;
const ll INF = 4'000'000'000'000'000'000LL;

struct AssignmentResult {
    bool possible;
    ll totalCost;
    vector<int> assigned;
};

AssignmentResult hungarian(const vector<vector<ll>>& cost,
                           const vector<vector<char>>& allowed) {
    int n = static_cast<int>(cost.size()) - 1;
    int m = static_cast<int>(cost[0].size()) - 1;
    if (n > m) {
        return {false, 0, {}};
    }

    vector<ll> u(n + 1, 0);
    vector<ll> v(m + 1, 0);
    vector<int> p(m + 1, 0);

    // Khoi tao the nang kha thi, ke ca khi chi phi am.
    for (int i = 1; i <= n; ++i) {
        ll rowMinimum = INF;
        for (int j = 1; j <= m; ++j) {
            if (allowed[i][j]) {
                rowMinimum = min(rowMinimum, cost[i][j]);
            }
        }
        if (rowMinimum == INF) {
            return {false, 0, {}};
        }
        u[i] = rowMinimum;
    }

    for (int i = 1; i <= n; ++i) {
        p[0] = i;
        vector<ll> minv(m + 1, INF);
        vector<int> way(m + 1, 0);
        vector<char> used(m + 1, false);
        int j0 = 0;

        do {
            used[j0] = true;
            int i0 = p[j0];
            ll delta = INF;
            int j1 = -1;

            for (int j = 1; j <= m; ++j) {
                if (used[j]) {
                    continue;
                }

                if (allowed[i0][j]) {
                    ll reducedCost = cost[i0][j] - u[i0] - v[j];
                    if (reducedCost < minv[j]) {
                        minv[j] = reducedCost;
                        way[j] = j0;
                    }
                }

                // Xet ca ung vien da co tu nhung hang truoc trong cay.
                if (minv[j] < delta) {
                    delta = minv[j];
                    j1 = j;
                }
            }

            if (j1 == -1) {
                return {false, 0, {}};
            }

            for (int j = 0; j <= m; ++j) {
                if (used[j]) {
                    u[p[j]] += delta;
                    v[j] -= delta;
                } else if (minv[j] != INF) {
                    minv[j] -= delta;
                }
            }

            j0 = j1;
        } while (p[j0] != 0);

        // Doi cac cap tren duong xen ke de ghep them hang i.
        do {
            int j1 = way[j0];
            p[j0] = p[j1];
            j0 = j1;
        } while (j0 != 0);
    }

    vector<int> assigned(n + 1, 0);
    for (int j = 1; j <= m; ++j) {
        if (p[j] != 0) {
            assigned[p[j]] = j;
        }
    }

    ll totalCost = 0;
    for (int i = 1; i <= n; ++i) {
        totalCost += cost[i][assigned[i]];
    }
    return {true, totalCost, assigned};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, allowedCount;
    cin >> n >> m >> allowedCount;
    vector<vector<ll>> cost(n + 1, vector<ll>(m + 1, 0));
    vector<vector<char>> allowed(n + 1, vector<char>(m + 1, false));

    for (int index = 0; index < allowedCount; ++index) {
        int person, job;
        ll value;
        cin >> person >> job >> value;
        cost[person][job] = value;
        allowed[person][job] = true;
    }

    AssignmentResult result = hungarian(cost, allowed);
    if (!result.possible) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    cout << result.totalCost << '\n';
    for (int i = 1; i <= n; ++i) {
        if (i > 1) {
            cout << ' ';
        }
        cout << result.assigned[i];
    }
    cout << '\n';
    return 0;
}
```

### Cột 0 không được xuất như một công việc

P[0] giữ hàng mới đang xét. Vòng khôi phục chỉ đọc p[j] với j từ 1 tới m. Nếu toàn bộ quá trình thành công, mọi assigned[i] là một cột thật và một cặp được phép.

Không cấp một việc số 0 miễn phí cho các hàng không tìm được cột. Điều đó sẽ biến bài phân đủ người thành bài cho phép bỏ người mà chưa khai báo chi phí hoặc quy tắc tương ứng.

### Chỉ điều chỉnh minv hữu hạn

Một cột chưa có đường từ những hàng trong cây giữ INF. Không lấy INF trừ delta rồi coi số còn lại là một độ chùng hữu hạn. Mã bỏ phép trừ tại những ô ấy.

Nếu không có minv hữu hạn nào ngoài cây, j1 giữ -1 và thuật toán trả không thể. Nó không cộng INF vào thế năng, không truy cập cột -1 và không tạo một đường giả qua ô bị cấm.

### Chi phí âm được giữ nguyên

Allowed tách riêng cặp bị cấm, nên một cost âm hoặc 0 hoàn toàn là dữ liệu hợp lệ. Khởi tạo u bằng giá nhỏ nhất từng hàng tạo chi phí rút gọn không âm.

Không lấy trị tuyệt đối của cost và không ép delta âm thành 0 để che một lỗi thế năng. Với các bất biến của cách khởi tạo này, delta hữu hạn phải không âm; nếu không, cần kiểm tra công thức và cập nhật chứ không kẹp số.

### Tổng được tính từ nghiệm thật

Mã cộng cost[i][assigned[i]] sau khi có bộ ghép cuối. Nó không dùng tổng của những cặp đã từng ghép ở giữa quá trình, vì một hàng có thể chuyển cột nhiều lần.

Tính lại từ assigned cũng làm ý nghĩa kết quả độc lập với biến thế năng giả v[0]. Một cài đặt khởi tạo thế năng khác cần công thức đáp án tương ứng nếu muốn đọc trực tiếp từ các thế năng.

## 9. Chứng minh lời giải

### Thế năng khả thi được giữ

Ban đầu u[i] là giá nhỏ nhất của một cặp được phép ở hàng i, v[j]=0, nên u[i]+v[j]<=cost[i][j].

Trong một lượt tìm đường, delta là độ chùng nhỏ nhất từ các hàng đã đạt tới tới một cột ngoài cây. Tăng u của những hàng ấy không quá delta trước khi giảm tương ứng các độ chùng minv.

Với cặp có cả hàng và cột trong cây, u tăng và v giảm triệt tiêu. Với hàng ngoài cây,cột trong cây, v giảm làm bất đẳng thức còn rộng hơn. Với hai đầu ngoài cây, không đổi. Với hàng trong cây,cột ngoài cây, định nghĩa delta bảo đảm độ chùng không âm.

Do đó mọi cặp được phép giữ bất đẳng thức. Các cột thật chỉ giảm v nên vẫn v<=0.

### Bộ ghép luôn dùng các cạnh chặt

Mỗi cạnh mới dẫn tới một cột được chọn khi minv của nó đã về 0. Way ghi một hàng trong cây có cạnh rút gọn 0 tới cột ấy.

Những cạnh ghép cũ trong cây có cả hai đầu được cập nhật thế năng, nên độ chùng vẫn 0. Những cặp ghép ngoài cây không thay đổi thế năng ở cả hai đầu: cột đã vào cây luôn kéo theo hàng đang ghép với nó vào cây trước bước cập nhật kế tiếp.

Vì vậy các bước đổi ghép theo way chỉ dùng những cạnh chặt, không làm mất tính chặt của các cặp còn giữ.

### Số hàng được phân tăng đúng một

Trước lượt i, các hàng 1 tới i-1 đã có các cột khác nhau, hàng i chưa được ghép. Cây xen kẽ bắt đầu ở hàng i và kết thúc tại một cột trống.

Đổi dọc đường đưa mỗi hàng cũ sang một cột tiếp theo, còn hàng i nhận một cột trong đường. Không cột nào nhận hai hàng và không hàng cũ mất việc. Tổng số cặp tăng một.

Nếu không tìm được cột ngoài cây có minv hữu hạn, các hàng đã đạt tới chỉ có ít hơn một công việc khả dụng so với số hàng của chúng, như lập luận R,C ở phần 5. Không một phân công đủ nào tồn tại, nên kết luận IMPOSSIBLE đúng.

### Các cột chưa ghép có thế năng 0

Ban đầu mọi v[j]=0. Một cột thật chỉ được cập nhật giảm v sau khi đã được mở trong cây tìm kiếm, và cột ấy đang ghép. Khi gặp cột trống, vòng tìm đường kết thúc trước khi mở nó theo cách đó.

Phép tăng ghép làm một cột trống trở thành ghép nhưng không làm cột đang ghép nào thành trống. Do đó một cột cuối cùng vẫn chưa ghép chưa từng có thế năng giảm và giữ v=0.

### Nghiệm cuối đạt cận dưới

Sau n lượt thành công, mọi hàng có đúng một cột. Các cặp đều được phép và chặt. Cộng cost=u+v trên những cặp chọn, mỗi hàng xuất hiện một lần, mỗi cột ghép một lần.

Những cột không ghép có v=0, nên tổng chi phí bằng sum u của mọi hàng cộng sum v của mọi cột thật. Phần 4 đã chứng minh đây là cận dưới của mọi phân công đủ.

Nghiệm đạt cận dưới, vì vậy có tổng nhỏ nhất. Mã tính lại đúng tổng của các cặp này trước khi xuất kết quả.

## 10. Độ phức tạp và số học

Khi đang ghép hàng thứ i, có i-1 cột đã được ghép. Mỗi vòng tìm kiếm thêm một cột mới vào vùng đạt tới, hoặc kết thúc tại cột trống. Vì thế không quá i vòng mở hàng trước khi tăng ghép hoặc phát hiện không thể.

Mỗi vòng quét m cột để cập nhật minv,chọn delta và cập nhật thế năng. Lượt hàng i có cận O(im), cộng mọi i cho:

\[
O(n^2m).
\]

Khởi tạo cực tiểu hàng O(nm), đọc A cặp O(A) và khôi phục cuối O(n+m), đều nằm trong cận chung với n,m>=1. Khi n=m=N, cận trở thành O(N^3).

Hai ma trận dùng O(nm), các vector thế năng,bộ ghép và tìm kiếm dùng O(n+m). Tổng bộ nhớ O(nm+n+m). Danh sách cặp thưa vẫn được chuyển thành ma trận đầy đủ trong cách cài này, nên không báo bộ nhớ O(A) khi A rất nhỏ.

Nếu n>m, mã trả không thể trước các bước chính. Không tự chuyển vị ma trận rồi giữ nguyên yêu cầu “mọi người phải có việc”: chuyển vị đổi phía bắt buộc được phủ nếu không đồng thời điều chỉnh ý nghĩa mô hình.

### Dùng long long cho chi phí và độ chùng

Tổng nghiệm có đúng n cặp, mỗi trị tuyệt đối cost<=10^9, nên trị tuyệt đối tổng không vượt 3*10^11. Int 32 bit không đủ cho mọi tổng.

U,v,minv,delta,reducedCost cũng dùng long long. Chúng là những giá trị đã điều chỉnh, không nhất thiết có cùng trị tuyệt đối với một cost đầu vào. Phép tính cost-u-v phải được thực hiện bằng kiểu rộng ngay từ đầu.

INF được dành riêng cho chưa có đường tới một cột, không phải giá của một cặp thật. Mã không cộng delta=INF vào thế năng hoặc trừ từ minv=INF. Theo kích thước và miền chi phí đã chọn, các giá trị hữu hạn nằm trong phạm vi long long; khi tăng giới hạn, phải xét lại cả thế năng và biểu thức trung gian chứ không chỉ dòng tổng cuối.
## 11. Khi nào chỉ cần matching, khi nào cần luồng có chi phí?

### Chỉ kiểm tra có phân đủ hay không

Nếu không có cost và chỉ cần nhận mọi người vào những việc khác nhau, bài là tìm ghép cặp phủ hết phía người. Có thể dùng một thuật toán ghép cặp hai phía và kiểm tra kích thước bằng n.

Không cần tạo các thế năng hoặc một ma trận chi phí nếu mọi lựa chọn đều như nhau đối với mục tiêu. Nếu A rất nhỏ so với nm, biểu diễn bằng danh sách cặp được phép còn tránh lưu các ô cấm.

Đặt tất cả cost=0 rồi dùng Hungarian vẫn đúng về ý nghĩa trong giới hạn phù hợp, nhưng không tự là lựa chọn tốt nhất về thời gian,bộ nhớ. Một mô hình đúng và một cách cài phù hợp giới hạn là hai điều đều phải xem xét.

### Công việc có nhiều chỗ

Nếu việc j có sức chứa b[j]>1, một cột chỉ ghép một hàng không còn biểu diễn nguyên trạng bài. Có thể dùng mạng:

```text
S -> nguoi i -> nhom j -> T
```

Dung lượng nguồn->người bằng 1, người->nhóm bằng 1 nếu được phép, nhóm->đích bằng b[j]. Cost ở cạnh giữa bằng phí của cặp; các cạnh còn lại có cost=0.

Gửi đúng n đơn vị nếu bắt buộc nhận mọi người, rồi kiểm tra đã đạt n. Nếu mục tiêu nhận nhiều nhất rồi rẻ nhất, chạy đến max flow và tối ưu cost theo lượng.

Có thể nhân bản một nhóm thành b[j] cột nếu các chỗ hoàn toàn tương đương và số cột mới còn chấp nhận được. Nhưng kích thước ma trận tăng theo tổng b, không chỉ theo số nhóm. Các hoán vị giữa những chỗ giống nhau cũng tạo nhiều biểu diễn cho cùng một cách phân thực; không dùng số bộ ghép của ma trận mở rộng làm số cách phân người vào nhóm mà chưa loại đếm trùng.

### Ràng buộc phân tầng

Những hạn ngạch lồng nhau có thể được biểu diễn bằng các tầng dung lượng khi mỗi lựa chọn đi qua đúng những vùng chứa nó. Ví dụ nhóm thuộc một phòng ban, phòng ban có sức chứa tổng, có thể dùng nhóm->phòng ban->đích.

Hungarian một cột một chỗ không trực tiếp có một cạnh chung để giới hạn nhiều cột thuộc một phòng ban. Nhân bản thêm cột hoặc sửa cost không tự thêm được hạn ngạch ấy.

Với các tập hạn ngạch chồng lấn tùy ý, một đơn vị luồng đi qua một đường không tự đồng thời được tính vào nhiều tập không có cấu trúc lồng nhau. Phải chứng minh mạng biểu diễn đúng các ràng buộc, không chỉ vì min cost flow nhận được nhiều tầng đỉnh.

### Đầu vào thưa và ma trận dày

Hungarian trong bài quét m cột trong mỗi bước tìm đường, kể cả nhiều cặp bị cấm. Bộ nhớ vẫn O(nm).

Min cost flow có thể lưu danh sách cạnh được phép và thêm các cạnh nguồn,đích. Khi dữ liệu rất thưa, điều đó có thể có lợi, nhưng chi phí thuật toán còn phụ thuộc số lần tăng và phương pháp tìm đường rẻ nhất.

Không khẳng định một thuật toán luôn nhanh hơn chỉ bằng tên. Hãy tính số đỉnh,cạnh của mạng, số người hoặc lượng cần nhận, cùng cận của cách cài tìm đường thực tế.

## 12. Công việc giả phải có một ý nghĩa trong đề

### Cho phép một người không nhận việc

Có thể tạo các cột giả biểu diễn không nhận việc và đưa ra một phân công đủ hàng trong ma trận mới. Muốn mọi người đều có quyền bỏ, thường cần đủ số cột giả để nhiều người có thể đồng thời chọn phương án đó.

Một cột giả duy nhất với dung lượng một cặp chỉ cho nhiều nhất một người không nhận việc. Nó không biểu diễn “mỗi người đều có thể bỏ” nếu có thể cần bỏ nhiều người.

Chi phí người i tới một cột giả là chi phí hoặc mức phạt không nhận theo mô hình. Nếu bỏ miễn phí, cost=0. Cặp tới cột giả có thể phụ thuộc người, nhưng phải được thêm rõ ràng, không dùng ô cấm mặc định như một việc giả.

### Không nhận miễn phí không đồng nghĩa ưu tiên nhận nhiều nhất

Ví dụ một người có một việc thật giá 5 và một việc giả giá 0. Hungarian tối thiểu tổng sẽ chọn việc giả. Điều đó đúng với mục tiêu chọn việc hoặc bỏ miễn phí, nhưng sai với mục tiêu nhận nhiều nhất người trước chi phí.

Muốn mã hóa ưu tiên số lượng bằng một mức phạt lớn cho cột giả, phải chứng minh mức phạt vượt mọi biến động chi phí có thể ảnh hưởng thứ tự hai nghiệm khác số người nhận. Đồng thời tổng và các thế năng phải vừa kiểu số.

Một hướng khác là xác định số người nhận tối đa bằng matching, rồi giải chi phí ở đúng lượng ấy bằng mô hình thích hợp. Min-cost max-flow cũng trực tiếp thể hiện thứ tự tối đa lượng rồi tối thiểu cost mà không cần tự chọn một mức phạt tùy ý.

### Thêm hàng giả để vuông hóa

Nếu n<m và mọi người thật vẫn bắt buộc nhận một việc, có thể có một cách mở rộng bằng m-n hàng giả, cho hàng giả nhận những việc còn lại với cost=0. Trong một mô hình đúng, nghiệm trên ma trận vuông sẽ tương ứng nghiệm chữ nhật ở phần hàng thật.

Nhưng việc đó tăng số hàng lên m, có thể đổi cận từ O(n^2m) thành O(m^3), trong khi bản chữ nhật đã xử lý trực tiếp. Không vuông hóa chỉ vì một mã mẫu chỉ nhận ma trận vuông mà bỏ qua tác động kích thước.

Nếu n>m mà thêm cột giả để tiếp tục, ta đã cho phép một số người không có việc thật. Đó là thay đổi yêu cầu, không phải cách cứu một bài vốn bắt buộc phân đủ vào m việc thật.

### Không đồng nhất việc thật bỏ trống với người thật bỏ việc

Trong bài n<=m, cột chưa dùng được phép và không tạo phí. Không có nghĩa hàng được phép chưa dùng. Hai phía có các dấu bằng và dấu không bằng trong ràng buộc khác nhau.

Cũng không có nghĩa một người được nhận hai việc để lấp hết các cột. Nghiệm vẫn chọn đúng một cột cho mỗi hàng. Số việc bỏ trống không phải một đại lượng cần tối thiểu riêng vì khi nhận đủ n người, nó luôn bằng m-n.

## 13. Nếu mục tiêu thay đổi

### Tối đa tổng điểm

Nếu mọi người phải nhận đúng một việc và điểm của cặp là score[i][j], đặt cost=-score rồi chạy tối thiểu hóa. Các cặp bị cấm vẫn giữ allowed=false.

Chi phí âm được cách khởi tạo thế năng trong bài hỗ trợ. Không cần lấy một hằng số trừ score chỉ để tránh số âm. Nếu dùng phép đổi khác, phải chứng minh mọi nghiệm cùng lượng được đổi cùng một lượng tổng.

Không hiểu “điểm âm” là cặp bị cấm trừ khi đề quy định như vậy. Một điểm âm có thể là lựa chọn bắt buộc để phân đủ; cặp bị cấm là một điều kiện khả thi khác giá trị mục tiêu.

### Tối thiểu giá cao nhất trong các cặp chọn

Bài bottleneck assignment hỏi:

\[
\min_M\max_{(i,j)\in M}c[i][j],
\]

vẫn với một phân công đủ hàng. Nó khác tối thiểu tổng.

Ví dụ bảng:

| Người | A | B |
|---|---:|---:|
| 1 | 0 | 4 |
| 2 | 4 | 6 |

Phân 1-A,2-B có tổng 6 và giá lớn nhất 6. Phân 1-B,2-A có tổng 8 nhưng giá lớn nhất chỉ 4. Hungarian cho tổng nhỏ nhất chọn phương án đầu; nó không tự giải tiêu chí cạnh lớn nhất.

Có thể kiểm tra một ngưỡng X bằng cách chỉ giữ cặp được phép có cost<=X rồi tìm matching phủ mọi hàng. Nếu phủ được ở X, mọi ngưỡng lớn hơn cũng phủ được. Tính đơn điệu cho phép tìm ngưỡng nhỏ nhất trong các mức chi phí phù hợp.

Cần tính chi phí những lần kiểm tra matching và xử lý trường hợp ngay cả mọi cặp được phép cũng không phủ đủ. Không thay phép cộng cost trong Hungarian bằng max một cách máy móc rồi giữ cùng chứng minh thế năng.

### Vừa tối thiểu giá cao nhất, vừa tối thiểu tổng

Nếu đề ưu tiên bottleneck rồi đến tổng, trước hết tìm ngưỡng tốt nhất X. Sau đó chỉ giữ các cặp cost<=X và giải bài tổng nhỏ nhất trên các cặp còn lại.

Thứ tự đó phản ánh đúng hai tiêu chí. Tìm một nghiệm tổng nhỏ nhất trước rồi kiểm tra giá cao nhất của riêng nó có thể bỏ mất ngưỡng tốt hơn, như ví dụ hai người.

Nếu thứ tự ưu tiên đảo lại, cách ghép hai bước cũng phải đổi theo mục tiêu và cần một chứng minh tương ứng. Không coi hai phép tối ưu có thể hoán đổi tùy ý.

### Bắt buộc một cặp cụ thể

Nếu người i phải làm việc j, trước tiên kiểm tra cặp ấy được phép. Cố định cặp đó, loại người i và công việc j khỏi phần còn lại, rồi cộng chi phí c[i][j] vào kết quả của bài nhỏ.

Với nhiều cặp bắt buộc, kiểm tra không người hoặc việc nào bị dùng mâu thuẫn. Không chỉ giảm cost rất nhiều ở cặp bắt buộc rồi hy vọng thuật toán sẽ chọn: một mức thưởng tùy ý chưa biểu diễn ràng buộc cứng.

Nếu các cặp cố định không mâu thuẫn nhưng phần còn lại không thể phân đủ, toàn bài vẫn không khả thi. Một cặp hợp lệ riêng lẻ chưa bảo đảm có thể mở rộng thành phân công đủ.

### Chi phí có tương tác giữa các cặp

Hungarian tối ưu tổng của các cost riêng. Nếu chi phí phụ thuộc hai người được phân cạnh nhau, số nhóm được mở hoặc việc hai công việc có cùng máy, không thể tóm tắt bằng một ma trận cost[i][j] cố định mà không có lập luận thêm.

Ví dụ cùng giao người 1 và 2 vào một loại công việc được thưởng chung không phải một khoản cố định của từng cặp nếu thưởng chỉ xuất hiện khi cả hai lựa chọn cùng có. Cần một mô hình giữ được sự tương tác hoặc khai thác cấu trúc khác của đề.

Không phải mọi bài có một bảng chi phí ban đầu đều là bài phân công tuyến tính. Kiểm tra cả ràng buộc lẫn cách tính tổng cuối.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Có người và việc là dùng một thuật toán bất kỳ mang tên matching | Có thể tối ưu sai số lượng hoặc chi phí | Xác định phía phải phủ và mục tiêu |
| Chốt cặp rẻ nhất rồi xóa hàng,cột | Có thể chặn một người ít lựa chọn hoặc tổng rất đắt | Dùng đường đổi ghép có chứng minh |
| Chỉ kiểm tra n<=m và mỗi hàng có một cặp | Một tập hàng vẫn có thể thiếu cột chung | Để thuật toán kiểm tra ghép đủ hoặc điều kiện tương đương |
| Ô cấm có cost mặc định 0 mà không có allowed | Chọn một cặp không tồn tại như việc miễn phí | Tách khả thi khỏi giá trị cost |
| Thêm giá cấm rất lớn rồi không kiểm tra nghiệm cuối | Có thể in một phân công dùng cặp bị cấm | Dùng mô hình ô cấm rõ ràng hoặc kiểm tra đầy đủ phương án thay thế |
| Delta chỉ chọn giữa cạnh của hàng vừa mở | Bỏ minv tốt từ những hàng trước trong cây | Luôn xét minv hiện tại của mọi cột ngoài cây |
| Trừ delta khỏi INF | Tạo một giá trị hữu hạn giả | Chỉ điều chỉnh minv hữu hạn |
| Không xử lý j1=-1 | Có thể cập nhật thế năng bằng INF hoặc truy cập sai | Kết luận không thể khi không có cột tới được mới |
| Cộng thế năng sai dấu | Mất bất đẳng thức cost-u-v>=0 | Tăng u của hàng trong cây, giảm v của cột trong cây |
| Dùng cách khởi tạo khác nhưng vẫn đọc -v[0] không xét lại | Có thể không bằng tổng chi phí thật | Tính tổng từ các cặp thật hoặc chứng minh công thức riêng |
| Xuất p[0] thành một việc giả | Thay điều kiện phân đủ | Cột 0 chỉ phục vụ đường tăng |
| Dùng bộ ghép lúc giữa quá trình làm kết quả cuối | Một hàng có thể đã chuyển việc | Khôi phục sau mọi lượt thành công |
| Dùng một cột giả cho mọi người được phép bỏ | Chỉ một người có thể dùng cột ấy | Tính số cột giả và chi phí theo mô hình |
| Thêm dummy miễn phí rồi vẫn đòi nhận nhiều người nhất | Thuật toán có thể thích bỏ người để rẻ | Giữ đúng thứ tự ưu tiên hoặc mô hình lượng |
| Chuyển vị khi n>m mà không đổi yêu cầu phủ | Trả bài phủ công việc thay vì phủ người | Giữ đúng phía bắt buộc hoặc báo không thể |
| Công việc nhiều chỗ nhưng mỗi việc vẫn là một cột đơn | Đánh giá thiếu sức chứa | Dùng luồng hoặc nhân bản có phân tích kích thước |
| Tối ưu tổng nhưng đề hỏi giá lớn nhất | Kết quả có thể khác | Dùng kiểm tra ngưỡng và mô hình mục tiêu đúng |
| Int chứa cost riêng nhưng không chứa tổng hoặc thế năng | Tràn trong so sánh và kết quả | Dùng kiểu rộng cho mọi biểu thức chi phí |
| Đếm số assignment cột giả như số cách phân thực | Các cột tương đương tạo nhiều biểu diễn | Xác định quan hệ nghiệm và cách loại đếm trùng |
| Sửa một cost rồi dùng bộ ghép cũ như nghiệm đã tối ưu | Các thế năng,cặp chọn có thể không còn đúng | Chạy lại hoặc dùng phương pháp duy trì riêng |

Khi số cặp đủ nhưng tổng quá cao, có thể kiểm tra các bất đẳng thức thế năng và tính chặt của các cạnh chọn. Khi mã báo không thể trên một dữ liệu có nghiệm nhỏ, kiểm tra cách giữ minv cũ và cặp bị cấm trước khi sửa ngẫu nhiên quy tắc cập nhật thế năng.

Nếu một điều kiện bị cấm chỉ được biểu diễn bằng một con số cost, hãy hỏi thuật toán sẽ làm gì khi không còn lựa chọn khác. Một ràng buộc cứng không thể biến thành lựa chọn đắt nhưng hợp lệ chỉ vì cần phân đủ.
## 15. Bộ ca tự kiểm thử

Các ca trong bảng thuộc bài bắt buộc mọi người nhận đúng một việc, công việc dùng tối đa một lần.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một người,một việc được phép | Cost dương,0 hoặc âm | Chọn đúng cặp, tổng bằng cost |
| Một người không có cặp | A=0 | IMPOSSIBLE |
| Nhiều người hơn việc | N>m dù mọi cặp được phép | IMPOSSIBLE |
| Mỗi hàng có cạnh nhưng thiếu cột chung | Ba người chỉ dùng hai việc | Phát hiện thiếu ghép đủ, không tạo việc giả |
| Ma trận chữ nhật | M>n,có nhiều cột không dùng | Phủ mọi hàng, không ép dùng hết cột |
| Chỉ có một phân công | Mỗi người buộc một việc riêng | Tổng và assigned xác định |
| Cần chuyển người đã ghép | Ma trận 1,2 và 1,100 | Tổng 3, không chốt tham lam |
| Minv cũ cần được giữ | Một hàng chỉ có cột 1, hàng sau có cột 1 và 2 | Không loại cột 2 khi mở lại hàng đầu |
| Nhiều chi phí bằng nhau | Mọi cặp được phép giá 0 | Nghiệm bất kỳ đủ hàng, tổng 0 |
| Chi phí âm và cặp cấm | Những ô âm có thể tranh cùng cột | Giữ điều kiện khả thi và tổng có dấu |
| Không có cặp giá rẻ nhưng vẫn phân đủ | Mọi cặp bắt buộc đều đắt | Không trả không thể chỉ vì tổng dương |
| Tổng vượt int | Nhiều cặp giá 10^9 | Dùng long long cho tổng |
| Chỉ một tập hàng bị nghẽn | Vẫn có nhiều cột khác ở vùng ngoài | Tìm đúng điều kiện không có đường tăng |
| Hoán vị hàng và cột | Ánh xạ dữ liệu nhất quán | Tối ưu không phụ thuộc số hiệu |

### Ca giữ minv từ một hàng trước

Dữ liệu vào:

```text
2 2 3
1 1 0
2 1 0
2 2 5
```

Kết quả:

```text
5
1 2
```

Sau khi ghép hàng 1 với cột 1, hàng 2 bắt đầu tìm. Nó tạo minv[1]=0,minv[2]=5 rồi mở cột 1 vì chi phí nhỏ hơn. Hàng đang ghép với cột 1 là hàng 1, không có cặp tới cột 2.

Tuy nhiên minv[2]=5 từ hàng 2 vẫn là một lựa chọn hợp lệ và phải tiếp tục được xét. Thuật toán điều chỉnh thế năng tới cột 2 trống rồi ghép hàng 2 ở đó.

Nếu nhánh chọn delta được đặt bên trong điều kiện allowed của hàng 1 vừa mở, chương trình có thể báo không thể dù phân công rõ ràng tồn tại. Ca này kiểm tra một chi tiết của hỗ trợ ô cấm mà dữ liệu ma trận đầy đủ không làm lộ.

### Ca âm trên ma trận chữ nhật

Dữ liệu vào:

```text
2 3 6
1 1 -5
1 2 -1
1 3 2
2 1 -4
2 2 3
2 3 -2
```

Kết quả:

```text
-7
1 3
```

Người 1 nhận việc 1 giá -5, người 2 nhận việc 3 giá -2. Dùng việc 1 cho người 2 và việc 2 cho người 1 chỉ có tổng -5, kém hơn mục tiêu tối thiểu là -7.

Chi phí âm không phải dấu không thể. Nếu một ca có tổng tối ưu -1 thì vẫn cần in -1 cùng dãy assigned hợp lệ; chuỗi IMPOSSIBLE mới biểu diễn không tồn tại nghiệm theo định dạng bài.

### Ca không đủ do một tập người chung ít lựa chọn

Dữ liệu vào:

```text
3 3 6
1 1 0
1 2 1
2 1 2
2 2 3
3 1 4
3 2 5
```

Kết quả:

```text
IMPOSSIBLE
```

Mỗi hàng có hai cặp phù hợp, số việc bằng số người, nhưng cả ba người chỉ dùng được hai cột. Một kiểm tra chỉ tìm hàng rỗng không phát hiện được ca này.

Không gán công việc 3 vì ô ấy được khởi tạo cost=0. Allowed của mọi cặp tới 3 đều false nên nó không là một lựa chọn dù dữ liệu cost chưa có một giá trị nhập riêng.

## 16. Đối chiếu và chứng nhận kết quả

### Kiểm tra phân công được in

Với một kết quả không phải IMPOSSIBLE:

1. Có đúng n số assigned, mỗi số trong đoạn 1 tới m.
2. Không có cột nào xuất hiện hai lần.
3. Mỗi cặp (i,assigned[i]) có allowed=true.
4. Tổng cost của chính các cặp đó bằng tổng đã báo.
5. Tổng đó bằng giá trị tối ưu tham chiếu khi kiểm tra tính tối ưu.

Các điều kiện 1 tới 4 chỉ xác nhận một nghiệm hợp lệ và tổng đúng với nó. Một bộ ghép dùng những cặp rất đắt vẫn có thể qua các kiểm tra ấy, nên cần cận dưới hoặc đối chiếu độc lập để xác nhận tối ưu.

Không so assigned với duy nhất một mẫu khi có nhiều nghiệm bằng giá. Những cột khác nhau có thể cho cùng tổng nhỏ nhất; thứ tự tìm đường và phá hòa được phép chọn một trong số đó.

### Vét cạn trên ma trận nhỏ

Với n,m nhỏ, chẳng hạn n<=7,m<=9, quay lui theo từng người:

- Chọn một cột chưa dùng và được phép cho người hiện tại.
- Đánh dấu cột, cộng cost, xử lý người tiếp theo.
- Quay lui để thử lựa chọn khác.
- Khi đã phân đủ n hàng, cập nhật tổng nhỏ nhất.

Không thêm lựa chọn bỏ người trong bản tham chiếu của bài chính. Nếu không có một nhánh nào tới đủ hàng, kết luận không thể.

Vì cost có thể âm, không cắt một nhánh chỉ vì tổng tạm thời đã lớn hơn best toàn cục: các hàng chưa chọn có thể đóng góp số âm để làm tổng cuối nhỏ hơn. Muốn cắt cần một cận dưới hợp lệ cho chi phí còn lại. Với dữ liệu nhỏ để đối chiếu, có thể bỏ cắt nhánh cho đơn giản.

Sinh cả ô cấm,chi phí âm,0,dương và nhiều giá bằng nhau. Các ma trận đầy đủ với chi phí dương phân biệt không kiểm tra hết những hợp đồng của bản cài hỗ trợ cặp cấm.

### Đối chiếu với một mô hình min cost flow

Trên dữ liệu vừa đủ nhỏ, dựng mạng nguồn->người->việc->đích, mọi cạnh nguồn và cạnh việc->đích dung lượng 1. Cạnh giữa chỉ có cho cặp được phép, mang cost gốc.

Tìm chi phí nhỏ nhất cho đúng n đơn vị. Nếu không gửi đủ n, kết luận không thể. Nếu đủ, so tổng với Hungarian; dãy cặp cụ thể không bắt buộc giống nhau khi có nhiều nghiệm tối ưu.

Một bản đường tăng dùng Bellman–Ford có thể làm tham chiếu với chi phí âm trong mạng phân lớp ban đầu không có chu trình âm. Nếu dùng Dijkstra với thế năng, phải xác nhận điều kiện rút gọn riêng; không tạo một mã tham chiếu thiếu giả thiết rồi dùng nó để đánh giá Hungarian.

Hai phương pháp chia sẻ cách mô hình hóa nhưng có cấu trúc tìm kiếm khác nhau. Vét cạn trực tiếp trên những ca rất nhỏ tiếp tục giúp xác nhận rằng cả hai đang giải đúng yêu cầu phủ hàng và cặp bị cấm.

### Chứng nhận cận dưới bằng thế năng

Trong một bản tự kiểm thử có giữ lại u và v cuối, có thể kiểm tra:

\[
u[i]+v[j]\le c[i][j]
\quad\text{với mọi cặp được phép},
\qquad v[j]\le0.
\]

Với mỗi cặp chọn, cần dấu bằng. Với mỗi cột không chọn, cần v[j]=0. Khi ấy:

\[
\text{tổng phân công}
=\sum_i u[i]+\sum_{j=1}^{m}v[j]
\]

vừa là chi phí của nghiệm thật vừa là cận dưới của mọi nghiệm. Đây là chứng nhận tối ưu có thể kiểm tra bằng cách quét ma trận, không cần tin toàn bộ lịch tìm đường.

Không đưa v[0] của cột giả vào tổng chứng nhận. Không kiểm tra bất đẳng thức cost ở ô bị cấm: những ô ấy không phải một lựa chọn và số cost mặc định không có ý nghĩa chi phí thật.

Nếu giữ số nguyên chính xác theo đề, các kiểm tra dùng dấu bằng số nguyên, không cần một epsilon của số thực. Một bản mở rộng sang cost thực cần xem lại sai số khi xét cạnh chặt và cập nhật delta.

### Chứng nhận trường hợp không thể

Nếu n>m hoặc có hàng không có cặp, lý do thất bại trực tiếp đã rõ. Trong trường hợp tìm kiếm bị nghẽn, có thể giữ những hàng đạt tới R và những cột đã mở C khi mọi minv ngoài cây là INF.

Kiểm tra mọi cột phù hợp của R đều nằm trong C và |R|>|C|. Không thể giao các hàng ấy vào những việc phân biệt trong một tập cột nhỏ hơn, nên không có phân công đủ.

Mã chính chỉ xuất IMPOSSIBLE, không lưu thêm chứng nhận theo định dạng đầu ra. Khi gỡ lỗi trên dữ liệu nhỏ, R,C giúp phân biệt thật sự thiếu lựa chọn với lỗi bỏ minv hữu hạn hoặc lỗi allowed.

Một lần không tìm được đường trong thuật toán sai không tự là bằng chứng không thể. Chứng nhận về tập hàng và tập cột phải được kiểm tra theo chính danh sách cặp gốc.

### Các phép biến đổi dữ liệu

Trong bài phân đủ n người:

- Đổi thứ tự dòng cặp được phép không đổi tính khả thi và tổng tối ưu.
- Hoán vị hàng hoặc cột giữ tổng tối ưu nếu ánh xạ mọi cặp tương ứng; assigned cần đổi nhãn theo phép hoán vị.
- Cộng cùng hằng số k vào mọi cặp được phép làm tổng tối ưu tăng n*k và giữ các nghiệm tối ưu.
- Cộng riêng hằng số r[i] vào mọi cặp được phép của hàng i làm tổng tăng sum r[i], vì mỗi hàng được dùng đúng một lần.
- Nhân mọi cost với cùng số dương giữ thứ tự tối ưu và nhân tổng, nếu số học vẫn trong giới hạn.
- Thêm một cặp được phép không làm mất tính khả thi; nếu trước đó đã khả thi, tổng tối ưu không tăng.
- Xóa một cặp không thể tạo thêm một nghiệm rẻ hơn; nó có thể làm toàn bài không thể.

Cộng một số khác nhau cho từng cột không giữ thứ tự tối ưu chung trong ma trận chữ nhật. Những nghiệm có thể dùng các tập cột khác nhau. Ví dụ một người có hai việc đều giá 0, cộng 10 riêng vào cột 1 làm cột 2 trở thành lựa chọn tốt hơn.

Với ma trận vuông và mọi hàng,cột đều được ghép, cộng riêng từng hằng số cột làm mọi nghiệm đổi cùng tổng các hằng số đó. Sự khác nhau đến từ tập đối tượng nào bắt buộc được sử dụng, không chỉ từ công thức biến đổi cost.

Những quan hệ này hỗ trợ bắt lỗi nhưng không thay thế một đối chiếu tối ưu. Một thuật toán tham lam sai vẫn có thể giữ tính bất biến theo đổi thứ tự dòng hoặc cộng một hằng số toàn bảng.

### Kiểm tra giới hạn lớn

Ma trận gần kích thước tối đa kiểm tra các vòng quét m cột và cấp phát O(nm). Nhiều hàng cùng có cực tiểu ở một cột kiểm tra các chuỗi đổi ghép và điều chỉnh thế năng, thay vì chỉ dữ liệu mà mỗi hàng lập tức nhận một cột trống.

Một tập hàng gần cuối chỉ dùng quá ít cột kiểm tra thất bại sau nhiều lượt, không chỉ thất bại ngay ở hàng rỗng. Nhiều ô bị cấm kiểm tra việc chọn minv hữu hạn cũ giữa những lần mở các hàng không có cùng danh sách phù hợp.

Tổng những cost cỡ 10^9 kiểm tra kiểu 64 bit. Các giá âm lớn theo trị tuyệt đối kiểm tra cost-u-v có dùng kiểu có dấu đủ rộng hay không. Không mở rộng giới hạn tới số nguyên cực tiểu rồi lấy đối dấu mà chưa xét kiểu nếu đổi bài sang tối đa điểm.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 17. Câu hỏi tự kiểm tra

### Câu 1. Có bảng người–việc là luôn dùng Hungarian không?

Không. Cần biết mỗi bên dùng mấy lần, có bắt buộc phủ đủ không và tối ưu số lượng,tổng chi phí hay giá cao nhất. Matching hoặc mạng luồng có thể phù hợp hơn với những yêu cầu khác.

### Câu 2. N<=m và mỗi người có một lựa chọn đã đủ chưa?

Chưa. Nhiều người có thể cùng chỉ nhận được một tập việc quá nhỏ. Cần một ghép đủ thực sự hoặc một điều kiện bảo đảm tương đương trên mọi tập hàng.

### Câu 3. Cặp bị cấm có thể đặt cost=0 không?

Không nếu không có dấu allowed riêng. Chi phí 0 là một lựa chọn hợp lệ miễn phí, còn bị cấm là không thuộc miền nghiệm. Mã bài dùng một ma trận khả thi tách khỏi cost.

### Câu 4. Vì sao khởi tạo u bằng cực tiểu từng hàng?

Để u[i]+v[j]<=cost[i][j] ngay từ đầu với v=0, kể cả khi cost âm. Các chi phí rút gọn không âm và có ý nghĩa độ chùng của những lựa chọn được phép.

### Câu 5. Minv chỉ được lấy từ hàng vừa mở phải không?

Không. Nó là độ chùng tốt nhất từ mọi hàng đã đạt tới trong cây tìm kiếm. Một giá trị cũ vẫn phải được xét dù hàng hiện tại không có cạnh tới cột ấy.

### Câu 6. Cột giả 0 có được giao cho một người không?

Không. Nó giữ hàng đang cần ghép để khởi đầu và truy vết đường xen kẽ. Chỉ cột 1 tới m là công việc thật trong đầu ra.

### Câu 7. Vì sao có thể chứng minh tối ưu bằng u,v?

Các bất đẳng thức thế năng tạo một cận dưới cho mọi phân công đủ. Bộ ghép chỉ dùng cạnh chặt và các cột không dùng có v=0, nên chi phí của nó đạt đúng cận dưới ấy.

### Câu 8. Mỗi việc nhận nhiều người thì một cột vẫn đủ không?

Không trong bộ ghép một-một. Có thể dùng mạng luồng với dung lượng nhóm hoặc nhân bản chỗ nếu kích thước và ý nghĩa phù hợp. Cần tính cả lượng cột mới và nguy cơ nhiều biểu diễn cho một cách phân thực.

### Câu 9. Thêm việc giả miễn phí có giữ mục tiêu nhận nhiều người nhất không?

Không tự động. Nó cho phép bỏ người với phí 0, có thể được ưu tiên hơn một việc thật đắt. Muốn số lượng ưu tiên trước chi phí cần mô hình hoặc mức phạt đã được chứng minh tương ứng.

### Câu 10. Tổng nhỏ nhất có luôn làm giá cặp lớn nhất nhỏ nhất không?

Không. Ma trận 0,4 và 4,6 có nghiệm tổng 6 với cực đại 6, còn nghiệm tổng 8 có cực đại 4. Hai tiêu chí có thể chọn những phân công khác nhau.

### Câu 11. Khi không tìm được minv hữu hạn thì điều gì chứng minh không thể?

Các hàng đạt tới có mọi việc phù hợp nằm trong các cột đã mở, nhưng có nhiều hàng hơn cột. Không thể phân các hàng đó vào những việc khác nhau. Không phải chỉ do một lần chọn delta tình cờ thất bại.

### Câu 12. Vì sao mã cộng lại tổng từ assigned thay vì đọc -v[0]?

Cách khởi tạo u bằng cực tiểu hàng làm biến giả v[0] không được mặc định có cùng công thức đáp án của mọi mẫu Hungarian khác. Tổng của những cặp thật luôn có ý nghĩa trực tiếp và dễ kiểm tra.

Giải bài phân công bắt đầu từ ràng buộc dùng các đối tượng và thứ tự mục tiêu. Với phủ đủ hàng một-một theo tổng chi phí, Hungarian chữ nhật dùng thế năng và đường xen kẽ để tìm một nghiệm đạt cận dưới. Khi đổi sang nhiều chỗ,cho phép bỏ người,ngưỡng cực đại hoặc chi phí tương tác, cần chọn lại mô hình thay vì sửa vài hằng số của cùng một ma trận.