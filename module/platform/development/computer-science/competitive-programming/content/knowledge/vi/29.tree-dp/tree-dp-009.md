# Phân tích chi phí gộp để tránh độ phức tạp vượt giới hạn

DP trên cây thường được mô tả bằng câu “tính xong các con rồi gộp vào cha”. Câu đó chưa cho biết thuật toán nhanh hay chậm. Một phép gộp có thể chỉ cộng hai số, thử mọi cặp trạng thái, chèn từng khóa vào một map, hoặc sao chép cả một bảng lớn.

Để biết lời giải có chạy trong giới hạn, cần đếm **tổng công việc của mọi lần gộp**, kể cả khởi tạo, sao chép và xóa dữ liệu. Nhân số vòng lặp lớn nhất tại một đỉnh với n đôi khi cho một cận quá thô; ngược lại, nói “mỗi cạnh xét một lần” có thể bỏ sót hàng triệu phép xử lý bên trong cạnh đó.

Bài học phân biệt ba kiểu gộp quan trọng: tích kích thước của hai phần, chuyển dữ liệu từ phần nhỏ sang phần lớn, và tính tất cả nhánh trừ một trong rerooting. Mỗi cận sẽ đi kèm điều kiện mà mã phải đáp ứng.

## 1. Bắt đầu bằng đơn vị công việc

Với một đỉnh u, giả sử các con là v1,...,vd. Gọi:

- a là kích thước phần của u đã ghép trước một lượt.
- b là kích thước cây con mới đưa vào.
- K là giới hạn số lượng trạng thái, nếu bài có.
- d là số nhánh hoặc bậc đang xét.
- C(a,b) là chi phí thật của một lần ghép.

Mục tiêu phân tích là:

~~~text
tổng C(a,b) qua mọi lần ghép
+ tổng chi phí ngoài phép ghép
~~~

Không mặc định “kích thước” luôn có cùng nghĩa:

| Đại lượng | Có thể đếm gì? |
|---|---|
| Số đỉnh vật lý của phần | Số đối tượng gốc mà phần đại diện |
| Độ dài bảng DP | Số chỉ số được cấp phát hoặc duyệt |
| Số trạng thái khả thi | Những ô có một phương án hợp lệ |
| Số khóa map | Số giá trị khác nhau đang lưu |
| Khối lượng hoặc ngân sách | Một chiều số học, có thể lớn hơn số đỉnh |
| Số bản ghi đang sống | Các phần tử thực sự tồn tại trong bộ nhớ |

Một cây con có 1000 đỉnh cùng màu chỉ cần một khóa tần suất. Một cây con có một đỉnh chi phí 1000 lại có thể cần xét ngân sách tới 1000. Dùng nhầm hai đại lượng này làm chứng minh không khớp mã.

### 1.1. Đếm lần lặp hay lần cập nhật thành công?

Xét:

~~~cpp
for (int i = 1; i <= A; ++i) {
    for (int j = 1; j <= B; ++j) {
        if (unreachable(i, j)) {
            continue;
        }
        relax(i, j);
    }
}
~~~

Dù chỉ một vài lần relax thực sự đổi giá trị, hai vòng vẫn kiểm tra A*B cặp.

Cần phân biệt:

- Số cặp chỉ số đã được thử.
- Số cặp vượt điều kiện khả thi.
- Số lần giá trị đích được cải thiện.

Độ phức tạp nền của đoạn trên tính theo số cặp được duyệt, không theo số lần max thay đổi đáp án.

Nếu danh sách trạng thái thưa được lưu và duyệt trực tiếp, số trạng thái khả thi mới có thể là giới hạn vòng lặp. Một mảng dày cùng câu lệnh continue chưa tự biến thành cấu trúc thưa.

### 1.2. Một lệnh gọi hàm không đồng nghĩa O(1)

Các lệnh sau có thể chứa chi phí đáng kể:

~~~text
next = vector(K+1, NEG)
copy = dp[child]
mergeMaps(A,B)
sort(states)
clear(container)
~~~

Muốn coi chúng là hằng số hoặc chỉ tính một lần, phải xem thao tác thực sự làm gì và bao nhiêu lần được gọi.

Trong DP cây, một bảng ở nhánh sâu có thể được sao chép lại ở mọi tổ tiên. Tổng kích thước các cây con không nhất thiết là O(n).

## 2. Các dạng phép gộp dẫn đến những cách phân tích khác nhau

| Công việc trong một lần gộp | Cận điển hình tại lần đó | Cách phân tích toàn cây |
|---|---:|---|
| Cộng một vài giá trị vô hướng | O(1) | Đếm số cạnh hoặc số con |
| Quét cả hai bảng | O(a+b) | Đếm số lần mỗi phần bị đọc lại |
| Thử mọi cặp trạng thái | O(ab) | Đếm cặp hoặc dùng hàm thế |
| Thử số lượng có chặn K | Số cặp i,j trong miền hợp lệ | Phân tích miền cặp bị cắt |
| Chèn bản ghi của phần nhỏ | O(min(a,b)*chi_phí_chèn) | Lập luận tăng gấp đôi |
| Mỗi con quét mọi anh em | O(d²) tại đỉnh | Tổng bình phương bậc |
| Prefix/suffix cho mọi nhánh | O(d*chi_phí_merge) | Tổng bậc |

Không chọn một chứng minh chỉ vì nó thường đi cùng tên kỹ thuật. Đếm cặp cho phép gộp O(ab) khác với lập luận tăng gấp đôi cho phép di chuyển O(min(a,b)).

### 2.1. Đổi thứ tự hai phần không giúp mọi phép gộp

Nếu chi phí là ab, đổi a và b vẫn là ab.

Nếu chi phí là a+b vì phải đọc hết hai dãy, đổi bên giữ lại cũng không đổi chi phí đọc.

Nếu chỉ duyệt phần nguồn để thêm vào phần đích, chọn nguồn nhỏ có thể giảm rõ công việc. Khi đó small-to-large mới tác động vào giới hạn vòng lặp.

Một dòng swap không tự tạo cận O(n log n) nếu sau nó code vẫn chạy hai vòng mọi cặp.

### 2.2. Hình cây tạo ra ca xấu khác nhau

- Cây đường: dữ liệu lớn có thể bị sao chép qua nhiều tổ tiên.
- Cây sao: một đỉnh có rất nhiều nhánh, làm lộ việc quét mọi anh em cho từng con.
- Cây cân bằng: nhiều lần ghép hai phần có kích thước tương đương.
- Cây dạng chổi: kết hợp một đường dài với một vùng nhiều nhánh, làm lộ cả việc sao chép và chi phí bậc lớn.

Không chỉ thử cây ngẫu nhiên rồi kết luận hằng số đã tốt. Một hình cây cụ thể có thể đẩy đúng thao tác lặp lại tới cực hạn.

## 3. Vì sao tổng kích thước cây con có thể bậc hai?

Xét đường có gốc ở một đầu:

~~~text
1 - 2 - 3 - ... - n
~~~

Kích thước cây con lần lượt:

~~~text
n, n-1, n-2, ..., 1
~~~

Do đó:

~~~text
tổng size[u] = n(n+1)/2 = O(n²)
~~~

Nếu với mỗi u, ta sao chép toàn bộ dữ liệu của cây con để tạo một bảng độc lập, tổng chi phí có thể bậc hai ngay cả khi mỗi cạnh chỉ là cạnh cha–con duy nhất.

### 3.1. “Mỗi đỉnh chỉ xuất hiện một lần” cần nói rõ ở đâu

Mỗi đỉnh xuất hiện một lần trong cây gốc. Nhưng giá trị hoặc bản ghi của nó có thể nằm trong bảng của mọi tổ tiên.

Với đỉnh cuối đường n, dữ liệu của nó có thể được sao từ bảng n lên n−1, rồi n−2, tới 1. Đó là n−1 lần xử lý cùng một nội dung gốc.

Phải đếm số lần tham gia cấu trúc hoặc thao tác, không chỉ đếm số nhãn trong input.

### 3.2. Truyền bằng giá trị có thể thêm một lượt quét ẩn

Nếu hàm merge nhận hai vector theo giá trị trong khi bên gọi vẫn giữ cả hai, có thể tạo bản sao của toàn bộ bảng trước khi bắt đầu vòng gộp.

Độ phức tạp không chỉ là thân hàm. Nó còn gồm cách truyền tham số, trả kết quả, gán và giải phóng.

Với C++, có thể dùng tham chiếu hằng để đọc nguồn, dùng swap hoặc move khi chuyển quyền sở hữu dữ liệu. Nhưng cần giữ đúng nhu cầu: nếu cha lấy mất bảng con, các bước truy vết hoặc truy vấn sau không được tiếp tục coi bảng con là bản độc lập còn nguyên.

## 4. Gộp dạng tích: tổng ab không nhất thiết là n lần n²

Giả sử ban đầu mỗi đỉnh là một phần một phần tử. Mỗi phép gộp hợp hai phần rời nhau A và B, kích thước a,b, thành một phần a+b.

Nếu vòng gộp làm O(ab) công việc, có thể đếm theo cặp đối tượng gốc.

### 4.1. Mỗi cặp gặp nhau đúng một lần

Một cặp đỉnh x,y ban đầu nằm ở hai phần khác nhau.

Có đúng một phép gộp đầu tiên đưa chúng vào cùng phần. Sau đó chúng không bị tách ra, nên không thể lại trở thành một cặp nằm ở hai đầu vào khác nhau.

Tại phép gộp hai phần a,b, có đúng ab cặp có một đầu trong mỗi phần.

Do đó, nếu hợp đủ n đỉnh thành một phần:

~~~text
tổng ab = C(n,2) = n(n-1)/2
~~~

Kết luận này không phụ thuộc hình cây hoặc thứ tự ghép các con, miễn là:

- Các phần đầu vào thực sự rời nhau.
- Kích thước bằng số đối tượng gốc.
- Mỗi phép gộp chỉ hợp, không tạo bản sao sống độc lập hoặc tách phần.

Cách nhìn gộp các bảng cây con và chi phí tích kích thước được nêu trong [USACO Guide — Combining Subtrees](https://usaco.guide/adv/comb-sub). Ví dụ và phép đếm cụ thể dưới đây được trình bày độc lập cho mô hình đang xét.

### 4.2. Một chứng minh bằng bình phương

Với một lần hợp:

~~~text
(a+b)² - a² - b² = 2ab
~~~

Cộng qua mọi phép hợp, các bình phương của phần trung gian xuất hiện một lần khi tạo và một lần khi bị dùng làm đầu vào, nên triệt tiêu.

Ban đầu có n phần kích thước 1; cuối cùng có phần kích thước n:

~~~text
2 * tổng ab = n² - n
~~~

Đây là một ví dụ dùng hàm thế: chọn một đại lượng của cấu trúc sao cho chênh lệch của nó bao phủ đúng công việc mỗi lần.

### 4.3. Ví dụ sáu đối tượng

Một lịch hợp theo kiểu đường:

~~~text
1+1 -> 2: công việc 1
2+1 -> 3: công việc 2
3+1 -> 4: công việc 3
4+1 -> 5: công việc 4
5+1 -> 6: công việc 5
tổng = 15
~~~

Một lịch khác:

~~~text
1+1 -> 2: 1
1+1 -> 2: 1
1+1 -> 2: 1
2+2 -> 4: 4
4+2 -> 6: 8
tổng = 15
~~~

C(6,2)=15 trong cả hai trường hợp.

Một lần cuối có thể tốn lớn, nhưng không thể giả định mọi lần đều hợp hai phần kích thước gần n khi các phần đang được hợp dần từ những singleton.

### 4.4. Áp dụng cho bảng DP dài theo kích thước cây con

Nếu phần hiện tại có a đỉnh, con mới có b đỉnh, và các chỉ số là:

~~~text
1 <= i <= a
1 <= j <= b
~~~

thì số cặp i,j là ab. Không cần gán ý nghĩa “i là nhãn một đỉnh” trong trạng thái; phép đếm theo cặp đối tượng chỉ là cách tính tổng số lượt.

Đổi thứ tự các con không đổi tổng ab trong mô hình đầy đủ này.

Nếu có trạng thái 0 cho bỏ một nhánh, các lượt i hoặc j bằng 0 tạo thêm công việc tuyến tính theo độ dài bảng. Phải đếm chúng riêng, thay vì khẳng định mọi lệnh trong chương trình chính xác bằng C(n,2).

## 5. Vì sao dùng sai kích thước làm cận đếm cặp không còn khớp?

Tại u, trước khi ghép con v, phần đã xử lý có a đỉnh. Sau ghép mới có a+size[v].

Nếu vòng i chạy tới **toàn bộ size[u]** ngay từ con đầu, nó không còn biểu diễn phần đã hợp. Các ô nguồn chưa tạo vẫn bị quét, thậm chí có thể bị dùng sai nếu khởi tạo không chuẩn.

### 5.1. Cây sao cho thấy sự khác biệt

Gốc có n−1 lá, mỗi lá b=1.

Với cận đúng, kích thước phần đã ghép tăng:

~~~text
1,2,3,...,n-1
~~~

Số lượt dạng ab là:

~~~text
1+2+...+(n-1) = O(n²)
~~~

Nếu mỗi lần đều cho i chạy tới n, số lượt là n(n−1), vẫn O(n²) ở ca sao nhưng hằng số lớn hơn và bất biến phần đã ghép bị mất.

Trên các hình cây khác, dùng size[u] thay a có thể gây cận bậc cao hơn khi cộng qua nhiều cấp. Không dùng kết quả đếm cặp cho những vòng không còn ứng với hai phần rời đang được hợp.

### 5.2. Hai cây con lớn không được tính lại mọi cặp ở nhiều tổ tiên

Nếu đã tạo bảng chung của một vùng rồi ở cha lại thử mọi cặp đỉnh **nằm bên trong chính vùng đó**, cặp x,y có thể bị xử lý nhiều lần.

Phép đếm O(n²) chỉ tính các cặp nằm ở **hai đầu vào khác nhau của lần gộp hiện tại**. Nó không bao gồm việc chạy lại một bài bậc hai trên toàn bảng kết quả ở mỗi đỉnh.

### 5.3. Có chiều bổ sung thì phải nhân thêm đúng chi phí

Nếu mỗi cặp i,j còn thử cặp trạng thái màu, ngân sách hoặc biên khác, tổng ab chỉ là số cặp theo kích thước.

- Hai trạng thái biên hằng số: thường chỉ thêm một hằng số.
- M trạng thái không cố định: có thể thêm M hoặc M².
- Một lần chuyển cần truy vấn map: thêm chi phí tìm/chèn.
- Cần xử lý đa thức hoặc ma trận tại mỗi cặp: phải tính chi phí phép đó.

Không nói “mỗi cặp gặp một lần” rồi bỏ qua công việc không hằng số thực hiện khi nó gặp nhau.

## 6. Tree knapsack có giới hạn K

Một mô hình thường gặp:

~~~text
dp[u][t] = giá trị lớn nhất của tập đúng t đỉnh,
nằm trong cây con u, liên thông và chứa u.
~~~

Chọn gốc bắt buộc r; cần đúng K đỉnh. Khi ghép một con v:

- Có thể bỏ cả nhánh v.
- Hoặc lấy j>=1 đỉnh theo dp[v][j].
- Phần cũ dùng i>=1 đỉnh, chứa u.
- Trạng thái mới dùng i+j, chỉ giữ nếu i+j<=K.

Giới hạn đúng:

~~~text
i <= min(a,K)
j <= min(b,K-i)
~~~

a,b vẫn là số đỉnh vật lý của hai phần trước ghép.

### 6.1. Cận thô và cận theo toàn bộ lịch gộp

Mỗi lượt có không quá K² cặp, và có n−1 lượt. O(nK²) là một cận trên thô.

Nhưng nếu mã chặn theo a,b thật và i+j<=K, các lượt không thể đều đạt K² một cách độc lập. Tổng số cặp dương có thể được tính bằng một hàm thế bị chặn, cho O(nK).

Đây là kết quả cho miền số lượng theo đỉnh và kiểu gộp cụ thể đang xét. Nó không tự áp dụng cho mọi bài mang tên tree knapsack.

### 6.2. Đếm chính xác số cặp ở một lần

Đặt:

~~~text
g(a,b) =
số cặp số nguyên (i,j) thỏa
1<=i<=a, 1<=j<=b, i+j<=K
~~~

Chọn:

~~~text
F(s) = tổng max(s-d,0), d từ 1 đến K-1
~~~

F(s) đếm những cặp vị trí có khoảng cách nhỏ hơn K trong một dãy s phần tử.

Khi đặt khối a cạnh khối b, các cặp mới băng qua biên. Gọi i là vị trí tính từ biên về bên trái, j tính từ biên về bên phải. Khoảng cách hai vị trí là i+j−1, nên điều kiện khoảng cách <K tương đương i+j<=K.

Vì vậy:

~~~text
g(a,b) = F(a+b) - F(a) - F(b)
~~~

### 6.3. Tổng qua mọi lượt gộp

Ban đầu n phần singleton, F(1)=0. Khi hợp các phần, F của phần trung gian triệt tiêu.

Với 1<=K<=n:

~~~text
tổng g(a,b) = F(n)
= tổng (n-d), d từ 1 đến K-1
= (K-1)*n - K*(K-1)/2
< nK
~~~

Khi K=n, kết quả trở lại n(n−1)/2. Khi K=1, không có cặp i,j dương nào vì i+j ít nhất bằng 2.

Điều kiện K=1 không làm cả chương trình mất thời gian 0: vẫn đọc input, tạo thứ tự, khởi tạo và mang các trạng thái bỏ nhánh.

### 6.4. Bảng số lượt, không phải thời gian chạy đã đo

| n | K | Số cặp dương F(n) theo công thức |
|---:|---:|---:|
| 6 | 3 | 9 |
| 2000 | 2000 | 1999000 |
| 5000 | 300 | 1450150 |
| 200000 | 50 | 9798775 |

Những số này là phép tính lý thuyết cho vòng duyệt đầy đủ miền cặp dương. Chúng không phải benchmark của một máy cụ thể và chưa gồm khởi tạo mảng, cập nhật bỏ nhánh hay chi phí mỗi phép tính.

Không đổi trực tiếp số lượt thành một lời hứa về số giây: kiểu dữ liệu, cấp phát và môi trường chấm đều ảnh hưởng hằng số.

### 6.5. Kiểm tra tiền đề trước khi dùng cận O(nK)

Cần đủ:

1. Mỗi đỉnh tiêu thụ một đơn vị của chiều số lượng.
2. Hai đầu vào của mỗi lần ghép là hai phần rời.
3. Bảng nguồn được chặn theo kích thước thực trước ghép.
4. Tổng số lượng đích không vượt K.
5. Một lần xử lý cặp dùng O(1), hoặc có chi phí đã được tính riêng.
6. Không có bước ngoài gộp lặp lại cả vùng lớn với cận cao hơn.

Nếu mỗi đỉnh có chi phí ngân sách tùy ý, bảng có thể dài theo tổng chi phí thay vì số đỉnh. Chứng minh theo F(s) của số đỉnh không tự trở thành chứng minh O(nB) theo ngân sách B.

## 7. Mã tree knapsack có giới hạn vòng lặp rõ ràng

Chương trình minh họa tối ưu tập liên thông đúng K đỉnh chứa gốc r, giá trị mỗi đỉnh có thể âm.

Mục đích là chỉ ra cận được thể hiện ở đâu trong mã:

- Bảng có độ dài theo số đỉnh phần đang ghép, chặn bởi K.
- Con được tính trước cha.
- Nguồn của một lượt không chứa lại con đang ghép.
- Mỗi cặp dương chỉ được thử trong miền i+j<=K.

### 7.1. Định dạng

~~~text
n K r
a[1] a[2] ... a[n]
n-1 dòng cạnh u v
~~~

Giới hạn minh họa:

- 1<=n<=5000.
- 0<=K<=n.
- |a[u]|<=10^9.
- Nhãn 1..n, input là cây vô hướng hợp lệ.
- Phải chọn đúng K đỉnh, liên thông và chứa r.

Đầu ra là giá trị tối ưu, hoặc IMPOSSIBLE nếu K=0. Với hợp đồng này, mọi K từ 1 tới n đều có ít nhất một tập hợp hợp lệ.

### 7.2. C++17

~~~cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, K, root;
    if (!(cin >> n >> K >> root)) {
        return 0;
    }

    vector<long long> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<int>> adj(n + 1);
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

    vector<int> parent(n + 1, 0);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    order.push_back(root);

    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }
            parent[v] = u;
            order.push_back(v);
        }
    }

    const long long NEG =
        numeric_limits<long long>::lowest() / 4;

    vector<int> subtreeSize(n + 1, 0);
    vector<vector<long long>> dp(n + 1);

#ifdef PROFILE_MERGES
    long long positivePairs = 0;
    long long carryChecks = 0;
    long long initializedCells = 0;
#endif

    for (int pos = static_cast<int>(order.size()) - 1;
         pos >= 0; --pos) {
        int u = order[pos];

        vector<long long> cur(2, NEG);
        cur[1] = value[u];
        int processedSize = 1;

#ifdef PROFILE_MERGES
        initializedCells += 2;
#endif

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            int oldLimit = static_cast<int>(cur.size()) - 1;
            int childLimit =
                static_cast<int>(dp[v].size()) - 1;
            int newLimit =
                min(K, processedSize + subtreeSize[v]);

            vector<long long> next(newLimit + 1, NEG);

#ifdef PROFILE_MERGES
            initializedCells += newLimit + 1;
#endif

            for (int i = 1; i <= oldLimit; ++i) {
#ifdef PROFILE_MERGES
                ++carryChecks;
#endif

                // Use zero vertices from child v.
                next[i] = max(next[i], cur[i]);

                int maxTake = min(childLimit, K - i);

                for (int j = 1; j <= maxTake; ++j) {
#ifdef PROFILE_MERGES
                    ++positivePairs;
#endif

                    if (cur[i] == NEG || dp[v][j] == NEG) {
                        continue;
                    }

                    next[i + j] =
                        max(next[i + j], cur[i] + dp[v][j]);
                }
            }

            processedSize += subtreeSize[v];
            cur.swap(next);
        }

        subtreeSize[u] = processedSize;
        dp[u].swap(cur);
    }

    cout << dp[root][K] << '\n';

#ifdef PROFILE_MERGES
    long long predicted =
        1LL * (K - 1) * n - 1LL * K * (K - 1) / 2;

    cerr << "positivePairs=" << positivePairs << '\n';
    cerr << "predicted=" << predicted << '\n';
    cerr << "carryChecks=" << carryChecks << '\n';
    cerr << "initializedCells=" << initializedCells << '\n';
#endif

    return 0;
}
~~~

### 7.3. Vì sao nguồn có đúng kích thước a,b?

processedSize bắt đầu bằng 1 cho u. Nó chỉ tăng sau khi ghép xong một con, nên mô tả số đỉnh vật lý của phần cũ.

cur dài đến min(K,processedSize), còn dp[v] dài đến min(K,subtreeSize[v]).

Do maxTake=min(childLimit,K−i), cặp được duyệt thỏa đúng miền g(a,b).

next dài đến min(K,a+b), và mọi i cũ đều không vượt độ dài mới. Không dùng subtreeSize[u] cuối cùng làm cận nguồn khi chưa xử lý hết con.

### 7.4. Không tái sử dụng một con trong cùng lượt

Mọi nguồn đọc từ cur và dp[v]. Mọi đích ghi vào next.

Sau khi hoàn tất con, cur.swap(next) đổi quyền sở hữu hai bộ đệm. next lúc đó giữ bảng cũ và sẽ bị hủy khi ra khỏi lượt con.

Với vector dùng allocator mặc định như mã, member swap không di chuyển từng phần tử và có chi phí hằng số; xem [cppreference — vector::swap](https://en.cppreference.com/cpp/container/vector/swap).

Chi phí tạo và khởi tạo next vẫn phải tính, không bị swap xóa đi.

### 7.5. Đọc bộ đếm đúng ý nghĩa

Nếu bật macro PROFILE_MERGES khi biên dịch:

- positivePairs đếm mọi cặp i,j dương đã vào vòng trong, trước kiểm tra khả thi.
- carryChecks đếm số trạng thái nguồn thử bỏ nhánh.
- initializedCells đếm số ô được tạo và khởi tạo ở các bảng cur/next trong đoạn mã.
- predicted là F(n) theo công thức phần 6.

Dữ liệu đo được đưa vào cerr. cout chỉ có đáp án bài toán.

Với mã này, số cặp theo miền vòng lặp phải bằng predicted. Nếu chuyển lệnh đếm xuống sau kiểm tra hoặc chỉ đếm lần max thay đổi, không còn đang đo cùng đại lượng với chứng minh.

Các bộ đếm dùng để đối chiếu cài đặt và lý thuyết. Không bắt buộc giữ chúng trong bản nộp.

### 7.6. Ví dụ nhỏ

~~~text
7 4 1
3 -4 5 10 2 4 -6
1 2
1 3
2 4
2 5
3 6
3 7
~~~

Đáp án dự kiến:

~~~text
14
~~~

Một tập đạt được là {1,2,3,4}, tổng 3−4+5+10=14.

Với n=7, K=4:

~~~text
F(7) = 3*7 - 4*3/2 = 15
~~~

Đây là giá trị suy ra từ công thức cho bộ đếm, không phải tuyên bố mã đã được chạy.

### 7.7. Trọng số âm và số lượng chính xác

cur[1]=value[u], mọi ô khác ban đầu NEG. Không thay giá trị âm bằng 0.

NEG biểu thị bất khả thi, khác một phương án hợp lệ có giá trị âm. Mã kiểm tra trước khi cộng nguồn.

Với n<=5000 và |a[u]|<=10^9, tổng có độ lớn không quá 5*10^12, nằm trong long long và cách xa NEG.

Nếu khởi tạo tất cả bằng 0, chương trình có thể dùng một số lượng không tồn tại hoặc bỏ đỉnh âm bắt buộc. Phân tích thời gian không sửa được lỗi mô hình này.

## 8. Tính cả khởi tạo, mang trạng thái cũ và bộ nhớ

Số cặp dương là O(nK), nhưng mỗi lượt còn:

- Khởi tạo next không quá K+1 ô.
- Mang lựa chọn bỏ nhánh cho không quá K trạng thái.
- Quản lý bộ đệm và cập nhật kích thước.

Có n−1 lần ghép, nên những phần này cũng O(nK). Đọc input và tạo thứ tự O(n).

~~~text
Thời gian toàn mã: O(nK)
Bộ nhớ theo cận trên: O(nK)
~~~

### 8.1. K=1 vẫn có công việc

K=1 cho positivePairs=0. Nhưng mỗi đỉnh vẫn có bảng, mỗi con vẫn được xét, input vẫn phải đọc.

Thời gian O(n), phù hợp O(nK), không phải O(0). Không dùng một bộ đếm đơn lẻ làm toàn bộ phân tích.

### 8.2. Giữ mọi bảng có thể bậc hai

Số ô dương được giữ sau khi hoàn tất là:

~~~text
tổng min(K,subtreeSize[u])
~~~

Với cây đường, K=n:

~~~text
n+(n-1)+...+1 = O(n²)
~~~

Thời gian O(n²) không bảo đảm bộ nhớ tuyến tính.

Với n=5000, cây đường lưu mọi số lượng có 12502500 ô dương. Chỉ dữ liệu long long đã khoảng 100 triệu byte, chưa tính ô 0, vector, danh sách kề và bộ đệm tạm.

Mảng ngoài có n vector không có nghĩa tổng dữ liệu chỉ có n ô.

### 8.3. Giải phóng con phải xét nhu cầu sử dụng

Nếu chỉ cần đáp án gốc, sau khi cha đã ghép dp[v] và không còn ai cần bảng con, có thể giải phóng dữ liệu.

Nếu cần truy vết hoặc đáp án tại nhiều u, phải lưu thông tin cần thiết trước hoặc thiết kế tái dựng. Xóa bảng rồi tiếp tục đọc nó là lỗi quyền sở hữu.

Giải phóng bộ nhớ không tự giảm số cặp đã tính. Nó tác động bộ nhớ cực đại và chi phí quản lý dữ liệu.

### 8.4. clear và capacity khác nhau

Với vector, size bằng 0 không nhất thiết trả hết vùng nhớ đã cấp phát. Khi đo bộ nhớ, xem cả capacity và các bộ đệm đang giữ.

Ép cấp phát rồi thu nhỏ sau mọi bước cũng có chi phí. Chọn chính sách tái sử dụng theo dữ liệu thật, không giả định mọi lệnh xóa đều miễn phí hoặc giải phóng ngay toàn bộ dung lượng.

## 9. Gộp tuyến tính vẫn có thể bậc hai

Giả sử mỗi cây con lưu dãy đã sắp, mỗi lần merge quét hết hai dãy, mất O(a+b).

Trên cây đường, mỗi cha ghép một singleton với một dãy lớn:

~~~text
2+3+...+n = O(n²)
~~~

Đổi tên hai bên thành nhỏ và lớn không thay đổi việc đọc hết cả hai.

### 9.1. Swap không cứu một phép gộp vẫn quét phần lớn

Nếu sau swap vẫn:

~~~text
quét toàn bộ A
quét toàn bộ B
ghi toàn bộ kết quả vào vector mới
~~~

thì phần lớn tiếp tục bị sao chép ở nhiều tổ tiên.

Muốn có lợi ích small-to-large, phải giữ được phần đích mà không quét hoặc sao chép toàn bộ nó trong mỗi lần nhận một nguồn nhỏ.

Map hoặc set có thể giữ cấu trúc lớn và chỉ chèn bản ghi nguồn. Dãy đã sắp phải trộn lại toàn bộ có hành vi khác.

### 9.2. Append và duy trì sắp xếp là hai yêu cầu khác

Nếu chỉ cần danh sách không thứ tự, append có thể phù hợp với một phân tích di chuyển.

Nếu cần dãy luôn được sắp, append không giữ bất biến đó. Sort lại toàn dãy sau mọi lượt còn có thể tốn hơn merge tuyến tính.

Mọi tối ưu phải giữ thông tin mà các bước sau cần, không chỉ làm một vòng lặp ngắn đi.

## 10. Small-to-large cho bộ đếm màu

Một dạng tổng hợp là lưu số lần xuất hiện của từng màu trong cây con.

Nếu luôn chép map lớn của con vào map mới tại cha, cây đường nhiều màu có thể dẫn tới O(n² log n).

Small-to-large giữ một container làm đích và chỉ duyệt nguồn nhỏ. Ý tưởng cho map/set được giới thiệu trong [Swiss Olympiad in Informatics — Smaller to Larger](https://soi.ch/wiki/smaller-to-larger/).

Để có chứng minh rõ cả khi nhiều đỉnh trùng màu, phiên bản dưới chọn nhỏ theo **số đỉnh gốc được container đại diện**, tách khỏi số khóa map.

### 10.1. Hai kích thước của một bag

~~~text
mass = số đỉnh gốc bag đại diện
freq = map màu -> tần suất
freq.size() <= mass
~~~

Hai bag trước hợp đại diện hai tập đỉnh rời. Sau hợp, mass bằng tổng hai mass dù trùng màu.

Nếu nguồn có mass=a, đích có mass=b, a<=b, mọi đỉnh nguồn sau hợp nằm trong một phần mass=a+b>=2a.

Số khóa có thể không tăng gấp đôi, nhưng số đỉnh đại diện chắc chắn tăng theo điều kiện này.

### 10.2. Không suy sai về khóa trùng

Hai bag đều chỉ có một khóa đỏ. Hợp lại vẫn chỉ có một khóa đỏ, dù số đỉnh đỏ có thể rất lớn.

Không nói số khóa sau hợp luôn gấp đôi số khóa nguồn khi có trùng. Cần một đại lượng thực sự tăng hoặc một chứng minh xử lý việc khóa bị hợp nhất.

Ở đây, mass của tập đỉnh đại diện là đại lượng dùng cho cận.

### 10.3. Hàm C++17 minh họa

Giả sử đã có adj, parent và order cha trước con. Hàm trả số màu phân biệt trong mỗi cây con, đồng thời dùng map tần suất để minh họa khóa trùng.

~~~cpp
#include <algorithm>
#include <map>
#include <vector>

using namespace std;

struct ColorBag {
    map<int, int> frequency;
    int representedVertices = 0;
};

vector<int> distinctColorCounts(
    const vector<vector<int>>& adj,
    const vector<int>& parent,
    const vector<int>& order,
    const vector<int>& color) {

    int n = static_cast<int>(adj.size()) - 1;
    vector<ColorBag> bag(n + 1);
    vector<int> answer(n + 1, 0);

    for (int pos = static_cast<int>(order.size()) - 1;
         pos >= 0; --pos) {
        int u = order[pos];

        bag[u].frequency[color[u]] = 1;
        bag[u].representedVertices = 1;

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            if (bag[u].representedVertices <
                bag[v].representedVertices) {

                bag[u].frequency.swap(bag[v].frequency);
                swap(bag[u].representedVertices,
                     bag[v].representedVertices);
            }

            for (const auto& entry : bag[v].frequency) {
                bag[u].frequency[entry.first] += entry.second;
            }

            bag[u].representedVertices +=
                bag[v].representedVertices;

            bag[v].frequency.clear();
            bag[v].representedVertices = 0;
        }

        answer[u] =
            static_cast<int>(bag[u].frequency.size());
    }

    return answer;
}
~~~

Bag con có thể được lấy làm nơi chứa kết quả cha. answer[v] đã được lưu trước khi dữ liệu của v chuyển đi.

Sau khi cha ghép v, bag[v] rỗng, không còn là một ảnh chụp độc lập của T_v.

### 10.4. Đổi cả container lẫn đại lượng phân tích

Khi swap map, mã đồng thời swap representedVertices. Nếu chỉ đổi map, lần sau quyết định nguồn/đích dựa trên khối lượng của một bag khác.

Nhãn biến u không có nghĩa dữ liệu của map[u] giữ nguyên sau swap. Ý nghĩa kết quả của u được xác lập khi ghép xong mọi phần.

Với allocator mặc định như mã, member map::swap có chi phí hằng số, không đổi từng khóa; xem [cppreference — map::swap](https://en.cppreference.com/cpp/container/map/swap).

### 10.5. Chứng minh số bản ghi nguồn được duyệt

Xem mỗi khóa đang sống có một đỉnh đại diện cùng màu trong bag. Ban đầu mỗi singleton có một đại diện.

Khi duyệt khóa nguồn:

- Nếu màu chưa có ở đích, đại diện đó chuyển sang bag hợp.
- Nếu màu đã có, đại diện nguồn kết thúc; đại diện đích tiếp tục giữ tổng tần suất.

Không tạo thêm đại diện mới ngoài n đại diện ban đầu.

Mỗi lần chuyển còn sống, bag chứa đại diện có mass ít nhất gấp đôi trước đó vì nguồn có mass không lớn hơn đích.

Mass không vượt n. Một đại diện có O(log n) lần chuyển còn sống, cộng tối đa một lần kết thúc khi trùng khóa.

Vậy tổng số bản ghi nguồn được duyệt là O(n log n), kể cả nhiều màu trùng.

### 10.6. Tính thêm chi phí map và xóa nguồn

Mỗi thao tác tìm/thêm vào map có cận O(log n):

~~~text
O(n log n) lượt bản ghi * O(log n) mỗi lượt
= O(n log² n)
~~~

Khởi tạo singleton thêm O(n) thao tác map.

Clear nguồn duyệt các nút đang bị hủy; số nút đó đã nằm trong số bản ghi nguồn đã duyệt nên không tạo cận cao hơn.

Những nhóm đỉnh đang được sở hữu độc lập là rời nhau, mỗi map không có nhiều khóa hơn số đỉnh nó đại diện. Phiên bản tiêu thụ nguồn có O(n) nút map đang sống, kể cả sao chép ngắn hạn trong một lần hợp.

Đó không phải bộ nhớ của phiên bản giữ mọi map cây con làm bản sao độc lập; phiên bản kia có thể tốn hơn nhiều.

### 10.7. Cách chọn theo số khóa

Một cách phổ biến khác chọn map ít khóa hơn làm nguồn. Nó thường giảm công việc tại lượt hiện tại và có các phân tích small-to-large riêng cho khóa bị hợp nhất.

Phiên bản ở đây chọn theo mass để chứng minh gấp đôi trực tiếp. Không đổi tiêu chí chọn rồi giữ nguyên một đẳng thức về mass mà không kiểm tra.

Nếu thay map bằng unordered_map, cần ghi rõ cận trung bình hoặc kỳ vọng phụ thuộc giả định băm. Không coi mọi thao tác băm là O(1) tệ nhất với mọi input.

### 10.8. Không phải Union-Find thông thường

Tên DSU on tree đôi khi được dùng cho nhóm kỹ thuật gộp này. Hàm trên không dùng find/unite để trả lời thành phần liên thông.

Chi phí đến từ di chuyển bản ghi màu. Tên kỹ thuật không thay cho việc đếm thao tác trong container.

Bài đếm màu cây con cũng có thể có hướng Euler và truy vấn offline. Small-to-large ở đây là ví dụ cho phân tích gộp, không phải cách duy nhất của mọi bài.

## 11. Rerooting: số cạnh ít nhưng quét anh em có thể bậc hai

Một bài rerooting thường cần gửi từ u sang mỗi láng giềng v thông tin của mọi hướng khác, tức tất cả trừ v.

Nếu u có d hướng và mỗi v lại quét d−1 hướng còn lại:

~~~text
chi phí tại u = O(d²)
toàn cây = O(tổng deg(u)²)
~~~

Tổng bậc bằng 2(n−1), nhưng tổng bình phương bậc không bị chặn tuyến tính. Cây sao có một đỉnh bậc n−1, nên riêng đỉnh đó đã gây O(n²).

### 11.1. Trừ đóng góp nếu phép ghép cho phép

Với tổng các đóng góp A[0..d−1]:

~~~text
total = tổng A[i]
withoutI = total - A[i]
~~~

Tạo total O(d), trả từng withoutI O(1), tổng O(d).

Trong DP khoảng cách, phải trừ đóng góp đo từ cùng một đỉnh. Không trừ giá trị ở điểm đo con khỏi tổng ở điểm đo cha rồi coi đó là đúng chỉ vì thời gian tuyến tính.

Tối ưu phải giữ đúng nội dung của phép gộp, không chỉ giảm số vòng lặp.

### 11.2. Prefix/suffix cho phép ghép kết hợp

Nếu merge kết hợp và có phần tử đơn vị e:

~~~text
pref[0] = e
pref[i+1] = merge(pref[i], A[i])

suff[d] = e
suff[i] = merge(A[i], suff[i+1])

withoutI = merge(pref[i], suff[i+1])
~~~

Chuẩn bị O(d) lần merge rồi dùng O(1) lần merge cho mỗi hướng.

Nếu merge hằng số, tổng là:

~~~text
O(tổng deg(u)) = O(n)
~~~

Nếu trạng thái là vector dài K và một merge còn tốn theo K, phải tính thêm chi phí đó. Prefix/suffix giảm số lần ghép, không làm mỗi lần ghép tự thành hằng số.

### 11.3. Với max, giữ hai nguồn tốt nhất

Để lấy max mọi nhánh trừ i, giữ hai ứng viên lớn nhất từ hai nguồn khác nhau.

Nếu i không tạo max thứ nhất, dùng max thứ nhất. Nếu i tạo max thứ nhất, dùng nguồn thứ hai.

Hai giá trị có thể bằng nhau. Ví dụ 7,7,4: bỏ nhánh đầu vẫn cần max 7 từ nhánh thứ hai, không phải 4.

Nếu cần loại nhiều nhánh hoặc đếm số nguồn đạt max, hai ứng viên có thể chưa đủ. Chọn thông tin theo đúng phép loại cần thực hiện.

### 11.4. Tích theo môđun không tự có phép chia

Không dùng total/A[i] theo môđun nếu chưa có nghịch đảo hợp lệ. A[i] có thể bằng 0 hoặc có ước chung với môđun.

Prefix/suffix tích trả phần còn lại không cần chia, vẫn O(d) phép nhân. Đơn vị của tích là 1.

Thay vòng lặp bằng một phép toán không được định nghĩa không tạo ra lời giải đúng.

## 12. Chi phí ẩn ngoài vòng gộp

Số phép chuyển có thể đúng cận nhưng toàn chương trình vẫn chậm do những bước khác.

### 12.1. Gán lại mảng toàn cây ở mỗi đỉnh

Nếu mỗi u chỉ chạm vài vị trí nhưng vẫn fill một mảng n ô, riêng bước này đã O(n²).

Các lựa chọn gồm:

- Mảng cục bộ theo kích thước thật.
- Danh sách vị trí đã chạm để chỉ đặt lại chúng.
- Dấu thời gian, nếu phù hợp.
- Cấu trúc thưa có chi phí đã được tính.

Dùng dấu thời gian không có nghĩa được đọc giá trị cũ mà không khởi tạo ở lần chạm đầu của lượt mới.

### 12.2. Sort lại ở mọi tổ tiên

Trên cây đường, sort dãy cây con kích thước s tại mỗi đỉnh có tổng:

~~~text
tổng O(s log s), s=1..n
~~~

Cận có thể O(n² log n), không phải một lần O(n log n).

Nếu dữ liệu con đã sắp, merge tuyến tính có thể bỏ phần sort lại nhưng vẫn phải phân tích tổng a+b. Dữ liệu đã sắp không làm việc sao chép phần lớn biến mất.

### 12.3. Truyền container bằng giá trị

Một hàm chỉ đọc nhưng nhận vector bằng giá trị có thể tạo bản sao không cần thiết khi gọi bằng dữ liệu đang tồn tại.

Một vòng lặp lấy từng vector con bằng giá trị cũng có thể sao từng bảng. Xem cả kiểu tham số và cách viết vòng lặp, không chỉ phần relax.

Có lúc cần bản sao để giữ một ảnh dữ liệu độc lập. Khi đó phải tính chi phí và giữ nó vì tính đúng, thay vì xóa mọi bản sao theo một quy tắc máy móc.

### 12.4. Hỏi một thống kê nhưng quét lại mọi khóa

Sau khi gộp map, nếu lại quét mọi khóa để tính số màu phân biệt, có thể tạo tổng chi phí theo kích thước map qua mọi cây con.

Số khóa hiện tại đã có từ size(). Với thống kê khác, xem có thể duy trì khi chèn hoặc hợp tần suất không.

Không vừa chứng minh mỗi bản ghi chỉ được chuyển ít lần rồi để một bước khác đọc toàn bộ nó ở mọi tổ tiên.

### 12.5. Copy phần đích trước mỗi lần nhận nguồn nhỏ

Small-to-large tính các lượt duyệt nguồn. Nếu hàm tiện ích sao chép toàn bộ đích trước khi chèn nguồn, bước đó nằm ngoài chứng minh.

Một thao tác swap rẻ không giúp nếu phía trước đã copy cấu trúc lớn. Theo dõi quyền sở hữu từ nơi gọi hàm đến nơi trả kết quả.

### 12.6. Đệ quy sâu

Stack overflow không làm cận thời gian trở thành sai, nhưng lời giải vẫn không hoàn thành.

Cây đường có thể gây n lời gọi lồng nhau. Tạo parent/order không đệ quy rồi tính ngược là một cách phù hợp cho nhiều DP con trước cha.

Không gian ngăn xếp cũng thuộc yêu cầu bộ nhớ, không chỉ các vector cấp phát rõ trong mã.

## 13. Ba câu hỏi để chọn chứng minh

### Câu hỏi 1: thử mọi cặp hay chỉ di chuyển nguồn?

Nếu mỗi trạng thái A ghép với mọi trạng thái B, dùng phân tích dạng tích, đếm cặp hoặc hàm thế.

Nếu chỉ duyệt nguồn để cập nhật đích giữ nguyên, có thể dùng small-to-large.

Không gắn cận O(log n) lần di chuyển cho phép chập: một trạng thái có thể tham gia nhiều cặp ngay trong một lượt.

### Câu hỏi 2: kích thước sau hợp có cộng được không?

Số đỉnh của hai phần rời cộng được. Số khóa map có thể không cộng do trùng. Chiều ngân sách có thể dài hơn số đỉnh rất nhiều.

Chọn đại lượng đúng với vòng lặp và phép hợp. Không gọi mọi đại lượng là size rồi đổi nghĩa giữa chừng.

### Câu hỏi 3: nguồn có bị tiêu thụ không?

Đếm cặp lần gặp đầu tiên giả định các phần chỉ hợp, không bị sao chép thành những nhánh tính độc lập rồi tách lại.

Chứng minh chuyển nhỏ sang lớn giả định bản ghi đi vào một cấu trúc hợp, hoặc kết thúc khi bị gộp khóa.

Nếu code giữ thêm bản sao để dùng lại nhiều nơi, phải phân tích các bản sao đó. Quyền sở hữu trong mã là một phần của tiền đề khấu hao.

## 14. Thứ tự con ảnh hưởng gì?

Với DP ghép đúng, giá trị tối ưu cuối thường không phụ thuộc thứ tự con. Thứ tự vẫn có thể đổi:

- Độ dài bộ đệm tạm ở từng bước.
- Nguồn và đích được chọn trong container merging.
- Số lần cấp phát hoặc bộ nhớ cực đại.
- Một phương án cụ thể được giữ khi hòa.

### 14.1. Với mô hình ab và g(a,b), tổng đã cố định

Trong lịch hợp từ singleton, tổng ab luôn C(n,2).

Với giới hạn i+j<=K đã dẫn, tổng g(a,b) luôn F(n).

Đổi thứ tự con không làm giảm tổng số cặp dương của chính miền vòng đó. Nó có thể đổi các chi phí khác, nhưng không được lấy làm lý do cho một cận mới mà thiếu phân tích.

### 14.2. Hướng chuyển container là thay đổi thực sự

Chép map lớn vào map mới ở cha khác với chuyển quyền sở hữu map lớn sang cha rồi chỉ nhận nguồn nhỏ.

Sự khác nhau nằm ở những bản ghi nào bị đọc lại, không chỉ vị trí con nào xuất hiện trước trong danh sách kề.

### 14.3. Phép ghép có thứ tự cần giữ thứ tự

Nếu trạng thái tổng hợp chuỗi hoặc biến đổi không giao hoán, thứ tự có thể là một phần dữ liệu.

Kết hợp cho phép đặt ngoặc lại, không cho phép hoán vị tùy ý. Prefix/suffix phải nối phần trái với phần phải theo đúng chiều.

Với cây không có thứ tự, cần chứng minh kết quả không phụ thuộc cách liệt kê nhánh, hoặc định nghĩa một phép tổng hợp phản ánh đúng yêu cầu.

## 15. Đo công việc để kiểm tra cận

Một quy trình cho người học:

1. Xác định thao tác cơ bản trong chứng minh.
2. Đặt bộ đếm ở đúng vòng lặp.
3. Tạo các họ input tăng kích thước.
4. So số lượt với công thức hoặc cận.
5. Đo riêng khởi tạo, sao chép và cấp phát chưa nằm trong bộ đếm.

Bài học trình bày cách kiểm tra, không khẳng định đã chạy những thí nghiệm đó.

### 15.1. Đếm trước hay sau kiểm tra?

Trong tree knapsack, pairChecks tăng khi thử một cặp i,j, trước kiểm tra khả thi.

Nếu chỉ tăng khi candidate cải thiện đích, input nhiều giá trị hòa có thể cho bộ đếm nhỏ trong khi các vòng vẫn quét đủ miền.

Trong map merging, movedEntries tăng mỗi lần đọc một bản ghi nguồn. Nếu còn copy đích, đếm copiedDestinationEntries riêng.

Giữ tên bộ đếm gắn với sự kiện cụ thể để không so hai đại lượng khác nhau.

### 15.2. Tăng n lên gấp đôi

Với cùng dạng input:

| Cận theo n | Dấu hiệu ở số thao tác khi n gấp đôi |
|---|---|
| O(n) | Cỡ gấp 2 |
| O(n²) | Cỡ gấp 4 |
| O(n log n) | Hơn 2 một chút, tùy n |
| O(nK), K cố định | Cỡ gấp 2 |
| O(nK), K=n | Cỡ gấp 4 |

Đây là dấu hiệu, không phải chứng minh từ vài điểm đo.

Nếu thay cả n và K, ghi rõ quan hệ giữa chúng. Không so một ca K=10 với một ca K=n rồi quy toàn bộ chênh lệch cho n.

### 15.3. Phần đo có thể làm chậm chương trình

Không in một dòng cho từng cặp rồi dùng thời gian đó để đánh giá phép cộng DP. I/O có thể chi phối.

Đếm bằng biến 64 bit rồi xuất vài tổng cuối. Tắt vét cạn và log chi tiết trước khi đo hiệu năng, sau khi chúng đã hoàn thành nhiệm vụ kiểm tra.

Không tắt một kiểm tra cần thiết cho tính đúng chỉ để số giây đẹp hơn trong bản thử.

### 15.4. Cận tốt hơn chưa có nghĩa chắc chắn vừa giới hạn

O(nK) với n=200000 và K=1000 vẫn có thể là hàng trăm triệu lượt và một lượng bộ nhớ rất lớn.

Map O(n log² n) dùng con trỏ và cấp phát có hằng số khác mảng liên tiếp. Một phép nhân ma trận không tương đương một phép cộng số nguyên.

Dùng cận để đánh giá quy mô, rồi xem hằng số và môi trường thật. Không chuyển một số lượt thành lời hứa số giây cố định cho mọi máy.

## 16. Những họ input cần có

### 16.1. Cây đường, màu khác nhau

Mỗi map cây con có số khóa gần kích thước.

Ca này làm lộ copy container lớn qua nhiều tổ tiên và bộ nhớ giữ mọi bảng. Phiên bản chuyển quyền sở hữu lớn có thể chỉ phải nhận thêm singleton ở mỗi cha.

Nó không làm lộ vòng quét anh em bậc hai vì mỗi đỉnh có ít nhánh.

### 16.2. Cây sao

Một đỉnh có n−1 con.

Ca này làm lộ tổng lại mọi anh em cho từng con, cận nguồn trước ghép sai và chi phí xử lý nhiều nguồn nhỏ.

Prefix/suffix hoặc tổng trừ một nhánh phải xử lý gốc trong O(n) nếu trạng thái hằng số.

### 16.3. Cây cân bằng

Nhiều phép hợp hai phần lớn tương đương.

Dùng để thấy các đại diện small-to-large có thể chuyển qua nhiều mức tăng gấp đôi. Phép đếm cặp phải bao phủ cả những phép chập bảng lớn ở nhiều cấp.

### 16.4. Mọi đỉnh cùng màu

Một bag lớn có thể chỉ có một khóa. Ca này kiểm tra tần suất và việc phân biệt mass với số khóa.

Nó có thể rẻ hơn cận trên nhiều, nên không thay cho ca mọi màu khác nhau. Cần cả hai để đánh giá cách gộp và tính đúng khi trùng.

### 16.5. Giá trị âm và nhiều hòa

Trong tree knapsack:

- Giá trị âm làm lộ ô chính xác bị khởi tạo 0.
- Hòa làm số lần max đổi ít dù số cặp thử lớn.
- K=1, K=n và K trung gian chạm các cận khác nhau.

Không chỉ kiểm thử trọng số dương rồi bỏ trạng thái âm để làm mã có vẻ nhanh.

### 16.6. Hai loạt tham số riêng

~~~text
Loạt A: tăng n, giữ K=20
Loạt B: tăng n, đặt K=n
~~~

O(nK) theo loạt A gần tuyến tính theo n, còn theo loạt B là bậc hai.

Đưa K vào mô tả độ phức tạp, không gọi một thuật toán là tuyến tính mà không nói tham số nào đang cố định.

## 17. Ca nhỏ có kết quả tự đối chiếu

Các kết quả sau tính bằng tay, không phải báo cáo chạy mã.

### Ca A: một đỉnh âm

~~~text
1 1 1
-5
~~~

Theo định dạng tree knapsack, đáp án −5. Số cặp dương F(1)=0. Chương trình vẫn phải đọc dữ liệu và tạo trạng thái.

### Ca B: không dùng lá hai lần

~~~text
3 3 1
0 5 -100
1 2
1 3
~~~

Đáp án −95, phải lấy toàn cây.

Số cặp dương:

~~~text
F(3)=2*3-3=3
~~~

Nếu cập nhật tăng dần tại chỗ cho kết quả 10, đã dùng lá 5 nhiều lần; đó là lỗi hợp lệ, không phải tối ưu.

### Ca C: phân bổ giữa hai nhánh

~~~text
7 4 1
3 -4 5 10 2 4 -6
1 2
1 3
2 4
2 5
3 6
3 7
~~~

Đáp án 14; số cặp dương của mã là 15.

Đảo thứ tự con không đổi hai số này, dù chi phí khởi tạo từng bảng trung gian có thể khác.

### Ca D: màu lặp qua nhánh

Cây:

~~~text
1–2, 1–3, 3–4, 3–5
~~~

Màu đỉnh 1..5:

~~~text
2,3,2,2,1
~~~

Số màu phân biệt theo gốc 1:

~~~text
3,1,2,1,1
~~~

Mỗi màu chỉ có một khóa trong bag, nhưng tần suất của màu 2 tại gốc là 3.

Kết quả con phải được lưu trước khi bag của nó chuyển sang cha.

### Ca E: max hai nguồn đồng hạng

Các đóng góp là 7 từ A, 7 từ B, 4 từ C. Bỏ bất kỳ một nhánh nào vẫn có max 7.

Giữ giá trị thứ hai phân biệt là 4 không đủ để loại nguồn đạt 7.

### Ca F: modulo không có phép loại bằng chia

Các hệ số 2,0,3 theo môđun 8:

~~~text
tích toàn bộ = 0
tích bỏ hệ số giữa = 6
~~~

Prefix/suffix trả 6 mà không cần chia cho 0.

## 18. Tính đúng và chi phí là hai lớp kiểm tra

Một tối ưu có thể phá phạm vi trạng thái, quyền sở hữu hoặc cách đếm.

Trên input nhỏ:

1. So đáp án với lời giải tham chiếu.
2. Nếu xuất phương án, kiểm tra tổng và tính hợp lệ.
3. Đối chiếu bộ đếm thao tác với cận.
4. Sau đó dùng input lớn để xem bộ nhớ và thời gian.

Một chương trình chạy nhanh do bỏ sót phần việc cần thiết chưa giải được bài.

### 18.1. Tham chiếu cho tree knapsack

Với n nhỏ, liệt kê mọi tập con, giữ tập đúng K có r, kiểm tra liên thông rồi lấy tổng lớn nhất.

Có thể kiểm tra từng dp[u][t] bằng tập chỉ nằm trong T_u và buộc chứa u.

Cách tham chiếu không dùng lại phép gộp của lời giải nhanh, nên giúp tách lỗi mô hình khỏi lỗi chuyển trạng thái.

### 18.2. Tham chiếu cho màu cây con

Với mỗi u, duyệt T_u, thêm màu vào một set mới rồi đếm khóa.

Cách chậm có thể O(n² log n) trong ca xấu nhưng phù hợp ca nhỏ.

Thử đọc answer con sau khi cha hoàn tất để xác nhận kết quả đã được lưu thành số độc lập, không phụ thuộc container đã đổi chủ sở hữu.

### 18.3. Tham chiếu cho tất cả trừ một

Với d nhỏ, tính từng kết quả bằng vòng bỏ i trực tiếp. So với prefix/suffix hoặc hai nguồn max.

Phép chậm dễ hiểu là công cụ đối chiếu. Vấn đề là dùng nó ở đỉnh bậc rất lớn trong lời giải chính, không phải bản thân công thức chậm không đúng.

Nếu merge có thứ tự, tham chiếu cũng giữ thứ tự các phần còn lại.

## 19. Khoanh vùng TLE hoặc MLE

| Biểu hiện | Nghi vấn |
|---|---|
| Đường chậm hơn nhiều so với sao | Copy bảng hoặc container lớn qua nhiều tổ tiên |
| Sao rất chậm | Mỗi con quét lại mọi anh em |
| Cây cân bằng chậm ở map | Nhiều lần chuyển, chi phí chèn hoặc cấp phát |
| K nhỏ vẫn gần K=n | Vòng lặp hoặc khởi tạo chưa chặn K |
| K=1 vẫn có hai vòng lớn | Cận i+j<=K chưa đặt trong miền lặp |
| Max ít thay đổi nhưng mã chậm | Đếm cập nhật thành công thay số cặp thử |
| Bộ đếm cặp đúng, thời gian cao | Copy, sort, khởi tạo, map hoặc I/O ngoài vòng |
| MLE trên đường | Tổng bảng cây con có thể bậc hai |
| Clear nhưng dung lượng vẫn cao | Capacity hoặc bản sao khác còn sống |
| Swap xong đáp án con đổi sai | Đọc container con như bản độc lập |
| Thêm c vào mọi giá trị không tăng K*c | Sai số lượng chính xác hoặc trạng thái bất khả thi |
| Prefix/suffix sai ở lá | Đơn vị merge không đúng |
| Đảo thứ tự con đổi giá trị tối ưu | Trộn nguồn/đích hoặc vi phạm thứ tự có ý nghĩa |

TLE không luôn cần thuật toán mới: mã có thể không thực hiện cận đã chứng minh. Ngược lại, nếu cận thật đã quá lớn, thay cách đọc input không chữa được phần tăng trưởng chính.

Đặt một giả thuyết về thao tác nào đang lặp, rồi dùng bộ đếm đúng đại lượng và hình cây phù hợp để kiểm tra.

## 20. Bài tự luyện về tổng công việc

### Tình huống 1

Có 8 singleton, hợp hai phần tốn ab. Tổng có đổi khi hợp kiểu đường hoặc cân bằng không? Tính tổng.

### Tình huống 2

Vẫn n=8, K=4. Mỗi lần chỉ thử i,j dương không vượt kích thước hai phần và i+j<=K.

Tính tổng số cặp. Nếu tạo mảng K+1 ô ở mỗi lượt, có được bỏ chi phí này không?

### Tình huống 3

Trên cây đường, mỗi cha merge đầy đủ một singleton với vector đã sắp của con vào vector mới.

Đổi thứ tự hai vector có làm tổng thành O(n log n) không?

### Tình huống 4

Bag A có 100 đỉnh đỏ, bag B có 150 đỉnh đỏ. Mỗi map một khóa.

Sau hợp, số khóa và mass là bao nhiêu? Đại lượng nào tăng theo chứng minh dùng mass?

### Tình huống 5

Gốc có 99999 con. Mỗi con quét 99998 anh em.

Cận số lượt ở gốc là gì? Prefix/suffix cần bao nhiêu lần merge theo bậc d?

## 21. Tự đối chiếu

### Tình huống 1

Tổng không đổi trong mô hình hợp các phần rời:

~~~text
C(8,2)=28
~~~

Mỗi cặp gặp nhau ở đúng một lần hợp. Kết quả này không tính các thao tác khác trong một chương trình.

### Tình huống 2

~~~text
F(8)=3*8-4*3/2=18
~~~

Có 7 lần ghép. Tạo mảng K+1 mỗi lần thêm O(nK), không được bỏ. Toàn thuật toán vẫn O(nK), không chỉ có 18 phép xử lý.

### Tình huống 3

Không. Mỗi lần vẫn đọc toàn phần lớn, tổng cỡ 2+3+...+n=O(n²).

Swap không đổi chi phí a+b.

### Tình huống 4

Map mới một khóa đỏ, tần suất 250, mass=250.

Nếu A là nguồn, mass tăng từ 100 lên 250, ít nhất gấp đôi. Số khóa vẫn là 1, không có tính tăng gấp đôi theo cardinality ở ví dụ này.

### Tình huống 5

~~~text
99999*99998
~~~

cỡ 10 tỷ lượt, O(d²).

Prefix/suffix chuẩn bị O(d) lần merge và dùng O(1) lần cho mỗi con, tổng O(d) nếu một merge hằng số.

Nếu trạng thái là bảng lớn, phải nhân thêm chi phí merge bảng.

## 22. Viết phân tích khớp mã

Một đoạn phân tích cần nêu:

1. Hai phần đang ghép có kích thước gì.
2. Vòng lặp duyệt đúng miền nào.
3. Mỗi cặp hoặc bản ghi tốn bao nhiêu.
4. Vì sao tổng công việc trên cây có cận đó.
5. Khởi tạo, copy, sort và xóa có cận cao hơn không.
6. Bao nhiêu dữ liệu sống cùng lúc.
7. Tiền đề nào làm chứng minh đúng.

Ví dụ cho tree knapsack:

~~~text
Ghép phần cũ a đỉnh với con b đỉnh chỉ thử
i<=a, j<=b và i+j<=K.
Số cặp là g(a,b)=F(a+b)-F(a)-F(b).
Hợp từ n singleton cho tổng F(n)<nK.
Khởi tạo và carry O(K) mỗi cạnh.
Vì vậy thời gian O(nK), bộ nhớ lưu bảng O(nK).
~~~

Ví dụ cho map:

~~~text
Nguồn không lớn hơn đích theo số đỉnh đại diện.
Mỗi đại diện còn sống sau chuyển nằm trong phần mass gấp đôi.
Nếu trùng khóa, đại diện nguồn kết thúc.
Tổng lượt nguồn O(n log n), mỗi cập nhật map O(log n).
Thời gian O(n log² n) với nguồn bị tiêu thụ sau hợp.
~~~

Tên kỹ thuật không đủ để kiểm tra lời giải. Người đọc cần thấy mã thực hiện đúng điều kiện của cận.

## 23. Tài liệu đọc thêm

- [USACO Guide — Combining Subtrees](https://usaco.guide/adv/comb-sub): chi phí gộp bảng DP trên cây.
- [USACO Guide — Small-To-Large Merging](https://usaco.guide/plat/merging): giữ cấu trúc lớn và chuyển nguồn nhỏ.
- [Swiss Olympiad in Informatics — Smaller to Larger](https://soi.ch/wiki/smaller-to-larger/): map tần suất và phân tích chuyển phần tử.
- [CSES — Distinct Colors](https://cses.fi/problemset/task/1139): bài luyện tổng hợp màu cây con.
- [cppreference — vector::swap](https://en.cppreference.com/cpp/container/vector/swap), [map::swap](https://en.cppreference.com/cpp/container/map/swap): đặc tính thao tác đổi container dùng trong mã.

Phân tích phải khớp miền vòng lặp và cách dữ liệu sống trong chương trình. Đếm tổng số cặp, số lần bản ghi chuyển và số lượt quét nhánh giúp xác định phần cần tối ưu trước khi thay đổi cài đặt.
