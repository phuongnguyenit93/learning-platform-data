# Đánh số Euler để chuyển cây con thành đoạn

Nhiều bài toán trên cây yêu cầu cập nhật hoặc tổng hợp dữ liệu của toàn bộ cây con: đổi giá trị một đỉnh rồi hỏi tổng cây con, bật tắt một đỉnh rồi đếm đỉnh đang bật, hoặc cộng thêm một lượng cho mọi hậu duệ của một đỉnh.

Nếu với mỗi truy vấn ta lại duyệt tất cả đỉnh trong cây con, một cây dạng đường thẳng có thể khiến thời gian lên đến bậc hai. Cách xử lý hiệu quả là đánh số các đỉnh theo thứ tự DFS để mỗi cây con trở thành **một đoạn liên tiếp của mảng**. Sau đó, bài toán được chuyển sang cập nhật và truy vấn đoạn.

Bài học dùng một quy ước thống nhất: mỗi đỉnh được ghi **đúng một lần khi đi vào**, và cây con của u tương ứng đoạn nửa mở **[tin[u], tout[u])**. Quy ước này giúp đếm đúng mỗi đỉnh một lần và ghép trực tiếp với tổng tiền tố, Fenwick hoặc segment tree.

## 1. Những việc cần làm được

Sau bài học, bạn cần có thể:

- Xác định cây con theo một gốc đã chọn, kể cả bản thân đỉnh đang xét.
- Tạo mảng thứ tự DFS có n phần tử, cùng hai mốc tin và tout.
- Giải thích vì sao tất cả đỉnh trong một cây con xuất hiện liên tiếp.
- Chuyển cập nhật trên đỉnh thành cập nhật tại một vị trí, truy vấn cây con thành truy vấn đoạn.
- Dùng cùng các mốc để kiểm tra quan hệ tổ tiên và tính kích thước cây con.
- Chọn tổng tiền tố, Fenwick hoặc segment tree theo đúng dạng cập nhật và truy vấn.
- Tránh nhầm giữa các biến thể Euler tour và tránh tràn ngăn xếp khi cây rất sâu.

Kiến thức nền cần có là cây vô hướng, DFS, mảng và tổng tiền tố. Phần cài đặt sẽ chỉ rõ giao diện Fenwick cần dùng.

## 2. Cây con chỉ có nghĩa sau khi đã chọn gốc

Một cây vô hướng tự nó chưa phân biệt cha, con hay hậu duệ. Chọn một đỉnh r làm gốc, ta mới xác định:

- parent[u]: đỉnh đứng ngay trước u trên đường từ r đến u.
- depth[u]: số cạnh từ r đến u.
- Con trực tiếp của u: các đỉnh có cha là u.
- Cây con của u: u cùng tất cả hậu duệ của u.

Trong bài học, nếu không nói khác, gốc là đỉnh 1.

### 2.1. Cây con có chứa chính đỉnh u

Với cây:

~~~text
1
|
2
|
3
~~~

gốc 1:

- Cây con của 1 là {1,2,3}.
- Cây con của 2 là {2,3}.
- Cây con của 3 là {3}.

Một lá có cây con kích thước 1, không phải 0.

Nếu đề hỏi “các hậu duệ khác u”, phải loại u ra theo yêu cầu cụ thể. Không tự đổi nghĩa cây con trong những công thức chung.

### 2.2. Đổi gốc có thể đổi cây con

Trên đường 1–2–3:

- Gốc 1: cây con của 2 là {2,3}.
- Gốc 3: cây con của 2 là {2,1}.

Vì vậy tin và tout luôn gắn với một lần chọn gốc và một lần duyệt.

Nếu cấu trúc cạnh và gốc cố định, các giá trị đỉnh có thể thay đổi bao nhiêu lần cũng không làm thay đổi các đoạn Euler. Ta chỉ cần đánh số một lần.

### 2.3. Chỉ đi về cha là đủ khi đầu vào thật sự là cây

Trong cây vô hướng, từ u ta bỏ qua cạnh quay về parent[u], rồi đi đến những đỉnh còn lại. Không thể gặp một cạnh chéo dẫn sang một nhánh đã thăm, vì điều đó sẽ tạo chu trình.

Nếu đầu vào là đồ thị tổng quát, chỉ bỏ qua cha không đủ để tránh thăm lại. Thêm visited sẽ dựng một cây DFS, nhưng cây con của cây DFS đó chưa chắc là tập đối tượng mà đề ban đầu muốn truy vấn.

Cách chuyển cây con thành đoạn cần dùng đúng cấu trúc cây hoặc rừng có gốc đã được xác định.

## 3. Đánh số theo lúc DFS đi vào

Bắt đầu timer = 0.

Khi lần đầu vào u:

~~~text
tin[u] = timer
order[timer] = u
timer tăng 1
~~~

Sau đó duyệt **trọn vẹn** từng cây con của các con trực tiếp.

Khi đã xử lý xong tất cả con của u:

~~~text
tout[u] = timer
~~~

Trong quy ước này, timer **không tăng khi đi ra**.

Kết thúc DFS của cả cây:

~~~text
timer = n
order có n phần tử
tin là các chỉ số từ 0 đến n - 1, không trùng nhau
~~~

tout[u] là vị trí ngay sau toàn bộ phần của u. Nó là một biên đoạn, không nhất thiết là chỉ số của một đỉnh.

### 3.1. Mã giả đệ quy để hiểu thứ tự

~~~text
dfs(u, p):
    parent[u] = p
    tin[u] = timer
    order[timer] = u
    timer tăng 1

    với mỗi v trong danh sách kề của u:
        nếu v == p:
            bỏ qua
        depth[v] = depth[u] + 1
        dfs(v, u)

    tout[u] = timer
~~~

Gọi dfs(root, root), với depth[root] = 0.

Mã giả này thể hiện hai thời điểm khác nhau:

1. Gán tin ngay khi vào đỉnh.
2. Gán tout sau khi đã quay về từ tất cả con.

Nếu gán cả tin và tout ngay khi vào u, ta chưa biết cây con sẽ chiếm bao nhiêu vị trí.

Kỹ thuật tạo thứ tự và hai mốc theo DFS được giới thiệu trong [USACO Guide — Euler Tour Technique](https://usaco.guide/gold/tree-euler). Trong bài học này, mọi công thức đều dùng rõ đoạn nửa mở.

### 3.2. Tại sao dùng đoạn [l, r)?

Ký hiệu [l, r) gồm các chỉ số:

~~~text
l, l + 1, ..., r - 1
~~~

Số phần tử là r − l. Khi l = r, đoạn rỗng.

Với cây con:

~~~text
subtree(u) <-> order[tin[u] .. tout[u] - 1]
~~~

Những hệ quả thuận tiện:

| Đối tượng | Đoạn |
|---|---|
| Cây con của u | [tin[u], tout[u]) |
| Chỉ u | [tin[u], tin[u] + 1) |
| Hậu duệ của u, bỏ u | [tin[u] + 1, tout[u]) |
| Toàn bộ cây | [0, n) |
| Cây con của lá u | [tin[u], tin[u] + 1) |

Với gốc, tout[root] = n là hợp lệ. Không truy cập order[n].

### 3.3. Quy ước đoạn đóng cũng dùng được, nhưng không trộn

Có tài liệu đặt end[u] là vị trí cuối cùng còn thuộc cây con, khi đó dùng [tin[u], end[u]] và:

~~~text
size[u] = end[u] - tin[u] + 1
~~~

Trong bài học, tout[u] là biên phải bị loại trừ:

~~~text
size[u] = tout[u] - tin[u]
~~~

Hai cách chỉ khác quy ước. Lỗi xuất hiện khi tạo mốc theo cách này nhưng truy vấn bằng công thức của cách kia.

Hãy viết ý nghĩa của hàm tổng đoạn ngay cạnh định nghĩa cấu trúc dữ liệu, chẳng hạn rangeSum(l,r) trả tổng trên [l,r). Điều đó quan trọng hơn việc tên biến là tout, out hay finish.

## 4. Vì sao cây con trở thành một đoạn?

DFS xử lý xong toàn bộ một nhánh trước khi sang nhánh khác.

Khi bắt đầu dfs(u), timer đánh dấu vị trí đầu tiên dành cho u. Trong lúc lời gọi này chưa kết thúc, DFS chỉ có thể:

- Đang ở u.
- Hoặc đang ở một hậu duệ của u trong một lời gọi đệ quy bên trong.

DFS không quay về cha của u và sang một nhánh ngoài cây con trước khi xử lý xong mọi hậu duệ của u.

Do mỗi đỉnh chỉ được ghi vào lúc đi vào, tất cả vị trí được thêm từ tin[u] đến trước tout[u] chính là các đỉnh trong cây con u.

### 4.1. Chứng minh quy nạp theo cấu trúc cây

Nếu u là lá, ta chỉ ghi u một lần rồi thoát. Vì thế cây con là đoạn [tin[u], tin[u] + 1).

Nếu u có các con v1, v2, ..., vk theo thứ tự DFS:

1. Ghi u ở vị trí tin[u].
2. Ghi toàn bộ đoạn của v1.
3. Ngay sau đó ghi toàn bộ đoạn của v2.
4. Tiếp tục đến vk.

Theo giả thiết quy nạp, mỗi cây con vi đã là một đoạn. Những đoạn này được ghi liền nhau, không có đỉnh ngoài cây con u chen vào.

Hợp của vị trí u và các đoạn con tạo thành một đoạn duy nhất [tin[u], tout[u]). Đó là toàn bộ cây con u.

### 4.2. Hai chiều của phép ánh xạ

Với mọi đỉnh v:

~~~text
v thuộc cây con u
khi và chỉ khi
tin[u] <= tin[v] < tout[u]
~~~

Không chỉ có việc “mọi hậu duệ nằm trong đoạn”. Mọi đỉnh nằm trong đoạn cũng phải là hậu duệ, vì DFS chưa rời lời gọi của u trong khoảng đó.

Tính tương đương này cho phép thay tập đỉnh của cây con bằng đúng một đoạn, không cần lọc lại từng phần tử.

### 4.3. Vì sao BFS không cho tính chất tương tự?

BFS thường ghi tất cả đỉnh cùng độ sâu trước khi xuống sâu hơn. Hậu duệ của các nhánh khác nhau có thể xen kẽ trong thứ tự BFS.

Ví dụ gốc 1 có con 2 và 3; 2 có con 4, 3 có con 5. Thứ tự BFS có thể là:

~~~text
1, 2, 3, 4, 5
~~~

Cây con của 2 là {2,4}, nằm ở hai vị trí cách nhau bởi 3. Nó không tạo một đoạn.

Không thể thay DFS bằng BFS chỉ vì cả hai đều duyệt đủ n đỉnh.

## 5. Ví dụ đầy đủ với tám đỉnh

Xét cây gốc 1:

~~~mermaid
graph TD
    N1["1"] --> N2["2"]
    N1 --> N3["3"]
    N2 --> N4["4"]
    N2 --> N5["5"]
    N3 --> N6["6"]
    N6 --> N7["7"]
    N6 --> N8["8"]
~~~

Giả sử ở mỗi đỉnh ta duyệt các con theo thứ tự được vẽ từ trái sang phải.

Thứ tự ghi khi đi vào là:

~~~text
chỉ số:  0  1  2  3  4  5  6  7
order:   1  2  4  5  3  6  7  8
~~~

### 5.1. Bảng mốc và kích thước

| Đỉnh u | parent[u] | depth[u] | tin[u] | tout[u] | Kích thước cây con |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 | 8 | 8 |
| 2 | 1 | 1 | 1 | 4 | 3 |
| 3 | 1 | 1 | 4 | 8 | 4 |
| 4 | 2 | 2 | 2 | 3 | 1 |
| 5 | 2 | 2 | 3 | 4 | 1 |
| 6 | 3 | 2 | 5 | 8 | 3 |
| 7 | 6 | 3 | 6 | 7 | 1 |
| 8 | 6 | 3 | 7 | 8 | 1 |

Một số đoạn:

~~~text
subtree(2) -> [1,4) -> order[1], order[2], order[3] -> {2,4,5}
subtree(3) -> [4,8) -> {3,6,7,8}
subtree(6) -> [5,8) -> {6,7,8}
subtree(4) -> [2,3) -> {4}
~~~

Nhiều đỉnh có cùng tout bằng 8 là bình thường. Những nhánh nằm cuối thứ tự DFS có thể cùng kết thúc tại một biên.

tin phải khác nhau; tout không cần khác nhau.

### 5.2. Không dùng khoảng nhãn đỉnh thay cho khoảng Euler

Cây con của 2 gồm các nhãn 2, 4, 5. Nếu lấy các nhãn từ 2 đến 5, ta đưa cả đỉnh 3 vào nhầm.

Các nhãn đầu vào chỉ định danh đỉnh. Chúng không tự mang ý nghĩa vị trí trong cây.

Vị trí mới là tin[u]. Mọi cấu trúc đoạn phải lưu dữ liệu theo vị trí này.

### 5.3. Gắn giá trị đỉnh vào mảng

Giả sử:

~~~text
value[1..8] = 10, 20, 30, 40, 50, 60, 70, 80
~~~

Tạo mảng flat với:

~~~text
flat[tin[u]] = value[u]
~~~

Khi đó:

~~~text
chỉ số:  0   1   2   3   4   5   6   7
đỉnh:    1   2   4   5   3   6   7   8
flat:   10  20  40  50  30  60  70  80
~~~

Tổng cây con 2 trở thành:

~~~text
sum(flat[1..4)) = 20 + 40 + 50 = 110
~~~

Tổng cây con 3:

~~~text
sum(flat[4..8)) = 30 + 60 + 70 + 80 = 240
~~~

Tổng toàn cây là 360.

### 5.4. Thứ tự con có thể khác mà kết quả vẫn đúng

Nếu DFS duyệt nhánh 3 trước nhánh 2, mảng order và các mốc sẽ thay đổi. Nhưng mỗi cây con vẫn thành một đoạn.

Không cần sắp danh sách kề để kỹ thuật đúng. Chỉ cần dùng nhất quán các mốc tạo ra bởi lần DFS đang dùng.

Nếu muốn bảng minh họa hoặc đầu ra thứ tự đỉnh giống một quy tắc cố định, có thể sắp danh sách kề; bước đó có chi phí riêng. Phần lớn bài truy vấn tổng cây con chỉ cần đúng giá trị, không yêu cầu một mảng Euler cụ thể.

## 6. Những truy vấn không cần cấu trúc đoạn phức tạp

### 6.1. Kích thước cây con

Vì mỗi đỉnh ghi đúng một lần:

~~~text
subtreeSize[u] = tout[u] - tin[u]
~~~

Tính ngay sau khi DFS xong. Không cần cộng dồn lại kích thước nếu đã có hai mốc.

Nếu chỉ cần kích thước cây con và không có truy vấn đoạn khác, một DFS quy hoạch động cũng đủ. Đánh số Euler hữu ích khi muốn cùng lúc có ánh xạ đoạn hoặc kiểm tra quan hệ.

### 6.2. Kiểm tra tổ tiên

Quy ước u là tổ tiên của chính nó. Khi đó:

~~~cpp
bool isAncestor(int u, int v) {
    return tin[u] <= tin[v] && tin[v] < tout[u];
}
~~~

Để hỏi tổ tiên **thực sự**, thêm u != v.

Không thay điều kiện cuối bằng tin[v] <= tout[u]. Biên tout[u] có thể chính là tin của đỉnh đầu tiên nằm ngoài cây con.

Ví dụ tin[3] = 4 và tout[2] = 4 trong cây trên. Nếu dùng <= ở biên phải, ta nhận nhầm 2 là tổ tiên của 3.

### 6.3. Hai cây con hoặc lồng nhau hoặc rời nhau

Trong một cây có gốc:

- Nếu u là tổ tiên của v, cây con v nằm trọn trong cây con u.
- Nếu v là tổ tiên của u, chiều ngược lại.
- Nếu không đỉnh nào là tổ tiên đỉnh kia, hai cây con rời nhau.

Các đoạn Euler tương ứng cũng lồng nhau hoặc không giao nhau. Không có trường hợp giao một phần mà không chứa nhau.

Ví dụ [1,4) của đỉnh 2 và [4,8) của đỉnh 3 rời nhau. Chúng chạm một biên nhưng không có phần tử chung.

### 6.4. Tổng tĩnh bằng tổng tiền tố

Nếu giá trị không thay đổi, tạo:

~~~text
prefix[0] = 0
prefix[i + 1] = prefix[i] + flat[i]
~~~

Khi đó:

~~~text
sumSubtree(u) = prefix[tout[u]] - prefix[tin[u]]
~~~

Tiền xử lý DFS O(n), dựng flat và prefix O(n), mỗi truy vấn O(1).

Không cần Fenwick nếu đề chỉ có truy vấn trên dữ liệu tĩnh. Ngược lại, sau một cập nhật điểm, mảng prefix cũ không còn mô tả đúng mọi tổng đoạn.

## 7. Đừng nhầm các dãy đều được gọi là Euler tour

Tên gọi Euler tour thường được dùng cho nhiều cách ghi kết quả DFS. Trước khi dùng một công thức, cần biết dãy có bao nhiêu phần tử và mỗi đỉnh xuất hiện mấy lần.

| Cách ghi | Độ dài điển hình trên cây n đỉnh | Mục đích thường gặp |
|---|---:|---|
| Ghi mỗi đỉnh khi đi vào, không ghi lại khi đi ra | n | Chuyển cây con thành đoạn đếm mỗi đỉnh một lần |
| Ghi một sự kiện vào và một sự kiện ra cho mỗi đỉnh | 2n | Các mô hình sự kiện hoặc dấu cộng/trừ |
| Ghi gốc, ghi khi xuống con và ghi lại cha sau mỗi lần quay về | 2n − 1 | Euler walk dùng cho LCA qua truy vấn độ sâu nhỏ nhất |

Bài học dùng hàng đầu tiên.

### 7.1. Đường ba đỉnh cho thấy khác biệt

Với gốc 1 và đường 1–2–3:

~~~text
entry-only:       1, 2, 3
entry/exit:       +1, +2, +3, -3, -2, -1
full DFS walk:   1, 2, 3, 2, 1
~~~

Dấu + và − ở dòng giữa biểu thị loại sự kiện, không phải nhãn đỉnh âm.

Nếu lấy dãy full DFS walk rồi cộng giá trị mọi phần tử trong một khoảng, có thể tính một đỉnh nhiều lần. Không được dùng trực tiếp công thức tổng cây con của dãy n phần tử cho dãy đó.

### 7.2. Đếm giờ đi ra khác biên của preorder

Trong một mẫu DFS khác, timer tăng cả lúc vào lẫn lúc ra. Khi đó các nhãn thời gian giúp kiểm tra bao chứa, nhưng khoảng thời gian có thể dài gần gấp đôi số đỉnh cây con.

Công thức tout[u] − tin[u] bằng kích thước cây con chỉ đúng với quy ước timer tăng một lần cho mỗi đỉnh như trong bài.

### 7.3. Preorder n phần tử không tự cung cấp LCA bằng RMQ độ sâu

Euler walk dùng cho LCA ghi lại cha mỗi lần trở về, từ đó tìm đỉnh có độ sâu nhỏ nhất giữa các lần xuất hiện đầu tiên. Có thể đọc cách dựng dãy này trong [CP-Algorithms — Lowest Common Ancestor](https://cp-algorithms.com/graph/lca.html).

Nếu chỉ giữ preorder, đỉnh LCA có thể không nằm giữa hai vị trí được truy vấn.

Ví dụ cây gốc 1 có hai lá 2 và 3. Preorder là 1,2,3. Giữa vị trí của 2 và 3 chỉ có 2,3; giá trị độ sâu nhỏ nhất là 1, trong khi LCA là đỉnh 1 có độ sâu 0.

Vì vậy chọn đúng dãy cho đúng thao tác; không dùng chung tên Euler để suy rằng mọi công thức đều thay thế được cho nhau.

## 8. Dựng thứ tự bằng DFS không đệ quy

Một cây có n đỉnh có thể là một đường thẳng, làm độ sâu lời gọi DFS lên đến n. Với n khoảng 200000, không nên mặc định ngăn xếp lời gọi của môi trường đủ lớn.

Có thể mô phỏng chính xác một lời gọi DFS bằng một khung chứa:

~~~text
u: đỉnh đang xử lý
parent: cha của u
nextIndex: vị trí láng giềng tiếp theo cần xét
~~~

Ngăn xếp các khung thể hiện đường đi từ gốc đến đỉnh đang duyệt.

### 8.1. Ba hành động cần phân biệt

**Đi vào một đỉnh mới.**

Gán tin, ghi vào order, tăng timer rồi đẩy khung của đỉnh vào ngăn xếp.

**Duyệt thêm một con.**

Khung trên cùng tăng nextIndex để nhớ đã xét cạnh đó. Nếu láng giềng không phải cha, đi vào đỉnh con và tạm dừng xử lý cha.

**Đi ra sau khi hết láng giềng.**

Gán tout[u] = timer rồi bỏ khung của u. Việc này mô phỏng lúc lời gọi đệ quy trả về.

Mã giả:

~~~text
đi_vào(root)
đẩy Frame(root, root, 0)

trong khi ngăn xếp chưa rỗng:
    lấy khung trên cùng của đỉnh u

    nếu khung đã xét hết danh sách kề:
        tout[u] = timer
        bỏ khung u
        tiếp tục

    lấy láng giềng v tiếp theo
    tăng chỉ số láng giềng của khung u

    nếu v là cha:
        tiếp tục

    ghi parent[v], depth[v]
    đi_vào(v)
    đẩy Frame(v, u, 0)
~~~

Giá trị timer không giảm khi quay lui. Nó là số đỉnh đã được ghi, không phải độ sâu.

### 8.2. Vì sao không gán tout lúc đẩy đỉnh vào?

Khi vừa đẩy u, các hậu duệ của nó còn chưa được ghi. Gán tout khi đó chỉ bao phủ u hoặc một đoạn rỗng, tùy dòng lệnh.

Phải có một thời điểm “đã xử lý xong các con”. Khung có nextIndex giúp phát hiện đúng thời điểm đó.

Một mẫu dùng hai loại sự kiện ENTER và EXIT cũng có thể làm được. Khi dùng sự kiện, cần bảo đảm EXIT của u chỉ được thực thi sau mọi sự kiện trong cây con u.

### 8.3. Không đánh dấu mọi láng giềng cùng lúc thành các con đã vào

Trong một số đoạn code ngăn xếp đơn giản, người viết vừa lấy u ra đã gán tin cho tất cả con rồi mới xử lý chúng. Cách này có thể xen tin của các anh em trước khi hậu duệ của từng con được ghi.

Ví dụ gốc 1 có hai con 2,3 và 2 có con 4. Nếu gán tin theo thứ tự 1,2,3,4, cây con 2 không còn liên tiếp.

Một DFS hợp lệ cho mục tiêu này phải hoàn thành cây con 2 trước khi ghi lần vào của 3, hoặc ngược lại theo thứ tự con đã chọn.

Không chỉ cần “có dùng stack”; cần mô phỏng đúng thứ tự DFS đi vào và đi ra.

### 8.4. Lưu ý tham chiếu đến phần tử vector

Trong C++, nếu giữ Frame& frame = stack.back(), lệnh push_back có thể làm vector cấp phát lại và khiến tham chiếu mất hiệu lực.

Có thể reserve(n) để chuẩn bị dung lượng cho độ sâu tối đa. Tuy vậy, cách viết vẫn nên đọc mọi thông tin cần thiết và cập nhật frame trước khi push_back, rồi không dùng lại tham chiếu đó trong cùng lượt.

Mã đầy đủ bên dưới làm theo cách này.

## 9. Chọn cấu trúc mảng sau khi đã làm phẳng

Đánh số Euler chỉ chuyển tập đỉnh cần xử lý thành một đoạn. Cấu trúc dữ liệu tiếp theo phải phù hợp với phép toán.

| Cập nhật | Truy vấn | Hướng xử lý trên mảng Euler |
|---|---|---|
| Không có | Tổng cây con | Tổng tiền tố |
| Đổi hoặc cộng tại một đỉnh | Tổng cây con | Fenwick hoặc segment tree |
| Đổi tại một đỉnh | Min/max cây con | Segment tree |
| Cộng cho toàn cây con | Giá trị một đỉnh | Mảng hiệu hoặc Fenwick trên mảng hiệu |
| Cộng cho toàn cây con | Tổng cây con | Segment tree có lazy propagation hoặc hai Fenwick phù hợp |
| Gán cả cây con | Tổng/min/max cây con | Cấu trúc có phép gán đoạn, thường là lazy segment tree |
| Bật tắt một đỉnh | Số đỉnh đang bật trong cây con | Fenwick lưu 0/1 hoặc segment tree |

Không thể dùng “tổng đoạn bằng hiệu hai tổng tiền tố” cho mọi phép toán. Tổng có phép trừ để loại phần bên trái; min và max không có phép trừ tương tự.

Cũng không thể chỉ thay kiểu giá trị trong Fenwick tổng để hỗ trợ tùy ý phép gán đoạn. Phải xác định đúng cặp cập nhật–truy vấn trước khi chọn cấu trúc.

## 10. Fenwick với giao diện đoạn nửa mở

Bài toán minh họa chính:

- Mỗi đỉnh u có giá trị value[u].
- Truy vấn loại 1 gán value[u] = x.
- Truy vấn loại 2 hỏi tổng giá trị trong cây con u.
- Gốc và cạnh không thay đổi.

Đây là dạng thao tác của [CSES — Subtree Queries](https://cses.fi/problemset/task/1137). Các số liệu minh họa trong bài học được xây dựng riêng.

Sau khi làm phẳng:

~~~text
gán đỉnh u thành x  -> gán flat[tin[u]] thành x
tổng cây con u     -> tổng flat trên [tin[u], tout[u])
~~~

Fenwick hỗ trợ cộng thêm vào một vị trí và lấy tổng tiền tố trong O(log n). [CP-Algorithms — Fenwick Tree](https://cp-algorithms.com/data_structures/fenwick.html) trình bày các phép toán nền tảng này.

### 10.1. Đổi phép gán thành phép cộng chênh lệch

Nếu giá trị hiện tại của u là oldValue và cần gán thành x:

~~~text
delta = x - oldValue
Fenwick.add(tin[u], delta)
value[u] = x
~~~

Không gọi add(tin[u], x) cho phép gán. Lệnh đó làm giá trị mới thành oldValue + x.

Phải cập nhật lại value[u] sau khi đổi, nếu không lần gán tiếp theo sẽ tính delta từ dữ liệu cũ.

### 10.2. Định nghĩa prefixSum(r)

Trong mã:

~~~text
prefixSum(r) = flat[0] + flat[1] + ... + flat[r - 1]
~~~

Nó lấy tổng của **r phần tử đầu tiên**, tức đoạn [0,r).

Vì vậy:

~~~text
rangeSum(l,r) = prefixSum(r) - prefixSum(l)
~~~

Gốc dùng rangeSum(0,n). Lá u dùng rangeSum(tin[u],tin[u]+1).

Cách này giữ cùng quy ước nửa mở từ Euler sang truy vấn. Bên trong Fenwick vẫn có thể dùng chỉ số bắt đầu từ 1; việc chuyển chỉ số nằm trong hàm add.

### 10.3. Chỉ số 0 bên ngoài và 1 bên trong

Mảng Euler có vị trí từ 0 đến n − 1. Fenwick nội bộ dùng các ô 1 đến n.

- add(pos,delta) bắt đầu tại i = pos + 1.
- prefixSum(r) bắt đầu tại i = r.

Hai công thức có vẻ lệch nhau một đơn vị vì một hàm nhận **vị trí phần tử**, hàm kia nhận **số lượng phần tử của tiền tố**.

Không thêm +1 vào mọi lời gọi theo thói quen. Hãy bám theo giao diện đã định nghĩa.

## 11. Chương trình C++17 đầy đủ

Chương trình dùng gốc 1, DFS không đệ quy và Fenwick. Đầu vào được bảo đảm là một cây vô hướng hợp lệ.

### 11.1. Định dạng

~~~text
n q
value[1] value[2] ... value[n]
n - 1 dòng cạnh u v
q dòng truy vấn:
    1 u x    gán giá trị đỉnh u thành x
    2 u      hỏi tổng giá trị cây con u
~~~

Giới hạn minh họa:

- 1 <= n <= 200000.
- 0 <= q <= 200000.
- Nhãn đỉnh thuộc 1..n.
- Giá trị ban đầu và mọi giá trị được gán thuộc [−10^9, 10^9].
- Cấu trúc cạnh và gốc 1 cố định.

Với mỗi truy vấn loại 2, in một tổng.

Miền giá trị âm được cho phép trong bài học để kiểm tra cách tính chênh lệch. Nó không thay đổi phép ánh xạ cây con thành đoạn.

### 11.2. Mã nguồn

~~~cpp
#include <iostream>
#include <vector>

using namespace std;

struct EulerOrder {
    vector<int> tin;
    vector<int> tout;
    vector<int> parent;
    vector<int> depth;
    vector<int> order;
};

struct Frame {
    int u;
    int parent;
    int nextIndex;
};

EulerOrder buildEuler(const vector<vector<int>>& adj, int root) {
    int n = static_cast<int>(adj.size()) - 1;

    EulerOrder e{
        vector<int>(n + 1, -1),
        vector<int>(n + 1, -1),
        vector<int>(n + 1, 0),
        vector<int>(n + 1, 0),
        vector<int>(n, 0)
    };

    vector<Frame> stack;
    stack.reserve(n);

    int timer = 0;

    e.parent[root] = root;
    e.depth[root] = 0;
    e.tin[root] = timer;
    e.order[timer] = root;
    ++timer;
    stack.push_back({root, root, 0});

    while (!stack.empty()) {
        Frame& frame = stack.back();
        int u = frame.u;

        if (frame.nextIndex ==
            static_cast<int>(adj[u].size())) {
            e.tout[u] = timer;
            stack.pop_back();
            continue;
        }

        int v = adj[u][frame.nextIndex];
        ++frame.nextIndex;

        if (v == frame.parent) {
            continue;
        }

        e.parent[v] = u;
        e.depth[v] = e.depth[u] + 1;
        e.tin[v] = timer;
        e.order[timer] = v;
        ++timer;

        stack.push_back({v, u, 0});
    }

    return e;
}

class Fenwick {
private:
    int n_;
    vector<long long> bit;

public:
    explicit Fenwick(int n) : n_(n), bit(n + 1, 0) {}

    void add(int pos, long long delta) {
        for (int i = pos + 1; i <= n_; i += i & -i) {
            bit[i] += delta;
        }
    }

    long long prefixSum(int r) const {
        long long result = 0;
        for (int i = r; i > 0; i -= i & -i) {
            result += bit[i];
        }
        return result;
    }

    long long rangeSum(int l, int r) const {
        return prefixSum(r) - prefixSum(l);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    if (!(cin >> n >> q)) {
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

    EulerOrder e = buildEuler(adj, 1);

    Fenwick fenwick(n);
    for (int u = 1; u <= n; ++u) {
        fenwick.add(e.tin[u], value[u]);
    }

    while (q--) {
        int type, u;
        cin >> type >> u;

        if (type == 1) {
            long long x;
            cin >> x;

            long long delta = x - value[u];
            fenwick.add(e.tin[u], delta);
            value[u] = x;
        } else {
            cout << fenwick.rangeSum(e.tin[u], e.tout[u])
                 << '\n';
        }
    }

    return 0;
}
~~~

Các loại truy vấn được giả định thuộc đúng {1,2}. Phần else xử lý loại 2 theo hợp đồng này.

### 11.3. Phân biệt nhãn đỉnh với vị trí Euler trong mã

Trong chương trình:

- adj, value, tin, tout, parent, depth được truy cập bằng nhãn đỉnh 1..n.
- order có chỉ số 0..n−1 và chứa nhãn đỉnh.
- Fenwick nhận vị trí Euler 0..n−1 từ bên ngoài.
- bit nội bộ Fenwick dùng chỉ số 1..n.

Ví dụ cập nhật đỉnh 3 trong cây minh họa:

~~~text
nhãn đỉnh u = 3
tin[3] = 4
vị trí ngoài Fenwick = 4
ô Fenwick đầu tiên được cập nhật = 5
~~~

Không gọi fenwick.add(u,delta). Nhãn u thường không bằng tin[u].

### 11.4. Những gì được tính một lần và những gì thay đổi

Các cạnh cố định cho phép tính một lần:

~~~text
tin, tout, parent, depth, order
~~~

Mỗi truy vấn chỉ thay đổi:

~~~text
value[u] và các ô Fenwick tương ứng
~~~

Không cần dựng lại Euler sau mỗi lần đổi giá trị. Tập hậu duệ không đổi chỉ vì số lưu tại một đỉnh thay đổi.

Ngược lại, nếu thêm hoặc cắt cạnh làm thay đổi cấu trúc cây, các đoạn cũ có thể không còn mô tả đúng cây con. Trường hợp đó cần thiết kế khác.

### 11.5. Tại sao bỏ qua cha đủ trong chương trình?

Hợp đồng đầu vào là một cây, nên mỗi đỉnh ngoài gốc được tiếp cận đúng qua cha của nó. Mọi láng giềng khác đều là con.

Chương trình không phải bộ xác thực đồ thị bất kỳ. Nếu tự tạo dữ liệu kiểm thử, chỉ có n − 1 dòng cạnh chưa đủ chứng minh dữ liệu là cây; còn phải bảo đảm liên thông và không có cạnh không hợp lệ tạo chu trình hoặc lặp cạnh theo cách phá vỡ cây đơn.

Khi đề bảo đảm đầu vào là cây, không cần thêm một cấu trúc kiểm tra chỉ để xử lý trường hợp ngoài hợp đồng đó.

## 12. Theo dõi cập nhật trên ví dụ tám đỉnh

Dùng cùng cây và các giá trị 10,20,30,40,50,60,70,80.

Đầu vào:

~~~text
8 6
10 20 30 40 50 60 70 80
1 2
1 3
2 4
2 5
3 6
6 7
6 8
2 2
2 3
1 5 15
2 2
1 1 -10
2 1
~~~

Đầu ra dự kiến:

~~~text
110
240
75
305
~~~

Giải thích:

1. Cây con 2 ban đầu có 20 + 40 + 50 = 110.
2. Cây con 3 có 30 + 60 + 70 + 80 = 240.
3. Gán đỉnh 5 từ 50 thành 15, delta = −35.
4. Tổng cây con 2 giảm thành 20 + 40 + 15 = 75.
5. Gán gốc từ 10 thành −10, delta = −20.
6. Tổng toàn cây từ 360 giảm 35 rồi giảm 20, còn 305.

Cập nhật đỉnh 5 không thay đổi tổng cây con 3 vì các đoạn của nhánh 2 và nhánh 3 rời nhau.

Cập nhật gốc không thay đổi tổng cây con của một đỉnh khác gốc, vì gốc không nằm trong những đoạn đó.

### 12.1. Chứng minh đúng của lời giải tổng cây con

Có hai lớp bất biến độc lập.

**Bất biến ánh xạ.**

Với mọi u, các đỉnh cây con u nằm đúng ở các vị trí [tin[u],tout[u]). Điều này do DFS bảo đảm và không đổi trong suốt quá trình.

**Bất biến giá trị.**

Tại mọi thời điểm, mảng mà Fenwick biểu diễn có:

~~~text
flat[tin[u]] = value hiện tại của u
~~~

Ban đầu mỗi giá trị được thêm đúng vị trí. Mỗi phép gán thay oldValue bằng x thông qua delta = x − oldValue, nên bất biến được giữ.

Khi hỏi cây con u, tổng đoạn Fenwick bao gồm đúng các đỉnh của cây con và đúng giá trị hiện tại của chúng. Vì vậy đáp án đúng.

Không chỉ nói “dùng Fenwick nên đúng”: Fenwick cần được cấp đúng vị trí và đúng phần chênh lệch mới bảo toàn dữ liệu của bài cây.

## 13. Độ phức tạp và bộ nhớ

Dựng danh sách kề mất O(n) vì cây có n − 1 cạnh vô hướng, được lưu hai chiều.

Trong DFS:

- Mỗi đỉnh được đi vào và đi ra một lần.
- Mỗi phần tử trong danh sách kề được xét một lần.
- Tổng thời gian O(n).

Mã khởi tạo Fenwick bằng n lần add, mất O(n log n). Có thể dựng Fenwick tuyến tính từ flat nếu cần, nhưng không bắt buộc với giới hạn minh họa.

Mỗi truy vấn gán hoặc tổng mất O(log n).

Vì vậy, với đúng mã trên:

~~~text
Tiền xử lý: O(n log n)
Mỗi truy vấn: O(log n)
Tổng: O((n + q) log n)
Bộ nhớ: O(n)
~~~

Riêng thao tác đánh số Euler là O(n), không phải O(n log n). Hạng log trong tiền xử lý đến từ cách khởi tạo Fenwick.

### 13.1. Chiều sâu ngăn xếp tường minh

Số khung cùng lúc bằng độ sâu đường từ gốc đến đỉnh đang duyệt, nhiều nhất n. Nó được lưu trong vector trên vùng nhớ động, thay vì tạo n lời gọi hàm lồng nhau.

Trong cây hình sao, stack chỉ chứa ít khung cùng lúc dù danh sách kề gốc dài. Trong cây đường thẳng, stack có thể đạt n.

Cả hai trường hợp vẫn nằm trong O(n) bộ nhớ.

### 13.2. Kiểu số cho tổng và chênh lệch

Với tối đa 200000 đỉnh, mỗi giá trị có trị tuyệt đối không quá 10^9, trị tuyệt đối tổng không vượt:

~~~text
200000 * 1000000000 = 200000000000000
~~~

int 32 bit không đủ. Vì vậy value, bit, delta và các tổng đều dùng long long.

Phép gán trong giới hạn này có thể tạo delta tới 2 * 10^9, nhưng vẫn nên tính hoàn toàn bằng long long. Không khai báo x hay oldValue ở kiểu hẹp rồi trừ trước khi chuyển kiểu.

Nếu đề mở rộng thành cộng nhiều lần cho cả cây con, giá trị có thể tăng theo q. Phải ước lượng lại cận tổng, không dùng nguyên cận của bài gán điểm.

### 13.3. Khi nào có thể bỏ bớt mảng?

parent và depth có ích cho việc giải thích và mở rộng, nhưng bài gán điểm–tổng cây con chỉ cần tin và tout sau tiền xử lý.

order giúp ánh xạ từ vị trí về đỉnh, nhưng khởi tạo Fenwick theo vòng u rồi dùng tin[u] không bắt buộc giữ nó sau đó.

Nếu giới hạn bộ nhớ chặt, có thể bỏ dữ liệu không dùng. Tuy vậy, thay đổi phải giữ rõ hai chiều ánh xạ và không làm lẫn nhãn đỉnh với vị trí.

## 14. Cộng cả cây con nhưng chỉ hỏi một đỉnh

Xét biến thể:

~~~text
ADD_SUBTREE(u, delta): cộng delta cho mọi đỉnh trong cây con u
GET(v): hỏi giá trị hiện tại tại v
~~~

Phép Euler chuyển cập nhật thành cộng trên đoạn:

~~~text
[tin[u], tout[u])
~~~

Nếu mọi cập nhật được thực hiện trước rồi mới cần lấy toàn bộ kết quả, có thể dùng mảng hiệu.

### 14.1. Mảng hiệu trên đoạn nửa mở

Với cập nhật cộng delta vào [l,r):

~~~text
diff[l] += delta
diff[r] -= delta
~~~

Tạo diff có n + 1 phần tử để chứa được vị trí r = n.

Sau mọi cập nhật, cộng dồn:

~~~text
extra = 0
với i từ 0 đến n - 1:
    extra += diff[i]
    flat[i] += extra
~~~

Dấu trừ ở r chấm dứt tác dụng ngay trước phần tử r, đúng với việc r không nằm trong đoạn.

### 14.2. Fenwick trên mảng hiệu cho truy vấn xen kẽ

Nếu cập nhật và GET xen kẽ, dùng một Fenwick khác để lưu các thay đổi của diff:

~~~text
cộng cây con u:
    l = tin[u]
    r = tout[u]
    diffBIT.add(l, delta)
    nếu r < n:
        diffBIT.add(r, -delta)

hỏi đỉnh v:
    extra = diffBIT.prefixSum(tin[v] + 1)
    trả baseValue[v] + extra
~~~

Ở đây prefixSum(tin[v]+1) gồm diff từ 0 đến tin[v], nên cho lượng tăng đang có hiệu lực tại đúng vị trí của v.

Khi r = n, không cần thêm dấu trừ vào Fenwick n phần tử vì không có truy vấn điểm nào ở vị trí n.

### 14.3. Hai Fenwick có ý nghĩa khác nhau

Fenwick của chương trình chính lưu **giá trị theo vị trí** để cộng điểm và lấy tổng đoạn.

Fenwick của biến thể này lưu **mảng hiệu** để cộng đoạn và lấy giá trị một điểm.

Không dùng rangeSum(l,r) trên Fenwick hiệu rồi hiểu kết quả là tổng giá trị của [l,r). Đó là tổng các phần tử của mảng hiệu, không phải tổng của mảng giá trị sau cộng dồn.

Nếu cần cả cộng đoạn và hỏi tổng đoạn, phải dùng cấu trúc phù hợp như hai Fenwick theo công thức riêng hoặc segment tree có lazy propagation. Phép ánh xạ Euler vẫn giữ nguyên; phần thay đổi là cấu trúc dữ liệu trên mảng.

## 15. Cập nhật và truy vấn toàn cây con

Biến thể phổ biến hơn là:

~~~text
ADD_SUBTREE(u, delta): cộng delta cho mọi đỉnh trong cây con u
SUM_SUBTREE(u): hỏi tổng cây con u
~~~

Với n phép cập nhật xen kẽ q truy vấn, Fenwick đơn giản không đủ nếu chỉ gọi add tại một điểm. Cần cấu trúc hỗ trợ cộng đoạn và lấy tổng đoạn.

### 15.1. Hai Fenwick cho cộng đoạn, tổng đoạn

Đánh số Fenwick bên trong từ 1 đến n. Với đoạn đóng [l, r] theo chỉ số 1-based, phép cộng delta vào đoạn và truy vấn tổng đoạn có thể dùng hai Fenwick B1, B2:

~~~text
rangeAdd(l, r, delta):
    internalAdd(B1, l, delta)
    internalAdd(B1, r + 1, -delta)
    internalAdd(B2, l, delta * (l - 1))
    internalAdd(B2, r + 1, -delta * r)

prefixSum(x):
    return sum(B1, x) * x - sum(B2, x)

rangeSum(l, r):
    return prefixSum(r) - prefixSum(l - 1)
~~~

Với Euler nửa mở [tin[u], tout[u]), đổi sang 1-based:

~~~text
l = tin[u] + 1
r = tout[u]
~~~

vì vị trí 0..tout[u]−1 tương ứng ô 1..tout[u]. Nếu tout[u] = n, r = n; phép cập nhật tại r + 1 có thể bỏ qua trong Fenwick có n ô.

Công thức hai Fenwick dựa trên việc hiệu của tổng tiền tố khớp lượng tăng đã tích lũy. Không trộn với giao diện prefixSum(r) nửa mở của Fenwick điểm nếu chưa đổi chỉ số.

### 15.2. Segment tree có lazy propagation

Một segment tree lưu tổng của mỗi đoạn. Khi cập nhật bao phủ toàn bộ một nút, cộng delta nhân độ dài đoạn vào tổng nút và ghi lazy; không cần đi xuống từng lá.

Truy vấn tổng cây con u là truy vấn đoạn [tin[u], tout[u]) trên segment tree.

Segment tree thường dễ mở rộng thêm min, max, gán đoạn hoặc nhiều trường thông tin, nhưng có hằng số bộ nhớ lớn hơn Fenwick.

Euler chỉ trả lời phần ánh xạ. Fenwick hoặc segment tree trả lời phần dữ liệu động. Cần chọn cấu trúc theo cặp cập nhật và truy vấn, không theo tên của kỹ thuật flatten.

### 15.3. Cập nhật đỉnh và tổng cây con là trường hợp đơn giản hơn

Nếu chỉ có gán điểm và tổng đoạn, Fenwick một cây như mã trước là đủ. Không cần lazy propagation. Cấu trúc đơn giản thường dễ kiểm tra chỉ số và chênh lệch hơn.

## 16. Quan hệ tổ tiên, LCA và cây con

Euler preorder cho phép kiểm tra tổ tiên trong O(1), nhưng không tự trả lời LCA.

### 16.1. Kiểm tra tổ tiên bằng đoạn

Với các mốc đã có:

~~~cpp
bool ancestor(int u, int v) {
    return tin[u] <= tin[v] && tin[v] < tout[u];
}
~~~

Đây là quan hệ không nghiêm ngặt: ancestor(u,u) là true. Để hỏi tổ tiên thực sự, thêm điều kiện u khác v.

Nếu v nằm ngoài cây con u, tin[v] lớn hơn hoặc bằng tout[u], hoặc nhỏ hơn tin[u] khi thuộc nhánh trước.

### 16.2. LCA bằng binary lifting

Có thể tiền xử lý up[j][u], tổ tiên 2^j bước của u, cùng depth. Sau đó:

1. Nếu u là tổ tiên v, trả u.
2. Nếu v là tổ tiên u, trả v.
3. Nâng u và v từ bước lớn xuống nhỏ khi hai tổ tiên tương ứng khác nhau.
4. Trả parent[u].

Euler tin/tout giúp kiểm tra hai điều kiện đầu và xác định tổ tiên nhanh. Binary lifting thêm O(n log n) bộ nhớ và O(log n) mỗi truy vấn.

### 16.3. LCA bằng Euler walk và RMQ

Một cách khác ghi full DFS walk, lưu depth mỗi lần xuất hiện, rồi trả lời LCA bằng RMQ trên đoạn giữa lần xuất hiện đầu tiên của u và v.

Đây là dãy khác với preorder n phần tử. Nếu chỉ giữ preorder, đỉnh LCA có thể không nằm giữa hai vị trí được truy vấn.

Ví dụ cây gốc 1 có hai lá 2 và 3. Preorder là 1,2,3; giữa vị trí của 2 và 3 không có lần xuất hiện lại của 1, trong khi LCA là 1. Vì vậy phải chọn đúng dãy cho đúng thao tác.

| Nhu cầu | Đại diện phù hợp |
|---|---|
| Cây con thành đoạn | Preorder entry-only, n vị trí |
| Tổ tiên O(1) | tin/tout của preorder |
| LCA với binary lifting | tin/tout + bảng up |
| LCA với RMQ Euler walk | Dãy full walk + độ sâu |

Không cần dựng cả ba dãy nếu đề chỉ dùng một loại truy vấn.

## 17. Rừng hoặc nhiều truy vấn gốc

### 17.1. Cây có nhiều gốc là rừng

Nếu đầu vào là rừng c thành phần và mỗi thành phần có một gốc riêng, có hai cách:

- Chạy DFS từ từng gốc, dùng timer chung 0..n−1.
- Thêm siêu gốc 0 nối tới mỗi gốc thật rồi chạy một DFS, nhưng không để siêu gốc trở thành đối tượng được hỏi.

Với timer chung, mỗi cây con trong từng thành phần vẫn là đoạn. Toàn bộ forest là hợp của c đoạn gốc rời nhau.

Cần khởi tạo parent và visited để không bỏ sót thành phần. Không gọi một DFS duy nhất từ đỉnh 1 nếu rừng có các đỉnh không tới được từ 1.

### 17.2. Cấu trúc cạnh động

Thêm một cạnh nối hai cây có thể đổi parent và toàn bộ tổ chức cây con sau khi chọn lại gốc. Mốc Euler cũ chỉ đúng cho cấu trúc cũ.

Không cập nhật cạnh rồi tiếp tục dùng tin/tout cũ. Các bài dynamic tree cần kỹ thuật riêng như link-cut tree hoặc Euler tour tree.

### 17.3. Đổi gốc của cùng một cây

Nếu đề hỏi cây con theo nhiều gốc khác nhau trên cùng cây, một lần flatten theo gốc cố định không trực tiếp trả lời mọi cây con mới.

Một số bài có thể biến đổi: nếu u là tổ tiên cũ của gốc mới g, phần cây con theo gốc mới đôi khi là phần bù của cây con của đứa con trên đường u đến g. Nhưng phải xác định đúng đường đi và rễ cũ; không tự dùng đoạn cũ cho truy vấn đã đổi gốc.

### 17.4. Nén nhãn đỉnh

Nếu đỉnh là chuỗi hoặc số lớn, ánh xạ sang 1..n trước khi tạo danh sách kề. Các mốc Euler dựa trên chỉ số nội bộ.

Nếu input tuyên bố n đỉnh nhưng một số chỉ xuất hiện trong danh sách giá trị, vẫn phải tạo vị trí cho chúng. Không suy n từ số nhãn xuất hiện trong cạnh.

## 18. Kiểm tra tính hợp lệ của dữ liệu cây

Đề thi thường bảo đảm input là cây, nhưng khi tự viết bộ sinh hoặc lời giải tham chiếu, có thể kiểm tra:

1. Có đúng n đỉnh trong miền nhãn.
2. Có n − 1 cạnh.
3. DFS hoặc BFS từ gốc thăm đủ n đỉnh.
4. Không thấy cạnh dẫn đến một đỉnh đã thăm ngoài cạnh cha.
5. Nếu có n − 1 cạnh và liên thông, đồ thị là cây.

Mã lời giải chính không nhất thiết phải chạy các kiểm tra này nếu đề đã bảo đảm. Cạnh song song trong input n − 1 cạnh có thể tạo chu trình hai cạnh và làm một đỉnh khác bị cô lập, khiến cách chỉ bỏ qua cha không còn đủ.

## 19. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân cần kiểm tra | Ca nhỏ gợi ý |
|---|---|---|
| Tổng cây con thiếu chính nó | Dùng [tin+1,tout) thay vì [tin,tout) | Lá có giá trị 5 |
| Tổng cây con gồm nhánh bên | tout gán quá sớm hoặc DFS đẩy mọi con cùng lúc | Gốc có hai nhánh, một nhánh có cháu |
| Kích thước cây con sai 1 | Trộn đoạn đóng với nửa mở | Cây đường 3 đỉnh |
| Cập nhật sai sau lần gán thứ hai | Không lưu value[u] mới | Gán cùng một đỉnh hai lần |
| Cập nhật đúng nhưng tổng sai | Gọi fenwick.add(u,delta) thay vì add(tin[u],delta) | Nhãn và tin khác nhau |
| Tổng âm hoặc lớn bị sai | Dùng int cho value, delta hoặc bit | Tất cả giá trị 10^9 |
| Chương trình treo hoặc stack overflow | DFS đệ quy trên cây đường dài | n lớn, cạnh i–i+1 |
| tout[root] bị truy cập như đỉnh | Dùng order[tout[u]] thay vì biên phải loại trừ | Cây con gốc |
| Nhầm LCA | Dùng preorder n phần tử như full Euler walk | Hai lá khác nhánh |
| Bỏ sót đỉnh trong rừng | Chỉ DFS từ một gốc | Hai thành phần rời |
| Cây con không liên tiếp | Dùng BFS hoặc DFS sai thứ tự vào | Gốc–hai nhánh có cháu |

Khi có sai số, in tạm u, tin[u], tout[u], value[u] và các đỉnh trong order[tin[u] .. tout[u]). So với tập hậu duệ tạo bằng BFS chậm để tách lỗi flatten khỏi lỗi Fenwick.

## 20. Bộ kiểm thử có mục đích

Các ca dưới đây dùng định dạng chương trình Fenwick ở phần 11. Kết quả dự kiến được tính bằng tay; bài học không khẳng định mã đã được chạy hoặc chấp nhận bởi hệ thống chấm.

### Ca A: một đỉnh

~~~text
1 4
7
2 1
1 1 9
2 1
2 1
~~~

Kỳ vọng:

~~~text
7
9
9
~~~

Cây con gốc và cây con lá đều là đoạn một phần tử.

### Ca B: cây đường và cập nhật lá

~~~text
3 5
1 2 3
1 2
2 3
2 2
1 3 10
2 2
1 1 -4
2 1
~~~

Kỳ vọng:

~~~text
5
12
8
~~~

Cây con 2 là {2,3}; cập nhật đỉnh 3 phải ảnh hưởng tổng đó, còn cập nhật gốc chỉ thay tổng toàn cây.

### Ca C: hai nhánh có cháu

~~~text
5 4
10 20 30 40 50
1 2
1 3
2 4
3 5
2 2
2 3
1 4 0
2 2
~~~

Kỳ vọng:

~~~text
70
90
30
~~~

Cây con 2 = {2,4}, cây con 3 = {3,5}; cập nhật 4 không ảnh hưởng cây con 3.

### Ca D: gán cùng đỉnh hai lần

~~~text
2 5
5 6
1 2
2 1
1 2 10
1 2 3
2 1
2 2
~~~

Kỳ vọng:

~~~text
11
8
3
~~~

Delta của lần gán thứ hai là 3 − 10, không phải 3.

### Ca E: gốc có hai nhánh

~~~text
5 3
1 1 1 1 1
1 2
1 3
2 4
3 5
2 1
2 2
2 3
~~~

Kỳ vọng:

~~~text
5
2
2
~~~

Cây con của gốc gồm mọi đỉnh; cây con 2 và 3 không lẫn nhau.

### Ca F: giá trị lớn và âm

~~~text
3 3
1000000000 -1000000000 1000000000
1 2
1 3
2 1
1 2 1000000000
2 1
~~~

Kỳ vọng:

~~~text
1000000000
3000000000
~~~

Tổng sau cập nhật vượt int 32 bit.

### Ca G: kiểm tra mốc nửa mở

Với cây đường 1–2–3 và gốc 1:

~~~text
tin[1] = 0, tout[1] = 3
tin[2] = 1, tout[2] = 3
tin[3] = 2, tout[3] = 3
~~~

Cây con 2 là [1,3), không phải [1,2). Đỉnh 3 vẫn thuộc vì 2 < 3.

### Ca H: kiểm tra stack

Sinh cây đường 1–2, 2–3, ..., (n−1)–n với n lớn theo giới hạn. DFS ngăn xếp tường minh phải hoàn thành; DFS đệ quy có thể vượt stack của môi trường.

### Ca I: rừng nhiều gốc

Nếu đề cho hai cây độc lập {1,2} và {3,4}, chạy DFS từ cả hai gốc với timer chung. Mỗi cây con trong mỗi thành phần phải thành đoạn; không được bỏ {3,4} chỉ vì bắt đầu từ 1.

Ca này dành cho biến thể rừng, không phải input cây n−1 cạnh của chương trình chính.

## 21. Đối chiếu bằng lời giải chậm

Để kiểm tra flatten và Fenwick, xây lời giải tham chiếu:

- Giữ cây gốc và mảng value hiện tại.
- Với truy vấn gán, cập nhật value[u].
- Với truy vấn tổng cây con u, chạy DFS từ u trên cây gốc, chỉ đi tới các con theo parent, rồi cộng trực tiếp.
- So từng đáp án với chương trình nhanh.

Với n nhỏ, lời giải chậm O(nq) đủ phát hiện mốc tout sai, không bao gồm u, cập nhật sai chênh lệch hoặc đáp án ghi nhầm.

Để kiểm tra trực tiếp ánh xạ, tạo tập hậu duệ[u], lấy các vị trí tin[v] và kiểm tra chúng đúng bằng tập số nguyên [tin[u], tout[u]).

### 21.1. Bất biến sau mỗi cập nhật

Sau bất kỳ dãy gán nào, kiểm tra với mọi u:

~~~text
Fenwick.rangeSum(tin[u], tout[u])
=
tổng value[v] với v thuộc cây con u
~~~

Ngoài ra, tại mỗi vị trí p phải có:

~~~text
flat[p] = value[order[p]]
~~~

Những kiểm tra này tách lỗi dữ liệu mảng khỏi lỗi xác định cây con.

### 21.2. Biến đổi giữ kết quả

Với cùng cây và giá trị:

- Đảo thứ tự hai con có thể đổi tin/tout nhưng không đổi tổng cây con.
- Đổi nhãn đỉnh bằng một hoán vị và đổi cạnh, giá trị, truy vấn tương ứng không đổi kết quả.
- Thay Fenwick bằng segment tree đúng phép toán không đổi kết quả.

Nếu tổng thay đổi khi chỉ đổi thứ tự kề, lỗi thường nằm ở ánh xạ đoạn hoặc khởi tạo dữ liệu theo nhãn thay vì theo tin.

## 22. Đọc kết quả chấm để sửa lỗi

| Biểu hiện | Kiểm tra trước tiên |
|---|---|
| Sai tất cả truy vấn cây con lá | Đoạn có bao gồm [tin[u], tin[u]+1) không? |
| Sai riêng cây con ở nhánh cuối | tout có phải biên sau cùng không, có truy cập order[tout] không? |
| Sai khi gốc có hai nhánh | DFS có ghi hết cây con một con trước khi ghi con kế tiếp không? |
| Sai sau cập nhật điểm | Delta và value[u] hiện tại có đồng bộ không? |
| Sai khi nhãn u lớn nhưng tin[u] khác nhiều | Có dùng tin[u] cho Fenwick không? |
| Sai tổng lớn | Kiểu long long đã dùng xuyên suốt chưa? |
| Runtime hoặc stack overflow | Có đang dùng DFS đệ quy trên cây sâu không? |
| Sai khi đổi thứ tự cạnh | Kết quả có phụ thuộc order thay vì mốc được tạo nhất quán không? |
| Sai khi dùng RMQ LCA | Có nhầm preorder entry-only với full Euler walk không? |
| Bỏ sót thành phần | Rừng có được DFS từ tất cả gốc chưa? |
| Cập nhật cây con sai ở biên r = n | Mảng hiệu hoặc Fenwick có xử lý biên đúng không? |
| Fenwick tổng điểm đúng nhưng cộng đoạn sai | Đang dùng nhầm giao diện một Fenwick cho hai Fenwick hiệu không? |

Sửa lỗi theo mốc trung gian: trước hết in order, tin, tout; sau đó kiểm tra flat; cuối cùng kiểm tra Fenwick. Không thay toàn bộ cấu trúc dữ liệu trước khi biết lớp nào sai.

## 23. Bài tự luyện về quy ước đoạn

### Tình huống 1

Cây gốc 1 có các cạnh:

~~~text
1–2, 1–3, 2–4, 2–5
~~~

Duyệt con tăng dần. Hãy viết order, tin, tout và đoạn cây con của 2.

### Tình huống 2

Giá trị ban đầu là 1 tại mọi đỉnh. Cộng 7 vào đỉnh 4 rồi hỏi tổng cây con 2 và cây con 3. Xác định truy vấn đoạn và đáp án.

### Tình huống 3

Cần cộng 5 cho mọi đỉnh trong cây con 2 rồi hỏi giá trị đỉnh 5 và tổng cây con 1. Chọn giữa mảng hiệu, Fenwick hiệu và segment tree tùy việc cập nhật có xen kẽ truy vấn hay không.

### Tình huống 4

Cần kiểm tra 2 là tổ tiên của 3 và 3 là tổ tiên của 4 trên cây có gốc 1. Dùng tin/tout, không dùng khoảng nhãn.

## 24. Tự đối chiếu

### Tình huống 1

Order là:

~~~text
1, 2, 4, 5, 3
~~~

Các mốc:

| u | tin | tout | Đoạn |
|---:|---:|---:|---|
| 1 | 0 | 5 | [0,5) |
| 2 | 1 | 4 | [1,4) |
| 4 | 2 | 3 | [2,3) |
| 5 | 3 | 4 | [3,4) |
| 3 | 4 | 5 | [4,5) |

Cây con 2 là {2,4,5}, không gồm 3.

### Tình huống 2

Cây con 2 ban đầu có ba đỉnh, tổng 3. Cộng 7 vào đỉnh 4 làm tổng thành 10. Cây con 3 vẫn có tổng 1 nếu 3 là lá.

Đoạn cập nhật chỉ là [tin[4], tin[4]+1), không phải cả cây con 2.

### Tình huống 3

Nếu mọi cập nhật diễn ra trước một lượt lấy kết quả, mảng hiệu là đủ. Nếu cập nhật và truy vấn xen kẽ, Fenwick hiệu trả giá trị một điểm trong O(log n). Nếu cần tổng cây con sau cập nhật đoạn, dùng hai Fenwick hoặc lazy segment tree.

Không chọn Fenwick điểm đơn vì nó hỗ trợ cộng một điểm, không cộng toàn bộ đoạn.

### Tình huống 4

Dùng:

~~~text
ancestor(u,v) = tin[u] <= tin[v] < tout[u]
~~~

Các mốc phải được tạo theo cùng gốc 1. So sánh u và v theo nhãn không cho biết quan hệ tổ tiên.

## 25. Bản ghi lời giải nên có gì?

Một lời giải rõ ràng nên nêu:

1. Gốc và định nghĩa cây con, có bao gồm u hay không.
2. Quy ước mốc: tin lúc đi vào, tout là biên sau khi xử lý xong, đoạn [tin,tout).
3. Vì sao DFS làm toàn bộ cây con xuất hiện liên tiếp.
4. Ánh xạ flat[tin[u]] = value[u].
5. Cấu trúc dữ liệu cho cập nhật và truy vấn trên đoạn.
6. Chỉ số nhãn đỉnh, Euler bên ngoài và Fenwick bên trong.
7. Độ phức tạp tiền xử lý, mỗi truy vấn và bộ nhớ.
8. Giới hạn khi cạnh động, đổi gốc, đồ thị không phải cây hoặc dùng dãy Euler khác.

Không cần gọi mọi dãy duyệt DFS là cùng một Euler tour. Tên gọi không thay cho định nghĩa số lần xuất hiện và thời điểm tăng timer.

## 26. Tài liệu đọc thêm

- [USACO Guide — Euler Tour Technique](https://usaco.guide/gold/tree-euler): biến cây con thành đoạn liên tiếp bằng DFS.
- [CSES — Subtree Queries](https://cses.fi/problemset/task/1137): bài cập nhật điểm và tổng cây con.
- [CP-Algorithms — Fenwick Tree](https://cp-algorithms.com/data_structures/fenwick.html): tổng tiền tố, cập nhật điểm và các biến thể.
- [CP-Algorithms — Lowest Common Ancestor](https://cp-algorithms.com/graph/lca.html): Euler walk và các cách xử lý LCA.

Khi mọi cây con được biểu diễn bằng [tin[u], tout[u]), phần còn lại của bài toán trở thành chọn đúng cấu trúc dữ liệu trên mảng. Quy ước đoạn nhất quán giúp tránh lỗi ở biên, cập nhật và cách diễn giải kết quả.
