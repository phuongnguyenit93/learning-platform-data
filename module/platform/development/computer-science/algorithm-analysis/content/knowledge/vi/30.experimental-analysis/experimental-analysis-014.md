# Phân tích thực nghiệm

## Vì sao khớp một đường cong hữu hạn không chứng minh được cận tiệm cận

Khi đo thời gian chạy của một thuật toán, ta thường thu được một bảng hữu hạn gồm kích thước đầu vào \(n\) và thời gian quan sát \(t\). Có thể thử khớp các điểm này với những mô hình như \(an+b\), \(an\log n+bn+c\), \(an^2+bn+c\) hoặc \(an^b\). Một đường cong có sai số nhỏ giúp mô tả dữ liệu đã đo và có thể hỗ trợ dự đoán trong một miền gần đó. Nhưng nó không chứng minh được thuật toán có cận tiệm cận tương ứng khi \(n\) tăng không giới hạn.

Lý do mang tính toán học: mọi thí nghiệm chỉ quan sát một số hữu hạn đầu vào, trong khi phát biểu tiệm cận nói về tất cả kích thước đủ lớn. Có vô hạn hàm khác nhau cùng nhận đúng các giá trị tại những điểm đã đo nhưng tăng trưởng rất khác sau điểm cuối. Một hàm có thể trùng với \(n^2\) trên toàn bộ miền thử nghiệm rồi tăng như \(n^3\), \(2^n\) hoặc nhanh hơn ở những kích thước chưa được đo. Dữ liệu hữu hạn không thể loại trừ mọi khả năng đó.

Điều này không làm cho phân tích thực nghiệm trở nên vô ích. Đo đạc giúp kiểm tra giả thuyết, tìm điểm nghẽn, so sánh cách cài đặt và đánh giá hiệu năng trong miền sử dụng thực tế. Điều cần tránh là chuyển một kết quả mô tả hữu hạn thành kết luận chứng minh về mọi đầu vào đủ lớn.

Bài học thuộc chương **Phân tích thực nghiệm** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Chủ đề này giúp đặt đúng vai trò của dữ liệu benchmark bên cạnh chứng minh toán học: thực nghiệm cung cấp bằng chứng quan sát được, còn cận tiệm cận cần lập luận áp dụng cho toàn bộ miền kích thước đủ lớn.

Sau bài học, người học có thể:

- Phân biệt khớp đường cong với chứng minh cận tiệm cận.
- Phát biểu định nghĩa lượng từ của \(O\), \(\Omega\) và \(\Theta\).
- Giải thích vì sao một tập hữu hạn điểm không xác định duy nhất quy luật tăng trưởng.
- Xây dựng hai hàm trùng trên miền đo nhưng khác bậc tăng trưởng về sau.
- Nhận diện nguy cơ ngoại suy ra ngoài miền dữ liệu.
- Phân biệt mô hình thời gian thực nghiệm với hàm đếm phép toán.
- Đánh giá vai trò và giới hạn của hồi quy, đồ thị log-log, \(R^2\) và phần dư.
- Nhận diện các yếu tố gây nhiễu như JIT, cache, GC, I/O và tải nền.
- Thiết kế benchmark để so sánh giả thuyết trong một miền đầu vào xác định.
- Kết hợp phép đo với chứng minh vòng lặp, hệ thức truy hồi, cận dưới và bất biến.
- Viết kết luận thực nghiệm có phạm vi, giả định và giới hạn rõ ràng.

## 1. Từ bảng đo đến câu hỏi về tăng trưởng

Một benchmark có thể tạo ra dữ liệu như sau:

| Kích thước đầu vào \(n\) | Thời gian đo |
|---:|---:|
| 1.000 | 0,8 ms |
| 2.000 | 1,8 ms |
| 4.000 | 4,0 ms |
| 8.000 | 8,7 ms |
| 16.000 | 18,9 ms |

Các con số trong bảng chỉ minh họa cách suy luận. Ta có thể vẽ chúng, tính tỷ lệ thời gian giữa hai kích thước liên tiếp và thử một số mô hình.

Nếu tăng n gấp đôi khiến thời gian xấp xỉ gấp đôi, ta có thể đặt giả thuyết rằng thuật toán có hành vi gần tuyến tính trong miền đã đo. Nếu thời gian tăng gần bốn lần, giả thuyết bậc hai có thể đáng khảo sát. Nếu mức tăng thay đổi theo n, một mô hình \(n\log n\) hoặc mô hình khác có thể phù hợp hơn.

Nhưng mỗi nhận xét trên mới mô tả các điểm quan sát. Nó chưa cho biết điều gì chắc chắn xảy ra với mọi n lớn hơn điểm đo cuối.

### 1.1. Ba câu hỏi không được đánh đồng

Khi xem một đường cong thực nghiệm, hãy tách ba câu hỏi:

1. **Mô tả:** Mô hình nào khớp tốt với những điểm đã đo?
2. **Dự đoán:** Mô hình nào dự đoán hợp lý trong một miền kích thước sắp sử dụng?
3. **Chứng minh:** Có thể chứng minh thuật toán thỏa cận nào cho mọi đầu vào đủ lớn?

Câu hỏi thứ nhất là bài toán khớp mô hình. Câu hỏi thứ hai là bài toán dự báo với giả định và rủi ro ngoại suy. Câu hỏi thứ ba là bài toán phân tích độ phức tạp toán học.

Một mô hình có thể trả lời tốt câu hỏi thứ nhất nhưng không đủ cơ sở cho câu hỏi thứ ba.

### 1.2. Đường cong mô tả dữ liệu quan sát

Giả sử ta chọn mô hình:

\[
\widehat T(n)=an^2+bn+c
\]

Các tham số \(a,b,c\) được ước lượng từ một số điểm. Ký hiệu mũ trên \(\widehat T\) nhắc rằng đây là giá trị dự đoán của mô hình, không nhất thiết là hàm thời gian thực tế T của thuật toán.

Sai số giữa quan sát và dự đoán tại điểm \(n_i\) có thể viết:

\[
e_i=t_i-\widehat T(n_i)
\]

Ta có thể đánh giá sai số tổng thể bằng tổng bình phương sai số, sai số tuyệt đối trung bình hoặc một tiêu chí khác. Những chỉ số này nói về mức phù hợp trên dữ liệu được dùng để đánh giá; chúng không tự chứng minh quan hệ tiệm cận.

### 1.3. Kích thước đầu vào phải được định nghĩa

Trước khi khớp đường cong, cần xác định n là gì:

- Số phần tử của mảng?
- Số đỉnh hoặc số cạnh của đồ thị?
- Độ dài chuỗi?
- Số bit của số nguyên?
- Số bản ghi hay tổng số byte?
- Số phần tử và độ dài biểu diễn của mỗi phần tử?

Nếu một thuật toán nhận đồ thị, dùng riêng số đỉnh n trong khi số cạnh m thay đổi mạnh có thể làm mất thông tin. Thời gian có thể phụ thuộc \(n+m\), \(nm\), mật độ đồ thị hoặc một tham số cấu trúc khác.

Một mô hình thực nghiệm chỉ có ý nghĩa khi biến đầu vào và cách sinh dữ liệu được mô tả rõ.

## 2. Cận tiệm cận là phát biểu với lượng từ

Ký pháp tiệm cận không được định nghĩa bằng việc một đường cong “trông giống” đường khác trên biểu đồ. Nó được định nghĩa bằng các bất đẳng thức đúng từ một ngưỡng nào đó trở đi.

### 2.1. Big-O: cận trên tiệm cận

Với hai hàm không âm f và g, ta nói:

\[
f(n)\in O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
\forall n\ge n_0,\quad
0\le f(n)\le c\,g(n)
\]

Ý nghĩa: sau một ngưỡng hữu hạn, f không tăng nhanh hơn g quá một hệ số hằng.

Có ba điểm quan trọng:

- Phải tồn tại một hằng số c.
- Phải tồn tại một ngưỡng \(n_0\).
- Bất đẳng thức phải đúng với mọi n từ ngưỡng đó trở đi.

Một bảng đo chỉ kiểm tra một số n hữu hạn. Nó không thể trực tiếp kiểm tra điều kiện “với mọi \(n\ge n_0\)” trên vô hạn giá trị.

### 2.2. Big-Omega: cận dưới tiệm cận

Ta nói:

\[
f(n)\in \Omega(g(n))
\]

nếu tồn tại \(c>0\) và \(n_0\) sao cho:

\[
\forall n\ge n_0,\quad
f(n)\ge c\,g(n)\ge 0
\]

Cận dưới khẳng định f không nhỏ hơn g quá một hệ số hằng sau ngưỡng. Một số phép đo lớn không chứng minh cận dưới cho mọi đầu vào đủ lớn.

### 2.3. Big-Theta: cận chặt tiệm cận

Ta nói:

\[
f(n)\in \Theta(g(n))
\]

nếu tồn tại \(c_1,c_2>0\) và \(n_0\) sao cho:

\[
\forall n\ge n_0,\quad
c_1g(n)\le f(n)\le c_2g(n)
\]

Đây là sự kết hợp của cận dưới và cận trên:

\[
f(n)\in\Theta(g(n))
\iff
f(n)\in O(g(n))
\text{ và }
f(n)\in\Omega(g(n))
\]

Một đường cong khớp với \(n^2\) trong vùng đo không đủ chứng minh cả hai bất đẳng thức.

### 2.4. Phân biệt cận tiệm cận và dự đoán thời gian cụ thể

Phát biểu \(T(n)\in O(n^2)\) không nói thời gian là \(0,8n^2\) mili giây. Nó chỉ nói tồn tại một hệ số hằng và ngưỡng sao cho bất đẳng thức đúng.

Thời gian thực nghiệm còn phụ thuộc máy, compiler, hệ điều hành, dữ liệu, trạng thái cache và cách đo. Hệ số trong mô hình hồi quy có thể hữu ích cho một môi trường cụ thể nhưng không phải hằng số phổ quát của thuật toán.

## 3. Vì sao dữ liệu hữu hạn không xác định được hành vi vô hạn?

Giả sử ta đo tại các kích thước:

\[
n_1,n_2,\ldots,n_k
\]

Tập điểm đo chỉ chứa k giá trị hữu hạn. Có vô hạn hàm nhận cùng các giá trị tại tất cả điểm đó.

Ta có thể xây dựng một hàm mới bằng cách giữ nguyên giá trị tại các điểm đo và thay đổi hành vi ở những kích thước chưa đo. Không có phép khớp nào trên riêng tập điểm hữu hạn có thể loại trừ toàn bộ các hàm như vậy nếu không thêm giả định về dạng hàm hoặc cấu trúc thuật toán.

### 3.1. Phản ví dụ bằng hàm từng đoạn

Giả sử đã đo mọi kích thước từ 1 đến N và dữ liệu đúng bằng:

\[
f(n)=n^2
\]

Xét hàm thứ hai:

\[
g(n)=
\begin{cases}
n^2,&n\le N\\
n^3,&n>N
\end{cases}
\]

Trên toàn bộ miền đo, hai hàm giống hệt nhau:

\[
\forall n\le N,\quad f(n)=g(n)
\]

Do đó, mọi đồ thị, sai số hồi quy và hệ số khớp tính từ các điểm đó đều giống nhau.

Nhưng khi n lớn hơn N:

- \(f(n)\in\Theta(n^2)\).
- \(g(n)\in\Theta(n^3)\).

Đặc biệt, g không thuộc \(O(n^2)\). Với mọi hằng số c, chọn n lớn hơn cả N và c, ta có:

\[
g(n)=n^3>cn^2
\]

Vậy không thể có c và \(n_0\) thỏa định nghĩa Big-O cho g với hàm \(n^2\).

### 3.2. Phản ví dụ bằng phép nội suy

Giả sử dữ liệu tại các điểm \(n_1,\ldots,n_k\) được khớp chính xác bởi một đa thức p. Đặt:

\[
q(n)=p(n)+
\left(\prod_{i=1}^{k}(n-n_i)^2\right)2^n
\]

Tại mỗi điểm đo \(n_j\), tích có thừa số \((n_j-n_j)^2=0\), nên:

\[
q(n_j)=p(n_j)
\]

Hai hàm khớp chính xác tất cả điểm đã đo. Tuy nhiên, thành phần \(2^n\) nhân với đa thức sẽ chi phối tăng trưởng của q về sau, trong khi p chỉ là đa thức.

Ví dụ này cho thấy ngay cả khớp chính xác, không có sai số tại mọi điểm đo, cũng không xác định được tăng trưởng tiệm cận.

### 3.3. Ý nghĩa của phản ví dụ

Phản ví dụ không khẳng định thuật toán thực tế nhất định sẽ đột ngột đổi từ \(n^2\) sang \(n^3\). Nó chứng minh một điều hẹp nhưng quan trọng: dữ liệu hữu hạn tự nó không đủ để suy ra quy luật ở ngoài miền đã quan sát.

Để đưa ra kết luận mạnh hơn, cần thêm thông tin như:

- Mã nguồn và cấu trúc vòng lặp.
- Đặc tả đầu vào.
- Mô hình chi phí đã xác định.
- Chứng minh về số lần thực hiện phép toán.
- Cận trên hoặc cận dưới toán học.
- Giả định được nêu rõ về lớp hàm hoặc workload.

### 3.4. Nhiều điểm hơn vẫn là hữu hạn

Tăng số điểm đo từ 5 lên 500 hoặc 5.000 có thể cải thiện độ tin cậy của mô hình trong miền quan sát. Nhưng nếu vẫn chỉ có một số điểm hữu hạn, lập luận về việc tồn tại những hàm trùng tại các điểm đo vẫn còn nguyên.

Số mẫu lớn giúp giảm một số bất định thống kê; nó không biến phép đo thành chứng minh trên vô hạn đầu vào.

## 4. Khớp tốt không đồng nghĩa với đúng về mặt tiệm cận

Một mô hình có thể khớp tốt vì nó mô tả đúng vùng dữ liệu hiện có, vì các mô hình khác gần nhau trên vùng đó hoặc vì tập dữ liệu quá hẹp để phân biệt.

### 4.1. Các hàm khác nhau có thể gần nhau trong miền nhỏ

Trên một khoảng hữu hạn, các hàm \(n\), \(n\log n\), \(n^{1.2}\) và \(n^{1.5}\) có thể tạo ra các đường cong tương đối gần nhau sau khi điều chỉnh hệ số.

Ví dụ, nếu chỉ đo n từ 100 đến 200, hệ số nhân và hằng số cộng có thể khiến nhiều mô hình có sai số nhỏ. Khi n tăng lên nhiều bậc độ lớn, khoảng cách giữa các mô hình có thể mở rộng.

### 4.2. Hệ số hằng có thể che khuất bậc tăng trưởng

Giả sử:

\[
T_A(n)=1000n
\]

và:

\[
T_B(n)=n^2
\]

Với n nhỏ hơn 1000, thuật toán B có thể nhanh hơn A theo mô hình lý tưởng. Khi n đủ lớn, thành phần bậc hai sẽ vượt thành phần tuyến tính.

Nếu miền benchmark chỉ chứa n nhỏ, ta có thể kết luận sai rằng B “tăng trưởng tốt hơn” chỉ vì hệ số hằng của A lớn.

Điều này không làm thay đổi quan hệ tiệm cận:

\[
1000n\in\Theta(n),\qquad n^2\in\Theta(n^2)
\]

### 4.3. Hằng số và số hạng bậc thấp

Một mô hình thực tế có thể có dạng:

\[
T(n)=an^2+bn+c
\]

Khi n nhỏ, bn hoặc c có thể chi phối tổng thời gian. Khi n lớn, \(an^2\) mới chi phối nếu a dương.

Nếu miền đo chưa đủ lớn để số hạng bậc cao chiếm ưu thế, việc nhận diện bậc tăng trưởng từ dữ liệu có thể rất khó.

### 4.4. Hàm logarit và các bậc gần nhau

Các hàm:

\[
n,\quad n\log n,\quad n^{1.1},\quad n^{1.2}
\]

có tốc độ tăng khác nhau về mặt tiệm cận, nhưng trên một khoảng n hẹp, sự khác biệt có thể nhỏ so với nhiễu đo.

Do đó, không nên chọn một lớp phức tạp chỉ vì đường cong của nó có vẻ gần các điểm hơn một chút.

## 5. Hồi quy và curve fitting thực sự trả lời điều gì?

Khớp đường cong là quá trình chọn một họ mô hình và ước lượng tham số để mô tả dữ liệu. Kết quả luôn phụ thuộc vào họ mô hình đã chọn, tiêu chí tối ưu và cách lấy mẫu.

### 5.1. Mô hình tuyến tính theo tham số

Một số mô hình tăng trưởng có thể viết tuyến tính theo tham số:

\[
T(n)=a n^2+bn+c
\]

Ta ước lượng a, b, c bằng least squares hoặc một phương pháp khác. Nếu các giả định của mô hình phù hợp, tham số ước lượng có thể mô tả dữ liệu tốt.

Nhưng việc thuật toán có cấu trúc \(n^2\) hay không là câu hỏi khác. Hồi quy chỉ đánh giá mức phù hợp của dạng đã chọn trên các quan sát.

### 5.2. Khớp mô hình lũy thừa bằng log-log

Với giả thuyết:

\[
T(n)=a n^b
\]

lấy log hai vế:

\[
\log T(n)=\log a+b\log n
\]

Ta có thể hồi quy \(\log T\) theo \(\log n\). Độ dốc ước lượng gần b có thể gợi ý bậc tăng trưởng trong miền đo.

Tuy nhiên, độ dốc đó không phải chứng minh rằng:

\[
T(n)\in\Theta(n^b)
\]

cho mọi n đủ lớn. Kết luận chỉ là dữ liệu trong miền đã đo tương thích với một mô hình lũy thừa có số mũ gần giá trị ước lượng, trong các giả định của phép hồi quy.

### 5.3. Mô hình \(n\log n\)

Có thể thử:

\[
T(n)=a n\log n+bn+c
\]

Mô hình này có thể phù hợp với dữ liệu của một thuật toán sắp xếp. Nhưng để chứng minh cận \(O(n\log n)\), cần phân tích thuật toán hoặc dùng định lý phù hợp, chẳng hạn đếm số phép so sánh hay phân tích hệ thức truy hồi.

### 5.4. Chọn mô hình sau khi xem dữ liệu

Nếu thử hàng chục mô hình rồi chỉ báo mô hình có \(R^2\) cao nhất, kết quả có nguy cơ bị overfitting và selection bias. Mô hình được chọn có thể chỉ tận dụng đặc điểm ngẫu nhiên của mẫu.

Một quy trình tốt hơn là:

- Nêu các mô hình và lý do chọn trước khi phân tích.
- Tách dữ liệu dùng khớp khỏi dữ liệu dùng đánh giá dự báo.
- Kiểm tra phần dư.
- So sánh mô hình đơn giản với mô hình phức tạp.
- Báo cáo bất định của tham số.
- Giới hạn kết luận trong miền dữ liệu và giả định.

Ngay cả quy trình tốt cũng không biến hồi quy thành chứng minh tiệm cận.

## 6. Vì sao \(R^2\) cao không phải là chứng minh?

Hệ số xác định \(R^2\) thường được dùng để mô tả mức độ biến thiên của dữ liệu được giải thích bởi mô hình hồi quy.

Một \(R^2\) gần 1 có thể cho thấy mô hình mô tả tốt dữ liệu đã dùng để khớp. Nhưng nó không trả lời:

- Mô hình có đúng ngoài miền quan sát không?
- Dạng hàm có phải là dạng tăng trưởng thực sự không?
- Có mô hình khác cũng khớp tương đương không?
- Các mẫu có độc lập không?
- Dữ liệu có bị nhiễu hoặc thiên lệch không?
- Thuật toán có hành vi khác trên đầu vào đối kháng không?
- Bậc tăng trưởng có được chứng minh cho mọi n đủ lớn không?

### 6.1. \(R^2\) cao trên miền hẹp

Một hàm cong nhẹ có thể gần đường thẳng trên một khoảng nhỏ. Nếu chỉ đo trong khoảng đó, mô hình tuyến tính có thể có \(R^2\) cao dù quy luật dài hạn không tuyến tính.

### 6.2. \(R^2\) không kiểm tra lượng từ

Định nghĩa Big-O chứa mệnh đề tồn tại c và \(n_0\), rồi yêu cầu bất đẳng thức đúng với mọi n sau ngưỡng. \(R^2\) không kiểm tra được điều kiện này. Nó là thống kê mô tả dữ liệu, không phải bộ chứng minh cho mệnh đề logic.

### 6.3. Phần dư và kiểm định ngoài mẫu

Phân tích phần dư giúp phát hiện mô hình bỏ sót xu hướng trong miền quan sát. Đánh giá trên dữ liệu ngoài mẫu giúp kiểm tra dự báo trên những kích thước chưa dùng khi khớp.

Đây là các bước có giá trị. Tuy vậy, dữ liệu ngoài mẫu vẫn hữu hạn. Vượt qua kiểm định ngoài mẫu không chứng minh hành vi trên mọi kích thước đầu vào.

## 7. Ngoại suy ra ngoài miền đo

Nội suy ước lượng giá trị bên trong miền đã có dữ liệu. Ngoại suy dự đoán bên ngoài miền đó. Ngoại suy thường rủi ro hơn vì nó phụ thuộc mạnh vào giả định về mô hình.

### 7.1. Ví dụ tăng kích thước

Nếu benchmark chỉ đo đến \(n=10^5\), dự đoán tại \(n=2\cdot10^5\) đã là ngoại suy, dù khoảng cách chưa quá lớn. Dự đoán tại \(n=10^{12}\) còn phụ thuộc nhiều hơn vào giả định rằng:

- Cùng thuật toán vẫn được dùng.
- Cùng cấu trúc dữ liệu vẫn phù hợp.
- Không có giới hạn bộ nhớ hoặc I/O mới.
- Runtime và phần cứng không đổi đáng kể.
- Hành vi cache và phân trang không chuyển chế độ.
- Dữ liệu lớn hơn không kích hoạt đường xử lý khác.

Trong thực tế, các giả định này thường không giữ nguyên khi quy mô tăng nhiều bậc.

### 7.2. Chuyển chế độ hiệu năng

Một thuật toán có thể chuyển từ CPU-bound sang memory-bound hoặc I/O-bound khi n tăng. Một cấu trúc dữ liệu vừa RAM ở kích thước nhỏ có thể phải phân trang ở kích thước lớn. Một chỉ mục có thể vừa cache rồi không còn vừa cache.

Đường cong thời gian vì vậy có thể đổi hình dạng mà không có thay đổi trong mã nguồn.

### 7.3. Giới hạn bộ nhớ

Nếu thuật toán cần \(O(n)\) bộ nhớ, tại một kích thước nào đó hệ thống có thể bắt đầu swap hoặc thất bại do hết bộ nhớ. Khi đó benchmark không còn đo cùng chế độ thực thi như trước.

### 7.4. Giới hạn số nguyên và biểu diễn

Kích thước dữ liệu lớn có thể làm thay đổi kiểu số, độ dài biểu diễn hoặc chi phí xử lý. Ví dụ, phép toán trên số nguyên có độ dài bit tăng theo n không nhất thiết có chi phí hằng số. Mô hình chỉ đếm số phần tử có thể bỏ qua chi phí bit.

### 7.5. Ngoại suy phải kèm miền hiệu lực

Nếu dùng mô hình để dự đoán, hãy ghi rõ miền n đã đo và miền n dự đoán. Không viết “thuật toán có độ phức tạp \(O(n\log n)\)” chỉ vì đường hồi quy dự đoán thời gian tốt. Có thể viết “trong miền \(10^3\) đến \(10^6\), số liệu quan sát phù hợp với mô hình \(an\log n+bn+c\); kết quả chưa chứng minh cận tiệm cận”.

## 8. Dữ liệu thực nghiệm có thể bị nhiễu như thế nào?

Thời gian thực thi đo bằng đồng hồ không chỉ phản ánh số phép toán của thuật toán. Nó còn bao gồm các chi phí của môi trường.

### 8.1. Khởi động và JIT

Lần chạy đầu có thể gồm nạp lớp, khởi tạo runtime và biên dịch động. Nếu không tách warm-up khỏi vùng đo, các mẫu có thể thuộc những chế độ thực thi khác nhau.

### 8.2. Cache và locality

Một working set nhỏ có thể nằm trong cache CPU. Một lần chạy tiếp theo có thể nhanh hơn nhờ cache hit. Khi n tăng vượt dung lượng cache, thời gian có thể tăng nhanh hơn dự đoán dựa trên số phép toán.

### 8.3. Garbage collection

GC có thể tạo pause hoặc cạnh tranh CPU. Nếu một mẫu có GC và mẫu khác không có, thời gian có thể khác đáng kể dù thuật toán thực hiện cùng số thao tác logic.

### 8.4. I/O và page cache

Đọc dữ liệu từ RAM khác với đọc từ thiết bị lưu trữ. Page cache có thể làm lần đọc sau nhanh hơn. Với thuật toán ngoài bộ nhớ, số lần truyền khối dữ liệu có thể quan trọng hơn số phép toán CPU.

### 8.5. Scheduler và tải nền

Tiến trình khác có thể tranh CPU, bộ nhớ, băng thông hoặc thiết bị I/O. Thời gian wall-clock tăng không nhất thiết phản ánh thuật toán có thêm phép toán.

### 8.6. Tần số CPU và nhiệt độ

Tần số CPU có thể thay đổi theo tải và nhiệt độ. Benchmark dài có thể chịu thermal throttling. Nếu không ghi điều kiện hệ thống, so sánh giữa hai phiên chạy có thể không công bằng.

### 8.7. Dữ liệu và phân bố đầu vào

Cùng kích thước n nhưng đầu vào khác nhau có thể tạo số phép toán khác nhau. Thuật toán quicksort, chẳng hạn, có thể có hành vi khác tùy cách chọn pivot và phân bố dữ liệu. Một mẫu ngẫu nhiên không đại diện cho trường hợp xấu nhất.

### 8.8. Sai số đo

Với thao tác rất ngắn, độ phân giải đồng hồ, overhead của bộ đo và chi phí gọi hàm có thể chiếm phần đáng kể. Cần đo đủ số thao tác hoặc dùng công cụ phù hợp, nhưng không được để việc gom lô làm thay đổi workload mục tiêu.

## 9. Từ thời gian chạy đến số phép toán

Muốn lập luận về độ phức tạp, thường cần mô hình hóa số thao tác của thuật toán thay vì chỉ dựa vào thời gian đồng hồ.

### 9.1. Đếm thao tác trong vòng lặp

    for i = 1 to n:
        for j = 1 to n:
            process(i, j)

Nếu process có chi phí hằng số theo mô hình đang xét, số lần gọi là:

\[
C(n)=n\cdot n=n^2
\]

Từ cấu trúc vòng lặp, ta có thể chứng minh:

\[
C(n)\in\Theta(n^2)
\]

Đây là lập luận về số thao tác cho mọi n, không phải kết quả hồi quy từ vài lần chạy.

### 9.2. Vòng lặp tam giác

    for i = 1 to n:
        for j = 1 to i:
            process(i, j)

Số lần gọi:

\[
C(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
\]

Do đó:

\[
C(n)\in\Theta(n^2)
\]

Phép tính tổng chứng minh quan hệ cho mọi n dương.

### 9.3. Hệ thức truy hồi

Với thuật toán chia để trị, có thể xây dựng hệ thức:

\[
T(n)=aT(n/b)+f(n)
\]

Sau đó dùng cây đệ quy, định lý Master hoặc phương pháp thế để tìm cận. Chứng minh phải kiểm tra điều kiện áp dụng và trường hợp cơ sở.

Dữ liệu benchmark có thể giúp kiểm tra liệu cài đặt có hành vi gần với mô hình dự đoán hay không. Nó không thay thế việc thiết lập và giải hệ thức.

### 9.4. Chi phí của phép toán

Nếu đầu vào chứa số nguyên rất lớn, phép cộng hoặc nhân không nhất thiết có chi phí hằng số. Cần xác định đang dùng mô hình RAM với từ máy cố định hay mô hình bit complexity.

Tương tự, nếu thuật toán thao tác với dữ liệu lưu ngoài, mô hình I/O có thể phù hợp hơn mô hình chỉ đếm phép toán CPU.

### 9.5. Phân biệt hàm lý thuyết và thời gian thực tế

Có thể mô tả:

\[
T_{\mathrm{wall}}(n)
\approx
\alpha C(n)+
T_{\mathrm{memory}}(n)+
T_{\mathrm{I/O}}(n)+
T_{\mathrm{runtime}}(n)
\]

Đây là cách phân rã khái niệm, không phải công thức chính xác cho mọi hệ thống. Nó nhắc rằng thời gian đo gồm nhiều thành phần. C(n) có thể được chứng minh bằng phân tích thuật toán; các thành phần môi trường cần đo hoặc mô hình hóa riêng.

## 10. Ví dụ: hai thuật toán sắp xếp và một miền benchmark nhỏ

Giả sử so sánh insertion sort và merge sort. Phân tích lý thuyết cho biết:

- Insertion sort có thời gian xấu nhất \(\Theta(n^2)\).
- Merge sort có thời gian \(\Theta(n\log n)\) trong mô hình so sánh chuẩn.

Nhưng trên dữ liệu rất nhỏ, insertion sort có thể nhanh hơn vì chi phí hằng thấp, truy cập bộ nhớ tuần tự và không cần cấp phát vùng phụ lớn.

### 10.1. Kết quả nhỏ không phủ định cận lý thuyết

Nếu insertion sort thắng trên n từ 10 đến 100, điều đó không chứng minh nó có tăng trưởng tốt hơn merge sort. Nó chỉ cho thấy trong miền đó, hằng số và overhead có ảnh hưởng lớn.

### 10.2. Giao điểm thực nghiệm

Có thể quan sát một kích thước \(n^*\) mà sau đó merge sort nhanh hơn trong môi trường đo. Giao điểm này phụ thuộc phần cứng, compiler, dữ liệu, cách cài đặt và cấu hình.

Không nên xem \(n^*\) là một hằng số toán học phổ quát.

### 10.3. Chứng minh vẫn đến từ thuật toán

Để chứng minh insertion sort có cận bậc hai ở trường hợp xấu nhất, đếm số lần dịch chuyển hoặc so sánh trên đầu vào đảo ngược. Để chứng minh merge sort có cận \(O(n\log n)\), thiết lập hệ thức truy hồi:

\[
T(n)=2T(n/2)+\Theta(n)
\]

và giải nó.

Benchmark sau đó trả lời câu hỏi thực tế: ở kích thước nào và trên dữ liệu nào phiên bản cụ thể có lợi thế?

## 11. Cách dùng đồ thị log-log mà không kết luận quá mức

Đồ thị log-log hữu ích để quan sát bậc tăng trưởng gần đúng. Trục hoành là \(\log n\), trục tung là \(\log T(n)\).

### 11.1. Độ dốc của mô hình lũy thừa

Nếu:

\[
T(n)=a n^b
\]

thì:

\[
\log T(n)=\log a+b\log n
\]

Độ dốc b có thể ước lượng bằng hồi quy tuyến tính trên tọa độ log-log.

### 11.2. Độ dốc cục bộ

Có thể tính một ước lượng giữa hai điểm:

\[
b_{\mathrm{local}}=
\frac{\log T(n_2)-\log T(n_1)}
{\log n_2-\log n_1}
\]

Giá trị này cho biết độ dốc quan sát trong khoảng \([n_1,n_2]\). Nó có thể thay đổi theo khoảng và chịu nhiễu đo.

### 11.3. Không suy ra bậc chính xác từ một độ dốc ngắn

Nếu \(b_{\mathrm{local}}\) gần 2 trong một vài khoảng, đó là dấu hiệu phù hợp với mô hình bậc hai trong miền quan sát. Nó không chứng minh \(T(n)\in\Theta(n^2)\).

### 11.4. Mô hình có logarit không phải đường thẳng hoàn hảo

Với \(T(n)=n\log n\), đồ thị log-log không phải đường thẳng có độ dốc cố định trên mọi n. Trên miền hẹp, độ dốc cục bộ có thể gần một số giá trị nào đó.

Do đó, việc nhìn độ dốc rồi gán ngay lớp phức tạp là không đủ.

## 12. Kiểm tra giả thuyết bằng dữ liệu

Thực nghiệm có thể kiểm tra một giả thuyết trong phạm vi đo và giúp phát hiện mâu thuẫn thực tế. Cần diễn đạt đúng sức mạnh của phép kiểm tra.

### 12.1. Giả thuyết mô hình

Ví dụ:

> Trong miền \(10^3\le n\le10^6\), thời gian trung vị của phiên bản A phù hợp với mô hình \(an\log n+bn+c\).

Đây là giả thuyết có phạm vi hữu hạn. Ta có thể đánh giá bằng dữ liệu độc lập, phần dư và độ bất định.

### 12.2. Giả thuyết lý thuyết

Ví dụ:

> Số phép so sánh của thuật toán A luôn không vượt quá \(cn\log n\) với mọi \(n\ge n_0\).

Đây là phát biểu toán học. Muốn chứng minh, cần lập luận về mọi đầu vào trong phạm vi đã nêu.

### 12.3. Thực nghiệm có thể bác bỏ mô hình cụ thể trong miền đo

Nếu mô hình dự đoán 10 ms nhưng quan sát ổn định ở 200 ms trong cùng điều kiện, mô hình hoặc giả định triển khai cần được xem xét lại. Tuy nhiên, sai lệch có thể do mô hình, môi trường, cách đo hoặc workload.

### 12.4. Không tìm thấy phản ví dụ không phải chứng minh

Nếu tất cả đầu vào đã thử đều thỏa một bất đẳng thức, ta chỉ biết bất đẳng thức đúng trên các đầu vào đó. Muốn chứng minh đúng với mọi đầu vào, cần một lập luận bao quát miền.

### 12.5. Phân biệt kiểm tra chương trình và chứng minh thuật toán

Kiểm thử một chương trình cụ thể kiểm tra một số lần chạy của một hiện thực. Chứng minh độ phức tạp của thuật toán thường cần mô tả lớp đầu vào, mô hình chi phí và hành vi của thuật toán trên toàn lớp đó.

Một cài đặt có thể có tối ưu, cache, nhánh đặc biệt hoặc đường xử lý khác với giả mã lý thuyết. Vì vậy nên ghi rõ đối tượng của kết luận là thuật toán trừu tượng hay chương trình cụ thể.

## 13. Thiết kế benchmark để so sánh mô hình

Một benchmark tốt không thể chứng minh cận tiệm cận tổng quát, nhưng có thể giúp đánh giá mô hình và hiệu năng trong miền quan tâm.

### 13.1. Xác định câu hỏi và miền kích thước

Ghi trước:

- Mục tiêu đo.
- Kích thước nhỏ nhất và lớn nhất.
- Bước tăng kích thước.
- Dạng đầu vào.
- Trường hợp trung bình hay trường hợp xấu.
- Đại lượng đo: thời gian, số phép toán, bộ nhớ hay I/O.

### 13.2. Chọn nhiều kích thước theo thang phù hợp

Nếu chỉ dùng các giá trị n rất gần nhau, khó nhận diện xu hướng tăng trưởng. Có thể chọn kích thước tăng theo cấp số nhân để quan sát qua nhiều bậc, đồng thời bảo đảm vẫn nằm trong giới hạn tài nguyên.

Việc tăng kích thước theo cấp số nhân không loại bỏ giới hạn hữu hạn của dữ liệu; nó chỉ giúp khảo sát miền rộng hơn.

### 13.3. Dùng nhiều loại đầu vào

Với thuật toán nhạy với cấu trúc dữ liệu, nên thử:

- Đầu vào ngẫu nhiên.
- Đầu vào đã sắp xếp.
- Đầu vào đảo ngược.
- Đầu vào có nhiều phần tử trùng.
- Đầu vào có cấu trúc xấu cho heuristic.
- Đầu vào đại diện dữ liệu sản xuất.

Phải ghi cách sinh dữ liệu và seed nếu có.

### 13.4. Lặp lại và kiểm soát trạng thái

Dùng nhiều lần chạy, kiểm soát warm-up, cache, GC và tải nền. Nếu so sánh nhiều phiên bản, luân phiên hoặc ngẫu nhiên hóa thứ tự để giảm ảnh hưởng theo thời gian.

### 13.5. Báo cáo phân phối

Báo cáo median, quantile, độ phân tán và số mẫu. Với dữ liệu có cấu trúc theo tiến trình hoặc theo phiên, cần phân biệt mẫu trong cùng tiến trình với mẫu độc lập.

### 13.6. Đánh giá ngoài mẫu

Có thể giữ lại một số kích thước không dùng khi khớp mô hình. Sau đó so sánh dự đoán với các điểm này.

Đánh giá ngoài mẫu giúp phát hiện overfitting trong miền khảo sát. Nó vẫn không chứng minh mô hình đúng với mọi n lớn hơn.

## 14. Kết hợp thực nghiệm với chứng minh

Cách làm vững chắc là dùng hai loại bằng chứng cho hai mục tiêu khác nhau.

### 14.1. Phân tích lý thuyết

Dùng cấu trúc thuật toán để chứng minh:

- Số lần lặp.
- Số phép so sánh.
- Số lần truy cập dữ liệu.
- Hệ thức truy hồi.
- Cận trên và cận dưới.
- Bộ nhớ phụ.
- Chi phí theo mô hình bit hoặc I/O.

Phải ghi rõ trường hợp đang xét: tốt nhất, trung bình, kỳ vọng hay xấu nhất.

### 14.2. Đo thực nghiệm

Dùng benchmark để đánh giá:

- Hệ số hằng trên máy cụ thể.
- Overhead runtime.
- Tác động cache và locality.
- Hành vi JIT và GC.
- Điểm chuyển chế độ.
- Throughput và latency thực tế.
- Khả năng đáp ứng workload.

### 14.3. So sánh hai nguồn bằng chứng

| Câu hỏi | Phân tích lý thuyết | Thực nghiệm |
|---|---|---|
| Cận \(O(g(n))\) cho mọi n đủ lớn? | Có thể chứng minh | Không chứng minh được chỉ từ mẫu hữu hạn |
| Hệ số thời gian trên máy cụ thể? | Thường không dự đoán chính xác | Có thể ước lượng |
| Hành vi cache? | Có thể mô hình hóa | Có thể đo và quan sát |
| Trường hợp xấu nhất? | Có thể chứng minh bằng cấu trúc | Cần tìm đúng đầu vào; thử hữu hạn không đủ |
| Điểm giao giữa hai cài đặt? | Có thể ước lượng theo mô hình | Có thể đo trong miền cụ thể |
| Tác động của JIT và GC? | Mô hình hóa hạn chế | Có thể đo trực tiếp |

### 14.4. Khi hai nguồn bằng chứng không khớp

Nếu lý thuyết dự đoán bậc hai nhưng thời gian đo có vẻ tuyến tính, có thể:

- Miền n chưa đủ lớn.
- Số hạng bậc thấp hoặc hệ số hằng đang chi phối.
- Đầu vào không kích hoạt trường hợp xấu.
- Bộ đo hoặc dữ liệu chưa đúng.
- Cài đặt có tối ưu đặc biệt.
- Mô hình chi phí chưa tính I/O, cache hoặc phép toán lớn.

Nếu thời gian đo tăng nhanh hơn lý thuyết, có thể có cấp phát, paging, GC, contention hoặc một đường xử lý khác. Cần điều tra trước khi sửa kết luận toán học.

## 15. Quy trình viết kết luận thực nghiệm có trách nhiệm

Một kết luận nên tách điều đã quan sát, điều mô hình dự đoán và điều đã được chứng minh.

### 15.1. Mẫu phát biểu nên dùng

> Trong môi trường E, với workload W và kích thước đầu vào từ \(n_{\min}\) đến \(n_{\max}\), thời gian trung vị của phiên bản A phù hợp với mô hình \(an\log n+bn+c\) trong sai số đã báo cáo. Kết quả mô tả miền đo và chưa chứng minh cận tiệm cận cho mọi n.

Nếu có chứng minh độc lập, có thể viết riêng:

> Phân tích vòng lặp cho thấy số phép so sánh của thuật toán không vượt quá \(cn\log n\) với mọi đầu vào có kích thước đủ lớn; do đó số phép so sánh thuộc \(O(n\log n)\). Benchmark được dùng để đánh giá hệ số và hiệu năng của cài đặt trong môi trường E.

### 15.2. Tránh những phát biểu quá mạnh

Không nên viết:

- “Đường cong khớp \(n^2\), vì vậy thuật toán chắc chắn là \(O(n^2)\).”
- “\(R^2=0,999\), nên đã chứng minh độ phức tạp.”
- “Thử đến một triệu phần tử không thấy vấn đề, nên mọi đầu vào đều có cận đó.”
- “Độ dốc log-log gần 1, do đó thuật toán là tuyến tính.”
- “Mẫu xấu nhất đã chạy nhanh, nên trường hợp xấu nhất được giải quyết.”

Thay vào đó, hãy nêu miền đo, mô hình, sai số, workload và giới hạn kết luận.

### 15.3. Ghi rõ loại cận

Nếu đã có chứng minh, hãy nói đó là:

- Cận thời gian trường hợp xấu nhất.
- Thời gian kỳ vọng trên phân phối đầu vào xác định.
- Cận khấu hao trên một chuỗi thao tác.
- Cận số phép toán.
- Cận bộ nhớ.
- Cận I/O.

Không suy ra cận worst-case từ các lần chạy ngẫu nhiên hoặc từ thời gian trung bình của một bộ dữ liệu không được định nghĩa.

## 16. Ví dụ tổng hợp: một đường cong đẹp nhưng kết luận sai

Giả sử nhóm phát triển đo một thuật toán trên 8 kích thước đầu vào. Mô hình \(T(n)=an^2+bn+c\) cho \(R^2=0,998\). Nhóm kết luận thuật toán có độ phức tạp \(\Theta(n^2)\).

Kết luận này chưa được chứng minh vì:

1. \(R^2\) chỉ mô tả mức phù hợp trên tập dữ liệu.
2. Tập kích thước hữu hạn không kiểm tra mọi n đủ lớn.
3. Chưa có cận trên theo định nghĩa Big-O.
4. Chưa có cận dưới theo định nghĩa Big-Omega.
5. Thời gian wall-clock có thể bị ảnh hưởng bởi cache, JIT và I/O.
6. Chưa xác định dữ liệu có kích hoạt trường hợp xấu nhất hay không.

### 16.1. Cách viết lại

Một kết luận hợp lệ hơn:

> Trong 8 kích thước đã thử, mô hình bậc hai mô tả thời gian quan sát với \(R^2=0,998\). Điều này cho thấy mô hình phù hợp với miền benchmark hiện tại. Chưa có chứng minh rằng thời gian của thuật toán thuộc \(\Theta(n^2)\) cho mọi kích thước đủ lớn.

### 16.2. Bước tiếp theo để chứng minh

Đọc mã giả và xác định:

- Có vòng lặp lồng nhau nào chạy đủ n lần không?
- Có nhánh khiến vòng trong chạy ít hơn không?
- Đầu vào nào làm số thao tác lớn nhất?
- Có thể đếm số thao tác tối đa và tối thiểu không?
- Có phép toán nào có chi phí phụ thuộc độ dài bit không?
- Có đệ quy cần giải hệ thức không?

Nếu chứng minh được số thao tác nằm giữa hai hằng số nhân với \(n^2\) sau một ngưỡng, ta mới kết luận \(\Theta(n^2)\) cho mô hình chi phí đã chọn.

## 17. Bài tập tự kiểm tra

### Bài 1: Khớp hữu hạn

Một mô hình tuyến tính khớp hoàn hảo 10 điểm đo. Điều đó chứng minh thời gian chạy là \(O(n)\) không?

**Đáp án:**

Không. Mô hình chỉ khớp các điểm hữu hạn. Có thể tồn tại hàm trùng tại 10 điểm đó nhưng tăng nhanh hơn tuyến tính sau điểm đo cuối.

### Bài 2: Định nghĩa Big-O

Phát biểu nào là phần quan trọng của định nghĩa \(f(n)\in O(g(n))\)?

**Đáp án:**

Phải tồn tại \(c>0\) và \(n_0\) sao cho với mọi \(n\ge n_0\), \(f(n)\le cg(n)\).

### Bài 3: Big-Theta

Muốn chứng minh \(f(n)\in\Theta(n^2)\), cần những loại cận nào?

**Đáp án:**

Cần cả cận trên \(O(n^2)\) và cận dưới \(\Omega(n^2)\), áp dụng từ một ngưỡng trở đi.

### Bài 4: Hai hàm trùng nhau

Cho \(f(n)=n^2\) và \(g(n)=n^2\) khi \(n\le N\), còn \(g(n)=n^3\) khi \(n>N\). Hai hàm có thể được phân biệt bằng dữ liệu chỉ đo đến N không?

**Đáp án:**

Không. Chúng trùng nhau trên toàn bộ miền đã đo. Nhưng về sau f thuộc \(\Theta(n^2)\), còn g thuộc \(\Theta(n^3)\).

### Bài 5: Nhiều mẫu hơn

Tăng số điểm đo từ 100 lên 10.000 có biến kết luận thực nghiệm thành chứng minh tiệm cận không?

**Đáp án:**

Không. Nó có thể cải thiện ước lượng trong miền quan sát, nhưng số điểm vẫn hữu hạn.

### Bài 6: Hệ số xác định

\(R^2\) gần 1 nói lên điều gì?

**Đáp án:**

Mô hình giải thích tốt biến thiên của dữ liệu đã dùng theo tiêu chí hồi quy. Nó không chứng minh mô hình đúng ngoài miền đo hoặc chứng minh cận tiệm cận.

### Bài 7: Độ dốc log-log

Độ dốc log-log gần 2 trong miền đo có chứng minh \(T(n)\in\Theta(n^2)\) không?

**Đáp án:**

Không. Nó gợi ý hành vi gần bậc hai trong miền đó. Cần chứng minh cận trên và dưới cho mọi n đủ lớn.

### Bài 8: Ngoại suy

Một mô hình khớp tốt đến \(n=10^5\). Có thể dùng nó để khẳng định thời gian tại \(n=10^{12}\) không?

**Đáp án:**

Không thể khẳng định nếu chưa kiểm tra giả định. Miền dự đoán cách xa miền đo và có thể xuất hiện chuyển chế độ bộ nhớ, I/O hoặc thuật toán.

### Bài 9: Cận lý thuyết và thời gian thực

Một thuật toán có cận \(O(n^2)\) nhưng nhanh hơn thuật toán \(O(n\log n)\) ở n nhỏ. Có mâu thuẫn không?

**Đáp án:**

Không. Hệ số hằng, overhead và miền kích thước có thể khiến thuật toán bậc hai nhanh hơn ở n nhỏ. Cận tiệm cận mô tả hành vi đủ lớn.

### Bài 10: Trường hợp xấu nhất

Benchmark chỉ dùng đầu vào ngẫu nhiên và chạy nhanh. Có thể kết luận cận worst-case không?

**Đáp án:**

Không. Cần xác định và phân tích đầu vào xấu nhất hoặc chứng minh cận cho toàn bộ lớp đầu vào.

### Bài 11: Hồi quy lũy thừa

Với mô hình \(T(n)=an^b\), log-log giúp ước lượng đại lượng nào?

**Đáp án:**

Độ dốc của quan hệ \(\log T\) theo \(\log n\), tương ứng với số mũ b trong mô hình giả định.

### Bài 12: Phần dư

Phần dư có xu hướng tăng theo n. Điều đó gợi ý điều gì?

**Đáp án:**

Mô hình có thể bỏ sót một thành phần hoặc không phù hợp với dữ liệu ở miền lớn. Cần xem lại dạng hàm, môi trường đo và workload.

### Bài 13: Đếm thao tác

Một vòng lặp chạy n lần, bên trong gọi một thao tác có chi phí hằng số. Có thể suy ra cận nào cho số lần gọi?

**Đáp án:**

Số lần gọi là n, nên thuộc \(\Theta(n)\). Đây là kết luận từ cấu trúc vòng lặp và mô hình chi phí, không phải từ hồi quy.

### Bài 14: Hệ thức truy hồi

Vì sao giải hệ thức truy hồi có thể cung cấp bằng chứng mạnh hơn curve fitting?

**Đáp án:**

Nếu hệ thức mô tả đúng thuật toán và được giải với điều kiện hợp lệ, nó cho cận toán học áp dụng cho mọi kích thước trong miền định nghĩa, thay vì chỉ mô tả các điểm đã đo.

### Bài 15: JIT và cache

Thời gian đo giảm dần theo số lần chạy. Có thể kết luận thuật toán có độ phức tạp giảm theo số lần chạy không?

**Đáp án:**

Không. Có thể runtime đang JIT biên dịch, cache được làm ấm hoặc cấu trúc dữ liệu đã khởi tạo. Đây là thay đổi trạng thái thực thi.

### Bài 16: Viết kết luận

Hãy viết một câu kết luận phù hợp khi mô hình \(n\log n\) khớp tốt với benchmark trong miền đã đo nhưng chưa có chứng minh.

**Đáp án:**

“Trong miền kích thước và môi trường đã thử, dữ liệu phù hợp với mô hình \(an\log n+bn+c\); kết quả mô tả hành vi thực nghiệm và chưa chứng minh cận tiệm cận cho mọi đầu vào đủ lớn.”

## 18. Kết luận về giới hạn của curve fitting

Khớp một đường cong hữu hạn là công cụ mô tả và dự đoán có điều kiện. Nó giúp nhận diện xu hướng, ước lượng hệ số, so sánh cài đặt và phát hiện điểm chuyển chế độ trong miền đã đo. Nhưng định nghĩa \(O\), \(\Omega\) và \(\Theta\) yêu cầu bất đẳng thức đúng với mọi kích thước từ một ngưỡng trở đi. Một tập hữu hạn điểm không thể tự kiểm tra điều kiện vô hạn đó.

Có thể xây dựng vô hạn hàm trùng với dữ liệu quan sát nhưng khác hẳn về tăng trưởng sau điểm cuối. Vì vậy, \(R^2\) cao, sai số hồi quy nhỏ, độ dốc log-log ổn định hoặc số mẫu rất lớn đều không thay thế chứng minh. Ngoại suy càng xa miền đo càng phụ thuộc vào giả định về mô hình, workload, bộ nhớ, I/O và môi trường thực thi.

Hãy dùng thực nghiệm để trả lời câu hỏi về cài đặt cụ thể và miền sử dụng: thời gian, throughput, latency, hệ số hằng, tác động cache, JIT, GC và điểm giao giữa các phiên bản. Hãy dùng phân tích toán học để chứng minh cận: đếm vòng lặp, giải hệ thức truy hồi, lập luận về trường hợp xấu nhất, cận dưới và mô hình chi phí thích hợp.

Một báo cáo tốt tách rõ ba điều: dữ liệu đã quan sát, mô hình phù hợp với dữ liệu và kết luận đã được chứng minh. Khi chưa có chứng minh, hãy giới hạn phát biểu vào miền benchmark và nêu rõ giả định. Khi có chứng minh, hãy trình bày lập luận áp dụng cho mọi đầu vào đủ lớn, rồi dùng benchmark để giải thích hiệu năng thực tế của cài đặt.
