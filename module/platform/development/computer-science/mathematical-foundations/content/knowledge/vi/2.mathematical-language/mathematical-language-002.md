# Các tập số tự nhiên, số nguyên, hữu tỉ, thực và phức

Trong toán học và khoa học máy tính, ta dùng các tập số để mô tả những loại giá trị khác nhau. Số lần lặp của một vòng lặp thường là số tự nhiên; số dư hoặc độ dịch chuyển có thể là số nguyên; tỉ lệ có thể là số hữu tỉ; đại lượng liên tục thường được mô hình hóa bằng số thực; còn tín hiệu và phép biến đổi Fourier thường dùng số phức.

Các tập số được xây dựng mở rộng dần. Mỗi lần mở rộng giúp ta thực hiện thêm những phép toán hoặc mô tả thêm những hiện tượng mà tập trước chưa đáp ứng được:

\[
\mathbb{N}\subset\mathbb{Z}\subset\mathbb{Q}\subset\mathbb{R}\subset\mathbb{C}.
\]

Hiểu rõ từng tập, điều kiện thuộc tập và quan hệ bao hàm giúp ta đọc công thức chính xác, chọn kiểu dữ liệu phù hợp và nhận biết giới hạn của một phép tính.

## 1. Ký hiệu tập hợp và quy ước

Một tập hợp là một nhóm đối tượng được xác định rõ. Nếu số \(x\) thuộc tập \(A\), ta viết \(x\in A\); nếu không thuộc, ta viết \(x\notin A\). Ký hiệu \(A\subseteq B\) có nghĩa mọi phần tử của \(A\) đều là phần tử của \(B\). Nếu \(A\subseteq B\) nhưng \(A\ne B\), ta có thể viết \(A\subset B\) để chỉ bao hàm nghiêm ngặt.

Trong bài học này, quy ước:

- \(\mathbb{N}=\{0,1,2,3,\ldots\}\) là tập số tự nhiên có bao gồm 0.
- \(\mathbb{N}^{+}=\{1,2,3,\ldots\}\) là tập số tự nhiên dương.
- \(\mathbb{Z}\) là tập số nguyên.
- \(\mathbb{Q}\) là tập số hữu tỉ.
- \(\mathbb{R}\) là tập số thực.
- \(\mathbb{C}\) là tập số phức.

Một số tài liệu dùng \(\mathbb{N}\) cho các số bắt đầu từ 1. Vì vậy, khi đọc tài liệu hoặc đặc tả, hãy kiểm tra quy ước của tác giả thay vì mặc định rằng mọi nơi đều giống nhau.

## 2. Tập số tự nhiên \(\mathbb{N}\)

Tập số tự nhiên dùng để đếm và đánh số:

\[
\mathbb{N}=\{0,1,2,3,4,\ldots\}.
\]

Ví dụ: \(0, 1, 25\) thuộc \(\mathbb{N}\), còn \(-2\) và \(1/2\) không thuộc \(\mathbb{N}\).

Với các số tự nhiên, phép cộng và phép nhân luôn cho kết quả là số tự nhiên. Ta nói \(\mathbb{N}\) đóng đối với phép cộng và phép nhân. Tập này không đóng đối với phép trừ vì \(3-5=-2\notin\mathbb{N}\), cũng không đóng đối với phép chia vì \(1/2\notin\mathbb{N}\).

Số tự nhiên xuất hiện trong nhiều mô hình tính toán:

- Đếm số phần tử của một tập hữu hạn.
- Biểu diễn số lần lặp, số bước hoặc số lượng bản ghi.
- Đánh số vị trí trong một cấu trúc dữ liệu, tùy quy ước chỉ số bắt đầu từ 0 hay 1.
- Làm miền chỉ số cho các định nghĩa đệ quy và chứng minh quy nạp.

**Quy nạp toán học trên số tự nhiên.** Một mệnh đề \(P(n)\) đúng với mọi \(n\ge n_0\) nếu ta chứng minh được hai việc: \(P(n_0)\) đúng (bước cơ sở), và với mọi \(k\ge n_0\), \(P(k)\) đúng kéo theo \(P(k+1)\) đúng (bước quy nạp). Nguyên lý này dựa trên cấu trúc kế tiếp của số tự nhiên và thường được dùng để chứng minh tính đúng đắn của thuật toán lặp hoặc công thức truy hồi.

## 3. Tập số nguyên \(\mathbb{Z}\)

Tập số nguyên mở rộng số tự nhiên bằng cách bổ sung các số âm:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}.
\]

Số nguyên gồm số nguyên âm, số 0 và số nguyên dương. Do đó:

\[
\mathbb{N}\subset\mathbb{Z}.
\]

Số nguyên phù hợp để biểu diễn đại lượng có thể nằm ở hai phía của mốc 0, chẳng hạn số dư tài khoản, độ thay đổi, tọa độ trên một trục hoặc nhiệt độ theo thang có mốc 0.

Phép cộng, phép trừ và phép nhân hai số nguyên luôn cho kết quả nguyên. Phép chia thì không: \(7/2=3.5\notin\mathbb{Z}\). Trong lập trình, phép chia nguyên có thể trả về thương nguyên theo quy tắc của ngôn ngữ, nhưng kết quả đó là một phép toán trên biểu diễn số nguyên chứ không làm cho phép chia trong toán học luôn có kết quả thuộc \(\mathbb{Z}\).

Một khái niệm quan trọng trên số nguyên là **tính chia hết**. Với \(a,b\in\mathbb{Z}\), \(a\) chia hết cho \(b\) nếu tồn tại \(k\in\mathbb{Z}\) sao cho \(a=bk\). Khi \(b\ne0\), ta viết \(b\mid a\). Chẳng hạn \(3\mid12\), vì \(12=3\cdot4\), nhưng \(5\nmid12\). Ước chung lớn nhất, phép chia có dư và thuật toán Euclid đều được xây dựng trên tính chất của số nguyên.

## 4. Tập số hữu tỉ \(\mathbb{Q}\)

Số hữu tỉ là số có thể viết thành thương của hai số nguyên, trong đó mẫu số khác 0:

\[
\mathbb{Q}=\left\{\frac{a}{b}\;\middle|\;a,b\in\mathbb{Z},\ b\ne0\right\}.
\]

Ví dụ:

\[
\frac{3}{4},\quad -\frac{7}{2},\quad 5=\frac{5}{1},\quad 0=\frac{0}{1}
\]

đều là số hữu tỉ. Vì mọi số nguyên đều viết được dưới dạng \(a/1\), ta có:

\[
\mathbb{Z}\subset\mathbb{Q}.
\]

### 4.1. Phân số tương đương và dạng tối giản

Một số hữu tỉ có thể có nhiều cách viết. Hai phân số \(a/b\) và \(c/d\), với \(b,d\ne0\), biểu diễn cùng một số khi và chỉ khi:

\[
\frac{a}{b}=\frac{c}{d}\iff ad=bc.
\]

Ví dụ \(1/2=2/4=50/100\). Để có biểu diễn chuẩn, ta thường rút gọn phân số sao cho tử và mẫu nguyên tố cùng nhau, đồng thời chọn mẫu dương. Dạng tối giản giúp so sánh, lưu trữ và kiểm tra hai phân số dễ dàng hơn.

### 4.2. Phép toán và biểu diễn thập phân

Tổng, hiệu và tích của hai số hữu tỉ luôn là số hữu tỉ. Thương của \(x\) cho \(y\) cũng hữu tỉ khi \(y\ne0\). Vì thế \(\mathbb{Q}\) đóng đối với bốn phép toán cộng, trừ, nhân và chia cho số khác 0.

Khi viết ở dạng thập phân, một số hữu tỉ có phần thập phân hữu hạn hoặc vô hạn tuần hoàn. Chẳng hạn:

\[
\frac{3}{8}=0.375,\qquad \frac{1}{3}=0.333\ldots
\]

Ngược lại, một biểu diễn thập phân vô hạn tuần hoàn biểu diễn một số hữu tỉ. Cần nhớ rằng cách viết thập phân không phải lúc nào cũng duy nhất: \(1.000\ldots=0.999\ldots\).

### 4.3. Có số thực không phải số hữu tỉ

Không phải mọi điểm trên trục số đều biểu diễn được bằng một phân số. Chẳng hạn \(\sqrt{2}\) là số vô tỉ. Có thể chứng minh điều này bằng phản chứng.

Giả sử \(\sqrt{2}=p/q\), trong đó \(p,q\) là số nguyên, \(q\ne0\), và phân số đã tối giản. Bình phương hai vế:

\[
p^2=2q^2.
\]

Vì \(p^2\) chẵn nên \(p\) chẵn. Đặt \(p=2k\), ta được \(4k^2=2q^2\), hay \(q^2=2k^2\). Do đó \(q\) cũng chẵn. Như vậy \(p\) và \(q\) cùng chia hết cho 2, trái với giả thiết phân số đã tối giản. Suy ra \(\sqrt{2}\notin\mathbb{Q}\).

## 5. Tập số thực \(\mathbb{R}\)

Tập số thực gồm tất cả số hữu tỉ và số vô tỉ:

\[
\mathbb{R}=\mathbb{Q}\cup(\mathbb{R}\setminus\mathbb{Q}).
\]

Các số như \(-4\), \(2/3\), \(\sqrt{2}\), \(\pi\) và \(e\) đều là số thực. Số hữu tỉ và số vô tỉ không giao nhau, nên mỗi số thực thuộc đúng một trong hai nhóm này.

Ta có thể hình dung \(\mathbb{R}\) là toàn bộ các điểm trên trục số. Mỗi số thực xác định một vị trí; số nhỏ hơn nằm bên trái số lớn hơn. Tập số thực có thứ tự và đóng đối với cộng, trừ, nhân và chia cho số khác 0.

### 5.1. Số hữu tỉ và số vô tỉ

- **Số hữu tỉ** có thể viết thành phân số hai số nguyên với mẫu khác 0. Dạng thập phân của nó hữu hạn hoặc tuần hoàn.
- **Số vô tỉ** không thể viết thành phân số như vậy. Dạng thập phân của nó vô hạn và không tuần hoàn.

Ví dụ, \(\sqrt{2}\), \(\pi\) và \(e\) là số vô tỉ. Một số thập phân dài chưa đủ để kết luận nó vô tỉ: ta cần biết tính chất toán học của số đó, chứ không thể chỉ nhìn vào số chữ số đã hiển thị.

### 5.2. Tính đầy đủ của số thực

Điểm khác biệt sâu sắc giữa \(\mathbb{Q}\) và \(\mathbb{R}\) là tính **đầy đủ**. Một cách phát biểu quan trọng của tính chất này là: mọi tập con khác rỗng của \(\mathbb{R}\) có chặn trên đều có cận trên đúng nhỏ nhất (supremum) trong \(\mathbb{R}\).

Ví dụ, tập các số hữu tỉ không âm có bình phương nhỏ hơn 2 có một cận trên đúng nhỏ nhất trong \(\mathbb{R}\), đó là \(\sqrt{2}\). Nhưng cận trên đúng nhỏ nhất này không thuộc \(\mathbb{Q}\). Điều đó cho thấy nếu chỉ làm việc trong \(\mathbb{Q}\), ta có thể gặp những “khoảng trống” mà trục số thực đã lấp đầy.

Tính đầy đủ là nền tảng cho giới hạn, tính liên tục, giải tích và nhiều phương pháp phân tích thuật toán. Trong khoa học máy tính, số thực thường dùng để mô hình hóa đại lượng liên tục hoặc giá trị đo, nhưng máy tính không lưu trữ được toàn bộ \(\mathbb{R}\) một cách hữu hạn.

## 6. Tập số phức \(\mathbb{C}\)

Số phức mở rộng số thực bằng cách đưa vào đơn vị ảo \(i\), thỏa mãn:

\[
i^2=-1.
\]

Mỗi số phức có dạng:

\[
z=a+bi,\qquad a,b\in\mathbb{R}.
\]

Ở đây \(a\) là **phần thực**, ký hiệu \(\operatorname{Re}(z)\), còn \(b\) là **phần ảo**, ký hiệu \(\operatorname{Im}(z)\). Chú ý phần ảo là hệ số \(b\), không phải toàn bộ biểu thức \(bi\). Hai số phức bằng nhau khi và chỉ khi phần thực tương ứng bằng nhau và phần ảo tương ứng bằng nhau.

Nếu \(b=0\), số phức \(a+0i\) chính là số thực \(a\). Vì vậy:

\[
\mathbb{R}\subset\mathbb{C}.
\]

### 6.1. Các phép toán cơ bản

Với \(z_1=a+bi\) và \(z_2=c+di\):

\[
\begin{aligned}
z_1+z_2&=(a+c)+(b+d)i,\\
z_1-z_2&=(a-c)+(b-d)i,\\
z_1z_2&=(ac-bd)+(ad+bc)i.
\end{aligned}
\]

Ví dụ:

\[
(1+2i)(3-i)=5+5i.
\]

Số phức liên hợp của \(z=a+bi\) là \(\overline{z}=a-bi\). Môđun của \(z\) là:

\[
|z|=\sqrt{a^2+b^2}.
\]

Với \(z\ne0\), ta có \(z\overline{z}=a^2+b^2>0\), nên có thể chia cho \(z\) bằng cách nhân cả tử và mẫu với số phức liên hợp của mẫu. Do đó \(\mathbb{C}\) đóng đối với phép chia cho mọi số phức khác 0.

### 6.2. Mặt phẳng phức và ứng dụng

Ta biểu diễn \(a+bi\) bằng điểm có tọa độ \((a,b)\) trên mặt phẳng: trục ngang là phần thực, trục dọc là phần ảo. Môđun là khoảng cách từ điểm đó đến gốc tọa độ. Phép nhân số phức có thể kết hợp thay đổi độ dài và góc quay, vì vậy số phức hữu ích trong biểu diễn dao động, xử lý tín hiệu, điện xoay chiều và biến đổi Fourier.

Không thể sắp thứ tự toàn phần các số phức theo cách tương thích với các quy tắc thứ tự quen thuộc của số thực và các phép toán trường. Vì vậy, những phát biểu như “\(2+i\) lớn hơn \(1+3i\)” không có ý nghĩa theo thứ tự số thông thường.

Một kết quả quan trọng là **định lý cơ bản của đại số**: mọi đa thức một biến có bậc dương với hệ số phức đều có ít nhất một nghiệm trong \(\mathbb{C}\). Đây là một lý do quan trọng khiến \(\mathbb{C}\) là miền số tự nhiên để nghiên cứu nghiệm đa thức.

## 7. Quan hệ bao hàm và tính đóng của các tập số

Sơ đồ mở rộng có thể đọc từ trong ra ngoài:

\[
\boxed{\mathbb{N}}\subset\boxed{\mathbb{Z}}\subset
\boxed{\mathbb{Q}}\subset\boxed{\mathbb{R}}\subset\boxed{\mathbb{C}}.
\]

Mỗi quan hệ bao hàm đều là nghiêm ngặt: chẳng hạn \(-1\in\mathbb{Z}\setminus\mathbb{N}\), \(1/2\in\mathbb{Q}\setminus\mathbb{Z}\), \(\sqrt{2}\in\mathbb{R}\setminus\mathbb{Q}\), và \(i\in\mathbb{C}\setminus\mathbb{R}\).

Bảng sau tóm tắt tính đóng đối với các phép toán cơ bản. Trong cột chia, mẫu số phải khác 0; với số phức, số chia cũng phải khác 0.

| Tập số | Cộng | Trừ | Nhân | Chia cho số khác 0 |
|---|---:|---:|---:|---:|
| \(\mathbb{N}\) | Có | Không | Có | Không |
| \(\mathbb{Z}\) | Có | Có | Có | Không |
| \(\mathbb{Q}\) | Có | Có | Có | Có |
| \(\mathbb{R}\) | Có | Có | Có | Có |
| \(\mathbb{C}\) | Có | Có | Có | Có |

Tính đóng trả lời một câu hỏi cụ thể: nếu đầu vào thuộc tập đang xét, kết quả của phép toán có luôn thuộc tập đó không? Chẳng hạn, \(8-3\) vẫn là số tự nhiên, nhưng điều đó không chứng minh \(\mathbb{N}\) đóng đối với phép trừ; chỉ cần một phản ví dụ như \(3-8=-5\) là đủ bác bỏ tính đóng.

## 8. Phân biệt tập số toán học và kiểu số trong máy tính

Các tập \(\mathbb{N},\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) là đối tượng toán học. Kiểu dữ liệu trong chương trình là cách biểu diễn hữu hạn những giá trị đó, nên không phải lúc nào cũng trùng khớp hoàn toàn.

- **Số nguyên máy tính** thường có miền giá trị hữu hạn. Kiểu số nguyên có dấu có thể biểu diễn số âm và dương, nhưng phép cộng vượt miền có thể gây tràn số. Một số ngôn ngữ cung cấp số nguyên độ dài tùy ý để giảm giới hạn này.
- **Số hữu tỉ** có thể được lưu chính xác bằng cặp tử số và mẫu số nguyên, miễn là kiểm soát mẫu khác 0 và nguy cơ tràn khi tính tử, mẫu. Kiểu dấu phẩy động không biểu diễn chính xác mọi phân số.
- **Số thực** trên máy thường được xấp xỉ bằng dấu phẩy động với số bit hữu hạn. Nhiều giá trị thập phân, ví dụ \(0.1\), không có biểu diễn nhị phân hữu hạn, nên phép tính có thể có sai số làm tròn. Không nên so sánh hai kết quả dấu phẩy động bằng giả định rằng mọi phép tính đều chính xác tuyệt đối.
- **Số phức** thường được biểu diễn bằng một cặp giá trị thực cho phần thực và phần ảo. Nếu hai thành phần dùng dấu phẩy động, các phép toán phức cũng chịu sai số xấp xỉ.

Khi thiết kế thuật toán, hãy chọn miền số theo ý nghĩa dữ liệu và yêu cầu chính xác. Dùng số nguyên để đếm, số hữu tỉ khi cần giữ phân số chính xác, số dấu phẩy động khi chấp nhận xấp xỉ cho đại lượng liên tục, và số phức khi mô hình cần cả hai thành phần thực và ảo. Đồng thời, phải xem xét miền giá trị, tràn số, chia cho 0 và sai số làm tròn.

## 9. Ví dụ phân loại

Với quy ước \(\mathbb{N}\) có chứa 0, ta có:

| Số | Tập nhỏ nhất trong chuỗi \(\mathbb{N},\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\) chứa số đó | Giải thích |
|---|---|---|
| \(0\) | \(\mathbb{N}\) | 0 được tính là số tự nhiên theo quy ước của bài |
| \(-8\) | \(\mathbb{Z}\) | Là số nguyên âm |
| \(5/6\) | \(\mathbb{Q}\) | Là thương của hai số nguyên, mẫu khác 0 |
| \(\sqrt{5}\) | \(\mathbb{R}\) | Là số thực vô tỉ |
| \(\pi\) | \(\mathbb{R}\) | Là số thực vô tỉ |
| \(2-3i\) | \(\mathbb{C}\) | Có phần ảo khác 0 |

Một số lưu ý khi phân loại:

1. Một số thuộc mọi tập lớn hơn trong chuỗi bao hàm. Ví dụ \(5\in\mathbb{N}\), nên đồng thời \(5\in\mathbb{Z},\mathbb{Q},\mathbb{R},\mathbb{C}\).
2. “Tập nhỏ nhất” trong bảng là tập đầu tiên chứa số đó, không có nghĩa số ấy chỉ thuộc riêng tập đó.
3. \(\sqrt{-9}=3i\) trong \(\mathbb{C}\), nhưng không phải số thực. Ký hiệu căn bậc hai cần được hiểu trong miền số đang xét.
4. Không tập số nào cho phép chia cho 0. Việc mở rộng từ số thực sang số phức không thay đổi quy tắc này.

## 10. Tự kiểm tra

**Câu 1.** Với quy ước của bài, số nào sau đây không thuộc \(\mathbb{N}\): \(0\), \(12\), \(-1\), \(2026\)?

**Câu 2.** Vì sao \(7/3\) thuộc \(\mathbb{Q}\) nhưng không thuộc \(\mathbb{Z}\)?

**Câu 3.** Một biểu diễn thập phân vô hạn và không tuần hoàn cho biết điều gì về số được biểu diễn?

**Câu 4.** Vì sao máy tính không thể lưu chính xác mọi số thực bằng một số bit hữu hạn?

**Câu 5.** Cho \(z=3-4i\). Hãy xác định phần thực, phần ảo, số phức liên hợp và môđun của \(z\).

**Gợi ý đáp án:** Câu 1: \(-1\). Câu 2: \(7/3\) là thương của hai số nguyên với mẫu khác 0 nhưng không phải số nguyên. Câu 3: Số đó là số vô tỉ. Câu 4: Có vô hạn số thực, trong khi số chuỗi bit hữu hạn có thể biểu diễn trong một định dạng cố định là hữu hạn. Câu 5: Phần thực là \(3\), phần ảo là \(-4\), số liên hợp là \(3+4i\), môđun là \(\sqrt{3^2+(-4)^2}=5\).

## Kết luận

Năm tập số tạo thành một hệ thống mở rộng có quan hệ bao hàm rõ ràng. \(\mathbb{N}\) phục vụ việc đếm, \(\mathbb{Z}\) bổ sung số âm, \(\mathbb{Q}\) biểu diễn tỉ số, \(\mathbb{R}\) lấp đầy trục số và \(\mathbb{C}\) mở rộng phép tính để xử lý nghiệm đa thức và các mô hình có thành phần ảo. Trong khoa học máy tính, việc phân biệt đối tượng toán học với cách biểu diễn hữu hạn trong máy là điều cần thiết để lập luận đúng về thuật toán và kiểm soát sai số tính toán.
