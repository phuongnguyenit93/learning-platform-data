# Xử lý cạnh song song và cạnh tới chính đỉnh trong DFS

Một mẫu DFS chạy đúng trên đồ thị đơn có thể sai ngay khi hai đỉnh có nhiều cạnh nối nhau. Điều kiện “nếu đỉnh kề là cha thì bỏ qua” loại không chỉ bản ghi ngược của cạnh vừa đi, mà còn loại những cạnh khác thật sự tạo đường quay về. Hệ quả thường thấy là bỏ sót chu trình hai cạnh hoặc báo nhầm một cạnh là cầu.

Khuyên, tức cạnh từ một đỉnh tới chính nó, tạo thêm một khác biệt: nó không phát hiện đỉnh mới, nhưng vẫn là một cạnh thật. Nó ảnh hưởng số cạnh, bậc và tính có chu trình, dù không làm đổi quan hệ liên thông giữa các đỉnh khác nhau.

Bài học xây biểu diễn có mã cạnh, chỉ rõ lúc nào bỏ cạnh đi vào, rồi áp dụng vào DFS tìm thành phần, một chu trình, cầu và đỉnh khớp. Chương trình C++17 dùng ngăn xếp để giữ đúng thời điểm quay lui trên đồ thị lớn. Các ví dụ nhấn mạnh cách giữ đủ dữ liệu và tự tạo ca kiểm thử trước khi nộp lên hệ thống chấm.

## 1. Chốt loại đồ thị và định nghĩa chu trình

Phần cài đặt chính xét đa đồ thị vô hướng có thể có khuyên:

~~~text
n = số đỉnh
m = số cạnh logic trong đầu vào
đỉnh nội bộ: 0 đến n-1
mã cạnh: 0 đến m-1
~~~

Một cạnh vô hướng e={u,v} cho phép đi từ u tới v hoặc từ v tới u. Hai cạnh có cùng hai đầu nhưng mã khác nhau vẫn là hai cạnh khác nhau.

Bài học công nhận:

- Một khuyên là chu trình độ dài 1.
- Hai cạnh song song khác mã tạo chu trình độ dài 2.
- Chu trình dài hơn dùng các cạnh khác nhau, đỉnh đầu trùng đỉnh cuối và không lặp đỉnh ở giữa.

Một số đề chỉ gọi chu trình khi có ít nhất ba đỉnh khác nhau. Khi ấy phải theo định nghĩa ấy và thiết kế lại phần báo chu trình. Không tự loại khuyên hoặc cạnh song song khỏi dữ liệu nếu các phần khác của bài vẫn cần chúng.

### 1.1. Hai bản ghi kề không phải hai cạnh khác nhau

Để duyệt cạnh vô hướng {u,v}, thường lưu:

~~~text
trong adj[u]: bản ghi tới v
trong adj[v]: bản ghi tới u
~~~

Đó là hai hướng nhìn của cùng một cạnh logic. Đi u→v rồi quay v→u bằng đúng cùng mã không tạo chu trình hai cạnh theo định nghĩa đang dùng: ta chỉ đi lại một cạnh.

Nếu còn một cạnh thứ hai nối u,v với mã khác, đi bằng cạnh thứ nhất rồi về bằng cạnh thứ hai mới tạo một chu trình hai cạnh.

Danh tính cạnh, không chỉ cặp đầu mút, quyết định hai tình huống này khác nhau.

### 1.2. Khuyên và bậc đỉnh

Với quy ước hai bản ghi cho mỗi cạnh vô hướng, khuyên {u,u} được thêm hai lần vào cùng adj[u].

Mỗi khuyên đóng góp 2 vào bậc vô hướng. Tổng kích thước các danh sách kề là:

~~~text
tổng adj[u].size() = 2m
~~~

kể cả khi có khuyên.

Hai bản ghi của khuyên dùng cùng edgeId. Khi chỉ muốn xử lý mỗi cạnh logic một lần, phải dùng mã để tránh đếm nó hai lần. Khi duyệt các quan hệ kề, có thể xét cả hai bản ghi nếu thao tác được thiết kế không gây tác dụng lặp sai.

## 2. Biểu diễn giữ mã cạnh

Dùng hai cấu trúc:

~~~cpp
struct Edge {
    int u;
    int v;
};

struct Arc {
    int to;
    int edgeId;
};

vector<Edge> edges;
vector<vector<Arc>> adjacency(n);
~~~

Khi đọc cạnh thứ id có hai đầu u,v:

~~~cpp
edges.push_back({u, v});
adjacency[u].push_back({v, id});
adjacency[v].push_back({u, id});
~~~

Đoạn này cố ý không tách riêng u==v. Với khuyên, cả hai push vào cùng danh sách.

### 2.1. Ví dụ lưu hai cạnh song song và một khuyên

~~~text
e0={0,1}
e1={0,1}
e2={1,1}
~~~

Danh sách:

~~~text
adj[0]:
    (to=1, id=0)
    (to=1, id=1)

adj[1]:
    (to=0, id=0)
    (to=0, id=1)
    (to=1, id=2)
    (to=1, id=2)
~~~

Có 3 cạnh logic và 6 bản ghi. Không đổi các danh sách thành set<int> các đỉnh đến, vì set ấy sẽ gộp các bản sao và làm mất mã.

Nếu chỉ giữ ma trận boolean:

~~~text
hasEdge[0][1]=true
hasEdge[1][0]=true
hasEdge[1][1]=true
~~~

ta không biết có bao nhiêu cạnh 0–1. Không thể khôi phục tính cầu theo từng cạnh gốc từ thông tin đã mất này.

### 2.2. Mã phải ổn định

Nếu id là vị trí trong edges, không sort lại edges rồi tiếp tục dùng các id cũ trong adjacency.

Muốn xử lý cạnh theo một thứ tự khác, có thể sắp một vector các id. Bản ghi edges[id] vẫn ở vị trí ban đầu.

Trong đầu ra, nên in mã cạnh cầu thay vì chỉ in hai đầu. Một cặp đỉnh có thể có nhiều cạnh và việc xóa một cạnh phải chỉ rõ xóa cạnh nào.

### 2.3. Một biểu diễn khác dùng mã bản ghi

Có thể đánh số hai bản ghi của một cạnh lần lượt 2*id và 2*id+1. Khi được dựng theo cặp nhất quán, bản ghi ngược là arcIndex XOR 1.

Khi DFS truyền bản ghi đi vào, chỉ bỏ đúng bản ghi ngược ấy. Đây là một cách khác để biểu diễn cùng danh tính cạnh.

Không dùng XOR 1 nếu các bản ghi không được thêm theo cặp liên tiếp. Quy tắc bit dựa trên bố trí đã quy định, không phải thuộc tính tự nhiên của mọi adjacency.

Chương trình trong bài dùng edgeId logic chung cho hai chiều, nên đọc dễ hơn và không phụ thuộc thứ tự cặp trong một mảng liên tục.

## 3. Lỗi bỏ mọi cạnh về đỉnh cha

Một mẫu thường thấy:

~~~cpp
for (int v : adjacency[u]) {
    if (v == parentVertex) {
        continue;
    }
    // ...
}
~~~

Trên cây đơn, giữa u và cha chỉ có đúng một cạnh, nên bỏ theo đỉnh cha tình cờ tương đương bỏ cạnh đi vào.

Trên đa đồ thị, hai điều kiện không còn tương đương.

### 3.1. Phản ví dụ hai đỉnh

Có hai cạnh:

~~~text
e0={0,1}
e1={0,1}
~~~

DFS từ 0 đi qua e0 để phát hiện 1:

~~~text
parent[1]=0
parentEdge[1]=e0
~~~

Tại 1:

- Bản ghi e0 về 0 là cùng cạnh cây vừa dùng; cần bỏ.
- Bản ghi e1 về 0 là cạnh khác; cần xử lý.

Nếu bỏ mọi v==0, code làm mất e1. Nó có thể không thấy chu trình 0–1–0 và kết luận e0 là cầu, dù xóa e0 vẫn còn e1 nối hai đỉnh.

### 3.2. Điều kiện đúng theo mã cạnh

~~~cpp
if (arc.edgeId == parentEdge[u]) {
    continue;
}
~~~

Mã cạnh e1 khác parentEdge[u] nên được giữ.

Khuyên không bao giờ là cạnh phát hiện đỉnh mới, vì đầu kia là chính u và u đã được đánh dấu. Nó không trở thành parentEdge, nên không bị điều kiện này xóa nhầm.

Lưu ý về cạnh song song và việc truyền chỉ số cạnh đi vào được nêu trong [cp-algorithms: Finding bridges](https://cp-algorithms.com/graph/bridge-searching.html#implementation). Ý chính là chỉ bỏ cạnh cây dùng để vào đỉnh; các cạnh khác cùng về cha vẫn là thông tin của đồ thị.

### 3.3. Chỉ bỏ một lần theo cha có thể làm được gì?

Nếu không giữ mã, có thể dùng một cờ cho biết đã bỏ đúng một bản ghi tới parent hay chưa, rồi xử lý các bản ghi tới parent còn lại.

Cách đó có thể đủ cho một số bài low-link chỉ cần thông tin cấu trúc, nếu danh sách hai chiều được dựng đúng. Nhưng nó không xác định thuận tiện mã của cạnh chứng cứ và dễ khó mở rộng khi cạnh có thuộc tính.

Giữ edgeId ngay khi đọc thường rõ ràng hơn: cùng một quy tắc phục vụ bỏ cạnh đi vào, báo cầu, xóa thử một cạnh và khôi phục chu trình.

Không kết hợp cờ bỏ một lần với việc bỏ thêm mọi edgeId cha, vì có thể bỏ hai cạnh khác nhau thay vì một.

## 4. Trạng thái đỉnh khác trạng thái cạnh

Với DFS, dùng:

~~~text
color[u]=0: chưa phát hiện
color[u]=1: đang hoạt động trên nhánh hiện tại
color[u]=2: đã hoàn tất
~~~

Và:

~~~text
parent[u]: đỉnh phát hiện u
parentEdge[u]: cạnh dùng để phát hiện u
~~~

Đánh dấu u khi vào, trước khi xét các cạnh đi ra. Nếu đợi tới lúc rời, chu trình hoặc khuyên có thể làm gọi lại u trong khi nó chưa được đánh dấu.

### 4.1. Đỉnh đã thăm không làm một cạnh biến mất

Một cạnh tới đỉnh đã thăm vẫn có thể:

- Là bản ghi ngược của cạnh cây cần bỏ.
- Là một cạnh song song khác về cha.
- Là cạnh về tổ tiên.
- Là khuyên.
- Là bản ghi nhìn từ tổ tiên xuống một hậu duệ đã hoàn tất.

Các trường hợp này có ý nghĩa khác nhau. visited chỉ trả lời một câu hỏi về đỉnh, không cho toàn bộ thông tin về cạnh.

### 4.2. Đỉnh xám là tổ tiên khi mô phỏng DFS đúng

Trong DFS đệ quy, các đỉnh màu 1 nằm trên chuỗi lời gọi từ gốc tới đỉnh đang xử lý.

DFS lặp cần giữ khung (u,nextIndex). Cha tạm dừng khi con hoạt động; chỉ khi mọi hàng xóm của u được xét mới chuyển u sang màu 2.

Nếu đánh dấu mọi hàng xóm là màu 1 ngay khi đẩy cùng lúc vào một stack, một số đỉnh xám có thể chỉ là anh em đang chờ. Khi ấy suy luận “màu 1 là tổ tiên” không còn được bảo đảm.

Phần cài đặt sau mô phỏng từng bước vào–ra bằng khung để dùng đúng các quan hệ tổ tiên và thời điểm hoàn tất low.

## 5. Phát hiện chu trình với cạnh song song và khuyên

Sau khi bỏ đúng parentEdge, xét một bản ghi u→v:

~~~text
v màu 0:
    cạnh cây, phát hiện v

v màu 1:
    cạnh tới tổ tiên đang hoạt động hoặc tới chính u
    tạo một chu trình

v màu 2:
    ở lần nhìn hiện tại, không cần khôi phục chu trình từ cạnh này
~~~

Trong một DFS vô hướng thực sự đi sâu, cạnh không thuộc cây nối tổ tiên với hậu duệ; nó được nhìn ở phía hậu duệ khi tổ tiên còn xám. Lần nhìn từ phía tổ tiên sau đó có thể gặp hậu duệ đã đen. Không cần dựng cùng chu trình lần thứ hai.

### 5.1. Cạnh cây ngược không được báo chu trình

Chỉ có một cạnh {0,1}. DFS đi 0→1; tại 1, nếu thấy 0 màu 1 rồi báo vòng, ta đã dùng e0 hai lần.

Bỏ parentEdge trước khi xét màu loại trường hợp giả này. Khi không có cạnh khác, đồ thị hai đỉnh một cạnh không có chu trình.

### 5.2. Hai cạnh song song tạo vòng hai cạnh

Đi e0 từ 0 sang 1. Tại 1, e1 về 0 không bị bỏ và 0 màu 1.

Chu trình chứng cứ:

~~~text
đỉnh: [0,1,0]
cạnh: [e0,e1]
~~~

Hai mã khác nhau, nên đây là hai cạnh thật. Không chỉ in [0,1,0] rồi bỏ mã, vì dãy đỉnh một mình chưa phân biệt quay lại cùng e0 với dùng e1.

### 5.3. Khuyên tạo vòng một cạnh

Tại u, bản ghi khuyên có v=u màu 1. Đường cây từ u tới chính u có 0 cạnh; thêm khuyên đóng vòng:

~~~text
đỉnh: [u,u]
cạnh: [loopId]
~~~

Khuyên có hai bản ghi trong adj[u], nhưng cùng một mã. Nếu chỉ cần một chu trình, lưu lần đầu là đủ. Không cần đếm nó là hai chu trình khác nhau.

### 5.4. Khôi phục một vòng từ cạnh về tổ tiên

Giả sử cạnh khác parentEdge nối u tới tổ tiên v.

Lần parent từ u về v, đảo dãy để có đường cây v→…→u. Mã cạnh của từng bước là parentEdge của đỉnh con. Cuối cùng thêm cạnh đang xét u→v.

Dãy có k mã cạnh và k+1 đỉnh, đầu bằng cuối. Các cạnh cây khác nhau; cạnh đóng vòng không phải cạnh cây đi vào u và nối về tổ tiên, nên không lặp một cạnh của đường cây.

Với khuyên, phần đường cây rỗng. Với cạnh song song về cha, phần đường cây có đúng một cạnh. Một công thức khôi phục vì thế bao quát cả ba độ dài vòng.

Không hứa đây là chu trình ngắn nhất. Thứ tự DFS quyết định vòng nào được thấy trước.

## 6. Low-link: thấy rõ tác hại khi bỏ sai cạnh

Low-link cung cấp một ví dụ quan trọng vì lỗi ở cạnh song song có thể làm sai toàn bộ kết luận cầu.

Khi phát hiện u:

~~~text
tin[u]=low[u]=timer++
~~~

tin[u] là thứ tự vào. low[u] biểu diễn thời điểm vào nhỏ nhất có thể đạt từ cây con DFS của u bằng một chuỗi cạnh cây đi xuống và tối đa một cạnh không phải cây quay về tổ tiên.

Các quy tắc chuẩn trong đồ thị vô hướng:

~~~text
cạnh cây u->v:
    sau khi xử lý xong v:
        low[u]=min(low[u],low[v])

cạnh không phải cây từ u về tổ tiên v:
    low[u]=min(low[u],tin[v])
~~~

Không dùng low[v] thay tin[v] một cách tùy ý cho một cạnh đã gặp. Ý nghĩa chuyển từ con cây hoàn tất và ý nghĩa một cạnh quay về là hai bước khác nhau.

### 6.1. Cầu theo đúng một cạnh logic

Một cạnh là cầu nếu xóa riêng cạnh ấy làm số thành phần liên thông tăng.

Với cạnh cây e nối cha u tới con v:

~~~text
e là cầu <=> low[v] > tin[u]
~~~

Nếu low[v]≤tin[u], có một cách quay từ cây con v về u hoặc tổ tiên u mà không cần dùng lại e. Nếu lớn hơn, e là lối nối duy nhất từ nhánh đó tới phần trên.

Cạnh không thuộc cây DFS không là cầu, vì đường cây giữa hai đầu tạo một lựa chọn khác. Khuyên cũng không là cầu vì xóa nó không làm mất quan hệ giữa hai đỉnh khác nhau.

### 6.2. Truy vết low trên hai cạnh song song

Với tin[0]=0, tin[1]=1 và e0 là cạnh cây:

~~~text
ban đầu low[1]=1

bỏ e0 về cha
xử lý e1 về 0:
    low[1]=min(1,tin[0])=0
~~~

Khi v=1 hoàn tất:

~~~text
low[1]=0
tin[0]=0
low[1]>tin[0] là sai
~~~

e0 không là cầu. e1 không thuộc cây cũng không là cầu.

Nếu bỏ mọi cạnh tới cha, low[1] giữ 1 và e0 bị báo nhầm là cầu. Đây là phản ví dụ chỉ hai đỉnh đủ để kiểm tra mẫu low-link.

### 6.3. Khuyên không hạ low xuống một tổ tiên

Khuyên tại u tạo:

~~~text
low[u]=min(low[u],tin[u])
~~~

Mà low[u] đã không lớn hơn tin[u], nên không đổi. Nó chứng minh có chu trình theo định nghĩa vòng một cạnh, nhưng không giúp nhánh u nối tới cha qua một đường khác.

Thêm khuyên vào một đầu của một cầu không làm cầu ấy biến mất. Ví dụ {0,1} cùng khuyên tại 1: cạnh 0–1 vẫn là cầu.

Không suy “một đỉnh nằm trên chu trình nào đó thì cạnh cha của nó không thể là cầu”. Cần một đường thay thế băng qua đúng chỗ cắt, không chỉ một vòng nội bộ tại đỉnh.

### 6.4. Thời điểm lấy low của con

low[v] chỉ hoàn tất sau khi DFS đã xét hết nhánh v. Trong code đệ quy, phép gộp nằm sau dfs(v). Trong code lặp, nó nằm khi khung v rời ngăn xếp.

Nếu cập nhật hoặc quyết định cầu ngay khi phát hiện v, các cạnh quay về của những hậu duệ chưa được xử lý, nên có thể báo cầu quá sớm.

Bài này dùng cùng quy trình vào–ra cho việc phát hiện chu trình và hoàn tất low. Chúng dùng chung cây DFS nhưng có mục tiêu khác nhau.

## 7. Đỉnh khớp: vì sao dấu so sánh khác cầu?

Một đỉnh là đỉnh khớp nếu xóa đỉnh và mọi cạnh gắn với nó làm số thành phần liên thông tăng so với đồ thị ban đầu.

Với u không phải gốc DFS, nếu có một con cây v thỏa:

~~~text
low[v] >= tin[u]
~~~

thì u là đỉnh khớp.

Dấu bằng quan trọng: một đường quay về đúng u giúp tránh dùng cạnh cha–con khi chỉ xóa cạnh, nhưng không giúp khi xóa chính u.

Đối với gốc, điều kiện riêng là:

~~~text
gốc có ít nhất hai con trong cây DFS
~~~

Đếm con cây, không đếm bậc hoặc kích thước adj[root]. Hai cạnh song song tới cùng một đỉnh tạo một con cây; khuyên không tạo con cây nào.

Điều kiện low và ngoại lệ gốc được mô tả trong [cp-algorithms: Finding articulation points](https://cp-algorithms.com/graph/cutpoints.html). Khi áp dụng lên đa đồ thị, vẫn cần biểu diễn cạnh đi vào chính xác như đã xây ở trên.

### 7.1. Cặp cạnh song song không tạo thêm đỉnh sau xóa

Đồ thị chỉ có hai đỉnh và hai cạnh song song. Không cạnh nào là cầu. Cũng không đỉnh nào là khớp: xóa một đỉnh để lại một đỉnh, số thành phần vẫn là 1.

Gốc DFS có một con, không phải hai, dù bậc gốc bằng 2.

### 7.2. Có thể không có cầu nhưng vẫn có đỉnh khớp

Nối 0 với 1 bằng hai cạnh song song, và 1 với 2 bằng hai cạnh song song.

Không cạnh nào là cầu vì mỗi cặp có đường thay thế. Nhưng xóa đỉnh 1 tách 0 và 2, nên 1 là đỉnh khớp.

Trong DFS gốc 0, nhánh 2 có low[2]=tin[1]. Dấu ≥ nhận đúng khớp 1, còn dấu > không báo hai cạnh 1–2 là cầu.

Nếu dùng chung một dấu so sánh cho cầu và khớp, ca này làm lộ lỗi.

### 7.3. Đánh dấu khớp một lần

Một đỉnh có thể có nhiều con cùng thỏa điều kiện khớp. Dùng một mảng boolean isArticulation[u] rồi gom kết quả cuối để không in trùng.

Không tăng số đỉnh khớp mỗi lần gặp một con thỏa mà chưa kiểm tra u đã được đếm chưa. Số nhánh bị tách và số đỉnh khớp là hai thống kê khác nhau.


## 8. Chương trình C++17 hoàn chỉnh cho đa đồ thị vô hướng

Chương trình thực hiện một rừng DFS trên toàn đồ thị và in:

- Số thành phần liên thông.
- Các mã cạnh cầu.
- Các đỉnh khớp.
- Một chu trình theo quy ước cho phép vòng 1 và 2 cạnh, hoặc NONE nếu không có.

Các thông tin cầu và khớp giúp quan sát trực tiếp hậu quả của việc xử lý đúng mã cạnh. Nếu đề chỉ cần tìm thành phần hoặc một chu trình, có thể bỏ các trường low và các phần tính không dùng.

Đầu vào:

~~~text
n m
m dòng u v
~~~

Giả thiết:

- 1 ≤ n ≤ 200 000; 0 ≤ m ≤ 400 000.
- Nhãn đỉnh đầu vào từ 1 đến n.
- Cạnh vô hướng, có thể song song và có khuyên.
- Mã cạnh là thứ tự nhập từ 1 đến m.
- Đồ thị giữ nguyên khi chạy.
- Duyệt gốc theo nhãn tăng, hàng xóm theo thứ tự nhập.

Đầu ra:

~~~text
COMPONENTS <số thành phần>
BRIDGE_IDS <các mã cầu tăng dần>
ARTICULATION_VERTICES <các đỉnh khớp tăng dần>
~~~

Sau đó, nếu không có chu trình:

~~~text
CYCLE NONE
~~~

Nếu có:

~~~text
CYCLE_LENGTH <k>
CYCLE_VERTICES <k+1 đỉnh, đầu trùng cuối>
CYCLE_EDGE_IDS <k mã cạnh>
~~~

Một dòng danh sách có thể chỉ có nhãn, không có phần tử. Không yêu cầu chu trình ngắn nhất.

### 8.1. Code đầy đủ

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

struct Edge {
    int u;
    int v;
};

struct Arc {
    int to;
    int edgeId;
};

struct Frame {
    int vertex;
    int nextIndex;
};

struct Cycle {
    vector<int> vertices;
    vector<int> edgeIds;
};

struct Analysis {
    int componentCount = 0;
    vector<int> component;
    vector<int> parent;
    vector<int> parentEdge;
    vector<int> tin;
    vector<int> low;
    vector<unsigned char> isBridge;
    vector<unsigned char> isArticulation;
    Cycle cycle;
};

Cycle restoreCycle(
    int u,
    int ancestor,
    int closingEdge,
    const vector<int>& parent,
    const vector<int>& parentEdge
) {
    Cycle result;

    for (int x = u; x != ancestor; x = parent[x]) {
        assert(x != -1);
        result.vertices.push_back(x);
    }
    result.vertices.push_back(ancestor);
    reverse(result.vertices.begin(), result.vertices.end());

    for (int i = 1;
         i < static_cast<int>(result.vertices.size());
         ++i) {
        int child = result.vertices[i];
        result.edgeIds.push_back(parentEdge[child]);
    }

    result.edgeIds.push_back(closingEdge);
    result.vertices.push_back(ancestor);
    return result;
}

Analysis analyzeUndirected(
    const vector<vector<Arc>>& adjacency,
    int edgeCount
) {
    int n = static_cast<int>(adjacency.size());

    Analysis result;
    result.component.assign(n, -1);
    result.parent.assign(n, -1);
    result.parentEdge.assign(n, -1);
    result.tin.assign(n, -1);
    result.low.assign(n, -1);
    result.isBridge.assign(edgeCount, 0);
    result.isArticulation.assign(n, 0);

    vector<unsigned char> color(n, 0);
    vector<int> treeChildren(n, 0);
    vector<Frame> frames;
    frames.reserve(n);

    int timer = 0;

    for (int root = 0; root < n; ++root) {
        if (color[root] != 0) {
            continue;
        }

        int componentId = result.componentCount++;
        result.component[root] = componentId;
        result.tin[root] = result.low[root] = timer++;
        color[root] = 1;
        frames.push_back({root, 0});

        while (!frames.empty()) {
            Frame& frame = frames.back();
            int u = frame.vertex;

            if (frame.nextIndex
                == static_cast<int>(adjacency[u].size())) {
                // Moi con cua u da hoan tat: low[u] da xong.
                color[u] = 2;
                frames.pop_back();

                int p = result.parent[u];

                if (p == -1) {
                    if (treeChildren[u] > 1) {
                        result.isArticulation[u] = 1;
                    }
                } else {
                    result.low[p] =
                        min(result.low[p], result.low[u]);

                    if (result.low[u] > result.tin[p]) {
                        result.isBridge[result.parentEdge[u]] = 1;
                    }

                    // Goc duoc xu ly bang so con cay, khong bang low.
                    if (result.parent[p] != -1
                        && result.low[u] >= result.tin[p]) {
                        result.isArticulation[p] = 1;
                    }
                }

                continue;
            }

            Arc arc = adjacency[u][frame.nextIndex++];

            // Chi bo dung canh logic da dung de vao u.
            if (arc.edgeId == result.parentEdge[u]) {
                continue;
            }

            int v = arc.to;

            if (color[v] == 0) {
                ++treeChildren[u];
                result.parent[v] = u;
                result.parentEdge[v] = arc.edgeId;
                result.component[v] = componentId;
                result.tin[v] = result.low[v] = timer++;
                color[v] = 1;

                frames.push_back({v, 0});
            } else if (color[v] == 1) {
                // Canh ve to tien, hoac khuyen v == u.
                result.low[u] = min(result.low[u], result.tin[v]);

                if (result.cycle.edgeIds.empty()) {
                    result.cycle = restoreCycle(
                        u,
                        v,
                        arc.edgeId,
                        result.parent,
                        result.parentEdge
                    );
                }
            } else {
                // Voi DFS vo huong nay, day la lan nhin ve
                // hau due da xong; khong co ung vien low moi.
            }
        }
    }

    assert(timer == n);
    return result;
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

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    assert(1 <= n && n <= 200000);
    assert(0 <= m && m <= 400000);

    vector<Edge> edges;
    edges.reserve(m);
    vector<vector<Arc>> adjacency(n);

    for (int edgeId = 0; edgeId < m; ++edgeId) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);

        edges.push_back({u, v});
        adjacency[u].push_back({v, edgeId});
        adjacency[v].push_back({u, edgeId});
    }

    Analysis result = analyzeUndirected(adjacency, m);

    vector<int> bridgeIds;
    for (int id = 0; id < m; ++id) {
        if (result.isBridge[id]) {
            bridgeIds.push_back(id);
        }
    }

    vector<int> articulationVertices;
    for (int u = 0; u < n; ++u) {
        if (result.isArticulation[u]) {
            articulationVertices.push_back(u);
        }
    }

    cout << "COMPONENTS " << result.componentCount << '\n';
    printOneBased("BRIDGE_IDS", bridgeIds);
    printOneBased("ARTICULATION_VERTICES", articulationVertices);

    if (result.cycle.edgeIds.empty()) {
        cout << "CYCLE NONE\n";
        return 0;
    }

    const Cycle& cycle = result.cycle;
    assert(cycle.vertices.size() == cycle.edgeIds.size() + 1);
    assert(cycle.vertices.front() == cycle.vertices.back());

    for (int i = 0;
         i < static_cast<int>(cycle.edgeIds.size());
         ++i) {
        const Edge& edge = edges[cycle.edgeIds[i]];
        int a = cycle.vertices[i];
        int b = cycle.vertices[i + 1];

        assert((edge.u == a && edge.v == b)
            || (edge.u == b && edge.v == a));
    }

    cout << "CYCLE_LENGTH " << cycle.edgeIds.size() << '\n';
    printOneBased("CYCLE_VERTICES", cycle.vertices);
    printOneBased("CYCLE_EDGE_IDS", cycle.edgeIds);

    return 0;
}
~~~

### 8.2. Ví dụ kết hợp

Đầu vào:

~~~text
6 7
1 2
1 2
2 3
3 3
3 4
4 5
5 3
~~~

Đầu ra theo thứ tự duyệt của code:

~~~text
COMPONENTS 2
BRIDGE_IDS 3
ARTICULATION_VERTICES 2 3
CYCLE_LENGTH 2
CYCLE_VERTICES 1 2 1
CYCLE_EDGE_IDS 1 2
~~~

Diễn giải:

- Đỉnh 6 cô lập, nên có hai thành phần.
- Cạnh mã 1,2 song song: không cạnh nào là cầu.
- Cạnh mã 3 nối nhóm {1,2} với nhóm {3,4,5}, nên là cầu.
- Khuyên mã 4 tại 3 không thay thế được cạnh 2–3.
- Ba cạnh mã 5,6,7 tạo tam giác, nên không cạnh nào là cầu.
- Xóa đỉnh 2 tách 1 khỏi phần còn lại của thành phần; xóa 3 tách {1,2} khỏi {4,5}.
- Chu trình được lưu đầu tiên là vòng hai cạnh mã 1,2.

Code không dừng toàn bộ DFS ngay khi có chu trình. Nó tiếp tục để tính đủ cầu, khớp và thành phần. Biến cycle chỉ giữ một chứng cứ để tránh khôi phục lặp mọi vòng.

### 8.3. Ví dụ chỉ có khuyên

~~~text
1 1
1 1
~~~

Đầu ra:

~~~text
COMPONENTS 1
BRIDGE_IDS
ARTICULATION_VERTICES
CYCLE_LENGTH 1
CYCLE_VERTICES 1 1
CYCLE_EDGE_IDS 1
~~~

Không có cầu hoặc đỉnh khớp. Xóa khuyên không đổi liên thông; xóa đỉnh duy nhất không làm số thành phần tăng.

Khuyên xuất hiện hai lần trong adjacency[1] theo nhãn đầu vào, nhưng chỉ một cạnh logic được in trong vòng.

### 8.4. Ví dụ không có chu trình

~~~text
3 2
1 2
2 3
~~~

Đầu ra:

~~~text
COMPONENTS 1
BRIDGE_IDS 1 2
ARTICULATION_VERTICES 2
CYCLE NONE
~~~

Nếu quên bỏ bản ghi ngược của cạnh cây, code có thể báo vòng giả 1–2–1 bằng cùng cạnh. Nếu bỏ theo mã đúng, không có vòng.

### 8.5. Tại sao không đánh dấu usedEdge cho toàn bộ low-link?

DFS low-link thường cần nhìn một cạnh không phải cây từ phía hậu duệ để cập nhật low, rồi có thể bỏ qua tác dụng ở phía tổ tiên. Quy tắc màu và parentEdge đã xác định việc ấy.

Một mảng usedEdge chỉ thích hợp nếu ta đã quy định rõ thời điểm mỗi cạnh được xử lý và tác dụng cần giữ ở cả hai phía. Đánh dấu tùy tiện khi gặp lần đầu có thể làm bỏ lượt cần cập nhật hoặc truyền kết quả sai lúc quay lui.

Code chính không cần usedEdge: mỗi bản ghi được xét, nhưng chỉ đúng loại cạnh tạo tác dụng low. Việc “xét hai bản ghi” không có nghĩa “đếm hai lần kết quả”.

Nếu mục tiêu là dùng mỗi cạnh đúng một lần trong một hành trình Euler, usedEdge[id] có vai trò khác và sẽ được bàn riêng bên dưới. Không chuyển một cờ giữa hai thuật toán mà bỏ qua bất biến của nó.

## 9. Bất biến và tính đúng của cài đặt

### 9.1. Mỗi đỉnh được phát hiện một lần

color chuyển từ 0 sang 1 trước khi đẩy khung. Mọi cạnh tới đỉnh ấy sau đó thấy màu khác 0, nên không tạo thêm lần phát hiện.

Cạnh song song không tạo hai con cây cùng là một đỉnh. Khuyên không phát hiện lại chính u.

Vòng ngoài bắt đầu ở mọi đỉnh còn màu 0, nên không bỏ sót đỉnh cô lập hoặc thành phần khác.

### 9.2. Ngăn xếp mô phỏng lời gọi đang hoạt động

Các khung đang có tạo một đường cha–con. nextIndex chỉ tiến lên, nên mỗi bản ghi của u được xét một lần.

Cha không tiếp tục trong khi con còn ở trên nó. Khi khung u hết cạnh, mọi con đã hoàn tất; lúc này low[u] đã nhận đủ từ các cạnh về tổ tiên và các con cây.

Code gộp low[u] lên cha ngay khi u rời khung. Nó không dùng low còn đang dở để quyết định cầu.

### 9.3. Bỏ đúng cạnh cây

Mỗi v khác gốc có đúng một parentEdge, là cạnh đã phát hiện v.

Bản ghi của cạnh ấy từ v về cha không được dùng để hạ low[v]. Đi ngược đúng cạnh vừa dùng không là một đường thay thế.

Mọi cạnh song song khác có mã khác được giữ và cập nhật tin của cha. Vì vậy, low không mất đường quay thật và không có đường quay giả qua cạnh cây.

### 9.4. Cạnh về đỉnh đen trong DFS vô hướng

Trong một DFS vô hướng đi sâu đúng nghĩa, một cạnh nối hai đỉnh đã được phát hiện phải nối quan hệ tổ tiên–hậu duệ, hoặc là khuyên. Nếu nó nối hai nhánh tách biệt, nhánh được thăm trước đã phải phát hiện nhánh kia qua chính cạnh ấy trước khi hoàn tất.

Khi u đang hoạt động và v đã hoàn tất, v là hậu duệ của u ở lần nhìn này. Lượt từ phía hậu duệ đã có cơ hội thấy u xám và xử lý cạnh ngoài cây.

Bỏ tác dụng ở lượt nhìn v đen không mất một đường quay mới cần thiết cho low[u]. Điều này dựa trên đồ thị vô hướng và cài đặt DFS giữ đúng nhánh, không phải một quy tắc chung cho mọi stack hoặc đồ thị có hướng.

### 9.5. Kết luận cầu và khớp

Khi con u rời cha p, low[u] đã đúng:

- low[u]>tin[p]: không có đường ngoài cạnh cây nối nhánh u về p hoặc phía trên; parentEdge[u] là cầu.
- low[u]≥tin[p] với p không phải gốc: nhánh u không quay được lên tổ tiên thực sự của p nếu xóa p; p là khớp.
- Gốc có hơn một con cây: các nhánh không có cạnh nối tránh gốc, nên xóa gốc làm tách chúng.

Đối với gốc có 0 hoặc 1 con, xóa gốc không tăng số thành phần của phần còn lại. Nhiều cạnh song song và khuyên không làm số con cây tăng giả.

### 9.6. Chu trình chứng cứ không lặp mã cạnh

Cạnh đóng vòng tới một đỉnh xám, nên đường parent từ u về đầu kia tồn tại. Các cạnh cây trên đường ấy khác nhau vì mỗi cạnh phát hiện một đỉnh mới.

Cạnh đóng vòng không trùng cạnh cây trên đường:

- Nếu là khuyên, đường cây rỗng.
- Nếu về cha, parentEdge đã bị loại nên nó phải là cạnh song song khác.
- Nếu về tổ tiên xa hơn, nó không phải bất kỳ cạnh cây liên tiếp nào của chuỗi.

Chứng cứ vì vậy là một chu trình với các mã phân biệt theo định nghĩa bài. Phần main còn kiểm tra hai đầu từng cạnh khớp dãy đỉnh trong bản bật assert.

## 10. Thời gian, bộ nhớ và việc xử lý lặp

### 10.1. Số lần xét bản ghi

Mỗi cạnh logic tạo hai bản ghi kề, kể cả khuyên. nextIndex của mỗi đỉnh tăng tới kích thước danh sách rồi dừng.

Tổng:

~~~text
số lần xét bản ghi = 2m
số lần phát hiện đỉnh = n
số lần đẩy/lấy khung = n
~~~

Mỗi cập nhật tin, low, màu, cờ cầu và khớp là O(1). Chỉ khôi phục một chu trình tối đa n cạnh, nên tổng thời gian O(n+m).

Nếu khôi phục mọi chu trình gặp được bằng cách lần parent mỗi lần, số lượt đi trên cây có thể lớn hơn nhiều. Code giữ một vòng và tiếp tục DFS cho các kết quả khác để bảo toàn cận.

### 10.2. Bộ nhớ

Danh sách kề, mảng edges và kết quả theo cạnh dùng O(n+m). Các mảng theo đỉnh và frames dùng O(n). Chu trình giữ một dãy dài O(n).

Tổng O(n+m), nhưng cần tính hệ số:

- 2m bản ghi Arc.
- m bản ghi Edge.
- n đối tượng vector cho adjacency.
- component, parent, parentEdge, tin, low, treeChildren.
- Các cờ color, isBridge, isArticulation.
- frames có thể sâu n.

Nếu int dùng 4 byte và hai trường int trong Arc chiếm 8 byte, riêng 2m Arc với m=400000 có dữ liệu khoảng 6,4 triệu byte. Còn nhiều vùng khác, capacity và chi phí quản lý container.

Không tuyên bố DFS lặp dùng O(1) ngăn xếp. Nó dùng O(n) khung ở vùng nhớ động thay cho độ sâu lời gọi hàm.

### 10.3. Kiểu số

timer không vượt n, low và tin nằm trong [0,n), số thành phần≤n và số con cây≤n−1. int đủ theo ràng buộc.

Kích thước adjacency[u] có thể tới 2m nếu mọi cạnh là khuyên tại u. Với m≤400000, phép ép sang int trong code vẫn nằm trong cận.

Nếu mở rộng m vượt miền int, phải đổi cả mã cạnh, bộ đếm và cách cấp phát; chỉ đổi timer không giải quyết số bản ghi.

### 10.4. Khi chỉ cần liên thông

Để gán component, DFS chỉ cần trạng thái đã thăm và các hàng xóm hợp lệ. Cạnh song song tạo thêm lượt xét nhưng không làm sai nhãn nếu đánh dấu lúc phát hiện. Khuyên dẫn tới một đỉnh đã thăm nên bị bỏ về mặt mở rộng.

Không bắt buộc dùng low-link cho một bài chỉ hỏi liên thông. Nội dung đầy đủ ở đây giúp thấy chính xác nơi mã cạnh trở nên cần thiết khi phân tích cấu trúc theo từng cạnh.

Dùng đủ dữ liệu cho yêu cầu, rồi bỏ các phần không dùng khi viết lời giải cụ thể để giảm hệ số và nguy cơ lỗi.


## 11. Nếu đồ thị có hướng thì quy tắc nào thay đổi?

Chương trình ở mục 8 chỉ dành cho vô hướng. Không thêm một cờ directed rồi mặc định giữ nguyên mọi công thức low-link.

### 11.1. Cạnh có hướng chỉ thêm một bản ghi đi ra

Với cạnh u→v, thêm vào adj[u]. Không thêm ngược vào adj[v] nếu đề không có cạnh ấy.

Hai cạnh cùng hướng u→v không tạo chu trình. Chúng chỉ là hai cách chuyển từ u tới v. Nếu có thêm v→u thì có chu trình dài 2 bằng hai cạnh khác hướng.

Khuyên u→u là chu trình có hướng dài 1.

### 11.2. Không bỏ mọi cạnh về đỉnh cha

Nếu DFS đi u→v, một cạnh v→u là cạnh có hướng thật và tạo chu trình. Nó không phải bản ghi ngược được thêm để biểu diễn một cạnh vô hướng.

Trong phát hiện chu trình có hướng, xét cạnh tới đỉnh màu 1 mà không bỏ theo đỉnh cha. Mỗi cạnh có hướng là một đối tượng riêng.

Nếu dùng chung edgeId cho hai hướng nhưng thật sự muốn coi chúng là hai cạnh có hướng độc lập, việc bỏ theo cùng id có thể làm mất chu trình. Mã phải phản ánh đúng đối tượng logic của mô hình.

### 11.3. Cạnh tới đỉnh đã hoàn tất có thể nối nhánh khác

Đồ thị có hướng có thể có cạnh chéo giữa những nhánh đã thăm. Không áp nguyên suy luận “đỉnh đen là hậu duệ” của DFS vô hướng.

Để nhận biết chu trình có hướng, cạnh tới màu 1 đóng vòng trên nhánh hoạt động; cạnh tới màu 2 riêng nó không chứng minh vòng.

Để tính SCC, một số thuật toán cũng dùng biến tên low nhưng có bất biến, ngăn xếp và điều kiện cập nhật riêng. Không dùng trực tiếp low cầu vô hướng hoặc thay tin bằng low ở mọi cạnh để biến code thành Tarjan SCC.

Tên biến giống nhau không làm hai thuật toán có cùng định nghĩa.

### 11.4. Cầu và đỉnh khớp có hướng là bài khác

Trong đồ thị có hướng, xóa một cạnh có thể ảnh hưởng khả năng đi tới hoặc liên thông mạnh theo cách khác với vô hướng.

Công thức low[child]>tin[parent] của bài được chứng minh cho cầu vô hướng. Nó không tự giải bài cạnh cầu mạnh hoặc đỉnh khớp mạnh của đồ thị có hướng.

Trước khi chuyển code, phải xác định thuộc tính nào cần được bảo toàn sau xóa: liên thông yếu, liên thông mạnh hay khả năng đi từ một nguồn tới một đích.

Nếu đề chỉ hỏi liên thông yếu, có thể bỏ hướng để tạo một đồ thị vô hướng đúng theo định nghĩa ấy. Khi đó, cạnh gốc và mã trong mô hình mới vẫn cần được quản lý rõ ràng.

## 12. Khi nào cần xử lý một cạnh đúng một lần?

Một lần DFS có thể nhìn hai bản ghi của mỗi cạnh. Không phải mọi tác vụ đều cho phép tác dụng hai lần.

### 12.1. Đếm hoặc cộng thuộc tính theo cạnh

Nếu muốn tổng trọng số mọi cạnh logic, cách trực tiếp là:

~~~text
duyệt edges mỗi id đúng một lần
~~~

Nếu cộng trên toàn adjacency vô hướng, mỗi cạnh bị cộng hai lần, kể cả khuyên theo quy ước bài. Có thể chia 2 trong một số thống kê tuyến tính, nhưng không dùng cách đó cho mọi tác dụng không thể đảo hoặc mọi định dạng đầu ra.

Nếu cần vừa duyệt từ đỉnh vừa xuất mỗi cạnh một lần:

~~~text
nếu usedEdge[id] chưa bật:
    bật usedEdge[id]
    xử lý cạnh id
~~~

Khi này, visitedVertex và usedEdge có ý nghĩa khác nhau:

- visitedVertex kiểm soát mở rộng đỉnh.
- usedEdge kiểm soát tác dụng theo từng cạnh logic.

Không thay một mảng bằng mảng kia. Đánh dấu đỉnh không làm mọi cạnh gắn với nó đã được xử lý đủ.

### 12.2. Duyệt Euler khác DFS mở rộng đỉnh

Một hành trình Euler dùng mỗi cạnh đúng một lần, có thể qua một đỉnh nhiều lần.

Nếu dùng visitedVertex để cấm quay lại một đỉnh, ta có thể bỏ các cạnh chưa dùng tại đỉnh ấy. Cần theo dõi cạnh đã dùng và một thuật toán phù hợp như Hierholzer, cùng kiểm tra điều kiện tồn tại.

Với khuyên có hai bản ghi cùng id, lấy bản ghi đầu phải đánh dấu usedEdge[id]. Bản ghi thứ hai sau đó bị bỏ, tránh dùng cùng khuyên hai lần.

Cạnh song song có id khác nên mỗi cạnh vẫn có thể được dùng đúng một lần. Gộp chúng thành một hàng xóm duy nhất sẽ làm mất hành trình cần thiết.

Bài này không cài thuật toán Euler. Điều cần rút ra là chọn đơn vị đánh dấu theo đối tượng mà yêu cầu thao tác: đỉnh, cạnh hay trạng thái phức hợp.

### 12.3. Đếm chu trình không phải đếm các cạnh về tổ tiên

Cạnh về tổ tiên cung cấp một vòng cơ sở khi ghép với đường cây. Số vòng phát hiện theo cách ấy không phải số lượng mọi chu trình khác nhau trong đa đồ thị.

Ví dụ có ba cạnh song song giữa u và v. Chọn một cạnh cây, hai cạnh còn lại tạo hai vòng cơ sở. Nhưng có ba cách chọn cặp cạnh để tạo chu trình dài 2.

Nếu có k cạnh song song giữa hai đỉnh khác nhau, số cặp cạnh là:

~~~text
k*(k-1)/2
~~~

Nếu k lớn, phép nhân cần kiểu đủ rộng trước khi chia.

Nhiều chu trình còn được ghép từ các vòng cơ sở trong đồ thị lớn. Không tăng một biến mỗi lần thấy cạnh xám rồi tuyên bố đó là số chu trình đơn của toàn đồ thị.

Mỗi khuyên là một vòng riêng theo mã. Hai bản ghi của cùng khuyên vẫn không tạo hai vòng khác nhau.

### 12.4. Không cần xóa thật cạnh để bỏ cạnh cha

parentEdge chỉ là một bộ lọc lúc duyệt. Xóa cạnh khỏi adjacency khi đang lặp có thể làm thay đổi chỉ số, mất bản ghi hoặc tốn chi phí dịch vector.

Giữ nguyên cấu trúc và so id là đủ. Nếu bài có thao tác xóa cạnh, có thể dùng trạng thái activeEdge theo id hoặc một biểu diễn động phù hợp, rồi phân tích lại thuật toán.

Cờ “tạm không xét cạnh đi vào trong DFS” không có nghĩa cạnh ấy đã bị xóa khỏi đồ thị gốc.

## 13. Gộp cạnh và bỏ khuyên có thể bảo toàn điều gì?

Một phép đơn giản hóa cần được đánh giá theo câu hỏi đang giải.

### 13.1. Chỉ hỏi khả năng nối giữa các đỉnh

Trong đồ thị vô hướng:

- Bỏ khuyên không đổi phân hoạch liên thông.
- Gộp các cạnh song song thành một cạnh giữa hai đỉnh khác nhau cũng không đổi phân hoạch liên thông.

Vì vậy, nếu chỉ cần thành phần, một biểu diễn đã gộp có thể đủ. Nhưng nếu đồ thị đang ở dạng danh sách cạnh, giữ nguyên cũng chỉ tốn O(n+m), không bắt buộc sắp và unique trước khi DFS.

Bỏ khuyên và gộp cạnh có thể tốn thêm xử lý. Chỉ làm khi nó phục vụ đúng một lợi ích hoặc mô hình cần thiết.

### 13.2. Hỏi cầu theo từng cạnh

Gộp hai cạnh song song thành một làm sai thuộc tính cầu: hai cạnh thật đều không là cầu, nhưng cạnh đại diện duy nhất trong đồ thị gộp có thể là cầu.

Nếu nén theo cặp đầu và giữ multiplicity, có thể dùng số lượng ấy để điều chỉnh một thuật toán được thiết kế đúng. Tuy nhiên, phải giữ đủ mã gốc nếu cần báo kết quả cho từng cạnh.

Chỉ giữ một trọng số nhỏ nhất hoặc một boolean không giữ thông tin số lượng cho câu hỏi xóa một cạnh gốc.

### 13.3. Hỏi đỉnh khớp

Bỏ khuyên và gộp cạnh song song không đổi quan hệ liên thông giữa các đỉnh còn lại sau khi xóa một đỉnh. Do đó, tập đỉnh khớp vô hướng theo định nghĩa số thành phần tăng được bảo toàn bởi phép đơn giản hóa ấy.

Điều này không cho phép kết luận mọi dữ liệu low hoặc mọi kết quả khác đều được giữ nguyên. Cầu và chu trình có thể thay đổi.

Một chương trình kết hợp cầu, khớp và chu trình như bài không được đơn giản hóa dữ liệu chỉ vì một trong ba mục tiêu còn đúng.

### 13.4. Thêm cạnh song song và thêm khuyên

Thêm một khuyên:

- Không đổi số thành phần.
- Không đổi tập cầu hoặc đỉnh khớp.
- Làm đồ thị có chu trình theo định nghĩa vòng độ dài 1.
- Tăng m thêm 1 và bậc của đỉnh thêm 2.

Thêm một bản sao song song của cạnh e có hai đầu khác nhau:

- Không đổi số thành phần hoặc tập đỉnh khớp.
- Cạnh e và bản sao mới không là cầu.
- Các cạnh khác không đổi tính cầu.
- Tạo một chu trình hai cạnh.

Các tính chất này rất hữu ích để tạo dữ liệu đối chiếu. Cần giữ id cũ khi so kết quả cầu trước và sau, vì số cạnh và danh sách mã đã tăng.

### 13.5. Kiểm tra rừng bằng số cạnh

Với đa đồ thị vô hướng theo quy ước bài, gọi c là số thành phần. Một rừng không có khuyên hoặc chu trình hai cạnh có:

~~~text
m=n-c
~~~

Ngược lại, trong mỗi thành phần liên thông có ít nhất s−1 cạnh, và đúng s−1 cạnh buộc phần ấy là cây không chu trình. Vì vậy, m=n-c trên toàn đồ thị cũng là tiêu chuẩn rừng trong mô hình này.

Mọi khuyên hoặc cạnh song song ngoài cây làm số cạnh tăng vượt mức tối thiểu của thành phần. Không được gộp chúng rồi dùng số cạnh đã gộp để kiểm tra rừng của đồ thị gốc.

Tiêu chuẩn chỉ cho biết có chu trình hay không, chưa xuất một vòng chứng cứ và không chỉ rõ cầu/khớp. Nếu bài cần các thông tin ấy, vẫn cần cấu trúc tương ứng.

## 14. Tự tạo ca kiểm thử từ những phản ví dụ nhỏ

Các ca dưới đây hướng dẫn người học kiểm tra cài đặt. Chúng nhắm vào giả thiết dễ bị ẩn trong một mẫu DFS của đồ thị đơn.

### 14.1. Không có cạnh

Với n=4,m=0:

~~~text
số thành phần=4
không cầu
không khớp
không chu trình
~~~

Tất cả đỉnh phải được xét bởi vòng ngoài, kể cả không xuất hiện trên cạnh.

Một lần DFS từ đỉnh 1 chỉ tìm được một thành phần. Không dùng kết quả một lượt làm kết quả toàn đồ thị.

### 14.2. Một cạnh duy nhất

Hai đỉnh u,v, một cạnh e:

~~~text
số thành phần=1
e là cầu
không khớp
không chu trình
~~~

Đây là ca bắt việc không bỏ bản ghi ngược của cạnh cây. Nếu code báo chu trình [u,v,u] với dãy [e,e], chứng cứ đang lặp một cạnh và không hợp lệ.

### 14.3. Hai cạnh song song

Hai đỉnh u,v, hai cạnh e0,e1:

~~~text
số thành phần=1
không cầu
không khớp
có vòng hai cạnh
~~~

Đây là ca bắt điều kiện bỏ mọi hàng xóm bằng cha. Sau DFS từ u, low[v] phải có thể hạ về tin[u] nhờ cạnh không dùng để phát hiện.

Nếu chương trình chỉ in một chu trình, kiểm tra hai mã khác nhau. Dãy đỉnh đầu–cuối trùng không đủ làm bằng chứng.

### 14.4. Ba cạnh song song

Thêm e2 cùng hai đầu. Vẫn không cầu, không khớp và có chu trình.

Nếu chỉ tìm một vòng, kết quả hai trong ba mã là đủ. Nếu một bộ kiểm tra đòi đúng một cặp mã cố định, nó đang hạn chế đầu ra hơn yêu cầu “bất kỳ chu trình”.

Bậc hai đỉnh bằng 3. Số bản ghi tổng bằng 6, không phải 3 hoặc 9.

### 14.5. Một khuyên và khuyên gắn vào cầu

Lưới ví dụ cạnh, không phải lưới ô:

~~~text
e0={0,1}
e1={1,1}
~~~

Kết quả:

~~~text
e0 là cầu
e1 không là cầu
không có đỉnh khớp
có vòng một cạnh e1
~~~

Cạnh e0 vẫn nối duy nhất hai đỉnh. Khuyên tại 1 không tạo đường thay thế qua chỗ nối 0–1.

Đổi thành n=3, cạnh 0–1, 1–2 và khuyên tại 1. Hai cạnh đường vẫn là cầu, đỉnh 1 là khớp. Khuyên không làm mọi cạnh gắn với đỉnh ấy mất tính cầu.

### 14.6. Không cầu nhưng có khớp

~~~text
hai cạnh song song 0-1
hai cạnh song song 1-2
~~~

Không cầu. Đỉnh 1 là khớp.

Ca này đặc biệt quan trọng để kiểm tra dấu bằng:

~~~text
cầu: low[child]>tin[parent]
khớp không gốc: low[child]>=tin[parent]
~~~

Dùng > cho khớp sẽ bỏ sót 1. Dùng ≥ cho cầu sẽ báo sai các cạnh trong mỗi cặp song song.

### 14.7. Gốc có bậc lớn nhưng chỉ một con cây

Gốc 0 có nhiều cạnh song song tới 1 và nhiều khuyên tại 0.

Nó có bậc lớn nhưng chỉ một con trong cây DFS, nên không là khớp trong thành phần hai đỉnh. Không dùng adjacency[0].size()>1 để kết luận gốc là khớp.

Với n=1 chỉ có nhiều khuyên, gốc có 0 con cây và không là khớp.

### 14.8. Nhiều con gốc thật sự

Đồ thị hình sao có gốc 0 nối với 1,2,3 bằng các cạnh đơn.

Gốc có ba con cây nên là khớp. Mọi cạnh là cầu, không chu trình.

Thêm một cạnh 1–2. Một nhánh DFS có thể bao phủ cả 1 và 2, nên số con cây của gốc có thể giảm, nhưng gốc vẫn là khớp vì nhánh 3 còn riêng. Đếm phải dựa trên lần phát hiện đỉnh mới, không dựa vào mã hàng xóm.

### 14.9. Nhiều thành phần khác loại

Tạo một thành phần là cây, một thành phần chỉ có khuyên, một thành phần có cặp song song và một đỉnh cô lập.

Kiểm tra:

- Vòng ngoài thăm đủ n đỉnh.
- Số thành phần đúng.
- Cầu chỉ ở các vị trí thật sự làm tăng số thành phần khi xóa.
- Có thể lưu bất kỳ một chu trình nhưng vẫn tính đủ kết quả ở các vùng khác.
- Không dừng toàn thuật toán sau khi tìm vòng nếu còn cần cầu và khớp.

### 14.10. Đối chiếu cầu bằng xóa đúng một cạnh

Trên n,m nhỏ:

1. Tính c là số thành phần ban đầu.
2. Với mỗi id, duyệt lại đồ thị nhưng bỏ mọi bản ghi có edgeId==id.
3. Giữ nguyên tập n đỉnh.
4. Nếu số thành phần mới lớn hơn c, id là cầu.

Với khuyên, phải bỏ cả hai bản ghi cùng mã trong lượt đối chiếu. Với hai cạnh song song, bỏ một mã vẫn giữ cạnh kia.

Không bỏ mọi cạnh có cùng cặp đầu mút, vì đó là một phép xóa nhiều cạnh khác với định nghĩa cầu.

Cách chuẩn này tốn O(m(n+m)) nếu làm cho mọi cạnh, nên chỉ dùng dữ liệu nhỏ. Nó đối chiếu trực tiếp định nghĩa và giúp tìm lỗi low-link.

### 14.11. Đối chiếu khớp bằng xóa một đỉnh

Tính c ban đầu. Với mỗi đỉnh x:

1. Bỏ x khỏi tập đỉnh được duyệt.
2. Bỏ mọi cạnh gắn với x, kể cả khuyên.
3. Đếm số thành phần trong n−1 đỉnh còn lại.
4. Nếu số mới lớn hơn c, x là khớp.

Không tăng số thành phần chỉ vì visited[x] được để trống rồi vẫn bắt đầu một lượt ở x. Đỉnh đã xóa không còn là một đỉnh cô lập trong đồ thị mới.

Với một đỉnh duy nhất, xóa nó để lại 0 thành phần, nhỏ hơn số ban đầu 1, nên không là khớp.

So với toàn đồ thị, không chỉ so thành phần chứa x rồi quên các thành phần khác. Hai cách có thể được quy đổi nhưng phải dùng đúng công thức nền.

### 14.12. Đối chiếu tồn tại chu trình bằng DSU

Duyệt mỗi cạnh logic đúng một lần:

~~~text
nếu u==v:
    có chu trình một cạnh

ngược lại nếu find(u)==find(v):
    có chu trình

ngược lại:
    unite(u,v)
~~~

Khi hai đầu đã nối trong rừng các cạnh trước, cạnh mới cùng đường rừng giữa chúng đóng một vòng. Một cạnh song song thứ hai vì thế được phát hiện.

Không chạy DSU trên cả hai bản ghi adjacency mà quên mã. Bản ghi ngược của cạnh đầu tiên sẽ bị hiểu nhầm là một cạnh mới và tạo vòng giả.

DSU thuận tiện làm chuẩn có/không, nhưng không cung cấp ngay dãy cạnh chu trình nếu không giữ thêm rừng chứng cứ. So tồn tại với DFS rồi kiểm tra chứng cứ DFS riêng.

### 14.13. Kiểm tra chứng cứ

Với chu trình k cạnh:

~~~text
k>=1
vertices.size()==k+1
vertices.front()==vertices.back()
~~~

Mỗi edgeId phải hợp lệ và nối đúng hai đỉnh liên tiếp theo một trong hai chiều. Mọi mã cạnh trong chứng cứ phải khác nhau.

Các đỉnh trước phần tử đóng vòng phải khác nhau theo định nghĩa chu trình của bài. Với khuyên k=1; với cặp song song k=2.

Có thể dùng set các mã chỉ trong bộ kiểm tra chứng cứ để xác nhận không lặp. Đừng dùng việc bộ kiểm tra có set làm lý do chuyển adjacency của lời giải sang set đỉnh.

### 14.14. Sinh dữ liệu ngẫu nhiên

Chọn n nhỏ, chẳng hạn 1..8, rồi mỗi cạnh chọn hai đầu độc lập trong tập đỉnh. Cách này tự sinh được khuyên và cạnh song song.

Nếu bộ sinh chỉ chọn u<v và dùng set cặp đỉnh, nó đã cấm hai loại dữ liệu chủ đề cần kiểm tra.

Đối chiếu:

~~~text
component với BFS hoặc DSU
isBridge với xóa thử từng mã
isArticulation với xóa thử từng đỉnh
có chu trình với DSU theo cạnh logic
chu trình in ra với bộ kiểm tra theo mã
~~~

Lưu seed, n, danh sách cạnh theo thứ tự và các tập kết quả khi có sai lệch. Mã cạnh gắn với thứ tự đầu vào, nên giữ thứ tự ấy trong ca tái hiện.

### 14.15. Kiểm tra bằng biến đổi dữ liệu

Bắt đầu từ một đồ thị đã biết kết quả:

- Thêm khuyên: thành phần, cầu, khớp giữ nguyên; chu trình chắc chắn tồn tại.
- Thêm cạnh song song của một cầu: cặp cạnh ấy đều không là cầu; khớp không đổi.
- Đảo hai đầu mỗi cạnh vô hướng: các tập cầu và khớp không đổi theo mã.
- Hoán vị nhãn: kết quả theo nhãn đổi tương ứng, tập id cầu giữ theo cạnh được ánh xạ.
- Đảo thứ tự cạnh: danh tính cần được ánh xạ lại; low và cây DFS có thể đổi, kết luận cấu trúc không đổi.

Không so trực tiếp các giá trị low giữa hai thứ tự DFS khác nhau rồi báo sai. low và tin phụ thuộc thứ tự phát hiện; cầu và khớp mới là thuộc tính cần giữ.

### 14.16. Ca lớn kiểm tra tài nguyên

Dùng một dây dài n để ép độ sâu DFS, thêm một cạnh song song ở giữa và vài khuyên ở cuối.

- Cài đặt đệ quy có thể chạm giới hạn ngăn xếp.
- Cài đặt khung chỉ đẩy mỗi đỉnh một lần.
- Cạnh giữa có bản sao không là cầu; các cạnh dây khác vẫn là cầu.
- Khuyên không làm mất cầu cuối dây.
- Tổng lượt xét bản ghi vẫn là 2m.

Thử thêm trường hợp n=1 với m lớn khuyên và n=2 với m lớn cạnh song song. Chúng kiểm tra số bản ghi không bị ước lượng chỉ theo số đỉnh hoặc theo số hàng xóm phân biệt.

## 15. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| Một cạnh đơn bị báo chu trình hai bước | Không bỏ bản ghi ngược của cạnh cây |
| Bỏ sót chu trình hai cạnh | Bỏ mọi cạnh tới đỉnh cha hoặc gộp cạnh song song |
| Cạnh trong cặp song song bị báo cầu | parentEdge không được phân biệt hoặc low không nhận cạnh quay thứ hai |
| Thêm khuyên làm mất một cầu | Đã coi vòng tại đỉnh là đường thay thế tới tổ tiên |
| Gốc nhiều cạnh song song bị báo khớp | Đếm bậc thay vì số con cây |
| Không có cầu nhưng thiếu đỉnh khớp | Nhầm dấu ≥ thành > cho khớp không gốc |
| Có khuyên nhưng báo không chu trình | Bỏ cạnh có hai đầu giống nhau không theo định nghĩa đề |
| Số cạnh/bậc bị nhân đôi sai | Trộn cạnh logic và bản ghi kề |
| Chu trình có cùng mã cạnh hai lần | Quay lại đúng cạnh cây rồi gọi đó là vòng |
| Đồ thị có hướng bỏ sót vòng hai đỉnh | Áp dụng bỏ cạnh cha của vô hướng |
| Low sai dù công thức đúng | Gộp low con trước lúc con hoàn tất |
| Đỉnh bị phát hiện nhiều lần | Đánh dấu muộn hoặc stack không giữ đúng trạng thái |
| Kết quả thiếu ở thành phần khác | Chỉ chạy một gốc hoặc dừng sớm sau khi thấy vòng |
| Mã cầu không khớp hai đầu | Mảng edges bị sort hoặc id không ổn định |
| Crash trên dây dài | Đệ quy sâu hoặc tham chiếu khung bị dùng sau thay đổi vector |

Một dấu vết ngắn nên có:

~~~text
đỉnh u
parent[u], parentEdge[u]
arc.to, arc.edgeId đang xét
màu của đầu đến
tin[u], low[u] trước và sau
sự kiện hoàn tất một con
~~~

In thêm “bỏ do cùng edgeId” giúp kiểm tra rằng chỉ một cạnh logic đi vào bị bỏ, không phải mọi bản ghi tới cùng nhãn cha.

Nếu tin,low đúng nhưng danh sách cầu sai, kiểm tra thời điểm so và id được đánh dấu. Nếu cầu đúng nhưng khớp sai, kiểm tra gốc, dấu bằng và chống đếm lặp đỉnh.

Nếu chu trình đúng nhưng cầu/khớp còn thiếu, xem có return ngay sau khi lưu vòng không. Một hàm chỉ tìm vòng có thể dừng sớm; một hàm phân tích kết hợp như chương trình cần tiếp tục.

Không chữa một lỗi mã cạnh bằng cách xóa cạnh song song khỏi dữ liệu nếu đề cho phép và kết quả tính theo cạnh gốc. Đó là thay bài toán thay vì sửa lời giải.

## 16. Bài tập tự luyện

Các nhãn và mã trong bài tập bắt đầu từ 1. Xét vô hướng và công nhận khuyên, cặp cạnh song song là chu trình.

### Bài 1. Cạnh logic và bản ghi

Cho:

~~~text
e1={1,2}
e2={1,2}
e3={2,2}
~~~

Viết adjacency theo cặp (to,id), tính m, tổng số bản ghi và bậc mỗi đỉnh.

### Bài 2. Low của cặp song song

DFS từ 1, tin[1]=0, phát hiện 2 qua e1. Hai cạnh e1,e2 cùng nối 1 với 2.

low[2] ban đầu bằng bao nhiêu? Bản ghi nào bị bỏ? Bản ghi nào hạ low? e1 có là cầu không?

### Bài 3. Khuyên không thay thế cầu

Đồ thị có các cạnh 1–2, 2–3 và khuyên tại 2. Liệt kê cầu, khớp và một chu trình.

### Bài 4. Cầu và khớp khác dấu

Đồ thị có hai cạnh 1–2 và hai cạnh 2–3. Với DFS gốc 1, low của nhánh 3 có thể bằng tin[2].

Có cầu nào không? Đỉnh 2 có là khớp không? Giải thích dấu bằng phản ánh xóa cạnh khác xóa đỉnh ra sao.

### Bài 5. Gốc và số con cây

Đồ thị chỉ có đỉnh 1,2, năm cạnh song song giữa chúng và hai khuyên tại 1.

Bậc 1 là bao nhiêu? DFS từ 1 có bao nhiêu con cây? Gốc có là khớp không?

### Bài 6. Chuyển sang có hướng

Có cạnh có hướng e1:1→2 và e2:2→1. Nếu DFS phát hiện 2 từ 1 rồi bỏ mọi cạnh tới đỉnh cha, có thể bỏ sót điều gì? Hai cạnh cùng hướng 1→2 thì sao?

### Bài 7. Xóa thử làm chuẩn

Một bộ kiểm tra cầu bỏ mọi cạnh có hai đầu {1,2} để kiểm tra e1, trong khi đồ thị có hai cạnh song song e1,e2 giữa 1,2.

Vì sao cách chuẩn này sai? Cần bỏ theo dữ liệu nào?

## 17. Phần tự đối chiếu

### Bài 1

~~~text
adj[1]=[(2,e1),(2,e2)]
adj[2]=[(1,e1),(1,e2),(2,e3),(2,e3)]
~~~

Có m=3, tổng 6 bản ghi. Bậc 1 bằng 2; bậc 2 bằng 4, trong đó khuyên đóng góp 2.

Hai bản ghi e3 không phải hai cạnh logic.

### Bài 2

~~~text
low[2] ban đầu=tin[2]=1
bỏ e1 về cha vì e1=parentEdge[2]
xét e2 về 1:
    low[2]=min(1,tin[1])=0
~~~

Điều kiện low[2]>tin[1] sai, nên e1 không là cầu. e2 cũng không là cầu.

### Bài 3

Hai cạnh 1–2 và 2–3 đều là cầu. Đỉnh 2 là khớp. Khuyên tại 2 là một chu trình một cạnh.

Khuyên không nối nhánh {3} với {1} khi xóa 2, và không thay thế bất kỳ cạnh đường nào khi xóa riêng cạnh đó.

### Bài 4

Không cầu vì mỗi cạnh có một bản song song làm đường thay thế. Đỉnh 2 là khớp vì xóa nó làm 1 và 3 tách nhau.

low[3]=tin[2] nghĩa nhánh 3 quay về được đúng 2, nên xóa một cạnh còn có cách khác về 2. Nhưng xóa 2 làm mất cả chỗ quay về; vì vậy dấu bằng vẫn là điều kiện khớp.

### Bài 5

Năm cạnh song song góp bậc 5, hai khuyên góp thêm 4:

~~~text
degree[1]=9
~~~

Gốc có đúng một con cây là đỉnh 2. Nó không là khớp. Xóa 1 để lại một đỉnh 2, số thành phần không tăng.

### Bài 6

e2 là cạnh có hướng khác e1 và đóng chu trình 1→2→1. Bỏ theo đỉnh cha sẽ bỏ mất chứng cứ này.

Hai cạnh cùng hướng 1→2 không có đường về, nên bản thân chúng không tạo chu trình có hướng.

Quy tắc bỏ bản ghi ngược chỉ đúng khi hai bản ghi cùng mô tả một cạnh vô hướng.

### Bài 7

Bộ kiểm tra đã xóa cả e1 và e2 thay vì xóa đúng e1. Nó có thể kết luận hai đỉnh bị tách rồi báo e1 là cầu, trong khi xóa e1 vẫn còn e2.

Phải bỏ mọi bản ghi có edgeId==e1, giữ bản ghi của e2 dù cùng hai đầu.

## 18. Những quyết định cần chốt trước khi cài đặt DFS

Hãy xác định:

1. Đồ thị có hướng hay vô hướng?
2. Cạnh song song và khuyên có được phép không?
3. Chu trình trong đề có cho độ dài 1 hoặc 2 không?
4. Mỗi cạnh logic tạo bao nhiêu bản ghi, và hai chiều liên kết bằng mã nào?
5. Cần đánh dấu đỉnh, cạnh hay cả hai?
6. Bỏ cạnh đi vào dựa trên id hay đang vô tình bỏ mọi cạnh tới cha?
7. Thao tác dùng low của con có nằm sau thời điểm con hoàn tất không?
8. Gốc đếm số con cây hay số bản ghi kề?
9. Nếu đơn giản hóa dữ liệu, có giữ đúng thuộc tính mà đề cần không?
10. Chứng cứ in ra có đủ mã để phân biệt dùng lại một cạnh với dùng cạnh song song khác không?

Mã cạnh là thông tin phân biệt quan hệ kề giống nhau về đầu mút nhưng khác về danh tính. Khi DFS bỏ đúng cạnh đi vào, giữ những cạnh còn lại và xử lý khuyên theo định nghĩa của bài, các phép phát hiện vòng và phân tích low-link mới phản ánh đúng đa đồ thị gốc. Những phản ví dụ một hoặc hai đỉnh là điểm bắt đầu hiệu quả để kiểm tra mẫu trước khi mở rộng tới dữ liệu lớn.
