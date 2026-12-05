# Tổng rút gọn (telescoping) và khử các số hạng

Trong **Computer Science Mathematical Foundations**, nhiều bài toán cần tính tổng của một dãy biểu thức có cấu trúc lặp. Nếu khai triển từng số hạng, biểu thức có thể trông dài và khó xử lý. Nhưng đôi khi mỗi số hạng chứa hai phần gần giống nhau với dấu trái ngược; khi cộng cả dãy, phần lớn các số hạng triệt tiêu theo từng cặp. Kỹ thuật này được gọi là **tổng rút gọn** hay **telescoping sum**.

Tổng telescoping giúp biến một tổng có nhiều số hạng thành hiệu của một vài số hạng ở biên. Kỹ thuật xuất hiện trong tổng hữu hạn, chuỗi vô hạn, biến đổi phân thức, phân tích sai phân và phân tích thuật toán. Bài học trình bày cách nhận ra cấu trúc khử, viết tổng theo dạng sai phân, xử lý chỉ số và giới hạn, đồng thời chỉ ra những lỗi thường gặp khi khử số hạng.

## 1. Ý tưởng của tổng telescoping

Một tổng được gọi là **telescoping** khi các số hạng trung gian triệt tiêu sau khi khai triển và cộng lại, chỉ còn một số hạng ở đầu và cuối hoặc một số ít số hạng biên.

Ví dụ:

\[
S_n=(a_1-a_2)+(a_2-a_3)+(a_3-a_4)+\cdots+(a_n-a_{n+1}).
\]

Khai triển toàn bộ:

\[
\begin{aligned}
S_n={}&a_1-a_2+a_2-a_3+a_3-a_4\\
&+\cdots+a_n-a_{n+1}.
\end{aligned}
\]

Mỗi số hạng ở giữa xuất hiện một lần với dấu cộng và một lần với dấu trừ:

\[
-a_2+a_2=0,\quad -a_3+a_3=0,\quad\ldots
\]

Do đó chỉ còn:

\[
\boxed{S_n=a_1-a_{n+1}}.
\]

Đây là mẫu cơ bản của kỹ thuật telescoping. Thay vì tính riêng từng cặp, ta nhận ra mọi phần ở giữa tự khử.

### Minh họa với các số cụ thể

\[
\begin{aligned}
S_4={}&(10-8)+(8-5)+(5-1)+(1-(-2))\\
={}&10-\cancel8+\cancel8-\cancel5+\cancel5-\cancel1+\cancel1-(-2)\\
={}&10-(-2)=12.
\end{aligned}
\]

Các số 8, 5 và 1 biến mất vì chúng xuất hiện ở hai vị trí với dấu trái ngược. Chỉ hai giá trị biên 10 và -2 còn lại.

## 2. Dạng sai phân của một tổng

Cách nhận diện tổng telescoping rõ nhất là viết mỗi số hạng thành hiệu của hai giá trị liên tiếp.

Giả sử một dãy \(b_1,b_2,\ldots\) được cho và:

\[
u_k=b_k-b_{k+1}.
\]

Khi đó:

\[
\begin{aligned}
\sum_{k=1}^{n}u_k
&=\sum_{k=1}^{n}(b_k-b_{k+1})\\
&=b_1-b_{n+1}.
\end{aligned}
\]

Công thức tổng quát:

\[
\boxed{\sum_{k=m}^{n}(b_k-b_{k+1})=b_m-b_{n+1}}.
\]

Nếu số hạng có dạng ngược lại \(u_k=b_{k+1}-b_k\), thì:

\[
\boxed{\sum_{k=m}^{n}(b_{k+1}-b_k)=b_{n+1}-b_m}.
\]

Dấu của kết quả phụ thuộc thứ tự phép trừ. Cần giữ nguyên thứ tự trong từng hiệu trước khi khử.

### Ví dụ: tổng các hiệu liên tiếp

Tính:

\[
S_n=\sum_{k=1}^{n}\big((k+1)^2-k^2\big).
\]

Đặt \(b_k=k^2\). Ta có:

\[
S_n=b_{n+1}-b_1=(n+1)^2-1.
\]

Vì \((k+1)^2-k^2=2k+1\), tổng này cũng có thể được kiểm tra bằng cách cộng dãy số lẻ liên tiếp:

\[
3+5+7+\cdots+(2n+1)=n(n+2).
\]

Kết quả rút gọn là:

\[
S_n=(n+1)^2-1=n^2+2n.
\]

Ví dụ này cũng nhắc ta nên kiểm tra lại biểu thức sau khi rút gọn, tránh nhầm với tổng các số chẵn liên tiếp.

## 3. Ví dụ cơ bản: tổng phân thức liên tiếp

Xét tổng:

\[
S_n=\sum_{k=1}^{n}\frac{1}{k(k+1)}.
\]

Ta phân tích mỗi số hạng:

\[
\frac{1}{k(k+1)}
=\frac{1}{k}-\frac{1}{k+1},
\]

vì:

\[
\frac{1}{k}-\frac{1}{k+1}
=\frac{(k+1)-k}{k(k+1)}
=\frac{1}{k(k+1)}.
\]

Thay vào tổng:

\[
S_n=\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right).
\]

Khai triển:

\[
\begin{aligned}
S_n={}&\left(1-\frac12\right)
+\left(\frac12-\frac13\right)
+\left(\frac13-\frac14\right)\\
&+\cdots+
\left(\frac1n-\frac1{n+1}\right).
\end{aligned}
\]

Các số hạng từ \(1/2\) đến \(1/n\) triệt tiêu. Kết quả:

\[
\boxed{S_n=1-\frac{1}{n+1}=\frac{n}{n+1}}.
\]

Ví dụ với \(n=4\):

\[
1-\frac12+\frac12-\frac13+\frac13-\frac14+\frac14-\frac15
=1-\frac15=\frac45.
\]

Ta đã tính tổng của \(n\) phân thức chỉ bằng hai số hạng biên.

## 4. Tìm cấu trúc khử bằng phân tích phân thức

Nhiều tổng không thể nhìn thấy ngay dạng \(b_k-b_{k+1}\). Một kỹ thuật hữu ích là phân tích phân thức thành các phần đơn giản hơn.

Với các mẫu số tuyến tính, ta thường tìm cách viết:

\[
\frac{1}{(k+a)(k+b)}
=\frac{A}{k+a}+\frac{B}{k+b}.
\]

Sau khi xác định \(A,B\), hai phần có thể tạo ra các phân thức ở hai chỉ số kế tiếp và triệt tiêu trong tổng.

### Ví dụ: tổng có khoảng cách hai chỉ số

Tính:

\[
S_n=\sum_{k=1}^{n}\frac{1}{k(k+2)}.
\]

Phân tích:

\[
\frac{1}{k(k+2)}
=\frac12\left(\frac1k-\frac1{k+2}\right).
\]

Do đó:

\[
S_n=\frac12\sum_{k=1}^{n}
\left(\frac1k-\frac1{k+2}\right).
\]

Khai triển một vài số hạng đầu và cuối:

\[
\begin{aligned}
2S_n={}&
\left(1+\frac12+\frac13+\cdots+\frac1n\right)\\
&-\left(\frac13+\frac14+\cdots+\frac1{n+2}\right).
\end{aligned}
\]

Các số hạng từ \(1/3\) đến \(1/n\) bị khử. Còn lại:

\[
2S_n=1+\frac12-\frac1{n+1}-\frac1{n+2}.
\]

Vậy:

\[
\boxed{
S_n=\frac34-\frac{1}{2(n+1)}-\frac{1}{2(n+2)}
}.
\]

Khi hai chỉ số cách nhau hai đơn vị, không phải mọi số hạng đều khử ngay với số hạng liền kề; hai số hạng đầu và hai số hạng cuối còn lại.

## 5. Dùng đổi chỉ số để làm lộ các số hạng triệt tiêu

Một tổng có thể chứa các biểu thức gần giống nhau nhưng chỉ số chưa thẳng hàng. Ta có thể đổi biến chỉ số để đưa chúng về cùng miền.

Ví dụ:

\[
S_n=\sum_{k=1}^{n}a_k-\sum_{k=2}^{n+1}a_k.
\]

Hai tổng có phần chung từ \(a_2\) đến \(a_n\). Khử phần chung:

\[
\boxed{S_n=a_1-a_{n+1}}.
\]

Một cách khác là đổi chỉ số trong tổng thứ hai. Đặt \(j=k-1\), khi \(k=2\) thì \(j=1\), và khi \(k=n+1\) thì \(j=n\). Khi đó:

\[
\sum_{k=2}^{n+1}a_k
=\sum_{j=1}^{n}a_{j+1}.
\]

Ta thu được:

\[
S_n=\sum_{k=1}^{n}(a_k-a_{k+1}).
\]

### Quy tắc khi đổi chỉ số

Khi đặt một chỉ số mới, phải thay đổi đồng thời:

1. Chỉ số trong biểu thức.
2. Cận dưới của tổng.
3. Cận trên của tổng.
4. Tên biến giả nếu cần để tránh nhầm lẫn.

Không được đổi \(k\) thành \(k+1\) trong biểu thức mà vẫn giữ nguyên hai cận tổng.

## 6. Tổng có dạng lệch chỉ số tổng quát

Một dạng thường gặp là:

\[
S_n=\sum_{k=m}^{n}(a_k-a_{k+r}),
\]

với \(r\) là số nguyên dương. Khai triển:

\[
\begin{aligned}
S_n={}&(a_m+a_{m+1}+\cdots+a_n)\\
&-(a_{m+r}+a_{m+r+1}+\cdots+a_{n+r}).
\end{aligned}
\]

Các số hạng thuộc phần giao của hai đoạn chỉ số bị triệt tiêu. Nếu \(n-m+1\geq r\), kết quả là:

\[
\boxed{
S_n=\sum_{k=m}^{m+r-1}a_k
-\sum_{k=n+1}^{n+r}a_k
}.
\]

Chỉ còn \(r\) số hạng ở đầu và \(r\) số hạng ở cuối. Với \(r=1\), ta trở lại công thức telescoping cơ bản.

### Ví dụ với độ lệch ba

\[
S_n=\sum_{k=1}^{n}(a_k-a_{k+3}).
\]

Khi \(n\geq3\):

\[
S_n=(a_1+a_2+a_3)
-(a_{n+1}+a_{n+2}+a_{n+3}).
\]

Công thức này hữu ích khi một tổng được tạo từ các cửa sổ chỉ số hoặc các dãy dịch chuyển.

## 7. Tổng các sai phân và sai phân hữu hạn

Với một dãy \(b_k\), định nghĩa **sai phân tiến**:

\[
\Delta b_k=b_{k+1}-b_k.
\]

Khi đó tổng các sai phân liên tiếp là:

\[
\sum_{k=m}^{n}\Delta b_k
=\sum_{k=m}^{n}(b_{k+1}-b_k)
=b_{n+1}-b_m.
\]

Đây là phiên bản rời rạc của ý tưởng rằng tích phân của đạo hàm trên một khoảng bằng hiệu giá trị ở hai đầu. Sai phân đo mức thay đổi từ một vị trí sang vị trí kế tiếp; cộng tất cả mức thay đổi sẽ thu được thay đổi ròng từ đầu đến cuối.

### Ví dụ: số dư thay đổi theo từng bước

Giả sử số dư \(B_k\) sau bước \(k\) thay đổi một lượng \(\Delta B_k\):

\[
\Delta B_k=B_{k+1}-B_k.
\]

Tổng thay đổi qua \(n\) bước:

\[
\sum_{k=0}^{n-1}\Delta B_k
=B_n-B_0.
\]

Không cần biết từng thay đổi trung gian nếu chỉ cần tổng thay đổi ròng. Các bước tăng và giảm ở giữa đã được tính vào giá trị cuối cùng.

## 8. Tổng tích telescoping

Ý tưởng khử cũng áp dụng cho tích, khi mỗi thừa số là tỷ số của hai giá trị kế tiếp.

Nếu các \(b_k\) đều khác 0, xét:

\[
P_n=\prod_{k=m}^{n}\frac{b_k}{b_{k+1}}.
\]

Khai triển:

\[
P_n=
\frac{b_m}{b_{m+1}}
\cdot
\frac{b_{m+1}}{b_{m+2}}
\cdots
\frac{b_n}{b_{n+1}}.
\]

Các thừa số ở giữa triệt tiêu giữa tử số và mẫu số:

\[
\boxed{P_n=\frac{b_m}{b_{n+1}}}.
\]

### Ví dụ

\[
P_n=\prod_{k=1}^{n}\frac{k}{k+1}.
\]

Khai triển:

\[
P_n=\frac12\cdot\frac23\cdot\frac34
\cdots\frac{n}{n+1}.
\]

Kết quả:

\[
\boxed{P_n=\frac1{n+1}}.
\]

Đây là tích telescoping. Cần bảo đảm các mẫu số khác 0 để mọi thừa số đều được xác định.

## 9. Từ tổng hữu hạn đến chuỗi vô hạn

Với chuỗi vô hạn, ta không cộng trực tiếp vô hạn số hạng. Trước hết xét tổng riêng hữu hạn:

\[
S_N=\sum_{k=1}^{N}u_k.
\]

Chuỗi \(\sum_{k=1}^{\infty}u_k\) hội tụ khi giới hạn của tổng riêng tồn tại và hữu hạn:

\[
\sum_{k=1}^{\infty}u_k
=\lim_{N\to\infty}S_N.
\]

Nếu \(u_k=b_k-b_{k+1}\), ta có:

\[
S_N=b_1-b_{N+1}.
\]

Vì vậy, nếu giới hạn \(L=\lim_{N\to\infty}b_{N+1}\) tồn tại hữu hạn, thì:

\[
\boxed{
\sum_{k=1}^{\infty}(b_k-b_{k+1})=b_1-L
}.
\]

Nếu \(b_{N+1}\) không có giới hạn hữu hạn, tổng riêng không hội tụ theo công thức này.

### Ví dụ: một chuỗi phân thức hội tụ

Xét:

\[
\sum_{k=1}^{\infty}\frac{1}{k(k+1)}.
\]

Tổng riêng đã tính ở phần 3:

\[
S_N=1-\frac{1}{N+1}.
\]

Lấy giới hạn:

\[
\lim_{N\to\infty}S_N=1.
\]

Do đó:

\[
\boxed{
\sum_{k=1}^{\infty}\frac{1}{k(k+1)}=1
}.
\]

### Ví dụ: tổng telescoping phân kỳ

Xét:

\[
\sum_{k=1}^{\infty}(k-(k+1)).
\]

Mỗi số hạng bằng \(-1\), và tổng riêng là:

\[
S_N=1-(N+1)=-N.
\]

Vì \(S_N\to-\infty\), chuỗi phân kỳ. Dạng telescoping không tự bảo đảm hội tụ; giới hạn của phần biên vẫn phải hữu hạn.

## 10. Tổng telescoping và giới hạn dãy

Một số tổng hữu hạn có thể được dùng để suy ra giới hạn của dãy. Ví dụ, nếu:

\[
S_n=\sum_{k=1}^{n}(b_k-b_{k+1}),
\]

thì:

\[
S_n=b_1-b_{n+1}.
\]

Nếu biết \(b_n\to L\), ta có ngay:

\[
S_n\to b_1-L.
\]

Ngược lại, nếu biết tổng riêng \(S_n\) hội tụ đến \(S\), thì:

\[
b_{n+1}=b_1-S_n
\]

cũng hội tụ đến \(b_1-S\). Quan hệ này cho thấy tổng các sai phân và giới hạn của dãy gắn chặt với nhau.

Lưu ý: một chuỗi telescoping có thể hội tụ dù các số hạng có dấu dương hoặc âm; điều quyết định là giới hạn của tổng riêng. Không được kết luận hội tụ chỉ vì nhìn thấy một vài số hạng bị khử mà chưa kiểm tra phần biên khi \(N\) tiến ra vô hạn.

## 11. Ứng dụng trong phân tích thuật toán

Tổng telescoping giúp đơn giản hóa tổng chi phí, tổng thay đổi trạng thái và phân tích thế năng trong thuật toán.

### Tổng thay đổi của một đại lượng trạng thái

Giả sử thuật toán bắt đầu với đại lượng \(B_0\). Ở bước \(k\), đại lượng thay đổi:

\[
\Delta B_k=B_{k+1}-B_k.
\]

Sau \(n\) bước:

\[
\sum_{k=0}^{n-1}\Delta B_k=B_n-B_0.
\]

Nếu \(B_k\) là số phần tử trong một cấu trúc dữ liệu, tổng các thay đổi bằng số phần tử cuối cùng trừ số phần tử ban đầu. Điều này có thể giúp đếm tổng số thao tác thêm và xóa khi chỉ quan tâm thay đổi ròng.

### Phương pháp thế năng trong phân tích khấu hao

Trong phân tích khấu hao (amortized analysis), gán cho trạng thái cấu trúc dữ liệu một hàm thế năng \(\Phi(D_i)\). Nếu thao tác thứ \(i\) có chi phí thực \(c_i\), chi phí khấu hao được định nghĩa:

\[
\widehat c_i
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Cộng qua \(n\) thao tác:

\[
\begin{aligned}
\sum_{i=1}^{n}\widehat c_i
&=\sum_{i=1}^{n}c_i
+\sum_{i=1}^{n}(\Phi(D_i)-\Phi(D_{i-1}))\\
&=\sum_{i=1}^{n}c_i+\Phi(D_n)-\Phi(D_0).
\end{aligned}
\]

Các thế năng trung gian triệt tiêu. Sắp xếp lại:

\[
\boxed{
\sum_{i=1}^{n}c_i
=\sum_{i=1}^{n}\widehat c_i+\Phi(D_0)-\Phi(D_n)
}.
\]

Nếu \(\Phi(D_n)\geq0\) và \(\Phi(D_0)=0\), tổng chi phí thực không vượt quá tổng chi phí khấu hao. Đây là một ứng dụng trực tiếp của tổng telescoping.

## 12. Cách giải một bài toán telescoping

Có thể áp dụng quy trình sau:

1. **Viết rõ tổng và cận chỉ số.** Xác định số hạng đầu, số hạng cuối và miền giá trị của chỉ số.
2. **Tìm hai phần gần giống nhau.** Kiểm tra xem một phần có xuất hiện ở số hạng kế tiếp với dấu ngược lại hay không.
3. **Biến đổi từng số hạng.** Dùng phân tích phân thức, đổi chỉ số hoặc biểu diễn sai phân để đưa tổng về dạng \(b_k-b_{k+1}\).
4. **Khai triển vài số hạng đầu và cuối.** Việc này giúp phát hiện độ lệch chỉ số và các số hạng biên còn lại.
5. **Khử phần chung.** Chỉ khử những biểu thức giống hệt nhau, cùng giá trị và có dấu trái ngược.
6. **Kiểm tra lại cận.** Đảm bảo số hạng cuối có chỉ số đúng, thường là \(n+1\) hoặc \(n+r\).
7. **Nếu là chuỗi vô hạn, lấy giới hạn tổng riêng.** Không bỏ qua bước kiểm tra giới hạn của phần biên.

## 13. Những lỗi thường gặp

| Lỗi | Cách khắc phục |
|---|---|
| Khử hai biểu thức gần giống nhưng khác chỉ số | Viết rõ chỉ số của từng số hạng trước khi khử. |
| Quên số hạng cuối có chỉ số \(n+1\) | Với \(\sum_{k=1}^{n}(b_k-b_{k+1})\), kết quả là \(b_1-b_{n+1}\). |
| Đổi chỉ số nhưng giữ nguyên cận tổng | Thay đổi cả biểu thức lẫn cận dưới và cận trên. |
| Đảo thứ tự phép trừ | Giữ dấu của từng hiệu; \(b_k-b_{k+1}\) và \(b_{k+1}-b_k\) cho kết quả đối nhau. |
| Chỉ kiểm tra vài số hạng đầu | Viết tổng theo ký hiệu và xác định chính xác toàn bộ phần khử. |
| Áp dụng công thức telescoping cho mọi tổng | Phải chứng minh từng số hạng thực sự có dạng hiệu liên tiếp hoặc có phần chung để khử. |
| Kết luận chuỗi vô hạn hội tụ chỉ từ việc khử | Xét giới hạn của tổng riêng và các số hạng biên. |
| Nhầm tổng telescoping với tổng tích telescoping | Tổng khử bằng cộng trừ; tích khử bằng rút gọn tử và mẫu của các thừa số. |

## 14. Tự kiểm tra

**Câu 1.** Tính:

\[
\sum_{k=1}^{n}\left(\frac1k-\frac1{k+1}\right).
\]

**Gợi ý:** Các số hạng trung gian khử nhau; kết quả là \(1-\frac1{n+1}\).

**Câu 2.** Tính:

\[
\sum_{k=2}^{n}(a_k-a_{k+1}).
\]

**Gợi ý:** Đây là tổng sai phân với cận bắt đầu bằng 2, nên kết quả là \(a_2-a_{n+1}\).

**Câu 3.** Tính:

\[
\sum_{k=1}^{n}\left(\frac1k-\frac1{k+2}\right).
\]

**Gợi ý:** Viết hai dãy chỉ số riêng; các số hạng từ \(1/3\) đến \(1/n\) bị khử. Kết quả là \(1+\frac12-\frac1{n+1}-\frac1{n+2}\).

**Câu 4.** Tính:

\[
\prod_{k=1}^{n}\frac{k+1}{k}.
\]

**Gợi ý:** Rút gọn tử và mẫu liên tiếp; kết quả là \(n+1\).

**Câu 5.** Nếu \(b_n\to L\), giá trị của chuỗi telescoping \(\sum_{k=1}^{\infty}(b_k-b_{k+1})\) là bao nhiêu?

**Gợi ý:** Tổng riêng bằng \(b_1-b_{N+1}\), nên tổng bằng \(b_1-L\).

**Câu 6.** Trong phương pháp thế năng, vì sao tổng các hiệu \(\Phi(D_i)-\Phi(D_{i-1})\) chỉ còn hai số hạng biên?

**Gợi ý:** Mỗi thế năng trạng thái trung gian xuất hiện một lần với dấu cộng và một lần với dấu trừ.

## 15. Kết nối với các chủ đề tiếp theo

Tổng telescoping biến một phép cộng nhiều số hạng thành hiệu của các giá trị biên. Cốt lõi của kỹ thuật là nhận ra cấu trúc sai phân, căn chỉnh chỉ số và kiểm soát các số hạng không bị triệt tiêu. Khi chuyển sang chuỗi vô hạn, ta dùng tổng riêng và giới hạn; khi phân tích thuật toán, ta dùng cùng phép khử để cộng các thay đổi trạng thái hoặc thế năng qua nhiều bước.

Khi gặp một tổng phức tạp, hãy tìm cách biểu diễn mỗi số hạng thành hiệu của hai biểu thức kế tiếp. Sau đó viết vài số hạng đầu và cuối, xác định phần giao, khử đúng các số hạng và giữ lại phần biên. Cách làm này giúp việc tính tổng và chứng minh các cận trở nên ngắn gọn, có thể kiểm tra từng bước.
