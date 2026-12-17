# Tính đường đi ngắn nhất trên DAG

Một đồ thị có hướng không chu trình, gọi là DAG, cho phép xử lý đường đi ngắn nhất bằng một lượt theo thứ tự topo. Khi xét một đỉnh, mọi đỉnh có cạnh đi vào nó đều đã được xử lý, nên các ứng viên cần thiết đã sẵn sàng. Không cần lấy đỉnh có khoảng cách nhỏ nhất từ heap và cũng không cần lặp nhiều lượt trên toàn bộ cạnh.

Điều kiện đặc biệt này còn cho phép cạnh có trọng số âm. Khoảng cách có thể giảm khi đi qua một cạnh, nhưng mọi đường vẫn tiến về phía sau trong thứ tự topo. Không có chu trình để quay lại một trạng thái đã xử lý hoặc lặp một vòng làm tổng giảm mãi.

Bài học xây lời giải O(n+m) cho một nguồn trên DAG, dùng thuật toán Kahn để tạo thứ tự topo và phát hiện chu trình. Chương trình C++17 giữ khoảng cách, cha và mã cạnh để trả lời truy vấn cũng như khôi phục một đường ngắn nhất. Phần sau mở rộng ý tưởng sang nhiều nguồn, đích cố định, đếm đường và những mô hình lập trình động có thứ tự phụ thuộc.

## 1. DAG cung cấp điều kiện nào?

Gọi:

~~~text
n = số đỉnh
m = số cạnh có hướng
s = nguồn
w(u,v) = trọng số cạnh u -> v
~~~

Một DAG là đồ thị có hướng không có chu trình có hướng. Đồ thị có thể:

- Không liên thông nếu bỏ hướng cạnh.
- Có nhiều đỉnh bậc vào bằng 0.
- Có cạnh song song cùng hướng.
- Có trọng số dương, bằng 0 hoặc âm.
- Có nhãn đỉnh không liên quan tới chiều cạnh.

Khuyên u→u là chu trình độ dài 1 nên không được có trong một DAG. Hai cạnh u→v và v→u cũng tạo chu trình, dù trọng số của chúng có tổng dương.

Cạnh song song u→v cùng hướng không tự tạo chu trình. Hai cạnh vẫn phải được xét riêng khi có trọng số hoặc danh tính khác nhau.

### 1.1. Không có chu trình khác với không có chu trình âm

Một đồ thị có chu trình tổng trọng số 7 không phải DAG, dù chu trình ấy không làm khoảng cách giảm vô hạn.

Thuật toán trong bài cần không có mọi chu trình có hướng để tồn tại thứ tự topo. Nó không chỉ cần không có chu trình âm.

Ngược lại, một DAG có cạnh −100 vẫn không có chu trình âm vì không có chu trình nào. Độ dài đường ngắn nhất hữu hạn tới một đỉnh tới được vẫn được xác định.

### 1.2. Đường không thể lặp đỉnh

Nếu một đường đi theo hướng cạnh quay lại một đỉnh đã qua, đoạn giữa hai lần xuất hiện tạo một chu trình có hướng. Điều này không thể xảy ra trên DAG.

Vì vậy, mọi đường có nhiều nhất n−1 cạnh. Số đường khác nhau có thể rất lớn, nhưng độ dài tính theo số cạnh của từng đường bị chặn.

Sự khác nhau giữa “nhiều đường để lựa chọn” và “mỗi đường có số cạnh hữu hạn” rất quan trọng: ta không liệt kê mọi đường, mà gộp các lựa chọn bằng một công thức min.

## 2. Thứ tự topo là thứ tự phụ thuộc

Một thứ tự topo là một hoán vị:

~~~text
topo[0], topo[1], ..., topo[n-1]
~~~

sao cho với mọi cạnh u→v:

~~~text
position[u] < position[v]
~~~

position[u] là vị trí của u trong topo, không phải mã đỉnh u.

Nếu đã có đường u→…→v với ít nhất một cạnh, u cũng đứng trước v vì mỗi cạnh trên đường đều đi về phía sau.

### 2.1. Nhãn đỉnh không phải thứ tự topo

Cho các cạnh:

~~~text
4 -> 1
1 -> 3
4 -> 2
2 -> 3
~~~

Một thứ tự hợp lệ là:

~~~text
4, 1, 2, 3
~~~

Duyệt nhãn tăng dần 1,2,3,4 không hợp lệ vì các cạnh đi ra từ 4 được xử lý quá muộn.

Nếu đề bảo đảm mọi cạnh đi từ nhãn nhỏ tới nhãn lớn, thứ tự nhãn chính là một thứ tự topo. Nếu không có bảo đảm ấy, phải dựng hoặc chứng minh thứ tự của mình.

### 2.2. Có thể có nhiều thứ tự đúng

Trong ví dụ trên, 4,2,1,3 cũng hợp lệ. Hai đỉnh 1 và 2 không có phụ thuộc trực tiếp hoặc gián tiếp bắt buộc thứ tự giữa chúng.

Các thứ tự topo khác nhau vẫn cho cùng khoảng cách ngắn nhất. Chúng có thể giữ các đường parent khác nhau khi có nhiều đáp án cùng tổng.

Không cần tìm thứ tự topo nhỏ nhất theo từ điển nếu bài chỉ yêu cầu khoảng cách. Việc thêm một heap để ưu tiên nhãn có thể tăng thời gian lên O(n log n+m) mà không giúp mục tiêu chính.

Định nghĩa và tính tồn tại của thứ tự topo trên DAG được trình bày trong [cp-algorithms: Topological Sorting](https://cp-algorithms.com/graph/topological-sort.html). Thứ tự topo sắp theo quan hệ cạnh, không sắp theo trọng số hoặc khoảng cách từ nguồn.

## 3. Dựng topo bằng thuật toán Kahn

### 3.1. Bậc vào còn lại

Đặt:

~~~text
indegree[v] = số cạnh đi vào v chưa được loại khỏi quá trình
~~~

Ban đầu, đếm mọi cạnh u→v bằng cách tăng indegree[v].

Đưa tất cả đỉnh có indegree bằng 0 vào hàng đợi. Chúng không phụ thuộc đỉnh nào còn lại, nên có thể đứng đầu phần thứ tự chưa xây.

Lặp:

~~~text
lấy u khỏi hàng đợi
thêm u vào topo

với mỗi cạnh u -> v:
    indegree[v] -= 1
    nếu indegree[v] == 0:
        đưa v vào hàng đợi
~~~

Mỗi lần lấy u tương đương loại u và mọi cạnh đi ra của nó khỏi đồ thị đang xét.

### 3.2. Phải đưa mọi đỉnh bậc vào 0, không chỉ nguồn s

Nguồn của bài đường đi là điểm xuất phát của đường cần tối ưu. Đỉnh bậc vào 0 là điểm không còn phụ thuộc trong quá trình topo. Hai khái niệm không giống nhau.

Ví dụ:

~~~text
x -> s -> t
~~~

Nếu x không tới được từ s, nó vẫn đứng trước s trong topo. s có bậc vào 1 nên không thể được khởi tạo như một đỉnh bậc vào 0 trong Kahn trên toàn đồ thị.

Khởi tạo queue chỉ bằng s rồi đợi indegree giảm có thể làm những đỉnh phụ thuộc nguồn không bao giờ được đưa vào đúng lúc, hoặc khiến kiểm tra DAG sai.

Code trong bài dựng topo cho mọi đỉnh, rồi dùng distance[s] = 0 để chọn điểm xuất phát riêng trong lượt tối ưu.

### 3.3. Cạnh song song phải được đếm và giảm nhất quán

Nếu có hai cạnh u→v, indegree[v] ban đầu tăng hai lần. Khi xử lý u, duyệt cả hai bản ghi và giảm hai lần.

Nếu đếm hai nhưng chỉ giảm một, v có thể mắc lại dù đồ thị không có chu trình. Nếu đếm một nhưng giảm hai, indegree có thể âm hoặc v được đưa vào quá sớm.

Không unique danh sách cạnh chỉ ở một bước của thuật toán. Nếu muốn gộp cạnh vì một mục tiêu cụ thể, phải xây lại biểu diễn và bậc vào theo cùng quy tắc.

### 3.4. Nhận biết có chu trình

Sau Kahn:

~~~text
nếu topo.size() == n:
    đã có thứ tự topo cho toàn đồ thị
ngược lại:
    đồ thị có chu trình có hướng
~~~

Nếu queue rỗng khi còn đỉnh, mọi đỉnh trong phần còn lại có ít nhất một cạnh đi vào từ phần còn lại. Lần ngược theo các cạnh đi vào hữu hạn đỉnh sẽ gặp lại một đỉnh, tạo chu trình.

Một DAG hữu hạn còn ít nhất một đỉnh thì luôn có đỉnh bậc vào 0. Vì vậy, không thể bị kẹt như trên nếu đồ thị thật sự là DAG.

Các đỉnh còn lại không nhất thiết đều trực tiếp nằm trên chu trình. Một đỉnh phía sau chu trình cũng có thể bị chặn vì phụ thuộc chưa được loại. Kahn phát hiện sự có mặt của chu trình; nó chưa liệt kê chính xác các đỉnh trên từng chu trình.

### 3.5. Giữ hoặc sao chép indegree

Kahn sửa indegree. Nếu cần dùng lại bậc vào ban đầu cho lượt khác, hãy sao chép hoặc đếm lại từ cạnh.

Code sẽ tạo indegree cục bộ từ danh sách kề, nên không vô tình dùng một mảng đã bị giảm về 0 làm bậc vào gốc cho lần gọi tiếp theo.

Một hàng đợi FIFO là đủ. Nó không liên quan tới khoảng cách từ s; đỉnh có nhãn distance rất lớn vẫn có thể đứng trước đỉnh distance nhỏ nếu quan hệ cạnh yêu cầu.

## 4. Công thức đường đi ngắn nhất

Với một đỉnh v khác nguồn, mọi đường từ s tới v kết thúc bằng một cạnh u→v. Vì thế:

~~~text
distance[v]
    = min(distance[u] + w(u,v))
      trên các cạnh u -> v có u tới được từ s
~~~

Nguồn có đường rỗng:

~~~text
distance[s] = 0
~~~

Các đỉnh khác khởi tạo INF.

Nếu không có ứng viên từ một đỉnh tới được, nhãn giữ INF. Một đỉnh có thể có nhiều cạnh đi vào nhưng tất cả đầu kia đều không tới được từ nguồn.

### 4.1. Dạng đẩy kết quả sang đỉnh sau

Không nhất thiết lưu danh sách cạnh đi vào. Khi xử lý u theo topo, duyệt cạnh đi ra u→v và thử:

~~~text
candidate = distance[u] + w

nếu candidate < distance[v]:
    distance[v] = candidate
    parent[v] = u
~~~

Mọi đỉnh tiền nhiệm u đều đứng trước v. Khi tới lượt xử lý v, tất cả cạnh đi vào đã được xét với khoảng cách hoàn tất ở đầu xuất phát.

Đó là lý do chỉ cần duyệt danh sách kề đi ra một lần.

### 4.2. Bỏ đỉnh không tới được trước phép cộng

~~~cpp
if (distance[u] == INF) {
    continue;
}
~~~

Điều kiện phải đứng trước phép cộng.

Với cạnh âm, một biểu thức như INF−100 có thể vẫn nhỏ hơn INF, làm code tưởng vừa tìm được một đường hữu hạn từ một đỉnh không tới được.

INF là trạng thái “không có đường đã tìm”, không phải một số khoảng cách thật để tham gia cộng trừ. Chọn INF lớn không giải quyết lỗi ngữ nghĩa này.

### 4.3. Không khởi tạo mọi đỉnh bằng 0

Nếu đặt mọi distance[v] = 0, thuật toán cho phép bắt đầu từ mọi đỉnh bằng một đường rỗng. Nó không còn giải bài một nguồn s.

Ví dụ:

~~~text
s -> v, w=5
~~~

Đáp án từ s tới v phải là 5. Khởi tạo distance[v] = 0 rồi lấy min sẽ giữ 0, dù không có đường từ s tới v tổng 0.

Khởi tạo tất cả 0 chỉ có ý nghĩa khi bài thật sự cho phép bắt đầu ở mọi đỉnh hoặc một mô hình siêu nguồn phù hợp. Trạng thái khởi tạo là một phần của định nghĩa bài toán.

## 5. Vì sao có thể có trọng số âm?

Dijkstra chốt một đỉnh dựa trên việc nó có khoảng cách tạm nhỏ nhất. Lập luận ấy cần không âm để phần còn lại của một đường không làm tổng giảm dưới nhãn đã chốt.

DAG xử lý dựa trên điều kiện khác: mọi đường có thể đi vào u đều đi qua các đỉnh đứng trước u. Khi tới u trong topo, không còn một tiền nhiệm ở tương lai có thể gửi thêm ứng viên.

Ví dụ:

~~~text
s -> a, w=2
s -> b, w=5
b -> a, w=-10
a -> t, w=3
~~~

Thứ tự topo hợp lệ:

~~~text
s, b, a, t
~~~

Các nhãn:

~~~text
s: 0
b: 5
a: min(2, 5-10) = -5
t: -5+3 = -2
~~~

a có nhãn 2 sớm nhưng không được xử lý trước b vì cạnh b→a buộc b đứng trước a. Do đó, ứng viên −5 đến đúng lúc.

Dãy khoảng cách của các đỉnh khi xử lý có thể là:

~~~text
0, 5, -5, -2
~~~

Nó không tăng dần, và thuật toán vẫn đúng. Thứ tự xử lý là topo, không phải thứ tự trị số distance.

Cách nới lỏng đỉnh theo topo để giải đường ngắn nhất trên DAG, cho phép trọng số âm và chạy tuyến tính, được mô tả trong [Princeton Algorithms: Shortest Paths — Acyclic edge-weighted digraphs](https://algs4.cs.princeton.edu/44sp/index.php). Trong cài đặt số nguyên, ta còn phải bảo đảm các tổng trung gian vừa kiểu số.

## 6. Ví dụ xuyên suốt

Dùng nhãn 1..7, nguồn 1. Các cạnh theo thứ tự:

| Mã | Từ | Đến | Trọng số |
|---:|---:|---:|---:|
| 1 | 1 | 2 | 4 |
| 2 | 1 | 3 | 2 |
| 3 | 3 | 2 | -3 |
| 4 | 2 | 4 | 2 |
| 5 | 3 | 4 | 5 |
| 6 | 4 | 5 | -2 |
| 7 | 2 | 5 | 6 |
| 8 | 3 | 6 | 4 |
| 9 | 5 | 6 | 1 |

Đỉnh 7 cô lập.

Bậc vào ban đầu:

~~~text
đỉnh:     1 2 3 4 5 6 7
indegree: 0 2 1 2 2 2 0
~~~

Kahn dùng queue khởi tạo theo nhãn tăng dần có thể tạo:

~~~text
topo = [1, 7, 3, 2, 4, 5, 6]
~~~

Đỉnh 7 xen trong topo nhưng không ảnh hưởng khoảng cách từ nguồn.

Diễn biến nới lỏng:

| Đỉnh đang xử lý | Nhãn trước khi xử lý | Cải thiện tạo ra |
|---|---:|---|
| 1 | 0 | d[2]=4, d[3]=2 |
| 7 | INF | Bỏ, không có đường từ 1 |
| 3 | 2 | d[2]=-1, d[4]=7, d[6]=6 |
| 2 | -1 | d[4]=1, d[5]=5 |
| 4 | 1 | d[5]=-1 |
| 5 | -1 | d[6]=0 |
| 6 | 0 | Không có cạnh đi ra |

Kết quả:

~~~text
đỉnh:     1  2  3  4  5  6  7
distance: 0 -1  2  1 -1  0 INF
~~~

Một đường ngắn nhất tới 6:

~~~text
1 -> 3 -> 2 -> 4 -> 5 -> 6

tổng = 2 + (-3) + 2 + (-2) + 1 = 0
mã cạnh = [2, 3, 4, 6, 9]
~~~

Khoảng cách −1 là một kết quả hợp lệ ở đỉnh 2 và 5. Vì vậy, không thể dùng −1 vừa làm khoảng cách thật vừa làm dấu hiệu không tới được trong giao diện này.

Khoảng cách 0 tới đỉnh 6 cũng không có nghĩa đỉnh đó là nguồn. Đường có cả cạnh dương và âm có thể có tổng 0.

## 7. Chứng minh đúng theo thứ tự topo

Gọi δ(v) là đáp án thật từ s tới v. Xét các đỉnh lần lượt theo topo.

Bất biến trước khi xử lý u:

1. Khoảng cách của mọi đỉnh đứng trước u đã hoàn tất.
2. Mỗi nhãn hữu hạn được tạo từ một đường thật từ s.
3. Mọi cạnh đi vào u có đầu xuất phát đứng trước u và đã được nới lỏng nếu đầu ấy tới được.

### 7.1. Nguồn và đỉnh đứng trước nguồn

distance[s] = 0 ứng với đường rỗng. Một đường có ít nhất một cạnh từ s quay lại s sẽ là chu trình, nên không tồn tại.

Không có đỉnh nào đứng trước s trong topo mà lại tới được từ s. Nếu có đường s→…→u, topo phải đặt s trước u. Vì vậy, các đỉnh trước s được bỏ với INF là đúng.

### 7.2. Đỉnh tới được khác nguồn

Mọi đường tới u kết thúc bằng một cạnh p→u. p đứng trước u và distance[p] đã đúng.

Khi xử lý p, thuật toán xét ứng viên:

~~~text
δ(p) + w(p,u)
~~~

Nó không bỏ lỡ đường ngắn nhất tới u vì cạnh cuối của một đường ngắn nhất cũng nằm trong tập này. Lấy min các ứng viên cho giá trị không lớn hơn δ(u).

Mặt khác, mỗi ứng viên là độ dài một đường thật nên không nhỏ hơn δ(u). Hai phía cho:

~~~text
distance[u] = δ(u)
~~~

### 7.3. Đỉnh không tới được

Nếu không có đường s→u, không cạnh đi vào nào có thể nối một tiền nhiệm tới được tới u. Nếu có, ghép thêm cạnh ấy sẽ tạo đường tới u.

Mọi nhãn đi vào từ đỉnh không tới được đều bị bỏ trước phép cộng. Vì vậy, u giữ INF, đúng với trạng thái không tới được.

Sau khi xử lý u, không đỉnh nào đứng sau có cạnh quay về u trong một topo hợp lệ. Nhãn u không cần được sửa lại. Quy nạp cho toàn bộ topo chứng minh mọi khoảng cách đúng.

Chứng minh không dùng giả thiết w≥0. Nó dùng việc mọi phụ thuộc đi vào đã xử lý và không có cạnh từ phía sau quay về.

## 8. Kiểu số và INF

Bài minh họa dùng:

~~~text
1 <= n <= 200000
0 <= m <= 400000
|w| <= 10^12
~~~

Vì mọi đường trên DAG có nhiều nhất n−1 cạnh:

~~~text
|tổng trọng số của một đường|
    <= (n-1) * 10^12
    <= 199999000000000000
    < 2*10^17
~~~

Không chỉ đáp án nhỏ nhất, mọi ứng viên hữu hạn được tạo cũng là tổng của một đường trên DAG và nằm trong cận ấy.

Do đó, long long 64 bit đủ cho distance, weight và candidate theo các giả thiết này. Chọn:

~~~cpp
constexpr long long INF =
    numeric_limits<long long>::max() / 4;
~~~

INF lớn hơn mọi tổng đường hữu hạn cần biểu diễn, và −INF nhỏ hơn các tổng âm trong cận.

### 8.1. Chặn chu trình trước khi dựa vào cận đường

Cận n−1 cạnh dựa trên DAG. Code sẽ kiểm tra topo chứa đủ n đỉnh rồi mới gọi phần tính khoảng cách.

Nếu bỏ kiểm tra và chạy trên một đồ thị chu trình, không chỉ thứ tự phụ thuộc sai mà lập luận về tổng ứng viên cũng không còn là hợp đồng đã nêu.

### 8.2. Cộng hai giá trị đúng kiểu

Đúng:

~~~cpp
long long candidate = distance[u] + arc.weight;
~~~

với cả distance[u] và arc.weight là long long và u không mang INF.

Nếu cả hai toán hạng là int, gán kết quả vào long long sau phép cộng không ngăn tràn int trước đó.

Các phép nhân dùng để tính cận cũng phải nâng kiểu trước:

~~~cpp
long long bound = 1LL * (n - 1) * maxAbsoluteWeight;
~~~

Không gọi abs lên giá trị nhỏ nhất của một kiểu nguyên có dấu khi trị tuyệt đối không biểu diễn được trong kiểu ấy. Với miền |w|≤10^12 đã nêu, cận được xác định trực tiếp mà không cần thử dữ liệu sát giới hạn long long.

### 8.3. Đổi ràng buộc thì phải phân tích lại

Nếu n hoặc |w| lớn hơn, cận tổng có thể vượt long long. Một sentinel lớn hơn không tạo thêm khả năng biểu diễn.

Có thể cần kiểu rộng hơn được môi trường hỗ trợ, số nguyên lớn hoặc một quy tắc bão hòa nếu đề thật sự cho phép. Không bão hòa về −INF hoặc INF rồi vẫn tuyên bố kết quả chính xác cho mọi đường.

Trong code dưới đây, không cần một nhánh chống tràn tổng quát vì cận số đã được chứng minh trước. Điều kiện bỏ INF vẫn bắt buộc để giữ ý nghĩa không tới được, đặc biệt khi có cạnh âm.


## 9. Chương trình C++17 hoàn chỉnh

Chương trình đọc một đồ thị có hướng, kiểm tra DAG trên toàn bộ đồ thị, rồi tính đường ngắn nhất từ một nguồn.

Đầu vào:

~~~text
n m q source
m dòng u v w
q dòng DIST target hoặc PATH target
~~~

Giả thiết và quy ước:

- Các đỉnh đầu vào đánh số từ 1 đến n.
- 1 ≤ n ≤ 200 000, 0 ≤ m ≤ 400 000, 0 ≤ q ≤ 200 000.
- −10^12 ≤ w ≤ 10^12.
- Mã cạnh là thứ tự nhập, bắt đầu từ 1.
- Có thể có cạnh song song.
- Mảng cạnh và đồ thị không đổi giữa các truy vấn.
- Bài toán yêu cầu toàn đồ thị là DAG. Nếu có chu trình ở bất kỳ phần nào, chương trình in NOT DAG và kết thúc.

Khi đồ thị hợp lệ:

- DIST in khoảng cách, hoặc UNREACHABLE.
- PATH tới đỉnh tới được in tổng trọng số, dãy đỉnh và dãy mã cạnh trên ba dòng.
- PATH tới nguồn có tổng 0, dãy đỉnh chỉ có nguồn và dòng cạnh rỗng.
- Chỉ yêu cầu một đường ngắn nhất bất kỳ.

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <limits>
#include <queue>
#include <string>
#include <vector>

using namespace std;
using i64 = long long;

constexpr i64 INF = numeric_limits<i64>::max() / 4;

struct Edge {
    int from;
    int to;
    i64 weight;
};

struct Arc {
    int to;
    i64 weight;
    int edgeId;
};

struct ShortestPathResult {
    vector<i64> distance;
    vector<int> parentVertex;
    vector<int> parentEdge;
};

vector<int> topologicalOrder(const vector<vector<Arc>>& adjacency) {
    int n = static_cast<int>(adjacency.size());
    vector<int> indegree(n, 0);

    for (int u = 0; u < n; ++u) {
        for (const Arc& arc : adjacency[u]) {
            ++indegree[arc.to];
        }
    }

    queue<int> ready;
    for (int u = 0; u < n; ++u) {
        if (indegree[u] == 0) {
            ready.push(u);
        }
    }

    vector<int> order;
    order.reserve(n);

    while (!ready.empty()) {
        int u = ready.front();
        ready.pop();
        order.push_back(u);

        for (const Arc& arc : adjacency[u]) {
            int v = arc.to;
            --indegree[v];

            if (indegree[v] == 0) {
                ready.push(v);
            }
        }
    }

    // Neu co chu trinh, order co it hon n dinh.
    return order;
}

ShortestPathResult shortestPathsOnDag(
    const vector<vector<Arc>>& adjacency,
    const vector<int>& order,
    int source
) {
    int n = static_cast<int>(adjacency.size());
    assert(static_cast<int>(order.size()) == n);
    assert(0 <= source && source < n);

    ShortestPathResult result{
        vector<i64>(n, INF),
        vector<int>(n, -1),
        vector<int>(n, -1)
    };

    result.distance[source] = 0;

    for (int u : order) {
        if (result.distance[u] == INF) {
            continue;
        }

        for (const Arc& arc : adjacency[u]) {
            // An toan theo can n va |w| da neu trong bai.
            i64 candidate = result.distance[u] + arc.weight;
            int v = arc.to;

            if (candidate < result.distance[v]) {
                result.distance[v] = candidate;
                result.parentVertex[v] = u;
                result.parentEdge[v] = arc.edgeId;
            }
        }
    }

    return result;
}

template <typename T>
void printLine(const vector<T>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q, source;
    if (!(cin >> n >> m >> q >> source)) {
        return 0;
    }
    --source;

    assert(1 <= n && n <= 200000);
    assert(0 <= m && m <= 400000);
    assert(0 <= q && q <= 200000);
    assert(0 <= source && source < n);

    vector<vector<Arc>> adjacency(n);
    vector<Edge> edges;
    edges.reserve(m);

    for (int edgeId = 0; edgeId < m; ++edgeId) {
        int u, v;
        i64 w;
        cin >> u >> v >> w;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);
        assert(-1000000000000LL <= w && w <= 1000000000000LL);

        edges.push_back({u, v, w});
        adjacency[u].push_back({v, w, edgeId});
    }

    vector<int> order = topologicalOrder(adjacency);

    if (static_cast<int>(order.size()) != n) {
        cout << "NOT DAG\n";
        return 0;
    }

    ShortestPathResult result =
        shortestPathsOnDag(adjacency, order, source);

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        string command;
        int target;
        cin >> command >> target;
        --target;

        assert(command == "DIST" || command == "PATH");
        assert(0 <= target && target < n);

        if (result.distance[target] == INF) {
            cout << "UNREACHABLE\n";
            continue;
        }

        if (command == "DIST") {
            cout << result.distance[target] << '\n';
            continue;
        }

        vector<int> vertexPath;
        vector<int> edgePath;

        for (int v = target; v != source;
             v = result.parentVertex[v]) {
            int u = result.parentVertex[v];
            int edgeId = result.parentEdge[v];
            assert(u != -1 && edgeId != -1);

            const Edge& edge = edges[edgeId];
            assert(edge.from == u && edge.to == v);
            assert(result.distance[u] + edge.weight
                   == result.distance[v]);

            vertexPath.push_back(v + 1);
            edgePath.push_back(edgeId + 1);
        }

        vertexPath.push_back(source + 1);
        reverse(vertexPath.begin(), vertexPath.end());
        reverse(edgePath.begin(), edgePath.end());

        cout << result.distance[target] << '\n';
        printLine(vertexPath);
        printLine(edgePath);
    }

    return 0;
}
~~~

### 9.1. Ví dụ đầu vào

~~~text
7 9 5 1
1 2 4
1 3 2
3 2 -3
2 4 2
3 4 5
4 5 -2
2 5 6
3 6 4
5 6 1
DIST 2
DIST 6
PATH 6
DIST 7
PATH 1
~~~

Đầu ra tương ứng, với dòng cuối rỗng cho dãy cạnh của PATH 1:

~~~text
-1
0
0
1 3 2 4 5 6
2 3 4 6 9
UNREACHABLE
0
1

~~~

DIST 2 trả −1 vì đó là khoảng cách thật. UNREACHABLE được in bằng chữ để phân biệt trường hợp không có đường.

PATH 6 có tổng 0, nhưng không phải đường rỗng. PATH 1 là đường rỗng với nguồn trùng đích.

### 9.2. Ví dụ từ chối chu trình

~~~text
3 3 1 1
1 2 4
2 3 -1
3 2 2
DIST 3
~~~

Đầu ra:

~~~text
NOT DAG
~~~

Chu trình 2→3→2 có tổng 1, không phải chu trình âm. Chương trình vẫn từ chối vì không tồn tại topo cho toàn đồ thị.

Một khuyên trọng số 0 cũng bị từ chối. Dấu của trọng số không quyết định việc một đồ thị có phải DAG.

### 9.3. Không có biến visited trong lượt khoảng cách

Mỗi đỉnh đã xuất hiện đúng một lần trong topo. Không cần mảng visited để chốt theo lần phát hiện hoặc hàng đợi để đẩy lại sau cải thiện.

Một nhãn có thể được giảm nhiều lần từ các tiền nhiệm trước khi tới lượt đỉnh. Việc chưa “thăm” đỉnh trong lượt nới lỏng không cản các cập nhật ấy.

Trong Kahn, indegree về 0 quyết định thời điểm xếp đỉnh vào topo. Trong đường ngắn nhất, distance hữu hạn quyết định có ứng viên để truyền. Không lấy một biến thay cho cả hai ý nghĩa.

### 9.4. Tại sao lưu cả parentVertex và parentEdge?

Nếu hai cạnh cùng u→v có trọng số 8 và −2, parentVertex[v] = u không xác định cạnh nào đã tạo lời giải.

parentEdge lưu đúng mã cạnh của lần cải thiện. Cả ba trường distance, parentVertex và parentEdge phải được sửa cùng nhau.

Khi có hai đường bằng nhau, dấu < giữ đường được chấp nhận trước. Điều này không hứa ít cạnh nhất hoặc thứ tự từ điển nhỏ nhất trong các đường cùng tổng.

### 9.5. Parent không cần giảm khoảng cách

Nếu cạnh parent→v có trọng số âm, khoảng cách ở parent có thể lớn hơn khoảng cách ở v. Đi ngược parent không làm distance giảm đều.

Điều luôn giảm khi lần parent là vị trí trong topo:

~~~text
position[parent[v]] < position[v]
~~~

Không thể có chu trình parent vì một chuỗi giảm nghiêm ngặt vị trí không thể quay lại vị trí ban đầu. Với một đỉnh tới được khác nguồn, mỗi parent được tạo bởi một đường hữu hạn từ nguồn, nên chuỗi kết thúc ở s.

Đường có nhiều nhất n−1 cạnh. Không dùng điều kiện “dừng khi distance bằng 0” để truy vết: một đỉnh khác nguồn cũng có thể có khoảng cách 0 hoặc âm.

### 9.6. Hợp đồng của hàm tính đường đi

shortestPathsOnDag nhận order đã được kiểm chứng là một topo của adjacency. Assertion chỉ kiểm tra độ dài, không tự chứng minh mọi cạnh đi theo order.

Trong main, order do Kahn tạo và có đủ n đỉnh, nên hợp đồng được bảo đảm. Nếu tái sử dụng hàm với một vector tự viết, cần kiểm tra:

~~~text
order chứa mỗi đỉnh đúng một lần
với mọi cạnh u->v, position[u] < position[v]
~~~

Một hoán vị đủ n phần tử nhưng sai thứ tự vẫn làm thuật toán sai.

## 10. Thời gian và bộ nhớ

### 10.1. Dựng topo

Kahn thực hiện:

- Một lượt đếm bậc vào qua mọi bản ghi cạnh.
- Một lượt xét n đỉnh để tạo queue ban đầu.
- Mỗi đỉnh vào và ra queue một lần.
- Mỗi cạnh làm giảm bậc vào một lần.

Tổng thời gian O(n+m), bộ nhớ phụ O(n) ngoài đồ thị.

Không cần xóa đỉnh hoặc xóa cạnh khỏi vector. Việc giảm indegree mô phỏng sự loại bỏ, còn adjacency giữ nguyên cho lượt khoảng cách.

### 10.2. Nới lỏng

Mỗi đỉnh trong topo được xét một lần. Nếu nó tới được, mỗi cạnh đi ra được thử một lần. Nếu không tới được, bỏ toàn danh sách trước phép cộng.

Vì vậy, phần khoảng cách tốn O(n+m) và các mảng kết quả tốn O(n). Cả tiền xử lý vẫn O(n+m), dù có hai hoặc ba lượt tuyến tính qua cạnh.

Số đường từ s tới một đỉnh có thể tăng theo cấp số nhân. Thuật toán không phụ thuộc số đường ấy vì mỗi tiền tố được gộp vào một nhãn min ở đỉnh.

### 10.3. Chi phí truy vấn và đầu ra

DIST tốn O(1). PATH có k cạnh tốn O(k+1) để lần parent, đảo và in các dãy.

Với nhiều truy vấn, tổng thời gian gồm:

~~~text
O(n+m+q + tổng độ dài các đường được xuất)
~~~

Không thể ghi O(n+m+q) nếu q truy vấn PATH đều yêu cầu đường dài gần n. Riêng đầu ra đã lớn.

### 10.4. Bộ nhớ toàn chương trình

Chương trình giữ:

- Danh sách kề có n vector và m bản ghi Arc.
- Mảng Edge có m bản ghi để tra mã cạnh.
- indegree, queue và order trong bước topo.
- distance, parentVertex và parentEdge.
- Các vector tạm khi xuất đường.

Tổng bậc O(n+m). Hệ số thực tế phụ thuộc bố trí trường, padding, capacity và chi phí quản lý vector.

Một bản ghi Arc có int, long long và int có thể có padding theo môi trường. Không mặc định kích thước bằng tổng 4+8+4 nếu chưa xem sizeof của kiểu thực tế. Có thể chỉ lưu to và edgeId trong adjacency rồi tra weight từ edges nếu muốn một biểu diễn khác.

Không có đệ quy trong Kahn hoặc truy vết đường của code, nên một DAG dạng dây dài n không tạo độ sâu gọi hàm n.

## 11. Dừng sớm và giới hạn phạm vi hợp lệ

### 11.1. Một đích cụ thể

Nếu chỉ cần đích t, có thể kết thúc lượt khoảng cách khi tới t trong một topo hợp lệ: mọi tiền nhiệm của t đã được xử lý, nên nhãn của t đã hoàn tất.

Không dừng ngay lần đầu một cạnh tạo nhãn hữu hạn cho t. Một tiền nhiệm khác đứng trước t nhưng chưa xử lý có thể giảm nhãn ấy.

Ví dụ:

~~~text
s -> t, w=10
s -> a, w=5
a -> t, w=-9
~~~

Nhãn t ban đầu có thể là 10, sau a giảm thành −4. Chỉ khi tới t trong topo mới có đủ mọi ứng viên.

Nếu dừng ở t, khoảng cách của các đỉnh phía sau không được hứa đã hoàn tất. Không dùng phần bảng còn lại để trả truy vấn khác mà chưa chạy tiếp.

### 11.2. Có chu trình ở phần không tới được từ nguồn

Chương trình kiểm tra DAG trên toàn đồ thị. Một chu trình ở thành phần không tới được từ s vẫn khiến kết quả là NOT DAG theo hợp đồng đã nêu.

Nếu một bài khác chỉ bảo đảm phần tới được từ s không có chu trình, có thể:

1. Tìm tập R các đỉnh tới được từ s.
2. Xét đồ thị cảm sinh trên R.
3. Tính bậc vào chỉ từ các cạnh có hai đầu trong R.
4. Dựng topo và chạy DP cho phần ấy.

Không lấy indegree toàn đồ thị rồi đưa riêng s vào queue: cạnh từ đỉnh ngoài R đi vào một đỉnh trong R có thể ngăn bậc vào về 0 dù phần R hợp lệ.

Nếu chính phần tới được có chu trình, phương pháp topo không áp dụng nguyên vẹn. Cần xét bài toán đường đi trên đồ thị tổng quát và các điều kiện trọng số.

### 11.3. Không có chu trình âm chưa đủ

Một graph có mọi trọng số dương có thể có chu trình và không có topo. Dijkstra có thể phù hợp, nhưng một lượt DP theo thứ tự bất kỳ không có bảo đảm.

Một graph có cạnh âm nhưng không có chu trình âm có thể cần Bellman–Ford hoặc một kỹ thuật khác. Điều kiện không âm và điều kiện DAG là hai nguồn bảo đảm khác nhau, không thay thế nhau theo tên thuật toán.

### 11.4. Co SCC không tự giải bài đường ngắn nhất

Co mỗi thành phần liên thông mạnh thành một đỉnh tạo một DAG ở cấp thành phần. Nhưng khoảng cách đi qua một SCC phụ thuộc đỉnh vào, đỉnh ra và các đường bên trong nó.

Không gán mỗi SCC một trọng số tùy ý rồi áp công thức một nhãn mà coi đã giữ đúng bài gốc. Nếu bên trong có chu trình âm tới được, còn phải xét khả năng khoảng cách không bị chặn dưới.

DAG thành phần là thông tin cấu trúc hữu ích, nhưng việc giải bài trong từng thành phần cần một mô hình đúng.

## 12. Liên hệ với lập trình động

Đường ngắn nhất trên DAG là một dạng lập trình động có thứ tự phụ thuộc:

~~~text
trạng thái: một đỉnh v
điều kiện đầu: d[s]=0, đỉnh khác INF
chuyển: d[v] = min(d[v], d[u]+w) cho cạnh u->v
thứ tự: topo
~~~

Một bài không nhắc từ “đồ thị” vẫn có thể dùng cùng cấu trúc.

### 12.1. Một đại lượng tăng nghiêm ngặt trên mọi bước

Nếu mỗi phép chuyển làm một đại lượng hữu hạn tăng nghiêm ngặt, không thể quay lại cùng trạng thái. Đại lượng ấy có thể cung cấp sẵn thứ tự:

- Bước xử lý i chuyển tới bước j>i.
- Tập đã chọn chuyển tới một tập lớn hơn.
- Thời gian chuyển từ t tới t+1.
- Trên lưới chỉ được đi phải hoặc xuống, row+col tăng.

Cần chứng minh tăng nghiêm ngặt trên mọi cạnh. Một phép chuyển giữ nguyên thời gian hoặc một cổng quay về trạng thái trước có thể làm lập luận hỏng.

Nếu đã có thứ tự rõ từ mô hình, có thể bỏ bước Kahn và duyệt theo thứ tự ấy. Tiết kiệm ở đây đến từ một chứng minh của đề, không phải từ việc tên biến có vẻ tăng.

### 12.2. Bảng một chiều theo chỉ số

Một bài chọn chuyển từ vị trí i tới j>i, chi phí c(i,j), có công thức:

~~~text
dp[j] = min(dp[j], dp[i] + c(i,j))
~~~

Duyệt i tăng dần là topo vì mọi cạnh chuyển chỉ đi tới chỉ số lớn hơn.

Chi phí c có thể âm nếu số bước hữu hạn và chỉ số luôn tăng. Giá trị dp có thể giảm khi i tăng mà vẫn đúng.

Nhưng số cạnh chuyển có thể là O(n²) nếu thử mọi cặp i<j. Thuật toán tuyến tính theo n+m không có nghĩa tuyến tính theo n khi mô hình có quá nhiều phép chuyển.

### 12.3. Một lần quét cạnh không theo topo chưa đủ

Cho các cạnh trong thứ tự nhập:

~~~text
a -> t, w=-4
s -> a, w=6
~~~

Nếu quét edges đúng một lần theo thứ tự ấy, lúc xét a→t, a còn INF nên cạnh bị bỏ. Sau đó mới cập nhật a=6 và không quay lại cạnh đầu.

Kết quả bỏ lỡ d[t]=2.

Điều kiện tuyến tính là xét các đỉnh theo topo rồi các cạnh đi ra của chúng, hoặc có một thứ tự cạnh tương đương bảo đảm phụ thuộc. Không phải mọi lượt đọc m cạnh bất kỳ đều thay được bước ấy.

## 13. Những mở rộng tự nhiên

### 13.1. Nhiều nguồn

Với tập nguồn S, muốn:

~~~text
d[v] = min khoảng cách(s,v), s thuộc S
~~~

khởi tạo d[s]=0 cho mọi s thuộc S, còn lại INF, rồi dùng cùng topo.

Với cạnh âm, một đỉnh cũng thuộc S có thể nhận giá trị âm từ một nguồn khác. Ví dụ s1→s2 có trọng số −5 thì min từ tập {s1,s2} tới s2 là −5, không phải 0.

Do đó, không cố định nhãn nguồn sau khởi tạo hoặc cấm nới lỏng vào nguồn trong bài nhiều nguồn. Khởi tạo 0 tạo một lựa chọn bắt đầu ở đó; nó không cấm lựa chọn tốt hơn bắt đầu ở nguồn khác.

Có thể hình dung một siêu nguồn nối bằng cạnh 0 tới mọi nguồn. Siêu nguồn không có cạnh đi vào nên phép thêm ấy giữ DAG.

### 13.2. Khoảng cách từ mọi đỉnh tới một đích

Muốn tính best[u] là chi phí nhỏ nhất từ u tới t, có hai cách tương đương:

- Đảo mọi cạnh, chạy đường ngắn nhất từ t trên DAG đảo.
- Giữ cạnh gốc, khởi tạo best[t]=0, đỉnh khác INF và duyệt topo ngược.

Công thức của cách thứ hai:

~~~text
best[u] = min(w(u,v) + best[v])
          trên cạnh u -> v có best[v] hữu hạn
~~~

Vì v đứng sau u trong topo gốc, duyệt ngược bảo đảm best[v] có trước.

Không dùng thứ tự ngược rồi vẫn đẩy d[u] sang d[v] như bài một nguồn. Hướng công thức và thứ tự phụ thuộc phải khớp nhau.

### 13.3. Nhiều truy vấn nguồn khác nhau

Topo có thể được dùng lại nếu đồ thị giữ nguyên. Nhưng mỗi nguồn mới có điều kiện đầu khác, nên thường cần khởi tạo và chạy lại lượt distance O(n+m).

Nếu có K nguồn cần toàn bộ đáp án, cận trực tiếp là O(n+m + K(n+m)), không phải một lượt tổng cho mọi nguồn riêng.

BFS hoặc DP nhiều nguồn chỉ trả min từ một tập, không trả bảng khoảng cách độc lập cho từng nguồn. Không dùng một nhãn gộp để trả một câu hỏi khác.

### 13.4. Đường dài nhất trên DAG

Thay min bằng max, khởi tạo đỉnh không tới được bằng NEG_INF và giữ d[s]=0.

~~~text
nếu d[u] != NEG_INF:
    d[v] = max(d[v], d[u]+w)
~~~

Nếu khởi tạo mọi đỉnh bằng 0, code có thể chọn bắt đầu ở đỉnh khác và sai bài một nguồn, nhất là khi mọi đường từ nguồn tới đích đều có tổng âm.

DAG làm đường dài nhất có thứ tự phụ thuộc và số cạnh hữu hạn. Không suy ra cùng công thức giải được đường đơn dài nhất trên đồ thị tổng quát có chu trình.

Không cần đổi dấu mọi trọng số để chứng minh, và đổi dấu giá trị nhỏ nhất của kiểu nguyên có dấu có thể tràn nếu miền cho phép. Với ràng buộc cụ thể, cả cách đổi dấu lẫn max cần được kiểm tra kiểu số.

### 13.5. Đếm số đường ngắn nhất

Trên DAG, có thể giữ ways[s]=1 và ways[v]=0 ở đỉnh khác. Với ứng viên từ u:

~~~text
nếu candidate < d[v]:
    d[v] = candidate
    ways[v] = ways[u]

nếu candidate == d[v]:
    ways[v] += ways[u]
~~~

Cần viết hai nhánh sao cho lần cải thiện không bị cộng lại ngay sau khi vừa gán. Một cấu trúc if / else if là lựa chọn rõ ràng.

Mọi tiền nhiệm của v được xử lý trước v, nên cả d[v] và ways[v] hoàn tất khi truyền sang phía sau. Cạnh âm hoặc 0 không tạo phụ thuộc vòng trong DAG.

Phải xác định đường được phân biệt theo dãy đỉnh hay dãy cạnh. Hai cạnh song song có thể tạo hai lựa chọn cạnh cho cùng một dãy đỉnh. Nếu code cộng theo từng cạnh, nó đếm các đường có phân biệt cạnh.

Số đường có thể tăng theo cấp số nhân dù độ dài mỗi đường ≤n−1. Nếu đề yêu cầu modulo, lấy modulo cho ways; không lấy modulo khoảng cách vì sẽ làm sai thứ tự min. Nếu cần số lượng chính xác lớn, phải dùng biểu diễn số thích hợp.

### 13.6. Lịch công việc không phải lúc nào lấy min

Nếu một công việc chỉ được bắt đầu sau khi tất cả tiền nhiệm hoàn tất, thời điểm sớm nhất bắt đầu của nó là max các thời điểm hoàn tất tiền nhiệm, không phải min.

“Thời gian sớm nhất” trong một bài phụ thuộc song song có thể dẫn tới đường dài nhất trên DAG vì phải chờ mọi ràng buộc. Còn đường ngắn nhất chọn một lộ trình trong các lựa chọn.

Cùng thứ tự topo không có nghĩa cùng phép gộp. Phải diễn giải trạng thái: chọn một phương án thì thường min; đáp ứng mọi tiền nhiệm thì có thể cần max hoặc một công thức khác.


## 14. Chọn phương pháp từ cấu trúc và trọng số

Không nên chọn thuật toán chỉ bằng câu hỏi “có cạnh âm hay không?”. DAG là một điều kiện cấu trúc mạnh, cần được xét trước khi dùng một thuật toán tổng quát đắt hơn.

| Đầu vào và mục tiêu | Hướng trực tiếp để cân nhắc |
|---|---|
| Cạnh đơn vị, cần số bước ít nhất | BFS |
| Chỉ trọng số 0 hoặc 1 | 0-1 BFS |
| Đồ thị có hướng là DAG, trọng số tùy dấu | DP theo topo |
| Đồ thị tổng quát, trọng số không âm | Dijkstra |
| Đồ thị tổng quát có cạnh âm | Bellman–Ford hoặc kỹ thuật phù hợp với ràng buộc |
| Cần mọi cặp, n nhỏ | Xem xét Floyd–Warshall hoặc chạy theo nhiều nguồn |
| Cần đường dài nhất trên DAG | DP max theo topo |

Bảng không thay thế việc tính n, m, số truy vấn và bộ nhớ. Với DAG trọng số dương, Dijkstra vẫn có thể cho đúng kết quả, nhưng topo cho lời giải tuyến tính mà không cần heap.

Với một đồ thị vô hướng, lưu mỗi cạnh thành hai chiều tạo chu trình có hướng dài 2 cho mọi cạnh nối hai đỉnh khác nhau. Không gọi nó là DAG chỉ vì đồ thị vô hướng gốc là một cây.

Một cây vô hướng vẫn có thể xử lý khoảng cách từ một nguồn bằng một lượt duyệt vì đường giữa hai đỉnh là duy nhất. Đó là một lập luận riêng, không phải topo của biểu diễn hai chiều.

### 14.1. Chứng minh mô hình là DAG

Những lập luận thường gặp:

- Mỗi cạnh làm chỉ số thời gian tăng.
- Mỗi cạnh chuyển từ một lớp sang lớp sau.
- Một đại lượng nguyên bị chặn tăng nghiêm ngặt trên mọi bước.
- Đề cho trực tiếp quan hệ phụ thuộc không vòng.
- Thuật toán Kahn xuất đủ n đỉnh.

Nếu chỉ có đại lượng không giảm, vẫn có thể có chu trình trong các trạng thái cùng giá trị. Cần dấu tăng nghiêm ngặt hoặc một cách xử lý riêng cho lớp bằng nhau.

Không suy DAG từ hình vẽ có các mũi tên “trông như đi từ trái sang phải” nếu tọa độ vẽ không là dữ kiện của đề.

### 14.2. Dùng DFS để lấy topo thay Kahn

Trên DAG, có thể DFS và ghi đỉnh vào danh sách lúc hoàn tất mọi cạnh đi ra, rồi đảo danh sách kết thúc.

Cần xử lý:

- Mọi đỉnh, kể cả các thành phần không tới được từ nguồn.
- Phát hiện chu trình bằng trạng thái chưa vào/đang hoạt động/đã xong nếu đầu vào chưa được bảo đảm DAG.
- Nguy cơ độ sâu đệ quy bằng n trên một dây dài.
- Thời điểm ghi là lúc rời đỉnh, không phải thứ tự phát hiện.

Một DFS dùng boolean visited rồi đảo postorder trên đồ thị có chu trình vẫn tạo một vector đủ n đỉnh, nhưng vector ấy không phải topo hợp lệ. Kiểm tra độ dài không phát hiện chu trình cho cách đó như nó làm với Kahn.

Nếu dùng DFS lặp, cần giữ chỉ số hàng xóm tiếp theo hoặc sự kiện vào–ra để mô phỏng chính xác lúc kết thúc lời gọi. Chỉ đẩy các đỉnh lên stack rồi đảo thứ tự pop không tự bảo đảm cùng tính chất.

Code bài chọn Kahn để kiểm tra chu trình và tránh đệ quy trong một cách triển khai.

## 15. Tự tạo ca kiểm thử

Phần này mô tả cách người học kiểm tra lời giải đã cài đặt. Các ca nhắm tới phụ thuộc, trạng thái không tới được và thông tin truy vết; không chỉ kiểm tra một tổng cuối.

### 15.1. Một đỉnh và không có cạnh

Với n=1, m=0:

~~~text
topo có đúng nguồn
distance[source] = 0
parent[source] = -1
PATH có một đỉnh và 0 cạnh
~~~

Với n>1 và m=0, mọi đỉnh là ứng viên bậc vào 0 ban đầu. Chỉ nguồn có khoảng cách 0; các đỉnh khác UNREACHABLE.

Ca này phát hiện việc bỏ đỉnh cô lập, khởi tạo mọi nhãn bằng 0 hoặc cho rằng topo phải là một đường đi nối tất cả đỉnh.

### 15.2. Nhãn đỉnh ngược thứ tự phụ thuộc

Dùng nguồn 4, các cạnh:

~~~text
4 -> 2, w=3
2 -> 1, w=-5
1 -> 3, w=2
~~~

Khoảng cách:

~~~text
d[4]=0
d[2]=3
d[1]=-2
d[3]=0
~~~

Topo là 4,2,1,3. Duyệt nhãn tăng không đúng, nên ca này bắt lời giải ngầm dựa vào số hiệu.

Đổi tên các đỉnh bằng một hoán vị khác mà giữ cấu trúc, trọng số và nguồn tương ứng. Khoảng cách phải được hoán vị theo, không thay ý nghĩa.

### 15.3. Đỉnh có nhiều tiền nhiệm

~~~text
s -> a, w=4
s -> b, w=2
b -> a, w=-3
a -> t, w=1
b -> t, w=10
~~~

Kết quả:

~~~text
d[b]=2
d[a]=-1
d[t]=0
~~~

a phải được xử lý sau b, dù nó đã nhận nhãn 4 từ s. Đếm đúng bậc vào bảo đảm điều này.

Thử thay thứ tự nhập cạnh và cách queue phá hòa. Topo cụ thể có thể thay, khoảng cách không được đổi.

### 15.4. Đỉnh không tới được có cạnh âm

Cho nguồn s và hai đỉnh x,y không nối từ s:

~~~text
x -> y, w=-7
~~~

Cả d[x] và d[y] phải là INF. Nếu bỏ điều kiện d[x]==INF, phép INF−7 có thể nhỏ hơn INF và tạo một “đường” giả tới y.

Cách phát hiện:

- In kết quả y phải là UNREACHABLE.
- parent[y] phải giữ −1.
- Không chỉ kiểm tra trị số y “rất lớn”; mọi trị số hữu hạn giả đều không hợp lệ.

Thêm một cạnh y→t nếu muốn kiểm tra nhãn giả có tiếp tục lan tới một đỉnh khác không.

### 15.5. Nguồn không có bậc vào 0

~~~text
x -> s, w=-100
s -> t, w=6
~~~

Nguồn là s, x không tới được từ s.

Topo phải xử lý x trước s, nhưng khoảng cách đúng:

~~~text
d[x]=INF
d[s]=0
d[t]=6
~~~

Cạnh x→s không tạo ứng viên vì x không tới được. Khởi tạo Kahn chỉ từ s, hoặc khởi tạo distance[x]=0, đều không thể hiện đúng hai vai trò này.

### 15.6. Cạnh song song

~~~text
s -> v, w=8
s -> v, w=-2
~~~

indegree[v] bằng 2. Khi xử lý s, phải giảm hai lần để v sẵn sàng và thử cả hai trọng số.

Khoảng cách d[v] bằng −2; parentEdge phải giữ cạnh trọng số −2. Nếu hai cạnh cùng trọng số, một đường bất kỳ hợp lệ cho bài chính.

Ca này bắt việc unique một phía của quá trình hoặc chỉ giữ cạnh đọc cuối mà chưa xác định quy tắc gộp.

### 15.7. Cạnh 0 và nhiều đường bằng nhau

~~~text
s -> a, w=0
s -> b, w=0
a -> t, w=2
b -> t, w=2
~~~

Cả hai đường có tổng 2. Không có chu trình vì không có cạnh quay về.

Kiểm tra khoảng cách đúng, parent đi theo cạnh thật và thứ tự topo giảm khi lần ngược. Không yêu cầu đường khôi phục giống một mẫu nếu đề cho phép bất kỳ.

Nếu thêm thống kê số đường có phân biệt cạnh, có 2 đường. Nếu thêm một cạnh song song s→a trọng số 0, số đường theo lựa chọn cạnh tăng thành 3.

### 15.8. Chu trình không âm và chu trình ở vùng khác

Thử riêng:

~~~text
u -> u, w=0
~~~

và:

~~~text
u -> v, w=2
v -> u, w=3
~~~

Cả hai phải làm code kiểm tra toàn đồ thị in NOT DAG.

Thử thêm một phần nguồn→đích hợp lệ ở thành phần khác, còn chu trình không tới được từ nguồn. Code vẫn in NOT DAG vì đây là hợp đồng toàn đồ thị, không phải chỉ kiểm tra vùng nguồn.

Nếu bộ kiểm tra mong kết quả khác, cần xem lại yêu cầu DAG của bài chứ không tự đổi kiểm tra chu trình để hợp một ví dụ.

### 15.9. Đỉnh bị chặn sau chu trình

~~~text
1 -> 2
2 -> 1
2 -> 3
~~~

Kahn có thể không xuất cả 1,2,3. Nhưng 3 không nằm trực tiếp trên chu trình 1↔2; nó chỉ phụ thuộc phần chưa loại được.

Không báo mọi đỉnh còn lại là “các đỉnh trên chu trình” nếu chưa có thuật toán tìm chu trình hoặc SCC. Kết quả kiểm tra ở đây chỉ cần xác định không phải DAG.

### 15.10. Đường dài và giá trị lớn

Dùng một dây với cạnh +10^12 hoặc −10^12. Với k cạnh, tổng phải là ±k*10^12.

Cần kiểm tra:

- Trọng số được đọc bằng long long.
- Candidate không bị cộng ở kiểu int.
- Đáp án âm không bị nhầm là không tới được.
- Không có đệ quy sâu trong topo dùng Kahn.
- PATH có đúng k mã cạnh theo thứ tự.

Thêm dây xen kẽ cạnh dương, âm để tổng cuối nhỏ nhưng tổng trung gian lớn. Không đánh giá kiểu số chỉ từ trị số đáp án cuối.

### 15.11. Kiểm tra topo độc lập

Dựng position từ order, rồi với mọi cạnh u→v kiểm tra:

~~~text
position[u] < position[v]
~~~

Đồng thời kiểm tra mỗi đỉnh xuất hiện đúng một lần. Độ dài n chưa đủ nếu một vector tự dựng chứa lặp và thiếu đỉnh.

Với Kahn không đủ n đỉnh, không chạy tiếp phần khoảng cách và coi các đỉnh đã xuất là một topo cho cả đồ thị.

### 15.12. Sinh DAG ngẫu nhiên đúng cách

Để tạo DAG với nhãn bất kỳ:

1. Sinh một hoán vị P của n đỉnh.
2. Chọn các cặp chỉ số i<j.
3. Thêm cạnh P[i]→P[j].
4. Gán trọng số trong một miền nhỏ như −9..9.
5. Có thể thêm cạnh song song cùng hướng.
6. Chọn nguồn bất kỳ, không chỉ P[0].

Mọi cạnh đều tiến theo vị trí trong P nên không thể tạo chu trình. Dùng P thay vì chỉ cạnh u<v theo nhãn giúp kiểm tra code không dựa vào thứ tự nhãn.

Ở n nhỏ, so sánh khoảng cách với Bellman–Ford hoặc liệt kê đường có kiểm soát. Bellman–Ford chuẩn phải bỏ INF trước cộng để không lặp lại cùng lỗi của lời giải cần kiểm tra.

Nếu dùng liệt kê đường làm chuẩn, giữ n đủ nhỏ vì số đường có thể tăng rất nhanh. Không đưa bộ kiểm tra theo số đường lên dữ liệu lớn chỉ vì mỗi đường dài tối đa n−1.

### 15.13. Kiểm tra đường khôi phục

Với PATH tới v hữu hạn:

- Đỉnh đầu bằng s, đỉnh cuối bằng v.
- Số mã cạnh bằng số đỉnh trừ 1.
- Mỗi mã cạnh nằm trong miền và nối đúng hai đỉnh liên tiếp theo hướng.
- Tổng trọng số đúng bằng distance[v].
- Vị trí topo tăng nghiêm ngặt dọc đường.
- Độ dài không vượt n−1 cạnh.

Với s=v, đường có 0 cạnh. Với v không tới được, không bắt đầu lần parent từ −1.

So sánh tổng và tính hợp lệ, không yêu cầu cùng một parent giữa hai thứ tự topo đúng nếu có nhiều lời giải bằng nhau.

## 16. Những quan hệ có thể dùng để tự đối chiếu

Sau một lượt đầy đủ trên DAG:

~~~text
distance[s] = 0
~~~

Với mọi cạnh u→v mà u hữu hạn:

~~~text
distance[v] <= distance[u] + w(u,v)
~~~

Với v khác nguồn hữu hạn, cạnh parent phải thỏa:

~~~text
distance[v]
    = distance[parent[v]] + weight[parentEdge[v]]
~~~

Các quan hệ có thể giúp khoanh vùng lỗi:

- Vi phạm bất đẳng thức cạnh: một ứng viên chưa được truyền hoặc thứ tự sai.
- Parent không đạt nhãn: distance và parent không được cập nhật cùng nhau.
- Parent có vị trí topo lớn hơn con: truy vết không theo cạnh của topo.
- Đỉnh được báo không tới được nhưng có cạnh từ một đỉnh hữu hạn tới nó: bỏ sót cạnh hoặc nhãn.

### 16.1. Vì sao đường chứng thực có ích?

Các bất đẳng thức cạnh, khi cộng dọc một đường từ s tới v, cho:

~~~text
distance[v] <= tổng trọng số đường ấy
~~~

nếu distance[s]=0 và các phép tính hợp lệ. Do đó, distance[v] không vượt đáp án tối ưu.

Một đường parent thật có tổng đúng bằng distance[v] cho chiều ngược lại: đáp án tối ưu không lớn hơn distance[v]. Kết hợp hai phía xác nhận giá trị tối ưu cho đỉnh ấy.

Cần kiểm tra đường parent thật sự về nguồn. Một chu trình trọng số 0 trong dữ liệu parent sai có thể vẫn thỏa đẳng thức từng cạnh nhưng không chứng thực một đường từ s.

Trạng thái không tới được cũng phải được kiểm tra bằng quan hệ reachability hoặc tính đóng qua các cạnh từ vùng hữu hạn. Không suy từ một sentinel duy nhất chưa được xác minh.

### 16.2. Những thay đổi dữ liệu nên giữ kết quả

Một số kiểm tra bổ sung:

- Đổi thứ tự nhập cạnh không đổi khoảng cách.
- Đổi thứ tự xử lý các đỉnh bậc vào 0 chỉ đổi topo hoặc đường hòa.
- Thêm một đỉnh cô lập không đổi khoảng cách ở các đỉnh cũ.
- Thêm cạnh song song nặng hơn hoặc bằng cạnh đã có cùng hai đầu không làm khoảng cách tốt hơn.
- Nhân mọi trọng số với một số dương giữ thứ tự các tổng đường và nhân khoảng cách theo cùng hệ số, nếu không tràn.
- Đổi nhãn đỉnh bằng một hoán vị giữ các khoảng cách tương ứng.

Không áp tính chất “cộng một hằng số vào mọi trọng số chỉ cộng cùng một lượng vào mọi khoảng cách”. Hai đường có số cạnh khác nhau nhận mức thay đổi khác nhau, nên đường tối ưu có thể đổi.

Ví dụ đường trực tiếp tổng 5 với một cạnh và đường hai cạnh tổng 4: cộng 2 vào mọi cạnh cho tổng lần lượt 7 và 8, đảo lựa chọn tối ưu.

## 17. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Sai khi có cạnh từ nhãn lớn sang nhỏ | Duyệt nhãn tăng thay vì topo |
| Một đỉnh được xử lý trước khi nhãn hoàn tất | Xếp hàng theo phát hiện hoặc dùng sai indegree |
| Đỉnh không tới được có nhãn gần INF | Quên bỏ INF trước cạnh âm |
| Đáp án dương bị giữ thành 0 | Khởi tạo mọi distance bằng 0 |
| Cạnh âm cho kết quả sai khi dùng heap chốt | Đang áp Dijkstra ngoài giả thiết không âm |
| Đồ thị có chu trình vẫn in khoảng cách | Không kiểm tra topo đủ n hoặc không kiểm tra chu trình khi dùng DFS |
| DAG có cạnh song song bị báo chu trình | Đếm và giảm indegree không nhất quán |
| Nguồn có cạnh đi vào làm thuật toán kẹt | Queue Kahn chỉ khởi tạo bằng nguồn |
| Khoảng cách −1 bị in UNREACHABLE | Sentinel trùng miền đáp án |
| PATH dừng ở một đỉnh tổng 0 khác nguồn | Dùng distance==0 thay điều kiện v==source |
| Parent hoặc mã cạnh không khớp | Chỉ cập nhật một phần dữ liệu hoặc sort làm đổi edgeId |
| Sai với tổng lớn hoặc âm lớn | Trọng số/candidate dùng kiểu hẹp, INF hoặc cận không phù hợp |
| TLE khi hỏi nhiều đường dài | Chưa tính tổng độ dài đầu ra |
| Chỉ đúng với thứ tự cạnh mẫu | Quét edges một lần mà không theo phụ thuộc |

Khi thu nhỏ được ca sai, in:

~~~text
indegree ban đầu
thứ tự topo và position
đỉnh đang xử lý
distance[u] trước vòng cạnh
mã cạnh, trọng số, candidate, nhãn cũ của v
parent được thay nếu có
~~~

Nếu topo sai, sửa lớp thứ tự trước. Việc thay min hoặc sửa một trọng số không khắc phục việc ứng viên đến sau khi một đỉnh đã truyền kết quả.

Nếu topo đúng nhưng nhãn sai, kiểm tra nguồn, INF và kiểu cộng. Nếu nhãn đúng nhưng PATH sai, kiểm tra parentEdge và dãy đảo khi in.

Đối với vượt bộ nhớ, tính mọi bản sao cạnh, các vector theo đỉnh và các dãy đường tạm. Không giữ lại một bản sao đường dài n ở mỗi đỉnh; chỉ giữ cha rồi khôi phục khi cần để tránh O(n²) dữ liệu trên một dây.

Đối với vượt thời gian, đếm số lần xét cạnh. Lượt khoảng cách chuẩn xét mỗi cạnh có đầu xuất phát tới được một lần. Nếu một đỉnh được chạy lại mỗi lần nhãn giảm, code đã không còn dùng lợi thế topo như thiết kế.

## 18. Bài tập tự luyện

Các nhãn trong bài tập là 1-based. Hãy tự giải trước khi đọc đối chiếu.

### Bài 1. Nhãn không là topo

Nguồn 4, các cạnh:

~~~text
4 -> 2, w=3
4 -> 1, w=10
2 -> 1, w=-5
1 -> 3, w=2
2 -> 3, w=9
~~~

Tìm một topo, khoảng cách mọi đỉnh và một đường ngắn nhất từ 4 tới 3.

### Bài 2. Đỉnh không tới được

Có n=4, nguồn 1. Các cạnh:

~~~text
1 -> 2, w=5
3 -> 4, w=-8
~~~

Kết quả đúng của 3 và 4 là gì? Một code tính INF−8 rồi so với INF có thể sai như thế nào?

### Bài 3. Bậc vào và nguồn

Các cạnh:

~~~text
3 -> 2, w=-7
2 -> 1, w=4
~~~

Nguồn là 2. Bậc vào ban đầu của 2 là bao nhiêu? Queue topo bắt đầu bằng đỉnh nào? Khoảng cách từ nguồn tới 1,2,3 là bao nhiêu?

### Bài 4. Đếm đường ngắn nhất

Nguồn 1, đích 4:

~~~text
1 -> 2, w=0
1 -> 3, w=1
2 -> 4, w=2
3 -> 4, w=1
~~~

Khoảng cách tới 4 và số đường ngắn nhất có phân biệt cạnh là bao nhiêu? Nếu thêm một cạnh song song 1→2 trọng số 0, hai kết quả thay đổi ra sao?

### Bài 5. Kahn bị kẹt

Đồ thị:

~~~text
1 -> 2
2 -> 3
3 -> 2
3 -> 4
~~~

Kahn xuất được những đỉnh nào nếu bắt đầu từ toàn bộ đỉnh bậc vào 0? Trong các đỉnh còn lại, đỉnh nào không trực tiếp nằm trên chu trình?

### Bài 6. Đường dài nhất

Nguồn 1, chỉ có cạnh 1→2 trọng số −5.

Muốn tìm đường dài nhất từ 1 tới 2, vì sao khởi tạo cả hai nhãn bằng 0 sai? Khởi tạo đúng cho đỉnh 2 là gì và kết quả là bao nhiêu?

### Bài 7. Cận kiểu số

Với n≤100 000 và |w|≤10^9, đưa ra cận trị tuyệt đối của mọi tổng đường trên DAG. INF=10^9 có đủ không? Có thể dùng int 32 bit cho khoảng cách không?

## 19. Phần tự đối chiếu

### Bài 1

Một topo:

~~~text
[4,2,1,3]
~~~

Khoảng cách:

~~~text
d[4]=0
d[2]=3
d[1]=min(10,3-5)=-2
d[3]=min(-2+2,3+9)=0
~~~

Đường 4→2→1→3 có tổng 3−5+2=0.

### Bài 2

Cả 3 và 4 đều UNREACHABLE từ nguồn 1.

Nếu distance[3]=INF rồi tính candidate=INF−8, candidate nhỏ hơn INF nên code có thể gán nó cho 4 và lưu parent[4]=3. Đó là một đường giả. Phải bỏ đỉnh 3 trước phép cộng.

### Bài 3

~~~text
indegree[2]=1
queue topo ban đầu chứa 3
topo=[3,2,1]
~~~

Nguồn là 2, nên:

~~~text
d[1]=4
d[2]=0
d[3]=INF
~~~

Đỉnh 3 đứng trước nguồn về cấu trúc nhưng không được cấp khoảng cách 0.

### Bài 4

Hai đường:

~~~text
1→2→4: tổng 2
1→3→4: tổng 2
~~~

Khoảng cách là 2, có 2 đường.

Thêm cạnh song song 1→2 tạo thêm một lựa chọn cạnh cho đường qua 2, nên khoảng cách vẫn 2 và số đường theo dãy cạnh là 3. Nếu đề chỉ phân biệt dãy đỉnh, phải xử lý quy tắc đếm khác.

### Bài 5

Chỉ 1 có bậc vào 0 ban đầu. Kahn xuất 1, giảm một phần bậc vào của 2 rồi dừng.

Các đỉnh 2,3 nằm trên chu trình 2→3→2. Đỉnh 4 bị chặn phía sau nhưng không nằm trên chu trình ấy.

topo thiếu đỉnh, nên chương trình kiểm tra toàn đồ thị in NOT DAG và không chạy lượt đường ngắn nhất.

### Bài 6

Khởi tạo d[2]=0 ngầm cho phép một lựa chọn tổng 0 không xuất phát từ nguồn qua cạnh đã cho. Lấy max với −5 sẽ giữ nhãn sai ấy.

Khởi tạo đỉnh 2 bằng NEG_INF. Sau cạnh 1→2, đáp án dài nhất đúng là −5. Đường rỗng chỉ là một lựa chọn ở nguồn, không phải một đường từ nguồn tới mọi đỉnh.

### Bài 7

Mọi đường có nhiều nhất n−1 cạnh:

~~~text
|tổng| <= 99999*10^9
       = 99999000000000
       < 10^14
~~~

INF=10^9 không đủ và int 32 bit không đủ cho khoảng cách. Cần một kiểu như long long cùng sentinel nằm ngoài miền tổng hữu hạn, và phải bỏ sentinel trước cộng.

## 20. Các quyết định cần chốt trước khi cài đặt

Với một bài đường đi có thể là DAG, hãy ghi rõ:

1. Mọi cạnh có hướng và có chắc không có chu trình không?
2. Thứ tự xử lý được chứng minh từ mô hình hay cần dựng topo?
3. Kiểm tra DAG trên toàn đồ thị hay chỉ một phần hợp lệ đã xác định?
4. Nguồn là một đỉnh, một tập đỉnh hay mọi đỉnh?
5. Trạng thái không tới được dùng sentinel nào và được bỏ ở đâu?
6. Mục tiêu chọn min, chọn max hay kết hợp các tiền nhiệm theo nghĩa khác?
7. Mỗi tổng trung gian có vừa kiểu số không?
8. Truy vấn chỉ cần độ dài, một đường hay số lượng đường?
9. Cạnh song song có cần phân biệt trong bậc vào, mã cạnh và đếm đường không?

Trên DAG, thứ tự topo hoàn tất mọi tiền nhiệm trước khi một đỉnh truyền kết quả sang phía sau. Tính chất này cho phép nới lỏng mỗi cạnh một lần, dùng cả trọng số âm và giữ thời gian O(n+m). Điều kiện đầu, trạng thái INF, phạm vi kiểm tra chu trình và ý nghĩa đầu ra phải cùng khớp với mô hình của đề để lợi thế ấy trở thành một lời giải đúng.
