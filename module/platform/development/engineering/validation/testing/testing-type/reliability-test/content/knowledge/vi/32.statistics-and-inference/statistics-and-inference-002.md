# Phân bố thời gian đến lỗi và hàm độ tin cậy R(t)

## Mục tiêu

Kiểm thử độ tin cậy không chỉ ghi nhận một hệ thống có lỗi hay không. Nhóm cần biết thiết bị hoặc dịch vụ có thể hoạt động trong bao lâu trước khi xảy ra lỗi, xác suất còn hoạt động tại một thời điểm, nguy cơ lỗi thay đổi theo tuổi vận hành ra sao và mức độ chắc chắn của các ước lượng. Phân bố thời gian đến lỗi (time to failure, TTF) và hàm độ tin cậy \(R(t)\) cung cấp nền tảng định lượng để trả lời những câu hỏi đó.

Một phép thử chạy 100 thiết bị trong 500 giờ có thể ghi nhận một số thiết bị hỏng và số còn lại vẫn hoạt động khi kết thúc. Những thiết bị chưa hỏng không phải dữ liệu vô ích: chúng cho biết thiết bị đã sống ít nhất tới thời điểm dừng thử. Nếu chỉ tính thời gian của các thiết bị đã hỏng, ước lượng độ tin cậy sẽ bị lệch. Phân tích thời gian sống (survival analysis) xử lý cả quan sát có lỗi và quan sát bị kiểm duyệt, giúp sử dụng đúng thông tin thu được từ thử nghiệm.

Bài học này thuộc chương **Thống kê và suy luận** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách định nghĩa thời gian đến lỗi, đọc hàm \(R(t)\), phân biệt phân bố xác suất và hazard, lựa chọn mô hình như exponential và Weibull, xử lý dữ liệu kiểm duyệt, ước lượng độ tin cậy cùng khoảng tin cậy và áp dụng kết quả vào SLI/SLO, thời gian nhiệm vụ, kế hoạch chạy dài hạn và quyết định vận hành.

## 1. Định nghĩa thời gian đến lỗi (TTF)

Thời gian đến lỗi là khoảng thời gian từ một mốc bắt đầu được xác định đến khi đối tượng gặp sự kiện lỗi theo tiêu chí đã định. Đối tượng có thể là một thiết bị, instance, thành phần phần mềm, phiên làm việc, giao dịch hoặc một hệ thống hoàn chỉnh.

Trước khi đo TTF, cần chốt ba điều:

1. **Đơn vị phân tích:** đang theo dõi một thiết bị, một instance, một request, một phiên hay một cụm?
2. **Mốc bắt đầu:** từ khi cấp nguồn, khởi động process, đưa vào phục vụ, bắt đầu tải hay bắt đầu một mission?
3. **Định nghĩa lỗi:** điều kiện nào được tính là failure, thời điểm nào được ghi nhận và nguồn nào xác nhận?

Ví dụ, với một database node, mốc bắt đầu có thể là thời điểm node được đưa vào trạng thái phục vụ sau startup. Failure có thể là node mất khả năng commit giao dịch hợp lệ trong một khoảng xác nhận, chứ không phải mọi lần health check thất bại đơn lẻ. Với API, đối tượng phân tích có thể là request và thời gian đến lỗi là thời gian từ lúc gửi tới khi request thất bại hoặc vượt deadline. Hai định nghĩa này trả lời các câu hỏi độ tin cậy khác nhau.

### TTF, thời gian hoạt động và thời gian sửa chữa

Cần phân biệt:
- **Time to failure (TTF):** thời gian từ khi bắt đầu quan sát tới lỗi đầu tiên của đối tượng trong mission.
- **Uptime:** tổng thời gian đối tượng ở trạng thái hoạt động theo định nghĩa.
- **Downtime:** khoảng thời gian không thể cung cấp chức năng yêu cầu.
- **Time to repair (TTR):** thời gian sửa chữa hoặc khôi phục sau khi lỗi xảy ra.
- **Time between failures (TBF):** khoảng thời gian giữa các lỗi liên tiếp của một hệ thống có thể sửa chữa.
- **Mean time to failure (MTTF):** kỳ vọng thời gian tới lỗi của đối tượng không sửa chữa trong mission hoặc trước lỗi đầu tiên.
- **Mean time between failures (MTBF):** số đo trung bình giữa các lần lỗi của hệ thống có thể sửa chữa, theo quy ước đo và phạm vi đã nêu.

MTTF và MTBF không thể thay thế nhau tùy tiện. Một ổ đĩa được dùng tới khi hỏng rồi thay mới có thể phân tích TTF/MTTF. Một dịch vụ được sửa và tiếp tục vận hành có thể cần mô hình thời gian giữa các lỗi, tốc độ lỗi và quá trình phục hồi. Phải nêu rõ hệ thống có được sửa chữa trong thời gian quan sát hay không.

## 2. Hàm độ tin cậy \(R(t)\)

Hàm độ tin cậy mô tả xác suất một đối tượng vẫn thực hiện chức năng yêu cầu mà không gặp lỗi tới thời điểm \(t\), dưới điều kiện vận hành đã xác định.

\[
R(t) = P(T > t)
\]

Trong đó:
- \(T\) là biến ngẫu nhiên biểu diễn thời gian đến lỗi.
- \(t\) là thời gian kể từ mốc bắt đầu.
- \(R(t)\) là xác suất đối tượng sống sót qua thời điểm \(t\), tức chưa gặp failure theo định nghĩa.

Nếu \(F(t)\) là hàm phân phối tích lũy của thời gian đến lỗi:

\[
F(t) = P(T \leq t)
\]

thì:

\[
R(t) = 1 - F(t)
\]

\(F(t)\) tăng hoặc giữ nguyên theo thời gian; \(R(t)\) giảm hoặc giữ nguyên. Với mô hình liên tục không có khối xác suất tại đúng thời điểm \(t\), cách viết \(P(T>t)\) và \(1-F(t)\) nhất quán theo định nghĩa CDF thông dụng.

### Diễn giải xác suất

Giả sử \(R(1000)=0{,}97\). Điều đó có nghĩa là trong quần thể đối tượng tương đương, dưới cùng điều kiện và định nghĩa failure, xác suất một đối tượng hoạt động không lỗi quá 1000 giờ là 97%.

Nó không có nghĩa:
- Mỗi thiết bị chắc chắn chạy đúng 1000 giờ.
- Một thiết bị đã sống 900 giờ chỉ còn 100 giờ trước khi hỏng.
- Hệ thống có availability 97%.
- Tỷ lệ request thành công trong production bằng 97%.
- Kết quả áp dụng cho cấu hình hoặc workload khác.

\(R(t)\) là xác suất theo một quần thể và điều kiện xác định. Đối tượng cụ thể có thể hỏng sớm hoặc sống lâu hơn nhiều.

### Các thuộc tính cơ bản

Với thời gian đến lỗi không âm:
- \(R(0)\) thường bằng 1 nếu đối tượng bắt đầu ở trạng thái tốt và không có xác suất lỗi tức thời.
- \(R(t)\) không tăng theo thời gian.
- \(R(t)\) nằm trong khoảng từ 0 đến 1.
- Khi \(t\) tiến tới vô hạn, \(R(t)\) tiến về xác suất đối tượng không bao giờ lỗi; với nhiều mô hình tuổi thọ hữu hạn, giới hạn này bằng 0.

Nếu đối tượng đã có lỗi tiềm ẩn ngay khi bắt đầu, hoặc mốc bắt đầu không phải trạng thái tốt, cần điều chỉnh định nghĩa và không mặc định \(R(0)=1\).

## 3. Liên hệ giữa CDF, mật độ xác suất và hàm độ tin cậy

Ba hàm thường dùng trong phân tích thời gian đến lỗi:

- **CDF \(F(t)\):** xác suất failure đã xảy ra trước hoặc tại \(t\).
- **PDF \(f(t)\):** mật độ xác suất của thời gian đến lỗi tại vùng quanh \(t\), với biến liên tục.
- **Reliability \(R(t)\):** xác suất chưa có failure tới \(t\).

Với phân bố liên tục:

\[
f(t) = \frac{dF(t)}{dt}
\]

và:

\[
R(t) = 1 - F(t)
\]

Do đó:

\[
f(t) = -\frac{dR(t)}{dt}
\]

PDF không phải xác suất tại đúng một thời điểm; xác suất lỗi trong một khoảng nhỏ \([t,t+\Delta t]\) được xấp xỉ bởi \(f(t)\Delta t\) khi khoảng đủ nhỏ và mật độ biến thiên ít.

### Đọc đồ thị

- Đồ thị \(F(t)\) cho biết tỷ lệ tích lũy đã lỗi.
- Đồ thị \(R(t)\) cho biết tỷ lệ còn hoạt động theo xác suất.
- Đồ thị \(f(t)\) cho biết mật độ thời điểm xảy ra lỗi, nhưng không tự chuẩn hóa theo số đối tượng còn sống ở thời điểm đó.

Một đỉnh lớn trong PDF có thể chỉ ra vùng thời gian nhiều lỗi xuất hiện. Tuy nhiên, để biết nguy cơ lỗi tức thời của các đối tượng còn sống, cần xem hazard function.

### Ví dụ đơn giản

Nếu \(F(500)=0{,}08\), thì:

\[
R(500)=1-0{,}08=0{,}92
\]

Theo mô hình và điều kiện đã dùng, 92% đối tượng được kỳ vọng chưa gặp lỗi tới 500 giờ. Nếu mẫu nhỏ hoặc dữ liệu bị kiểm duyệt nhiều, cần báo cả khoảng tin cậy; không nên trình bày 0,92 như một con số chính xác tuyệt đối.

## 4. Hàm nguy cơ lỗi (hazard function)

Hazard \(h(t)\) mô tả tốc độ xảy ra failure tức thời tại thời điểm \(t\), với điều kiện đối tượng vẫn chưa lỗi ngay trước thời điểm đó.

Với phân bố liên tục:

\[
h(t) = \frac{f(t)}{R(t)}
\]

Hazard có đơn vị nghịch đảo thời gian, ví dụ lỗi trên giờ. Nó không phải xác suất lỗi trong toàn bộ tương lai. Với khoảng thời gian rất nhỏ \(\Delta t\), xác suất lỗi có điều kiện trong khoảng đó được xấp xỉ \(h(t)\Delta t\).

### Phân biệt hazard và xác suất lỗi tích lũy

- \(F(t)\) trả lời: xác suất lỗi đã xảy ra tới thời điểm \(t\) là bao nhiêu?
- \(R(t)\) trả lời: xác suất chưa lỗi tới \(t\) là bao nhiêu?
- \(h(t)\) trả lời: trong số đối tượng còn sống tại \(t\), tốc độ xảy ra lỗi tức thời đang ở mức nào?

Hazard có thể tăng trong khi \(R(t)\) vẫn giảm từ từ. Một quần thể còn ít đối tượng sống sót có thể có hazard cao nhưng số lỗi quan sát trong một khoảng ngắn không nhất thiết lớn vì risk set đã nhỏ.

### Hazard tích lũy

Cumulative hazard \(H(t)\) là tích phân hazard theo thời gian:

\[
H(t) = \int_0^t h(u)\,du
\]

Với phân bố liên tục và điều kiện chuẩn hóa phù hợp:

\[
R(t) = \exp[-H(t)]
\]

Công thức này cho thấy reliability giảm theo hazard tích lũy. Hazard không đổi tạo ra cumulative hazard tăng tuyến tính; hazard tăng theo tuổi làm reliability giảm nhanh hơn ở giai đoạn sau.

## 5. Mô hình exponential và hazard không đổi

Phân bố exponential thường được dùng làm mô hình cơ sở khi giả định hazard không đổi theo thời gian.

Với tham số tốc độ lỗi \(\lambda > 0\):

\[
f(t) = \lambda e^{-\lambda t}, \quad t \geq 0
\]

\[
F(t) = 1-e^{-\lambda t}
\]

\[
R(t) = e^{-\lambda t}
\]

\[
h(t)=\lambda
\]

MTTF của phân bố exponential:

\[
MTTF = \frac{1}{\lambda}
\]

### Ví dụ tính reliability

Giả sử mô hình có \(\lambda=0{,}0002\) lỗi/giờ. Reliability tại 1000 giờ là:

\[
R(1000)=e^{-0{,}0002 \times 1000}=e^{-0{,}2}\approx 0{,}819
\]

Theo mô hình, khoảng 81,9% đối tượng tương đương được kỳ vọng chưa lỗi tới 1000 giờ.

Nếu mission time là 500 giờ:

\[
R(500)=e^{-0{,}1}\approx 0{,}905
\]

Các kết quả chỉ hợp lệ khi giả định exponential và điều kiện thử phù hợp. Không nên chọn exponential chỉ vì công thức đơn giản.

### Tính không nhớ (memoryless)

Phân bố exponential có tính chất không nhớ:

\[
P(T>s+t \mid T>s)=P(T>t)
\]

Trong mô hình này, một đối tượng đã sống tới \(s\) không có xác suất sống thêm \(t\) thấp hơn chỉ vì nó đã cũ. Đây là giả định mạnh. Nó có thể phù hợp với một số cơ chế lỗi ngẫu nhiên trong giai đoạn vận hành ổn định, nhưng không phù hợp khi wear-out, lão hóa, tích lũy tài nguyên hoặc lỗi do tuổi vận hành làm hazard thay đổi.

### Khi exponential không phù hợp

- Tỷ lệ lỗi tăng theo thời gian do hao mòn hoặc tích lũy.
- Tỷ lệ lỗi cao lúc khởi động rồi giảm sau burn-in.
- Có nhiều nhóm đối tượng với hazard khác nhau.
- Workload hoặc môi trường thay đổi đáng kể theo tuổi.
- Có phụ thuộc, thay đổi cấu hình hoặc bảo trì trong thời gian đo.

Kiểm tra hazard và residuals của mô hình, so sánh với dữ liệu thực tế và cân nhắc mô hình khác nếu giả định không được hỗ trợ.

## 6. Mô hình Weibull và hình dạng hazard

Phân bố Weibull linh hoạt hơn exponential vì có tham số hình dạng \(\beta\) và tham số tỷ lệ \(\eta\).

Với \(\beta>0\), \(\eta>0\):

\[
F(t)=1-\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
R(t)=\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
f(t)=\frac{\beta}{\eta}\left(\frac{t}{\eta}\right)^{\beta-1}
\exp\left[-\left(\frac{t}{\eta}\right)^\beta\right]
\]

\[
h(t)=\frac{\beta}{\eta}\left(\frac{t}{\eta}\right)^{\beta-1}
\]

### Diễn giải tham số hình dạng

- \(\beta < 1\): hazard giảm theo thời gian. Có thể xuất hiện khi lỗi sớm chiếm ưu thế, các đối tượng yếu hỏng trước hoặc giai đoạn burn-in loại bỏ lỗi ban đầu.
- \(\beta = 1\): hazard không đổi; Weibull trở thành exponential với \(\lambda=1/\eta\).
- \(\beta > 1\): hazard tăng theo thời gian. Có thể phù hợp với hao mòn, lão hóa hoặc tích lũy hư hại.

Tham số \(\eta\) là characteristic life: tại \(t=\eta\), \(F(\eta)=1-e^{-1}\approx 0{,}632\), nghĩa là mô hình dự đoán khoảng 63,2% đối tượng đã lỗi và \(R(\eta)\approx 36,8\%\) còn sống.

### Ví dụ Weibull

Giả sử \(\beta=2\), \(\eta=1000\) giờ. Reliability tại 500 giờ:

\[
R(500)=\exp[-(500/1000)^2]
=\exp(-0{,}25)\approx 0{,}779
\]

Hazard tăng theo thời gian vì \(\beta>1\). Nếu nhóm dùng exponential để ngoại suy trong trường hợp này, mô hình có thể đánh giá sai nguy cơ ở các mission dài.

### MTTF của Weibull

Với phân bố Weibull hai tham số:

\[
MTTF=\eta\,\Gamma\left(1+\frac{1}{\beta}\right)
\]

Trong đó \(\Gamma\) là hàm Gamma. Công thức này cho thấy MTTF phụ thuộc cả scale và shape. Không thể đọc MTTF chỉ từ \(\eta\), trừ các trường hợp đặc biệt hoặc khi đã biết \(\beta\).

## 7. Một số phân bố thời gian đến lỗi khác

Không phải mọi cơ chế lỗi đều phù hợp với exponential hoặc Weibull.

### Lognormal

Nếu logarit của thời gian đến lỗi gần phân bố chuẩn, TTF có thể được mô hình hóa bằng lognormal. Phân bố này thường lệch phải, có thể phù hợp với quá trình chịu ảnh hưởng tích lũy của nhiều yếu tố nhân hoặc thời gian sửa chữa/hoàn tất một số loại công việc. Cần dựa vào cơ chế và dữ liệu để chọn, không chỉ dựa vào đồ thị có vẻ giống.

### Gamma

Gamma có thể mô tả thời gian chờ cho nhiều giai đoạn hoặc sự kiện tích lũy trong một số mô hình. Hazard có thể thay đổi theo thời gian tùy tham số.

### Normal

Phân bố chuẩn có thể dùng trong một số phép đo liên tục quanh trung bình, nhưng TTF không âm. Nếu mô hình chuẩn gán xác suất đáng kể cho thời gian âm hoặc mô tả tail kém, nó không phù hợp để mô hình hóa tuổi thọ.

### Empirical/non-parametric

Khi chưa có cơ sở chọn một phân bố tham số, có thể dùng ước lượng phi tham số như Kaplan–Meier để mô tả reliability từ dữ liệu quan sát, bao gồm right-censored observations dưới giả định kiểm duyệt phù hợp.

### Chọn mô hình theo cơ chế lỗi

Hãy bắt đầu từ câu hỏi kỹ thuật:
- Lỗi sớm do lỗi lắp đặt hoặc khởi tạo?
- Lỗi ngẫu nhiên do biến cố độc lập?
- Lỗi tăng theo tuổi hoặc số chu kỳ?
- Lỗi do một thành phần chung?
- Lỗi do thay đổi workload hoặc phiên bản?

Một phân bố có thể khớp dữ liệu nhưng không có ý nghĩa nếu cơ chế lỗi không tương thích. Cần kiểm tra goodness-of-fit, khoảng tin cậy, residuals và tính ổn định qua các nhóm điều kiện.

## 8. Dữ liệu thời gian sống và kiểm duyệt (censoring)

Trong thử nghiệm độ tin cậy, không phải mọi đối tượng đều hỏng trước khi kết thúc. Một số vẫn hoạt động khi bài thử dừng; một số bị rút khỏi thử nghiệm vì nguyên nhân ngoài phạm vi. Đây là dữ liệu kiểm duyệt, không phải quan sát failure.

### Right censoring

Right censoring xảy ra khi biết đối tượng đã hoạt động ít nhất tới thời điểm \(c\), nhưng không biết thời điểm failure thực sự vì nó xảy ra sau khi quan sát kết thúc hoặc chưa xảy ra.

Ví dụ:
- Bài soak test kết thúc sau 1000 giờ, thiết bị vẫn hoạt động.
- Một instance được thay thế vì kết thúc chiến dịch thử trước khi hỏng.
- Một thiết bị mất liên lạc ở giờ 700 vì hệ thống ghi nhận bị gián đoạn, nhưng không biết nó đã hỏng hay chưa.

Với right censoring tại \(c\), ta biết \(T>c\) theo nghĩa đối tượng còn sống tới thời điểm đó, nếu việc dừng quan sát không phải do failure. Không được ghi TTF bằng \(c\) như thể đối tượng đã hỏng.

### Các loại kiểm duyệt khác

- **Left censoring:** failure đã xảy ra trước thời điểm bắt đầu quan sát nhưng chỉ biết nó nằm trước một mốc.
- **Interval censoring:** chỉ biết failure xảy ra trong một khoảng giữa hai lần kiểm tra.
- **Administrative censoring:** kết thúc quan sát theo lịch thử nghiệm, trong khi đối tượng vẫn còn hoạt động.
- **Competing event:** một sự kiện khác khiến không thể tiếp tục quan sát failure mục tiêu, ví dụ đối tượng bị rút khỏi thử nghiệm do nguyên nhân khác. Cần phân biệt với censoring thông thường vì cơ chế rút có thể liên quan tới nguy cơ lỗi.

### Vì sao censoring quan trọng?

Nếu chỉ giữ các đối tượng đã hỏng và bỏ các đối tượng còn sống, mẫu sẽ thiên về các đối tượng hỏng sớm. Tỷ lệ lỗi và thời gian sống ước lượng có thể bị sai lệch. Phương pháp phân tích survival sử dụng cả thời gian quan sát của đối tượng bị kiểm duyệt mà không giả vờ rằng họ đã hỏng.

Giả định quan trọng thường là censoring không thông tin (non-informative censoring): sau khi xét các biến liên quan trong mô hình, lý do kết thúc quan sát không phụ thuộc vào thời gian failure chưa quan sát. Nếu thiết bị bị rút khỏi test vì có dấu hiệu sắp hỏng, giả định này có thể không đúng. Cần ghi lý do kiểm duyệt và đánh giá ảnh hưởng.

## 9. Chuẩn bị dữ liệu TTF đúng cách

Mỗi đối tượng nên có một bản ghi đủ để tái tạo thời gian và trạng thái quan sát.

| Trường | Ý nghĩa |
|---|---|
| unit_id | ID duy nhất của đối tượng |
| start_time | Mốc bắt đầu quan sát |
| end_time | Mốc failure hoặc kết thúc quan sát |
| duration | Thời gian từ start tới end |
| event | 1 nếu failure mục tiêu đã xảy ra; 0 nếu bị kiểm duyệt |
| failure_type | Loại lỗi theo taxonomy |
| environment | Môi trường, zone, region hoặc cấu hình |
| version | Build, firmware hoặc phiên bản dependency |
| workload | Profile tải và mức sử dụng |
| censor_reason | Lý do dừng quan sát khi event=0 |
| evidence_id | Tham chiếu log, trace, alert hoặc biên bản xác nhận |

Ví dụ bảng rút gọn:

| Unit | Duration (giờ) | Event | Diễn giải |
|---|---:|---:|---|
| A | 120 | 1 | Lỗi được xác nhận ở giờ 120 |
| B | 250 | 0 | Kết thúc test, vẫn hoạt động |
| C | 180 | 1 | Lỗi được xác nhận ở giờ 180 |
| D | 250 | 0 | Rút khỏi test theo lịch |
| E | 90 | 1 | Lỗi được xác nhận ở giờ 90 |

B và D là quan sát right-censored. Chúng đóng góp thông tin rằng đối tượng sống ít nhất tới thời điểm 250 giờ. Chúng không được tính là failure ở giờ 250.

### Định nghĩa failure nhất quán

Cần có quy tắc xác nhận failure:
- Một lần health check fail có đủ để tính lỗi không?
- Cần bao nhiêu lần liên tiếp hoặc bao lâu?
- Có phân biệt transient error và service failure không?
- Lỗi dữ liệu được tính ngay khi invariant bị vi phạm hay sau khi xác nhận?
- Một instance restart có phải failure nếu traffic vẫn được phục vụ?
- Một request timeout là failure của request, instance hay toàn dịch vụ?

Đơn vị phân tích và event definition phải khớp. Nếu một hệ thống có nhiều request, mỗi request là một quan sát độc lập chỉ khi giả định độc lập hợp lý. Không coi hàng triệu request từ cùng một instance là hàng triệu thiết bị độc lập để ước lượng reliability của instance.

### Đơn vị thời gian và đồng hồ

Chọn giờ, ngày, số chu kỳ hoặc số request làm trục thời gian phù hợp với cơ chế lỗi. Với phần mềm, số request hoặc số lần xử lý có thể phản ánh exposure tốt hơn thời gian lịch nếu workload thay đổi mạnh. Ghi timezone, đồng hồ nguồn, thời điểm bắt đầu/kết thúc và cách xử lý timestamp thiếu.

## 10. Ước lượng phi tham số bằng Kaplan–Meier

Kaplan–Meier (KM) là ước lượng survival function phổ biến cho dữ liệu có right censoring. Nó ước lượng xác suất sống sót bằng cách nhân các tỷ lệ sống qua từng thời điểm có failure.

Tại thời điểm failure thứ \(i\):
- \(n_i\) là số đối tượng còn trong risk set ngay trước thời điểm đó.
- \(d_i\) là số failure xảy ra tại thời điểm đó.

Ước lượng Kaplan–Meier:

\[
\hat R(t)=\prod_{t_i\leq t}\left(1-\frac{d_i}{n_i}\right)
\]

Đối tượng bị censor được giữ trong risk set cho tới thời điểm censor, sau đó được loại khỏi các thời điểm tiếp theo. Censoring không làm reliability giảm tại chính thời điểm censor vì không có failure được quan sát.

### Ví dụ tính từng bước

Giả sử có 5 đối tượng, thời gian quan sát như bảng:

| Thời điểm | Sự kiện | Risk set trước sự kiện | Cách cập nhật |
|---:|---|---:|---|
| 90 | 1 failure | 5 | Nhân \(1-1/5=0{,}8\) |
| 120 | 1 failure | 4 | Nhân \(1-1/4=0{,}75\) |
| 180 | 1 failure | 3 | Nhân \(1-1/3\approx0{,}667\) |
| 250 | 2 censor | 2 trước thời điểm censor | Không làm \(\hat R\) giảm |

Sau failure ở 90 giờ:

\[
\hat R(90)=0{,}8
\]

Sau failure ở 120 giờ:

\[
\hat R(120)=0{,}8\times0{,}75=0{,}6
\]

Sau failure ở 180 giờ:

\[
\hat R(180)=0{,}6\times\frac{2}{3}=0{,}4
\]

Đến 250 giờ, hai đối tượng còn lại được censor. Ước lượng KM không giảm thêm tại thời điểm censor. Kết quả này phản ánh xác suất sống sót ước lượng trong mẫu, nhưng mẫu rất nhỏ nên bất định lớn. Không nên dùng ví dụ 5 đối tượng để đưa ra kết luận vận hành.

### Điểm mạnh và giới hạn

Ưu điểm:
- Không cần giả định một phân bố cụ thể như exponential hoặc Weibull.
- Xử lý được right censoring.
- Tạo đường survival stepwise dễ diễn giải.
- Cho phép so sánh nhóm nếu thiết kế và giả định phù hợp.

Giới hạn:
- Cần đủ đối tượng và đủ failure để ước lượng ổn định.
- Ở phần đuôi, risk set nhỏ nên độ bất định lớn.
- Không tự điều chỉnh cho nhiều yếu tố giải thích.
- Giả định censoring không thông tin cần được xem xét.
- Dữ liệu có nhiều loại failure hoặc competing risks cần phân tích phù hợp hơn.

### Median survival

Median survival là thời điểm mà ước lượng survival giảm tới 0,5 hoặc thấp hơn. Nếu đường KM không xuống tới 0,5 trong thời gian quan sát, median chưa đạt được và nên báo là chưa ước lượng được trong cửa sổ thử, không ngoại suy tùy tiện.

## 11. Khoảng tin cậy và độ bất định của \(R(t)\)

Ước lượng điểm \(\hat R(t)\) không cho biết mức độ chắc chắn. Với mẫu nhỏ hoặc nhiều censoring, cùng một giá trị ước lượng có thể đi kèm khoảng tin cậy rộng.

Với Kaplan–Meier, phương sai thường được ước lượng bằng công thức Greenwood:

\[
\widehat{\mathrm{Var}}[\hat R(t)]
=
\hat R(t)^2
\sum_{t_i\leq t}
\frac{d_i}{n_i(n_i-d_i)}
\]

Từ phương sai có thể xây dựng khoảng tin cậy bằng các phép biến đổi phù hợp, chẳng hạn log-log, để giữ giới hạn trong khoảng 0 đến 1. Phương pháp cụ thể nên do thư viện thống kê đáng tin cậy triển khai; cần ghi mức tin cậy và phương pháp sử dụng.

### Vì sao khoảng tin cậy quan trọng?

Giả sử hai thử nghiệm đều ước lượng \(R(500)=0{,}95\):
- Thử nghiệm A có nhiều đối tượng và khoảng tin cậy hẹp.
- Thử nghiệm B có ít đối tượng, nhiều đối tượng bị censor sớm và khoảng tin cậy rộng.

Hai kết quả không có cùng mức bằng chứng. Nếu quyết định yêu cầu reliability ít nhất 0,95, chỉ nhìn ước lượng điểm có thể dẫn tới quyết định quá lạc quan.

### Cận dưới tin cậy cho yêu cầu reliability

Một yêu cầu có thể được diễn đạt: “Tại mission time \(t_m\), cận dưới khoảng tin cậy một phía của \(R(t_m)\) phải không thấp hơn mục tiêu \(R_{\min}\).”

Cách này đưa bất định vào quyết định. Cần xác định:
- Mission time \(t_m\).
- Mức tin cậy.
- Mục tiêu \(R_{\min}\).
- Cách xử lý censoring.
- Mô hình hoặc estimator.
- Điều kiện thử và mức đại diện của mẫu.

Không kết luận đạt chỉ vì \(\hat R(t_m)\) vượt mục tiêu nếu cận dưới tin cậy vẫn thấp hơn yêu cầu.

## 12. Ước lượng tham số và kiểm tra độ phù hợp mô hình

Mô hình tham số như exponential hoặc Weibull có thể giúp ước lượng reliability tại thời điểm xa hơn cửa sổ thử, nhưng kết quả phụ thuộc giả định phân bố.

### Ước lượng maximum likelihood

Với dữ liệu TTF không kiểm duyệt, có thể ước lượng tham số bằng maximum likelihood. Khi có right censoring, đóng góp likelihood của mỗi quan sát khác nhau:
- Nếu failure xảy ra tại \(t\), đóng góp mật độ \(f(t)\).
- Nếu bị censor tại \(c\), đóng góp xác suất sống tới \(c\), tức \(R(c)\).

Likelihood tổng quát cho các quan sát độc lập có dạng:

\[
L(\theta)=\prod_i f(t_i;\theta)^{\delta_i}
R(t_i;\theta)^{1-\delta_i}
\]

Trong đó \(\delta_i=1\) nếu quan sát failure và \(\delta_i=0\) nếu bị censor. Tham số \(\theta\) được chọn để tối đa hóa likelihood. Công thức giả định cách lấy mẫu và censoring phù hợp; dữ liệu có phụ thuộc hoặc competing risks cần mô hình khác.

### Kiểm tra độ phù hợp

Không chọn mô hình chỉ vì đường cong nhìn có vẻ khớp. Kiểm tra:
- Probability plot hoặc survival plot.
- So sánh đường KM với đường mô hình.
- Residuals và pattern sai lệch.
- AIC/BIC hoặc tiêu chí phù hợp khi so sánh mô hình trên cùng dữ liệu.
- Khoảng tin cậy của tham số.
- Tính ổn định khi loại hoặc thêm nhóm dữ liệu.
- Kiến thức về cơ chế lỗi và điều kiện thử.

Mô hình có AIC thấp hơn không tự động có ý nghĩa vật lý hoặc áp dụng được cho môi trường khác. Cần kết hợp fit statistics với hiểu biết kỹ thuật.

### Tránh ngoại suy quá xa

Nếu thử nghiệm chỉ kéo dài 200 giờ nhưng cần dự báo reliability tại 10.000 giờ, kết quả có thể phụ thuộc mạnh vào giả định về tail và hazard. Cần báo rõ phần nào được quan sát trực tiếp và phần nào là ngoại suy từ mô hình. Tăng thời lượng, thêm mẫu, thử điều kiện phù hợp hoặc thu thập dữ liệu hiện trường có thể cần thiết.

## 13. Từ phân bố TTF tới MTTF và xác suất lỗi trong mission

MTTF là kỳ vọng thời gian đến lỗi. Với phân bố liên tục có thời gian không âm:

\[
MTTF = E[T] = \int_0^\infty R(t)\,dt
\]

Nếu chỉ quan sát tới thời gian hữu hạn và nhiều đối tượng bị censor, không thể tính MTTF đầy đủ bằng cách lấy trung bình các failure time đã thấy. Cách đó bỏ qua các đối tượng còn sống và thường đánh giá thấp tuổi thọ. Có thể ước lượng restricted mean survival time trong một cửa sổ hữu hạn nếu phù hợp.

### Xác suất lỗi trong mission

Với mission time \(t_m\), xác suất có ít nhất một failure của một đối tượng không sửa chữa trong mission là:

\[
P(T\leq t_m)=1-R(t_m)
\]

Nếu \(R(1000)=0{,}99\), xác suất failure trước hoặc tại 1000 giờ theo mô hình là 1%. Đây là xác suất theo đối tượng và điều kiện xác định, không phải tỷ lệ downtime.

### Reliability và availability

Reliability và availability là hai đại lượng khác nhau:
- Reliability \(R(t)\) thường đo xác suất hoạt động không lỗi trong một khoảng thời gian liên tục kể từ mốc bắt đầu.
- Availability đo xác suất hoặc tỷ lệ thời gian hệ thống sẵn sàng cung cấp chức năng tại một thời điểm/cửa sổ, có thể tính đến sửa chữa và phục hồi.

Một dịch vụ có thể gặp lỗi thường xuyên nhưng khôi phục rất nhanh, dẫn tới availability cao nhưng reliability trong mission thấp. Ngược lại, một thiết bị ít lỗi nhưng khi hỏng mất nhiều ngày để sửa có thể có availability thấp hơn mong đợi.

Không suy ra availability trực tiếp từ \(R(t)\) nếu không có mô hình repair/recovery và định nghĩa thời gian downtime.

## 14. Kết hợp reliability của các thành phần

Một hệ thống có nhiều thành phần có thể được mô hình hóa bằng reliability block diagram hoặc cấu trúc logic, nhưng cần nêu giả định độc lập và cách hệ thống hoạt động khi một thành phần lỗi.

### Hệ thống nối tiếp (series)

Nếu mọi thành phần đều phải hoạt động để hệ thống hoạt động và thời gian lỗi của các thành phần độc lập:

\[
R_{\mathrm{series}}(t)=\prod_{i=1}^{n}R_i(t)
\]

Ví dụ, một hành trình cần gateway, service và database; nếu bất kỳ thành phần bắt buộc nào lỗi thì hành trình lỗi, reliability của chuỗi thường thấp hơn reliability từng thành phần.

### Hệ thống song song (parallel)

Nếu hệ thống còn hoạt động khi ít nhất một trong các thành phần dự phòng hoạt động và các failure độc lập:

\[
R_{\mathrm{parallel}}(t)=1-\prod_{i=1}^{n}[1-R_i(t)]
\]

Công thức chỉ phù hợp khi cấu trúc dự phòng thực sự hoạt động và failure độc lập. Các thành phần dùng chung nguồn điện, network, control plane hoặc dữ liệu có thể tạo common-cause failure, làm reliability thực tế thấp hơn dự đoán.

### Ví dụ về common-cause failure

Hai replica database ở hai node khác nhau không tạo dự phòng đầy đủ nếu:
- Cùng một zone bị mất.
- Cùng một network fabric bị lỗi.
- Cùng một credential hết hạn.
- Cùng một lỗi cấu hình được rollout tới cả hai.
- Cùng một storage backend bị hỏng.

Khi đánh giá reliability hệ thống, không nhân các \(R_i(t)\) nếu giả định độc lập không hợp lý. Cần mô hình hóa dependency chung, failure domain và cơ chế failover.

## 15. Liên hệ phân bố TTF với kiểm thử độ tin cậy

Dữ liệu TTF có thể được thu từ nhiều loại kiểm thử, nhưng mỗi loại có ý nghĩa khác nhau.

### Soak/endurance test

Chạy workload lâu để phát hiện lỗi tích lũy, resource leak, suy giảm theo tuổi và lỗi định kỳ. Đơn vị thời gian có thể là giờ vận hành, số request hoặc số chu kỳ. Ghi rõ exposure để so sánh giữa các run.

### Fault injection

Một số thí nghiệm cố ý tạo lỗi để đo xác suất hoặc thời gian xảy ra sự kiện cụ thể. TTF trong fault injection không nhất thiết đại diện cho failure tự nhiên của production; nó phản ánh thời gian tới failure dưới điều kiện fault đã tạo.

### Failover và recovery

Có thể phân tích thời gian tới failure của hành trình, thời gian phát hiện, thời gian chuyển đổi và thời gian phục hồi. Những đại lượng này không nên gộp thành một TTF duy nhất nếu event và mốc bắt đầu khác nhau.

### Load/stress test

Tăng tải để xác định vùng mà failure probability hoặc error ratio tăng. Trục thời gian có thể không phải yếu tố chính; workload intensity và exposure cũng cần được đưa vào mô hình. Không dùng TTF ở một mức tải để kết luận cho tải khác.

### Cần phân tầng dữ liệu

Nếu gộp nhiều môi trường hoặc phiên bản, phân bố tổng có thể che khác biệt:
- Build/version.
- Instance type.
- Region/zone.
- Workload profile.
- Tenant hoặc loại request.
- Dependency version.
- Điều kiện nhiệt độ, nguồn điện hoặc network nếu là hệ thống vật lý.

So sánh các nhóm cùng điều kiện hoặc dùng mô hình có covariates. Không gộp dữ liệu chỉ để tăng số mẫu nếu nhóm không tương đương.

## 16. Ví dụ thực hành: ước lượng reliability từ một bài thử

Giả sử một nhóm thử 10 instance cùng cấu hình trong môi trường staging. Mỗi instance được theo dõi tới khi failure đầu tiên hoặc tới khi cửa sổ thử kết thúc ở 500 giờ.

| Instance | Thời gian quan sát (giờ) | Event |
|---|---:|---:|
| I-01 | 90 | 1 |
| I-02 | 140 | 1 |
| I-03 | 210 | 1 |
| I-04 | 260 | 0 |
| I-05 | 310 | 1 |
| I-06 | 350 | 0 |
| I-07 | 420 | 1 |
| I-08 | 500 | 0 |
| I-09 | 500 | 0 |
| I-10 | 500 | 0 |

Event bằng 1 nghĩa là failure mục tiêu đã được xác nhận. Event bằng 0 nghĩa là quan sát bị right-censored tại thời điểm đó.

### Diễn giải

- Có 5 failure quan sát được trong cửa sổ.
- Có 5 đối tượng còn sống khi bị censor.
- Không được gán failure time 500 giờ cho 5 đối tượng còn sống.
- Các đối tượng bị censor đóng góp thời gian sống đã quan sát.
- Reliability tại 500 giờ có thể được ước lượng bằng Kaplan–Meier; cần tính risk set tại từng thời điểm failure và báo khoảng tin cậy.

Nếu nhóm chỉ lấy trung bình 5 failure time (90, 140, 210, 310, 420), kết quả không phải MTTF không chệch cho toàn bộ quần thể. Nó bỏ qua 5 quan sát sống ít nhất tới 500 giờ.

### Quyết định theo mission time

Giả sử yêu cầu là xác suất instance không gặp failure trong mission 300 giờ phải đạt một mức mục tiêu. Nhóm cần:
1. Xác định failure event và điều kiện workload có đại diện.
2. Ước lượng \(\hat R(300)\) bằng phương pháp phù hợp.
3. Tính khoảng tin cậy hoặc cận dưới một phía.
4. So sánh cận dưới với mục tiêu.
5. Kiểm tra dữ liệu censoring và số đối tượng còn trong risk set tại 300 giờ.
6. Nêu giới hạn do chỉ có 10 instance và môi trường staging.

Nếu cận dưới thấp hơn mục tiêu hoặc khoảng tin cậy quá rộng, kết luận phù hợp là bằng chứng chưa đủ, không phải tự động khẳng định hệ thống không đạt hoặc đã đạt.

## 17. Các sai lầm thường gặp

**Coi thời điểm kết thúc test là thời điểm failure.** Đối tượng còn hoạt động khi test dừng là right-censored, không phải failure tại thời điểm đó.

**Chỉ phân tích các đối tượng đã hỏng.** Bỏ qua dữ liệu còn sống làm lệch ước lượng. Dùng phương pháp survival có hỗ trợ censoring.

**Nhầm \(R(t)\) với availability.** Reliability là xác suất không lỗi trong mission; availability có tính đến khả năng sửa và thời gian phục hồi.

**Nhầm hazard với xác suất lỗi tích lũy.** Hazard là tốc độ có điều kiện trên đối tượng còn sống; \(F(t)\) là xác suất lỗi tích lũy.

**Dùng exponential mặc định.** Hazard không đổi là giả định cần kiểm tra. Wear-out hoặc early failures có thể cần Weibull hay mô hình khác.

**Báo MTTF bằng trung bình failure time quan sát.** Khi có censoring, cách tính này bỏ qua đối tượng còn sống và có thể đánh giá thấp tuổi thọ.

**Ngoại suy xa khỏi cửa sổ thử.** Reliability tại mission dài có thể phụ thuộc mạnh vào dạng tail và mô hình. Ghi rõ phần ngoại suy và bất định.

**Gộp các nhóm không tương đương.** Phiên bản, zone hoặc workload khác nhau có thể có hazard khác. Phân tầng hoặc điều chỉnh mô hình.

**Bỏ qua khoảng tin cậy.** Ước lượng điểm không thể hiện độ chắc chắn. Báo số mẫu, risk set và cận tin cậy.

**Đếm request như các đối tượng độc lập.** Nhiều request trên cùng instance có thể phụ thuộc chung vào trạng thái instance. Chọn đơn vị phân tích phù hợp và xem xét clustering.

**Bỏ qua competing risks.** Đối tượng rời test vì một nguyên nhân khác có thể không phải censoring độc lập. Ghi lý do và chọn phương pháp phù hợp.

## 18. Checklist phân tích TTF và hàm \(R(t)\)

- [ ] Đơn vị phân tích và mốc bắt đầu được định nghĩa.
- [ ] Failure event có tiêu chí rõ và nguồn bằng chứng.
- [ ] Phân biệt TTF, TTR, TBF, MTTF và MTBF.
- [ ] Ghi đúng duration và event/censor indicator.
- [ ] Phân biệt right, left và interval censoring nếu có.
- [ ] Lý do censoring được ghi nhận và giả định non-informative censoring được xem xét.
- [ ] \(F(t)\), \(R(t)\), \(f(t)\) và \(h(t)\) được diễn giải đúng.
- [ ] Mô hình exponential/Weibull/lognormal hoặc estimator phi tham số được chọn có lý do.
- [ ] Kiểm tra fit, residuals và cơ chế lỗi trước khi ngoại suy.
- [ ] Kaplan–Meier được tính với risk set và censoring đúng.
- [ ] Báo khoảng tin cậy, số mẫu và mức độ bất định.
- [ ] Mission time và reliability target được nêu rõ.
- [ ] Không nhầm reliability với availability hoặc SLI request success.
- [ ] Hệ thống nhiều thành phần có giả định độc lập và common-cause failure rõ.
- [ ] Dữ liệu được phân tầng theo version, environment và workload khi cần.
- [ ] Giới hạn của thời lượng thử và phần ngoại suy được công khai.
- [ ] Kết luận dựa trên bằng chứng và cận tin cậy, không chỉ ước lượng điểm.

Phân bố thời gian đến lỗi và hàm độ tin cậy \(R(t)\) biến các quan sát lỗi trong thử nghiệm thành bằng chứng định lượng về khả năng hoạt động theo thời gian. Khi failure được định nghĩa nhất quán, dữ liệu kiểm duyệt được xử lý đúng, mô hình được chọn theo cơ chế lỗi và khoảng tin cậy được báo cùng ước lượng, nhóm có thể đánh giá reliability tại mission time, so sánh cấu hình và đưa ra quyết định kiểm thử có cơ sở.
