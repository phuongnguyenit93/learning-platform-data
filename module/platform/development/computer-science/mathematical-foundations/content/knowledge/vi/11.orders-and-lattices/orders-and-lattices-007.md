# Dàn, phép hợp và phép giao theo thứ tự

Trong lập trình, hai trạng thái hoặc hai nhóm thông tin thường cần được kết hợp. Ta có thể muốn lấy tất cả quyền xuất hiện trong hai tập quyền, tìm phần dữ liệu cùng đúng trong hai kết quả phân tích, hoặc xác định một trạng thái đủ lớn để bao quát hai trạng thái đầu vào. Muốn mô tả chính xác các thao tác này, trước hết phải biết “lớn hơn” có nghĩa là gì.

Lý thuyết thứ tự trả lời bằng hai phép toán: **phép hợp theo thứ tự** lấy cận trên bé nhất, còn **phép giao theo thứ tự** lấy cận dưới lớn nhất. Khi mọi cặp phần tử đều có cả hai kết quả, tập có thứ tự đó được gọi là **dàn** (*lattice*).

Bài học này xây dựng khái niệm dàn từ thứ tự bộ phận, giải thích cách tìm hai phép toán trên, và liên hệ chúng với tập hợp, số nguyên, không gian vectơ và trạng thái chương trình.

## 1. Kiến thức cần dùng

Một **tập có thứ tự bộ phận** là cặp \((P,\leq)\), trong đó quan hệ \(\leq\) có ba tính chất:

- Phản xạ: \(x\leq x\).
- Phản đối xứng: nếu \(x\leq y\) và \(y\leq x\), thì \(x=y\).
- Bắc cầu: nếu \(x\leq y\) và \(y\leq z\), thì \(x\leq z\).

Hai phần tử có thể **không so sánh được**: cả \(x\leq y\) và \(y\leq x\) đều sai. Điều này xảy ra tự nhiên khi \(\leq\) biểu diễn “là tập con”, “chia hết” hoặc “chứa không nhiều thông tin hơn”.

Ví dụ, với thứ tự bao hàm trên tập hợp, \(\{a\}\) và \(\{b\}\) không so sánh được khi \(a\ne b\). Dàn không đòi hỏi mọi cặp phải so sánh được.

Trong bài, ký hiệu \(\leq\) biểu diễn thứ tự đang xét, không nhất thiết là thứ tự số học quen thuộc.

## 2. Cận trên, cận dưới và hai yêu cầu về tính tối ưu

Cho \(x,y\in P\).

Một phần tử \(u\in P\) là **cận trên** của \(x,y\) nếu:

\[
x\leq u\quad\text{và}\quad y\leq u.
\]

Một phần tử \(l\in P\) là **cận dưới** của \(x,y\) nếu:

\[
l\leq x\quad\text{và}\quad l\leq y.
\]

Gọi hai tập cận tương ứng là:

\[
U(x,y)=\{u\in P\mid x\leq u\text{ và }y\leq u\},
\]

\[
L(x,y)=\{l\in P\mid l\leq x\text{ và }l\leq y\}.
\]

Chỉ có cận trên và cận dưới chưa đủ để định nghĩa phép hợp, phép giao. Ta cần một phần tử tối ưu theo nghĩa mạnh hơn:

| Khái niệm | Điều kiện cần kiểm tra |
|---|---|
| Cận trên bé nhất \(j\) | \(j\in U(x,y)\), và \(j\leq u\) với mọi \(u\in U(x,y)\) |
| Cận dưới lớn nhất \(m\) | \(m\in L(x,y)\), và \(l\leq m\) với mọi \(l\in L(x,y)\) |

“Bé nhất” nghĩa là đứng dưới **mọi** cận trên khác. “Lớn nhất” nghĩa là đứng trên **mọi** cận dưới khác.

### 2.1. Phân biệt bé nhất với tối tiểu

Một cận trên **tối tiểu** là cận trên mà ta không thể hạ xuống một cận trên khác nhỏ hơn nó. Có thể tồn tại nhiều cận trên tối tiểu không so sánh được với nhau.

Cận trên **bé nhất** phải nhỏ hơn hoặc bằng tất cả các cận trên. Vì thế, nếu có hai cận trên tối tiểu khác nhau, chúng không thể cùng là cận trên bé nhất.

Tương tự, “cận dưới tối đại” chưa đủ để kết luận đó là cận dưới lớn nhất.

### 2.2. Cận tối ưu nếu tồn tại thì duy nhất

Giả sử \(j\) và \(j'\) đều là cận trên bé nhất của cùng cặp \(x,y\). Theo định nghĩa:

\[
j\leq j'\quad\text{và}\quad j'\leq j.
\]

Tính phản đối xứng cho \(j=j'\). Chứng minh cho cận dưới lớn nhất hoàn toàn tương tự.

Tính duy nhất này cho phép ta xem mỗi phép toán là một hàm: một cặp đầu vào có đúng một kết quả khi cận tối ưu tồn tại.

## 3. Định nghĩa phép hợp và phép giao theo thứ tự

### 3.1. Phép hợp — join

Nếu \(x,y\) có cận trên bé nhất, ta ký hiệu:

\[
x\vee y=\sup\{x,y\}.
\]

Đọc là “hợp của \(x\) và \(y\) theo thứ tự”, hoặc *join*.

Định nghĩa tương đương với hai nhóm điều kiện:

\[
x\leq x\vee y,\qquad y\leq x\vee y,
\]

và:

\[
\bigl(x\leq u\text{ và }y\leq u\bigr)
\Longrightarrow x\vee y\leq u.
\]

Nói cách khác, \(x\vee y\) là một cách bao quát cả hai đầu vào, với mức tăng nhỏ nhất mà thứ tự cho phép.

### 3.2. Phép giao — meet

Nếu \(x,y\) có cận dưới lớn nhất, ta ký hiệu:

\[
x\wedge y=\inf\{x,y\}.
\]

Đọc là “giao của \(x\) và \(y\) theo thứ tự”, hoặc *meet*.

Hai nhóm điều kiện định nghĩa là:

\[
x\wedge y\leq x,\qquad x\wedge y\leq y,
\]

và:

\[
\bigl(l\leq x\text{ và }l\leq y\bigr)
\Longrightarrow l\leq x\wedge y.
\]

Kết quả là phần tử lớn nhất vẫn nằm dưới cả hai đầu vào.

### 3.3. Cách trình bày một chứng minh đúng

Để chứng minh \(c=x\vee y\), phải chứng minh đủ hai bước:

1. \(c\) là cận trên: \(x\leq c\) và \(y\leq c\).
2. \(c\) là cận trên bé nhất: với mọi cận trên \(u\), ta có \(c\leq u\).

Với \(c=x\wedge y\), đảo chiều các bất đẳng thức. Một phép tính cho ra phần tử “có vẻ hợp lý” chỉ mới là phỏng đoán nếu chưa kiểm tra tính tối ưu.

## 4. Khi nào một tập có thứ tự là dàn?

Một **dàn** là một tập có thứ tự bộ phận không rỗng \((P,\leq)\), sao cho mọi cặp \(x,y\in P\) đều có cả \(x\vee y\) lẫn \(x\wedge y\).

Nếu chỉ bảo đảm mọi cặp có phép hợp, ta có **nửa dàn hợp**. Nếu chỉ bảo đảm mọi cặp có phép giao, ta có **nửa dàn giao**.

Điểm cần nhớ là điều kiện “mọi cặp”. Một số cặp tính được hợp và giao không đủ để kết luận toàn bộ cấu trúc là dàn.

Nếu \(x\leq y\), hai phép toán được xác định ngay:

\[
x\vee y=y,\qquad x\wedge y=x.
\]

Vì vậy, mọi tập có thứ tự toàn phần không rỗng đều là dàn: phép hợp chọn phần tử lớn hơn, phép giao chọn phần tử nhỏ hơn.

Tuy nhiên, những ví dụ quan trọng của dàn thường có nhiều phần tử không so sánh được.

## 5. Ví dụ nền tảng: dàn tập con

Cho một tập nền \(S\). Xét tập lũy thừa \(\mathcal P(S)\), với thứ tự \(\subseteq\).

Với mọi \(A,B\subseteq S\):

\[
A\vee B=A\cup B,\qquad A\wedge B=A\cap B.
\]

Ở đây, phép hợp và phép giao theo thứ tự trùng với phép hợp, phép giao tập hợp quen thuộc.

### 5.1. Vì sao hợp tập hợp là join?

Trước hết:

\[
A\subseteq A\cup B,\qquad B\subseteq A\cup B.
\]

Vậy \(A\cup B\) là một cận trên.

Nếu \(U\) là cận trên bất kỳ, tức \(A\subseteq U\) và \(B\subseteq U\), thì mọi phần tử của \(A\cup B\) đều thuộc \(U\). Suy ra:

\[
A\cup B\subseteq U.
\]

Đó chính là điều kiện cận trên bé nhất.

Với giao, ta dùng \(A\cap B\subseteq A,B\), cùng tính chất: nếu \(L\subseteq A\) và \(L\subseteq B\) thì \(L\subseteq A\cap B\).

### 5.2. Tính trực tiếp trên một tập nhỏ

Cho \(S=\{a,b,c\}\), \(A=\{a,b\}\), \(B=\{b,c\}\). Khi đó:

\[
A\vee B=\{a,b,c\},\qquad A\wedge B=\{b\}.
\]

Ta có chuỗi so sánh:

\[
A\wedge B\subseteq A\subseteq A\vee B,
\qquad
A\wedge B\subseteq B\subseteq A\vee B.
\]

Hai đầu vào không so sánh được, nhưng vẫn có kết quả hợp và giao duy nhất.

### 5.3. Thứ tự quyết định ý nghĩa của phép toán

Trên cùng tập \(\mathcal P(S)\), nếu thay thứ tự bằng **bao hàm ngược**:

\[
A\preceq B\iff A\supseteq B,
\]

thì:

\[
A\vee_{\preceq}B=A\cap B,
\qquad
A\wedge_{\preceq}B=A\cup B.
\]

Tên “hợp theo thứ tự” không tự động có nghĩa là hợp tập hợp. Phải xác định thứ tự trước khi xác định phép toán.

## 6. Ví dụ số học: dàn chia hết

Xét tập các số nguyên dương \(\mathbb N_{>0}\), với thứ tự:

\[
a\preceq b\iff a\mid b.
\]

Quan hệ này là thứ tự bộ phận. Ví dụ \(2\preceq 6\), nhưng \(2\) và \(3\) không so sánh được theo quan hệ chia hết.

Trong thứ tự này:

\[
a\wedge b=\gcd(a,b),
\qquad
a\vee b=\operatorname{lcm}(a,b).
\]

Lý do:

- Cận dưới của \(a,b\) là các ước chung. Ước chung lớn nhất theo thứ tự chia hết là \(\gcd(a,b)\): \(\gcd(a,b)\) chia hết cho mọi ước chung.
- Cận trên là các bội chung. Bội chung nhỏ nhất theo thứ tự chia hết là \(\operatorname{lcm}(a,b)\): mọi bội chung đều chia hết cho nó.

Với \(a=12\), \(b=18\):

\[
12\wedge18=6,\qquad12\vee18=36.
\]

Chú ý rằng phép giao không chọn \(\min(12,18)=12\), còn phép hợp không chọn \(\max(12,18)=18\). Thứ tự đang dùng là chia hết, nên phải kiểm tra bằng quan hệ chia hết.

Nếu phân tích thừa số nguyên tố:

\[
a=\prod_p p^{\alpha_p},\qquad b=\prod_p p^{\beta_p},
\]

thì:

\[
a\wedge b=\prod_p p^{\min(\alpha_p,\beta_p)},
\qquad
a\vee b=\prod_p p^{\max(\alpha_p,\beta_p)}.
\]

Nhìn theo các số mũ, meet và join trở thành phép lấy min và max trên từng tọa độ. Đây là một ví dụ về cách đổi biểu diễn để làm rõ cấu trúc toán học.

## 7. Đọc phép hợp và phép giao từ sơ đồ Hasse

Trong sơ đồ Hasse, phần tử lớn hơn được đặt cao hơn. Một cạnh thể hiện quan hệ phủ; các quan hệ suy ra bằng bắc cầu được lược bỏ.

Ví dụ sau biểu diễn \(\mathcal P(\{a,b\})\) theo bao hàm:

```text
            {a,b}
            /   \
          {a}   {b}
            \   /
              ∅
```

Để tìm \(\{a\}\vee\{b\}\), xét tất cả phần tử nằm phía trên cả hai, kể cả các đường đi nhiều cạnh. Phần tử bé nhất trong số đó là \(\{a,b\}\).

Để tìm \(\{a\}\wedge\{b\}\), xét các phần tử phía dưới cả hai. Phần tử lớn nhất trong số đó là \(\varnothing\).

Chiều cao trong hình chỉ giúp trực quan hóa. Không được dùng khoảng cách hình học, độ dài cạnh hoặc cách đặt ngang để kết luận thứ tự.

### 7.1. Một cấu trúc có cận trên và cận dưới nhưng vẫn không là dàn

Xét sáu phần tử \(0,a,b,u,v,1\), với các quan hệ phủ:

```text
              1
             / \
            u   v
            |\ /|
            | X |
            |/ \|
            a   b
             \ /
              0
```

Các cạnh ở giữa có nghĩa là cả \(a\) lẫn \(b\) đều nằm dưới cả \(u\) lẫn \(v\). Điểm giao nét vẽ không phải là một phần tử. Ngoài các quan hệ suy ra bằng bắc cầu, \(a,b\) không so sánh được và \(u,v\) không so sánh được.

Với cặp \(a,b\):

\[
U(a,b)=\{u,v,1\}.
\]

Hai phần tử \(u,v\) đều là cận trên tối tiểu. Không phần tử nào trong chúng nằm dưới phần tử còn lại. Vì thế, tập các cận trên không có phần tử bé nhất và \(a\vee b\) không tồn tại.

Phần tử \(1\) cũng không phải join: nó là cận trên, nhưng không nhỏ hơn hoặc bằng \(u\) và \(v\).

Đối ngẫu lại, \(u,v\) có các cận dưới \(0,a,b\), nhưng không có cận dưới lớn nhất. Do đó \(u\wedge v\) không tồn tại.

Cấu trúc này có cả phần tử nhỏ nhất lẫn lớn nhất, nhưng vẫn không là dàn.

## 8. Các quy luật cơ bản của dàn

Khi join và meet tồn tại với mọi cặp, chúng tuân theo các quy luật sau.

| Quy luật | Phép hợp | Phép giao |
|---|---|---|
| Giao hoán | \(x\vee y=y\vee x\) | \(x\wedge y=y\wedge x\) |
| Kết hợp | \((x\vee y)\vee z=x\vee(y\vee z)\) | \((x\wedge y)\wedge z=x\wedge(y\wedge z)\) |
| Lũy đẳng | \(x\vee x=x\) | \(x\wedge x=x\) |
| Hấp thụ | \(x\vee(x\wedge y)=x\) | \(x\wedge(x\vee y)=x\) |

### 8.1. Vì sao phép hợp có tính kết hợp?

Cả \((x\vee y)\vee z\) lẫn \(x\vee(y\vee z)\) đều là cận trên bé nhất của bộ ba \(x,y,z\).

Thật vậy, đặt \(j=(x\vee y)\vee z\). Ta có \(x,y\leq x\vee y\leq j\) và \(z\leq j\), nên \(j\) là cận trên của cả ba.

Nếu \(u\) là cận trên của \(x,y,z\), từ \(x,y\leq u\) suy ra \(x\vee y\leq u\). Kết hợp \(z\leq u\), ta được \(j\leq u\).

Chứng minh cho cách đặt ngoặc còn lại tương tự. Tính duy nhất của cận trên bé nhất cho hai kết quả bằng nhau.

Nhờ tính kết hợp, ta có thể viết \(x\vee y\vee z\) mà không cần chỉ rõ dấu ngoặc. Điều này áp dụng cho một số hữu hạn phần tử, chưa tự động áp dụng cho một họ vô hạn.

### 8.2. Tại sao có luật hấp thụ?

Vì \(x\wedge y\leq x\), hợp của \(x\) với phần tử nhỏ hơn hoặc bằng nó chính là \(x\):

\[
x\vee(x\wedge y)=x.
\]

Tương tự, \(x\leq x\vee y\), nên:

\[
x\wedge(x\vee y)=x.
\]

Hai luật hấp thụ gắn hai phép toán lại với nhau. Chỉ có hai phép toán giao hoán, kết hợp và lũy đẳng chưa đủ để kết luận chúng cùng tạo nên một dàn.

### 8.3. Khôi phục quan hệ thứ tự từ phép toán

Trong một dàn:

\[
x\leq y
\iff x\wedge y=x
\iff x\vee y=y.
\]

Công thức này rất hữu ích để đổi một mệnh đề về thứ tự thành một đẳng thức đại số, hoặc kiểm tra xem phép toán được cài đặt có phù hợp với thứ tự dự định hay không.

### 8.4. Tính đơn điệu

Nếu \(x\leq y\), thì với mọi \(z\):

\[
x\vee z\leq y\vee z,
\qquad
x\wedge z\leq y\wedge z.
\]

Ví dụ, \(y\vee z\) nằm trên \(y\), nên cũng nằm trên \(x\), đồng thời nằm trên \(z\). Vì \(x\vee z\) là cận trên bé nhất của \(x,z\), ta có \(x\vee z\leq y\vee z\).

Suy ra, nếu \(x\leq x'\) và \(y\leq y'\), thì:

\[
x\vee y\leq x'\vee y',
\qquad
x\wedge y\leq x'\wedge y'.
\]

Tăng các đầu vào theo thứ tự không làm kết quả giảm.

## 9. Dàn không tự động có tính phân phối

Trong dàn tập con, ta quen với:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

Nhưng một dàn bất kỳ không nhất thiết thỏa mãn:

\[
x\wedge(y\vee z)=(x\wedge y)\vee(x\wedge z).
\]

Ví dụ, xét dàn có đáy \(0\), đỉnh \(1\), và ba phần tử \(a,b,c\) nằm giữa, đôi một không so sánh được. Mỗi phần tử ở giữa phủ \(0\) và được \(1\) phủ. Với hai phần tử giữa khác nhau, join là \(1\) và meet là \(0\).

Khi đó:

\[
a\wedge(b\vee c)=a\wedge1=a,
\]

nhưng:

\[
(a\wedge b)\vee(a\wedge c)=0\vee0=0.
\]

Do \(a\ne0\), luật phân phối sai trong dàn này.

Một dàn thỏa hai luật phân phối được gọi là **dàn phân phối**. Khi biến đổi biểu thức, chỉ dùng quy luật đã được bảo đảm cho cấu trúc đang xét. Các luật giao hoán, kết hợp, lũy đẳng và hấp thụ luôn đúng trong dàn; phân phối là điều kiện bổ sung.

## 10. Phần tử đáy, phần tử đỉnh và hợp/giao của nhiều phần tử

Nếu tồn tại phần tử nhỏ hơn hoặc bằng mọi phần tử, ta gọi đó là **đáy**, ký hiệu \(\bot\). Nếu tồn tại phần tử lớn hơn hoặc bằng mọi phần tử, ta gọi đó là **đỉnh**, ký hiệu \(\top\).

Dàn có cả đáy và đỉnh được gọi là **dàn bị chặn**. Khi đó:

\[
x\vee\bot=x,\qquad x\wedge\top=x,
\]

\[
x\wedge\bot=\bot,\qquad x\vee\top=\top.
\]

Ví dụ, trong \(\mathcal P(S)\) theo bao hàm:

\[
\bot=\varnothing,\qquad \top=S.
\]

Không phải mọi dàn đều có đáy hoặc đỉnh. Tập số nguyên \(\mathbb Z\) theo thứ tự thông thường là dàn với meet là min, join là max, nhưng không có số nguyên nhỏ nhất hay lớn nhất.

### 10.1. Trường hợp hữu hạn

Mọi dàn hữu hạn không rỗng đều có đáy và đỉnh. Nếu các phần tử là \(x_1,\ldots,x_n\), ta có:

\[
\bot=x_1\wedge\cdots\wedge x_n,
\qquad
\top=x_1\vee\cdots\vee x_n.
\]

Tính kết hợp giúp các biểu thức xác định rõ. Mỗi phần tử trong dàn nằm trên \(\bot\) và dưới \(\top\).

### 10.2. Từ từng cặp đến một họ bất kỳ

Với tập con \(A\subseteq P\), nếu cận trên bé nhất tồn tại, ta viết \(\bigvee A\). Nếu cận dưới lớn nhất tồn tại, ta viết \(\bigwedge A\).

Một **dàn đầy đủ** là tập có thứ tự mà mọi tập con, kể cả tập rỗng, đều có cả hai cận này.

Trong dàn đầy đủ:

\[
\bigvee\varnothing=\bot,
\qquad
\bigwedge\varnothing=\top.
\]

Để hiểu trường hợp rỗng, hãy dùng định nghĩa: mọi phần tử đều là cận trên của tập rỗng, nên cận trên bé nhất của nó chính là phần tử nhỏ nhất toàn bộ dàn. Lập luận đối ngẫu cho meet.

Mọi dàn hữu hạn không rỗng đều đầy đủ. Với dàn vô hạn, có join và meet cho từng cặp chưa đủ. Chẳng hạn \(\mathbb Z\) là dàn nhưng \(\{0,1,2,\ldots\}\) không có cận trên trong \(\mathbb Z\), nên không có join ở đó.

## 11. Khi phần tử là tập hợp nhưng join không phải phép hợp thông thường

Giả sử \(V\) là một không gian vectơ. Xét tất cả không gian con của \(V\), sắp theo bao hàm.

Với hai không gian con \(U,W\):

\[
U\wedge W=U\cap W,
\]

nhưng:

\[
U\vee W=U+W
=\operatorname{span}(U\cup W).
\]

Nguyên nhân là hợp tập hợp \(U\cup W\) có thể không còn là không gian con, trong khi kết quả join bắt buộc phải thuộc tập các phần tử đang xét.

Ví dụ, trong \(\mathbb R^2\), đặt:

\[
U=\{(t,0)\mid t\in\mathbb R\},
\qquad
W=\{(0,t)\mid t\in\mathbb R\}.
\]

Hợp \(U\cup W\) gồm hai trục tọa độ. Nó chứa \((1,0)\) và \((0,1)\) nhưng không chứa tổng \((1,1)\), nên không là không gian con.

Không gian con nhỏ nhất chứa cả hai trục là toàn bộ \(\mathbb R^2\). Vì thế:

\[
U\vee W=\mathbb R^2,
\qquad
U\wedge W=\{(0,0)\}.
\]

Bài học chung: cần kiểm tra kết quả có nằm trong miền đang xét hay không. Nếu miền gồm các đối tượng có điều kiện đóng, join thường phải bổ sung những phần tử cần thiết để giữ điều kiện đó.

## 12. Ứng dụng: kết hợp kết quả phân tích chương trình

Giả sử một công cụ phân tích theo dõi tập giá trị mà biến `x` **có thể** nhận. Với tập giá trị hữu hạn \(S\), miền trạng thái là \(\mathcal P(S)\), theo bao hàm.

Một nhánh cho kết quả \(A\), nhánh còn lại cho kết quả \(B\). Sau khi hai nhánh nhập lại, tập các giá trị có thể xảy ra là:

\[
A\vee B=A\cup B.
\]

Nếu dùng giao ở bước này, công cụ có thể bỏ sót giá trị chỉ xuất hiện trên một nhánh.

Ví dụ:

```java
int x;
if (condition) {
    x = 1;
} else {
    x = 2;
}
// x có thể là 1 hoặc 2: {1} ∨ {2} = {1, 2}.
```

Meet xuất hiện khi ta kết hợp hai ràng buộc đồng thời trên cùng giá trị. Nếu một ràng buộc cho phép tập \(A\), ràng buộc khác cho phép tập \(B\), thì các giá trị đáp ứng cả hai nằm trong:

\[
A\wedge B=A\cap B.
\]

Chẳng hạn \(A=\{1,2,3\}\), \(B=\{2,3,4\}\), nên kết hợp hai ràng buộc cho \(\{2,3\}\).

Ý nghĩa của “trạng thái lớn hơn” cần được phát biểu rõ: ở mô hình này, tập lớn hơn chứa nhiều khả năng hơn và cho thông tin kém chính xác hơn về giá trị thực. Nếu một hệ thống dùng thứ tự biểu diễn độ chính xác theo chiều ngược lại, tên join và meet cũng đổi tương ứng.

### 12.1. Dùng bitmask để biểu diễn dàn tập con hữu hạn

Khi tập nền có ba phần tử, mỗi tập con có thể biểu diễn bằng ba bit. Bit 0 ứng với phần tử thứ nhất, bit 1 ứng với phần tử thứ hai, bit 2 ứng với phần tử thứ ba.

```java
public class PermissionLattice {
    private static final int READ = 1;       // 001
    private static final int WRITE = 1 << 1; // 010
    private static final int EXECUTE = 1 << 2; // 100

    static boolean lessOrEqual(int a, int b) {
        return (a & b) == a; // a là tập con của b
    }

    static int join(int a, int b) {
        return a | b;
    }

    static int meet(int a, int b) {
        return a & b;
    }

    public static void main(String[] args) {
        int a = READ | WRITE;    // 011
        int b = WRITE | EXECUTE; // 110

        System.out.println(join(a, b)); // 7: 111
        System.out.println(meet(a, b)); // 2: 010
        System.out.println(lessOrEqual(a, join(a, b))); // true
        System.out.println(lessOrEqual(meet(a, b), b)); // true
    }
}
```

Miền hợp lệ trong ví dụ là các mask từ `0` đến `7`; các hàm giả định đầu vào thuộc miền này. Số nguyên được dùng làm biểu diễn, còn thứ tự toán học vẫn là bao hàm tập bit. Chẳng hạn mask `3` và mask `4` không so sánh được theo `lessOrEqual`, mặc dù `3 < 4` đúng theo số học.

Khi tập nền lớn hơn khả năng biểu diễn của một số nguyên, có thể dùng `BitSet` hoặc cấu trúc tập hợp. Ý tưởng toán học không đổi: xác định miền, xác định thứ tự, rồi chứng minh thao tác cài đặt đúng cận tối ưu.

## 13. Cách kiểm tra một cấu trúc hữu hạn có phải dàn

Với một tập hữu hạn \(P\) gồm \(n\) phần tử và quan hệ thứ tự đã xác định, có thể kiểm tra trực tiếp cho mỗi cặp \(x,y\):

1. Liệt kê \(U(x,y)\).
2. Tìm phần tử \(j\in U(x,y)\) sao cho \(j\leq u\) với mọi \(u\in U(x,y)\).
3. Liệt kê \(L(x,y)\).
4. Tìm phần tử \(m\in L(x,y)\) sao cho \(l\leq m\) với mọi \(l\in L(x,y)\).
5. Nếu có cặp thiếu một trong hai phần tử, cấu trúc không là dàn. Nếu mọi cặp đều đạt, cấu trúc là dàn.

Mã giả cho phép hợp:

```text
findJoin(P, leq, x, y):
    upperBounds = []
    for u in P:
        if leq(x, u) and leq(y, u):
            upperBounds.add(u)

    for candidate in upperBounds:
        if for every u in upperBounds: leq(candidate, u):
            return candidate

    return DOES_NOT_EXIST
```

Trong mã giả, `leq` phải là quan hệ thứ tự đầy đủ. Nếu đầu vào là sơ đồ Hasse, cần suy ra khả năng đi tới để lấy quan hệ bắc cầu, đồng thời thêm quan hệ phản xạ; chỉ kiểm tra cạnh trực tiếp sẽ cho kết quả sai.

Với bảng tra quan hệ mất \(O(1)\) cho mỗi lần gọi `leq`, cách duyệt trên tốn \(O(n^2)\) cho một cặp và \(O(n^4)\) khi kiểm tra mọi cặp. Đây là cách trực tiếp, dễ đối chiếu với định nghĩa; một miền cụ thể như tập bit hoặc chia hết thường có công thức hiệu quả hơn nhiều.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách sửa |
|---|---|
| Hai phần tử không so sánh được thì không có join hoặc meet | Dàn tập con cho rất nhiều cặp không so sánh được nhưng vẫn có cả hai phép toán |
| Tìm được cận trên là tìm được join | Cần chứng minh nó nhỏ hơn hoặc bằng mọi cận trên khác |
| Cận trên tối tiểu luôn là cận trên bé nhất | Có thể có nhiều cận trên tối tiểu không so sánh được |
| Có đáy và đỉnh thì chắc chắn là dàn | Các cặp ở giữa vẫn có thể thiếu cận tối ưu |
| Join luôn là hợp tập hợp | Phép toán phụ thuộc vào thứ tự và miền; không gian con dùng tổng không gian |
| Meet luôn là min số học | Với thứ tự chia hết, meet là gcd |
| Có join và meet từng cặp thì có cho mọi tập con | Điều này đúng với dàn hữu hạn không rỗng, nhưng cần thêm điều kiện trong trường hợp vô hạn |
| Mọi dàn đều phân phối | Dàn năm phần tử với ba phần tử giữa đôi một không so sánh được là phản ví dụ |

## 15. Bài tập tự kiểm tra

### Bài 1. Tập con

Trong \(\mathcal P(\{1,2,3,4\})\) theo bao hàm, cho:

\[
A=\{1,3\},\qquad B=\{2,3\}.
\]

Tìm \(A\vee B\), \(A\wedge B\), và xác định \(A,B\) có so sánh được không.

**Đáp án:** \(A\vee B=\{1,2,3\}\), \(A\wedge B=\{3\}\). Hai tập không so sánh được vì \(1\in A\setminus B\) và \(2\in B\setminus A\).

### Bài 2. Chia hết

Trong các số nguyên dương theo quan hệ chia hết, tìm \(8\vee12\) và \(8\wedge12\).

**Đáp án:** \(8\vee12=24\), \(8\wedge12=4\). Mọi bội chung của \(8,12\) đều chia hết cho \(24\); số \(4\) chia hết cho mọi ước chung của chúng.

### Bài 3. Thiếu cận trên

Xét \(P=\{\varnothing,\{a\},\{b\}\}\), sắp theo bao hàm. Cấu trúc này có phải dàn không?

**Đáp án:** Không. Cặp \(\{a\},\{b\}\) có meet là \(\varnothing\), nhưng không có cận trên trong \(P\), nên không có join. Tập \(\{a,b\}\) không thuộc miền nên không được chọn làm kết quả.

### Bài 4. Đổi chiều thứ tự

Trên \(\mathcal P(S)\) theo bao hàm ngược, đáy và đỉnh là gì?

**Đáp án:** \(\bot=S\), \(\top=\varnothing\). Theo thứ tự này, \(S\) nhỏ hơn hoặc bằng mọi tập con, còn \(\varnothing\) lớn hơn hoặc bằng mọi tập con.

### Bài 5. Chứng minh một bất đẳng thức

Trong một dàn bất kỳ, chứng minh:

\[
(x\wedge y)\vee(x\wedge z)
\leq x\wedge(y\vee z).
\]

**Gợi ý và lời giải:** Ta có \(x\wedge y\leq x\) và \(x\wedge y\leq y\leq y\vee z\). Vì vậy \(x\wedge y\) là cận dưới của \(x\) và \(y\vee z\), nên nó nhỏ hơn hoặc bằng \(x\wedge(y\vee z)\). Lập luận tương tự cho \(x\wedge z\). Vế phải là một cận trên của hai phần tử ở vế trái, nên join của chúng không vượt quá vế phải.

Dấu bằng chưa được bảo đảm: đó chính là một trong những điểm cần thêm tính phân phối.

## 16. Các mốc cần nắm

Một dàn được quyết định bởi miền phần tử và thứ tự trên miền đó. Join \(x\vee y\) là cận trên bé nhất; meet \(x\wedge y\) là cận dưới lớn nhất. Cả hai cần tồn tại cho mọi cặp.

Để giải một bài toán, hãy bắt đầu bằng việc phát biểu rõ thứ tự, xác định các cận, rồi chứng minh tính bé nhất hoặc lớn nhất. Cách làm này dùng được cho tập hợp, chia hết, không gian con và các miền trạng thái chương trình, đồng thời giúp phát hiện các phép kết hợp có vẻ tự nhiên nhưng không phù hợp với cấu trúc đang xét.