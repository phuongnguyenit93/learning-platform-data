# Ma trận khả nghịch và hệ phương trình

Với một số thực khác 0, phép chia có thể hoàn tác phép nhân. Với ma trận, thao tác tương ứng là nhân với ma trận nghịch đảo, nhưng không phải ma trận nào cũng có nghịch đảo. Tính khả nghịch mô tả khả năng khôi phục duy nhất đầu vào của một phép biến đổi tuyến tính từ đầu ra.

Trong bài toán \(Ax=b\), ý nghĩa quan trọng nhất là: một ma trận vuông khả nghịch cho đúng một nghiệm với mọi vế phải \(b\). Bài học chứng minh mối liên hệ này, trình bày cách tìm nghịch đảo và phân biệt kết luận đại số chính xác với những vấn đề ổn định số khi cài đặt.

## 1. Định nghĩa ma trận nghịch đảo

Cho \(A\in\mathbb R^{n\times n}\), \(n\ge1\). Ma trận \(A\) khả nghịch nếu tồn tại \(B\in\mathbb R^{n\times n}\) sao cho:

\[
AB=BA=I_n.
\]

Khi đó \(B\) là ma trận nghịch đảo của \(A\), ký hiệu \(A^{-1}\). Nếu không tồn tại ma trận như vậy, \(A\) không khả nghịch, còn gọi là suy biến.

Cả hai tích có vai trò: áp dụng \(A\) rồi \(A^{-1}\), hoặc áp dụng \(A^{-1}\) rồi \(A\), đều trả lại đầu vào ban đầu. Nghịch đảo không được định nghĩa bằng cách lấy nghịch đảo của từng phần tử.

Ví dụ ma trận \(1\times1\), \(A=(a)\), có nghịch đảo \((1/a)\) khi \(a\ne0\). Khi có nhiều hàng và cột, việc hoàn tác cần xét toàn bộ sự phối hợp giữa các phần tử.

## 2. Một ví dụ kiểm tra trực tiếp

Xét:

\[
A=\begin{pmatrix}2&1\\1&1\end{pmatrix},
\qquad
B=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}.
\]

Nhân hai ma trận:

\[
AB
=\begin{pmatrix}
2-1&-2+2\\
1-1&-1+2
\end{pmatrix}
=I_2.
\]

Tương tự:

\[
BA
=\begin{pmatrix}
2-1&1-1\\
-2+2&-1+2
\end{pmatrix}
=I_2.
\]

Vậy:

\[
A^{-1}=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}.
\]

Các số âm trong nghịch đảo giúp triệt tiêu các đóng góp chéo. Lấy nghịch đảo riêng từng phần tử của \(A\) sẽ không tạo ra ma trận thỏa hai tích bằng đơn vị.

## 3. Vì sao nghịch đảo là duy nhất?

Giả sử \(B,C\) đều là nghịch đảo của \(A\). Khi đó:

\[
B=BI=B(AC)=(BA)C=IC=C.
\]

Vì vậy một ma trận không thể có hai nghịch đảo khác nhau. Chứng minh chỉ dùng định nghĩa, tính kết hợp và ma trận đơn vị; không cần đổi thứ tự các thừa số.

Đối với ma trận vuông hữu hạn chiều, chỉ cần có nghịch đảo một phía thì ma trận đã khả nghịch và nghịch đảo đó cũng đúng phía còn lại. Chẳng hạn \(BA=I_n\) buộc \(Ax=0\Rightarrow x=BAx=0\), nên \(A\) có hạng đầy đủ và khả nghịch.

Tuy nhiên, cần giữ giả thiết vuông. Với:

\[
P=\begin{pmatrix}1&0\end{pmatrix},
\qquad
Q=\begin{pmatrix}1\\0\end{pmatrix},
\]

ta có \(PQ=I_1\), nhưng:

\[
QP=\begin{pmatrix}1&0\\0&0\end{pmatrix}\ne I_2.
\]

Ma trận chữ nhật có thể có nghịch đảo một phía theo những điều kiện riêng, nhưng không có nghịch đảo hai phía theo định nghĩa thông thường của ma trận khả nghịch ở đây.

## 4. Tính khả nghịch giải quyết hệ \(Ax=b\) như thế nào?

Giả sử \(A\) khả nghịch. Từ:

\[
Ax=b,
\]

nhân bên trái với \(A^{-1}\):

\[
A^{-1}Ax=A^{-1}b
\Rightarrow x=A^{-1}b.
\]

Công thức này cho cả sự tồn tại và tính duy nhất:

- Tồn tại: \(A(A^{-1}b)=b\).
- Duy nhất: bất kỳ nghiệm nào cũng phải bằng \(A^{-1}b\).

Với ví dụ \(A=\begin{pmatrix}2&1\\1&1\end{pmatrix}\), \(b=(5,3)^{\mathsf T}\):

\[
x=A^{-1}b
=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}
\begin{pmatrix}5\\3\end{pmatrix}
=\begin{pmatrix}2\\1\end{pmatrix}.
\]

Thay lại: \(2\cdot2+1=5\), \(2+1=3\).

Vị trí nhân là quan trọng. Với vectơ cột, \(A^{-1}\) được nhân bên trái; biểu thức \(bA^{-1}\) thường không phù hợp kích thước. Không có phép chia ma trận \(b/A\) mặc định tương tự chia hai số thực.

## 5. Các điều kiện tương đương với tính khả nghịch

Với ma trận thực vuông \(A\) cỡ \(n\), các phát biểu sau tương đương:

1. \(A\) khả nghịch.
2. Với mọi \(b\in\mathbb R^n\), hệ \(Ax=b\) có đúng một nghiệm.
3. Hệ thuần nhất \(Ax=0\) chỉ có nghiệm \(x=0\).
4. Các cột của \(A\) độc lập tuyến tính.
5. Các cột của \(A\) sinh toàn bộ \(\mathbb R^n\).
6. \(\operatorname{rank}(A)=n\).
7. Khử hàng đưa \(A\) về \(I_n\), có pivot ở mọi cột và mọi hàng.
8. \(\det(A)\ne0\).

Những điều kiện này mô tả cùng một cấu trúc bằng ngôn ngữ khác nhau: phép hoàn tác, nghiệm, không gian không, các cột, hạng, khử hàng và định thức.

Một số liên hệ trực tiếp:

- \(Ax=0\) là một tổ hợp tuyến tính bằng 0 của các cột. Chỉ có nghiệm 0 đúng khi các cột độc lập.
- Có nghiệm với mọi \(b\) đúng khi các cột sinh toàn bộ không gian đầu ra.
- Với \(n\) cột trong \(\mathbb R^n\), độc lập và sinh toàn bộ đều tương đương với hạng bằng \(n\).
- Nếu hạng bằng \(n\), khử hàng tạo được đơn vị và các phép biến đổi đó xây dựng nghịch đảo.

Giả thiết ma trận vuông nối khả năng biểu diễn mọi đầu ra với tính duy nhất của đầu vào. Đối với một ma trận chữ nhật, hai yêu cầu đó có thể tách rời.

## 6. Điều gì xảy ra khi ma trận vuông suy biến?

Nếu \(A\) vuông nhưng suy biến, tồn tại \(v\ne0\) sao cho \(Av=0\). Nếu \(x_p\) là một nghiệm của \(Ax=b\), thì:

\[
A(x_p+tv)=b
\qquad\text{với mọi }t\in\mathbb R.
\]

Do đó hệ không thể có đúng một nghiệm. Với một vế phải cụ thể, nó hoặc vô nghiệm hoặc có vô hạn nghiệm trên \(\mathbb R\).

Ví dụ:

\[
S=\begin{pmatrix}1&2\\2&4\end{pmatrix}.
\]

Với \(b_1=(3,6)^{\mathsf T}\), hệ chỉ còn điều kiện \(x+2y=3\), có nghiệm:

\[
(x,y)=(3-2t,t),\qquad t\in\mathbb R.
\]

Với \(b_2=(3,7)^{\mathsf T}\), hai hàng yêu cầu đồng thời \(x+2y=3\) và \(2x+4y=7\), dẫn đến mâu thuẫn \(0=1\). Hệ vô nghiệm.

Không khả nghịch không có nghĩa mọi hệ với ma trận đó đều vô nghiệm. Vế phải quyết định nó có nằm trong không gian cột hay không; tính suy biến quyết định rằng nếu có nghiệm thì không thể duy nhất trong trường hợp vuông.

Ngược lại, nếu một hệ vuông có đúng một nghiệm cho một vế phải nào đó, ma trận hệ số đã phải khả nghịch. Nếu có một hướng không gian không khác 0, từ nghiệm đó sẽ tạo được vô hạn nghiệm.

## 7. Tìm nghịch đảo bằng ma trận mở rộng

Ghép \(A\) với ma trận đơn vị:

\[
[A\mid I_n].
\]

Thực hiện các phép biến đổi hàng trên toàn bộ bảng. Nếu đưa khối trái về \(I_n\), khối phải trở thành \(A^{-1}\):

\[
[A\mid I_n]\longrightarrow[I_n\mid A^{-1}].
\]

Để hiểu lý do, gọi \(E\) là tích các ma trận biểu diễn những phép biến đổi hàng. Mỗi phép là khả nghịch, nên \(E\) khả nghịch. Sau biến đổi, khối trái là \(EA\), khối phải là \(EI_n=E\).

Nếu \(EA=I_n\), ta có \(E=A^{-1}\). Cùng một chuỗi thao tác vừa đơn giản hóa \(A\), vừa ghi lại phép hoàn tác của nó.

Nếu hạng \(A\) nhỏ hơn \(n\), không thể đưa khối trái về đơn vị. Việc xuất hiện hàng 0 ở khối trái không được khắc phục bằng cách coi các cột của đơn vị bên phải là hệ số của những ẩn mới.

Một cách đọc khác: tìm \(A^{-1}\) là giải đồng thời \(n\) hệ:

\[
Ax_j=e_j,
\]

trong đó \(e_j\) là cột thứ \(j\) của \(I_n\), và \(x_j\) là cột thứ \(j\) của nghịch đảo.

## 8. Ví dụ khử để tìm nghịch đảo

Với \(A=\begin{pmatrix}2&1\\1&1\end{pmatrix}\), bắt đầu:

\[
\left(\begin{array}{cc|cc}
2&1&1&0\\
1&1&0&1
\end{array}\right).
\]

Đổi hai hàng để có pivot 1:

\[
\left(\begin{array}{cc|cc}
1&1&0&1\\
2&1&1&0
\end{array}\right).
\]

Thực hiện \(R_2\leftarrow R_2-2R_1\):

\[
\left(\begin{array}{cc|cc}
1&1&0&1\\
0&-1&1&-2
\end{array}\right).
\]

Nhân hàng 2 với \(-1\), rồi \(R_1\leftarrow R_1-R_2\):

\[
\left(\begin{array}{cc|cc}
1&0&1&-1\\
0&1&-1&2
\end{array}\right).
\]

Khối phải đúng bằng:

\[
A^{-1}=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}.
\]

Các phép biến đổi phải tác động lên cả hai khối. Nếu chỉ biến đổi \(A\) mà để nguyên khối đơn vị, khối bên phải không còn ghi lại chuỗi thao tác và không cho nghịch đảo.

## 9. Công thức nghịch đảo của ma trận \(2\times2\)

Cho:

\[
A=\begin{pmatrix}a&b\\c&d\end{pmatrix},
\qquad\Delta=ad-bc.
\]

Nếu \(\Delta\ne0\):

\[
\boxed{
A^{-1}=\frac1{ad-bc}
\begin{pmatrix}d&-b\\-c&a\end{pmatrix}.
}
\]

Có thể kiểm tra bằng phép nhân:

\[
\begin{pmatrix}a&b\\c&d\end{pmatrix}
\begin{pmatrix}d&-b\\-c&a\end{pmatrix}
=(ad-bc)I_2,
\]

và tích ngược cũng cho cùng kết quả. Chia cho \(\Delta\) tạo ma trận đơn vị.

Nếu \(\Delta=0\), \(A\) suy biến và công thức không được dùng. Với ví dụ xuyên suốt, \(\Delta=2\cdot1-1\cdot1=1\), nên thu được nghịch đảo đã biết.

Công thức nhỏ gọn hữu ích cho tính tay và lập luận. Nó không có nghĩa nên mở rộng cách tính theo định thức thành một thuật toán tổng quát để giải các hệ rất lớn; phân tích chi phí và ổn định số vẫn cần được xét.

## 10. Các quy tắc nghịch đảo cần giữ đúng thứ tự

Với các ma trận vuông khả nghịch cùng cỡ:

\[
\begin{aligned}
(A^{-1})^{-1}&=A,\\
(AB)^{-1}&=B^{-1}A^{-1},\\
(A^{\mathsf T})^{-1}&=(A^{-1})^{\mathsf T},\\
(\alpha A)^{-1}&=\frac1\alpha A^{-1}\quad(\alpha\ne0).
\end{aligned}
\]

Nghịch đảo một tích đảo thứ tự vì:

\[
(AB)(B^{-1}A^{-1})
=A(BB^{-1})A^{-1}=I,
\]

và tích ngược cũng bằng đơn vị. Đây là hoàn tác hai thao tác theo thứ tự ngược lại.

Không có quy tắc cộng tương tự. Nếu \(A=B=I_n\), thì:

\[
(A+B)^{-1}=\tfrac12I_n,
\]

trong khi \(A^{-1}+B^{-1}=2I_n\). Thậm chí tổng hai ma trận khả nghịch có thể suy biến: \(I_n+(-I_n)=0\).

Khi giải phương trình ma trận:

\[
AX=B\Rightarrow X=A^{-1}B,
\]

\[
XA=B\Rightarrow X=BA^{-1},
\]

nếu các kích thước và tính khả nghịch phù hợp. Phải nhân ở đúng phía để \(A^{-1}A\) hoặc \(AA^{-1}\) đứng cạnh nhau; không được chuyển nghịch đảo qua các ma trận khác tùy ý.

## 11. Ý nghĩa hình học: giữ hay mất thông tin

Ma trận khả nghịch biểu diễn một ánh xạ tuyến tính một-một và phủ toàn bộ \(\mathbb R^n\). Không có hai đầu vào khác nhau cho cùng đầu ra, và không có đầu ra nào bị bỏ sót.

Ví dụ phép co giãn theo các trục:

\[
D=\begin{pmatrix}2&0\\0&3\end{pmatrix}
\]

biến \((x,y)\) thành \((2x,3y)\). Nghịch đảo co lại theo các hệ số \(1/2,1/3\). Hoán vị tọa độ hoặc một phép quay cũng có thể hoàn tác.

Ngược lại:

\[
P=\begin{pmatrix}1&0\\0&0\end{pmatrix}
\]

biến mọi \((x,y)\) thành \((x,0)\). Tọa độ \(y\) bị mất. Từ đầu ra \((x,0)\), không thể biết \(y\) ban đầu; đầu ra có tọa độ thứ hai khác 0 cũng không đạt được.

Hình học này giải thích hai hiện tượng của hệ suy biến: những đầu ra nằm ngoài ảnh cho vô nghiệm, còn những đầu ra đạt được đi kèm nhiều đầu vào do các hướng thông tin bị mất.

## 12. Biết công thức nghiệm không bắt buộc phải dựng nghịch đảo

Công thức \(x=A^{-1}b\) giải thích nghiệm về mặt toán học. Để tính nghiệm, có thể khử trực tiếp trên \([A\mid b]\) mà không tạo toàn bộ \(A^{-1}\).

Với một ma trận khả nghịch, khử đưa hệ về tam giác trên rồi thế ngược. Mã giả dưới đây mô tả ý tưởng trong số học chính xác; các chỉ số chạy từ 0 đến \(n-1\):

```text
SOLVE_SQUARE(A, b):
    yêu cầu A có n hàng, n cột; b có n phần tử
    U = bản sao của A
    c = bản sao của b

    với k từ 0 đến n - 1:
        tìm r >= k sao cho U[r, k] khác 0
        nếu không có r:
            báo "A suy biến; cần phân loại hệ riêng"

        đổi hàng r và k của U
        đổi c[r] và c[k]

        với i từ k + 1 đến n - 1:
            factor = U[i, k] / U[k, k]
            U[i, k] = 0
            với j từ k + 1 đến n - 1:
                U[i, j] = U[i, j] - factor * U[k, j]
            c[i] = c[i] - factor * c[k]

    tạo x có n phần tử
    với i từ n - 1 giảm xuống 0:
        total = tổng U[i, j] * x[j] với j từ i + 1 đến n - 1
        x[i] = (c[i] - total) / U[i, i]

    trả về x
```

Nếu không tìm được pivot trong một cột sau các bước khử trước, ma trận vuông không có hạng đầy đủ. Thông báo đó nói về ma trận; nó chưa kết luận hệ với \(b\) cụ thể là vô nghiệm hay vô hạn nghiệm.

Trong số học dấu phẩy động, chọn pivot khác 0 bất kỳ có thể kém ổn định. Một cách thường dùng là chọn phần tử có trị tuyệt đối lớn nhất trong phần còn lại của cột, đồng thời quản lý ngưỡng, đổi hàng và các giới hạn số học. Mã giả tách logic đại số khỏi những yêu cầu số học đó.

## 13. Tái sử dụng phân tích khi có nhiều vế phải

Nếu cùng \(A\) xuất hiện trong nhiều hệ \(Ax=b^{(j)}\), không cần khử lại từ đầu cho từng vế phải. Có thể giữ một phân tích của \(A\), chẳng hạn:

\[
PA=LU,
\]

trong đó \(P\) biểu diễn các hoán vị hàng, \(L\) tam giác dưới và \(U\) tam giác trên. Với các điều kiện và quy ước phù hợp của phép khử, giải một hệ mới bằng:

\[
Ly=Pb,
\qquad
Ux=y.
\]

Hai bước là thế tiến và thế ngược. Việc nhân \(P\) vào vế phải là cần thiết vì các hàng hệ số đã được đổi trong quá trình phân tích.

Có thể xem phân tích này như một cách lưu phép tác động của \(A^{-1}\) thông qua chuỗi thao tác, thay vì lưu mọi phần tử của nghịch đảo. Nó đủ để áp dụng nghịch đảo lên các vectơ khi cần.

Nếu thật sự cần toàn bộ nghịch đảo, có thể dùng cùng phân tích để giải \(Ax_j=e_j\) cho từng cột. Nhưng nếu chỉ cần nghiệm của một số hệ, dựng thêm một ma trận nghịch đảo tường minh thường tạo thêm công việc và dữ liệu trung gian không cần cho đầu ra mong muốn.

## 14. Chi phí tính toán và cấu trúc dữ liệu

Với ma trận đặc \(n\times n\) và mô hình mỗi phép toán số có chi phí hằng số:

| Công việc theo các thuật toán thông thường | Mức chi phí |
|---|---:|
| Phân tích bằng khử hoặc LU | \(O(n^3)\) phép toán |
| Giải một vế phải khi đã có phân tích tam giác | \(O(n^2)\) phép toán |
| Nhân một nghịch đảo đã lưu với một vectơ | \(O(n^2)\) phép toán |
| Tính toàn bộ nghịch đảo qua nhiều vế phải | \(O(n^3)\) phép toán |
| Lưu một ma trận đặc hoặc nghịch đảo đặc | \(O(n^2)\) giá trị |

Cùng bậc \(O(n^3)\) không có nghĩa cùng lượng công việc thực tế. Tính nghịch đảo giải một bài toán lớn hơn việc chỉ tìm một vectơ nghiệm và có thể cần thêm các hằng số chi phí.

Với ma trận thưa, nghịch đảo có thể đặc dù \(A\) chứa ít phần tử khác không. Khi đó việc dựng nghịch đảo có thể mất lợi thế về lưu trữ. Một phân tích hoặc phương pháp giải khai thác cấu trúc cần được lựa chọn theo bài toán cụ thể.

Nếu ma trận có cấu trúc đặc biệt, các chi phí trên có thể giảm đáng kể. Ma trận đường chéo khả nghịch được giải bằng phép chia từng tọa độ; ma trận tam giác được giải bằng thế, không cần khử đầy đủ.

Các đánh giá trên đếm phép toán số học, không tự mô tả chi phí của số nguyên lớn hay số hữu tỉ chính xác, nơi kích thước biểu diễn số có thể tăng trong quá trình tính.

## 15. Khả nghịch không đồng nghĩa ít nhạy với sai số

Khả nghịch là một tính chất chính xác: có hay không có nghịch đảo. Nó không cho biết nghiệm thay đổi bao nhiêu khi dữ liệu bị thay đổi một chút.

Với một chuẩn vectơ, chuẩn ma trận cảm sinh là:

\[
\|A\|=\sup_{x\ne0}\frac{\|Ax\|}{\|x\|}.
\]

Đối với ma trận khả nghịch, số điều kiện tương ứng là:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|.}
\]

Ta có \(\kappa(A)\ge1\) vì \(1=\|I\|=\|AA^{-1}\|\le\|A\|\|A^{-1}\|\). Giá trị lớn cho thấy có thể có những hướng nhiễu bị khuếch đại mạnh.

Giữ \(A\) cố định, gọi \(Ax=b\), \(A(x+\delta x)=b+\delta b\). Khi đó:

\[
\delta x=A^{-1}\delta b,
\qquad
\|\delta x\|\le\|A^{-1}\|\,\|\delta b\|.
\]

Nếu \(b\ne0\), từ \(\|b\|\le\|A\|\|x\|\), suy ra:

\[
\frac{\|\delta x\|}{\|x\|}
\le\kappa(A)\frac{\|\delta b\|}{\|b\|}.
\]

Đây là cận trong trường hợp xấu nhất cho nhiễu ở vế phải, không nói mọi nhiễu đều đạt mức khuếch đại đó. Nếu cả \(A\) cũng bị nhiễu, cần phân tích thêm ảnh hưởng của \(\delta A\).

Một thuật toán chính xác về logic vẫn có thể cho nghiệm nhạy khi bản thân bài toán có số điều kiện lớn. Cần phân biệt độ nhạy của bài toán với sai số do cách tính.

## 16. Một ví dụ khả nghịch nhưng nhạy

Xét:

\[
A_\delta=\begin{pmatrix}1&1\\1&1+\delta\end{pmatrix},
\qquad\delta\ne0.
\]

Định thức bằng \(\delta\), nên ma trận khả nghịch. Với:

\[
b=\begin{pmatrix}2\\2+\delta\end{pmatrix},
\]

nghiệm là \((1,1)^{\mathsf T}\).

Chỉ thay đổi vế phải thứ hai thêm \(\varepsilon\):

\[
\begin{cases}
x+y=2,\\
x+(1+\delta)y=2+\delta+\varepsilon.
\end{cases}
\]

Lấy phương trình hai trừ phương trình một:

\[
\delta y=\delta+\varepsilon,
\]

nên:

\[
y=1+\frac\varepsilon\delta,
\qquad
x=1-\frac\varepsilon\delta.
\]

Với \(\delta=10^{-8}\), \(\varepsilon=10^{-6}\), nghiệm mới là \((-99,101)\), dù nhiễu tuyệt đối ở vế phải chỉ là \(10^{-6}\).

Trong bài toán chính xác, sự nhạy này tồn tại trước khi dùng máy tính. Các phép đo có nhiễu hoặc làm tròn đầu vào có thể làm nghiệm thay đổi mạnh; việc chỉ kiểm tra định thức khác 0 chưa giải quyết được vấn đề.

## 17. Không dùng độ lớn định thức như một thước đo độ tin cậy chung

Định thức khác 0 đặc trưng tính khả nghịch chính xác của ma trận vuông. Nhưng độ lớn tuyệt đối của định thức phụ thuộc mạnh vào thang đo và số chiều.

Với \(A=\varepsilon I_n\), \(\varepsilon\ne0\):

\[
\det(A)=\varepsilon^n,
\qquad
\kappa_2(A)=1.
\]

Định thức có thể rất nhỏ dù số điều kiện theo chuẩn Euclid bằng 1. Đây là một phép đổi thang đồng đều, không làm méo các hướng tương đối.

Ngược lại, ma trận đường chéo:

\[
D=\begin{pmatrix}10^8&0\\0&10^{-8}\end{pmatrix}
\]

có định thức bằng 1, nhưng:

\[
\kappa_2(D)=10^{16}.
\]

Hai hướng bị co giãn rất khác nhau. Định thức không nhỏ không bảo đảm nghiệm ít nhạy.

Vì vậy không thể dùng một ngưỡng tuyệt đối duy nhất như “\(|\det(A)|<10^{-k}\) thì suy biến” cho mọi bài toán và mọi đơn vị dữ liệu. Khi tính gần đúng, cần xét thang đo, hạng số hoặc các thông tin điều kiện thích hợp.

## 18. Kiểm tra nghiệm và nghịch đảo dự kiến

Nếu tính được nghiệm dự kiến \(\widehat x\), hãy quay về hệ gốc và tính phần dư:

\[
r=b-A\widehat x.
\]

Với nghiệm đúng \(x\), trong số học chính xác:

\[
x-\widehat x=A^{-1}r,
\]

nên:

\[
\|x-\widehat x\|\le\|A^{-1}\|\,\|r\|.
\]

Phần dư nhỏ đo mức thỏa hệ; để chuyển nó thành cận sai số nghiệm cần xét độ lớn tác động của nghịch đảo.

Nếu tính một nghịch đảo dự kiến \(B\), có thể kiểm tra:

\[
E_L=I-BA,\qquad E_R=I-AB.
\]

Trong số học chính xác, cả hai bằng 0 xác nhận \(B=A^{-1}\). Trong tính gần đúng, cần đo phần dư theo chuẩn thích hợp và lưu ý chính các phép nhân kiểm tra cũng có sai số.

Một kết quả toán học hữu ích: nếu biết chắc \(\|I-BA\|<1\) trong một chuẩn cảm sinh, thì \(A\) khả nghịch. Thật vậy, nếu \(Ax=0\), thì \((I-BA)x=x\), nên:

\[
\|x\|\le\|I-BA\|\|x\|.
\]

Vì hệ số nhỏ hơn 1, phải có \(x=0\). Với ma trận vuông, điều kiện \(Ax=0\Rightarrow x=0\) tương đương với tính khả nghịch.

Để dùng điều này như chứng minh được máy xác nhận, phải có một cận đáng tin cho sai số tính phần dư, chứ không chỉ quan sát một giá trị làm tròn có vẻ nhỏ. Việc phân biệt chứng minh chính xác và kiểm tra số gần đúng giúp báo kết quả đúng mức bảo đảm thực tế.

## 19. Ma trận chữ nhật và bài toán giải hệ

Ma trận không vuông không có nghịch đảo hai phía theo định nghĩa thông thường, nhưng hệ \(Ax=b\) vẫn có thể có nghiệm duy nhất cho một số vế phải.

Ví dụ:

\[
A=\begin{pmatrix}1\\0\end{pmatrix}
\in\mathbb R^{2\times1}.
\]

Hệ yêu cầu \(x=b_1\) và \(0=b_2\). Nếu \(b_2=0\), nghiệm duy nhất là \(x=b_1\); nếu \(b_2\ne0\), hệ vô nghiệm. Vì vậy “có nghiệm duy nhất cho vế phải đang xét” chưa suy ra nghịch đảo thông thường khi thiếu giả thiết vuông.

Ngược lại, với \(A=\begin{pmatrix}1&0\end{pmatrix}\), mọi vế phải thực đều đạt được, nhưng ẩn thứ hai tự do. Có nghiệm cho mọi vế phải không đồng nghĩa có nghiệm duy nhất trong trường hợp chữ nhật.

Một số bài toán dùng giả nghịch đảo hoặc bình phương tối thiểu để tìm nghiệm có tiêu chí bổ sung hoặc một phép xấp xỉ khi hệ không nhất quán. Những công cụ đó không làm một hệ vô nghiệm trở thành có nghiệm chính xác; chúng giải một yêu cầu đã được mở rộng hoặc thay đổi rõ ràng.

## 20. Các cấu trúc có thể hoàn tác dễ dàng

### Ma trận đường chéo

Nếu \(D=\operatorname{diag}(d_1,\ldots,d_n)\), nó khả nghịch khi và chỉ khi mọi \(d_i\ne0\). Khi đó:

\[
D^{-1}=\operatorname{diag}(1/d_1,\ldots,1/d_n).
\]

Đây là trường hợp việc lấy nghịch đảo từng phần tử đường chéo có ý nghĩa; các phần tử ngoài đường chéo vẫn bằng 0, không lấy \(1/0\).

### Ma trận hoán vị

Một ma trận hoán vị đổi thứ tự tọa độ. Phép hoán vị ngược hoàn tác nó, và:

\[
P^{-1}=P^{\mathsf T}.
\]

### Ma trận trực giao

Nếu \(Q^{\mathsf T}Q=I_n\), thì \(Q\) trực giao và:

\[
Q^{-1}=Q^{\mathsf T}.
\]

Nó bảo toàn chuẩn Euclid vì:

\[
\|Qx\|_2^2=x^{\mathsf T}Q^{\mathsf T}Qx=\|x\|_2^2.
\]

Đây là một điều kiện đặc biệt làm chuyển vị bằng nghịch đảo. Ma trận đối xứng nói chung không có tính chất đó; chẳng hạn \(\operatorname{diag}(2,3)\) đối xứng nhưng chuyển vị không hoàn tác co giãn.

Nhận ra cấu trúc giúp lựa chọn phép tính phù hợp thay vì áp dụng một thủ tục tổng quát cho mọi ma trận.

## 21. Quy trình phân tích và những nhầm lẫn cần tránh

Khi gặp một hệ tuyến tính và câu hỏi về nghịch đảo, có thể đi theo trình tự:

1. Xác nhận miền số, kích thước và thứ tự ẩn.
2. Nếu ma trận không vuông, dùng hạng và tính nhất quán để phân tích hệ thay vì giả sử có nghịch đảo hai phía.
3. Nếu ma trận vuông, dùng khử, hạng hoặc một tính chất cấu trúc để xét khả nghịch.
4. Nếu suy biến, xét vế phải để phân biệt vô nghiệm và vô hạn nghiệm.
5. Nếu khả nghịch, chọn cách giải phù hợp với số vế phải và cấu trúc ma trận.
6. Với dữ liệu số gần đúng, xét độ nhạy, cách chọn pivot và thang đo.
7. Kiểm tra phần dư trên hệ gốc và diễn giải mức bảo đảm của kết quả.

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Lấy \(1/a_{ij}\) cho từng phần tử sẽ được nghịch đảo | Nghịch đảo phải thỏa tích ma trận bằng đơn vị |
| Ma trận khác 0 thì có thể rút gọn khi nhân | Cần giả thiết đủ mạnh, chẳng hạn khả nghịch |
| Suy biến có nghĩa mọi vế phải đều vô nghiệm | Một số vế phải có thể cho vô hạn nghiệm |
| Hệ vuông có bao nhiêu phương trình thì chắc xác định được bấy nhiêu ẩn | Còn cần các điều kiện độc lập và tương thích |
| \((AB)^{-1}=A^{-1}B^{-1}\) | Thứ tự phải đảo: \(B^{-1}A^{-1}\) |
| Có công thức \(x=A^{-1}b\) thì phải tính \(A^{-1}\) trước | Có thể giải trực tiếp hoặc tái sử dụng phân tích |
| Định thức khác 0 bảo đảm tính toán ít nhạy | Cần xét điều kiện và độ chính xác dữ liệu |
| Chuyển vị luôn bằng nghịch đảo | Chỉ đúng với các cấu trúc đặc biệt như ma trận trực giao |

Các kiểm tra đại số, kiểm tra số học và kiểm tra mô hình có vai trò riêng. Một kết luận đúng ở một lớp không tự thay thế những giả thiết cần có ở các lớp còn lại.

## 22. Bài tập tự kiểm tra

### Bài 1: kiểm tra một nghịch đảo

Với \(A=\begin{pmatrix}2&1\\1&1\end{pmatrix}\), kiểm tra \(B=\begin{pmatrix}1&-1\\-1&2\end{pmatrix}\) bằng hai tích.

**Gợi ý lời giải:** \(AB=BA=I_2\), nên \(B=A^{-1}\). Không cần dựa vào suy đoán từ từng phần tử.

### Bài 2: giải hệ bằng nghịch đảo đã biết

Với ma trận \(A\) ở bài 1, giải \(Ax=(5,3)^{\mathsf T}\).

**Gợi ý lời giải:** \(x=B(5,3)^{\mathsf T}=(2,1)^{\mathsf T}\). Thay lại cho đúng vế phải.

### Bài 3: phân biệt hai vế phải của hệ suy biến

Cho \(S=\begin{pmatrix}1&2\\2&4\end{pmatrix}\). Phân loại nghiệm với \(b_1=(3,6)^{\mathsf T}\), \(b_2=(3,7)^{\mathsf T}\).

**Gợi ý lời giải:** Với \(b_1\), nghiệm là \((3-2t,t)\), \(t\in\mathbb R\). Với \(b_2\), hệ vô nghiệm vì phương trình thứ hai mâu thuẫn với hai lần phương trình thứ nhất.

### Bài 4: hạng và tính khả nghịch

Một ma trận thực \(4\times4\) có hạng 3. Có thể có một vế phải nào làm hệ có đúng một nghiệm không?

**Gợi ý lời giải:** Không. Không gian không có số chiều \(4-3=1\), nên mọi hệ nhất quán có vô hạn nghiệm. Những vế phải khác có thể làm hệ vô nghiệm.

### Bài 5: thứ tự nghịch đảo

Giải phương trình ma trận \(AX=B\) khi \(A\) khả nghịch. Nếu thay bằng \(XA=B\), công thức thay đổi thế nào?

**Gợi ý lời giải:** Lần lượt là \(X=A^{-1}B\) và \(X=BA^{-1}\). Phải nhân vào phía giúp hai thừa số nghịch đảo đứng cạnh nhau.

### Bài 6: tổng hai ma trận khả nghịch

Tổng hai ma trận khả nghịch có luôn khả nghịch không?

**Gợi ý lời giải:** Không. \(I_n\) và \(-I_n\) đều khả nghịch nhưng tổng bằng ma trận không.

### Bài 7: định thức và độ nhạy

Vì sao không thể dùng độ lớn của định thức làm thước đo chung cho độ nhạy của hệ?

**Gợi ý lời giải:** \(\varepsilon I_n\) có định thức rất nhỏ nhưng số điều kiện Euclid bằng 1; \(\operatorname{diag}(10^8,10^{-8})\) có định thức 1 nhưng số điều kiện bằng \(10^{16}\). Đổi thang và co giãn khác nhau theo hướng ảnh hưởng khác nhau đến hai đại lượng.

### Bài 8: hệ có nhiều vế phải

Với cùng \(A\) khả nghịch và 100 vế phải khác nhau, vì sao việc lưu một phân tích LU có thể hữu ích?

**Gợi ý lời giải:** Chi phí phân tích được thực hiện một lần. Mỗi vế phải tiếp theo dùng hoán vị, thế tiến và thế ngược, thay vì khử lại toàn bộ hoặc buộc phải dựng nghịch đảo tường minh.

## 23. Những điểm cần ghi nhớ

Ma trận thực vuông khả nghịch khi và chỉ khi nó có hạng đầy đủ, hệ thuần nhất chỉ có nghiệm 0, và hệ \(Ax=b\) có nghiệm duy nhất với mọi vế phải. Nếu ma trận vuông suy biến, một hệ cụ thể hoặc vô nghiệm hoặc có vô hạn nghiệm trên \(\mathbb R\).

Nghịch đảo có thể tìm bằng khử trên \([A\mid I]\), nhưng giải một hệ không bắt buộc phải dựng toàn bộ nghịch đảo. Các phân tích ma trận giúp tính nghiệm và tái sử dụng công việc cho nhiều vế phải.

Khả nghịch chính xác không bảo đảm nghiệm ít nhạy. Cần phân biệt cấu trúc đại số, số điều kiện, sai số tính toán và phần dư, đồng thời giữ đúng thứ tự nhân khi dùng các công thức nghịch đảo.
