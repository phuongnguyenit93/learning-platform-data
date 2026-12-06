# Thiên lệch chọn mẫu, kiểm định nhiều lần và khả năng tái lập

Một kết quả thống kê có thể được tính toán chính xác nhưng vẫn dẫn đến kết luận sai nếu dữ liệu được thu thập lệch, nếu ta thử quá nhiều giả thuyết mà không điều chỉnh, hoặc nếu người khác không thể tái tạo quy trình phân tích. Ba vấn đề này thường xuất hiện cùng nhau trong nghiên cứu thực nghiệm, phân tích sản phẩm và đánh giá thuật toán.

**Thiên lệch chọn mẫu** làm cho những quan sát được đưa vào phân tích không đại diện cho quần thể hoặc không còn so sánh công bằng. **Kiểm định nhiều lần** làm tăng khả năng phát hiện kết quả có vẻ có ý nghĩa chỉ do ngẫu nhiên. **Khả năng tái lập** đòi hỏi dữ liệu, phương pháp và quy trình được mô tả đủ rõ để người khác kiểm tra hoặc lặp lại kết quả. Hiểu và kiểm soát cả ba giúp suy luận thống kê đáng tin cậy hơn.

## 1. Quần thể, mẫu và cơ chế chọn mẫu

Trước khi phân tích, cần phân biệt:

- **Quần thể mục tiêu** (target population): toàn bộ đối tượng mà ta muốn đưa ra kết luận.
- **Khung chọn mẫu** (sampling frame): danh sách hoặc cơ chế thực tế dùng để tiếp cận các đối tượng trong quần thể.
- **Mẫu** (sample): những đối tượng thực sự được quan sát và đưa vào dữ liệu.
- **Cơ chế chọn mẫu** (sampling mechanism): quy tắc quyết định ai hoặc điều gì có cơ hội được chọn.

Ví dụ, nếu muốn ước lượng mức độ hài lòng của tất cả người dùng một dịch vụ, quần thể mục tiêu là toàn bộ người dùng trong khoảng thời gian xác định. Nếu khảo sát chỉ gửi đến người dùng còn hoạt động trong tuần cuối, khung chọn mẫu đã loại bỏ những người rời dịch vụ trước đó. Dù có hàng trăm nghìn câu trả lời, mẫu vẫn có thể không đại diện cho quần thể mục tiêu.

Với chọn mẫu ngẫu nhiên đơn giản, mỗi đơn vị trong quần thể có cùng xác suất được chọn. Các thiết kế xác suất khác có thể cho xác suất chọn khác nhau nhưng phải biết hoặc kiểm soát được xác suất đó để suy luận phù hợp. Một mẫu lớn không tự động là mẫu đại diện.

## 2. Thiên lệch chọn mẫu là gì?

**Thiên lệch chọn mẫu** (selection bias) xảy ra khi cơ chế đưa quan sát vào mẫu liên quan đến đặc điểm đang nghiên cứu, kết quả cần đo hoặc cả hai, làm cho phân phối trong mẫu khác có hệ thống so với quần thể mục tiêu.

Giả sử \(Y\) là kết quả cần nghiên cứu và \(S=1\) biểu thị một đơn vị được đưa vào mẫu. Ta thường quan sát:

\[
P(Y\mid S=1),
\]

trong khi câu hỏi khoa học có thể yêu cầu suy luận về:

\[
P(Y).
\]

Hai phân phối này chỉ giống nhau dưới những điều kiện chọn mẫu phù hợp. Nếu xác suất được chọn thay đổi theo \(Y\) hoặc các biến liên quan đến \(Y\), kết quả trong mẫu có thể bị lệch.

### Ví dụ: Khảo sát tự nguyện

Một trang web hiển thị câu hỏi “Bạn có hài lòng với dịch vụ không?” và chỉ ghi nhận người tự nguyện trả lời. Người có trải nghiệm rất tốt hoặc rất tệ có thể có động lực phản hồi cao hơn người có trải nghiệm bình thường. Tỷ lệ hài lòng trong nhóm phản hồi vì thế không nhất thiết phản ánh tỷ lệ hài lòng của toàn bộ người dùng.

Tăng số lượt phản hồi từ cùng cơ chế tự nguyện có thể làm ước lượng chính xác hơn về nhóm người sẵn sàng phản hồi, nhưng không loại bỏ thiên lệch khi suy luận về toàn bộ người dùng.

### Ví dụ: Thiên lệch sống sót

Nếu phân tích hiệu suất chỉ trên các dự án phần mềm vẫn còn được duy trì, ta bỏ qua những dự án đã bị hủy hoặc thất bại. Những dự án còn tồn tại có thể có nguồn lực, thiết kế hoặc điều kiện thuận lợi hơn. Kết luận rút ra từ chúng có thể đánh giá quá cao xác suất thành công của một dự án mới.

Đây là **thiên lệch sống sót** (survivorship bias), một dạng thiên lệch chọn mẫu trong đó việc được quan sát phụ thuộc vào việc đối tượng tồn tại hoặc vượt qua một điều kiện trước đó.

## 3. Các dạng thiên lệch chọn mẫu thường gặp

| Dạng thiên lệch | Cơ chế tạo lệch | Ví dụ |
|---|---|---|
| Chọn mẫu thuận tiện | Chọn đối tượng dễ tiếp cận | Khảo sát chỉ người đang có mặt tại văn phòng |
| Tự chọn tham gia | Người tham gia tự quyết định phản hồi | Khảo sát trực tuyến tự nguyện |
| Không phản hồi | Một số nhóm ít trả lời hơn nhóm khác | Người dùng gặp lỗi nghiêm trọng không hoàn tất khảo sát |
| Thiên lệch sống sót | Chỉ quan sát đối tượng còn tồn tại | Chỉ phân tích sản phẩm vẫn còn trên thị trường |
| Loại trừ sau khi xem kết quả | Bỏ quan sát vì kết quả không phù hợp kỳ vọng | Xóa các lần chạy thuật toán có độ trễ cao mà không có quy tắc định trước |
| Thiên lệch do mất theo dõi | Người rời nghiên cứu khác có hệ thống với người còn lại | Người dùng gặp khó khăn rời khỏi thử nghiệm dài hạn |

Không phải mọi mẫu không cân bằng đều là mẫu thiên lệch. Một mẫu có thể cố ý lấy nhiều quan sát từ nhóm nhỏ để phân tích nhóm đó, miễn là thiết kế và trọng số được xử lý đúng. Vấn đề là cơ chế chọn mẫu có được mô tả và phản ánh trong phương pháp suy luận hay không.

## 4. Vì sao thiên lệch chọn mẫu làm sai kết luận?

Mục tiêu của suy luận thống kê là dùng mẫu để hiểu một quần thể hoặc một cơ chế tạo dữ liệu. Nếu mẫu chỉ chứa một phần đối tượng có đặc điểm khác biệt, các đại lượng như trung bình, tỷ lệ, tương quan hoặc hiệu quả can thiệp có thể không còn đại diện.

### Thiên lệch trong ước lượng tỷ lệ

Giả sử quần thể có hai nhóm:

- Nhóm A chiếm 80%, tỷ lệ thành công là 60%.
- Nhóm B chiếm 20%, tỷ lệ thành công là 20%.

Tỷ lệ thành công của toàn quần thể là:

\[
P(Y=1)=0.8(0.6)+0.2(0.2)=0.52.
\]

Nếu mẫu thu thập được có 50% nhóm A và 50% nhóm B, tỷ lệ thành công trong mẫu là:

\[
0.5(0.6)+0.5(0.2)=0.40.
\]

Mẫu cho tỷ lệ 40%, thấp hơn tỷ lệ quần thể 52%. Nếu biết tỷ lệ nhóm trong quần thể và các tỷ lệ trong từng nhóm, có thể chuẩn hóa lại bằng trọng số thích hợp. Nhưng nếu không biết cơ chế chọn mẫu hoặc không quan sát các nhóm bị thiếu, việc sửa lệch có thể không khả thi.

### Thiên lệch và độ chính xác là hai vấn đề khác nhau

Sai số ngẫu nhiên thường giảm khi cỡ mẫu tăng. Thiên lệch có hệ thống không nhất thiết giảm theo cách đó. Một khảo sát tự nguyện với một triệu câu trả lời vẫn có thể lệch nếu nhóm phản hồi khác nhóm không phản hồi.

Do đó cần phân biệt:

- **Độ chính xác (precision):** mức độ biến động của ước lượng qua các mẫu lặp lại.
- **Thiên lệch (bias):** chênh lệch có hệ thống giữa kỳ vọng của ước lượng và đại lượng quần thể cần ước lượng.

Một ước lượng có thể rất ổn định nhưng vẫn sai lệch.

## 5. Thiên lệch chọn mẫu trong thử nghiệm và quan hệ nhân quả

Trong thử nghiệm, việc chọn người tham gia, phân nhóm, loại bỏ quan sát hoặc chỉ phân tích người hoàn tất có thể làm mất tính so sánh ban đầu.

Ví dụ, một thử nghiệm A/B ngẫu nhiên chia người dùng thành nhóm A và B. Sau khi chạy, nhóm B có nhiều người bỏ cuộc hơn. Nếu chỉ so sánh những người còn hoạt động đến cuối thử nghiệm, hai nhóm còn lại có thể không còn tương đương. Việc điều kiện hóa trên trạng thái “còn hoạt động” có thể tạo ra thiên lệch hậu phân nhóm.

Một sơ đồ khái niệm:

~~~text
Đặc điểm người dùng ───► Còn được quan sát
       │                       ▲
       ▼                       │
    Kết quả ◄──────────────────┘
~~~

Nếu cả đặc điểm người dùng và kết quả đều ảnh hưởng đến việc còn được quan sát, chỉ phân tích các quan sát được giữ lại có thể tạo ra mối liên hệ giả giữa đặc điểm và kết quả.

Trong thử nghiệm ngẫu nhiên, phân tích theo nhóm được phân ngẫu nhiên ban đầu (intention-to-treat) thường giữ được lợi ích của ngẫu nhiên hóa tốt hơn so với việc chỉ phân tích những người hoàn tất. Tuy nhiên, dữ liệu kết quả bị thiếu vẫn cần được mô tả và xử lý bằng giả thiết phù hợp; không có một cách bù dữ liệu nào luôn đúng trong mọi tình huống.

## 6. Giảm thiểu thiên lệch chọn mẫu

Các biện pháp nên được cân nhắc ngay khi thiết kế nghiên cứu:

1. **Xác định quần thể mục tiêu:** ghi rõ đối tượng, phạm vi thời gian và điều kiện áp dụng kết luận.
2. **Xây dựng khung chọn mẫu phù hợp:** kiểm tra nhóm nào bị thiếu hoặc khó tiếp cận.
3. **Dùng thiết kế chọn mẫu xác suất khi có thể:** chọn ngẫu nhiên đơn giản, phân tầng hoặc theo cụm tùy mục tiêu.
4. **Theo dõi tỷ lệ không phản hồi:** so sánh đặc điểm của người phản hồi và không phản hồi nếu có thông tin.
5. **Ghi lại quy tắc loại trừ:** đặt tiêu chí trước khi xem kết quả và báo cáo số quan sát bị loại cùng lý do.
6. **Dùng trọng số khi có cơ sở:** trọng số nghịch đảo xác suất chọn hoặc trọng số hậu phân tầng có thể điều chỉnh khác biệt đã đo được.
7. **Phân tích độ nhạy:** kiểm tra kết luận thay đổi thế nào dưới các giả thiết hợp lý về dữ liệu thiếu hoặc nhóm không quan sát.

### Trọng số nghịch đảo xác suất chọn

Giả sử mỗi đơn vị \(i\) có xác suất được chọn \(\pi_i>0\). Một cách hiệu chỉnh là gán trọng số:

\[
w_i=\frac{1}{\pi_i}.
\]

Đơn vị có xác suất chọn thấp nhận trọng số lớn hơn. Một ước lượng trung bình có trọng số dạng tỷ số là:

\[
\widehat{\mu}_{w}
=\frac{\sum_{i\in s}w_i y_i}{\sum_{i\in s}w_i}.
\]

Trọng số chỉ giúp điều chỉnh khi xác suất chọn được mô hình hóa đủ tốt và các biến cần thiết được quan sát. Nếu một nhóm có xác suất chọn bằng 0, không thể phục hồi thông tin của nhóm đó chỉ bằng cách tăng trọng số cho các nhóm còn lại.

## 7. Kiểm định giả thuyết và mức ý nghĩa

Kiểm định giả thuyết thống kê thường bắt đầu bằng:

- **Giả thuyết không** \(H_0\): mô hình hoặc không có hiệu ứng mà ta muốn kiểm tra.
- **Giả thuyết đối** \(H_1\): một hiệu ứng hoặc khác biệt được mô tả cụ thể.
- **Mức ý nghĩa** \(\alpha\): xác suất mắc sai lầm loại I tối đa theo thiết kế kiểm định, dưới giả thuyết không và các điều kiện của kiểm định.

Sai lầm loại I là bác bỏ \(H_0\) khi \(H_0\) đúng. Nếu dùng \(\alpha=0.05\), một kiểm định được thiết kế để có xác suất bác bỏ nhầm không vượt quá 5% trong điều kiện mô hình kiểm định đúng.

Giá trị \(p\) (p-value) là xác suất, giả sử \(H_0\) và các giả định của mô hình đúng, thu được thống kê kiểm định ít nhất cực đoan như quan sát được theo định nghĩa của kiểm định. Giá trị p không phải xác suất \(H_0\) đúng, cũng không đo trực tiếp độ lớn hoặc tầm quan trọng thực tiễn của hiệu ứng.

## 8. Vì sao kiểm định nhiều lần làm tăng dương tính giả?

Giả sử ta thực hiện \(m\) kiểm định độc lập, tất cả giả thuyết không đều đúng, và mỗi kiểm định dùng cùng mức ý nghĩa \(\alpha\). Xác suất một kiểm định không bác bỏ nhầm là \(1-\alpha\).

Xác suất không có bất kỳ dương tính giả nào trong cả \(m\) kiểm định là:

\[
(1-\alpha)^m.
\]

Vì vậy, xác suất có ít nhất một dương tính giả, gọi là **tỷ lệ sai lầm toàn cục** (family-wise error rate, FWER), là:

\[
\boxed{
\operatorname{FWER}=1-(1-\alpha)^m
}
\]

trong trường hợp các kiểm định độc lập và tất cả giả thuyết không đều đúng.

### Ví dụ: Thử 20 giả thuyết

Nếu thực hiện 20 kiểm định độc lập, mỗi kiểm định dùng \(\alpha=0.05\), thì:

\[
\begin{aligned}
\operatorname{FWER}
&=1-(1-0.05)^{20}\\
&=1-0.95^{20}\\
&\approx0.642.
\end{aligned}
\]

Tức xác suất có ít nhất một kết quả dương tính giả vào khoảng 64,2% trong giả thiết minh họa này.

Trong thực tế các kiểm định có thể phụ thuộc nhau, vì vậy công thức trên không luôn áp dụng chính xác. Tuy nhiên, nó cho thấy vì sao dùng ngưỡng 0,05 riêng cho từng kiểm định có thể tạo ra nhiều phát hiện sai khi số kiểm định tăng.

## 9. Điều chỉnh Bonferroni

Một cách đơn giản để kiểm soát FWER là **điều chỉnh Bonferroni**. Nếu có \(m\) kiểm định và muốn FWER không vượt quá \(\alpha\), dùng mức ý nghĩa cho từng kiểm định:

\[
\boxed{\alpha_{\text{mỗi kiểm định}}=\frac{\alpha}{m}}.
\]

Tương đương, với p-value \(p_i\), bác bỏ giả thuyết thứ \(i\) nếu:

\[
p_i\leq\frac{\alpha}{m}.
\]

Bonferroni kiểm soát FWER không vượt quá \(\alpha\) mà không cần giả định độc lập giữa các kiểm định. Đổi lại, phương pháp có thể bảo thủ, đặc biệt khi có nhiều kiểm định hoặc các kiểm định tương quan mạnh.

### Ví dụ

Với \(m=20\) kiểm định và FWER mục tiêu \(\alpha=0.05\):

\[
\alpha_{\text{mỗi kiểm định}}=\frac{0.05}{20}=0.0025.
\]

Một p-value bằng 0.01 sẽ không đạt ngưỡng Bonferroni, dù nó nhỏ hơn 0.05.

## 10. Điều chỉnh Holm

Phương pháp **Holm** là thủ tục tuần tự thường mạnh hơn Bonferroni trong khi vẫn kiểm soát FWER dưới các giả thiết chung của kiểm định.

Các bước:

1. Sắp xếp p-value theo thứ tự tăng dần:

\[
p_{(1)}\leq p_{(2)}\leq\cdots\leq p_{(m)}.
\]

2. So sánh p-value nhỏ nhất với \(\alpha/m\).
3. Nếu \(p_{(1)}\leq\alpha/m\), bác bỏ giả thuyết tương ứng và so sánh \(p_{(2)}\) với \(\alpha/(m-1)\).
4. Tiếp tục với \(p_{(i)}\) và ngưỡng \(\alpha/(m-i+1)\).
5. Dừng tại lần đầu không đạt ngưỡng; không bác bỏ giả thuyết đó và các giả thuyết còn lại trong thứ tự đã sắp.

Ví dụ có bốn p-value đã sắp xếp là:

\[
0.004,\quad0.012,\quad0.018,\quad0.040.
\]

Với \(\alpha=0.05\), các ngưỡng lần lượt là:

\[
0.0125,\quad0.0167,\quad0.025,\quad0.05.
\]

Cả bốn p-value đều đạt ngưỡng tương ứng, nên cả bốn giả thuyết bị bác bỏ theo thủ tục Holm. Với Bonferroni, ngưỡng cố định là 0.0125; hai p-value cuối không đạt ngưỡng này.

## 11. Kiểm soát tỷ lệ phát hiện sai

Khi phân tích hàng nghìn đặc trưng, gen, chỉ số sản phẩm hoặc cấu hình mô hình, kiểm soát xác suất có ít nhất một dương tính giả có thể quá nghiêm ngặt. Một mục tiêu khác là kiểm soát **tỷ lệ phát hiện sai** (false discovery rate, FDR).

Gọi:

- \(V\): số giả thuyết không đúng bị bác bỏ (số phát hiện sai).
- \(R\): tổng số giả thuyết bị bác bỏ.

FDR được định nghĩa:

\[
\boxed{
\operatorname{FDR}
=\mathbb{E}\left[\frac{V}{\max(R,1)}\right]
}.
\]

FDR là kỳ vọng của tỷ lệ phát hiện sai trong số các phát hiện, khác với FWER là xác suất có ít nhất một phát hiện sai.

### Thủ tục Benjamini–Hochberg

Với \(m\) p-value và mức FDR mục tiêu \(q\):

1. Sắp xếp \(p_{(1)}\leq\cdots\leq p_{(m)}\).
2. Tìm chỉ số lớn nhất \(k\) thỏa:

\[
p_{(k)}\leq\frac{k}{m}q.
\]

3. Bác bỏ các giả thuyết có p-value từ \(p_{(1)}\) đến \(p_{(k)}\).

Thủ tục Benjamini–Hochberg kiểm soát FDR dưới giả thiết các kiểm định độc lập hoặc một số điều kiện phụ thuộc dương phù hợp. Khi cấu trúc phụ thuộc tùy ý, cần phương pháp điều chỉnh phù hợp hơn, chẳng hạn thủ tục Benjamini–Yekutieli, hoặc một chiến lược suy luận khác.

### Khi nào dùng FWER và khi nào dùng FDR?

| Mục tiêu | Đại lượng kiểm soát | Tình huống thường gặp |
|---|---|---|
| FWER | Xác suất có ít nhất một phát hiện sai | Một số ít kết luận có hậu quả lớn, cần kiểm soát nghiêm ngặt |
| FDR | Tỷ lệ kỳ vọng phát hiện sai trong số phát hiện | Khám phá nhiều đặc trưng, tạo danh sách ứng viên để nghiên cứu tiếp |

Không có phương pháp điều chỉnh nào phù hợp cho mọi mục tiêu. Cần chọn đại lượng kiểm soát trước khi phân tích và giải thích rõ nó bảo đảm điều gì.

## 12. Kiểm định nhiều lần, p-hacking và dừng tùy ý

**P-hacking** là việc thử nhiều cách phân tích, lựa chọn biến, nhóm con, ngưỡng hoặc thời điểm dừng rồi chỉ báo cáo kết quả có p-value thuận lợi. Ngay cả khi không có ý định gian lận, quy trình này vẫn làm tăng cơ hội tìm thấy một kết quả có vẻ có ý nghĩa do ngẫu nhiên.

Một số hành vi có thể tạo ra vấn đề:

- Chạy nhiều kiểm định nhưng chỉ báo cáo kiểm định có ý nghĩa.
- Thử nhiều định nghĩa biến kết quả rồi giữ định nghĩa tạo ra hiệu ứng lớn nhất.
- Chia dữ liệu thành nhiều nhóm sau khi đã xem kết quả và chỉ báo cáo nhóm nổi bật.
- Thu thập thêm quan sát từng đợt và dừng ngay khi p-value xuống dưới 0.05, trong khi dùng kiểm định cố định mẫu không điều chỉnh.
- Thử nhiều mô hình hoặc siêu tham số trên cùng tập kiểm tra rồi báo cáo mô hình tốt nhất như thể tập kiểm tra chưa từng được dùng để chọn mô hình.

Việc khám phá dữ liệu là cần thiết và có giá trị. Vấn đề phát sinh khi kết quả khám phá được trình bày như một kiểm định xác nhận duy nhất mà không công khai số lựa chọn đã thử.

### Dừng thu thập dữ liệu tùy ý

Trong kiểm định thông thường với cỡ mẫu cố định, mức ý nghĩa được hiệu chỉnh cho thiết kế đó. Nếu liên tục xem p-value và dừng ngay khi đạt ngưỡng, xác suất sai lầm có thể cao hơn mức thiết kế.

Có thể xử lý bằng cách:

- Xác định cỡ mẫu và quy tắc dừng trước khi thu thập dữ liệu.
- Dùng phương pháp kiểm định tuần tự hoặc thiết kế thích nghi đã được hiệu chỉnh cho việc xem dữ liệu nhiều lần.
- Báo cáo số lần xem dữ liệu và quy tắc dừng thực tế.

Không phải mọi phân tích tuần tự đều sai; cần dùng phương pháp thống kê được xây dựng cho thiết kế tuần tự thay vì áp dụng ngưỡng cố định một cách máy móc.

## 13. Thực hành giảm rủi ro từ kiểm định nhiều lần

Một quy trình phân tích có thể áp dụng:

1. **Xác định câu hỏi chính:** ghi rõ giả thuyết chính, biến kết quả và phép kiểm định trước khi xem dữ liệu kết quả.
2. **Phân biệt xác nhận và khám phá:** kết quả xác nhận kiểm tra giả thuyết đã định trước; kết quả khám phá tạo giả thuyết cho nghiên cứu sau.
3. **Xác định họ kiểm định:** liệt kê những kiểm định cùng phục vụ một kết luận hoặc một mục tiêu suy luận.
4. **Chọn cách điều chỉnh:** FWER, FDR hoặc phương pháp phù hợp với cấu trúc kiểm định.
5. **Báo cáo toàn bộ phân tích liên quan:** nêu số kiểm định, tiêu chí chọn mô hình, phân nhóm và các lần phân tích đã thử.
6. **Dùng dữ liệu xác nhận độc lập khi có thể:** đánh giá phát hiện trên tập dữ liệu chưa tham gia lựa chọn giả thuyết hoặc mô hình.
7. **Báo cáo kích thước hiệu ứng và khoảng tin cậy:** không chỉ báo cáo p-value.

Một p-value nhỏ sau điều chỉnh vẫn không tự chứng minh kết quả quan trọng về mặt thực tiễn. Cần xem xét độ lớn hiệu ứng, độ bất định, chất lượng dữ liệu và khả năng áp dụng vào quần thể mục tiêu.

## 14. Khả năng tái lập và khả năng lặp lại

Thuật ngữ tiếng Anh *reproducibility* và *replicability* được dùng khác nhau giữa các ngành và tổ chức. Trong bài này, ta dùng quy ước thực hành sau:

- **Tái lập tính toán (computational reproducibility):** người khác có thể chạy lại cùng dữ liệu, mã nguồn, quy trình tiền xử lý và môi trường tính toán để thu được kết quả tương ứng.
- **Lặp lại nghiên cứu (replication):** một nghiên cứu mới thu thập dữ liệu mới để kiểm tra xem kết luận có được hỗ trợ trong lần nghiên cứu độc lập hay không.

Một số lĩnh vực dùng hai từ này theo cách ngược lại hoặc có định nghĩa chi tiết hơn. Vì vậy, khi công bố kết quả, cần nêu rõ mình đang nói đến khả năng nào.

### Tái lập tính toán

Một phân tích có thể khó tái lập nếu:

- Không lưu mã nguồn hoặc chỉ lưu kết quả cuối.
- Không ghi phiên bản thư viện, trình biên dịch hoặc môi trường.
- Không mô tả cách làm sạch và biến đổi dữ liệu.
- Dùng dữ liệu đầu vào thay đổi theo thời gian nhưng không lưu bản chụp.
- Không ghi hạt giống ngẫu nhiên khi thuật toán cần tính ngẫu nhiên.
- Quy trình phụ thuộc vào thao tác thủ công không được ghi lại.

Tái lập không nhất thiết có nghĩa kết quả phải giống từng bit trên mọi phần cứng. Với thuật toán song song, số học dấu phẩy động hoặc mô hình ngẫu nhiên, có thể có sai khác nhỏ. Khi đó cần định nghĩa tiêu chí tương đương, sai số chấp nhận được và điều kiện môi trường.

### Lặp lại trên dữ liệu mới

Một kết quả tái lập tính toán trên cùng dữ liệu chưa chắc sẽ lặp lại trên quần thể hoặc thời điểm khác. Dữ liệu mới có thể khác do:

- Cơ cấu người dùng thay đổi.
- Hệ thống phần mềm hoặc quy trình vận hành được cập nhật.
- Môi trường thu thập dữ liệu thay đổi.
- Hiệu ứng ban đầu là ngẫu nhiên hoặc chỉ xuất hiện trong một nhóm cụ thể.

Vì vậy, lặp lại nghiên cứu cần xem xét tính tương đồng của câu hỏi, quần thể, phép đo và thiết kế, đồng thời cho phép sai khác hợp lý giữa các mẫu.

## 15. Quy trình giúp kết quả có thể tái lập

Một báo cáo phân tích đáng tin cậy nên lưu và công khai, trong phạm vi quyền riêng tư và giấy phép cho phép:

| Thành phần | Thông tin cần ghi |
|---|---|
| Câu hỏi nghiên cứu | Mục tiêu, giả thuyết chính, đại lượng cần ước lượng |
| Dữ liệu | Nguồn, thời điểm, phiên bản, tiêu chí chọn và loại trừ |
| Thiết kế mẫu | Quần thể mục tiêu, khung mẫu, cách chọn, tỷ lệ không phản hồi |
| Tiền xử lý | Quy tắc làm sạch, xử lý thiếu, mã hóa và biến đổi |
| Phân tích | Mô hình, giả định, kiểm định, điều chỉnh nhiều lần |
| Phần mềm | Ngôn ngữ, phiên bản thư viện, hệ điều hành hoặc container |
| Tính ngẫu nhiên | Hạt giống (seed), bộ sinh số ngẫu nhiên và cấu hình liên quan |
| Kết quả | Ước lượng, kích thước hiệu ứng, khoảng tin cậy, p-value và giới hạn |

### Hạt giống ngẫu nhiên

Khi thuật toán dùng bộ sinh số giả ngẫu nhiên, đặt seed giúp tái tạo chuỗi số được sinh trong cùng điều kiện và cùng bộ sinh:

~~~python
import random

random.seed(2026)
sample = [random.random() for _ in range(5)]
print(sample)
~~~

Seed không bảo đảm kết quả giống nhau nếu phiên bản bộ sinh, thư viện, thứ tự gọi hàm, số luồng hoặc môi trường đã thay đổi. Vì vậy cần ghi cả cấu hình liên quan, không chỉ một con số seed.

### Quản lý dữ liệu và mã nguồn

Các thực hành hữu ích:

- Lưu mã phân tích trong hệ thống quản lý phiên bản.
- Ghi phiên bản dữ liệu hoặc mã băm để nhận diện chính xác bản dữ liệu.
- Tách dữ liệu thô, dữ liệu đã xử lý và kết quả sinh ra.
- Tự động hóa pipeline để giảm thao tác thủ công.
- Dùng môi trường có thể mô tả hoặc đóng gói, chẳng hạn tệp khóa phụ thuộc hoặc container.
- Cung cấp hướng dẫn chạy lại từ đầu đến cuối và ghi rõ đầu ra mong đợi.
- Bảo vệ dữ liệu cá nhân; khi không thể chia sẻ dữ liệu, có thể cung cấp dữ liệu tổng hợp, mã phân tích, quy trình kiểm soát truy cập hoặc một bộ dữ liệu thay thế phù hợp.

## 16. Phân biệt tái lập, lặp lại và độ bền của kết luận

Ba câu hỏi sau không giống nhau:

| Câu hỏi | Điều được kiểm tra |
|---|---|
| Người khác có chạy lại được phân tích trên cùng dữ liệu không? | Tái lập tính toán |
| Thu thập dữ liệu mới theo thiết kế tương tự có hỗ trợ kết luận không? | Lặp lại nghiên cứu |
| Kết luận có giữ được khi thay đổi hợp lý giả định hoặc cách phân tích không? | Độ bền (robustness) |

Một kết quả có thể tái lập tính toán nhưng không lặp lại trên dữ liệu mới. Một kết quả có thể lặp lại nhưng vẫn phụ thuộc vào một giả định mô hình không phù hợp. Phân tích độ bền bổ sung bằng cách thử các lựa chọn hợp lý đã được xác định và báo cáo tác động của chúng.

Phân tích độ nhạy không nên trở thành việc thử thật nhiều cách rồi chỉ chọn cách cho kết quả đẹp. Cần nêu rõ các phương án và lý do chúng hợp lý.

## 17. Ví dụ kết hợp: Đánh giá một tính năng mới

Một nhóm phát triển muốn biết tính năng thông báo mới có làm tăng tỷ lệ người dùng quay lại ứng dụng sau 7 ngày hay không.

### Rủi ro chọn mẫu

Nếu chỉ phân tích người dùng đã mở ứng dụng ít nhất một lần sau khi được gán tính năng, nhóm đã điều kiện hóa trên một hành vi có thể chịu ảnh hưởng của chính tính năng. Người không quay lại bị loại khỏi dữ liệu, khiến hiệu quả có thể bị đánh giá cao.

Thiết kế tốt hơn là xác định trước quần thể đủ điều kiện, phân ngẫu nhiên người dùng vào nhóm thử nghiệm và đối chứng, rồi đo kết quả theo cùng một định nghĩa cho tất cả người được phân nhóm.

### Rủi ro kiểm định nhiều lần

Nhóm có thể thử nhiều chỉ số: quay lại sau 1, 7 và 30 ngày; thời lượng phiên; số lần mua; số lần nhấn thông báo; rồi chỉ báo cáo chỉ số có p-value nhỏ nhất. Nếu không xác định chỉ số chính và không điều chỉnh các kiểm định phụ, khả năng phát hiện dương tính giả tăng lên.

Nên xác định một chỉ số chính trước khi phân tích, phân loại các chỉ số còn lại là phụ hoặc khám phá, và chọn cách điều chỉnh phù hợp cho từng họ kiểm định.

### Rủi ro tái lập

Để người khác kiểm tra kết quả, nhóm cần lưu cách phân nhóm, thời gian thử nghiệm, định nghĩa “quay lại”, mã truy vấn dữ liệu, quy tắc loại trừ, phiên bản mã và phương pháp tính khoảng tin cậy. Nếu thử nghiệm được chạy lại ở một giai đoạn khác, cần ghi nhận thay đổi về người dùng và hệ thống.

Ví dụ này cho thấy chất lượng kết luận phụ thuộc đồng thời vào cách chọn quan sát, cách kiểm định và khả năng kiểm tra quy trình.

## 18. Lỗi thường gặp

- **Đồng nhất cỡ mẫu lớn với tính đại diện:** cỡ mẫu lớn làm giảm một số sai số ngẫu nhiên, không tự sửa cơ chế chọn mẫu lệch.
- **Chỉ báo cáo người hoàn tất:** loại người bỏ cuộc sau khi phân nhóm có thể phá vỡ tính so sánh ban đầu.
- **Dùng ngưỡng 0,05 cho mọi kiểm định:** khi số kiểm định tăng, nguy cơ dương tính giả toàn cục cũng tăng.
- **Coi p-value nhỏ là hiệu ứng lớn:** ý nghĩa thống kê không đồng nghĩa ý nghĩa thực tiễn.
- **Chỉ điều chỉnh những kiểm định đã công bố:** mọi lựa chọn phân tích liên quan đến cùng kết luận đều có thể ảnh hưởng mức sai lầm.
- **Nhầm FWER với FDR:** FWER kiểm soát xác suất có ít nhất một phát hiện sai; FDR kiểm soát tỷ lệ kỳ vọng phát hiện sai trong số phát hiện.
- **Xem tái lập trên cùng dữ liệu là bằng chứng đủ mạnh:** cần dữ liệu mới để kiểm tra khả năng lặp lại của kết luận.
- **Chỉ lưu kết quả cuối:** thiếu dữ liệu, mã, cấu hình và quy trình làm người khác không thể kiểm tra cách tạo kết quả.
- **Dùng seed như bảo đảm duy nhất:** cần ghi phiên bản bộ sinh, môi trường và thứ tự thực thi.
- **Ẩn phân tích khám phá:** phát hiện khám phá có giá trị nhưng phải được ghi nhãn đúng và xác nhận độc lập khi cần.

## 19. Bài tập tự kiểm tra

**Bài 1.** Một khảo sát về mức độ hài lòng chỉ nhận câu trả lời từ người dùng tự nguyện tham gia. Nêu một nguy cơ thiên lệch chọn mẫu và giải thích vì sao tăng số câu trả lời chưa chắc khắc phục được.

**Đáp án:** Người có trải nghiệm rất tốt hoặc rất xấu có thể tham gia với xác suất cao hơn. Tăng số phản hồi có thể giảm sai số ngẫu nhiên trong nhóm tự nguyện, nhưng không loại bỏ khác biệt có hệ thống giữa người phản hồi và toàn bộ quần thể.

**Bài 2.** Một nghiên cứu thực hiện 10 kiểm định độc lập, tất cả giả thuyết không đều đúng, với \(\alpha=0.05\) cho mỗi kiểm định. Tính xác suất có ít nhất một dương tính giả.

**Đáp án:**

\[
\operatorname{FWER}=1-(1-0.05)^{10}
=1-0.95^{10}\approx0.4013.
\]

Xác suất xấp xỉ 40,13% trong các giả thiết đã nêu.

**Bài 3.** Có 25 kiểm định và muốn kiểm soát FWER ở mức 0.05 bằng Bonferroni. Ngưỡng p-value cho từng kiểm định là bao nhiêu?

**Đáp án:**

\[
\alpha_{\text{mỗi kiểm định}}=\frac{0.05}{25}=0.002.
\]

**Bài 4.** Một nhóm sắp xếp bốn p-value: \(0.004,0.012,0.018,0.040\). Với Holm ở mức \(\alpha=0.05\), hãy cho biết có bao nhiêu giả thuyết bị bác bỏ.

**Đáp án:** Các ngưỡng tuần tự là \(0.0125,0.0167,0.025,0.05\). Từng p-value đều nhỏ hơn hoặc bằng ngưỡng tương ứng, nên bác bỏ cả bốn giả thuyết.

**Bài 5.** Phân biệt FWER và FDR.

**Đáp án:** FWER là xác suất có ít nhất một phát hiện sai trong cả họ kiểm định. FDR là kỳ vọng của tỷ lệ phát hiện sai trong tổng số phát hiện, với tỷ lệ được quy ước bằng 0 khi không có phát hiện.

**Bài 6.** Một phân tích có mã nguồn và dữ liệu đầy đủ, người khác chạy lại cho kết quả tương ứng. Điều đó chứng minh kết quả sẽ lặp lại trên quần thể mới không?

**Đáp án:** Không. Điều đó hỗ trợ tái lập tính toán trên cùng dữ liệu và điều kiện. Muốn kiểm tra khả năng lặp lại, cần nghiên cứu mới với dữ liệu mới và thiết kế phù hợp.

**Bài 7.** Vì sao ghi seed ngẫu nhiên chưa đủ để bảo đảm tái lập hoàn toàn?

**Đáp án:** Kết quả còn phụ thuộc phiên bản bộ sinh số, thư viện, môi trường, số luồng và thứ tự gọi các hàm ngẫu nhiên. Cần ghi các cấu hình liên quan.

**Bài 8.** Một thử nghiệm A/B chỉ phân tích người dùng còn hoạt động ở ngày thứ 7. Vì sao cách này có thể gây thiên lệch?

**Đáp án:** Trạng thái còn hoạt động có thể chịu ảnh hưởng của nhóm thử nghiệm và đặc điểm người dùng. Điều kiện hóa trên trạng thái sau phân nhóm có thể làm hai nhóm được so sánh không còn tương đương như ban đầu.

Kết luận thống kê đáng tin cậy cần bắt đầu từ một cơ chế chọn mẫu phù hợp, kiểm soát rủi ro do nhiều lần kiểm định và lưu lại quy trình đủ chi tiết để kiểm tra. Khi báo cáo rõ giả định, mọi lựa chọn phân tích và giới hạn dữ liệu, người đọc có thể đánh giá đúng mức độ bằng chứng mà kết quả thực sự cung cấp.
