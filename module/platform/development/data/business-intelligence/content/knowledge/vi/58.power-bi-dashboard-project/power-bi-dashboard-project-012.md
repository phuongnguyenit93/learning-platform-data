# Trình bày kết quả đối soát và nhận xác nhận từ người phụ trách chỉ số

Trong dự án dashboard Power BI, hoàn thành biểu đồ và measure chưa có nghĩa là báo cáo đã sẵn sàng để sử dụng chính thức. Nhóm BI cần chứng minh số liệu khớp với nguồn đối chứng, giải thích các chênh lệch, nêu rõ phạm vi và thời điểm dữ liệu, sau đó nhận xác nhận từ người chịu trách nhiệm về định nghĩa chỉ số. Bước này giúp người ra quyết định hiểu họ đang phê duyệt điều gì và giúp nhóm BI lưu được bằng chứng nghiệm thu.

**Đối soát (reconciliation)** là việc so sánh kết quả từ dashboard/model với một nguồn đối chứng độc lập theo cùng định nghĩa, phạm vi, kỳ dữ liệu và quy tắc xử lý. **Xác nhận của Metric Owner** là sự chấp thuận có ghi nhận rằng định nghĩa KPI, kết quả đối soát, ngoại lệ và giới hạn sử dụng đã được xem xét.

Bài học thuộc chương **Dự án dashboard Power BI** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là trình bày kết quả đối soát và nhận xác nhận từ người phụ trách chỉ số. Bạn sẽ chuẩn bị bộ bằng chứng, so sánh số liệu theo tổng và chiều phân tích, tính variance và tolerance, giải thích chênh lệch, trình bày kết quả, tổ chức buổi review và lưu sign-off trước khi phát hành dashboard.

Sau bài học, bạn có thể:

- Xác định nguồn đối chứng và phạm vi đối soát phù hợp.
- Chuẩn bị định nghĩa KPI, kỳ dữ liệu, cutoff và bộ lọc trước khi so sánh.
- Tính chênh lệch tuyệt đối và tỷ lệ chênh lệch.
- Đối soát tổng và các nhóm như tháng, chi nhánh, trạng thái.
- Phân loại chênh lệch do cutoff, mapping, dữ liệu trễ, công thức hoặc lỗi mô hình.
- Trình bày kết quả và ngoại lệ bằng bảng, biểu đồ và ghi chú rõ ràng.
- Chuẩn bị câu hỏi review cho Metric Owner và các bên liên quan.
- Ghi nhận quyết định Approved, Approved with Conditions hoặc Rejected.
- Lưu bằng chứng, người xác nhận, phiên bản KPI và điều kiện sử dụng.

## 1. Mục tiêu của buổi đối soát và xác nhận

Buổi đối soát không chỉ nhằm chứng minh hai con số giống nhau. Người phụ trách chỉ số cần biết:

1. Dashboard đang tính KPI theo định nghĩa nào?
2. Nguồn đối chứng có phải nguồn được phê duyệt cho KPI đó không?
3. Hai bên đang dùng cùng kỳ, cutoff, đơn vị, trạng thái và bộ lọc không?
4. Tổng số có khớp không, và các nhóm thành phần có khớp không?
5. Chênh lệch còn lại có nguyên nhân, owner và thời hạn xử lý không?
6. Dashboard được phép sử dụng cho quyết định nào và có giới hạn gì?

Kết quả review cần giúp Metric Owner đưa ra một quyết định rõ ràng. Nếu còn ngoại lệ, phải ghi rõ ngoại lệ đó có được chấp nhận tạm thời hay cần chặn phát hành.

## 2. Chuẩn bị phạm vi và nguồn đối chứng

### 2.1. Xác định KPI cần xác nhận

Trước khi chạy đối soát, ghi rõ:

- KPI ID và tên hiển thị.
- Phiên bản định nghĩa.
- Công thức và grain.
- Đơn vị tiền tệ hoặc đơn vị đo.
- Quy tắc bao gồm/loại trừ.
- Kỳ báo cáo và timezone.
- Bộ lọc, phạm vi chi nhánh và trạng thái.
- Nguồn dữ liệu và người sở hữu nguồn.

Ví dụ KPI trong bài:

| Thuộc tính | Giá trị giả định |
|---|---|
| KPI ID | KPI-SALES-NET |
| Tên | Doanh thu thuần (Net Sales) |
| Định nghĩa | Tổng giá trị đơn đã ghi nhận, trừ giảm giá và hoàn trả theo quy tắc Finance |
| Trạng thái được tính | Posted |
| Loại trừ | Cancelled, Pending và Draft |
| Đơn vị | VND |
| Grain đối soát | Tháng × Chi nhánh |
| Kỳ | Tháng 11/2026 |
| Timezone | Asia/Ho_Chi_Minh |
| Metric Owner | Sales Finance Controller |

Định nghĩa thực tế phải lấy từ từ điển KPI đã được tổ chức phê duyệt. Không suy ra công thức chỉ từ tên cột hoặc tiêu đề biểu đồ.

### 2.2. Chọn nguồn đối chứng độc lập

Nguồn đối chứng có thể là:

- Sổ cái hoặc báo cáo tài chính đã được Finance xác nhận.
- Báo cáo chuẩn từ ERP.
- Bảng control totals do Data Owner phát hành.
- File đối soát đã được kiểm soát phiên bản và có người chịu trách nhiệm.

Không nên so sánh dashboard với một bảng khác được tạo từ cùng một measure hoặc cùng một lỗi biến đổi. Hai kết quả cùng xuất phát từ một logic sai không chứng minh được tính đúng.

### 2.3. Khóa phạm vi trước khi so sánh

Hai bên phải thống nhất:

- Cùng kỳ dữ liệu và thời điểm chốt.
- Cùng timezone và quy tắc ngày nghiệp vụ.
- Cùng đơn vị, tiền tệ và cách quy đổi.
- Cùng trạng thái giao dịch.
- Cùng quy tắc hoàn trả, hủy và điều chỉnh.
- Cùng phạm vi chi nhánh và bộ lọc.
- Cùng cách làm tròn khi trình bày.

Nếu nguồn Finance chốt lúc 09:00 còn dashboard mới cập nhật tới 07:00, chênh lệch có thể là vấn đề freshness chứ không phải công thức. Phải hiển thị thời điểm dữ liệu của cả hai bên.

## 3. Bộ dữ liệu tình huống và kết quả đối chứng

Tình huống sau là dữ liệu giả định để thực hành trình bày và xin xác nhận. Đơn vị là triệu VND; kỳ đối soát là tháng 11/2026.

### 3.1. Số liệu từ nguồn Finance

| Chi nhánh | Net Sales theo Finance | Số đơn Posted |
|---|---:|---:|
| North | 1.250,0 | 120 |
| South | 980,0 | 98 |
| East | 770,0 | 75 |
| **Tổng** | **3.000,0** | **293** |

### 3.2. Số liệu dashboard ở lần refresh đầu

| Chi nhánh | Net Sales trên dashboard | Số đơn Posted |
|---|---:|---:|
| North | 1.250,0 | 120 |
| South | 979,5 | 98 |
| East | 770,0 | 75 |
| **Tổng** | **2.999,5** | **293** |

Nguồn Finance có cutoff 09:00. Dashboard có Data As Of 07:00. Một bút toán Posted trị giá 0,5 triệu VND của South được ghi nhận sau thời điểm refresh dashboard. Số đơn không đổi vì đây là điều chỉnh giá trị cho đơn đã tồn tại.

### 3.3. Số liệu sau khi refresh lại

Sau khi batch cập nhật hoàn tất, dashboard được refresh lại:

| Chi nhánh | Finance | Dashboard sau refresh | Chênh lệch |
|---|---:|---:|---:|
| North | 1.250,0 | 1.250,0 | 0 |
| South | 980,0 | 980,0 | 0 |
| East | 770,0 | 770,0 | 0 |
| **Tổng** | **3.000,0** | **3.000,0** | **0** |

Số đơn Posted vẫn là 293 ở cả hai bên. Kết quả này cho thấy chênh lệch ban đầu được giải thích bởi thời điểm cập nhật, và sau refresh hai nguồn khớp theo phạm vi đã thống nhất.

Không được lấy kết quả sau refresh để xóa dấu vết chênh lệch ban đầu. Biên bản nên giữ cả lần đối soát đầu, nguyên nhân, hành động khắc phục và kết quả xác nhận cuối.

## 4. Tính variance và tolerance

### 4.1. Công thức chênh lệch

Quy ước trong bài:

- Source Value: số liệu từ nguồn đối chứng.
- Dashboard Value: số liệu từ Power BI.
- Variance: Dashboard Value trừ Source Value.

```text
Variance = Dashboard Value - Source Value
Absolute Variance = ABS(Variance)
Variance % = Variance / ABS(Source Value) * 100
```

Nếu Source Value bằng 0, không tính phần trăm bằng phép chia thông thường. Khi đó dùng chênh lệch tuyệt đối và quy tắc riêng đã được Metric Owner phê duyệt.

### 4.2. Ví dụ lần refresh đầu

Với South:

- Source Value = 980,0 triệu VND.
- Dashboard Value = 979,5 triệu VND.
- Variance = 979,5 − 980,0 = **−0,5 triệu VND**.
- Absolute Variance = **0,5 triệu VND**.
- Variance % = −0,5 / 980,0 × 100 ≈ **−0,0510%**.

Với toàn bộ doanh nghiệp:

- Source Value = 3.000,0 triệu VND.
- Dashboard Value = 2.999,5 triệu VND.
- Variance = **−0,5 triệu VND**.
- Variance % ≈ **−0,0167%**.

### 4.3. Đặt tolerance

Tolerance là mức sai lệch được chấp nhận cho một KPI và một mục đích sử dụng. Không có một ngưỡng chung phù hợp cho mọi chỉ số.

Ví dụ giả định cho bài tập:

- Absolute tolerance: không quá 1,0 triệu VND.
- Relative tolerance: không quá 0,05%.
- Điều kiện PASS: đồng thời đạt cả hai ngưỡng, và không có lỗi về phạm vi, quyền hoặc định nghĩa.

South có chênh lệch 0,5 triệu VND và 0,0510%; do đó không đạt điều kiện tương đối 0,05% dù đạt ngưỡng tuyệt đối. Tổng công ty có chênh lệch 0,5 triệu VND và 0,0167%, đạt cả hai ngưỡng. Tuy nhiên, kết quả theo chi nhánh vẫn cần được xem xét; không thể dùng tổng công ty để che sai lệch một nhóm.

Quan trọng hơn, tolerance không thay thế việc giải thích nguyên nhân. Trong tình huống này, chênh lệch được xác định là bút toán đến sau cutoff. Metric Owner có thể yêu cầu refresh lại trước khi ký xác nhận cuối cùng.

### 4.4. Trạng thái đối soát đề xuất

| Trạng thái | Điều kiện |
|---|---|
| **PASS** | Đạt tolerance, định nghĩa và phạm vi thống nhất, không còn ngoại lệ trọng yếu. |
| **PASS WITH EXCEPTION** | Sai lệch nằm trong giới hạn được phê duyệt, nguyên nhân và ảnh hưởng đã ghi rõ, có người chấp thuận. |
| **FAIL** | Vượt tolerance hoặc có lỗi định nghĩa, dữ liệu, mapping hay bảo mật chưa được xử lý. |
| **PENDING** | Chưa đủ dữ liệu, nguồn chưa chốt hoặc đang chờ owner xác nhận. |

Không tự đổi PENDING thành PASS khi chưa có nguồn đối chứng hoặc chưa hoàn tất refresh.

## 5. Đối soát bằng nhiều chiều

So sánh tổng là bước đầu. Để phát hiện lỗi bù trừ, cần chia theo các chiều phù hợp với KPI.

### 5.1. Đối soát theo chi nhánh

| Chi nhánh | Finance | Dashboard đầu | Variance đầu | Dashboard cuối | Variance cuối |
|---|---:|---:|---:|---:|---:|
| North | 1.250,0 | 1.250,0 | 0 | 1.250,0 | 0 |
| South | 980,0 | 979,5 | −0,5 | 980,0 | 0 |
| East | 770,0 | 770,0 | 0 | 770,0 | 0 |
| **Tổng** | **3.000,0** | **2.999,5** | **−0,5** | **3.000,0** | **0** |

### 5.2. Các chiều cần xem xét

Tùy KPI, có thể đối soát theo:

- Ngày hoặc tháng.
- Chi nhánh, khu vực hoặc đơn vị kinh doanh.
- Sản phẩm hoặc nhóm sản phẩm.
- Trạng thái giao dịch.
- Kênh bán hàng.
- Loại tiền tệ.
- Nhóm khách hàng.

Không cần đưa mọi chiều vào một bảng quá lớn. Chọn các chiều có ý nghĩa với định nghĩa KPI và rủi ro sai lệch.

### 5.3. Kiểm tra số lượng và khóa

Ngoài tổng tiền, kiểm tra:

- Số đơn duy nhất.
- Số bản ghi và grain.
- Khóa bị trùng hoặc thiếu.
- Bản ghi không map được dimension.
- Giao dịch đến muộn hoặc bị phát lại.
- Tổng giá trị theo trạng thái.

Tổng tiền khớp không đảm bảo tập giao dịch giống nhau. Hai đơn bị thiếu và hai đơn bị nhân đôi có thể bù trừ giá trị; đối chiếu khóa hoặc mẫu giao dịch giúp phát hiện trường hợp đó.

## 6. Chuẩn bị trang đối soát trong Power BI

Có thể tạo một trang nội bộ tên **Reconciliation** để reviewer xem bằng chứng. Trang này có thể bị giới hạn quyền và không nhất thiết xuất hiện trong app dành cho người dùng cuối.

### 6.1. Các thành phần nên có

- KPI card: Source Total, Dashboard Total, Absolute Variance và Variance %.
- Matrix: so sánh theo tháng/chi nhánh.
- Bảng ngoại lệ: nhóm, variance, nguyên nhân, owner và trạng thái.
- Bộ lọc: kỳ, chi nhánh, trạng thái và nguồn.
- Data As Of của nguồn và dashboard.
- KPI ID, definition version và link tới từ điển KPI.
- Trạng thái đối soát và thời điểm review gần nhất.

### 6.2. Ví dụ measure DAX

Giả sử bảng đối soát đã được nạp vào model với các cột SourceValue và DashboardValue theo cùng grain:

```dax
Source Total =
SUM(Reconciliation[SourceValue])

Dashboard Total =
SUM(Reconciliation[DashboardValue])

Reconciliation Variance =
[Dashboard Total] - [Source Total]

Reconciliation Absolute Variance =
ABS([Reconciliation Variance])

Reconciliation Variance % =
DIVIDE(
    [Reconciliation Variance],
    ABS([Source Total])
)
```

Định dạng measure phần trăm dưới dạng Percentage. Nếu nguồn bằng 0, measure phần trăm trả BLANK; hiển thị chênh lệch tuyệt đối và trạng thái theo quy tắc riêng.

Không nên tạo bảng đối soát bằng cách ghép hai bảng ở grain khác nhau rồi cộng trực tiếp. Trước khi tính variance, cần chuẩn hóa khóa đối chiếu như kỳ + chi nhánh + currency và bảo đảm mỗi phía có một giá trị ở grain đó.

### 6.3. Hiển thị ngoại lệ

Một bảng ngoại lệ hữu ích có các cột:

| Kỳ | Chi nhánh | KPI | Source | Dashboard | Variance | Nguyên nhân | Owner | Trạng thái |
|---|---|---|---:|---:|---:|---|---|---|
| 2026-11 | South | Net Sales | 980,0 | 979,5 | −0,5 | Bút toán sau cutoff | Data Ops | Resolved after refresh |

Không chỉ dùng màu đỏ/xanh để giải thích kết quả. Thêm nhãn chữ và nguyên nhân để người xem không phải dựa vào màu sắc.

## 7. Chuẩn bị gói bằng chứng trước buổi review

Metric Owner cần nhận đủ thông tin để đánh giá, không phải tự điều tra dashboard.

### 7.1. Thành phần của gói bằng chứng

1. Mục đích dashboard và nhóm người dùng.
2. KPI ID, tên, định nghĩa, công thức và phiên bản.
3. Nguồn đối chứng, owner và thời điểm trích xuất.
4. Dashboard version, semantic model version và Data As Of.
5. Phạm vi kỳ, timezone, bộ lọc và đơn vị.
6. Bảng đối soát tổng và theo chiều.
7. Variance, tolerance và trạng thái từng test.
8. Danh sách ngoại lệ, nguyên nhân, ảnh hưởng và cách xử lý.
9. Kết quả kiểm thử quyền và các giới hạn đã biết.
10. Đề xuất quyết định cần Metric Owner xác nhận.

### 7.2. Kiểm soát tính toàn vẹn của bằng chứng

- Ghi ngày giờ và người trích xuất.
- Giữ nguyên file nguồn đối chứng hoặc đường dẫn có kiểm soát.
- Ghi query/report version đã tạo kết quả.
- Ghi bộ lọc và tham số dùng khi chạy.
- Lưu ảnh chụp hoặc export có thể đọc được, nhưng không dùng ảnh làm bằng chứng duy nhất nếu có dữ liệu chi tiết.
- Hạn chế dữ liệu cá nhân hoặc trường nhạy cảm trong gói review.
- Gắn bằng chứng với một phiên bản dashboard và KPI cụ thể.

Nếu refresh hoặc định nghĩa thay đổi sau buổi review, kết quả xác nhận cũ không tự động áp dụng cho phiên bản mới.

## 8. Trình bày kết quả cho Metric Owner

Trình bày theo thứ tự giúp người duyệt hiểu nhanh quyết định cần đưa ra.

### 8.1. Cấu trúc trình bày

1. **Mục tiêu:** dashboard hỗ trợ quyết định nào?
2. **Phạm vi:** kỳ, chi nhánh, trạng thái, timezone và cutoff.
3. **Định nghĩa:** KPI và phiên bản công thức.
4. **Kết quả chính:** tổng nguồn, tổng dashboard và variance.
5. **Chi tiết:** bảng theo tháng/chi nhánh và các chiều quan trọng.
6. **Ngoại lệ:** nguyên nhân, ảnh hưởng, hành động và trạng thái.
7. **Giới hạn:** freshness, dữ liệu chưa đầy đủ hoặc phần chưa được xác nhận.
8. **Đề nghị:** Approved, Approved with Conditions hoặc Rejected.

### 8.2. Mẫu lời trình bày

```text
KPI: Net Sales (KPI-SALES-NET), version 1.2
Period: November 2026
Scope: North, South, East; Posted transactions only
Unit: million VND

Finance control total: 3,000.0
Power BI initial total: 2,999.5
Initial variance: -0.5 (-0.0167%)

Exception: A South posting of 0.5 million VND arrived after
the dashboard refresh cutoff. The order count remained unchanged.

Action: Refresh completed after the source batch was finalized.
Final Power BI total: 3,000.0
Final variance: 0

Request: Please confirm the KPI definition, reconciliation result,
and approval to publish dashboard version 1.2.
```

Đây là nội dung minh họa. Trong buổi review thật, thay bằng số liệu và bằng chứng đã được kiểm tra.

### 8.3. Câu hỏi cần Metric Owner trả lời

- Công thức và phạm vi KPI có đúng định nghĩa đã duyệt không?
- Nguồn đối chứng có phù hợp với mục đích của KPI không?
- Cutoff và timezone có phù hợp quy trình nghiệp vụ không?
- Các ngoại lệ còn lại có được chấp nhận không?
- Dashboard có đủ rõ để người dùng hiểu dữ liệu và giới hạn không?
- Có được phép công bố cho nhóm người dùng dự kiến không?
- Có điều kiện hoặc thời hạn nào cần theo dõi sau phát hành không?

## 9. Quy trình nhận xác nhận và ghi nhận quyết định

### 9.1. Vai trò tham gia

| Vai trò | Trách nhiệm |
|---|---|
| BI Developer/Analyst | Chuẩn bị dashboard, phép đối soát và bằng chứng. |
| Data Owner | Xác nhận nguồn, cutoff, chất lượng và lineage. |
| Metric Owner | Xác nhận định nghĩa KPI, cách diễn giải và ngoại lệ nghiệp vụ. |
| Report Owner | Xác nhận trải nghiệm, bộ lọc và nội dung dashboard. |
| Security/Platform Owner | Xác nhận quyền truy cập nếu phạm vi phát hành yêu cầu. |
| Release Approver | Phê duyệt công bố theo quy trình tổ chức. |

Metric Owner không nhất thiết là người quản trị Power BI. Họ chịu trách nhiệm về ý nghĩa và cách sử dụng chỉ số trong nghiệp vụ.

### 9.2. Các bước sign-off

1. Gửi gói bằng chứng và phiên bản dashboard cho reviewer.
2. Cho reviewer thời gian kiểm tra định nghĩa và số liệu.
3. Trình bày tổng và ngoại lệ, trả lời câu hỏi.
4. Ghi nhận điểm cần sửa hoặc điều kiện còn mở.
5. Chạy lại đối soát nếu có thay đổi measure, dữ liệu hoặc phạm vi.
6. Yêu cầu Metric Owner chọn trạng thái xác nhận.
7. Lưu người xác nhận, thời điểm, phiên bản, phạm vi và liên kết bằng chứng.
8. Chỉ phát hành khi các phê duyệt bắt buộc đã hoàn tất.

### 9.3. Ba trạng thái quyết định

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Approved** | Định nghĩa và kết quả đạt yêu cầu cho phạm vi đã nêu. | Có thể tiếp tục quy trình phát hành. |
| **Approved with Conditions** | Có thể sử dụng trong phạm vi giới hạn với điều kiện và thời hạn rõ. | Theo dõi ngoại lệ; không mở rộng phạm vi ngoài điều kiện. |
| **Rejected** | Có lỗi hoặc chưa đủ bằng chứng để chấp thuận. | Sửa, đối soát lại và gửi review mới. |

Không xem việc Metric Owner tham dự buổi họp hoặc phản hồi “trông ổn” là sign-off. Cần một quyết định rõ ràng gắn với KPI và phiên bản.

### 9.4. Mẫu biên bản xác nhận

```text
SIGN-OFF RECORD

Dashboard: Daily Sales Performance
Dashboard Version: 1.2
Semantic Model Version: 1.2
KPI: KPI-SALES-NET
KPI Definition Version: 1.2
Reporting Period: 2026-11
Scope: North, South, East; Posted only
Source: Finance approved control report
Dashboard Data As Of: 2026-12-01 09:30 ICT

Reconciliation Status: PASS
Source Total: 3,000.0 million VND
Dashboard Total: 3,000.0 million VND
Variance: 0
Open Exceptions: None

Decision: Approved
Metric Owner: [Tên/chức danh người xác nhận]
Decision Date: [Ngày giờ]
Evidence Link: [Liên kết tới gói bằng chứng]
Conditions: None
```

Các ô trong ngoặc vuông là trường cần điền khi thực hiện; không để trống khi lưu biên bản chính thức.

## 10. Xử lý ngoại lệ và xác nhận có điều kiện

Không phải mọi sai lệch đều có thể giải quyết ngay. Điều quan trọng là phân biệt ngoại lệ đã hiểu và được chấp nhận với lỗi chưa rõ nguyên nhân.

### 10.1. Ví dụ ngoại lệ có thể chấp nhận tạm thời

- Một nguồn phụ cập nhật trễ nhưng có watermark và thời điểm hoàn tất dự kiến.
- Một chênh lệch làm tròn nhỏ đã được quy định trong KPI.
- Một chi nhánh mới chưa có đủ lịch sử, được hiển thị riêng với chú thích.

Muốn chấp nhận có điều kiện, cần ghi:

- Mô tả và nguyên nhân.
- KPI/nhóm dữ liệu bị ảnh hưởng.
- Mức độ ảnh hưởng tới quyết định.
- Biện pháp tạm thời.
- Người chịu trách nhiệm.
- Ngày hết hạn hoặc thời điểm review lại.
- Phạm vi được phép sử dụng.

### 10.2. Không nên chấp nhận tạm thời

- Sai công thức KPI trọng yếu.
- Không xác định được nguồn đối chứng.
- Sai phạm vi quyền hoặc lộ dữ liệu.
- Chênh lệch lớn không có nguyên nhân.
- Dữ liệu chưa hoàn tất nhưng được trình bày như số cuối kỳ.
- Không biết dashboard đang dùng phiên bản định nghĩa nào.

Các trường hợp này cần được sửa và đối soát lại trước khi xác nhận.

## 11. Lưu trữ bằng chứng và quản lý thay đổi sau sign-off

Sign-off chỉ có ý nghĩa khi có thể truy vết lại nội dung được xác nhận.

### 11.1. Hồ sơ cần lưu

- Dashboard/report ID và version.
- Semantic model version.
- KPI ID và definition version.
- Kỳ, phạm vi, timezone và Data As Of.
- Nguồn đối chứng và người sở hữu.
- Bảng đối soát và kết quả test.
- Ngoại lệ và quyết định xử lý.
- Tên/chức danh Metric Owner và thời điểm xác nhận.
- Liên kết biên bản và artifact phát hành.

### 11.2. Khi nào cần sign-off lại?

Yêu cầu xác nhận mới nếu có thay đổi ảnh hưởng tới:

- Công thức hoặc định nghĩa KPI.
- Grain, nguồn hoặc logic join.
- Quy tắc bao gồm/loại trừ trạng thái.
- Cutoff, timezone hoặc kỳ ghi nhận.
- Phạm vi chi nhánh/đơn vị được báo cáo.
- Logic RLS hoặc nhóm người dùng có quyền xem.
- Cách diễn giải hoặc mục đích sử dụng dashboard.

Sửa lỗi chính tả hoặc bố cục không làm thay đổi số liệu có thể không cần Metric Owner ký lại, nhưng phải theo chính sách change management của tổ chức và lưu lịch sử.

### 11.3. Bảo vệ bằng chứng

Lưu bằng chứng trong nơi có quyền truy cập phù hợp. Không đưa dữ liệu cá nhân hoặc bảng giao dịch chi tiết vào biên bản rộng hơn mức cần thiết. Có thể lưu tổng hợp và liên kết tới nguồn chi tiết được kiểm soát.

## 12. Bài tập thực hành

Một dashboard Power BI chuẩn bị công bố KPI Net Sales tháng 11/2026. Nguồn Finance và dashboard có số liệu giả định:

| Chi nhánh | Finance | Dashboard lần đầu |
|---|---:|---:|
| North | 1.250,0 | 1.250,0 |
| South | 980,0 | 979,5 |
| East | 770,0 | 770,0 |
| **Tổng** | **3.000,0** | **2.999,5** |

Đơn vị là triệu VND. Nguồn Finance chốt lúc 09:00; dashboard có Data As Of 07:00. Một bút toán Posted 0,5 triệu VND của South đến sau cutoff. Sau refresh lại lúc 09:30, dashboard South là 980,0 và tổng là 3.000,0.

Giả định tolerance được Metric Owner duyệt cho bài tập là chênh lệch tuyệt đối không quá 1,0 triệu VND và tỷ lệ không quá 0,05%; cả hai điều kiện phải đạt. Số đơn Posted ở cả hai phía là 293.

Tự giải trước khi xem đáp án:

1. Tính variance và variance % của South ở lần refresh đầu.
2. Tính variance và variance % của toàn công ty ở lần đầu.
3. Vì sao tổng công ty đạt tolerance nhưng South chưa đạt điều kiện tương đối?
4. Nên ghi trạng thái lần đầu là PASS, PASS WITH EXCEPTION, FAIL hay PENDING? Giải thích.
5. Cần kiểm tra gì sau refresh lúc 09:30?
6. Nêu các nội dung cần đưa vào gói bằng chứng cho Metric Owner.
7. Nếu Metric Owner đồng ý sử dụng tạm thời trước refresh, cần ghi điều kiện nào?
8. Thông tin nào phải có trong sign-off record?
9. Trường hợp nào cần xin xác nhận lại sau khi đã Approved?

### Đáp án tự đối chiếu

1. South variance = 979,5 − 980,0 = −0,5 triệu VND; variance % ≈ −0,0510%.
2. Tổng variance = 2.999,5 − 3.000,0 = −0,5 triệu VND; variance % ≈ −0,0167%.
3. Tổng công ty có mẫu số lớn nên tỷ lệ chênh lệch nhỏ hơn; sai lệch ở South vẫn vượt tolerance tương đối đã đặt.
4. Nên ghi PENDING hoặc FAIL theo chính sách release cho tới khi xác minh nguyên nhân và refresh; nếu có quy trình chấp nhận ngoại lệ, chỉ dùng PASS WITH EXCEPTION khi owner có thẩm quyền chấp thuận rõ ràng. Không tự đánh dấu PASS chỉ vì tổng đạt tolerance.
5. Xác nhận Data As Of, batch hoàn tất, South = 980,0, tổng = 3.000,0, số đơn = 293 và variance từng chi nhánh bằng 0; kiểm tra các KPI/visual phụ thuộc.
6. KPI ID/version, công thức, nguồn đối chứng, cutoff, timezone, dashboard/model version, tổng và chi tiết theo chi nhánh, variance, tolerance, ngoại lệ, test và quyền.
7. Ghi rõ chênh lệch 0,5 triệu, nguyên nhân bút toán đến trễ, phạm vi sử dụng, Data As Of, người chấp thuận, thời hạn refresh và điều kiện dừng.
8. Dashboard/version, KPI/version, kỳ/phạm vi, nguồn, Data As Of, kết quả đối soát, trạng thái, người xác nhận, ngày giờ, điều kiện và liên kết bằng chứng.
9. Khi thay đổi định nghĩa KPI, grain, nguồn, join, cutoff, timezone, phạm vi, bảo mật hoặc mục đích sử dụng có ảnh hưởng đáng kể.

## 13. Checklist trình bày và xin xác nhận

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **KPI definition** | Có KPI ID, công thức, grain, đơn vị và version. |
| **Source** | Nguồn đối chứng độc lập, owner và thời điểm trích xuất rõ. |
| **Scope** | Kỳ, timezone, cutoff, trạng thái và bộ lọc thống nhất. |
| **Data freshness** | Có Data As Of cho nguồn và dashboard. |
| **Control totals** | Tổng nguồn và dashboard được so sánh. |
| **Breakdown** | Đối soát theo chiều quan trọng, không chỉ tổng công ty. |
| **Variance** | Có chênh lệch tuyệt đối, tỷ lệ và tolerance được duyệt. |
| **Exceptions** | Nguyên nhân, ảnh hưởng, owner, hành động và hạn xử lý được ghi. |
| **Evidence** | Có query/export, test result, phiên bản và liên kết lưu trữ. |
| **Presentation** | Nêu mục tiêu, kết quả, giới hạn và quyết định cần xác nhận. |
| **Metric Owner** | Đã review định nghĩa, ngoại lệ và cách diễn giải. |
| **Sign-off** | Có trạng thái Approved/Approved with Conditions/Rejected, người và thời điểm. |
| **Release** | Chỉ phát hành khi các phê duyệt bắt buộc đã hoàn tất. |
| **Change control** | Biết trường hợp nào cần đối soát và sign-off lại. |

**Ghi nhớ:** Đối soát phải dùng nguồn độc lập, cùng định nghĩa, kỳ, cutoff và phạm vi. So sánh tổng lẫn các chiều quan trọng; tính variance và áp dụng tolerance đã được phê duyệt; giải thích mọi ngoại lệ. Trình bày rõ phiên bản KPI, Data As Of và giới hạn. Metric Owner cần đưa ra quyết định cụ thể, được lưu cùng người xác nhận, thời điểm và bằng chứng. Khi định nghĩa hoặc phạm vi thay đổi, phải đánh giá lại sign-off trước khi tiếp tục sử dụng dashboard.
