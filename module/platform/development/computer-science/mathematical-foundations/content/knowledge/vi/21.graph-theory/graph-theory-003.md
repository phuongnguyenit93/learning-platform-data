# Đồ thị đơn, đa đồ thị và khuyên

Khi mô hình hóa một hệ thống bằng đồ thị, cần quyết định giữa hai đỉnh có thể có nhiều cạnh hay không, và một cạnh có được nối một đỉnh với chính nó hay không. Hai quyết định này ảnh hưởng đến cách định nghĩa cạnh, tính bậc, lưu dữ liệu và áp dụng thuật toán.

Trong bài này, đồ thị được hiểu là **hữu hạn và vô hướng**, trừ phần mở rộng có ghi rõ. Các ví dụ giúp phân biệt cấu trúc toán học với cách biểu diễn: cùng hai đầu mút chưa chắc có nghĩa là cùng một cạnh.

## 1. Đỉnh, cạnh và hai đầu mút

Một đồ thị gồm tập đỉnh \(V\), tập cạnh \(E\) và thông tin hai đầu mút của từng cạnh.

Trong mô hình tổng quát, nên xem mỗi cạnh có một danh tính riêng. Một cạnh \(e\) có hai đầu mút không xét thứ tự, ký hiệu bằng \(u,v\); hai đầu có thể trùng nhau nếu mô hình cho phép khuyên.

- Nếu \(u\ne v\), cạnh nối hai đỉnh khác nhau.
- Nếu hai đầu đều là \(v\), cạnh là một khuyên tại \(v\).
- Hai cạnh khác danh tính nhưng có cùng hai đầu mút là cạnh song song.

Vì đồ thị vô hướng, cạnh nối \(u\) với \(v\) cũng là cạnh nối \(v\) với \(u\). Đổi thứ tự ghi hai đầu mút không tạo một cạnh mới.

Ví dụ, hai con đường riêng biệt cùng nối hai giao lộ có thể là hai cạnh khác nhau. Chỉ biết cặp giao lộ chưa đủ để phân biệt danh tính hai con đường.

## 2. Đồ thị đơn

Một **đồ thị đơn vô hướng** thỏa mãn:

- Không có khuyên.
- Giữa hai đỉnh khác nhau có nhiều nhất một cạnh.

Vì mỗi cạnh được xác định duy nhất bởi một cặp hai đỉnh phân biệt, có thể viết

\[
G=(V,E),\qquad
E\subseteq\{\{u,v\}:u,v\in V,\ u\ne v\}.
\]

Ở đây \(\{u,v\}\) là tập không thứ tự có hai phần tử.

Ví dụ:

\[
V=\{A,B,C,D\},\qquad
E=\{\{A,B\},\{B,C\},\{C,A\}\}.
\]

Ba đỉnh A, B, C tạo thành tam giác; D là đỉnh cô lập. Đồ thị đơn vẫn được phép có đỉnh cô lập, không liên thông hoặc có chu trình. Từ “đơn” chỉ nói về khuyên và cạnh song song.

### Số cạnh tối đa

Với \(n\) đỉnh, mỗi cạnh chọn một cặp đỉnh khác nhau, nên

\[
\boxed{\lvert E\rvert\le\binom n2=\frac{n(n-1)}2}.
\]

Đẳng thức xảy ra khi mọi cặp đỉnh khác nhau đều được nối, tạo đồ thị đầy đủ \(K_n\). Với một đỉnh, đồ thị đơn không có cạnh.

## 3. Đa đồ thị và cạnh song song

Đa đồ thị cho phép nhiều cạnh có cùng hai đầu mút. Các cạnh đó gọi là **cạnh song song** hoặc **cạnh bội**.

Ví dụ:

| Mã cạnh | Hai đầu mút |
|---|---|
| \(e_1\) | A, B |
| \(e_2\) | A, B |
| \(e_3\) | B, C |

Ta có \(e_1\ne e_2\), dù chúng cùng nối A với B. Bội số của cặp A, B là 2.

### Vì sao chỉ lưu một tập các cặp đỉnh là chưa đủ?

Trong một tập hợp, cùng phần tử không xuất hiện nhiều lần. Nếu viết

\[
\{\{A,B\},\{A,B\}\},
\]

kết quả vẫn chỉ là tập có một phần tử \(\{A,B\}\). Cách viết này không lưu được hai cạnh riêng biệt.

Có thể biểu diễn đa đồ thị bằng:

- Tập mã cạnh và hai đầu mút cho từng mã.
- Đa tập các cặp đầu mút, có giữ bội số.
- Hàm bội số, cho biết có bao nhiêu cạnh giữa từng cặp đỉnh.

Nếu cần trọng số, trạng thái hoạt động hoặc danh tính của từng liên kết, cách lưu mã cạnh riêng thường phù hợp hơn việc chỉ lưu số lượng.

### Quy ước thuật ngữ

Một số tài liệu cho phép khuyên ngay trong định nghĩa đa đồ thị; tài liệu khác tách trường hợp có khuyên thành giả đồ thị. Vì vậy, tên loại đồ thị có thể chưa đủ để xác định toàn bộ quy tắc.

Trong bài này, cụm **đa đồ thị không khuyên** nghĩa là cho phép cạnh song song nhưng cấm khuyên. Khi có khuyên, ta sẽ nói rõ; mô hình cho phép cả khuyên và cạnh song song cũng thường được gọi là **giả đồ thị**.

| Loại hoặc điều kiện | Cạnh song song | Khuyên |
|---|---|---|
| Đồ thị đơn | Không | Không |
| Đa đồ thị không khuyên | Có thể có | Không |
| Mô hình cho phép cả khuyên và cạnh song song | Có thể có | Có thể có |

“Cho phép” không có nghĩa một đồ thị cụ thể bắt buộc phải chứa cạnh loại đó. Một đồ thị không có cạnh song song vẫn có thể là một trường hợp của mô hình đa đồ thị.

## 4. Khuyên là cạnh có hai đầu trùng nhau

Một **khuyên** (*loop*, *self-loop*) tại đỉnh \(v\) có cả hai đầu mút đều là \(v\).

Khuyên có thể biểu diễn:

- Một trạng thái được phép chuyển trở lại chính nó.
- Một tuyến đi bắt đầu và kết thúc tại cùng một nút.
- Một quan hệ mà một đối tượng có với chính nó.

Khuyên vẫn là một cạnh, không phải một đỉnh mới. Nếu có hai khuyên riêng tại cùng đỉnh, chúng là hai cạnh khác nhau có cùng cặp đầu mút trùng nhau.

Trong mô hình đồ thị đơn, cả khuyên lẫn cạnh song song đều bị loại. Khi chuyển dữ liệu về đồ thị đơn, phải chủ động quyết định việc bỏ hoặc gộp chúng có giữ đúng ý nghĩa bài toán hay không.

## 5. Một ví dụ xuyên suốt

Xét

\[
V=\{A,B,C,D\}
\]

và năm cạnh:

| Mã cạnh | Hai đầu mút | Đặc điểm |
|---|---|---|
| \(e_1\) | A, B | Song song với \(e_2\) |
| \(e_2\) | A, B | Song song với \(e_1\) |
| \(e_3\) | B, C | Cạnh giữa hai đỉnh khác nhau |
| \(e_4\) | C, C | Khuyên tại C |
| \(e_5\) | C, A | Cạnh giữa hai đỉnh khác nhau |

```mermaid
graph LR
    A((A)) ---|e1| B((B))
    A ---|e2| B
    B ---|e3| C((C))
    C ---|e4| C
    C ---|e5| A
    D((D))
```

Đồ thị này có cạnh song song, có khuyên và có đỉnh cô lập D. Nó không phải đồ thị đơn. Hai cạnh \(e_1,e_2\) phải được giữ riêng trong tập cạnh dù hình vẽ có thể đặt chúng rất gần nhau.

## 6. Bậc đỉnh: một khuyên đóng góp hai

Trong đồ thị vô hướng, bậc \(\deg(v)\) là số đầu cạnh liên thuộc với \(v\), tính cả bội số.

- Một cạnh nối hai đỉnh khác nhau đóng góp 1 vào bậc mỗi đầu.
- Mỗi cạnh song song được tính riêng.
- Một khuyên có hai đầu cùng ở \(v\), nên đóng góp 2 vào \(\deg(v)\).

Trong ví dụ:

| Đỉnh | Đóng góp từ các cạnh | Bậc |
|---|---|---:|
| A | \(e_1,e_2,e_5\) | 3 |
| B | \(e_1,e_2,e_3\) | 3 |
| C | \(e_3,e_5\) và hai đầu của \(e_4\) | 4 |
| D | Không có cạnh | 0 |

Bậc không nhất thiết bằng số đỉnh láng giềng phân biệt. Chẳng hạn, A nối đến hai đỉnh khác nhau B, C nhưng có bậc 3 vì có hai cạnh nối đến B.

Một khuyên được đếm là **một cạnh trong \(E\)** nhưng đóng góp **hai vào tổng bậc**. Đây là hai phép đếm khác nhau.

### Bổ đề bắt tay vẫn đúng

Với đồ thị vô hướng hữu hạn, kể cả có khuyên và cạnh song song:

\[
\boxed{\sum_{v\in V}\deg(v)=2\lvert E\rvert}.
\]

Chứng minh bằng cách đếm đầu cạnh: mỗi cạnh có đúng hai đầu, dù chúng nằm ở hai đỉnh khác nhau hay cùng một đỉnh. Cộng bậc trên mọi đỉnh vì thế đếm mỗi cạnh hai lần.

Ví dụ cho \(3+3+4+0=10=2\cdot5\).

Hệ quả, số đỉnh có bậc lẻ luôn chẵn. Khuyên tăng bậc thêm 2 nên không tự thay đổi tính chẵn lẻ của bậc một đỉnh.

## 7. Ma trận kề: phải nêu quy ước đường chéo

Với đồ thị đơn, ma trận kề đối xứng, có các phần tử 0 hoặc 1 và đường chéo bằng 0.

Khi có cạnh song song, phần tử ngoài đường chéo ghi số cạnh giữa hai đỉnh. Khi có khuyên, có hai quy ước đường chéo thường gặp; không nên trộn chúng.

### Quy ước dùng trong phần này

Đặt \(M_{uv}\) bằng số cạnh nối \(u,v\) khi \(u\ne v\), và \(M_{vv}\) bằng số khuyên tại \(v\), mỗi khuyên tính một lần.

Theo thứ tự đỉnh A, B, C, D, ví dụ có ma trận:

\[
M=
\begin{pmatrix}
0&2&1&0\\
2&0&1&0\\
1&1&1&0\\
0&0&0&0
\end{pmatrix}.
\]

Vì mỗi khuyên góp 2 vào bậc nhưng chỉ xuất hiện một lần trong tổng hàng:

\[
\boxed{\deg(v)=\sum_{u\in V}M_{vu}+M_{vv}}.
\]

Hàng C có tổng 3, cộng thêm phần tử đường chéo 1 cho bậc 4.

Số cạnh được tính bởi

\[
\boxed{
\lvert E\rvert=\sum_{u<v}M_{uv}+\sum_vM_{vv}
},
\]

với một thứ tự cố định trên các đỉnh. Không cộng cả hai nửa đối xứng của ma trận như thể chúng là hai tập cạnh khác nhau.

Một quy ước khác đặt phần tử đường chéo bằng **hai lần** số khuyên. Với quy ước ấy, tổng hàng bằng bậc. Công thức có thể đổi theo quy ước; trước khi dùng dữ liệu ma trận phải kiểm tra khuyên đã được mã hóa theo cách nào.

Ma trận bội số lưu số cạnh nhưng chưa lưu danh tính hoặc trọng số riêng của từng cạnh song song. Khi cần những thông tin đó, phải bổ sung cấu trúc dữ liệu.

## 8. Ma trận liên thuộc và danh sách cạnh

### 8.1. Ma trận liên thuộc

Ma trận liên thuộc có hàng là đỉnh và cột là mã cạnh. Với quy ước đếm số đầu cạnh tại đỉnh, mỗi cạnh không khuyên tạo hai ô 1, còn khuyên tạo một ô 2.

Theo thứ tự cột \(e_1,e_2,e_3,e_4,e_5\), ví dụ cho:

\[
B=
\begin{pmatrix}
1&1&0&0&1\\
1&1&1&0&0\\
0&0&1&2&1\\
0&0&0&0&0
\end{pmatrix}.
\]

Mỗi cột có tổng 2; mỗi hàng có tổng bằng bậc đỉnh. Hai cạnh song song có hai cột riêng, dù nội dung các cột có thể giống nhau.

Đây là quy ước ma trận liên thuộc vô hướng đếm đầu cạnh. Nếu dùng một quy ước khác, chẳng hạn ma trận liên thuộc có hướng với dấu, cần định nghĩa lại các ô tương ứng, đặc biệt khi có khuyên.

### 8.2. Danh sách kề có mã cạnh

Một cách biểu diễn thuận tiện là:

- Mỗi cạnh có một mã duy nhất và lưu hai đầu mút.
- Mỗi đỉnh lưu danh sách các lần liên thuộc với cạnh.
- Cạnh không khuyên xuất hiện một lần ở danh sách của mỗi đầu.
- Khuyên xuất hiện hai lần trong danh sách của cùng đỉnh nếu muốn độ dài danh sách bằng bậc.

Không dùng một tập các đỉnh láng giềng nếu cần giữ cạnh song song: tập đó sẽ gộp các láng giềng lặp và làm mất bội số.

## 9. Minh họa lưu đồ thị có khuyên và cạnh song song trong Java

Trong đoạn mã sau, chỉ số của cạnh trong `edges` là mã cạnh. Mỗi cạnh được lưu đúng một lần trong danh sách cạnh, nhưng có hai lần liên thuộc trong các danh sách của đỉnh.

```java
import java.util.ArrayList;
import java.util.List;

public class UndirectedMultiGraph {
    private final List<int[]> edges = new ArrayList<>();
    private final List<List<Integer>> incident = new ArrayList<>();

    public UndirectedMultiGraph(int vertexCount) {
        if (vertexCount < 0) {
            throw new IllegalArgumentException("vertexCount must be nonnegative");
        }
        for (int v = 0; v < vertexCount; v++) {
            incident.add(new ArrayList<>());
        }
    }

    private void checkVertex(int v) {
        if (v < 0 || v >= incident.size()) {
            throw new IndexOutOfBoundsException("Invalid vertex: " + v);
        }
    }

    public int addEdge(int u, int v) {
        checkVertex(u);
        checkVertex(v);
        int id = edges.size();
        edges.add(new int[] {u, v});
        incident.get(u).add(id);
        incident.get(v).add(id); // Với khuyên, cùng danh sách nhận id hai lần.
        return id;
    }

    public int degree(int v) {
        checkVertex(v);
        return incident.get(v).size();
    }

    public int edgeCount() {
        return edges.size();
    }

    public static void main(String[] args) {
        UndirectedMultiGraph g = new UndirectedMultiGraph(4);
        g.addEdge(0, 1); // e1: A-B
        g.addEdge(0, 1); // e2: A-B
        g.addEdge(1, 2); // e3: B-C
        g.addEdge(2, 2); // e4: khuyên tại C
        g.addEdge(2, 0); // e5: C-A

        System.out.println(g.edgeCount()); // 5
        for (int v = 0; v < 4; v++) {
            System.out.println(g.degree(v)); // 3, 3, 4, 0
        }
    }
}
```

Cấu trúc này cho phép cả khuyên và cạnh song song. Muốn thực thi điều kiện đồ thị đơn, cần từ chối \(u=v\) và kiểm tra cặp đầu mút đã có cạnh hay chưa.

Với \(n\) đỉnh và \(m\) cạnh, tổng số lần liên thuộc là \(2m\), nên cách lưu dùng \(O(n+m)\) bộ nhớ. Truy vấn bậc từ độ dài danh sách có thời gian \(O(1)\). Việc thêm vào các mảng động có thời gian khấu hao \(O(1)\) cho mỗi cạnh.

Nếu một thuật toán phải xử lý mỗi cạnh đúng một lần, nó cần dựa vào mã cạnh hoặc danh sách `edges`. Duyệt tất cả lần liên thuộc mà không phân biệt sẽ gặp cạnh hai lần, kể cả khuyên trong quy ước lưu trên.

## 10. Khi gộp cạnh hoặc bỏ khuyên có làm thay đổi bài toán?

Từ đồ thị tổng quát, có thể tạo **đồ thị đơn nền** bằng cách:

1. Giữ nguyên tập đỉnh.
2. Bỏ mọi khuyên.
3. Giữa hai đỉnh khác nhau, giữ một cạnh nếu ban đầu có ít nhất một cạnh.

Với ví dụ xuyên suốt, đồ thị đơn nền là tam giác A, B, C cùng đỉnh cô lập D.

Thao tác này giữ việc hai đỉnh có thể đi đến nhau trong đồ thị vô hướng, vì khuyên không dẫn sang đỉnh khác và các cạnh song song cùng nối một cặp đỉnh. Khoảng cách theo số cạnh ngắn nhất cũng không đổi trong mô hình không trọng số.

Nhưng nó không giữ mọi thông tin:

- Số cạnh và bậc đỉnh có thể giảm.
- Số tuyến đường phân biệt theo danh tính cạnh có thể đổi.
- Tổng dung lượng của các liên kết song song có thể bị mất.
- Hành vi khi một liên kết riêng lẻ bị hỏng có thể khác.
- Những hành trình dùng cạnh riêng biệt có thể không còn tồn tại.

Ví dụ, hai cạnh song song A–B cho phép đi từ A đến B bằng cạnh thứ nhất và quay lại bằng cạnh thứ hai mà không dùng lại cạnh nào. Gộp chúng thành một cạnh làm mất hành trình đó.

### Một chi tiết quan trọng trong duyệt DFS

Giả sử DFS đi từ A sang B qua \(e_1\), trong khi còn cạnh song song \(e_2\). Nếu tại B bỏ qua mọi cạnh đến “đỉnh cha A”, thuật toán sẽ bỏ luôn \(e_2\), dù đó là một cạnh khác.

Những thuật toán cần phân biệt cạnh cây với cạnh còn lại, như thuật toán tìm cầu, nên bỏ qua **mã cạnh cha** đang dùng để quay lại, thay vì bỏ mọi cạnh có cùng đỉnh đầu kia. Danh tính cạnh là một phần của tính đúng đắn khi làm việc với đa đồ thị.

## 11. Một vài cận đếm và mở rộng có hướng

### 11.1. Số đỉnh không luôn chặn số cạnh

Với đồ thị đơn, số cạnh tối đa là \(\binom n2\). Nếu có ít nhất hai đỉnh và cho phép cạnh song song không giới hạn, có thể đặt tùy ý nhiều cạnh giữa một cặp, nên không còn cận số cạnh chỉ phụ thuộc \(n\).

Nếu cho phép khuyên không giới hạn, ngay một đỉnh cũng có thể có tùy ý nhiều cạnh. Ngược lại, nếu quy định mỗi cặp đỉnh khác nhau có nhiều nhất một cạnh và mỗi đỉnh có nhiều nhất một khuyên, cận là

\[
\binom n2+n=\frac{n(n+1)}2.
\]

Các cận phụ thuộc chính xác vào điều kiện về bội số và khuyên; không thể dùng cận đồ thị đơn cho mọi mô hình.

### 11.2. Trong đồ thị có hướng

Cạnh có hướng phân biệt đầu đi và đầu đến. Hai cạnh \(u\to v\) và \(v\to u\), với \(u\ne v\), không phải cạnh song song theo cùng hướng; chúng có cặp đầu mút có thứ tự khác nhau.

Một khuyên có hướng tại \(v\) đóng góp 1 vào bậc ra và 1 vào bậc vào của \(v\). Vì vậy:

\[
\sum_v\deg^+(v)=\lvert E\rvert,
\qquad
\sum_v\deg^-(v)=\lvert E\rvert.
\]

Không dùng nguyên công thức bậc vô hướng cho một loại bậc vào hoặc ra riêng lẻ. Các điều kiện về khuyên và cạnh song song trong mô hình có hướng cũng cần được nói rõ.

## 12. Bài tập tự luyện có lời giải

### Bài 1. Nhận diện loại đồ thị

Có các cạnh \(e_1=A\!B\), \(e_2=A\!B\), \(e_3=B\!C\), không có khuyên. Đây có phải đồ thị đơn không?

**Lời giải:** không, vì \(e_1,e_2\) song song. Đây là một đa đồ thị không khuyên. Nếu chỉ lưu tập các cặp đầu mút, hai cạnh A–B sẽ bị gộp và biểu diễn không còn giữ đầy đủ dữ liệu.

### Bài 2. Tính bậc khi có khuyên

Một đỉnh v nối đến u bằng ba cạnh song song và có hai khuyên. Tính phần bậc của v do những cạnh này tạo ra.

**Lời giải:** ba cạnh nối u–v góp 3, hai khuyên góp 4. Tổng là \(\deg(v)=7\) nếu không có cạnh nào khác liên thuộc với v.

### Bài 3. Đọc ma trận có khuyên

Với quy ước phần tử đường chéo đếm mỗi khuyên một lần, cho

\[
M=\begin{pmatrix}2&3\\3&1\end{pmatrix}.
\]

Tìm số cạnh và bậc hai đỉnh.

**Lời giải:** có hai khuyên tại đỉnh thứ nhất, một khuyên tại đỉnh thứ hai và ba cạnh giữa chúng. Tổng số cạnh là \(2+1+3=6\). Hai bậc là

\[
2\cdot2+3=7,
\qquad
2\cdot1+3=5.
\]

Tổng bậc \(7+5=12=2\cdot6\), khớp bổ đề bắt tay.

### Bài 4. Cận số cạnh

Đồ thị đơn vô hướng có 5 đỉnh có nhiều nhất bao nhiêu cạnh? Nếu cho phép cạnh song song tùy ý, cận đó còn đúng không?

**Lời giải:** đồ thị đơn có nhiều nhất \(\binom52=10\) cạnh. Khi cho phép bội số không giới hạn, có thể đặt hơn 10 cạnh vào cùng một cặp đỉnh, nên cận không còn đúng.

### Bài 5. Một đỉnh duy nhất

Đồ thị có một đỉnh và \(k\) khuyên có bao nhiêu cạnh, bậc đỉnh bằng bao nhiêu? Có phải đồ thị đơn không?

**Lời giải:** có \(k\) cạnh và bậc bằng \(2k\). Với \(k>0\), đồ thị không đơn. Với \(k=0\), đó là đồ thị đơn gồm một đỉnh cô lập.

### Bài 6. Gộp cạnh có giữ bậc không?

Hai đỉnh A, B có hai cạnh song song và không có cạnh khác. So sánh bậc trước và sau khi chuyển thành đồ thị đơn nền.

**Lời giải:** ban đầu cả hai đỉnh có bậc 2. Sau khi gộp, mỗi đỉnh có bậc 1. Tính liên thông vẫn giữ, nhưng bậc và tính chẵn lẻ của bậc đã đổi.

Khi đọc hoặc xây dựng một mô hình đồ thị, hãy xác định ba thông tin: cạnh có hướng không, có cho phép cạnh song song không và có cho phép khuyên không. Kết hợp chúng với quy ước tính bậc và biểu diễn cạnh giúp các công thức, cấu trúc dữ liệu và thuật toán cùng mô tả đúng một đối tượng toán học.
