# Giải bài chọn đỉnh, phủ đỉnh và ràng buộc trạng thái cha con

## 1. Một quyết định tại đỉnh ảnh hưởng các con như thế nào?

Nhiều bài DP trên cây yêu cầu chọn một tập đỉnh:

- Không được chọn hai đỉnh kề nhau.
- Mỗi cạnh phải có ít nhất một đầu được chọn.
- Một số đỉnh bắt buộc chọn hoặc bắt buộc không chọn.
- Cần tối đa hóa lợi ích, tối thiểu hóa chi phí hoặc đếm cấu hình hợp lệ.

Cấu trúc cây giúp tách các nhánh. Khi đã biết trạng thái của đỉnh \(u\), các cây con của những con khác nhau không có cạnh nối trực tiếp với nhau. Ta có thể giải từng cây con có điều kiện rồi gộp kết quả.

Bài học dùng hai trạng thái cơ bản:

\[
dp[u][0]: u\text{ không được chọn},
\]

\[
dp[u][1]: u\text{ được chọn}.
\]

Nhưng ý nghĩa đầy đủ phải là:

> Giá trị tối ưu trong toàn bộ cây con của \(u\), với quyết định tại \(u\) đã cố định và mọi ràng buộc nội bộ được thỏa mãn.

Không định nghĩa `dp[u][1]` chỉ là “giá trị nếu chọn \(u\)” rồi bỏ qua việc nó gồm những đỉnh nào hoặc đã kiểm tra những cạnh nào.

Hai bài chính sẽ cho hai công thức khác nhau:

1. **Tập độc lập trọng số lớn nhất:** hai đầu một cạnh không được cùng chọn.
2. **Phủ đỉnh trọng số nhỏ nhất:** hai đầu một cạnh không được cùng không chọn.

Điểm khác biệt chỉ là một tổ hợp trạng thái bị cấm, nhưng mục tiêu và phép gộp phải được diễn tả đúng.

## 2. Mô hình cây có gốc và phạm vi trạng thái

### 2.1. Chọn một gốc để tổ chức tính toán

Cho cây vô hướng liên thông có \(n\ge1\) đỉnh, đánh số từ \(0\) đến \(n-1\). Chọn một gốc, chẳng hạn \(0\).

Với mỗi đỉnh \(u\):

- `parent[u]` là cha theo gốc đó.
- \(T_u\) là tập đỉnh trong cây con của \(u\), tính cả \(u\).
- Các con của \(u\) có những cây con rời nhau.
- Mọi cạnh nối \(T_u\) ra ngoài, nếu \(u\) không là gốc, chỉ là cạnh \(u-parent[u]\).

Vì chỉ có một cạnh biên, trạng thái chọn hoặc không chọn của \(u\) thường đủ để giao tiếp với phía cha trong các bài đang xét.

Chọn gốc khác có thể đổi các bảng DP nội bộ, nhưng không đổi giá trị tối ưu toàn cây nếu bài gốc không có ràng buộc phụ thuộc gốc.

### 2.2. Cạnh tới cha được xử lý ở đâu?

Khi tính `dp[u][s]`, ta kiểm tra:

- Ràng buộc riêng của các đỉnh trong \(T_u\).
- Các cạnh có cả hai đầu trong \(T_u\).

Cạnh từ \(u\) tới cha chưa được kiểm tra trong giá trị này. Nó được kiểm tra khi cha quyết định trạng thái nào của \(u\) được phép dùng.

Nhờ vậy, cùng một bảng của \(u\) có thể được dùng cho cả hai khả năng chọn hoặc không chọn cha.

### 2.3. Vì sao các nhánh có thể gộp độc lập?

Khi cố định trạng thái \(s\) của \(u\), mỗi con \(v\) chỉ cần thỏa ràng buộc trên cạnh \(u-v\).

Không có cạnh từ cây con của \(v\) sang cây con của một con khác \(z\). Do đó:

- Lựa chọn tối ưu có điều kiện trong \(T_v\) không gây vi phạm trực tiếp trong \(T_z\).
- Tổng giá trị được cộng từ các phần rời nhau.
- Ta có thể chọn trạng thái con tốt nhất riêng cho từng con.

Nếu đề thêm một ràng buộc tổng như “chọn đúng \(K\) đỉnh trong toàn cây”, sự độc lập này chưa đủ để lấy max hoặc min từng con riêng. Khi đó phải phân phối thêm số lượng giữa các nhánh.

## 3. Tập độc lập trọng số lớn nhất

### 3.1. Định nghĩa

Một tập đỉnh \(I\) là **tập độc lập** nếu không có cạnh nào có cả hai đầu thuộc \(I\).

Mỗi đỉnh \(u\) có trọng số \(w[u]\). Mục tiêu:

\[
\max\sum_{u\in I}w[u].
\]

Ở bài cơ bản, tập rỗng được phép. Nếu có trọng số âm, không bắt buộc chọn chúng chỉ vì chúng là lá.

Trường hợp mọi trọng số bằng \(1\) trở thành tìm số đỉnh lớn nhất có thể chọn mà không chọn hai đỉnh kề nhau.

### 3.2. Khi chọn \(u\)

Nếu \(u\) được chọn, mọi con \(v\) phải không được chọn.

\[
dp[u][1]
=
w[u]+\sum_{\text{con }v}dp[v][0].
\]

Trạng thái `dp[v][0]` vẫn có thể chọn các cháu của \(u\). Không cần bỏ toàn bộ cây con của \(v\).

Đây là lý do lưu trạng thái ở đỉnh gốc của cây con: cấm chọn \(v\) không đồng nghĩa cấm mọi hậu duệ của \(v\).

### 3.3. Khi không chọn \(u\)

Nếu \(u\) không được chọn, cạnh \(u-v\) không gây xung đột dù \(v\) chọn hay không.

Với mỗi con, lấy cách tốt hơn:

\[
dp[u][0]
=
\sum_{\text{con }v}
\max(dp[v][0],dp[v][1]).
\]

Không bắt buộc chọn con chỉ vì cha không chọn. Trọng số có thể làm phương án không chọn cả hai tốt hơn.

### 3.4. Khởi tạo lá và đáp án

Với lá \(u\):

\[
dp[u][0]=0,\qquad dp[u][1]=w[u].
\]

Với gốc \(r\), không có cha ràng buộc trạng thái của nó:

\[
\operatorname{answer}=\max(dp[r][0],dp[r][1]).
\]

Nếu \(n=1\), đáp án là \(\max(0,w[r])\), khi tập rỗng được phép.

Không trả riêng `dp[r][1]` nếu đề không bắt buộc chọn gốc.

### 3.5. Một phản ví dụ cho chọn đỉnh nặng nhất tham lam

Đường ba đỉnh có trọng số:

~~~text
6 -- 10 -- 6
~~~

Chọn đỉnh giữa được \(10\), làm hai đầu không chọn được. Chọn hai đầu được \(12\).

Một lựa chọn cục bộ theo trọng số đỉnh không thấy toàn bộ tác động lên các nhánh. Hai trạng thái DP giữ cả khả năng chọn và không chọn đỉnh giữa để so đúng ở mức cao hơn.

## 4. Phủ đỉnh trọng số nhỏ nhất

### 4.1. Phủ đỉnh là phủ cạnh

Một tập đỉnh \(C\) là **phủ đỉnh** nếu mỗi cạnh có ít nhất một đầu thuộc \(C\).

Mục tiêu có trọng số:

\[
\min\sum_{u\in C}w[u].
\]

Hai đầu một cạnh đều được chọn vẫn hợp lệ. Điều duy nhất bị cấm là cả hai không được chọn.

Đừng nhầm với bài “mọi đỉnh phải được chọn hoặc kề một đỉnh được chọn”, thường gọi là tập thống trị. Một đỉnh cô lập:

- Không tạo cạnh nào cần phủ, nên phủ đỉnh có thể rỗng.
- Nhưng trong bài thống trị, nó thường phải được chọn.

Hai bài không dùng cùng công thức chỉ vì đều nói tới chọn đỉnh.

### 4.2. Khi không chọn \(u\)

Mỗi cạnh \(u-v\) phải được phủ bởi đầu \(v\), nên mọi con phải được chọn:

\[
dp[u][0]
=
\sum_{\text{con }v}dp[v][1].
\]

Không chỉ cần “ít nhất một con được chọn”. Mỗi cạnh riêng \(u-v\) cần một đầu được chọn, nên nếu \(u\) không chọn thì **tất cả** các con phải chọn.

### 4.3. Khi chọn \(u\)

Cạnh từ \(u\) tới mỗi con đã được phủ bởi \(u\). Mỗi con có thể chọn hoặc không:

\[
dp[u][1]
=
w[u]
+
\sum_{\text{con }v}
\min(dp[v][0],dp[v][1]).
\]

Không bắt buộc bỏ mọi con khi đã chọn cha. Chọn cả hai đầu vẫn có thể hợp lệ, và có thể cần vì các cạnh sâu hơn hoặc vì trọng số âm.

### 4.4. Khởi tạo và đáp án

Với lá \(u\), không có cạnh nội bộ nào cần phủ:

\[
dp[u][0]=0,\qquad dp[u][1]=w[u].
\]

Đáp án ở gốc:

\[
\operatorname{answer}=\min(dp[r][0],dp[r][1]).
\]

Nếu mọi chi phí không âm và cây chỉ có một đỉnh, chọn rỗng là tốt nhất, chi phí \(0\).

Nếu cho phép trọng số âm, một phủ đỉnh tối thiểu theo trọng số có thể chọn thêm đỉnh âm dù không cần nó để phủ cạnh. Ví dụ một đỉnh duy nhất trọng số \(-5\), đáp án là \(-5\), không phải \(0\).

Điều này không mâu thuẫn: mục tiêu là tổng trọng số nhỏ nhất, không phải tập nhỏ nhất theo quan hệ bao hàm.

## 5. So sánh hai bài bằng bảng trạng thái cạnh

Với trạng thái cha \(s\), trạng thái con \(t\):

| \(s\) | \(t\) | Tập độc lập | Phủ đỉnh |
|---:|---:|---|---|
| \(0\) | \(0\) | Hợp lệ | Bị cấm |
| \(0\) | \(1\) | Hợp lệ | Hợp lệ |
| \(1\) | \(0\) | Hợp lệ | Hợp lệ |
| \(1\) | \(1\) | Bị cấm | Hợp lệ |

Hai khác biệt phải giữ cùng lúc:

- Quan hệ tương thích giữa trạng thái cha-con.
- Phép tối ưu là max hay min.

Không lấy công thức của tập độc lập rồi chỉ đổi `max` thành `min` để nhận công thức phủ đỉnh. Các trạng thái con bị buộc cũng phải đổi đúng theo bảng.

### 5.1. Công thức tổng quát

Gọi \(C_{uv}(s,t)\) là điều kiện tương thích trên cạnh từ cha \(u\) tới con \(v\).

Đặt chi phí hoặc lợi ích cục bộ:

\[
\operatorname{local}_u(s)=
\begin{cases}
0,&s=0,\\
w[u],&s=1.
\end{cases}
\]

Khi đó:

\[
dp[u][s]
=
\operatorname{local}_u(s)
+
\sum_{\text{con }v}
\operatorname{opt}_{\substack{t\in\{0,1\}\\C_{uv}(s,t)}}
dp[v][t].
\]

`opt` là max hoặc min theo đề.

Nếu không có trạng thái con hợp lệ, trạng thái cha đó là **không thể thực hiện**, không phải một số \(0\) để tùy ý cộng tiếp.

Công thức này cho thấy hai bài chính là hai ma trận tương thích khác nhau trên cùng một khung DP.

### 5.2. Quan hệ bất đối xứng phải giữ đúng ý nghĩa

Hai ma trận của tập độc lập và phủ đỉnh đều đối xứng theo hai đầu cạnh.

Một đề tổng quát có thể quy định “nếu đối tượng A chọn thì B phải chọn” theo nhãn đầu vào, không phải theo hướng gốc của cây. Khi định hướng cạnh theo cha-con, phải đổi cách tra quan hệ nếu hai đầu bị đảo.

Không giữ một ma trận bất đối xứng cố định rồi đổi gốc và mặc nhiên xem bài toán không thay đổi.

## 6. Ràng buộc bắt buộc chọn hoặc không chọn

### 6.1. Cấm trạng thái tại từng đỉnh

Giả sử mỗi đỉnh có nhãn:

- \(-1\): tự do.
- \(0\): bắt buộc không chọn.
- \(1\): bắt buộc chọn.

Nếu nhãn của \(u\) bằng \(1\), trạng thái `dp[u][0]` không hợp lệ. Nếu nhãn bằng \(0\), trạng thái `dp[u][1]` không hợp lệ.

Các công thức gộp vẫn giữ nguyên, nhưng chỉ xét trạng thái con:

- Thỏa quan hệ cạnh.
- Không bị cấm cục bộ.
- Có một cấu hình hợp lệ trong cây con.

Không sửa trọng số thành một số “cực lớn” hoặc “cực âm” để giả lập bắt buộc nếu chưa có cận và chứng minh tương ứng. Một cờ hợp lệ biểu diễn yêu cầu trực tiếp hơn.

### 6.2. Mâu thuẫn có thể lan lên cha

Trong tập độc lập, nếu hai đỉnh kề nhau đều bắt buộc chọn, không có cấu hình hợp lệ.

Trong phủ đỉnh, nếu hai đỉnh kề nhau đều bắt buộc không chọn, cạnh giữa chúng không được phủ.

Một trạng thái của cha cũng có thể không thực hiện được vì một con không còn trạng thái nào tương thích. Khi đó phải đánh dấu trạng thái cha là không hợp lệ rồi tiếp tục truyền lên.

Nếu cả hai trạng thái của gốc đều không hợp lệ, toàn bài vô nghiệm. Không in giá trị mặc định \(0\).

### 6.3. Tách giá trị và tính hợp lệ

Một cách an toàn:

~~~cpp
struct Cell {
    bool possible = false;
    long long value = 0;
};
~~~

`value` chỉ có ý nghĩa khi `possible` đúng.

Khi chọn trạng thái con, bỏ mọi cell không hợp lệ. Nếu không còn lựa chọn, đánh dấu cell cha không hợp lệ.

Cách này tránh:

- Cộng một sentinel “vô cùng” với trọng số.
- Nhầm một giá trị âm hợp lệ với vô nghiệm.
- Tràn do cộng nhiều sentinel.
- Lấy min hoặc max của một nhánh không có cấu hình.

### 6.4. Nếu dùng sentinel thì phải bảo vệ phép cộng

Một thiết kế khác có thể dùng:

- \(-\mathrm{INF}\) cho không thể trong bài max.
- \(+\mathrm{INF}\) cho không thể trong bài min.

Khi ấy, không cộng tiếp một giá trị không thể như số thật. Phải có điều kiện trước phép cộng và chứng minh sentinel nằm ngoài miền giá trị hữu hạn.

Ví dụ trọng số \(-1\) có thể là tổng tối ưu thật khi đỉnh âm bị bắt buộc chọn. Vì vậy, dùng \(-1\) làm vô nghiệm trong nội bộ là một quy ước dễ xung đột.

Chương trình của bài dùng cờ riêng để giữ phần số học đơn giản.

## 7. Thứ tự tính không cần DFS đệ quy

### 7.1. Cha trước con, rồi duyệt ngược

Các giá trị `dp[u]` cần mọi `dp[v]` của con \(v\) đã có.

Có thể:

1. Dùng BFS hoặc stack để tạo cha và một danh sách `order` mà cha đứng trước con.
2. Duyệt `order` theo chiều ngược.
3. Tính hai trạng thái của mỗi đỉnh.

Khi duyệt ngược, mọi con đã được tính trước cha.

Không cần đúng thứ tự hoàn tất của một DFS cụ thể, vì phép gộp ở đây chỉ cần phụ thuộc con-trước-cha và phép cộng không phụ thuộc thứ tự các con.

### 7.2. Tránh độ sâu lời gọi lớn

Một cây có thể là một dây dài \(n\) đỉnh. DFS đệ quy có thể vượt giới hạn ngăn xếp dù DP chỉ tốn \(O(n)\).

Chương trình mẫu:

- Dùng vector với chỉ số đầu để duyệt và dựng cha.
- Tính DP bằng vòng lặp đảo.
- Truy vết bằng stack tường minh.

Nó không tạo chuỗi lời gọi theo độ sâu cây gốc.

### 7.3. Không chỉ bỏ cạnh cha nếu đầu vào không là cây

Với cây hợp lệ, cha-con và các cây con rời nhau được xác định rõ.

Nếu đầu vào có chu trình, gán một cây duyệt rồi chạy cùng DP sẽ chỉ kiểm tra các cạnh của cây duyệt, bỏ mất cạnh ngoài cây. Tập đỉnh kết quả có thể vi phạm đồ thị gốc.

Các công thức trong bài dựa vào giả thiết cây, không phải một bộ giải chung cho mọi đồ thị.

## 8. Truy vết một tập đỉnh tối ưu

### 8.1. Chọn trạng thái gốc

Ở gốc:

- Bài max: chọn trạng thái hợp lệ có giá trị lớn hơn.
- Bài min: chọn trạng thái hợp lệ có giá trị nhỏ hơn.
- Nếu bằng nhau, có thể chọn một trong hai, trừ khi đề yêu cầu quy tắc phụ.

Nếu không trạng thái nào hợp lệ, báo vô nghiệm.

### 8.2. Chọn trạng thái từng con có điều kiện

Giả sử đã chọn trạng thái \(s\) cho \(u\).

Với mỗi con \(v\), chọn một trạng thái \(t\) sao cho:

1. Tương thích với \(s\) trên cạnh \(u-v\).
2. `dp[v][t]` hợp lệ.
3. Đạt giá trị tốt nhất trong các trạng thái con được phép.

Đẩy cặp \((v,t)\) để tiếp tục truy vết.

Mỗi đỉnh được gán đúng một trạng thái. Các đỉnh nhận trạng thái \(1\) tạo tập cần in.

### 8.3. Có thể tính lại quyết định thay vì lưu mọi lựa chọn

Vì mỗi con chỉ có hai trạng thái, khi truy vết có thể xét lại hai giá trị DP để chọn.

Không cần lưu riêng một danh sách quyết định con cho mọi trạng thái cha. Tính lại chỉ thêm hằng số công việc trên mỗi cạnh, nên tổng vẫn \(O(n)\).

Nếu số trạng thái lớn hoặc phép chuyển phức tạp hơn, việc lưu lựa chọn có thể cần thiết; quyết định theo chi phí thực tế.

### 8.4. Nhiều nghiệm tối ưu

Một số cách gán khác nhau có thể có cùng tổng.

Cách ưu tiên trạng thái \(0\) khi hòa trong chương trình chỉ giúp quyết định ổn định tại từng bước. Nó không được quảng bá như một thuật toán tìm nghiệm nhỏ nhất từ điển hay ít đỉnh nhất trong mọi nghiệm tối ưu.

Nếu đề cho phép bất kỳ nghiệm nào, kiểm tra tính hợp lệ và tổng trọng số. Không so cứng tập đỉnh với một đáp án mẫu duy nhất.

## 9. Chương trình C++17 cho hai bài và ràng buộc cục bộ

### 9.1. Đầu vào và đầu ra

Đầu vào:

~~~text
MODE n
w[0] w[1] ... w[n-1]
force[0] force[1] ... force[n-1]
n - 1 dòng cạnh u v
~~~

Trong đó:

- `MODE = IS`: tập độc lập trọng số lớn nhất.
- `MODE = VC`: phủ đỉnh trọng số nhỏ nhất.
- `force[u]` là \(-1\), \(0\) hoặc \(1\) theo quy ước ở mục 6.
- \(1\le n\le200\,000\).
- \(-10^9\le w[u]\le10^9\).
- Đỉnh từ \(0\) đến \(n-1\).
- Đầu vào là cây vô hướng liên thông hợp lệ.
- Tập rỗng được phép nếu không vi phạm ràng buộc.

Nếu vô nghiệm, in `IMPOSSIBLE`.

Nếu có nghiệm:

- Dòng đầu `VALUE answer`.
- Dòng thứ hai là số đỉnh được chọn.
- Dòng thứ ba là các đỉnh được chọn theo mã tăng dần; có thể rỗng.

### 9.2. Mã nguồn

~~~cpp
#include <array>
#include <iostream>
#include <string>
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

    string mode;
    int n;
    cin >> mode >> n;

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

    bool minimize = (mode == "VC");

    bool compatible[2][2];
    for (int s = 0; s < 2; ++s) {
        for (int t = 0; t < 2; ++t) {
            if (mode == "IS") {
                compatible[s][t] = !(s == 1 && t == 1);
            } else {
                compatible[s][t] = !(s == 0 && t == 0);
            }
        }
    }

    auto better = [minimize](long long a, long long b) {
        return minimize ? a < b : a > b;
    };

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

    auto choose_child = [&](int v, int parent_state) {
        int chosen = -1;

        for (int t = 0; t < 2; ++t) {
            if (!compatible[parent_state][t] || !dp[v][t].possible) {
                continue;
            }

            if (chosen == -1 ||
                better(dp[v][t].value, dp[v][chosen].value)) {
                chosen = t;
            }
        }

        return chosen;
    };

    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];

        for (int s = 0; s < 2; ++s) {
            if (force[u] != -1 && force[u] != s) {
                continue;
            }

            bool possible = true;
            long long total = (s == 1 ? weight[u] : 0);

            for (int v : adj[u]) {
                if (parent[v] != u) {
                    continue;
                }

                int t = choose_child(v, s);
                if (t == -1) {
                    possible = false;
                    break;
                }

                total += dp[v][t].value;
            }

            dp[u][s] = Cell{possible, possible ? total : 0};
        }
    }

    int root_state = -1;
    for (int s = 0; s < 2; ++s) {
        if (!dp[0][s].possible) {
            continue;
        }

        if (root_state == -1 ||
            better(dp[0][s].value, dp[0][root_state].value)) {
            root_state = s;
        }
    }

    if (root_state == -1) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    vector<int> state(n, -1);
    vector<pair<int, int>> st;
    st.push_back({0, root_state});

    while (!st.empty()) {
        auto [u, s] = st.back();
        st.pop_back();
        state[u] = s;

        for (int v : adj[u]) {
            if (parent[v] != u) {
                continue;
            }

            // dp[u][s] hợp lệ bảo đảm có một trạng thái con phù hợp.
            int t = choose_child(v, s);
            st.push_back({v, t});
        }
    }

    int selected = 0;
    for (int s : state) {
        selected += (s == 1);
    }

    cout << "VALUE " << dp[0][root_state].value << '\n';
    cout << selected << '\n';

    bool first = true;
    for (int u = 0; u < n; ++u) {
        if (state[u] == 1) {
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

### 9.3. Những giả thiết của mã

`MODE` chỉ nhận `IS` hoặc `VC`, các nhãn force hợp lệ và dữ liệu là cây theo định dạng.

Hàm chọn trạng thái con được dùng trong lúc tính DP khi các con đã hoàn tất, và trong truy vết khi trạng thái cha đã được chứng minh khả thi. Vì vậy, truy vết không nhận trạng thái \(-1\) ở một con.

Chương trình không dùng số lớn làm vô nghiệm. Giá trị số của cell không hợp lệ bị bỏ qua.

Nếu thay ma trận tương thích cho một bài khác, cần giữ đúng điều kiện local, cách định hướng cạnh và mục tiêu min/max của bài mới.

### 9.4. Ví dụ tập độc lập

~~~text
IS 5
7 3 4 2 1
-1 -1 -1 -1 -1
0 1
0 2
0 3
0 4
~~~

Đầu ra:

~~~text
VALUE 10
4
1 2 3 4
~~~

Chọn tâm \(0\) chỉ được \(7\). Bỏ tâm và chọn bốn lá được \(3+4+2+1=10\).

### 9.5. Cùng cây, bài phủ đỉnh

~~~text
VC 5
7 3 4 2 1
-1 -1 -1 -1 -1
0 1
0 2
0 3
0 4
~~~

Đầu ra:

~~~text
VALUE 7
1
0
~~~

Chọn tâm phủ mọi cạnh với chi phí \(7\). Không chọn tâm thì phải chọn tất cả lá, chi phí \(10\).

### 9.6. Mâu thuẫn do ràng buộc

~~~text
IS 2
5 6
1 1
0 1
~~~

Đầu ra:

~~~text
IMPOSSIBLE
~~~

Cả hai đầu cạnh đều bắt buộc chọn, vi phạm tập độc lập.

Với `MODE = VC` và hai nhãn force đều bằng \(0\), kết luận cũng là vô nghiệm vì cạnh không được phủ.

## 10. Chứng minh tính đúng

### 10.1. Trạng thái lá

Một lá không có cạnh tới con:

- Nếu trạng thái bị cấm cục bộ, không có cấu hình tương ứng.
- Nếu trạng thái \(0\) được phép, giá trị cục bộ là \(0\).
- Nếu trạng thái \(1\) được phép, giá trị cục bộ là \(w[u]\).

Đây là toàn bộ cây con của lá nên khởi tạo đúng.

### 10.2. Bước quy nạp

Giả sử bảng của mọi con \(v\) đã đúng.

Cố định trạng thái \(s\) của \(u\).

Mọi cấu hình hợp lệ trong \(T_u\) phải chọn một trạng thái \(t\) cho từng con sao cho:

- Quan hệ trên cạnh \(u-v\) được thỏa.
- Cây con \(T_v\) có một cấu hình hợp lệ với trạng thái đó.

Theo giả thiết quy nạp, giá trị tốt nhất có điều kiện trong \(T_v\) là `dp[v][t]`.

Các cây con không có cạnh nối lẫn nhau. Vì vậy, tối ưu từng con riêng trong tập trạng thái tương thích rồi cộng với giá trị cục bộ của \(u\) cho một cận tối ưu toàn bộ.

Ngược lại, ghép các cấu hình con đạt những giá trị đó với trạng thái \(s\) của \(u\) tạo một cấu hình hợp lệ: cạnh nội bộ đã được kiểm tra trong con, cạnh tới \(u\) đã được kiểm tra bằng ma trận.

Do đó, công thức đạt đúng tối ưu, không chỉ là một cận.

Nếu một con không có trạng thái tương thích khả thi, không thể có cấu hình cho trạng thái \(s\) của \(u\), nên đánh dấu không thể là đúng.

### 10.3. Đáp án ở gốc

Cây con của gốc là toàn bộ cây. Không còn cạnh phía cha cần kiểm tra.

Lấy min hoặc max trong các trạng thái gốc khả thi cho đáp án toàn bài. Nếu cả hai không khả thi, không có cấu hình hợp lệ nào.

### 10.4. Truy vết

Mỗi quyết định con được chọn đúng trong tập trạng thái đã dùng để tính giá trị cha.

Lặp lại xuống mọi đỉnh tạo một tập thỏa:

- Force cục bộ.
- Mọi quan hệ cạnh.
- Tổng giá trị đúng bằng giá trị DP gốc.

Những lựa chọn hòa có thể tạo tập khác, nhưng cùng tối ưu. Không cần giữ đúng một tập cố định để chứng minh tính đúng.

## 11. Quan hệ bù giữa tập độc lập và phủ đỉnh

### 11.1. Bù của một tập độc lập là phủ đỉnh

Cho một tập đỉnh \(I\), đặt:

\[
C=V\setminus I.
\]

Nếu \(I\) độc lập, không cạnh nào có cả hai đầu trong \(I\). Vì vậy, mỗi cạnh có ít nhất một đầu ngoài \(I\), tức thuộc \(C\). Do đó \(C\) là phủ đỉnh.

Ngược lại, nếu \(C\) phủ mọi cạnh, hai đầu một cạnh không thể đều nằm trong \(V\setminus C\). Phần bù là một tập độc lập.

Đây là một song ánh giữa:

- Các tập độc lập.
- Các phủ đỉnh.

Lập luận không cần trọng số không âm. Nó nói về tính hợp lệ của tập.

### 11.2. Hệ thức giá trị có trọng số

Gọi:

\[
W_{\text{all}}=\sum_{u\in V}w[u].
\]

Với hai tập bù nhau:

\[
w(I)+w(C)=W_{\text{all}}.
\]

Nếu không có ràng buộc cục bộ:

\[
\operatorname{MaxWeightIndependentSet}
+
\operatorname{MinWeightVertexCover}
=
W_{\text{all}}.
\]

Với mọi trọng số bằng \(1\):

\[
\alpha(T)+\tau(T)=n,
\]

trong đó \(\alpha\) là kích thước tập độc lập lớn nhất, \(\tau\) là kích thước phủ đỉnh nhỏ nhất.

Có thể dùng quan hệ này để đối chiếu hai bản DP độc lập.

### 11.3. Force phải đổi sang điều kiện bù

Nếu trong bài tập độc lập, đỉnh \(u\) bắt buộc chọn, thì trong phủ đỉnh bù, nó bắt buộc **không chọn**.

Quy tắc chuyển:

- Force \(-1\) giữ \(-1\).
- Force \(0\) thành \(1\).
- Force \(1\) thành \(0\).

Chạy hai mode với cùng một mảng force rồi áp công thức bù có thể sai, vì hai bài khi đó không còn được ghép bởi phép bù.

Nếu một bài vô nghiệm, bài bù với force đã đảo cũng vô nghiệm. Hệ thức số chỉ dùng khi có nghiệm hữu hạn.

### 11.4. Kiểm tra được cả trọng số âm

Một đỉnh duy nhất có trọng số \(-5\), không force:

- Tập độc lập tối ưu là rỗng, giá trị \(0\).
- Phủ đỉnh tối ưu theo trọng số chọn đỉnh đó, chi phí \(-5\).
- Tổng \(0+(-5)=-5=W_{\text{all}}\).

Không được ép phủ đỉnh phải là một tập tối tiểu theo bao hàm nếu đề chỉ yêu cầu tổng trọng số nhỏ nhất.

### 11.5. “Lớn nhất” khác “không thêm được nữa”

Một tập độc lập **cực đại theo bao hàm** là tập không thêm được đỉnh nào nữa mà vẫn độc lập.

Nó chưa chắc có trọng số hoặc số đỉnh lớn nhất. Với đường trọng số \(6,10,6\), chọn riêng đỉnh giữa là một tập không thêm được đỉnh khác, nhưng giá trị \(10\) thua hai đầu \(12\).

Khi có trọng số âm, tập tối ưu theo trọng số thậm chí có thể chưa cực đại theo bao hàm: không muốn thêm một đỉnh âm dù việc thêm vẫn hợp lệ.

Cùng một sự phân biệt xuất hiện giữa phủ đỉnh tối tiểu theo bao hàm và phủ đỉnh có tổng trọng số nhỏ nhất.

## 12. Đếm các cấu hình hợp lệ

### 12.1. Cùng trạng thái, đổi phép gộp

Nếu mục tiêu là đếm mọi cách chọn hợp lệ thay vì tối ưu, đặt:

\[
ways[u][s]
=
\text{số cấu hình trong }T_u\text{ với trạng thái }s.
\]

Nếu trạng thái \(s\) được phép cục bộ:

\[
ways[u][s]
=
\prod_{\text{con }v}
\left(
\sum_{\substack{t\in\{0,1\}\\C_{uv}(s,t)}}ways[v][t]
\right).
\]

Nếu trạng thái bị cấm, số cách bằng \(0\).

- Cộng theo các lựa chọn trạng thái thay thế của cùng một con.
- Nhân giữa các cây con độc lập.
- Không cộng số cách các con thay cho nhân, vì một cấu hình toàn cây phải đồng thời chọn một cấu hình ở mỗi nhánh.

Với lá không bị cấm:

\[
ways[u][0]=ways[u][1]=1.
\]

Trạng thái lá đã cố định tương ứng đúng một cấu hình, không phải \(0\) cách.

### 12.2. Mã gộp theo cùng ma trận

Hàm sau giả sử đã có:

- Cây có gốc `root`.
- `parent` và `order` như chương trình trước.
- Mảng force hợp lệ.
- Ma trận tương thích theo đúng hướng cha-con.

Nó đếm modulo \(10^9+7\), không dùng trọng số.

~~~cpp
#include <array>
#include <vector>
using namespace std;

long long count_assignments(
    const vector<vector<int>>& adj,
    const vector<int>& parent,
    const vector<int>& order,
    const vector<int>& force,
    const bool compatible[2][2],
    int root) {

    const long long MOD = 1'000'000'007LL;
    int n = static_cast<int>(adj.size());

    vector<array<long long, 2>> ways(
        n, array<long long, 2>{0, 0});

    for (int i = static_cast<int>(order.size()) - 1; i >= 0; --i) {
        int u = order[i];

        for (int s = 0; s < 2; ++s) {
            if (force[u] != -1 && force[u] != s) {
                continue;
            }

            long long value = 1;

            for (int v : adj[u]) {
                if (parent[v] != u) {
                    continue;
                }

                long long subtotal = 0;
                for (int t = 0; t < 2; ++t) {
                    if (compatible[s][t]) {
                        subtotal += ways[v][t];
                    }
                }
                subtotal %= MOD;
                value = value * subtotal % MOD;
            }

            ways[u][s] = value;
        }
    }

    return (ways[root][0] + ways[root][1]) % MOD;
}
~~~

Với modulus này, hai thừa số sau modulo đều nhỏ hơn \(10^9+7\), tích nằm trong miền `long long` 64 bit. Nếu đổi modulus lớn hơn, cần xét lại phép nhân, không chỉ thay hằng số.

### 12.3. Số cách bằng \(0\) modulo chưa chắc vô nghiệm

Một số lượng cấu hình dương có thể chia hết cho modulus, nên giá trị lưu bằng \(0\).

Nếu cần biết khả thi ngoài số cách modulo, giữ một cờ khả thi hoặc tính bằng một logic riêng. Không suy ra vô nghiệm chỉ từ:

~~~cpp
ways[root][0] + ways[root][1] == 0
~~~

sau khi đã lấy modulo.

Đây là khác biệt giữa “không có cấu hình” và “số cấu hình có phần dư bằng không”.

### 12.4. Các công thức đối chiếu nhỏ

Với tập độc lập không force:

- Một đỉnh: \(2\) tập, rỗng và tập chứa đỉnh đó.
- Hai đỉnh có cạnh: \(3\) tập.
- Dây ba đỉnh: \(5\) tập.
- Dây bốn đỉnh: \(8\) tập.

Trên dây \(n\) đỉnh, số tập độc lập là \(F_{n+2}\), với \(F_0=0,F_1=1\).

Trên sao có một tâm và \(n-1\) lá:

- Không chọn tâm: chọn tùy ý tập con các lá, có \(2^{n-1}\) cách.
- Chọn tâm: mọi lá không chọn, có \(1\) cách.

Tổng:

\[
2^{n-1}+1.
\]

Nhờ phép bù, số phủ đỉnh không force bằng số tập độc lập, dù công thức trạng thái có các tổ hợp hợp lệ khác nhau.

## 13. Đếm số nghiệm tối ưu

### 13.1. Không phải đếm mọi nghiệm

Nếu đề hỏi vừa giá trị tối ưu vừa số tập đạt tối ưu, chỉ dùng công thức đếm tất cả cấu hình sẽ sai.

Ví dụ sao bốn đỉnh, mọi trọng số \(1\):

- Có \(2^3+1=9\) tập độc lập.
- Tập độc lập lớn nhất là ba lá, chỉ có một tập đạt giá trị \(3\).

Số nghiệm hợp lệ và số nghiệm tối ưu là hai đại lượng khác nhau.

### 13.2. Lưu giá trị cùng số cách

Mỗi trạng thái có thể giữ:

~~~text
possible
bestValue
ways
~~~

Khi xét các trạng thái tương thích của một con:

- Nếu thấy giá trị tốt hơn, thay bestValue và nhận ways của trạng thái mới.
- Nếu bằng bestValue, cộng ways.
- Nếu kém hơn, bỏ.
- Bỏ mọi trạng thái không khả thi.

Sau khi chọn nhóm giá trị tốt nhất của mỗi con:

- Cộng giá trị tốt nhất vào tổng cha.
- Nhân số cách tốt nhất giữa các con.

Ở gốc, xử lý hai trạng thái theo quy tắc so sánh và cộng khi hòa tương tự.

### 13.3. Vì sao cộng khi hòa không đếm lặp?

Hai trạng thái con \(0\) và \(1\) mô tả các tập khác nhau tại chính đỉnh con. Các cấu hình giữa chúng rời nhau.

Các lựa chọn ở những cây con khác nhau cũng xác định một tập đỉnh toàn cây duy nhất khi ghép. Vì các cây con rời nhau, tích số cách đúng theo nguyên lý nhân.

Cờ possible vẫn cần độc lập nếu số cách lấy modulo. Ways bằng \(0\) modulo không làm trạng thái trở thành không thể.

### 13.4. Truy vết một nghiệm không cần đếm tất cả

Nếu đề chỉ cần một tập tối ưu, phần đếm số cách có thể bỏ hoàn toàn.

Giữ dữ liệu nhỏ nhất đáp ứng đề giúp giảm số trường, bộ nhớ và các điều kiện hòa phải kiểm tra.

Không biến một bài tối ưu đơn giản thành bài đếm nếu đầu ra không yêu cầu điều đó.

## 14. Khi hai trạng thái chưa đủ

### 14.1. Chọn đúng \(K\) đỉnh

Nếu cần chọn đúng \(K\) đỉnh, một nhánh không thể tự lấy phương án tốt nhất bất kể chọn bao nhiêu đỉnh.

Cần thêm chiều số lượng:

\[
dp[u][s][k]
=
\text{tối ưu trong }T_u,\text{ trạng thái }u=s,
\text{ chọn đúng }k\text{ đỉnh}.
\]

Khởi tạo cục bộ:

- Không chọn \(u\): số lượng ban đầu \(0\).
- Chọn \(u\): số lượng ban đầu \(1\).

Khi ghép một con, phân phối tổng số lượng giữa phần đã ghép và cây con mới. Đây là một dạng knapsack trên cây.

Các trạng thái số lượng không đạt được phải không hợp lệ, không khởi tạo tất cả bằng \(0\).

Cách ghép trực tiếp có thể có cận \(O(nK^2)\) theo một phân tích thô; cần tính theo giới hạn và kích thước cây con của bài cụ thể. Không giữ nguyên tuyên bố \(O(n)\) của hai trạng thái không có chiều số lượng.

### 14.2. Tập phải không rỗng

Chương trình mẫu cho phép tập rỗng khi hợp lệ.

Nếu đề bắt buộc chọn ít nhất một đỉnh, chỉ lưu “u chọn hay không” rồi lấy max gốc có thể trả rỗng, nhất là khi trọng số âm.

Có thể bổ sung thông tin “đã chọn ít nhất một đỉnh trong phần này” hoặc thiết kế trạng thái tương đương. Ràng buộc này nói về toàn bộ tập, không chỉ gốc.

Không ép chọn gốc để thay cho “chọn ít nhất một đỉnh”: nghiệm tốt nhất có thể nằm hoàn toàn ở một nhánh khác.

### 14.3. Bài thống trị cần phân biệt việc đã được phủ

Yêu cầu mọi đỉnh được chọn hoặc kề một đỉnh được chọn không phải phủ đỉnh.

Với một đỉnh không chọn, cần biết:

- Nó đã được một con chọn phủ chưa?
- Hay còn chờ cha chọn để phủ?
- Có còn yêu cầu nào chưa thỏa khi ghép xong các con?

Chỉ một nhãn “không chọn” có thể gộp các tình huống có tương lai khác nhau. Cần trạng thái bổ sung hoặc một cách xử lý điều kiện ít nhất một con phù hợp.

Đây là ví dụ cho nguyên tắc: giữ đủ thông tin ở biên cây con để phía cha quyết định được.

### 14.4. Tập được chọn phải liên thông

Một ràng buộc liên thông của các đỉnh được chọn có thể liên kết nhiều nhánh qua đỉnh cha.

Không thể tự lấy max ở từng con rồi cộng mà bỏ qua việc các tập con chọn trong hai nhánh có nối được qua \(u\) hay không.

Cần mô hình riêng cho phần được chọn kết nối tới biên hoặc đã hoàn tất. Không suy ra mọi bài chọn đỉnh đều có đúng hai trạng thái.

### 14.5. Thay đổi force qua nhiều truy vấn

Chương trình mẫu giải một hệ ràng buộc tĩnh.

Nếu đổi force của một đỉnh, giá trị DP của các tổ tiên có thể thay đổi tới tận gốc. Cập nhật riêng `dp[u]` rồi giữ nguyên phần trên không đủ.

Chạy lại toàn bộ \(O(n)\) cho mỗi truy vấn có thể thành \(O(nq)\). Các bài có nhiều cập nhật cần khai thác thêm cấu trúc hoặc dùng thuật toán phù hợp, không tự nhận cận tuyến tính tổng từ một lần DP.

## 15. Độ phức tạp và kiểm soát số

### 15.1. Hai trạng thái cơ bản là tuyến tính

Trong chương trình tối ưu:

- Dựng cha và order: \(O(n)\).
- Mỗi cạnh được xét số lần hằng số cho hai trạng thái.
- Mỗi lần chọn trạng thái con chỉ xét hai khả năng.
- Truy vết xét mỗi cạnh số lần hằng số.
- In tập đỉnh bằng một lượt theo mã, không cần sắp xếp.

Tổng:

\[
T=O(n),\qquad M=O(n).
\]

Các bảng đều tuyến tính, không phải \(O(n^2)\). Vòng lặp con nằm trong vòng đỉnh không tự làm thành bậc hai, vì tổng số cạnh cha-con chỉ là \(n-1\).

### 15.2. Cận giá trị và tổng trung gian

Với:

\[
n\le200\,000,\qquad |w[u]|\le10^9,
\]

mọi cấu hình chọn một tập đỉnh có:

\[
\left|\sum_{u\text{ chọn}}w[u]\right|
\le n10^9
\le2\cdot10^{14}.
\]

Mỗi phép gộp chỉ cộng các phần cây con rời nhau và giá trị cục bộ. Các tổng từng phần cũng nằm trong cận theo số đỉnh đã ghép.

`long long` đủ theo cận này. `int` 32 bit không đủ cho giá trị tổng.

Không có phép cộng với vô cùng trong chương trình, vì tính hợp lệ tách khỏi số.

### 15.3. Bộ nhớ cell có thể có padding

Một cell gồm `bool` và `long long` không nhất thiết chiếm đúng \(1+8=9\) byte. Cấu trúc có thể có padding để căn chỉnh.

Khi cần ước lượng sát giới hạn, dùng kích thước thực của cấu trúc trên môi trường đang dùng và tính cả:

- Hai cell cho mỗi đỉnh.
- Danh sách kề.
- Mảng trọng số, force, cha, order và trạng thái truy vết.
- Stack các cặp đỉnh-trạng thái.
- Các đối tượng vector và dung lượng dự trữ.

Không sao chép toàn bộ tập nghiệm vào từng cell chỉ để cuối cùng in một tập. Lưu DP rồi truy vết bằng trạng thái giúp giữ bộ nhớ tuyến tính.

### 15.4. Cây dây và cây sao kiểm tra hai mặt khác nhau

Cây dây dài kiểm tra:

- Không dùng đệ quy sâu.
- Tính con trước cha.
- Truy vết đi qua chuỗi dài.

Cây sao kiểm tra:

- Cộng đủ mọi con.
- Không ghi đè kết quả gộp.
- Không quét mọi con cho mỗi con khác.
- Không reset dữ liệu toàn cục ở từng nhánh.

Cả hai vẫn phải có thời gian tuyến tính với các công thức hai trạng thái trong bài.

### 15.5. Rừng là một biến thể khác của hợp đồng đầu vào

Nếu đầu vào là rừng, có thể chạy mỗi thành phần riêng khi mục tiêu và ràng buộc không nối các thành phần:

- Giá trị tối ưu cộng giữa các thành phần.
- Số cách nhân giữa các thành phần.
- Truy vết bắt đầu từ từng gốc.

Chương trình mẫu chỉ bắt đầu tại \(0\), dựa vào giả thiết cây liên thông. Không dùng nguyên cho rừng rồi bỏ quên các thành phần khác.

## 16. Những lỗi thường gặp

### 16.1. Định nghĩa trạng thái thiếu phạm vi

Nếu `dp[u][1]` chỉ được hiểu là trọng số của \(u\), phép gộp có thể bỏ quên các hậu duệ.

Trạng thái là giá trị trong **toàn bộ cây con**, với trạng thái của \(u\) cố định và mọi cạnh nội bộ đã hợp lệ.

Cạnh tới cha là phần chưa xử lý, sẽ được kiểm tra ở bước gộp của cha.

### 16.2. Cấm cả cây con khi chọn một đỉnh

Trong tập độc lập, chọn \(u\) chỉ cấm chọn các con trực tiếp. Các cháu có thể được chọn thông qua trạng thái con không chọn.

Dùng `dp[v][0]`, không bỏ luôn mọi giá trị dưới \(v\).

### 16.3. Không chọn cha thì bắt buộc chọn con trong tập độc lập

Đây không phải ràng buộc độc lập. Cha không chọn thì con có thể chọn hoặc không.

Công thức đúng lấy max hai trạng thái con. Với trọng số âm hoặc một cấu hình có lợi sâu hơn, trạng thái không chọn con có thể tốt hơn.

### 16.4. Phủ đỉnh nhưng chỉ cần một con chọn khi cha không chọn

Mỗi cạnh \(u-v\) phải được phủ riêng. Nếu \(u\) không chọn, mọi con \(v\) đều phải chọn.

“Ít nhất một con” có thể xuất hiện trong một bài thống trị đỉnh, nhưng không đúng cho vertex cover.

### 16.5. Đã chọn cha thì cấm chọn con trong phủ đỉnh

Hai đầu cùng chọn vẫn phủ cạnh hợp lệ. Cấm điều này áp thêm một ràng buộc không có trong đề.

Bài phủ đỉnh chọn cha thì con được tự do lấy min hai trạng thái.

### 16.6. Dùng \(0\) cho cả không thể và giá trị rỗng

Một trạng thái không thể không được cạnh tranh với cấu hình có tổng \(0\).

Ví dụ một con bắt buộc chọn nhưng cạnh không cho phép chọn nó dưới trạng thái cha hiện tại: trạng thái cha phải không hợp lệ, không phải nhận thêm \(0\).

Cờ possible trong chương trình tách hai ý nghĩa này.

### 16.7. Chặn đáp án max về \(0\) dù có force

Không force và cho phép tập rỗng, max toàn cây ít nhất \(0\).

Nhưng nếu một đỉnh âm bị bắt buộc chọn, mọi cấu hình hợp lệ có thể có tổng âm. Lấy:

~~~cpp
max(answer, 0LL)
~~~

ở cuối sẽ tạo một giá trị không tương ứng với tập hợp lệ.

Chỉ các trạng thái rỗng thật sự được phép mới có giá trị \(0\).

### 16.8. Bỏ qua force trong truy vết

DP có thể tính đúng nhưng truy vết lại chỉ nhìn trọng số hoặc trạng thái cha mà quên tính hợp lệ của cell con.

Chọn đúng trong các trạng thái đã dùng để tính DP. Một trạng thái bị force cấm phải bị loại cả khi tối ưu lẫn khi dựng nghiệm.

### 16.9. So cứng tập đỉnh khi có hòa

Hai nghiệm có cùng tổng và đều thỏa mọi cạnh có thể khác nhau.

Ví dụ một cạnh với hai trọng số đều \(1\): chọn đầu nào cũng là tập độc lập lớn nhất, và chọn đầu nào cũng là phủ đỉnh nhỏ nhất.

Kiểm tra tổng và tính hợp lệ, hoặc tuân theo quy tắc ưu tiên nếu đề yêu cầu. Không tự thêm một yêu cầu trùng đáp án mẫu.

### 16.10. Cộng số cách thay vì nhân giữa các con

Một cấu hình của cha cần chọn một cấu hình ở từng cây con. Vì các cây con độc lập, số tổ hợp là tích.

Cộng dùng khi chọn giữa những phương án thay thế cho cùng một phần, chẳng hạn trạng thái \(0\) hoặc \(1\) của một con.

Phân biệt hai lớp lựa chọn trước khi viết công thức đếm.

### 16.11. Đếm mọi nghiệm thay cho đếm nghiệm tối ưu

Trong bài tối ưu có đếm, chỉ những trạng thái con đạt giá trị tốt nhất được góp số cách.

Các trạng thái hợp lệ nhưng kém giá trị không được cộng vào số nghiệm tối ưu của cha.

### 16.12. Truyền sai thứ tự tính

Nếu tính \(u\) trước khi mọi con hoàn tất, các cell con có thể còn ở giá trị mặc định.

Dùng order cha-trước-con rồi đảo. Không dựa vào mã đỉnh: cha có thể mang mã lớn hơn con.

### 16.13. DP đúng cho cây duyệt nhưng bỏ cạnh của đồ thị gốc

Nếu dữ liệu không là cây, một cạnh ngoài cây duyệt có thể cấm một cặp trạng thái mà DP không kiểm tra.

Không chuyển bài trên đồ thị tổng quát thành cây chỉ bằng cách lấy một DFS tree rồi bỏ phần còn lại.

### 16.14. Sao chép tập đỉnh vào mọi cell

Mỗi cell chỉ cần giá trị và tính hợp lệ cho bài tìm một nghiệm. Lưu cả vector đỉnh được chọn rồi sao chép trong từng phép gộp có thể làm thời gian và bộ nhớ tăng mạnh.

Truy vết sau khi có bảng DP giữ được chi phí tuyến tính cho hai trạng thái.

## 17. Bộ kiểm thử có chủ đích

### 17.1. Một đỉnh trọng số dương

Với \(w[0]=5\), không force:

- IS: giá trị \(5\), chọn \(\{0\}\).
- VC: giá trị \(0\), chọn rỗng.

Không có cạnh không có nghĩa hai bài cùng phải chọn đỉnh hoặc cùng có đáp án bằng trọng số của nó.

### 17.2. Một đỉnh trọng số âm

Với \(w[0]=-5\), không force:

- IS: giá trị \(0\), chọn rỗng.
- VC: giá trị \(-5\), chọn \(\{0\}\).

Nếu force bằng \(1\), IS cũng phải chọn đỉnh và nhận \(-5\). Không được tự thay đáp án bằng \(0\).

Nếu force bằng \(0\), cả hai chỉ có cấu hình rỗng và giá trị \(0\).

### 17.3. Một cạnh, trọng số bằng nhau

~~~text
Hai đỉnh 0,1
Cạnh 0 -- 1
w = [1,1]
force = [-1,-1]
~~~

IS có tối ưu \(1\), hai nghiệm. VC cũng tối ưu \(1\), hai nghiệm.

Số cấu hình hợp lệ của mỗi bài là \(3\), không phải \(2\). Ca này phân biệt số nghiệm tối ưu với số nghiệm hợp lệ.

### 17.4. Đường ba đỉnh đánh bại tham lam

~~~text
0 -- 1 -- 2
w = [6,10,6]
~~~

Không force:

- IS chọn \(\{0,2\}\), giá trị \(12\).
- VC chọn \(\{1\}\), giá trị \(10\).

Tổng trọng số là \(22\), đúng hệ thức bù.

Nếu chọn trước đỉnh nặng nhất cho IS hoặc chọn trước lá rẻ hơn cho VC, một chiến lược tham lam đơn giản có thể trả kết quả kém tối ưu.

### 17.5. Bảng DP tính tay trên dây bốn đỉnh

Cây:

~~~text
0 -- 1 -- 2 -- 3
w = [4,1,5,3]
~~~

Gốc \(0\), không force. Các cặp được ghi theo thứ tự \((dp[u][0],dp[u][1])\):

| Đỉnh | IS | VC |
|---:|---|---|
| \(3\) | \((0,3)\) | \((0,3)\) |
| \(2\) | \((3,5)\) | \((3,5)\) |
| \(1\) | \((5,4)\) | \((5,4)\) |
| \(0\) | \((5,9)\) | \((4,8)\) |

IS tối ưu \(9\), chọn \(\{0,2\}\). VC tối ưu \(4\), chọn \(\{1,3\}\).

Hai bảng có thể trùng vài hàng nhưng khác ở gốc. Không lấy sự trùng của một ví dụ nhỏ làm bằng chứng hai công thức tương đương.

### 17.6. Force buộc phải bỏ lựa chọn lợi ích cao

Đường:

~~~text
0 -- 1 -- 2
w = [100,1,100]
~~~

Nếu đỉnh \(1\) bị ép chọn:

- IS chỉ chọn được đỉnh giữa, giá trị \(1\).
- VC có thể chọn đỉnh giữa, tối ưu \(1\).

Nếu đỉnh \(1\) bị ép không chọn:

- IS chọn hai đầu, giá trị \(200\).
- VC bắt buộc chọn hai đầu, chi phí \(200\).

Cùng force không có nghĩa hai giá trị luôn trùng; ở ca này chúng trùng vì cấu trúc và trọng số cụ thể. Các bảng trạng thái vẫn phải được tính đúng cho từng bài.

### 17.7. Force mâu thuẫn

- IS: hai đỉnh kề nhau cùng force \(1\) phải vô nghiệm.
- VC: hai đỉnh kề nhau cùng force \(0\) phải vô nghiệm.

Đặt cạnh gây mâu thuẫn ở sâu trong một nhánh, không chỉ ở gốc, để kiểm tra tính không thể được truyền lên.

### 17.8. Mọi trọng số bằng \(0\)

Mọi cấu hình hợp lệ đều có cùng giá trị \(0\). Đây là ca tốt để kiểm tra phá hòa, truy vết, giá trị \(0\) và đếm tối ưu.

IS có thể chọn rỗng. VC trên cây có cạnh vẫn phải chọn đủ đỉnh để phủ cạnh, dù mọi chi phí đều \(0\).

### 17.9. Trọng số đơn vị trên dây và sao

Không force, \(w[u]=1\):

**Dây \(n\) đỉnh:**

\[
\operatorname{IS}=\left\lceil\frac n2\right\rceil,\qquad
\operatorname{VC}=\left\lfloor\frac n2\right\rfloor.
\]

**Sao \(n\ge2\):**

\[
\operatorname{IS}=n-1,\qquad
\operatorname{VC}=1.
\]

Với \(n=1\), IS bằng \(1\), VC bằng \(0\).

Các dạng này cho đáp án trực tiếp trên ca rất lớn, đồng thời kiểm tra chiều sâu hoặc bậc lớn của cài đặt.

### 17.10. Trọng số lớn

Dùng nhiều đỉnh có trọng số \(10^9\) để tổng vượt 32 bit, chẳng hạn các lá của một sao lớn trong bài IS.

Dùng cả trọng số âm và force chọn trong một ca riêng để kiểm tra tổng âm hữu hạn.

Không cần tạo số ngoài ràng buộc đề để kiểm tra một lời giải đã chứng minh theo miền cụ thể; hãy chọn ca sát cận hợp lệ.

### 17.11. Đổi nhãn và thứ tự cạnh

Hoán vị mã đỉnh, trọng số, force và các cạnh nhất quán. Giá trị tối ưu phải giữ nguyên.

Gốc kỹ thuật của chương trình vẫn là đỉnh \(0\) sau hoán vị, tức có thể tương ứng một đỉnh cũ khác. Với hai bài đối xứng trên cạnh này, đổi gốc xử lý không đổi mục tiêu toàn cây.

Tập truy vết có thể khác khi có hòa. Sau khi đổi nhãn ngược, nó vẫn phải là một tập hợp lệ với cùng giá trị tối ưu.

## 18. Đối chiếu bằng vét cạn trên cây nhỏ

### 18.1. Liệt kê mọi tập đỉnh

Với \(n\) nhỏ, chẳng hạn \(n\le20\), mỗi bitmask biểu diễn một tập chọn:

\[
0\le mask<2^n.
\]

Với mỗi mask:

1. Kiểm tra force ở mọi đỉnh.
2. Kiểm tra từng cạnh:
   - IS: không có hai bit đầu cạnh cùng bằng \(1\).
   - VC: không có hai bit đầu cạnh cùng bằng \(0\).
3. Nếu hợp lệ, cộng trọng số các đỉnh được chọn.
4. Giữ max hoặc min.
5. Nếu cần, đếm các mask đạt tối ưu.

Nếu không có mask hợp lệ, đáp án là vô nghiệm.

Số tập tăng theo \(2^n\), nên chỉ dùng làm bộ đối chiếu nhỏ. Với nhiều ca liên tiếp, có thể chọn \(n\le15\) hoặc nhỏ hơn để giữ thời gian phù hợp.

### 18.2. Không chỉ liệt kê tập cực đại hoặc tối tiểu

Nếu bộ vét cạn chỉ xét các tập độc lập không thêm được nữa, nó có thể bỏ tập tối ưu trọng số khi có đỉnh âm.

Nếu chỉ xét phủ đỉnh tối tiểu theo bao hàm, nó có thể bỏ tập tối ưu chứa thêm một đỉnh âm.

Liệt kê mọi mask rồi kiểm tra đúng định nghĩa là một bộ đối chiếu độc lập rõ ràng.

### 18.3. Kiểm tra tập truy vết

Với đầu ra có nghiệm:

- Mọi mã đỉnh hợp lệ, không lặp.
- Tập thỏa toàn bộ force.
- Mỗi cạnh thỏa quan hệ của mode.
- Tổng trọng số các đỉnh được in bằng giá trị đã báo.
- Giá trị đó bằng tối ưu do vét cạn.

Kiểm tra đúng giá trị chưa đủ nếu đề yêu cầu cả tập. Truy vết lỗi có thể in một tập vi phạm cạnh dù DP gốc đúng.

Nếu nhiều tập cùng tối ưu, không yêu cầu tập in ra trùng một mask cụ thể của bộ vét cạn.

### 18.4. Sinh cả ca có nghiệm và vô nghiệm

Sinh cây nhỏ bằng cách mỗi đỉnh mới nối với một đỉnh đã có, sau đó đổi nhãn để không dựa vào thứ tự cha nhỏ hơn con.

Có thể tạo:

- Force ngẫu nhiên, bao gồm các ca mâu thuẫn.
- Một tập độc lập hợp lệ trước, rồi ép một số đỉnh theo tập đó để bảo đảm còn ít nhất một nghiệm.
- Phủ đỉnh hợp lệ bằng phần bù của một tập độc lập, rồi ép một phần trạng thái.
- Một mâu thuẫn chắc chắn bằng cách ép hai đầu một cạnh cùng chọn cho IS, hoặc cùng không chọn cho VC.

Tập hợp lệ được tạo trước không nhất thiết tối ưu; nó chỉ chứng minh ca có ít nhất một cấu hình.

Trọng số nên có dương, \(0\) và âm. Chỉ thử số dương dễ bỏ sót lỗi liên quan tập rỗng và dùng số âm làm dấu vô nghiệm.

### 18.5. Dùng hệ thức bù

Với cùng cây và trọng số:

1. Giải IS với force ban đầu.
2. Đảo force \(0\leftrightarrow1\), giữ \(-1\).
3. Giải VC với force đã đảo.
4. Đối chiếu tính khả thi.
5. Nếu có nghiệm, kiểm tra tổng hai giá trị bằng tổng mọi trọng số.

Đây là kiểm tra giữa hai cách chuyển trạng thái khác nhau. Nó không thay thế kiểm tra trực tiếp nếu hai bản cùng mắc một lỗi về force hoặc đọc dữ liệu.

### 18.6. Biến đổi trọng số phải phù hợp

Nhân mọi trọng số với cùng một hằng số dương giữ thứ tự giá trị của các cấu hình:

- Tập nghiệm tối ưu giữ nguyên.
- Giá trị tối ưu nhân cùng hằng số.
- Tính khả thi không đổi.

Chỉ dùng khi các trọng số mới và tổng còn nằm trong miền số hợp lệ.

Ngược lại, cộng cùng một hằng số vào mọi trọng số có thể đổi nghiệm tối ưu, vì các tập chọn có số đỉnh khác nhau.

Ví dụ một đỉnh trọng số \(-1\) trong IS: tối ưu chọn rỗng. Cộng \(2\) làm trọng số thành \(1\), tối ưu chuyển sang chọn đỉnh.

Không mang tính chất dịch trọng số của một bài mà mọi nghiệm có cùng số phần tử sang bài chọn tập có kích thước biến đổi.

### 18.7. Thêm ràng buộc làm miền nghiệm nhỏ đi

Khi thêm force mà không xóa các force cũ:

- Nếu bài max vẫn có nghiệm, giá trị mới không thể lớn hơn trước.
- Nếu bài min vẫn có nghiệm, giá trị mới không thể nhỏ hơn trước.
- Có thể chuyển sang vô nghiệm.

Số nghiệm hợp lệ không tăng. Nhưng số nghiệm tối ưu không nhất thiết đơn điệu: loại mức tối ưu cũ có thể làm một mức kém hơn với nhiều tập trở thành tối ưu mới.

Phân biệt giá trị tối ưu, số nghiệm hợp lệ và số nghiệm tối ưu khi kiểm tra tính chất.

### 18.8. Giữ ca sai để tái hiện

Nếu DP khác vét cạn, giữ cây, trọng số, force, mode và mask chứng minh kết quả.

Có thể in hai cell ở một đỉnh đã khoanh vùng để so với tính tay. Một ca ba hoặc bốn đỉnh thường làm rõ lỗi trạng thái hơn log dài của một cây lớn.

Khi rút gọn, giữ cạnh gây mâu thuẫn hoặc sự đánh đổi trọng số. Không xóa phần duy nhất tạo ra điều kiện sai rồi kết luận lỗi biến mất ngẫu nhiên.

## 19. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| IS chọn hai đỉnh kề nhau | Chọn cha có buộc con dùng trạng thái \(0\) không? |
| IS bỏ hết các cháu khi chọn cha | Có nhầm cấm con với cấm cả cây con không? |
| VC có cạnh không được phủ | Cha không chọn có buộc mọi con chọn không? |
| VC đắt hơn cần thiết | Có cấm chọn cả hai đầu một cách không có trong đề không? |
| Ca force mâu thuẫn vẫn trả \(0\) | Có dùng số mặc định cho trạng thái không thể không? |
| Đỉnh âm bị bắt buộc chọn nhưng đáp án không âm | Có chặn max về \(0\) sai điều kiện không? |
| Giá trị đúng, tập in sai | Truy vết có xét tương thích, force và cell khả thi không? |
| Chỉ khác tập với đáp án mẫu | Có nhiều nghiệm tối ưu và đề cho phép bất kỳ không? |
| Đếm ít khi có nhiều nhánh | Có cộng số cách giữa các con thay vì nhân không? |
| Đếm quá nhiều nghiệm tối ưu | Có nhận cả trạng thái kém giá trị thay vì chỉ các trạng thái hòa tối ưu không? |
| Ways bằng \(0\) bị coi là vô nghiệm | Có nhầm phần dư modulo với tính khả thi không? |
| Sai khi mã cha lớn hơn con | Thứ tự tính có dựa vào nhãn thay vì quan hệ cha-con không? |
| Runtime Error trên cây dây | Có DFS đệ quy sâu hoặc truy vết trạng thái không hợp lệ không? |
| Time Limit Exceeded trên cây sao | Có gộp lặp mọi con hoặc sao chép cả tập ở từng cell không? |
| Sai tổng trọng số lớn | Các phép cộng, giá trị DP và biến tổng có đủ rộng không? |
| Sai trên đồ thị có chu trình | Bài có thật sự là cây, hay DP đã bỏ các cạnh ngoài cây duyệt? |

Kiểm tra theo thứ tự:

1. Ý nghĩa trạng thái và miền cây con.
2. Bảng tương thích trên cạnh.
3. Tính hợp lệ cục bộ và lan truyền vô nghiệm.
4. Thứ tự con-trước-cha.
5. Phép max/min, cộng/nhân và xử lý hòa.
6. Truy vết và kiểu số.

Một lỗi mô hình ở tầng đầu không được sửa chỉ bằng đổi dấu so sánh ở phần lấy đáp án cuối.

## 20. Bài tập tự luyện

### Bài 1 — Viết công thức

Với một đỉnh \(u\) và các con \(v\):

1. Viết \(dp[u][0]\), \(dp[u][1]\) cho IS.
2. Viết hai giá trị cho VC.
3. Cặp trạng thái nào bị cấm trong mỗi bài?
4. Với lá trọng số \(7\), không force, hai cell ban đầu là gì?

### Bài 2 — Lựa chọn không tham lam

Đường ba đỉnh:

~~~text
0 -- 1 -- 2
w = [6,10,6]
~~~

1. Tập độc lập tối ưu và giá trị?
2. Phủ đỉnh tối ưu và giá trị?
3. Tổng hai giá trị bằng bao nhiêu?
4. Vì sao chọn đỉnh nặng nhất trước không giải đúng IS?

### Bài 3 — Trọng số âm và force

Cây chỉ có một đỉnh trọng số \(-8\).

1. IS không force có giá trị bao nhiêu?
2. IS force chọn có giá trị bao nhiêu?
3. VC không force có giá trị bao nhiêu?
4. Những kết quả này cho thấy điều gì về việc dùng \(-1\) làm vô nghiệm hoặc chặn max về \(0\)?

### Bài 4 — Phép bù có force

Dùng đường của Bài 2, force cho IS:

~~~text
[1,-1,0]
~~~

1. Mảng force tương ứng của VC là gì?
2. Giá trị IS có force là bao nhiêu?
3. Giá trị VC với force đã đảo là bao nhiêu?
4. Tổng có bằng tổng trọng số không?
5. Vì sao không dùng cùng force cho hai bài khi kiểm tra hệ thức?

### Bài 5 — Cấu hình hợp lệ và tối ưu

Cây sao năm đỉnh, mọi trọng số \(1\), không force.

1. Giá trị IS và VC?
2. Có bao nhiêu tập độc lập hợp lệ?
3. Có bao nhiêu tập độc lập đạt giá trị lớn nhất?
4. Nếu mọi trọng số đổi thành \(0\), số nghiệm tối ưu IS có thay đổi không?
5. Vì sao chỉ biết giá trị tối ưu không đủ để suy ra số cách?

### Bài 6 — Điều kiện toàn cục

Đường ba đỉnh trọng số \(6,10,6\), nhưng phải chọn đúng một đỉnh.

1. Giá trị IS tối ưu mới là bao nhiêu?
2. Vì sao bảng hai trạng thái không lưu số lượng có thể trả sai?
3. Thêm chiều nào?
4. Nếu yêu cầu chỉ là tập không rỗng, có được ép chọn gốc thay thế không?

### Bài 7 — Thứ tự và cận

1. Vì sao đảo một order cha-trước-con đủ cho DP trong bài?
2. Cây dây gây rủi ro gì cho bản đệ quy?
3. Cây sao kiểm tra được những lỗi nào?
4. Với \(n=200\,000\), \(|w|\le10^9\), cận độ lớn tổng là bao nhiêu?
5. Có cần lưu toàn bộ tập đỉnh trong mỗi cell để truy vết không?

### Bài 8 — Đếm nghiệm tối ưu khi hòa

Trong IS, trạng thái \(u=0\) có hai con \(v,z\). Không có force tại \(u\).

Dữ liệu đã tối ưu của các con:

~~~text
v:
  trạng thái 0: value = 3, ways = 2
  trạng thái 1: value = 3, ways = 5

z:
  chỉ trạng thái 0 khả thi: value = 4, ways = 3
~~~

1. Giá trị \(dp[u][0]\) bằng bao nhiêu?
2. Số cách tối ưu của trạng thái này bằng bao nhiêu, trước khi modulo?
3. Vì sao cộng ở \(v\) nhưng nhân giữa \(v,z\)?

## 21. Hướng dẫn tự đối chiếu bài tập

### Bài 1

IS:

\[
dp[u][0]=\sum_v\max(dp[v][0],dp[v][1]),
\]

\[
dp[u][1]=w[u]+\sum_vdp[v][0].
\]

VC:

\[
dp[u][0]=\sum_vdp[v][1],
\]

\[
dp[u][1]=w[u]+\sum_v\min(dp[v][0],dp[v][1]).
\]

IS cấm \((1,1)\); VC cấm \((0,0)\). Lá không force có hai giá trị \(0,7\), dù ý nghĩa tối ưu và cách dùng ở cha khác nhau.

### Bài 2

IS chọn \(\{0,2\}\), giá trị \(12\). VC chọn \(\{1\}\), chi phí \(10\).

Tổng \(22\), bằng tổng mọi trọng số.

Đỉnh giữa trọng số \(10\) lớn nhất riêng lẻ, nhưng chọn nó ngăn chọn cả hai đầu có tổng \(12\). DP giữ cả hai khả năng tại đỉnh giữa để so toàn bộ hiệu ứng.

### Bài 3

- IS không force: \(0\), tập rỗng.
- IS force chọn: \(-8\).
- VC không force: \(-8\), chọn đỉnh âm.

Tổng âm có thể là tối ưu hợp lệ. Không dùng một số âm trong miền đáp án làm vô nghiệm nếu không có trạng thái tách biệt. Cũng không chặn max về \(0\) khi tập rỗng bị force loại.

### Bài 4

Force VC:

~~~text
[0,-1,1]
~~~

IS bắt buộc chọn \(0\), bỏ \(2\); đỉnh \(1\) không chọn được vì kề \(0\). Giá trị \(6\).

VC bỏ \(0\), chọn \(2\); để phủ cạnh \(0-1\), phải chọn \(1\). Tổng \(10+6=16\).

\[
6+16=22.
\]

Phép bù đổi lựa chọn ở từng đỉnh. Cùng một force không phản ánh phép bù nên không cho đúng cặp miền nghiệm cần so.

### Bài 5

Sao năm đỉnh:

\[
\operatorname{IS}=4,\qquad\operatorname{VC}=1.
\]

Số tập độc lập hợp lệ:

\[
2^4+1=17.
\]

Chỉ một tập đạt IS lớn nhất: cả bốn lá.

Nếu mọi trọng số bằng \(0\), mọi tập độc lập hợp lệ đều tối ưu, nên có \(17\) nghiệm tối ưu.

Cùng giá trị số có thể do rất nhiều tập khác nhau tạo ra; phần đếm cần giữ số cách theo các trạng thái và xử lý hòa.

### Bài 6

Chọn đúng một đỉnh thì tối ưu là đỉnh giữa, giá trị \(10\), khác tối ưu không giới hạn số lượng là \(12\).

Thêm chiều \(k\) biểu diễn số đỉnh đã chọn và ghép theo phân phối số lượng giữa các nhánh.

Tập không rỗng không đồng nghĩa phải chứa gốc. Ép gốc có thể loại mất nghiệm tốt nhất nằm ở một đỉnh khác.

### Bài 7

Cha đứng trước con trong order, nên khi đảo, mọi con được tính trước cha. Công thức chỉ phụ thuộc các bảng con và phép gộp giữa các phần rời.

Cây dây có thể tạo độ sâu lời gọi \(n\). Cây sao kiểm tra cộng đủ nhiều con, không ghi đè, không xử lý lặp theo cặp con và không sao chép dư thừa.

Cận tổng:

\[
n10^9\le2\cdot10^{14}.
\]

Dùng `long long`. Để dựng một nghiệm, chỉ cần bảng giá trị và tính hợp lệ, rồi chọn lại trạng thái con trong truy vết; không cần sao chép tập vào mỗi cell.

### Bài 8

Vì \(u=0\) trong IS, cả hai trạng thái của \(v\) đều được phép và cùng giá trị tốt nhất \(3\). Số cách của \(v\) là:

\[
2+5=7.
\]

Con \(z\) góp giá trị \(4\), số cách \(3\).

Do đó:

\[
dp[u][0]=3+4=7,
\]

\[
ways[u][0]=7\cdot3=21.
\]

Cộng vì chọn một trong các cấu hình thay thế của \(v\). Nhân vì một cấu hình toàn bộ phải chọn đồng thời một cấu hình của \(v\) và một cấu hình của \(z\).

## 22. Quy trình giải bài chọn đỉnh trên cây

1. **Định nghĩa tập hợp lệ:** cấm hai đầu cùng chọn, cấm cả hai không chọn hay một quan hệ khác?
2. **Chốt mục tiêu:** max lợi ích, min chi phí, đếm hợp lệ hay đếm tối ưu.
3. **Định nghĩa phạm vi cell:** toàn bộ cây con, trạng thái ở gốc cây con cố định, cạnh tới cha chưa xử lý.
4. **Viết bảng tương thích cha-con trước công thức.**
5. **Xử lý force bằng tính hợp lệ:** không trộn với một số giá trị thật.
6. **Giữ đủ thông tin biên:** hai trạng thái chỉ đủ khi lựa chọn tương lai không cần thông tin khác.
7. **Tạo cha và order an toàn theo độ sâu:** tính con trước cha.
8. **Gộp độc lập đúng điều kiện:** tối ưu từng con rồi cộng; đếm lựa chọn thì cộng trong một con và nhân giữa các con.
9. **Lấy đáp án trong mọi trạng thái gốc hợp lệ.**
10. **Truy vết theo đúng trạng thái cha và các cell khả thi.**
11. **Kiểm soát số và modulo:** tổng trọng số đủ rộng; số cách modulo không thay thế cờ khả thi.
12. **Đối chiếu nhỏ bằng mọi tập đỉnh và kiểm tra tập in ra.**
13. **Thử trọng số âm, \(0\), force mâu thuẫn, dây sâu và sao nhiều con.**
14. **Mở rộng trạng thái khi có số lượng, liên thông hoặc yêu cầu phủ khác.**

DP hai trạng thái hiệu quả vì cây chỉ nối mỗi cây con với phía ngoài qua đỉnh gốc của nó. Khi trạng thái biên và quan hệ cha-con được định nghĩa đúng, các nhánh trở thành những bài con độc lập; sự khác nhau giữa tập độc lập và phủ đỉnh được xử lý trực tiếp bằng ma trận tương thích và mục tiêu tối ưu.
