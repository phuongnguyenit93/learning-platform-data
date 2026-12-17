# Đưa ra dự báo hoặc khuyến nghị không nêu giả định và mức bất định

> **Chương:** Sai lầm thường gặp  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao dự báo và khuyến nghị cần nêu giả định, mức bất định?

Một báo cáo vận hành nói: “Ngày mai sẽ có 1.200 booking cần hỗ trợ, vì vậy cần bố trí 15 nhân viên.” Con số nghe chính xác, nhưng người đọc chưa biết:

- 1.200 là dự báo điểm hay giới hạn trên?
- Dự báo áp dụng cho ngày, khu vực và loại booking nào?
- Dữ liệu đã đủ trưởng thành hay còn booking chưa cập nhật trạng thái?
- Mô hình giả định nhu cầu, thời tiết, giá và nguồn cung không đổi hay có kịch bản?
- Sai số dự báo trong quá khứ là bao nhiêu?
- 15 nhân viên được tính theo năng suất và thời lượng xử lý nào?
- Nếu nhu cầu cao hơn 20%, kế hoạch có còn đáp ứng được không?

Một dự báo không có giả định dễ bị hiểu thành lời hứa. Một khuyến nghị không có bất định dễ tạo cảm giác chắc chắn giả tạo. Cả hai đều có thể dẫn đến quyết định thiếu chuẩn bị.

Dự báo là ước lượng về một kết quả chưa quan sát. Khuyến nghị là lựa chọn hành động dựa trên mục tiêu, bằng chứng, chi phí, ràng buộc và rủi ro. Chúng liên quan nhưng không giống nhau:

- Dự báo trả lời: **điều gì có thể xảy ra, với mức bất định nào?**
- Khuyến nghị trả lời: **nên làm gì, dựa trên giả định và mức chấp nhận rủi ro nào?**

Bài học này giúp chuyển từ một con số đơn lẻ sang thông tin đủ để người ra quyết định hiểu phạm vi, điều kiện, rủi ro và cách ứng phó khi thực tế khác dự báo.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dự báo điểm, khoảng tin cậy và khoảng dự báo.
2. Giải thích các nguồn bất định trong dữ liệu, tham số, mô hình và tương lai.
3. Viết rõ giả định về population, thời gian, nguồn dữ liệu và điều kiện vận hành.
4. Phân biệt bất định ngẫu nhiên và bất định do thiếu hiểu biết.
5. Diễn giải percentile, prediction interval và confidence interval đúng nghĩa.
6. Xây dựng kịch bản cơ sở, thuận lợi và bất lợi.
7. Thực hiện sensitivity analysis cho giả định quan trọng.
8. Đánh giá độ hiệu chỉnh (calibration) của xác suất dự báo.
9. Đánh giá sai số theo horizon, nhóm và thời điểm.
10. Chọn ngưỡng quyết định dựa trên chi phí và hậu quả.
11. Phân biệt dự báo chính xác với hành động có giá trị kinh doanh.
12. Viết khuyến nghị gắn với bằng chứng, giả định, giới hạn và trigger.
13. Dùng Python, R và SQL để tạo và kiểm tra dự báo có uncertainty.
14. Theo dõi drift, forecast error và điều kiện cần cập nhật.
15. Tự giải bài tập và đối chiếu đáp án.

## 3. Dự báo điểm không phải lời khẳng định chắc chắn

Dự báo điểm (point forecast) là một con số đại diện, ví dụ:
- 1.200 booking ngày mai.
- Tỷ lệ hủy dự kiến 8%.
- Thời gian xử lý ticket trung vị dự kiến 2,5 giờ.
- Doanh thu tuần tới dự kiến 4,2 tỷ đồng.

Con số này có thể là mean, median, mode hoặc một quantile của phân phối dự báo. Cần nói rõ nó đại diện cho thống kê nào.

Nếu mô hình dự báo số booking có phân phối rộng từ 900 đến 1.600, chỉ công bố 1.200 sẽ che mất rủi ro nhu cầu vượt năng lực. Nếu dự báo xác suất hủy là 8%, không có nghĩa chính xác 8% mọi nhóm khách hoặc mọi khu vực sẽ hủy.

Cách trình bày tốt:
> Dự báo điểm là 1.200 booking cho ngày mai; khoảng dự báo 80% là 1.050–1.390 theo mô hình và dữ liệu hiện có.

Khoảng này vẫn phụ thuộc mô hình, giả định và độ bao phủ lịch sử. Nó không phải giới hạn tuyệt đối và cũng không đảm bảo giá trị thực tế nằm trong khoảng.

## 4. Phân biệt confidence interval và prediction interval

Hai loại khoảng thường bị nhầm:

| Loại khoảng | Mô tả | Trả lời câu hỏi |
| --- | --- | --- |
| Confidence interval (CI) | Bất định của ước lượng một tham số/đại lượng trung bình theo phương pháp suy luận | Giá trị trung bình/hiệu ứng population có thể nằm ở đâu? |
| Prediction interval (PI) | Bất định cho một quan sát hoặc outcome tương lai | Một kết quả tương lai có thể nằm trong khoảng nào? |
| Credible interval | Khoảng xác suất hậu nghiệm của tham số theo mô hình Bayesian | Với mô hình và prior đã chọn, xác suất hậu nghiệm tham số nằm trong khoảng là bao nhiêu? |

Ví dụ:
- CI 95% cho mean thời gian xử lý ticket: khoảng bất định về mean population.
- PI 95% cho một ticket mới: khoảng dự đoán thời gian của ticket đó, thường rộng hơn vì bao gồm cả biến thiên giữa ticket.
- Credible interval 95%: diễn giải xác suất trực tiếp theo posterior, có điều kiện trên mô hình và prior.

Không gọi mọi khoảng là “khoảng tin cậy”. Ghi phương pháp, đối tượng được ước lượng và giả định. PI của tổng nhu cầu ngày mai cũng khác PI của một booking đơn lẻ; phải xác định đúng đại lượng dự báo.

Trong cách diễn giải frequentist, CI 95% không có nghĩa sau khi đã tính xong, tham số cố định có xác suất 95% nằm trong chính khoảng đó. Ý nghĩa là nếu lặp lại quy trình lấy mẫu và xây khoảng trong điều kiện giả định đúng, khoảng được tạo ra sẽ bao phủ tham số khoảng 95% số lần. Với credible interval Bayesian, có thể diễn giải xác suất hậu nghiệm của tham số nằm trong khoảng, có điều kiện trên mô hình và prior đã chọn.

## 5. Mức bất định không chỉ đến từ mô hình

Có nhiều nguồn bất định:

| Nguồn | Ví dụ | Cách xem xét |
| --- | --- | --- |
| Measurement/data | Timestamp sai, trạng thái cập nhật trễ | Data quality, reconciliation |
| Sampling | Chỉ quan sát một mẫu hoặc một nhóm | Sampling design, weights, CI |
| Parameter | Tham số được ước lượng từ dữ liệu hữu hạn | Standard error, bootstrap, posterior |
| Model | Nhiều mô hình hợp lý cho kết quả khác nhau | Backtesting, model comparison |
| Aleatory | Biến thiên tự nhiên của nhu cầu/booking | Prediction distribution |
| Epistemic | Thiếu hiểu biết về hành vi hoặc cơ chế | Thu thập thêm bằng chứng, scenario |
| Future/external | Thời tiết, giá, chính sách, đối thủ thay đổi | Scenario và monitoring |
| Operational | Nhân sự nghỉ, năng suất, giới hạn xử lý | Capacity buffer và contingency |

Một khoảng dự báo hẹp không có nghĩa mọi nguồn bất định đã được tính. Mô hình có thể bỏ sót một cú sốc chưa từng có trong dữ liệu lịch sử.

## 6. Aleatory và epistemic uncertainty

**Aleatory uncertainty** là biến thiên vốn có của quá trình, chẳng hạn số booking đến mỗi giờ dao động ngẫu nhiên ngay cả khi điều kiện không đổi. Có thể mô tả bằng phân phối xác suất và prediction interval.

**Epistemic uncertainty** đến từ điều chưa biết hoặc mô hình chưa mô tả đủ, chẳng hạn:
- Chính sách mới chưa có dữ liệu lịch sử.
- Một khu vực vừa mở nên sample nhỏ.
- Không biết một đối tác lớn sẽ tiếp tục hoạt động hay không.
- Feature quan trọng bị thiếu.
- Cơ chế tạo dữ liệu đã thay đổi.

Tăng số quan sát có thể giảm một phần epistemic uncertainty nếu dữ liệu mới phù hợp, nhưng không xóa được cú sốc tương lai. Cần phân biệt hai loại để chọn cách ứng phó: mô tả biến thiên, thu thập thêm dữ liệu, tạo kịch bản hoặc giữ phương án dự phòng.

## 7. Giả định là một phần của kết quả, không phải ghi chú phụ

Mỗi forecast hoặc recommendation nên nêu các giả định có ảnh hưởng đáng kể:

- **Population:** đối tượng nào nằm trong phạm vi?
- **Time window:** thời gian dự báo và cutoff dữ liệu?
- **Data maturity:** các outcome đã đủ thời gian quan sát chưa?
- **Business definition:** booking, cancellation, active customer được định nghĩa ra sao?
- **Process stability:** quy trình, giá, chính sách có giữ nguyên không?
- **External factors:** có giả định thời tiết, ngày lễ hoặc campaign không?
- **Model scope:** mô hình áp dụng ở đâu, không áp dụng ở đâu?
- **Operational capacity:** nhân sự và năng suất có thay đổi không?
- **Decision constraints:** ngân sách, SLA và mức rủi ro chấp nhận được?

Giả định cần cụ thể và có thể kiểm tra. “Thị trường ổn định” quá mơ hồ; “không có thay đổi giá hoặc chính sách trong 7 ngày forecast” có thể được theo dõi.

## 8. Ca thực hành: dự báo booking cần hỗ trợ trong 24 giờ

Một nhóm vận hành muốn dự báo số booking cần hỗ trợ trong ngày tiếp theo để lập lịch nhân sự.

**Dữ liệu và số liệu dưới đây hoàn toàn giả định, chỉ dùng để học tập.**

- Population: booking đủ điều kiện ở 3 khu vực A, B, C.
- Outcome: booking phát sinh ít nhất một yêu cầu hỗ trợ trong 24 giờ sau khi tạo.
- Horizon: ngày 16/12/2026, theo giờ Việt Nam.
- Data cutoff: 12:00 ngày 15/12/2026, theo giờ Việt Nam.
- Forecast point: 1.200 booking cần hỗ trợ.
- Prediction interval 80%: 1.050–1.390 booking.
- Nhân sự: một nhân viên có thể xử lý trung bình 80 booking tương đương trong ca, giả định theo dữ liệu vận hành đã kiểm tra.
- Kế hoạch cơ sở: 15 nhân viên, năng lực danh nghĩa 1.200 booking/ca.

Câu hỏi quan trọng không chỉ là 1.200 có đúng hay không. Khoảng dự báo cho thấy có khả năng nhu cầu vượt 1.200. Nếu thiếu nhân sự gây vi phạm SLA, nhóm cần xem chi phí overtime, điều chuyển hoặc backlog.

Phải xác minh:
- PI được backtest trên horizon một ngày và có calibration phù hợp không?
- Outcome đã đủ maturity hay còn ticket cập nhật trễ?
- Năng suất 80 booking/ca có khác theo khu vực/loại ticket không?
- Có campaign, ngày lễ, thời tiết hoặc thay đổi policy không?
- Có đủ nhân sự linh hoạt để xử lý kịch bản cao không?

## 9. Viết giả định theo dạng có thể kiểm tra

Thay vì ghi:
> Dự báo dựa trên dữ liệu lịch sử và điều kiện bình thường.

Hãy ghi:
- Không có thay đổi lớn về giá, chính sách hoặc luồng booking trước ngày dự báo.
- Dữ liệu booking được cập nhật đến cutoff đã nêu; ticket trễ được xử lý theo quy tắc maturity.
- Năng suất 80 booking tương đương/nhân viên/ca áp dụng cho cơ cấu ticket gần đây.
- Tỷ trọng khu vực được giả định theo cơ cấu quan sát trong 4 tuần gần nhất.
- Không có gián đoạn hệ thống hoặc sự kiện ngoại lệ chưa được đưa vào mô hình.

Với mỗi giả định, ghi:
- Nguồn hoặc lý do.
- Mức độ quan trọng.
- Cách kiểm tra.
- Người/nhóm chịu trách nhiệm.
- Hành động nếu giả định không còn đúng.

## 10. Phân biệt giả định, dữ kiện và quyết định

| Loại | Ví dụ | Cách ghi |
| --- | --- | --- |
| Dữ kiện quan sát | Có 1.180 booking cần hỗ trợ ngày hôm qua | Source, cutoff, query |
| Giả định | Năng suất trung bình là 80 booking/ca | Reference period, owner, uncertainty |
| Mô hình output | Forecast point 1.200 | Model version, horizon, interval |
| Quyết định | Xếp lịch 16 nhân viên | Decision owner, cost, constraints |
| Trigger | Nếu forecast vượt 1.300 thì gọi nhân sự dự phòng | Threshold, action, owner |

Không trình bày giả định như dữ kiện đã được xác minh. Không trình bày quyết định của quản lý như thể đó là output toán học bắt buộc từ mô hình.


## 11. Diễn giải prediction interval đúng cách

Giả sử forecast có khoảng dự báo 80% từ 1.050 đến 1.390 booking. Cách diễn giải phù hợp:

> Theo mô hình, dữ liệu và điều kiện đã nêu, khoảng dự báo 80% cho tổng booking cần hỗ trợ là 1.050–1.390.

Không diễn giải thành:
- Chắc chắn nhu cầu nằm trong khoảng.
- 80% khả năng mỗi khu vực có nhu cầu nằm trong khoảng đó.
- Mô hình đúng 80% cho mọi ngày và mọi điều kiện.
- 10% dưới và 10% trên là hai giới hạn tuyệt đối.

Nếu interval được hiệu chỉnh đúng trên các ngày tương tự, trong dài hạn khoảng 80% outcome thực tế sẽ nằm trong khoảng dự báo 80%. Nhưng coverage có thể sai khi có drift, sample nhỏ, thay đổi quy trình hoặc đánh giá không đúng horizon.

Cần ghi:
- Prediction target và aggregation level.
- Forecast horizon.
- Interval level (80%, 90%, 95%).
- Phương pháp tạo interval.
- Backtest coverage và sample period.
- Giới hạn áp dụng.

## 12. Khoảng dự báo cần được kiểm tra calibration

Một khoảng dự báo 80% được gọi là calibrated nếu trên nhiều trường hợp tương đồng, tỷ lệ outcome thực tế nằm trong khoảng xấp xỉ 80%.

Ví dụ:
- Có 100 ngày test độc lập, mỗi ngày có một khoảng dự báo 80%.
- Nếu 79 ngày có actual nằm trong khoảng, empirical coverage là 79%.
- Nếu chỉ 45 ngày nằm trong khoảng, interval có vẻ quá hẹp hoặc mô hình/đánh giá có vấn đề.
- Nếu 99 ngày nằm trong khoảng, interval có thể quá rộng, dù chưa đủ kết luận chỉ từ một mẫu.

Calibration cần đánh giá theo horizon, season, khu vực và các nhóm có đủ dữ liệu. Coverage tổng thể tốt có thể che việc một khu vực có coverage thấp.

Cũng cần kiểm tra **sharpness**: trong các mô hình có coverage tương đương, khoảng hẹp hơn thường hữu ích hơn. Tuy nhiên, không thu hẹp interval bằng cách bỏ qua uncertainty chỉ để biểu đồ đẹp.

## 13. Phân biệt calibration và accuracy

Hai khái niệm này không giống nhau:

- **Accuracy/point error:** dự báo điểm gần giá trị thực tế đến mức nào?
- **Calibration:** xác suất hoặc khoảng dự báo có đúng tần suất dài hạn không?
- **Sharpness:** phân phối/khoảng dự báo tập trung đến mức nào?

Một mô hình có mean absolute error thấp vẫn có thể tạo prediction interval quá hẹp. Một mô hình có coverage đúng nhưng interval rất rộng có thể không hữu ích cho quyết định.

Nên đánh giá đồng thời:
- MAE/RMSE hoặc metric phù hợp cho point forecast.
- Coverage và width của prediction interval.
- Calibration plot cho xác suất.
- Sai số theo horizon và subgroup.
- Tác động quyết định nếu forecast sai.

## 14. Kịch bản không phải khoảng xác suất

Scenario analysis mô tả kết quả dưới các giả định khác nhau:

| Kịch bản | Giả định ví dụ | Nhu cầu |
| --- | --- | ---: |
| Thuận lợi | Nhu cầu thấp hơn, tỷ lệ ticket giảm | 1.050 |
| Cơ sở | Theo xu hướng gần đây | 1.200 |
| Bất lợi | Campaign tăng booking và ticket phát sinh | 1.450 |

Các con số giả định để minh họa. Ba kịch bản không tự động có xác suất 1/3 mỗi kịch bản. Chúng là các trạng thái điều kiện, không phải prediction interval trừ khi có mô hình xác suất và phương pháp suy ra tương ứng.

Trong ca thực hành, kịch bản bất lợi 1.450 cao hơn cận trên PI 80% là 1.390. Đây có thể là một stress scenario nằm ngoài khoảng dự báo trung tâm, chẳng hạn khi có campaign hoặc gián đoạn chưa được mô hình phản ánh. Không gán xác suất cho nó nếu chưa có căn cứ; dùng nó để kiểm tra sức chịu đựng và chuẩn bị contingency.

Một kịch bản hữu ích cần:
- Mô tả điều kiện kích hoạt.
- Nêu biến thay đổi và mức thay đổi.
- Giải thích căn cứ.
- Tính tác động tới outcome.
- Nêu hành động nếu kịch bản xảy ra.

## 15. Phân tích độ nhạy: giả định nào làm quyết định đổi?

Sensitivity analysis thay đổi từng giả định hoặc một nhóm giả định trong phạm vi hợp lý để xem kết quả và quyết định thay đổi ra sao.

Ví dụ năng suất xử lý:
- 70 booking/nhân viên/ca.
- 80 booking/nhân viên/ca.
- 90 booking/nhân viên/ca.

Nếu forecast là 1.200:
- 70/ca cần khoảng 17,2 nhân viên, tức ít nhất 18 nếu không có overtime.
- 80/ca cần 15 nhân viên.
- 90/ca cần khoảng 13,4 nhân viên, tức ít nhất 14.

Kết luận “cần 15 nhân viên” phụ thuộc mạnh vào giả định năng suất 80. Nếu năng suất thực tế giảm khi ticket phức tạp hơn, capacity danh nghĩa có thể không đạt.

Nên thay đổi giả định quan trọng một cách có hệ thống và ghi:
- Baseline value.
- Low/high value.
- Nguồn hoặc cơ sở chọn range.
- Thay đổi output.
- Điểm mà quyết định chuyển trạng thái.

## 16. One-way, two-way và probabilistic sensitivity

| Phương pháp | Cách làm | Khi hữu ích |
| --- | --- | --- |
| One-way | Thay một giả định, giữ các yếu tố khác | Tìm driver quan trọng |
| Two-way | Thay hai giả định theo lưới | Xem tương tác đơn giản |
| Scenario | Thay một nhóm giả định nhất quán | Kịch bản business |
| Probabilistic | Lấy mẫu nhiều giá trị theo phân phối giả định | Lan truyền uncertainty |
| Threshold/break-even | Tìm mức mà lựa chọn tối ưu đổi | Đặt trigger vận hành |

Probabilistic sensitivity không biến giả định chủ quan thành sự thật. Phân phối đầu vào cần căn cứ, phụ thuộc giữa các biến cần xem xét, và output phải được kiểm tra. Nếu không biết correlation giữa volume và ticket rate, giả định độc lập có thể tạo ra dải kết quả sai.

## 17. Dự báo theo horizon: càng xa thường càng bất định

Forecast một ngày tới thường khác forecast 30 ngày hoặc 12 tháng:
- Thời tiết, campaign, nguồn cung và policy có thêm thời gian thay đổi.
- Sai số từng bước có thể tích lũy.
- Data freshness và cohort maturity khác nhau.
- Một số feature chỉ biết sau thời điểm dự báo.

Đánh giá riêng theo horizon:
- 1 ngày.
- 7 ngày.
- 30 ngày.
- Các mốc dài hơn nếu có mục tiêu kinh doanh.

Không lấy MAE trung bình của mọi horizon để khẳng định mô hình tốt cho từng horizon. Báo forecast horizon, cutoff và feature availability để tránh leakage.

## 18. Đừng dùng dữ liệu tương lai để tạo forecast trong quá khứ

Khi backtest, tại mỗi forecast origin chỉ dùng dữ liệu đã có ở thời điểm đó. Các lỗi phổ biến:
- Dùng status cuối cùng để dự báo một sự kiện xảy ra trước đó.
- Dùng số booking đã hoàn tất trong tương lai.
- Tạo feature rolling window có chứa ngày cần dự báo.
- Dùng dữ liệu cập nhật sau cutoff.
- Chọn model/threshold bằng test period rồi báo hiệu suất trên chính period đó.

Dùng rolling-origin evaluation hoặc time-based split. Lưu forecast origin, data cutoff và thời điểm feature thực sự có sẵn.

## 19. Dự báo xác suất cần được hiệu chỉnh

Một model dự báo xác suất hủy 0,8 cho 100 booking có thể được đánh giá bằng cách xem trong nhóm tương tự, khoảng 80 booking có thực sự hủy không. Không yêu cầu từng booking có outcome đúng bằng xác suất; calibration là thuộc tính ở tập dự báo.

Các cách đánh giá:
- Reliability diagram: chia dự báo thành bins và so mean predicted probability với observed rate.
- Brier score: mean squared error của xác suất cho outcome nhị phân.
- Log loss: phạt mạnh dự báo xác suất rất tự tin nhưng sai.
- Calibration by subgroup: kiểm tra theo khu vực, kênh, loại booking và cohort.

Một model có ranking tốt (AUC cao) vẫn có thể xác suất chưa calibrated. Nếu quyết định dựa trên expected cost, calibration rất quan trọng.

## 20. Trình bày bất định bằng biểu đồ và bảng

Có thể dùng:
- Fan chart cho forecast theo thời gian với nhiều dải PI.
- Error bar hoặc interval plot cho nhóm.
- Scenario table cho giả định và hành động.
- Tornado chart cho sensitivity.
- Reliability diagram cho probability calibration.
- Residual plot và backtest chart cho forecast diagnostics.

~~~mermaid
flowchart LR
    A[Forecast point] --> B[Prediction interval]
    B --> C[Scenarios and sensitivity]
    C --> D[Cost and constraints]
    D --> E[Conditional recommendation]
    E --> F[Trigger and monitoring]
~~~

Một forecast chart cần chú thích:
- Đường giữa là mean, median hay quantile forecast?
- Các dải là prediction interval hay confidence interval?
- Mức 80%, 90% hoặc 95%.
- Ngày forecast bắt đầu và cutoff dữ liệu.
- Actual historical và forecast có cùng định nghĩa không?

Đừng dùng vùng tô màu mà không giải thích nó biểu thị gì. Người đọc có thể nhầm dải uncertainty với min/max hoặc target range.


## 21. Từ forecast sang quyết định cần thêm hàm mục tiêu

Forecast 1.200 booking không tự trả lời cần xếp bao nhiêu nhân viên. Để quyết định, cần biết:
- Chi phí thiếu năng lực (backlog, SLA breach, mất khách).
- Chi phí dư năng lực (overtime tối thiểu, ca nhàn rỗi, điều chuyển).
- Mức dịch vụ cần đạt.
- Năng suất thực tế và phân phối thời gian xử lý.
- Khả năng bổ sung nhân sự trong ngày.
- Ràng buộc lịch, ngân sách và kỹ năng.

Cùng một forecast có thể dẫn tới hành động khác nhau nếu chi phí thiếu năng lực khác nhau. Nếu thiếu 1 nhân viên gây backlog nhỏ, có thể chọn năng lực thấp hơn. Nếu thiếu năng lực ảnh hưởng khiếu nại hoặc giao dịch quan trọng, nhóm có thể chọn buffer cao hơn.

Khuyến nghị phải gắn forecast với hàm mục tiêu hoặc tiêu chí kinh doanh, không chỉ chọn con số gần point forecast.

## 22. Chọn ngưỡng dựa trên chi phí sai lầm

Với một quyết định dạng cảnh báo:
- False positive: gọi thêm nhân viên nhưng nhu cầu không tăng.
- False negative: không gọi thêm nhân viên dù nhu cầu tăng.

Ngưỡng phù hợp phụ thuộc chi phí hai loại sai lầm. Nếu false negative gây hậu quả lớn, ngưỡng kích hoạt có thể thấp hơn. Nếu overtime rất đắt và hậu quả thiếu năng lực thấp, ngưỡng có thể cao hơn.

Với dự báo xác suất \(p\), nếu chi phí false positive là \(C_{FP}\) và false negative là \(C_{FN}\), một quy tắc đơn giản trong bài toán nhị phân có thể so sánh expected cost của hai hành động. Không mặc định ngưỡng 0,5 là tối ưu.

Phải ghi:
- Đơn vị quyết định.
- Chi phí/thiệt hại của từng sai lầm.
- Ai xác nhận các cost assumptions.
- Ngưỡng và lý do.
- Hậu quả nếu threshold không còn phù hợp.

## 23. Chọn quantile forecast theo mức rủi ro chấp nhận

Nếu cần đảm bảo capacity đủ cho phần lớn ngày, có thể dùng quantile forecast thay vì mean forecast:

- P50: mức trung vị, khoảng một nửa ngày có thể cao hơn.
- P80: mức chỉ khoảng 20% ngày vượt nếu calibration phù hợp.
- P90: mức chỉ khoảng 10% ngày vượt nếu calibration phù hợp.
- P95: mức cao hơn, thường giảm rủi ro thiếu năng lực nhưng có thể tăng chi phí dư.

Ví dụ, nếu nhu cầu P80 là 1.350 booking và mỗi nhân viên xử lý 80 booking tương đương/ca, capacity theo P80 là:

\[
\left\lceil\frac{1350}{80}\right\rceil=17\text{ nhân viên}.
\]

Đây không phải “đúng 80% nhân viên” hay bảo đảm tuyệt đối. Nó là cách chuyển quantile nhu cầu thành mức capacity dưới giả định năng suất và calibration đã nêu.

Chọn P80 hay P90 là quyết định risk appetite, không phải tham số kỹ thuật mà analyst tự quyết một mình.

## 24. Expected cost: so sánh các phương án thay vì chọn một con số duy nhất

Một quyết định có thể so sánh expected cost của các phương án:

\[
E(C(a))=\sum_s P(s)\,C(a,s),
\]

trong đó \(a\) là hành động, \(s\) là kịch bản, \(P(s)\) là xác suất kịch bản và \(C(a,s)\) là chi phí khi hành động đó gặp kịch bản đó.

Ví dụ minh họa:
- Phương án A: xếp 15 nhân viên cố định.
- Phương án B: xếp 15 nhân viên và giữ 2 nhân viên dự phòng on-call.
- Phương án C: xếp 17 nhân viên ngay.

Để tính expected cost, cần xác suất kịch bản và chi phí:
- Chi phí ca nhân viên.
- Chi phí on-call.
- Chi phí overtime.
- Chi phí backlog/SLA.
- Khả năng gọi dự phòng đúng thời điểm.

Nếu chưa có xác suất đáng tin, không tự gán xác suất cho các kịch bản. Có thể trình bày bảng chi phí theo từng scenario và để decision owner chọn mức chịu rủi ro.

## 25. Ví dụ: capacity theo ba kịch bản nhu cầu

Dùng giả định của ca mục 8: mỗi nhân viên xử lý 80 booking tương đương/ca.

| Kịch bản | Nhu cầu | Nhân viên tối thiểu (làm tròn lên) |
| --- | ---: | ---: |
| Thuận lợi | 1.050 | 14 |
| Cơ sở | 1.200 | 15 |
| Bất lợi | 1.450 | 19 |

Cách tính là \(\lceil demand / 80 \rceil\). Nếu xếp 15 nhân viên:
- Capacity danh nghĩa: 1.200 booking.
- Scenario bất lợi thiếu 250 booking tương đương, trước khi tính overtime hoặc điều phối.
- Scenario thuận lợi có 150 booking capacity dư.

Một phương án linh hoạt có thể là xếp 15 nhân viên cơ sở, chuẩn bị 4 người dự phòng/điều chuyển và đặt trigger khi forecast cập nhật vượt ngưỡng. Phương án này chỉ hợp lý nếu nhân sự dự phòng thực sự sẵn sàng và được gọi kịp thời.

## 26. Khuyến nghị phải nêu cả bằng chứng và điều kiện

Một khuyến nghị có thể dùng cấu trúc:

1. **Action:** đề xuất hành động cụ thể.
2. **Evidence:** dữ liệu, metric, mô hình và kết quả hỗ trợ.
3. **Assumptions:** điều kiện cần đúng.
4. **Uncertainty:** khoảng, sai số, scenario hoặc giới hạn.
5. **Trade-off:** chi phí, lợi ích và rủi ro.
6. **Scope:** áp dụng cho ai, khu vực và thời gian nào.
7. **Trigger:** điều kiện cần cập nhật hoặc đổi hành động.
8. **Owner:** ai quyết định và ai theo dõi.

Ví dụ:
> Đề xuất xếp 15 nhân viên cơ sở và giữ phương án gọi thêm tối đa 4 người. Forecast điểm là 1.200 booking, PI 80% là 1.050–1.390; capacity 15 người ở mức 80 booking/người/ca. Giả định năng suất và cơ cấu ticket tương tự 4 tuần gần nhất, không có campaign lớn hoặc gián đoạn hệ thống. Nếu forecast cập nhật vượt 1.300 hoặc ticket rate tăng trên ngưỡng vận hành, trưởng ca kích hoạt nhân sự dự phòng. Owner vận hành xác nhận chi phí và khả năng on-call trước khi chốt lịch.

Đây là ví dụ cách diễn đạt, không phải khuyến nghị vận hành thật.

## 27. Không biến tương quan thành khuyến nghị nhân quả

Nếu dữ liệu cho thấy khu vực có nhiều ticket cũng có tỷ lệ hủy cao, không thể kết luận tăng nhân sự sẽ làm giảm hủy. Có thể có nguyên nhân chung như:
- Nhu cầu cao hơn.
- Tài sản ít sẵn có.
- Thời tiết hoặc giao thông.
- Thời gian phản hồi dài.
- Cơ cấu booking khác nhau.

Khuyến nghị nhân quả cần bằng chứng phù hợp: randomized experiment, quasi-experiment hoặc thiết kế causal inference có giả định được kiểm tra. Nếu chỉ có phân tích quan sát, hãy viết “có liên hệ”, “đồng biến” hoặc “gợi ý cần kiểm tra”, không viết “gây ra”.

Forecast nhu cầu cũng không phải bằng chứng cho hiệu quả của một can thiệp. Cần tách dự báo outcome nếu không hành động khỏi ước lượng tác động khi thực hiện hành động.

## 28. Đưa giới hạn vào ngay phần kết luận

Không giấu các giới hạn ở appendix nếu chúng có thể đổi quyết định. Nêu:
- Nhóm/horizon có dữ liệu ít.
- Feature bị thiếu hoặc cập nhật trễ.
- Mô hình chưa được kiểm định trong điều kiện mới.
- Khoảng dự báo chưa đạt coverage mục tiêu.
- Scenario phụ thuộc giả định chưa xác minh.
- Năng suất hoặc cost assumption chưa được owner xác nhận.
- Forecast không bao gồm sự kiện ngoại lệ.
- Khuyến nghị chưa được thử nghiệm nhân quả.

Một kết luận tốt có thể nói:
> Kết quả phù hợp để lập kế hoạch cơ sở trong điều kiện tương tự lịch sử. Độ bất định tăng ở khu vực C do sample nhỏ; mô hình chưa được kiểm định trong giai đoạn campaign lớn. Không dùng kết quả này để tự động điều chỉnh giá hoặc hạn chế booking.

## 29. Phân biệt “không biết” với “không có rủi ro”

Không có dữ liệu về một sự kiện không có nghĩa sự kiện đó không thể xảy ra. Nếu lịch sử không có campaign lớn, model không thể tự chứng minh nhu cầu trong campaign sẽ bình thường.

Cách ghi:
- “Chưa có dữ liệu đủ để ước lượng” thay vì “không có ảnh hưởng”.
- “Không quan sát thấy trong giai đoạn test” thay vì “không thể xảy ra”.
- “Chưa đánh giá” thay vì “đã kiểm tra và không có rủi ro”.
- “Khoảng dự báo không bao gồm kịch bản X” nếu kịch bản đó ngoài phạm vi mô hình.

Ngôn ngữ chính xác giúp người ra quyết định hiểu đâu là bằng chứng, đâu là giả định và đâu là khoảng trống kiến thức.

## 30. Khuyến nghị theo mức độ bằng chứng

Có thể phân loại khuyến nghị:

| Mức | Bằng chứng | Cách diễn đạt |
| --- | --- | --- |
| Mạnh | Kết quả lặp lại, dữ liệu đủ, thiết kế phù hợp, uncertainty và rủi ro được kiểm | “Nên triển khai trong phạm vi đã kiểm định…” |
| Có điều kiện | Kết quả ủng hộ nhưng còn giả định hoặc giới hạn | “Có thể thử ở phạm vi X nếu điều kiện Y được xác nhận…” |
| Thăm dò | Tín hiệu ban đầu, sample nhỏ hoặc phương pháp chưa xác nhận | “Đề xuất thử nghiệm/thu thập thêm dữ liệu…” |
| Chưa đủ bằng chứng | Thiếu dữ liệu, mục đích hoặc assumptions quan trọng | “Chưa nên ra quyết định; cần xác minh…” |

Đây là ngôn ngữ quản trị gợi ý, không phải thang điểm pháp lý hay thống kê chuẩn hóa. Nêu rõ bằng chứng nào khiến khuyến nghị ở mức đó.


## 31. Python: tạo khoảng dự báo thực nghiệm từ residual backtest

Ví dụ dưới đây dùng residual trên validation period để minh họa cách tạo một khoảng dự báo thực nghiệm. Giả sử validation có actual và forecast từ các forecast origin không chồng lấn, cùng horizon với lần dự báo sắp tới.

~~~python
import numpy as np
import pandas as pd

validation = pd.DataFrame({
    "actual": [1080, 1170, 1250, 1120, 1320, 1190, 1400, 1150],
    "forecast": [1100, 1200, 1200, 1180, 1250, 1200, 1280, 1170],
})

validation["residual"] = (
    validation["actual"] - validation["forecast"]
)

q10, q90 = validation["residual"].quantile([0.10, 0.90])

next_point_forecast = 1200
lower = max(0, next_point_forecast + q10)
upper = max(0, next_point_forecast + q90)

print({
    "point_forecast": next_point_forecast,
    "empirical_interval_80": (lower, upper),
})
~~~

Đây là cách minh họa đơn giản, không phải phương pháp PI phổ quát. Nó dựa trên giả định residual validation đại diện cho residual tương lai và có thể dịch chuyển cộng vào forecast điểm. Nếu sai số thay đổi theo mùa, horizon, mức nhu cầu hoặc khu vực, cần phân tầng hoặc dùng mô hình phân phối phù hợp. Mẫu validation nhỏ cũng làm quantiles không ổn định.

## 32. Python: kiểm tra coverage và width của prediction interval

~~~python
import numpy as np

actual = np.array([1080, 1170, 1250, 1120, 1320, 1190, 1400, 1150])
lower = np.array([1000, 1050, 1100, 1000, 1100, 1050, 1150, 1020])
upper = np.array([1250, 1350, 1400, 1300, 1450, 1380, 1500, 1320])

covered = (actual >= lower) & (actual <= upper)

coverage = covered.mean()
mean_width = (upper - lower).mean()

print({
    "empirical_coverage": coverage,
    "mean_interval_width": mean_width,
    "n": len(actual),
})
~~~

Coverage trong mẫu này là tỷ lệ actual nằm giữa lower và upper. Cần đánh giá trên nhiều forecast origin và theo từng horizon; 8 quan sát không đủ để khẳng định interval được calibrated. Nếu forecast theo ngày có serial dependence, cần tính đến cấu trúc thời gian khi ước lượng uncertainty.

## 33. Python: sensitivity cho năng suất và nhu cầu

~~~python
import numpy as np
import pandas as pd

demand_scenarios = pd.DataFrame({
    "scenario": ["favorable", "base", "adverse"],
    "demand": [1050, 1200, 1450],
})

productivity_values = [70, 80, 90]

sensitivity = demand_scenarios.assign(key=1).merge(
    pd.DataFrame({"per_staff_capacity": productivity_values, "key": 1}),
    on="key"
).drop(columns="key")

sensitivity["staff_required"] = np.ceil(
    sensitivity["demand"] / sensitivity["per_staff_capacity"]
).astype(int)

print(sensitivity)
~~~

Bảng cho thấy quyết định phụ thuộc đồng thời vào nhu cầu và năng suất. Range năng suất 70–90 phải có căn cứ, ví dụ lịch sử theo loại ticket/ca. Không chọn range chỉ để kết quả khớp ngân sách.

## 34. Python: Brier score cho xác suất hủy booking

~~~python
import numpy as np

actual_cancelled = np.array([1, 0, 1, 0, 0, 1, 0, 0])
predicted_probability = np.array([0.8, 0.2, 0.6, 0.4, 0.3, 0.7, 0.1, 0.2])

brier_score = np.mean(
    (predicted_probability - actual_cancelled) ** 2
)

print("Brier score:", brier_score)
~~~

Brier score càng thấp thường càng tốt khi so trên cùng dataset và cùng định nghĩa outcome. Nhưng không dùng một score để so các population khác nhau mà bỏ qua base rate, sample size và decision cost. Kết hợp reliability diagram, log loss và subgroup calibration khi phù hợp.

## 35. R: tạo khoảng dự báo từ residual validation

~~~r
validation <- data.frame(
  actual = c(1080, 1170, 1250, 1120, 1320, 1190, 1400, 1150),
  forecast = c(1100, 1200, 1200, 1180, 1250, 1200, 1280, 1170)
)

validation$residual <- (
  validation$actual - validation$forecast
)

residual_quantiles <- quantile(
  validation$residual,
  probs = c(0.10, 0.90),
  names = FALSE
)

point_forecast <- 1200
prediction_interval <- pmax(
  0,
  point_forecast + residual_quantiles
)

list(
  point_forecast = point_forecast,
  empirical_interval_80 = prediction_interval
)
~~~

Diễn giải và giới hạn giống ví dụ Python: cần residual cùng horizon, đại diện cho điều kiện tương lai và đủ số lượng. Với dữ liệu mùa vụ, thay đổi phương sai hoặc có trend, nên dùng phương pháp dự báo tạo interval phù hợp và kiểm coverage ngoài mẫu.

## 36. R: tính coverage và độ rộng khoảng

~~~r
actual <- c(1080, 1170, 1250, 1120, 1320, 1190, 1400, 1150)
lower <- c(1000, 1050, 1100, 1000, 1100, 1050, 1150, 1020)
upper <- c(1250, 1350, 1400, 1300, 1450, 1380, 1500, 1320)

covered <- actual >= lower & actual <= upper

c(
  empirical_coverage = mean(covered),
  mean_interval_width = mean(upper - lower),
  n = length(actual)
)
~~~

Đây là thống kê kiểm tra trên một tập đánh giá; cần kiểm tra coverage theo horizon, khu vực và thời kỳ. Một khoảng có coverage cao do quá rộng chưa chắc hữu ích.

## 37. SQL: đánh giá coverage theo horizon và khu vực

Ví dụ PostgreSQL, giả sử bảng lưu từng forecast origin, actual, lower/upper bound, horizon và khu vực. Mỗi dòng phải đại diện cho một forecast target đã được ghép đúng với actual sau khi outcome mature.

~~~sql
SELECT
    horizon_days,
    area_group,
    COUNT(*) AS forecast_cases,
    AVG(
        CASE
          WHEN actual_value >= lower_bound
           AND actual_value <= upper_bound
          THEN 1.0
          ELSE 0.0
        END
    ) AS empirical_coverage,
    AVG(upper_bound - lower_bound) AS mean_interval_width,
    AVG(ABS(actual_value - point_forecast)) AS mae
FROM analytics.forecast_backtest
WHERE interval_level = 0.80
  AND actual_matured = TRUE
GROUP BY horizon_days, area_group
ORDER BY horizon_days, area_group;
~~~

Đối chiếu empirical_coverage với mức danh nghĩa 0,80, nhưng không yêu cầu từng subgroup nhỏ phải đúng 0,80 tuyệt đối. Cần xem số case, uncertainty của coverage, dependence theo thời gian và sự thay đổi population.

## 38. SQL: không dùng actual tương lai trước forecast cutoff

Ví dụ truy vấn kiểm tra các forecast record có thời điểm tạo sau cutoff dự báo:

~~~sql
SELECT
    forecast_id,
    forecast_origin,
    data_cutoff,
    created_at,
    horizon_days
FROM analytics.forecast_backtest
WHERE created_at < forecast_origin
   OR data_cutoff > forecast_origin;
~~~

Các dòng được trả về cần điều tra vì có thể chứa record được tạo hoặc dữ liệu được cập nhật sau thời điểm forecast origin. Tùy kiến trúc, created_at của forecast record và data_cutoff có ý nghĩa khác nhau; xác định rõ timestamp semantics trước khi kết luận leakage.


## 39. Quy trình từ forecast đến recommendation

Dùng quy trình sau để tránh nhảy từ một con số sang hành động:

1. **Define decision:** xác định quyết định, người quyết định, mục tiêu và ràng buộc.
2. **Define target:** nêu population, outcome, unit, horizon và cutoff.
3. **Check data:** kiểm tra freshness, maturity, missingness, grain và lineage.
4. **Build baseline:** tạo forecast đơn giản làm mốc so sánh.
5. **Backtest:** đánh giá ngoài mẫu theo đúng forecast origin và horizon.
6. **Quantify uncertainty:** tạo prediction interval hoặc distribution; kiểm coverage.
7. **State assumptions:** ghi giả định, nguồn, owner và trigger.
8. **Run scenarios:** thay đổi driver quan trọng trong phạm vi có căn cứ.
9. **Translate to options:** tính capacity, cost, service level và trade-off.
10. **Recommend conditionally:** nêu hành động, bằng chứng, giới hạn và trigger.
11. **Monitor:** theo dõi actual, forecast error, calibration và thay đổi môi trường.
12. **Reassess:** cập nhật khi giả định, data, process hoặc decision scope thay đổi.

## 40. Mẫu trình bày forecast và recommendation

~~~text
DECISION
- Quyết định cần hỗ trợ:
- Decision owner:
- Mục tiêu / ràng buộc:

FORECAST
- Target / unit:
- Population / geography:
- Forecast horizon:
- Data cutoff / snapshot:
- Point forecast và loại statistic:
- Prediction interval / level:
- Backtest period / coverage:
- Error metrics theo horizon:

ASSUMPTIONS
- Giả định chính:
- Nguồn / căn cứ:
- Owner xác nhận:
- Cách theo dõi:
- Trigger khi giả định sai:

SCENARIOS / SENSITIVITY
- Base:
- Favorable:
- Adverse:
- Driver quan trọng:
- Break-even / threshold:

RECOMMENDATION
- Hành động đề xuất:
- Bằng chứng:
- Trade-offs / expected cost:
- Phạm vi áp dụng:
- Điều kiện / hạn chế:
- Trigger và contingency:
- Người phê duyệt:

MONITORING
- Actual vs forecast:
- Coverage / calibration:
- Error theo nhóm:
- Drift / data freshness:
- Review date / owner:
~~~

Không cần điền mọi trường cho một phân tích đơn giản, nhưng không bỏ qua trường có thể thay đổi quyết định. Nếu chưa biết, ghi rõ “chưa xác định” và giao owner, không tự điền một giả định như dữ kiện.

## 41. Những lỗi thường gặp khi đưa dự báo và khuyến nghị

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ báo point forecast | Che mất khoảng biến thiên | Báo PI và backtest coverage |
| Gọi PI là CI | Sai đối tượng diễn giải | Ghi đúng loại khoảng |
| Không nêu horizon/cutoff | Không biết dự báo cho thời điểm nào | Ghi origin, cutoff, horizon |
| Xem interval là giới hạn chắc chắn | Outcome vẫn có thể nằm ngoài | Nêu coverage và ngoại lệ |
| Dùng residual không cùng horizon | Khoảng không phản ánh sai số tương lai | Tạo interval theo horizon |
| Không kiểm calibration | Xác suất/khoảng có thể quá tự tin | Backtest coverage, reliability |
| Dùng kịch bản như xác suất | Scenario không có probability mặc định | Tách scenario khỏi distribution |
| Giả định điều kiện không đổi mà không ghi | Forecast bị dùng sai bối cảnh | Viết giả định và trigger |
| Chỉ có base case | Không chuẩn bị cho adverse case | Scenario và contingency |
| Chọn ngưỡng 0,5 mặc định | Bỏ qua cost và base rate | Decision threshold theo expected cost |
| Tối ưu accuracy thay vì decision value | Model tốt chưa chắc hành động tốt | Đánh giá cost/benefit |
| Biến tương quan thành nguyên nhân | Khuyến nghị có thể sai cơ chế | Thiết kế causal phù hợp |
| Nêu khuyến nghị không có owner | Không ai chịu trách nhiệm hành động | Ghi decision owner |
| Không theo dõi sau triển khai | Không biết giả định còn đúng không | Monitoring và reassessment |

## 42. Bài tập thực hành: dự báo và khuyến nghị có bất định

Dùng ca dự báo tải hỗ trợ ở mục 8 và các ví dụ giả định trong bài. Hãy tự giải trước khi xem đáp án.

### A. Khái niệm và diễn giải

1. Phân biệt point forecast và prediction interval.
2. CI 95% cho mean khác PI 95% cho một outcome tương lai thế nào?
3. Vì sao không được diễn giải PI 80% là outcome chắc chắn nằm trong khoảng?
4. Nêu bốn nguồn bất định ngoài sampling noise.
5. Phân biệt aleatory và epistemic uncertainty.
6. Nêu sáu giả định nên ghi cho forecast tải hỗ trợ.
7. Phân biệt dữ kiện quan sát, giả định, model output và quyết định.
8. Vì sao một forecast interval hẹp chưa chắc là bằng chứng tốt?

### B. Calibration, scenarios và sensitivity

9. Trong 100 ngày test, 79 actual nằm trong PI 80%. Empirical coverage là bao nhiêu? Có thể kết luận gì?
10. Nếu chỉ 45/100 actual nằm trong PI 80%, điều gì cần điều tra?
11. Phân biệt calibration, accuracy và sharpness.
12. Vì sao ba kịch bản favorable/base/adverse không mặc định có xác suất bằng nhau?
13. Với nhu cầu 1.200 và năng suất 70 booking/nhân viên, cần tối thiểu bao nhiêu nhân viên?
14. Với nhu cầu 1.450 và năng suất 80 booking/nhân viên, cần tối thiểu bao nhiêu nhân viên?
15. Nếu năng suất thay đổi 70, 80, 90, vì sao recommendation có thể thay đổi?
16. Nêu hai trường hợp nên dùng probabilistic sensitivity thay vì chỉ one-way sensitivity.
17. Vì sao phải đánh giá riêng từng forecast horizon?
18. Nêu ba ví dụ data leakage trong backtesting.

### C. Quyết định và khuyến nghị

19. Vì sao forecast 1.200 booking không tự trả lời cần bao nhiêu nhân viên?
20. Phân biệt false positive và false negative trong quyết định gọi nhân sự dự phòng.
21. Vì sao threshold 0,5 không luôn tối ưu?
22. Nếu chọn P90 capacity, điều đó thể hiện lựa chọn gì về risk appetite?
23. Nêu sáu thành phần của một khuyến nghị có căn cứ.
24. Vì sao không thể kết luận tăng nhân sự sẽ giảm tỷ lệ hủy chỉ từ tương quan?
25. Viết một trigger vận hành dựa trên forecast cập nhật.
26. Nêu bốn giới hạn cần công bố nếu khu vực C có sample nhỏ và campaign lớn chưa từng xuất hiện trong dữ liệu.
27. Phân biệt “chưa có dữ liệu” và “không có rủi ro”.
28. Nêu bốn việc cần monitor sau khi triển khai recommendation.
29. Khi assumption về năng suất không còn đúng, cần làm gì?
30. Viết một recommendation ngắn cho ca mục 8, nêu point forecast, PI, assumption, action và contingency.

## 43. Đáp án và hướng suy luận cho 30 bài tập

1. Point forecast là một giá trị đại diện; PI mô tả khoảng dự báo cho outcome tương lai theo mô hình và điều kiện đã nêu.
2. CI nói về bất định của tham số/mean; PI nói về một quan sát hoặc tổng outcome tương lai, thường bao gồm cả biến thiên giữa các outcome nên rộng hơn.
3. PI có coverage danh nghĩa theo điều kiện và hiệu chỉnh; một outcome cụ thể vẫn có thể nằm ngoài khoảng.
4. Data quality, parameter, model choice, external events, process change, missing features, measurement và operational uncertainty.
5. Aleatory là biến thiên vốn có; epistemic là bất định do thiếu hiểu biết hoặc thiếu dữ liệu/mô hình.
6. Population, horizon, cutoff/maturity, process stability, campaign/weather/policy, productivity/capacity, area mix và ticket definition.
7. Dữ kiện là điều quan sát được; giả định là điều tạm coi đúng; model output là ước lượng; quyết định là lựa chọn của owner dựa trên mục tiêu và trade-off.
8. Interval có thể hẹp do undercoverage hoặc bỏ sót nguồn bất định; cần kiểm coverage và điều kiện áp dụng.
9. 79/100 = 79%. Gần 80% trong mẫu này nhưng cần uncertainty, độc lập, horizon, subgroup và thời kỳ để đánh giá calibration.
10. PI có thể quá hẹp, residual distribution không đại diện, drift, leakage, outcome maturity hoặc cách backtest sai.
11. Accuracy đo gần actual; calibration đo xác suất/coverage có đúng tần suất; sharpness đo mức tập trung/hẹp của phân phối hoặc interval.
12. Kịch bản là các trạng thái điều kiện; xác suất cần mô hình hoặc bằng chứng riêng, không tự bằng nhau.
13. ceil(1200/70) = ceil(17,14...) = 18 nhân viên.
14. ceil(1450/80) = ceil(18,125) = 19 nhân viên.
15. Capacity mỗi người thay đổi số nhân viên cần; năng suất phải có căn cứ và có thể phụ thuộc loại ticket/ca.
16. Khi nhiều driver biến động đồng thời và có phân phối đầu vào đáng tin; khi muốn lan truyền uncertainty hoặc ước lượng xác suất vượt ngưỡng.
17. Sai số thường tăng theo horizon và feature availability khác nhau; gộp horizon che chất lượng ở từng thời hạn.
18. Dùng status cuối cùng chưa có ở forecast origin; rolling feature chứa ngày tương lai; data cutoff sau origin; dùng test period để chọn threshold.
19. Cần capacity mỗi nhân viên, mix ticket, SLA, chi phí thiếu/dư năng lực, dự phòng và constraints.
20. False positive là gọi thêm khi không cần; false negative là không gọi khi nhu cầu vượt năng lực.
21. Threshold tối ưu phụ thuộc cost false positive/negative, base rate và capacity; 0,5 chỉ phù hợp một số trường hợp cân bằng cụ thể.
22. Chấp nhận capacity cao hơn để giảm xác suất thiếu năng lực; mức này cần owner xác nhận và PI phải calibrated.
23. Action, evidence, assumptions, uncertainty, trade-off, scope, trigger và owner (nêu ít nhất sáu).
24. Tương quan có thể do nhu cầu, cơ cấu booking, tài sản, thời tiết hoặc yếu tố chung; cần thiết kế causal để đánh giá tác động can thiệp.
25. Ví dụ: nếu forecast cập nhật cho ngày kế tiếp vượt 1.300 booking hoặc PI upper bound vượt 1.400, trưởng ca xác minh dữ liệu và kích hoạt phương án dự phòng theo lịch.
26. Sample nhỏ, uncertainty lớn, coverage theo khu vực chưa chắc chắn, campaign ngoài phạm vi lịch sử, feature chưa mature và không nên tự động quyết định.
27. “Chưa có dữ liệu” là chưa thể đánh giá; “không có rủi ro” là một kết luận cần bằng chứng. Không được đồng nhất hai điều này.
28. Actual vs forecast, interval coverage, error theo horizon/area, data freshness, productivity, SLA/backlog và trigger.
29. Cập nhật assumption, chạy sensitivity/forecast mới, đánh giá lại capacity và recommendation, thông báo owner; không tiếp tục dùng con số cũ như còn đúng.
30. Ví dụ: “Forecast điểm là 1.200 booking, PI 80% là 1.050–1.390. Đề xuất xếp 15 nhân viên cơ sở theo năng suất giả định 80 booking/ca và giữ tối đa 4 người dự phòng. Giả định ticket mix và process tương tự 4 tuần gần nhất; nếu forecast vượt 1.300 hoặc năng suất thực tế giảm dưới 75, trưởng ca kích hoạt điều chuyển và cập nhật forecast. Owner vận hành xác nhận chi phí/on-call; PI cần được kiểm coverage theo horizon trước khi dùng thường kỳ.”

## 44. Checklist trước khi phát hành forecast hoặc recommendation

~~~text
A. TARGET / DATA
[ ] Decision, population, outcome, unit và horizon được ghi.
[ ] Data cutoff, snapshot, timezone và maturity được ghi.
[ ] Grain, denominator, missingness và lineage đã kiểm.
[ ] Feature chỉ dùng thông tin có sẵn tại forecast origin.
[ ] Baseline và backtest theo đúng horizon đã có.

B. UNCERTAINTY / ASSUMPTIONS
[ ] Point forecast nêu rõ mean/median/quantile.
[ ] CI và PI được gọi đúng tên, đúng đối tượng.
[ ] Interval level, method, coverage và width được ghi.
[ ] Calibration được kiểm theo horizon/subgroup phù hợp.
[ ] Assumptions có nguồn, owner và cách theo dõi.
[ ] Aleatory và epistemic uncertainty được cân nhắc.
[ ] Scenarios không bị trình bày như probability nếu chưa có căn cứ.
[ ] Sensitivity range và driver có cơ sở.

C. DECISION / RECOMMENDATION
[ ] Cost false positive/false negative được cân nhắc.
[ ] Threshold/quantile gắn với risk appetite.
[ ] Capacity, constraints và trade-offs được tính.
[ ] Khuyến nghị có evidence, scope, assumptions và owner.
[ ] Trigger và contingency khi forecast lệch được xác định.
[ ] Correlation không bị diễn giải thành causal effect.
[ ] Giới hạn và nhóm có dữ liệu mỏng được công bố.

D. MONITORING
[ ] Owner theo dõi actual vs forecast.
[ ] Coverage, calibration và error được theo dõi.
[ ] Data freshness, drift và process changes được cảnh báo.
[ ] Có lịch review và điều kiện cập nhật/rollback.
~~~

## 45. Kết luận: con số dự báo cần đi cùng điều kiện và lựa chọn

Một dự báo điểm là tóm tắt, không phải lời hứa. Khoảng dự báo mô tả bất định của outcome tương lai theo mô hình, dữ liệu và điều kiện đã nêu; calibration phải được kiểm bằng backtest phù hợp. Giả định về population, cutoff, quy trình, yếu tố bên ngoài và năng lực vận hành cần được viết rõ để người đọc biết khi nào forecast còn áp dụng.

Khuyến nghị còn cần thêm mục tiêu, chi phí, ràng buộc, mức chịu rủi ro và người chịu trách nhiệm. Cùng một forecast 1.200 booking có thể dẫn đến kế hoạch 15 nhân viên cơ sở, 17 nhân viên theo P80 hoặc phương án linh hoạt có nhân sự dự phòng, tùy năng suất và hậu quả thiếu năng lực. Không có lựa chọn nào tự động đúng nếu chưa xác nhận các giả định.

Trong ca học tập, point forecast 1.200 đi cùng PI 80% là 1.050–1.390; kịch bản bất lợi 1.450 có thể cần 19 nhân viên ở năng suất 80 booking/ca. Vì vậy, báo cáo nên nêu phương án cơ sở, contingency, trigger và owner thay vì chỉ ghi “cần 15 nhân viên”.

**Thông điệp cuối:** Dự báo có ích khi người đọc hiểu nó dựa trên dữ liệu nào, giả định gì, sai số ra sao và điều gì sẽ khiến quyết định thay đổi. Một khuyến nghị tốt không che bất định; nó biến bất định thành kịch bản, ngưỡng theo dõi và phương án hành động có trách nhiệm.

