# Cây có gốc, quan hệ tổ tiên và quan hệ hậu duệ

Một cây vô hướng mô tả kết nối không có chu trình. Khi chọn một đỉnh làm gốc, đường đi duy nhất từ gốc đến mỗi đỉnh tạo ra một cấu trúc phân cấp: cha, con, tổ tiên và hậu duệ.

Các quan hệ này là nền tảng cho cây thư mục, cấu trúc cú pháp, phạm vi lồng nhau và nhiều thuật toán xử lý phân cấp. Điều quan trọng là phân biệt quan hệ trực tiếp cha–con với quan hệ qua nhiều mức, đồng thời nói rõ có tính chính đỉnh đang xét hay không.

## 1. Từ cây vô hướng đến cây có gốc

Xét cây hữu hạn \(T=(V,E)\), với \(V\ne\varnothing\): đồ thị vô hướng liên thông và không có chu trình. Giữa hai đỉnh bất kỳ có đúng một đường đi đơn.

Chọn \(r\in V\) làm **gốc**. Cặp \((T,r)\) là một cây có gốc.

Với mỗi đỉnh \(v\ne r\), đường đi duy nhất từ \(r\) đến \(v\) có một đỉnh đứng ngay trước \(v\). Đỉnh đó là **cha** của \(v\), ký hiệu \(\operatorname{parent}(v)\).

Gốc không có cha. Mỗi đỉnh khác gốc có đúng một cha. Khi hướng mỗi cạnh từ cha xuống con, ta được một cấu trúc có hướng từ gốc ra các đỉnh còn lại.

Việc chọn gốc không thêm hoặc xóa cạnh của cây ban đầu. Nó bổ sung cách diễn giải phân cấp cho những cạnh đã có.

## 2. Ví dụ xuyên suốt

Chọn A làm gốc của cây sau:

```mermaid
graph TD
    A((A)) --> B((B))
    A --> C((C))
    B --> D((D))
    B --> E((E))
    C --> F((F))
    E --> G((G))
    E --> H((H))
    F --> I((I))
```

Các mũi tên biểu diễn hướng cha→con sau khi chọn gốc. Cây có 9 đỉnh và 8 cạnh.

| Đỉnh | Cha | Các con | Độ sâu |
|---|---|---|---:|
| A | Không có | B, C | 0 |
| B | A | D, E | 1 |
| C | A | F | 1 |
| D | B | Không có | 2 |
| E | B | G, H | 2 |
| F | C | I | 2 |
| G | E | Không có | 3 |
| H | E | Không có | 3 |
| I | F | Không có | 3 |

Đường từ gốc đến H là A–B–E–H. Từ đường đi này, ta đọc được cha của H là E và toàn bộ các đỉnh nằm phía trên H.

## 3. Cha, con, anh chị em và lá

Nếu \(u=\operatorname{parent}(v)\), thì v là **con** của u. Đây là quan hệ trực tiếp qua một cạnh theo hướng từ gốc xuống.

Hai đỉnh khác nhau có cùng cha được gọi là các đỉnh **anh chị em**. Trong ví dụ:

- B, C là anh chị em.
- D, E là anh chị em.
- G, H là anh chị em.

Một **lá của cây có gốc** là đỉnh không có con. Các lá trong ví dụ là D, G, H, I. Đỉnh có ít nhất một con là đỉnh trong theo cách gọi dùng ở đây.

### Lá có gốc và bậc vô hướng

Với đỉnh không phải gốc:

\[
\deg_T(v)=1+\text{số con của }v,
\]

vì một cạnh nối lên cha và các cạnh còn lại nối xuống con. Do đó, đỉnh không phải gốc là lá khi và chỉ khi bậc vô hướng bằng 1.

Với gốc:

\[
\deg_T(r)=\text{số con của }r.
\]

Một gốc có bậc 1 vẫn có một con nên không phải lá có gốc. Nếu cây chỉ có một đỉnh, đỉnh đó vừa là gốc vừa là lá, dù bậc vô hướng bằng 0.

## 4. Tổ tiên và hậu duệ: quy ước có tính chính đỉnh không?

Có hai quy ước thường gặp. Để tránh nhầm, ta phân biệt rõ hai quan hệ.

### 4.1. Tổ tiên thực sự

Đỉnh u là **tổ tiên thực sự** của v nếu u nằm trên đường từ gốc đến v và \(u\ne v\). Tương đương, đi lên cha từ v một số bước dương sẽ gặp u.

Đỉnh v khi đó là **hậu duệ thực sự** của u.

Trong bài này, khi chỉ nói “tổ tiên” hoặc “hậu duệ” mà không thêm điều kiện khác, ta dùng nghĩa thực sự, không tính chính đỉnh.

Ví dụ:

- Tổ tiên của H là A, B, E.
- Hậu duệ của B là D, E, G, H.
- A không có tổ tiên.
- Một lá không có hậu duệ.

### 4.2. Tổ tiên hoặc chính đỉnh

Đỉnh u là **tổ tiên hoặc chính đỉnh v** nếu u nằm trên đường từ gốc đến v, cho phép \(u=v\).

Theo quy ước này, mọi đỉnh là tổ tiên của chính nó. Tập tổ tiên hoặc chính H là \(\{A,B,E,H\}\).

Tương tự, “hậu duệ hoặc chính đỉnh” bao gồm đỉnh đang xét. Quy ước này thuận tiện khi mô tả cây con và khi tìm tổ tiên chung gần nhất.

Một hàm mang tên `isAncestor` trong mã nguồn có thể dùng một trong hai cách. Tên hàm chưa đủ; cần xem định nghĩa hoặc điều kiện so sánh của nó.

## 5. Tính chất của các quan hệ

### 5.1. Cha là một trường hợp của tổ tiên

Mọi cha đều là tổ tiên thực sự của con, nhưng không phải mọi tổ tiên đều là cha. A là tổ tiên của H nhưng không phải cha H.

Quan hệ cha–con không bắc cầu: A là cha B, B là cha E, nhưng A không phải cha E. Quan hệ tổ tiên thực sự có tính bắc cầu: nếu u là tổ tiên v và v là tổ tiên w, thì u là tổ tiên w.

### 5.2. Không thể đồng thời là tổ tiên thực sự của nhau

Nếu u là tổ tiên thực sự của v, đi từ u xuống v cần ít nhất một cạnh. Không thể đồng thời đi từ v xuống u trong cùng cấu trúc có gốc, vì như vậy sẽ tạo chu trình.

Quan hệ tổ tiên thực sự vì thế phi phản xạ và bất đối xứng.

### 5.3. Tổ tiên hoặc chính đỉnh tạo một thứ tự bộ phận

Đặt

\[
u\preceq v\iff u\text{ là tổ tiên hoặc chính đỉnh }v.
\]

Quan hệ này:

- Phản xạ: đường gốc→v chứa v.
- Phản đối xứng: nếu \(u\preceq v\) và \(v\preceq u\), thì \(u=v\).
- Bắc cầu: hai quan hệ nằm trên đường từ gốc có thể nối tiếp nhau.

Do đó, nó là một thứ tự bộ phận. Không phải hai đỉnh bất kỳ đều so sánh được: D và H không là tổ tiên của nhau; G và I cũng nằm ở hai nhánh khác nhau.

Các tổ tiên của **một đỉnh cố định** lại nằm trên cùng một đường đi nên được sắp thứ tự từ gốc xuống đỉnh đó.

## 6. Độ sâu và số lượng tổ tiên

Độ sâu \(\operatorname{depth}(v)\) là số cạnh trên đường từ gốc đến v. Ta chọn

\[
\operatorname{depth}(r)=0,
\]

và với mọi đỉnh khác gốc:

\[
\operatorname{depth}(v)
=\operatorname{depth}(\operatorname{parent}(v))+1.
\]

Trên đường đi có \(\operatorname{depth}(v)\) đỉnh đứng trước v, nên

\[
\boxed{\text{số tổ tiên thực sự của }v=\operatorname{depth}(v)}.
\]

Nếu tính cả v, số lượng bằng \(\operatorname{depth}(v)+1\).

Trong ví dụ, H có độ sâu 3 và ba tổ tiên A, B, E.

Nếu u là tổ tiên thực sự của v thì \(\operatorname{depth}(u)<\operatorname{depth}(v)\). Chiều ngược lại không đúng: B có độ sâu 1, I có độ sâu 3, nhưng B không phải tổ tiên I.

Độ sâu chỉ nói khoảng cách đến gốc, chưa xác định đỉnh nằm trên nhánh nào.

## 7. Cây con có gốc tại một đỉnh

Cây con có gốc tại v gồm v và **mọi hậu duệ của v**, cùng các cạnh nối chúng. Ký hiệu tập đỉnh của cây con là \(T_v\).

Trong ví dụ:

\[
T_B=\{B,D,E,G,H\},
\qquad
T_E=\{E,G,H\},
\qquad
T_I=\{I\}.
\]

Cây con luôn chứa chính gốc của nó. Vì vậy:

\[
\boxed{\text{số hậu duệ thực sự của }v=\lvert T_v\rvert-1}.
\]

Mọi cây con của cùng một cây có gốc đều có một trong hai quan hệ:

- Lồng nhau, nếu một gốc là tổ tiên của gốc còn lại.
- Rời nhau, nếu hai gốc không là tổ tiên của nhau.

Chẳng hạn, \(T_E\subseteq T_B\), còn \(T_B\cap T_C=\varnothing\).

Nếu hai cây con có một đỉnh chung w, hai gốc đều nằm trên đường từ gốc toàn cây đến w. Trên một đường đi, một gốc phải đứng trước gốc kia, nên một cây con chứa cây con còn lại. Đây là lý do không thể có hai cây con chỉ chồng lấn một phần theo cách tùy ý.

## 8. Kiểm tra tổ tiên bằng cách đi lên cha

Một cách trực tiếp để kiểm tra u có phải tổ tiên thực sự của v là:

```text
current = parent[v]
while current tồn tại:
    if current == u:
        return true
    current = parent[current]
return false
```

Nếu cần quan hệ có tính chính đỉnh, bắt đầu từ v thay vì `parent[v]`.

Cách này dùng thời gian tỉ lệ với số mức đi lên, tối đa bằng chiều cao cây. Nó phù hợp khi ít truy vấn hoặc cây nông.

Nếu hỏi nhiều cặp trên một cây cố định, có thể tiền xử lý để mỗi truy vấn chỉ cần vài phép so sánh.

## 9. Dùng thứ tự DFS để biến cây con thành một đoạn

Thực hiện DFS từ gốc, thăm trọn một cây con trước khi chuyển sang cây con khác. Gán số thứ tự tăng dần **chỉ khi đi vào một đỉnh**:

```text
tin[v] = timer
timer += 1
duyệt DFS mọi con của v
tout[v] = timer
```

Trong quy ước này, `tout` không tăng thêm đồng hồ khi đi ra. Mọi đỉnh trong cây con v có thứ tự vào nằm trong đoạn nửa mở

\[
\boxed{[\operatorname{tin}(v),\operatorname{tout}(v))}.
\]

Vì vậy:

\[
\boxed{
u\text{ là tổ tiên hoặc chính }v
\iff
\operatorname{tin}(u)\le\operatorname{tin}(v)<\operatorname{tout}(u)
}.
\]

Quan hệ tổ tiên thực sự chỉ cần thêm điều kiện \(u\ne v\).

### Ví dụ thời điểm vào và ra

Nếu duyệt B trước C, D trước E và G trước H, thứ tự vào là A, B, D, E, G, H, C, F, I.

| Đỉnh | `tin` | `tout` | Kích thước cây con |
|---|---:|---:|---:|
| A | 0 | 9 | 9 |
| B | 1 | 6 | 5 |
| C | 6 | 9 | 3 |
| D | 2 | 3 | 1 |
| E | 3 | 6 | 3 |
| F | 7 | 9 | 2 |
| G | 4 | 5 | 1 |
| H | 5 | 6 | 1 |
| I | 8 | 9 | 1 |

E là tổ tiên của H vì \(3\le5<6\). B không phải tổ tiên của I vì \(8\notin[1,6)\).

C có `tin` bằng 6, đúng bằng `tout` của B. Nhờ đoạn nửa mở, C không bị tính vào cây con B.

Ta còn có:

\[
\boxed{\lvert T_v\rvert=\operatorname{tout}(v)-\operatorname{tin}(v)}.
\]

Một số tài liệu tăng đồng hồ cả lúc vào lẫn lúc ra và dùng công thức so sánh khác. Cần giữ thống nhất quy ước thời gian; không ghép công thức kích thước cây con ở đây với cách đánh dấu hai lần đó.

## 10. Minh họa tiền xử lý và truy vấn trong Java

Đầu vào của đoạn mã được giả định đã là một cây đơn vô hướng không rỗng, với các chỉ số đỉnh hợp lệ. Các cạnh được lưu ở cả hai phía trong danh sách kề.

```java
import java.util.ArrayList;
import java.util.List;

public class TreeRelations {
    private final List<List<Integer>> graph;
    private final int[] parent;
    private final int[] depth;
    private final int[] tin;
    private final int[] tout;
    private int timer;

    public TreeRelations(List<List<Integer>> graph, int root) {
        int n = graph.size();
        if (n == 0 || root < 0 || root >= n) {
            throw new IllegalArgumentException("Require a nonempty tree and valid root");
        }
        this.graph = graph;
        parent = new int[n];
        depth = new int[n];
        tin = new int[n];
        tout = new int[n];
        dfs(root, -1);
    }

    private void dfs(int u, int p) {
        parent[u] = p;
        tin[u] = timer++;
        for (int v : graph.get(u)) {
            if (v != p) {
                depth[v] = depth[u] + 1;
                dfs(v, u);
            }
        }
        tout[u] = timer;
    }

    public boolean isAncestorOrSelf(int u, int v) {
        return tin[u] <= tin[v] && tin[v] < tout[u];
    }

    public boolean isProperAncestor(int u, int v) {
        return u != v && isAncestorOrSelf(u, v);
    }

    public int subtreeSize(int v) {
        return tout[v] - tin[v];
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = new ArrayList<>();
        for (int v = 0; v < 9; v++) {
            graph.add(new ArrayList<>());
        }
        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3}, {1, 4},
            {2, 5}, {4, 6}, {4, 7}, {5, 8}
        };
        for (int[] edge : edges) {
            graph.get(edge[0]).add(edge[1]);
            graph.get(edge[1]).add(edge[0]);
        }

        TreeRelations tree = new TreeRelations(graph, 0); // Gốc A.
        System.out.println(tree.isProperAncestor(1, 7)); // true: B là tổ tiên H
        System.out.println(tree.isProperAncestor(1, 8)); // false: B không là tổ tiên I
        System.out.println(tree.isAncestorOrSelf(4, 4)); // true
        System.out.println(tree.isProperAncestor(4, 4)); // false
        System.out.println(tree.subtreeSize(1));         // 5
    }
}
```

DFS trên cây có \(n-1\) cạnh dùng \(O(n)\) thời gian; các mảng dùng \(O(n)\) bộ nhớ. Sau đó, mỗi truy vấn tổ tiên hoặc kích thước cây con dùng \(O(1)\) thời gian.

Bản DFS đệ quy còn dùng ngăn xếp theo chiều cao cây. Với cây rất sâu, có thể triển khai DFS bằng ngăn xếp tường minh, giữ rõ thời điểm bắt đầu và kết thúc xử lý từng đỉnh.

Nếu dữ liệu đầu vào chưa được bảo đảm là cây, cần kiểm tra tính liên thông và không chu trình trước khi dùng cách bỏ cạnh về cha như trên. Các thời điểm DFS cũng thuộc về cây và gốc tại lúc tiền xử lý; thay gốc hoặc thay cấu trúc cây yêu cầu cập nhật cách trả lời phù hợp.

## 11. Tổ tiên chung gần nhất và đường đi giữa hai đỉnh

Hai đỉnh u, v luôn có ít nhất một tổ tiên chung theo nghĩa **có tính chính đỉnh**, vì gốc nằm trên cả hai đường từ gốc.

**Tổ tiên chung gần nhất**, ký hiệu \(\operatorname{LCA}(u,v)\), là đỉnh chung có độ sâu lớn nhất. Các tổ tiên chung nằm trên cùng một đường từ gốc, nên đỉnh sâu nhất này là duy nhất.

Trong ví dụ:

\[
\operatorname{LCA}(G,H)=E,
\qquad
\operatorname{LCA}(D,H)=B,
\]

\[
\operatorname{LCA}(E,H)=E,
\qquad
\operatorname{LCA}(G,I)=A.
\]

Việc tính chính đỉnh giải thích vì sao LCA(E, H) có thể là E.

Đường đi từ u đến v đi lên đến LCA rồi đi xuống. Vì thế, trong cây không trọng số:

\[
\boxed{
\operatorname{dist}(u,v)
=\operatorname{depth}(u)+\operatorname{depth}(v)
-2\operatorname{depth}(\operatorname{LCA}(u,v))
}.
\]

Ví dụ, G và I đều có độ sâu 3, LCA là A có độ sâu 0, nên khoảng cách bằng 6. Đây là cấu trúc của đường đi duy nhất, không đòi hỏi xét mọi hành trình giữa hai đỉnh.

## 12. Đổi gốc làm thay đổi quan hệ phân cấp

Quan hệ tổ tiên phụ thuộc vào gốc, không chỉ phụ thuộc tập cạnh vô hướng.

Trong cây ví dụ, khi gốc là A, A là tổ tiên của E. Nếu chọn E làm gốc, đường từ E đến A là E–B–A, nên E trở thành tổ tiên của A. Những cạnh vô hướng vẫn giữ nguyên.

Tương tự, cây đường đi A–B–C:

- Gốc B cho hai lá A và C.
- Gốc A cho một lá có gốc là C; A có con B nên không phải lá có gốc.

Khoảng cách vô hướng giữa hai đỉnh không đổi khi đổi gốc, nhưng cha, độ sâu, cây con và tổ tiên chung gần nhất có thể đổi.

Một đồ thị có hướng không chu trình cũng chưa chắc là cây có gốc. Ví dụ A→B, A→C, B→D, C→D có hai đường từ A đến D và D có hai cha theo các cạnh vào. Cấu trúc đó không đáp ứng giả thiết mỗi đỉnh khác gốc có đúng một cha và một đường từ gốc.

## 13. Một phép đếm từ quan hệ tổ tiên

Xét các cặp có thứ tự \((u,v)\) mà u là tổ tiên thực sự của v. Có thể đếm theo hai cách:

- Cố định v: có \(\operatorname{depth}(v)\) tổ tiên.
- Cố định u: có \(\lvert T_u\rvert-1\) hậu duệ thực sự.

Do đó:

\[
\boxed{
\sum_{v\in V}\operatorname{depth}(v)
=\sum_{u\in V}(\lvert T_u\rvert-1)
}.
\]

Trong ví dụ, tổng độ sâu bằng

\[
0+1+1+2+2+2+3+3+3=17.
\]

Đếm theo hậu duệ cho \(8+4+2+0+2+1+0+0+0=17\), khớp nhau.

Với cây có \(n\ge1\) đỉnh, số cặp như vậy ít nhất là \(n-1\), vì gốc là tổ tiên của mọi đỉnh khác. Nhiều nhất là \(\binom n2\), vì trong mỗi cặp hai đỉnh khác nhau, có nhiều nhất một chiều là quan hệ tổ tiên.

Cây hình sao có gốc tại tâm đạt cận dưới; cây đường đi có gốc tại một đầu đạt cận trên. Hình dạng phân cấp ảnh hưởng trực tiếp đến số quan hệ tổ tiên phải xét.

## 14. Những lỗi thường gặp

- Dùng từ tổ tiên mà không xác định có tính chính đỉnh hay không.
- Nhầm cha với mọi tổ tiên ở các mức cao hơn.
- Kết luận tổ tiên chỉ từ việc độ sâu nhỏ hơn.
- Không tính chính v trong cây con có gốc tại v.
- Gọi mọi đỉnh bậc 1 là lá có gốc, kể cả gốc đang có một con.
- Dùng công thức thời điểm DFS của một quy ước cho mảng thời gian tạo bằng quy ước khác.
- Coi một DAG bất kỳ là cây có gốc.
- Giữ kết quả tiền xử lý cũ sau khi đổi gốc hoặc thay cấu trúc mà không cập nhật.

## 15. Bài tập tự luyện có lời giải

### Bài 1. Liệt kê tổ tiên và hậu duệ

Trong cây ví dụ có gốc A, hãy liệt kê tổ tiên thực sự của G và hậu duệ thực sự của E.

**Lời giải:** tổ tiên của G là A, B, E. Hậu duệ của E là G, H. Tập đỉnh cây con E là \(\{E,G,H\}\), có thêm chính E.

### Bài 2. Độ sâu có đủ không?

B có độ sâu 1, I có độ sâu 3. Điều này có chứng minh B là tổ tiên I không?

**Lời giải:** không. Đường từ gốc đến I là A–C–F–I, không chứa B. So độ sâu chỉ là điều kiện cần khi đã có quan hệ tổ tiên thực sự.

### Bài 3. Kiểm tra bằng khoảng DFS

Cho `tin[B] = 1`, `tout[B] = 6`, `tin[H] = 5`, `tin[C] = 6` theo quy ước đồng hồ chỉ tăng khi vào đỉnh. B là tổ tiên của H và C không?

**Lời giải:** H thuộc đoạn \([1,6)\), nên B là tổ tiên H. C nằm đúng tại đầu phải bị loại của đoạn, nên không thuộc cây con B.

### Bài 4. Cây chỉ có một đỉnh

Một cây chỉ có gốc r. Số tổ tiên thực sự, số hậu duệ thực sự và kích thước cây con r bằng bao nhiêu?

**Lời giải:** lần lượt là 0, 0 và 1. r là tổ tiên hoặc chính đỉnh của r, nhưng không là tổ tiên thực sự của chính nó. r cũng là lá vì không có con.

### Bài 5. Tổ tiên chung gần nhất

Trong ví dụ, tìm LCA(D, H) và khoảng cách giữa D, H.

**Lời giải:** LCA là B. Độ sâu D bằng 2, H bằng 3, B bằng 1, nên khoảng cách là \(2+3-2\cdot1=3\), ứng với D–B–E–H.

### Bài 6. Đếm quan hệ trên một đường đi

Cây là đường đi có 5 đỉnh, gốc ở một đầu. Có bao nhiêu cặp \((u,v)\) mà u là tổ tiên thực sự của v?

**Lời giải:** các độ sâu là 0, 1, 2, 3, 4. Tổng bằng 10, cũng là \(\binom52\). Mọi cặp hai đỉnh khác nhau có đúng một chiều tổ tiên.

Chọn gốc biến đường đi duy nhất trong cây thành một quan hệ phân cấp. Khi giữ rõ quy ước về chính đỉnh, quan hệ cha–con, độ sâu và cây con hỗ trợ nhau để diễn giải cấu trúc, chứng minh các tính chất và xây dựng truy vấn tổ tiên hiệu quả.
