# Quy định thời điểm ghi nhận, kỳ tính và cách xử lý dữ liệu muộn

> **Chương:** Chỉ số kinh doanh  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **thời điểm nghiệp vụ phát sinh**, **thời điểm dữ liệu tới hệ thống** và **thời điểm báo cáo được công bố**.
- Quy định mốc ghi nhận cho từng KPI và phân chia dữ liệu theo ngày, tuần, tháng, quý hoặc kỳ tài chính nhất quán.
- Thiết kế quy tắc **chốt dữ liệu (cut-off)**, trạng thái số liệu tạm tính/chính thức và mức trễ dữ liệu cho phép.
- Xử lý bản ghi đến muộn, gửi trùng, sửa lại, hủy hoặc hoàn trả mà không cộng trùng KPI.
- Đối soát số liệu theo thời điểm xem báo cáo và giải thích được vì sao báo cáo cùng kỳ có thể thay đổi sau khi cập nhật.

## 2. Ba câu hỏi thời gian cần trả lời cho mọi KPI

Một dashboard có thể hiển thị doanh thu tháng 10 bằng hai con số khác nhau vào hai buổi sáng, dù biểu đồ và bộ lọc không đổi. Điều này chưa chắc là lỗi tính toán: một đơn hàng phát sinh cuối tháng nhưng dữ liệu truyền về sau lúc hệ thống lấy số liệu, hoặc một giao dịch cũ được điều chỉnh sau khi đối soát.

Để tránh tranh cãi, mỗi chỉ số cần trả lời riêng ba câu hỏi:

1. **Giao dịch thuộc kỳ nào?** Dựa vào mốc nghiệp vụ được chọn: tạo đơn, thanh toán, hoàn tất, xuất hóa đơn hay ghi nhận kế toán.
2. **Tại thời điểm xem báo cáo, hệ thống đã biết những gì?** Chỉ tính các phiên bản dữ liệu đã nhận và xử lý trước một mốc công bố xác định.
3. **Khi dữ liệu cũ đến muộn hoặc bị sửa, số đã công bố có được thay đổi không?** Quy tắc mở lại kỳ, điều chỉnh vào kỳ sau hoặc phát hành lại phải được phê duyệt.

Ba câu hỏi tương ứng với **thời điểm ghi nhận**, **kỳ tính** và **chính sách xử lý dữ liệu muộn**. Nếu chỉ ghi “tổng doanh thu theo tháng”, người xây báo cáo vẫn phải tự phỏng đoán cả ba.

### 2.1. Các loại thời điểm dễ bị nhầm lẫn

| Trường thời gian | Ý nghĩa | Ví dụ | Vai trò trong BI |
|---|---|---|---|
| **event_at / business_event_at** | Lúc sự kiện được quy ước là phát sinh theo nghiệp vụ | Đơn được hoàn tất lúc 23:55 ngày 31/10 | Thường quyết định ngày/kỳ của KPI nghiệp vụ |
| **created_at** | Lúc bản ghi hoặc đối tượng được tạo | Đơn được tạo từ ngày 29/10 | Phù hợp KPI đơn mới tạo, không mặc định phù hợp KPI đơn hoàn tất |
| **updated_at / status_changed_at** | Lúc nguồn thay đổi bản ghi/trạng thái | Ngày 02/11 sửa giá trị đơn tháng 10 | Phát hiện cập nhật/correction; có thể dùng làm mốc cho một KPI riêng |
| **ingested_at / received_at** | Lúc hệ thống dữ liệu nhận bản ghi hoặc phiên bản | Dữ liệu đơn 31/10 đến kho lúc 10:10 ngày 01/11 | Xác định bản ghi đã có trong snapshot ở thời điểm nào |
| **processed_at** | Lúc quy trình biến đổi/kiểm tra xử lý bản ghi | Bản ghi được chuẩn hóa lúc 10:15 ngày 01/11 | Kiểm soát độ trễ của pipeline |
| **published_at / refresh_at** | Lúc tập dữ liệu/báo cáo được phát hành hoặc làm mới | Dashboard làm mới lúc 08:00 ngày 01/11 | Thông báo cho người xem độ mới của báo cáo |
| **effective_from / valid_from** | Thời điểm hiệu lực nghiệp vụ của một phiên bản dữ liệu | Danh mục khu vực mới có hiệu lực từ 01/10 | Xử lý dữ liệu tham chiếu thay đổi theo thời gian |

Tên cột trong hệ thống thực tế có thể khác. Điều quan trọng là **định nghĩa rõ ý nghĩa từng mốc**, không suy đoán rằng cột có chữ “date” nào cũng dùng được để nhóm doanh thu.

**Ví dụ:** Một đơn tạo ngày 30/10, thanh toán ngày 31/10, hoàn tất ngày 01/11. Nếu báo cáo là **số đơn tạo mới**, đơn thuộc tháng 10; nếu là **doanh thu từ đơn hoàn tất**, theo giả định nghiệp vụ đơn thuộc tháng 11. Khi tính doanh thu kế toán, doanh nghiệp cần áp dụng riêng chính sách ghi nhận doanh thu đã được kế toán phê duyệt; ngày thanh toán hoặc ngày hoàn tất không đương nhiên là ngày ghi nhận doanh thu kế toán.

### 2.2. Hai trục thời gian: “xảy ra khi nào” và “được biết khi nào”

- **Thời gian nghiệp vụ (event time):** sự kiện được tính vào thời điểm/kỳ nào.
- **Thời gian hệ thống biết dữ liệu (ingestion/knowledge time):** dữ liệu xuất hiện tại nguồn báo cáo khi nào.

Báo cáo theo **event time** và báo cáo theo **ingestion time** trả lời hai câu hỏi khác nhau. Ví dụ, một đơn hoàn tất ngày 31/10 nhưng kho dữ liệu nhận vào 01/11: KPI “doanh thu hoàn tất tháng 10” thường tính vào tháng 10; KPI “giá trị giao dịch mới được tiếp nhận trong ngày 01/11” lại có thể tính vào 01/11.

Để có thể tái hiện con số đã công bố, nên lưu hoặc truy xuất được **lịch sử phiên bản bản ghi** và **mốc chốt theo thời gian hệ thống**. Nếu chỉ lưu trạng thái mới nhất bằng cách ghi đè và không giữ lịch sử, về sau khó tái tạo chính xác bảng số liệu mà người quản lý đã nhìn thấy hôm trước.

## 3. Quy định kỳ tính: ngày, tuần, tháng và kỳ tài chính

### 3.1. Xác định lịch nghiệp vụ và múi giờ

Một bản ghi lưu bằng UTC cần được đổi sang múi giờ báo cáo trước khi xác định ngày nghiệp vụ. Với báo cáo Việt Nam, có thể quy ước **Asia/Ho_Chi_Minh**; nếu báo cáo nhiều quốc gia, cần ghi rõ dữ liệu được tính theo múi giờ chi nhánh, khách hàng hay trụ sở.

Ví dụ, sự kiện lúc **16:58 UTC ngày 31/10/2026** là **23:58 ngày 31/10/2026** theo giờ Việt Nam. Sự kiện lúc **17:05 UTC ngày 31/10/2026** là **00:05 ngày 01/11/2026** theo giờ Việt Nam. Gộp theo ngày UTC mà không chuyển đổi sẽ đưa giao dịch thứ hai vào sai ngày đối với báo cáo theo giờ Việt Nam.

Nên dùng **tên múi giờ IANA** trong đặc tả thay vì chỉ ghi “GMT+7”, vì giải pháp phục vụ nhiều quốc gia có thể chịu thay đổi giờ mùa hè hoặc quy định múi giờ. Lưu các dấu thời gian ở dạng có thông tin múi giờ hoặc UTC, rồi chuyển đổi rõ ràng khi tính kỳ.

### 3.2. Viết khoảng thời gian theo quy tắc nửa mở

Để tránh chồng lấn tại ranh giới giữa hai kỳ, dùng khoảng **[đầu kỳ, đầu kỳ kế tiếp)**: bao gồm thời điểm bắt đầu, loại trừ thời điểm bắt đầu kỳ sau.

Ví dụ, tháng 10/2026 theo Asia/Ho_Chi_Minh:

- **Bắt đầu:** 00:00:00 ngày 01/10/2026, bao gồm.
- **Kết thúc:** trước 00:00:00 ngày 01/11/2026, loại trừ.

Cách viết này ổn định hơn điều kiện “đến 23:59:59” vốn có thể bỏ sót phần nghìn/triệu giây. Chỉ số theo ngày cũng dùng cùng quy tắc từ 00:00 của ngày đó đến trước 00:00 ngày kế tiếp.

### 3.3. Chuẩn hóa cách hiểu từng kỳ

| Loại kỳ | Cần chốt | Sai lệch thường gặp |
|---|---|---|
| **Ngày** | Múi giờ, giờ bắt đầu ngày kinh doanh, ngày nghỉ | Một giao dịch sát nửa đêm bị đẩy sang ngày khác |
| **Tuần** | Tuần bắt đầu thứ Hai hay Chủ nhật; chuẩn ISO hay lịch riêng | Cùng “tuần 1” nhưng khác phạm vi ngày |
| **Tháng/quý/năm** | Theo dương lịch hay lịch tài chính; quy tắc khóa kỳ | Dữ liệu cuối tháng đến muộn làm số tháng thay đổi |
| **MTD / QTD / YTD** | Đến hết ngày hoàn tất hay tính cả ngày hiện tại chưa đủ dữ liệu | So sánh kỳ đang chạy với kỳ đã đủ dữ liệu |
| **Cùng kỳ năm trước (YoY)** | Phạm vi ngày tương đương, ngày nhuận, ngày kinh doanh, lịch tài chính | So sánh hai khoảng thời gian có mức hoàn chỉnh khác nhau |
| **KPI tại một thời điểm** | Thời điểm chụp snapshot, cách xử lý bản ghi hiệu lực | Cộng dồn ảnh chụp tồn kho/người dùng hoạt động như dòng doanh thu |

**Chỉ số dòng phát sinh** (doanh thu, chi phí, số giao dịch) thường cộng được qua ngày nếu định nghĩa nhất quán. **Chỉ số trạng thái** (tồn kho cuối ngày, dư nợ cuối tháng) là giá trị chụp tại một thời điểm, không cộng các snapshot ngày để ra “tồn kho tháng”. **Chỉ số tỷ lệ** (tỷ lệ chuyển đổi, biên lợi nhuận) thường phải tính lại từ tử số/mẫu số của kỳ, không lấy trung bình đơn giản các tỷ lệ từng ngày hoặc từng vùng.

Một bảng lịch (date dimension) có cột ngày, tuần ISO, kỳ tài chính, ngày làm việc và trạng thái kỳ giúp các báo cáo Excel, Power BI, Tableau hoặc Looker dùng cùng quy ước.

## 4. Chốt dữ liệu và công bố số liệu

### 4.1. Mốc chốt (cut-off) là gì?

**Cut-off** là thời điểm quy định những dữ liệu đã biết/đã xử lý nào được đưa vào một lần công bố. Cut-off khác với **ngày kết thúc kỳ nghiệp vụ**.

Ví dụ, kỳ tháng 10 kết thúc vào 00:00 ngày 01/11 theo giờ Việt Nam, nhưng doanh nghiệp chỉ tổng hợp lần đầu lúc **08:00 ngày 01/11**. Giao dịch của tháng 10 gửi về lúc 07:30 ngày 01/11 có thể được tính; giao dịch cùng tháng nhưng tới lúc 10:10 có thể chưa có trong bản công bố 08:00.

Để báo cáo tái hiện được, cần ghi:

- **Business period:** khoảng thời gian phát sinh theo định nghĩa KPI.
- **As-of/cut-off:** mốc dữ liệu và phiên bản đã được đưa vào báo cáo.
- **Published/refresh time:** thời điểm bản báo cáo thực sự được tạo hoặc hiển thị.
- **Status:** tạm tính, chính thức/đã chốt hay được phát hành điều chỉnh.
- **Version:** số phiên bản/bản phát hành khi cần so sánh trước và sau điều chỉnh.

Lưu ý: cut-off chỉ đủ ý nghĩa khi quy trình thực sự có thể truy vết snapshot hoặc version theo mốc. Nếu pipeline nhận dữ liệu lúc 07:50 nhưng chỉ xử lý xong lúc 08:10, đặc tả cần ghi rõ mốc lấy theo **thời gian nhận, thời gian xử lý đủ điều kiện hay snapshot đã được xuất bản**. Không nên nhầm trạng thái “đã nhận” với “đã sẵn sàng lên báo cáo”.

### 4.2. Chính sách tạm tính và khóa kỳ

Một chính sách minh họa cho **báo cáo quản trị**:

| Trạng thái | Mốc ví dụ | Hành vi |
|---|---|---|
| **Tạm tính (provisional)** | 08:00 ngày kế tiếp hoặc 08:00 ngày 01/11 cho tháng 10 | Công bố số hiện có và cảnh báo có thể thay đổi |
| **Cập nhật trong kỳ đối soát** | Từ lúc công bố đến trước khóa kỳ | Nhận dữ liệu đến muộn, loại trùng, áp dụng sửa đổi hợp lệ và tái tính KPI của kỳ ảnh hưởng |
| **Đã chốt (final/locked)** | 08:00 ngày 05/11/2026 cho tháng 10 | Đóng phiên bản quản trị theo chính sách, lưu snapshot và bằng chứng đối soát |
| **Điều chỉnh sau khóa** | Khi có phát hiện sau mốc trên | Ghi nhận yêu cầu, đánh giá mức ảnh hưởng, phê duyệt **phát hành lại kỳ cũ** hoặc **trình bày điều chỉnh riêng** |

Các mốc trên là **giả định học tập**, không phải hạn chốt áp dụng cho mọi doanh nghiệp. Khi dùng thực tế phải có chủ sở hữu nghiệp vụ phê duyệt và phù hợp yêu cầu tài chính/kế toán, hợp đồng hoặc quy định áp dụng. “Final” nghĩa là đã khóa theo quy trình quản trị cụ thể; không có nghĩa dữ liệu không thể phát hiện sai sót về sau.

## 5. Dữ liệu muộn là gì và vì sao phát sinh?

**Dữ liệu muộn (late-arriving data)** là dữ liệu có thời gian nghiệp vụ thuộc kỳ trước nhưng chỉ đến được hệ thống xử lý hoặc đủ điều kiện xuất bản sau mốc dự kiến.

Nguyên nhân phổ biến gồm:

- Cửa hàng mất mạng, thiết bị POS gửi dữ liệu theo lô sau khi kết nối lại.
- Hệ thống nguồn hoàn tất giao dịch cuối ngày nhưng tiến trình trích xuất chạy vào sáng hôm sau.
- API, hàng đợi hoặc lịch nạp có độ trễ; quy trình ETL/ELT lỗi rồi chạy lại.
- Giao dịch bị giữ chờ duyệt, xác minh hoặc đối soát trước khi được đưa vào chỉ số.
- Bản ghi được đính chính sau khi nhân viên sửa trạng thái, giá trị hoặc thông tin tham chiếu.

Cần phân biệt **bản ghi mới đến muộn**, **bản ghi gửi lại cùng phiên bản** và **bản ghi thay đổi phiên bản**. Ba trường hợp này không thể xử lý như ba giao dịch mới.

### 5.1. Những cách xử lý cần chọn theo từng KPI

| Cách xử lý | Khi nào phù hợp | Lưu ý |
|---|---|---|
| **Cửa sổ dữ liệu muộn (lateness window)** | Chấp nhận dữ liệu đến chậm trong một số ngày sau cuối kỳ | Xác định mốc đóng, độ trễ điển hình và ngoại lệ |
| **Tái tính kỳ bị ảnh hưởng (recompute/backfill)** | Cần số liệu theo event time đúng sau khi nhận bản ghi/sửa đổi | Phải tái tính theo khóa và kỳ, tránh cộng lặp |
| **Giữ số tạm tính rồi chốt** | Người dùng cần nhìn nhanh nhưng biết dữ liệu chưa hoàn chỉnh | Hiển thị trạng thái, mốc dữ liệu, lịch chốt |
| **Phát hành lại kỳ đã khóa (restatement)** | Sai lệch kỳ cũ quan trọng và được phê duyệt chỉnh sửa | Lưu phiên bản trước/sau, lý do, người duyệt và tác động |
| **Ghi nhận điều chỉnh ở kỳ hiện tại** | Chính sách nghiệp vụ/kế toán quy định cách phản ánh riêng | Không âm thầm đổi thời điểm phát sinh gốc; nêu rõ loại kỳ và quy tắc |
| **Loại trùng bằng khóa định danh** | Nguồn có retry, gửi lại hoặc pipeline chạy lại | Khóa nghiệp vụ và phiên bản phải ổn định; tái chạy cho kết quả như cũ |

Dòng dữ liệu đến muộn không tự động là lỗi; **số liệu thay đổi không giải thích được** mới là vấn đề quản trị. Kỳ đã khóa cần quy định ai được mở lại, điều kiện nào cần phê duyệt và báo cáo nào phải được phát hành lại.

### 5.2. Watermark và lịch làm mới khác nhau

Trong hệ thống xử lý theo sự kiện, **watermark** là cơ chế ước lượng mốc event time mà dữ liệu trước đó được kỳ vọng phần lớn đã đến, nhằm điều phối tổng hợp/cửa sổ dữ liệu. Watermark không tự bảo đảm tất cả bản ghi đã đến; vẫn cần chính sách dành cho bản ghi muộn vượt ngưỡng.

Lịch **refresh** (ví dụ 08:00 mỗi ngày) chỉ cho biết khi nào hệ thống chạy cập nhật. Nó không xác nhận nguồn đã hoàn tất, bản ghi không bị thiếu, hay số liệu thuộc kỳ đã khóa. Một dashboard vừa refresh vẫn có thể mang dữ liệu nguồn chưa đủ.

## 6. Ví dụ xuyên suốt: tháng 10 thay đổi sau khi đã công bố

### 6.1. Dữ liệu và quy tắc

Doanh nghiệp theo dõi KPI **doanh thu thuần của đơn đã hoàn tất**. Trong ví dụ:

- Một mã **D** đại diện cho **một đơn hàng**; chỉ tính trạng thái COMPLETED.
- **Ngày ghi nhận** là ngày hoàn tất đơn theo múi giờ **Asia/Ho_Chi_Minh**.
- **Giá trị** đã là doanh thu thuần của đơn, tính bằng **nghìn đồng**, giả định không có hoàn hàng hoặc vấn đề thuế.
- Hệ thống lưu **phiên bản** theo mã đơn và thời điểm nhận; số sửa đổi thay thế số cũ của **chính đơn đó**, không cộng thêm.
- Kỳ tháng 10 là **[01/10/2026 00:00, 01/11/2026 00:00)**.
- **T1:** 01/11/2026 lúc 08:00 — bản **tạm tính**.
- **T2:** 05/11/2026 lúc 08:00 — bản **khóa kỳ**.
- Mọi dấu thời gian trong bảng đều theo giờ Việt Nam (UTC+07). Các dòng “gửi lại” không tạo giao dịch mới.

| Bản ghi nhận | Mã đơn | Phiên bản | Thời điểm hoàn tất | Thời điểm dữ liệu đến | Doanh thu thuần (nghìn đồng) | Diễn giải |
|---|---|---:|---|---|---:|---|
| R01 | D01 | 1 | 30/10 15:20 | 30/10 15:25 | 1.000 | Đến đúng hạn |
| R02 | D02 | 1 | 31/10 23:50 | 01/11 07:30 | 2.000 | Đến sau cuối tháng nhưng trước T1 |
| R03 | D03 | 1 | 31/10 23:58 | 01/11 10:10 | 500 | Đến sau T1 |
| R04 | D04 | 1 | 01/11 00:05 | 01/11 00:06 | 700 | Thuộc tháng 11 |
| R05 | D05 | 1 | 29/10 11:00 | 02/11 12:00 | 300 | Đến muộn trong kỳ đối soát |
| R06 | D06 | 1 | 31/10 19:00 | 31/10 19:01 | 400 | Giá trị ban đầu |
| R07 | D02 | 1 | 31/10 23:50 | 02/11 15:00 | 2.000 | Gửi lại cùng phiên bản D02 |
| R08 | D06 | 2 | 31/10 19:00 | 03/11 09:00 | 350 | Sửa D06, thay giá trị 400 |

Đối với D06, phiên bản 2 đã được nghiệp vụ xác nhận; thời điểm hoàn tất đơn vẫn là 31/10. Hệ thống cần lưu được lịch sử D06 để giải thích chênh lệch giữa các lần công bố.

### 6.2. Tính bản tạm tính T1

Đến **01/11 lúc 08:00**, hệ thống đã nhận D01, D02, D04 và D06 phiên bản 1. Vì D04 hoàn tất vào tháng 11, D04 **không** thuộc KPI tháng 10.

Doanh thu thuần tháng 10 ở T1:

**D01 1.000 + D02 2.000 + D06 400 = 3.400 nghìn đồng.**

D03 và D05 có thời điểm nghiệp vụ thuộc tháng 10 nhưng chưa đến trước T1. Trên báo cáo nên ghi rõ “Tháng 10/2026 — **tạm tính, dữ liệu as-of 01/11/2026 08:00**”.

### 6.3. Tính bản khóa kỳ T2

Đến **05/11 lúc 08:00**:

- D03 xuất hiện, tăng **500**.
- D05 xuất hiện, tăng **300**.
- D02 gửi lại cùng mã và phiên bản: **không tăng 2.000** lần nữa.
- D06 được đính chính từ **400 xuống 350**, giảm **50**.
- D04 vẫn thuộc tháng 11 nên **không** tính vào tháng 10.

Doanh thu thuần tháng 10 ở T2:

**D01 1.000 + D02 2.000 + D03 500 + D05 300 + D06 phiên bản 2 là 350 = 4.150 nghìn đồng.**

| Thành phần thay đổi | Chênh lệch (nghìn đồng) |
|---|---:|
| Bản T1 | 3.400 |
| Bổ sung D03 đến muộn | +500 |
| Bổ sung D05 đến muộn | +300 |
| Gửi lại D02 (không cộng trùng) | 0 |
| Sửa D06 từ 400 thành 350 | −50 |
| **Bản T2** | **4.150** |

**Chênh lệch T2 so với T1 = +750 nghìn đồng.** Kết quả này đến từ **dữ liệu tháng 10 mới được biết hoặc được sửa**, không phải doanh thu mới của tháng 11. Phân biệt này rất quan trọng khi giải thích số liệu cho ban lãnh đạo.

Nếu ngày **06/11** lại nhận một đơn hoàn tất trong tháng 10, hệ thống phải đi theo quy tắc **điều chỉnh sau khóa**. Không âm thầm thay con số “đã khóa” mà không lưu phiên bản và quyết định phê duyệt.

### 6.4. Tại sao “cộng thêm các dòng mới” lại sai?

Cách cộng mỗi lần dữ liệu đến sẽ có ít nhất hai lỗi:

1. R07 gửi lại D02 khiến **đếm trùng +2.000** dù không có đơn hàng mới.
2. R08 là bản sửa D06, nếu cộng thêm **+350** thay vì thay **400** bằng **350** thì KPI sai tiếp.

Cần dùng **mã nghiệp vụ và số phiên bản** (hoặc quy tắc thay đổi tương đương) để xác định **trạng thái mới nhất đã biết tại cut-off**. Với bản ghi hủy hoặc hoàn tiền, quy tắc hiệu lực và tác động âm/dương phải được định nghĩa tường minh; không mặc định chỉ lấy giá trị lớn nhất hoặc bản mới nhất nếu nguồn có quy tắc hiệu lực khác.

## 7. Mô hình dữ liệu và truy vấn tái hiện báo cáo

### 7.1. Các trường tối thiểu nên giữ

Một bảng lịch sử phiên bản dữ liệu bán hàng có thể gồm:

| Nhóm trường | Gợi ý | Lý do |
|---|---|---|
| **Định danh** | order_id, source_system | Xác định duy nhất đơn qua lần gửi lại |
| **Phiên bản** | version_no, source_changed_at | Phân biệt giá trị cũ và mới theo thứ tự hiệu lực được nguồn cam kết |
| **Thời gian nghiệp vụ** | business_event_at, business_timezone | Phân kỳ nhất quán |
| **Thời gian nhận/xử lý** | ingested_at, validated_at, batch_id | Xác định dữ liệu đủ điều kiện tại từng cut-off |
| **Giá trị và trạng thái** | status, net_revenue, currency | Tính toán và lọc đúng định nghĩa KPI |
| **Kiểm soát** | record_hash, error_reason, is_deleted | Chống gửi trùng, theo dõi bản ghi lỗi và xóa logic |
| **Lịch công bố** | report_period, as_of_at, release_version, published_at | Đối soát kết quả đã từng được công bố |

Không phải hệ thống nào cũng cần ngay tất cả trường. Tuy nhiên, nếu báo cáo được dùng cho quyết định quan trọng và có khả năng điều chỉnh lịch sử, tối thiểu phải truy vết được **đơn nào, phiên bản nào, kỳ nào, xuất hiện trước hay sau mốc công bố**.

### 7.2. Ví dụ SQL tái hiện số liệu theo cut-off

Ví dụ sau dùng cú pháp **PostgreSQL** và giả định bảng **fact_sales_versions** lưu lịch sử phiên bản, không ghi đè. Trường **ingested_at** ở đây được quy ước là thời điểm **bản ghi đã qua kiểm tra và đủ điều kiện đưa vào báo cáo**. Nếu hệ thống tách riêng thời điểm nhận và thời điểm duyệt, phải thay bằng mốc đủ điều kiện thực tế.

~~~sql
WITH latest_known AS (
    SELECT
        order_id,
        version_no,
        business_event_at,
        status,
        net_revenue_thousand_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY version_no DESC, ingested_at DESC
        ) AS rn
    FROM fact_sales_versions
    WHERE ingested_at <= TIMESTAMPTZ '2026-11-01 08:00:00+07'
)
SELECT
    SUM(net_revenue_thousand_vnd) AS revenue_oct_thousand_vnd
FROM latest_known
WHERE rn = 1
  AND status = 'COMPLETED'
  AND business_event_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND business_event_at <  TIMESTAMPTZ '2026-11-01 00:00:00+07';
~~~

Khi thay cut-off từ **01/11 08:00** sang **05/11 08:00**, truy vấn trên dữ liệu mẫu cho lần lượt **3.400** và **4.150**, với giả định dữ liệu đã được lưu đúng các phiên bản như bảng ở mục 6.

**Những điểm cần điều chỉnh khi triển khai:**

- **Mã đơn phải duy nhất trong phạm vi hệ thống nguồn.** Nếu nhiều nguồn có cùng order_id, khóa logic phải gồm cả source_system.
- **Version_no phải phản ánh thứ tự phiên bản nghiệp vụ.** Nếu nguồn không có version đáng tin, cần định nghĩa thứ tự thay đổi theo nguồn, xử lý các bản đến sai thứ tự và kiểm soát xung đột.
- Cần xử lý **NULL**, thay đổi trạng thái, hoàn/huỷ, nhiều loại tiền, ngày hiệu lực và dữ liệu tham chiếu đúng nghiệp vụ; truy vấn minh họa chưa xử lý đầy đủ các tình huống đó.
- Việc tái hiện dữ liệu theo cut-off cần cả **lịch sử bản ghi** và, nếu có, lịch sử bảng tham chiếu. Chỉ lọc bảng trạng thái hiện tại theo event time sẽ không tái tạo chính xác một báo cáo cũ.
- Trong nhiều hệ thống, dữ liệu được quản trị theo **snapshot table, change data capture (CDC), upsert idempotent hoặc bảng ghi điều chỉnh** thay vì cùng một cấu trúc như ví dụ. Nguyên lý kiểm soát vẫn giống nhau.

### 7.3. Thể hiện trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách áp dụng nguyên tắc | Điểm cần kiểm soát |
|---|---|---|
| **Excel** | Dùng bảng đã chuẩn hóa có ngày nghiệp vụ, cut-off và trạng thái; PivotTable/Power Query tổng hợp theo kỳ | Không ghép thủ công nhiều bản xuất rồi cộng trùng; đặt nhãn phiên bản/snapshot trên tệp |
| **Power BI** | Dùng bảng lịch, mô hình dữ liệu và measure từ dữ liệu đã khử trùng/đúng phiên bản; lên lịch refresh | Giữ logic kỳ theo múi giờ thống nhất; báo thời điểm làm mới và trạng thái khóa kỳ |
| **Tableau** | Kết nối nguồn đã có quy tắc phiên bản, tạo bộ lọc kỳ và trực quan hóa chênh lệch giữa các lần công bố | Xác minh extract/live connection có sử dụng cùng snapshot và cut-off |
| **Looker** | Định nghĩa chiều thời gian, KPI và phạm vi lọc trong LookML trên nguồn SQL đã xử lý lịch sử | Mô hình kỳ, múi giờ, quyền truy cập và logic lấy phiên bản phải nhất quán |

Không nên giải quyết quy tắc **late arrival** chỉ bằng phép tính trên biểu đồ. Đối với nhiều dashboard và nhiều người xem, cần một nguồn dữ liệu hoặc semantic model được kiểm soát, để các công cụ thể hiện cùng một định nghĩa “doanh thu tháng 10 tại mốc T1”.

## 8. Quy trình vận hành khi có dữ liệu muộn hoặc sửa lịch sử

~~~mermaid
flowchart TD
    A[Nguồn phát sinh hoặc sửa giao dịch] --> B[Tiếp nhận và kiểm tra dữ liệu]
    B --> C{Bản ghi hợp lệ?}
    C -- Không --> X[Ghi lỗi, cách ly và cảnh báo]
    C -- Có --> D[Xác định mã nghiệp vụ, phiên bản và event time]
    D --> E{Trùng phiên bản đã biết?}
    E -- Có --> F[Bỏ bản lặp, lưu dấu vết]
    E -- Không --> G[Upsert lịch sử, xác định kỳ bị ảnh hưởng]
    G --> H{Kỳ còn mở?}
    H -- Có --> I[Tái tính KPI và đối soát chênh lệch]
    H -- Không --> J[Tạo yêu cầu điều chỉnh sau khóa]
    J --> K[Phê duyệt chính sách điều chỉnh]
    K --> L[Tái phát hành hoặc ghi nhận điều chỉnh riêng]
    I --> M[Cập nhật trạng thái và dấu thời gian báo cáo]
    L --> M
~~~

### 8.1. Bước kiểm soát bắt buộc

1. **Tiếp nhận idempotent:** chạy lại cùng tập dữ liệu không được làm KPI tăng vì bản ghi trùng; lưu mã định danh và phiên bản/tập thay đổi.
2. **Kiểm tra chất lượng:** phát hiện thiếu khóa, thời điểm vô lý, sai tiền tệ, trạng thái bất hợp lệ, tiền âm không có lý do hợp lệ; đưa bản ghi lỗi vào danh sách theo dõi.
3. **Xác định kỳ chịu tác động:** nếu bản ghi sửa ngày nghiệp vụ, có thể phải tái tính **cả kỳ cũ lẫn kỳ mới**.
4. **Tái tính và đối soát:** so trước/sau theo mã giao dịch, loại thay đổi, nguồn dữ liệu; không chỉ nhìn chênh lệch tổng.
5. **Kiểm tra quyền và duyệt:** dữ liệu nhạy cảm và thay đổi sau khóa cần thực hiện đúng thẩm quyền.
6. **Phát hành:** ghi bản phát hành, trạng thái tạm tính/đã chốt, as-of, thời điểm refresh, cảnh báo nguồn trễ.
7. **Theo dõi sau phát hành:** đặt ngưỡng độ trễ, số bản ghi chờ xử lý, tỷ lệ sửa lỗi và số kỳ bị mở lại; cảnh báo khi vượt ngưỡng.

### 8.2. Chọn cách công bố chênh lệch

Một biên bản điều chỉnh số liệu nên trả lời:

- KPI, kỳ, phiên bản báo cáo và số **trước/sau** thay đổi là gì?
- Những đơn hoặc nhóm giao dịch nào gây chênh lệch? Phân loại **đến muộn**, **sửa dữ liệu**, **gửi trùng**, **đổi cách tính**.
- Quy tắc ghi nhận có thay đổi hay chỉ bản ghi nguồn thay đổi?
- Kỳ đã khóa chưa? Ai đồng ý phát hành lại, hoặc ghi nhận riêng?
- Những dashboard, báo cáo và người ra quyết định nào cần được thông báo?
- Cần lưu bằng chứng kiểm tra nào để tái tạo hai phiên bản?

Đối với báo cáo quản trị, chính sách có thể cho phép hiển thị **“Tháng 10 — đã điều chỉnh v2”** kèm số gốc và phần chênh. Đối với báo cáo tài chính hoặc báo cáo theo quy định, phải theo chính sách kế toán và quy định tương ứng; không tự ý chuyển doanh thu giữa kỳ chỉ để đạt chỉ tiêu.

## 9. Checklist đặc tả thời gian cho một KPI

Một bản đặc tả hoàn chỉnh có thể ghi theo mẫu sau:

| Trường quy định | Ví dụ cho doanh thu thuần từ đơn hoàn tất |
|---|---|
| **Tên KPI** | Doanh thu thuần từ đơn hoàn tất |
| **Chủ sở hữu** | Trưởng bộ phận kinh doanh, phối hợp bộ phận dữ liệu |
| **Điều kiện được ghi nhận** | Đơn ở trạng thái COMPLETED theo quy tắc nghiệp vụ đã xác nhận |
| **Mốc sự kiện** | Thời điểm hoàn tất đơn, không phải thời điểm tạo hoặc thời điểm tải dữ liệu |
| **Múi giờ** | Asia/Ho_Chi_Minh |
| **Kỳ tính** | Ngày/tháng dương lịch; khoảng [đầu kỳ, đầu kỳ sau) |
| **Cách tổng hợp** | Tổng doanh thu thuần trên mỗi mã đơn/phiên bản hợp lệ; không cộng bản gửi lại |
| **Thời gian nhận đủ điều kiện** | ingested_at sau bước kiểm tra; truy vết lịch sử phiên bản |
| **Cut-off lần đầu** | 08:00 ngày kế tiếp hoặc 08:00 ngày 01/11 cho kỳ tháng 10 |
| **Thời hạn nhận dữ liệu muộn** | Trong thời gian trước 08:00 ngày 05/11 của kỳ tháng 10 |
| **Quy tắc khóa kỳ** | Phát hành snapshot đã đối soát và đóng phiên bản |
| **Sau khóa kỳ** | Ghi yêu cầu điều chỉnh, xét duyệt phát hành lại hoặc xử lý riêng |
| **Thể hiện trên báo cáo** | Kỳ nghiệp vụ, trạng thái, thời điểm dữ liệu, lần làm mới, phiên bản |
| **Kiểm tra bắt buộc** | Đối soát số đơn/giá trị nguồn, trùng lặp, dữ liệu sát ranh giới kỳ và trễ |

Trong hệ thống có nhiều KPI, phải tránh áp một quy tắc ghi nhận chung cho tất cả. Ví dụ, **đơn mới**, **đơn thanh toán**, **đơn hoàn tất**, **doanh thu kế toán**, **tồn kho cuối ngày** có thể có thời điểm sự kiện và lịch chốt khác nhau.

## 10. Các ca kiểm thử cần có

| Mã | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **TC-01** | Giao dịch xảy ra đúng 00:00 đầu tháng mới | Chỉ thuộc tháng mới; không thuộc tháng cũ |
| **TC-02** | Giao dịch phát sinh 31/10, nhận 01/11 trước cut-off | Thuộc tháng 10 và có mặt trong snapshot T1 |
| **TC-03** | Giao dịch phát sinh 31/10, nhận sau T1 nhưng trước T2 | Không có ở T1, được bổ sung tại T2 |
| **TC-04** | Nguồn gửi lại cùng mã và phiên bản | KPI không tăng thêm |
| **TC-05** | Nguồn sửa giá trị của một đơn từ 400 xuống 350 | KPI thay **400 bằng 350**, giảm 50 |
| **TC-06** | Tháng 10 đã khóa nhưng có dữ liệu bổ sung sau khóa | Có yêu cầu điều chỉnh và quyết định phê duyệt; không âm thầm đổi số gốc |
| **TC-07** | Dữ liệu đến đúng giờ nhưng pipeline xử lý trễ hoặc thất bại | Báo cáo thể hiện đúng trạng thái/độ tươi, không báo “đã đủ dữ liệu” sai |
| **TC-08** | Dữ liệu UTC sát ranh giới 17:00 ngày 31/10 | Phân kỳ đúng theo múi giờ quy định |
| **TC-09** | Đơn nhiều dòng hàng hoặc trạng thái từ PENDING sang COMPLETED | Đếm mã đơn đúng và chỉ nhận khi đủ điều kiện KPI |
| **TC-10** | Tổng hợp theo ngày rồi lên tháng hoặc theo khu vực rồi lên toàn công ty | Chỉ số cộng được phải khớp; KPI tỷ lệ/snapshot dùng quy tắc tổng hợp riêng |

Với mọi ca kiểm thử, nên ghi **dữ liệu đầu vào, phiên bản/khoảng thời gian, thời điểm cut-off, kết quả kỳ vọng, kết quả thực tế và bằng chứng**. Nếu số liệu Excel khác Power BI, Tableau hoặc Looker, trước hết hãy so lại thời điểm nghiệp vụ, snapshot, quyền truy cập, múi giờ và cách khử trùng.

## 11. Bài tập vận dụng

Một báo cáo quản trị tính **doanh thu thuần tháng 10/2026** theo thời điểm **đơn hoàn tất**, múi giờ **Asia/Ho_Chi_Minh**. Giá trị tính bằng **nghìn đồng**. Quy định báo cáo tạm tính tại **01/11 lúc 08:00**, khóa kỳ tại **05/11 lúc 08:00**; dữ liệu phải có trước hoặc đúng cut-off mới được tính trong snapshot tương ứng. Giả định các đơn hợp lệ, không có bản sửa và không có trùng lặp.

| Đơn | Thời điểm hoàn tất | Thời điểm dữ liệu đủ điều kiện | Doanh thu thuần |
|---|---|---|---:|
| E01 | 31/10 23:55 | 01/11 07:45 | 250 |
| E02 | 31/10 23:58 | 01/11 10:00 | 300 |
| E03 | 01/11 00:03 | 01/11 00:06 | 400 |
| E04 | 30/10 17:00 | 06/11 09:00 | 200 |

**Yêu cầu:**

1. Chỉ ra đơn nào thuộc **kỳ tháng 10**, đơn nào thuộc **tháng 11**. Giải thích theo thời điểm nghiệp vụ.
2. Tính doanh thu tháng 10 ở bản **tạm tính** và bản **khóa kỳ**. Giải thích chênh lệch.
3. E04 đến sau khóa kỳ: nêu hai hướng xử lý có thể được quy định và thông tin bắt buộc phải lưu.
4. Nếu báo cáo được refresh vào 08:01 ngày 01/11, có thể khẳng định dữ liệu tháng 10 “đã hoàn chỉnh” hay chưa? Vì sao?
5. Viết một nhãn trên dashboard giúp người dùng phân biệt **kỳ giao dịch** với **mốc dữ liệu**.

### Gợi ý tự đối chiếu

- **Tháng 10:** E01, E02, E04. **Tháng 11:** E03; không chuyển E03 sang tháng 10 chỉ vì dữ liệu được nhận rất sớm.
- **Tạm tính:** 250 nghìn đồng (chỉ E01 đã đủ điều kiện trước 08:00 ngày 01/11). **Khóa kỳ:** 250 + 300 = **550 nghìn đồng**; tăng **300** do E02 đến sau bản tạm tính nhưng trước khóa.
- **E04:** đến 06/11, sau mốc khóa kỳ. Có thể phát hành lại tháng 10 với bản số liệu mới **750 nghìn đồng**, hoặc trình bày một khoản điều chỉnh riêng theo chính sách được phê duyệt; vẫn phải lưu ngày phát sinh gốc, lý do, người duyệt, phiên bản và dấu vết đối soát. Không tự động hạch toán khoản này vào tháng 11 khi chưa có chính sách phù hợp.
- **Refresh 08:01** chỉ cho biết báo cáo được cập nhật lúc đó; E02 vẫn chưa đến, nên không thể khẳng định tháng 10 đã đầy đủ.
- Nhãn gợi ý: **“Doanh thu tháng 10/2026 (giờ Việt Nam) — Tạm tính, dữ liệu đến 01/11/2026 08:00; làm mới 08:01.”**

## 12. Ghi nhớ

Thời điểm ghi nhận quyết định **giao dịch thuộc kỳ nào**; cut-off và phiên bản dữ liệu quyết định **hệ thống biết gì ở lần công bố đó**; chính sách dữ liệu muộn quyết định **được điều chỉnh số đã công bố như thế nào**. Một hệ thống BI đáng tin cậy phải chuẩn hóa cả ba, kiểm soát múi giờ và ranh giới kỳ, loại trùng và sửa theo phiên bản, công bố trạng thái tạm tính/đã chốt, đồng thời giữ được bằng chứng tái hiện và đối soát số liệu trên Excel, Power BI, Tableau hoặc Looker.
