# Ứng dụng phổ và lũy thừa ma trận vào quá trình lặp

Nhiều thuật toán và mô hình tính toán cập nhật một trạng thái bằng cách áp dụng cùng một quy tắc qua nhiều bước. Khi quy tắc là tuyến tính, hành vi sau nhiều bước gắn trực tiếp với lũy thừa ma trận. Các trị riêng cho biết những thành phần nào giảm, tăng hoặc dao động; các vectơ riêng cho biết những thành phần ấy nằm theo hướng nào.

Bài học sử dụng mối liên hệ này để phân tích hội tụ, giải hệ bằng lặp, tìm hướng riêng trội, nghiên cứu đồng thuận và chọn bước cho một thuật toán tối ưu đơn giản. Điểm xuyên suốt là phải phát biểu rõ **đại lượng nào hội tụ, với những trạng thái ban đầu nào và dưới điều kiện nào**.

## 1. Từ một bước cập nhật đến lũy thừa ma trận

Xét trạng thái \(x_k\in\mathbb R^n\) tại bước \(k\), với quy tắc

\[
x_{k+1}=Ax_k,
\qquad A\in\mathbb R^{n\times n}.
\]

Lặp lại công thức:

\[
x_1=Ax_0,\qquad x_2=A^2x_0,\qquad x_3=A^3x_0.
\]

Bằng quy nạp,

\[
\boxed{x_k=A^kx_0,\qquad k\ge0.}
\]

Ở đây \(A^0=I\). Lũy thừa ma trận là phép nhân lặp lại của ma trận, không phải nâng từng phần tử lên lũy thừa.

Có hai câu hỏi khác nhau:

- Với một \(x_0\) cụ thể, dãy \(A^kx_0\) có hội tụ không?
- Với mọi \(x_0\), dãy có cùng một loại hành vi mong muốn không?

Câu hỏi thứ hai mạnh hơn. Một hướng không ổn định có thể không xuất hiện trong một trạng thái ban đầu đặc biệt, nhưng vẫn quyết định việc thuật toán có đáng tin cậy cho mọi đầu vào hay không.

## 2. Các hướng riêng tiến triển độc lập

Giả sử \(A\) có một cơ sở vectơ riêng \(v_1,\ldots,v_n\), với

\[
Av_i=\lambda_i v_i.
\]

Viết trạng thái ban đầu theo cơ sở đó:

\[
x_0=c_1v_1+\cdots+c_nv_n.
\]

Từ tính tuyến tính,

\[
\boxed{x_k=\sum_{i=1}^{n}c_i\lambda_i^kv_i.}
\]

Mỗi thành phần tuân theo một dãy hình học. Với trị riêng thực:

| Điều kiện | Hành vi của thành phần theo vectơ riêng |
|---|---|
| \(0<\lambda<1\) | Giảm về không, không đổi dấu hệ số |
| \(-1<\lambda<0\) | Giảm về không và đổi dấu qua các bước |
| \(\lambda=0\) | Bị triệt tiêu từ bước đầu tiên |
| \(\lambda=1\) | Giữ nguyên hệ số |
| \(\lambda=-1\) | Dao động đổi dấu, thường không có giới hạn |
| \(|\lambda|>1\) | Độ lớn tăng nếu hệ số ban đầu khác không |

Nếu ma trận thực có trị riêng phức, chúng xuất hiện theo cặp liên hợp. Trên không gian con thực tương ứng, có thể xuất hiện chuyển động kết hợp co giãn và quay. Môđun \(|\lambda|\) điều khiển mức co giãn; góc của trị riêng điều khiển phần quay.

Một trị riêng âm không tự có nghĩa là phân kỳ. Ví dụ \(-1/2\) cho dao động có biên độ giảm về không. Điều quyết định sự giảm của thành phần là môđun nhỏ hơn \(1\).

## 3. Chéo hóa làm lũy thừa ma trận dễ phân tích

Nếu

\[
A=PDP^{-1},
\qquad D=\operatorname{diag}(\lambda_1,\ldots,\lambda_n),
\]

thì

\[
A^k=PD^kP^{-1},
\]

với

\[
D^k=\operatorname{diag}(\lambda_1^k,\ldots,\lambda_n^k)
\]

cho \(k\ge1\), còn \(D^0=I\).

Lý do là các thừa số \(P^{-1}P\) ở giữa triệt tiêu khi nhân liên tiếp. Để tìm \(x_k\), ta có thể đọc ba bước:

```mermaid
flowchart LR
    X0["Trạng thái ban đầu x₀"] -->|"P⁻¹"| C["Các hệ số theo cơ sở riêng"]
    C -->|"Dᵏ"| CK["Nhân từng hệ số với λᵢᵏ"]
    CK -->|"P"| XK["Trạng thái xₖ"]
```

Đây là một cách phân tích cấu trúc. Nó không khẳng định rằng phải tạo tường minh \(P^{-1}\) hoặc \(A^k\) trong mọi chương trình. Nếu chỉ cần trạng thái sau một số bước, phép nhân ma trận–vectơ lặp lại, lũy thừa nhanh hoặc những phương pháp khai thác cấu trúc có thể phù hợp hơn tùy bài toán.

## 4. Ví dụ: hai tốc độ giảm trong cùng một hệ

Xét

\[
A=\begin{bmatrix}3/5&1/5\\1/5&3/5\end{bmatrix}.
\]

Hai vectơ riêng là

\[
v_1=(1,1)^T,\qquad \lambda_1=4/5,
\]

\[
v_2=(1,-1)^T,\qquad \lambda_2=2/5.
\]

Với \(x_0=(3,1)^T\), ta có

\[
x_0=2v_1+v_2.
\]

Do đó,

\[
x_k=2\left(\frac45\right)^kv_1+
\left(\frac25\right)^kv_2,
\]

hay

\[
x_k=
\begin{bmatrix}
2(4/5)^k+(2/5)^k\\
2(4/5)^k-(2/5)^k
\end{bmatrix}.
\]

Tại \(k=1\), công thức cho \((2,6/5)^T\), đúng bằng phép nhân trực tiếp \(Ax_0\). Cả hai thành phần đều giảm về không, nhưng thành phần theo \(v_2\) giảm nhanh hơn.

Sau nhiều bước, nếu quan sát hướng của trạng thái thay vì độ lớn, thành phần theo \(v_1\) chiếm ưu thế. Đây là nguồn gốc của ý tưởng dùng phép nhân lặp để tìm một hướng riêng trội.

## 5. Bán kính phổ và tiêu chuẩn hội tụ về không

**Phổ** của ma trận là tập các trị riêng của nó, xét trên \(\mathbb C\) nếu cần. **Bán kính phổ** là

\[
\rho(A)=\max_i|\lambda_i|.
\]

Với ma trận vuông hữu hạn chiều, có tiêu chuẩn quan trọng:

\[
\boxed{A^k\to0\iff\rho(A)<1.}
\]

Tương đương,

\[
\boxed{A^kx_0\to0\text{ với mọi }x_0
\iff\rho(A)<1.}
\]

Nếu \(A\) chéo hóa được, kết quả theo ngay từ việc từng \(\lambda_i^k\) tiến về không. Nếu \(A\) không chéo hóa được, kết luận vẫn đúng, nhưng cần xét thêm các thừa số đa thức xuất hiện trong lũy thừa của những khối Jordan.

Chiều cần có thể hiểu bằng một vectơ riêng: nếu có \(|\lambda|\ge1\), thành phần theo hướng đó không tiến về không. Với trị riêng phức của một ma trận thực, xét không gian con thực tương ứng cũng cho một trạng thái không giảm về không.

Phải giữ lượng từ “với mọi trạng thái ban đầu”. Ví dụ,

\[
A=\operatorname{diag}(2,1/2)
\]

có \(\rho(A)=2>1\), nhưng từ \(x_0=(0,1)^T\), trạng thái vẫn tiến về không. Nếu \(x_0\) có thành phần thứ nhất khác không, thành phần đó tăng theo \(2^k\). Một lần chạy hội tụ không chứng minh mọi lần chạy đều hội tụ.

## 6. Không chéo hóa được: thừa số đa thức vẫn xuất hiện

Xét

\[
J=\begin{bmatrix}a&1\\0&a\end{bmatrix}
=aI+N,
\qquad
N=\begin{bmatrix}0&1\\0&0\end{bmatrix},
\quad N^2=0.
\]

Với \(a\ne0\) và \(k\ge1\), khai triển cho

\[
J^k=a^kI+ka^{k-1}N
=\begin{bmatrix}a^k&ka^{k-1}\\0&a^k\end{bmatrix}.
\]

Như vậy, không chỉ có \(a^k\), mà còn có \(ka^{k-1}\).

- Nếu \(|a|<1\), cả hai đại lượng vẫn tiến về không: tốc độ giảm hình học thắng thừa số đa thức.
- Nếu \(a=1\), phần tử ngoài đường chéo bằng \(k\), nên \(J^k\) tăng dù mọi trị riêng đều bằng \(1\).
- Nếu \(a=0\), ma trận bằng \(N\) và \(N^2=0\), nên trạng thái bị triệt tiêu sau nhiều nhất hai bước.

Các khối lớn hơn tạo các thừa số đa thức bậc cao hơn, nhưng khi mọi trị riêng có môđun nhỏ hơn \(1\), các thành phần vẫn giảm về không. Đây là cơ sở để tiêu chuẩn bán kính phổ áp dụng cả khi thiếu cơ sở vectơ riêng.

## 7. Trường hợp biên ρ(A) = 1 cần xét thêm cấu trúc

Bán kính phổ bằng \(1\) không cho một kết luận duy nhất về \(A^k\).

| Ma trận | Hành vi của lũy thừa |
|---|---|
| \(\operatorname{diag}(1,1/2)\) | Hội tụ đến \(\operatorname{diag}(1,0)\) |
| \(\operatorname{diag}(1,-1)\) | Thành phần thứ hai dao động |
| \(\begin{bmatrix}1&1\\0&1\end{bmatrix}\) | Phần tử ngoài đường chéo tăng theo \(k\) |
| Ma trận quay góc \(90^\circ\) | Chuyển động tuần hoàn, không có giới hạn tổng quát |

Với một ma trận chéo hóa được, nếu trị riêng trên đường tròn đơn vị duy nhất là \(1\), còn mọi trị riêng khác có môđun nhỏ hơn \(1\), lũy thừa hội tụ đến phép chiếu lên không gian riêng ứng với \(1\).

Ở dạng tổng quát hơn, \(A^k\) hội tụ khi các trị riêng khác \(1\) đều có môđun nhỏ hơn \(1\), đồng thời các khối Jordan ứng với \(1\) đều có kích thước \(1\). Điều kiện sau ngăn xuất hiện các thừa số tăng theo \(k\).

Nếu không có trị riêng \(1\) và mọi trị riêng đều có môđun nhỏ hơn \(1\), giới hạn là ma trận không. Nếu có trị riêng \(1\) phù hợp, giới hạn có thể là một phép chiếu khác không. Vì vậy, cần phân biệt hội tụ của \(A^k\) với hội tụ của \(A^k\) về không.

## 8. Hội tụ tiệm cận không có nghĩa là giảm ở mọi bước

Khi \(A\) đối xứng thực, tồn tại phân rã trực giao

\[
A=QDQ^T.
\]

Theo chuẩn Euclid,

\[
\|A\|_2=\max_i|\lambda_i|=\rho(A),
\]

và với \(k\ge1\),

\[
\|A^k\|_2=\rho(A)^k.
\]

Nếu \(\rho(A)<1\), mọi trạng thái đều bị chặn theo một tốc độ giảm hình học ngay từ đầu.

Với một ma trận tổng quát, \(\rho(A)<1\) không kéo theo \(\|A\|_2<1\). Xét

\[
B=\begin{bmatrix}1/2&10\\0&1/2\end{bmatrix}.
\]

Hai trị riêng đều bằng \(1/2\), nên \(B^k\to0\). Tuy nhiên, với \(x_0=(0,1)^T\),

\[
x_1=(10,1/2)^T,
\]

có chuẩn lớn hơn nhiều so với chuẩn ban đầu bằng \(1\). Công thức lũy thừa là

\[
B^k=
\begin{bmatrix}
(1/2)^k&10k(1/2)^{k-1}\\
0&(1/2)^k
\end{bmatrix},\qquad k\ge1.
\]

Sự tăng ban đầu là **tăng trưởng tạm thời**. Nó không mâu thuẫn với hội tụ về không khi \(k\to\infty\).

Nếu \(A=PDP^{-1}\), ta có chặn

\[
\|A^k\|_2\le\|P\|_2\|P^{-1}\|_2\rho(A)^k
=\kappa_2(P)\rho(A)^k,
\qquad k\ge1.
\]

Hệ số \(\kappa_2(P)\) có thể lớn khi cơ sở riêng gần phụ thuộc tuyến tính. Phổ mô tả hành vi tiệm cận, trong khi hình học của cơ sở và cấu trúc không chéo hóa có thể ảnh hưởng mạnh đến giai đoạn đầu.

## 9. Quá trình lặp affine và điểm cố định

Nhiều thuật toán có thêm một vế không đổi:

\[
x_{k+1}=Bx_k+c.
\]

Một điểm cố định \(x_*\) thỏa

\[
x_*=Bx_*+c,
\]

hay

\[
(I-B)x_*=c.
\]

Nếu \(I-B\) khả nghịch, điểm cố định duy nhất là

\[
x_*=(I-B)^{-1}c.
\]

Đặt sai số

\[
e_k=x_k-x_*.
\]

Trừ hai phương trình cập nhật cho nhau:

\[
e_{k+1}=Be_k,
\qquad
\boxed{e_k=B^ke_0.}
\]

Do đó,

\[
\boxed{\rho(B)<1
\implies x_k\to x_*\text{ với mọi }x_0.}
\]

Điều kiện này đồng thời bảo đảm \(I-B\) khả nghịch, vì \(1\) không phải trị riêng của \(B\). Khi yêu cầu mọi trạng thái ban đầu cùng hội tụ về điểm cố định đó, \(\rho(B)<1\) cũng là điều kiện cần.

Chỉ có một điểm cố định duy nhất chưa bảo đảm lặp hội tụ. Ví dụ vô hướng \(x_{k+1}=2x_k+1\) có điểm cố định \(-1\), nhưng sai số được nhân với \(2\) mỗi bước. Chỉ khi bắt đầu đúng tại \(-1\) thì trạng thái giữ nguyên.

Khai triển trực tiếp cũng cho

\[
x_k=B^kx_0+\sum_{j=0}^{k-1}B^jc.
\]

Khi \(\rho(B)<1\), chuỗi ma trận hội tụ và

\[
\sum_{j=0}^{\infty}B^j=(I-B)^{-1}.
\]

Công thức tổng này cho cùng điểm cố định, nhưng phân tích sai số thường là cách ngắn hơn để chứng minh hội tụ.

## 10. Ví dụ affine: giới hạn khác không

Xét

\[
B=\begin{bmatrix}3/5&1/5\\1/5&3/5\end{bmatrix},
\qquad c=\begin{bmatrix}1/5\\1/5\end{bmatrix}.
\]

Ta kiểm tra được \(x_*=(1,1)^T\), vì

\[
Bx_*+c=(4/5,4/5)^T+(1/5,1/5)^T=x_*.
\]

Bán kính phổ bằng \(4/5<1\), nên mọi trạng thái ban đầu đều tiến về \(x_*\).

Nếu \(x_0=(4,2)^T\), sai số ban đầu là

\[
e_0=(3,1)^T=2(1,1)^T+(1,-1)^T.
\]

Theo ví dụ ở mục 4,

\[
x_k=
\begin{bmatrix}
1+2(4/5)^k+(2/5)^k\\
1+2(4/5)^k-(2/5)^k
\end{bmatrix}.
\]

Trạng thái không tiến về không; **sai số so với điểm cố định** mới tiến về không. Việc chuyển từ \(x_k\) sang \(e_k\) làm rõ đối tượng mà tiêu chuẩn phổ áp dụng.

## 11. Ứng dụng vào phương pháp lặp giải hệ tuyến tính

Muốn giải \(Mx=b\), có thể xây dựng một quy tắc lặp có cùng điểm cố định với nghiệm hệ. Điều kiện hội tụ phải được kiểm tra trên **ma trận lặp**, không phải chỉ trên ma trận hệ số \(M\).

Ví dụ, tách

\[
M=D+L+U,
\]

trong đó \(D\) là phần đường chéo, \(L\) là phần tam giác dưới nghiêm ngặt và \(U\) là phần tam giác trên nghiêm ngặt. Ở đây giữ nguyên dấu các phần tử của \(M\) trong \(L,U\).

Nếu các phần tử đường chéo khác không, phép lặp Jacobi là

\[
x_{k+1}=D^{-1}\bigl(b-(L+U)x_k\bigr)
=B_Jx_k+c,
\]

với

\[
B_J=-D^{-1}(L+U),
\qquad c=D^{-1}b.
\]

Jacobi hội tụ về nghiệm từ mọi trạng thái ban đầu khi và chỉ khi

\[
\rho(B_J)<1.
\]

Xét

\[
M=\begin{bmatrix}4&1\\1&3\end{bmatrix},
\qquad
b=\begin{bmatrix}1\\2\end{bmatrix}.
\]

Ma trận lặp là

\[
B_J=\begin{bmatrix}0&-1/4\\-1/3&0\end{bmatrix}.
\]

Đa thức đặc trưng là \(t^2-1/12\), nên hai trị riêng là \(\pm1/\sqrt{12}\). Vì

\[
\rho(B_J)=\frac1{\sqrt{12}}<1,
\]

phép lặp hội tụ đến nghiệm \(x_*=(1/11,7/11)^T\).

Tính khả nghịch của \(M\) chưa đủ để suy ra Jacobi hội tụ. Chẳng hạn, với \(M=\begin{bmatrix}1&2\\2&1\end{bmatrix}\), ma trận hệ số vẫn khả nghịch nhưng \(B_J=\begin{bmatrix}0&-2\\-2&0\end{bmatrix}\) có bán kính phổ bằng \(2\). Một quy tắc lặp có đúng điểm cố định vẫn có thể đẩy sai số ra xa điểm đó.

## 12. Lặp lũy thừa để tìm hướng riêng trội

Giả sử \(A\) có cơ sở vectơ riêng và một trị riêng \(\lambda_1\ne0\) trội tuyệt đối:

\[
|\lambda_1|>|\lambda_2|\ge\cdots\ge|\lambda_n|.
\]

Nếu hệ số \(c_1\) trong \(x_0=\sum_i c_iv_i\) khác không, thì

\[
A^kx_0
=\lambda_1^k\left(c_1v_1+
\sum_{i=2}^{n}c_i\left(\frac{\lambda_i}{\lambda_1}\right)^kv_i\right).
\]

Các tỷ số trong tổng tiến về không. Vì vậy, sau khi bỏ ảnh hưởng độ lớn, trạng thái hướng dần về đường thẳng riêng trội.

Thuật toán thường chuẩn hóa sau mỗi bước để hạn chế tràn hoặc hụt số:

```text
v = một vectơ ban đầu khác không, chuẩn hóa về độ dài 1
lặp:
    y = A v
    nếu y = 0: cần xử lý trạng thái bị triệt tiêu
    v = y / ||y||₂
```

Trong trường hợp đối xứng thực, có thể ước lượng trị riêng bằng thương Rayleigh

\[
\mu=\frac{v^TAv}{v^Tv}.
\]

Tốc độ tiệm cận của sai số hướng thường gắn với tỷ số \(|\lambda_2/\lambda_1|\), dưới các giả thiết vừa nêu. Tỷ số gần \(1\) làm quá trình chậm hơn; khoảng cách lớn hơn giúp tách hướng trội nhanh hơn.

Ví dụ \(A=\operatorname{diag}(3,1)\), \(x_0=(1,1)^T\) cho

\[
A^kx_0=(3^k,1)^T.
\]

Tỷ số thành phần thứ hai so với thứ nhất là \(3^{-k}\), nên hướng chuẩn hóa tiến về trục thứ nhất.

Cần chú ý các trường hợp làm lập luận thất bại:

- Nếu \(c_1=0\), trạng thái ban đầu không chứa hướng trội nên không thể dùng phép nhân chính xác để tạo ra thành phần đó.
- Nếu các trị riêng lớn nhất có cùng môđun, có thể có dao động hoặc không có một hướng giới hạn duy nhất.
- Nếu trị riêng trội thực là âm, vectơ chuẩn hóa có thể đổi dấu qua từng bước; đường thẳng riêng vẫn có thể hội tụ dù chính dãy vectơ không giữ một dấu cố định.

Lặp lũy thừa tìm hướng trội bằng việc cho một thành phần chiếm ưu thế. Nó không đòi \(\rho(A)<1\), vì mục tiêu ở đây là hướng sau chuẩn hóa, không phải trạng thái chưa chuẩn hóa tiến về không.

## 13. Đồng thuận: trị riêng 1 có thể là điều mong muốn

Xét hai giá trị được cập nhật bằng cách lấy trung bình có trọng số:

\[
x_{k+1}=Sx_k,
\qquad
S=\begin{bmatrix}3/4&1/4\\1/4&3/4\end{bmatrix}.
\]

Ma trận có các phần tử không âm và mỗi hàng có tổng bằng \(1\). Vectơ \(\mathbf1=(1,1)^T\) là vectơ riêng với trị riêng \(1\). Hướng bất đồng \((1,-1)^T\) có trị riêng \(1/2\).

Với \(x_0=(4,0)^T=2(1,1)^T+2(1,-1)^T\),

\[
x_k=
\begin{bmatrix}
2+2(1/2)^k\\
2-2(1/2)^k
\end{bmatrix}
\longrightarrow
\begin{bmatrix}2\\2\end{bmatrix}.
\]

Thành phần chung được giữ lại; phần bất đồng bị giảm. Vì vậy, \(\rho(S)=1\) phù hợp với mục tiêu đồng thuận.

Đặt

\[
\Pi=\frac12\begin{bmatrix}1&1\\1&1\end{bmatrix}.
\]

Ta có

\[
S=\Pi+\frac12(I-\Pi),
\qquad
S^k=\Pi+\left(\frac12\right)^k(I-\Pi).
\]

Giới hạn là \(\Pi\), phép chiếu lấy giá trị trung bình của hai thành phần. Nếu đặt sai số bất đồng \(e_k=(I-\Pi)x_k\), thì sai số ấy tiến về không.

Không phải cứ có các hàng tổng bằng \(1\) là mọi giá trị sẽ đồng thuận. Ma trận đổi chỗ \(\begin{bmatrix}0&1\\1&0\end{bmatrix}\) có thêm trị riêng \(-1\), khiến hai giá trị luân phiên đổi chỗ. Ma trận đơn vị giữ nguyên mọi giá trị, cũng không tạo đồng thuận từ dữ liệu bất kỳ.

Trong mô hình nhiều nút, cần xem cấu trúc liên kết và phổ của ma trận cập nhật. Nếu trị riêng \(1\) đơn và mọi trị riêng còn lại có môđun nhỏ hơn \(1\), các thành phần ngoài hướng đồng thuận giảm đi. Với ma trận hàng ngẫu nhiên không đối xứng, giá trị đồng thuận nói chung là một trung bình có trọng số xác định bởi vectơ riêng trái, không mặc nhiên là trung bình cộng.

## 14. Chọn bước trong tối ưu một hàm bậc hai

Xét hàm

\[
f(x)=\frac12x^THx-b^Tx,
\]

với \(H\) đối xứng xác định dương. Nghiệm tối ưu duy nhất \(x_*\) thỏa \(Hx_*=b\). Hạ gradient với bước \(\eta\) cập nhật

\[
x_{k+1}=x_k-\eta(Hx_k-b)
=(I-\eta H)x_k+\eta b.
\]

Sai số tuân theo

\[
e_{k+1}=(I-\eta H)e_k.
\]

Nếu các trị riêng của \(H\) là \(0<\lambda_1\le\cdots\le\lambda_n\), các trị riêng của ma trận lặp là

\[
1-\eta\lambda_i.
\]

Hội tụ từ mọi trạng thái ban đầu đòi hỏi

\[
|1-\eta\lambda_i|<1\quad\text{với mọi }i.
\]

Với \(H\) xác định dương, điều này tương đương

\[
\boxed{0<\eta<\frac{2}{\lambda_{\max}(H)}.}
\]

Ví dụ \(H=\operatorname{diag}(1,4)\):

| Bước \(\eta\) | Trị riêng của \(I-\eta H\) | Hành vi sai số tổng quát |
|---|---|---|
| \(1/4\) | \(3/4,0\) | Hội tụ |
| \(2/5\) | \(3/5,-3/5\) | Hội tụ, một thành phần đổi dấu |
| \(1/2\) | \(1/2,-1\) | Ở biên, có thể dao động không giảm |
| \(3/5\) | \(2/5,-7/5\) | Có hướng tăng độ lớn |

Trong lớp bước cố định này, lựa chọn

\[
\eta_*=
\frac{2}{\lambda_{\min}(H)+\lambda_{\max}(H)}
\]

cân bằng hai đầu của phổ và cho hệ số co tệ nhất

\[
q_*=
\frac{\lambda_{\max}(H)-\lambda_{\min}(H)}
{\lambda_{\max}(H)+\lambda_{\min}(H)}
=\frac{\kappa_2(H)-1}{\kappa_2(H)+1}.
\]

Khi tỷ số giữa trị riêng lớn nhất và nhỏ nhất lớn, \(q_*\) gần \(1\), nên những hướng chậm có thể cần nhiều bước. Phổ không chỉ cho biết hội tụ hay không; nó còn giải thích một nguồn gốc của tốc độ hội tụ.

## 15. Chặn sai số và tiêu chí dừng

Nếu có một chuẩn tương thích sao cho

\[
\|B\|\le q<1,
\]

thì với phép lặp affine,

\[
\|e_k\|\le q^k\|e_0\|.
\]

Khi \(0<q<1\) và biết một chặn của \(\|e_0\|\), có thể ước lượng số bước đủ để đạt một mức sai số yêu cầu. Nhưng không được thay \(q\) bằng \(\rho(B)\) trong cùng công thức với hệ số trước bằng \(1\) cho mọi ma trận; ví dụ tăng trưởng tạm thời ở mục 8 đã cho thấy giới hạn của cách làm đó.

Khi không biết \(x_*\), có thể theo dõi độ thay đổi giữa hai bước. Đặt \(d_k=x_k-x_{k-1}\), với \(k\ge1\). Vì \(d_{k+1}=Bd_k\), dưới giả thiết co ở trên,

\[
\|x_*-x_k\|
\le\sum_{j=1}^{\infty}\|d_{k+j}\|
\le\frac{q}{1-q}\|d_k\|.
\]

Đây là một chặn có điều kiện rõ ràng. Nếu chưa chứng minh được tính co hoặc một chặn tương đương, việc hai bước gần nhau chưa tự chứng minh trạng thái đã gần nghiệm.

Khi giải \(Mx=b\), phần dư

\[
r_k=b-Mx_k
\]

đo mức độ thỏa phương trình. Vì

\[
x_k-x_*=-M^{-1}r_k,
\]

ta có

\[
\|x_k-x_*\|\le\|M^{-1}\|\,\|r_k\|.
\]

Phần dư nhỏ và sai số nghiệm nhỏ là hai đại lượng liên quan nhưng khác nhau; độ nhạy của hệ quyết định mối liên hệ về độ lớn. Tiêu chí dừng nên gắn với đại lượng mà bài toán cần kiểm soát, cùng thang đo của dữ liệu.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi trị riêng nhỏ hơn \(1\) là đủ | Phải xét môđun; \(-2<1\) nhưng gây tăng độ lớn |
| Một lần chạy hội tụ chứng minh thuật toán hội tụ cho mọi đầu vào | Trạng thái cụ thể có thể không chứa hướng không ổn định |
| \(\rho(A)<1\) buộc chuẩn giảm ở từng bước | Có thể có tăng trưởng tạm thời trước khi giảm |
| \(\rho(A)=1\) luôn là phân kỳ | Có thể hội tụ đến phép chiếu, dao động hoặc tăng tùy cấu trúc |
| Có điểm cố định duy nhất thì lặp sẽ đến đó | Cần kiểm tra ma trận lan truyền sai số |
| Hệ affine hội tụ thì trạng thái phải tiến về không | Sai số tiến về không; trạng thái tiến về điểm cố định |
| Ma trận hệ số khả nghịch thì mọi cách lặp giải hệ đều hội tụ | Mỗi quy tắc có ma trận lặp riêng cần được phân tích |
| Không chéo hóa được thì không dùng phổ để phân tích | Có thể xét các khối Jordan và thừa số đa thức |
| Lặp lũy thừa chỉ dùng khi bán kính phổ nhỏ hơn \(1\) | Mục tiêu là hướng trội sau chuẩn hóa, với các điều kiện riêng |
| Hai bước liên tiếp gần nhau luôn nghĩa là gần nghiệm | Cần chặn sai số hoặc tiêu chí phần dư có cơ sở |

## 17. Bài tập tự kiểm tra

### Bài 1: Môđun quyết định việc giảm

Cho \(A=\operatorname{diag}(-1/2,4/5)\), \(x_0=(2,3)^T\). Viết \(x_k\) và xác định giới hạn.

**Lời giải:**

\[
x_k=(2(-1/2)^k,\;3(4/5)^k)^T\to0.
\]

Thành phần đầu đổi dấu, nhưng cả hai môđun trị riêng đều nhỏ hơn \(1\).

### Bài 2: Phân biệt mọi đầu vào với một đầu vào

Cho \(A=\operatorname{diag}(3,1/3)\). Hãy chỉ ra một trạng thái ban đầu tiến về không và một trạng thái không tiến về không.

**Lời giải:** Với \(x_0=(0,1)^T\), \(x_k=(0,3^{-k})^T\to0\). Với \(x_0=(1,0)^T\), \(x_k=(3^k,0)^T\), độ lớn tăng. Vì \(\rho(A)=3\), không có hội tụ về không cho mọi trạng thái.

### Bài 3: Điểm cố định và sai số

Xét \(x_{k+1}=\tfrac34x_k+2\), với \(x_0=0\). Tìm điểm cố định và công thức \(x_k\).

**Lời giải:** Điểm cố định là \(x_*=8\). Sai số \(e_0=-8\), nên \(e_k=-8(3/4)^k\), do đó

\[
x_k=8\bigl(1-(3/4)^k\bigr)\to8.
\]

### Bài 4: Trị riêng bằng 1 chưa đủ để giữ trạng thái bị chặn

Với \(J=\begin{bmatrix}1&1\\0&1\end{bmatrix}\), tìm \(J^k(0,1)^T\).

**Lời giải:** \(J^k=\begin{bmatrix}1&k\\0&1\end{bmatrix}\), nên trạng thái bằng \((k,1)^T\), không bị chặn. Cấu trúc ngoài đường chéo tạo thừa số \(k\).

### Bài 5: Chọn bước cho một hàm bậc hai

Cho \(H=\operatorname{diag}(2,10)\). Hạ gradient bước cố định hội tụ từ mọi trạng thái ban đầu khi \(\eta\) nằm trong khoảng nào? Bước \(\eta=1/5\) có thuộc khoảng đó không?

**Lời giải:** Điều kiện là \(0<\eta<2/10=1/5\). Tại \(\eta=1/5\), trị riêng ứng với \(10\) trở thành \(-1\), nên không bảo đảm hội tụ từ mọi trạng thái. Điểm biên không được tính vào khoảng.

### Bài 6: Phần chung và phần bất đồng

Với \(S=\begin{bmatrix}3/4&1/4\\1/4&3/4\end{bmatrix}\), \(x_0=(5,1)^T\), tìm giới hạn của \(S^kx_0\).

**Lời giải:** \(x_0=3(1,1)^T+2(1,-1)^T\). Thành phần chung giữ nguyên, phần bất đồng nhân với \((1/2)^k\), nên giới hạn là \((3,3)^T\).

### Bài 7: Ước lượng sai số từ hai bước

Một phép lặp có chặn co \(q=1/2\). Tại bước \(k\), biết \(\|x_k-x_{k-1}\|\le10^{-4}\). Chặn sai số hậu nghiệm ở mục 15 cho kết quả gì?

**Lời giải:**

\[
\|x_*-x_k\|\le\frac{1/2}{1-1/2}\,10^{-4}=10^{-4}.
\]

Chặn này dựa vào giả thiết co đã biết, không chỉ dựa vào độ chênh giữa hai bước.

## 18. Những điểm cần ghi nhớ

Quá trình \(x_{k+1}=Ax_k\) được mô tả bởi \(A^k\). Trong cơ sở riêng, mỗi thành phần được nhân với \(\lambda_i^k\); khi không chéo hóa được, có thể xuất hiện thêm thừa số đa thức. Tiêu chuẩn \(\rho(A)<1\) vẫn chính xác cho việc mọi trạng thái tiến về không.

Với lặp affine, cần phân tích sai số quanh điểm cố định. Với đồng thuận, một thành phần trị riêng \(1\) được giữ lại và chỉ phần bất đồng cần giảm. Với lặp lũy thừa, mục tiêu là hướng trội sau chuẩn hóa. Những mục tiêu khác nhau dẫn đến những điều kiện phổ khác nhau.

Phổ giải thích hành vi dài hạn và tốc độ của các thành phần. Để đánh giá một thuật toán cụ thể, cần kết hợp nó với cấu trúc cơ sở, khả năng tăng trưởng tạm thời, sai số tính toán và một tiêu chí dừng gắn với đại lượng cần kiểm soát.