# Trị riêng, vectơ riêng và phương trình đặc trưng

Một phép biến đổi tuyến tính thường đổi cả độ dài lẫn hướng của vectơ. Tuy nhiên, có những hướng đặc biệt mà phép biến đổi chỉ nhân vectơ với một số. Tìm những hướng đó giúp tách một phép biến đổi phức tạp thành những hành vi đơn giản hơn.

**Vectơ riêng** mô tả một hướng như vậy, còn **trị riêng** cho biết hệ số nhân trên hướng đó. **Phương trình đặc trưng** đưa việc tìm trị riêng về điều kiện một ma trận phụ thuộc tham số trở nên suy biến.

Trong chương **Trị riêng và phân rã**, bài học này xây dựng định nghĩa, suy ra phương trình đặc trưng và giải các ví dụ có trị riêng phân biệt, trị lặp và trị phức. Trọng tâm là phân biệt trị riêng với vectơ riêng, một nghiệm đa thức với cả không gian nghiệm, và một phép kiểm tra đại số với độ chính xác số của chương trình.

## 1. Định nghĩa và điều kiện vectơ khác 0

Cho ma trận vuông thực:

\[
A\in\mathbb R^{n\times n}.
\]

Một số \(\lambda\) là **trị riêng** của \(A\) nếu tồn tại vectơ \(\mathbf v\ne\mathbf0\) sao cho:

\[
\boxed{A\mathbf v=\lambda\mathbf v.}
\]

Vectơ \(\mathbf v\) đó gọi là **vectơ riêng ứng với trị riêng \(\lambda\)**.

Trong phần đầu, \(\lambda,\mathbf v\) được xét trên số thực. Phần sau sẽ giải thích vì sao có lúc cần mở rộng sang số phức.

Ba đối tượng có vai trò khác nhau:

| Đối tượng | Vai trò |
|---|---|
| \(A\) | Phép biến đổi đã cho |
| \(\lambda\) | Hệ số co giãn theo một hướng riêng |
| \(\mathbf v\ne0\) | Một vectơ nằm trên hướng đó |

### 1.1. Vì sao cấm vectơ không?

Với mọi số \(\lambda\):

\[
A\mathbf0=\lambda\mathbf0=\mathbf0.
\]

Nếu cho phép \(\mathbf v=0\), mọi số đều thỏa phương trình mà không cho thông tin về \(A\). Điều kiện khác 0 loại bỏ nghiệm tầm thường này.

Trị riêng bằng 0 vẫn được phép. Khi đó một vectơ khác 0 bị đưa về 0:

\[
A\mathbf v=0.
\]

Cần phân biệt “vectơ riêng không được bằng 0” với “trị riêng có thể bằng 0”.

### 1.2. Vì sao ma trận phải vuông trong định nghĩa thông thường?

Hai vế \(A\mathbf v\) và \(\lambda\mathbf v\) phải thuộc cùng một không gian tọa độ để so bằng nhau. Định nghĩa mô tả một ánh xạ từ không gian về chính nó.

Một ma trận chữ nhật vẫn có những phân tích quan trọng khác, chẳng hạn qua giá trị kỳ dị, nhưng không có bài toán trị riêng thông thường theo cùng công thức kích thước này.

## 2. Ý nghĩa hình học của một trị riêng thực

Với \(\mathbf v\ne0\), đẳng thức \(A\mathbf v=\lambda\mathbf v\) nghĩa là đường thẳng sinh bởi \(\mathbf v\) được giữ trong chính nó.

| Trị riêng | Tác động trên vectơ riêng |
|---|---|
| \(\lambda>1\) | Cùng hướng, độ dài tăng |
| \(0<\lambda<1\) | Cùng hướng, độ dài giảm |
| \(\lambda=1\) | Giữ nguyên vectơ |
| \(\lambda=0\) | Đưa vectơ về 0 |
| \(\lambda<0\) | Đảo chiều, độ dài nhân \(|\lambda|\) |
| \(\lambda=-1\) | Đảo chiều, giữ độ dài |

Ở \(\lambda=0\), đầu ra không có hướng xác định. Cách nói chính xác vẫn là đường sinh không bị đưa ra ngoài nó, với đầu ra tại gốc.

### Ví dụ đường chéo

Cho:

\[
D=\begin{pmatrix}2&0\\0&-1\end{pmatrix}.
\]

Ta có:

\[
D\begin{pmatrix}1\\0\end{pmatrix}
=2\begin{pmatrix}1\\0\end{pmatrix},
\]

\[
D\begin{pmatrix}0\\1\end{pmatrix}
=-1\begin{pmatrix}0\\1\end{pmatrix}.
\]

Hai trục tọa độ là các hướng riêng. Một vectơ như \((1,1)^T\) không phải vectơ riêng, vì ảnh \((2,-1)^T\) không là một bội của nó.

Không phải mọi vectơ đều là vectơ riêng, dù vectơ nào cũng có một ảnh qua \(A\).

## 3. Một vectơ riêng tạo cả họ vectơ riêng

Nếu \(A\mathbf v=\lambda\mathbf v\), thì với mọi \(c\ne0\):

\[
A(c\mathbf v)=cA\mathbf v=\lambda(c\mathbf v).
\]

Mọi bội khác 0 của \(\mathbf v\) cũng là vectơ riêng ứng với cùng \(\lambda\).

Do đó, vectơ riêng không có một độ dài bắt buộc. Có thể chọn một đại diện đơn giản hoặc chuẩn hóa về độ dài 1 để tiện so sánh.

Hai kết quả chương trình trả về \(\mathbf v\) và \(-\mathbf v\) có thể mô tả cùng một hướng riêng. Không coi khác dấu hoặc khác hệ số nhân là khác nghiệm theo ý nghĩa hướng nếu cả hai vẫn thỏa phương trình.

### Không cộng tùy ý vectơ của hai trị riêng khác nhau

Nếu:

\[
A\mathbf u=\lambda\mathbf u,
\qquad A\mathbf v=\mu\mathbf v,
\]

thì:

\[
A(\mathbf u+\mathbf v)=\lambda\mathbf u+\mu\mathbf v.
\]

Khi \(\lambda\ne\mu\), tổng không nói chung là một bội của \(\mathbf u+\mathbf v\). Các vectơ cùng trị riêng có cấu trúc cộng tốt hơn, dẫn đến khái niệm không gian riêng.

## 4. Không gian riêng là kernel của một ma trận

Chuyển phương trình định nghĩa:

\[
A\mathbf v=\lambda\mathbf v
\iff(A-\lambda I)\mathbf v=\mathbf0.
\]

Với một số \(\lambda\) cố định, đặt:

\[
\boxed{E_\lambda=\ker(A-\lambda I).}
\]

Đây là một không gian con vì là tập nghiệm của hệ tuyến tính thuần nhất.

Nếu \(\lambda\) là trị riêng, \(E_\lambda\) chứa vectơ khác 0. Các vectơ riêng ứng với \(\lambda\) chính là:

\[
E_\lambda\setminus\{\mathbf0\}.
\]

Không gian riêng **có** chứa 0; danh sách các vectơ được gọi là vectơ riêng **không** chứa 0. Hai phát biểu này không mâu thuẫn.

Nếu \(\mathbf u,\mathbf v\in E_\lambda\), mọi tổ hợp \(a\mathbf u+b\mathbf v\) vẫn trong \(E_\lambda\). Nó là vectơ riêng nếu tổ hợp không bằng 0.

### Tính duy nhất của trị riêng gắn với một vectơ khác 0

Nếu cùng \(\mathbf v\ne0\) thỏa:

\[
A\mathbf v=\lambda\mathbf v=\mu\mathbf v,
\]

thì:

\[
(\lambda-\mu)\mathbf v=0\implies\lambda=\mu.
\]

Một vectơ khác 0 không thể đồng thời ứng với hai trị riêng khác nhau. Nhưng một trị riêng có thể có cả một không gian nhiều chiều gồm các vectơ riêng.

## 5. Suy ra phương trình đặc trưng

Muốn \((A-\lambda I)\mathbf v=0\) có nghiệm khác 0, ma trận vuông \(A-\lambda I\) phải suy biến. Theo tiêu chuẩn định thức:

\[
\boxed{\lambda\text{ là trị riêng}\iff\det(A-\lambda I)=0.}
\]

Trong bài, chọn đa thức đặc trưng theo quy ước:

\[
\boxed{p_A(\lambda)=\det(\lambda I-A).}
\]

Khi đó \(p_A\) có bậc \(n\) và hệ số đầu bằng 1. **Phương trình đặc trưng** là:

\[
\boxed{p_A(\lambda)=0.}
\]

Hai cách viết \(\det(A-\lambda I)=0\) và \(\det(\lambda I-A)=0\) có cùng nghiệm vì:

\[
\det(A-\lambda I)=(-1)^n\det(\lambda I-A).
\]

Không cần tranh luận một quy ước đúng còn quy ước kia sai. Cần giữ nhất quán dấu khi tính đa thức và đọc hệ số.

### 5.1. Tìm trị riêng chưa tìm xong vectơ riêng

Sau khi có một nghiệm \(\lambda\), vẫn cần giải:

\[
(A-\lambda I)\mathbf v=0
\]

để tìm một cơ sở của \(E_\lambda\). Phương trình đặc trưng cho những hệ số co giãn có thể có, không trực tiếp cho mọi hướng riêng.

### 5.2. Không khử A tùy ý rồi đọc trị riêng

Các phép biến đổi hàng giữ tập nghiệm của hệ khi áp đúng cả hệ, nhưng không nói chung giữ trị riêng của ma trận.

Ví dụ, nhân một hàng của \(I_2\) với 2 tạo \(\operatorname{diag}(2,1)\), làm bộ trị riêng đổi từ \((1,1)\) sang \((2,1)\).

Khi dùng phép khử để tính định thức phụ thuộc \(\lambda\), phải theo dõi đúng tác động và các trường hợp chia cho biểu thức có thể bằng 0. Khi tìm vectơ riêng cho \(\lambda\) đã xác định, có thể khử hệ thuần nhất \(A-\lambda I\) như một bài giải hệ thông thường.

## 6. Ví dụ đầy đủ với hai trị riêng phân biệt

Cho:

\[
A=\begin{pmatrix}2&1\\1&2\end{pmatrix}.
\]

### Bước 1: Tính đa thức đặc trưng

\[
\begin{aligned}
p_A(\lambda)
&=\det\begin{pmatrix}\lambda-2&-1\\-1&\lambda-2\end{pmatrix}\\
&=(\lambda-2)^2-1\\
&=\lambda^2-4\lambda+3\\
&=(\lambda-1)(\lambda-3).
\end{aligned}
\]

Các trị riêng là:

\[
\lambda_1=1,\qquad\lambda_2=3.
\]

### Bước 2: Tìm không gian riêng của \(\lambda=3\)

\[
A-3I=\begin{pmatrix}-1&1\\1&-1\end{pmatrix}.
\]

Hệ cho \(-v_1+v_2=0\), nên:

\[
E_3=\{t(1,1)^T:t\in\mathbb R\}.
\]

Các vectơ riêng là các phần tử của đường đó với \(t\ne0\).

### Bước 3: Tìm không gian riêng của \(\lambda=1\)

\[
A-I=\begin{pmatrix}1&1\\1&1\end{pmatrix}.
\]

Hệ cho \(v_1+v_2=0\), nên:

\[
E_1=\{t(1,-1)^T:t\in\mathbb R\}.
\]

### Bước 4: Kiểm tra trực tiếp

\[
A\begin{pmatrix}1\\1\end{pmatrix}
=\begin{pmatrix}3\\3\end{pmatrix},
\]

\[
A\begin{pmatrix}1\\-1\end{pmatrix}
=\begin{pmatrix}1\\-1\end{pmatrix}.
\]

Hình học của phép biến đổi: giữ nguyên mọi vectơ trên đường \(y=-x\), nhân 3 mọi vectơ trên đường \(y=x\).

Đường chéo chính của A là \((2,2)\), không phải các trị riêng. Đọc trị riêng từ đường chéo chỉ đúng trực tiếp với những cấu trúc phù hợp như ma trận tam giác.

## 7. Vectơ riêng và việc phân tích một đầu vào

Trong ví dụ trên, hai vectơ:

\[
\mathbf u=(1,1)^T,
\qquad\mathbf v=(1,-1)^T
\]

độc lập và sinh toàn mặt phẳng. Đầu vào:

\[
\mathbf x=(4,2)^T
\]

có biểu diễn:

\[
\mathbf x=3\mathbf u+\mathbf v.
\]

Tính tuyến tính cho:

\[
A\mathbf x=3A\mathbf u+A\mathbf v
=9\mathbf u+\mathbf v=(10,8)^T.
\]

Đầu vào tổng quát có thể đổi hướng vì các thành phần theo những hướng riêng bị nhân với các hệ số khác nhau.

### 7.1. Áp dụng lặp lại

Nếu \(A\mathbf v=\lambda\mathbf v\), thì với số nguyên \(k\ge1\):

\[
\boxed{A^k\mathbf v=\lambda^k\mathbf v.}
\]

Chứng minh bằng cách áp dụng A thêm một lần và dùng tính tuyến tính. Trên một hướng riêng, bài toán lũy thừa ma trận trở thành lũy thừa một số.

Với đầu vào \(\mathbf x=3\mathbf u+\mathbf v\):

\[
A^k\mathbf x=3\cdot3^k\mathbf u+\mathbf v.
\]

Thành phần theo \(\mathbf u\) tăng nhanh, còn thành phần theo \(\mathbf v\) giữ nguyên. Nếu đầu vào ban đầu chỉ nằm trên \(E_1\), thành phần tăng nhanh không xuất hiện.

Do đó, hành vi của một lần chạy còn phụ thuộc đầu vào có thành phần theo những hướng riêng nào, không chỉ trị riêng có độ lớn lớn nhất.

### 7.2. Những giới hạn của trực giác co giãn

Trị riêng mô tả chính xác hệ số độ dài trên vectơ riêng tương ứng. Nó không tự liệt kê mọi mức giãn theo mọi hướng của một ma trận bất kỳ.

Ma trận:

\[
J=\begin{pmatrix}1&10\\0&1\end{pmatrix}
\]

chỉ có trị riêng 1, nhưng đưa \((0,1)^T\) thành \((10,1)^T\), làm độ dài tăng nhiều. Những hướng riêng không đủ thành cơ sở có thể khiến phép biến đổi có hành vi mà chỉ danh sách trị riêng chưa mô tả hết.

## 8. Trị riêng lặp và số vectơ riêng độc lập

Một nghiệm của đa thức đặc trưng có thể xuất hiện nhiều lần. Số lần lặp của \(\lambda\) trong đa thức gọi là **bội đại số**.

Số chiều của không gian riêng \(E_\lambda\) gọi là **bội hình học**. Với một trị riêng:

\[
\boxed{1\le\dim E_\lambda\le\text{bội đại số của }\lambda.}
\]

Hai loại bội nói về hai đối tượng khác nhau: nghiệm đa thức và không gian nghiệm của hệ tuyến tính.

### 8.1. Trị lặp nhưng đủ hướng riêng

Với \(A=I_2\):

\[
p_A(\lambda)=(\lambda-1)^2.
\]

Trị riêng 1 có bội đại số 2. Vì \(I_2\mathbf v=\mathbf v\) với mọi vectơ:

\[
E_1=\mathbb R^2.
\]

Bội hình học cũng bằng 2. Có thể chọn hai vectơ riêng độc lập, chẳng hạn hai vectơ cơ sở chuẩn.

### 8.2. Trị lặp nhưng thiếu hướng riêng

Xét:

\[
B=\begin{pmatrix}2&1\\0&2\end{pmatrix}.
\]

Đa thức:

\[
p_B(\lambda)=(\lambda-2)^2.
\]

Nhưng:

\[
B-2I=\begin{pmatrix}0&1\\0&0\end{pmatrix},
\]

nên hệ riêng buộc \(v_2=0\), còn \(v_1\) tự do:

\[
E_2=\operatorname{span}\{(1,0)^T\}.
\]

Bội hình học chỉ bằng 1. Không thể lấy hai vectơ riêng độc lập dù đa thức bậc hai có hai nghiệm khi tính cả bội.

Lặp lại cùng một hướng bằng cách đổi độ dài không tạo một hướng độc lập mới.

## 9. Trị riêng phân biệt và cơ sở riêng

Các vectơ riêng ứng với những trị riêng đôi một khác nhau độc lập tuyến tính.

### Ý tưởng chứng minh

Giả sử có một quan hệ phụ thuộc với số vectơ ít nhất:

\[
a_1\mathbf v_1+\cdots+a_k\mathbf v_k=0,
\]

trong đó các hệ số đều khác 0 và các trị riêng \(\lambda_i\) khác nhau. Không thể có quan hệ với chỉ một vectơ riêng khác 0.

Áp dụng \(A-\lambda_kI\) lên quan hệ:

\[
\sum_{i=1}^{k-1}a_i(\lambda_i-\lambda_k)\mathbf v_i=0.
\]

Các hệ số vẫn khác 0, tạo một quan hệ phụ thuộc với ít vectơ hơn, mâu thuẫn tính tối thiểu. Vì vậy quan hệ ban đầu không tồn tại.

Hệ quả: ma trận cấp \(n\) có \(n\) trị riêng phân biệt trên trường đang xét thì có một cơ sở gồm \(n\) vectơ riêng.

### 9.1. Liên hệ với chéo hóa

Nếu chọn được \(n\) vectơ riêng độc lập, ghép chúng thành các cột của \(P\), và đặt các trị riêng tương ứng trên đường chéo \(D\), ta có:

\[
AP=PD.
\]

Vì \(P\) khả nghịch:

\[
\boxed{A=PDP^{-1}.}
\]

Đây là chéo hóa: đổi sang cơ sở riêng, nhân riêng từng tọa độ với trị riêng, rồi trở về cơ sở ban đầu.

Có \(n\) trị riêng phân biệt là điều kiện đủ, không phải điều kiện cần. Ma trận đơn vị có trị lặp nhưng vẫn chéo hóa được. Ma trận B ở phần trước không có đủ hướng riêng nên không chéo hóa được.

## 10. Số thực và số phức: không phải ma trận thực nào cũng có hướng riêng thực

Xét ma trận quay \(90^\circ\):

\[
R=\begin{pmatrix}0&-1\\1&0\end{pmatrix}.
\]

Ta có:

\[
p_R(\lambda)=\det\begin{pmatrix}\lambda&1\\-1&\lambda\end{pmatrix}
=\lambda^2+1.
\]

Phương trình không có nghiệm thực. Một vectơ khác 0 sau khi quay \(90^\circ\) không còn trên cùng đường qua gốc, nên không có vectơ riêng thực.

Nếu mở rộng sang \(\mathbb C\), phương trình có nghiệm:

\[
\lambda=i,\qquad\lambda=-i.
\]

Khi đó xét vectơ riêng trong \(\mathbb C^2\). Một phép nhân bởi trị phức không còn được diễn giải đơn thuần như co giãn có dấu trên một đường thực.

### 10.1. Đếm nghiệm phải nói rõ trường và bội

Đa thức đặc trưng bậc \(n\) có đúng \(n\) nghiệm phức khi tính cả bội đại số. Nó có thể có ít hơn \(n\) giá trị phân biệt, và có thể không có trị riêng thực khi \(n\) chẵn.

Vì đa thức của ma trận thực có hệ số thực, các nghiệm không thực xuất hiện theo cặp liên hợp. Đa thức bậc lẻ hệ số thực luôn có ít nhất một nghiệm thực.

Không nói “mọi ma trận cấp n có n vectơ riêng độc lập”. Số nghiệm phức tính theo bội không bảo đảm số hướng riêng độc lập, như ví dụ trị lặp đã cho thấy.

## 11. Ma trận tam giác, vết và định thức

### 11.1. Trị riêng của ma trận tam giác

Nếu \(A\) tam giác trên hoặc dưới, \(\lambda I-A\) vẫn tam giác. Vì vậy:

\[
p_A(\lambda)=\prod_{j=1}^{n}(\lambda-a_{jj}).
\]

Các trị riêng chính là các phần tử đường chéo, tính cả số lần xuất hiện.

Điều này không có nghĩa các vectơ cơ sở chuẩn đều là vectơ riêng của mọi ma trận tam giác. Cần giải hệ riêng; những phần tử ngoài đường chéo vẫn ảnh hưởng hướng riêng.

### 11.2. Tổng trị riêng bằng vết

Vết ma trận là:

\[
\operatorname{tr}(A)=\sum_{j=1}^{n}a_{jj}.
\]

Với các trị riêng phức \(\lambda_1,\ldots,\lambda_n\), tính theo bội:

\[
\boxed{\sum_{j=1}^{n}\lambda_j=\operatorname{tr}(A).}
\]

### 11.3. Tích trị riêng bằng định thức

\[
\boxed{\prod_{j=1}^{n}\lambda_j=\det A.}
\]

Hai đẳng thức được đọc từ các hệ số của đa thức đặc trưng và là phép đối chiếu hữu ích.

Trong ví dụ \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\), các trị riêng 1 và 3 có tổng 4, bằng vết; tích 3, bằng định thức.

Đặc biệt:

\[
\boxed{0\text{ là trị riêng}\iff\det A=0\iff A\text{ suy biến}.}
\]

Một ma trận khả nghịch không có trị riêng 0. Các trị riêng của nghịch đảo là \(1/\lambda\), với cùng vectơ riêng tương ứng.

## 12. Ma trận đối xứng có cấu trúc riêng tốt hơn

Nếu \(A\) thực đối xứng, lý thuyết phổ bảo đảm các trị riêng đều thực và có thể chọn một cơ sở trực chuẩn gồm vectơ riêng.

Một phần quan trọng có thể chứng minh trực tiếp: hai vectơ riêng ứng với hai trị riêng khác nhau của ma trận đối xứng trực giao.

Giả sử:

\[
A\mathbf u=\lambda\mathbf u,
\qquad A\mathbf v=\mu\mathbf v.
\]

Vì \(A^T=A\):

\[
\mathbf u^TA\mathbf v=(A\mathbf u)^T\mathbf v.
\]

Hai vế lần lượt là:

\[
\mu\mathbf u^T\mathbf v,
\qquad\lambda\mathbf u^T\mathbf v.
\]

Do đó:

\[
(\mu-\lambda)\mathbf u^T\mathbf v=0.
\]

Nếu \(\lambda\ne\mu\), suy ra \(\mathbf u\cdot\mathbf v=0\).

Trong ví dụ đối xứng đã xét, \((1,1)\) và \((1,-1)\) vuông góc. Chia mỗi vectơ cho \(\sqrt2\) cho hai hướng đơn vị.

Không chuyển tính trực giao của các không gian riêng khác trị riêng sang mọi ma trận bất kỳ. Một ma trận không đối xứng có thể có những vectơ riêng không vuông góc.

## 13. Đổi cơ sở giữ trị riêng nhưng đổi tọa độ vectơ riêng

Giả sử \(S\) khả nghịch và:

\[
B=S^{-1}AS.
\]

Nếu \(A\mathbf v=\lambda\mathbf v\), đặt \(\mathbf w=S^{-1}\mathbf v\ne0\). Khi đó:

\[
B\mathbf w=S^{-1}AS(S^{-1}\mathbf v)
=S^{-1}A\mathbf v
=\lambda\mathbf w.
\]

Vì vậy \(A,B\) có cùng trị riêng. Vectơ riêng là cùng một đối tượng trừu tượng nhưng có tọa độ thay đổi theo cơ sở.

Cũng có thể kiểm tra đa thức:

\[
\det(\lambda I-S^{-1}AS)
=\det\bigl(S^{-1}(\lambda I-A)S\bigr)
=p_A(\lambda).
\]

Đây là phép biến đổi **đồng dạng**, khác các phép biến đổi hàng tùy ý. Đồng dạng mô tả cùng một tự ánh xạ trong cơ sở khác; khử hàng của một hệ có mục tiêu bảo toàn tập nghiệm, không phải bảo toàn toàn bộ cấu trúc riêng của ma trận.

## 14. Kiểm tra một cặp riêng và tính toán trên máy

Cho một ứng viên \((\lambda,\mathbf v)\), trước hết kiểm tra \(\mathbf v\ne0\), rồi tính **phần dư**:

\[
\boxed{\mathbf r=A\mathbf v-\lambda\mathbf v.}
\]

Trong số học chính xác, ứng viên là một cặp riêng khi và chỉ khi \(\mathbf r=0\).

```text
function eigenResidual(A, lambda, v):
    kiểm tra A vuông và số thành phần v phù hợp
    kiểm tra v khác vectơ không
    return A * v - lambda * v
```

Với ma trận đặc cấp \(n\), một phép kiểm tra cần \(O(n^2)\) phép tính số học theo phép nhân ma trận–vectơ trực tiếp. Nếu ma trận có cấu trúc thưa hoặc đặc biệt, có thể khai thác biểu diễn phù hợp.

### 14.1. Phần dư cần được đọc theo thang

Nhân \(\mathbf v\) với một số nhỏ cũng làm phần dư nhỏ theo cùng tỷ lệ. Vì vậy, chỉ nhìn độ lớn tuyệt đối của phần dư mà bỏ độ dài vectơ và thang ma trận có thể gây hiểu nhầm.

Có thể chuẩn hóa vectơ ứng viên hoặc dùng một tiêu chí phần dư tương đối thích hợp. Phần dư nhỏ cho một chứng cứ số về việc gần thỏa phương trình, nhưng mức gần của \(\lambda\) tới một trị riêng thật còn có thể phụ thuộc độ nhạy của ma trận.

Không coi một dung sai số bất kỳ như một chứng minh chính xác của phương trình trên \(\mathbb R\).

### 14.2. Tính trị riêng lớn không nhất thiết bằng khai triển đa thức

Với ma trận nhỏ, tính đa thức đặc trưng rồi giải nghiệm giúp hiểu định nghĩa. Với bài toán số lớn, khai triển hệ số đa thức rồi tìm tất cả nghiệm có thể kém ổn định hoặc tốn kém.

Các thuật toán riêng chuyên biệt làm việc trực tiếp với ma trận hoặc phép nhân ma trận–vectơ thường phù hợp hơn. Chọn thuật toán cần xét ma trận có đối xứng không, cần một hay mọi trị riêng, kích thước và cấu trúc thưa.

Việc tìm được nghiệm đa thức gần đúng vẫn chưa hoàn tất nếu mục tiêu cần các vectơ riêng hoặc mức chính xác của từng cặp.

### 14.3. Không tính trị riêng bằng chia vectơ

Nếu đã biết \(\mathbf v\) là vectơ riêng, có thể lấy một tọa độ \(v_j\ne0\) để đọc \(\lambda=(A\mathbf v)_j/v_j\). Nhưng trước khi kết luận, phải kiểm tra mọi tọa độ thỏa cùng hệ số.

Một tọa độ bằng 0 không được dùng làm mẫu số, và các tọa độ bằng 0 vẫn yêu cầu thành phần đầu ra tương ứng bằng 0.

Biểu thức:

\[
\frac{\mathbf v^TA\mathbf v}{\mathbf v^T\mathbf v}
\]

bằng trị riêng khi \(\mathbf v\) là vectơ riêng thực. Với một vectơ tùy ý, nó chỉ là một thương Rayleigh, không tự chứng minh vectơ đó là riêng hoặc giá trị thu được là trị riêng.

## 15. Quy trình giải một bài trị riêng nhập môn

Một lời giải đầy đủ có thể theo các bước:

1. Kiểm tra ma trận vuông và nêu đang xét trên số thực hay số phức.
2. Lập \(p_A(\lambda)=\det(\lambda I-A)\) theo một quy ước nhất quán.
3. Giải phương trình đặc trưng, ghi rõ những trị phân biệt và bội đại số khi cần.
4. Với mỗi trị \(\lambda\), giải \((A-\lambda I)\mathbf v=0\).
5. Viết không gian riêng bằng span hoặc tham số, phân biệt với vectơ riêng khác 0.
6. Chọn đại diện và kiểm tra trực tiếp \(A\mathbf v=\lambda\mathbf v\).
7. Đối chiếu tổng với vết và tích với định thức, tính theo bội.
8. Nếu cần cơ sở riêng hoặc chéo hóa, đếm số hướng riêng độc lập thay vì chỉ đếm nghiệm đa thức.

Một kết luận đúng nên nói “mọi vectơ khác 0 trong \(\operatorname{span}\{(1,1)^T\}\) là vectơ riêng ứng với 3”, thay vì chỉ đưa một vectơ mà không nói đó là đại diện của cả không gian nghiệm.

## 16. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Cho vectơ 0 là vectơ riêng | Phải loại để định nghĩa không trở nên tầm thường. |
| Trị riêng không được bằng 0 | Trị riêng 0 hợp lệ và tương ứng ma trận suy biến. |
| Có nghiệm đặc trưng là đã biết mọi vectơ riêng | Cần giải hệ thuần nhất cho từng trị riêng. |
| Mọi vectơ đều giữ hướng dưới A | Chỉ các vectơ riêng thực có quan hệ co giãn có dấu đó. |
| Các phần tử đường chéo luôn là trị riêng | Điều này đúng trực tiếp cho ma trận tam giác, không phải ma trận tùy ý. |
| Trị lặp hai lần nghĩa có hai hướng riêng độc lập | Bội đại số có thể lớn hơn bội hình học. |
| Mọi ma trận thực đều có trị riêng thực | Phép quay \(90^\circ\) là phản ví dụ trong hai chiều. |
| Ma trận cấp n luôn có n vectơ riêng độc lập | Có n nghiệm phức tính theo bội, nhưng không bảo đảm đủ hướng riêng. |
| Đổi hàng giữ trị riêng vì giữ nghiệm hệ | Hai mục tiêu khác nhau; phép đồng dạng mới biểu diễn đổi cơ sở cùng ánh xạ. |
| Các vectơ riêng khác trị riêng luôn vuông góc | Luôn độc lập; vuông góc cần giả thiết phù hợp như ma trận thực đối xứng. |
| Chỉ biết các trị riêng là biết mọi độ giãn theo mọi hướng | Ma trận có thể làm giãn những hướng không riêng theo cách khác. |
| Một phần dư nhỏ tuyệt đối luôn là chứng nhận số tốt | Cần xét thang vectơ, ma trận và độ nhạy của bài toán. |

## 17. Bài tập tự kiểm tra

### Bài 1: Kiểm tra trực tiếp

Cho \(A=\operatorname{diag}(3,-2)\). \((2,0)^T\), \((0,5)^T\) và \((1,1)^T\) có phải vectơ riêng không?

**Gợi ý đối chiếu:** Hai vectơ đầu riêng với trị tương ứng 3 và -2. Vectơ cuối không riêng vì ảnh \((3,-2)^T\) không là bội của \((1,1)^T\).

### Bài 2: Tìm trị riêng của ma trận nhỏ

Cho \(A=\begin{pmatrix}4&1\\0&2\end{pmatrix}\). Viết đa thức đặc trưng và các trị riêng.

**Gợi ý đối chiếu:** \(p_A(\lambda)=(\lambda-4)(\lambda-2)\), nên trị riêng 4 và 2. Ma trận tam giác nên cũng có thể đọc từ đường chéo.

### Bài 3: Tìm không gian riêng

Với ma trận ở Bài 2, tìm \(E_2\).

**Gợi ý đối chiếu:** Hệ \((A-2I)\mathbf v=0\) cho \(2v_1+v_2=0\). Vì vậy \(E_2=\operatorname{span}\{(1,-2)^T\}\).

### Bài 4: Trị lặp

Ma trận \(B=\begin{pmatrix}5&1\\0&5\end{pmatrix}\) có trị riêng 5 bội đại số 2. Không gian riêng có số chiều bao nhiêu?

**Gợi ý đối chiếu:** \(B-5I\) buộc tọa độ thứ hai bằng 0, nên không gian riêng có số chiều 1. Không có hai vectơ riêng độc lập.

### Bài 5: Trị riêng 0

Nếu một ma trận vuông đưa một vectơ khác 0 về 0, có thể kết luận gì về trị riêng và định thức?

**Gợi ý đối chiếu:** 0 là trị riêng và định thức bằng 0. Không có nghịch đảo hai phía.

### Bài 6: Vết và tích

Một ma trận cấp 3 có các trị riêng phức tính theo bội là 1, 2, 4. Vết và định thức bằng bao nhiêu?

**Gợi ý đối chiếu:** Vết bằng 7, định thức bằng 8. Các đẳng thức này là đối chiếu cần thiết, không tự xác định mọi phần tử của ma trận.

### Bài 7: Phép quay

Vì sao ma trận quay \(90^\circ\) không có vectơ riêng thực khác 0 dù là một ma trận thực hợp lệ?

**Gợi ý đối chiếu:** Đa thức đặc trưng \(\lambda^2+1\) không có nghiệm thực. Về hình học, không có đường thực qua gốc khác 0 được giữ thành chính nó sau phép quay đó.

### Bài 8: Biểu diễn theo hướng riêng

Với ma trận \(A=\begin{pmatrix}2&1\\1&2\end{pmatrix}\), viết \((2,0)^T\) theo hai vectơ riêng \((1,1)^T,(1,-1)^T\), rồi tính \(A^k(2,0)^T\) với \(k\ge1\).

**Gợi ý đối chiếu:** \((2,0)^T=(1,1)^T+(1,-1)^T\), nên ảnh lặp là \(3^k(1,1)^T+(1,-1)^T\).

## 18. Những điều cần nắm vững

Một cặp riêng thỏa \(A\mathbf v=\lambda\mathbf v\) với \(\mathbf v\ne0\). Trị riêng thực mô tả co giãn có dấu trên một hướng giữ nguyên đường sinh; không gian riêng là kernel của \(A-\lambda I\), có chứa vectơ 0 nhưng vectơ 0 không được gọi là vectơ riêng.

Phương trình đặc trưng xuất phát từ yêu cầu hệ thuần nhất có nghiệm không tầm thường. Giải nghiệm đa thức cần được tiếp nối bằng giải từng không gian riêng, giữ rõ trường số và sự khác nhau giữa bội đại số với bội hình học.

Các hướng riêng độc lập giúp tách phép biến đổi và việc lặp ma trận thành những tác động đơn giản. Nhưng ma trận có thể thiếu cơ sở riêng thực hoặc đủ hướng riêng, và tính toán số còn cần kiểm tra phần dư theo thang phù hợp. Những giới hạn này là nền tảng để hiểu các phép phân rã được phát triển tiếp theo.