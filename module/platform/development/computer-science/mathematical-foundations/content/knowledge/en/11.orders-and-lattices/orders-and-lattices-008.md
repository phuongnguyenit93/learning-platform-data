# Dàn đầy đủ và các ví dụ bằng tập hợp

Nhiều mô hình trong khoa học máy tính biểu diễn một trạng thái bằng tập hợp: tập giá trị có thể xuất hiện, tập quyền, tập quan hệ giữa các đối tượng hoặc tập thuộc tính đã suy ra. Khi cần gộp nhiều trạng thái hay tìm phần thông tin chung của chúng, ta cần những phép toán được xác định nhất quán với quan hệ thứ tự.

Dàn đầy đủ cung cấp một bảo đảm mạnh: **mọi họ phần tử, kể cả họ vô hạn và họ rỗng, đều có cận trên đúng và cận dưới đúng**. Bài học này xây dựng định nghĩa đó từ thứ tự bộ phận, sau đó dùng tập lũy thừa và các họ tập đóng để thấy khi nào phép gộp là hợp thông thường, khi nào phải bổ sung một bước đóng.

## 1. Nhắc lại ba tầng cấu trúc

Cho một tập không rỗng \(L\) với thứ tự bộ phận \(\preceq\). Với \(A\subseteq L\):

- Một cận trên của \(A\) là phần tử \(u\in L\) thỏa \(a\preceq u\) với mọi \(a\in A\).
- Cận trên đúng \(\sup A\) là cận trên nhỏ nhất: nó nằm dưới mọi cận trên khác.
- Cận dưới đúng \(\inf A\) là cận dưới lớn nhất.

Ta thường dùng các ký hiệu:

\[
\bigvee A=\sup A,\qquad \bigwedge A=\inf A.
\]

Khi \(A=\{x,y\}\), viết gọn:

\[
x\vee y=\sup\{x,y\},\qquad x\wedge y=\inf\{x,y\}.
\]

Hai phép toán lần lượt gọi là **join** và **meet**.

| Cấu trúc | Điều kiện tồn tại cận đúng |
|---|---|
| Tập có thứ tự bộ phận | Không bảo đảm mọi cặp có join hoặc meet |
| Dàn | Mọi cặp phần tử có join và meet |
| Dàn đầy đủ | Mọi tập con có supremum và infimum |

Trong bài này, dàn được hiểu là một cấu trúc không rỗng. Điều kiện không rỗng cũng tự suy ra từ định nghĩa dàn đầy đủ, vì cận đúng của tập rỗng phải là phần tử của cấu trúc.

## 2. Định nghĩa dàn đầy đủ

Một tập có thứ tự bộ phận \((L,\preceq)\) là **dàn đầy đủ** nếu với mọi \(A\subseteq L\), cả hai phần tử sau đều tồn tại trong \(L\):

\[
\bigvee A\quad\text{và}\quad\bigwedge A.
\]

Từ “mọi” bao gồm:

- Tập một phần tử.
- Tập có hai phần tử.
- Mọi tập hữu hạn.
- Mọi tập vô hạn là tập con của \(L\).
- Tập rỗng.

Nếu \(A\) là một họ được đánh chỉ số \((x_i)_{i\in I}\), ta cũng viết:

\[
\bigvee_{i\in I}x_i,\qquad \bigwedge_{i\in I}x_i.
\]

Đây là cận đúng của tập các giá trị xuất hiện trong họ; việc một giá trị lặp lại không làm thay đổi kết quả.

Không nên diễn giải “đầy đủ” thành “có nhiều phần tử” hoặc “chứa mọi tập hợp có thể nghĩ ra”. Đầy đủ là một tính chất của **khả năng lấy cận đúng đối với mọi tập con trong một thứ tự đã chọn**.

## 3. Tập rỗng tạo ra đáy và đỉnh

Với tập rỗng, điều kiện “mọi phần tử của tập rỗng nằm dưới \(u\)” đúng với mọi \(u\in L\). Vì vậy, mọi phần tử của \(L\) đều là cận trên của \(\varnothing\).

Cận trên nhỏ nhất của tập rỗng chính là phần tử nhỏ nhất của toàn bộ \(L\), ký hiệu \(\bot\), đọc là **đáy**:

\[
\boxed{\bigvee\varnothing=\bot}.
\]

Đối ngẫu, mọi phần tử đều là cận dưới của tập rỗng. Cận dưới lớn nhất của nó là phần tử lớn nhất của \(L\), ký hiệu \(\top\), đọc là **đỉnh**:

\[
\boxed{\bigwedge\varnothing=\top}.
\]

Mọi dàn đầy đủ do đó có đáy và đỉnh, thỏa:

\[
\forall x\in L,\qquad \bot\preceq x\preceq\top.
\]

Ngoài ra:

\[
\bigvee L=\top,\qquad \bigwedge L=\bot.
\]

Cần phân biệt:

- \(\bigvee\varnothing\) tìm cận trên nhỏ nhất của một tập không có phần tử nào.
- \(\bigvee L\) tìm cận trên nhỏ nhất của toàn bộ không gian.

Hai kết quả lần lượt là đáy và đỉnh, không phải cùng một giá trị trừ trường hợp dàn chỉ có một phần tử.

## 4. Chỉ cần chứng minh một phía tồn tại

Một tiêu chuẩn hữu ích là:

> Nếu mọi tập con của một tập có thứ tự bộ phận đều có supremum, thì mọi tập con cũng có infimum. Phát biểu đối ngẫu cũng đúng.

Điều kiện “mọi tập con” ở đây bao gồm tập rỗng.

Giả sử mọi tập con của \(L\) đều có supremum. Với \(A\subseteq L\), đặt tập các cận dưới của \(A\) là:

\[
B=\{b\in L\mid \forall a\in A,\ b\preceq a\}.
\]

Theo giả thiết, \(m=\bigvee B\) tồn tại. Ta chứng minh \(m=\inf A\).

1. Mỗi \(a\in A\) là một cận trên của \(B\), vì mọi \(b\in B\) đều thỏa \(b\preceq a\). Do \(m\) là cận trên nhỏ nhất của \(B\), suy ra \(m\preceq a\) với mọi \(a\in A\). Vậy \(m\) là cận dưới của \(A\).
2. Nếu \(b\) là cận dưới bất kỳ của \(A\), thì \(b\in B\), nên \(b\preceq\bigvee B=m\). Vậy \(m\) là cận dưới lớn nhất.

Do đó:

\[
\boxed{\inf A=\sup\{b\in L\mid \forall a\in A,\ b\preceq a\}}.
\]

Chứng minh này vẫn đúng khi \(A\) hoặc \(B\) rỗng. Nó cho phép kiểm tra tính đầy đủ chỉ bằng một trong hai loại cận đúng, miễn là không bỏ qua các trường hợp biên.

## 5. Ví dụ trung tâm: tập lũy thừa

Cho một tập bất kỳ \(X\). Tập lũy thừa của \(X\) là:

\[
\mathcal P(X)=\{S\mid S\subseteq X\}.
\]

Xét thứ tự bao hàm \(\subseteq\). Với mọi họ tập hợp \(\mathcal A\subseteq\mathcal P(X)\):

\[
\boxed{\bigvee\mathcal A=\bigcup_{S\in\mathcal A}S},
\]

\[
\boxed{\bigwedge\mathcal A=\bigcap_{S\in\mathcal A}S}.
\]

Cả hợp và giao đều là tập con của \(X\), nên kết quả vẫn thuộc không gian đang xét.

### 5.1. Vì sao hợp là supremum?

Đặt \(U=\bigcup\mathcal A\).

- Với mọi \(S\in\mathcal A\), có \(S\subseteq U\), nên \(U\) là cận trên.
- Nếu \(V\) là cận trên khác, thì \(S\subseteq V\) với mọi \(S\in\mathcal A\). Mọi phần tử thuộc \(U\) đều thuộc một tập \(S\) nào đó trong họ, nên thuộc \(V\). Vì vậy \(U\subseteq V\).

Hai điều kiện cho thấy \(U\) là cận trên nhỏ nhất.

### 5.2. Vì sao giao là infimum?

Đặt \(M=\bigcap\mathcal A\).

- Theo định nghĩa giao, \(M\subseteq S\) với mọi \(S\in\mathcal A\).
- Nếu \(N\) là cận dưới khác, nghĩa là \(N\subseteq S\) với mọi \(S\in\mathcal A\), thì mọi phần tử của \(N\) thuộc tất cả các tập trong họ, nên \(N\subseteq M\).

Do đó \(M\) là cận dưới lớn nhất.

Với họ rỗng, giao được hiểu tương đối với \(X\):

\[
\bigcup\varnothing=\varnothing,\qquad \bigcap\varnothing=X.
\]

Bởi vậy:

\[
\bot=\varnothing,\qquad\top=X.
\]

Nếu \(X=\varnothing\), thì \(\mathcal P(X)=\{\varnothing\}\) là dàn đầy đủ chỉ có một phần tử; đáy và đỉnh trùng nhau.

## 6. Tách rõ một tập và một họ các tập

Cho \(X=\{a,b,c\}\), và họ:

\[
\mathcal A=\{\{a,b\},\{b,c\}\}.
\]

Các phần tử của \(\mathcal A\) là **hai tập hợp**, không phải ba ký hiệu \(a,b,c\).

Ta có:

\[
\bigvee\mathcal A=\{a,b,c\},\qquad
\bigwedge\mathcal A=\{b\}.
\]

Kết quả không cần là một trong các thành viên của họ. Trong ví dụ này, cả supremum lẫn infimum đều không thuộc \(\mathcal A\).

Một số trường hợp dễ nhầm:

| Họ tập con của \(X\) | Supremum | Infimum |
|---|---|---|
| \(\varnothing\) | \(\varnothing\) | \(X\) |
| \(\{\varnothing\}\) | \(\varnothing\) | \(\varnothing\) |
| \(\{X\}\) | \(X\) | \(X\) |
| \(\mathcal P(X)\) | \(X\) | \(\varnothing\) |

Họ rỗng \(\varnothing\) không có thành viên. Họ \(\{\varnothing\}\) có đúng một thành viên là tập rỗng. Sự khác biệt này làm thay đổi kết quả infimum khi \(X\ne\varnothing\).

## 7. Họ vô hạn: nơi tính đầy đủ có thêm sức mạnh

Xét \(\mathcal P(\mathbb N)\). Với họ các tập một phần tử:

\[
\mathcal A=\{\{n\}\mid n\in\mathbb N\},
\]

ta có:

\[
\bigvee\mathcal A=\mathbb N.
\]

Không có hợp của hữu hạn thành viên nào bằng \(\mathbb N\). Khả năng lấy join cho mọi cặp, dù cho phép lặp hữu hạn lần, chưa trực tiếp cung cấp phép lấy supremum của cả họ vô hạn.

Với họ các đuôi:

\[
T_n=\{k\in\mathbb N\mid k\ge n\},
\]

mỗi \(T_n\) đều không rỗng, nhưng:

\[
\bigwedge_{n\in\mathbb N}T_n=\bigcap_{n\in\mathbb N}T_n=\varnothing.
\]

Thật vậy, với bất kỳ \(k\in\mathbb N\), tập \(T_{k+1}\) không chứa \(k\). Không có số tự nhiên nào nằm trong tất cả các đuôi.

Các ví dụ này cho thấy không thể kiểm tra mọi tình huống vô hạn bằng cách chỉ nhìn một vài cặp phần tử.

## 8. Dàn đầy đủ hữu hạn và một phản ví dụ vô hạn

### 8.1. Mọi dàn hữu hạn không rỗng đều đầy đủ

Trong một dàn hữu hạn \(L=\{x_1,\ldots,x_n\}\), có thể lần lượt lấy meet của toàn bộ phần tử để tìm đáy và join của toàn bộ phần tử để tìm đỉnh:

\[
\bot=x_1\wedge\cdots\wedge x_n,
\qquad
\top=x_1\vee\cdots\vee x_n.
\]

Mọi tập con không rỗng của \(L\) đều hữu hạn, nên supremum và infimum thu được bằng cách lặp phép join và meet hai ngôi. Tập rỗng đã có đáy và đỉnh làm cận đúng. Vì vậy \(L\) đầy đủ.

Tính kết hợp của join và meet trong dàn bảo đảm kết quả không phụ thuộc cách đặt ngoặc.

**Hữu hạn một mình chưa đủ:** một thứ tự hữu hạn có hai phần tử không có cận trên chung thì chưa phải dàn, và do đó chưa thể là dàn đầy đủ.

### 8.2. Một dàn vô hạn có thể không đầy đủ

Xét:

\[
\operatorname{Fin}(\mathbb N)=\{S\subseteq\mathbb N\mid S\text{ hữu hạn}\},
\]

với thứ tự bao hàm.

Với mọi cặp tập hữu hạn \(A,B\), cả \(A\cup B\) và \(A\cap B\) vẫn hữu hạn. Vì vậy đây là một dàn.

Tuy nhiên, họ \(\{\{n\}\mid n\in\mathbb N\}\) không có cận trên trong \(\operatorname{Fin}(\mathbb N)\): một cận trên phải chứa mọi số tự nhiên, nên không thể hữu hạn. Dàn này không đầy đủ.

Nó còn không có đỉnh, vì với mọi tập hữu hạn luôn có thể thêm một số tự nhiên mới.

## 9. Các họ tập đóng: infimum là giao, supremum là hợp rồi đóng

Không phải miền dữ liệu nào cũng cho phép mọi tập con của \(X\). Ta có thể chỉ chấp nhận các tập thỏa một hệ ràng buộc.

Cho \(\mathcal F\subseteq\mathcal P(X)\), giả sử:

1. \(X\in\mathcal F\).
2. Giao của mọi họ thành viên của \(\mathcal F\) vẫn thuộc \(\mathcal F\).

Khi nói “mọi họ” bao gồm họ rỗng, điều kiện thứ hai đã bao hàm điều kiện thứ nhất, vì giao rỗng là \(X\). Việc ghi riêng \(X\in\mathcal F\) làm rõ rằng luôn có ít nhất một tập được chấp nhận.

Một họ như vậy gọi là **hệ đóng** theo phép giao. Với \(S\subseteq X\), định nghĩa bao đóng:

\[
\operatorname{cl}(S)
=
\bigcap\{F\in\mathcal F\mid S\subseteq F\}.
\]

Tập các \(F\) trong công thức không rỗng, vì luôn chứa \(X\). Bao đóng là tập nhỏ nhất thuộc \(\mathcal F\) chứa \(S\).

Với thứ tự bao hàm trên \(\mathcal F\), ta có một dàn đầy đủ:

\[
\boxed{\bigwedge_{\mathcal F}\mathcal A=\bigcap\mathcal A},
\]

\[
\boxed{\bigvee_{\mathcal F}\mathcal A
=\operatorname{cl}\left(\bigcup\mathcal A\right)}.
\]

Phép giao dùng trực tiếp được vì kết quả vẫn thuộc \(\mathcal F\). Hợp thông thường có thể vi phạm ràng buộc, nên cần đóng.

### 9.1. Chứng minh công thức join

Đặt \(J=\operatorname{cl}(\bigcup\mathcal A)\).

- Mỗi \(A\in\mathcal A\) nằm trong \(\bigcup\mathcal A\), nên nằm trong \(J\). Do đó \(J\) là một cận trên thuộc \(\mathcal F\).
- Nếu \(U\in\mathcal F\) là cận trên của \(\mathcal A\), thì \(\bigcup\mathcal A\subseteq U\). Vì \(J\) là tập đóng nhỏ nhất chứa hợp đó, suy ra \(J\subseteq U\).

Vậy \(J\) là cận trên nhỏ nhất trong đúng không gian \(\mathcal F\).

### 9.2. Đáy không nhất thiết là tập rỗng

Trong dàn này:

\[
\top=X,\qquad
\bot=\operatorname{cl}(\varnothing)=\bigcap_{F\in\mathcal F}F.
\]

Nếu mọi tập được chấp nhận đều phải chứa một tập cố định \(K\), tức:

\[
\mathcal F=\{S\subseteq X\mid K\subseteq S\},
\]

thì \(\bot=K\). Do đó, dù các phần tử của dàn là những tập hợp, đáy vẫn có thể khác \(\varnothing\).

## 10. Ví dụ hệ đóng bằng quy tắc suy diễn

Cho \(X=\{a,b,c\}\), và chỉ chấp nhận các tập thỏa quy tắc:

\[
\{a,b\}\subseteq S\quad\Longrightarrow\quad c\in S.
\]

Hiểu đơn giản: có đồng thời hai thuộc tính \(a,b\) thì phải có thuộc tính \(c\).

Họ được chấp nhận là:

\[
\mathcal F=
\{\varnothing,\{a\},\{b\},\{c\},\{a,c\},\{b,c\},\{a,b,c\}\}.
\]

Tập duy nhất trong \(\mathcal P(X)\) bị loại là \(\{a,b\}\).

### 10.1. Vì sao giao bảo toàn quy tắc?

Nếu giao của một họ các tập đóng chứa cả \(a\) và \(b\), thì mỗi tập thành viên đều chứa cả hai. Mỗi tập đó phải chứa \(c\), nên giao cũng chứa \(c\).

Đối với họ rỗng, giao là \(X\), và \(X\) cũng thỏa quy tắc. Do đó \(\mathcal F\) là hệ đóng.

### 10.2. Hợp hai tập đóng chưa chắc đóng

Hai tập \(A=\{a\}\) và \(B=\{b\}\) đều thuộc \(\mathcal F\). Nhưng:

\[
A\cup B=\{a,b\}\notin\mathcal F.
\]

Join trong dàn \(\mathcal F\) là:

\[
A\vee_{\mathcal F}B
=\operatorname{cl}(\{a,b\})
=\{a,b,c\}.
\]

Meet vẫn là:

\[
A\wedge_{\mathcal F}B=A\cap B=\varnothing.
\]

Cùng một cặp tập nhưng thay không gian từ \(\mathcal P(X)\) sang \(\mathcal F\) đã làm thay đổi supremum. Đây là lý do phải ghi rõ miền dữ liệu khi định nghĩa phép gộp trong một chương trình.

### 10.3. Tính bao đóng trên một tập hữu hạn

Với nhiều quy tắc dạng “nếu có đủ tiền đề thì thêm kết luận”, có thể tính bao đóng bằng cách lặp đến khi không còn thêm phần tử:

```text
function closure(X, rules, initial):
    require initial is a subset of X
    require all rule symbols belong to X

    result = copy(initial)
    repeat:
        changed = false
        for each rule (premises -> conclusion) in rules:
            if premises is a subset of result:
                if conclusion is not in result:
                    add conclusion to result
                    changed = true
    until changed == false
    return result
```

Nếu \(X\) hữu hạn, thuật toán kết thúc vì chỉ thêm phần tử, không xóa phần tử, và chỉ có tối đa \(|X|\) phần tử để thêm.

Kết quả là tập đóng nhỏ nhất chứa đầu vào:

- Khi dừng, mọi quy tắc đều được thỏa mãn.
- Mọi tập đóng chứa đầu vào đều phải chứa từng phần tử được thêm ở mỗi bước. Điều này chứng minh bằng quy nạp theo số lần thêm.

Như vậy, thuật toán không chỉ tìm được một tập thỏa ràng buộc; nó tìm đúng bao đóng, tức phần bổ sung nhỏ nhất cần cho phép join.

## 11. Dàn đầy đủ của các quan hệ tương đương

Cho tập \(X\). Một quan hệ tương đương trên \(X\) là một tập con của \(X\times X\) có tính phản xạ, đối xứng và bắc cầu. Xét họ:

\[
\operatorname{Eq}(X)=\{R\subseteq X\times X\mid R\text{ là quan hệ tương đương}\},
\]

với thứ tự bao hàm giữa các quan hệ.

Giao của mọi họ quan hệ tương đương vẫn là quan hệ tương đương:

- Mỗi quan hệ đều chứa mọi cặp \((x,x)\), nên giao có tính phản xạ.
- Nếu một cặp nằm trong mọi quan hệ thì cặp đảo cũng nằm trong mọi quan hệ.
- Nếu \((x,y)\) và \((y,z)\) cùng nằm trong giao, thì trong từng quan hệ có \((x,z)\), nên cặp đó nằm trong giao.

Với họ rỗng, giao là \(X\times X\), cũng là quan hệ tương đương. Do đó đây là một hệ đóng trong \(\mathcal P(X\times X)\), và là một dàn đầy đủ.

Các phép toán là:

\[
\bigwedge\mathcal R=\bigcap\mathcal R,
\]

\[
\bigvee\mathcal R
=\text{quan hệ tương đương nhỏ nhất chứa }\bigcup\mathcal R.
\]

Đáy là quan hệ bằng nhau:

\[
\Delta_X=\{(x,x)\mid x\in X\},
\]

còn đỉnh là \(X\times X\). Khi \(X\ne\varnothing\), đáy không phải quan hệ rỗng.

### Ví dụ gộp các lớp tương đương

Cho \(X=\{1,2,3\}\):

- Quan hệ \(R\) có các lớp \(\{1,2\}\), \(\{3\}\).
- Quan hệ \(S\) có các lớp \(\{1\}\), \(\{2,3\}\).

Hợp \(R\cup S\) chứa \((1,2)\) và \((2,3)\), nhưng không chứa \((1,3)\), nên chưa bắc cầu. Join phải thêm các cặp cần thiết để tạo một lớp chung \(\{1,2,3\}\). Vì vậy:

\[
R\vee S=X\times X.
\]

Meet là:

\[
R\wedge S=R\cap S=\Delta_X.
\]

Đây là mô hình tự nhiên cho việc gộp các yêu cầu “hai đối tượng phải thuộc cùng một nhóm”: phải tính cả các hệ quả bắc cầu, không thể chỉ hợp các cặp đã nêu.

## 12. Dàn đầy đủ của các tập đóng xuống

Cho một tập có thứ tự bộ phận \((P,\preceq)\). Một tập \(D\subseteq P\) gọi là **đóng xuống** nếu:

\[
x\in D\text{ và }y\preceq x\quad\Longrightarrow\quad y\in D.
\]

Ký hiệu họ tất cả các tập đóng xuống là \(\mathcal D(P)\), sắp theo bao hàm.

Hợp tùy ý của các tập đóng xuống vẫn đóng xuống: nếu \(x\) thuộc hợp, nó thuộc một tập thành viên; mọi \(y\preceq x\) thuộc chính tập đó, nên thuộc hợp.

Giao tùy ý cũng đóng xuống: nếu \(x\) thuộc tất cả các tập, thì mọi \(y\preceq x\) cũng thuộc tất cả các tập.

Do đó \(\mathcal D(P)\) là dàn đầy đủ, với:

\[
\bigvee\mathcal A=\bigcup\mathcal A,\qquad
\bigwedge\mathcal A=\bigcap\mathcal A,
\qquad
\bot=\varnothing,\quad\top=P.
\]

Ví dụ, nếu \(y\preceq x\) nghĩa là tác vụ \(y\) là điều kiện tiên quyết của tác vụ \(x\), thì một tập tác vụ đã hoàn thành hợp lệ cần đóng xuống. Gộp hai tập hoàn thành hợp lệ bằng hợp vẫn bảo toàn điều kiện có đủ tiền đề.

Các tập đóng xuống không bị yêu cầu có phần tử lớn nhất hay có tính định hướng. Không nên tự bổ sung các điều kiện đó khi sử dụng kết quả trên.

## 13. Tính đầy đủ không đồng nghĩa tính phân phối

Trong tập lũy thừa, phép hợp và giao có tính phân phối. Tuy nhiên, không được kết luận mọi dàn đầy đủ đều phân phối.

Xét dàn gồm năm phần tử:

\[
L=\{\bot,p,q,r,\top\},
\]

trong đó \(p,q,r\) đôi một không so sánh được, mỗi phần tử đều nằm trên \(\bot\) và dưới \(\top\).

Với hai phần tử khác nhau trong \(\{p,q,r\}\), join là \(\top\), meet là \(\bot\). Đây là dàn hữu hạn nên đầy đủ. Nhưng:

\[
p\wedge(q\vee r)=p\wedge\top=p,
\]

trong khi:

\[
(p\wedge q)\vee(p\wedge r)=\bot\vee\bot=\bot.
\]

Vì \(p\ne\bot\), luật phân phối thất bại.

Một phép biến đổi dùng luật của tập hợp chỉ hợp lệ khi cấu trúc cụ thể thực sự có luật đó. Tính đầy đủ chỉ bảo đảm các cận đúng tồn tại.

## 14. Ý nghĩa trong phân tích chương trình

Giả sử \(States\) là tập các trạng thái cụ thể có thể có của chương trình. Miền:

\[
(\mathcal P(States),\subseteq)
\]

là dàn đầy đủ.

Một phần tử \(S\subseteq States\) mô tả các trạng thái có thể xảy ra tại một vị trí trong chương trình. Khi nhiều nhánh đi vào cùng một điểm, kết quả nhỏ nhất chứa mọi khả năng là:

\[
\bigvee_i S_i=\bigcup_i S_i.
\]

Nếu chỉ xét các tập trạng thái biểu diễn được bằng một hệ ràng buộc và hệ đó tạo thành một hệ đóng \(\mathcal F\), phép gộp trở thành:

\[
\bigvee_{\mathcal F,i}S_i
=\operatorname{cl}\left(\bigcup_i S_i\right).
\]

Bao đóng có thể thêm trạng thái so với hợp ban đầu. Ý nghĩa là miền biểu diễn đã buộc phải xấp xỉ kết quả bằng tập được chấp nhận nhỏ nhất chứa toàn bộ khả năng đầu vào.

Cũng cần xác định chiều thứ tự. Nếu dùng bao hàm ngược để diễn tả lượng thông tin, join và meet đổi vai trò. Trong thứ tự bao hàm ngược trên \(\mathcal P(States)\):

\[
\bigvee\mathcal A=\bigcap\mathcal A,
\qquad
\bigwedge\mathcal A=\bigcup\mathcal A,
\]

đồng thời đáy là \(States\), đỉnh là \(\varnothing\).

Một cấu trúc có thể vẫn đầy đủ sau khi đảo thứ tự, nhưng ý nghĩa của các phép toán và các phần tử biên phải được diễn giải lại cho đúng mô hình.

## 15. Quy trình chứng minh một cấu trúc là dàn đầy đủ

Khi gặp một miền dữ liệu mới, có thể dùng năm bước sau:

1. **Nêu không gian và thứ tự.** Phần tử là số, tập, quan hệ hay cấu trúc nào? So sánh bằng \(\le\), \(\subseteq\), bao hàm ngược hay quan hệ khác?
2. **Lấy một tập con tùy ý.** Không chỉ xét một cặp hoặc một ví dụ hữu hạn thuận tiện.
3. **Đề xuất công thức cận đúng.** Với tập hợp thường là hợp/giao; với hệ đóng có thể là bao đóng của hợp.
4. **Chứng minh tính chất phổ quát.** Ứng viên phải là một cận, rồi phải nhỏ nhất hoặc lớn nhất trong tất cả các cận thuộc miền.
5. **Kiểm tra họ rỗng và họ vô hạn.** Ghi rõ đáy, đỉnh và việc ứng viên có nằm trong miền hay không.

Chỉ chứng minh “kết quả bao gồm mọi đầu vào” mới xác nhận một cận trên. Để có supremum, phải chứng minh không có cận trên nào trong miền nằm chặt dưới kết quả theo thứ tự đang dùng.

## 16. Bài tập tự luyện có hướng dẫn

### Bài 1: Tập lũy thừa hữu hạn

Cho \(X=\{1,2,3,4\}\) và:

\[
\mathcal A=\{\{1,2\},\{2,3\},\{2,4\}\}.
\]

Tìm join, meet, đáy và đỉnh trong \(\mathcal P(X)\).

**Hướng dẫn:**

\[
\bigvee\mathcal A=X,\qquad\bigwedge\mathcal A=\{2\},
\qquad\bot=\varnothing,\quad\top=X.
\]

### Bài 2: Họ rỗng khác họ chứa tập rỗng

Với \(X=\{a,b\}\), so sánh \(\bigwedge\varnothing\) và \(\bigwedge\{\varnothing\}\).

**Hướng dẫn:** Trong \(\mathcal P(X)\), giá trị thứ nhất là \(X\); giá trị thứ hai là \(\varnothing\). Một giá trị dùng giao của không tập nào, giá trị kia dùng giao của đúng một tập.

### Bài 3: Đáy của một miền có phần bắt buộc

Cho \(X=\{a,b,c\}\), \(K=\{a\}\), và:

\[
\mathcal F=\{S\subseteq X\mid K\subseteq S\}.
\]

Chứng minh \(\mathcal F\) đầy đủ và xác định \(\bigvee_{\mathcal F}\varnothing\).

**Hướng dẫn:** Mọi giao của các tập chứa \(K\) vẫn chứa \(K\), kể cả giao rỗng là \(X\). Đây là hệ đóng; đáy là \(K\), nên join của họ rỗng bằng \(\{a\}\). Đối với họ không rỗng, hợp thông thường đã chứa \(K\); đối với họ rỗng, phải áp dụng bao đóng để bổ sung \(K\).

### Bài 4: Join không phải hợp trực tiếp

Trong hệ quy tắc \(\{a,b\}\Rightarrow c\) ở mục 10, hãy tính join và meet của \(\{a\}\) với \(\{b\}\).

**Hướng dẫn:** Join là \(\{a,b,c\}\), meet là \(\varnothing\). Tập \(\{a,b\}\) không được phép là kết quả vì không thuộc dàn đang xét.

### Bài 5: Số thực có phải dàn đầy đủ không?

Xét \((\mathbb R,\le)\). Mọi cặp số thực có join là maximum và meet là minimum. Cấu trúc này có đầy đủ không?

**Hướng dẫn:** Không. Tập \(\mathbb R\) không có cận trên là số thực, nên không có supremum trong chính \(\mathbb R\). Tập rỗng cũng thiếu cả hai cận đúng. Tính chất “mọi tập không rỗng bị chặn trên có supremum” của số thực yếu hơn yêu cầu của dàn đầy đủ. Ngược lại, đoạn \([0,1]\) với thứ tự thông thường là dàn đầy đủ: các tập con không rỗng có cận đúng trong đoạn, và họ rỗng có supremum \(0\), infimum \(1\).

### Bài 6: Gộp quan hệ tương đương

Trên \(X=\{a,b,c,d\}\), quan hệ \(R\) có các lớp \(\{a,b\}\), \(\{c\}\), \(\{d\}\); quan hệ \(S\) có các lớp \(\{a\}\), \(\{b,c\}\), \(\{d\}\). Join của chúng có các lớp nào?

**Hướng dẫn:** Join có hai lớp \(\{a,b,c\}\), \(\{d\}\). Các yêu cầu \(a\sim b\) và \(b\sim c\) buộc \(a\sim c\). Không yêu cầu nào buộc \(d\) ghép với nhóm kia, nên tính nhỏ nhất giữ \(d\) thành một lớp riêng.

Khả năng nhận ra đúng không gian, chiều thứ tự và phép đóng cần thiết giúp biến các thao tác trên tập hợp thành lập luận chính xác về mô hình dữ liệu. Đó là cơ sở để thiết kế các phép gộp, kiểm tra bất biến và chứng minh các kết quả phân tích trong khoa học máy tính.