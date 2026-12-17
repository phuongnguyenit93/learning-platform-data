# Thống nhất lịch tài chính, lịch làm việc và quy tắc phân kỳ

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, báo cáo có thể cho ra các con số khác nhau dù cùng lấy từ một nguồn dữ liệu, chỉ vì mỗi nhóm đang dùng một loại lịch hoặc một quy tắc chọn ngày khác nhau. Chẳng hạn, “doanh thu quý I” có thể là quý I theo năm dương lịch hoặc quý I theo năm tài chính; “trễ hai ngày” có thể là hai ngày lịch hoặc hai ngày làm việc.

Bài này thuộc chủ đề **Quy ước dữ liệu** và tập trung vào cách thống nhất thời gian để xây dựng báo cáo phục vụ quyết định kinh doanh, mô hình dữ liệu và dashboard có thể đối soát trên Excel, Power BI, Tableau hoặc Looker.

Sau bài học, bạn có thể:

- Phân biệt **lịch dương**, **lịch tài chính**, **lịch làm việc** và **quy tắc phân kỳ**.
- Xác định đúng năm tài chính, quý tài chính, kỳ báo cáo và ngày làm việc theo quy ước được phê duyệt.
- Chọn đúng loại ngày của một nghiệp vụ, múi giờ và ranh giới kỳ khi tính KPI.
- Thiết kế bảng lịch dùng chung, xử lý số liệu cập nhật muộn và đối soát báo cáo giữa các công cụ.
- Phát hiện những lỗi phổ biến tại ranh giới tháng, năm, múi giờ hoặc ngày nghỉ.

> **Phạm vi ví dụ:** Các chính sách lịch trong bài là **giả định đào tạo**, không phải lịch tài chính hay lịch nghỉ chính thức của bất kỳ doanh nghiệp nào. Khi triển khai, phải dùng quy định đã được bộ phận nghiệp vụ, tài chính và vận hành xác nhận.

## 1. Vì sao lịch là một phần của định nghĩa KPI?

Giả sử ba nhóm cùng xem số liệu bán hàng:

- Nhân viên bán hàng nhóm theo **ngày xác nhận đơn** để theo dõi số đơn mới.
- Kế toán nhóm theo **ngày ghi nhận nghiệp vụ kế toán** để lập báo cáo tài chính.
- Nhân viên chăm sóc khách hàng tính **ngày làm việc còn lại trước hạn xử lý** để ưu tiên công việc.

Ba kết quả có thể khác nhau mà không có kết quả nào tự động sai. Điều kiện để so sánh được là **mỗi chỉ số phải nói rõ đang tính theo ngày nào, lịch nào và phạm vi thời gian nào**.

Một định nghĩa KPI liên quan đến thời gian cần ít nhất:

1. **Sự kiện và mốc thời gian:** Ngày đặt đơn, ngày giao thành công, ngày ghi nhận doanh thu, ngày ghi sổ hay ngày chốt?
2. **Múi giờ:** Chuyển dấu thời gian về múi giờ nào trước khi lấy ngày?
3. **Loại lịch:** Năm dương lịch, năm tài chính, tuần ISO hay lịch vận hành của đơn vị nào?
4. **Ranh giới kỳ:** Kỳ bắt đầu và kết thúc vào thời điểm nào? Có tính mốc cuối hay không?
5. **Trạng thái dữ liệu:** Kỳ đang chạy, tạm tính, đã chốt hay điều chỉnh hồi tố?
6. **Quy tắc ngoại lệ:** Nghỉ lễ, ca đêm, dữ liệu đến muộn, kỳ 53 tuần và thay đổi lịch xử lý thế nào?

Nếu thiếu các thông tin này, “doanh thu tháng”, “số ngày trễ” hay “tăng trưởng cùng kỳ” rất dễ bị hiểu sai.

## 2. Phân biệt các loại lịch thường dùng trong BI

| Loại lịch | Trả lời câu hỏi | Ví dụ sử dụng | Điểm cần xác định |
|---|---|---|---|
| **Lịch dương (calendar/Gregorian)** | Ngày, tháng, năm thông thường là gì? | Báo cáo bán hàng tháng 3 | Ranh giới ngày theo múi giờ; tuần bắt đầu thứ mấy |
| **Lịch tài chính (fiscal)** | Giao dịch thuộc năm, quý, kỳ kế hoạch nào? | Báo cáo thực hiện ngân sách FY2027–P12 | Ngày bắt đầu năm tài chính; cách đánh số/nêu tên năm; cấu trúc kỳ |
| **Lịch làm việc (business/working calendar)** | Ngày hoặc giờ nào được tính để xử lý công việc? | Hạn xử lý yêu cầu trong hai ngày làm việc | Thứ làm việc, ngày lễ, ca làm, khu vực và mốc kết thúc ngày |
| **Lịch tuần / tuần ISO** | Sự kiện thuộc tuần nào? | So sánh đơn theo tuần ISO | Ngày đầu tuần, quy tắc đánh số tuần và năm của tuần |
| **Lịch vận hành theo ca** | Công việc thuộc ca nào, kể cả qua nửa đêm? | Số đơn hoàn tất trong ca tối | Giờ bắt đầu/kết thúc ca, thời điểm giao ca, múi giờ, cơ sở áp dụng |

Các lịch có thể **cùng tồn tại trên một bảng dữ liệu**. Một giao dịch thuộc ngày dương lịch 01/04/2027, đồng thời thuộc kỳ tài chính P01 của FY2028 theo ví dụ dưới đây; nhân viên xử lý giao dịch đó có thể làm việc theo ca kéo dài qua nửa đêm.

Lưu ý **lịch làm việc không nhất thiết giống lịch tài chính**. Năm tài chính là cách chia kỳ báo cáo; lịch làm việc xác định thời điểm con người hoặc hệ thống nghiệp vụ phải thực hiện hành động.

## 3. Thống nhất lịch tài chính

### 3.1. Năm dương lịch và năm tài chính

**Năm dương lịch** chạy từ ngày 01/01 đến hết ngày 31/12. **Năm tài chính** là chu kỳ 12 tháng hoặc chu kỳ kế toán được doanh nghiệp lựa chọn theo chính sách phù hợp. Năm tài chính có thể trùng năm dương lịch hoặc bắt đầu vào tháng khác.

Để minh họa, giả sử doanh nghiệp áp dụng:

- Năm tài chính bắt đầu **01/04** và kết thúc hết ngày **31/03** năm tiếp theo.
- **Tên năm tài chính lấy theo năm kết thúc**: FY2027 là 01/04/2026 đến hết 31/03/2027.
- Có 12 kỳ tài chính, mỗi kỳ tương ứng một tháng dương lịch.
- P01 là tháng 4; P12 là tháng 3 năm sau.
- Một quý tài chính có ba kỳ, tính liên tục từ P01.

| Khoảng thời gian | Năm tài chính | Quý tài chính | Kỳ tài chính |
|---|---|---|---|
| 01/04–30/04/2026 | FY2027 | Q1 | P01 |
| 01/07–31/07/2026 | FY2027 | Q2 | P04 |
| 01/10–31/10/2026 | FY2027 | Q3 | P07 |
| 01/12–31/12/2026 | FY2027 | Q3 | P09 |
| 01/01–31/01/2027 | FY2027 | Q4 | P10 |
| 01/03–31/03/2027 | FY2027 | Q4 | P12 |
| 01/04–30/04/2027 | FY2028 | Q1 | P01 |

**Điểm quan trọng:** Ngày **01/01/2027** bắt đầu năm dương lịch 2027 nhưng **không** bắt đầu FY2027 trong ví dụ. FY2027 đã bắt đầu từ tháng 4/2026; năm tài chính mới chỉ bắt đầu ngày 01/04/2027.

Một số tổ chức gọi năm tài chính theo **năm bắt đầu** thay vì năm kết thúc. Nếu doanh nghiệp dùng cách đó thì toàn bộ nhãn FY phải đổi tương ứng. Không suy ra quy tắc tên FY chỉ từ chữ “FY2027”.

### 3.2. Kỳ tài chính và kỳ báo cáo không luôn trùng nhau

**Kỳ tài chính** là phân đoạn dùng trong kế hoạch, kế toán hoặc quản trị tài chính. **Kỳ báo cáo** là khoảng thời gian mà một báo cáo cụ thể trình bày. Một báo cáo hằng tuần có thể cắt ngang hai tháng hoặc hai kỳ tài chính; một báo cáo quý tài chính có thể trải qua hai năm dương lịch.

Ví dụ theo quy ước trên:

- Báo cáo **quý IV năm dương lịch 2026**: 01/10–31/12/2026.
- Báo cáo **quý IV FY2027**: 01/01–31/03/2027.
- Báo cáo **FY2027**: 01/04/2026–31/03/2027.

Vì vậy, cột hiển thị **“Q4”** không đủ rõ nếu thiếu **năm và loại lịch**. Trên báo cáo nên dùng nhãn như **FY2027-Q4** hoặc **CY2026-Q4** (CY = calendar year).

### 3.3. Lịch tài chính 4–4–5 và tuần thứ 53

Không phải doanh nghiệp nào cũng dùng kỳ tài chính trùng tháng dương lịch. Một mô hình thường gặp trong bán lẻ là **4–4–5**: ba kỳ của mỗi quý lần lượt có 4, 4 và 5 tuần. Năm chuẩn gồm 52 tuần (364 ngày), nên tổ chức có thể phải bổ sung **tuần thứ 53** theo quy định đã duyệt để giữ ranh giới kỳ phù hợp.

Với lịch 4–4–5 cần quy định cụ thể:

- Ngày bắt đầu tuần và điều kiện xác định ngày bắt đầu/kết thúc năm tài chính.
- Kỳ nào nhận tuần 53 nếu có.
- Cách so sánh năm có 53 tuần với năm có 52 tuần.
- Quy tắc cập nhật kế hoạch, chỉ số so sánh cùng kỳ và lịch làm mới.

**Không lấy công thức chia tháng dương lịch cho các kỳ 4–4–5.** Kỳ P01 trong mô hình 4–4–5 là một khoảng tuần được xác định bằng bảng lịch, không nhất thiết trùng tháng 4 hay tháng bất kỳ.

### 3.4. Tuần ISO khác tuần tài chính

Chuẩn ISO 8601 dùng **thứ Hai** là ngày đầu tuần và xác định tuần 1 là tuần có ngày **thứ Năm đầu tiên của năm** (tương đương tuần chứa ngày 04/01). Do đó, một vài ngày đầu tháng 1 có thể thuộc **năm ISO trước** và một vài ngày cuối tháng 12 thuộc **năm ISO tiếp theo**.

Báo cáo theo tuần phải dùng **cặp năm-tuần**, chẳng hạn **ISO-year + ISO-week**. Chỉ lưu “tuần 01” là không đủ và không được tự coi ISO-week là fiscal-week.

## 4. Thống nhất lịch làm việc

**Lịch làm việc** (working calendar) mô tả những ngày/giờ được tính để lập lịch, đo thời gian hoàn thành và đánh giá cam kết vận hành. Lịch này phải gắn với **đơn vị hoặc quy trình** áp dụng.

Ví dụ các loại lịch khác nhau trong cùng doanh nghiệp:

- **Văn phòng:** Làm việc thứ Hai đến thứ Sáu, loại trừ ngày nghỉ đã được phê duyệt.
- **Cửa hàng:** Có thể mở cửa cả thứ Bảy và Chủ Nhật, nghỉ theo lịch riêng.
- **Kho:** Có thể hoạt động theo ca, có ca đêm qua ngày.
- **Chăm sóc khách hàng:** Cam kết phản hồi có thể chỉ tính trong khung giờ hỗ trợ đã công bố.

**Không nên gắn một cờ “is_workday” duy nhất cho toàn bộ doanh nghiệp** nếu các bộ phận có lịch khác nhau.

### 4.1. Ngày lịch, ngày làm việc và giờ làm việc

- **Ngày lịch (calendar day):** Ngày liên tiếp, kể cả cuối tuần và ngày nghỉ.
- **Ngày làm việc (business day):** Ngày được lịch áp dụng đánh dấu là làm việc.
- **Giờ làm việc (business hour):** Khoảng giờ có phục vụ hoặc tiếp nhận, có thể nhỏ hơn thời lượng một ngày làm việc.
- **Thời gian trôi qua (elapsed time):** Thời lượng thực tế từ dấu thời gian bắt đầu đến kết thúc, thường tính bằng phút hoặc giờ.

Giả sử một yêu cầu được tiếp nhận **thứ Sáu lúc 16:00** và quy tắc đã được duyệt là **“hạn xử lý vào 16:00 ngày làm việc kế tiếp; không tính ngày tiếp nhận”**:

- Nếu thứ Bảy, Chủ Nhật nghỉ và thứ Hai đi làm, hạn là **thứ Hai lúc 16:00**.
- Nếu thứ Hai là ngày nghỉ được ghi trong lịch và thứ Ba đi làm, hạn là **thứ Ba lúc 16:00**.
- Nếu nhóm trực xử lý cả thứ Bảy theo lịch áp dụng, hạn có thể là **thứ Bảy lúc 16:00**.

Ba kết quả chỉ khác vì lịch áp dụng khác nhau. Nếu quy định chỉ nói “trong 24 giờ”, đó lại là phép tính theo **thời gian trôi qua**, cần chú ý múi giờ và trường hợp đổi giờ tại vùng có daylight saving time.

### 4.2. Quy tắc đếm ngày phải được viết rõ

Cần xác nhận các lựa chọn sau:

1. **Có tính ngày bắt đầu không?** Ví dụ “sau 3 ngày làm việc” thường loại ngày bắt đầu, nhưng không thể coi đó là quy tắc chung cho mọi tổ chức.
2. **Có tính ngày kết thúc không?** Hàm hoặc hệ thống phần mềm khác nhau có thể dùng quy ước bao gồm cả hai đầu.
3. **Sự kiện sau giờ cắt có chuyển sang ngày làm việc kế tiếp không?** Ví dụ yêu cầu đến sau 17:00 được xem là nhận ngày hôm sau theo một số SLA.
4. **Ngày nghỉ lễ và ngày nghỉ bù lấy từ đâu?** Cần nguồn chính thức của đơn vị, khu vực và năm áp dụng.
5. **Một ca đêm thuộc “ngày vận hành” nào?** Ví dụ ca bắt đầu 22:00 và kết thúc 06:00 hôm sau.
6. **Khi lịch nghỉ thay đổi thì các hạn đã hứa có tính lại không?** Phải có chính sách và dấu vết thay đổi.

### 4.3. Ngày nghỉ phải có phạm vi và phiên bản

Không tự điền lịch nghỉ theo trí nhớ hoặc giả định mọi địa điểm dùng cùng ngày nghỉ. Tùy hoạt động, lịch có thể khác nhau theo quốc gia, tỉnh/thành, chi nhánh, đối tác vận chuyển hoặc nhóm hỗ trợ.

Một bảng lịch làm việc nên lưu ít nhất:

| Trường | Ý nghĩa |
|---|---|
| work_calendar_id | Mã lịch áp dụng: văn phòng, kho, cửa hàng hoặc vùng |
| calendar_date | Ngày theo múi giờ được quy định |
| is_workday | Ngày đó có được tính là ngày làm việc không |
| working_start, working_end | Khung giờ làm việc, nếu tính SLA theo giờ |
| holiday_name / exception_reason | Lý do nghỉ hoặc ngày làm bù, nếu có |
| effective_from / version | Thời điểm/phiên bản quy tắc để truy vết |
| owner | Bộ phận phê duyệt và duy trì lịch |

Một ngày **không làm việc** đối với kho có thể vẫn là ngày **làm việc** đối với cửa hàng. Do đó, khóa xác định một hàng thường cần **(work_calendar_id, calendar_date)** thay vì chỉ ngày.

## 5. Quy tắc phân kỳ: dùng ngày nào để tính chỉ số?

**Phân kỳ** là việc gán một bản ghi hoặc số tiền vào khoảng thời gian báo cáo theo một quy tắc nhất quán. Đối với dữ liệu kinh doanh, một nghiệp vụ có thể có nhiều mốc thời gian:

| Mốc thời gian | Ý nghĩa thường gặp | Chỉ số phù hợp để minh họa |
|---|---|---|
| created_at | Khách tạo đơn | Lượng đơn được tạo |
| confirmed_at | Đơn được xác nhận | Lượng đơn xác nhận |
| paid_at | Thanh toán được xác nhận | Số đơn được thanh toán |
| delivered_at | Hàng giao thành công | Số đơn giao thành công |
| recognized_at | Thời điểm nghiệp vụ đủ điều kiện ghi nhận doanh thu theo chính sách | Doanh thu được ghi nhận theo kỳ |
| posted_at | Thời điểm bút toán được ghi sổ trong hệ thống | Báo cáo/đối soát theo ngày ghi sổ |
| ingested_at | Hệ thống BI tiếp nhận dữ liệu | Giám sát độ trễ cập nhật |

**Không có một mốc ngày đúng cho mọi KPI.** Ví dụ “số đơn xác nhận trong ngày” phải xét **confirmed_at**; “số đơn giao thành công trong ngày” xét **delivered_at**. Doanh thu kế toán phải tuân thủ chính sách ghi nhận và số liệu nguồn được tài chính phê duyệt; không tự đồng nhất ngày đặt đơn, ngày thanh toán hoặc ngày ghi sổ với ngày ghi nhận doanh thu.

### 5.1. Định nghĩa ranh giới kỳ bằng khoảng nửa mở

Với một kỳ báo cáo, nên chuẩn hóa quy tắc lọc:

**Thời điểm bắt đầu được tính; thời điểm kết thúc không được tính**.

Viết bằng ký hiệu:

~~~text
Kỳ báo cáo = [start_inclusive, end_exclusive)

Bản ghi thuộc kỳ nếu:
    timestamp >= start_inclusive
AND timestamp <  end_exclusive
~~~

Ví dụ tháng 4/2027 theo giờ Việt Nam:

~~~text
Từ  2027-04-01 00:00:00 Asia/Ho_Chi_Minh
Đến 2027-05-01 00:00:00 Asia/Ho_Chi_Minh (không lấy mốc này)
~~~

Cách này không bỏ sót giao dịch trong giây cuối ngày và không cần giả định độ chính xác dấu thời gian đến giây, mili giây hay micro giây. Hai kỳ liên tiếp có thể dùng chung mốc ranh giới mà **không đếm trùng**.

Nếu dữ liệu lưu bằng UTC, phải chuyển **hai ranh giới địa phương sang UTC** trước khi lọc dấu thời gian UTC; tránh đối chiếu UTC với một chuỗi ngày địa phương chưa chuyển đổi.

### 5.2. Múi giờ có thể làm thay đổi ngày và kỳ

Xét một đơn được xác nhận tại Việt Nam:

~~~text
Thời điểm địa phương: 2027-04-01 00:10:00 Asia/Ho_Chi_Minh
Thời điểm UTC:       2027-03-31 17:10:00 UTC
~~~

Theo ví dụ năm tài chính bắt đầu ngày 01/04, đơn này thuộc **FY2028-P01** nếu KPI tính theo **ngày xác nhận tại Việt Nam**. Nếu lấy trực tiếp phần ngày UTC, đơn sẽ bị đặt vào tháng 3 và **FY2027-P12**, làm lệch báo cáo.

Trong BI cần thống nhất:

- **Lưu sự kiện gốc:** Dấu thời gian có múi giờ hoặc UTC, giữ thông tin nguồn.
- **Chọn múi giờ nghiệp vụ:** Ví dụ Asia/Ho_Chi_Minh cho báo cáo theo ngày tại Việt Nam.
- **Suy ra ngày nghiệp vụ:** Chuyển dấu thời gian từ UTC sang múi giờ đã duyệt, sau đó lấy **ngày địa phương**.
- **Ánh xạ ngày nghiệp vụ:** Tra bảng lịch để lấy năm/quý/kỳ tài chính.
- **Gắn nhãn hiển thị:** Báo cáo cần ghi rõ kỳ theo múi giờ nào.

Ở các quốc gia có thay đổi giờ mùa hè, không nên thay múi giờ bằng offset cố định. Hãy dùng định danh múi giờ và hàm chuyển đổi hợp lệ của nền tảng.

### 5.3. Quy tắc “ngày kinh doanh” có thể khác ngày địa phương

Một cửa hàng hoặc ca đêm có thể chốt **ngày kinh doanh** lúc 04:00 thay vì 00:00. Ví dụ các giao dịch từ 00:00 đến trước 04:00 ngày thứ Ba vẫn được tính vào **ngày kinh doanh thứ Hai** nếu đó là quy tắc nghiệp vụ đã duyệt.

Khi đó phải lưu riêng:

- **event_local_date:** Ngày lịch địa phương của dấu thời gian.
- **business_date:** Ngày được gán theo thời điểm chốt/ca kinh doanh.
- **fiscal_period:** Kỳ tài chính suy ra từ **ngày nào** phải được chỉ rõ, ví dụ từ business_date nếu báo cáo chốt ca yêu cầu như vậy.

Không áp dụng quy tắc 04:00 cho toàn bộ KPI nếu chỉ một hệ thống vận hành sử dụng.

## 6. Phân biệt kỳ đang chạy, kỳ đã chốt và điều chỉnh hồi tố

Một báo cáo ngày có thể thay đổi sau khi xuất do hủy đơn, hoàn trả, điều chỉnh giá vốn hoặc bản ghi đồng bộ muộn. Do đó, cần hai câu hỏi độc lập:

1. **Bản ghi thuộc kỳ nghiệp vụ nào?**
2. **Tại thời điểm xem, hệ thống đã biết và phê duyệt bản ghi đến đâu?**

### 6.1. Các trạng thái cần công bố

| Trạng thái | Ý nghĩa | Cách trình bày |
|---|---|---|
| Đang chạy | Kỳ chưa kết thúc; số còn phát sinh | “Tạm tính đến…” và thời gian cập nhật |
| Kết thúc nhưng chưa chốt | Đã qua ranh giới kỳ nhưng còn đối soát | “Chưa chốt; có thể điều chỉnh” |
| Đã chốt | Được chủ sở hữu nghiệp vụ phê duyệt theo quy trình | Ghi ngày chốt và phiên bản |
| Điều chỉnh sau chốt | Có bút toán/nguồn sửa được duyệt sau kỳ chốt | Ghi lý do, phạm vi và chính sách báo cáo lại |

**Ngày đóng kỳ** là trạng thái/quy trình phê duyệt, **khác với ngày kết thúc kỳ** theo lịch. Không nên dùng thời điểm hoàn tất ETL làm bằng chứng rằng kỳ tài chính đã chốt.

### 6.2. Xử lý dữ liệu đến muộn

Ví dụ một đơn được xác nhận **31/03/2027 lúc 23:50** nhưng chỉ đồng bộ vào kho BI ngày **02/04/2027**:

- Với KPI **số đơn xác nhận theo ngày sự kiện**, đơn thuộc **31/03/2027, FY2027-P12**.
- Với chỉ số **số bản ghi được nạp trong ngày**, đơn thuộc **02/04/2027**.
- Với báo cáo tài chính, kỳ ghi nhận phụ thuộc **nghiệp vụ kế toán và chính sách đã phê duyệt**, không được suy ra chỉ từ ngày nạp.

Khi kỳ đã chốt, tổ chức phải xác định có **mở lại/điều chỉnh số kỳ cũ**, **ghi bút toán điều chỉnh trong kỳ mới** theo quy định, hay **tách bản đối chiếu**. Người xây dựng BI chỉ thực hiện quy tắc đã được thống nhất, không tự quyết chính sách kế toán.

### 6.3. Hai cách nhìn báo cáo cần phân biệt

- **Theo kỳ nghiệp vụ hiện biết:** Tính lại số của kỳ khi nhận thêm dữ liệu hoặc bản ghi sửa; phù hợp theo dõi vận hành nếu được cho phép.
- **Theo ảnh chụp tại thời điểm chốt (as-of/snapshot):** Tái hiện chính xác những gì người quản lý đã thấy hoặc đã phê duyệt vào ngày chốt.

Nếu cần giải thích “Vì sao báo cáo FY2027 gửi hôm 05/04 khác số đang mở hôm nay?”, hãy lưu phiên bản chốt, thời điểm trích xuất hoặc lịch sử thay đổi. Chỉ lưu số hiện tại trong dashboard có thể không đáp ứng nhu cầu kiểm toán.

## 7. Mô hình dữ liệu lịch dùng chung

Một hệ thống BI bền vững nên có **bảng ngày dùng chung (date dimension)** và bảng lịch làm việc theo phạm vi, thay vì để từng tệp Excel hoặc biểu đồ tự tính kỳ.

### 7.1. Bảng ngày và lịch tài chính

Ví dụ một số cột của bảng **dim_calendar_date**, trong đó một hàng đại diện cho **một ngày thuộc một phiên bản lịch cụ thể**:

| Trường | Giá trị ví dụ | Chú thích |
|---|---|---|
| calendar_id | FY_APR_END_YEAR | Mã quy ước năm tài chính bắt đầu tháng 4 |
| calendar_date | 2027-03-31 | Ngày địa phương, kiểu DATE |
| calendar_year | 2027 | Năm dương lịch |
| calendar_month | 3 | Tháng dương lịch |
| calendar_quarter | 1 | Quý dương lịch |
| fiscal_year | 2027 | Theo **năm kết thúc** |
| fiscal_quarter | 4 | Q4 tài chính |
| fiscal_period | 12 | P12 tài chính |
| fiscal_year_period | FY2027-P12 | Nhãn dùng để đọc |
| fiscal_period_start | 2027-03-01 | Ngày bắt đầu kỳ |
| fiscal_period_end_exclusive | 2027-04-01 | Ranh giới kết thúc, không bao gồm |
| calendar_version | 1 | Phiên bản của quy tắc |

**Ràng buộc dữ liệu:** Trong một phiên bản lịch, mỗi ngày phải xuất hiện đúng **một lần**; cặp **(calendar_id, calendar_version, calendar_date)** phải duy nhất. Lịch cần đủ phạm vi ngày trước/sau dữ liệu và kỳ kế hoạch.

Nếu toàn công ty chỉ có một lịch tài chính, triển khai có thể đơn giản hơn. Nếu nhiều đơn vị có năm tài chính khác nhau, không thể đặt một bộ cột fiscal_year chung rồi mặc định dùng được cho mọi đơn vị.

### 7.2. Bảng lịch làm việc

Bảng **dim_work_calendar_date** nên có khóa **(work_calendar_id, calendar_date)**, kèm cờ làm việc, giờ làm, lý do nghỉ, ngày làm bù và phiên bản. Khi có nhiều ca trong một ngày, hãy mô hình riêng **khung giờ/ca**, không cố nhét mọi ca vào một cờ làm việc duy nhất.

Các thực thể thường gặp:

~~~mermaid
flowchart LR
    A["Dấu thời gian gốc UTC"] --> B["Chuyển về múi giờ nghiệp vụ"]
    B --> C["Ngày sự kiện / ngày kinh doanh"]
    C --> D["Bảng lịch tài chính"]
    C --> E["Bảng lịch làm việc"]
    D --> F["KPI theo kỳ tài chính"]
    E --> G["SLA và ngày làm việc"]
    F --> H["Báo cáo / Dashboard BI"]
    G --> H
    I["Chính sách ghi nhận và chốt kỳ"] --> F
    J["Giám sát cập nhật và đối soát"] --> H
~~~

Sơ đồ là luồng khái niệm; dữ liệu ghi nhận tài chính có thể dùng một **ngày ghi nhận riêng** thay vì ngày xác nhận sự kiện.

### 7.3. Cách nối bảng để không nhân đôi số liệu

Giả sử bảng giao dịch có 1.000 dòng và bảng lịch có cùng một ngày xuất hiện trong ba lịch vùng khác nhau. Nếu chỉ nối **transaction_date = calendar_date**, mỗi giao dịch có thể thành ba dòng khi JOIN. Khi đó tổng doanh thu sẽ bị **nhân ba**.

Để tránh:

1. Xác định **mỗi dòng bảng lịch đại diện cho điều gì** (grain).
2. Khi nối theo lịch đa phiên bản, phải chọn **đúng calendar_id và calendar_version**, không chỉ ngày.
3. Với lịch làm việc, chọn lịch theo chi nhánh/quy trình được phê duyệt.
4. Kiểm tra số dòng và số tiền **trước/sau JOIN** để phát hiện nhân bản.
5. Kế hoạch theo kỳ phải ghép với thực tế đã **tổng hợp cùng cấp năm–kỳ–đơn vị**, không ghép kế hoạch tổng vào từng giao dịch.

Ví dụ SQL minh họa khi bảng sự kiện đã có **event_local_date** và chỉ dùng **một phiên bản lịch**:

~~~sql
SELECT
    d.fiscal_year,
    d.fiscal_period,
    SUM(f.order_value_vnd) AS order_value_vnd
FROM fact_confirmed_orders AS f
JOIN dim_calendar_date AS d
  ON d.calendar_date = f.event_local_date
 AND d.calendar_id = 'FY_APR_END_YEAR'
 AND d.calendar_version = 1
GROUP BY d.fiscal_year, d.fiscal_period
ORDER BY d.fiscal_year, d.fiscal_period;
~~~

Trường **order_value_vnd** ở đây là **giá trị đơn đã xác nhận**, không mặc nhiên là doanh thu kế toán. Công thức **event_local_date** phải được tính từ mốc sự kiện và múi giờ đúng trước khi thực hiện truy vấn.

## 8. Triển khai trên Excel và công cụ BI

### 8.1. Excel: xây bảng lịch chuẩn thay vì tính rời rạc

Giả sử bảng Excel tên **Calendar**, có cột **Date** chứa ngày hợp lệ và doanh nghiệp dùng FY bắt đầu tháng 4, **đặt tên FY theo năm kết thúc**. Các công thức minh họa:

| Cột | Công thức Excel trong bảng Calendar | Ý nghĩa |
|---|---|---|
| FiscalYear | =YEAR([@Date])+IF(MONTH([@Date])>=4,1,0) | Năm tài chính kết thúc |
| FiscalPeriod | =MOD(MONTH([@Date])-4,12)+1 | P01 đến P12 |
| FiscalQuarter | =ROUNDUP((MOD(MONTH([@Date])-4,12)+1)/3,0) | Q1 đến Q4 |
| IsWorkday | =AND(WEEKDAY([@Date],2)<=5,COUNTIF(Holidays[Date],[@Date])=0) | Thứ Hai–Sáu, loại các ngày trong bảng Holidays |

**Giả định cho IsWorkday:** Làm việc thứ Hai–Sáu và bảng **Holidays** đã có danh sách ngày nghỉ được phê duyệt. Công thức không bao gồm ngày làm bù, ca đêm hoặc nhiều lịch theo địa điểm; các trường hợp đó cần thêm quy tắc/bảng dữ liệu. Một số cấu hình Excel dùng dấu **chấm phẩy (;)** thay cho dấu phẩy trong công thức.

Các hàm **WORKDAY.INTL** và **NETWORKDAYS.INTL** có thể dùng để tính ngày đến hạn hoặc số ngày làm việc, với thông số cuối tuần và danh sách ngày nghỉ tương ứng. Lưu ý **NETWORKDAYS.INTL thường đếm cả ngày bắt đầu và kết thúc nếu đó là ngày làm việc**; hãy điều chỉnh theo định nghĩa SLA, không mặc định kết quả hàm là “số ngày đã trôi qua”.

Với báo cáo chính thức, nên có một bảng lịch được quản lý và cập nhật tập trung, sau đó dùng Power Query hoặc liên kết dữ liệu để các file Excel tham chiếu cùng quy tắc. Tránh sao chép công thức và danh sách ngày nghỉ theo cách không thể truy vết.

### 8.2. Power BI, Tableau, Looker

Dù triển khai bằng công cụ nào, tư duy dữ liệu giống nhau:

- Xây hoặc kết nối **bảng lịch chuẩn** và khai báo đúng khóa, quan hệ, thứ tự sắp xếp kỳ.
- Hiển thị **năm + kỳ**, ví dụ FY2028-P01; không sắp xếp các nhãn chỉ bằng thứ tự chữ cái.
- Cấu hình bộ lọc thời gian rõ **calendar** hay **fiscal**.
- Đồng bộ KPI ở lớp mô hình/ngữ nghĩa để các báo cáo dùng cùng công thức.
- Kiểm soát xử lý múi giờ ở nguồn/ETL hoặc lớp mô hình theo một cách nhất quán.
- Hiển thị **lần cập nhật**, **trạng thái chốt** và **phiên bản kỳ** khi cần.
- So sánh số tổng với dữ liệu nguồn hoặc báo cáo chốt, đặc biệt ở ranh giới kỳ.

Hàm dựng lịch và cách mô hình hóa có thể khác nhau tùy sản phẩm, cấu hình và phiên bản. Nhưng **quy ước nghiệp vụ phải độc lập với phần mềm**, được tài liệu hóa để có thể kiểm thử.

## 9. Ví dụ tính kỳ cho bộ dữ liệu giao dịch

Xét một bộ dữ liệu **giả định** của doanh nghiệp bán hàng tại Việt Nam. Đơn vị giá trị là **triệu đồng**. Chỉ số cần báo cáo là **giá trị các đơn được xác nhận**, phân kỳ theo **thời điểm xác nhận tại Asia/Ho_Chi_Minh**, với lịch tài chính từ 01/04 và đặt tên FY theo năm kết thúc.

| Đơn | Xác nhận tại Việt Nam | Hệ thống BI nhận bản ghi | Giá trị (triệu đồng) | Kỳ theo ngày xác nhận |
|---|---|---|---:|---|
| A | 31/03/2027 23:50 | 02/04/2027 09:00 | 120 | FY2027-P12 |
| B | 01/04/2027 00:10 | 01/04/2027 00:12 | 200 | FY2028-P01 |
| C | 01/04/2027 09:00 | 01/04/2027 09:05 | 80 | FY2028-P01 |
| D | 02/04/2027 11:00 | 02/04/2027 11:03 | 50 | FY2028-P01 |
| **Tổng** | | | **450** | |

Phân kỳ theo ngày xác nhận:

~~~text
FY2027-P12 = 120 triệu đồng

FY2028-P01 = 200 + 80 + 50
            = 330 triệu đồng

Tổng hai kỳ = 120 + 330 = 450 triệu đồng
~~~

**Giải thích các trường hợp quan trọng:**

- **Đơn A:** Được nạp ngày 02/04 nhưng xác nhận trước ranh giới 01/04; thuộc FY2027-P12 đối với KPI đang xét. Báo cáo ngày 01/04 chưa có A có thể phải cập nhật lại, tùy trạng thái chốt.
- **Đơn B:** Xác nhận 00:10 ngày 01/04 theo giờ Việt Nam, tương đương **17:10 ngày 31/03 UTC**; thuộc FY2028-P01. Lấy trực tiếp ngày UTC sẽ phân kỳ sai.
- **Đơn C và D:** Cùng kỳ FY2028-P01 dù nằm ở hai ngày khác nhau trong tháng.
- **Tổng 450:** Phải khớp tổng giá trị nguồn cho đúng bốn đơn sau khi ghép bảng ngày, nếu không có quy tắc loại trừ/điều chỉnh bổ sung.

Nếu chỉ số chuyển thành **doanh thu được ghi nhận**, cần thêm dữ liệu và chính sách ghi nhận doanh thu phù hợp. Không tự lấy 450 triệu đồng làm doanh thu kế toán.

### 9.1. Minh họa so sánh kế hoạch

Giả sử kế hoạch **giá trị đơn xác nhận** FY2028-P01 là **400 triệu đồng**, áp dụng cùng phạm vi bốn đơn minh họa trong kỳ P01 và cùng định nghĩa chỉ số.

~~~text
Thực tế FY2028-P01 = 330 triệu đồng
Kế hoạch FY2028-P01 = 400 triệu đồng
Chênh lệch = 330 - 400 = -70 triệu đồng
Tỷ lệ hoàn thành = 330 / 400 × 100% = 82,5%
~~~

Đây là **minh họa số học trên bộ dữ liệu nhỏ**, chưa phải kết quả cả tháng vì ví dụ chỉ có các đơn ngày 01–02/04. Khi hiển thị **82,5%**, phải gắn nhãn “tạm tính đến thời điểm dữ liệu” và cân nhắc so sánh với **kế hoạch lũy kế tương ứng**, không tự coi là kết quả hụt cả tháng.

### 9.2. Cùng một bộ dữ liệu, chọn ngày khác sẽ ra kết quả khác

Nếu báo cáo tính **số bản ghi BI nạp trong ngày** thay vì giá trị đơn theo ngày xác nhận, đơn A thuộc ngày 02/04. Điều đó **không** cho phép đổi kỳ của KPI xác nhận đơn; nó chỉ cho thấy hai chỉ số có **mốc thời gian khác nhau**.

Để giải thích chênh lệch, báo cáo nên có tên và định nghĩa đủ cụ thể, ví dụ:

- “Giá trị đơn xác nhận theo ngày xác nhận (giờ Việt Nam)”.
- “Số bản ghi đồng bộ vào BI theo ngày nạp”.
- “Doanh thu được ghi nhận theo kỳ tài chính đã chốt”.

## 10. Đối chiếu kỳ và so sánh cùng kỳ

Để so sánh đúng, phải xác nhận **những khoảng thời gian đang so sánh có tương đương về nghiệp vụ không**.

### 10.1. Tháng hiện tại so với tháng trước

Nếu tháng hiện tại mới đi qua 10 ngày và tháng trước đã kết thúc, so sánh trực tiếp tổng số dễ gây hiểu lầm. Có thể so sánh:

- 10 ngày đầu tháng hiện tại với 10 ngày đầu tháng trước.
- Các ngày làm việc đã qua với cùng số ngày làm việc tương ứng, nếu nhu cầu liên quan năng suất theo ngày làm.
- Thực tế lũy kế với **kế hoạch lũy kế** đã được phân bổ theo lịch kinh doanh.

Không tự chia kế hoạch tháng đều cho 30 ngày nếu doanh số có mùa vụ hoặc ngày nghỉ; quy tắc phân bổ cần được xác nhận.

### 10.2. Tăng trưởng cùng kỳ năm trước

Nên xác định so sánh theo **năm dương lịch**, **cùng kỳ tài chính**, **cùng tuần ISO** hay **cùng số ngày làm việc**. Với mô hình 4–4–5, một năm có tuần 53 cần quy tắc so sánh riêng; với tháng 2 phải xử lý năm nhuận theo yêu cầu.

Ví dụ: So FY2028-P01 với FY2027-P01 trong lịch tài chính tháng 4–3 là so **tháng 4/2027 với tháng 4/2026**, không phải tháng 1/2028 với tháng 1/2027.

### 10.3. Đối soát theo tổng và theo chi tiết

Một quy trình kiểm tra nên bao gồm:

1. **Tổng theo ngày:** Đối chiếu số tiền/số đơn với nguồn ở đúng múi giờ và đúng loại ngày.
2. **Tổng theo kỳ:** Tổng các ngày thuộc kỳ phải khớp số kỳ đó, không đếm trùng hay bỏ rơi ngày.
3. **Kỳ giáp ranh:** Kiểm tra bản ghi ngay trước, đúng tại và ngay sau thời điểm bắt đầu kỳ mới.
4. **Ngày đặc biệt:** Kiểm tra ngày cuối tháng, 29/02 năm nhuận, ngày nghỉ và ngày có ca qua nửa đêm.
5. **Dữ liệu đến muộn:** Thử một bản ghi phát sinh kỳ cũ nhưng nạp kỳ mới.
6. **Tách thực tế và kế hoạch:** Cùng định nghĩa KPI, đơn vị, lịch, phạm vi tổ chức và phiên bản kế hoạch.

Nếu số theo ngày khớp nhưng theo kỳ không khớp, ưu tiên kiểm tra **ánh xạ bảng lịch và khóa JOIN**. Nếu số theo kỳ thay đổi sau chốt, kiểm tra **chính sách điều chỉnh và trạng thái phiên bản báo cáo**.

## 11. Đặc tả quy ước lịch cho dự án BI

Trước khi phát hành báo cáo, nhóm BI nên có một bảng mô tả được người sở hữu nghiệp vụ phê duyệt:

| Nhóm yêu cầu | Ví dụ đặc tả cần thống nhất |
|---|---|
| Mã lịch tài chính | FY_APR_END_YEAR |
| Hiệu lực và phiên bản | V1, áp dụng từ kỳ đã được xác nhận |
| Năm tài chính | Bắt đầu 01/04; tên FY theo **năm kết thúc** |
| Phân kỳ | 12 kỳ theo tháng dương lịch; Q1 = P01–P03 |
| Múi giờ nghiệp vụ | Asia/Ho_Chi_Minh cho KPI bán hàng Việt Nam |
| Ngày của KPI | Đơn xác nhận theo confirmed_at; doanh thu theo ngày ghi nhận đã duyệt |
| Ranh giới kỳ | Bao gồm mốc bắt đầu, loại trừ mốc đầu kỳ tiếp theo |
| Lịch làm việc | Theo mã chi nhánh/quy trình; có nguồn ngày nghỉ được duyệt |
| Giờ cắt và SLA | Ghi rõ giờ nhận, nguyên tắc qua ngày và phạm vi áp dụng |
| Chốt và cập nhật | Kỳ tạm tính/chốt, lịch làm mới, xử lý giao dịch đến muộn |
| Người sở hữu | Tài chính cho quy ước tài chính; vận hành cho lịch làm việc/SLA |
| Kiểm thử chấp nhận | Ca giáp ranh, ngày nghỉ, năm nhuận, dữ liệu đến muộn, đối soát tổng |

**Các giá trị trong bảng chỉ là ví dụ.** Khi chưa chốt một mục như giờ cắt hoặc lịch nghỉ, hãy ghi nhận đó là **yêu cầu chưa quyết định**; không ngầm dùng mặc định của Excel hoặc Power BI để thay cho quyết định nghiệp vụ.

## 12. Những lỗi thường gặp

### Dùng tháng dương lịch để gọi quý tài chính

Ngày 15/01/2027 nằm trong **quý I dương lịch 2027** nhưng là **FY2027-Q4** theo lịch bắt đầu 01/04. Nếu dùng nhãn “Q1” trên dashboard mà không chỉ loại lịch, người dùng có thể hiểu sai cả xu hướng và kế hoạch.

### Chỉ lưu số kỳ P01 mà không lưu năm tài chính

P01 xuất hiện ở mọi năm tài chính. Ghép bảng kế hoạch theo P01 mà thiếu FY sẽ làm lẫn kỳ giữa các năm. Khóa kỳ nên có **mã lịch + năm tài chính + số kỳ**, cùng phiên bản khi cần.

### Lấy ngày nạp dữ liệu làm ngày nghiệp vụ

Bản ghi đến muộn không tự chuyển sang kỳ nạp. Hãy định nghĩa rõ KPI nào dùng ngày sự kiện, ngày ghi nhận hay ngày nạp.

### Cộng ngày làm việc bằng cách trừ hai ngày lịch

Hiệu hai ngày không tự loại trừ cuối tuần, ngày lễ hoặc giờ ngoài ca. Hãy dùng lịch công việc phù hợp và quy tắc đếm đã được thống nhất.

### Tính tỷ lệ dựa trên mẫu số của những khoảng thời gian khác nhau

Ví dụ lấy số đơn trễ trong tháng 4 chia cho tổng đơn trong cả quý làm “tỷ lệ giao trễ tháng 4” là không phù hợp. Cần thống nhất **ngày ghi nhận**, **cửa sổ thời gian** và **điều kiện vào mẫu số**.

### Nối bảng lịch khi khóa không duy nhất

Một ngày có nhiều dòng do lịch của nhiều vùng/chi nhánh. Nếu JOIN theo ngày đơn thuần, số liệu bị nhân. Phải nối bằng đầy đủ khóa lịch và kiểm tra số bản ghi sau JOIN.

### Chốt số nhưng không lưu thời điểm hoặc phiên bản

Báo cáo gửi lãnh đạo ngày chốt có thể khác dashboard xem một tuần sau. Nếu không lưu snapshot hoặc lịch sử sửa, khó giải thích khác biệt và truy vết quyết định.

## 13. Bài tập thực hành

**Bộ quy ước cho bài tập:** Năm tài chính bắt đầu 01/04, đặt tên theo **năm kết thúc**, 12 kỳ trùng tháng dương lịch; thời gian theo Asia/Ho_Chi_Minh. Văn phòng làm việc thứ Hai–thứ Sáu, không tính ngày nghỉ lễ; trừ khi câu hỏi nêu lịch nghỉ riêng, giả định không có ngày nghỉ khác. Quy tắc SLA trong bài tập: **không tính ngày tiếp nhận và hạn vào 16:00 ngày làm việc kế tiếp**.

### Bài 1 — Ánh xạ kỳ tài chính

Cho các ngày nghiệp vụ:

1. 31/12/2026.
2. 01/01/2027.
3. 31/03/2027.
4. 01/04/2027.

Hãy xác định **FY, quý tài chính và kỳ tài chính** của từng ngày.

### Bài 2 — Múi giờ và phân kỳ

Một giao dịch được xác nhận lúc **2027-03-31 17:30:00 UTC**. Theo giờ Việt Nam, giao dịch đó rơi vào ngày nào và kỳ tài chính nào? Có thuộc FY2027-P12 không?

### Bài 3 — SLA ngày làm việc

Một yêu cầu được tiếp nhận **thứ Sáu lúc 16:00**. Theo quy tắc SLA của bài, hạn xử lý là ngày nào nếu:

1. Thứ Hai là ngày làm việc bình thường.
2. Thứ Hai nghỉ theo lịch áp dụng và thứ Ba làm việc.

Giải thích tại sao không thể coi hạn đó luôn là sau 24 giờ.

### Bài 4 — Dữ liệu đến muộn

Đơn A trong mục 9 được xác nhận tối 31/03 nhưng BI chỉ nhận ngày 02/04. Người dùng báo lỗi vì dashboard FY2027-P12 xuất ngày 01/04 chưa chứa đơn A, còn khi mở ngày 03/04 thì đã chứa.

Hãy đề xuất **ít nhất ba thông tin/quy tắc** cần ghi để xác minh và giải thích sự khác biệt.

### Bài 5 — Kiểm tra tổng hợp

Từ bảng ở mục 9:

1. Giá trị đơn thuộc FY2027-P12 là bao nhiêu?
2. Giá trị đơn thuộc FY2028-P01 là bao nhiêu?
3. Nếu ghép mỗi giao dịch với ba dòng lịch khác nhau nhưng chỉ theo ngày, tổng 450 triệu đồng có thể bị thành bao nhiêu?
4. Cần điều kiện JOIN nào để tránh nhân bản?

### Gợi ý tự đối chiếu

**Bài 1:**

| Ngày | FY | Quý tài chính | Kỳ tài chính |
|---|---|---|---|
| 31/12/2026 | FY2027 | Q3 | P09 |
| 01/01/2027 | FY2027 | Q4 | P10 |
| 31/03/2027 | FY2027 | Q4 | P12 |
| 01/04/2027 | FY2028 | Q1 | P01 |

**Bài 2:** UTC 17:30 ngày 31/03 cộng 7 giờ bằng **00:30 ngày 01/04/2027** tại Việt Nam, nên giao dịch thuộc **FY2028-P01**, **không** thuộc FY2027-P12.

**Bài 3:** (1) **Thứ Hai lúc 16:00**; (2) **thứ Ba lúc 16:00**. SLA tính **ngày làm việc** và theo giờ hạn cố định, khác việc cộng 24 giờ vào thời điểm tiếp nhận.

**Bài 4:** Cần biết ít nhất **ngày xác nhận**, **ngày nạp**, **trạng thái chốt kỳ**, **lần làm mới và thời điểm xem**, **chính sách cập nhật số liệu hồi tố**, **snapshot/phiên bản báo cáo**. Nếu kỳ đã chốt, phải xem có quy trình điều chỉnh được duyệt hay không.

**Bài 5:** (1) **120 triệu đồng**; (2) **330 triệu đồng**; (3) Có thể bị nhân thành **1.350 triệu đồng**; (4) JOIN đầy đủ **ngày + calendar_id + calendar_version**, bảo đảm một dòng lịch phù hợp cho mỗi ngày và đơn vị áp dụng.

## Ghi nhớ để áp dụng

Một báo cáo BI đáng tin cậy cần thống nhất **ngày nghiệp vụ**, **múi giờ**, **lịch tài chính**, **lịch làm việc**, **ranh giới kỳ** và **cách chốt số**. Năm tài chính không mặc định trùng năm dương lịch; ngày làm việc không mặc định trùng ngày lịch; ngày nạp dữ liệu không mặc định là ngày phát sinh nghiệp vụ.

Khi thiết kế bảng tính hoặc dashboard, hãy bắt đầu bằng câu hỏi: **“Chỉ số này được gán vào kỳ nào, theo ngày và lịch nào, trong trạng thái chốt nào?”** Sau khi có định nghĩa được xác nhận, hãy đưa quy tắc vào bảng lịch và mô hình dữ liệu dùng chung, kiểm thử các ngày giáp ranh và đối soát trước khi phát hành.
