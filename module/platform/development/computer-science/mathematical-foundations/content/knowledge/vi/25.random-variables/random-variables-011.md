# Vectơ ngẫu nhiên và mối liên hệ giữa các thành phần

## 1. Khi nhiều đại lượng ngẫu nhiên xuất hiện cùng lúc

Trong một hệ thống máy tính, thời gian phản hồi, mức sử dụng CPU, lượng bộ nhớ và số yêu cầu đang chờ đều có thể biến động. Nếu chỉ nghiên cứu từng đại lượng riêng lẻ, ta chưa biết chúng thay đổi cùng nhau như thế nào. Chẳng hạn, tải CPU cao có thường đi kèm thời gian phản hồi dài hay không? Mức sử dụng bộ nhớ có liên hệ với số yêu cầu đang xử lý không?

Ta mô tả nhiều đại lượng ngẫu nhiên trên cùng một phép thử bằng **vectơ ngẫu nhiên**. Vectơ này cho phép nghiên cứu phân phối chung, phân phối riêng của từng thành phần, sự phụ thuộc, hiệp phương sai và tương quan giữa các đại lượng.

## 2. Định nghĩa vectơ ngẫu nhiên

Cho một không gian xác suất \((\Omega,\mathcal F,P)\). Một vectơ ngẫu nhiên \(d\) chiều là một ánh xạ

\[
\mathbf X=(X_1,X_2,\ldots,X_d):\Omega\rightarrow\mathbb R^d,
\]

trong đó mỗi \(X_i\) là một biến ngẫu nhiên thực. Với mỗi kết quả \(\omega\in\Omega\), vectơ nhận giá trị

\[
\mathbf X(\omega)=
(X_1(\omega),X_2(\omega),\ldots,X_d(\omega)).
\]

Các thành phần cùng được xác định từ một kết quả của phép thử, nên chúng có thể phụ thuộc nhau. Vectơ ngẫu nhiên gom các thành phần vào một đối tượng để mô tả đồng thời.

Ví dụ, trong một lần xử lý yêu cầu, có thể đặt

\[
\mathbf X=(X_1,X_2,X_3)
=(\text{thời gian phản hồi},\text{CPU},\text{bộ nhớ}).
\]

Mỗi thành phần có đơn vị và miền giá trị riêng. Khi tính toán, cần giữ rõ đơn vị: thời gian có thể tính bằng mili giây, CPU bằng phần trăm, bộ nhớ bằng megabyte.

## 3. Phân phối chung

### 3.1. Hàm phân phối tích lũy chung

Hàm phân phối tích lũy chung của vectơ \(\mathbf X=(X_1,\ldots,X_d)\) được định nghĩa bởi

\[
F_{\mathbf X}(x_1,\ldots,x_d)
=P(X_1\le x_1,\ldots,X_d\le x_d).
\]

Hàm này mô tả xác suất tất cả thành phần đồng thời không vượt quá các ngưỡng tương ứng. Với hai thành phần:

\[
F_{X,Y}(x,y)=P(X\le x,\ Y\le y).
\]

Khác với việc biết riêng \(F_X\) và \(F_Y\), hàm phân phối chung còn chứa thông tin về mối liên hệ giữa \(X\) và \(Y\).

### 3.2. Trường hợp rời rạc

Nếu các thành phần nhận giá trị rời rạc, ta dùng **hàm khối xác suất chung**:

\[
p_{\mathbf X}(x_1,\ldots,x_d)
=P(X_1=x_1,\ldots,X_d=x_d).
\]

Các xác suất này không âm và tổng trên mọi bộ giá trị có thể bằng 1:

\[
\sum_{x_1}\cdots\sum_{x_d}
p_{\mathbf X}(x_1,\ldots,x_d)=1.
\]

Với hai biến ngẫu nhiên rời rạc \(X,Y\), có thể biểu diễn phân phối chung bằng bảng:

| \(X\backslash Y\) | \(y_1\) | \(y_2\) | Tổng hàng |
|---|---:|---:|---:|
| \(x_1\) | \(p_{11}\) | \(p_{12}\) | \(P(X=x_1)\) |
| \(x_2\) | \(p_{21}\) | \(p_{22}\) | \(P(X=x_2)\) |
| Tổng cột | \(P(Y=y_1)\) | \(P(Y=y_2)\) | 1 |

Mỗi ô là xác suất hai biến cùng nhận một cặp giá trị; tổng hàng và tổng cột cho phân phối riêng.

### 3.3. Trường hợp liên tục

Nếu vectơ có mật độ xác suất chung \(f_{\mathbf X}\), thì với một miền \(D\subseteq\mathbb R^d\):

\[
P(\mathbf X\in D)=\int_D f_{\mathbf X}(\mathbf x)\,d\mathbf x.
\]

Mật độ không âm và tích phân trên toàn bộ \(\mathbb R^d\) bằng 1. Với hai biến liên tục:

\[
P(a<X\le b,\ c<Y\le d)
=\int_a^b\int_c^d f_{X,Y}(x,y)\,dy\,dx.
\]

Giá trị mật độ tại một điểm không phải là xác suất tại điểm đó. Với phân phối liên tục, xác suất một biến nhận đúng một giá trị thường bằng 0; xác suất được tính trên một khoảng hoặc miền.

## 4. Phân phối riêng và phân phối có điều kiện

### 4.1. Lấy phân phối riêng từ phân phối chung

Phân phối riêng của một thành phần được tìm bằng cách loại bỏ các thành phần còn lại khỏi mô tả chung.

Với hai biến rời rạc:

\[
P(X=x)=\sum_y P(X=x,Y=y),
\]

\[
P(Y=y)=\sum_x P(X=x,Y=y).
\]

Với hai biến liên tục có mật độ chung:

\[
f_X(x)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dy,
\]

\[
f_Y(y)=\int_{-\infty}^{\infty}f_{X,Y}(x,y)\,dx.
\]

Phép tính tổng hoặc tích phân để thu được phân phối riêng thường được gọi là lấy biên (*marginalization*).

### 4.2. Phân phối có điều kiện

Nếu \(P(Y=y)>0\), trong trường hợp rời rạc:

\[
P(X=x\mid Y=y)
=\frac{P(X=x,Y=y)}{P(Y=y)}.
\]

Với mật độ liên tục, tại các giá trị \(y\) mà \(f_Y(y)>0\), mật độ có điều kiện được viết:

\[
f_{X\mid Y}(x\mid y)
=\frac{f_{X,Y}(x,y)}{f_Y(y)}.
\]

Phân phối có điều kiện trả lời câu hỏi: nếu đã biết một thành phần nhận giá trị nào đó, phân phối của thành phần còn lại thay đổi ra sao?

## 5. Độc lập giữa các thành phần

### 5.1. Độc lập của hai biến ngẫu nhiên

Hai biến ngẫu nhiên \(X,Y\) độc lập nếu với mọi tập đo được \(A,B\):

\[
P(X\in A,\ Y\in B)=P(X\in A)P(Y\in B).
\]

Trong trường hợp rời rạc, điều kiện tương đương là

\[
\boxed{P(X=x,Y=y)=P(X=x)P(Y=y)}
\]

với mọi cặp giá trị \(x,y\).

Nếu có mật độ chung, hai biến độc lập khi và chỉ khi

\[
f_{X,Y}(x,y)=f_X(x)f_Y(y)
\]

gần khắp nơi trên miền xác định.

Độc lập nghĩa là biết giá trị của một biến không cung cấp thêm thông tin xác suất về biến kia. Chỉ biết hai phân phối riêng không đủ để kết luận độc lập; cần phân phối chung hoặc một lập luận tương đương.

### 5.2. Độc lập của nhiều thành phần

Các biến \(X_1,\ldots,X_d\) độc lập đồng thời nếu với mọi tập đo được \(A_1,\ldots,A_d\):

\[
P(X_1\in A_1,\ldots,X_d\in A_d)
=\prod_{i=1}^{d}P(X_i\in A_i).
\]

Trong trường hợp rời rạc, có thể kiểm tra bằng phép phân tích hàm khối xác suất chung thành tích:

\[
p_{\mathbf X}(x_1,\ldots,x_d)
=\prod_{i=1}^{d}p_{X_i}(x_i).
\]

Độc lập đồng thời mạnh hơn độc lập từng đôi. Với ba biến trở lên, việc từng cặp độc lập không bảo đảm cả nhóm độc lập đồng thời.

### 5.3. Ví dụ hai thành phần độc lập

Tung một đồng xu cân đối hai lần. Đặt \(X=1\) nếu lần đầu ra ngửa, \(X=0\) nếu ra sấp; \(Y\) được định nghĩa tương tự cho lần thứ hai. Bốn cặp giá trị có xác suất:

| \((X,Y)\) | Xác suất |
|---|---:|
| \((0,0)\) | \(1/4\) |
| \((0,1)\) | \(1/4\) |
| \((1,0)\) | \(1/4\) |
| \((1,1)\) | \(1/4\) |

Ta có \(P(X=1)=P(Y=1)=1/2\). Với mọi \(x,y\in\{0,1\}\), xác suất chung bằng tích hai xác suất riêng. Do đó \(X,Y\) độc lập.

## 6. Kỳ vọng của vectơ ngẫu nhiên

Nếu các kỳ vọng tồn tại, kỳ vọng của vectơ được định nghĩa theo từng thành phần:

\[
\boxed{
E[\mathbf X]
=\boldsymbol\mu
=(E[X_1],E[X_2],\ldots,E[X_d])^T.
}
\]

Kỳ vọng là một vectơ xác định, không nhất thiết là một giá trị mà vectơ ngẫu nhiên có thể nhận trong một lần thử.

Với một tổ hợp tuyến tính \(a_1X_1+\cdots+a_dX_d\), tính tuyến tính của kỳ vọng cho:

\[
E\left[\sum_{i=1}^{d}a_iX_i+b\right]
=\sum_{i=1}^{d}a_iE[X_i]+b.
\]

Không cần giả sử các thành phần độc lập để dùng tính chất tuyến tính này, miễn các kỳ vọng liên quan tồn tại.

## 7. Hiệp phương sai và tương quan

### 7.1. Hiệp phương sai

Với hai biến có kỳ vọng hữu hạn và phương sai hữu hạn, hiệp phương sai được định nghĩa:

\[
\boxed{
\operatorname{Cov}(X,Y)
=E[(X-E[X])(Y-E[Y])]
}.
\]

Một dạng tính toán tương đương là

\[
\operatorname{Cov}(X,Y)=E[XY]-E[X]E[Y].
\]

Diễn giải dấu:

- Hiệp phương sai dương: hai biến có xu hướng cùng tăng hoặc cùng giảm so với giá trị trung bình.
- Hiệp phương sai âm: khi một biến cao hơn trung bình, biến kia có xu hướng thấp hơn trung bình.
- Hiệp phương sai bằng 0: không có quan hệ tuyến tính được đo bằng hiệp phương sai.

Hiệp phương sai phụ thuộc đơn vị đo. Nếu đổi mili giây sang giây, giá trị hiệp phương sai thay đổi theo hệ số đổi đơn vị.

### 7.2. Hệ số tương quan

Để chuẩn hóa hiệp phương sai, ta dùng hệ số tương quan Pearson:

\[
\boxed{
\rho_{X,Y}
=\frac{\operatorname{Cov}(X,Y)}
{\sigma_X\sigma_Y}
}
\]

khi cả hai độ lệch chuẩn đều dương. Hệ số tương quan không có đơn vị và luôn thuộc đoạn \([-1,1]\).

- \(\rho=1\): có quan hệ tuyến tính tăng hoàn hảo.
- \(\rho=-1\): có quan hệ tuyến tính giảm hoàn hảo.
- \(\rho=0\): không có tương quan tuyến tính.

Tương quan bằng 0 không có nghĩa là hai biến độc lập. Tương quan chỉ đo mức độ liên hệ tuyến tính; các quan hệ phi tuyến vẫn có thể tồn tại.

### 7.3. Độc lập kéo theo hiệp phương sai bằng 0

Nếu \(X,Y\) độc lập và các kỳ vọng, tích kỳ vọng cần thiết đều hữu hạn, thì

\[
E[XY]=E[X]E[Y].
\]

Suy ra

\[
\boxed{\operatorname{Cov}(X,Y)=0.}
\]

Chiều ngược lại nói chung không đúng: hiệp phương sai bằng 0 không đủ để kết luận độc lập.

### 7.4. Ví dụ: không tương quan nhưng phụ thuộc

Cho \(X\) nhận đều ba giá trị \(-1,0,1\), và đặt \(Y=X^2\). Khi đó:

\[
E[X]=\frac{-1+0+1}{3}=0,
\qquad E[Y]=\frac{1+0+1}{3}=\frac23.
\]

Vì \(XY=X^3\), ta có

\[
E[XY]=\frac{-1+0+1}{3}=0.
\]

Do đó

\[
\operatorname{Cov}(X,Y)
=E[XY]-E[X]E[Y]=0.
\]

Tuy nhiên \(Y\) được xác định hoàn toàn bởi \(X\): nếu \(X=0\) thì \(Y=0\), còn nếu \(X=-1\) hoặc \(X=1\) thì \(Y=1\). Hai biến phụ thuộc rõ ràng dù hiệp phương sai bằng 0. Ví dụ này cho thấy không nên thay thế kiểm tra độc lập bằng kiểm tra tương quan.

## 8. Ma trận hiệp phương sai

Với vectơ ngẫu nhiên \(\mathbf X=(X_1,\ldots,X_d)^T\), ma trận hiệp phương sai là

\[
\boxed{
\Sigma=\operatorname{Cov}(\mathbf X)
=E[(\mathbf X-\boldsymbol\mu)
(\mathbf X-\boldsymbol\mu)^T]
}.
\]

Phần tử ở hàng \(i\), cột \(j\) là

\[
\Sigma_{ij}=\operatorname{Cov}(X_i,X_j).
\]

Với ba thành phần, ma trận có dạng

\[
\Sigma=
\begin{bmatrix}
\operatorname{Var}(X_1)&\operatorname{Cov}(X_1,X_2)&\operatorname{Cov}(X_1,X_3)\\
\operatorname{Cov}(X_2,X_1)&\operatorname{Var}(X_2)&\operatorname{Cov}(X_2,X_3)\\
\operatorname{Cov}(X_3,X_1)&\operatorname{Cov}(X_3,X_2)&\operatorname{Var}(X_3)
\end{bmatrix}.
\]

Các tính chất quan trọng:

1. \(\Sigma\) đối xứng vì \(\operatorname{Cov}(X_i,X_j)=\operatorname{Cov}(X_j,X_i)\).
2. Các phần tử trên đường chéo là phương sai, luôn không âm.
3. \(\Sigma\) nửa xác định dương: với mọi vectơ hằng \(a\in\mathbb R^d\), \(a^T\Sigma a\ge0\). Thật vậy, biểu thức này chính là phương sai của tổ hợp tuyến tính \(a^T\mathbf X\).
4. Nếu các thành phần độc lập từng đôi và có phương sai hữu hạn, mọi phần tử ngoài đường chéo đều bằng 0.

Ma trận hiệp phương sai bằng ma trận đường chéo không tự động chứng minh các thành phần độc lập. Nó chỉ cho biết từng cặp không tương quan. Với vectơ có phân phối chuẩn đa biến, các thành phần không tương quan thì độc lập; kết luận đặc biệt này cần giả thiết phân phối chuẩn.

### 8.1. Phép biến đổi tuyến tính

Cho ma trận hằng \(A\) và vectơ hằng \(b\), đặt

\[
\mathbf Z=A\mathbf X+b.
\]

Khi đó

\[
E[\mathbf Z]=A\boldsymbol\mu+b,
\qquad
\boxed{\operatorname{Cov}(\mathbf Z)=A\Sigma A^T.}
\]

Phép biến đổi tuyến tính thường dùng khi gộp hoặc đổi hệ tọa độ các đặc trưng. Ví dụ, tổng tải của hai dịch vụ là \(Z=X_1+X_2\), khi đó

\[
\operatorname{Var}(Z)
=\operatorname{Var}(X_1)+\operatorname{Var}(X_2)
+2\operatorname{Cov}(X_1,X_2).
\]

Chỉ khi hai thành phần không tương quan thì số hạng hiệp phương sai mới bằng 0; nếu độc lập và phương sai hữu hạn thì điều này chắc chắn đúng.

## 9. Ví dụ tổng hợp: hai thuộc tính của một lần tung xúc xắc

Tung một con xúc xắc cân đối. Đặt:

- \(X=1\) nếu kết quả chẵn, \(X=0\) nếu kết quả lẻ.
- \(Y=1\) nếu kết quả lớn hơn 3, \(Y=0\) nếu kết quả không lớn hơn 3.

Bảng kết quả của sáu mặt:

| Kết quả | \(X\) | \(Y\) | Xác suất |
|---:|---:|---:|---:|
| 1 | 0 | 0 | \(1/6\) |
| 2 | 1 | 0 | \(1/6\) |
| 3 | 0 | 0 | \(1/6\) |
| 4 | 1 | 1 | \(1/6\) |
| 5 | 0 | 1 | \(1/6\) |
| 6 | 1 | 1 | \(1/6\) |

Gộp các kết quả cùng cặp \((X,Y)\), ta được phân phối chung:

| \(X\backslash Y\) | \(Y=0\) | \(Y=1\) | Tổng |
|---|---:|---:|---:|
| \(X=0\) | \(2/6\) | \(1/6\) | \(1/2\) |
| \(X=1\) | \(1/6\) | \(2/6\) | \(1/2\) |
| Tổng | \(1/2\) | \(1/2\) | 1 |

Ta có \(P(X=1)=P(Y=1)=1/2\). Nếu độc lập thì

\[
P(X=1,Y=1)=\frac12\cdot\frac12=\frac14.
\]

Nhưng từ bảng, xác suất chung là \(2/6=1/3\). Do đó \(X,Y\) phụ thuộc.

Vì \(X,Y\) là biến chỉ báo, \(E[X]=E[Y]=1/2\) và \(XY=1\) chỉ ở hai kết quả 4 và 6. Suy ra

\[
E[XY]=\frac26=\frac13,
\qquad
\operatorname{Cov}(X,Y)=\frac13-\frac14=\frac1{12}.
\]

Mỗi biến có phương sai \(1/4\), nên hệ số tương quan là

\[
\rho_{X,Y}
=\frac{1/12}{\sqrt{(1/4)(1/4)}}
=\frac13.
\]

Kết quả cho thấy hai thuộc tính cùng được tính từ một lần tung có liên hệ dương: số chẵn thường đi kèm kết quả lớn hơn 3 trong mô hình này.

## 10. Ứng dụng trong khoa học máy tính

### 10.1. Phân tích tải hệ thống

Có thể xây dựng vectơ

\[
\mathbf X=(\text{CPU},\text{RAM},\text{độ trễ},\text{số yêu cầu chờ}).
\]

Phân phối riêng cho biết từng chỉ số thường nhận giá trị nào. Phân phối chung mô tả những tổ hợp trạng thái có thể xuất hiện. Hiệp phương sai và tương quan giúp phát hiện các chỉ số thường biến động cùng nhau, từ đó đặt giả thuyết về nút thắt hiệu năng.

Tương quan không chứng minh quan hệ nhân quả. Ví dụ, CPU và độ trễ cùng tăng có thể do một tải nền thứ ba gây ra; cần thiết kế thử nghiệm hoặc phân tích bổ sung để xác định nguyên nhân.

### 10.2. Dữ liệu nhiều đặc trưng

Một bản ghi dữ liệu có thể chứa nhiều đặc trưng ngẫu nhiên như tuổi phiên, số lần truy cập, thời lượng và kích thước dữ liệu. Vectơ ngẫu nhiên mô tả toàn bộ bản ghi; ma trận hiệp phương sai tóm tắt quan hệ tuyến tính giữa các cặp đặc trưng.

Trong xử lý dữ liệu, ma trận này được dùng để chuẩn hóa, phát hiện đặc trưng trùng lặp thông tin, phân tích thành phần chính và xây dựng mô hình thống kê. Việc các đặc trưng không tương quan không có nghĩa chúng hoàn toàn không liên hệ.

### 10.3. Mô phỏng và đánh giá rủi ro

Khi mô phỏng một hệ thống gồm nhiều nguồn ngẫu nhiên, giả định độc lập ảnh hưởng trực tiếp đến kết quả. Nếu thời gian xử lý và thời gian chờ có phụ thuộc, mô phỏng hai đại lượng độc lập có thể đánh giá sai xác suất quá tải hoặc thời gian hoàn thành.

Vì vậy cần xác định rõ mô hình chung hoặc kiểm tra giả định độc lập trước khi sinh mẫu riêng cho từng thành phần.

## 11. Quy trình phân tích một vectơ ngẫu nhiên

Khi gặp bài toán có nhiều đại lượng ngẫu nhiên, có thể làm theo trình tự:

1. Xác định các thành phần \(X_1,\ldots,X_d\), ý nghĩa và đơn vị của từng biến.
2. Mô tả phân phối chung, bằng bảng xác suất, hàm khối xác suất, mật độ hoặc hàm phân phối tích lũy.
3. Lấy phân phối riêng bằng phép cộng hoặc tích phân theo các thành phần còn lại.
4. Nếu cần biết ảnh hưởng của một thành phần, tính phân phối có điều kiện.
5. Kiểm tra độc lập bằng cách so sánh phân phối chung với tích các phân phối riêng.
6. Tính kỳ vọng, phương sai, hiệp phương sai và hệ số tương quan khi các moment cần thiết tồn tại.
7. Dùng ma trận hiệp phương sai để xem xét quan hệ của toàn bộ vectơ; không suy ra độc lập chỉ từ các phần tử ngoài đường chéo bằng 0.
8. Kiểm tra giả định mô hình bằng dữ liệu hoặc thiết kế thử nghiệm, đặc biệt khi áp dụng vào hệ thống thực tế.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một vectơ ngẫu nhiên có hai thành phần \(X,Y\) với bảng phân phối:

| \(X\backslash Y\) | 0 | 1 |
|---|---:|---:|
| 0 | \(1/4\) | \(1/4\) |
| 1 | \(1/4\) | \(1/4\) |

Hai thành phần có độc lập không?

Tổng hàng và cột đều bằng \(1/2\). Mỗi ô bằng \(1/4=(1/2)(1/2)\), nên \(X,Y\) độc lập.

**Bài 2.** Với bảng ở Bài 1, tính \(E[X]\), \(E[Y]\), \(E[XY]\) và \(\operatorname{Cov}(X,Y)\).

Ta có \(E[X]=E[Y]=1/2\). Chỉ ô \((1,1)\) đóng góp vào \(XY\), nên \(E[XY]=1/4\). Do đó

\[
\operatorname{Cov}(X,Y)=\frac14-\frac12\cdot\frac12=0.
\]

**Bài 3.** Cho \(Y=X^2\), trong đó \(X\) nhận đều các giá trị \(-1,0,1\). Vì sao \(X,Y\) không độc lập dù hiệp phương sai bằng 0?

Vì \(Y\) được xác định hoàn toàn bởi \(X\), nên biết \(X\) sẽ xác định \(Y\). Ta đã tính được \(\operatorname{Cov}(X,Y)=0\), nhưng điều đó chỉ cho biết không có tương quan tuyến tính; nó không bảo đảm độc lập.

**Bài 4.** Nếu \(\mathbf Z=A\mathbf X+b\), công thức ma trận hiệp phương sai của \(\mathbf Z\) là gì?

Với \(A,b\) là hằng số và ma trận hiệp phương sai của \(\mathbf X\) là \(\Sigma\), ta có

\[
\operatorname{Cov}(\mathbf Z)=A\Sigma A^T.
\]

Các bài tập kiểm tra khả năng đọc phân phối chung, tính moment, phân biệt không tương quan với độc lập và áp dụng phép biến đổi tuyến tính.
