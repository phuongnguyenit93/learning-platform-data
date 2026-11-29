# Ma trận kề, ma trận liên thuộc và diễn giải quan hệ

Đồ thị có thể được biểu diễn bằng ma trận, nhưng không phải mọi ma trận đều lưu cùng một loại thông tin. Ma trận kề ghi quan hệ giữa các cặp đỉnh; ma trận liên thuộc ghi mối liên hệ giữa đỉnh và từng cạnh. Khi thay đổi phép toán trên các ô, cùng một ma trận kề còn có thể dùng để đếm hành trình hoặc kiểm tra khả năng đi đến được.

Để diễn giải đúng, cần xác định thứ tự đỉnh, thứ tự cạnh, hướng của cạnh và ý nghĩa của mỗi phần tử. Kích thước ma trận và kiểu phép nhân là những phần của mô hình toán học.

## 1. Cố định thứ tự trước khi lập ma trận

Cho đồ thị hữu hạn có \(n\) đỉnh và \(m\) cạnh. Chọn một thứ tự

\[
v_1,v_2,\ldots,v_n
\]

cho các đỉnh. Với ma trận liên thuộc, chọn thêm thứ tự \(e_1,\ldots,e_m\) cho các cạnh.

Một ma trận chỉ có ý nghĩa đầy đủ khi biết các hàng và cột đại diện cho đối tượng nào. Đổi thứ tự đỉnh làm đổi vị trí các ô, nhưng không tự làm đổi đồ thị. Với ma trận kề, phải đổi hàng và cột một cách nhất quán theo cùng phép đổi thứ tự đỉnh.

Trong ví dụ chính, dùng đồ thị đơn vô hướng:

\[
V=\{A,B,C,D\},
\qquad
E=\{e_1=AB,e_2=AC,e_3=BC,e_4=CD\}.
\]

```mermaid
graph LR
    A((A)) ---|e1| B((B))
    A ---|e2| C((C))
    B ---|e3| C
    C ---|e4| D((D))
```

Thứ tự đỉnh là A, B, C, D; thứ tự cạnh là \(e_1,e_2,e_3,e_4\).

## 2. Ma trận kề của đồ thị đơn

Ma trận kề \(M\) có kích thước \(n\times n\), được định nghĩa bởi

\[
M_{ij}=
\begin{cases}
1,&v_i\text{ và }v_j\text{ có cạnh nối},\\
0,&\text{ngược lại}.
\end{cases}
\]

Với ví dụ:

\[
M=
\begin{pmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&1\\
0&0&1&0
\end{pmatrix}.
\]

Hàng A cho biết A kề B và C, không kề D. Phần tử \(M_{AD}=0\) chỉ nói không có **cạnh trực tiếp** A–D, không nói rằng A không thể đi đến D.

Với đồ thị đơn vô hướng:

- \(M\) đối xứng: \(M=M^{\mathsf T}\).
- Mọi ô thuộc \(\{0,1\}\).
- Đường chéo bằng 0 vì không có khuyên.
- Tổng hàng bằng bậc đỉnh.

Do mỗi cạnh xuất hiện ở hai ô đối xứng:

\[
\boxed{\lvert E\rvert=\frac12\sum_{i,j}M_{ij}}.
\]

Trong ví dụ, tổng các hàng lần lượt là \(2,2,3,1\); tổng 8 cho 4 cạnh.

## 3. Đồ thị có hướng, cạnh song song và khuyên

### 3.1. Có hướng: hàng là điểm đi, cột là điểm đến

Trong bài này, với đồ thị có hướng, chọn quy ước

\[
M_{ij}=\text{số cạnh từ }v_i\text{ đến }v_j.
\]

Khi đó:

\[
\deg^+(v_i)=\sum_jM_{ij},
\qquad
\deg^-(v_i)=\sum_jM_{ji}.
\]

Tổng hàng là bậc ra; tổng cột là bậc vào. Ma trận không nhất thiết đối xứng. Ma trận chuyển vị biểu diễn việc đảo hướng mọi cạnh theo quy ước này.

Ví dụ, với ba cạnh \(A\to B\), \(B\to C\), \(C\to C\):

\[
M=\begin{pmatrix}
0&1&0\\
0&0&1\\
0&0&1
\end{pmatrix}.
\]

Khuyên tại C đóng góp 1 vào bậc ra và 1 vào bậc vào. Mỗi cạnh có hướng được đếm đúng một lần trong tổng mọi ô, nên tổng ấy bằng \(m\), không phải \(2m\).

### 3.2. Cạnh song song: phần tử có thể lớn hơn 1

Nếu có ba cạnh A–B trong đồ thị vô hướng, dùng \(M_{AB}=M_{BA}=3\) để giữ bội số. Nếu chỉ dùng giá trị đúng/sai, ta chỉ giữ thông tin có ít nhất một cạnh, làm mất số lượng cạnh song song.

Ma trận số lượng cũng chưa lưu danh tính từng cạnh. Hai cạnh cùng đầu mút nhưng có trọng số hoặc thuộc tính khác nhau cần dữ liệu bổ sung.

### 3.3. Khuyên vô hướng: nêu rõ quy ước đường chéo

Ở đây, đặt \(M_{ii}\) bằng số khuyên tại \(v_i\), mỗi khuyên tính một lần trong ô đó. Vì khuyên đóng góp hai vào bậc vô hướng:

\[
\boxed{\deg(v_i)=\sum_jM_{ij}+M_{ii}}.
\]

Một quy ước khác đặt \(M_{ii}\) bằng hai lần số khuyên; theo cách đó, tổng hàng bằng bậc. Nhưng các công thức diễn giải khác có thể thay đổi. Đặc biệt, phần đếm hành trình bằng lũy thừa dưới đây dùng quy ước mỗi khuyên là một lựa chọn cạnh, tức mỗi khuyên tính một lần trên đường chéo.

## 4. Lũy thừa ma trận kề đếm điều gì?

Dùng phép nhân ma trận số học thông thường:

\[
(M^2)_{ij}=\sum_{k=1}^{n}M_{ik}M_{kj}.
\]

Mỗi hạng chọn một đỉnh trung gian \(v_k\), một cạnh từ \(v_i\) đến \(v_k\) và một cạnh từ \(v_k\) đến \(v_j\). Vì thế, \((M^2)_{ij}\) đếm các hành trình dài 2 từ \(v_i\) đến \(v_j\).

Tổng quát:

\[
\boxed{(M^r)_{ij}=\text{số hành trình dài đúng }r\text{ từ }v_i\text{ đến }v_j}.
\]

Một **hành trình** ở đây được phép lặp đỉnh và lặp cạnh. Nếu có cạnh song song, các lựa chọn danh tính cạnh khác nhau được tính riêng. Với cạnh có hướng, hành trình phải đi đúng hướng.

### Vì sao không phải số đường đi đơn?

Đường đi đơn không lặp đỉnh, còn phép nhân ma trận không lưu tập đỉnh đã qua. Ví dụ, trong đồ thị chính, \((M^2)_{AA}=2\), ứng với

```text
A-B-A
A-C-A
```

Đây là các hành trình quay lại A, có lặp đỉnh A. Không thể coi chúng là hai đường đi đơn từ A đến chính A.

Tương tự, \((M^2)_{AD}=1\) vì có hành trình A–C–D, dù \(M_{AD}=0\).

### Chứng minh bằng quy nạp

Với \(r=1\), khẳng định đúng theo định nghĩa ma trận kề. Giả sử \(M^r\) đếm đúng hành trình dài \(r\). Một hành trình dài \(r+1\) được tách duy nhất thành hành trình dài \(r\) đến đỉnh trung gian và một cạnh cuối. Cộng theo đỉnh trung gian cho đúng công thức \(M^{r+1}=M^rM\).

Ma trận \(M^0=I\) biểu diễn hành trình độ dài 0: có một hành trình từ mỗi đỉnh đến chính nó và không có hành trình độ dài 0 giữa hai đỉnh khác nhau.

### Nếu các ô là trọng số

Nếu thay số cạnh bằng trọng số tùy ý, tích ma trận thông thường cộng các **tích trọng số** dọc hành trình; nó không tự đếm số hành trình. Ngoài ra, nếu cho phép cạnh trọng số 0 thì ô 0 không đủ để phân biệt “không có cạnh” với “có cạnh trọng số 0”. Cần xác định riêng quy ước về sự tồn tại cạnh.

## 5. Ma trận kề như ma trận của một quan hệ

Với quan hệ nhị phân \(R\subseteq V\times V\), định nghĩa ma trận Boolean

\[
(M_R)_{ij}=1\iff v_iRv_j.
\]

Quan hệ kề của một đồ thị chính là một ví dụ. Các tính chất của quan hệ được đọc từ ma trận:

| Tính chất quan hệ | Điều kiện ma trận |
|---|---|
| Phản xạ | Mọi ô đường chéo bằng 1 |
| Phi phản xạ | Mọi ô đường chéo bằng 0 |
| Đối xứng | \(M_R=M_R^{\mathsf T}\) |
| Phản đối xứng | Với \(i\ne j\), không đồng thời có \((M_R)_{ij}=(M_R)_{ji}=1\) |
| Bắc cầu | Mọi cặp có quan hệ qua hai bước cũng đã có quan hệ trực tiếp |

Phản đối xứng không phải là “không đối xứng”. Một quan hệ phản đối xứng vẫn có thể có các ô đường chéo bằng 1.

Ma trận chuyển vị \(M_R^{\mathsf T}\) biểu diễn quan hệ đảo \(R^{-1}\). Đây là **đảo chiều các cặp quan hệ**, không phải phép lấy ma trận nghịch đảo trong đại số tuyến tính.

Quan hệ kề vô hướng là đối xứng, nhưng thường không bắc cầu. Chẳng hạn, A kề C, C kề D nhưng A không kề D trong ví dụ. Quan hệ “có đường đi” là một quan hệ khác với quan hệ “có cạnh trực tiếp”.

## 6. Nhân Boolean: từ số lượng sang sự tồn tại

Với các ma trận đúng/sai, phép nhân Boolean thay:

- Phép nhân số bằng phép **và** \(\land\).
- Phép cộng số bằng phép **hoặc** \(\lor\).

Ký hiệu tích Boolean là \(\odot\):

\[
\boxed{
(M_R\odot M_S)_{ij}
=\bigvee_{k=1}^{n}
\bigl((M_R)_{ik}\land(M_S)_{kj}\bigr)
}.
\]

Ô kết quả đúng khi tồn tại ít nhất một đỉnh trung gian. Theo quy ước “đi theo \(R\) trước, rồi \(S\)”, đây là ma trận của quan hệ hợp thành:

\[
v_i\text{ liên hệ với }v_j
\iff
\exists v_k:\ v_iRv_k\text{ và }v_kSv_j.
\]

Vì các tài liệu có thể viết thứ tự hợp thành khác nhau, cần gắn phép nhân với diễn giải “quan hệ nào trước” thay vì chỉ dựa vào ký hiệu.

### Cùng dữ liệu nhưng hai câu hỏi khác nhau

Giả sử R chứa A→B, A→C; S chứa B→D, C→D. Có hai đỉnh trung gian B, C:

- Tích số học tại ô A, D bằng \(1\cdot1+1\cdot1=2\).
- Tích Boolean tại ô A, D bằng \((1\land1)\lor(1\land1)=1\).

Một kết quả trả lời “có bao nhiêu lựa chọn trung gian”, kết quả kia trả lời “có tồn tại lựa chọn không”.

Tính bắc cầu của quan hệ có thể viết bằng điều kiện

\[
M_R\odot M_R\le M_R,
\]

trong đó so sánh theo từng ô, với \(0<1\).

## 7. Bao đóng và khả năng đi đến được

Đặt \(M\) là ma trận Boolean của quan hệ cạnh. Các lũy thừa Boolean cho biết có hành trình dài đúng số bước tương ứng hay không.

Với \(n\ge1\), ma trận quan hệ đi đến được, cho phép đường đi độ dài 0, là

\[
\boxed{
T=I\lor M\lor M^{\odot2}\lor\cdots\lor M^{\odot(n-1)}
}.
\]

Nếu hai đỉnh khác nhau đi đến được nhau, bỏ những đoạn lặp sẽ cho đường đi không lặp đỉnh, dài nhiều nhất \(n-1\). Đường đi độ dài 0 đã xử lý các ô đường chéo.

Đây là **bao đóng phản xạ–bắc cầu** của quan hệ cạnh. Nếu chỉ muốn bao đóng bắc cầu bằng các hành trình có độ dài dương, không tự thêm \(I\); một đỉnh có thể đi về chính nó bằng độ dài dương chỉ khi có chu trình hoặc khuyên phù hợp. Trên \(n\) đỉnh, có thể dùng hợp các lũy thừa Boolean từ 1 đến \(n\) cho trường hợp độ dài dương.

### Liên thông vô hướng qua ma trận

Trong đồ thị vô hướng, quan hệ đi đến được là phản xạ, đối xứng và bắc cầu. Nó là một quan hệ tương đương, với các lớp là thành phần liên thông.

Nếu sắp thứ tự đỉnh theo từng thành phần, ma trận \(T\) có các khối toàn số 1 trên đường chéo và số 0 giữa các khối. Ma trận kề ban đầu cũng không có cạnh giữa các thành phần, nhưng các khối kề bên trong không nhất thiết toàn số 1.

Với ví dụ chính, đồ thị liên thông nên \(T\) là ma trận \(4\times4\) toàn số 1, trong khi \(M\) vẫn có nhiều ô 0.

## 8. Ma trận liên thuộc vô hướng

Ma trận liên thuộc \(N\) có kích thước \(n\times m\): hàng đại diện đỉnh, cột đại diện cạnh.

Với cạnh không khuyên:

\[
N_{ij}=1\iff v_i\text{ là một đầu của }e_j.
\]

Theo thứ tự đã chọn ở ví dụ:

\[
N=
\begin{pmatrix}
1&1&0&0\\
1&0&1&0\\
0&1&1&1\\
0&0&0&1
\end{pmatrix}.
\]

Đọc cột \(e_3\): các ô 1 ở B, C cho biết cạnh đó nối B và C. Mỗi cột có đúng hai ô 1; tổng hàng bằng bậc đỉnh.

### Khuyên và cạnh song song

Với ma trận liên thuộc vô hướng đếm đầu cạnh, một khuyên tại \(v_i\) đặt giá trị 2 ở hàng \(i\) của cột cạnh tương ứng. Như vậy, tổng mỗi cột vẫn bằng 2 và tổng hàng vẫn bằng bậc.

Các cạnh song song có các cột riêng, có thể giống hệt nhau. Do cột mang mã cạnh riêng, ma trận liên thuộc giữ được số cạnh và sự phân biệt giữa chúng qua chỉ số cột.

Nếu chỉ dùng một ma trận đỉnh–cạnh Boolean, khuyên chỉ tạo một ô đúng và tổng hàng không còn trực tiếp bằng bậc. Đây là một quy ước khác, cần được nêu rõ.

### Liên hệ với ma trận kề

Với đồ thị đơn vô hướng không khuyên, đặt \(D\) là ma trận đường chéo chứa các bậc đỉnh. Khi đó:

\[
\boxed{NN^{\mathsf T}=D+M}.
\]

Trên đường chéo, tích đếm số cạnh liên thuộc với mỗi đỉnh, bằng bậc. Ngoài đường chéo, nó đếm số cạnh có cả hai đỉnh làm đầu mút, bằng ô ma trận kề.

Không nhầm với \(M^2\): ngoài đường chéo, \(NN^{\mathsf T}\) nói về **cạnh chung của hai đỉnh**, còn \(M^2\) trong đồ thị đơn vô hướng đếm **đỉnh trung gian chung** của hai đỉnh. Với A, D ở ví dụ, hai giá trị lần lượt là 0 và 1.

## 9. Ma trận liên thuộc có dấu và diễn giải dòng chảy

Nếu mỗi cạnh có hướng, hoặc ta chọn một hướng quy ước cho mỗi cạnh vô hướng, dùng ma trận \(B\):

- \(-1\) tại đầu đi.
- \(+1\) tại đầu đến.
- 0 ở các đỉnh khác.

Chọn hướng cho các cạnh ví dụ là A→B, A→C, B→C, C→D. Ta được

\[
B=
\begin{pmatrix}
-1&-1&0&0\\
1&0&-1&0\\
0&1&1&-1\\
0&0&0&1
\end{pmatrix}.
\]

Tổng mỗi cột bằng 0. Nếu \(f\) là vector lượng chuyển theo từng cạnh, thì

\[
(Bf)_i=\text{tổng đi vào đỉnh }i-\text{tổng đi ra đỉnh }i.
\]

Ví dụ:

\[
f=\begin{pmatrix}2\\1\\2\\3\end{pmatrix}
\quad\Longrightarrow\quad
Bf=\begin{pmatrix}-3\\0\\0\\3\end{pmatrix}.
\]

A có tổng đi ra hơn đi vào 3 đơn vị, D nhận ròng 3 đơn vị; B và C cân bằng. Theo quy ước dấu này, phương trình \(Bf=0\) diễn đạt cân bằng tại mọi đỉnh.

### Khuyên có hướng tạo cột 0

Với khuyên, đầu đi và đầu đến cùng ở một đỉnh, nên đóng góp \(-1\) và \(+1\) triệt tiêu. Cột tương ứng trong ma trận có dấu là cột 0.

Điều đó phù hợp với việc khuyên không làm thay đổi lượng vào trừ lượng ra tại đỉnh, nhưng đồng thời cho thấy ma trận có dấu tự nó không lưu đầy đủ vị trí của khuyên. Nếu cần khôi phục toàn bộ đồ thị, phải giữ thêm danh sách hai đầu mút hoặc dữ liệu cạnh.

Ma trận liên thuộc vô hướng đếm đầu cạnh và ma trận có dấu phục vụ những diễn giải khác nhau; không dùng lẫn công thức tổng hàng hoặc xử lý khuyên của hai loại.

## 10. Tính bao đóng đi đến được trong Java

Thuật toán Warshall cập nhật khả năng đi qua các đỉnh trung gian, dùng phép toán Boolean. Hàm dưới đây trả về quan hệ đi đến được **có cho phép độ dài 0**.

```java
import java.util.Arrays;

public class RelationClosure {
    public static boolean[][] reachable(boolean[][] adjacency) {
        int n = adjacency.length;
        boolean[][] reach = new boolean[n][n];
        for (int i = 0; i < n; i++) {
            if (adjacency[i].length != n) {
                throw new IllegalArgumentException("Adjacency matrix must be square");
            }
            reach[i] = adjacency[i].clone();
            reach[i][i] = true;
        }

        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (reach[i][k]) {
                    for (int j = 0; j < n; j++) {
                        reach[i][j] = reach[i][j] || reach[k][j];
                    }
                }
            }
        }
        return reach;
    }

    public static void main(String[] args) {
        boolean[][] adjacency = {
            {false, true,  false}, // A -> B
            {false, false, true }, // B -> C
            {false, false, false}
        };

        for (boolean[] row : reachable(adjacency)) {
            System.out.println(Arrays.toString(row));
        }
        // [true,  true,  true]
        // [false, true,  true]
        // [false, false, true]
    }
}
```

Sau bước \(k\), các đường đi được phép dùng những đỉnh trung gian đã xét đến \(k\). Mỗi cặp \(i,j\) giữ đường cũ hoặc bổ sung đường ghép từ \(i\) đến \(k\) và từ \(k\) đến \(j\).

Thuật toán dùng \(O(n^3)\) thời gian và \(O(n^2)\) bộ nhớ cho kết quả. Nó trả lời sự tồn tại đường đi, không đếm số hành trình. Với đồ thị thưa và chỉ cần khả năng đi từ một nguồn, một phép duyệt danh sách kề có thể chỉ cần \(O(n+m)\) thời gian.

## 11. Chọn ma trận và phép toán theo câu hỏi

| Câu hỏi | Biểu diễn hoặc thao tác phù hợp |
|---|---|
| Có cạnh trực tiếp từ đỉnh này sang đỉnh kia không? | Một ô ma trận kề Boolean |
| Có bao nhiêu cạnh giữa hai đỉnh? | Ma trận kề lưu bội số |
| Một cạnh cụ thể nối những đỉnh nào? | Cột ma trận liên thuộc hoặc danh sách đầu mút |
| Có bao nhiêu hành trình dài đúng \(r\)? | Lũy thừa số học của ma trận kề đếm cạnh |
| Có tồn tại hành trình dài đúng \(r\)? | Lũy thừa Boolean |
| Có thể đi đến nhau qua số bước bất kỳ không? | Bao đóng phản xạ–bắc cầu nếu cho phép độ dài 0 |
| Tổng lượng vào trừ lượng ra là bao nhiêu? | Ma trận liên thuộc có dấu nhân vector dòng |

Ma trận kề có \(n^2\) ô, ma trận liên thuộc dạng đầy đủ có \(nm\) ô. Danh sách cạnh và danh sách kề thường dùng \(O(n+m)\) không gian cho đồ thị thưa. Ma trận liên thuộc cũng có thể lưu thưa vì mỗi cột chỉ có rất ít phần tử khác 0.

Các số đếm trong lũy thừa ma trận có thể tăng rất nhanh theo độ dài hành trình. Khi cần kết quả chính xác, kiểu dữ liệu số đếm cũng là một phần cần lựa chọn; ma trận Boolean không gặp vấn đề độ lớn vì chỉ giữ sự tồn tại.

## 12. Những nhầm lẫn cần tránh

- Đọc hàng là đầu đến trong khi công thức đang dùng hàng là đầu đi.
- Cho rằng ma trận kề bằng 0 tại một ô nghĩa là không có đường đi giữa hai đỉnh.
- Dùng phép nhân số học nhưng diễn giải kết quả như phép nhân Boolean, hoặc ngược lại.
- Gọi các hành trình được phép lặp đỉnh là đường đi đơn.
- Nhầm ma trận chuyển vị của quan hệ với ma trận nghịch đảo số học.
- Tính bậc vô hướng bằng tổng hàng mà quên khuyên đang được đếm một hay hai lần trên đường chéo.
- Dùng ma trận liên thuộc có dấu để suy vị trí khuyên từ cột 0.
- Quên rằng thứ tự hàng, cột là một phần của dữ liệu biểu diễn.
- Dùng cùng một quy tắc cộng nhân cho ô trọng số, ô số lượng và ô đúng/sai mà không kiểm tra ý nghĩa.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Đọc bậc từ ma trận

Với ma trận kề của đồ thị đơn vô hướng trong ví dụ chính, hãy tính bậc C và số cạnh.

**Lời giải:** hàng C là \((1,1,0,1)\), nên \(\deg(C)=3\). Tổng toàn ma trận là 8, nên số cạnh là \(8/2=4\).

### Bài 2. Hành trình dài hai

Trong ví dụ, vì sao \((M^2)_{AD}=1\) còn \(M_{AD}=0\)?

**Lời giải:** không có cạnh trực tiếp A–D, nhưng có một đỉnh trung gian C tạo hành trình A–C–D. Hai ô trả lời hai độ dài khác nhau.

### Bài 3. Đếm khác với tồn tại

Có hai đỉnh trung gian cùng tạo được hành trình dài hai từ u đến v, mỗi bước có đúng một cạnh. Kết quả tích số học và tích Boolean tại ô u, v là gì?

**Lời giải:** tích số học bằng 2; tích Boolean bằng đúng, hay 1. Một bên giữ số lượng, bên kia chỉ giữ sự tồn tại.

### Bài 4. Nhận diện ma trận liên thuộc

Một ma trận liên thuộc vô hướng đếm đầu cạnh có một cột chứa giá trị 2 tại hàng v, các ô khác bằng 0. Cột đó biểu diễn gì?

**Lời giải:** một khuyên tại v. Nó là một cạnh nhưng có hai đầu cùng liên thuộc với v, đóng góp 2 vào bậc.

### Bài 5. Quan hệ phản xạ và đối xứng

Cho ma trận Boolean

\[
R=\begin{pmatrix}1&1&0\\1&1&0\\0&0&1\end{pmatrix}.
\]

Quan hệ có phản xạ, đối xứng và bắc cầu không? Các lớp tương đương là gì?

**Lời giải:** đường chéo đều bằng 1 nên phản xạ; ma trận đối xứng; hai khối \(\{1,2\}\) và \(\{3\}\) đều chứa đầy đủ các cặp bên trong và không có cặp nối hai khối, nên bắc cầu. Các lớp tương đương là \(\{1,2\}\), \(\{3\}\).

### Bài 6. Cột 0 trong ma trận có dấu

Vì sao một khuyên có hướng tạo cột 0, và từ cột đó có suy được khuyên nằm ở đỉnh nào không?

**Lời giải:** đầu đi và đầu đến cùng hàng nên \(-1+1=0\). Cột 0 không chỉ ra hàng nào đã bị triệt tiêu, vì vậy cần dữ liệu đầu mút bổ sung để biết vị trí khuyên.

Ma trận giúp chuyển cấu trúc đồ thị thành phép tính, nhưng ý nghĩa đến từ cách gắn hàng, cột và phép toán với đối tượng. Khi phân biệt rõ đỉnh–đỉnh, đỉnh–cạnh, số lượng và sự tồn tại, ta có thể dùng cùng ngôn ngữ ma trận để lập luận về quan hệ, hành trình và cân bằng trên mạng.
