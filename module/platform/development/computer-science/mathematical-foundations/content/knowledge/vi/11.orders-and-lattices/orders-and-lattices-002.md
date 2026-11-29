# Thứ tự chặt và thứ tự không chặt

Hai phát biểu “\(a\) nhỏ hơn \(b\)” và “\(a\) nhỏ hơn hoặc bằng \(b\)” khác nhau ở trường hợp bằng nhau. Với thứ tự bộ phận, còn phải tính đến những cặp không so sánh được. Vì vậy, không thể chỉ thay dấu \(<\) và \(\le\) theo trực giác số học mà bỏ qua định nghĩa quan hệ.

Bài học thuộc chương **Thứ tự và dàn**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là phát biểu hai loại thứ tự, chuyển đổi giữa chúng và nhận diện các suy luận chỉ đúng với thứ tự toàn phần. Ta cũng liên hệ với bao hàm tập hợp, phụ thuộc tác vụ và cách kiểm tra một quan hệ hữu hạn.

## 1. Thứ tự không chặt

Trên tập \(P\), một quan hệ \(\preceq\) là **thứ tự bộ phận không chặt** nếu thỏa:

1. Phản xạ:

\[
\forall x\in P,\quad x\preceq x.
\]

2. Phản đối xứng:

\[
x\preceq y\land y\preceq x\Longrightarrow x=y.
\]

3. Bắc cầu:

\[
x\preceq y\land y\preceq z\Longrightarrow x\preceq z.
\]

Cặp \((P,\preceq)\) được gọi là một tập có thứ tự bộ phận, hay *poset*.

Từ “không chặt” cho biết quan hệ bao gồm trường hợp một phần tử so sánh với chính nó. Ví dụ quen thuộc là \(\le\) trên số thực và \(\subseteq\) trên các tập con của một tập cố định.

Thứ tự bộ phận không yêu cầu mọi cặp khác nhau đều so sánh được.

## 2. Thứ tự chặt

Một quan hệ \(\prec\) trên \(P\) là **thứ tự bộ phận chặt** nếu thỏa:

1. Phi phản xạ:

\[
\forall x\in P,\quad\neg(x\prec x).
\]

2. Bắc cầu:

\[
x\prec y\land y\prec z\Longrightarrow x\prec z.
\]

Từ hai điều kiện này suy ra **bất đối xứng**:

\[
x\prec y\Longrightarrow\neg(y\prec x).
\]

Thật vậy, nếu có đồng thời \(x\prec y\) và \(y\prec x\), tính bắc cầu cho \(x\prec x\), trái phi phản xạ.

Thứ tự chặt loại mọi cặp một phần tử với chính nó, nhưng vẫn có thể có những cặp phần tử khác nhau không so sánh được theo cả hai chiều.

### 2.1. Không phải chỉ cần không có vòng tự nối

Quan hệ “là phần tử kế tiếp” trên số tự nhiên không có \(n\) liên hệ với chính nó. Nhưng từ \(0\) kế tiếp đến \(1\), và \(1\) kế tiếp đến \(2\), không suy ra \(2\) là phần tử kế tiếp ngay sau \(0\).

Quan hệ ấy không bắc cầu, nên không là thứ tự chặt. Phải kiểm tra cả hai điều kiện.

## 3. Phản đối xứng, bất đối xứng và phi phản xạ

Ba khái niệm dễ bị nhầm:

| Tính chất | Công thức | Vòng tự nối có được phép không? |
|---|---|---|
| Phản đối xứng | \(xRy\land yRx\Rightarrow x=y\) | Có thể có |
| Bất đối xứng | \(xRy\Rightarrow\neg(yRx)\) | Không |
| Phi phản xạ | \(\forall x,\neg(xRx)\) | Không |

Thứ tự không chặt có phản đối xứng và yêu cầu mọi vòng tự nối. Thứ tự chặt có bất đối xứng, phi phản xạ và bắc cầu.

Phi phản xạ riêng lẻ chưa bảo đảm bất đối xứng. Quan hệ \(R=\{(a,b),(b,a)\}\), với \(a\ne b\), không có vòng tự nối nhưng có hai chiều giữa hai phần tử.

### 3.1. “Không phản xạ” khác “phi phản xạ”

- Không phản xạ: có ít nhất một \(x\) thiếu cặp \((x,x)\).
- Phi phản xạ: mọi \(x\) đều thiếu cặp \((x,x)\).

Trên \(P=\{a,b\}\), quan hệ \(R=\{(a,a)\}\) không phản xạ trên toàn \(P\), nhưng cũng không phi phản xạ. Nó không là thứ tự không chặt và không là thứ tự chặt trên miền đã nêu.

## 4. Từ thứ tự không chặt đến thứ tự chặt

Cho \((P,\preceq)\) là một thứ tự bộ phận. Định nghĩa:

\[
\boxed{x\prec y\iff x\preceq y\land x\ne y.}
\]

Đây là **phần chặt** của thứ tự không chặt.

### 4.1. Phi phản xạ

Điều kiện \(x\ne x\) luôn sai, nên không có \(x\prec x\).

### 4.2. Bắc cầu

Giả sử \(x\prec y\) và \(y\prec z\). Khi đó:

\[
x\preceq y\preceq z,
\]

nên \(x\preceq z\).

Cần thêm \(x\ne z\). Nếu \(x=z\), từ \(x\preceq y\) và \(y\preceq z=x\), phản đối xứng cho \(x=y\), trái \(x\prec y\).

Vậy \(x\ne z\), nên \(x\prec z\).

Do đó, phần chặt thực sự là một thứ tự chặt. Chứng minh đã sử dụng cả bắc cầu lẫn phản đối xứng của quan hệ ban đầu.

## 5. Từ thứ tự chặt đến thứ tự không chặt

Cho \(\prec\) là một thứ tự chặt. Định nghĩa:

\[
\boxed{x\preceq y\iff x\prec y\lor x=y.}
\]

Ta kiểm tra ba tính chất.

### 5.1. Phản xạ

Vì \(x=x\), luôn có \(x\preceq x\).

### 5.2. Phản đối xứng

Giả sử \(x\preceq y\) và \(y\preceq x\). Nếu \(x\ne y\), hai quan hệ buộc \(x\prec y\) và \(y\prec x\), trái bất đối xứng. Vậy \(x=y\).

### 5.3. Bắc cầu

Giả sử \(x\preceq y\) và \(y\preceq z\).

- Nếu \(x=y\), kết luận \(x\preceq z\) chính là \(y\preceq z\).
- Nếu \(y=z\), kết luận chính là \(x\preceq y\).
- Nếu cả hai cặp không bằng nhau, có \(x\prec y\) và \(y\prec z\). Bắc cầu cho \(x\prec z\), nên \(x\preceq z\).

Vậy quan hệ mới là thứ tự không chặt.

Hai phép chuyển đổi ở mục 4 và 5 là ngược nhau: bỏ trường hợp bằng nhau rồi thêm lại, hoặc thêm trường hợp bằng nhau rồi bỏ đi, sẽ thu được đúng quan hệ xuất phát.

## 6. Cách nhìn bằng đường chéo của tập cặp

Đặt quan hệ đường chéo:

\[
\Delta_P=\{(x,x)\mid x\in P\}.
\]

Với hai thứ tự tương ứng:

\[
\boxed{\prec\;=\;\preceq\setminus\Delta_P,}
\]

\[
\boxed{\preceq\;=\;\prec\cup\Delta_P.}
\]

Ở đây các ký hiệu thứ tự được hiểu là tập cặp trong \(P\times P\).

### Ví dụ trên ba số

Trên \(P=\{1,2,3\}\), thứ tự \(\le\) là:

\[
\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

Bỏ ba cặp đường chéo, nhận thứ tự \(<\):

\[
\{(1,2),(1,3),(2,3)\}.
\]

Với \(P\) hữu hạn:

\[
|\preceq|=|\prec|+|P|,
\]

vì đường chéo có \(|P|\) cặp và không giao với quan hệ chặt.

### 6.1. Không được bỏ đường chéo từ một quan hệ tùy ý rồi coi là thứ tự

Trên \(\{a,b\}\), quan hệ đầy đủ có phản xạ và bắc cầu nhưng không phản đối xứng khi \(a\ne b\). Bỏ đường chéo sẽ còn \((a,b),(b,a)\), không bắc cầu vì thiếu \((a,a)\).

Phép chuyển đổi chỉ có bảo đảm khi quan hệ đầu vào đáp ứng đúng các tiên đề đã nêu.

## 7. Thứ tự toàn phần và quy tắc ba khả năng

Thứ tự không chặt là **toàn phần** nếu:

\[
\forall x,y\in P,\quad x\preceq y\lor y\preceq x.
\]

Với phần chặt tương ứng, điều này tương đương với việc đúng chính xác một trong ba khả năng:

\[
x\prec y,
\qquad x=y,
\qquad y\prec x.
\]

Đây là tính ba khả năng của thứ tự toàn phần.

Ví dụ, thứ tự số học trên \(\mathbb Z\), \(\mathbb R\) có tính chất này.

Với thứ tự bộ phận, còn khả năng thứ tư:

\[
\neg(x\preceq y)
\quad\land\quad
\neg(y\preceq x).
\]

Khi đó \(x,y\) **không so sánh được**.

Không được suy từ \(x\ne y\) rằng nhất thiết \(x\prec y\) hoặc \(y\prec x\) nếu chưa có tính toàn phần.

## 8. Ví dụ: bao hàm và bao hàm thực sự

Trên \(\mathcal P(U)\), thứ tự không chặt là \(\subseteq\). Phần chặt của nó là:

\[
A\subsetneq B
\iff
A\subseteq B\land A\ne B.
\]

Với \(U=\{a,b\}\), có:

\[
\varnothing\subsetneq\{a\}\subsetneq U,
\]

và:

\[
\varnothing\subsetneq\{b\}\subsetneq U.
\]

Nhưng \(\{a\}\) và \(\{b\}\) không so sánh được bằng bao hàm.

| Cặp tập | Bao hàm không chặt từ trái sang phải? | Bao hàm thực sự? |
|---|---|---|
| \(\varnothing,\{a\}\) | Có | Có |
| \(\{a\},\{a\}\) | Có | Không |
| \(\{a\},\{a,b\}\) | Có | Có |
| \(\{a\},\{b\}\) | Không | Không |

Ở dòng cuối, đổi chiều cũng không có bao hàm. Không chặt và chặt đều giữ tính bộ phận của cùng cấu trúc thứ tự.

## 9. Phủ định một so sánh không phải luôn đảo chiều

Trên số thực, tính toàn phần cho:

\[
\neg(x<y)\iff y\le x.
\]

Nhưng trên thứ tự bộ phận, từ \(\neg(x\prec y)\) có thể rơi vào:

- \(x=y\).
- \(y\prec x\).
- \(x,y\) không so sánh được.

Vì vậy, không thể luôn kết luận \(y\preceq x\).

Ví dụ, với \(A=\{a\}\), \(B=\{b\}\), \(a\ne b\):

\[
\neg(A\subsetneq B)
\]

đúng, nhưng \(B\subseteq A\) sai.

Tương tự, \(\neg(y\preceq x)\) chưa đủ suy ra \(x\prec y\) trên thứ tự bộ phận. Hai phần tử có thể không so sánh được.

Cách an toàn để chuyển sang phần chặt luôn là:

\[
x\prec y\iff x\preceq y\land x\ne y.
\]

## 10. Ví dụ: chia hết trên số nguyên dương

Trên \(\mathbb Z_{>0}\), đặt:

\[
a\preceq b\iff a\mid b.
\]

Quan hệ có:

- Phản xạ vì \(a=a\cdot1\).
- Bắc cầu vì \(b=ak\), \(c=b\ell\) cho \(c=a(k\ell)\).
- Phản đối xứng: nếu \(a\mid b\) và \(b\mid a\) với \(a,b>0\), thì hai số phải bằng nhau.

Do đó đây là thứ tự không chặt. Phần chặt là:

\[
a\prec b\iff a\mid b\land a\ne b.
\]

Ta có \(2\prec6\), nhưng \(2\) và \(3\) không so sánh được theo chia hết.

Dù \(2<3\) trong thứ tự số học, điều đó không cho \(2\mid3\). Ký hiệu thứ tự phải được đọc theo quan hệ đang xét.

Nếu đổi miền sang toàn \(\mathbb Z\), chia hết không còn phản đối xứng: \(2\mid-2\) và \(-2\mid2\), nhưng \(2\ne-2\). Miền số nguyên dương trong ví dụ là điều kiện quan trọng.

## 11. Thứ tự theo từng tọa độ

Trên \(\mathbb R^2\), định nghĩa:

\[
(x_1,x_2)\preceq(y_1,y_2)
\iff
x_1\le y_1\land x_2\le y_2.
\]

Đây là thứ tự không chặt theo từng tọa độ. Phần chặt là:

\[
(x_1,x_2)\prec(y_1,y_2)
\]

khi mọi tọa độ không lớn hơn và ít nhất một tọa độ nhỏ hơn:

\[
x_1\le y_1,
\quad x_2\le y_2,
\quad (x_1<y_1\lor x_2<y_2).
\]

Ví dụ:

\[
(1,1)\prec(1,2).
\]

Không cần cả hai tọa độ đều nhỏ hơn. Điều kiện “mọi tọa độ đều nhỏ hơn” xác định một quan hệ khác, không phải phần chặt của thứ tự theo từng tọa độ đã định nghĩa.

Hai điểm \((1,2)\), \((2,1)\) không so sánh được: mỗi điểm tốt hơn ở một tọa độ nhưng kém hơn ở tọa độ kia.

Cũng không được dùng “có ít nhất một tọa độ nhỏ hơn” làm toàn bộ định nghĩa. Hai điểm này sẽ cho quan hệ theo cả hai chiều, vi phạm bất đối xứng của thứ tự chặt.

## 12. Thứ tự chặt khác với quan hệ phủ ngay

Trong thứ tự chặt trên số nguyên:

\[
1<2,
\qquad2<3,
\qquad1<3.
\]

Cặp \((1,3)\) là một phần của thứ tự dù có phần tử \(2\) nằm giữa.

Quan hệ “\(y\) phủ ngay \(x\)” đòi:

\[
x\prec y
\]

và không có \(z\) sao cho:

\[
x\prec z\prec y.
\]

Quan hệ phủ ngay thường không bắc cầu. Khi một sơ đồ thứ tự chỉ vẽ các cạnh phủ, những liên hệ bắc cầu không được vẽ trực tiếp nhưng vẫn thuộc thứ tự.

Đừng đồng nhất “chặt” với “ngay lập tức” hoặc “liền kề”. Chặt chỉ loại trường hợp bằng nhau.

## 13. Ứng dụng vào quan hệ phụ thuộc tác vụ

Giả sử có một đồ thị hữu hạn không chứa chu trình có hướng. Đặt:

\[
a\prec b
\iff
\text{có đường đi có hướng độ dài dương từ }a\text{ đến }b.
\]

Quan hệ này:

- Phi phản xạ vì một đường dương từ \(a\) về chính nó sẽ tạo chu trình.
- Bắc cầu vì ghép đường từ \(a\) đến \(b\) và từ \(b\) đến \(c\) tạo đường từ \(a\) đến \(c\).

Vậy khả năng đi đến trong đồ thị đó tạo một thứ tự chặt.

Thêm quan hệ bằng nhau:

\[
a\preceq b\iff a=b\lor a\prec b
\]

cho thứ tự không chặt tương ứng.

Hai tác vụ không có đường phụ thuộc theo cả hai chiều có thể không so sánh được. Một lịch thực thi cụ thể có thể đặt chúng theo một thứ tự, nhưng đó là lựa chọn bổ sung, không phải quan hệ phụ thuộc đã buộc sẵn.

Tập các cạnh trực tiếp chưa chắc bắc cầu, nên không được coi ngay nó là toàn bộ thứ tự chặt. Cần phân biệt cạnh khai báo với quan hệ đường đi mà nó sinh ra.

## 14. Khi so sánh khóa không đồng nghĩa so sánh đối tượng

Giả sử mỗi đối tượng \(x\) có điểm \(score(x)\). Quan hệ:

\[
xRy\iff score(x)\le score(y)
\]

có thể phản xạ và bắc cầu, nhưng chưa chắc phản đối xứng trên tập đối tượng.

Nếu An và Bình là hai đối tượng khác nhau cùng có điểm \(5\), thì \(An\,R\,Bình\) và \(Bình\,R\,An\), nhưng An không bằng Bình.

Vì vậy, một biểu thức dùng dấu \(\le\) giữa các khóa không tự tạo thứ tự bộ phận không chặt trên các đối tượng gốc. Cần xử lý các trường hợp trùng khóa theo mô hình phù hợp.

Quan hệ điểm nhỏ hơn nghiêm ngặt:

\[
x\prec y\iff score(x)<score(y)
\]

là phi phản xạ và bắc cầu, nên tạo một thứ tự chặt. Khi thêm **đẳng thức đối tượng**, quan hệ không chặt tương ứng là:

\[
x\preceq y\iff x=y\lor score(x)<score(y).
\]

Nó không phải công thức \(score(x)\le score(y)\) ở trên: hai đối tượng khác nhau cùng điểm trở thành không so sánh được trong thứ tự này.

Ví dụ nhấn mạnh rằng phải phân biệt bằng nhau của khóa và bằng nhau của đối tượng.

## 15. Kiểm tra một quan hệ hữu hạn

Với \(R\subseteq P\times P\) hữu hạn:

### Để kiểm tra thứ tự không chặt

1. Mọi \((x,x)\) có thuộc \(R\) không?
2. Có cặp \(x\ne y\) mà cả \((x,y),(y,x)\) đều thuộc \(R\) không?
3. Với mọi đường hai bước \((x,y),(y,z)\), cặp \((x,z)\) có thuộc \(R\) không?

### Để kiểm tra thứ tự chặt

1. Không cặp \((x,x)\) nào thuộc \(R\).
2. Mọi đường hai bước có cặp đầu–cuối trong \(R\).

Bất đối xứng suy ra từ hai điều kiện chặt, nên không cần một tiên đề độc lập nữa, dù kiểm tra nó có thể giúp tìm lỗi sớm.

Nếu còn muốn tính toàn phần, kiểm tra mọi cặp khác nhau có đúng một hướng so sánh. Với thứ tự không chặt, có thể kiểm tra ít nhất một hướng cho mọi cặp và dùng phản đối xứng để kiểm soát hai chiều.

## 16. Trường hợp rỗng và một phần tử

Trên \(P=\varnothing\), quan hệ rỗng thỏa cả các tiên đề thứ tự chặt lẫn không chặt, vì không có phần tử hoặc bộ ba nào vi phạm. Các phép thêm hoặc bỏ đường chéo không đổi gì, do \(\Delta_P=\varnothing\).

Trên \(P=\{a\}\):

- Thứ tự không chặt là \(\{(a,a)\}\).
- Thứ tự chặt tương ứng là \(\varnothing\).

Khi \(P\ne\varnothing\), cùng một quan hệ không thể vừa phản xạ vừa phi phản xạ. Vì vậy, hai dạng thứ tự tương ứng là hai tập cặp khác nhau dù mô tả cùng thông tin thứ tự ngoài trường hợp bằng nhau.

## 17. Bài tập có lời giải

### Bài 1: Bỏ đường chéo

Trên \(P=\{a,b\}\), cho thứ tự không chặt \(R=\{(a,a),(b,b),(a,b)\}\). Phần chặt là gì?

**Lời giải:** \(R\setminus\Delta_P=\{(a,b)\}\).

### Bài 2: Thêm bằng nhau

Cho thứ tự chặt \(S=\{(1,2),(1,3),(2,3)\}\) trên \(\{1,2,3\}\). Quan hệ không chặt tương ứng có thêm các cặp nào?

**Lời giải:** thêm \((1,1),(2,2),(3,3)\). Các cặp chặt cũ được giữ nguyên.

### Bài 3: Phi phản xạ đã đủ chưa?

Quan hệ \(R=\{(a,b),(b,c)\}\) trên \(\{a,b,c\}\), với ba phần tử phân biệt, có là thứ tự chặt không?

**Lời giải:** không. Nó phi phản xạ nhưng thiếu bắc cầu, vì chưa có \((a,c)\).

### Bài 4: Không so sánh được

Với thứ tự bao hàm trên \(\mathcal P(\{a,b\})\), từ \(\neg(\{a\}\subsetneq\{b\})\), có suy ra \(\{b\}\subseteq\{a\}\) không?

**Lời giải:** không. Hai tập không so sánh được theo cả hai chiều. Phủ định so sánh chặt không tự đảo chiều trong thứ tự bộ phận.

### Bài 5: Theo từng tọa độ

Với thứ tự theo từng tọa độ trên \(\mathbb R^2\), \((2,3)\) có nhỏ hơn chặt \((2,5)\) không?

**Lời giải:** có. Mọi tọa độ không lớn hơn và hai điểm khác nhau, dù tọa độ thứ nhất bằng nhau.

### Bài 6: Thứ tự hay liền kề?

Quan hệ \(nRm\iff m=n+1\) trên \(\mathbb N\) có bắc cầu không?

**Lời giải:** không. \(0R1\), \(1R2\), nhưng không có \(0R2\). Quan hệ kế tiếp không phải thứ tự chặt \(<\).

### Bài 7: Miền của chia hết

Tại sao chia hết trên \(\mathbb Z\) không là thứ tự không chặt, dù nó phản xạ và bắc cầu?

**Lời giải:** không phản đối xứng. Hai số \(2,-2\) chia hết lẫn nhau nhưng khác nhau. Trên số nguyên dương, vấn đề dấu này không còn và quan hệ chia hết là thứ tự bộ phận.

### Bài 8: Một quan hệ thiếu vòng

Trên \(P=\{a,b\}\), quan hệ \(R=\{(a,a)\}\) có phi phản xạ không?

**Lời giải:** không, vì có \((a,a)\). Nó cũng không phản xạ trên toàn \(P\), vì thiếu \((b,b)\). “Không phản xạ” không đồng nghĩa “phi phản xạ”.

## 18. Điều cần giữ khi chuyển hai dạng thứ tự

Thứ tự không chặt có phản xạ, phản đối xứng và bắc cầu. Thứ tự chặt có phi phản xạ và bắc cầu, từ đó suy ra bất đối xứng. Hai dạng chuyển đổi qua việc bỏ hoặc thêm đường chéo bằng nhau.

Hãy tách trường hợp bằng nhau khỏi trường hợp không so sánh được. Các quy tắc phủ định rồi đảo chiều chỉ được dùng khi có tính toàn phần thích hợp. Trong mô hình dữ liệu và phụ thuộc, định nghĩa quan hệ quyết định ý nghĩa của dấu thứ tự, không phải hình dạng ký hiệu hay trực giác từ số thực.