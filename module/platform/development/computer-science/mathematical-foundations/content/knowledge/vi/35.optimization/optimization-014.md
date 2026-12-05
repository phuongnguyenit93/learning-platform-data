# Mô hình hóa tối ưu rời rạc và giới hạn của nới lỏng liên tục

## 1. Vì sao cần tối ưu rời rạc?

Nhiều quyết định trong khoa học máy tính chỉ có thể nhận những giá trị rời rạc. Ta có thể chọn triển khai một máy chủ hay không, gán một công việc cho đúng một máy, bật một tính năng hay bỏ nó, hoặc chọn một tập cạnh để tạo thành tuyến đường. Những quyết định này không thể chia thành các phần tùy ý.

Một mô hình tối ưu liên tục cho phép biến quyết định nhận mọi giá trị thực trong một miền. Cách mô hình hóa đó thuận tiện cho tính toán, nhưng có thể tạo ra phương án không thể triển khai, chẳng hạn chọn 2,4 máy chủ hoặc gán 0,6 công việc cho một máy.

**Tối ưu rời rạc** mô hình hóa các quyết định bằng biến nguyên hoặc biến nhị phân. Khi hàm mục tiêu và ràng buộc đều tuyến tính, ta thu được bài toán quy hoạch nguyên tuyến tính hoặc quy hoạch tuyến tính hỗn hợp nguyên.

Các khái niệm cốt lõi của bài học:

- **Biến nguyên:** biểu diễn số lượng hoặc chỉ số phải là số nguyên.
- **Biến nhị phân:** biểu diễn quyết định có/không bằng 0 hoặc 1.
- **Mô hình nguyên:** yêu cầu một số hoặc tất cả biến phải nguyên.
- **Nới lỏng liên tục:** bỏ điều kiện nguyên để tạo một bài toán dễ giải hơn, thường dùng làm cận cho bài toán gốc.

Mục tiêu không chỉ là viết công thức. Ta cần hiểu biến nào thực sự rời rạc, cách chuyển quy tắc nghiệp vụ thành ràng buộc, và điều gì bị mất khi cho phép biến nhận giá trị phân số.

## 2. Biến nguyên và biến nhị phân

### 2.1. Biến nguyên

Biến nguyên thường dùng cho đại lượng đếm:

\[
x_i\in\mathbb Z.
\]

Nếu \(x_i\) biểu diễn số máy chủ, số tiến trình hoặc số công việc được xử lý, miền thường là

\[
x_i\in\mathbb Z_{\ge0}=\{0,1,2,\ldots\}.
\]

Nếu biến biểu diễn số lượng có giới hạn trên \(U_i\), ta có thể viết

\[
0\le x_i\le U_i,\qquad x_i\in\mathbb Z.
\]

Giới hạn trên không chỉ phản ánh thực tế mà còn giúp mô hình chặt hơn và có thể giảm khối lượng tìm kiếm.

### 2.2. Biến nhị phân

Biến nhị phân là biến nguyên có miền chỉ gồm hai giá trị:

\[
\boxed{z_i\in\{0,1\}.}
\]

Ta quy ước \(z_i=1\) khi lựa chọn được thực hiện và \(z_i=0\) khi không thực hiện. Ví dụ:

- \(z_i=1\): triển khai máy chủ \(i\).
- \(z_i=1\): chọn tính năng \(i\) vào sản phẩm.
- \(z_i=1\): sử dụng cạnh \(i\) trong tuyến đường.
- \(z_i=1\): gán công việc vào máy tương ứng.

Biến nhị phân đặc biệt hữu ích để mô hình hóa các điều kiện logic giữa những lựa chọn.

### 2.3. Biến liên tục kết hợp biến nguyên

Nhiều bài toán chứa cả quyết định rời rạc lẫn đại lượng có thể chia nhỏ. Ví dụ, quyết định có mở một trung tâm dữ liệu hay không là nhị phân, còn lượng điện năng phân bổ cho trung tâm đó là liên tục.

Một mô hình có thể có dạng:

\[
x\in\mathbb Z^p,\qquad
z\in\{0,1\}^r,\qquad
y\in\mathbb R^q.
\]

Khi chỉ một phần biến phải nguyên, ta gọi đó là **quy hoạch tuyến tính hỗn hợp nguyên** (mixed-integer linear programming, MILP). Nếu tất cả biến quyết định đều phải nguyên, đó là **quy hoạch nguyên tuyến tính** (integer linear programming, ILP).

## 3. Mô hình quy hoạch nguyên tuyến tính

Một mô hình tối đa hóa hỗn hợp nguyên có thể viết:

\[
\boxed{
\begin{aligned}
\max\quad & c^Tx+d^Ty\\
\text{thỏa mãn}\quad
& Ax+By\le b,\\
& Ex+Fy=h,\\
& x\in\mathbb Z^p,\quad y\in\mathbb R^q.
\end{aligned}
}
\]

Trong đó:

- \(x\) là vector biến nguyên.
- \(y\) là vector biến liên tục.
- \(c,d,A,B,E,F,b,h\) là dữ liệu đã biết.
- Các đẳng thức và bất đẳng thức mô tả giới hạn của bài toán.

Các biến nhị phân có thể được khai báo riêng hoặc xem là những biến nguyên có thêm cận \(0\le z_i\le1\).

Miền khả thi của mô hình là tập các phương án thỏa mãn mọi ràng buộc và điều kiện miền biến. Vì có điều kiện nguyên, miền này thường gồm những điểm rời rạc hoặc những lát liên tục tách rời nhau.

Điểm khác biệt quan trọng so với quy hoạch tuyến tính liên tục là một phương án có tọa độ phân số có thể không thuộc miền khả thi của mô hình nguyên, dù nó thỏa tất cả bất đẳng thức tuyến tính.

## 4. Mã hóa các quy tắc lựa chọn bằng biến nhị phân

Biến nhị phân cho phép chuyển các quy tắc nghiệp vụ thành công thức đại số.

### 4.1. Chọn tối đa một phương án

Nếu có \(n\) phương án và \(z_i=1\) khi chọn phương án \(i\), điều kiện chọn tối đa một phương án là

\[
\boxed{\sum_{i=1}^{n}z_i\le1.}
\]

Điều kiện chọn đúng một phương án là

\[
\boxed{\sum_{i=1}^{n}z_i=1.}
\]

Điều kiện phải chọn ít nhất một phương án là

\[
\sum_{i=1}^{n}z_i\ge1.
\]

### 4.2. Hai lựa chọn loại trừ nhau

Nếu không thể đồng thời chọn A và B:

\[
\boxed{z_A+z_B\le1.}
\]

Vì mỗi biến chỉ nhận 0 hoặc 1, ràng buộc này loại trường hợp cả hai cùng bằng 1.

### 4.3. Một lựa chọn phụ thuộc lựa chọn khác

Nếu A chỉ được chọn khi B cũng được chọn:

\[
\boxed{z_A\le z_B.}
\]

Nếu \(z_A=1\), bất đẳng thức buộc \(z_B=1\). Nếu \(z_A=0\), B có thể được chọn hoặc không.

Nếu chọn A thì phải chọn cả B và C:

\[
z_A\le z_B,\qquad z_A\le z_C.
\]

### 4.4. Liên kết biến liên tục với quyết định bật/tắt

Giả sử \(y\) là lượng tài nguyên cấp cho một dịch vụ và \(z\) cho biết dịch vụ có được kích hoạt hay không. Nếu lượng tài nguyên tối đa là \(U\), ta viết

\[
\boxed{0\le y\le Uz,\qquad z\in\{0,1\}.}
\]

- Nếu \(z=0\), ràng buộc buộc \(y=0\).
- Nếu \(z=1\), ta cho phép \(0\le y\le U\).

Nếu dịch vụ khi đã bật phải nhận ít nhất \(L\) đơn vị tài nguyên, có thể thêm

\[
y\ge Lz.
\]

Kết hợp hai ràng buộc:

\[
Lz\le y\le Uz.
\]

Khi \(z=0\), \(y=0\); khi \(z=1\), \(L\le y\le U\).

### 4.5. Chi phí cố định khi kích hoạt

Giả sử mỗi đơn vị tài nguyên có chi phí \(c\), còn việc mở dịch vụ phát sinh chi phí cố định \(F\). Dùng biến \(y\) cho lượng tài nguyên và \(z\) cho quyết định mở dịch vụ, tổng chi phí là

\[
\boxed{cy+Fz.}
\]

Ràng buộc \(y\le Uz\) bảo đảm không thể phân bổ tài nguyên nếu chưa kích hoạt dịch vụ. Đây là một mô hình thường gặp trong lập lịch, mở cơ sở, thuê máy chủ và lựa chọn cấu hình.

### 4.6. Mô hình hóa điều kiện hoặc

Giả sử phải thỏa ít nhất một trong hai điều kiện tuyến tính \(g_1(x)\le0\) hoặc \(g_2(x)\le0\). Có thể dùng biến nhị phân \(z\) và các hằng số đủ lớn \(M_1,M_2\):

\[
\begin{aligned}
g_1(x)&\le M_1z,\\
g_2(x)&\le M_2(1-z),\\
z&\in\{0,1\}.
\end{aligned}
\]

Nếu \(z=0\), điều kiện thứ nhất buộc \(g_1(x)\le0\); nếu \(z=1\), điều kiện thứ hai buộc \(g_2(x)\le0\). Điều kiện còn lại được nới lỏng bằng hằng số \(M\).

Cách mã hóa này chỉ đúng khi \(M_1,M_2\) đủ lớn để không vô tình loại phương án hợp lệ, nhưng cũng không nên chọn quá lớn. Hằng số quá lớn có thể làm mô hình yếu, gây sai số số học và khiến bộ giải chậm. Cần suy ra cận chặt từ miền biến nếu có thể.

## 5. Ví dụ hoàn chỉnh: bài toán ba lô 0–1

Một người có ba món đồ cần chọn để mang theo. Mỗi món chỉ được chọn hoặc bỏ:

| Món | Giá trị | Trọng lượng |
|---|---:|---:|
| 1 | 10 | 6 |
| 2 | 7 | 4 |
| 3 | 4 | 3 |

Sức chứa tối đa của ba lô là 9 đơn vị trọng lượng.

Đặt

\[
x_i=
\begin{cases}
1,&\text{nếu chọn món }i,\\
0,&\text{nếu bỏ món }i.
\end{cases}
\]

Mô hình tối đa hóa giá trị:

\[
\boxed{
\begin{aligned}
\max\quad &10x_1+7x_2+4x_3\\
\text{thỏa mãn}\quad
&6x_1+4x_2+3x_3\le9,\\
&x_1,x_2,x_3\in\{0,1\}.
\end{aligned}
}
\]

Ta xét các lựa chọn khả thi:

- Chọn món 1 và 3: trọng lượng \(6+3=9\), giá trị \(10+4=14\).
- Chọn món 2 và 3: trọng lượng \(4+3=7\), giá trị \(7+4=11\).
- Chọn riêng món 1: giá trị 10.
- Chọn riêng món 2 hoặc món 3: giá trị lần lượt 7 và 4.
- Không thể chọn đồng thời món 1 và 2 vì trọng lượng \(6+4=10>9\).

Do đó nghiệm nguyên tối ưu là

\[
\boxed{x^*=(1,0,1),\qquad z_{\mathrm{IP}}=14.}
\]

Giá trị 14 là kết quả tốt nhất trong các lựa chọn nguyên hợp lệ.

## 6. Nới lỏng liên tục là gì?

Để giải một bài toán nguyên, ta thường tạo một bài toán dễ hơn bằng cách bỏ điều kiện nguyên của các biến. Thao tác này gọi là **nới lỏng liên tục** (LP relaxation).

Với bài toán ba lô ở trên, ta thay

\[
x_i\in\{0,1\}
\]

bằng

\[
0\le x_i\le1.
\]

Bài toán nới lỏng trở thành:

\[
\boxed{
\begin{aligned}
\max\quad &10x_1+7x_2+4x_3\\
\text{thỏa mãn}\quad
&6x_1+4x_2+3x_3\le9,\\
&0\le x_1,x_2,x_3\le1.
\end{aligned}
}
\]

Bây giờ mô hình cho phép chọn một phần của món đồ. Chẳng hạn \(x_1=5/6\) có thể được hiểu là lấy năm phần sáu món 1 trong mô hình toán học, dù cách chọn đó không hợp lệ nếu món đồ không thể chia nhỏ.

Trong ví dụ này, tỷ lệ giá trị trên trọng lượng của món 2 là \(7/4=1{,}75\), món 1 là \(10/6=5/3\), món 3 là \(4/3\). Với bài toán ba lô phân số chỉ có một ràng buộc sức chứa, nghiệm LP tối ưu lấy các món theo thứ tự tỷ lệ giá trị/trọng lượng giảm dần. Vì vậy, ta lấy toàn bộ món 2 trước, rồi dùng phần sức chứa còn lại cho món 1:

\[
x_2=1,\qquad x_1=\frac56,\qquad x_3=0.
\]

Trọng lượng bằng

\[
4+6\cdot\frac56=9,
\]

và giá trị mục tiêu là

\[
7+10\cdot\frac56
=7+\frac{25}{3}
=\frac{46}{3}
\approx15{,}333.
\]

Vì vậy,

\[
\boxed{z_{\mathrm{LP}}=\frac{46}{3}>14=z_{\mathrm{IP}}.}
\]

Nới lỏng liên tục đạt giá trị lớn hơn vì nó được phép sử dụng phương án phân số mà bài toán nguyên cấm.

## 7. Vì sao nới lỏng tạo ra cận?

Khi bỏ điều kiện nguyên nhưng giữ nguyên các ràng buộc tuyến tính khác, mọi phương án nguyên khả thi vẫn là phương án khả thi của bài toán nới lỏng. Vì vậy:

\[
\boxed{\mathcal F_{\mathrm{IP}}\subseteq\mathcal F_{\mathrm{LP}}.}
\]

Bài toán nới lỏng tối ưu trên một miền lớn hơn hoặc bằng miền ban đầu. Hướng cận phụ thuộc vào chiều tối ưu.

### 7.1. Bài toán tối đa hóa

Với bài toán tối đa hóa, miền nới lỏng lớn hơn nên giá trị tối ưu không thể thấp hơn giá trị tối ưu nguyên:

\[
\boxed{z_{\mathrm{IP}}\le z_{\mathrm{LP}}.}
\]

Nghiệm LP là **cận trên** cho giá trị tối ưu của bài toán nguyên. Trong ví dụ ba lô:

\[
14\le15{,}333.
\]

Nghiệm LP không phải phương án nguyên hợp lệ, nhưng giá trị của nó cho biết không thể có nghiệm nguyên nào tốt hơn cận trên này.

### 7.2. Bài toán tối thiểu hóa

Với bài toán tối thiểu hóa, miền nới lỏng lớn hơn có thể chứa thêm phương án có chi phí thấp hơn. Do đó:

\[
\boxed{z_{\mathrm{LP}}\le z_{\mathrm{IP}}.}
\]

Nghiệm LP là **cận dưới** cho giá trị tối ưu nguyên.

### 7.3. Tóm tắt chiều của cận

| Loại bài toán | Quan hệ | Vai trò của nghiệm LP |
|---|---|---|
| Tối đa hóa | \(z_{\mathrm{IP}}\le z_{\mathrm{LP}}\) | Cận trên |
| Tối thiểu hóa | \(z_{\mathrm{LP}}\le z_{\mathrm{IP}}\) | Cận dưới |

Cần phân biệt giá trị mục tiêu và phương án. Nghiệm LP có thể cung cấp một cận rất hữu ích dù vector nghiệm của nó không thỏa điều kiện nguyên.

Nếu bài toán nới lỏng không có phương án khả thi thì bài toán nguyên cũng không có, vì mọi phương án nguyên khả thi phải thuộc miền LP. Ngược lại, LP có phương án khả thi không bảo đảm bài toán nguyên có phương án khả thi. Chẳng hạn, hệ \(2x=1\) có nghiệm LP \(x=1/2\), nhưng không có nghiệm nếu yêu cầu \(x\in\mathbb Z\).

## 8. Khoảng cách nguyên (integrality gap)

Sự khác nhau giữa giá trị tối ưu của bài toán nguyên và bài toán nới lỏng được gọi là **integrality gap**.

Với bài toán tối đa hóa có giá trị tối ưu nguyên dương, có thể dùng tỷ số

\[
\boxed{
\text{Gap ratio}=\frac{z_{\mathrm{LP}}}{z_{\mathrm{IP}}}\ge1.
}
\]

Ta cũng có thể xem xét khoảng cách cộng:

\[
z_{\mathrm{LP}}-z_{\mathrm{IP}}\ge0.
\]

Với bài toán tối thiểu hóa có giá trị tối ưu dương, một quy ước tỷ số thường dùng là

\[
\frac{z_{\mathrm{IP}}}{z_{\mathrm{LP}}}\ge1.
\]

Cách định nghĩa tỷ số cần được nêu rõ vì tài liệu có thể dùng quy ước khác nhau. Khi giá trị tối ưu bằng 0 hoặc có thể âm, tỷ số không còn phù hợp; khi đó nên dùng chênh lệch cộng hoặc một định nghĩa được quy định riêng.

Trong ví dụ ba lô:

\[
z_{\mathrm{LP}}=\frac{46}{3},\qquad z_{\mathrm{IP}}=14.
\]

Khoảng cách cộng là

\[
\frac{46}{3}-14=\frac43.
\]

Tỷ số là

\[
\frac{z_{\mathrm{LP}}}{z_{\mathrm{IP}}}
=\frac{46/3}{14}
=\frac{23}{21}
\approx1{,}0952.
\]

Nới lỏng có cận trên cao hơn nghiệm nguyên khoảng 9,52% theo tỷ số này. Khoảng cách càng nhỏ thì cận LP thường càng hữu ích để đánh giá chất lượng nghiệm nguyên.

## 9. Vì sao không thể chỉ làm tròn nghiệm LP?

Một cách nghĩ tự nhiên là giải bài toán LP rồi làm tròn các biến phân số về 0 hoặc 1. Cách này không bảo đảm giữ tính khả thi hoặc đạt nghiệm tốt.

Trong ví dụ ba lô, nghiệm LP là

\[
(x_1,x_2,x_3)=\left(\frac56,1,0\right).
\]

Nếu làm tròn \(x_1=5/6\) lên 1, ta nhận được \((1,1,0)\), có trọng lượng

\[
6+4=10>9,
\]

nên vi phạm sức chứa.

Nếu làm tròn \(x_1\) xuống 0, ta được \((0,1,0)\), giá trị chỉ bằng 7, thấp hơn nghiệm nguyên tối ưu 14.

Vì vậy, làm tròn có thể:

- Tạo ra phương án vi phạm ràng buộc.
- Tạo ra phương án khả thi nhưng chất lượng thấp.
- Không tận dụng được cấu trúc tổ hợp của bài toán.

Một thuật toán làm tròn có bảo đảm cần được thiết kế theo cấu trúc cụ thể của bài toán và phải có chứng minh về tính khả thi cũng như chất lượng nghiệm. Không có quy tắc làm tròn chung nào giải quyết đúng mọi bài toán nguyên.

## 10. Dùng nới lỏng trong branch-and-bound

Một phương pháp phổ biến để giải quy hoạch nguyên là **branch-and-bound** (phân nhánh và cận). Ý tưởng là dùng nghiệm LP để tạo cận, sau đó chia bài toán thành các bài toán con để loại dần những vùng không thể chứa nghiệm tốt hơn.

Quy trình khái quát:

1. Giải bài toán LP relaxation của mô hình hiện tại.
2. Nếu LP không khả thi, loại nút hiện tại.
3. Nếu nghiệm LP thỏa mọi điều kiện nguyên, nó là nghiệm nguyên khả thi và có thể cập nhật nghiệm tốt nhất đã tìm.
4. Nếu có biến nguyên phân số, chọn một biến để phân nhánh.
5. Với biến nguyên \(x_j=2{,}4\), tạo hai nhánh:
   \[
   x_j\le2,\qquad x_j\ge3.
   \]
6. Giải các bài toán LP con và dùng cận để loại nhánh không thể cải thiện nghiệm tốt nhất đã biết.
7. Tiếp tục cho đến khi mọi nhánh đã được xử lý hoặc loại bằng một quy tắc hợp lệ.

Với bài toán tối đa hóa, nếu cận trên của một nút không vượt giá trị nghiệm nguyên tốt nhất hiện có, nút đó có thể bị loại. Với bài toán tối thiểu hóa, nếu cận dưới của nút không tốt hơn nghiệm nguyên tốt nhất hiện có, nút cũng có thể bị loại.

Một số bộ giải còn bổ sung **cutting planes** (mặt phẳng cắt): thêm ràng buộc tuyến tính hợp lệ cho mọi nghiệm nguyên nhưng loại bỏ một phần miền phân số. Những ràng buộc này làm LP relaxation chặt hơn mà không loại mất nghiệm nguyên hợp lệ.

Branch-and-bound là một khung tìm kiếm chính xác. Trong trường hợp xấu nhất, số nút có thể tăng rất lớn; tuy nhiên, cận tốt và mô hình chặt thường giúp loại nhiều nhánh sớm.

## 11. Khi nào nới lỏng liên tục cho nghiệm nguyên chính xác?

Có những bài toán mà nghiệm tối ưu của LP relaxation tự động nguyên. Khi đó, nới lỏng liên tục không làm thay đổi giá trị tối ưu và ta có thể giải bài toán nguyên bằng một bộ giải LP.

Một điều kiện đủ quan trọng liên quan đến **tính đơn môđun toàn phần** (total unimodularity, TU).

Ma trận \(A\) được gọi là totally unimodular nếu định thức của mọi ma trận con vuông của \(A\) chỉ nhận một trong ba giá trị:

\[
\{-1,0,1\}.
\]

Với mô hình dạng

\[
Ax\le b,\qquad x\ge0,
\]

nếu \(A\) là totally unimodular và \(b\) có các phần tử nguyên, các đỉnh của miền đa diện tương ứng là điểm nguyên. Khi bài toán LP có nghiệm tối ưu đạt tại một đỉnh, sẽ tồn tại một nghiệm LP tối ưu nguyên.

Điều này tạo ra một lớp bài toán mà ta không cần phân nhánh để ép nghiệm nguyên.

Các cấu trúc thường có tính TU hoặc có liên hệ với tính chất này gồm một số mô hình luồng trên mạng và ghép cặp hai phía. Tuy nhiên, không phải mọi ma trận ràng buộc của bài toán đồ thị đều tự động có tính TU; cần kiểm tra cấu trúc cụ thể.

### 11.1. Ví dụ: bài toán luồng trên mạng

Trong bài toán luồng, các ràng buộc bảo toàn luồng tại nút có dạng tổng luồng vào bằng tổng luồng ra. Ma trận liên thuộc nút-cạnh của đồ thị có hướng là một ma trận totally unimodular.

Nếu dung lượng cạnh và lượng cung/cầu đều là số nguyên, mô hình luồng tuyến tính có thể có nghiệm tối ưu nguyên. Vì vậy, dù ta giải bằng LP liên tục, kết quả luồng trên từng cạnh vẫn là số nguyên trong điều kiện tiêu chuẩn.

Đây là một ví dụ quan trọng cho thấy nới lỏng liên tục không phải lúc nào cũng tạo ra nghiệm phân số. Cấu trúc toán học của ràng buộc có thể bảo đảm tính nguyên của nghiệm tối ưu.

## 12. Độ khó tính toán của tối ưu rời rạc

Quy hoạch tuyến tính có các thuật toán giải hiệu quả theo nghĩa lý thuyết trong mô hình chuẩn. Ngược lại, quy hoạch nguyên tuyến tính tổng quát có thể rất khó.

Bài toán ba lô 0–1 là một ví dụ kinh điển của bài toán tối ưu tổ hợp NP-hard. Khi số biến nhị phân tăng, số tổ hợp lựa chọn tiềm năng có thể lên đến \(2^n\).

Điều này không có nghĩa mọi bài toán nguyên đều khó như nhau. Một số cấu trúc đặc biệt, chẳng hạn luồng mạng hoặc ghép cặp hai phía, có thuật toán chuyên biệt hiệu quả. Một số bài toán có thể giải tốt trong thực tế nhờ cận chặt, cấu trúc thưa, hoặc số biến nguyên nhỏ.

Nới lỏng LP có vai trò quan trọng vì:

- Thường giải nhanh hơn bài toán nguyên.
- Cung cấp cận trên hoặc cận dưới để đánh giá nghiệm.
- Hỗ trợ branch-and-bound và các phương pháp phân nhánh.
- Giúp phát hiện mô hình quá yếu nếu khoảng cách nguyên lớn.
- Có thể gợi ý nghiệm ban đầu hoặc cấu trúc cho thuật toán làm tròn chuyên biệt.

Tuy nhiên, nghiệm LP không tự động là nghiệm triển khai được, và cận LP yếu có thể khiến quá trình giải nguyên tốn nhiều thời gian.

## 13. Cách làm mô hình rời rạc chặt hơn

Một mô hình đúng về logic nhưng có các cận quá lỏng có thể rất khó giải. Một số nguyên tắc giúp cải thiện mô hình:

1. **Dùng đúng miền biến:** số lượng đối tượng dùng biến nguyên; quyết định có/không dùng biến nhị phân; lượng tài nguyên có thể chia nhỏ dùng biến liên tục.
2. **Đưa cận hợp lý:** nếu biết số lượng tối đa là \(U\), hãy viết rõ \(x\le U\).
3. **Tránh hằng số Big-M quá lớn:** suy ra \(M\) từ cận thực tế của biến và ràng buộc.
4. **Mã hóa logic trực tiếp:** dùng các ràng buộc nhị phân đơn giản như \(z_A\le z_B\) hoặc \(z_A+z_B\le1\) khi phù hợp.
5. **Kiểm tra đơn vị và ngữ nghĩa:** bảo đảm mỗi phương trình phản ánh đúng lượng tài nguyên hoặc điều kiện nghiệp vụ.
6. **Tìm cận dưới và cận trên:** cận tốt giúp bộ giải loại nhánh sớm hơn.
7. **Xem xét cấu trúc đặc biệt:** mạng, luồng, ghép cặp và ma trận TU có thể cho phép giải bằng LP mà vẫn nhận nghiệm nguyên.

Một mô hình chặt không chỉ làm bộ giải nhanh hơn; nó còn giúp người đọc hiểu rõ những giới hạn thực sự của hệ thống.

## 14. Quy trình mô hình hóa và đánh giá nới lỏng

Khi giải một bài toán tối ưu rời rạc, có thể làm theo trình tự:

1. Xác định quyết định nào là lựa chọn có/không, quyết định nào là số lượng, quyết định nào là đại lượng liên tục.
2. Đặt biến và ghi rõ miền giá trị của từng biến.
3. Viết hàm mục tiêu theo các biến quyết định.
4. Chuyển giới hạn tài nguyên, phụ thuộc và loại trừ thành ràng buộc.
5. Kiểm tra một vài phương án bằng cách thay trực tiếp vào mô hình.
6. Tạo LP relaxation bằng cách thay điều kiện nguyên bằng miền liên tục thích hợp.
7. So sánh giá trị tối ưu LP với nghiệm nguyên đã tìm để hiểu chất lượng cận.
8. Nếu cần nghiệm chính xác, dùng bộ giải nguyên hoặc phương pháp branch-and-bound/cutting planes.
9. Nếu muốn dùng làm tròn, phải kiểm tra tính khả thi và có bảo đảm riêng cho cấu trúc bài toán.
10. Báo cáo cả phương án, giá trị mục tiêu, mức sử dụng tài nguyên và cận tối ưu nếu có.

Với bài toán tối đa hóa, một nghiệm nguyên khả thi cho cận dưới của giá trị tối ưu, còn LP relaxation cho cận trên. Với bài toán tối thiểu hóa, nghiệm nguyên khả thi cho cận trên của chi phí tối ưu, còn LP relaxation cho cận dưới. Khi hai cận bằng nhau, ta đã chứng minh được nghiệm nguyên hiện tại là tối ưu toàn cục.

## 15. Những nhầm lẫn thường gặp

- **Dùng biến liên tục cho số lượng không thể chia nhỏ:** mô hình có thể đề xuất 2,5 máy chủ hoặc 0,4 tính năng.
- **Cho rằng mọi biến phải nguyên:** nhiều đại lượng tài nguyên vẫn là liên tục; chỉ các quyết định thực sự rời rạc mới cần điều kiện nguyên.
- **Nhầm nghiệm LP với nghiệm nguyên:** nghiệm phân số của relaxation thường không hợp lệ với bài toán gốc.
- **Đảo chiều cận:** LP cho cận trên trong tối đa hóa và cận dưới trong tối thiểu hóa.
- **Làm tròn tùy ý:** làm tròn có thể vi phạm ràng buộc hoặc tạo nghiệm chất lượng thấp.
- **Chọn Big-M quá lớn:** có thể làm relaxation yếu và gây vấn đề số học.
- **Cho rằng LP relaxation luôn có khoảng cách nguyên dương:** một số mô hình có cấu trúc nguyên nên nghiệm LP đã nguyên.
- **Cho rằng một nghiệm LP khả thi bảo đảm bài toán nguyên khả thi:** điều đó không đúng; miền nguyên có thể không chứa điểm nào.
- **Cho rằng mọi bài toán nguyên đều không thể giải thực tế:** cấu trúc, kích thước và chất lượng mô hình quyết định độ khó thực tế.
- **Chỉ báo cáo giá trị mục tiêu:** cần kiểm tra phương án có thỏa mọi điều kiện và có đúng kiểu quyết định thực tế hay không.

## 16. Bài tập tự kiểm tra

**Bài 1.** Một nhóm có thể chọn tối đa một trong ba nhà cung cấp. Đặt biến nhị phân \(z_1,z_2,z_3\). Viết ràng buộc biểu diễn điều kiện này và điều kiện phải chọn đúng một nhà cung cấp.

**Bài 2.** Một dịch vụ chỉ được cấp tài nguyên \(y\) nếu được kích hoạt bằng biến nhị phân \(z\). Biết \(0\le y\le100\). Viết ràng buộc liên kết hai biến.

**Bài 3.** Một bài toán tối đa hóa có giá trị tối ưu nguyên là 80 và giá trị tối ưu của LP relaxation là 92. Hãy tính khoảng cách cộng và tỷ số integrality gap theo quy ước \(z_{\mathrm{LP}}/z_{\mathrm{IP}}\).

**Bài 4.** Một bài toán tối thiểu hóa có nghiệm tối ưu LP bằng 15 và nghiệm tối ưu nguyên bằng 18. Giá trị LP đóng vai trò cận nào?

**Bài 5.** Vì sao nghiệm LP \((x_1,x_2)=(0{,}5,1)\) của một bài toán chọn hai dự án có thể không phải phương án hợp lệ? Nêu một lý do khiến làm tròn nghiệm này không bảo đảm tối ưu.

**Bài 6.** Mô tả hai nhánh được tạo khi branch-and-bound chọn biến nguyên \(x_j=3{,}7\).

**Bài 7.** Phát biểu một điều kiện đủ liên quan đến ma trận totally unimodular để LP relaxation có nghiệm tối ưu nguyên.

**Bài 8.** Vì sao LP relaxation của bài toán tối đa hóa có thể dùng làm cận trên cho bài toán nguyên?

**Đáp án kiểm tra:**

- Bài 1: Tối đa một nhà cung cấp:
  \[
  z_1+z_2+z_3\le1.
  \]
  Chọn đúng một:
  \[
  z_1+z_2+z_3=1,\qquad z_i\in\{0,1\}.
  \]

- Bài 2:
  \[
  0\le y\le100z,\qquad z\in\{0,1\}.
  \]
  Khi \(z=0\), \(y=0\); khi \(z=1\), tài nguyên có thể nằm trong \([0,100]\).

- Bài 3: Khoảng cách cộng là \(92-80=12\). Tỷ số là
  \[
  \frac{92}{80}=1{,}15.
  \]

- Bài 4: Đây là bài toán tối thiểu hóa nên giá trị LP bằng 15 là cận dưới cho giá trị tối ưu nguyên 18.

- Bài 5: Biến chọn dự án thường phải thuộc \(\{0,1\}\), nên \(x_1=0{,}5\) không biểu diễn quyết định chọn/bỏ hợp lệ. Làm tròn lên có thể vi phạm ngân sách; làm tròn xuống có thể bỏ mất một tổ hợp có giá trị cao. Không có bảo đảm tối ưu chung nếu không có thuật toán làm tròn phù hợp.

- Bài 6: Tạo hai nhánh:
  \[
  x_j\le3,\qquad x_j\ge4.
  \]
  Hai nhánh bao phủ mọi giá trị nguyên có thể của \(x_j\).

- Bài 7: Nếu ma trận ràng buộc là totally unimodular và vector vế phải nguyên, các đỉnh của miền đa diện là nguyên. Khi LP có nghiệm tối ưu đạt tại một đỉnh, tồn tại nghiệm tối ưu nguyên.

- Bài 8: Miền khả thi nguyên là tập con của miền khả thi LP relaxation. Bài toán tối đa hóa trên tập lớn hơn không thể có giá trị tối ưu nhỏ hơn, nên \(z_{\mathrm{IP}}\le z_{\mathrm{LP}}\).

Tối ưu rời rạc mô hình hóa các quyết định không thể chia nhỏ bằng biến nguyên và biến nhị phân. Nới lỏng liên tục mở rộng miền khả thi để tạo một bài toán dễ giải hơn và cung cấp cận cho bài toán gốc. Giá trị của cận phụ thuộc vào khoảng cách nguyên; cấu trúc như tính đơn môđun toàn phần có thể làm khoảng cách này bằng 0, còn các mô hình tổng quát thường cần branch-and-bound hoặc phương pháp nguyên chuyên biệt để tìm nghiệm hợp lệ và chứng minh tối ưu.
