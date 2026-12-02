# Đồ thị con, đồ thị cảm sinh và đồ thị bù

Từ một đồ thị ban đầu, ta có thể giữ lại một phần đỉnh và cạnh, giữ nguyên mọi quan hệ giữa các đỉnh đã chọn, hoặc đổi quan hệ kề thành không kề. Ba thao tác đó lần lượt dẫn đến **đồ thị con**, **đồ thị cảm sinh** và **đồ thị bù**.

Trong chương **Lý thuyết đồ thị**, bài này làm rõ các định nghĩa bằng tập hợp, chỉ ra những trường hợp dễ nhầm và liên hệ với việc lọc dữ liệu, kiểm tra quan hệ cũng như biến đổi bài toán. Sự khác nhau quan trọng nhất là: khi đã chọn đỉnh, ta còn được tự chọn cạnh hay bắt buộc giữ toàn bộ cạnh sẵn có giữa chúng?

## 1. Quy ước của bài

Xét đồ thị hữu hạn, đơn, vô hướng:

\[
G=(V,E).
\]

Mỗi cạnh là một tập hai đỉnh khác nhau; không có khuyên và không có cạnh song song. Ký hiệu:

\[
\binom V2=\{\{u,v\}:u,v\in V,\ u\ne v\}.
\]

Đây là tập mọi cạnh có thể có trên tập đỉnh \(V\), và:

\[
E\subseteq\binom V2.
\]

Nếu \(|V|=n\), có \(\binom n2\) cặp đỉnh khác nhau. Tập các cặp này là không gian nền để định nghĩa đồ thị bù.

Các định nghĩa có thể mở rộng sang đồ thị có hướng, nhưng phải thay cặp không thứ tự bằng cặp có thứ tự và nói rõ quy ước về khuyên. Các ví dụ chính dưới đây dùng đúng mô hình đơn vô hướng.

## 2. Một đồ thị dùng xuyên suốt

Cho:

\[
V=\{A,B,C,D,E\},
\]

\[
E=\{AB,AC,BC,CD,DE\}.
\]

Ở đây \(AB\) viết tắt cho cạnh không thứ tự \(\{A,B\}\).

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    C --- D
    D --- E
```

Đồ thị gồm tam giác A–B–C và một nhánh C–D–E. Có 5 đỉnh và 5 cạnh.

Ta sẽ luôn chỉ rõ tập đỉnh và tập cạnh của mỗi đồ thị mới. Chỉ viết danh sách cạnh có thể bỏ mất thông tin về những đỉnh cô lập vẫn được giữ lại.

## 3. Đồ thị con

### 3.1. Định nghĩa

Đồ thị \(H=(V_H,E_H)\) là đồ thị con của \(G\), ký hiệu \(H\subseteq G\), nếu:

\[
V_H\subseteq V,
\]

và:

\[
E_H\subseteq E\cap\binom{V_H}{2}.
\]

Điều kiện thứ hai nói đồng thời hai việc:

- Mọi cạnh của H đã có trong G.
- Cả hai đầu mút của mỗi cạnh được giữ đều nằm trong tập đỉnh của H.

Không được giữ cạnh AB nhưng loại đỉnh B khỏi \(V_H\).

### 3.2. Ví dụ

Chọn:

\[
V_H=\{A,B,C,D\},
\qquad
E_H=\{AB,CD\}.
\]

Đây là đồ thị con của G. Ta đã loại đỉnh E và chủ động bỏ các cạnh AC, BC dù cả hai đầu mút của chúng vẫn được giữ.

```mermaid
graph LR
    A --- B
    C --- D
```

Việc bỏ cạnh giữa những đỉnh còn lại được phép trong khái niệm đồ thị con thông thường.

### 3.3. Đồ thị con bao trùm

Nếu:

\[
V_H=V,
\]

thì H là một đồ thị con bao trùm của G. Chỉ các cạnh có thể bị loại.

Ví dụ:

\[
V_H=\{A,B,C,D,E\},
\qquad
E_H=\{AB,BC,CD,DE\}.
\]

Đồ thị này giữ toàn bộ đỉnh và bỏ cạnh AC.

“Bao trùm” nói về việc giữ toàn bộ đỉnh, không tự bảo đảm tính liên thông. Đồ thị giữ toàn bộ đỉnh nhưng không giữ cạnh nào cũng là một đồ thị con bao trùm.

## 4. Đồ thị cảm sinh theo tập đỉnh

### 4.1. Định nghĩa

Với \(S\subseteq V\), đồ thị cảm sinh của G trên S được ký hiệu:

\[
\boxed{G[S]=(S,E[S]),}
\]

trong đó:

\[
\boxed{E[S]=E\cap\binom S2.}
\]

Nói cách khác, chọn các đỉnh trong S rồi giữ **mọi cạnh của G có cả hai đầu mút trong S**.

Khác với đồ thị con thông thường, khi đã cố định S, ta không còn quyền tự bỏ thêm cạnh giữa các đỉnh trong S. Đồ thị \(G[S]\) được xác định duy nhất.

### 4.2. Ví dụ

Chọn:

\[
S=\{A,B,C,D\}.
\]

Trong G, các cạnh có cả hai đầu trong S là AB, AC, BC và CD. Do đó:

\[
G[S]=(\{A,B,C,D\},\{AB,AC,BC,CD\}).
\]

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    C --- D
```

Đồ thị H ở phần trước có cùng tập đỉnh S nhưng chỉ có cạnh AB, CD. Vì H bỏ AC và BC nên H là đồ thị con, nhưng **không phải đồ thị cảm sinh của G trên S**.

### 4.3. Cách kiểm tra

Để kiểm tra \(H=G[V_H]\), với mọi cặp đỉnh khác nhau \(u,v\in V_H\), cần có:

\[
\{u,v\}\in E_H
\quad\Longleftrightarrow\quad
\{u,v\}\in E.
\]

Đồ thị cảm sinh giữ cả thông tin kề và không kề giữa các đỉnh đã chọn. Nó không chỉ yêu cầu “các cạnh của H đều có trong G”. Điều kiện đó mới đủ cho đồ thị con thông thường.

## 5. Xóa đỉnh, xóa cạnh và cảm sinh theo cạnh

### 5.1. Xóa đỉnh

Xóa một tập đỉnh \(T\subseteq V\) thường được hiểu là lấy:

\[
G-T=G[V\setminus T].
\]

Mọi cạnh có ít nhất một đầu mút bị xóa đều phải bị loại. Các cạnh giữa những đỉnh còn lại được giữ nguyên.

Ví dụ, xóa đỉnh D khỏi đồ thị mẫu:

\[
V'=\{A,B,C,E\},
\qquad
E'=\{AB,AC,BC\}.
\]

Đỉnh E vẫn tồn tại nhưng trở thành đỉnh cô lập. Xóa D không có nghĩa tự động xóa mọi đỉnh từng nối với D.

### 5.2. Xóa cạnh

Với \(F\subseteq E\), phép xóa cạnh là:

\[
G-F=(V,E\setminus F).
\]

Tập đỉnh được giữ nguyên. Một số đỉnh có thể trở thành cô lập.

Vì vậy, “xóa một đỉnh và các cạnh kề” khác “chỉ xóa các cạnh kề với đỉnh đó”: thao tác thứ hai vẫn giữ đỉnh ban đầu dưới dạng cô lập.

### 5.3. Đồ thị cảm sinh theo tập cạnh

Nếu chọn \(F\subseteq E\), có thể lập đồ thị gồm các cạnh trong F và đúng các đỉnh là đầu mút của chúng:

\[
G_F=(V_F,F),
\qquad
V_F=\bigcup_{e\in F}e.
\]

Đây thường được gọi là đồ thị cảm sinh theo cạnh. Bài này dùng ký hiệu \(G_F\) để phân biệt với \(G[S]\), vốn cảm sinh theo đỉnh.

Ví dụ, với:

\[
F=\{AB,DE\},
\]

ta được:

\[
V_F=\{A,B,D,E\}.
\]

Đỉnh C không thuộc \(V_F\). Các cạnh khác như AD không được thêm, dù hai đầu mút có thể nằm trong \(V_F\), và các cạnh AC, BC, CD không thuộc F nên cũng không được giữ.

Theo định nghĩa này, nếu \(F=\varnothing\) thì \(V_F=\varnothing\). Một đồ thị giữ toàn bộ V và không có cạnh là một đồ thị con bao trùm khác, không phải cùng đối tượng với đồ thị không có đỉnh.

## 6. So sánh các thao tác giữ lại

| Loại đồ thị | Tập đỉnh | Tập cạnh | Còn quyền tự chọn cạnh? |
|---|---|---|---|
| Đồ thị con thông thường | Một tập con của V | Một tập cạnh hợp lệ của G trên các đỉnh đó | Có |
| Đồ thị con bao trùm | Toàn bộ V | Một tập con của E | Có |
| Cảm sinh theo đỉnh S | Đúng S | Mọi cạnh của G có hai đầu trong S | Không |
| Cảm sinh theo cạnh F | Các đầu mút của F | Đúng F | Đã được cố định bởi F |

Một đồ thị con có thể đồng thời là cảm sinh hoặc bao trùm. Chẳng hạn, \(G[V]=G\) vừa cảm sinh vừa bao trùm. Tuy nhiên, một đồ thị con bao trùm bị bỏ cạnh thường không còn là đồ thị cảm sinh của G trên V.

## 7. Đồ thị bù

### 7.1. Định nghĩa

Đồ thị bù của G được ký hiệu \(\overline G\) và có cùng tập đỉnh:

\[
\boxed{\overline G=(V,\overline E),}
\]

với:

\[
\boxed{\overline E=\binom V2\setminus E.}
\]

Với mỗi cặp đỉnh khác nhau:

\[
\{u,v\}\in\overline E
\quad\Longleftrightarrow\quad
\{u,v\}\notin E.
\]

Đồ thị bù biến mỗi cặp không kề thành kề, và mỗi cặp kề thành không kề. Nó không tạo đỉnh mới và không thêm khuyên.

Từ “bù” luôn gắn với một tập nền. Ở đây tập nền là mọi cặp đỉnh khác nhau trong V, không phải một tập cạnh vô hạn không xác định.

### 7.2. Ví dụ

Đồ thị mẫu có 5 đỉnh nên có:

\[
\binom52=10
\]

cặp đỉnh có thể làm cạnh. Năm cạnh ban đầu là:

\[
AB,AC,BC,CD,DE.
\]

Năm cạnh của đồ thị bù là:

\[
AD,AE,BD,BE,CE.
\]

```mermaid
graph LR
    A --- D
    A --- E
    B --- D
    B --- E
    C --- E
```

AB không thuộc đồ thị bù vì nó đã thuộc G. AD thuộc đồ thị bù vì hai đỉnh này không kề trong G.

### 7.3. Các trường hợp đặc biệt

Gọi \(K_n\) là đồ thị đầy đủ trên n đỉnh, trong đó mọi cặp đỉnh khác nhau đều có cạnh. Khi đó:

\[
\overline{K_n}
=\text{đồ thị không có cạnh trên cùng n đỉnh}.
\]

Ngược lại, bù của đồ thị không có cạnh trên n đỉnh là \(K_n\).

Một đồ thị không có cạnh vẫn có thể có nhiều đỉnh. Không nên tự đồng nhất nó với đồ thị không có đỉnh.

## 8. Các hệ thức cơ bản của phép bù

### 8.1. Lấy bù hai lần

Vì bù được lấy trong cùng tập nền \(\binom V2\):

\[
\boxed{\overline{\overline G}=G.}
\]

Mỗi cặp đỉnh được đổi trạng thái hai lần nên trở về trạng thái ban đầu.

### 8.2. Tổng số cạnh

Mỗi cặp đỉnh khác nhau thuộc đúng một trong G và \(\overline G\). Do đó:

\[
\boxed{|E(G)|+|E(\overline G)|=\binom n2.}
\]

Nếu G có m cạnh:

\[
|E(\overline G)|=\frac{n(n-1)}2-m.
\]

Với đồ thị mẫu, \(10-5=5\) cạnh bù.

### 8.3. Bậc của từng đỉnh

Với một đỉnh \(v\), có đúng \(n-1\) đỉnh khác. Mỗi đỉnh khác kề với v trong đúng một trong hai đồ thị, nên:

\[
\boxed{\deg_G(v)+\deg_{\overline G}(v)=n-1.}
\]

Ở ví dụ n = 5:

| Đỉnh | Bậc trong G | Bậc trong đồ thị bù | Tổng |
|---|---:|---:|---:|
| A | 2 | 2 | 4 |
| B | 2 | 2 | 4 |
| C | 3 | 1 | 4 |
| D | 2 | 2 | 4 |
| E | 1 | 3 | 4 |

Đỉnh cô lập của G trở thành đỉnh kề với mọi đỉnh khác trong đồ thị bù. Ngược lại, đỉnh kề với mọi đỉnh khác trở thành cô lập sau phép bù.

## 9. Cảm sinh và bù tương thích như thế nào?

Với mọi \(S\subseteq V\):

\[
\boxed{\overline{G[S]}=\overline G[S].}
\]

Bù ở vế trái được lấy trên tập đỉnh S. Vế phải là đồ thị cảm sinh của \(\overline G\) trên S.

### 9.1. Chứng minh

Hai vế có cùng tập đỉnh S. Với mọi \(u,v\in S\), \(u\ne v\):

\[
\{u,v\}\in E(\overline{G[S]})
\]

khi và chỉ khi \(\{u,v\}\) không là cạnh của \(G[S]\), tương đương nó không là cạnh của G. Điều đó tương đương \(\{u,v\}\) là cạnh của \(\overline G\), và vì hai đầu thuộc S, nó thuộc \(\overline G[S]\).

### 9.2. Ví dụ

Với \(S=\{A,B,C,D\}\), đồ thị \(G[S]\) có các cạnh AB, AC, BC, CD. Trong 6 cặp đỉnh trên S, hai cặp còn lại là AD, BD.

Do đó cả hai vế đều có tập cạnh:

\[
\{AD,BD\}.
\]

Đỉnh C vẫn được giữ nhưng trở thành cô lập trong đồ thị này.

### 9.3. Bù đảo chiều bao hàm cạnh trên cùng tập đỉnh

Nếu H và K có cùng tập đỉnh S và:

\[
E(H)\subseteq E(K),
\]

thì:

\[
E(\overline K)\subseteq E(\overline H).
\]

Giữ nhiều cạnh hơn trước phép bù thì còn ít cạnh hơn sau phép bù.

Điều kiện cùng tập đỉnh rất quan trọng. Nếu hai đồ thị có tập đỉnh khác nhau, các phép bù được lấy trong các tập nền khác nhau, nên không được suy ra một quan hệ bao hàm đồ thị ngược chiều một cách máy móc.

## 10. Clique và tập độc lập qua phép bù

Một tập đỉnh S là **clique** của G nếu mọi cặp đỉnh khác nhau trong S đều kề nhau. Tương đương \(G[S]\) là đồ thị đầy đủ.

Một tập đỉnh S là **tập độc lập** của G nếu không có cạnh nào giữa các đỉnh của S. Tương đương \(G[S]\) không có cạnh.

Theo định nghĩa đồ thị bù:

\[
\boxed{S\text{ độc lập trong G}
\Longleftrightarrow
S\text{ là clique trong }\overline G.}
\]

Đồng thời:

\[
S\text{ là clique trong G}
\Longleftrightarrow
S\text{ độc lập trong }\overline G.
\]

Ví dụ, trong đồ thị mẫu, A và D không kề nhau. Vì vậy \(\{A,D\}\) là một tập độc lập của G và là một clique hai đỉnh trong \(\overline G\).

Đây là một phép chuyển đổi bài toán giữ nguyên tập đỉnh đang xét. Nó giúp liên hệ hai khái niệm, nhưng không tự bảo đảm rằng việc tìm nghiệm lớn nhất trở nên dễ hơn về mặt tính toán.

## 11. Những tính chất có và không được bảo toàn

### 11.1. Đồ thị con không được tự tạo cạnh mới

Mọi cạnh, chu trình hoặc đường đi xuất hiện trong một đồ thị con cũng có mặt trong đồ thị gốc, với cùng các đỉnh và cạnh đó.

Do đó, nếu G không có chu trình thì mọi đồ thị con của G cũng không có chu trình.

Ngược lại, từ một đường đi tồn tại trong G không thể kết luận nó vẫn tồn tại sau khi xóa đỉnh hoặc cạnh.

### 11.2. Cảm sinh không bảo toàn tính liên thông

Đồ thị G có thể liên thông nhưng \(G[S]\) không liên thông. Ví dụ, đồ thị mẫu liên thông, còn với \(S=\{A,D\}\), đồ thị cảm sinh gồm hai đỉnh không có cạnh.

Giữ đầy đủ các cạnh giữa những đỉnh đã chọn không bảo đảm giữ các đỉnh trung gian cần thiết để nối chúng.

### 11.3. Nếu G không liên thông thì đồ thị bù liên thông

Giả sử \(n\ge2\) và G không liên thông.

- Hai đỉnh ở hai thành phần liên thông khác nhau không kề trong G, nên kề trong \(\overline G\).
- Với hai đỉnh ở cùng một thành phần của G, chọn một đỉnh ở thành phần khác. Trong \(\overline G\), đỉnh được chọn nối với cả hai, tạo đường đi dài hai cạnh.

Vậy mọi cặp đỉnh đều được nối trong \(\overline G\).

Chiều đảo không đúng: \(\overline G\) liên thông không bắt buộc G không liên thông. Chẳng hạn, đường bốn đỉnh có các cạnh:

\[
12,23,34
\]

và đồ thị bù có các cạnh:

\[
13,14,24.
\]

Cả hai đều liên thông.

## 12. Đếm các lựa chọn đồ thị con

Với một tập đỉnh S cố định, đặt \(m_S=|E[S]|\).

- Chỉ có đúng một đồ thị cảm sinh \(G[S]\).
- Có \(2^{m_S}\) đồ thị con có đúng tập đỉnh S, vì mỗi cạnh trong \(E[S]\) được giữ hoặc bỏ độc lập.

Với toàn bộ tập V, có:

\[
2^{|E|}
\]

đồ thị con bao trùm.

Có \(2^{|V|}\) đồ thị cảm sinh theo tập đỉnh nếu tính cả S rỗng và phân biệt các đỉnh theo danh tính ban đầu. Hai tập đỉnh khác nhau được tính là hai đồ thị khác nhau, dù hai đồ thị có thể đẳng cấu.

Tổng số đồ thị con, khi phân biệt cả tập đỉnh và tập cạnh, là:

\[
\sum_{S\subseteq V}2^{|E[S]|}.
\]

Không được chọn tùy ý tập đỉnh rồi chọn độc lập một tập con của toàn bộ E, vì có thể chọn cạnh có đầu mút đã bị loại.

## 13. Biểu diễn bằng ma trận và ví dụ Java

Giả sử G được lưu bằng ma trận kề Boolean đối xứng, đường chéo đều là `false`.

### 13.1. Đồ thị cảm sinh

Nếu các đỉnh chọn theo danh sách:

\[
S=(v_0,v_1,\ldots,v_{s-1}),
\]

thì ma trận của đồ thị cảm sinh là:

\[
M'_{ij}=M_{v_i,v_j}.
\]

Đây là thao tác lấy cùng tập chỉ số cho cả hàng và cột. Cần giữ ánh xạ từ chỉ số mới về đỉnh cũ nếu sau này muốn diễn giải kết quả theo nhãn ban đầu.

### 13.2. Đồ thị bù

Với \(i\ne j\):

\[
\overline M_{ij}=1-M_{ij},
\]

còn:

\[
\overline M_{ii}=0.
\]

Không được lật mọi ô, kể cả đường chéo, vì thao tác đó sẽ thêm khuyên.

### 13.3. Mã minh họa

Các phương thức sau giả định đầu vào hợp lệ: ma trận vuông, đối xứng, không có khuyên; các chỉ số đỉnh được chọn khác nhau và nằm trong miền ma trận.

```java
public final class GraphOperations {
    public static boolean[][] induced(boolean[][] graph, int[] selected) {
        int size = selected.length;
        boolean[][] result = new boolean[size][size];
        for (int i = 0; i < size; i++) {
            for (int j = 0; j < size; j++) {
                result[i][j] = graph[selected[i]][selected[j]];
            }
        }
        return result;
    }

    public static boolean[][] complement(boolean[][] graph) {
        int n = graph.length;
        boolean[][] result = new boolean[n][n];
        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                boolean present = !graph[i][j];
                result[i][j] = present;
                result[j][i] = present;
            }
        }
        return result;
    }
}
```

Tạo ma trận cảm sinh trên s đỉnh cần \(O(s^2)\) thao tác và ô nhớ. Tạo ma trận bù trên n đỉnh cần \(O(n^2)\) thao tác và ô nhớ.

Nếu G rất thưa, đồ thị bù có thể rất dày. Vì vậy, việc xuất mọi cạnh bù trong trường hợp xấu nhất đã đòi hỏi số lượng bản ghi cỡ \(n^2\), dù danh sách cạnh ban đầu ngắn.

## 14. Giới hạn khi mở rộng mô hình

### 14.1. Đồ thị có hướng

Nếu không cho khuyên, bù của đồ thị có hướng được lấy trong tập:

\[
\{(u,v)\in V\times V:u\ne v\}.
\]

Mỗi chiều được xét riêng. Thiếu cạnh \(u\to v\) thì bù có cạnh đó, bất kể cạnh \(v\to u\) có tồn tại trong đồ thị ban đầu hay không.

Đồ thị cảm sinh theo S vẫn giữ mọi cạnh có hướng mà cả đầu xuất phát và đầu kết thúc đều thuộc S.

### 14.2. Đồ thị có trọng số

Đồ thị con và cảm sinh thường kế thừa trọng số của những cạnh được giữ.

Với đồ thị bù, các cạnh mới vốn không có trong G nên không có sẵn trọng số để kế thừa. Nếu cần một đồ thị bù có trọng số, phải định nghĩa quy tắc gán trọng số mới. Không có một quy tắc duy nhất tự động suy ra từ khái niệm bù đơn thuần.

### 14.3. Khuyên và cạnh song song

Công thức \(\binom n2\), hệ thức bậc \(n-1\) và phép bù bằng lật trạng thái kề được nêu cho đồ thị đơn vô hướng không có khuyên. Với mô hình khác, phải xác định lại tập các cạnh có thể có và ý nghĩa của phép bù.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Mọi đồ thị con đều là cảm sinh | Cảm sinh phải giữ tất cả cạnh giữa các đỉnh được chọn |
| Chọn cạnh mà quên giữ đầu mút | Kiểm tra mọi cạnh đều nằm trong \(\binom{V_H}{2}\) |
| Xóa cạnh rồi tự xóa mọi đỉnh cô lập | Phép xóa cạnh thông thường giữ nguyên tập đỉnh |
| Bù nghĩa là đảo chiều cạnh | Đảo chiều thuộc mô hình có hướng; bù là đổi trạng thái tồn tại cạnh |
| Bù tạo thêm đỉnh ngoài đồ thị | Đồ thị bù có cùng tập đỉnh |
| Lật cả đường chéo ma trận | Đồ thị bù đơn không có khuyên |
| Lấy bù mà không xác định tập nền | Nêu rõ tập đỉnh và loại cặp cạnh có thể có |
| Cho rằng cảm sinh của đồ thị liên thông luôn liên thông | Đỉnh trung gian cần thiết có thể đã bị loại |
| Tự gán trọng số cho các cạnh bù bằng trọng số cũ | Cạnh bù cần một quy tắc trọng số riêng nếu bài toán yêu cầu |

## 16. Bài tập tự luyện có lời giải

### Bài 1. Kiểm tra cảm sinh

Cho G có các đỉnh \(1,2,3\) và các cạnh \(12,23,13\). Đồ thị H giữ cả ba đỉnh nhưng chỉ có \(12,23\) có phải đồ thị cảm sinh của G không?

**Lời giải:** H là đồ thị con bao trùm nhưng không phải đồ thị cảm sinh của G trên ba đỉnh, vì đã bỏ cạnh 13 trong khi vẫn giữ cả hai đầu mút.

### Bài 2. Đếm cạnh bù

Một đồ thị đơn vô hướng có 7 đỉnh và 9 cạnh. Đồ thị bù có bao nhiêu cạnh?

**Lời giải:**

\[
\binom72-9=21-9=12.
\]

### Bài 3. Bậc trong đồ thị bù

Một đỉnh có bậc 3 trong đồ thị đơn vô hướng 8 đỉnh. Bậc của nó trong đồ thị bù là bao nhiêu?

**Lời giải:**

\[
8-1-3=4.
\]

### Bài 4. Xóa đỉnh và xóa cạnh

Đồ thị có các đỉnh \(A,B,C\) và các cạnh AB, BC. Xóa hai cạnh AB, BC khác gì với xóa đỉnh B?

**Lời giải:** xóa hai cạnh giữ lại ba đỉnh A, B, C, tất cả cô lập. Xóa B chỉ giữ A, C, cũng không có cạnh. Hai kết quả khác tập đỉnh nên là hai đồ thị khác nhau.

### Bài 5. Clique qua phép bù

Nếu S là một tập độc lập gồm 4 đỉnh trong G, đồ thị \(\overline G[S]\) có bao nhiêu cạnh?

**Lời giải:** mọi cặp đỉnh trong S không kề trong G nên đều kề trong đồ thị bù. Đó là \(K_4\), có:

\[
\binom42=6
\]

cạnh.

### Bài 6. Đếm đồ thị con trên một tập đỉnh cố định

Biết \(G[S]\) có 4 cạnh. Có bao nhiêu đồ thị con của G có đúng tập đỉnh S? Có bao nhiêu đồ thị cảm sinh của G có đúng tập đỉnh S?

**Lời giải:** có \(2^4=16\) đồ thị con trên S vì chọn giữ hoặc bỏ từng cạnh. Chỉ có một đồ thị cảm sinh trên S, là chính \(G[S]\).

## 17. Các ý cần ghi nhớ

- Đồ thị con được chọn cả đỉnh lẫn cạnh, nhưng cạnh được giữ phải có đủ hai đầu mút.
- Đồ thị cảm sinh \(G[S]\) giữ đúng S và mọi cạnh ban đầu giữa các đỉnh trong S.
- Xóa đỉnh tạo đồ thị cảm sinh trên phần còn lại; xóa cạnh thông thường giữ nguyên tập đỉnh.
- Đồ thị bù giữ nguyên tập đỉnh và lấy các cạnh còn thiếu trong mọi cặp đỉnh khác nhau.
- \(\overline{\overline G}=G\), số cạnh hai đồ thị cộng thành \(\binom n2\), và bậc mỗi đỉnh cộng thành \(n-1\).
- Phép bù tương thích với cảm sinh trên cùng tập đỉnh: \(\overline{G[S]}=\overline G[S]\).
- Clique và tập độc lập đổi vai trò qua phép bù; mọi kết luận vẫn phải tôn trọng đúng tập nền và mô hình đồ thị.