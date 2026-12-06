# Xác suất có điều kiện và điều kiện xác định

Trong nhiều bài toán, ta biết thêm một thông tin trước khi đánh giá khả năng xảy ra của một sự kiện. Ví dụ, xác suất một chuyến bay bị trễ có thể thay đổi khi biết thời tiết xấu; xác suất một sản phẩm bị lỗi có thể thay đổi khi biết sản phẩm đến từ một dây chuyền cụ thể. Khi đã biết một sự kiện \(B\) xảy ra, ta cần tính xác suất của sự kiện \(A\) trong bối cảnh thông tin mới đó. Đây là **xác suất có điều kiện**.

Điều kiện \(B\) làm thay đổi tập kết quả đang được xét. Ta chỉ còn quan tâm đến các kết quả thuộc \(B\), rồi xác định phần trong số đó đồng thời thuộc \(A\). Cách nhìn này giúp mô hình hóa việc cập nhật thông tin, đánh giá rủi ro, phân tích dữ liệu và suy luận trong các hệ thống có nhiều điều kiện.

## 1. Không gian mẫu và sự kiện

Một phép thử ngẫu nhiên có **không gian mẫu** \(\Omega\), là tập hợp tất cả kết quả có thể xảy ra. Một **sự kiện** là tập con của \(\Omega\).

Ví dụ, khi gieo một con xúc xắc cân đối:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Gọi:

- \(A\): sự kiện xuất hiện số lớn hơn 3, nên \(A=\{4,5,6\}\).
- \(B\): sự kiện xuất hiện số chẵn, nên \(B=\{2,4,6\}\).

Giao \(A\cap B=\{4,6\}\) là sự kiện cả A và B cùng xảy ra. Hợp \(A\cup B\) là sự kiện ít nhất một trong hai sự kiện xảy ra.

Trong mô hình các kết quả đồng khả năng, xác suất của một sự kiện \(A\) là:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

Với xúc xắc cân đối, \(P(A)=3/6=1/2\) và \(P(B)=3/6=1/2\).

## 2. Định nghĩa xác suất có điều kiện

Giả sử \(A\) và \(B\) là hai sự kiện, trong đó \(P(B)>0\). **Xác suất của A với điều kiện B đã xảy ra**, ký hiệu \(P(A\mid B)\), được định nghĩa bởi:

\[
\boxed{
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
}
\]

Trong công thức:

- \(B\) là sự kiện điều kiện, tức thông tin đã biết là đúng.
- \(A\) là sự kiện ta muốn đánh giá sau khi đã biết B.
- \(A\cap B\) là trường hợp cả điều kiện B và sự kiện A đều đúng.
- \(P(B)\) là xác suất của tập kết quả còn được xét sau khi áp dụng điều kiện.

Điều kiện \(P(B)>0\) bảo đảm phép chia được xác định. Nếu \(P(B)=0\), công thức cơ bản này không xác định.

### Diễn giải bằng không gian mẫu thu hẹp

Khi biết B đã xảy ra, các kết quả nằm ngoài B không còn phù hợp với thông tin hiện tại. Ta xem B như không gian kết quả mới. Trong không gian này, A chỉ xảy ra ở phần giao \(A\cap B\).

Với các kết quả đồng khả năng:

\[
P(A\mid B)=\frac{|A\cap B|}{|B|}.
\]

Vì vậy, mẫu số là số kết quả thỏa điều kiện B, không phải tổng số kết quả ban đầu.

### Ví dụ với xúc xắc

Tiếp tục ví dụ trên, \(A=\{4,5,6\}\) và \(B=\{2,4,6\}\). Ta có:

\[
A\cap B=\{4,6\}.
\]

Khi biết kết quả là số chẵn, chỉ còn ba khả năng 2, 4 và 6. Trong đó có hai kết quả lớn hơn 3:

\[
P(A\mid B)
=\frac{|A\cap B|}{|B|}
=\frac{2}{3}.
\]

Xác suất ban đầu \(P(A)=1/2\), nhưng sau khi biết B xảy ra, xác suất tăng thành \(2/3\). Thông tin điều kiện đã thay đổi cách đánh giá.

## 3. Xác suất có điều kiện không có tính đối xứng

Nói chung:

\[
P(A\mid B)\neq P(B\mid A).
\]

Lý do là hai xác suất dùng hai tập điều kiện khác nhau và có mẫu số khác nhau:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)},\qquad
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Ví dụ, vẫn với xúc xắc:

- \(A=\{1,2,3,4,5\}\): kết quả không phải 6.
- \(B=\{4,5,6\}\): kết quả ít nhất là 4.
- \(A\cap B=\{4,5\}\).

Khi biết B:

\[
P(A\mid B)=\frac{2}{3}.
\]

Khi biết A:

\[
P(B\mid A)=\frac{2}{5}.
\]

Hai giá trị khác nhau vì điều kiện đã biết khác nhau. Khi đọc ký hiệu, luôn xác định sự kiện ở bên phải dấu gạch đứng là điều kiện.

## 4. Các tính chất cơ bản

Với \(P(B)>0\), hàm \(P(\cdot\mid B)\) thỏa mãn các tính chất xác suất:

1. **Không âm:** \(P(A\mid B)\geq0\).
2. **Toàn bộ không gian điều kiện:** \(P(\Omega\mid B)=1\).
3. **Sự kiện rỗng:** \(P(\varnothing\mid B)=0\).
4. **Biến cố đối:** \(P(A^c\mid B)=1-P(A\mid B)\).
5. **Cộng trên các sự kiện rời nhau:** nếu \(A_1\cap A_2=\varnothing\), thì

\[
P(A_1\cup A_2\mid B)
=P(A_1\mid B)+P(A_2\mid B).
\]

Tổng quát, xác suất có điều kiện cũng thỏa tính cộng đếm được trên các họ sự kiện đôi một rời nhau.

Ta có thể kiểm tra tính chất biến cố đối trực tiếp:

\[
\begin{aligned}
P(A^c\mid B)
&=\frac{P(A^c\cap B)}{P(B)}\\
&=\frac{P(B)-P(A\cap B)}{P(B)}\\
&=1-P(A\mid B).
\end{aligned}
\]

Trong đó \(B\) được chia thành hai phần rời nhau: phần thuộc A và phần không thuộc A.

## 5. Quy tắc nhân xác suất

Từ định nghĩa xác suất có điều kiện, nhân hai vế với \(P(B)\), ta được:

\[
\boxed{
P(A\cap B)=P(A\mid B)P(B)
}
\]

Đây là **quy tắc nhân**. Nó diễn tả xác suất cả hai sự kiện cùng xảy ra bằng xác suất điều kiện của A khi B đã xảy ra nhân với xác suất B xảy ra.

Nếu \(P(A)>0\), cũng có thể viết:

\[
P(A\cap B)=P(B\mid A)P(A).
\]

Hai cách viết bằng nhau vì cùng biểu diễn \(P(A\cap B)\).

### Ví dụ: Rút hai viên bi không hoàn lại

Một hộp có 3 viên bi đỏ và 2 viên bi xanh. Rút ngẫu nhiên hai viên liên tiếp, không hoàn lại viên đầu. Gọi:

- \(A\): viên thứ nhất màu đỏ.
- \(B\): viên thứ hai màu đỏ.

Ta có:

\[
P(A)=\frac{3}{5}.
\]

Khi biết viên đầu đã đỏ, hộp còn 2 viên đỏ trong tổng số 4 viên. Do đó:

\[
P(B\mid A)=\frac{2}{4}=\frac{1}{2}.
\]

Áp dụng quy tắc nhân:

\[
P(A\cap B)
=P(A)P(B\mid A)
=\frac{3}{5}\cdot\frac{1}{2}
=\frac{3}{10}.
\]

Xác suất rút được hai viên đỏ là \(3/10\).

Ví dụ này cho thấy xác suất ở lần rút thứ hai phụ thuộc vào kết quả lần rút thứ nhất vì việc rút không hoàn lại làm thay đổi thành phần của hộp.

## 6. Quy tắc dây chuyền cho nhiều sự kiện

Với các sự kiện \(A_1,A_2,\ldots,A_n\), nếu các xác suất điều kiện cần thiết được xác định, quy tắc nhân mở rộng thành:

\[
\boxed{
\begin{aligned}
P(A_1\cap\cdots\cap A_n)
={}&P(A_1)\\
&\cdot P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\\
&\cdots\\
&\cdot P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
}
\]

Đây là **quy tắc dây chuyền**. Nó phân rã xác suất của một chuỗi sự kiện thành xác suất ban đầu và các xác suất có điều kiện theo lịch sử đã xảy ra.

Ví dụ, trong một quy trình kiểm tra ba công đoạn, xác suất cả ba công đoạn đều đạt có thể viết:

\[
P(A_1)P(A_2\mid A_1)
P(A_3\mid A_1\cap A_2).
\]

Không cần giả định các công đoạn độc lập. Mỗi bước được đánh giá theo điều kiện rằng tất cả bước trước đó đều đạt.

## 7. Phân hoạch không gian mẫu và công thức xác suất toàn phần

Một họ sự kiện \(B_1,B_2,\ldots,B_n\) là **phân hoạch** của không gian mẫu nếu:

- Các sự kiện đôi một rời nhau: \(B_i\cap B_j=\varnothing\) khi \(i\neq j\).
- Hợp của chúng bằng toàn bộ không gian mẫu: \(\bigcup_{i=1}^{n}B_i=\Omega\).
- Mỗi sự kiện điều kiện có xác suất dương khi dùng trong công thức điều kiện.

Khi đó, với mọi sự kiện A:

\[
A=(A\cap B_1)\cup\cdots\cup(A\cap B_n),
\]

và các phần giao này đôi một rời nhau. Theo tính cộng và quy tắc nhân:

\[
\boxed{
P(A)=\sum_{i=1}^{n}P(A\mid B_i)P(B_i)
}.
\]

Đây là **công thức xác suất toàn phần**. Công thức chia một sự kiện thành các trường hợp điều kiện loại trừ nhau và bao phủ mọi khả năng.

### Ví dụ: Sản phẩm từ hai dây chuyền

Một nhà máy có hai dây chuyền:

- Dây chuyền 1 sản xuất 60% sản lượng, tỷ lệ lỗi là 2%.
- Dây chuyền 2 sản xuất 40% sản lượng, tỷ lệ lỗi là 5%.

Chọn ngẫu nhiên một sản phẩm. Gọi \(D_1,D_2\) là sự kiện sản phẩm đến từ dây chuyền 1 hoặc 2; \(L\) là sự kiện sản phẩm bị lỗi.

Ta có:

\[
P(D_1)=0.6,\quad P(D_2)=0.4,
\]

\[
P(L\mid D_1)=0.02,\quad
P(L\mid D_2)=0.05.
\]

Hai dây chuyền tạo thành một phân hoạch của nguồn gốc sản phẩm. Theo công thức xác suất toàn phần:

\[
\begin{aligned}
P(L)
&=P(L\mid D_1)P(D_1)
 +P(L\mid D_2)P(D_2)\\
&=0.02\cdot0.6+0.05\cdot0.4\\
&=0.012+0.020\\
&=0.032.
\end{aligned}
\]

Tỷ lệ lỗi chung là 3,2%.

## 8. Định lý Bayes: đảo chiều điều kiện

Đôi khi ta biết kết quả A và muốn suy luận ngược lại điều kiện nào có khả năng tạo ra kết quả đó. Định lý Bayes cho phép tính \(P(B\mid A)\) từ \(P(A\mid B)\):

\[
P(B\mid A)=\frac{P(A\mid B)P(B)}{P(A)},
\]

với \(P(A)>0\). Nếu \(B_1,\ldots,B_n\) là một phân hoạch và \(A\) là sự kiện quan sát được:

\[
\boxed{
P(B_j\mid A)
=\frac{P(A\mid B_j)P(B_j)}
{\sum_{i=1}^{n}P(A\mid B_i)P(B_i)}
}.
\]

Tử số là xác suất vừa có điều kiện \(B_j\), vừa quan sát A. Mẫu số là xác suất A trong mọi trường hợp có thể.

### Ví dụ: Diễn giải kết quả xét nghiệm

Giả sử một bệnh có tỷ lệ hiện mắc 1% trong một nhóm người. Một xét nghiệm có:

- Độ nhạy 99%: người mắc bệnh có xác suất cho kết quả dương tính là 99%.
- Độ đặc hiệu 95%: người không mắc bệnh có xác suất cho kết quả âm tính là 95%.

Gọi \(D\) là sự kiện một người mắc bệnh, \(+\) là sự kiện xét nghiệm dương tính. Ta có:

\[
P(D)=0.01,\quad P(D^c)=0.99,
\]

\[
P(+\mid D)=0.99,\quad
P(+\mid D^c)=1-0.95=0.05.
\]

Trước tiên, tính xác suất xét nghiệm dương tính:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)+P(+\mid D^c)P(D^c)\\
&=0.99\cdot0.01+0.05\cdot0.99\\
&=0.0099+0.0495\\
&=0.0594.
\end{aligned}
\]

Áp dụng Bayes:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0.99\cdot0.01}{0.0594}\\
&=\frac{1}{6}\approx0.1667.
\end{aligned}
\]

Vậy trong mô hình giả định này, xác suất một người thực sự mắc bệnh khi có kết quả dương tính là khoảng 16,67%. Kết quả này thấp hơn nhiều so với độ nhạy 99% vì tỷ lệ mắc bệnh ban đầu thấp và vẫn có một tỷ lệ dương tính giả trong nhóm không mắc bệnh.

Ví dụ minh họa sự khác nhau giữa \(P(+\mid D)\) và \(P(D\mid +)\). Hai xác suất có điều kiện đảo chiều không thể thay thế cho nhau.

## 9. Độc lập và xác suất có điều kiện

Hai sự kiện A và B được gọi là **độc lập** nếu việc biết một sự kiện xảy ra không làm thay đổi xác suất của sự kiện còn lại. Khi \(P(B)>0\), điều này tương đương với:

\[
\boxed{P(A\mid B)=P(A)}.
\]

Định nghĩa đối xứng thường dùng là:

\[
\boxed{P(A\cap B)=P(A)P(B)}.
\]

Nếu A và B độc lập, ta cũng có \(P(B\mid A)=P(B)\) khi \(P(A)>0\).

### Ví dụ: Hai lần tung đồng xu độc lập

Tung một đồng xu cân đối hai lần. Gọi:

- \(A\): lần thứ nhất xuất hiện mặt ngửa.
- \(B\): lần thứ hai xuất hiện mặt ngửa.

Hai lần tung độc lập nên:

\[
P(A)=P(B)=\frac{1}{2},\qquad
P(B\mid A)=\frac{1}{2}.
\]

Do đó:

\[
P(A\cap B)=\frac{1}{2}\cdot\frac{1}{2}
=\frac{1}{4}.
\]

### Khi các sự kiện phụ thuộc

Trong ví dụ rút bi không hoàn lại, xác suất viên thứ hai đỏ sau khi viên thứ nhất đỏ là \(1/2\), trong khi xác suất viên đầu đỏ là \(3/5\). Vì:

\[
P(B\mid A)=\frac{1}{2}\neq\frac{3}{5}=P(B),
\]

nên hai sự kiện không độc lập.

Không nên kết luận hai sự kiện độc lập chỉ vì chúng mô tả hai thời điểm hoặc hai nhóm đối tượng khác nhau. Cần kiểm tra bằng công thức xác suất.

## 10. Điều kiện có xác suất bằng 0

Định nghĩa cơ bản:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}
\]

chỉ áp dụng trực tiếp khi \(P(B)>0\). Nếu \(P(B)=0\), mẫu số bằng 0 nên biểu thức không xác định.

Trong các mô hình rời rạc hữu hạn với mọi kết quả có xác suất dương, một sự kiện không rỗng có xác suất dương. Tuy nhiên, trong mô hình liên tục, một kết quả đơn lẻ có thể có xác suất bằng 0 dù vẫn có thể xuất hiện. Chẳng hạn, với một số thực được chọn đều trên đoạn \([0,1]\), xác suất nhận đúng một giá trị cố định bằng 0.

Khi cần điều kiện theo một giá trị liên tục cụ thể, ta thường dùng mật độ xác suất và xác suất có điều kiện được xây dựng theo lý thuyết nâng cao. Không thể đơn giản thay một sự kiện xác suất 0 vào công thức chia ở trên. Nội dung này vượt ra ngoài định nghĩa sơ cấp đang dùng trong bài.

## 11. Quy trình giải bài toán xác suất có điều kiện

Khi giải một bài toán, có thể thực hiện theo trình tự:

1. Xác định phép thử, không gian mẫu và các sự kiện liên quan.
2. Xác định rõ sự kiện nào là điều kiện đã biết, thường ký hiệu ở bên phải dấu gạch đứng.
3. Tìm giao giữa sự kiện cần tính và sự kiện điều kiện.
4. Kiểm tra xác suất của điều kiện có dương hay không.
5. Áp dụng \(P(A\mid B)=P(A\cap B)/P(B)\), hoặc quy tắc nhân nếu bài toán yêu cầu xác suất đồng thời.
6. Nếu điều kiện thuộc một phân hoạch, cân nhắc công thức xác suất toàn phần hoặc định lý Bayes.
7. Kiểm tra kết quả nằm trong đoạn \([0,1]\) và có diễn giải đúng điều kiện hay không.

### Bảng phân biệt các công thức

| Mục tiêu | Công thức | Ý nghĩa |
|---|---|---|
| Xác suất A khi biết B | \(P(A\mid B)=P(A\cap B)/P(B)\) | Thu hẹp vào điều kiện B |
| Xác suất cả A và B | \(P(A\cap B)=P(A\mid B)P(B)\) | Quy tắc nhân |
| Xác suất A qua các trường hợp \(B_i\) | \(P(A)=\sum_iP(A\mid B_i)P(B_i)\) | Xác suất toàn phần |
| Xác suất B khi đã quan sát A | \(P(B\mid A)=P(A\mid B)P(B)/P(A)\) | Định lý Bayes |
| A và B độc lập | \(P(A\cap B)=P(A)P(B)\) | Thông tin B không đổi xác suất A |

## 12. Ứng dụng trong khoa học máy tính

- **Phân loại dữ liệu:** bộ phân loại Bayes dùng xác suất có điều kiện để đánh giá khả năng một nhãn khi đã quan sát các đặc trưng.
- **Phát hiện lỗi:** xác suất lỗi của một thành phần có thể được cập nhật khi biết nhà cung cấp, lô sản xuất hoặc kết quả kiểm tra trước đó.
- **Mạng và hệ thống:** xác suất một dịch vụ gặp sự cố có thể được đánh giá khi biết một dịch vụ phụ thuộc đã ngừng hoạt động.
- **Phân tích thuật toán ngẫu nhiên:** xác suất một nhánh thực thi được chọn có thể được tính khi biết dữ liệu đầu vào thuộc một nhóm nhất định.
- **Cập nhật niềm tin:** định lý Bayes kết hợp thông tin ban đầu với dữ liệu quan sát để tính xác suất hậu nghiệm.

Trong các ứng dụng này, việc xác định đúng sự kiện điều kiện rất quan trọng. Nếu chọn sai mẫu số hoặc dùng nhầm xác suất có điều kiện đảo chiều, kết luận có thể sai dù phép tính số học chính xác.

## 13. Lỗi thường gặp

- **Đảo vị trí hai sự kiện:** \(P(A\mid B)\) nghĩa là A được xét khi B đã xảy ra; không phải B khi A xảy ra.
- **Dùng \(P(A)\) làm mẫu số:** mẫu số đúng là \(P(B)\), xác suất của điều kiện.
- **Quên lấy giao:** tử số phải là \(P(A\cap B)\), không phải chỉ \(P(A)\).
- **Coi xác suất có điều kiện luôn bằng xác suất ban đầu:** điều đó chỉ đúng trong trường hợp độc lập (với điều kiện có xác suất dương).
- **Cho rằng xác suất có điều kiện đối xứng:** nói chung \(P(A\mid B)\) khác \(P(B\mid A)\).
- **Dùng Bayes mà thiếu xác suất nền:** cần có \(P(B)\) và xác suất quan sát A trong các trường hợp để tính mẫu số.
- **Chia cho xác suất điều kiện bằng 0:** công thức cơ bản không xác định trong trường hợp này.
- **Diễn giải xác suất thành quan hệ nhân quả:** việc biết B làm thay đổi xác suất A không tự chứng minh B gây ra A.

## 14. Bài tập tự kiểm tra

**Bài 1.** Gieo một xúc xắc cân đối. Gọi A là sự kiện ra số lớn hơn 4 và B là sự kiện ra số chẵn. Tính \(P(A\mid B)\).

**Đáp án:** \(A=\{5,6\}\), \(B=\{2,4,6\}\), \(A\cap B=\{6\}\). Do đó:

\[
P(A\mid B)=\frac{1}{3}.
\]

**Bài 2.** Một hộp có 4 bi đỏ và 3 bi xanh. Rút hai viên liên tiếp không hoàn lại. Tính xác suất viên thứ hai đỏ khi biết viên thứ nhất xanh.

**Đáp án:** Sau khi rút một viên xanh, còn 4 viên đỏ trong tổng số 6 viên:

\[
P(\text{đỏ lần 2}\mid\text{xanh lần 1})=\frac{4}{6}=\frac{2}{3}.
\]

**Bài 3.** Cho \(P(A)=0.4\), \(P(B)=0.5\), \(P(A\cap B)=0.2\). Tính \(P(A\mid B)\) và cho biết A, B có độc lập không.

**Đáp án:**

\[
P(A\mid B)=\frac{0.2}{0.5}=0.4.
\]

Vì \(P(A\cap B)=0.4\cdot0.5=0.2=P(A)P(B)\), hai sự kiện độc lập.

**Bài 4.** Một sản phẩm đến từ dây chuyền 1 với xác suất 0.7 và dây chuyền 2 với xác suất 0.3. Tỷ lệ lỗi tương ứng là 1% và 4%. Tính xác suất một sản phẩm được chọn ngẫu nhiên bị lỗi.

**Đáp án:**

\[
P(L)=0.01\cdot0.7+0.04\cdot0.3=0.019.
\]

Xác suất sản phẩm bị lỗi là 1,9%.

**Bài 5.** Dùng dữ liệu Bài 4, nếu sản phẩm được chọn bị lỗi, xác suất sản phẩm đến từ dây chuyền 2 là bao nhiêu?

**Đáp án:** Theo Bayes:

\[
P(D_2\mid L)
=\frac{P(L\mid D_2)P(D_2)}{P(L)}
=\frac{0.04\cdot0.3}{0.019}
\approx0.6316.
\]

Xác suất hậu nghiệm xấp xỉ 63,16%.

**Bài 6.** Nếu \(P(B)=0\), có thể tính \(P(A\mid B)\) bằng công thức cơ bản hay không?

**Đáp án:** Không. Mẫu số bằng 0 nên công thức không xác định. Cần mô hình xác suất có điều kiện nâng cao nếu bài toán yêu cầu điều kiện trên sự kiện xác suất 0.

Khi sử dụng xác suất có điều kiện, hãy đọc rõ thông tin đã biết, xác định không gian kết quả còn phù hợp và dùng đúng sự kiện điều kiện ở mẫu số. Từ định nghĩa này, quy tắc nhân, xác suất toàn phần và định lý Bayes đều có thể được xây dựng một cách nhất quán.
