# Thống nhất tần suất cập nhật, độ trễ và thời hạn cung cấp

Trong dự án **Business Intelligence (BI)**, một báo cáo có số liệu đúng nhưng xuất hiện quá muộn vẫn có thể làm lỡ quyết định kinh doanh. Ngược lại, dashboard làm mới liên tục nhưng dữ liệu nguồn chưa kịp ghi nhận cũng có thể tạo cảm giác “thời gian thực” sai lệch.

Vì vậy, ở bước **thu thập nhu cầu báo cáo**, người phụ trách nghiệp vụ và đội dữ liệu cần thống nhất ít nhất ba cam kết riêng biệt:

1. **Tần suất cập nhật:** hệ thống thử lấy, tính toán hoặc làm mới dữ liệu bao nhiêu lần, vào những thời điểm nào?
2. **Độ trễ dữ liệu:** tại thời điểm xem báo cáo, dữ liệu đã phản ánh hoạt động đến mốc nào; cần bao lâu để một sự kiện từ nguồn xuất hiện ở báo cáo?
3. **Thời hạn cung cấp:** đến thời điểm cụ thể nào báo cáo phải sẵn sàng cho người dùng, qua kênh nào, với điều kiện chất lượng nào?

Bài học hướng tới việc chuyển các câu nói mơ hồ như “báo cáo mỗi sáng” hoặc “dashboard gần real-time” thành yêu cầu có thể thiết kế, đo lường và nghiệm thu khi triển khai bằng **Excel, Power BI, Tableau hoặc Looker**.

## 1. Phân biệt ba khái niệm cốt lõi

| Khái niệm | Câu hỏi cần trả lời | Đơn vị/mốc đo | Ví dụ yêu cầu rõ ràng |
|---|---|---|---|
| **Tần suất cập nhật** (*refresh frequency/cadence*) | Bao lâu chạy cập nhật một lần? | Mỗi 15 phút, hằng giờ, hằng ngày hoặc theo sự kiện | Làm mới mô hình lúc 08:00, 08:15, 08:30... trong giờ vận hành |
| **Độ trễ** (*latency/freshness*) | Dữ liệu mới đến đâu và mất bao lâu mới hiện lên? | Phút/giờ từ sự kiện, từ nguồn sẵn sàng hoặc từ mốc đóng kỳ | Tại mỗi lần kiểm tra, mốc dữ liệu đã được xử lý đầy đủ không quá 30 phút so với hiện tại |
| **Thời hạn cung cấp** (*delivery deadline*) | Chậm nhất lúc nào có bản báo cáo đủ điều kiện dùng? | Ngày, giờ, múi giờ, lịch làm việc | Báo cáo doanh thu ngày D phải được phát hành trước 08:00 ngày D+1, giờ Việt Nam |

**Tần suất không đồng nghĩa với độ tươi.** Một dashboard được tải lại mỗi 5 phút có thể vẫn hiển thị dữ liệu của 2 giờ trước nếu nguồn hoặc quy trình nạp bị đình trệ.

**Độ trễ không đồng nghĩa với thời hạn cung cấp.** Báo cáo của cả ngày D có thể được phát hành đúng 08:00 ngày D+1, nhưng mỗi giao dịch phát sinh từ sáng D đã “chờ” hơn một ngày. Không được gọi toàn bộ trường hợp này là “độ trễ sự kiện tối đa 8 giờ”: 8 giờ chỉ là khoảng từ **cuối kỳ D** đến **hạn phát hành**.

**Làm mới thành công cũng không đồng nghĩa với cung cấp thành công.** Dữ liệu đã nạp xong nhưng kiểm tra số liệu chưa đạt, báo cáo chưa được cấp quyền hoặc chưa gửi đúng người nhận thì vẫn chưa hoàn tất nghĩa vụ cung cấp đã thỏa thuận.

## 2. Nắm rõ các mốc thời gian trong luồng dữ liệu

Ví dụ một giao dịch bán hàng đi từ POS đến dashboard:

~~~text
Giao dịch phát sinh      Nguồn ghi nhận       BI nạp dữ liệu
     09:02                    09:03                09:08
       |                        |                    |
       +------ 1 phút ----------+                    |
                                +----- 5 phút -------+
                                                     |
                                                     v
                                             Xử lý và kiểm tra
                                                  09:12
                                                     |
                                                     v
                                             Báo cáo hiển thị
                                                  09:15
~~~

Trong ví dụ này, **độ trễ đầu cuối của giao dịch** là 09:15 − 09:02 = **13 phút**. Khoảng này có thể tách thành: 1 phút từ sự kiện đến nguồn, 5 phút từ nguồn đến bước nạp, 4 phút xử lý/kiểm tra, 3 phút đến khi hiển thị.

Khi thiết kế, nên đặt tên và ghi nhận riêng các mốc:

- **Event time:** thời điểm nghiệp vụ thật sự xảy ra.
- **Source available time:** thời điểm dữ liệu có thể đọc từ hệ thống nguồn.
- **Ingestion time:** thời điểm dữ liệu được đưa vào vùng nhận/staging.
- **Transform/validation complete time:** thời điểm xử lý và kiểm tra dữ liệu hoàn tất.
- **Publish/visible time:** thời điểm phiên bản đạt yêu cầu đã thực sự truy cập được trong báo cáo.
- **Covered-through time:** mốc cuối cùng của **khoảng dữ liệu được xác nhận đã xử lý đủ** theo phạm vi, chứ không đơn thuần là thời điểm của dòng mới nhất.

Không phải hệ thống nào cũng có đủ tất cả dấu thời gian. Khi thiếu mốc, phải chỉ rõ phần độ trễ nào đang đo được và phần nào chỉ là ước lượng.

### Độ trễ sự kiện và độ cũ dữ liệu là hai phép đo khác nhau

Giả sử lúc **10:15**, dashboard đã nạp một giao dịch lúc 10:10 nhưng vẫn **chưa nhận đủ** các sự kiện từ 09:40 đến 10:00. Nếu chỉ lấy thời điểm giao dịch mới nhất là 10:10, người xem có thể tưởng dữ liệu chậm 5 phút.

Nếu quy trình chỉ xác nhận đã xử lý đầy đủ đến **09:40**, thì:

> **Độ cũ có bảo đảm của dữ liệu** = thời điểm kiểm tra − mốc đã xử lý đầy đủ = 10:15 − 09:40 = **35 phút**.

Để dùng mốc bao phủ đáng tin, cần có cơ chế kiểm soát tính đầy đủ theo nguồn, ví dụ phân vùng đã chốt, số đếm/tổng kiểm soát, offset đã xác nhận, hoặc watermark có quy tắc xử lý sự kiện đến muộn. Không được tự suy rằng thời điểm mới nhất trong bảng là mốc xử lý đầy đủ.

Trong BI thực tế có thể gặp các loại trễ khác nhau:

| Thành phần | Nguyên nhân phổ biến | Điều có thể đo |
|---|---|---|
| Nguồn phát sinh → nguồn sẵn sàng | Ứng dụng đồng bộ chậm, giao dịch chưa hoàn tất | Phân phối thời gian ghi nhận trễ |
| Nguồn sẵn sàng → vùng nhận | Lịch trích xuất, mạng, API giới hạn | Độ trễ nạp dữ liệu |
| Vùng nhận → mô hình phân tích | Biến đổi, xử lý lịch sử, kiểm thử | Thời gian xử lý và kiểm tra |
| Mô hình → giao diện | Refresh semantic model, cache, quyền truy cập | Độ trễ hiển thị |
| Kết thúc kỳ → báo cáo chính thức | Đối soát, chốt sổ, phê duyệt | Thời gian phát hành sau đóng kỳ |

## 3. Chọn tần suất cập nhật theo quyết định kinh doanh

Không nên bắt đầu từ câu hỏi “công cụ cho phép refresh mấy lần?”. Hãy hỏi **ai cần quyết định gì**, thời hạn quyết định, độ trễ có thể chấp nhận và nguồn thực tế có dữ liệu nhanh đến mức nào.

| Tình huống | Nhu cầu quyết định | Cách cập nhật thường phù hợp | Lưu ý |
|---|---|---|---|
| Theo dõi đơn hàng đang xử lý | Điều phối vận hành trong ngày | Theo sự kiện hoặc mỗi 5–15 phút | Phải đo trễ thực tế từ sự kiện đến hiển thị |
| Theo dõi kết quả doanh thu ngày trước | Họp điều hành đầu ngày | Một lần chính thức mỗi sáng, có thể thêm bản tạm | Cần mốc đóng kỳ và kiểm tra số liệu |
| Báo cáo tồn kho chi tiết | Bổ sung hàng, kiểm soát thiếu hàng | Theo giờ, theo ca hoặc gần thời gian thực tùy quy trình | Nguồn nhập/xuất kho có thể cập nhật trễ |
| Tổng hợp biên lợi nhuận tháng | Quyết định tài chính và kế hoạch | Sau chốt sổ tháng | Không nên hứa số chính thức trước khi phân bổ chi phí hoàn tất |

Một lịch cập nhật phải ghi đủ **khoảng thời gian áp dụng**, **múi giờ**, **điểm bắt đầu chạy**, **điểm coi là thành công** và **cách xử lý lần chạy bỏ lỡ**.

Ví dụ, yêu cầu “mỗi 15 phút từ 08:00 đến 22:00, Asia/Ho_Chi_Minh” cần nói thêm lần chạy lúc 22:00 có thuộc lịch không; khoảng 22:00–08:00 có được dừng không; dữ liệu phát sinh ngoài khung giờ được xử lý khi nào. Với cập nhật theo sự kiện, phải nói rõ sự kiện kích hoạt, cách chống kích hoạt lặp và thời gian tối đa từ kích hoạt đến công bố.

### Hai cách tổ chức cập nhật phổ biến

- **Theo lô (batch):** chạy theo lịch, phù hợp báo cáo ngày/tuần/tháng hoặc nguồn chỉ xuất file định kỳ. Cần định nghĩa mốc dữ liệu đầu vào, lịch khởi chạy, thời gian xử lý và thời hạn công bố.
- **Liên tục/gần thời gian thực:** nạp theo sự kiện hoặc tăng dần, phù hợp vận hành cần phản ứng nhanh. Vẫn cần theo dõi backlog, độ trễ nguồn, cache và chi phí; “real-time” không có nghĩa độ trễ bằng 0.

Nếu công cụ BI chỉ làm mới phần hiển thị trong khi lớp dữ liệu phía dưới chưa nạp mới, tăng số lần refresh giao diện **không** tự giải quyết độ trễ.

## 4. Xác định rõ thời hạn cung cấp báo cáo

Thời hạn cần được mô tả như một **cam kết có thể kiểm chứng**, không chỉ là “sáng thứ Hai” hay “trong ngày”.

Một yêu cầu đầy đủ gồm:

1. **Kỳ số liệu:** ngày, tuần, tháng hoặc khoảng giờ nào; tính theo múi giờ nào.
2. **Mốc chốt dữ liệu nguồn:** đến lúc nào nguồn được xem là sẵn sàng để lập bản chính thức; các giao dịch đến muộn đi đâu.
3. **Hạn phát hành:** ngày/giờ cụ thể hoặc quy tắc lịch rõ ràng như 08:00 D+1, 12:00 ngày làm việc thứ năm của tháng sau.
4. **Định nghĩa “đã cung cấp”:** dashboard truy cập được, file nằm đúng thư mục, email gửi thành công, hay người nhận đã xác nhận?
5. **Tiêu chí chấp nhận:** kiểm tra đối soát, đủ danh sách chi nhánh, đơn vị tiền tệ, phân quyền và nội dung bắt buộc.
6. **Ngày nghỉ và sự cố:** lịch làm việc áp dụng, hạn thay thế, người thông báo và quy trình phát hành bản tạm.

Ví dụ: “Báo cáo doanh thu ngày D bao phủ các giao dịch từ **00:00:00 đến hết 23:59:59 ngày D**, theo **Asia/Ho_Chi_Minh**, phát hành bản kiểm tra đạt trước **08:00 ngày D+1**, bao gồm cả ngày nghỉ; người nhận là trưởng bộ phận kinh doanh; nguồn giao dịch đến sau thời điểm chốt được ghi vào danh sách điều chỉnh và xử lý trong bản cập nhật kế tiếp.”

Cần tránh dùng “D+1” mà không xác định đó là **ngày lịch** hay **ngày làm việc**. “Ngày làm việc thứ năm” cũng phải dùng cùng một lịch nghỉ đã thống nhất giữa các bên.

## 5. Ví dụ thống nhất yêu cầu: báo cáo doanh thu ngày

**Tình huống:** Nhà bán lẻ tổng hợp doanh thu của ngày **05/11/2026** cho cuộc họp lúc 08:30 ngày hôm sau. Người dùng cần báo cáo đáng tin để so sánh cửa hàng và nhóm hàng, không yêu cầu xem từng giao dịch ngay lúc phát sinh.

### Hợp đồng dữ liệu và thời gian được đề xuất

| Thành phần | Quy ước cho báo cáo mẫu |
|---|---|
| Chủ báo cáo | Trưởng bộ phận kinh doanh; đội BI phụ trách xử lý và công bố |
| Phạm vi | Doanh thu bán và hoàn theo cửa hàng, ngày phát sinh, đơn vị VND |
| Kỳ dữ liệu | 05/11/2026, từ 00:00:00 đến 23:59:59, Asia/Ho_Chi_Minh |
| Tần suất | Một bản chính thức mỗi ngày; chạy chuẩn bị hằng ngày lúc 02:00 |
| Nguồn sẵn sàng | Hệ thống bán hàng hoàn tất snapshot đến hết ngày D trước 01:30 D+1 |
| Kiểm tra chất lượng | Đối soát doanh thu bán, hoàn và số đơn theo quy tắc KPI; không có cửa hàng bắt buộc bị thiếu |
| Thời điểm phát hành dự kiến | 07:30 D+1 |
| **Hạn cung cấp** | **08:00 D+1**, kể cả cuối tuần, theo giờ Việt Nam |
| Độ trễ công bố tính từ đóng kỳ | Không quá 8 giờ sau khi ngày D kết thúc; chỉ số này **khác** độ trễ từng giao dịch |
| Kênh cung cấp | Dashboard dành cho người có quyền và thông báo hoàn tất đến nhóm sử dụng |
| Giao dịch đến muộn | Gắn cờ điều chỉnh sau snapshot, công bố thời điểm nhận và phát hành lại theo quy tắc đã thống nhất |

### Dòng thời gian mẫu

| Mốc (giờ Việt Nam) | Công việc | Kết quả cần đạt |
|---|---|---|
| 05/11 23:59:59 | Kết thúc kỳ số liệu D | Chốt phạm vi theo ngày nghiệp vụ |
| 06/11 01:30 | Snapshot nguồn sẵn sàng | Biết phiên bản và mốc nguồn đã lấy |
| 06/11 02:00 | Bắt đầu nạp/biến đổi | Ghi log mã lần chạy |
| 06/11 04:00 | Xử lý và đối soát xong | Có kết quả kiểm tra đạt hoặc lỗi cần xử lý |
| 06/11 07:30 | Phát hành bản đạt chất lượng | Người dùng có quyền truy cập và nhận thông báo |
| **06/11 08:00** | **Hạn cuối** | **Báo cáo sẵn sàng trước giờ họp** |

Nếu thực tế phát hành lúc **08:12**, báo cáo **trễ hạn 12 phút**, dù số liệu chính xác. Nếu phát hành lúc **07:30** nhưng thiếu một cửa hàng bắt buộc, báo cáo cũng **chưa đạt điều kiện cung cấp**. Nếu hoàn thành lúc **07:30** theo đúng kế hoạch, thời gian từ **cuối kỳ D** đến công bố xấp xỉ **7 giờ 30 phút**; không được dùng con số này làm độ trễ tối đa cho *tất cả giao dịch* trong ngày D.

Việc dữ liệu nguồn sẵn sàng lúc 01:30 là **giả định năng lực nguồn cần được xác nhận**. Nếu nguồn chỉ đóng sổ lúc 09:00, không thể cam kết báo cáo chính thức lúc 08:00 nếu không thay đổi phạm vi, bản tạm hoặc quy trình nguồn.

### Trường hợp dữ liệu đến muộn

Giả sử một khoản hoàn thuộc ngày 05/11 chỉ được đồng bộ vào nguồn lúc **09:10 ngày 06/11**, sau snapshot 01:30 và sau hạn phát hành 08:00. Hai bên cần chọn và ghi lại quy tắc rõ ràng:

- **Bản tại 08:00 là sơ bộ:** số liệu có thể thay đổi khi đồng bộ khoản hoàn; phải gắn nhãn “Sơ bộ”, ghi thời điểm dữ liệu và phát hành bản bổ sung vào thời điểm đã thỏa thuận.
- **Bản chính thức phải gồm tất cả dữ liệu đã chốt:** nếu không thể xác nhận nguồn đầy đủ trước 08:00, cần dời thời hạn hoặc thay đổi nguồn/quy trình chốt, không được âm thầm xem bản thiếu là bản chính thức.
- **Chính sách điều chỉnh kỳ trước:** nếu tổ chức cho phép chốt báo cáo trước khi giao dịch muộn đến, cần mô tả khoản hoàn được ghi nhận lại vào kỳ cũ hay kỳ hiện tại theo quy tắc kế toán/kinh doanh; phải duy trì dấu vết phiên bản.

Không có lựa chọn đúng cho mọi doanh nghiệp. Điểm quan trọng là người sử dụng biết **đang xem số liệu đến mốc nào**, có còn điều chỉnh hay không.

## 6. Chuyển yêu cầu thành chỉ tiêu đo lường được

Một cam kết thời gian đáng dùng cần có **đối tượng đo, công thức, ngưỡng, kỳ đánh giá và cách xử lý ngoại lệ**.

### Các chỉ tiêu nên theo dõi

| Chỉ tiêu | Cách tính hoặc kiểm tra | Ý nghĩa |
|---|---|---|
| **Khoảng giữa các lần cập nhật thành công** | Chênh lệch giữa hai lần refresh thành công liên tiếp | Có giữ được nhịp cập nhật không? |
| **Độ trễ sự kiện đầu cuối** | Thời điểm hiển thị − thời điểm sự kiện, với cùng chuẩn thời gian | Một sự kiện mất bao lâu để xuất hiện? |
| **Độ cũ dữ liệu tại thời điểm kiểm tra** | Thời điểm kiểm tra − mốc dữ liệu được xác nhận đầy đủ | Dashboard có bao phủ dữ liệu đủ mới không? |
| **Thời gian phát hành sau đóng kỳ** | Thời điểm phát hành − thời điểm kết thúc kỳ | Báo cáo kỳ được công bố sau khi kết kỳ bao lâu? |
| **Tỷ lệ cung cấp đúng hạn và đạt chất lượng** | Số kỳ/lần chạy được phát hành trước hạn **và** kiểm tra đạt ÷ tổng số kỳ/lần chạy phải cung cấp | Người dùng thực nhận được bao nhiêu báo cáo đúng cam kết? |
| **Tỷ lệ lần cập nhật đạt ngưỡng độ cũ** | Số lần kiểm tra có độ cũ ≤ ngưỡng ÷ tổng số lần kiểm tra thuộc phạm vi | Dashboard có đủ mới trong khoảng vận hành không? |

Ví dụ: dashboard phải có độ cũ dữ liệu **không quá 30 phút tại ít nhất 95% số lần đo**, đo mỗi 5 phút trong khoảng **08:00–22:00 Asia/Ho_Chi_Minh**, tính theo mốc xử lý đầy đủ. Trong 200 lần đo hợp lệ, có 194 lần đạt ngưỡng:

- Tỷ lệ đạt = 194 / 200 × 100% = **97%** → **đạt mục tiêu 95%**.
- Vẫn có 6 lần trễ; cần ghi nhận, điều tra và hiển thị tình trạng khi nó ảnh hưởng quyết định.

Ví dụ khác: trong tháng có 22 kỳ báo cáo phải giao, 21 kỳ được phát hành trước hạn và đạt kiểm tra, một kỳ chậm. Tỷ lệ đúng hạn = **21/22 ≈ 95,45%**. Việc chọn ngưỡng SLA/SLO, chẳng hạn 95%, 99% hay 100%, phải do các bên thỏa thuận theo mức độ quan trọng, không tự áp một ngưỡng chung cho mọi báo cáo.

**SLA** thường là cam kết dịch vụ giữa bên cung cấp và bên sử dụng; **SLO** là mục tiêu vận hành đo được; **SLI** là chỉ số thực tế để đánh giá mục tiêu. Trong dự án nội bộ, có thể bắt đầu bằng thỏa thuận về SLI/SLO và trách nhiệm, rồi hình thành SLA khi cần.

### Trường cần lưu trong nhật ký cập nhật

Một bản ghi theo lần chạy hoặc phiên bản báo cáo nên có các thuộc tính tương đương:

~~~text
report_id
reporting_period_start
reporting_period_end
source_snapshot_at
covered_through_at
refresh_started_at
refresh_completed_at
quality_check_status
published_at
delivery_due_at
delivery_status
report_version
failure_reason
~~~

Các cột thời gian nên lưu nhất quán theo UTC hoặc kèm múi giờ, rồi chuyển sang **Asia/Ho_Chi_Minh** khi hiển thị/đối chiếu hạn của ví dụ. Không so trực tiếp chuỗi thời gian khác múi giờ, và không sử dụng thời điểm refresh hoàn thành thay cho thời điểm phát hành nếu bước phát hành còn riêng.

Trong **Excel**, có thể dùng Power Query để lấy bảng nhật ký và công thức kiểm tra đúng hạn; trong **Power BI, Tableau hoặc Looker**, có thể hiển thị độ cũ dữ liệu, tỷ lệ đúng hạn, lịch sử lần chạy và nguyên nhân chậm trên dashboard giám sát BI.

## 7. Quy trình làm rõ và chốt yêu cầu với các bên

Một buổi khảo sát tốt nên tạo ra các quyết định kiểm chứng được thay vì chỉ ghi “cần báo cáo nhanh”.

### Bước 1 — Làm rõ quyết định và người dùng

Hỏi: “Báo cáo dùng để quyết định việc gì? Quyết định diễn ra lúc nào? Nếu số liệu muộn 30 phút hoặc một ngày thì hậu quả là gì?” Phân biệt nhóm vận hành cần theo dõi trong ca với quản lý chỉ xem báo cáo vào giờ họp.

### Bước 2 — Xác định kỳ, mốc cắt và định nghĩa KPI

Chốt ngày/giờ theo múi giờ, sự kiện được tính, điều kiện giao dịch hợp lệ, thời điểm ghi nhận hoàn/huỷ, danh sách đơn vị bắt buộc, quy tắc chốt kỳ và điều chỉnh lịch sử. Độ mới của báo cáo chỉ có ý nghĩa khi **phạm vi dữ liệu** đã rõ.

### Bước 3 — Kiểm tra năng lực nguồn và đường truyền dữ liệu

Xác nhận nguồn cập nhật bao lâu một lần, có API/bản xuất theo lịch không, thời điểm chốt sổ, dữ liệu có về muộn không và mức ổn định của các phụ thuộc. Kiểm tra cả khả năng refresh của công cụ và giới hạn tài nguyên; không hứa lịch vượt quá năng lực vận hành đã được xác nhận.

### Bước 4 — Thống nhất ba cam kết và tiêu chí nghiệm thu

Ghi rõ tần suất; mốc dữ liệu phải bao phủ/độ trễ cho phép; hạn phát hành và định nghĩa thành công. Nêu ngưỡng đo, lịch đánh giá, ai nhận thông báo và ai duyệt khi thay đổi yêu cầu.

### Bước 5 — Xác định phương án trễ hạn hoặc thiếu dữ liệu

Quy định giờ cảnh báo, người xử lý, thời gian thông báo, nơi xem tình trạng, khi nào dùng bản trước đó hoặc bản sơ bộ. **Không tự động gắn nhãn “đã cập nhật” cho phiên bản cũ**, và không công bố số liệu không qua kiểm tra như số liệu chính thức.

### Bước 6 — Thử nghiệm và ký xác nhận

Chạy thử qua vài kỳ đại diện, có cả ngày nghỉ, giờ cao điểm hoặc kỳ có dữ liệu đến muộn. Đối chiếu dấu thời gian, khả năng truy cập và tiêu chí chất lượng với văn bản yêu cầu. Sau đó người phụ trách kinh doanh và kỹ thuật cùng chấp nhận cam kết, ghi phiên bản và ngày hiệu lực.

## 8. Mẫu đặc tả yêu cầu thời gian cho một báo cáo

Khi ghi vào biên bản khảo sát hoặc tài liệu đặc tả BI, có thể dùng mẫu sau. Các giá trị là **minh họa** và cần thay bằng thỏa thuận thực tế:

| Trường | Giá trị mẫu |
|---|---|
| Tên báo cáo | Doanh thu bán hàng ngày |
| Quyết định hỗ trợ | Họp điều hành và so sánh kết quả cửa hàng |
| Người sử dụng/chủ nghiệp vụ | Trưởng bộ phận kinh doanh |
| Kỳ số liệu | Ngày D theo Asia/Ho_Chi_Minh |
| Tần suất chạy | Hằng ngày 02:00; phát hành một bản đạt chất lượng mỗi ngày |
| Mốc sẵn sàng của nguồn | Snapshot của ngày D trước 01:30 D+1 |
| Độ trễ cam kết | Phát hành không quá 8 giờ sau khi đóng kỳ D; đo riêng độ trễ giao dịch nếu nghiệp vụ yêu cầu |
| Hạn cung cấp | Trước 08:00 D+1, tính theo ngày lịch |
| Kênh và điều kiện nhận | Dashboard truy cập được và thông báo gửi nhóm người nhận; số liệu đối soát đạt |
| Quy tắc dữ liệu đến muộn | Gắn cờ, ghi nhận nguyên nhân và cập nhật ở phiên bản kế tiếp theo quy tắc được duyệt |
| Ngoại lệ | Khi nguồn trễ hoặc kiểm tra thất bại, thông báo tình trạng, mốc dữ liệu và thời điểm dự kiến phát hành lại |
| Chủ xử lý sự cố | Điều phối BI; chủ hệ thống nguồn xác minh thiếu dữ liệu; chủ nghiệp vụ duyệt phương án bản tạm |
| Nhật ký nghiệm thu | Mã phiên bản, nguồn snapshot, mốc bao phủ, kết quả kiểm tra, thời điểm phát hành và hạn giao |

Nếu cần triển khai dashboard vận hành theo 15 phút, hãy tạo **một đặc tả khác** cho dashboard đó, không bê nguyên SLA của báo cáo chốt ngày sang luồng vận hành.

## 9. Giám sát, thông báo và xử lý vi phạm

Một cơ chế phục vụ người dùng có thể dùng các mức như sau đối với báo cáo ngày có hạn **08:00**:

| Mốc | Hoạt động | Người chịu trách nhiệm |
|---|---|---|
| 06:30 | Kiểm tra dữ liệu nguồn và kết quả đối soát; nhận biết sớm nguy cơ trễ | Đội BI |
| 07:00 | Nếu dữ liệu chưa đủ/kiểm tra lỗi, mở sự cố và liên hệ chủ nguồn | BI và đội hệ thống nguồn |
| 07:45 | Nếu có nguy cơ lỡ hạn, thông báo người sử dụng về trạng thái và phương án thay thế | Chủ báo cáo/BI |
| 08:00 | Kiểm tra yêu cầu đã hoàn tất hay vi phạm; ghi lại thời điểm thực tế | BI |
| Sau xử lý | Phát hành bản đạt điều kiện và ghi nguyên nhân, số phút trễ, biện pháp ngăn lặp | Đơn vị liên quan |

Các mốc này là **kịch bản vận hành mẫu**, cần được điều chỉnh theo thỏa thuận chính thức. Khi lỗi xảy ra, bản đang hiển thị nên cho biết **phiên bản, thời điểm làm mới, mốc bao phủ, trạng thái đầy đủ và cảnh báo** nếu chưa đạt mục tiêu. Nhờ đó, người dùng có thể quyết định có đủ cơ sở để ra quyết định ngay hay cần đợi bản đã xác minh.

### Các lỗi đặc tả thường gặp

| Cách nói mơ hồ hoặc sai | Vì sao gây tranh cãi | Cách viết có thể nghiệm thu |
|---|---|---|
| “Cập nhật liên tục” | Không có chu kỳ, phạm vi hay ngưỡng trễ | “Cập nhật theo sự kiện; 95% sự kiện hợp lệ hiển thị trong 5 phút, đo trong giờ vận hành” |
| “Có báo cáo sáng hôm sau” | Không biết 07:00 hay 11:00; ngày nghỉ ra sao | “Phát hành trước 08:00 D+1 theo giờ Việt Nam, kể cả cuối tuần” |
| “Dữ liệu real-time” | Dễ nhầm refresh giao diện với dữ liệu mới | “Độ cũ theo mốc được xác nhận đầy đủ ≤ 30 phút trong 95% lần đo” |
| “Refresh thành công là xong” | Có thể thiếu dữ liệu, lỗi quyền hoặc chưa công bố | “Đã công bố phiên bản kiểm tra đạt và người dùng có quyền truy cập trước hạn” |
| “Báo cáo tháng ngày mùng 5” | Không nói ngày lịch hay ngày làm việc, thiếu giờ | “Trước 12:00 ngày làm việc thứ năm của tháng kế tiếp theo lịch nghỉ đã phê duyệt” |
| “Giao dịch về muộn sẽ tự cập nhật” | Không rõ sửa KPI lịch sử hay thay bản cũ | “Cập nhật theo lịch sửa đổi đã thỏa thuận, có phiên bản và nhật ký chênh lệch” |

## 10. Bài tập thực hành và tự đối chiếu

### Bài 1 — Đọc đúng ba yêu cầu

Một dashboard đơn hàng đặt lịch refresh **mỗi 15 phút**. Lúc **10:15**, lần refresh đã hoàn tất, nhưng mốc dữ liệu được xác nhận đã xử lý đầy đủ là **09:40**. Yêu cầu của nghiệp vụ là độ cũ dữ liệu **không quá 30 phút**.

Hãy cho biết: (a) tần suất cập nhật; (b) độ cũ tại 10:15; (c) lần kiểm tra này có đạt ngưỡng không; (d) tại sao không thể dựa chỉ vào trạng thái “refresh thành công”.

### Bài 2 — Đánh giá thời hạn cung cấp

Báo cáo doanh thu ngày 05/11/2026 phải được cung cấp trước **08:00 ngày 06/11/2026** theo giờ Việt Nam, với đủ cửa hàng và kiểm tra chất lượng đạt. Bản đầu tiên được công bố lúc **07:45** nhưng thiếu một cửa hàng; bản đủ và đạt kiểm tra chỉ được công bố lúc **08:12**.

Hãy xác định thời điểm hoàn tất nghĩa vụ cung cấp và số phút trễ. Nếu nhóm kỹ thuật báo “đúng hạn vì đã có file lúc 07:45”, bạn sẽ phản hồi dựa trên điều khoản nào?

### Bài 3 — Viết lại yêu cầu mơ hồ

Người quản lý nói: “Tôi muốn xem tồn kho gần real-time, còn doanh thu cuối tháng cứ gửi đầu tháng sau”. Hãy nêu **ít nhất sáu thông tin cần hỏi** để chuyển phát biểu này thành yêu cầu có thể đo và xác nhận. Chỉ ra hai điểm thường phải thương lượng với chủ hệ thống nguồn.

### Đáp án/gợi ý đối chiếu

- **Bài 1:** (a) 15 phút/lần; (b) 10:15 − 09:40 = **35 phút**; (c) **không đạt** ngưỡng 30 phút; (d) hoàn tất quy trình refresh không chứng minh dữ liệu đã bao phủ đủ đến mốc yêu cầu.
- **Bài 2:** Nghĩa vụ chỉ được hoàn tất lúc **08:12**, khi vừa có quyền truy cập vừa có số liệu đủ và kiểm tra đạt; trễ **12 phút**. File 07:45 chưa thỏa **điều kiện chất lượng/phạm vi**, nên không được tính là phát hành hợp lệ theo cam kết.
- **Bài 3:** Có thể hỏi người dùng và quyết định cần hỗ trợ; kỳ thời gian; mốc số liệu; định nghĩa “gần real-time” bằng số phút và tỷ lệ đạt; giờ vận hành; lịch refresh; ngày/giờ gửi báo cáo tháng; lịch ngày nghỉ; dữ liệu nào cần chốt; cách xử lý sửa số liệu; kênh bàn giao; người phê duyệt; ngưỡng kiểm tra và ngoại lệ. Hai điểm thường phải thương lượng là **tốc độ nguồn thực sự cung cấp dữ liệu** và **thời gian chốt/đối soát để xuất bản số chính thức**.

**Ghi nhớ:** Một yêu cầu BI đáng triển khai phải xác định **cập nhật khi nào**, **bao phủ dữ liệu đến đâu**, và **báo cáo đạt điều kiện được cung cấp chậm nhất lúc nào**. Chỉ khi cả ba mốc có công thức đo, múi giờ, phạm vi và người chịu trách nhiệm, đội BI mới có thể chọn phương án nạp dữ liệu, lập lịch, xây dashboard và vận hành báo cáo đáng tin cậy.
