# Đổi chỉ số và biến đổi miền lấy tổng

Một tổng có thể được viết theo nhiều cách mà vẫn cộng đúng cùng những số hạng. Đổi chỉ số giúp chuyển công thức sang cận quen thuộc, còn biến đổi miền lấy tổng giúp đổi thứ tự vòng lặp, nhận ra các hạng lặp và đếm chúng bằng trọng số.

Điều cốt lõi không phải thao tác thay một chữ bằng chữ khác. Ta phải giữ đúng từng số hạng và số lần nó được tính. Với tổng hữu hạn, một phép đổi chỉ số chuẩn là một phép gán lại nhãn bằng ánh xạ song ánh giữa hai tập chỉ số.

## 1. Phạm vi: các tổng hữu hạn

Bài học xét tổng hữu hạn của các số thực, số phức hoặc các đại lượng có phép cộng kết hợp và giao hoán thích hợp.

Với tập chỉ số hữu hạn \(I\), viết:

\[
\sum_{i\in I}f(i).
\]

Mỗi chỉ số trong \(I\) đóng góp đúng một số hạng. Các chỉ số khác nhau có thể cho cùng giá trị; khi đó giá trị ấy vẫn được cộng nhiều lần tương ứng với số chỉ số.

Nếu \(I=\varnothing\), tổng bằng 0.

Các phép biến đổi trong bài không tự áp dụng cho mọi tổng vô hạn. Khi đổi thứ tự một chuỗi vô hạn, cần xét điều kiện hội tụ phù hợp. Việc một tổng hữu hạn không phụ thuộc thứ tự cộng không đủ làm căn cứ cho mọi phép sắp xếp vô hạn.

## 2. Chỉ số giả và các biến tự do

Trong:

\[
\sum_{i=1}^{n}a_i,
\]

\(i\) là **chỉ số giả**, hay biến bị ràng buộc bởi dấu tổng. Có thể đổi tên nó thành một ký hiệu mới:

\[
\sum_{i=1}^{n}a_i=\sum_{k=1}^{n}a_k.
\]

Giá trị tổng không phụ thuộc tên chỉ số.

Nhưng các ký hiệu khác có thể là tham số tự do. Ví dụ:

\[
\sum_{i=1}^{n}a_{i,j}
\]

là một biểu thức còn phụ thuộc \(j\). Đổi tên an toàn là:

\[
\sum_{k=1}^{n}a_{k,j}.
\]

Không được đổi chỉ số \(i\) thành \(j\) đang dùng làm tham số, vì điều đó làm mất vai trò ban đầu của \(j\).

Tương tự, khi một biểu thức có nhiều dấu tổng lồng nhau, mỗi chỉ số cần phạm vi rõ ràng. Dùng các tên mới khác nhau thường giúp tránh việc một chỉ số vô tình bị ràng buộc bởi dấu tổng khác.

## 3. Nguyên tắc song ánh

Giả sử \(I,J\) là hai tập hữu hạn và:

\[
\phi:J\longrightarrow I
\]

là một song ánh. Khi đó:

\[
\boxed{\sum_{i\in I}f(i)=\sum_{j\in J}f(\phi(j))}.
\]

Song ánh bảo đảm:

- Mỗi chỉ số cũ có một chỉ số mới tương ứng: không bỏ sót.
- Không có hai chỉ số mới trỏ đến cùng một chỉ số cũ: không đếm lặp.

Một phép đổi chỉ số cần xác định đủ ba thành phần:

1. Công thức liên hệ chỉ số cũ và mới.
2. Tập hoặc cận chỉ số mới.
3. Công thức số hạng sau khi thay mọi chỗ xuất hiện của chỉ số cũ.

Nếu chỉ thay cận mà không thay số hạng, hoặc chỉ thay một phần của số hạng, tổng có thể bị đổi.

## 4. Dịch chỉ số để cận bắt đầu từ 0

Với \(L\le U\), đặt:

\[
j=i-L,
\qquad i=L+j.
\]

Khi \(i\) chạy từ \(L\) đến \(U\), \(j\) chạy từ 0 đến \(U-L\). Vì vậy:

\[
\boxed{\sum_{i=L}^{U}a_i
=\sum_{j=0}^{U-L}a_{L+j}}.
\]

Hai bên có cùng \(U-L+1\) số hạng.

Ví dụ:

\[
\sum_{i=3}^{7}i^2
=\sum_{j=0}^{4}(j+3)^2.
\]

Các số hạng hai bên lần lượt đều là \(3^2,4^2,5^2,6^2,7^2\).

### Chuyển từ \(1,\ldots,n\) sang \(0,\ldots,n-1\)

\[
\boxed{\sum_{i=1}^{n}a_i
=\sum_{j=0}^{n-1}a_{j+1}}.
\]

Số lượng vẫn là \(n\), không phải \(n+1\). Nếu viết cận mới từ 0 đến \(n\), ta đã thêm một số hạng.

### Một ví dụ có nhiều chỗ chứa chỉ số

Xét:

\[
\sum_{i=0}^{n-1}(i+1)a_i.
\]

Đặt \(j=i+1\), suy ra \(i=j-1\):

\[
\boxed{\sum_{i=0}^{n-1}(i+1)a_i
=\sum_{j=1}^{n}j\,a_{j-1}}.
\]

Không được viết \(ja_j\), vì chỉ số của \(a\) cũng phải được thay theo quan hệ mới.

## 5. Đảo chiều một tổng hữu hạn

Với \(L\le U\), đặt:

\[
j=U-i,
\qquad i=U-j.
\]

Khi viết các chỉ số mới theo chiều tăng, \(j\) thuộc \(0,\ldots,U-L\). Vì phép cộng hữu hạn giao hoán:

\[
\boxed{\sum_{i=L}^{U}a_i
=\sum_{j=0}^{U-L}a_{U-j}}.
\]

Trường hợp thường gặp:

\[
\boxed{\sum_{i=1}^{n}a_i
=\sum_{j=1}^{n}a_{n+1-j}}.
\]

Đây là cùng danh sách số hạng theo thứ tự ngược. Không xuất hiện một dấu trừ chỉ vì chiều duyệt bị đảo.

Ví dụ:

\[
\sum_{i=1}^{4}(2i+1)
=\sum_{j=1}^{4}(2(5-j)+1).
\]

Bên trái cộng \(3,5,7,9\), bên phải cộng \(9,7,5,3\). Cả hai bằng 24.

Không mang quy tắc đổi chiều cận của tích phân sang tổng hữu hạn một cách máy móc. Ở đây ta đang gán lại nhãn các phần tử của một tập hữu hạn.

## 6. Nhân chỉ số và các bước nhảy cố định

Nếu đặt \(j=2i\), chỉ số mới chỉ nhận các giá trị chẵn. Ví dụ:

\[
\boxed{\sum_{i=1}^{n}a_{2i}
=\sum_{j\in\{2,4,\ldots,2n\}}a_j}.
\]

Không bằng \(\sum_{j=2}^{2n}a_j\) nói chung, vì tổng đó còn có các chỉ số lẻ.

Tổng quát, với \(d>0\) nguyên, đặt \(j=di+r\). Khi \(L\le i\le U\), miền mới là:

\[
J=\{j\in\mathbb Z\mid dL+r\le j\le dU+r,\ j\equiv r\pmod d\}.
\]

Vì vậy:

\[
\boxed{\sum_{i=L}^{U}a_{di+r}=\sum_{j\in J}a_j}.
\]

Điều kiện đồng dư bảo đảm chỉ lấy những chỉ số thật sự đạt được. Mỗi \(j\in J\) có tiền ảnh duy nhất \(i=(j-r)/d\).

Không có hệ số \(1/d\) chỉ vì đã nhân chỉ số với \(d\): ta vẫn cộng đúng một lần mỗi giá trị trong miền mới.

Nếu \(d<0\), lấy cận dưới và trên theo minimum, maximum của hai đầu, đồng thời giữ điều kiện đồng dư theo \(|d|\). Nếu \(d=0\), ánh xạ không còn một-một; mọi số hạng đều là \(a_r\), nên tổng bằng \((U-L+1)a_r\), khi \(L\le U\).

## 7. Tách miền chỉ số theo chẵn và lẻ

Mọi chỉ số trong \(\{0,\ldots,n-1\}\) hoặc chẵn hoặc lẻ, và không thuộc cả hai loại.

Các chỉ số chẵn có dạng \(2j\), số lượng là \(\lceil n/2\rceil\). Các chỉ số lẻ có dạng \(2j+1\), số lượng là \(\lfloor n/2\rfloor\). Do đó:

\[
\boxed{
\sum_{i=0}^{n-1}a_i
=\sum_{j=0}^{\lceil n/2\rceil-1}a_{2j}
+\sum_{j=0}^{\lfloor n/2\rfloor-1}a_{2j+1}.
}
\]

Một tổng có cận trên nhỏ hơn cận dưới được hiểu là tổng rỗng trong các trường hợp biên này.

Ký hiệu \(\lfloor x\rfloor\) là số nguyên lớn nhất không vượt quá \(x\), còn \(\lceil x\rceil\) là số nguyên nhỏ nhất không nhỏ hơn \(x\).

Ví dụ \(n=5\):

- Chỉ số chẵn: 0,2,4, có ba phần tử.
- Chỉ số lẻ: 1,3, có hai phần tử.

Hai phần hợp lại đúng năm chỉ số ban đầu.

### Tổng đổi dấu luân phiên

\[
\sum_{i=0}^{n-1}(-1)^ia_i
=\sum_{j=0}^{\lceil n/2\rceil-1}a_{2j}
-\sum_{j=0}^{\lfloor n/2\rfloor-1}a_{2j+1}.
\]

Nếu \(a_i=i\), ghép từng cặp \(2j-(2j+1)=-1\), ta được:

\[
\sum_{i=0}^{2m-1}(-1)^ii=-m,
\]

\[
\sum_{i=0}^{2m}(-1)^ii=m.
\]

Trường hợp chẵn và lẻ khác nhau vì có hoặc không có một số hạng chẵn cuối chưa ghép cặp.

## 8. Miền lấy tổng kép là một tập các cặp chỉ số

Tổng lồng nhau có thể được xem là tổng trên một miền:

\[
D\subseteq\mathbb Z^2.
\]

Ví dụ miền hình chữ nhật:

\[
D=\{(i,j)\mid0\le i<m,\ 0\le j<n\}.
\]

Ta có:

\[
\boxed{
\sum_{i=0}^{m-1}\sum_{j=0}^{n-1}f(i,j)
=\sum_{j=0}^{n-1}\sum_{i=0}^{m-1}f(i,j).
}
\]

Hai cách duyệt cùng \(mn\) cặp, chỉ khác thứ tự đi qua các hàng hoặc cột.

Khi miền không phải hình chữ nhật, cận trong thường phụ thuộc cận ngoài. Đổi thứ tự phải mô tả lại **cùng miền \(D\)**; chỉ đổi vị trí hai dấu tổng mà giữ nguyên cận thường sai.

Một phương pháp an toàn là viết tất cả bất đẳng thức mô tả \(D\), chọn biến sẽ nằm ngoài, rồi giải các bất đẳng thức để tìm phạm vi biến bên trong.

## 9. Đổi thứ tự trên miền tam giác

Xét:

\[
D=\{(i,j)\mid1\le j\le i\le n\}.
\]

Nếu duyệt theo \(i\) trước, ta viết:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}f(i,j).
\]

Nếu cố định \(j\), điều kiện \(j\le i\le n\) cho cận mới của \(i\). Vì \(1\le j\le n\):

\[
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{i}f(i,j)
=\sum_{j=1}^{n}\sum_{i=j}^{n}f(i,j).
}
\]

Không đổi \(f(i,j)\) thành \(f(j,i)\) nếu chỉ đổi thứ tự duyệt. Cặp chỉ số của từng số hạng vẫn là cặp cũ.

### Ví dụ một số hạng lặp theo nhiều hàng

Cho \(f(i,j)=a_j\):

\[
\begin{aligned}
\sum_{i=1}^{n}\sum_{j=1}^{i}a_j
&=\sum_{j=1}^{n}\sum_{i=j}^{n}a_j\\
&=\boxed{\sum_{j=1}^{n}(n-j+1)a_j}.
\end{aligned}
\]

Tại \(j\) cố định, có \(n-j+1\) giá trị \(i\), nên \(a_j\) được cộng đúng số lần đó.

Với \(n=3\):

\[
a_1+(a_1+a_2)+(a_1+a_2+a_3)
=3a_1+2a_2+a_3.
\]

Biến đổi này có thể chuyển một cách tính tổng dùng số phép cộng bậc hai thành một tổng có \(n\) hạng, nếu mục tiêu chỉ là giá trị tổng và phép nhân trọng số phù hợp mô hình.

### Kiểm tra bằng số điểm

Lấy \(f(i,j)=1\), cả hai cách đều phải đếm:

\[
1+2+\cdots+n=\frac{n(n+1)}2.
\]

Đếm số điểm là một kiểm tra nhất quán hữu ích trước khi biến đổi biểu thức phức tạp hơn.

## 10. Cận mới có floor, ceiling và minimum

Xét miền:

\[
D=\{(i,j)\in\mathbb Z^2\mid1\le i\le n,\ i\le j\le2i\},
\]

với \(n\ge1\). Dạng ban đầu:

\[
\sum_{i=1}^{n}\sum_{j=i}^{2i}f(i,j).
\]

Để đổi thứ tự, xét \(j\): giá trị nhỏ nhất là 1, lớn nhất là \(2n\).

Với \(j\) cố định:

\[
j\le2i\Rightarrow i\ge j/2
\Rightarrow i\ge\lceil j/2\rceil,
\]

\[
i\le j,
\qquad i\le n.
\]

Do đó:

\[
\boxed{
\sum_{i=1}^{n}\sum_{j=i}^{2i}f(i,j)
=\sum_{j=1}^{2n}
\sum_{i=\lceil j/2\rceil}^{\min(j,n)}f(i,j).
}
\]

Ví dụ \(n=3\), số điểm theo các hàng \(i\) là \(2,3,4\), tổng 9. Theo các cột \(j=1,\ldots,6\), số điểm là \(1,2,2,2,1,1\), cũng tổng 9.

Nếu bỏ dấu ceiling, cận có thể không nguyên. Nếu bỏ \(\min(j,n)\), ta có thể đưa vào những cặp vượt quá miền ban đầu.

## 11. Gom theo đường chéo: chỉ số mới là tổng hai chỉ số

Xét miền chữ nhật:

\[
0\le i<m,\qquad0\le j<n,
\]

với \(m,n\ge1\). Đặt:

\[
s=i+j,
\qquad j=s-i.
\]

Giá trị \(s\) chạy từ 0 đến \(m+n-2\). Điều kiện cho \(i\):

\[
0\le i\le m-1,
\]

\[
0\le s-i\le n-1
\quad\Longleftrightarrow\quad
s-(n-1)\le i\le s.
\]

Kết hợp hai khoảng:

\[
\boxed{\max(0,s-n+1)\le i\le\min(m-1,s)}.
\]

Vì vậy:

\[
\boxed{
\sum_{i=0}^{m-1}\sum_{j=0}^{n-1}f(i,j)
=\sum_{s=0}^{m+n-2}
\sum_{i=\max(0,s-n+1)}^{\min(m-1,s)}f(i,s-i).
}
\]

Đây là một phép đổi cặp chỉ số: \((i,j)\) được thay bởi \((s,i)\). Giữ lại \(i\) là điều giúp phân biệt các cặp nằm trên cùng đường chéo.

### Nếu số hạng chỉ phụ thuộc \(i+j\)

Với \(f(i,j)=g(i+j)\), mọi điểm trên đường chéo \(s\) cho cùng giá trị \(g(s)\). Đặt \(c_s\) là số điểm trên đường chéo, ta được:

\[
\boxed{\sum_i\sum_j g(i+j)=\sum_s c_sg(s)}.
\]

Không được bỏ \(c_s\), vì nhiều cặp khác nhau có thể cùng tổng chỉ số.

Ví dụ \(m=n=3\), các \(s=0,1,2,3,4\) có số điểm:

\[
1,2,3,2,1.
\]

Do đó:

\[
\sum_{i=0}^{2}\sum_{j=0}^{2}g(i+j)
=g(0)+2g(1)+3g(2)+2g(3)+g(4).
\]

Nếu \(g(s)=s\), kết quả là \(0+2+6+6+4=18\).

## 12. Ánh xạ nhiều-một và trọng số đếm

Một ánh xạ không một-một chưa cho phép thay tổng bằng một tổng không có trọng số.

Nếu \(h:I\to J\) trên các tập hữu hạn, thì công thức tổng quát là:

\[
\boxed{
\sum_{i\in I}f(i)
=\sum_{j\in h(I)}\ 
\sum_{\substack{i\in I\\h(i)=j}}f(i).
}
\]

Nghĩa là chia miền cũ thành các nhóm theo cùng ảnh của \(h\), rồi cộng trong từng nhóm.

Nếu \(f(i)=g(h(i))\), mọi phần tử trong cùng nhóm có cùng giá trị. Đặt:

\[
c_j=|\{i\in I\mid h(i)=j\}|,
\]

thì:

\[
\boxed{\sum_{i\in I}g(h(i))=\sum_{j\in h(I)}c_jg(j)}.
\]

Đây là cơ sở của hệ số số điểm trong ví dụ đường chéo. Đổi chỉ số bằng song ánh là trường hợp đặc biệt khi mọi trọng số bằng 1.

Khi một phép biến đổi “gộp nhiều chỉ số thành một”, cần hỏi ngay: mỗi giá trị mới đại diện cho bao nhiêu chỉ số cũ?

## 13. Đối xứng và đường chéo chính

Giả sử \(f(i,j)=f(j,i)\) với \(1\le i,j\le n\). Miền vuông được chia thành:

- Phần \(i<j\).
- Phần \(i>j\).
- Đường chéo \(i=j\).

Hai phần ngoài đường chéo có tổng bằng nhau nhờ đối xứng. Vì vậy:

\[
\boxed{
\sum_{i=1}^{n}\sum_{j=1}^{n}f(i,j)
=2\sum_{1\le i<j\le n}f(i,j)
+\sum_{i=1}^{n}f(i,i).
}
\]

Điều kiện đối xứng là thiết yếu. Nếu không biết \(f(i,j)=f(j,i)\), không thể thay hai nửa miền bằng hai lần một nửa.

Đường chéo cũng phải xử lý riêng: mỗi điểm trên đó chỉ xuất hiện một lần trong miền vuông, không có một điểm đối xứng khác để ghép cặp.

Cách tách miền này thường dùng khi khai triển bình phương của một tổng hoặc đếm các cặp chỉ số không kể thứ tự.

## 14. Dịch chỉ số để nhận ra khử liên tiếp

Xét:

\[
S=\sum_{i=0}^{n-1}(a_{i+1}-a_i).
\]

Tách tổng rồi đặt \(j=i+1\) ở phần thứ nhất:

\[
S=\sum_{j=1}^{n}a_j-\sum_{i=0}^{n-1}a_i.
\]

Các số hạng tại chỉ số 1 đến \(n-1\) xuất hiện ở cả hai phần và triệt tiêu. Còn lại:

\[
\boxed{S=a_n-a_0}.
\]

Với \(n=0\), tổng rỗng bằng 0 và vế phải là \(a_0-a_0=0\), nên công thức vẫn nhất quán nếu dãy có số hạng \(a_0\).

Một điểm cần chú ý: sau khi đổi chỉ số, hai tổng không có cùng miền hoàn toàn. Chính các phần biên khác nhau tạo ra những số hạng còn lại. Nếu “khử hết” mà quên các đầu mút, ta sẽ mất đáp án.

## 15. Kiểm tra một phép đổi miền

Một quy trình có thể dùng cho tổng đơn hoặc tổng kép:

1. Viết miền cũ bằng các điều kiện rõ ràng.
2. Nêu công thức chỉ số mới và, nếu có thể, công thức ngược.
3. Suy ra cận mới từ điều kiện cũ, thay vì đoán theo hình thức.
4. Thay chỉ số cũ ở mọi vị trí trong số hạng.
5. Kiểm tra tính nguyên, bước nhảy và các điều kiện đồng dư.
6. Xác nhận mỗi chỉ số cũ xuất hiện đúng một lần, hoặc thêm trọng số nếu gom nhiều-một.
7. Thử một miền nhỏ bằng cách liệt kê các chỉ số và kiểm tra các điểm biên.

Các kiểm tra nhỏ hữu ích:

- Tổng số hạng hai bên có bằng nhau không?
- Chỉ số đầu và cuối có ánh xạ đúng không?
- Miền rỗng có được xử lý nhất quán không?
- Một cận ngoài có tạo những đoạn trong rỗng hoặc những cặp thừa không?

Kiểm tra nhỏ giúp phát hiện lỗi; chứng minh ánh xạ hoặc chứng minh hai hệ bất đẳng thức tương đương mới bảo đảm công thức cho mọi tham số hợp lệ.

## 16. Ý nghĩa khi áp dụng vào chương trình

Đổi thứ tự hai vòng lặp có thể duyệt cùng tập cặp chỉ số, nên giữ nguyên tổng toán học. Nó không tự làm giảm số điểm cần duyệt; với miền chữ nhật, vẫn có \(mn\) điểm.

Đôi khi đổi miền làm lộ cấu trúc lặp để rút gọn, như:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}a_j
=\sum_{j=1}^{n}(n-j+1)a_j.
\]

Bên phải có thể tính bằng \(O(n)\) phép nhân–cộng trong mô hình số học chi phí hằng số, thay cho số phép cộng bậc hai ở biểu thức lồng nhau. Lợi ích đến từ gom các giá trị lặp, không chỉ từ việc đổi vị trí hai vòng lặp.

Khi mã có tác dụng phụ, việc duyệt lại theo thứ tự khác có thể thay đổi hành vi khác ngoài tổng. Cộng dấu phẩy động cũng có thể cho kết quả khác do làm tròn khi đổi thứ tự. Vì vậy cần xác định rõ chương trình đang hiện thực một tổng số học nào và yêu cầu kết quả chính xác hay gần đúng ra sao.

## 17. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Đổi tên chỉ số thành một biến tự do đang có | Chọn tên mới để tránh bắt nhầm biến. |
| Dịch chỉ số nhưng giữ nguyên cận | Suy ra hai đầu mới từ công thức thay thế. |
| Chỉ thay chỉ số trong một phần số hạng | Thay ở mọi vị trí, kể cả hệ số và chỉ số dưới. |
| Đặt \(j=2i\) rồi cho \(j\) chạy mọi số nguyên giữa hai đầu | Giữ bước nhảy hoặc điều kiện đồng dư. |
| Thêm hệ số như đổi biến tích phân | Với song ánh rời rạc, mỗi điểm vẫn đóng góp một lần. |
| Đổi thứ tự tổng trên miền tam giác mà giữ cận cũ | Viết lại cùng hệ bất đẳng thức theo biến ngoài mới. |
| Chỉ đổi thứ tự duyệt nhưng đổi luôn \(f(i,j)\) thành \(f(j,i)\) | Giá trị tại cùng một cặp phải được giữ nguyên, trừ khi đang làm một phép đổi biến riêng. |
| Gom theo \(i+j\) nhưng quên số cặp có cùng tổng | Giữ chỉ số thứ hai hoặc thêm trọng số đếm. |
| Nhân đôi nửa miền mà quên đường chéo | Tách đường chéo và kiểm tra đối xứng của số hạng. |
| Áp dụng mọi phép đổi thứ tự hữu hạn cho tổng vô hạn | Cần thêm điều kiện hội tụ thích hợp. |

## 18. Bài tập tự luyện có hướng dẫn

### Bài 1: Dịch cận

Đổi \(\sum_{i=5}^{9}a_i\) thành tổng bắt đầu từ chỉ số 0.

**Hướng dẫn:** Đặt \(j=i-5\), được \(\sum_{j=0}^{4}a_{j+5}\). Cả hai có năm số hạng.

### Bài 2: Thay toàn bộ số hạng

Đặt \(j=i+2\) trong \(\sum_{i=0}^{n-1}(i+2)b_{i+1}\).

**Hướng dẫn:** \(i=j-2\), cận mới \(2\le j\le n+1\), nên:

\[
\sum_{j=2}^{n+1}j\,b_{j-1}.
\]

### Bài 3: Đảo chiều

Viết \(\sum_{i=1}^{n}i^2\) theo chỉ số \(j\) chạy từ 0 đến \(n-1\), với các số hạng theo thứ tự ngược.

**Hướng dẫn:** \(\sum_{j=0}^{n-1}(n-j)^2\). Không có dấu trừ trước tổng.

### Bài 4: Giữ đúng bước nhảy

Vì sao \(\sum_{i=0}^{3}a_{3i+1}\) không bằng \(\sum_{j=1}^{10}a_j\) nói chung?

**Hướng dẫn:** Tổng đầu chỉ dùng các chỉ số 1,4,7,10. Tổng sau dùng cả mười chỉ số từ 1 đến 10. Miền mới đúng phải giữ điều kiện \(j\equiv1\pmod3\).

### Bài 5: Đổi thứ tự miền tam giác

Đổi thứ tự:

\[
\sum_{i=1}^{n}\sum_{j=1}^{i}i.
\]

**Hướng dẫn:** Miền là \(1\le j\le i\le n\), nên kết quả là \(\sum_{j=1}^{n}\sum_{i=j}^{n}i\). Số hạng vẫn là \(i\), không đổi thành \(j\).

### Bài 6: Nhận trọng số

Rút gọn \(\sum_{i=1}^{n}\sum_{j=1}^{i}j^2\) thành một tổng đơn.

**Hướng dẫn:** Với mỗi \(j\), có \(n-j+1\) giá trị \(i\), nên tổng bằng \(\sum_{j=1}^{n}(n-j+1)j^2\).

### Bài 7: Đường chéo

Với \(0\le i,j<2\), viết \(\sum_i\sum_j g(i+j)\) theo một chỉ số.

**Hướng dẫn:** Các tổng chỉ số là 0,1,1,2, nên được \(g(0)+2g(1)+g(2)\).

### Bài 8: Cận có ceiling

Trong miền \(1\le i\le4\), \(i\le j\le2i\), khi \(j=5\), \(i\) có những giá trị nào?

**Hướng dẫn:** \(\lceil5/2\rceil\le i\le\min(5,4)\), nên \(i=3,4\).

### Bài 9: Khử liên tiếp

Tính \(\sum_{i=0}^{n-1}((i+1)^2-i^2)\) bằng đổi chỉ số.

**Hướng dẫn:** Tổng thứ nhất chạy các bình phương từ 1 đến \(n\), tổng thứ hai từ 0 đến \(n-1\). Còn lại \(n^2\).

### Bài 10: Kiểm tra giả thiết đối xứng

Có thể luôn thay tổng của \(f(i,j)\) trên miền \(i\ne j\) bằng hai lần tổng trên miền \(i<j\) không?

**Hướng dẫn:** Chỉ khi có điều kiện đối xứng phù hợp, chẳng hạn \(f(i,j)=f(j,i)\). Nếu không, hai nửa miền có thể mang những giá trị khác nhau.

Đổi chỉ số chính xác là một phép biến đổi miền có kiểm soát. Giữ rõ ánh xạ giữa các chỉ số, cận nguyên và số lần đóng góp của từng điểm giúp biến một tổng khó đọc thành biểu thức quen thuộc mà vẫn có chứng minh rằng không bỏ sót hoặc đếm thừa số hạng.