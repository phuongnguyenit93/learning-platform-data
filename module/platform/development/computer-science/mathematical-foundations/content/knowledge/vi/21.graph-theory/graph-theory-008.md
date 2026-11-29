# Tính liên thông và các thành phần liên thông

Một mạng có thể gồm nhiều phần mà bên trong đi lại được, nhưng giữa các phần không có đường nối. Tính liên thông mô tả khả năng đi từ đỉnh này đến đỉnh khác; các thành phần liên thông chia toàn bộ đồ thị thành những vùng đi đến được lẫn nhau.

Trong khoa học máy tính, khái niệm này dùng để phân nhóm các nút của mạng, phát hiện những vùng tách rời, xử lý cấu trúc quan hệ và trả lời truy vấn hai đối tượng có cùng một vùng kết nối hay không. Để áp dụng đúng, trước hết cần phân biệt đồ thị vô hướng với đồ thị có hướng.

## 1. Đi đến được và đường đi độ dài 0

Trong phần chính của bài, xét đồ thị hữu hạn **vô hướng** \(G=(V,E)\). Có thể có khuyên hoặc cạnh song song; chúng không làm thay đổi định nghĩa liên thông.

Đỉnh \(v\) **đi đến được** từ \(u\) nếu tồn tại đường đi từ \(u\) đến \(v\). Đường đi là một dãy các đỉnh nối tiếp nhau qua các cạnh; khi cần, có thể chọn đường đi không lặp đỉnh.

Ta cho phép đường đi độ dài 0 từ một đỉnh đến chính nó. Vì vậy, mọi đỉnh đều đi đến được từ chính nó, kể cả đỉnh cô lập.

Do đồ thị vô hướng, một đường đi từ \(u\) đến \(v\) có thể đi ngược lại. Khả năng đi đến được là đối xứng.

Trọng số cạnh, nếu có, không ảnh hưởng đến câu hỏi chỉ xét **có đường đi hay không**. Nó ảnh hưởng đến các bài toán khác như đường đi ngắn nhất hoặc chi phí đi lại.

## 2. Định nghĩa đồ thị liên thông

Với \(V\ne\varnothing\), đồ thị \(G\) gọi là **liên thông** nếu với mọi cặp đỉnh \(u,v\in V\), tồn tại đường đi từ \(u\) đến \(v\):

\[
\boxed{\forall u,v\in V,\quad u\text{ đi đến được }v}.
\]

Đồ thị không liên thông có ít nhất một cặp đỉnh không có đường đi nối chúng.

Những trường hợp cần chú ý:

- Một đỉnh không có cạnh vẫn tạo thành đồ thị liên thông, nhờ đường đi độ dài 0.
- Đồ thị có nhiều đỉnh nhưng không có cạnh thì không liên thông.
- Liên thông không yêu cầu mọi cặp đỉnh có cạnh trực tiếp; có thể đi qua các đỉnh trung gian.
- Liên thông không yêu cầu có chu trình.

Đối với đồ thị không có đỉnh, các tài liệu có thể chọn quy ước khác nhau. Trong bài này, đồ thị rỗng có 0 thành phần và không gọi là liên thông. Điều kiện “có ít nhất một đỉnh” vì thế là một phần của quy ước sử dụng.

## 3. Thành phần liên thông là gì?

Một **thành phần liên thông** được xác định bởi một tập đỉnh không rỗng \(C\subseteq V\) sao cho:

1. Mọi cặp đỉnh trong \(C\) đi đến được nhau bằng các đỉnh thuộc \(C\).
2. Không thể thêm một đỉnh nào ngoài \(C\) mà vẫn giữ tính chất trên.

Nói cách khác, đó là tập đỉnh liên thông **cực đại theo quan hệ bao hàm**. Khi nói đến thành phần như một đồ thị, ta lấy tất cả cạnh của \(G\) có hai đầu nằm trong \(C\), tức đồ thị con cảm sinh trên \(C\).

“Cực đại” không có nghĩa “có nhiều đỉnh nhất”. Một thành phần chỉ có một đỉnh vẫn là thành phần nếu đỉnh ấy không nối được đến bất kỳ đỉnh nào khác.

Ký hiệu số thành phần liên thông là \(c(G)\). Với đồ thị có ít nhất một đỉnh:

\[
\boxed{G\text{ liên thông}\iff c(G)=1}.
\]

## 4. Vì sao các thành phần tạo thành một phân hoạch?

Định nghĩa quan hệ trên \(V\):

\[
u\sim v\iff \text{có đường đi từ }u\text{ đến }v.
\]

Trong đồ thị vô hướng, đây là một quan hệ tương đương:

- **Phản xạ:** dùng đường đi độ dài 0.
- **Đối xứng:** đảo chiều đường đi.
- **Bắc cầu:** nối một hành trình từ \(u\) đến \(v\) với một hành trình từ \(v\) đến \(w\). Nếu có đỉnh lặp, bỏ các đoạn vòng để thu được một đường đi từ \(u\) đến \(w\).

Các lớp tương đương chính là các thành phần liên thông. Vì vậy:

- Mỗi đỉnh thuộc đúng một thành phần.
- Hai thành phần khác nhau không có đỉnh chung.
- Hợp các thành phần bằng toàn bộ \(V\).
- Không có cạnh nối hai thành phần khác nhau.

Tính chất cuối có thể thấy ngay: nếu có cạnh nối một đỉnh của thành phần thứ nhất với một đỉnh của thành phần thứ hai, mọi đỉnh ở hai bên đều đi đến được nhau, nên thực ra chúng phải cùng thành phần.

Cách nhìn qua quan hệ tương đương giải thích vì sao có thể gán cho mỗi đỉnh một nhãn thành phần duy nhất.

## 5. Ví dụ xuyên suốt

Xét tám đỉnh A, B, C, D, E, F, G, H và các cạnh:

\[
AB,\ AC,\ BC,\ CD,\ EF,\ FG.
\]

```mermaid
graph LR
    A((A)) --- B((B))
    A --- C((C))
    B --- C
    C --- D((D))
    E((E)) --- F((F))
    F --- G((G))
    H((H))
```

Đồ thị có ba thành phần:

\[
C_1=\{A,B,C,D\},\qquad
C_2=\{E,F,G\},\qquad
C_3=\{H\}.
\]

| Cặp đỉnh | Có đường đi không? | Giải thích |
|---|---|---|
| A, D | Có | Đi A–C–D |
| B, F | Không | Thuộc hai thành phần khác nhau |
| E, G | Có | Đi E–F–G |
| H, H | Có | Đường đi độ dài 0 |
| H, A | Không | H là đỉnh cô lập |

Nếu chỉ duyệt từ A, ta tìm thấy bốn đỉnh A, B, C, D. Điều đó không có nghĩa đồ thị chỉ có bốn đỉnh; còn những thành phần mà phép duyệt từ A không thể tới.

Cả ba thành phần đều cực đại về liên thông. Thành phần \(C_1\) là thành phần có nhiều đỉnh nhất trong ví dụ, nhưng \(C_2,C_3\) vẫn là các thành phần đầy đủ của đồ thị.

## 6. Tìm một thành phần bằng BFS hoặc DFS

Chọn một đỉnh bắt đầu \(s\), rồi dùng BFS hoặc DFS để thăm mọi đỉnh đi đến được từ \(s\).

Với BFS:

1. Đánh dấu \(s\), đưa vào hàng đợi.
2. Lấy một đỉnh \(u\) khỏi hàng đợi.
3. Với mỗi đỉnh kề \(v\) chưa được đánh dấu, đánh dấu ngay và đưa \(v\) vào hàng đợi.
4. Lặp đến khi hàng đợi rỗng.

Tập được đánh dấu chính xác là thành phần chứa \(s\).

### Tại sao kết quả không thừa?

Đỉnh bắt đầu đi đến được từ chính nó. Mỗi đỉnh mới được phát hiện qua một cạnh từ một đỉnh đã đi đến được, nên cũng đi đến được từ \(s\). Do đó, mọi đỉnh được đánh dấu đều ở cùng thành phần với \(s\).

### Tại sao kết quả không thiếu?

Giả sử có một đỉnh \(v\) cùng thành phần nhưng chưa được đánh dấu sau khi BFS kết thúc. Trên một đường đi từ \(s\) đến \(v\), chọn đỉnh đầu tiên chưa được đánh dấu. Đỉnh trước nó đã được đánh dấu và sẽ được lấy khỏi hàng đợi để xét mọi cạnh kề, nên phải phát hiện đỉnh chưa đánh dấu ấy. Mâu thuẫn.

Vì vừa không thừa vừa không thiếu, tập tìm được là toàn bộ thành phần, không chỉ một tập con liên thông.

DFS cũng tìm cùng tập đỉnh đi đến được, dù thứ tự thăm có thể khác. Với mục tiêu gán thành phần, thứ tự không ảnh hưởng đến kết quả phân hoạch.

## 7. Tìm tất cả thành phần

Một lần BFS hoặc DFS chỉ tìm được thành phần của đỉnh bắt đầu. Để tìm mọi thành phần, cần một vòng lặp ngoài qua toàn bộ đỉnh:

```text
gán nhãn của mọi đỉnh là CHƯA_THĂM
số_thành_phần = 0

for mỗi đỉnh s:
    if s chưa được thăm:
        duyệt từ s
        gán cùng nhãn số_thành_phần cho mọi đỉnh vừa tìm được
        số_thành_phần += 1
```

Nếu \(s\) cô lập, phép duyệt vẫn tìm được chính \(s\), tạo thành phần một đỉnh. Vì vậy, danh sách đỉnh đầu vào phải chứa cả những đỉnh không xuất hiện trong danh sách cạnh.

Nhãn chỉ là mã định danh nội bộ. Nếu đổi thứ tự bắt đầu duyệt, các mã có thể khác nhau nhưng cách chia thành các tập đỉnh vẫn giống nhau.

Sau tiền xử lý, hai đỉnh \(u,v\) cùng thành phần khi và chỉ khi

\[
\operatorname{id}[u]=\operatorname{id}[v].
\]

Mỗi truy vấn như vậy có thời gian \(O(1)\) nếu các mã đã được lưu trong mảng.

## 8. Cài đặt BFS gán nhãn thành phần trong Java

Đoạn mã giả định danh sách kề biểu diễn đúng một đồ thị vô hướng: mỗi cạnh nối hai đỉnh có chỉ số hợp lệ và được ghi ở cả hai phía. Những đỉnh cô lập vẫn có danh sách kề rỗng riêng.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Deque;
import java.util.List;

public class ConnectedComponents {
    public static int[] labelComponents(List<List<Integer>> graph) {
        int[] id = new int[graph.size()];
        Arrays.fill(id, -1);
        int nextId = 0;
        Deque<Integer> queue = new ArrayDeque<>();

        for (int start = 0; start < graph.size(); start++) {
            if (id[start] != -1) {
                continue;
            }

            id[start] = nextId;
            queue.addLast(start);
            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (int v : graph.get(u)) {
                    if (id[v] == -1) {
                        id[v] = nextId; // Đánh dấu ngay khi đưa vào hàng đợi.
                        queue.addLast(v);
                    }
                }
            }
            nextId++;
        }
        return id;
    }

    private static void addEdge(List<List<Integer>> graph, int u, int v) {
        graph.get(u).add(v);
        graph.get(v).add(u);
    }

    public static void main(String[] args) {
        List<List<Integer>> graph = new ArrayList<>();
        for (int v = 0; v < 8; v++) {
            graph.add(new ArrayList<>());
        }

        addEdge(graph, 0, 1); // A-B
        addEdge(graph, 0, 2); // A-C
        addEdge(graph, 1, 2); // B-C
        addEdge(graph, 2, 3); // C-D
        addEdge(graph, 4, 5); // E-F
        addEdge(graph, 5, 6); // F-G; H có chỉ số 7 và cô lập.

        int[] id = labelComponents(graph);
        int count = Arrays.stream(id).max().orElse(-1) + 1;
        System.out.println(Arrays.toString(id)); // [0, 0, 0, 0, 1, 1, 1, 2]
        System.out.println(count);              // 3
        System.out.println(id[0] == id[3]);      // true: A cùng D
        System.out.println(id[1] == id[5]);      // false: B khác F
    }
}
```

### Vì sao đánh dấu khi đưa vào hàng đợi?

Nếu một đỉnh được nhiều đỉnh khác cùng phát hiện trước khi nó được lấy ra, đánh dấu muộn có thể đưa nó vào hàng đợi nhiều lần. Đánh dấu ngay lúc thêm bảo đảm mỗi đỉnh chỉ được thêm một lần.

Khuyên chỉ trỏ lại đỉnh đã có nhãn. Cạnh song song có thể khiến cùng một láng giềng được xét nhiều lần, nhưng không làm đỉnh bị thêm lại. Hai loại cạnh này không thay đổi tập thành phần.

Với đồ thị không có đỉnh, mảng kết quả rỗng và cách tính `count` trên cho 0, phù hợp quy ước đã nêu. Truy vấn `id[u] == id[v]` chỉ có nghĩa khi cả hai chỉ số là những đỉnh hợp lệ.

## 9. Độ phức tạp và tính đúng đắn của toàn bộ thuật toán

Gọi \(n=\lvert V\rvert\), \(m=\lvert E\rvert\). Với danh sách kề:

- Mỗi đỉnh được gán nhãn và đưa vào hàng đợi đúng một lần.
- Mỗi lần liên thuộc cạnh được xét một lần khi đỉnh tương ứng được xử lý.
- Tổng độ dài các danh sách kề vô hướng là \(2m\) theo cách lưu hai phía.

Thời gian tổng cộng là

\[
\boxed{O(n+m)}.
\]

Mảng nhãn và hàng đợi dùng \(O(n)\) bộ nhớ phụ, ngoài dữ liệu đồ thị. Nếu dùng ma trận kề và phải quét cả hàng cho mỗi đỉnh, thời gian thường là \(O(n^2)\), kể cả khi đồ thị có ít cạnh.

Mỗi lần bắt đầu duyệt từ một đỉnh chưa có nhãn, ta đã chứng minh phép duyệt tìm đúng toàn bộ thành phần của nó. Thành phần mới không thể giao thành phần đã gán nhãn, vì hai đỉnh có đường nối phải được tìm trong cùng lần duyệt trước đó. Vòng lặp ngoài bao phủ mọi đỉnh, nên cuối cùng mọi thành phần xuất hiện đúng một lần.

Không cần chạy lại BFS từ từng đỉnh sau khi đã tìm một thành phần. Việc tận dụng nhãn đã có giúp tránh lặp lại công việc trên cùng vùng kết nối.

## 10. Các tính chất và thao tác làm đổi số thành phần

### 10.1. Một cạnh mới giảm nhiều nhất một thành phần

Thêm một cạnh:

- Nếu hai đầu đã ở cùng thành phần, số thành phần không đổi.
- Nếu hai đầu ở hai thành phần khác nhau, hai thành phần hợp lại và số thành phần giảm 1.

Khuyên luôn thuộc trường hợp đầu. Một cạnh song song với cạnh đã có cũng không nối được hai thành phần trước đó tách rời.

Với \(c\ge1\) thành phần, nếu được tự do thêm cạnh giữa các đỉnh, cần và đủ \(c-1\) cạnh mới để làm đồ thị liên thông. Cần ít nhất chừng đó vì mỗi cạnh giảm được nhiều nhất 1 thành phần; đủ vì có thể chọn một đỉnh đại diện mỗi thành phần rồi nối các đại diện thành một chuỗi hoặc hình sao.

Ví dụ có ba thành phần cần ít nhất hai cạnh mới. Có thể thêm D–E và G–H.

### 10.2. Cận số cạnh

Một thành phần có \(n_i\) đỉnh chứa một cây khung với \(n_i-1\) cạnh. Có thể lấy các cạnh phát hiện đỉnh mới trong một lần BFS hoặc DFS để tạo cây này.

Cộng trên \(c\) thành phần:

\[
\boxed{m\ge n-c}.
\]

Đặc biệt, đồ thị liên thông có \(n\ge1\) đỉnh phải có ít nhất \(n-1\) cạnh. Nhưng chiều ngược lại không đúng: tam giác trên A, B, C cùng đỉnh cô lập D có \(n=4,m=3=n-1\) mà vẫn không liên thông.

Số cạnh là một điều kiện cần trong trường hợp này, không thay thế phép kiểm tra đường đi.

### 10.3. Liên thông không có nghĩa là chịu được mọi lần xóa

Xóa một cạnh có thể giữ số thành phần hoặc làm tăng thêm 1. Cạnh làm tăng số thành phần khi bị xóa gọi là **cầu**.

Xóa một đỉnh có thể làm mạng tách thành nhiều phần. Chẳng hạn, xóa tâm của một hình sao làm các lá còn lại trở thành những đỉnh cô lập. Vì vậy, tính liên thông hiện tại và mức độ bền vững khi mất cạnh hoặc đỉnh là những câu hỏi khác nhau.

### 10.4. Nhiều thao tác thêm cạnh

Nếu bài toán chủ yếu thêm cạnh và hỏi hai đỉnh có cùng thành phần không, cấu trúc hợp nhất–tìm kiếm, còn gọi là DSU hoặc union–find, biểu diễn được việc hợp hai thành phần. Mỗi phép hợp hai thành phần khác nhau làm số thành phần giảm 1.

BFS hoặc DFS phù hợp để tìm các thành phần từ một đồ thị đã cho. Khi có thao tác xóa cạnh, không thể chỉ dùng phép hợp để mô tả mọi thay đổi; có thể cần tính lại hoặc dùng công cụ dành cho bài toán động tương ứng.

## 11. Đồ thị có hướng: liên thông yếu và liên thông mạnh

Với cạnh có hướng, đường đi phải tuân theo hướng. Khả năng đi đến được không còn đối xứng.

Ví dụ:

```mermaid
graph LR
    A((A)) --> B((B))
    B --> C((C))
    C --> B
    D((D))
```

A đi đến B và C, nhưng B, C không đi ngược về A. Vì vậy, cần tách hai khái niệm.

### Liên thông yếu

Bỏ hướng mọi cạnh để được đồ thị vô hướng nền. Các thành phần liên thông của đồ thị nền là **thành phần liên thông yếu**.

Ví dụ có hai thành phần yếu: \(\{A,B,C\}\) và \(\{D\}\).

### Liên thông mạnh

Hai đỉnh cùng một **thành phần liên thông mạnh** nếu mỗi đỉnh đều đi đến được đỉnh kia theo hướng:

\[
u\sim_{\mathrm{mạnh}}v
\iff
u\text{ đi đến được }v
\text{ và }v\text{ đi đến được }u.
\]

Quan hệ này là tương đương, nên các thành phần mạnh cũng phân hoạch tập đỉnh. Ví dụ có ba thành phần mạnh:

\[
\{A\},\qquad \{B,C\},\qquad \{D\}.
\]

Đồ thị có hướng liên thông mạnh nếu có ít nhất một đỉnh và mọi cặp đều đi đến được lẫn nhau. Liên thông mạnh kéo theo liên thông yếu; chiều ngược lại không đúng.

### Không dùng nguyên thuật toán gán nhãn vô hướng

Một lần BFS đi theo cạnh ra từ A có thể thăm cả A, B, C, nhưng điều đó không chứng minh chúng cùng thành phần mạnh. Nó chỉ chứng minh A đi đến được các đỉnh ấy.

Tập đỉnh đi đến được từ các nguồn khác nhau có thể chồng lấn mà không bằng nhau. Muốn tìm thành phần mạnh, cần thuật toán phù hợp như Kosaraju hoặc Tarjan; không gán nhãn mạnh bằng cách chạy vòng lặp BFS cạnh ra như thể đồ thị vô hướng.

## 12. Những lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| Chỉ duyệt từ một đỉnh rồi bỏ các đỉnh còn lại | Dùng vòng lặp ngoài để bắt đầu từ mọi đỉnh chưa thăm |
| Không tạo dữ liệu cho đỉnh cô lập | Tập đỉnh phải được xác định đầy đủ, ngoài danh sách cạnh |
| Cho rằng một đỉnh cần khuyên mới nối được với chính nó | Dùng đường đi độ dài 0 |
| Nhầm thành phần với một tập con liên thông bất kỳ | Thành phần phải cực đại theo bao hàm |
| Chỉ coi nhóm lớn nhất là thành phần | Mọi vùng liên thông cực đại đều là thành phần |
| Cho rằng đủ \(n-1\) cạnh thì liên thông | Đây chỉ là điều kiện cần, không đủ |
| Nhầm liên thông với có cạnh trực tiếp giữa mọi cặp | Đường đi có thể dùng đỉnh trung gian |
| Đánh dấu đỉnh quá muộn trong BFS | Đánh dấu khi đưa vào hàng đợi |
| Dùng cạnh có hướng như cạnh vô hướng mà không nói rõ | Phân biệt đường đi có hướng, liên thông yếu và mạnh |
| Coi nhãn thành phần có một thứ tự bắt buộc | Chỉ quan hệ cùng nhãn mới mang ý nghĩa cấu trúc |

## 13. Bài tập tự luyện có lời giải

### Bài 1. Liệt kê thành phần

Cho \(V=\{1,2,3,4,5,6\}\), các cạnh là \(\{1,2\}\), \(\{2,3\}\), \(\{4,5\}\). Tìm các thành phần và số lượng của chúng.

**Lời giải:** các thành phần là \(\{1,2,3\}\), \(\{4,5\}\), \(\{6\}\), nên có 3 thành phần. Đỉnh 6 không xuất hiện trong cạnh nào nhưng vẫn phải được tính.

### Bài 2. Số cạnh cần thêm

Đồ thị ở bài 1 cần ít nhất bao nhiêu cạnh để liên thông, nếu được chọn cạnh mới tùy ý?

**Lời giải:** có \(c=3\) thành phần, nên cần và đủ \(c-1=2\) cạnh. Chẳng hạn, thêm \(\{3,4\}\) và \(\{5,6\}\).

### Bài 3. Một đỉnh không có cạnh

Đồ thị gồm duy nhất một đỉnh và không có cạnh có liên thông không?

**Lời giải:** có. Đỉnh đó đi đến được chính nó bằng đường đi độ dài 0. Đồ thị có đúng một thành phần.

### Bài 4. Điều kiện số cạnh chưa đủ

Cho một đồ thị đơn có 4 đỉnh và 3 cạnh. Có chắc đồ thị liên thông không?

**Lời giải:** không. Tam giác trên ba đỉnh và một đỉnh cô lập có 3 cạnh nhưng hai thành phần. Cần kiểm tra cấu trúc đường đi thay vì chỉ số cạnh.

### Bài 5. Phân biệt liên thông yếu và mạnh

Với đồ thị có hướng \(A\to B\to C\), hãy tìm các thành phần yếu và mạnh.

**Lời giải:** bỏ hướng cho một đường đi nối cả ba đỉnh, nên có một thành phần yếu \(\{A,B,C\}\). Không có đường có hướng đi ngược, nên mỗi đỉnh là một thành phần mạnh riêng.

### Bài 6. Khuyên và cạnh song song

Một đồ thị có hai đỉnh A, B và hai cạnh song song A–B. Thêm một khuyên tại A có làm đổi số thành phần không?

**Lời giải:** không. A và B đã ở cùng một thành phần; khuyên không dẫn đến đỉnh mới. Số thành phần vẫn bằng 1, dù số cạnh và bậc A thay đổi.

Tính liên thông biến câu hỏi về đường đi thành một cách phân hoạch tập đỉnh. Việc hiểu quan hệ tương đương, tính cực đại của thành phần và bất biến của phép duyệt giúp vừa lập luận đúng bằng toán học, vừa xây dựng thuật toán gán nhãn chính xác và hiệu quả.
