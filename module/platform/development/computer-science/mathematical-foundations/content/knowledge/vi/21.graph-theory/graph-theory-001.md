# Đỉnh, cạnh và mô hình quan hệ bằng đồ thị

Trong khoa học máy tính, nhiều đối tượng có quan hệ với nhau: người dùng kết nối với người dùng khác, thành phố nối với thành phố bằng đường đi, tác vụ phụ thuộc vào tác vụ trước, hoặc trang web dẫn đến trang web khác. **Lý thuyết đồ thị** cung cấp một mô hình toán học đơn giản để biểu diễn những đối tượng và quan hệ đó. Hai thành phần cốt lõi của mô hình là **đỉnh** (vertex) và **cạnh** (edge).

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Biết cách chuyển một quan hệ thành đồ thị giúp mô tả cấu trúc dữ liệu, mạng, phụ thuộc và các bài toán tìm kiếm một cách rõ ràng.

## 1. Đồ thị là gì?

Một đồ thị được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập **đỉnh** (vertices), biểu diễn các đối tượng.
- \(E\) là tập **cạnh** (edges), biểu diễn quan hệ kết nối giữa các đỉnh.

Ví dụ, xét:

\[
V=\{A,B,C,D\},\qquad
E=\{\{A,B\},\{A,C\},\{B,C\}\}.
\]

Ba cạnh nối A với B, A với C và B với C. Đỉnh D không nối với đỉnh nào.

~~~text
      A
     / \
    B---C       D
~~~

Trong hình, mỗi chữ cái là một đỉnh và mỗi đoạn thẳng là một cạnh. Đồ thị không cần đặt các đỉnh theo tọa độ thực tế; vị trí vẽ chỉ giúp dễ quan sát. Điều quan trọng là những cặp đỉnh nào được nối với nhau.

Một cạnh biểu diễn một quan hệ đã được chọn trong mô hình. Ví dụ, nếu đỉnh là người dùng và cạnh biểu diễn quan hệ “đang theo dõi”, thì cạnh thể hiện quan hệ theo dõi chứ không nhất thiết là quan hệ bạn bè hai chiều.

## 2. Đỉnh và cạnh

### Đỉnh

Đỉnh là đơn vị đại diện cho một đối tượng trong bài toán. Tùy ngữ cảnh, một đỉnh có thể đại diện cho:

- Một người dùng trong mạng xã hội.
- Một thành phố hoặc giao lộ trong mạng đường.
- Một máy tính hoặc bộ định tuyến trong mạng máy tính.
- Một tác vụ, mô-đun hoặc gói phần mềm.
- Một trạng thái trong máy trạng thái hữu hạn.

Tên đỉnh thường là ký hiệu, số nguyên hoặc mã định danh. Ta có thể gắn thêm dữ liệu như tên, loại, tọa độ hoặc trạng thái cho mỗi đỉnh.

### Cạnh

Cạnh biểu diễn mối liên hệ giữa hai đỉnh. Trong đồ thị đơn vô hướng, cạnh nối \(u\) và \(v\) được viết:

\[
\{u,v\}.
\]

Vì cặp này không có thứ tự:

\[
\{u,v\}=\{v,u\}.
\]

Do đó, cạnh \(\{A,B\}\) cũng chính là cạnh nối B với A.

Trong đồ thị có hướng, cạnh được gọi là cung và được viết bằng cặp có thứ tự:

\[
(u,v)\quad\text{hoặc}\quad u\to v.
\]

Khi đó \(u\to v\) biểu diễn quan hệ từ \(u\) đến \(v\), và nói chung:

\[
(u,v)\neq(v,u).
\]

Nếu có cung \(A\to B\), không thể tự suy ra rằng có cung \(B\to A\).

## 3. Đồ thị vô hướng và đồ thị có hướng

### Đồ thị vô hướng

Trong **đồ thị vô hướng** (undirected graph), cạnh không có chiều. Nếu \(u\) nối với \(v\), thì \(v\) cũng nối với \(u\).

Ví dụ, quan hệ “hai máy tính được nối trực tiếp bằng một liên kết hai chiều” có thể mô hình hóa bằng cạnh vô hướng:

~~~text
Router A ----- Router B
    |              |
    |              |
Router C ----- Router D
~~~

Đồ thị vô hướng phù hợp với quan hệ đối xứng như:

- Hai người là bạn của nhau theo định nghĩa quan hệ hai chiều.
- Hai giao lộ có đường nối cho phép đi theo cả hai hướng.
- Hai đỉnh được nối bởi một dây dẫn không định hướng.

### Đồ thị có hướng

Trong **đồ thị có hướng** (directed graph hoặc digraph), mỗi cạnh có chiều xác định.

Ví dụ, quan hệ “trang A chứa liên kết dẫn đến trang B” có thể được biểu diễn:

~~~text
Page A -----> Page B
   |             |
   v             v
Page C <----- Page D
~~~

Đồ thị có hướng phù hợp với các quan hệ không đối xứng:

- Người dùng A theo dõi người dùng B.
- Tác vụ B phụ thuộc vào tác vụ A.
- Một trang web liên kết đến một trang khác.
- Một trạng thái chuyển sang trạng thái tiếp theo.

Khi mô hình hóa phụ thuộc, cần chọn chiều nhất quán. Chẳng hạn, nếu cạnh \(A\to B\) có nghĩa “B cần A hoàn thành trước”, hãy dùng cùng quy ước đó cho tất cả các cạnh.

### So sánh

| Đặc điểm | Đồ thị vô hướng | Đồ thị có hướng |
|---|---|---|
| Cạnh | Cặp không thứ tự \(\{u,v\}\) | Cặp có thứ tự \((u,v)\) |
| Ý nghĩa | Quan hệ hai chiều | Quan hệ có chiều |
| Đổi hai đầu cạnh | Không tạo cạnh mới | Có thể tạo cung khác |
| Ví dụ | Đường hai chiều, quan hệ bạn bè | Theo dõi, liên kết web, phụ thuộc |

## 4. Đồ thị đơn, khuyên và cạnh song song

Một **đồ thị đơn** (simple graph) là đồ thị vô hướng không có khuyên và không có cạnh song song:

- Không có cạnh nối một đỉnh với chính nó.
- Giữa hai đỉnh phân biệt chỉ có tối đa một cạnh.

Trong một số mô hình, ta cần cho phép các cấu trúc khác:

- **Khuyên** (loop): cạnh nối một đỉnh với chính nó, chẳng hạn một trạng thái có thể chuyển về chính nó.
- **Cạnh song song** (parallel edges): nhiều cạnh khác nhau cùng nối một cặp đỉnh, chẳng hạn hai thành phố có nhiều tuyến đường độc lập.
- **Đa đồ thị** (multigraph): mô hình cho phép cạnh song song; tùy quy ước, khuyên cũng có thể được cho phép.

Nếu nhiều kết nối giữa cùng hai đỉnh có thuộc tính khác nhau, gộp chúng thành một cạnh duy nhất có thể làm mất thông tin. Khi đó nên dùng đa đồ thị hoặc lưu từng cạnh như một đối tượng riêng.

Không phải bài toán nào cũng cần khuyên hay cạnh song song. Hãy chọn loại đồ thị phù hợp với ý nghĩa của dữ liệu.

## 5. Đồ thị có trọng số

Trong **đồ thị có trọng số** (weighted graph), mỗi cạnh được gắn một giá trị gọi là trọng số:

\[
w:E\to\mathbb{R}.
\]

Trọng số có thể biểu diễn khoảng cách, thời gian, chi phí, dung lượng hoặc độ tin cậy. Ví dụ:

~~~text
       5
   A ------- B
    \       /
   2 \     / 3
      \   /
        C
~~~

Ở đây cạnh A–B có trọng số 5, A–C có trọng số 2 và C–B có trọng số 3. Nếu trọng số là khoảng cách, tuyến A–C–B có tổng độ dài \(2+3=5\).

Trọng số không tự xác định cạnh có hướng hay vô hướng. Ta có thể có đồ thị vô hướng có trọng số hoặc đồ thị có hướng có trọng số.

Khi xây dựng mô hình, cần xác định đơn vị và cách hiểu của trọng số. Ví dụ, trọng số thời gian tính bằng phút không thể cộng trực tiếp với trọng số chi phí tính bằng tiền nếu chưa có quy tắc quy đổi.

## 6. Bậc của đỉnh

Trong đồ thị vô hướng, **bậc** của đỉnh \(v\), ký hiệu \(\deg(v)\), là số cạnh liên thuộc với đỉnh đó. Nói đơn giản, bậc cho biết có bao nhiêu kết nối chạm vào đỉnh.

Với đồ thị:

\[
V=\{A,B,C,D\},\quad
E=\{\{A,B\},\{A,C\},\{B,C\}\},
\]

ta có:

\[
\deg(A)=2,\quad
\deg(B)=2,\quad
\deg(C)=2,\quad
\deg(D)=0.
\]

Đỉnh có bậc \(0\) được gọi là **đỉnh cô lập** (isolated vertex). Đỉnh có bậc \(1\) đôi khi được gọi là đỉnh lá (leaf).

### Định lý bắt tay

Với đồ thị vô hướng hữu hạn:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Mỗi cạnh có hai đầu mút và đóng góp \(1\) vào bậc của mỗi đầu mút, nên khi cộng bậc của tất cả đỉnh, mỗi cạnh được đếm hai lần.

Trong ví dụ trên:

\[
2+2+2+0=6=2\cdot3.
\]

Hệ quả: tổng bậc của mọi đỉnh trong đồ thị vô hướng luôn là số chẵn. Do đó số đỉnh có bậc lẻ luôn là số chẵn.

Nếu đồ thị có khuyên, cần dùng quy ước bậc chuẩn: một khuyên đóng góp \(2\) vào bậc của đỉnh mà nó nối. Khi đó định lý bắt tay vẫn đúng.

### Bậc trong đồ thị có hướng

Với đồ thị có hướng, ta phân biệt:

- **Bậc vào** \(\deg^-(v)\): số cung đi vào \(v\).
- **Bậc ra** \(\deg^+(v)\): số cung đi ra từ \(v\).

Ví dụ:

~~~text
A -----> B -----> C
 \                 ^
  \--------------/
~~~

Các cung là \(A\to B\), \(B\to C\), \(A\to C\). Khi đó:

| Đỉnh | Bậc vào | Bậc ra |
|---|---:|---:|
| A | 0 | 2 |
| B | 1 | 1 |
| C | 2 | 0 |

Trong mọi đồ thị có hướng hữu hạn:

\[
\sum_{v\in V}\deg^-(v)
=
\sum_{v\in V}\deg^+(v)
=|E|.
\]

Mỗi cung có đúng một đỉnh đầu và một đỉnh cuối, nên được đếm một lần trong tổng bậc ra và một lần trong tổng bậc vào.

## 7. Đường đi, chu trình và tính liên thông

### Đường đi

Một **đường đi đơn** (simple path) là một dãy đỉnh không lặp, trong đó mỗi cặp đỉnh liên tiếp được nối bởi một cạnh; với đồ thị có hướng, các cung phải đi đúng chiều. Ví dụ:

\[
A\to B\to C
\]

là một đường đi có hướng nếu tồn tại hai cung \(A\to B\) và \(B\to C\).

Độ dài của đường đi là số cạnh hoặc cung được đi qua. Trong đồ thị có trọng số, tổng trọng số của đường đi là tổng trọng số các cạnh hoặc cung trên đường đó.

### Chu trình

Một **chu trình đơn** (simple cycle) là một hành trình khép kín, bắt đầu và kết thúc tại cùng một đỉnh, không lặp các đỉnh trung gian. Ví dụ:

\[
A\to B\to C\to A.
\]

Chu trình có thể biểu diễn vòng phụ thuộc, vòng kết nối hoặc một lộ trình quay lại điểm xuất phát.

### Liên thông trong đồ thị vô hướng

Một đồ thị vô hướng được gọi là **liên thông** (connected) nếu với mọi cặp đỉnh phân biệt, tồn tại một đường đi nối chúng. Nếu không liên thông, đồ thị được chia thành các **thành phần liên thông** (connected components).

Trong ví dụ A, B, C tạo thành một thành phần liên thông, còn D là thành phần riêng vì D cô lập.

### Liên thông trong đồ thị có hướng

Với đồ thị có hướng, cần phân biệt:

- **Liên thông mạnh:** từ mọi đỉnh đều có đường đi có hướng đến mọi đỉnh khác.
- **Liên thông yếu:** nếu bỏ hướng của các cung, đồ thị vô hướng thu được là liên thông.

Hai khái niệm này khác nhau. Có thể một đồ thị liên thông yếu nhưng không liên thông mạnh vì một số cặp đỉnh không thể đi đến nhau theo chiều cung.

## 8. Quan hệ và đồ thị

Một quan hệ hai ngôi \(R\) từ tập \(A\) đến tập \(B\) là tập con của tích Descartes:

\[
R\subseteq A\times B.
\]

Nếu \(A=B=V\), ta có quan hệ trên tập \(V\). Mỗi cặp \((u,v)\in R\) có thể được biểu diễn bằng một cung \(u\to v\) trong đồ thị có hướng.

Do đó, một quan hệ trên cùng một tập có thể được xem như một đồ thị có hướng:

\[
G_R=(V,E),\qquad
E=\{(u,v)\mid uRv\}.
\]

### Quan hệ đối xứng và đồ thị vô hướng

Quan hệ \(R\) là đối xứng nếu:

\[
uRv\implies vRu.
\]

Khi quan hệ đối xứng và không xét các cặp \((u,u)\), ta có thể biểu diễn bằng đồ thị vô hướng: hai cung \(u\to v\) và \(v\to u\) được gộp thành một cạnh \(\{u,v\}\).

Ví dụ, nếu quan hệ “cùng tham gia một nhóm” được định nghĩa hai chiều, một cạnh vô hướng có thể biểu diễn hai người cùng thuộc nhóm đó.

### Quan hệ phản xạ và khuyên

Quan hệ \(R\) là phản xạ nếu:

\[
\forall u\in V,\quad uRu.
\]

Trong đồ thị có hướng biểu diễn đầy đủ quan hệ, tính phản xạ tương ứng với việc mỗi đỉnh có một khuyên \(u\to u\).

Nếu bỏ các khuyên để vẽ cho gọn, cần ghi rõ rằng hình chỉ thể hiện các quan hệ giữa hai đỉnh khác nhau; các cặp phản xạ vẫn thuộc quan hệ toán học.

### Quan hệ bắc cầu

Quan hệ \(R\) là bắc cầu nếu:

\[
uRv\land vRw\implies uRw.
\]

Trong đồ thị có hướng, nếu có cung \(u\to v\) và \(v\to w\), tính bắc cầu yêu cầu cung \(u\to w\) cũng tồn tại. Ví dụ, quan hệ “là tổ tiên của” có tính bắc cầu: nếu A là tổ tiên của B và B là tổ tiên của C thì A là tổ tiên của C.

Đồ thị giúp nhìn thấy cấu trúc quan hệ, còn các tính chất phản xạ, đối xứng và bắc cầu là những điều kiện logic cần kiểm tra trên các cặp đỉnh.

## 9. Ví dụ chuyển bài toán thực tế thành đồ thị

### Mạng bạn bè

Giả sử mỗi người là một đỉnh. Nối hai đỉnh bằng cạnh vô hướng nếu hai người được xác định là bạn của nhau theo quan hệ hai chiều.

- Đỉnh: người dùng.
- Cạnh: quan hệ bạn bè.
- Bậc: số người bạn trực tiếp của một người.
- Đường đi: chuỗi kết nối qua những người trung gian.
- Thành phần liên thông: một nhóm người có thể kết nối với nhau qua các quan hệ bạn bè.

Nếu dữ liệu là “A theo dõi B”, phải dùng cung có hướng vì A theo dõi B không đồng nghĩa B theo dõi A.

### Mạng đường giao thông

- Đỉnh: giao lộ hoặc địa điểm.
- Cạnh: đoạn đường nối hai địa điểm.
- Hướng: vô hướng nếu đi được cả hai chiều; có hướng nếu đường một chiều.
- Trọng số: khoảng cách, thời gian di chuyển hoặc chi phí.

Một lộ trình là một đường đi. Tìm lộ trình ngắn nhất theo khoảng cách hoặc nhanh nhất theo thời gian là các bài toán trên đồ thị có trọng số.

### Phụ thuộc giữa các tác vụ

Giả sử tác vụ B chỉ được thực hiện sau khi A hoàn thành. Ta biểu diễn bằng cung:

\[
A\to B.
\]

Đỉnh biểu diễn tác vụ; cung biểu diễn ràng buộc trước-sau. Nếu đồ thị phụ thuộc có chu trình, không tồn tại thứ tự tuyến tính thỏa tất cả ràng buộc trước-sau. Đồ thị có hướng không chu trình (DAG) là mô hình thường dùng cho các phụ thuộc có thể lập lịch.

### Liên kết giữa các trang web

Mỗi trang là một đỉnh; cung \(A\to B\) cho biết trang A có liên kết đến trang B. Bậc ra là số liên kết đi ra, bậc vào là số liên kết trỏ đến trang. Đây là ví dụ tự nhiên của đồ thị có hướng.

## 10. Biểu diễn đồ thị trong máy tính

Có nhiều cách lưu đồ thị. Hai cấu trúc phổ biến là **danh sách kề** và **ma trận kề**.

### Danh sách kề

Với mỗi đỉnh, lưu danh sách các đỉnh kề với nó. Ví dụ đồ thị vô hướng:

\[
V=\{A,B,C,D\},\quad
E=\{\{A,B\},\{A,C\},\{B,C\}\}
\]

có thể biểu diễn:

~~~text
A: B, C
B: A, C
C: A, B
D: (rỗng)
~~~

Trong đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) xuất hiện trong danh sách của cả \(u\) và \(v\). Trong đồ thị có hướng, danh sách kề thường lưu các đỉnh đích của cung đi ra.

Danh sách kề thường phù hợp với đồ thị thưa, tức số cạnh nhỏ so với số cạnh tối đa có thể có.

### Ma trận kề

Với \(n=|V|\) đỉnh được đánh số từ \(0\) đến \(n-1\), ma trận kề \(A\) là ma trận \(n\times n\):

\[
A[i][j]=
\begin{cases}
1 & \text{nếu có cạnh hoặc cung }i\to j,\\
0 & \text{nếu không có.}
\end{cases}
\]

Với đồ thị vô hướng đơn, ma trận kề đối xứng:

\[
A[i][j]=A[j][i].
\]

Ví dụ, theo thứ tự đỉnh A, B, C, D:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&0\\
0&0&0&0
\end{bmatrix}.
\]

Với đồ thị có hướng, ma trận không nhất thiết đối xứng. Với đồ thị có trọng số, có thể lưu trọng số thay cho \(1\), và dùng một giá trị riêng để biểu diễn không có cạnh.

### So sánh hai cách biểu diễn

| Tiêu chí | Danh sách kề | Ma trận kề |
|---|---|---|
| Bộ nhớ | \(O(|V|+|E|)\) | \(O(|V|^2)\) |
| Duyệt các đỉnh kề | Hiệu quả khi ít cạnh | Phải quét cả hàng |
| Kiểm tra một cạnh cụ thể | Phụ thuộc cấu trúc danh sách | \(O(1)\) |
| Phù hợp | Đồ thị thưa | Đồ thị dày hoặc cần truy vấn cạnh thường xuyên |

Việc chọn cấu trúc lưu trữ phụ thuộc vào số đỉnh, số cạnh và thao tác mà chương trình cần thực hiện.

### Ví dụ Java với danh sách kề

Đoạn mã sau tạo một đồ thị vô hướng đơn bằng Map và Set:

~~~java
import java.util.*;

class UndirectedGraph {
    private final Map<String, Set<String>> graph = new HashMap<>();

    void addVertex(String vertex) {
        graph.putIfAbsent(vertex, new HashSet<>());
    }

    void addUndirectedEdge(String u, String v) {
        if (u.equals(v)) {
            throw new IllegalArgumentException("Simple graph has no self-loop");
        }
        addVertex(u);
        addVertex(v);
        graph.get(u).add(v);
        graph.get(v).add(u);
    }
}
~~~

Thêm cả hai chiều vào danh sách kề để thể hiện cạnh vô hướng. Dùng Set tránh lưu trùng một cạnh giữa cùng hai đỉnh trong mô hình đồ thị đơn. Nếu bài toán cho phép cạnh song song, cần dùng cấu trúc lưu nhiều cạnh thay vì Set.

## 11. Quy trình mô hình hóa một quan hệ bằng đồ thị

Khi chuyển một bài toán thực tế thành đồ thị, hãy làm theo trình tự:

1. **Xác định đối tượng:** mỗi loại đối tượng nào sẽ trở thành một đỉnh?
2. **Định nghĩa quan hệ:** khi nào hai đối tượng được xem là có kết nối?
3. **Chọn hướng:** quan hệ có đối xứng không? Nếu không, chiều cung biểu diễn ý nghĩa nào?
4. **Xác định khả năng lặp và khuyên:** hai đỉnh có thể có nhiều kết nối riêng biệt không? Một đối tượng có thể liên hệ với chính nó không?
5. **Xác định trọng số:** cạnh có mang khoảng cách, thời gian, chi phí hoặc thuộc tính định lượng nào không?
6. **Chọn cách biểu diễn:** danh sách kề, ma trận kề hoặc cấu trúc cạnh riêng.
7. **Kiểm tra bằng ví dụ nhỏ:** liệt kê các đỉnh và quan hệ thực tế, rồi đối chiếu từng cạnh với định nghĩa.

Một mô hình tốt phải giữ được ý nghĩa của quan hệ. Nếu cạnh biểu diễn “có thể đi trực tiếp từ A đến B”, không được diễn giải nó thành “A và B có thể liên lạc hai chiều” khi đồ thị có hướng.

## 12. Những lỗi thường gặp

- **Nhầm đỉnh với cạnh:** đỉnh là đối tượng; cạnh là quan hệ giữa các đối tượng.
- **Mặc định mọi cạnh đều vô hướng:** các quan hệ theo dõi, phụ thuộc và liên kết trang thường có hướng.
- **Đảo chiều cung:** \(u\to v\) và \(v\to u\) có thể mang ý nghĩa khác nhau.
- **Bỏ mất cạnh song song:** nhiều tuyến đường hoặc liên kết độc lập có thể cần được lưu riêng.
- **Không xác định ý nghĩa trọng số:** cần nêu rõ đơn vị và đại lượng mà trọng số đo.
- **Nhầm đường đi với cạnh trực tiếp:** hai đỉnh có thể nối qua nhiều cạnh dù không có cạnh nối trực tiếp.
- **Nhầm liên thông yếu với liên thông mạnh:** trong đồ thị có hướng, phải xét chiều đi của các cung.
- **Dùng ma trận cho đồ thị lớn và thưa mà không cân nhắc bộ nhớ:** ma trận luôn cần \(O(|V|^2)\) ô.
- **Coi hình vẽ là định nghĩa:** vị trí các đỉnh trên trang không làm thay đổi đồ thị; chỉ tập đỉnh và tập cạnh quyết định cấu trúc.

## 13. Bài tập tự kiểm tra

**Bài 1.** Cho \(V=\{A,B,C,D\}\) và \(E=\{\{A,B\},\{A,C\},\{B,C\}\}\). Có bao nhiêu đỉnh, bao nhiêu cạnh? Đỉnh nào cô lập?

**Bài 2.** Tính bậc của từng đỉnh trong đồ thị ở Bài 1 và kiểm tra định lý bắt tay.

**Bài 3.** Quan hệ “A gửi thư điện tử cho B” nên được mô hình hóa bằng đồ thị có hướng hay vô hướng? Giải thích.

**Bài 4.** Một đồ thị có hướng có các cung \(A\to B\), \(A\to C\), \(C\to B\). Tính bậc vào và bậc ra của A, B, C.

**Bài 5.** Viết danh sách kề và ma trận kề của đồ thị vô hướng có \(V=\{A,B,C\}\), \(E=\{\{A,B\},\{B,C\}\}\).

**Bài 6.** Một hệ thống có 6 tác vụ; B phụ thuộc A, C phụ thuộc A, D phụ thuộc B và C. Hãy mô tả các cung theo quy ước “tác vụ trước \(\to\) tác vụ sau”.

**Bài 7.** Phân biệt liên thông mạnh và liên thông yếu trong đồ thị có hướng.

### Đáp án gợi ý

1. Có 4 đỉnh và 3 cạnh. D là đỉnh cô lập.
2. \(\deg(A)=2,\deg(B)=2,\deg(C)=2,\deg(D)=0\). Tổng bậc \(=6=2|E|=2\cdot3\).
3. Dùng đồ thị có hướng, vì A gửi cho B không suy ra B gửi cho A.
4. A: bậc vào 0, bậc ra 2; B: bậc vào 2, bậc ra 0; C: bậc vào 1, bậc ra 1.
5. Danh sách kề: A: B; B: A, C; C: B. Ma trận theo thứ tự A, B, C là \(\begin{bmatrix}0&1&0\\1&0&1\\0&1&0\end{bmatrix}\).
6. Các cung: \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). Hai tác vụ còn lại chưa có quan hệ phụ thuộc được nêu.
7. Liên thông mạnh yêu cầu có đường đi có hướng giữa mọi cặp đỉnh theo cả hai chiều; liên thông yếu chỉ yêu cầu đồ thị thu được sau khi bỏ hướng là liên thông.

## Kết luận

Đồ thị \(G=(V,E)\) biểu diễn đối tượng bằng đỉnh và quan hệ kết nối bằng cạnh. Đồ thị vô hướng phù hợp với quan hệ hai chiều; đồ thị có hướng giữ lại chiều của quan hệ; đồ thị có trọng số bổ sung thông tin định lượng cho cạnh. Bậc đỉnh, đường đi và tính liên thông mô tả cấu trúc kết nối. Quan hệ hai ngôi trên một tập có thể được biểu diễn bằng đồ thị có hướng, từ đó các tính chất như phản xạ, đối xứng và bắc cầu có thể được nghiên cứu qua cấu trúc cạnh. Khi mô hình hóa, cần xác định chính xác ý nghĩa của đỉnh, cạnh, chiều, trọng số và các ràng buộc để đồ thị phản ánh đúng bài toán.
