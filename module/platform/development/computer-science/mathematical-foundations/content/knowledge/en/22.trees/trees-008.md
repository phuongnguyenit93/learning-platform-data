# Cây khung và mối liên hệ với đồ thị gốc

Một đồ thị liên thông có thể có nhiều tuyến khác nhau nối các đỉnh. Nếu chỉ giữ lại đủ cạnh để mọi đỉnh vẫn nối được với nhau mà không còn chu trình, ta thu được một **cây khung**.

Cây khung giữ toàn bộ đỉnh và giữ khả năng liên thông, nhưng thường bỏ bớt thông tin về đường đi, khoảng cách và các tuyến dự phòng của đồ thị gốc. Trong chương **Cây**, bài này xây dựng chính xác quan hệ đó, giải thích cách tạo cây khung và cách trao đổi cạnh mà vẫn giữ cấu trúc cây.

## 1. Định nghĩa

Xét đồ thị hữu hạn, đơn, vô hướng:

\[
G=(V,E),\qquad |V|=n,\quad |E|=m.
\]

Trong phần nói về cây khung, giả sử \(n\ge1\).

Một đồ thị:

\[
T=(V,F)
\]

là cây khung của G nếu:

1. \(F\subseteq E\): chỉ dùng các cạnh đã có trong đồ thị gốc.
2. T giữ nguyên toàn bộ tập đỉnh V.
3. T liên thông và không có chu trình.

Vì T là cây trên n đỉnh:

\[
\boxed{|F|=n-1.}
\]

“Khung” ở đây nói về việc bao trùm toàn bộ đỉnh. Không được bỏ một đỉnh để tránh xử lý một phần khó nối của đồ thị.

Một cây khung là đồ thị con bao trùm, nhưng thường không phải đồ thị cảm sinh của G. Nếu đã giữ toàn bộ V, đồ thị cảm sinh \(G[V]\) là chính G và không cho phép bỏ thêm cạnh.

## 2. Khi nào tồn tại cây khung?

### 2.1. Định lý tồn tại

Với đồ thị có ít nhất một đỉnh:

\[
\boxed{G\text{ có cây khung}\Longleftrightarrow G\text{ liên thông}.}
\]

**Nếu có cây khung:** giữa mọi cặp đỉnh có đường đi trong T. Vì các cạnh của T đều thuộc G, đường đi đó cũng có trong G. Do đó G liên thông.

**Nếu G liên thông:** có thể xây dựng một cây khung bằng cách thêm dần các đỉnh hoặc bỏ dần các cạnh trên chu trình.

### 2.2. Xây dựng bằng cách mở rộng

1. Chọn một đỉnh ban đầu.
2. Khi chưa lấy hết đỉnh, chọn một cạnh nối một đỉnh đã lấy với một đỉnh chưa lấy.
3. Thêm đỉnh mới và cạnh đó.

Nếu G liên thông, luôn có cạnh nối ra ngoài khi vẫn còn đỉnh chưa lấy. Mỗi cạnh thêm vào mang theo đúng một đỉnh mới, nên không tạo chu trình.

Sau n−1 lần thêm, ta có toàn bộ n đỉnh và n−1 cạnh, liên thông và không có chu trình.

### 2.3. Xây dựng bằng cách bỏ chu trình

Nếu G đang có chu trình, chọn một cạnh trên chu trình rồi xóa. Hai đầu cạnh vẫn nối được bằng phần còn lại của chu trình, nên tính liên thông được giữ.

Tiếp tục cho đến khi không còn chu trình. Vì số cạnh hữu hạn và giảm sau mỗi lần xóa, quá trình kết thúc ở một đồ thị liên thông không chu trình, tức một cây khung.

Hai cách nhìn nhấn mạnh cùng một nguyên tắc: giữ toàn bộ đỉnh, duy trì khả năng nối và không giữ những cạnh tạo vòng không cần thiết cho riêng mục tiêu liên thông.

## 3. Ví dụ xuyên suốt

Cho đồ thị G có:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\{AB,AC,BC,BD,CD,CE,DE\}.
\]

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    B --- D
    C --- D
    C --- E
    D --- E
```

G có 5 đỉnh và 7 cạnh.

### 3.1. Một cây khung dạng đường

Chọn:

\[
F_0=\{AB,BC,CD,DE\}.
\]

Ta được:

```mermaid
graph LR
    A --- B --- C --- D --- E
```

Đồ thị này giữ đủ 5 đỉnh, liên thông, có 4 cạnh và không có chu trình. Vì vậy nó là cây khung.

### 3.2. Một cây khung khác

Chọn:

\[
F_1=\{AB,AC,CD,CE\}.
\]

```mermaid
graph LR
    A --- B
    A --- C
    C --- D
    C --- E
```

Đây cũng là cây khung. Cây khung của một đồ thị không nhất thiết duy nhất.

### 3.3. Có n−1 cạnh nhưng không phải cây khung

Chọn bốn cạnh:

\[
\{AB,AC,BC,DE\}.
\]

Tất cả năm đỉnh đều xuất hiện, nhưng A, B, C tạo tam giác còn D, E thành một thành phần khác. Đồ thị có đúng n−1 cạnh nhưng không liên thông, nên không phải cây khung.

Việc chọn đúng số cạnh chưa thay thế được điều kiện cấu trúc.

## 4. Cây khung giữ điều gì và bỏ điều gì?

### 4.1. Những tính chất được giữ

Với một cây khung T của G:

- Tập đỉnh không thay đổi.
- Mọi cạnh của T là cạnh của G.
- Mọi cặp đỉnh vẫn nối được với nhau.
- Nếu G có trọng số, mỗi cạnh được giữ có thể kế thừa đúng trọng số ban đầu.

Mỗi đường đi trong T cũng là một đường đi trong G.

### 4.2. Những thông tin không được giữ đầy đủ

G có thể có nhiều đường đi giữa hai đỉnh, còn T chỉ có một đường đi đơn giữa chúng. Các cạnh không thuộc T bị loại, nên:

- Khoảng cách có thể tăng.
- Một kết nối trực tiếp có thể không còn trực tiếp.
- Các chu trình bị loại hết.
- Các tuyến thay thế khi một cạnh hỏng có thể biến mất.

Nếu đo khoảng cách bằng số cạnh, với mọi u, v:

\[
\boxed{d_G(u,v)\le d_T(u,v).}
\]

Đường ngắn nhất trong T là một ứng viên hợp lệ trong G. Đồ thị gốc còn có thể có các đường ngắn hơn nhờ những cạnh không được giữ.

### 4.3. Cạnh của cây là cầu trong cây, chưa chắc là cầu trong G

Mọi cạnh của T là cầu của T: xóa nó sẽ tách cây thành hai phần.

Nhưng cạnh đó có thể không phải cầu của G. Trong ví dụ, BC thuộc \(F_0\). Nếu bỏ BC khỏi cây đường A–B–C–D–E, cây bị tách. Nếu bỏ BC khỏi G, vẫn có đường B–A–C, nên G không mất liên thông.

Phải chỉ rõ đang xét tính chất trong cây khung hay trong đồ thị gốc.

## 5. Thêm một cạnh ngoài cây: chu trình cơ bản

Cho cây khung \(T=(V,F)\) và một cạnh:

\[
e=uv\in E\setminus F.
\]

Trong T có đúng một đường đi đơn \(P_T(u,v)\). Khi thêm e, ta tạo một chu trình:

\[
\boxed{C_e=P_T(u,v)\cup\{e\}.}
\]

Đây là chu trình cơ bản ứng với e và cây khung T.

Chỉ có một chu trình trong \(T+e\), vì mọi chu trình phải dùng cạnh mới e; bỏ e khỏi nó phải cho đường đi u–v trong T, vốn duy nhất.

### 5.1. Ví dụ

Với cây \(F_0=\{AB,BC,CD,DE\}\), các cạnh ngoài cây là:

\[
AC,BD,CE.
\]

Chúng tạo các chu trình cơ bản:

| Cạnh thêm | Đường trong cây giữa hai đầu | Chu trình tạo ra |
|---|---|---|
| AC | A–B–C | A–B–C–A |
| BD | B–C–D | B–C–D–B |
| CE | C–D–E | C–D–E–C |

Có:

\[
m-(n-1)=m-n+1
\]

cạnh ngoài một cây khung của đồ thị liên thông. Con số này đo số cạnh dư so với cây khung, không nhất thiết bằng số tất cả chu trình đơn của G.

### 5.2. Phép trao đổi cạnh

Thêm e vào T, rồi bỏ một cạnh f khác e trên chu trình vừa tạo:

\[
\boxed{T'=T+e-f.}
\]

Kết quả vẫn liên thông vì phần còn lại của chu trình nối hai đầu f. Đồng thời chu trình duy nhất đã bị phá. Do đó T' lại là một cây khung.

Phép đổi này giải thích vì sao có thể di chuyển giữa các cây khung bằng những thay đổi cục bộ mà vẫn giữ đủ đỉnh và đúng số cạnh.

## 6. Bỏ một cạnh trong cây: lát cắt cơ bản

Lấy một cạnh \(f\in F\). Bỏ f khỏi T tạo đúng hai thành phần, với các tập đỉnh:

\[
S\quad\text{và}\quad V\setminus S.
\]

Các cạnh của G có một đầu trong S và một đầu ngoài S tạo thành lát cắt:

\[
\delta_G(S)=\{uv\in E:u\in S,\ v\notin S\}.
\]

Cạnh f thuộc lát cắt đó.

Nếu có một cạnh khác e trong lát cắt, thêm e vào T−f sẽ nối hai thành phần thành một cây khung mới. Ngược lại, thêm một cạnh nằm hoàn toàn trong một phía không thể khôi phục liên thông giữa hai phía.

### Ví dụ

Bỏ BC khỏi \(F_0\), ta được:

\[
S=\{A,B\},\qquad V\setminus S=\{C,D,E\}.
\]

Các cạnh của G nối chéo hai phía là:

\[
BC,AC,BD.
\]

Có thể thay BC bằng AC hoặc BD để nhận cây khung mới. Cạnh CE không nối hai phía nên không thể thay BC để nối lại cây trong phép đổi này.

Cách nhìn thêm cạnh tạo chu trình và cách nhìn xóa cạnh tạo lát cắt là hai mặt của cùng một phép trao đổi.

## 7. Những cạnh bắt buộc và tính duy nhất

### 7.1. Cầu thuộc mọi cây khung

Nếu e là cầu của G, xóa e làm G tách thành hai phần không còn cạnh nào khác nối chúng. Mọi cây khung phải nối toàn bộ đỉnh, nên bắt buộc chứa e.

Ngược lại, nếu e không phải cầu thì G−e vẫn liên thông. Đồ thị G−e có một cây khung, và cây đó cũng là cây khung của G không chứa e.

Vậy:

\[
\boxed{e\text{ thuộc mọi cây khung của G}
\Longleftrightarrow e\text{ là cầu của G}.}
\]

### 7.2. Mỗi cạnh đều có thể thuộc một cây khung

Với đồ thị đơn liên thông, một cạnh bất kỳ e có thể được chọn làm phần ban đầu của một rừng. Tiếp tục thêm những cạnh nối hai thành phần khác nhau cho đến khi liên thông, ta được một cây khung chứa e.

Tổng quát hơn, mọi tập cạnh không tạo chu trình trong G đều có thể mở rộng thành một cây khung khi giữ toàn bộ đỉnh.

Điều kiện không chu trình là cần thiết: một cây khung không thể chứa sẵn một chu trình.

### 7.3. Khi nào cây khung là duy nhất?

Nếu G đã là cây, nó có n−1 cạnh. Mọi cây khung phải giữ n−1 cạnh trong số đó, nên chỉ có thể là chính G.

Nếu G liên thông nhưng có một cạnh ngoài một cây khung, thêm cạnh đó tạo chu trình và có thể đổi bỏ một cạnh cũ trên vòng, tạo cây khung khác.

Do đó:

\[
\boxed{G\text{ liên thông có cây khung duy nhất}
\Longleftrightarrow G\text{ là cây}.}
\]

Đây là tính duy nhất của **mọi cây khung**, khác với tính duy nhất của cây khung nhỏ nhất theo trọng số.

## 8. Cây khung do BFS và DFS tạo ra

### 8.1. Cạnh khám phá

Khi duyệt từ một gốc r, mỗi lần gặp một đỉnh v chưa được thăm từ đỉnh u, ta chọn uv làm cạnh cha–con của v.

Mỗi đỉnh khác r có đúng một cạnh cha. Cạnh được chọn luôn đi tới một đỉnh mới, nên không tạo chu trình. Nếu G liên thông, mọi đỉnh đều được thăm, và các cạnh khám phá tạo một cây khung.

Gốc và thứ tự duyệt các hàng xóm có thể làm cây khung thu được khác nhau.

### 8.2. Tính chất riêng của BFS

Trong đồ thị không trọng số, cây BFS giữ khoảng cách từ gốc:

\[
\boxed{d_T(r,v)=d_G(r,v).}
\]

Nó không nhất thiết giữ khoảng cách giữa mọi cặp đỉnh khác gốc.

Ví dụ, G là tam giác A, B, C và gốc A. Một cây BFS gồm AB, AC. Khi đó:

\[
d_G(B,C)=1,
\qquad d_T(B,C)=2.
\]

Khoảng cách từ A đến B và C vẫn được giữ đúng.

### 8.3. DFS không bảo đảm đường ngắn nhất từ gốc

Trên cùng tam giác, DFS có thể khám phá A đến B rồi B đến C, tạo cây gồm AB, BC. Khoảng cách từ A đến C trong cây là 2, dù trong G có cạnh trực tiếp AC.

DFS vẫn cho cây khung hợp lệ. Mục tiêu tạo cây khung không đồng nhất với mục tiêu giữ đường ít cạnh nhất từ gốc.

## 9. Đồ thị không liên thông và rừng khung

Nếu G có \(c>1\) thành phần, không thể có một cây khung nối toàn bộ V chỉ bằng các cạnh sẵn có. Không có cạnh nối giữa những thành phần của G để thực hiện điều đó.

Thay vào đó, chọn một cây khung trong mỗi thành phần. Hợp của chúng gọi là **rừng khung**, có:

\[
\boxed{n-c\text{ cạnh}.}
\]

Rừng khung giữ toàn bộ đỉnh và giữ đúng các nhóm đỉnh có thể nối với nhau trong G. Đỉnh cô lập được giữ như một cây một đỉnh, không có cạnh.

Số cạnh nằm ngoài một rừng khung là:

\[
\boxed{m-n+c.}
\]

Đồ thị rỗng có thể có rừng khung rỗng; các phát biểu về cây khung duy nhất trong bài dùng giả thiết có ít nhất một đỉnh và liên thông.

## 10. Java: dựng rừng khung bằng BFS

Đầu vào được giả định là danh sách kề hợp lệ của đồ thị đơn vô hướng, với các đỉnh đánh số từ 0 đến n−1.

Mảng kết quả dùng:

- `parent[v] = -1` nếu v là gốc của một cây trong rừng.
- `parent[v] = u` nếu cạnh uv được chọn làm cạnh cha của v.

```java
import java.util.Arrays;

public final class SpanningForest {
    public static int[] build(int[][] adjacency) {
        int n = adjacency.length;
        int[] parent = new int[n];
        Arrays.fill(parent, -2); // Chưa được khám phá.
        int[] queue = new int[n];

        for (int root = 0; root < n; root++) {
            if (parent[root] != -2) {
                continue;
            }

            int head = 0;
            int tail = 0;
            parent[root] = -1;
            queue[tail++] = root;

            while (head < tail) {
                int vertex = queue[head++];
                for (int next : adjacency[vertex]) {
                    if (parent[next] == -2) {
                        parent[next] = vertex;
                        queue[tail++] = next;
                    }
                }
            }
        }
        return parent;
    }
}
```

Đánh dấu `parent[next]` ngay khi thêm vào hàng đợi bảo đảm mỗi đỉnh chỉ nhận một cha. Các cạnh đến đỉnh đã được khám phá không được chọn làm cạnh cây.

Mỗi giá trị cha không âm biểu diễn một cạnh của rừng khung. Số giá trị bằng −1 là số thành phần liên thông c, nên có n−c cạnh cha.

Nếu G liên thông và không rỗng, chỉ có một giá trị −1 và kết quả biểu diễn một cây khung.

Thuật toán dùng \(O(n+m)\) thời gian và \(O(n)\) bộ nhớ phụ. Nó không tìm cây khung nhỏ nhất theo trọng số, vì quy tắc khám phá không tối ưu tổng trọng số cạnh.

## 11. Cây khung và cây khung nhỏ nhất

Nếu đồ thị có hàm trọng số:

\[
w:E\to\mathbb R,
\]

mỗi cây khung T có tổng trọng số:

\[
w(T)=\sum_{e\in E(T)}w(e).
\]

Một **cây khung nhỏ nhất**, thường viết MST, là cây khung có tổng trọng số nhỏ nhất trong mọi cây khung của G.

Tất cả cây khung đều có n−1 cạnh. Khác biệt cần tối ưu là **các cạnh nào được giữ**, không phải số cạnh.

### 11.1. Ví dụ có trọng số

Gán trọng số cho đồ thị mẫu:

| Cạnh | AB | AC | BC | BD | CD | CE | DE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Trọng số | 1 | 4 | 2 | 5 | 1 | 3 | 2 |

Với hai cây đã xét:

\[
w(T_0)=1+2+1+2=6,
\]

\[
w(T_1)=1+4+1+3=9.
\]

Cả hai đều là cây khung, nhưng T1 không nhỏ nhất vì đã có T0 nhẹ hơn.

T0 thực sự nhỏ nhất trong ví dụ này: một cây khung cần 4 cạnh, toàn đồ thị chỉ có hai cạnh trọng số 1, và mọi cạnh khác có trọng số ít nhất 2. Tổng của bất kỳ cây khung nào do đó không nhỏ hơn:

\[
1+1+2+2=6.
\]

T0 đạt cận dưới đó.

### 11.2. Trao đổi cạnh và tổng trọng số

Với phép đổi \(T'=T+e-f\):

\[
w(T')=w(T)+w(e)-w(f).
\]

Nếu cạnh mới nhẹ hơn cạnh bị bỏ, tổng trọng số giảm. Cấu trúc chu trình bảo đảm phép đổi giữ tính cây; so sánh trọng số cho biết phép đổi cải thiện mục tiêu hay không.

Một phép đổi hợp lệ không tự bảo đảm kết quả tối ưu. Chứng minh tối ưu phải dựa trên một lập luận bổ sung, như cận dưới hoặc các tính chất thích hợp của lát cắt và chu trình.

## 12. MST khác cây đường đi ngắn nhất

Cây khung nhỏ nhất tối ưu **tổng trọng số toàn bộ các cạnh được giữ**. Cây đường đi ngắn nhất từ gốc r tối ưu khoảng cách từ r đến từng đỉnh.

Hai mục tiêu không giống nhau.

Xét tam giác có:

\[
w(AB)=2,\qquad w(AC)=2,\qquad w(BC)=1.
\]

Cây gồm AB và BC có tổng trọng số 3, là nhỏ nhất. Nhưng nếu lấy A làm gốc:

\[
d_T(A,C)=2+1=3,
\]

trong khi G có cạnh trực tiếp AC trọng số 2.

Cây gồm AB, AC giữ các khoảng cách ngắn nhất từ A nhưng có tổng trọng số 4, lớn hơn MST.

Vì vậy cần xác định rõ đang tìm:

- Một cây khung bất kỳ.
- Một cây khung có tổng trọng số nhỏ nhất.
- Một cây giữ đường ngắn nhất từ một gốc.

Tên gọi gần nhau không có nghĩa các yêu cầu có thể thay thế cho nhau.

## 13. Ý nghĩa trong mô hình hóa và chứng minh

Cây khung cung cấp một cách chọn các quan hệ cha–con trên toàn bộ đỉnh của một mạng liên thông. Nhờ đường đi duy nhất, nhiều phép xử lý trên cây trở nên dễ mô tả hơn, chẳng hạn truyền thông tin từ gốc hoặc tổng hợp kết quả từ con về cha.

Tuy nhiên, kết quả tính trên cây khung có thể không phản ánh đầy đủ đồ thị gốc. Một khoảng cách, số đường đi hoặc khả năng tránh một cạnh trong G có thể thay đổi sau khi bỏ các cạnh ngoài cây.

Trong chứng minh, cây khung thường là cấu trúc tối thiểu để giữ liên thông. Các cạnh còn lại được xét như phần bổ sung tạo chu trình. Cách chia này làm rõ quan hệ:

\[
\text{số cạnh gốc}
=
\text{số cạnh cây khung}+
\text{số cạnh ngoài cây}.
\]

Với G liên thông:

\[
m=(n-1)+(m-n+1).
\]

Các định nghĩa chính của bài là vô hướng. Nếu cạnh có hướng, một cấu trúc bao trùm mà mọi đỉnh đi tới được từ một gốc còn cần các điều kiện về hướng và khả năng đi tới; liên thông sau khi bỏ hướng không tự bảo đảm điều đó.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Cây khung được phép bỏ đỉnh | Phải giữ toàn bộ V |
| Mọi tập n−1 cạnh đều tạo cây khung | Còn phải liên thông hoặc không chu trình theo điều kiện tương đương thích hợp |
| Cây khung luôn là cảm sinh | Cây khung thường bỏ cạnh giữa các đỉnh vẫn được giữ |
| Cạnh là cầu trong cây thì cũng là cầu trong G | G có thể còn đường thay thế ngoài cây |
| BFS tạo cây khung nên giữ mọi khoảng cách | BFS chỉ bảo đảm khoảng cách từ gốc trong đồ thị không trọng số |
| Cây khung bất kỳ là MST | MST còn tối ưu tổng trọng số |
| MST giữ đường ngắn nhất từ mọi gốc | Tổng trọng số cây và khoảng cách đường đi là hai mục tiêu khác nhau |
| Đồ thị không liên thông vẫn có một cây khung toàn bộ bằng cạnh cũ | Chỉ có rừng khung theo từng thành phần |
| Cạnh ngoài cây tương ứng với một chu trình nên đó là mọi chu trình của G | Các chu trình cơ bản không phải danh sách toàn bộ chu trình đơn |

## 15. Bài tập tự luyện có lời giải

### Bài 1. Số cạnh cần giữ

Một đồ thị liên thông có 12 đỉnh và 20 cạnh. Mỗi cây khung giữ bao nhiêu cạnh và bỏ bao nhiêu cạnh?

**Lời giải:** giữ \(12-1=11\) cạnh, bỏ \(20-11=9\) cạnh. Không phải mọi cách bỏ 9 cạnh đều đúng; phần giữ lại phải liên thông.

### Bài 2. Đồ thị không liên thông

G có 10 đỉnh, 3 thành phần liên thông. Một rừng khung có bao nhiêu cạnh? G có cây khung không?

**Lời giải:** rừng khung có \(10-3=7\) cạnh. G không có một cây khung bao trùm nối toàn bộ đỉnh vì các thành phần không có cạnh nối nhau.

### Bài 3. Cạnh bắt buộc

Thêm một đỉnh F vào đồ thị mẫu và chỉ nối F với E bằng cạnh EF. Mọi cây khung của đồ thị mới có phải chứa EF không?

**Lời giải:** có. EF là cầu, vì xóa nó làm F cô lập. Muốn giữ toàn bộ đỉnh và liên thông, cây khung bắt buộc chứa EF.

### Bài 4. Trao đổi cạnh

Với \(F_0=\{AB,BC,CD,DE\}\), thêm AC. Có thể bỏ BC để vẫn được cây khung không?

**Lời giải:** có. AC tạo chu trình A–B–C–A. BC nằm trên chu trình đó; bỏ nó phá chu trình nhưng giữ liên thông. Tập cạnh mới là \(\{AB,AC,CD,DE\}\).

### Bài 5. Cây khung duy nhất

Một đồ thị liên thông chứa một chu trình. Cây khung có thể là duy nhất không?

**Lời giải:** không. Chọn một cây khung, tồn tại ít nhất một cạnh gốc không nằm trong cây. Thêm cạnh đó rồi đổi bỏ một cạnh cũ trên chu trình tạo ra sẽ cho một cây khung khác.

### Bài 6. Khoảng cách trong cây khung

Trong G có cạnh trực tiếp uv nhưng cây khung không giữ cạnh đó. Có thể kết luận khoảng cách từ u đến v trong cây khung vẫn bằng 1 không?

**Lời giải:** không. Khoảng cách 1 cần đúng cạnh uv. Trong cây khung vẫn có một đường nối u và v, nhưng sẽ có ít nhất hai cạnh nếu uv không được giữ.

## 16. Các ý cần ghi nhớ

- Cây khung giữ toàn bộ đỉnh và một tập con cạnh tạo thành cây.
- Đồ thị có ít nhất một đỉnh có cây khung khi và chỉ khi liên thông.
- Mọi cây khung có n−1 cạnh; rừng khung của c thành phần có n−c cạnh.
- Thêm một cạnh ngoài cây tạo đúng một chu trình; xóa một cạnh trong cây tạo đúng hai phần. Hai thao tác cho cơ sở trao đổi cạnh.
- Cầu của G là những cạnh xuất hiện trong mọi cây khung; G có cây khung duy nhất khi và chỉ khi G đã là cây.
- BFS, DFS, MST và cây đường đi ngắn nhất có các bảo đảm khác nhau.
- Cây khung giữ liên thông nhưng không giữ toàn bộ thông tin về đường đi, khoảng cách và cạnh thay thế của đồ thị gốc.