# Quan hệ giữa số đỉnh, số cạnh và tính liên thông

Trong một mạng kết nối, số lượng đối tượng và số liên kết giữa chúng có quan hệ chặt chẽ. Một mạng có thể nối tất cả các đối tượng với nhau bằng rất ít cạnh nếu không tạo vòng; ngược lại, thêm cạnh có thể tạo ra nhiều đường kết nối dự phòng. Lý thuyết đồ thị mô tả chính xác mối quan hệ này. Với cây, một kết quả quan trọng là **cây có \(n\) đỉnh luôn có đúng \(n-1\) cạnh**. Kết quả đó liên hệ số đỉnh, số cạnh và tính liên thông, đồng thời giúp nhận diện cấu trúc cây trong nhiều bài toán khoa học máy tính.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Hiểu mối liên hệ giữa số đỉnh, số cạnh và tính liên thông giúp phân tích mạng, cấu trúc dữ liệu dạng cây, đồ thị phụ thuộc và các thuật toán xây dựng cây khung.

## 1. Nhắc lại đồ thị và tính liên thông

Một đồ thị vô hướng được ký hiệu:

\[
G=(V,E),
\]

trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh. Mỗi cạnh nối một cặp đỉnh. Trong bài học này, khi không nói khác đi, ta xét đồ thị vô hướng hữu hạn, không có khuyên và không có cạnh song song.

Số đỉnh và số cạnh lần lượt được ký hiệu:

\[
n=|V|,\qquad m=|E|.
\]

### Đường đi và liên thông

Một đường đi giữa hai đỉnh là một dãy cạnh nối đỉnh đầu với đỉnh cuối. Đồ thị được gọi là **liên thông** nếu giữa mọi cặp đỉnh phân biệt đều tồn tại ít nhất một đường đi.

~~~text
Đồ thị liên thông             Đồ thị không liên thông

    A ----- B                   A ----- B
    |       |                   |
    C ----- D                   C       D
~~~

Ở hình bên trái, mọi đỉnh đều có thể đến được từ mọi đỉnh khác. Ở hình bên phải, D tách khỏi nhóm A, B, C nên đồ thị không liên thông.

Nếu đồ thị không liên thông, nó được chia thành các **thành phần liên thông**. Mỗi thành phần là một đồ thị con liên thông cực đại: không thể thêm một đỉnh khác của đồ thị vào mà vẫn giữ tính chất đó.

## 2. Cây là đồ thị liên thông không có chu trình

Một **cây** (tree) là đồ thị vô hướng liên thông và không có chu trình.

- Liên thông bảo đảm mọi đỉnh đều nối được với nhau.
- Không có chu trình bảo đảm không tồn tại đường vòng khép kín.

Ví dụ:

~~~text
        A
       / \
      B   C
     /     \
    D       E
~~~

Đồ thị trên có 5 đỉnh và 4 cạnh. Nó liên thông và không có chu trình, nên là một cây.

Ngược lại, nếu thêm cạnh B–C, ta tạo chu trình A–B–C–A. Đồ thị vẫn liên thông nhưng không còn là cây.

### Cây có gốc và cây không có gốc

Trong lý thuyết đồ thị, cây thường không có đỉnh gốc được chỉ định. Khi chọn một đỉnh làm gốc, ta có **cây có gốc**; các khái niệm cha, con, tổ tiên và hậu duệ được xác định theo gốc đó.

Việc chọn gốc không làm thay đổi số đỉnh hoặc số cạnh. Một cây không có gốc có thể được định hướng từ bất kỳ đỉnh nào để tạo cách nhìn cây có gốc.

## 3. Định lý cơ bản: cây có n đỉnh thì có n−1 cạnh

**Định lý:** Mọi cây hữu hạn có \(n\geq1\) đỉnh đều có đúng:

\[
\boxed{m=n-1}
\]

cạnh.

Ví dụ:

| Số đỉnh \(n\) | Số cạnh của cây \(m=n-1\) |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |
| 10 | 9 |
| 100 | 99 |

Trường hợp cây chỉ có một đỉnh vẫn đúng: không cần cạnh nào để một đỉnh kết nối với chính nó, và đồ thị đó liên thông theo định nghĩa.

### Trực giác

Bắt đầu từ một đỉnh đơn lẻ. Để thêm một đỉnh mới mà vẫn giữ cấu trúc cây, ta nối đỉnh mới bằng đúng một cạnh tới một đỉnh đã có. Mỗi lần thêm một đỉnh làm số đỉnh tăng 1 và số cạnh cũng tăng 1.

Từ trạng thái ban đầu có 1 đỉnh, 0 cạnh, sau \(n-1\) lần thêm đỉnh ta có \(n\) đỉnh và \(n-1\) cạnh.

Nếu thêm một cạnh nối hai đỉnh đã được nối với nhau bằng một đường đi, cạnh mới sẽ tạo chu trình. Nếu thêm một đỉnh mà không có cạnh nối vào phần hiện tại, đồ thị sẽ mất tính liên thông. Vì vậy, cách thêm đúng một cạnh cho mỗi đỉnh mới phù hợp với cả hai yêu cầu của cây.

## 4. Chứng minh định lý bằng quy nạp theo số đỉnh

Ta chứng minh mọi cây có \(n\geq1\) đỉnh đều có \(n-1\) cạnh.

### Cơ sở quy nạp

Với \(n=1\), cây chỉ có một đỉnh và không có cạnh:

\[
m=0=1-1.
\]

Mệnh đề đúng.

### Bước quy nạp

Giả sử mọi cây có \(k\geq1\) đỉnh đều có \(k-1\) cạnh. Xét một cây \(T\) có \(k+1\) đỉnh.

Một cây hữu hạn có ít nhất hai đỉnh luôn có một **đỉnh lá**, tức đỉnh có bậc bằng 1. Ta có thể thấy điều này bằng cách lấy một đường đi đơn dài nhất trong cây. Đầu mút của đường đi không thể có một láng giềng khác ngoài đỉnh kế tiếp trên đường đi:

- Nếu có láng giềng chưa nằm trên đường đi, ta có thể kéo dài đường đi, trái với tính dài nhất.
- Nếu có láng giềng khác đã nằm trên đường đi, ta tạo ra chu trình, trái với định nghĩa cây.

Do đó đầu mút là đỉnh lá.

Gọi \(v\) là một đỉnh lá của \(T\). Xóa \(v\) và cạnh duy nhất kề với nó. Đồ thị còn lại:

- Không có chu trình vì nó là đồ thị con của một đồ thị không có chu trình.
- Vẫn liên thông: mọi đường đi giữa hai đỉnh còn lại không cần đi qua đỉnh lá \(v\) ở giữa đường, vì \(v\) chỉ có một cạnh.

Vậy đồ thị còn lại là một cây có \(k\) đỉnh. Theo giả thiết quy nạp, nó có \(k-1\) cạnh. Khôi phục đỉnh lá \(v\) và cạnh đã xóa, ta được:

\[
m=(k-1)+1=k.
\]

Đồ thị ban đầu có \(k+1\) đỉnh, nên:

\[
m=(k+1)-1.
\]

Vậy mệnh đề đúng với \(k+1\). Theo nguyên lý quy nạp, mọi cây có \(n\geq1\) đỉnh đều có đúng \(n-1\) cạnh.

## 5. Các cách nhận diện tương đương của cây

Với một đồ thị vô hướng hữu hạn \(G\) có \(n\geq1\) đỉnh, các phát biểu sau tương đương:

1. \(G\) liên thông và không có chu trình.
2. \(G\) liên thông và có đúng \(n-1\) cạnh.
3. \(G\) không có chu trình và có đúng \(n-1\) cạnh.
4. Giữa mỗi cặp đỉnh phân biệt có đúng một đường đi đơn.
5. \(G\) liên thông cực tiểu: bỏ bất kỳ cạnh nào cũng làm đồ thị mất liên thông.
6. \(G\) không có chu trình cực đại theo nghĩa thêm bất kỳ cạnh mới nào giữa hai đỉnh chưa kề cũng tạo chu trình.

Các cách mô tả này giúp kiểm tra cấu trúc cây từ những thông tin khác nhau: liên thông, số cạnh, chu trình hoặc đường đi.

### Vì sao liên thông và n−1 cạnh đủ để là cây?

Giả sử \(G\) liên thông và có \(n-1\) cạnh. Mọi đồ thị liên thông hữu hạn đều chứa một cây khung (spanning tree), tức một đồ thị con gồm tất cả \(n\) đỉnh và là cây.

Theo định lý vừa chứng minh, cây khung đó có \(n-1\) cạnh. Nhưng \(G\) cũng chỉ có \(n-1\) cạnh, nên không còn cạnh nào khác ngoài các cạnh của cây khung. Vì thế \(G\) chính là cây và không có chu trình.

### Vì sao không có chu trình và n−1 cạnh đủ để liên thông?

Một đồ thị không có chu trình là **rừng**. Nếu rừng có \(n\) đỉnh và \(c\) thành phần liên thông, mỗi thành phần là một cây. Cộng số cạnh của từng thành phần sẽ cho:

\[
m=n-c.
\]

Nếu \(m=n-1\), ta có:

\[
n-1=n-c\implies c=1.
\]

Vậy đồ thị chỉ có một thành phần liên thông, tức là liên thông. Kết hợp với việc không có chu trình, nó là cây.

## 6. Đồ thị liên thông cần ít nhất n−1 cạnh

**Định lý:** Mọi đồ thị vô hướng liên thông có \(n\geq1\) đỉnh đều thỏa:

\[
\boxed{m\geq n-1.}
\]

Một cách chứng minh là bắt đầu từ một đỉnh và lần theo các cạnh để mở rộng tập đỉnh đã thăm. Vì đồ thị liên thông, nếu vẫn còn đỉnh chưa được thăm thì phải có ít nhất một cạnh nối từ tập đã thăm đến một đỉnh chưa thăm. Mỗi lần mở rộng cần một cạnh mới và thêm được ít nhất một đỉnh mới. Để thăm đủ \(n\) đỉnh, cần ít nhất \(n-1\) cạnh khác nhau.

Một cách nhìn khác là đồ thị liên thông có cây khung. Cây khung có \(n-1\) cạnh và là đồ thị con của đồ thị ban đầu, nên đồ thị ban đầu phải có ít nhất \(n-1\) cạnh.

### Khi nào đạt dấu bằng?

Với đồ thị liên thông:

\[
m=n-1
\]

khi và chỉ khi đồ thị là cây.

- Nếu là cây, định lý cơ bản cho \(m=n-1\).
- Nếu liên thông và có \(n-1\) cạnh, cách nhận diện tương đương ở phần trước cho thấy đồ thị không có chu trình.

Do đó \(n-1\) là số cạnh ít nhất cần có để nối \(n\) đỉnh thành một mạng liên thông.

### Nếu có nhiều hơn n−1 cạnh?

Một đồ thị liên thông có \(m>n-1\) cạnh có ít nhất một chu trình. Thật vậy, nó có cây khung với \(n-1\) cạnh; các cạnh còn lại nằm ngoài cây khung. Thêm một cạnh nối hai đỉnh đã có đường đi trong cây khung sẽ tạo một chu trình.

Ví dụ, với 5 đỉnh:

- 4 cạnh có thể tạo một cây.
- 5 cạnh trong một đồ thị liên thông chắc chắn có chu trình.
- 7 cạnh cũng có chu trình và có thêm kết nối dự phòng.

Số cạnh lớn hơn \(n-1\) không tự cho biết đồ thị có bao nhiêu chu trình đơn, nhưng với đồ thị liên thông nó cho biết có cạnh dư so với một cây khung.

## 7. Công thức cho rừng: m=n−c

Một **rừng** (forest) là đồ thị vô hướng không có chu trình; mỗi thành phần liên thông của rừng là một cây. Nếu rừng có:

- \(n\) đỉnh;
- \(c\) thành phần liên thông;
- \(m\) cạnh;

thì:

\[
\boxed{m=n-c.}
\]

### Chứng minh

Gọi thành phần thứ \(i\) có \(n_i\) đỉnh và \(m_i\) cạnh. Vì mỗi thành phần là một cây:

\[
m_i=n_i-1.
\]

Cộng theo \(c\) thành phần:

\[
\begin{aligned}
m
&=\sum_{i=1}^{c}m_i\\
&=\sum_{i=1}^{c}(n_i-1)\\
&=\left(\sum_{i=1}^{c}n_i\right)-c\\
&=n-c.
\end{aligned}
\]

### Ví dụ

Một rừng có 12 đỉnh và 4 thành phần liên thông. Số cạnh là:

\[
m=12-4=8.
\]

Nếu thêm một cạnh nối hai thành phần khác nhau, số đỉnh không đổi, số cạnh tăng 1 và số thành phần giảm 1. Khi đó công thức vẫn đúng:

\[
(m+1)=n-(c-1).
\]

Nếu thêm một cạnh giữa hai đỉnh vốn đã thuộc cùng một thành phần, ta tạo chu trình; số thành phần không đổi và đồ thị không còn là rừng.

### Cận cạnh cho đồ thị có c thành phần

Với một đồ thị bất kỳ có \(n\) đỉnh và \(c\) thành phần liên thông, ta luôn có:

\[
\boxed{m\geq n-c.}
\]

Mỗi thành phần liên thông có ít nhất \(n_i-1\) cạnh. Dấu bằng xảy ra khi và chỉ khi mọi thành phần đều là cây, tức đồ thị là rừng.

## 8. Đường đi duy nhất giữa hai đỉnh trong cây

Trong cây, giữa hai đỉnh phân biệt bất kỳ có **đúng một đường đi đơn**.

### Tồn tại đường đi

Vì cây liên thông, giữa hai đỉnh bất kỳ có ít nhất một đường đi.

### Tính duy nhất

Giả sử có hai đường đi đơn khác nhau cùng nối \(u\) với \(v\). Hai đường đi phải tách nhau tại một điểm rồi gặp lại nhau ở một điểm sau đó. Ghép hai đoạn khác nhau giữa hai điểm gặp nhau sẽ tạo thành một chu trình.

Điều này mâu thuẫn với giả thiết cây không có chu trình. Do đó đường đi đơn là duy nhất.

Tính chất này rất hữu ích trong cấu trúc dữ liệu cây: giữa hai nút chỉ có một đường đi, nên các thao tác tìm tổ tiên chung, khoảng cách hoặc đường đi giữa hai nút có cấu trúc rõ ràng.

## 9. Cây khung của đồ thị liên thông

Một **cây khung** của đồ thị liên thông \(G\) là đồ thị con:

\[
T=(V,E_T),\qquad E_T\subseteq E,
\]

chứa tất cả đỉnh của \(G\) và là một cây.

Vì cây khung có \(n\) đỉnh, nó có đúng \(n-1\) cạnh. Do đó:

- Đồ thị liên thông có ít nhất \(n-1\) cạnh.
- Có thể bỏ một số cạnh khỏi đồ thị liên thông mà vẫn giữ liên thông cho đến khi còn một cây khung.
- Mỗi cạnh ngoài cây khung là một cạnh bổ sung, tạo thêm chu trình khi được thêm vào cây.

~~~text
Đồ thị liên thông có cạnh dư       Một cây khung có thể chọn

       A ----- B                         A ----- B
       | \   /                           |
       |  \ /                            |
       C---D                             C     D
~~~

Hình bên phải minh họa một lựa chọn cây khung: giữ các cạnh A–B, A–C, B–D (các cách chọn khác cũng có thể đúng). Cây khung kết nối đủ mọi đỉnh nhưng không giữ cạnh dư tạo chu trình.

Nếu đồ thị ban đầu không liên thông, ta có thể lấy một cây khung cho từng thành phần. Hợp của chúng là một rừng khung có \(n-c\) cạnh.

## 10. Số chu trình độc lập và số cạnh dư

Với đồ thị vô hướng có \(n\) đỉnh, \(m\) cạnh và \(c\) thành phần liên thông, số cạnh cần bỏ đi để thu được một rừng khung là:

\[
m-(n-c)=m-n+c.
\]

Đại lượng:

\[
\boxed{\mu=m-n+c}
\]

được gọi là **số chu trình độc lập** (cycle rank hoặc cyclomatic number). Nó đếm số cạnh dư so với một rừng khung và cũng là số chu trình độc lập theo nghĩa đại số đồ thị.

Với đồ thị liên thông \(c=1\):

\[
\mu=m-n+1.
\]

Ví dụ, đồ thị liên thông có 6 đỉnh và 8 cạnh có:

\[
\mu=8-6+1=3.
\]

Điều này cho biết có 3 cạnh ngoài một cây khung. Nó không nhất thiết có đúng 3 chu trình đơn khác nhau, vì nhiều chu trình đơn có thể được tạo từ các tổ hợp cạnh khác nhau.

Với cây, \(m=n-1\), \(c=1\), nên \(\mu=0\): không có chu trình.

## 11. Liên hệ với cấu trúc dữ liệu và thuật toán

### Cây biểu diễn dữ liệu phân cấp

Trong cây thư mục, cây cú pháp hoặc cây tìm kiếm:

- Mỗi tệp, thư mục hoặc nút cú pháp có thể là một đỉnh.
- Quan hệ cha–con là cạnh.
- Một cấu trúc cây có \(n\) nút có \(n-1\) liên kết cha–con nếu mọi nút (trừ gốc) có đúng một cha.

Trong cây có gốc, mỗi nút khác gốc có đúng một cạnh nối với cha. Có \(n-1\) nút không phải gốc, nên có \(n-1\) cạnh cha–con.

### Cây khung nhỏ nhất

Trong mạng có trọng số, có thể cần kết nối tất cả các đỉnh với tổng chi phí cạnh nhỏ nhất. Một **cây khung nhỏ nhất** (minimum spanning tree, MST) là cây khung có tổng trọng số nhỏ nhất.

Vì mọi cây khung của đồ thị có \(n\) đỉnh đều có \(n-1\) cạnh, các thuật toán như Kruskal và Prim chỉ cần chọn đủ \(n-1\) cạnh sao cho đồ thị vẫn liên thông và không có chu trình.

### Union-Find và số thành phần

Trong cấu trúc Disjoint Set Union (DSU), mỗi lần hợp nhất hai thành phần khác nhau bằng một cạnh, số thành phần giảm 1. Nếu bắt đầu từ \(n\) đỉnh cô lập và thực hiện \(n-c\) lần hợp nhất thành công, ta có \(c\) thành phần. Các cạnh được chọn tạo thành một rừng vì mỗi cạnh chỉ nối hai thành phần khác nhau, không tạo chu trình.

Điều này là một ứng dụng trực tiếp của công thức:

\[
m=n-c.
\]

## 12. Ví dụ thuật toán kiểm tra cây

Với một đồ thị vô hướng đơn có \(n\geq1\) đỉnh, có thể kiểm tra nó là cây bằng hai điều kiện:

1. Đồ thị liên thông.
2. Có đúng \(n-1\) cạnh.

Ta dùng tìm kiếm theo chiều sâu (DFS) hoặc chiều rộng (BFS) để đếm số đỉnh có thể đến được từ một đỉnh bắt đầu. Nếu đếm được đủ \(n\) đỉnh và số cạnh bằng \(n-1\), đồ thị là cây.

### Mã giả

~~~text
isTree(G):
    n = number of vertices
    m = number of edges

    if n == 0:
        return false

    if m != n - 1:
        return false

    visited = DFS(G, any vertex)
    return number of visited vertices == n
~~~

Điều kiện \(n\geq1\) được dùng theo quy ước cây có ít nhất một đỉnh. Một số tài liệu có quy ước riêng cho đồ thị rỗng; khi đó cần tuân theo định nghĩa được chọn.

### Ví dụ Java

Đoạn mã sau kiểm tra một đồ thị vô hướng đơn được lưu bằng danh sách kề. Danh sách kề phải lưu mỗi cạnh ở cả hai đầu:

~~~java
import java.util.*;

static boolean isTree(List<List<Integer>> graph, int edgeCount) {
    int n = graph.size();
    if (n == 0 || edgeCount != n - 1) {
        return false;
    }

    boolean[] visited = new boolean[n];
    Deque<Integer> stack = new ArrayDeque<>();
    stack.push(0);
    visited[0] = true;
    int reached = 0;

    while (!stack.isEmpty()) {
        int u = stack.pop();
        reached++;

        for (int v : graph.get(u)) {
            if (!visited[v]) {
                visited[v] = true;
                stack.push(v);
            }
        }
    }

    return reached == n;
}
~~~

Điều kiện đầu tiên kiểm tra số cạnh. DFS kiểm tra tính liên thông. Với đồ thị vô hướng đơn, hai điều kiện này đủ để kết luận là cây.

Độ phức tạp của DFS với danh sách kề là \(O(n+m)\); kiểm tra số cạnh mất \(O(1)\) nếu số cạnh đã được cung cấp. Tổng thời gian là \(O(n+m)\), bộ nhớ phụ cho mảng đánh dấu và ngăn xếp là \(O(n)\).

Mã giả và đoạn mã trên giả định đầu vào là đồ thị vô hướng đơn hợp lệ, không có đỉnh kề ngoài miền chỉ số. Nếu đầu vào là đa đồ thị hoặc có khuyên, cần thống nhất cách đếm cạnh và điều chỉnh kiểm tra theo định nghĩa cây đang sử dụng.

## 13. Những lỗi thường gặp

- **Cho rằng có \(n-1\) cạnh là đủ để thành cây:** đồ thị còn phải liên thông hoặc không có chu trình. Một tam giác cộng một đỉnh cô lập có 4 đỉnh, 3 cạnh nhưng không phải cây.
- **Cho rằng liên thông là đủ:** đồ thị liên thông có thể có chu trình và nhiều hơn \(n-1\) cạnh.
- **Nhầm rừng với cây:** rừng không có chu trình nhưng có thể có nhiều thành phần liên thông.
- **Quên trường hợp một đỉnh:** cây một đỉnh có 0 cạnh và vẫn liên thông.
- **Áp dụng \(m=n-c\) cho mọi đồ thị:** công thức này đúng với rừng; với đồ thị bất kỳ chỉ có cận \(m\geq n-c\).
- **Nhầm số cạnh dư với số chu trình đơn:** \(m-n+c\) là số chu trình độc lập, không phải tổng số chu trình đơn.
- **Đếm cạnh hai lần trong danh sách kề:** danh sách kề vô hướng lưu một cạnh ở cả hai đầu, nhưng biến đếm cạnh thường chỉ tăng một lần khi thêm cạnh.
- **Bỏ qua giả định vô hướng:** các định lý \(m=n-1\) cho cây và \(m\geq n-1\) cho đồ thị liên thông ở đây áp dụng cho đồ thị vô hướng hữu hạn.

## 14. Bài tập tự kiểm tra

**Bài 1.** Một cây có 17 đỉnh. Nó có bao nhiêu cạnh?

**Bài 2.** Một đồ thị vô hướng liên thông có 12 đỉnh và 11 cạnh. Kết luận gì về đồ thị?

**Bài 3.** Một đồ thị có 8 đỉnh, 6 cạnh và không có chu trình. Có bao nhiêu thành phần liên thông?

**Bài 4.** Một đồ thị có 10 đỉnh và 3 thành phần liên thông. Số cạnh tối thiểu để đồ thị có đúng 3 thành phần liên thông là bao nhiêu?

**Bài 5.** Một đồ thị liên thông có 9 đỉnh và 13 cạnh. Số cạnh ngoài một cây khung là bao nhiêu? Số chu trình độc lập bằng bao nhiêu?

**Bài 6.** Giải thích vì sao giữa hai đỉnh bất kỳ trong một cây chỉ có một đường đi đơn.

**Bài 7.** Vì sao khi xóa một đỉnh lá và cạnh kề với nó khỏi cây có ít nhất hai đỉnh, phần còn lại vẫn là cây?

**Bài 8.** Một đồ thị có 5 đỉnh và 4 cạnh gồm một tam giác cùng một cạnh nối hai đỉnh còn lại với nhau. Đồ thị có phải cây không? Giải thích bằng tính liên thông và chu trình.

### Đáp án gợi ý

1. \(m=17-1=16\) cạnh.
2. Vì đồ thị liên thông và có \(12-1=11\) cạnh, nó là cây.
3. Với rừng \(m=n-c\), nên \(c=n-m=8-6=2\) thành phần.
4. Cận tối thiểu là \(m=n-c=10-3=7\) cạnh; đạt được khi mỗi thành phần là một cây.
5. Cây khung có \(9-1=8\) cạnh. Có \(13-8=5\) cạnh dư, nên số chu trình độc lập \(\mu=13-9+1=5\).
6. Tính liên thông bảo đảm có ít nhất một đường đi. Nếu có hai đường đi đơn khác nhau, phần tách rồi gặp lại của chúng tạo thành chu trình, trái với tính không chu trình của cây.
7. Đỉnh lá chỉ có một cạnh. Xóa nó không thể phá đường đi giữa hai đỉnh còn lại; đồ thị còn lại vẫn liên thông và không có chu trình.
8. Không phải cây. Tam giác tạo chu trình; đồng thời đồ thị không liên thông giữa hai nhóm đỉnh, nên vi phạm cả hai điều kiện của định nghĩa cây.

## Kết luận

Với cây vô hướng hữu hạn có \(n\geq1\) đỉnh, số cạnh luôn bằng \(n-1\). Một đồ thị vô hướng liên thông có ít nhất \(n-1\) cạnh và đạt đúng cận này khi nó là cây. Một rừng có \(n\) đỉnh, \(c\) thành phần liên thông thì có \(n-c\) cạnh; với đồ thị bất kỳ, \(m\geq n-c\), dấu bằng xảy ra đúng khi đồ thị là rừng. Những quan hệ này cho phép nhận diện cây, xây dựng cây khung, kiểm tra cấu trúc kết nối và hiểu số cạnh dư trong mạng.
