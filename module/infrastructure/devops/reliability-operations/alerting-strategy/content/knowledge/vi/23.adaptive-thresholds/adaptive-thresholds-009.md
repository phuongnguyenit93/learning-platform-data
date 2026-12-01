# Đánh giá phương pháp dự báo trước khi dùng để gọi trực

Một mô hình dự báo có thể ước lượng rằng CPU sẽ vượt ngưỡng sau 20 phút, dung lượng đĩa sẽ cạn trong vài giờ hoặc lưu lượng sắp làm cạn năng lực phục vụ. Tuy nhiên, dự báo không tự động là một cảnh báo đáng gọi trực. Mô hình có thể sai khi lưu lượng thay đổi, mùa vụ khác thường, dữ liệu thiếu hoặc hệ thống vừa triển khai phiên bản mới. Nếu đưa mô hình chưa được đánh giá vào paging, đội trực có thể bị đánh thức bởi dự báo sai hoặc bỏ lỡ sự cố thật.

Cần đánh giá cả chất lượng dự báo lẫn giá trị vận hành của cảnh báo được tạo ra từ dự báo. Một mô hình có sai số trung bình thấp vẫn có thể dự báo muộn, bỏ lỡ các đợt tăng đột biến hoặc phát cảnh báo liên tục trong giờ cao điểm bình thường. Ngược lại, một mô hình đơn giản nhưng ổn định, dễ giải thích và dự báo đủ sớm có thể hữu ích hơn mô hình phức tạp.

Bài học thuộc chương **Ngưỡng thích nghi** của module **DEVOPS_ALERTING_STRATEGY**. Module tập trung thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng; đặt ngưỡng, giảm nhiễu bằng grouping và inhibition, định tuyến tới đội trực, xây runbook và kiểm thử đường truyền cảnh báo. Vì vậy, tiêu chí đánh giá mô hình phải gắn với quyết định vận hành: cảnh báo có đúng lúc, đúng người, đủ bằng chứng và có hành động cụ thể hay không.

## 1. Dự báo khác gì với ngưỡng và phát hiện bất thường?

Ba cách tiếp cận thường được dùng để phát hiện rủi ro:

| Cách tiếp cận | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Ngưỡng tĩnh | Chỉ số hiện tại có vượt giới hạn đã định không? | CPU trên 90% trong 10 phút |
| Phát hiện bất thường | Chỉ số hiện tại có khác đáng kể so với hành vi thông thường không? | Lưu lượng thấp bất thường so với cùng giờ các ngày gần đây |
| Dự báo | Nếu mô hình ước lượng, điều gì có thể xảy ra trong tương lai? | Dung lượng đĩa dự kiến chạm mức 5% còn trống trong 3 giờ |

Dự báo thường ước lượng giá trị tương lai hoặc xác suất một điều kiện sẽ xảy ra trong một khoảng thời gian. Cảnh báo dự báo có thể cho đội trực thời gian chuẩn bị trước khi SLO bị vi phạm, nhưng phải chỉ rõ:

- Chỉ số và đối tượng được dự báo.
- Thời điểm tạo dự báo và khoảng thời gian dữ liệu đầu vào.
- Chân trời dự báo (forecast horizon).
- Giá trị dự báo và độ bất định.
- Ngưỡng hoặc sự kiện được dự báo sẽ xảy ra.
- Thời gian dẫn trước (lead time) còn lại để hành động.
- Hành động mà người nhận cần thực hiện.

Không nên dùng dự báo để thay thế mọi ngưỡng tĩnh. Một số giới hạn an toàn như nhiệt độ, dung lượng tối đa hoặc số kết nối tối đa vẫn cần ngưỡng trực tiếp. Dự báo bổ sung khả năng cảnh báo sớm; ngưỡng trực tiếp vẫn phát hiện khi sự cố đã xảy ra.

## 2. Xác định bài toán trước khi chọn mô hình

### 2.1. Xác định đại lượng và sự kiện cần dự báo

Trước tiên, mô tả rõ mô hình sẽ dự báo điều gì. Ví dụ:

- Giá trị CPU hoặc memory trong 15 phút tới.
- Dung lượng đĩa còn trống sau 2 giờ.
- Queue lag sẽ vượt giới hạn trong 30 phút.
- Error rate có khả năng vượt ngưỡng trong cửa sổ SLO tiếp theo.
- Nhu cầu request trong giờ tới có vượt năng lực phục vụ đã kiểm chứng không.

Tránh mục tiêu mơ hồ như “dự báo sự cố”. Sự cố có thể có nhiều nguyên nhân và tín hiệu khác nhau. Hãy chọn một chỉ số hoặc một sự kiện có thể quan sát và gắn với hành động.

### 2.2. Chọn chân trời dự báo theo thời gian xử lý

Chân trời dự báo cần dài hơn thời gian đội trực cần để hành động, nhưng càng dài thì bất định thường càng tăng.

| Bài toán | Chân trời gợi ý để thử nghiệm | Hành động có thể cần |
|---|---|---|
| Disk sắp đầy | 1–6 giờ | Mở rộng volume, dọn dữ liệu theo chính sách |
| Queue lag tăng | 5–30 phút | Tăng consumer, giảm tốc độ producer hoặc xử lý dependency |
| Capacity của API | 15–60 phút | Kiểm tra autoscaling, giới hạn tài nguyên và kế hoạch tải |
| Error budget burn | 5–60 phút tùy cửa sổ SLO | Điều tra lỗi, rollback hoặc giảm tác động |

Đây là khoảng thử nghiệm, không phải mặc định cho mọi dịch vụ. Nếu một hành động cần 40 phút để triển khai, cảnh báo trước 5 phút không có nhiều giá trị. Nếu dự báo trước 12 giờ nhưng độ chính xác giảm mạnh sau 30 phút, cảnh báo đó cũng khó dùng để gọi trực.

### 2.3. Xác định đơn vị dự báo và phạm vi

Quyết định mô hình dự báo theo service, region, cluster, instance, endpoint hay tenant. Dự báo ở mức tổng hợp có thể che một thành phần đang tiến gần giới hạn; dự báo quá chi tiết có thể tạo hàng nghìn chuỗi dữ liệu thưa và cảnh báo rời rạc.

Chọn phạm vi dựa trên cách vận hành:

- Nếu đội trực hành động ở cấp service, dự báo nên có thể tổng hợp theo service.
- Nếu một region có năng lực và SLO riêng, giữ tín hiệu theo region.
- Nếu tài nguyên được cấp phát theo instance, dự báo cấp instance có thể giúp phát hiện node hoặc volume sắp cạn.
- Nếu hành trình người dùng phụ thuộc một endpoint, không chỉ dự báo trung bình toàn dịch vụ.

Gắn nhãn owner, environment, region và loại workload để định tuyến và so sánh kết quả đúng phạm vi.

## 3. Chuẩn bị dữ liệu để đánh giá công bằng

### 3.1. Dữ liệu phải phản ánh vận hành thực tế

Thu thập lịch sử đủ dài để bao phủ các chu kỳ có ý nghĩa: ngày trong tuần, cuối tuần, giờ cao điểm, chu kỳ batch, ngày phát hành và các đợt tải theo mùa. Một mô hình chỉ được huấn luyện trên ngày làm việc bình thường có thể dự báo sai trong ngày khuyến mãi hoặc cuối tháng.

Dữ liệu nên có:

- Timestamp nhất quán và đơn vị đo rõ ràng.
- Service, region, instance và các nhãn cần phân tích.
- Metric đầu vào, giá trị thực tế và trạng thái chất lượng mẫu.
- Deployment, config change, maintenance window và autoscaling event.
- Sự cố đã xác nhận, thời điểm bắt đầu/kết thúc và phạm vi ảnh hưởng.
- SLO, ngưỡng trực tiếp và thời điểm vi phạm.
- Các khoảng thiếu dữ liệu, scrape failure và thời gian hệ thống giám sát gián đoạn.

Dữ liệu lịch sử cần đại diện cho cả trạng thái bình thường và các kiểu biến động có khả năng xảy ra trong tương lai. Nếu hệ thống vừa thay kiến trúc, lịch sử trước thay đổi có thể không còn phù hợp; cần đánh giá lại tính đại diện.

### 3.2. Xử lý dữ liệu thiếu và ngoại lệ

Không tự động điền mọi khoảng trống bằng giá trị 0. CPU bằng 0 có thể là giá trị hợp lệ trong lúc service nhàn rỗi, nhưng cũng có thể là scrape failure. Phân biệt missing, stale, zero và metric không áp dụng.

Các bước nên thực hiện:

1. Xác định nguyên nhân thiếu mẫu: exporter, network, collector, label churn hay service ngừng hoạt động.
2. Gắn cờ chất lượng dữ liệu để mô hình không học nhầm lỗi quan sát thành hành vi bình thường.
3. Chọn cách xử lý phù hợp: loại mẫu, nội suy trong giới hạn cho phép hoặc dùng mô hình chịu được missing data.
4. Ghi lại tỷ lệ mẫu thiếu theo service và thời gian.
5. Kiểm tra ngoại lệ có phải sự cố thật, thay đổi hợp lệ hay lỗi telemetry.

Không loại bỏ mọi đỉnh bất thường khỏi tập huấn luyện. Nếu các đỉnh tải là hành vi bình thường theo mùa, bỏ chúng sẽ khiến mô hình báo động sai trong tương lai. Nếu đỉnh đó là một sự cố hiếm, cần giữ nhãn để đánh giá mô hình có nhận diện được rủi ro hay không.

### 3.3. Tránh rò rỉ dữ liệu tương lai

Khi đánh giá dự báo, chỉ sử dụng dữ liệu mà mô hình thực sự có thể biết tại thời điểm dự báo. Không đưa vào feature một giá trị được tính sau thời điểm đó, trạng thái sự cố được cập nhật muộn hoặc thông tin deployment chưa tồn tại lúc dự báo.

Ví dụ, nếu tạo dự báo tại 10:00 cho 10:30, feature chỉ được lấy từ dữ liệu có timestamp không muộn hơn 10:00. Việc chuẩn hóa, chọn feature, điền missing và điều chỉnh tham số cũng phải được thực hiện trên phần dữ liệu huấn luyện của từng lần kiểm thử.

Rò rỉ dữ liệu làm kết quả backtest đẹp giả tạo nhưng không tái hiện được chất lượng khi chạy thật.

## 4. Chọn baseline trước khi dùng mô hình phức tạp

Một mô hình chỉ có giá trị nếu tốt hơn phương pháp đơn giản phù hợp với bài toán. Hãy so sánh ít nhất một baseline dễ giải thích.

### 4.1. Baseline đơn giản

- **Last value:** dự báo giá trị tiếp theo bằng giá trị gần nhất. Hữu ích khi chuỗi ổn định trong thời gian ngắn.
- **Moving average:** dùng trung bình của một cửa sổ gần đây để giảm nhiễu.
- **Seasonal naive:** dự báo bằng giá trị ở cùng thời điểm của chu kỳ trước, ví dụ cùng giờ hôm qua hoặc cùng giờ tuần trước.
- **Linear trend:** ngoại suy xu hướng tuyến tính trong một khoảng ngắn, phù hợp với một số bài toán tiêu thụ tài nguyên.
- **Ngưỡng thích nghi theo phân vị:** dùng quantile của lịch sử cùng khung giờ hoặc cùng loại ngày để ước lượng phạm vi bình thường.

Baseline cần phù hợp với chu kỳ dữ liệu. Moving average có thể làm trễ tín hiệu khi tải tăng nhanh; seasonal naive có thể thất bại khi có ngày nghỉ hoặc thay đổi lịch; linear trend có thể dự báo quá mức khi tốc độ tăng chỉ là đột biến ngắn.

### 4.2. Các nhóm mô hình có thể đánh giá

| Nhóm phương pháp | Điểm mạnh | Rủi ro hoặc giới hạn |
|---|---|---|
| EWMA / smoothing | Đơn giản, phản ứng có kiểm soát với thay đổi gần đây | Có thể làm trễ đỉnh hoặc không mô hình hóa mùa vụ |
| Holt-Winters / exponential smoothing | Có thể mô hình hóa mức, xu hướng và mùa vụ | Cần chu kỳ ổn định; nhạy với thay đổi chế độ |
| ARIMA / SARIMA | Mô hình hóa tự tương quan và mùa vụ trong chuỗi | Cần kiểm tra tính dừng, chọn tham số và xử lý thay đổi đột ngột |
| Regression với feature thời gian/tải | Kết hợp lịch, traffic, release và tín hiệu phụ trợ | Dễ rò rỉ feature; cần duy trì feature và kiểm tra khả năng khái quát |
| Tree-based models | Nắm bắt quan hệ phi tuyến và tương tác feature | Dự báo xa có thể kém ổn định; giải thích và ngoại suy hạn chế |
| Quantile forecasting | Ước lượng các phân vị và khoảng dự báo | Cần đánh giá calibration, đặc biệt ở đuôi phân phối |
| Deep learning / sequence models | Có thể khai thác nhiều chuỗi và quan hệ phức tạp | Tốn dữ liệu, chi phí vận hành và khó giải thích; không mặc nhiên chính xác hơn |

Không chọn mô hình theo độ phức tạp hoặc độ mới. Chọn phương pháp đáp ứng được chất lượng, độ trễ, khả năng giải thích và chi phí duy trì của hệ thống cảnh báo.

## 5. Đánh giá bằng backtesting theo thời gian

### 5.1. Dùng rolling-origin evaluation

Không chia dữ liệu chuỗi thời gian ngẫu nhiên như bài toán phân loại thông thường. Chia ngẫu nhiên có thể khiến mẫu tương lai xuất hiện trong tập huấn luyện và làm đánh giá quá lạc quan.

Dùng kiểm thử cuốn chiếu theo thời gian (rolling-origin):

1. Chọn một đoạn quá khứ làm tập huấn luyện.
2. Huấn luyện hoặc cập nhật mô hình bằng dữ liệu đến thời điểm T.
3. Dự báo các bước tiếp theo trong chân trời đã chọn.
4. So sánh dự báo với giá trị thực tế sau khi thời gian đó đã trôi qua.
5. Dịch điểm bắt đầu về phía trước và lặp lại.
6. Tổng hợp kết quả trên nhiều giai đoạn, bao gồm giờ cao điểm và giai đoạn có thay đổi.

Ví dụ, huấn luyện trên 8 tuần, dự báo 30 phút tiếp theo, sau đó dịch cửa sổ kiểm thử theo từng ngày. Tỷ lệ train/test phải phù hợp với chu kỳ và tốc độ thay đổi của dịch vụ.

    Thời gian ---------------------------------------------------->
    Fold 1: [------ Train ------][Test]
    Fold 2: [--------- Train ---------][Test]
    Fold 3: [-------------- Train --------------][Test]

Mỗi fold chỉ dùng dữ liệu quá khứ để dự báo đoạn kế tiếp.

Nếu mô hình được cập nhật hàng ngày trong production, backtest cũng nên mô phỏng đúng lịch cập nhật đó. Nếu production chỉ retrain hàng tháng, không được đánh giá bằng cách huấn luyện lại sau mỗi mẫu rồi giả định hệ thống có thể làm vậy.

### 5.2. Đánh giá trên nhiều chế độ vận hành

Chia kết quả theo bối cảnh để tránh điểm trung bình che giấu lỗi:

- Giờ thấp điểm và cao điểm.
- Ngày thường, cuối tuần và ngày lễ.
- Trước và sau deployment lớn.
- Từng region và loại workload.
- Tăng tải nhanh, giảm tải nhanh và tải ổn định.
- Giai đoạn thiếu dữ liệu hoặc có thay đổi hạ tầng.
- Sự cố đã xác nhận và giai đoạn bình thường.

Mô hình có thể tốt trên phần lớn thời gian nhưng thất bại đúng lúc tải tăng nhanh. Đó là lúc cảnh báo dự báo có giá trị nhất, vì vậy cần xem riêng những trường hợp này.

## 6. Đo chất lượng dự báo

Không có một metric duy nhất đủ để quyết định mô hình có thể gọi trực hay không.

### 6.1. Sai số giá trị dự báo

Một số metric phổ biến:

| Metric | Ý nghĩa | Khi hữu ích |
|---|---|---|
| MAE | Sai số tuyệt đối trung bình | Dễ hiểu theo đơn vị của metric |
| RMSE | Phạt mạnh các sai số lớn | Khi sai số cực lớn đặc biệt nguy hiểm |
| MASE | Sai số so với baseline naive | So sánh giữa chuỗi có thang đo khác nhau |
| sMAPE | Sai số phần trăm đối xứng | Khi muốn so sánh tương đối, nhưng cần chú ý giá trị gần 0 |
| Pinball loss | Đánh giá dự báo phân vị | Khi dùng quantile forecast và chi phí sai lệch bất đối xứng |

MAE thấp không bảo đảm cảnh báo tốt. Một mô hình có thể dự báo CPU trung bình rất sát nhưng đánh giá thấp các đợt tăng nhanh. RMSE nhạy với ngoại lệ và có thể bị chi phối bởi vài điểm rất lớn. Với metric gần 0, MAPE có thể không ổn định; không nên dùng phần trăm sai số một cách máy móc.

Luôn so sánh candidate với baseline trên cùng các timestamp, cùng chân trời và cùng tập dữ liệu hợp lệ.

### 6.2. Đánh giá khoảng dự báo và calibration

Nếu mô hình đưa ra khoảng dự báo, ví dụ P10–P90 hoặc P5–P95, kiểm tra xem tỷ lệ giá trị thực nằm trong khoảng có gần mức kỳ vọng hay không.

- Khoảng P10–P90 được kỳ vọng bao phủ khoảng 80% quan sát nếu mô hình được calibration phù hợp.
- Nếu chỉ bao phủ 50%, mô hình đang quá tự tin.
- Nếu bao phủ 99%, khoảng có thể quá rộng để đưa ra cảnh báo hữu ích.

Đánh giá cả coverage và độ rộng khoảng dự báo. Khoảng rất rộng có thể bao phủ tốt nhưng không giúp đội trực quyết định. Calibration cần được kiểm tra theo chân trời, region và chế độ tải.

Với cảnh báo rủi ro, có thể dùng xác suất vượt ngưỡng hoặc phân vị trên. Ví dụ: phát cảnh báo khi xác suất dung lượng đĩa xuống dưới 10% trong 2 giờ vượt một ngưỡng đã chọn. Ngưỡng xác suất cần được hiệu chỉnh theo chi phí false positive và false negative, không chọn tùy ý.

### 6.3. Đánh giá độ ổn định

Kiểm tra dự báo qua các lần chạy liên tiếp:

- Dự báo có dao động mạnh giữa hai chu kỳ khi dữ liệu đầu vào chỉ thay đổi nhỏ không?
- Thời điểm dự báo chạm ngưỡng có liên tục nhảy tới lui không?
- Mô hình có thường xuyên đổi hướng tăng/giảm vô lý không?
- Khi có missing data hoặc telemetry chậm, mô hình có đưa ra kết quả sai mà không báo Unknown không?
- Khi retrain, dự báo có thay đổi lớn mà không có lý do quan sát được không?

Cảnh báo cần hysteresis, thời gian duy trì hoặc điều kiện xác nhận để tránh bật/tắt liên tục khi dự báo gần ngưỡng. Nhưng cơ chế ổn định không được làm chậm một cảnh báo có tác động lớn.

## 7. Đánh giá chất lượng của chính cảnh báo paging

Đây là bước quan trọng nhất: biến dự báo thành sự kiện cảnh báo rồi kiểm tra như một chính sách vận hành.

### 7.1. Precision, recall và false alert

Xác định trước thế nào là một sự kiện thật. Ví dụ, sự kiện thật có thể là disk chạm ngưỡng nguy hiểm, queue lag vượt giới hạn vận hành hoặc SLI vi phạm SLO trong một cửa sổ đã định.

- **True positive (TP):** cảnh báo được tạo và sự kiện mục tiêu thực sự xảy ra trong chân trời đã dự báo.
- **False positive (FP):** cảnh báo được tạo nhưng sự kiện mục tiêu không xảy ra.
- **False negative (FN):** sự kiện xảy ra nhưng không có cảnh báo đủ sớm.
- **True negative (TN):** không cảnh báo và sự kiện cũng không xảy ra.

Precision = TP / (TP + FP): trong các cảnh báo, tỷ lệ bao nhiêu cảnh báo đúng.

Recall = TP / (TP + FN): trong các sự kiện thật, tỷ lệ bao nhiêu sự kiện được cảnh báo.

Cần định nghĩa cách ghép cảnh báo với sự kiện. Nếu một mô hình phát 20 alert trong cùng một sự cố, không nên tính thành 20 true positive. Gộp thành một incident episode theo service, loại sự kiện và khoảng thời gian; sau đó đo tỷ lệ sự kiện được phát hiện và số lần đánh thức đội trực.

### 7.2. Đo lead time và độ trễ phát hiện

Một cảnh báo dự báo chỉ có giá trị khi đến đủ sớm để hành động.

- **Lead time:** thời gian từ lúc cảnh báo phát ra đến lúc sự kiện mục tiêu xảy ra.
- **Detection delay:** thời gian từ lúc sự kiện bắt đầu đến khi cảnh báo được phát, áp dụng cho các phương pháp phát hiện khi sự cố đã xảy ra.
- **Useful lead time:** phần lead time còn lại sau khi trừ thời gian cần để xác minh và thực hiện hành động.

Nếu mô hình cảnh báo trước 10 phút nhưng quy trình mở rộng capacity mất 25 phút, dự báo đó không đủ sớm cho hành động này. Cần tăng chân trời, thay đổi hành động hoặc chọn tín hiệu khác.

Đo median và percentile của lead time, không chỉ trung bình. Một số cảnh báo có lead time rất dài có thể che phần lớn cảnh báo đến quá muộn.

### 7.3. Đo gánh nặng vận hành

Theo dõi:

- False page trên mỗi service mỗi tuần.
- Số notification được gộp thành một incident.
- Số cảnh báo bị acknowledge nhưng không có hành động vì thiếu giá trị.
- Thời gian đội trực phải xác minh cảnh báo.
- Tỷ lệ cảnh báo dự báo được xử lý trước khi xảy ra sự kiện.
- Số lần mô hình không phát cảnh báo trong sự cố nghiêm trọng.
- Tỷ lệ cảnh báo bị suppression bởi grouping/inhibition và số sự cố bị che nhầm.

Một chính sách có precision cao nhưng chỉ phát hiện một phần nhỏ sự cố nguy hiểm có thể không chấp nhận được. Một chính sách recall cao nhưng page hàng chục lần mỗi ngày cũng không bền vững. Cần cân bằng theo rủi ro dịch vụ và khả năng xử lý của đội trực.

## 8. Chọn mô hình theo chi phí sai lầm

False positive và false negative không có chi phí như nhau.

| Loại sai lầm | Hậu quả có thể xảy ra | Cách giảm rủi ro |
|---|---|---|
| False positive | Đội trực bị đánh thức không cần thiết, mất tập trung và giảm niềm tin vào alert | Nâng ngưỡng xác suất, thêm xác nhận, giảm tần suất hoặc chuyển sang ticket |
| False negative | Bỏ lỡ thời gian chuẩn bị, sự cố làm gián đoạn người dùng | Hạ ngưỡng cho dịch vụ quan trọng, thêm tín hiệu độc lập, giữ threshold alert trực tiếp |
| Dự báo quá muộn | Đội trực không đủ thời gian hành động | Chọn chân trời phù hợp với thời gian xử lý |
| Khoảng dự báo quá rộng | Không thể xác định rủi ro thực sự | Cải thiện calibration, phân nhóm mô hình hoặc dùng baseline |
| Mô hình mất hiệu lực | Dự báo sai sau thay đổi tải, kiến trúc hoặc hành vi | Theo dõi drift, fallback và đánh giá lại định kỳ |

Có thể biểu diễn chi phí kỳ vọng một cách khái quát:

    Expected cost = C_FP × FP + C_FN × FN + C_Late × Late detections + C_Page × Paging burden

Các hệ số chi phí cần được xác định cùng service owner và đội trực. Dịch vụ thanh toán, xác thực hoặc dữ liệu quan trọng có thể chấp nhận nhiều cảnh báo hơn để giảm nguy cơ bỏ lỡ sự cố. Một metric ít ảnh hưởng người dùng có thể bắt đầu bằng cảnh báo ticket thay vì page.

Không tối ưu một mô hình theo MAE thấp nhất nếu chính sách paging của nó tạo ra nhiều false page hơn hoặc phát hiện muộn hơn baseline.

## 9. Ví dụ: dự báo dung lượng đĩa trước khi cạn

Một dịch vụ lưu log có volume 500 GB. Đội vận hành muốn cảnh báo trước khi dung lượng còn trống xuống dưới 10%, để có thời gian mở rộng volume hoặc dọn dữ liệu theo retention policy.

### 9.1. So sánh các phương pháp

- Ngưỡng tĩnh: cảnh báo khi còn dưới 15% dung lượng. Phương pháp đơn giản, nhưng có thể cảnh báo quá sớm khi tốc độ ghi thấp hoặc quá muộn khi tốc độ tăng nhanh.
- Linear trend: ngoại suy tốc độ tiêu thụ gần đây để ước lượng thời điểm chạm 10%. Hữu ích khi tốc độ tăng tương đối đều trong khoảng ngắn.
- Seasonal baseline: so sánh mức sử dụng với cùng khung giờ/ngày trước đó nếu log có chu kỳ rõ ràng.
- Mô hình quantile: ước lượng khoảng dự báo dung lượng còn trống để phản ánh bất định, nhất là khi tốc độ ghi biến động.

### 9.2. Backtest và tiêu chí chấp nhận

Dùng dữ liệu nhiều tuần, bao gồm ngày có batch lớn và đợt tăng log bất thường. Chạy rolling-origin với chân trời 1, 3 và 6 giờ. Với từng chân trời, đo:

- Sai số dự báo dung lượng còn trống.
- Tỷ lệ dự báo đúng việc chạm ngưỡng 10%.
- Precision/recall theo từng đợt volume thật sự chạm ngưỡng.
- Lead time còn lại trước khi chạm ngưỡng.
- False page mỗi volume mỗi tuần.
- Hiệu quả riêng trong giờ batch và sau deployment.

Giả sử baseline linear trend dự báo đúng 9 trong 10 lần volume chạm ngưỡng, nhưng có 18 false alert mỗi tuần. Mô hình quantile dự báo đúng 8 trong 10 lần, có 3 false alert mỗi tuần và median lead time dài hơn 40 phút. Nếu đội vận hành cần cảnh báo đủ sớm và không thể xử lý nhiều false page, mô hình quantile có thể là lựa chọn tốt hơn, dù recall thấp hơn một chút. Các con số chỉ là ví dụ; cần dùng dữ liệu thực để ra quyết định.

### 9.3. Ví dụ Prometheus với dự báo tuyến tính

Prometheus có hàm predict_linear cho metric dạng gauge, dùng hồi quy tuyến tính trên một cửa sổ lịch sử để dự báo giá trị sau một khoảng thời gian. Ví dụ dưới đây phát hiện dung lượng còn trống có thể xuống dưới 10% trong 4 giờ:

    predict_linear(node_filesystem_avail_bytes{fstype!~"tmpfs|overlay"}[6h], 4 * 3600)
      < 0.10 * node_filesystem_size_bytes{fstype!~"tmpfs|overlay"}

Đây chỉ là tín hiệu sớm. Trong production, cần giới hạn filesystem phù hợp, loại mount không liên quan, xử lý metric thiếu, thêm thời gian duy trì và kết hợp cảnh báo trực tiếp khi dung lượng thực tế đã thấp. Hồi quy tuyến tính có thể sai nếu tốc độ ghi thay đổi đột ngột, log rotation chạy theo lịch hoặc volume được mở rộng. Không nên gọi trực chỉ từ một điểm dự báo mà không kiểm tra độ tin cậy và thời gian duy trì.

## 10. Shadow mode, canary và triển khai có kiểm soát

Trước khi cho mô hình gọi trực, chạy ở chế độ shadow:

1. Mô hình tạo dự báo và alert candidate nhưng không gửi page.
2. Ghi lại giá trị dự báo, khoảng bất định, thời điểm, input freshness và phiên bản model.
3. Đối chiếu kết quả với sự kiện thật sau khi cửa sổ đánh giá kết thúc.
4. Đội vận hành xem mẫu false positive, false negative và các trường hợp lead time không đủ.
5. So sánh với threshold alert và baseline đang dùng.

Sau shadow mode, có thể thử nghiệm canary trên một service hoặc một nhóm cảnh báo ít rủi ro. Đặt giới hạn false page, cơ chế rollback và người sở hữu. Mở rộng dần khi kết quả ổn định trên nhiều chu kỳ vận hành.

Giữ threshold alert trực tiếp làm lớp bảo vệ trong thời gian đầu. Dự báo có thể bổ sung cảnh báo sớm ở mức ticket hoặc warning trước khi được phép page. Chỉ nâng lên paging sau khi có bằng chứng rằng chính sách hoạt động tốt và đội trực hiểu được ý nghĩa của dự báo.

## 11. Theo dõi drift và điều kiện dừng mô hình

Chất lượng mô hình có thể suy giảm khi traffic, kiến trúc, phiên bản ứng dụng, lịch batch hoặc hành vi người dùng thay đổi. Cần giám sát:

- Phân phối input và tỷ lệ missing/stale.
- Sai số dự báo theo chân trời và theo service/region.
- Coverage của prediction interval.
- Precision, recall và false page theo incident episode.
- Lead time và tỷ lệ dự báo đến muộn.
- Tỷ lệ fallback, timeout và lỗi scoring.
- Thay đổi trong tần suất deploy, capacity và traffic pattern.

Đặt điều kiện tạm dừng hoặc quay về baseline khi:

- Input không đủ mới hoặc thiếu feature bắt buộc.
- Sai số hoặc false page vượt ngưỡng đã định trong nhiều cửa sổ đánh giá.
- Coverage của khoảng dự báo lệch khỏi mức mục tiêu.
- Mô hình không hoàn thành scoring trong thời gian cho phép.
- Có thay đổi kiến trúc khiến dữ liệu huấn luyện không còn đại diện.
- Không thể giải thích hoặc tái tạo một dự báo đã gây paging.

Khi mô hình không đáng tin cậy, phát tín hiệu model unavailable hoặc forecast quality degraded cho đội sở hữu hệ thống dự báo. Cảnh báo trực tiếp theo ngưỡng an toàn vẫn tiếp tục hoạt động.

## 12. Checklist phê duyệt mô hình trước khi paging

Trước khi cho phép mô hình gửi page, xác nhận:

- [ ] Mục tiêu dự báo, đơn vị, phạm vi và chân trời được định nghĩa rõ.
- [ ] Dữ liệu đủ dài, đại diện cho mùa vụ, giờ cao điểm và các chế độ vận hành.
- [ ] Missing data, stale data và ngoại lệ được phân loại đúng.
- [ ] Không có rò rỉ dữ liệu tương lai trong huấn luyện và backtest.
- [ ] Có baseline đơn giản để so sánh.
- [ ] Backtest dùng rolling-origin và mô phỏng lịch cập nhật production.
- [ ] Sai số, calibration và độ ổn định được đo theo từng chân trời.
- [ ] Precision, recall, false page và lead time được đo theo sự kiện, không đếm lặp alert.
- [ ] Chi phí false positive/false negative được service owner và đội trực thống nhất.
- [ ] Shadow mode đã chạy đủ lâu để bao phủ các chu kỳ quan trọng.
- [ ] Alert có ngưỡng xác nhận, owner, runbook, dashboard và hành động cụ thể.
- [ ] Có fallback về baseline/threshold, theo dõi drift và cơ chế tắt mô hình.
- [ ] Mô hình được thử nghiệm canary và có người chịu trách nhiệm vận hành.

## 13. Những sai lầm thường gặp

**Chọn mô hình phức tạp vì nghĩ rằng sẽ chính xác hơn.** Mô hình phức tạp có thể tốn dữ liệu, khó giải thích và khó duy trì. So sánh với baseline trước khi chọn.

**Chỉ nhìn MAE hoặc RMSE.** Sai số giá trị thấp không bảo đảm phát hiện sự kiện đúng lúc. Đo precision, recall, false page và lead time của chính sách alert.

**Chia dữ liệu ngẫu nhiên.** Dữ liệu tương lai có thể lọt vào tập huấn luyện. Dùng rolling-origin theo thứ tự thời gian.

**Đánh giá trên ngày bình thường.** Mô hình có thể thất bại trong ngày cao điểm, batch hoặc deployment. Chia kết quả theo chế độ vận hành.

**Bỏ qua độ bất định.** Một giá trị dự báo đơn lẻ tạo cảm giác chắc chắn giả. Đánh giá prediction interval, coverage và calibration.

**Page ngay khi xác suất vượt ngưỡng.** Một lần dự báo đơn lẻ có thể dao động. Kết hợp độ tin cậy, persistence, tác động SLO và thời gian hành động; giữ đường cảnh báo trực tiếp.

**Không có fallback.** Khi scoring lỗi hoặc dữ liệu stale, không để hệ thống im lặng. Chuyển về baseline hoặc ngưỡng an toàn và cảnh báo đội sở hữu mô hình.

**Không đo lường sau khi triển khai.** Một mô hình tốt trong backtest vẫn có thể drift. Theo dõi chất lượng dự báo và tác động paging liên tục.

## 14. Nguyên tắc cần nhớ

Đánh giá mô hình dự báo theo cả hai lớp: dự báo có sát thực tế và đủ tin cậy hay không; chính sách cảnh báo tạo ra từ dự báo có giúp đội trực hành động đúng lúc hay không. Dùng dữ liệu theo thời gian, rolling-origin backtest, baseline, metric sai số, calibration, precision/recall, false page và lead time. Kiểm tra riêng các giai đoạn tải cao, deployment, sự cố và dữ liệu thiếu.

Chạy shadow mode trước, thử canary có giới hạn, giữ threshold trực tiếp làm lớp bảo vệ và chỉ cho phép paging khi mô hình có bằng chứng vận hành đủ tốt. Khi dữ liệu không đáng tin cậy hoặc mô hình drift, phải nhận biết được trạng thái đó và quay về phương pháp an toàn.
