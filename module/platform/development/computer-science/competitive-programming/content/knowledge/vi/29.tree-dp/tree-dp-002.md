# Gộp kết quả cây con cho đếm và tối ưu

DP trên cây thường xử lý từng cây con trước, rồi gộp thông tin của các con để tạo kết quả tại cha. Phần khó không chỉ là tìm một thứ tự từ dưới lên, mà là xác định các phương án ở những nhánh nào có thể ghép với nhau và dùng phép toán gì khi ghép.

Ba quy tắc xuất hiện nhiều:

- **Cộng giá trị:** các phần đóng góp cùng xuất hiện trong một phương án lớn.
- **Nhân số cách:** mỗi lựa chọn của nhánh này kết hợp được độc lập với mỗi lựa chọn của nhánh kia.
- **Cộng số cách hoặc lấy min,max:** những phương án khác nhau cùng dẫn tới một trạng thái kết quả.

Nếu có giới hạn số đỉnh được chọn, phải lưu thêm số lượng và thử cách phân bổ giữa các cây con. Nếu còn cần đếm số phương án tối ưu, mỗi trạng thái phải giữ cả giá trị tốt nhất lẫn số cách đạt giá trị đó.

Bài học xây dựng đầy đủ bài chọn đúng K đỉnh, tạo thành một tập liên thông chứa gốc, tối đa hóa tổng trọng số và đếm số tập đạt tối ưu. Ví dụ này thể hiện rõ cả gộp kiểu ba lô, trạng thái không thể, các giá trị âm và cách tránh dùng lại cùng cây con trong một bước.

## 1. Điều gì cho phép tách theo cây con?

Root một cây vô hướng tại r. Các cây con trực tiếp của u có tập đỉnh rời nhau. Không có cạnh nối trực tiếp giữa hai nhánh khác nhau, vì cạnh đó cùng đường qua u sẽ tạo chu trình.

Do đó, khi đã mô tả đủ thông tin ở biên với u, những lựa chọn bên trong các nhánh có thể được xử lý độc lập. Nhưng “đủ thông tin ở biên” phụ thuộc điều kiện của bài.

Ví dụ:

| Bài toán | Thông tin ở u có thể cần giữ |
|---|---|
| Tổng giá trị cây con | Một tổng |
| Tập độc lập trọng số lớn nhất | U được chọn hay không |
| Chọn đúng K đỉnh | Số đỉnh đã chọn, cùng các điều kiện kết nối |
| Một đường đi qua cây con | Số nhánh đang mở hoặc trạng thái đầu mút |
| Đếm cấu hình màu | Màu hoặc nhóm màu của u và quan hệ với cha |

Tập đỉnh rời nhau không đủ để lấy một công thức bất kỳ. Trong bài tập độc lập, trạng thái chọn u cấm chọn các con trực tiếp. Trong bài chọn tập liên thông chứa u, nếu lấy một phần từ nhánh v thì phần đó phải nối qua v.

Một trạng thái quá ít thông tin sẽ ghép những phương án không tương thích. Một trạng thái quá nhiều chi tiết có thể làm số lượng tổ hợp quá lớn. Hãy xác định đúng phần ảnh hưởng tới cách cha dùng kết quả của con.

## 2. Cộng giá trị, nhân số cách và cộng các lựa chọn

Giả sử đã xử lý một số con của u, có một cấu hình trái và chuẩn bị gộp cấu hình của con v.

### Một cặp cấu hình tạo một cấu hình lớn

Nếu hai tập đỉnh rời nhau, tổng trọng số khi ghép bằng:

\[
\operatorname{value}_{\text{mới}}
=\operatorname{value}_{\text{trái}}
+\operatorname{value}_{v}.
\]

Nếu phía trái có A cách, nhánh v có B cách, và mọi cặp đều ghép hợp lệ, số cặp là:

\[
A\cdot B.
\]

Đây là phép nhân các lựa chọn độc lập. Không lấy A+B cho một cặp trạng thái bắt buộc cùng xuất hiện.

### Nhiều cặp trạng thái dẫn tới một kết quả

Có thể có nhiều cách chia ngân sách, chẳng hạn i đỉnh ở phần cũ và j đỉnh ở nhánh mới, cùng cho tổng t=i+j.

- Nếu đếm mọi cấu hình, cộng số cách của những trường hợp rời nhau.
- Nếu tối đa hóa giá trị, lấy max của các tổng ứng viên.
- Nếu tối đa hóa và đếm cấu hình tối ưu, giữ số cách của ứng viên tốt nhất và cộng số cách khi bằng giá trị tốt nhất.

Cần chứng minh các trường hợp được cộng là rời nhau hoặc mỗi cấu hình có cách phân loại duy nhất. Nếu một cấu hình có thể được tạo nhiều lần bởi cùng phép gộp, cộng số cách sẽ đếm thừa.

### Phân biệt hai mục tiêu đếm

“Số tập hợp lệ” có thể lớn hơn “số tập đạt tổng lớn nhất”. Một trạng thái lưu một giá trị best và ways chỉ cho các cách đạt **best**, không giữ các cấu hình có giá trị kém hơn.

Đừng so ways tối ưu với một lời giải tham chiếu đếm tất cả rồi coi chênh lệch là lỗi. Trước hết phải thống nhất tập phương án được đếm.

## 3. Bài chọn tập liên thông chứa u: vì sao cần chứa đỉnh biên?

Xét bài chọn một tập đỉnh liên thông trong cây con u, bắt buộc chứa u. Tại một con trực tiếp v của u, có hai lựa chọn:

- Không chọn đỉnh nào trong cây con v.
- Chọn một tập liên thông **chứa v** trong cây con v, rồi nối với u qua cạnh u-v.

Không được chọn một tập chỉ nằm sâu trong nhánh mà bỏ v. Khi đó nó không nối được với u vì đường duy nhất đi qua v.

Nếu một tập liên thông chứa u giao cây con v, giao đó phải chứa v và liên thông. Mọi đường từ u tới các đỉnh được lấy trong nhánh đều phải nằm trong tập, theo tính chất cây và yêu cầu các đỉnh được chọn tạo vùng liên thông.

Điều này cho mô hình vừa đủ: con trả các phương án liên thông chứa chính nó, cha chỉ cần quyết định lấy bao nhiêu đỉnh từ nhánh ấy.

### Cây liên thông cảm sinh

Trong bài, một tập S hợp lệ khi đồ thị gồm các đỉnh S và các cạnh cây nối hai đỉnh trong S là liên thông. Không được mượn một đỉnh không chọn làm điểm trung chuyển.

Ví dụ đường 1-2-3. Tập {1,3} không liên thông theo định nghĩa này vì thiếu 2. Không gọi đó là hợp lệ chỉ vì trong cây gốc có đường nối 1 và 3.

## 4. Trạng thái theo đúng số đỉnh

Định nghĩa:

\[
\operatorname{best}[u][t]
=\text{tổng lớn nhất của một tập liên thông gồm đúng t đỉnh,}
\]

nằm trong cây con u và chứa u. Đồng thời:

\[
\operatorname{ways}[u][t]
=\text{số tập đạt đúng giá trị best[u][t], lấy modulo MOD.}
\]

Với t>=1. Trạng thái t=0 không hợp lệ theo yêu cầu chứa u. Khi gộp nhánh con, lựa chọn “không lấy gì từ nhánh” được xử lý riêng bằng đóng góp 0 và đúng một cách bỏ qua.

Không đặt best[u][0]=0 như một tập hợp lệ chứa u rồi để mọi công thức dùng nó không kiểm soát. Điều đó có thể tạo tập lấy từ con nhưng bỏ u, trái hợp đồng trạng thái.

### Khởi tạo trước khi gộp con

Khi mới chỉ có u:

\[
\operatorname{bestCur}[1]=a[u],
\qquad \operatorname{waysCur}[1]=1.
\]

Các kích thước khác là không thể. Dùng NEG_INF cho giá trị tối ưu không tồn tại và 0 cho số cách ở những ô ấy.

Một đỉnh trọng số âm vẫn tạo một tập hợp lệ trọng số âm. Không khởi tạo mọi best bằng 0, vì 0 có thể lớn hơn mọi phương án thật và tạo ra một đáp án không có tập đỉnh tương ứng.

### Chính xác t khác tối đa t

Best[u][t] chỉ chứa những tập có đúng t đỉnh. Nếu đề hỏi tối đa K, cần bước chọn kết quả phù hợp sau đó; không thay nghĩa từng ô mà giữ công thức đếm theo đúng kích thước như cũ.

Nếu K nhỏ hơn n, có thể chỉ lưu tới min(K,size[u]) vì không phương án cuối dùng đúng K nào cần hơn K đỉnh trong một nhánh.

## 5. Gộp một cây con bằng hai lớp bảng

Giả sử đã gộp một số con vào bảng cur, chuẩn bị thêm con v. Tạo bảng next rỗng về mặt khả thi, khởi tạo mọi best bằng NEG_INF và ways bằng 0.

Với mỗi kích thước i khả thi của cur:

### Bỏ qua cây con v

Chuyển sang next[i] với:

```text
candidateValue = curBest[i]
candidateWays = curWays[i]
```

Đúng một cách không chọn gì ở nhánh v. Đây không phải số cách chọn các cấu hình bên trong v rồi “không dùng chúng”; tập cuối không chứa đỉnh của nhánh nên chỉ có một lựa chọn rỗng.

### Lấy j>=1 đỉnh từ cây con v

Với trạng thái best[v][j] khả thi và i+j<=K:

\[
\operatorname{candidateValue}
=\operatorname{curBest}[i]+\operatorname{best}[v][j],
\]

\[
\operatorname{candidateWays}
=\operatorname{curWays}[i]\cdot\operatorname{ways}[v][j]
\pmod{MOD}.
\]

Hai tập con rời nhau, cùng nối qua cạnh u-v, nên ghép thành một tập liên thông chứa u. Số đỉnh là tổng i+j và trọng số không tính trùng u: u đã có trong cur, còn trạng thái của v chỉ thuộc nhánh v.

### Quy tắc cập nhật một ô tối ưu

Với giá trị ứng viên score và số cách count:

```text
nếu score > nextBest[t]:
    nextBest[t] = score
    nextWays[t] = count
ngược lại nếu score == nextBest[t]:
    nextWays[t] += count, lấy modulo
```

Ứng viên kém hơn bị bỏ. Không cộng count của mọi ứng viên vào nextWays nếu chúng không đạt cùng giá trị tốt nhất.

Sau khi xét hết i,j, thay cur bằng next và chuyển sang con tiếp theo. Khi gộp xong mọi con, cur chính là bảng best[u],ways[u].

### Vì sao cần bảng mới?

Trong một bước gộp, các trạng thái nguồn phải thuộc kết quả **trước khi** thêm con v. Nếu cập nhật vào cùng bảng rồi dùng một ô vừa cải thiện làm nguồn, có thể sử dụng v nhiều lần trong cùng một bước.

Với ba lô một chiều có những quy tắc duyệt ngược riêng, nhưng ở phép gộp nhiều trạng thái của một cây con, hai bảng cur,next làm hợp đồng rõ ràng và tránh phụ thuộc vào thứ tự chỉ số khó kiểm tra.
## 6. Bài toán hoàn chỉnh

Cho một cây vô hướng n đỉnh, gốc là đỉnh 1. Đỉnh u có trọng số nguyên a[u], có thể âm. Chọn đúng K đỉnh sao cho:

- Có đỉnh 1 trong tập chọn.
- Các đỉnh chọn tạo thành một đồ thị con liên thông.

Hãy tìm tổng trọng số lớn nhất và số **tập đỉnh** đạt tổng đó, lấy modulo 1000000007. Hai phương án khác nhau khi tập số hiệu đỉnh được chọn khác nhau; thứ tự liệt kê một tập không tạo phương án mới.

Nếu không tồn tại tập hợp lệ có đúng K đỉnh, in IMPOSSIBLE. Không được chọn ít đỉnh hơn chỉ vì những trọng số còn lại âm.

Ràng buộc:

\[
1\le n\le2000,\qquad 1\le K\le100,\qquad
|a[u]|\le10^9.
\]

K có thể lớn hơn n. Đề bảo đảm cây đơn, liên thông, có đúng n-1 cạnh. Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

### Dữ liệu vào

Dòng đầu chứa n,K. Dòng thứ hai chứa n trọng số. Mỗi dòng trong n-1 dòng tiếp theo chứa một cạnh vô hướng u,v.

### Dữ liệu ra

Nếu không có tập hợp lệ, in một dòng:

```text
IMPOSSIBLE
```

Nếu có, in một dòng gồm tổng lớn nhất và số tập đạt tổng đó theo modulo yêu cầu. Một tổng âm hoặc số cách bằng 0 theo modulo vẫn có thể là kết quả hợp lệ.

### Ví dụ

Dữ liệu vào:

```text
5 3
5 2 2 3 3
1 2
1 3
2 4
3 5
```

Kết quả:

```text
10 2
```

Có ba tập hợp lệ gồm 3 đỉnh chứa gốc:

| Tập | Tổng |
|---|---:|
| {1,2,3} | 9 |
| {1,2,4} | 10 |
| {1,3,5} | 10 |

Hai tập tốt nhất khác nhau nhưng cùng đạt 10, nên số cách là 2. Các cách viết lại thứ tự như {4,1,2} không được đếm thêm.

### Theo dõi bước gộp tại gốc

Trạng thái của nhánh 2:

```text
lấy 1 đỉnh: {2}, tổng 2, một cách
lấy 2 đỉnh: {2,4}, tổng 5, một cách
```

Nhánh 3 có dữ liệu tương tự với {3} và {3,5}. Sau khi gộp nhánh 2, phần đang xử lý ở gốc có:

| Số đỉnh | Best | Ways |
|---:|---:|---:|
| 1 | 5 | 1 |
| 2 | 7 | 1 |
| 3 | 10 | 1 |

Khi thêm nhánh 3 để đạt tổng kích thước 3:

- Bỏ nhánh 3: giữ tổng 10 với tập {1,2,4}.
- Lấy 1 đỉnh nhánh 3 và 2 đỉnh phần cũ: tổng 9, không tối ưu.
- Lấy 2 đỉnh nhánh 3 và 1 đỉnh phần cũ: tổng 10 với tập {1,3,5}.

Hai ứng viên giá trị 10 được cộng số cách; ứng viên giá trị 9 không đóng góp vào ways tối ưu.

## 7. Cài đặt C++17 từ dưới lên, không đệ quy sâu

```cpp
#include <algorithm>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;
const int MOD = 1'000'000'007;
const ll NEG_INF = -4'000'000'000'000'000'000LL;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, K;
    cin >> n >> K;
    vector<ll> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<int>> graph(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        graph[u].push_back(v);
        graph[v].push_back(u);
    }

    vector<int> parent(n + 1, -1);
    vector<int> order;
    order.reserve(n);
    parent[1] = 0;
    order.push_back(1);

    for (int index = 0; index < static_cast<int>(order.size()); ++index) {
        int u = order[index];
        for (int v : graph[u]) {
            if (parent[v] != -1) {
                continue;
            }
            parent[v] = u;
            order.push_back(v);
        }
    }

    vector<vector<ll>> best(n + 1);
    vector<vector<int>> ways(n + 1);

    for (int index = n - 1; index >= 0; --index) {
        int u = order[index];

        vector<ll> currentBest(2, NEG_INF);
        vector<int> currentWays(2, 0);
        currentBest[1] = value[u];
        currentWays[1] = 1;
        int currentLimit = 1;

        for (int v : graph[u]) {
            if (parent[v] != u) {
                continue;
            }

            int childLimit = static_cast<int>(best[v].size()) - 1;
            int nextLimit = min(K, currentLimit + childLimit);
            vector<ll> nextBest(nextLimit + 1, NEG_INF);
            vector<int> nextWays(nextLimit + 1, 0);

            auto relax = [&](int size, ll score, int count) {
                if (score > nextBest[size]) {
                    nextBest[size] = score;
                    nextWays[size] = count;
                } else if (score == nextBest[size]) {
                    nextWays[size] += count;
                    if (nextWays[size] >= MOD) {
                        nextWays[size] -= MOD;
                    }
                }
            };

            for (int i = 1; i <= currentLimit; ++i) {
                if (currentBest[i] == NEG_INF) {
                    continue;
                }

                // Khong lay dinh nao trong cay con v.
                relax(i, currentBest[i], currentWays[i]);

                // Lay j >= 1 dinh, bat buoc chua v.
                for (int j = 1; j <= childLimit && i + j <= K; ++j) {
                    if (best[v][j] == NEG_INF) {
                        continue;
                    }
                    ll candidate = currentBest[i] + best[v][j];
                    int candidateWays = static_cast<int>(
                        1LL * currentWays[i] * ways[v][j] % MOD);
                    relax(i + j, candidate, candidateWays);
                }
            }

            currentBest = move(nextBest);
            currentWays = move(nextWays);
            currentLimit = nextLimit;
        }

        best[u] = move(currentBest);
        ways[u] = move(currentWays);
    }

    if (K >= static_cast<int>(best[1].size()) ||
        best[1][K] == NEG_INF) {
        cout << "IMPOSSIBLE\n";
    } else {
        cout << best[1][K] << ' ' << ways[1][K] << '\n';
    }
    return 0;
}
```

### Thứ tự cha trước con đủ để tạo lịch từ dưới lên

Vector order được dựng từ gốc, gán parent ngay khi thêm đỉnh. Mọi cha đứng trước con. Duyệt ngược bảo đảm bảng của mọi con v đã hoàn tất trước khi u bắt đầu gộp.

Không cần đúng một thứ tự DFS cụ thể để làm phép DP này. Cây liên thông nên order có n phần tử; đầu vào không liên thông hoặc có chu trình không thuộc hợp đồng bài.

Các bảng con là kết quả chỉ đọc trong bước gộp của cha. Current và next là dữ liệu của phần các con đã xử lý; không ghi ngược vào best[v] khiến các công thức sau không còn cùng ý nghĩa.

### Giới hạn bảng theo phần đã xử lý

CurrentLimit là kích thước lớn nhất còn lưu, không vượt K. ChildLimit không vượt min(K,size[v]). Sau khi gộp, bảng mới chỉ cần tới min(K,currentLimit+childLimit).

Không phải lúc nào cũng thử đủ K trạng thái ở một lá hoặc một cây con rất nhỏ. Tuy nhiên việc cắt giới hạn chỉ bỏ các kích thước quá lớn không thể cần cho đáp án, không cho phép bỏ trạng thái trọng số âm nhưng đúng số đỉnh.

### Không dùng ways==0 làm dấu không thể

Ways là số cách theo modulo. Một số lượng dương thật có thể chia hết cho MOD, khi đó ways=0 nhưng trạng thái vẫn tồn tại và có một giá trị tối ưu hữu hạn.

Mã kiểm tra currentBest hoặc best[v] có bằng NEG_INF hay không. Khi một ứng viên hữu hạn có candidateWays=0, nó vẫn được dùng để cập nhật giá trị tốt nhất; những phép gộp tiếp theo vẫn phải giữ trạng thái đó.

Kết quả có tổng hợp lệ và ways=0 không đồng nghĩa IMPOSSIBLE. Tách khả thi khỏi phép đếm modulo là yêu cầu của nhiều DP đếm kết hợp tối ưu.

### Không cộng NEG_INF

Chỉ tạo candidate khi cả hai giá trị nguồn khả thi. NEG_INF biểu diễn một trạng thái không tồn tại, không phải một tổng rất nhỏ của một tập thật để đem cộng bình thường.

Trong bài, tối đa K<=100 đỉnh được chọn, mỗi trị tuyệt đối trọng số không quá 10^9. Mọi tổng hợp lệ có trị tuyệt đối không vượt 10^11. Long long chứa được và NEG_INF nằm thấp hơn nhiều so với mọi tổng thật.

Không cộng một sentinel rồi chờ max tự bỏ nó. Đổi ràng buộc hoặc dùng giá trị sentinel gần giới hạn kiểu có thể làm phép cộng không còn an toàn.

### Số cách nhân ở kiểu đủ rộng

Mỗi ways đã nằm trong đoạn 0 tới MOD-1. Tích hai số có thể cỡ 10^18, nên phép nhân phải được thực hiện bằng long long trước khi lấy modulo.

Trong câu lệnh cộng hai số cách đồng hạng, tổng của hai số nhỏ hơn MOD nhỏ hơn 2*MOD và vẫn vừa int 32 bit theo hằng số bài. Mã trừ MOD ngay sau mỗi lần cộng. Nếu đổi modulus hoặc cách cộng dồn, cần kiểm tra lại kiểu trung gian.

## 8. Vì sao phép gộp không bỏ sót hoặc đếm trùng?

Chứng minh theo bất biến sau khi đã xử lý một số con của u:

> CurrentBest[t] là giá trị tốt nhất của các tập liên thông chứa u, nằm trong u cùng các cây con đã xử lý, có đúng t đỉnh; currentWays[t] đếm các tập đạt giá trị ấy.

### Cơ sở chỉ có u

Tập hợp lệ duy nhất là {u}, kích thước 1, trọng số a[u]. Các kích thước khác chưa có phương án. Khởi tạo đúng bất biến, kể cả a[u] âm.

### Mọi tập mới hợp lệ có một cách tách duy nhất

Xét một tập liên thông S chứa u trong vùng sau khi thêm nhánh v. Giao của S với cây con v hoặc rỗng, hoặc là một tập liên thông chứa v.

Phần còn lại nằm trong vùng đã xử lý và vẫn là một tập liên thông chứa u. Nếu có j đỉnh ở nhánh v và i đỉnh ở phần cũ, ta có i+j=|S|. Hai phần được xác định duy nhất bởi S và cây con v.

Vì vậy S xuất hiện ở đúng một trường hợp bỏ nhánh hoặc một cặp kích thước i,j cùng các tập cụ thể. Không có một thứ tự chọn lại các đỉnh tạo thêm lần đếm.

### Mọi cặp được chuyển đều tạo một tập hợp lệ

Phần cũ chứa u và liên thông. Nếu lấy nhánh, phần con chứa v và liên thông. Cạnh u-v nối hai tập rời nhau, tạo đúng một tập liên thông chứa u.

Tổng kích thước và trọng số là phép cộng. Chọn một tập cũ và một tập con là hai lựa chọn độc lập, nên nhân số cách. Bỏ nhánh tạo đúng một lựa chọn rỗng, không nhân với các cấu hình không được chọn bên trong nó.

### Chỉ cần giữ các giá trị tốt nhất của mỗi kích thước

Với i,j cố định, các phần còn lại của bài chỉ nhìn số đỉnh và điều kiện liên thông qua u,v; không phụ thuộc chi tiết của một tập ngoài trọng số được cộng.

Nếu một tập cùng kích thước có giá trị thấp hơn best, thay nó bằng một tập đạt best giữ tính hợp lệ và không thay số đỉnh nhưng tăng tổng. Nó không thể cần cho một phương án tối ưu lớn hơn ở cha.

Do đó bỏ các giá trị kém không làm mất tối ưu. Các cách đạt best đều cần giữ qua ways, vì mỗi cách ghép với mỗi cách tối ưu phía kia tạo một tập lớn khác nhau.

### Quy tắc max và cộng đồng hạng đúng

Một ứng viên tốt hơn thay cả giá trị lẫn số cách vì các ứng viên cũ không còn tối ưu. Một ứng viên bằng giá trị được cộng số cách vì các cách tách tương ứng không trùng. Một ứng viên kém hơn không đóng góp vào số cách tối ưu.

Theo quy nạp trên từng con, current cuối đúng best[u],ways[u]. Theo thứ tự từ dưới lên, mọi bảng con đúng trước khi dùng. Tại gốc, trạng thái K chính là bài yêu cầu tập liên thông chứa 1 có đúng K đỉnh.

## 9. Phân tích chi phí của gộp nhiều cây con

Có n-1 quan hệ cha–con. Mỗi bước gộp thử tối đa K trạng thái phần cũ và K trạng thái con, kèm lựa chọn bỏ nhánh. Một cận trên đơn giản cho phần DP là:

\[
O(nK^2).
\]

Giới hạn theo kích thước thật giúp giảm số vòng thực tế; trên một số hình dạng cây phần lớn bảng hoặc một phía gộp rất nhỏ. Cận trên không nói mọi cạnh thật sự chạy đủ K^2 lần.

Đọc và root cây O(n). Khởi tạo các bảng tạm theo độ dài tối đa K có tổng không vượt O(nK). Với n<=2000,K<=100, cần đối chiếu cận này với giới hạn thời gian của bài thực tế; không áp nguyên phương án khi cả n và K đều tới hàng trăm nghìn.

Mỗi u giữ tối đa K+1 giá trị và số cách. Tổng bộ nhớ các bảng O(nK), đồ thị và thứ tự O(n). Trong một bước chỉ cần hai bảng tạm O(K); chúng không được giữ lại cho mọi cách phân chia i,j.

Bộ nhớ tổng:

\[
O(nK+n).
\]

Dùng move để chuyển bảng tạm vào nơi cần giữ, tránh một bản sao không cần thiết trong phần gán. Điều đó giảm hệ số thao tác, không đổi cận và không thay nghĩa phải đọc nguồn cũ khi tạo next.

Không có lời gọi đệ quy theo chiều cao cây, nên cây chuỗi sâu n vẫn được xử lý bằng các vector và vòng lặp. Chi phí lớn cần tập trung phân tích là số cặp trạng thái, không chỉ số đỉnh của cây.
## 10. Chỉ đếm mọi tập hợp lệ

Nếu bỏ mục tiêu trọng số và chỉ hỏi số tập liên thông chứa u có đúng t đỉnh, một bảng count[u][t] là đủ.

Khởi tạo countCur[1]=1. Với con v:

- Bỏ nhánh: nextCount[i]+=countCur[i].
- Lấy j>=1: nextCount[i+j]+=countCur[i]*count[v][j].

Mọi phép đếm lấy modulo nếu đề yêu cầu. Không có bước so max vì những tập trọng số kém hơn cũng thuộc đối tượng cần đếm.

Có thể dùng một danh sách lựa chọn của nhánh gồm phương án rỗng `(0 đỉnh,1 cách)` cùng những phương án j>=1 của con. Phương án rỗng đó chỉ phục vụ **bỏ cả nhánh** trong bước gộp, không biến trạng thái “chứa u nhưng chọn 0 đỉnh” thành hợp lệ.

### Liên hệ với đa thức theo số lượng

Có thể hình dung bảng đếm là hệ số của một đa thức. Với nhánh v, hệ số ở x^j là count[v][j], thêm hằng số 1 cho lựa chọn không lấy nhánh.

Ở u, chọn chính u đóng góp một thừa số x. Các nhánh kết hợp độc lập nên nhân các đa thức lựa chọn và chỉ giữ bậc tới K. Phép nhân hệ số thực hiện đúng tổng theo i+j và tích số cách ở mỗi cặp.

Đây là cách đọc công thức, không tự cho một thuật toán nhanh hơn. Mã gộp thường vẫn duyệt các cặp chỉ số; muốn dùng một phép nhân đa thức khác phải đối chiếu thêm điều kiện, kích thước và chi phí của phương pháp đó.

### Khi trọng số đều bằng nhau

Nếu mọi a[u]=c, mọi tập hợp lệ có đúng K đỉnh đều có tổng K*c. Khi đó số tập tối ưu bằng số tập hợp lệ. Có thể dùng bản đếm thuần làm tham chiếu cho ways của lời giải tối ưu trên loại dữ liệu này.

Nếu trọng số không đều, hai số đếm có thể khác nhau. Không giữ một quy tắc cộng tất cả ways từ bản đếm thuần rồi chỉ thêm bảng max riêng bên cạnh: ways tối ưu phải được cập nhật cùng những so sánh giá trị.

## 11. Những trạng thái không cần ngân sách kích thước

Một bài khác là chọn tập độc lập có tổng trọng số lớn nhất: không có cạnh nào nối hai đỉnh cùng được chọn. Nếu không có ràng buộc số lượng, có thể dùng hai trạng thái theo việc u được chọn hay không.

Gọi take[u] là tổng tốt nhất khi chọn u, skip[u] là tổng tốt nhất khi không chọn u:

\[
\operatorname{take}[u]
=a[u]+\sum_{v\text{ là con}}\operatorname{skip}[v],
\]

\[
\operatorname{skip}[u]
=\sum_{v\text{ là con}}
\max(\operatorname{skip}[v],\operatorname{take}[v]).
\]

Khi chọn u, mọi con phải ở trạng thái bỏ. Khi bỏ u, từng con được tự chọn trạng thái tốt nhất. Sau khi đã cố định trạng thái u, các nhánh có thể tối ưu độc lập vì không có giới hạn tổng số đỉnh buộc chúng chia ngân sách.

Muốn đếm số tập đạt tối ưu, takeWays là tích các skipWays của con. SkipWays là tích số cách tốt nhất của mỗi con; nếu take và skip ở con bằng nhau thì cộng số cách của hai trạng thái con trước khi nhân với các nhánh khác.

Hai trạng thái ở một con phân biệt bởi việc có chọn chính đỉnh đó hay không, nên khi bằng tổng, cộng số cách không đếm trùng một tập.

### Đếm mọi tập độc lập thay vì tối ưu

Nếu chỉ đếm cấu hình độc lập:

\[
\operatorname{countTake}[u]
=\prod_v\operatorname{countSkip}[v],
\]

\[
\operatorname{countSkip}[u]
=\prod_v\bigl(\operatorname{countSkip}[v]
              +\operatorname{countTake}[v]\bigr).
\]

Các tích rỗng ở lá bằng 1. Trạng thái chọn hoặc bỏ ở lá đều có một cách tương ứng. Nếu bài cho phép tập rỗng, toàn bộ tập rỗng là một cấu hình hợp lệ, không được tự xóa nó khỏi công thức mà không sửa yêu cầu.

Ví dụ này cho thấy cùng phép gộp theo cây con nhưng cần **đổi điều kiện tương thích**. Không lấy công thức liên thông chứa u của bài chính để giải tập độc lập: ở một bài cần chọn v để nối nhánh, ở bài kia chọn u lại cấm chọn v.

### Khi thêm ràng buộc đúng K

Nếu tập độc lập cũng phải có đúng K đỉnh, lựa chọn tốt nhất của từng con riêng lẻ chưa chắc có tổng số đỉnh đúng K. Phải thêm chiều đếm số lượng cho cả trạng thái chọn và bỏ, rồi gộp các cách phân bổ i+j tương thích.

Tổng hợp O(n) của bài không ngân sách có thể trở thành gộp nhiều trạng thái. Không cộng các giá trị cực đại riêng của từng nhánh rồi hy vọng số đỉnh tự khớp.

## 12. Đổi điều kiện chọn kết quả

### Tối đa K đỉnh

Giữ nguyên bảng nghĩa “đúng t”. Nếu bắt buộc chứa gốc và không cho tập rỗng, lấy giá trị lớn nhất trong các best[1][t] khả thi với 1<=t<=K.

Nếu nhiều t cùng đạt giá trị tốt nhất, cộng ways của chúng. Những tập có kích thước khác nhau chắc chắn khác nhau, nên các nhóm được cộng rời nhau.

Nếu đề cho phép tập rỗng, cần đưa riêng ứng viên trọng số 0 với một cách rỗng, rồi so với các tập không rỗng theo đúng yêu cầu. Không cho rằng trọng số âm đồng nghĩa IMPOSSIBLE; có thể chỉ là tập không rỗng tốt nhất vẫn âm.

### Không bắt buộc chứa đỉnh 1

Vẫn root tại 1 và tính best[u][t] cho các tập liên thông trong cây con u chứa u. Một tập liên thông không rỗng bất kỳ có đúng một đỉnh gần gốc nhất, gọi là đỉnh cao nhất của tập.

Nếu có hai đỉnh cùng độ sâu nhỏ nhất ở hai nhánh, đường nối chúng phải qua một tổ tiên nông hơn. Để tập liên thông, tổ tiên ấy cũng phải nằm trong tập, trái với giả thiết độ sâu nhỏ nhất. Vì vậy đỉnh cao nhất là duy nhất.

Tập đó được mô tả đúng ở trạng thái của đỉnh cao nhất và không được mô tả ở một đỉnh khác như cùng loại tập chứa đỉnh biên. Do đó với yêu cầu chọn đúng K mà không cố định gốc phải chọn:

\[
\max_u\operatorname{best}[u][K]
\]

trên các trạng thái khả thi, cộng ways ở những u đồng hạng tốt nhất. Tính duy nhất của đỉnh cao nhất bảo đảm không đếm trùng giữa các gốc trạng thái.

Không lấy max toàn cây cho bài chính vẫn bắt buộc chứa 1. Một tập có tổng lớn ở nhánh khác nhưng bỏ đỉnh 1 không phải đáp án hợp lệ của bài đó.

### Tối thiểu hóa thay vì tối đa hóa

Nếu bài tối thiểu hóa một chi phí cộng được với cùng điều kiện lựa chọn, có thể đổi max sang min, khởi tạo trạng thái không thể bằng dương vô cùng và giữ quy tắc số cách đồng hạng tương ứng.

Cần đổi cả sentinel và hướng so sánh. Không khởi tạo mọi trạng thái bằng 0 rồi đổi mỗi dấu `>` thành `<`, vì khi mọi chi phí dương, trạng thái 0 giả sẽ thắng mọi phương án thật.

### Giá trị tối ưu và số cách thuộc hai miền khác nhau

Chỉ số cách lấy modulo. Giá trị tối ưu giữ số nguyên thật để so lớn hơn hoặc bằng nhau. Lấy tổng trọng số modulo trước khi so sẽ làm đảo thứ tự và biến hai tổng khác nhau thành đồng hạng giả.

Ví dụ hai tổng 1000000008 và 2 có thứ tự rõ ràng; theo modulo 1000000007 chúng thành 1 và 2, không còn biểu diễn mục tiêu tối đa ban đầu.

## 13. Truy vết một tập tối ưu

Các bảng best,ways chỉ đủ trả giá trị và số lượng, chưa ghi toàn bộ cách chia ngân sách ở từng bước gộp. Muốn xuất một tập đạt tối ưu, có thể lưu một quyết định đại diện khi cập nhật best:

- Ở lần gộp con thứ h của u và kích thước t, đã lấy j đỉnh từ con đó.
- Kích thước phần trước là i=t-j.
- Với j=0, không truy vết nhánh con; với j>0, tiếp tục vào trạng thái best[v][j].

Bắt đầu ở (1,K), ghi đỉnh 1, rồi đi ngược các bước gộp của gốc để lấy yêu cầu cho từng con. Lặp tương tự trong những trạng thái con được chọn.

Khi nhiều ứng viên cùng giá trị, có thể giữ một quyết định bất kỳ cho việc in một tập, đồng thời vẫn cộng mọi số cách vào ways. Một chứng nhân và tổng số phương án có hai mục tiêu lưu trữ khác nhau.

### Cần biết bước gộp nào đã tạo trạng thái

Nếu chỉ lưu một `choice[u][t]` rồi ghi đè sau mọi con mà không giữ giai đoạn, có thể không khôi phục được phân bổ cho những con trước. Bảng cur đã được thay nhiều lần; t ở giai đoạn cuối không có cùng vùng đã xử lý với t ở giai đoạn đầu.

Có thể lưu quyết định theo giai đoạn con, hoặc thiết kế việc tính lại một phần bảng khi truy vết và phân tích thêm thời gian. Không đoán con bằng cách so riêng giá trị best[v] mà bỏ điều kiện kích thước và phần đóng góp của những nhánh khác.

Nếu giữ tối đa K quyết định cho mỗi giai đoạn gộp, tổng số giai đoạn theo các cạnh là O(n), nên có một cận bộ nhớ bổ sung O(nK) cho cách lưu này. Cần giữ đúng thứ tự con đã dùng và cấu trúc để truy vết ngược các giai đoạn.

Bài hoàn chỉnh không yêu cầu in tập, nên mã không giữ dữ liệu truy vết. Việc chỉ lưu kết quả cần thiết giúp bộ nhớ và bất biến gộp đơn giản hơn.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Trạng thái không nói rõ có chứa u không | Cha có thể nối một vùng không chạm cạnh biên | Ghi đầy đủ điều kiện trạng thái |
| Lấy sâu trong nhánh nhưng bỏ con trực tiếp v ở bài liên thông | Tập ghép không nối được với u | Chỉ lấy trạng thái con chứa v |
| Cộng ways của hai nhánh khi cùng ghép | Sai số tổ hợp cặp lựa chọn | Nhân số cách của hai phần độc lập |
| Nhân ways của các lựa chọn loại trừ nhau | Đếm một kết hợp không có thật | Cộng các trường hợp rời nhau |
| Cộng ways của cả ứng viên kém hơn best | Đếm mọi cấu hình thay vì cấu hình tối ưu | Chỉ giữ tốt hơn hoặc cộng khi bằng |
| Giá trị tốt hơn nhưng không đặt lại ways | Giữ số cách của giá trị cũ | Thay cả best và ways |
| Khởi tạo mọi best bằng 0 | Phương án giả thắng những tổng âm | Dùng NEG_INF cho trạng thái không thể |
| Dùng ways==0 để bỏ trạng thái | Một số cách dương có thể bằng 0 modulo | Xét khả thi qua best hoặc cờ riêng |
| Cộng sentinel như một giá trị thật | Có thể tràn hoặc tạo trạng thái giả | Chỉ ghép hai trạng thái khả thi |
| Lấy giá trị trọng số modulo | Mất thứ tự tối ưu và tạo hòa giả | Chỉ modulo phép đếm |
| Nhân hai int rồi mới ép long long | Tích số cách đã có thể tràn | Ép kiểu trước phép nhân |
| Gộp vào cùng bảng rồi đọc lại ô vừa tạo | Có thể dùng cùng cây con nhiều lần | Tách current và next rõ ràng |
| Lấy best của từng con độc lập khi cần đúng K | Tổng kích thước không được khớp | Gộp theo i+j và kiểm tra K |
| Cho chọn ít hơn K để tránh số âm trong bài đúng K | Trả một tập sai yêu cầu | Giữ nghĩa kích thước chính xác |
| Nhân thêm số hoán vị thứ tự đỉnh | Đếm tập thành các dãy khác nhau | Dùng phân tách theo cây con duy nhất |
| Tính cha sau khi bắt đầu DP của con | Dùng dữ liệu chưa hoàn tất hoặc quan hệ sai | Root trước, gộp từ dưới lên |
| Lấy max theo mọi u dù đề bắt buộc chứa 1 | Bỏ điều kiện nguồn được chọn | Chỉ lấy trạng thái gốc của bài chính |
| Chỉ ghi một quyết định cuối không gắn giai đoạn | Không truy lại phân bổ các con | Lưu hoặc khôi phục đúng từng bước gộp |
| Thấy cây có n đỉnh nên báo O(n) | Bỏ chi phí các cặp trạng thái | Tính tổng số bước gộp và số cặp i,j |

Để kiểm tra một công thức gộp, hãy lấy một tập đỉnh cụ thể và hỏi nó được sinh ra ở bước nào, với i,j nào, và có thể sinh lại theo một cách khác không. Câu hỏi này làm rõ cả thiếu phương án lẫn đếm trùng.

Nếu một trạng thái cùng kích thước bị loại vì không tốt nhất, cần bảo đảm phần còn lại không nhìn một thuộc tính nội bộ khác của nó. Khi bên ngoài còn phụ thuộc thuộc tính đó, trạng thái chưa đủ và phép max sớm có thể làm mất lời giải cần thiết.
## 15. Bộ ca tự kiểm thử

Các ca độc lập, đều chọn đúng K đỉnh liên thông và chứa đỉnh 1.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Một đỉnh, K=1 | Trọng số dương,0 hoặc âm | Best bằng a[1], ways=1 |
| K lớn hơn n | Chẳng hạn n=2,K=3 | IMPOSSIBLE |
| K=1 trên cây nhiều đỉnh | Các nhánh có giá trị rất lớn | Chỉ chọn {1}, không lấy nhánh thay gốc |
| K=n trên cây nhỏ | Mọi đỉnh phải được chọn | Tổng toàn cây, đúng một tập |
| Chuỗi | Tập liên thông chứa đầu gốc là một tiền tố | Mỗi kích thước hợp lệ có đúng một tập |
| Hình sao | Chọn gốc và K-1 lá | Có thể đối chiếu bằng tổ hợp |
| Mọi trọng số bằng nhau | Nhiều cấu hình cùng tổng | Ways tối ưu bằng số tập hợp lệ |
| Mọi trọng số âm | Vẫn bắt buộc đủ K | Không có trạng thái 0 giả thắng |
| Có phương án tốt hơn xuất hiện sau | Nhiều nhánh với giá trị khác nhau | Đặt lại ways khi best tăng |
| Nhiều phương án đồng hạng | Như ví dụ hai nhánh | Cộng ways chỉ ở cùng best |
| Các nhánh có độ lớn khác nhau | Một nhánh ngắn,một nhánh dài | Giới hạn childLimit và i+j không vượt K |
| Cây cân đối | Nhiều cách phân bổ ngân sách | Không đếm lại thứ tự chọn các nhánh |
| Tổng vượt int | Nhiều a[u]=10^9 được chọn | Long long cho best |
| Số cách rất lớn | Sao nhiều lá đồng giá | Nhân và cộng modulo đúng |
| Đổi thứ tự cạnh | Cùng cây và trọng số | Không đổi best,ways dù thứ tự gộp đổi |

### Ca âm nhưng vẫn có lời giải

Dữ liệu vào:

```text
3 2
-5 -2 -3
1 2
1 3
```

Kết quả:

```text
-7 1
```

Hai tập hợp lệ có tổng -7 và -8. Phải lấy đúng hai đỉnh; tập chỉ gồm gốc có tổng -5 không được dùng dù lớn hơn cả hai tổng đó. Giá trị 0 cũng không đại diện một tập hợp lệ.

Nếu giữ cùng cây và đổi K thành 3, đáp án là -10 với một cách. Vì vậy best theo kích thước không nhất thiết tăng khi t tăng. Không dùng tính đơn điệu đó để bỏ các trạng thái hoặc tìm kiếm nhị phân trên giá trị của bảng.

### Ca nhiều tập đồng hạng trên hình sao

Dữ liệu vào:

```text
4 3
0 5 5 5
1 2
1 3
1 4
```

Kết quả:

```text
10 3
```

Chọn gốc và hai trong ba lá: {1,2,3}, {1,2,4}, {1,3,4}. Mỗi tập được tạo đúng một lần trong thứ tự gộp các con, không nhân thêm 2! cho thứ tự lấy hai lá.

Nếu thay một lá bằng trọng số lớn hơn, một số ứng viên cũ có thể không còn đạt best. Ways phải theo những ứng viên mới tốt nhất, không chỉ tiếp tục cộng mọi lựa chọn đã từng gặp.

### Ca không được bỏ đỉnh nối

Dữ liệu vào:

```text
4 2
1 2 100 100
1 2
2 3
3 4
```

Kết quả:

```text
3 1
```

Tập liên thông chứa 1 có đúng hai đỉnh chỉ là {1,2}. Không thể chọn {1,3} hoặc {1,4} mà mượn các đỉnh giữa không nằm trong tập để nối.

Ca này làm lộ trạng thái cho con được lấy một tập nằm sâu nhưng không chứa con, hoặc việc bỏ điều kiện liên thông khi gộp chỉ theo tổng số đỉnh.

### Vét cạn mọi tập đỉnh trên cây nhỏ

Với n đủ nhỏ, chẳng hạn n<=15, liệt kê các mặt nạ chọn đỉnh:

1. Chỉ giữ mặt nạ có đúng K bit và có bit của đỉnh 1.
2. Duyệt từ 1 nhưng chỉ cho đi vào các đỉnh được chọn.
3. Nếu số đỉnh nhận được khác K, tập không liên thông và bị bỏ.
4. Với tập hợp lệ, cộng trọng số thật và cập nhật giá trị lớn nhất cùng số tập đạt nó.
5. Nếu không có tập nào, tham chiếu là IMPOSSIBLE.

Mỗi mặt nạ là một tập duy nhất, nên lời giải tham chiếu không đếm hoán vị thứ tự. Khi so số cách, áp dụng cùng modulo ở phía tham chiếu, dù với n nhỏ số tập có thể chưa đủ lớn để quấn modulo.

Cách vét cạn có chi phí theo 2^n, chỉ phục vụ kiểm tra nhỏ. Nó không dùng cùng phép gộp i+j, nên giúp xác nhận trực tiếp cả mô hình liên thông lẫn cách đếm các tập tối ưu.

Nên sinh cả trọng số trong một miền rất nhỏ như {-1,0,1} để có nhiều hòa, lẫn trọng số khác nhau để kiểm tra cập nhật tốt hơn. Chỉ dùng số dương phân biệt có thể không làm lộ khởi tạo sai với âm hoặc số cách đồng hạng.

### Kiểm tra modulo bằng công thức tổ hợp riêng

Trên hình sao có n đỉnh, nếu gốc có giá trị 0 và mọi lá giá 1, mọi tập hợp lệ đúng K có tổng K-1. Số cách là:

\[
\binom{n-1}{K-1}
\quad\text{khi }1\le K\le n.
\]

Có thể tính tổ hợp tham chiếu bằng tam giác Pascal theo modulo, không dùng cùng bảng DP trên cây. Chọn n,K để tổ hợp thật rất lớn giúp kiểm tra phép nhân kiểu rộng và cộng modulo trong cách gộp.

Bài kiểm tra này xác nhận ways khi mọi phương án bằng giá, nhưng chưa đủ cho nhánh loại phương án kém hoặc đặt lại ways khi best tăng. Cần kết hợp các ca trọng số khác nhau.

### Kiểm tra bảng trung gian theo từng cây con

Trên cây nhỏ, có thể liệt kê các tập trong từng cây con u, bắt buộc chứa u, để so mọi best[u][t],ways[u][t] với t đang lưu.

Những bất biến hỗ trợ:

- Ở lá, chỉ t=1 khả thi, best=a[u],ways=1.
- Với mọi u, trạng thái t=1 có best=a[u],ways=1.
- T>subtreeSize[u] là không thể.
- Nếu K=n trong phạm vi đề, trạng thái gốc chọn tất cả có tổng đúng tổng a và một cách.
- Mọi ways lưu trong đoạn 0 tới MOD-1.
- Mỗi best khả thi ứng với đúng t đỉnh nên trị tuyệt đối không vượt t*10^9.

Không kiểm tra “best khả thi thì ways>0” vì phép modulo có thể cho 0. Khả thi là một dữ liệu riêng với giá trị sentinel hoặc cờ, không suy từ phần dư số cách.

Khi kiểm tra các bước gộp, có thể ghi rõ phần các con đã xử lý. Một trạng thái cùng chỉ số t ở hai giai đoạn khác nhau không cùng tập ứng viên, nên phải so với đúng vùng của giai đoạn đó.

### Các quan hệ biến đổi dữ liệu

Với cùng cây, gốc và K:

- Đổi thứ tự nhập cạnh hoặc thứ tự xử lý con không làm đổi best và ways.
- Đảo hai đầu một cạnh vô hướng không đổi bài toán.
- Cộng cùng c vào mọi a[u] làm tổng của mỗi tập đúng K tăng K*c, nên best tăng K*c và ways tối ưu giữ nguyên, nếu các giới hạn số học còn an toàn.
- Nhân mọi a[u] với một số dương làm best nhân hệ số đó và giữ những tập đồng tối ưu.
- Với mọi a bằng c, mỗi tập hợp lệ đúng K có cùng tổng K*c.
- Nếu K>n, không một thứ tự gộp nào tạo được một tập thật đủ K đỉnh.

Nếu hoán vị nhãn đỉnh, phải giữ đỉnh bắt buộc tương ứng với gốc 1 của bài. Hoán vị làm gốc bắt buộc chuyển sang một đỉnh khác mà không đổi lại yêu cầu sẽ tạo một bài khác.

Các quan hệ này hỗ trợ phát hiện lỗi nhưng không thay thế vét cạn tập. Một công thức đếm thừa có thể vẫn không đổi theo thứ tự cạnh và vẫn cho tổng dịch đúng theo K*c.

### Kiểm tra thời gian và bộ nhớ

Dùng chuỗi, hình sao và cây cân đối để quan sát các giới hạn bảng khác nhau. Chuỗi thường chỉ có một đỉnh ở phần hiện tại trước khi gộp con duy nhất; sao có bảng con rất nhỏ; cây phân nhánh có thể tạo các cặp trạng thái phong phú hơn.

Đếm số cặp i,j đã xét nếu cần hiểu chi phí của cài đặt, thay vì chỉ nhìn số đỉnh. Những bản quét cả K trạng thái cho các bảng chưa cấp đủ chỗ có thể truy cập sai; những bản cấp K cho mọi nơi vẫn cần kiểm tra khả thi chứ không coi mọi ô là 0 hợp lệ.

Không giữ một bản next cho mọi cặp i,j. Chỉ một bảng theo tổng kích thước t là đủ, được cập nhật từ các ứng viên rồi chuyển vào current khi xong một con.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. Vì sao các cây con rời nhau chưa đủ để cộng hoặc nhân tùy ý?

Vì còn ràng buộc tương thích qua đỉnh cha và ngân sách chung. Phải xác định thông tin biên và cách ghép hợp lệ trước khi dùng tính độc lập của các nhánh.

### Câu 2. Khi ghép một phương án phần cũ với một phương án con, số cách cộng hay nhân?

Nhân, nếu mọi cặp lựa chọn độc lập đều ghép hợp lệ. Cộng dùng cho những lựa chọn thay thế rời nhau cùng dẫn tới trạng thái đích, hoặc cho các ứng viên đồng tối ưu.

### Câu 3. Vì sao chọn trong nhánh v thì phải chọn v ở bài liên thông chứa u?

Đường duy nhất từ u vào nhánh đi qua v. Nếu v không được chọn, vùng lấy sâu trong nhánh không nối với u trong đồ thị con gồm các đỉnh được chọn.

### Câu 4. Trạng thái u chọn 0 đỉnh có hợp lệ không?

Không theo định nghĩa bắt buộc chứa u. Lựa chọn 0 chỉ là cách bỏ toàn bộ một nhánh trong phép gộp, có đóng góp 0 và một cách rỗng; nó không thay nghĩa của trạng thái tại u.

### Câu 5. Có thể bỏ các tổng âm để tối đa hóa không?

Không khi cần đúng K hoặc một điều kiện bắt buộc. Một phương án âm vẫn có thể là tốt nhất trong các tập hợp lệ. Dùng 0 thay không thể sẽ tạo lời giải giả.

### Câu 6. Nếu ứng viên tốt hơn best cũ thì ways làm gì?

Đặt lại bằng số cách của ứng viên mới. Những cách của giá trị cũ không còn tối ưu. Chỉ cộng thêm khi ứng viên bằng đúng best hiện tại.

### Câu 7. Ways bằng 0 có chứng minh không có phương án không?

Không nếu ways đã lấy modulo. Một số cách dương thật có thể có phần dư 0. Phải kiểm tra khả thi bằng giá trị best hoặc một cờ riêng.

### Câu 8. Vì sao hai bảng current và next giúp tránh dùng con nhiều lần?

Mọi nguồn của bước gộp được đọc từ trạng thái trước khi có con hiện tại. Các kết quả vừa sinh chỉ nằm ở next và chưa được dùng làm nguồn lại trong cùng bước.

### Câu 9. Tại sao được bỏ những phương án kém hơn best của cùng kích thước?

Vì phần bên ngoài chỉ cần số đỉnh, điều kiện nối qua đỉnh biên và giá trị cộng được. Thay bằng phương án tốt hơn cùng trạng thái giữ khả thi và không đổi ngân sách. Nếu còn thuộc tính khác ảnh hưởng tương lai, phải bổ sung trạng thái trước khi làm phép bỏ này.

### Câu 10. Số cách có đếm thứ tự chọn các nhánh không?

Không trong bài đếm tập đỉnh. Mỗi tập có giao với từng cây con được xác định duy nhất. Thứ tự thuật toán xử lý các con không tạo những tập mới.

### Câu 11. Vì sao bài không ngân sách có thể O(n) nhưng thêm K lại cần gộp nhiều cặp?

Khi không có giới hạn tổng số lượng, có thể chọn tốt nhất từng nhánh độc lập sau khi cố định trạng thái cha. Với đúng K, các nhánh phải chia một ngân sách chung, nên phải xét những phân bổ số lượng tương thích.

### Câu 12. Nếu đề bỏ điều kiện chứa gốc thì chỉ đổi đáp án ở đâu?

Với cùng trạng thái liên thông chứa u, xét best[u][K] ở mọi u và cộng ways của các u đạt tối ưu. Mỗi tập liên thông không rỗng có một đỉnh cao nhất duy nhất nên không bị đếm trùng giữa các trạng thái đó. Không áp dụng bước này khi bài vẫn bắt buộc chứa đỉnh 1.

Một phép gộp cây con đúng cần mô tả chính xác trạng thái, các cặp lựa chọn hợp lệ và cách mỗi phương án được phân loại duy nhất. Tổng giá trị, tích số cách và lựa chọn max,min hoặc cộng đồng hạng đảm nhiệm những vai trò khác nhau. Khi khả thi, kích thước và số cách modulo được giữ tách biệt, DP có thể vừa tối ưu vừa đếm mà không bỏ phương án thật hoặc tạo những tổ hợp không tồn tại.