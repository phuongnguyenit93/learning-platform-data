# Chứng minh tính chất của cây bằng quy nạp cấu trúc

Cây là một cấu trúc dữ liệu có tính đệ quy: một cây có gốc gồm một nút gốc và các cây con gắn dưới gốc đó. Vì cấu trúc được tạo từ những cấu trúc nhỏ hơn theo một quy tắc rõ ràng, ta có thể chứng minh tính chất của mọi cây bằng cách chứng minh tính chất ở trường hợp cơ sở và chứng minh rằng phép ghép các cây con vẫn bảo toàn tính chất. Phương pháp này gọi là **quy nạp cấu trúc** (structural induction).

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Quy nạp cấu trúc giúp lập luận về cây cú pháp, cây tìm kiếm, cây biểu thức và các cấu trúc dữ liệu được định nghĩa đệ quy.

## 1. Cây có gốc được xây dựng đệ quy

Một cây vô hướng không có gốc chỉ mô tả quan hệ nối giữa các đỉnh. Khi chọn một đỉnh làm **gốc** (root), ta định hướng cách nhìn cây và có thể xác định:

- **Nút cha** (parent): nút ngay phía trên một nút khác theo hướng từ gốc.
- **Nút con** (child): nút ngay phía dưới một nút.
- **Nút lá** (leaf): nút không có nút con.
- **Nút trong** (internal node): nút có ít nhất một nút con.
- **Cây con** (subtree): cây gồm một nút và toàn bộ hậu duệ của nút đó.

Ta dùng định nghĩa đệ quy sau cho cây có gốc hữu hạn:

1. **Cơ sở:** cây chỉ có một nút gốc và không có nút con là một cây.
2. **Bước xây dựng:** lấy \(k\geq1\) cây có gốc \(T_1,T_2,\ldots,T_k\) có các tập nút đôi một rời nhau. Tạo một nút mới \(r\), rồi nối \(r\) với gốc của từng cây \(T_i\). Đặt \(r\) làm gốc mới. Cấu trúc thu được là một cây có gốc.

~~~text
          r
        / | \
       /  |  \
      T1  T2  T3
~~~

Mỗi \(T_i\) là một cây con của cây mới. Cây một nút là trường hợp \(k=0\), tức nút gốc không có cây con.

Định nghĩa này mô tả cách tạo ra mọi cây có gốc hữu hạn: bắt đầu từ các cây một nút, rồi ghép chúng dưới một gốc mới. Đây chính là nền tảng để dùng quy nạp cấu trúc.

## 2. Quy nạp cấu trúc là gì?

Giả sử một lớp đối tượng được định nghĩa bằng các quy tắc xây dựng. Muốn chứng minh một mệnh đề \(P(T)\) đúng với mọi đối tượng \(T\) thuộc lớp đó, ta thực hiện hai việc:

1. **Trường hợp cơ sở:** chứng minh \(P(T)\) đúng với đối tượng cơ sở.
2. **Bước cấu trúc:** giả sử \(P(T_1),\ldots,P(T_k)\) đúng cho các đối tượng thành phần; chứng minh \(P(T)\) đúng khi tạo đối tượng mới \(T\) từ chúng theo quy tắc xây dựng.

Khi hai phần được chứng minh, \(P(T)\) đúng với mọi đối tượng được tạo hữu hạn từ các quy tắc đó.

Với cây có gốc được định nghĩa ở phần trước, bước cấu trúc có dạng:

\[
\left(\bigwedge_{i=1}^{k}P(T_i)\right)
\implies P(T),
\]

trong đó \(T\) là cây mới có gốc \(r\) và các cây con \(T_1,\ldots,T_k\).

Nếu \(k=0\), cây mới chính là cây một nút và đã được xử lý trong trường hợp cơ sở.

### Ý nghĩa của giả thiết quy nạp cấu trúc

Giả thiết quy nạp cho phép ta dùng tính chất \(P\) của từng cây con để chứng minh tính chất của cây cha. Ta không giả sử sẵn \(P(T)\), vì \(T\) chính là đối tượng đang cần chứng minh.

Điểm quan trọng là phải xét **tất cả** cây con được dùng để tạo cây mới. Nếu cây có ba cây con, chỉ chứng minh tính chất cho một cây con là chưa đủ.

## 3. Quy trình viết một chứng minh quy nạp cấu trúc

Khi gặp một tính chất của cây, có thể làm theo quy trình:

1. **Viết lại định nghĩa đệ quy của đối tượng.** Xác định cây cơ sở và quy tắc ghép cây.
2. **Phát biểu mệnh đề chính xác.** Ví dụ \(P(T)\): số cạnh của \(T\) bằng số nút trừ một.
3. **Kiểm tra cây cơ sở.** Tính hai vế của mệnh đề trên cây một nút.
4. **Xét cây tổng quát được tạo từ các cây con.** Gọi rõ số nút, số cạnh hoặc đại lượng cần dùng của từng cây con.
5. **Nêu giả thiết quy nạp.** Giả sử mệnh đề đúng với từng cây con.
6. **Dùng quy tắc xây dựng để tính đại lượng của cây mới.** Tách đóng góp của gốc mới và các cạnh nối gốc với cây con.
7. **Biến đổi để thu được mệnh đề cần chứng minh.**
8. **Kết luận.** Dùng nguyên lý quy nạp cấu trúc để khẳng định mệnh đề đúng với mọi cây hữu hạn được xây dựng theo định nghĩa.

Một chứng minh rõ ràng cần cho thấy mỗi bước xây dựng cây đều được bao phủ bởi trường hợp cơ sở hoặc bước cấu trúc.

## 4. Ví dụ 1: chứng minh cây có n nút thì có n−1 cạnh

Ta xét cây có gốc hữu hạn. Gọi:

- \(N(T)\) là số nút của cây \(T\);
- \(E(T)\) là số cạnh của cây \(T\).

Mệnh đề cần chứng minh:

\[
\boxed{E(T)=N(T)-1.}
\]

### Trường hợp cơ sở

Nếu \(T\) chỉ có một nút gốc, thì:

\[
N(T)=1,\qquad E(T)=0.
\]

Do đó:

\[
E(T)=0=1-1=N(T)-1.
\]

Mệnh đề đúng với cây cơ sở.

### Bước cấu trúc

Giả sử cây \(T\) được tạo bằng cách thêm một gốc mới \(r\) và nối gốc này với gốc của \(k\) cây con \(T_1,\ldots,T_k\).

Đặt:

\[
N_i=N(T_i),\qquad E_i=E(T_i).
\]

Theo giả thiết quy nạp cấu trúc, với mọi \(i\):

\[
E_i=N_i-1.
\]

Khi ghép thành cây \(T\):

- Số nút mới bằng một cộng tổng số nút của các cây con.
- Số cạnh mới bằng tổng số cạnh trong các cây con cộng \(k\) cạnh nối gốc mới với gốc của từng cây con.

Vì vậy:

\[
N(T)=1+\sum_{i=1}^{k}N_i,
\]

\[
E(T)=k+\sum_{i=1}^{k}E_i.
\]

Thay giả thiết quy nạp:

\[
\begin{aligned}
E(T)
&=k+\sum_{i=1}^{k}(N_i-1)\\
&=k+\sum_{i=1}^{k}N_i-k\\
&=\sum_{i=1}^{k}N_i\\
&=N(T)-1.
\end{aligned}
\]

Vậy mệnh đề đúng với cây được tạo từ các cây con. Kết hợp với trường hợp cơ sở, theo quy nạp cấu trúc:

\[
\boxed{E(T)=N(T)-1\quad\text{với mọi cây có gốc hữu hạn }T.}
\]

### Kiểm tra bằng một ví dụ

Giả sử gốc \(r\) có ba cây con với số nút lần lượt là \(2,1,4\). Khi đó cây mới có:

\[
N(T)=1+2+1+4=8.
\]

Số cạnh bên trong ba cây con lần lượt là \(1,0,3\). Thêm ba cạnh nối từ \(r\) đến gốc mỗi cây con:

\[
E(T)=1+0+3+3=7=8-1.
\]

Ví dụ số giúp kiểm tra cách đếm; chứng minh quy nạp cấu trúc mới bảo đảm kết quả đúng với mọi số lượng cây con và mọi cây con hợp lệ.

## 5. Ví dụ 2: cây nhị phân đầy đủ có số lá bằng số nút trong cộng một

Một **cây nhị phân đầy đủ** (full binary tree) là cây có gốc trong đó mỗi nút có đúng hai con hoặc không có con nào. Nút có hai con là nút trong; nút không có con là nút lá.

Gọi:

- \(I(T)\) là số nút trong;
- \(L(T)\) là số nút lá.

Ta chứng minh:

\[
\boxed{L(T)=I(T)+1.}
\]

### Trường hợp cơ sở

Cây chỉ có một nút gốc. Nút này là lá, không phải nút trong:

\[
L(T)=1,\qquad I(T)=0.
\]

Do đó \(L(T)=I(T)+1\).

### Bước cấu trúc

Một cây nhị phân đầy đủ không phải cây cơ sở có gốc \(r\) và đúng hai cây con \(T_1,T_2\). Theo giả thiết quy nạp:

\[
L(T_1)=I(T_1)+1,
\]

\[
L(T_2)=I(T_2)+1.
\]

Gốc mới là một nút trong, còn các nút lá đều nằm trong hai cây con. Vì thế:

\[
I(T)=1+I(T_1)+I(T_2),
\]

\[
L(T)=L(T_1)+L(T_2).
\]

Thay giả thiết quy nạp:

\[
\begin{aligned}
L(T)
&=(I(T_1)+1)+(I(T_2)+1)\\
&=I(T_1)+I(T_2)+2\\
&=I(T)+1.
\end{aligned}
\]

Vậy \(L(T)=I(T)+1\) đúng với mọi cây nhị phân đầy đủ hữu hạn.

### Hệ quả

Tổng số nút là:

\[
N(T)=I(T)+L(T)=2I(T)+1.
\]

Do đó số nút của cây nhị phân đầy đủ luôn là số lẻ. Đây là một kết luận hữu ích khi kiểm tra cấu trúc cây hoặc dữ liệu đầu vào.

## 6. Ví dụ 3: số nút của cây có gốc là tổng số nút của các cây con cộng một

Với cây \(T\) có gốc \(r\) và các cây con \(T_1,\ldots,T_k\), ta có:

\[
\boxed{N(T)=1+\sum_{i=1}^{k}N(T_i).}
\]

Đây là hệ thức xuất phát trực tiếp từ cách xây dựng cây. Ta có thể xem nó như một công thức đệ quy để tính kích thước cây.

**Chứng minh bằng quy nạp cấu trúc:**

- Cây một nút có \(N(T)=1\), tổng trên tập cây con rỗng bằng \(0\), nên công thức đúng.
- Với cây được ghép từ gốc mới và \(k\) cây con, các tập nút của cây con rời nhau và không chứa gốc mới. Vì thế số nút của cây mới bằng \(1\) cộng tổng số nút các cây con.

Vậy công thức đúng với mọi cây có gốc hữu hạn.

Trường hợp này minh họa một điểm quan trọng: đôi khi bước quy nạp không cần biến đổi đại số phức tạp. Ta chỉ cần diễn đạt chính xác cách cấu trúc mới được tạo từ cấu trúc nhỏ hơn.

## 7. Ví dụ 4: chứng minh một hàm đệ quy tính đúng số nút

Định nghĩa hàm:

~~~text
countNodes(T):
    total = 1
    for mỗi cây con C của T:
        total = total + countNodes(C)
    return total
~~~

Ta chứng minh hàm trả về đúng số nút của cây.

Mệnh đề \(P(T)\): hàm *countNodes(T)* trả về \(N(T)\).

**Cơ sở:** Với cây một nút, danh sách cây con rỗng nên vòng lặp không chạy; hàm trả về \(1\), đúng bằng số nút của cây.

**Bước cấu trúc:** Giả sử lời gọi đệ quy trả đúng \(N(C)\) với từng cây con \(C\) của \(T\). Hàm khởi tạo *total = 1* để đếm gốc, sau đó cộng kết quả của mọi cây con:

\[
\begin{aligned}
total
&=1+\sum_C N(C)\\
&=N(T).
\end{aligned}
\]

Vậy hàm trả về đúng số nút của cây \(T\). Theo quy nạp cấu trúc, hàm đúng với mọi cây hữu hạn trong miền đầu vào.

Chứng minh này dựa trên cùng cấu trúc với định nghĩa cây. Mỗi lời gọi đệ quy xử lý một cây con nhỏ hơn, nên tính đúng đắn của lời gọi hiện tại được suy ra từ tính đúng đắn của các lời gọi con.

## 8. Quy nạp cấu trúc và quy nạp theo số nguyên

Hai phương pháp có liên hệ nhưng điểm xuất phát khác nhau:

| Tiêu chí | Quy nạp theo số nguyên | Quy nạp cấu trúc |
|---|---|---|
| Đối tượng | Chỉ số \(n\) | Cấu trúc được xây dựng đệ quy |
| Cơ sở | Giá trị đầu \(n_0\) | Đối tượng cơ sở, ví dụ cây một nút |
| Bước quy nạp | Từ \(P(k)\) suy ra \(P(k+1)\) | Từ tính chất của các thành phần suy ra tính chất của cấu trúc ghép |
| Ứng dụng | Dãy số, tổng, bất đẳng thức theo \(n\) | Cây, biểu thức, danh sách, cú pháp đệ quy |

Có thể kết hợp hai cách. Chẳng hạn, ta có thể dùng quy nạp theo chiều cao cây, nhưng trong mỗi bước vẫn phải phân tích các cây con. Quy nạp cấu trúc thường tự nhiên hơn khi đối tượng được định nghĩa trực tiếp bằng các quy tắc tạo cấu trúc.

## 9. Cách chọn mệnh đề để quy nạp

Không phải mọi tính chất đều dễ chứng minh nếu phát biểu quá yếu hoặc bỏ sót dữ liệu cần dùng. Hãy xác định chính xác điều cần giữ qua bước ghép.

### Tính chất cộng được theo cây con

Các đại lượng như số nút, số lá hoặc tổng trọng số của các nút thường có công thức:

\[
F(T)=g(r)+\sum_{i=1}^{k}F(T_i),
\]

trong đó \(g(r)\) là đóng góp của gốc mới. Khi đó giả thiết quy nạp trên từng cây con thường đủ.

### Tính chất phụ thuộc vào độ sâu

Nếu tính chất nói về độ sâu của nút, cần xác định cách độ sâu thay đổi khi ghép cây. Khi thêm một gốc mới, độ sâu của mọi nút trong cây con tăng thêm \(1\). Một mệnh đề phù hợp có thể cần mô tả cả chiều cao hoặc độ sâu tương đối của cây con.

Ví dụ, nếu \(h(T)\) là chiều cao tính theo số cạnh trên đường đi dài nhất từ gốc đến lá, thì với cây có ít nhất một cây con:

\[
h(T)=1+\max_i h(T_i),
\]

nếu chiều cao của cây một nút được quy ước bằng \(0\).

### Tính chất liên quan đến mọi cây con

Nếu muốn chứng minh một điều kiện đúng ở mọi nút, bước cấu trúc cần kiểm tra:

- Điều kiện tại gốc mới.
- Điều kiện bên trong từng cây con, được bảo đảm bởi giả thiết quy nạp.
- Các quan hệ mới giữa gốc và gốc của từng cây con.

Không được chỉ kiểm tra các nút cũ rồi bỏ qua gốc vừa thêm.

## 10. Cây có gốc rỗng và quy ước cơ sở

Một số định nghĩa cho phép cây rỗng \(\varnothing\) làm trường hợp cơ sở; một số định nghĩa chỉ xem cây không rỗng là cây. Cả hai cách đều có thể dùng, nhưng phải thống nhất.

Nếu cho phép cây rỗng:

- Cây rỗng có \(0\) nút và \(0\) cạnh.
- Cây một nút được tạo bằng cách thêm gốc có \(0\) cây con.
- Hàm đệ quy có thể trả về ngay khi nhận cây rỗng.

Nếu chọn quy ước này, kiểu dữ liệu đệ quy có hai trường hợp: cây rỗng hoặc một nút gốc kèm danh sách cây con. Hàm đếm nút có thể thêm nhánh trả về \(0\) cho cây rỗng. Nếu chỉ xét cây không rỗng theo định nghĩa ở phần 1, cây một nút là cơ sở và hàm không cần nhánh cây rỗng. Khi viết chứng minh hoặc mã giả, cần nêu rõ quy ước để tránh mâu thuẫn giữa miền toán học và miền đầu vào của chương trình.

Ví dụ, công thức \(E(T)=N(T)-1\) đúng cho cây một nút, nhưng không đúng cho cây rỗng nếu thay \(N=0,E=0\). Vì vậy, nếu mở rộng miền sang cây rỗng, phải phát biểu công thức riêng hoặc giới hạn nó cho cây không rỗng.

## 11. Những lỗi thường gặp

- **Chỉ kiểm tra cây một nút:** trường hợp cơ sở chưa đủ; cần chứng minh phép ghép bảo toàn tính chất.
- **Quên giả thiết cho một cây con:** nếu cây có \(k\) cây con, phải dùng giả thiết quy nạp cho cả \(k\) cây con.
- **Không tính gốc mới:** khi đếm nút, gốc đóng góp \(1\); khi đếm cạnh, các cạnh nối gốc đến cây con đóng góp \(k\).
- **Cộng sai số cạnh nối:** ghép \(k\) cây con dưới một gốc mới tạo đúng \(k\) cạnh nối mới.
- **Dùng cấu trúc không rời nhau mà không xử lý trùng nút:** định nghĩa ghép ở bài học giả sử các tập nút của cây con đôi một rời nhau.
- **Giả sử điều cần chứng minh:** không được giả sử \(P(T)\) đúng; chỉ được giả sử \(P(T_i)\) đúng cho các cây con.
- **Bỏ qua định nghĩa cây rỗng:** phải thống nhất cây rỗng có thuộc miền hay không.
- **Nhầm cây có gốc với cây vô hướng không gốc:** quan hệ cha–con phụ thuộc vào việc chọn gốc.
- **Khẳng định chương trình đúng chỉ vì chạy thử:** kiểm thử hữu hạn không thay thế chứng minh quy nạp cho mọi cây.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một cây có gốc được tạo từ gốc mới và 4 cây con có số nút lần lượt là 2, 3, 1 và 5. Tính số nút của cây mới.

**Bài 2.** Dùng quy nạp cấu trúc chứng minh cây có gốc hữu hạn không rỗng có \(N(T)-1\) cạnh.

**Bài 3.** Một cây nhị phân đầy đủ có 12 nút trong. Có bao nhiêu nút lá và tổng cộng bao nhiêu nút?

**Bài 4.** Vì sao trong bước cấu trúc của chứng minh \(E(T)=N(T)-1\), số cạnh nối gốc mới với các cây con bằng \(k\)?

**Bài 5.** Một cây có gốc có 3 cây con, mỗi cây con lần lượt có 4, 1 và 2 cạnh. Tính số cạnh của cây mới.

**Bài 6.** Nêu điểm khác nhau giữa quy nạp theo số nguyên và quy nạp cấu trúc.

**Bài 7.** Một hàm đệ quy tính tổng số nút bằng cách cộng 1 cho gốc rồi cộng kết quả của từng cây con. Hãy nêu mệnh đề quy nạp và hai phần của chứng minh tính đúng đắn.

**Bài 8.** Nếu cây rỗng được cho phép trong miền đầu vào, vì sao không thể áp dụng nguyên văn công thức \(E(T)=N(T)-1\) cho cây rỗng?

### Đáp án gợi ý

1. \(N(T)=1+2+3+1+5=12\) nút.
2. Cơ sở cây một nút có 1 nút, 0 cạnh. Với cây tạo từ \(k\) cây con \(T_i\), giả sử \(E(T_i)=N(T_i)-1\). Khi đó \(E(T)=k+\sum_iE(T_i)=k+\sum_i(N(T_i)-1)=\sum_iN(T_i)=N(T)-1\).
3. Số lá \(L=I+1=13\). Tổng số nút \(N=I+L=25\).
4. Theo định nghĩa ghép cây, gốc mới được nối đúng một lần với gốc của mỗi cây con. Có \(k\) cây con nên có \(k\) cạnh nối mới.
5. Cây mới có thêm 3 cạnh nối từ gốc mới đến ba cây con, nên số cạnh là \(4+1+2+3=10\).
6. Quy nạp theo số nguyên chuyển từ \(P(k)\) sang \(P(k+1)\); quy nạp cấu trúc chuyển từ tính chất của các thành phần được dùng để xây dựng sang tính chất của cấu trúc mới.
7. Mệnh đề \(P(T)\): hàm trả về \(N(T)\). Theo định nghĩa cây không rỗng của bài học, cơ sở cây một nút trả về 1; bước cấu trúc giả sử các lời gọi trên mọi cây con trả đúng rồi cộng 1 cho gốc để được \(1+\sum_iN(T_i)=N(T)\). Nếu dùng kiểu dữ liệu có cây rỗng, bổ sung trường hợp cơ sở trả về 0.
8. Với cây rỗng, \(N=0,E=0\), nhưng \(N-1=-1\). Công thức chỉ áp dụng cho cây không rỗng; cần phát biểu riêng cho trường hợp rỗng.

## Kết luận

Quy nạp cấu trúc là phương pháp chứng minh phù hợp với những đối tượng được định nghĩa bằng cách ghép các thành phần nhỏ hơn. Với cây có gốc, ta kiểm tra cây một nút rồi giả sử tính chất đúng cho từng cây con để chứng minh nó đúng sau khi thêm gốc và các cạnh nối. Phương pháp này chứng minh được các công thức như \(E(T)=N(T)-1\), quan hệ giữa số lá và số nút trong của cây nhị phân đầy đủ, cũng như tính đúng đắn của hàm đệ quy duyệt cây. Muốn chứng minh chặt chẽ, cần bám sát định nghĩa cấu trúc, xử lý đầy đủ mọi cây con và nêu rõ quy ước về cây rỗng.
