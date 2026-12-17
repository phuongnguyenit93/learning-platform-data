# Tổ chức nghiệm thu nghiệp vụ và xác nhận bởi chủ sở hữu chỉ số

Trong **Business Intelligence (BI)**, một báo cáo có thể chạy đúng về mặt kỹ thuật nhưng vẫn chưa sẵn sàng sử dụng nếu người dùng và chủ sở hữu chỉ số chưa xác nhận định nghĩa, phạm vi, cách diễn giải và kết quả nghiệp vụ. Ví dụ, hai phòng ban cùng dùng tên “Doanh thu thuần” nhưng một bên trừ hàng trả lại, bên kia chưa trừ. Cả hai biểu đồ đều có thể hiển thị đẹp và không có lỗi truy vấn, nhưng không thể dùng để so sánh.

**Nghiệm thu nghiệp vụ** (business acceptance hoặc User Acceptance Testing – UAT) là bước xác nhận báo cáo đáp ứng mục đích kinh doanh và các quy tắc chỉ số đã thống nhất. Chủ sở hữu chỉ số chịu trách nhiệm xác nhận ý nghĩa và cách tính KPI; chủ sở hữu dữ liệu xác nhận nguồn và quy tắc dữ liệu; nhóm BI chịu trách nhiệm triển khai, kiểm thử và cung cấp bằng chứng.

Bài học thuộc chương **Kiểm tra số liệu** của module **BUSINESS_INTELLIGENCE**. Trọng tâm là tổ chức nghiệm thu nghiệp vụ và xác nhận bởi chủ sở hữu chỉ số, từ việc chuẩn hóa định nghĩa KPI, lập tiêu chí chấp nhận, xây dựng bộ dữ liệu đối chứng, thực hiện UAT đến ghi nhận quyết định phê duyệt và quản lý thay đổi sau bàn giao.

Sau bài học, bạn có thể:

- Phân biệt kiểm thử kỹ thuật, kiểm tra dữ liệu và nghiệm thu nghiệp vụ.
- Xác định vai trò của chủ sở hữu chỉ số, chủ sở hữu dữ liệu, nhóm BI và người dùng nghiệm thu.
- Viết định nghĩa KPI đủ rõ để có thể tính toán và kiểm tra.
- Chuyển yêu cầu kinh doanh thành tiêu chí chấp nhận đo được.
- Chuẩn bị bộ dữ liệu đối chứng và kịch bản UAT.
- Đối soát số tổng, số dòng, bộ lọc, kỳ báo cáo và cách phân nhóm.
- Ghi nhận lỗi, mức độ ảnh hưởng, quyết định xử lý và bằng chứng.
- Tổ chức phê duyệt chính thức trước khi công bố báo cáo.

## 1. Nghiệm thu nghiệp vụ xác nhận điều gì?

Một báo cáo BI thường đi qua nhiều lớp kiểm tra:

1. **Kiểm tra kỹ thuật:** truy vấn chạy được, kết nối hoạt động, quyền truy cập đúng, lịch refresh không lỗi.
2. **Kiểm tra dữ liệu:** trường bắt buộc có giá trị, khóa không trùng, số liệu được đối soát, bản ghi muộn và ngoại lệ được xử lý theo quy tắc.
3. **Nghiệm thu nghiệp vụ:** chỉ số phản ánh đúng định nghĩa, bộ lọc và cách phân nhóm phù hợp, người dùng có thể trả lời câu hỏi kinh doanh và chủ sở hữu chỉ số chấp thuận kết quả.

Ba lớp có liên quan nhưng không thay thế nhau. Một báo cáo có thể vượt qua kiểm tra kỹ thuật nhưng sai định nghĩa KPI. Một bảng tổng có thể khớp với warehouse nhưng vẫn không đáp ứng yêu cầu quản lý vì thiếu phân nhóm hoặc dùng sai kỳ.

Nghiệm thu cần trả lời ít nhất năm câu hỏi:

- **Đúng chỉ số:** công thức, đơn vị và quy tắc bao gồm/loại trừ có được phê duyệt không?
- **Đúng phạm vi:** kỳ thời gian, đơn vị kinh doanh, khu vực, tiền tệ và trạng thái giao dịch có đúng không?
- **Đúng kết quả:** số tổng, số phân nhóm và các trường hợp biên có khớp bộ dữ liệu đối chứng không?
- **Dùng được:** người dùng mục tiêu có đọc, lọc và diễn giải báo cáo đúng không?
- **Có người chịu trách nhiệm:** ai chấp thuận KPI, ai chấp thuận nguồn, ai quyết định xử lý sai lệch và ai cho phép công bố?

## 2. Xác định vai trò và quyền quyết định

Không nên để một người vừa tự định nghĩa KPI, tự xây báo cáo, tự kiểm tra và tự phê duyệt mà không có đối chiếu độc lập. Vai trò có thể phân công như sau:

| Vai trò | Trách nhiệm chính | Bằng chứng/đầu ra |
|---|---|---|
| **Chủ sở hữu chỉ số (Metric Owner)** | Phê duyệt ý nghĩa KPI, công thức, phạm vi, ngoại lệ và cách diễn giải. | Từ điển KPI đã duyệt; xác nhận nghiệp vụ. |
| **Chủ sở hữu dữ liệu (Data Owner)** | Xác nhận nguồn, quyền sử dụng, chất lượng, thời điểm và quy tắc dữ liệu nguồn. | Xác nhận nguồn và quy tắc dữ liệu. |
| **Data Steward/SME** | Giải thích trường dữ liệu, mã danh mục, trạng thái và trường hợp ngoại lệ. | Tài liệu mapping, danh mục, kết quả điều tra. |
| **Nhóm BI/Report Owner** | Thiết kế mô hình, triển khai KPI, bộ lọc, dashboard và tài liệu sử dụng. | Báo cáo, đặc tả, kết quả kiểm thử. |
| **Người dùng nghiệm thu (UAT Tester)** | Thực hiện kịch bản thực tế, xác nhận luồng công việc và khả năng sử dụng. | Test log, ảnh chụp hoặc kết quả đối chiếu. |
| **Người phê duyệt công bố** | Quyết định báo cáo được phát hành, phát hành có điều kiện hay phải sửa. | Biên bản/sign-off và quyết định phát hành. |

Ở tổ chức nhỏ, một người có thể kiêm nhiều vai trò. Tuy nhiên, cần ghi rõ vai trò nào người đó đang thực hiện và bảo đảm Metric Owner thực sự có thẩm quyền xác nhận định nghĩa KPI.

### 2.1. Ai có quyền xác nhận điều gì?

- Metric Owner xác nhận **ý nghĩa nghiệp vụ** và công thức KPI.
- Data Owner xác nhận **nguồn dữ liệu và quyền sử dụng**.
- BI Owner xác nhận **báo cáo được triển khai theo đặc tả đã duyệt**.
- UAT Tester xác nhận **tình huống sử dụng và kết quả quan sát**.
- Người phê duyệt công bố xác nhận **quyết định phát hành** theo quy trình của tổ chức.

Người dùng có thể đề xuất đổi định nghĩa, nhưng thay đổi đó phải được Metric Owner chấp thuận và ghi phiên bản. Không tự thay công thức chỉ để số dashboard giống một bảng tính cũ chưa được xác nhận.

## 3. Chuẩn hóa định nghĩa KPI trước khi kiểm thử

Một KPI cần được mô tả đủ rõ để hai người độc lập có thể tính ra cùng kết quả từ cùng dữ liệu.

### 3.1. Các thành phần của định nghĩa

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tên KPI | Chỉ số được gọi như thế nào? |
| Mục đích | Chỉ số hỗ trợ quyết định nào? |
| Công thức | Tử số, mẫu số, phép cộng/trừ và quy tắc làm tròn là gì? |
| Grain | Một dòng nguồn đại diện cho giao dịch, dòng hóa đơn, khách hàng hay ngày? |
| Đơn vị | VND, triệu VND, đơn hàng, phần trăm hay số lượng? |
| Kỳ thời gian | Dùng ngày đặt hàng, ngày ghi nhận, ngày giao hàng hay ngày thanh toán? |
| Phạm vi | Những công ty, kênh, sản phẩm, khu vực hoặc trạng thái nào được tính? |
| Loại trừ | Hủy, hoàn trả, thuế, phí vận chuyển, giao dịch thử nghiệm được xử lý ra sao? |
| Tiền tệ | Quy đổi theo tỷ giá nào và thời điểm nào? |
| Nguồn chuẩn | Bảng/hệ thống nào là nguồn có thẩm quyền? |
| Tần suất | Cập nhật theo giờ, ngày, tuần hay tháng? |
| Quy tắc sửa đổi | Kỳ đã công bố có được restate khi có dữ liệu đến muộn/điều chỉnh không? |
| Chủ sở hữu | Ai có quyền phê duyệt định nghĩa và thay đổi? |

### 3.2. Ví dụ định nghĩa Net Sales

Giả sử báo cáo bán hàng tháng dùng KPI **Net Sales** với định nghĩa đã được Metric Owner đề xuất:

```text
Net Sales = Gross Sales - Discounts - Returns
```

Quy tắc nghiệp vụ của ví dụ:

- Chỉ tính hóa đơn đã ghi nhận (posted).
- Dùng ngày ghi nhận hóa đơn (Posting Date) để gán kỳ.
- Tất cả giá trị được quy đổi sang VND theo tỷ giá đã được bộ phận tài chính phê duyệt.
- Thuế GTGT và phí vận chuyển thu hộ không nằm trong Net Sales.
- Hóa đơn hủy trước khi ghi nhận không được tính.
- Hàng trả lại được trừ vào kỳ phát sinh của khoản điều chỉnh theo chính sách báo cáo đã thống nhất.
- Giá trị số 0 hợp lệ nếu có lý do miễn phí hoặc chiết khấu được duyệt.

Các quy tắc trên là giả định học tập. Trong dự án thật, Metric Owner và bộ phận tài chính phải xác nhận cách xử lý hoàn trả, tỷ giá, thuế và kỳ ghi nhận. Không mặc định mọi doanh nghiệp dùng cùng định nghĩa Net Sales.

### 3.3. Định nghĩa phải có phiên bản

Ví dụ:

| Thuộc tính | Giá trị |
|---|---|
| KPI | Net Sales |
| Phiên bản | 1.0 |
| Ngày hiệu lực | 2026-03-01 |
| Công thức | Gross Sales − Discounts − Returns |
| Ngày gán kỳ | Posting Date |
| Đơn vị | VND |
| Metric Owner | Trưởng bộ phận Kinh doanh |
| Finance Reviewer | Đại diện Tài chính |
| Trạng thái | Approved for UAT |

Nếu sau này thay đổi từ Posting Date sang Order Date, đó là thay đổi định nghĩa có thể làm dịch chuyển doanh thu giữa các kỳ. Cần tăng phiên bản, ghi ngày hiệu lực, đánh giá tác động và phê duyệt lại.

## 4. Chuyển yêu cầu thành tiêu chí chấp nhận đo được

Yêu cầu như “báo cáo phải chính xác và dễ dùng” chưa đủ để nghiệm thu. Mỗi yêu cầu cần có điều kiện, kết quả mong đợi và bằng chứng kiểm tra.

### 4.1. Mẫu tiêu chí

Một tiêu chí chấp nhận nên có:

- Mã tiêu chí.
- Điều kiện trước khi kiểm tra.
- Thao tác hoặc tình huống.
- Kết quả mong đợi.
- Ngưỡng sai lệch cho phép (nếu có).
- Người xác nhận.
- Bằng chứng cần lưu.

### 4.2. Ví dụ tiêu chí cho báo cáo Net Sales

| Mã | Tiêu chí chấp nhận | Kết quả mong đợi |
|---|---|---|
| AC-01 | Công thức KPI đúng phiên bản đã duyệt. | Gross Sales − Discounts − Returns. |
| AC-02 | Chỉ tính hóa đơn posted, loại hóa đơn void/cancelled theo quy tắc. | Không có hóa đơn bị loại trong tổng chính. |
| AC-03 | Bộ lọc tháng dùng Posting Date. | Ngày đầu/cuối tháng được gán đúng kỳ. |
| AC-04 | Tổng Net Sales khớp bộ dữ liệu đối chứng. | Sai lệch bằng 0 trước làm tròn. |
| AC-05 | Tổng theo khu vực cộng lại bằng tổng chung. | Không thiếu nhóm hoặc đếm lặp. |
| AC-06 | Bộ lọc khu vực và kênh bán hàng hoạt động đúng. | Kết quả thay đổi theo phạm vi được chọn. |
| AC-07 | Dữ liệu cập nhật trong SLA đã thống nhất. | Hiển thị thời điểm cập nhật và không quá ngưỡng. |
| AC-08 | Người dùng chỉ xem dữ liệu thuộc phạm vi được cấp quyền. | Không lộ dữ liệu ngoài quyền. |
| AC-09 | Số tiền và tỷ lệ hiển thị đúng định dạng. | Đúng đơn vị, dấu phân cách và quy tắc làm tròn. |
| AC-10 | Người dùng có thể tìm được KPI và hiểu định nghĩa. | Nhãn, tooltip hoặc tài liệu giải thích nhất quán. |

### 4.3. Quy định sai lệch cho phép trước khi chạy test

Không có một mức tolerance dùng chung cho mọi KPI. Ví dụ:

- Đối soát số tiền trên cùng tập dữ liệu và cùng quy tắc: yêu cầu khớp chính xác ở độ chính xác lưu trữ.
- Chỉ sai khác do làm tròn khi hiển thị: có thể cho phép tối đa 0,01 triệu VND nếu Metric Owner chấp thuận.
- Tỷ lệ phần trăm: có thể cho phép chênh tối đa 0,1 điểm phần trăm do làm tròn hiển thị.
- Freshness: có thể yêu cầu dữ liệu được công bố trước 08:00 ngày làm việc tiếp theo.

Đây chỉ là ví dụ về cách viết tolerance. Người phê duyệt phải xác định mức phù hợp với mục đích quyết định và rủi ro. Không được nới tolerance sau khi thấy kết quả thất bại mà không có quyết định và lý do được ghi nhận.

## 5. Chuẩn bị bộ dữ liệu đối chứng

Bộ dữ liệu đối chứng (golden dataset hoặc expected results) là tập bản ghi nhỏ, có kết quả đã được tính độc lập và được Metric Owner hoặc người được ủy quyền xác nhận. Nó giúp kiểm tra công thức và trường hợp biên trước khi đối chiếu trên dữ liệu lớn.

### 5.1. Dữ liệu thực hành

Toàn bộ mã hóa đơn và số liệu dưới đây là **giả định để học**. Đơn vị tiền là **triệu VND**. Báo cáo cần nghiệm thu Net Sales tháng 03/2026.

| Invoice | Posting Date | Region | Gross Sales | Discounts | Returns | Status |
|---|---|---|---:|---:|---:|---|
| INV-101 | 2026-03-02 | North | 120 | 10 | 0 | Posted |
| INV-102 | 2026-03-04 | South | 80 | 0 | 0 | Posted |
| INV-103 | 2026-03-10 | North | 200 | 20 | 30 | Posted |
| INV-104 | 2026-03-15 | South | 150 | 10 | 20 | Posted |
| INV-105 | 2026-03-20 | East | 50 | 5 | 0 | Posted |
| INV-106 | 2026-03-22 | North | 90 | 0 | 0 | Void |

INV-106 có trạng thái Void nên bị loại khỏi KPI theo định nghĩa. Với các hóa đơn Posted:

| Invoice | Net Sales calculation | Net Sales |
|---|---|---:|
| INV-101 | 120 − 10 − 0 | 110 |
| INV-102 | 80 − 0 − 0 | 80 |
| INV-103 | 200 − 20 − 30 | 150 |
| INV-104 | 150 − 10 − 20 | 120 |
| INV-105 | 50 − 5 − 0 | 45 |
| **Tổng** | **600 − 45 − 50** | **505** |

### 5.2. Kết quả mong đợi theo khu vực

| Region | Net Sales |
|---|---:|
| North | 110 + 150 = **260** |
| South | 80 + 120 = **200** |
| East | **45** |
| **Tổng** | **505** |

Kiểm tra chéo:

- Gross Sales = 120 + 80 + 200 + 150 + 50 = **600**.
- Discounts = 10 + 0 + 20 + 10 + 5 = **45**.
- Returns = 0 + 0 + 30 + 20 + 0 = **50**.
- Net Sales = 600 − 45 − 50 = **505 triệu VND**.
- Số hóa đơn Posted = **5**; hóa đơn Void bị loại = **1**.

Đây là kết quả chuẩn để người học kiểm tra báo cáo. Khi chạy UAT thật, bộ dữ liệu đối chứng phải được lấy từ nguồn được phê duyệt hoặc được tạo riêng cho môi trường kiểm thử, không tự dùng một con số từ dashboard đang cần nghiệm thu làm đáp án.

## 6. Thiết kế kịch bản UAT theo câu hỏi kinh doanh

Kịch bản UAT cần mô phỏng cách người dùng thực sự làm việc. Mỗi test nên có dữ liệu đầu vào, thao tác và kết quả mong đợi.

### 6.1. Bộ test cơ bản

| Test ID | Tình huống | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| UAT-01 | Mở báo cáo tháng 03/2026 | Chọn kỳ tháng 03 | Net Sales = 505 triệu VND |
| UAT-02 | Kiểm tra số hóa đơn | Chọn measure Invoice Count | 5 hóa đơn Posted |
| UAT-03 | Kiểm tra hóa đơn Void | Lọc INV-106 hoặc xem trạng thái | Không cộng vào Net Sales |
| UAT-04 | Kiểm tra hoàn trả | Xem INV-103 và INV-104 | Returns được trừ lần lượt 30 và 20 |
| UAT-05 | Phân nhóm khu vực | Xem Net Sales theo Region | North 260; South 200; East 45 |
| UAT-06 | Đối soát tổng khu vực | Cộng ba khu vực | Bằng 505 |
| UAT-07 | Chọn riêng North | Filter Region = North | Net Sales = 260 |
| UAT-08 | Chọn khoảng ngày | Chọn từ 01/03 đến 15/03 | Bao gồm INV-101 đến INV-104, loại INV-105 và INV-106 |
| UAT-09 | Kiểm tra đơn vị | Xem KPI và bảng chi tiết | Nhãn triệu VND nhất quán |
| UAT-10 | Kiểm tra quyền | Đăng nhập bằng vai trò người dùng thử nghiệm | Chỉ xem được khu vực được cấp quyền |

### 6.2. Test trường hợp biên

Ngoài các dòng mẫu, cần tạo hoặc chọn dữ liệu đại diện cho:

- Hóa đơn có Gross Sales bằng 0.
- Hóa đơn có chiết khấu 100% nhưng đã được duyệt.
- Hoàn trả lớn hơn doanh thu trong kỳ do điều chỉnh hoặc hoàn trả toàn phần.
- Hóa đơn có Posting Date đúng ngày đầu tháng và ngày cuối tháng.
- Hóa đơn tạo trong tháng trước nhưng Posting Date thuộc tháng hiện tại.
- Hóa đơn bị hủy sau khi đã ghi nhận và có bút toán đảo.
- Giao dịch có tiền tệ khác VND.
- Region hoặc Channel thiếu mã.
- Bản ghi trùng do nạp lại batch.

Với mỗi trường hợp, Metric Owner cần xác nhận kết quả mong đợi. Không suy luận rằng số âm luôn sai hoặc một hóa đơn có số 0 luôn phải bị loại.

### 6.3. Kiểm thử hành vi bộ lọc

Một KPI đúng ở trạng thái mặc định vẫn có thể sai khi người dùng kết hợp nhiều bộ lọc. Hãy kiểm tra:

- Chọn một khu vực rồi bỏ chọn khu vực.
- Chọn một kênh bán hàng và một nhóm sản phẩm cùng lúc.
- Chọn một khoảng ngày cắt qua hai tháng.
- Xóa bộ lọc và xác nhận tổng quay lại số ban đầu.
- Kiểm tra filter trên dashboard có tác động đến tất cả biểu đồ cần liên kết hay không.

Lưu ý rằng một số biểu đồ có thể được cấu hình để không nhận một filter cụ thể. Nếu đó là chủ ý thiết kế, cần ghi rõ trong tài liệu và xác nhận với người dùng.

## 7. Đối soát độc lập và lưu bằng chứng

Không chỉ nhìn vào KPI tổng trên dashboard. Hãy đối chiếu theo nhiều chiều để phát hiện sai lệch bị che khuất ở cấp tổng.

### 7.1. Các cấp đối soát

1. **Cấp bản ghi:** chọn một số hóa đơn đại diện và tính lại từng thành phần.
2. **Cấp nhóm:** đối chiếu theo khu vực, kênh, sản phẩm hoặc trạng thái.
3. **Cấp kỳ:** đối chiếu tổng ngày, tháng hoặc quý.
4. **Cấp KPI:** đối chiếu Net Sales và các thành phần Gross Sales, Discounts, Returns.
5. **Cấp trải nghiệm:** xác nhận bộ lọc, nhãn, đơn vị, tooltip và quyền xem.

Hai lỗi đối nghịch có thể bù trừ nhau và làm tổng chung vẫn đúng. Vì vậy, cần đối chiếu cả thành phần và phân nhóm, không chỉ một con số tổng.

### 7.2. SQL đối soát bộ dữ liệu mẫu

Ví dụ SQL tổng hợp:

```sql
SELECT
  SUM(gross_sales) AS gross_sales,
  SUM(discounts) AS discounts,
  SUM(returns) AS returns,
  SUM(gross_sales - discounts - returns) AS net_sales,
  COUNT(DISTINCT invoice_id) AS invoice_count
FROM analytics.invoice_lines
WHERE posting_date >= DATE '2026-03-01'
  AND posting_date < DATE '2026-04-01'
  AND status = 'Posted';
```

Kết quả mong đợi từ bộ dữ liệu thực hành:

| gross_sales | discounts | returns | net_sales | invoice_count |
|---:|---:|---:|---:|---:|
| 600 | 45 | 50 | 505 | 5 |

Nếu nguồn có nhiều dòng cho một hóa đơn, COUNT DISTINCT invoice_id có thể phù hợp để đếm hóa đơn, nhưng phải xác nhận grain của bảng và không cộng lặp tổng hóa đơn ở cấp dòng. Điều kiện lọc trạng thái và ngày phải tương ứng với định nghĩa KPI.

### 7.3. Mẫu nhật ký kiểm thử

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã kịch bản |
| Report/Explore | Báo cáo hoặc Explore được kiểm tra |
| KPI version | Phiên bản định nghĩa chỉ số |
| Environment | Dev, UAT hoặc Production |
| Tester | Người thực hiện |
| Executed at | Thời điểm chạy |
| Expected result | Kết quả mong đợi |
| Actual result | Kết quả thực tế |
| Evidence | Ảnh, truy vấn, file đối soát hoặc link có quyền truy cập |
| Status | Pass, Fail, Blocked hoặc Not Run |
| Defect ID | Mã lỗi nếu có |

Ảnh chụp màn hình là bằng chứng hữu ích cho bố cục và hành vi bộ lọc, nhưng với số liệu quan trọng nên lưu thêm truy vấn đối chiếu, phạm vi lọc, thời điểm dữ liệu và kết quả nguồn.

## 8. Phân loại lỗi và xử lý sai lệch

Không phải mọi phản hồi UAT đều có mức độ nghiêm trọng như nhau. Cần phân loại để quyết định có thể phát hành hay phải chặn.

| Mức độ | Ví dụ | Hướng xử lý |
|---|---|---|
| **Critical** | KPI chính sai công thức, lộ dữ liệu ngoài quyền, số liệu bị nhân đôi nghiêm trọng. | Chặn phát hành; sửa và chạy lại test liên quan. |
| **High** | Sai một phân nhóm trọng yếu, thiếu kỳ dữ liệu, filter chính hoạt động sai. | Chặn hoặc cần phê duyệt ngoại lệ rõ ràng từ người có thẩm quyền. |
| **Medium** | Nhãn, định dạng hoặc tooltip gây hiểu nhầm nhưng số liệu nền đúng. | Sửa trước bàn giao hoặc ghi kế hoạch và người chịu trách nhiệm. |
| **Low** | Cải tiến thẩm mỹ không ảnh hưởng diễn giải hoặc quyết định. | Ghi backlog và thời hạn xử lý. |

### 8.1. Quy trình xử lý một lỗi

1. Ghi lại test ID, KPI, bộ lọc, thời điểm và kết quả thực tế.
2. Tái hiện lỗi bằng cùng điều kiện.
3. Xác định lỗi thuộc định nghĩa, dữ liệu nguồn, mô hình, phép tính, quyền hay hiển thị.
4. Giao người chịu trách nhiệm sửa.
5. Cập nhật bằng chứng và phiên bản báo cáo.
6. Chạy lại test thất bại và các test liên quan (regression).
7. Để người có thẩm quyền xác nhận kết quả sửa.

Không sửa dữ liệu nguồn hoặc đổi định nghĩa KPI chỉ để làm test chuyển sang Pass. Nếu phát hiện định nghĩa ban đầu không phù hợp, phải mở thay đổi, xin phê duyệt và cập nhật bộ tiêu chí.

### 8.2. Điều kiện đóng lỗi

Một lỗi chỉ được đóng khi:

- Nguyên nhân đã được xác định.
- Bản sửa đã triển khai vào môi trường UAT.
- Test gốc chạy lại đạt.
- Các test hồi quy liên quan đạt.
- Bằng chứng mới được lưu.
- Người báo lỗi hoặc người được ủy quyền xác nhận nếu lỗi ảnh hưởng ý nghĩa nghiệp vụ.

## 9. Xác nhận bởi chủ sở hữu chỉ số

Metric Owner không cần duyệt từng chi tiết kỹ thuật của dashboard, nhưng phải xác nhận những điểm ảnh hưởng đến ý nghĩa KPI và quyết định kinh doanh.

### 9.1. Nội dung cần xác nhận

- Tên KPI và mục đích sử dụng.
- Công thức, đơn vị và quy tắc làm tròn.
- Grain và ngày dùng để gán kỳ.
- Trạng thái giao dịch được tính hoặc loại.
- Quy tắc hoàn trả, hủy, chiết khấu, tiền tệ và điều chỉnh.
- Kết quả bộ dữ liệu đối chứng.
- Phân nhóm và bộ lọc chính.
- Cách xử lý dữ liệu thiếu, đến muộn và sửa hồi tố.
- Các giới hạn đã biết và ảnh hưởng đến quyết định.

### 9.2. Trạng thái phê duyệt

| Trạng thái | Ý nghĩa | Có được công bố chính thức? |
|---|---|---|
| Draft | Đang xây dựng, chưa gửi nghiệm thu. | Không |
| Ready for UAT | Đã qua kiểm tra kỹ thuật và sẵn sàng cho người dùng thử. | Không |
| In UAT | Đang thực hiện kịch bản nghiệm thu. | Không |
| Changes Required | Có lỗi hoặc yêu cầu thay đổi chưa hoàn tất. | Không |
| Conditionally Accepted | Được chấp nhận với điều kiện, giới hạn và thời hạn đã ghi rõ. | Chỉ khi người có thẩm quyền cho phép |
| Accepted | Metric Owner/người được ủy quyền xác nhận nghiệp vụ đạt. | Có thể chuyển sang bước phê duyệt phát hành |
| Rejected | Không đáp ứng mục đích hoặc tiêu chí. | Không |
| Released | Đã được phê duyệt và công bố theo quy trình tổ chức. | Đã công bố |

Accepted và Released là hai mốc khác nhau. Người xác nhận nghiệp vụ có thể chấp thuận kết quả UAT, nhưng báo cáo vẫn cần bước phát hành, phân quyền và thông báo theo quy trình tổ chức.

### 9.3. Chấp nhận có điều kiện

Chỉ dùng Conditionally Accepted khi:

- Vấn đề còn lại không làm sai KPI trọng yếu hoặc gây rủi ro không được chấp nhận.
- Giới hạn được mô tả rõ và người dùng hiểu ảnh hưởng.
- Có người chịu trách nhiệm, thời hạn và phương án khắc phục.
- Người có thẩm quyền chấp thuận bằng văn bản.

Không dùng trạng thái này để bỏ qua lỗi Critical hoặc sai định nghĩa KPI.

## 10. Biên bản nghiệm thu và dấu vết phê duyệt

Một biên bản nghiệm thu có thể ngắn, nhưng phải đủ thông tin để truy vết quyết định.

### 10.1. Các trường cần có

| Trường | Nội dung |
|---|---|
| Report ID/Name | Mã và tên báo cáo |
| Business purpose | Mục đích sử dụng |
| KPI/version | Danh sách KPI và phiên bản định nghĩa |
| Data scope | Kỳ, nguồn, đơn vị, khu vực, tiền tệ |
| UAT period | Thời gian nghiệm thu |
| Test summary | Tổng test, Pass, Fail, Blocked, Not Run |
| Open defects | Lỗi còn mở, mức độ và ảnh hưởng |
| Known limitations | Giới hạn đã được xác nhận |
| Decision | Accepted, Conditionally Accepted hoặc Rejected |
| Metric Owner | Người xác nhận KPI |
| Data Owner | Người xác nhận nguồn dữ liệu |
| Approver | Người có thẩm quyền phát hành |
| Approval time | Ngày giờ và múi giờ phê duyệt |
| Evidence location | Vị trí lưu bằng chứng |
| Release/version | Phiên bản sẽ công bố |

### 10.2. Ví dụ tóm tắt nghiệm thu

| Hạng mục | Kết quả giả định |
|---|---|
| Báo cáo | Monthly Net Sales |
| KPI | Net Sales v1.0 |
| Kỳ nghiệm thu | 2026-03 |
| Bộ dữ liệu đối chứng | 5 hóa đơn Posted, 1 hóa đơn Void |
| Net Sales mong đợi | 505 triệu VND |
| Net Sales thực tế | 505 triệu VND |
| Phân nhóm khu vực | North 260; South 200; East 45 |
| Test chính | 10 |
| Pass | 10 |
| Fail/Blocked | 0 |
| Lỗi Critical/High còn mở | 0 |
| Quyết định | Accepted (ví dụ học tập) |

Không dùng bảng ví dụ này như bằng chứng phê duyệt thật. Một biên bản thực tế phải có danh tính người duyệt, thời điểm, phiên bản, liên kết bằng chứng và dấu vết theo quy trình nội bộ.

## 11. Quản lý thay đổi sau nghiệm thu

Nghiệm thu không làm định nghĩa KPI bất biến. Nguồn dữ liệu, chính sách tài chính hoặc nhu cầu quản trị có thể thay đổi. Mỗi thay đổi có khả năng ảnh hưởng số liệu cần được đánh giá và phê duyệt.

### 11.1. Ví dụ thay đổi định nghĩa

Giả sử phiên bản 1.0 dùng Posting Date để gán kỳ. Một yêu cầu mới muốn chuyển sang Order Date.

Trước khi triển khai:

1. Ghi yêu cầu và lý do thay đổi.
2. Xác định KPI, báo cáo, dashboard và người dùng bị ảnh hưởng.
3. Tính thử chênh lệch giữa Posting Date và Order Date trên dữ liệu lịch sử.
4. Metric Owner và Data Owner xác nhận quy tắc mới.
5. Cập nhật từ điển KPI và phiên bản, ví dụ 1.1.
6. Bổ sung kịch bản UAT cho ngày đầu/cuối kỳ và giao dịch lệch ngày.
7. Chạy hồi quy và lấy sign-off mới.
8. Công bố ngày hiệu lực và cách xử lý so sánh với phiên bản cũ.

### 11.2. Không ghi đè dấu vết cũ

Lưu phiên bản định nghĩa, biên bản nghiệm thu, kết quả test và thời điểm phát hành trước đó. Khi KPI thay đổi, người dùng phải biết:

- Số liệu lịch sử có được tính lại không?
- Báo cáo cũ còn được giữ để kiểm toán không?
- So sánh giữa hai phiên bản có còn tương thích không?
- Thay đổi có hiệu lực từ kỳ nào?

## 12. Bài tập thực hành

Một nhóm BI chuẩn bị công bố báo cáo **Monthly Net Sales** cho tháng 03/2026. Metric Owner đề xuất định nghĩa Net Sales = Gross Sales − Discounts − Returns, dùng hóa đơn Posted và Posting Date, đơn vị triệu VND. Bộ dữ liệu đối chứng ở mục 5 có tổng Net Sales 505 triệu VND; phân nhóm North 260, South 200 và East 45.

Tự giải trước khi xem đáp án:

1. Phân biệt ba lớp kiểm tra: kỹ thuật, dữ liệu và nghiệp vụ.
2. Xác định vai trò nào có quyền phê duyệt định nghĩa Net Sales.
3. Viết ít nhất năm tiêu chí chấp nhận đo được cho báo cáo.
4. Chọn test case để xác nhận INV-106 không được tính.
5. Đề xuất cách kiểm tra hóa đơn hoàn trả và hóa đơn ở ngày cuối tháng.
6. Nêu bằng chứng cần lưu cho test đối soát tổng.
7. Nếu dashboard hiển thị 515 triệu VND thay vì 505, liệt kê các nguyên nhân cần điều tra trước khi sửa.
8. Nếu chỉ nhãn đơn vị bị sai nhưng số liệu đúng, phân loại lỗi và nêu điều kiện phát hành.
9. Nêu thông tin tối thiểu trong biên bản nghiệm thu.
10. Nếu chuyển từ Posting Date sang Order Date, cần thực hiện các bước quản lý thay đổi nào?

### Đáp án tự đối chiếu

1. Kỹ thuật kiểm tra truy vấn/kết nối/quyền; dữ liệu kiểm tra đầy đủ, hợp lệ và đối soát; nghiệp vụ xác nhận KPI, phạm vi, cách diễn giải và khả năng sử dụng.
2. Metric Owner phê duyệt ý nghĩa và công thức KPI; Data Owner xác nhận nguồn và quy tắc dữ liệu.
3. Ví dụ: công thức đúng phiên bản; chỉ hóa đơn Posted; kỳ theo Posting Date; tổng bằng 505; phân nhóm cộng bằng 505; filter hoạt động; dữ liệu trong SLA.
4. Dùng UAT-03: kiểm tra trạng thái Void của INV-106 và xác nhận không đóng góp vào Net Sales.
5. Tính lại Returns được trừ; kiểm tra Posting Date đúng ngày đầu/cuối tháng và xác nhận quy tắc bao gồm biên thời gian.
6. Lưu truy vấn, filter/kỳ, kết quả nguồn, kết quả dashboard, thời điểm chạy và người thực hiện.
7. Kiểm tra hóa đơn Void bị tính, Returns chưa trừ, Discounts bị bỏ sót, duplicate do join, filter kỳ và bản ghi điều chỉnh.
8. Thường là lỗi Medium nếu không gây hiểu nhầm đơn vị nghiêm trọng; sửa trước bàn giao hoặc chỉ phát hành có điều kiện khi người có thẩm quyền chấp thuận và người dùng không bị hiểu sai.
9. Report ID, KPI/version, phạm vi, thời gian UAT, kết quả test, lỗi còn mở, quyết định, Metric Owner, Data Owner, Approver, thời điểm và bằng chứng.
10. Ghi yêu cầu, phân tích tác động, phê duyệt định nghĩa mới, tăng version, cập nhật tài liệu, bổ sung test, chạy hồi quy, sign-off và công bố ngày hiệu lực.

## 13. Checklist trước khi công bố báo cáo

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| **Định nghĩa KPI** | Có công thức, grain, đơn vị, kỳ, phạm vi, loại trừ và chủ sở hữu. |
| **Phiên bản** | KPI và đặc tả báo cáo có version/ngày hiệu lực. |
| **Vai trò** | Metric Owner, Data Owner, BI Owner, UAT Tester và Approver được xác định. |
| **Tiêu chí** | Mỗi yêu cầu có kết quả mong đợi và tolerance được duyệt trước. |
| **Bộ dữ liệu đối chứng** | Có nguồn, phạm vi, phép tính độc lập và người xác nhận. |
| **UAT** | Có test thường, test biên, test filter và test quyền. |
| **Đối soát** | Khớp ở cấp bản ghi, nhóm, kỳ và KPI. |
| **Lỗi** | Critical/High được đóng hoặc có quyết định ngoại lệ hợp lệ. |
| **Bằng chứng** | Có test log, truy vấn, ảnh hoặc kết quả nguồn kèm thời điểm. |
| **Sign-off** | Metric Owner xác nhận nghiệp vụ; người có thẩm quyền duyệt phát hành. |
| **Giới hạn** | Các giới hạn và điều kiện chấp nhận được ghi rõ. |
| **Thay đổi** | Có quy trình versioning, restatement và regression test. |
| **Bàn giao** | Có hướng dẫn sử dụng, người hỗ trợ và lịch cập nhật. |

**Ghi nhớ:** Báo cáo chỉ sẵn sàng cho quyết định khi KPI có định nghĩa được phê duyệt, kết quả được đối chiếu bằng bộ dữ liệu độc lập, người dùng đã kiểm thử các tình huống quan trọng và chủ sở hữu chỉ số xác nhận bằng chứng. Tách trạng thái Accepted khỏi Released, ghi rõ lỗi còn mở và không thay đổi định nghĩa hoặc tolerance sau kiểm thử nếu chưa có phê duyệt và dấu vết phiên bản.
