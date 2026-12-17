# Phát hiện ngoại lệ và phân biệt lỗi dữ liệu với trường hợp hiếm có giá trị

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **giá trị ngoại lệ (outlier)** theo thống kê, **quan sát bất thường (anomaly)** theo ngữ cảnh và **lỗi dữ liệu** do thu thập, đo lường hoặc xử lý sai.
2. Nhận diện ngoại lệ đơn biến, đa biến, theo ngữ cảnh và theo chuỗi sự kiện.
3. Dùng kiểm tra miền nghiệp vụ, IQR, robust z-score/MAD, biểu đồ và mô hình phát hiện bất thường như Isolation Forest để tạo **ứng viên cần điều tra**.
4. Quyết định khi nào cần giữ nguyên, sửa từ nguồn, đánh dấu, cách ly hoặc loại một bản ghi có bằng chứng; tránh tự động xóa trường hợp hiếm nhưng hợp lệ.
5. Đặt quy trình phát hiện ngoại lệ trong pipeline tiền xử lý mà không gây rò rỉ dữ liệu hoặc làm thay đổi sai phân phối của train, validation và test.
6. Đánh giá hiệu quả phát hiện bằng nhãn xác minh khi có, hoặc bằng quy trình rà soát top-k và chi phí cảnh báo khi chưa có nhãn.

Bài thuộc chương **Tiền xử lý dữ liệu** của module **AI_MACHINE_LEARNING**. Trong quy trình chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình cổ điển, việc xử lý ngoại lệ có thể ảnh hưởng mạnh đến kết quả. Mục tiêu không phải làm cho dữ liệu “đẹp” bằng cách xóa mọi điểm khác biệt, mà là xác định **điểm nào sai, điểm nào hợp lệ nhưng hiếm, và điểm nào bất thường cần xem xét**.

## 1. Một giá trị rất lớn có phải là lỗi?

Giả sử một nền tảng học tập ghi nhận tổng thời gian luyện tập của mỗi người học trong một ngày:

| Người học | Phút luyện tập trong ngày | Nhận xét ban đầu |
|---|---:|---|
| A | 18 | Phổ biến |
| B | 24 | Phổ biến |
| C | 31 | Phổ biến |
| D | 42 | Phổ biến |
| E | 240 | Rất lớn so với phần lớn bản ghi |

Giá trị 240 phút (4 giờ) có thể có nhiều nguyên nhân:

- Người học thực sự luyện tập tập trung trong một buổi dài trước kỳ thi.
- Hệ thống tính cả thời gian tab trình duyệt mở nhưng người học không tương tác.
- Hai thiết bị ghi nhận cùng một khoảng thời gian và bị cộng trùng.
- Đơn vị phút bị nhầm thành giây hoặc ngược lại ở một nguồn.

Chỉ nhìn con số 240, ta **chưa biết nguyên nhân nào đúng**. Một phương pháp thống kê có thể đánh dấu E là ngoại lệ; nhưng việc đánh dấu không chứng minh bản ghi sai. Cần đối chiếu định nghĩa chỉ số, log sự kiện, thời điểm, nguồn và những trường liên quan.

Ba khái niệm cần tách:

- **Outlier:** quan sát khác biệt rõ so với phần lớn dữ liệu theo một tiêu chí thống kê.
- **Anomaly:** quan sát hoặc mẫu hành vi bất thường trong một ngữ cảnh và mục tiêu cụ thể.
- **Data error:** dữ liệu sai so với sự kiện thực hoặc hợp đồng dữ liệu do lỗi ghi nhận, đo lường, chuyển đổi, ghép nối hay nhập liệu.

Một lỗi dữ liệu có thể tạo ra outlier, nhưng **không phải outlier nào cũng là lỗi**. Một trường hợp hiếm hợp lệ cũng có thể là anomaly đáng chú ý mà ta vẫn phải giữ lại.

## 2. Phân loại ngoại lệ và bất thường

### Ngoại lệ đơn biến (univariate outlier)

Một giá trị cực lớn hoặc cực nhỏ trên **một đặc trưng** so với phân phối của chính đặc trưng ấy. Ví dụ, thời gian luyện tập trong ngày cao hơn phần lớn người học.

### Ngoại lệ đa biến (multivariate outlier)

Từng giá trị riêng lẻ có thể hợp lệ, nhưng **tổ hợp** của chúng hiếm hoặc không phù hợp. Ví dụ:

- 2 phiên học, tổng thời gian 1.300 phút và 1.250 câu trả lời.
- Điểm quiz rất cao trong khi số câu đã làm bằng 0.
- Ngày hoàn thành học phần sớm hơn ngày đăng ký.

Một tổ hợp hiếm có thể là lỗi ghép dữ liệu, nhưng cũng có thể là một kiểu hành vi đặc biệt; cần kiểm tra quy tắc miền và quan hệ giữa các trường.

### Bất thường theo ngữ cảnh (contextual anomaly)

Một giá trị chỉ bất thường khi xét **điều kiện đi kèm**:

- 240 phút luyện tập có thể bình thường trong tuần ôn thi nhưng hiếm ở tuần đầu của khóa.
- Một lượng hoạt động lớn có thể bình thường ở lớp chuyên sâu nhưng bất thường trong nhóm học viên mới.
- Một thời điểm truy cập có thể bình thường theo múi giờ địa phương của người học nhưng bất thường nếu hệ thống diễn giải nhầm sang UTC.

Vì vậy, so sánh toàn bộ dữ liệu với một ngưỡng duy nhất có thể tạo nhiều cảnh báo sai.

### Bất thường theo nhóm/chuỗi (collective anomaly)

Không một sự kiện riêng lẻ nào quá lạ, nhưng **cả chuỗi hoặc nhóm sự kiện** có cấu trúc khác thường. Ví dụ:

- Nhiều lần gửi đáp án liên tiếp trong khoảng thời gian rất ngắn.
- Hàng loạt phiên học giống hệt nhau sau một lần đồng bộ.
- Một chuỗi sự kiện đi ngược thứ tự quy trình (kết quả được ghi trước khi bắt đầu).

Muốn phát hiện dạng này, cần biểu diễn thứ tự, khoảng cách thời gian hoặc quan hệ giữa sự kiện; chỉ xem từng dòng độc lập có thể bỏ sót.

## 3. Phân biệt lỗi dữ liệu với trường hợp hiếm hợp lệ

Không nên dùng một ngưỡng thống kê làm định nghĩa lỗi. Hãy đối chiếu nhiều lớp bằng chứng:

| Dấu hiệu | Có thể là lỗi dữ liệu khi... | Có thể là trường hợp hiếm hợp lệ khi... |
|---|---|---|
| Giá trị vượt ngưỡng | Vi phạm giới hạn vật lý/nghiệp vụ đã xác nhận | Chỉ vượt vùng thường gặp, nhưng vẫn được phép |
| Thời lượng rất dài | Do phiên không đóng, cộng trùng hoặc sai đơn vị | Có log tương tác liên tục và định nghĩa cho phép |
| Điểm số rất cao | Sai thang điểm hoặc ghép nhầm bài | Có điểm thưởng hoặc bài thi đặc biệt được xác minh |
| Số lần thử rất lớn | Sự kiện bị phát lại nhiều lần do retry | Người học thực sự luyện tập nhiều lần |
| Danh mục hiếm | Mã không tồn tại trong schema hoặc bị gõ sai | Danh mục mới hợp lệ hoặc nhóm người dùng nhỏ |
| Tổ hợp hiếm | Hai bảng ghép sai khóa hoặc sai thời điểm | Hành vi đặc thù nhưng có nguồn gốc rõ ràng |
| Giá trị âm | Đại lượng được định nghĩa không âm | Đại lượng có thể âm theo nghiệp vụ, ví dụ số dư điều chỉnh hoặc sai số có dấu |

### Ba câu hỏi trước khi sửa hoặc loại dữ liệu

1. **Giá trị này có thể xảy ra theo định nghĩa nghiệp vụ không?** Kiểm tra đơn vị, miền, quy tắc và ngoại lệ được chấp nhận.
2. **Nguồn dữ liệu có bằng chứng ghi nhận đáng tin không?** Đối chiếu ID sự kiện, log gốc, dấu thời gian, nguồn nhập và lịch sử chuyển đổi.
3. **Nếu thay đổi bản ghi, có làm sai câu hỏi mô hình cần trả lời không?** Ví dụ, xóa người học có thời gian luyện tập rất dài có thể khiến mô hình đánh giá thấp nhóm học chuyên sâu.

Nếu chưa có đủ bằng chứng, trạng thái phù hợp thường là **flag/quarantine để rà soát**, không tự sửa thành một giá trị “trông hợp lý”.

## 4. Kiểm tra quy tắc miền trước khi dùng thống kê

Quy tắc nghiệp vụ thường phát hiện lỗi chắc chắn tốt hơn một thuật toán bất thường tổng quát:

| Trường | Quy tắc cần xác nhận | Ví dụ cần điều tra |
|---|---|---|
| Điểm quiz | Trong khoảng 0–100 nếu thang điểm được định nghĩa như vậy | 135 điểm, trừ khi có điểm thưởng hợp lệ |
| Số câu trả lời | Số nguyên không âm | -3 câu |
| Số ngày hoạt động trong tuần | Từ 0 đến 7 nếu đếm ngày lịch phân biệt | 9 ngày |
| Thời lượng một ngày | Không quá 1.440 phút nếu là thời gian đồng hồ đã loại trùng | 1.700 phút |
| Thời điểm hoàn thành | Không trước thời điểm đăng ký nếu quy trình không cho phép | Hoàn thành trước khi bắt đầu |
| Khóa ngoại | ID tham chiếu phải tồn tại và đúng quan hệ | Bản ghi gắn với learner_id không có trong bảng người học |
| Tính duy nhất | Event ID duy nhất theo hợp đồng | Một sự kiện bị ghi lặp |

**Giới hạn phải gắn với định nghĩa trường.** Nếu “tổng thời lượng” được cộng từ nhiều thiết bị có thể hoạt động đồng thời, giới hạn 1.440 phút/ngày không còn hiển nhiên đúng. Nếu điểm có bonus, giới hạn 100 cần được điều chỉnh. Quy tắc miền phải do người hiểu nghiệp vụ xác nhận, không suy ra từ min/max quan sát.

### Các kiểm tra chéo (cross-field validation)

Ngoài kiểm tra từng cột, kiểm tra quan hệ:

- \`end_time >= start_time\`.
- \`completed_at >= enrolled_at\`.
- Nếu \`attempt_count = 0\`, không nên có \`correct_answers > 0\`.
- Nếu một phiên được đánh dấu \`cancelled\`, không nên có thời điểm hoàn tất hợp lệ trừ khi trạng thái cho phép.
- Nếu \`active_days_7d = 0\`, tổng phút hoạt động phải bằng 0 **chỉ khi định nghĩa hai trường dùng cùng nguồn và cùng cửa sổ**.

Một bản ghi vi phạm cross-field có thể là lỗi ghép, lệch múi giờ, định nghĩa không đồng nhất hoặc ngoại lệ nghiệp vụ. Cần giữ lại **mã quy tắc vi phạm** để tìm nguyên nhân.

## 5. Phát hiện ngoại lệ bằng thống kê đơn giản

### IQR và quy tắc Tukey

Với một biến số, gọi \(Q_1\) và \(Q_3\) là phân vị 25% và 75%; khoảng tứ phân vị:

\[
IQR=Q_3-Q_1.
\]

Quy tắc Tukey thường đánh dấu ứng viên ngoài khoảng:

\[
\boxed{[Q_1-1{,}5IQR,\;Q_3+1{,}5IQR].}
\]

Giá trị ngoài khoảng được gọi là **potential outlier** theo quy tắc này. Nó không tự động là lỗi. Hệ số 1,5 là quy ước khám phá; trong một số biểu đồ có thể dùng 3 IQR để đánh dấu ngoại lệ xa hơn, nhưng không có một ngưỡng phù hợp cho mọi phân phối.

Ưu điểm:

- Ít nhạy với một số giá trị cực đoan hơn mean và standard deviation.
- Dễ giải thích và tính nhanh.
- Hữu ích cho EDA ban đầu.

Giới hạn:

- Không mô hình hóa quan hệ giữa nhiều biến.
- Có thể đánh dấu nhiều điểm ở phân phối lệch phải hoặc có nhiều nhóm tự nhiên.
- Nếu dữ liệu rất ít hoặc nhiều giá trị trùng, phân vị có thể không ổn định.

### Z-score chuẩn

Với trung bình \(\bar x\) và độ lệch chuẩn \(s\):

\[
z_i=\frac{x_i-\bar x}{s}.
\]

Một quy tắc khám phá thường dùng \(|z_i|>3\). Cách này phù hợp hơn khi phân phối gần chuẩn, không có đuôi quá nặng và mean/standard deviation có ý nghĩa. Với dữ liệu lệch hoặc có outlier lớn, chính outlier có thể kéo mean và standard deviation khiến z-score che mất nó.

### Robust z-score bằng MAD

Median Absolute Deviation:

\[
MAD=\operatorname{median}_i|x_i-\operatorname{median}(x)|.
\]

Robust z-score:

\[
\boxed{z_i^{robust}
=0{,}6745\frac{x_i-\operatorname{median}(x)}{MAD}.}
\]

Hệ số 0,6745 giúp hiệu chỉnh MAD để có thang gần độ lệch chuẩn khi dữ liệu chuẩn. Một ngưỡng như \(|z_i^{robust}|>3{,}5\) thường dùng để **đánh dấu ứng viên**, không phải quy tắc xóa. Nếu \(MAD=0\), công thức không xác định; cần xử lý riêng, chẳng hạn báo trường gần như hằng số, dùng IQR hoặc quy tắc miền.

### Ví dụ tính tay

Xét thời lượng luyện tập (phút) trong 13 ngày/người học:

\[
18,20,21,22,23,24,25,26,27,29,31,35,240.
\]

Theo cách tính phân vị nội suy tuyến tính phổ biến:

- \(Q_1=22\), \(Q_3=29\).
- \(IQR=29-22=7\).
- Cận trên Tukey \(=29+1{,}5\times7=39{,}5\).

Giá trị **240 phút** vượt 39,5 và được đánh dấu là ứng viên ngoại lệ. Tuy nhiên, nó có thể là một ngày học chuyên sâu thật; cần xem log tương tác, quy tắc tính thời lượng và các trường liên quan trước khi quyết định.

## 6. Nhìn vào hình dạng và ngữ cảnh thay vì chỉ một ngưỡng

Một phân phối có thể:

- **Lệch phải:** thời lượng học thường thấp, một số người học rất lâu.
- **Nhiều đỉnh:** có nhóm học ít và nhóm học nhiều.
- **Có đuôi nặng:** các giá trị cực lớn xuất hiện thường xuyên hơn giả định chuẩn.
- **Thay đổi theo mùa:** tuần thi khác tuần đầu khóa.
- **Có cụm riêng:** lớp học chuyên sâu có hành vi khác lớp nhập môn.

Các biểu đồ hữu ích:

| Biểu đồ | Dùng để xem | Cẩn trọng |
|---|---|---|
| Histogram | Hình dạng phân phối và đuôi | Kết quả phụ thuộc độ rộng bin |
| Box plot | Median, IQR, điểm ngoài whisker | Whisker không phải giới hạn hợp lệ |
| Violin/KDE | Mật độ và nhiều đỉnh | KDE có thể làm mượt quá mức |
| ECDF | Tỷ lệ quan sát nhỏ hơn hoặc bằng một giá trị | Cần so sánh theo cùng quần thể/ngữ cảnh |
| Scatter plot | Quan hệ đa biến, cụm và điểm tách biệt | Chỉ nhìn hai chiều có thể bỏ lỡ cấu trúc khác |
| Time series | Bất thường theo thời gian, bước nhảy và chuỗi | Cần chú ý mùa vụ và khoảng thời gian thiếu log |

Nên phân tích theo **cohort, loại khóa, thiết bị, giai đoạn học hoặc nhóm có ý nghĩa nghiệp vụ** khi các nhóm có cơ chế sinh dữ liệu khác nhau. Không dùng nhóm nhạy cảm hoặc dữ liệu cá nhân vượt mục đích được phép chỉ để giải thích ngoại lệ.

## 7. Phát hiện ngoại lệ đa biến và theo ngữ cảnh

Một bản ghi có thể nằm trong khoảng bình thường của từng cột nhưng có tổ hợp bất thường. Ví dụ:

| Bản ghi | Phút học | Số lần gửi đáp án | Số ngày hoạt động | Nhận xét |
|---|---:|---:|---:|---|
| A | 120 | 25 | 5 | Có thể bình thường |
| B | 120 | 0 | 5 | Cần kiểm tra định nghĩa: có thời gian học nhưng không gửi đáp án |
| C | 15 | 180 | 1 | Số lần gửi rất cao so với thời lượng |
| D | 240 | 90 | 7 | Có thể là người học chuyên sâu hoặc log bị cộng trùng |

Các phương pháp đơn biến có thể không phát hiện B hoặc C nếu từng giá trị riêng lẻ vẫn nằm trong vùng phổ biến. Có thể dùng:

- **Scatter plot/pair plot:** khám phá tổ hợp và cụm.
- **Mahalanobis distance:** đo khoảng cách đa biến có tính đến covariance, hữu ích khi giả định hình dạng phân phối phù hợp; nhạy với covariance bị ảnh hưởng bởi outlier.
- **Local Outlier Factor (LOF):** so mật độ cục bộ của một điểm với láng giềng; cần chọn số láng giềng và scale đặc trưng hợp lý.
- **Isolation Forest:** cô lập điểm bằng các phép chia ngẫu nhiên; điểm dễ bị cô lập thường có anomaly score cao hơn theo quy ước của mô hình.
- **One-Class SVM:** học vùng bao quanh dữ liệu được xem là bình thường; nhạy với kernel, tham số và scale.

### Contextual anomaly cần nhóm tham chiếu đúng

Để đánh giá 240 phút có bất thường hay không, có thể so với:

- Người học cùng loại khóa và cùng giai đoạn.
- Tuần thường so với tuần thi.
- Thời lượng có tương tác thực so với thời gian tab mở.
- Phân phối của chính người học qua những tuần trước, nếu đủ lịch sử.

Không nên dùng dữ liệu tương lai để xác định nhóm tham chiếu nếu hệ thống phải phát hiện tại thời điểm hiện tại. Ngữ cảnh phải được tính từ **thông tin sẵn có tại thời điểm phát hiện**.

## 8. Dùng Isolation Forest và LOF đúng mục đích

### Isolation Forest

Isolation Forest xây dựng nhiều cây bằng cách chọn ngẫu nhiên đặc trưng và điểm chia. Các quan sát dễ bị cô lập qua ít bước thường được xem là bất thường hơn.

Ưu điểm:

- Có thể xử lý nhiều đặc trưng số mà không cần nhãn bất thường.
- Không đòi hỏi phân phối chuẩn.
- Hữu ích để xếp hạng ứng viên cần điều tra trong dữ liệu nhiều chiều.

Giới hạn:

- Không giải thích được một điểm sai ở trường nào chỉ từ nhãn outlier.
- Kết quả phụ thuộc tập dữ liệu dùng để fit và tham số.
- Điểm hiếm nhưng hợp lệ có thể bị đánh dấu.
- Tham số \`contamination\` chủ yếu giúp đặt ngưỡng phân loại theo tỷ lệ outlier dự kiến; nó **không chứng minh** tỷ lệ lỗi thật của dữ liệu.

### Local Outlier Factor

LOF so mật độ cục bộ của điểm với mật độ láng giềng. Một điểm có mật độ thấp đáng kể so với khu vực lân cận có thể được xem là bất thường.

LOF hữu ích khi dữ liệu có các cụm với mật độ khác nhau, nhưng:

- Cần chọn \`n_neighbors\`.
- Khoảng cách phụ thuộc scale; thường cần chuẩn hóa/robust scaling phù hợp.
- Dữ liệu ít, nhiều chiều hoặc có nhiều category mã hóa có thể làm khoảng cách kém ý nghĩa.
- Cần phân biệt chế độ \`novelty\` khi chấm dữ liệu mới với chế độ phát hiện trên tập đã fit.

**Không có mô hình phát hiện ngoại lệ nào tự phân biệt được lỗi nhập liệu với một người học hiếm nhưng hợp lệ.** Thuật toán chỉ tạo điểm hoặc cờ dựa trên cấu trúc dữ liệu; quyết định xử lý vẫn cần quy tắc miền và xác minh.

## 9. Quy trình xử lý một ứng viên ngoại lệ

~~~mermaid
flowchart TD
    A["Bản ghi đầu vào"] --> B["Kiểm tra schema, miền và quan hệ trường"]
    B --> C{"Vi phạm quy tắc chắc chắn?"}
    C -->|"Có"| D["Đối chiếu nguồn, ID, đơn vị, lịch sử"]
    D --> E{"Có bằng chứng lỗi?"}
    E -->|"Có"| F["Sửa từ nguồn / quarantine / loại theo chính sách"]
    E -->|"Chưa rõ"| G["Giữ cờ, chuyển rà soát"]
    C -->|"Không"| H["Thống kê hoặc mô hình anomaly detection"]
    H --> I{"Điểm bất thường cao?"}
    I -->|"Không"| J["Giữ bản ghi, theo dõi"]
    I -->|"Có"| K["Kiểm tra ngữ cảnh và bằng chứng nghiệp vụ"]
    K --> L{"Hiếm nhưng hợp lệ?"}
    L -->|"Có"| M["Giữ lại, có thể gắn nhãn rare case"]
    L -->|"Không/Chưa xác minh"| G
~~~

Một quy trình thực tế:

1. **Phát hiện:** quy tắc miền, IQR/MAD, mô hình bất thường hoặc giám sát drift tạo ứng viên.
2. **Ghi nhận:** lưu ID, trường bị đánh dấu, phương pháp, ngưỡng, phiên bản và thời điểm.
3. **Xác minh:** đối chiếu nguồn gốc, đơn vị, timestamp, sự kiện liên quan và định nghĩa nghiệp vụ.
4. **Phân loại:** lỗi xác nhận, hiếm hợp lệ, bất thường có ý nghĩa, hoặc chưa đủ bằng chứng.
5. **Xử lý:** sửa từ nguồn, cách ly, giữ nguyên, thêm nhãn/flag hoặc loại theo chính sách có tài liệu.
6. **Theo dõi:** đo tỷ lệ từng loại và xem quyết định có gây mất một nhóm quan trọng hay không.

### Các hành động không tương đương

| Hành động | Khi nào phù hợp | Rủi ro nếu dùng sai |
|---|---|---|
| **Giữ nguyên** | Hiếm nhưng hợp lệ, có bằng chứng | Có thể ảnh hưởng mô hình nhạy với đuôi phân phối, cần đánh giá |
| **Gắn cờ** | Cần phân tích riêng hoặc dùng làm feature chất lượng | Mô hình có thể học shortcut nếu cờ phản ánh quy trình thu thập |
| **Sửa từ nguồn** | Có bằng chứng lỗi và giá trị đúng được xác minh | Điền giá trị phỏng đoán làm sai sự thật |
| **Quarantine** | Chưa đủ bằng chứng, cần người phụ trách xem xét | Giảm số mẫu khả dụng; phải theo dõi tỷ lệ và thời gian xử lý |
| **Loại khỏi tập huấn luyện** | Bản ghi sai/không phù hợp định nghĩa, theo chính sách được duyệt | Có thể tạo selection bias nếu loại có hệ thống một nhóm |
| **Winsorize/cap** | Có lý do nghiệp vụ/statistical và đã kiểm chứng tác động | Làm mất độ lớn thật của các trường hợp hiếm |
| **Biến đổi log/robust scaling** | Phân phối lệch, cần giảm ảnh hưởng scale | Không sửa lỗi nguồn và có thể đổi ý nghĩa diễn giải |

## 10. Đặt phát hiện ngoại lệ vào pipeline tiền xử lý

Một pipeline hợp lý có thể gồm:

1. Kiểm tra schema và quy tắc cứng.
2. Tạo báo cáo bản ghi vi phạm, xử lý nguồn sai theo quy trình.
3. Chia train/validation/test theo đơn vị và thời gian phù hợp.
4. Fit bộ biến đổi và detector cần học từ dữ liệu **chỉ trên train**.
5. Dùng cùng phép biến đổi đã fit để chấm validation/test và dữ liệu mới.
6. Đánh giá tác động của chính sách giữ, flag, quarantine hoặc loại đối với chất lượng dự báo.

### Vì sao không được fit detector trên toàn bộ dữ liệu?

Nếu Isolation Forest hoặc ngưỡng phân vị được fit trên train + validation + test, thông tin phân phối từ tập đánh giá đã tham gia xác định những điểm bị xem là bất thường. Điều này có thể làm nhiễm quy trình đánh giá.

Quy tắc:

- **Train:** học imputer, scaler, ngưỡng thống kê và detector.
- **Validation:** chọn tham số/ngưỡng cảnh báo và chính sách xử lý.
- **Test:** đánh giá cuối theo chính sách đã cố định; không dùng để điều chỉnh ngưỡng rồi lại báo metric trên chính test đó.
- **Production:** áp dụng đối tượng/định nghĩa đã phát hành, đồng thời giám sát drift và kiểm tra lại theo quy trình.

Đối với dữ liệu theo thời gian, detector tham chiếu nên được fit trên giai đoạn quá khứ và đánh giá trên giai đoạn sau, không xáo trộn các bản ghi tương lai vào tập train.

## 11. Ví dụ Python: IQR, MAD và Isolation Forest

Ví dụ sử dụng **Python, pandas, NumPy và scikit-learn**. Các con số chỉ minh họa. Không chạy mô hình trên một giá trị ngoại lệ duy nhất rồi kết luận lỗi.

### A. Tính IQR và robust z-score

~~~python
import numpy as np
import pandas as pd

minutes = pd.Series(
    [18, 20, 21, 22, 23, 24, 25, 26, 27, 29, 31, 35, 240],
    name="study_minutes",
)

q1, q3 = minutes.quantile([0.25, 0.75])
iqr = q3 - q1
lower_fence = q1 - 1.5 * iqr
upper_fence = q3 + 1.5 * iqr
iqr_flag = (minutes < lower_fence) | (minutes > upper_fence)

median = minutes.median()
mad = (minutes - median).abs().median()
if mad > 0:
    robust_z = 0.6745 * (minutes - median) / mad
    mad_flag = robust_z.abs() > 3.5
else:
    robust_z = pd.Series(np.nan, index=minutes.index)
    mad_flag = pd.Series(False, index=minutes.index)

report = pd.DataFrame({
    "study_minutes": minutes,
    "iqr_flag": iqr_flag,
    "robust_z": robust_z,
    "mad_flag": mad_flag,
})
print("Q1, Q3, IQR:", q1, q3, iqr)
print("Tukey fences:", lower_fence, upper_fence)
print(report)
~~~

Giá trị 240 được đánh dấu bởi cả IQR và robust z-score trong bộ số liệu này. Kết quả chỉ nói **240 khác biệt so với 12 giá trị còn lại**; chưa nói đó là log lỗi hay buổi học thật.

### B. Tách kiểm tra cứng khỏi mô hình bất thường

~~~python
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline

# Ví dụ dữ liệu có nhiều người học; mỗi dòng là một cohort snapshot.
rng = np.random.default_rng(21)
n = 1200
data = pd.DataFrame({
    "active_minutes_7d": rng.lognormal(mean=3.2, sigma=0.55, size=n),
    "attempts_7d": rng.poisson(lam=14, size=n),
    "active_days_7d": rng.integers(0, 8, size=n),
})

# Thêm một trường hợp hiếm nhưng có thể hợp lệ và một lỗi rõ ràng.
data.loc[0, ["active_minutes_7d", "attempts_7d", "active_days_7d"]] = [
    900, 110, 7
]
data.loc[1, "active_minutes_7d"] = -12

# 1. Quy tắc cứng dựa trên định nghĩa dữ liệu:
# active_days là số ngày lịch phân biệt trong cửa sổ 7 ngày.
# active_minutes_7d phải không âm. Giới hạn trên phải do nghiệp vụ
# xác nhận; ví dụ dưới dùng 7*24*60 nếu là thời gian không trùng lặp.
hard_invalid = (
    (data["active_minutes_7d"] < 0)
    | (data["active_days_7d"] < 0)
    | (data["active_days_7d"] > 7)
    | (data["attempts_7d"] < 0)
)

valid_for_review = data.loc[~hard_invalid].copy()

# 2. Chia theo thời gian/nhóm trong hệ thống thực tế.
# Ở ví dụ nhỏ, giả sử index đã được sắp theo snapshot thời gian.
features = [
    "active_minutes_7d",
    "attempts_7d",
    "active_days_7d",
]
cut = int(len(valid_for_review) * 0.75)
train = valid_for_review.iloc[:cut].copy()
current = valid_for_review.iloc[cut:].copy()

# 3. Fit imputer và Isolation Forest trên train בלבד.
detector = make_pipeline(
    SimpleImputer(strategy="median"),
    IsolationForest(
        n_estimators=300,
        contamination="auto",
        random_state=21,
    ),
)
detector.fit(train[features])

# predict: -1 là ứng viên bất thường, +1 là bình thường.
current["anomaly_flag"] = detector.predict(current[features]) == -1
# decision_function càng thấp thì càng bất thường theo quy ước sklearn.
current["normality_score"] = detector.decision_function(current[features])

print("Số vi phạm quy tắc cứng:", int(hard_invalid.sum()))
print("Số ứng viên anomaly:", int(current["anomaly_flag"].sum()))
print(current.loc[current["anomaly_flag"]].head())
~~~

Pipeline sử dụng \`SimpleImputer\` để xử lý missing theo thống kê train, rồi Isolation Forest fit trên phần train. **Ví dụ chia theo index chỉ minh họa cấu trúc**; dữ liệu thực cần sắp theo timestamp và chia theo người học/cohort để đúng mục tiêu đánh giá. Nếu một người có nhiều snapshot, phải tránh để cùng người rơi vào cả train và test khi mục tiêu là người học chưa thấy.

Các điểm cần hiểu:

- Quy tắc cứng phát hiện \`active_minutes_7d < 0\` là vi phạm định nghĩa, còn Isolation Forest đánh dấu những điểm **khác thường về mặt cấu trúc**.
- Dòng có 900 phút, 110 lần thử và 7 ngày hoạt động là ứng viên cần xác minh; không tự động loại.
- \`contamination="auto"\` không phải tỷ lệ lỗi đã biết. Nếu đặt \`contamination=0.02\`, mô hình dùng giả định/ngưỡng theo tỷ lệ outlier dự kiến; nó không chứng minh đúng 2% bản ghi là lỗi.
- \`decision_function\` thấp biểu thị bất thường hơn trong quy ước scikit-learn; không phải xác suất bản ghi bị lỗi.
- Khi gán cột vào DataFrame con, cần tránh cảnh báo chained assignment trong mã sản phẩm; có thể dùng \`.copy()\` và gán theo cách rõ ràng như ví dụ.

## 12. Đánh giá phát hiện ngoại lệ

### Khi có nhãn xác minh

Nếu chuyên gia đã xác nhận một số bản ghi là lỗi/bất thường:

- **Precision:** trong số các bản ghi bị đánh dấu, bao nhiêu bản ghi thật sự cần xử lý?
- **Recall:** trong số các bản ghi cần xử lý đã biết, phát hiện được bao nhiêu?
- **F1:** trung bình điều hòa của precision và recall.
- **PR-AUC:** hữu ích khi lỗi/bất thường rất hiếm.
- **False alarms per 1.000 records/day:** số cảnh báo sai theo quy mô vận hành.

Accuracy có thể gây hiểu nhầm. Nếu chỉ 0,1% bản ghi là lỗi, mô hình luôn dự đoán “bình thường” có accuracy 99,9% nhưng không phát hiện được lỗi nào.

### Khi không có nhãn đầy đủ

Không thể tính precision/recall đáng tin nếu không biết bản ghi nào thật sự sai. Có thể:

1. Rà soát thủ công **top-k** điểm bất thường và đo tỷ lệ được xác nhận hữu ích.
2. Lấy mẫu ngẫu nhiên cả nhóm được đánh dấu lẫn nhóm không bị đánh dấu để ước lượng bỏ sót.
3. Theo dõi số cảnh báo/ngày và thời gian xử lý của người phụ trách.
4. Kiểm tra độ ổn định của danh sách ứng viên khi thay seed, thời kỳ hoặc một phần dữ liệu.
5. Dùng dữ liệu tổng hợp/perturbation để kiểm tra khả năng phát hiện những lỗi đã biết, nhưng không coi dữ liệu giả là bằng chứng về hiệu năng thực tế.

### Đánh giá tác động lên mô hình dự đoán

Nếu phát hiện ngoại lệ trong pipeline huấn luyện mô hình phân loại/hồi quy, hãy so sánh các cấu hình:

| Cấu hình | Cách xử lý | Điều cần quan sát |
|---|---|---|
| Baseline | Giữ mọi bản ghi hợp lệ | Chất lượng và độ ổn định ban đầu |
| Rule-filtered | Chỉ loại bản ghi vi phạm quy tắc đã xác minh | Tác động của lỗi dữ liệu thực |
| Flagged | Giữ bản ghi và thêm cờ/feature chất lượng | Mô hình có tận dụng tín hiệu phù hợp hay học shortcut? |
| Robust | Dùng robust scaling, loss hoặc mô hình ít nhạy với cực trị | Độ ổn định trên trường hợp hiếm |
| Winsorized/capped | Giới hạn đuôi theo ngưỡng được chọn trên train | Metric thay đổi ra sao và nhóm nào bị ảnh hưởng? |

So sánh trên **cùng cách chia dữ liệu**, cùng metric, và báo cáo riêng theo nhóm. Không dùng test để tìm ngưỡng cắt rồi lại báo cáo chất lượng trên chính test.

## 13. Các quyết định tiền xử lý và tác động phụ

### Giữ trường hợp hiếm

Phù hợp khi có bằng chứng dữ liệu hợp lệ và trường hợp đó thuộc quần thể mục tiêu. Có thể cần:

- Robust scaler thay vì standard scaler nếu cực trị ảnh hưởng mạnh.
- Biến đổi \(\log(1+x)\) cho đại lượng không âm, lệch phải (nếu ý nghĩa và số 0 phù hợp).
- Phân tích riêng nhóm/cohort nếu có nhiều cơ chế sinh dữ liệu.
- Báo cáo metric và sai số trên nhóm hiếm.

Biến đổi log không được dùng trực tiếp cho giá trị âm nếu chưa xác định phép biến đổi phù hợp; không biến đổi chỉ để histogram trông cân đối.

### Sửa giá trị

Chỉ sửa khi có **nguồn đúng để đối chiếu**, ví dụ đơn vị bị nhân 60 do lỗi chuyển đổi được xác nhận. Không thay mọi giá trị cao bằng percentile 99 chỉ vì chúng nằm ngoài phân phối thường gặp.

### Capping/Winsorization

Có thể giới hạn giá trị tại percentile đã chọn để giảm ảnh hưởng của đuôi lên một số mô hình nhạy cảm. Ngưỡng phải:

- Được tính trên train.
- Được lưu trong pipeline/metadata.
- Áp dụng nhất quán lên validation/test/production.
- Được đánh giá xem có làm mất tín hiệu của nhóm hợp lệ hay không.

### Loại bản ghi

Loại khi bản ghi **không thể sửa và không thuộc định nghĩa dữ liệu cần học**, hoặc chính sách quy định rõ. Cần ghi số lượng, nguyên nhân, thời điểm và nhóm bị ảnh hưởng. Nếu lỗi xảy ra chủ yếu ở một thiết bị hoặc cohort, loại toàn bộ có thể tạo selection bias.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Điểm ngoài whisker là dữ liệu sai.” | Whisker chỉ đánh dấu ứng viên theo quy tắc thống kê; cần xác minh nguồn và nghiệp vụ. |
| “Mọi outlier đều phải xóa trước khi train.” | Trường hợp hiếm hợp lệ có thể chứa thông tin quan trọng về quần thể mục tiêu. |
| “Một giá trị âm luôn là lỗi.” | Chỉ đúng khi trường được định nghĩa không âm; có đại lượng hợp lệ mang dấu. |
| “Isolation Forest cho biết xác suất dữ liệu sai.” | Nó tạo điểm/nhãn bất thường theo cấu trúc đã học, không xác định nguyên nhân hay xác suất lỗi đã hiệu chỉnh. |
| “Contamination bằng 2% nghĩa là đúng 2% bản ghi sai.” | Đây là tham số ngưỡng/tỷ lệ outlier dự kiến của phương pháp, không phải tỷ lệ lỗi được xác minh. |
| “IQR và MAD phát hiện được bất thường đa biến.” | Hai cách cơ bản trên từng cột; tổ hợp nhiều biến cần phương pháp đa biến hoặc kiểm tra quan hệ. |
| “Cứ cap tại percentile 99 là an toàn.” | Capping có thể xóa khác biệt thật và thay đổi phân phối; ngưỡng phải được học trên train và đánh giá. |
| “Mô hình phát hiện anomaly fit trên toàn bộ dữ liệu sẽ tốt hơn.” | Làm nhiễm validation/test; cần fit theo thiết kế split và mục tiêu triển khai. |
| “Không bị detector đánh dấu nghĩa là bản ghi chắc chắn đúng.” | Detector có false negative; quy tắc nguồn và kiểm toán vẫn cần thiết. |
| “Hiếm và bất thường có nghĩa giống nhau.” | Hiếm là tần suất; bất thường phụ thuộc ngữ cảnh, mục tiêu và hậu quả. |
| “Xóa mọi bản ghi chưa xác minh là cách an toàn.” | Có thể tạo thiên lệch chọn mẫu; thường nên quarantine và đo tỷ lệ trước khi loại. |

## 15. Bài tập tự kiểm tra

Hãy giải trước khi xem gợi ý.

### Bài 1 — Phân loại trường hợp

Với mỗi trường hợp, chọn một hoặc nhiều nhãn: **lỗi dữ liệu đã rõ**, **outlier cần xác minh**, **hiếm nhưng có thể hợp lệ**, **bất thường theo chuỗi/ngữ cảnh**.

1. \`quiz_score = 135\`, thang điểm đã xác nhận là 0–100 và không có bonus.
2. Một người học luyện tập 240 phút trong ngày trước kỳ thi, log tương tác cho thấy hoạt động liên tục.
3. \`session_end_time\` sớm hơn \`session_start_time\` 3 giờ do timezone của nguồn chưa được chuẩn hóa.
4. Có 80 lần gửi đáp án trong 20 giây, mỗi sự kiện riêng lẻ có timestamp hợp lệ.
5. Một kênh đăng ký mới chỉ xuất hiện ở 0,2% người học và được xác nhận là kênh hợp lệ.

### Bài 2 — Tính IQR

Với dãy:

\[
18,20,21,22,23,24,25,26,27,29,31,35,240,
\]

tính \(Q_1,Q_3,IQR\), cận trên Tukey và xác định điểm bị đánh dấu. Vì sao không được tự động xóa nó?

### Bài 3 — Chọn phương pháp

Bạn có ba đặc trưng: số phút học, số lần thử và số ngày hoạt động. Từng cột đều nằm trong miền hợp lệ, nhưng một số tổ hợp có tỷ lệ phút/lần thử rất bất thường. Nên bắt đầu bằng kiểm tra nào? Khi nào cân nhắc LOF hoặc Isolation Forest?

### Bài 4 — Tránh leakage

Một nhóm tính ngưỡng percentile 99 trên toàn bộ train + validation + test, loại các điểm vượt ngưỡng rồi mới đánh giá mô hình. Sai ở đâu? Hãy mô tả lại quy trình đúng.

### Bài 5 — Đánh giá detector không nhãn

Isolation Forest đánh dấu 3% bản ghi là bất thường nhưng chưa có nhãn xác minh. Có thể kết luận tỷ lệ lỗi là 3% không? Đề xuất một quy trình kiểm tra để biết các cảnh báo có hữu ích không.

### Gợi ý đối chiếu

1. (1) **Lỗi dữ liệu đã rõ** theo hợp đồng điểm. (2) **Outlier và hiếm nhưng có thể hợp lệ**; cần xác minh log, không tự xóa. (3) Có dấu hiệu **lỗi timezone/chuẩn hóa thời gian**, cần đối chiếu múi giờ nguồn. (4) **Bất thường theo chuỗi**; có thể là automation, retry hoặc hành vi thật, cần xem chính sách. (5) **Hiếm nhưng hợp lệ**; category mới phải được hỗ trợ trong schema.
2. \(Q_1=22\), \(Q_3=29\), \(IQR=7\), cận trên \(=39{,}5\). 240 bị đánh dấu. Nhưng nó có thể là một ngày học chuyên sâu; cần xác minh sự kiện và định nghĩa thời lượng.
3. Kiểm tra chéo tỷ lệ/phân phối theo nhóm, scatter plot và quy tắc quan hệ giữa ba trường. Cân nhắc LOF nếu mật độ cục bộ có ý nghĩa, Isolation Forest nếu cần xếp hạng đa biến ở quy mô lớn hơn; đánh giá bằng rà soát ứng viên và dữ liệu xác minh.
4. Ngưỡng đã dùng thông tin từ validation/test, gây **nhiễm tập đánh giá**. Chia trước; fit percentile/detector trên train, chọn chính sách trên validation, khóa cấu hình rồi đánh giá test cuối.
5. Không. 3% là tỷ lệ detector đánh dấu theo ngưỡng/cấu hình, không phải tỷ lệ lỗi thật. Lấy mẫu ngẫu nhiên trong nhóm bị đánh dấu và không bị đánh dấu, rà soát chuyên gia, tính precision/recall nếu có nhãn đủ, theo dõi false alarms và khối lượng xử lý.

## 16. Checklist trước khi xử lý ngoại lệ

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Trường được định nghĩa ra sao? | Đơn vị, cửa sổ thời gian, miền hợp lệ và quy tắc nghiệp vụ |
| Giá trị có vi phạm quy tắc cứng không? | Kiểm tra miền, quan hệ trường và hợp đồng dữ liệu |
| Nguồn gốc có đáng tin không? | ID, timestamp, log gốc, lịch sử chuyển đổi |
| Có thể là trường hợp hiếm hợp lệ không? | Bằng chứng hành vi, cohort và ngữ cảnh |
| Detector được fit trên tập nào? | Chỉ train hoặc tập tham chiếu được quy định rõ |
| Ngưỡng được chọn ra sao? | Quy tắc nghiệp vụ hoặc validation, có phiên bản |
| Xử lý có làm mất nhóm quan trọng không? | Số lượng và tỷ lệ bị flag/quarantine/loại theo nhóm |
| Có đánh giá tác động lên mô hình không? | Metric chung và metric theo nhóm trước/sau |
| Có thể truy vết quyết định không? | Method, score, threshold, reason code, phiên bản |
| Khi chưa đủ bằng chứng thì sao? | Quarantine/hold và người chịu trách nhiệm xác minh |

**Ghi nhớ:** Một thuật toán phát hiện ngoại lệ chỉ cho biết **điểm nào khác thường theo tiêu chí đã chọn**. Muốn phân biệt lỗi dữ liệu với trường hợp hiếm có giá trị, phải kết hợp **định nghĩa nghiệp vụ, kiểm tra nguồn, quan hệ giữa các trường, ngữ cảnh và bằng chứng xác minh**. Chỉ sửa hoặc loại khi có lý do rõ ràng; còn lại hãy giữ, gắn cờ hoặc cách ly để không làm mất tín hiệu quan trọng và không tạo thêm thiên lệch cho mô hình.
