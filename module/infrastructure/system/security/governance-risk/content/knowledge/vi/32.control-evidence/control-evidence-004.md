# Evidence timestamp

Evidence timestamp (dấu thời gian của bằng chứng) là thông tin ghi nhận thời điểm một sự kiện xảy ra, được quan sát, thu thập, tiếp nhận, xử lý, xác minh hoặc lưu trữ. Trong quản trị an toàn thông tin, timestamp giúp đặt bằng chứng vào đúng bối cảnh thời gian, dựng lại trình tự sự kiện, kiểm tra việc thực hiện kiểm soát và chứng minh một hành động đã diễn ra trong khoảng thời gian cần xem xét.

Trong module **SECURITY_GOVERNANCE_RISK**, timestamp là một thuộc tính quan trọng của bằng chứng kiểm soát. Một bản ghi có nội dung đúng nhưng không rõ thời điểm, múi giờ, nguồn đồng hồ hoặc cách thu thập có thể khó sử dụng để chứng minh kiểm soát được thực hiện đúng hạn. Ngược lại, một timestamp nhìn có vẻ chính xác đến mili giây cũng chưa đủ đáng tin nếu đồng hồ nguồn sai, dữ liệu có thể bị sửa hoặc thời điểm được ghi không phản ánh sự kiện cần chứng minh.

Một hồ sơ bằng chứng tốt cần làm rõ **thời điểm nào được ghi nhận, đồng hồ nào tạo ra thời điểm đó, timestamp có độ chính xác và độ tin cậy ra sao, dữ liệu có được bảo toàn hay không và người đánh giá có thể xác minh bằng cách nào**.

## 1. Timestamp có vai trò gì trong bằng chứng?

Timestamp cung cấp ngữ cảnh thời gian để người đánh giá hiểu khi nào một hành động hoặc trạng thái được ghi nhận. Nó giúp trả lời các câu hỏi:

- Sự kiện hoặc hoạt động kiểm soát xảy ra khi nào?
- Bằng chứng được thu thập và đưa vào kho lưu trữ lúc nào?
- Bằng chứng có thuộc đúng kỳ đánh giá không?
- Hành động có được thực hiện trước thời hạn hoặc sau khi phê duyệt không?
- Các bản ghi từ nhiều hệ thống có thể được đối chiếu theo cùng một mốc thời gian không?
- Bằng chứng có bị tạo, sửa, xuất hoặc xác minh sau thời điểm được khai báo không?
- Có thể dựng lại trình tự sự kiện khi điều tra hoặc kiểm toán không?

Ví dụ, tổ chức cần chứng minh quyền truy cập của nhân viên nghỉ việc đã được thu hồi đúng thời hạn. Một báo cáo chỉ ghi trạng thái tài khoản hiện tại là Disabled chưa đủ cho thấy tài khoản được thu hồi khi nào. Nhật ký cần thể hiện thời điểm nhận thông báo nghỉ việc, thời điểm yêu cầu thu hồi, thời điểm hệ thống thực hiện và thời điểm xác minh kết quả.

Timestamp cũng hỗ trợ kiểm tra tính kịp thời của kiểm soát. Một bản vá được triển khai sau thời hạn yêu cầu vẫn có thể là bằng chứng về hành động khắc phục, nhưng timestamp cho thấy kiểm soát đã bị trễ và cần được đánh giá theo tiêu chí tương ứng.

## 2. Phân biệt các mốc thời gian trong vòng đời bằng chứng

Một sự kiện có thể đi qua nhiều hệ thống và nhiều bước xử lý. Không nên dùng một trường timestamp chung để đại diện cho tất cả các mốc.

Các mốc thường gặp:

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time | Thời điểm sự kiện thực tế được hệ thống nguồn ghi nhận | Người dùng đăng nhập lúc 09:15 |
| Observed time | Thời điểm cảm biến hoặc công cụ quan sát sự kiện | EDR phát hiện hành vi lúc 09:15:03 |
| Collected time | Thời điểm người hoặc công cụ thu thập bằng chứng | Nhân viên xuất log lúc 10:05 |
| Ingested/received time | Thời điểm hệ thống nhận dữ liệu | SIEM nhận log lúc 09:15:05 |
| Processed time | Thời điểm dữ liệu được phân tích hoặc chuyển đổi | Quy tắc tương quan chạy lúc 09:16 |
| Exported time | Thời điểm tạo bản xuất phục vụ rà soát | Báo cáo được xuất lúc 11:30 |
| Verified time | Thời điểm người rà soát kiểm tra hoặc xác minh | Kiểm tra mẫu hoàn tất lúc 14:00 |
| Stored time | Thời điểm bằng chứng được lưu vào kho hồ sơ | Hồ sơ được lưu lúc 14:12 |

Các mốc này có thể cách nhau vài mili giây hoặc nhiều ngày. Ví dụ, log được tạo tại máy chủ vào buổi sáng nhưng chỉ được thu thập vào cuối ngày. Nếu chỉ nhìn collected time, người đánh giá có thể nhầm rằng sự kiện xảy ra vào thời điểm thu thập.

Khi thiết kế hồ sơ, cần ghi rõ ý nghĩa từng trường. Tránh các tên mơ hồ như time, date hoặc timestamp nếu không có định nghĩa đi kèm.

## 3. Event time và processing time

Hai khái niệm thường bị nhầm là thời điểm sự kiện và thời điểm hệ thống xử lý dữ liệu.

**Event time** là thời điểm sự kiện xảy ra hoặc được nguồn ghi nhận. **Processing time** là thời điểm hệ thống xử lý bản ghi đó. Trong hệ thống phân tán, processing time có thể muộn hơn event time do mạng chậm, hàng đợi, mất kết nối hoặc xử lý theo lô.

Ví dụ:

- Máy chủ ghi nhận đăng nhập lúc 08:30:00.
- Agent gửi log lúc 08:30:02.
- SIEM nhận log lúc 08:30:04.
- Quy tắc phát hiện phân tích lúc 08:31:10.
- Chuyên viên SOC mở cảnh báo lúc 08:35:00.

Nếu báo cáo chỉ ghi thời điểm cảnh báo được mở, người đọc có thể đánh giá sai thời gian phát hiện và phản ứng. Cần giữ các mốc riêng để đo độ trễ và kiểm tra SLA.

Với bằng chứng kiểm soát, cần chọn mốc phù hợp với câu hỏi kiểm toán. Khi kiểm tra việc thực hiện rà soát quyền, event time có thể là thời điểm người rà soát xác nhận; collected time là lúc hồ sơ được thu thập; verified time là lúc người kiểm tra xác minh bằng chứng.

## 4. Timestamp không tự chứng minh sự kiện là đúng

Timestamp chỉ là dữ liệu về thời gian do một nguồn tạo ra hoặc gắn vào. Nó không tự chứng minh nội dung sự kiện là chính xác, nguồn dữ liệu là đáng tin hay bản ghi chưa bị sửa.

Một bản ghi có thể có timestamp hợp lệ về cú pháp nhưng vẫn không đáng tin nếu:

- Đồng hồ của hệ thống nguồn bị lệch.
- Người dùng hoặc quản trị viên có thể thay đổi thời gian hệ thống.
- Log có thể bị sửa hoặc xóa mà không để lại dấu vết.
- Timestamp được gán khi nhập dữ liệu thay vì khi sự kiện xảy ra.
- Múi giờ bị bỏ qua hoặc chuyển đổi sai.
- Dữ liệu được sao chép từ một nguồn không rõ xuất xứ.
- Công cụ thu thập không ghi lại thời điểm và phương pháp lấy dữ liệu.

Do đó, timestamp cần được đánh giá cùng nguồn gốc, tính toàn vẹn, quyền truy cập, nhật ký kiểm toán, phương pháp thu thập và chuỗi bàn giao bằng chứng.

## 5. UTC, múi giờ và cách biểu diễn thời gian

Các hệ thống có thể chạy ở nhiều quốc gia, vùng địa lý hoặc môi trường đám mây. Để đối chiếu, tổ chức cần quy ước cách biểu diễn thời gian rõ ràng.

UTC (Coordinated Universal Time) là mốc thời gian tham chiếu phổ biến để lưu trữ và trao đổi giữa các hệ thống. Khi ghi timestamp theo UTC, ký hiệu Z ở cuối biểu thị offset bằng 00:00.

Ví dụ:

~~~text
2026-12-03T02:15:30Z
~~~

Thời điểm tương đương ở múi giờ Việt Nam UTC+07:00:

~~~text
2026-12-03T09:15:30+07:00
~~~

Hai chuỗi trên biểu diễn cùng một thời điểm. Nếu chỉ ghi 09:15:30 mà không có múi giờ, người đọc không thể biết đó là giờ Việt Nam, UTC hay giờ địa phương của máy chủ.

Quy ước nên áp dụng:

- Lưu thời điểm chuẩn hóa theo UTC khi hệ thống và định dạng cho phép.
- Giữ lại offset hoặc múi giờ nguồn khi cần truy xuất bối cảnh ban đầu.
- Hiển thị giờ địa phương cho người dùng theo múi giờ đã xác định.
- Không bỏ thông tin múi giờ khi xuất báo cáo hoặc trao đổi bằng tệp.
- Ghi rõ định dạng và quy tắc chuyển đổi trong tài liệu vận hành.

Với hệ thống dùng nhiều múi giờ, nên lưu thêm định danh vùng thời gian như Asia/Ho_Chi_Minh nếu nghiệp vụ cần diễn giải lịch địa phương. Offset cố định cho biết chênh lệch tại một thời điểm, còn tên vùng thời gian hỗ trợ áp dụng quy tắc lịch sử hoặc quy tắc thay đổi giờ địa phương.

## 6. Định dạng timestamp nên dùng

Định dạng cần rõ ràng, có thể phân tích tự động và tránh cách viết gây nhầm lẫn.

ISO 8601 là họ tiêu chuẩn biểu diễn ngày và giờ. RFC 3339 định nghĩa một profile timestamp thường dùng trong trao đổi dữ liệu Internet.

Ví dụ timestamp có UTC:

~~~text
2026-12-03T02:15:30Z
~~~

Ví dụ có offset:

~~~text
2026-12-03T09:15:30+07:00
~~~

Ví dụ có phần giây thập phân:

~~~text
2026-12-03T02:15:30.456Z
~~~

Không nên dùng định dạng ngày mơ hồ như 03/12/26 vì có thể được hiểu là ngày 3 tháng 12 hoặc ngày 12 tháng 3 tùy quy ước. Nên dùng năm bốn chữ số và thứ tự năm-tháng-ngày trong dữ liệu trao đổi.

Nếu dùng Unix epoch, cần ghi rõ đơn vị:

~~~text
1796264130       # epoch seconds
1796264130456    # epoch milliseconds
~~~

Giá trị epoch không tự cho biết người dùng đang xem theo múi giờ nào. Hệ thống cần quy định đơn vị, độ chính xác và cách chuyển đổi.

## 7. Độ chính xác, độ phân giải và độ tin cậy

Ba khái niệm này cần được phân biệt:

- **Precision (độ phân giải/độ chi tiết):** mức chi tiết timestamp có thể biểu diễn, ví dụ đến giây, mili giây hoặc micro giây.
- **Accuracy (độ chính xác):** mức gần đúng của thời gian được ghi so với thời điểm tham chiếu đáng tin cậy.
- **Reliability (độ tin cậy):** mức có thể dựa vào timestamp trong bối cảnh cụ thể, xét nguồn đồng hồ, cách đồng bộ, quyền thay đổi và bằng chứng hỗ trợ.

Ví dụ, hệ thống ghi thời gian đến micro giây nhưng đồng hồ lệch 90 giây so với UTC. Timestamp có precision cao nhưng accuracy thấp. Ngược lại, thiết bị chỉ ghi đến giây nhưng được đồng bộ tốt và có quy trình bảo vệ có thể đủ tin cậy cho việc chứng minh một cuộc rà soát được thực hiện trong ngày.

Không nên suy ra độ chính xác chỉ từ số chữ số sau dấu thập phân. Nếu cần đánh giá nghiêm ngặt, hãy ghi cả độ lệch đồng hồ ước lượng, nguồn thời gian và thời điểm kiểm tra đồng bộ.

## 8. Clock drift, clock skew và sai lệch thời gian

Đồng hồ của máy tính và thiết bị có thể sai lệch theo thời gian. Các thuật ngữ thường gặp:

- **Clock drift:** tốc độ đồng hồ thực tế lệch so với tốc độ tham chiếu, khiến sai lệch tích lũy.
- **Clock skew:** chênh lệch thời gian giữa hai đồng hồ tại cùng một thời điểm.
- **Clock offset:** độ lệch của một đồng hồ so với nguồn tham chiếu tại thời điểm đo.
- **Jitter:** mức biến động của độ trễ hoặc độ lệch trong các lần đo.

Sai lệch có thể do phần cứng, cấu hình, mạng, nguồn đồng bộ không ổn định, máy ảo tạm dừng, thiết bị ngoại tuyến hoặc thay đổi thủ công. Trong môi trường cloud và container, thời gian có thể được kế thừa từ máy chủ nền nhưng vẫn cần kiểm tra hành vi thực tế của từng workload.

Sai lệch nhỏ có thể gây nhầm lẫn khi đối chiếu các sự kiện diễn ra gần nhau. Sai lệch lớn có thể làm sai kết luận về việc kiểm soát có được thực hiện đúng thời hạn hay không.

## 9. Đồng bộ thời gian bằng NTP và PTP

Đồng bộ thời gian giúp các hệ thống dùng mốc thời gian nhất quán.

**NTP (Network Time Protocol)** được sử dụng rộng rãi để đồng bộ đồng hồ qua mạng. Hệ thống có thể cấu hình nguồn thời gian tin cậy, nguồn dự phòng và giám sát độ lệch. **PTP (Precision Time Protocol)** có thể được sử dụng trong môi trường cần độ chính xác cao hơn và có hạ tầng hỗ trợ phù hợp.

Khi triển khai, cần xác định:

- Nguồn thời gian chuẩn và độ tin cậy của nguồn.
- Máy chủ NTP hoặc PTP chính và dự phòng.
- Phạm vi thiết bị phải đồng bộ.
- Cách cấu hình máy chủ, máy ảo, thiết bị mạng, ứng dụng và thiết bị bảo mật.
- Cách phát hiện thiết bị mất đồng bộ.
- Ngưỡng cảnh báo và người xử lý.
- Cách ghi nhận khi hệ thống thay đổi nguồn thời gian.

NTS (Network Time Security) có thể được dùng để bảo vệ trao đổi NTP trong môi trường hỗ trợ. Tuy nhiên, cơ chế bảo vệ giao thức không tự bảo đảm nguồn thời gian bên ngoài là đúng; tổ chức vẫn phải quản lý nguồn tham chiếu và giám sát.

## 10. Quản trị nguồn thời gian

Nguồn thời gian là một phụ thuộc quan trọng của bằng chứng. Nếu nguồn này bị sai hoặc bị thao túng, nhiều hệ thống có thể cùng ghi timestamp không đáng tin.

Tổ chức nên:

- Chọn nguồn thời gian có nguồn gốc và trách nhiệm quản lý rõ.
- Dùng nguồn dự phòng phù hợp để giảm phụ thuộc một máy chủ.
- Bảo vệ cấu hình NTP/PTP và quyền thay đổi.
- Giới hạn thiết bị nào được phép cung cấp thời gian.
- Giám sát offset, jitter, trạng thái đồng bộ và nguồn đang sử dụng.
- Ghi nhận thay đổi cấu hình hoặc sự cố đồng bộ.
- Kiểm tra định kỳ trên các hệ thống trọng yếu.
- Đánh giá ảnh hưởng nếu nguồn thời gian bị gián đoạn hoặc sai lệch.

Không nên mặc định rằng mọi thiết bị trong cùng mạng đều có timestamp nhất quán. Cần có báo cáo hoặc phép đo chứng minh thiết bị quan trọng đang đồng bộ trong giới hạn đã xác định.

## 11. Múi giờ, giờ mùa hè và thời điểm mơ hồ

Một số vùng có quy tắc đổi giờ mùa hè (Daylight Saving Time). Khi đồng hồ địa phương chuyển lùi, một khoảng thời gian có thể xuất hiện hai lần; khi chuyển tiến, một khoảng thời gian địa phương có thể không tồn tại.

Nếu chỉ lưu giờ địa phương mà không có offset hoặc định danh vùng thời gian, việc diễn giải sự kiện có thể sai. Tổ chức hoạt động xuyên quốc gia cần giữ thông tin vùng thời gian và quy tắc chuyển đổi.

Các nguyên tắc:

- Lưu thời điểm tuyệt đối theo UTC khi phù hợp.
- Giữ múi giờ nguồn khi cần tái dựng giao dịch địa phương.
- Không tự suy ra múi giờ từ vị trí người dùng hoặc tên máy chủ.
- Ghi rõ thời gian trong báo cáo là UTC hay giờ địa phương.
- Khi chuyển đổi, giữ dữ liệu gốc để có thể kiểm tra lại.
- Cẩn trọng với thời điểm nằm trong khoảng chuyển đổi giờ mùa hè.

Với Việt Nam, giờ địa phương hiện hành là UTC+07:00. Dù vậy, dữ liệu từ nhà cung cấp hoặc dịch vụ đặt ở khu vực khác có thể dùng múi giờ khác; phải dựa vào metadata của nguồn thay vì mặc định.

## 12. Timestamp trong hệ thống phân tán

Trong hệ thống phân tán, các máy có thể ghi sự kiện bằng những đồng hồ khác nhau. Đồng hồ đồng bộ tốt vẫn có thể có sai số và độ trễ mạng. Vì vậy, timestamp không phải lúc nào cũng đủ để xác định thứ tự nhân quả giữa các sự kiện gần nhau.

Ví dụ, máy chủ A ghi sự kiện lúc 10:00:00.100 và máy chủ B ghi lúc 10:00:00.080. Không thể kết luận sự kiện B xảy ra trước A nếu chưa biết độ lệch đồng hồ của hai máy.

Để dựng lại trình tự, có thể kết hợp:

- Timestamp và thông tin nguồn đồng hồ.
- Sequence number hoặc số thứ tự trong từng luồng.
- Correlation ID và transaction ID.
- Quan hệ gửi/nhận thông điệp.
- Monotonic clock để đo khoảng thời gian trên cùng một tiến trình hoặc máy.
- Dấu vết phân tán và quan hệ nhân quả khi hệ thống hỗ trợ.

Monotonic clock phù hợp để đo thời lượng vì không bị điều chỉnh lùi/tiến như đồng hồ lịch. Tuy nhiên, giá trị monotonic từ hai máy khác nhau không thể so sánh trực tiếp như timestamp UTC.

Khi bằng chứng đến từ nhiều nguồn, cần ghi rõ quy tắc sắp xếp và giới hạn suy luận về thứ tự sự kiện.

## 13. Timestamp và tính toàn vẹn của bằng chứng

Timestamp cần được bảo vệ cùng nội dung bằng chứng. Nếu người dùng có thể sửa log hoặc metadata, họ có thể thay đổi cả thời điểm để làm sai trình tự hoặc che giấu hành vi.

Các biện pháp hỗ trợ bảo toàn:

- Quyền truy cập tối thiểu đối với log và kho bằng chứng.
- Tách quyền tạo log, quản trị hệ thống và xóa log.
- Lưu log tập trung ở nơi nguồn tạo log không thể tùy ý sửa.
- Dùng cơ chế append-only hoặc immutable storage khi phù hợp.
- Ghi nhật ký mọi lần truy cập, xuất, sửa metadata và xóa.
- Tính hash để phát hiện thay đổi nội dung.
- Dùng chữ ký số hoặc cơ chế xác thực nguồn khi phù hợp.
- Bảo vệ cấu hình đồng hồ và nguồn thời gian.
- Lưu bản gốc và tạo bản làm việc riêng.

Hash có thể giúp phát hiện nội dung thay đổi nếu giá trị hash được bảo vệ độc lập. Tuy nhiên, hash đơn lẻ không chứng minh ai đã tạo bằng chứng hoặc thời điểm tạo. Cần kết hợp nguồn gốc, chữ ký, timestamp đáng tin cậy và chuỗi bàn giao.

## 14. Trusted timestamping

Trusted timestamping là cơ chế gắn dấu thời gian từ một dịch vụ hoặc cơ quan đóng dấu thời gian đáng tin cậy vào dữ liệu hoặc giá trị băm của dữ liệu.

Một quy trình phổ biến:

1. Tính hash của tài liệu hoặc tệp bằng chứng.
2. Gửi hash đến dịch vụ đóng dấu thời gian.
3. Dịch vụ trả về token chứa hash, thời điểm và thông tin xác thực theo cơ chế áp dụng.
4. Lưu token cùng tệp gốc và hồ sơ liên quan.
5. Khi xác minh, tính lại hash và kiểm tra token, chữ ký, chuỗi chứng thư và trạng thái liên quan.

RFC 3161 mô tả giao thức Time-Stamp Protocol (TSP) cho dịch vụ đóng dấu thời gian. Trong thực tế, tổ chức cần chọn dịch vụ phù hợp với yêu cầu pháp lý, hợp đồng và chính sách bằng chứng.

Trusted timestamp có thể hỗ trợ chứng minh một giá trị băm đã tồn tại tại hoặc trước thời điểm được dịch vụ xác nhận. Nó không tự chứng minh nội dung tài liệu là đúng, người tạo là ai hoặc sự kiện được mô tả thực sự đã xảy ra. Những vấn đề đó cần bằng chứng và xác minh riêng.

## 15. Chữ ký số và timestamp

Chữ ký số và timestamp giải quyết các vấn đề liên quan nhưng khác nhau.

- **Chữ ký số:** hỗ trợ xác minh nội dung được ký và liên kết chữ ký với khóa của chủ thể ký theo cơ chế mật mã.
- **Timestamp:** ghi nhận thời điểm được một nguồn thời gian xác định.
- **Trusted timestamp token:** có thể gắn thời điểm với hash của dữ liệu theo cơ chế dịch vụ đóng dấu thời gian.

Một tài liệu được ký số có thể chứng minh chữ ký hợp lệ theo điều kiện xác minh, nhưng nếu không có timestamp đáng tin cậy, thời điểm ký có thể khó xác định độc lập. Ngược lại, một timestamp token không thay thế chữ ký của người phê duyệt.

Với hồ sơ phê duyệt kiểm soát, tổ chức có thể cần cả dấu thời gian và chữ ký/định danh người phê duyệt để xác định ai đã phê duyệt, nội dung nào được phê duyệt và thời điểm nào.

## 16. Thu thập timestamp khi tạo bằng chứng kiểm soát

Quy trình thu thập cần ghi rõ timestamp của sự kiện và timestamp của hoạt động thu thập.

Ví dụ, khi thu thập bằng chứng về rà soát quyền truy cập:

- Event time: thời điểm chủ sở hữu hệ thống hoàn tất xác nhận.
- Source timestamp: thời điểm ứng dụng workflow ghi nhận hành động.
- Collected time: thời điểm người thu thập xuất báo cáo.
- Verified time: thời điểm người rà soát đối chiếu báo cáo với nguồn.
- Stored time: thời điểm hồ sơ được lưu vào kho bằng chứng.

Nên ghi nhận thêm:

- Hệ thống nguồn và định danh bản ghi.
- Người hoặc công cụ thực hiện thu thập.
- Công cụ và phiên bản được sử dụng.
- Phương pháp và phạm vi thu thập.
- Múi giờ và định dạng timestamp.
- Nguồn đồng hồ và trạng thái đồng bộ nếu có.
- Hash của tệp sau khi thu thập.
- Vị trí lưu trữ và quyền truy cập.
- Mọi bước chuyển giao hoặc chuyển đổi định dạng.

Nếu timestamp trong nguồn không đáng tin, cần ghi rõ giới hạn và dùng bằng chứng bổ trợ. Không được âm thầm sửa timestamp gốc để khớp với thời gian dự kiến.

## 17. Chain of custody và lịch sử xử lý bằng chứng

Chain of custody (chuỗi quản lý/bàn giao bằng chứng) ghi nhận ai đã thu thập, tiếp nhận, truy cập, sao chép, chuyển giao, phân tích hoặc lưu trữ bằng chứng và vào thời điểm nào.

Một hồ sơ bàn giao thường ghi:

| Trường | Ý nghĩa |
|---|---|
| Evidence ID | Mã định danh bằng chứng |
| Action | Hành động thu thập, sao chép, chuyển giao, xác minh hoặc lưu trữ |
| Actor | Người hoặc dịch vụ thực hiện |
| Action timestamp | Thời điểm hành động |
| Time zone/source | Múi giờ và nguồn thời gian |
| From/to | Nguồn và đích bàn giao |
| Hash | Giá trị hash trước/sau nếu có |
| Tool/method | Công cụ và phương pháp |
| Reason | Lý do và mục đích |
| Approval/reference | Phê duyệt hoặc ticket liên quan |

Mỗi bước cần được ghi kịp thời, có thể truy xuất và được bảo vệ khỏi sửa đổi trái phép. Nếu có chuyển đổi định dạng hoặc lọc dữ liệu, cần lưu bản gốc, ghi công cụ và tham số đã dùng, đồng thời liên kết bản dẫn xuất với nguồn.

Một chuỗi bàn giao đầy đủ hỗ trợ đánh giá tính toàn vẹn và khả năng giải trình. Nó không tự bảo đảm nội dung bằng chứng là đúng; chất lượng nguồn và phương pháp thu thập vẫn cần được đánh giá.

## 18. Xử lý timestamp thiếu, sai hoặc không đáng tin

Không phải nguồn nào cũng cung cấp timestamp đầy đủ. Có thể gặp trường hợp chỉ có ngày, thời gian địa phương không có múi giờ, đồng hồ lệch hoặc bản ghi được xuất từ hệ thống cũ.

Cách xử lý:

1. Giữ nguyên giá trị gốc.
2. Ghi rõ trường timestamp thiếu hoặc không đáng tin.
3. Xác định nguồn và định dạng dữ liệu.
4. Kiểm tra cấu hình múi giờ và đồng hồ tại thời điểm liên quan.
5. Đối chiếu với nguồn độc lập như hệ thống nhận log, ticket hoặc nhật ký mạng.
6. Ước lượng khoảng thời gian nếu có căn cứ, thay vì tự gán một thời điểm chính xác.
7. Ghi phương pháp, giả định, sai số và người xác minh.
8. Đánh giá liệu giới hạn có ảnh hưởng kết luận kiểm soát hay không.

Ví dụ, một thiết bị chỉ ghi ngày 03/12/2026 mà không có giờ. Không thể dùng bản ghi đó để chứng minh hành động diễn ra trước một hạn chót lúc 12:00 cùng ngày. Có thể cần nguồn bổ trợ có timestamp chi tiết hơn.

Nếu không thể xác định thời điểm đáng tin cậy, cần nêu rõ giới hạn bằng chứng và xem xét bằng chứng thay thế. Không tự sửa metadata gốc hoặc trình bày ước lượng như một sự thật đã xác minh.

## 19. Đánh giá chất lượng timestamp

Có thể đánh giá timestamp theo các tiêu chí:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Relevance | Timestamp có liên quan đến sự kiện hoặc mục tiêu kiểm soát cần chứng minh không? |
| Source | Nguồn tạo timestamp là hệ thống nào, ai quản lý? |
| Time zone | Có múi giờ hoặc offset rõ ràng không? |
| Accuracy | Đồng hồ có được đồng bộ và nằm trong giới hạn sai lệch không? |
| Precision | Timestamp chi tiết đến mức nào? |
| Consistency | Các nguồn liên quan có dùng quy ước thời gian tương thích không? |
| Integrity | Timestamp và bản ghi có thể bị sửa không? |
| Traceability | Có thể truy xuất nguồn, cách thu thập và lịch sử xử lý không? |
| Completeness | Có đủ các mốc cần thiết để trả lời câu hỏi kiểm soát không? |
| Timeliness | Bằng chứng được tạo và thu thập có đúng kỳ không? |

Không phải bằng chứng nào cũng cần độ chính xác mili giây. Mức yêu cầu phụ thuộc vào mục đích. Chứng minh cuộc rà soát hằng quý có thể chỉ cần ngày và giờ đủ rõ; điều tra sự kiện đăng nhập phân tán có thể cần độ chính xác cao hơn và thông tin offset.

## 20. Ví dụ: đối chiếu sự kiện từ nhiều hệ thống

Giả sử tổ chức điều tra một lần đăng nhập bất thường. Có ba nguồn:

| Nguồn | Timestamp gốc | Múi giờ | Ý nghĩa |
|---|---|---|---|
| Identity provider | 09:15:02 | UTC+07 | Ghi nhận xác thực |
| VPN gateway | 02:15:04 | UTC | Ghi nhận kết nối |
| SIEM | 02:15:07 | UTC | Nhận log và tạo cảnh báo |

Sau khi chuẩn hóa, ba thời điểm lần lượt là:

- Identity provider: 02:15:02 UTC.
- VPN gateway: 02:15:04 UTC.
- SIEM: 02:15:07 UTC.

Có thể thấy SIEM nhận dữ liệu sau các nguồn. Tuy nhiên, nếu chưa xác minh độ lệch đồng hồ và ý nghĩa timestamp của từng sản phẩm, không nên kết luận thứ tự nhân quả chỉ dựa trên vài giây chênh lệch.

Người điều tra cần xem event time, receive time, offset đồng hồ, sequence ID và correlation ID. Nếu identity provider ghi thời gian tạo sự kiện còn VPN gateway ghi thời điểm nhận gói tin, hai trường không nhất thiết biểu diễn cùng loại mốc.

## 21. Ví dụ: bằng chứng rà soát quyền truy cập

Một tổ chức cần chứng minh quyền truy cập CRM được rà soát trong quý.

Hồ sơ có thể gồm:

| Bằng chứng | Timestamp cần ghi |
|---|---|
| Danh sách tài khoản được trích xuất | Thời điểm tạo báo cáo và thời điểm dữ liệu được chốt |
| Yêu cầu rà soát được gửi | Thời điểm gửi và người nhận |
| Chủ sở hữu xác nhận quyền | Thời điểm xác nhận trong workflow |
| Yêu cầu thu hồi quyền | Thời điểm tạo ticket |
| Hệ thống thực hiện thu hồi | Event time trong log IAM/CRM |
| Kiểm tra sau thu hồi | Thời điểm xác minh tài khoản không còn quyền |
| Gói bằng chứng được lưu | Thời điểm lưu, hash và người thu thập |

Nếu chỉ lưu ảnh chụp màn hình có dòng “Completed”, người đánh giá có thể không biết ảnh được chụp khi nào, múi giờ nào, dữ liệu thuộc kỳ nào hoặc nội dung có bị thay đổi sau đó không.

Bằng chứng mạnh hơn kết hợp bản xuất từ workflow, nhật ký hệ thống, định danh người phê duyệt, timestamp có múi giờ, kết quả đối chiếu và hash của tệp được lưu.

## 22. Ví dụ: kiểm soát thay đổi và phê duyệt

Đối với một thay đổi hệ thống, tổ chức cần chứng minh thay đổi được phê duyệt trước khi triển khai và được kiểm tra sau khi hoàn tất.

Các mốc cần phân biệt:

1. Người yêu cầu tạo change request.
2. Người có thẩm quyền phê duyệt.
3. Nhóm vận hành bắt đầu triển khai.
4. Thay đổi hoàn tất.
5. Kiểm tra sau triển khai.
6. Người chịu trách nhiệm đóng yêu cầu.

Nếu timestamp phê duyệt muộn hơn thời điểm triển khai, có thể có dấu hiệu thay đổi không được phê duyệt trước. Tuy nhiên, cần xác minh đồng hồ, múi giờ, quy trình khẩn cấp và bản ghi bổ sung trước khi kết luận.

Với thay đổi khẩn cấp, tổ chức có thể có quy trình phê duyệt sau theo chính sách. Khi đó, timestamp giúp xác định trình tự thực tế và đánh giá việc tuân thủ quy trình khẩn cấp.

## 23. Lưu trữ, bảo vệ và duy trì timestamp

Timestamp cần được giữ nguyên cùng bằng chứng trong suốt thời hạn lưu trữ. Khi chuyển dữ liệu giữa hệ thống, cần tránh làm mất múi giờ, độ chính xác hoặc ý nghĩa trường.

Các biện pháp:

- Lưu bản gốc và metadata đi kèm.
- Dùng định dạng có múi giờ rõ ràng.
- Ghi lại chuyển đổi giữa UTC và giờ địa phương.
- Bảo vệ kho bằng chứng bằng quyền tối thiểu.
- Lưu lịch sử truy cập, xuất, sửa metadata và xóa.
- Dùng hash hoặc chữ ký để kiểm tra tính toàn vẹn.
- Kiểm tra khả năng đọc lại dữ liệu sau khi di chuyển hệ thống.
- Duy trì định nghĩa trường và schema trong thời hạn lưu.
- Áp dụng retention schedule và legal hold theo yêu cầu.

Khi chuyển dữ liệu sang định dạng khác, không được ghi đè timestamp gốc bằng thời gian chuyển đổi. Cần giữ cả original timestamp và transformation/ingestion timestamp để phân biệt thời điểm sự kiện với thời điểm xử lý dữ liệu.

## 24. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Evidence owner | Xác định bằng chứng cần thiết và mốc thời gian cần chứng minh |
| Control owner | Bảo đảm hoạt động kiểm soát tạo ra hồ sơ thời gian phù hợp |
| System owner | Quản lý đồng hồ, cấu hình múi giờ và nguồn thời gian của hệ thống |
| IT operations | Triển khai đồng bộ thời gian, giám sát offset và xử lý lỗi |
| SOC/log management | Duy trì nguồn log, timestamp và metadata khi tiếp nhận |
| Evidence custodian | Thu thập, lưu trữ, bảo vệ và ghi nhận bàn giao bằng chứng |
| Risk/compliance | Xác định yêu cầu bằng chứng, kỳ đánh giá và tiêu chí chấp nhận |
| Internal audit | Đánh giá độc lập nguồn, độ tin cậy, tính toàn vẹn và khả năng truy xuất |

Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng cần phân định trách nhiệm và kiểm soát xung đột lợi ích. Người tạo bằng chứng không nên là người duy nhất tự xác nhận tính đầy đủ và độ tin cậy của bằng chứng đó trong các trường hợp trọng yếu.

## 25. Quy trình quản lý timestamp cho bằng chứng

Một quy trình thực hành có thể triển khai như sau:

1. Xác định câu hỏi kiểm soát cần chứng minh và mốc thời gian liên quan.
2. Xác định nguồn tạo timestamp và loại mốc: event, collected, received, verified hoặc stored.
3. Kiểm tra định dạng, múi giờ, độ chính xác và trạng thái đồng bộ.
4. Thu thập dữ liệu cùng metadata và giữ nguyên bản gốc.
5. Ghi người thu thập, công cụ, phương pháp và thời điểm thu thập.
6. Tính hash hoặc áp dụng cơ chế xác thực phù hợp.
7. Đối chiếu với nguồn độc lập khi timestamp có ảnh hưởng đến kết luận.
8. Ghi chuỗi bàn giao và mọi bước chuyển đổi.
9. Lưu vào kho bằng chứng có kiểm soát truy cập và thời hạn.
10. Rà soát chất lượng, giới hạn và kết luận về mức độ tin cậy.
11. Theo dõi lỗi đồng bộ và cập nhật khi có thay đổi hệ thống.

~~~mermaid
flowchart TD
    A[Xác định câu hỏi và mốc thời gian] --> B[Chọn nguồn timestamp]
    B --> C[Kiểm tra UTC, múi giờ và đồng bộ]
    C --> D[Thu thập bản gốc và metadata]
    D --> E[Ghi collected time và người thực hiện]
    E --> F[Hash hoặc xác thực dữ liệu]
    F --> G[Đối chiếu nguồn độc lập]
    G --> H[Ghi chain of custody]
    H --> I[Lưu kho bằng chứng]
    I --> J[Rà soát độ tin cậy và giới hạn]
~~~

Quy trình cần được điều chỉnh theo loại bằng chứng. Log tự động, ảnh chụp màn hình, báo cáo workflow, hồ sơ nhà cung cấp và dữ liệu điều tra có đặc điểm nguồn và mức tin cậy khác nhau.

## 26. Những sai lầm thường gặp

- Chỉ ghi thời gian mà không ghi múi giờ.
- Dùng collected time thay cho event time.
- Gộp thời điểm tạo, nhận, xử lý và xác minh thành một trường.
- Cho rằng timestamp có mili giây là chính xác.
- Không giám sát độ lệch đồng hồ.
- Mặc định mọi máy chủ đều đồng bộ với cùng nguồn thời gian.
- Chuyển đổi giờ địa phương sang UTC mà không lưu giá trị gốc.
- Dùng timestamp để suy luận thứ tự nhân quả trong hệ thống phân tán mà không kiểm tra sai số.
- Chỉ lưu ảnh chụp màn hình mà không có nguồn hoặc metadata.
- Cho phép quản trị viên sửa log hoặc thời gian mà không có audit trail.
- Coi hash là bằng chứng về thời điểm tạo hoặc danh tính người tạo.
- Coi trusted timestamp là bằng chứng nội dung tài liệu đúng.
- Không ghi nhận công cụ, người thu thập và chuỗi bàn giao.
- Ghi đè timestamp gốc khi xuất hoặc chuyển đổi dữ liệu.
- Không nêu giới hạn khi timestamp thiếu hoặc không đáng tin.

## 27. Danh sách tự rà soát Evidence timestamp

| Câu hỏi | Điều cần xác minh |
|---|---|
| Timestamp đang biểu diễn mốc nào? | Event, observed, collected, received, processed, verified hay stored |
| Nguồn tạo thời gian có rõ không? | Hệ thống, thiết bị, dịch vụ hoặc người ghi nhận |
| Múi giờ có được xác định không? | UTC, offset hoặc tên vùng thời gian |
| Định dạng có rõ và nhất quán không? | ISO 8601/RFC 3339 hoặc quy ước đã tài liệu hóa |
| Precision có phù hợp mục đích không? | Ngày, giây, mili giây hoặc độ chi tiết cần thiết |
| Accuracy có căn cứ không? | Nguồn đồng bộ, offset và sai số ước lượng |
| Đồng hồ có được giám sát không? | NTP/PTP, nguồn dự phòng và cảnh báo |
| Bản ghi có thể bị sửa không? | Quyền truy cập, immutable storage, hash hoặc chữ ký |
| Có giữ bản gốc và metadata không? | Giá trị nguồn, công cụ và phương pháp thu thập |
| Chain of custody có đầy đủ không? | Người thực hiện, thời điểm, bàn giao và lý do |
| Có đối chiếu nguồn độc lập khi cần không? | Log khác, workflow, ticket hoặc hệ thống nhận |
| Giới hạn timestamp có được nêu không? | Sai lệch, thiếu múi giờ, độ phân giải hoặc khoảng ước lượng |
| Timestamp có chứng minh đúng câu hỏi kiểm soát không? | Mốc thời gian phù hợp với tiêu chí và kỳ đánh giá |
| Dữ liệu có được bảo quản trong thời hạn không? | Retention, legal hold và khả năng truy xuất |

## 28. Tự kiểm tra kết quả học tập

Sau khi hoàn thành bài học, người học cần có khả năng:

1. Giải thích vai trò của timestamp trong tính đầy đủ, độ tin cậy và khả năng truy xuất bằng chứng.
2. Phân biệt event time, observed time, collected time, received time, processed time, verified time và stored time.
3. Sử dụng UTC, offset và định dạng timestamp rõ ràng.
4. Phân biệt precision, accuracy, reliability, clock drift và clock skew.
5. Giải thích vai trò của NTP, PTP và quản trị nguồn thời gian.
6. Nhận diện giới hạn của timestamp trong hệ thống phân tán.
7. Kết hợp timestamp với hash, chữ ký số, trusted timestamp và chain of custody.
8. Thu thập và bảo toàn timestamp khi tạo hồ sơ bằng chứng kiểm soát.
9. Xử lý timestamp thiếu, sai hoặc không đáng tin mà không làm sai lệch bản gốc.
10. Đánh giá chất lượng timestamp và lưu giới hạn trong hồ sơ kiểm toán.

Timestamp giúp đặt bằng chứng vào đúng trình tự và bối cảnh thời gian, nhưng chỉ có giá trị khi nguồn thời gian, múi giờ, độ chính xác và lịch sử xử lý được quản lý rõ ràng. Khi tổ chức phân biệt các mốc thời gian, đồng bộ đồng hồ, bảo toàn bản gốc và ghi nhận chuỗi bàn giao, người đánh giá có thể xác minh bằng chứng đáng tin cậy hơn và đưa ra kết luận có căn cứ về việc kiểm soát đã được thực hiện khi nào.
