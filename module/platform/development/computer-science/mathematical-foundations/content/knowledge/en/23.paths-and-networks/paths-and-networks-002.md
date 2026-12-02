# Khoảng cách đồ thị và các tính chất của khoảng cách

Khoảng cách đồ thị đo độ dài nhỏ nhất của một đường đi giữa hai đỉnh. Nó biến cấu trúc kết nối thành một đại lượng có thể so sánh, tối ưu và dùng trong các lập luận như bất đẳng thức tam giác.

Bài học bắt đầu với đồ thị hữu hạn, vô hướng, không trọng số. Trong mô hình này, độ dài là số cạnh đi qua. Sau đó ta phân biệt những gì còn đúng khi đồ thị không liên thông, có hướng hoặc có trọng số.

## 1. Định nghĩa khoảng cách

Cho đồ thị \(G=(V,E)\). Với \(u,v\in V\), định nghĩa

\[
d_G(u,v)=\min\{\ell(P):P\text{ là đường đi từ }u\text{ đến }v\},
\]

trong đó \(\ell(P)\) là số cạnh của đường đi. Nếu không có đường đi, đặt

\[
d_G(u,v)=\infty.
\]

Khi đồ thị đang xét đã rõ, viết ngắn là \(d(u,v)\).

Ta cho phép đường đi độ dài 0 từ một đỉnh đến chính nó, nên \(d(v,v)=0\). Một đường có ba cạnh được ghi qua bốn đỉnh; không nhầm số cạnh với số đỉnh xuất hiện trong cách viết đường đi.

### Vì sao có giá trị nhỏ nhất?

Nếu có đường đi trong đồ thị hữu hạn, có thể bỏ các đoạn vòng để được đường đi không lặp đỉnh. Giữa hai đỉnh khác nhau, đường đi như vậy có nhiều nhất \(n-1\) cạnh, với \(n=\lvert V\rvert\).

Do đó, trong trường hợp không trọng số, khi u và v đi đến được nhau, khoảng cách là một số nguyên hữu hạn. Không cần xét các hành trình đi vòng tùy ý dài để tìm giá trị nhỏ nhất.

Khoảng cách là một giá trị xác định duy nhất, nhưng đường đi đạt giá trị đó có thể không duy nhất.

## 2. Ví dụ và ma trận khoảng cách

Xét đồ thị có các cạnh

\[
AB,\ AC,\ BD,\ CD,\ DE,\ EF.
\]

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
    C --- D
    D --- E((E))
    E --- F((F))
```

Từ A đến D có hai đường ngắn nhất A–B–D và A–C–D, đều dài 2. Từ A đến F có khoảng cách 4.

Theo thứ tự A, B, C, D, E, F, ma trận khoảng cách là

\[
\begin{pmatrix}
0&1&1&2&3&4\\
1&0&2&1&2&3\\
1&2&0&1&2&3\\
2&1&1&0&1&2\\
3&2&2&1&0&1\\
4&3&3&2&1&0
\end{pmatrix}.
\]

Ma trận này khác ma trận kề. Ma trận kề chỉ ghi cạnh trực tiếp, còn mỗi ô ở đây là kết quả tối ưu trên mọi đường đi hợp lệ giữa hai đỉnh.

Trong đồ thị không trọng số, với hai đỉnh khác nhau:

\[
d(u,v)=1\iff u,v\text{ có cạnh nối trực tiếp}.
\]

Một ô lớn hơn 1 vẫn biểu diễn khả năng đi đến được, qua các đỉnh trung gian.

## 3. Các tiên đề khoảng cách trong đồ thị vô hướng liên thông

Nếu đồ thị vô hướng liên thông, mọi khoảng cách đều hữu hạn. Hàm \(d:V\times V\to\mathbb R\) thỏa bốn tính chất của một **metric**.

### 3.1. Không âm

\[
\boxed{d(u,v)\ge0}.
\]

Mọi độ dài là số cạnh, nên không âm. Lấy giá trị nhỏ nhất không làm thay đổi tính chất này.

### 3.2. Bằng 0 khi và chỉ khi hai đỉnh giống nhau

\[
\boxed{d(u,v)=0\iff u=v}.
\]

Nếu \(u=v\), có đường đi độ dài 0. Nếu \(u\ne v\), phải đi ít nhất một cạnh để sang đỉnh khác, nên khoảng cách ít nhất 1.

### 3.3. Đối xứng

\[
\boxed{d(u,v)=d(v,u)}.
\]

Đồ thị vô hướng cho phép đảo chiều mọi đường đi mà không đổi số cạnh. Đảo một đường ngắn nhất u→v cho một đường v→u cùng độ dài, nên \(d(v,u)\le d(u,v)\). Đổi vai trò hai đỉnh cho bất đẳng thức ngược lại.

### 3.4. Bất đẳng thức tam giác

\[
\boxed{d(u,w)\le d(u,v)+d(v,w)}.
\]

Ghép một đường ngắn nhất từ u đến v với một đường ngắn nhất từ v đến w tạo thành hành trình u→w dài \(d(u,v)+d(v,w)\). Nếu có đỉnh lặp, bỏ các đoạn vòng sẽ không làm tăng độ dài. Đường ngắn nhất u→w vì thế không dài hơn hành trình đã ghép.

Bất đẳng thức không nói rằng đi qua v luôn tối ưu. Nó nói một phương án đi qua v cung cấp một cận trên cho khoảng cách cần tìm.

## 4. Khi nào có đẳng thức trong bất đẳng thức tam giác?

Trong đồ thị không trọng số đang xét:

\[
\boxed{
d(s,t)=d(s,v)+d(v,t)
\iff
v\text{ nằm trên ít nhất một đường ngắn nhất từ }s\text{ đến }t
}.
\]

Các khoảng cách ở đây được giả định hữu hạn.

Nếu v nằm trên một đường ngắn nhất, hai đoạn hai bên cũng phải ngắn nhất. Nếu có đoạn ngắn hơn, thay đoạn đó vào sẽ tạo đường s→t ngắn hơn, mâu thuẫn.

Ngược lại, khi có đẳng thức, ghép hai đường ngắn nhất s→v và v→t cho độ dài đúng bằng \(d(s,t)\). Nếu hành trình ghép có đoạn vòng dương, bỏ đoạn ấy sẽ làm độ dài nhỏ hơn \(d(s,t)\), không thể xảy ra. Vì vậy có một đường ngắn nhất đi qua v.

Trong ví dụ:

- B có thể nằm trên đường ngắn nhất A→D vì \(d(A,B)+d(B,D)=1+1=2\).
- C cũng có thể nằm trên một đường ngắn nhất khác.
- E không thể nằm trên đường ngắn nhất A→D vì \(d(A,E)+d(E,D)=3+1=4>2\).

Tính chất này hữu ích khi cần nhận diện những đỉnh có thể tham gia một lời giải tối ưu, thay vì chỉ tìm một đường cụ thể.

## 5. Các lớp khoảng cách từ một nguồn

Với nguồn s, nhóm các đỉnh theo giá trị

\[
L_k=\{v:d(s,v)=k\}.
\]

Trong ví dụ, với nguồn A:

\[
L_0=\{A\},\quad L_1=\{B,C\},\quad L_2=\{D\},
\quad L_3=\{E\},\quad L_4=\{F\}.
\]

Nếu u, v có cạnh nối và đều đi đến được từ s, bất đẳng thức tam giác cho

\[
d(s,u)\le d(s,v)+1,
\qquad
d(s,v)\le d(s,u)+1.
\]

Do đó:

\[
\boxed{\lvert d(s,u)-d(s,v)\rvert\le1}.
\]

Một cạnh không thể nhảy qua hơn một lớp khoảng cách. Hai đầu vẫn có thể ở cùng lớp: trong tam giác, hai láng giềng của nguồn đều ở lớp 1 và cũng có cạnh nối nhau.

Không được thay điều kiện “chênh lệch nhiều nhất 1” bằng “chênh lệch đúng 1” cho mọi đồ thị.

## 6. Đồ thị không liên thông và khoảng cách vô hạn

Nếu u, v thuộc hai thành phần liên thông khác nhau, đặt \(d(u,v)=\infty\). Điều đó biểu diễn không có đường đi, không phải một đường đi rất dài.

Với quy ước số thực mở rộng:

\[
\infty+a=\infty\quad(a\ge0),
\]

các tính chất đối xứng và bất đẳng thức tam giác vẫn có diễn giải phù hợp. Nếu cả \(d(u,v)\) và \(d(v,w)\) hữu hạn, ghép đường đi chứng minh \(d(u,w)\) hữu hạn. Nếu vế phải là vô hạn, bất đẳng thức không đưa ra một cận hữu hạn mới.

Trên toàn đồ thị không liên thông, đây là một **metric mở rộng**, vì cho phép giá trị vô hạn. Trên mỗi thành phần liên thông riêng, khoảng cách lại là metric hữu hạn thông thường.

Trong chương trình, có thể dùng ký hiệu riêng như `-1` để biểu diễn chưa thể đi đến được. Số `-1` khi ấy chỉ là mã biểu diễn, không phải khoảng cách âm và không được đưa vào phép cộng như một khoảng cách thực.

## 7. Đồ thị có hướng và khoảng cách không đối xứng

Trong đồ thị có hướng, đường đi phải tuân theo chiều cạnh. Đặt \(d^+(u,v)\) là độ dài nhỏ nhất từ u đến v theo hướng, hoặc \(\infty\) nếu không có.

Ví dụ A→B→C có

\[
d^+(A,C)=2,\qquad d^+(C,A)=\infty.
\]

Ngay cả khi hai chiều đều đi được, khoảng cách cũng có thể khác nhau. Chẳng hạn, có cạnh trực tiếp A→B nhưng chiều ngược phải qua C, thì khoảng cách hai chiều có thể là 1 và 2.

Tính không âm, \(d^+(v,v)=0\) và bất đẳng thức tam giác vẫn đúng trong mô hình không trọng số. Nhưng mất đối xứng, nên không thể gọi đó là metric thông thường trên các đỉnh.

Ma trận khoảng cách có hướng vì thế không nhất thiết đối xứng. Nếu cần đại lượng đối xứng, phải định nghĩa một đại lượng mới phù hợp mục tiêu, thay vì tự coi hai hướng như nhau.

## 8. Khoảng cách trong đồ thị có trọng số

Với trọng số cạnh \(w(e)\), độ dài đường đi là

\[
\ell_w(P)=\sum_{e\in P}w(e),
\]

và khoảng cách là tổng nhỏ nhất. Trong phần này, vẫn xét đồ thị hữu hạn.

### Trọng số dương trên đồ thị vô hướng

Nếu mọi trọng số dương và đồ thị liên thông, khoảng cách có trọng số vẫn là một metric. Đảo đường đi giữ tổng trọng số; ghép đường đi chứng minh bất đẳng thức tam giác; một đường giữa hai đỉnh khác nhau có chi phí dương.

Khoảng cách có thể không nguyên, tùy đơn vị trọng số. Đường có ít cạnh nhất chưa chắc có tổng chi phí nhỏ nhất.

Ví dụ, cạnh trực tiếp u–v có trọng số 10, còn u–a và a–v có trọng số 2, 3. Khoảng cách theo số cạnh là 1; khoảng cách theo trọng số là 5 và đạt qua hai cạnh.

### Trọng số không âm có thể bằng 0

Tính đối xứng và bất đẳng thức tam giác vẫn giữ trong đồ thị vô hướng, nhưng hai đỉnh khác nhau có thể có khoảng cách 0. Một cạnh trọng số 0 giữa u, v đã cho ví dụ như vậy.

Do đó, điều kiện \(d(u,v)=0\iff u=v\) có thể sai. Trong trường hợp liên thông, đại lượng này thường được gọi là **giả metric**.

Những phát biểu cần chi phí dương phải được kiểm tra lại khi cho phép 0. Chẳng hạn, một hành trình tối ưu có thể đi thêm một đoạn vòng tổng chi phí 0 mà không tăng giá trị, dù ta vẫn có thể loại đoạn đó để tìm một đường tối ưu không lặp.

### Nếu có trọng số âm

Không còn bảo đảm không âm hoặc những tính chất metric ở trên. Nếu xét hành trình cho phép lặp và có một chu trình âm trên một tuyến từ s đến t, có thể lặp chu trình để giảm tổng chi phí không giới hạn; khi đó không có giá trị nhỏ nhất hữu hạn theo mô hình ấy.

Cần phân biệt việc tối ưu trên mọi hành trình với việc chỉ xét đường đi không lặp đỉnh. Những kết luận về khoảng cách trong bài được dùng theo đúng giả thiết không trọng số hoặc trọng số không âm/dương đã nêu.

## 9. Thêm hoặc bỏ cạnh ảnh hưởng thế nào?

Nếu giữ nguyên các đỉnh và thêm cạnh, mọi đường cũ vẫn còn. Tập phương án lớn hơn nên khoảng cách không thể tăng:

\[
\boxed{d_{G\text{ thêm cạnh}}(u,v)\le d_G(u,v)}.
\]

Ngược lại, xóa cạnh có thể giữ khoảng cách, làm nó tăng hoặc khiến hai đỉnh không còn nối được.

Nếu H là đồ thị con của G, với u, v thuộc H, thì

\[
d_G(u,v)\le d_H(u,v),
\]

vì mọi đường trong H cũng là đường trong G. Với đồ thị có trọng số, so sánh này giả định các cạnh được giữ vẫn giữ nguyên trọng số và các khoảng cách được xác định trong cùng mô hình.

Khuyên và các bản sao cạnh song song không làm giảm khoảng cách không trọng số giữa các đỉnh: chúng không tạo một bước chuyển mới đến một đỉnh chưa kề. Trong đồ thị có trọng số, một cạnh song song rẻ hơn có thể làm giảm khoảng cách.

### Cây BFS không giữ mọi khoảng cách đôi một

Cây BFS từ nguồn s giữ khoảng cách từ s đến mọi đỉnh tìm được, nhưng có thể làm tăng khoảng cách giữa các cặp khác.

Trong ví dụ chính, một cây BFS từ A có thể giữ các cạnh AB, AC, BD, DE, EF và bỏ CD. Khoảng cách A→D vẫn là 2, nhưng C→D tăng từ 1 trong đồ thị lên 3 trong cây, qua C–A–B–D.

Đây là một ví dụ về việc rút gọn cấu trúc giữ đúng một loại truy vấn mà không giữ mọi thông tin khoảng cách.

## 10. Độ lệch tâm, bán kính và đường kính

Phần này xét đồ thị vô hướng hữu hạn, liên thông và không rỗng.

**Độ lệch tâm** của v là khoảng cách xa nhất từ v đến một đỉnh:

\[
e(v)=\max_{u\in V}d(v,u).
\]

**Bán kính** là độ lệch tâm nhỏ nhất:

\[
\operatorname{rad}(G)=\min_{v\in V}e(v).
\]

**Đường kính** là khoảng cách lớn nhất giữa hai đỉnh:

\[
\operatorname{diam}(G)=\max_{u,v\in V}d(u,v)=\max_v e(v).
\]

Các đỉnh đạt độ lệch tâm bằng bán kính gọi là các tâm của đồ thị.

Trong ví dụ:

| Đỉnh | A | B | C | D | E | F |
|---|---:|---:|---:|---:|---:|---:|
| \(e(v)\) | 4 | 3 | 3 | 2 | 3 | 4 |

Vì vậy, bán kính bằng 2, tâm duy nhất là D, đường kính bằng 4.

### Quan hệ giữa bán kính và đường kính

\[
\boxed{\operatorname{rad}(G)\le\operatorname{diam}(G)\le2\operatorname{rad}(G)}.
\]

Bất đẳng thức đầu đến từ việc giá trị nhỏ nhất của \(e(v)\) không vượt giá trị lớn nhất. Với bất đẳng thức sau, chọn một tâm c. Với mọi u, v:

\[
d(u,v)\le d(u,c)+d(c,v)
\le2\operatorname{rad}(G).
\]

Lấy lớn nhất trên mọi cặp cho kết luận. Đồ thị một đỉnh có bán kính và đường kính đều bằng 0. Với đồ thị không liên thông, nên xác định phạm vi đang xét, chẳng hạn tính riêng trên từng thành phần, thay vì áp dụng các định nghĩa hữu hạn mà bỏ qua giá trị vô hạn.

## 11. Tìm khoảng cách không trọng số bằng BFS trong Java

BFS thăm các đỉnh theo từng lớp khoảng cách. Khi một đỉnh được phát hiện lần đầu từ u, gán khoảng cách bằng `distance[u] + 1`.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;

public class GraphDistance {
    public static int[] fromSource(List<List<Integer>> graph, int source) {
        int n = graph.size();
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException("Invalid source");
        }

        int[] distance = new int[n];
        Arrays.fill(distance, -1);
        Deque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : graph.get(u)) {
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue.addLast(v);
                }
            }
        }
        return distance;
    }

    private static void addEdge(List<List<Integer>> graph, int u, int v) {
        graph.get(u).add(v);
        graph.get(v).add(u);
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = new ArrayList<>();
        for (int v = 0; v < 7; v++) {
            graph.add(new ArrayList<>());
        }
        addEdge(graph, 0, 1); // A-B
        addEdge(graph, 0, 2); // A-C
        addEdge(graph, 1, 3); // B-D
        addEdge(graph, 2, 3); // C-D
        addEdge(graph, 3, 4); // D-E
        addEdge(graph, 4, 5); // E-F; thêm G ở chỉ số 6, cô lập.

        System.out.println(Arrays.toString(fromSource(graph, 0)));
        // [0, 1, 1, 2, 3, 4, -1]
    }
}
```

Danh sách kề được giả định chứa các chỉ số đỉnh hợp lệ. Với đồ thị có hướng, hàm BFS vẫn dùng được nếu mỗi danh sách chỉ ghi các cạnh ra; ví dụ trong `main` thêm cạnh hai phía vì đang mô hình hóa vô hướng.

### Vì sao phát hiện lần đầu cho khoảng cách nhỏ nhất?

Hàng đợi xử lý hết các đỉnh lớp k trước khi xử lý lớp \(k+1\). Một đỉnh mới được nối từ lớp k có một đường dài \(k+1\). Nếu có đường ngắn hơn, đỉnh đứng trước nó trên đường ngắn ấy đã thuộc một lớp sớm hơn và phải phát hiện nó trước đó, mâu thuẫn.

Đánh dấu ngay khi đưa vào hàng đợi bảo đảm mỗi đỉnh chỉ được đưa vào một lần. Với danh sách kề, thời gian là \(O(n+m)\), bộ nhớ phụ là \(O(n)\).

Có thể lưu thêm đỉnh cha tại lần phát hiện đầu để khôi phục một đường ngắn nhất. Thứ tự duyệt có thể chọn đường khác khi có nhiều lời giải, nhưng các giá trị khoảng cách không đổi.

BFS tối ưu số cạnh khi mọi bước có cùng chi phí. Với trọng số không âm khác nhau, cần phương pháp xét tổng trọng số, chẳng hạn Dijkstra theo các điều kiện của thuật toán đó.

## 12. Những lỗi thường gặp

- Đếm số đỉnh trên đường thay vì số cạnh.
- Cho rằng không có cạnh trực tiếp nghĩa là khoảng cách vô hạn.
- Nhầm khoảng cách duy nhất với đường ngắn nhất duy nhất.
- Áp dụng đối xứng cho đồ thị có hướng.
- Dùng mã `-1` cho không đến được rồi đưa nó vào phép cộng hoặc lấy nhỏ nhất như một giá trị khoảng cách thật.
- Cho rằng hai đầu một cạnh phải có khoảng cách đến nguồn chênh đúng 1.
- Dùng BFS để tối thiểu tổng trọng số khác nhau.
- Gọi khoảng cách có trọng số 0 giữa hai đỉnh khác nhau là metric mà chưa kiểm tra tiên đề phân biệt.
- Tưởng cây BFS giữ tất cả khoảng cách đôi một.
- Tính bán kính, đường kính hữu hạn trên đồ thị không liên thông mà không nói rõ quy ước.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đọc khoảng cách

Trong đồ thị ví dụ chính, tìm \(d(B,F)\), \(d(C,E)\), \(d(A,D)\).

**Lời giải:** lần lượt là 3, 2, 2. Các đường tương ứng có thể là B–D–E–F, C–D–E, A–B–D.

### Bài 2. Đẳng thức tam giác

Trong ví dụ, D có nằm trên một đường ngắn nhất từ A đến F không?

**Lời giải:** có, vì \(d(A,D)+d(D,F)=2+2=4=d(A,F)\).

### Bài 3. Hai đầu cạnh cùng lớp

Nguồn s kề cả u và v, đồng thời u kề v. Khoảng cách từ s đến u, v bằng bao nhiêu? Điều này có mâu thuẫn với cận chênh lệch 1 không?

**Lời giải:** cả hai bằng 1. Chênh lệch bằng 0, vẫn thỏa \(\lvert d(s,u)-d(s,v)\rvert\le1\).

### Bài 4. Metric và đồ thị có hướng

Với A→B→C, có thể coi khoảng cách có hướng là metric thông thường trên ba đỉnh không?

**Lời giải:** không. \(d^+(A,C)=2\) nhưng \(d^+(C,A)=\infty\), nên không đối xứng và không hữu hạn trên mọi cặp.

### Bài 5. Cạnh trọng số 0

Hai đỉnh khác nhau u, v được nối bằng cạnh trọng số 0, các trọng số khác không âm. Tiên đề metric nào có thể bị vi phạm?

**Lời giải:** điều kiện khoảng cách bằng 0 chỉ khi hai đỉnh giống nhau. Ta có \(d(u,v)=0\) dù \(u\ne v\).

### Bài 6. Thêm cạnh

Trong ví dụ chính, thêm cạnh trực tiếp A–F. Khoảng cách A–F thay đổi thế nào? Có cặp nào tăng khoảng cách không?

**Lời giải:** A–F giảm từ 4 xuống 1. Không có cặp nào tăng vì mọi đường cũ vẫn còn.

### Bài 7. Kiểm tra một ma trận khoảng cách được đề xuất

Một người đề xuất \(d(A,B)=1\), \(d(B,C)=1\), \(d(A,C)=3\) trong một đồ thị vô hướng không trọng số. Các giá trị có thể đồng thời đúng không?

**Lời giải:** không. Bất đẳng thức tam giác yêu cầu \(d(A,C)\le1+1=2\). Hai đường ngắn độ dài 1 ghép qua B đã cho một phương án tốt hơn giá trị 3.

Khoảng cách đồ thị xuất phát từ một phép tối ưu trên đường đi. Tính đối xứng phụ thuộc vào hướng, tính phân biệt phụ thuộc vào chi phí dương, còn bất đẳng thức tam giác đến từ khả năng ghép đường. Hiểu nguồn gốc từng tính chất giúp áp dụng đúng cả trong chứng minh lẫn thuật toán.
