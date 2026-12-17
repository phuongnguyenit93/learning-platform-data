# Khôi phục nghiệm và xử lý nhiều đường đi tối ưu

Tính được khoảng cách ngắn nhất chưa luôn đủ để hoàn thành một bài lập trình thi đấu. Đề có thể yêu cầu in một đường cụ thể, đếm số đường đạt cùng chi phí, chọn đường ít cạnh nhất trong số đó hoặc ưu tiên dãy đỉnh nhỏ nhất theo thứ tự từ điển.

Những yêu cầu này cần các dữ liệu khác nhau. Một mảng cha giữ được một nghiệm nhưng làm mất các lựa chọn hòa. Một mảng số cách không cho trực tiếp một đường để in. Nếu có cạnh trọng số 0, các cạnh thuộc phương án tối ưu còn có thể tạo chu trình, khiến việc đếm hành trình và đếm đường không lặp đỉnh trở thành hai câu hỏi khác nhau.

Bài học bắt đầu từ truy vết một nghiệm, xây đồ thị các cạnh giữ được chi phí tối ưu, rồi dùng cấu trúc ấy để đếm và chọn đường. Chương trình C++17 minh họa xử lý trọng số không âm, giữ mã cạnh song song và phân biệt số hành trình tối ưu hữu hạn với vô hạn. Các ca kiểm thử tập trung vào tính hợp lệ của đường, quy tắc hòa và giới hạn đầu ra.

## 1. Xác định đề đang yêu cầu loại nghiệm nào

Giả sử cần đi từ nguồn s tới đích t trên đồ thị có hướng có trọng số.

Có những yêu cầu khác nhau:

| Yêu cầu | Dữ liệu hoặc thao tác điển hình |
|---|---|
| Chỉ biết chi phí tối ưu | Mảng khoảng cách |
| In một đường tối ưu bất kỳ | Một cha hoặc một cạnh trước cho mỗi đỉnh |
| Giữ mọi lựa chọn tối ưu | Danh sách cạnh trước hoặc đồ thị cạnh tối ưu |
| Đếm số nghiệm tối ưu | Quy hoạch động đếm trên một thứ tự hợp lệ |
| Ít cạnh nhất trong các nghiệm cùng chi phí | Tối ưu thêm số cạnh |
| Dãy đỉnh nhỏ nhất theo thứ tự từ điển | Quy tắc chọn có xét phần đường còn lại |
| In tất cả nghiệm | Duyệt nhiều lựa chọn và trả chi phí theo kích thước đầu ra |

Không suy rằng “có parent” là đã trả lời mọi hàng của bảng.

### 1.1. Đường đơn và hành trình

Trong bài này:

- Đường đơn không lặp đỉnh.
- Hành trình có thể lặp đỉnh và cạnh.
- Chi phí là tổng trọng số cạnh.
- Số cạnh là số bước chuyển, khác số đỉnh trên dãy.
- Hai hành trình được phân biệt theo dãy mã cạnh, trừ khi nói rõ cách khác.

Một hành trình từ s tới t có thể đi qua t rồi rời t và quay lại trước khi kết thúc. Nếu một đề quy định kết thúc ngay lần đầu tới t, phải dùng mô hình khác cho việc đếm.

Với trọng số dương, hành trình tối ưu không thể có chu trình: bỏ chu trình làm chi phí giảm. Vì vậy, các nghiệm tối ưu tự là đường đơn.

Với trọng số không âm có cạnh 0, bỏ một chu trình tổng 0 không đổi chi phí. Có thể vừa có một đường đơn tối ưu vừa có vô hạn hành trình tối ưu lặp chu trình ấy.

Không tự kết luận số đường đơn là vô hạn. Trên đồ thị hữu hạn, số đường đơn luôn hữu hạn; điều có thể vô hạn là số hành trình được phép lặp.

### 1.2. Cạnh song song và cách phân biệt nghiệm

Cho hai cạnh khác mã cùng đi s→t và cùng trọng số 5.

Có:

~~~text
1 dãy đỉnh: [s,t]
2 dãy mã cạnh: [e0] và [e1]
~~~

Nếu đề phân biệt lựa chọn cạnh, số nghiệm là 2. Nếu chỉ phân biệt dãy đỉnh, số nghiệm là 1.

Lưu một set các đỉnh trước có thể gộp hai cạnh thành một lựa chọn. Lưu vector mã cạnh giữ được chúng. Phải chọn đúng nghĩa của bài trước khi đếm.

### 1.3. Nguồn trùng đích

Bài học cho phép s=t và công nhận hành trình rỗng:

~~~text
chi phí = 0
số cạnh = 0
dãy đỉnh = [s]
dãy cạnh = []
~~~

Với trọng số không âm, đó luôn là một nghiệm chi phí nhỏ nhất và ít cạnh nhất.

Nếu có chu trình 0 đi từ s về s, còn có nhiều hành trình cùng chi phí 0; lặp chu trình tạo vô hạn hành trình. Điều này không làm hành trình rỗng mất tính hợp lệ.

Nếu đề yêu cầu ít nhất một cạnh, hoặc đếm chu trình thay vì đường s→s rỗng, điều kiện đầu và cách chọn nghiệm cần thay đổi.

## 2. Khôi phục một đường bằng cha

### 2.1. Gán cha khi chấp nhận một cải thiện

Khi nới lỏng cạnh u→v có mã id, trọng số w:

~~~text
candidate = distance[u] + w

nếu candidate < distance[v]:
    distance[v] = candidate
    parentVertex[v] = u
    parentEdge[v] = id
~~~

Cả ba dữ liệu phải được sửa cùng nhau. Nếu chỉ giảm distance mà giữ cha cũ, đường in có thể không đạt chi phí vừa tính.

Nếu candidate bằng distance[v] và chỉ cần một nghiệm bất kỳ, có thể giữ cha hiện tại. Quy tắc này không hứa ít cạnh nhất hay thứ tự từ điển.

Cách giữ đỉnh trước trong lần nới lỏng thành công và lần ngược để khôi phục đường được trình bày trong [cp-algorithms: Dijkstra — Restoring Shortest Paths](https://cp-algorithms.com/graph/dijkstra.html#restoring-shortest-paths). Khi có nhiều cạnh cùng hai đầu, giữ thêm mã cạnh giúp xác định chính xác nghiệm theo cạnh.

### 2.2. Kiểm tra tới được trước khi lần cha

~~~text
nếu distance[t] là INF:
    báo không có đường
ngược lại:
    lần parent từ t về s
    đảo dãy vừa thu
~~~

Một đỉnh không tới được và một nguồn đều có thể có parent = −1. Không nhìn riêng parent để phân biệt hai trường hợp.

Không dừng truy vết chỉ vì distance[v] = 0. Một đỉnh khác nguồn có thể có khoảng cách 0 do cạnh 0 hoặc tổng các cạnh dương và âm.

### 2.3. Ví dụ hàm truy vết

Đoạn sau giả định parent đã được xây đúng, reachable cho biết t tới được và s,t là mã đỉnh hợp lệ:

~~~cpp
vector<int> restoreVertexPath(
    int s,
    int t,
    bool reachable,
    const vector<int>& parent
) {
    if (!reachable) {
        return {};
    }

    vector<int> path;
    for (int v = t; v != s; v = parent[v]) {
        assert(v != -1);
        path.push_back(v);
    }
    path.push_back(s);
    reverse(path.begin(), path.end());
    return path;
}
~~~

Cần include <vector>, <algorithm>, <cassert>. Đường rỗng theo cạnh khi s=t vẫn trả vector một đỉnh, nên vector rỗng ở đây biểu thị không có đường.

Khi gỡ lỗi, có thể chặn số bước tối đa n để phát hiện parent bị vòng. Một bộ đếm bảo vệ giúp tìm lỗi; nó không thay cho chứng minh parent không có chu trình.

### 2.4. Vì sao parent không vòng phụ thuộc thuật toán?

Trong BFS, parent được gán khi phát hiện lần đầu và distance giảm 1 khi đi ngược cha.

Trên DAG, parent đi ngược thứ tự topo, dù khoảng cách có thể tăng khi đi ngược một cạnh âm.

Trong Dijkstra với trọng số không âm, chỉ sửa parent khi khoảng cách giảm nghiêm ngặt và nới lỏng từ một đỉnh được xử lý hợp lệ. Cha được chốt trước con. Với cạnh 0, khoảng cách cha có thể bằng khoảng cách con, nên không chứng minh bằng giảm distance nghiêm ngặt.

Nếu sửa parent tùy tiện trong nhánh bằng nhau, đặc biệt qua chu trình 0, có thể làm cha trỏ vòng. Các công thức số học đúng trên từng cạnh chưa tự bảo đảm dãy parent về nguồn.

### 2.5. Vì sao cần mã cạnh?

Cho:

~~~text
e0: u -> v, w=9
e1: u -> v, w=3
~~~

parentVertex[v]=u không nói được đã dùng e0 hay e1. Nếu khi in tự chọn cạnh đầu tiên giữa u,v, tổng đường có thể sai.

Lưu parentEdge tại đúng lần cập nhật. Giữ mảng edges theo mã cố định; nếu cần sắp cạnh, sắp một vector mã thay vì đổi vị trí edges mà quên các liên kết.

## 3. Giữ nhiều tiền nhiệm tối ưu

Nếu thật sự cần mọi cạnh trước tối ưu cho mỗi đỉnh, ý nghĩa dữ liệu là:

~~~text
predecessors[v] = các cạnh u->v thỏa
                 distance[u]+w = distance[v]
~~~

Một cách cập nhật trong quá trình tìm nhãn:

~~~text
nếu candidate < distance[v]:
    thay distance[v]
    xóa predecessors[v]
    thêm cạnh mới

nếu candidate == distance[v]:
    thêm cạnh mới
~~~

Hai nhánh là if / else if để không thêm cạnh vừa cải thiện hai lần.

Tuy nhiên, việc danh sách tiền nhiệm cuối đúng không có nghĩa có thể đếm bằng một lượt đi qua thứ tự pop bất kỳ. Với cạnh 0, một tiền nhiệm mới ở cùng khoảng cách có thể được biết sau khi đỉnh đã truyền số cách đi tiếp.

Một cách tách việc rõ ràng hơn là:

1. Tính toàn bộ khoảng cách đúng.
2. Duyệt lại các cạnh để chọn những cạnh thỏa đẳng thức.
3. Phân tích chu trình và thứ tự trước khi đếm hoặc liệt kê.

Cách hai giai đoạn tránh trộn lỗi tìm khoảng cách với lỗi tổng hợp nhiều nghiệm.

### 3.1. Danh sách tiền nhiệm không nhất thiết là cây

Một đỉnh có thể có nhiều tiền nhiệm. Nếu có cạnh 0 theo hai chiều giữa các đỉnh cùng khoảng cách, các tiền nhiệm có thể tạo chu trình.

Không gọi cấu trúc ấy là “cây đường đi ngắn nhất”. Một mảng cha chọn một nghiệm tạo một cấu trúc khác với đồ thị giữ mọi lựa chọn.

Không DFS đệ quy qua mọi predecessors mà không kiểm tra chu trình hoặc số lần xuất nghiệm. Một cấu trúc nhỏ có thể mô tả số nghiệm rất lớn hoặc vô hạn hành trình.

### 3.2. Khoảng cách chưa hữu hạn không tham gia đẳng thức

Chỉ xét cạnh u→v khi distance[u] và distance[v] hữu hạn. Không để INF+w được so với INF như một đẳng thức thật.

Với nhiều sentinel hoặc số thực, điều kiện bằng nhau phải được thiết kế theo biểu diễn. Bài này dùng số nguyên để đẳng thức giữ ý nghĩa chính xác trong miền không tràn.

## 4. Đồ thị cạnh tối ưu đối với một nguồn

Sau khi tính d_s[v], gọi một cạnh u→v là cạnh chặt từ nguồn nếu:

~~~text
d_s[u] hữu hạn
d_s[u] + w(u,v) = d_s[v]
~~~

Cạnh ấy có thể nối một đường ngắn nhất tới u thành một hành trình ngắn nhất tới v.

Một hành trình từ s chỉ dùng cạnh chặt có tổng tới v bằng d_s[v], vì các hạng cộng triệt tiêu:

~~~text
w(v0,v1) + ... + w(vk-1,vk)
= (d_s[v1]-d_s[v0]) + ... + (d_s[vk]-d_s[vk-1])
= d_s[vk] - d_s[s]
= d_s[vk]
~~~

Nhưng đồ thị này vẫn có thể chứa các nhánh không dẫn tới đích t. Đếm chu trình ở một nhánh như vậy không được dùng để kết luận số hành trình tối ưu tới t là vô hạn.

### 4.1. Trọng số dương tạo DAG

Nếu w>0 trên mọi cạnh chặt:

~~~text
d_s[v] > d_s[u]
~~~

Khoảng cách tăng nghiêm ngặt, nên không thể tạo chu trình. Có thể quy hoạch động theo khoảng cách tăng hoặc topo.

Với w=0, chỉ có d_s[v]≥d_s[u]. Những cạnh bằng nhau có thể tạo chu trình hoặc một DAG gồm nhiều đỉnh cùng khoảng cách.

Sắp theo cặp (distance,vertexId) không tự là topo của các cạnh 0. Mã đỉnh không chứng minh quan hệ phụ thuộc.

### 4.2. Cạnh âm với khoảng cách hữu hạn

Đẳng thức cạnh chặt vẫn có ý nghĩa nếu một thuật toán phù hợp đã tính đúng các khoảng cách hữu hạn.

Trên DAG trọng số tùy dấu, đồ thị con cạnh chặt cũng là DAG vì lấy bớt cạnh không tạo chu trình. Có thể đếm theo topo gốc.

Trong đồ thị tổng quát có chu trình âm tới được và có thể đi tiếp tới t, không tồn tại chi phí hữu hạn nhỏ nhất cho s→t theo nghĩa hành trình. Không khôi phục một “đường tối ưu” từ các nhãn vẫn đang giảm.

Chương trình đầy đủ của bài giới hạn w≥0 để tính khoảng cách bằng Dijkstra và phân tích riêng chu trình 0.

## 5. Lọc phần thật sự liên quan tới cặp s,t

Chạy một thuật toán đường đi phù hợp để có:

~~~text
d_s[v] = khoảng cách từ s tới v
d_t[v] = khoảng cách từ v tới t
D      = d_s[t]
~~~

Với đồ thị có hướng, d_t được tính bằng cách đảo mọi cạnh rồi chạy từ t. Chạy từ t trên đồ thị gốc tính một câu hỏi khác.

Nếu D là INF, không có nghiệm và không cần xây phần tối ưu.

Một đỉnh được giữ khi:

~~~text
d_s[v] và d_t[v] hữu hạn
d_s[v] + d_t[v] = D
~~~

Gọi chúng là các đỉnh liên quan.

Một cạnh được giữ khi:

~~~text
u và v liên quan
d_s[u] + w(u,v) = d_s[v]
~~~

Gọi đồ thị gồm các đỉnh và cạnh này là H. Mỗi cạnh giữ nguyên mã, không gộp bản sao.

### 5.1. Công thức trực tiếp theo cạnh

Điều kiện một cạnh u→v có thể nằm trong một hành trình tối ưu tương đương:

~~~text
d_s[u] hữu hạn, d_t[v] hữu hạn
d_s[u] + w(u,v) + d_t[v] = D
~~~

Với khoảng cách hữu hạn đúng, các điều kiện này cũng buộc hai đầu liên quan và cạnh chặt. Khi code chọn một dạng, cần kiểm tra hữu hạn trước cộng và bảo đảm tổng trung gian vừa kiểu số.

Chương trình dùng dạng đỉnh liên quan rồi cạnh chặt để tách rõ hai quyết định.

### 5.2. Vì sao mọi hành trình trong H từ s tới t đều tối ưu?

Mọi cạnh trong H thỏa w=d_s[v]−d_s[u]. Cộng dọc hành trình từ s tới t cho tổng D, kể cả khi một đoạn quay lại một đỉnh qua chu trình 0.

Ngược lại, một hành trình tối ưu không thể có tiền tố tới u dài hơn d_s[u]. Nếu có, thay tiền tố bằng một đường ngắn hơn sẽ tạo hành trình tới t tổng nhỏ hơn D.

Vì vậy, mọi cạnh của một hành trình tối ưu đều chặt; mỗi đỉnh trên đó còn có hậu tố tối ưu tới t. H giữ được tất cả lựa chọn cần xét.

Ở đây nói về hành trình có thể lặp. Khi sắp các đường ngắn nhất tới và từ một đỉnh trong chu trình 0, hai đoạn có thể giao lại một đỉnh. Một đỉnh liên quan vì thế chưa chắc thuộc một đường đơn tối ưu.

### 5.3. Ví dụ đỉnh liên quan nhưng không thuộc đường đơn s,t

Cho:

~~~text
s -> a, w=1
a -> b, w=0
b -> a, w=0
a -> t, w=1
~~~

b thỏa d_s[b]+d_t[b]=2=D. Có hành trình tối ưu:

~~~text
s -> a -> b -> a -> t
~~~

Nhưng một đường đơn s→t không thể qua b vì phải quay lại a. Điều này nhắc ta không dùng từ “mọi đường đơn” khi chỉ mới chứng minh cho hành trình.

### 5.4. Chu trình không liên quan cần được loại

Nếu có thêm nhánh:

~~~text
s -> x, w=0
x -> x, w=0
~~~

nhưng từ x không thể tới t, chu trình ấy không tạo thêm nghiệm tới t. d_t[x] là INF nên x bị loại.

Nếu một chu trình 0 chỉ nằm trên một lộ trình có chi phí cao hơn D, các đỉnh ấy cũng không thỏa tổng D và bị loại.

Kiểm tra chu trình trên toàn đồ thị hoặc toàn đồ thị cạnh chặt từ s có thể báo vô hạn sai cho cặp đích đang hỏi. H cần được giới hạn đúng trước khi kết luận.

## 6. Số nghiệm hữu hạn, vô hạn và thứ tự đếm

### 6.1. Nếu H là DAG

H không có chu trình nên mỗi hành trình s→t trong H là một đường đơn. Số nghiệm hữu hạn, nhưng có thể tăng theo cấp số nhân theo n.

Đặt:

~~~text
ways[s]=1
ways[v]=0 với v khác s
~~~

Duyệt topo của H. Với mỗi cạnh u→v:

~~~text
ways[v] += ways[u]
~~~

Nếu đếm theo modulo M, lấy modulo ở mỗi phép cộng.

Mọi tiền nhiệm của v đứng trước v, nên ways[v] đã hoàn tất trước lúc truyền sang các đỉnh phía sau. Cạnh 0 không cản cách này nếu H vẫn không có chu trình.

Tiêu chuẩn tồn tại topo là không có chu trình có hướng; không phải trọng số dương. Có thể dùng Kahn để kiểm tra số đỉnh xuất đủ trên H, theo nền tảng trong [cp-algorithms: Topological Sorting](https://cp-algorithms.com/graph/topological-sort.html).

### 6.2. Nếu H có chu trình

Mỗi cạnh chặt có w=d_s[v]−d_s[u]. Cộng quanh chu trình cho tổng 0. Với trọng số không âm, mọi cạnh trên chu trình ấy đều phải có trọng số 0.

Mọi đỉnh của H nằm trên một hành trình tối ưu s→t. Có thể tới chu trình, đi quanh nó k lần rồi tiếp tục tới t, với mọi k≥0. Tổng chi phí không đổi.

Do đó:

~~~text
số hành trình tối ưu = vô hạn
số cạnh lớn nhất của hành trình tối ưu = không bị chặn
~~~

Điều này không có nghĩa chi phí tối ưu là −∞. D vẫn hữu hạn; chỉ số lựa chọn và số lần lặp không bị chặn.

### 6.3. Nếu đề chỉ đếm đường đơn

Không báo INFINITE cho số đường đơn. Phải giữ ràng buộc không lặp đỉnh, và cách đếm DP trên DAG không áp dụng trực tiếp khi H có chu trình.

Co mỗi SCC 0 thành một đỉnh có thể tạo DAG, nhưng chưa cho biết có bao nhiêu đường đơn đi bên trong SCC giữa các điểm vào–ra. Không gán mỗi thành phần “một cách” rồi nhân để đếm đúng mọi đường đơn.

Nếu đề bảo đảm trọng số dương hoặc H là DAG, vấn đề này biến mất. Nếu không, cần xem ràng buộc và yêu cầu chính xác thay vì đổi ngầm định nghĩa nghiệm cho vừa một công thức.

### 6.4. Dijkstra gộp ways khi cạnh dương

Với w>0, mọi tiền nhiệm tối ưu của v có khoảng cách nhỏ hơn d_s[v] và được xử lý trước v.

Có thể gộp ngay:

~~~text
nếu candidate < d[v]:
    d[v]=candidate
    ways[v]=ways[u]

nếu candidate == d[v]:
    ways[v]+=ways[u]
~~~

Dùng hai nhánh loại trừ nhau, chỉ push trạng thái mới khi nhãn giảm. Khi khoảng cách bằng nhau, chỉ cộng thống kê, không cần push lại trong mô hình cạnh dương.

Bài [CSES: Investigation](https://cses.fi/problemset/task/1202) là một ví dụ yêu cầu đồng thời chi phí nhỏ nhất, số phương án và số cạnh ít/nhiều nhất với trọng số cạnh dương. Chính miền trọng số cần được giữ khi áp dụng kiểu DP đi cùng Dijkstra.

### 6.5. Phản ví dụ khi chỉ có cạnh 0 nhưng không có chu trình

Cho nhãn s=1, a=2, b=3, t=4:

~~~text
s -> a, w=0
s -> b, w=0
b -> a, w=0
a -> t, w=1
~~~

Có hai đường tối ưu tới t: s→a→t và s→b→a→t.

Heap so cặp (distance,id) có thể pop a trước b vì cả hai cách s bằng 0. a truyền ways=1 tới t. Sau đó b cộng thêm một cách vào a, nhưng a đã truyền xong. Nếu không có cơ chế phụ thuộc phù hợp, t chỉ nhận 1 thay vì 2.

H trong ví dụ là DAG. Cách sửa rõ ràng là tính khoảng cách trước rồi đếm theo topo H, thay vì giả định thứ tự pop theo distance và id là topo.

Đẩy lại mọi nhãn bằng nhau không phải một cách sửa tổng quát: chu trình 0 có thể làm lặp vô hạn và các số đếm có thể bị cộng lại nhiều lần.


## 7. Chọn ít cạnh nhất trong các nghiệm cùng chi phí

Sau khi xây H, mọi hành trình s→t trong H có chi phí D. Muốn ít cạnh nhất trong số ấy, chỉ cần coi mỗi cạnh H có chi phí 1 rồi chạy BFS.

Một cách thuận tiện để khôi phục theo hướng s→t:

1. Dựng H đảo.
2. BFS từ t trên H đảo.
3. Lưu hop[u] là số cạnh ít nhất từ u tới t trong H.

Kết quả:

~~~text
minEdges = hop[s]
~~~

Đây là số cạnh, không phải tổng trọng số gốc. Dijkstra đã tối ưu tổng; BFS chỉ tối ưu tiêu chí phụ bên trong tập các phương án đạt tổng D.

### 7.1. Truy vết không bị chu trình 0

Bắt đầu ở u=s. Chọn một cạnh H u→v thỏa:

~~~text
hop[v] = hop[u] - 1
~~~

rồi đi tới v. Lặp đến t.

hop giảm nghiêm ngặt, nên số bước đúng hop[s] và không thể có chu trình. Cách này làm việc ngay cả khi H có chu trình 0 và vô hạn hành trình tối ưu.

Một đường ít cạnh nhất trong H không lặp đỉnh, vì bỏ một vòng sẽ giảm số cạnh mà vẫn giữ chi phí D. Vì thế, nó cũng là một đường đơn tối ưu theo trọng số.

### 7.2. Tối ưu hai mục tiêu có thể thực hiện trực tiếp

Một cách khác là Dijkstra với nhãn cặp:

~~~text
(tổng trọng số, số cạnh)
~~~

Cạnh gốc w tương ứng tăng (w,1); so tổng trước, nếu bằng thì so số cạnh. Cần lưu và kiểm tra trạng thái cũ theo toàn bộ cặp.

Cách ấy trả một nghiệm đạt hai mục tiêu mà không cần xây mọi cạnh tối ưu. Nhưng nó không giữ số lượng tất cả hành trình có chi phí D nếu chúng có nhiều số cạnh khác nhau.

Chọn thiết kế theo yêu cầu: tìm một nghiệm hai tiêu chí và phân tích toàn bộ nghiệm tối ưu là hai mục tiêu có liên hệ nhưng khác nhau.

## 8. Chọn dãy đỉnh theo thứ tự từ điển

Để tránh nhập nhằng, chương trình sẽ ưu tiên theo thứ tự:

1. Tổng trọng số nhỏ nhất.
2. Trong các nghiệm ấy, số cạnh nhỏ nhất.
3. Trong các nghiệm còn lại, dãy nhãn đỉnh nhỏ nhất theo thứ tự từ điển.
4. Nếu dãy đỉnh giống nhau do cạnh song song, chọn dãy mã cạnh nhỏ nhất.

Đây là một hợp đồng cụ thể. Nếu đề chỉ yêu cầu tổng rồi thứ tự từ điển mà không tối ưu số cạnh, không dùng nguyên kết quả này để thay lời giải.

### 8.1. Chọn tham lam sau khi có hop

Tại u, chỉ xét cạnh H u→v với hop[v]=hop[u]−1. Trong các ứng viên ấy:

~~~text
chọn v có nhãn nhỏ nhất
nếu cùng v, chọn edgeId nhỏ nhất
~~~

Mọi ứng viên đều có một cách hoàn tất tới t với đúng số cạnh còn lại và tổng tối ưu. Vì các đường so sánh đang có cùng tiền tố, đỉnh kế tiếp nhỏ nhất quyết định dãy đỉnh tốt hơn ở vị trí khác nhau đầu tiên.

Nếu hai cạnh cùng tới v, chúng đưa về cùng trạng thái còn lại, nên chọn mã nhỏ hơn giữ cùng dãy đỉnh và cải thiện dãy mã cạnh.

Không cần sort các danh sách: quét ứng viên và giữ cặp (to,edgeId) nhỏ nhất là đủ. Đường chọn không lặp đỉnh, nên tổng độ dài các danh sách được quét trong bước khôi phục không vượt số cạnh H.

### 8.2. Vì sao chọn cha có mã nhỏ nhất chưa đủ?

Hai đường có thể là:

~~~text
s -> 9 -> 2 -> t
s -> 1 -> 8 -> t
~~~

Dãy thứ hai nhỏ hơn theo từ điển vì 1<9 ở vị trí khác nhau đầu tiên, dù cha cuối 8 lớn hơn 2.

Chọn parent[t] nhỏ nhất chỉ tối ưu đỉnh ngay trước t, không so toàn bộ tiền tố từ s. Quy tắc local khi đi ngược không tương đương quy tắc lexicographic khi đọc đường xuôi.

### 8.3. Bỏ điều kiện hop có thể đi mãi trong chu trình

Cho:

~~~text
s -> a, w=0
a -> a, w=0
a -> t, w=1
~~~

Nếu a có nhãn nhỏ hơn t, quy tắc “chọn hàng xóm có mã nhỏ nhất trong H” có thể luôn chọn khuyên a→a.

Hơn nữa, khi cho phép hành trình lặp, có thể tồn tại một dãy các hành trình tối ưu mà mỗi lần chèn thêm a lại làm dãy đỉnh nhỏ hơn trước. Không bảo đảm bài “nhỏ nhất từ điển trên mọi hành trình” luôn có một nghiệm nhỏ nhất theo cùng cách diễn giải.

Tối ưu số cạnh trước tạo tập có độ dài cố định và loại vòng bằng hop. Nếu đề yêu cầu đường đơn nhỏ nhất theo từ điển mà không tối ưu số cạnh, cần xử lý ràng buộc không lặp và khả năng hoàn tất trong phần còn lại, không giữ nguyên tham lam trên H có chu trình.

## 9. Chương trình C++17: một cặp nguồn–đích, nhiều nghiệm tối ưu

Chương trình sau xử lý đồ thị có hướng với trọng số không âm. Nó:

- Tính D bằng hai lượt Dijkstra.
- Lọc H bằng khoảng cách xuôi và ngược.
- Dùng Kahn để kiểm tra H có chu trình.
- Đếm hành trình tối ưu modulo 1 000 000 007 nếu hữu hạn.
- Tính số cạnh nhiều nhất nếu hữu hạn.
- Dùng BFS trên H đảo để lấy số cạnh ít nhất.
- Khôi phục một đường theo thứ tự ưu tiên ở mục 8.

Đầu vào:

~~~text
n m source target
m dòng u v w
~~~

Giả thiết:

- 1 ≤ n ≤ 200 000; 0 ≤ m ≤ 400 000.
- 0 ≤ w ≤ 10^12.
- Nhãn đỉnh từ 1 đến n.
- Mã cạnh là thứ tự nhập từ 1 đến m.
- Có thể có cạnh song song và khuyên.
- Hành trình đếm theo dãy cạnh, được phép lặp đỉnh/cạnh.
- s=t chấp nhận hành trình rỗng.

Nếu không tới được, chỉ in UNREACHABLE. Nếu tới được, in:

~~~text
DIST <chi phí>
COUNT <số hành trình modulo M hoặc INFINITE>
MIN_EDGES <số cạnh ít nhất>
MAX_EDGES <số cạnh nhiều nhất hoặc INFINITE>
PATH_VERTICES <dãy đỉnh được chọn>
PATH_EDGES <dãy mã cạnh được chọn>
~~~

COUNT là số của tất cả hành trình đạt chi phí nhỏ nhất; nó không chỉ đếm những đường có MIN_EDGES.

### 9.1. Code đầy đủ

~~~cpp
#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <limits>
#include <queue>
#include <string>
#include <utility>
#include <vector>

using namespace std;
using i64 = long long;

constexpr i64 INF = numeric_limits<i64>::max() / 4;
constexpr i64 MOD = 1000000007LL;

struct Edge {
    int from;
    int to;
    i64 weight;
};

struct Arc {
    int to;
    i64 weight;
};

vector<i64> dijkstra(
    const vector<vector<Arc>>& graph,
    int source
) {
    int n = static_cast<int>(graph.size());
    vector<i64> distance(n, INF);

    using State = pair<i64, int>;
    priority_queue<State, vector<State>, greater<State>> heap;

    distance[source] = 0;
    heap.push({0, source});

    while (!heap.empty()) {
        auto [du, u] = heap.top();
        heap.pop();

        if (du != distance[u]) {
            continue;
        }

        for (const Arc& arc : graph[u]) {
            if (arc.weight > INF - du) {
                continue;
            }

            i64 candidate = du + arc.weight;
            if (candidate < distance[arc.to]) {
                distance[arc.to] = candidate;
                heap.push({candidate, arc.to});
            }
        }
    }

    return distance;
}

void printOneBased(
    const string& label,
    const vector<int>& values
) {
    cout << label;
    for (int value : values) {
        cout << ' ' << value + 1;
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, source, target;
    if (!(cin >> n >> m >> source >> target)) {
        return 0;
    }
    --source;
    --target;

    assert(1 <= n && n <= 200000);
    assert(0 <= m && m <= 400000);
    assert(0 <= source && source < n);
    assert(0 <= target && target < n);

    vector<Edge> edges;
    edges.reserve(m);

    vector<vector<Arc>> graph(n), reverseGraph(n);

    for (int id = 0; id < m; ++id) {
        int u, v;
        i64 w;
        cin >> u >> v >> w;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);
        assert(0 <= w && w <= 1000000000000LL);

        edges.push_back({u, v, w});
        graph[u].push_back({v, w});
        reverseGraph[v].push_back({u, w});
    }

    vector<i64> fromSource = dijkstra(graph, source);
    if (fromSource[target] == INF) {
        cout << "UNREACHABLE\n";
        return 0;
    }

    vector<i64> toTarget = dijkstra(reverseGraph, target);
    i64 bestCost = fromSource[target];

    vector<unsigned char> relevant(n, 0);
    int relevantCount = 0;

    for (int u = 0; u < n; ++u) {
        if (fromSource[u] == INF || toTarget[u] == INF) {
            continue;
        }

        if (fromSource[u] + toTarget[u] == bestCost) {
            relevant[u] = 1;
            ++relevantCount;
        }
    }

    // Hai danh sach nay luu ma canh goc.
    vector<vector<int>> optimal(n), reverseOptimal(n);
    vector<int> indegree(n, 0);

    for (int id = 0; id < m; ++id) {
        const Edge& edge = edges[id];
        int u = edge.from;
        int v = edge.to;

        if (!relevant[u] || !relevant[v]) {
            continue;
        }

        if (fromSource[u] + edge.weight == fromSource[v]) {
            optimal[u].push_back(id);
            reverseOptimal[v].push_back(id);
            ++indegree[v];
        }
    }

    // So canh it nhat toi dich trong do thi toi uu.
    vector<int> hop(n, -1);
    queue<int> pending;

    hop[target] = 0;
    pending.push(target);

    while (!pending.empty()) {
        int v = pending.front();
        pending.pop();

        for (int id : reverseOptimal[v]) {
            int u = edges[id].from;
            if (hop[u] != -1) {
                continue;
            }

            hop[u] = hop[v] + 1;
            pending.push(u);
        }
    }

    assert(hop[source] >= 0);

    // Kahn tren dung tap dinh lien quan.
    queue<int> ready;
    for (int u = 0; u < n; ++u) {
        if (relevant[u] && indegree[u] == 0) {
            ready.push(u);
        }
    }

    vector<int> order;
    order.reserve(relevantCount);

    while (!ready.empty()) {
        int u = ready.front();
        ready.pop();
        order.push_back(u);

        for (int id : optimal[u]) {
            int v = edges[id].to;
            --indegree[v];

            if (indegree[v] == 0) {
                ready.push(v);
            }
        }
    }

    bool infinite =
        static_cast<int>(order.size()) != relevantCount;

    vector<i64> ways(n, 0);
    vector<int> maximumEdges(n, -1);

    if (!infinite) {
        ways[source] = 1;
        maximumEdges[source] = 0;

        for (int u : order) {
            // Khong dung ways[u] == 0 de kiem tra toi duoc.
            if (maximumEdges[u] == -1) {
                continue;
            }

            for (int id : optimal[u]) {
                int v = edges[id].to;
                ways[v] = (ways[v] + ways[u]) % MOD;
                maximumEdges[v] =
                    max(maximumEdges[v], maximumEdges[u] + 1);
            }
        }
    }

    // Chon duong toi uu it canh, roi nho nhat theo day dinh.
    vector<int> vertexPath{source};
    vector<int> edgePath;

    int u = source;
    while (u != target) {
        int selected = -1;

        for (int id : optimal[u]) {
            int v = edges[id].to;

            if (hop[v] == -1 || hop[v] != hop[u] - 1) {
                continue;
            }

            if (selected == -1
                || pair<int, int>{v, id}
                   < pair<int, int>{edges[selected].to, selected}) {
                selected = id;
            }
        }

        assert(selected != -1);
        edgePath.push_back(selected);
        u = edges[selected].to;
        vertexPath.push_back(u);
    }

    assert(static_cast<int>(edgePath.size()) == hop[source]);

    cout << "DIST " << bestCost << '\n';
    if (infinite) {
        cout << "COUNT INFINITE\n";
    } else {
        cout << "COUNT " << ways[target] << '\n';
    }

    cout << "MIN_EDGES " << hop[source] << '\n';

    if (infinite) {
        cout << "MAX_EDGES INFINITE\n";
    } else {
        cout << "MAX_EDGES " << maximumEdges[target] << '\n';
    }

    printOneBased("PATH_VERTICES", vertexPath);
    printOneBased("PATH_EDGES", edgePath);

    return 0;
}
~~~

### 9.2. Ví dụ hữu hạn với cạnh song song

Đầu vào:

~~~text
5 7 1 5
1 2 1
1 3 1
2 4 1
3 4 1
4 5 1
2 5 2
2 5 2
~~~

Đầu ra:

~~~text
DIST 3
COUNT 4
MIN_EDGES 2
MAX_EDGES 3
PATH_VERTICES 1 2 5
PATH_EDGES 1 6
~~~

Bốn nghiệm theo cạnh:

~~~text
1 -> 2 -> 4 -> 5
1 -> 3 -> 4 -> 5
1 -> 2 -> 5, dùng cạnh mã 6
1 -> 2 -> 5, dùng cạnh mã 7
~~~

Hai đường qua 4 có ba cạnh; hai đường trực tiếp từ 2 sang 5 có hai cạnh. Trong hai lựa chọn cùng dãy đỉnh 1,2,5, code chọn cạnh mã 6.

Nếu đề chỉ đếm dãy đỉnh, đáp án số lượng ở ví dụ là 3. Code đã tuyên bố đếm theo cạnh nên giữ 4.

### 9.3. Ví dụ vô hạn hành trình nhưng vẫn có đường để in

Đầu vào:

~~~text
4 5 1 4
1 2 1
2 3 0
3 2 0
2 4 1
1 4 2
~~~

Đầu ra:

~~~text
DIST 2
COUNT INFINITE
MIN_EDGES 1
MAX_EDGES INFINITE
PATH_VERTICES 1 4
PATH_EDGES 5
~~~

Có thể lặp 2→3→2 tùy ý trước khi đi 2→4. Mọi hành trình ấy có tổng 2.

Đường 1→4 có cùng tổng và chỉ một cạnh nên được chọn. Chu trình không ngăn việc khôi phục một nghiệm đơn; nó ngăn việc báo một số lượng hành trình hữu hạn.

### 9.4. Khi s=t

Nếu không có chu trình 0 liên quan tới s:

~~~text
DIST 0
COUNT 1
MIN_EDGES 0
MAX_EDGES 0
PATH_VERTICES s
PATH_EDGES
~~~

COUNT=1 là hành trình rỗng. Những cạnh trọng số dương rời s rồi quay về có tổng dương nên không thuộc H khi D=0.

Nếu có chu trình 0 đi được từ s và quay về s, COUNT và MAX_EDGES là INFINITE. Đường ít cạnh nhất vẫn là hành trình rỗng, nên phần PATH không lặp chu trình.

## 10. Vì sao các bước trong chương trình đúng?

### 10.1. Hai bảng khoảng cách

Mọi trọng số không âm, nên hai lượt Dijkstra tính đúng fromSource và toTarget. Lượt thứ hai dùng đồ thị đảo, bảo toàn tổng trọng số trên các đường đi ngược.

Bộ lọc trạng thái cũ đứng trước vòng cạnh, và chỉ push khi giảm nhãn. Cạnh 0 không tạo vô hạn bản ghi bằng nhau.

### 10.2. Bộ lọc đỉnh và cạnh

Một đỉnh được giữ khi chi phí tốt nhất để qua nó rồi tới t bằng D. Một cạnh được giữ khi nối đúng hai nhãn từ nguồn mà không tăng dư chi phí.

Theo các lập luận ở mục 5, H chứa mọi hành trình tối ưu và mỗi hành trình trong H từ s tới t có tổng D. Mọi đỉnh liên quan đều tới được từ s và có thể đi tiếp tới t bằng H.

Bởi vậy, một chu trình H luôn có thể được chèn vào một hành trình s→t. Không có chu trình “ở vùng xa không ảnh hưởng đáp án” còn sót trong tập được kiểm tra.

### 10.3. Kahn và đếm

Kahn chỉ xét các đỉnh relevant và giảm bậc vào theo từng cạnh H, bao gồm cạnh song song.

Nếu đủ số đỉnh, order là topo. DP đếm mỗi đường theo cạnh cuối của nó, và maximumEdges lấy max số cạnh của các tiền tố. Mọi tiền nhiệm đã hoàn tất trước đỉnh nên hai thống kê đúng.

Nếu thiếu đỉnh, H có chu trình. Tổng chu trình bằng 0 nên có vô hạn hành trình tối ưu và không có số cạnh lớn nhất hữu hạn.

### 10.4. Số cách modulo bằng 0 không có nghĩa không tới được

Một đỉnh có thể có đúng một bội của MOD đường tới nó. Khi lấy modulo, ways[u]=0 dù có nhiều đường.

Nếu bỏ qua đỉnh bằng điều kiện ways[u]==0, có thể làm sai các thống kê khác như maximumEdges và làm hỏng thiết kế khi có thêm trường dữ liệu.

Code dùng maximumEdges[u]==−1 để biểu diễn trạng thái chưa có đường trong DP. Mọi thống kê reachability cần tách khỏi phần dư của số lượng.

COUNT=0 trong đầu ra hữu hạn có thể chỉ là phần dư 0. Không đọc nó thành “không có nghiệm” khi DIST đã hữu hạn.

### 10.5. Khôi phục tham lam

BFS đảo tính đúng số cạnh còn ít nhất hop. Tại mỗi đỉnh chưa là t, tồn tại một cạnh giảm hop đi 1 trên một đường BFS tối ưu.

Chọn đỉnh đến nhỏ nhất trong tập ấy giữ khả năng hoàn tất đúng hop[s] cạnh và tối ưu vị trí khác nhau đầu tiên của dãy đỉnh. Chọn mã nhỏ nhất giữa các cạnh cùng đầu đến không thay đổi phần đường có thể hoàn tất.

hop giảm ở mọi bước nên đường kết thúc ở t, không lặp đỉnh. Điều này đúng cả khi H có chu trình, khác với việc DFS tùy ý trên mọi cạnh chặt.

## 11. Kiểu số và độ phức tạp

### 11.1. Cận khoảng cách

Với n≤200000 và 0≤w≤10^12, một khoảng cách ngắn nhất hữu hạn có thể chọn đường đơn, dài tối đa n−1 cạnh:

~~~text
distance < 2*10^17
~~~

fromSource[u]+toTarget[u] nhỏ hơn 4*10^17 khi cả hai hữu hạn. Các phép cộng fromSource[u]+weight cũng nằm trong miền long long với ràng buộc đã cho.

INF=LLONG_MAX/4 lớn hơn các đáp án hữu hạn. Dijkstra kiểm tra phép cộng trước khi thực hiện, còn bộ lọc relevant kiểm tra INF trước khi cộng hai bảng.

Thay ràng buộc thì phải kiểm tra cả tổng hai khoảng cách, không chỉ một đường. Một sentinel lớn không tự giải quyết tràn hoặc việc đáp án chạm sentinel.

### 11.2. Cận số cạnh và số lượng

hop và maximumEdges hữu hạn không vượt n−1 nên int đủ theo ràng buộc. Trong trường hợp vô hạn, không cố lưu một số cực lớn thay cho trạng thái INFINITE.

ways luôn chuẩn hóa trong [0,MOD). Hai phần dư cộng với nhau vừa long long. Không lấy modulo distance: phần dư sẽ làm sai thứ tự và đẳng thức tối ưu.

Số lượng chính xác có thể rất lớn; code chỉ hứa phần dư khi hữu hạn. Muốn số chính xác cần kiểu số khác và chi phí tính trên số lớn.

### 11.3. Thời gian

Hai lượt Dijkstra dùng heap lưu nhiều bản ghi có cận trực tiếp:

~~~text
O(n + (m+1)*log(m+2))
~~~

mỗi lượt trong mô hình cạnh song song tổng quát. Với đồ thị đơn, thường viết O((n+m)log n).

Các bước còn lại:

| Bước | Chi phí |
|---|---|
| Lọc relevant và dựng H | O(n+m) |
| BFS đảo tính hop | O(n+m) |
| Kahn | O(n+m) |
| DP khi hữu hạn | O(n+m) |
| Chọn đường và xuất một nghiệm | O(n+m), kể cả quét ứng viên |

Bước chọn đường chỉ đi qua các đỉnh khác nhau, nên tổng số cạnh ra được quét không vượt m. Nó không tìm đường bằng BFS lại ở từng bước.

Tổng thời gian vẫn do hai lượt Dijkstra chi phối theo cận trên, cộng thời gian đầu vào và đầu ra.

### 11.4. Bộ nhớ

Chương trình giữ graph, reverseGraph, edges, optimal, reverseOptimal và các mảng theo đỉnh. Mỗi cạnh có số bản sao hằng, nên bộ nhớ O(n+m).

Hệ số thực tế đáng kể: hai đồ thị trọng số, hai danh sách mã cạnh và nhiều đối tượng vector. Cần tính sizeof bản ghi, capacity và giới hạn bộ nhớ cụ thể trước khi dùng n,m tối đa.

Nếu đề chỉ cần một đường bất kỳ, dùng một lượt đường đi với parent sẽ ngắn và ít dữ liệu hơn. Toàn bộ chương trình này được xây cho yêu cầu phân tích nhiều nghiệm cùng chi phí; không bắt buộc giữ mọi bảng khi mục tiêu nhỏ hơn.


## 12. Khôi phục nghiệm trong các thuật toán khác

Mảng cha là một ý tưởng chung, nhưng thời điểm ghi và dữ liệu cần lưu phụ thuộc thuật toán.

### 12.1. BFS trên đồ thị đơn vị

Khi phát hiện v lần đầu từ u:

~~~text
distance[v]=distance[u]+1
parent[v]=u
~~~

Muốn đếm mọi đường ít cạnh nhất:

~~~text
nếu v chưa được phát hiện:
    gán distance[v]=distance[u]+1
    ways[v]=ways[u]
    đưa v vào queue

ngược lại nếu distance[v]=distance[u]+1:
    ways[v]+=ways[u]
~~~

BFS xử lý hết lớp k trước khi lấy các đỉnh lớp k+1 ra xử lý. Mọi tiền nhiệm của một đường ít cạnh nhất tới v đều ở lớp trước, nên số cách v hoàn tất đúng lúc.

Không đặt nhánh cộng ways ngang hàng với điều kiện phát hiện khiến một cạnh vừa gán ways lại được cộng thêm lần nữa. Dùng if / else if theo ý nghĩa trên.

Cạnh song song vẫn được đếm nhiều lần nếu mỗi bản ghi là một lựa chọn cạnh. Với đồ thị vô hướng đơn vị, các cạnh tối ưu tăng distance 1 theo hướng từ nguồn nên không tạo chu trình trong đồ thị đường ngắn nhất.

### 12.2. Đường ngắn nhất trên DAG

Duyệt topo và gán parent trong nhánh giảm khoảng cách. Nếu cần ways, cộng từ mọi cạnh đạt cùng nhãn tối ưu trước khi xử lý đỉnh nhận.

Topo bảo đảm hoàn tất cả khoảng cách và số cách ở mỗi đỉnh, kể cả cạnh âm hoặc 0. Không cần sắp thêm theo distance.

Cạnh trong một đường parent luôn đi tiến theo topo. Điều này giúp truy vết không vòng, dù distance ở các đỉnh có thể lên xuống.

### 12.3. Bellman–Ford và chu trình âm

Có thể gán parent khi nới lỏng thành công. Tuy nhiên, nếu một chu trình âm tới được từ s và có thể đi tiếp tới t, chi phí tới t không có min hữu hạn theo nghĩa hành trình.

Một mảng nhãn đang giảm không phải một nghiệm tối ưu. Parent có thể dẫn vào chu trình thay vì về nguồn.

Cần phân loại đích:

- Không tới được.
- Tới được với chi phí hữu hạn.
- Bị ảnh hưởng bởi chu trình âm, nên chi phí không bị chặn dưới.

Chỉ khôi phục đường tối ưu hữu hạn sau khi thuật toán xác định đúng loại. Việc có chu trình âm ở một phần không liên quan không tự làm mọi cặp nguồn–đích mất đáp án hữu hạn; phải xét quan hệ tới được.

Chu trình âm và chu trình 0 có ý nghĩa khác nhau:

~~~text
chu trình âm liên quan:
    không có chi phí nhỏ nhất hữu hạn

chu trình 0 liên quan, không có ảnh hưởng chu trình âm:
    chi phí nhỏ nhất có thể hữu hạn
    nhưng số hành trình tối ưu có thể vô hạn
~~~

Không gộp cả hai thành một thông báo “nhiều đường” rồi in một số tùy ý.

### 12.4. Floyd–Warshall với bảng bước kế tiếp

Khi cần nhiều cặp nguồn–đích và n đủ nhỏ, có thể giữ:

~~~text
nextHop[i][j] = đỉnh đi tới ngay sau i
               trên một đường đang giữ từ i tới j
~~~

Khởi tạo một cạnh i→j được chọn bằng nextHop[i][j]=j. Các cặp không có đường trực tiếp giữ −1. Đường rỗng i→i được xử lý theo quy ước riêng.

Khi một đường qua k cải thiện nghiêm ngặt:

~~~text
nếu d[i][k] và d[k][j] hữu hạn:
    candidate=d[i][k]+d[k][j]

    nếu candidate<d[i][j]:
        d[i][j]=candidate
        nextHop[i][j]=nextHop[i][k]
~~~

Truy vết đi xuôi:

~~~text
u=s
ghi u

trong khi u!=t:
    u=nextHop[u][t]
    ghi u
~~~

Phải kiểm tra cặp có đáp án hữu hạn trước. Nếu một chu trình âm nằm trên lộ trình s→t, không dùng bảng này để in một đường tối ưu hữu hạn.

nextHop ghi bước đầu của đoạn i→k, khác parent ghi bước cuối của một đường tới đỉnh. Trộn hai công thức khiến truy vết sai hướng.

Nếu cần mã cạnh, giữ thêm mã bước đầu hoặc một cấu trúc truy vết tương ứng. Chỉ có nextHop theo đỉnh không phân biệt được các cạnh song song cùng hai đầu.

Không cập nhật bằng điều kiện ≤ một cách tùy ý, nhất là khi k=i và d[i][i]=0: một đường bằng nhau có thể làm nextHop trỏ về chính i rồi truy vết không tiến. Quy tắc hòa cần được thiết kế, không thêm vào công thức min theo thói quen.

## 13. Liệt kê mọi nghiệm có thể rất đắt

### 13.1. Đồ thị nhỏ không có nghĩa ít đường

Tạo k mô-đun nối tiếp. Mỗi mô-đun có hai nhánh bằng tổng trọng số rồi nhập lại trước mô-đun tiếp theo.

Mỗi mô-đun có 2 lựa chọn độc lập:

~~~text
số đường tối ưu = 2^k
~~~

Có thể xây mô hình ấy với số đỉnh và cạnh chỉ tuyến tính theo k. Vì vậy, một đồ thị vài trăm đỉnh có thể mô tả số đường không thể in hết.

Một chương trình tìm khoảng cách O(m log n) không kéo theo chương trình “in mọi đường” cùng cận. Thời gian ít nhất phải tỷ lệ số ký tự hoặc số cạnh được xuất trên mọi nghiệm.

### 13.2. Liệt kê trên H là DAG

Nếu H là DAG và đề cho phép in mọi nghiệm trong giới hạn nhỏ:

~~~text
enumerate(u):
    nếu u=t:
        xuất đường đang giữ
        kết thúc nhánh

    với từng cạnh u->v trong H:
        thêm cạnh và v vào đường
        enumerate(v)
        bỏ cạnh và v khỏi đường
~~~

Mỗi nhánh theo một lựa chọn cạnh. Nếu có cạnh song song, chúng được liệt kê riêng theo hợp đồng đếm cạnh.

Cần giới hạn đầu ra nếu đề yêu cầu tối đa K nghiệm, hoặc dừng theo số nghiệm đã xuất. Không tự tạo một tệp khổng lồ khi mục tiêu chỉ cần một đường.

DFS đệ quy có thể sâu n. Nếu n lớn và thực sự cần liệt kê, có thể dùng khung ngăn xếp gồm đỉnh và chỉ số cạnh kế tiếp, cùng đường đang giữ.

### 13.3. H có chu trình và chỉ muốn đường đơn

Một visited toàn cục sẽ bỏ nhiều đường hợp lệ: một đỉnh có thể cần xuất hiện trong nhiều nghiệm khác nhau.

Để liệt kê đường đơn, cần trạng thái onPath chỉ đánh dấu các đỉnh đang có trên đường hiện tại, rồi gỡ khi quay lui. Cách này tránh lặp đỉnh trong một nghiệm nhưng không bảo đảm số nhánh tìm kiếm nhỏ.

Không dùng onPath để báo số hành trình hữu hạn. Nó đã đổi tập nghiệm từ “cho phép lặp” sang “không lặp”.

Nếu mục tiêu chỉ là một đường tối ưu, dùng parent đúng hoặc hop giúp tránh liệt kê và quay lui không cần thiết.

### 13.4. Giới hạn bộ nhớ khi giữ mọi đường

Trên một dây dài n, giữ một vector đường đầy đủ riêng cho mỗi đỉnh có tổng số phần tử:

~~~text
1+2+...+n = O(n^2)
~~~

Một mảng parent chỉ cần O(n). Khôi phục khi truy vấn trả chi phí theo đường thật sự cần in.

Nếu có nhiều truy vấn lặp lại một đích và việc lưu cache được phép, có thể cân nhắc, nhưng phải tính tổng dữ liệu cache. Không đổi một bài tuyến tính bộ nhớ thành bậc hai chỉ để tránh vài lượt parent.

## 14. Số đếm modulo, tính duy nhất và chọn nghiệm thứ k

### 14.1. Phần dư 1 không chứng minh nghiệm duy nhất

Nếu đếm modulo M, kết quả 1 có thể đến từ:

~~~text
1, M+1, 2M+1, ...
~~~

Tương tự, phần dư 0 không có nghĩa không có đường.

Nếu chỉ hỏi có đúng một nghiệm hay không và H là DAG, có thể đếm bão hòa tại 2:

~~~text
capped[v] = min(2, tổng capped[u] từ các cạnh đi vào)
~~~

Ý nghĩa:

~~~text
0: không có nghiệm
1: đúng một nghiệm
2: có ít nhất hai nghiệm
~~~

Khởi tạo capped[s]=1 rồi duyệt topo. Bản sao cạnh được tính theo định nghĩa nghiệm đã chọn.

Nếu H có chu trình liên quan và đếm hành trình, đã có vô hạn nên chắc chắn không duy nhất. Nếu đếm đường đơn, một chu trình liên quan không tự chứng minh có nhiều đường đơn s→t; cần phân tích đúng loại nghiệm.

### 14.2. Phát hiện một nghiệm khác mà không in tất cả

Một cách kiểm tra trên DAG là đếm capped tại 2, thay vì sinh toàn bộ đường để xem có đường thứ hai.

Nếu cần trả một nghiệm khác với đường đã có, có thể dùng cấu trúc H và tìm một điểm rẽ phù hợp theo tiêu chí của đề. Mã cạnh song song cũng có thể tạo một nghiệm khác dù dãy đỉnh giống nhau.

Không loại toàn bộ các cạnh của đường thứ nhất rồi tìm lại để hỏi “có đường khác không?”. Một đường khác có thể chia sẻ hầu hết cạnh với đường cũ, nên phép xóa ấy quá mạnh.

### 14.3. Chọn hành trình thứ k theo dãy mã cạnh trên DAG

Giả sử H là DAG, các nghiệm được sắp theo thứ tự từ điển của dãy mã cạnh, và chỉ có hữu hạn nghiệm.

Duyệt topo ngược để tính:

~~~text
suffix[t]=1

suffix[u] = tổng suffix[v]
            trên từng cạnh u->v trong H
~~~

Mọi nghiệm từ u được chia thành nhóm theo cạnh đầu. Sắp các cạnh ra theo mã:

1. Với cạnh u→v, có suffix[v] nghiệm trong nhóm ấy.
2. Nếu k lớn hơn số nghiệm của nhóm, trừ nhóm khỏi k và xét cạnh kế.
3. Nếu k nằm trong nhóm, chọn cạnh ấy và tiếp tục ở v.
4. Khi tới t, hoàn tất nghiệm.

Không dùng suffix lấy modulo để so với k. Phần dư có thể nhỏ hơn k dù số nghiệm thật rất lớn.

Có thể bão hòa suffix tại K, với K là hạng lớn nhất cần xử lý. Khi cộng, dùng phép cộng bão hòa tránh tràn, chẳng hạn kiểm tra a≥K−b trước khi cộng các số không âm đã chặn tại K.

Quy tắc xếp ở đây là theo dãy mã cạnh. Nếu xếp theo toàn bộ dãy đỉnh trước rồi mới tới dãy cạnh, những nhóm từ cạnh song song có thể cần được tổ chức khác. Không chuyển một phép xếp local sang một thứ tự toàn đường khác mà chưa chứng minh.

### 14.4. Chọn nghiệm thứ k khác bài k đường ngắn nhất

Ở đây mọi nghiệm được chọn đều có cùng chi phí D. Chỉ số k là hạng trong tập tối ưu.

Bài “k đường ngắn nhất” có thể yêu cầu cả những hành trình có chi phí lớn hơn D sau khi đã hết các nghiệm tối ưu. Nó cần thuật toán và định nghĩa riêng về lặp đỉnh, cạnh song song và thứ tự hòa.

Không lặp truy vết parent k lần để tạo k nghiệm khác nhau. Parent đơn chỉ giữ một lựa chọn.

## 15. Chọn lượng dữ liệu phù hợp yêu cầu

| Đề cần gì? | Thiết kế thường đủ |
|---|---|
| Một đường BFS bất kỳ | Parent khi phát hiện lần đầu |
| Một đường Dijkstra bất kỳ | Parent trong nhánh giảm nhãn, stale check đúng |
| Một đường trên DAG | Parent khi nới lỏng theo topo |
| Số đường tối ưu, cạnh dương | Dijkstra kết hợp thống kê hoặc DP trên H |
| Cạnh 0, H vẫn DAG | Tính khoảng cách rồi topo H để đếm |
| H có chu trình, đếm hành trình | Phân biệt vô hạn sau lọc đúng s,t |
| Ít cạnh nhất trong các nghiệm tối ưu | BFS trên H hoặc nhãn nhiều tiêu chí |
| Một đường lexicographic sau khi tối ưu số cạnh | Hop tới đích rồi tham lam có điều kiện |
| Chỉ cần biết duy nhất hay nhiều | Đếm bão hòa, không dùng phần dư làm chứng cứ |
| In mọi nghiệm | Tính theo đầu ra và giới hạn tập nghiệm |

Không nhất thiết xây toàn bộ chương trình ở mục 9 nếu đề chỉ hỏi một đường. Ngược lại, không giữ parent đơn rồi hứa có thể đếm mọi phương án mà không bổ sung dữ liệu.

Điều kiện trọng số và cấu trúc quyết định thứ tự tổng hợp. Một công thức ways[v]+=ways[u] đúng trên DAG có thể sai nếu dùng cùng dòng code trong một thứ tự không bảo đảm tiền nhiệm đã hoàn tất.

## 16. Tự tạo ca kiểm thử

Các ca dưới đây giúp người học kiểm tra đúng từng yêu cầu. Không chỉ so tổng trọng số rồi bỏ qua đường hoặc số lượng.

### 16.1. Không có đường

Nguồn và đích nằm ở hai vùng không nối theo hướng. Kỳ vọng:

~~~text
UNREACHABLE
~~~

Không lần parent từ đích, không lấy modulo một INF và không in một dãy chỉ chứa t như thể đó là đường.

Thử cả trường hợp có đường t→s nhưng không có đường s→t để bắt việc đảo hướng nhầm.

### 16.2. Một đường duy nhất

Dùng một dây với tổng trọng số tính tay được. Đường phải có đúng các đỉnh và mã cạnh, số đỉnh bằng số cạnh+1.

Thêm cạnh ngoài không nằm trên đường tối ưu. Khoảng cách, count và đường chọn không đổi nếu cạnh mới không tạo phương án tốt hơn hoặc hòa.

### 16.3. Hình thoi hai nghiệm

~~~text
s -> a, w=1
s -> b, w=1
a -> t, w=1
b -> t, w=1
~~~

Khoảng cách 2, count 2, minEdges=maxEdges=2.

Đổi thứ tự nhập cạnh không đổi các thống kê. Đường lex theo nhãn phải chọn đầu mút nhỏ hơn trong hai a,b, bất kể cạnh nào được đọc trước.

### 16.4. Cạnh song song

Hai cạnh s→t cùng trọng số 7:

~~~text
count theo cạnh = 2
count theo dãy đỉnh = 1
minEdges=maxEdges=1
~~~

Code chương trình chọn mã nhỏ hơn để in. Thêm một cạnh song song trọng số 9 không làm count tối ưu tăng.

Nếu dùng set mã đỉnh thay cho vector cạnh, bộ kiểm tra phải phát hiện việc gộp nhầm.

### 16.5. Đường cùng tổng nhưng khác số cạnh

~~~text
s -> t, w=4
s -> a, w=1
a -> b, w=1
b -> t, w=2
~~~

Có hai nghiệm tổng 4:

~~~text
minEdges=1
maxEdges=3
~~~

Theo hợp đồng của chương trình, in đường s→t. Một parent Dijkstra bất kỳ có thể giữ một trong hai; không gán khả năng tối ưu số cạnh cho parent nếu chưa cài đặt.

### 16.6. Cạnh 0 trong một DAG

Dùng phản ví dụ s→a=0, s→b=0, b→a=0, a→t=1 với a có nhãn nhỏ hơn b.

Có 2 đường tối ưu. Topo H phải đặt b trước a, dù Dijkstra có thể pop a trước b. Đây là ca phân biệt đúng khoảng cách với đúng số lượng.

Đổi mã đỉnh bằng một hoán vị. Số đường không được đổi, dù thứ tự pop các nhãn bằng nhau có thể thay.

### 16.7. Chu trình 0 liên quan

~~~text
s -> a, w=1
a -> b, w=0
b -> a, w=0
a -> t, w=1
~~~

Chi phí D=2 hữu hạn, count hành trình INFINITE và maxEdges INFINITE. Một đường ít cạnh là s→a→t.

Không coi dãy parent quay vòng là một cách biểu diễn hợp lệ của mọi nghiệm. Chương trình phải in được một đường kết thúc sau số bước hữu hạn.

### 16.8. Chu trình 0 không liên quan

Thêm nhánh s→x=0 và x→x=0 nhưng x không đi tới t. Hoặc đặt chu trình trên một lộ trình có tổng lớn hơn D.

Count tới t vẫn hữu hạn nếu H của nó không có chu trình. Ca này bắt việc kiểm tra chu trình trên quá nhiều đỉnh.

Chỉ một chu trình ở toàn đồ thị không đủ để kết luận vô hạn nghiệm tối ưu cho một cặp s,t.

### 16.9. Nguồn bằng đích

Thử s=t không có cạnh, có khuyên trọng số dương, rồi có khuyên trọng số 0.

- Không có chu trình 0 liên quan: count 1, min/max 0.
- Có khuyên 0: count hành trình vô hạn, max vô hạn, min vẫn 0.
- Dãy đỉnh in một phần tử và dãy cạnh rỗng cho đường ít cạnh.

Nếu đề không chấp nhận hành trình rỗng, đáp án chuẩn phải đổi theo mô hình trước khi thử.

### 16.10. Biên số và mã cạnh

Dùng đường có tổng lớn hơn int 32 bit, ví dụ ba cạnh 10^12. Kiểm tra DIST, bộ lọc H và tổng đường chứng thực đều dùng long long.

Cho các mã cạnh không theo thứ tự đỉnh hoặc trọng số. Truy vết phải đọc đúng edges[id], không nhầm vị trí sau một lần sort.

Một tổng D nhỏ do mô hình có cạnh âm không chứng minh các tổng trung gian nhỏ. Nếu thử biến thể DAG hoặc Bellman–Ford, phân tích lại kiểu số theo toàn bộ đường.

### 16.11. Đối chiếu trên đồ thị dương nhỏ

Với n nhỏ và trọng số dương:

1. Liệt kê các đường đơn s→t bằng quay lui.
2. Tính tổng trọng số mỗi đường.
3. Lấy min D.
4. Đếm các đường đạt D theo mã cạnh.
5. Tính số cạnh min/max.
6. Sắp các đường theo đúng tiêu chí chương trình để đối chiếu nghiệm in.

Vì trọng số dương, hành trình tối ưu không lặp đỉnh, nên liệt kê đường đơn đủ làm chuẩn cho count.

Giữ n nhỏ, chẳng hạn không quá 7. Bộ kiểm tra có thể tốn theo số đường; nó không phải lời giải hiệu quả cho đầu vào lớn.

### 16.12. Đối chiếu trường hợp cạnh 0

Nếu sinh DAG với cạnh 0, vẫn có thể liệt kê mọi đường vì không có vòng. So sánh count và thống kê như trên.

Nếu sinh đồ thị có chu trình 0, không dùng việc DFS đường đơn trả một số hữu hạn để bác COUNT INFINITE của hành trình. Hai bộ đang đếm tập khác nhau.

Có thể kiểm tra độc lập H bằng thành phần liên thông mạnh hoặc tìm chu trình trên phần liên quan. Nếu có chu trình, tạo các hành trình lặp 0,1,2 vòng và kiểm tra chúng thật sự có cùng tổng D.

Một số ví dụ lặp không thay cho chứng minh vô hạn, nhưng giúp xác nhận code đã giữ đúng các cạnh của chu trình liên quan.

### 16.13. Kiểm tra đường chứng thực

Với đường đã in:

~~~text
đỉnh đầu=s
đỉnh cuối=t
số đỉnh=số cạnh+1
mỗi mã cạnh đúng hướng giữa hai đỉnh liên tiếp
tổng trọng số=D
~~~

Đối với chương trình còn kiểm tra:

~~~text
số cạnh=hop[s]
hop giảm 1 ở mỗi bước
không lặp đỉnh
mọi cạnh thuộc H
~~~

Muốn kiểm tra lex, tại mỗi bước xác nhận không có cạnh ứng viên nào có cặp (to,id) nhỏ hơn cạnh đã chọn mà vẫn giảm hop. Điều này kiểm tra đúng quy tắc tham lam đã chứng minh.

Chỉ nhìn count đúng không xác nhận PATH đúng. Chỉ nhìn PATH đúng cũng không xác nhận count hoặc phát hiện vô hạn.

### 16.14. Ca hiệu năng

Dùng nhiều hình thoi nối tiếp để tạo số đường rất lớn nhưng H vẫn nhỏ. Chương trình đếm modulo phải chạy theo n+m sau bước khoảng cách, không liệt kê mọi phương án.

Dùng nhiều cạnh song song để kiểm tra bộ nhớ và số bản ghi heap. Dùng một chu trình 0 liên quan lớn để kiểm tra Kahn phát hiện vô hạn mà BFS hop và khôi phục vẫn kết thúc.

Nếu yêu cầu in mọi đường, tăng số mô-đun rất ít cũng có thể làm đầu ra vượt xa bộ nhớ. Cần theo đúng giới hạn K hoặc định dạng nộp bài trước khi tạo kết quả.

## 17. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Khoảng cách đúng nhưng đường có tổng sai | Parent hoặc mã cạnh không sửa cùng distance |
| Chỉ sai với cạnh song song | Chỉ lưu đỉnh cha, dùng set hoặc làm thay đổi id |
| PATH không kết thúc trên cạnh 0 | Sửa cha ở nhánh bằng nhau hoặc đi tùy ý trong H |
| Count thiếu trên cạnh 0 dù không có chu trình | Đếm theo thứ tự pop thay vì thứ tự phụ thuộc |
| Count tăng mãi hoặc TLE trên chu trình 0 | Đẩy lại mọi ứng viên bằng khoảng cách |
| Báo INFINITE vì chu trình ở vùng xa | Chưa lọc đúng phần s→t có chi phí D |
| Báo vô hạn số đường đơn | Đã nhầm hành trình với đường không lặp |
| Count 0 bị hiểu là không có nghiệm | Phần dư modulo bị dùng làm reachability |
| Count 1 bị hiểu là duy nhất | Không dùng số đếm chính xác hoặc bão hòa tại 2 |
| Đường lex sai dù cha nhỏ nhất | Tối ưu đỉnh trước cuối không tương đương tối ưu toàn dãy |
| Đường ít cạnh sai | Chỉ tối ưu trọng số, chưa thêm tiêu chí hoặc BFS H |
| Đích không tới được vẫn có dãy một đỉnh | Chưa kiểm tra INF trước truy vết |
| Đường s→s bị ép dùng một cạnh | Chưa chốt quy ước hành trình rỗng |
| Vượt bộ nhớ | Lưu nguyên đường cho mọi đỉnh hoặc giữ mọi nghiệm |
| Vượt thời gian khi in nhiều nghiệm | Không tính kích thước đầu ra |

Khi gỡ lỗi, tách các lớp:

~~~text
1. Khoảng cách fromSource và toTarget
2. Tập relevant
3. Các cạnh H theo mã
4. Kết quả topo hoặc chu trình
5. ways, maximumEdges
6. hop tới đích
7. Cạnh được chọn ở từng bước PATH
~~~

Nếu d_s hoặc d_t sai, những lớp sau không có cơ sở. Nếu hai bảng đúng mà H sai, kiểm tra hướng đồ thị đảo, điều kiện hữu hạn và đẳng thức tổng. Nếu H đúng mà count sai, kiểm tra thứ tự DP, bản sao cạnh và việc lấy modulo.

Không sửa quy tắc phá hòa để che một lỗi reachability. Một nghiệm phải đạt chi phí, tính hợp lệ và các ưu tiên theo đúng thứ tự mà đề đã đặt.

## 18. Bài tập tự luyện

Các đồ thị có hướng; mã cạnh là thứ tự liệt kê. Đếm theo dãy cạnh, cho phép hành trình lặp, trừ khi bài nói khác.

### Bài 1. Khôi phục và count với cạnh song song

Nguồn 1, đích 4:

~~~text
1 -> 2, w=2
1 -> 3, w=1
3 -> 2, w=1
2 -> 4, w=2
1 -> 4, w=4
2 -> 4, w=2
~~~

Tìm D, count, minEdges, maxEdges và đường theo ưu tiên chương trình. Nếu chỉ đếm dãy đỉnh, count đổi thế nào?

### Bài 2. Đếm thiếu vì thứ tự heap

Nguồn 1, đích 4:

~~~text
1 -> 2, w=0
1 -> 3, w=0
3 -> 2, w=0
2 -> 4, w=1
~~~

Viết một topo của H. Vì sao xử lý đỉnh 2 trước đỉnh 3 khi đếm có thể sai, dù khoảng cách đều đã đúng?

### Bài 3. Vô hạn có ảnh hưởng tới t không?

Đồ thị:

~~~text
1 -> 2, w=1
2 -> 5, w=1
1 -> 3, w=0
3 -> 4, w=0
4 -> 3, w=0
~~~

Nguồn 1, đích 5. Count có vô hạn không? Sau đó thêm cạnh 4→5 trọng số 2, kết luận đổi thế nào?

### Bài 4. Hành trình khác đường đơn

Đồ thị:

~~~text
s -> a, w=1
a -> b, w=0
b -> a, w=0
a -> t, w=1
~~~

Có bao nhiêu đường đơn tối ưu? Có bao nhiêu hành trình tối ưu? b có phải đỉnh relevant theo d_s+d_t=D không?

### Bài 5. Không thể suy duy nhất từ modulo

Một chương trình đếm modulo 7 cho kết quả 1. Nêu hai số lượng chính xác khác nhau phù hợp kết quả đó. Nếu chỉ hỏi có đúng một nghiệm không, dùng giới hạn bão hòa nào?

### Bài 6. Cha nhỏ nhất không đủ

So hai dãy:

~~~text
[1,9,2,10]
[1,3,8,10]
~~~

Dãy nào nhỏ hơn từ điển? Cha cuối nhỏ hơn thuộc dãy nào? Vì sao hai tiêu chí khác nhau?

### Bài 7. Hop ngăn chu trình

Trong H có cạnh a→a và a→t. hop[t]=0, hop[a]=1. Cạnh nào được chọn để khôi phục đường ít cạnh từ a tới t? Vì sao khuyên bị loại dù có chi phí 0?

## 19. Phần tự đối chiếu

### Bài 1

~~~text
D=4
~~~

Các phương án theo cạnh:

~~~text
1→4
1→2→4 qua cạnh mã 4
1→2→4 qua cạnh mã 6
1→3→2→4 qua cạnh mã 4
1→3→2→4 qua cạnh mã 6
~~~

Do đó:

~~~text
count=5
minEdges=1
maxEdges=3
đường được chọn: [1,4], mã cạnh [5]
~~~

Nếu chỉ phân biệt dãy đỉnh, có 3: [1,4], [1,2,4], [1,3,2,4].

### Bài 2

Một topo H là:

~~~text
[1,3,2,4]
~~~

Đỉnh 2 có hai cách tới: trực tiếp từ 1 và qua 3. Nếu 2 truyền ways tới 4 trước khi nhận phần từ 3, 4 chỉ được tính một cách trong một cài đặt gộp không có thứ tự đúng.

Khoảng cách của 2 và 3 cùng bằng 0 nên thứ tự tăng distance chưa giải quyết phụ thuộc 3→2.

### Bài 3

Ban đầu, vùng 3↔4 không tới được 5 nên bị loại khỏi H. Chỉ có đường 1→2→5, D=2 và count=1.

Thêm 4→5 trọng số 2 tạo hành trình từ 1 qua chu trình 0 tới 5 có tổng 2. Chu trình nay nằm trên phần tối ưu liên quan, nên count hành trình vô hạn.

### Bài 4

Có đúng một đường đơn tối ưu:

~~~text
s→a→t
~~~

Có vô hạn hành trình bằng cách lặp a→b→a. b relevant vì:

~~~text
d_s[b]=1
d_t[b]=1
D=2
~~~

Điều kiện relevant mô tả khả năng nằm trên hành trình tối ưu, không bảo đảm một đường đơn qua b.

### Bài 5

Số lượng 1 và 8 đều cho phần dư 1 modulo 7. Các số 15,22,... cũng vậy.

Đếm bão hòa tại 2 để phân biệt 0,1 và ít nhất 2, nếu cấu trúc cho phép DP đếm.

### Bài 6

Dãy [1,3,8,10] nhỏ hơn vì tại vị trí khác nhau đầu tiên, 3<9.

Cha cuối nhỏ hơn là 2 của dãy [1,9,2,10]. Ưu tiên cha cuối không so được phần đầu đã quyết định thứ tự từ điển.

### Bài 7

Cạnh a→t thỏa hop[t]=hop[a]−1. Khuyên a→a giữ hop bằng 1, không giảm về 0 nên bị loại.

Chi phí 0 giúp khuyên nằm trong H nhưng không giúp đạt số cạnh ít nhất. Hai tiêu chí được xử lý ở hai bước riêng.

## 20. Các quyết định cần chốt trước khi in hoặc đếm nghiệm

Hãy xác định:

1. Đề cần một nghiệm, mọi nghiệm, số lượng hay nghiệm theo một ưu tiên?
2. Có cho lặp đỉnh/cạnh không, và cạnh song song có tạo nghiệm khác nhau không?
3. Nguồn bằng đích có chấp nhận hành trình rỗng không?
4. Thuật toán khoảng cách có hợp với trọng số và chu trình của đầu vào không?
5. Parent được cập nhật ở đâu, và chứng minh không vòng dựa trên đại lượng nào?
6. Phần các cạnh tối ưu có DAG hay có chu trình liên quan tới đích?
7. Số đếm là chính xác, modulo hay chỉ cần bão hòa?
8. Quy tắc hòa so toàn bộ dãy hay một mục tiêu phụ như số cạnh?
9. Bộ nhớ và thời gian đã tính độ dài các đường xuất ra chưa?

Khoảng cách xác định mức chi phí cần đạt; truy vết cung cấp một đường chứng thực; đồ thị cạnh tối ưu giữ các lựa chọn hòa để phân tích thêm. Tách ba vai trò này giúp chọn đúng dữ liệu cho bài và xử lý cạnh 0, bản sao cạnh cùng nhiều nghiệm mà không đánh đồng một đường cha với toàn bộ không gian lời giải.
