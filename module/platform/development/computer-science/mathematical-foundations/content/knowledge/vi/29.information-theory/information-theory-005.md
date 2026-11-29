# Độ phân kỳ KL và điều kiện để giá trị hữu hạn

Một nguồn thực sự tạo ký hiệu theo phân phối P, nhưng chương trình dự đoán hoặc mã hóa chúng bằng phân phối Q. Hai phân phối lệch nhau bao nhiêu theo tiêu chí thông tin? Điều gì xảy ra nếu Q gán xác suất 0 cho một kết quả mà P vẫn có thể tạo ra?

**Độ phân kỳ Kullback–Leibler**, viết tắt KL, đo mức chênh lệch theo kỳ vọng của logarit tỉ số xác suất. Đại lượng này có hướng và có thể nhận giá trị vô hạn. Vì vậy, trước khi tính một tổng hoặc tích phân, cần kiểm tra cả hỗ trợ của phân phối lẫn điều kiện hội tụ.

## 1. Định nghĩa trong trường hợp rời rạc

Cho hai phân phối P và Q trên cùng một tập ký hiệu \(\mathcal X\), với:

\[
p(x)=P(X=x),\qquad q(x)=Q(X=x).
\]

KL từ P đến Q theo cơ số 2 là:

\[
\boxed{
D_{\mathrm{KL}}(P\Vert Q)
=\sum_{x\in\mathcal X}p(x)\log_2\frac{p(x)}{q(x)}.
}
\]

Đơn vị là bit. Nếu dùng logarit tự nhiên, đơn vị là nat; kết quả theo bit bằng kết quả theo nat chia cho \(\ln2\).

Khi các tỉ số có nghĩa, đây là kỳ vọng theo **P**:

\[
D_{\mathrm{KL}}(P\Vert Q)
=\mathbb E_P\left[\log_2\frac{p(X)}{q(X)}\right].
\]

P xác định trọng số của các kết quả được lấy trung bình. Đổi P và Q làm đổi cả trọng số lẫn tỉ số, nên không thể xem hai chiều là như nhau.

Cả P và Q phải là các phân phối trên cùng những kết quả được phân biệt. Một bảng đếm chưa chuẩn hóa không tự là phân phối đầu vào của KL.

## 2. Quy ước khi có xác suất bằng 0

Định nghĩa cần xử lý riêng các trường hợp sau:

| Giá trị tại x | Đóng góp vào \(D_{\mathrm{KL}}(P\Vert Q)\) |
|---|---|
| \(p(x)>0,q(x)>0\) | \(p(x)\log_2[p(x)/q(x)]\) |
| \(p(x)=0,q(x)>0\) | 0 |
| \(p(x)=0,q(x)=0\) | 0 |
| \(p(x)>0,q(x)=0\) | \(+\infty\) |

Các ô có p bằng 0 không xuất hiện khi lấy trung bình theo P, nên không đóng góp. Không cần tính tỉ số \(0/0\) tại ô cả hai bằng 0.

Ngược lại, nếu Q cấm một kết quả mà P vẫn tạo ra với xác suất dương, logarit tỉ số của kết quả đó là vô hạn. Chỉ một ô như vậy đã làm KL bằng \(+\infty\).

Không được thay đóng góp đó bằng 0 để tránh lỗi số học: thao tác ấy bỏ chính phần bất đồng mạnh nhất giữa hai mô hình.

### 2.1. Điều kiện hỗ trợ

Trong trường hợp rời rạc, đặt:

\[
\operatorname{supp}_+(P)=\{x:p(x)>0\}.
\]

Điều kiện:

\[
\boxed{p(x)>0\Longrightarrow q(x)>0}
\]

nghĩa là:

\[
\operatorname{supp}_+(P)\subseteq\operatorname{supp}_+(Q).
\]

Nó còn được viết \(P\ll Q\), đọc là P tuyệt đối liên tục đối với Q. Ở mức phân phối tổng quát, ý nghĩa là mọi biến cố có xác suất Q bằng 0 cũng phải có xác suất P bằng 0.

Điều kiện có hướng. Q có thể đặt khối ở những kết quả mà P có xác suất 0 mà không tự làm \(D(P\Vert Q)\) vô hạn. Nhưng chính điều đó có thể làm chiều ngược \(D(Q\Vert P)\) vô hạn.

## 3. Trên bảng hữu hạn, điều kiện nào bảo đảm KL hữu hạn?

Giả sử \(\mathcal X\) hữu hạn và P, Q đều là phân phối hợp lệ. Khi đó:

\[
\boxed{
D_{\mathrm{KL}}(P\Vert Q)<\infty
\iff
p(x)>0\Longrightarrow q(x)>0.
}
\]

Nếu điều kiện hỗ trợ thất bại, có số hạng vô hạn như đã nêu. Nếu điều kiện đúng, mỗi ô có p dương có một logarit hữu hạn; tổng chỉ gồm hữu hạn số hạng, nên hữu hạn.

Điều kiện Q dương trên **mọi** ký hiệu là một điều kiện đủ, nhưng mạnh hơn yêu cầu cần thiết. Q chỉ cần dương trên những ký hiệu P có xác suất dương.

### 3.1. Ví dụ chiều thuận hữu hạn, chiều ngược vô hạn

Cho:

\[
P=(1,0),\qquad Q=\left(\frac12,\frac12\right).
\]

Ta có:

\[
D(P\Vert Q)=1\cdot\log_2\frac1{1/2}=1\text{ bit}.
\]

Nhưng:

\[
D(Q\Vert P)=+\infty
\]

vì kết quả thứ hai có xác suất Q bằng \(1/2\), trong khi P gán 0.

Vô hạn là một giá trị toán học của độ phân kỳ trong mô hình này, không nhất thiết là một lỗi tính toán.

### 3.2. Xác suất rất nhỏ vẫn khác xác suất bằng 0

Với \(P=(1,0)\), \(Q=(\varepsilon,1-\varepsilon)\), \(0<\varepsilon<1\):

\[
D(P\Vert Q)=\log_2\frac1\varepsilon.
\]

Giá trị hữu hạn với mọi \(\varepsilon>0\), nhưng tăng vô hạn khi \(\varepsilon\to0\). Điều kiện hữu hạn không bảo đảm độ phân kỳ nhỏ hoặc ổn định số nếu Q gán những xác suất cực nhỏ cho vùng P thường xuất hiện.

## 4. Một phép tính hữu hạn và tính bất đối xứng

Cho:

\[
P=(0.75,0.25),\qquad Q=(0.5,0.5).
\]

Tính theo từng ô:

\[
\begin{aligned}
D(P\Vert Q)
&=0.75\log_2(1.5)+0.25\log_2(0.5)\\
&\approx0.1887\text{ bit}.
\end{aligned}
\]

Ở chiều ngược:

\[
\begin{aligned}
D(Q\Vert P)
&=0.5\log_2(2/3)+0.5\log_2(2)\\
&\approx0.2075\text{ bit}.
\end{aligned}
\]

Cả hai đều hữu hạn nhưng không bằng nhau.

Chú ý số hạng ở ô thứ hai của chiều P đến Q là \(-0.25\). Một **đóng góp riêng** có thể âm khi \(p(x)<q(x)\), dù toàn bộ KL không âm.

Không được loại các số hạng âm để tạo ra một phép đo khác rồi vẫn gọi đó là KL. Cũng không được kết luận một kết quả tính âm là hợp lệ chỉ vì có những đóng góp riêng âm; tính không âm áp dụng cho tổng đầy đủ của hai phân phối hợp lệ.

KL không phải một khoảng cách theo nghĩa metric: nó không đối xứng và nói chung không thỏa bất đẳng thức tam giác. Từ “độ phân kỳ” giúp nhắc rằng cần giữ đúng các tính chất thực sự của đại lượng.

## 5. Vì sao KL không âm?

Xét bảng hữu hạn và điều kiện hỗ trợ đúng. Gọi S là tập ký hiệu có p dương. Dùng tính lõm của logarit:

\[
\begin{aligned}
-D(P\Vert Q)
&=\sum_{x\in S}p(x)\log_2\frac{q(x)}{p(x)}\\
&\le\log_2\left(\sum_{x\in S}p(x)\frac{q(x)}{p(x)}\right)\\
&=\log_2\left(\sum_{x\in S}q(x)\right)\\
&\le0.
\end{aligned}
\]

Vậy:

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)\ge0.}
\]

Đây là bất đẳng thức Gibbs. Nếu điều kiện hỗ trợ thất bại, KL bằng \(+\infty\), nên kết luận không âm vẫn đúng.

Để dấu bằng xảy ra, các tỉ số \(q(x)/p(x)\) trên S phải bằng nhau và tổng khối Q trên S phải bằng 1. Khi đó Q bằng P trên S và không còn khối ở ngoài S. Do đó:

\[
\boxed{D_{\mathrm{KL}}(P\Vert Q)=0\iff P=Q.}
\]

Kết quả không âm và điều kiện dấu bằng cũng đúng cho các phân phối tổng quát khi KL được định nghĩa thích hợp. Hai đại lượng này cho cách kiểm tra cơ bản khi tính toán: so một phân phối với chính nó phải cho 0, còn hai phân phối khác nhau không thể cho KL âm trong số học chính xác.

## 6. Diễn giải bằng entropy chéo và mất mát logarit

Giả sử nguồn thực là P. Khi mô hình dự đoán Q gán xác suất q cho kết quả x, mất mát logarit theo bit là:

\[
\ell_Q(x)=-\log_2q(x).
\]

Kỳ vọng theo P là entropy chéo:

\[
H(P,Q)=-\sum_xp(x)\log_2q(x).
\]

Nếu dùng đúng P, mất mát kỳ vọng là entropy:

\[
H(P)=-\sum_xp(x)\log_2p(x).
\]

Khi các biểu thức hữu hạn, khai triển logarit tỉ số cho:

\[
\boxed{D(P\Vert Q)=H(P,Q)-H(P).}
\]

Vì vậy, KL là phần mất mát logarit kỳ vọng tăng thêm khi dùng Q thay cho P. Trong diễn giải mã hóa lý tưởng, nó liên hệ với phần độ dài mã trung bình tăng thêm do dùng mô hình không khớp nguồn.

Nếu Q gán xác suất 0 cho một kết quả P có thể tạo ra, mất mát logarit của kết quả đó vô hạn. Đây là lý do điều kiện hỗ trợ có ý nghĩa thực chất trong dự đoán và mã hóa, không chỉ là điều kiện kỹ thuật của một công thức.

Với bảng hữu hạn, H(P) hữu hạn nên công thức hiệu cũng có thể được hiểu khi entropy chéo vô hạn. Nhưng trên tập vô hạn, nếu cả H(P) và H(P,Q) vô hạn, không được lấy \(\infty-\infty\) để định nghĩa KL. Khi ấy phải trở về logarit tỉ số hoặc định nghĩa tổng quát.

## 7. Trên tập đếm được, cùng hỗ trợ chưa đủ

Khi \(\mathcal X\) vô hạn đếm được, việc mỗi số hạng hữu hạn không bảo đảm tổng hữu hạn. Điều kiện \(P\ll Q\) vẫn cần thiết, nhưng còn phải kiểm tra phần đuôi của logarit tỉ số theo P.

Đặt:

\[
L(x)=\log_2\frac{p(x)}{q(x)},
\]

trên những x có p dương và q dương. Điều kiện hữu hạn chính xác có thể viết:

\[
\boxed{\mathbb E_P[L(X)^+]<\infty,}
\]

với \(u^+=\max(u,0)\), cùng điều kiện \(P\ll Q\).

Phần dương kiểm soát những vùng mà P đặt nhiều khối hơn Q. Phần âm của logarit tỉ số trong định nghĩa KL được chặn về tổng độ lớn, nên không gây giá trị \(-\infty\) hoặc phép trừ hai phần vô hạn.

### 7.1. Vì sao phần âm luôn hữu hạn?

Trên vùng \(p(x)<q(x)\), đặt \(t=p(x)/q(x)\in(0,1)\). Ta có:

\[
p(x)\log_2\frac{q(x)}{p(x)}
=\frac{q(x)}{\ln2}\,t\ln\frac1t.
\]

Hàm \(t\ln(1/t)\) không vượt \(1/e\) trên \((0,1)\). Vì thế tổng phần âm về độ lớn không vượt:

\[
\frac1{e\ln2}\sum_{x:p(x)<q(x)}q(x)
\le\frac1{e\ln2}.
\]

Như vậy, dưới điều kiện hỗ trợ, KL có thể là một số hữu hạn không âm hoặc \(+\infty\). Cần kiểm tra đóng góp dương ở đuôi, thay vì cố ghép các phần vô hạn để triệt tiêu.

### 7.2. Phản ví dụ cùng hỗ trợ nhưng KL vô hạn

Trên các số nguyên dương, cho:

\[
p_k=2^{-k},\qquad k=1,2,\ldots.
\]

Đặt:

\[
Z=\sum_{k=1}^{\infty}2^{-2^k},
\qquad q_k=\frac{2^{-2^k}}Z.
\]

Ta có \(0<Z<\infty\), và cả hai dãy đều được chuẩn hóa thành phân phối. Mọi \(p_k,q_k\) đều dương: hỗ trợ hoàn toàn giống nhau.

Nhưng:

\[
\log_2\frac{p_k}{q_k}
=2^k-k+\log_2Z.
\]

Đóng góp vào KL là:

\[
p_k\log_2\frac{p_k}{q_k}
=1-k2^{-k}+(\log_2Z)2^{-k}.
\]

Số hạng này tiến về 1 khi k tăng, nên tổng của chúng phân kỳ lên \(+\infty\). Q giảm ở đuôi quá nhanh so với P; những logarit phạt rất lớn bù quá mức cho xác suất P nhỏ.

Ví dụ bác bỏ suy luận “không có ô q bằng 0 thì KL luôn hữu hạn” khi bảng không còn hữu hạn.

## 8. Điều kiện trong trường hợp liên tục và tổng quát

Nếu P và Q có mật độ f, g theo cùng một độ đo nền, công thức theo bit là:

\[
\boxed{D(P\Vert Q)=\int f(x)\log_2\frac{f(x)}{g(x)}\,dx,}
\]

với những quy ước tương ứng trên các vùng mật độ bằng 0.

Cần phân biệt “tại một điểm” với “trên một vùng có khối xác suất P dương”. Một điểm đơn lẻ có g bằng 0 không tự làm KL vô hạn nếu điểm đó có xác suất P bằng 0.

Điều kiện hỗ trợ theo nghĩa xác suất là:

\[
P(\{x:g(x)=0\})=0,
\]

khi cả hai có mật độ như trên. Sau điều kiện đó, để KL hữu hạn còn cần:

\[
\boxed{
\int f(x)\left(\log_2\frac{f(x)}{g(x)}\right)^+dx<\infty.
}
\]

Mật độ g dương trên toàn miền không đủ bảo đảm tích phân hữu hạn; tỉ số f/g có thể tăng quá nhanh ở những vùng P vẫn đặt khối đáng kể.

### 8.1. Diễn đạt bằng tỉ số phân phối

Trong mô hình tổng quát, nếu \(P\ll Q\), có một tỉ số mật độ theo độ đo, ký hiệu \(r=dP/dQ\). Khi đó:

\[
D(P\Vert Q)=\int\log_2r\,dP
=\int r\log_2r\,dQ.
\]

Nếu \(P\not\ll Q\), định nghĩa KL bằng \(+\infty\).

Cách viết này bao quát rời rạc, có mật độ và các phân phối hỗn hợp. Phần âm vẫn bị chặn nhờ \(r\ln r\ge-1/e\); tính hữu hạn phụ thuộc phần dương của tích phân.

Không cần kỹ thuật độ đo để tính những bảng hữu hạn, nhưng khái niệm này giúp phát biểu điều kiện đúng: phải so **khối xác suất của biến cố**, không chỉ so tên miền hoặc giá trị của một mật độ ở vài điểm.

### 8.2. Khối điểm so với phân phối liên tục

Cho P đặt toàn bộ khối tại một điểm a, còn Q là một phân phối liên tục có \(Q(\{a\})=0\). Khi đó:

\[
P(\{a\})=1,\qquad Q(\{a\})=0,
\]

nên \(D(P\Vert Q)=+\infty\).

Nếu Q có mật độ g dương tại a, điều đó không thay đổi kết luận. Mật độ dương không phải xác suất dương của điểm a. P cũng không có mật độ thông thường theo độ dài để có thể thay trực tiếp vào một tỉ số hai mật độ như thể cả hai đều liên tục.

## 9. Ví dụ: KL giữa hai phân phối chuẩn

Xét:

\[
P=\mathcal N(\mu_P,\sigma_P^2),
\qquad Q=\mathcal N(\mu_Q,\sigma_Q^2),
\]

với \(\sigma_P,\sigma_Q>0\). Cả hai mật độ đều dương trên trục thực. Logarit tỉ số theo cơ số tự nhiên là một biểu thức bậc hai theo x. P có mômen bậc hai hữu hạn, nên kỳ vọng biểu thức đó hữu hạn.

Công thức theo nat là:

\[
\boxed{
D(P\Vert Q)
=\ln\frac{\sigma_Q}{\sigma_P}
+\frac{\sigma_P^2+(\mu_P-\mu_Q)^2}{2\sigma_Q^2}
-\frac12.
}
\]

Muốn kết quả theo bit, chia cả biểu thức cho \(\ln2\).

Nếu hai phương sai bằng \(\sigma^2\):

\[
D(P\Vert Q)=\frac{(\mu_P-\mu_Q)^2}{2\sigma^2}
\]

theo nat. Trong trường hợp đặc biệt này hai chiều bằng nhau, nhưng không được suy ra KL đối xứng nói chung.

Ví dụ, P bằng \(\mathcal N(0,1)\), Q bằng \(\mathcal N(1,1)\) cho KL bằng \(1/2\) nat, xấp xỉ 0.7213 bit.

Ví dụ cho thấy hai bước của lập luận hữu hạn: mật độ dương xử lý điều kiện tuyệt đối liên tục; mômen bậc hai hữu hạn xử lý kỳ vọng của logarit tỉ số. Chỉ bước đầu sẽ chưa đủ trong một họ phân phối tùy ý.

## 10. Các điều kiện đủ thuận tiện

Không phải lúc nào cũng cần tính toàn bộ KL để biết nó hữu hạn. Có thể dùng các điều kiện đủ phù hợp.

### 10.1. Chặn dưới xác suất Q trên một bảng hữu hạn

Nếu \(q(x)\ge\varepsilon>0\) với mọi x có p dương, thì:

\[
\begin{aligned}
D(P\Vert Q)
&=\sum_xp(x)\log_2\frac1{q(x)}-H(P)\\
&\le\log_2\frac1\varepsilon.
\end{aligned}
\]

Ta dùng \(H(P)\ge0\) cho phân phối rời rạc hữu hạn. Điều kiện này bảo đảm cả hữu hạn và một cận trên cụ thể.

### 10.2. Chặn tỉ số xác suất hoặc mật độ

Nếu \(P\ll Q\) và:

\[
\frac{dP}{dQ}\le M<\infty
\]

gần như chắc chắn theo P, thì:

\[
\boxed{D(P\Vert Q)\le\log_2M.}
\]

Ở đây M phải đủ lớn để điều kiện phù hợp với các phân phối. Đây là điều kiện đủ, không phải điều kiện cần: tỉ số có thể không bị chặn mà logarit tỉ số vẫn có kỳ vọng hữu hạn.

### 10.3. Cùng một phép đổi biến không làm đổi KL

Nếu biến đổi cả P và Q bằng cùng một phép đổi biến một-một phù hợp, KL giữ nguyên. Trong công thức mật độ, các hệ số Jacobian triệt tiêu trong tỉ số rồi được xử lý bởi phép đổi biến của tích phân.

Điều này khác entropy vi phân, vốn có thể thay đổi khi đổi thang đo. KL so sánh hai phân phối trên cùng cơ chế biểu diễn, không phải độ cao riêng của một mật độ.

Một phép gộp nhiều giá trị thành một có thể làm mất thông tin phân biệt P và Q. Việc đổi cách phân nhóm vì thế có thể làm thay đổi KL, không phải chỉ là đổi đơn vị.

## 11. Làm trơn phân phối: tạo một mô hình mới

Trên m ký hiệu, một cách bảo đảm Q dương là trộn với phân phối đều U:

\[
Q_\eta=(1-\eta)Q+\eta U,
\qquad0<\eta<1.
\]

Khi đó:

\[
q_\eta(x)\ge\frac\eta m,
\]

nên với mọi P trên cùng bảng:

\[
\boxed{D(P\Vert Q_\eta)\le\log_2\frac m\eta<\infty.}
\]

Làm trơn có thể là một lựa chọn mô hình phù hợp khi những ô 0 của Q đến từ dữ liệu hữu hạn chưa thấy ký hiệu hiếm. Nhưng nó đã thay Q bằng \(Q_\eta\); kết quả mới không phải KL của Q ban đầu.

Nếu ô 0 biểu diễn một điều kiện bất khả thực sự của mô hình, làm trơn thay đổi điều kiện đó. Cần nói rõ mục tiêu trước khi điều chỉnh.

Không được thêm một hằng số nhỏ vào mọi ô rồi quên chuẩn hóa. Cũng không được gọi một giá trị hữu hạn sau khi cắt xác suất là bằng giá trị vô hạn của mô hình chưa cắt.

## 12. Tính toán số học và kiểm tra đầu vào

Một thuật toán cơ sở cho bảng hữu hạn là:

```text
kiểm tra P và Q cùng tập ký hiệu
kiểm tra mọi khối không âm và tổng mỗi bảng bằng 1

result = 0
với mỗi ký hiệu x:
    nếu p[x] = 0:
        tiếp tục
    nếu q[x] = 0:
        trả về +vô cùng
    result += p[x] * (log2(p[x]) - log2(q[x]))

trả về result
```

Tính hiệu hai logarit thường tránh tạo tỉ số p/q quá lớn hoặc quá nhỏ trước khi lấy log. Tuy nhiên, nếu bản thân p hoặc q đã bị làm tròn thành 0 do hụt số, chương trình có thể nhầm một xác suất dương rất nhỏ với xác suất 0 thực sự.

Khi mô hình được cho bằng log-xác suất, có thể làm việc trực tiếp với các log đó. Chẳng hạn, các điểm số z có thể được chuẩn hóa theo:

\[
\log q_i=z_i-\log\sum_j e^{z_j}.
\]

Tổng log có thể được tính ổn định bằng cách trừ điểm số lớn nhất trước khi lấy hàm mũ. Đây là một kỹ thuật số học; nó không loại bỏ yêu cầu chuẩn hóa hoặc giải quyết điều kiện hữu hạn của một phân bố vô hạn.

Một kết quả hơi âm ở mức sai số làm tròn có thể là vấn đề số học, nhưng một giá trị âm đáng kể đòi hỏi xem lại đầu vào và công thức. Không nên tự xóa dấu âm trước khi hiểu nguyên nhân.

### 12.1. Cắt một bảng vô hạn làm thay đổi câu hỏi

Nếu chỉ giữ k giá trị đầu của phân phối vô hạn:

- Tổng khối được giữ có thể nhỏ hơn 1.
- Chuẩn hóa lại tạo phân phối có điều kiện trên vùng được giữ.
- Phần đuôi bị bỏ có thể quyết định KL hữu hạn hay vô hạn.

Phản ví dụ ở phần tập đếm được có mọi tổng hữu hạn của các số hạng đều hữu hạn, nhưng giới hạn của chúng vẫn bằng \(+\infty\). Một phép tính trên bảng cắt hữu hạn chưa chứng minh KL đầy đủ hữu hạn.

## 13. Quy trình xác định giá trị hữu hạn

Có thể kiểm tra theo thứ tự:

1. **Xác định đúng hai phân phối và chiều:** trọng số đang lấy theo P hay Q?
2. **Kiểm tra tính hợp lệ:** cùng không gian kết quả, không âm, chuẩn hóa.
3. **Kiểm tra tuyệt đối liên tục:** có biến cố Q cho xác suất 0 nhưng P cho xác suất dương không?
4. **Nếu bảng hữu hạn:** điều kiện bước 3 là đủ để kết luận hữu hạn.
5. **Nếu tập vô hạn hoặc mô hình liên tục:** kiểm tra kỳ vọng phần dương của logarit tỉ số.
6. **Chọn cách tính:** tổng, tích phân, công thức riêng hoặc một cận được chứng minh.
7. **Ghi rõ đơn vị và xấp xỉ:** cơ số log, phần đuôi, cắt bảng hay làm trơn đã dùng.

Điều kiện hữu hạn là một tính chất toán học của P và Q. Giá trị rất lớn, lỗi tràn số và việc trả về vô cùng của công cụ tính toán có thể cần được phân biệt với chính tính chất đó.

## 14. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đảo P và Q mà coi kết quả không đổi | KL có hướng | Nêu phân phối tạo dữ liệu và phân phối so sánh |
| Bỏ ô \(p>0,q=0\) | Làm mất đóng góp vô hạn | Trả về \(+\infty\) theo định nghĩa |
| Tính \(0/0\) tại ô cả hai bằng 0 | Tỉ số không cần được đánh giá | Bỏ mọi ô có p bằng 0 |
| Coi mọi số hạng phải không âm | Tính không âm chỉ áp dụng toàn tổng | Giữ cả những đóng góp âm hữu hạn |
| Coi cùng hỗ trợ luôn đủ | Có thể phân kỳ ở đuôi vô hạn | Kiểm tra thêm tính khả tích của logarit tỉ số |
| So mật độ ở một điểm như khối xác suất | Mật độ không phải xác suất điểm | Kiểm tra tuyệt đối liên tục theo biến cố |
| Dùng \(H(P,Q)-H(P)\) khi cả hai vô hạn | Phép trừ không xác định | Dùng trực tiếp logarit tỉ số |
| Làm trơn rồi báo là KL ban đầu | Hai phân phối đã thay đổi | Ghi rõ mô hình sau làm trơn |
| Cắt phần đuôi rồi kết luận hữu hạn cho toàn bộ | Tổng hữu hạn không xác định hội tụ của chuỗi | Phân tích đuôi hoặc sai số cắt |
| Gọi KL là metric | Thiếu đối xứng và bất đẳng thức tam giác | Dùng đúng các tính chất của độ phân kỳ |

## 15. Bài tập tự kiểm tra

### Bài 1: Đổi chiều

Cho \(P=(1,0)\), \(Q=(1/4,3/4)\). Tính KL theo bit ở hai chiều.

**Lời giải:**

\[
D(P\Vert Q)=\log_2 4=2\text{ bit},
\qquad D(Q\Vert P)=+\infty.
\]

Chiều ngược có khối Q dương tại vị trí P bằng 0.

### Bài 2: Ô bằng 0 ở cả hai bảng

P và Q trên ba ký hiệu cùng bằng \((1/2,1/2,0)\). Đóng góp của ký hiệu cuối là gì và KL bằng bao nhiêu?

**Lời giải:** Đóng góp cuối bằng 0 theo quy ước. Hai phân phối giống nhau nên KL bằng 0; không cần tính tỉ số \(0/0\).

### Bài 3: Điều kiện trên bảng hữu hạn

Một bảng P có m ký hiệu, mọi q tại những ô p dương đều lớn hơn 0. Có cần kiểm tra hội tụ một chuỗi vô hạn để biết KL hữu hạn không?

**Lời giải:** Không. Bảng hữu hạn chỉ tạo hữu hạn số hạng hữu hạn. Tuy nhiên, vẫn cần kiểm tra đầu vào là hai phân phối hợp lệ.

### Bài 4: Cùng hỗ trợ trên tập đếm được

Hai phân phối đều dương tại mọi số nguyên dương. Có thể kết luận KL hữu hạn chỉ từ đó không?

**Lời giải:** Không. Cần kiểm tra kỳ vọng phần dương của logarit tỉ số. Q có thể giảm quá nhanh ở đuôi so với P, như phản ví dụ \(p_k=2^{-k}\), \(q_k\) tỉ lệ với \(2^{-2^k}\).

### Bài 5: Mật độ dương tại một điểm

P đặt toàn bộ khối tại 0; Q chuẩn tắc, có mật độ dương tại 0. KL từ P tới Q có hữu hạn không?

**Lời giải:** Không. Q vẫn có xác suất của tập \(\{0\}\) bằng 0, còn P cho xác suất 1. P không tuyệt đối liên tục đối với Q, nên KL bằng \(+\infty\).

### Bài 6: Làm trơn

Q có một ô 0; thay nó bằng \(Q_\eta=(1-\eta)Q+\eta U\) trên m ký hiệu. Vì sao KL từ mọi P trên bảng tới \(Q_\eta\) hữu hạn? Có phải giá trị đó bằng KL tới Q không?

**Lời giải:** Mỗi ô \(q_\eta\) ít nhất bằng \(\eta/m>0\), nên bảng hữu hạn thỏa điều kiện hỗ trợ và có cận \(\log_2(m/\eta)\). Đây là KL tới phân phối mới, không nhất thiết bằng KL tới Q.

## 16. Các điểm cần ghi nhớ

KL là kỳ vọng theo P của logarit tỉ số P trên Q. Nó không âm, bằng 0 đúng khi hai phân phối bằng nhau, có hướng và có thể bằng \(+\infty\).

Trên bảng hữu hạn, KL hữu hạn đúng khi Q không đặt xác suất 0 ở nơi P có khối dương. Trên tập đếm được hoặc mô hình liên tục, điều kiện tuyệt đối liên tục vẫn chưa đủ; phần dương của logarit tỉ số còn phải có kỳ vọng hữu hạn.

Tính toán cần giữ đúng quy ước ô 0, cơ số log và mô hình đầy đủ. Làm trơn, chuẩn hóa lại hoặc cắt phần đuôi đều có thể thay đổi phân phối được so sánh, nên phải được nêu rõ thay vì dùng để che một độ phân kỳ vô hạn của mô hình ban đầu.