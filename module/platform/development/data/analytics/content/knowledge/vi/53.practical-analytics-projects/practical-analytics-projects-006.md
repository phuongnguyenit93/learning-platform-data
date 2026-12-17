# So sánh kết luận và khoảng tin cậy trước và sau khi áp dụng trọng số khảo sát

Một cuộc khảo sát có thể thu được rất nhiều câu trả lời nhưng vẫn không phản ánh đúng cơ cấu của tổng thể. Điều này thường xảy ra khi một số nhóm được lấy mẫu nhiều hơn nhóm khác, tỷ lệ phản hồi khác nhau, hoặc quy trình tuyển người tham gia khiến nhóm dễ tiếp cận xuất hiện quá nhiều. Nếu tính tỷ lệ hài lòng bằng cách đếm mỗi câu trả lời như nhau, kết quả mô tả người trả lời có thể khác đáng kể với kết quả cần suy rộng cho toàn bộ khách hàng.

**Trọng số khảo sát (survey weights)** điều chỉnh mức đóng góp của mỗi quan sát để phản ánh thiết kế lấy mẫu và/hoặc cơ cấu tổng thể đã biết. Tuy nhiên, trọng số không phải phép sửa tự động cho mọi loại thiên lệch. Khi áp dụng trọng số, cả ước lượng điểm lẫn sai số chuẩn và khoảng tin cậy có thể thay đổi. Nếu chỉ nhân trọng số vào tỷ lệ nhưng vẫn dùng công thức sai số chuẩn của mẫu ngẫu nhiên đơn giản, khoảng tin cậy có thể gây hiểu nhầm.

Bài thuộc chương **Dự án thực hành**, module **DATA_ANALYTICS**. Người học sẽ thực hiện một dự án nhỏ: xác định đại lượng cần ước lượng, tính kết quả chưa trọng số, xây dựng trọng số theo cơ cấu tổng thể, tính khoảng tin cậy phù hợp với thiết kế phân tầng, so sánh kết luận và viết khuyến nghị có nêu giới hạn. Tất cả dữ liệu, số lượng và kết quả trong ví dụ đều là **dữ liệu tổng hợp phục vụ học tập**, không phải số liệu khách hàng thực tế.

> **Câu hỏi trọng tâm:** sau khi điều chỉnh cơ cấu mẫu về gần với tổng thể mục tiêu, tỷ lệ hài lòng ước lượng thay đổi bao nhiêu, độ bất định thay đổi thế nào, và kết luận kinh doanh nào thực sự được dữ liệu hỗ trợ?

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt mẫu khảo sát với tổng thể mục tiêu.
2. Xác định đại lượng cần ước lượng (estimand) trước khi tính trọng số.
3. Giải thích vì sao phân bổ mẫu không cân xứng có thể làm sai lệch ước lượng chưa trọng số.
4. Tính trọng số thiết kế từ xác suất được chọn vào mẫu.
5. Phân biệt trọng số thiết kế, trọng số điều chỉnh không phản hồi và trọng số hiệu chỉnh theo benchmark.
6. Tính trung bình/tỷ lệ có trọng số.
7. Tính và diễn giải khoảng tin cậy chưa trọng số và có trọng số.
8. Giải thích vì sao sai số chuẩn cần phản ánh thiết kế lấy mẫu.
9. Tính phương sai cho lấy mẫu ngẫu nhiên đơn giản trong từng tầng với hiệu chỉnh tổng thể hữu hạn.
10. Tính effective sample size và hiểu giới hạn của chỉ số này.
11. Kiểm tra phân phối, độ lớn và độ biến thiên của trọng số.
12. Đánh giá tác động của trimming hoặc winsorization đối với trọng số cực đoan.
13. Phân biệt phân tầng, cụm và lấy mẫu nhiều giai đoạn khi ước lượng phương sai.
14. Sử dụng Python để tính kết quả từ dữ liệu khảo sát tổng hợp.
15. Dùng R package `survey` để khai báo thiết kế khảo sát.
16. So sánh kết luận trước/sau trọng số mà không diễn giải quá mức.
17. Thực hiện phân tích độ nhạy với các phương án trọng số.
18. Nhận diện giới hạn do coverage bias, nonresponse và sai số đo lường.
19. Viết báo cáo ngắn nêu phương pháp, kết quả, khoảng tin cậy và giới hạn.
20. Hoàn thành 20 bài tập và tự đối chiếu đáp án.

## 2. Tình huống kinh doanh

Một nền tảng dịch vụ muốn biết **tỷ lệ khách hàng hài lòng** để quyết định có cần ưu tiên cải thiện trải nghiệm hay không. Quy ước trong bài:

- Kết quả khảo sát `satisfied = 1` nếu người trả lời chọn mức hài lòng; `0` nếu không.
- Đại lượng mục tiêu là tỷ lệ hài lòng của **toàn bộ khách hàng đủ điều kiện trong khung tổng thể tại thời điểm khảo sát**.
- Nhóm phân tích chia tổng thể thành ba tầng A, B, C theo một phân khúc vận hành đã được định nghĩa trước.
- Số khách hàng trong mỗi tầng đã biết từ khung tổng thể.
- Mẫu được chọn ngẫu nhiên đơn giản bên trong từng tầng; số người được mời và phản hồi trong ví dụ được giả định khớp để tập trung vào trọng số thiết kế.

Ban đầu, nhóm nghiên cứu xem tỷ lệ hài lòng trên 50% là tín hiệu tích cực. Câu hỏi không phải chỉ là “bao nhiêu người trả lời hài lòng?”, mà là **“tỷ lệ hài lòng của tổng thể khách hàng có cao hơn 50% hay không?”**

## 3. Dữ liệu tổng hợp và thiết kế lấy mẫu

Tổng thể có 5.000 khách hàng. Nhóm nghiên cứu lấy mẫu phân tầng, nhưng chủ động lấy nhiều người ở tầng C hơn tỷ trọng của tầng này trong tổng thể để có đủ quan sát phân tích:

| Tầng | Số khách hàng tổng thể (N_h) | Tỷ trọng tổng thể (W_h) | Số phản hồi mẫu (n_h) | Hài lòng (y_h) | Tỷ lệ mẫu (p_h=y_h/n_h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 2.500 | 50% | 100 | 70 | 70,00% |
| **B** | 1.500 | 30% | 150 | 83 | 55,33% |
| **C** | 1.000 | 20% | 250 | 100 | 40,00% |
| **Tổng** | **5.000** | **100%** | **500** | **253** | **50,60%** |

Tầng C chiếm **20% tổng thể nhưng 50% mẫu**. Vì tỷ lệ hài lòng của C thấp hơn A và B, việc để C chiếm quá nhiều trong mẫu kéo tỷ lệ chưa trọng số xuống. Đây là tình huống điển hình khiến kết quả của người trả lời không đại diện cho cơ cấu tổng thể.

**Giả định thiết kế quan trọng:** trong từng tầng, mọi khách hàng có xác suất chọn như nhau và việc chọn mẫu giữa các tầng độc lập. Nếu dữ liệu thực tế có cụm, nhiều giai đoạn, xác suất chọn không đồng đều trong tầng hoặc không phản hồi, công thức phương sai đơn giản ở bài này cần được thay bằng phương pháp phù hợp với thiết kế thực.

## 4. Xác định estimand trước khi áp dụng trọng số

Estimand là đại lượng mà phân tích muốn ước lượng. Trong ví dụ, đó là tỷ lệ hài lòng trong tổng thể:

\[
P=\frac{\text{Số khách hàng hài lòng trong tổng thể}}
{\text{Tổng số khách hàng đủ điều kiện}}.
\]

Vì cơ cấu tổng thể theo tầng đã biết, có thể biểu diễn:

\[
P=\sum_{h=1}^{H} W_h P_h,
\qquad W_h=\frac{N_h}{N}.
\]

Trong đó:

- \(P_h\): tỷ lệ hài lòng thực của tầng \(h\).
- \(N_h\): số khách hàng trong tổng thể của tầng \(h\).
- \(N=\sum_h N_h\): quy mô tổng thể.
- \(W_h=N_h/N\): tỷ trọng tầng trong tổng thể.

Không xác định estimand rõ ràng dễ dẫn đến việc chọn trọng số chỉ để làm kết quả “trông hợp lý”. Trọng số phải xuất phát từ cách mẫu được chọn và tổng thể mà báo cáo muốn đại diện, không phải từ kết luận mong muốn.

## 5. Kết quả chưa trọng số: mô tả cơ cấu người trả lời

Nếu mỗi phản hồi được tính như nhau:

\[
\hat P_{\text{unweighted}}=
\frac{70+83+100}{100+150+250}
=\frac{253}{500}=50{,}60\%.
\]

Kết quả này mô tả tỷ lệ hài lòng trong **mẫu phản hồi**. Do tầng C bị lấy mẫu nhiều hơn tỷ trọng tổng thể, đây không phải ước lượng phù hợp cho tỷ lệ hài lòng của toàn bộ khách hàng nếu mục tiêu là tổng thể 5.000 người.

Một cách nhìn khác là so sánh cơ cấu:

| Tầng | Tỷ trọng trong mẫu | Tỷ trọng trong tổng thể | Chênh lệch |
| --- | ---: | ---: | ---: |
| A | 20% | 50% | −30 điểm % |
| B | 30% | 30% | 0 điểm % |
| C | 50% | 20% | +30 điểm % |

Chênh lệch cơ cấu lớn là dấu hiệu rõ ràng cho thấy việc gộp tất cả phản hồi mà không điều chỉnh sẽ khiến tầng C có ảnh hưởng quá lớn đến ước lượng chung.

## 6. Trọng số thiết kế: nghịch đảo xác suất chọn mẫu

Với lấy mẫu ngẫu nhiên đơn giản trong từng tầng, xác suất một khách hàng thuộc tầng \(h\) được chọn là:

\[
\pi_h=\frac{n_h}{N_h}.
\]

Trọng số thiết kế cơ bản là nghịch đảo xác suất:

\[
d_h=\frac{1}{\pi_h}=\frac{N_h}{n_h}.
\]

Tính cho ví dụ:

| Tầng | \(N_h\) | \(n_h\) | Xác suất chọn \(\pi_h\) | Trọng số \(d_h=N_h/n_h\) |
| --- | ---: | ---: | ---: | ---: |
| A | 2.500 | 100 | 0,04 | **25** |
| B | 1.500 | 150 | 0,10 | **10** |
| C | 1.000 | 250 | 0,25 | **4** |

Một phản hồi ở tầng A đại diện cho khoảng 25 khách hàng trong tổng thể; một phản hồi ở C đại diện cho khoảng 4 khách hàng. Trọng số lớn hơn không có nghĩa người trả lời đó “quan trọng hơn” về mặt cá nhân; nó phản ánh xác suất được đưa vào mẫu thấp hơn.

Tổng trọng số trong mỗi tầng bằng quy mô tầng:

\[
\sum_{i\in s_h}d_i=n_h\frac{N_h}{n_h}=N_h.
\]

Do đó tổng trọng số là \(2.500+1.500+1.000=5.000\), bằng quy mô khung tổng thể.

## 7. Ước lượng tỷ lệ có trọng số

Ước lượng tỷ lệ hài lòng có trọng số thiết kế:

\[
\hat P_w=
\frac{\sum_i d_i y_i}{\sum_i d_i}
=\sum_h W_h\hat P_h.
\]

Thay số:

\[
\hat P_w=
0{,}50(0{,}70)+0{,}30(0{,}5533)
+0{,}20(0{,}40)
=0{,}596=59{,}60\%.
\]

Kết quả có trọng số cao hơn kết quả chưa trọng số **9,00 điểm phần trăm**. Sự khác biệt xuất hiện vì trọng số đưa tỷ trọng tầng A/B/C trong mẫu trở về 50%/30%/20% của tổng thể.

## 8. Các loại trọng số khảo sát

Trọng số thiết kế là điểm bắt đầu, nhưng khảo sát thực tế thường cần thêm điều chỉnh:

| Loại trọng số | Cách hình thành | Mục đích |
| --- | --- | --- |
| **Base/design weight** | (1/pi_i), nghịch đảo xác suất được chọn | Phản ánh thiết kế lấy mẫu. |
| **Nonresponse adjustment** | Điều chỉnh theo nhóm có xác suất phản hồi tương tự hoặc mô hình phản hồi | Bù một phần khác biệt do không phản hồi, dựa trên giả định có thể kiểm tra. |
| **Calibration/post-stratification** | Điều chỉnh để tổng trọng số khớp benchmark tổng thể đã biết | Cân bằng các tổng phụ như vùng, độ tuổi hoặc phân khúc. |
| **Raking** | Hiệu chỉnh lặp để khớp nhiều phân phối biên | Hữu ích khi không có bảng chéo đầy đủ nhưng có các margin đáng tin. |
| **Replicate weights** | Tạo bộ trọng số lặp theo phương pháp jackknife, BRR hoặc bootstrap | Hỗ trợ ước lượng phương sai của thiết kế phức tạp. |

Không cộng hoặc nhân các loại trọng số một cách máy móc. Cần hiểu từng thành phần, thứ tự điều chỉnh, biến dùng để tạo trọng số và giả định của mô hình. Trọng số cuối cùng thường là kết quả của một quy trình được tài liệu hóa.

## 9. Kiểm tra phân phối trọng số trước khi phân tích

Trước khi dùng trọng số, hãy lập bảng chẩn đoán:

- Giá trị nhỏ nhất, lớn nhất, trung vị và các phân vị.
- Tổng trọng số và tổng trọng số theo tầng/nhóm.
- Số quan sát có trọng số cực lớn hoặc cực nhỏ.
- Hệ số biến thiên của trọng số.
- Tỷ trọng tổng trọng số do một số ít quan sát đóng góp.
- Benchmark trước và sau hiệu chỉnh.

Trong ví dụ, trọng số có ba mức 25, 10 và 4. Đây là chênh lệch có chủ đích vì phân bổ mẫu khác tỷ trọng tổng thể. Không nên kết luận trọng số 25 là lỗi chỉ vì nó lớn hơn 1.

**Chuẩn hóa trọng số** (ví dụ chia mọi trọng số cho trung bình trọng số để trung bình bằng 1) không làm thay đổi ước lượng trung bình/tỷ lệ dạng ratio, vì cả tử số và mẫu số cùng được nhân một hằng số. Tuy nhiên, nó làm thay đổi tổng trọng số, nên không tùy tiện dùng trọng số đã chuẩn hóa để ước lượng tổng số người hoặc quy mô tổng thể.

## 10. Effective sample size và độ biến thiên trọng số

Một bộ trọng số rất không đồng đều khiến thông tin hữu hiệu có thể thấp hơn số dòng dữ liệu. Chỉ số Kish effective sample size (ESS) thường được dùng như một chẩn đoán:

\[
n_{\mathrm{eff}}=
\frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Với 100 trọng số bằng 25, 150 trọng số bằng 10 và 250 trọng số bằng 4:

\[
n_{\mathrm{eff}}\approx306{,}75.
\]

Mẫu có 500 phản hồi nhưng ESS theo công thức Kish chỉ khoảng 307. Đây là dấu hiệu cần chú ý về độ phân tán trọng số. ESS **không thay thế** phương sai thiết kế: nó không tự phản ánh phân tầng, lấy mẫu cụm, hiệu chỉnh tổng thể hữu hạn hoặc cách biến kết quả phân bố giữa các tầng.

## 11. Trimming trọng số: giảm cực đoan nhưng có đánh đổi

Nếu một vài trọng số rất lớn, chúng có thể làm ước lượng nhạy với một số ít phản hồi. Có thể xem xét trimming/winsorization, ví dụ giới hạn trọng số ở một phân vị hoặc ngưỡng được xác định trước. Nhưng:

- Trimming làm thay đổi trọng số và có thể tái tạo thiên lệch.
- Sau trimming, tổng trọng số theo benchmark có thể không còn khớp.
- Cần cân nhắc hiệu chỉnh lại (re-calibration) sau khi cắt.
- Phải so sánh kết quả không trimming, trimming và các ngưỡng thay thế.
- Không chọn ngưỡng chỉ vì nó làm kết quả đạt kỳ vọng.

Hãy báo cáo số quan sát bị ảnh hưởng, phần tổng trọng số thay đổi, tác động lên ước lượng và khoảng tin cậy. Nếu kết luận kinh doanh thay đổi mạnh khi thay đổi ngưỡng, đó là một giới hạn quan trọng chứ không phải chi tiết kỹ thuật có thể bỏ qua.

## 12. Vì sao khoảng tin cậy cũng phải tính lại?

Trọng số làm thay đổi đóng góp của từng quan sát và có thể làm thay đổi phương sai. Không được lấy tỷ lệ có trọng số rồi cắm vào công thức sai số chuẩn của tỷ lệ chưa trọng số mà không kiểm tra thiết kế.

Trong lấy mẫu ngẫu nhiên đơn giản trong từng tầng, không hoàn lại, phương sai ước lượng tỷ lệ có trọng số là:

\[
\widehat{\mathrm{Var}}(\hat P_w)
=\sum_h W_h^2(1-f_h)\frac{s_h^2}{n_h},
\qquad f_h=\frac{n_h}{N_h}.
\]

Trong đó:

- \(W_h=N_h/N\) là tỷ trọng tổng thể của tầng.
- \(f_h\) là tỷ lệ lấy mẫu trong tầng, dùng để tính finite population correction (FPC).
- \(s_h^2\) là phương sai mẫu của biến nhị phân trong tầng, tính với mẫu số \(n_h-1\).
- \(n_h\) là số phản hồi trong tầng.

Với biến nhị phân, \(s_h^2=\frac{n_h}{n_h-1}\hat P_h(1-\hat P_h)\). Sai số chuẩn là căn bậc hai của phương sai ước lượng.

Khoảng tin cậy 95% xấp xỉ:

\[
\hat P_w\pm1{,}96\times SE(\hat P_w).
\]

Hệ số 1,96 là xấp xỉ chuẩn. Với mẫu nhỏ, số tầng ít, tỷ lệ gần 0/1 hoặc thiết kế phức tạp, nên dùng phương pháp khoảng tin cậy và bậc tự do phù hợp thay vì mặc định Wald.

## 13. Khoảng tin cậy trước trọng số: hiểu đúng điều nó đại diện

Ước lượng chưa trọng số trong thiết kế phân tầng cố định \(n_h\) là trung bình theo **cơ cấu mẫu**:

\[
\hat P_u=\sum_h a_h\hat P_h,\qquad a_h=\frac{n_h}{n}.
\]

Phương sai thiết kế của ước lượng theo cơ cấu mẫu này là:

\[
\widehat{\mathrm{Var}}(\hat P_u)
=\sum_h a_h^2(1-f_h)\frac{s_h^2}{n_h}.
\]

Khoảng tin cậy của \(\hat P_u\) mô tả độ bất định quanh đại lượng theo cơ cấu mẫu. Khi \(a_h\ne W_h\), nó **không phải khoảng tin cậy cho tỷ lệ của tổng thể mục tiêu**. Đây là điểm cần nêu rõ khi so sánh trước và sau trọng số.

Một cách làm phổ biến nhưng không phù hợp là coi toàn bộ 500 phản hồi như mẫu ngẫu nhiên đơn giản, dùng \(\hat P_u(1-\hat P_u)/n\) và gọi đó là sai số chuẩn chính thức. Cách này bỏ qua thiết kế phân tầng và FPC. Có thể trình bày như một phép tính minh họa “naive”, nhưng không nên dùng để ra quyết định nếu thiết kế thực khác SRS.

## 14. Kết quả khoảng tin cậy trong ví dụ

Áp dụng công thức phương sai phân tầng ở trên:

| Kết quả | Ước lượng | Sai số chuẩn | Khoảng tin cậy 95% xấp xỉ | Đại lượng được mô tả |
| --- | ---: | ---: | ---: | --- |
| Chưa trọng số | **50,60%** | **1,99 điểm %** | **46,70%–54,50%** | Trung bình theo cơ cấu mẫu 20/30/50. |
| Có trọng số | **59,60%** | **2,59 điểm %** | **54,52%–64,68%** | Tỷ lệ tổng thể theo cơ cấu 50/30/20. |

Sai số chuẩn có trọng số lớn hơn trong ví dụ. Trọng số không đồng đều thường làm giảm thông tin hữu hiệu; ESS theo Kish ở đây khoảng 307 thay vì 500 phản hồi. Tuy nhiên, hai phương sai còn dùng hệ số tầng khác nhau vì estimand khác nhau, nên không quy toàn bộ chênh lệch sai số chuẩn cho riêng độ biến thiên trọng số.

Hai khoảng tin cậy không nhắm tới cùng một estimand nếu cơ cấu mẫu khác cơ cấu tổng thể. Vì vậy, không diễn giải chênh lệch khoảng tin cậy như một kiểm định “trọng số làm tỷ lệ tăng có ý nghĩa thống kê”. Mục đích của phép so sánh là chỉ ra rằng **ước lượng chưa trọng số không trả lời đúng câu hỏi về tổng thể** trong thiết kế này; khoảng tin cậy sau trọng số mới là khoảng phù hợp với estimand và giả định lấy mẫu đã nêu.

## 15. So sánh kết luận theo ngưỡng kinh doanh

Giả sử nhóm sản phẩm đã định nghĩa trước ngưỡng tham chiếu là 50%:

- Nếu cận dưới khoảng tin cậy 95% cao hơn 50%, dữ liệu hỗ trợ kết luận tỷ lệ hài lòng tổng thể vượt 50% theo mô hình lấy mẫu.
- Nếu khoảng tin cậy chứa 50%, dữ liệu chưa đủ để kết luận tỷ lệ cao hơn 50% ở mức tin cậy đã chọn.

Theo kết quả:

- Chưa trọng số: ước lượng theo cơ cấu mẫu là 50,60%, khoảng 46,70%–54,50% chứa 50%. Khoảng này chỉ mô tả đại lượng theo cơ cấu mẫu, không phải căn cứ để kết luận về tỷ lệ tổng thể.
- Có trọng số: ước lượng 59,60%, khoảng 54,52%–64,68% nằm trên 50%. Với các giả định thiết kế đã nêu, kết quả hỗ trợ kết luận tỷ lệ tổng thể cao hơn 50%.

Đây không phải bằng chứng rằng mọi phân khúc đều hài lòng, cũng không chứng minh nguyên nhân khiến khách hàng hài lòng. Tỷ lệ tổng thể có trọng số có thể cao trong khi một tầng cụ thể vẫn có trải nghiệm kém; cần xem thêm kết quả theo tầng nếu câu hỏi kinh doanh đòi hỏi.

## 16. Phân biệt khác biệt ước lượng với khác biệt có ý nghĩa thống kê

Chênh lệch giữa 59,60% và 50,60% là **9,00 điểm phần trăm**. Đây là chênh lệch giữa hai cách tổng hợp cùng dữ liệu, không phải hai nhóm độc lập được phân ngẫu nhiên.

Không nên:

- Dùng kiểm định hai mẫu độc lập như thể “trước trọng số” và “sau trọng số” là hai nhóm người khác nhau.
- Xem sự thay đổi 9 điểm phần trăm là hiệu quả của một can thiệp.
- So sánh hai khoảng tin cậy rồi tuyên bố một phương pháp “có ý nghĩa hơn” mà không xác định estimand.

Hãy giải thích đây là sự thay đổi do tái cân bằng đóng góp của các tầng theo tổng thể. Nếu muốn định lượng độ bất định của **chênh lệch giữa hai estimator**, cần tính phương sai của hiệu dựa trên hiệp phương sai vì hai estimator dùng cùng dữ liệu; với mục tiêu bài này, ưu tiên báo cáo rõ estimand và khoảng tin cậy thiết kế phù hợp cho ước lượng tổng thể.

## 17. Python: tạo dữ liệu giả lập và tính kết quả

Ví dụ dùng **pandas** và **NumPy**. Mỗi dòng là một phản hồi giả lập; kết quả nhị phân được tạo từ số đếm trong bảng dữ liệu. Trọng số thiết kế được gán theo tầng.

~~~python
import numpy as np
import pandas as pd

strata = pd.DataFrame({
    "segment": ["A", "B", "C"],
    "N_h": [2500, 1500, 1000],
    "n_h": [100, 150, 250],
    "satisfied_count": [70, 83, 100],
})

frames = []
for row in strata.itertuples(index=False):
    outcomes = np.r_[
        np.ones(row.satisfied_count, dtype=int),
        np.zeros(row.n_h - row.satisfied_count, dtype=int),
    ]
    frames.append(pd.DataFrame({
        "segment": row.segment,
        "satisfied": outcomes,
        "N_h": row.N_h,
        "n_h": row.n_h,
    }))

survey = pd.concat(frames, ignore_index=True)
survey["weight"] = survey["N_h"] / survey["n_h"]

unweighted = survey["satisfied"].mean()
weighted = np.average(
    survey["satisfied"],
    weights=survey["weight"]
)

print(f"Unweighted: {unweighted:.4%}")
print(f"Weighted:   {weighted:.4%}")
print(survey.groupby("segment").agg(
    n=("satisfied", "size"),
    satisfied=("satisfied", "sum"),
    weight=("weight", "first"),
))
~~~

Kết quả kỳ vọng:

~~~text
Unweighted: 50.6000%
Weighted:   59.6000%
~~~

## 18. Python: tính sai số chuẩn phân tầng và khoảng tin cậy

Đoạn code sau dùng phương sai mẫu trong từng tầng, FPC và hai bộ hệ số: \(W_h=N_h/N\) cho ước lượng tổng thể; \(a_h=n_h/n\) cho ước lượng theo cơ cấu mẫu. Chạy sau cell ở mục 17 để biến strata và survey đã được tạo.

~~~python
import numpy as np

N_total = strata["N_h"].sum()
n_total = strata["n_h"].sum()

strata["p_h"] = (
    strata["satisfied_count"] / strata["n_h"]
)
strata["W_h"] = strata["N_h"] / N_total
strata["a_h"] = strata["n_h"] / n_total
strata["f_h"] = strata["n_h"] / strata["N_h"]
strata["s2_h"] = (
    strata["n_h"] / (strata["n_h"] - 1)
    * strata["p_h"] * (1 - strata["p_h"])
)

p_unweighted = (
    strata["a_h"] * strata["p_h"]
).sum()
p_weighted = (
    strata["W_h"] * strata["p_h"]
).sum()

var_unweighted = (
    strata["a_h"] ** 2
    * (1 - strata["f_h"])
    * strata["s2_h"] / strata["n_h"]
).sum()

var_weighted = (
    strata["W_h"] ** 2
    * (1 - strata["f_h"])
    * strata["s2_h"] / strata["n_h"]
).sum()

se_unweighted = np.sqrt(var_unweighted)
se_weighted = np.sqrt(var_weighted)
z_95 = 1.96

ci_unweighted = (
    p_unweighted - z_95 * se_unweighted,
    p_unweighted + z_95 * se_unweighted,
)
ci_weighted = (
    p_weighted - z_95 * se_weighted,
    p_weighted + z_95 * se_weighted,
)

print("Unweighted sample-mixture estimate:",
      f"{p_unweighted:.4%}")
print("Unweighted SE:", f"{se_unweighted:.4%}")
print("Unweighted 95% CI:",
      tuple(round(x * 100, 2) for x in ci_unweighted))
print("Weighted population estimate:",
      f"{p_weighted:.4%}")
print("Weighted design-based SE:",
      f"{se_weighted:.4%}")
print("Weighted 95% CI:",
      tuple(round(x * 100, 2) for x in ci_weighted))

assert np.isclose(p_unweighted, 0.506)
assert np.isclose(p_weighted, 0.596)
assert np.isclose(se_unweighted, 0.0199132410)
assert np.isclose(se_weighted, 0.0259300271)
assert ci_weighted[0] > 0.50
~~~

Các giá trị được làm tròn trong phần trình bày. Khoảng tin cậy dùng xấp xỉ chuẩn 1,96; code không tự xử lý thiết kế cụm, xác suất chọn nhiều giai đoạn, hiệu chỉnh không phản hồi hay replicate weights.

## 19. R: khai báo thiết kế khảo sát bằng package survey

Với dữ liệu dạng một dòng cho mỗi người trả lời và đã có cột weight, có thể dùng package **survey** để khai báo tầng, trọng số và quy mô tổng thể từng tầng:

~~~r
library(survey)

strata_counts <- data.frame(
  segment = c("A", "B", "C"),
  N_h = c(2500, 1500, 1000),
  n_h = c(100, 150, 250),
  satisfied_count = c(70, 83, 100)
)

survey_data <- do.call(rbind, lapply(
  seq_len(nrow(strata_counts)),
  function(i) {
    s <- strata_counts[i, ]
    data.frame(
      segment = s$segment,
      satisfied = c(
        rep(1L, s$satisfied_count),
        rep(0L, s$n_h - s$satisfied_count)
      ),
      N_h = s$N_h,
      n_h = s$n_h
    )
  }
))
survey_data$weight <- survey_data$N_h / survey_data$n_h

design <- svydesign(
  ids = ~1,
  strata = ~segment,
  weights = ~weight,
  fpc = ~N_h,
  data = survey_data
)

estimate <- svymean(~satisfied, design)
print(estimate)
print(confint(estimate))
~~~

Ở đây ids = ~1 biểu thị không có cụm ngoài tầng trong thiết kế minh họa. Nếu khảo sát thực tế chọn cụm (ví dụ chọn cửa hàng rồi chọn khách hàng trong cửa hàng), phải khai báo đúng biến PSU/cụm và các giai đoạn lấy mẫu. Không sao chép cấu hình ids = ~1 sang một thiết kế khác.

## 20. Chọn phương pháp ước lượng phương sai theo thiết kế

| Thiết kế khảo sát | Phương pháp thường dùng | Lưu ý |
| --- | --- | --- |
| SRS không hoàn lại | Công thức phương sai SRS có FPC | Chỉ phù hợp khi thiết kế thật sự là SRS. |
| Phân tầng, SRS trong từng tầng | Tổng phương sai tầng như mục 12 | Cần biến tầng và (N_h,n_h) chính xác. |
| Lấy mẫu cụm | Taylor linearization hoặc replicate weights | Tương quan trong cụm làm sai số chuẩn thường lớn hơn giả định độc lập. |
| Nhiều giai đoạn | Phương sai theo từng giai đoạn hoặc replicate weights | Phải phản ánh cấu trúc chọn mẫu. |
| Raking/calibration phức tạp | Linearization hoặc replicate weights được tạo đúng quy trình | Phải tính đến ước lượng trọng số và ràng buộc hiệu chỉnh. |

Khi đơn vị được chọn có trọng số khác nhau, việc chỉ gọi hàm trung bình có trọng số không đảm bảo sai số chuẩn đúng. Phần mềm phải biết thiết kế khảo sát hoặc nhận replicate weights phù hợp.

## 21. Điều chỉnh không phản hồi: trọng số không tự sửa mọi thiếu hụt

Trong dự án thật, số người được mời thường lớn hơn số người trả lời. Trọng số thiết kế chỉ phản ánh xác suất được chọn; nó không tự bù việc một số người được chọn nhưng không phản hồi.

Một quy trình thường gặp:

1. Chia mẫu được mời thành các nhóm phản hồi tương đối đồng nhất theo biến phụ trợ có sẵn cho cả người phản hồi và không phản hồi.
2. Ước lượng tỷ lệ phản hồi trong từng nhóm.
3. Điều chỉnh base weight bằng nghịch đảo xác suất phản hồi ước lượng.
4. Kiểm tra các biến benchmark sau điều chỉnh.
5. Ghi rõ giả định: sau khi điều kiện hóa trên biến phụ trợ, phản hồi còn thiếu có thể được xem là gần ngẫu nhiên trong nhóm.

Ví dụ, nếu nhóm khách hàng mới phản hồi thấp hơn khách hàng lâu năm, có thể cần điều chỉnh theo tuổi tài khoản nếu biến này được đo trước và có sẵn cho toàn bộ khung. Nhưng nếu người không hài lòng ít phản hồi ngay cả khi đã kiểm soát các biến quan sát, điều chỉnh theo tuổi tài khoản không giải quyết được thiên lệch đó.

**Nonresponse adjustment không biến dữ liệu thiếu thành dữ liệu quan sát được.** Luôn nêu những khác biệt không quan sát được mà mô hình phản hồi không thể loại bỏ.

## 22. Calibration và raking

Calibration điều chỉnh trọng số để tổng có trọng số của một số biến phụ trợ khớp tổng đã biết từ nguồn đáng tin cậy. Raking là cách hiệu chỉnh lặp để khớp nhiều phân phối biên, chẳng hạn:

- Khu vực.
- Nhóm tuổi.
- Loại gói dịch vụ.
- Thời gian bắt đầu sử dụng.

Ví dụ, nếu tổng thể có 50% khách hàng ở A, 30% ở B, 20% ở C, trọng số sau calibration cần tái tạo các tỷ trọng này. Nếu thêm benchmark khu vực, có thể phải hiệu chỉnh đồng thời theo cả tầng và khu vực.

Kiểm tra:

- Benchmark có đúng thời điểm tham chiếu và cùng định nghĩa với mẫu không?
- Các nhóm có cùng cách phân loại ở nguồn khảo sát và nguồn tổng thể không?
- Có ô benchmark quá nhỏ hoặc không có mẫu phản hồi (empty cells) không?
- Trọng số sau hiệu chỉnh có cực đoan không?
- Các tổng có khớp sau hiệu chỉnh không?

Không ép dữ liệu khớp một benchmark cũ, sai định nghĩa hoặc không đại diện. Nếu benchmark không đáng tin, calibration có thể làm ước lượng tệ hơn.

## 23. Coverage bias và sai lệch do khung tổng thể

Trọng số chỉ điều chỉnh được những khác biệt mà thiết kế và biến hiệu chỉnh có thể phản ánh. Nếu một nhóm khách hàng không xuất hiện trong khung lấy mẫu, họ có xác suất chọn bằng 0; không thể khôi phục nhóm đó chỉ bằng cách tăng trọng số của các nhóm còn lại.

Ví dụ:

- Khung chỉ có tài khoản đã xác minh, bỏ sót khách hàng chưa hoàn tất xác minh.
- Khảo sát chỉ gửi qua email, bỏ sót người chỉ dùng ứng dụng.
- Danh sách tổng thể không cập nhật khách hàng mới.
- Một số phân khúc không có benchmark hoặc không có người phản hồi.

Trước khi tính trọng số, hãy kiểm tra coverage của khung, ngày chốt population, tiêu chí đủ điều kiện và tỷ lệ loại trừ. Nêu rõ kết luận chỉ áp dụng cho population mà khung có thể đại diện.

## 24. Phân tích độ nhạy với nhiều phương án trọng số

Không nên chỉ báo cáo một bộ trọng số mà không biết kết quả nhạy đến đâu. Có thể tạo bảng so sánh:

| Phương án | Mô tả | Câu hỏi kiểm tra |
| --- | --- | --- |
| **A. Unweighted** | Mỗi phản hồi có trọng số 1 | Mô tả mẫu phản hồi thay đổi thế nào? |
| **B. Design weights** | Nghịch đảo xác suất chọn | Điều chỉnh phân bổ lấy mẫu ra sao? |
| **C. Nonresponse-adjusted** | Design weight × điều chỉnh phản hồi | Giả định phản hồi ảnh hưởng kết quả thế nào? |
| **D. Calibrated/raked** | Hiệu chỉnh thêm theo benchmark | Benchmark làm thay đổi ước lượng bao nhiêu? |
| **E. Trimmed** | Cắt trọng số cực đoan theo quy tắc đã định | Đánh đổi bias/variance ra sao? |

Với từng phương án, ghi ước lượng, sai số chuẩn, khoảng tin cậy, ESS, min/max weight và benchmark đạt được. Chỉ so sánh khoảng tin cậy khi hiểu rõ phương pháp phương sai của từng phương án.

Nếu kết luận đổi theo cách hiệu chỉnh hợp lý, hãy báo cáo điều đó như **độ nhạy của kết quả**, không chọn riêng phương án cho kết luận thuận lợi.

## 25. Kết quả tổng thể có thể che khuất khác biệt giữa các tầng

Trọng số tổng thể giúp trả lời câu hỏi về toàn bộ population, nhưng không thay thế phân tích theo tầng. Một tỷ lệ chung 59,6% có thể cùng tồn tại với:

- Tầng A có tỷ lệ hài lòng 70%.
- Tầng B có tỷ lệ 55,3%.
- Tầng C có tỷ lệ 40%.

Nếu quyết định kinh doanh liên quan đến cải thiện trải nghiệm, tầng C có thể cần ưu tiên dù chỉ chiếm 20% tổng thể. Báo cáo nên có cả:

1. Ước lượng tổng thể có trọng số.
2. Ước lượng theo tầng, với cỡ mẫu và khoảng tin cậy phù hợp.
3. Giải thích rõ mục tiêu của từng bảng: tổng thể hay nhóm.

Không suy rộng tỷ lệ của một tầng sang các tầng khác. Cũng không cộng các tỷ lệ phần trăm theo nhóm; phải tổng hợp theo trọng số phù hợp.

## 26. Cách viết kết luận kinh doanh có căn cứ

Một kết luận tốt cần tách ba lớp:

**Quan sát:** tỷ lệ chưa trọng số là 50,6%; tỷ lệ tổng thể có trọng số là 59,6%.

**Suy luận:** với thiết kế phân tầng và benchmark đã nêu, khoảng tin cậy 95% xấp xỉ của ước lượng tổng thể là 54,52%–64,68%, cao hơn ngưỡng 50%.

**Hành động:** có thể xem kết quả là tín hiệu tích cực ở cấp tổng thể, nhưng nên ưu tiên tìm nguyên nhân tỷ lệ của tầng C thấp hơn và kiểm tra thêm các nhóm con trước khi kết luận trải nghiệm đã tốt đồng đều.

Không viết “trọng số làm khách hàng hài lòng hơn”. Trọng số chỉ thay đổi cách tổng hợp bằng cách đưa cơ cấu mẫu về cơ cấu tổng thể; nó không phải can thiệp làm thay đổi hành vi khách hàng.

## 27. Mẫu báo cáo ngắn cho dự án

Một báo cáo có thể dùng cấu trúc:

1. **Câu hỏi và estimand:** tỷ lệ nào, population nào, tại thời điểm nào?
2. **Nguồn và thiết kế:** khung tổng thể, tầng, xác suất chọn, số mời và số phản hồi.
3. **Trọng số:** base weight, nonresponse adjustment, calibration/raking, trimming.
4. **Chẩn đoán:** phân phối trọng số, benchmark, ESS và giới hạn.
5. **Ước lượng:** kết quả chưa trọng số và có trọng số, đơn vị là % hoặc điểm phần trăm.
6. **Độ bất định:** phương pháp phương sai, FPC/cluster/replicate weights và khoảng tin cậy.
7. **So sánh kết luận:** ngưỡng tham chiếu, kết quả có vượt ngưỡng hay không.
8. **Phân tích theo nhóm:** nhóm có kết quả thấp hoặc khác biệt quan trọng.
9. **Phân tích độ nhạy:** kết luận thay đổi ra sao theo các phương án trọng số.
10. **Giới hạn và khuyến nghị:** coverage, nonresponse, đo lường, hành động tiếp theo.

Ghi rõ khoảng tin cậy là ước lượng thiết kế hay chỉ là xấp xỉ mô tả. Tránh để người đọc nhầm khoảng tin cậy của tỷ lệ người trả lời với khoảng tin cậy của tổng thể.

## 28. Sai lầm thường gặp

1. Tính tỷ lệ chung từ mẫu rồi gọi đó là tỷ lệ tổng thể dù mẫu phân bổ không tỷ lệ.
2. Tạo trọng số theo cảm tính, không dựa trên xác suất chọn hoặc benchmark có căn cứ.
3. Dùng benchmark khác thời điểm hoặc khác định nghĩa với population khảo sát.
4. Bỏ qua xác suất phản hồi và xem design weight là đã giải quyết nonresponse.
5. Cho rằng trọng số có thể khôi phục nhóm không có mặt trong sampling frame.
6. Dùng weighted mean nhưng vẫn lấy sai số chuẩn của SRS không trọng số.
7. Bỏ qua tầng hoặc cụm khi khai báo thiết kế trong phần mềm.
8. Dùng ESS như thể đó là cỡ mẫu thiết kế chính xác.
9. Trimming trọng số mà không báo cáo và không kiểm tra lại calibration.
10. Chuẩn hóa trọng số rồi dùng tổng trọng số đã chuẩn hóa như quy mô population.
11. Xem khoảng tin cậy trước và sau trọng số là hai phép đo độc lập.
12. Diễn giải thay đổi ước lượng do trọng số như tác động của chính sách hoặc sản phẩm.
13. Chỉ báo cáo tỷ lệ tổng thể, bỏ qua nhóm có kết quả thấp.
14. Chọn phương án trọng số vì nó cho kết luận thuận lợi hơn.
15. Không ghi lại phiên bản dữ liệu, benchmark, code và giả định.

## 29. Checklist trước khi chốt kết quả

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| **Estimand** | Đại lượng, population và thời điểm tham chiếu đã rõ chưa? |
| **Frame** | Khung tổng thể có bao phủ population mục tiêu không? |
| **Design** | Tầng, cụm, xác suất chọn và giai đoạn lấy mẫu đã được mô tả? |
| **Weights** | Trọng số có nguồn gốc rõ, tổng theo tầng có hợp lý? |
| **Nonresponse** | Có phân tích tỷ lệ phản hồi và giả định điều chỉnh không? |
| **Calibration** | Benchmark có đáng tin, cùng thời điểm và định nghĩa? |
| **Diagnostics** | Đã xem min/max, phân vị, ESS và trọng số cực đoan? |
| **Variance** | Sai số chuẩn có phản ánh tầng, cụm, FPC và replicate weights cần thiết? |
| **Intervals** | Khoảng tin cậy gắn với đúng estimand và phương pháp? |
| **Sensitivity** | Kết luận có ổn định khi thay phương án trọng số hợp lý? |
| **Subgroups** | Đã xem các tầng có kết quả thấp hoặc bất thường? |
| **Communication** | Đã phân biệt mô tả mẫu, suy luận tổng thể và giới hạn? |

## 30. Bài tập vận dụng

Sử dụng bảng tổng hợp tại mục 3: tầng A có \((N_h=2.500,n_h=100,y_h=70)\); B có \((N_h=1.500,n_h=150,y_h=83)\); C có \((N_h=1.000,n_h=250,y_h=100)\). Tổng thể có 5.000 khách hàng; mẫu được chọn ngẫu nhiên đơn giản trong từng tầng, không hoàn lại. Biến hài lòng bằng 1 nếu hài lòng, 0 nếu không.

1. Nêu estimand của dự án bằng lời và bằng công thức.
2. Tính tỷ trọng A/B/C trong tổng thể.
3. Tính tỷ trọng A/B/C trong mẫu và chỉ ra tầng bị lấy quá nhiều.
4. Tính tỷ lệ hài lòng chưa trọng số.
5. Tính xác suất được chọn và trọng số thiết kế của từng tầng.
6. Tính tỷ lệ hài lòng có trọng số.
7. Giải thích vì sao kết quả tăng 9 điểm phần trăm sau weighting.
8. Tính tổng trọng số của mỗi tầng và tổng trọng số toàn mẫu.
9. Tính ESS theo công thức Kish từ ba nhóm trọng số.
10. Viết công thức phương sai phân tầng có FPC cho ước lượng có trọng số.
11. Tính sai số chuẩn và khoảng tin cậy 95% xấp xỉ của ước lượng tổng thể có trọng số.
12. Giải thích khoảng tin cậy chưa trọng số ở mục 14 đang mô tả đại lượng nào.
13. Với ngưỡng tham chiếu 50%, kết luận trước và sau trọng số khác nhau thế nào?
14. Vì sao không dùng kiểm định hai mẫu độc lập để kiểm định chênh lệch giữa 50,6% và 59,6%?
15. Nêu hai giả định của điều chỉnh không phản hồi và một giới hạn.
16. Nếu một nhóm không có trong sampling frame, trọng số có thể khôi phục nhóm đó không? Giải thích.
17. Khi nào cần trimming trọng số và phải báo cáo những gì?
18. Viết hai câu diễn giải kết quả có trọng số, tránh tuyên bố nhân quả.
19. Một thiết kế thực tế chọn cửa hàng trước rồi chọn khách hàng trong cửa hàng. Vì sao công thức ở bài này chưa đủ để tính CI?
20. Đề xuất ba phân tích độ nhạy trước khi nhóm sản phẩm dùng kết quả để ra quyết định.

### Tự đối chiếu

1. Estimand là tỷ lệ khách hàng hài lòng trong toàn bộ 5.000 khách hàng đủ điều kiện tại thời điểm khảo sát: \(P=\sum_h W_hP_h\).
2. A: \(2.500/5.000=50\%\); B: \(1.500/5.000=30\%\); C: \(1.000/5.000=20\%\).
3. A: \(100/500=20\%\); B: 30%; C: 50%. C bị lấy quá nhiều so với tỷ trọng tổng thể; A bị lấy thiếu.
4. \((70+83+100)/500=253/500=\boxed{50,60\%}\).
5. A: \(\pi=100/2.500=0,04\), \(d=25\). B: \(\pi=150/1.500=0,10\), \(d=10\). C: \(\pi=250/1.000=0,25\), \(d=4\).
6. \(0,5(0,70)+0,3(83/150)+0,2(0,40)=\boxed{59,60\%}\).
7. C chỉ chiếm 20% population nhưng chiếm 50% sample, trong khi tỷ lệ hài lòng C thấp hơn. Trọng số giảm đóng góp tương đối của C và tăng đóng góp của A về đúng cơ cấu tổng thể.
8. A: \(100\times25=2.500\); B: \(150\times10=1.500\); C: \(250\times4=1.000\); tổng bằng \(\boxed{5.000}\).
9. \(n_{\mathrm{eff}}=(5.000)^2/[100(25^2)+150(10^2)+250(4^2)]\approx\boxed{306,75}\). Đây là ESS theo Kish, không thay phương sai thiết kế.
10. \(\widehat{\mathrm{Var}}(\hat P_w)=\sum_h W_h^2(1-n_h/N_h)s_h^2/n_h\), với \(s_h^2\) là phương sai mẫu trong tầng.
11. \(SE\approx0,02593\), CI \(0,596\pm1,96(0,02593)=\boxed{54,52\%\text{ đến }64,68\%}\).
12. Khoảng chưa trọng số trong ví dụ mô tả trung bình theo cơ cấu mẫu 20/30/50, không phải CI cho tỷ lệ tổng thể có cơ cấu 50/30/20.
13. Chưa trọng số: CI 46,70%–54,50% chứa 50% nhưng chỉ mô tả đại lượng theo cơ cấu mẫu, không dùng để kết luận về tổng thể; có trọng số: CI 54,52%–64,68% nằm trên 50%, hỗ trợ kết luận tỷ lệ tổng thể vượt ngưỡng theo giả định thiết kế.
14. Hai estimator dùng cùng quan sát và không phải hai nhóm độc lập. Chênh lệch xuất phát từ cách gán đóng góp theo tầng, không phải can thiệp hay phân nhóm ngẫu nhiên.
15. Ví dụ: mô hình phản hồi dùng biến phụ trợ có sẵn cho cả người phản hồi/không phản hồi; trong từng nhóm sau điều kiện hóa, xác suất phản hồi có thể xem là gần ngẫu nhiên. Giới hạn: khác biệt không quan sát được vẫn có thể gây nonresponse bias.
16. Không. Nhóm có xác suất chọn bằng 0 không thể được đại diện bằng cách tăng trọng số cho nhóm khác; cần cải thiện frame hoặc giới hạn estimand.
17. Khi trọng số cực đoan làm ước lượng nhạy/variance lớn. Báo ngưỡng, số dòng bị cắt, thay đổi tổng trọng số, calibration sau trimming, kết quả và CI trước/sau.
18. “Sau khi tái cân bằng theo cơ cấu tổng thể 50/30/20, tỷ lệ hài lòng ước lượng là 59,6%, CI 95% xấp xỉ 54,52%–64,68%. Kết quả hỗ trợ tỷ lệ tổng thể vượt 50% theo thiết kế giả định; đây không phải bằng chứng rằng weighting làm tăng sự hài lòng hay mọi tầng đều đạt ngưỡng.”
19. Có lấy mẫu cụm; phản hồi trong cùng cửa hàng có thể tương quan. Phải phản ánh PSU/cụm và cấu trúc nhiều giai đoạn trong phương sai, ví dụ Taylor linearization hoặc replicate weights.
20. So sánh design weights với nonresponse-adjusted; so sánh calibration/raking với benchmark thay thế đáng tin; chạy trimming ở ngưỡng định trước và so sánh estimate/SE/CI/ESS. Có thể bổ sung kiểm tra theo tầng.

## Ghi nhớ

**Trọng số khảo sát thay đổi cách mỗi phản hồi đại diện cho tổng thể; nó không thay đổi câu trả lời mà người tham gia đã cung cấp.** Bắt đầu bằng estimand và thiết kế lấy mẫu, tính base weight từ nghịch đảo xác suất chọn, sau đó mới xem xét điều chỉnh không phản hồi và calibration theo benchmark đáng tin. Kiểm tra phân phối trọng số, ESS và độ nhạy với trimming. Quan trọng nhất, tính sai số chuẩn và khoảng tin cậy theo đúng thiết kế: phân tầng, cụm, FPC và replicate weights khi cần. Trong ví dụ tổng hợp, tỷ lệ chưa trọng số là **50,60%**, còn tỷ lệ tổng thể có trọng số là **59,60%**; CI thiết kế xấp xỉ sau weighting là **54,52%–64,68%**, nằm trên ngưỡng tham chiếu 50%. Kết luận này phụ thuộc vào khung tổng thể, giả định lấy mẫu và chất lượng benchmark; nó không chứng minh quan hệ nhân quả hoặc trải nghiệm tốt đồng đều giữa các nhóm. Hãy báo cáo cả phương pháp, khoảng tin cậy, phân tích theo tầng, độ nhạy và giới hạn trước khi đề xuất hành động.

