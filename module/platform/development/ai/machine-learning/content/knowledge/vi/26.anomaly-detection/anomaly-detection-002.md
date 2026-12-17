# Baseline bằng thống kê bền vững và quy tắc miền dữ liệu

Trong chương **Phát hiện bất thường** của học phần **AI_MACHINE_LEARNING**, một hệ thống anomaly detection cần xác định điều gì là hành vi thông thường trước khi có thể cảnh báo những quan sát khác biệt. Baseline là cách mô tả mức độ và phạm vi biến động được xem là bình thường trong một bối cảnh cụ thể. Baseline có thể được xây dựng từ thống kê của dữ liệu lịch sử, từ quy tắc nghiệp vụ, hoặc kết hợp cả hai.

Dữ liệu thực tế thường có phân phối lệch, ngoại lệ, mùa vụ, nhóm đối tượng khác nhau và cả lỗi ghi nhận. Mean và standard deviation có thể bị kéo mạnh bởi một vài giá trị cực lớn; một ngưỡng duy nhất cho mọi thời điểm hoặc mọi nhóm cũng dễ tạo cảnh báo sai. Vì vậy, bài học này tập trung vào **thống kê bền vững (robust statistics)** như median, MAD, IQR và quantile, đồng thời kết hợp quy tắc miền dữ liệu để xây dựng baseline có thể giải thích và vận hành.

Baseline không phải chân lý bất biến. Nó là mô hình tham chiếu được ước lượng từ một quần thể, cửa sổ thời gian, đơn vị đo và giả định cụ thể. Một điểm bị đánh dấu bất thường chỉ có nghĩa là nó lệch khỏi baseline hoặc vi phạm quy tắc đã chọn; cần kiểm tra ngữ cảnh trước khi kết luận đó là lỗi, gian lận hay sự cố.

Học phần **AI_MACHINE_LEARNING** hướng đến việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Bài học giúp người học thiết kế baseline thống kê và quy tắc miền dữ liệu, đánh giá chất lượng cảnh báo và điều chỉnh ngưỡng theo rủi ro vận hành.

Sau bài học, bạn có thể:

1. Xác định đơn vị quan sát, bối cảnh và loại bất thường cần phát hiện.
2. Giải thích vì sao median, MAD, IQR và quantile bền vững hơn một số thống kê cổ điển trước ngoại lệ.
3. Tính modified z-score, IQR fences và ngưỡng phân vị.
4. Xây dựng baseline theo nhóm, theo thời gian và theo mùa vụ.
5. Chuyển kiến thức miền thành quy tắc có điều kiện, mức độ nghiêm trọng và hành động rõ ràng.
6. Kết hợp tín hiệu thống kê với quy tắc nghiệp vụ mà không tạo quá nhiều cảnh báo.
7. Đánh giá baseline bằng nhãn, rà soát chuyên gia, tỷ lệ cảnh báo và độ ổn định.
8. Triển khai ví dụ Python để tính robust score, áp dụng rule và tạo báo cáo cảnh báo.

## 1. Baseline trong phát hiện bất thường

Baseline là mô tả tham chiếu của hành vi hoặc dữ liệu thông thường. Nó có thể là một giá trị trung tâm, một khoảng biến thiên, một phân phối, một mô hình theo thời gian hoặc một tập quy tắc.

Ví dụ:

- Số giao dịch mỗi giờ của một cửa hàng thường nằm trong một khoảng nhất định.
- Nhiệt độ vận hành của thiết bị thay đổi theo tải và điều kiện môi trường.
- Lượng truy cập website có chu kỳ theo giờ trong ngày và ngày trong tuần.
- Tỷ lệ lỗi của một dịch vụ thường dao động trong một phạm vi khi tải ổn định.

Một baseline hữu ích cần trả lời:

- Bình thường đối với đối tượng nào?
- Trong khoảng thời gian nào?
- Theo đơn vị đo và cách tổng hợp nào?
- Có cần tách nhóm hoặc mùa vụ không?
- Mức lệch nào đáng cảnh báo và mức nào chỉ cần ghi nhận?

### 1.1. Bất thường là khác biệt theo bối cảnh

Một giá trị 10.000 giao dịch/giờ có thể bình thường với hệ thống lớn nhưng bất thường với cửa hàng nhỏ. Nhiệt độ 60°C có thể bình thường với một bộ phận máy nhưng nguy hiểm với bộ phận khác.

Do đó, không có ngưỡng bất thường phổ quát cho một con số nếu thiếu đơn vị, đối tượng, điều kiện vận hành và thời điểm đo.

### 1.2. Các dạng bất thường

| Dạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Point anomaly | Một quan sát riêng lẻ khác biệt mạnh so với baseline. | Một giao dịch có giá trị lớn bất thường so với lịch sử tài khoản. |
| Contextual anomaly | Một giá trị bất thường trong một ngữ cảnh cụ thể. | Lưu lượng cao lúc nửa đêm nhưng bình thường vào giờ cao điểm. |
| Collective anomaly | Một chuỗi hoặc nhóm quan sát có mẫu hình bất thường khi xét cùng nhau. | Tỷ lệ lỗi tăng liên tục trong nhiều phút dù từng điểm chưa vượt ngưỡng cao. |

Baseline đơn biến thường phù hợp để bắt đầu với point anomaly. Để phát hiện contextual hoặc collective anomaly, cần đưa ngữ cảnh, thời gian, quan hệ giữa feature hoặc chuỗi quan sát vào cách xây baseline.

### 1.3. Phân biệt bất thường, hiếm và sai dữ liệu

Một quan sát hiếm không nhất thiết bất thường có hại. Một giá trị bất thường cũng không nhất thiết là lỗi dữ liệu.

| Trường hợp | Cách hiểu |
| --- | --- |
| Hiếm nhưng hợp lệ | Một sự kiện ít xảy ra nhưng có thể đúng. |
| Bất thường có ý nghĩa | Lệch khỏi baseline và cần điều tra hoặc hành động. |
| Lỗi đo lường/ghi nhận | Giá trị sai do sensor, pipeline, schema hoặc nhập liệu. |
| Thay đổi chế độ hoạt động | Hệ thống chuyển sang trạng thái mới hợp lệ, baseline cũ không còn phù hợp. |
| Tấn công hoặc gian lận | Một giả thuyết cần bằng chứng bổ sung và quy trình điều tra. |

Anomaly score là tín hiệu ưu tiên kiểm tra, không phải nhãn nguyên nhân. Hệ thống cần giữ khả năng xác nhận, bác bỏ và cập nhật baseline sau khi điều tra.

## 2. Thiết kế baseline trước khi tính ngưỡng

Chọn thống kê robust trước khi định nghĩa dữ liệu và bối cảnh là chưa đủ. Cần xác định baseline được tính từ những quan sát nào và phản ánh hành vi nào.

### 2.1. Xác định đơn vị quan sát

Một bản ghi có thể là:

- Một giao dịch.
- Một lần đo sensor.
- Một phút hoặc một giờ tổng hợp.
- Một tài khoản trong một ngày.
- Một máy chủ trong một cửa sổ 5 phút.
- Một người dùng trong một phiên.

Nếu baseline được xây trên dữ liệu tổng hợp theo giờ nhưng cảnh báo được phát ở từng giao dịch, hai phân phối không cùng đơn vị. Hãy xác định rõ đơn vị dùng để fit baseline và đơn vị nhận cảnh báo.

### 2.2. Xác định cửa sổ lịch sử

Baseline có thể dùng:

- Cửa sổ cố định gần nhất, chẳng hạn 30 ngày.
- Một giai đoạn tham chiếu đã được xác nhận là ổn định.
- Cửa sổ trượt cập nhật theo thời gian.
- Các cửa sổ riêng cho từng giờ/ngày/mùa vụ.

Cửa sổ quá ngắn có thể không đủ mẫu và nhạy với dao động; cửa sổ quá dài có thể chứa chế độ cũ không còn phù hợp. Cần cân bằng độ ổn định và khả năng thích ứng.

### 2.3. Chọn dữ liệu sạch và trạng thái bình thường

Nếu lịch sử có sự cố lớn, tấn công, sensor lỗi hoặc chiến dịch đặc biệt, đưa toàn bộ vào baseline có thể làm ngưỡng trở nên quá rộng. Tuy nhiên, xóa mọi điểm cực trị chỉ vì chúng hiếm cũng có thể loại bỏ tín hiệu quan trọng.

Một quy trình hợp lý:

1. Xác định giai đoạn và nguồn dữ liệu.
2. Gắn cờ sự cố đã biết, lỗi pipeline và dữ liệu thiếu.
3. Phân biệt sự kiện hợp lệ hiếm với dữ liệu lỗi.
4. Quy định điểm nào được dùng để ước lượng baseline.
5. Lưu lại quy tắc lọc và số mẫu bị loại.

Không nên loại bỏ dữ liệu âm thầm. Nếu baseline được fit sau khi lọc, cần lưu lý do và phiên bản dữ liệu để tái lập.

### 2.4. Tách baseline theo nhóm

Một baseline chung có thể không phù hợp khi dữ liệu chứa nhiều nhóm có hành vi khác nhau:

- Thiết bị khác model hoặc công suất.
- Tài khoản mới và tài khoản lâu năm.
- Cửa hàng ở khu vực khác nhau.
- Dịch vụ chạy trên môi trường khác nhau.
- Giao dịch theo loại tiền hoặc kênh.

Có thể xây baseline theo nhóm nếu mỗi nhóm có đủ dữ liệu và có ý nghĩa nghiệp vụ. Nếu nhóm quá nhỏ, thống kê robust vẫn không ổn định; có thể dùng baseline cấp cao hơn, nhóm tương tự hoặc quy tắc mặc định có kiểm soát.

### 2.5. Tránh rò rỉ tương lai

Khi đánh giá trên dữ liệu thời gian, baseline tại thời điểm $t$ chỉ được dùng dữ liệu đã có trước $t$. Nếu dùng toàn bộ chuỗi để tính median, quantile hoặc MAD rồi đánh dấu các điểm trong quá khứ, dữ liệu tương lai đã ảnh hưởng đến ngưỡng lịch sử.

Đối với backtest:

- Fit baseline trên giai đoạn train.
- Áp dụng baseline lên validation/test tương lai.
- Nếu baseline cập nhật online, chỉ dùng các quan sát đã được phép đưa vào tại thời điểm cập nhật.
- Không để một điểm đang được kiểm tra tự làm dịch chuyển baseline trước khi tính score của chính nó.

## 3. Vì sao cần thống kê bền vững?

Mean và standard deviation phổ biến nhưng nhạy với ngoại lệ. Một vài giá trị cực lớn có thể kéo mean lên và làm standard deviation tăng, khiến chính những điểm cực lớn khó bị phát hiện hơn.

Ví dụ, số phút xử lý của 9 yêu cầu là:

$$
10,\ 11,\ 11,\ 12,\ 12,\ 13,\ 13,\ 14,\ 15.
$$

Nếu một yêu cầu mất 300 phút, mean và standard deviation thay đổi mạnh. Median thường vẫn gần giá trị trung tâm của phần lớn quan sát.

### 3.1. Robustness

Một thống kê được xem là bền vững khi kết quả không bị thay đổi quá mạnh bởi một tỷ lệ nhỏ quan sát bất thường hoặc sai số lớn. Median và MAD có độ bền vững cao hơn mean và standard deviation đối với ngoại lệ cực trị.

Điều này không có nghĩa robust statistics luôn đúng. Nếu phân phối bình thường, đối xứng và không có ngoại lệ, mean/std có thể hiệu quả và dễ diễn giải. Robust statistics hữu ích khi dữ liệu lệch, có đuôi dài hoặc có thể chứa contamination.

### 3.2. Contamination

Giả sử dữ liệu quan sát đến từ hỗn hợp:

$$
P_{\mathrm{obs}}=(1-\epsilon)P_{\mathrm{normal}}
+\epsilon P_{\mathrm{contamination}},
$$

trong đó $\epsilon$ là tỷ lệ quan sát bị nhiễm bởi sự kiện bất thường hoặc lỗi.

Mục tiêu của baseline là mô tả phần hành vi thông thường, nhưng ta không biết trước chính xác điểm nào bị nhiễm. Thống kê robust giảm ảnh hưởng của một số điểm cực trị, song không thể tự phân biệt mọi sự kiện hiếm hợp lệ với lỗi hoặc tấn công.

Nếu contamination quá lớn hoặc quần thể bình thường có nhiều chế độ, một median/MAD đơn lẻ có thể không đủ.

## 4. Median và MAD

### 4.1. Median

Với dữ liệu đã sắp xếp:

$$
x_{(1)}\le x_{(2)}\le\cdots\le x_{(n)},
$$

median là giá trị ở giữa nếu $n$ lẻ, hoặc trung bình của hai giá trị giữa nếu $n$ chẵn. Median chia dữ liệu thành hai nửa: khoảng một nửa quan sát không lớn hơn median và một nửa không nhỏ hơn median.

Median ít bị kéo bởi giá trị cực lớn/cực nhỏ hơn mean. Tuy nhiên, median không mô tả độ phân tán và không thể hiện đầy đủ nhiều mode hoặc cấu trúc đa nhóm.

### 4.2. Median Absolute Deviation (MAD)

MAD đo độ lệch tuyệt đối trung vị quanh median:

$$
MAD=\operatorname{median}_i
\left|x_i-\operatorname{median}(x)\right|.
$$

Quy trình:

1. Tính median của dữ liệu.
2. Tính độ lệch tuyệt đối của từng điểm so với median.
3. Lấy median của các độ lệch tuyệt đối.

MAD không bị một số ít độ lệch cực lớn chi phối như standard deviation. Nó là thước đo độ phân tán robust, cùng đơn vị với feature gốc.

### 4.3. Modified z-score

Với một quan sát $x_i$, modified z-score thường được định nghĩa:

$$
M_i=
\frac{0.6745(x_i-\tilde{x})}{MAD},
$$

trong đó $\tilde{x}$ là median. Hệ số 0,6745 được dùng để hiệu chỉnh thang đo khi dữ liệu gần phân phối Gaussian, vì median absolute deviation của Gaussian có quan hệ cố định với độ lệch chuẩn.

Một quy tắc thường gặp là:

$$
|M_i|>3.5
$$

được xem là ứng viên bất thường. Đây là ngưỡng kinh nghiệm để sàng lọc, không phải định luật xác suất hay ngưỡng phù hợp mọi miền dữ liệu.

Nếu phân phối lệch mạnh, nhiều mode hoặc có đuôi dài, modified z-score có thể tạo nhiều cảnh báo ở một phía. Cần kiểm tra phân phối, phân nhóm hoặc dùng ngưỡng theo quantile/bối cảnh.

### 4.4. Ví dụ tính modified z-score

Giả sử thời gian phản hồi (giây) của một dịch vụ trong giai đoạn tham chiếu:

$$
8,\ 9,\ 9,\ 10,\ 10,\ 11,\ 11,\ 12,\ 13.
$$

Median là 10. Độ lệch tuyệt đối:

$$
2,\ 1,\ 1,\ 0,\ 0,\ 1,\ 1,\ 2,\ 3.
$$

Median của các độ lệch là 1, do đó MAD = 1.

Với quan sát mới $x=18$:

$$
M=\frac{0.6745(18-10)}{1}=5.396.
$$

Vì $|M|>3.5$, điểm này được gắn cờ theo quy tắc minh họa. Cờ chỉ cho biết thời gian phản hồi lệch đáng kể so với baseline tham chiếu; cần kiểm tra tải, phiên bản dịch vụ, mạng và thay đổi hạ tầng trước khi kết luận sự cố.

### 4.5. Trường hợp MAD bằng 0

Nếu phần lớn dữ liệu có cùng một giá trị, MAD có thể bằng 0. Khi đó không thể chia để tính modified z-score.

Ví dụ, số lần lỗi trong nhiều cửa sổ có thể gần như luôn bằng 0. Một giá trị 1 đã có ý nghĩa nghiệp vụ, nhưng robust z-score không xác định do MAD = 0.

Các cách xử lý:

- Dùng quy tắc miền dữ liệu, ví dụ bất kỳ lỗi nào cũng cần ghi nhận.
- Dùng IQR hoặc một thước đo phân tán khác nếu khác 0.
- Dùng quantile hoặc phân phối đếm phù hợp.
- Nếu cần, thêm epsilon chỉ để ổn định số học nhưng phải định nghĩa rõ ý nghĩa ngưỡng; không coi epsilon tùy ý là cách giải quyết thống kê.

Không thay MAD = 0 bằng một hằng số nhỏ tùy tiện rồi diễn giải score như thể đã được chuẩn hóa đúng.

### 4.6. Median/MAD theo nhóm

Nếu các nhóm có mức nền khác nhau, tính median và MAD riêng theo nhóm:

$$
\tilde{x}_g=\operatorname{median}(X_g),
\qquad
MAD_g=\operatorname{median}_{x_i\in X_g}
|x_i-\tilde{x}_g|.
$$

Ví dụ, thời gian phản hồi của dịch vụ A và dịch vụ B có thể khác nhau do kiến trúc hoặc SLA. Dùng chung median có thể gắn cờ sai cho một dịch vụ. Tuy nhiên, nhóm nhỏ sẽ có MAD không ổn định; cần đặt số mẫu tối thiểu hoặc dùng baseline cấp cao hơn.

## 5. IQR và quy tắc Tukey

Interquartile range (IQR) đo độ rộng của 50% dữ liệu ở giữa:

$$
IQR=Q_3-Q_1,
$$

trong đó $Q_1$ là phân vị 25% và $Q_3$ là phân vị 75%.

### 5.1. Fences

Quy tắc Tukey phổ biến đặt hai hàng rào:

$$
LowerFence=Q_1-1.5IQR,
$$

$$
UpperFence=Q_3+1.5IQR.
$$

Giá trị nằm ngoài hàng rào được gắn cờ là outlier theo quy tắc IQR. Một quy tắc mở rộng đôi khi dùng 3 IQR để xác định ngoại lệ rất xa:

$$
Q_1-3IQR,\qquad Q_3+3IQR.
$$

Các fences là quy ước khám phá dữ liệu, không tự động là ngưỡng vận hành hoặc bằng chứng một quan sát sai.

### 5.2. Ví dụ

Giả sử thời gian xử lý có:

$$
Q_1=12,\qquad Q_3=20.
$$

Khi đó:

$$
IQR=20-12=8.
$$

Hàng rào:

$$
LowerFence=12-1.5(8)=0,
$$

$$
UpperFence=20+1.5(8)=32.
$$

Giá trị lớn hơn 32 được gắn cờ theo quy tắc này. Nếu thời gian xử lý không thể âm, lower fence bằng 0 cũng phù hợp với miền giá trị; trong trường hợp khác, hàng rào toán học có thể nằm ngoài miền hợp lệ.

### 5.3. Ưu điểm và giới hạn

Ưu điểm:

- Dễ tính và dễ giải thích.
- Không cần giả định Gaussian.
- Ít nhạy với một số giá trị cực trị hơn mean/std.
- Hữu ích cho EDA và tạo baseline ban đầu.

Giới hạn:

- IQR có thể bằng 0 khi dữ liệu rời rạc hoặc nhiều giá trị trùng.
- Ngưỡng 1,5 IQR không kiểm soát trực tiếp tỷ lệ false positive.
- Phân phối lệch có thể tạo nhiều điểm nằm ngoài một phía.
- Một baseline chung không phù hợp cho nhiều nhóm hoặc mùa vụ.

### 5.4. Fences không phải khoảng tin cậy

Hàng rào Tukey không phải khoảng tin cậy của mean, không phải khoảng dự báo và cũng không phải giới hạn vật lý. Nó chỉ là quy tắc đánh dấu điểm xa vùng giữa của dữ liệu.

Nếu mục tiêu là cảnh báo một tỷ lệ sự kiện nhất định, có thể chọn quantile trực tiếp hoặc hiệu chỉnh bằng dữ liệu validation có nhãn.

## 6. Quantile và ngưỡng theo tỷ lệ cảnh báo

Quantile mô tả vị trí tương đối trong phân phối. Ví dụ, phân vị 99% (Q99) là giá trị mà khoảng 99% quan sát tham chiếu không vượt quá (theo quy ước ước lượng quantile).

### 6.1. Ngưỡng một phía

Nếu chỉ quan tâm giá trị quá lớn, có thể đặt:

$$
Threshold=Q_{0.99}(X_{\mathrm{reference}}).
$$

Quan sát mới lớn hơn ngưỡng sẽ được gắn cờ. Nếu quan tâm giá trị quá thấp, dùng quantile thấp như Q01.

Quantile phù hợp khi chỉ cần kiểm soát mức đuôi của phân phối tham chiếu và không muốn giả định phân phối chuẩn.

### 6.2. Hai phía

Nếu cả giá trị quá thấp và quá cao đều đáng quan tâm:

$$
Q_{0.01}(X)\le x\le Q_{0.99}(X)
$$

là khoảng tham chiếu trung tâm 98% theo quantile mẫu. Điểm nằm ngoài khoảng được gắn cờ.

Không nên mặc định hai phía có mức rủi ro tương đương. Ví dụ, nhiệt độ quá cao có thể nguy hiểm, còn nhiệt độ thấp có thể bình thường khi thiết bị nghỉ.

### 6.3. Quantile không bảo đảm tỷ lệ cảnh báo tương lai

Nếu phân phối tương lai giống phân phối tham chiếu và quy trình đo ổn định, Q99 có thể tạo tỷ lệ vượt ngưỡng gần 1% trong dài hạn. Khi có drift, mùa vụ, phụ thuộc thời gian hoặc baseline không đại diện, tỷ lệ thực tế có thể khác.

Ngoài ra, các quan sát theo thời gian thường không độc lập. Một sự cố kéo dài có thể tạo hàng trăm điểm vượt Q99 liên tiếp dù chỉ là một episode. Cần phân biệt alert per point và alert per incident.

### 6.4. Chọn quantile theo năng lực vận hành

Ngưỡng Q99, Q99.5 hay Q99.9 ảnh hưởng trực tiếp số cảnh báo. Chọn ngưỡng cần xét:

- Chi phí bỏ sót sự cố.
- Chi phí điều tra một cảnh báo.
- Tỷ lệ cảnh báo giả có thể xử lý.
- Mức độ nghiêm trọng và thời gian phản hồi.
- Tỷ lệ sự cố thật trong dữ liệu lịch sử.

Không chọn quantile chỉ để có tỷ lệ cảnh báo thấp nếu điều đó làm bỏ sót sự cố nghiêm trọng.

## 7. Quy tắc miền dữ liệu (domain rules)

Thống kê mô tả những gì thường xuất hiện trong dữ liệu; quy tắc miền mô tả những điều kiện được xem là hợp lệ, bất khả thi hoặc đáng chú ý theo hiểu biết về hệ thống.

Ví dụ:

- Số lượng không thể âm.
- Timestamp kết thúc không thể trước timestamp bắt đầu.
- Một cảm biến có giới hạn vật lý hoặc giới hạn an toàn do nhà sản xuất quy định.
- Một giao dịch vượt giới hạn phê duyệt cần được kiểm tra.
- Tỷ lệ phần trăm hợp lệ phải nằm trong khoảng 0 đến 100.

Quy tắc miền có thể phát hiện lỗi mà baseline thống kê bỏ sót. Một giá trị sai nhưng vẫn nằm gần median có thể không bị robust score đánh dấu; ngược lại, một giá trị hiếm nhưng hợp lệ có thể bị thống kê gắn cờ.

### 7.1. Phân loại quy tắc

| Loại quy tắc | Mục đích | Ví dụ |
| --- | --- | --- |
| Validity rule | Kiểm tra miền giá trị hợp lệ. | Tỷ lệ phải nằm trong [0, 1]. |
| Consistency rule | Kiểm tra quan hệ giữa các trường. | Ngày kết thúc không trước ngày bắt đầu. |
| Physical/business limit | Kiểm tra giới hạn đã được xác nhận. | Nhiệt độ không vượt giới hạn an toàn của thiết bị. |
| Rate/change rule | Kiểm tra tốc độ thay đổi. | Tải CPU tăng hơn 40 điểm phần trăm trong 1 phút. |
| Sequence rule | Kiểm tra thứ tự sự kiện. | Không thể có bước thanh toán hoàn tất trước bước khởi tạo. |
| Volume rule | Kiểm tra số lượng theo cửa sổ. | Số lần đăng nhập vượt giới hạn được quy định cho một tài khoản. |

### 7.2. Hard rule và soft rule

**Hard rule** đánh dấu vi phạm một điều kiện được xác nhận rõ ràng, chẳng hạn giá trị ngoài miền vật lý hoặc vi phạm ràng buộc dữ liệu bắt buộc. Hard rule có thể tạo lỗi dữ liệu hoặc cảnh báo mức cao, nhưng vẫn cần kiểm tra khả năng sensor sai hoặc quy tắc đã lỗi thời.

**Soft rule** đánh dấu điều kiện đáng chú ý nhưng không chứng minh sai phạm, chẳng hạn giá trị cao hơn ngưỡng percentile hoặc tăng nhanh hơn mức thường thấy. Soft rule thường phù hợp với cảnh báo cần điều tra.

Không nên gọi mọi soft rule là lỗi. Hãy dùng mức độ như info, warning, critical theo rủi ro và độ chắc chắn của bằng chứng.

### 7.3. Cấu trúc một quy tắc có thể vận hành

Một rule nên có:

1. ID và phiên bản.
2. Đối tượng/phạm vi áp dụng.
3. Điều kiện và đơn vị đo.
4. Nguồn ngưỡng và người/nhóm xác nhận.
5. Mức độ nghiêm trọng.
6. Hành động khi kích hoạt.
7. Thời gian hiệu lực và điều kiện rà soát.

Ví dụ:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Rule ID | SENSOR-TEMP-07 |
| Phạm vi | Thiết bị loại A khi đang chạy tải |
| Điều kiện | Nhiệt độ > 85°C trong 3 lần đo liên tiếp |
| Mức độ | Critical |
| Hành động | Tạo incident và kiểm tra sensor/thiết bị |
| Căn cứ | Giới hạn vận hành đã được nhóm kỹ thuật phê duyệt |

Các giá trị chỉ minh họa cấu trúc rule. Ngưỡng thực tế phải đến từ tài liệu kỹ thuật, SLA hoặc chuyên gia có thẩm quyền của hệ thống cụ thể.

### 7.4. Điều kiện liên tiếp để giảm cảnh báo nhiễu

Một rule có thể yêu cầu vượt ngưỡng trong nhiều lần liên tiếp hoặc trong một tỷ lệ của cửa sổ:

$$
Alert_t=
\mathbb{1}\left(
\sum_{i=t-w+1}^{t}\mathbb{1}(x_i>U)\ge r
\right),
$$

trong đó $w$ là số điểm trong cửa sổ, $r$ là số lần vượt ngưỡng tối thiểu và $U$ là ngưỡng.

Điều kiện này giảm cảnh báo do một spike ngắn, nhưng có thể làm chậm phát hiện sự cố thật. Với sự kiện nguy hiểm tức thời, không nên bắt buộc chờ nhiều lần vượt ngưỡng.

### 7.5. Quy tắc cần có chủ sở hữu

Quy tắc miền có thể lỗi thời khi sản phẩm, thiết bị hoặc quy trình thay đổi. Mỗi rule quan trọng cần có chủ sở hữu, lịch rà soát, nguồn căn cứ và quy trình cập nhật. Nếu không, một rule cũ có thể tạo cảnh báo sai hoặc bỏ sót rủi ro mới.

## 8. Baseline theo thời gian và mùa vụ

Một baseline tĩnh có thể đánh dấu sai các mẫu hình lặp lại theo giờ, ngày trong tuần, mùa hoặc chu kỳ hoạt động. Contextual anomaly cần so sánh một quan sát với baseline đúng ngữ cảnh.

### 8.1. Baseline theo giờ/ngày

Lưu lượng truy cập có thể cao vào ban ngày và thấp ban đêm. Dùng một median chung có thể gắn cờ mọi giờ cao điểm là bất thường.

Có thể tính baseline riêng theo:

- Giờ trong ngày.
- Ngày trong tuần.
- Ngày làm việc/ngày nghỉ.
- Mùa hoặc giai đoạn kinh doanh.
- Trạng thái vận hành (idle, normal load, maintenance).

Khi phân nhóm theo thời gian, cần đủ số chu kỳ lịch sử cho mỗi nhóm. Nếu một giờ chỉ có vài quan sát, quantile và MAD có thể không đáng tin.

### 8.2. Rolling median và rolling MAD

Với chuỗi thời gian, có thể dùng cửa sổ trượt trước thời điểm hiện tại:

$$
\tilde{x}_t=
\operatorname{median}(x_{t-w},\ldots,x_{t-1}),
$$

$$
MAD_t=
\operatorname{median}_{i=t-w}^{t-1}
|x_i-\tilde{x}_t|.
$$

Sau đó tính modified z-score cho $x_t$. Cần dùng dữ liệu quá khứ, không dùng $x_t$ để tự làm baseline của chính nó.

Rolling baseline thích ứng với drift chậm, nhưng có thể bị kéo theo một sự cố kéo dài nếu các điểm bất thường dần đi vào cửa sổ. Có thể cần loại điểm đã cảnh báo khỏi cập nhật, giới hạn tốc độ cập nhật hoặc chỉ cập nhật sau khi sự kiện được xác nhận bình thường.

### 8.3. Mùa vụ và chu kỳ

Với chuỗi có mùa vụ, có thể so sánh với:

- Cùng giờ của các ngày trong tuần trước.
- Cùng ngày trong tuần của các tuần trước.
- Cùng giai đoạn mùa vụ của năm trước.
- Residual sau khi tách trend và seasonality.

Ví dụ, doanh số ngày lễ có thể cao hơn ngày thường một cách hợp lệ. Một ngưỡng Q99 tính trên cả năm có thể gắn cờ mọi dịp lễ. Baseline theo mùa vụ giúp so sánh đúng bối cảnh.

### 8.4. Baseline theo trạng thái vận hành

Một máy chủ ở trạng thái khởi động, tải cao, bảo trì và nhàn rỗi có phân phối nhiệt độ/CPU khác nhau. Trộn tất cả trạng thái thành một baseline có thể tạo ngưỡng quá rộng.

Nếu trạng thái được xác định từ hệ thống giám sát đáng tin cậy, có thể xây baseline riêng. Nếu trạng thái không rõ hoặc chính trạng thái có thể sai, cần kiểm tra độ tin cậy của nhãn trạng thái trước khi dùng làm điều kiện chọn baseline.

### 8.5. Khi không đủ dữ liệu cho baseline con

Nếu mỗi nhóm thời gian hoặc mỗi thiết bị có quá ít mẫu:

- Dùng baseline cấp nhóm rộng hơn.
- Kết hợp nhóm tương tự theo đặc tính kỹ thuật.
- Dùng quy tắc miền cho giới hạn cứng.
- Tăng cửa sổ lịch sử nếu không làm lẫn chế độ khác.
- Đánh dấu mức tin cậy baseline thấp và chuyển sang rà soát.

Không nên tạo hàng trăm baseline nhỏ chỉ để giảm cảnh báo mà không kiểm tra số mẫu và độ ổn định.

## 9. Biến đổi dữ liệu trước khi tính baseline

Robust statistics giảm ảnh hưởng của ngoại lệ nhưng không loại bỏ nhu cầu hiểu phân phối và đơn vị đo.

### 9.1. Phân phối lệch phải

Các biến như doanh thu, thời gian xử lý hoặc số lần truy cập thường lệch phải. Median/MAD có thể hữu ích, nhưng ngưỡng đối xứng quanh median có thể không phù hợp nếu đuôi phải dài tự nhiên.

Có thể xem xét:

- Quantile một phía.
- Biến đổi log1p với dữ liệu không âm.
- Baseline riêng cho các nhóm có quy mô khác nhau.
- Mô hình phân phối phù hợp với dữ liệu đếm.

Biến đổi phải được áp dụng nhất quán khi fit và score. Nếu dùng log1p, cần diễn giải ngưỡng trong không gian log hoặc inverse transform để trả về đơn vị gốc.

### 9.2. Dữ liệu đếm và nhiều số 0

Số lỗi, số giao dịch hoặc số lần đăng nhập là biến đếm, thường không có phân phối Gaussian và có thể có rất nhiều số 0. MAD có thể bằng 0; IQR cũng có thể bằng 0.

Các cách tiếp cận:

- Dùng quy tắc miền, ví dụ một sự kiện cụ thể không được phép xảy ra.
- Dùng quantile nếu đủ quan sát và phân phối có biến thiên.
- Tách hai bước: có sự kiện hay không, rồi số lượng khi có sự kiện.
- Cân nhắc baseline Poisson/negative binomial khi giả định phù hợp và có đủ dữ liệu.

Không dùng công thức modified z-score một cách máy móc cho biến đếm zero-inflated.

### 9.3. Giá trị bị chặn

Tỷ lệ, xác suất và phần trăm có miền giá trị giới hạn. Baseline Gaussian đối xứng có thể đưa ngưỡng ra ngoài miền hợp lệ. Quy tắc miền cần kiểm tra giới hạn trước, sau đó thống kê robust đánh giá mức lệch trong miền hợp lệ.

### 9.4. Missing và sentinel values

Missing không đồng nghĩa bằng 0. Một số hệ thống dùng giá trị sentinel như -1 hoặc 999 để biểu thị thiếu, chưa đo hoặc lỗi. Nếu đưa trực tiếp vào median/MAD, các giá trị này có thể làm sai baseline.

Trước khi tính:

- Chuẩn hóa quy ước missing.
- Phân biệt missing, zero thực và sentinel.
- Kiểm tra tỷ lệ missing theo nhóm/thời gian.
- Xây rule riêng cho missing nếu bản thân việc thiếu là bất thường.

### 9.5. Đơn vị và độ phân giải

Đảm bảo các quan sát cùng đơn vị: mili giây với mili giây, °C với °C, đồng với đồng. Một thay đổi đơn vị có thể tạo spike giả. Kiểm tra độ phân giải, rounding và thay đổi thiết bị đo trước khi điều chỉnh ngưỡng thống kê.

## 10. Kết hợp baseline thống kê với quy tắc miền

Thống kê robust và domain rules bổ sung cho nhau:

- Thống kê phát hiện độ lệch so với lịch sử.
- Quy tắc miền phát hiện vi phạm ràng buộc hoặc giới hạn đã biết.
- Bối cảnh giúp chọn baseline đúng cho nhóm/thời điểm.
- Quy trình điều tra xác định cảnh báo có phải sự cố hay không.

### 10.1. Các cách kết hợp

**OR rule:** cảnh báo nếu vi phạm bất kỳ rule cứng hoặc vượt ngưỡng thống kê. Cách này tăng độ nhạy nhưng có thể tăng false positives.

**AND rule:** chỉ cảnh báo khi đồng thời vi phạm rule miền và lệch thống kê. Cách này giảm cảnh báo nhưng có thể bỏ sót trường hợp chỉ một tín hiệu đã đủ nghiêm trọng.

**Tiered rules:** chia mức cảnh báo:

- Critical: vi phạm giới hạn vật lý/pháp lý đã xác nhận.
- Warning: vượt ngưỡng robust và có dấu hiệu hỗ trợ.
- Info: lệch nhẹ, chỉ ghi log để theo dõi.

**Score combination:** kết hợp độ lớn robust score, số rule vi phạm, độ kéo dài và mức độ quan trọng của đối tượng thành điểm ưu tiên. Cần định nghĩa trọng số và hiệu chỉnh bằng dữ liệu; không cộng các score khác thang một cách tùy tiện.

### 10.2. Không dùng AND để che giấu quy tắc nghiêm trọng

Nếu nhiệt độ vượt giới hạn an toàn đã được xác nhận, không nên bắt buộc modified z-score cũng phải cao mới cảnh báo. Quy tắc hard limit có thể đủ để kích hoạt cảnh báo độc lập.

Ngược lại, một ngưỡng thống kê mềm không nên tự động tạo hành động nghiêm trọng nếu không có bằng chứng hoặc xác nhận bổ sung.

### 10.3. Ví dụ ma trận kết hợp

| Điều kiện | Mức cảnh báo | Hành động |
| --- | --- | --- |
| Vi phạm hard domain rule | Critical | Kích hoạt quy trình xử lý đã phê duyệt. |
| Robust score cao và kéo dài nhiều cửa sổ | Warning | Tạo cảnh báo để điều tra. |
| Robust score cao một lần, không vi phạm rule cứng | Info | Ghi nhận và theo dõi. |
| Không có tín hiệu | Normal | Không tạo cảnh báo. |

Mức độ và hành động phải do chủ sở hữu nghiệp vụ/hệ thống xác nhận. Bảng chỉ minh họa cách tách tín hiệu khỏi hành động.

### 10.4. Gộp cảnh báo thành incident

Một sự cố có thể tạo nhiều điểm bất thường liên tiếp. Nếu mỗi điểm tạo một cảnh báo riêng, hệ thống sẽ gây alert fatigue.

Có thể gộp các cảnh báo:

- Cùng đối tượng hoặc dịch vụ.
- Cùng loại rule.
- Nằm trong một khoảng thời gian liên tục hoặc có gap nhỏ.
- Có nguyên nhân giả định chung.

Khi gộp, lưu thời điểm bắt đầu/kết thúc, giá trị cực đại, số điểm vượt ngưỡng, rule kích hoạt và trạng thái điều tra. Không xóa các quan sát gốc; chúng cần cho phân tích sau sự cố.

## 11. Đánh giá baseline và chất lượng cảnh báo

Một baseline tốt không chỉ tạo ra điểm số hợp lý; nó cần tạo ra cảnh báo có ích với chi phí vận hành chấp nhận được.

### 11.1. Khi có nhãn sự cố

Nếu có nhãn xác nhận anomaly/normal, có thể đánh giá:

- Precision: trong số cảnh báo, bao nhiêu cảnh báo là sự cố thật.
- Recall: trong số sự cố thật, bao nhiêu sự cố được phát hiện.
- F1: cân bằng precision và recall.
- PR-AUC/Average Precision: đánh giá xếp hạng khi anomaly hiếm.
- Detection delay: thời gian từ lúc sự cố bắt đầu đến lúc phát hiện.
- False alerts per day/week: số cảnh báo giả trong một khoảng vận hành.

Trong phát hiện sự cố theo chuỗi, cần xác định đơn vị đánh giá là điểm, cửa sổ hay incident. Nếu một incident kéo dài 100 phút, đếm 100 điểm đúng có thể làm recall trông rất cao dù cảnh báo đến muộn hoặc tạo quá nhiều alert.

### 11.2. Khi không có nhãn

Không có ground truth vẫn có thể đánh giá một phần:

- Tỷ lệ điểm/cửa sổ bị gắn cờ.
- Số cảnh báo theo đối tượng và thời gian.
- Độ ổn định của tỷ lệ cảnh báo qua giai đoạn bình thường.
- Mức độ trùng lặp và khả năng điều tra.
- Rà soát mẫu ngẫu nhiên từ cả điểm bị gắn cờ và không bị gắn cờ.
- Phản hồi của chuyên gia và kết quả điều tra.

Tỷ lệ cảnh báo thấp không chứng minh baseline tốt; nó có thể bỏ sót nhiều sự cố. Tỷ lệ cảnh báo cao cũng không chứng minh dữ liệu xấu; có thể hệ thống vừa chuyển sang chế độ mới.

### 11.3. Precision và recall có chi phí khác nhau

Nếu bỏ sót sự cố gây tổn thất lớn, có thể ưu tiên recall cao hơn. Nếu mỗi cảnh báo cần kỹ sư điều tra trong nhiều giờ, precision và alert volume cũng quan trọng.

Một ngưỡng vận hành có thể được chọn bằng bài toán chi phí:

$$
Cost=C_{FP}\cdot FP+C_{FN}\cdot FN
+C_{review}\cdot N_{review},
$$

trong đó $C_{FP}$, $C_{FN}$ và $C_{review}$ là chi phí false positive, false negative và rà soát. Các chi phí cần được ước lượng cùng chuyên gia nghiệp vụ.

### 11.4. Đánh giá theo nhóm

Một baseline chung có thể có tỷ lệ false alert rất khác giữa các nhóm. Hãy phân tích:

- Alert rate theo loại thiết bị, khu vực, kênh hoặc phân khúc.
- Precision/recall theo nhóm nếu có nhãn.
- Nhóm có baseline nhỏ hoặc nhiều missing.
- Nhóm mới hoặc ít dữ liệu.

Nếu một nhóm luôn bị cảnh báo nhiều hơn, kiểm tra xem đó là khác biệt thật, dữ liệu đo khác nhau hay baseline chưa tách ngữ cảnh phù hợp. Không mặc định nhóm đó có rủi ro cao hơn.

### 11.5. Chọn ngưỡng trên validation

Nếu có nhãn, chọn ngưỡng robust score hoặc quantile trên validation theo metric/chi phí đã xác định. Test giữ độc lập để đánh giá cuối.

Nếu không có nhãn, ngưỡng ban đầu có thể dựa trên quy tắc robust hoặc quantile, nhưng cần chạy shadow mode, lấy mẫu cảnh báo để rà soát và điều chỉnh theo phản hồi có kiểm soát.

## 12. Quản lý drift và cập nhật baseline

Baseline có thể trở nên lỗi thời khi hệ thống, hành vi hoặc môi trường thay đổi. Nhưng cập nhật quá nhanh có thể học luôn sự cố vào trạng thái bình thường.

### 12.1. Các dạng thay đổi

- **Data drift:** phân phối feature thay đổi.
- **Concept drift:** quan hệ giữa tín hiệu và sự cố thay đổi.
- **Operational change:** nâng cấp phần mềm, thay sensor, đổi SLA hoặc chuyển hạ tầng.
- **Seasonality:** thay đổi theo chu kỳ đã biết.

Không phải mọi drift đều là bất thường; có thể là thay đổi hợp lệ. Cần đối chiếu log phát hành, lịch bảo trì và thay đổi nghiệp vụ.

### 12.2. Chính sách cập nhật

Một baseline có thể:

- Cập nhật theo lịch cố định sau khi kiểm tra chất lượng dữ liệu.
- Cập nhật khi có đủ mẫu mới đã được xác nhận bình thường.
- Giữ baseline cố định trong giai đoạn sự cố.
- Dùng baseline song song để so sánh trước khi chuyển phiên bản.

Không nên tự động đưa mọi điểm mới vào baseline ngay khi quan sát. Một chuỗi bất thường kéo dài có thể làm median, MAD và quantile dịch chuyển, khiến hệ thống dần coi sự cố là bình thường.

### 12.3. Shadow baseline

Khi thay đổi cửa sổ hoặc ngưỡng:

1. Tạo baseline phiên bản mới.
2. Chạy song song với baseline hiện tại nhưng chưa kích hoạt hành động.
3. So sánh alert rate, nhóm bị ảnh hưởng và mẫu cảnh báo.
4. Rà soát false positives/false negatives đã biết.
5. Phê duyệt và chuyển phiên bản khi đủ bằng chứng.

### 12.4. Lưu phiên bản và khả năng tái lập

Mỗi baseline nên lưu:

- Phiên bản dữ liệu và thời gian tham chiếu.
- Định nghĩa feature, đơn vị và aggregation.
- Quy tắc lọc/loại dữ liệu.
- Nhóm hoặc ngữ cảnh áp dụng.
- Median, MAD, Q1, Q3, quantile và ngưỡng.
- Danh sách domain rules và phiên bản.
- Mã nguồn, seed và phiên bản thư viện nếu có.
- Ngày hiệu lực, người phê duyệt và lịch rà soát.

Khi điều tra một cảnh báo cũ, cần biết baseline nào đã được dùng tại thời điểm đó. Không ghi đè các tham số cũ mà không giữ lịch sử.

## 13. Thực hành Python: robust baseline và domain rules

Ví dụ dưới đây tạo dữ liệu sensor giả lập, xây baseline median/MAD theo loại thiết bị trên giai đoạn tham chiếu, rồi chấm điểm dữ liệu mới. Dữ liệu được tạo để minh họa quy trình, không đại diện cho ngưỡng an toàn của một thiết bị thật.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

# Du lieu tham chieu gia lap cho hai loai thiet bi.
n_a, n_b = 500, 400
reference = pd.DataFrame({
    "device_type": (
        ["A"] * n_a + ["B"] * n_b
    ),
    "temperature_c": np.concatenate([
        rng.normal(55, 3, n_a),
        rng.normal(68, 4, n_b),
    ]),
})

# Tao mot so quan sat moi, trong do co spike minh hoa.
new_data = pd.DataFrame({
    "device_type": ["A", "A", "B", "B", "A"],
    "temperature_c": [56.0, 79.0, 69.0, 92.0, 52.0],
    "sensor_status": ["ok", "ok", "ok", "ok", "ok"],
})

def median_absolute_deviation(values):
    values = np.asarray(values, dtype=float)
    center = np.median(values)
    return float(np.median(np.abs(values - center)))

baseline = (
    reference.groupby("device_type")["temperature_c"]
    .agg(
        median="median",
        q1=lambda s: s.quantile(0.25),
        q3=lambda s: s.quantile(0.75),
        count="count",
    )
)

mad_by_group = (
    reference.groupby("device_type")["temperature_c"]
    .apply(median_absolute_deviation)
    .rename("mad")
)
baseline = baseline.join(mad_by_group)
baseline["iqr"] = baseline["q3"] - baseline["q1"]

scored = new_data.join(
    baseline,
    on="device_type",
)

scored["modified_z"] = np.nan
valid_mad = scored["mad"] > 0
scored.loc[valid_mad, "modified_z"] = (
    0.6745
    * (
        scored.loc[valid_mad, "temperature_c"]
        - scored.loc[valid_mad, "median"]
    )
    / scored.loc[valid_mad, "mad"]
)

scored["mad_flag"] = (
    scored["modified_z"].abs() > 3.5
)

scored["iqr_flag"] = (
    (scored["temperature_c"] < scored["q1"] - 1.5 * scored["iqr"])
    | (scored["temperature_c"] > scored["q3"] + 1.5 * scored["iqr"])
)

print("Baseline:")
print(baseline.round(2))
print("Scored observations:")
print(scored[[
    "device_type",
    "temperature_c",
    "median",
    "mad",
    "modified_z",
    "mad_flag",
    "iqr_flag",
]])
~~~

### 13.1. Diễn giải và giới hạn của ví dụ

- Baseline được tính riêng cho từng device_type vì hai nhóm có mức nhiệt khác nhau.
- Median và MAD được tính trên reference, không dùng dữ liệu mới để tự điều chỉnh ngưỡng.
- modified_z dùng ngưỡng minh họa 3,5; cần hiệu chỉnh theo dữ liệu và chi phí cảnh báo thực tế.
- IQR fences là một quy tắc khác; hai phương pháp có thể đánh dấu các điểm khác nhau.
- Nếu MAD bằng 0, code trả NaN cho modified_z và không tự gán điểm đó là bình thường; cần fallback rule hoặc baseline khác.
- Code giả định mọi device_type trong new_data đã có baseline. Nhóm mới cần chính sách fallback riêng.

### 13.2. Thêm domain rules

Có thể thêm kiểm tra miền hợp lệ và trạng thái sensor:

~~~python
scored["invalid_temperature"] = (
    (scored["temperature_c"] < -40)
    | (scored["temperature_c"] > 150)
)

scored["sensor_fault"] = (
    scored["sensor_status"].ne("ok")
)

scored["alert_reason"] = np.select(
    [
        scored["invalid_temperature"],
        scored["sensor_fault"],
        scored["mad_flag"],
    ],
    [
        "domain_range_violation",
        "sensor_status_not_ok",
        "robust_statistical_deviation",
    ],
    default="no_rule_triggered",
)

print(scored[[
    "device_type",
    "temperature_c",
    "modified_z",
    "alert_reason",
]])
~~~

Giới hạn -40 và 150 trong đoạn code chỉ là số minh họa cho cú pháp rule. Không được dùng chúng làm giới hạn vận hành thực nếu chưa có tài liệu kỹ thuật xác nhận.

### 13.3. Rolling median và MAD chỉ dùng quá khứ

Với dữ liệu theo thời gian, có thể tính baseline trượt bằng cách dịch chuỗi một bước trước khi rolling:

~~~python
import numpy as np
import pandas as pd

series = pd.Series(
    [10, 11, 10, 12, 11, 10, 13, 12, 11, 35, 12, 11],
    dtype=float,
)

window = 6
min_periods = 4

past = series.shift(1)
rolling_median = past.rolling(
    window=window,
    min_periods=min_periods,
).median()

rolling_mad = past.rolling(
    window=window,
    min_periods=min_periods,
).apply(
    lambda values: np.median(
        np.abs(values - np.median(values))
    ),
    raw=True,
)

modified_z = 0.6745 * (
    series - rolling_median
) / rolling_mad.replace(0, np.nan)

result = pd.DataFrame({
    "value": series,
    "past_median": rolling_median,
    "past_mad": rolling_mad,
    "modified_z": modified_z,
})
result["anomaly_candidate"] = (
    result["modified_z"].abs() > 3.5
)

print(result)
~~~

Trong ví dụ, rolling baseline ở thời điểm hiện tại chỉ sử dụng các điểm trước đó. Các giá trị đầu chuỗi chưa đủ min_periods sẽ không có score. Nếu MAD bằng 0, score là NaN; cần áp dụng fallback đã định nghĩa.

### 13.4. Không để sự cố tự học thành bình thường

Trong production, rolling baseline cần chính sách cập nhật:

- Loại các điểm đang bị điều tra khỏi cửa sổ tham chiếu nếu quy trình yêu cầu.
- Chỉ đưa điểm trở lại baseline sau khi được xác nhận hợp lệ.
- Đặt giới hạn tốc độ thay đổi của median/quantile nếu có căn cứ.
- Giữ snapshot baseline trước và sau cập nhật.

Không nên loại tất cả điểm bị cảnh báo vĩnh viễn; một số điểm hiếm có thể hợp lệ. Quyết định phải dựa trên kết quả điều tra và quy tắc dữ liệu.

## 14. Mở rộng: bất thường đa biến

Baseline median/MAD hoặc IQR theo từng feature là điểm bắt đầu dễ giải thích, nhưng có thể bỏ sót bất thường chỉ xuất hiện khi xét kết hợp nhiều feature.

Ví dụ:

- Nhiệt độ 60°C bình thường.
- Tải CPU 20% cũng bình thường.
- Nhưng nhiệt độ 60°C khi CPU chỉ 2% có thể bất thường với một thiết bị cụ thể.

Mỗi feature riêng lẻ đều nằm trong khoảng thường thấy, nhưng tổ hợp của chúng có thể hiếm.

### 14.1. Giới hạn của ngưỡng đơn biến

Nếu kiểm tra riêng từng cột, ta chỉ đánh giá marginal distribution:

$$
P(X_1),P(X_2),\ldots,P(X_d).
$$

Điều đó không mô tả đầy đủ phân phối chung:

$$
P(X_1,X_2,\ldots,X_d).
$$

Một điểm có thể bình thường trên từng feature nhưng bất thường trong quan hệ giữa chúng.

### 14.2. Quy tắc tương tác theo miền

Nếu có kiến thức kỹ thuật, có thể tạo feature hoặc rule tương tác:

- Tỷ lệ lỗi trên số request.
- Nhiệt độ so với tải hiện tại.
- Mức tiêu thụ điện trên mỗi đơn vị sản lượng.
- Tỷ lệ giao dịch bị từ chối so với tổng giao dịch.

Tạo tỷ lệ cần xử lý mẫu số bằng 0, số lượng nhỏ và khoảng tin cậy. Một tỷ lệ 100% từ 1/1 khác với 100% từ 10.000/10.000.

### 14.3. Robust multivariate methods

Với nhiều feature liên tục, có thể xem xét robust covariance và robust Mahalanobis distance:

$$
D_M(x)=
\sqrt{(x-\hat\mu)^T\hat\Sigma^{-1}(x-\hat\mu)}.
$$

Trong đó $\hat\mu$ và $\hat\Sigma$ cần được ước lượng robust để giảm ảnh hưởng của contamination. Phương pháp này giả định cấu trúc phân phối có thể mô tả bằng một trung tâm và ma trận hiệp phương sai; dữ liệu đa mode hoặc phi tuyến có thể cần cách tiếp cận khác.

### 14.4. Khi nào nên nâng cấp khỏi baseline đơn biến?

- Tỷ lệ false negatives cao dù các ngưỡng đơn biến có vẻ hợp lý.
- Sự cố chủ yếu xuất hiện dưới dạng tương tác giữa nhiều tín hiệu.
- Hệ thống có nhiều chế độ vận hành.
- Các feature phụ thuộc mạnh và quan hệ của chúng quan trọng.
- Có đủ dữ liệu và quy trình để đánh giá mô hình phức tạp hơn.

Không cần dùng mô hình đa biến chỉ vì có nhiều cột. Baseline đơn giản và quy tắc miền có thể dễ giải thích, dễ vận hành và đủ tốt cho một số mục tiêu.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng mean và standard deviation cho dữ liệu có ngoại lệ mạnh | Một vài điểm cực trị kéo ngưỡng rộng ra. | Thử median/MAD, IQR hoặc quantile và so sánh trên validation. |
| Dùng một baseline cho mọi nhóm | Nhóm có mức nền khác nhau tạo nhiều cảnh báo sai. | Tách baseline theo nhóm có đủ dữ liệu và ý nghĩa. |
| Dùng một ngưỡng tĩnh cho chuỗi có mùa vụ | Mẫu hình lặp lại bị gắn cờ. | Baseline theo giờ/ngày/mùa hoặc residual sau tách mùa vụ. |
| Xem mọi điểm ngoài IQR fence là lỗi | Outlier thống kê có thể hợp lệ. | Gọi là ứng viên bất thường và kiểm tra bối cảnh. |
| Xem modified z-score > 3,5 là chân lý | Ngưỡng kinh nghiệm không phù hợp mọi phân phối. | Kiểm tra phân phối, nhãn, alert rate và chi phí. |
| Không xử lý MAD bằng 0 | Score không xác định hoặc bị chia cho zero. | Dùng fallback rõ ràng như domain rule/quantile/baseline cấp cao. |
| Dùng quantile rồi giả định tỷ lệ cảnh báo luôn cố định | Drift làm tỷ lệ vượt ngưỡng thay đổi. | Theo dõi alert rate và kiểm tra phân phối mới. |
| Đưa điểm bất thường vào rolling baseline ngay lập tức | Sự cố kéo dài có thể bị học thành bình thường. | Có chính sách cập nhật sau xác nhận và lưu snapshot. |
| Loại mọi điểm cực trị khỏi baseline | Loại nhầm các sự kiện hiếm nhưng hợp lệ. | Phân loại bằng bằng chứng, ghi lý do lọc. |
| Trộn zero, missing và sentinel | Thống kê sai và baseline bị lệch. | Chuẩn hóa quy ước thiếu và kiểm tra miền. |
| Dùng dữ liệu tương lai khi backtest | Baseline lịch sử bị rò rỉ thông tin. | Tính baseline chỉ từ dữ liệu có sẵn trước thời điểm score. |
| Kết hợp mọi rule bằng AND | Có thể bỏ qua vi phạm hard limit. | Cho hard rule kích hoạt độc lập khi đã được xác nhận. |
| Kết hợp score khác thang một cách tùy ý | Điểm ưu tiên khó diễn giải. | Chuẩn hóa và hiệu chỉnh bằng dữ liệu/chi phí. |
| Đếm từng điểm thành một incident | Alert fatigue và báo cáo số sự cố phóng đại. | Gộp alert theo đối tượng, rule và khoảng thời gian. |
| Chỉ đánh giá tỷ lệ cảnh báo | Tỷ lệ thấp không cho biết có bỏ sót sự cố không. | Kết hợp nhãn, rà soát chuyên gia, precision/recall và delay. |
| Dùng baseline đơn biến cho mọi tương tác | Bỏ sót bất thường chỉ xuất hiện trong tổ hợp feature. | Xem rule tương tác hoặc robust multivariate methods khi cần. |
| Không lưu phiên bản baseline | Không thể tái lập vì sao cảnh báo được tạo. | Lưu dữ liệu, tham số, rule, thời gian và version. |

## 16. Bài tập tự luyện

### Bài 1 — Median và MAD

Một chuỗi thời gian xử lý (giây) trong giai đoạn bình thường:

$$
8,\ 9,\ 9,\ 10,\ 10,\ 11,\ 11,\ 12,\ 13.
$$

a. Tính median.

b. Tính MAD.

c. Tính modified z-score cho quan sát mới bằng 18 giây.

d. Theo ngưỡng kinh nghiệm 3,5, quan sát này có được gắn cờ không? Vì sao cần thận trọng với kết luận?

### Bài 2 — IQR fences

Một feature có Q1 = 20 và Q3 = 36.

a. Tính IQR.

b. Tính lower fence và upper fence theo quy tắc 1,5 IQR.

c. Giá trị 65 có bị gắn cờ theo quy tắc không?

d. Có thể kết luận giá trị 65 là lỗi dữ liệu không?

### Bài 3 — Quantile

Một hệ thống dùng Q99 của số request mỗi phút làm ngưỡng cảnh báo cao.

a. Ý nghĩa của Q99 trong tập tham chiếu là gì?

b. Vì sao tỷ lệ vượt ngưỡng tương lai có thể không còn gần 1%?

c. Nêu hai nguyên nhân drift có thể làm tỷ lệ cảnh báo thay đổi.

### Bài 4 — MAD bằng 0

Trong 100 cửa sổ, 95 cửa sổ có số lỗi bằng 0 và 5 cửa sổ có số lỗi bằng 1.

a. Median và MAD có thể bằng bao nhiêu?

b. Vì sao modified z-score không phù hợp trực tiếp?

c. Đề xuất hai baseline/rule thay thế.

### Bài 5 — Baseline theo ngữ cảnh

Một dịch vụ có median số request mỗi phút là 100 vào ban đêm và 1.000 vào giờ cao điểm.

a. Vì sao dùng một ngưỡng chung có thể gây vấn đề?

b. Đề xuất cách phân nhóm baseline.

c. Cần kiểm tra gì nếu một nhóm chỉ có rất ít mẫu lịch sử?

### Bài 6 — Domain rule và statistical rule

Một sensor có giới hạn nhiệt độ tối đa được nhóm kỹ thuật xác nhận là 85°C. Baseline robust của thiết bị có modified z-score cảnh báo khi nhiệt độ vượt 78°C.

a. Nếu nhiệt độ là 86°C nhưng modified z-score thấp, có nên bỏ qua cảnh báo không?

b. Nếu nhiệt độ là 80°C và modified z-score cao, nên diễn giải thế nào?

c. Phân biệt hard rule và soft statistical signal trong trường hợp này.

### Bài 7 — Rolling baseline

Một sự cố làm số lỗi tăng cao liên tục trong 3 giờ. Baseline rolling cập nhật mọi điểm mới ngay lập tức.

a. Baseline có thể thay đổi như thế nào?

b. Vì sao hệ thống có thể dần ngừng cảnh báo?

c. Nêu hai biện pháp kiểm soát cập nhật.

### Bài 8 — Đánh giá hệ thống

Một baseline tạo 200 cảnh báo/ngày. Rà soát cho thấy 30 cảnh báo là sự cố thật, 70 cảnh báo là false positive, còn 100 cảnh báo chưa được điều tra.

a. Tính precision trên phần đã được xác nhận.

b. Vì sao chưa thể kết luận precision toàn hệ thống là 30/200?

c. Đề xuất cách giảm alert fatigue mà không bỏ qua sự cố nghiêm trọng.

### Bài 9 — Đa biến

Hai feature CPU và nhiệt độ đều nằm trong khoảng bình thường khi xét riêng. Tuy nhiên, nhiệt độ cao khi CPU rất thấp là bất thường đối với một loại thiết bị.

a. Vì sao baseline đơn biến có thể bỏ sót?

b. Đề xuất một feature tương tác hoặc domain rule.

c. Nêu một phương pháp đa biến có thể cân nhắc.

### Gợi ý tự đối chiếu

1. (a) Median = 10. (b) Độ lệch tuyệt đối là 2, 1, 1, 0, 0, 1, 1, 2, 3; MAD = 1. (c) Modified z = 0,6745 × (18−10)/1 = 5,396. (d) Có, theo quy tắc 3,5; đây vẫn là ứng viên cần kiểm tra tải, phiên bản, sensor và bối cảnh.
2. (a) IQR = 36−20 = 16. (b) Lower fence = 20−24 = −4; upper fence = 36+24 = 60. (c) Có, vì 65 > 60. (d) Không; đây là outlier theo quy tắc thống kê, chưa chứng minh lỗi.
3. (a) Khoảng 99% quan sát tham chiếu không vượt Q99 theo quy ước quantile. (b) Phân phối tương lai có thể thay đổi hoặc có phụ thuộc/mùa vụ. (c) Tăng tải thực tế, thay đổi sản phẩm, thay đổi sensor/pipeline hoặc mùa vụ.
4. (a) Median = 0 và MAD = 0. (b) Mẫu số bằng 0. (c) Dùng rule số lỗi > 0 nếu phù hợp nghiệp vụ; dùng mô hình đếm/quantile hoặc tách có lỗi và số lượng lỗi.
5. (a) Ngưỡng chung có thể quá thấp cho giờ cao điểm và quá cao cho ban đêm. (b) Tạo baseline theo giờ hoặc trạng thái tải, có thể kết hợp ngày trong tuần. (c) Kiểm tra số mẫu tối thiểu, dùng baseline cấp cao hơn hoặc quy tắc miền.
6. (a) Không; hard limit 85°C đã được xác nhận có thể kích hoạt độc lập. (b) Đây là soft signal lệch so với baseline, cần điều tra dù chưa vượt hard limit. (c) Hard rule là giới hạn kỹ thuật đã xác nhận; modified z là tín hiệu thống kê theo lịch sử.
7. (a) Median/MAD có thể dịch theo chiều sự cố. (b) Sự cố bị đưa vào cửa sổ và trở thành một phần baseline. (c) Tạm ngừng cập nhật khi incident mở; chỉ cập nhật dữ liệu đã được xác nhận bình thường; giữ baseline version trước sự cố.
8. (a) Precision trên các cảnh báo đã rà soát = 30/(30+70) = 30%. (b) 100 cảnh báo chưa biết nhãn nên chưa thể tính precision toàn bộ. (c) Gộp alert theo incident, ưu tiên theo severity, dùng hard rules cho rủi ro nghiêm trọng và rà soát mẫu cảnh báo.
9. (a) Mỗi feature riêng lẻ bình thường nên không vượt ngưỡng marginal. (b) Tạo rule nhiệt độ cao AND CPU thấp theo thiết bị/trạng thái. (c) Robust covariance/Mahalanobis hoặc mô hình phát hiện bất thường đa biến phù hợp.

## 17. Checklist xây dựng baseline

- [ ] Đã xác định đơn vị quan sát và loại bất thường cần phát hiện?
- [ ] Đã xác định cửa sổ tham chiếu và trạng thái bình thường?
- [ ] Đã kiểm tra dữ liệu lỗi, missing, zero và sentinel?
- [ ] Đã xác định nhóm/ngữ cảnh cần baseline riêng?
- [ ] Đã tính median, MAD, IQR hoặc quantile phù hợp?
- [ ] Đã xử lý MAD/IQR bằng 0?
- [ ] Đã kiểm tra phân phối lệch, nhiều mode và mùa vụ?
- [ ] Đã phân biệt hard domain rules và soft statistical signals?
- [ ] Mỗi rule có đơn vị, phạm vi, nguồn ngưỡng, mức độ và chủ sở hữu?
- [ ] Baseline khi score lịch sử chỉ dùng dữ liệu có sẵn tại thời điểm đó?
- [ ] Đã kiểm tra alert rate, precision/recall hoặc rà soát chuyên gia?
- [ ] Đã xem chi phí false positives, false negatives và detection delay?
- [ ] Đã gộp các cảnh báo liên tiếp thành incident khi phù hợp?
- [ ] Có chính sách cập nhật để không học sự cố thành bình thường?
- [ ] Đã lưu phiên bản baseline, dữ liệu và quy tắc?
- [ ] Đã có kế hoạch theo dõi drift và rà soát định kỳ?

## 18. Tổng kết

Baseline là mô tả tham chiếu của hành vi thông thường trong một đơn vị, nhóm và bối cảnh xác định. Median, MAD, IQR và quantile giúp xây dựng ngưỡng bền vững hơn trước một số ngoại lệ, nhưng các ngưỡng như modified z-score 3,5 hay Tukey 1,5 IQR chỉ là quy tắc sàng lọc, không phải nhãn lỗi tuyệt đối.

Quy tắc miền bổ sung kiến thức về giới hạn hợp lệ, quan hệ giữa trường dữ liệu và điều kiện vận hành. Hard rule đã được xác nhận có thể kích hoạt độc lập; soft statistical signal nên được diễn giải cùng bối cảnh, mức độ kéo dài và chi phí cảnh báo. Baseline theo nhóm, thời gian và mùa vụ giúp giảm cảnh báo sai khi hành vi bình thường không đồng nhất.

Một hệ thống tốt cần đánh giá cả tỷ lệ cảnh báo, precision/recall khi có nhãn, detection delay, độ ổn định và khả năng điều tra. Baseline phải được cập nhật có kiểm soát, lưu phiên bản và tránh đưa sự cố chưa xác nhận vào trạng thái bình thường.

**Mục tiêu của baseline không phải gắn nhãn mọi điểm khác biệt là lỗi, mà là tạo một tham chiếu có thể giải thích để ưu tiên điều tra những tín hiệu đáng quan tâm trong đúng bối cảnh.**
