# Làm quen với thành phần song liên thông và cây khối

Một đồ thị có thể không có cầu nhưng vẫn bị chia cắt khi mất một đỉnh. Ví dụ hai tam giác dùng chung đúng một đỉnh: mọi cạnh đều nằm trên chu trình, nhưng xóa đỉnh chung làm hai phía tách nhau.

Thành phần song liên thông theo đỉnh giúp chia đồ thị thành những khối không còn một đỉnh cắt nội bộ. Các khối có thể cùng chứa một đỉnh khớp, nên không thể xem chúng là một phân hoạch đỉnh thông thường. Cấu trúc ghi quan hệ giữa khối và đỉnh khớp gọi là cây khối–đỉnh khớp, hay block-cut tree. Nếu đồ thị không liên thông, ta nhận một rừng.

Bài học xây các khối bằng DFS, low-link và một ngăn xếp cạnh, rồi chuyển kết quả thành rừng khối–đỉnh khớp. Chương trình C++17 dùng DFS lặp, giữ mã cạnh và xử lý cả cầu, cạnh song song, đỉnh cô lập. Phần ứng dụng cho thấy cách biến câu hỏi mất một đỉnh có cắt đường nối hai nơi hay không thành câu hỏi đường đi trên cây.

## 1. Chốt nghĩa của “song liên thông”

Thuật ngữ có thể được dùng cho hai thuộc tính khác nhau. Cần xác định bài đang xét lỗi ở đỉnh hay lỗi ở cạnh.

### 1.1. Liên thông theo đỉnh

Một đỉnh khớp là đỉnh mà khi xóa nó cùng các cạnh gắn với nó, số thành phần liên thông tăng.

Với một đồ thị liên thông có ít nhất ba đỉnh, tính 2-liên thông theo đỉnh nói rằng xóa một đỉnh bất kỳ vẫn giữ phần còn lại liên thông. Một cách diễn đạt tương đương là giữa mọi cặp đỉnh khác nhau có hai đường không có đỉnh trong chung.

“Không có đỉnh trong chung” vẫn cho phép hai đường có cùng hai đầu mút. Nó khác với việc chỉ không chung cạnh.

Trong bài, thành phần song liên thông là theo đỉnh, không phải SCC của đồ thị có hướng.

### 1.2. Liên thông theo cạnh

Một cầu là cạnh mà khi xóa riêng cạnh ấy, số thành phần liên thông tăng.

Nếu bỏ tất cả cầu rồi lấy các vùng liên thông còn lại, ta có cấu trúc liên quan 2-liên thông theo cạnh. Các vùng ấy chia tập đỉnh thành những nhóm không giao nhau và có thể co thành rừng cầu.

Đó không phải phép tách theo đỉnh đang xây trong bài. Hai tam giác chung một đỉnh không có cầu nhưng vẫn có hai khối song liên thông theo đỉnh.

| Khía cạnh | Tách theo đỉnh | Tách theo cạnh |
|---|---|---|
| Đối tượng lỗi | Một đỉnh khớp | Một cầu |
| Các phần có thể chung đỉnh? | Có, tại đỉnh khớp | Các nhóm đỉnh sau bỏ cầu không chồng nhau |
| Kết nối giữa các phần | Đỉnh khớp dùng chung | Cầu nối hai nhóm |
| Cấu trúc cây thường dùng | Rừng khối–đỉnh khớp | Rừng cầu |

Không dùng tên “BCC” một mình để suy ra mọi quy ước của một tài liệu hoặc thư viện. Hãy xem nó trả tập đỉnh, tập cạnh hay thành phần sau khi xóa cầu.

### 1.3. Quy ước khối trong bài

Để bao phủ toàn bộ một đồ thị vô hướng, ta dùng khối là một đồ thị con liên thông tối đại không có đỉnh khớp bên trong chính nó, với các trường hợp biên:

- Một cầu cùng hai đầu là một khối hai đỉnh, một cạnh.
- Một đỉnh cô lập là một khối một đỉnh, không cạnh.
- Các vùng lớn hơn không thể mở rộng thêm mà vẫn giữ thuộc tính không có đỉnh cắt nội bộ.

“Cực đại theo bao hàm” không có nghĩa “khối có số đỉnh lớn nhất”. Mỗi khối không thể được gộp thêm một phần kề nó mà giữ cùng tính chất; có thể có nhiều khối kích thước khác nhau.

Một cạnh cầu chỉ có một đường nối trực tiếp hai đầu nên không thỏa cách định nghĩa nghiêm ngặt 2-liên thông có ít nhất ba đỉnh. Nó được nhận làm khối suy biến theo quy ước phân rã này.

[NetworkX: biconnected_components](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.components.biconnected_components.html) cũng nêu quy ước chấp nhận khối hai đỉnh và khả năng một đỉnh nằm trong nhiều khối. Bài này bổ sung khối cho đỉnh cô lập để mọi đỉnh có một biểu diễn trong rừng kết quả; không giả định mọi thư viện tự trả trường hợp ấy.

## 2. Phạm vi đầu vào và thông tin cần giữ

Phần cài đặt xét:

~~~text
đồ thị vô hướng
có thể không liên thông
có thể có cạnh song song
không có khuyên u-u
mỗi cạnh có một mã riêng
~~~

Cạnh song song được giữ nguyên, không gộp thành một boolean. Hai cạnh cùng hai đầu vẫn có mã khác và sẽ được đặt vào cùng một khối thích hợp.

Khuyên không làm đổi liên thông giữa các đỉnh còn lại sau khi xóa một đỉnh, nhưng cách gán nó vào khối có các quy ước khác nhau. Để tránh một định nghĩa ngầm, chương trình yêu cầu u≠v. Phần cuối giải thích cách xử lý nếu bài gốc có khuyên và mục tiêu chỉ là tính liên thông theo đỉnh.

### 2.1. Hai danh sách khác nhau

Dùng:

~~~cpp
struct Edge {
    int u;
    int v;
};

struct Arc {
    int to;
    int edgeId;
};
~~~

Với cạnh thứ id là {u,v}:

~~~text
edges[id]=(u,v)
adj[u] thêm (v,id)
adj[v] thêm (u,id)
~~~

Hai bản ghi kề dùng chung một id vì chúng mô tả một cạnh vô hướng.

Khi DFS vào v bằng cạnh id, bỏ đúng cạnh có id ấy ở phía v. Không bỏ mọi cạnh có đầu kia bằng cha của v, vì cạnh song song khác còn là một đường quay về thật.

### 2.2. Khối chia cạnh, không chia đỉnh rời nhau

Trong mô hình không khuyên này:

- Mỗi cạnh thuộc đúng một khối.
- Hai khối khác nhau chung tối đa một đỉnh.
- Một đỉnh không phải khớp thuộc đúng một khối, tính cả khối đỉnh cô lập.
- Một đỉnh khớp thuộc nhiều khối.
- Đỉnh xuất hiện trong nhiều khối chính là đỉnh khớp.

Vì vậy, một mảng blockOfVertex duy nhất không đủ để giữ toàn bộ quan hệ nếu đỉnh là khớp. Có thể lưu các thành viên của mỗi khối hoặc danh sách các khối chứa từng đỉnh.

Một mảng blockOfEdge lại có ý nghĩa tự nhiên vì mỗi cạnh chỉ thuộc một khối.

### 2.3. Không dùng DSU gộp mọi đỉnh trong cùng khối

Hai khối chung một đỉnh khớp. Nếu gọi unite cho mọi cặp thành viên của từng khối, đỉnh chung sẽ nối hai nhóm và DSU gộp chúng thành một tập lớn.

DSU biểu diễn một phân hoạch không chồng đỉnh, còn các khối theo đỉnh có giao tại các đỉnh khớp. Vì vậy, gộp như trên làm mất chính cấu trúc muốn giữ.

Rừng khối–đỉnh khớp tạo các nút mới cho khối và giữ riêng những đỉnh dùng chung để giải quyết vấn đề này.

## 3. Ví dụ: hai chu trình, một cầu và đỉnh cô lập

Đồ thị có 9 đỉnh, các cạnh theo thứ tự:

~~~text
1-2
2-3
3-1

3-4
4-5
5-3

5-6

6-7
7-8
8-6
~~~

Đỉnh 9 cô lập.

Các khối, đặt tên theo ý nghĩa để giải thích:

~~~text
B1: đỉnh {1,2,3}, ba cạnh tam giác đầu
B2: đỉnh {3,4,5}, ba cạnh tam giác thứ hai
B3: đỉnh {5,6}, cạnh cầu 5-6
B4: đỉnh {6,7,8}, ba cạnh tam giác cuối
B5: đỉnh {9}, không có cạnh
~~~

Các đỉnh khớp:

~~~text
3, 5, 6
~~~

Một số nhận xét:

- B1 và B2 chung đỉnh 3.
- B2 và B3 chung đỉnh 5.
- B3 và B4 chung đỉnh 6.
- Không cạnh nào thuộc hai khối.
- Đỉnh 3 nằm trên chu trình nhưng vẫn là khớp của toàn đồ thị.
- Đỉnh 4 không là khớp; nó chỉ thuộc B2.
- Đỉnh 9 có biểu diễn riêng dù không có cạnh.

B3 không phải một vùng có chu trình. Nó là khối cầu theo quy ước đã nêu. Không được bỏ nó khi dựng cấu trúc kết nối các vùng lớn.

Những tên B1..B5 ở ví dụ là tên phục vụ diễn giải. Thứ tự phát hiện bằng DFS thường khác, và mã khối không phải một thuộc tính cố định của đồ thị.

## 4. Nhắc lại tin và low theo đúng vai trò

Khi phát hiện u:

~~~text
tin[u]=low[u]=timer++
~~~

tin[u] là thứ tự vào DFS, mỗi đỉnh có một giá trị riêng.

low[u] là thời điểm vào nhỏ nhất có thể nối tới từ u hoặc hậu duệ của u bằng các cạnh cây đi xuống rồi tối đa một cạnh không thuộc cây quay về phía tổ tiên.

Cách cập nhật:

~~~text
cạnh cây u->v:
    xử lý xong v
    low[u]=min(low[u],low[v])

cạnh khác cạnh cha từ u về tổ tiên v:
    low[u]=min(low[u],tin[v])
~~~

Không lấy low của con khi nhánh con chưa xong. Trong DFS lặp, cần giữ thời điểm rời khung để gộp đúng.

### 4.1. Điều kiện biên của một khối

Sau khi xử lý xong con v của u:

~~~text
low[v] >= tin[u]
~~~

nghĩa phần nhánh đang xét không có cạnh quay lên tổ tiên thực sự của u. Nó chỉ có thể nối với phần phía trên qua u.

Đó là thời điểm tách một khối có chứa cạnh cây u–v và chứa u làm điểm biên.

Nếu low[v]<tin[u], nhánh v còn có liên hệ lên phía trên u, nên chưa đóng phần cạnh đang giữ thành một khối riêng ở u.

### 4.2. Dấu bằng khác bài cầu

Cầu dùng:

~~~text
low[v] > tin[u]
~~~

Tách khối theo đỉnh dùng:

~~~text
low[v] >= tin[u]
~~~

Khi bằng nhau, nhánh có thể quay về đúng u, tạo một chu trình chứa u. Nó tránh được việc một cạnh riêng là cầu, nhưng khi xóa u thì không còn chỗ nối về phần trên.

Vì vậy, dấu bằng vẫn phải đóng khối và có thể làm u là đỉnh khớp nếu u không phải gốc.

Điều kiện đỉnh khớp và ngoại lệ của gốc được trình bày trong [cp-algorithms: Finding articulation points](https://cp-algorithms.com/graph/cutpoints.html). Trên cùng nền low-link, bài này thêm ngăn xếp cạnh để lấy cả thành viên từng khối.

### 4.3. Gốc có quy tắc khớp riêng

Gốc DFS là đỉnh khớp khi có ít nhất hai con cây. Không đếm số cạnh kề hoặc số hàng xóm đã gặp.

Gốc có một con vẫn có thể tạo một khối lớn. Điều kiện low[child]≥tin[root] dùng để xuất khối vẫn áp dụng cho con ấy, dù gốc không là khớp.

Không đặt việc tách khối bên trong một nhánh chỉ chạy khi u là khớp không gốc. Nếu làm vậy, một đồ thị chỉ có một chu trình sẽ không xuất được khối chứa toàn chu trình.

## 5. Ngăn xếp cạnh giữ các khối chưa hoàn tất

Gọi edgeStack là một stack mã cạnh. Nó khác với stack lời gọi DFS:

~~~text
frames:
    các lời gọi DFS đang hoạt động

edgeStack:
    các cạnh đã gặp nhưng chưa được gán vào khối hoàn tất
~~~

Hai stack có mục đích và thời điểm pop khác nhau.

### 5.1. Đẩy cạnh nào?

Khi gặp một cạnh cây u→v tới đỉnh chưa thăm:

~~~text
push edgeId vào edgeStack
rồi đi sâu vào v
~~~

Khi gặp một cạnh không phải cạnh cha nối u về tổ tiên v:

~~~text
nếu tin[v] < tin[u]:
    push edgeId
    low[u]=min(low[u],tin[v])
~~~

Điều kiện tin[v]<tin[u] chỉ lấy lần nhìn từ hậu duệ về tổ tiên. Ở lần nhìn ngược từ tổ tiên xuống hậu duệ, không push lại.

Bản ghi ngược của cạnh cây được bỏ theo parentEdge. Vì vậy, mỗi cạnh logic không có khuyên được push đúng một lần:

- Cạnh cây: lúc phát hiện đỉnh con.
- Cạnh ngoài cây: lúc nhìn ngược lên tổ tiên.

### 5.2. Pop lúc hoàn tất một nhánh biên

Khi v hoàn tất và low[v]≥tin[u]:

~~~text
tạo một khối mới
pop cạnh từ đỉnh edgeStack
gán chúng cho khối mới
dừng sau khi đã pop cạnh cây u-v
~~~

Phải lấy cả cạnh cây biên, không dừng trước nó.

Các khối nằm sâu hơn có thể đã được pop từ trước. Những cạnh còn lại trên đoạn đỉnh stack này là phần đang nối với u qua nhánh v nhưng không thể tiếp tục lên trên u mà tránh u.

LIFO giữ các cạnh của phần đang mở liền nhau để có thể lấy bằng một lần pop liên tục.

### 5.3. Không pop toàn bộ cây con một cách mù quáng

Một cây con DFS của v có thể chứa nhiều khối nhỏ đã được tách. Khi v trở về u, không gom lại toàn bộ mọi cạnh lịch sử trong cây con ấy.

Chỉ pop phần cạnh vẫn còn trên edgeStack tới cạnh biên u–v. Các cạnh của khối hoàn tất đã rời stack nên không bị gán lại.

Đây là lý do một ngăn xếp các cạnh chưa hoàn tất cần thiết hơn việc chỉ lấy tập hậu duệ của v.

### 5.4. Ví dụ một tam giác

Cạnh:

~~~text
1-2, 2-3, 3-1
~~~

DFS theo 1→2→3:

~~~text
push 1-2
push 2-3
push 3-1 vì quay về tổ tiên 1
~~~

low[3]=tin[1], rồi low[2]=tin[1]. Khi 3 về 2, low[3]<tin[2] nên chưa tách ở 2.

Khi 2 về 1, low[2]=tin[1], thỏa dấu ≥. Pop tới cạnh 1–2 lấy cả ba cạnh thành một khối.

Nếu dùng dấu > để đóng khối, trường hợp bằng nhau này bị bỏ lỡ.

### 5.5. Ví dụ một cầu

Chỉ có cạnh 1–2. Đẩy cạnh cây, low[2]=tin[2]>tin[1]. Khi 2 hoàn tất, pop tới 1–2 lấy đúng một cạnh.

Khối có hai đỉnh, một cạnh là kết quả đúng theo quy ước, không phải lỗi vì “chưa đủ một chu trình”.

### 5.6. Cạnh song song

Có e1,e2 cùng nối 1,2. DFS đi qua e1:

~~~text
push e1 làm cạnh cây
ở 2, bỏ đúng e1 về cha
push e2 như cạnh quay về 1
low[2]=tin[1]
~~~

Khi 2 hoàn tất, dấu ≥ đóng khối và pop cả e2,e1. Hai cạnh thuộc cùng một khối hai đỉnh, không bị tách thành hai cầu.

Nếu bỏ mọi bản ghi tới đỉnh cha, e2 không được push và low sai. Một mã cạnh đơn giản ngăn cả lỗi cầu lẫn lỗi gán khối.

### 5.7. Lấy danh sách đỉnh không trùng

Khi pop một cạnh {a,b}, thêm a,b vào danh sách đỉnh của khối nếu chưa có trong khối ấy.

Có thể dùng một mảng stamp dài n:

~~~text
stamp[v]=mã khối gần nhất mà v đã được thêm
~~~

Khi dựng khối id, chỉ thêm v nếu stamp[v]≠id, rồi gán stamp[v]=id.

Cách này O(1) cho mỗi đầu cạnh. Không cần sort và unique danh sách đỉnh ở mỗi khối nếu muốn giữ cận O(n+m) cho toàn bước phân rã.

Một đỉnh có thể xuất hiện lại ở khối khác; stamp không phải visited toàn cục để cấm điều ấy. Đỉnh khớp cần được giữ ở mọi khối chứa nó.

## 6. Từ các khối tới rừng khối–đỉnh khớp

Dựng hai loại nút mới:

~~~text
nút C(u): một đỉnh khớp u của đồ thị gốc
nút B(i): một khối i
~~~

Thêm cạnh vô hướng C(u)–B(i) khi u thuộc khối i.

Không thêm cạnh giữa hai nút khối chỉ vì chúng kề qua một đỉnh chung. Giữ nút C để thể hiện đúng đối tượng có thể gây cắt.

Không tạo nút C cho mọi đỉnh thường trong biến thể chuẩn này. Các đỉnh thường được ghi là thành viên của nút khối.

### 6.1. Ví dụ rừng thu được

Với đồ thị ở mục 3:

~~~text
B1 -- C(3) -- B2 -- C(5) -- B3 -- C(6) -- B4

B5
~~~

Dãy trên là một cây cho thành phần chứa 1..8; B5 là cây một nút cho đỉnh cô lập 9.

Mọi cạnh rừng nối khác loại nút, nên nó là một cấu trúc hai phía. Các nút B1..B5 không trùng mã với các đỉnh gốc dù có thể dùng chung kiểu int để lưu.

Khái niệm khối gắn nhau qua đỉnh khớp và cấu trúc block-cut tree được trình bày trong [Biconnected component — Block-cut tree](https://en.wikipedia.org/wiki/Biconnected_component#Block-cut_tree). Với đồ thị không liên thông, cần dùng rừng và kiểm tra thành phần trước các truy vấn đường đi.

### 6.2. Vì sao cấu trúc không có chu trình?

Các khối trong cùng một thành phần nối được qua các đỉnh khớp. Nếu quan hệ khối–đỉnh khớp có một vòng, hai nhánh quanh vòng sẽ cung cấp các cách nối thay thế tránh một điểm chia.

Khi ấy các khối trên vòng có thể nối thành một đồ thị con không bị tách bởi các đỉnh giao như đã giả sử, trái với tính cực đại của phân rã thành khối.

Vì vậy, một thành phần liên thông gốc tạo một cây. Nhiều thành phần tạo một rừng, không có cạnh nối xuyên thành phần.

Tính chất cây là điều cho phép dùng đường đi duy nhất, LCA hoặc quy hoạch động cây về sau. Không tự tạo một đồ thị giao khối đầy đủ rồi mặc định mọi chu trình đã được loại.

### 6.3. Ánh xạ một đỉnh gốc sang rừng

Đặt location[u]:

~~~text
nếu u là khớp:
    location[u]=nút C(u)

nếu u không là khớp:
    location[u]=nút B duy nhất chứa u
~~~

Đỉnh cô lập được đưa vào khối một đỉnh nên cũng có location hợp lệ.

Nhiều đỉnh thường có thể cùng location vì nằm trong một khối. Do đó, location không phải phép ánh xạ một-một và không giữ danh tính từng đỉnh bên trong khối.

Một đỉnh khớp không được tùy ý gán vào một trong các khối chứa nó: làm vậy sẽ làm mất vai trò điểm nối của nó giữa các khối khác.

### 6.4. Các kiểu cây khối khác có thể gặp

Có cài đặt tạo một nút cho mọi đỉnh gốc và một nút cho mỗi khối, nối mọi quan hệ thành viên. Khi ấy các đỉnh thường là lá, không được gộp location vào khối.

Đó là một biểu diễn mở rộng hữu ích, nhưng số nút và quy tắc tính trọng số khác biến thể chỉ giữ nút khớp + nút khối.

Một đồ thị chỉ nối các nút khối nếu chúng giao nhau cũng khác. Khi nhiều khối cùng gặp một đỉnh khớp, nối từng cặp khối tạo một clique và có thể có chu trình. Không gọi nó là cây chỉ vì các khối ban đầu đến từ một đồ thị liên thông.

Luôn viết rõ mỗi nút mới đại diện gì trước khi áp công thức đường đi hoặc tổng trên cây.


## 7. Chương trình C++17: phân rã khối và dựng rừng

Chương trình đọc đồ thị vô hướng không khuyên, có thể có cạnh song song. Nó xuất:

1. Số thành phần liên thông và các đỉnh khớp.
2. Các khối theo tập mã cạnh và danh sách đỉnh.
3. Các nút, cạnh của rừng khối–đỉnh khớp.
4. location của từng đỉnh gốc.

Đầu vào:

~~~text
n m
m dòng u v
~~~

Giả thiết:

- 1 ≤ n ≤ 200 000; 0 ≤ m ≤ 400 000.
- Các đỉnh đầu vào từ 1 đến n.
- 1 ≤ u,v ≤ n và u≠v.
- Mã cạnh là thứ tự nhập từ 1 đến m.
- Không có cập nhật trong lúc phân rã.

Mã khối được cấp theo thứ tự DFS đóng khối, không theo kích thước hoặc nhãn nhỏ nhất. Danh sách cạnh và đỉnh bên trong khối không được sắp; đây là các tập được xuất theo thứ tự xử lý để giữ cận tuyến tính.

Nút rừng cũng được đánh số riêng từ 1:

- Các nút CUT đứng trước, theo nhãn đỉnh khớp tăng.
- Sau đó là các nút BLOCK theo mã khối.
- BC_NODE cho biết ý nghĩa từng mã.
- LOCATION trả mã nút rừng, không phải mã khối hoặc nhãn đỉnh gốc.

~~~cpp
#include <algorithm>
#include <cassert>
#include <iostream>
#include <string>
#include <utility>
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

struct Block {
    vector<int> vertices;
    vector<int> edgeIds;
};

struct Decomposition {
    int componentCount = 0;
    vector<int> component;
    vector<int> tin;
    vector<int> low;
    vector<unsigned char> isCut;
    vector<int> blockOfEdge;
    vector<Block> blocks;
};

Decomposition findBlocks(
    const vector<vector<Arc>>& adjacency,
    const vector<Edge>& edges
) {
    int n = static_cast<int>(adjacency.size());
    int m = static_cast<int>(edges.size());

    Decomposition result;
    result.component.assign(n, -1);
    result.tin.assign(n, -1);
    result.low.assign(n, -1);
    result.isCut.assign(n, 0);
    result.blockOfEdge.assign(m, -1);

    vector<int> parent(n, -1);
    vector<int> parentEdge(n, -1);
    vector<int> treeChildren(n, 0);
    vector<int> stamp(n, -1);

    vector<Frame> frames;
    frames.reserve(n);

    vector<int> edgeStack;
    edgeStack.reserve(m);

    int timer = 0;

    auto emitBlock = [&](int stoppingEdge) {
        int blockId = static_cast<int>(result.blocks.size());
        result.blocks.emplace_back();
        Block& block = result.blocks.back();

        auto addVertex = [&](int v) {
            if (stamp[v] != blockId) {
                stamp[v] = blockId;
                block.vertices.push_back(v);
            }
        };

        while (true) {
            assert(!edgeStack.empty());
            int edgeId = edgeStack.back();
            edgeStack.pop_back();

            assert(result.blockOfEdge[edgeId] == -1);
            result.blockOfEdge[edgeId] = blockId;
            block.edgeIds.push_back(edgeId);

            addVertex(edges[edgeId].u);
            addVertex(edges[edgeId].v);

            if (edgeId == stoppingEdge) {
                break;
            }
        }
    };

    for (int root = 0; root < n; ++root) {
        if (result.tin[root] != -1) {
            continue;
        }

        assert(frames.empty());
        assert(edgeStack.empty());

        int componentId = result.componentCount++;
        result.component[root] = componentId;
        result.tin[root] = result.low[root] = timer++;

        if (adjacency[root].empty()) {
            // Quy uoc bo sung: dinh co lap tao khoi mot dinh.
            Block singleton;
            singleton.vertices.push_back(root);
            result.blocks.push_back(move(singleton));
            continue;
        }

        frames.push_back({root, 0});

        while (!frames.empty()) {
            Frame& frame = frames.back();
            int u = frame.vertex;

            if (frame.nextIndex
                == static_cast<int>(adjacency[u].size())) {
                frames.pop_back();
                int p = parent[u];

                if (p == -1) {
                    result.isCut[u] = treeChildren[u] > 1;
                } else {
                    result.low[p] =
                        min(result.low[p], result.low[u]);

                    if (result.low[u] >= result.tin[p]) {
                        if (parent[p] != -1) {
                            result.isCut[p] = 1;
                        }

                        emitBlock(parentEdge[u]);
                    }
                }

                continue;
            }

            Arc arc = adjacency[u][frame.nextIndex++];
            if (arc.edgeId == parentEdge[u]) {
                continue;
            }

            int v = arc.to;

            if (result.tin[v] == -1) {
                ++treeChildren[u];
                parent[v] = u;
                parentEdge[v] = arc.edgeId;
                result.component[v] = componentId;
                result.tin[v] = result.low[v] = timer++;

                edgeStack.push_back(arc.edgeId);
                frames.push_back({v, 0});
            } else if (result.tin[v] < result.tin[u]) {
                // Chi push lan nhin tu hau due ve to tien.
                edgeStack.push_back(arc.edgeId);
                result.low[u] =
                    min(result.low[u], result.tin[v]);
            }
        }

        assert(edgeStack.empty());
    }

    assert(timer == n);
    for (int edgeId = 0; edgeId < m; ++edgeId) {
        assert(result.blockOfEdge[edgeId] != -1);
    }

    return result;
}

struct BlockCutForest {
    int cutNodeCount = 0;
    vector<int> cutNode;
    vector<int> location;
    vector<vector<int>> adjacency;
};

BlockCutForest buildBlockCutForest(
    const Decomposition& decomposition
) {
    int n = static_cast<int>(decomposition.isCut.size());
    int blockCount = static_cast<int>(decomposition.blocks.size());

    BlockCutForest forest;
    forest.cutNode.assign(n, -1);
    forest.location.assign(n, -1);

    for (int u = 0; u < n; ++u) {
        if (decomposition.isCut[u]) {
            forest.cutNode[u] = forest.cutNodeCount++;
            forest.location[u] = forest.cutNode[u];
        }
    }

    int totalNodes = forest.cutNodeCount + blockCount;
    forest.adjacency.resize(totalNodes);

    for (int blockId = 0; blockId < blockCount; ++blockId) {
        int blockNode = forest.cutNodeCount + blockId;
        const Block& block = decomposition.blocks[blockId];

        for (int u : block.vertices) {
            if (decomposition.isCut[u]) {
                int cutNode = forest.cutNode[u];
                forest.adjacency[cutNode].push_back(blockNode);
                forest.adjacency[blockNode].push_back(cutNode);
            } else {
                assert(forest.location[u] == -1);
                forest.location[u] = blockNode;
            }
        }
    }

    for (int u = 0; u < n; ++u) {
        assert(forest.location[u] != -1);
    }

    return forest;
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
        assert(u != v);

        edges.push_back({u, v});
        adjacency[u].push_back({v, edgeId});
        adjacency[v].push_back({u, edgeId});
    }

    Decomposition decomposition = findBlocks(adjacency, edges);
    BlockCutForest forest = buildBlockCutForest(decomposition);

    vector<int> cutVertices;
    for (int u = 0; u < n; ++u) {
        if (decomposition.isCut[u]) {
            cutVertices.push_back(u);
        }
    }

    cout << "COMPONENTS " << decomposition.componentCount << '\n';
    printOneBased("ARTICULATION_VERTICES", cutVertices);

    int blockCount = static_cast<int>(decomposition.blocks.size());
    cout << "BLOCK_COUNT " << blockCount << '\n';

    for (int blockId = 0; blockId < blockCount; ++blockId) {
        const Block& block = decomposition.blocks[blockId];
        string prefix = "BLOCK " + to_string(blockId + 1);

        printOneBased(prefix + " VERTICES", block.vertices);
        printOneBased(prefix + " EDGE_IDS", block.edgeIds);
    }

    int totalNodes = static_cast<int>(forest.adjacency.size());
    cout << "BC_NODE_COUNT " << totalNodes << '\n';

    for (int u : cutVertices) {
        cout << "BC_NODE " << forest.cutNode[u] + 1
             << " CUT " << u + 1 << '\n';
    }

    for (int blockId = 0; blockId < blockCount; ++blockId) {
        cout << "BC_NODE " << forest.cutNodeCount + blockId + 1
             << " BLOCK " << blockId + 1 << '\n';
    }

    int forestEdgeCount = 0;
    for (int u = 0; u < totalNodes; ++u) {
        for (int v : forest.adjacency[u]) {
            if (u < v) {
                ++forestEdgeCount;
            }
        }
    }

    assert(forestEdgeCount
           == totalNodes - decomposition.componentCount);

    cout << "BC_EDGE_COUNT " << forestEdgeCount << '\n';

    for (int u = 0; u < totalNodes; ++u) {
        for (int v : forest.adjacency[u]) {
            if (u < v) {
                cout << "BC_EDGE " << u + 1 << ' ' << v + 1 << '\n';
            }
        }
    }

    printOneBased("LOCATION", forest.location);
    return 0;
}
~~~

### 7.1. Ví dụ một dây và một đỉnh cô lập

Đầu vào:

~~~text
4 2
1 2
2 3
~~~

Đầu ra theo thứ tự xử lý của code:

~~~text
COMPONENTS 2
ARTICULATION_VERTICES 2
BLOCK_COUNT 3
BLOCK 1 VERTICES 2 3
BLOCK 1 EDGE_IDS 2
BLOCK 2 VERTICES 1 2
BLOCK 2 EDGE_IDS 1
BLOCK 3 VERTICES 4
BLOCK 3 EDGE_IDS
BC_NODE_COUNT 4
BC_NODE 1 CUT 2
BC_NODE 2 BLOCK 1
BC_NODE 3 BLOCK 2
BC_NODE 4 BLOCK 3
BC_EDGE_COUNT 2
BC_EDGE 1 2
BC_EDGE 1 3
LOCATION 3 1 2 4
~~~

Khối chứa cạnh 2–3 được hoàn tất trước khối chứa 1–2. Đỉnh 2 thuộc cả hai khối, nên được biểu diễn bằng nút CUT 1.

location[1]=3 nghĩa đỉnh gốc 1 nằm trong nút rừng 3, nút ấy đại diện BLOCK 2. Mã nút rừng 3 không có nghĩa “đỉnh gốc 3”.

Đỉnh 4 cô lập tạo BLOCK 3 và một cây rừng chỉ có nút 4.

### 7.2. Ví dụ hai tam giác chung đỉnh

Đầu vào:

~~~text
5 6
1 2
2 3
3 1
3 4
4 5
5 3
~~~

Kết quả theo tập:

~~~text
hai khối {1,2,3} và {3,4,5}
đỉnh khớp {3}
rừng là BLOCK -- CUT(3) -- BLOCK
~~~

Không có cầu, nhưng vẫn cần nút CUT(3). Tách theo cạnh bằng cách bỏ cầu sẽ không cho hai khối theo đỉnh này.

Mã khối và thứ tự các đỉnh trong từng dòng có thể khác giữa các cài đặt DFS mà vẫn đúng. Khi chấm hoặc đối chiếu, chuẩn hóa theo tập nếu yêu cầu không quy định thứ tự.

### 7.3. Cạnh song song được giữ theo mã

Nếu n=2 và có ba cạnh 1–2:

~~~text
có một khối
khối chứa đủ ba mã cạnh
không có đỉnh khớp
rừng chỉ có một nút BLOCK
~~~

Cạnh cây được push một lần; hai cạnh còn lại được push ở phía đỉnh con khi quay về cha. Khi low của con bằng tin của gốc, cả ba được pop cùng một khối.

Không dùng một set đỉnh kề làm biểu diễn rồi vẫn hứa các dòng EDGE_IDS giữ đủ mọi cạnh gốc.

### 7.4. Phạm vi không khuyên được kiểm tra lúc đọc

assert(u!=v) mô tả hợp đồng. Nó không phải một bước phân rã khuyên.

Nếu biên dịch tắt assert, code vẫn dựa trên giả thiết đầu vào không có khuyên. Không chạy nó trên dữ liệu khác rồi suy rằng mọi cạnh đã được gán khối đúng.

Định nghĩa khối cho khuyên và cách muốn xuất mã cạnh ấy phải được quyết định riêng. Bài này không âm thầm nhận một quy ước có thể làm sai quan hệ “thuộc nhiều khối thì là khớp”.

## 8. Vì sao phân rã bằng stack cạnh đúng?

### 8.1. Mỗi cạnh vào stack đúng một lần

Mỗi cạnh cây được push lúc phát hiện một đỉnh chưa thăm.

Một cạnh ngoài cây được nhìn hai lần từ hai đầu. Chỉ phía có tin lớn hơn push, tức phía hậu duệ quay về tổ tiên. Bản ghi về cha qua đúng parentEdge đã bị loại.

Trong DFS vô hướng đúng, không có cạnh chéo giữa hai nhánh tách rời: nhánh đi trước phải phát hiện đầu bên kia qua cạnh nối trước khi hoàn tất. Vì vậy, điều kiện tin[v]<tin[u] không bỏ một kiểu cạnh ngoài cây cần thiết.

Cạnh song song về cha có id khác, nên nó thuộc nhánh cạnh ngoài cây, không bị bỏ cùng cạnh phát hiện.

### 8.2. Những cạnh đã đóng khối không quay lại

Khi một nhánh sâu thỏa điều kiện đóng, các cạnh của khối ấy rời edgeStack và được gán blockOfEdge.

Các lần trở về phía trên chỉ nhìn những cạnh chưa thuộc khối hoàn tất. Do đó, một cạnh không bị gán hai khối.

Assertion blockOfEdge[id]==−1 trước khi gán hỗ trợ kiểm tra bất biến, không thay cho cách push đúng một lần.

### 8.3. Điều kiện low chia đúng tại một đỉnh

Nếu low[v]<tin[u], còn cạnh nối nhánh đang mở tới một tổ tiên thực sự của u. Phần ấy chưa tách khỏi vùng phía trên chỉ tại u, nên cần tiếp tục giữ cạnh trên stack.

Nếu low[v]≥tin[u], không có cạnh như vậy. Những cạnh đang mở của nhánh v gắn với phần ngoài qua u, và có thể kết thúc thành một khối ở đây.

Các khối nhỏ có điểm cắt sâu hơn đã được lấy ra trước. Phần còn lại tới cạnh u–v không chứa một chỗ chia nội bộ chưa xử lý; nếu có, điều kiện ở chỗ ấy đã đóng một khối khi quay lui.

Đó là lý do lấy tới một cạnh biên cụ thể, không lấy mọi cạnh của cây con lịch sử và cũng không pop ngẫu nhiên theo số đỉnh.

### 8.4. Gốc và đỉnh cô lập hoàn tất đủ cạnh

Với gốc của một thành phần có cạnh, mọi con có low không nhỏ hơn tin của gốc. Mỗi nhánh con cuối cùng đóng các cạnh còn mở tới cạnh cây từ gốc.

Do đó, edgeStack phải rỗng khi rời thành phần. Nếu còn cạnh, thường là điều kiện dấu bằng hoặc mốc dừng pop sai.

Một đỉnh cô lập không có cạnh để kích hoạt thao tác pop, nên cần tạo singleton riêng. Việc này bảo đảm mọi đỉnh xuất hiện trong ít nhất một khối.

### 8.5. Quan hệ giữa khớp và số khối

Với một đỉnh không phải gốc, mỗi nhánh con có low≥tin tạo phần tách khỏi phía cha qua đỉnh ấy. Nó là khớp và xuất hiện ở các khối phía nhánh lẫn phía còn lại.

Gốc có nhiều con tạo nhiều khối gặp nhau ở gốc. Gốc có đúng một con chỉ nằm trong khối nối với nhánh đó, dù bên dưới có thể có các khớp khác.

Các đỉnh không phải khớp không chia các vùng thành nhiều khối, nên chỉ có một vị trí khối. Điều này cho phép xây location như code.

Tính chất dựa trên quy ước không khuyên và khối singleton rõ ràng. Không dùng nó ngoài phạm vi mà không kiểm tra cách xử lý các cạnh đặc biệt.

## 9. Chi phí của phân rã và rừng kết quả

### 9.1. Thời gian DFS

Mỗi đỉnh được phát hiện một lần và mỗi bản ghi kề được xét một lần. Có 2m bản ghi.

Mỗi cạnh được push và pop một lần. Khi pop, hai đầu được thử thêm vào khối bằng stamp trong O(1).

Tổng:

~~~text
tìm khớp và khối: O(n+m)
~~~

Không có một lần sort bắt buộc trong thuật toán. Nếu muốn in từng khối theo thứ tự tăng, phải cộng thêm chi phí sắp các danh sách.

### 9.2. Tổng độ dài danh sách thành viên

Tổng số mã cạnh trong mọi khối đúng bằng m.

Mỗi cạnh khi pop đóng góp tối đa hai lần thử thêm đỉnh. Với stamp, số đỉnh được lưu trong các khối có cạnh không vượt 2m theo cận thô. Thêm mỗi đỉnh cô lập một lần cho cận O(n+m).

Đỉnh khớp có thể được lưu nhiều lần ở các khối khác nhau, nhưng tổng vẫn tuyến tính theo n+m. Không phải n đỉnh nhân số khối trong trường hợp tổng quát của thuật toán này.

### 9.3. Số nút và cạnh rừng

Gọi:

~~~text
A = số đỉnh khớp
B = số khối
C = số thành phần liên thông gốc
T = A+B = số nút rừng
~~~

Mỗi khối có cạnh chứa ít nhất một cạnh riêng, nên B không vượt m cộng số đỉnh cô lập. Vì vậy, T=O(n+m).

Rừng có đúng C cây theo quy ước singleton, nên:

~~~text
số cạnh rừng = T-C
~~~

Code kiểm tra đẳng thức đếm này. Đẳng thức một mình chưa chứng minh một cấu trúc tùy ý là rừng; tính không chu trình và ánh xạ đúng đã có từ phân rã khối. Nó là một kiểm tra bổ sung hữu ích.

Xây rừng bằng duyệt các thành viên của từng khối tốn O(n+m). Stamp trong bước trước tránh tạo cùng một cạnh CUT–BLOCK nhiều lần do nhiều cạnh gốc chung đầu.

### 9.4. Bộ nhớ và độ sâu

Toàn bộ dữ liệu gồm:

- Mảng edges với m cạnh logic.
- Adjacency có 2m bản ghi.
- Các mảng tin,low,parent,parentEdge,component,stamp và số con cây.
- frames có tối đa n khung.
- edgeStack có tối đa m mã.
- Tập các khối cùng danh sách đỉnh và cạnh.
- Rừng mới và location.

Tổng bộ nhớ O(n+m), nhưng hệ số cao hơn một DFS chỉ đánh dấu. Mỗi khối còn có hai đối tượng vector và các vùng cấp phát. Một cây dài có nhiều khối hai đỉnh nên chi phí quản lý container đáng kể.

Không ước lượng chỉ bằng m mã cạnh trên edgeStack. Cần tính cả dữ liệu đồ thị ban đầu và đồ thị mới cùng tồn tại.

DFS lặp tránh độ sâu gọi hàm n trên dây dài, nhưng vẫn cần O(n) khung động. Nó không biến bộ nhớ nhánh thành hằng số.

### 9.5. Kiểu số

Theo ràng buộc, timer≤n, số con≤n−1, mã cạnh<m và B≤m+n. Các số đếm, mã khối và mã nút rừng dùng int đủ.

Khi bổ sung tổng trọng số hoặc số cặp đỉnh, các giá trị có thể cần long long. Đừng dùng một kiểu số chỉ vì mã nút đang dùng kiểu ấy.

Độ dài đầu ra cũng tuyến tính theo tổng danh sách và cạnh rừng. Chương trình không liệt kê các đường đi bên trong mỗi khối, nên không tốn theo số chu trình hoặc số đường của đồ thị.


## 10. Ứng dụng: xóa một đỉnh có cắt liên lạc không?

Cho ba đỉnh gốc a,b,x. Muốn biết a,b còn nối được sau khi xóa x. Quy ước: đỉnh bị xóa không còn là một đầu mút hợp lệ, nên nếu x=a hoặc x=b, trả không nối được.

Trước hết xử lý các trường hợp đơn giản:

1. Nếu a,b đã khác thành phần ban đầu, chúng không nối được.
2. Nếu x=a hoặc x=b, không còn cặp đầu mút đầy đủ.
3. Nếu x thuộc thành phần khác a,b, xóa x không ảnh hưởng đường nối ấy.
4. Nếu x không phải đỉnh khớp và không là đầu mút, xóa x không tách thành phần chứa a,b.
5. Nếu x là khớp trong cùng thành phần, dùng rừng khối–đỉnh khớp.

Không bỏ các bước biên rồi áp công thức cây cho mọi mã. Hai đỉnh nằm ở hai cây rừng khác nhau không có đường đi chung để kiểm tra LCA.

### 10.1. Đỉnh khớp nằm trên đường rừng

Đặt:

~~~text
A=location[a]
B=location[b]
X=cutNode[x]
~~~

Với a,b,x cùng thành phần và x khác a,b:

~~~text
xóa x làm a,b mất liên thông
<=> X nằm trên đường duy nhất từ A tới B trong rừng
~~~

Nếu X nằm trên đường, mọi cách chuyển giữa các khối của a và b đều qua chính điểm nối x.

Nếu X không nằm trên đường, a,b thuộc cùng một nhánh của cây sau khi bỏ X. Trong các khối còn lại, không có một đỉnh nội bộ đơn lẻ khác làm đứt liên kết theo cách ấy, nên vẫn có đường nối tránh x.

Không hiểu điều này thành khoảng cách gốc bằng khoảng cách cây. Cây đang giữ các điểm phân tách theo đỉnh, không giữ độ dài đường bên trong các khối.

### 10.2. Kiểm tra nằm trên đường bằng LCA

Sau khi tiền xử lý độ sâu và LCA cho từng cây của rừng, khoảng cách theo số cạnh rừng là:

~~~text
distTree(U,V)=depth[U]+depth[V]-2*depth[LCA(U,V)]
~~~

Một nút X nằm trên đường U–V khi:

~~~text
distTree(U,X)+distTree(X,V)=distTree(U,V)
~~~

Công thức chỉ áp dụng khi các nút thuộc cùng cây.

Binary lifting cho rừng T nút có thể dùng O(T log(T+1)) tiền xử lý/bộ nhớ và O(log(T+1)) cho một truy vấn LCA. Phân rã khối vẫn tuyến tính; phần thêm LCA tạo cận mới cho lời giải truy vấn.

Nếu chỉ có ít truy vấn, có thể BFS/DFS trên rừng cho mỗi câu hỏi thay vì triển khai LCA. Phải tính chi phí theo số truy vấn, không mặc định mọi bài cần cùng một bộ tiền xử lý.

### 10.3. Hai đỉnh cùng location

Nếu a,b là hai đỉnh thường trong cùng một khối, A=B. Đường rừng của chúng có 0 cạnh và không qua một nút CUT khác.

Điều này nói rằng một đỉnh thứ ba bất kỳ không thể cắt đường nối giữa a,b khi nó bị xóa. Nó không nói a=b hoặc có một cạnh trực tiếp giữa hai đỉnh.

Nếu x là một đỉnh thường trong cùng khối và khác a,b, vẫn có cách nối a,b tránh x theo thuộc tính khối. Với khối hai đỉnh, không có đỉnh thứ ba nội bộ để xét.

Nếu x là đầu mút a hoặc b, phải xử lý riêng trước; location gộp nhiều đỉnh thường không giữ được phép kiểm tra đầu mút ấy.

## 11. Đếm các điểm bắt buộc trên đường nối

Gán trọng số cho nút rừng:

~~~text
weight[C(u)]=1
weight[B(i)]=0
~~~

Với a,b khác nhau và cùng thành phần, tổng weight trên đường location[a]–location[b] đếm các nút khớp xuất hiện trên lộ trình kết nối giữa hai đầu.

Nếu muốn đếm những đỉnh khác a,b mà xóa riêng từng đỉnh sẽ làm a,b mất liên thông:

~~~text
answer = tổng weight trên đường
         - isCut[a] - isCut[b]
~~~

Hai đầu mút khớp xuất hiện trên đường nhưng không phải đỉnh trung gian. Bài đang loại chúng khỏi câu hỏi, nên trừ rõ ràng.

Nếu a=b, kết quả số điểm cắt trung gian là 0 và cần xử lý riêng, tránh trừ cùng một đầu hai lần. Nếu hai đầu khác thành phần, không có đường ban đầu để gọi những điểm ấy là “làm mất đường”; trả theo quy ước bài trước khi tính.

### 11.1. Tổng đường với prefix theo gốc rừng

Sau khi chọn gốc cho từng cây:

~~~text
prefix[v]=tổng weight từ gốc tới v, tính cả v
~~~

Với L=LCA(U,V):

~~~text
pathSum(U,V)
    =prefix[U]+prefix[V]-2*prefix[L]+weight[L]
~~~

Chỉ những nút CUT mới có weight=1 trong phép đếm này. Không lấy số cạnh cây chia 2 rồi xem luôn là số khớp, vì đầu đường có thể là BLOCK hoặc CUT và cần hiệu chỉnh khác nhau.

Giữ công thức theo trọng số giúp xử lý các kiểu đầu mút và những biến thể có giá trị khác nhau trên từng đỉnh khớp.

### 11.2. Một đỉnh khớp có thể không bắt buộc cho cặp đang hỏi

Trong ví dụ mục 3, đỉnh 6 là khớp của toàn đồ thị, nhưng không phải điểm bắt buộc khi nối 1 với 4. Đường rừng B1–C(3)–B2 không đi qua C(6).

“Là đỉnh khớp” là thuộc tính toàn đồ thị. “Xóa nó cắt a,b” là một câu hỏi theo cặp. Chỉ kiểm tra isCut[x] rồi trả mất liên lạc cho mọi cặp cùng thành phần là quá mạnh.

### 11.3. Chung một khối không cần mọi đỉnh đều thường

Hai đỉnh khớp có thể cùng nằm trong một khối, chẳng hạn hai đầu của một cầu nối giữa các vùng lớn. Hai đỉnh thường có thể cùng khối, hoặc một thường và một khớp.

Để kiểm tra chung khối, dùng danh sách thành viên hoặc quan hệ trong rừng:

- Hai đỉnh thường: location bằng nhau.
- Một khớp và một thường: nút CUT nối trực tiếp tới nút BLOCK của đỉnh thường.
- Hai khớp khác nhau: giữa hai nút CUT có đường đúng 2 cạnh qua một BLOCK.

Cần cùng cây và phải xử lý a=b theo quy ước. Không dùng location[a]==location[b] làm tiêu chuẩn chung khối cho mọi loại đỉnh, vì mỗi khớp có location là nút riêng.

Với khối cầu, hai đầu chung khối theo quy ước nhưng chưa có hai đường độc lập nội bộ theo cách định nghĩa nghiêm ngặt của đồ thị ít nhất ba đỉnh. Giữ rõ trường hợp biên khi chuyển sang câu hỏi về số đường tránh nhau.

## 12. Đếm thành phần và số cặp bị ảnh hưởng sau khi xóa khớp

### 12.1. Bậc của nút CUT cho số mảnh

Gọi C là số thành phần liên thông gốc. Nếu x là đỉnh khớp, số thành phần sinh ra trong thành phần chứa x sau khi xóa x bằng:

~~~text
degree(cutNode[x])
~~~

Mỗi nhánh của cây khi bỏ nút CUT tương ứng một phần liên thông của đồ thị sau xóa x.

Vì vậy, số thành phần trên toàn đồ thị mới là:

~~~text
C-1+degree(cutNode[x])
~~~

Ta bỏ một thành phần cũ chứa x rồi thay nó bằng các nhánh mới. Không cộng thêm mọi khối như thể mỗi khối luôn là một thành phần sau xóa; nhiều khối trong cùng một nhánh vẫn nối nhau qua các khớp khác.

### 12.2. Đỉnh thường và đỉnh cô lập

Nếu x không phải khớp:

- Thành phần của x có ít nhất hai đỉnh: số thành phần toàn đồ thị giữ C.
- x là đỉnh cô lập: xóa nó loại hẳn một thành phần, còn C−1.

Không dùng bậc của location[x] để áp công thức của nút CUT. location[x] có thể là một BLOCK chứa nhiều đỉnh và nhiều điểm nối, không phải chính x.

Một cạnh cầu nối hai đỉnh thường tạo một BLOCK đơn nút trong rừng. Xóa một đầu của cạnh để lại một đỉnh, số thành phần vẫn 1. Rừng không cần biểu diễn phép xóa đỉnh thường như xóa cả nút BLOCK.

### 12.3. Trọng số để đếm số đỉnh gốc

Nếu muốn tính kích thước các nhánh sau khi xóa một khớp, cần gán mỗi đỉnh gốc đúng một lần:

~~~text
mass[C(u)]=1
mass[B(i)]=số đỉnh không phải khớp trong khối i
~~~

Tổng mass trên toàn rừng bằng n.

Không đặt mass[B(i)]=số mọi đỉnh của khối rồi vẫn giữ mass[C(u)]=1. Cách ấy đếm trùng đỉnh khớp trong từng khối chứa nó và thêm lần nữa ở nút CUT.

Một BLOCK có thể có mass=0, ví dụ khối cầu mà cả hai đầu đều là khớp. Nó vẫn cần giữ trong cấu trúc để nối hai nút CUT; weight=0 không có nghĩa nút không cần thiết.

### 12.4. Số cặp mất liên lạc

Xóa khớp x, giả sử các nhánh trong thành phần cũ có kích thước theo đỉnh gốc:

~~~text
s1,s2,...,sk
~~~

Các đầu mút không tính x. Một cặp ở hai nhánh khác nhau từng liên thông nhưng không còn nối được.

Số cặp không thứ tự là:

~~~text
tổng si*sj với i<j
~~~

hoặc:

~~~text
((s1+...+sk)^2 - (s1^2+...+sk^2))/2
~~~

Dùng long long và nâng kiểu trước phép nhân. Với n≈200000, số cặp có thể vượt int dù mọi mã nút và số đỉnh từng nhánh vừa int.

Kích thước nhánh có thể lấy từ tổng mass cây con và phần bù khi đã chọn gốc. Phải trừ mass của chính x và không gộp các thành phần ban đầu khác vào các cặp “bị cắt bởi x”.

Đây là một ứng dụng sau khi đã dựng rừng, không nằm trong các dòng đầu ra của chương trình mục 7. Muốn triển khai, cần thêm tiền xử lý tổng cây con theo đúng trọng số.

## 13. Những giới hạn của phép rút gọn

### 13.1. Không giữ khoảng cách ngắn nhất bên trong khối

Một chu trình dài và một clique cùng có thể trở thành một nút BLOCK. Độ dài đường giữa hai đỉnh nội bộ khác nhau, nhưng rừng đều gộp chúng vào cùng location.

Do đó:

~~~text
distTree(location[a],location[b])
~~~

không phải số cạnh đường ngắn nhất trong đồ thị gốc.

Nếu bài hỏi khoảng cách có trọng số, cần giữ thêm dữ liệu hoặc một cấu trúc khác. Cây khối giải quyết cấu trúc phân tách bởi đỉnh, không bảo toàn mọi chi tiết đường đi.

### 13.2. Xóa hai đỉnh là một bài khác

Một khối không có đỉnh khớp nội bộ, nhưng có thể bị tách khi xóa hai đỉnh.

Ví dụ chu trình bốn đỉnh: xóa một đỉnh vẫn là một đường liên thông, nhưng xóa hai đỉnh đối diện để lại hai đỉnh không nối nhau.

Không dùng việc a,b cùng BLOCK để khẳng định chúng tránh được mọi tập hai đỉnh. Các khái niệm liên thông bậc cao hoặc cặp phân tách cần thông tin bổ sung.

### 13.3. Không tự áp cho đồ thị có hướng

Khối trong bài dựa trên liên thông vô hướng sau khi xóa đỉnh. Trong đồ thị có hướng, SCC, điểm cắt mạnh và đường tránh đỉnh có các điều kiện khác.

Đảo các cạnh hoặc bỏ hướng thay đổi câu hỏi. Chỉ bỏ hướng nếu đề thật sự hỏi liên thông yếu hoặc một mô hình vô hướng tương ứng.

Low-link của SCC và low trong phân rã khối có thể cùng tên, nhưng dùng ngăn xếp và điều kiện khác nhau. Không lấy code pop khối khi low[child]≥tin[parent] để thay thế Tarjan SCC.

### 13.4. Cạnh thay đổi làm phân rã thay đổi

Thêm một cạnh có thể gộp nhiều khối dọc đường rừng thành một khối lớn. Xóa cạnh có thể tạo cầu hoặc đỉnh khớp mới.

Không cập nhật một ô adjacency rồi giữ nguyên blocks, isCut và location cho các truy vấn sau. Chúng là kết quả tiền xử lý của một phiên bản đồ thị.

Nếu số thay đổi ít, chạy lại có thể đủ. Nếu nhiều thay đổi trực tuyến, cần một cách xử lý động phù hợp và cận tổng riêng.

### 13.5. Đầu vào có khuyên

Nếu mục tiêu chỉ là liên thông giữa các đỉnh sau khi xóa một đỉnh, khuyên không đổi thuộc tính ấy. Có thể:

1. Giữ một danh sách các khuyên theo mã nếu đầu ra cần biết chúng.
2. Bỏ khuyên khỏi đồ thị dùng để dựng các khối cấu trúc và rừng.
3. Tạo singleton cho đỉnh không có cạnh không khuyên.
4. Dùng rừng ấy cho các câu hỏi phân tách theo đỉnh.

Nếu mục tiêu còn yêu cầu mỗi cạnh gốc, kể cả khuyên, thuộc đúng một khối được xuất, cần một quy ước gán khuyên rõ ràng. Không chỉ tạo một khối khuyên riêng rồi dùng “đỉnh thuộc nhiều khối là khớp” như trước: một đỉnh không cắt có khuyên và một cạnh thường cũng có thể xuất hiện ở hai nhóm do quy tắc tự tạo ấy.

Phạm vi không khuyên của code là một lựa chọn có chủ đích để giữ định nghĩa, phân hoạch cạnh và cây chuẩn nhất quán. Không khẳng định nó đã xử lý một loại cạnh bị loại khỏi hợp đồng.

## 14. Tự tạo ca kiểm thử

Các kiểm tra sau giúp người học xác minh đúng cả phân rã và ánh xạ. Chỉ kiểm tra danh sách đỉnh khớp chưa đủ để biết các khối đã được dựng đúng.

### 14.1. Một đỉnh cô lập

~~~text
n=1,m=0
~~~

Kỳ vọng:

~~~text
1 thành phần
không khớp
1 khối {1}, không cạnh
rừng 1 nút BLOCK
location[1] là nút ấy
~~~

Nếu không tạo singleton, các vòng pop không bao giờ chạy và location còn −1.

### 14.2. Một cạnh

Hai đỉnh, một cạnh:

~~~text
1 khối {1,2}
khối có một cạnh
không khớp
rừng 1 nút BLOCK
hai location bằng nhau
~~~

Cạnh ấy là cầu nhưng vẫn tạo một khối. Không đòi mỗi khối phải có chu trình.

### 14.3. Một chu trình

Tam giác hoặc chu trình dài hơn:

- Mọi cạnh cùng một khối.
- Mỗi đỉnh thuộc một khối.
- Không có khớp.
- Rừng chỉ có một nút BLOCK.

Ca này bắt lỗi dùng > thay ≥ khi đóng khối, hoặc chỉ emit khi cha đã được đánh dấu khớp.

### 14.4. Hai chu trình chung một đỉnh

Hai tam giác {1,2,3} và {3,4,5}:

~~~text
khối: {1,2,3}, {3,4,5}
khớp: {3}
rừng: BLOCK -- CUT(3) -- BLOCK
~~~

Không có cầu. Nếu code bỏ cầu rồi gom thành phần để gọi BCC theo đỉnh, nó sẽ gộp cả năm đỉnh và bỏ mất điểm chia.

Nếu dùng DSU unite mọi thành viên mỗi khối, kết quả cũng gộp hết qua 3. Đó không phải cách biểu diễn các khối chồng đỉnh.

### 14.5. Hai chu trình có chung cạnh

Ví dụ tam giác {1,2,3} và {2,3,4} cùng có cạnh 2–3.

Hợp hai tam giác tạo một khối lớn {1,2,3,4}, không phải hai khối chung cả 2 và 3.

Hai khối cực đại khác nhau không thể chung hai đỉnh. Ca này kiểm tra tính cực đại, không chỉ việc từng tập nhỏ tự không có khớp nội bộ.

### 14.6. Một dây dài

~~~text
1-2-3-...-n
~~~

Với n≥2:

~~~text
n-1 khối cầu
n-2 đỉnh khớp là các đỉnh giữa
rừng là một đường xen kẽ BLOCK và CUT
~~~

Hai đầu không là khớp. DFS lặp có thể sâu n nhưng không gọi đệ quy.

Bậc của một đỉnh gốc khác số con cây. Thử đổi cách chọn gốc trong một cài đặt khác: tập khớp và tập cạnh từng khối không được đổi, dù thứ tự khối và tin/low đổi.

### 14.7. Hai cạnh song song

Hai cạnh cùng nối 1,2:

~~~text
1 khối có hai đỉnh và đủ hai mã cạnh
không khớp
không cầu
~~~

Cạnh thứ hai phải hạ low của đỉnh con về tin của cha và được push lên stack đúng một lần.

Nếu output chứa hai khối một cạnh, kiểm tra parentEdge và dấu so sánh. Nếu thiếu một mã, kiểm tra bộ lọc push cạnh ngoài cây.

### 14.8. Cầu nối hai vùng lớn

Dùng hai tam giác nối bằng một cạnh giữa một đỉnh của mỗi tam giác.

Kỳ vọng ba khối: hai tam giác và một khối cầu. Hai đầu cầu là khớp. Nút BLOCK cầu có mass=0 nếu gán mass theo số đỉnh thường.

Không xóa BLOCK trọng số 0 rồi làm hai nút CUT mất quan hệ đường đi. Nếu muốn nén tiếp cấu trúc, phải thiết kế lại các cạnh và công thức rõ ràng.

### 14.9. Nhiều thành phần

Ghép một chu trình, một dây, một đỉnh cô lập và một cặp cạnh song song trong cùng đầu vào.

Kiểm tra:

- Số cây rừng bằng số thành phần ban đầu.
- edgeStack rỗng sau mỗi thành phần.
- Mọi đỉnh có location.
- Không có cạnh rừng nối hai thành phần gốc.
- Các truy vấn đường rừng xử lý khác cây trước khi gọi LCA.

Một lần DFS từ đỉnh 1 chưa đủ. Cũng không dùng lại một phần stack chưa đóng của thành phần trước trong khối mới.

### 14.10. Kiểm tra phân hoạch cạnh

Với mỗi id trong [0,m):

~~~text
xuất hiện trong đúng một block.edgeIds
blockOfEdge[id] trỏ đúng khối đó
hai đầu cạnh đều có trong block.vertices
~~~

Tổng số mã cạnh trong tất cả khối bằng m. Không có mã lặp giữa hai khối hoặc lặp trong cùng khối.

Kiểm tra tổng bằng m một mình chưa đủ: có thể vừa thiếu một cạnh vừa lặp một cạnh khác. Cần đếm riêng mỗi mã.

### 14.11. Kiểm tra giao các khối

Trên dữ liệu nhỏ:

- Mỗi đỉnh thường thuộc đúng một khối.
- Mỗi khớp thuộc ít nhất hai khối.
- Hai khối khác nhau giao tối đa một đỉnh.
- Nếu giao một đỉnh, đỉnh ấy là khớp.
- Danh sách vertices trong mỗi khối không lặp.

Nếu dùng stamp, thử một khớp bậc rất lớn với nhiều khối để bảo đảm stamp được so theo từng mã khối, không phải một visited vĩnh viễn.

### 14.12. Kiểm tra tính cực đại bằng vét tập nhỏ

Với n nhỏ, chẳng hạn không quá 7, có thể liệt kê các tập đỉnh:

1. Xét đồ thị con chứa các đỉnh trong tập và các cạnh có hai đầu thuộc tập.
2. Kiểm tra liên thông.
3. Xóa thử từng đỉnh, xem số thành phần có tăng trong phần đó không.
4. Giữ các tập không có đỉnh cắt nội bộ, chấp nhận cặp và singleton theo quy ước.
5. Chỉ giữ các tập cực đại theo bao hàm.
6. So với tập vertices của các khối.

Với singleton có hàng xóm, nó không cực đại vì có thể mở rộng thành cặp kề. Singleton cực đại chỉ là đỉnh cô lập trong mô hình này.

Cách chuẩn này rất tốn nhưng độc lập với stack cạnh, phù hợp n nhỏ để kiểm tra định nghĩa. Cạnh song song trong một tập đỉnh phải được giữ đủ; các khối cùng tập đỉnh còn cần đối chiếu mọi mã cạnh nội bộ.

Không dùng nó trên n lớn chỉ vì mục tiêu kiểm tra kỹ thuật. Bộ kiểm tra nhỏ đủ để làm rõ các trường hợp dấu bằng và tính cực đại.

### 14.13. Đối chiếu khớp và truy vấn xóa đỉnh

Tính số thành phần gốc C. Với mỗi x trong đồ thị nhỏ:

- Bỏ x khỏi tập đỉnh được duyệt.
- Bỏ mọi cạnh gắn với x.
- Đếm số thành phần mới.
- x là khớp nếu số mới>C.

Đối với mỗi a,b khác x, chạy BFS tránh x để làm chuẩn. So với quyết định bằng component, isCut và vị trí CUT(x) trên đường location[a]–location[b].

Nếu a hoặc b chính là x, xử lý theo quy ước đầu mút bị xóa. Không bắt đầu BFS ở x rồi coi nó còn tồn tại.

Kiểm tra này xác minh ứng dụng rừng, không chỉ danh sách khối. Một cách gán location sai có thể vẫn in được đúng tập cạnh nhưng trả truy vấn xóa sai.

### 14.14. Kiểm tra rừng và trọng số

Đếm T nút và E cạnh rừng, C thành phần gốc:

~~~text
E=T-C
~~~

Đồng thời BFS/DFS rừng để kiểm tra có đúng C thành phần và không có chu trình. Mọi cạnh phải nối một CUT và một BLOCK chứa đỉnh khớp tương ứng.

Với mass đã định nghĩa ở mục 12:

~~~text
tổng mass=n
~~~

So kích thước nhánh sau xóa CUT với số đỉnh thực tế từ BFS tránh đỉnh ấy. Nếu mass bị cộng bằng toàn bộ kích thước khối, các đỉnh khớp sẽ bị đếm trùng.

### 14.15. So sánh theo tập, không theo mã sinh ra

Đổi thứ tự cạnh hoặc gốc DFS có thể đổi:

~~~text
tin, low
thứ tự cạnh trong khối
thứ tự đỉnh trong khối
mã khối
mã nút rừng
~~~

Các tập cạnh của khối, tập khớp và cấu trúc liên thuộc tương ứng phải giữ đúng.

Một bộ đối chiếu có thể sắp các mã cạnh trong từng khối rồi sắp tập các khối; singleton không cạnh cần được phân biệt bằng đỉnh của nó. Không coi mọi khối rỗng cạnh là cùng một khối.

Việc chuẩn hóa chỉ cần làm trong bộ kiểm tra nhỏ hoặc phần xuất có yêu cầu, không nhất thiết đưa vào thuật toán tuyến tính chính.

### 14.16. Biến đổi dữ liệu để tạo ca mới

- Thêm một đỉnh cô lập: thêm một thành phần và một singleton, không đổi các khối cũ.
- Thêm cạnh song song của một cạnh đang có: cạnh mới vào cùng khối; tập khớp không đổi.
- Thêm một cạnh nối hai thành phần: nó là một khối cầu mới; hai đầu có thể trở thành khớp tùy các phần còn lại.
- Thêm cạnh nối hai vùng qua một đỉnh khớp: có thể gộp các khối và làm đỉnh ấy hết là khớp.
- Đổi nhãn bằng một hoán vị: kết quả theo đỉnh đổi tương ứng, không đổi cấu trúc.

Cần dự đoán đúng phép biến đổi. Thêm một cạnh bất kỳ trong thành phần có thể thay đổi nhiều khối, không chỉ khối của hai đầu cũ.

### 14.17. Ca lớn kiểm tra hệ số

Thử dây dài n, cây hình sao, một chu trình lớn, nhiều tam giác chung một đỉnh và nhiều cạnh song song giữa hai đỉnh.

Những mẫu này lần lượt ép:

- Độ sâu frames.
- Số khối và số quan hệ của một CUT.
- EdgeStack lớn trước khi đóng một khối.
- Nhiều lần cùng đỉnh xuất hiện ở các khối khác.
- Số cạnh lớn dù số đỉnh rất nhỏ.

Đếm mỗi mã được push/pop một lần. Nếu tổng lớn hơn O(m), kiểm tra có push cả hai bản ghi của cạnh ngoài cây hoặc dựng lại danh sách cây con từ đầu cho mỗi khối không.

## 15. Đọc lỗi từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Một chu trình không tạo khối nào | Dùng > thay ≥ hoặc chỉ emit khi cha đã là khớp |
| Cặp cạnh song song bị tách | Bỏ mọi cạnh về cha thay vì parentEdge |
| Mã cạnh xuất hiện trong nhiều khối | Push hai lần hoặc pop sai biên |
| Một cạnh bị thiếu | Chưa push cạnh cây, bỏ nhầm cạnh quay hoặc không xử lý gốc |
| Đỉnh khớp chỉ xuất hiện trong một khối | Dùng visited toàn cục khi gom vertices |
| Hai khối chung hai đỉnh | Chưa gộp đúng phần có liên hệ hoặc tách quá sớm |
| Đỉnh cô lập không có location | Thiếu singleton |
| Rừng có cạnh lặp | Danh sách thành viên khối chưa loại trùng |
| Rừng có vòng dù đồ thị hợp lệ | Dựng đồ thị giao khối thay vì CUT–BLOCK hoặc phân rã sai |
| Truy vấn xóa đỉnh sai với khớp ở nhánh khác | Chỉ kiểm tra isCut, chưa xét đường giữa hai đầu |
| Đếm kích thước quá lớn | Cộng đỉnh khớp ở cả BLOCK và CUT |
| Hai đầu khớp cùng khối bị trả khác | So location bằng nhau cho mọi loại đỉnh |
| Khoảng cách gốc bị trả 0 trong một khối lớn | Dùng khoảng cách rừng cho bài đường ngắn nhất |
| Có khuyên làm quan hệ khớp bất thường | Chưa chốt quy ước khuyên ngoài phạm vi code |
| Crash ở dây dài | DFS đệ quy quá sâu hoặc tham chiếu khung dùng sau push |

Dấu vết gỡ lỗi nên có:

~~~text
sự kiện vào/rời đỉnh
parentEdge
tin và low lúc con hoàn tất
edgeStack trước khi emit
stoppingEdge của lần pop
mã cạnh được gán cho khối nào
vertices sau loại trùng
~~~

Nếu khối sai, sửa phần push/pop trước khi xem LCA. Các truy vấn cây phía sau dựa trên giả thiết rừng được dựng đúng; tối ưu công thức đường đi không cứu một phân rã sai.

Nếu chỉ khác mã khối nhưng các tập cạnh giống nhau, đó có thể là khác thứ tự DFS hợp lệ. Đối chiếu theo định nghĩa đầu ra trước khi sửa một thuật toán đang đúng.

Nếu vượt bộ nhớ, tính cả đồ thị gốc và rừng cùng các vector của từng khối. Một biểu diễn có đúng cận O(n+m) vẫn có thể chạm giới hạn chặt do nhiều container nhỏ.

## 16. Bài tập tự luyện

Các nhãn đỉnh và mã cạnh từ 1. Đồ thị vô hướng không khuyên.

### Bài 1. Phân rã hai chu trình và một đuôi

Các cạnh:

~~~text
e1=1-2
e2=2-3
e3=3-1
e4=3-4
e5=4-5
e6=5-3
e7=5-6
~~~

Tìm các khối theo tập cạnh, các đỉnh khớp và hình dạng rừng CUT–BLOCK.

### Bài 2. Dấu bằng trong low

DFS tam giác 1→2→3 rồi cạnh 3–1. Cho tin[1]=0,tin[2]=1,tin[3]=2.

Tính low[3],low[2]. Lúc 2 về 1, cần dùng > hay ≥ để lấy đủ khối? Gốc 1 có là khớp không?

### Bài 3. Location và xóa đỉnh

Dùng đồ thị Bài 1. Hỏi:

- Xóa 3, đỉnh 1 và 4 còn nối được không?
- Xóa 4, đỉnh 1 và 6 còn nối được không?
- Xóa 5, đỉnh 1 và 2 còn nối được không?
- Xóa 5, đỉnh 1 và 6 còn nối được không?

Giải thích bằng đường trên rừng.

### Bài 4. Đếm không trùng

Hai tam giác {1,2,3} và {3,4,5} chung đỉnh 3.

Tính mass của hai nút BLOCK và nút CUT(3) theo quy ước chỉ đếm mỗi đỉnh gốc một lần. Tổng là bao nhiêu? Nếu dùng kích thước 3 cho mỗi BLOCK rồi cộng thêm CUT, sai bao nhiêu?

### Bài 5. Không phải rừng cầu

Đồ thị chỉ gồm hai tam giác chung đỉnh như Bài 4. Nó có cầu không? Nếu bỏ mọi cầu rồi gom thành phần, có mấy nhóm? Nếu phân rã khối theo đỉnh, có mấy khối?

### Bài 6. Cầu, singleton và số nút

Đồ thị n=4 có cạnh 1–2,2–3, còn 4 cô lập.

Tính A,B,C,T và số cạnh rừng. Nêu location theo ý nghĩa nút, không cần dùng đúng mã sinh ra của code.

### Bài 7. Trọng số 0 trên BLOCK

Hai vùng lớn có đỉnh khớp x và y nối bằng một cầu x–y. Khối cầu chứa toàn hai đỉnh khớp.

mass của nút BLOCK cầu là bao nhiêu? Có được xóa nó khỏi rừng mà không thay cấu trúc còn lại không?

## 17. Phần tự đối chiếu

### Bài 1

Ba khối:

~~~text
{e1,e2,e3}: đỉnh {1,2,3}
{e4,e5,e6}: đỉnh {3,4,5}
{e7}: đỉnh {5,6}
~~~

Các khớp 3,5. Rừng:

~~~text
BLOCK(123) -- CUT(3) -- BLOCK(345) -- CUT(5) -- BLOCK(56)
~~~

Mã khối cụ thể có thể được DFS cấp theo thứ tự ngược với cách viết này.

### Bài 2

~~~text
low[3]=0
low[2]=0
~~~

Khi 2 về 1:

~~~text
low[2]=tin[1]
~~~

Cần dấu ≥ để pop cả ba cạnh thành một khối. Gốc 1 có một con cây là 2 nên không là khớp, dù vẫn phải xuất khối tại gốc.

### Bài 3

- Xóa 3: 1 và 4 mất liên thông vì CUT(3) nằm giữa BLOCK(123) và BLOCK(345).
- Xóa 4: 1 và 6 vẫn nối được; 4 là đỉnh thường và còn cạnh 3–5 tránh nó.
- Xóa 5: 1 và 2 vẫn nối được trong BLOCK(123); CUT(5) không nằm trên đường biểu diễn cặp này.
- Xóa 5: 1 và 6 mất liên thông vì CUT(5) nằm trên đường tới BLOCK(56).

Một đỉnh là khớp không có nghĩa xóa nó làm mọi cặp đỉnh khác mất liên thông.

### Bài 4

~~~text
mass[BLOCK(123)]=2, tính đỉnh 1,2
mass[CUT(3)]=1
mass[BLOCK(345)]=2, tính đỉnh 4,5
tổng=5
~~~

Nếu dùng 3+1+3=7, đỉnh 3 bị đếm ba lần thay vì một, nên thừa 2.

### Bài 5

Không có cầu vì mỗi cạnh thuộc một tam giác.

Bỏ mọi cầu không xóa gì, nên chỉ có một nhóm liên thông chứa cả năm đỉnh. Phân rã theo đỉnh có hai khối chung đỉnh khớp 3.

Đó là hai cấu trúc khác nhau dù đều có thể dùng low-link trong triển khai.

### Bài 6

~~~text
A=1: khớp 2
B=3: khối {1,2}, khối {2,3}, singleton {4}
C=2
T=A+B=4
số cạnh rừng=T-C=2
~~~

location[1] là BLOCK(12), location[2] là CUT(2), location[3] là BLOCK(23), location[4] là BLOCK(4).

Hai BLOCK cầu nối qua CUT(2). Singleton đứng ở cây riêng.

### Bài 7

mass của BLOCK cầu bằng 0 vì không có đỉnh thường. Hai đỉnh x,y đã được đếm tại hai nút CUT.

Không được chỉ xóa nút ấy và hai cạnh của nó: rừng sẽ đứt quan hệ giữa x,y. Có thể thiết kế một phép nén khác nối lại và điều chỉnh công thức, nhưng đó không còn là rừng hai loại chuẩn được mô tả ở đây.

## 18. Các quyết định cần chốt trước khi cài đặt

Hãy xác định:

1. “Song liên thông” nói về đỉnh, cạnh hay một thuật ngữ khác của đề?
2. Khối cầu và đỉnh cô lập có được đưa vào kết quả không?
3. Đầu vào có cạnh song song, khuyên hoặc hướng không?
4. Mỗi cạnh có mã riêng và parentEdge có bỏ đúng một cạnh logic không?
5. Cạnh ngoài cây được push chỉ một lần từ phía hậu duệ chưa?
6. Điều kiện emit có giữ dấu bằng và có chạy cho con của gốc không?
7. Mã khối, mã nút rừng và nhãn đỉnh gốc có được phân biệt rõ không?
8. Đỉnh khớp được giữ thành nút riêng hay đang bị gán tùy ý vào một khối?
9. Truy vấn hỏi phân tách theo đỉnh hay độ dài đường thật?
10. Nếu tính tổng hoặc số cặp, mỗi đỉnh gốc có được tính đúng một lần và kiểu số có đủ rộng không?

Phân rã theo đỉnh giữ các cạnh trong từng khối và cho phép các khối gặp nhau tại đỉnh khớp. Rừng khối–đỉnh khớp biểu diễn chính các điểm giao ấy thành cấu trúc có đường đi duy nhất trong mỗi thành phần. Khi định nghĩa các trường hợp biên và ánh xạ được giữ nhất quán, nhiều câu hỏi liên thông sau mất một đỉnh có thể chuyển thành truy vấn đường đi hoặc tổng trên rừng.
