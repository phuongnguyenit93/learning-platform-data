# Đổi cơ sở và biểu diễn của cùng một ánh xạ

Một phép biến đổi tuyến tính có thể trông phức tạp trong hệ tọa độ này nhưng đơn giản trong hệ khác. Một bảng hệ số có nhiều phần tử ngoài đường chéo có thể trở thành ma trận chéo nếu ta chọn những vectơ cơ sở phù hợp.

Điều thay đổi là **cách biểu diễn**, không phải vectơ hay ánh xạ ban đầu. Đổi cơ sở cần xử lý cả tọa độ đầu vào lẫn tọa độ đầu ra. Công thức \(P^{-1}AP\) chỉ xuất hiện khi hai phía của cùng một không gian được đổi theo cùng cơ sở; những ánh xạ giữa hai không gian khác nhau cần một công thức hai phía tổng quát hơn.

## 1. Vectơ và cột tọa độ là hai lớp khác nhau

Cho V có hai cơ sở có thứ tự:

\[
B=(b_1,\ldots,b_n),\qquad C=(c_1,\ldots,c_n).
\]

Một vectơ v có thể được viết:

\[
v=\sum_i x_ib_i=\sum_i y_ic_i.
\]

Ta gọi:

\[
[v]_B=(x_1,\ldots,x_n)^{\mathsf T},
\qquad[v]_C=(y_1,\ldots,y_n)^{\mathsf T}.
\]

Hai cột khác nhau có thể mô tả cùng một v. Ngược lại, cùng một cột số đọc theo hai cơ sở khác nhau thường mô tả hai vectơ khác nhau.

Ví dụ, trong \(\mathbb R^2\), lấy cơ sở chuẩn E và:

\[
C=((1,0),(-1,1)).
\]

Với \(v=(2,1)\):

\[
v=3(1,0)+1(-1,1),
\]

nên:

\[
[v]_E=\begin{pmatrix}2\\1\end{pmatrix},
\qquad[v]_C=\begin{pmatrix}3\\1\end{pmatrix}.
\]

Không có phép dịch chuyển v nào trong phát biểu này. Ta chỉ đổi hệ tham chiếu dùng để ghi hệ số.

## 2. Ma trận chuyển tọa độ và hướng của nó

Đặt:

\[
\boxed{
P_{B\leftarrow C}
=\begin{pmatrix}|&&|\\[c_1]_B&\cdots&[c_n]_B\\|&&|\end{pmatrix}.
}
\]

Các cột là vectơ cơ sở **mới C** được biểu diễn theo **cơ sở B**. Khi nhân với tọa độ theo C:

\[
\boxed{[v]_B=P_{B\leftarrow C}[v]_C.}
\]

Mũi tên trong chỉ số chỉ rõ cột đầu vào dùng C, cột đầu ra dùng B.

Vì cả B và C đều là cơ sở, phép chuyển tọa độ là một-một và lên toàn bộ \(\mathbb F^n\). Ma trận chuyển khả nghịch, và:

\[
\boxed{P_{C\leftarrow B}=P_{B\leftarrow C}^{-1}.}
\]

Muốn chuyển theo hướng ngược lại phải dùng nghịch đảo, không phải mặc định dùng lại cùng bảng.

### 2.1. Ví dụ cụ thể

Với E chuẩn và C ở phần trước:

\[
P_{E\leftarrow C}
=\begin{pmatrix}1&-1\\0&1\end{pmatrix},
\qquad
P_{C\leftarrow E}
=\begin{pmatrix}1&1\\0&1\end{pmatrix}.
\]

Ta có:

\[
\begin{pmatrix}1&-1\\0&1\end{pmatrix}
\begin{pmatrix}3\\1\end{pmatrix}
=\begin{pmatrix}2\\1\end{pmatrix}.
\]

Trong chương trình, chỉ một tên “ma trận đổi cơ sở” có thể chưa đủ tránh nhầm. Phương trình xác định hướng, như \(x_B=Px_C\), là thông tin cần thiết đi kèm.

## 3. Đổi tọa độ khác áp dụng một biến đổi chủ động

Cùng một ma trận vuông P có thể được dùng trong hai vai trò khác nhau.

- Trong phép đổi tọa độ, \(x_B=Px_C\) nối hai cách ghi của **cùng vectơ**.
- Trong một phép biến đổi chủ động dùng cố định cơ sở B, công thức \(y_B=Px_B\) tạo **một vectơ đầu ra mới** theo một ánh xạ.

Bảng số có thể giống nhau nhưng ý nghĩa của các cột vào, ra khác nhau. Không thể quyết định vai trò chỉ từ việc P có nghịch đảo hoặc có dạng quay.

Phép đồng nhất \(\operatorname{id}:V\to V\) cũng minh họa điều này:

\[
[\operatorname{id}]_{B\leftarrow B}=I,
\]

nhưng:

\[
\boxed{[\operatorname{id}]_{B\leftarrow C}=P_{B\leftarrow C}.}
\]

Ánh xạ giữ nguyên mọi vectơ vẫn có thể có ma trận khác I nếu hai phía dùng hai cơ sở khác nhau. Ma trận luôn phải được đọc cùng các nhãn tọa độ.

## 4. Cùng một ánh xạ trên V trong hai cơ sở

Cho ánh xạ tuyến tính:

\[
T:V\to V.
\]

Gọi:

\[
A_B=[T]_{B\leftarrow B},
\qquad A_C=[T]_{C\leftarrow C}.
\]

Đặt gọn \(P=P_{B\leftarrow C}\), nên \([v]_B=P[v]_C\). Ta có:

\[
[T(v)]_B=A_B[v]_B=A_BP[v]_C.
\]

Mặt khác:

\[
[T(v)]_B=P[T(v)]_C=PA_C[v]_C.
\]

Hai biểu thức đúng với mọi tọa độ đầu vào, nên:

\[
A_BP=PA_C.
\]

Nhân với \(P^{-1}\) bên trái:

\[
\boxed{A_C=P^{-1}A_BP.}
\]

### 4.1. Đọc công thức từ phải sang trái

Để biến đổi một cột tọa độ C:

1. P chuyển tọa độ C sang B.
2. \(A_B\) áp dụng T trong tọa độ B.
3. \(P^{-1}\) chuyển đầu ra về C.

```mermaid
flowchart LR
    X["[v]_C"] -->|"P"| XB["[v]_B"]
    XB -->|"A_B"| YB["[T(v)]_B"]
    YB -->|"P⁻¹"| Y["[T(v)]_C"]
    X -->|"A_C"| Y
```

Đường đi ba bước phải bằng đường đi trực tiếp. Đây là cơ sở của vị trí các ma trận và nghịch đảo, không chỉ là một công thức ký hiệu cần học thuộc.

## 5. Ma trận đồng dạng

Hai ma trận vuông A và M cùng kích thước được gọi là **đồng dạng** nếu tồn tại P khả nghịch sao cho:

\[
\boxed{M=P^{-1}AP.}
\]

Cách hiểu trong bài là chúng biểu diễn cùng một ánh xạ tuyến tính khi dùng cùng một cơ sở ở hai phía, nhưng thay cơ sở từ hệ này sang hệ khác.

Điều kiện P khả nghịch bảo đảm đây thực sự là đổi cơ sở, không phải gộp hoặc bỏ bớt các hướng tọa độ. Một ma trận không khả nghịch không thể làm ma trận chuyển giữa hai cơ sở đầy đủ.

Đồng dạng là một quan hệ đặc biệt. Không nên gọi mọi phép biến đổi hàng hoặc mọi công thức \(UAV\) với hai ma trận độc lập là đồng dạng; trong đồng dạng, hai phía phải có dạng nghịch đảo tương ứng của **cùng P**.

Cũng không được suy ra hai ma trận bằng nhau về từng ô. Những hệ số đó là thông tin phụ thuộc tọa độ, không phải mô tả duy nhất của ánh xạ.

## 6. Ví dụ đưa cùng ánh xạ về ma trận chéo

Xét T trên \(\mathbb R^2\), theo cơ sở chuẩn E có ma trận:

\[
A_E=\begin{pmatrix}3&1\\0&2\end{pmatrix}.
\]

Tức:

\[
T(x,y)=(3x+y,2y).
\]

Chọn:

\[
c_1=(1,0),\qquad c_2=(-1,1),
\qquad C=(c_1,c_2).
\]

Hai vectơ độc lập vì \(a(1,0)+b(-1,1)=0\) buộc b bằng 0 rồi a bằng 0. Chúng là cơ sở mặt phẳng.

Tính ảnh:

\[
T(c_1)=(3,0)=3c_1,
\]

\[
T(c_2)=(-2,2)=2c_2.
\]

Vì từng ảnh chỉ là bội của chính vectơ cơ sở tương ứng:

\[
\boxed{A_C=\begin{pmatrix}3&0\\0&2\end{pmatrix}.}
\]

Ma trận chuyển là:

\[
P=P_{E\leftarrow C}
=\begin{pmatrix}1&-1\\0&1\end{pmatrix},
\qquad P^{-1}=\begin{pmatrix}1&1\\0&1\end{pmatrix}.
\]

Kiểm tra công thức:

\[
P^{-1}A_EP
=\begin{pmatrix}3&0\\0&2\end{pmatrix}.
\]

### 6.1. Kiểm tra bằng một vectơ

Với \(v=(2,1)\), đã biết \([v]_C=(3,1)^{\mathsf T}\). Áp dụng T trong C:

\[
[T(v)]_C
=\begin{pmatrix}3&0\\0&2\end{pmatrix}
\begin{pmatrix}3\\1\end{pmatrix}
=\begin{pmatrix}9\\2\end{pmatrix}.
\]

Đổi lại về chuẩn:

\[
[T(v)]_E=P\begin{pmatrix}9\\2\end{pmatrix}
=\begin{pmatrix}7\\2\end{pmatrix}.
\]

Tính trực tiếp cũng cho \(T(2,1)=(7,2)\). Đổi cơ sở làm bảng tác động trở nên chéo nhưng không đổi phép biến đổi thực sự.

## 7. Cơ sở vectơ riêng giải thích sự đơn giản hóa

Một vectơ c khác 0 là vectơ riêng của T với giá trị riêng \(\lambda\) nếu:

\[
T(c)=\lambda c.
\]

Nếu có một cơ sở \(C=(c_1,\ldots,c_n)\) gồm các vectơ riêng, thì:

\[
[T(c_j)]_C=\lambda_je_j,
\]

nên ma trận của T trong C là:

\[
\boxed{A_C=\operatorname{diag}(\lambda_1,\ldots,\lambda_n).}
\]

Ví dụ phần trước dùng hai hướng riêng: một hướng được nhân 3, hướng còn lại được nhân 2. Trong cơ sở ấy, mỗi tọa độ phát triển độc lập khi lặp ánh xạ.

Nhưng không phải mọi ánh xạ đều có một cơ sở vectơ riêng trên trường đang dùng.

Xét:

\[
J=\begin{pmatrix}1&1\\0&1\end{pmatrix}.
\]

Từ \(J(x,y)=\lambda(x,y)\), mọi giá trị riêng chỉ có thể bằng 1, và với \(\lambda=1\), điều kiện buộc y bằng 0. Chỉ có một hướng vectơ riêng độc lập, không đủ làm cơ sở của mặt phẳng. Không có đổi cơ sở nào làm J thành ma trận chéo.

Trường cũng quan trọng. Phép quay 90 độ trên mặt phẳng thực có bình phương bằng \(-I\). Nếu có giá trị riêng thực \(\lambda\), phải có \(\lambda^2=-1\), điều không thể trên \(\mathbb R\). Không nên coi mọi phép đổi cơ sở đều dẫn đến chéo hóa thực.

## 8. Điều gì giữ nguyên khi đổi cơ sở?

Vì cùng ánh xạ đang được biểu diễn, các tính chất nội tại như sau không đổi:

- Tính đơn ánh, toàn ánh và khả nghịch.
- Số chiều hạt nhân và số chiều ảnh.
- Các giá trị riêng trên trường đang xét.
- Các quan hệ hợp và lũy thừa của ánh xạ.

Với \(M=P^{-1}AP\), hai ma trận có cùng hạng vì nhân với ma trận khả nghịch không đổi số chiều ảnh.

Nếu \(Ax=\lambda x\), \(x\ne0\), đặt \(y=P^{-1}x\). Khi đó:

\[
My=P^{-1}APP^{-1}x
=P^{-1}Ax=\lambda y.
\]

Các vectơ riêng được đổi tọa độ, còn giá trị riêng giữ nguyên. Chiều ngược dùng P, nên các giá trị riêng của hai biểu diễn trùng nhau.

Hạt nhân trong tọa độ biến đổi theo:

\[
\boxed{\ker M=P^{-1}(\ker A).}
\]

Các cột mô tả hạt nhân có thể khác, nhưng khi khôi phục vectơ gốc chúng là cùng hạt nhân của T. Ảnh cũng thay tọa độ tương ứng.

### 8.1. Cùng một vài đặc trưng chưa đủ chứng minh đồng dạng

Hai ma trận I và J ở phần trước đều chỉ có giá trị riêng 1, nhưng không đồng dạng. Mọi phép liên hợp của I đều giữ I:

\[
P^{-1}IP=I,
\]

không thể tạo J khác I.

Do đó, cùng hạng hoặc cùng những giá trị riêng chưa đủ kết luận hai bảng là cùng một ánh xạ qua đổi cơ sở. Đồng dạng là một điều kiện cấu trúc mạnh hơn sự trùng vài con số tóm tắt.

## 9. Hình học không đổi, nhưng công thức tọa độ có thể đổi

Một cơ sở bất kỳ không bắt buộc trực chuẩn. Vì vậy, dùng cùng công thức tổng bình phương tọa độ trong mọi cơ sở có thể làm sai độ dài của vectơ gốc.

Giả sử cơ sở cũ là trực chuẩn và:

\[
v=Px_C.
\]

Khi đó:

\[
\|v\|^2=(Px_C)^{\mathsf T}(Px_C)
=x_C^{\mathsf T}P^{\mathsf T}Px_C.
\]

Đặt ma trận Gram:

\[
G=P^{\mathsf T}P.
\]

Tích trong của các vectơ gốc được biểu diễn bằng:

\[
\boxed{\langle v,w\rangle=x_C^{\mathsf T}Gy_C.}
\]

Với cơ sở C của ví dụ:

\[
P=\begin{pmatrix}1&-1\\0&1\end{pmatrix},
\qquad G=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}.
\]

Vectơ v có tọa độ C bằng \((3,1)^{\mathsf T}\), nên:

\[
\|v\|^2=9-6+2=5,
\]

đúng với \(v=(2,1)\). Lấy trực tiếp \(3^2+1^2=10\) sẽ sai vì cơ sở C không trực chuẩn.

Đổi cơ sở không làm thay đổi độ dài hình học đã định của v. Nó thay đổi cách công thức tích trong được ghi trong tọa độ.

### 9.1. Đổi giữa các cơ sở trực chuẩn

Nếu cả hai cơ sở là trực chuẩn trong không gian Euclid thực, P trực giao:

\[
P^{\mathsf T}P=I,
\qquad P^{-1}=P^{\mathsf T}.
\]

Công thức biểu diễn trở thành:

\[
\boxed{A_C=P^{\mathsf T}A_BP.}
\]

Đây là một trường hợp đặc biệt của \(P^{-1}AP\). Không được thay nghịch đảo bằng chuyển vị nếu chưa có điều kiện trực giao.

Một tính chất của bảng hệ số như đối xứng thông thường có thể không được giữ dưới đổi cơ sở tùy ý. Khi đổi giữa cơ sở trực chuẩn, những công thức gắn với tích trong Euclid có hình thức đơn giản hơn.

## 10. Ánh xạ giữa hai không gian khác nhau

Cho:

\[
T:V\to W,
\]

với cơ sở cũ B của V, C của W, và ma trận:

\[
A=[T]_{C\leftarrow B}.
\]

Chọn cơ sở mới B' của V, C' của W. Đặt:

\[
P=P_{B\leftarrow B'},\qquad Q=P_{C\leftarrow C'}.
\]

Ta có:

\[
[v]_B=P[v]_{B'},
\qquad[T(v)]_C=Q[T(v)]_{C'}.
\]

Thay vào phương trình biểu diễn:

\[
Q[T(v)]_{C'}=AP[v]_{B'}.
\]

Suy ra:

\[
\boxed{[T]_{C'\leftarrow B'}=Q^{-1}AP.}
\]

P và Q có thể khác kích thước nếu số chiều miền và đích khác nhau. A có thể là ma trận chữ nhật, nên không thể dùng phép đồng dạng \(P^{-1}AP\) như một công thức chung.

Các hệ quả về hạng vẫn đúng vì cả hai phép chuyển tọa độ đều khả nghịch. Tuy nhiên, đây là đổi cơ sở độc lập ở hai phía, không nhất thiết là đồng dạng của một toán tử trên cùng không gian.

## 11. Ví dụ làm lộ ảnh bằng cơ sở đầu ra phù hợp

Xét:

\[
T:\mathbb R^2\to\mathbb R^3,
\qquad T(x,y)=(x,y,x+y).
\]

Theo cơ sở chuẩn:

\[
A=\begin{pmatrix}1&0\\0&1\\1&1\end{pmatrix}.
\]

Chọn cơ sở mới miền:

\[
B'=((1,1),(1,-1)),
\qquad P=\begin{pmatrix}1&1\\1&-1\end{pmatrix}.
\]

Chọn cơ sở mới đích:

\[
C'=((1,0,1),(0,1,1),(0,0,1)),
\]

với:

\[
Q=\begin{pmatrix}1&0&0\\0&1&0\\1&1&1\end{pmatrix},
\qquad
Q^{-1}=\begin{pmatrix}1&0&0\\0&1&0\\-1&-1&1\end{pmatrix}.
\]

Ma trận mới là:

\[
\boxed{A'=Q^{-1}AP
=\begin{pmatrix}1&1\\1&-1\\0&0\end{pmatrix}.}
\]

Hàng cuối bằng 0 cho biết mọi đầu ra đều có tọa độ mới thứ ba bằng 0. Cơ sở C' được chọn để hai vectơ đầu sinh đúng mặt phẳng ảnh \(z=x+y\).

Với \(v=(2,0)\), tọa độ theo B' là \((1,1)^{\mathsf T}\). Nhân A' cho \((2,0,0)^{\mathsf T}\) theo C'. Khôi phục đầu ra:

\[
2(1,0,1)=(2,0,2),
\]

đúng với T(v). Hàng 0 không có nghĩa mất thêm chiều so với ma trận cũ; nó là biểu diễn rõ hơn của một ảnh hai chiều vốn đã có.

## 12. Lũy thừa và việc dùng một cơ sở thuận tiện

Với \(A_C=P^{-1}A_BP\), lặp phép nhân cho:

\[
\boxed{A_C^k=P^{-1}A_B^kP}
\]

với số nguyên \(k\ge0\). Các cặp P và \(P^{-1}\) ở giữa triệt tiêu trong tích.

Nếu \(A_C=D\) chéo, thì:

\[
A_B^k=PD^kP^{-1},
\qquad
D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k).
\]

Trong ví dụ hai giá trị riêng 3 và 2:

\[
A_E^k=P\begin{pmatrix}3^k&0\\0&2^k\end{pmatrix}P^{-1}.
\]

Đây là lý do đổi cơ sở có thể giúp phân tích động học hoặc nhiều bước lặp của cùng phép biến đổi. Trong cơ sở phù hợp, các thành phần được nhân độc lập.

Nhưng việc tìm cơ sở và chuyển tọa độ cũng có chi phí. Một lần nhân ma trận có thể chưa đáng thực hiện cả quá trình đổi cơ sở; một chuỗi dài các thao tác cùng cấu trúc có thể tận dụng cơ sở mới tốt hơn.

Ngoài ra, khi P gần suy biến, sai số số học trong tọa độ có thể bị khuếch đại. Đơn giản hóa đại số không tự đồng nghĩa cách tính ổn định nhất trên số dấu phẩy động.

## 13. Không cần tạo nghịch đảo tường minh để chuyển tọa độ

Công thức \(x_C=P^{-1}x_B\) mô tả quan hệ toán học. Để tính, có thể giải hệ:

\[
Px_C=x_B.
\]

Nếu phải chuyển nhiều vectơ cùng cơ sở, có thể dùng lại một cách phân tích hoặc cấu trúc của P. Không bắt buộc tính lại toàn bộ một nghịch đảo cho mỗi vectơ.

Tương tự, muốn tìm ma trận mới \(A_C\), từ:

\[
PA_C=A_BP
\]

có thể giải đồng thời các hệ có các cột của \(A_BP\) làm vế phải. Việc trình bày bằng nghịch đảo không quyết định duy nhất cách hiện thực.

Khi P trực giao, nghịch đảo bằng chuyển vị làm phép đổi đơn giản và tránh bài toán giải hệ tổng quát. Nếu cơ sở không trực chuẩn, không được tận dụng đặc điểm này mà không kiểm tra.

Trong một hiện thực phần mềm, dữ liệu tọa độ nên gắn với quy ước cơ sở. Hai mảng có cùng chiều dài vẫn có thể không cộng hoặc ghép được theo ý nghĩa cần thiết nếu chúng đang dùng hai cơ sở khác nhau.

## 14. Quy trình đổi cơ sở có thể kiểm tra

1. **Ghi rõ ánh xạ:** từ V sang V hay từ V sang W khác nhau?
2. **Ghi cơ sở cũ và mới, với thứ tự.**
3. **Lập ma trận chuyển bằng các cột cơ sở mới theo cơ sở cũ.**
4. **Viết phương trình tọa độ:** như \(x_B=Px_C\), không dựa riêng vào tên ma trận.
5. **Kiểm tra khả nghịch:** các vectơ mới phải thật sự là cơ sở.
6. **Suy ra công thức biểu diễn:** \(P^{-1}AP\) khi cùng đổi hai phía của một toán tử; \(Q^{-1}AP\) trong trường hợp tổng quát.
7. **Kiểm tra trên cơ sở hoặc một vectơ dễ tính:** khôi phục đầu ra về cùng tọa độ để so sánh.
8. **Diễn giải điều giữ nguyên:** vectơ và ánh xạ không đổi; cột tọa độ và hệ số có thể đổi.

Kiểm tra một vectơ có thể phát hiện nhầm hướng hoặc sai tính toán, nhưng sự đúng đắn với mọi vectơ đến từ phương trình tọa độ tổng quát. Nếu cần chứng minh hai biểu diễn cùng ánh xạ, kiểm tra ảnh của toàn bộ một cơ sở là đủ.

Không nên thay một bài đổi cơ sở bằng cách thực hiện vài phép biến đổi hàng tùy ý rồi tuyên bố các ma trận đồng dạng. Các phép biến đổi phải có đúng quan hệ hai phía bảo toàn cách biểu diễn của cùng một toán tử.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Không nêu hướng P chuyển tọa độ | Dễ dùng nhầm P và nghịch đảo | Viết \(x_{\text{cũ}}=Px_{\text{mới}}\) hoặc phương trình tương ứng |
| Coi tọa độ đổi là vectơ bị đổi | Nhầm đổi biểu diễn với tác động chủ động | Khôi phục vectơ từ từng cơ sở để kiểm tra |
| Chỉ đổi tọa độ đầu vào mà gọi là ma trận mới của cùng toán tử ở một cơ sở | Đầu ra vẫn đang dùng cơ sở cũ | Xử lý cả hai phía |
| Dùng \(PAP^{-1}\) theo trí nhớ mà không xét hướng | Công thức có thể bị đảo | Suy ra từ phương trình tọa độ đã chọn |
| Dùng \(P^{-1}AP\) cho ma trận chữ nhật | Hai không gian có cơ sở khác kích thước | Dùng công thức tổng quát \(Q^{-1}AP\) |
| Thay nghịch đảo bằng chuyển vị cho mọi cơ sở | Chỉ đúng với ma trận trực giao trong bối cảnh Euclid chuẩn | Kiểm tra \(P^{\mathsf T}P=I\) |
| Coi mọi toán tử đều chéo hóa được | Có thể thiếu cơ sở vectơ riêng | Kiểm tra độc lập của các hướng riêng trên đúng trường |
| Coi cùng giá trị riêng là đủ đồng dạng | Có thể khác cấu trúc vectơ riêng | Kiểm tra quan hệ đồng dạng thực sự |
| Đo độ dài bằng tổng bình phương tọa độ mới không trực chuẩn | Công thức tích trong đã đổi | Dùng ma trận Gram hoặc cơ sở trực chuẩn |
| Coi biểu diễn đơn giản luôn nhanh và ổn định hơn | Chuyển tọa độ có chi phí và sai số | Phân tích cả bước chuyển và cách hiện thực |

## 16. Bài tập tự kiểm tra

### Bài 1: Hướng chuyển tọa độ

Cơ sở mới C của \(\mathbb R^2\) là \(((1,0),(-1,1))\). Với \([v]_C=(4,2)^{\mathsf T}\), tìm tọa độ chuẩn.

**Lời giải:**

\[
[v]_E=\begin{pmatrix}1&-1\\0&1\end{pmatrix}
\begin{pmatrix}4\\2\end{pmatrix}
=\begin{pmatrix}2\\2\end{pmatrix}.
\]

### Bài 2: Ma trận mới của toán tử

Biết \(x_B=Px_C\) và \([T(v)]_B=A_B[v]_B\). Hãy suy ra công thức cho \(A_C\).

**Lời giải:** \(P[T(v)]_C=A_BP[v]_C\), nên \(A_C=P^{-1}A_BP\).

### Bài 3: Phép đồng nhất

Nếu cơ sở đầu vào và đầu ra khác nhau, ma trận biểu diễn phép đồng nhất có cần là I không?

**Lời giải:** Không. Nó là ma trận chuyển tọa độ giữa hai cơ sở. Vectơ được giữ nguyên nhưng cột hệ số thay đổi.

### Bài 4: Bảo toàn hạng

Một toán tử có ma trận hạng 3 theo B. Sau khi đổi sang cơ sở C bằng P khả nghịch, hạng có thể thành 2 không?

**Lời giải:** Không. Nhân trái và phải với ma trận khả nghịch giữ hạng. Hai biểu diễn có cùng số chiều ảnh.

### Bài 5: Cơ sở không trực chuẩn

Với P của ví dụ và tọa độ C bằng \((3,1)^{\mathsf T}\), vì sao không lấy chuẩn vectơ gốc bằng \(\sqrt{10}\)?

**Lời giải:** C không trực chuẩn. Phải dùng \(x_C^{\mathsf T}P^{\mathsf T}Px_C=5\), nên chuẩn vectơ gốc là \(\sqrt5\).

### Bài 6: Hai không gian khác nhau

T có ma trận A từ cơ sở B sang C. Cơ sở mới B', C' thỏa \(x_B=Px_{B'}\), \(y_C=Qy_{C'}\). Ma trận mới là gì?

**Lời giải:** \(A'=Q^{-1}AP\). Chỉ trong trường hợp cùng toán tử và cùng phép đổi cơ sở ở hai phía mới rút gọn thành công thức đồng dạng.

## 17. Các điểm cần ghi nhớ

Đổi cơ sở giữ nguyên vectơ nhưng thay cột tọa độ. Ma trận chuyển được xác định bằng một phương trình có hướng rõ ràng; nghịch đảo thực hiện chiều ngược lại.

Với một toán tử trên cùng không gian và cùng cơ sở ở hai phía, biểu diễn mới là \(P^{-1}AP\). Với miền và đích đổi độc lập, công thức là \(Q^{-1}AP\). Các đặc trưng nội tại như hạng, số chiều hạt nhân và khả nghịch giữ nguyên.

Một cơ sở phù hợp có thể làm cấu trúc ánh xạ dễ thấy và phép tính đơn giản hơn, nhưng không bảo đảm chéo hóa trong mọi trường hợp hoặc giữ nguyên công thức hình học tọa độ. Mỗi phép đổi cần được đọc cùng cơ sở, tích trong và chi phí tính toán của bài toán.