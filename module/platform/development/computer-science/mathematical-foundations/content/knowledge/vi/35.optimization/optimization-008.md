# Điều kiện KKT và các giả thiết chính quy

Trong bài toán tối ưu có ràng buộc, nghiệm tốt nhất phải thỏa các giới hạn của bài toán, chẳng hạn ngân sách, dung lượng, thời gian hoặc những quan hệ cân bằng. Điều kiện Karush–Kuhn–Tucker (KKT) kết hợp đạo hàm của hàm mục tiêu với đạo hàm của các ràng buộc để mô tả những ứng viên tối ưu. Tuy nhiên, KKT không tự động đúng tại mọi nghiệm tối ưu: cần có những **giả thiết chính quy của ràng buộc** (*constraint qualifications*, CQ) để bảo đảm sự tồn tại của các nhân tử Lagrange.

Bài học thuộc chương **Tối ưu hóa** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi các cấu trúc toán học và lập luận giải tích được dùng để mô hình hóa bài toán tính toán. Ta sẽ xây dựng hệ điều kiện KKT theo một quy ước dấu thống nhất, hiểu điều kiện khả thi nguyên thủy, khả thi đối ngẫu và bù trừ, phân biệt điều kiện cần với điều kiện đủ, rồi khảo sát LICQ, MFCQ và Slater. Các ví dụ sẽ cho thấy vì sao phải kiểm tra giả thiết chính quy trước khi áp dụng KKT.

## 1. Mô hình tối ưu có ràng buộc

Một bài toán tối ưu tổng quát có dạng:

\[
\begin{aligned}
\min_{x\in\mathbb R^n}\quad & f(x)\\
\text{subject to}\quad
&g_i(x)\le0,\quad i=1,\ldots,m,\\
&h_j(x)=0,\quad j=1,\ldots,p.
\end{aligned}
\]

Trong đó:

- \(x\) là vectơ biến quyết định.
- \(f:\mathbb R^n\to\mathbb R\) là hàm mục tiêu cần tối thiểu hóa.
- \(g_i\) là các ràng buộc bất đẳng thức.
- \(h_j\) là các ràng buộc đẳng thức.

Tập khả thi là:

\[
\mathcal F=
\{x:g_i(x)\le0\ \forall i,\ h_j(x)=0\ \forall j\}.
\]

Một điểm \(x^*\in\mathcal F\) là nghiệm tối ưu toàn cục nếu:

\[
f(x^*)\le f(x)\qquad\forall x\in\mathcal F.
\]

Nghiệm tối ưu địa phương chỉ cần đạt giá trị không lớn hơn các điểm khả thi đủ gần nó. KKT thường được dùng để tạo điều kiện cho các ứng viên tối ưu địa phương; muốn kết luận tối ưu toàn cục cần thêm cấu trúc, chẳng hạn tính lồi.

## 2. Quy ước dấu cho ràng buộc

Trong bài này, mọi ràng buộc bất đẳng thức được viết theo dạng:

\[
g_i(x)\le0.
\]

Đây là quy ước cần ghi rõ vì một số tài liệu dùng \(g_i(x)\ge0\), dẫn đến dấu của nhân tử trong Lagrangian thay đổi.

Ví dụ, giới hạn trên \(x\le b\) được viết:

\[
g(x)=x-b\le0.
\]

Giới hạn dưới \(x\ge a\) được viết:

\[
g(x)=a-x\le0.
\]

Ràng buộc đẳng thức có thể viết \(h(x)=0\); nhân tử đi kèm đẳng thức không bị giới hạn dấu.

Nếu bài toán ban đầu là cực đại hóa \(f\), có thể chuyển thành cực tiểu hóa \(-f\), hoặc xây dựng Lagrangian theo một quy ước cực đại riêng. Không nên trộn công thức của hai quy ước trong cùng một phép tính.

## 3. Hàm Lagrange

Với bài toán cực tiểu có ràng buộc ở dạng trên, định nghĩa **hàm Lagrange**:

\[
\boxed{
L(x,\lambda,\nu)
=f(x)+\sum_{i=1}^{m}\lambda_i g_i(x)
+\sum_{j=1}^{p}\nu_j h_j(x).
}
\]

Trong đó:

- \(\lambda_i\) là nhân tử Lagrange của bất đẳng thức và phải không âm.
- \(\nu_j\) là nhân tử Lagrange của đẳng thức, có thể nhận mọi giá trị thực.

Điều kiện dấu:

\[
\boxed{\lambda_i\ge0,\quad i=1,\ldots,m.}
\]

Lagrangian gộp hàm mục tiêu và các ràng buộc vào một biểu thức. Các đạo hàm của nó tạo ra điều kiện dừng; các nhân tử còn thể hiện mức độ tác động của ràng buộc lên nghiệm.

Với một bất đẳng thức \(g(x)\le0\), nếu ràng buộc không hoạt động tại nghiệm, nhân tử tương ứng sẽ bằng 0 theo điều kiện bù trừ. Nếu ràng buộc hoạt động, nhân tử có thể dương hoặc bằng 0.

## 4. Bốn nhóm điều kiện KKT

Giả sử \(f\), \(g_i\) và \(h_j\) khả vi. Một điểm \(x^*\) cùng các nhân tử \(\lambda^*,\nu^*\) thỏa **điều kiện KKT** nếu bốn nhóm điều kiện sau cùng đúng.

### 4.1. Khả thi nguyên thủy

Điểm phải thỏa các ràng buộc ban đầu:

\[
\boxed{
g_i(x^*)\le0,\qquad
h_j(x^*)=0.
}
\]

Đây là điều kiện primal feasibility. Một điểm không thuộc tập khả thi không thể là nghiệm của bài toán.

### 4.2. Khả thi đối ngẫu

Các nhân tử của ràng buộc bất đẳng thức phải không âm:

\[
\boxed{\lambda_i^*\ge0.}
\]

Đây là điều kiện dual feasibility theo quy ước cực tiểu và \(g_i\le0\). Nhân tử của ràng buộc đẳng thức \(\nu_j^*\) không có điều kiện dấu.

### 4.3. Điều kiện dừng

Gradient theo biến quyết định của Lagrangian phải bằng 0:

\[
\boxed{
\nabla f(x^*)
+\sum_{i=1}^{m}\lambda_i^*\nabla g_i(x^*)
+\sum_{j=1}^{p}\nu_j^*\nabla h_j(x^*)=0.
}
\]

Đây là điều kiện stationarity. Nó cân bằng gradient mục tiêu với các hướng pháp tuyến của những ràng buộc có liên quan.

### 4.4. Điều kiện bù trừ

Với từng ràng buộc bất đẳng thức:

\[
\boxed{\lambda_i^*g_i(x^*)=0.}
\]

Đây là điều kiện complementary slackness. Tích bằng 0 có nghĩa:

- Nếu \(g_i(x^*)<0\), ràng buộc còn dư địa và \(\lambda_i^*=0\).
- Nếu \(\lambda_i^*>0\), ràng buộc phải hoạt động: \(g_i(x^*)=0\).
- Nếu \(g_i(x^*)=0\), nhân tử có thể dương hoặc bằng 0.

Không được suy ngược rằng mọi ràng buộc hoạt động đều có nhân tử dương.

## 5. Tập ràng buộc hoạt động

Tại một điểm khả thi \(x^*\), tập chỉ số của các ràng buộc bất đẳng thức hoạt động là:

\[
\boxed{I(x^*)=\{i:g_i(x^*)=0\}.}
\]

Ràng buộc không hoạt động có \(g_i(x^*)<0\). Theo điều kiện bù trừ, nhân tử của ràng buộc không hoạt động bằng 0.

Vì vậy, khi giải KKT, ta thường:

1. Dự đoán hoặc xác định tập ràng buộc hoạt động.
2. Đặt các ràng buộc hoạt động bằng 0.
3. Đặt nhân tử của ràng buộc không hoạt động bằng 0.
4. Giải phương trình dừng cùng các điều kiện dấu.
5. Kiểm tra lại mọi điều kiện khả thi và bù trừ.

Đây là cách tiếp cận active-set. Với nhiều ràng buộc, không nên bỏ qua bước kiểm tra vì một tập hoạt động giả định có thể dẫn đến nghiệm không thỏa dấu nhân tử hoặc vi phạm ràng buộc.

## 6. Ý nghĩa hình học của điều kiện dừng

Tại một cực tiểu trơn không có ràng buộc, gradient phải bằng 0. Khi có ràng buộc, ta chỉ được di chuyển theo những hướng không làm vi phạm tính khả thi. Vì vậy gradient mục tiêu không nhất thiết bằng 0; nó có thể được cân bằng bởi các gradient của những ràng buộc hoạt động.

Với một ràng buộc hoạt động \(g(x)=0\), gradient \(\nabla g(x^*)\) thường vuông góc với mặt biên. Điều kiện:

\[
\nabla f(x^*)+\lambda^*\nabla g(x^*)=0
\]

cho biết gradient mục tiêu song song với pháp tuyến của biên.

Với nhiều ràng buộc hoạt động, gradient mục tiêu nằm trong tổ hợp tuyến tính của các gradient ràng buộc hoạt động và gradient ràng buộc đẳng thức. Các giả thiết chính quy giúp bảo đảm hình học cục bộ này có thể được biểu diễn bằng các nhân tử hữu hạn.

## 7. Ví dụ KKT với một ràng buộc bất đẳng thức

Xét bài toán:

\[
\begin{aligned}
\min_x\quad &(x-2)^2\\
\text{subject to}\quad &x\le1.
\end{aligned}
\]

Viết ràng buộc theo quy ước:

\[
g(x)=x-1\le0.
\]

Lagrangian:

\[
L(x,\lambda)=(x-2)^2+\lambda(x-1).
\]

Các điều kiện KKT:

**Khả thi nguyên thủy**

\[
x^*-1\le0.
\]

**Khả thi đối ngẫu**

\[
\lambda^*\ge0.
\]

**Dừng**

\[
2(x^*-2)+\lambda^*=0.
\]

**Bù trừ**

\[
\lambda^*(x^*-1)=0.
\]

Nếu ràng buộc không hoạt động, \(x^*<1\) nên \(\lambda^*=0\). Phương trình dừng cho \(x^*=2\), trái với \(x^*<1\). Vì vậy ràng buộc phải hoạt động:

\[
x^*=1.
\]

Thay vào điều kiện dừng:

\[
2(1-2)+\lambda^*=0
\Rightarrow \lambda^*=2.
\]

Ta thu được nghiệm KKT:

\[
\boxed{x^*=1,\qquad\lambda^*=2.}
\]

Hàm mục tiêu là lồi nghiêm ngặt và miền khả thi là lồi, nên nghiệm này cũng là cực tiểu toàn cục duy nhất.

## 8. Ví dụ KKT với ràng buộc đẳng thức

Xét:

\[
\begin{aligned}
\min_{x,y}\quad &x^2+y^2\\
\text{subject to}\quad &x+y=1.
\end{aligned}
\]

Đặt \(h(x,y)=x+y-1=0\). Lagrangian:

\[
L(x,y,\nu)=x^2+y^2+\nu(x+y-1).
\]

Điều kiện dừng:

\[
\begin{cases}
2x+\nu=0,\\
2y+\nu=0.
\end{cases}
\]

Suy ra \(x=y\). Kết hợp với ràng buộc:

\[
x+y=1\Rightarrow x=y=\frac12.
\]

Nhân tử:

\[
\nu=-1.
\]

Do đó nghiệm là:

\[
\boxed{(x^*,y^*)=(1/2,1/2).}
\]

Không có điều kiện dấu cho \(\nu\). Hàm mục tiêu lồi nghiêm ngặt và ràng buộc affine, nên đây là nghiệm tối ưu toàn cục duy nhất.

## 9. KKT là điều kiện cần hay điều kiện đủ?

Phải phân biệt hai phát biểu:

- **Điều kiện cần:** nếu \(x^*\) là nghiệm tối ưu địa phương, thì tồn tại các nhân tử KKT thỏa hệ điều kiện.
- **Điều kiện đủ:** nếu một điểm khả thi cùng các nhân tử thỏa KKT, thì điểm đó là nghiệm tối ưu.

Hai phát biểu cần những giả thiết khác nhau.

Trong bài toán tổng quát không lồi, KKT thường là điều kiện cần dưới một giả thiết chính quy phù hợp, nhưng không đủ để bảo đảm cực tiểu. Một điểm yên ngựa hoặc cực đại cũng có thể thỏa phương trình dừng.

Trong bài toán lồi, điều kiện KKT có thể trở thành điều kiện đủ cho tối ưu toàn cục. Cụ thể, nếu:

- \(f\) là hàm lồi;
- mỗi \(g_i\) là hàm lồi;
- mỗi \(h_j\) là hàm affine;
- điểm và nhân tử thỏa KKT;

thì điểm đó là nghiệm tối ưu toàn cục.

Nếu \(f\) lồi nghiêm ngặt trên tập khả thi, nghiệm tối ưu toàn cục nếu tồn tại là duy nhất.

## 10. Chứng minh ngắn tính đủ trong bài toán lồi

Giả sử \(x^*,\lambda^*,\nu^*\) thỏa KKT và bài toán lồi như phần trước. Với mọi điểm khả thi \(x\), tính lồi khả vi cho:

\[
f(x)\ge f(x^*)+\nabla f(x^*)^T(x-x^*).
\]

Từ điều kiện dừng:

\[
\nabla f(x^*)=
-\sum_i\lambda_i^*\nabla g_i(x^*)
-\sum_j\nu_j^*\nabla h_j(x^*).
\]

Với hàm lồi \(g_i\):

\[
g_i(x)\ge g_i(x^*)+
\nabla g_i(x^*)^T(x-x^*).
\]

Do \(x\) khả thi và \(g_i(x)\le0\), còn \(g_i(x^*)\le0\), kết hợp \(\lambda_i^*\ge0\) và bù trừ \(\lambda_i^*g_i(x^*)=0\), ta có:

\[
\lambda_i^*\nabla g_i(x^*)^T(x-x^*)\le0.
\]

Với ràng buộc affine \(h_j\), cả \(x\) và \(x^*\) thỏa \(h_j=0\), nên:

\[
\nabla h_j(x^*)^T(x-x^*)=0.
\]

Thay vào bất đẳng thức của \(f\), suy ra:

\[
f(x)\ge f(x^*).
\]

Vì điều này đúng với mọi điểm khả thi \(x\), \(x^*\) là nghiệm tối ưu toàn cục.

## 11. Vì sao cần giả thiết chính quy của ràng buộc?

Điều kiện KKT mô tả gradient mục tiêu bằng tổ hợp tuyến tính của gradient các ràng buộc hoạt động. Nếu gradient ràng buộc suy biến hoặc không biểu diễn đúng hình học của tập khả thi gần điểm tối ưu, có thể không tồn tại nhân tử KKT dù điểm đó thực sự tối ưu.

**Giả thiết chính quy** (*constraint qualification*, CQ) là một điều kiện về hình học hoặc đạo hàm của các ràng buộc, được dùng để bảo đảm định lý nhân tử Lagrange/KKT áp dụng được.

CQ không phải một ràng buộc bổ sung của bài toán. Nó là giả thiết kỹ thuật về cách các ràng buộc mô tả tập khả thi tại điểm đang xét.

Một số CQ phổ biến:

- LICQ: các gradient của ràng buộc hoạt động độc lập tuyến tính.
- MFCQ: có một hướng khả thi làm giảm nghiêm các ràng buộc bất đẳng thức đang hoạt động, đồng thời giữ các ràng buộc đẳng thức ở bậc nhất.
- Slater: trong bài toán lồi, tồn tại điểm khả thi nghiêm ngặt đối với mọi bất đẳng thức.

Các điều kiện này khác nhau về phạm vi và độ mạnh; không được xem chúng là cùng một giả thiết.

## 12. LICQ: điều kiện độc lập tuyến tính

**Linear Independence Constraint Qualification (LICQ)** tại điểm khả thi \(x^*\) yêu cầu tập các gradient sau độc lập tuyến tính:

\[
\{\nabla g_i(x^*):i\in I(x^*)\}
\cup
\{\nabla h_j(x^*):j=1,\ldots,p\}.
\]

Nói cách khác, các gradient của mọi bất đẳng thức hoạt động cùng các gradient của tất cả ràng buộc đẳng thức phải độc lập tuyến tính.

LICQ là điều kiện cục bộ mạnh. Nó bảo đảm các pháp tuyến ràng buộc hoạt động không bị trùng lặp tuyến tính, và là một CQ đủ để có các nhân tử KKT tại nghiệm tối ưu địa phương trong những giả thiết khả vi tiêu chuẩn.

Nếu LICQ đúng, các nhân tử KKT thường là duy nhất tại điểm đó. Nếu LICQ sai, không thể kết luận ngay KKT thất bại; có thể một CQ yếu hơn vẫn đúng.

### Ví dụ LICQ đúng

Trong \(\mathbb R^2\), xét hai ràng buộc hoạt động:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=y\le0.
\]

Tại gốc:

\[
\nabla g_1=(1,0),\qquad
\nabla g_2=(0,1).
\]

Hai vectơ độc lập tuyến tính, nên LICQ đúng.

### Ví dụ LICQ sai

Xét:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=2x\le0.
\]

Tại một điểm trên biên \(x=0\), hai gradient là \((1,0)\) và \((2,0)\), phụ thuộc tuyến tính. LICQ không đúng. Tuy vậy, hai ràng buộc mô tả cùng một nửa mặt phẳng; sự trùng lặp không nhất thiết làm bài toán mất nghiệm hay làm MFCQ thất bại.

## 13. MFCQ: điều kiện Mangasarian–Fromovitz

**Mangasarian–Fromovitz Constraint Qualification (MFCQ)** tại điểm khả thi \(x^*\) gồm hai yêu cầu:

1. Các gradient của các ràng buộc đẳng thức độc lập tuyến tính.
2. Tồn tại một hướng \(d\) sao cho:

\[
\nabla h_j(x^*)^Td=0
\quad\forall j,
\]

và:

\[
\boxed{\nabla g_i(x^*)^Td<0
\quad\forall i\in I(x^*).}
\]

Hướng \(d\) giữ các ràng buộc đẳng thức ở bậc nhất và làm giảm nghiêm tất cả bất đẳng thức đang hoạt động. Nó là một hướng đi vào phía trong của các ràng buộc hoạt động tại mức xấp xỉ bậc nhất.

MFCQ yếu hơn LICQ: LICQ suy ra MFCQ, nhưng MFCQ không nhất thiết suy ra LICQ. MFCQ vẫn đủ để bảo đảm tồn tại nhân tử KKT tại nghiệm tối ưu địa phương dưới các giả thiết khả vi tiêu chuẩn.

### Ví dụ

Xét tại gốc hai ràng buộc:

\[
g_1(x,y)=x\le0,\qquad
g_2(x,y)=y\le0.
\]

Chọn \(d=(-1,-1)\). Khi đó:

\[
\nabla g_1^Td=-1<0,\qquad
\nabla g_2^Td=-1<0.
\]

Không có ràng buộc đẳng thức, nên MFCQ đúng.

Nếu có ràng buộc đẳng thức, hướng \(d\) còn phải vuông góc với mọi gradient đẳng thức. Điều kiện đó có thể làm tập hướng khả thi bậc nhất nhỏ đi hoặc rỗng.

## 14. Slater: điểm khả thi nghiêm ngặt trong bài toán lồi

**Điều kiện Slater** là một CQ quan trọng cho bài toán lồi. Với mô hình cực tiểu có các hàm bất đẳng thức lồi và ràng buộc đẳng thức affine, Slater yêu cầu tồn tại một điểm \(x_s\) sao cho:

\[
h_j(x_s)=0\quad\forall j,
\]

và:

\[
\boxed{g_i(x_s)<0\quad\forall i.}
\]

Điểm \(x_s\) thỏa tất cả bất đẳng thức một cách nghiêm ngặt, trong khi vẫn thỏa các đẳng thức.

Trong trường hợp không có ràng buộc đẳng thức, chỉ cần một điểm nằm nghiêm bên trong tất cả các miền bất đẳng thức. Khi có đẳng thức affine, điểm Slater phải nằm trên không gian affine do các đẳng thức xác định.

Trong bài toán lồi hữu hạn chiều với các điều kiện chính quy thông dụng, Slater bảo đảm tính chất đối ngẫu mạnh và hỗ trợ sự tồn tại của nhân tử KKT tại nghiệm tối ưu đạt được. Slater là điều kiện dành cho cấu trúc lồi; không nên dùng nó như một CQ tổng quát cho mọi bài toán không lồi.

### Ví dụ Slater đúng

Xét:

\[
\min_x (x-2)^2
\quad\text{subject to}\quad x-1\le0.
\]

Chọn \(x_s=0\). Ta có:

\[
g(x_s)=0-1=-1<0.
\]

Vì hàm mục tiêu và ràng buộc đều lồi, điều kiện Slater được thỏa mãn.

### Trường hợp không có điểm khả thi nghiêm ngặt

Nếu một ràng buộc đẳng thức affine buộc biến nằm trên biên của một bất đẳng thức, có thể không tồn tại điểm thỏa bất đẳng thức nghiêm. Khi đó Slater theo dạng thông thường thất bại, dù bài toán vẫn có nghiệm và có thể tồn tại nhân tử KKT. Cần dùng phiên bản Slater tương đối hoặc một CQ khác phù hợp với miền khả thi.

## 15. Quan hệ giữa LICQ, MFCQ và Slater

Ba điều kiện có vai trò khác nhau:

| Điều kiện | Phạm vi chính | Ý tưởng |
|---|---|---|
| LICQ | Bài toán khả vi, xét cục bộ | Gradient ràng buộc hoạt động độc lập tuyến tính |
| MFCQ | Bài toán khả vi, xét cục bộ | Có hướng giảm nghiêm các bất đẳng thức hoạt động và giữ đẳng thức ở bậc nhất |
| Slater | Bài toán lồi | Có điểm khả thi nghiêm ngặt với các bất đẳng thức |

Trong mô hình khả vi tiêu chuẩn:

\[
\boxed{\text{LICQ}\Rightarrow\text{MFCQ}.}
\]

Chiều ngược lại không đúng nói chung. Slater không phải chỉ là một phiên bản khác của LICQ hay MFCQ; nó khai thác tính lồi và có thể đúng ngay cả khi các gradient ràng buộc hoạt động phụ thuộc tuyến tính.

Việc một CQ không đúng không đồng nghĩa KKT chắc chắn sai. Nó chỉ có nghĩa định lý dùng CQ đó không còn bảo đảm kết luận. Có thể một CQ yếu hơn vẫn đúng hoặc nghiệm vẫn có nhân tử KKT do cấu trúc riêng của bài toán.

## 16. Ví dụ CQ thất bại: nghiệm tối ưu nhưng không có nhân tử KKT

Xét bài toán một biến:

\[
\begin{aligned}
\min_x\quad &f(x)=-x\\
\text{subject to}\quad &g(x)=x^2\le0.
\end{aligned}
\]

Vì \(x^2\ge0\), điều kiện \(x^2\le0\) chỉ có thể xảy ra khi \(x=0\). Tập khả thi là:

\[
\mathcal F=\{0\}.
\]

Do chỉ có một điểm khả thi, \(x^*=0\) là nghiệm tối ưu toàn cục.

Tuy nhiên:

\[
g(0)=0,\qquad g'(0)=0,\qquad f'(0)=-1.
\]

Điều kiện dừng KKT sẽ yêu cầu:

\[
f'(0)+\lambda g'(0)=0
\]

tức:

\[
-1+\lambda\cdot0=0,
\]

điều này không thể xảy ra với bất kỳ \(\lambda\) hữu hạn nào.

Tại gốc, LICQ thất bại vì gradient của ràng buộc hoạt động bằng 0. MFCQ cũng thất bại vì không có hướng \(d\) nào thỏa:

\[
g'(0)d=0\cdot d<0.
\]

Ví dụ chứng minh rằng một nghiệm tối ưu vẫn có thể không thỏa KKT nếu thiếu giả thiết chính quy thích hợp.

## 17. Điều kiện Fritz–John và nhân tử bất thường

Khi không giả thiết CQ, một điều kiện cần tổng quát hơn thường được dùng là **điều kiện Fritz–John**. Với bài toán khả vi, tại một nghiệm tối ưu địa phương dưới các giả thiết phù hợp, tồn tại các nhân tử:

\[
\lambda_0\ge0,\qquad \lambda_i\ge0,\qquad \nu_j\in\mathbb R,
\]

không đồng thời bằng 0, sao cho:

\[
\lambda_0\nabla f(x^*)
+\sum_i\lambda_i\nabla g_i(x^*)
+\sum_j\nu_j\nabla h_j(x^*)=0,
\]

cùng với khả thi nguyên thủy và:

\[
\lambda_i g_i(x^*)=0.
\]

Nếu \(\lambda_0>0\), có thể chia tất cả nhân tử cho \(\lambda_0\) để chuẩn hóa \(\lambda_0=1\), thu được dạng KKT.

Nếu \(\lambda_0=0\), ta có trường hợp **nhân tử bất thường** (*abnormal multiplier*): phương trình dừng không cần chứa gradient của hàm mục tiêu. Điều này thường phản ánh sự suy biến của mô tả ràng buộc.

Trong ví dụ phần 16, tại \(x=0\), chọn \(\lambda_0=0\) và \(\lambda=1\). Khi đó:

\[
0\cdot f'(0)+1\cdot g'(0)=0.
\]

Điều kiện Fritz–John được thỏa, dù KKT không thể thỏa vì không thể chuẩn hóa \(\lambda_0\) thành 1.

Fritz–John giúp giải thích vai trò của CQ: CQ loại trừ trường hợp nhân tử bất thường và cho phép chuẩn hóa hệ số của gradient mục tiêu.

## 18. KKT trong bài toán lồi và đối ngẫu

Với bài toán lồi, hàm Lagrange còn liên hệ với **hàm đối ngẫu**:

\[
q(\lambda,\nu)=\inf_x L(x,\lambda,\nu),
\qquad \lambda\ge0.
\]

Với mọi điểm khả thi \(x\), ta có:

\[
q(\lambda,\nu)\le f(x).
\]

Do đó giá trị đối ngẫu cung cấp một cận dưới cho giá trị tối ưu của bài toán cực tiểu. Bài toán đối ngẫu tìm các nhân tử để làm cận dưới này lớn nhất có thể.

**Đối ngẫu yếu** luôn đúng trong thiết lập phù hợp: giá trị tối ưu đối ngẫu không vượt giá trị tối ưu nguyên thủy. **Đối ngẫu mạnh** xảy ra khi hai giá trị bằng nhau. Trong nhiều bài toán lồi, Slater là điều kiện đủ phổ biến để bảo đảm đối ngẫu mạnh.

Khi có đối ngẫu mạnh và nghiệm tối ưu đạt được, điều kiện KKT biểu diễn sự cân bằng giữa bài toán nguyên thủy và bài toán đối ngẫu. Đây là lý do KKT xuất hiện trong nhiều thuật toán tối ưu lồi.

## 19. Ý nghĩa của nhân tử Lagrange

Nhân tử của một ràng buộc hoạt động thường được diễn giải như **giá trị biên** (*shadow price*) của ràng buộc: nó mô tả mức thay đổi cận biên của giá trị tối ưu khi nới lỏng hoặc siết chặt giới hạn, dưới các giả thiết khả vi và ổn định thích hợp.

Trong ví dụ:

\[
\min_x (x-2)^2\quad\text{subject to }x\le b,
\]

khi \(b<2\), nghiệm là \(x^*=b\), giá trị tối ưu:

\[
v(b)=(b-2)^2.
\]

Đạo hàm theo \(b\):

\[
v'(b)=2(b-2).
\]

Tại \(b=1\), \(v'(1)=-2\). Nhân tử KKT ở phần 7 là \(\lambda^*=2\), nên:

\[
v'(1)=-\lambda^*.
\]

Với quy ước ràng buộc \(x-b\le0\), tăng \(b\) là nới lỏng giới hạn và làm giá trị tối ưu giảm. Dấu âm của đạo hàm phản ánh sự cải thiện đó. Diễn giải nhân tử như độ nhạy chỉ đúng khi các giả thiết về nghiệm và hàm giá trị được thỏa; không phải lúc nào nhân tử cũng có thể đọc trực tiếp như một đạo hàm.

## 20. KKT với ràng buộc biên

Ràng buộc hộp thường có dạng:

\[
\ell_i\le x_i\le u_i.
\]

Có thể chuyển thành hai bất đẳng thức:

\[
\ell_i-x_i\le0,\qquad x_i-u_i\le0.
\]

Mỗi biên có một nhân tử không âm và điều kiện bù trừ riêng. Ví dụ:

- Nếu \(x_i>\ell_i\), nhân tử của giới hạn dưới phải bằng 0.
- Nếu \(x_i<u_i\), nhân tử của giới hạn trên phải bằng 0.
- Nếu biến ở đúng biên, nhân tử tương ứng có thể dương hoặc bằng 0.

Với một biến nằm trong khoảng mở \(\ell_i<x_i<u_i\), cả hai ràng buộc đều không hoạt động, nên hai nhân tử biên bằng 0. Khi đó điều kiện dừng theo tọa độ đó trở về điều kiện không ràng buộc.

## 21. Điều kiện bậc hai và KKT

KKT chủ yếu là điều kiện bậc nhất. Trong bài toán không lồi, một điểm thỏa KKT chưa chắc là cực tiểu. Có thể cần xét Hessian của Lagrangian:

\[
\nabla_{xx}^2L(x^*,\lambda^*,\nu^*).
\]

Đối với cực tiểu địa phương, điều kiện cần bậc hai thường yêu cầu dạng toàn phương của Hessian Lagrangian không âm trên **nón tới hạn** (*critical cone*), là tập các hướng khả thi bậc nhất mà đạo hàm mục tiêu bậc nhất không giảm.

Một điều kiện đủ bậc hai nghiêm ngặt thường yêu cầu dạng toàn phương dương trên mọi hướng khác 0 trong nón tới hạn, cùng các giả thiết chính quy phù hợp. Phần này vượt ra ngoài hệ KKT bậc nhất, nhưng nhắc rằng phân loại ứng viên trong bài toán không lồi cần thêm thông tin độ cong.

## 22. Quy trình giải một bài toán KKT

1. **Đưa bài toán về dạng chuẩn:** xác định cực tiểu hay cực đại; viết mọi bất đẳng thức thành \(g_i(x)\le0\), mọi đẳng thức thành \(h_j(x)=0\).
2. **Kiểm tra tính khả vi:** xác định các đạo hàm của mục tiêu và ràng buộc có tồn tại tại điểm cần xét không.
3. **Xác định miền khả thi:** kiểm tra bài toán có điểm khả thi hay không và nhận diện các ràng buộc có thể hoạt động.
4. **Chọn CQ:** kiểm tra LICQ hoặc MFCQ cho bài toán khả vi tổng quát; với bài toán lồi, xem có thỏa Slater không.
5. **Lập Lagrangian:** dùng đúng dấu và đúng loại nhân tử.
6. **Viết bốn nhóm KKT:** khả thi nguyên thủy, khả thi đối ngẫu, dừng và bù trừ.
7. **Xét tập hoạt động:** thử các trường hợp ràng buộc hoạt động/không hoạt động nếu cần.
8. **Giải hệ:** tìm biến và nhân tử, đồng thời giữ các điều kiện dấu.
9. **Kiểm tra lại:** thay nghiệm vào mọi ràng buộc, phương trình dừng và điều kiện bù trừ.
10. **Kết luận đúng mức:** nếu bài toán lồi và thỏa điều kiện đủ, kết luận tối ưu toàn cục; nếu không, chỉ ghi nhận ứng viên KKT và phân tích thêm.

## 23. Mã Python minh họa một bài toán KKT đơn giản

Có thể dùng SciPy để tìm nghiệm số của bài toán:

\[
\min_x (x-2)^2\quad\text{subject to }1-x\ge0.
\]

SciPy biểu diễn ràng buộc bất đẳng thức theo dạng hàm không âm, vì vậy điều kiện \(x\le1\) được truyền dưới dạng \(1-x\ge0\). Đây là quy ước giao diện của thư viện, khác với quy ước \(g(x)\le0\) ta dùng khi viết KKT.

~~~python
from scipy.optimize import minimize

def objective(x):
    return (x[0] - 2.0) ** 2

constraints = [
    {"type": "ineq", "fun": lambda x: 1.0 - x[0]}
]

result = minimize(
    objective,
    x0=[0.0],
    constraints=constraints,
    method="SLSQP",
)

print("success:", result.success)
print("x*:", result.x)
print("objective:", result.fun)
~~~

Nghiệm số dự kiến gần \(x^*=1\), với giá trị mục tiêu bằng 1. Để tìm nhân tử KKT, dùng điều kiện dừng theo quy ước \(g(x)=x-1\le0\):

\[
2(x^*-2)+\lambda^*=0
\Rightarrow\lambda^*=2.
\]

Thuật toán số có thể trả về sai số nhỏ; cần kiểm tra residual của ràng buộc và điều kiện dừng thay vì yêu cầu kết quả dấu phẩy động phải bằng chính xác 1.

## 24. Những lỗi thường gặp

**Trộn quy ước dấu.** Với bài toán cực tiểu và \(g_i\le0\), nhân tử bất đẳng thức không âm và Lagrangian cộng \(\lambda_i g_i\). Nếu đổi sang \(g_i\ge0\), phải đổi quy ước tương ứng.

**Cho nhân tử đẳng thức phải không âm.** Nhân tử \(\nu_j\) của \(h_j=0\) là số thực tự do.

**Quên điều kiện bù trừ.** Chỉ viết gradient Lagrangian bằng 0 là chưa đủ; phải có \(\lambda_i g_i(x)=0\).

**Cho rằng mọi ràng buộc hoạt động có nhân tử dương.** Ràng buộc hoạt động vẫn có thể có nhân tử bằng 0.

**Áp dụng KKT như điều kiện cần mà không kiểm tra CQ.** Nghiệm tối ưu có thể không có nhân tử KKT khi ràng buộc suy biến.

**Xem KKT là điều kiện đủ trong mọi bài toán.** Với bài toán không lồi, điểm thỏa KKT có thể không phải cực tiểu. Tính lồi của mục tiêu và ràng buộc tạo ra điều kiện đủ quan trọng.

**Nhầm LICQ, MFCQ và Slater.** LICQ/MFCQ là các CQ vi phân cục bộ; Slater khai thác tính lồi và điểm khả thi nghiêm ngặt.

**Dùng Slater khi bài toán không lồi.** Điều kiện Slater cổ điển yêu cầu các hàm bất đẳng thức lồi và ràng buộc đẳng thức affine trong mô hình lồi.

**Bỏ qua biên hoặc điểm không khả vi.** Điều kiện gradient bằng 0 không bao phủ mọi điểm cực trị; cần kiểm tra biên và các điểm tới hạn khác.

**Đọc nhân tử như độ nhạy mà không xét giả thiết.** Diễn giải giá trị biên cần nghiệm ổn định và điều kiện khả vi thích hợp.

## 25. Tự kiểm tra

1. Viết mô hình cực tiểu tổng quát với bất đẳng thức \(g_i(x)\le0\) và đẳng thức \(h_j(x)=0\).
2. Viết Lagrangian theo quy ước dấu của bài.
3. Kể tên bốn nhóm điều kiện KKT.
4. Nhân tử của bất đẳng thức phải thỏa điều kiện dấu nào?
5. Nhân tử của đẳng thức có bị giới hạn dấu không?
6. Điều kiện bù trừ \(\lambda_i g_i(x)=0\) cho biết gì khi ràng buộc không hoạt động?
7. LICQ yêu cầu tập gradient nào độc lập tuyến tính?
8. MFCQ yêu cầu tồn tại hướng \(d\) thỏa các điều kiện nào?
9. LICQ và MFCQ có quan hệ kéo theo ra sao?
10. Slater yêu cầu điểm nào tồn tại trong bài toán lồi?
11. Vì sao Slater không phải CQ tổng quát cho bài toán không lồi?
12. Cho bài toán \(\min (x-2)^2\) với \(x\le1\). Tìm nghiệm KKT và nhân tử.
13. Cho bài toán \(\min x^2+y^2\) với \(x+y=1\). Tìm nghiệm và nhân tử đẳng thức.
14. Có thể có nghiệm tối ưu nhưng không có nhân tử KKT không? Nêu ví dụ.
15. Điều kiện nào làm KKT trở thành điều kiện đủ cho tối ưu toàn cục?

**Gợi ý trả lời:**

1. \(\min f(x)\) với \(g_i(x)\le0\), \(h_j(x)=0\).
2. \(L=f+\sum_i\lambda_i g_i+\sum_j\nu_jh_j\).
3. Khả thi nguyên thủy, khả thi đối ngẫu, dừng và bù trừ.
4. \(\lambda_i\ge0\).
5. Không; \(\nu_j\in\mathbb R\).
6. Nếu \(g_i(x)<0\), thì \(\lambda_i=0\).
7. Gradient của tất cả bất đẳng thức hoạt động và tất cả đẳng thức.
8. \(\nabla h_j^Td=0\) với mọi đẳng thức và \(\nabla g_i^Td<0\) với mọi bất đẳng thức hoạt động.
9. LICQ suy ra MFCQ; chiều ngược lại không đúng nói chung.
10. Một điểm thỏa mọi đẳng thức affine và mọi bất đẳng thức lồi một cách nghiêm ngặt.
11. Slater cổ điển dựa trên tính lồi; với bài toán không lồi cần CQ khác.
12. \(x^*=1,\lambda^*=2\).
13. \((x^*,y^*)=(1/2,1/2)\), \(\nu^*=-1\).
14. Có. \(\min -x\) với \(x^2\le0\) chỉ có điểm khả thi \(x=0\); gradient ràng buộc tại đó bằng 0 nên không thể thỏa stationarity KKT.
15. Bài toán lồi khả vi với mục tiêu lồi, bất đẳng thức lồi, đẳng thức affine; khi một điểm và nhân tử thỏa KKT thì điểm đó tối ưu toàn cục.

## Kết luận

Điều kiện KKT gồm khả thi nguyên thủy, khả thi đối ngẫu, dừng và bù trừ. Với quy ước cực tiểu và bất đẳng thức \(g_i\le0\), nhân tử bất đẳng thức không âm, nhân tử đẳng thức tự do dấu, còn tích giữa nhân tử và độ dư ràng buộc phải bằng 0. KKT thường là điều kiện cần cho nghiệm tối ưu địa phương khi một giả thiết chính quy như LICQ hoặc MFCQ được thỏa. Trong bài toán lồi, Slater là điều kiện chính quy quan trọng giúp bảo đảm tính chất đối ngẫu và sự tồn tại nhân tử; KKT khi đó có thể đặc trưng nghiệm tối ưu toàn cục. Nếu thiếu CQ, nghiệm tối ưu vẫn có thể tồn tại nhưng không có nhân tử KKT, như ví dụ ràng buộc suy biến \(x^2\le0\). Vì vậy, khi giải bài toán tối ưu, cần xác định quy ước dấu, kiểm tra giả thiết chính quy, giải đủ bốn nhóm KKT và chỉ đưa ra kết luận phù hợp với cấu trúc lồi hoặc các điều kiện bậc cao hơn.
