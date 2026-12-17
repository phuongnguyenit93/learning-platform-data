# Sử dụng Bellman-Ford và phát hiện ảnh hưởng của chu trình âm

## 1. Không phải đỉnh nào cũng có một khoảng cách ngắn nhất hữu hạn

Cho đồ thị có hướng \(G=(V,E)\), mỗi cạnh có trọng số có thể âm, và một nguồn \(s\). Ta cần phân loại từng đỉnh \(v\) theo một trong ba trạng thái:

1. **Không tới được:** không có đường đi từ \(s\) đến \(v\).
2. **Có khoảng cách nhỏ nhất hữu hạn:** tồn tại một giá trị tối ưu cụ thể.
3. **Bị ảnh hưởng bởi chu trình âm:** có thể tạo các hành trình từ \(s\) đến \(v\) với tổng trọng số nhỏ tùy ý; không có giá trị nhỏ nhất hữu hạn.

Bellman-Ford không chỉ là một cách tìm đường đi khi có cạnh âm. Nó còn giúp nhận ra trường hợp thứ ba, vốn dễ bị nhầm với một khoảng cách âm thông thường.

Ví dụ:

~~~text
s --(2)--> a --(-5)--> b
            ^          |
            |---(1)----|
                       |
                      (4)
                       v
                       t
~~~

Chu trình \(a\to b\to a\) có tổng trọng số:

\[
-5+1=-4.
\]

Từ \(s\), đi tới chu trình, lặp nó \(k\) lần rồi đi tới \(t\). Mỗi lần lặp làm tổng giảm thêm \(4\). Khi \(k\) tăng không giới hạn, tổng đi tới \(t\) giảm không có cận dưới.

Điều này không có nghĩa đáp án là một số nguyên âm rất lớn nào đó. Kết luận đúng là **không có khoảng cách ngắn nhất hữu hạn đến \(t\)**.

Trong bài học này, ta biểu diễn ba trạng thái đầu ra bằng:

- `UNREACHABLE`: không tới được.
- Một số nguyên: khoảng cách hữu hạn.
- `-INF`: bị ảnh hưởng bởi chu trình âm.

Các ký hiệu này là quy ước của ví dụ. Khi nộp bài, phải dùng đúng định dạng mà đề yêu cầu.

## 2. Cạnh âm, chu trình âm và mô hình hành trình

### 2.1. Một cạnh âm chưa gây ra vấn đề không bị chặn

Ví dụ chỉ có:

~~~text
0 --(-3)--> 1 --(5)--> 2
~~~

Khoảng cách từ \(0\) đến \(1\) là \(-3\), đến \(2\) là \(2\). Đồ thị không có chu trình nên không thể lặp một đoạn để giảm tổng vô hạn.

Bellman-Ford xử lý bình thường các khoảng cách âm hữu hạn. Không được đánh dấu một đỉnh là `-INF` chỉ vì `dist[v] < 0`.

### 2.2. Chu trình âm là tổng của cả vòng nhỏ hơn \(0\)

Một chu trình có hướng:

\[
v_0\to v_1\to\cdots\to v_k=v_0
\]

là chu trình âm nếu:

\[
\sum_{i=0}^{k-1}w(v_i,v_{i+1})<0.
\]

Chu trình có cạnh âm nhưng tổng bằng \(0\) hoặc dương không phải chu trình âm.

Ví dụ hai cạnh có trọng số \(-5\) và \(7\) tạo chu trình tổng \(2\); lặp chu trình làm đường dài hơn về chi phí, không tạo tổng nhỏ tùy ý.

Một khuyên trọng số âm là chu trình âm dài \(1\). Cạnh song song được xem là các lựa chọn cạnh riêng, không được tự gộp trọng số của chúng.

### 2.3. Tại sao được lặp chu trình?

Bài toán đường đi ngắn nhất thường cho phép xét các hành trình có thể đi lại qua đỉnh hoặc cạnh. Khi không có chu trình âm liên quan, một nghiệm tối ưu luôn có thể chọn không lặp đỉnh. Khi có chu trình âm, chính khả năng lặp làm bài toán không bị chặn dưới.

Nếu đề buộc tìm một đường đi đơn, tức không được lặp đỉnh, đó là một bài toán khác. Không diễn giải kết quả phát hiện chu trình âm của Bellman-Ford như lời giải tổng quát cho bài đường đi đơn có trọng số âm.

### 2.4. Đồ thị vô hướng có cạnh âm cần được hiểu cẩn thận

Một cạnh vô hướng trọng số \(w<0\), khi mô hình bằng hai cung:

~~~text
u --(w)--> v
v --(w)--> u
~~~

cho phép đi \(u\to v\to u\) với tổng \(2w<0\). Trong mô hình hành trình cho phép đi lại cạnh, đây đã là một vòng âm có thể lặp.

Vì vậy, bài đường đi ngắn nhất vô hướng có cạnh âm thường có tình huống không bị chặn ngay trong thành phần tới được chứa cạnh đó.

Nếu đề cấm dùng lại cùng một cạnh hoặc áp đặt quy tắc riêng, phải mô hình hóa theo đúng quy tắc ấy. Chương trình trong bài học dùng **đồ thị có hướng**, không tự thêm cung ngược.

## 3. Khi nào một chu trình âm ảnh hưởng tới một đỉnh?

Một đỉnh \(v\) bị ảnh hưởng bởi chu trình âm khi và chỉ khi tồn tại chu trình âm \(C\) sao cho:

\[
s\leadsto C
\quad\text{và}\quad
C\leadsto v.
\]

Ký hiệu \(\leadsto\) nghĩa là tồn tại một đường đi có hướng.

Hai điều kiện đều cần thiết:

- Nguồn phải đi tới được chu trình để có thể khai thác nó.
- Từ chu trình phải đi tới được đỉnh đang hỏi để mang chi phí đã giảm tới đỉnh đó.

### 3.1. Chu trình âm ở thành phần không tới được

~~~text
0 --(3)--> 1

2 --(-4)--> 3
^          |
|---(1)----|
~~~

Nguồn là \(0\). Chu trình trên \(2,3\) có tổng \(-3\), nhưng nguồn không đi tới được nó.

Kết quả từ nguồn \(0\):

~~~text
0: 0
1: 3
2: UNREACHABLE
3: UNREACHABLE
~~~

Không được báo toàn bộ bài toán “không có đáp án” chỉ vì tìm thấy một chu trình âm ở đâu đó trong đồ thị.

### 3.2. Tới được chu trình nhưng chu trình không tới được đích

~~~text
s --(2)--> t
|
(1)
v
a --(-3)--> b
^          |
|---(1)----|
~~~

Từ \(s\) tới được chu trình âm trên \(a,b\), nhưng không có đường từ nó tới \(t\). Vì vậy:

- \(a,b\) bị ảnh hưởng.
- Khoảng cách tới \(t\) vẫn hữu hạn, bằng \(2\).
- Khoảng cách tới \(s\) vẫn có thể bằng \(0\) nếu chu trình không quay lại được \(s\).

Ảnh hưởng lan theo **chiều đi ra từ chu trình**, không lan ngược về mọi đỉnh có thể đi tới chu trình.

### 3.3. Một đường hữu hạn vẫn có thể tồn tại nhưng không còn tối ưu

Nếu có cạnh trực tiếp từ \(s\) đến \(t\) chi phí \(10\), đồng thời có một chu trình âm tới được từ \(s\) và từ đó tới được \(t\), thì đường trực tiếp vẫn tồn tại.

Nhưng ta có thể đi vòng âm đủ nhiều lần để tạo hành trình đến \(t\) rẻ hơn \(10\), rồi rẻ hơn mọi ngưỡng hữu hạn khác. Có một đường hữu hạn không đồng nghĩa có khoảng cách nhỏ nhất hữu hạn.

## 4. Relax: phép cập nhật cốt lõi của Bellman-Ford

Với cạnh có hướng \((u,v,w)\), nếu đã biết một hành trình đến \(u\) có chi phí `dist[u]`, nối thêm cạnh này tạo hành trình đến \(v\) có chi phí:

\[
\operatorname{dist}[u]+w.
\]

Nếu rẻ hơn giá trị hiện tại:

~~~cpp
if (dist[u] != INF && dist[u] + w < dist[v]) {
    dist[v] = dist[u] + w;
}
~~~

Đây là phép **relax**.

Dùng danh sách cạnh:

~~~cpp
struct Edge {
    int from;
    int to;
    long long weight;
};

vector<Edge> edges;
~~~

Một lượt Bellman-Ford quét toàn bộ danh sách cạnh và thử relax từng cạnh.

Khởi tạo:

~~~cpp
vector<long long> dist(n, INF);
dist[s] = 0;
~~~

`INF` ở đây là giá trị đánh dấu chưa tới được, không phải một số để đem cộng với trọng số cạnh.

### 4.1. Luôn kiểm tra đỉnh đầu cạnh đã tới được

Không viết:

~~~cpp
if (dist[u] + w < dist[v]) {
    // ...
}
~~~

mà bỏ kiểm tra `dist[u] != INF`.

Nếu `dist[u]` là số đánh dấu rất lớn và `w` âm, phép cộng có thể tạo một số nhỏ hơn `INF`. Chương trình sẽ biến một đỉnh không tới được thành có khoảng cách giả. Ngoài ra, cộng vào một giá trị sát giới hạn kiểu số có thể gây tràn.

### 4.2. Bellman-Ford không chốt đỉnh theo thứ tự khoảng cách

Dijkstra dựa vào tính không âm của trọng số để chốt đỉnh có khoảng cách tạm nhỏ nhất. Với cạnh âm, một đường xuất hiện sau có thể làm giảm khoảng cách của đỉnh tưởng đã hoàn tất.

Bellman-Ford tránh quy tắc chốt đó. Nó tiếp tục xét các cạnh qua nhiều lượt, để các cải thiện lan qua đồ thị.

Đổi cấu trúc hàng đợi ưu tiên không tự sửa được Dijkstra nếu vẫn giữ giả thiết chốt đỉnh không phù hợp với cạnh âm.

## 5. Vì sao cần \(n-1\) lượt?

### 5.1. Nếu không có ảnh hưởng chu trình âm, có thể chọn đường không lặp đỉnh

Xét một đỉnh có khoảng cách tối ưu hữu hạn. Nếu một hành trình đến nó lặp đỉnh, phần giữa hai lần xuất hiện là một đoạn khép kín.

Nếu có một đoạn khép kín tổng âm trên hành trình từ nguồn đến đỉnh này, nó chứa lợi ích âm có thể lặp, khiến khoảng cách không hữu hạn. Vì đang xét đỉnh có khoảng cách hữu hạn, các vòng lặp cần loại không tạo lợi ích âm.

Bỏ các vòng có tổng không âm không làm chi phí tăng. Do đó có thể chọn một đường tối ưu không lặp đỉnh, dùng tối đa \(n-1\) cạnh.

### 5.2. Mỗi lượt bảo đảm lan thêm ít nhất một cạnh

Sau \(k\) lượt quét, Bellman-Ford đã xét đủ để khoảng cách không lớn hơn chi phí của bất kỳ đường nào dùng tối đa \(k\) cạnh.

Giải thích theo đường:

\[
s=v_0\to v_1\to\cdots\to v_k.
\]

Sau lượt thứ nhất, cạnh đầu đã có thể truyền giá trị từ nguồn. Sau lượt thứ hai, hai cạnh đầu đã có thể truyền đủ, v.v.

Vì một đường tối ưu hữu hạn có tối đa \(n-1\) cạnh, sau \(n-1\) lượt, khoảng cách hữu hạn của mọi đỉnh không bị ảnh hưởng đã đúng.

### 5.3. Cập nhật tại chỗ có thể lan nhiều cạnh trong một lượt

Nếu danh sách cạnh theo thứ tự:

~~~text
0 -> 1
1 -> 2
2 -> 3
~~~

thì một lượt quét cập nhật tại chỗ có thể truyền từ \(0\) tới \(3\) ngay.

Nếu danh sách đảo ngược, có thể cần ba lượt.

Vì vậy, với cài đặt cập nhật trực tiếp vào một mảng `dist`, không nói rằng “sau lượt \(k\), mảng chỉ chứa kết quả dùng tối đa \(k\) cạnh”. Đó là mô tả chính xác hơn cho phiên bản dùng hai mảng cũ/mới.

Bất biến cần dùng cho bản cập nhật tại chỗ là:

- Mọi giá trị hữu hạn được gán đều là chi phí của một hành trình thật.
- Sau \(k\) lượt, mọi đường dùng tối đa \(k\) cạnh đã có đủ cơ hội truyền cải thiện tới đích.
- Một lượt có thể làm được nhiều hơn yêu cầu tối thiểu đó.

Nhờ vậy, cùng cận \(n-1\) vẫn đúng mà không phụ thuộc thứ tự cạnh.

## 6. Dừng sớm khi không có cải thiện

Trong mỗi lượt, giữ một cờ:

~~~cpp
bool changed = false;
for (const Edge& e : edges) {
    if (dist[e.from] == INF) {
        continue;
    }
    long long candidate = dist[e.from] + e.weight;
    if (candidate < dist[e.to]) {
        dist[e.to] = candidate;
        changed = true;
    }
}
if (!changed) {
    break;
}
~~~

Nếu một lượt đầy đủ không thay đổi gì, mảng khoảng cách đã là điểm bất động của các phép relax: chạy thêm cùng các cạnh cũng không thể tạo thay đổi.

Điều này cho phép dừng trước \(n-1\) lượt. Nhưng:

- Không có bảo đảm mỗi dữ liệu đều dừng sớm.
- Độ phức tạp xấu nhất vẫn phải tính đủ số lượt.
- Điều kiện chỉ đúng sau khi quét **toàn bộ** danh sách cạnh, không phải vừa gặp một cạnh không cải thiện.
- Chu trình âm không tới được từ nguồn không ngăn việc dừng sớm cho bài một nguồn.

Nếu có chu trình âm tới được, không thể đạt một mảng hữu hạn ổn định trên mọi đỉnh của chu trình. Cộng các bất đẳng thức “không cạnh nào relax được” quanh chu trình sẽ mâu thuẫn với tổng trọng số âm.

## 7. Lượt kiểm tra bổ sung: phát hiện hạt giống ảnh hưởng

Sau tối đa \(n-1\) lượt relax, quét thêm một lần các cạnh.

Trong bài học này, lượt kiểm tra **không thay đổi `dist`**. Ta chỉ lấy các đỉnh cuối cạnh có thể được cải thiện:

\[
S=
\left\{
v:\exists (u,v,w)\in E,\ 
\operatorname{dist}[u]\ne\mathrm{INF},\
\operatorname{dist}[u]+w<\operatorname{dist}[v]
\right\}.
\]

Gọi \(S\) là tập hạt giống.

~~~cpp
vector<char> affected(n, false);
queue<int> q;

for (const Edge& e : edges) {
    if (dist[e.from] == INF) {
        continue;
    }
    if (dist[e.from] + e.weight < dist[e.to]) {
        if (!affected[e.to]) {
            affected[e.to] = true;
            q.push(e.to);
        }
    }
}
~~~

Nếu \(S\) không rỗng, tồn tại chu trình âm tới được từ nguồn. Nhưng \(S\) chưa nhất thiết chứa mọi đỉnh bị ảnh hưởng.

### 7.1. Vì sao một cạnh còn cải thiện chứng minh có chu trình âm liên quan?

Giả sử cạnh \((u,v,w)\) thỏa:

\[
\operatorname{dist}[u]+w<\operatorname{dist}[v].
\]

Nếu \(v\) có khoảng cách tối ưu hữu hạn, một đường tối ưu không lặp đỉnh đã được xử lý đủ sau \(n-1\) lượt, nên `dist[v]` phải bằng tối ưu.

Mặt khác, `dist[u] + w` là chi phí của một hành trình thật từ nguồn đến \(v\). Nó không thể nhỏ hơn giá trị tối ưu hữu hạn.

Mâu thuẫn cho thấy \(v\) không có tối ưu hữu hạn. Vì đã có hành trình tới \(v\), trường hợp còn lại là \(v\) bị ảnh hưởng bởi một chu trình âm tới được từ nguồn.

Do đó, mọi hạt giống đều là một đỉnh cần đánh dấu `-INF`.

### 7.2. Vì sao mỗi chu trình âm tới được cung cấp ít nhất một hạt giống?

Sau \(n-1\) lượt, mọi đỉnh tới được từ nguồn đã nhận một giá trị hữu hạn, dù giá trị có thể chưa ổn định nếu có chu trình âm.

Xét một chu trình âm tới được. Nếu không cạnh nào trên chu trình còn relax được, với mỗi cạnh ta có:

\[
\operatorname{dist}[v]\le\operatorname{dist}[u]+w(u,v).
\]

Cộng các bất đẳng thức quanh chu trình, các giá trị khoảng cách triệt tiêu hai vế, thu được:

\[
0\le \sum w.
\]

Điều này trái với tổng trọng số âm.

Vì vậy, ít nhất một cạnh trên mỗi chu trình âm tới được còn relax được, và đỉnh cuối của cạnh đó nằm trong tập hạt giống.

Lập luận cũng áp dụng cho \(n=1\): không có lượt relax ban đầu, nhưng một khuyên âm tại nguồn được phát hiện ngay trong lượt kiểm tra.

### 7.3. Không gọi các hạt giống là “toàn bộ đỉnh trên chu trình âm”

Một hạt giống có thể nằm ngay trên chu trình, cũng có thể nằm ở phần đi ra sau chu trình, tùy trạng thái khoảng cách và thứ tự cạnh.

Mục tiêu của tập \(S\) là cung cấp điểm bắt đầu để lan ảnh hưởng. Không suy ra rằng:

- Mọi hạt giống đều nằm trên một chu trình.
- Mọi đỉnh trên chu trình đều xuất hiện trong tập \(S\).
- Chỉ các hạt giống mới phải in `-INF`.

Muốn dựng một chu trình âm cụ thể cần thêm thao tác và dữ liệu cha; không chỉ lấy một hạt giống rồi tự coi nó là chu trình.

## 8. Lan ảnh hưởng bằng BFS hoặc DFS

Nếu một đỉnh \(u\) có thể đạt chi phí nhỏ tùy ý, và có cạnh `u -> v` trọng số hữu hạn \(w\), thì \(v\) cũng có thể đạt chi phí nhỏ tùy ý.

Với mọi ngưỡng \(M\), chọn một hành trình đến \(u\) có chi phí nhỏ hơn \(M-w\), rồi đi thêm cạnh đến \(v\). Tổng chi phí sẽ nhỏ hơn \(M\).

Vì vậy, từ toàn bộ hạt giống, duyệt theo các cạnh **đi ra**:

~~~cpp
while (!q.empty()) {
    int u = q.front();
    q.pop();

    for (int v : adj[u]) {
        if (!affected[v]) {
            affected[v] = true;
            q.push(v);
        }
    }
}
~~~

`adj[u]` chỉ cần lưu đỉnh cuối của các cạnh đi ra; trọng số không cần dùng trong bước lan này. Mỗi nguồn hạt giống được đánh dấu trước khi đưa vào hàng đợi để tránh thêm lặp.

### 8.1. Tại sao kết quả đánh dấu là chính xác?

Có hai chiều:

- Mọi hạt giống bị ảnh hưởng thật. Mọi đỉnh đi tới được từ nó cũng bị ảnh hưởng, nên bước lan không đánh dấu nhầm.
- Mỗi chu trình âm tới được có ít nhất một hạt giống ngay trên nó. Duyệt từ hạt giống đi hết chu trình rồi đến mọi hậu duệ có hướng của chu trình, nên không bỏ sót đỉnh bị ảnh hưởng.

Do đó:

\[
\operatorname{affected}[v]=\text{true}
\iff
\exists C\text{ âm}:\ s\leadsto C\leadsto v.
\]

### 8.2. Không lan ngược về nguồn

Nếu nguồn chỉ có đường đi vào một chu trình âm nhưng chu trình không quay lại nguồn, nguồn không bị ảnh hưởng. Lan theo các cạnh ngược sẽ đánh dấu sai các đỉnh chỉ đứng trước chu trình.

Đồ thị đảo vẫn hữu ích cho câu hỏi “đỉnh nào đi tới được một đích”, nhưng đó là một phép duyệt khác. Khi đánh dấu các đỉnh có khoảng cách \(-\infty\) từ nguồn, dùng cạnh gốc đi ra.

### 8.3. Không chỉ quét thêm đúng một lần rồi in kết quả

Sau \(n-1\) lượt, lượt kiểm tra có thể chỉ tìm thấy một vài đỉnh của chu trình. Một nhánh dài phía sau chu trình có thể chưa xuất hiện trực tiếp trong các điều kiện còn cải thiện.

BFS hoặc DFS thực hiện phần bắc cầu cần thiết tới mọi đỉnh phía sau. Chỉ đánh dấu các đỉnh relax được ở lượt bổ sung thường là một lời giải thiếu.

## 9. Ví dụ đầy đủ có cả ba trạng thái

Nguồn \(0\), tám đỉnh từ \(0\) đến \(7\), các cạnh:

~~~text
0 -> 1, trọng số 4
1 -> 2, trọng số 1
2 -> 1, trọng số -3
2 -> 3, trọng số 2
0 -> 4, trọng số 7
4 -> 5, trọng số -2
6 -> 7, trọng số -2
7 -> 6, trọng số 1
~~~

Phân tích:

- Chu trình \(1\to2\to1\) có tổng \(1-3=-2\), tới được từ nguồn.
- Từ chu trình đó có cạnh tới \(3\), nên \(1,2,3\) đều bị ảnh hưởng.
- Không có đường từ chu trình về \(0\), nên khoảng cách tới \(0\) là \(0\).
- Nhánh \(0\to4\to5\) không đi qua và không nhận ảnh hưởng từ chu trình: khoảng cách lần lượt là \(7\) và \(5\).
- Chu trình \(6\to7\to6\) có tổng \(-1\), nhưng không tới được từ \(0\). Hai đỉnh này vẫn là không tới được, không phải `-INF` từ nguồn \(0\).

Kết quả:

| Đỉnh | Kết quả |
|---:|---|
| \(0\) | \(0\) |
| \(1\) | `-INF` |
| \(2\) | `-INF` |
| \(3\) | `-INF` |
| \(4\) | \(7\) |
| \(5\) | \(5\) |
| \(6\) | `UNREACHABLE` |
| \(7\) | `UNREACHABLE` |

Nếu câu hỏi chỉ quan tâm đích \(5\), đáp án vẫn là \(5\). Nếu chỉ quan tâm đích \(3\), không có tối ưu hữu hạn.

## 10. Chương trình C++17 phân loại mọi đỉnh

### 10.1. Đầu vào và ràng buộc minh họa

~~~text
n m s
u1 v1 w1
...
um vm wm
~~~

Quy ước:

- Đồ thị có hướng.
- \(1\le n\le2\,500\).
- \(0\le m\le5\,000\).
- \(-10^9\le w_i\le10^9\).
- Đỉnh đánh số từ \(0\) đến \(n-1\).
- Đầu vào hợp lệ.
- Có thể có khuyên và cạnh song song.

Các ràng buộc này được chọn để số lượt xét cạnh \(O(nm)\) có thể phù hợp cho một bài thi thông thường; thời gian cụ thể còn phụ thuộc giới hạn của đề và môi trường chấm.

Mỗi dòng đầu ra tương ứng một đỉnh từ \(0\) đến \(n-1\):

- `UNREACHABLE` nếu không có đường từ nguồn.
- `-INF` nếu bị ảnh hưởng bởi chu trình âm.
- Khoảng cách nguyên hữu hạn trong các trường hợp còn lại.

### 10.2. Mã nguồn

~~~cpp
#include <iostream>
#include <queue>
#include <vector>
using namespace std;

struct Edge {
    int from;
    int to;
    long long weight;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, s;
    cin >> n >> m >> s;

    vector<Edge> edges;
    edges.reserve(m);
    vector<vector<int>> adj(n);

    for (int i = 0; i < m; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        edges.push_back({u, v, w});
        adj[u].push_back(v);
    }

    const long long INF = 4'000'000'000'000'000'000LL;
    vector<long long> dist(n, INF);
    dist[s] = 0;

    // Tối đa n - 1 lượt relax.
    for (int pass = 0; pass < n - 1; ++pass) {
        bool changed = false;

        for (const Edge& e : edges) {
            if (dist[e.from] == INF) {
                continue;
            }

            long long candidate = dist[e.from] + e.weight;
            if (candidate < dist[e.to]) {
                dist[e.to] = candidate;
                changed = true;
            }
        }

        if (!changed) {
            break;
        }
    }

    // Lượt kiểm tra này chỉ đọc dist, không sửa dist.
    vector<char> affected(n, false);
    queue<int> q;

    for (const Edge& e : edges) {
        if (dist[e.from] == INF) {
            continue;
        }

        long long candidate = dist[e.from] + e.weight;
        if (candidate < dist[e.to] && !affected[e.to]) {
            affected[e.to] = true;
            q.push(e.to);
        }
    }

    // Lan ảnh hưởng theo các cung gốc đi ra.
    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int v : adj[u]) {
            if (!affected[v]) {
                affected[v] = true;
                q.push(v);
            }
        }
    }

    for (int v = 0; v < n; ++v) {
        if (dist[v] == INF) {
            cout << "UNREACHABLE\n";
        } else if (affected[v]) {
            cout << "-INF\n";
        } else {
            cout << dist[v] << '\n';
        }
    }

    return 0;
}
~~~

Các vai trò dữ liệu được tách rõ:

- `edges` phục vụ các lượt Bellman-Ford.
- `adj` phục vụ bước lan ảnh hưởng.
- `dist` chứa số tạm hoặc số tối ưu hữu hạn.
- `affected` chứa kết luận không bị chặn dưới.

Không gán `dist[v]` thành một số âm đặc biệt rồi tiếp tục cộng trọng số từ số đó. Cờ riêng tránh nhầm giữa một khoảng cách âm hữu hạn và trạng thái `-INF`.

### 10.3. Đầu vào cho ví dụ ở mục 9

~~~text
8 8 0
0 1 4
1 2 1
2 1 -3
2 3 2
0 4 7
4 5 -2
6 7 -2
7 6 1
~~~

Đầu ra:

~~~text
0
-INF
-INF
-INF
7
5
UNREACHABLE
UNREACHABLE
~~~

Việc đảo thứ tự các dòng cạnh có thể thay đổi những giá trị tạm trong quá trình relax hoặc tập hạt giống trực tiếp. Kết quả phân loại cuối cùng và các khoảng cách hữu hạn phải giữ nguyên.

## 11. Chọn kiểu số và tránh tràn một cách có căn cứ

### 11.1. Không chỉ tính giới hạn của khoảng cách tối ưu hữu hạn

Nếu \(|w|\le W\), một khoảng cách tối ưu hữu hạn có thể biểu diễn bằng đường không lặp đỉnh nên độ lớn không vượt:

\[
(n-1)W.
\]

Nhưng khi có chu trình âm, Bellman-Ford vẫn giảm các giá trị tạm qua nhiều lượt. Với cập nhật tại chỗ, một lượt có thể lan qua nhiều cạnh, nên giá trị tạm có thể nhỏ hơn đáng kể cận \(-(n-1)W\).

Vì vậy, cận kiểu số phải xét cả quá trình thuật toán, không chỉ đáp án hữu hạn cuối cùng.

### 11.2. Cận an toàn cho chương trình mẫu

Mỗi giá trị hữu hạn được tạo bằng cách lấy một giá trị đã có rồi nối thêm một cạnh. Trong quá trình quét tuần tự, chiều dài của một hành trình làm chứng tăng tối đa một sau một phép relax.

Có tối đa \((n-1)m\) lần xét cạnh trong các lượt cập nhật. Vì vậy có thể lấy cận thô cho số cạnh của hành trình làm chứng không vượt \((n-1)m\). Một phép tính ứng viên trong lượt kiểm tra nối thêm tối đa một cạnh.

Với \(n\le2\,500\), \(m\le5\,000\), \(W\le10^9\), một cận dư an toàn cho độ lớn số đang tính là khoảng:

\[
nmW\le
2\,500\cdot5\,000\cdot10^9
=
1{,}25\cdot10^{16}.
\]

Khi \(m=0\), không có phép cộng trọng số nào cần xét.

Cận này nhỏ hơn nhiều so với:

- `INF = 4 * 10^18` dùng trong mã.
- Giới hạn của số nguyên có dấu 64 bit, khoảng \(9{,}22\cdot10^{18}\).

Do đó, với đúng ràng buộc minh họa, phép `dist[u] + w` an toàn sau kiểm tra `dist[u] != INF`.

Không mang nguyên hằng số và lập luận này sang một đề có \(n,m,W\) khác mà không tính lại.

### 11.3. Vì sao không dùng `LLONG_MAX` rồi cộng trực tiếp?

Nếu dùng giá trị lớn nhất của kiểu số làm đánh dấu và cộng vào nó, chương trình có thể tràn. Tràn số nguyên có dấu trong C++ không phải một cơ chế bão hòa tin cậy.

Giữ kiểm tra nguồn cạnh đã tới được là bắt buộc. Nếu các khoảng cách thật cũng có thể gần giới hạn kiểu số, cần:

- Dùng kiểu tính trung gian rộng hơn nếu môi trường hỗ trợ.
- Hoặc kiểm tra giới hạn trước khi cộng.
- Hoặc chứng minh một cận nhỏ hơn rồi chọn cách biểu diễn phù hợp.

Chỉ kiểm tra sau khi phép cộng đã tràn là quá muộn.

### 11.4. Cẩn thận với việc chặn giá trị xuống một ngưỡng âm

Một mẹo đôi khi gặp là:

~~~cpp
dist[v] = max(NEG_LIMIT, candidate);
~~~

Nếu giá trị đã chạm `NEG_LIMIT`, các lượt sau có thể không còn thấy sự giảm, dù chu trình âm vẫn đang tồn tại về mặt toán học. Nếu phép phát hiện dựa vào “còn giảm hay không”, việc bão hòa không được chứng minh có thể che mất dấu hiệu cần tìm.

Chương trình mẫu không bão hòa; nó dùng một cận số đủ rộng cho toàn bộ số lượt.

Nếu một đề đòi hỏi xử lý vượt cận 64 bit, cần thiết kế phép tính và tiêu chuẩn phát hiện nhất quán. Không dùng một ngưỡng tùy ý rồi suy ra thuật toán vẫn đúng.

## 12. Ba câu hỏi khác nhau về chu trình âm

### 12.1. Có chu trình âm tới được từ một nguồn không?

Khởi tạo:

~~~cpp
dist[s] = 0;
// Các đỉnh khác là INF.
~~~

Sau \(n-1\) lượt, chỉ xét cạnh có `dist[u] != INF` trong lượt kiểm tra.

Chu trình âm ở nơi không tới được từ `s` không được báo cho câu hỏi này.

### 12.2. Có chu trình âm ở bất kỳ đâu trong đồ thị không?

Có thể thêm một siêu nguồn nối đến mọi đỉnh bằng cạnh trọng số \(0\). Một cách cài đặt tương đương là khởi tạo:

~~~cpp
vector<long long> dist(n, 0);
~~~

rồi chạy Bellman-Ford trên danh sách cạnh gốc.

Mọi đỉnh đều được coi là tới được từ siêu nguồn. Một cạnh còn relax sau \(n-1\) lượt trên \(n\) đỉnh gốc chứng minh có chu trình âm ở đâu đó.

Cách khởi tạo này phục vụ phát hiện toàn cục. Nó không trả về khoảng cách từ một nguồn gốc cụ thể. Nếu bài hỏi từ nguồn \(s\), khởi tạo mọi đỉnh bằng \(0\) sẽ làm mất ý nghĩa của câu hỏi.

### 12.3. Đích \(t\) có bị ảnh hưởng không?

Sau khi phân loại bằng chương trình mẫu:

- `dist[t] == INF`: không có đường từ \(s\) đến \(t\).
- `affected[t] == true`: không có tối ưu hữu hạn đến \(t\).
- Còn lại: `dist[t]` là đáp án hữu hạn.

Không thay bằng điều kiện “có bất kỳ chu trình âm tới được từ \(s\)” nếu đề chỉ hỏi một đích.

Một cách nhìn tương đương là cần tìm chu trình âm trong phần đồ thị gồm các đỉnh vừa tới được từ \(s\), vừa có thể đi tới \(t\). Để xác định điều kiện thứ hai, có thể duyệt từ \(t\) trên đồ thị đảo. Tuy nhiên, sau khi đã lan `affected` tới mọi đỉnh, chỉ cần đọc `affected[t]`.

## 13. Nếu cần in một chu trình âm cụ thể

Phân loại các đỉnh bị ảnh hưởng và dựng một chu trình âm là hai công việc khác nhau.

Lượt kiểm tra ở chương trình mẫu chỉ đọc `dist` để lấy hạt giống. Nó không lưu dữ liệu cha đủ cho việc dựng một chu trình. Đừng chọn một hạt giống rồi lần qua một mảng cha chưa được cập nhật tương ứng.

### 13.1. Cách thông dụng: relax đủ \(n\) lượt và lưu cạnh trước

Trong một lần chạy riêng:

1. Khởi tạo từ nguồn như bình thường.
2. Khi relax cạnh \(u\to v\), lưu mã cạnh đó vào `predEdge[v]`.
3. Trong mỗi lượt, ghi lại một đỉnh được cập nhật cuối cùng.
4. Nếu lượt thứ \(n\) không có cập nhật, không có chu trình âm tới được từ nguồn.
5. Nếu có đỉnh `x` được cập nhật ở lượt thứ \(n\), lần ngược theo cạnh trước \(n\) lần.
6. Điểm thu được nằm trên một chu trình của quan hệ trước.
7. Tiếp tục lần ngược đến khi quay lại điểm đó, rồi đảo thứ tự để có chiều đi của chu trình.

Vì sao đi ngược \(n\) lần? Đỉnh cập nhật cuối có thể nằm sau chu trình, trên một nhánh đi ra. Lần đủ \(n\) bước loại bỏ đoạn đuôi và đi vào phần lặp.

### 13.2. Lưu mã cạnh thay vì chỉ đỉnh cha

Trong đa đồ thị, có thể có nhiều cạnh cùng từ \(u\) tới \(v\) nhưng trọng số khác nhau. Một dãy đỉnh chưa chỉ rõ cạnh nào đã dùng.

Lưu mã cạnh cho phép:

- Truy lại đúng cạnh đã tạo phép relax.
- Tính tổng trọng số minh chứng.
- In mã cạnh nếu đề yêu cầu.

Hàm sau dùng `struct Edge` như chương trình ở mục 10 và trả về các chỉ số cạnh trong `edges`, theo thứ tự đi quanh một chu trình âm:

~~~cpp
vector<int> find_negative_cycle(int n, const vector<Edge>& edges, int s) {
    const long long INF = 4'000'000'000'000'000'000LL;
    vector<long long> d(n, INF);
    vector<int> predEdge(n, -1);
    d[s] = 0;

    int last = -1;
    for (int pass = 0; pass < n; ++pass) {
        last = -1;

        for (int id = 0; id < static_cast<int>(edges.size()); ++id) {
            const Edge& e = edges[id];
            if (d[e.from] == INF) {
                continue;
            }

            long long candidate = d[e.from] + e.weight;
            if (candidate < d[e.to]) {
                d[e.to] = candidate;
                predEdge[e.to] = id;
                last = e.to;
            }
        }

        if (last == -1) {
            return {};
        }
    }

    int y = last;
    for (int i = 0; i < n; ++i) {
        y = edges[predEdge[y]].from;
    }

    vector<int> cycleEdges;
    int cur = y;
    do {
        int id = predEdge[cur];
        cycleEdges.push_back(id);
        cur = edges[id].from;
    } while (cur != y);

    reverse(cycleEdges.begin(), cycleEdges.end());
    return cycleEdges;
}
~~~

Hàm cần `#include <algorithm>` và `#include <vector>`. Phép tính dùng cùng giới hạn minh họa như mục 10, bao gồm cận an toàn cho \(n\) lượt cập nhật.

Trong Bellman-Ford chính xác, không bão hòa và có cập nhật ở lượt \(n\), chuỗi cạnh trước khi lần theo cách này đi vào một chu trình âm. Việc không có `predEdge` hợp lệ trên đường lần là dấu hiệu cài đặt hoặc giả thiết đã sai; không nên bỏ qua lỗi đó bằng cách tùy ý chọn một đỉnh cha khác.

Để dựng dãy đỉnh từ danh sách cạnh không rỗng:

~~~cpp
vector<int> vertices;
vertices.push_back(edges[cycleEdges[0]].from);
for (int id : cycleEdges) {
    vertices.push_back(edges[id].to);
}
~~~

Đỉnh đầu phải bằng đỉnh cuối. Tổng trọng số các cạnh được chọn phải âm. Hàm chỉ tìm một chu trình âm, không bảo đảm chu trình ngắn nhất hoặc có tổng âm nhỏ nhất.

### 13.3. Muốn tìm chu trình âm ở bất kỳ đâu

Đổi khởi tạo của hàm thành:

~~~cpp
vector<long long> d(n, 0);
~~~

và bỏ việc chỉ đặt nguồn `s`. Khi ấy, mọi thành phần đều được xét như từ một siêu nguồn.

Đừng dùng kết quả “tìm được một chu trình âm toàn cục” để đánh dấu `-INF` cho mọi đỉnh từ một nguồn cụ thể. Bước xác định khả năng đi tới và lan ảnh hưởng vẫn phải phù hợp câu hỏi đang giải.

## 14. Độ phức tạp và lựa chọn thuật toán

### 14.1. Chi phí của Bellman-Ford kèm lan ảnh hưởng

Với \(n\) đỉnh, \(m\) cạnh:

- Các lượt relax: \(O(nm)\) trong trường hợp xấu nhất.
- Lượt kiểm tra bổ sung: \(O(m)\).
- BFS hoặc DFS lan ảnh hưởng: \(O(n+m)\).
- Khởi tạo và in kết quả: \(O(n)\).

Viết đầy đủ:

\[
T=O(nm+n+m).
\]

Trong cách trình bày thông thường khi \(m>0\), chi phí chính được gọi là \(O(nm)\). Với đồ thị không có cạnh, khởi tạo và đầu ra vẫn tốn \(O(n)\).

Bộ nhớ:

\[
M=O(n+m),
\]

gồm danh sách cạnh, danh sách kề, khoảng cách, cờ ảnh hưởng và hàng đợi. Nếu cần dựng chu trình, thêm mảng cạnh trước có \(O(n)\) phần tử.

### 14.2. Kiểm tra \(nm\), không chỉ kiểm tra riêng \(n\)

Ví dụ:

\[
n=2\,500,\quad m=5\,000
\quad\Rightarrow\quad nm=12\,500\,000.
\]

Đây là khoảng \(12{,}5\) triệu lượt xét cạnh theo cận thô.

Nếu:

\[
n=200\,000,\quad m=200\,000,
\]

thì:

\[
nm=40\,000\,000\,000.
\]

Một lời giải Bellman-Ford quét đầy đủ trong trường hợp xấu nhất thường không phù hợp cho mức đó. Đừng dựa vào hy vọng dừng sớm để bỏ qua phân tích ràng buộc.

Các con số trên là đếm công việc, không phải kết quả đo thời gian chạy. Muốn kết luận có đạt giới hạn giây cụ thể hay không, còn cần điều kiện chấm và cách triển khai.

### 14.3. Có cạnh âm không đồng nghĩa luôn phải dùng Bellman-Ford

| Điều kiện đồ thị | Phương án cần xem xét |
|---|---|
| Mọi cạnh cùng trọng số dương | BFS đếm số cạnh rồi quy đổi |
| Trọng số chỉ \(0\) hoặc \(1\) | 0-1 BFS |
| Mọi trọng số không âm | Dijkstra |
| Đồ thị có hướng không chu trình, có thể có cạnh âm | Relax theo thứ tự topo |
| Đồ thị tổng quát có cạnh âm, cần phát hiện ảnh hưởng chu trình âm | Bellman-Ford |
| Cần mọi cặp, số đỉnh nhỏ | Có thể xem xét Floyd–Warshall kèm xử lý chu trình âm |

Trên DAG, không có chu trình âm vì không có chu trình có hướng. Xử lý các đỉnh theo thứ tự topo cho phép truyền khoảng cách trong \(O(n+m)\), kể cả khi cạnh âm.

Nếu đề có cấu trúc đặc biệt, nên khai thác cấu trúc đó trước khi chọn một thuật toán tổng quát chậm hơn.

### 14.4. Không coi hàng đợi SPFA là bảo đảm tối ưu

Một biến thể dùng hàng đợi chỉ xét các đỉnh vừa cải thiện có thể chạy nhanh trên một số dữ liệu. Tuy nhiên, nó vẫn có trường hợp xấu và quy tắc phát hiện chu trình âm phải được chứng minh cẩn thận.

Không thay phân tích ràng buộc bằng nhận định “SPFA thường nhanh” rồi xem đó là bảo đảm qua hệ thống chấm. Bản Bellman-Ford quét cạnh có số lượt rõ ràng, dễ lập luận và đối chiếu.

## 15. Các lỗi thường gặp và nguyên nhân

### 15.1. Dùng Dijkstra dù có trọng số âm

Một đỉnh bị chốt có thể được cải thiện sau đó qua cạnh âm. Nếu đề không có điều kiện đặc biệt cho phép, chuyển sang Bellman-Ford hoặc thuật toán thích hợp với cấu trúc đồ thị.

### 15.2. Dừng sau \(n-1\) lượt rồi in mọi số đang có

Với đỉnh bị ảnh hưởng bởi chu trình âm, giá trị đang lưu chỉ là một số tạm phụ thuộc số lượt và thứ tự cạnh. Nó không phải đáp án.

Phải có bước phát hiện và phân loại nếu đề có thể chứa chu trình âm liên quan.

### 15.3. Một chu trình âm làm hỏng toàn bộ kết quả

Không đúng cho bài một nguồn hay một đích. Chỉ các đỉnh nằm sau một chu trình âm tới được từ nguồn mới không có khoảng cách hữu hạn.

Nhánh độc lập vẫn có thể có đáp án chính xác. Thành phần không tới được vẫn là `UNREACHABLE`.

### 15.4. Chỉ đánh dấu các đỉnh trực tiếp ở lượt kiểm tra

Một đỉnh có thể nằm xa phía sau chu trình, không xuất hiện ngay trong tập hạt giống. Cần BFS hoặc DFS lan theo toàn bộ đường đi ra.

### 15.5. Lan theo cạnh ngược

Cách đó đánh dấu các đỉnh có thể đi tới chu trình, trong khi cần đánh dấu các đỉnh **được chu trình đi tới**. Hai quan hệ khác nhau trong đồ thị có hướng.

### 15.6. Cộng từ `INF`

Một giá trị đánh dấu cộng với cạnh âm có thể giả thành giá trị hữu hạn; cộng gần giới hạn còn có thể gây tràn. Kiểm tra đỉnh đầu cạnh đã tới được trước mọi phép cộng.

### 15.7. Dùng dấu `<=` thay vì `<`

Nếu coi bằng nhau cũng là cải thiện, chu trình tổng \(0\) có thể gây “cập nhật” mãi. Cờ `changed` và lượt phát hiện sẽ mất ý nghĩa.

Relax phải dùng cải thiện **nghiêm ngặt**:

~~~cpp
candidate < dist[v]
~~~

### 15.8. Bỏ qua cạnh song song

Hai cạnh cùng hướng có thể có trọng số khác nhau. Đọc cạnh sau không được tùy ý ghi đè cạnh trước nếu chưa chọn đúng giá trị tối thiểu cho mục tiêu đang xét.

Danh sách cạnh giữ nguyên từng cạnh là cách trực tiếp và tránh nhầm mã cạnh khi cần minh chứng.

### 15.9. Suy ra chu trình âm từ bất kỳ chu trình nào có một cạnh âm

Phải tính tổng toàn chu trình. Chu trình có trọng số \(-5\) và \(7\) không âm. Chu trình tổng \(0\) cũng không làm khoảng cách giảm vô hạn.

### 15.10. Dùng bão hòa rồi vẫn kiểm tra “còn giảm”

Nếu chặn xuống ngưỡng âm tùy ý, sự giảm có thể bị che. Chọn cận kiểu số có chứng minh hoặc thiết kế lại phép tính, không sửa bằng một ngưỡng cảm tính.

## 16. Bộ kiểm thử có chủ đích

### 16.1. Có cạnh âm nhưng không có chu trình âm

~~~text
4 5 0
0 1 4
0 2 5
1 2 -2
2 3 3
1 3 10
~~~

Đầu ra:

~~~text
0
4
2
5
~~~

Đường tối ưu tới \(3\) là \(0\to1\to2\to3\), tổng \(4-2+3=5\).

Ca này kiểm tra việc cho phép khoảng cách giảm nhờ cạnh âm mà không gắn nhầm cờ chu trình âm.

### 16.2. Chu trình tổng bằng \(0\)

~~~text
4 4 0
0 1 2
1 2 -3
2 1 3
2 3 4
~~~

Chu trình \(1\to2\to1\) có tổng \(0\). Đầu ra:

~~~text
0
2
-1
3
~~~

Ở đây `-1` trên dòng của đỉnh \(2\) là **khoảng cách hữu hạn**, không phải ký hiệu không tới được. Quy ước đầu ra `UNREACHABLE` giúp phân biệt rõ.

Nếu chương trình báo `-INF`, kiểm tra dấu so sánh relax có bị dùng `<=` hay không.

### 16.3. Chu trình âm và nhánh đi ra dài

~~~text
5 5 0
0 1 1
1 2 -2
2 1 1
2 3 4
3 4 2
~~~

Đầu ra:

~~~text
0
-INF
-INF
-INF
-INF
~~~

Đỉnh \(4\) không nằm trên chu trình nhưng vẫn bị ảnh hưởng. Ca này kiểm tra bước lan chứ không chỉ đánh dấu trực tiếp các đỉnh còn relax được.

### 16.4. Chu trình âm không tới được

~~~text
4 3 0
0 1 5
2 3 -2
3 2 1
~~~

Đầu ra:

~~~text
0
5
UNREACHABLE
UNREACHABLE
~~~

Nếu chương trình đánh dấu \(2,3\) là `-INF`, hãy kiểm tra khởi tạo nguồn và điều kiện bỏ qua `INF`. Nếu đề chỉ hỏi phát hiện chu trình âm toàn cục, câu trả lời có thể là “có”; đó là câu hỏi khác với bảng khoảng cách từ nguồn \(0\).

### 16.5. Chu trình âm quay lại được nguồn

~~~text
2 2 0
0 1 -2
1 0 1
~~~

Đầu ra:

~~~text
-INF
-INF
~~~

Không mặc định rằng khoảng cách tới nguồn luôn phải in \(0\). Đi đứng yên tại nguồn có chi phí \(0\), nhưng một chu trình âm quay về nguồn tạo các hành trình rẻ hơn mọi số hữu hạn.

Giá trị \(0\) chỉ là khoảng cách nhỏ nhất tới nguồn khi nguồn không bị ảnh hưởng.

### 16.6. Một đỉnh và khuyên âm

~~~text
1 1 0
0 0 -1
~~~

Đầu ra:

~~~text
-INF
~~~

Không có lượt relax nào trong phần \(n-1=0\). Lượt kiểm tra vẫn phải chạy và phát hiện khuyên âm.

Thay trọng số khuyên bằng \(0\) hoặc \(5\), đáp án trở thành \(0\). Điều này kiểm tra cả trường hợp một đỉnh lẫn tính nghiêm ngặt của relax.

### 16.7. Không có cạnh

~~~text
3 0 1
~~~

Đầu ra:

~~~text
UNREACHABLE
0
UNREACHABLE
~~~

Ca này kiểm tra nguồn không phải \(0\), việc đọc đầu vào có \(m=0\), và các đỉnh cô lập.

### 16.8. Thứ tự cạnh gây trường hợp chậm

Tạo một đường có hướng:

~~~text
0 -> 1 -> 2 -> ... -> (n - 1)
~~~

với trọng số mỗi cạnh bằng \(1\), nhưng đưa các cạnh vào theo thứ tự từ cuối đường về đầu:

~~~text
(n - 2) -> (n - 1)
...
1 -> 2
0 -> 1
~~~

Từ nguồn \(0\), cập nhật tại chỗ thường chỉ lan thêm một cạnh hữu ích mỗi lượt. Đỉnh cuối phải có khoảng cách \(n-1\).

Ca này kiểm tra cận số lượt và ngăn kết luận sai rằng một lượt luôn truyền hết mọi đường.

### 16.9. Giá trị trọng số sát giới hạn

Dùng cạnh có trọng số \(10^9\) và \(-10^9\), kết hợp:

- Đường dài để tổng vượt giới hạn `int`.
- Chu trình âm nhiều cạnh để giá trị tạm giảm qua nhiều lượt.
- Thành phần không tới được có cạnh âm.

Mục tiêu là kiểm tra kiểu số và phép cộng có điều kiện. Không cần gán một số bất kỳ gần `LLONG_MAX` nếu ràng buộc đề không cho phép; dữ liệu kiểm thử nên nằm trong miền đầu vào hợp lệ.

## 17. Đối chiếu kết quả theo tính chất

### 17.1. Tính chất của cờ ảnh hưởng

Sau khi đã lan xong:

- Mỗi đỉnh `affected` phải tới được từ nguồn.
- Với mọi cạnh `u -> v`, nếu `affected[u]` thì `affected[v]`.
- Đỉnh không tới được không được đánh dấu ảnh hưởng trong bài một nguồn.
- Một đỉnh có số khoảng cách tạm âm chưa đủ để kết luận bị ảnh hưởng.

Đặc biệt, tính đóng theo cạnh đi ra rất hữu ích: nếu có một cạnh từ đỉnh đã gắn `-INF` sang đỉnh chưa gắn, bước lan chưa đầy đủ hoặc danh sách kề sai chiều.

### 17.2. Tính chất của khoảng cách hữu hạn

Với hai đỉnh có khoảng cách hữu hạn và cạnh `u -> v`:

\[
\operatorname{dist}[v]\le
\operatorname{dist}[u]+w(u,v).
\]

Nếu nguồn không bị ảnh hưởng:

\[
\operatorname{dist}[s]=0.
\]

Nếu một đỉnh có khoảng cách hữu hạn, phải tồn tại một đường từ nguồn đến nó với tổng bằng giá trị đã in. Khi đề yêu cầu minh chứng đường đi, có thể lưu cạnh trước trong các phép relax, nhưng không truy vết như một đường tối ưu hữu hạn đối với đỉnh đã gắn `-INF`.

Các bất đẳng thức trên là điều kiện kiểm tra hữu ích, nhưng riêng chúng chưa đủ thay thế toàn bộ chứng minh tối ưu. Một bảng số có thể thỏa một số điều kiện cục bộ mà vẫn sai vì khởi tạo hoặc mô hình đồ thị.

### 17.3. Hoán vị danh sách cạnh

Giữ nguyên đồ thị nhưng đảo hoặc hoán vị các dòng cạnh:

- Khoảng cách hữu hạn cuối cùng phải giữ nguyên.
- Tập đỉnh `UNREACHABLE` phải giữ nguyên.
- Tập đỉnh `-INF` phải giữ nguyên.
- Số lượt thực tế trước khi dừng sớm có thể khác.
- Các số tạm trên vùng bị ảnh hưởng có thể khác.

Nếu đầu ra phân loại thay đổi theo thứ tự cạnh, hãy kiểm tra số lượt, bước lan và việc có vô tình sửa khoảng cách trong một pha được giả định chỉ đọc hay không.

### 17.4. Đối chiếu độc lập trên dữ liệu nhỏ

Một phương án đối chiếu khi tự luyện là Floyd–Warshall trên đồ thị rất nhỏ:

1. Xác định khả năng đi tới giữa mọi cặp.
2. Tính bảng chi phí bằng Floyd–Warshall với xử lý số đủ an toàn.
3. Một đỉnh \(k\) có `D[k][k] < 0` chỉ ra chu trình âm liên quan tới \(k\).
4. Với nguồn \(s\), đánh dấu \(v\) bị ảnh hưởng nếu có \(k\) sao cho:
   \[
   s\leadsto k,\quad D[k][k]<0,\quad k\leadsto v.
   \]
5. So ba trạng thái và các khoảng cách hữu hạn với Bellman-Ford.

Dùng bảng khả năng đi tới riêng giúp phân biệt quan hệ tồn tại đường với các giá trị số có thể tiếp tục giảm trên vùng chu trình âm.

Một phép đối chiếu khác là thử các hành trình ngắn trên đồ thị cực nhỏ để kiểm tra các ví dụ cụ thể. Tuy nhiên, liệt kê một số hữu hạn hành trình không tự chứng minh không có ảnh hưởng âm; vẫn cần tiêu chuẩn chu trình hoặc một thuật toán chuẩn độc lập.

Các cách trên là hướng tạo bộ kiểm tra khi phát triển lời giải, không phải yêu cầu chạy thuật toán mọi cặp trên dữ liệu lớn của bài một nguồn.

## 18. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Sai khi có cạnh âm nhưng không chu trình | Có đang dùng quy tắc chốt của Dijkstra không? |
| Đỉnh không tới được nhận số rất lớn | Có cộng từ `INF` không? |
| In số âm rất nhỏ thay vì `-INF` | Có thiếu lượt kiểm tra và pha lan không? |
| Đỉnh phía sau chu trình vẫn in số | Có chỉ đánh dấu hạt giống mà chưa duyệt tới hậu duệ không? |
| Nguồn bị đánh dấu sai | Có lan theo cạnh ngược hay coi mọi đỉnh trước chu trình là bị ảnh hưởng không? |
| Chu trình tổng \(0\) bị báo âm | Có dùng `<=` hoặc cập nhật cờ dù khoảng cách không giảm không? |
| Chu trình âm ở nơi xa làm hỏng đáp án nguồn | Có khởi tạo mọi đỉnh bằng \(0\) cho nhầm bài một nguồn không? |
| Bỏ sót khuyên âm khi \(n=1\) | Lượt kiểm tra bổ sung có được chạy độc lập phần \(n-1\) không? |
| Sai khi trọng số lớn | Có dùng `int` cho tổng hoặc tràn khi cộng không? |
| Time Limit Exceeded | Có tính cận \(nm\), hay đang dựa vào dừng sớm không được bảo đảm? |
| Minh chứng sai tổng hoặc sai cạnh | Có lưu mã cạnh trước, đặc biệt khi có cạnh song song không? |

Khi gặp sai đáp án, trước hết phân loại lỗi:

1. Mô hình đường đi và hướng cạnh.
2. Khởi tạo một nguồn hay toàn cục.
3. Relax và số lượt.
4. Phát hiện hạt giống.
5. Lan ảnh hưởng.
6. Số học và định dạng đầu ra.

Cách chia này giúp kiểm tra một giả thiết cụ thể thay vì sửa nhiều điều kiện cùng lúc rồi không biết điều gì đã làm kết quả thay đổi.

## 19. Bài tập tự luyện

### Bài 1 — Cạnh âm hữu hạn

Nguồn \(0\), các cạnh:

~~~text
0 -> 1, trọng số 6
0 -> 2, trọng số 2
2 -> 1, trọng số -4
1 -> 3, trọng số 5
2 -> 3, trọng số 10
~~~

1. Tính khoảng cách tới bốn đỉnh.
2. Có đỉnh nào cần in `-INF` không?
3. Vì sao một cạnh \(-4\) không đủ để kết luận có chu trình âm?

### Bài 2 — Nhánh độc lập

Nguồn \(0\), các cạnh:

~~~text
0 -> 1, trọng số 2
1 -> 2, trọng số -4
2 -> 1, trọng số 1
0 -> 3, trọng số -5
3 -> 4, trọng số 2
~~~

1. Phân loại cả năm đỉnh.
2. Nếu chỉ hỏi đích \(4\), có cần trả lời “không có tối ưu hữu hạn” không?
3. Thêm một cạnh nào để đỉnh \(4\) bị ảnh hưởng?

### Bài 3 — Khác biệt giữa phát hiện toàn cục và một nguồn

Có hai thành phần:

~~~text
0 -> 1, trọng số 3

2 -> 3, trọng số -2
3 -> 2, trọng số 1
~~~

1. Từ nguồn \(0\), đỉnh nào bị ảnh hưởng?
2. Toàn đồ thị có chu trình âm không?
3. Khởi tạo `dist` khác nhau ra sao cho hai câu hỏi?

### Bài 4 — Chu trình tổng \(0\)

Chu trình \(a\to b\to a\) có hai trọng số \(-7\) và \(7\), tới được từ nguồn.

1. Lặp chu trình có làm chi phí giảm không?
2. Dấu so sánh relax phải là `<` hay `<=`?
3. Nếu có thêm một cạnh đi từ \(b\) đến đích, đích có tự trở thành `-INF` không?

### Bài 5 — Hướng lan ảnh hưởng

Có:

~~~text
s -> a
a -> b
b -> a
b -> t
p -> a
~~~

Chu trình trên \(a,b\) có tổng âm, nguồn là \(s\). Không có các cạnh khác.

1. Những đỉnh nào chắc chắn bị ảnh hưởng?
2. \(s\) có bị ảnh hưởng không?
3. \(p\) có bị ảnh hưởng hoặc tới được từ nguồn không?
4. Vì sao lan theo đồ thị đảo sẽ sai?

### Bài 6 — Giá trị tạm và kiểu số

Giả sử \(n=2\,000\), \(m=4\,000\), \(|w|\le10^9\), dùng cập nhật tại chỗ.

1. Cận \((n-1)W\) có đủ để mô tả mọi số tạm khi có chu trình âm không?
2. Nêu một cận thô theo \(nmW\).
3. Vì sao chặn giá trị xuống một ngưỡng âm có thể làm hỏng phát hiện?

## 20. Hướng dẫn tự đối chiếu bài tập

### Bài 1

Khoảng cách:

~~~text
0: 0
1: -2
2: 2
3: 3
~~~

Đường tới \(1\) qua \(2\) có tổng \(2-4=-2\); đi tiếp tới \(3\) được \(3\). Đồ thị đã cho không có chu trình có hướng nên không có đỉnh `-INF`.

Cạnh âm chỉ giảm chi phí của đường đi qua nó; phải có một vòng tổng âm có thể khai thác mới tạo giảm không giới hạn.

### Bài 2

~~~text
0: 0
1: -INF
2: -INF
3: -5
4: -3
~~~

Chu trình \(1\to2\to1\) có tổng \(-3\), nhưng không tới được nhánh \(3,4\). Đích \(4\) có tối ưu hữu hạn bằng \(-3\).

Thêm một cạnh `2 -> 4` với bất kỳ trọng số hữu hạn nào sẽ làm \(4\) bị ảnh hưởng. Không cần trọng số cạnh mới âm: chu trình đã cung cấp khả năng giảm tùy ý.

### Bài 3

Từ nguồn \(0\), không có đỉnh nào bị ảnh hưởng; \(2,3\) không tới được.

Toàn đồ thị có chu trình âm trên \(2,3\). Với bài một nguồn, chỉ nguồn có khoảng cách khởi tạo \(0\), các đỉnh khác là `INF`. Với phát hiện toàn cục qua siêu nguồn, có thể khởi tạo mọi khoảng cách bằng \(0\).

### Bài 4

Tổng mỗi vòng là \(0\), nên lặp không làm giảm chi phí. Relax dùng `<`. Đích phía sau không tự trở thành `-INF` nếu không có một chu trình âm khác liên quan.

### Bài 5

\(a,b,t\) bị ảnh hưởng. Nguồn \(s\) không bị ảnh hưởng vì chu trình không quay lại được \(s\).

Đỉnh \(p\) không tới được từ \(s\) theo các cạnh đã cho. Việc \(p\) có cạnh đi vào chu trình không làm nó trở thành hậu duệ của chu trình.

Lan ngược từ \(a,b\) sẽ đi về \(s\) và \(p\), đánh dấu sai các đỉnh chỉ có thể đi vào chu trình.

### Bài 6

Cận \((n-1)W\) áp dụng cho một đường tối ưu hữu hạn không lặp đỉnh, không đủ cho mọi giá trị tạm khi cập nhật nhiều lượt qua chu trình âm.

Cận thô:

\[
nmW=2\,000\cdot4\,000\cdot10^9
=8\cdot10^{15}.
\]

Nếu số đã bị chặn xuống một ngưỡng, các phép giảm sau có thể không làm giá trị lưu thay đổi. Một phép phát hiện dựa vào “còn relax được hay không” có thể vì thế bị che mất dấu hiệu âm.

## 21. Quy trình giải bài có cạnh âm

1. **Xác định mô hình:** có hướng hay vô hướng, có cho đi lại cạnh và đỉnh hay không?
2. **Đọc đúng câu hỏi:** một nguồn, một đích, hay chu trình âm ở bất kỳ đâu?
3. **Kiểm tra cấu trúc đặc biệt:** DAG có thể xử lý theo topo; đồ thị không âm có thể dùng Dijkstra.
4. **Tính \(nm\):** Bellman-Ford phải phù hợp giới hạn, không chỉ kỳ vọng dừng sớm.
5. **Chọn kiểu số:** xét cả khoảng cách hữu hạn và giá trị tạm sau nhiều phép relax.
6. **Khởi tạo đúng:** nguồn bằng \(0\), đỉnh khác `INF` cho bài một nguồn.
7. **Relax tối đa \(n-1\) lượt:** chỉ từ đỉnh tới được, chỉ khi cải thiện nghiêm ngặt.
8. **Lấy hạt giống ở lượt kiểm tra:** không nhầm với toàn bộ tập đỉnh trên chu trình.
9. **Lan theo cạnh đi ra:** đánh dấu mọi đỉnh phía sau ảnh hưởng âm.
10. **Phân loại đầu ra:** không tới được, \(-\infty\), hoặc số hữu hạn.
11. **Nếu cần minh chứng:** dùng dữ liệu cạnh trước và quy trình dựng chu trình riêng.
12. **Đối chiếu các ca quan trọng:** cạnh âm không chu trình, chu trình tổng \(0\), chu trình âm không tới được, nhánh đích độc lập, khuyên âm và trọng số lớn.

Bellman-Ford cung cấp cả khoảng cách hữu hạn lẫn dấu hiệu rằng việc giảm chi phí không thể dừng. Phần quyết định của bài có chu trình âm là xác định đúng phạm vi ảnh hưởng: nguồn phải tới được chu trình, và chu trình phải tới được đỉnh cần trả lời.
