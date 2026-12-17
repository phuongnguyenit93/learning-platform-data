# Hiển thị đơn vị, kỳ dữ liệu, nguồn và thời điểm cập nhật

Một dashboard Business Intelligence (BI) có thể hiển thị **242** trên thẻ KPI, nhưng người quản lý vẫn chưa biết đó là **242 VND, 242 triệu VND hay 242 đơn hàng**. Nếu biểu đồ ghi “Tháng 11” mà không có năm hoặc không nói đã chốt dữ liệu chưa, hai người có thể đưa ra hai kết luận khác nhau. Một báo cáo vừa mở lúc 08:00 cũng **không đồng nghĩa** số liệu bên trong đã được cập nhật đến 08:00.

Vì vậy, thiết kế báo cáo phục vụ quyết định kinh doanh cần hiển thị nhất quán bốn thông tin:

1. **Đơn vị và định nghĩa chỉ số:** con số đang đo điều gì, tiền tệ và thang hiển thị nào?
2. **Kỳ dữ liệu:** số liệu thuộc khoảng thời gian nghiệp vụ nào, ở múi giờ nào, đã hoàn chỉnh hay chưa?
3. **Nguồn dữ liệu:** hệ thống và lớp dữ liệu nào cung cấp con số, dùng định nghĩa đã được phê duyệt nào?
4. **Thời điểm cập nhật:** dữ liệu nguồn đã bao phủ đến đâu, lần làm mới mô hình khi nào và phiên bản báo cáo được công bố lúc nào?

Bài này thuộc chương **Thiết kế báo cáo** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn bố trí metadata trên bảng tính, báo cáo và dashboard bằng **Excel, Power BI, Tableau hoặc Looker**, kèm một tình huống D+1, mẫu đặc tả, cách kiểm tra và bài tập tự đối chiếu.

## 1. Bốn câu hỏi người đọc cần trả lời trong vài giây

Khi nhìn một số trên báo cáo, người đọc cần trả lời được:

| Câu hỏi | Thông tin bắt buộc | Ví dụ nhãn tốt |
|---|---|---|
| **Bao nhiêu và tính theo gì?** | Tên KPI, đơn vị và cách hiển thị | Doanh thu thuần: **242,0 triệu VND** |
| **Của giai đoạn nào?** | Khoảng thời gian, múi giờ, trạng thái chốt kỳ | Ngày kinh doanh **05/11/2026 · Asia/Ho_Chi_Minh · Đã chốt** |
| **Lấy từ đâu?** | Nguồn có thẩm quyền và mô hình báo cáo | POS bán/hoàn → data mart doanh thu |
| **Mới đến mức nào?** | Mốc bao phủ, thời điểm refresh và công bố | Bao phủ hết **05/11/2026**; mô hình làm mới **07:30 ngày 06/11/2026 (UTC+07)** |

**Các thông tin không có cùng vai trò.** Đơn vị và kỳ giúp đọc đúng giá trị; nguồn và thời điểm giúp đánh giá độ tin cậy, khả năng đối soát và xem số liệu có đủ mới cho quyết định hay không.

Một KPI với đơn vị đúng nhưng **sai kỳ** vẫn có thể dẫn đến quyết định sai. Một báo cáo có dòng “Cập nhật lúc 07:30” nhưng không ghi **dữ liệu bao phủ đến ngày nào** cũng chưa đủ để kết luận số liệu đã hoàn chỉnh.

## 2. Thiết kế tên KPI và đơn vị đo

### 2.1. Tên chỉ số phải đủ nghĩa nghiệp vụ

Tránh đặt tên chung chung như **Doanh thu**, **Sản lượng**, **Tỷ lệ** khi có nhiều cách tính.

| Nhãn dễ hiểu nhầm | Nhãn rõ nghĩa hơn |
|---|---|
| Doanh thu | Giá trị bán sau chiết khấu, chưa trừ hoàn (VND) |
| Doanh thu ròng | Giá trị bán trừ tiền hoàn theo ngày phát sinh sự kiện (VND) |
| Số đơn | Số đơn bán đã thanh toán, đếm mã đơn duy nhất |
| Tỷ lệ hoàn | Giá trị hoàn / giá trị bán sau chiết khấu (%) |
| Khách hàng | Số khách đã mua, đếm khách duy nhất trong kỳ |
| Tồn kho | Số lượng tồn khả dụng tại mốc chụp được xác nhận (chiếc) |

**Tên ngắn trên thẻ KPI** có thể đi cùng mô tả dài trong tooltip hoặc bảng từ điển chỉ số. Nhưng tên ngắn không được tạo ra một ý nghĩa khác với công thức chính thức.

Ví dụ, “Doanh thu thuần” trong hệ thống kế toán có thể có định nghĩa khác với “giá trị bán sau hoàn” của dashboard vận hành. Khi chưa xác nhận quy tắc nghiệp vụ, nên dùng tên sát công thức và ghi rõ phạm vi.

### 2.2. Tiền tệ và thang hiển thị

Cùng giá trị gốc **242.000.000 VND** có thể trình bày:

| Hiển thị | Đơn vị được ghi | Ý nghĩa |
|---|---|---|
| **242.000.000 VND** | VND | Giá trị nguyên |
| **242,0 triệu VND** | Triệu VND | Chia giá trị gốc cho 1.000.000 |
| **0,242 tỷ VND** | Tỷ VND | Chia giá trị gốc cho 1.000.000.000 |

Không được hiển thị **242,0** mà chỉ ghi **VND**, bởi giá trị đó đã được chia theo triệu. Có thể đặt đơn vị ngay trong tiêu đề biểu đồ như **“Doanh thu thuần (triệu VND)”**, hoặc dùng đơn vị ngắn trong thẻ với ghi chú rõ ràng.

**Tiền tệ khác thang số.** “triệu VND” vẫn là VND, chỉ khác hệ số hiển thị. Nếu dữ liệu gồm VND, USD hoặc các đồng tiền khác, phải quy định **tiền gốc, tiền đã chuyển đổi, tỷ giá và thời điểm tỷ giá**; không SUM trực tiếp nhiều loại tiền rồi đặt nhãn VND.

### 2.3. Định dạng số nhất quán

Trong ngữ cảnh tiếng Việt có thể dùng:

- **242.000.000 VND** cho giá trị nguyên.
- **242,0 triệu VND** cho số ở thang triệu.
- **10,0%** cho tỷ lệ (khi đã thống nhất một chữ số thập phân).
- **1.250 đơn** cho số lượng đơn.
- **−8,0 triệu VND** cho giá trị âm hoặc biến động giảm, nếu có ý nghĩa nghiệp vụ.

Quy tắc trình bày phải nhất quán giữa các thẻ, biểu đồ, bảng và file xuất. Một báo cáo có trục Y ghi **“triệu VND”** nhưng tooltip hiển thị giá trị chưa chia cần giải thích đơn vị từng nơi; tốt nhất để tooltip hiển thị cùng chuẩn và chỉ thêm số gốc khi cần.

**Làm tròn là để hiển thị, không phải biến đổi dữ liệu tính toán.** Ví dụ hai nhóm có 120,45 và 121,55 triệu VND; tổng thực là 242,00 triệu, dù từng nhóm có thể được hiển thị 120,5 và 121,6 nếu làm tròn một chữ số. Không tính KPI bằng cách cộng lại các số đã làm tròn trên màn hình.

### 2.4. Tỷ lệ phần trăm và điểm phần trăm

Tỷ lệ phần trăm không phải số tiền, cũng không phải “lần tăng” tự động.

Giả sử tỷ lệ hoàn từ **8%** lên **10%**:

- Chênh lệch **tuyệt đối của tỷ lệ** là **+2 điểm phần trăm**.
- Mức tăng **tương đối của tỷ lệ** là (10 − 8)/8 = **+25%**.

Viết **“tăng 2%”** không đủ rõ trong ví dụ này; nên ghi “**tăng 2 điểm phần trăm**” khi nói chênh lệch của hai tỷ lệ. Trên dashboard, phần trăm tăng trưởng KPI và tỷ lệ hoàn cần đặt tên/đơn vị riêng.

## 3. Hiển thị kỳ dữ liệu: khoảng, grain và trạng thái

### 3.1. Kỳ báo cáo là kỳ nghiệp vụ, không phải ngày nhận dữ liệu

Một giao dịch có thể phát sinh lúc 23:50 ngày 05/11, được nguồn xác nhận hoặc gửi sang kho vào 01:20 ngày 06/11. Nếu KPI dùng **ngày thanh toán theo giờ Việt Nam**, giao dịch thuộc **05/11**, dù pipeline nhận nó vào **06/11**.

Cần phân biệt:

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Event time** | Thanh toán lúc 05/11/2026 23:50 UTC+07 | Thời điểm nghiệp vụ xảy ra |
| **Business date** | 05/11/2026 | Ngày dùng để nhóm KPI |
| **Ingest time** | Nhận bản ghi 06/11/2026 01:20 UTC+07 | Thời gian nhận vào pipeline |
| **Report period** | 05/11/2026 | Giai đoạn được trình bày trên dashboard |
| **Publish time** | 06/11/2026 07:45 UTC+07 | Thời gian bản báo cáo được công bố |

Không đặt nhãn KPI bằng **ngày ingest** nếu định nghĩa KPI dựa trên business date. Ngày nhận muộn có thể làm điều chỉnh kỳ trước; báo cáo phải mô tả cơ chế điều chỉnh.

### 3.2. Ghi khoảng ngày rõ ràng

Ví dụ báo cáo ngày **05/11/2026**:

- Khoảng nghiệp vụ: **từ 00:00 ngày 05/11 đến trước 00:00 ngày 06/11 (UTC+07)**.
- Nếu dữ liệu đã chốt đủ khoảng đó, nhãn người dùng có thể rút gọn thành **“Ngày 05/11/2026 · Đã chốt”**.
- Trong dữ liệu và kiểm thử nên giữ **period_start = 2026-11-05** và **period_end_exclusive = 2026-11-06**.

Khoảng **[đầu kỳ, đầu kỳ sau)** tránh việc giả định mọi timestamp đều có độ chính xác đến giây. Khi báo cáo theo tuần hoặc tháng, ghi đủ **năm**, ví dụ **“01–30/11/2026”**, không chỉ ghi “Tháng 11”.

### 3.3. Phân biệt kỳ đã chốt và kỳ đang chạy

Nhãn gợi ý:

| Trạng thái | Khi nên dùng | Ví dụ hiển thị |
|---|---|---|
| **Đã chốt** | Nguồn đã xác nhận đủ kỳ theo quy trình và kiểm tra chất lượng đạt | 05/11/2026 · Đã chốt |
| **Tạm tính / Sơ bộ** | Kỳ chưa chốt, một số nguồn hoặc sửa đổi còn đang chờ | 01–15/11/2026 · Tạm tính |
| **Dữ liệu một phần** | Chỉ có một số cửa hàng/kênh hoặc khoảng ngày | Tháng 11/2026 · Thiếu dữ liệu CH03 |
| **Chưa xác minh** | Pipeline có dữ liệu nhưng chưa qua đối soát bắt buộc | Không dùng như số chính thức |
| **Đã điều chỉnh** | Kỳ cũ được phát hành lại sau backfill hoặc thay đổi được duyệt | 05/11/2026 · Bản điều chỉnh v1.1 |

Một kỳ trong quá khứ **không tự động trở thành “Đã chốt”** vì ngày đó đã trôi qua. Số liệu có thể tiếp tục thay đổi do hàng hoàn, giao dịch đến muộn hoặc sửa lỗi; quy trình nghiệp vụ phải quyết định cách chốt và phát hành lại.

### 3.4. Cảnh báo so sánh hai kỳ không tương đương

Nếu người dùng chọn **01–15/12** nhưng KPI tăng trưởng dùng **cả tháng 11**, cần ghi rõ sự khác biệt và tránh gọi đó là “MoM tháng 12” tiêu chuẩn. Có thể so cùng số ngày đầu kỳ, dùng tốc độ bình quân theo ngày hoạt động hoặc chờ kỳ đủ dữ liệu.

Khi chuyển từ ngày sang tuần, tháng hoặc quý, cần xác định trục thời gian và **grain của chỉ số**. Doanh thu cộng được theo ngày nếu các sự kiện không trùng; số khách duy nhất và tỷ lệ chuyển đổi phải **tính lại ở cấp kỳ mới**, không SUM các số đã distinct hoặc phần trăm của những ngày riêng lẻ.

## 4. Múi giờ và định dạng thời điểm cập nhật

### 4.1. Luôn ghi múi giờ khi hiển thị giờ

Các nhãn sau đều có rủi ro:

- “Cập nhật: 07:30” — không biết là ngày nào.
- “Cập nhật 06/11” — không biết giờ nào.
- “Updated 00:30” — không rõ UTC hay giờ Việt Nam.

Nhãn rõ:

**“Mô hình làm mới: 07:30, 06/11/2026 (UTC+07; Asia/Ho_Chi_Minh)”**.

Ngày 06/11/2026 lúc **07:30 tại Việt Nam** tương đương **00:30 UTC cùng ngày**. Khi hệ thống lưu UTC, lớp hiển thị phải chuyển chính xác theo múi giờ báo cáo, không dùng ngầm múi giờ của server hoặc máy người xem.

Để tránh nhập nhằng dạng ngày quốc tế, nếu đối tượng dùng nhiều ngôn ngữ có thể ghi **“06 Nov 2026, 07:30 ICT (UTC+07)”**; trong báo cáo tiếng Việt có thể dùng **“07:30 ngày 06/11/2026 (UTC+07)”**. Không hiển thị 06/11/2026 theo quy ước MM/DD khi người đọc đang hiểu DD/MM.

### 4.2. Phân biệt năm loại thời điểm

| Loại thời điểm | Ý nghĩa | Vì sao không thay thế được loại khác? |
|---|---|---|
| **source_event_at** | Lúc giao dịch hoặc sự kiện nghiệp vụ xảy ra | Giao dịch mới nhất không bảo đảm mọi giao dịch cũ hơn đã đến |
| **source_covered_through / watermark đã xác minh** | Mốc cuối phạm vi dữ liệu nguồn đã được xác nhận đầy đủ theo quy tắc | Dùng để đánh giá **độ mới và độ đủ** |
| **pipeline_completed_at** | Lúc nạp/chuẩn hóa/đối soát của một lượt chạy hoàn tất | Một job thành công có thể xử lý dữ liệu nguồn cũ |
| **model_refreshed_at** | Lúc mô hình semantic, extract hoặc bảng phục vụ hoàn tất làm mới | Là thời điểm cập nhật mô hình, không nhất thiết là mốc nguồn |
| **report_published_at** | Lúc phiên bản báo cáo được công bố cho người dùng | Dashboard có thể được xuất bản sau refresh hoặc chậm hơn |
| **viewed_at** (bổ sung khi cần) | Lúc người xem mở trang | Không chứng minh dữ liệu đã mới tại lúc mở |

Có thể có thêm **source_snapshot_at**, **ingested_at** và **quality_checked_at** tùy kiến trúc. Điều cốt lõi là đặt tên chính xác, không dùng một trường chung **last_updated** cho mọi loại thời điểm.

**MAX(event_time)** không phải lúc nào cũng là watermark đã xác minh. Nếu một giao dịch lúc 23:59 đã đến nhưng giao dịch lúc 22:00 còn thiếu, MAX(event_time) vẫn rất mới trong khi dữ liệu chưa đủ.

### 4.3. Không dùng giờ mở trang làm “giờ cập nhật dữ liệu”

Ví dụ khi người dùng mở dashboard lúc **09:00 ngày 06/11**, có thể có:

- POS chốt dữ liệu ngày 05/11 lúc 01:30.
- Pipeline kiểm tra xong lúc 04:00.
- Mô hình Power BI hoặc extract hoàn tất refresh lúc 07:30.
- Báo cáo được công bố lúc 07:45.
- Người dùng mở trang lúc 09:00.

Gắn nhãn **“Cập nhật dữ liệu: 09:00”** chỉ vì vừa mở trang là sai. Nên lấy thời điểm refresh hoặc publish từ **metadata của lượt chạy thực tế đã hoàn tất**, có thể hiển thị thêm watermark nguồn.

## 5. Nguồn dữ liệu: ghi tên dễ hiểu và truy vết được

Một nhãn nguồn tốt có hai cấp:

- **Cấp người dùng:** nguồn nghiệp vụ dễ hiểu, ví dụ **“POS bán hàng và hoàn tiền; danh mục cửa hàng”**.
- **Cấp kỹ thuật/kiểm toán:** hệ thống nguồn, bảng/endpoint/tệp, lớp data mart, pipeline/phiên bản, người sở hữu và đường dẫn từ chỉ số tới nguồn.

Ví dụ:

~~~text
Nguồn nghiệp vụ:
  POS — dòng bán đã thanh toán, giao dịch hoàn theo ngày phát sinh

Lớp tích hợp:
  raw_pos_sales + raw_pos_returns
    -> stg_sales_event
    -> fact_sales_event trong data mart doanh thu

Chỉ số:
  Giá trị bán sau chiết khấu - giá trị hoàn
  theo ngày nghiệp vụ Asia/Ho_Chi_Minh

Đầu ra:
  Dashboard doanh thu theo cửa hàng, phát hành D+1
~~~

Sơ đồ trên minh họa **lineage** chứ không phải yêu cầu đặt tên bắt buộc. Không nên chỉ ghi **“Nguồn: Power BI”** khi Power BI là công cụ trình bày, còn dữ liệu gốc là POS. Tương tự, chỉ ghi “SQL” hoặc “Excel” không giải thích **dữ liệu bắt nguồn từ hệ thống nào**.

### Những thông tin nên lưu cho từng nguồn

| Thuộc tính | Ví dụ giá trị |
|---|---|
| source_system | POS |
| source_dataset | sales_line, return_line |
| business_owner | Bộ phận kinh doanh/bán hàng |
| technical_owner | Đội tích hợp dữ liệu |
| report_dataset | fact_sales_event |
| metric_definition_version | sales_net_v1.0 |
| source_scope | Cửa hàng CH01–CH03, đơn hợp lệ, VND |
| data_coverage | Đã xác nhận dữ liệu hết ngày 05/11/2026 |
| quality_status | PASS |
| pipeline_run_id | RUN-20261106-01 |
| report_release_version | v1.0 |

Trên trang chính không cần phơi toàn bộ khóa kỹ thuật, nhưng phải có cách mở **“Thông tin dữ liệu”** hoặc phần chú thích để người dùng kiểm chứng và đội vận hành truy vết.

### Nguồn có thẩm quyền và bản sao báo cáo

Nếu data mart được tạo từ POS, việc POS và mart cho ra cùng tổng **chưa phải hai bằng chứng độc lập**; đây là một nguồn gốc và một bản sao đã biến đổi. Nhãn nguồn nên ghi rõ **POS → mart**, không coi các bản sao là những hệ thống độc lập để suy ra chất lượng cao hơn.

Khi có hai hệ thống cùng chứa trường **doanh thu**, cần chốt nguồn có thẩm quyền và sự khác biệt về phạm vi. Không ghép số kế toán với số POS chỉ vì cùng tên “Doanh thu”.

## 6. Ví dụ xuyên suốt: báo cáo D+1 cho ba cửa hàng

Tình huống **giả định**: doanh nghiệp bán lẻ cần cung cấp **báo cáo doanh thu thuần ngày 05/11/2026** trước **08:00 ngày 06/11/2026**, múi giờ Việt Nam.

Quy tắc được thống nhất:

- **Giá trị bán sau chiết khấu**: tổng dòng bán đã thanh toán, chưa gồm thuế/phí giao hàng.
- **Giá trị hoàn**: tổng số tiền hoàn được xác nhận, phân theo **ngày sự kiện hoàn**, không tự điều chỉnh về ngày bán gốc.
- **Giá trị bán ròng sau hoàn**: giá trị bán sau chiết khấu trừ giá trị hoàn **của cùng ngày nghiệp vụ**.
- Các giao dịch hợp lệ đều theo VND; bảng minh họa hiển thị **triệu VND**.
- Chỉ số ngày 05/11 đã được xác nhận qua các kiểm tra khóa, tổng tiền và độ đầy đủ tại lúc công bố; đây là **chốt theo quy trình giả định** và có cơ chế phát hành bản điều chỉnh khi dữ liệu đến muộn.

### 6.1. Số liệu của ngày 05/11/2026

| Cửa hàng | Bán sau chiết khấu (triệu VND) | Hoàn (triệu VND) | Ròng sau hoàn (triệu VND) |
|---|---:|---:|---:|
| CH01 | 125,0 | 5,0 | 120,0 |
| CH02 | 75,0 | 0,0 | 75,0 |
| CH03 | 50,0 | 3,0 | 47,0 |
| **Tổng** | **250,0** | **8,0** | **242,0** |

Kiểm tra:

- Tổng bán sau chiết khấu: **125 + 75 + 50 = 250 triệu VND**.
- Tổng tiền hoàn: **5 + 0 + 3 = 8 triệu VND**.
- Tổng ròng: **250 − 8 = 242 triệu VND**.
- Tổng theo cửa hàng: **120 + 75 + 47 = 242 triệu VND**.

Giả sử **ngày 04/11/2026** có giá trị bán ròng sau hoàn **220 triệu VND** theo **cùng quy tắc và phạm vi**. Chênh lệch so ngày trước là **+22 triệu VND**, tương ứng **+10,0%** vì (242 − 220)/220 × 100% = 10,0%.

Đây là số **theo ngày**, không phải tổng tháng; không được đặt nhãn “tháng 11” trên thẻ 242,0 hoặc nói **tăng 10% MoM** khi đang so hai ngày.

### 6.2. Nhật ký nguồn và mốc công bố

| Mốc giờ (UTC+07) | Hoạt động | Ý nghĩa đối với báo cáo |
|---|---|---|
| **01:30, 06/11** | POS xác nhận đủ dữ liệu bán cho ngày 05/11 | Phạm vi bán của ngày D đủ để xử lý |
| **02:00, 06/11** | POS xác nhận đủ dữ liệu hoàn cho ngày 05/11 | Phạm vi hoàn của ngày D đủ theo quy trình |
| **04:00, 06/11** | Data mart đã nạp và đối soát đạt | Có thể dùng làm nguồn KPI đã kiểm tra |
| **07:30, 06/11** | Mô hình báo cáo hoàn tất refresh | Bản mô hình đã chứa dữ liệu được duyệt |
| **07:45, 06/11** | Báo cáo phiên bản v1.0 được công bố | Người dùng có thể truy cập bản chính thức |
| **08:00, 06/11** | Hạn cung cấp | Báo cáo cần sẵn sàng trước thời điểm này |

Đây là **lịch minh họa**, không phải cam kết của một công cụ hay doanh nghiệp thực.

Mốc bao phủ của các fact bán và hoàn theo **khoảng ngày** là:

~~~text
report_period_start       = 2026-11-05 00:00:00 +07:00
report_period_end_excl    = 2026-11-06 00:00:00 +07:00
source_coverage_confirmed = true
source_covered_through    = hết ngày kinh doanh 05/11/2026
model_refreshed_at        = 2026-11-06 07:30:00 +07:00
report_published_at       = 2026-11-06 07:45:00 +07:00
report_due_at             = 2026-11-06 08:00:00 +07:00
quality_status            = PASS
report_release_version    = v1.0
~~~

Trong lưu trữ kỹ thuật có thể dùng thời điểm **kết thúc loại trừ** thay cho cụm chữ “hết ngày” để tránh giới hạn độ chính xác timestamp. Khi nguồn chỉ chứng nhận đến **20:00 ngày 05/11**, không được dùng cùng nhãn “Đã chốt hết ngày” dù mô hình làm mới lúc 07:30 ngày hôm sau.

### 6.3. Thiết kế nhãn hiển thị trên dashboard

Một cách trình bày cô đọng:

~~~text
BÁO CÁO DOANH THU CỬA HÀNG

Ngày kinh doanh: 05/11/2026    [Đã chốt · PASS]
Múi giờ: Asia/Ho_Chi_Minh (UTC+07)

DOANH THU THUẦN: 242,0 triệu VND
So với 04/11/2026: +22,0 triệu VND (+10,0%)

Nguồn: POS (bán và hoàn) → Data mart doanh thu
Dữ liệu bao phủ: hết ngày 05/11/2026
Mô hình làm mới: 07:30, 06/11/2026 (UTC+07)
Bản báo cáo: v1.0 · Công bố 07:45, 06/11/2026

[Thông tin KPI và nguồn chi tiết]
~~~

Đây chỉ là **phác thảo nội dung giao diện**, không áp đặt bố cục cố định. Với báo cáo có diện tích nhỏ, có thể giữ các thông tin quan trọng ở hàng đầu và phần còn lại trong chú thích hoặc bảng thông tin dễ truy cập.

### 6.4. Nếu phát hiện thêm giao dịch hoàn đến muộn

Giả sử sau khi bản v1.0 công bố, có thêm **2,0 triệu VND hoàn thuộc ngày sự kiện 05/11** được nguồn xác minh vào **09:20 ngày 06/11**, tức đến sau hạn 08:00.

Khi được duyệt điều chỉnh:

- Giá trị bán không đổi: **250,0 triệu VND**.
- Giá trị hoàn điều chỉnh: **8,0 + 2,0 = 10,0 triệu VND**.
- Giá trị ròng điều chỉnh: **250,0 − 10,0 = 240,0 triệu VND**.
- Chênh lệch so với bản v1.0: **−2,0 triệu VND**.
- Nếu so với ngày 04/11 vẫn là 220 triệu theo cùng phạm vi, biến động mới là (240 − 220)/220 ≈ **+9,09%**.

Dashboard không nên âm thầm giữ nhãn **v1.0** nhưng thay số 242,0 thành 240,0. Cần ghi **bản điều chỉnh v1.1**, mốc cập nhật thực tế, lý do và phạm vi ảnh hưởng; việc có điều chỉnh hay không phụ thuộc chính sách chốt kỳ và phê duyệt nghiệp vụ.

Điểm quan trọng: **thời điểm mới nhận hoàn không tự thay đổi ngày nghiệp vụ** của giao dịch hoàn. Nếu tổ chức dùng một chính sách hoàn khác, cần cập nhật định nghĩa KPI và các nhãn tương ứng.

## 7. Thể hiện metadata nhiều nguồn trên cùng một trang

Một dashboard có thể kết hợp:

- Doanh thu từ **POS**.
- Tồn kho từ **ERP hoặc file snapshot**.
- Phân khúc khách từ **CRM API**.
- Ngân sách từ **tệp kế hoạch**.

Các nguồn này thường có **lịch sẵn sàng và mốc bao phủ khác nhau**.

| KPI | Nguồn | Kỳ/phạm vi | Trạng thái cập nhật ví dụ |
|---|---|---|---|
| Doanh thu thuần | POS → data mart | Ngày 05/11, chốt | Bao phủ đủ ngày 05/11 |
| Tồn kho khả dụng | ERP snapshot | Tại 06:00 ngày 06/11 | Snapshot 06:00, không phải tồn cuối 05/11 |
| Phân khúc khách | CRM API | Thuộc tính hiện tại | Đồng bộ 05:30 ngày 06/11; chưa chắc có lịch sử phân khúc tại ngày bán |
| Ngân sách | Tệp kế hoạch | Tháng 11/2026, bản phê duyệt | Kế hoạch v2, phê duyệt 01/11 |

**Không dùng một dòng “Cập nhật 07:30” chung để che việc mỗi KPI có độ mới khác nhau**. Nên hiển thị thông tin cập nhật gần KPI hoặc cung cấp bảng “Nguồn và độ mới theo chỉ số”.

Khi tính KPI kết hợp nhiều nguồn, phải biết dữ liệu nào **thật sự là phụ thuộc bắt buộc**. Nếu chỉ số doanh thu thuần dùng POS bán và hoàn, mốc bao phủ đủ của cả hai luồng là điều kiện công bố; CRM cập nhật chậm không nhất thiết phải chặn doanh thu **nếu doanh thu không dùng CRM**. Ngược lại, một chỉ số **doanh thu theo phân khúc khách hiện tại** cần cả POS và CRM, kèm ghi rõ phân khúc “hiện tại” không phải “tại lúc mua”.

### Cách ghi nguồn khi chỉ số là phép kết hợp

Nhãn tốt:

**“Doanh thu theo phân khúc hiện hành: POS đã chốt đến 05/11; phân khúc CRM đồng bộ 06/11 05:30; phân khúc áp dụng theo trạng thái hiện tại, không đại diện lịch sử tại ngày bán.”**

Nhãn này giúp người đọc hiểu **hai trục thời gian khác nhau**. Chỉ ghi “Nguồn: POS + CRM; refresh 07:30” không đủ để kết luận phân khúc đã đúng theo lịch sử.

## 8. Phân cấp thông tin trên màn hình

Không cần đưa toàn bộ nhật ký pipeline lên đầu mỗi dashboard. Có thể chia metadata thành ba lớp.

### 8.1. Lớp 1 — Luôn nhìn thấy

Đặt gần tiêu đề và KPI chính:

- **Kỳ báo cáo và trạng thái**: 05/11/2026 · Đã chốt.
- **Đơn vị của chỉ số**: triệu VND, đơn, chiếc, %.
- **Mốc nguồn đã bao phủ**: hết 05/11/2026.
- **Thời điểm cập nhật quan trọng**: mô hình làm mới 07:30 ngày 06/11 (UTC+07).

Nếu nguồn có cảnh báo chất lượng, ghi rõ **“Sơ bộ”**, **“Thiếu dữ liệu”** hoặc **“Chưa xác minh”** ở nơi người đọc không thể bỏ qua. Trạng thái lỗi quan trọng hơn màu sắc trang trí.

### 8.2. Lớp 2 — Mở khi cần giải thích

Một vùng **Thông tin dữ liệu** có thể chứa:

- Công thức KPI và điều kiện loại trừ.
- Phạm vi cửa hàng, sản phẩm, đơn và tiền tệ.
- Nguồn nghiệp vụ và data mart.
- Thời điểm nạp, đối soát, refresh, publish.
- Phiên bản định nghĩa chỉ số và phiên bản báo cáo.
- Trạng thái nguồn khác nhau trong dashboard.
- Liên hệ chủ nghiệp vụ/người phụ trách chất lượng.

### 8.3. Lớp 3 — Nhật ký chuyên sâu cho đội vận hành

Lưu trong metadata/catalog hoặc khu vực vận hành có quyền phù hợp:

- Pipeline run ID, lỗi và mã kiểm tra.
- Danh sách bảng nguồn, tệp/endpoint, schema version.
- Watermark, checkpoint, số dòng, tổng kiểm soát, mức ngoại lệ.
- Thay đổi mapping, chỉnh sửa kỳ cũ, phiên bản semantic model.
- Người phê duyệt phát hành, thời gian và kết quả đối soát.

Không nên hiển thị thông tin kỹ thuật nhạy cảm như token API, mật khẩu hoặc đường dẫn có quyền truy cập riêng trong tooltip công khai. **Có thể truy vết** không đồng nghĩa với **phơi mọi thông tin hệ thống** cho mọi người dùng.

## 9. Cách bố trí trên desktop, di động và bản xuất

### 9.1. Nguyên tắc thiết kế trực quan

- Đặt **đơn vị ngay sát con số**, không tách đơn vị sang một góc xa của trang.
- Với biểu đồ nhiều chỉ số có đơn vị khác nhau, ưu tiên **biểu đồ riêng** hoặc giải thích trục rõ ràng. Tránh trục phụ làm người đọc hiểu sai tương quan nếu không cần.
- Khi hiển thị thời gian, dùng **cùng một quy ước ngày và múi giờ** trên mọi trang.
- Thứ tự thông tin ưu tiên: **KPI → kỳ → đơn vị → trạng thái chất lượng → nguồn/độ mới**.
- Không dùng **chỉ màu đỏ/xanh** để biểu thị thiếu dữ liệu hoặc đạt kiểm tra; kèm **từ ngữ và biểu tượng có nhãn** để hỗ trợ người khó phân biệt màu.
- Với tooltip, nên có văn bản rõ nghĩa và hoạt động trên thiết bị cảm ứng; thông tin bắt buộc không được ẩn hoàn toàn trong thao tác hover.
- Dùng khoảng trắng, độ tương phản và chữ đủ lớn; hạn chế dòng chú thích dài chen vào biểu đồ chính.

### 9.2. Desktop và di động

Trên desktop, có thể dùng dải metadata một hàng ở đầu trang: kỳ, trạng thái, đơn vị, nguồn, thời điểm refresh. Trên di động, nên ưu tiên một tiêu đề có **kỳ + trạng thái**, KPI gắn đơn vị, và một dòng tóm tắt “Dữ liệu đến …”; phần chi tiết qua nút xem metadata.

Không rút gọn thành **“Updated 07:30”** nếu người dùng không thể biết ngày, múi giờ và nó là refresh hay sự kiện. Có thể rút gọn hợp lệ thành:

**“Đã chốt 05/11 · refresh 06/11 07:30 (UTC+07)”**

nhưng cần cách xem nguồn, công thức và mốc bao phủ đầy đủ.

### 9.3. File tải xuống, email và bản in

Thông tin metadata dễ bị mất khi người dùng:

- Chụp ảnh một biểu đồ và gửi qua chat.
- Tải CSV chỉ gồm giá trị.
- Sao chép một bảng sang Excel.
- In PDF một trang dashboard.
- Gửi email chứa KPI mà không kèm đường dẫn báo cáo.

Nên đưa **kỳ, đơn vị, trạng thái, nguồn, thời điểm cập nhật và phiên bản** vào header/footer, sheet “Thông tin báo cáo” hoặc metadata đi kèm file xuất. Với CSV, vì không có header trang hay định dạng trực quan, có thể cung cấp **tệp metadata đồng hành** hoặc cột/manifest của export theo quy trình; không thêm dòng mô tả tự do vào CSV nếu điều đó phá vỡ cấu trúc của hệ thống nhận.

Khi báo cáo có thông tin nhạy cảm, file xuất phải tuân theo phân quyền và chính sách chia sẻ, không chỉ vì màn hình đã có bộ lọc quyền mà mặc định mọi bản tải đều an toàn.

## 10. Tổ chức metadata ở lớp dữ liệu thay vì gõ tay

**Đơn vị, kỳ dữ liệu, nguồn và thời điểm cập nhật nên là các trường metadata được quản trị**, không phải dòng chữ gõ tay trong mỗi dashboard.

Ví dụ một bản ghi phát hành:

| Field | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| report_id | daily_store_sales | Báo cáo nào |
| release_version | v1.0 | Phiên bản công bố |
| period_start | 2026-11-05 | Ngày đầu bao gồm |
| period_end_exclusive | 2026-11-06 | Ngày kết thúc loại trừ |
| business_timezone | Asia/Ho_Chi_Minh | Quy tắc ngày nghiệp vụ |
| display_unit | million_vnd | Đơn vị hiển thị: triệu VND |
| metric_definition | net_sales_event_v1.0 | Định nghĩa chỉ số đã duyệt |
| source_description | POS bán và hoàn → mart | Nguồn dễ hiểu |
| coverage_verified | true | Mốc nguồn được xác minh đầy đủ |
| covered_through_date | 2026-11-05 | Ngày cuối đã bao phủ đầy đủ |
| quality_status | PASS | Kết quả nghiệm thu |
| model_refreshed_at_utc | 2026-11-06 00:30:00Z | Tương đương 07:30 UTC+07 |
| published_at_utc | 2026-11-06 00:45:00Z | Tương đương 07:45 UTC+07 |

**Các tên trường là thiết kế minh họa.** Trong thực tế, nếu một báo cáo có nhiều dataset, nên có bảng con chứa **mốc nguồn và tình trạng từng dataset**, không gộp mọi nguồn vào một covered_through_date không có ý nghĩa chung.

Một mô hình metadata tối thiểu:

~~~text
report_definition
  report_id
  business_owner
  metric_definition_version
  default_display_unit
  business_timezone

report_release
  report_id
  release_version
  period_start
  period_end_exclusive
  quality_status
  model_refreshed_at_utc
  published_at_utc
  is_current_release

report_release_source
  report_id
  release_version
  source_system
  source_dataset
  source_coverage_end_exclusive
  source_snapshot_at_utc
  quality_status
  pipeline_run_id
~~~

Thiết kế này giúp một phiên bản báo cáo dùng **nhiều nguồn** và lưu dấu từng nguồn. **is_current_release** phải được kiểm tra tính duy nhất trong phạm vi report_id + period theo chính sách, tránh hai phiên bản “hiện hành” cùng tồn tại.

### Truy vấn SQL mẫu lấy metadata bản công bố

~~~sql
SELECT
    report_id,
    release_version,
    period_start,
    period_end_exclusive,
    quality_status,
    model_refreshed_at_utc,
    published_at_utc
FROM report_release
WHERE report_id = 'daily_store_sales'
  AND period_start = DATE '2026-11-05'
  AND period_end_exclusive = DATE '2026-11-06'
  AND quality_status = 'PASS'
  AND is_current_release = TRUE;
~~~

Truy vấn giả định bảng phát hành có **đúng một phiên bản hiện hành đã được duyệt** cho kỳ. Nếu trả về **0 dòng hoặc nhiều hơn 1 dòng**, báo cáo không nên tự chọn đại một bản; đội dữ liệu cần điều tra hoặc áp dụng quy tắc chọn phiên bản rõ ràng. Cú pháp SQL có thể cần điều chỉnh theo kho dữ liệu.

### Tránh tự tạo “thời gian refresh” bằng hàm NOW()

Nếu mô hình dùng hàm lấy **thời điểm truy vấn/trình duyệt hiện tại** rồi ghi nhãn “Dữ liệu cập nhật lúc ...”, mỗi lần người dùng mở trang lại cho cảm giác dữ liệu vừa được cập nhật. Thời gian refresh phải đến từ **sự kiện pipeline/model làm mới đã hoàn thành**, được ghi và chuyển tới báo cáo như một giá trị dữ liệu có kiểm chứng.

Khi refresh thất bại, không được tự thay timestamp bằng thời gian thử lại. Nên giữ mốc **lần cập nhật thành công cuối** và hiển thị cảnh báo lỗi cùng độ trễ.

## 11. Áp dụng trên Excel, Power BI, Tableau và Looker

### 11.1. Excel và Power Query

- Dùng Power Query hoặc kết nối nguồn để nạp **bảng số liệu và bảng metadata phát hành** cùng kỳ/phiên bản, thay vì điền thủ công một ô “Lần cập nhật” rồi quên sửa.
- Đặt đơn vị trong tiêu đề PivotTable/biểu đồ, ví dụ **“Doanh thu thuần (triệu VND)”**; bảo đảm số trong Pivot đã được chia đúng hệ số.
- Tạo sheet nhỏ **“Thông tin báo cáo”** ghi KPI, nguồn, kỳ, trạng thái, mốc bao phủ, refresh/publish và người phụ trách.
- Nếu workbook dùng bản snapshot, ghi rõ đó là **bản sao tại thời điểm tải**, không đồng nhất giờ mở file với giờ cập nhật nguồn.
- Khi người dùng sửa các ô dữ liệu bằng tay, cần chính sách xác định liệu đây còn là **bản báo cáo chính thức** hay bản phân tích cá nhân.

### 11.2. Power BI

- Trình bày metadata bằng card, text hoặc visual phù hợp, lấy từ bảng **report_release** đã được nạp cùng dữ liệu báo cáo.
- Dùng định dạng measure cho VND/triệu VND, số đơn và phần trăm nhất quán; không chỉ đổi nhãn đơn vị khi measure vẫn đang trả số gốc.
- Với mô hình **Import**, lưu ý refresh dataset/semantic model mới là mốc làm mới; **thời gian tải lại trang trình duyệt** không chứng minh refresh đã chạy.
- Với **DirectQuery hoặc kết nối trực tiếp**, kết quả có thể phụ thuộc cache, lịch cập nhật nguồn và tầng semantic; vẫn cần metadata watermark nguồn.
- Nếu dashboard có nhiều nguồn, có thể tạo bảng trạng thái nguồn theo KPI hoặc tooltip chi tiết; không dùng một timestamp để nói thay tất cả.
- Khi dùng quyền theo hàng (RLS), phải bảo đảm người dùng hiểu **phạm vi dữ liệu họ được phép xem**, nhất là khi tổng toàn công ty bị giới hạn theo quyền.

### 11.3. Tableau

- Dùng tên field và tiêu đề rõ đơn vị; tooltip cần có kỳ và số liệu định dạng đúng.
- Phân biệt **live connection** với **extract**: thời điểm cập nhật extract không tự đồng nghĩa với thời điểm POS hoàn tất dữ liệu.
- Có thể xây trang/bảng **Data Info** từ bảng metadata hoặc chú thích nguồn đã được kiểm soát để hiển thị trạng thái chất lượng và các mốc.
- Khi dùng filter chọn ngày/khu vực, cập nhật **nhãn kỳ đang được hiển thị** theo lựa chọn người dùng, thay vì giữ header ngày cố định.
- Trong bản xuất hình/PDF, cần giữ chú thích kỳ, đơn vị và nguồn.

### 11.4. Looker

- Quản trị tên, mô tả và đơn vị chỉ số trong lớp semantic, thống nhất với danh mục KPI.
- Bổ sung thuộc tính hoặc thông tin về **kỳ báo cáo, ngày nguồn bao phủ và phiên bản** trong dashboard hoặc metadata phụ trợ.
- Không nhầm thời điểm **cache/PDT/aggregate** được cập nhật với mốc dữ liệu nguồn đã chốt.
- Khi nhiều dashboard dùng chung measure, việc đổi đơn vị hoặc định nghĩa chỉ số phải được kiểm soát tập trung để tránh các trang hiển thị khác nhau.
- Xác nhận các bộ lọc thời gian thực sự dùng cột business_date phù hợp, đặc biệt khi nguồn lưu UTC.

**Nguyên tắc chung:** công cụ trình bày không quyết định thay tổ chức về ý nghĩa nguồn, độ đủ của kỳ hay KPI. Những định nghĩa đó nên được xác nhận ở tầng dữ liệu và được trình bày rõ trên mọi công cụ.

## 12. Kiểm tra metadata và điều kiện phát hành

Bốn câu hỏi của bài cần trở thành **quy tắc nghiệm thu**, không chỉ là khuyến nghị thiết kế giao diện.

| Hạng mục | Phép kiểm tra | Điều kiện đạt |
|---|---|---|
| Đơn vị | Giá trị 242.000.000 VND hiển thị theo thang triệu đúng | **242,0 triệu VND**, không phải 242,0 VND |
| Tên KPI | Tooltip/công thức nhất quán với tiêu đề | Có quy tắc bán, hoàn, thuế/phí rõ |
| Kỳ | Bộ lọc ngày hiển thị đúng khoảng và múi giờ | 05/11/2026, UTC+07, đủ ngày |
| Trạng thái kỳ | Kỳ chỉ được gắn “Đã chốt” khi nguồn được duyệt | Không gắn chốt chỉ vì ngày đã qua |
| Nguồn | Có thể truy từ KPI tới dataset và hệ thống gốc | POS → data mart; người quản trị biết đường dẫn |
| Mốc bao phủ | Được xác nhận độc lập với MAX(event_time) | Đã xử lý đủ trước end_exclusive |
| Refresh | Timestamp lấy từ lượt làm mới thành công | Không dùng thời gian mở trang |
| Công bố | Có phiên bản và thời gian xuất bản | v1.0 và 07:45 06/11/2026 |
| Đối soát | Tổng theo cửa hàng và tổng KPI không lệch | 120 + 75 + 47 = 242 triệu VND |
| Quyền | Metadata công khai không lộ bí mật; số liệu đúng phạm vi quyền | Thỏa chính sách truy cập |
| Xuất dữ liệu | Kỳ, đơn vị và nguồn còn được tra cứu khi tải/in | Có header/footer hoặc metadata đi kèm |
| Dữ liệu đến muộn | Cập nhật có version, lý do và ảnh hưởng | v1.1 240,0 triệu thay cho v1.0 242,0 |

**Phép kiểm tra mốc bao phủ cần cụ thể:** pipeline phải xác nhận đủ dữ liệu nguồn theo hợp đồng (kỳ, số dòng/tổng kiểm soát, watermark được tin cậy, quy tắc sự kiện muộn), không chỉ nhìn ngày mới nhất trong bảng.

### Kiểm thử trải nghiệm người dùng

Cho một người chưa tham gia xây báo cáo xem ảnh chụp màn hình **không có lời giải thích miệng**. Yêu cầu họ trả lời:

1. Số 242,0 là **242 triệu VND**, một giá trị theo ngày, hay là số đơn?
2. Dữ liệu thuộc **05/11/2026** hay được ghi nhận đến sáng **06/11**?
3. KPI có bao gồm hoàn tiền không?
4. Số liệu gốc đến từ đâu, ai xác nhận?
5. Vì sao refresh 07:30 mà số liệu chỉ bao phủ hết 05/11?
6. Nếu số liệu đổi từ 242,0 thành 240,0, có biết lý do và phiên bản không?

Nếu họ không trả lời được từ giao diện hoặc phần thông tin có thể mở dễ dàng, thiết kế metadata còn thiếu.

## 13. Những sai lầm thường gặp

| Sai lầm | Tác động | Cách khắc phục |
|---|---|---|
| Ghi 242,0 nhưng không có đơn vị | Sai quy mô số tiền | Đặt nhãn “triệu VND” sát KPI |
| Chỉ ghi “Tháng 11” | Không rõ năm và kỳ đầy đủ | Ghi 01–30/11/2026, trạng thái |
| Dùng refresh time làm data coverage | Giao diện mới nhưng dữ liệu nguồn cũ | Hiển thị cả mốc bao phủ và refresh |
| Ghi “Nguồn: Power BI” | Không biết hệ thống gốc | Ghi POS/ERP/CRM → mart → báo cáo |
| Dùng giờ người dùng mở trang làm cập nhật | Tạo cảm giác dữ liệu luôn mới | Lấy timestamp từ lượt chạy thành công |
| Một timestamp chung cho dashboard đa nguồn | Che sự chậm trễ của một KPI | Metadata theo nguồn và phụ thuộc KPI |
| Làm tròn rồi cộng lại | Tổng trên màn hình có thể lệch | Tính trên dữ liệu gốc, làm tròn khi hiển thị |
| Kỳ đang chạy không có nhãn sơ bộ | Người dùng so với kỳ đủ và kết luận giảm | Gắn rõ trạng thái và mốc dữ liệu |
| Không ghi múi giờ | Sự kiện sát nửa đêm bị lệch ngày | Dùng business timezone thống nhất, hiển thị UTC offset |
| Nguồn cập nhật sau báo cáo nhưng số liệu không có version | Không giải thích được việc thay đổi lịch sử | Ghi release version và lý do điều chỉnh |
| Ẩn mọi thông tin trong tooltip hover | Người dùng di động/bản in mất thông tin | Hiển thị thông tin cốt lõi trên trang |
| Dùng chỉ màu để chỉ lỗi dữ liệu | Khó tiếp cận, dễ bỏ sót cảnh báo | Dùng chữ “Sơ bộ/Thiếu dữ liệu” kèm biểu tượng rõ |

## 14. Quy trình triển khai cho nhóm BI

### Bước 1 — Thu thập yêu cầu người đọc

Ghi rõ người ra quyết định cần xem **KPI nào, kỳ nào, đơn vị nào, tốc độ cập nhật bao nhiêu và mức độ chính thức ra sao**. Ví dụ một báo cáo D+1 phục vụ họp 08:00 cần ngày nghiệp vụ và trạng thái chốt rõ hơn một biểu đồ theo dõi tương tác trong ngày.

### Bước 2 — Chuẩn hóa định nghĩa ở danh mục KPI

Thống nhất tên ngắn, tên đầy đủ, công thức, phạm vi, cách xử lý hoàn, đơn vị, cách làm tròn, chiều phân tích và người phê duyệt. Đặc biệt phân biệt **giá trị bán sau chiết khấu** với **doanh thu thuần sau hoàn**.

### Bước 3 — Thiết kế hợp đồng metadata

Với từng nguồn và KPI, thống nhất **business date/timezone, period_start/end, coverage watermark đã xác minh, thời điểm refresh, publish, trạng thái chất lượng, phiên bản và lineage**. Nêu cách cập nhật khi có dữ liệu đến muộn.

### Bước 4 — Thiết kế biểu mẫu trực quan

Đưa thông tin cần xem ngay lên phần đầu; thông tin giải thích trong khu vực “Thông tin dữ liệu”; nhật ký kỹ thuật ở nơi phù hợp quyền truy cập. Chuẩn bị thiết kế cho desktop, di động và bản xuất.

### Bước 5 — Gắn metadata động với dữ liệu

Nguồn của metadata phải có phiên bản rõ; dashboard cùng kỳ được phát hành phải dùng **đúng bản dữ liệu và đúng bản metadata**. Không nối một thẻ KPI v1.0 với một dòng “Đã cập nhật” lấy từ lần chạy khác chưa được nghiệm thu.

### Bước 6 — Thử trạng thái bình thường và lỗi

Kiểm tra các tình huống: nguồn đúng hạn, nguồn chậm, refresh thất bại, kỳ thiếu dữ liệu, số tiền đổi sau chốt, bộ lọc chuyển kỳ, tải báo cáo, quyền của người dùng và nhiều nguồn có lịch cập nhật khác nhau.

### Bước 7 — Nghiệm thu và vận hành

Chủ nghiệp vụ kiểm tra đơn vị, định nghĩa và kỳ; đội dữ liệu xác nhận nguồn, watermark và phép đối soát; đội BI xác nhận cách hiển thị và xuất bản. Lưu biên bản nghiệm thu, chủ xử lý lỗi và quy trình công bố bản điều chỉnh.

## 15. Bài tập thực hành

### Bài 1 — Phát hiện nhãn không đủ nghĩa

Một thẻ KPI trên dashboard ghi:

~~~text
DOANH THU: 242,0
Cập nhật: 07:30
Nguồn: Power BI
Tháng 11
~~~

Hãy liệt kê **ít nhất sáu thông tin còn thiếu hoặc có thể gây hiểu nhầm**, rồi viết lại thẻ theo số liệu minh họa tại mục 6. Chỉ ghi thông tin được giả định hoặc đã biết; không tự phát minh mốc nguồn khác.

### Bài 2 — Đối soát số tiền và đơn vị

Trong ngày 05/11/2026, ba cửa hàng có số liệu như mục 6:

1. Tính tổng bán sau chiết khấu, tiền hoàn và giá trị ròng theo **triệu VND**.
2. Chuyển tổng ròng sang **VND** và **tỷ VND**.
3. So với giá trị ròng 220 triệu VND ngày 04/11, tính chênh tuyệt đối và tăng trưởng ngày.
4. Giải thích vì sao nhãn “242,0 VND” và “242 tỷ VND” đều sai.

### Bài 3 — Phân biệt các đồng hồ thời gian

POS xác nhận đủ kỳ lúc 01:30 và 02:00, pipeline đối soát lúc 04:00, mô hình refresh lúc 07:30, báo cáo công bố 07:45, người dùng mở lúc 09:00 ngày 06/11/2026.

Hãy trả lời:

1. Báo cáo này thuộc ngày nghiệp vụ nào?
2. Thời điểm **07:30** nói lên điều gì và **không** nói lên điều gì?
3. Có thể ghi “Cập nhật lúc 09:00” chỉ vì người dùng mở trang lúc đó không?
4. Nếu chỉ một dòng mới nhất có event time 23:59 ngày 05/11, có đủ căn cứ gắn “Đã chốt” không?

### Bài 4 — Báo cáo có nhiều nguồn

Một trang có doanh thu từ POS đủ đến 05/11, tồn kho ERP snapshot lúc 06:00 ngày 06/11 và phân khúc CRM đồng bộ lúc 05:30 ngày 06/11.

Hãy thiết kế các dòng **kỳ, nguồn và độ mới** cho ba KPI. Giải thích vì sao không nên đặt toàn bộ trang dưới một nhãn “Dữ liệu ngày 05/11, refresh 07:30”.

### Bài 5 — Phát hành bản điều chỉnh

Bản v1.0 có doanh thu thuần 242 triệu VND. Đến 09:20 ngày 06/11, POS xác nhận thêm khoản hoàn **2 triệu VND thuộc ngày 05/11**, đúng chính sách ghi nhận hoàn theo ngày sự kiện.

1. Tính tổng hoàn và doanh thu ròng mới.
2. Tính biến động ngày mới so với ngày trước 220 triệu VND.
3. Đề xuất các trường metadata cần cập nhật hoặc lưu thêm khi phát hành v1.1.
4. Nêu vì sao việc thay số trên dashboard nhưng giữ nguyên v1.0 là không phù hợp.

### Gợi ý tự đối chiếu

- **Bài 1:** Thiếu đơn vị, thiếu năm/khoảng ngày, chưa rõ KPI đã trừ hoàn chưa, thiếu múi giờ, thiếu mốc bao phủ, nhầm công cụ trình bày với nguồn, chưa rõ 07:30 thuộc ngày nào/refresh hay publish, thiếu trạng thái chất lượng và phiên bản. Nhãn có thể là **“Doanh thu thuần ngày 05/11/2026: 242,0 triệu VND · Đã chốt; nguồn POS bán/hoàn qua data mart; bao phủ hết 05/11; mô hình làm mới 07:30 ngày 06/11 (UTC+07); v1.0.”**
- **Bài 2:** Bán **250,0 triệu**, hoàn **8,0 triệu**, ròng **242,0 triệu VND = 242.000.000 VND = 0,242 tỷ VND**. So ngày trước: **+22,0 triệu VND**, tăng **+10,0%**. Thang hiển thị đã chia cho một triệu nên không thể ghi 242,0 VND hoặc 242 tỷ.
- **Bài 3:** Kỳ nghiệp vụ **05/11/2026**, chốt theo quy tắc kiểm tra; **07:30** là thời điểm **mô hình hoàn tất làm mới**, không phải thời điểm người dùng mở hay nguồn bao phủ đến 07:30. **09:00** chỉ là viewed_at. Có event mới nhất lúc 23:59 **chưa đủ** chứng minh mọi bản ghi trước mốc đó đã được nhận/đối soát.
- **Bài 4:** Hiển thị **POS – doanh thu ngày 05/11 đã chốt**, **ERP – tồn kho tại mốc snapshot 06:00 ngày 06/11**, **CRM – phân khúc hiện tại được đồng bộ 05:30 ngày 06/11**. Đây là ba ngữ nghĩa thời gian khác nhau; nếu KPI kết hợp POS và CRM cần nói rõ phân khúc hiện tại hay tại lúc bán.
- **Bài 5:** Hoàn mới **10,0 triệu**, ròng mới **240,0 triệu VND**. So 220 triệu ngày trước, tăng **20,0 triệu**, khoảng **+9,09%**. Cần ghi phiên bản **v1.1**, lý do điều chỉnh, phạm vi giao dịch/kỳ, nguồn/bằng chứng, lần nạp/đối soát mới, thời điểm refresh và publish mới, người phê duyệt theo chính sách. Không giữ nguyên v1.0 khi nội dung KPI được sửa.

**Ghi nhớ:** Một báo cáo BI đáng tin không chỉ hiển thị **số đúng**, mà còn phải cho biết **số đó mang đơn vị nào, thuộc kỳ nghiệp vụ nào, đến từ nguồn nào và thực sự được cập nhật tới đâu**. Đơn vị và kỳ cần xuất hiện gần KPI; nguồn và lineage phải truy được; **mốc bao phủ**, **lần làm mới mô hình** và **thời điểm công bố** phải tách biệt. Khi dữ liệu chậm hoặc được điều chỉnh, trạng thái và phiên bản của báo cáo cần thay đổi có kiểm soát để người dùng ra quyết định dựa trên thông tin có thể kiểm chứng.
