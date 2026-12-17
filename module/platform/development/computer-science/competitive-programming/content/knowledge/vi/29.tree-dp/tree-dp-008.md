# Khôi phục nghiệm từ quyết định của các trạng thái trên cây

## 1. Giá trị tối ưu chưa phải một nghiệm hoàn chỉnh

Một bảng DP có thể cho biết tổng lợi ích lớn nhất, chi phí nhỏ nhất, số đỉnh tối ưu hoặc một trạng thái có thể đạt được hay không.

Nhưng đề bài thường còn yêu cầu in:

- Những đỉnh được chọn.
- Những cạnh được dùng.
- Trạng thái gán cho mỗi đỉnh.
- Cách phân phối một ngân sách giữa các cây con.

Đây là bước **khôi phục nghiệm**, thường gọi là truy vết.

Bảng giá trị chỉ trả lời “tốt nhất bằng bao nhiêu”. Truy vết phải trả lời thêm:

> Ở trạng thái này, ta đã dùng những trạng thái con nào và những quyết định đó ghép thành một cấu hình hợp lệ ra sao?

Một lời giải có thể tính đúng giá trị nhưng in tập đỉnh sai vì chọn trạng thái con không tương thích với cha, bỏ quên các hậu duệ của một đỉnh không chọn, không cập nhật ngân sách khi truy ngược hoặc dùng quyết định của một trạng thái không thể.

Bài học xây dựng quy trình khôi phục có chứng minh, với hai ví dụ:

1. Tập độc lập trọng số lớn nhất trên cây, có đỉnh bị bắt buộc chọn hoặc không chọn.
2. Chọn đúng \(K\) đỉnh tạo thành một tập liên thông chứa gốc, với DP ghép lần lượt các con.

Hai ví dụ giúp phân biệt truy vết theo trạng thái đỉnh với truy vết qua lịch sử các bước gộp.

## 2. Xác định một trạng thái cần những thông tin nào

### 2.1. Ý nghĩa trạng thái là hợp đồng của truy vết

Ví dụ:

\[
dp[u][s]
\]

là giá trị tốt nhất trong cây con của \(u\), khi \(u\) có trạng thái \(s\).

Khi truy vết cặp \((u,s)\), phải dựng một cấu hình:

- Chỉ dùng các đỉnh trong cây con \(u\).
- Có đúng trạng thái \(s\) tại \(u\).
- Thỏa mọi ràng buộc nội bộ.
- Có tổng giá trị đúng bằng `dp[u][s]`.

Không chỉ chọn một tập “trông hợp lệ” có giá trị gần hoặc không nhỏ hơn một ngưỡng. Nó phải đạt chính trạng thái đang khôi phục.

### 2.2. Trạng thái có thể có nhiều chiều

Nếu:

\[
dp[u][s][k],
\]

truy vết phải mang đủ \((u,s,k)\). Chỉ giữ \(u,s\) sẽ quên điều kiện số lượng.

Nếu trạng thái còn có cờ “đã dùng kỹ năng”, “đã phủ” hoặc “đang nối với phía cha”, những cờ đó cũng thuộc bài toán khôi phục.

Một stack chỉ chứa đỉnh là đủ khi mọi thông tin còn lại đã được xác định duy nhất và có thể suy ra. Không bỏ các chiều chỉ để phần tử ngắn hơn.

### 2.3. Trạng thái không thể không có nghiệm để truy vết

Tách rõ một trạng thái khả thi có giá trị \(0\) hoặc âm với một trạng thái không khả thi.

Có thể dùng:

~~~cpp
struct Cell {
    bool possible = false;
    long long value = 0;
};
~~~

Chỉ bắt đầu hoặc tiếp tục truy vết một cell khả thi.

Nếu dùng sentinel vô cùng, phải kiểm tra sentinel trước. Không lấy giá trị số giả của một cell không thể rồi tìm các con có tổng bằng nó.

## 3. Hai cách lưu dấu vết

### 3.1. Lưu quyết định lúc tính DP

Khi một chuyển trạng thái tốt nhất được nhận, lưu dữ liệu đủ để dựng lại nó:

~~~text
trạng thái con đã chọn
số lượng cấp cho con
trạng thái trước khi ghép
mã cạnh hoặc thao tác
~~~

Ưu điểm:

- Truy vết đi theo dữ liệu đã ghi, không tìm lại toàn bộ chuyển.
- Thích hợp khi một trạng thái có nhiều phương án chuyển.
- Dễ giữ nhất quán với quy tắc hòa.

Chi phí là bộ nhớ cho dấu vết. Cần tính theo số trạng thái và số giai đoạn ghép thật sự.

### 3.2. Tính lại quyết định từ bảng đã có

Nếu mỗi con chỉ có vài trạng thái, khi truy vết có thể xét lại trạng thái nào hợp lệ dưới cha và trạng thái nào đạt min hoặc max đã dùng.

Với hai trạng thái trên mỗi cạnh, việc chọn lại chỉ tốn hằng số thời gian mỗi cạnh, nên tổng vẫn \(O(n)\).

Cách này giảm dữ liệu phải lưu, nhưng cần các bảng làm căn cứ vẫn còn tồn tại.

### 3.3. Không phải lúc nào bảng cuối cũng đủ

Trong DP ghép các con theo từng bước, bảng cuối chỉ chứa kết quả sau khi gộp tất cả con.

Nếu truy vết con cuối rồi quay về một tổng nhỏ hơn của các con trước, cần biết con đó nhận bao nhiêu ngân sách và trạng thái trước bước ghép là gì.

Nếu các bảng trung gian đã bị ghi đè, không thể tùy ý đọc chúng từ bảng cuối.

Có thể lưu quyết định từng giai đoạn hoặc tính lại phần DP cần thiết với một phân tích chi phí riêng. Không xem truy vết là miễn phí nếu nó phải tính lại nhiều lần.

## 4. Bắt đầu từ trạng thái gốc đúng

### 4.1. Tối ưu trên nhiều trạng thái gốc

Nếu đề không cố định trạng thái gốc:

\[
answer=\max_s dp[root][s]
\]

hoặc min tương ứng. Chọn một \(s\) khả thi đạt giá trị đó để bắt đầu.

Nếu gốc bắt buộc chọn, không dùng một trạng thái gốc không chọn chỉ vì có cùng giá trị.

Nếu đề cần đúng \(K\) đỉnh, bắt đầu từ hàng số lượng \(K\), không dùng một hàng khác vì rẻ hơn hoặc bằng nhau.

### 4.2. Tập rỗng có thể hợp lệ

Trong bài tối đa hóa trọng số tập độc lập, nếu cho phép rỗng và mọi trọng số âm, tập rỗng giá trị \(0\) là đáp án đúng.

In không có đỉnh nào không đồng nghĩa truy vết thất bại.

Ngược lại, nếu đề bắt buộc không rỗng hoặc force chọn một đỉnh âm, tối ưu có thể âm. Không chặn đáp án về \(0\) rồi in tập rỗng vi phạm đề.

### 4.3. Nhiều trạng thái hòa nhau

Nếu đề cho bất kỳ nghiệm tối ưu, có thể chọn một trạng thái hòa bất kỳ.

Nếu có ưu tiên phụ, phải đưa tiêu chí vào so sánh hoặc trạng thái: ít đỉnh nhất trong các nghiệm cùng giá trị, một đại lượng thứ hai hoặc thứ tự từ điển cụ thể.

Chỉ viết “ưu tiên trạng thái \(0\) khi hòa” chưa chứng minh tập in có ít đỉnh nhất. Trạng thái \(0\) tại đỉnh hiện tại vẫn có thể chọn nhiều đỉnh sâu bên dưới.

## 5. Ví dụ hai trạng thái: tập độc lập trọng số lớn nhất

### 5.1. Ràng buộc trên cạnh

Một tập độc lập không chứa hai đỉnh kề nhau. Mỗi đỉnh \(u\) có trọng số \(w[u]\).

Chọn gốc để định nghĩa cha và con. Đặt:

\[
dp[u][0]
=
\text{tối ưu trong cây con }u,\ u\text{ không chọn},
\]

\[
dp[u][1]
=
\text{tối ưu trong cây con }u,\ u\text{ được chọn}.
\]

Khi các trạng thái khả thi:

\[
dp[u][0]
=
\sum_{\text{con }v}\max(dp[v][0],dp[v][1]),
\]

\[
dp[u][1]
=
w[u]+\sum_{\text{con }v}dp[v][0].
\]

Nếu \(u\) chọn, con phải không chọn. Nếu \(u\) không chọn, con có thể chọn hoặc không.

### 5.2. Quyết định cho mỗi cạnh

Với mỗi đỉnh con \(v\), lưu:

\[
take[v][s]
=
\text{trạng thái của }v\text{ khi cha ở trạng thái }s.
\]

Vì cây có một cha cho mỗi đỉnh không phải gốc, chỉ số \(v\) có thể đại diện cạnh từ cha tới nó.

- `take[v][1]` chỉ có thể là \(0\), nếu cell đó khả thi.
- `take[v][0]` là một trạng thái khả thi đạt max ở \(v\).

Dấu vết gắn với trạng thái cha, không chỉ một lựa chọn duy nhất cho \(v\). Lựa chọn tốt khi cha không chọn có thể bị cấm khi cha chọn.

### 5.3. Không dừng ở đỉnh không chọn

Nếu \((u,0)\) đang được khôi phục, vẫn phải đi vào mọi con với trạng thái đã quyết định. Các con hoặc cháu có thể được chọn.

Ngay cả khi \((u,1)\) làm con \(v\) nhận trạng thái \(0\), các cháu của \(u\) vẫn có thể nhận trạng thái \(1\).

Tập được chọn không phải một cây duyệt chỉ đi qua các đỉnh chọn. Đỉnh không chọn vẫn cần được xử lý để biết quyết định ở phía dưới.

### 5.4. Force cục bộ

Mỗi đỉnh có thể tự do (force \(-1\)), bắt buộc không chọn (force \(0\)) hoặc bắt buộc chọn (force \(1\)).

Trạng thái bị cấm là không khả thi. Khi chọn trạng thái con để lưu dấu vết, bỏ qua cell không khả thi.

Nếu không còn trạng thái con tương thích, trạng thái cha hiện tại cũng không khả thi. Quyết định đã ghi một phần cho trạng thái cha thất bại không được dùng để truy vết từ một đáp án hợp lệ.

## 6. Chương trình C++17 lưu quyết định cha-con

### 6.1. Đầu vào và đầu ra

Đầu vào:

~~~text
n
w[0] w[1] ... w[n-1]
force[0] force[1] ... force[n-1]
n - 1 dòng cạnh u v
~~~

Giả sử:

- \(1\le n\le200\,000\).
- \(|w[u]|\le10^9\).
- Force nhận \(-1,0,1\) như đã định nghĩa.
- Đỉnh từ \(0\) đến \(n-1\).
- Đầu vào là cây vô hướng liên thông hợp lệ.
- Tập rỗng được phép nếu không vi phạm force.

Nếu vô nghiệm, in `IMPOSSIBLE`. Nếu có:

- Dòng đầu `VALUE answer`.
- Dòng thứ hai là số đỉnh chọn.
- Dòng thứ ba liệt kê mã đỉnh tăng dần, có thể rỗng.

### 6.2. Mã nguồn

~~~cpp
#include <array>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

struct Cell {
    bool possible = false;
    long long value = 0;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<long long> weight(n);
    for (long long& x : weight) {
        cin >> x;
    }

    vector<int> force(n);
    for (int& x : force) {
        cin >> x;
    }

    vector<vector<int>> adj(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    vector<int> parent(n, -1);
    vector<int> order;
    order.reserve(n);

    parent[0] = 0;
    order.push_back(0);

    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];

        for (int v : adj[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            order.push_back(v);
        }
    }

    vector<array<Cell, 2>> dp(n);
    vector<array<int, 2>> take(n, array<int, 2>{-1, -1});

    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];

        for (int s = 0; s < 2; ++s) {
            if (force[u] != -1 && force[u] != s) {
                continue;
            }

            bool possible = true;
            long long value = (s == 1 ? weight[u] : 0);

            for (int v : adj[u]) {
                if (parent[v] != u) {
                    continue;
                }

                int chosen = -1;
                for (int t = 0; t < 2; ++t) {
                    if ((s == 1 && t == 1) || !dp[v][t].possible) {
                        continue;
                    }

                    if (chosen == -1 ||
                        dp[v][t].value > dp[v][chosen].value) {
                        chosen = t;
                    }
                }

                take[v][s] = chosen;

                if (chosen == -1) {
                    possible = false;
                    break;
                }

                value += dp[v][chosen].value;
            }

            dp[u][s] = Cell{possible, possible ? value : 0};
        }
    }

    int root_state = -1;
    for (int s = 0; s < 2; ++s) {
        if (!dp[0][s].possible) {
            continue;
        }

        if (root_state == -1 ||
            dp[0][s].value > dp[0][root_state].value) {
            root_state = s;
        }
    }

    if (root_state == -1) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    vector<char> selected(n, false);
    vector<pair<int, int>> pending;
    pending.push_back({0, root_state});

    while (!pending.empty()) {
        auto [u, s] = pending.back();
        pending.pop_back();

        selected[u] = (s == 1);

        for (int v : adj[u]) {
            if (parent[v] != u) {
                continue;
            }

            // Cell cha khả thi bảo đảm quyết định này tồn tại.
            int child_state = take[v][s];
            pending.push_back({v, child_state});
        }
    }

    int count = 0;
    for (char x : selected) {
        count += static_cast<int>(x);
    }

    cout << "VALUE " << dp[0][root_state].value << '\n';
    cout << count << '\n';

    bool first = true;
    for (int u = 0; u < n; ++u) {
        if (selected[u]) {
            if (!first) {
                cout << ' ';
            }
            first = false;
            cout << u;
        }
    }
    cout << '\n';

    return 0;
}
~~~

### 6.3. Vì sao quyết định có thể lưu theo đỉnh con?

Mỗi đỉnh không phải gốc có đúng một cha trong cây được định hướng.

Vì vậy, `take[v][s]` biết rõ:

- Cạnh nào đang xét: cạnh cha của \(v\).
- Trạng thái phía cha: \(s\).
- Trạng thái con nhận được.

Nếu một bài có nhiều cạnh quan hệ khác nhau hoặc một cấu trúc không là cây, cách đánh chỉ số này cần được xem lại.

Gốc không dùng `take[root]`. Trạng thái gốc được chọn từ hai cell gốc riêng.

### 6.4. Các giá trị dấu vết chưa hoàn chỉnh không được dùng

Một trạng thái cha có thể đã ghi quyết định cho vài con rồi gặp một con không tương thích.

Cell cha bị đánh dấu không thể. Phần take đã ghi trước đó không biến trạng thái thành hợp lệ, cũng không được dùng để dựng một nghiệm.

Truy vết bắt đầu từ gốc khả thi và mỗi lần đi xuống một cell con khả thi. Do đó, nó không chạm các dấu vết dở dang của trạng thái thất bại.

Không “sửa” một quyết định \(-1\) bằng cách tự thay thành \(0\). Nếu đang truy vết từ trạng thái được cho là khả thi mà gặp \(-1\), đó là dấu hiệu bất biến đã bị phá.

### 6.5. Ví dụ cần đi xuyên qua đỉnh không chọn

~~~text
3
6 10 6
-1 -1 -1
0 1
1 2
~~~

Đầu ra:

~~~text
VALUE 12
2
0 2
~~~

Bảng DP:

~~~text
dp[2] = (0,6)
dp[1] = (6,10)
dp[0] = (10,12)
~~~

Chọn gốc ở trạng thái \(1\):

1. Chọn \(0\).
2. Đỉnh \(1\) nhận trạng thái \(0\).
3. Không bỏ qua cây con \(1\); từ trạng thái \(0\) của \(1\), đỉnh \(2\) nhận trạng thái \(1\).
4. Chọn thêm \(2\).

Nếu thấy \(1\) không chọn rồi dừng luôn, chỉ in \(\{0\}\), tổng \(6\), không đạt giá trị \(12\) đã tính.

### 6.6. Trọng số âm bị bắt buộc

~~~text
1
-8
1
~~~

Đầu ra:

~~~text
VALUE -8
1
0
~~~

Một tập có tổng âm vẫn là nghiệm tối ưu hợp lệ khi force buộc chọn đỉnh đó.

Nếu không force, tập rỗng giá trị \(0\) được phép và có thể được in với số lượng \(0\), dòng đỉnh rỗng.

### 6.7. Độ phức tạp

- Dựng cha và order: \(O(n)\).
- Tính hai trạng thái: \(O(n)\), mỗi cạnh chỉ xét số khả năng hằng số.
- Lưu take: \(2\) số nguyên cho mỗi đỉnh.
- Truy vết: mỗi đỉnh vào stack một lần, \(O(n)\).
- In theo mã tăng bằng một lượt, không cần sắp xếp.

Tổng thời gian và bộ nhớ đều \(O(n)\).

Với \(|w|\le10^9\), \(n\le200\,000\), độ lớn tổng không vượt \(2\cdot10^{14}\), nên dùng `long long`. Quyết định và chỉ số trạng thái vẫn dùng `int`.

## 7. Bất biến của truy vết theo cây

### 7.1. Mỗi phần tử chờ là một bài con khả thi

Ban đầu, stack chỉ có \((root,s^*)\), là trạng thái gốc đạt đáp án.

Khi lấy \((u,s)\):

- Quyết định tại \(u\) là trạng thái được yêu cầu.
- Với mỗi con, take trỏ tới một trạng thái tương thích, khả thi và đạt giá trị đã dùng.
- Các bài con được đẩy tiếp không chồng lấn.

Nhờ đó, quy nạp từ gốc xuống bảo đảm mọi quyết định được dựng có nguồn gốc trong một chuyển DP hợp lệ.

### 7.2. Bảo toàn tổng giá trị

Gọi:

- `fixedWeight` là tổng trọng số các đỉnh đã chọn và đã xử lý xong quyết định tại đỉnh đó.
- Stack chứa các trạng thái cây con còn chờ.

Ở cuối mỗi vòng lặp có thể hiểu bất biến:

\[
fixedWeight+
\sum_{(u,s)\text{ còn chờ}}dp[u][s]
=
answer.
\]

Khi mở rộng một trạng thái:

\[
dp[u][s]
=
local(u,s)+\sum_vdp[v][take[v][s]].
\]

Ta bỏ một hạng khỏi stack, cộng phần local và thêm các hạng con. Tổng không đổi.

Khi stack rỗng, tổng các đỉnh thực sự được chọn bằng answer.

Bất biến giá trị không thay thế việc kiểm tra cạnh và force, nhưng là một cách giải thích rõ vì sao truy vết không làm mất lợi ích ở các hậu duệ.

### 7.3. Mỗi cạnh được kiểm tra một lần theo quan hệ cha-con

Quyết định giữa \(u\) và con \(v\) đã bảo đảm không cùng chọn. Những cạnh sâu hơn được xử lý khi mở rộng \(v\).

Vì là cây, không có cạnh giữa hai cây con khác nhau cần kiểm tra thêm. Các phần được ghép không tạo một xung đột mới ngoài những quan hệ đã xét.

## 8. Khi tính lại quyết định thay vì lưu take

### 8.1. Cùng một quy tắc chọn

Với DP hai trạng thái, trong lúc truy vết \((u,s)\), xét lại các trạng thái \(t\) của con:

~~~text
t khả thi
(s,t) tương thích
dp[v][t] tốt nhất trong các t được phép
~~~

Mỗi con chỉ hai trạng thái nên tổng công việc vẫn tuyến tính.

Cách này có thể bỏ mảng take và tiết kiệm \(O(n)\) số nguyên, trong khi dp vẫn phải giữ để ra quyết định.

### 8.2. Giá trị tối ưu và quy tắc hòa

Nếu mục tiêu chỉ là giá trị tối ưu, dùng một quyết định hòa khác vẫn đúng khi nó:

- Hợp lệ.
- Đạt đúng giá trị tốt nhất có điều kiện.
- Không vi phạm một tiêu chí phụ của đề.

Không bắt buộc tính lại phải chọn đúng cùng cell hòa như lần tính DP nếu đề cho bất kỳ nghiệm nào.

Nếu DP tối ưu một cặp tiêu chí, chẳng hạn giá trị lớn nhất rồi số đỉnh ít nhất, truy vết phải so cả cặp. Chỉ nhìn giá trị chính có thể lấy một nghiệm không đạt tiêu chí thứ hai.

### 8.3. Trạng thái loại trừ phụ thuộc bài toán

Với phủ đỉnh tối thiểu:

- Cha không chọn buộc con chọn.
- Cha chọn cho phép con chọn hoặc không, lấy min hợp lệ.

Không dùng nguyên take của tập độc lập cho phủ đỉnh. Truy vết phải phản ánh đúng quan hệ chuyển đã tạo bảng của bài đó.

Khung “mang trạng thái cha xuống, chọn cell con tương thích đạt tối ưu” vẫn giữ nguyên, nhưng các lựa chọn hợp lệ và phép so khác nhau.

## 9. DP ghép con: dấu vết phải có chỉ số giai đoạn

### 9.1. Bài toán có ngân sách

Cho cây có gốc \(r\), mỗi đỉnh có trọng số. Cần chọn đúng \(K\) đỉnh tạo thành một tập liên thông chứa \(r\), sao cho tổng trọng số lớn nhất.

Đây không phải tập độc lập: các đỉnh kề nhau có thể cùng chọn.

Đặt:

\[
F[u][k]
=
\text{tổng lớn nhất của một tập liên thông gồm đúng }k
\text{ đỉnh trong }T_u,\text{ có chứa }u.
\]

Trạng thái \(F[u][0]\) không khả thi. Việc bỏ hoàn toàn một nhánh được xử lý bằng một lựa chọn riêng khi ghép.

### 9.2. Ghép các con theo thứ tự cố định

Gọi các con của \(u\) là \(v_1,\ldots,v_d\). Đặt \(G_i[k]\) là giá trị sau khi ghép \(i\) con đầu.

Ban đầu:

\[
G_0[1]=w[u].
\]

Các số lượng khác không thể.

Với con \(v_i\):

- Cấp \(j=0\): bỏ cả nhánh, đóng góp \(0\).
- Cấp \(j>0\): dùng \(F[v_i][j]\), nếu trạng thái đó khả thi.

Ta có:

\[
G_i[k]
=
\max_j
\left(
G_{i-1}[k-j]+\operatorname{childValue}(v_i,j)
\right).
\]

Trong đó \(\operatorname{childValue}(v,0)=0\), còn \(j>0\) dùng \(F[v][j]\). Cuối cùng:

\[
F[u][k]=G_d[k].
\]

Nếu chọn một đỉnh sâu trong nhánh mà tập toàn bộ phải liên thông với \(u\), đường duy nhất tới \(u\) bắt buộc đi qua \(v_i\). Vì vậy, mọi nhánh nhận số lượng dương phải chọn chính đỉnh con và tạo một tập liên thông chứa nó.

### 9.3. Dấu vết lưu số lượng cấp cho từng con

Với mỗi giai đoạn \(i\) và tổng \(k\), lưu:

\[
take[u][i][k]=j,
\]

là số đỉnh cấp cho \(v_i\) trong một chuyển đạt \(G_i[k]\).

Trạng thái trước có số lượng \(k-j\). Vì chỉ số giai đoạn và tổng hiện tại đã biết, lưu \(j\) là đủ trong bài này.

Muốn khôi phục \(F[u][k]\):

~~~text
remaining = k
với i từ d xuống 1:
    j = take[u][i][remaining]
    nếu j > 0:
        khôi phục F[v_i][j]
    remaining -= j
kết thúc phải có remaining = 1
~~~

Một đơn vị cuối cùng là chính đỉnh \(u\).

Nếu còn thêm trạng thái biên hoặc nhiều kiểu lựa chọn trong con, có thể phải lưu cả trạng thái con, không chỉ số lượng.

### 9.4. Ví dụ làm lộ lỗi không cập nhật remaining

Gốc \(u\) có trọng số \(5\), hai con lá \(a,b\) có trọng số \(4,7\), ghép theo thứ tự \(a\) rồi \(b\):

~~~text
G0[1] = 5

G1[1] = 5
G1[2] = 9

G2[1] = 5
G2[2] = 12
G2[3] = 16
~~~

Khôi phục tổng số lượng \(2\):

1. Ở bước \(b\), lấy \(j=1\), chọn \(b\).
2. Remaining giảm về \(1\).
3. Ở bước \(a\), đọc quyết định tại tổng \(1\), nhận \(j=0\).
4. Kết quả \(\{u,b\}\), tổng \(12\).

Nếu bước \(a\) vẫn đọc ở tổng \(2\), có thể nhận thêm \(a\), thành ba đỉnh. Hai quyết định đó không nằm trên cùng một chuỗi chuyển.

### 9.5. Khi nào được bỏ cả nhánh trong truy vết?

Trong bài này, \(j=0\) nghĩa là không chọn bất kỳ đỉnh nào ở nhánh. Có thể bỏ qua nhánh đó.

Điều này khác trạng thái \(0\) trong tập độc lập: chỉ không chọn đỉnh gốc của nhánh, còn hậu duệ vẫn có thể được chọn.

Quy tắc dừng phải xuất phát từ định nghĩa trạng thái, không từ việc tên biến có giá trị \(0\).

## 10. Chương trình C++17 truy vết qua các lần ghép

### 10.1. Hợp đồng đầu vào

~~~text
n K root
w[0] w[1] ... w[n-1]
n - 1 dòng cạnh u v
~~~

Giả sử:

- \(1\le n\le300\).
- \(0\le K\le n+1\).
- \(|w[u]|\le10^9\).
- Đỉnh và gốc hợp lệ, đánh số từ \(0\).
- Đồ thị là một cây vô hướng liên thông.

Nếu \(K<1\) hoặc \(K>n\), không có tập liên thông chứa gốc với số lượng yêu cầu.

Đầu ra dùng `IMPOSSIBLE` hoặc giá trị, số đỉnh và danh sách đỉnh như ví dụ trước. Đây là chương trình độc lập, không ghép hai hàm `main` của hai ví dụ vào cùng tệp nguồn.

### 10.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

struct Cell {
    bool possible = false;
    long long value = 0;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, K, root;
    cin >> n >> K >> root;

    vector<long long> weight(n);
    for (long long& x : weight) {
        cin >> x;
    }

    vector<vector<int>> adj(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    if (K < 1 || K > n) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    vector<int> parent(n, -1);
    vector<vector<int>> children(n);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    order.push_back(root);

    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];
        for (int v : adj[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            children[u].push_back(v);
            order.push_back(v);
        }
    }

    vector<vector<Cell>> dp(n, vector<Cell>(K + 1));
    vector<int> subtree(n, 1);

    // take[u][i][k]: số đỉnh cấp cho children[u][i]
    // khi đạt tổng k sau bước ghép con này.
    vector<vector<vector<int>>> take(n);

    for (int index = static_cast<int>(order.size()) - 1;
         index >= 0; --index) {
        int u = order[index];
        dp[u][1] = Cell{true, weight[u]};
        subtree[u] = 1;

        for (int v : children[u]) {
            vector<Cell> next(K + 1);
            vector<int> decision(K + 1, -1);

            int old_limit = min(K, subtree[u]);
            int child_limit = min(K, subtree[v]);

            for (int used = 1; used <= old_limit; ++used) {
                if (!dp[u][used].possible) {
                    continue;
                }

                int limit = min(child_limit, K - used);
                for (int add = 0; add <= limit; ++add) {
                    if (add > 0 && !dp[v][add].possible) {
                        continue;
                    }

                    long long candidate = dp[u][used].value;
                    if (add > 0) {
                        candidate += dp[v][add].value;
                    }

                    int total = used + add;
                    if (!next[total].possible ||
                        candidate > next[total].value) {
                        next[total] = Cell{true, candidate};
                        decision[total] = add;
                    }
                }
            }

            dp[u].swap(next);
            take[u].push_back(move(decision));
            subtree[u] += subtree[v];
        }
    }

    if (!dp[root][K].possible) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    vector<char> selected(n, false);
    vector<pair<int, int>> pending;
    pending.push_back({root, K});

    while (!pending.empty()) {
        auto [u, need] = pending.back();
        pending.pop_back();

        selected[u] = true;
        int remaining = need;

        for (int i = static_cast<int>(children[u].size()) - 1;
             i >= 0; --i) {
            int add = take[u][i][remaining];
            assert(add >= 0);

            if (add > 0) {
                pending.push_back({children[u][i], add});
            }
            remaining -= add;
        }

        assert(remaining == 1);
    }

    int selected_count = 0;
    for (char x : selected) {
        selected_count += static_cast<int>(x);
    }
    assert(selected_count == K);

    cout << "VALUE " << dp[root][K].value << '\n';
    cout << selected_count << '\n';

    bool first = true;
    for (int u = 0; u < n; ++u) {
        if (selected[u]) {
            if (!first) {
                cout << ' ';
            }
            first = false;
            cout << u;
        }
    }
    cout << '\n';
    return 0;
}
~~~

### 10.3. Liên hệ chỉ số với công thức

Con có chỉ số `i` từ \(0\) trong mã là con thứ \(i+1\) của công thức.

`take[u][i][remaining]` là quyết định sau khi đã ghép tới và bao gồm con đó. Đọc từ cuối về đầu, giảm remaining trước khi đọc hàng trước.

Không sắp xếp lại `children[u]` sau khi xây take. Thứ tự giai đoạn trong dấu vết đã gắn với thứ tự danh sách con.

### 10.4. Vì sao không cần giữ mọi bảng giá trị trung gian?

Một quyết định add xác định được:

- Số lượng của con hiện tại.
- Số lượng trước bước ghép là remaining trừ add.
- Trạng thái \(F[v][add]\) cần dựng khi add dương.

Dãy quyết định đi ngược đủ dẫn về \(G_0[1]\). Các hàng giá trị trung gian đã có thể được ghi đè bằng next, vì dấu vết của từng hàng được giữ riêng.

Nếu muốn kiểm tra các đẳng thức số trong lúc chẩn đoán, có thể lưu hoặc tính lại bảng trung gian ở dữ liệu nhỏ. Đó là nhu cầu bổ sung, không phải dữ liệu tối thiểu của truy vết này.

### 10.5. Các assert diễn tả bất biến

Với bảng đúng:

- Không đọc quyết định âm từ một trạng thái khả thi.
- Sau khi bỏ phần cấp cho mọi con, còn đúng một đỉnh local.
- Tổng số đỉnh được dựng bằng \(K\).

Assert hỗ trợ phát hiện lỗi khi phát triển. Tính đúng không dựa vào việc nó đang bật: trên đầu vào hợp lệ và cài đặt đúng, điều kiện luôn thỏa.

Không thay một add âm bằng \(0\) để chạy tiếp. Điều đó có thể che lỗi chỉ số hoặc dùng sai giai đoạn.

### 10.6. Ví dụ

~~~text
3 2 0
5 4 7
0 1
0 2
~~~

Đầu ra:

~~~text
VALUE 12
2
0 2
~~~

Với \(K=3\), chọn cả ba, tổng \(16\).

Nếu trọng số là \([-5,-1,-2]\), cần đúng hai đỉnh chứa gốc nên tối ưu \(\{0,1\}\), tổng \(-6\). Không khởi tạo mọi số lượng bằng \(0\): \(0\) không là giá trị của một tập hai đỉnh hợp lệ trong ca này.

### 10.7. Chứng minh khôi phục đúng tập liên thông

Mỗi trạng thái \((u,need)\) chọn \(u\). Mỗi con nhận số lượng dương được dựng thành một tập liên thông chứa chính con đó.

Cạnh \(u-v\) nối hai tập đã chứa hai đầu, nên hợp của chúng liên thông. Nhánh nhận \(0\) không đóng góp đỉnh nào.

Số lượng được bảo toàn:

\[
need=1+\sum_{\text{con }v}take_v.
\]

Trọng số được bảo toàn vì từng quyết định trỏ tới một chuyển đạt giá trị DP. Quy nạp trên các trạng thái chờ cho đúng \(K\) đỉnh, chứa gốc, liên thông và tối ưu.

### 10.8. Chi phí

Mỗi lần ghép xét tối đa \(O(K^2)\) cặp số lượng. Có \(n-1\) lần ghép, nên cận thô:

\[
O(nK^2)
\]

thời gian. Giới hạn theo kích thước cây con giảm công việc thực tế ở nhiều ca, nhưng không được bỏ qua phân tích theo đề.

Bảng giá trị cần \(O(nK)\) ô. Mỗi cạnh cha-con tạo một hàng dấu vết \(K+1\) số nguyên, nên tổng dấu vết cũng \(O(nK)\).

Truy vết quét danh sách con của các đỉnh được chọn. Nếu gốc là tâm sao và \(K=1\), vẫn xét mọi con của gốc, nên không luôn là \(O(K)\). Cận \(O(n)\) phù hợp với cách viết.

Tổng trọng số có độ lớn không vượt \(3\cdot10^{11}\) theo giới hạn ví dụ; dùng `long long`. Cell không thể có cờ riêng, không cộng sentinel.

## 11. Quy tắc hòa và các yêu cầu ưu tiên

### 11.1. Chỉ cần một nghiệm tối ưu

Nếu đề cho phép bất kỳ nghiệm nào, quy tắc đơn giản là chỉ thay quyết định khi ứng viên tốt hơn nghiêm ngặt:

~~~cpp
if (!next.possible || candidate > next.value) {
    next.value = candidate;
    decision = current_choice;
}
~~~

Khi giá trị bằng nhau, giữ quyết định đầu tiên đã nhận. Đảo thứ tự các con hoặc trạng thái có thể đổi tập in ra, nhưng không đổi tính hợp lệ và giá trị tối ưu.

Cũng có thể nhận ứng viên bằng nhau để lấy quyết định cuối cùng. Chỉ cần mỗi lần thay giá trị hoặc chọn lại một chuyển phải giữ dấu vết tương ứng nhất quán.

### 11.2. Ưu tiên trạng thái \(0\) không đồng nghĩa ít đỉnh nhất

Gốc có trọng số \(2\), hai con lá mỗi đỉnh trọng số \(1\), bài tập độc lập.

Hai nghiệm cùng giá trị \(2\):

- Chọn gốc: một đỉnh.
- Bỏ gốc, chọn hai lá: hai đỉnh.

Ưu tiên trạng thái gốc \(0\) khi hòa sẽ chọn hai đỉnh, dù nghiệm ít đỉnh nhất chỉ có một.

Nếu đề yêu cầu “giá trị lớn nhất, trong đó dùng ít đỉnh nhất”, lưu hoặc so một cặp tiêu chí:

\[
(\text{giá trị lớn hơn},\ \text{số đỉnh ít hơn}).
\]

Phần số đỉnh cũng gộp từ các con và tăng một khi chọn đỉnh local. Truy vết phải nhận một chuyển đạt cả hai tiêu chí, không chỉ giá trị chính.

### 11.3. Thứ tự từ điển còn cần phân tích riêng

Cây chỉ có cạnh \(0-1\), hai trọng số bằng \(1\).

Nếu gốc \(0\), ưu tiên trạng thái gốc \(0\) có thể in \(\{1\}\). Nhưng giữa hai danh sách một phần tử \([0]\) và \([1]\), danh sách \([0]\) nhỏ hơn theo thứ tự từ điển thông thường.

Vì vậy, một quy tắc hòa local không tự cho một quy tắc từ điển toàn cục.

Nếu đề yêu cầu nghiệm từ điển, phải xác định:

- So vector bit hay danh sách đỉnh được chọn?
- Hai danh sách khác độ dài được so thế nào?
- Có thể quyết định tuần tự và kiểm tra lại tính khả thi không?
- Cần dữ liệu bổ sung nào để so các nghiệm con?

Không hứa một tiêu chí phụ mà bảng DP và chứng minh chưa xử lý.

### 11.4. Đếm nghiệm không thay thế truy vết

Một bảng có thể lưu số nghiệm đạt tối ưu modulo \(M\). Số đó không chỉ rõ phải chọn nghiệm nào.

Đặc biệt, số cách bằng \(0\) modulo không có nghĩa trạng thái không thể. Không dùng điều kiện ways khác \(0\) làm cách duy nhất để quyết định có thể đi vào một nhánh khi số cách đã bị lấy phần dư.

Giữ tính khả thi và một quyết định đạt tối ưu, hoặc tính lại một chuyển hợp lệ từ các bảng có ý nghĩa rõ ràng.

Truy vết một nghiệm không cần liệt kê hay đếm tất cả các nghiệm, trừ khi đầu ra thật sự yêu cầu.

## 12. Dấu vết và bộ nhớ qua các bước ghép

### 12.1. Giá trị và quyết định phải được cập nhật cùng nhau

Một ô next có thể được cải thiện nhiều lần. Nếu giá trị được thay nhưng decision vẫn là lựa chọn của ứng viên cũ, truy vết sẽ dựng một cấu hình có tổng khác với số đã tính.

Giữ hai phép gán trong cùng nhánh nhận ứng viên:

~~~cpp
next[total] = Cell{true, candidate};
decision[total] = add;
~~~

Nếu tiêu chí là min hoặc một cặp nhiều đại lượng, điều kiện nhận ứng viên cũng phải dùng đúng tiêu chí đó cho cả giá trị và dấu vết.

### 12.2. Không dùng một mảng quyết định cho mọi giai đoạn rồi ghi đè

Nếu sau khi ghép con \(a\), một hàng decision được ghi, rồi ghép con \(b\) lại ghi vào cùng hàng, dấu vết của \(a\) mất.

Để truy ngược \(G_2\to G_1\to G_0\), cần quyết định tương ứng từng giai đoạn, hoặc một cơ chế tái tính có chứng minh riêng.

Chương trình lưu:

~~~text
take[u][0] cho con đầu
take[u][1] cho con thứ hai
...
~~~

Mỗi hàng có vòng đời tới hết quá trình khôi phục.

### 12.3. Cập nhật tại chỗ có thể làm một con bị dùng nhiều lần

Trong knapsack theo con, nếu đọc và ghi cùng một mảng mà không có quy tắc vòng lặp được chứng minh, một ứng viên vừa nhận từ con hiện tại có thể lại được dùng để ghép thêm chính con đó.

Cách dùng mảng next riêng bảo đảm:

- Mọi nguồn là kết quả trước khi ghép con hiện tại.
- Mọi đích là kết quả sau khi ghép con đó đúng một lần.

Lịch sử giai đoạn và phép khôi phục ngân sách dựa vào sự tách biệt này. Không sửa cách cập nhật mà giữ nguyên chứng minh dấu vết cũ.

### 12.4. Tham chiếu hoặc con trỏ tới buffer tạm không là dấu vết ổn định

Không lưu con trỏ tới một phần tử của next, decision hoặc một vector tạm rồi tiếp tục:

- Ghi đè buffer.
- Swap.
- Clear.
- Push làm cấp phát lại.
- Ra khỏi phạm vi biến cục bộ.

Giá trị ở vị trí đó có thể đổi hoặc vùng nhớ hết hiệu lực.

Lưu các chỉ số logic ổn định như trạng thái con, số lượng, mã cạnh và chỉ số giai đoạn. Nếu cần lưu một cấu trúc liên kết khác, phải giữ rõ quyền sở hữu và thời gian sống của nó.

### 12.5. Không cần sao chép cả tập nghiệm vào mỗi ô

Nếu mỗi cell giữ toàn bộ vector đỉnh được chọn, phép gộp có thể sao chép nhiều lần.

Trên một cây dây, các cây con có kích thước:

\[
1,2,\ldots,n.
\]

Lưu một bản tập dài theo kích thước cây con ở mọi đỉnh có thể tạo tổng dữ liệu cỡ:

\[
1+2+\cdots+n=O(n^2).
\]

Các cell của một bảng hai trạng thái có thể chỉ cần giá trị, tính khả thi và quyết định nhỏ; sau cùng truy vết một lần.

Với knapsack, lưu một quyết định số lượng trên mỗi trạng thái-giai đoạn vẫn có chi phí đáng kể, nhưng có cận \(O(nK)\) cho ví dụ đã trình bày, thay vì lưu mọi tập con nguyên vẹn.

### 12.6. Tính lại là một đánh đổi, không luôn rẻ

Có thể bỏ một phần dấu vết rồi xây lại các bảng khi truy vết. Cách này phải trả lời:

- Mỗi bảng được xây lại bao nhiêu lần?
- Mỗi trạng thái đã khôi phục có phải quét mọi con nhiều lần?
- Có còn đủ dữ liệu con để tái tính không?
- Cận thời gian tổng tăng tới mức nào?

Một phiên bản đơn giản tính lại mọi tiền tố cho từng con có thể lặp nhiều công việc. Không chỉ so lượng bộ nhớ rồi bỏ qua thời gian tái tính.

Ở bài hai trạng thái, chọn lại giữa hai cell con rất rẻ. Ở bài ghép ngân sách, các bước trung gian là phần khó và đã được lưu để truy ngược trực tiếp.

## 13. Kiểm tra một nghiệm được in ra

### 13.1. Kiểm tra cú pháp và danh tính đỉnh

Trước khi đánh giá tối ưu:

- Mọi mã nằm trong miền hợp lệ.
- Số lượng khai báo khớp số phần tử được in.
- Không có mã đỉnh lặp nếu đầu ra là một tập.
- Việc đổi chỉ số từ \(0\) sang \(1\), nếu có, được thực hiện nhất quán.
- Một tập rỗng được in đúng định dạng của đề.

Không cộng trọng số của một đỉnh lặp nhiều lần rồi coi đó là lợi ích hợp lệ. Truy vết đúng trên cây nên xử lý mỗi đỉnh cần dựng đúng một lần.

### 13.2. Với tập độc lập có force

Từ danh sách in ra, tạo Boolean selected:

1. Kiểm tra force của mọi đỉnh.
2. Với mỗi cạnh \(u-v\), không được có cả hai selected đúng.
3. Cộng trọng số đúng các đỉnh được chọn bằng kiểu đủ rộng.
4. So tổng đó với VALUE đã in.
5. So VALUE với tối ưu được xác định độc lập trên ca nhỏ.

Một tập độc lập hợp lệ chưa chứng minh tối ưu. Ngược lại, một VALUE tối ưu chưa chứng minh tập in ra đạt nó.

### 13.3. Với đúng \(K\) đỉnh liên thông chứa gốc

Kiểm tra:

1. Có đúng \(K\) đỉnh phân biệt.
2. Gốc nằm trong tập.
3. Chạy BFS hoặc DFS bắt đầu ở gốc, chỉ đi qua các đỉnh selected.
4. Số đỉnh được tới phải bằng \(K\).
5. Tổng trọng số khớp VALUE.
6. VALUE bằng tối ưu đối chiếu.

Một tập có \(K\) đỉnh trong cây không tự liên thông. Có thể chọn hai lá nhưng bỏ các đỉnh ở giữa.

Nếu muốn kiểm tra theo quan hệ cha của gốc đã cho, mọi đỉnh selected khác gốc phải có cha selected. Điều kiện này cũng xác định tính liên thông chứa gốc trong một cây, nhưng BFS trên tập là một cách đối chiếu trực tiếp khác.

### 13.4. Kiểm tra số học

Với tổng trọng số:

- Dùng kiểu đủ rộng ngay khi cộng.
- Không tính tổng bằng `int` rồi chuyển sang `long long`.
- Không cộng một sentinel không thể.
- Giữ các giá trị âm hợp lệ.

Nếu trạng thái tối ưu là một cặp tiêu chí, kiểm tra cả hai đại lượng từ nghiệm thật.

Nếu đề dùng số thực, đối chiếu theo sai số và định dạng mà đề yêu cầu; không mặc định so bằng tuyệt đối như các ví dụ trọng số nguyên.

### 13.5. So với đáp án mẫu khi có nhiều nghiệm

Không so cứng danh sách đỉnh nếu đề cho bất kỳ nghiệm tối ưu nào.

Hai tập khác nhau có thể đều:

- Đúng số lượng.
- Thỏa ràng buộc.
- Cùng giá trị tối ưu.

Bộ kiểm tra nên xác nhận các tính chất này. Chỉ dùng so chuỗi trực tiếp khi đầu ra được yêu cầu duy nhất hoặc có quy tắc ưu tiên đã xác định.

Việc chương trình sắp danh sách tăng dần chỉ chuẩn hóa thứ tự in của một tập, không buộc nó chọn cùng tập với lời giải khác.

## 14. Các ca kiểm thử nhắm trực tiếp vào truy vết

### 14.1. Đỉnh không chọn nhưng cháu được chọn

Dùng đường trọng số \(6,10,6\) của ví dụ đầu. Tối ưu chọn hai đầu, giá trị \(12\).

Ca này kiểm tra không dừng ở một đỉnh nhận trạng thái \(0\), và take được tra theo trạng thái cha đúng.

### 14.2. Mọi trọng số bằng \(0\)

Trong bài tập độc lập không force, mọi tập độc lập đều có cùng giá trị \(0\). Chương trình có thể in rỗng hoặc một tập độc lập khác.

Trong bài liên thông đúng \(K\), phải vẫn in đúng \(K\) đỉnh chứa gốc và liên thông, dù VALUE bằng \(0\).

Nếu bỏ qua trạng thái có giá trị \(0\) như thể không tồn tại, các ca này sẽ sai.

### 14.3. Trọng số âm và số lượng cố định

Ví dụ thứ hai với gốc trọng số \(-5\), hai lá \(-1,-2\), \(K=2\):

~~~text
VALUE -6
2
0 1
~~~

Tập rỗng không được phép. Một quyết định tối ưu âm vẫn cần được nhận từ một ô trước đó không khả thi.

Khởi tạo mọi giá trị bằng \(0\) rồi chỉ cập nhật khi lớn hơn có thể khiến không có dấu vết nào được ghi.

### 14.4. Hai trạng thái gốc hòa nhau

Một cạnh \(0-1\), trọng số \(1,1\), không force trong IS.

Hai tập \(\{0\},\{1\}\) đều tối ưu. Kiểm tra:

- VALUE bằng \(1\).
- In đúng một đầu.
- Không in cả hai hoặc bỏ cả hai.
- Quy tắc hòa được xử lý có chủ đích.

Nếu đề thêm ưu tiên nhỏ nhất từ điển, phải kiểm tra yêu cầu đó riêng thay vì xem mọi tập tối ưu đều đủ.

### 14.5. Chọn gốc hoặc chọn nhiều lá cùng giá trị

Gốc trọng số \(2\), hai lá trọng số \(1\). Trong IS:

- \(\{root\}\) và tập hai lá cùng giá trị \(2\).
- Số đỉnh khác nhau.

Ca này phân biệt một nghiệm tối ưu bất kỳ với một nghiệm ít đỉnh nhất trong các nghiệm tối ưu.

### 14.6. Force tạo vô nghiệm

Hai đầu một cạnh cùng bị ép chọn trong IS. Đầu ra phải là `IMPOSSIBLE`, không tiếp tục truy vết từ một trạng thái mặc định.

Đặt mâu thuẫn trong một nhánh sâu để kiểm tra tính không thể truyền lên gốc.

### 14.7. Ngân sách nhỏ nhất và lớn nhất

Với bài tập liên thông chứa gốc:

- \(K=1\): chỉ chọn gốc, bất kể lá có trọng số rất lớn.
- \(K=n\): chọn mọi đỉnh.
- \(K=0\): không thể theo định nghĩa phải chứa gốc.
- \(K=n+1\): không thể.

Với một đỉnh, \(K=1\) cho chính đỉnh đó; không có bước ghép con, remaining đã bằng \(1\) ngay.

### 14.8. Phân phối ngân sách cần đổi sau mỗi con

Gốc có hai lá trọng số \(4,7\), gốc trọng số \(5\), \(K=2\). Tối ưu chọn gốc và lá \(7\).

Ca này bắt lỗi giữ nguyên remaining cho mọi giai đoạn. Nếu trả ba đỉnh, hãy xem số lượng sau từng bước truy ngược trước khi sửa công thức giá trị.

### 14.9. Phải chọn một đỉnh trung gian kém lợi

Cây:

~~~text
0 -- 1 -- 2
|
3
~~~

Trọng số theo mã:

~~~text
[0,-100,1000,5]
~~~

Gốc \(0\), chọn đúng \(K=2\) đỉnh liên thông chứa gốc. Không thể chọn \(\{0,2\}\), vì thiếu đỉnh \(1\). Tối ưu là \(\{0,3\}\), giá trị \(5\).

Với \(K=3\), có thể chọn \(\{0,1,2\}\), giá trị \(900\).

Ca này kiểm tra phần dựng tập phải giữ đúng định nghĩa “nhánh nhận dương chứa đỉnh con”, không nhặt riêng các trọng số cao từ sâu bên dưới.

### 14.10. Cây dây và cây sao

Với hai trạng thái:

- Dây rất sâu kiểm tra truy vết lặp và duyệt hết chuỗi.
- Sao nhiều con kiểm tra không bỏ con và không ghi đè quyết định của con khác.

Với knapsack:

- Sao có nhiều giai đoạn ghép tại gốc.
- Dây có nhiều trạng thái truyền qua một con.
- Cây phân nhánh nhiều mức kiểm tra cả hai dạng kết hợp.

Dữ liệu lớn chỉ dùng trong giới hạn riêng của từng chương trình. Không lấy \(n=200\,000\) của ví dụ hai trạng thái rồi áp cho ví dụ \(O(nK^2)\) có cận \(n\le300\).

### 14.11. Đổi nhãn và thứ tự con

Trộn thứ tự các cạnh trước khi xây DP có thể đổi thứ tự children và một nghiệm hòa. Mọi nghiệm trả vẫn phải hợp lệ và có cùng tối ưu.

Trộn children **sau khi đã tính take** mà không đổi dấu vết tương ứng sẽ làm hỏng ánh xạ giai đoạn-con. Đây là một thao tác nội bộ sai, khác với thay thứ tự đầu vào rồi tính lại toàn bộ.

Hoán vị nhãn phải đi cùng trọng số, force, gốc và các cạnh. Giá trị tối ưu giữ nguyên, mã các đỉnh trong nghiệm đổi tương ứng.

## 15. Đối chiếu độc lập trên cây nhỏ

### 15.1. Liệt kê mọi tập đỉnh

Với \(n\) nhỏ, chẳng hạn \(n\le15\), duyệt mọi bitmask:

\[
0\le mask<2^n.
\]

Mỗi mask biểu diễn một tập đỉnh.

Cho bài IS:

- Kiểm tra force.
- Với mọi cạnh, không được có hai đầu cùng chọn.
- Tính tổng và lấy lớn nhất.

Cho bài liên thông chứa gốc:

- Kiểm tra số bit bằng \(K\).
- Kiểm tra bit của gốc.
- Kiểm tra tính liên thông trong tập.
- Tính tổng và lấy lớn nhất.

Nếu không mask nào hợp lệ, bài vô nghiệm.

Cách đối chiếu này không sử dụng take hoặc logic ghép con, nên có thể phát hiện một lỗi chung giữa bảng giá trị và truy vết.

### 15.2. Chỉ cần giá trị đúng và nghiệm hợp lệ

Bộ vét cạn có thể lưu mask đầu tiên đạt max. Chương trình chính không phải in đúng mask đó nếu có nhiều nghiệm cùng tốt.

So theo hai phần:

1. Giá trị tối ưu hoặc kết luận vô nghiệm.
2. Tính hợp lệ và tổng giá trị của nghiệm thật được in.

Nếu hai giá trị bằng nhau nhưng tập in vi phạm một cạnh hoặc sai số lượng, lời giải vẫn sai.

Nếu hai tập khác nhau nhưng đều đạt tối ưu và đề không ưu tiên, đó không là lỗi.

### 15.3. Kiểm tra dấu vết tại trạng thái được dùng

Trên một ca nhỏ, có thể thêm kiểm tra trong lúc truy vết:

**Với hai trạng thái:**

- Cell \((u,s)\) khả thi.
- Mọi take của con hợp lệ và tương thích.
- Giá trị local cộng các giá trị con được chỉ tới bằng `dp[u][s]`.

**Với ghép ngân sách:**

- Remaining nằm trong miền của hàng hiện tại.
- Add đã được ghi, không âm và không vượt remaining.
- Add dương trỏ tới cell con khả thi.
- Sau khi đi ngược hết các con còn đúng trạng thái cơ sở.
- Tổng số lượng các bài con cộng local bằng số lượng ban đầu.

Một số đẳng thức giá trị ở các giai đoạn có thể cần giữ bảng trung gian khi chẩn đoán. Chỉ thực hiện trên dữ liệu nhỏ hoặc một chế độ riêng nếu bộ nhớ lời giải lớn không cho phép.

### 15.4. Kiểm tra tầng gốc trước khi truy xuống

Nếu answer đúng nhưng trạng thái gốc được chọn sai, mọi bước con dù đúng với trạng thái đó cũng không tạo nghiệm đạt answer.

Kiểm tra:

\[
dp[root][chosenState].value=answer
\]

và cell khả thi, hoặc đúng hàng số lượng \(K\) của bài thứ hai.

Không chọn một trạng thái gốc bằng một quy tắc “thường tốt” như chọn gốc khi trọng số dương. Lợi ích sâu trong cây có thể làm quyết định ngược lại tốt hơn.

### 15.5. Sinh dữ liệu có chủ đích

Trên cây nhỏ:

- Cho cả trọng số âm, \(0\) và dương.
- Tạo nhiều trường hợp hòa.
- Force ngẫu nhiên, kể cả ca vô nghiệm.
- Đổi mã đỉnh để cha không luôn nhỏ hơn con.
- Đổi gốc của bài liên thông.
- Thử \(K=0,1,n,n+1\) và các số giữa.
- Trộn thứ tự cạnh trước khi tính lại.

Trong bài IS, có thể tạo trước một tập độc lập rồi ép một phần trạng thái theo nó để bảo đảm còn một nghiệm.

Trong bài liên thông, có thể tạo một tập bằng cách bắt đầu ở gốc rồi thêm từng đỉnh kề tập hiện tại để có một minh chứng liên thông. Minh chứng đó chỉ xác nhận khả thi, chưa chứng minh tối ưu.

### 15.6. Các phép biến đổi kiểm tra tính nhất quán

Hoán vị nhãn đỉnh nhất quán:

- Giá trị tối ưu giữ nguyên.
- Tập sau đổi nhãn phải thỏa cùng quan hệ.
- Khi có hòa, không bắt buộc cùng một tập dưới phép đổi ngược.

Nhân mọi trọng số với một hằng số dương:

- Tập các nghiệm tối ưu giữ nguyên.
- Giá trị tối ưu nhân theo hằng số.
- Tính khả thi giữ nguyên.

Chỉ dùng khi trọng số và tổng mới vẫn trong miền hợp lệ.

Cộng một hằng số vào mọi trọng số có tác động khác nhau:

- Với bài chọn đúng \(K\), mọi nghiệm tăng tổng cùng \(Kc\), nên tập tối ưu giữ nguyên.
- Với IS không cố định số lượng, các tập tăng theo số đỉnh khác nhau, nên nghiệm tối ưu có thể đổi.

Đừng áp một tính chất biến đổi của bài số lượng cố định cho mọi bài chọn tập.

### 15.7. Rút gọn ca sai nhưng giữ nguyên điều kiện gây lỗi

Nếu chỉ sai do force, giữ lại force và cạnh liên quan khi giảm cây.

Nếu sai do ngân sách, giữ số lượng và các nhánh tạo cạnh tranh ngân sách.

Nếu sai do hòa, không đổi trọng số làm các ứng viên hết bằng nhau rồi kết luận không tái hiện được.

Một ca gốc hai lá với tổng \(K=2\) có thể bắt lỗi remaining rõ hơn một cây lớn. Một dây ba đỉnh có thể bắt lỗi dừng ở trạng thái không chọn.

Lưu đầu vào đầy đủ, đầu ra thực và một nghiệm hoặc giá trị đối chiếu để có thể chạy lại sau khi sửa.

## 16. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| VALUE đúng nhưng tổng các đỉnh in khác | Giá trị và decision có được cập nhật cùng lần nhận ứng viên không? |
| IS in hai đỉnh kề nhau | Take có phụ thuộc trạng thái cha và loại cặp \((1,1)\) không? |
| Thiếu các đỉnh ở sâu dưới một đỉnh không chọn | Có dừng truy vết ở trạng thái \(0\) của IS không? |
| Force bị vi phạm chỉ ở đầu ra | Quyết định có bỏ cell không khả thi cả khi dựng nghiệm không? |
| Tập rỗng bị coi là lỗi | Đề có cho phép rỗng và trạng thái gốc có thật sự đạt \(0\) không? |
| Trọng số âm cho ra \(0\) với số lượng bắt buộc | Có khởi tạo trạng thái không thể bằng \(0\) và bỏ mất chuyển âm không? |
| Chọn nhiều hơn \(K\) | Có cập nhật remaining sau mỗi con và đọc đúng hàng take không? |
| Đúng số lượng nhưng không liên thông | Nhánh nhận dương có được dựng bằng trạng thái chứa đỉnh con không? |
| Sai khi đổi thứ tự con | Take có bị dùng với children đã bị sắp lại sau khi tính không? |
| Quyết định bằng \(-1\) từ một trạng thái hợp lệ | Có ghi đè bảng dấu vết hoặc đọc sai chỉ số giai đoạn không? |
| Chỉ sai ở các ca hòa | Đề có tiêu chí phụ chưa được đưa vào DP hoặc truy vết không? |
| Khác tập với đáp án mẫu | Các tập có đều hợp lệ, cùng tối ưu và được phép khác nhau không? |
| Runtime Error trên dây dài | Truy vết hoặc tiền xử lý còn dùng đệ quy sâu không? |
| Memory Limit Exceeded | Có lưu toàn bộ tập ở mỗi cell, hoặc giữ quá nhiều bảng trung gian không? |
| Time Limit Exceeded sau khi thêm truy vết | Có tái tính các bảng tiền tố nhiều lần hoặc sao chép tập trong từng chuyển không? |
| Sai tổng lớn | Kiểu giá trị, phép cộng và tổng kiểm tra có đủ rộng không? |

Một cách khoanh vùng theo tầng:

1. Kiểm tra trạng thái gốc được chọn.
2. Kiểm tra một chuyển cha-con hoặc một bước ghép.
3. Kiểm tra ngân sách và trạng thái trước-sau.
4. Kiểm tra việc duyệt hết những bài con phải dựng.
5. Kiểm tra định dạng và tổng của tập cuối.

Nếu DP đã sai giá trị, cần sửa DP trước. Nếu DP đúng trên vét cạn mà tập sai, tập trung vào take, quy tắc hòa và stack truy vết.

Không đổi đáp án số cho khớp tổng của một tập sai. Đó là thay mục tiêu thay vì khôi phục đúng nghiệm đạt tối ưu.

## 17. Bài tập tự luyện

### Bài 1 — Không chọn đỉnh vẫn phải đi xuống

Đường \(0-1-2\), trọng số \(6,10,6\), không force, gốc \(0\).

1. Tính hai trạng thái ở từng đỉnh cho IS.
2. Trạng thái gốc tối ưu là gì?
3. Trạng thái tại \(1\) và \(2\) khi truy vết?
4. Vì sao gặp trạng thái \(0\) tại \(1\) không được dừng?

### Bài 2 — Một dấu vết hay hai?

Đỉnh \(v\) có:

~~~text
dp[v][0] = 5
dp[v][1] = 9
~~~

Cả hai khả thi trong bài IS.

1. Nếu cha không chọn, nên cho \(v\) trạng thái nào?
2. Nếu cha chọn, nên cho \(v\) trạng thái nào?
3. Một giá trị take duy nhất cho \(v\) có đủ không?
4. Có thể bỏ take và tính lại quyết định từ hai cell không? Chi phí theo mỗi cạnh là gì?

### Bài 3 — Truy ngược ngân sách

Gốc trọng số \(5\), hai lá \(a,b\) trọng số \(4,7\), thứ tự ghép \(a\) rồi \(b\).

1. Đáp án chọn đúng hai đỉnh liên thông chứa gốc là gì?
2. Ở bước của \(b\), số lượng cấp và remaining sau đó?
3. Ở bước của \(a\), phải đọc quyết định tại tổng nào?
4. Nếu đọc tại tổng \(2\) cho cả hai con, cấu hình sai có thể xuất hiện thế nào?

### Bài 4 — Hòa và số đỉnh

Gốc trọng số \(2\), hai lá mỗi đỉnh trọng số \(1\), bài IS.

1. Liệt kê hai nghiệm cùng giá trị tối ưu.
2. Ưu tiên trạng thái gốc \(0\) có cho ít đỉnh nhất không?
3. Cần bổ sung tiêu chí nào để đảm bảo ít đỉnh nhất trong các nghiệm giá trị tốt nhất?
4. Truy vết chỉ nhìn giá trị chính có còn đủ khi đã bổ sung tiêu chí đó không?

### Bài 5 — Force và số âm

Một đỉnh trọng số \(-8\).

1. Không force trong IS, tập nào tối ưu?
2. Force chọn, tập nào tối ưu?
3. Có được dùng điều kiện VALUE âm để báo vô nghiệm không?
4. Có được bắt đầu truy vết từ một cell không thể nhưng có value mặc định \(0\) không?

### Bài 6 — Liên thông và đỉnh trung gian

Cây \(0-1-2\) và \(0-3\), gốc \(0\), trọng số:

~~~text
[0,-100,1000,5]
~~~

1. Với \(K=2\), có được chọn \(\{0,2\}\) không?
2. Tập tối ưu với \(K=2\)?
3. Tập tối ưu với \(K=3\)?
4. Vì sao nhánh cấp số lượng dương phải khôi phục một tập có chứa đỉnh con?

### Bài 7 — Bộ nhớ và thời gian

1. Vì sao lưu cả một tập đỉnh dài theo cây con ở mọi đỉnh có thể cần \(O(n^2)\) dữ liệu trên dây?
2. Trong DP ngân sách, vì sao số hàng quyết định là \(n-1\), không phải \(n^2\)?
3. Với hàng dài \(K+1\), cận bộ nhớ dấu vết là gì?
4. Vì sao truy vết bài liên thông không nhất thiết \(O(K)\) trên cây sao khi \(K=1\)?
5. Nếu xóa bảng trung gian rồi tính lại trong truy vết, có cần tính lại cận thời gian không?

### Bài 8 — Thiết kế bộ kiểm tra

Một chương trình in:

~~~text
VALUE 20
3
0 4 4
~~~

1. Có vấn đề gì cần bắt trước khi cộng trọng số?
2. Nếu loại mã lặp rồi còn hai đỉnh, có nên tự sửa đầu ra và chấp nhận không?
3. Ngoài tổng, bài liên thông chứa gốc cần kiểm tra gì?
4. Nếu chương trình khác in một tập khác nhưng hợp lệ và cũng tối ưu, có phải sai không?

## 18. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Các cặp \((dp[u][0],dp[u][1])\):

~~~text
u=2: (0,6)
u=1: (6,10)
u=0: (10,12)
~~~

Gốc nhận trạng thái \(1\), đỉnh \(1\) nhận \(0\), đỉnh \(2\) nhận \(1\). Nghiệm \(\{0,2\}\), tổng \(12\).

Trạng thái \(0\) tại \(1\) chỉ cấm chọn chính \(1\), không cấm hậu duệ. Dừng ở đó làm mất đỉnh \(2\) và không đạt giá trị đã tính.

### Bài 2

Cha không chọn cho \(v\) chọn trạng thái \(1\), giá trị \(9\).

Cha chọn buộc \(v\) trạng thái \(0\), giá trị \(5\).

Một dấu vết không phụ thuộc trạng thái cha không thể đại diện đúng cả hai tình huống. Có thể tính lại từ hai cell và điều kiện tương thích; mỗi cạnh chỉ xét hai khả năng nên chi phí hằng số.

### Bài 3

Tập \(\{root,b\}\), tổng \(12\).

Ở bước \(b\), cấp một đỉnh, remaining giảm từ \(2\) về \(1\). Sau đó phải đọc quyết định của \(a\) tại tổng \(1\), nhận \(0\).

Nếu giữ tổng \(2\), quyết định ở giai đoạn \(a\) có thể cấp thêm một đỉnh cho \(a\). Khi đó in cả ba đỉnh, sai số lượng và không tương ứng một đường chuyển hợp lệ từ trạng thái đích.

### Bài 4

Hai nghiệm tối ưu:

- Chọn gốc, một đỉnh.
- Chọn hai lá, hai đỉnh.

Ưu tiên gốc không chọn sẽ lấy hai lá, không là nghiệm ít đỉnh nhất.

Lưu và tối ưu thêm số đỉnh theo chiều nhỏ hơn khi giá trị bằng nhau. Truy vết phải nhận chuyển đạt cả cặp tiêu chí; chỉ nhìn giá trị chính có thể chọn sai ưu tiên.

### Bài 5

Không force: tập rỗng giá trị \(0\).

Force chọn: tập \(\{0\}\), giá trị \(-8\).

Giá trị âm không chứng minh vô nghiệm. Tính khả thi phải được giữ độc lập. Cell không thể không có cấu hình để dựng, dù trường value của nó đang bằng \(0\).

### Bài 6

Không được chọn \(\{0,2\}\), vì thiếu đỉnh \(1\) trên đường nối.

- \(K=2\): chọn \(\{0,3\}\), tổng \(5\).
- \(K=3\): chọn \(\{0,1,2\}\), tổng \(900\).

Mọi đường từ nhánh của \(1\) tới gốc đi qua chính \(1\). Một nhánh nhận dương mà không chọn đỉnh con sẽ không nối được vào tập phía cha.

### Bài 7

Các kích thước cây con trên dây có thể là \(1,\ldots,n\), tổng \(O(n^2)\). Sao chép một tập cỡ cây con ở mọi đỉnh tạo lượng dữ liệu như vậy.

Mỗi cạnh cha-con tạo đúng một bước ghép, tổng \(n-1\) bước trên cây. Mỗi bước một hàng \(K+1\), nên dấu vết \(O(nK)\).

Khi \(K=1\) ở tâm sao, chỉ chọn gốc nhưng cách truy ngược mẫu vẫn đọc quyết định của mọi con. Do đó cận \(O(n)\) cho truy vết là phù hợp, không luôn \(O(K)\).

Tái tính dữ liệu đã bỏ cần một phân tích riêng về số lần và chi phí; tiết kiệm bộ nhớ có thể làm tăng thời gian.

### Bài 8

Mã \(4\) bị lặp, nên đầu ra không biểu diễn ba đỉnh phân biệt.

Bộ kiểm tra cần báo không hợp lệ, không tự sửa tập và chấp nhận như thể chương trình đã in đúng. Sau loại lặp chỉ còn hai đỉnh, còn số lượng đã khai báo là ba.

Bài liên thông còn cần đúng \(K\), chứa gốc và liên thông trong tập, cùng tổng khớp giá trị tối ưu.

Một tập khác vẫn đúng nếu thỏa mọi yêu cầu và đạt tối ưu, trừ khi đề chỉ định thêm ưu tiên hoặc đáp án duy nhất.

## 19. Quy trình khôi phục nghiệm từ DP trên cây

1. **Viết đầy đủ nghĩa trạng thái:** phạm vi cây con, trạng thái biên, ngân sách và điều kiện đã thỏa.
2. **Tách tính khả thi khỏi giá trị số.**
3. **Chọn đúng trạng thái đích ở gốc:** đúng điều kiện và đạt mục tiêu của đề.
4. **Liệt kê thông tin cần để đi ngược mỗi chuyển:** trạng thái con, số lượng, giai đoạn và mã thao tác nếu cần.
5. **Chọn lưu hoặc tính lại có căn cứ:** hai trạng thái có thể xét lại rẻ; ghép nhiều giai đoạn thường cần dấu vết tương ứng.
6. **Cập nhật giá trị và quyết định cùng nhau khi nhận ứng viên.**
7. **Giữ thứ tự con nhất quán với chỉ số giai đoạn.**
8. **Truy vết đủ trạng thái:** không chỉ đỉnh khi đề còn trạng thái hoặc số lượng.
9. **Đi ngược thứ tự ghép và giảm remaining đúng sau mỗi con.**
10. **Chỉ bỏ nhánh khi nghĩa trạng thái thật sự không chọn gì trong nhánh.**
11. **Xử lý hòa theo hợp đồng đầu ra:** một nghiệm bất kỳ khác với ít đỉnh nhất hoặc nhỏ nhất từ điển.
12. **Dùng stack lặp nếu cây gốc có thể rất sâu.**
13. **Kiểm tra nghiệm thật:** mã hợp lệ, số lượng, force, cạnh, liên thông và tổng.
14. **Đối chiếu nhỏ bằng mọi tập:** xác nhận cả tối ưu lẫn cấu hình được dựng.
15. **Tính chi phí dấu vết và tái tính:** không lưu cả tập ở mọi cell nếu một quyết định nhỏ đã đủ.

Truy vết đúng là đi theo một chuỗi các chuyển DP hợp lệ từ trạng thái đích về các trạng thái cơ sở. Khi mỗi quyết định giữ đủ điều kiện của trạng thái và bảo toàn giá trị, tập hoặc cấu hình được in ra mới là một chứng cứ cụ thể cho con số tối ưu đã tính.
