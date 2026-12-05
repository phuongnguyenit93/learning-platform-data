# Phân phối siêu bội và lấy mẫu không hoàn lại

## 1. Bài toán lấy mẫu không hoàn lại

Trong nhiều tình huống, ta chọn một số phần tử từ một tập hữu hạn và không đưa phần tử đã chọn trở lại tập trước lượt chọn tiếp theo. Cách chọn này gọi là **lấy mẫu không hoàn lại**.

Ví dụ:

- Chọn một số sản phẩm từ một lô hàng để kiểm tra chất lượng.
- Rút nhiều lá bài từ một bộ bài mà không trả lá đã rút về bộ bài.
- Chọn thành viên từ một nhóm hữu hạn để tham gia một hoạt động.
- Lấy mẫu hồ sơ từ kho dữ liệu để ước lượng số hồ sơ thuộc một nhóm nhất định.

Vì phần tử đã chọn không được trả lại, thành phần của tập còn lại thay đổi sau mỗi lượt. Các lượt chọn vì thế không độc lập. Mô hình xác suất phù hợp cho số phần tử thuộc nhóm quan tâm trong mẫu là **phân phối siêu bội** (hypergeometric distribution).

## 2. Định nghĩa và các tham số

Giả sử một quần thể hữu hạn có:

- \(N\) phần tử tất cả.
- \(K\) phần tử thuộc nhóm được gọi là **thành công**.
- \(N-K\) phần tử còn lại, gọi là **thất bại**.
- Chọn ngẫu nhiên \(n\) phần tử, không hoàn lại.

Gọi \(X\) là số phần tử thành công trong mẫu. Khi đó \(X\) có phân phối siêu bội với các tham số \(N,K,n\), ký hiệu

\[
\boxed{X\sim\operatorname{Hypergeometric}(N,K,n).}
\]

Các tham số phải thỏa mãn

\[
N\ge1,\qquad 0\le K\le N,\qquad 0\le n\le N.
\]

Biến \(X\) đếm số thành công, không đếm thứ tự rút. Chẳng hạn, khi chọn 3 sản phẩm từ một lô, việc chọn sản phẩm A trước rồi B sau tạo ra cùng một mẫu với việc chọn B trước rồi A sau.

Miền giá trị có thể có của \(X\) là các số nguyên \(x\) thỏa mãn

\[
\boxed{\max(0,n-(N-K))\le x\le\min(n,K).}
\]

Giới hạn dưới xuất hiện vì không thể chọn nhiều hơn \(N-K\) phần tử thất bại. Giới hạn trên xuất hiện vì số thành công không thể vượt quá số thành công có trong quần thể hoặc số phần tử được lấy.

## 3. Hàm khối xác suất

Mỗi mẫu gồm \(n\) phần tử khác nhau có cùng khả năng được chọn. Tổng số mẫu như vậy là

\[
\binom{N}{n}.
\]

Để mẫu có đúng \(x\) phần tử thành công:

1. Chọn \(x\) phần tử trong \(K\) phần tử thành công: có \(\binom Kx\) cách.
2. Chọn \(n-x\) phần tử trong \(N-K\) phần tử thất bại: có \(\binom{N-K}{n-x}\) cách.

Theo quy tắc nhân, số mẫu thỏa mãn là

\[
\binom Kx\binom{N-K}{n-x}.
\]

Chia cho tổng số mẫu, ta được **hàm khối xác suất** (PMF):

\[
\boxed{
P(X=x)=
\frac{\binom Kx\binom{N-K}{n-x}}
{\binom Nn}
}
\]

với \(x\) thuộc miền giá trị đã xác định. Ngoài miền này, \(P(X=x)=0\).

Các hệ số tổ hợp tự động loại bỏ trường hợp không đủ phần tử để chọn. Ví dụ, nếu \(x>K\) thì không thể chọn \(x\) thành công; nếu \(n-x>N-K\) thì không đủ phần tử thất bại.

### 3.1. Vì sao các xác suất cộng lại bằng 1?

Mỗi mẫu gồm \(n\) phần tử được phân loại duy nhất theo số thành công \(x\). Do đó, các nhóm mẫu ứng với những giá trị \(x\) khác nhau tạo thành một phân hoạch của tất cả các mẫu.

Đẳng thức tổ hợp tương ứng là đồng nhất thức Vandermonde:

\[
\sum_x\binom Kx\binom{N-K}{n-x}
=\binom Nn.
\]

Chia hai vế cho \(\binom Nn\), ta có

\[
\sum_xP(X=x)=1.
\]

Đây là kiểm tra quan trọng khi lập bảng xác suất cho một biến ngẫu nhiên siêu bội.

## 4. Ví dụ: kiểm tra một lô sản phẩm

Một lô có 12 sản phẩm, trong đó 5 sản phẩm bị lỗi và 7 sản phẩm đạt yêu cầu. Chọn ngẫu nhiên 4 sản phẩm để kiểm tra, không hoàn lại. Gọi \(X\) là số sản phẩm lỗi trong mẫu.

Ta có

\[
N=12,\qquad K=5,\qquad n=4.
\]

Vì vậy,

\[
X\sim\operatorname{Hypergeometric}(12,5,4).
\]

Miền giá trị:

\[
\max(0,4-7)\le X\le\min(4,5),
\]

nên \(X\in\{0,1,2,3,4\}\).

Xác suất có đúng 2 sản phẩm lỗi là

\[
\begin{aligned}
P(X=2)
&=\frac{\binom52\binom72}{\binom{12}4}\\
&=\frac{10\cdot21}{495}\\
&=\frac{14}{33}\\
&\approx0{,}4242.
\end{aligned}
\]

Vậy xác suất mẫu có đúng 2 sản phẩm lỗi khoảng \(42{,}42\%\).

Ta cũng có thể lập toàn bộ phân phối:

| Số sản phẩm lỗi \(x\) | Số mẫu thỏa mãn | \(P(X=x)\) |
|---:|---:|---:|
| 0 | \(\binom50\binom74=35\) | \(35/495\) |
| 1 | \(\binom51\binom73=175\) | \(175/495\) |
| 2 | \(\binom52\binom72=210\) | \(210/495\) |
| 3 | \(\binom53\binom71=70\) | \(70/495\) |
| 4 | \(\binom54\binom70=5\) | \(5/495\) |
| **Tổng** | **495** | **1** |

Xác suất có ít nhất một sản phẩm lỗi có thể tính bằng biến cố đối:

\[
\begin{aligned}
P(X\ge1)
&=1-P(X=0)\\
&=1-\frac{\binom50\binom74}{\binom{12}4}\\
&=1-\frac{35}{495}\\
&=\frac{92}{99}\\
&\approx92{,}93\%.
\end{aligned}
\]

Dùng biến cố đối thường giúp phép tính gọn hơn khi đề bài hỏi “ít nhất một” hoặc “có ít nhất một phần tử thuộc nhóm”.

## 5. Tính kỳ vọng

Kỳ vọng của biến siêu bội là

\[
\boxed{E[X]=n\frac KN.}
\]

Có thể chứng minh công thức bằng biến chỉ báo. Đánh số \(n\) vị trí được rút và đặt

\[
I_i=
\begin{cases}
1,&\text{nếu phần tử ở lượt }i\text{ là thành công},\\
0,&\text{nếu phần tử ở lượt }i\text{ là thất bại}.
\end{cases}
\]

Tổng số thành công là

\[
X=I_1+I_2+\cdots+I_n.
\]

Mỗi vị trí rút có xác suất nhận thành công bằng \(K/N\), nên

\[
E[I_i]=\frac KN.
\]

Dùng tính tuyến tính của kỳ vọng, không cần các \(I_i\) độc lập:

\[
\begin{aligned}
E[X]
&=E[I_1]+\cdots+E[I_n]\\
&=n\frac KN.
\end{aligned}
\]

**Diễn giải.** Nếu tỷ lệ thành công trong quần thể là \(K/N\), số thành công trung bình trong mẫu kích thước \(n\) bằng kích thước mẫu nhân với tỷ lệ đó.

Trong ví dụ lô sản phẩm:

\[
E[X]=4\cdot\frac5{12}=\frac53\approx1{,}67.
\]

Điều này không có nghĩa một mẫu cụ thể có thể chứa \(1{,}67\) sản phẩm lỗi. Kỳ vọng là trung bình dài hạn của số lỗi qua nhiều lần lấy mẫu cùng quy trình.

## 6. Phương sai và hiệu chỉnh quần thể hữu hạn

Phương sai của phân phối siêu bội là

\[
\boxed{
\operatorname{Var}(X)
=n\frac KN\left(1-\frac KN\right)
\frac{N-n}{N-1}
}
\]

với \(N>1\).

Thừa số

\[
\frac{N-n}{N-1}
\]

được gọi là **hệ số hiệu chỉnh quần thể hữu hạn** trong công thức phương sai. Nó phản ánh việc lấy mẫu không hoàn lại làm các lượt chọn phụ thuộc và làm độ biến động của tổng số thành công nhỏ hơn so với mô hình lấy mẫu có hoàn lại với cùng tỷ lệ thành công.

### 6.1. Chứng minh bằng biến chỉ báo

Với \(p=K/N\), ta có

\[
\operatorname{Var}(I_i)=p(1-p).
\]

Với hai lượt khác nhau \(i\ne j\), xác suất cả hai đều thành công là

\[
P(I_i=1,I_j=1)=\frac{K}{N}\frac{K-1}{N-1}.
\]

Do đó,

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=E[I_iI_j]-E[I_i]E[I_j]\\
&=\frac{K(K-1)}{N(N-1)}-\left(\frac KN\right)^2\\
&=-\frac{p(1-p)}{N-1}.
\end{aligned}
\]

Hiệp phương sai âm cho thấy sau khi đã rút được một phần tử thành công, tỷ lệ thành công trong phần quần thể còn lại giảm.

Vì \(X=\sum_{i=1}^nI_i\), phương sai của tổng là

\[
\begin{aligned}
\operatorname{Var}(X)
&=\sum_{i=1}^{n}\operatorname{Var}(I_i)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j)\\
&=np(1-p)+n(n-1)\left(-\frac{p(1-p)}{N-1}\right)\\
&=np(1-p)\frac{N-n}{N-1}.
\end{aligned}
\]

Thay \(p=K/N\) thu được công thức phương sai.

### 6.2. Tính phương sai trong ví dụ

Với \(N=12\), \(K=5\), \(n=4\):

\[
\begin{aligned}
\operatorname{Var}(X)
&=4\cdot\frac5{12}\cdot\frac7{12}
\cdot\frac{12-4}{12-1}\\
&=\frac{70}{99}\\
&\approx0{,}7071.
\end{aligned}
\]

Độ lệch chuẩn là

\[
\sigma_X=\sqrt{\frac{70}{99}}\approx0{,}841.
\]

## 7. So sánh phân phối siêu bội với phân phối nhị thức

Cả phân phối siêu bội và phân phối nhị thức đều đếm số lần thành công trong \(n\) lượt. Khác biệt nằm ở cách lấy mẫu.

| Đặc điểm | Siêu bội | Nhị thức |
|---|---|---|
| Cơ chế | Lấy mẫu không hoàn lại | Các phép thử độc lập với xác suất thành công cố định |
| Quần thể | Hữu hạn, có \(K\) thành công trong \(N\) phần tử | Mỗi lượt có xác suất thành công \(p\) |
| Xác suất thành công qua các lượt | Thay đổi theo kết quả các lượt trước | Giữ nguyên \(p\) |
| Độc lập giữa các lượt | Không độc lập | Độc lập |
| Kỳ vọng | \(nK/N\) | \(np\) |
| Phương sai | \(np(1-p)(N-n)/(N-1)\) | \(np(1-p)\) |

Nếu lấy mẫu có hoàn lại từ quần thể mà tỷ lệ thành công là \(p=K/N\), mỗi lượt có cùng xác suất thành công và các lượt độc lập. Khi đó số thành công có phân phối nhị thức:

\[
X_{\text{nhị thức}}\sim\operatorname{Binomial}(n,p).
\]

Với lấy mẫu không hoàn lại, các lượt phụ thuộc nhau. Sau khi rút một phần tử thành công, số thành công còn lại giảm một và tổng số phần tử còn lại cũng giảm một.

Do đó, không nên dùng phân phối nhị thức một cách tự động cho bài toán lấy mẫu từ một quần thể hữu hạn.

## 8. Khi nào có thể xấp xỉ bằng phân phối nhị thức?

Khi quần thể rất lớn so với kích thước mẫu, việc lấy một phần tử làm thay đổi tỷ lệ thành công trong quần thể còn lại rất ít. Khi đó, phân phối siêu bội có thể được xấp xỉ bằng phân phối nhị thức với

\[
p=\frac KN.
\]

Cụ thể, nếu \(N\) lớn và tỷ lệ lấy mẫu \(n/N\) nhỏ, ta thường dùng

\[
\operatorname{Hypergeometric}(N,K,n)
\approx
\operatorname{Binomial}\left(n,\frac KN\right).
\]

Đây là một phép xấp xỉ, không phải đẳng thức chính xác. Mức độ phù hợp phụ thuộc vào quy mô quần thể, kích thước mẫu và độ chính xác cần thiết.

Có thể thấy khác biệt qua phương sai:

\[
\operatorname{Var}_{\text{siêu bội}}(X)
=
\operatorname{Var}_{\text{nhị thức}}(X)
\frac{N-n}{N-1}.
\]

Khi \(n/N\) nhỏ, hệ số hiệu chỉnh gần 1. Khi lấy một phần đáng kể quần thể, hệ số này nhỏ hơn rõ rệt và phân phối nhị thức có thể đánh giá quá cao độ biến động.

Nếu lấy toàn bộ quần thể, \(n=N\), số thành công được xác định chắc chắn bằng \(K\), nên phương sai bằng 0. Công thức siêu bội cho kết quả này; mô hình nhị thức nói chung không phản ánh được điều đó.

## 9. Mở rộng: nhiều nhóm trong quần thể

Có thể mở rộng mô hình khi quần thể được chia thành nhiều nhóm. Giả sử có \(r\) nhóm, nhóm thứ \(i\) có \(K_i\) phần tử và

\[
K_1+\cdots+K_r=N.
\]

Chọn ngẫu nhiên \(n\) phần tử không hoàn lại. Gọi \(X_i\) là số phần tử được chọn từ nhóm \(i\). Khi đó,

\[
X_1+\cdots+X_r=n.
\]

Xác suất nhận được đúng \(x_i\) phần tử từ mỗi nhóm là

\[
\boxed{
P(X_1=x_1,\ldots,X_r=x_r)
=
\frac{\prod_{i=1}^{r}\binom{K_i}{x_i}}
{\binom Nn}
}
\]

với \(0\le x_i\le K_i\) và tổng các \(x_i\) bằng \(n\). Đây là **phân phối siêu bội đa biến** (multivariate hypergeometric distribution).

Ví dụ, một kho có sản phẩm thuộc ba loại khác nhau. Chọn một lô kiểm tra không hoàn lại và cần biết số sản phẩm được chọn từ từng loại. Mô hình đa biến cho phép mô tả đồng thời các số lượng này.

## 10. Quy trình nhận diện và giải bài toán siêu bội

Khi gặp một bài toán đếm số phần tử thuộc nhóm quan tâm trong mẫu, hãy kiểm tra:

1. Quần thể có hữu hạn và có thể chia thành nhóm thành công/thất bại hay không?
2. Kích thước quần thể \(N\) là bao nhiêu?
3. Số phần tử thành công \(K\) là bao nhiêu?
4. Kích thước mẫu \(n\) là bao nhiêu?
5. Việc lấy mẫu có hoàn lại hay không?
6. Số thành công cần tính \(x\) có nằm trong miền giá trị cho phép không?
7. Dùng hàm khối xác suất cho câu hỏi “đúng \(x\)”, cộng các giá trị thích hợp cho câu hỏi “nhiều nhất/ít nhất”, hoặc dùng biến cố đối nếu ngắn gọn hơn.

Nếu đề bài yêu cầu số thành công trung bình hoặc độ biến động, dùng

\[
E[X]=n\frac KN
\]

và

\[
\operatorname{Var}(X)
=n\frac KN\left(1-\frac KN\right)\frac{N-n}{N-1}.
\]

Trước khi tính, cần xác định rõ đơn vị được lấy là phần tử, sản phẩm, người hay hồ sơ; không nhầm số phần tử thành công trong quần thể với số phần tử thành công trong mẫu.

## 11. Những nhầm lẫn thường gặp

- **Dùng nhị thức cho lấy mẫu không hoàn lại:** các lượt rút không độc lập và xác suất thành công thay đổi theo thành phần còn lại.
- **Quên chọn phần thất bại:** tử số phải đếm cả cách chọn thành công lẫn cách chọn thất bại.
- **Nhầm thứ tự rút với mẫu được chọn:** công thức tổ hợp đếm tập mẫu không xét thứ tự, phù hợp với số thành công trong mẫu.
- **Bỏ qua miền giá trị:** \(X\) không thể âm, lớn hơn \(K\), lớn hơn \(n\), hoặc buộc phải đạt ít nhất \(n-(N-K)\).
- **Quên hệ số hiệu chỉnh phương sai:** phương sai siêu bội có thêm \((N-n)/(N-1)\), thể hiện ảnh hưởng của quần thể hữu hạn.
- **Coi xấp xỉ là chính xác:** phân phối nhị thức chỉ là xấp xỉ hợp lý khi tỷ lệ lấy mẫu đủ nhỏ so với quần thể.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một hộp có 10 linh kiện, trong đó 4 linh kiện lỗi. Chọn ngẫu nhiên 3 linh kiện không hoàn lại. Tính xác suất có đúng 1 linh kiện lỗi.

**Bài 2.** Một bộ bài có 52 lá, trong đó có 13 lá cơ. Rút ngẫu nhiên 5 lá không hoàn lại. Tính xác suất có đúng 2 lá cơ.

**Bài 3.** Một lô có \(N=20\) sản phẩm, trong đó \(K=6\) sản phẩm lỗi. Lấy mẫu không hoàn lại \(n=5\) sản phẩm. Tính kỳ vọng và phương sai của số sản phẩm lỗi trong mẫu.

**Bài 4.** Giải thích vì sao phương sai của số thành công khi lấy mẫu không hoàn lại nhỏ hơn phương sai nhị thức có cùng \(n\) và \(p=K/N\), khi \(1<n<N\).

**Bài 5.** Một quần thể có 100 phần tử, trong đó 20 phần tử thành công. Chọn 5 phần tử không hoàn lại. Nêu lý do vì sao có thể cân nhắc xấp xỉ phân phối siêu bội bằng phân phối nhị thức với \(p=0{,}2\).

**Đáp án kiểm tra:**

- Bài 1:

\[
P(X=1)=
\frac{\binom41\binom62}{\binom{10}3}
=\frac{4\cdot15}{120}
=\frac12.
\]

- Bài 2:

\[
P(X=2)=
\frac{\binom{13}2\binom{39}3}{\binom{52}5}.
\]

- Bài 3:

\[
E[X]=5\cdot\frac6{20}=1{,}5,
\]

\[
\operatorname{Var}(X)
=5\cdot0{,}3\cdot0{,}7\cdot\frac{15}{19}
=\frac{63}{76}\approx0{,}829.
\]

- Bài 4: Các chỉ báo thành công ở hai lượt khác nhau có hiệp phương sai âm. Vì thế tổng của chúng có phương sai nhỏ hơn trường hợp các lượt độc lập; hệ số hiệu chỉnh \((N-n)/(N-1)\) nhỏ hơn 1 khi \(n>1\).
- Bài 5: Tỷ lệ lấy mẫu là \(5/100=5\%\), tương đối nhỏ. Thành phần quần thể thay đổi ít qua các lượt rút, nên mô hình nhị thức với \(p=20/100=0{,}2\) có thể là một xấp xỉ hữu ích nếu mức sai số cho phép phù hợp.

Phân phối siêu bội mô tả chính xác số phần tử thuộc một nhóm trong mẫu lấy từ quần thể hữu hạn mà không hoàn lại. Công thức tổ hợp xác định xác suất, còn kỳ vọng và phương sai cho biết số thành công trung bình và mức biến động; việc so sánh với phân phối nhị thức giúp chọn mô hình phù hợp cho từng cơ chế lấy mẫu.
