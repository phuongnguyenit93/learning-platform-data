# Làm tròn, mất chữ số và hiện tượng triệt tiêu

Một biểu thức có thể đúng trong toán học nhưng mất phần lớn độ chính xác khi được tính theo một thứ tự không phù hợp. Nguyên nhân không chỉ nằm ở số chữ số mà máy giữ lại. Cách biểu diễn dữ liệu, vị trí làm tròn và phép trừ giữa những giá trị gần nhau đều ảnh hưởng kết quả.

Bài học này giải thích ba hiện tượng liên quan: **làm tròn** đưa một giá trị về tập số có thể biểu diễn, **mất chữ số có nghĩa** làm giảm thông tin đáng tin trong kết quả, và **triệt tiêu** xuất hiện khi các phần lớn của những số gần nhau bị loại bỏ qua phép trừ. Các mô hình số thập phân ít chữ số được dùng để nhìn rõ cơ chế; chúng không mô tả một định dạng phần cứng cụ thể.

## 1. Tập số biểu diễn được là hữu hạn

Trong toán học, số thực có thể có vô hạn chữ số. Một cách biểu diễn trên máy chỉ dùng hữu hạn thông tin, nên không thể lưu chính xác mọi số thực.

Một mô hình dấu phẩy động có dạng:

\[
x=\pm m\beta^e,
\]

trong đó \(\beta\) là cơ số, \(m\) là phần trị có hữu hạn chữ số và \(e\) là số mũ nằm trong một miền cho phép. Các số rất lớn, rất nhỏ hoặc không nằm đúng trên các mốc biểu diễn phải được xử lý theo quy tắc của hệ thống số học.

Ví dụ, trong hệ thập phân giữ \(3\) chữ số có nghĩa:

\[
12345\approx1,23\times10^4=12300,
\]

và:

\[
0,012345\approx1,23\times10^{-2}=0,0123.
\]

Cùng một số chữ số có nghĩa không có nghĩa cùng số chữ số sau dấu phẩy.

### Một số thập phân hữu hạn có thể vô hạn trong cơ số hai

Phân số \(1/10\) có biểu diễn thập phân hữu hạn là \(0,1\), nhưng không có biểu diễn nhị phân hữu hạn. Một phân số tối giản có biểu diễn nhị phân hữu hạn chỉ khi mẫu là lũy thừa của \(2\); mẫu \(10\) còn chứa thừa số \(5\).

Vì vậy, sai số có thể xuất hiện ngay khi chuyển dữ liệu vào kiểu số, trước mọi phép cộng hoặc phép nhân tiếp theo. Việc hiển thị lại thành một chuỗi thập phân ngắn không có nghĩa giá trị lưu bên trong bằng chính xác phân số thập phân người dùng nghĩ tới.

## 2. Làm tròn không chỉ có một quy tắc

Một số quy tắc thường gặp là:

- Làm tròn về số biểu diễn gần nhất.
- Cắt về phía \(0\).
- Làm tròn xuống, về phía âm vô cùng.
- Làm tròn lên, về phía dương vô cùng.

Ví dụ, với \(-1,239\), nếu chỉ giữ hai chữ số sau dấu phẩy:

| Quy tắc | Kết quả |
|---|---:|
| Gần nhất | \(-1,24\) |
| Cắt về \(0\) | \(-1,23\) |
| Xuống | \(-1,24\) |
| Lên | \(-1,23\) |

Cắt phần thừa không đồng nghĩa làm tròn xuống khi số âm.

### Xử lý trường hợp đúng giữa hai mốc

Khi giá trị nằm đúng giữa hai số biểu diễn, cần một quy tắc phá hòa. Một lựa chọn là làm tròn về mốc có chữ số cuối được giữ là chẵn.

Trong mô hình thập phân giữ \(4\) chữ số có nghĩa:

- \(12,345\) nằm giữa \(12,34\) và \(12,35\), nên theo quy tắc này thành \(12,34\).
- \(12,355\) nằm giữa \(12,35\) và \(12,36\), nên thành \(12,36\).

Đây là ví dụ trên các giá trị thập phân chính xác. Nếu dữ liệu được lưu trong một cơ số khác, giá trị thực sự được làm tròn có thể không nằm đúng tại trung điểm thập phân hiển thị.

Khi kết quả phụ thuộc quy tắc phá hòa, cần ghi rõ quy tắc đang sử dụng thay vì dựa vào một cách nhớ chung như “gặp 5 thì tăng lên”.

## 3. Sai số tuyệt đối và tương đối của làm tròn

Gọi \(x\) là giá trị chính xác và \(\widehat{x}\) là giá trị sau làm tròn.

Sai số tuyệt đối:

\[
e_{\mathrm{abs}}=|\widehat{x}-x|.
\]

Nếu \(x\ne0\), sai số tương đối:

\[
e_{\mathrm{rel}}=\frac{|\widehat{x}-x|}{|x|}.
\]

Nếu làm tròn gần nhất đến \(d\) chữ số sau dấu phẩy trong mô hình thập phân không có vấn đề về miền biểu diễn:

\[
|\widehat{x}-x|\le\frac12\,10^{-d}.
\]

Đây là cận tuyệt đối. Cùng một sai số \(0,005\) có thể rất nhỏ so với \(1000\), nhưng rất lớn so với \(0,001\).

Với dấu phẩy động chuẩn hóa và làm tròn gần nhất, thường dùng mô hình tương đối:

\[
\operatorname{fl}(x)=x(1+\delta),
\qquad |\delta|\le u,
\]

trong miền mà cận này áp dụng. \(u\) thường được gọi là đơn vị làm tròn của mô hình. Gần giới hạn số quá nhỏ, hoặc khi tràn số, cần xem lại giả thiết thay vì áp dụng nguyên công thức.

Sai số tương đối không xác định đối với tham chiếu bằng \(0\). Các phép đánh giá gần \(0\) cần có một thang sai số tuyệt đối phù hợp.

## 4. Khoảng cách giữa các số biểu diễn không đồng đều

Trong hệ nhị phân chuẩn hóa có \(p\) bit có nghĩa, các số trong một khoảng dạng:

\[
[2^e,2^{e+1})
\]

có khoảng cách:

\[
\operatorname{ulp}=2^{e-(p-1)}.
\]

Ở đây, `ulp` diễn đạt khoảng cách một đơn vị tại vị trí có nghĩa cuối trong vùng đang xét. Khi độ lớn tăng, khoảng cách tuyệt đối giữa các số liên tiếp cũng tăng.

Trong mô hình thập phân giữ \(3\) chữ số có nghĩa:

- Quanh \(100\), các mốc gồm \(100,101,102,\ldots\).
- Quanh \(1000\), các mốc gồm \(1000,1010,1020,\ldots\).

Vì vậy, số \(1\) có thể nhìn thấy khi cộng với một giá trị nhỏ nhưng bị làm tròn mất khi cộng với \(1000\) trong mô hình này.

### Số hạng nhỏ bị hấp thụ

Với \(3\) chữ số có nghĩa:

\[
\operatorname{fl}(1000+1)=1000.
\]

Nếu một chương trình bắt đầu bằng \(1000\) và lần lượt cộng \(1\) mười lần, mỗi bước vẫn có thể cho \(1000\). Kết quả toán học đúng là \(1010\), nhưng từng phần tăng nhỏ đã bị mất trước khi tích lũy được.

Nếu cộng mười số \(1\) trước để được \(10\), rồi cộng vào \(1000\), ta có thể giữ được \(1010\) trong cùng mô hình.

Hiện tượng này không phải do chương trình bỏ qua vòng lặp. Phép cộng đã được thực hiện, nhưng kết quả chính xác nằm gần mốc cũ hơn mốc biểu diễn tiếp theo.

## 5. Mất chữ số có nghĩa là mất thông tin nào?

Số chữ số được in ra không cho biết số chữ số đúng. Một kết quả có thể hiển thị nhiều chữ số nhưng chỉ có vài chữ số đáng tin vì dữ liệu đầu vào hoặc các bước trước đã có sai số.

Cần phân biệt:

- **Độ chính xác biểu diễn:** hệ thống có thể giữ bao nhiêu thông tin về một số.
- **Độ chính xác của kết quả:** kết quả gần đại lượng đúng đến mức nào.
- **Định dạng hiển thị:** có bao nhiêu chữ số được đưa ra cho người đọc.

Tăng số chữ số hiển thị chỉ thay đổi cách trình bày. Tăng độ chính xác tính toán có thể giảm sai số mới phát sinh, nhưng không tự khôi phục thông tin đã bị làm tròn khỏi dữ liệu ban đầu.

Ví dụ, nếu giá trị thực đã được ghi thành \(1,23\), việc chuyển chuỗi đó sang một kiểu số nhiều chữ số hơn chỉ tạo một biểu diễn chính xác hơn của \(1,23\). Nó không cho biết những chữ số đã bị bỏ trước đó là gì.

## 6. Triệt tiêu khi trừ hai số gần nhau

Cho hiệu:

\[
d=a-b.
\]

Giả sử các toán hạng được biết dưới dạng:

\[
\widetilde{a}=a+\eta_a,
\qquad
\widetilde{b}=b+\eta_b.
\]

Nếu tạm xem phép trừ cuối cùng là chính xác:

\[
\widetilde{d}-d=\eta_a-\eta_b.
\]

Suy ra:

\[
|\widetilde{d}-d|\le|\eta_a|+|\eta_b|.
\]

Các phần lớn của \(a\) và \(b\) triệt tiêu, trong khi sai số của chúng không nhất thiết triệt tiêu theo. Khi hiệu thật nhỏ, phần sai số có thể chiếm tỷ lệ lớn.

### Ví dụ với dữ liệu đã làm tròn

Giả sử:

\[
a=1,2344,\qquad b=1,2343.
\]

Hiệu đúng:

\[
d=0,0001.
\]

Nếu mỗi số bị làm tròn còn \(4\) chữ số có nghĩa, cả hai đều trở thành \(1,234\). Phép trừ trên dữ liệu đã lưu cho kết quả \(0\).

Phép trừ cuối cùng không cần tạo thêm sai số để kết quả sai. Thông tin phân biệt hai toán hạng đã bị mất trước đó.

### Không phải mọi phép trừ gần nhau đều nguy hiểm như nhau

Nếu hai giá trị \(1,234\) và \(1,233\) được biết chính xác trong mô hình, hiệu \(0,001\) cũng có thể được biểu diễn chính xác. Việc nhiều chữ số đầu giống nhau không tự chứng minh kết quả không chính xác.

Cần xét nguồn và mức sai số của toán hạng. Triệt tiêu đặc biệt đáng lo khi các toán hạng là những kết quả gần đúng, còn đại lượng cần tìm nằm ở các chữ số đã ít đáng tin.

## 7. Định lượng khả năng mất độ chính xác

Nếu:

\[
|\eta_a|\le\varepsilon|a|,
\qquad
|\eta_b|\le\varepsilon|b|,
\]

thì với \(a\ne b\):

\[
\frac{|\widetilde{d}-d|}{|d|}
\le
\varepsilon\frac{|a|+|b|}{|a-b|}.
\]

Tỷ số:

\[
\kappa=\frac{|a|+|b|}{|a-b|}
\]

là hệ số khuếch đại trong cận này đối với nhiễu tương đối theo từng toán hạng.

Nếu \(\kappa\) cỡ \(10^6\), sai số tương đối đầu vào có thể bị khuếch đại tới cỡ một triệu lần. Có thể diễn giải gần đúng rằng khoảng sáu chữ số thập phân về độ chính xác tương đối có nguy cơ bị mất, nhưng đây không phải số chữ số mất chính xác trong mọi lần tính.

Sai số thực tế có thể nhỏ hơn cận do cấu trúc hoặc tương quan giữa các sai số. Một bảo đảm không nên giả định chúng tình cờ triệt tiêu.

### Dấu của hiệu cũng có thể chưa chắc chắn

Nếu chỉ biết:

\[
a\in[\widetilde{a}-\alpha,\widetilde{a}+\alpha],
\qquad
b\in[\widetilde{b}-\beta,\widetilde{b}+\beta],
\]

thì:

\[
a-b\in
[\widetilde{a}-\widetilde{b}-(\alpha+\beta),
\widetilde{a}-\widetilde{b}+(\alpha+\beta)].
\]

Nếu khoảng này chứa cả số âm và số dương, dữ liệu hiện có chưa xác định được dấu của hiệu. Tính thêm nhiều chữ số từ hai giá trị gần đúng không giải quyết được sự thiếu thông tin đó.

## 8. Biến đổi công thức để tránh triệt tiêu không cần thiết

Khi các toán hạng gần nhau được tạo từ cùng một đầu vào, đôi khi có thể biến đổi đại số để tính đại lượng nhỏ trực tiếp.

### Hiệu căn gần nhau

Với \(x\ge-1\):

\[
\sqrt{1+x}-1
=
\frac{x}{\sqrt{1+x}+1}.
\]

Khi \(x\) gần \(0\), công thức bên trái trừ hai số gần \(1\). Công thức bên phải dùng trực tiếp \(x\) làm tử số và tránh phép trừ đó.

Ví dụ, trong mô hình giữ \(4\) chữ số có nghĩa, với \(x=0,0001\):

\[
1+x=1,0001\longrightarrow1,000.
\]

Cách trực tiếp tiếp tục cho \(\sqrt{1,000}-1=0\). Dạng biến đổi có thể cho:

\[
\frac{0,0001}{1,000+1,000}=0,00005,
\]

gần giá trị đúng khoảng \(0,00004999875\).

Ở đây, thông tin \(x\) vẫn còn trong đầu vào và được sử dụng trước khi bị mất trong phép cộng với \(1\). Nếu chính \(x\) đã bị ghi thành \(0\) từ trước, công thức mới cũng không khôi phục được nó.

### Hiệu lượng giác

Đẳng thức:

\[
1-\cos x=2\sin^2(x/2)
\]

tránh lấy hiệu giữa \(1\) và một giá trị gần \(1\) khi \(x\) nhỏ. Chất lượng cuối cùng còn phụ thuộc cách tính các hàm lượng giác và miền đầu vào; biến đổi đại số chỉ xử lý một cơ chế mất chính xác cụ thể.

### Dạng khai triển và dạng phân tích

Xét:

\[
f(x)=x^2-2x+1=(x-1)^2.
\]

Trong mô hình giữ \(4\) chữ số có nghĩa, với \(x=1,001\):

\[
x^2=1,002001\longrightarrow1,002.
\]

Tính dạng khai triển cho:

\[
1,002-2,002+1=0.
\]

Trong khi đó, dạng phân tích tính:

\[
(x-1)^2=(0,001)^2=0,000001,
\]

đúng với giá trị toán học trong mô hình minh họa có miền số mũ đủ rộng.

Hai biểu thức tương đương về đại số nhưng sử dụng những giá trị trung gian khác nhau, nên sai số làm tròn có ảnh hưởng khác nhau.

## 9. Thứ tự và thời điểm làm tròn

### Phép cộng gần đúng có thể không kết hợp

Trong số học chính xác:

\[
(a+b)+c=a+(b+c).
\]

Dùng mô hình thập phân giữ \(3\) chữ số có nghĩa, đặt:

\[
a=10000,\quad b=-10000,\quad c=3.
\]

Nếu cộng \(a+b\) trước, kết quả là \(0\), rồi cộng \(c\) được \(3\).

Nếu cộng \(b+c=-9997\) trước, kết quả bị làm tròn thành \(-10000\), rồi cộng \(a\) được \(0\).

Cả hai cách thực hiện cùng một tổng toán học nhưng tạo kết quả khác nhau. Vì thế, thay đổi cách nhóm tổng, đặc biệt trong tính toán song song, có thể ảnh hưởng chữ số cuối hoặc hơn nữa nếu có triệt tiêu mạnh.

### Làm tròn từng thành phần khác làm tròn tổng

Giả sử làm tròn gần nhất đến hai chữ số sau dấu phẩy. Hai giá trị chính xác đều bằng \(0,0049\):

- Làm tròn từng giá trị trước cho \(0,00+0,00=0,00\).
- Cộng trước được \(0,0098\), rồi làm tròn cho \(0,01\).

Đây không phải một mâu thuẫn. Hai quy trình thực hiện những phép toán khác nhau.

Nếu bài toán quy định làm tròn ở một giai đoạn cụ thể, cần tuân thủ giai đoạn đó. Nếu không có yêu cầu như vậy, thường nên giữ đủ độ chính xác trong các bước trung gian và định dạng kết quả sau cùng theo mức cần báo cáo.

## 10. Tích lũy sai số không nhất thiết là ngẫu nhiên

Có thể hình dung mỗi phép toán sinh một sai lệch nhỏ, nhưng không nên mặc nhiên xem các sai lệch đó độc lập, có trung bình \(0\) hoặc tự triệt tiêu qua nhiều bước.

Quy tắc làm tròn có hướng có thể tạo thiên lệch rõ ràng. Ngay cả làm tròn gần nhất, cấu trúc dữ liệu và phép tính vẫn có thể khiến các sai số liên quan với nhau.

Trong một phân tích bảo đảm, thường dùng cận theo trị tuyệt đối hoặc một mô hình sai số có giả thiết cụ thể. Nếu muốn dùng một mô hình xác suất cho sai số làm tròn, cần nêu vì sao các giả thiết xác suất phù hợp.

Đối với tính tổng nhiều số, các hướng cải thiện gồm cộng theo nhóm cân bằng hoặc dùng phương pháp cộng có bù. Chúng tác động lên cách sai số phát sinh và lan truyền, nhưng không thay thế việc đánh giá độ nhạy của tổng đối với dữ liệu ban đầu.

## 11. So sánh gần đúng cần thang đo

Hai kết quả tính độc lập của cùng một biểu thức toán học có thể khác vì làm tròn. Khi mục tiêu là đánh giá độ gần của số gần đúng, một tiêu chí thường dùng là:

\[
|a-b|\le
\operatorname{atol}
+\operatorname{rtol}\max(|a|,|b|).
\]

Ngưỡng tuyệt đối xử lý vùng gần \(0\); ngưỡng tương đối thích ứng với độ lớn dữ liệu. Cả hai phải được chọn theo đơn vị và độ chính xác mà bài toán cần.

Một hằng số mô tả khoảng cách số trong hệ biểu diễn không tự trở thành ngưỡng phù hợp cho mọi phép tính. Sai số của một chuỗi dài còn phụ thuộc dữ liệu, điều kiện bài toán và thuật toán.

### Gần đúng không phải quan hệ bằng nhau toán học

Với tiêu chí \(|a-b|\le1\), lấy:

\[
a=0,\quad b=0,75,\quad c=1,5.
\]

Ta có \(a\) gần \(b\), \(b\) gần \(c\), nhưng \(a\) không gần \(c\). Vì vậy, quan hệ gần theo ngưỡng không có tính bắc cầu nói chung.

Không nên đưa quan hệ này vào một lập luận như thể nó là dấu bằng hoặc một quan hệ tương đương. Khi cần phân nhóm số gần nhau, phải xác định quy tắc phân nhóm riêng và kiểm tra hệ quả của quy tắc đó.

## 12. Khi nào cần tăng độ chính xác hoặc đổi biểu diễn?

### Khi sai số do tính toán trung gian chiếm ưu thế

Tăng số chữ số được giữ có thể giúp. Nên đối chiếu với một cách tính khác hoặc phân tích sai số để biết mức tăng có giải quyết đúng nguồn vấn đề không.

### Khi đại lượng có biểu diễn chính xác phù hợp

Nếu dữ liệu thuộc các bước rời rạc cố định, có thể mô hình hóa bằng số nguyên theo một đơn vị nhỏ nhất đã chọn. Khi đó, cần quản lý đơn vị và giới hạn biểu diễn số nguyên.

Số hữu tỉ có thể biểu diễn chính xác những tỷ số phù hợp, nhưng tử số và mẫu số có thể tăng kích thước. Số thập phân hữu hạn phù hợp với một số yêu cầu theo cơ số mười, nhưng phép chia như \(1/3\) vẫn không có biểu diễn thập phân hữu hạn.

Chọn biểu diễn là lựa chọn về mô hình và chi phí tính toán. Không có một dạng số hữu hạn nào biểu diễn chính xác mọi số thực.

### Khi thông tin đầu vào đã bị mất

Tăng độ chính xác sau đó chỉ xử lý tốt hơn các giá trị đã có. Cần dữ liệu gốc chính xác hơn, một cận sai số đầu vào hoặc một kết luận khiêm tốn hơn về độ chính xác đầu ra.

## 13. Cách kiểm tra một phép tính nghi ngờ mất chữ số

Có thể dùng quy trình sau:

1. Tìm những phép trừ giữa các kết quả gần nhau hoặc phép cộng giữa các độ lớn rất khác nhau.
2. Xác định các toán hạng là dữ liệu chính xác hay đã qua các bước gần đúng.
3. Ước lượng thang sai số tuyệt đối và tương đối của đại lượng cần tính.
4. So sánh với một công thức tương đương tránh giá trị trung gian bất lợi.
5. Tăng độ chính xác số học để xem kết quả có thay đổi theo xu hướng đã phân tích không.
6. Dùng một trường hợp có đáp án biết trước hoặc một cận độc lập để đối chiếu.
7. Ghi kết quả với số chữ số phù hợp mức bằng chứng đạt được.

Nếu hai cách tính đồng ý, đó là bằng chứng hỗ trợ trong trường hợp đã xét. Nếu cả hai dùng chung dữ liệu đã sai hoặc cùng một giả thiết sai, sự đồng ý chưa xác lập đáp án đúng.

Đừng chỉ xem kết quả cuối. Các giá trị trung gian thường cho thấy thông tin bị mất ở bước nào.

## 14. Bài tập thực hành

### Bài 1 — Chữ số có nghĩa và chữ số thập phân

Làm tròn \(1234,56\) đến \(3\) chữ số có nghĩa và đến \(3\) chữ số sau dấu phẩy. Hai yêu cầu có giống nhau không?

**Gợi ý kết quả.** Đến \(3\) chữ số có nghĩa được \(1230\). Đến \(3\) chữ số sau dấu phẩy có thể viết \(1234,560\). Thêm chữ số \(0\) để hiển thị không thêm thông tin đo lường mới.

### Bài 2 — Cắt và làm tròn xuống

Với \(-2,718\), tìm kết quả giữ hai chữ số sau dấu phẩy theo quy tắc cắt về \(0\) và theo quy tắc làm tròn xuống.

**Gợi ý kết quả.** Cắt về \(0\) được \(-2,71\); làm tròn xuống được \(-2,72\).

### Bài 3 — Số hạng bị hấp thụ

Trong mô hình thập phân giữ \(3\) chữ số có nghĩa, tính kết quả của việc bắt đầu từ \(1000\) rồi cộng \(1\) năm lần, làm tròn sau mỗi bước. So sánh với cộng năm số \(1\) trước.

**Gợi ý.** Cách đầu giữ ở \(1000\). Cách sau tạo tổng nhỏ bằng \(5\), rồi \(1000+5=1005\) là trường hợp giữa hai mốc \(1000\) và \(1010\); kết quả phụ thuộc quy tắc phá hòa. Cần nêu quy tắc thay vì mặc định một kết quả.

### Bài 4 — Triệt tiêu và sai số đầu vào

Biết hai đại lượng được ghi là \(10,00\) và \(9,99\), mỗi đại lượng có sai số tuyệt đối không quá \(0,005\). Tìm khoảng có thể chứa hiệu thật.

**Gợi ý kết quả.** Hiệu ghi nhận bằng \(0,01\), tổng cận sai số là \(0,01\), nên hiệu thật thuộc \([0;0,02]\). Dữ liệu chưa bảo đảm hiệu thật dương nghiêm ngặt.

### Bài 5 — Biến đổi công thức

Với \(x\ge0\), biến đổi \(\sqrt{x+1}-\sqrt{x}\) thành dạng không lấy hiệu hai căn gần nhau.

**Gợi ý kết quả.** Dạng tương đương là \(1/(\sqrt{x+1}+\sqrt{x})\). Cần tiếp tục xét giới hạn biểu diễn khi triển khai, nhưng phép trừ gần nhau đã được loại bỏ.

### Bài 6 — Kiểm tra tính bắc cầu

Dùng ngưỡng tuyệt đối \(0,1\), tìm ba số \(a,b,c\) sao cho \(a\) gần \(b\), \(b\) gần \(c\), nhưng \(a\) không gần \(c\).

**Gợi ý kết quả.** Có thể chọn \(a=0\), \(b=0,075\), \(c=0,15\). Điều này cho thấy quan hệ gần theo ngưỡng không phải quan hệ tương đương nói chung.

### Bài 7 — Thông tin không thể tự khôi phục

Một giá trị gốc bị làm tròn thành \(3,14\). Bạn chuyển giá trị này sang một kiểu số có thể giữ rất nhiều chữ số. Có thể suy ra các chữ số gốc bị bỏ không?

**Gợi ý.** Không. Nhiều giá trị gốc khác nhau có cùng kết quả làm tròn. Cần thông tin bổ sung hoặc chấp nhận một khoảng bất định.

## 15. Mẫu lập luận khi báo cáo mất độ chính xác

```text
Đại lượng cần tính:
    ...

Dữ liệu và mức chính xác đầu vào:
    ...

Cách biểu diễn và quy tắc làm tròn:
    ...

Bước có nguy cơ mất thông tin:
    Phép trừ gần nhau, cộng số nhỏ vào số lớn hoặc bước khác: ...

Phân tích sai số:
    Cận tuyệt đối hoặc tương đối: ...
    Giả thiết để cận áp dụng: ...

Cách cải thiện:
    Biến đổi công thức, đổi thứ tự, tăng độ chính xác
    hoặc dùng biểu diễn phù hợp: ...

Kiểm tra:
    Đáp án tham chiếu, cách tính độc lập hoặc cận sai số: ...

Giới hạn còn lại:
    Dữ liệu đã mất thông tin, thang số, miền đầu vào: ...
```

Hiểu làm tròn và triệt tiêu giúp đọc kết quả số theo lượng thông tin thực sự còn lại. Mục tiêu là chọn cách tính giữ được thông tin cần thiết, đồng thời nêu rõ phần độ chính xác mà dữ liệu và mô hình số học có thể hỗ trợ.