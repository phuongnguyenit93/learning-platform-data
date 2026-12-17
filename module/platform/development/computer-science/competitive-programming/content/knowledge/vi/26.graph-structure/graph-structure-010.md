# Sử dụng cấu trúc đặc biệt để giảm bài toán đồ thị tổng quát

Một bài có nhiều đỉnh và cạnh không nhất thiết cần một thuật toán tổng quát chạy lại cho từng truy vấn. Đồ thị có thể là cây, DAG, đồ thị một chu trình hoặc một tập vùng có thể nén thành cấu trúc đơn giản hơn. Nhận ra cấu trúc đó giúp thay một bài tìm kiếm lớn bằng vài bài nhỏ với công thức rõ ràng.

Tuy nhiên, một phép nén không tự giữ mọi thông tin. Nén thành phần liên thông mạnh bảo toàn khả năng tới được giữa các vùng nhưng không tự giữ khoảng cách theo trọng số. Gộp một cây vào một đỉnh có thể giữ quan hệ nối giữa các vùng nhưng làm mất vị trí của hai đỉnh đang được hỏi.

Muốn rút gọn đúng, cần xác định:

- Cấu trúc đặc biệt nào được đề bảo đảm hoặc được kiểm tra?
- Phần nào có thể thay bằng cấu trúc đơn giản hơn?
- Thông tin nào phải giữ ở biên và bên trong mỗi phần?
- Cách ghép kết quả có bảo toàn đúng mục tiêu của bài không?

Bài học dùng đồ thị vô hướng liên thông có đúng một chu trình làm ví dụ chính. Sau khi tách chu trình và các cây gắn vào nó, nhiều truy vấn đường đi ngắn nhất được trả lời bằng LCA trên cây và khoảng cách trên vòng, thay vì chạy Dijkstra cho từng cặp.

## 1. “Đồ thị đặc biệt” là một giả thiết cần chứng minh

Những dạng quen thuộc và cơ hội xử lý tương ứng:

| Cấu trúc | Tính chất khai thác được | Hướng xử lý thường gặp |
|---|---|---|
| Cây hoặc rừng | Giữa hai đỉnh cùng cây có duy nhất một đường đơn | Gốc cây, độ sâu, tổng trọng số, LCA |
| DAG | Có thứ tự tô-pô, không có phụ thuộc vòng | Quy hoạch động hoặc nới lỏng theo thứ tự |
| Đồ thị vô hướng liên thông một chu trình | Mọi phần ngoài chu trình là cây gắn vào vòng | Tách vòng, xử lý các cây và hai cung trên vòng |
| Đồ thị hàm có đúng một cạnh ra mỗi đỉnh | Mỗi thành phần liên thông yếu có một chu trình có hướng và các nhánh đi vào | Tách chu trình, độ sâu tới vòng, nhảy theo hàm |
| Đồ thị có hướng với nhiều SCC | Các SCC nén thành DAG | Tổng hợp đúng thông tin nội bộ rồi xử lý DAG |
| Đồ thị vô hướng có cầu | Các vùng còn lại sau khi bỏ cầu nén thành rừng | Tách phần ổn định và các liên kết bắt buộc |
| Đồ thị hai phía | Các cạnh đi giữa hai nhóm, không có chu trình lẻ | Kiểm tra tô hai màu, mô hình ghép cặp khi mục tiêu phù hợp |

Bảng không nói các cấu trúc này giải cùng một loại truy vấn. Ví dụ đồ thị hàm có hướng có thể cho phép tới đỉnh này nhưng không quay lại đỉnh khác; không áp nguyên công thức khoảng cách trên vòng vô hướng vào nó.

Một đồ thị thưa chưa chắc là cây. Đồ thị có ít cạnh hơn n^2 có thể vẫn chứa rất nhiều chu trình. Một cách tô màu thành công cho thấy hai phía, nhưng không có nghĩa mọi bài tối ưu trên hai phía đều trở thành duyệt tuyến tính.

### Đọc bảo đảm trước, kiểm tra khi không có bảo đảm

Nếu đề nói rõ đầu vào là cây, có thể dựa vào điều đó để thiết kế lời giải. Nếu đề chỉ cho n đỉnh, n-1 cạnh mà không nói liên thông, chưa thể coi đó là cây: một thành phần có thể có chu trình, còn thành phần khác bị tách rời.

Với đồ thị vô hướng có c thành phần liên thông, đại lượng:

\[
r=m-n+c
\]

là số chu trình độc lập theo nghĩa số cạnh ngoài một rừng khung. Một rừng khung có n-c cạnh; mỗi cạnh còn lại tạo thêm một quan hệ vòng độc lập.

Hệ quả:

- r=0: đồ thị là rừng.
- Liên thông và m=n-1: đồ thị là cây.
- Liên thông và m=n: đồ thị có đúng một chu trình độc lập; với đồ thị đơn, đó là cấu trúc một vòng kèm cây ở bài chính.

Chỉ m=n mà không có liên thông thì không đủ. Hai tam giác chung một đỉnh có 5 đỉnh, 6 cạnh; thêm một đỉnh cô lập thành 6 đỉnh, 6 cạnh, nhưng vùng thứ nhất có hai chu trình. Không thể áp mô hình một vòng cho toàn dữ liệu đó.

## 2. Rút gọn theo cấu trúc phải bảo toàn câu hỏi

Có thể hiểu một lời giải rút gọn theo ba phần:

```text
do thi goc
    -> tach thanh cac vung co cau truc ro rang
    -> luu thong tin ben trong va giua cac vung
    -> tra loi bang cach ghep cac ket qua cuc bo
```

Một phép làm đúng phải chứng minh được hai chiều:

1. Mỗi lời giải hợp lệ của bài gốc được mô tả trong mô hình mới mà không mất thông tin cần tối ưu.
2. Mỗi phương án được mô hình mới chấp nhận tương ứng một lời giải thật của bài gốc.

Nếu chỉ làm được chiều thứ nhất, mô hình có thể chứa thêm những lựa chọn không có thật và cho một đáp án quá tốt. Nếu chỉ làm được chiều thứ hai, mô hình có thể bỏ mất lời giải tối ưu.

### Ví dụ thông tin biên không thể bỏ

Một vùng có hai cửa vào–ra a,b. Biết vùng đó liên thông chỉ nói có đường a tới b, không cho biết chi phí đi qua.

Nếu bài hỏi tới được, một cờ liên thông có thể đủ. Nếu bài hỏi đường ngắn nhất, phải giữ chi phí liên quan tới a,b hoặc một cấu trúc cho phép tính chi phí ấy. Nếu bài giới hạn số bước hoặc số quyền đã dùng, có thể phải giữ thêm trạng thái tài nguyên.

Trong bài chính, mỗi cây ngoài chu trình chỉ tiếp xúc với vòng tại một đỉnh gốc. Chính việc có **một chỗ gắn** giúp tóm tắt đường từ mỗi đỉnh lên vòng bằng một khoảng cách. Với hai đỉnh cùng cây, vẫn cần giữ cấu trúc cây để không buộc chúng đi vòng lên gốc một cách không cần thiết.

## 3. Cấu trúc đồ thị liên thông có đúng một chu trình

Xét đồ thị vô hướng đơn, liên thông, có n đỉnh và n cạnh. “Đơn” nghĩa là không có cạnh tự nối, không có nhiều cạnh nối cùng một cặp đỉnh. Khi đó chu trình duy nhất có ít nhất ba đỉnh.

Đồ thị gồm:

- Một chu trình đơn C.
- Một số cây gắn vào các đỉnh của C, có thể không có cây nào tại một đỉnh vòng.

Nếu bỏ **các cạnh của chu trình** nhưng giữ các đỉnh, phần còn lại là một rừng. Mỗi cây trong rừng chứa đúng một đỉnh của chu trình. Đỉnh đó là gốc của cây gắn vào vòng.

### Vì sao ngoài vòng không còn chu trình?

Nếu phần ngoài còn một chu trình, đồ thị gốc có thêm một chu trình độc lập, trái giả thiết chỉ có một. Do đó các nhánh ngoài vòng là các cây.

Nếu một cây ngoài vòng gắn với hai đỉnh vòng khác nhau, đường qua cây giữa hai điểm gắn kết hợp với một cung trên vòng tạo thêm chu trình. Điều đó cũng trái giả thiết. Vì vậy mỗi cây chỉ có một gốc vòng.

Mọi đỉnh phải nằm trên vòng hoặc trong một cây gắn vào vòng vì đồ thị liên thông. Không có một vùng rời cần được xét riêng trong bài chính.

### Ví dụ

```text
         1
        / \
       2---3
       |   |
       4   6
      / \  |
     5   8 7
```

Chu trình là 1-2-3-1. Các cây gốc vòng:

```text
goc 1: {1}
goc 2: {2,4,5,8}
goc 3: {3,6,7}
```

Dù cả 5 và 8 đi lên vòng tại 2, đường giữa chúng không cần tới 2: chúng gặp nhau tại 4. Nếu chỉ giữ khoảng cách từng đỉnh tới vòng mà bỏ cây, sẽ không tính được đúng khoảng cách của mọi cặp cùng nhánh.

## 4. Bóc lá để tìm đúng chu trình

Bậc của một đỉnh là số cạnh kề nó. Đưa mọi đỉnh bậc 1 vào queue, rồi lần lượt bỏ chúng:

1. Lấy lá u ra, đánh dấu u không thuộc chu trình.
2. Với mỗi hàng xóm chưa bị bỏ v, giảm bậc còn lại của v.
3. Nếu bậc v trở thành 1, đưa v vào queue.
4. Tiếp tục tới khi không còn lá.

Trong một cây gắn vào vòng, quá trình đi từ lá ngoài cùng vào gốc sẽ bỏ hết các đỉnh không nằm trên vòng. Một đỉnh vòng luôn còn hai cạnh vòng tới hai hàng xóm vòng, nên không bao giờ giảm xuống bậc 1.

Kết quả còn lại chính xác là chu trình duy nhất. Có thể giữ mảng onCycle[u] khởi tạo true; mỗi đỉnh lấy ra khỏi queue được đổi thành false.

### Độ phức tạp

Mỗi đỉnh ngoài vòng bị bỏ một lần. Mỗi mục kề chỉ được đọc theo một số lần hằng số trong quá trình bóc. Tổng thời gian O(n+m), bộ nhớ thêm O(n).

Không xóa trực tiếp phần tử giữa các vector danh sách kề. Chỉ cần mảng bậc còn lại và cờ đánh dấu, tránh dịch chuyển hoặc tìm kiếm lại cạnh mỗi lần bỏ lá.

### Giới hạn: lõi sau bóc lá không luôn là một chu trình

Trên đồ thị tổng quát, bỏ lá tới khi không còn chỉ cho phần lõi mà các đỉnh còn lại có bậc ít nhất 2 trong phần đó. Nó có thể chứa nhiều chu trình, đỉnh bậc 3 trở lên và cả các đường nối giữa những vùng chu trình.

Ví dụ hai tam giác được nối bằng một đường. Các đỉnh trong đường nối có bậc 2, các điểm gắn vào tam giác có bậc 3. Không có lá để bỏ, nhưng phần còn lại không phải một vòng duy nhất.

Vì vậy phải dùng bảo đảm đồ thị liên thông một chu trình trước khi diễn giải mọi đỉnh sống sót là một vòng để đi tuần tự. Bóc lá là thao tác; ý nghĩa của kết quả phụ thuộc cấu trúc đã biết.

## 5. Biểu diễn khoảng cách trên chu trình có trọng số

Giả sử đi quanh vòng theo một chiều tùy ý được thứ tự:

\[
c_0,c_1,\ldots,c_{k-1},c_0.
\]

Gọi L là tổng trọng số mọi cạnh vòng. Đặt coordinate[c0]=0. Coordinate của mỗi đỉnh tiếp theo bằng tổng trọng số từ c0 tới nó theo chiều đang liệt kê, chưa đi qua cạnh đóng vòng.

Với hai đỉnh vòng a,b, đặt:

\[
\Delta=|\operatorname{coordinate}[a]
         -\operatorname{coordinate}[b]|.
\]

Hai cung trên chu trình có độ dài lần lượt Delta và L-Delta. Nếu trọng số không âm, khoảng cách ngắn nhất là:

\[
\operatorname{cycleDistance}(a,b)
=\min(\Delta,L-\Delta).
\]

Cần cộng cả cạnh cuối nối ck-1 về c0 vào L. Nếu quên cạnh đóng vòng, công thức L-Delta không còn là cung còn lại.

### Trọng số 0 vẫn dùng được

Hai đỉnh khác nhau có thể có cùng coordinate nếu giữa chúng có các cạnh trọng số 0. Coordinate ở đây là tổng chi phí tích lũy, không phải id dùng để phân biệt đỉnh. Mỗi đỉnh vẫn có số hiệu riêng, còn công thức hai cung vẫn đúng.

Nếu cả vòng có tổng 0, khoảng cách giữa mọi cặp đỉnh vòng là 0. Không chia cho L hoặc dùng L làm số lượng đỉnh. Số đỉnh vòng và tổng trọng số vòng là hai đại lượng khác nhau.

### Vì sao yêu cầu không âm?

Trong mô hình hành trình cho phép lặp, một cạnh vô hướng âm có thể đi qua rồi quay lại để giảm chi phí không giới hạn. Khi đó không có khoảng cách nhỏ nhất hữu hạn cho các cặp liên quan.

Bài chính dùng trọng số không âm. Có thể bỏ mọi vòng lặp khỏi một hành trình mà không tăng chi phí để chọn đường đơn. Chính điều đó cho phép chỉ xét hai cung đơn của vòng và đường duy nhất trong cây.
## 6. Thông tin cần giữ cho mỗi cây gắn vào vòng

Bỏ các cạnh vòng về mặt xử lý. Gốc của mỗi cây là đỉnh vòng mà nó chứa. Lưu:

- root[u]: đỉnh vòng làm gốc cây chứa u.
- depth[u]: số cạnh từ root[u] tới u trong cây, không phải tổng trọng số.
- treeDistance[u]: tổng trọng số trên đường từ root[u] tới u.
- up[j][u]: tổ tiên cách u đúng 2^j bước cha, dùng gốc tự làm cha của nó.

Với đỉnh vòng c:

```text
root[c] = c
depth[c] = 0
treeDistance[c] = 0
up[0][c] = c
```

Có thể đưa mọi đỉnh vòng vào queue ngay từ đầu, gán root của chúng trước. Khi duyệt cạnh từ u tới v, chỉ nhận v nếu chưa có root. Các cạnh giữa hai đỉnh vòng bị bỏ tự nhiên vì hai đầu đều đã được gán. Các đỉnh ngoài vòng lần lượt được nhận vào đúng cây của chúng.

Đây là một lượt duyệt đa nguồn để dựng toàn bộ rừng, không phải tính khoảng cách ngắn nhất có trọng số bằng BFS. Không cần heap vì trong mỗi cây có duy nhất một đường từ gốc tới một đỉnh; phép cộng dọc cạnh cha xác định đúng tổng trọng số của đường đó.

### LCA dùng số cạnh để nâng đỉnh

Nếu u,v cùng gốc, tổ tiên chung gần nhất a=LCA(u,v) là đỉnh sâu nhất có mặt trên cả hai đường từ gốc tới u và v.

Đường cây giữa u,v đi từ u lên a rồi xuống v. Khoảng cách theo trọng số:

\[
\operatorname{treeDistance}[u]
+\operatorname{treeDistance}[v]
-2\operatorname{treeDistance}[a].
\]

Depth dùng để cân bằng số bước cha trong LCA. TreeDistance dùng để tính chi phí. Trọng số 0 làm hai đỉnh ở độ sâu khác nhau có cùng tổng chi phí, nên không được dùng treeDistance thay depth để quyết định nâng đỉnh nào.

### Nâng nhị phân

Bảng tổ tiên có quy tắc:

\[
\operatorname{up}[j][u]
=\operatorname{up}[j-1]
 [\operatorname{up}[j-1][u]].
\]

Có O(log n) mức. Khi tìm LCA, nâng đỉnh sâu hơn để hai độ sâu bằng nhau. Nếu chưa trùng, xét các mức từ lớn xuống nhỏ, nâng cả hai khi tổ tiên tại mức đó còn khác nhau. Sau cùng, cha trực tiếp là LCA.

Chỉ gọi LCA cho hai đỉnh cùng root. Hai cây có gốc vòng khác nhau không có tổ tiên chung trong rừng đã tách; không tạo một siêu gốc rồi dùng khoảng cách qua nó như thể đó là một cạnh của đồ thị thật.

## 7. Công thức trả lời hai loại truy vấn

Cho hai đỉnh u,v. Gọi a=root[u], b=root[v].

### Cùng một gốc vòng: a=b

Cả hai nằm trong cùng cây. Đường ngắn nhất là đường cây thông qua LCA:

\[
\operatorname{answer}(u,v)
=\operatorname{treeDistance}[u]
+\operatorname{treeDistance}[v]
-2\operatorname{treeDistance}[\operatorname{LCA}(u,v)].
\]

Đi lên vòng rồi quay lại chỉ trở về cùng đỉnh gốc a, thêm một đoạn có chi phí không âm. Có thể bỏ đoạn đó mà không tăng tổng. Không cần chạy quanh vòng để nối hai đỉnh cùng cây.

Nếu bỏ phép trừ hai lần khoảng cách tới LCA, công thức sẽ buộc u,v đi lên tận gốc ngay cả khi gặp nhau sớm hơn. Ví dụ 5 và 8 ở hình trước gặp tại 4, không phải tại 2.

### Khác gốc vòng: a khác b

Bắt buộc đi từ u lên a, theo một trong hai cung vòng tới b, rồi đi từ b xuống v. Vì thế:

\[
\operatorname{answer}(u,v)
=\operatorname{treeDistance}[u]
+\operatorname{cycleDistance}(a,b)
+\operatorname{treeDistance}[v].
\]

Không có đường nối ngoài vòng giữa hai cây khác gốc. Nếu có, nó sẽ tạo thêm một chu trình. Những nhánh cây không chứa đích không giúp giảm chi phí vì phải quay ra qua cùng điểm gắn và trọng số không âm.

Hai trường hợp này là toàn bộ các cặp đỉnh. Phần tìm đường tổng quát đã được thay bằng một truy vấn LCA hoặc một công thức hai cung.

## 8. Bài toán hoàn chỉnh

Cho đồ thị vô hướng đơn, liên thông với n đỉnh và đúng n cạnh. Mỗi cạnh có trọng số nguyên không âm. Có q truy vấn, mỗi truy vấn hỏi khoảng cách ngắn nhất giữa u,v. Đồ thị không thay đổi trong các truy vấn.

Đề bảo đảm không có tự nối, không có cạnh song song. Vì n>=3 và đồ thị liên thông có n cạnh, cấu trúc có đúng một chu trình đơn.

Ràng buộc:

\[
3\le n\le200000,\qquad
1\le q\le200000,\qquad
0\le w\le10^9.
\]

### Dữ liệu vào

Dòng đầu chứa n,q. Tiếp theo là **đúng n dòng cạnh**, mỗi dòng chứa u,v,w, biểu diễn cạnh vô hướng trọng số w. Sau đó là q dòng, mỗi dòng chứa hai đỉnh u,v cần hỏi. Mọi số hiệu đỉnh thuộc đoạn 1 tới n.

Không có m riêng trong dòng đầu vì số cạnh đã được cố định bằng n.

### Dữ liệu ra

Với mỗi truy vấn, in khoảng cách nhỏ nhất trên một dòng. Mọi cặp đều nối được do đồ thị liên thông. Khi u=v, đường rỗng cho kết quả 0.

### Ví dụ

Dữ liệu vào:

```text
8 7
1 2 4
2 3 2
3 1 7
2 4 3
4 5 1
3 6 5
6 7 2
4 8 6
5 7
5 8
1 5
2 3
4 6
5 5
8 7
```

Kết quả:

```text
13
7
8
2
10
0
18
```

Vòng 1-2-3-1 có tổng trọng số 13. Giữa 2 và 3 có hai cung giá 2 và 11, nên chọn 2.

Từ 5 tới 7, đoạn cây lên 2 có giá 1+3=4, đoạn vòng 2 tới 3 giá 2, đoạn từ 3 xuống 7 giá 5+2=7. Tổng bằng 13.

Từ 5 tới 8, cùng cây gốc 2 nhưng LCA là 4. Đường `5->4->8` có giá 1+6=7. Công thức đi lên tận gốc 2 rồi xuống sẽ tính thừa hai lượt trên cạnh 2-4.

## 9. Cài đặt C++17

```cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

using ll = long long;

struct Edge {
    int to;
    ll weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<vector<Edge>> graph(n + 1);
    vector<int> degree(n + 1, 0);

    for (int index = 0; index < n; ++index) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        graph[u].push_back({v, w});
        graph[v].push_back({u, w});
        ++degree[u];
        ++degree[v];
    }

    // 1. Boc la; chi cac dinh tren chu trinh con onCycle=true.
    vector<char> onCycle(n + 1, true);
    queue<int> leaves;
    for (int u = 1; u <= n; ++u) {
        if (degree[u] == 1) {
            leaves.push(u);
        }
    }

    while (!leaves.empty()) {
        int u = leaves.front();
        leaves.pop();
        onCycle[u] = false;

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            if (onCycle[v]) {
                --degree[v];
                if (degree[v] == 1) {
                    leaves.push(v);
                }
            }
        }
    }

    // 2. Di quanh chu trinh de gan toa do va tinh chu vi.
    int firstCycleVertex = 1;
    while (!onCycle[firstCycleVertex]) {
        ++firstCycleVertex;
    }

    vector<int> cycle;
    vector<ll> coordinate(n + 1, 0);
    ll perimeter = 0;
    int previous = -1;
    int current = firstCycleVertex;

    do {
        cycle.push_back(current);
        coordinate[current] = perimeter;

        int nextVertex = -1;
        ll nextWeight = 0;
        for (const Edge& edge : graph[current]) {
            if (onCycle[edge.to] && edge.to != previous) {
                nextVertex = edge.to;
                nextWeight = edge.weight;
                break;
            }
        }

        perimeter += nextWeight;
        previous = current;
        current = nextVertex;
    } while (current != firstCycleVertex);

    // 3. Dung rung cay gan vao chu trinh.
    int LOG = 1;
    while ((1LL << LOG) <= n) {
        ++LOG;
    }

    vector<vector<int>> up(LOG, vector<int>(n + 1, 0));
    vector<int> root(n + 1, 0);
    vector<int> depth(n + 1, 0);
    vector<ll> treeDistance(n + 1, 0);
    queue<int> pending;

    for (int c : cycle) {
        root[c] = c;
        up[0][c] = c;
        pending.push(c);
    }

    while (!pending.empty()) {
        int u = pending.front();
        pending.pop();

        for (const Edge& edge : graph[u]) {
            int v = edge.to;
            if (root[v] != 0) {
                continue;
            }

            root[v] = root[u];
            depth[v] = depth[u] + 1;
            treeDistance[v] = treeDistance[u] + edge.weight;
            up[0][v] = u;
            pending.push(v);
        }
    }

    for (int j = 1; j < LOG; ++j) {
        for (int u = 1; u <= n; ++u) {
            up[j][u] = up[j - 1][up[j - 1][u]];
        }
    }

    auto lca = [&](int u, int v) {
        if (depth[u] < depth[v]) {
            swap(u, v);
        }

        int difference = depth[u] - depth[v];
        for (int j = 0; j < LOG; ++j) {
            if ((difference >> j) & 1) {
                u = up[j][u];
            }
        }

        if (u == v) {
            return u;
        }

        for (int j = LOG - 1; j >= 0; --j) {
            if (up[j][u] != up[j][v]) {
                u = up[j][u];
                v = up[j][v];
            }
        }
        return up[0][u];
    };

    // 4. Tra loi truy van theo viec cung hay khac goc vong.
    for (int index = 0; index < q; ++index) {
        int u, v;
        cin >> u >> v;

        ll answer;
        if (root[u] == root[v]) {
            int ancestor = lca(u, v);
            answer = treeDistance[u] + treeDistance[v]
                   - 2 * treeDistance[ancestor];
        } else {
            int a = root[u];
            int b = root[v];
            ll arc = coordinate[a] >= coordinate[b]
                   ? coordinate[a] - coordinate[b]
                   : coordinate[b] - coordinate[a];
            ll aroundCycle = min(arc, perimeter - arc);
            answer = treeDistance[u] + aroundCycle + treeDistance[v];
        }

        cout << answer << '\n';
    }

    return 0;
}
```

### Những bảo đảm mà mã đang dùng

Đoạn đi vòng chọn hàng xóm trên chu trình khác previous. Nó dựa vào việc mỗi đỉnh vòng có đúng hai hàng xóm vòng phân biệt trong một đồ thị đơn một chu trình.

Nếu cho phép hai cạnh song song tạo vòng dài 2, bỏ theo số hiệu previous có thể bỏ cả cạnh cần dùng để quay về. Nếu có tự nối, cách đi vòng cũng phải được sửa theo id cạnh và quy tắc độ dài vòng. Mã chính không nhận những dữ liệu đó vì đề đã loại chúng.

Tương tự, vòng tìm firstCycleVertex dựa vào việc có một chu trình thật, còn bước đi vòng dựa vào phần còn lại sau bóc lá đúng là một chu trình. Mã không tự kiểm tra và sửa một đồ thị tổng quát thành đầu vào hợp lệ.

### Đừng dùng BFS ở đây như một thuật toán trọng số tổng quát

Queue pending chỉ gán cha và cộng dọc các cây đã tách. Mỗi đỉnh ngoài vòng có một đường duy nhất từ gốc cây của nó, nên không có lựa chọn cạnh tranh cần nới lỏng.

Nếu bỏ bước nhận diện vòng rồi BFS trên một đồ thị có nhiều chu trình để gán treeDistance theo lần phát hiện đầu, tổng đó chỉ là chi phí của một cây duyệt, có thể không phải khoảng cách ngắn nhất.

### Chọn kiểu số cho tổng

Đường ngắn nhất có thể chọn đơn vì trọng số không âm. Nó có nhiều nhất n-1 cạnh, nên đáp án không vượt (n-1)*10^9. Các tổng trung gian như hai treeDistance cộng nhau và tổng chu vi vẫn chỉ cỡ O(n*10^9) theo giới hạn này.

Dùng long long cho trọng số, coordinate, perimeter, treeDistance và answer. Int chỉ dùng cho số hiệu đỉnh, độ sâu theo số cạnh và chỉ số tổ tiên. Khai báo answer rộng không cứu được một perimeter đã cộng tràn trong biến int.

### Không cần đệ quy sâu

Bóc lá dùng queue, duyệt cây dùng queue, vòng được đi tuần tự và LCA dùng các vòng lặp. Một nhánh dài gần n đỉnh không tạo độ sâu gọi hàm n. Bảng tổ tiên vẫn cần O(n log n) bộ nhớ; tránh đệ quy không làm mất nhu cầu lưu cấu trúc truy vấn.
## 10. Chứng minh lời giải và độ phức tạp

### Bóc lá giữ đúng và đủ các đỉnh vòng

Mỗi đỉnh trên vòng có hai hàng xóm vòng. Vì không đỉnh vòng nào bị bỏ trước, bậc còn lại của nó luôn ít nhất 2. Do đó quá trình không thể bỏ nhầm một đỉnh vòng.

Mỗi nhánh ngoài vòng là một cây hữu hạn. Nếu còn đỉnh ngoài vòng chưa bị bỏ, chọn một đỉnh xa gốc vòng nhất trong phần còn lại. Nó không còn con ngoài vòng ở sâu hơn, nên là lá của phần đang xét và sẽ bị đưa vào queue. Vì vậy không đỉnh ngoài vòng nào có thể còn lại khi quá trình kết thúc.

Kết quả đúng là tập đỉnh trên chu trình duy nhất. Trong đồ thị đơn, mỗi đỉnh trong tập có đúng hai hàng xóm cũng thuộc tập, nên cách đi vòng khác previous liệt kê đủ một vòng và trở lại nguồn.

### Rừng cây được dựng đúng

Khởi tạo root cho tất cả đỉnh vòng trước khi duyệt ngăn các cạnh vòng tạo quan hệ cha. Mỗi cây ngoài vòng tiếp xúc với đúng một gốc vòng, nên quá trình sẽ gán mọi đỉnh của cây về đúng gốc đó.

Mỗi đỉnh ngoài vòng được nhận lần đầu với cha là hàng xóm ngay trước trên đường duy nhất từ gốc. Depth, treeDistance và up[0] vì thế đúng. Quy tắc nhân đôi tổ tiên tạo đúng up[j] cho mọi mức, rồi phép nâng nhị phân trả đúng LCA trong một cây.

### Trường hợp cùng cây

Một hành trình nối u,v có thể rời cây duy nhất qua gốc a. Muốn về lại cây để kết thúc ở v, nó phải quay về cùng a. Đoạn đi ra rồi quay lại có tổng không âm, nên có thể xóa.

Trong cây chỉ có một đường đơn u tới v. Bỏ các đoạn lặp không làm chi phí tăng, nên đường cây là tối ưu. Tách tại LCA cho công thức tổng hai khoảng cách gốc trừ hai lần đoạn chung.

### Trường hợp khác cây

Mọi đường từ u sang cây của v phải đi qua gốc a của u và gốc b của v. Đoạn u tới a, b tới v là các đường cây bắt buộc.

Giữa a,b chỉ có hai đường đơn trên chu trình. Đi vào một cây khác rồi quay lại, hoặc đi thêm vòng lặp, không giảm chi phí vì trọng số không âm. Vì vậy lấy cung rẻ hơn đúng là chi phí nối tốt nhất.

Mỗi ứng viên trong công thức là một đường thật: ghép đoạn cây lên a, một cung vòng và đoạn cây từ b xuống v. Không có đoạn nối giả hoặc quyền đi theo chiều bị cấm vì bài là vô hướng.

Hai trường hợp vừa bao phủ mọi lời giải tối ưu, vừa dựng được đường đạt giá trị công thức. Vì vậy mọi truy vấn được trả lời đúng.

### Chi phí sau khi khai thác cấu trúc

Với m=n:

- Đọc đồ thị, bóc lá, đi quanh vòng và dựng rừng: O(n).
- Dựng bảng tổ tiên: O(n log n).
- Truy vấn cùng cây: O(log n) để tìm LCA.
- Truy vấn khác cây: O(1).

Dùng cận chung, tổng thời gian:

\[
O((n+q)\log n).
\]

Danh sách cạnh dùng O(n), các mảng khác O(n), bảng tổ tiên O(n log n). Tổng bộ nhớ O(n log n).

Nếu q truy vấn được trả bằng Dijkstra riêng, một cận thường dùng trên đồ thị thưa này là O(q*n*log n). Phép tách một vòng và rừng cho phép dùng lại dữ liệu hình học của mọi đường, thay vì tìm lại từ đầu cho từng cặp.

Kết quả vẫn chỉ là khoảng cách. Nếu đề yêu cầu in toàn bộ đường, phải dựng các đoạn cây và chọn chiều vòng tương ứng, rồi tính thêm thời gian theo tổng số đỉnh hoặc cạnh được xuất.

## 11. Nhìn lại cách giữ đúng thông tin trong phép rút gọn

Một cách nén quá mạnh là gộp mọi đỉnh trong cùng cây về đỉnh vòng của nó. Khi ấy đồ thị chỉ còn vòng, nhưng khoảng cách giữa hai đỉnh gốc khác nhau vẫn chưa đủ để trả câu hỏi về các đỉnh ban đầu.

Để giữ đúng bài khoảng cách, lời giải bổ sung hai lớp dữ liệu:

| Phần | Thông tin được giữ | Câu hỏi nó trả lời |
|---|---|---|
| Chu trình | Coordinate và tổng chu vi | Chi phí tốt nhất giữa hai gốc khác nhau |
| Mỗi cây | Root và treeDistance | Chi phí từ đỉnh lên điểm gắn vào vòng |
| Cấu trúc cha trong cây | Depth và bảng tổ tiên | Điểm gặp gần nhất của hai đỉnh cùng cây |

Sự kết hợp này quan trọng hơn việc chỉ gọi đồ thị mới là “đơn giản”. Nếu bỏ LCA, các cặp cùng cây có thể bị tính dài hơn. Nếu bỏ khoảng cách nội bộ, các cặp khác cây có thể bị tính ngắn hơn. Nếu chỉ giữ một chiều quanh vòng, một số truy vấn sẽ không được chọn cung rẻ nhất.

### Thông tin tối thiểu còn tùy loại truy vấn

Nếu chỉ cần khoảng cách từ mỗi đỉnh tới chu trình, không cần LCA, không cần coordinate hay chu vi. Root và khoảng cách dọc cây là đủ trong cấu trúc này.

Nếu mọi truy vấn đều hỏi giữa các đỉnh nằm trên vòng, có thể bỏ toàn bộ bảng tổ tiên. Nếu chỉ hỏi u,v có cùng cây gắn vào vòng không, một phép so root đã trả lời O(1).

Ngược lại, truy vấn cập nhật trọng số cạnh cần thêm cơ chế duy trì tổng trên cây và vòng. Các mảng tổng tích lũy tĩnh không tự thay đổi khi trọng số cạnh đổi. LCA theo cấu trúc có thể còn đúng khi chỉ đổi trọng số, nhưng treeDistance, coordinate và perimeter có thể đã cũ.

Khi thêm hoặc xóa cạnh, ngay cả vòng và cách chia cây cũng có thể thay đổi. Không dùng nguyên dữ liệu tĩnh sau một cập nhật cấu trúc.

## 12. Những hướng rút gọn gần với ví dụ chính

### Cây và rừng: bỏ hẳn phần vòng

Nếu đồ thị vô hướng liên thông có n-1 cạnh, không có hai cung để lựa chọn. Root một cây, lưu tổng trọng số từ gốc và LCA cho mọi truy vấn cặp đỉnh.

Trong một rừng, phải lưu nhãn thành phần. Hai đỉnh khác cây không có đường, không gọi một công thức LCA thông thường rồi coi kết quả là khoảng cách thật.

Với một nguồn cố định, thậm chí không cần LCA: duyệt cây một lần để cộng khoảng cách từ nguồn tới mỗi đỉnh. Đây là một ví dụ cấu trúc và mẫu truy vấn cùng quyết định lượng dữ liệu cần tiền xử lý.

### Nhiều chu trình tách biệt kiểu cactus

Một đồ thị cactus vô hướng có tính chất mỗi cạnh nằm trong nhiều nhất một chu trình đơn. Nó có thể gồm nhiều vòng nối nhau qua các đỉnh hoặc các đoạn cây.

Không còn một cặp root vòng duy nhất cho toàn đồ thị như trong bài chính. Có thể phân tích thành các khối là cạnh đơn hoặc chu trình và dùng một cấu trúc cây để mô tả cách các khối gắn với nhau.

Khi đi qua một khối chu trình, chi phí phụ thuộc điểm vào và điểm ra, nên vẫn cần dữ liệu hai cung của **chính vòng đó**. Không thay mọi vòng bằng một đỉnh chi phí 0 rồi dùng khoảng cách theo số cạnh trên cây khối.

Hướng xử lý có thể mở rộng ý tưởng tách phần cây và phần vòng, nhưng việc dựng khối, truy vấn qua nhiều khối và cập nhật trọng số cần thuật toán riêng. Mã một chu trình không tự hỗ trợ cactus chỉ vì mỗi vòng nhìn riêng đều đơn giản.

### Đồ thị hàm có một cạnh đi ra mỗi đỉnh

Với một hàm f trên n đỉnh, thêm cạnh u->f(u). Mỗi thành phần liên thông yếu gồm một chu trình có hướng và các nhánh đi vào nó.

Bóc các đỉnh bậc vào 0 có thể giúp tìm phần chu trình. Sau đó lưu vị trí trên vòng, độ sâu tới vòng và bảng nhảy theo f để trả các câu hỏi về đỉnh sau k bước.

Sự giống nhau về hình dạng không cho cùng công thức khoảng cách với bài vô hướng:

- Các cạnh chỉ cho đi theo hướng hàm.
- Từ vòng không thể tùy ý đi ngược lên một nhánh.
- Giữa hai đỉnh vòng, chỉ một chiều được phép; không lấy min của hai cung nếu chiều kia không có cạnh.
- Truy vấn đi đúng k bước khác với tối thiểu tổng trọng số để tới đích.

Cần nhận diện cấu trúc gắn với hướng và câu hỏi, thay vì nhìn một hình vòng kèm nhánh rồi sao chép lời giải.

### Nén SCC để bỏ phụ thuộc vòng giữa các vùng

Trên đồ thị có hướng, nén mỗi thành phần liên thông mạnh thành một đỉnh cho một DAG. Tính chất này cho phép xử lý quan hệ giữa các vùng theo thứ tự tô-pô.

Với bài thu phần thưởng không âm, được đi lại và mỗi đỉnh chỉ thu một lần, có thể có lập luận cộng toàn bộ phần thưởng của SCC. Với bài chỉ hỏi tới được, nhãn SCC và quan hệ trên DAG cũng phù hợp.

Nhưng SCC không có nghĩa mọi chi phí nội bộ bằng 0. Nếu hỏi đường ngắn nhất theo trọng số cạnh, giá đi từ cửa vào tới cửa ra của SCC vẫn cần được tính. Gộp chỉ dựa vào khả năng tới được có thể tạo một lối đi rẻ giả.

### Nén các vùng sau khi bỏ cầu

Trong đồ thị vô hướng, bỏ mọi cầu rồi gom các vùng còn lại. Các cầu nối những vùng này thành một rừng. Cấu trúc đó hữu ích khi hỏi những cầu bắt buộc phải đi qua giữa hai vùng.

Đếm số cầu qua một đường của rừng khác với tính tổng trọng số đường ngắn nhất trong đồ thị gốc. Các vùng không có cầu vẫn có thể chứa nhiều cạnh tốn phí; không được bỏ chi phí bên trong nếu mục tiêu còn phụ thuộc chúng.

Điểm chung của các phép nén là tách một quan hệ đơn giản giữa các vùng. Phần bài toán còn lại có thực sự được tóm tắt bởi một con số hay một cờ phụ thuộc mục tiêu riêng.

## 13. Quy trình dùng cấu trúc đặc biệt trong một đề mới

Có thể thực hiện theo các bước:

1. **Mô tả chính xác đối tượng.** Có hướng hay vô hướng, có tự nối và cạnh song song không, có liên thông không, trọng số có âm không?
2. **Liệt kê bảo đảm cấu trúc.** Số cạnh, bậc, không chu trình, một cạnh ra, mỗi cạnh thuộc tối đa một vòng hoặc một phân hoạch đã cho.
3. **Xác định phần cốt lõi.** Cây, chu trình, DAG hoặc cây của các khối; chỉ suy ra sau khi có lập luận đúng.
4. **Viết thông tin phải giữ.** Gốc, điểm biên, chi phí nội bộ, tổng, tập quyền hoặc dữ liệu truy vấn.
5. **Viết công thức ghép và chứng minh hai chiều.** Không chỉ cho một ví dụ chạy được.
6. **Tính lại kích thước và số truy vấn.** Nén có thể không giảm trong trường hợp xấu nhất; bảng phụ có thể lớn hơn dữ liệu cạnh.
7. **Chọn một cách đối chiếu độc lập trên dữ liệu nhỏ.** So kết quả của phép rút gọn với một thuật toán tổng quát hoặc phép vét cạn phù hợp.

Nếu không tìm được đủ thông tin để ghép hai vùng, đó là dấu hiệu phép nén đang bỏ quá nhiều. Có thể giữ thêm các điểm biên, một ma trận nhỏ giữa các cửa hoặc một trạng thái chi tiết hơn. Không sửa bằng cách giả định chi phí bên trong không đáng kể nếu đề không cho phép.

Nếu trạng thái bổ sung làm kích thước quá lớn, cần tìm cấu trúc khác hoặc chấp nhận rằng hướng rút gọn hiện tại chưa đáp ứng giới hạn. Một mô hình đúng nhưng có O(n^2) ô vẫn có thể không dùng được với n=200000.

## 14. Những lỗi thường gặp

| Lỗi hoặc giả định | Hệ quả | Cách sửa |
|---|---|---|
| Có n-1 cạnh là coi như cây | Có thể không liên thông và có chu trình trong một vùng | Dùng bảo đảm hoặc kiểm tra liên thông |
| Có n cạnh là coi như một vòng cho toàn đồ thị | Có thể có nhiều vùng với số chu trình khác nhau | Kết hợp số cạnh với liên thông và loại đồ thị |
| Sau bóc lá mọi phần còn lại luôn là một vòng | Trên đồ thị tổng quát có thể còn nhiều chu trình và đường nối | Chỉ diễn giải một vòng khi đã có giả thiết tương ứng |
| Dùng mã bỏ hàng xóm previous với cạnh song song | Có thể bỏ cả cạnh vòng cần dùng | Bài có đa cạnh cần id và mô hình chu trình phù hợp |
| Bỏ cạnh đóng vòng khi tính perimeter | Cung còn lại bị tính sai | Cộng cả cạnh từ đỉnh cuối về đầu |
| Dùng số cạnh trên vòng thay tổng trọng số | Sai bài có trọng số khác nhau | Giữ tổng chi phí tích lũy |
| Lấy coordinate làm id duy nhất | Cạnh 0 có thể làm hai tọa độ bằng nhau | Phân biệt số hiệu đỉnh và tọa độ chi phí |
| Với mọi cặp đều đi lên hai gốc vòng | Tính thừa đường trong cùng một cây | Cùng root dùng LCA |
| LCA dùng treeDistance để so độ sâu | Trọng số 0 hoặc khác nhau phá ý nghĩa số bước cha | Depth theo số cạnh, tổng trọng số lưu riêng |
| Gọi LCA giữa hai cây khác root | Không có tổ tiên chung thật trong rừng | Phân loại truy vấn trước |
| BFS cộng trọng số trên đồ thị tổng quát | Đường phát hiện đầu không chắc rẻ nhất | Chỉ dùng tính duy nhất của đường cây hoặc thuật toán phù hợp |
| Cho phép cạnh âm nhưng vẫn dùng công thức ngắn nhất hữu hạn | Có thể tồn tại hành trình giảm không giới hạn | Xác định lại mô hình và xử lý cạnh âm |
| Nén SCC hay vùng không cầu thành chi phí 0 | Bỏ mất giá đi giữa các cửa | Giữ đúng dữ liệu nội bộ của mục tiêu |
| Cây của các khối là coi mọi khối giống cạnh đơn | Không thể tính giá một vòng theo hai điểm vào–ra | Lưu thông tin riêng cho từng loại khối |
| Có cấu trúc đẹp nên bỏ phân tích bộ nhớ | Bảng tổ tiên hoặc trạng thái vẫn có thể lớn | Tính mọi mảng phụ và số truy vấn |
| Dùng kết quả tiền xử lý sau khi đổi cạnh | Cấu trúc và khoảng cách có thể đã khác | Xây lại hoặc dùng cách duy trì phù hợp |

Với một đầu vào sai hợp đồng, mã có thể đi tới một trạng thái không tồn tại, chẳng hạn không tìm được đỉnh vòng hoặc không tìm được hàng xóm kế tiếp. Không dùng kết quả số từ lần chạy đó để suy ra thuật toán hỗ trợ đồ thị tổng quát. Muốn mở rộng phạm vi phải sửa mô hình và chứng minh trước.

## 15. Bộ ca tự kiểm thử cho lời giải một chu trình

Các ca trong bảng đều là đồ thị đơn, liên thông, có số cạnh bằng số đỉnh và trọng số không âm, trừ các ví dụ được ghi rõ là ngoài hợp đồng.

| Ca | Dữ liệu chính | Điều cần đối chiếu |
|---|---|---|
| Chỉ có tam giác | n=3, không nhánh cây | Mọi truy vấn dùng hai cung vòng |
| Một vòng dài | Mọi đỉnh có bậc 2 | Bóc lá không bỏ đỉnh nào, đi vòng đủ n đỉnh |
| Vòng có một nhánh dài | Nhiều đỉnh ngoài vòng trên một chuỗi | Bóc hết nhánh, không đệ quy sâu |
| Nhiều lá chung một đỉnh vòng | Một gốc có nhiều nhánh | Root được gán đúng, LCA có thể là gốc |
| Hai đỉnh cùng nhánh sâu | Một đỉnh là tổ tiên của đỉnh kia | LCA là một trong hai đỉnh |
| Hai nhánh chung cha dưới vòng | Như cặp 5,8 của ví dụ | Không bắt đi lên tận gốc vòng |
| Hai cây khác gốc | Như cặp 5,7 | Cộng hai đoạn cây và cung tốt nhất |
| Truy vấn đỉnh với chính nó | u=v trên vòng hoặc ngoài vòng | Luôn 0 |
| Vòng có cạnh 0 | Một số coordinate trùng nhau | Vẫn giữ đúng đỉnh và khoảng cách |
| Toàn trọng số 0 | Cả vòng và các cây đều 0 | Mọi khoảng cách 0, không chia cho chu vi |
| Cạnh trực tiếp trên vòng rất đắt | Cung còn lại có tổng rẻ hơn | Không mặc định đi theo cạnh trực tiếp |
| Cung ngắn qua cạnh đóng vòng | Hai tọa độ cách xa theo chiều liệt kê | Tính đúng perimeter-Delta |
| Đỉnh 1 không nằm trên vòng | Nhánh chứa số hiệu 1 | Tìm firstCycleVertex thay vì mặc định 1 |
| Tổng lớn | Nhiều cạnh trọng số 10^9 | Tổng vượt int nhưng đúng trong long long |
| Nhiều truy vấn lặp | Hỏi cùng cặp xen các cặp khác | Tiền xử lý không bị thay đổi bởi truy vấn |

### Ca chỉ có vòng và cạnh trực tiếp không tối ưu

Dữ liệu vào:

```text
3 4
1 2 10
2 3 1
3 1 1
1 2
2 1
1 3
2 2
```

Kết quả:

```text
2
2
1
0
```

Đi từ 1 tới 2 qua 3 có chi phí 2, rẻ hơn cạnh 1-2 giá 10. Khoảng cách đối xứng vì đồ thị vô hướng. Truy vấn cùng đỉnh cho 0.

### Ca cùng cây phải trừ phần chung

Trong ví dụ chính, root[5]=root[8]=2, treeDistance[5]=4, treeDistance[8]=9, LCA(5,8)=4 và treeDistance[4]=3.

Công thức đúng:

\[
4+9-2\cdot3=7.
\]

Chỉ cộng khoảng cách tới vòng cho 13, tính thừa cạnh 2-4 hai lần. Ca này làm lộ việc phép rút gọn chỉ giữ root và khoảng cách mà bỏ cấu trúc bên trong cây.

### Đối chiếu bằng Dijkstra trên đồ thị nhỏ

Một cách tham chiếu độc lập:

1. Tạo một chu trình đơn có k>=3 đỉnh.
2. Thêm từng đỉnh mới bằng đúng một cạnh tới một đỉnh đã có. Mỗi lần thêm giữ đồ thị liên thông một chu trình.
3. Gán trọng số nguyên không âm, có cả 0 và các giá trị khác nhau.
4. Chạy lời giải cấu trúc và Dijkstra tổng quát trên đồ thị gốc để so từng cặp được hỏi.

Với n nhỏ, có thể chạy Dijkstra từ mọi nguồn để so toàn bộ n^2 cặp, hoặc dùng Floyd–Warshall làm tham chiếu. Không yêu cầu hai cách dựng cùng đường cha, vì chỉ so khoảng cách tối ưu.

Có thể hoán vị nhãn đỉnh sau khi tạo để không phải lúc nào các đỉnh 1,2,3 cũng nằm trên vòng. Hoán vị thứ tự nhập cạnh và hai đầu cạnh vô hướng cũng không được làm đổi các đáp án tương ứng.

Cách tạo trên chắc chắn đúng hợp đồng. Nếu sinh m=n cạnh ngẫu nhiên mà không kiểm tra liên thông, một số dữ liệu có thể nằm ngoài phạm vi bài và gây hiểu nhầm khi đối chiếu.

### Kiểm tra các bất biến của cấu trúc

Sau bóc lá và dựng rừng:

- Tập onCycle không rỗng và có ít nhất ba đỉnh theo hợp đồng đồ thị đơn.
- Mỗi đỉnh vòng có đúng hai hàng xóm cũng trên vòng.
- Dãy cycle thăm mỗi đỉnh vòng đúng một lần rồi trở về đầu.
- Perimeter bằng tổng trọng số các cạnh vòng, mỗi cạnh đếm một lần.
- Mọi đỉnh có root hợp lệ và onCycle[root[u]] đúng.
- Với c trên vòng: root[c]=c, depth[c]=0, treeDistance[c]=0.
- Với u ngoài vòng, cha có cùng root, depth giảm đúng 1 khi về cha và treeDistance[u] bằng treeDistance[cha] cộng trọng số cạnh cha.

Coordinate không bắt buộc khác nhau khi có cạnh 0. TreeDistance cũng không bắt buộc tăng nghiêm ngặt theo depth. Không đưa các điều kiện sai này vào quá trình tự kiểm thử.

Với mọi truy vấn, khoảng cách không âm, đối xứng và bằng 0 khi hai đầu trùng. Các tính chất đó hỗ trợ bắt lỗi nhưng chưa đủ chứng minh tối ưu: một mã luôn trả 0 cũng thỏa nhiều tính chất đơn giản nhưng sai khi có đường chi phí dương.

### Dữ liệu ngoài hợp đồng dùng để nhận diện giới hạn

Các ví dụ sau dùng để xem lại lựa chọn thuật toán, không phải ca mà mã chính phải xử lý:

- Hai tam giác chung một đỉnh kèm một đỉnh cô lập: m=n nhưng không phải liên thông một chu trình.
- Hai chu trình nối bằng một đường: bóc lá có thể không bỏ gì nhưng phần còn lại không phải một vòng.
- Hai cạnh song song tạo vòng độ dài 2: cần id cạnh, không dùng nguyên phép bỏ hàng xóm previous.
- Một cạnh âm trong đồ thị vô hướng cho phép đi lại: khoảng cách hành trình có thể không bị chặn dưới.
- Các cạnh có hướng đi vào một vòng: không có hai cung tự do theo cả hai chiều như bài vô hướng.

Nếu đề mới chứa các tình huống đó, cần quay lại bước xác định cấu trúc và mục tiêu. Không coi việc thêm một nhánh if để tránh lỗi chỉ số là đã mở rộng lời giải đúng.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 16. Câu hỏi tự kiểm tra

### Câu 1. Vì sao số cạnh n-1 chưa đủ để nói đồ thị n đỉnh là cây?

Vì có thể không liên thông. Một vùng có chu trình có thể đi kèm những vùng cây hoặc đỉnh cô lập. Cần thêm điều kiện liên thông trong đồ thị vô hướng để kết luận cây.

### Câu 2. Vì sao đồ thị liên thông đơn có n cạnh tách thành một vòng và các cây?

Nó có đúng một cạnh ngoài cây khung, nên chỉ có một chu trình độc lập. Phần ngoài vòng không thể có chu trình khác hoặc nối vào hai điểm vòng, vì sẽ tạo thêm chu trình. Do đó các phần còn lại là cây gắn tại từng đỉnh vòng.

### Câu 3. Bóc lá có luôn tìm được các đỉnh của một chu trình duy nhất không?

Không trên đồ thị tổng quát. Nó có thể để lại nhiều chu trình và các đường nối giữa chúng. Chỉ với bảo đảm một chu trình như bài chính mới diễn giải phần còn lại là đúng một vòng.

### Câu 4. Hai đỉnh có cùng root thì vì sao không tính luôn khoảng cách của cả hai lên vòng?

Vì chúng có thể gặp nhau ở một tổ tiên dưới vòng. Phải trừ hai lần tổng từ gốc tới LCA để tránh đi thừa đoạn chung. Trong ví dụ 5,8, chúng gặp tại 4, không cần tới gốc vòng 2.

### Câu 5. Hai đỉnh khác root thì có thể nối qua các cây mà không đi trên vòng không?

Không theo cấu trúc một chu trình. Một đường nối ngoài vòng giữa hai cây gốc khác nhau sẽ kết hợp với vòng để tạo thêm chu trình, trái giả thiết.

### Câu 6. Tại sao dùng queue để cộng trọng số trong các cây mà không dùng Dijkstra?

Vì mỗi cây có duy nhất một đường từ gốc tới một đỉnh. Queue chỉ dựng cha và cộng theo đường duy nhất, không chọn ngắn nhất giữa nhiều đường có trọng số cạnh tranh.

### Câu 7. Coordinate bằng nhau có nghĩa hai đỉnh vòng là cùng một đỉnh không?

Không. Các cạnh 0 có thể làm nhiều đỉnh có cùng tổng chi phí tích lũy. Coordinate biểu diễn chi phí, còn số hiệu đỉnh mới phân biệt vị trí trong cấu trúc.

### Câu 8. Vì sao depth và treeDistance phải là hai mảng khác nhau?

Depth là số bước cha, dùng để tìm LCA. TreeDistance là tổng trọng số, dùng để tính chi phí. Trọng số khác nhau hoặc bằng 0 làm hai đại lượng không thay thế nhau được.

### Câu 9. Nén SCC thành DAG có giữ ngay khoảng cách ngắn nhất không?

Không nói chung. Nó giữ quan hệ tới được giữa các thành phần, nhưng chi phí đi giữa cửa vào và cửa ra trong một SCC có thể bị mất. Cần thông tin nội bộ phù hợp với mục tiêu.

### Câu 10. Cấu trúc vòng kèm nhánh trong đồ thị hàm có dùng cùng công thức hai cung không?

Không. Các cạnh có hướng theo hàm, nên chỉ một chiều vòng được phép và nhiều đỉnh trong nhánh không thể đi tới ngược chiều. Phải dùng đúng hướng và loại truy vấn.

### Câu 11. Vì sao không cần lưu khoảng cách mọi cặp sau phép rút gọn?

Vì khoảng cách được ghép từ tổng trong cây, LCA và hai cung vòng. Chỉ cần O(n log n) dữ liệu, mỗi truy vấn O(log n) theo cận chung, thay vì giữ ma trận O(n^2).

### Câu 12. Khi nào phải tính lại dữ liệu đã tiền xử lý?

Khi cạnh hoặc trọng số thay đổi mà các tổng hay cách chia cấu trúc không còn đúng. Có thể giữ một phần dữ liệu nếu chứng minh nó chưa bị ảnh hưởng, nhưng không mặc định mọi mảng tự cập nhật theo đồ thị.

Khai thác cấu trúc đặc biệt là giữ lại đúng phần khó của câu hỏi trong một mô hình nhỏ hơn hoặc dễ xử lý hơn. Với một chu trình và các cây, đường đi được mô tả bằng LCA cùng hai cung vòng. Với cấu trúc khác, cần xác định lại phần biên và dữ liệu nội bộ, rồi chứng minh công thức ghép trước khi dùng lợi ích về thời gian và bộ nhớ của phép rút gọn.