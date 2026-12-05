# Giá trị p, mức ý nghĩa và giới hạn kết luận

Khi một thử nghiệm cho thấy hai thuật toán có thời gian chạy khác nhau, hoặc một thay đổi phần mềm làm giảm tỷ lệ lỗi, ta cần đánh giá xem dữ liệu quan sát có đủ bằng chứng chống lại giả thuyết “không có khác biệt” hay không. **Giá trị p** (p-value) là một đại lượng dùng trong kiểm định giả thuyết để đo mức độ bất thường của dữ liệu nếu giả thuyết không và mô hình thống kê đang xét là đúng.

Giá trị p thường được so sánh với **mức ý nghĩa** `α` đã chọn trước. Nếu `p≤α`, kết quả được gọi là có ý nghĩa thống kê theo kiểm định và quy tắc quyết định đó. Tuy nhiên, p-value không phải xác suất giả thuyết không đúng, không đo độ lớn của tác động và không cho biết tác động có quan trọng trong thực tế hay không. Một kết luận đáng tin cậy còn phụ thuộc vào cách thiết kế nghiên cứu, giả định của mô hình, kích thước mẫu, việc thực hiện nhiều kiểm định và cách báo cáo kết quả.

Bài học thuộc chương **Thống kê và suy luận** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Việc đọc đúng giá trị p giúp đánh giá thử nghiệm thuật toán, so sánh hệ thống, phân tích lỗi và diễn giải dữ liệu trong khoa học máy tính. Trọng tâm là xác định p-value từ phân phối dưới giả thuyết không, hiểu vai trò của α và nêu giới hạn của kết luận.

Sau bài học, bạn có thể:

- Phát biểu chính xác ý nghĩa của p-value trong một kiểm định.
- Phân biệt giả thuyết không, giả thuyết đối, thống kê kiểm định và phân phối không.
- Giải thích mức ý nghĩa α và sai lầm loại I.
- Ra quyết định theo quy tắc so sánh p-value với α.
- Phân biệt ý nghĩa thống kê với độ lớn và ý nghĩa thực tiễn của tác động.
- Giải thích vì sao `p>α` không chứng minh giả thuyết không đúng.
- Nhận biết ảnh hưởng của nhiều kiểm định, dừng thử nghiệm tùy ý và lựa chọn kết quả.
- Báo cáo p-value cùng kích thước tác động, khoảng tin cậy và giả định nghiên cứu.

## 1. Kiểm định giả thuyết bắt đầu từ câu hỏi

Kiểm định giả thuyết là một quy trình dùng dữ liệu mẫu để đánh giá một tuyên bố về tổng thể hoặc cơ chế sinh dữ liệu. Một kiểm định thường xác định:

- **Giả thuyết không** `H₀`: mô tả trạng thái chuẩn, chẳng hạn không có khác biệt hoặc không có tác động theo tham số đang xét.
- **Giả thuyết đối** `H₁` hoặc `Hₐ`: mô tả loại khác biệt mà nghiên cứu muốn phát hiện.
- **Thống kê kiểm định** `T`: một đại lượng tính từ dữ liệu mẫu, được chọn sao cho phản ánh mức độ không phù hợp với H₀.
- **Phân phối không**: phân phối của T khi H₀ đúng và các giả định của kiểm định được thỏa mãn.
- **Mức ý nghĩa** `α`: ngưỡng rủi ro sai lầm loại I được quy định trước khi xem kết quả, trong quy trình kiểm định đã chọn.

Ví dụ, nhóm phát triển muốn kiểm tra liệu phiên bản B có thời gian xử lý trung bình khác phiên bản A hay không. Có thể đặt:

\[
H_0:\mu_B-\mu_A=0,
\]

\[
H_1:\mu_B-\mu_A\ne0.
\]

Giá trị p được tính từ thống kê kiểm định và phân phối của thống kê đó dưới H₀. Vì thế, p-value phụ thuộc vào câu hỏi, cách chọn thống kê, hướng kiểm định và các giả định của mô hình.

## 2. Định nghĩa giá trị p

Giá trị p là xác suất, **giả sử H₀ đúng và mô hình kiểm định được áp dụng**, để quan sát được thống kê kiểm định có mức độ cực đoan ít nhất bằng kết quả thực tế theo hướng mà kiểm định đã xác định.

Với kiểm định một phía phải, nếu giá trị quan sát là `t_obs` và giá trị lớn biểu thị bằng chứng chống H₀, ta có:

\[
\boxed{p=P_{H_0}(T\ge t_{obs}).}
\]

Với kiểm định một phía trái:

\[
\boxed{p=P_{H_0}(T\le t_{obs}).}
\]

Với kiểm định hai phía, ta cộng xác suất của các kết quả ít nhất cũng cực đoan như kết quả quan sát ở cả hai phía, theo định nghĩa độ cực đoan của kiểm định. Trong trường hợp phân phối đối xứng và thống kê được chuẩn hóa theo khoảng cách đến giá trị không, công thức thường có dạng:

\[
\boxed{p=2P_{H_0}(T\ge |t_{obs}|).}
\]

Không phải mọi kiểm định hai phía đều dùng đúng công thức nhân đôi này; với phân phối rời rạc hoặc không đối xứng, cách xác định hai đuôi cần theo phương pháp của kiểm định.

### Điều p-value nói và không nói

Nếu `p=0,03`, cách diễn giải đúng là: nếu H₀ và các giả định của kiểm định đúng, xác suất thu được thống kê kiểm định cực đoan ít nhất như đã quan sát theo quy tắc kiểm định là 3%.

P-value **không** có nghĩa:

- H₀ có xác suất 3% là đúng.
- Có 97% khả năng H₁ đúng.
- Kết quả có 3% khả năng chỉ do ngẫu nhiên.
- Tác động có độ lớn 3%.
- Nghiên cứu có 97% khả năng được lặp lại thành công.

Muốn tính xác suất giả thuyết đúng sau khi quan sát dữ liệu, ta cần một mô hình suy luận khác, chẳng hạn phân tích Bayes với xác suất tiên nghiệm và mô hình xác suất của dữ liệu dưới từng giả thuyết.

## 3. Ví dụ: tung đồng xu mười lần

Giả sử tung một đồng xu 10 lần và quan sát được 7 lần ngửa. Ta muốn kiểm tra đồng xu có thiên lệch khỏi xác suất ngửa `1/2` hay không.

Đặt X là số lần ngửa. Dưới giả thuyết đồng xu công bằng và các lần tung độc lập:

\[
H_0:p=0,5,\qquad X\sim Binomial(10,0,5).
\]

Xác suất quan sát đúng k lần ngửa dưới H₀ là:

\[
P(X=k)=\binom{10}{k}(0,5)^{10}.
\]

### Kiểm định một phía

Nếu câu hỏi được xác định trước là “đồng xu có xu hướng ngửa nhiều hơn 1/2 không?”, ta dùng kiểm định phía phải. Với kết quả quan sát 7 lần ngửa:

\[
\begin{aligned}
p&=P(X\ge7\mid H_0)\\
&=\sum_{k=7}^{10}\binom{10}{k}(0,5)^{10}\\
&=\frac{120+45+10+1}{1024}\\
&=\frac{176}{1024}\\
&=0,171875.
\end{aligned}
\]

### Kiểm định hai phía

Nếu câu hỏi là “đồng xu có khác công bằng theo bất kỳ hướng nào không?”, kết quả ít nhất cực đoan như 7 lần ngửa bao gồm 7, 8, 9, 10 lần ngửa và các kết quả đối xứng 3, 2, 1, 0 lần ngửa. Vì phân phối nhị thức dưới H₀ đối xứng quanh 5:

\[
\begin{aligned}
p&=P(X\le3\text{ hoặc }X\ge7\mid H_0)\\
&=2\cdot\frac{176}{1024}\\
&=0,34375.
\end{aligned}
\]

Hai giá trị p khác nhau vì hai kiểm định trả lời hai câu hỏi khác nhau. Hướng kiểm định cần được chọn theo câu hỏi nghiên cứu trước khi xem dữ liệu, không nên chọn phía cho p-value nhỏ hơn sau khi đã thấy kết quả.

Nếu đặt `α=0,05`, cả hai p-value đều lớn hơn α. Ta không bác bỏ H₀. Điều này chỉ nói dữ liệu chưa cung cấp bằng chứng đủ mạnh theo kiểm định đã chọn; nó không chứng minh đồng xu chắc chắn công bằng.

## 4. Mức ý nghĩa α và sai lầm loại I

Mức ý nghĩa `α` là ngưỡng được chọn trước để kiểm soát xác suất bác bỏ H₀ khi H₀ thực sự đúng, dưới các giả định của kiểm định.

Các giá trị thường dùng là:

\[
\alpha=0,10,\quad0,05,\quad0,01.
\]

Nếu quy tắc kiểm định bác bỏ H₀ khi `p≤α`, thì với một kiểm định có mức α, xác suất sai lầm loại I được kiểm soát ở mức không vượt quá α khi H₀ đúng. Với kiểm định liên tục được hiệu chỉnh chính xác, xác suất này thường bằng α; với kiểm định rời rạc, nó có thể nhỏ hơn α.

### Hai loại sai lầm

| Quyết định | H₀ đúng | H₀ sai |
|---|---|---|
| Bác bỏ H₀ | Sai lầm loại I (false positive) | Quyết định đúng |
| Không bác bỏ H₀ | Quyết định đúng | Sai lầm loại II (false negative) |

- **Sai lầm loại I:** kết luận có bằng chứng chống H₀ trong khi H₀ đúng.
- **Sai lầm loại II:** không bác bỏ H₀ trong khi H₀ sai.
- **Công suất kiểm định** (power) là xác suất bác bỏ H₀ khi một giả thuyết đối cụ thể đúng; nó bằng `1−β` với β là xác suất sai lầm loại II tại giả thuyết đối đó.

### Diễn giải α qua lặp lại

Giả sử một nhóm thực hiện rất nhiều nghiên cứu độc lập, mỗi nghiên cứu dùng cùng một kiểm định có mức ý nghĩa 0,05 và mọi H₀ đều đúng. Trong dài hạn, tỷ lệ bác bỏ nhầm được kiểm soát ở mức không vượt quá khoảng 5% theo các điều kiện của thiết kế. Điều này không có nghĩa một kết quả cụ thể có 5% xác suất là dương tính giả.

α là đặc tính của quy tắc kiểm định trước khi biết dữ liệu. Nó không phải xác suất hậu nghiệm rằng kết luận hiện tại sai.

## 5. Quy tắc quyết định bằng p-value

Sau khi tính p-value và đã xác định α, quy tắc thường dùng là:

\[
\boxed{\begin{cases}
p\le\alpha &: \text{bác bỏ }H_0,\\
p>\alpha &: \text{không bác bỏ }H_0.
\end{cases}}
\]

“Không bác bỏ” là cách diễn đạt chính xác. Không nên viết “chấp nhận H₀” nếu kiểm định chỉ cho thấy bằng chứng chưa đủ để bác bỏ; có thể nghiên cứu thiếu công suất hoặc dữ liệu chưa đủ chính xác.

### Ví dụ so sánh với α

Giả sử `α=0,05`:

| Giá trị p | Quyết định theo quy tắc | Diễn giải |
|---:|---|---|
| 0,001 | Bác bỏ H₀ | Bằng chứng chống H₀ mạnh theo mô hình kiểm định |
| 0,03 | Bác bỏ H₀ | p nhỏ hơn ngưỡng 0,05 |
| 0,049 | Bác bỏ H₀ | Vẫn nằm dưới ngưỡng đã chọn |
| 0,051 | Không bác bỏ H₀ | Chưa đạt ngưỡng đã chọn |
| 0,40 | Không bác bỏ H₀ | Dữ liệu không đủ bất thường dưới H₀ theo kiểm định |

Không có sự thay đổi đột ngột về bản chất khoa học giữa `p=0,049` và `p=0,051`. Chúng chỉ nằm ở hai phía của một ranh giới quyết định được quy ước trước. Nên báo cáo giá trị p và độ lớn tác động thay vì chỉ gắn nhãn “có ý nghĩa/không có ý nghĩa”.

## 6. P-value không đo độ lớn tác động

Giá trị p phụ thuộc vào ít nhất ba yếu tố:

- Mức độ khác biệt trong dữ liệu so với H₀.
- Độ biến thiên của dữ liệu.
- Kích thước mẫu và thiết kế nghiên cứu.

Vì vậy, một khác biệt rất nhỏ có thể tạo p-value nhỏ khi kích thước mẫu lớn; ngược lại, một khác biệt đáng kể có thể chưa đạt ý nghĩa thống kê nếu mẫu nhỏ hoặc dữ liệu biến thiên mạnh.

### Ví dụ: độ trễ của hệ thống

Giả sử một thử nghiệm lớn ước lượng phiên bản mới giảm độ trễ trung bình 0,2 mili giây so với phiên bản cũ, với p-value rất nhỏ. Nếu độ trễ ban đầu khoảng 200 mili giây và ngưỡng cải thiện có ý nghĩa vận hành là 5 mili giây, mức giảm 0,2 mili giây có thể không quan trọng trong thực tế dù khác biệt có ý nghĩa thống kê.

Ngược lại, một thử nghiệm nhỏ có thể ước lượng giảm 10 mili giây nhưng khoảng tin cậy rất rộng và p-value lớn. Ta chưa có đủ độ chính xác để kết luận, chứ không thể khẳng định tác động bằng 0.

### Cần báo cáo thêm gì?

Để đánh giá tác động, hãy báo cáo:

- **Ước lượng tác động:** chênh lệch trung bình, tỷ lệ, tỷ số rủi ro hoặc đại lượng phù hợp.
- **Đơn vị đo:** mili giây, phần trăm, số lỗi trên một triệu yêu cầu, v.v.
- **Khoảng tin cậy:** thể hiện độ bất định của ước lượng theo phương pháp đã chọn.
- **Ý nghĩa thực tiễn:** so sánh với ngưỡng cải thiện tối thiểu hoặc yêu cầu vận hành.
- **Cỡ mẫu và thiết kế:** cho biết dữ liệu được thu thập như thế nào.

P-value trả lời một câu hỏi về mức độ tương thích dữ liệu với H₀; các đại lượng trên trả lời câu hỏi tác động lớn đến đâu và ước lượng chính xác đến mức nào.

## 7. Mối liên hệ giữa kiểm định và khoảng tin cậy

Trong nhiều bài toán, kiểm định hai phía ở mức ý nghĩa α và khoảng tin cậy `100(1−α)%` được xây dựng từ cùng một mô hình và cùng một thống kê.

Ví dụ, với kiểm định:

\[
H_0:\theta=\theta_0
\quad\text{so với}\quad
H_1:\theta\ne\theta_0,
\]

nếu kiểm định được tạo từ khoảng tin cậy hai phía tương ứng, thì:

- Nếu `θ₀` nằm ngoài khoảng tin cậy 95%, kiểm định mức 0,05 bác bỏ H₀.
- Nếu `θ₀` nằm trong khoảng tin cậy 95%, kiểm định mức 0,05 không bác bỏ H₀.

Đây là mối liên hệ giữa một thủ tục kiểm định và một thủ tục ước lượng được xây dựng tương thích. Nó không có nghĩa khoảng tin cậy 95% là xác suất 95% tham số cố định nằm trong khoảng cụ thể đã tính. Trong cách diễn giải tần suất, 95% là tỷ lệ bao phủ dài hạn của quy trình tạo khoảng khi các giả định đúng.

Khoảng tin cậy còn cho biết chiều và phạm vi của các giá trị tác động phù hợp với dữ liệu; chỉ p-value thường không cung cấp thông tin đó.

## 8. P-value phụ thuộc vào giả định và thiết kế

P-value được tính dưới một mô hình. Nếu mô hình không phù hợp, giá trị p có thể không phản ánh đúng mức độ bằng chứng.

Những giả định thường gặp gồm:

- Mẫu được chọn hoặc phân bổ theo thiết kế đã mô tả.
- Các quan sát độc lập, hoặc cấu trúc phụ thuộc đã được mô hình hóa.
- Phân phối của thống kê kiểm định dưới H₀ được tính đúng.
- Cách xử lý dữ liệu thiếu, ngoại lệ và phép đo được xác định rõ.
- Hướng kiểm định và thống kê chính được chọn theo câu hỏi nghiên cứu.

### Ví dụ: dữ liệu phụ thuộc

Nếu đo độ trễ của 100 yêu cầu gửi qua cùng một máy chủ trong một khoảng thời gian, các phép đo có thể cùng chịu ảnh hưởng của tải máy chủ. Coi 100 quan sát là độc lập có thể làm sai ước lượng sai số chuẩn và p-value. Có thể cần lấy mẫu theo phiên, dùng mô hình có cấu trúc nhóm hoặc phương pháp xử lý phụ thuộc phù hợp.

### Ví dụ: chọn kiểm định sau khi xem dữ liệu

Nếu nhà phân tích thử nhiều cách loại ngoại lệ, nhiều biến đổi dữ liệu và nhiều thống kê rồi chỉ báo cáo phương pháp cho p nhỏ nhất, p-value cuối cùng không còn có ý nghĩa như p-value của một kiểm định được chọn trước. Quá trình lựa chọn đã khai thác dữ liệu và làm tăng cơ hội có kết quả nhỏ do thử nhiều cách.

Vì vậy, cần mô tả quy trình phân tích, công bố các quyết định quan trọng và phân biệt phân tích xác nhận với phân tích khám phá.

## 9. Vấn đề nhiều kiểm định

Nếu thực hiện nhiều kiểm định, xác suất có ít nhất một kết quả dương tính giả có thể tăng đáng kể.

Giả sử thực hiện m kiểm định độc lập, tất cả H₀ đều đúng và mỗi kiểm định dùng mức `α`. Xác suất không mắc sai lầm loại I trong một kiểm định là `1−α`. Xác suất không có dương tính giả trong cả m kiểm định là:

\[
(1-\alpha)^m.
\]

Do đó xác suất có ít nhất một dương tính giả là:

\[
\boxed{1-(1-\alpha)^m.}
\]

Với `α=0,05` và `m=20`:

\[
1-(0,95)^{20}\approx0,642.
\]

Tức khoảng 64,2% trong mô hình các kiểm định độc lập này. Nếu các kiểm định phụ thuộc, công thức chính xác có thể khác; tuy nhiên, việc thực hiện nhiều kiểm định vẫn cần được xem xét.

### Hiệu chỉnh Bonferroni

Một cách kiểm soát xác suất có ít nhất một sai lầm loại I trong cả họ kiểm định (family-wise error rate) là dùng ngưỡng:

\[
\boxed{\alpha_{\text{mỗi kiểm định}}=\frac{\alpha_{\text{family}}}{m}.}
\]

Ví dụ, muốn kiểm soát mức sai lầm toàn họ ở 0,05 cho 20 kiểm định, Bonferroni dùng:

\[
\alpha_{\text{mỗi kiểm định}}=\frac{0,05}{20}=0,0025.
\]

Phương pháp này đơn giản và không yêu cầu các kiểm định độc lập, nhưng có thể bảo thủ, làm giảm công suất.

### Một số phương pháp khác

- **Holm:** sắp xếp p-value từ nhỏ đến lớn và áp dụng các ngưỡng tăng dần; thường mạnh hơn Bonferroni trong khi vẫn kiểm soát sai lầm toàn họ.
- **Benjamini–Hochberg:** kiểm soát tỷ lệ phát hiện sai (false discovery rate, FDR) trong những điều kiện thích hợp; thường dùng khi có nhiều giả thuyết khám phá.
- **Phân tích có kế hoạch:** xác định trước số lượng và thứ tự kiểm định chính để hạn chế việc tìm kiếm kết quả sau khi xem dữ liệu.

Không có một phương pháp hiệu chỉnh phù hợp cho mọi tình huống. Cần xác định mục tiêu là kiểm soát xác suất có ít nhất một dương tính giả hay kiểm soát tỷ lệ phát hiện sai trong các kết quả được tuyên bố.

## 10. Dừng thử nghiệm và kiểm tra dữ liệu liên tục

Giả sử một nhóm chạy thử nghiệm A/B, kiểm tra p-value mỗi giờ và dừng ngay khi `p<0,05`. Nếu dùng một kiểm định cố định nhưng lặp đi lặp lại việc nhìn kết quả rồi quyết định dừng, xác suất sai lầm loại I có thể cao hơn mức đã công bố.

Đây là vấn đề **optional stopping**. Quy tắc kiểm định thông thường thường giả định kích thước mẫu hoặc kế hoạch dừng được xác định trước. Nếu muốn theo dõi dữ liệu liên tục, cần dùng thiết kế tuần tự (sequential design), alpha-spending hoặc phương pháp kiểm định thích hợp cho việc nhìn dữ liệu nhiều lần.

Một quy trình thực hành tốt:

1. Xác định chỉ số chính, giả thuyết và hướng kiểm định.
2. Chọn mức α và phương pháp kiểm định trước khi xem kết quả cuối.
3. Xác định kích thước mẫu hoặc quy tắc dừng.
4. Nếu cần xem dữ liệu giữa chừng, dùng phương pháp tuần tự đã thiết kế.
5. Báo cáo số lần kiểm tra, thời điểm dừng và mọi thay đổi trong kế hoạch.

## 11. Ngưỡng 0,05 không phải ranh giới của chân lý

Mức `0,05` là quy ước phổ biến, không phải định luật tự nhiên. Trong một số ứng dụng, hậu quả của dương tính giả rất lớn nên có thể chọn α nhỏ hơn. Trong các nghiên cứu khám phá, có thể dùng ngưỡng khác nhưng cần nói rõ mục đích và cách diễn giải.

P-value cũng không nên được xem như thước đo tuyến tính của bằng chứng. Chẳng hạn, `p=0,04` không nhất thiết là bằng chứng mạnh gấp đôi `p=0,08`. Hai giá trị cần được hiểu trong toàn bộ thiết kế, mô hình, cỡ mẫu và các lựa chọn phân tích.

Thay vì chia kết quả thành hai nhóm tuyệt đối “có ý nghĩa” và “không có ý nghĩa”, nên trình bày p-value như một đại lượng liên tục cùng với ước lượng tác động và khoảng tin cậy.

## 12. Báo cáo kết quả kiểm định

Một báo cáo có thể kiểm tra được nên nêu:

- Câu hỏi nghiên cứu và H₀/H₁.
- Kiểm định một phía hay hai phía, cùng lý do chọn hướng.
- Thống kê kiểm định, bậc tự do nếu có và p-value.
- Mức ý nghĩa α đã chọn trước.
- Ước lượng tác động và khoảng tin cậy.
- Kích thước mẫu, cách lấy mẫu hoặc phân bổ nhóm.
- Các giả định quan trọng và cách kiểm tra.
- Số lượng kiểm định đã thực hiện và phương pháp hiệu chỉnh nếu có.
- Quy tắc dừng và các phân tích được chọn trước hay khám phá sau.

Ví dụ báo cáo:

> Trong thử nghiệm ngẫu nhiên gồm 240 phiên, phiên bản B giảm thời gian xử lý trung bình 4,2 ms so với A (chênh lệch ước lượng B−A = −4,2 ms; khoảng tin cậy 95% từ −6,8 đến −1,6 ms; kiểm định hai phía, p=0,002). Phân tích dùng kiểm định đã xác định trước; các giả định về đơn vị lấy mẫu và độc lập giữa phiên được xem xét. Kết quả có ý nghĩa thống kê ở mức 0,05. Mức cải thiện có đáp ứng yêu cầu vận hành hay không cần được đánh giá thêm theo ngưỡng thực tiễn của hệ thống.

Không nên báo cáo `p=0,000` vì xác suất tính được không được chứng minh là bằng 0; hãy báo cáo độ chính xác phù hợp, chẳng hạn `p<0,001` khi phần mềm làm tròn rất nhỏ.

## 13. Quy trình đọc một p-value

Khi nhận một kết quả kiểm định, hãy lần lượt hỏi:

1. **H₀ là gì?** Xác định chính xác giả thuyết không và tham số đang kiểm tra.
2. **Kiểm định nào được dùng?** Kiểm tra thống kê, phân phối không và giả định.
3. **Một phía hay hai phía?** Xác định hướng đã được chọn trước và cách định nghĩa “cực đoan”.
4. **P-value nói gì?** Diễn giải xác suất dữ liệu cực đoan như quan sát dưới H₀ và mô hình.
5. **α là bao nhiêu?** Kiểm tra ngưỡng có được chọn trước hay không.
6. **Quyết định là gì?** Bác bỏ hoặc không bác bỏ H₀ theo quy tắc.
7. **Tác động lớn đến đâu?** Xem ước lượng, đơn vị và khoảng tin cậy.
8. **Có nhiều kiểm định hoặc nhìn dữ liệu nhiều lần không?** Xem xét hiệu chỉnh và quy tắc dừng.
9. **Kết luận có giới hạn gì?** Phân biệt ý nghĩa thống kê, ý nghĩa thực tiễn và khả năng khái quát.

| Đại lượng | Câu hỏi nó trả lời |
|---|---|
| P-value | Dữ liệu cực đoan như vậy hiếm đến đâu nếu H₀ và mô hình đúng? |
| Mức ý nghĩa α | Quy tắc kiểm định cho phép mức sai lầm loại I dài hạn nào? |
| Ước lượng tác động | Khác biệt hoặc tác động được ước lượng lớn bao nhiêu? |
| Khoảng tin cậy | Những giá trị tham số nào còn tương thích với dữ liệu theo thủ tục đã chọn? |
| Công suất | Nếu một tác động cụ thể tồn tại, kiểm định có xác suất phát hiện nó bao nhiêu? |

## 14. Những lỗi thường gặp

- **Nói p-value là xác suất H₀ đúng:** p-value được tính với điều kiện H₀ đúng, không phải xác suất của H₀.
- **Nói p=0,03 nghĩa là có 3% khả năng kết quả do ngẫu nhiên:** đây không phải định nghĩa của p-value.
- **Nói `p>α` chứng minh không có tác động:** kết quả chỉ cho biết chưa đủ bằng chứng để bác bỏ H₀ theo kiểm định.
- **Nói `p≤α` chứng minh tác động quan trọng:** ý nghĩa thống kê không đo ý nghĩa thực tiễn.
- **Chọn kiểm định một phía sau khi xem dữ liệu:** lựa chọn hướng dựa trên kết quả làm thay đổi tính hợp lệ của p-value.
- **Coi α là xác suất kết luận hiện tại sai:** α kiểm soát sai lầm loại I trong quy trình lặp lại dưới H₀ và các giả định.
- **Bỏ qua nhiều kiểm định:** thử nhiều giả thuyết làm tăng nguy cơ dương tính giả nếu không có chiến lược kiểm soát.
- **Nhìn p-value liên tục rồi dừng khi nhỏ:** có thể làm sai mức lỗi của kiểm định cố định.
- **Chỉ báo cáo p-value:** thiếu ước lượng tác động, khoảng tin cậy và thông tin thiết kế.
- **Báo cáo p=0,000:** đây thường là kết quả làm tròn, không phải xác suất bằng 0.
- **Đồng nhất không bác bỏ với chấp nhận H₀:** hai cách diễn đạt không tương đương về mặt suy luận.
- **Bỏ qua giả định độc lập hoặc phân phối:** p-value có thể sai nếu mô hình không phản ánh cách dữ liệu được tạo ra.

## 15. Bài tập tự kiểm tra

**Bài 1 – Diễn giải.** Một kiểm định cho `p=0,03`. Viết một câu diễn giải chính xác, nêu điều kiện được giả định và liệt kê hai điều p-value không cho biết.

**Bài 2 – Mức ý nghĩa.** Với `α=0,05`, hãy đưa ra quyết định khi p lần lượt bằng 0,01; 0,05; 0,051 và 0,4. Vì sao không nên nói “chấp nhận H₀” trong các trường hợp p lớn hơn α?

**Bài 3 – Kiểm định đồng xu.** Tung đồng xu 10 lần được 7 lần ngửa. Dưới H₀: p=0,5, hãy tính p-value một phía phải và hai phía theo quy tắc đối xứng trong bài. Giải thích vì sao hai kết quả khác nhau.

**Bài 4 – Sai lầm loại I.** Một kiểm định có mức α=0,01. Diễn giải ý nghĩa của α qua một quy trình lặp lại khi H₀ đúng. Vì sao không thể kết luận kết quả hiện tại có 1% khả năng là dương tính giả?

**Bài 5 – Ý nghĩa thực tiễn.** Một thử nghiệm rất lớn cho p nhỏ nhưng ước lượng cải thiện chỉ 0,1 ms. Nêu các thông tin cần thêm trước khi quyết định triển khai thay đổi.

**Bài 6 – Nhiều kiểm định.** Thực hiện 10 kiểm định độc lập, mỗi kiểm định có mức α=0,05 và tất cả H₀ đều đúng. Tính xác suất có ít nhất một dương tính giả. Nêu một cách hiệu chỉnh để kiểm soát sai lầm toàn họ ở 0,05.

**Bài 7 – Dừng thử nghiệm.** Một nhóm kiểm tra p-value mỗi giờ và dừng ngay khi p nhỏ hơn 0,05. Giải thích vì sao quy trình này có thể làm tăng sai lầm loại I và đề xuất cách thiết kế phù hợp.

**Bài 8 – Khoảng tin cậy.** Với một kiểm định hai phía mức 0,05 được xây dựng tương thích với khoảng tin cậy 95%, mô tả mối liên hệ giữa việc giá trị giả thuyết nằm trong khoảng và quyết định kiểm định.

**Bài 9 – Báo cáo.** Hãy viết một mẫu báo cáo ngắn cho kết quả so sánh hai thuật toán, gồm chênh lệch thời gian chạy, khoảng tin cậy, p-value, α, kích thước mẫu và một giới hạn của kết luận.

**Bài tập tổng hợp:** Một thử nghiệm A/B so sánh tỷ lệ yêu cầu lỗi. Phiên bản A có 120 lỗi trong 10.000 yêu cầu, phiên bản B có 95 lỗi trong 10.000 yêu cầu. Một kiểm định đã xác định trước cho p=0,08 ở mức α=0,05. Hãy (a) tính tỷ lệ lỗi của từng phiên bản và chênh lệch tỷ lệ; (b) nêu quyết định kiểm định đúng cách; (c) giải thích vì sao không thể kết luận hai phiên bản tương đương; (d) liệt kê thông tin cần xem thêm như khoảng tin cậy, thiết kế lấy mẫu và mức cải thiện tối thiểu có ý nghĩa vận hành; (e) giải thích điều gì có thể thay đổi nếu nhóm đã chạy nhiều kiểm định hoặc theo dõi p-value liên tục trước khi chọn kết quả này.

Giá trị p đo mức độ cực đoan của dữ liệu so với phân phối được giả định dưới H₀; mức α xác định quy tắc kiểm định và kiểm soát sai lầm loại I trong dài hạn. Hai đại lượng này không thay thế cho ước lượng tác động, khoảng tin cậy hay đánh giá ý nghĩa thực tiễn. Hãy nêu rõ giả thuyết, hướng kiểm định, giả định, số lần thử nghiệm và giới hạn của kết luận khi báo cáo kết quả.
