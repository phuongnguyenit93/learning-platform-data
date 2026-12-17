# Xác nhận nghiệm thu và phân định trách nhiệm hỗ trợ

## 1. Vì sao cần nghiệm thu và bàn giao rõ ràng?

Một dashboard chạy được trên máy của người phát triển chưa đủ điều kiện đưa vào vận hành. Người dùng cần xác nhận báo cáo trả lời đúng câu hỏi nghiệp vụ; chủ sở hữu dữ liệu cần xác nhận KPI và phạm vi dữ liệu; đội vận hành cần biết cách theo dõi refresh, xử lý sự cố và liên hệ đúng người khi có lỗi.

Nếu không có nghiệm thu và bàn giao rõ ràng, các vấn đề thường xuất hiện sau go-live:

- Người dùng cho rằng số liệu sai nhưng không biết KPI đã được định nghĩa thế nào.
- Ticket refresh thất bại bị chuyển qua nhiều nhóm vì không rõ ai sở hữu pipeline.
- Lỗi quyền truy cập bị giao cho BI developer trong khi cần nhóm quản trị danh tính.
- Người phát triển rời dự án mà không bàn giao lịch refresh, phụ thuộc, thông tin liên hệ hoặc cách khôi phục.
- Nhóm hỗ trợ không biết lỗi nào được chấp nhận tạm thời và lỗi nào phải dừng phát hành.

Nghiệm thu xác nhận sản phẩm đáp ứng tiêu chí đã thống nhất. Bàn giao xác định ai chịu trách nhiệm vận hành và hỗ trợ sau khi dự án kết thúc. Hai việc liên quan nhưng không thay thế nhau.

Trong **BUSINESS_INTELLIGENCE**, hệ thống báo cáo phục vụ quyết định kinh doanh cần có chỉ số chuẩn hóa, mô hình dữ liệu đáng tin cậy, quy trình cập nhật và quyền truy cập phù hợp. Bài học thuộc chương **Triển khai**, tập trung xác nhận nghiệm thu và phân định trách nhiệm hỗ trợ để chuyển giao từ nhóm triển khai sang vận hành có kiểm soát.

Sau bài học, người học có thể:

1. Xây dựng tiêu chí nghiệm thu nghiệp vụ, dữ liệu, chức năng và vận hành.
2. Thiết kế kịch bản UAT và lưu bằng chứng kiểm thử.
3. Phân biệt lỗi chặn phát hành với lỗi có thể chấp nhận kèm kế hoạch xử lý.
4. Xác định điều kiện go/no-go và người có quyền ký nghiệm thu.
5. Chuẩn bị tài liệu, quyền, lịch chạy và runbook bàn giao.
6. Phân định hỗ trợ L1, L2, L3 và trách nhiệm nhà cung cấp.
7. Định nghĩa mức độ sự cố, SLA phản hồi và quy trình escalation.
8. Tổ chức giai đoạn hypercare và chuyển sang hỗ trợ thường xuyên.
9. Quản lý thay đổi, phiên bản, rollback và cải tiến sau go-live.

## 2. Phân biệt nghiệm thu, go-live và bàn giao

| Hoạt động | Câu hỏi cần trả lời | Kết quả |
| --- | --- | --- |
| Nghiệm thu (acceptance) | Sản phẩm có đáp ứng tiêu chí đã thống nhất không? | Biên bản và bằng chứng nghiệm thu |
| Quyết định go/no-go | Có đủ điều kiện đưa vào sử dụng chính thức không? | Quyết định phát hành hoặc hoãn |
| Go-live | Sản phẩm đã được phát hành cho người dùng chưa? | Phiên bản production hoạt động |
| Bàn giao vận hành (handover) | Ai theo dõi, hỗ trợ và xử lý từng loại vấn đề? | Runbook, danh sách owner và mô hình hỗ trợ |
| Hypercare | Ai hỗ trợ tăng cường trong giai đoạn đầu? | Lịch trực, kênh liên lạc và tiêu chí kết thúc |
| Vận hành thường xuyên | Quy trình hỗ trợ ổn định sau hypercare là gì? | SLA, ticket queue, lịch rà soát và cải tiến |

Một dự án có thể đã được nghiệm thu nhưng chưa go-live vì còn chờ cửa sổ triển khai hoặc quyền production. Ngược lại, việc dashboard đã được mở cho người dùng không tự chứng minh rằng nghiệm thu và bàn giao đã hoàn tất.

## 3. Xác định phạm vi và tiêu chí nghiệm thu

### 3.1. Chốt phạm vi trước khi kiểm thử

Tài liệu nghiệm thu phải nêu rõ:

- Dashboard, workbook, semantic model, data mart và pipeline thuộc phạm vi.
- Nhóm người dùng và quyết định nghiệp vụ mà báo cáo hỗ trợ.
- Kỳ dữ liệu, múi giờ, nguồn và grain của từng bảng.
- KPI, định nghĩa, quy tắc loại trừ và đơn vị đo.
- Bộ lọc, drill-down, drill-through và export được yêu cầu.
- Vai trò, quyền truy cập và quy tắc bảo mật dữ liệu.
- Nhịp refresh, freshness SLA và thời gian sẵn sàng.
- Giới hạn đã biết, phần chưa nằm trong phạm vi và phụ thuộc bên ngoài.

Không nghiệm thu theo một câu mô tả chung như “dashboard chạy tốt”. Mỗi yêu cầu quan trọng phải chuyển thành điều kiện có thể kiểm tra và bằng chứng có thể lưu.

### 3.2. Bốn nhóm tiêu chí

| Nhóm | Nội dung | Ví dụ bằng chứng |
| --- | --- | --- |
| Nghiệp vụ | KPI, bộ lọc, cách diễn giải và khả năng hỗ trợ quyết định | UAT, đối chiếu với báo cáo chuẩn, xác nhận business owner |
| Dữ liệu | Đầy đủ, đúng grain, reconciliation, freshness và lineage | Kết quả data test, truy vấn đối soát, watermark |
| Kỹ thuật/chức năng | Visual, tương tác, hiệu năng, tương thích và quyền | Test case, log refresh, kết quả kiểm tra RLS |
| Vận hành | Monitoring, runbook, owner, backup/restore và support path | Checklist bàn giao, diễn tập sự cố, xác nhận đội vận hành |

Các tiêu chí bảo mật, tính đúng của KPI trọng yếu và khả năng khôi phục thường là điều kiện bắt buộc. Không nên dùng điểm trung bình để bù cho một lỗi nghiêm trọng ở các nhóm này.

## 4. Xây dựng bộ tiêu chí nghiệm thu đo được

### 4.1. Tiêu chí nghiệp vụ

- KPI có định nghĩa, công thức, đơn vị, grain và chủ sở hữu.
- Kết quả khớp nguồn chuẩn hoặc báo cáo đối soát trong tolerance đã duyệt.
- Bộ lọc và tương tác trả về phạm vi đúng.
- Các trường hợp ngoại lệ như đơn huỷ, hoàn tiền và điều chỉnh được xử lý đúng.
- Người dùng đại diện hoàn thành được tác vụ nghiệp vụ đã nêu.

### 4.2. Tiêu chí dữ liệu

- Partition hoặc kỳ dữ liệu đúng.
- Khóa chính và quan hệ không vi phạm quy tắc.
- Trường bắt buộc đạt ngưỡng completeness.
- Không có bản ghi trùng làm nhân đôi measure.
- Tổng số dòng và tổng tiền được đối chiếu.
- Freshness nằm trong SLA.
- Lineage và nguồn dữ liệu được ghi nhận.

### 4.3. Tiêu chí kỹ thuật

- Dashboard mở trong ngưỡng hiệu năng đã thống nhất.
- Refresh hoàn tất trước deadline.
- Bộ lọc, drill, export và hiển thị tiếng Việt hoạt động.
- Quyền theo vai trò được kiểm tra bằng tài khoản đại diện.
- Không có lỗi console hoặc lỗi dịch vụ ảnh hưởng chức năng chính.
- Tải đồng thời và dung lượng dữ liệu phù hợp với dự báo sử dụng.

### 4.4. Tiêu chí vận hành

- Có owner cho dashboard, model, pipeline và quyền truy cập.
- Lịch refresh và dependency được ghi rõ.
- Cảnh báo gửi đúng nhóm hỗ trợ.
- Có runbook cho refresh failure, dữ liệu sai, quyền lỗi và rollback.
- Có quy trình mở ticket, phân mức độ và escalation.
- Tài liệu hướng dẫn người dùng và kênh hỗ trợ đã sẵn sàng.

### 4.5. Ngưỡng phải được phê duyệt

Ví dụ ngưỡng để bắt đầu thảo luận:

| Tiêu chí | Ngưỡng minh họa |
| --- | --- |
| KPI doanh thu so với nguồn chuẩn | Chênh lệch bằng 0 sau khi áp dụng cùng quy tắc, hoặc trong tolerance được phê duyệt |
| Completeness của trường bắt buộc | ≥ 99,5% |
| Refresh ngày | Hoàn tất trước 06:00 theo giờ đã định |
| Freshness tại thời điểm phát hành | Không quá 24 giờ đối với báo cáo ngày |
| Thời gian mở trang tổng quan | P95 ≤ 5 giây trong môi trường kiểm thử đã thống nhất |
| Quyền truy cập | 100% test case bảo mật trọng yếu đạt |
| Lỗi chặn phát hành | Không còn lỗi Sev-1 hoặc Sev-2 chưa được xử lý |

Đây là ví dụ, không phải tiêu chuẩn áp dụng cho mọi hệ thống. Business owner, data owner và technical owner phải phê duyệt ngưỡng theo criticality, tải thực tế, kiến trúc và SLA.

## 5. Thiết kế UAT và bộ test case

### 5.1. UAT kiểm tra khả năng hoàn thành công việc

User Acceptance Testing (UAT) nên do người dùng nghiệp vụ đại diện thực hiện hoặc xác nhận. Người kiểm thử nhận một nhiệm vụ rõ ràng, dữ liệu đầu vào, kết quả mong đợi và cách ghi nhận kết quả.

Ví dụ nhiệm vụ:

- Xem doanh thu thuần tháng theo vùng.
- Lọc riêng đơn hoàn tất.
- So sánh doanh thu North và South.
- Tìm nguyên nhân chênh lệch với báo cáo đối soát.
- Xác nhận người dùng vùng North không xem được dữ liệu South.

Không chỉ yêu cầu người dùng “mở dashboard và xem có đẹp không”. Hãy quan sát họ có trả lời được câu hỏi nghiệp vụ hay không.

### 5.2. Mẫu test case

| ID | Điều kiện / thao tác | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| UAT-01 | Mở dashboard tháng 04/2026 | Hiển thị đúng kỳ và as-of time | Ảnh chụp, log |
| DATA-02 | Đối chiếu tổng doanh thu với nguồn chuẩn | Khớp theo định nghĩa và tolerance | Truy vấn đối soát |
| FUNC-03 | Lọc trạng thái completed | Chỉ còn đơn hoàn tất | Kết quả visual |
| FUNC-04 | Chọn vùng North | Các visual liên quan cùng lọc North | Ảnh và test result |
| SEC-05 | Tài khoản North thử xem South | Bị giới hạn đúng theo RLS | Kết quả test identity |
| PERF-06 | Mở trang tổng quan theo kịch bản tải | Đạt ngưỡng P95 đã duyệt | Performance log |
| OPS-07 | Mô phỏng refresh lỗi | Cảnh báo đến đúng queue và runbook xử lý được | Alert log, ticket |

### 5.3. Trạng thái test

| Trạng thái | Ý nghĩa |
| --- | --- |
| PASS | Kết quả thực tế đáp ứng kết quả mong đợi |
| FAIL | Không đáp ứng; cần ghi defect |
| BLOCKED | Không thể chạy vì thiếu dữ liệu, quyền hoặc môi trường |
| NOT RUN | Chưa thực hiện |
| WAIVED | Có phê duyệt ngoại lệ, lý do và người chịu trách nhiệm |

Không đổi BLOCKED hoặc NOT RUN thành PASS để hoàn tất báo cáo nghiệm thu. WAIVED phải có lý do, người phê duyệt, thời hạn và biện pháp giảm rủi ro.

## 6. Đối soát số liệu trong nghiệm thu

### 6.1. Chốt cùng định nghĩa trước khi so sánh

Hai tổng chỉ so sánh được khi cùng:

- Kỳ và múi giờ.
- Grain và phạm vi dữ liệu.
- Trạng thái giao dịch được tính.
- Quy tắc hoàn tiền, huỷ, thuế, phí và điều chỉnh.
- Thời điểm chốt và nguồn chuẩn.

Nếu một báo cáo tính doanh thu trước hoàn tiền còn báo cáo kia tính doanh thu thuần, chênh lệch không tự động là lỗi kỹ thuật; cần xác nhận định nghĩa KPI.

### 6.2. Ví dụ số liệu kiểm soát

Dashboard bán hàng tháng 04/2026 có kết quả đối soát:

| Chỉ tiêu | Nguồn chuẩn | Dashboard | Chênh lệch |
| --- | ---: | ---: | ---: |
| Số đơn hoàn tất | 1.050 | 1.050 | 0 |
| Doanh thu trước hoàn tiền | 2.400.000.000 | 2.400.000.000 | 0 |
| Giá trị hoàn tiền | 100.000.000 | 100.000.000 | 0 |
| Doanh thu thuần | 2.300.000.000 | 2.300.000.000 | 0 |

Doanh thu thuần = 2.400.000.000 − 100.000.000 = **2.300.000.000 đồng**.

Nếu dashboard hiển thị 2.400.000.000 đồng trong KPI có tên “Doanh thu thuần”, cần dừng nghiệm thu KPI đó dù tổng số đơn đã khớp. Đây là lỗi định nghĩa hoặc phép tính có ảnh hưởng trực tiếp tới quyết định.

### 6.3. Ghi lại bằng chứng đối soát

Lưu nguồn chuẩn, thời điểm truy vấn, filter, query hoặc report version, số liệu thực tế, tolerance và người xác nhận. Không chỉ lưu ảnh chụp màn hình mà thiếu khả năng tái lập kết quả.

## 7. Nghiệm thu bảo mật và quyền truy cập

### 7.1. Kiểm thử theo danh tính

Tạo tài khoản hoặc vai trò thử nghiệm đại diện cho:

- Quản trị viên BI.
- Người xem cấp lãnh đạo.
- Người dùng vùng North.
- Người dùng vùng South.
- Người dùng không có mapping hoặc đã hết quyền.
- Tài khoản đối tác nếu báo cáo được chia sẻ bên ngoài.

### 7.2. Các tình huống bắt buộc

- Người dùng chỉ xem được vùng hoặc đối tác được cấp.
- Thay đổi filter không thể mở rộng quyền dữ liệu.
- Export không vượt quyền đã cấp.
- Người hết quyền không còn truy cập qua link cũ.
- Vai trò quản trị/chỉnh sửa không bị cấp nhầm cho người chỉ cần xem.
- Dữ liệu nhạy cảm không xuất hiện trong visual, file hoặc metadata không được phép.

Một test case RLS PASS trên tài khoản admin không chứng minh RLS hoạt động cho người xem thông thường. Phải kiểm thử bằng danh tính và role thực tế.

## 8. Kiểm tra hiệu năng và khả năng vận hành

### 8.1. Hiệu năng

Chốt điều kiện đo trước khi so:

- Môi trường và dung lượng dữ liệu.
- Số người dùng đồng thời.
- Trang và thao tác được đo.
- Trạng thái cache nóng/lạnh.
- Khoảng thời gian lấy mẫu.
- Phân vị sử dụng như median hoặc P95.

Ghi cả thời gian mở trang, thời gian tương tác, thời gian truy vấn và thời gian refresh. Một trang mở nhanh nhưng visual chính tải lâu vẫn có thể không đạt trải nghiệm mong đợi.

### 8.2. Độ tin cậy vận hành

- Lịch chạy production đúng timezone và deadline.
- Dependency và watermark được kiểm tra.
- Retry không tạo bản ghi trùng.
- Cảnh báo gửi đúng nhóm trực.
- Người hỗ trợ có quyền và hướng dẫn khôi phục.
- Có cách xác nhận dữ liệu sau khi chạy lại.

### 8.3. Diễn tập sự cố trước bàn giao

Chọn ít nhất một tình huống đại diện như refresh thất bại hoặc dữ liệu nguồn đến trễ. Người trực vận hành phải:

1. Nhận cảnh báo.
2. Tìm đúng run và kỳ dữ liệu.
3. Đọc runbook để xác định nguyên nhân ban đầu.
4. Mở ticket và phân loại mức độ.
5. Escalate tới owner đúng nếu vượt quyền xử lý.
6. Xác minh dữ liệu sau khôi phục.

Diễn tập giúp phát hiện tài liệu thiếu hoặc quyền vận hành chưa đủ trước khi sự cố xảy ra thật.

## 9. Quyết định Go / No-Go và ký nghiệm thu

### 9.1. Điều kiện Go

Thông thường chỉ phát hành khi:

- Tất cả test case trọng yếu đã chạy và có bằng chứng.
- KPI và đối soát dữ liệu trọng yếu đạt.
- RLS/OLS và export permission đạt.
- Không còn defect Sev-1 hoặc Sev-2 chưa xử lý.
- Các lỗi còn lại có owner, workaround, deadline và được chấp nhận bằng văn bản.
- Lịch refresh, monitoring, runbook và kênh hỗ trợ sẵn sàng.
- Business owner, data owner và technical/platform owner đã xác nhận phần trách nhiệm của mình.

### 9.2. Khi nào No-Go?

Hoãn phát hành nếu:

- KPI trọng yếu sai hoặc chưa xác định được nguồn chuẩn.
- RLS/OLS có thể làm lộ dữ liệu.
- Dữ liệu thiếu hoặc stale vượt ngưỡng mà không có chính sách degraded được duyệt.
- Refresh không ổn định và không có quy trình khôi phục.
- Không có owner vận hành hoặc không có kênh tiếp nhận sự cố.
- Còn lỗi nghiêm trọng không có biện pháp giảm rủi ro.

### 9.3. Phiếu nghiệm thu

Một biên bản ngắn nên có:

| Trường | Nội dung cần ghi |
| --- | --- |
| Tên tài sản / phiên bản | Dashboard, model, pipeline và release ID |
| Phạm vi nghiệm thu | Trang, KPI, nguồn và nhóm người dùng |
| Thời gian kiểm thử | Môi trường, kỳ dữ liệu và timezone |
| Kết quả test | Tổng PASS, FAIL, BLOCKED, WAIVED |
| Defect còn mở | Mức độ, ảnh hưởng, workaround, owner, deadline |
| Giới hạn đã biết | Phạm vi chưa hỗ trợ hoặc phụ thuộc ngoài |
| Quyết định | Go, Go with conditions hoặc No-Go |
| Người xác nhận | Business owner, data owner, technical/platform owner |
| Ngày hiệu lực | Thời điểm chấp nhận và ngày rà soát tiếp theo |

Không để trạng thái “đã họp” thay cho chữ ký hoặc xác nhận có thể truy vết. Người ký phải hiểu rõ phần họ chịu trách nhiệm.

## 10. Chuẩn bị gói bàn giao vận hành

### 10.1. Nội dung bàn giao tối thiểu

| Tài liệu / thông tin | Nội dung |
| --- | --- |
| Solution overview | Kiến trúc, thành phần và luồng dữ liệu |
| Asset inventory | Report, workbook, model, mart, pipeline và ID |
| Metric dictionary | Định nghĩa KPI, công thức, grain và owner |
| Data lineage | Nguồn, phép biến đổi và phụ thuộc |
| Refresh schedule | Lịch, timezone, SLA, watermark và dependency |
| Access matrix | Nhóm người dùng, quyền, RLS/OLS và quy trình cấp quyền |
| Runbook | Kiểm tra, khôi phục, retry, backfill và rollback |
| Monitoring | Dashboard giám sát, alert route và ngưỡng |
| Support contacts | Queue, người trực, owner và escalation |
| Known issues | Lỗi đã biết, ảnh hưởng và workaround |
| Release record | Phiên bản, ngày phát hành, thay đổi và rollback reference |
| User guide | Cách mở, lọc, hiểu KPI và gửi yêu cầu hỗ trợ |

### 10.2. Quyền vận hành

Đội vận hành phải có quyền tối thiểu để:

- Xem trạng thái refresh và log cần thiết.
- Khởi chạy lại job theo runbook.
- Mở ticket hoặc escalation.
- Kiểm tra quyền và xác nhận người dùng.
- Khôi phục phiên bản hoặc chuyển sang phương án dự phòng khi được phép.

Không chia sẻ mật khẩu cá nhân hoặc secret qua tài liệu bàn giao. Dùng secret manager và quy trình cấp quyền có audit.

### 10.3. Kiểm tra bàn giao

Yêu cầu người nhận vận hành thực hiện một tác vụ mẫu: mở monitoring, tìm một lần refresh, xác định owner của dashboard và chỉ ra bước escalation khi dữ liệu sai. Bàn giao chỉ hoàn tất khi đội nhận hiểu và có thể thực hiện trách nhiệm, không chỉ khi tài liệu đã được gửi.

## 11. Phân định trách nhiệm hỗ trợ L1, L2 và L3

### 11.1. Mô hình ba tuyến

| Tuyến | Vai trò | Ví dụ việc xử lý |
| --- | --- | --- |
| L1 – Service desk / help desk | Tiếp nhận, phân loại, hướng dẫn cơ bản và theo dõi ticket | Không mở được link, cách dùng filter, yêu cầu cấp quyền theo quy trình |
| L2 – BI operations / application support | Kiểm tra vận hành báo cáo và xử lý cấu hình thường gặp | Refresh status, lịch chạy, lỗi dataset/extract, quyền report, kiểm tra freshness |
| L3 – Data/BI engineering hoặc platform specialist | Sửa nguyên nhân gốc cần thay đổi code, model, pipeline hoặc nền tảng | DAX/SQL/LookML, schema, semantic model, ETL, hiệu năng truy vấn, lỗi nền tảng |

Một số tổ chức có L4 là nhà cung cấp hoặc đội sản phẩm nền tảng. L1/L2/L3 là mô hình phân tuyến, không phải cấp bậc nhân sự; một người có thể đảm nhiệm nhiều tuyến ở đội nhỏ nhưng trách nhiệm và quyền phê duyệt vẫn phải rõ.

### 11.2. Ví dụ phân tuyến ticket

| Vấn đề | Tuyến tiếp nhận | Tuyến xử lý chính | Khi nào escalation? |
| --- | --- | --- | --- |
| Người dùng không mở được report | L1 | L1 kiểm tra tài khoản/link; L2 kiểm tra quyền report | L3/identity team nếu lỗi SSO hoặc cấu hình nền tảng |
| Dashboard không refresh | L1 | L2 kiểm tra lịch, log, dependency | L3 khi lỗi SQL, schema, pipeline hoặc model |
| KPI doanh thu sai | L1 | L2 tái hiện và đối chiếu | L3 sửa measure/model; data owner xác nhận định nghĩa |
| RLS hiển thị sai vùng | L1 | L2 thu thập identity và phạm vi | L3/security sửa mapping hoặc policy; xử lý như sự cố bảo mật |
| Dashboard tải chậm | L1 | L2 thu thập trang, thời điểm, user và log | L3 phân tích query, model, capacity hoặc nền tảng |
| Yêu cầu thêm KPI | L1 | Business owner đánh giá yêu cầu | BI product owner đưa vào change backlog; L3 ước lượng |

L1 không nên tự sửa dữ liệu hoặc thay đổi quyền bảo mật để “giúp mở được báo cáo”. L2 không nên thay định nghĩa KPI nếu chưa có xác nhận của business/data owner.

## 12. Định nghĩa mức độ sự cố và SLA hỗ trợ

### 12.1. Mức độ ưu tiên

| Mức | Ảnh hưởng | Ví dụ |
| --- | --- | --- |
| Sev-1 / Critical | Dừng quy trình kinh doanh trọng yếu, lộ dữ liệu hoặc KPI tài chính sai diện rộng | RLS sai làm lộ dữ liệu đối tác; dashboard điều hành không có dữ liệu trong ngày chốt |
| Sev-2 / High | Một nhóm quan trọng không thể hoàn thành công việc hoặc số liệu trọng yếu sai trong phạm vi hẹp | Một vùng không xem được báo cáo ngày; refresh trễ SLA quan trọng |
| Sev-3 / Medium | Có workaround, ảnh hưởng hạn chế | Một visual phụ lỗi, export định dạng không đúng |
| Sev-4 / Low | Yêu cầu thông tin hoặc cải tiến nhỏ | Đổi màu, thêm mô tả, hướng dẫn filter |

Phân mức dựa trên ảnh hưởng nghiệp vụ, phạm vi người dùng, độ nhạy dữ liệu và thời hạn quyết định; không chỉ dựa trên số người gửi ticket.

### 12.2. Ví dụ SLA phản hồi

| Mức | Thời gian phản hồi ban đầu | Mục tiêu cập nhật |
| --- | --- | --- |
| Sev-1 | ≤ 15 phút trong giờ hỗ trợ trọng yếu | Cập nhật mỗi 30 phút hoặc theo thỏa thuận incident |
| Sev-2 | ≤ 1 giờ làm việc | Cập nhật mỗi 2 giờ làm việc |
| Sev-3 | ≤ 1 ngày làm việc | Cập nhật theo tiến độ xử lý |
| Sev-4 | ≤ 2 ngày làm việc | Theo backlog và kế hoạch phát hành |

Đây là ví dụ để thiết kế SLA. Phải ghi rõ giờ hỗ trợ, ngày nghỉ, múi giờ, kênh trực và cách tính thời gian khi chờ người dùng hoặc nhà cung cấp. Response time là thời gian xác nhận và bắt đầu xử lý; không đồng nghĩa thời gian giải quyết hoàn toàn.

### 12.3. Escalation

Escalate khi:

- Vượt SLA phản hồi hoặc không có tiến triển theo thời gian cập nhật.
- Cần quyền hoặc kỹ năng vượt tuyến đang tiếp nhận.
- Có nguy cơ lộ dữ liệu, KPI sai diện rộng hoặc mất dữ liệu.
- Phụ thuộc nhà cung cấp hoặc đội nền tảng.
- Cần quyết định nghiệp vụ như tạm dừng phát hành hoặc chấp nhận dữ liệu degraded.

Ticket phải giữ một người chịu trách nhiệm điều phối xuyên suốt, kể cả khi nhóm kỹ thuật thay đổi. Tránh chuyển ticket mà không có owner nhận và xác nhận.

## 13. Quy trình tiếp nhận và xử lý ticket

### 13.1. Thông tin tối thiểu khi mở ticket

- Tên dashboard/report và URL hoặc asset ID.
- Người gửi, nhóm, vai trò và phạm vi dữ liệu.
- Kỳ báo cáo, timezone và thời điểm phát hiện.
- Kết quả mong đợi và kết quả thực tế.
- Bộ lọc, trang và thao tác dẫn đến lỗi.
- Ảnh chụp hoặc thông báo lỗi đã loại bỏ thông tin nhạy cảm.
- Mức độ ảnh hưởng và deadline nghiệp vụ.
- Số người/đơn vị bị ảnh hưởng nếu xác định được.

Không yêu cầu người dùng gửi mật khẩu, token, dữ liệu cá nhân không cần thiết hoặc file chứa thông tin nhạy cảm qua kênh ticket không được phê duyệt.

### 13.2. Luồng xử lý

```mermaid
flowchart TD
    A[User reports issue] --> B[L1 logs and classifies ticket]
    B --> C{Known issue or basic access?}
    C -->|Yes| D[L1 resolves or guides]
    C -->|No| E[L2 investigates report and refresh]
    E --> F{Root cause requires code or platform change?}
    F -->|No| G[L2 applies approved runbook]
    F -->|Yes| H[L3 or platform team fixes root cause]
    D --> I[Validate with user]
    G --> I
    H --> I
    I --> J[Record resolution and close]
```

### 13.3. Đóng ticket

Chỉ đóng khi:

- Nguyên nhân hoặc cách xử lý đã được ghi.
- Kết quả đã được xác minh bằng test hoặc xác nhận người dùng.
- Dữ liệu được chạy bù/đối soát nếu sự cố ảnh hưởng số liệu.
- Workaround và giới hạn còn lại được thông báo.
- Ticket liên quan hoặc problem record đã được liên kết.

Nếu lỗi lặp lại, mở problem record để xử lý nguyên nhân gốc thay vì đóng từng ticket riêng lẻ.

## 14. Hypercare và chuyển sang hỗ trợ thường xuyên

### 14.1. Mục đích hypercare

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau go-live. Mục tiêu là theo dõi hành vi thực tế, xử lý lỗi sớm, giúp người dùng làm quen và kiểm tra giả định vận hành trong môi trường production.

Ví dụ kế hoạch hai tuần:

| Giai đoạn | Hoạt động |
| --- | --- |
| Ngày 1–2 | Theo dõi refresh, quyền, lỗi critical và phản hồi người dùng thường xuyên |
| Ngày 3–5 | Rà soát ticket, hiệu năng, dữ liệu và hướng dẫn người dùng |
| Tuần 2 | Giảm nhịp trực tăng cường, chuyển issue còn lại vào backlog và kiểm tra khả năng tự vận hành |
| Kết thúc | Đánh giá tiêu chí exit, xác nhận owner thường xuyên và đóng hypercare |

Thời lượng là ví dụ; tài sản critical hoặc quy trình theo mùa có thể cần thời gian dài hơn.

### 14.2. Tiêu chí kết thúc hypercare

- Không còn incident Sev-1/Sev-2 chưa có phương án xử lý được phê duyệt.
- Refresh và freshness đạt SLA trong khoảng theo dõi đã thống nhất.
- Ticket mới có thể được L1/L2 tiếp nhận và định tuyến đúng.
- Runbook và danh bạ liên hệ đã được đội vận hành xác nhận.
- Người dùng mục tiêu biết kênh hỗ trợ và cách báo lỗi.
- Defect còn lại có owner, mức độ, workaround và deadline.
- Business owner và operations owner xác nhận chuyển sang hỗ trợ thường xuyên.

### 14.3. Tránh kết thúc hypercare chỉ theo ngày

Đến hết hai tuần không tự động có nghĩa là hệ thống đã ổn định. Nếu còn lỗi nghiêm trọng hoặc đội vận hành chưa thể xử lý tác vụ cơ bản, cần kéo dài hypercare hoặc lập phương án hỗ trợ tạm thời được phê duyệt.

## 15. Quản lý thay đổi, phiên bản và rollback

Sau nghiệm thu, thay đổi KPI, model, quyền hoặc lịch refresh có thể ảnh hưởng báo cáo đang dùng. Mọi thay đổi quan trọng cần có:

- Yêu cầu và lý do nghiệp vụ.
- Phân tích ảnh hưởng tới dashboard, model, pipeline và người dùng.
- Người phê duyệt và owner thực hiện.
- Kế hoạch kiểm thử và tiêu chí chấp nhận.
- Phiên bản trước/sau và ghi chú phát hành.
- Cửa sổ triển khai và kế hoạch rollback.
- Thông báo người dùng và cập nhật tài liệu.

Không sửa trực tiếp production để khắc phục nhanh nếu không có quy trình emergency change. Với thay đổi khẩn cấp, vẫn phải ghi người phê duyệt, lý do, phạm vi, kiểm tra sau thay đổi và rà soát hậu kiểm.

### 15.1. Khi nào cần rollback?

- KPI trọng yếu sai sau release.
- RLS/OLS hoặc quyền export gây rủi ro dữ liệu.
- Refresh hoặc query lỗi làm báo cáo không thể dùng.
- Hiệu năng giảm vượt ngưỡng đã thống nhất.
- Thay đổi gây lỗi diện rộng và chưa thể sửa an toàn trong cửa sổ cho phép.

Rollback phải chỉ rõ phiên bản report/model/pipeline, cách khôi phục dữ liệu hoặc partition nếu bị ghi sai, và cách xác nhận lại sau khôi phục. Quay lại phiên bản dashboard không tự động đảo ngược dữ liệu đã ghi vào warehouse.

## 16. Bài thực hành: nghiệm thu và bàn giao dashboard doanh thu

**Tình huống:** dashboard doanh thu tháng 04/2026 được xây dựng cho ban lãnh đạo và trưởng vùng. Nguồn chuẩn đã đối soát có 1.050 đơn hoàn tất, doanh thu trước hoàn tiền 2.400.000.000 đồng, hoàn tiền 100.000.000 đồng và doanh thu thuần 2.300.000.000 đồng. Dashboard đã có lịch refresh mỗi ngày, RLS theo vùng và một nhóm người dùng cần export dữ liệu tổng hợp. Đội triển khai chuẩn bị kết thúc dự án và chuyển giao cho BI Operations.

Kết quả kiểm thử hiện có:

| Test | Kết quả thực tế | Ngưỡng / mong đợi |
| --- | --- | --- |
| Đếm đơn hoàn tất | 1.050 | Khớp nguồn chuẩn |
| Doanh thu thuần | 2.300.000.000 đồng | Khớp nguồn chuẩn |
| Refresh trong 10 ngày thử | 10/10 thành công | Đạt 100% trong giai đoạn thử |
| Refresh đúng hạn | 9/10 | Mục tiêu ≥ 98% theo tháng; cần điều tra lần trễ |
| RLS North/South | 4/4 test đạt | Không truy cập chéo vùng |
| Thời gian mở trang P95 | 4,2 giây | ≤ 5 giây |
| Runbook refresh failure | Đã có bản nháp | Operations phải thực hành và xác nhận |
| Ticket route | Chưa xác định owner L2 ngoài giờ | Cần chốt trước go-live |

**Yêu cầu:**

1. Xác định các tiêu chí đã đạt và chưa đủ bằng chứng.
2. Tính doanh thu thuần và giải thích vì sao không thể dùng doanh thu trước hoàn tiền làm KPI net revenue.
3. Đánh giá lần refresh trễ: cần thêm thông tin nào để quyết định Go/No-Go?
4. Xác định test bảo mật và hiệu năng phải lưu bằng chứng gì.
5. Đề xuất điều kiện Go/No-Go và cách xử lý defect chưa đóng.
6. Lập danh sách tài liệu và quyền cần bàn giao cho BI Operations.
7. Phân tuyến L1/L2/L3 cho lỗi truy cập, refresh và KPI sai.
8. Đề xuất SLA phản hồi và escalation cho dashboard critical.
9. Đặt tiêu chí exit cho hypercare.
10. Xác định khi nào cần rollback và ai có quyền quyết định.

### 16.1. Phần tự đối chiếu

- Doanh thu thuần = 2.400.000.000 − 100.000.000 = **2.300.000.000 đồng**.
- Số đơn hoàn tất 1.050 và KPI doanh thu thuần khớp nguồn chuẩn.
- Refresh success trong mẫu thử = 10/10 = **100%**.
- On-time rate trong mẫu thử = 9/10 = **90%**; chưa đủ để kết luận SLA tháng, cần điều tra lần trễ và đo trong khoảng nghiệm thu đã thống nhất.
- RLS 4/4 test đạt và P95 4,2 giây đạt ngưỡng minh họa.
- Chưa nên go-live nếu chưa có owner L2 ngoài giờ cho dashboard critical hoặc BI Operations chưa thực hành runbook.
- Lỗi refresh trễ cần có nguyên nhân, ảnh hưởng, khả năng lặp lại và biện pháp theo dõi.
- Lỗi còn lại phải có severity, workaround, owner, deadline và phê duyệt chấp nhận nếu được phép phát hành.

**Ghi nhớ:** Nghiệm thu cần bằng chứng đo được và người có thẩm quyền xác nhận. Bàn giao cần owner, quyền vận hành, runbook, lịch refresh, monitoring và đường hỗ trợ rõ ràng. Go-live chỉ bền vững khi đội nhận có thể vận hành, định tuyến sự cố và khôi phục dịch vụ theo trách nhiệm đã thống nhất.
