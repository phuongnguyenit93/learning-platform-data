# Ảnh và nghịch ảnh của tập con

Nếu một hàm ánh xạ người dùng đến mã phòng ban, ta có hai câu hỏi khác nhau: một nhóm người dùng đang thuộc những phòng ban nào, và những người dùng nào thuộc một nhóm phòng ban đã chọn? Câu hỏi đầu dùng **ảnh**, câu hỏi sau dùng **nghịch ảnh** của tập con.

Bài học thuộc chương **Hàm số**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là định nghĩa chính xác hai phép biến đổi tập, tính chúng trong ví dụ và hiểu những phép toán tập hợp mà chúng bảo toàn. Ta cũng phân biệt nghịch ảnh với hàm ngược và liên hệ các công thức với đặc tả đầu vào–đầu ra.

## 1. Thiết lập và ký hiệu

Trong toàn bài, xét một hàm toàn phần:

\[
f:A\to B.
\]

Điều đó nghĩa là mỗi \(a\in A\) có đúng một giá trị \(f(a)\in B\).

Ta dùng:

- \(S,S_1,S_2\subseteq A\): các tập con của miền đầu vào.
- \(T,T_1,T_2\subseteq B\): các tập con của tập đích.

Ảnh đi từ các tập con của \(A\) sang các tập con của \(B\). Nghịch ảnh đi theo chiều ngược lại, từ điều kiện trên đầu ra về các đầu vào thỏa điều kiện ấy.

```text
Điểm:       a trong A  --f-->  f(a) trong B
Ảnh:        S ⊆ A             f(S) ⊆ B
Nghịch ảnh: f⁻¹(T) ⊆ A        T ⊆ B
```

Dù nghịch ảnh đi ngược chiều về miền đầu vào, không cần có một hàm ngược từ \(B\) về \(A\).

## 2. Ảnh của một tập con

Với \(S\subseteq A\), **ảnh của \(S\) qua \(f\)** là:

\[
\boxed{f(S)=\{f(a)\mid a\in S\}.}
\]

Một cách viết bằng lượng từ:

\[
\boxed{
b\in f(S)
\iff
\exists a\in S,\quad f(a)=b.
}
\]

Ta lấy mọi đầu vào trong \(S\), áp dụng \(f\), rồi gom các giá trị nhận được thành một tập.

Nếu nhiều đầu vào cho cùng một giá trị, giá trị ấy chỉ xuất hiện một lần trong tập ảnh.

### 2.1. Ảnh của một điểm và ảnh của một tập

- \(f(a)\) là một phần tử của \(B\).
- \(f(\{a\})=\{f(a)\}\) là một tập con của \(B\).

Không nên bỏ dấu ngoặc nhọn khi cần phân biệt hai loại đối tượng.

### 2.2. Ảnh của toàn miền

\[
f(A)=\{f(a)\mid a\in A\}
\]

là tập giá trị thực sự của hàm. Luôn có \(f(A)\subseteq B\); đẳng thức \(f(A)=B\) đúng khi và chỉ khi \(f\) toàn ánh.

## 3. Nghịch ảnh của một tập con

Với \(T\subseteq B\), **nghịch ảnh của \(T\) qua \(f\)** là:

\[
\boxed{f^{-1}(T)=\{a\in A\mid f(a)\in T\}.}
\]

Điều kiện thành viên:

\[
\boxed{a\in f^{-1}(T)\iff f(a)\in T.}
\]

Ta giữ đúng những đầu vào mà kết quả thuộc tập \(T\).

Nghịch ảnh có thể rỗng, có một phần tử, nhiều phần tử hoặc vô hạn. Nó là một tập, không phải một lựa chọn đầu vào duy nhất.

### 3.1. Nghịch ảnh của một tập một phần tử

Với \(b\in B\):

\[
f^{-1}(\{b\})=\{a\in A\mid f(a)=b\}.
\]

Đây là tập mọi tiền ảnh của giá trị \(b\), thường gọi là một **thớ** của hàm tại \(b\).

Nếu \(b\notin f(A)\), thớ đó rỗng.

## 4. Ví dụ hữu hạn dùng xuyên suốt

Cho:

\[
A=\{1,2,3,4,5\},
\qquad
B=\{a,b,c,d\},
\]

với hàm:

| \(x\) | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| \(f(x)\) | \(a\) | \(b\) | \(a\) | \(c\) | \(c\) |

Lấy:

\[
S=\{1,4\},
\qquad
T=\{a,d\}.
\]

### 4.1. Tính ảnh

\[
f(S)=\{f(1),f(4)\}=\{a,c\}.
\]

Nếu xét \(S'=\{1,3,4,5\}\), ta vẫn có:

\[
f(S')=\{a,c\},
\]

vì các giá trị lặp được gộp trong tập ảnh.

### 4.2. Tính nghịch ảnh

Các đầu vào nhận giá trị \(a\) là \(1,3\). Không đầu vào nào nhận giá trị \(d\). Do đó:

\[
f^{-1}(T)=f^{-1}(\{a,d\})=\{1,3\}.
\]

Các thớ riêng là:

\[
f^{-1}(\{a\})=\{1,3\},
\quad
f^{-1}(\{b\})=\{2\},
\]

\[
f^{-1}(\{c\})=\{4,5\},
\quad
f^{-1}(\{d\})=\varnothing.
\]

Tập đích có bốn phần tử, nhưng ảnh toàn miền chỉ là:

\[
f(A)=\{a,b,c\}.
\]

## 5. Nghịch ảnh không đòi hàm ngược

Hàm trong ví dụ không đơn ánh, vì \(f(1)=f(3)=a\), và không toàn ánh lên \(B\), vì không nhận giá trị \(d\). Nó không có hàm ngược \(B\to A\).

Tuy vậy, \(f^{-1}(T)\) vẫn được định nghĩa cho mọi \(T\subseteq B\).

Cần phân biệt:

| Biểu thức | Ý nghĩa |
|---|---|
| \(f^{-1}(T)\) | Nghịch ảnh của một tập con; luôn có nghĩa với hàm \(f:A\to B\) |
| \(f^{-1}(\{b\})\) | Tập mọi đầu vào cho giá trị \(b\) |
| \(g(b)\), với \(g\) là hàm ngược của \(f\) | Một đầu vào duy nhất; chỉ tồn tại hàm ngược toàn phần khi \(f\) song ánh |

Nếu \(f\) song ánh và \(g:B\to A\) là hàm ngược, khi đó:

\[
f^{-1}(T)=\{g(b)\mid b\in T\}.
\]

Ký hiệu trùng nhau trong tài liệu cần được đọc theo kiểu đối tượng đang đưa vào: một tập con hay một phần tử.

## 6. Các công thức cơ bản với tập rỗng và toàn miền

Với \(f:A\to B\) toàn phần:

\[
f(\varnothing)=\varnothing,
\]

\[
f^{-1}(\varnothing)=\varnothing,
\]

\[
f^{-1}(B)=A.
\]

Công thức đầu đúng vì không có đầu vào để tạo giá trị ảnh. Công thức thứ hai đúng vì không đầu ra nào thuộc tập rỗng. Công thức thứ ba đúng vì mọi \(f(a)\) đều thuộc \(B\).

Ngược lại, \(f(A)\) chưa chắc bằng \(B\), như ví dụ hữu hạn đã cho.

Các công thức vẫn nhất quán khi \(A=\varnothing\). Khi ấy ảnh mọi tập con của \(A\) là rỗng, và nghịch ảnh mọi \(T\subseteq B\) cũng rỗng.

## 7. Tính đơn điệu của ảnh và nghịch ảnh

Nếu \(S_1\subseteq S_2\subseteq A\), thì:

\[
\boxed{f(S_1)\subseteq f(S_2).}
\]

Mọi giá trị được tạo từ đầu vào trong \(S_1\) cũng được tạo từ đầu vào trong \(S_2\).

Nếu \(T_1\subseteq T_2\subseteq B\), thì:

\[
\boxed{f^{-1}(T_1)\subseteq f^{-1}(T_2).}
\]

Nếu đầu ra thuộc \(T_1\), nó cũng thuộc \(T_2\).

Cả hai phép biến đổi đều giữ chiều bao hàm. Tên gọi “nghịch ảnh” không có nghĩa đảo chiều quan hệ \(\subseteq\).

## 8. Nghịch ảnh bảo toàn các phép toán tập hợp

Với \(T_1,T_2\subseteq B\):

\[
\boxed{f^{-1}(T_1\cup T_2)
=f^{-1}(T_1)\cup f^{-1}(T_2),}
\]

\[
\boxed{f^{-1}(T_1\cap T_2)
=f^{-1}(T_1)\cap f^{-1}(T_2),}
\]

\[
\boxed{f^{-1}(T_1\setminus T_2)
=f^{-1}(T_1)\setminus f^{-1}(T_2).}
\]

Với phần bù lấy theo đúng hai miền:

\[
\boxed{f^{-1}(B\setminus T)=A\setminus f^{-1}(T).}
\]

### 8.1. Chứng minh công thức giao

Lấy \(x\in A\) tùy ý:

\[
\begin{aligned}
x\in f^{-1}(T_1\cap T_2)
&\iff f(x)\in T_1\cap T_2\\
&\iff f(x)\in T_1\land f(x)\in T_2\\
&\iff x\in f^{-1}(T_1)\land x\in f^{-1}(T_2)\\
&\iff x\in f^{-1}(T_1)\cap f^{-1}(T_2).
\end{aligned}
\]

Các công thức khác được chứng minh tương tự bằng hoặc, phủ định và hiệu.

Điểm quan trọng là \(x\) được giữ cố định, nên \(f(x)\) là cùng một giá trị trong mọi điều kiện đang kết hợp.

## 9. Ảnh giữ hợp nhưng không luôn giữ giao

### 9.1. Ảnh của hợp

Với \(S_1,S_2\subseteq A\):

\[
\boxed{f(S_1\cup S_2)=f(S_1)\cup f(S_2).}
\]

Một giá trị có nhân chứng đầu vào trong hợp khi và chỉ khi có nhân chứng trong ít nhất một tập thành phần.

### 9.2. Ảnh của giao

Luôn có:

\[
\boxed{f(S_1\cap S_2)\subseteq f(S_1)\cap f(S_2).}
\]

Nếu một đầu vào nằm trong cả hai tập, giá trị của nó nằm trong cả hai ảnh. Nhưng chiều ngược lại có thể dùng hai đầu vào khác nhau.

Trong ví dụ hữu hạn, lấy:

\[
S_1=\{1\},\qquad S_2=\{3\}.
\]

Ta có \(S_1\cap S_2=\varnothing\), nên:

\[
f(S_1\cap S_2)=\varnothing.
\]

Trong khi:

\[
f(S_1)\cap f(S_2)=\{a\}\cap\{a\}=\{a\}.
\]

Giá trị chung \(a\) có hai nhân chứng riêng, không có nhân chứng nằm trong giao đầu vào.

Nếu \(f\) đơn ánh, hai nhân chứng cho cùng giá trị phải bằng nhau, nên chiều ngược được bảo đảm và có đẳng thức. Nói chính xác, ảnh giữ giao của mọi cặp tập con khi và chỉ khi \(f\) đơn ánh.

## 10. Ảnh của hiệu cũng cần cẩn thận

Nói chung không có:

\[
f(S_1\setminus S_2)=f(S_1)\setminus f(S_2).
\]

Vẫn với \(S_1=\{1\}\), \(S_2=\{3\}\):

\[
f(S_1\setminus S_2)=\{a\},
\]

nhưng:

\[
f(S_1)\setminus f(S_2)=\varnothing.
\]

Điểm \(1\) nằm ngoài \(S_2\), nhưng giá trị của nó vẫn có thể được một đầu vào khác trong \(S_2\) tạo ra.

Quan hệ bao hàm luôn đúng là:

\[
\boxed{f(S_1)\setminus f(S_2)
\subseteq f(S_1\setminus S_2).}
\]

Thật vậy, nếu một giá trị được tạo từ \(S_1\) nhưng không từ \(S_2\), bất kỳ nhân chứng của nó trong \(S_1\) phải nằm ngoài \(S_2\).

Nếu \(f\) đơn ánh, ta có đẳng thức. Khi không có điều kiện ấy, không nên chuyển các luật nghịch ảnh sang ảnh theo hình thức tương tự.

## 11. Lấy ảnh rồi nghịch ảnh có thể mở rộng tập đầu vào

Với \(S\subseteq A\), luôn có:

\[
\boxed{S\subseteq f^{-1}(f(S)).}
\]

Nếu \(a\in S\), thì \(f(a)\in f(S)\), nên \(a\in f^{-1}(f(S))\).

Nhưng tập bên phải còn chứa mọi đầu vào khác có cùng giá trị với một phần tử của \(S\).

Trong ví dụ:

\[
S=\{1,4\},\qquad f(S)=\{a,c\},
\]

nên:

\[
f^{-1}(f(S))=\{1,3,4,5\}.
\]

Tập được mở rộng bằng các phần tử cùng thớ với \(1\) hoặc \(4\).

Nếu \(f\) đơn ánh, mỗi thớ có nhiều nhất một phần tử, nên:

\[
f^{-1}(f(S))=S
\]

với mọi \(S\subseteq A\). Chiều ngược cũng đúng khi yêu cầu đẳng thức cho **mọi** \(S\).

Đẳng thức ở một tập cụ thể chưa đủ chứng minh đơn ánh. Chẳng hạn, \(f^{-1}(f(A))=A\) luôn đúng với hàm toàn phần, kể cả khi nó không đơn ánh.

## 12. Lấy nghịch ảnh rồi ảnh có thể bỏ các giá trị không đạt được

Với \(T\subseteq B\), ta có công thức chính xác:

\[
\boxed{f(f^{-1}(T))=T\cap f(A).}
\]

### Chứng minh

Một giá trị \(b\) thuộc vế trái khi có \(a\in A\) sao cho \(f(a)=b\) và \(f(a)\in T\). Điều này tương đương \(b\in f(A)\) và \(b\in T\).

Vì vậy:

\[
f(f^{-1}(T))\subseteq T.
\]

Trong ví dụ, \(T=\{a,d\}\) nhưng \(d\notin f(A)\). Do đó:

\[
f(f^{-1}(T))=f(\{1,3\})=\{a\}.
\]

Đẳng thức với \(T\) đúng khi \(T\subseteq f(A)\). Nếu \(f\) toàn ánh, nó đúng với mọi \(T\subseteq B\).

Ngược lại, nếu \(f(f^{-1}(T))=T\) với mọi \(T\subseteq B\), lấy \(T=B\) sẽ cho \(f(A)=B\), tức toàn ánh.

## 13. Một công thức nối điều kiện đầu vào với điều kiện đầu ra

Với \(S\subseteq A\), \(T\subseteq B\):

\[
\boxed{f(S)\subseteq T\iff S\subseteq f^{-1}(T).}
\]

**Chiều thuận:** nếu mọi giá trị tạo từ \(S\) đều thuộc \(T\), thì với mỗi \(a\in S\), \(f(a)\in T\); do đó \(a\in f^{-1}(T)\).

**Chiều ngược:** nếu mọi \(a\in S\) thuộc nghịch ảnh của \(T\), thì mọi \(f(a)\) với \(a\in S\) đều thuộc \(T\), nên \(f(S)\subseteq T\).

### Ý nghĩa trong đặc tả

Nếu \(T\) là tập đầu ra đáp ứng hậu điều kiện, thì \(f^{-1}(T)\) là tập chính xác những đầu vào mà hàm đưa đến một đầu ra đáp ứng điều kiện ấy.

Một tiền điều kiện cho phép tập đầu vào \(S\) bảo đảm hậu điều kiện khi và chỉ khi:

\[
S\subseteq f^{-1}(T).
\]

Công thức này diễn đạt cùng một yêu cầu từ hai phía: kiểm tra toàn bộ ảnh của đầu vào được phép, hoặc kiểm tra các đầu vào nằm trong nghịch ảnh của kết quả mong muốn.

## 14. Ví dụ số thực: bình phương

Cho:

\[
f:\mathbb R\to\mathbb R,
\qquad f(x)=x^2.
\]

Ảnh của đoạn \([-2,2]\) là:

\[
f([-2,2])=[0,4].
\]

Nghịch ảnh của đoạn \([1,4]\) là:

\[
f^{-1}([1,4])=[-2,-1]\cup[1,2],
\]

vì điều kiện \(1\le x^2\le4\) tương đương \(1\le|x|\le2\).

Ngoài ra:

\[
f^{-1}(\{-1\})=\varnothing,
\]

vì không bình phương số thực nào âm.

Với \(S=[0,1]\), ta có:

\[
f(S)=[0,1],
\]

nhưng:

\[
f^{-1}(f(S))=[-1,1]\ne S.
\]

Các đầu vào đối nhau có cùng bình phương, nên nghịch ảnh của ảnh đưa thêm phần âm vào tập.

## 15. Tính trên tập hữu hạn bằng mã giả

### 15.1. Tính ảnh

```text
function image(f, S):
    result = empty set
    for each x in S:
        add f(x) to result
    return result
```

Kết quả là tập các giá trị phân biệt, không phải danh sách có giữ số lần xuất hiện.

### 15.2. Tính nghịch ảnh

```text
function preimage(f, A, T):
    result = empty set
    for each x in A:
        if f(x) is in T:
            add x to result
    return result
```

Không cần gọi hàm ngược. Ta xét các đầu vào và giữ những đầu vào có kết quả thỏa điều kiện.

Nếu \(f\), phép kiểm tra thành viên và phép thêm vào tập có chi phí hằng số theo mô hình đang dùng, hai cách duyệt có chi phí lần lượt theo \(|S|\) và \(|A|\). Trên miền vô hạn, định nghĩa bằng tập vẫn có nghĩa nhưng thuật toán duyệt hết không còn áp dụng như một phép tính hữu hạn.

### 15.3. Đọc bộ lọc như nghịch ảnh

Nếu hàm `department` đưa người dùng về mã phòng ban, thì:

\[
department^{-1}(\{\text{Engineering},\text{Research}\})
\]

là nhóm người dùng thuộc một trong hai phòng ban ấy.

Nghịch ảnh giữ hợp cho biết lọc theo hai mã cùng lúc tương đương hợp hai nhóm lọc riêng. Nghịch ảnh giữ giao cho biết các điều kiện trên đầu ra có thể được kết hợp nhất quán bằng phép giao ở miền đầu vào.

## 16. Bảng công thức cần phân biệt

| Phép biến đổi | Công thức luôn đúng |
|---|---|
| Ảnh của hợp | \(f(S_1\cup S_2)=f(S_1)\cup f(S_2)\) |
| Ảnh của giao | \(f(S_1\cap S_2)\subseteq f(S_1)\cap f(S_2)\) |
| Nghịch ảnh của hợp | \(f^{-1}(T_1\cup T_2)=f^{-1}(T_1)\cup f^{-1}(T_2)\) |
| Nghịch ảnh của giao | \(f^{-1}(T_1\cap T_2)=f^{-1}(T_1)\cap f^{-1}(T_2)\) |
| Nghịch ảnh của phần bù | \(f^{-1}(B\setminus T)=A\setminus f^{-1}(T)\) |
| Ảnh rồi nghịch ảnh | \(S\subseteq f^{-1}(f(S))\) |
| Nghịch ảnh rồi ảnh | \(f(f^{-1}(T))=T\cap f(A)\) |

Các công thức phần bù và toàn miền ở đây sử dụng giả thiết \(f\) toàn phần trên \(A\). Nếu làm việc với hàm bộ phận, phải giữ thêm miền thực sự xác định trong các phát biểu tương ứng.

## 17. Bài tập có lời giải

### Bài 1: Tính ảnh và nghịch ảnh

Dùng bảng hàm ở mục 4. Tính \(f(\{1,2,3\})\) và \(f^{-1}(\{b,c\})\).

**Lời giải:** \(f(\{1,2,3\})=\{a,b\}\); \(f^{-1}(\{b,c\})=\{2,4,5\}\).

### Bài 2: Có cần hàm ngược không?

Hàm \(f(x)=x^2\) trên \(\mathbb R\) không có hàm ngược toàn phần \(\mathbb R\to\mathbb R\). Có tính được \(f^{-1}(\{4\})\) không?

**Lời giải:** có. Nghịch ảnh là \(\{-2,2\}\). Nghịch ảnh của tập con không đòi tồn tại hàm ngược.

### Bài 3: Bác bỏ luật ảnh của giao bằng nhau

Tìm \(S_1,S_2\) trong ví dụ hữu hạn sao cho \(f(S_1\cap S_2)\ne f(S_1)\cap f(S_2)\).

**Lời giải:** lấy \(S_1=\{1\}\), \(S_2=\{3\}\). Vế trái rỗng, vế phải bằng \(\{a\}\).

### Bài 4: Điền đúng miền của phần bù

Với \(f:A\to B\), điền công thức cho \(f^{-1}(B\setminus T)\).

**Lời giải:** \(A\setminus f^{-1}(T)\). Phần bù ở đầu ra lấy trong \(B\), còn phần bù ở đầu vào lấy trong \(A\).

### Bài 5: Ảnh rồi nghịch ảnh

Với \(S=\{2,4\}\) trong ví dụ hữu hạn, tính \(f^{-1}(f(S))\).

**Lời giải:** \(f(S)=\{b,c\}\), nên nghịch ảnh là \(\{2,4,5\}\). Phần tử \(5\) được thêm vì có cùng giá trị với \(4\).

### Bài 6: Giá trị không đạt được

Với \(T=\{c,d\}\), tính \(f(f^{-1}(T))\) trong ví dụ hữu hạn.

**Lời giải:** nghịch ảnh là \(\{4,5\}\), ảnh của nó là \(\{c\}\). Giá trị \(d\) không được hàm nhận nên bị loại, đúng bằng \(T\cap f(A)\).

### Bài 7: Diễn đạt một hợp đồng

Hàm \(f:A\to B\) được yêu cầu đưa mọi đầu vào trong \(S\) đến tập đầu ra hợp lệ \(T\). Viết yêu cầu bằng ảnh và bằng nghịch ảnh.

**Lời giải:** \(f(S)\subseteq T\), tương đương \(S\subseteq f^{-1}(T)\).

### Bài 8: Đẳng thức ở một tập có đủ không?

Biết \(f^{-1}(f(A))=A\), có thể kết luận \(f\) đơn ánh không?

**Lời giải:** không. Đẳng thức này đúng với mọi hàm toàn phần. Muốn dùng tiêu chuẩn ấy để kết luận đơn ánh, phải có \(f^{-1}(f(S))=S\) với mọi \(S\subseteq A\).

## 18. Điều cần giữ khi biến đổi tập qua hàm

Ảnh gom các giá trị đầu ra được tạo bởi một tập đầu vào. Nghịch ảnh gom các đầu vào có kết quả nằm trong một tập đầu ra đã chọn. Nghịch ảnh luôn có nghĩa và bảo toàn các phép hợp, giao, hiệu, phần bù trong những miền đã xác định.

Ảnh có thể gộp nhiều đầu vào, nên các luật về giao hoặc lấy lại tập ban đầu cần được kiểm tra với điều kiện đơn ánh. Các giá trị không đạt được trong tập đích giải thích vai trò của toàn ánh. Viết điều kiện thành viên bằng lượng từ là cách rõ ràng để tránh nhầm hai chiều biến đổi này.