# Theo dõi chất lượng, mức sử dụng và giá trị của tài sản BI

## 1. Vì sao cần đo lường tài sản BI sau khi phát hành?

Một dashboard đã được triển khai chưa có nghĩa là nó đang hoạt động tốt. Báo cáo có thể refresh thành công nhưng dữ liệu cũ; có nhiều lượt xem nhưng người dùng không tìm được câu trả lời; hoặc tiết kiệm thời gian cho nhóm phân tích nhưng không cải thiện quyết định kinh doanh. Nếu chỉ đếm số dashboard đã tạo hoặc số lượt truy cập, tổ chức khó biết tài sản BI nào đáng tin cậy, được sử dụng và tạo ra giá trị.

Quản trị BI cần theo dõi ba nhóm kết quả riêng:

1. **Chất lượng và độ tin cậy:** dữ liệu có đúng, đủ, mới, nhất quán và sẵn sàng không?
2. **Mức sử dụng và khả năng áp dụng:** đúng nhóm người dùng có dùng tài sản BI để hoàn thành công việc không?
3. **Giá trị kinh doanh:** tài sản có giúp tiết kiệm công sức, giảm rủi ro, tăng doanh thu hoặc cải thiện quyết định không?

Ba nhóm có liên quan nhưng không thay thế nhau. Một báo cáo có thể rất ổn định nhưng ít người cần dùng; một báo cáo phổ biến vẫn có thể chứa KPI sai; và thời gian xem nhiều không tự chứng minh giá trị kinh doanh.

Trong **BUSINESS_INTELLIGENCE**, doanh nghiệp cần chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế báo cáo và tổ chức cập nhật để hỗ trợ quyết định. Bài học thuộc chương **Quản trị BI**, tập trung theo dõi chất lượng, mức sử dụng và giá trị của tài sản BI trong suốt vòng đời.

Sau bài học, người học có thể:

1. Lập danh mục tài sản BI và xác định chủ sở hữu.
2. Định nghĩa chỉ số chất lượng, độ mới và độ tin cậy có mẫu số rõ ràng.
3. Thiết kế scorecard theo mức độ quan trọng của tài sản.
4. Đo mức tiếp cận, sử dụng lặp lại và khả năng hoàn thành tác vụ.
5. Đánh giá giá trị bằng baseline, mục tiêu và kết quả có thể xác minh.
6. Phân biệt lợi ích quy đổi thời gian với khoản tiết kiệm tiền thực tế.
7. Tổ chức rà soát định kỳ và quyết định cải thiện, hợp nhất hoặc ngừng tài sản.
8. Thiết lập quy trình quản trị dựa trên bằng chứng và người chịu trách nhiệm.

## 2. Xác định tài sản BI cần quản trị

Tài sản BI không chỉ là dashboard. Một báo cáo có thể phụ thuộc vào semantic model, data mart, dataset, extract, workbook, lịch refresh và các quy tắc truy cập. Danh mục nên ghi nhận cả các thành phần quan trọng phía sau.

### 2.1. Các loại tài sản

| Loại tài sản | Ví dụ | Rủi ro nếu không quản trị |
| --- | --- | --- |
| Dashboard / report | Dashboard doanh thu tháng | KPI sai, ít người dùng, quyền quá rộng |
| Workbook / spreadsheet | Excel báo cáo ngân sách | Công thức hỏng, bản sao không kiểm soát |
| Semantic model | Mô hình doanh thu dùng chung | Định nghĩa measure không nhất quán |
| Data mart / dataset | Mart đơn hàng ngày | Dữ liệu thiếu, sai grain, refresh trễ |
| Extract / cache | Tableau extract, cache truy vấn | Dữ liệu cũ hoặc lỗi làm mới |
| Pipeline / schedule | Job nạp và biến đổi dữ liệu | Thất bại âm thầm, phụ thuộc không rõ |
| Metric definition | Doanh thu thuần, khách hàng hoạt động | Các nhóm dùng cùng tên nhưng khác công thức |

### 2.2. Trường thông tin tối thiểu trong danh mục

| Trường | Mục đích |
| --- | --- |
| asset_id | Định danh ổn định, không phụ thuộc tên hiển thị |
| asset_name / asset_type | Tên và loại tài sản |
| business_purpose | Quyết định hoặc quy trình mà tài sản hỗ trợ |
| business_owner | Người chịu trách nhiệm về mục đích và giá trị |
| technical_owner | Người chịu trách nhiệm vận hành kỹ thuật |
| data_owner / steward | Người xác nhận ý nghĩa, chất lượng và định nghĩa dữ liệu |
| criticality | Mức độ quan trọng: critical, high, normal |
| source_and_dependencies | Nguồn, model, pipeline và tài sản phụ thuộc |
| audience | Nhóm người dùng mục tiêu |
| refresh_sla | Nhịp cập nhật và thời hạn sẵn sàng |
| security_classification | Phân loại dữ liệu và quyền truy cập |
| last_reviewed_at | Ngày rà soát gần nhất |
| lifecycle_status | Draft, active, under_review, deprecated, retired |

Không cần tạo một biểu mẫu phức tạp cho mọi file nhỏ. Tuy nhiên, tài sản có KPI dùng chung, dữ liệu nhạy cảm hoặc ảnh hưởng quyết định quan trọng phải có chủ sở hữu và thông tin phụ thuộc rõ ràng.

## 3. Phân công trách nhiệm quản trị

Quản trị BI cần có người chịu trách nhiệm cho cả ý nghĩa kinh doanh lẫn vận hành kỹ thuật. Không nên để trạng thái “cả nhóm cùng sở hữu” khiến không ai xử lý khi chất lượng giảm.

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Business owner | Xác định mục đích, người dùng, KPI và giá trị kỳ vọng |
| Data owner | Phê duyệt định nghĩa và quyền sử dụng dữ liệu |
| Data steward | Theo dõi metadata, quy tắc chất lượng và vấn đề dữ liệu |
| BI / analytics owner | Duy trì model, measure, report và tài liệu |
| Platform / operations | Theo dõi pipeline, refresh, hiệu năng và khả dụng |
| Security / governance | Kiểm soát quyền, phân loại, audit và chính sách |
| Người dùng đại diện | Phản hồi khả năng sử dụng và kết quả công việc |

### 3.1. Ma trận RACI minh họa

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = được tham vấn, I = được thông báo.

| Hoạt động | Business owner | Data owner/steward | BI owner | Platform ops | Security |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa KPI | A | C | R | I | I |
| Quy tắc chất lượng dữ liệu | C | A/R | R | C | I |
| Vận hành refresh | I | C | C | A/R | I |
| Rà soát mức sử dụng | A | I | R | C | I |
| Đánh giá giá trị | A/R | C | C | I | I |
| Quyền truy cập | C | C | R | C | A |
| Ngừng tài sản | A | C | R | C | C |

Mỗi hoạt động nên có một vai trò A rõ ràng. Cấu trúc thực tế có thể khác theo quy mô tổ chức, nhưng trách nhiệm phải được ghi trong danh mục tài sản.

## 4. Đo chất lượng và độ tin cậy

### 4.1. Phân biệt chất lượng dữ liệu với chất lượng dịch vụ

- **Data quality** đo dữ liệu có đáp ứng quy tắc nghiệp vụ hay không.
- **Service reliability** đo pipeline, model và báo cáo có sẵn sàng đúng thời điểm hay không.
- **Report correctness** đo KPI, bộ lọc và phép tổng hợp có phản ánh đúng định nghĩa hay không.

Một pipeline chạy thành công không chứng minh dữ liệu chính xác. Tương tự, dữ liệu nguồn đúng nhưng dashboard không refresh cũng không đáp ứng nhu cầu người dùng.

### 4.2. Các chiều chất lượng dữ liệu

| Chiều | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| Accuracy | Giá trị có phản ánh thực tế hoặc nguồn chuẩn không? | Đối chiếu doanh thu với sổ bán hàng đã duyệt |
| Completeness | Trường và bản ghi bắt buộc có đầy đủ không? | Tỷ lệ đơn có order_id, order_date, amount |
| Validity | Giá trị có đúng kiểu và miền cho phép không? | Amount không âm nếu nghiệp vụ không cho phép âm |
| Uniqueness | Khóa có duy nhất ở grain đã định nghĩa không? | order_id không trùng |
| Consistency | Các hệ thống và kỳ báo cáo có cùng quy tắc không? | Mã vùng thống nhất giữa CRM và mart |
| Timeliness | Dữ liệu có sẵn trong thời hạn yêu cầu không? | Partition ngày D-1 đến trước 06:00 |
| Integrity | Quan hệ và tham chiếu có hợp lệ không? | Mọi order.customer_id tham chiếu khách hàng hợp lệ |

Không phải chiều nào cũng đo được bằng một truy vấn. Accuracy thường cần đối chiếu với nguồn được công nhận, kiểm tra nghiệp vụ hoặc lấy mẫu; không nên gọi một phép kiểm tra kỹ thuật đơn giản là bằng chứng accuracy tuyệt đối.

### 4.3. Định nghĩa chỉ số chất lượng

Mỗi chỉ số cần có tên, ý nghĩa, công thức, grain, phạm vi, tần suất, ngưỡng và chủ sở hữu. Ví dụ:

| Chỉ số | Công thức minh họa | Lưu ý |
| --- | --- | --- |
| Completeness rate | Số bản ghi đủ trường bắt buộc / tổng bản ghi cần kiểm tra × 100% | Phải xác định trường bắt buộc |
| Validity rate | Số giá trị đạt quy tắc / tổng giá trị được kiểm tra × 100% | Ghi rõ quy tắc và ngoại lệ |
| Uniqueness rate | Số khóa duy nhất hợp lệ / tổng khóa cần kiểm tra × 100% | Nêu cách xử lý NULL và trùng |
| Referential integrity rate | Số khóa tham chiếu hợp lệ / tổng khóa tham chiếu có giá trị × 100% | Mẫu số không bao gồm NULL nếu quy tắc cho phép |
| Reconciliation variance | Tổng báo cáo − tổng nguồn chuẩn | Có thể đo cả số tuyệt đối và tỷ lệ |
| Freshness lag | Thời điểm hiện tại − thời điểm dữ liệu nghiệp vụ mới nhất | Phải cùng múi giờ và cùng khái niệm thời gian |

Ví dụ completeness: trong 10.000 đơn của kỳ, có 9.950 đơn đủ order_id, order_date và sales_amount. Completeness rate = 9.950 / 10.000 × 100% = **99,5%**.

Ví dụ uniqueness: có 10.000 dòng nhưng chỉ 9.990 order_id không trùng và hợp lệ; uniqueness rate theo định nghĩa trên = **99,9%**. Nếu có NULL hoặc khóa trùng, phải ghi rõ chúng được tính vào tử số hay mẫu số để các kỳ so sánh nhất quán.

## 5. Đo freshness, refresh reliability và availability

### 5.1. Freshness

Freshness cho biết dữ liệu mới nhất phản ánh thời điểm nghiệp vụ nào, không chỉ là lúc job chạy xong. Có thể theo dõi:

- source_max_event_time: thời điểm sự kiện mới nhất ở nguồn.
- loaded_at: thời điểm dữ liệu được nạp vào kho.
- model_refreshed_at: thời điểm semantic model hoặc extract được làm mới.
- report_as_of_time: thời điểm dữ liệu mà báo cáo tuyên bố phản ánh.

Không thay thế event time bằng load time. Một batch vừa tải xong vẫn có thể chỉ chứa giao dịch của ngày hôm trước.

### 5.2. Refresh success rate

Refresh success rate = số lần chạy thành công / tổng số lần chạy được lên lịch × 100%.

Ví dụ có 30 lần chạy theo lịch trong tháng, 29 lần thành công: success rate = 29/30 = **96,7%**.

Nên đo thêm:

- On-time rate: số lần hoàn tất trước deadline / số lần chạy theo lịch.
- Mean time to recover (MTTR): thời gian trung bình từ khi phát hiện lỗi đến khi dịch vụ phục hồi.
- Failure count theo nguyên nhân: nguồn trễ, lỗi schema, timeout, credential hoặc quality gate.
- Số lần chạy lại và số lần phát hành dữ liệu degraded.

### 5.3. Availability

Availability có thể đo bằng thời gian người dùng có thể truy cập báo cáo chia cho tổng thời gian dịch vụ cam kết hoạt động, sau khi áp dụng quy tắc bảo trì đã thống nhất.

Không đồng nhất availability với refresh success rate. Dashboard có thể mở được nhưng dữ liệu stale; pipeline có thể refresh thành công nhưng người dùng không truy cập được vì quyền hoặc nền tảng lỗi.

## 6. Thiết kế scorecard chất lượng

### 6.1. Chọn ngưỡng theo mức độ quan trọng

Không nên dùng cùng một ngưỡng cho mọi tài sản. Dashboard điều hành doanh thu hằng ngày có yêu cầu freshness nghiêm ngặt hơn một báo cáo nghiên cứu chỉ cập nhật mỗi tháng.

Ví dụ ngưỡng minh họa:

| Chỉ số | Critical asset | Standard asset |
| --- | --- | --- |
| Refresh success rate theo tháng | ≥ 99% | ≥ 97% |
| On-time rate | ≥ 98% | ≥ 95% |
| Completeness rate | ≥ 99,5% | ≥ 98% |
| Validity rate | ≥ 99,5% | ≥ 98% |
| KPI reconciliation variance | 0 hoặc trong tolerance được duyệt | Trong tolerance được duyệt |
| Freshness | Theo SLA cụ thể của báo cáo | Theo SLA cụ thể của báo cáo |

Đây là ngưỡng ví dụ, không phải chuẩn chung cho mọi doanh nghiệp. Owner phải phê duyệt ngưỡng, tolerance, thời gian đo và ngoại lệ. Với chỉ số tiền, tolerance có thể phụ thuộc làm tròn, thời điểm ghi nhận và chính sách kế toán.

### 6.2. Trạng thái scorecard

| Trạng thái | Cách hiểu | Hành động |
| --- | --- | --- |
| Green | Tất cả kiểm soát trọng yếu đạt | Tiếp tục vận hành |
| Amber | Có chỉ số gần ngưỡng hoặc lỗi nhỏ có kiểm soát | Theo dõi, lập hành động khắc phục |
| Red | Vi phạm SLA, KPI sai hoặc lỗi bảo mật trọng yếu | Cảnh báo owner, hạn chế phát hành nếu cần |
| Unknown | Thiếu log hoặc chưa có bằng chứng | Không mặc định xem là Green; bổ sung đo lường |

Một tài sản không nên được gắn Green chỉ vì không có cảnh báo. Nếu không thu thập dữ liệu kiểm tra, trạng thái đúng là Unknown.

### 6.3. Không chỉ nhìn điểm tổng hợp

Nếu tạo một điểm chất lượng chung, phải công bố thành phần và trọng số. Một điểm 95/100 không được che khuất một lỗi nghiêm trọng như RLS sai hoặc doanh thu bị nhân đôi. Một số kiểm soát nên là hard gate: vi phạm bảo mật, KPI trọng yếu sai hoặc thiếu dữ liệu bắt buộc có thể khiến tài sản Red bất kể điểm trung bình.

## 7. Đo mức sử dụng và mức độ chấp nhận

### 7.1. Chọn mẫu số đúng

Lượt xem tổng thể không cho biết báo cáo có tiếp cận đúng người dùng mục tiêu. Cần xác định audience đã được phê duyệt và nhóm người dùng có nhu cầu thực sự.

Một số chỉ số:

| Chỉ số | Công thức / ý nghĩa |
| --- | --- |
| Active users | Số người dùng duy nhất có ít nhất một hành động có ý nghĩa trong kỳ |
| Adoption rate | Người dùng mục tiêu hoạt động trong kỳ / tổng người dùng mục tiêu × 100% |
| Returning user rate | Người dùng hoạt động trong cả kỳ hiện tại và kỳ trước / người dùng hoạt động kỳ hiện tại × 100% |
| Usage frequency | Số phiên hoặc hành động có ý nghĩa trên mỗi người dùng hoạt động |
| Task success rate | Số tác vụ phân tích hoàn thành / tổng tác vụ được quan sát × 100% |
| Time to answer | Thời gian để người dùng tìm được câu trả lời hoặc hoàn thành công việc |
| Self-service rate | Yêu cầu được người dùng tự xử lý qua BI / tổng yêu cầu thuộc phạm vi tự phục vụ × 100% |

Định nghĩa “hoạt động” phải loại trừ truy cập tự động, health check, refresh service account và bot nếu mục tiêu là đo người dùng thật.

### 7.2. Ví dụ adoption

Một dashboard có 50 người dùng mục tiêu đã được xác định. Trong tháng có 36 người thực hiện ít nhất một hành động có ý nghĩa:

Adoption rate = 36 / 50 × 100% = **72%**.

Trong 36 người hoạt động, 24 người cũng hoạt động trong tháng trước:

Returning user rate = 24 / 36 × 100% = **66,7%**.

Không lấy tổng số tài khoản được cấp quyền làm mẫu số nếu nhiều tài khoản không có nhu cầu sử dụng. Ngược lại, cũng không thu hẹp audience sau khi đo chỉ để làm tỷ lệ adoption trông cao hơn; thay đổi nhóm mục tiêu phải có lý do nghiệp vụ và được owner xác nhận.

### 7.3. Lượt xem không phải giá trị

Một dashboard có 10.000 lượt xem có thể chỉ được mở tự động trong TV phòng họp hoặc refresh lại nhiều lần bởi một số người. Nên kết hợp:

- Người dùng duy nhất và nhóm vai trò.
- Người dùng quay lại theo tuần/tháng.
- Hành động có ý nghĩa như lọc, drill, export được phép hoặc dùng trong quy trình.
- Khảo sát ngắn về khả năng tìm thông tin.
- Quan sát tác vụ và phỏng vấn người dùng.
- Kết quả công việc mà báo cáo hỗ trợ.

Chỉ thu thập telemetry phù hợp chính sách quyền riêng tư. Dùng dữ liệu tổng hợp, giới hạn truy cập log và không theo dõi cá nhân quá mức cần thiết.

## 8. Đo giá trị kinh doanh của tài sản BI

### 8.1. Bắt đầu từ quyết định hoặc quy trình

Mỗi tài sản cần gắn với một kết quả cụ thể:

- Rút ngắn thời gian lập báo cáo tuần.
- Phát hiện sớm đơn hàng bất thường.
- Giảm thời gian đối soát giữa các phòng ban.
- Cải thiện khả năng dự báo tồn kho.
- Giảm lỗi do dùng nhiều phiên bản KPI.
- Hỗ trợ quyết định điều chỉnh giá hoặc phân bổ ngân sách.

Tránh mục tiêu mơ hồ như “tăng tính minh bạch” nếu không có cách quan sát hoặc xác minh kết quả.

### 8.2. Thiết lập baseline và target

Trước khi phát hành hoặc trước khi thay đổi quy trình, ghi baseline:

| Kết quả | Baseline | Target | Cách đo |
| --- | --- | --- | --- |
| Thời gian lập báo cáo tuần | 8 giờ | 3 giờ | Nhật ký công việc |
| Thời gian đối soát doanh thu | 5 giờ | 2 giờ | Theo dõi tác vụ |
| Tỷ lệ KPI phải sửa sau phát hành | 6% | < 1% | Lịch sử chỉnh sửa |
| Thời gian tìm đơn bất thường | 45 phút | 15 phút | Bài kiểm tra tác vụ |

Baseline cần cùng định nghĩa, cùng phạm vi và cùng cách đo với kết quả sau triển khai. Nếu thay đổi nguồn, quy trình hoặc nhóm người dùng cùng lúc, phải ghi nhận để tránh gán toàn bộ tác động cho dashboard.

### 8.3. Quy đổi thời gian thành giá trị

Ví dụ minh họa: 12 chuyên viên giảm được trung bình 2,5 giờ mỗi tuần nhờ báo cáo tự động. Dùng 4,33 tuần/tháng:

- Thời gian giải phóng mỗi tháng = 12 × 2,5 × 4,33 = **129,9 giờ**.
- Nếu chi phí lao động quy đổi là 300.000 đồng/giờ, giá trị năng lực được giải phóng = 129,9 × 300.000 = **38.970.000 đồng/tháng**.

Đây là giá trị quy đổi của thời gian, không tự động là khoản tiền mặt tiết kiệm. Chỉ ghi nhận là tiết kiệm chi phí thực tế nếu tổ chức giảm được chi phí hoặc sử dụng phần thời gian đó cho công việc có giá trị đã xác minh.

### 8.4. ROI và giới hạn diễn giải

Nếu tổng chi phí vận hành BI liên quan là 18.000.000 đồng/tháng, phép tính minh họa:

ROI = (38.970.000 − 18.000.000) / 18.000.000 × 100% = **116,5%**.

Chỉ số này là ROI theo giá trị năng lực quy đổi, với giả định toàn bộ 129,9 giờ được sử dụng hiệu quả. Không trình bày như ROI tiền mặt nếu chưa có bằng chứng tiết kiệm hoặc doanh thu tăng thêm. Nên báo cáo riêng:

- Giờ công được giải phóng.
- Chi phí thực tế tránh được.
- Lợi ích doanh thu hoặc biên lợi nhuận đã xác minh.
- Chi phí nền tảng, phát triển, vận hành và hỗ trợ.

Không cộng trùng cùng một lợi ích dưới nhiều tên, ví dụ vừa ghi toàn bộ giờ công tiết kiệm vừa ghi toàn bộ chi phí nhân sự tương ứng như hai khoản lợi ích độc lập.

## 9. Kết hợp chất lượng, sử dụng và giá trị trong một scorecard

Một scorecard tài sản nên trình bày ba nhóm riêng, sau đó mới đưa ra nhận định tổng thể.

### 9.1. Ví dụ dashboard doanh thu tháng

Giả sử dashboard doanh thu có các số liệu trong tháng:

| Nhóm | Chỉ số | Kết quả | Mục tiêu |
| --- | --- | ---: | ---: |
| Reliability | Refresh success | 29/30 = 96,7% | ≥ 99% |
| Delivery | On-time rate | 28/30 = 93,3% | ≥ 98% |
| Freshness | Source event lag at release | 42 phút | ≤ 30 phút |
| Data quality | Quality checks passed | 118/120 = 98,3% | ≥ 99,5% |
| Adoption | Người dùng hoạt động | 36/50 = 72% | ≥ 75% |
| Retention | Người dùng quay lại | 24/36 = 66,7% | ≥ 65% |
| Usage | Phiên sử dụng có ý nghĩa | 210 phiên | Theo baseline |
| Value | Giờ công được giải phóng | 129,9 giờ | ≥ 120 giờ |

Nhận định:

- Reliability, on-time delivery, freshness và data quality chưa đạt ngưỡng minh họa; cần mở vấn đề vận hành/chất lượng.
- Adoption thấp hơn mục tiêu một chút; cần phỏng vấn nhóm chưa sử dụng để biết nguyên nhân.
- Retention và giờ công giải phóng đạt mục tiêu minh họa.
- Chưa nên kết luận tài sản Green vì một số kiểm soát trọng yếu chưa đạt.

### 9.2. Ví dụ kiểm tra số học

- Refresh success = 29 / 30 × 100% = **96,7%**.
- On-time rate = 28 / 30 × 100% = **93,3%**.
- Quality pass rate = 118 / 120 × 100% = **98,3%**.
- Adoption = 36 / 50 × 100% = **72%**.
- Returning user rate = 24 / 36 × 100% = **66,7%**.
- Capacity released = **129,9 giờ/tháng**.

Mẫu số và thời kỳ phải được ghi ngay trong định nghĩa chỉ số. Không so 29 lần chạy thành công trong tháng với 30 ngày lịch nếu lịch chỉ chạy vào ngày làm việc hoặc có lịch bảo trì đã duyệt.

## 10. Thiết lập quy trình theo dõi và cảnh báo

### 10.1. Nguồn bằng chứng

| Nguồn | Dữ liệu có thể thu thập |
| --- | --- |
| Orchestrator / scheduler | Trạng thái job, thời lượng, retry, lỗi |
| Warehouse / data tests | Số dòng, NULL, khóa trùng, reconciliation |
| BI platform activity logs | Người dùng, lượt mở, export, thay đổi quyền |
| Model / refresh history | Thời điểm refresh, lỗi, thời lượng |
| Support / issue tracker | Sự cố, yêu cầu hỗ trợ, thời gian xử lý |
| User research | Khả năng hoàn thành tác vụ, phản hồi và nhu cầu |
| Business operations | Thời gian quy trình, lỗi nghiệp vụ, kết quả quyết định |

Không phải nền tảng nào cũng lưu mọi loại telemetry. Ghi rõ nguồn nào có sẵn, thời gian lưu log và giới hạn dữ liệu. Nếu thiếu telemetry, ghi trạng thái Unknown thay vì tự ước lượng.

### 10.2. Cảnh báo theo mức độ ảnh hưởng

- **Critical:** dữ liệu nhạy cảm bị lộ, KPI tài chính sai trọng yếu, RLS không hoạt động. Dừng phát hành hoặc hạn chế truy cập và báo ngay người phụ trách.
- **High:** dashboard critical trễ SLA hoặc quality gate thất bại lặp lại. Mở incident và thông báo business owner.
- **Medium:** adoption giảm, một số tác vụ chậm hoặc lỗi không ảnh hưởng KPI trọng yếu. Tạo action item có thời hạn.
- **Low:** metadata thiếu, mô tả cũ hoặc vấn đề trình bày nhỏ. Đưa vào backlog quản trị.

Ngưỡng cảnh báo phải được thống nhất theo criticality và SLA của từng tài sản. Tránh gửi cảnh báo cho mọi biến động nhỏ; gom các lỗi downstream theo nguyên nhân gốc.

### 10.3. Nhật ký theo dõi tài sản

Mỗi kỳ rà soát nên lưu:

- Asset ID, owner và criticality.
- Khoảng thời gian đo và định nghĩa từng KPI.
- Giá trị thực tế, mục tiêu và xu hướng.
- Các sự cố và hành động khắc phục.
- Nhóm người dùng mục tiêu và adoption.
- Bằng chứng giá trị hoặc lý do chưa đo được.
- Quyết định giữ, cải thiện, hợp nhất hoặc ngừng.
- Người phê duyệt và ngày rà soát tiếp theo.

## 11. Rà soát danh mục và vòng đời tài sản

### 11.1. Nhịp rà soát

| Nhịp | Nội dung |
| --- | --- |
| Hằng ngày / theo lần chạy | Freshness, refresh failure, quality gate và incident critical |
| Hằng tuần | Job lỗi lặp lại, KPI sai, yêu cầu hỗ trợ và hành động tồn |
| Hằng tháng | Adoption, returning users, chất lượng, chi phí và giá trị |
| Hằng quý | Danh mục, trùng lặp, quyền, owner, mức độ quan trọng và vòng đời |

Tài sản critical có thể cần theo dõi tự động liên tục; tài sản ít quan trọng có thể rà soát theo tháng hoặc quý.

### 11.2. Quyết định vòng đời

| Quyết định | Khi phù hợp | Việc cần làm |
| --- | --- | --- |
| Keep | Chất lượng đạt, có người dùng và giá trị rõ | Duy trì SLA và owner |
| Improve | Có nhu cầu nhưng chất lượng, hiệu năng hoặc adoption chưa đạt | Lập kế hoạch cải thiện và deadline |
| Consolidate | Nhiều báo cáo trùng KPI hoặc audience | Chọn tài sản chuẩn, chuyển người dùng và ngừng bản trùng |
| Deprecate | Có tài sản thay thế nhưng vẫn cần giai đoạn chuyển tiếp | Thông báo, đặt ngày ngừng và theo dõi chuyển đổi |
| Retire | Không còn nhu cầu hoặc rủi ro/chi phí vượt giá trị | Thu hồi quyền, lưu trữ theo chính sách và gỡ lịch refresh |

Không tự động retire chỉ vì adoption thấp. Có báo cáo chỉ dùng trong mùa quyết toán, kiểm toán hoặc tình huống sự cố hiếm gặp nhưng vẫn quan trọng. Phải xác nhận với business owner, kiểm tra phụ thuộc downstream, lịch sử sử dụng theo mùa và phương án thay thế trước khi ngừng.

### 11.3. Quy trình ngừng tài sản

1. Xác nhận business owner và lý do ngừng.
2. Kiểm tra dashboard, workbook, model, pipeline và báo cáo phụ thuộc.
3. Xác định người dùng còn truy cập và thông báo thời điểm ngừng.
4. Chuyển hướng sang tài sản thay thế nếu có.
5. Dừng lịch refresh và quyền chia sẻ sau ngày đã công bố.
6. Lưu bản cần thiết theo chính sách lưu trữ.
7. Cập nhật danh mục và ghi quyết định.

## 12. Lỗi thường gặp khi đo lường quản trị BI

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Dashboard có nhiều lượt xem nhưng không tạo giá trị | Đếm page view thay cho tác vụ hoặc quyết định | Đo task success, quy trình và outcome |
| Adoption rate cao bất thường | Mẫu số chỉ gồm người đã truy cập hoặc tính bot/service account | Chốt audience mục tiêu và lọc truy cập tự động |
| Refresh success cao nhưng dữ liệu stale | Đo trạng thái job, không đo event time/freshness | Theo dõi source watermark và report as-of time |
| Quality score cao nhưng KPI sai | Điểm tổng che khuất kiểm soát trọng yếu | Dùng hard gate và reconciliation độc lập |
| Nhiều tài sản không có owner | Danh mục thiếu trách nhiệm hoặc owner đã đổi vai trò | Gán owner và quy trình chuyển giao |
| Giá trị BI bị phóng đại | Coi mọi giờ tiết kiệm là tiền mặt hoặc cộng trùng lợi ích | Tách capacity value, cost avoidance và cash saving |
| Báo cáo ít dùng bị xóa nhầm | Không xét tính mùa vụ hoặc tình huống hiếm | Rà soát chu kỳ năm và phụ thuộc trước khi retire |
| Không so sánh được giữa các tháng | Định nghĩa KPI, audience hoặc mẫu số thay đổi | Version hóa metric và lưu thay đổi định nghĩa |
| Cảnh báo quá nhiều | Ngưỡng không theo criticality, thiếu gom nguyên nhân | Điều chỉnh threshold và alert routing |

## 13. Quy trình triển khai quản trị tài sản BI

1. Lập danh mục report, workbook, model, mart, pipeline và metric quan trọng.
2. Gán business owner, technical owner, data owner và criticality.
3. Xác định audience mục tiêu, mục đích và KPI được hỗ trợ.
4. Định nghĩa chất lượng, freshness, reliability, security và availability.
5. Định nghĩa adoption và task success với mẫu số rõ ràng.
6. Ghi baseline, target và phương pháp xác minh giá trị.
7. Thu thập telemetry từ scheduler, warehouse, BI platform và quy trình nghiệp vụ.
8. Xây scorecard có trạng thái Green/Amber/Red/Unknown và hard gate.
9. Thiết lập cảnh báo theo mức độ ảnh hưởng và người chịu trách nhiệm.
10. Rà soát hằng tháng/quý và ghi quyết định vòng đời.
11. Theo dõi action item đến khi có bằng chứng cải thiện.
12. Cập nhật danh mục, định nghĩa KPI và lịch sử thay đổi.

## 14. Bài thực hành: đánh giá tài sản dashboard doanh thu

**Tình huống:** doanh nghiệp có dashboard doanh thu tháng dùng cho 50 người thuộc nhóm kinh doanh và tài chính. Trong tháng có 30 lần refresh theo lịch, 29 lần thành công và 28 lần hoàn tất đúng hạn. Có 120 kiểm tra chất lượng, 118 kiểm tra đạt. Có 36 người dùng mục tiêu hoạt động; 24 trong số đó cũng hoạt động tháng trước. Dashboard có 210 phiên sử dụng có ý nghĩa. Phỏng vấn cho thấy 12 chuyên viên giảm trung bình 2,5 giờ lập báo cáo mỗi tuần. Dùng 4,33 tuần/tháng và chi phí lao động quy đổi 300.000 đồng/giờ. Chi phí vận hành dashboard được phân bổ là 18.000.000 đồng/tháng.

Mục tiêu quản trị đã phê duyệt cho bài tập:

| Chỉ số | Mục tiêu |
| --- | ---: |
| Refresh success | ≥ 99% |
| On-time rate | ≥ 98% |
| Quality pass rate | ≥ 99,5% |
| Adoption | ≥ 75% |
| Returning user rate | ≥ 65% |
| Capacity released | ≥ 120 giờ/tháng |

**Yêu cầu:**

1. Tính refresh success, on-time rate và quality pass rate.
2. Tính adoption rate và returning user rate.
3. Tính số giờ công được giải phóng mỗi tháng.
4. Tính giá trị quy đổi thời gian và ROI theo giả định của bài.
5. Xác định chỉ số nào đạt mục tiêu và chỉ số nào chưa đạt.
6. Đề xuất trạng thái scorecard và giải thích vì sao không thể gắn Green chỉ dựa trên adoption.
7. Đề xuất ba hành động cải thiện có owner và thời hạn.
8. Nêu thêm bằng chứng cần thu thập trước khi kết luận dashboard tạo ra tiết kiệm tiền mặt.
9. Đề xuất nhịp rà soát và điều kiện để giữ, cải thiện hoặc hợp nhất tài sản.

### 14.1. Phần tự đối chiếu

- Refresh success = 29/30 = **96,7%**, chưa đạt 99%.
- On-time rate = 28/30 = **93,3%**, chưa đạt 98%.
- Quality pass rate = 118/120 = **98,3%**, chưa đạt 99,5%.
- Adoption = 36/50 = **72%**, chưa đạt 75%.
- Returning user rate = 24/36 = **66,7%**, đạt 65%.
- Capacity released = 12 × 2,5 × 4,33 = **129,9 giờ/tháng**, đạt 120 giờ.
- Giá trị quy đổi = 129,9 × 300.000 = **38.970.000 đồng/tháng**.
- ROI quy đổi = (38.970.000 − 18.000.000) / 18.000.000 × 100% = **116,5%**. Đây là ROI theo giả định giá trị năng lực, chưa phải bằng chứng tiết kiệm tiền mặt.
- Scorecard không nên Green vì các kiểm soát reliability, freshness và data quality trọng yếu chưa đạt.

**Ghi nhớ:** Quản trị BI cần đo riêng chất lượng, mức sử dụng và giá trị. Mỗi chỉ số phải có định nghĩa, mẫu số, kỳ đo, ngưỡng và owner. Kết hợp telemetry kỹ thuật với phản hồi người dùng và kết quả nghiệp vụ; dùng scorecard để quyết định cải thiện, hợp nhất hoặc ngừng tài sản dựa trên bằng chứng thay vì lượt xem đơn thuần.
