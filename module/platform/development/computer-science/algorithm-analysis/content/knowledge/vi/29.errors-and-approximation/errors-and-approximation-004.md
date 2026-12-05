# Điều kiện giá trị mục tiêu để tỉ số xấp xỉ có nghĩa

Trong phân tích thuật toán xấp xỉ, ta thường so sánh giá trị lời giải do thuật toán tạo ra với giá trị tối ưu. Với bài toán tối thiểu hóa, một thuật toán có thể được gọi là \(\alpha\)-xấp xỉ nếu chi phí của nó không vượt quá \(\alpha\) lần chi phí tối ưu. Với bài toán tối đa hóa, ta thường yêu cầu lợi ích đạt ít nhất \(1/\alpha\) giá trị tối ưu.

Cách so sánh bằng tỉ số rất trực quan, nhưng chỉ có ý nghĩa khi giá trị mục tiêu thỏa các điều kiện thích hợp. Nếu giá trị tối ưu bằng 0, phép chia cho OPT không xác định. Nếu giá trị tối ưu âm, chiều của bất đẳng thức và ý nghĩa “tốt hơn” của tỉ số có thể bị đảo lộn. Ngay cả khi mọi giá trị đều dương, việc cộng một hằng số tùy ý vào hàm mục tiêu cũng có thể làm tỉ số thay đổi mạnh dù thứ tự các lời giải không đổi.

Vì vậy, trước khi tuyên bố một thuật toán có tỉ lệ xấp xỉ \(\alpha\), cần kiểm tra miền giá trị của hàm mục tiêu, dấu của OPT, trường hợp OPT bằng 0 và ý nghĩa của mốc 0. Nếu tỉ số nhân không phù hợp, ta có thể dùng sai số cộng, bảo đảm hỗn hợp hoặc một thang đo tương đối có mẫu số được xác định rõ.

Bài học này thiết lập các điều kiện cho tỉ số xấp xỉ ở bài toán tối thiểu hóa và tối đa hóa, phân tích trường hợp mục tiêu bằng 0 hoặc âm, giải thích tính nhạy với phép tịnh tiến hàm mục tiêu, rồi xây dựng các cách đánh giá thay thế bằng ví dụ số.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Định nghĩa tỉ số xấp xỉ cho bài toán tối thiểu hóa và tối đa hóa.
- Giải thích vì sao điều kiện \(\mathrm{OPT}>0\) thường cần thiết cho bảo đảm nhân.
- Nhận biết vấn đề khi giá trị tối ưu bằng 0 hoặc âm.
- Phân biệt phép nhân hàm mục tiêu với phép cộng một hằng số.
- Giải thích vì sao tịnh tiến hàm mục tiêu có thể làm thay đổi tỉ số dù không đổi nghiệm tối ưu.
- Chọn sai số cộng khi tỉ số nhân không phù hợp.
- Dùng bảo đảm hỗn hợp dạng nhân cộng.
- Phân biệt tỉ số so với OPT với sai số tương đối so với một mục tiêu tham chiếu.
- Phân tích các bài toán có giá trị mục tiêu là lợi ích ròng hoặc chi phí có phần nền cố định.
- Kiểm tra điều kiện để một tuyên bố \(\alpha\)-xấp xỉ có ý nghĩa.
- Hiểu mối liên hệ giữa điều kiện giá trị mục tiêu và các lược đồ xấp xỉ.

## 2. Giá trị mục tiêu và lời giải tối ưu

### 2.1. Hàm mục tiêu

Một bài toán tối ưu có thể được mô tả bằng:

- Tập đầu vào \(I\).
- Tập lời giải khả thi \(\mathcal{F}(I)\).
- Hàm mục tiêu \(f_I(x)\) cho mỗi lời giải khả thi x.
- Quy tắc tối thiểu hóa hoặc tối đa hóa.

Với bài toán tối thiểu hóa:

\[
\mathrm{OPT}(I)=\min_{x\in\mathcal{F}(I)}f_I(x).
\]

Với bài toán tối đa hóa:

\[
\mathrm{OPT}(I)=\max_{x\in\mathcal{F}(I)}f_I(x).
\]

Ký hiệu OPT là giá trị mục tiêu của lời giải tối ưu, còn \(x^*\) là một lời giải đạt giá trị đó. Cần phân biệt lời giải tối ưu và giá trị tối ưu: nhiều lời giải khác nhau có thể cùng đạt một giá trị OPT.

### 2.2. Giá trị thuật toán

Gọi A là thuật toán xấp xỉ và \(x_A\) là lời giải mà nó trả về. Giá trị thuật toán là:

\[
A(I)=f_I(x_A).
\]

Nếu A luôn trả về một lời giải khả thi thì giá trị A phải được so sánh với OPT trên cùng đầu vào và cùng hàm mục tiêu.

Với bài toán tối thiểu hóa:

\[
A(I)\ge\mathrm{OPT}(I).
\]

Với bài toán tối đa hóa:

\[
A(I)\le\mathrm{OPT}(I).
\]

Hai quan hệ này xuất phát từ định nghĩa tối ưu. Chúng là cơ sở để xây dựng tỉ số xấp xỉ.

### 2.3. Điều kiện khả thi không thể bỏ qua

Một thuật toán không thể được gọi là xấp xỉ tốt chỉ vì giá trị số của nó đẹp. Lời giải phải thỏa tất cả ràng buộc của bài toán.

Ví dụ, trong bài toán đường đi ngắn nhất, một đường đi có tổng trọng số rất nhỏ nhưng đi qua cạnh không tồn tại không phải là lời giải khả thi. Trong bài toán ba lô, một tập vật phẩm vượt sức chứa không thể được dùng để tuyên bố đạt lợi ích cao.

Phân tích xấp xỉ so sánh các lời giải khả thi của cùng một bài toán.

## 3. Tỉ số xấp xỉ cho bài toán tối thiểu hóa

### 3.1. Định nghĩa

Với bài toán tối thiểu hóa có:

\[
0<\mathrm{OPT}(I),
\]

tỉ số của thuật toán A trên đầu vào I là:

\[
R_A(I)=\frac{A(I)}{\mathrm{OPT}(I)}.
\]

Do \(A(I)\ge\mathrm{OPT}(I)>0\), ta có:

\[
R_A(I)\ge1.
\]

Thuật toán A là \(\alpha\)-xấp xỉ nếu với mọi đầu vào hợp lệ trong lớp đang xét:

\[
\boxed{
A(I)\le\alpha\cdot\mathrm{OPT}(I)
}
\]

hay tương đương:

\[
\boxed{
\sup_I\frac{A(I)}{\mathrm{OPT}(I)}\le\alpha.
}
\]

Hệ số \(\alpha\ge1\). Giá trị càng gần 1 thì bảo đảm càng chặt.

### 3.2. Ví dụ

Giả sử chi phí tối ưu là 80 và thuật toán trả lời với chi phí 92:

\[
R_A=\frac{92}{80}=1.15.
\]

Trên đầu vào này, thuật toán tốn hơn tối ưu 15%.

Nếu chứng minh được với mọi đầu vào:

\[
A(I)\le1.2\mathrm{OPT}(I),
\]

thì A là thuật toán 1,2-xấp xỉ. Một phép đo trên một đầu vào chỉ cho biết tỉ số của đầu vào đó, chưa chứng minh bảo đảm cho mọi đầu vào.

### 3.3. Sai số tương đối

Với bài toán tối thiểu hóa và OPT dương, sai số tương đối so với tối ưu là:

\[
E_{\mathrm{rel}}
=
\frac{A(I)-\mathrm{OPT}(I)}{\mathrm{OPT}(I)}
=
R_A(I)-1.
\]

Nếu A là \(\alpha\)-xấp xỉ thì:

\[
E_{\mathrm{rel}}\le\alpha-1.
\]

Ví dụ, \(\alpha=1.1\) tương ứng với mức vượt chi phí tối ưu không quá 10%.

Cần phân biệt sai số tương đối này với sai số tuyệt đối:

\[
E_{\mathrm{abs}}=A(I)-\mathrm{OPT}(I).
\]

Sai số tuyệt đối đo chênh lệch theo đơn vị của hàm mục tiêu; sai số tương đối đo chênh lệch so với quy mô OPT.

## 4. Tỉ số xấp xỉ cho bài toán tối đa hóa

### 4.1. Định nghĩa

Với bài toán tối đa hóa, lời giải khả thi thỏa:

\[
A(I)\le\mathrm{OPT}(I).
\]

Nếu:

\[
0<A(I)\le\mathrm{OPT}(I),
\]

một quy ước phổ biến là định nghĩa tỉ số:

\[
R_A(I)=\frac{\mathrm{OPT}(I)}{A(I)}\ge1.
\]

Thuật toán A là \(\alpha\)-xấp xỉ nếu:

\[
\boxed{
A(I)\ge\frac{\mathrm{OPT}(I)}{\alpha}
}
\]

với mọi đầu vào thuộc miền được bảo đảm.

Nếu \(\mathrm{OPT}(I)>0\) nhưng A trả giá trị bằng 0, bất đẳng thức \(A(I)\ge\mathrm{OPT}(I)/\alpha\) không thể đúng với bất kỳ \(\alpha\) hữu hạn nào. Vì vậy, điều kiện \(A(I)>0\) trong cách định nghĩa tỉ số cũng phải được bảo đảm, không chỉ điều kiện OPT dương.

### 4.2. Ví dụ

Giả sử lợi ích tối ưu là 120 và thuật toán đạt lợi ích 100:

\[
R_A=\frac{120}{100}=1.2.
\]

Thuật toán đạt:

\[
\frac{100}{120}=\frac56
\]

lợi ích tối ưu, tức khoảng 83,33%.

Nếu chứng minh được:

\[
A(I)\ge\frac{\mathrm{OPT}(I)}{1.25},
\]

thì A là thuật toán 1,25-xấp xỉ theo quy ước này.

### 4.3. Quy ước tỉ số phải được nêu rõ

Một số tài liệu dùng \(A(I)/\mathrm{OPT}(I)\le1\) cho bài toán tối đa hóa, rồi gọi giá trị đó là tỉ lệ đạt được. Cách viết này có thể dùng được, nhưng không nên trộn lẫn với quy ước tỉ số luôn lớn hơn hoặc bằng 1.

Khi báo cáo kết quả, hãy ghi bất đẳng thức bảo đảm trực tiếp. Ví dụ:

\[
A(I)\ge\mathrm{OPT}(I)/\alpha
\]

rõ nghĩa hơn chỉ ghi “tỉ lệ 1,2”.

## 5. Vì sao cần OPT dương?

### 5.1. Phép chia cần mẫu số khác 0

Tỉ số xấp xỉ dùng OPT làm mẫu số. Do đó, điều kiện tối thiểu để phép chia được xác định là:

\[
\mathrm{OPT}(I)\ne0.
\]

Tuy nhiên, để diễn giải hệ số xấp xỉ theo thứ tự thông thường, ta thường cần điều kiện mạnh hơn:

\[
\boxed{\mathrm{OPT}(I)>0.}
\]

Điều kiện dương giúp bảo đảm tỉ số của bài toán tối thiểu hóa hoặc tối đa hóa có hướng và thứ tự mong đợi.

### 5.2. OPT bằng 0

Giả sử bài toán tối thiểu hóa có:

\[
\mathrm{OPT}(I)=0
\]

nhưng thuật toán trả lời với chi phí:

\[
A(I)=5.
\]

Tỉ số:

\[
\frac{5}{0}
\]

không xác định.

Nếu viết bảo đảm nhân:

\[
A(I)\le\alpha\mathrm{OPT}(I),
\]

thì trên đầu vào này ta phải có:

\[
A(I)\le0.
\]

Điều đó buộc thuật toán phải trả lời đúng giá trị 0. Một bảo đảm nhân thuần không cho phép sai lệch dương dù nhỏ trên đầu vào có OPT bằng 0.

### 5.3. OPT bằng 0 không nhất thiết là vấn đề của thuật toán

Một số bài toán có trường hợp tối ưu bằng 0 một cách tự nhiên.

Ví dụ:

- Đường đi từ một đỉnh đến chính nó có độ dài 0.
- Một bài toán tối thiểu hóa số thao tác có thể không cần thao tác nào.
- Một hàm mất mát có thể bằng 0 khi dự đoán khớp hoàn toàn.
- Một bài toán tối đa hóa lợi ích có thể không có lợi ích dương nào khả thi.

Không nên loại các trường hợp này khỏi phân tích chỉ để tỉ số đẹp hơn, trừ khi miền đầu vào của bài toán được định nghĩa rõ là không chứa chúng.

### 5.4. Cách xử lý đầu vào có OPT bằng 0

Có thể chọn một trong các cách sau:

1. Chứng minh thuật toán nhận diện và trả về nghiệm tối ưu trên mọi trường hợp OPT bằng 0.
2. Phát biểu bảo đảm nhân chỉ trên lớp đầu vào có OPT dương, đồng thời nêu cách xử lý lớp còn lại.
3. Dùng sai số cộng hoặc bảo đảm hỗn hợp để bao gồm cả trường hợp OPT bằng 0.
4. Dùng một thang đo tương đối khác có mẫu số dương và có ý nghĩa với bài toán.

Cách chọn phụ thuộc mục tiêu nghiên cứu. Không nên âm thầm bỏ các trường hợp biên.

## 6. Vì sao OPT âm làm tỉ số mất ý nghĩa thông thường?

### 6.1. Tỉ số có thể đảo thứ tự

Xét bài toán tối thiểu hóa với hai lời giải:

\[
\mathrm{OPT}=-10,\qquad A=-8.
\]

Vì \(-10<-8\), nghiệm tối ưu tốt hơn A. Nhưng tỉ số:

\[
\frac{A}{\mathrm{OPT}}
=
\frac{-8}{-10}=0.8.
\]

Tỉ số nhỏ hơn 1, dù thuật toán có chi phí lớn hơn nghiệm tối ưu. Điều này trái với cách diễn giải thông thường của tỉ số xấp xỉ trong bài toán tối thiểu hóa.

### 6.2. Bài toán tối đa hóa cũng gặp vấn đề

Xét bài toán tối đa hóa có:

\[
\mathrm{OPT}=-8,\qquad A=-10.
\]

A kém hơn OPT vì \(-10<-8\). Nhưng:

\[
\frac{\mathrm{OPT}}{A}
=
\frac{-8}{-10}=0.8.
\]

Một lần nữa, tỉ số nhỏ hơn 1 không thể được diễn giải như một hệ số xấp xỉ thông thường.

### 6.3. Giá trị ròng thường có thể âm

Các bài toán lợi nhuận ròng, tiện ích ròng hoặc điểm số sau khi trừ phạt có thể có giá trị âm.

Ví dụ:

\[
\text{lợi ích ròng}
=
\text{doanh thu}
-
\text{chi phí}
-
\text{tiền phạt}.
\]

Nếu mọi phương án đều lỗ, OPT vẫn âm. Khi đó, một bảo đảm nhân trực tiếp trên lợi ích ròng có thể không phù hợp.

Có thể tách riêng doanh thu và chi phí, dùng mục tiêu chi phí tương đương có cận dưới hợp lý, hoặc dùng bảo đảm cộng. Phải bảo đảm phép biến đổi giữ đúng ý nghĩa của bài toán.

## 7. Tịnh tiến hàm mục tiêu làm thay đổi tỉ số

### 7.1. Cộng một hằng số không đổi nghiệm tối ưu

Giả sử mọi lời giải khả thi có giá trị:

\[
f'(x)=f(x)+C
\]

với cùng một hằng số C.

Thứ tự giữa các lời giải không đổi:

\[
f(x_1)\le f(x_2)
\iff
f'(x_1)\le f'(x_2).
\]

Vì vậy, nghiệm tối ưu vẫn giữ nguyên.

### 7.2. Nhưng tỉ số có thể thay đổi

Giả sử:

\[
\mathrm{OPT}=10,\qquad A=20.
\]

Tỉ số ban đầu:

\[
\frac{A}{\mathrm{OPT}}=2.
\]

Cộng 1000 vào mọi giá trị mục tiêu:

\[
\mathrm{OPT}'=1010,\qquad A'=1020.
\]

Tỉ số mới:

\[
\frac{A'}{\mathrm{OPT}'}
=
\frac{1020}{1010}
\approx1.0099.
\]

Nghiệm tối ưu và lời giải do thuật toán tạo ra không đổi, nhưng tỉ số đã thay đổi từ 2 xuống gần 1.

Do đó, tỉ số xấp xỉ phụ thuộc vào mốc 0 của hàm mục tiêu. Không thể tùy ý cộng một hằng số để làm cho tỉ số đẹp hơn rồi tuyên bố thuật toán có bảo đảm tốt hơn.

### 7.3. Nhân với hằng số dương thì sao?

Nếu nhân toàn bộ hàm mục tiêu với \(\lambda>0\):

\[
f'(x)=\lambda f(x),
\]

thì:

\[
\frac{\lambda A}{\lambda\mathrm{OPT}}
=
\frac{A}{\mathrm{OPT}}.
\]

Tỉ số không thay đổi.

Điều này cho thấy tỉ số nhân bất biến với việc đổi đơn vị bằng một hệ số dương, nhưng không bất biến với việc thêm một khoản nền cố định.

### 7.4. Ví dụ chi phí có phần nền

Giả sử một hệ thống có tổng chi phí gồm:

\[
\text{Tổng chi phí}
=
\text{chi phí nền cố định}
+
\text{chi phí xử lý}.
\]

Hai thuật toán có chi phí xử lý lần lượt là 10 và 20. Nếu cộng cùng 1000 đơn vị chi phí nền, tỉ số tổng chỉ khoảng 1,01 dù phần xử lý của thuật toán thứ hai tốn gấp đôi.

Nếu mục tiêu nghiên cứu là so sánh hiệu quả xử lý, cần đo phần chi phí xử lý hoặc giải thích rõ vì sao chi phí nền phải nằm trong hàm mục tiêu. Mốc 0 phải phản ánh đại lượng có ý nghĩa, không chỉ là lựa chọn đại số.

## 8. Sai số cộng khi tỉ số không phù hợp

### 8.1. Định nghĩa

Với bài toán tối thiểu hóa, sai số cộng của thuật toán là:

\[
E_{\mathrm{add}}(I)
=
A(I)-\mathrm{OPT}(I).
\]

Một bảo đảm sai số cộng có dạng:

\[
\boxed{
A(I)\le\mathrm{OPT}(I)+\varepsilon.
}
\]

Ở đây \(\varepsilon\ge0\) là một ngưỡng tuyệt đối theo đơn vị của hàm mục tiêu.

Với bài toán tối đa hóa:

\[
A(I)\ge\mathrm{OPT}(I)-\varepsilon.
\]

### 8.2. Khi nào sai số cộng hữu ích?

Sai số cộng phù hợp khi:

- OPT có thể bằng 0.
- Giá trị mục tiêu có thể âm.
- Đại lượng có một đơn vị tuyệt đối có ý nghĩa.
- Ứng dụng quan tâm chênh lệch không vượt quá một ngưỡng cụ thể.
- Không có một mốc dương tự nhiên để chia.

Ví dụ, một thuật toán lập lịch có thể bảo đảm thời gian hoàn thành không vượt tối ưu quá 2 mili giây. Nếu dung sai 2 mili giây là yêu cầu vận hành có ý nghĩa, bảo đảm cộng là phù hợp.

### 8.3. Hạn chế

Sai số cộng cố định có thể quá lỏng với đầu vào lớn và quá chặt với đầu vào nhỏ.

Ví dụ, sai số 5 đơn vị là đáng kể nếu OPT bằng 10 nhưng gần như không đáng kể nếu OPT bằng 1.000.000.

Vì vậy, cần chọn đơn vị và ngưỡng \(\varepsilon\) theo yêu cầu của ứng dụng.

## 9. Bảo đảm hỗn hợp nhân và cộng

### 9.1. Dạng hỗn hợp

Để bao phủ cả OPT nhỏ hoặc bằng 0 và OPT lớn, ta có thể dùng:

\[
\boxed{
A(I)\le\alpha\mathrm{OPT}(I)+\beta
}
\]

cho bài toán tối thiểu hóa, với \(\alpha\ge1\), \(\beta\ge0\).

Với bài toán tối đa hóa, một dạng tương ứng là:

\[
A(I)\ge\frac{\mathrm{OPT}(I)}{\alpha}-\beta.
\]

Hằng số cộng xử lý chi phí cố định; hệ số nhân kiểm soát phần chi phí tăng theo quy mô OPT.

### 9.2. Ví dụ

Giả sử thuật toán tối thiểu hóa thỏa:

\[
A(I)\le1.1\mathrm{OPT}(I)+3.
\]

Nếu OPT bằng 0, chi phí thuật toán không vượt 3. Nếu OPT bằng 100, chi phí không vượt 113. Nếu OPT bằng 10.000, chi phí không vượt 11.003.

Bảo đảm này có ý nghĩa trên cả vùng OPT nhỏ và lớn, nhưng vẫn cần xem 3 đơn vị cộng và hệ số 1,1 có phù hợp với đơn vị ứng dụng hay không.

### 9.3. Khi nào chuyển về bảo đảm nhân?

Nếu biết mọi đầu vào trong miền đang xét có:

\[
\mathrm{OPT}(I)\ge L>0,
\]

thì:

\[
\alpha\mathrm{OPT}(I)+\beta
\le
\left(\alpha+\frac{\beta}{L}\right)\mathrm{OPT}(I).
\]

Do đó bảo đảm hỗn hợp suy ra bảo đảm nhân với hệ số:

\[
\alpha'=\alpha+\frac{\beta}{L}.
\]

Cận dưới dương L phải được chứng minh cho toàn bộ lớp đầu vào. Nếu L phụ thuộc đầu vào và có thể tiến về 0, hệ số \(\alpha'\) có thể không bị chặn.

## 10. Dùng thang đo tương đối có mẫu số khác OPT

Đôi khi OPT có thể bằng 0 nhưng ứng dụng vẫn có một thang đo dương phù hợp.

Gọi \(B(I)>0\) là một đại lượng tham chiếu, chẳng hạn:

- Quy mô đầu vào.
- Tổng trọng số tuyệt đối của dữ liệu.
- Một ngân sách hoặc dung sai đã công bố.
- Một cận trên dương của quy mô mục tiêu.
- Một chuẩn vật lý có ý nghĩa.

Ta có thể định nghĩa sai số chuẩn hóa:

\[
E_{\mathrm{norm}}(I)
=
\frac{|A(I)-\mathrm{OPT}(I)|}{B(I)}.
\]

Nếu chứng minh được:

\[
E_{\mathrm{norm}}(I)\le\varepsilon,
\]

thì sai lệch không vượt quá \(\varepsilon\) lần thang đo tham chiếu.

### 10.1. Chọn B có ý nghĩa

B không được chọn tùy tiện chỉ để làm sai số nhỏ đi. Nó phải gắn với quy mô hoặc yêu cầu của bài toán và được định nghĩa trước khi đánh giá thuật toán.

Ví dụ, khi tính tổng các số thực, dùng:

\[
B=\sum_i|x_i|
\]

có thể phù hợp để chuẩn hóa sai số, miễn là B dương. Nếu mọi \(x_i=0\), B bằng 0 và cần xử lý riêng.

### 10.2. Phân biệt với tỉ số xấp xỉ

Tỉ số A/OPT đo chất lượng so với giá trị tối ưu. Sai số chuẩn hóa theo B đo độ lệch theo một thang đo khác.

Hai đại lượng có thể bổ sung cho nhau nhưng không thể thay thế nhau mà không đổi cách diễn giải.

## 11. Mục tiêu có thể âm: chọn lại cách biểu diễn

### 11.1. Dùng hàm mục tiêu không âm tương đương

Nếu bài toán có một đại lượng chi phí tự nhiên không âm, có thể tối ưu đại lượng đó thay vì lợi ích ròng âm.

Ví dụ, thay vì tối đa hóa lợi nhuận ròng có thể âm, bài toán có thể được mô hình hóa thành tối thiểu hóa chi phí tổng nếu hai mục tiêu thực sự tương đương trên cùng tập phương án.

Tuy nhiên, phải kiểm tra phép biến đổi có giữ nguyên thứ tự các lời giải và ý nghĩa của mục tiêu hay không.

### 11.2. Dịch bằng cận dưới đã biết

Giả sử có cận dưới chung:

\[
f(x)\ge L
\]

cho mọi lời giải khả thi. Có thể định nghĩa:

\[
g(x)=f(x)-L.
\]

Khi đó \(g(x)\ge0\). Nhưng tỉ số trên g đo mức vượt cận dưới L, không phải tỉ số trên f.

Nếu \(f(x)\) là lợi ích ròng, việc trừ L có thể tạo một đại lượng không âm nhưng làm thay đổi ý nghĩa kinh tế của hệ số xấp xỉ. Phải nêu rõ mốc L và giải thích tại sao khoảng cách đến L là đại lượng phù hợp.

### 11.3. Không dùng phép dịch tùy tiện

Nếu chọn một C đủ lớn để \(f(x)+C>0\), tỉ số mới phụ thuộc C. Khi C tăng, mọi tỉ số có thể tiến gần 1.

Vì vậy, chỉ được dùng phép dịch khi C có ý nghĩa được xác định bởi mô hình, không phải một hằng số tùy chọn để cải thiện con số.

## 12. Tỉ số xấp xỉ và lược đồ xấp xỉ

### 12.1. PTAS

Một lược đồ xấp xỉ thời gian đa thức (PTAS) nhận tham số \(\varepsilon>0\) và tạo lời giải:

- Với bài toán tối thiểu hóa:

\[
A_\varepsilon(I)\le(1+\varepsilon)\mathrm{OPT}(I).
\]

- Với bài toán tối đa hóa:

\[
A_\varepsilon(I)\ge
(1-\varepsilon)\mathrm{OPT}(I).
\]

Với \(0<\varepsilon<1\) cố định, thời gian chạy là đa thức theo kích thước đầu vào. Thời gian có thể tăng rất nhanh khi \(\varepsilon\) giảm.

Các bảo đảm nhân này thường giả định giá trị tối ưu nằm trong miền dương thích hợp hoặc các trường hợp OPT bằng 0 được xử lý riêng.

### 12.2. FPTAS

Một lược đồ xấp xỉ hoàn toàn đa thức (FPTAS) có thời gian chạy đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).

FPTAS thường dựa trên cách chuẩn hóa hoặc làm tròn các giá trị mục tiêu, nên điều kiện về dấu, miền số nguyên và quy mô mục tiêu rất quan trọng.

Không thể suy ra một FPTAS chỉ từ việc tồn tại một thuật toán có tỉ số xấp xỉ tốt. Cần chứng minh thời gian chạy theo cả hai tham số.

### 12.3. Sai số tương đối và hệ số xấp xỉ

Với bài toán tối thiểu hóa, bảo đảm:

\[
A_\varepsilon\le(1+\varepsilon)OPT
\]

tương đương:

\[
\frac{A_\varepsilon-OPT}{OPT}\le\varepsilon
\]

khi OPT dương.

Do đó, tham số \(\varepsilon\) là giới hạn sai số tương đối so với tối ưu. Nếu OPT bằng 0, biểu thức tương đối không còn xác định và cần xử lý riêng.

## 13. Kiểm tra điều kiện trước khi công bố tỉ số

Trước khi viết “thuật toán có hệ số xấp xỉ \(\alpha\)”, hãy kiểm tra:

| Câu hỏi | Điều kiện hoặc hành động |
|---|---|
| Đây là bài toán tối thiểu hóa hay tối đa hóa? | Nêu rõ chiều tối ưu |
| A có luôn trả về lời giải khả thi? | Chứng minh hoặc kiểm tra |
| OPT có luôn dương? | Nếu không, tách trường hợp OPT bằng 0 |
| Hàm mục tiêu có thể âm? | Nếu có, xem lại dạng bảo đảm |
| Mốc 0 có ý nghĩa tự nhiên? | Tránh phép dịch tùy tiện |
| Có chi phí nền cố định? | Xem xét tách phần nền hoặc dùng bảo đảm hỗn hợp |
| Mọi đầu vào có cùng đơn vị và hàm mục tiêu? | Đảm bảo phép so sánh nhất quán |
| Có hằng số cộng? | Nêu rõ nó độc lập với đầu vào |
| Tỉ số là bảo đảm xấu nhất hay kết quả thực nghiệm? | Phân biệt chứng minh và đo lường |

### 13.1. Trường hợp OPT dương nhưng tiến sát 0

Chỉ biết OPT dương với từng đầu vào chưa chắc đủ để bảo đảm một hệ số nhân hữu hạn nếu không có cận dưới dương đồng nhất.

Ví dụ, nếu:

\[
\mathrm{OPT}(I_n)=1/n
\]

và thuật toán có sai số cộng cố định 1, thì:

\[
\frac{A(I_n)}{\mathrm{OPT}(I_n)}
\]

có thể tăng theo n.

Vì vậy, cần phân biệt:

- OPT dương trên từng đầu vào.
- OPT bị chặn dưới bởi một hằng số dương độc lập với đầu vào.
- Sai số của thuật toán giảm theo cùng tốc độ với OPT.

Điều kiện thứ hai đặc biệt hữu ích khi muốn chuyển bảo đảm hỗn hợp thành bảo đảm nhân.

## 14. Ví dụ tổng hợp: so sánh hai thuật toán

Giả sử bài toán tối thiểu hóa có ba nhóm đầu vào.

| Đầu vào | OPT | Thuật toán A | Tỉ số A/OPT |
|---|---:|---:|---:|
| \(I_1\) | 100 | 110 | 1,10 |
| \(I_2\) | 10 | 13 | 1,30 |
| \(I_3\) | 0 | 2 | Không xác định |

Trên hai đầu vào có OPT dương, tỉ số lần lượt là 1,10 và 1,30. Nhưng trên \(I_3\), A có sai lệch cộng 2 so với tối ưu.

Không thể kết luận A là 1,3-xấp xỉ trên toàn bộ lớp đầu vào chỉ từ hai tỉ số đầu. Cần:

- Chứng minh A trả lời đúng giá trị 0 khi OPT bằng 0; hoặc
- Nêu bảo đảm nhân chỉ cho lớp OPT dương và thêm bảo đảm riêng cho lớp OPT bằng 0; hoặc
- Chứng minh bảo đảm hỗn hợp trên toàn bộ lớp.

Giả sử ta chứng minh:

\[
A(I)\le1.3OPT(I)+2.
\]

Khi đó:

- Với \(I_1\): cận trên là 132, A bằng 110.
- Với \(I_2\): cận trên là 15, A bằng 13.
- Với \(I_3\): cận trên là 2, A bằng 2.

Bảo đảm hỗn hợp mô tả được cả ba trường hợp.

## 15. Ví dụ mục tiêu lợi ích ròng

Giả sử một hệ thống chọn một phương án có doanh thu R và chi phí C. Mục tiêu là tối đa hóa lợi ích ròng:

\[
U=R-C.
\]

Có ba phương án khả thi:

| Phương án | Doanh thu | Chi phí | Lợi ích ròng |
|---|---:|---:|---:|
| X | 100 | 120 | -20 |
| Y | 150 | 160 | -10 |
| Z | 80 | 100 | -20 |

OPT là -10 tại phương án Y. Nếu thuật toán chọn X, lợi ích là -20.

Tỉ số thường dùng cho tối đa hóa:

\[
\frac{OPT}{A}
=
\frac{-10}{-20}=0.5.
\]

Tỉ số nhỏ hơn 1 không thể được diễn giải như hệ số xấp xỉ tối đa hóa thông thường. Hơn nữa, dịch mọi lợi ích ròng thêm một khoản cố định có thể làm tỉ số thay đổi dù phương án tối ưu vẫn là Y.

Trong trường hợp này, có thể:

- Báo cáo sai số lợi ích tuyệt đối: \(OPT-A=10\).
- Tách doanh thu và chi phí nếu mục tiêu nghiệp vụ cho phép.
- Dùng một thang đo lợi ích dương có ý nghĩa đã xác định.
- Phát biểu bảo đảm cộng thay vì bảo đảm nhân.

## 16. Quy trình chọn thước đo xấp xỉ

Một quy trình thực hành:

**Bước 1: Xác định hàm mục tiêu gốc.**

Viết chính xác đại lượng cần tối thiểu hóa hoặc tối đa hóa.

**Bước 2: Xác định miền giá trị.**

Chứng minh giá trị mục tiêu có thể dương, bằng 0 hay âm.

**Bước 3: Xác định ý nghĩa của mốc 0.**

Kiểm tra 0 có đại diện cho “không tốn chi phí”, “không có lợi ích” hoặc một trạng thái có ý nghĩa khác hay không.

**Bước 4: Kiểm tra khả năng chia cho OPT.**

Nếu OPT có thể bằng 0 hoặc âm, không dùng tỉ số nhân một cách máy móc.

**Bước 5: Xác định đơn vị và phần nền.**

Tách các khoản cố định nếu mục tiêu nghiên cứu chỉ quan tâm phần chi phí biến đổi; chỉ làm vậy khi phù hợp với bài toán.

**Bước 6: Chọn dạng bảo đảm.**

Chọn tỉ số nhân, sai số cộng, sai số chuẩn hóa hoặc bảo đảm hỗn hợp.

**Bước 7: Nêu miền đầu vào.**

Nếu bảo đảm nhân chỉ đúng khi OPT dương, hãy định nghĩa chính xác lớp đầu vào đó và xử lý các trường hợp còn lại.

**Bước 8: Chứng minh trên mọi đầu vào.**

Không suy ra bảo đảm xấu nhất từ một vài ví dụ thực nghiệm.

**Bước 9: Báo cáo các trường hợp biên.**

Bao gồm OPT bằng 0, OPT gần 0, giá trị âm và trường hợp không tồn tại lời giải khả thi.

## 17. Những lỗi thường gặp

- **Chia cho OPT mà không kiểm tra OPT khác 0.** Phép chia có thể không xác định.
- **Cho rằng OPT dương là điều kiện hình thức không quan trọng.** Dấu của OPT quyết định hướng và ý nghĩa tỉ số.
- **Dùng tỉ số với giá trị âm.** Tỉ số có thể nhỏ hơn 1 dù lời giải kém hơn tối ưu.
- **Bỏ qua trường hợp OPT bằng 0.** Bảo đảm nhân thuần có thể buộc thuật toán phải chính xác tuyệt đối ở trường hợp đó.
- **Cộng một hằng số để làm tỉ số đẹp hơn.** Phép tịnh tiến làm thay đổi hệ số mà không đổi nghiệm tối ưu.
- **Nhầm đổi đơn vị với tịnh tiến.** Nhân hàm mục tiêu bằng hằng số dương giữ tỉ số; cộng hằng số thì không.
- **Dùng sai số cộng mà không nêu đơn vị.** Ngưỡng tuyệt đối phải gắn với đơn vị và dung sai thực tế.
- **Dùng hệ số nhân trên một lớp OPT tiến về 0.** Sai số cộng nhỏ vẫn có thể tạo tỉ số rất lớn.
- **Nhầm lợi ích ròng với doanh thu.** Hai hàm mục tiêu có thể có miền dấu khác nhau.
- **Bỏ qua tính khả thi.** Giá trị mục tiêu tốt không cứu được một lời giải vi phạm ràng buộc.
- **Đánh đồng kết quả thực nghiệm với bảo đảm xấp xỉ.** Tỉ số đo trên vài đầu vào không chứng minh cận cho mọi đầu vào.
- **Không nêu quy ước cho bài toán tối đa hóa.** Phải ghi bất đẳng thức cụ thể.

## 18. Bài tập tự kiểm tra

### Bài 1: Tỉ số tối thiểu hóa

Một bài toán tối thiểu hóa có OPT = 50 và thuật toán trả về chi phí 60. Tỉ số và sai số tương đối là bao nhiêu?

**Lời giải.**

\[
R=\frac{60}{50}=1.2,
\qquad
E_{\mathrm{rel}}=1.2-1=0.2.
\]

Tỉ số là 1,2 và sai số tương đối là 20%.

### Bài 2: Tối đa hóa

OPT = 200, thuật toán đạt 160. Hệ số xấp xỉ theo quy ước \(\mathrm{OPT}/A\) là bao nhiêu?

**Lời giải.**

\[
R=\frac{200}{160}=1.25.
\]

Thuật toán đạt 80% giá trị tối ưu và là 1,25-xấp xỉ trên đầu vào này.

### Bài 3: OPT bằng 0

Một bài toán tối thiểu hóa có OPT = 0, thuật toán trả chi phí 0,01. Có thể tính tỉ số không?

**Lời giải.** Không. \(0.01/0\) không xác định. Có thể báo sai số cộng 0,01 hoặc xử lý trường hợp OPT bằng 0 riêng.

### Bài 4: Mục tiêu âm

Trong bài toán tối thiểu hóa, OPT = -12 và A = -9. Vì sao A/OPT không phải tỉ số xấp xỉ thông thường?

**Lời giải.** A kém hơn OPT vì -9 lớn hơn -12, nhưng A/OPT = 0,75 nhỏ hơn 1. Tỉ số đảo ngược ý nghĩa tốt/xấu.

### Bài 5: Tịnh tiến mục tiêu

OPT = 20, A = 30. Sau khi cộng 100 vào mọi giá trị mục tiêu, tỉ số thay đổi thế nào?

**Lời giải.**

Ban đầu:

\[
30/20=1.5.
\]

Sau khi dịch:

\[
130/120\approx1.0833.
\]

Nghiệm tối ưu không đổi nhưng tỉ số thay đổi.

### Bài 6: Đổi đơn vị

Nếu nhân mọi giá trị mục tiêu với 1000, tỉ số A/OPT có đổi không?

**Lời giải.** Không, vì:

\[
\frac{1000A}{1000OPT}=\frac{A}{OPT}.
\]

### Bài 7: Bảo đảm hỗn hợp

Một thuật toán tối thiểu hóa thỏa:

\[
A\le1.2OPT+4.
\]

Nếu OPT = 10, cận trên cho A là bao nhiêu?

**Lời giải.**

\[
A\le1.2\cdot10+4=16.
\]

### Bài 8: Chuyển về bảo đảm nhân

Giả sử \(A\le1.1OPT+2\) và mọi đầu vào thỏa OPT ≥ 10. Có thể suy ra hệ số nhân nào?

**Lời giải.**

\[
2\le0.2OPT.
\]

Do đó:

\[
A\le1.1OPT+0.2OPT=1.3OPT.
\]

Hệ số nhân là 1,3.

### Bài 9: Sai số chuẩn hóa

Một sai số tuyệt đối là 5 và thang đo tham chiếu B = 200. Sai số chuẩn hóa là bao nhiêu?

**Lời giải.**

\[
E_{\mathrm{norm}}=5/200=0.025.
\]

Tức 2,5% thang đo tham chiếu.

### Bài 10: Chọn thước đo

Một bài toán tối đa hóa lợi ích ròng có thể cho OPT âm. Nên làm gì trước khi công bố hệ số xấp xỉ?

**Lời giải.** Kiểm tra miền dấu của hàm mục tiêu và ý nghĩa mốc 0. Sau đó chọn bảo đảm cộng, thang đo dương có ý nghĩa hoặc một mục tiêu tương đương phù hợp; không dùng tỉ số nhân thông thường trực tiếp trên giá trị âm.

## 19. Kết luận

Tỉ số xấp xỉ chỉ có ý nghĩa khi giá trị mục tiêu và mốc 0 thỏa các điều kiện phù hợp. Với bài toán tối thiểu hóa, ta thường cần \(\mathrm{OPT}>0\) để dùng \(A/OPT\). Với bài toán tối đa hóa, ta thường cần các giá trị tối ưu và giá trị thuật toán dương để dùng \(OPT/A\). Khi OPT bằng 0, phép chia không xác định; khi OPT âm, tỉ số có thể đảo ngược cách diễn giải tốt và xấu.

Phép nhân hàm mục tiêu với hằng số dương giữ nguyên tỉ số, nhưng cộng một hằng số có thể thay đổi tỉ số dù nghiệm tối ưu không đổi. Điều này làm cho mốc 0 trở thành một phần có ý nghĩa của mô hình, không phải chi tiết trình bày tùy ý.

Khi điều kiện dương không được bảo đảm, có thể dùng sai số cộng, sai số chuẩn hóa theo một thang đo dương có ý nghĩa hoặc bảo đảm hỗn hợp:

\[
A(I)\le\alpha OPT(I)+\beta.
\]

Một tuyên bố xấp xỉ tốt phải nêu rõ hàm mục tiêu, miền giá trị, quy ước tỉ số, các trường hợp biên và phạm vi đầu vào. Trước khi tính tỉ số, hãy kiểm tra OPT; trước khi biến đổi hàm mục tiêu, hãy kiểm tra ý nghĩa của mốc 0.
