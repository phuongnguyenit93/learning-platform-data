# Bao đóng phản xạ, đối xứng và bắc cầu

Một quan hệ có thể thiếu những cặp cần thiết để thỏa một tính chất. Chẳng hạn, đồ thị có cạnh $1\to2$ và $2\to3$ nhưng chưa có cặp $1\to3$ trong quan hệ đang lưu. Nếu muốn quan hệ biểu diễn cả khả năng đi qua nhiều bước, ta cần bổ sung cặp đó.

**Bao đóng** cung cấp cách bổ sung có kiểm soát: giữ mọi cặp ban đầu, thêm những cặp bắt buộc và thu được quan hệ nhỏ nhất có tính chất yêu cầu.

Bài học trình bày bao đóng phản xạ, đối xứng và bắc cầu trên một tập nền cố định, cùng cách tính và ý nghĩa của chúng trong đồ thị, truy vấn quan hệ và mô hình dữ liệu.

## 1. Bao đóng là quan hệ nhỏ nhất theo bao hàm

Cho tập $A$ và quan hệ:

$$
R\subseteq A\times A.
$$

Một bao đóng của $R$ đối với tính chất đang xét phải đáp ứng:

1. **Chứa quan hệ ban đầu:** $R\subseteq C$.
2. **Có tính chất yêu cầu:** chẳng hạn $C$ phản xạ, đối xứng hoặc bắc cầu.
3. **Nhỏ nhất theo bao hàm:** nếu $S$ cũng chứa $R$ và có tính chất đó, thì $C\subseteq S$.

Điều kiện thứ ba loại việc thêm những cặp không cần thiết. Bao đóng không chỉ là một quan hệ lớn hơn nào đó có tính chất mong muốn.

Nếu có hai quan hệ cùng đáp ứng điều kiện nhỏ nhất, mỗi quan hệ phải là tập con của quan hệ kia, nên chúng bằng nhau. Vì vậy bao đóng, khi được xác định như trên, là duy nhất.

Tập nền $A$ phải được giữ rõ. Đặc biệt, bao đóng phản xạ cần biết cả những phần tử chưa xuất hiện trong bất kỳ cặp nào của $R$.

## 2. Ví dụ xuyên suốt

Cho:

$$
A=\{1,2,3,4\},
$$

$$
R=\{(1,2),(2,3)\}.
$$

Có thể đọc đồ thị quan hệ là:

```text
1 -> 2 -> 3       4
```

Phần tử 4 vẫn thuộc tập nền, dù không có cạnh nào gắn với nó.

Ba loại bao đóng sẽ thêm các cặp vì những lý do khác nhau:

- Phản xạ thêm liên hệ của mỗi phần tử với chính nó.
- Đối xứng thêm chiều ngược của từng liên hệ.
- Bắc cầu thêm liên hệ suy ra từ các chuỗi nhiều bước.

Không nên coi ba cách bổ sung này là cùng một thao tác.

## 3. Bao đóng phản xạ

Quan hệ phản xạ trên $A$ phải chứa mọi cặp $(a,a)$ với $a\in A$.

Đặt quan hệ đường chéo:

$$
\Delta_A=\{(a,a)\mid a\in A\}.
$$

Bao đóng phản xạ của $R$ là:

$$
Ref(R)=R\cup\Delta_A.
$$

### 3.1. Tính trên ví dụ

Với $A=\{1,2,3,4\}$:

$$
\Delta_A=\{(1,1),(2,2),(3,3),(4,4)\}.
$$

Do đó:

$$
Ref(R)=\{(1,2),(2,3),(1,1),(2,2),(3,3),(4,4)\}.
$$

Phải thêm cả $(4,4)$ dù phần tử 4 không xuất hiện trong $R$.

Nếu một cặp đường chéo đã có sẵn, phép hợp chỉ giữ nó một lần. Không có khái niệm thêm trùng một phần tử vào quan hệ tập hợp.

### 3.2. Vì sao đây là bao đóng nhỏ nhất?

- Nó chứa $R$ theo định nghĩa phép hợp.
- Nó phản xạ vì chứa toàn bộ $\Delta_A$.
- Mọi quan hệ phản xạ $S$ trên $A$ đều phải chứa $\Delta_A$. Nếu $S$ còn chứa $R$, thì $R\cup\Delta_A\subseteq S$.

Vậy công thức đáp ứng đủ ba điều kiện của bao đóng.

## 4. Bao đóng đối xứng

Quan hệ đảo của $R$ là:

$$
R^{-1}=\{(b,a)\mid(a,b)\in R\}.
$$

Bao đóng đối xứng:

$$
Sym(R)=R\cup R^{-1}.
$$

Nó bổ sung cặp ngược của mỗi cặp ban đầu.

### 4.1. Tính trên ví dụ

Ta có:

$$
R^{-1}=\{(2,1),(3,2)\}.
$$

Vậy:

$$
Sym(R)=\{(1,2),(2,1),(2,3),(3,2)\}.
$$

Bao đóng đối xứng không tự thêm cặp đường chéo hoặc cặp $(1,3)$. Những cặp đó chưa bị yêu cầu bởi tính đối xứng.

### 4.2. Vì sao đây là bao đóng nhỏ nhất?

Nếu $(a,b)$ thuộc $R$, cặp đảo $(b,a)$ thuộc $R^{-1}$. Nếu $(a,b)$ thuộc $R^{-1}$, cặp đảo của nó thuộc $R$. Vì vậy hợp của hai quan hệ là đối xứng.

Bất kỳ quan hệ đối xứng $S$ nào chứa $R$ đều phải chứa cặp ngược của mọi cặp trong $R$, tức phải chứa cả $R^{-1}$. Do đó:

$$
R\cup R^{-1}\subseteq S.
$$

Vậy đây là quan hệ đối xứng nhỏ nhất chứa $R$.

## 5. Bao đóng bắc cầu và đường đi có độ dài dương

Quan hệ $C$ bắc cầu nếu:

$$
\forall a,b,c\in A:\quad
(aCb\land bCc)\rightarrow aCc.
$$

Để tạo bao đóng bắc cầu, không chỉ xét các cặp ban đầu theo từng bước rời rạc. Một cặp vừa được suy ra có thể tiếp tục kết hợp với các cặp khác để buộc thêm cặp mới.

### 5.1. Các lũy thừa quan hệ

Đặt:

$$
R^1=R.
$$

Với $k\ge1$, định nghĩa:

$$
R^{k+1}
=\{(a,c)\mid\exists b\in A:\ (a,b)\in R^k\land(b,c)\in R\}.
$$

Như vậy $(a,c)\in R^k$ khi có một dãy đúng $k$ cạnh của $R$ đi từ $a$ đến $c$. Các đỉnh trong dãy được phép lặp.

Bao đóng bắc cầu được ký hiệu:

$$
R^+=\bigcup_{k\ge1}R^k.
$$

Nó chứa cặp $(a,b)$ khi đi được từ $a$ đến $b$ bằng **ít nhất một bước** của quan hệ ban đầu.

### 5.2. Tính trên ví dụ

Với $R=\{(1,2),(2,3)\}$:

$$
R^1=\{(1,2),(2,3)\},
$$

$$
R^2=\{(1,3)\}.
$$

Không có chuỗi dài hơn vì 3 không có cạnh đi ra. Do đó:

$$
R^+=\{(1,2),(2,3),(1,3)\}.
$$

Không có cặp $(4,4)$, và cũng không có cặp $(1,1)$. Đường đi 0 bước chưa được tính vào $R^+$.

### 5.3. Vì sao R cộng bắc cầu?

Giả sử $(a,b)\in R^+$ và $(b,c)\in R^+$. Có một chuỗi dương số bước từ $a$ đến $b$ và một chuỗi dương số bước từ $b$ đến $c$.

Ghép hai chuỗi tạo một chuỗi dương số bước từ $a$ đến $c$. Vì vậy $(a,c)\in R^+$.

Ngoài ra, $R\subseteq R^+$ vì các chuỗi một bước được lấy vào hợp.

### 5.4. Vì sao đây là quan hệ nhỏ nhất?

Cho $S$ là một quan hệ bắc cầu chứa $R$.

- Mọi chuỗi một bước của $R$ có hai đầu liên hệ trong $S$ vì $R\subseteq S$.
- Nếu hai đầu của một chuỗi $k$ bước đã liên hệ trong $S$, ghép thêm một cạnh của $R$ rồi dùng tính bắc cầu của $S$ cho kết luận ở chuỗi $k+1$ bước.

Theo quy nạp trên độ dài chuỗi, mọi cặp trong mọi $R^k$ đều thuộc $S$. Vậy:

$$
R^+\subseteq S.
$$

Bao đóng bắc cầu được xác định bởi các chuỗi của quan hệ gốc, không phải bởi việc thêm tùy ý những cạnh có vẻ hữu ích.

## 6. R cộng và R sao khác nhau ở đường đi 0 bước

Đặt:

$$
R^0=\Delta_A.
$$

Bao đóng phản xạ bắc cầu là:

$$
R^*=\bigcup_{k\ge0}R^k
=\Delta_A\cup R^+.
$$

$(a,b)\in R^*$ nghĩa là có chuỗi từ $a$ đến $b$ bằng **0 bước hoặc nhiều hơn**. Một phần tử luôn đến chính nó trong 0 bước, nên mọi cặp đường chéo đều thuộc $R^*$.

Trên ví dụ chính:

$$
R^*=\{(1,1),(2,2),(3,3),(4,4),(1,2),(2,3),(1,3)\}.
$$

| Ký hiệu | Loại chuỗi được tính | Tự động chứa toàn bộ đường chéo? |
|---|---|:---:|
| $R^+$ | Độ dài ít nhất 1 | Không |
| $R^*$ | Độ dài ít nhất 0 | Có |

### 6.1. R cộng vẫn có thể chứa cặp đường chéo

Xét:

$$
Q=\{(1,2),(2,1)\}
$$

trên $A=\{1,2,3\}$.

Có chuỗi $1\to2\to1$ và $2\to1\to2$, nên:

$$
Q^+=\{(1,2),(2,1),(1,1),(2,2)\}.
$$

Các cặp tự liên hệ xuất hiện do chu trình có độ dài dương. Cặp $(3,3)$ vẫn không thuộc $Q^+$ vì đỉnh 3 không có chuỗi dương số bước trở về nó.

Vì vậy không nên mô tả $R^+$ là “quan hệ đạt được nhưng bỏ mọi cặp đường chéo”. Nó chỉ không tự thêm đường đi 0 bước; chu trình vẫn có thể tạo các cặp đường chéo.

### 6.2. Ứng dụng phát hiện chu trình

Trong đồ thị có hướng, $(v,v)\in R^+$ cho biết có một chuỗi dương số bước trở về $v$.

Nếu dùng $R^*$, mọi đỉnh đều có cặp $(v,v)$ ngay cả khi đồ thị không có chu trình. Cần chọn đúng bao đóng khi dùng đường chéo để kiểm tra chu trình.

## 7. Cách tính bắc cầu bằng bổ sung đến khi ổn định

Với tập hữu hạn $A$, một cách hiểu thuật toán là:

1. Bắt đầu với $C=R$.
2. Nếu có $(a,b),(b,c)\in C$ mà $(a,c)\notin C$, thêm $(a,c)$.
3. Tiếp tục cho đến khi không còn cặp mới bắt buộc.

Mỗi cặp được thêm nối hai chuỗi đã có, nên vẫn biểu diễn một chuỗi của $R$. Vì vậy không thêm cặp ngoài $R^+$.

Khi quá trình ổn định, $C$ bắc cầu và chứa $R$. Theo tính nhỏ nhất, $R^+\subseteq C$. Kết hợp hai chiều bao hàm, kết quả đúng là $R^+$.

Có nhiều nhất $|A|^2$ cặp khác nhau trên $A$, và mỗi lần bổ sung thật sự làm tăng số cặp. Vì vậy quá trình dừng nếu được thực hiện với cách tìm và thêm đầy đủ.

Điều quan trọng là phải tiếp tục xét những cặp suy ra qua nhiều bước. Chỉ bổ sung từ các chuỗi hai cạnh ban đầu có thể bỏ sót những chuỗi dài hơn.

## 8. Thuật toán Warshall trên ma trận Boolean

Cho:

$$
A=\{a_1,\ldots,a_n\}.
$$

Khởi tạo ma trận Boolean $M$ bằng quan hệ ban đầu:

$$
M[i][j]=\text{đúng}
\quad\leftrightarrow\quad
(a_i,a_j)\in R.
$$

Giả mã:

```text
for k from 1 to n:
    for i from 1 to n:
        for j from 1 to n:
            M[i][j] = M[i][j]
                      OR (M[i][k] AND M[k][j])
```

### 8.1. Ý nghĩa của mỗi mức k

Ở mức $k$, ta cho phép sử dụng thêm đỉnh $a_k$ làm đỉnh trung gian.

Một liên hệ từ $a_i$ đến $a_j$ được giữ nếu đã biết, hoặc được bổ sung khi có thể đi từ $a_i$ đến $a_k$ rồi từ $a_k$ đến $a_j$.

Công thức Boolean tương ứng là:

$$
M^{(k)}_{ij}
=M^{(k-1)}_{ij}
\lor
\left(M^{(k-1)}_{ik}\land M^{(k-1)}_{kj}\right).
$$

Sau khi cho phép mọi đỉnh làm trung gian, ma trận biểu diễn mọi cặp có chuỗi dương số bước, tức $R^+$.

### 8.2. Khởi tạo đường chéo quyết định loại kết quả

- Nếu khởi tạo đúng theo $R$, thuật toán tính $R^+$. Các ô đường chéo có thể trở thành đúng do chu trình.
- Nếu trước vòng lặp đặt mọi $M[i][i]$ thành đúng, ta đã thêm $\Delta_A$ và thuật toán tính $R^*$.

Không nên tự đặt đường chéo thành đúng nếu đặc tả cần phân biệt chuỗi dương số bước với đường đi 0 bước.

### 8.3. Chi phí

Có ba vòng lặp theo $n$ đỉnh, nên thời gian là $O(n^3)$. Ma trận cần $O(n^2)$ bộ nhớ.

Một cách khác là tìm các đỉnh đạt được từ từng nguồn bằng duyệt đồ thị. Khi dùng cách đó, cũng cần quy định nguồn có được tính là đạt được ngay trong 0 bước hay chỉ khi có chuỗi dương số bước quay lại.

Cả hai cách đều phải bám cùng định nghĩa quan hệ kết quả.

## 9. Tính chất chung của ba phép bao đóng

Với từng phép $Cl$ là bao đóng phản xạ, đối xứng hoặc bắc cầu trên cùng tập nền, ta có:

### 9.1. Mở rộng

$$
R\subseteq Cl(R).
$$

Không cặp ban đầu nào bị xóa.

### 9.2. Đơn điệu theo bao hàm

$$
R\subseteq S
\quad\Rightarrow\quad
Cl(R)\subseteq Cl(S).
$$

Khi thêm các cặp đầu vào, bao đóng không mất những cặp đã được suy ra trước đó.

Với bắc cầu, điều này có thể nhìn qua chuỗi: mọi chuỗi dùng cạnh của $R$ cũng là chuỗi dùng cạnh của $S$.

### 9.3. Lũy đẳng

$$
Cl(Cl(R))=Cl(R).
$$

Sau khi đã có tính chất yêu cầu và đã thêm đủ những cặp bắt buộc, áp dụng cùng phép bao đóng lần nữa không làm đổi kết quả.

Nếu một quan hệ đã phản xạ, đối xứng hoặc bắc cầu tương ứng, bao đóng cùng loại trả lại chính quan hệ đó.

### 9.4. Quan hệ rỗng

Trên tập nền $A$:

$$
Ref(\varnothing)=\Delta_A,
$$

$$
Sym(\varnothing)=\varnothing,
\qquad
\varnothing^+=\varnothing.
$$

Ngoài ra:

$$
\varnothing^*=\Delta_A.
$$

Quan hệ rỗng đã đối xứng và bắc cầu vì không có tiền đề nào tạo yêu cầu bổ sung. Nó chỉ phản xạ khi tập nền rỗng.

## 10. Kết hợp nhiều loại bao đóng cần chú ý thứ tự

Thêm cặp để đạt một tính chất có thể tạo ra yêu cầu mới cho tính chất khác.

Xét:

$$
R=\{(1,2),(1,3)\}
$$

trên $A=\{1,2,3\}$.

$R$ đã bắc cầu vì không có chuỗi hai cạnh nối tiếp. Vì vậy $R^+=R$.

Nếu sau đó chỉ lấy bao đóng đối xứng, ta có:

$$
Sym(R^+)=\{(1,2),(2,1),(1,3),(3,1)\}.
$$

Quan hệ này không bắc cầu: có $2\to1$ và $1\to3$ nhưng thiếu $2\to3$.

Ngược lại, nếu lấy đối xứng trước rồi lấy bắc cầu, các chuỗi trong đồ thị hai chiều tạo ra thêm những cặp đó. Do đó nói chung:

$$
Sym(R^+)\ne(Sym(R))^+.
$$

Không thể tự đổi thứ tự các phép bao đóng hoặc hợp các kết quả riêng lẻ rồi kết luận đã có mọi tính chất kết hợp.

### Tạo quan hệ phản xạ, đối xứng và bắc cầu

Một công thức phù hợp là:

$$
(R\cup R^{-1})^*.
$$

- Việc thêm quan hệ đảo làm các cạnh hai chiều.
- Tính đạt được qua chuỗi trong quan hệ đối xứng cũng đối xứng, vì có thể đảo ngược chuỗi.
- Dấu sao thêm đường đi 0 bước và bảo đảm bắc cầu.

Kết quả là quan hệ tương đương nhỏ nhất chứa $R$. Trong đồ thị, nó gom các đỉnh nối được với nhau khi cho phép đi theo cạnh theo cả hai chiều, kể cả các đỉnh đứng riêng.

Điều quan trọng là chứng minh kết quả cuối có đủ các tính chất, không chỉ ghi tên các phép đã áp dụng.

## 11. Ý nghĩa trong mô hình dữ liệu và thuật toán

### 11.1. Liên hệ trực tiếp và liên hệ suy ra

Nếu $R$ mô tả phụ thuộc trực tiếp, $R^+$ mô tả phụ thuộc qua một hoặc nhiều bước.

Có thể giữ quan hệ trực tiếp làm dữ liệu gốc và tính quan hệ suy ra khi truy vấn. Hai lớp thông tin trả lời những câu hỏi khác nhau: liên kết nào được ghi trực tiếp và liên kết nào có thể đi tới qua chuỗi.

### 11.2. Có tính chính đối tượng hiện tại hay không?

Trong cây thư mục, câu hỏi “các thư mục đi tới được từ thư mục này” cần nói rõ có tính thư mục hiện tại không.

Dùng ý nghĩa 0 bước tương ứng với $R^*$. Chỉ tính ít nhất một bước tương ứng với $R^+$. Lựa chọn phải theo yêu cầu truy vấn.

### 11.3. Bỏ hướng của liên hệ

Bao đóng đối xứng phù hợp khi ta muốn xét khả năng kết nối mà không quan tâm hướng cạnh. Nhưng với một quan hệ vốn mang ý nghĩa một chiều, cặp đảo là thông tin mới của mô hình suy ra, không tự là một sự kiện trực tiếp đã xảy ra.

### 11.4. Không phải mọi tính chất đều sửa được bằng cách thêm cặp

Nếu một quan hệ đã có $(a,b)$ và $(b,a)$ với $a\ne b$, việc thêm cặp không thể làm nó phản đối xứng. Vi phạm cũ vẫn còn.

Ba bao đóng trong bài có thể được tạo bằng bổ sung. Không nên suy rằng mọi yêu cầu về tính chất quan hệ đều có một bao đóng cùng kiểu chỉ cần thêm liên kết.

## 12. Những lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Bỏ phần tử không xuất hiện trong cặp khi thêm phản xạ | Thiếu cặp tự liên hệ của phần tử thuộc miền | Dùng toàn bộ tập nền $A$ |
| Thêm chiều ngược rồi gọi là bắc cầu | Đang thực hiện đối xứng | Kiểm tra các chuỗi hai bước và dài hơn |
| Chỉ thêm cặp từ hai cạnh ban đầu | Có thể thiếu chuỗi dài | Tiếp tục đến ổn định hoặc dùng thuật toán đầy đủ |
| Đồng nhất $R^+$ với $R^*$ | Sai ở đường đi 0 bước | Ghi rõ độ dài chuỗi tối thiểu |
| Cho rằng $R^+$ không có cặp đường chéo | Chu trình có thể tạo cặp tự liên hệ | Phân biệt đường đi 0 bước với chuỗi quay lại dương số bước |
| Thêm quá nhiều cặp rồi gọi là bao đóng nhỏ nhất | Chưa chứng minh tính nhỏ nhất | Chứng minh mọi quan hệ hợp lệ khác đều chứa kết quả |
| Đổi thứ tự các phép bao đóng tùy ý | Cặp mới có thể tạo yêu cầu mới | Kiểm tra tính chất của kết quả cuối |
| Đặt sẵn đường chéo khi cần phát hiện chu trình qua $R^+$ | Mọi đỉnh sẽ tự đạt được trong 0 bước | Khởi tạo theo đúng quan hệ ban đầu |

## 13. Bài tập tự kiểm tra

### Bài 1: Tính ba bao đóng

Cho $A=\{a,b,c\}$ và $R=\{(a,b),(b,c)\}$. Tính bao đóng phản xạ, đối xứng và bắc cầu.

**Gợi ý đáp án:**

$$
Ref(R)=R\cup\{(a,a),(b,b),(c,c)\},
$$

$$
Sym(R)=\{(a,b),(b,a),(b,c),(c,b)\},
$$

$$
R^+=\{(a,b),(b,c),(a,c)\}.
$$

### Bài 2: Chu trình và đường chéo

Cho $A=\{1,2,3\}$ và $R=\{(1,2),(2,1)\}$. Cặp $(3,3)$ có thuộc $R^+$ không? Có thuộc $R^*$ không?

**Gợi ý đáp án:** không thuộc $R^+$ vì không có chuỗi dương số bước từ 3 về 3. Nó thuộc $R^*$ do đường đi 0 bước. Các cặp $(1,1),(2,2)$ thuộc cả hai vì có chu trình hai bước.

### Bài 3: Bao đóng đã ổn định

Nếu $R$ đã đối xứng, áp dụng $Sym$ hai lần có thêm cặp nào không?

**Gợi ý đáp án:** không. Đã có $Sym(R)=R$, nên $Sym(Sym(R))=R$.

### Bài 4: Phân biệt nhỏ nhất và một quan hệ có tính chất

Với $R=\{(1,2)\}$ trên $A=\{1,2,3\}$, quan hệ $A\times A$ có phản xạ và chứa $R$ không? Nó có phải bao đóng phản xạ của $R$ không?

**Gợi ý đáp án:** có phản xạ và có chứa $R$, nhưng không phải nhỏ nhất. Chỉ cần thêm $(1,1),(2,2),(3,3)$; các cặp khác trong $A\times A$ chưa được tính phản xạ bắt buộc.

### Bài 5: Vì sao một lượt hai bước chưa đủ?

Cho $R=\{(1,2),(2,3),(3,4)\}$. Nếu chỉ thêm các cặp có chuỗi đúng hai cạnh của $R$, còn thiếu cặp nào trong bao đóng bắc cầu?

**Gợi ý đáp án:** thiếu $(1,4)$, được tạo bởi chuỗi ba cạnh. Bao đóng bắc cầu phải chứa cả cặp này.

## 14. Cách tổ chức một lời giải về bao đóng

Có thể thực hiện theo trình tự:

1. Xác định tập nền và quan hệ gốc.
2. Ghi chính xác tính chất cần bổ sung.
3. Đề xuất công thức hoặc thuật toán cho quan hệ kết quả.
4. Chứng minh kết quả chứa quan hệ gốc.
5. Chứng minh kết quả có tính chất yêu cầu.
6. Chứng minh mọi quan hệ khác cùng đáp ứng yêu cầu đều chứa kết quả.
7. Khi tính bằng chương trình, kiểm tra quy ước đường chéo và độ dài chuỗi.

Bao đóng phản xạ thêm các cặp tự liên hệ, bao đóng đối xứng thêm chiều ngược, còn bao đóng bắc cầu thêm các liên hệ qua chuỗi. Điều kiện nhỏ nhất giúp xác định chính xác thông tin nào được suy ra từ quan hệ ban đầu và tính chất đã yêu cầu.