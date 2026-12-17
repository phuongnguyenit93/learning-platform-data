# Sử dụng DFS cho cấu trúc liên thông và quan hệ tổ tiên

DFS, hay duyệt theo chiều sâu, đi sâu theo một nhánh trước khi quay lại xử lý những nhánh còn lại. Ngoài việc đánh dấu các đỉnh tới được, quá trình đi vào và rời khỏi một đỉnh tạo ra một cấu trúc cây: đỉnh nào phát hiện đỉnh nào, nhánh nào đã hoàn tất, và những đỉnh nào nằm trong cùng một cây con.

Với đồ thị vô hướng, chạy DFS từ mỗi đỉnh chưa thăm cho ta các thành phần liên thông. Trong mỗi thành phần, các cạnh dùng để phát hiện đỉnh mới tạo một cây DFS. Nếu đánh số đỉnh theo thứ tự đi vào, toàn bộ cây con của một đỉnh chiếm một đoạn liên tiếp. Từ đó, kiểm tra tổ tiên có thể thực hiện bằng vài phép so sánh thay vì lần theo cha.

Bài học xây dựng hai kết quả ấy trên cùng một lần duyệt, cung cấp chương trình C++17 dùng ngăn xếp để xử lý đồ thị lớn, rồi phân tích các giới hạn khi đồ thị có hướng, có chu trình hoặc cần đường đi ngắn nhất. Các ca kiểm thử được chọn để kiểm tra cả nhãn thành phần và thời điểm kết thúc nhánh.

## 1. Xác định đúng câu hỏi

Gọi n là số đỉnh, m là số cạnh. Bên trong chương trình, đỉnh được đánh số từ 0 đến n−1.

Có ba câu hỏi khác nhau:

| Câu hỏi | Ý nghĩa |
|---|---|
| v có tới được từ u không? | Có một đường đi phù hợp hướng cạnh từ u đến v |
| u và v cùng thành phần liên thông không? | Với đồ thị vô hướng, có đường đi giữa hai đỉnh |
| u có là tổ tiên của v không? | u nằm trên đường từ gốc tới v trong một cây có gốc đã xác định |

Trên một cây có gốc, quan hệ tổ tiên có ý nghĩa trực tiếp. Trên đồ thị tổng quát, cần nói rõ đang xét cây DFS nào, vì đồ thị có thể có nhiều đường đi và không có một quan hệ cha–con duy nhất.

Ví dụ đồ thị vô hướng:

~~~text
0 -- 1
|    |
2 -- 3
~~~

Mọi cặp đỉnh đều có đường đi giữa nhau. Nhưng sau khi chọn gốc và thứ tự duyệt, quan hệ tổ tiên chỉ là quan hệ trong cây DFS được tạo ra. Việc 2 có đi tới 1 trong đồ thị không có nghĩa 2 phải là tổ tiên của 1 trong mọi cây DFS.

Trong bài, “tổ tiên” tính cả chính đỉnh ấy:

~~~text
u là tổ tiên của u
~~~

Nếu cần tổ tiên thực sự, thêm điều kiện u ≠ v. Quy ước này phải được chốt trước khi viết hàm hoặc trả lời truy vấn.

## 2. Cơ chế đi sâu và quay lui

### 2.1. DFS đệ quy cơ bản

Trên danh sách kề adj, một mẫu tối thiểu:

~~~cpp
void dfs(int u) {
    visited[u] = true;

    for (int v : adj[u]) {
        if (!visited[v]) {
            parent[v] = u;
            dfs(v);
        }
    }
}
~~~

Sau khi gọi dfs(v), chương trình xử lý xong toàn bộ phần tìm kiếm bắt đầu từ v rồi mới quay lại xét hàng xóm tiếp theo của u. Đây là điểm quan trọng tạo các khoảng cây con liên tiếp.

Nếu đồ thị có chu trình, visited ngăn việc gọi lại vô hạn qua các cạnh đã tới đỉnh cũ.

Không chỉ kiểm tra v khác cha khi đầu vào là đồ thị tổng quát. Điều kiện tránh cha là đủ trong một cây hợp lệ, nhưng một chu trình dài hơn hai đỉnh vẫn có thể quay về một đỉnh đã đi qua.

### 2.2. Lúc vào và lúc rời đỉnh

Có hai thời điểm có ý nghĩa:

~~~text
enter(u): ngay khi u được phát hiện lần đầu
exit(u): sau khi đã xử lý xong mọi hàng xóm của u
~~~

Ở enter, có thể:

- Đánh dấu đã thăm.
- Gán cha và độ sâu đã xác định từ cạnh phát hiện.
- Gán thứ tự đi vào.
- Thêm u vào danh sách thứ tự trước.

Ở exit, có thể:

- Ghi biên kết thúc cây con.
- Hoàn tất kết quả phụ thuộc các con.
- Thêm u vào danh sách thứ tự sau.

Không đặt thao tác exit ngay sau khi chỉ đưa các hàng xóm vào một ngăn xếp chung. Chúng có thể chưa được xử lý, nên nhánh của u chưa kết thúc.

Các thời điểm vào–ra, cây DFS và cách phân biệt trạng thái đỉnh được trình bày trong [cp-algorithms: Depth First Search](https://cp-algorithms.com/graph/depth-first-search.html). Phần tiếp theo dùng một quy ước đánh số cụ thể để biến cây con thành đoạn nửa mở.

### 2.3. Ba trạng thái khi cần biết nhánh đang hoạt động

Một mảng boolean đủ để tránh thăm lại và tìm thành phần. Nếu cần phân biệt đỉnh đang ở trên nhánh hiện tại với đỉnh đã hoàn tất, dùng:

~~~text
color[u] = 0: chưa phát hiện
color[u] = 1: đang xử lý, đã vào nhưng chưa rời
color[u] = 2: đã hoàn tất
~~~

Trong DFS đệ quy đúng nghĩa, các đỉnh màu 1 tạo thành đường cha–con từ gốc của lượt duyệt đến đỉnh đang xử lý.

Đỉnh “đã thăm” có thể màu 1 hoặc màu 2. Hai trạng thái này không giống nhau khi phân tích cạnh hoặc xây thứ tự kết thúc.

## 3. Tìm thành phần liên thông của đồ thị vô hướng

### 3.1. Một DFS chỉ bao phủ thành phần của nguồn

Bắt đầu từ s, mỗi bước DFS đi qua một cạnh thật. Vì vậy, mọi đỉnh được phát hiện đều có đường đi từ s.

Ngược lại, nếu có một đỉnh v nối được với s mà vẫn chưa được thăm sau khi dfs(s) kết thúc, xét một đường từ s tới v. Trên đường ấy phải có cạnh từ một đỉnh đã thăm tới đỉnh chưa thăm đầu tiên. DFS đã xét danh sách kề của đỉnh đã thăm, nên nó phải phát hiện đỉnh kế tiếp. Điều này mâu thuẫn.

Do đó, dfs(s) thăm đúng thành phần liên thông chứa s trong đồ thị vô hướng.

### 3.2. Vòng ngoài tạo nhãn thành phần

~~~text
componentCount = 0

với mỗi đỉnh s:
    nếu s chưa thăm:
        DFS từ s
        gán mọi đỉnh mới tìm được component = componentCount
        componentCount += 1
~~~

Không xóa visited sau mỗi lượt. Những đỉnh đã tìm được không cần bắt đầu một cây mới.

Sau khi tiền xử lý:

~~~text
u và v liên thông
<=> component[u] == component[v]
~~~

Mỗi truy vấn cặp tốn O(1). Nhãn số cụ thể của một thành phần có thể đổi nếu đổi thứ tự chọn gốc, nhưng cách phân hoạch thành các nhóm không đổi.

Việc chạy DFS từ các đỉnh chưa thăm để tìm mọi thành phần vô hướng được trình bày trong [cp-algorithms: Finding Connected Components](https://cp-algorithms.com/graph/search-for-connected-components.html). Cận thời gian dựa trên việc mỗi đỉnh được phát hiện một lần và mỗi bản ghi kề được xét một lần.

### 3.3. Đỉnh cô lập

Một đỉnh không có cạnh vẫn tạo một thành phần gồm chính nó. Nếu n = 5, m = 0 thì có 5 thành phần, không phải 0.

Vòng ngoài phải đi qua toàn bộ tập đỉnh đã cho, không chỉ các đỉnh có mặt trong danh sách cạnh.

Nếu bài chỉ yêu cầu kiểm tra đồ thị có liên thông không với n ≥ 1, có thể kiểm tra số thành phần bằng 1 hoặc số đỉnh tới được từ một nguồn bằng n. Chương trình trong bài xử lý n ≥ 1 để quy ước gốc và truy vấn luôn rõ ràng.

### 3.4. Cây DFS và rừng DFS

Khi v được phát hiện lần đầu từ u:

~~~text
parent[v] = u
~~~

Cạnh này là cạnh cây. Một đỉnh không phải gốc có đúng một cha, vì chỉ lần phát hiện đầu tiên gán cha.

Trong một thành phần có s đỉnh, có s−1 cạnh phát hiện đỉnh mới. Các cạnh ấy nối mọi đỉnh với gốc và không tạo chu trình cha, nên tạo thành một cây bao trùm của thành phần.

Nếu đồ thị có c thành phần, các cây ghép lại thành rừng DFS với:

~~~text
số cạnh cây = n - c
~~~

Đồ thị gốc có thể có nhiều cạnh hơn. Không xóa các cạnh ngoài cây rồi coi chúng không ảnh hưởng bài toán; cây DFS chỉ là một cấu trúc được trích ra để phục vụ suy luận.

## 4. Cha, độ sâu và ý nghĩa của gốc

Gốc mỗi cây DFS được đặt:

~~~text
parent[root] = -1
depth[root] = 0
~~~

Khi phát hiện v từ u:

~~~text
parent[v] = u
depth[v] = depth[u] + 1
~~~

depth[v] là số cạnh từ gốc tới v trong cây DFS. Trên đồ thị có chu trình, nó không nhất thiết là khoảng cách ngắn nhất trong đồ thị.

Ví dụ các cạnh vô hướng được duyệt theo thứ tự:

~~~text
0-1
1-2
2-3
0-3
~~~

DFS có thể đi 0→1→2→3:

~~~text
depth[3] = 3
~~~

Nhưng đồ thị có cạnh 0–3, nên khoảng cách ngắn nhất là 1.

Trên một cây, đường giữa hai đỉnh là duy nhất. Khi DFS từ gốc, depth lúc đó đúng bằng khoảng cách theo số cạnh từ gốc, vì không có đường khác để so sánh.

### 4.1. Gốc thay đổi thì tổ tiên có thể thay đổi

Với đường 0–1–2:

- Gốc 0: 0 là tổ tiên của 1 và 2.
- Gốc 2: 2 là tổ tiên của 1 và 0.

Thành phần liên thông không đổi, nhưng parent, depth và các khoảng cây con đổi.

Nếu đề cho một gốc cụ thể, phải bắt đầu ở gốc ấy cho thành phần tương ứng. Không thay bằng đỉnh nhỏ nhất chỉ vì vòng for quen dùng bắt đầu từ 0.

Trên đồ thị có chu trình, ngay cả khi giữ gốc, đổi thứ tự hàng xóm cũng có thể đổi cây DFS. Trong một cây có gốc cố định, quan hệ tổ tiên không phụ thuộc thứ tự duyệt các con, dù thứ tự tin có thể thay đổi.

## 5. Đánh số theo thứ tự đi vào

Dùng một bộ đếm timer, ban đầu bằng 0. Chỉ tăng timer khi phát hiện đỉnh mới.

Khi vào u:

~~~text
tin[u] = timer
order.push_back(u)
timer += 1
~~~

Khi rời u, sau khi mọi con DFS đã hoàn tất:

~~~text
tout[u] = timer
~~~

Không tăng timer ở exit trong quy ước này.

Vì có n lần phát hiện, order dài n và timer cuối cùng bằng n. Các tin là những chỉ số khác nhau trong [0, n).

### 5.1. Cây con là đoạn [tin[u], tout[u])

Khi đang xử lý u, DFS đi sâu vào từng con và hoàn tất con ấy trước khi chuyển sang con tiếp theo. Mọi đỉnh mới phát hiện trong khoảng thời gian này thuộc cây con DFS của u.

DFS không rời u để bắt đầu một nhánh không nằm dưới u trước khi exit(u). Vì vậy:

~~~text
các đỉnh trong cây con của u
= order[tin[u] .. tout[u])
~~~

Độ dài đoạn là số đỉnh trong cây con:

~~~text
subtreeSize[u] = tout[u] - tin[u]
~~~

Quy ước cây con gồm cả u, nên subtreeSize[u] luôn ít nhất 1.

### 5.2. Lá và những biên bằng nhau

Nếu u là lá của cây DFS:

~~~text
tout[u] = tin[u] + 1
~~~

Một đỉnh cha và đứa con được hoàn tất cuối cùng có thể có cùng tout. Chẳng hạn một dây gốc 0:

~~~text
order = [0, 1, 2]

tin  = [0, 1, 2]
tout = [3, 3, 3]
~~~

Điều này hoàn toàn hợp lệ. tout trong quy ước này là biên phải, không phải một mã sự kiện thoát duy nhất.

Không yêu cầu tout[parent] > tout[child] với dấu lớn hơn nghiêm ngặt. Quan hệ đúng là:

~~~text
tout[child] <= tout[parent]
~~~

Cũng không truy cập order[tout[u]] như thể đó là vị trí chứa u lúc thoát. tout[u] có thể bằng n và nằm ngay sau phần tử cuối.

### 5.3. Những khoảng của rừng không chồng chéo tùy ý

Hai cây con DFS bất kỳ:

- Một khoảng chứa khoảng kia nếu một đỉnh là tổ tiên của đỉnh còn lại.
- Hoặc hai khoảng rời nhau nếu không có quan hệ tổ tiên.

Không có hai cây con giao một phần mà không chứa nhau. Đây là tính lồng nhau của các nhánh DFS.

Các cây của các thành phần được duyệt nối tiếp bằng cùng timer. Vì vậy, khoảng của hai gốc thành phần khác nhau rời nhau trong order.

Giữ timer toàn cục giúp các đoạn thuộc cùng một hệ tọa độ [0, n). Nếu tự đặt lại timer về 0 ở mỗi thành phần, cần lưu thêm thứ tự cục bộ hoặc luôn kiểm tra thành phần trước khi so sánh.

## 6. Kiểm tra tổ tiên bằng thời điểm

Với mọi đỉnh đã được duyệt, u là tổ tiên của v trong rừng DFS khi:

~~~text
component[u] == component[v]
và
tin[u] <= tin[v] < tout[u]
~~~

Vì tin[v] là vị trí của v trong order, điều kiện nói chính xác v thuộc đoạn cây con của u.

Một cách viết tương đương:

~~~text
component[u] == component[v]
và tin[u] <= tin[v]
và tout[v] <= tout[u]
~~~

Công thức điểm thuộc đoạn thường gọn hơn khi chỉ cần kiểm tra một đỉnh.

Tổ tiên thực sự:

~~~text
u != v && isAncestor(u, v)
~~~

Không dùng:

~~~text
tin[u] <= tin[v]
~~~

một mình. Nó chỉ nói u được phát hiện trước v; u có thể đã rời nhánh từ lâu trước khi v được phát hiện ở nhánh khác.

### 6.1. Đừng trộn hai quy ước thời gian

Một quy ước khác tăng đồng hồ ở cả enter và exit:

~~~text
enter[u] = eventTimer++
...
leave[u] = eventTimer++
~~~

Khi đó có 2n sự kiện khác nhau. Kiểm tra tổ tiên có thể dùng:

~~~text
enter[u] <= enter[v]
và leave[v] <= leave[u]
~~~

Nhưng leave[u]−enter[u] không phải kích thước cây con theo công thức tout−tin của quy ước chỉ tăng ở enter.

Bảng phân biệt:

| Dữ liệu | Chỉ tăng khi vào | Tăng ở cả vào và ra |
|---|---|---|
| Số lần tăng đồng hồ | n | 2n |
| Thứ tự đỉnh duy nhất | order có n phần tử | Cần một dữ liệu riêng nếu muốn flatten n đỉnh |
| Kích thước cây con | tout[u]−tin[u] | Không lấy trực tiếp hiệu hai sự kiện |
| tout của nhiều đỉnh có thể bằng nhau | Có | Mốc sự kiện thoát là khác nhau |

Cách dùng thời điểm vào–ra để kiểm tra tổ tiên cũng xuất hiện trong [cp-algorithms: Lowest Common Ancestor — Binary Lifting](https://cp-algorithms.com/graph/lca_binary_lifting.html). Khi dùng một mẫu code, phải theo đúng định nghĩa timer của mẫu ấy, không lấy công thức kích thước từ một quy ước khác.

### 6.2. Tổ tiên không phải quan hệ đi tới tổng quát

Nếu u là tổ tiên của v, đi theo các cạnh cây từ u xuống v cho một đường đi thật trong đồ thị. Nhưng nếu u không là tổ tiên của v, chúng vẫn có thể nối được bằng các cạnh khác hoặc qua tổ tiên chung.

Trong đồ thị vô hướng, chỉ cần cùng component là có đường đi; quan hệ ancestor quá chặt để thay thế kiểm tra liên thông.

Trong đồ thị có hướng, một đường u→v có thể là cạnh không thuộc cây DFS. Ví dụ:

~~~text
0 -> 1
0 -> 2
2 -> 1
~~~

Nếu DFS từ 0 duyệt 1 trước rồi 2, hai đỉnh 1 và 2 là hai nhánh con của 0. Có đường 2→1 nhưng 2 không là tổ tiên của 1.

Do đó, trả NO cho isAncestor(2, 1) không chứng minh không có đường đi.

## 7. Ví dụ xuyên suốt: thành phần và khoảng cây con

Dùng nhãn từ 1 đến 8 để dễ đối chiếu với đầu vào chương trình. Đồ thị vô hướng có các cạnh theo thứ tự:

~~~text
1-2
1-3
2-4
2-5
3-5
6-7
~~~

Đỉnh 8 cô lập. Chọn gốc ưu tiên 1 và duyệt mỗi danh sách kề theo thứ tự thêm cạnh.

DFS đi:

~~~text
vào 1
  vào 2
    vào 4
    rời 4
    vào 5
      vào 3
      rời 3
    rời 5
  rời 2
rời 1

vào 6
  vào 7
  rời 7
rời 6

vào 8
rời 8
~~~

Tại 3, cạnh về 1 dẫn đến đỉnh đã phát hiện, nên không tạo một lần gọi DFS mới.

Rừng DFS có các cạnh cha:

~~~text
1 -> 2
2 -> 4
2 -> 5
5 -> 3

6 -> 7

8 là một gốc riêng
~~~

Thứ tự đi vào:

~~~text
order = [1, 2, 4, 5, 3, 6, 7, 8]
~~~

Các chỉ số trong bảng vẫn tính từ 0:

| Đỉnh | Thành phần | Cha | depth | tin | tout | Kích thước cây con |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | Không có | 0 | 0 | 5 | 5 |
| 2 | 0 | 1 | 1 | 1 | 5 | 4 |
| 3 | 0 | 5 | 3 | 4 | 5 | 1 |
| 4 | 0 | 2 | 2 | 2 | 3 | 1 |
| 5 | 0 | 2 | 2 | 3 | 5 | 2 |
| 6 | 1 | Không có | 0 | 5 | 7 | 2 |
| 7 | 1 | 6 | 1 | 6 | 7 | 1 |
| 8 | 2 | Không có | 0 | 7 | 8 | 1 |

Ví dụ truy vấn:

~~~text
2 là tổ tiên của 3:
    1 <= 4 < 5 -> đúng

3 là tổ tiên của 5:
    4 <= 3 -> sai

5 là tổ tiên của chính 5:
    3 <= 3 < 5 -> đúng

4 và 3 liên thông:
    component cùng bằng 0 -> đúng

4 và 6 liên thông:
    component khác nhau -> sai
~~~

Dù đồ thị có cạnh trực tiếp 1–3, cha của 3 lại là 5 do thứ tự DFS. depth[3] bằng 3, trong khi đường ngắn nhất từ 1 tới 3 chỉ có 1 cạnh.

## 8. DFS lặp cần giữ trạng thái của lời gọi

### 8.1. Vì sao cần chú ý ngăn xếp gọi hàm?

Một đồ thị dạng dây có thể tạo chuỗi gọi đệ quy dài n. Với n tới 200 000, độ sâu này có thể vượt ngăn xếp gọi hàm của môi trường chấm.

Chuyển sang DFS lặp giúp đặt trạng thái trong một vector cấp phát động. Bộ nhớ vẫn O(n), nhưng không phụ thuộc việc môi trường cho phép bao nhiêu lời gọi hàm lồng nhau.

Đây là một quyết định triển khai theo ràng buộc. DFS đệ quy ngắn và dễ đọc khi độ sâu đã được bảo đảm đủ nhỏ.

### 8.2. Khung gọi lưu gì?

Để mô phỏng DFS đệ quy, mỗi khung cần:

~~~text
u: đỉnh đang xử lý
nextIndex: vị trí hàng xóm tiếp theo chưa xét trong adj[u]
~~~

Đỉnh trên cùng ngăn xếp là lời gọi đang hoạt động.

Mỗi bước:

1. Nếu mọi hàng xóm đã xét, ghi tout[u], đánh dấu hoàn tất và bỏ khung.
2. Nếu còn hàng xóm, lấy đúng một bản ghi và tăng nextIndex.
3. Nếu đầu kia chưa được phát hiện, gán thông tin cho nó rồi đẩy một khung con.
4. Nếu đầu kia đã được phát hiện, tiếp tục xét hàng xóm kế tiếp.

Khi một khung con còn trên ngăn xếp, khung cha nằm yên và chờ. Điều này bảo toàn thời điểm exit như đệ quy.

### 8.3. Chỉ đẩy mọi hàng xóm chưa đủ cho cùng mục đích

Một mẫu stack đơn giản có thể đánh dấu mọi hàng xóm ngay khi đẩy chúng, rồi xử lý theo thứ tự LIFO. Mẫu ấy có thể tìm đúng tập đỉnh tới được, nhưng cây phát hiện không nhất thiết là cây của DFS đệ quy theo danh sách kề.

Ví dụ tam giác 0–1–2–0. Nếu lúc xử lý 0 đánh dấu cả 1 và 2 rồi đẩy cả hai, chúng có thể cùng nhận cha 0. Trong DFS đệ quy bắt đầu đi qua 1, cạnh 1–2 sẽ phát hiện 2 trước khi quay về 0, nên 2 là con của 1.

Một cây bất kỳ vẫn có quan hệ tổ tiên riêng nếu được duyệt đúng, nhưng không thể áp mọi tính chất cạnh của DFS cho một cây tạo bởi cách duyệt khác. Quan trọng hơn, ghi tout ngay lúc đẩy con không đợi con hoàn tất nên không tạo đúng khoảng cây con.

Chương trình bên dưới dùng khung nextIndex để mô phỏng đầy đủ quá trình đi sâu rồi quay lui.

### 8.4. Mã cạnh trong đồ thị vô hướng

Mỗi cạnh logic có một id; hai bản ghi hai chiều dùng cùng id.

Khi vào v từ u qua cạnh id:

~~~text
parent[v] = u
parentEdge[v] = id
~~~

Tại v có thể bỏ bản ghi mang đúng parentEdge[v]. Nếu có cạnh song song khác cũng nối v về u, nó có id khác và vẫn được nhận diện là một cạnh khác.

Đối với mục tiêu chỉ tìm thành phần và thời gian cây con, kiểm tra visited cũng đủ tránh quay lại. Giữ mã cạnh tạo một biểu diễn rõ nghĩa và không đánh đồng mọi cạnh về cùng đỉnh cha khi sau này cần phân tích cạnh ngoài cây.

Không bỏ tất cả arc.to == parent[u] rồi suy rằng các cạnh song song đã được xử lý đúng cho mọi ứng dụng DFS.


## 9. Chương trình C++17: thành phần và tổ tiên trong rừng DFS

Chương trình xử lý một đồ thị vô hướng giữ nguyên sau khi đọc. Nó tiền xử lý một rừng DFS rồi trả lời:

| Lệnh | Kết quả |
|---|---|
| COUNT | Số thành phần liên thông |
| SAME u v | YES nếu u, v liên thông |
| ANC u v | YES nếu u là tổ tiên của v trong rừng DFS, tính cả u = v |
| SIZE u | Số đỉnh trong cây con DFS của u |
| DEPTH u | Độ sâu trong cây DFS |
| PARENT u | Cha của u; in 0 nếu u là gốc một cây |

Đầu vào:

~~~text
n m q preferredRoot
m dòng cạnh u v
q dòng lệnh
~~~

Giả thiết minh họa:

- 1 ≤ n ≤ 200 000.
- 0 ≤ m ≤ 400 000; 0 ≤ q ≤ 200 000.
- Đỉnh trong đầu vào dùng nhãn 1..n.
- Đồ thị vô hướng, có thể có cạnh song song và khuyên.
- preferredRoot là gốc được duyệt trước.
- Sau lượt ấy, chọn gốc tiếp theo theo nhãn tăng dần trong các đỉnh chưa thăm.
- Trong một danh sách kề, duyệt theo thứ tự thêm cạnh.
- Các truy vấn tổ tiên nói về chính rừng DFS theo các quy tắc này.

Nếu đầu vào là một cây và preferredRoot là gốc của đề, SIZE và ANC có ý nghĩa cây con và tổ tiên của cây đó. Nếu đầu vào có chu trình, chúng là kết quả của cây bao trùm DFS đã chọn.

~~~cpp
#include <cassert>
#include <iostream>
#include <string>
#include <vector>

using namespace std;

struct Arc {
    int to;
    int edgeId;
};

struct Frame {
    int vertex;
    int nextIndex;
};

struct DfsForest {
    vector<int> component;
    vector<int> componentSize;
    vector<int> parent;
    vector<int> parentEdge;
    vector<int> depth;
    vector<int> tin;
    vector<int> tout;
    vector<int> order;

    bool isAncestor(int u, int v) const {
        return component[u] == component[v]
            && tin[u] <= tin[v]
            && tin[v] < tout[u];
    }

    int subtreeSize(int u) const {
        return tout[u] - tin[u];
    }
};

DfsForest buildDfsForest(
    const vector<vector<Arc>>& adjacency,
    int preferredRoot
) {
    int n = static_cast<int>(adjacency.size());
    assert(n >= 1);
    assert(0 <= preferredRoot && preferredRoot < n);

    DfsForest result;
    result.component.assign(n, -1);
    result.parent.assign(n, -1);
    result.parentEdge.assign(n, -1);
    result.depth.assign(n, 0);
    result.tin.assign(n, -1);
    result.tout.assign(n, -1);
    result.order.reserve(n);

    vector<unsigned char> color(n, 0);
    vector<Frame> frames;
    frames.reserve(n);

    int timer = 0;

    auto runFromRoot = [&](int root) {
        if (color[root] != 0) {
            return;
        }

        int componentId = static_cast<int>(result.componentSize.size());
        int componentStart = timer;
        result.componentSize.push_back(0);

        result.component[root] = componentId;
        result.parent[root] = -1;
        result.parentEdge[root] = -1;
        result.depth[root] = 0;
        result.tin[root] = timer++;
        result.order.push_back(root);
        color[root] = 1;
        frames.push_back({root, 0});

        while (!frames.empty()) {
            Frame& frame = frames.back();
            int u = frame.vertex;

            if (frame.nextIndex
                == static_cast<int>(adjacency[u].size())) {
                result.tout[u] = timer;
                color[u] = 2;
                frames.pop_back();
                continue;
            }

            Arc arc = adjacency[u][frame.nextIndex++];
            if (arc.edgeId == result.parentEdge[u]) {
                continue;
            }

            int v = arc.to;
            if (color[v] != 0) {
                continue;
            }

            result.component[v] = componentId;
            result.parent[v] = u;
            result.parentEdge[v] = arc.edgeId;
            result.depth[v] = result.depth[u] + 1;
            result.tin[v] = timer++;
            result.order.push_back(v);
            color[v] = 1;

            frames.push_back({v, 0});
        }

        result.componentSize[componentId] = timer - componentStart;
    };

    runFromRoot(preferredRoot);

    for (int root = 0; root < n; ++root) {
        runFromRoot(root);
    }

    assert(timer == n);
    assert(static_cast<int>(result.order.size()) == n);
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q, preferredRoot;
    if (!(cin >> n >> m >> q >> preferredRoot)) {
        return 0;
    }
    --preferredRoot;

    assert(n >= 1);
    assert(0 <= preferredRoot && preferredRoot < n);

    vector<vector<Arc>> adjacency(n);

    for (int edgeId = 0; edgeId < m; ++edgeId) {
        int u, v;
        cin >> u >> v;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);

        adjacency[u].push_back({v, edgeId});
        adjacency[v].push_back({u, edgeId});
    }

    DfsForest forest = buildDfsForest(adjacency, preferredRoot);

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        string command;
        cin >> command;

        if (command == "COUNT") {
            cout << forest.componentSize.size() << '\n';
        } else if (command == "SAME" || command == "ANC") {
            int u, v;
            cin >> u >> v;
            --u;
            --v;
            assert(0 <= u && u < n);
            assert(0 <= v && v < n);

            bool answer;

            if (command == "SAME") {
                answer = forest.component[u] == forest.component[v];
            } else {
                answer = forest.isAncestor(u, v);
            }

            cout << (answer ? "YES" : "NO") << '\n';
        } else {
            int u;
            cin >> u;
            --u;
            assert(0 <= u && u < n);

            if (command == "SIZE") {
                cout << forest.subtreeSize(u) << '\n';
            } else if (command == "DEPTH") {
                cout << forest.depth[u] << '\n';
            } else if (command == "PARENT") {
                int p = forest.parent[u];
                cout << (p == -1 ? 0 : p + 1) << '\n';
            }
        }
    }

    return 0;
}
~~~

### 9.1. Ví dụ đầu vào

~~~text
8 6 11 1
1 2
1 3
2 4
2 5
3 5
6 7
COUNT
SAME 4 3
SAME 4 6
ANC 2 3
ANC 3 5
ANC 5 5
SIZE 2
DEPTH 3
PARENT 3
SIZE 8
PARENT 1
~~~

Đầu ra tương ứng:

~~~text
3
YES
NO
YES
NO
YES
4
3
5
1
0
~~~

Các giá trị khớp rừng DFS ở mục 7. Chẳng hạn, parent của đỉnh 3 là 5 và cây con của đỉnh 2 chứa {2, 4, 5, 3}.

### 9.2. Một số chi tiết triển khai

Khung cha tăng nextIndex trước khi đẩy khung con. Khi con hoàn tất và bị lấy khỏi ngăn xếp, cha tiếp tục ở đúng hàng xóm chưa xét kế tiếp.

Code lấy Arc bằng giá trị trước khi push_back khung con. Nó không dùng lại tham chiếu frame sau lần push ấy. Đây là cách tránh phụ thuộc vào việc vector có cấp lại vùng nhớ và làm mất hiệu lực tham chiếu hay không. frames.reserve(n) cũng đủ chỗ cho tối đa n khung theo ràng buộc, nhưng thứ tự đọc–ghi rõ ràng vẫn giúp code dễ kiểm tra.

Khi rời u, timer không tăng. Bởi vậy, componentSize có thể lấy từ chênh lệch timer đầu và cuối lượt. Tất cả đỉnh mới phát hiện trong lượt đều thuộc đúng một thành phần.

Một khuyên u–u được thêm thành hai bản ghi cùng mã trong adj[u]. Cả hai đều dẫn tới đỉnh đã phát hiện, nên không sinh khung mới. Cạnh song song cũng không làm một đỉnh được phát hiện hai lần.

Các assert kiểm tra giả thiết và bất biến trong môi trường có bật chúng. Bài thi thường bảo đảm đầu vào hợp lệ; assert không thay cho việc định nghĩa đúng miền dữ liệu.

## 10. Lập luận đúng của chương trình

### 10.1. Bất biến ngăn xếp

Ở đầu mỗi vòng while:

1. Các khung trong frames tạo một đường cha–con từ gốc lượt hiện tại tới đỉnh ở trên cùng.
2. Mọi đỉnh trong khung có color = 1.
3. nextIndex của một khung là số bản ghi kề đã được lấy ra xét tại đỉnh đó.
4. Những khung con đã bị lấy khỏi ngăn xếp đều đã hoàn tất, có tout đúng.
5. Một đỉnh chỉ được phát hiện khi color của nó bằng 0.

Lấy một cạnh đã dẫn tới đỉnh cũ không đổi đường khung. Khi phát hiện v mới từ u, gán cha u và đẩy v duy trì quan hệ đường cha–con.

Khi không còn hàng xóm, mọi lời gọi con đã kết thúc vì khung của chúng không còn ở trên u. Ghi tout[u] lúc này là đúng thời điểm rời u.

### 10.2. Đúng tập đỉnh của thành phần

Mỗi đỉnh phát hiện từ root có một chuỗi cạnh cha nối về root, nên thuộc cùng thành phần vô hướng.

Nếu còn một đỉnh trong thành phần chưa được phát hiện khi frames rỗng, xét đường nối root tới đỉnh ấy. Sẽ có cạnh đầu tiên đi từ đỉnh đã phát hiện tới đỉnh chưa phát hiện. Nhưng mọi bản ghi của đỉnh đã phát hiện đều đã được xét trước khi khung của nó bị lấy ra. Đỉnh mới phải được phát hiện qua cạnh ấy, mâu thuẫn.

Vì vậy, một lượt gán đúng và đủ một thành phần. Vòng ngoài bắt đầu ở mọi đỉnh chưa thăm, nên mỗi thành phần xuất hiện đúng một lần.

### 10.3. Đúng đoạn cây con

Khi u vào, nó được đặt tại order[tin[u]]. Trước lúc rời u, chương trình chỉ phát hiện tiếp các đỉnh thông qua những khung nằm dưới u, tức các hậu duệ của u trong cây phát hiện.

Mỗi nhánh con được xử lý trọn vẹn trước khi chuyển nhánh khác. Không có đỉnh ngoài cây con của u được chèn xen vào khoảng ấy.

Do đó, tất cả và chỉ các đỉnh trong cây con của u nằm ở order[tin[u]..tout[u]). Lấy độ dài cho SIZE, và kiểm tra tin[v] thuộc khoảng cho ANC, đều đúng.

### 10.4. Không bị kẹt bởi chu trình

Trước khi đẩy một khung, color[v] được đổi từ 0 sang 1. Các cạnh quay về v sau đó đều thấy v không còn màu 0 và không đẩy lại.

Mỗi lần lặp hoặc xét thêm một bản ghi kề, hoặc lấy một khung đã hoàn tất ra. Số bản ghi hữu hạn và mỗi đỉnh có tối đa một khung trong toàn quá trình, nên thuật toán kết thúc.

Đánh dấu sau khi xử lý hết các con sẽ không bảo đảm tính chất này: một chu trình có thể gọi lại đỉnh vẫn chưa được đánh dấu. Việc phát hiện phải được ghi nhận ngay lúc đi vào.

## 11. Phân tích thời gian và bộ nhớ

Danh sách kề vô hướng có 2m bản ghi, kể cả quy ước hai bản cho mỗi khuyên.

Trong quá trình duyệt:

- Mỗi đỉnh được phát hiện một lần.
- Mỗi khung được đẩy một lần và lấy ra một lần.
- nextIndex của đỉnh chỉ tăng từ 0 tới kích thước danh sách kề.
- Mỗi bản ghi kề được xét đúng một lần.

Vì vậy:

| Công việc | Chi phí |
|---|---|
| Dựng danh sách kề | O(n+m) theo chi phí push_back khấu hao |
| Duyệt và tiền xử lý rừng | O(n+m) |
| COUNT, SAME, ANC, SIZE, DEPTH, PARENT | O(1) mỗi lệnh |
| Xử lý cả q truy vấn sau build | O(q) |
| Tổng thời gian chương trình | O(n+m+q) |
| Bộ nhớ cấu trúc và trạng thái | O(n+m) |
| Số khung đang hoạt động tối đa | O(n) |

Vòng ngoài có n lần gọi runFromRoot, nhưng phần kiểm tra một đỉnh đã thăm chỉ O(1). Các lượt không chạy lại toàn bộ DFS, nên không nhân thêm một hệ số n.

Nếu thay danh sách kề bằng ma trận và mỗi đỉnh quét n ô, thời gian duyệt có thể thành O(n²). Cận O(n+m) gắn với việc liệt kê các cạnh thực sự trong danh sách kề.

Trong code, timer ≤ n, depth ≤ n−1, componentSize ≤ n, nên int đủ theo ràng buộc n ≤ 200 000. Mã cạnh cũng vừa int với m ≤ 400 000.

Nếu bổ sung tổng trọng số cây con, cần chọn kiểu theo tổng lớn nhất có thể có. Nếu đếm số cặp đỉnh trong cùng thành phần, s*(s−1)/2 có thể vượt int khi s lớn; phải nâng kiểu trước phép nhân, chẳng hạn 1LL*s*(s−1)/2.

### 11.1. Ước lượng phần dữ liệu

Mỗi bản ghi Arc có hai trường int. Nếu mỗi trường 4 byte và sizeof(Arc) là 8 byte trong môi trường đang dùng, 2m bản ghi với m = 400 000 có phần dữ liệu khoảng:

~~~text
800000 * 8 = 6 400 000 byte
~~~

Ngoài ra còn có các đối tượng vector, vùng cấp phát, capacity, các mảng theo đỉnh và ngăn xếp frames. Đây không phải toàn bộ bộ nhớ chương trình.

Khung Frame cũng có hai int. Một cây dạng dây có thể giữ gần n khung cùng lúc, dù số cạnh của nó chỉ n−1. Không ước lượng bộ nhớ khung bằng một hằng số nhỏ chỉ vì vòng lặp while không dùng đệ quy.

## 12. Dùng khoảng DFS để xử lý cây con

Một ứng dụng trực tiếp của order và [tin, tout) là đưa bài toán cây con về bài toán đoạn.

Giả sử mỗi đỉnh có trọng số w[u]. Tạo:

~~~text
flat[tin[u]] = w[u]
~~~

Khi đó:

~~~text
các trọng số trong cây con u
= flat[tin[u] .. tout[u])
~~~

### 12.1. Tổng cây con trên dữ liệu tĩnh

Dựng tổng tiền tố:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + flat[i]
~~~

Tổng cây con:

~~~text
subtreeSum(u) = prefix[tout[u]] - prefix[tin[u]]
~~~

Tiền xử lý O(n) sau DFS, truy vấn O(1).

Ví dụ cây con của đỉnh 2 ở mục 7 là đoạn chỉ số [1, 5) của order, tức các đỉnh [2, 4, 5, 3]. Dù nhãn đỉnh không liên tiếp, các vị trí DFS của chúng liên tiếp.

Nếu có cập nhật trọng số điểm, có thể đặt flat lên Fenwick tree hoặc segment tree. Nếu cấu trúc cạnh hoặc gốc quy định thay đổi, cần phân tích lại tính hợp lệ của các khoảng; không mặc định cập nhật cạnh chỉ là cập nhật một ô flat.

### 12.2. Thống kê theo từng thành phần

Có thể lưu:

~~~text
componentSize[id]
componentWeightSum[id]
componentMembers[id]
~~~

Một thành phần có s đỉnh thì có s*(s−1)/2 cặp đỉnh không thứ tự khác nhau nằm trong thành phần. Tổng theo các thành phần cho số cặp liên thông trong đồ thị vô hướng, với kiểu số đủ rộng.

Để gom thành viên, có thể duyệt lại mọi u và thêm vào members[component[u]]. Không cần chạy DFS lại cho từng truy vấn hỏi cùng một thành phần.

Nếu muốn đếm cạnh của từng thành phần, duyệt mỗi cạnh logic một lần rồi tăng bộ đếm theo component của hai đầu. Đừng đếm cả hai bản ghi kề thành hai cạnh logic. Với một đồ thị vô hướng được gán nhãn đúng, hai đầu của mọi cạnh phải có cùng component.

### 12.3. Cây con DFS không phải thành phần sau khi xóa đỉnh

Trong một cây, bỏ cạnh nối u với cha sẽ tách cây con của u thành một phần riêng.

Trong đồ thị có cạnh ngoài cây, một đỉnh dưới u có thể nối về tổ tiên hoặc nhánh khác bằng đường không thuộc cây DFS. Cây con DFS khi ấy không nhất thiết là một thành phần sau khi xóa một cạnh hoặc một đỉnh.

Ví dụ ở mục 7, cây con của 2 gồm {2, 4, 5, 3}, nhưng cạnh 1–3 nối phần ấy về gốc 1 ngoài cạnh cây 1–2. Bỏ cạnh 1–2 không làm toàn bộ cây con 2 bị tách khỏi 1.

Các câu hỏi về cầu và đỉnh khớp cần thêm thông tin như giá trị low-link và lập luận riêng. Chỉ có tin, tout và parent chưa đủ để kết luận một cạnh cây là cầu.

## 13. Dùng thứ tự kết thúc và quan hệ tổ tiên

### 13.1. Thứ tự trước và thứ tự sau

order trong code là thứ tự trước: ghi u lúc vào.

Nếu cần thứ tự sau, thêm u lúc rời vào một vector postorder:

~~~text
khi khung u hoàn tất:
    postorder.push_back(u)
~~~

Trong một cây có gốc, mọi con xuất hiện trước cha trong postorder. Vì vậy, có thể tính các đại lượng phụ thuộc cây con theo thứ tự này.

Ví dụ:

~~~text
size[u] = 1 + tổng size[v] trên các con cây của u
~~~

Các con cây phải được nhận diện bằng parent[v] == u hoặc danh sách children được dựng khi phát hiện. Không cộng qua mọi hàng xóm vô điều kiện trong đồ thị có chu trình.

Với các đại lượng chỉ cần quy tắc cây con, cũng có thể đọc order từ cuối về đầu để bảo đảm mọi hậu duệ đã được xử lý trước tổ tiên. Tuy nhiên, thứ tự ấy không nhất thiết giống chính xác postorder giữa các nhánh anh em; nếu phép tính phụ thuộc thứ tự, cần giữ đúng thứ tự được yêu cầu.

### 13.2. Khôi phục một đường qua parent

Nếu v nằm trong cây DFS của gốc s, lần theo parent từ v sẽ về s. Đảo dãy thu được cho một đường thật trong đồ thị.

Đường này không nhất thiết ngắn nhất trên đồ thị có chu trình. Muốn số cạnh ít nhất trong đồ thị không trọng số, dùng BFS. Không sửa tên biến depth thành distance rồi coi cây DFS đã trở thành cây đường đi ngắn.

Nếu hỏi đường giữa hai đỉnh bất kỳ trong cùng cây DFS, có thể đi lên các cha để gặp tổ tiên chung. Kết quả là đường trong cây bao trùm, vẫn là một đường thật trong đồ thị, nhưng có thể dài hơn đường tốt nhất của đồ thị gốc.

### 13.3. Kiểm tra tổ tiên khác với tìm LCA

ANC trả một quan hệ đúng/sai. Nó không tự cho biết tổ tiên chung sâu nhất của hai đỉnh.

Parent, depth và khoảng DFS là nền để xây thêm binary lifting hoặc một cách xử lý LCA khác. Với nhiều truy vấn LCA, tiền xử lý bổ sung có thể giảm chi phí so với việc đi lên từng cha.

Trong một rừng, hai đỉnh khác component không có LCA trong các cây đã chọn. Không mặc định gốc 0 là tổ tiên của mọi đỉnh nếu đồ thị không liên thông.

Bài này dừng ở việc kiểm tra tổ tiên O(1), không gán cận O(1) cho truy vấn LCA chưa được cài đặt.

## 14. Những điều thay đổi khi đồ thị có hướng

### 14.1. Một DFS vẫn tìm được tập tới được từ nguồn

Nếu chỉ lưu cạnh đi ra, DFS từ s thăm đúng các đỉnh có đường đi có hướng từ s. Lập luận dựa trên việc xét mọi cạnh đi ra của các đỉnh được phát hiện vẫn đúng.

Các cạnh cây đi theo hướng thật, nên nếu u là tổ tiên của v trong cây DFS có hướng, có đường u→v qua các cạnh cây.

Chiều ngược lại không bắt buộc: v là hậu duệ của u không chứng minh có đường v→u. Quan hệ tổ tiên không biểu diễn liên thông mạnh.

### 14.2. Vòng ngoài không tự tìm thành phần liên thông mạnh

Xét đồ thị:

~~~text
0 -> 1
~~~

Nếu duyệt từ 0 trước, DFS thăm cả 0 và 1 trong một cây. Nhưng 1 không tới được 0, nên hai đỉnh không thuộc cùng một thành phần liên thông mạnh.

Nếu bắt đầu từ 1 trước rồi mới xét 0, sẽ có hai gốc DFS. Số cây phụ thuộc thứ tự bắt đầu, trong khi số thành phần liên thông mạnh là một thuộc tính cố định của đồ thị.

Vì vậy, nhãn “cùng cây của vòng DFS ngoài” trong đồ thị có hướng không thay thế được nhãn thành phần liên thông mạnh.

Đối với liên thông yếu, bỏ hướng của mỗi cạnh rồi tìm thành phần trong đồ thị vô hướng tương ứng. Đối với liên thông mạnh, cần một thuật toán như Kosaraju hoặc Tarjan với các bước và bất biến bổ sung.

### 14.3. Cạnh tới đỉnh đang hoạt động

Trong DFS có hướng với ba màu, khi xét cạnh u→v và v có màu 1, v đang nằm trên đường tổ tiên của u. Cạnh này khép một chu trình có hướng, kể cả trường hợp khuyên u→u.

Nhưng cạnh tới màu 2 chỉ nói đỉnh v đã hoàn tất. Nó không tự chứng minh có chu trình. Ví dụ một đồ thị có thể có nhiều nhánh và một cạnh đi vào nhánh đã xong mà vẫn không có chu trình.

Trong đồ thị vô hướng, bản ghi ngược của cạnh cây cũng đi về một đỉnh đang hoạt động, nhưng không tạo một chu trình mới theo cạnh khác. Muốn phát hiện chu trình bằng cách này phải loại đúng cạnh parentEdge. Với đa đồ thị, cạnh song song còn lại là một cạnh khác và không được bỏ cùng.

Nhận diện cạnh cho những ứng dụng ấy cần xử lý theo loại đồ thị. Code chính của bài chỉ dùng color để điều khiển việc phát hiện và hoàn tất đỉnh, không xuất kết luận chu trình.

### 14.4. Thứ tự kết thúc không luôn là thứ tự topo

Trên một DAG, đảo thứ tự kết thúc của DFS có thể tạo thứ tự topo. Nếu có chu trình, không tồn tại thứ tự topo cho toàn đồ thị.

Chỉ ghi postorder rồi đảo lại mà không kiểm tra giả thiết DAG chưa giải quyết bài sắp xếp topo nói chung. Tính đúng của một ứng dụng DFS phụ thuộc cả cấu trúc đầu vào lẫn dữ liệu bổ sung được duy trì.

## 15. Độ ổn định của kết quả khi đổi thứ tự duyệt

Có những kết quả là thuộc tính của đồ thị, có những kết quả là thuộc tính của lượt duyệt đã chọn.

| Kết quả | Đổi thứ tự hàng xóm có thể làm đổi không? |
|---|---|
| Số thành phần liên thông vô hướng | Không |
| Hai đỉnh có liên thông trong đồ thị vô hướng không | Không |
| Số nhãn dùng đặt tên cho một thành phần | Có thể, nếu đổi cả thứ tự chọn gốc |
| Tập đỉnh tới được từ một nguồn | Không |
| Parent trong đồ thị có chu trình | Có |
| Độ sâu cây DFS trong đồ thị có chu trình | Có |
| Quan hệ tổ tiên trong cây có gốc cố định và không có chu trình | Không |
| Giá trị tin, tout cụ thể | Có thể |
| Thứ tự khám phá và thứ tự kết thúc | Có thể |

Nếu hệ thống chấm chỉ yêu cầu số thành phần, không cần sort danh sách kề để tạo đúng thứ tự DFS trong ví dụ.

Nếu đề yêu cầu chính xác một cây duyệt theo thứ tự nhất định, phải dựng hoặc sắp danh sách kề theo quy tắc đó. Chi phí sắp cần được cộng vào tiền xử lý.

Nếu đầu ra là một cấu trúc có thể có nhiều đáp án, việc khác mẫu không tự có nghĩa sai. Hãy kiểm tra tiêu chí: quan hệ cạnh, tính bao phủ, điều kiện gốc và yêu cầu phá hòa nếu có.

## 16. Tự tạo ca kiểm thử

Phần này hướng dẫn người học kiểm tra chương trình của mình. Các ca nên tách lỗi thành phần, lỗi cây cha và lỗi khoảng thời gian.

### 16.1. Một đỉnh, không có cạnh

~~~text
n = 1, m = 0
~~~

Kỳ vọng:

~~~text
số thành phần = 1
parent[0] = -1
depth[0] = 0
tin[0] = 0
tout[0] = 1
SIZE(0) = 1
ANC(0, 0) = true
~~~

Nếu quy định tổ tiên thực sự, riêng truy vấn ấy trả false. Không trộn hai quy ước trong cùng bộ kiểm tra.

### 16.2. Toàn đỉnh cô lập

Với n = 4, m = 0:

- Có 4 thành phần.
- Mọi SIZE bằng 1.
- Hai đỉnh khác nhau không liên thông và không có quan hệ tổ tiên.
- Mỗi đỉnh là gốc của cây riêng.

Nếu preferredRoot không phải đỉnh đầu tiên, order bắt đầu bằng đỉnh đó rồi mới đến các gốc chưa thăm theo quy tắc vòng ngoài. Nhãn thành phần đổi nhưng cấu trúc phân nhóm vẫn là các tập một phần tử.

### 16.3. Cây dạng dây

Dùng:

~~~text
0-1-2-3-...-(n-1)
gốc 0
~~~

Kỳ vọng:

~~~text
depth[i] = i
parent[i] = i-1, với i > 0
tin[i] = i
tout[i] = n
SIZE(i) = n-i
~~~

Ca nhỏ giúp kiểm tra tout có thể bằng nhau. Ca lớn giúp kiểm tra cài đặt không bị giới hạn độ sâu ngăn xếp gọi hàm.

Nếu chọn gốc khác, công thức trên không còn áp dụng; cần tính lại các nhánh theo gốc ấy.

### 16.4. Cây hình sao

Gốc 0 nối với mọi đỉnh khác:

- Mọi đỉnh khác 0 có depth = 1.
- SIZE của mỗi lá bằng 1.
- Gốc là tổ tiên của mọi đỉnh.
- Hai lá khác nhau không là tổ tiên của nhau.
- Khoảng các lá rời nhau dù tin tăng dần.

Ca này bắt lỗi kiểm tra ancestor chỉ bằng tin[u] ≤ tin[v].

### 16.5. Chu trình có đường tắt

Dùng chu trình ở mục 4, theo thứ tự cạnh khiến DFS đi một dây dài trước khi gặp cạnh tắt.

So sánh:

~~~text
depth trong cây DFS
khoảng cách BFS trong đồ thị
~~~

Chúng có thể khác nhau. Bộ kiểm tra không nên đánh dấu depth “sai” chỉ vì nó không phải đường ngắn nhất.

Đồng thời kiểm tra mỗi đỉnh chỉ xuất hiện một lần trong order. Nếu thiếu đánh dấu đúng thời điểm, chu trình có thể gây lặp hoặc tràn bộ nhớ.

### 16.6. Cạnh song song và khuyên

Thêm hai cạnh cùng nối 0 với 1 và một khuyên ở 1:

- Cả 0 và 1 chỉ được phát hiện một lần.
- Vẫn có một thành phần.
- Cây DFS có đúng một cạnh cha giữa hai đỉnh.
- Mỗi khuyên không tạo thêm một đỉnh hoặc một khung con.

Nếu mở rộng sang phân loại cạnh, kiểm tra parentEdge theo mã để cạnh song song không bị bỏ cùng với bản ghi ngược cạnh cây.

### 16.7. Nhiều thành phần và biên khoảng

Dùng một thành phần có nhiều đỉnh, một thành phần là một cạnh và một đỉnh cô lập.

Kiểm tra:

~~~text
tổng componentSize = n
khoảng của hai gốc thành phần khác nhau rời nhau
không có tổ tiên xuyên thành phần
~~~

Nếu timer đặt lại ở mỗi gốc nhưng hàm ancestor không kiểm tra component, một đỉnh ở thành phần khác có thể bị nhận nhầm là hậu duệ.

### 16.8. Đối chiếu liên thông bằng BFS hoặc DSU

Với đồ thị vô hướng nhỏ:

1. Tính component bằng DFS.
2. Dùng BFS từ từng nguồn hoặc DSU từ danh sách cạnh để làm chuẩn.
3. Với mọi cặp u, v, so sánh quan hệ cùng thành phần.

So sánh quan hệ bằng nhau, không yêu cầu hai cách đánh nhãn phải có cùng số componentId cụ thể.

DSU phù hợp làm đối chiếu vì chỉ cần gộp hai đầu mỗi cạnh. Nó không tạo parent theo cây DFS hay thời điểm vào–ra, nên không dùng cây parent nội bộ của DSU làm chuẩn cho ancestor.

### 16.9. Đối chiếu tổ tiên bằng lần theo cha

Sau khi có parent của rừng, kiểm tra trực tiếp:

~~~text
slowAncestor(u, v):
    đi từ v lên parent cho tới gốc
    nếu gặp u thì trả true
    nếu không gặp thì trả false
~~~

Với n nhỏ, so sánh slowAncestor với hàm dùng tin/tout cho mọi cặp. Hai cách phải trùng nhau.

Để kiểm tra SIZE, đếm số v có slowAncestor(u, v) đúng. Số ấy phải bằng tout[u]−tin[u].

Bộ kiểm tra này xác nhận khoảng đúng với cây parent đã dựng. Nếu còn cần xác nhận cây parent đúng theo thứ tự DFS yêu cầu, có thể so sánh với một DFS đệ quy trên đồ thị nhỏ, nơi độ sâu an toàn.

### 16.10. Kiểm tra tính lồng nhau

Với mọi u:

~~~text
0 <= tin[u] < tout[u] <= n
order[tin[u]] == u
~~~

Với mỗi v không phải gốc, u = parent[v]:

~~~text
component[u] == component[v]
depth[v] == depth[u] + 1
tin[u] < tin[v]
tout[v] <= tout[u]
~~~

Với hai đỉnh bất kỳ, hai khoảng phải rời nhau hoặc một khoảng chứa khoảng kia. Một giao một phần thường cho thấy ghi tout sai thời điểm hoặc ghép dữ liệu từ hai hệ timer khác nhau.

## 17. Đọc kết quả sai hoặc lỗi chạy từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Chỉ tìm được một phần đồ thị | Thiếu vòng ngoài bắt đầu từ các đỉnh chưa thăm |
| Đỉnh cô lập không được tính | Chỉ lặp qua các đỉnh có cạnh |
| Chu trình gây lặp vô hạn | Đánh dấu sau khi đi vào con hoặc chỉ tránh cha |
| Chạy được cây nhỏ, lỗi trên cây dây lớn | Độ sâu đệ quy vượt ngăn xếp |
| Liên thông đúng nhưng SIZE sai | tout ghi trước khi các con hoàn tất |
| Các lá phía sau bị nhận là hậu duệ của lá trước | Chỉ so sánh tin hoặc dùng sai biên phải |
| Cha và con cuối có cùng tout bị coi là sai | Đã nhầm biên preorder với thời điểm thoát duy nhất |
| Có tổ tiên giữa hai thành phần khác nhau | Timer cục bộ bị so sánh chung hoặc thiếu kiểm tra thành phần |
| depth khác khoảng cách mẫu yêu cầu | Đang cần BFS đường ngắn nhất thay vì độ sâu DFS |
| Kết quả đổi khi đảo thứ tự cạnh | Kiểm tra đang hỏi thuộc tính đồ thị hay cây DFS cụ thể |
| Đồ thị có hướng cho “thành phần” phụ thuộc thứ tự | Đang dùng rừng DFS thay cho liên thông mạnh hoặc yếu |

Khi một ca nhỏ thất bại, ghi lại:

~~~text
thứ tự các danh sách kề
dãy enter và exit
parent, depth
component
tin, tout
order
~~~

Tách thời điểm phát hiện khỏi thời điểm hoàn tất giúp phát hiện lỗi rõ hơn chỉ in “visited = true”.

Nếu nghi cài đặt lặp không mô phỏng đúng đệ quy, ghi các khung (u, nextIndex) sau mỗi bước trên một đồ thị ba hoặc bốn đỉnh. Khung cha phải còn nguyên vị trí chờ trong khi khung con đang hoạt động.

Với lỗi hiệu năng, tổng số bản ghi được xét phải gần m với có hướng hoặc 2m với vô hướng. Nếu mỗi lần quay lại đỉnh lại bắt đầu quét adj[u] từ đầu, chi phí có thể tăng đáng kể. nextIndex phải được giữ giữa các lần quay về khung.

## 18. Bài tập tự luyện

Các đỉnh trong bài tập dùng chỉ số từ 0. Tổ tiên tính cả chính đỉnh.

### Bài 1. Thành phần và rừng

Đồ thị vô hướng có n = 7 và các cạnh:

~~~text
0-1
1-2
3-4
4-5
5-3
~~~

Đỉnh 6 cô lập. Tìm số thành phần, kích thước từng thành phần và tổng số cạnh cây trong một rừng DFS bao phủ mọi đỉnh.

### Bài 2. Tính tin, tout và SIZE

Cây có gốc 0:

~~~text
0-1
0-2
1-3
1-4
~~~

DFS duyệt con 1 trước 2, và con 3 trước 4. Dùng timer chỉ tăng lúc vào.

Viết order, tin, tout và SIZE cho mọi đỉnh. Kiểm tra 1 có là tổ tiên của 4 không, 3 có là tổ tiên của 4 không.

### Bài 3. Công thức ancestor còn thiếu gì?

Một code trả:

~~~text
tin[u] <= tin[v]
~~~

để quyết định u là tổ tiên của v. Dùng cây hình sao có gốc 0 và hai lá 1, 2 để chỉ ra phản ví dụ.

### Bài 4. Độ sâu hay đường ngắn nhất?

Đồ thị có các cạnh theo thứ tự:

~~~text
0-1
1-2
2-3
0-3
~~~

DFS từ 0 đi qua 1 trước. depth[3] là bao nhiêu? Khoảng cách ít cạnh nhất từ 0 đến 3 là bao nhiêu?

### Bài 5. Thành phần trong đồ thị có hướng

Đồ thị có đúng một cạnh 0→1.

Nếu DFS bắt đầu từ 0 trước, có bao nhiêu cây trong rừng? Nếu bắt đầu từ 1 trước? Có bao nhiêu thành phần liên thông mạnh, và có bao nhiêu thành phần liên thông yếu?

### Bài 6. Phân biệt hai đồng hồ

Một DFS tăng đồng hồ ở cả lúc vào lẫn lúc ra. Với cây gồm gốc 0 và con 1, bắt đầu đồng hồ bằng 0:

~~~text
enter[0] = 0
enter[1] = 1
leave[1] = 2
leave[0] = 3
~~~

Hiệu leave[0]−enter[0] có bằng số đỉnh cây con của 0 không? Cần thay đổi cách đánh số nào nếu muốn dùng SIZE = tout−tin trực tiếp?

## 19. Phần tự đối chiếu

### Bài 1

Các thành phần:

~~~text
{0, 1, 2}: kích thước 3
{3, 4, 5}: kích thước 3
{6}:       kích thước 1
~~~

Có c = 3 thành phần. Rừng DFS có:

~~~text
n-c = 7-3 = 4 cạnh cây
~~~

Đồ thị gốc có 5 cạnh; cạnh còn lại ngoài rừng nằm trong chu trình của thành phần {3, 4, 5}.

### Bài 2

~~~text
order = [0, 1, 3, 4, 2]
~~~

| Đỉnh | tin | tout | SIZE |
|---:|---:|---:|---:|
| 0 | 0 | 5 | 5 |
| 1 | 1 | 4 | 3 |
| 2 | 4 | 5 | 1 |
| 3 | 2 | 3 | 1 |
| 4 | 3 | 4 | 1 |

Với 1 và 4:

~~~text
tin[1] <= tin[4] < tout[1]
1 <= 3 < 4
~~~

nên 1 là tổ tiên của 4.

Với 3 và 4, tin[4] = tout[3] = 3. Do biên phải không thuộc đoạn, 4 không thuộc cây con của 3.

### Bài 3

Nếu DFS duyệt lá 1 trước lá 2:

~~~text
tin[1] = 1
tin[2] = 2
~~~

Điều kiện tin[1] ≤ tin[2] đúng nhưng 1 và 2 là hai lá khác nhánh. Cần thêm tin[2] < tout[1], điều này sai vì tout[1] = 2.

### Bài 4

DFS đi theo cây:

~~~text
0 -> 1 -> 2 -> 3
~~~

nên depth[3] = 3. Đồ thị có cạnh 0–3, nên đường ít cạnh nhất có độ dài 1.

Hai giá trị mô tả hai câu hỏi khác nhau.

### Bài 5

- Bắt đầu từ 0: một cây DFS chứa cả hai đỉnh.
- Bắt đầu từ 1: cây thứ nhất chỉ có 1; sau đó một cây mới bắt đầu ở 0.
- Có 2 thành phần liên thông mạnh: {0}, {1}.
- Có 1 thành phần liên thông yếu: {0, 1}.

Số cây của một rừng DFS có hướng không phải số thành phần liên thông mạnh hay yếu nói chung.

### Bài 6

~~~text
leave[0] - enter[0] = 3
số đỉnh cây con của 0 = 2
~~~

Hiệu không phải kích thước cây con.

Muốn dùng công thức tout−tin như bài này, chỉ tăng timer lúc phát hiện đỉnh, ghi tin từ chỉ số ấy và ghi tout bằng timer hiện tại khi kết thúc nhánh. Khi đó:

~~~text
tin[0] = 0
tin[1] = 1
tout[1] = 2
tout[0] = 2
~~~

Cây con của 0 có độ dài 2−0 = 2.

## 20. Các quyết định cần chốt trước khi cài đặt DFS

Trước khi viết code cho một bài liên quan đến cấu trúc đồ thị và tổ tiên, hãy xác định:

1. Cần tập tới được, thành phần vô hướng hay thành phần liên thông mạnh?
2. Tổ tiên được hỏi trong cây có gốc nào hoặc trong cây DFS nào?
3. Có tính một đỉnh là tổ tiên của chính nó không?
4. Thời gian tin/tout dùng preorder n đỉnh hay đồng hồ 2n sự kiện?
5. Có cần thao tác ở thời điểm rời đỉnh không?
6. Độ sâu tối đa có an toàn cho đệ quy không?
7. Cạnh song song có cần được phân biệt bằng edgeId không?
8. Các khoảng và nhãn có còn hợp lệ nếu cấu trúc hoặc gốc thay đổi không?

Với đồ thị vô hướng tĩnh, một rừng DFS mô phỏng đúng quá trình vào–ra cung cấp nhãn thành phần, cha, độ sâu và khoảng cây con trong O(n+m). Nhãn thành phần trả lời liên thông; khoảng [tin, tout) trả lời tổ tiên trong rừng đã chọn. Giữ rõ ý nghĩa của từng dữ liệu giúp dùng DFS đúng cho cấu trúc của bài và tránh suy ra đường ngắn nhất hoặc liên thông có hướng từ thông tin chưa đủ.
