1. Một hàm tính CRC của firmware cần được kiểm tra trên máy phát triển mà chưa có bo mạch, phương pháp nào phù hợp để phát hiện sai lệch thuật toán?
A. HIL test qua thiết bị cảm biến I2C thật
B. Unit test với bộ vector CRC đã biết
C. Thử nhiệt độ cao của bộ nhớ flash
D. Smoke test toàn bộ ảnh firmware sản xuất
Đáp án đúng: B

2. Driver I2C vượt qua unit test với mock bus nhưng lỗi ngắt khi chạy trên bo thật, bước kiểm chứng tiếp theo nào phù hợp?
A. Kiểm tra định dạng gói phát hành OTA
B. Đo độ bền rung của vỏ sản phẩm
C. Lặp unit test với thêm dữ liệu giả lập
D. HIL trên bus I2C với thiết bị thật
Đáp án đúng: D

3. Thiết bị yêu cầu khởi động ứng dụng trong dưới ba giây, bằng chứng nghiệm thu nào trực tiếp nhất?
A. Đo số lượng dịch vụ khởi động trong image
B. Đo từ lúc kernel in dòng log đầu tiên
C. Đo thời gian biên dịch ảnh ở máy CI
D. Đo từ cấp nguồn đến khi app sẵn sàng
Đáp án đúng: D

4. Sau khi sửa driver DMA, nhóm kiểm thử muốn phát hiện tác động lên chức năng cũ, bộ test nào cần ưu tiên?
A. Smoke test chỉ phần giao diện ứng dụng mới
B. Thử thay đổi chuỗi ký tự trong version
C. Regression test luồng DMA và ngoại vi liên quan
D. Đối chiếu tốc độ nén của bản build host
Đáp án đúng: C

5. Bo revision A dùng PHY cũ và revision B dùng PHY mới, kế hoạch kiểm thử nào hạn chế bỏ sót hồi quy?
A. Một bộ thử theo loại tệp rootfs duy nhất
B. Chỉ chạy các bài thử của nhà cung cấp PHY
C. Ma trận test revision bo và image
D. Một bộ thử trên bo revision mới nhất
Đáp án đúng: C

6. Một bài kiểm thử thất bại ngẫu nhiên khoảng một lần trong 50 lượt chạy, cách điều tra nào giúp tìm nguồn biến thiên?
A. Tăng thời hạn test rồi coi bài thử ổn định
B. Chạy lại cho tới khi xuất hiện lượt đạt
C. Bỏ các lần lỗi khỏi thống kê của bộ test
D. Giữ log thời điểm, điều kiện và seed mỗi lượt
Đáp án đúng: D

7. Cùng firmware chạy đạt trên bàn thử A nhưng lỗi ở bàn thử B có dây nguồn dài hơn, nên ghi lại gì để tái lập lỗi?
A. Thông số nguồn, fixture và revision bo
B. Chỉ tên kỹ sư đã vận hành bàn thử B
C. Chỉ thời gian hoàn thành của bài test A
D. Chỉ kích thước tệp firmware sau biên dịch
Đáp án đúng: A

8. Test giao thức dùng dữ liệu giả ngẫu nhiên nhưng không ghi lại hạt giống tạo dữ liệu, khi lỗi xuất hiện cần cải thiện điều gì?
A. Chỉ lưu số lượng gói đã truyền thành công
B. Lưu seed và toàn bộ đầu vào của lần lỗi
C. Lấy thời gian CPU làm seed cho mọi lần chạy
D. Đổi seed sau mỗi lần lỗi rồi bỏ lịch sử
Đáp án đúng: B

9. Một bo tự reset sau hai giờ test nhưng chỉ còn log sau khi khởi động lại, dữ liệu nào nên bổ sung để tìm nguyên nhân?
A. Chỉ lưu tên người vận hành bài stress test
B. Reset reason và log trước thời điểm reset
C. Chỉ log ứng dụng sau lần boot tiếp theo
D. Chỉ thống kê số byte UART sau khi reset
Đáp án đúng: B

10. Bộ chuyển đổi ADC 12-bit đọc tín hiệu gần hai đầu dải đo, tập dữ liệu kiểm thử nào nên có để phát hiện lỗi ranh giới?
A. Các mốc sát 0, sát cực đại và giữa dải
B. Chỉ các điểm trung tâm của miền đo
C. Chỉ các mẫu ngẫu nhiên trong vùng giữa
D. Chỉ giá trị tín hiệu định mức thường gặp
Đáp án đúng: A

11. Thiết bị boot nhanh sau reset mềm nhưng boot chậm sau khi ngắt nguồn hoàn toàn, cách đo nào phù hợp hơn?
A. Chỉ đo warm boot vì log thu được sớm hơn
B. Đo riêng cold boot và warm boot
C. Chỉ đo cold boot trên ảnh firmware cũ
D. Gộp hai kiểu boot rồi lấy trung bình chung
Đáp án đúng: B

12. Khi điện áp nguồn sụt ngắn làm thiết bị reset, thử nghiệm nào phù hợp để kiểm tra khả năng phục hồi?
A. Đo quãng đường truyền của cáp USB debug
B. Giảm tốc độ UART khi chạy ứng dụng bình thường
C. Chủ động tạo brownout có kiểm soát và quan sát
D. Thay đổi tên thiết bị trong danh sách kiểm thử
Đáp án đúng: C

13. Trong kiểm thử mất điện, thiết bị đôi lúc mất cấu hình nhưng rootfs vẫn mount được, điều gì cần đo riêng?
A. Tính toàn vẹn dữ liệu cấu hình sau cấp nguồn lại
B. Số dòng kernel log xuất hiện trước khi mất điện
C. Thời lượng biên dịch ứng dụng trên máy phát triển
D. Lượng RAM trống sau khi thiết bị đã khởi động
Đáp án đúng: A

14. Khi đặt breakpoint qua SWD làm lỗi race condition biến mất, kết luận nào phù hợp nhất?
A. Việc dừng CPU đã làm thay đổi điều kiện thời gian
B. Dữ liệu trước và sau breakpoint là tương đương
C. Độ ổn định chỉ phụ thuộc nội dung image firmware
D. Lỗi đã được sửa khi breakpoint được đặt thành công
Đáp án đúng: A

15. Bo không phát log UART khi boot nhưng JTAG vẫn dừng được CPU tại early startup, hướng khoanh vùng nào phù hợp?
A. Đổi toàn bộ driver Linux sang bản mới nhất
B. Chỉ thử ứng dụng mạng sau khi có DHCP
C. Đối chiếu PC và trạng thái ngoại vi trước console
D. Chỉ chạy kiểm thử độ bền pin ngoài hiện trường
Đáp án đúng: C

16. Một cảm biến gửi khung SPI sai một bit và nhóm cần xem clock cùng dữ liệu số trên nhiều dây, dụng cụ nào phù hợp nhất?
A. Logic analyzer xem tín hiệu giao thức SPI
B. Oscilloscope đo clock và dữ liệu trên vài kênh
C. JTAG trace trình tự driver khi truyền khung SPI
D. UART logger lưu thông điệp driver lúc truyền
Đáp án đúng: A

17. Bo ngẫu nhiên reset khi motor khởi động, nghi ngờ điện áp nguồn sụt trong vài mili giây, phép đo nào phù hợp?
A. Oscilloscope đo sụt áp khi motor khởi động
B. Logic analyzer ghi mức enable của motor
C. JTAG trace lệnh CPU ngay trước lần reset
D. Đồng hồ DC ghi điện áp trung bình theo giây
Đáp án đúng: A

18. Hai trace dùng đồng hồ riêng của MCU và bộ phân tích mạng, các sự kiện lệch nhau hàng trăm mili giây, cần làm gì trước khi suy nguyên nhân?
A. Cộng mọi khoảng lệch vào thời gian xử lý
B. Sắp xếp sự kiện theo tên hoạt động trong log
C. Chọn trace có timestamp dài hơn làm chuẩn
D. Đồng bộ mốc clock và đo sai lệch trace
Đáp án đúng: D

19. Sau khi thêm log mức debug, lỗi thời gian biến mất trên bo, cách đo nào giúp tránh tác động chẩn đoán quá lớn?
A. Dùng tracing nhẹ và so độ trễ khi bật/tắt log
B. Tăng số câu lệnh in log trong ngắt thường xuyên
C. Giữ log mức debug trong mọi bản production
D. Chuyển toàn bộ thời điểm đo sang lúc in log
Đáp án đúng: A

20. Thiết bị chưa đồng bộ NTP sau khởi động và wall-clock bị chỉnh lùi một phút, nên dùng loại đồng hồ nào để đo thời lượng?
A. Giờ hệ thống theo lịch của máy test từ xa
B. Thời gian đọc từ header của gói mạng gần nhất
C. Dùng monotonic clock đo thời gian trôi qua
D. Wall-clock sau khi đã bị chỉnh lùi một phút
Đáp án đúng: C

21. Một ứng dụng có độ trễ trung bình 5 ms nhưng đôi lúc mất 80 ms, thống kê nào làm rõ rủi ro đáp ứng chậm?
A. Chỉ dung lượng buffer lúc ứng dụng khởi động
B. Chỉ giá trị trung bình của toàn bộ lần đo
C. Chỉ tốc độ xung CPU ở mức bình thường
D. Phân vị cao và độ trễ lớn nhất theo tải
Đáp án đúng: D

22. Đội tích hợp muốn đo từ ngắt chân GPIO đến khi chân điều khiển đổi trạng thái, cách kiểm tra đầu-cuối nào phù hợp?
A. Ghi hai timestamp bằng UART của firmware
B. Ước lượng thời gian từ tần số CPU khai báo
C. Đo hai mốc GPIO bằng cùng bộ đo phần cứng
D. Đo hai mốc bằng hai hệ clock chưa đồng bộ
Đáp án đúng: C

23. Một loạt ngắt dồn dập làm vòng lặp chính bị trễ nhưng CPU tổng thể chưa đầy tải, cần phân tích gì?
A. Số ký tự của tên task ghi trong trace
B. Tổng số tệp cấu hình có trong thư mục ứng dụng
C. Kích thước rootfs và mã phiên bản bootloader
D. Tần suất ISR và thời gian CPU bị chiếm trong ngắt
Đáp án đúng: D

24. Task ưu tiên cao chờ mutex do task ưu tiên thấp giữ, trong khi task trung bình chiếm CPU, dấu hiệu nào đáng điều tra?
A. Race condition khi DMA ghi dữ liệu vào RAM
B. Deadlock khi hai task khóa mutex ngược thứ tự
C. Starvation do một task ưu tiên cao chiếm CPU
D. Priority inversion và cơ chế kế thừa ưu tiên
Đáp án đúng: D

25. Một lỗi chia sẻ buffer xuất hiện khi DMA ghi đồng thời với ISR đọc dữ liệu, thử nghiệm nào giúp xác định cạnh tranh?
A. Chỉ kiểm tra hàm xử lý buffer ở chế độ đơn luồng
B. Tạo tải đồng thời và ghi trace quyền truy cập buffer
C. Chỉ đo thời gian boot của image đã phát hành
D. Chỉ tăng số vòng thử tính CRC bằng phần mềm
Đáp án đúng: B

26. Ứng dụng nhận UART nhanh hơn khả năng xử lý và sau một thời gian mất gói, phép đo nào cần bổ sung?
A. Kích thước vỏ sản phẩm so với mẫu chuẩn
B. Tốc độ tạo báo cáo thử nghiệm trên CI
C. Số lần nạp kernel mới trong ngày
D. Mức đầy ring buffer và số byte bị tràn
Đáp án đúng: D

27. Trong stress test 72 giờ, RAM còn trống giảm dần nhưng tiến trình không crash, kiểm tra nào phù hợp?
A. Chỉ so mức tiêu thụ nguồn khi boot lại
B. Theo dõi xu hướng bộ nhớ giữ lại
C. Chỉ lấy snapshot RAM ở phút đầu chạy
D. Chỉ đo nhiệt độ của vỏ sau khi kết thúc
Đáp án đúng: B

28. Một ứng dụng cấp phát và giải phóng nhiều khối khác kích thước, bộ nhớ trống vẫn còn nhưng khối lớn không cấp phát được, nên kiểm tra gì?
A. Chỉ dung lượng flash còn lại của image
B. Đo phân mảnh và khối heap liên tục
C. Chỉ độ chính xác của bộ dao động RTC
D. Chỉ số lượt ghi log của bộ xử lý
Đáp án đúng: B

29. Thiết bị ghi 64 KB log mỗi phút vào cùng vùng flash, chỉ số nào cần ước lượng khi đánh giá độ bền lưu trữ?
A. So lượng ghi tích lũy với tuổi thọ flash
B. Số lượng ảnh firmware trong kho phát hành
C. Thời gian kết nối mạng trước khi gửi log
D. Chỉ số file log được tạo trong lần khởi động
Đáp án đúng: A

30. Thử cắt điện trong lúc ghi cấu hình vào flash phát hiện nửa bản ghi mới và nửa bản ghi cũ, điều kiện nghiệm thu nào phù hợp?
A. Chỉ cần thời gian khởi động không tăng quá nhiều
B. Sau reboot phải đọc được một bản cấu hình hợp lệ
C. Chỉ cần thiết bị bật được nguồn sau khi bị cắt điện
D. Chỉ cần bản ghi mới xuất hiện ở đầu phân vùng
Đáp án đúng: B

31. Khi thử khả năng chịu mất điện của bộ cập nhật, nên kích hoạt lỗi ở những giai đoạn nào?
A. Thử ngắt điện ở nhiều mốc của OTA
B. Chỉ một lần trước khi tiến trình tải ảnh bắt đầu
C. Chỉ sau khi thiết bị đã khởi động ổn định
D. Chỉ khi cập nhật báo thành công hoàn toàn
Đáp án đúng: A

32. Một thiết bị dùng slot A/B cập nhật thành công vào B nhưng image B không chạy được ứng dụng, điều kiện phục hồi nào cần kiểm tra?
A. Xóa slot A ngay khi B tải ảnh thành công
B. Giữ boot vào B dù ứng dụng lỗi liên tục
C. Rollback về A khi B lỗi health check
D. Đánh dấu B vĩnh viễn chỉ vì kernel đã khởi động
Đáp án đúng: C

33. Kernel mới cần DTB và module mới nhưng image phát hành chỉ thay kernel, kiểm tra nào có khả năng phát hiện trước khi triển khai?
A. Chỉ kiểm tra giao diện bản báo cáo phát hành
B. Test đồng bộ kernel, DTB, module, rootfs
C. Chỉ xác minh kích thước tệp kernel mới
D. Chỉ kiểm tra CRC của ứng dụng trên máy host
Đáp án đúng: B

34. Bộ nạp chấp nhận image bị sửa sau ký dù chính sách yêu cầu xác minh chữ ký, thử nghiệm nào làm rõ lỗ hổng?
A. Chỉ khởi động lại bằng image ký hợp lệ
B. Chỉ kiểm tra tốc độ xác minh trên máy CI
C. Boot image sai chữ ký để thử chặn
D. Chỉ đo dung lượng chứng chỉ trong rootfs
Đáp án đúng: C

35. Một daemon riêng vẫn tiếp tục pet watchdog khi tiến trình điều khiển chính bị treo, cách kiểm thử nào phản ánh đúng khả năng phục hồi?
A. Treo app chính để thử kích hoạt watchdog
B. Chỉ đo tốc độ heartbeat khi mọi tiến trình khỏe
C. Chỉ kiểm tra khả năng in log sau khi boot
D. Chỉ gửi watchdog heartbeat từ daemon phụ
Đáp án đúng: A

36. Sau mỗi lần reset do watchdog, thiết bị mất lịch sử nguyên nhân khởi động và khó phân biệt reset chủ động, cần lưu gì?
A. Chỉ tên thiết bị ngoại vi gần nhất được mở
B. Chỉ bộ nhớ RAM còn trống sau boot
C. Chỉ số lần ứng dụng nhận dữ liệu thành công
D. Lưu mã reset, thời điểm và phiên bản
Đáp án đúng: D

37. Khi kết nối mạng tạm mất 30 giây, ứng dụng gửi dữ liệu cứ mỗi 1 ms khiến hàng đợi bùng nổ, chính sách phục hồi nào thích hợp?
A. Retry liên tục không giới hạn đến khi có mạng
B. Xóa toàn bộ thông tin về dữ liệu chưa gửi
C. Khởi động lại thiết bị sau mọi lần gửi lỗi
D. Retry theo backoff cùng giới hạn hàng đợi gửi
Đáp án đúng: D

38. Cảm biến ngừng đáp ứng nhưng thiết bị phải giữ hoạt động an toàn với dữ liệu đo không còn tin cậy, hành vi nào phù hợp?
A. Ẩn sự cố và giữ mọi lệnh điều khiển như trước
B. Vào chế độ suy giảm và cảnh báo lỗi cảm biến
C. Bỏ kiểm tra giá trị đo để giảm trễ chương trình
D. Tiếp tục điều khiển theo giá trị đo cũ không gắn cờ
Đáp án đúng: B

39. Bo chạy ổn trong phòng máy lạnh nhưng lỗi sau vài giờ ở 60°C, bài kiểm thử nào phù hợp để phân biệt ảnh hưởng nhiệt?
A. Thermal soak có tải và theo dõi lỗi
B. Chỉ tính dung lượng rootfs trên máy phát triển
C. Chỉ reboot nhanh ở nhiệt độ phòng một lần
D. Chỉ đo CRC của tệp firmware khi chưa cấp nguồn
Đáp án đúng: A

40. Thiết bị gắn trên máy rung làm đầu nối mất tiếp xúc ngắt quãng, phương án kiểm thử nào phù hợp để tái hiện hiện tượng?
A. Chỉ tải CPU trong phòng thử nhiệt độ ổn định
B. Chỉ kiểm tra tên phiên bản firmware mỗi ngày
C. Thử rung theo profile, theo dõi cáp
D. Chỉ gửi một gói mạng rồi coi kết nối ổn định
Đáp án đúng: C

41. Sản phẩm hoạt động gần motor công nghiệp có lúc đọc sai tín hiệu nhưng không lỗi khi thử trên bàn, điều kiện kiểm thử nào cần mô phỏng?
A. Thử rung cơ học khi motor đang ngừng
B. Tăng tải CPU khi môi trường không nhiễu
C. Thử nhiệt độ cao khi không có motor chạy
D. Kiểm thử nhiễu điện từ của môi trường
Đáp án đúng: D

42. Cảm biến có sai số tăng dần sau chu kỳ nóng–lạnh dù phép đọc vẫn có đủ dữ liệu, cần đo gì để phân biệt lỗi?
A. Chỉ thời gian boot tới khi có địa chỉ IP
B. Chỉ số bản tin ứng dụng nhận trong mỗi giờ
C. So sai lệch chuẩn trước và sau chu kỳ nhiệt
D. Chỉ kích thước firmware khi chạy thử nhiệt
Đáp án đúng: C

43. Bộ đo điện áp trên bo cho số liệu lệch 0,2 V so với dụng cụ chuẩn có sai số đã biết, báo cáo kiểm thử nên kèm gì?
A. Chỉ điện áp danh định in trên bo kiểm thử
B. Chỉ số lần ứng dụng khởi động thành công
C. Sai số đo, độ không chắc chắn và điều kiện đo
D. Chỉ model máy tính đã chạy kiểm thử
Đáp án đúng: C

44. Mô phỏng bộ điều khiển cho kết quả ổn định nhưng bo thật lỗi khi cảm biến bão hòa hoặc mất tín hiệu, giới hạn mô phỏng nào cần bổ sung?
A. Mô phỏng cảm biến bão hòa và mất tín hiệu
B. Chỉ bổ sung thêm bản ghi nghiệp vụ đã thành công
C. Chỉ rút ngắn số vòng mô phỏng về giá trị mặc định
D. Chỉ tăng độ phân giải ảnh giao diện mô phỏng
Đáp án đúng: A

45. Trong HIL, nhóm muốn kiểm thử xử lý cảm biến bị ngắt kết nối giữa chu kỳ, cơ chế nào phù hợp?
A. Chỉ đo nhiệt độ CPU khi board không hoạt động
B. Tiêm lỗi cảm biến theo mốc và lưu trace
C. Chỉ dùng dữ liệu bình thường do cảm biến tạo ra
D. Chỉ kiểm tra hàm toán học trên máy phát triển
Đáp án đúng: B

46. Một phòng lab có ba board HIL chung nhưng CI chạy song song làm lẫn log và flash nhầm phiên bản, cơ chế nào nên có?
A. Chỉ tăng mức log của các bài thử giao tiếp
B. Khóa board và lưu ID mỗi lượt test
C. Chỉ chạy lại test khi thấy lỗi không rõ
D. Chỉ đổi tên ảnh phát hành sau khi chạy test
Đáp án đúng: B

47. Bài test OTA đạt trên revision C nhưng thất bại trên revision B do layout flash khác, cách phân loại lỗi nào giúp tránh phát hành sai?
A. Ghi test result theo revision, layout và image
B. Chỉ tính tổng bài test đạt từ mọi revision
C. Chỉ chạy kiểm thử đóng gói ở CI không có bo
D. Chỉ giữ kết quả của board có CPU mạnh hơn
Đáp án đúng: A

48. Muốn chứng minh image bàn giao chính là bản đã nghiệm thu, bộ bằng chứng nào phù hợp nhất?
A. Số lượng câu lệnh đã chạy trong một phiên CI
B. Tên thư mục release và ngày họp của dự án
C. Hash image kèm manifest và test report
D. Ảnh chụp terminal build của máy phát triển
Đáp án đúng: C

49. Trước khi phát hành image mới cho nhiều revision bo, điều kiện chặn phát hành nào hợp lý?
A. Một lượt boot thành công trên một bo ngẫu nhiên
B. Chỉ dùng kết quả unit test của ứng dụng host
C. Một ảnh firmware có kích thước nhỏ hơn bản cũ
D. Nghiệm thu trên đủ ma trận revision mục tiêu
Đáp án đúng: D

50. Bản production hoạt động tại hiện trường tự reset nhưng log có thể chứa định danh người sử dụng, cách thu bằng chứng nào phù hợp?
A. Ngừng mọi phép đo để không thu bất kỳ lỗi phần cứng
B. Thu telemetry tối thiểu, che dữ liệu nhạy cảm và lưu reset reason
C. Chỉ giữ mã người dùng mà bỏ phiên bản firmware
D. Ghi toàn bộ dữ liệu ứng dụng rồi gửi bằng kênh công khai
Đáp án đúng: B

51. Trong thử nghiệm độ tin cậy, 20 thiết bị chạy mỗi chiếc 100 giờ và ghi nhận bốn lỗi được định nghĩa nhất quán, chỉ số sơ bộ nào có thể tính?
A. 4 giờ-thiết bị trên mỗi lỗi đã ghi nhận
B. 100 giờ-thiết bị trên mỗi lỗi đã ghi nhận
C. 500 giờ-thiết bị trên mỗi lỗi đã ghi nhận
D. 2.000 lỗi trên tổng số giờ thiết bị chạy
Đáp án đúng: C
