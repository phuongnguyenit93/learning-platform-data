# Phân biệt bài toán toán học với cách giải gần đúng

Trong chương **Tính toán số**, bài học này làm rõ sự khác nhau giữa một bài toán toán học và một cách giải gần đúng bằng máy tính. Bài toán toán học xác định chính xác dữ liệu đầu vào, điều kiện cần thỏa mãn và đối tượng cần tìm. Phương pháp giải là quy trình dùng để tìm đối tượng đó. Trong nhiều trường hợp, máy tính không thể hoặc không cần biểu diễn nghiệm chính xác bằng một biểu thức hữu hạn; thay vào đó, thuật toán tính một giá trị gần đúng với sai số có thể kiểm soát. Vì vậy, cần phân biệt yêu cầu toán học, mô hình được lập, thuật toán số, kết quả xấp xỉ và bằng chứng cho thấy kết quả đủ chính xác.

Bài học thuộc mô-đun **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Phân biệt bài toán với cách giải gần đúng là nền tảng để thiết kế phần mềm khoa học, mô phỏng, hệ thống học máy và chương trình xử lý dữ liệu đáng tin cậy.

Sau bài học, người học có thể:

- Mô tả một bài toán toán học bằng dữ liệu đầu vào, điều kiện và tập nghiệm.
- Phân biệt bài toán, mô hình, phương pháp giải, thuật toán và kết quả tính toán.
- Giải thích vì sao một kết quả gần đúng có thể là câu trả lời hợp lệ cho bài toán.
- Phân biệt nghiệm chính xác, nghiệm ký hiệu, nghiệm số và nghiệm gần đúng.
- Tính và diễn giải sai số tuyệt đối, sai số tương đối và số chữ số có nghĩa.
- Phân biệt sai số dữ liệu, sai số mô hình, sai số cắt cụt, sai số rời rạc hóa và sai số làm tròn.
- Giải thích sự khác nhau giữa tính điều kiện của bài toán và tính ổn định của thuật toán.
- Dùng phần dư, ước lượng sai số và tiêu chí dừng để đánh giá nghiệm số.
- Nhận diện các giới hạn của số học dấu phẩy động.
- Xây dựng quy trình giải gần đúng có kiểm tra, có giới hạn sai số và có thể tái lập.

## 1. Bài toán toán học là gì?

Một **bài toán toán học** (*mathematical problem*) mô tả chính xác điều cần xác định từ những dữ liệu và giả thiết đã cho. Có thể biểu diễn một bài toán dưới dạng:

\[
\boxed{\text{Dữ liệu đầu vào}+\text{điều kiện}
\longrightarrow\text{đối tượng cần tìm}.}
\]

Ví dụ:

- Tìm số thực `x` thỏa mãn `x^2=2`.
- Tìm nghiệm của hệ tuyến tính `Ax=b`.
- Tính tích phân xác định `I=\int_a^b f(x)\,dx`.
- Tìm giá trị nhỏ nhất của hàm `f(x)` trên miền khả thi `D`.
- Tìm đường đi ngắn nhất giữa hai đỉnh trong một đồ thị có trọng số.

Mỗi phát biểu xác định một yêu cầu. Nó chưa nói ta phải dùng phép biến đổi đại số, công thức đóng, thuật toán lặp hay chương trình máy tính nào để giải.

### Dữ liệu, điều kiện và nghiệm

Một mô tả bài toán rõ ràng thường gồm:

1. **Miền dữ liệu:** các đầu vào được phép, chẳng hạn số thực, ma trận, đồ thị hoặc hàm số.
2. **Giả thiết:** các điều kiện đầu vào phải thỏa, chẳng hạn ma trận vuông khả nghịch hoặc hàm liên tục.
3. **Quan hệ cần thỏa:** phương trình, bất đẳng thức, điều kiện tối ưu hoặc ràng buộc.
4. **Đối tượng đầu ra:** một số, một vectơ, một hàm, một tập nghiệm hoặc một cấu trúc.
5. **Tiêu chuẩn chấp nhận:** điều kiện để xác nhận một đầu ra là nghiệm hoặc là nghiệm đủ gần.

Ví dụ, bài toán tìm nghiệm của:

\[
f(x)=x^2-2=0
\]

có miền tìm kiếm là `\mathbb R` và tập nghiệm chính xác:

\[
S=\{-\sqrt2,\sqrt2\}.
\]

Một thuật toán có thể được yêu cầu tìm một nghiệm dương, khi đó điều kiện bổ sung là `x>0` và tập nghiệm cần xét chỉ còn `\{\sqrt2\}`.

## 2. Bài toán khác với phương pháp giải

**Phương pháp giải** (*solution method*) là cách tiếp cận dùng để tìm nghiệm của bài toán. Một bài toán có thể có nhiều phương pháp giải với đặc điểm khác nhau về:

- Tính chính xác.
- Tốc độ tính toán.
- Bộ nhớ cần dùng.
- Mức độ phức tạp khi triển khai.
- Độ nhạy với sai số dữ liệu và sai số số học.
- Khả năng cung cấp chứng nhận hoặc giới hạn sai số.

Ví dụ, để tìm nghiệm của `x^2-2=0`, ta có thể:

- Dùng biến đổi đại số để viết nghiệm chính xác là `x=\pm\sqrt2`.
- Dùng phương pháp chia đôi trên một khoảng chứa nghiệm.
- Dùng phương pháp Newton để lặp từ một giá trị ban đầu.
- Dùng thư viện số có sẵn để tính căn bậc hai.

Các phương pháp có thể cho đầu ra khác nhau về biểu diễn và độ chính xác, nhưng đều hướng đến cùng một yêu cầu toán học.

Một phương pháp không làm thay đổi định nghĩa của bài toán. Nếu bài toán yêu cầu nghiệm dương, thuật toán trả về nghiệm âm dù có độ chính xác cao vẫn không đáp ứng yêu cầu.

## 3. Mô hình toán học, bài toán và thuật toán

Trong ứng dụng thực tế, cần phân biệt thêm ba lớp:

1. **Vấn đề thực tế:** hiện tượng hoặc nhu cầu cần xử lý.
2. **Mô hình toán học:** cách biểu diễn vấn đề bằng biến, tham số, phương trình, xác suất hoặc ràng buộc.
3. **Thuật toán:** quy trình tính toán trên dữ liệu đã biểu diễn để tạo ra đầu ra.

Ví dụ, muốn dự đoán thời gian xử lý của máy chủ theo tải:

- Vấn đề thực tế: thời gian phản hồi thay đổi khi số yêu cầu tăng.
- Mô hình: `T(r)=T_0+ar+br^2` với các tham số được ước lượng từ dữ liệu.
- Bài toán: xác định `T(r)` tại một mức tải hoặc tìm mức tải tối đa sao cho `T(r)\le T_{\max}`.
- Thuật toán: giải phương trình hoặc tìm nghiệm của bất đẳng thức bằng phương pháp số.
- Kết quả: một giá trị tải ước lượng cùng sai số và điều kiện áp dụng.

Một kết quả tính toán có thể chính xác đối với mô hình nhưng vẫn không mô tả đúng hoàn toàn hệ thống thực tế. Đó là khác biệt giữa sai số số học và sai số mô hình.

## 4. Nghiệm chính xác và nghiệm gần đúng

Một **nghiệm chính xác** (*exact solution*) thỏa mãn điều kiện toán học đúng tuyệt đối theo định nghĩa.

Ví dụ, nghiệm dương của:

\[
x^2-2=0
\]

là:

\[
x=\sqrt2.
\]

Biểu thức `\sqrt2` là biểu diễn chính xác, dù giá trị thập phân của nó có vô hạn chữ số không tuần hoàn.

Một **nghiệm gần đúng** (*approximate solution*) là giá trị tính được gần với nghiệm chính xác theo một thước đo sai số:

\[
x_{\text{approx}}\approx x_{\text{exact}}.
\]

Ví dụ:

\[
\sqrt2\approx1.41421356.
\]

Giá trị thập phân hữu hạn này không bằng `\sqrt2`, nhưng có thể đủ chính xác cho một ứng dụng cụ thể.

### Khi nào nghiệm gần đúng được chấp nhận?

Nghiệm gần đúng có thể được chấp nhận nếu:

- Nó đáp ứng tiêu chuẩn sai số đã đặt ra.
- Nó thỏa các ràng buộc quan trọng của bài toán.
- Độ chính xác phù hợp với độ chính xác của dữ liệu đầu vào.
- Thuật toán đã hội tụ hoặc có giới hạn sai số được chứng minh.
- Kết quả được báo cáo kèm đơn vị, độ chính xác và điều kiện áp dụng.

Không có một mức chính xác phù hợp cho mọi bài toán. Sai số `10^{-6}` có thể đủ cho một phép mô phỏng đồ họa, nhưng không đủ cho một phép tính yêu cầu chứng nhận an toàn nghiêm ngặt.

## 5. Nghiệm ký hiệu và nghiệm số

**Nghiệm ký hiệu** (*symbolic solution*) được biểu diễn bằng các ký hiệu toán học, chẳng hạn:

\[
x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

**Nghiệm số** (*numerical solution*) được biểu diễn bằng các giá trị số, thường là số dấu phẩy động:

\[
x_1\approx1.414213562,\qquad
x_2\approx-1.414213562.
\]

Nghiệm ký hiệu không nhất thiết tồn tại dưới dạng công thức đơn giản. Nhiều phương trình có nghiệm nhưng không thể biểu diễn bằng các phép toán sơ cấp hữu hạn. Khi đó, phương pháp số là lựa chọn thiết thực.

Ngược lại, có công thức ký hiệu không có nghĩa nên dùng công thức đó trong tính toán. Một biểu thức đóng có thể gây triệt tiêu số hoặc tạo ra sai số lớn khi đánh giá trực tiếp. Thuật toán số ổn định hơn đôi khi cho kết quả đáng tin cậy hơn.

## 6. Vì sao máy tính thường trả về kết quả gần đúng?

Máy tính số thông thường lưu số trong một số bit hữu hạn. Tập số dấu phẩy động có thể biểu diễn là hữu hạn, trong khi số thực là vô hạn và không đếm được.

Một số như:

\[
\frac12=0.5
\]

có biểu diễn nhị phân hữu hạn. Nhưng:

\[
\frac1{10}=0.1
\]

không có biểu diễn nhị phân hữu hạn, nên phải được làm tròn về một số dấu phẩy động gần nhất.

Ngoài giới hạn biểu diễn, thuật toán còn có thể thay một quá trình liên tục bằng một số bước hữu hạn:

- Tích phân được xấp xỉ bằng tổng hữu hạn.
- Đạo hàm được xấp xỉ bằng sai phân hữu hạn.
- Nghiệm phương trình được tìm bằng các lần lặp.
- Phương trình vi phân được xấp xỉ trên lưới thời gian hoặc không gian.

Do đó, kết quả số thường chịu nhiều nguồn sai số cùng lúc.

## 7. Các nguồn sai số trong tính toán

Không nên gộp mọi khác biệt giữa kết quả tính được và giá trị lý tưởng thành một loại lỗi. Những nguồn sai số thường gặp gồm:

### Sai số dữ liệu đầu vào

Đầu vào có thể đã được đo, lấy mẫu hoặc lưu trữ với độ chính xác hữu hạn. Ví dụ, chiều dài đo được là `2.31 m` chứ không phải một giá trị thực tuyệt đối.

### Sai số mô hình

Mô hình toán học là sự đơn giản hóa của hiện tượng. Ví dụ, giả sử lực cản không khí bằng 0 có thể làm mô hình chuyển động khác thực tế.

### Sai số cắt cụt

Một quá trình vô hạn hoặc biểu thức chính xác được thay bằng số bước hữu hạn. Ví dụ, thay chuỗi vô hạn bằng 10 số hạng đầu.

### Sai số rời rạc hóa

Một miền liên tục được chia thành lưới hữu hạn để tính gần đúng. Ví dụ, dùng các điểm mẫu để xấp xỉ tích phân hoặc nghiệm phương trình vi phân.

### Sai số làm tròn

Giá trị trung gian được biểu diễn bằng số chữ số hoặc số bit hữu hạn. Mỗi phép toán có thể tạo thêm sai lệch nhỏ.

### Sai số lặp

Thuật toán lặp dừng trước khi đạt nghiệm giới hạn. Sai số này phụ thuộc điểm khởi đầu, quy tắc lặp, số bước và tiêu chí dừng.

Một kết quả có thể chịu đồng thời nhiều loại sai số. Phân tích đúng nguồn sai số giúp lựa chọn cách cải thiện phù hợp.

## 8. Sai số tuyệt đối và sai số tương đối

Giả sử giá trị chính xác là `x` và giá trị gần đúng là `\tilde x`.

**Sai số tuyệt đối** (*absolute error*) được định nghĩa:

\[
\boxed{E_{\mathrm{abs}}=|x-\tilde x|.}
\]

Sai số tuyệt đối đo độ lệch theo cùng đơn vị với đại lượng đang tính.

**Sai số tương đối** (*relative error*) khi `x\ne0`:

\[
\boxed{E_{\mathrm{rel}}=\frac{|x-\tilde x|}{|x|}.}
\]

Sai số tương đối không có đơn vị và cho biết độ lệch so với độ lớn của giá trị chính xác.

Nếu muốn biểu diễn theo phần trăm:

\[
E_{\mathrm{rel}}(\%)=100E_{\mathrm{rel}}.
\]

### Ví dụ

Giá trị chính xác là `100`, kết quả tính được là `99.8`:

\[
E_{\mathrm{abs}}=|100-99.8|=0.2,
\]

\[
E_{\mathrm{rel}}=\frac{0.2}{100}=0.002=0.2\%.
\]

Nếu giá trị chính xác là `0.01` nhưng sai số tuyệt đối vẫn là `0.2`, sai số tương đối sẽ rất lớn. Vì vậy, sai số tuyệt đối và tương đối cung cấp hai góc nhìn khác nhau.

Khi giá trị chính xác bằng 0 hoặc rất gần 0, sai số tương đối có thể không xác định hoặc không hữu ích. Khi đó cần dùng sai số tuyệt đối hoặc một thước đo có mẫu số được chọn theo quy mô bài toán.

## 9. Sai số có dấu và sai số bị chặn

Sai số có dấu có thể được định nghĩa:

\[
e=\tilde x-x.
\]

- Nếu `e>0`, kết quả gần đúng lớn hơn giá trị chính xác.
- Nếu `e<0`, kết quả gần đúng nhỏ hơn giá trị chính xác.

Trong nhiều bài toán, ta không biết nghiệm chính xác nên không thể tính trực tiếp sai số. Thay vào đó, thuật toán hoặc phân tích toán học có thể cung cấp một **giới hạn sai số**:

\[
|x-\tilde x|\le\varepsilon.
\]

Khi đó, ta biết kết quả nằm trong khoảng:

\[
\boxed{x\in[\tilde x-\varepsilon,\tilde x+\varepsilon].}
\]

Một giới hạn sai số được chứng minh có giá trị hơn việc chỉ in nhiều chữ số thập phân. Nhiều chữ số được hiển thị không tự chứng minh rằng các chữ số đó đúng.

## 10. Số chữ số có nghĩa và cách báo cáo kết quả

Một kết quả gần đúng thường được báo cáo theo số chữ số có nghĩa hoặc theo sai số cho phép.

Ví dụ:

\[
\sqrt2\approx1.4142
\]

có thể được ghi là xấp xỉ đến 5 chữ số có nghĩa. Tuy nhiên, cách ghi số chữ số cần đi cùng quy tắc làm tròn và hiểu biết về sai số.

Nếu biết:

\[
|x-\tilde x|\le 0.00005,
\]

thì có thể xác định số chữ số thập phân được bảo đảm đúng khi làm tròn, tùy vị trí của giá trị so với ranh giới làm tròn.

Trong báo cáo khoa học hoặc phần mềm, nên ghi giá trị gần đúng, đơn vị, sai số tuyệt đối hoặc tương đối, phương pháp tính, tiêu chí dừng và độ chính xác của dữ liệu đầu vào.

## 11. Phần dư không đồng nghĩa với sai số nghiệm

Một cách phổ biến để kiểm tra nghiệm gần đúng là tính **phần dư** (*residual*).

Với phương trình `f(x)=0` và nghiệm gần đúng `\tilde x`, phần dư là:

\[
\boxed{r=f(\tilde x).}
\]

Nếu `|r|` nhỏ, điểm gần đúng làm phương trình gần bằng 0. Nhưng phần dư nhỏ không tự động bảo đảm sai số nghiệm nhỏ.

Ví dụ, với:

\[
f(x)=10^{-12}(x-1),
\]

chọn `\tilde x=0` thì:

\[
|f(\tilde x)|=10^{-12}
\]

rất nhỏ, nhưng sai số nghiệm là 1.

Để liên hệ phần dư với sai số nghiệm, cần thêm thông tin về độ dốc hoặc tính điều kiện của bài toán. Nếu `f'` không gần 0 trong vùng xét, định lý giá trị trung bình có thể giúp suy ra:

\[
|\tilde x-x^*|
\le
\frac{|f(\tilde x)|}{\min_{\xi}|f'(\xi)|},
\]

trong đó `x^*` là nghiệm thực và miền lấy cực tiểu chứa đoạn nối `x^*` với `\tilde x`. Cận này chỉ áp dụng khi các điều kiện liên quan được thỏa mãn.

## 12. Sai số tiến và sai số lùi

Trong phân tích thuật toán số, hai khái niệm giúp đánh giá chất lượng kết quả:

**Sai số tiến** (*forward error*) đo khoảng cách giữa đầu ra tính được và đáp án chính xác của bài toán gốc:

\[
\|\tilde x-x\|.
\]

**Sai số lùi** (*backward error*) đo mức thay đổi nhỏ nhất của dữ liệu đầu vào để đầu ra tính được trở thành nghiệm chính xác của một bài toán đã nhiễu:

\[
\text{Tìm }\Delta A,\Delta b\text{ nhỏ nhất sao cho }
(A+\Delta A)\tilde x=b+\Delta b.
\]

Một thuật toán được gọi là ổn định lùi nếu kết quả tính được là nghiệm chính xác của một bài toán chỉ khác bài toán ban đầu một lượng nhiễu nhỏ, theo một thước đo thích hợp.

Sai số lùi nhỏ là dấu hiệu tốt về thuật toán. Nhưng nếu bài toán rất kém điều kiện, một nhiễu nhỏ ở đầu vào vẫn có thể tạo thay đổi lớn ở nghiệm; do đó sai số tiến có thể lớn.

## 13. Tính điều kiện của bài toán

**Tính điều kiện** (*conditioning*) mô tả mức độ nhạy của nghiệm đối với thay đổi nhỏ trong dữ liệu đầu vào. Đây là thuộc tính của bài toán và dữ liệu, không phải chỉ thuộc tính của thuật toán.

Một bài toán có điều kiện tốt nếu nhiễu nhỏ ở đầu vào thường chỉ tạo thay đổi nhỏ ở đầu ra. Bài toán kém điều kiện nếu nhiễu rất nhỏ có thể làm đầu ra thay đổi lớn.

### Ví dụ: trừ hai số gần nhau

Giả sử cần tính:

\[
y=a-b
\]

với `a` và `b` gần bằng nhau. Nếu cả hai số được đo hoặc lưu với sai số nhỏ, hiệu có thể có sai số tương đối rất lớn vì giá trị thật của hiệu nhỏ.

Ví dụ:

\[
a=1.234567,\qquad b=1.234566.
\]

Hiệu là:

\[
y=0.000001.
\]

Một sai lệch nhỏ ở chữ số cuối của hai đầu vào có thể thay đổi đáng kể kết quả tương đối.

### Số điều kiện

Với hàm khả vi `y=f(x)` tại điểm `x`, số điều kiện tương đối cục bộ có thể được mô tả gần đúng bởi:

\[
\boxed{\kappa_f(x)=\left|\frac{x f'(x)}{f(x)}\right|}
\]

khi `x\ne0` và `f(x)\ne0`.

Đại lượng này xấp xỉ tỷ lệ giữa phần trăm thay đổi đầu ra và phần trăm thay đổi đầu vào đối với nhiễu nhỏ.

Với hệ tuyến tính `Ax=b` và ma trận khả nghịch, số điều kiện theo chuẩn thường là:

\[
\boxed{\kappa(A)=\|A\|\,\|A^{-1}\|.}
\]

Số điều kiện càng lớn, nghiệm càng nhạy với nhiễu tương đối trong dữ liệu.

## 14. Tính ổn định của thuật toán

**Tính ổn định số** (*numerical stability*) mô tả cách thuật toán phản ứng với sai số phát sinh trong quá trình tính toán, đặc biệt là sai số làm tròn.

- Thuật toán ổn định thường không khuếch đại sai số nội tại quá mức so với độ nhạy vốn có của bài toán.
- Thuật toán không ổn định có thể tạo sai số lớn dù bài toán ban đầu có điều kiện tốt.
- Một thuật toán ổn định không thể khắc phục hoàn toàn một bài toán vốn kém điều kiện.

| Khái niệm | Thuộc về | Câu hỏi |
|---|---|---|
| Tính điều kiện | Bài toán | Đầu ra nhạy thế nào với nhiễu đầu vào? |
| Tính ổn định | Thuật toán | Thuật toán xử lý sai số số học ra sao? |
| Độ chính xác | Kết quả | Đầu ra gần nghiệm đến mức nào? |
| Tính đúng đắn | Đặc tả và thuật toán | Quy trình có giải đúng bài toán đã mô tả không? |

## 15. Số học dấu phẩy động

Máy tính thường biểu diễn số thực bằng định dạng dấu phẩy động (*floating-point*). Một số được lưu gần đúng theo dạng:

\[
x=(-1)^s\times m\times 2^e,
\]

trong đó `s` là bit dấu, `m` là phần định trị và `e` là số mũ theo định dạng.

Do số bit hữu hạn, không phải số thực nào cũng biểu diễn chính xác. Phép toán được làm tròn về giá trị biểu diễn được gần nhất theo quy tắc của môi trường tính toán.

### Ví dụ về biểu diễn

Trong số học nhị phân, `0.5` có biểu diễn hữu hạn, nhưng `0.1` có khai triển nhị phân vô hạn tuần hoàn. Vì vậy, một biểu thức chương trình như:

~~~text
0.1 + 0.2 == 0.3
~~~

có thể cho kết quả `false` trong nhiều môi trường dấu phẩy động thông dụng. Nguyên nhân là ba số thập phân được biểu diễn bằng các giá trị nhị phân gần đúng; phép cộng và phép so sánh làm việc trên các giá trị được lưu đó.

### So sánh số thực

Không nên luôn dùng phép so sánh bằng tuyệt đối cho hai số dấu phẩy động. Một cách kiểm tra gần bằng thường dùng là:

\[
|a-b|\le\varepsilon_{\mathrm{abs}}
+\varepsilon_{\mathrm{rel}}\max(|a|,|b|).
\]

Trong đó `\varepsilon_{\mathrm{abs}}` là dung sai tuyệt đối, hữu ích khi giá trị gần 0; `\varepsilon_{\mathrm{rel}}` là dung sai tương đối, điều chỉnh theo độ lớn của số. Hai dung sai cần được chọn theo quy mô và yêu cầu của bài toán, không lấy một hằng số tùy ý cho mọi trường hợp.

## 16. Thuật toán gần đúng và tiêu chí dừng

Một thuật toán lặp tạo ra dãy giá trị:

\[
x_0,x_1,x_2,\ldots
\]

Mỗi bước dùng giá trị trước để tạo giá trị tiếp theo. Thuật toán thường dừng khi một tiêu chí định trước được thỏa mãn.

Các tiêu chí thường dùng:

- Số bước lặp đạt giới hạn.
- Chênh lệch giữa hai lần lặp liên tiếp nhỏ:

  \[
  \|x_{k+1}-x_k\|\le\varepsilon.
  \]

- Phần dư nhỏ:

  \[
  \|F(x_k)\|\le\varepsilon.
  \]

- Khoảng chứa nghiệm đủ hẹp.
- Ước lượng sai số lý thuyết nhỏ hơn ngưỡng yêu cầu.

Chỉ dùng chênh lệch hai lần lặp liên tiếp có thể gây kết luận sai nếu dãy lặp thay đổi rất chậm nhưng chưa gần nghiệm. Chỉ dùng phần dư cũng chưa đủ nếu bài toán kém điều kiện. Trong thực tế, nên kết hợp nhiều tiêu chí và giới hạn số bước để tránh lặp vô hạn.

## 17. Ví dụ: nghiệm chính xác và nghiệm gần đúng của căn bậc hai

Xét bài toán:

\[
\text{Tìm }x>0\text{ sao cho }x^2-2=0.
\]

Nghiệm chính xác:

\[
x^*=\sqrt2.
\]

Nếu dùng thuật toán số, ta có thể thu được:

\[
\tilde x=1.41421356.
\]

Sai số tuyệt đối xấp xỉ:

\[
|\sqrt2-1.41421356|
\approx3.73\times10^{-9}.
\]

Phần dư:

\[
|\tilde x^2-2|
\]

có thể được tính trực tiếp bằng máy. Sai số nghiệm và phần dư là hai đại lượng khác nhau; khi muốn chứng nhận số chữ số đúng, cần một cận sai số hoặc khoảng chứa nghiệm.

## 18. Phương pháp chia đôi: một nghiệm gần đúng có chứng nhận

Cho hàm liên tục `f` trên đoạn `[a,b]` và:

\[
f(a)f(b)<0.
\]

Theo định lý giá trị trung gian, tồn tại ít nhất một nghiệm trong `(a,b)`.

Phương pháp chia đôi (*bisection method*) lấy trung điểm:

\[
m=\frac{a+b}{2}.
\]

Sau đó chọn nửa đoạn mà hai đầu có dấu hàm trái nhau. Lặp lại quá trình này tạo ra các đoạn lồng nhau chứa nghiệm.

Sau `n` bước, độ dài đoạn không vượt quá:

\[
\frac{b-a}{2^n}.
\]

Nếu lấy trung điểm làm nghiệm gần đúng, sai số tuyệt đối không vượt quá nửa độ dài đoạn cuối:

\[
\boxed{|m_n-x^*|\le\frac{b-a}{2^{n+1}}.}
\]

Đây là một chứng nhận sai số dựa trên giả thiết liên tục và đổi dấu, không chỉ dựa trên phần dư.

### Ví dụ

Tìm nghiệm của `f(x)=x^2-2` trong đoạn `[1,2]`.

- `f(1)=-1`.
- `f(2)=2`.
- Vì hàm liên tục và đổi dấu, đoạn chứa ít nhất một nghiệm.
- Trung điểm đầu tiên là `1.5`.
- `f(1.5)=0.25>0`, nên nghiệm nằm trong `[1,1.5]`.
- Tiếp tục chia đôi, mỗi bước giảm một nửa độ dài khoảng chứa nghiệm.

Sau `n` bước, ta có một khoảng có độ dài không quá `2^{-n}`. Có thể dừng khi cận sai số của trung điểm nhỏ hơn dung sai yêu cầu.

## 19. Phương pháp Newton: nhanh nhưng cần điều kiện

Với phương trình `f(x)=0`, phương pháp Newton dùng công thức lặp:

\[
\boxed{x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}}
\]

khi đạo hàm tồn tại và khác 0 tại điểm lặp.

Phương pháp có thể hội tụ rất nhanh gần nghiệm đơn nếu điểm khởi đầu đủ tốt và các điều kiện trơn thích hợp được thỏa mãn. Tuy nhiên:

- Có thể phân kỳ nếu chọn điểm ban đầu không phù hợp.
- Có thể gặp đạo hàm bằng 0 hoặc rất nhỏ.
- Có thể nhảy ra ngoài miền xác định.
- Hội tụ nhanh cục bộ không bảo đảm hội tụ từ mọi điểm đầu.

Với `f(x)=x^2-2`:

\[
x_{k+1}=\frac12\left(x_k+\frac2{x_k}\right).
\]

Bắt đầu từ `x_0=1.5`, các lần lặp tiến nhanh về `\sqrt2`. Nhưng để khẳng định độ chính xác, vẫn cần kiểm tra sai số, phần dư và điều kiện hội tụ.

## 20. Tích phân gần đúng: bài toán và phép tính

Tích phân:

\[
I=\int_a^b f(x)\,dx
\]

là một đại lượng toán học được xác định bởi giới hạn tổng Riemann khi các phân hoạch ngày càng mịn, nếu tích phân tồn tại.

Máy tính có thể xấp xỉ bằng quy tắc hình thang:

\[
T_n=h\left[
\frac{f(x_0)+f(x_n)}2+
\sum_{i=1}^{n-1}f(x_i)
\right],
\]

với:

\[
h=\frac{b-a}{n},\qquad x_i=a+ih.
\]

Khi `f` có đạo hàm bậc hai liên tục, sai số của quy tắc hình thang ghép thỏa cận:

\[
|I-T_n|
\le\frac{(b-a)^3}{12n^2}
\max_{x\in[a,b]}|f''(x)|.
\]

Đây là cận lý thuyết cho sai số rời rạc hóa, không bao gồm mọi sai số làm tròn khi triển khai bằng máy.

Tăng `n` thường giảm sai số rời rạc hóa theo bậc hai trong điều kiện trên, nhưng cũng tăng số phép tính. Với hàm có điểm kỳ dị hoặc đạo hàm bậc hai không bị chặn, không thể áp dụng cận này trực tiếp.

## 21. Ví dụ: xấp xỉ tích phân bằng quy tắc hình thang

Xét:

\[
I=\int_0^1x^2\,dx=\frac13.
\]

Chia đoạn thành `n=2` khoảng:

\[
h=\frac12,\qquad
x_0=0,\ x_1=\frac12,\ x_2=1.
\]

Quy tắc hình thang:

\[
\begin{aligned}
T_2
&=\frac12\left[
\frac{f(0)+f(1)}2+f\left(\frac12\right)
\right]\\
&=\frac12\left[\frac12+\frac14\right]\\
&=\frac38=0.375.
\end{aligned}
\]

Giá trị chính xác:

\[
I=\frac13\approx0.3333333.
\]

Sai số tuyệt đối:

\[
|T_2-I|=\frac1{24}\approx0.0416667.
\]

Kết quả `0.375` không phải đáp án chính xác, nhưng là một xấp xỉ có thể đánh giá được. Nếu tăng số khoảng và dùng cận sai số, ta có thể kiểm soát độ chính xác.

## 22. Phân biệt độ chính xác của mô hình với độ chính xác của phép tính

Giả sử mô hình dự đoán:

\[
T(r)=T_0+ar+br^2.
\]

Thuật toán có thể tính `T(r)` với sai số dấu phẩy động rất nhỏ. Tuy nhiên, nếu mô hình bỏ qua tải nền, cache, mạng hoặc dao động phần cứng, dự đoán vẫn có thể khác thời gian thực tế đáng kể.

Ta cần phân biệt:

- **Độ chính xác số:** kết quả thuật toán gần giá trị toán học của mô hình đến mức nào.
- **Độ chính xác mô hình:** mô hình phản ánh hiện tượng thực tế đến mức nào.
- **Độ chính xác dữ liệu:** đầu vào đo được gần giá trị thực của đại lượng đến mức nào.

Cải thiện thuật toán số không tự động cải thiện mô hình. Ngược lại, mô hình tốt cũng không bảo đảm kết quả nếu triển khai tính toán không ổn định.

## 23. Đánh giá một phương pháp gần đúng

Khi so sánh hai phương pháp giải cùng bài toán, cần đánh giá trên cùng tiêu chuẩn:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Tính hội tụ | Phương pháp có tiến đến nghiệm khi tăng số bước không? |
| Tốc độ hội tụ | Sai số giảm nhanh đến mức nào? |
| Độ ổn định | Sai số làm tròn có bị khuếch đại không? |
| Độ nhạy dữ liệu | Bài toán có điều kiện tốt không? |
| Chi phí | Cần bao nhiêu phép tính và bộ nhớ? |
| Chứng nhận | Có cận sai số hoặc khoảng nghiệm được bảo đảm không? |
| Phạm vi áp dụng | Điều kiện đầu vào nào phải được thỏa mãn? |

Một phương pháp nhanh không nhất thiết tốt nhất nếu nó dễ phân kỳ hoặc không cung cấp cách đánh giá sai số. Một phương pháp chậm hơn nhưng có chứng nhận sai số có thể phù hợp hơn trong ứng dụng cần độ tin cậy cao.

## 24. Quy trình giải bài toán bằng tính toán gần đúng

Một quy trình có trách nhiệm thường gồm:

1. **Phát biểu bài toán:** xác định đầu vào, đầu ra, miền và điều kiện nghiệm.
2. **Kiểm tra mô hình:** xác định giả thiết và giới hạn của mô hình toán học.
3. **Xác định yêu cầu chính xác:** chọn sai số tuyệt đối, tương đối hoặc tiêu chí khác.
4. **Chọn phương pháp:** cân nhắc tính hội tụ, ổn định, chi phí và khả năng chứng nhận.
5. **Chuẩn bị dữ liệu:** xác định đơn vị, độ chính xác và cách biểu diễn đầu vào.
6. **Thực hiện thuật toán:** ghi lại tham số, điểm khởi đầu, số bước và phiên bản phương pháp.
7. **Kiểm tra kết quả:** tính phần dư, kiểm tra ràng buộc và ước lượng sai số.
8. **Kiểm tra độ nhạy:** đánh giá ảnh hưởng của nhiễu đầu vào hoặc thay đổi tham số.
9. **Báo cáo:** nêu giá trị gần đúng, sai số, đơn vị và điều kiện áp dụng.
10. **Tái lập:** lưu dữ liệu, cấu hình và quy trình để có thể lặp lại phép tính.

## 25. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Coi phương pháp giải là chính bài toán | Một bài toán có thể có nhiều phương pháp khác nhau | Tách đặc tả toán học khỏi thuật toán |
| Coi số thập phân được in ra là nghiệm chính xác | Máy tính chỉ hiển thị một số chữ số hữu hạn | Ghi rõ đó là nghiệm gần đúng |
| Cho rằng nhiều chữ số hơn đồng nghĩa chính xác hơn | Chữ số có thể bị ảnh hưởng bởi sai số làm tròn hoặc mô hình | Báo cáo cận sai số hoặc chứng nhận |
| Dùng phần dư nhỏ để khẳng định sai số nghiệm nhỏ | Bài toán kém điều kiện có thể có phần dư nhỏ nhưng nghiệm lệch lớn | Phân tích điều kiện hoặc dùng cận sai số |
| Nhầm tính điều kiện với tính ổn định | Một thuộc tính thuộc bài toán, một thuộc tính thuộc thuật toán | Đánh giá cả hai riêng biệt |
| Bỏ qua sai số mô hình | Kết quả số chính xác vẫn có thể không sát hiện tượng thực | Kiểm tra giả thiết và dữ liệu |
| Dùng tiêu chí dừng chỉ dựa trên số bước | Thuật toán có thể dừng khi chưa đủ chính xác | Kết hợp phần dư, chênh lệch và giới hạn sai số |
| Dùng Newton mà không kiểm tra đạo hàm | Đạo hàm nhỏ hoặc bằng 0 có thể làm bước lặp bất thường | Kiểm tra điều kiện và chọn điểm đầu phù hợp |
| Tăng số điểm tích phân vô hạn | Chi phí tăng và sai số làm tròn có thể tích lũy | Cân bằng sai số rời rạc hóa và làm tròn |
| So sánh số thực bằng dấu bằng tuyệt đối | Biểu diễn nhị phân có thể không chính xác tuyệt đối | Dùng dung sai tuyệt đối và tương đối phù hợp |

## 26. Ghi nhớ

- Bài toán toán học xác định dữ liệu, giả thiết, điều kiện và đối tượng cần tìm; phương pháp giải là quy trình tìm đối tượng đó.
- Mô hình toán học biểu diễn vấn đề thực tế; thuật toán tính toán trên mô hình và dữ liệu.
- Nghiệm chính xác thỏa điều kiện toán học; nghiệm gần đúng chỉ cần nằm trong mức sai số chấp nhận được đã xác định.
- Nghiệm ký hiệu và nghiệm số là hai cách biểu diễn, không phải hai bài toán khác nhau.
- Máy tính dùng số bit hữu hạn nên nhiều số thực và phép tính chỉ được biểu diễn gần đúng.
- Sai số có thể đến từ dữ liệu, mô hình, cắt cụt, rời rạc hóa, làm tròn và dừng lặp.
- Sai số tuyệt đối là `|x−x̃|`; sai số tương đối là `|x−x̃|/|x|` khi mẫu khác 0.
- Phần dư nhỏ không tự động bảo đảm sai số nghiệm nhỏ.
- Tính điều kiện mô tả độ nhạy của bài toán; tính ổn định mô tả cách thuật toán xử lý sai số.
- Tiêu chí dừng nên kết hợp phần dư, thay đổi giữa các lần lặp và ước lượng sai số.
- Kết quả gần đúng cần đi kèm đơn vị, sai số, phương pháp và điều kiện áp dụng.
- Độ chính xác số, độ chính xác mô hình và độ chính xác dữ liệu phải được đánh giá riêng.
