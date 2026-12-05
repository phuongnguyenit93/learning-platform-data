# Dijkstra với mảng, heap nhị phân và thao tác giảm khóa ưu tiên (decrease-key)

Thuật toán Dijkstra tìm đường đi ngắn nhất từ một đỉnh nguồn đến các đỉnh còn lại trong đồ thị có trọng số cạnh không âm. Điểm cốt lõi của thuật toán là luôn chọn đỉnh chưa hoàn tất có nhãn khoảng cách tạm thời nhỏ nhất, sau đó dùng đỉnh đó để cải thiện khoảng cách đến các đỉnh kề.

Cách chọn đỉnh nhỏ nhất quyết định một phần lớn chi phí thực thi. Có thể quét một mảng khoảng cách để tìm cực tiểu trong \(O(V)\) thời gian mỗi lượt, hoặc dùng hàng đợi ưu tiên dạng heap nhị phân để lấy cực tiểu và cập nhật khóa hiệu quả hơn. Khi dùng heap có hỗ trợ decrease-key, mỗi đỉnh đang nằm trong heap chỉ có một mục và khóa của mục đó được giảm ngay khi tìm thấy đường đi tốt hơn.

Các công thức chính cho hai cách cài đặt là:

\[
\boxed{T_{\mathrm{array}}=O(V^2+E)}
\]

với mảng tìm cực tiểu tuyến tính và danh sách kề, và:

\[
\boxed{T_{\mathrm{heap}}=O((V+E)\log V)}
\]

với heap nhị phân có decrease-key và danh sách kề. Ở đây \(V\) là số đỉnh, \(E\) là số cạnh. Với đồ thị vô hướng, danh sách kề thường lưu mỗi cạnh hai lần; điều này chỉ thay đổi hệ số hằng số trong phân tích.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ phân tích Dijkstra, chứng minh lý do tham lam chọn đỉnh có nhãn nhỏ nhất, triển khai bằng mảng và heap nhị phân, giải thích decrease-key cùng bảng ánh xạ vị trí, so sánh hai cách theo mật độ đồ thị và nhận diện các trường hợp mà Dijkstra không áp dụng được.

Sau bài học, bạn có thể:

- Nêu điều kiện trọng số không âm để Dijkstra bảo đảm đúng.
- Phân biệt khoảng cách tạm thời với khoảng cách đã chốt.
- Giải thích thao tác relax cạnh và cập nhật tiền nhiệm.
- Mô tả Dijkstra dùng mảng tìm cực tiểu bằng quét tuyến tính.
- Phân tích heap nhị phân và các thao tác insert, extract-min, decrease-key.
- Giải thích vì sao cần ánh xạ từ đỉnh đến vị trí trong heap khi hỗ trợ decrease-key.
- Suy ra độ phức tạp \(O(V^2+E)\) và \(O((V+E)\log V)\).
- Chọn cách cài đặt phù hợp với đồ thị thưa hoặc dày.
- Phân biệt heap có decrease-key với biến thể cho phép nhiều mục trùng và bỏ mục lỗi thời.
- Khôi phục đường đi ngắn nhất bằng mảng predecessor.

## 1. Mô hình bài toán và điều kiện áp dụng

Cho đồ thị có hướng hoặc vô hướng:

\[
G=(V,E)
\]

mỗi cạnh \((u,v)\) có trọng số \(w(u,v)\). Ta chọn một đỉnh nguồn \(s\) và cần tìm khoảng cách ngắn nhất từ \(s\) đến mỗi đỉnh có thể đi tới.

Độ dài của một đường đi là tổng trọng số các cạnh trên đường đi:

\[
w(P)=\sum_{e\in P}w(e).
\]

Khoảng cách ngắn nhất từ \(s\) đến \(v\) được ký hiệu:

\[
\delta(s,v)=\min_{P:s\leadsto v}w(P).
\]

Nếu không có đường đi từ \(s\) đến \(v\), ta quy ước khoảng cách là \(+\infty\).

### Điều kiện quan trọng

Dijkstra yêu cầu mọi trọng số cạnh đều không âm:

\[
\boxed{w(u,v)\geq 0\quad\forall (u,v)\in E.}
\]

Trọng số bằng \(0\) được phép. Trọng số âm thì không, vì một đường đi được cho là đã tối ưu có thể bị cải thiện về sau khi gặp cạnh âm.

Dijkstra không phải thuật toán tìm đường đi ngắn nhất cho mọi đồ thị có trọng số. Nếu đồ thị có cạnh âm, có thể dùng thuật toán khác phù hợp, chẳng hạn Bellman–Ford khi cần xử lý cạnh âm và phát hiện chu trình âm có thể đạt tới từ nguồn.

### Một số giả thiết về đầu vào

- Đồ thị có thể không liên thông.
- Có thể có nhiều đường đi cùng độ dài ngắn nhất.
- Có thể có cạnh song song giữa hai đỉnh.
- Có thể có cạnh tự nối, nhưng cạnh tự nối không âm không làm giảm khoảng cách.
- Trọng số có thể là số nguyên hoặc số thực, miễn phép cộng và so sánh được thực hiện đáng tin cậy theo mô hình đang dùng.

## 2. Biểu diễn đồ thị

Cách biểu diễn đồ thị ảnh hưởng đến chi phí duyệt các cạnh.

### Danh sách kề

Với mỗi đỉnh \(u\), lưu danh sách các cạnh đi ra:

\[
Adj[u]=\{(v,w(u,v))\mid (u,v)\in E\}.
\]

Tổng dung lượng danh sách kề là \(O(V+E)\). Khi duyệt danh sách kề của \(u\), ta chỉ xét các cạnh thực sự đi ra từ \(u\).

Đây là biểu diễn thường dùng với Dijkstra dùng heap, đặc biệt khi đồ thị thưa.

### Ma trận kề

Ma trận \(A\) có \(V\times V\) ô. Ô \(A[u][v]\) lưu trọng số cạnh hoặc giá trị cho biết không có cạnh.

Bộ nhớ là \(O(V^2)\). Để duyệt hàng của một đỉnh, ta quét \(V\) vị trí, kể cả những vị trí không có cạnh.

Ma trận kề thường thuận tiện với đồ thị dày hoặc khi cần kiểm tra nhanh có cạnh giữa hai đỉnh hay không.

### Lựa chọn biểu diễn

| Biểu diễn | Bộ nhớ | Duyệt các cạnh đi ra của một đỉnh |
|---|---:|---:|
| Danh sách kề | \(O(V+E)\) | \(O(\deg^+(u))\) |
| Ma trận kề | \(O(V^2)\) | \(O(V)\) |

Ký hiệu \(\deg^+(u)\) là số cạnh đi ra của đỉnh \(u\). Với đồ thị vô hướng, số phần tử trong danh sách kề của \(u\) chính là bậc của đỉnh đó, nếu mỗi cạnh được lưu ở cả hai đầu.

## 3. Trạng thái của Dijkstra

Dijkstra duy trì ba loại thông tin chính:

- \(dist[v]\): độ dài tốt nhất đã biết của một đường đi từ \(s\) đến \(v\).
- \(parent[v]\): đỉnh đứng ngay trước \(v\) trên đường đi đang tốt nhất được biết.
- \(settled[v]\): cho biết khoảng cách của \(v\) đã được chốt hay chưa.

Khởi tạo:

\[
dist[s]=0
\]

và:

\[
dist[v]=+\infty\quad\text{với }v\neq s.
\]

Mọi đỉnh ban đầu chưa được chốt, và predecessor của chúng chưa xác định.

### Khoảng cách tạm thời và khoảng cách đã chốt

Một nhãn \(dist[v]\) chưa phải lúc nào cũng là khoảng cách ngắn nhất thật sự. Nó chỉ là độ dài tốt nhất tìm được từ những đường đi đã xét.

Khi Dijkstra chọn đỉnh chưa chốt có \(dist\) nhỏ nhất, khoảng cách của đỉnh đó trở thành cố định. Ta gọi thao tác này là chốt (settle/finalize) đỉnh.

Với trọng số không âm, sau khi \(u\) được chốt:

\[
dist[u]=\delta(s,u).
\]

Không cần chốt một đỉnh có nhãn \(+\infty\). Nếu đỉnh nhỏ nhất còn lại có khoảng cách vô hạn, mọi đỉnh chưa chốt đều không thể đạt tới từ nguồn và thuật toán có thể dừng.

## 4. Thao tác relax cạnh

Khi đã chốt đỉnh \(u\), ta xét cạnh \((u,v)\) có trọng số \(w(u,v)\). Nếu đi qua \(u\) tạo ra đường đi tốt hơn đến \(v\), ta cập nhật nhãn.

Ứng viên mới:

\[
candidate=dist[u]+w(u,v).
\]

Điều kiện cải thiện:

\[
dist[u]+w(u,v)<dist[v].
\]

Khi điều kiện đúng, cập nhật:

\[
dist[v]\leftarrow dist[u]+w(u,v),
\]

\[
parent[v]\leftarrow u.
\]

Thao tác này được gọi là relax cạnh.

### Pseudocode relax

~~~text
RELAX(u, v, w):
    candidate = dist[u] + w
    if candidate < dist[v]:
        dist[v] = candidate
        parent[v] = u
~~~

Trong cài đặt dùng heap, nếu \(v\) đang nằm trong heap thì sau khi cập nhật \(dist[v]\), ta còn phải gọi decrease-key để khôi phục tính chất heap.

Chỉ cập nhật khi có cải thiện nghiêm ngặt. Nếu đường đi mới bằng đường đi đang biết, không cần thay predecessor; điều này cũng tránh thay đổi không cần thiết khi có nhiều đường đi cùng độ dài.

## 5. Ý tưởng tham lam và bất biến

Ở mỗi vòng lặp, Dijkstra chọn đỉnh chưa chốt có nhãn nhỏ nhất:

\[
u=\arg\min_{v:\neg settled[v]}dist[v].
\]

Sau đó chốt \(u\) và relax tất cả cạnh đi ra từ \(u\).

Tại sao có thể chốt ngay đỉnh có nhãn nhỏ nhất? Vì mọi cạnh đều có trọng số không âm. Một đường đi khác đến \(u\) phải đi qua một đỉnh chưa chốt nào đó; phần đường đi còn lại không thể làm tổng độ dài giảm xuống dưới nhãn nhỏ nhất đang chọn.

### Bất biến

Tại đầu mỗi vòng lặp:

1. Mỗi đỉnh đã chốt có khoảng cách bằng khoảng cách ngắn nhất thật sự từ nguồn.
2. Với mỗi đỉnh chưa chốt, \(dist[v]\) là độ dài nhỏ nhất trong các đường đi từ nguồn đến \(v\) mà các đỉnh trung gian đã được chốt và cạnh cuối có thể đi tới \(v\).
3. Mọi nhãn khoảng cách hữu hạn là độ dài của một đường đi thực sự từ nguồn.

Khi chốt đỉnh có nhãn nhỏ nhất, bất biến thứ nhất được mở rộng thêm một đỉnh. Relax các cạnh của đỉnh đó tạo ra các ứng viên mới cho các đỉnh chưa chốt.

### Chứng minh trực giác bằng điểm rẽ đầu tiên

Giả sử \(u\) là đỉnh chưa chốt có \(dist[u]\) nhỏ nhất, nhưng vẫn tồn tại một đường đi ngắn hơn đến \(u\). Xét một đường đi ngắn nhất như vậy và gọi \(x\) là đỉnh đầu tiên trên đường đi chưa được chốt; \(y\) là đỉnh ngay trước \(x\).

Vì \(y\) đã được chốt trước \(u\), khi xử lý \(y\), thuật toán đã relax cạnh \((y,x)\). Do đó:

\[
dist[x]\leq \delta(s,y)+w(y,x)=\delta(s,x).
\]

Vì các trọng số không âm, tiền tố của đường đi ngắn nhất đến \(u\) không dài hơn toàn bộ đường đi. Suy ra:

\[
dist[x]\leq \delta(s,u).
\]

Mặt khác, \(u\) được chọn có nhãn nhỏ nhất trong các đỉnh chưa chốt, nên:

\[
dist[u]\leq dist[x].
\]

Kết hợp với việc mọi nhãn hữu hạn là độ dài của một đường đi thực sự, ta có:

\[
\delta(s,u)\leq dist[u]\leq dist[x]\leq\delta(s,u).
\]

Vì vậy \(dist[u]=\delta(s,u)\), mâu thuẫn với giả thiết. Đỉnh được chọn có khoảng cách tối ưu và có thể chốt.

Điều kiện không âm là thiết yếu trong lập luận này.

## 6. Dijkstra dùng mảng tìm cực tiểu tuyến tính

Cách đơn giản nhất để chọn đỉnh chưa chốt có nhãn khoảng cách nhỏ nhất là quét toàn bộ mảng khoảng cách.

Trong mỗi vòng lặp:

1. Duyệt các đỉnh chưa chốt.
2. Tìm đỉnh có \(dist\) nhỏ nhất.
3. Chốt đỉnh đó.
4. Duyệt các cạnh đi ra và relax.

### Pseudocode với danh sách kề

~~~text
DIJKSTRA_ARRAY(G, s):
    for each vertex v:
        dist[v] = INF
        parent[v] = NIL
        settled[v] = false

    dist[s] = 0

    repeat at most V times:
        u = NIL

        for each vertex v:
            if not settled[v] and
               (u == NIL or dist[v] < dist[u]):
                u = v

        if u == NIL or dist[u] == INF:
            break

        settled[u] = true

        for each edge (u, v, w) in Adj[u]:
            if not settled[v] and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u

    return dist, parent
~~~

Ở đây phép tìm cực tiểu dùng một vòng quét \(V\) đỉnh. Việc relax một cạnh với danh sách kề được thực hiện khi đỉnh đầu cạnh được chốt.

### Vì sao gọi là cách dùng mảng?

Ta lưu nhãn khoảng cách và trạng thái chốt trong các mảng kích thước \(V\). Không có cấu trúc heap. Phép lấy đỉnh nhỏ nhất được thực hiện bằng quét tuyến tính trên toàn bộ đỉnh chưa chốt.

Đây là một hàng đợi ưu tiên đơn giản, trong đó thao tác tìm minimum tốn \(O(V)\), còn cập nhật nhãn khi relax chỉ là phép gán trong mảng \(O(1)\).

## 7. Phân tích thời gian của cách dùng mảng

Có tối đa \(V\) vòng lặp. Mỗi vòng tìm đỉnh chưa chốt có nhãn nhỏ nhất bằng cách quét \(V\) đỉnh:

\[
T_{\mathrm{select}}=O(V^2).
\]

Mỗi đỉnh được chốt tối đa một lần. Với danh sách kề, mỗi cạnh được xét tối đa một lần khi xử lý đỉnh đầu cạnh:

\[
T_{\mathrm{relax}}=O(E).
\]

Vì vậy:

\[
\boxed{
T_{\mathrm{array}}=O(V^2+E).
}
\]

Trong đồ thị đơn, \(E=O(V^2)\), do đó thường viết:

\[
T_{\mathrm{array}}=O(V^2).
\]

Với đồ thị dày có \(E=\Theta(V^2)\), thời gian là \(\Theta(V^2)\). Với đồ thị thưa có \(E=O(V)\), phần quét mảng vẫn chi phối và thời gian là \(O(V^2)\).

### Nếu dùng ma trận kề

Mỗi vòng chọn đỉnh nhỏ nhất vẫn cần \(O(V)\), tổng \(O(V^2)\). Sau khi chốt một đỉnh, quét cả hàng ma trận để tìm các cạnh đi ra cũng cần \(O(V)\). Qua tối đa \(V\) đỉnh, phần duyệt hàng là \(O(V^2)\).

Vì vậy, Dijkstra dùng mảng và ma trận kề có thời gian:

\[
\boxed{O(V^2)}
\]

và thường là lựa chọn tự nhiên cho đồ thị dày được lưu bằng ma trận.

## 8. Bộ nhớ của cách dùng mảng

Ngoài cấu trúc đồ thị, thuật toán cần:

- Mảng \(dist\): \(O(V)\).
- Mảng \(parent\): \(O(V)\).
- Mảng \(settled\): \(O(V)\).
- Một số biến điều khiển: \(O(1)\).

Do đó, bộ nhớ phụ là:

\[
\boxed{O(V).}
\]

Nếu tính cả đồ thị:

- Danh sách kề: \(O(V+E)\).
- Ma trận kề: \(O(V^2)\).

Cần phân biệt bộ nhớ phụ của thuật toán với bộ nhớ biểu diễn đầu vào. Khi so sánh hai cách cài đặt, hãy dùng cùng một biểu diễn đồ thị hoặc nêu rõ khác biệt.

## 9. Heap nhị phân là gì?

Heap nhị phân là cây nhị phân gần hoàn chỉnh được lưu trong một mảng. Với min-heap, khóa của mỗi nút không lớn hơn khóa của các nút con:

\[
key(parent(i))\leq key(i).
\]

Do đó, phần tử có khóa nhỏ nhất luôn nằm ở gốc heap.

Heap nhị phân thường được dùng để cài đặt hàng đợi ưu tiên. Trong Dijkstra, khóa của một đỉnh là nhãn khoảng cách \(dist[v]\).

### Lưu heap trong mảng

Với chỉ số bắt đầu từ \(0\):

- Cha của nút tại \(i>0\):

\[
parent(i)=\left\lfloor\frac{i-1}{2}\right\rfloor.
\]

- Con trái:

\[
left(i)=2i+1.
\]

- Con phải:

\[
right(i)=2i+2.
\]

Chiều cao heap có \(H=O(\log N)\) với \(N\) phần tử. Vì vậy, các thao tác đi dọc một đường từ lá lên gốc hoặc từ gốc xuống lá tốn \(O(\log N)\).

### Các thao tác chính

| Thao tác | Ý nghĩa | Thời gian |
|---|---|---:|
| insert | Thêm một mục mới | \(O(\log N)\) |
| find-min | Đọc phần tử nhỏ nhất ở gốc | \(O(1)\) |
| extract-min | Lấy và loại bỏ phần tử nhỏ nhất | \(O(\log N)\) |
| decrease-key | Giảm khóa của một mục đang có | \(O(\log N)\) |

Trong Dijkstra, extract-min chọn đỉnh tiếp theo để chốt; decrease-key cập nhật ưu tiên khi tìm thấy đường đi ngắn hơn.

## 10. Heap nhị phân thực hiện insert và extract-min

### Insert

Để thêm mục mới:

1. Đưa mục vào cuối mảng heap.
2. So sánh khóa của nó với khóa cha.
3. Nếu nhỏ hơn cha, hoán đổi hai mục.
4. Lặp lại đến khi không còn vi phạm hoặc đã lên gốc.

Thao tác này gọi là sift-up hoặc bubble-up. Đường đi có độ dài tối đa bằng chiều cao heap, nên:

\[
T_{\mathrm{insert}}=O(\log N).
\]

### Extract-min

Để lấy phần tử nhỏ nhất:

1. Lưu phần tử ở gốc để trả về.
2. Chuyển phần tử cuối mảng lên gốc.
3. Xóa ô cuối.
4. So sánh phần tử mới ở gốc với hai con.
5. Hoán đổi với con có khóa nhỏ hơn nếu cần.
6. Lặp lại cho đến khi tính chất min-heap được khôi phục.

Thao tác này gọi là sift-down hoặc bubble-down. Do chỉ đi qua tối đa chiều cao heap:

\[
T_{\mathrm{extract-min}}=O(\log N).
\]

Đọc gốc mà không xóa chỉ cần \(O(1)\), nhưng Dijkstra phải loại đỉnh đã chốt khỏi hàng đợi để không chọn lại nó.

## 11. Decrease-key là gì?

Giả sử heap đang chứa một mục đại diện cho đỉnh \(v\) với khóa hiện tại là \(12\). Khi relax một cạnh, ta tìm được đường đi mới có độ dài \(7\). Ta cần thay khóa của \(v\) từ \(12\) xuống \(7\).

Thao tác cập nhật khóa theo hướng giảm được gọi là decrease-key:

\[
key[v]\leftarrow newKey,\qquad newKey<key[v].
\]

Trong min-heap, khóa nhỏ hơn có thể làm mục vi phạm quan hệ với nút cha. Vì vậy, sau khi giảm khóa, ta thực hiện sift-up:

~~~text
DECREASE_KEY(H, i, newKey):
    assert newKey <= H[i].key
    H[i].key = newKey

    while i > 0:
        p = parent(i)
        if H[p].key <= H[i].key:
            break

        swap(H[p], H[i])
        i = p
~~~

Vì mục chỉ có thể đi lên theo một đường từ vị trí hiện tại đến gốc, thời gian là:

\[
\boxed{T_{\mathrm{decrease-key}}=O(\log N).}
\]

Nếu khóa không thực sự giảm, không được dùng thao tác này như một phép cập nhật tùy ý. Tăng khóa trong min-heap cần sift-down và là một thao tác khác.

## 12. Vì sao heap cần biết vị trí của mỗi đỉnh?

Trong heap lưu các cặp \((dist[v],v)\), khi relax cạnh đến \(v\), ta phải tìm mục của \(v\) trong heap để giảm khóa. Nếu chỉ có mảng heap, việc tìm vị trí của \(v\) bằng cách quét tuyến tính có thể tốn \(O(V)\), làm mất lợi ích của decrease-key.

Giải pháp là duy trì mảng vị trí:

\[
pos[v]=\text{chỉ số hiện tại của đỉnh }v\text{ trong heap}.
\]

Nếu \(v\) không nằm trong heap, ta đặt:

\[
pos[v]=NIL.
\]

Mỗi khi hai mục ở vị trí \(i,j\) hoán đổi, phải cập nhật cả hai ánh xạ:

\[
pos[heap[i]]\leftarrow i,
\qquad
pos[heap[j]]\leftarrow j.
\]

Nhờ vậy, có thể tìm vị trí của một đỉnh trong \(O(1)\), rồi thực hiện sift-up trong \(O(\log V)\).

### Bảng vị trí là một phần của cấu trúc heap

Một heap có hỗ trợ decrease-key hiệu quả trong Dijkstra thường gồm:

- Mảng heap chứa các đỉnh hoặc các mục ưu tiên.
- Khóa ưu tiên tương ứng, thường lấy từ \(dist[v]\).
- Mảng \(pos\) ánh xạ đỉnh đến vị trí.
- Kích thước heap hiện tại.

Nếu quên cập nhật \(pos\) sau một lần hoán đổi, thao tác decrease-key có thể tác động nhầm mục và làm sai kết quả.

## 13. Các thao tác của indexed binary heap

Một indexed binary heap (heap nhị phân có chỉ mục) dùng đỉnh làm định danh của mục và giữ mảng vị trí để truy cập trực tiếp.

### Hoán đổi hai mục

~~~text
SWAP(i, j):
    swap(heap[i], heap[j])
    pos[heap[i]] = i
    pos[heap[j]] = j
~~~

Cập nhật \(pos\) sau khi hoán đổi là bắt buộc.

### Chèn đỉnh

~~~text
INSERT(v):
    heap[size] = v
    pos[v] = size
    size = size + 1
    SIFT_UP(pos[v])
~~~

Đỉnh mới được thêm ở cuối rồi đi lên nếu khóa nhỏ hơn cha.

### Giảm khóa

~~~text
DECREASE_KEY(v, newDistance):
    i = pos[v]
    assert i != NIL
    dist[v] = newDistance
    SIFT_UP(i)
~~~

Nếu dùng \(dist[v]\) làm khóa trong comparator, cập nhật \(dist[v]\) xong phải gọi sift-up ngay để khôi phục thứ tự heap.

### Lấy cực tiểu

~~~text
EXTRACT_MIN():
    u = heap[0]
    SWAP(0, size - 1)
    size = size - 1
    pos[u] = NIL

    if size > 0:
        SIFT_DOWN(0)

    return u
~~~

Trong triển khai thực tế, cần bảo đảm vị trí của phần tử được lấy ra được đánh dấu không còn trong heap, còn mọi mục còn lại có \(pos\) đúng.

## 14. Dijkstra với heap nhị phân và decrease-key

Ta chỉ đưa nguồn vào heap lúc đầu. Một đỉnh khác được chèn vào lần đầu khi nó có nhãn hữu hạn. Nếu tìm được đường đi tốt hơn trong khi đỉnh vẫn nằm trong heap, ta dùng decrease-key thay vì chèn thêm một bản sao.

Mỗi đỉnh chưa chốt có tối đa một mục trong heap. Khi extract-min, đỉnh bị loại khỏi heap và được đánh dấu đã chốt.

### Pseudocode

~~~text
DIJKSTRA_BINARY_HEAP(G, s):
    for each vertex v:
        dist[v] = INF
        parent[v] = NIL
        settled[v] = false
        pos[v] = NIL

    dist[s] = 0
    INSERT(s)

    while heap is not empty:
        u = EXTRACT_MIN()
        settled[u] = true

        for each edge (u, v, w) in Adj[u]:
            if not settled[v]:
                candidate = dist[u] + w

                if candidate < dist[v]:
                    dist[v] = candidate
                    parent[v] = u

                    if pos[v] == NIL:
                        INSERT(v)
                    else:
                        SIFT_UP(pos[v])

    return dist, parent
~~~

Trong pseudocode này, thao tác INSERT và SIFT_UP đọc khóa từ mảng dist. Sau khi cập nhật dist[v], nếu v đã có trong heap, gọi SIFT_UP tại pos[v] chính là decrease-key.

Một cách viết khác là cung cấp hàm DECREASE_KEY(v, candidate) để hàm đó cập nhật dist và điều chỉnh heap trong cùng một thao tác. Điều quan trọng là vị trí của v được truy xuất trực tiếp qua pos[v].

### Không giảm khóa của đỉnh đã chốt

Điều kiện not settled[v] là cần thiết. Với trọng số không âm, khi u được lấy ra với khóa nhỏ nhất, khoảng cách của u đã tối ưu. Không có đường đi về sau nào làm giảm nhãn của đỉnh đã chốt.

Nếu một cài đặt phát hiện cạnh cải thiện khoảng cách đến đỉnh đã chốt, hãy kiểm tra lại điều kiện trọng số, phép cộng, thứ tự xử lý hoặc tính đúng đắn của heap.

## 15. Phân tích thời gian của Dijkstra dùng heap

Với indexed binary heap, mỗi đỉnh được chèn tối đa một lần và được lấy ra tối đa một lần:

- Tối đa \(V\) lần insert.
- Tối đa \(V\) lần extract-min.
- Mỗi cạnh được xét tối đa một lần từ đỉnh đầu cạnh.
- Mỗi lần relax thành công có thể gây một lần decrease-key hoặc một lần insert đầu tiên cho đỉnh mới được phát hiện.

Số lần cập nhật khóa thành công không vượt quá \(E\), vì mỗi lần cập nhật tương ứng với một lần xét cạnh.

Heap có tối đa \(V\) mục, nên insert, extract-min và decrease-key đều tốn \(O(\log V)\).

Tổng chi phí:

\[
O(V\log V)
+
O(V\log V)
+
O(E\log V).
\]

Suy ra:

\[
\boxed{
T_{\mathrm{heap}}=O((V+E)\log V).
}
\]

Nếu bỏ qua phần \(V\) trong đồ thị liên thông có nhiều cạnh, đôi khi biểu thức được viết gọn là \(O(E\log V)\). Dạng \(O((V+E)\log V)\) thể hiện đầy đủ cả chi phí xử lý đỉnh và cạnh, kể cả đồ thị ít cạnh.

### Bộ nhớ

Ngoài danh sách kề \(O(V+E)\), thuật toán dùng:

- \(dist\): \(O(V)\).
- \(parent\): \(O(V)\).
- \(settled\): \(O(V)\).
- \(pos\): \(O(V)\).
- Heap có tối đa \(V\) mục: \(O(V)\).

Bộ nhớ phụ ngoài đồ thị là:

\[
\boxed{O(V).}
\]

Tổng bộ nhớ nếu tính cả danh sách kề là \(O(V+E)\).

## 16. So sánh hai cách cài đặt

| Tiêu chí | Mảng quét tuyến tính | Heap nhị phân có decrease-key |
|---|---:|---:|
| Tìm đỉnh nhỏ nhất | \(O(V)\) | \(O(1)\) đọc gốc |
| Lấy và xóa cực tiểu | \(O(V)\) do quét | \(O(\log V)\) |
| Cập nhật nhãn | \(O(1)\) trong mảng | \(O(\log V)\) với decrease-key |
| Tổng thời gian với danh sách kề | \(O(V^2+E)\) | \(O((V+E)\log V)\) |
| Bộ nhớ phụ | \(O(V)\) | \(O(V)\) |
| Phù hợp thường gặp | Đồ thị dày, cài đặt đơn giản | Đồ thị thưa, cần giảm số lần tìm minimum |

### Đồ thị thưa

Nếu \(E=O(V)\), cách mảng vẫn cần \(O(V^2)\) do quét tìm cực tiểu. Heap nhị phân có thời gian:

\[
O(V\log V).
\]

Với đồ thị thưa đủ lớn, heap thường có lợi hơn về mặt tiệm cận.

### Đồ thị dày

Nếu \(E=\Theta(V^2)\), cách mảng có thời gian:

\[
O(V^2).
\]

Heap nhị phân có thời gian:

\[
O(V^2\log V).
\]

Trong mô hình này, mảng quét tuyến tính có thể tốt hơn. Đặc biệt, nếu đồ thị đã được lưu bằng ma trận kề, mỗi vòng phải quét cả hàng ma trận; dùng heap không loại bỏ được chi phí đó.

### Không có lựa chọn tốt nhất trong mọi trường hợp

Quyết định còn phụ thuộc:

- Mật độ cạnh.
- Cách biểu diễn đồ thị.
- Chi phí truy cập bộ nhớ.
- Hệ số hằng số của heap và mảng.
- Kích thước khóa và chi phí so sánh.
- Yêu cầu về độ đơn giản, khả năng kiểm thử và bảo trì.

Phân tích tiệm cận giúp chọn hướng ban đầu; đo thực nghiệm với dữ liệu đại diện giúp đánh giá hiệu năng thực tế.

## 17. Ví dụ chạy Dijkstra và cập nhật decrease-key

Xét đồ thị có hướng với các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \(s\to a\) | 4 |
| \(s\to b\) | 1 |
| \(b\to a\) | 2 |
| \(b\to c\) | 5 |
| \(a\to c\) | 1 |
| \(a\to d\) | 7 |
| \(c\to d\) | 3 |

Nguồn là \(s\). Ban đầu:

\[
dist[s]=0,\qquad
dist[a]=dist[b]=dist[c]=dist[d]=\infty.
\]

### Bước 1 — Chốt nguồn \(s\)

Lấy \(s\) khỏi heap. Relax hai cạnh:

- \(s\to a\): \(dist[a]=4\).
- \(s\to b\): \(dist[b]=1\).

Heap có các mục ưu tiên \(b:1\), \(a:4\).

### Bước 2 — Chốt \(b\)

Lấy \(b\) vì khóa nhỏ nhất là \(1\). Xét các cạnh:

- \(b\to a\): ứng viên \(1+2=3\), tốt hơn \(4\). Giảm khóa của \(a\) từ \(4\) xuống \(3\).
- \(b\to c\): ứng viên \(1+5=6\), nên \(dist[c]=6\) và chèn \(c\).

Heap hiện có \(a:3\), \(c:6\).

### Bước 3 — Chốt \(a\)

Lấy \(a\) với khoảng cách \(3\). Xét:

- \(a\to c\): ứng viên \(3+1=4\), tốt hơn \(6\). Decrease-key của \(c\) từ \(6\) xuống \(4\).
- \(a\to d\): ứng viên \(3+7=10\), chèn \(d\) với khóa \(10\).

Heap hiện có \(c:4\), \(d:10\).

### Bước 4 — Chốt \(c\)

Lấy \(c\) với khoảng cách \(4\). Xét cạnh:

- \(c\to d\): ứng viên \(4+3=7\), tốt hơn \(10\). Decrease-key của \(d\) từ \(10\) xuống \(7\).

Heap hiện có \(d:7\).

### Bước 5 — Chốt \(d\)

Lấy \(d\) với khoảng cách \(7\). Không có cạnh cải thiện nào.

Kết quả:

| Đỉnh | Khoảng cách từ \(s\) | Predecessor |
|---|---:|---|
| \(s\) | 0 | NIL |
| \(a\) | 3 | \(b\) |
| \(b\) | 1 | \(s\) |
| \(c\) | 4 | \(a\) |
| \(d\) | 7 | \(c\) |

Ví dụ cho thấy decrease-key không chỉ là một chi tiết của heap: nó phản ánh việc một đường đi tốt hơn được phát hiện sau khi một đỉnh đã có mặt trong hàng đợi ưu tiên.

## 18. Khôi phục đường đi bằng predecessor

Dijkstra thường trả về cả mảng khoảng cách và mảng predecessor. Nếu cần đường đi từ \(s\) đến \(t\), bắt đầu từ \(t\), lần ngược:

\[
t,\ parent[t],\ parent[parent[t]],\ldots
\]

cho đến khi gặp \(s\) hoặc NIL. Sau đó đảo ngược dãy đỉnh để nhận đường đi theo chiều từ nguồn đến đích.

### Pseudocode

~~~text
RECONSTRUCT_PATH(parent, s, t):
    if t != s and parent[t] == NIL:
        return NO_PATH

    path = empty list
    v = t

    while v != NIL:
        append v to path
        if v == s:
            break
        v = parent[v]

    if last(path) != s:
        return NO_PATH

    reverse(path)
    return path
~~~

Đường đi đơn trong đồ thị có tối đa \(V-1\) cạnh, nên thời gian khôi phục là \(O(V)\) trong trường hợp tổng quát và tỷ lệ với số đỉnh trên đường đi. Bộ nhớ kết quả là \(O(V)\) trong trường hợp xấu nhất.

Nếu chỉ cần khoảng cách, không nhất thiết phải giữ predecessor. Nếu cần tất cả đường đi hoặc muốn liệt kê mọi đường đi ngắn nhất, bài toán phức tạp hơn: cần lưu các predecessor đồng hạng và xử lý khả năng có nhiều đường đi cùng độ dài.

## 19. Heap có decrease-key và heap dùng mục trùng

Có một biến thể Dijkstra dùng thư viện hàng đợi ưu tiên không hỗ trợ decrease-key. Khi tìm thấy khoảng cách tốt hơn, thay vì tìm và sửa mục cũ, thuật toán chèn một mục mới:

\[
(newDist,v).
\]

Mục cũ vẫn nằm trong heap. Khi lấy ra, nếu khóa của mục không còn bằng \(dist[v]\), ta bỏ qua vì đó là mục lỗi thời.

### Pseudocode biến thể lazy

~~~text
push (0, s)

while heap is not empty:
    (du, u) = extract_min()

    if du != dist[u]:
        continue

    for each edge (u, v, w):
        candidate = du + w

        if candidate < dist[v]:
            dist[v] = candidate
            parent[v] = u
            push (dist[v], v)
~~~

Biến thể này không dùng decrease-key. Mỗi lần relax thành công tạo một mục mới. Số lần chèn có thể lên đến \(O(E)\), vì vậy heap có thể chứa \(O(E)\) mục trong quá trình chạy.

Với đồ thị đơn, \(E=O(V^2)\), nên:

\[
\log E=O(\log V).
\]

Do đó, với đồ thị đơn, một cận thường dùng là \(O((V+E)\log V)\). Với đa đồ thị có số cạnh rất lớn so với \(V^2\), heap có thể chứa \(O(E)\) mục và cần giữ kích thước heap trong phân tích. Một cận tổng quát, kể cả chi phí khởi tạo mảng trạng thái, là \(O(V+(E+1)\log(E+1))\).

### So sánh hai cách

| Đặc điểm | Indexed heap có decrease-key | Heap lazy có mục trùng |
|---|---|---|
| Một mục cho mỗi đỉnh đang chờ | Có | Không nhất thiết |
| Cần mảng vị trí \(pos\) | Có | Không |
| Cập nhật nhãn tốt hơn | Sửa mục cũ | Chèn mục mới |
| Mục lỗi thời | Không tạo từ decrease-key | Bỏ qua khi extract-min |
| Kích thước heap | \(O(V)\) | Có thể \(O(E)\) |
| Cài đặt | Cần quản lý vị trí và hoán đổi | Thường đơn giản hơn nếu thư viện có sẵn |

Hai cách đều có thể đúng. Khi báo cáo độ phức tạp, phải nói rõ đang dùng heap có decrease-key hay heap lazy, không trộn các thao tác của hai mô hình.

## 20. Những trường hợp biên và lỗi triển khai

### Đỉnh không thể tới

Nếu heap rỗng hoặc đỉnh có nhãn nhỏ nhất còn lại là \(+\infty\), dừng thuật toán. Các đỉnh chưa được chốt còn lại không thể tới từ nguồn; khoảng cách của chúng giữ nguyên \(+\infty\).

### Trọng số bằng không

Cạnh trọng số \(0\) hợp lệ. Thuật toán vẫn đúng vì điều kiện cần là trọng số không âm, không phải dương.

### Cạnh song song

Nếu có nhiều cạnh từ \(u\) đến \(v\), có thể relax từng cạnh. Một cạnh có trọng số nhỏ hơn có thể cải thiện nhãn. Nếu muốn, có thể tiền xử lý để giữ cạnh nhỏ nhất giữa mỗi cặp đỉnh, nhưng việc này không bắt buộc.

### Cạnh tự nối

Với cạnh \((u,u)\) trọng số không âm, ứng viên \(dist[u]+w\) không nhỏ hơn \(dist[u]\), nên không cải thiện nhãn.

### Nhiều đường đi cùng độ dài

Dùng điều kiện cải thiện nghiêm ngặt \(<\) sẽ giữ predecessor đầu tiên tìm được. Nếu muốn lưu mọi đường đi ngắn nhất, phải xử lý trường hợp bằng nhau riêng và cẩn thận với chu trình trọng số \(0\).

### Tràn số

Nếu dùng số nguyên có giới hạn, phép tính \(dist[u]+w\) có thể tràn. Cần chọn kiểu đủ rộng hoặc kiểm tra trước khi cộng. Giá trị INF cũng phải được chọn sao cho phép cộng không gây tràn.

### So sánh số thực

Với trọng số số thực, sai số biểu diễn có thể ảnh hưởng so sánh. Phải xác định mô hình số học và quy tắc so sánh phù hợp. Không nên tự ý thêm epsilon mà không phân tích ảnh hưởng đến tính đúng đắn.

### Cập nhật heap nhưng quên mảng vị trí

Nếu swap hai mục mà không cập nhật \(pos\), lần decrease-key sau có thể nhắm sai đỉnh. Đây là lỗi cài đặt phổ biến của indexed heap.

### Cập nhật khoảng cách nhưng không điều chỉnh heap

Nếu giảm \(dist[v]\) nhưng không sift-up, phần tử có thể nằm dưới một cha có khóa lớn hơn. Lần extract-min tiếp theo có thể trả về sai đỉnh.

### Không bỏ qua mục lỗi thời trong heap lazy

Nếu dùng heap cho phép mục trùng mà không kiểm tra khóa đã lấy ra với \(dist[u]\), một đỉnh có thể bị xử lý lặp với khoảng cách cũ, làm tăng công việc và có thể gây nhầm lẫn trong cập nhật.

## 21. Khi nào Dijkstra không phù hợp?

Dijkstra không giải quyết đúng bài toán đường đi ngắn nhất khi có cạnh âm. Ví dụ:

\[
s\to a:2,\qquad s\to b:5,\qquad b\to a:-10.
\]

Dijkstra có thể chốt \(a\) với khoảng cách \(2\) trước khi xử lý \(b\), nhưng đường đi \(s\to b\to a\) có tổng trọng số \(-5\). Khoảng cách đã chốt bị sai.

Một số hướng lựa chọn thuật toán:

- **BFS:** phù hợp khi mọi cạnh có cùng trọng số, chẳng hạn trọng số \(1\).
- **0–1 BFS:** phù hợp khi trọng số cạnh chỉ là \(0\) hoặc \(1\).
- **Dijkstra:** phù hợp khi mọi trọng số không âm.
- **Bellman–Ford:** xử lý cạnh âm và có thể phát hiện chu trình âm có thể đạt tới từ nguồn.
- **Floyd–Warshall:** giải bài toán đường đi ngắn nhất giữa mọi cặp đỉnh trong đồ thị có số đỉnh vừa phải, với chi phí \(O(V^3)\).

Việc chọn thuật toán phải dựa trên điều kiện trọng số, số nguồn cần truy vấn và kích thước đồ thị.

## 22. Quy trình phân tích Dijkstra

Khi đọc hoặc thiết kế một cài đặt Dijkstra, hãy thực hiện các bước:

1. **Kiểm tra điều kiện trọng số:** mọi cạnh phải không âm.
2. **Xác định biểu diễn đồ thị:** danh sách kề hay ma trận kề.
3. **Xác định trạng thái:** mảng dist, parent và settled.
4. **Xác định cấu trúc chọn minimum:** quét mảng, indexed binary heap hoặc heap lazy.
5. **Mô tả relax:** điều kiện cải thiện và cập nhật predecessor.
6. **Nếu dùng decrease-key:** xác định cách tìm vị trí đỉnh trong heap và cách cập nhật sau mỗi swap.
7. **Đếm thao tác:** số lần chốt đỉnh, số cạnh được xét, số lần insert, extract-min và decrease-key.
8. **Tính thời gian:** dùng chi phí từng thao tác và tổng số lần gọi.
9. **Tính bộ nhớ:** tính cả đồ thị, heap, mảng vị trí và các mảng trạng thái.
10. **Xét mật độ:** so sánh \(O(V^2+E)\) với \(O((V+E)\log V)\).
11. **Kiểm tra trường hợp biên:** đỉnh không tới được, trọng số 0, số âm, tràn số và nhiều đường đi đồng hạng.
12. **Nêu biến thể:** heap có decrease-key hay heap lazy có mục trùng.

### Mẫu báo cáo phân tích

“Đồ thị có \(V\) đỉnh và \(E\) cạnh, được lưu bằng danh sách kề. Dijkstra dùng indexed binary min-heap, mỗi đỉnh đang chờ có tối đa một mục và mảng pos ánh xạ đỉnh đến vị trí trong heap. Có tối đa \(V\) lần insert, \(V\) lần extract-min và \(O(E)\) lần cập nhật khóa thành công. Mỗi thao tác heap tốn \(O(\log V)\), còn mỗi cạnh được relax trong \(O(1)\) ngoài thao tác heap. Vì vậy thời gian là \(O((V+E)\log V)\), bộ nhớ phụ ngoài đồ thị là \(O(V)\). Kết luận giả định mọi trọng số không âm.”

## 23. Những lỗi thường gặp

**Dùng Dijkstra với cạnh âm.** Khi đó một đỉnh đã chốt có thể còn được cải thiện, phá vỡ lập luận tham lam.

**Nhầm nhãn tạm thời với khoảng cách tối ưu.** Chỉ khi lấy đỉnh có nhãn nhỏ nhất khỏi hàng đợi ưu tiên và chốt nó, ta mới biết khoảng cách đã tối ưu dưới điều kiện trọng số không âm.

**Bỏ qua chi phí tìm cực tiểu của mảng.** Quét \(V\) đỉnh ở mỗi vòng tạo chi phí \(O(V^2)\), kể cả khi đồ thị rất thưa.

**Cho rằng heap luôn nhanh hơn.** Heap cải thiện việc chọn minimum nhưng thêm chi phí \(O(\log V)\) cho cập nhật. Với đồ thị dày, mảng quét có thể có cận tốt hơn.

**Không duy trì pos.** Nếu tìm vị trí một đỉnh bằng quét heap, decrease-key có thể tốn \(O(V)\) và làm mất lợi ích của heap.

**Không cập nhật pos sau swap.** Mảng vị trí phải luôn phản ánh vị trí hiện tại của từng đỉnh.

**Giảm khóa nhưng không sift-up.** Tính chất min-heap có thể bị phá vỡ, khiến extract-min sai.

**Đếm số lần decrease-key không đúng.** Mỗi cạnh được xét tối đa một lần; số lần relax thành công không vượt quá \(E\), không phải \(V\) trong mọi đồ thị.

**Dùng công thức heap decrease-key cho heap lazy.** Heap lazy có thể chứa nhiều mục cho cùng một đỉnh và cần bỏ qua mục lỗi thời; kích thước heap không nhất thiết là \(O(V)\).

**Bỏ qua cách biểu diễn đồ thị.** Heap với ma trận kề vẫn phải quét hàng ma trận; muốn đạt cận \(O((V+E)\log V)\), thường dùng danh sách kề.

**Không xử lý INF và tràn số.** Phép cộng khoảng cách vô hạn với trọng số có thể gây tràn nếu không chọn kiểu và quy ước an toàn.

**Quên predecessor khi cần đường đi.** Mảng dist chỉ cho biết độ dài; muốn khôi phục đường đi phải lưu parent hoặc thông tin tương đương.

## 24. Bài tập tự kiểm tra

### Bài 1 — Điều kiện áp dụng

Dijkstra có dùng được khi đồ thị có cạnh trọng số \(0\) không? Có dùng được khi có cạnh trọng số \(-1\) không?

**Đáp án:** Trọng số \(0\) hợp lệ vì Dijkstra yêu cầu trọng số không âm. Cạnh \(-1\) vi phạm điều kiện và có thể làm kết quả sai.

### Bài 2 — Mảng và danh sách kề

Dijkstra dùng mảng quét tuyến tính với danh sách kề có thời gian bao nhiêu?

**Đáp án:** \(O(V^2+E)\): tìm minimum tối đa \(V\) lần, mỗi lần quét \(V\) đỉnh; tổng số cạnh được relax là \(O(E)\).

### Bài 3 — Heap nhị phân

Một heap có \(N\) mục. insert, extract-min và decrease-key có thời gian bao nhiêu?

**Đáp án:** Mỗi thao tác \(O(\log N)\), vì heap có chiều cao \(O(\log N)\). find-min chỉ đọc gốc nên \(O(1)\).

### Bài 4 — Vai trò của pos

Vì sao indexed heap cần mảng pos?

**Đáp án:** Để tìm vị trí hiện tại của đỉnh trong heap trong \(O(1)\). Nếu không có pos, phải quét heap để tìm đỉnh trước khi decrease-key.

### Bài 5 — Cập nhật vị trí

Khi hoán đổi heap[i] và heap[j], phải cập nhật những mục nào trong mảng pos?

**Đáp án:** Cập nhật pos[heap[i]]=i và pos[heap[j]]=j sau khi hoán đổi.

### Bài 6 — Số lần thao tác

Với indexed binary heap, có tối đa bao nhiêu lần insert, extract-min và decrease-key trong Dijkstra?

**Đáp án:** Tối đa \(V\) insert, \(V\) extract-min và \(O(E)\) decrease-key hoặc cập nhật khóa thành công, vì mỗi lần tương ứng với một lần relax cạnh thành công.

### Bài 7 — Độ phức tạp heap

Suy ra thời gian Dijkstra với danh sách kề và indexed binary heap.

**Đáp án:** \(O((V+E)\log V)\), vì có \(O(V+E)\) thao tác heap, mỗi thao tác tốn \(O(\log V)\), cộng chi phí duyệt cạnh.

### Bài 8 — Đồ thị dày

Nếu \(E=\Theta(V^2)\), so sánh cận thời gian của cách mảng và heap nhị phân.

**Đáp án:** Cách mảng là \(O(V^2)\); heap nhị phân là \(O(V^2\log V)\). Mảng quét có thể tốt hơn về cận tiệm cận trong đồ thị dày.

### Bài 9 — Heap lazy

Nếu thư viện heap không hỗ trợ decrease-key, có thể cập nhật khoảng cách thế nào?

**Đáp án:** Chèn một mục mới với khóa nhỏ hơn. Khi extract-min, bỏ qua mục nếu khóa của nó không còn bằng dist[v]. Heap có thể chứa nhiều mục trùng cho một đỉnh.

### Bài 10 — Khôi phục đường đi

Muốn khôi phục đường đi từ nguồn \(s\) đến đích \(t\), cần lưu gì và thực hiện thế nào?

**Đáp án:** Lưu parent[v] khi relax thành công. Bắt đầu ở \(t\), lần ngược parent đến \(s\), rồi đảo thứ tự. Nếu \(t\) không tới được thì trả về không có đường đi.

## 25. Tiêu chí hoàn thành bài học

Bạn đã nắm được Dijkstra với mảng, heap nhị phân và decrease-key khi có thể:

- Nêu rõ điều kiện mọi trọng số cạnh không âm.
- Phân biệt nhãn tạm thời và khoảng cách đã chốt.
- Mô tả thao tác relax và cập nhật predecessor.
- Giải thích vì sao chọn đỉnh chưa chốt có nhãn nhỏ nhất là đúng.
- Cài đặt cách tìm minimum bằng quét mảng.
- Suy ra \(O(V^2+E)\) với danh sách kề và \(O(V^2)\) với ma trận kề.
- Mô tả min-heap nhị phân được lưu trong mảng.
- Giải thích insert, extract-min và decrease-key.
- Duy trì mảng pos nhất quán sau mỗi lần hoán đổi.
- Suy ra \(O((V+E)\log V)\) cho indexed binary heap.
- Phân biệt indexed heap với heap lazy có mục trùng.
- Chọn cấu trúc dữ liệu dựa trên mật độ đồ thị và biểu diễn đầu vào.
- Khôi phục đường đi bằng mảng parent.
- Nhận diện lỗi do cạnh âm, tràn số, INF hoặc cập nhật heap sai.

Dijkstra kết hợp một chiến lược tham lam với cấu trúc hàng đợi ưu tiên. Mảng quét tuyến tính có chi phí chọn đỉnh nhỏ nhất \(O(V)\) mỗi lượt, phù hợp với đồ thị dày và cài đặt đơn giản. Heap nhị phân giảm chi phí lấy cực tiểu và cập nhật nhãn xuống \(O(\log V)\); để decrease-key hiệu quả, cần ánh xạ từ mỗi đỉnh đến vị trí hiện tại trong heap và cập nhật ánh xạ sau mọi lần hoán đổi. Khi giữ rõ điều kiện trọng số không âm, biểu diễn đồ thị và loại heap đang dùng, ta có thể chứng minh tính đúng đắn và phân tích chính xác thời gian, bộ nhớ của từng biến thể.
