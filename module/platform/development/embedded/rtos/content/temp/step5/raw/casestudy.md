Trên vi điều khiển Cortex-M, tác vụ lấy mẫu cảm biến chu kỳ 1 ms, tác vụ điều khiển chu kỳ 5 ms và tác vụ ghi log cùng chạy FreeRTOS; khi bật ghi log liên tục, vài chu kỳ điều khiển bị trễ quá hạn.
Một bộ điều khiển động cơ dùng tác vụ ưu tiên cao để cập nhật PWM mỗi 2 ms, nhưng tác vụ truyền dữ liệu có thời gian xử lý dài thỉnh thoảng khiến tín hiệu điều khiển bị giật dù CPU trung bình chưa đầy tải.
Trong hệ thống đo nhiệt độ, tác vụ có ưu tiên cao liên tục kiểm tra cờ trạng thái mà không nhường CPU; những tác vụ nhận lệnh cấu hình và cập nhật giao diện không còn đủ thời gian thực thi.
Một thiết bị y tế có ba tác vụ định kỳ với chu kỳ 5 ms, 20 ms và 100 ms; nhóm phát triển chưa đo thời gian thực thi xấu nhất nhưng đã kết luận mọi tác vụ chắc chắn đáp ứng deadline.
Trên hệ thống điều khiển pin, tác vụ bảo vệ cần phản hồi trong 3 ms còn tác vụ thống kê có thể chậm 200 ms; cả hai được tạo cùng mức ưu tiên và xuất hiện trễ bảo vệ khi tải tăng.
Một thiết bị công nghiệp dùng lập lịch ưu tiên cố định, nhưng tác vụ ưu tiên cao bị kích hoạt bất thường 50 lần mỗi giây thay vì 10 lần như thiết kế; thời gian chờ của tác vụ thấp tăng không dự kiến.
Hệ thống cảm biến có tác vụ chu kỳ 10 ms sử dụng thời gian ngủ cố định sau mỗi lần xử lý; khoảng cách giữa các lần lấy mẫu tăng khi thời gian thực thi thay đổi từ 1 đến 4 ms.
Một bo mạch chạy FreeRTOS dùng tick 1 ms để đánh thức tác vụ yêu cầu chính xác 100 micro giây; phép đo thực tế cho thấy thời điểm kích hoạt dao động theo tick và tải xử lý.
Trong bộ điều khiển robot, tác vụ quỹ đạo chạy mỗi 20 ms và tác vụ ổn định chạy mỗi 2 ms; một chức năng mới làm tăng thời gian tính toán quỹ đạo và xuất hiện deadline miss ở tác vụ ổn định.
Một ứng dụng ghi âm trên RTOS có tác vụ gom khung âm thanh ưu tiên thấp hơn giao tiếp mạng; khi kết nối mạng chậm, bộ đệm âm thanh bị đầy dù tổng lượng dữ liệu truyền không thay đổi.
Thiết bị có hai tác vụ cùng ưu tiên chạy dài và một tác vụ giám sát ưu tiên thấp; khi tắt time slicing theo cấu hình kernel, thời gian giám sát thay đổi đáng kể so với lúc bật.
Một thiết bị có tác vụ ưu tiên cao chờ sự kiện từ tác vụ ưu tiên thấp, nhưng người phát triển giả định rằng ưu tiên cao sẽ luôn hoàn thành sớm ngay cả khi thiếu dữ liệu đầu vào.
Trong hệ thống thu thập dữ liệu, tác vụ xử lý có thể vượt quá chu kỳ khi gặp bản tin lớn; nhóm kiểm thử chỉ ghi thời gian thực thi trung bình nên không phát hiện các lần chạy dài bất thường.
Một dự án cần chạy tác vụ xử lý 4 ms mỗi 10 ms và truyền dữ liệu 7 ms mỗi 20 ms, nhưng chưa cộng thêm thời gian xử lý ngắt và các đoạn khóa tài nguyên vào phân tích tải CPU.
Khi tác vụ điều khiển bị kích hoạt bằng thông báo từ timer, một số lần kích hoạt đến lúc tác vụ trước chưa xử lý xong; thiết kế chưa xác định nên dồn, bỏ hay ghi nhận lần kích hoạt chồng lấn.
Trong thiết bị đóng gói, tác vụ đọc cảm biến sản phẩm chịu deadline 6 ms; bảng thống kê chỉ ghi thời gian từ lúc task chạy đến lúc xong mà bỏ qua thời gian chờ trước khi được lập lịch.
Một firmware có ba tác vụ ưu tiên tĩnh hoạt động tốt trong phòng thử nghiệm nhưng bị trễ trên dây chuyền khi số lượng ngắt UART tăng đột biến, làm giả định tải nền không còn đúng.
Nhóm phát triển tối ưu thời gian thực thi một tác vụ thấp nhưng chu kỳ điều khiển vẫn trễ; dữ liệu trace cho thấy tác vụ cao thường xuyên bị khóa vì phụ thuộc tài nguyên chung.
Một thiết bị IoT chuyển từ lập lịch hợp tác sang có chiếm quyền ưu tiên; tác vụ vốn không cần khóa đồng bộ nay đọc trạng thái chia sẻ không nhất quán khi bị ngắt giữa cập nhật.
Trên Zephyr, một tác vụ hợp tác thực hiện phép tính kéo dài nhiều chục mili giây, khiến các thread hợp tác khác không chạy dù những công việc đó có thời hạn phản hồi ngắn.
Một hệ thống dùng hai bộ điều khiển ngoại vi và ba thread, trong đó một thread có deadline 2 ms; nhóm chưa xác định deadline được đo từ thời điểm sự kiện, lúc sẵn sàng hay lúc bắt đầu chạy.
Trong sản phẩm có hai nhân lõi xử lý cùng truy cập bộ đệm trạng thái, nhóm phát triển chuyển cấu hình RTOS sang SMP nhưng chưa đánh giá khả năng hai tác vụ chạy thật sự đồng thời.
Thiết bị cảm biến có tác vụ hiệu chuẩn hiếm khi chạy nhưng chiếm CPU 100 ms liên tục; các deadline điều khiển chỉ bị vi phạm khi hiệu chuẩn trùng giờ tải cao.
Một chương trình tăng tốc độ đọc cảm biến từ 100 Hz lên 500 Hz mà giữ nguyên độ ưu tiên tác vụ; số lần quá hạn tăng dù mỗi lần xử lý riêng lẻ vẫn dưới 1 ms.
Trong bộ điều khiển nhiệt, hai tác vụ dùng chung mutex để cập nhật tham số; tác vụ ưu tiên thấp giữ khóa khi ghi dữ liệu flash lâu, khiến tác vụ an toàn ưu tiên cao bị chờ.
Một dự án có tác vụ ưu tiên trung bình tính toán liên tục, tác vụ ưu tiên thấp giữ mutex và tác vụ ưu tiên cao đợi mutex; độ trễ của tác vụ cao tăng bất thường khi tác vụ trung bình hoạt động.
Firmware dùng binary semaphore để bảo vệ bộ nhớ trạng thái có nhiều người đọc và ghi; sau một lỗi đường truyền, dữ liệu bị cập nhật đồng thời mà không có dấu vết chủ sở hữu khóa.
Một driver cảm biến chuyển dữ liệu qua queue dung lượng tám phần tử; khi ISR phát bản tin nhanh hơn tác vụ tiêu thụ, các lần gửi không thành công nhưng hệ thống vẫn báo không mất mẫu.
Hai tác vụ truyền số đo qua queue với cấu trúc payload lớn, gây tốn bộ nhớ và thời gian sao chép; thiết bị có RAM nhỏ bắt đầu quá hạn khi tăng tần suất cảm biến.
Một tác vụ FreeRTOS đợi dữ liệu từ hai nguồn độc lập bằng cách chờ tuần tự hai queue; khi nguồn thứ hai im lặng, dữ liệu từ nguồn thứ nhất tích tụ dù đã sẵn sàng.
Trong hệ thống quản lý nhiều chế độ, tác vụ điều khiển chỉ được phép hoạt động khi cờ an toàn, nguồn và kết nối đều hợp lệ; nhóm dùng một biến bool chung nên khó biểu diễn tổ hợp sự kiện.
Thiết bị nhận một tín hiệu ngắt mỗi khi bộ đếm xung tăng, nhưng tác vụ chỉ cần biết có dữ liệu mới; mỗi lần thông báo đều cấp phát một thông điệp dẫn tới hàng đợi bị đầy.
Ngược lại, bộ đếm sản phẩm cần giữ đủ số lần xung xảy ra giữa hai lần tác vụ chạy; ứng dụng dùng một cờ sự kiện đơn nên nhiều xung liên tiếp bị gộp thành một lần.
Một tác vụ đợi mutex với timeout 10 ms rồi tiếp tục sử dụng bộ đệm chung dù lần lấy khóa thất bại; lỗi hiếm xuất hiện khi một tác vụ khác ghi dữ liệu kéo dài.
Trong hệ thống telemetry, tác vụ A đợi khóa cấu hình trước khóa truyền thông còn tác vụ B lấy theo thứ tự ngược lại; sau nhiều giờ chạy cả hai không còn phát thông điệp.
Một phần mềm dùng recursive mutex cho chuỗi hàm có thể gọi lồng nhau nhưng kiểm tra giải phóng không đối xứng; tài nguyên giữ khóa cho tới khi watchdog kích hoạt.
Thiết bị điều khiển van có task thực thi trạng thái 'đóng' và task nhận lệnh 'mở' cùng sửa biến trạng thái; trong trường hợp ngắt và chuyển context nhanh, lệnh cũ có thể ghi đè lệnh mới.
Trong một sản phẩm Zephyr, nhóm đồng bộ hai thread qua semaphore nhưng giá trị đếm tích lũy khi người nhận bị trì hoãn; một loạt thao tác lạc hậu vẫn được thực hiện sau khi điều kiện đã hết hiệu lực.
Ứng dụng sử dụng event group để báo tình trạng thiết bị, nhưng nhiều thread cùng chờ và xóa các cờ theo quy tắc khác nhau; có thread bỏ lỡ biến đổi trạng thái quan trọng.
Một firmware ghi thông số hiệu chuẩn bằng task thấp rồi thông báo hoàn tất cho task điều khiển; task điều khiển đôi lúc nhận thông báo trước khi nội dung dữ liệu đã được đồng bộ đầy đủ.
Trong phần mềm xử lý gói tin, một producer ghi vào ring buffer còn consumer đọc trên nhân khác; cấu hình dùng volatile nhưng không mô tả rõ ranh giới truy cập đồng thời và thứ tự bộ nhớ.
Một bộ ghi dữ liệu có nhiều producer đẩy cùng một queue; khi queue đầy, tác vụ an toàn bị chặn quá lâu vì chính sách gửi mặc định chờ vô hạn.
Trên hệ thống nhận lệnh, tác vụ xử lý gửi phản hồi vào queue mà tác vụ gửi mạng đang bị dừng; cả hai queue đều đầy và hệ thống rơi vào chuỗi chờ vòng.
Thiết bị sử dụng memory pool để chuyển frame cảm biến giữa các task; khi tác vụ xử lý gặp lỗi, một số block không được trả lại và hệ thống thiếu buffer sau nhiều giờ hoạt động.
Một ứng dụng giao tiếp giữa các tác vụ bằng pointer tới vùng nhớ stack của hàm gọi; khi task tiêu thụ chạy muộn, dữ liệu nhận được đôi khi bị thay đổi không giải thích được.
Trong hệ thống đo công suất, dữ liệu có timestamp và sequence được chuyển qua nhiều queue; các task có tốc độ khác nhau nên thứ tự nhận tại đầu cuối lệch so với thứ tự phát ban đầu.
Một thiết bị có hai loại lệnh ưu tiên khác nhau gửi qua cùng hàng chờ FIFO; lệnh dừng khẩn cấp bị xếp sau hàng chục lệnh ghi thống kê trong lúc tải cao.
Trong bộ điều khiển, tác vụ lọc dữ liệu cần giữ bản đo mới nhất thay vì xử lý toàn bộ lịch sử; queue hiện tại tích tụ nhiều mẫu cũ và làm quyết định điều khiển luôn trễ một chu kỳ.
Một ứng dụng dùng stream buffer để nhận byte UART liên tiếp, nhưng bên tiêu thụ giả định mỗi lần đọc tương ứng một bản tin đầy đủ dù bản tin có thể bị chia qua nhiều lần đọc.
Trong Zephyr, một thread chờ nhiều điều kiện I/O bằng cơ chế poll nhưng một nguồn phát tín hiệu trước lúc đăng ký chờ; hệ thống chưa xác định cách lưu trạng thái sẵn sàng giữa hai thời điểm.
Một hệ thống cảm biến cấp phát semaphore cho mỗi luồng dữ liệu, nhưng task tổng hợp cần ảnh chụp trạng thái nhất quán của ba cảm biến lấy mẫu ở thời điểm khác nhau.
Trong firmware lưu dữ liệu cấu hình, task gửi OTA và task ghi flash cùng truy cập vùng nhớ lưu trữ; ứng dụng chỉ có mutex cho một phần thao tác dẫn tới bản ghi bị hỏng khi hai quá trình xen kẽ.
Một ngắt DMA báo hoàn thành khung dữ liệu, nhưng ISR thực hiện thêm giải mã và ghi file log dài; nhiều ngắt ưu tiên thấp hơn bị chậm trước khi tác vụ xử lý chính thức được đánh thức.
Trên Cortex-M, ISR ưu tiên rất cao gọi một dịch vụ đồng bộ RTOS không phù hợp với ngưỡng ưu tiên syscall; hệ thống chỉ gặp hard fault khi tải ngắt tăng.
Nhóm phát triển dùng cùng một hàm gửi queue từ task và ISR mà không phân biệt ngữ cảnh, khiến kết quả hoạt động trên một cấu hình nhưng lỗi ở bản cấu hình RTOS khác.
Trong bộ đo tốc độ, ISR đặt cờ dữ liệu mới rồi thoát nhưng task nhận thông báo không được chạy sớm như mong đợi; cấu hình ưu tiên và yêu cầu chuyển context từ ISR chưa được kiểm chứng.
Thiết bị nhận hai ngắt gần nhau từ timer và SPI; thứ tự cập nhật bộ đệm thay đổi làm một gói dữ liệu ghi timestamp trước khi frame thực sự sẵn sàng.
Một chương trình vô hiệu hóa ngắt toàn cục trong lúc sao chép 4 KB dữ liệu để tránh race condition; độ trễ phản hồi tín hiệu bảo vệ bị kéo dài quá giới hạn.
Khi thử tối ưu thời gian ISR, nhóm chuyển xử lý sang task ưu tiên cao nhưng vẫn thấy trễ theo từng cụm; chưa có phép đo riêng thời gian vào ISR, chuyển context và bắt đầu task.
Trên vi điều khiển có ngắt timer tần suất 10 kHz, phần mềm RTOS ghi log mỗi sự kiện qua UART; hệ thống mất deadline khi bật chức năng chẩn đoán mặc dù logic điều khiển không đổi.
Một task chờ kết quả ADC DMA qua semaphore, nhưng trong một số lần khởi tạo semaphore còn ở trạng thái đã cấp tín hiệu từ chu kỳ trước; task đọc buffer chưa cập nhật.
Thiết bị sử dụng ngắt GPIO cho nút nhấn cơ học, một lần nhấn phát nhiều cạnh trong 20 ms; task điều khiển ghi nhận nhiều lệnh dù người dùng chỉ thao tác một lần.
Trong bộ lọc tín hiệu, task ưu tiên cao thường xử lý một khung DMA đang bị driver ghi đè vì chính sách luân chuyển buffer không phản ánh trạng thái sở hữu giữa ISR và task.
Trên bo mạch có bộ đệm cache và DMA, tác vụ thấy dữ liệu cũ mặc dù ngắt hoàn thành đã xảy ra; tình huống chỉ xuất hiện trên phiên bản MCU có cache.
Một thiết bị đo dòng bị sai timestamp trong vài giây sau khi chỉnh giờ RTC, vì task tính chu kỳ xử lý từ đồng hồ có thể thay đổi thay vì thời gian đơn điệu.
Khi bắt đầu một chu kỳ định kỳ, task đọc tick count trước và sau phần xử lý; sau nhiều ngày hoạt động thiết bị xuất hiện phép tính khoảng thời gian sai ở vùng tràn bộ đếm tick.
Trên FreeRTOS với tick 1 kHz, người phát triển dùng delay 1 tick để tạo khoảng chính xác 1 ms; phép đo cho thấy thời gian đợi thực phụ thuộc điểm gọi so với ranh giới tick.
Một hệ thống dùng phần cứng timer độ phân giải micro giây để phát sự kiện, nhưng phép đo deadline được thực hiện bằng tick RTOS độ phân giải mili giây nên không phát hiện jitter ngắn.
Trong ứng dụng lấy mẫu âm thanh, một lần tắt ngắt kéo dài 500 micro giây làm mất mẫu dù thời gian xử lý bình quân của task chỉ 100 micro giây mỗi chu kỳ.
Thiết bị có tác vụ watchdog cần được đánh thức định kỳ, nhưng task ưu tiên thấp chỉ được chạy khi toàn bộ task cao nhường CPU; lỗi reset tăng trong đợt truyền dữ liệu liên tục.
Một tác vụ xử lý có đoạn critical section dài hơn nhiều so với dự tính; cùng lúc bộ điều khiển nhận tín hiệu giới hạn an toàn từ ISR và deadline hành động không được đáp ứng.
Trong hệ thống thu thập mẫu, thời gian giữa lúc ngoại vi phát ngắt và lúc task hoàn tất lưu mẫu thay đổi từ 2 đến 12 ms; yêu cầu của sản phẩm chỉ chấp nhận tối đa 5 ms.
Nhóm QA đo độ trễ bằng printf trong mỗi callback, nhưng sau khi gỡ printf độ trễ giảm mạnh; dữ liệu đo hiện tại chưa tách ảnh hưởng của công cụ đo khỏi hệ thống.
Trong một bo mạch chỉ có một timer phần cứng được chia sẻ cho nhiều thành phần, cấu hình thay đổi tần số timer làm lệch tick và các timeout trong ứng dụng RTOS.
Thiết bị xử lý giao thức yêu cầu phản hồi trong 3 ms sau gói nhận, nhưng thời gian truyền ngược qua UART chiếm hơn 2 ms; phân tích deadline hiện chỉ tính thời gian CPU.
Trên Zephyr, một delayed work được dùng cho việc cần chạy chính xác mỗi 10 ms, nhưng workqueue còn nhiều tác vụ khác nên thời điểm callback bắt đầu không ổn định.
Một công việc xóa bộ nhớ flash chiếm hàng chục mili giây trong cùng workqueue với xử lý tín hiệu kết nối, làm các callback kết nối bị đẩy lùi khi khối lượng ghi tăng.
Trong một firmware Zephyr, thread ưu tiên khác nhau dùng chung system workqueue, nhưng tác giả giả định mỗi work item tự mang ưu tiên thread gọi và vì vậy luôn chạy đúng deadline.
Ứng dụng Zephyr có hai thread cùng dùng k_msgq với kích thước phần tử cấu hình sai sau khi cấu trúc bản tin mở rộng; lỗi chỉ xuất hiện khi bản tin chứa trường mới.
Một task FreeRTOS truyền tham số qua task notification nhưng nhiều loại sự kiện khác nhau cùng dùng một giá trị thông báo; một sự kiện bị hiểu nhầm thành lệnh của nguồn khác.
Trong firmware Zephyr, hàm xử lý dữ liệu được chuyển từ thread riêng sang work item; tác vụ trở nên phụ thuộc backlog của workqueue và khó đáp ứng mục tiêu phản hồi đã công bố.
Một ứng dụng Zephyr bật một driver và tính năng mạng mới qua Kconfig, nhưng bộ nhớ SRAM tăng vượt giới hạn board trong khi logic tác vụ vẫn biên dịch thành công.
Trên một bo mạch Zephyr, device tree chọn nhầm chân interrupt của cảm biến; thread chờ dữ liệu liên tục timeout dù driver vẫn probe và phát log khởi tạo thành công.
Trong firmware FreeRTOS, cùng bộ middleware giao tiếp mạng chạy ổn trên MCU A nhưng trên MCU B task xử lý mạng ít khi được lập lịch do khác cấu hình ưu tiên, tick và stack.
Thiết bị chạy Zephyr dùng hai thread có mức ưu tiên đã được đổi sau lần nâng phiên bản; nhóm kiểm thử không có trace lịch chạy để chứng minh hành vi mới tương đương bản cũ.
Một bản port FreeRTOS sang MCU khác chưa cấu hình đúng ngưỡng ngắt dùng syscall, gây lỗi chỉ khi ngắt giao tiếp xen kẽ với hoạt động của scheduler.
Trong Zephyr, ứng dụng cấu hình thread ở chế độ cooperative để tránh tranh chấp nhưng một lệnh tính toán kéo dài 40 ms khiến dịch vụ hiển thị không cập nhật đúng nhịp.
Một sản phẩm có phiên bản FreeRTOS và Zephyr dùng cùng giao thức cảm biến; cách thức chờ tín hiệu và ranh giới timeout khác nhau làm thống kê mất mẫu giữa hai phiên bản không tương đồng.
Trên Zephyr, một work item được submit thêm nhiều lần khi lần xử lý trước chưa kết thúc; số thao tác thực tế khác số sự kiện được phát và dữ liệu thống kê mất đồng bộ.
Một thiết bị cấu hình hai k_timer khác nhau cho cùng chu kỳ, nhưng callback của timer này cập nhật dữ liệu mà callback timer kia đang tham chiếu; việc đồng bộ trạng thái chưa được xác định.
Trên FreeRTOS, task truyền thông được tạo động nhiều lần sau mỗi lần mất kết nối mà không hủy tài nguyên cũ; sau vài trăm chu kỳ tái kết nối hệ thống không tạo thêm task được.
Trong sản phẩm dùng cấp phát heap động cho bản tin, các khối kích thước không đều được tạo và giải phóng liên tục; sau nhiều ngày một yêu cầu cấp phát lớn thất bại dù tổng RAM trống còn đáng kể.
Thiết bị có bộ nhớ stack rất nhỏ cho task cảm biến, nhưng đường xử lý lỗi hiếm sử dụng mảng cục bộ lớn; chỉ khi cảm biến lỗi mới xảy ra hỏng dữ liệu tác vụ khác.
Một ứng dụng tạo nhiều task với cùng kích thước stack mặc định, khiến tổng tiêu thụ RAM vượt giới hạn khi bật thêm giao thức mạng; số liệu watermark stack chưa được thu thập.
Trong firmware sử dụng static allocation, một queue và bộ đệm thuộc vùng nhớ tĩnh được khai báo với lifetime ngắn hơn vòng đời RTOS; lỗi xuất hiện khi phần khởi tạo kết thúc.
Một task phát sinh bộ nhớ để xử lý mỗi gói dữ liệu và chỉ giải phóng ở đường chạy thành công; sau khi gói lỗi tăng, heap giảm dần và watchdog reset thiết bị.
Thiết bị có vùng SRAM dành riêng cho DMA và vùng nhớ thông thường; firmware chuyển con trỏ buffer giữa task nhưng không theo dõi vị trí cấp phát nên một số lần truyền thất bại.
Trong hệ thống có task ưu tiên cao và trung bình cùng cập nhật biến đếm dùng chung, giá trị tổng bị thiếu tăng khi CPU tải lớn dù từng phép đọc ghi riêng lẻ diễn ra rất nhanh.
Một chương trình dùng biến volatile để chia sẻ trạng thái nhiều bước giữa ISR và task; task đôi khi thấy cờ hợp lệ mới nhưng dữ liệu kèm theo còn là giá trị từ chu kỳ trước.
Khi firmware lưu cấu hình vào flash, mất điện xảy ra giữa hai bản ghi cập nhật; sau reboot các task đọc được cấu hình thuộc hai phiên bản khác nhau và đưa ra quyết định không nhất quán.
Một thiết bị cần ghi lại sự kiện an toàn trước khi reset, nhưng tác vụ log chờ queue có thể đầy trong lúc sự cố; bản dump sau reset thường thiếu những sự kiện cuối.
Trong hệ thống kết nối không dây, task nhận gói mạng tạo burst hàng trăm gói sau khi mạng phục hồi; task điều khiển và task ghi log tranh CPU và queue theo cách khác với tải bình thường.
Một firmware tự khởi động lại khi task bảo vệ dừng phản hồi, nhưng watchdog vẫn được cấp tín hiệu bởi một task phụ còn hoạt động nên không phát hiện lỗi chức năng chính.
Trên thiết bị sử dụng watchdog phần cứng, một task ưu tiên cao rơi vào vòng lặp vô hạn; task thấp không thể cấp tín hiệu watchdog, làm thiết bị reset nhưng không giữ được nguyên nhân gốc.
Một bộ điều khiển dùng tickless idle để giảm công suất nhưng sau khi kích hoạt, các lần đánh thức theo timer gần deadline bị trễ hơn so với bản chạy tick liên tục.
Thiết bị pin dùng chế độ deep sleep giữa hai lần đo cảm biến mỗi phút; sau khi thức dậy, một số peripheral và nguồn clock chưa sẵn sàng nhưng task đo đã bắt đầu xử lý.
Một firmware Zephyr có thread nền giữ một thiết bị ngoại vi luôn bận vì liên tục thăm dò trạng thái, khiến hệ thống không vào chế độ tiết kiệm điện dù các tác vụ chính hầu như ngủ.
Trên FreeRTOS, task dùng delay ngắn để kiểm tra mạng mỗi vài mili giây; thiết bị không đạt mục tiêu năng lượng do số lần đánh thức CPU cao dù lưu lượng mạng rất nhỏ.
Một bộ điều khiển vận hành trong môi trường nhiệt độ cao bị giảm tần số CPU theo cơ chế bảo vệ nhiệt; thời gian thực thi tác vụ tăng nhưng phân tích deadline vẫn dùng số đo ở nhiệt độ phòng.
Thiết bị điều khiển được chuyển sang MCU tần số thấp hơn để giảm chi phí; tài liệu kỹ thuật chỉ so tải CPU trung bình mà chưa kiểm tra thời gian thực thi xấu nhất và deadline.
Trong thử nghiệm hardware-in-the-loop, xung cảm biến đến đúng 1 kHz khi hệ thống rảnh nhưng xuất hiện cụm dồn khi bật giao tiếp CAN; nhóm chưa đo đầy đủ jitter tại đầu ra điều khiển.
Một nhóm kiểm thử chỉ xác minh deadline trên simulator, còn bo mạch thật có ngắt ngoại vi và DMA khác mô phỏng; một số chu kỳ điều khiển ngoài thực địa vượt ngưỡng cho phép.
Thiết bị có lỗi mất deadline một lần mỗi vài giờ nhưng log văn bản không đủ độ phân giải; chưa có trace chuyển task, ngắt và timestamp để xác định đường đi của sự kiện trễ.
Khi chạy stress test với tải CPU và giao tiếp cực đại, một task định kỳ vẫn giữ tỷ lệ hoàn thành cao nhưng thỉnh thoảng trễ rất lâu; báo cáo hiện chỉ có độ trễ trung bình và p95.
Một firmware sau cập nhật tăng số task từ 8 lên 12 và giảm thời gian rảnh, nhưng nhóm phát hành chưa có kiểm thử hồi quy về stack, queue overflow và deadline của các tác vụ cũ.
Trong thử nghiệm mất kết nối, tác vụ điều khiển cần chuyển sang trạng thái an toàn trong 20 ms nhưng sự kiện phát hiện mất mạng được gửi qua queue chung đang đầy bản tin thống kê.
Một thiết bị có quy trình cập nhật cấu hình từ xa trong khi tác vụ điều khiển vẫn chạy; bản cấu hình gồm nhiều trường phải đồng bộ nhưng từng trường đang được cập nhật riêng lẻ.
Trên hệ thống an toàn, một tác vụ giám sát nhận heartbeat của năm task mỗi chu kỳ; khi một task bị chậm nhưng vẫn hoạt động, chính sách heartbeat hiện tại không phân biệt trễ deadline với chết task.
Một MCU có nhiều nguồn interrupt với mức ưu tiên phần cứng khác nhau, nhưng tài liệu RTOS ghi thứ tự ưu tiên task; nhóm phân tích chưa kiểm tra tương tác giữa ưu tiên ISR và ưu tiên task.
Thiết bị đo năng lượng ghi timestamp ở ISR, lúc task nhận queue và lúc gửi dữ liệu; chênh lệch giữa ba mốc thay đổi theo tải, nhưng dashboard chỉ hiện độ trễ từ lúc task bắt đầu.
Trong thiết bị điều khiển chuyển động, sai lệch jitter chỉ xuất hiện khi đồng thời bật USB và bộ ghi log; nhóm triển khai cần xác định nguồn gây tranh chấp bus hoặc thời gian khóa tài nguyên.
Một thiết bị có yêu cầu khởi động tác vụ bảo vệ trước khi cho phép bật ngõ ra công suất, nhưng thứ tự tạo task và khởi tạo ngoại vi thay đổi sau khi bổ sung một module mới.
Trên nền tảng FreeRTOS, một task ưu tiên cao nhận dữ liệu sensor từ ISR trong khi tác vụ khác xóa buffer; lỗi race không tái hiện khi bật debug vì tốc độ thực thi bị thay đổi.
Một hệ thống Zephyr hỗ trợ nhiều cấu hình board khác nhau, nhưng một board có ít RAM hơn làm kích thước queue được giảm; tỷ lệ rơi thông điệp cao hơn khi dùng cùng tần số đầu vào.
Trong bo mạch vận hành 24/7, bộ đếm sự kiện 32 bit tăng liên tục với tốc độ cao; sau một thời gian dài thống kê chênh lệch và timeout bắt đầu sai gần thời điểm tràn.
Thiết bị RTOS có cơ chế phục hồi task sau lỗi nhưng việc tạo lại tài nguyên đồng bộ không đúng thứ tự; sau nhiều lần phục hồi, một số tác vụ đợi semaphore không bao giờ nhận được tín hiệu.
Khi phát hành firmware RTOS cho sản phẩm nhiều năm vòng đời, nhóm cần đối chiếu các mức ưu tiên, giới hạn stack, cấu hình tick và tài nguyên đồng bộ giữa các phiên bản nhưng chưa có bản mô tả cấu hình kiểm thử.
Trong thử nghiệm đồng thời nút dừng khẩn cấp, mất mạng và cập nhật cấu hình, hệ thống có ba sự kiện cạnh tranh; kết quả đầu ra phụ thuộc thứ tự lập lịch thay vì chính sách ưu tiên an toàn đã được thống nhất.
Đội phát triển cần quyết định một firmware dùng FreeRTOS hoặc Zephyr trên MCU RAM 128 KB và flash 512 KB, nhưng bài đánh giá hiện chỉ so độ quen thuộc của nhóm chứ chưa xét footprint, driver, timing và bảo trì.
Nhóm vận hành nhận thiết bị bị treo ngẫu nhiên sau 72 giờ; trace cuối cùng cho thấy một task giữ mutex, một task chờ queue và một ISR tiếp tục phát dữ liệu, nhưng chưa có cách liên kết các sự kiện thành chuỗi nguyên nhân.
