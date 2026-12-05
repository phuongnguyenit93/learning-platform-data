# Giải cùng một truy hồi bằng cây đệ quy, thế và định lý phù hợp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Đọc một truy hồi và xác định số bài toán con, kích thước mỗi bài toán con và công việc ngoài đệ quy.
- Giải cùng một truy hồi bằng cây đệ quy, phép thế và định lý Master.
- Tính chi phí ở từng mức của cây đệ quy và tổng chi phí tại lá.
- Dùng phép thế để chứng minh chặt chẽ cả cận trên lẫn cận dưới.
- Xác định \(a\), \(b\), \(f(n)\) và \(n^{\log_b a}\) khi áp dụng định lý Master.
- Chọn đúng trường hợp của định lý Master và kiểm tra các điều kiện áp dụng.
- So sánh vai trò trực giác, chứng minh và công cụ tính nhanh của ba phương pháp.
- Kiểm tra kết quả bằng cách thay lại vào truy hồi hoặc giải chính xác theo biến đổi.
- Nhận diện các lỗi thường gặp như đếm sai số mức, quên chi phí lá hoặc áp dụng Master cho truy hồi không phù hợp.

## 1. Bài toán thực hành: giải một truy hồi theo ba cách

Xét truy hồi:

\[
\boxed{
T(n)=2T(n/2)+n,\qquad T(1)=d
}
\]

Trong bài này, giả sử \(n\) là lũy thừa của 2 và \(d\geq0\) là hằng số.

Truy hồi mô tả một thuật toán có các đặc điểm:

- Mỗi lời gọi xử lý một đầu vào kích thước \(n\).
- Thuật toán tạo hai bài toán con, mỗi bài có kích thước \(n/2\).
- Ngoài chi phí đệ quy, mỗi lời gọi thực hiện \(n\) đơn vị công việc.
- Khi kích thước bằng 1, thuật toán dừng và tốn chi phí \(d\).

Câu hỏi là: thời gian chạy tăng theo \(n\) như thế nào?

Ta sẽ giải đúng truy hồi này bằng ba phương pháp:

1. **Cây đệ quy:** phân rã công việc theo từng mức để nhìn thấy cấu trúc tổng chi phí.
2. **Phép thế:** dự đoán dạng kết quả rồi chứng minh bằng quy nạp.
3. **Định lý Master:** nhận diện các tham số và áp dụng định lý phù hợp.

Cả ba phương pháp phải dẫn đến cùng kết quả:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Việc giải cùng một truy hồi theo nhiều cách giúp kiểm tra tính đúng đắn của lời giải và hiểu rõ mỗi công cụ cung cấp loại thông tin nào.

## 2. Đọc cấu trúc của truy hồi trước khi giải

Một truy hồi chia để trị thường có dạng:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó:

- \(a\): số bài toán con ở mỗi lời gọi.
- \(n/b\): kích thước mỗi bài toán con.
- \(b>1\): hệ số giảm kích thước.
- \(f(n)\): công việc thực hiện ngoài các lời gọi đệ quy.

Với truy hồi đang xét:

\[
T(n)=2T(n/2)+n,
\]

ta xác định:

| Thành phần | Giá trị | Ý nghĩa |
|---|---:|---|
| \(a\) | 2 | Mỗi lời gọi tạo hai bài toán con |
| \(b\) | 2 | Kích thước mỗi bài toán con bằng một nửa |
| \(f(n)\) | \(n\) | Công việc ngoài đệ quy tại một lời gọi |
| Kích thước cơ sở | 1 | Đệ quy dừng khi còn một phần tử |
| Chi phí cơ sở | \(d\) | Thời gian xử lý một bài toán kích thước 1 |

Không nên nhầm \(a\) với \(b\). \(a\) đếm số bài toán con; \(b\) mô tả mức giảm kích thước của mỗi bài toán con.

Cũng cần phân biệt \(f(n)\) với toàn bộ \(T(n)\). \(f(n)\) chỉ là chi phí ngoài các lời gọi đệ quy, không bao gồm thời gian giải các bài toán con.

## 3. Dự đoán kết quả trước khi chứng minh

Một cách kiểm tra trực giác là tính vài giá trị cho \(n\) nhỏ.

Với \(T(1)=d\):

\[
T(2)=2T(1)+2=2d+2.
\]

\[
T(4)=2T(2)+4=4d+8.
\]

\[
T(8)=2T(4)+8=8d+24.
\]

\[
T(16)=2T(8)+16=16d+64.
\]

Bảng:

| \(n\) | \(T(n)\) |
|---:|---:|
| 1 | \(d\) |
| 2 | \(2d+2\) |
| 4 | \(4d+8\) |
| 8 | \(8d+24\) |
| 16 | \(16d+64\) |

Ta thấy các giá trị có dạng:

\[
T(n)=dn+n\log_2 n.
\]

Đây là một phỏng đoán từ vài trường hợp nhỏ, chưa phải chứng minh. Cần dùng một phương pháp tổng quát để xác nhận.

## 4. Phương pháp 1: cây đệ quy

Cây đệ quy biểu diễn mỗi lời gọi thành một nút. Các lời gọi con là các nút ở tầng tiếp theo. Tại mỗi mức, ta cộng chi phí ngoài đệ quy của tất cả nút ở mức đó.

Với:

\[
T(n)=2T(n/2)+n,
\]

mỗi nút có hai con và kích thước mỗi con bằng một nửa nút cha.

Cấu trúc các mức:

~~~text
Mức 0:                    T(n)
                         /    \
Mức 1:              T(n/2)    T(n/2)
                    /   \      /   \
Mức 2:          T(n/4) T(n/4) T(n/4) T(n/4)
                   ...
Mức i:              2^i nút, mỗi nút cỡ n/2^i
                   ...
Mức k:                n nút cỡ 1
~~~

Ở đây:

\[
k=\log_2 n
\]

vì sau \(k\) lần chia đôi:

\[
\frac{n}{2^k}=1.
\]

## 5. Tính số nút ở mức i

Ở mức 0 có một nút.

Mỗi nút sinh ra hai nút con, nên số nút tăng gấp đôi sau mỗi mức:

| Mức \(i\) | Số nút |
|---:|---:|
| 0 | \(1=2^0\) |
| 1 | \(2=2^1\) |
| 2 | \(4=2^2\) |
| 3 | \(8=2^3\) |
| \(i\) | \(2^i\) |

Vì vậy, mức \(i\) có:

\[
\boxed{N_i=2^i}
\]

nút.

Mỗi nút ở mức \(i\) xử lý bài toán có kích thước:

\[
\boxed{s_i=\frac{n}{2^i}.}
\]

Hai biểu thức này cần được xác định riêng. Một biểu thức đếm số nút, biểu thức còn lại mô tả kích thước mỗi nút.

## 6. Chi phí tại một mức

Chi phí ngoài đệ quy của một nút kích thước \(s\) là \(f(s)=s\).

Ở mức \(i\), mỗi nút có chi phí:

\[
f(s_i)=\frac{n}{2^i}.
\]

Có \(2^i\) nút, nên tổng chi phí của mức \(i\) là:

\[
\begin{aligned}
C_i
&=2^i\cdot\frac{n}{2^i}\\
&=n.
\end{aligned}
\]

Do đó:

\[
\boxed{C_i=n}
\]

cho mọi mức chưa phải mức lá.

Điểm đáng chú ý là số nút tăng gấp đôi nhưng chi phí mỗi nút giảm một nửa. Hai yếu tố triệt tiêu nhau, làm tổng chi phí mỗi mức giữ nguyên bằng \(n\).

Đây là dấu hiệu quan trọng của truy hồi cân bằng: công việc tại mỗi mức có cùng bậc tăng trưởng.

## 7. Đếm số mức và tổng chi phí bên trong

Cây bắt đầu ở mức 0. Sau mỗi mức, kích thước bài toán giảm một nửa.

Ta dừng khi:

\[
\frac{n}{2^k}=1
\quad\Longrightarrow\quad
k=\log_2 n.
\]

Các mức có công việc ngoài đệ quy là:

\[
0,1,\ldots,k-1.
\]

Vì vậy có đúng \(k=\log_2 n\) mức bên trong.

Mỗi mức tốn \(n\), nên tổng chi phí ngoài đệ quy là:

\[
\begin{aligned}
C_{\text{internal}}
&=\sum_{i=0}^{k-1}n\\
&=nk\\
&=n\log_2 n.
\end{aligned}
\]

Cần chú ý: số mức bên trong là \(\log_2 n\), còn số mức nếu tính cả lá là \(\log_2 n+1\). Nhầm hai cách đếm này có thể tạo sai số trong công thức chính xác, dù đôi khi không đổi kết quả tiệm cận.

## 8. Chi phí tại các lá

Ở mức \(k=\log_2 n\), kích thước mỗi bài toán là:

\[
\frac{n}{2^k}=1.
\]

Số nút lá:

\[
2^k=2^{\log_2 n}=n.
\]

Mỗi lá tốn \(T(1)=d\), nên tổng chi phí lá là:

\[
\boxed{
C_{\text{leaf}}=dn.
}
\]

Không được bỏ qua chi phí lá nếu muốn tính công thức chính xác. Trong phân tích tiệm cận, khi \(d\) là hằng số, chi phí lá có bậc \(\Theta(n)\), thấp hơn \(\Theta(n\log n)\).

## 9. Cộng toàn bộ cây đệ quy

Tổng thời gian là tổng chi phí của các mức bên trong và các lá:

\[
\begin{aligned}
T(n)
&=C_{\text{internal}}+C_{\text{leaf}}\\
&=n\log_2 n+dn.
\end{aligned}
\]

Do đó:

\[
\boxed{
T(n)=n\log_2 n+dn.
}
\]

Với \(d\) là hằng số không âm, số hạng \(n\log n\) chi phối khi \(n\) đủ lớn:

\[
\boxed{
T(n)=\Theta(n\log n).
}
\]

Cây đệ quy không chỉ cho kết quả. Nó còn giải thích nguồn gốc của hai thành phần:

- \(n\log n\): tổng công việc ở các mức bên trong.
- \(dn\): tổng chi phí xử lý các bài toán cơ sở.

## 10. Phương pháp 2: phép thế

Phương pháp thế (substitution method) thường bắt đầu bằng một dự đoán về dạng nghiệm, sau đó dùng quy nạp để chứng minh.

Tên gọi “phép thế” xuất phát từ việc thay giả thiết quy nạp vào vế phải của truy hồi.

Với truy hồi:

\[
T(n)=2T(n/2)+n,
\]

ta dự đoán:

\[
T(n)=\Theta(n\log n).
\]

Để chứng minh ký hiệu \(\Theta\), cần chứng minh cả hai phía:

\[
T(n)=O(n\log n)
\]

và:

\[
T(n)=\Omega(n\log n).
\]

Một cận trên riêng lẻ chưa đủ để kết luận \(\Theta\). Tương tự, một cận dưới riêng lẻ cũng chưa đủ.

## 11. Chứng minh cận trên bằng quy nạp

Ta muốn chứng minh tồn tại hằng số \(C>0\) sao cho:

\[
T(n)\leq Cn\log_2 n
\]

với mọi lũy thừa của 2 đủ lớn.

Vì \(\log_2 1=0\), dạng cận này không tiện để dùng trực tiếp tại \(n=1\). Ta có thể chọn \(n=2\) làm trường hợp cơ sở và chứng minh cho \(n\geq2\).

### Bước 1: trường hợp cơ sở

Từ truy hồi:

\[
T(2)=2d+2.
\]

Ta cần:

\[
2d+2\leq C\cdot2\log_2 2=2C.
\]

Điều này đúng nếu:

\[
C\geq d+1.
\]

### Bước 2: giả thiết quy nạp

Giả sử với kích thước \(n/2\):

\[
T(n/2)\leq C\frac n2\log_2(n/2).
\]

### Bước 3: thế vào truy hồi

Ta có:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\leq2\left(C\frac n2\log_2(n/2)\right)+n\\
&=Cn\log_2(n/2)+n.
\end{aligned}
\]

Vì:

\[
\log_2(n/2)=\log_2 n-1,
\]

nên:

\[
\begin{aligned}
T(n)
&\leq Cn(\log_2 n-1)+n\\
&=Cn\log_2 n-(C-1)n.
\end{aligned}
\]

Nếu \(C\geq1\), ta được:

\[
T(n)\leq Cn\log_2 n.
\]

Chọn \(C\geq\max(1,d+1)\) để đồng thời thỏa trường hợp cơ sở và bước quy nạp.

Suy ra:

\[
\boxed{T(n)=O(n\log n).}
\]

## 12. Chứng minh cận dưới bằng quy nạp

Bây giờ cần chứng minh tồn tại \(c>0\) sao cho:

\[
T(n)\geq cn\log_2 n.
\]

Ta có thể chọn \(c=1\) trong truy hồi này vì \(d\geq0\).

### Bước 1: trường hợp cơ sở

Với \(n=2\):

\[
T(2)=2d+2\geq2.
\]

Mặt khác:

\[
2\log_2 2=2.
\]

Vậy:

\[
T(2)\geq2\log_2 2.
\]

### Bước 2: giả thiết quy nạp

Giả sử:

\[
T(n/2)\geq\frac n2\log_2(n/2).
\]

### Bước 3: thế vào truy hồi

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\geq2\left(\frac n2\log_2(n/2)\right)+n\\
&=n(\log_2 n-1)+n\\
&=n\log_2 n.
\end{aligned}
\]

Do đó:

\[
\boxed{T(n)=\Omega(n\log n).}
\]

Kết hợp hai phía:

\[
T(n)=O(n\log n)
\quad\text{và}\quad
T(n)=\Omega(n\log n),
\]

suy ra:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

## 13. Vì sao phải chứng minh cả hai phía?

Ký hiệu tiệm cận mô tả quan hệ chặn giữa hai hàm.

- \(O(g(n))\): có một hằng số chặn trên đủ lớn.
- \(\Omega(g(n))\): có một hằng số chặn dưới dương.
- \(\Theta(g(n))\): đồng thời có cả cận trên và cận dưới.

Với bài toán này, chỉ chứng minh:

\[
T(n)\leq Cn\log n
\]

mới cho biết thuật toán không tăng nhanh hơn một hằng số nhân với \(n\log n\). Nó chưa loại trừ khả năng thời gian thực tế chỉ là \(\Theta(n)\).

Cận dưới:

\[
T(n)\geq cn\log n
\]

loại trừ khả năng tăng trưởng thấp hơn bậc \(n\log n\).

Khi ghép hai cận, ta xác định được bậc tăng trưởng chính xác đến hằng số nhân.

## 14. Phép thế khi dự đoán chưa đủ chặt

Một lỗi thường gặp là chọn dạng giả thiết quy nạp quá yếu hoặc quá chặt.

Ví dụ, nếu chỉ thử chứng minh:

\[
T(n)\leq Cn\log n+D,
\]

thì phần hằng số \(D\) có thể làm bước quy nạp khó xử lý hoặc không cần thiết.

Ngược lại, nếu đoán:

\[
T(n)\leq Cn
\]

thì thay vào truy hồi:

\[
T(n)\leq2C(n/2)+n=(C+1)n.
\]

Ta không thu được lại \(Cn\) với cùng \(C\). Điều này phản ánh dự đoán tuyến tính không phù hợp.

Nếu bước quy nạp không đóng được, hãy kiểm tra:

- Dự đoán bậc tăng trưởng có đúng không?
- Trường hợp cơ sở có được chọn hợp lý không?
- Có cần thêm một số hạng phụ để hấp thụ phần dư không?
- Hằng số trong giả thiết có đủ lớn không?
- Có đang dùng cận yếu hơn mức cần thiết không?

Phép thế là phương pháp chứng minh, không phải quy tắc thay đại số máy móc.

## 15. Phương pháp 3: định lý Master

Định lý Master cung cấp một cách phân loại nhanh cho một họ truy hồi chia để trị.

Dạng chuẩn:

\[
\boxed{
T(n)=aT(n/b)+f(n)
}
\]

với \(a\geq1\), \(b>1\), và các điều kiện chính quy tương ứng của phiên bản định lý được sử dụng.

Đại lượng so sánh trung tâm là:

\[
\boxed{
n^{\log_b a}.
}
\]

Đây là quy mô tổng hợp của các bài toán con ở mức lá.

Ta so sánh \(f(n)\), tức công việc ngoài đệ quy tại một nút, với \(n^{\log_b a}\).

Ba trường hợp cổ điển có thể phát biểu chính xác hơn như sau, với \(\varepsilon>0\) là hằng số:

1. Nếu \(f(n)=O(n^{\log_b a-\varepsilon})\), thì \(T(n)=\Theta(n^{\log_b a})\): chi phí tổng hợp ở các lá chi phối.
2. Nếu \(f(n)=\Theta(n^{\log_b a}\log^k n)\) với \(k\geq0\), thì \(T(n)=\Theta(n^{\log_b a}\log^{k+1}n)\): các mức đóng góp cân bằng theo dạng logarit.
3. Nếu \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) và thỏa điều kiện chính quy \(a f(n/b)\leq c f(n)\) với một hằng số \(c<1\) khi \(n\) đủ lớn, thì \(T(n)=\Theta(f(n))\): chi phí ngoài đệ quy ở các mức trên chi phối.

Các phiên bản mở rộng của định lý có thể bao phủ thêm những dạng logarit hoặc hàm \(f(n)\) phức tạp hơn. Luôn kiểm tra đúng phiên bản đang áp dụng.

## 16. Xác định tham số Master cho truy hồi đang xét

Ta có:

\[
T(n)=2T(n/2)+n.
\]

So với dạng chuẩn:

\[
T(n)=aT(n/b)+f(n),
\]

ta nhận được:

\[
a=2,\qquad b=2,\qquad f(n)=n.
\]

Tính số hạng chuẩn:

\[
n^{\log_b a}
=
n^{\log_2 2}
=
n.
\]

Do đó:

\[
f(n)=n=\Theta(n^{\log_b a}).
\]

Hai đại lượng có cùng bậc.

Ta đang ở trường hợp 2 của định lý Master với \(k=0\), vì:

\[
f(n)=\Theta(n^{\log_b a}\log^0 n).
\]

Kết quả:

\[
\begin{aligned}
T(n)
&=\Theta(n^{\log_b a}\log^{k+1}n)\\
&=\Theta(n^1\log n).
\end{aligned}
\]

Vậy:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

## 17. Hiểu trực giác của trường hợp 2

Trong truy hồi này:

\[
a=2,\quad b=2.
\]

Số nút ở mức \(i\) là \(2^i\). Kích thước mỗi nút là \(n/2^i\). Chi phí tại một nút là tỷ lệ với kích thước.

Tổng chi phí ở mức \(i\):

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Vì mỗi mức có tổng chi phí cùng bậc \(n\), và có \(\Theta(\log n)\) mức, tổng công việc là:

\[
\Theta(n)\cdot\Theta(\log n)
=
\Theta(n\log n).
\]

Đó là trực giác của trường hợp cân bằng: không một mức riêng lẻ chi phối hoàn toàn; nhiều mức đều đóng góp đáng kể.

Định lý Master tóm tắt kết luận mà cây đệ quy đã cho thấy bằng cách cộng chi phí từng mức.

## 18. Ba phương pháp cho cùng một kết quả

| Phương pháp | Thao tác chính | Kết quả | Điểm mạnh |
|---|---|---|---|
| Cây đệ quy | Đếm nút và cộng chi phí theo mức | \(n\log n+dn\) | Thấy rõ nguồn gốc chi phí |
| Phép thế | Đoán cận rồi chứng minh quy nạp | \(\Theta(n\log n)\) | Chứng minh cận trên và dưới |
| Master | So sánh \(f(n)\) với \(n^{\log_b a}\) | \(\Theta(n\log n)\) | Nhanh, có hệ thống cho dạng chuẩn |

Ba phương pháp không cạnh tranh với nhau. Chúng bổ sung cho nhau:

- Dùng cây để hiểu cấu trúc và dự đoán.
- Dùng phép thế để chứng minh kết quả.
- Dùng Master để phân loại nhanh khi truy hồi thỏa điều kiện.

Nếu ba phương pháp cho kết quả khác nhau, cần kiểm tra lại việc đếm mức, số hạng \(f(n)\), điều kiện cơ sở hoặc điều kiện áp dụng định lý.

## 19. Kiểm tra bằng cách giải chính xác theo biến đổi

Ngoài ba phương pháp chính, ta có thể kiểm tra truy hồi bằng cách đổi biến.

Đặt:

\[
n=2^k
\]

và:

\[
S(k)=T(2^k).
\]

Truy hồi trở thành:

\[
S(k)=2S(k-1)+2^k.
\]

Chia hai vế cho \(2^k\):

\[
\frac{S(k)}{2^k}
=
\frac{S(k-1)}{2^{k-1}}+1.
\]

Đặt:

\[
U(k)=\frac{S(k)}{2^k}.
\]

Ta được:

\[
U(k)=U(k-1)+1.
\]

Với \(U(0)=T(1)=d\):

\[
U(k)=d+k.
\]

Thay lại:

\[
S(k)=2^k(d+k).
\]

Vì \(2^k=n\) và \(k=\log_2 n\):

\[
\boxed{
T(n)=n(d+\log_2 n).
}
\]

Kết quả khớp với tổng chi phí từ cây đệ quy. Đây là một phép kiểm tra đại số bổ sung, đặc biệt hữu ích khi truy hồi có thể chuẩn hóa bằng phép đổi biến.

## 20. Ví dụ thay đổi một số hạng để chọn trường hợp Master

Để hiểu vì sao phải chọn đúng trường hợp, so sánh ba truy hồi có cùng hai bài toán con:

### Trường hợp A

\[
T(n)=2T(n/2)+1.
\]

Ta có \(f(n)=\Theta(1)\), nhỏ hơn \(n^{\log_2 2}=n\) một bậc đa thức.

Kết quả theo trường hợp 1:

\[
T(n)=\Theta(n).
\]

### Trường hợp B

\[
T(n)=2T(n/2)+n.
\]

Ta có \(f(n)=\Theta(n)\), cùng bậc với \(n^{\log_2 2}=n\).

Kết quả theo trường hợp 2:

\[
T(n)=\Theta(n\log n).
\]

### Trường hợp C

\[
T(n)=2T(n/2)+n^2.
\]

Ta có \(f(n)=n^2\), lớn hơn \(n\) một bậc đa thức. Điều kiện chính quy thỏa vì:

\[
2f(n/2)=2(n/2)^2=\frac12n^2.
\]

Có thể chọn \(c=1/2<1\), nên trường hợp 3 áp dụng:

\[
T(n)=\Theta(n^2).
\]

Bảng tổng hợp:

| Truy hồi | So sánh với \(n^{\log_b a}=n\) | Kết quả |
|---|---|---|
| \(2T(n/2)+1\) | \(f(n)\) nhỏ hơn | \(\Theta(n)\) |
| \(2T(n/2)+n\) | Cùng bậc | \(\Theta(n\log n)\) |
| \(2T(n/2)+n^2\) | \(f(n)\) lớn hơn, chính quy | \(\Theta(n^2)\) |

Chỉ thay đổi công việc ngoài đệ quy đã làm tổng thời gian thay đổi từ tuyến tính sang \(n\log n\) rồi sang bậc hai.

## 21. Khi nào định lý Master không áp dụng trực tiếp?

Định lý Master cơ bản chỉ áp dụng cho dạng:

\[
T(n)=aT(n/b)+f(n)
\]

với số lượng bài toán con và tỷ lệ giảm kích thước cố định theo mô hình chuẩn.

Một số dạng không phù hợp trực tiếp:

### Kích thước bài toán con không bằng nhau

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Hai kích thước con khác nhau. Có thể dùng cây đệ quy, định lý Akra–Bazzi hoặc phương pháp khác tùy điều kiện.

### Số bài toán con thay đổi theo n

\[
T(n)=\lceil\log n\rceil T(n/2)+n.
\]

Hệ số số bài toán con không còn là hằng số.

### Có nhiều truy hồi với các mức giảm khác nhau

\[
T(n)=T(n/2)+T(n/4)+n.
\]

Không khớp dạng một \(a\) và một \(b\) duy nhất.

### Hàm ngoài đệ quy không đều

Nếu \(f(n)\) dao động mạnh hoặc có các khoảng tăng giảm không thỏa điều kiện của phiên bản Master, không nên ép nó vào một trường hợp.

Trong các tình huống này, cây đệ quy, phép thế, Akra–Bazzi, truy hồi tuyến tính hoặc phương pháp tổng khác có thể phù hợp hơn.

## 22. Điều kiện chính quy không phải lúc nào cũng cần

Trong phiên bản Master cổ điển:

- Trường hợp 1 yêu cầu \(f(n)=O(n^{\log_b a-\varepsilon})\) với một \(\varepsilon>0\).
- Trường hợp 2 yêu cầu \(f(n)=\Theta(n^{\log_b a}\log^k n)\) với \(k\geq0\).
- Trường hợp 3 yêu cầu \(f(n)=\Omega(n^{\log_b a+\varepsilon})\) với một \(\varepsilon>0\), đồng thời thỏa điều kiện chính quy.

Điều kiện chính quy thường có dạng:

\[
a f(n/b)\leq c f(n)
\]

với một hằng số \(c<1\), cho \(n\) đủ lớn.

Với truy hồi đang xét, ta dùng trường hợp 2. Không cần chứng minh điều kiện chính quy của trường hợp 3.

Một lỗi phổ biến là cố kiểm tra điều kiện chính quy cho mọi truy hồi, rồi kết luận sai rằng trường hợp 2 không áp dụng khi điều kiện đó không đúng. Hãy kiểm tra đúng điều kiện của trường hợp đang dùng.

## 23. Xử lý sàn, trần và kích thước không phải lũy thừa của 2

Trong thuật toán thực tế, kích thước bài toán con có thể là:

\[
\lfloor n/2\rfloor
\quad\text{hoặc}\quad
\lceil n/2\rceil.
\]

Truy hồi có thể được viết:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+n.
\]

Cây không còn có mọi lá ở cùng độ sâu tuyệt đối, nhưng chiều cao vẫn là \(\Theta(\log n)\). Tổng công việc ở mỗi mức vẫn có thể được chặn bởi \(\Theta(n)\) nếu các kích thước con phân hoạch tổng kích thước cha và chi phí ngoài đệ quy tuyến tính.

Vì vậy kết quả vẫn là:

\[
T(n)=\Theta(n\log n)
\]

trong mô hình chuẩn này.

Giả sử \(n\) là lũy thừa của 2 giúp phép tính dễ trình bày và cho công thức chính xác. Với sàn và trần, thường cần dùng bất đẳng thức để chứng minh cận tiệm cận.

## 24. Đọc cây đệ quy theo tổng kích thước

Một cách tổng quát để tính chi phí mức là:

\[
C_i=(\text{số nút ở mức }i)
\times
(\text{chi phí mỗi nút ở mức }i).
\]

Không được chỉ đếm số nút mà quên chi phí mỗi nút.

Với truy hồi đang xét:

\[
C_i=2^i\cdot f(n/2^i).
\]

Vì \(f(x)=x\):

\[
C_i=2^i\cdot\frac{n}{2^i}=n.
\]

Với một truy hồi khác, \(C_i\) có thể:

- Tăng theo mức.
- Giảm theo mức.
- Giữ nguyên theo mức.

Đặc điểm này giúp dự đoán mức nào chi phối:

- Nếu chi phí mức tăng về phía lá, các mức dưới có thể chi phối.
- Nếu chi phí mức giảm về phía lá, mức trên có thể chi phối.
- Nếu chi phí mức gần như không đổi, số mức thường tạo thêm hệ số \(\log n\).

Đây là trực giác đứng sau ba trường hợp cơ bản của Master.

## 25. Quy trình giải một truy hồi mới bằng ba phương pháp

Có thể dùng trình tự sau:

1. Ghi chính xác truy hồi và điều kiện cơ sở.
2. Xác định miền \(n\), chẳng hạn \(n=2^k\), hoặc xử lý sàn và trần.
3. Xác định số bài toán con và kích thước mỗi bài toán con.
4. Vẽ vài mức đầu của cây đệ quy.
5. Tìm số nút ở mức \(i\).
6. Tính kích thước và chi phí mỗi nút.
7. Cộng chi phí theo mức và xác định chiều cao cây.
8. Tính chi phí lá.
9. Dự đoán dạng nghiệm.
10. Dùng phép thế chứng minh cận trên.
11. Dùng phép thế chứng minh cận dưới.
12. Đối chiếu với trường hợp Master nếu truy hồi phù hợp.
13. Kiểm tra điều kiện của trường hợp được chọn.
14. Thay kết quả vào truy hồi hoặc dùng đổi biến để kiểm tra.
15. Ghi rõ giả thiết và kết luận bằng ký hiệu \(O\), \(\Omega\) hoặc \(\Theta\).

Không phải bài nào cũng cần viết cả ba lời giải đầy đủ trong báo cáo cuối. Nhưng khi học hoặc kiểm tra một lời giải mới, làm đủ ba cách giúp phát hiện lỗi và xây dựng trực giác.

## 26. Pseudocode mô phỏng cây đệ quy

Có thể mô phỏng cấu trúc truy hồi bằng cách cộng công việc ở từng nút.

~~~text
totalWork(n):
    if n == 1:
        return d

    return n
           + totalWork(n / 2)
           + totalWork(n / 2)
~~~

Pseudocode này mô tả trực tiếp truy hồi. Nếu triển khai đệ quy thật, nó tạo đúng cây có \(2T(n/2)\) lời gọi.

Để chỉ tính tổng chi phí theo mức, có thể dùng:

~~~text
levelCosts(n):
    level = 0
    while n / 2^level > 1:
        nodes = 2^level
        subproblemSize = n / 2^level
        costPerNode = subproblemSize
        levelCost = nodes * costPerNode

        report(level, nodes, subproblemSize, levelCost)
        level = level + 1

    leaves = n
    leafCost = leaves * d
    report("leaves", leaves, 1, leafCost)
~~~

Với \(n\) là lũy thừa của 2, bảng được in ra có:

- Số nút mức \(i\): \(2^i\).
- Kích thước mỗi nút: \(n/2^i\).
- Chi phí mức: \(n\).
- Số lá: \(n\).
- Tổng chi phí lá: \(dn\).

Đây là công cụ hỗ trợ học tập. Khi phân tích tiệm cận, ta không cần thực thi cây thật; công thức theo mức đã đủ để tính tổng.

## 27. Bảng làm việc khi giải bằng tay

Một bảng có thể giúp tránh nhầm lẫn:

| Mức \(i\) | Số nút \(2^i\) | Kích thước mỗi nút \(n/2^i\) | Chi phí mỗi nút | Tổng chi phí mức |
|---:|---:|---:|---:|---:|
| 0 | 1 | \(n\) | \(n\) | \(n\) |
| 1 | 2 | \(n/2\) | \(n/2\) | \(n\) |
| 2 | 4 | \(n/4\) | \(n/4\) | \(n\) |
| 3 | 8 | \(n/8\) | \(n/8\) | \(n\) |
| \(i\) | \(2^i\) | \(n/2^i\) | \(n/2^i\) | \(n\) |
| \(\log_2 n\) | \(n\) | 1 | \(d\) | \(dn\) |

Bảng này tách rõ mức bên trong và mức lá. Không cộng thêm \(n\) ở mức lá vì tại lá ta đã dùng chi phí cơ sở \(d\), không còn chi phí ngoài đệ quy \(f(n)=n\) theo mô hình đã định nghĩa.

## 28. So sánh độ khó và mục đích của ba phương pháp

### Cây đệ quy

Phù hợp khi muốn hiểu:

- Có bao nhiêu lời gọi ở mỗi mức?
- Mỗi mức tốn bao nhiêu?
- Cây sâu bao nhiêu?
- Chi phí lá có đáng kể không?

Điểm yếu là cây có thể khó tổng hợp nếu số bài toán con không đều hoặc các mức có cấu trúc phức tạp.

### Phép thế

Phù hợp khi cần:

- Chứng minh cận trên và dưới.
- Xử lý truy hồi không thuộc dạng Master.
- Kiểm tra một dự đoán cụ thể.
- Điều chỉnh giả thiết quy nạp để hấp thụ các số hạng phụ.

Điểm yếu là phải đoán dạng nghiệm trước và tìm hằng số phù hợp.

### Định lý Master

Phù hợp khi truy hồi đúng dạng chuẩn và hàm \(f(n)\) thỏa điều kiện của một trường hợp.

Điểm mạnh là nhanh và dễ áp dụng lặp lại.

Giới hạn là không bao phủ mọi truy hồi. Áp dụng sai trường hợp có thể cho kết luận sai dù việc thay số vào công thức có vẻ hợp lý.

## 29. Những lỗi thường gặp

- **Nhầm số nút với kích thước mỗi nút.** Ở mức \(i\), có \(2^i\) nút, mỗi nút cỡ \(n/2^i\).
- **Quên nhân số nút với chi phí mỗi nút.** Chi phí mức là tổng của tất cả nút tại mức đó.
- **Đếm sai số mức.** Có \(\log_2 n\) mức bên trong và thêm một mức lá.
- **Quên chi phí lá.** Cây có \(n\) lá, mỗi lá tốn \(d\).
- **Cộng chi phí lá như thể vẫn có \(f(1)=1\).** Theo truy hồi đã cho, tại kích thước 1 dùng \(T(1)=d\).
- **Nhầm \(f(n)\) với \(T(n)\).** \(f(n)\) không bao gồm chi phí của các bài toán con.
- **Chỉ chứng minh cận trên rồi kết luận \(\Theta\).** Cần thêm cận dưới.
- **Chọn hằng số quy nạp không xử lý trường hợp cơ sở.** Cần kiểm tra riêng điểm bắt đầu.
- **Đoán \(O(n)\) vì mỗi lời gọi chỉ làm công việc tuyến tính.** Tổng số lời gọi và các mức cũng phải được tính.
- **Áp dụng Master khi kích thước bài toán con không đều.** Dạng chuẩn yêu cầu cấu trúc phù hợp.
- **Dùng trường hợp 3 mà không kiểm tra điều kiện chính quy.** Phải xác minh bất đẳng thức với một \(c<1\).
- **Kiểm tra điều kiện chính quy của trường hợp 3 khi đang dùng trường hợp 2.** Điều kiện phải khớp với trường hợp được chọn.
- **Bỏ qua cơ sở logarit trong phép tính chính xác.** \(\log_2 n\) phù hợp với giả thiết chia đôi; đổi cơ số chỉ làm thay đổi hằng số trong ký hiệu tiệm cận.
- **Coi kết quả từ vài giá trị nhỏ là chứng minh.** Thay số giúp dự đoán và kiểm tra, còn chứng minh cần lập luận tổng quát.

## 30. Tự kiểm tra

### Câu 1

Với \(T(n)=2T(n/2)+n\), ở mức \(i\) có bao nhiêu nút và kích thước mỗi nút là bao nhiêu?

**Đáp án:** Có \(2^i\) nút; mỗi nút có kích thước \(n/2^i\).

### Câu 2

Tổng chi phí ngoài đệ quy ở mỗi mức bên trong bằng bao nhiêu?

**Đáp án:** \(2^i(n/2^i)=n\).

### Câu 3

Cây có bao nhiêu mức bên trong và bao nhiêu lá?

**Đáp án:** Có \(\log_2 n\) mức bên trong, từ 0 đến \(\log_2 n-1\), và \(n\) lá ở mức \(\log_2 n\).

### Câu 4

Tổng chi phí lá là bao nhiêu nếu \(T(1)=d\)?

**Đáp án:** Có \(n\) lá, mỗi lá tốn \(d\), nên tổng là \(dn\).

### Câu 5

Khi chứng minh cận trên bằng phép thế, vì sao chọn \(C\geq1\)?

**Đáp án:** Sau khi thay giả thiết quy nạp, ta thu được \(Cn\log n-(C-1)n\). Điều kiện \(C\geq1\) bảo đảm biểu thức không vượt \(Cn\log n\).

### Câu 6

Với truy hồi đang xét, các tham số Master là gì và thuộc trường hợp nào?

**Đáp án:** \(a=2\), \(b=2\), \(f(n)=n\), \(n^{\log_b a}=n\). Đây là trường hợp 2 vì \(f(n)=\Theta(n^{\log_b a})\), cho kết quả \(\Theta(n\log n)\).

### Câu 7

Vì sao không thể dùng Master cơ bản trực tiếp cho \(T(n)=T(n/3)+T(2n/3)+n\)?

**Đáp án:** Hai bài toán con có kích thước khác nhau, không có một hệ số \(b\) chung để viết thành \(aT(n/b)+f(n)\). Cần dùng phương pháp khác như cây đệ quy hoặc định lý phù hợp hơn.

### Câu 8

Nếu chỉ chứng minh \(T(n)=O(n\log n)\), đã đủ kết luận \(T(n)=\Theta(n\log n)\) chưa?

**Đáp án:** Chưa. Cần chứng minh thêm \(T(n)=\Omega(n\log n)\).

## Kết luận

Với truy hồi \(T(n)=2T(n/2)+n\), cây đệ quy cho thấy mỗi mức bên trong tốn \(n\), có \(\log_2 n\) mức và \(n\) lá, nên tổng chính xác là \(n\log_2 n+dn\). Phép thế xác nhận kết quả bằng quy nạp: cận trên \(O(n\log n)\) và cận dưới \(\Omega(n\log n)\), từ đó suy ra \(\Theta(n\log n)\). Định lý Master cho cùng kết luận khi nhận diện \(a=2\), \(b=2\), \(f(n)=n\) và \(n^{\log_b a}=n\), tức trường hợp 2. Ba phương pháp có vai trò bổ sung: cây giúp hiểu cấu trúc, phép thế cung cấp chứng minh và Master giúp phân loại nhanh truy hồi đúng dạng. Khi giải một truy hồi mới, hãy xác định điều kiện cơ sở, đếm đúng số nút và số mức, cộng chi phí lá, chứng minh đủ hai cận và chỉ áp dụng định lý khi các điều kiện của nó được thỏa mãn.
