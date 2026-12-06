# Cỡ mẫu, kích thước hiệu ứng và ý nghĩa thực tế

Khi đánh giá một thay đổi phần mềm, ta có thể đo thời gian phản hồi trước và sau khi tối ưu, tỷ lệ lỗi giữa hai phiên bản, hoặc tỷ lệ người dùng hoàn thành một quy trình. Một kết quả có thể có ý nghĩa thống kê nhưng quá nhỏ để người dùng nhận thấy; ngược lại, một cải thiện đáng kể về mặt vận hành có thể chưa đạt ngưỡng ý nghĩa thống kê nếu dữ liệu quá ít hoặc quá biến động.

Ba khái niệm cần xem xét cùng nhau là **cỡ mẫu**, **kích thước hiệu ứng** và **ý nghĩa thực tế**. Cỡ mẫu cho biết có bao nhiêu đơn vị quan sát; kích thước hiệu ứng mô tả độ lớn của khác biệt hoặc mối liên hệ; ý nghĩa thực tế đánh giá liệu độ lớn đó có đủ quan trọng để thay đổi quyết định hay không. Chúng giúp thiết kế thí nghiệm, đọc kết quả A/B testing và tránh kết luận chỉ dựa vào một giá trị p.

## 1. Cỡ mẫu là gì?

**Cỡ mẫu** (sample size), thường ký hiệu \(n\), là số đơn vị được quan sát hoặc đưa vào phân tích. Đơn vị có thể là người dùng, yêu cầu HTTP, giao dịch, máy chủ, phiên chạy thuật toán hoặc một đối tượng khác tùy thiết kế nghiên cứu.

Ví dụ:

- Đo thời gian phản hồi của 500 yêu cầu: cỡ mẫu là 500 yêu cầu.
- So sánh hai giao diện với 1.000 người dùng mỗi nhóm: tổng cỡ mẫu là 2.000 người dùng, mỗi nhóm có \(n=1.000\).
- Chạy thuật toán ngẫu nhiên 200 lần: cỡ mẫu là 200 lần chạy nếu mỗi lần chạy là một đơn vị quan sát độc lập theo thiết kế.

Cần phân biệt **số dòng dữ liệu** với số đơn vị độc lập. Nếu một người dùng tạo ra 100 sự kiện, 100 sự kiện đó không nhất thiết tương đương 100 người dùng độc lập. Cấu trúc lặp hoặc phân cụm ảnh hưởng đến lượng thông tin thực sự của mẫu.

## 2. Vì sao cỡ mẫu quan trọng?

Khi các quan sát độc lập và có cùng phương sai hữu hạn \(\sigma^2\), phương sai của trung bình mẫu là:

\[
\operatorname{Var}(\overline X)=\frac{\sigma^2}{n}.
\]

Sai số chuẩn (standard error) của trung bình mẫu:

\[
\boxed{SE(\overline X)=\frac{\sigma}{\sqrt n}}.
\]

Do đó:

- Tăng cỡ mẫu làm sai số chuẩn giảm.
- Muốn sai số chuẩn giảm một nửa, thường cần tăng cỡ mẫu lên bốn lần.
- Tăng cỡ mẫu giúp ước lượng chính xác hơn khi thiết kế và mô hình phù hợp.

Tuy nhiên, mẫu lớn không tự sửa được sai lệch chọn mẫu, sai số đo lường, dữ liệu thiếu có hệ thống hoặc mô hình phân tích sai. Một triệu quan sát thiên lệch vẫn có thể dẫn đến kết luận thiên lệch.

## 3. Kích thước hiệu ứng

**Kích thước hiệu ứng** (effect size) mô tả độ lớn của khác biệt, tác động hoặc mối liên hệ mà nghiên cứu quan tâm. Nó trả lời câu hỏi “hiệu ứng lớn đến mức nào?”, trong khi kiểm định giả thuyết thường tập trung vào câu hỏi “dữ liệu có đủ bằng chứng chống lại giả thuyết không hiệu ứng hay không?”.

Có hai nhóm thước đo thường gặp:

1. **Thước đo theo đơn vị gốc:** chênh lệch 10 ms, giảm 2 điểm phần trăm tỷ lệ lỗi, tăng 5 giao dịch mỗi giây.
2. **Thước đo chuẩn hóa:** chia hiệu ứng cho một đại lượng biến thiên hoặc dùng một thước đo không phụ thuộc đơn vị, giúp so sánh giữa các thang đo.

Khi ra quyết định kỹ thuật, nên báo cáo cả độ lớn theo đơn vị gốc và thước đo chuẩn hóa phù hợp. Đơn vị gốc thường dễ diễn giải về mặt vận hành hơn.

### 3.1. Chênh lệch trung bình

Nếu nhóm thử nghiệm có trung bình \(\overline X_1\) và nhóm đối chứng có trung bình \(\overline X_0\), chênh lệch trung bình mẫu là:

\[
\boxed{\widehat\Delta=\overline X_1-\overline X_0}.
\]

Ví dụ, thời gian phản hồi trung bình giảm từ 200 ms xuống 190 ms:

\[
\widehat\Delta=190-200=-10\text{ ms}.
\]

Dấu âm biểu thị thời gian giảm. Có thể báo cáo cải thiện theo độ lớn là 10 ms, nhưng cần ghi rõ chiều so sánh và định nghĩa hiệu ứng để tránh nhầm dấu.

### 3.2. Cohen's \(d\)

Với hai nhóm độc lập có độ lệch chuẩn gần tương đương, kích thước hiệu ứng chuẩn hóa Cohen's \(d\) thường được tính:

\[
\boxed{d=\frac{\mu_1-\mu_0}{\sigma}},
\]

trong đó \(\sigma\) là độ lệch chuẩn chung hoặc độ lệch chuẩn gộp được ước lượng từ hai nhóm.

Với độ lệch chuẩn mẫu gộp:

\[
s_p=
\sqrt{
\frac{(n_1-1)s_1^2+(n_0-1)s_0^2}
{n_1+n_0-2}
}.
\]

Ước lượng Cohen's \(d\):

\[
\widehat d=\frac{\overline X_1-\overline X_0}{s_p}.
\]

Một số quy ước tham khảo thường dùng \(d\approx0.2\) là nhỏ, \(d\approx0.5\) là vừa và \(d\approx0.8\) là lớn. Đây chỉ là mốc mô tả chung, không phải tiêu chuẩn phổ quát. Trong một hệ thống có hàng triệu giao dịch, cải thiện rất nhỏ trên mỗi giao dịch có thể tạo ra lợi ích lớn; trong hệ thống an toàn, một thay đổi nhỏ về tỷ lệ lỗi nghiêm trọng có thể rất quan trọng.

### 3.3. Kích thước hiệu ứng cho tỷ lệ

Với hai tỷ lệ \(p_1,p_0\), hiệu ứng tuyệt đối là:

\[
\Delta_p=p_1-p_0.
\]

Hiệu ứng tương đối có thể được biểu diễn bằng tỷ số:

\[
RR=\frac{p_1}{p_0},
\]

hoặc mức giảm tương đối:

\[
\text{Relative reduction}
=\frac{p_0-p_1}{p_0}.
\]

Ví dụ, tỷ lệ lỗi giảm từ 4% xuống 3%:

- Chênh lệch tuyệt đối: giảm 1 điểm phần trăm.
- Mức giảm tương đối: \((4\%-3\%)/4\%=25\%\).

Hai cách mô tả đều đúng nhưng nhấn mạnh khía cạnh khác nhau. Cần tránh gọi giảm từ 4% xuống 3% là “giảm 1%” vì cách nói đó dễ nhầm giữa 1 điểm phần trăm và 1 phần trăm tương đối.

### 3.4. Một số thước đo khác

Tùy loại dữ liệu và câu hỏi, có thể dùng:

| Loại kết quả | Thước đo hiệu ứng thường gặp |
|---|---|
| Hai trung bình | Chênh lệch trung bình, Cohen's \(d\), Hedges' \(g\) |
| Hai tỷ lệ | Chênh lệch tỷ lệ, risk ratio, odds ratio |
| Hai biến liên tục | Hệ số tương quan \(r\) |
| Bảng phân loại | Cramér's \(V\), odds ratio |
| Thời gian đến sự kiện | Hazard ratio hoặc chênh lệch thời gian sống |

Không có một thước đo hiệu ứng phù hợp cho mọi dữ liệu. Cần chọn thước đo tương ứng với thiết kế và mục tiêu phân tích.

## 4. Ý nghĩa thống kê và ý nghĩa thực tế

**Ý nghĩa thống kê** (statistical significance) là kết luận theo một quy tắc kiểm định đã chọn, thường dựa trên mức ý nghĩa \(\alpha\) và giá trị p. Nếu \(p\text{-value}<\alpha\), ta bác bỏ giả thuyết không theo kiểm định đó.

**Ý nghĩa thực tế** (practical significance) hỏi hiệu ứng có đủ lớn để tạo ra khác biệt đáng quan tâm trong bối cảnh ứng dụng hay không.

Hai khái niệm không đồng nhất:

- Mẫu rất lớn có thể làm một hiệu ứng rất nhỏ trở nên có ý nghĩa thống kê.
- Mẫu nhỏ có thể không phát hiện được một hiệu ứng đáng kể về mặt vận hành.
- Giá trị p nhỏ không cho biết hiệu ứng lớn hay quan trọng.
- Giá trị p lớn không chứng minh hiệu ứng bằng 0.

Ví dụ, một thay đổi làm thời gian phản hồi giảm trung bình 0.2 ms trên hệ thống có độ biến thiên nhỏ và hàng triệu phép đo có thể cho \(p\text{-value}\) rất nhỏ. Nhưng nếu ngưỡng vận hành chỉ quan tâm cải thiện từ 5 ms trở lên, thay đổi đó có thể không có ý nghĩa thực tế.

## 5. Ngưỡng hiệu ứng có ý nghĩa thực tế

Trước khi thu thập dữ liệu, nên xác định **hiệu ứng nhỏ nhất đáng quan tâm** (minimum practically important effect, đôi khi gọi là minimum relevant effect). Ký hiệu độ lớn ngưỡng này là \(\Delta_{\min}\).

Ví dụ:

- Giảm thời gian phản hồi ít nhất 5 ms mới đủ bù chi phí triển khai.
- Giảm tỷ lệ lỗi ít nhất 0.5 điểm phần trăm mới đáng để thay đổi quy trình.
- Tăng tỷ lệ hoàn thành tác vụ ít nhất 2 điểm phần trăm mới cải thiện trải nghiệm đủ rõ.

Ngưỡng phải xuất phát từ yêu cầu sản phẩm, chi phí, rủi ro hoặc mục tiêu vận hành; không nên chọn sau khi đã xem kết quả chỉ để làm cho kết luận thuận lợi.

Một cách diễn giải hữu ích là xem khoảng tin cậy của hiệu ứng:

- Nếu toàn bộ khoảng tin cậy nằm ngoài vùng hiệu ứng không đáng kể theo hướng có lợi, dữ liệu hỗ trợ cả khác biệt và mức cải thiện thực tế.
- Nếu khoảng tin cậy chứa cả 0 và các hiệu ứng quan trọng, kết quả còn chưa chắc chắn.
- Nếu khoảng tin cậy rất hẹp và nằm hoàn toàn trong vùng hiệu ứng nhỏ hơn \(\Delta_{\min}\), có thể kết luận hiệu ứng nếu có cũng nhỏ hơn ngưỡng quan tâm theo mô hình.

## 6. Khoảng tin cậy và độ chính xác

Khoảng tin cậy (confidence interval, CI) cung cấp một dải giá trị tương thích với dữ liệu và phương pháp ước lượng ở mức tin cậy đã chọn.

Với trung bình mẫu từ dữ liệu độc lập, có phương sai hữu hạn và điều kiện xấp xỉ chuẩn phù hợp, khoảng tin cậy gần đúng mức \(1-\alpha\) là:

\[
\overline X\pm z_{1-\alpha/2}\frac{s}{\sqrt n}.
\]

Trong đó:

- \(\overline X\): trung bình mẫu.
- \(s\): độ lệch chuẩn mẫu.
- \(n\): cỡ mẫu.
- \(z_{1-\alpha/2}\): phân vị của chuẩn tắc.

Độ rộng khoảng tin cậy giảm theo \(1/\sqrt n\), nếu các yếu tố khác không đổi. Muốn giảm một nửa biên sai số, thường cần khoảng bốn lần số quan sát.

Với chênh lệch hai trung bình của hai nhóm độc lập, sai số chuẩn gần đúng là:

\[
SE(\overline X_1-\overline X_0)
=\sqrt{\frac{s_1^2}{n_1}+\frac{s_0^2}{n_0}}.
\]

Khoảng tin cậy gần đúng:

\[
(\overline X_1-\overline X_0)
\pm z_{1-\alpha/2}
SE(\overline X_1-\overline X_0).
\]

Khi mẫu nhỏ hoặc giả thiết phân phối không phù hợp, cần dùng phương pháp khoảng tin cậy khác, chẳng hạn phân phối \(t\), bootstrap hoặc phương pháp chuyên biệt theo dữ liệu.

## 7. Công suất kiểm định

**Công suất kiểm định** (statistical power) là xác suất bác bỏ giả thuyết không khi một hiệu ứng cụ thể thực sự tồn tại theo mô hình:

\[
\boxed{\text{Power}=1-\beta},
\]

trong đó \(\beta\) là xác suất sai lầm loại II (không bác bỏ giả thuyết không dù giả thuyết thay thế đúng).

Các yếu tố ảnh hưởng đến công suất:

- Cỡ mẫu \(n\): tăng cỡ mẫu thường làm công suất tăng.
- Kích thước hiệu ứng: hiệu ứng lớn dễ phát hiện hơn.
- Mức ý nghĩa \(\alpha\): tăng \(\alpha\) thường làm công suất tăng nhưng cũng tăng nguy cơ sai lầm loại I.
- Độ biến thiên: phương sai lớn làm hiệu ứng khó phát hiện hơn.
- Thiết kế và cách phân tích: ghép cặp, phân tầng hoặc đo lặp có thể thay đổi sai số chuẩn.

Trong thực hành, công suất 80% hoặc 90% thường được dùng làm mục tiêu thiết kế. Đây là lựa chọn quy ước theo bối cảnh, không phải bảo đảm rằng kết quả nghiên cứu chắc chắn đúng.

## 8. Tính cỡ mẫu cho hai trung bình độc lập

Giả sử thiết kế so sánh hai nhóm độc lập, có cùng cỡ mẫu, phương sai gần bằng nhau \(\sigma^2\), kiểm định hai phía với mức ý nghĩa \(\alpha\), công suất mục tiêu \(1-\beta\), và muốn phát hiện chênh lệch tối thiểu \(\Delta\).

Công thức xấp xỉ cỡ mẫu **mỗi nhóm**:

\[
\boxed{
n\approx
\frac{2\sigma^2\left(z_{1-\alpha/2}+z_{1-\beta}\right)^2}
{\Delta^2}
}
\]

Đây là xấp xỉ dựa trên chuẩn, dùng cho hai nhóm có phân bổ bằng nhau và phương sai chung gần đúng. Thiết kế thực tế có thể cần công thức điều chỉnh.

Nếu dùng kích thước hiệu ứng chuẩn hóa \(d=\Delta/\sigma\):

\[
\boxed{
n\approx
\frac{2\left(z_{1-\alpha/2}+z_{1-\beta}\right)^2}{d^2}
}.
\]

### 8.1. Ví dụ tính cỡ mẫu

Giả sử:

- Mức ý nghĩa hai phía: \(\alpha=0.05\), nên \(z_{1-\alpha/2}\approx1.96\).
- Công suất mục tiêu: 80%, nên \(z_{1-\beta}\approx0.84\).
- Kích thước hiệu ứng chuẩn hóa cần phát hiện: \(d=0.5\).

Khi đó:

\[
\begin{aligned}
n
&\approx\frac{2(1.96+0.84)^2}{0.5^2}\\
&=\frac{2(2.8)^2}{0.25}\\
&=\frac{15.68}{0.25}\\
&=62.72.
\end{aligned}
\]

Làm tròn lên, cần khoảng 63 đơn vị mỗi nhóm, tổng cộng 126 đơn vị. Đây là kết quả xấp xỉ để lập kế hoạch; phân tích chính thức nên dùng công cụ tính công suất phù hợp với kiểm định, phân phối và thiết kế cụ thể.

## 9. Tính cỡ mẫu cho một tỷ lệ

Nếu muốn ước lượng một tỷ lệ \(p\) với biên sai số tuyệt đối \(E\) ở mức tin cậy gần đúng \(1-\alpha\), công thức xấp xỉ:

\[
\boxed{
n\approx\frac{z_{1-\alpha/2}^2p(1-p)}{E^2}.
}
\]

Nếu chưa biết \(p\), chọn \(p=0.5\) cho cỡ mẫu bảo thủ vì \(p(1-p)\) đạt cực đại tại 0.5.

Ví dụ, muốn ước lượng tỷ lệ với mức tin cậy 95% và biên sai số 0.05:

\[
n\approx
\frac{1.96^2\cdot0.5\cdot0.5}{0.05^2}
\approx384.16.
\]

Làm tròn lên cần ít nhất khoảng 385 quan sát theo xấp xỉ này. Công thức giả định lấy mẫu phù hợp và quan sát độc lập; với quần thể hữu hạn hoặc thiết kế phân cụm, cần điều chỉnh.

## 10. Điều chỉnh cỡ mẫu trong thực tế

Cỡ mẫu tính từ công thức lý tưởng thường cần điều chỉnh theo thiết kế và chất lượng dữ liệu.

### 10.1. Dự phòng dữ liệu mất hoặc không hợp lệ

Nếu dự kiến tỷ lệ mất dữ liệu là \(r\), cỡ mẫu cần tuyển hoặc thu thập ban đầu:

\[
\boxed{n_{\text{planned}}=\frac{n_{\text{required}}}{1-r}}.
\]

Ví dụ, cần 126 đơn vị phân tích và dự kiến mất 10%:

\[
n_{\text{planned}}=\frac{126}{0.9}=140.
\]

### 10.2. Thiết kế phân cụm

Nếu các quan sát nằm trong cụm, ví dụ nhiều yêu cầu đến từ cùng một người dùng hoặc nhiều người dùng thuộc cùng một tổ chức, các quan sát trong một cụm có thể tương quan.

Với kích thước cụm trung bình \(m\) và hệ số tương quan nội cụm \(\rho\), hệ số thiết kế gần đúng:

\[
\boxed{DE=1+(m-1)\rho}.
\]

Cỡ mẫu cần thiết có thể được nhân với \(DE\) để bù cho lượng thông tin giảm:

\[
n_{\text{cluster}}\approx n_{\text{simple}}\cdot DE.
\]

Đây là công thức gần đúng cho thiết kế cụm đơn giản với kích thước cụm tương đối đồng đều. Thiết kế phức tạp cần phương pháp tính riêng.

### 10.3. Phân bổ không đều giữa các nhóm

Nếu hai nhóm có cỡ mẫu khác nhau, sai số chuẩn của chênh lệch trung bình là:

\[
SE=\sqrt{\frac{\sigma_1^2}{n_1}+\frac{\sigma_0^2}{n_0}}.
\]

Phân bổ bằng nhau thường hiệu quả khi chi phí và phương sai hai nhóm tương tự. Nếu một nhóm đắt hơn hoặc có phương sai khác biệt, phân bổ tối ưu có thể không bằng nhau.

### 10.4. Quần thể hữu hạn

Khi lấy mẫu ngẫu nhiên không hoàn lại từ quần thể hữu hạn có kích thước \(N\), tỷ lệ lấy mẫu lớn có thể làm sai số chuẩn nhỏ hơn so với mô hình quần thể rất lớn. Với ước lượng trung bình, hệ số hiệu chỉnh quần thể hữu hạn thường có dạng:

\[
\sqrt{\frac{N-n}{N-1}}.
\]

Chỉ dùng hệ số này khi cơ chế lấy mẫu và thiết kế phù hợp; không áp dụng máy móc cho dữ liệu luồng hoặc mẫu thuận tiện.

## 11. Ví dụ A/B testing: thống kê và thực tế

Một nhóm sản phẩm thử giao diện mới. Thời gian hoàn thành tác vụ trung bình:

| Nhóm | Số người dùng | Trung bình | Độ lệch chuẩn |
|---|---:|---:|---:|
| Đối chứng | 1.000 | 50 giây | 20 giây |
| Thử nghiệm | 1.000 | 48 giây | 20 giây |

Chênh lệch:

\[
\widehat\Delta=48-50=-2\text{ giây}.
\]

Độ lệch chuẩn gộp xấp xỉ 20 giây, nên:

\[
\widehat d=\frac{-2}{20}=-0.1.
\]

Hiệu ứng chuẩn hóa nhỏ. Nếu tổ chức xác định trước rằng cần giảm ít nhất 5 giây để đáng triển khai, mức giảm quan sát 2 giây chưa đạt ngưỡng thực tế đó.

Tuy nhiên, để kết luận đầy đủ cần xem khoảng tin cậy của chênh lệch, phương pháp phân tích và các chỉ số phụ. Không thể chỉ dựa vào \(d=-0.1\) để kết luận thay đổi không có giá trị; một cải thiện nhỏ có thể vẫn đáng kể nếu áp dụng cho lượng người dùng rất lớn hoặc không có chi phí triển khai đáng kể.

## 12. Đọc kết quả khi cỡ mẫu lớn hoặc nhỏ

### 12.1. Mẫu lớn và hiệu ứng nhỏ

Khi \(n\) rất lớn, sai số chuẩn có thể rất nhỏ. Một chênh lệch nhỏ có thể được ước lượng đủ chính xác để kiểm định bác bỏ giả thuyết không.

Điều đó không đồng nghĩa hiệu ứng quan trọng. Cần so sánh ước lượng và khoảng tin cậy với ngưỡng hiệu ứng thực tế đã xác định.

### 12.2. Mẫu nhỏ và hiệu ứng lớn

Một hiệu ứng lớn trong mẫu nhỏ có thể có khoảng tin cậy rộng. Kết quả có thể gợi ý một cải thiện đáng kể nhưng vẫn còn nhiều bất định về độ lớn thật.

Không nên xem “không có ý nghĩa thống kê” là bằng chứng rằng hai phương án tương đương. Muốn chứng minh tương đương hoặc không kém hơn, cần thiết kế kiểm định tương ứng và biên tương đương được xác định trước.

### 12.3. Khoảng tin cậy quan trọng hơn một ngưỡng đơn lẻ

Giá trị p chỉ tóm tắt mức độ tương thích của dữ liệu với giả thuyết không dưới mô hình kiểm định. Khoảng tin cậy giúp nhìn thấy:

- Hướng hiệu ứng.
- Độ lớn ước lượng.
- Mức độ bất định.
- Những giá trị hiệu ứng còn phù hợp với dữ liệu.

Nên báo cáo ước lượng hiệu ứng và khoảng tin cậy bên cạnh giá trị p, thay vì chỉ ghi “có ý nghĩa” hoặc “không có ý nghĩa”.

## 13. Những yếu tố làm sai lệch kế hoạch cỡ mẫu

Một phép tính cỡ mẫu chỉ đáng tin khi đầu vào và thiết kế phản ánh đúng nghiên cứu:

- **Ước lượng phương sai không phù hợp:** dùng dữ liệu thử nghiệm nhỏ có thể đánh giá thấp độ biến thiên.
- **Chọn hiệu ứng mục tiêu quá lớn:** dẫn đến cỡ mẫu thấp và công suất không đủ để phát hiện hiệu ứng nhỏ hơn nhưng vẫn quan trọng.
- **Nhiều chỉ số chính:** kiểm định nhiều giả thuyết làm tăng xác suất dương tính giả nếu không điều chỉnh.
- **Phân tích theo nhóm con:** chia dữ liệu sau khi thu thập làm mỗi nhóm nhỏ hơn dự kiến.
- **Quan sát phụ thuộc:** số dòng dữ liệu có thể lớn hơn nhiều số đơn vị độc lập.
- **Dừng thử nghiệm tùy ý:** xem kết quả liên tục rồi dừng ngay khi p nhỏ có thể làm sai mức lỗi loại I nếu không dùng thiết kế tuần tự phù hợp.
- **Thay đổi định nghĩa chỉ số:** thay đổi biến kết quả sau khi xem dữ liệu làm suy yếu diễn giải xác nhận.

Nên xác định trước kết quả chính, hiệu ứng tối thiểu đáng quan tâm, mức ý nghĩa, công suất, quy tắc dừng và cách xử lý dữ liệu thiếu.

## 14. Quy trình thiết kế nghiên cứu

Một quy trình thực tế:

1. **Xác định câu hỏi:** so sánh điều gì, trên đơn vị quan sát nào?
2. **Chọn chỉ số chính:** thời gian, tỷ lệ, số lỗi hay một đại lượng khác.
3. **Xác định hiệu ứng tối thiểu đáng quan tâm:** mức cải thiện nào đủ để thay đổi quyết định?
4. **Ước lượng độ biến thiên:** dùng dữ liệu lịch sử, nghiên cứu thí điểm hoặc giả định có căn cứ.
5. **Chọn mức ý nghĩa và công suất:** ví dụ \(\alpha=0.05\), power \(=0.8\), tùy chi phí sai lầm loại I và II.
6. **Tính cỡ mẫu:** dùng công thức hoặc công cụ phù hợp với thiết kế.
7. **Điều chỉnh thiết kế:** dữ liệu mất, phân cụm, phân bổ không đều, lấy mẫu hữu hạn.
8. **Đăng ký trước phân tích:** nêu rõ chỉ số chính, giả thuyết và quy tắc dừng.
9. **Báo cáo hiệu ứng và độ bất định:** ước lượng theo đơn vị gốc, kích thước chuẩn hóa nếu hữu ích, khoảng tin cậy và giá trị p.
10. **Đánh giá thực tế:** so sánh với ngưỡng sản phẩm, chi phí, rủi ro và quy mô triển khai.

## 15. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng mẫu càng lớn thì kết luận luôn đúng | Mẫu lớn không loại bỏ thiên lệch và sai số đo lường | Kiểm tra cách lấy mẫu và chất lượng dữ liệu |
| Nhầm ý nghĩa thống kê với ý nghĩa thực tế | Giá trị p không đo độ lớn hoặc giá trị kinh doanh | Báo cáo hiệu ứng theo đơn vị gốc và ngưỡng thực tế |
| Chỉ báo cáo giá trị p | Không cho biết độ lớn và độ bất định của hiệu ứng | Báo cáo ước lượng và khoảng tin cậy |
| Không xác định hiệu ứng mục tiêu trước | Có thể chọn ngưỡng sau khi nhìn dữ liệu | Đặt \(\Delta_{\min}\) trước khi thu thập |
| Tính cỡ mẫu bằng số dòng thay vì đơn vị độc lập | Dữ liệu lặp/phân cụm làm lượng thông tin thấp hơn | Xác định đơn vị phân tích và hệ số thiết kế |
| Quên dự phòng dữ liệu mất | Cỡ mẫu phân tích cuối cùng thấp hơn yêu cầu | Điều chỉnh theo tỷ lệ mất dự kiến |
| Dùng Cohen's \(d\) cho mọi loại dữ liệu | Thước đo không phù hợp với biến kết quả | Chọn effect size theo loại dữ liệu |
| Diễn giải không có ý nghĩa thống kê là không có hiệu ứng | Có thể do mẫu nhỏ hoặc độ bất định lớn | Xem khoảng tin cậy và công suất |
| Tăng cỡ mẫu sau khi xem p-value mà không có kế hoạch | Có thể làm sai mức lỗi của kiểm định | Dùng thiết kế tuần tự và quy tắc dừng hợp lệ |
| Bỏ qua chi phí và rủi ro triển khai | Hiệu ứng có ý nghĩa chưa chắc đáng triển khai | Đánh giá lợi ích ròng và ngưỡng vận hành |

## 16. Bài tập tự kiểm tra

**Câu 1.** Cỡ mẫu là gì? Vì sao số sự kiện ghi nhận không nhất thiết bằng số đơn vị độc lập?

**Câu 2.** Phân biệt kích thước hiệu ứng theo đơn vị gốc và kích thước hiệu ứng chuẩn hóa.

**Câu 3.** Hai nhóm có trung bình 100 và 94, độ lệch chuẩn gộp 20. Tính Cohen's \(d\).

**Câu 4.** Vì sao một hiệu ứng rất nhỏ có thể có ý nghĩa thống kê khi cỡ mẫu rất lớn?

**Câu 5.** Muốn giảm sai số chuẩn của trung bình mẫu xuống một nửa, cần thay đổi cỡ mẫu thế nào?

**Câu 6.** Với \(\alpha=0.05\), power 80% và \(d=0.5\), công thức xấp xỉ cho cỡ mẫu mỗi nhóm hai trung bình độc lập là gì?

**Câu 7.** Nếu cần 180 đơn vị phân tích và dự kiến mất 10%, cần thu thập ban đầu khoảng bao nhiêu đơn vị?

**Câu 8.** Một kết quả có \(p\text{-value}=0.001\) nhưng hiệu ứng nhỏ hơn nhiều so với ngưỡng vận hành. Có thể kết luận gì?

### Gợi ý đáp án

1. Là số đơn vị quan sát/phân tích. Nhiều sự kiện từ cùng một người dùng hoặc cụm có thể phụ thuộc, nên không mang lượng thông tin như các đơn vị độc lập.
2. Thước đo gốc giữ đơn vị như ms hoặc điểm phần trăm; thước đo chuẩn hóa chia cho độ biến thiên hoặc dùng tỷ số để không phụ thuộc đơn vị.
3. \(d=(94-100)/20=-0.3\); độ lớn là 0.3.
4. Vì sai số chuẩn giảm theo \(1/\sqrt n\), nên ngay cả hiệu ứng nhỏ cũng có thể được ước lượng đủ chính xác để bác bỏ giả thuyết không.
5. Tăng cỡ mẫu lên khoảng bốn lần.
6. \(n\approx2(1.96+0.84)^2/0.5^2\approx63\) mỗi nhóm theo xấp xỉ chuẩn.
7. \(n_{\text{planned}}=180/0.9=200\) đơn vị.
8. Có bằng chứng thống kê về khác biệt theo mô hình kiểm định, nhưng hiệu ứng có thể không có ý nghĩa thực tế; cần xem khoảng tin cậy, chi phí và ngưỡng vận hành.

## Kết luận

Cỡ mẫu quyết định độ chính xác và công suất của phân tích, còn kích thước hiệu ứng mô tả độ lớn của khác biệt hoặc mối liên hệ. Ý nghĩa thống kê không tự động đồng nghĩa với ý nghĩa thực tế: cần so sánh hiệu ứng và khoảng tin cậy với ngưỡng có giá trị trong bối cảnh ứng dụng. Thiết kế cỡ mẫu nên dựa trên hiệu ứng tối thiểu đáng quan tâm, độ biến thiên, mức ý nghĩa, công suất và cấu trúc lấy mẫu; sau đó điều chỉnh cho dữ liệu mất hoặc phân cụm. Trong đánh giá hệ thống và A/B testing, báo cáo đồng thời cỡ mẫu, hiệu ứng theo đơn vị gốc, thước đo chuẩn hóa phù hợp và khoảng tin cậy giúp quyết định minh bạch hơn.
