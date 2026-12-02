# Hạn chế miền, mở rộng hàm và đổi miền giá trị

Một quy tắc gán có thể được dùng trên một phần đầu vào ban đầu, được bổ sung cho các đầu vào mới hoặc được khai báo với một tập đầu ra khác. Ba thao tác này có điều kiện và hệ quả khác nhau.

Ví dụ, bình phương trên số thực gán cùng giá trị cho 2 và \(-2\). Nếu chỉ xét đầu vào không âm, sự trùng đó biến mất. Nếu đồng thời khai báo đối miền là các số không âm, hàm mới có một hàm ngược là căn bậc hai không âm.

Bài học thuộc chương **Hàm số**, tập trung vào cách thay đổi miền một cách chính xác và những tính chất được giữ hoặc thay đổi trong quá trình đó.

## 1. Giữ rõ miền xác định, đối miền và tập ảnh

Với:

\[
f:A\rightarrow B,
\]

\(A\) là miền xác định, \(B\) là đối miền, còn:

\[
f(A)=\{f(a):a\in A\}
\]

là tập ảnh thực sự. Luôn có \(f(A)\subseteq B\).

Thuật ngữ “miền giá trị” đôi khi được dùng cho đối miền hoặc tập ảnh tùy tài liệu. Trong bài này:

- Thay tập bên phải trong khai báo mũi tên được gọi rõ là **đổi đối miền**.
- Tập ảnh luôn được xác định từ miền đầu vào và các giá trị mà hàm gán.

Nếu giữ nguyên miền và mọi giá trị đầu ra, không thể tùy ý tuyên bố một tập ảnh mới. Ta có thể chọn đối miền khác phù hợp, nhưng tập ảnh thật sự không đổi.

## 2. Hạn chế miền của hàm

Cho \(D\subseteq A\). **Hạn chế của \(f\) trên \(D\)**, ký hiệu \(f|_D\), là hàm:

\[
\boxed{f|_D:D\rightarrow B,
\qquad (f|_D)(x)=f(x)\text{ với mọi }x\in D.}
\]

Thao tác này giữ nguyên cách gán trên các đầu vào còn lại và loại những đầu vào ngoài \(D\) khỏi miền đang xét.

Tập ảnh mới là:

\[
(f|_D)(D)=f(D)\subseteq f(A).
\]

Tập ảnh có thể nhỏ đi hoặc giữ nguyên, tùy việc các giá trị bị loại còn được tạo bởi đầu vào khác hay không.

### Ví dụ

Cho \(f:\mathbb R\rightarrow\mathbb R\), \(f(x)=x^2\).

Nếu hạn chế trên \(D=[0,+\infty)\), quy tắc vẫn là \(x^2\), và tập ảnh vẫn là \([0,+\infty)\). Các đầu vào âm bị loại nhưng mọi bình phương không âm vẫn có đầu vào không âm tạo ra.

Nếu hạn chế trên \(E=[0,2]\), tập ảnh trở thành \([0,4]\).

Đối miền ở cả hai hạn chế vẫn là \(\mathbb R\), trừ khi ta thực hiện thêm thao tác đổi đối miền.

## 3. Một số tính chất của hạn chế miền

Ta có:

\[
f|_A=f.
\]

Nếu \(D\subseteq E\subseteq A\), thì:

\[
(f|_E)|_D=f|_D.
\]

Hạn chế nhiều lần về cùng tập đầu vào cho cùng kết quả, vì mọi giá trị được giữ đều bằng giá trị ban đầu của \(f\).

Nếu \(D=\varnothing\), hạn chế là hàm rỗng từ \(\varnothing\) đến \(B\), có tập ảnh rỗng.

### Hạn chế có thể loại các đầu vào gây trùng kết quả

Hàm đơn ánh thỏa:

\[
f(x)=f(y)\rightarrow x=y.
\]

Nếu \(f\) đã đơn ánh trên \(A\), nó vẫn đơn ánh khi hạn chế trên bất kỳ \(D\subseteq A\), vì điều kiện cũ áp dụng cho mọi cặp còn lại.

Một hàm không đơn ánh có thể trở nên đơn ánh sau hạn chế. Bình phương trên \(\mathbb R\) không đơn ánh, nhưng trên \([0,+\infty)\) thì đơn ánh.

### Hạn chế có thể làm mất toàn ánh

Hàm toàn ánh đến \(B\) khi \(f(A)=B\). Sau hạn chế, ảnh \(f(D)\) có thể không còn phủ hết \(B\).

Ví dụ, hàm đồng nhất trên \(\mathbb R\) toàn ánh đến \(\mathbb R\). Hạn chế nó trên \([0,1]\), vẫn giữ đối miền \(\mathbb R\), thì ảnh chỉ là \([0,1]\), nên không còn toàn ánh.

Nếu một hàm chưa toàn ánh đến \(B\), việc chỉ thu hẹp miền không thể tạo thêm đầu ra để trở thành toàn ánh đến cùng \(B\).

## 4. Đổi đối miền mà giữ nguyên đầu vào và giá trị

Cho \(f:A\rightarrow B\). Muốn khai báo cùng quy tắc thành:

\[
f_C:A\rightarrow C,
\qquad f_C(a)=f(a),
\]

điều kiện cần và đủ là:

\[
\boxed{f(A)\subseteq C.}
\]

Mỗi giá trị thực sự được tạo ra phải thuộc đối miền mới.

Tập \(C\) không nhất thiết phải chứa toàn bộ đối miền cũ \(B\). Nó chỉ cần chứa tập ảnh. Tuy nhiên, chọn \(B\subseteq C\) là một cách tự động bảo đảm điều kiện.

### 4.1. Mở rộng đối miền

Nếu \(B\subseteq C\), có thể xem mọi giá trị của \(f\) là phần tử của \(C\). Miền đầu vào và ảnh không đổi.

Ví dụ:

\[
f:[0,+\infty)\rightarrow[0,+\infty),
\qquad f(x)=x^2
\]

có thể được khai báo với đối miền \(\mathbb R\). Mọi bình phương vẫn là giá trị hợp lệ, nhưng các số âm mới có trong đối miền không được đạt tới.

### 4.2. Thu hẹp đối miền

Nếu \(C\subseteq B\), cần kiểm tra không loại bất kỳ giá trị đầu ra thật nào.

Với bình phương trên \(\mathbb R\), có thể thu đối miền từ \(\mathbb R\) xuống \([0,+\infty)\), vì đó là toàn bộ tập ảnh.

Không thể thu xuống \([1,+\infty)\) trong khi vẫn giữ mọi đầu vào thực, vì \(f(0)=0\notin[1,+\infty)\).

### 4.3. Chọn chính tập ảnh làm đối miền

Luôn có khai báo phù hợp:

\[
\widehat f:A\rightarrow f(A),
\qquad \widehat f(a)=f(a).
\]

Hàm này toàn ánh theo định nghĩa tập ảnh. Thao tác không thay đổi sự bằng nhau của các giá trị \(f(x),f(y)\), nên tính đơn ánh giữ nguyên.

Nói chung, khi chỉ đổi đối miền và giữ nguyên miền đầu vào, toàn ánh được quyết định bởi việc đối miền mới có đúng bằng tập ảnh hay không.

## 5. Ví dụ tổng hợp: Bốn khai báo của hàm bình phương

Xét cùng quy tắc \(x\mapsto x^2\):

| Khai báo | Tập ảnh | Đơn ánh? | Toàn ánh đến đối miền đã ghi? |
|---|---|---|---|
| \(f:\mathbb R\rightarrow\mathbb R\) | \([0,+\infty)\) | Không | Không |
| \(g:[0,+\infty)\rightarrow\mathbb R\) | \([0,+\infty)\) | Có | Không |
| \(h:\mathbb R\rightarrow[0,+\infty)\) | \([0,+\infty)\) | Không | Có |
| \(k:[0,+\infty)\rightarrow[0,+\infty)\) | \([0,+\infty)\) | Có | Có |

Các lý do:

- Trên toàn \(\mathbb R\), 1 và \(-1\) cùng cho 1, nên không đơn ánh.
- Không giá trị âm nào là một bình phương thực.
- Trên miền không âm, mỗi \(y\ge0\) có đúng một đầu vào \(x=\sqrt y\ge0\) tạo ra nó.

Hàm \(k\) là song ánh, nên có hàm ngược:

\[
k^{-1}:[0,+\infty)\rightarrow[0,+\infty),
\qquad k^{-1}(y)=\sqrt y.
\]

Để đạt cấu trúc này từ \(f\), ta đã làm hai việc riêng: hạn chế miền và thu hẹp đối miền. Chỉ một trong hai thao tác chưa đủ để biến bình phương trên số thực thành song ánh.

Có thể chọn miền \((-\infty,0]\) thay cho \([0,+\infty)\), cùng đối miền không âm. Khi đó hàm ngược dùng \(-\sqrt y\). Việc chọn một nhánh cần được nêu rõ, không có một lựa chọn mặc nhiên cho mọi mục đích.

## 6. Mở rộng miền của hàm

Cho \(A\subseteq A'\). Hàm:

\[
F:A'\rightarrow B
\]

là một **mở rộng của \(f:A\rightarrow B\)** nếu:

\[
\boxed{F|_A=f.}
\]

Tức là:

\[
\forall a\in A,\ F(a)=f(a).
\]

Các đầu vào cũ phải giữ nguyên giá trị. Trên những đầu vào mới \(A'\setminus A\), phải gán thêm giá trị thuộc \(B\).

Nếu dùng đồ thị hàm:

\[
\Gamma_f=\{(a,f(a)):a\in A\},
\]

thì mở rộng giữ mọi cặp cũ và bổ sung cặp cho đầu vào mới. Với cùng đối miền, ta có \(\Gamma_f\subseteq\Gamma_F\).

Hạn chế và mở rộng là hai cách nhìn của cùng quan hệ: \(F\) mở rộng \(f\) khi \(f\) là hạn chế của \(F\) trên miền cũ.

## 7. Mở rộng thường không duy nhất

Giả sử \(B\ne\varnothing\) và chọn một \(b_0\in B\). Có thể định nghĩa:

\[
F(x)=
\begin{cases}
f(x) & \text{nếu }x\in A,\\
b_0 & \text{nếu }x\in A'\setminus A.
\end{cases}
\]

Hai miền không chồng nhau và phủ hết \(A'\), nên đây là một mở rộng hợp lệ.

Tuy nhiên, nếu \(B\) có nhiều phần tử, có thể có nhiều cách gán trên miền mới. Các yêu cầu bổ sung như giữ một phương trình, đơn ánh hoặc một quy luật cấu trúc có thể giới hạn hoặc loại bỏ những lựa chọn đó.

### Ví dụ hữu hạn

Cho:

\[
f:\{a\}\rightarrow\{1,2,3\},
\qquad f(a)=1.
\]

Mở rộng sang miền \(\{a,b\}\), ta có thể gán \(F(b)=1,2\) hoặc 3. Cả ba cách đều là mở rộng, vì vẫn giữ \(F(a)=1\).

Nếu thêm điều kiện đơn ánh, chỉ còn hai lựa chọn \(F(b)=2\) hoặc 3.

Với đối miền hữu hạn có \(k\ge1\) phần tử và có \(r\) đầu vào mới, nếu không có ràng buộc thêm thì có \(k^r\) cách mở rộng: mỗi đầu vào mới chọn độc lập một trong \(k\) đầu ra.

## 8. Ví dụ: Bổ sung giá trị tại một điểm khuyết

Cho:

\[
f:\mathbb R\setminus\{1\}\rightarrow\mathbb R,
\qquad f(x)=\frac{x^2-1}{x-1}.
\]

Trên miền ban đầu:

\[
f(x)=x+1.
\]

Muốn mở rộng sang toàn \(\mathbb R\), với mỗi \(c\in\mathbb R\), có thể định nghĩa:

\[
F_c(x)=
\begin{cases}
x+1 & \text{nếu }x\ne1,\\
c & \text{nếu }x=1.
\end{cases}
\]

Mọi \(F_c\) đều giữ giá trị cũ, nên đều là mở rộng xét thuần túy theo định nghĩa hàm.

Nếu thêm yêu cầu tiếp tục công thức \(x+1\) tại mọi đầu vào thực, phải chọn \(c=2\). Khi đó có thể viết gọn \(F_2(x)=x+1\) trên toàn \(\mathbb R\).

Phép rút gọn phân thức không tự gán thêm giá trị ở 1. Để có hàm trên miền lớn hơn, ta đã thực hiện một bước định nghĩa mở rộng.

Một hàm như \(G(x)=x+2\) trên \(\mathbb R\) không phải mở rộng của \(f\), vì nó thay cả các giá trị cũ; chẳng hạn \(G(0)=2\) nhưng \(f(0)=1\).

## 9. Mở rộng hàm và giữ một yêu cầu bổ sung

Xét hàm căn không âm:

\[
f:[0,+\infty)\rightarrow\mathbb R,
\qquad f(x)=\sqrt x.
\]

Có thể mở rộng thành một hàm thực trên toàn \(\mathbb R\) bằng quy tắc:

\[
F(x)=
\begin{cases}
\sqrt x & \text{nếu }x\ge0,\\
0 & \text{nếu }x<0.
\end{cases}
\]

Đây là mở rộng hợp lệ vì giữ nguyên mọi giá trị của \(f\).

Nhưng không có mở rộng \(H:\mathbb R\rightarrow\mathbb R\) vừa giữ hàm cũ vừa thỏa:

\[
H(x)^2=x\quad\text{với mọi }x\in\mathbb R.
\]

Thật vậy, tại \(x=-1\), bình phương một số thực không thể bằng \(-1\).

Vì thế cần phân biệt:

- Tồn tại một hàm mở rộng theo nghĩa giữ giá trị cũ.
- Tồn tại một hàm mở rộng còn thỏa toàn bộ tính chất bổ sung được yêu cầu.

Câu hỏi thứ hai có thể có câu trả lời khác câu hỏi thứ nhất.

## 10. Ảnh hưởng của mở rộng miền đến tính chất hàm

Với \(F:A'\rightarrow B\) mở rộng \(f:A\rightarrow B\):

\[
f(A)\subseteq F(A').
\]

Đầu ra cũ vẫn được đạt tới; đầu vào mới có thể thêm giá trị ảnh hoặc chỉ lặp lại giá trị đã có.

### Toàn ánh được giữ nếu đối miền không đổi

Nếu \(f(A)=B\), thì \(F(A')=B\), vì các đầu vào cũ vẫn cung cấp mọi giá trị trong \(B\). Hàm mở rộng không mất toàn ánh đến cùng đối miền.

Một hàm chưa toàn ánh có thể trở nên toàn ánh khi các đầu vào mới lấp đầy giá trị còn thiếu.

### Đơn ánh có thể bị mất

Một đầu vào mới nhận giá trị đã có ở một đầu vào cũ sẽ tạo trùng kết quả, nên có thể phá đơn ánh.

Ngược lại, nếu \(f\) đã không đơn ánh, một mở rộng giữ nguyên các giá trị cũ không thể sửa sự trùng đó.

### Mở rộng đơn ánh có thể cần thêm đầu ra

Cho hàm song ánh:

\[
f:\{a,b\}\rightarrow\{1,2\},
\qquad f(a)=1,\quad f(b)=2.
\]

Muốn thêm đầu vào \(c\) mà vẫn giữ đối miền \(\{1,2\}\), \(F(c)\) phải bằng 1 hoặc 2 và sẽ trùng một giá trị cũ. Vì vậy không có mở rộng đơn ánh như yêu cầu.

Nếu đồng thời mở rộng đối miền thành \(\{1,2,3\}\), có thể chọn \(F(c)=3\). Đây là sự phối hợp giữa hai thao tác, với hai miền được thay đổi rõ ràng.

## 11. Ghép các hàm trên những miền khác nhau

Cho:

\[
f:A\rightarrow B,
\qquad g:C\rightarrow B.
\]

Muốn có một hàm \(H:A\cup C\rightarrow B\) đồng thời mở rộng cả hai, cần và đủ:

\[
\boxed{\forall x\in A\cap C,\ f(x)=g(x).}
\]

Điều kiện cần vì trên phần giao, cùng một đầu vào không thể nhận hai giá trị khác nhau. Điều kiện đủ vì ta có thể dùng giá trị của \(f\) trên \(A\) và của \(g\) trên \(C\); nếu một đầu vào thuộc cả hai thì các giá trị đã thống nhất.

### Ví dụ ghép thành giá trị tuyệt đối

Cho:

\[
f:[0,+\infty)\rightarrow\mathbb R,
\qquad f(x)=x,
\]

\[
g:(-\infty,0]\rightarrow\mathbb R,
\qquad g(x)=-x.
\]

Hai miền giao nhau tại 0, và \(f(0)=g(0)=0\). Có thể ghép thành:

\[
H:\mathbb R\rightarrow\mathbb R,
\qquad H(x)=|x|.
\]

Nếu hai hàm cho giá trị khác nhau tại 0, không có hàm nào giữ nguyên cả hai trên toàn miền của chúng. Một quy tắc ưu tiên nhánh sẽ phải thay đổi ít nhất một phần yêu cầu gốc tại điểm xung đột.

## 12. Mô hình hóa trường hợp lỗi bằng đổi đối miền

Một phép xử lý có thể chỉ có kết quả thông thường trên miền \(D\subseteq A\). Có hai cách mô tả yêu cầu thường gặp:

- Giữ hàm trên miền \(D\), với tiền điều kiện đầu vào phải thuộc \(D\).
- Xây hàm trên toàn \(A\), đồng thời cho phép một kết quả lỗi được định nghĩa rõ.

Ví dụ, thêm một ký hiệu \(invalid\) khác mọi số thực, đặt:

\[
C=\mathbb R\cup\{invalid\}.
\]

Có thể định nghĩa:

\[
F:\mathbb R\rightarrow C,
\qquad
F(x)=
\begin{cases}
\sqrt x & \text{nếu }x\ge0,\\
invalid & \text{nếu }x<0.
\end{cases}
\]

So với hàm căn thực trên \([0,+\infty)\), mô hình này vừa mở rộng miền đầu vào vừa đổi đối miền. Các giá trị cũ vẫn được giữ, còn đầu vào mới có một kết quả được chỉ định.

Không nên gọi ký hiệu lỗi là một số thực hoặc coi nó thỏa phương trình của kết quả căn. Bước xử lý tiếp theo phải có miền phù hợp với kiểu kết quả mới.

Nếu chỉ thu hẹp miền để phép xử lý có nghĩa, cần kiểm tra điều đó có khớp yêu cầu ban đầu của chương trình không. Một hợp đồng yêu cầu xử lý toàn \(A\) còn cần hành vi cho các đầu vào ngoài \(D\).

## 13. Các trường hợp rỗng

Hạn chế bất kỳ hàm nào trên miền rỗng cho hàm có ảnh rỗng.

Một hàm từ miền rỗng đến đối miền \(B\) có thể được mở rộng sang miền không rỗng nếu \(B\ne\varnothing\): chọn giá trị trong \(B\) cho các đầu vào mới.

Nếu \(B=\varnothing\), hàm chỉ tồn tại khi miền ban đầu rỗng. Không thể mở rộng miền thành một tập không rỗng mà vẫn giữ đối miền rỗng, vì không có đầu ra nào để gán.

Khi đổi đối miền cho hàm có miền rỗng, điều kiện tập ảnh nằm trong đối miền mới luôn đúng, vì tập ảnh rỗng. Nếu chọn đối miền mới rỗng, ta có hàm \(\varnothing\rightarrow\varnothing\).

## 14. Những lỗi thường gặp

### Thu hẹp đối miền nhưng bỏ mất đầu ra đang có

Điều kiện đúng là \(f(A)\subseteq C\). Chỉ thấy \(C\subseteq B\) không đủ. Bình phương tại 0 bác bỏ việc chọn đối miền mới \([1,+\infty)\) trên toàn miền thực.

### Hạn chế miền nhưng tự thay giá trị

\(f|_D\) phải giữ \(f(x)\) trên mọi \(x\in D\). Nếu đổi công thức và cho giá trị khác ở một đầu vào còn giữ, đó không phải hạn chế theo định nghĩa.

### Mở rộng mà sửa các đầu vào cũ

Mở rộng chỉ bổ sung đầu vào. Mọi giá trị trên miền cũ phải được giữ nguyên.

### Cho rằng mở rộng luôn duy nhất

Nếu không có yêu cầu bổ sung, thường có nhiều cách gán cho các đầu vào mới. Một công thức có vẻ tự nhiên chưa tự tạo sự duy nhất.

### Nhầm đổi đối miền với đổi tập ảnh

Giữ miền và quy tắc gán thì tập ảnh không đổi. Đối miền mới chỉ là một tập chứa các giá trị ấy.

### Cho rằng đơn ánh và toàn ánh chỉ phụ thuộc công thức

Đơn ánh phụ thuộc các đầu vào đang được xét; toàn ánh còn phụ thuộc đối miền. Bảng bốn khai báo bình phương cho thấy cùng một công thức có thể có các tính chất khác nhau.

### Ghép các miền chồng nhau mà không kiểm tra giá trị

Một hàm phải có đầu ra duy nhất. Nếu hai quy tắc không thống nhất ở phần giao, chưa có hàm chung giữ nguyên cả hai.

## 15. Bài tập có lời giải

### Bài 1: Ảnh của hạn chế

Cho \(f:\mathbb Z\rightarrow\mathbb Z\), \(f(n)=n^2\), và \(D=\{-2,-1,0,1,2\}\). Tìm miền, đối miền và ảnh của \(f|_D\).

**Lời giải:** Miền là \(D\), đối miền vẫn là \(\mathbb Z\), tập ảnh là \(\{0,1,4\}\). Việc hạn chế đầu vào không tự đổi đối miền.

### Bài 2: Đổi đối miền bình phương

Với bình phương trên toàn \(\mathbb R\), có thể chọn đối miền mới \([-1,+\infty)\), \([0,+\infty)\), \([1,+\infty)\) không?

**Lời giải:** Hai tập đầu chứa toàn bộ ảnh \([0,+\infty)\), nên đều hợp lệ. Tập thứ ba không chứa 0 nên không hợp lệ. Chọn \([0,+\infty)\) làm hàm toàn ánh; chọn \([-1,+\infty)\) thì giá trị âm trong đối miền không được đạt tới.

### Bài 3: Đếm mở rộng

Một hàm đã cho trên \(A\) có đối miền ba phần tử. Thêm hai đầu vào mới, không có ràng buộc bổ sung. Có bao nhiêu mở rộng?

**Lời giải:** Có \(3^2=9\) cách. Giá trị trên miền cũ đã cố định; mỗi đầu vào mới độc lập chọn một trong ba đầu ra.

### Bài 4: Ghép không thống nhất

Hàm \(f\) trên \([0,+\infty)\) cho \(f(x)=1\); hàm \(g\) trên \((-\infty,0]\) cho \(g(x)=0\). Có một hàm trên \(\mathbb R\) mở rộng cả hai không?

**Lời giải:** Không, vì tại 0 hàm chung phải vừa bằng 1 vừa bằng 0. Hai hàm không thống nhất trên phần giao miền.

### Bài 5: Mở rộng có phương trình

Có thể mở rộng căn thực sang toàn \(\mathbb R\), vẫn lấy đầu ra thực và yêu cầu bình phương đầu ra bằng đầu vào ở mọi điểm không?

**Lời giải:** Không. Tại bất kỳ đầu vào âm, không có số thực nào có bình phương bằng giá trị đó. Có thể tạo một hàm mở rộng tùy quy tắc khác, nhưng nó không giữ được phương trình yêu cầu trên phần miền mới.

### Bài 6: Đơn ánh sau mở rộng

Cho \(f:\{a,b\}\rightarrow\{1,2\}\), \(f(a)=1,f(b)=2\). Mở rộng sang \(\{a,b,c\}\) và giữ đối miền cũ có thể còn đơn ánh không?

**Lời giải:** Không. Đầu vào mới \(c\) phải nhận 1 hoặc 2 và trùng kết quả của \(a\) hoặc \(b\). Muốn có một mở rộng đơn ánh, cần một đối miền có thêm giá trị phù hợp, chẳng hạn 3.

## 16. Kiểm tra thao tác đang thực hiện

Khi thay một khai báo hàm, hãy xác định phần nào được giữ và phần nào được bổ sung: đầu vào, đầu ra được phép hay chính giá trị gán. Với hạn chế, kiểm tra miền mới là tập con và các giá trị được giữ. Với mở rộng, kiểm tra mọi giá trị cũ không đổi. Với đổi đối miền, kiểm tra toàn bộ tập ảnh vẫn nằm trong tập mới.

Cách phân biệt này làm rõ vì sao một thao tác có thể tạo đơn ánh, toàn ánh hoặc một hàm ngược, đồng thời giúp viết hợp đồng chương trình chính xác khi phải giới hạn đầu vào hoặc bổ sung kết quả cho các trường hợp mới.