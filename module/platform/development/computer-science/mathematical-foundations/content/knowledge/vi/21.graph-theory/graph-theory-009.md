# Đồ thị hai phía và các cách nhận biết về mặt toán học

Một đồ thị hai phía là đồ thị mà các đỉnh có thể được chia thành hai nhóm sao cho mọi cạnh đều nối một đỉnh của nhóm này với một đỉnh của nhóm kia. Cách chia đó gọi là **phân hoạch hai phía**. Một cách nhìn tương đương là tô mỗi đỉnh bằng một trong hai màu sao cho hai đầu của mọi cạnh luôn khác màu.

Điều kiện tô màu dẫn đến một đặc trưng quan trọng: một đồ thị vô hướng là hai phía khi và chỉ khi nó không chứa chu trình có độ dài lẻ. Vì vậy, ta có thể nhận biết đồ thị hai phía bằng cách tìm phân hoạch, kiểm tra khả năng tô hai màu, kiểm tra chu trình lẻ hoặc chạy BFS/DFS để phát hiện xung đột màu.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, lý thuyết đồ thị cung cấp mô hình toán học cho quan hệ, mạng kết nối, phân công và thuật toán. Bài học này xây dựng định nghĩa đồ thị hai phía, chứng minh các đặc trưng tương đương, trình bày cách kiểm tra bằng thuật toán tuyến tính theo số đỉnh và cạnh, rồi liên hệ với ma trận kề, ghép cặp và bài toán phân công.

## 1. Định nghĩa đồ thị hai phía

Xét đồ thị vô hướng:

\[
G=(V,E)
\]

trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh. Trong bài học, ta xét đồ thị hữu hạn, vô hướng và không có khuyên (cạnh nối một đỉnh với chính nó). Cạnh không có hướng nên \(\{u,v\}\) và \(\{v,u\}\) là cùng một cạnh.

Đồ thị \(G\) được gọi là **đồ thị hai phía** (bipartite graph) nếu tồn tại hai tập \(V_0,V_1\) thỏa mãn:

\[
V_0\cap V_1=\varnothing,\qquad
V_0\cup V_1=V
\]

và mọi cạnh đều có một đầu thuộc \(V_0\), đầu còn lại thuộc \(V_1\). Nói cách khác:

\[
\boxed{
\forall\{u,v\}\in E,\quad
(u\in V_0\land v\in V_1)
\ \lor\
(u\in V_1\land v\in V_0)
}
\]

Ta gọi \((V_0,V_1)\) là một **phân hoạch hai phía** của \(G\).

Điều kiện này cũng có thể viết:

\[
E\subseteq
\{\{u,v\}\mid u\in V_0,\ v\in V_1\}
\]

Không có cạnh nào nối hai đỉnh cùng thuộc \(V_0\), hoặc cùng thuộc \(V_1\).

### 1.1. Ví dụ cơ bản

Xét:

\[
V=\{a,b,c,d,e\}
\]

và:

\[
E=\{\{a,b\},\{a,c\},\{b,d\},\{c,d\},\{c,e\}\}
\]

Ta chọn:

\[
V_0=\{a,d,e\},\qquad V_1=\{b,c\}
\]

Mỗi cạnh đều nối hai tập:

- \(a-b\): \(a\in V_0\), \(b\in V_1\).
- \(a-c\): \(a\in V_0\), \(c\in V_1\).
- \(b-d\): \(b\in V_1\), \(d\in V_0\).
- \(c-d\): \(c\in V_1\), \(d\in V_0\).
- \(c-e\): \(c\in V_1\), \(e\in V_0\).

Vậy \(G\) là đồ thị hai phía.

Nếu thêm cạnh \(\{b,c\}\), hai đỉnh \(b,c\) cùng thuộc \(V_1\), nên phân hoạch trên không còn hợp lệ. Hơn nữa, các cạnh \(a-b\), \(b-c\), \(c-a\) tạo thành một chu trình độ dài 3. Đồ thị mới không thể là đồ thị hai phía.

### 1.2. Đồ thị hai phía không nhất thiết có hai thành phần liên thông

Từ “hai phía” nói về hai nhóm đỉnh trong một phân hoạch, không phải số thành phần liên thông của đồ thị.

Một đồ thị hai phía có thể liên thông hoặc không liên thông. Mỗi thành phần liên thông có thể được tô hai màu độc lập. Đỉnh cô lập không có cạnh nên có thể đặt vào một trong hai phía.

## 2. Cách nhìn bằng tô màu hai màu

Ta có thể gán cho mỗi đỉnh một trong hai màu, ký hiệu 0 và 1. Một cách tô được gọi là **tô màu hợp lệ** nếu mọi cạnh có hai đầu khác màu:

\[
\boxed{
\forall\{u,v\}\in E,\quad
color(u)\ne color(v)
}
\]

Đồ thị hai phía chính là đồ thị tô được bằng hai màu theo quy tắc này.

Nếu đặt:

\[
V_0=\{v\in V\mid color(v)=0\}
\]

và:

\[
V_1=\{v\in V\mid color(v)=1\}
\]

thì một phép tô hợp lệ tạo ra phân hoạch hai phía. Ngược lại, từ phân hoạch hai phía, ta tô tất cả đỉnh trong \(V_0\) màu 0 và tất cả đỉnh trong \(V_1\) màu 1.

Do đó:

\[
\boxed{
G\text{ hai phía}
\iff
G\text{ tô được bằng hai màu}
}
\]

Đây là tiêu chuẩn trực tiếp, thường được dùng trong thuật toán BFS hoặc DFS.

### 2.1. Tô màu theo chẵn lẻ khoảng cách

Trong một thành phần liên thông, chọn đỉnh gốc \(s\). Nếu đồ thị hai phía, mọi đường đi từ \(s\) đến một đỉnh \(v\) đều có độ dài cùng tính chẵn lẻ.

Ta có thể chia:

\[
V_0=\{v\mid dist(s,v)\text{ chẵn}\}
\]

\[
V_1=\{v\mid dist(s,v)\text{ lẻ}\}
\]

Trong đó \(dist(s,v)\) là độ dài đường đi ngắn nhất từ \(s\) đến \(v\).

Vì mỗi cạnh nối hai lớp khoảng cách có tính chẵn lẻ đối nhau, hai đầu cạnh nhận hai màu khác nhau. Nếu có cạnh nối hai đỉnh cùng tính chẵn lẻ, đồ thị không thể được tô hai màu theo cách này; trong một đồ thị không có chu trình lẻ, xung đột đó không thể xảy ra.

Với đồ thị không liên thông, ta chọn một gốc riêng trong mỗi thành phần.

## 3. Đặc trưng bằng chu trình chẵn và chu trình lẻ

Một **chu trình** là đường đi khép kín không lặp lại đỉnh, ngoại trừ đỉnh đầu cũng là đỉnh cuối. Độ dài chu trình là số cạnh trên chu trình.

Đặc trưng quan trọng nhất của đồ thị hai phía là:

\[
\boxed{
G\text{ hai phía}
\iff
G\text{ không chứa chu trình độ dài lẻ}
}
\]

Tương đương, mọi chu trình trong đồ thị hai phía đều có độ dài chẵn.

### 3.1. Chiều thuận: đồ thị hai phía không có chu trình lẻ

Giả sử \(G\) có phân hoạch \((V_0,V_1)\). Khi đi dọc theo một cạnh, ta luôn chuyển từ \(V_0\) sang \(V_1\), hoặc từ \(V_1\) sang \(V_0\).

Vì vậy, khi đi theo một chu trình, các đỉnh lần lượt thuộc hai phía:

\[
V_0,V_1,V_0,V_1,\ldots
\]

Để quay về đỉnh xuất phát và phía ban đầu, số lần chuyển phía phải là số chẵn. Mỗi lần chuyển tương ứng với một cạnh, nên chu trình có độ dài chẵn.

Do đó, đồ thị hai phía không thể chứa chu trình lẻ.

### 3.2. Chiều nghịch: không có chu trình lẻ thì đồ thị hai phía

Giả sử \(G\) không có chu trình lẻ. Ta chứng minh có thể tô hai màu.

Xét riêng từng thành phần liên thông và chọn một đỉnh gốc \(s\). Tô một đỉnh \(v\) theo tính chẵn lẻ của khoảng cách ngắn nhất từ \(s\):

- Màu 0 nếu \(dist(s,v)\) chẵn.
- Màu 1 nếu \(dist(s,v)\) lẻ.

Ta cần chứng minh mọi cạnh \(\{u,v\}\) nối hai đỉnh khác màu.

Giả sử ngược lại rằng \(u,v\) có cùng màu. Khi đó \(dist(s,u)\) và \(dist(s,v)\) cùng tính chẵn lẻ.

Lấy một cây BFS của thành phần đang xét. Đường đi duy nhất trong cây BFS nối \(u\) với \(v\) có độ dài chẵn, vì độ dài đường đi này bằng:

\[
dist(s,u)+dist(s,v)-2dist(s,w)
\]

với \(w\) là tổ tiên chung thấp nhất của \(u,v\) trong cây BFS. Biểu thức trên là số chẵn do hai khoảng cách đầu cùng tính chẵn lẻ.

Cạnh \(\{u,v\}\) không thể là cạnh của cây BFS vì cạnh cây luôn nối hai mức liên tiếp, tức hai đỉnh khác màu. Ghép cạnh \(\{u,v\}\) với đường đi chẵn trong cây tạo thành một chu trình lẻ. Điều này trái với giả thiết đồ thị không có chu trình lẻ.

Vậy mọi cạnh đều nối hai màu khác nhau. Ta thu được một phép tô hợp lệ và một phân hoạch hai phía.

Suy ra đồ thị là hai phía.

### 3.3. Hệ quả

- Có một chu trình lẻ là đủ để kết luận đồ thị không hai phía.
- Không có chu trình lẻ là điều kiện cần và đủ để đồ thị hai phía.
- Chỉ kiểm tra không có tam giác là chưa đủ: chu trình 5 cạnh cũng là chu trình lẻ.
- Chu trình chẵn không gây cản trở tính hai phía.

## 4. Ví dụ nhận biết qua chu trình

### 4.1. Chu trình \(C_4\)

Xét chu trình:

\[
v_1-v_2-v_3-v_4-v_1
\]

Có thể chọn:

\[
V_0=\{v_1,v_3\},\qquad
V_1=\{v_2,v_4\}
\]

Mọi cạnh đều nối hai tập, nên \(C_4\) là đồ thị hai phía.

### 4.2. Chu trình \(C_5\)

Xét chu trình:

\[
v_1-v_2-v_3-v_4-v_5-v_1
\]

Nếu tô \(v_1\) màu 0 thì lần lượt phải tô:

\[
v_2:1,\quad v_3:0,\quad v_4:1,\quad v_5:0
\]

Nhưng cạnh cuối \(v_5-v_1\) nối hai đỉnh cùng màu 0. Mâu thuẫn. Vì \(C_5\) là chu trình lẻ, nó không phải đồ thị hai phía.

### 4.3. Cây luôn là đồ thị hai phía

Cây là đồ thị liên thông không có chu trình. Vì cây không có bất kỳ chu trình nào, nó đương nhiên không có chu trình lẻ. Theo đặc trưng ở trên, mọi cây đều là đồ thị hai phía.

Có thể tô màu cây bằng cách chọn một gốc và tô theo chẵn lẻ độ sâu:

- Đỉnh ở độ sâu chẵn thuộc phía 0.
- Đỉnh ở độ sâu lẻ thuộc phía 1.

Ví dụ, cây có gốc \(r\), các con của \(r\) ở phía 1, các cháu ở phía 0, và cứ thế luân phiên.

Một rừng (hợp rời của nhiều cây) cũng là đồ thị hai phía.

## 5. Đồ thị hai phía đầy đủ

Đồ thị hai phía đầy đủ ký hiệu:

\[
K_{m,n}
\]

là đồ thị có hai phía gồm \(m\) và \(n\) đỉnh, trong đó mọi đỉnh ở phía thứ nhất đều nối với mọi đỉnh ở phía thứ hai, và không có cạnh nội bộ trong từng phía.

Số cạnh là:

\[
\boxed{|E|=mn}
\]

Mỗi đỉnh phía thứ nhất có bậc \(n\), còn mỗi đỉnh phía thứ hai có bậc \(m\).

Ví dụ \(K_{2,3}\) có:

- Phía thứ nhất: \(u_1,u_2\).
- Phía thứ hai: \(v_1,v_2,v_3\).
- Sáu cạnh: \(u_i v_j\) với \(i\in\{1,2\}\), \(j\in\{1,2,3\}\).

Đồ thị \(K_{m,n}\) là hai phía theo định nghĩa. Nếu \(m,n\ge2\), đồ thị có chu trình 4 cạnh. Nếu \(m=1\) hoặc \(n=1\), đồ thị là hình sao và không có chu trình.

Đồ thị hai phía bất kỳ là đồ thị con của một đồ thị hai phía đầy đủ \(K_{m,n}\) trên cùng hai phía: nó có thể thiếu một số cạnh nối chéo, nhưng không được thêm cạnh bên trong một phía.

## 6. Nhận biết bằng ma trận kề

Với đồ thị vô hướng có thứ tự đỉnh cố định, **ma trận kề** \(A\) được định nghĩa:

\[
A_{ij}=
\begin{cases}
1,&\text{nếu có cạnh nối }v_i\text{ với }v_j\\
0,&\text{nếu không có cạnh}
\end{cases}
\]

Nếu đồ thị hai phía có phân hoạch \(V_0,V_1\), ta sắp thứ tự các đỉnh sao cho các đỉnh phía 0 đứng trước, phía 1 đứng sau. Khi đó ma trận kề có dạng khối:

\[
\boxed{
A=
\begin{bmatrix}
0&B\\
B^T&0
\end{bmatrix}
}
\]

Trong đó:

- Khối 0 ở góc trên trái biểu thị không có cạnh giữa các đỉnh \(V_0\).
- Khối 0 ở góc dưới phải biểu thị không có cạnh giữa các đỉnh \(V_1\).
- \(B\) mô tả cạnh nối từ \(V_0\) sang \(V_1\).
- \(B^T\) xuất hiện vì đồ thị vô hướng có ma trận kề đối xứng.

Vì vậy, một đồ thị vô hướng là hai phía khi và chỉ khi có thể hoán vị hàng và cột của ma trận kề đồng thời để đưa ma trận về dạng khối trên.

Tiêu chuẩn ma trận hữu ích khi biểu diễn đồ thị bằng đại số tuyến tính. Tuy nhiên, để tìm thứ tự đỉnh tạo dạng khối, ta vẫn cần xác định hai phía, thường bằng BFS hoặc DFS.

## 7. Kiểm tra đồ thị hai phía bằng BFS

BFS (Breadth-First Search, tìm kiếm theo chiều rộng) duyệt đồ thị theo từng lớp khoảng cách. Ta có thể dùng hai màu để kiểm tra mọi cạnh.

### 7.1. Ý tưởng

- Khởi tạo tất cả đỉnh ở trạng thái chưa tô.
- Chọn một đỉnh chưa tô làm gốc, gán màu 0.
- Duyệt BFS từ đỉnh đó.
- Với mỗi cạnh \(u-v\):
  - Nếu \(v\) chưa tô, gán màu ngược với \(u\).
  - Nếu \(v\) đã tô cùng màu với \(u\), phát hiện xung đột và kết luận không hai phía.
- Tiếp tục với đỉnh chưa tô khác để xử lý mọi thành phần liên thông.
- Nếu không có xung đột, màu đã gán tạo thành phân hoạch hai phía.

### 7.2. Giả mã

~~~text
isBipartite(G):
    for each vertex v in V:
        color[v] = UNCOLORED

    for each vertex s in V:
        if color[s] == UNCOLORED:
            color[s] = 0
            queue = [s]

            while queue is not empty:
                u = queue.pop_front()

                for each v in Adj[u]:
                    if color[v] == UNCOLORED:
                        color[v] = 1 - color[u]
                        queue.push_back(v)
                    else if color[v] == color[u]:
                        return false

    return true
~~~

Sau khi thuật toán trả về true, các tập:

\[
V_0=\{v\mid color[v]=0\},\qquad
V_1=\{v\mid color[v]=1\}
\]

là một phân hoạch hai phía.

### 7.3. Chứng minh tính đúng đắn

**Nếu thuật toán trả về true:** Mỗi khi gặp cạnh \(u-v\), nếu \(v\) chưa tô thì nó được gán màu \(1-color[u]\). Nếu đã tô, thuật toán chỉ tiếp tục khi màu của \(v\) khác màu \(u\). Do đó không có cạnh nào nối hai đỉnh cùng màu. Phép tô tạo thành phân hoạch hai phía.

**Nếu đồ thị là hai phía:** Trong mỗi thành phần, chọn gốc \(s\). Mọi đường đi từ \(s\) đến một đỉnh kết thúc ở phía được xác định bởi tính chẵn lẻ độ dài đường đi, vì mỗi cạnh luôn đổi phía. Do đó khoảng cách ngắn nhất từ \(s\) cũng có tính chẵn lẻ tương ứng. BFS tô màu theo lớp khoảng cách sẽ không thể gặp một cạnh có hai đầu cùng màu. Vì thế thuật toán không trả về false.

Vậy thuật toán trả về true khi và chỉ khi đồ thị là hai phía.

### 7.4. Độ phức tạp

Với biểu diễn danh sách kề:

- Mỗi đỉnh được đưa vào hàng đợi tối đa một lần.
- Mỗi cạnh vô hướng được kiểm tra tối đa hai lần, một lần từ mỗi đầu mút.

Do đó:

\[
\boxed{T(|V|,|E|)=O(|V|+|E|)}
\]

Mảng màu, hàng đợi và trạng thái duyệt cần:

\[
\boxed{S(|V|)=O(|V|)}
\]

nếu không tính bộ nhớ lưu đồ thị.

Nếu dùng ma trận kề, việc duyệt các láng giềng của một đỉnh cần quét cả hàng, nên thời gian có thể là \(O(|V|^2)\).

## 8. Kiểm tra bằng DFS

DFS (Depth-First Search, tìm kiếm theo chiều sâu) cũng có thể kiểm tra đồ thị hai phía bằng cách tô màu đệ quy hoặc dùng ngăn xếp.

Với mỗi đỉnh chưa tô:

1. Gán màu 0 và bắt đầu DFS.
2. Với mỗi láng giềng chưa tô, gán màu ngược với đỉnh hiện tại rồi tiếp tục DFS.
3. Nếu gặp láng giềng đã tô cùng màu, kết luận không hai phía.
4. Nếu duyệt hết mọi thành phần mà không xung đột, kết luận hai phía.

Giả mã:

~~~text
dfsColor(u):
    for each v in Adj[u]:
        if color[v] == UNCOLORED:
            color[v] = 1 - color[u]
            if not dfsColor(v):
                return false
        else if color[v] == color[u]:
            return false

    return true

isBipartite(G):
    set every color to UNCOLORED

    for each vertex s in V:
        if color[s] == UNCOLORED:
            color[s] = 0
            if not dfsColor(s):
                return false

    return true
~~~

DFS và BFS có cùng độ phức tạp \(O(|V|+|E|)\) với danh sách kề. BFS thường thuận tiện hơn khi muốn dùng rõ ràng các lớp khoảng cách; DFS thuận tiện nếu hệ thống đã có sẵn cơ chế duyệt theo ngăn xếp hoặc đệ quy.

## 9. Phát hiện và xuất chu trình lẻ

Khi BFS/DFS gặp cạnh \(\{u,v\}\) mà hai đầu cùng màu, ta có thể dùng cây duyệt để khôi phục một chu trình lẻ làm chứng cứ.

Trong cây BFS của thành phần:

- Tìm tổ tiên chung thấp nhất \(w\) của \(u\) và \(v\).
- Lấy đường đi trên cây từ \(u\) lên \(w\), rồi từ \(w\) xuống \(v\).
- Thêm cạnh \(\{v,u\}\) để khép kín.

Do \(u,v\) cùng màu, đường đi cây giữa chúng có độ dài chẵn. Thêm một cạnh tạo thành chu trình lẻ.

Một thuật toán có thể lưu mảng cha của mỗi đỉnh khi gán màu. Khi phát hiện xung đột, lần theo chuỗi cha của hai đầu cạnh để tìm tổ tiên chung và dựng chu trình. Việc xuất chu trình không cần thiết nếu chỉ cần câu trả lời có/không, nhưng rất hữu ích khi giải thích vì sao một đồ thị không hai phía.

Một chứng cứ ngắn cho kết quả:

- **Đồ thị hai phía:** cung cấp hai tập \(V_0,V_1\) hoặc một phép tô hai màu hợp lệ.
- **Đồ thị không hai phía:** cung cấp một chu trình lẻ.

Hai dạng chứng cứ này có thể được kiểm tra trực tiếp từ danh sách đỉnh và cạnh.

## 10. Một số tính chất quan trọng

### 10.1. Mọi đồ thị con của đồ thị hai phía đều hai phía

Nếu \(G\) có phân hoạch \((V_0,V_1)\), khi xóa một số đỉnh hoặc cạnh, phần còn lại vẫn không có cạnh nội bộ trong từng phía. Vì vậy mọi đồ thị con của \(G\) vẫn hai phía, với phân hoạch được giới hạn tương ứng.

### 10.2. Hợp rời của các đồ thị hai phía là đồ thị hai phía

Nếu mỗi thành phần liên thông đều hai phía, ta có thể tô từng thành phần độc lập. Do đó đồ thị không liên thông là hai phía khi và chỉ khi mọi thành phần liên thông của nó đều hai phía.

### 10.3. Cây và rừng là đồ thị hai phía

Cây không chứa chu trình nên không thể có chu trình lẻ. Rừng là hợp rời của các cây, do đó cả cây và rừng đều hai phía.

### 10.4. Mọi chu trình trong đồ thị hai phía đều chẵn

Khi đi dọc chu trình, phía của đỉnh phải luân phiên. Muốn trở về phía xuất phát, số cạnh phải chẵn.

Chiều ngược lại cũng đúng: nếu mọi chu trình đều có độ dài chẵn, đồ thị không chứa chu trình lẻ và do đó là hai phía.

### 10.5. Đồ thị hai phía không nhất thiết là đồ thị hai phía đầy đủ

Một đồ thị hai phía chỉ yêu cầu các cạnh nằm giữa hai phía. Không bắt buộc phải có mọi cạnh chéo. \(K_{m,n}\) là trường hợp đặc biệt có đủ tất cả các cạnh chéo.

### 10.6. Phân hoạch có thể không duy nhất

Với một thành phần liên thông có ít nhất một đỉnh, nếu đã xác định một phép tô hai màu, đổi đồng loạt hai màu vẫn tạo một phép tô hợp lệ. Trong một thành phần liên thông, hai phía được xác định duy nhất đến phép đổi tên hai phía. Với đồ thị không liên thông, có thể đổi màu độc lập ở từng thành phần.

## 11. Ứng dụng trong phân công và ghép cặp

Đồ thị hai phía tự nhiên xuất hiện khi có hai loại đối tượng và cạnh biểu diễn quan hệ tương thích giữa chúng.

Ví dụ:

- Một phía là nhân viên, phía kia là ca làm việc.
- Một phía là máy, phía kia là tác vụ.
- Một phía là sinh viên, phía kia là đề tài.
- Một phía là người mua, phía kia là mặt hàng.
- Một phía là biến, phía kia là ràng buộc hoặc tài nguyên.

Nếu cạnh biểu diễn khả năng phân công, một **matching** (ghép cặp) là tập cạnh không có hai cạnh nào chung đỉnh. Mỗi đỉnh được ghép với tối đa một đỉnh ở phía đối diện.

Mục tiêu có thể là tìm matching lớn nhất, hoặc matching bao phủ tất cả đỉnh của một phía.

### 11.1. Ví dụ phân công

Giả sử có ba nhân viên \(A,B,C\) và ba công việc \(X,Y,Z\). Các cạnh biểu diễn công việc mà mỗi nhân viên có thể thực hiện:

\[
E=\{AX,AY,BY,CY,CZ\}
\]

Đồ thị có hai phía:

\[
L=\{A,B,C\},\qquad R=\{X,Y,Z\}
\]

Một matching là:

\[
M=\{AX,BY,CZ\}
\]

Mỗi nhân viên được ghép đúng một công việc và mỗi công việc chỉ được giao cho một nhân viên. Nếu không có cạnh \(CZ\), không thể dùng một matching để giao đủ ba công việc.

### 11.2. Định lý Hall

Với đồ thị hai phía hữu hạn \(G=(L\cup R,E)\), tồn tại matching ghép được mọi đỉnh của phía \(L\) khi và chỉ khi:

\[
\boxed{
|N(S)|\ge|S|
\quad\text{với mọi }S\subseteq L
}
\]

Trong đó \(N(S)\) là tập các đỉnh phía \(R\) kề với ít nhất một đỉnh trong \(S\).

Ý nghĩa: bất kỳ nhóm \(S\) nhân viên nào cũng phải có ít nhất \(|S|\) công việc mà họ có thể nhận. Nếu ba nhân viên chỉ có thể làm hai công việc chung, không thể phân công riêng cho cả ba.

Định lý Hall là một tiêu chuẩn về khả năng ghép cặp hoàn chỉnh sau khi đã có mô hình đồ thị hai phía. Nó khác với tiêu chuẩn nhận biết hai phía: đồ thị có thể là hai phía nhưng vẫn không có matching bao phủ toàn bộ một phía.

## 12. Phân biệt đồ thị hai phía với các khái niệm gần giống

| Khái niệm | Điều kiện | Quan hệ với đồ thị hai phía |
|---|---|---|
| Đồ thị hai phía | Có phân hoạch đỉnh thành hai tập, mọi cạnh đi chéo | Định nghĩa chính |
| Đồ thị tô được hai màu | Hai đầu mỗi cạnh khác màu | Tương đương |
| Đồ thị không có chu trình lẻ | Không tồn tại chu trình độ dài lẻ | Tương đương |
| Đồ thị không có tam giác | Không có chu trình độ dài 3 | Chưa đủ |
| Đồ thị hai phía đầy đủ \(K_{m,n}\) | Có mọi cạnh giữa hai phía | Là trường hợp đặc biệt |
| Đồ thị liên thông | Có đường đi giữa mọi cặp đỉnh | Không quyết định tính hai phía |
| Matching | Tập cạnh đôi một không chung đỉnh | Là cấu trúc có thể tìm trên đồ thị hai phía |

Ví dụ chu trình \(C_5\) không có tam giác nhưng vẫn không hai phía. Vì vậy kiểm tra tam giác không thay thế được kiểm tra chu trình lẻ.

Một đồ thị liên thông có thể hai phía, như đường đi hoặc cây; cũng có thể không hai phía, như tam giác. Số thành phần liên thông không phải tiêu chí nhận biết.

## 13. Quy trình nhận biết một đồ thị hai phía

Khi được cho đồ thị \(G=(V,E)\), hãy lựa chọn một trong các cách sau:

**Cách 1 — Tìm phân hoạch trực tiếp**

- Đề xuất hai tập \(V_0,V_1\).
- Kiểm tra chúng rời nhau và hợp bằng \(V\).
- Kiểm tra từng cạnh đều đi từ tập này sang tập kia.

Cách này phù hợp khi đồ thị nhỏ hoặc phân hoạch đã được gợi ý.

**Cách 2 — Tô màu hai màu**

- Chọn đỉnh gốc.
- Tô màu luân phiên dọc các cạnh.
- Tiếp tục qua mọi thành phần.
- Nếu một cạnh nối hai đỉnh cùng màu, kết luận không hai phía.

Cách này phù hợp để trình bày trực quan và là cơ sở cho BFS/DFS.

**Cách 3 — Kiểm tra chu trình lẻ**

- Nếu tìm thấy chu trình lẻ, kết luận không hai phía.
- Nếu chứng minh không có chu trình lẻ, kết luận hai phía.

Đây là tiêu chuẩn toán học mạnh nhất, nhưng liệt kê mọi chu trình không phải cách hiệu quả để triển khai.

**Cách 4 — Dùng BFS hoặc DFS**

- Chạy thuật toán tô màu trên mọi thành phần liên thông.
- Trả về false khi có cạnh nối hai đỉnh cùng màu.
- Nếu duyệt hết không xung đột, trả về true.

Đây là cách thực tế, có độ phức tạp tuyến tính \(O(|V|+|E|)\) với danh sách kề.

**Cách 5 — Kiểm tra dạng khối ma trận kề**

- Sắp thứ tự các đỉnh theo hai phía.
- Kiểm tra hai khối đường chéo bằng 0.
- Cách này hữu ích khi đồ thị được xử lý bằng ma trận hoặc đại số tuyến tính.

## 14. Những lỗi thường gặp

1. **Nhầm hai phía với hai thành phần liên thông:** hai phía là hai tập trong phân hoạch đỉnh, còn thành phần liên thông là các phần của đồ thị nối được với nhau.
2. **Chỉ kiểm tra tam giác:** đồ thị có thể không có tam giác nhưng vẫn có chu trình lẻ dài 5, 7 hoặc hơn.
3. **Cho rằng chu trình chẵn làm đồ thị không hai phía:** chu trình chẵn luôn tô được hai màu luân phiên.
4. **Bỏ qua thành phần không liên thông:** BFS/DFS phải bắt đầu từ mọi đỉnh chưa tô, không chỉ từ một đỉnh gốc.
5. **Quên đỉnh cô lập:** đỉnh cô lập có thể đặt vào bất kỳ phía nào và không làm hỏng phân hoạch.
6. **Nhầm đồ thị hai phía với đồ thị hai phía đầy đủ:** không cần mọi cạnh chéo đều tồn tại.
7. **Cho rằng đồ thị hai phía luôn có matching hoàn hảo:** định lý Hall yêu cầu điều kiện về lân cận của mọi tập con ở một phía.
8. **Không phân biệt tiêu chuẩn và thuật toán:** “không có chu trình lẻ” là đặc trưng toán học; BFS/DFS là cách kiểm tra hiệu quả.
9. **Dùng một màu cho gốc của mọi thành phần mà không xét cấu trúc:** có thể chọn màu 0 cho từng gốc, vì mỗi thành phần được tô độc lập.
10. **Kết luận từ một phép tô thử chưa hoàn tất:** chỉ được kết luận hai phía sau khi đã kiểm tra mọi cạnh và mọi thành phần.

## 15. Bài tập tự kiểm tra

**Bài 1.** Đồ thị chu trình \(C_6\) có phải đồ thị hai phía không? Hãy đưa ra một phân hoạch.

**Đáp án:** Có. Nếu các đỉnh theo thứ tự là \(v_1,\ldots,v_6\), chọn:

\[
V_0=\{v_1,v_3,v_5\},\qquad
V_1=\{v_2,v_4,v_6\}
\]

Mọi cạnh đều nối hai tập.

**Bài 2.** Vì sao chu trình \(C_7\) không phải đồ thị hai phía?

**Đáp án:** \(C_7\) là chu trình lẻ. Trong một chu trình, màu phải luân phiên; sau số cạnh lẻ ta trở về đỉnh đầu với màu đối lập, tạo mâu thuẫn.

**Bài 3.** Một rừng có phải đồ thị hai phía không?

**Đáp án:** Có. Rừng không có chu trình, nên không có chu trình lẻ. Có thể tô theo chẵn lẻ khoảng cách từ gốc của từng cây.

**Bài 4.** Nếu BFS gặp cạnh nối hai đỉnh cùng màu, điều đó chứng minh điều gì?

**Đáp án:** Đồ thị không hai phía. Cạnh xung đột cùng với đường đi trong cây BFS giữa hai đầu mút tạo ra một chu trình lẻ.

**Bài 5.** Đồ thị \(K_{3,4}\) có bao nhiêu cạnh và bậc của mỗi đỉnh ở hai phía là bao nhiêu?

**Đáp án:** Có \(3\cdot4=12\) cạnh. Mỗi đỉnh phía có 3 đỉnh có bậc 4; mỗi đỉnh phía có 4 đỉnh có bậc 3.

**Bài 6.** Một đồ thị hai phía có nhất thiết có matching ghép mọi đỉnh phía trái không?

**Đáp án:** Không. Cần điều kiện Hall: với mọi \(S\subseteq L\), số láng giềng \(|N(S)|\) phải ít nhất bằng \(|S|\).

## Kết luận

Đồ thị hai phía là đồ thị có thể phân hoạch tập đỉnh thành hai tập rời nhau sao cho mọi cạnh đều đi qua hai phía. Định nghĩa này tương đương với khả năng tô hai màu và với điều kiện không chứa chu trình lẻ:

\[
\boxed{
G\text{ hai phía}
\iff
G\text{ tô được hai màu}
\iff
G\text{ không có chu trình lẻ}
}
\]

BFS và DFS kiểm tra được tính chất này trong thời gian \(O(|V|+|E|)\) với danh sách kề, đồng thời tạo ra phân hoạch khi đồ thị hợp lệ. Ma trận kề có dạng khối theo hai phía, còn các ứng dụng nổi bật gồm mô hình quan hệ giữa hai loại đối tượng, phân công và bài toán matching.

Khi giải một bài toán, cần kiểm tra mọi thành phần liên thông, phân biệt chu trình lẻ với tam giác, và phân biệt tính hai phía với khả năng ghép cặp hoàn chỉnh. Những điều kiện này giúp chuyển một mô hình mạng thành lập luận toán học rõ ràng và lựa chọn đúng thuật toán.
