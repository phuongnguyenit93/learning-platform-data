# Điều kiện chéo hóa và vai trò của cơ sở vectơ riêng

Một ma trận có thể trông phức tạp vì hệ tọa độ đang dùng khiến các thành phần bị trộn với nhau. Nếu tìm được một cơ sở gồm các vectơ riêng, cùng ánh xạ tuyến tính ấy sẽ có biểu diễn đường chéo: mỗi tọa độ mới được nhân với một hệ số riêng, không phụ thuộc vào những tọa độ còn lại.

Tuy nhiên, tìm được các trị riêng chưa đủ để bảo đảm chéo hóa. Câu hỏi quyết định là: **có thể chọn đủ số vectơ riêng độc lập tuyến tính để làm cơ sở cho toàn bộ không gian hay không?**

Bài học xây dựng tiêu chuẩn này, giải thích vai trò của các bội của trị riêng và minh họa cách cơ sở riêng làm đơn giản việc tính lũy thừa ma trận, phân tích các phép cập nhật tuyến tính trong khoa học máy tính.

## 1. Phạm vi và ký hiệu

Xét một không gian vectơ hữu hạn chiều \(V\) trên trường \(\mathbb F\), với \(\dim V=n\), và ánh xạ tuyến tính \(T:V\to V\). Trong một cơ sở ban đầu, \(T\) có ma trận vuông \(A\in\mathbb F^{n\times n}\).

Trong bài, \(\mathbb F\) chủ yếu là \(\mathbb R\) hoặc \(\mathbb C\). Khi nói một ma trận chéo hóa được, phải hiểu chéo hóa **trên trường nào**. Nếu đổi từ \(\mathbb R\) sang \(\mathbb C\), tập các trị riêng và các vectơ được phép chọn có thể mở rộng.

Một số ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(I\) | Ma trận đơn vị kích thước phù hợp |
| \(\ker M\) | Tập các vectơ \(x\) thỏa \(Mx=0\) |
| \(\operatorname{span}(S)\) | Không gian sinh bởi các vectơ trong \(S\) |
| \(\chi_A(t)=\det(tI-A)\) | Đa thức đặc trưng của \(A\) |
| \(\operatorname{diag}(\lambda_1,\ldots,\lambda_n)\) | Ma trận đường chéo có các phần tử đã cho |

Một số \(\lambda\in\mathbb F\) là **trị riêng** của \(A\) nếu tồn tại \(v\ne0\) sao cho

\[
Av=\lambda v.
\]

Vectơ \(v\) ấy là một **vectơ riêng** ứng với \(\lambda\). Điều kiện \(v\ne0\) là bắt buộc: vectơ không thỏa phương trình với mọi \(\lambda\), nên không thể dùng để nhận diện trị riêng.

## 2. Chéo hóa có nghĩa là tìm một cơ sở thích hợp

Ma trận \(A\) chéo hóa được trên \(\mathbb F\) nếu có ma trận khả nghịch \(P\) và ma trận đường chéo \(D\), đều trên \(\mathbb F\), sao cho

\[
P^{-1}AP=D.
\]

Tương đương,

\[
A=PDP^{-1}
\qquad\text{và}\qquad
AP=PD.
\]

Các biểu thức này mô tả cùng một quan hệ, nhưng \(AP=PD\) cho thấy trực tiếp nguồn gốc của chéo hóa. Viết các cột của \(P\) là

\[
P=\begin{bmatrix}v_1&v_2&\cdots&v_n\end{bmatrix},
\qquad
D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).
\]

Khi ấy,

\[
AP=\begin{bmatrix}Av_1&Av_2&\cdots&Av_n\end{bmatrix},
\]

còn

\[
PD=\begin{bmatrix}\lambda_1v_1&\lambda_2v_2&\cdots&\lambda_nv_n\end{bmatrix}.
\]

Do đó, \(AP=PD\) chính là tập hợp \(n\) phương trình

\[
Av_j=\lambda_jv_j,\qquad j=1,\ldots,n.
\]

Mỗi cột của \(P\) phải là vectơ riêng; phần tử đường chéo tương ứng trong \(D\) phải là trị riêng của chính cột đó. Điều kiện \(P\) khả nghịch yêu cầu các cột này độc lập tuyến tính.

**Chéo hóa không phải là thay đổi ánh xạ \(T\). Đó là biểu diễn \(T\) trong một cơ sở gồm toàn vectơ riêng.**

## 3. Tiêu chuẩn cơ bản: đủ n vectơ riêng độc lập

Với \(A\in\mathbb F^{n\times n}\), hai phát biểu sau tương đương:

1. \(A\) chéo hóa được trên \(\mathbb F\).
2. Tồn tại \(n\) vectơ riêng của \(A\), thuộc \(\mathbb F^n\), độc lập tuyến tính.

**Chiều từ chéo hóa đến cơ sở riêng.** Nếu \(P^{-1}AP=D\), thì \(AP=PD\). Vì \(P\) khả nghịch, các cột \(v_1,\ldots,v_n\) tạo thành cơ sở; từ phép so sánh cột ở trên, mỗi cột là một vectơ riêng.

**Chiều từ cơ sở riêng đến chéo hóa.** Nếu có \(n\) vectơ riêng độc lập \(v_1,\ldots,v_n\), ghép chúng thành \(P\). Ma trận này khả nghịch. Đặt trị riêng của \(v_j\) vào vị trí thứ \(j\) trên đường chéo của \(D\), ta được \(AP=PD\), suy ra \(P^{-1}AP=D\).

Chứng minh cũng cho một cách xây dựng cụ thể: tìm cơ sở riêng, xếp các vectơ thành cột, rồi ghi các trị riêng theo đúng thứ tự đó.

Có vô số vectơ riêng không có nghĩa là có đủ vectơ độc lập. Chẳng hạn, mọi bội khác không của một vectơ riêng \(v\) vẫn là vectơ riêng cùng trị riêng. Tập \(\{v,2v,3v\}\) có ba vectơ nhưng chỉ sinh một không gian một chiều.

## 4. Vì sao các trị riêng phân biệt giúp ích?

Các vectơ riêng ứng với các trị riêng đôi một phân biệt luôn độc lập tuyến tính.

Có thể thấy nguyên nhân qua lập luận quy nạp. Giả sử \(v_1,\ldots,v_r\) ứng với \(\lambda_1,\ldots,\lambda_r\), các trị riêng đôi một khác nhau, và

\[
c_1v_1+\cdots+c_rv_r=0.
\]

Áp dụng \(A\), sau đó trừ \(\lambda_r\) lần đẳng thức ban đầu, ta được

\[
c_1(\lambda_1-\lambda_r)v_1+\cdots+
 c_{r-1}(\lambda_{r-1}-\lambda_r)v_{r-1}=0.
\]

Theo giả thiết quy nạp, \(v_1,\ldots,v_{r-1}\) độc lập, nên các hệ số ở đây bằng không. Vì \(\lambda_j\ne\lambda_r\), suy ra \(c_1=\cdots=c_{r-1}=0\); thay lại cho \(c_r=0\).

Hệ quả quan trọng:

> Ma trận \(n\times n\) có \(n\) trị riêng phân biệt thuộc \(\mathbb F\) thì chéo hóa được trên \(\mathbb F\).

Đây là **điều kiện đủ**, không phải điều kiện cần. Ma trận \(2I\) chỉ có một trị riêng là \(2\), nhưng đã là ma trận đường chéo. Mọi cơ sở đều là cơ sở vectơ riêng của nó.

Điều cần kiểm tra khi trị riêng lặp không phải số lượng trị riêng phân biệt, mà là số chiều không gian riêng mà mỗi trị riêng cung cấp.

## 5. Không gian riêng và hai loại bội

### 5.1. Không gian riêng

Với trị riêng \(\lambda\), không gian riêng là

\[
E_\lambda=\ker(A-\lambda I)
=\{v\in\mathbb F^n:Av=\lambda v\}.
\]

Không gian này chứa vectơ không; các phần tử khác không của nó là các vectơ riêng ứng với \(\lambda\).

Muốn biết có bao nhiêu vectơ riêng độc lập cho một trị riêng, ta giải hệ thuần nhất

\[
(A-\lambda I)v=0
\]

và tìm một cơ sở của tập nghiệm.

### 5.2. Bội đại số

**Bội đại số** \(a_\lambda\) là số lần nhân tử \((t-\lambda)\) xuất hiện trong đa thức đặc trưng. Ví dụ,

\[
\chi_A(t)=(t-2)^2(t-3)
\]

cho \(a_2=2\), \(a_3=1\).

Bội đại số được đọc từ đa thức; nó không tự cho biết có bao nhiêu vectơ riêng độc lập.

### 5.3. Bội hình học

**Bội hình học** \(g_\lambda\) là số chiều không gian riêng:

\[
g_\lambda=\dim E_\lambda
=n-\operatorname{rank}(A-\lambda I).
\]

Đây là số vectơ độc lập trong một cơ sở của \(E_\lambda\). Với mỗi trị riêng,

\[
1\le g_\lambda\le a_\lambda.
\]

Nếu \(a_\lambda=1\), bất đẳng thức buộc \(g_\lambda=1\). Vì vậy, vấn đề thiếu vectơ riêng chỉ xuất hiện ở các trị riêng có bội đại số lớn hơn một.

### 5.4. Tiêu chuẩn theo các bội

Giả sử đa thức đặc trưng phân tích hoàn toàn thành nhân tử bậc nhất trên \(\mathbb F\):

\[
\chi_A(t)=\prod_{j=1}^{r}(t-\lambda_j)^{a_j},
\qquad
\sum_{j=1}^{r}a_j=n.
\]

Khi ấy,

\[
\boxed{A\text{ chéo hóa được}
\iff g_{\lambda_j}=a_j\text{ với mọi }j.}
\]

Một cách viết tương đương là

\[
\boxed{\sum_{j=1}^{r}\dim E_{\lambda_j}=n.}
\]

Các không gian riêng của những trị riêng phân biệt tạo thành tổng trực tiếp. Vì thế, ghép cơ sở của từng không gian riêng không làm xuất hiện phụ thuộc giữa các nhóm. Nếu tổng số vectơ là \(n\), ta có cơ sở riêng cho toàn bộ không gian.

Điều kiện phân tích hoàn toàn phải được giữ trong phát biểu. Nếu một phần nghiệm của đa thức nằm ngoài \(\mathbb F\), các không gian riêng trên \(\mathbb F\) không cung cấp được cơ sở cần thiết.

## 6. Ví dụ chéo hóa được dù có trị riêng lặp

Xét

\[
A=
\begin{bmatrix}
2&0&1\\
0&2&1\\
0&0&3
\end{bmatrix}.
\]

Vì \(A\) tam giác trên,

\[
\chi_A(t)=(t-2)^2(t-3).
\]

Trị riêng \(2\) có bội đại số \(2\); trị riêng \(3\) có bội đại số \(1\).

### 6.1. Tìm cơ sở của E₂

Ta có

\[
A-2I=
\begin{bmatrix}
0&0&1\\
0&0&1\\
0&0&1
\end{bmatrix}.
\]

Hệ \((A-2I)v=0\) chỉ yêu cầu \(z=0\). Hai biến \(x,y\) tự do, nên

\[
E_2=\{(x,y,0)^T:x,y\in\mathbb R\}
=\operatorname{span}\{(1,0,0)^T,(0,1,0)^T\}.
\]

Do đó \(g_2=2=a_2\).

### 6.2. Tìm cơ sở của E₃

Ta có

\[
A-3I=
\begin{bmatrix}
-1&0&1\\
0&-1&1\\
0&0&0
\end{bmatrix}.
\]

Hệ nghiệm cho \(x=z\), \(y=z\), nên

\[
E_3=\operatorname{span}\{(1,1,1)^T\}.
\]

Vì vậy \(g_3=1=a_3\). Tổng các bội hình học bằng \(2+1=3\), đủ số chiều.

### 6.3. Ghép cơ sở riêng

Chọn

\[
v_1=(1,0,0)^T,\quad
v_2=(0,1,0)^T,\quad
v_3=(1,1,1)^T.
\]

Khi đó

\[
P=
\begin{bmatrix}
1&0&1\\
0&1&1\\
0&0&1
\end{bmatrix},
\qquad
D=
\begin{bmatrix}
2&0&0\\
0&2&0\\
0&0&3
\end{bmatrix}.
\]

Ma trận \(P\) khả nghịch, với

\[
P^{-1}=
\begin{bmatrix}
1&0&-1\\
0&1&-1\\
0&0&1
\end{bmatrix}.
\]

Có thể kiểm tra bằng từng cột:

\[
Av_1=2v_1,\qquad Av_2=2v_2,\qquad Av_3=3v_3.
\]

Do đó \(AP=PD\), và \(P^{-1}AP=D\).

Trị riêng \(2\) lặp hai lần vẫn hoàn toàn phù hợp với chéo hóa: không gian riêng của nó cung cấp đúng hai hướng độc lập.

## 7. Ví dụ không chéo hóa được: thiếu một hướng riêng

Xét

\[
J=
\begin{bmatrix}
2&1\\
0&2
\end{bmatrix}.
\]

Đa thức đặc trưng là

\[
\chi_J(t)=(t-2)^2.
\]

Nhưng

\[
J-2I=
\begin{bmatrix}
0&1\\
0&0
\end{bmatrix},
\]

nên nghiệm của \((J-2I)v=0\) có dạng \((x,0)^T\). Bởi vậy,

\[
E_2=\operatorname{span}\{(1,0)^T\},
\qquad
 g_2=1<2=a_2.
\]

Mọi vectơ riêng đều nằm trên cùng một đường thẳng. Không thể chọn hai vectơ riêng độc lập để làm cơ sở cho \(\mathbb R^2\); \(J\) không chéo hóa được. Sang \(\mathbb C\) cũng không khắc phục được trường hợp này: phương trình vẫn buộc tọa độ thứ hai bằng không và không gian riêng vẫn chỉ có một chiều.

So sánh với

\[
B=\begin{bmatrix}2&0\\0&2\end{bmatrix}=2I.
\]

Hai ma trận có cùng đa thức đặc trưng và cùng các trị riêng kể cả bội đại số. Tuy vậy, \(E_2(B)=\mathbb R^2\), còn \(E_2(J)\) chỉ có một chiều. \(B\) chéo hóa được; \(J\) thì không.

Điều này cho thấy dữ liệu trị riêng chưa mô tả đầy đủ cấu trúc của ánh xạ. Phải xét thêm các không gian riêng.

Một cách nhìn nhanh khác: nếu một ma trận chỉ có duy nhất trị riêng \(\lambda\) và chéo hóa được, thì \(D=\lambda I\). Khi đó

\[
A=P(\lambda I)P^{-1}=\lambda I.
\]

Vì vậy, một ma trận khác \(\lambda I\) mà chỉ có trị riêng \(\lambda\) không thể chéo hóa được.

## 8. Trường số thực và trường số phức có thể cho kết luận khác nhau

Xét phép quay một góc \(90^\circ\) trong mặt phẳng:

\[
R=
\begin{bmatrix}
0&-1\\
1&0
\end{bmatrix}.
\]

Đa thức đặc trưng là

\[
\chi_R(t)=t^2+1.
\]

Trên \(\mathbb R\), đa thức không có nghiệm. Hình học cũng cho thấy không có đường thẳng thực nào được giữ nguyên hướng dưới phép quay \(90^\circ\). Vì không có vectơ riêng thực, \(R\) không chéo hóa được trên \(\mathbb R\).

Trên \(\mathbb C\), hai trị riêng là \(i\) và \(-i\), phân biệt. Có thể chọn

\[
v_i=(1,-i)^T,\qquad v_{-i}=(1,i)^T.
\]

Ta kiểm tra được

\[
Rv_i=iv_i,\qquad Rv_{-i}=-iv_{-i}.
\]

Hai vectơ độc lập trên \(\mathbb C\), nên \(R\) chéo hóa được trên \(\mathbb C\), với đường chéo \(\operatorname{diag}(i,-i)\).

Có hai nguyên nhân cần phân biệt khi chéo hóa thất bại:

- Trường đang xét không chứa đủ trị riêng để có cơ sở riêng.
- Các trị riêng đã nằm trong trường, nhưng một số không gian riêng thiếu số chiều.

Mở rộng sang \(\mathbb C\) giải quyết được nguyên nhân thứ nhất trong ví dụ phép quay. Nó không tự động giải quyết nguyên nhân thứ hai như ở ma trận \(J\).

## 9. Cơ sở vectơ riêng tách một phép biến đổi thành các thành phần độc lập

Giả sử \(v_1,\ldots,v_n\) là một cơ sở riêng. Mỗi vectơ \(x\) có biểu diễn duy nhất

\[
x=c_1v_1+\cdots+c_nv_n.
\]

Tính tuyến tính cho

\[
Ax=c_1\lambda_1v_1+\cdots+c_n\lambda_nv_n.
\]

Trong tọa độ mới, phép biến đổi chỉ là

\[
(c_1,\ldots,c_n)^T
\longmapsto
(\lambda_1c_1,\ldots,\lambda_nc_n)^T.
\]

Các tọa độ mới không trộn lẫn. Đây là ý nghĩa thực chất của ma trận đường chéo.

Nếu \(P\) chứa các vectơ riêng ở các cột, thì \(x=Pc\) và \(c=P^{-1}x\). Toàn bộ phép tính có thể đọc theo ba bước:

```mermaid
flowchart LR
    X["Vectơ x trong tọa độ ban đầu"] -->|"P⁻¹: tìm hệ số theo cơ sở riêng"| C["Tọa độ c"]
    C -->|"D: nhân từng tọa độ với trị riêng"| DC["Tọa độ Dc"]
    DC -->|"P: trở lại tọa độ ban đầu"| AX["Vectơ Ax"]
```

Cần phân biệt hai vai trò:

- \(P^{-1}\) chuyển tọa độ ban đầu sang các hệ số theo cơ sở riêng.
- \(D\) mô tả ánh xạ trong chính cơ sở ấy.

Dùng \(D\) trực tiếp lên tọa độ ban đầu thường cho kết quả sai, vì mỗi hệ tọa độ gắn các con số với những vectơ cơ sở khác nhau.

## 10. Ứng dụng: lũy thừa ma trận và hệ cập nhật tuyến tính

Với \(A=PDP^{-1}\), các thừa số ở giữa triệt tiêu khi nhân:

\[
A^2=PDP^{-1}PDP^{-1}=PD^2P^{-1}.
\]

Bằng quy nạp, với mọi số nguyên \(k\ge0\),

\[
A^k=PD^kP^{-1},
\qquad
D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k).
\]

Ở \(k=0\), hiểu \(A^0=D^0=I\) theo định nghĩa lũy thừa ma trận. Khi \(k>0\), các phần tử đường chéo được nâng lên lũy thừa thông thường.

Nếu một trạng thái được cập nhật bởi

\[
x_{k+1}=Ax_k,
\]

và

\[
x_0=c_1v_1+\cdots+c_nv_n,
\]

thì

\[
x_k=A^kx_0
=c_1\lambda_1^kv_1+\cdots+c_n\lambda_n^kv_n.
\]

Mỗi thành phần tiến triển độc lập. Các trị riêng cho biết tốc độ thay đổi của thành phần tương ứng; các vectơ riêng cho biết thành phần ấy hướng theo đâu.

Với ma trận \(A\) ở mục 6, lấy

\[
x_0=(2,3,1)^T.
\]

Tọa độ trong cơ sở riêng là

\[
P^{-1}x_0=(1,2,1)^T,
\]

nghĩa là \(x_0=v_1+2v_2+v_3\). Bởi vậy,

\[
x_k=2^kv_1+2\cdot2^kv_2+3^kv_3
=
\begin{bmatrix}
2^k+3^k\\
2\cdot2^k+3^k\\
3^k
\end{bmatrix}.
\]

Tại \(k=1\), công thức cho \((5,7,3)^T\), đúng bằng phép nhân trực tiếp \(Ax_0\).

Cũng có thể viết

\[
A^k=
\begin{bmatrix}
2^k&0&3^k-2^k\\
0&2^k&3^k-2^k\\
0&0&3^k
\end{bmatrix}.
\]

Sự xuất hiện của \(3^k-2^k\) trong tọa độ ban đầu đến từ bước đổi cơ sở; trong cơ sở riêng, chỉ còn các hệ số \(2^k,2^k,3^k\).

Chéo hóa không phải phương pháp duy nhất để tính lũy thừa. Với ma trận \(J\) không chéo hóa được ở mục 7, ta vẫn có thể dùng \(J=2I+N\), \(N^2=0\), để thu được, khi \(k\ge1\),

\[
J^k=2^kI+k2^{k-1}N
=
\begin{bmatrix}
2^k&k2^{k-1}\\
0&2^k
\end{bmatrix}.
\]

Thừa số \(k\) phản ánh sự ghép giữa các thành phần mà một cơ sở vectơ riêng thông thường không loại bỏ được.

## 11. Ma trận đối xứng: cơ sở riêng có thể trực chuẩn

Một lớp rất quan trọng là ma trận thực đối xứng:

\[
A^T=A.
\]

Định lý phổ cho ma trận đối xứng thực bảo đảm tồn tại một cơ sở trực chuẩn gồm các vectơ riêng. Nếu ghép các vectơ ấy thành \(Q\), thì

\[
Q^TQ=I,\qquad Q^{-1}=Q^T,
\]

và

\[
Q^TAQ=D,
\qquad
A=QDQ^T,
\]

trong đó \(D\) thực và đường chéo.

Đây là **chéo hóa trực giao**, có thêm điều kiện về độ dài và góc so với chéo hóa bằng một ma trận khả nghịch bất kỳ. Các ma trận đối xứng có trị riêng lặp vẫn chéo hóa trực giao được.

Ví dụ,

\[
S=\begin{bmatrix}2&1\\1&2\end{bmatrix}
\]

có các vectơ riêng \((1,1)^T\), \((1,-1)^T\), ứng với trị riêng \(3\), \(1\). Sau khi chuẩn hóa,

\[
Q=\frac1{\sqrt2}\begin{bmatrix}1&1\\1&-1\end{bmatrix},
\qquad
Q^TSQ=\operatorname{diag}(3,1).
\]

Tính trực giao của các không gian riêng khác trị riêng có thể chứng minh ngắn gọn. Nếu \(Au=\lambda u\), \(Av=\mu v\), với \(\lambda\ne\mu\) và \(A^T=A\), thì

\[
\lambda u^Tv=(Au)^Tv=u^TAv=\mu u^Tv.
\]

Suy ra \((\lambda-\mu)u^Tv=0\), nên \(u^Tv=0\).

Tuy nhiên, chéo hóa được không kéo theo đối xứng hoặc cơ sở riêng trực giao. Ví dụ ở mục 6 chéo hóa được nhưng không đối xứng; vectơ riêng \((1,1,1)^T\) không vuông góc với \((1,0,0)^T\). Với một ma trận \(P\) chỉ biết khả nghịch, không được thay \(P^{-1}\) bằng \(P^T\).

## 12. Quy trình xác định và xây dựng một phép chéo hóa

Có thể dùng quy trình sau cho một ma trận vuông cụ thể.

1. **Ghi rõ trường đang xét.** Cần tìm cơ sở trên \(\mathbb R\) hay \(\mathbb C\)?
2. **Tính đa thức đặc trưng.** Tìm các trị riêng và bội đại số của chúng.
3. **Kiểm tra việc phân tích trên trường đã chọn.** Nếu chưa có đủ nghiệm kể cả bội trong trường, không thể chéo hóa trên trường đó.
4. **Giải từng hệ \((A-\lambda I)v=0\).** Tìm một cơ sở không gian riêng và đếm bội hình học.
5. **Đối chiếu số chiều.** Nếu một trị riêng có \(g_\lambda<a_\lambda\), dừng: không chéo hóa được. Nếu mọi bội bằng nhau, ghép các cơ sở riêng.
6. **Lập \(P\) và \(D\) cùng thứ tự.** Cột thứ \(j\) của \(P\) đi với phần tử thứ \(j\) trên đường chéo \(D\).
7. **Xác minh kết quả.** Kiểm tra \(P\) khả nghịch và \(AP=PD\). Có thể dùng \(P^{-1}AP=D\), nhưng phương trình theo từng cột thường dễ kiểm tra hơn.

Khi các trị riêng phân biệt hoàn toàn, bước đếm số chiều trở nên đơn giản: chọn một vectơ riêng khác không cho mỗi trị riêng là đủ. Khi có trị riêng lặp, phải thực sự tìm cơ sở của không gian riêng, không lặp lại một vectơ theo số lần nghiệm xuất hiện.

Ma trận \(P\) không duy nhất. Có thể nhân một vectơ riêng với một số khác không, chọn cơ sở khác trong cùng không gian riêng, hoặc hoán đổi các cột. Khi đổi thứ tự các cột thuộc những trị riêng khác nhau, phải đổi thứ tự trên \(D\) tương ứng.

## 13. Từ điều kiện toán học đến tính toán số

Điều kiện chéo hóa là phát biểu chính xác về ma trận và trường số. Khi làm việc với dữ liệu dấu phẩy động, có thêm các vấn đề về sai số và độ nhạy.

Một ma trận có thể chéo hóa được nhưng cơ sở riêng có các vectơ gần phụ thuộc tuyến tính. Khi đó, ma trận \(P\) có thể có điều kiện số xấu: sai số nhỏ trong dữ liệu hoặc trong phép đổi tọa độ có thể gây sai số đáng kể ở kết quả.

Vì vậy, cần phân biệt:

- **Tồn tại về mặt đại số:** có một ma trận khả nghịch \(P\) cho phép chéo hóa.
- **Phù hợp cho tính toán cụ thể:** việc tìm và sử dụng cơ sở ấy có đủ ổn định, có lợi về chi phí hay không.

Khi cần đổi tọa độ \(x=Pc\), trong tính toán số thường giải hệ \(Pc=x\) thay vì tạo tường minh toàn bộ \(P^{-1}\). Nếu \(P=Q\) trực giao, đổi tọa độ dùng \(Q^Tx\) và có tính chất bảo toàn chuẩn Euclid.

Nếu chỉ cần tính một lần \(A^kx\), không thể kết luận chéo hóa luôn là phương án tốt nhất. Chi phí tìm cơ sở riêng, kích thước ma trận, độ thưa, số lần sử dụng và độ nhạy đều ảnh hưởng lựa chọn. Vai trò đầu tiên của chéo hóa trong bài này là giải thích cấu trúc ánh xạ và các thành phần độc lập của nó.

Với tính toán chính xác trong các ví dụ nhỏ, phép khử Gauss xác định được hạng và số chiều không gian riêng. Với dữ liệu gần đúng, việc xem một số rất nhỏ là bằng không cần một tiêu chí sai số phù hợp; không nên suy bội hình học chỉ từ việc hai trị riêng in ra có vẻ bằng nhau.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có nghiệm của đa thức đặc trưng là chéo hóa được | Cần đủ \(n\) vectơ riêng độc lập trên trường đang xét |
| Trị riêng lặp luôn ngăn chéo hóa | Trị riêng lặp vẫn cho phép chéo hóa nếu không gian riêng đủ số chiều |
| Có \(n\) vectơ riêng bất kỳ là đủ | Chúng phải độc lập tuyến tính; các bội của cùng một vectơ không tạo thêm chiều |
| Có \(n\) trị riêng phân biệt là điều kiện cần | Đây là điều kiện đủ; ma trận đường chéo vẫn có thể có trị riêng lặp |
| Ma trận tam giác luôn chéo hóa được | Ma trận tam giác cho biết trị riêng ở đường chéo, nhưng có thể thiếu vectơ riêng |
| Cùng trị riêng kể cả bội thì cùng khả năng chéo hóa | Cần xét thêm số chiều các không gian riêng |
| Có thể ghép trị riêng vào \(D\) theo thứ tự bất kỳ | Thứ tự phải khớp với các cột vectơ riêng trong \(P\) |
| Chéo hóa được thì có thể dùng \(P^T\) thay \(P^{-1}\) | Chỉ đúng khi \(P\) trực giao trong trường hợp thực |
| Không chéo hóa trên \(\mathbb R\) nghĩa là không chéo hóa trên \(\mathbb C\) | Phải kiểm tra lại trên trường mở rộng |
| Chéo hóa thất bại nghĩa là không thể tính \(A^k\) | Có các cách khác; chéo hóa là một công cụ có điều kiện áp dụng |

## 15. Bài tập tự kiểm tra

### Bài 1: Một trị riêng nhưng nhiều hướng riêng

Với \(A=5I_3\), hãy xác định đa thức đặc trưng, bội đại số, bội hình học và một phép chéo hóa.

**Lời giải:**

\[
\chi_A(t)=(t-5)^3,\qquad a_5=3.
\]

Vì \(A-5I_3=0\), nên \(E_5=\mathbb R^3\), \(g_5=3\). Chọn \(P=I_3\), \(D=5I_3\). Thực tế, mọi ma trận khả nghịch \(P\) đều cho \(P^{-1}AP=5I_3\).

### Bài 2: Một phần tử ngoài đường chéo có thể quyết định kết quả

Xét

\[
A_s=\begin{bmatrix}2&s\\0&2\end{bmatrix},\qquad s\in\mathbb R.
\]

Với giá trị nào của \(s\), ma trận chéo hóa được trên \(\mathbb R\)?

**Lời giải:** Đa thức đặc trưng luôn là \((t-2)^2\). Hệ riêng là \(sy=0\).

- Nếu \(s=0\), mọi \((x,y)^T\) là nghiệm, nên \(g_2=2\) và ma trận đã đường chéo.
- Nếu \(s\ne0\), phải có \(y=0\), nên \(g_2=1\) và không chéo hóa được.

Chỉ so sánh các phần tử trên đường chéo sẽ bỏ sót khác biệt này.

### Bài 3: Đọc tiêu chuẩn từ số chiều

Một ma trận thực \(4\times4\) có đa thức đặc trưng \((t-1)^2(t+2)^2\). Biết \(\dim E_1=2\), \(\dim E_{-2}=1\). Ma trận có chéo hóa được không?

**Lời giải:** Không. Tổng số chiều là \(2+1=3<4\); riêng trị riêng \(-2\) đã có bội hình học \(1\) nhỏ hơn bội đại số \(2\). Chuyển sang số phức không bổ sung số chiều cho các không gian nghiệm này.

### Bài 4: Trị riêng phân biệt

Cho

\[
M=\begin{bmatrix}1&4\\0&3\end{bmatrix}.
\]

Tìm một cặp \(P,D\) chéo hóa \(M\).

**Lời giải:** Hai trị riêng là \(1\), \(3\), phân biệt. Với \(1\), chọn \(v_1=(1,0)^T\). Với \(3\), phương trình \(-2x+4y=0\) cho phép chọn \(v_2=(2,1)^T\). Đặt

\[
P=\begin{bmatrix}1&2\\0&1\end{bmatrix},
\qquad
D=\operatorname{diag}(1,3).
\]

Ma trận \(P\) khả nghịch, và \(MP=PD\). Nếu đổi thứ tự hai cột của \(P\), đường chéo phải đổi thành \(\operatorname{diag}(3,1)\).

### Bài 5: Kiểm tra trường số

Ma trận \(R=\begin{bmatrix}0&-1\\1&0\end{bmatrix}\) có hai trị riêng phân biệt trên \(\mathbb C\). Có thể dùng điều đó để kết luận chéo hóa trên \(\mathbb R\) không?

**Lời giải:** Không. Hai trị riêng \(i,-i\) không thuộc \(\mathbb R\); tiêu chuẩn cần các vectơ riêng trong chính không gian đang xét. \(R\) chéo hóa trên \(\mathbb C\), nhưng không chéo hóa trên \(\mathbb R\).

### Bài 6: Từ cơ sở riêng đến trạng thái sau k bước

Biết \(Av_1=\tfrac12v_1\), \(Av_2=-\tfrac13v_2\), và \(v_1,v_2\) là cơ sở của \(\mathbb R^2\). Nếu \(x_0=3v_1-2v_2\), hãy viết \(x_k\) khi \(x_{k+1}=Ax_k\), đồng thời xác định giới hạn.

**Lời giải:**

\[
x_k=3\left(\frac12\right)^kv_1
-2\left(-\frac13\right)^kv_2.
\]

Cả hai hệ số tiến về không, nên \(x_k\to0\). Thành phần theo \(v_2\) đổi dấu sau mỗi bước, nhưng độ lớn vẫn giảm. Muốn xác định tọa độ cụ thể của \(x_k\) trong cơ sở ban đầu, cần biết các tọa độ của \(v_1,v_2\).

## 16. Những điểm cần ghi nhớ

Chéo hóa được nghĩa là có một cơ sở gồm các vectơ riêng. Ma trận \(P\) ghép cơ sở ấy vào các cột; ma trận \(D\) ghi các trị riêng tương ứng lên đường chéo; quan hệ \(AP=PD\) nối trực tiếp định nghĩa vectơ riêng với công thức \(A=PDP^{-1}\).

Có \(n\) trị riêng phân biệt trong trường đang xét là một điều kiện đủ thuận tiện. Khi trị riêng lặp, phải so bội hình học với bội đại số. Nếu đa thức đặc trưng phân tích hoàn toàn, chéo hóa được khi và chỉ khi mọi trị riêng cung cấp đủ số chiều, tương đương tổng số chiều các không gian riêng bằng \(n\).

Cơ sở riêng làm rõ cách ánh xạ tác động lên từng thành phần độc lập, nhờ đó giải thích lũy thừa ma trận và sự tiến triển của một hệ tuyến tính. Khả năng áp dụng luôn gắn với trường số, sự đầy đủ của các vectơ riêng và, khi tính gần đúng, chất lượng của cơ sở được chọn.