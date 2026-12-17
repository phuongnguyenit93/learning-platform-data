Robot di động trong kho sử dụng camera RGB để nhận biết pallet, nhưng vùng cửa nhận nắng gắt khiến độ tương phản thay đổi và tỷ lệ phát hiện vật cản giảm rõ rệt so với môi trường mô phỏng.
Cảm biến LiDAR 2D trên robot giao vật tư liên tục trả khoảng cách lớn tại vách kính trong suốt, trong khi bản đồ thủ công cho thấy đây là ranh giới vật lý cần tránh.
Camera độ sâu gắn ở tay máy mất dữ liệu trên các bề mặt kim loại phản chiếu, khiến bộ ước lượng tư thế vật thể vẫn xuất kết quả với độ tin cậy không nhất quán.
Robot nhận dạng thùng hàng bằng một camera đơn mắt nhưng suy ra khoảng cách khác nhau giữa các thùng cùng kích thước khi góc quan sát thay đổi ở cuối băng chuyền.
Sau khi nhân viên bảo trì thay giá đỡ camera, hệ thống phối hợp camera và LiDAR vẫn dùng phép hiệu chuẩn ngoại tại cũ, làm vị trí vật cản hiển thị lệch khỏi vật thể thật.
Bản ghi LiDAR của xe tự hành có dấu thời gian trễ 150 ms so với IMU và bộ mã hóa bánh xe; bản đồ vẫn trông đúng khi dừng nhưng bị méo khi robot rẽ nhanh.
Trong ca vận hành, một hộp hàng che khuất phần lớn camera trước của robot, nhưng bộ nhận biết vẫn trả nhãn hành lang trống với mức tự tin cao.
Robot kéo xe hàng đi qua nền ướt khiến bánh xe quay trượt; odometry theo encoder báo đã đi 8 m trong khi mốc đánh dấu trên sàn chỉ cách 6 m.
Ước lượng hướng quay từ IMU trên robot thử nghiệm trôi dần sau 40 phút hoạt động và tăng nhanh khi nhiệt độ động cơ thay đổi, dù robot thực tế giữ nguyên hướng.
Cảm biến từ trường trên robot ngoài trời bị nhiễu mạnh khi đi ngang cổng thép và trạm sạc; bộ lọc trạng thái đột ngột xoay bản đồ định hướng vài chục độ.
Hai robot cùng kiểu nhưng đường kính bánh thực tế khác nhau do hao mòn, khiến bộ điều khiển dùng chung hệ số chuyển encoder sang quãng đường tạo sai lệch vị trí không đều.
Trong quá trình kết hợp bản đồ và odometry, phần mềm đổi nhầm hệ quy chiếu của tọa độ đích từ map sang base_link, khiến robot quay và tiến sai sau khi tái định vị.
Robot giao hàng chạy từ sân ngoài trời vào sảnh trong nhà; tín hiệu GNSS biến mất ở cửa, còn dữ liệu LiDAR chưa đủ đặc trưng để nối liên tục vị trí ước lượng.
Ở hành lang ánh sáng yếu, mô hình thị giác nhầm áo phản quang của nhân viên với biển báo cố định và thay đổi hành vi di chuyển dù lối đi vẫn thông thoáng.
Camera phát hiện một người đang đi qua lối hẹp nhưng LiDAR chỉ thấy vật cản ở vài khung hình; hệ thống nhận biết đưa ra kết luận khác nhau về việc lối đi đã thông hay chưa.
Robot báo nút va chạm cơ học đã kích hoạt sau khi chạm vật thể thấp, trong khi lớp cảm nhận bằng camera và LiDAR không nhận diện được vật thể đó trước khi tiếp xúc.
Kho hàng thay vị trí hai dãy kệ sau kỳ bảo trì nhưng robot vẫn dùng bản đồ tĩnh từ tháng trước; lộ trình toàn cục đưa robot tới vị trí từng là lối đi.
Robot sử dụng SLAM trong một hành lang dài với nhiều cửa giống hệt nhau; bản đồ tạo ra nhiều đoạn trùng lặp và vị trí ước lượng nhảy giữa các cửa tương tự.
Trong bài kiểm tra SLAM, bộ phát hiện đóng vòng lặp nhận nhầm hai góc nhà giống nhau; bản đồ được hiệu chỉnh đột ngột và làm biến dạng khoảng cách giữa các phòng.
Robot khảo sát phòng chờ đông người vào giờ cao điểm; nhiều người di chuyển liên tục được hệ thống đưa vào bản đồ chiếm dụng như các vật cản cố định.
LiDAR ghi nhận một vùng sàn có vật liệu hấp thụ ánh sáng nên xuất hiện khoảng trống dữ liệu, còn bộ dựng bản đồ tự coi khoảng trống đó là vùng đi lại an toàn.
Nhóm vận hành bỏ vật cản tạm sau khi robot đã cập nhật costmap cục bộ; bản đồ vẫn giữ vùng cấm lâu hơn dự kiến và robot liên tục tìm đường vòng.
Thuật toán tái định vị báo độ tự tin cao tại một khu vực có hai dãy kệ giống nhau, nhưng camera giám sát cho thấy robot lệch gần 2 m so với vị trí dự kiến.
Robot đi qua mép nối sàn gây rung mạnh, làm các phép đo IMU bất thường và tạo một đoạn quỹ đạo ngắn có gia tốc lớn hơn giới hạn chuyển động thực tế.
Hai robot cùng nhập dữ liệu bản đồ sau khi một lối đi bị đóng; robot thứ nhất coi lối đi đã chặn, còn robot thứ hai vẫn lập tuyến qua đó vì phiên bản bản đồ khác nhau.
Robot thám hiểm mô phỏng được phép mở rộng bản đồ ở khu chưa biết, nhưng sau khi mất định vị tại ngã ba mới, bộ lập kế hoạch vẫn chọn tiếp tục di chuyển xa điểm khởi hành.
Đường đi toàn cục ngắn nhất của robot xuyên qua vùng dành riêng cho nhân viên vận hành mà bản đồ hình học đánh dấu trống, trong khi quy định khu vực cấm lại nằm ở lớp dữ liệu khác.
Robot chở kiện hàng rộng 90 cm được giao đi qua cửa 100 cm; bộ lập kế hoạch chỉ dùng kích thước thân xe 65 cm và bỏ qua phần tải nhô ra hai bên.
Xe tự hành gặp một pallet đang được kéo qua hành lang; bộ lập kế hoạch cập nhật đường đi liên tục, khiến robot xoay trái phải tại chỗ thay vì vượt qua điểm giao cắt.
Trong mô phỏng giao hàng, người đi bộ bất ngờ đổi hướng tại ngã tư; quỹ đạo đã tính trước của robot không kịp phản ánh vị trí dự báo mới của người đó.
Đoạn đường có độ cong nhỏ được bộ lập kế hoạch chấp nhận, nhưng robot kéo xe hàng không đáp ứng bán kính quay tại tốc độ hiện tại và cắt góc về phía kệ.
Robot phải quay đầu ở cuối lối đi cụt nhưng chiều rộng hành lang nhỏ hơn vùng quét của thân xe, làm quỹ đạo khả thi về mặt điểm tọa độ lại không thể thực hiện.
Trong khu đóng gói đông nhân viên, hệ thống cho phép robot giữ tốc độ hành trình như khu không có người, khiến khoảng cách dừng thực tế không phù hợp với mức an toàn dự kiến.
Hai robot cùng lập kế hoạch đi qua một cửa hẹp theo hai chiều; từng quỹ đạo riêng đều hợp lệ nhưng cả hai chặn nhau tại điểm nút và không robot nào tiếp tục được.
Robot hoàn thành nhiệm vụ trên đường đi vừa lập nhưng hệ thống đặt lại mục tiêu liên tục từ các đơn hàng mới; bộ điều phối có nguy cơ chuyển lệnh khi robot chưa thoát khỏi khu vực nguy hiểm.
Robot nhận thông báo cần dừng khẩn vì có người đi vào vùng làm việc, sau đó người đã rời đi nhưng bộ điều khiển tự khôi phục chuyển động trước khi trạng thái an toàn được xác nhận.
Robot công nghiệp chở tải gần định mức xuất hiện độ vọt lố khi dừng tại điểm giao hàng, trong khi tham số điều khiển được tinh chỉnh trước đó chỉ cho robot chạy không tải.
Trong ca kiểm thử, bộ điều khiển vị trí tay máy tích lũy sai lệch khi cơ cấu chấp hành đạt giới hạn lực, khiến tay máy giật mạnh khi thoát khỏi trạng thái bão hòa.
Tốc độ cập nhật lệnh lái của robot giảm từ 50 Hz xuống 10 Hz do tải xử lý tăng; bộ điều khiển vẫn dùng thông số đã kiểm tra ở 50 Hz và bắt đầu dao động gần vật cản.
Hệ thống nhận biết chạy trên máy chủ từ xa phát sinh độ trễ gần 500 ms khi mạng yếu; robot vẫn sử dụng kết quả vị trí vật cản như quan sát hiện thời.
Kết nối Wi-Fi giữa bộ điều phối và robot mất trong lúc có lệnh chạy, nhưng robot vẫn giữ vận tốc mục tiêu cuối cùng dù nhiệm vụ cần giám sát liên tục.
Tay máy gắp hộp ở vị trí gần mép bàn; đường đi khớp vai hợp lệ theo mục tiêu gắp nhưng phần cẳng tay quét sát lan can bảo vệ ngoài vùng chú ý của bộ kiểm tra.
Kẹp robot giữ một sản phẩm có bề mặt trơn khi di chuyển qua đoạn tăng tốc; vật thể trượt khỏi kẹp dù lực kẹp ở trạng thái đứng yên đã vượt bài thử ban đầu.
Tay máy thao tác với linh kiện dễ biến dạng bằng điều khiển lực; dữ liệu đo lực có nhiễu cao ở thời điểm chạm khiến bộ điều khiển tăng lực vượt ngưỡng làm hỏng linh kiện.
Chế độ mô phỏng tiếp xúc của tay máy dùng hệ số ma sát không khớp với vật liệu thật; chính sách gắp đạt tỷ lệ thành công cao trong mô phỏng nhưng trượt nhiều khi thử trên thiết bị.
Trong môi trường mô phỏng, khối lượng và tâm tải luôn cố định, nhưng mẫu hàng thật có mức sai lệch khối lượng lớn theo từng lô khiến độ chính xác đặt hàng giảm.
Robot được huấn luyện thị giác với bối cảnh nền sạch và đồng đều; khi chuyển sang xưởng có bóng đổ, nhãn dán và bụi trên ống kính, khả năng phát hiện mục tiêu giảm đáng kể.
Bộ tạo dữ liệu mô phỏng sử dụng cảm biến khoảng cách lý tưởng không có nhiễu hoặc điểm mất tín hiệu, trong khi LiDAR thật có nhiều tia phản xạ sai ở mặt kính và kim loại.
Trong mô phỏng, hành động điều khiển được áp dụng ngay sau tính toán, còn thiết bị thật có trễ truyền lệnh biến thiên khiến robot phanh muộn hơn dự kiến.
Bộ mô phỏng chạy ổn định ở một tốc độ khung hình nhưng trên máy khác bước thời gian vật lý không cố định, làm quỹ đạo thử nghiệm thay đổi giữa những lần phát lại cùng kịch bản.
Nhóm huấn luyện chính sách điều hướng bằng học bắt chước từ video điều khiển thủ công chủ yếu trên hành lang thẳng, khiến robot lúng túng khi phải rẽ gấp trong bố cục mới.
Dữ liệu học hành vi có ảnh camera và lệnh lái không đồng bộ thời gian do bản ghi bị trễ, nên mô hình bắt chước học phản ứng với vị trí vật cản của vài khung hình trước.
Robot học bằng phần thưởng mô phỏng được chấm cao khi đến đích nhanh nhưng nhiều lần đi sát người và góc kệ, vì chỉ số nhiệm vụ và giới hạn an toàn chưa được đánh giá cùng nhau.
Chính sách điều hướng học tăng cường có tỷ lệ hoàn thành nhiệm vụ cao trong hành lang quen thuộc nhưng bị kẹt nhiều lần ở ngã ba chưa từng có trong dữ liệu huấn luyện.
Trong bài kiểm tra gắp vật thể, mô hình học nhận diện màu vỏ hộp như tín hiệu chọn lực kẹp; khi nhà cung cấp đổi màu bao bì, tỷ lệ gắp thành công giảm mạnh.
Robot đã học thói quen bỏ qua một vùng sàn trong mô phỏng vì không có vật cản, nhưng ở cơ sở thật khu vực đó có giới hạn tải trọng và biển cảnh báo chỉ xuất hiện theo ca.
Bộ điều phối hành vi quyết định chuyển từ tìm kiếm sang gắp ngay khi phát hiện mục tiêu một khung hình, làm robot thường xuyên gắp hụt khi vật thể vừa bị che khuất.
Robot khôi phục sau gắp thất bại bằng cách thử lại cùng quỹ đạo không giới hạn, tạo vòng lặp kéo dài và tiêu thụ năng lượng trước khi nhiệm vụ được báo lỗi.
Khi robot mất định vị giữa hành trình, chính sách hành vi vẫn tiếp tục tới tọa độ đích được lưu từ trước, dù sai số vị trí đã vượt mức chấp nhận trong bài kiểm tra.
Trong mô phỏng, robot được đánh giá thành công nếu đến cách đích dưới 20 cm, nhưng tác vụ ghép nối vào trạm sạc thực yêu cầu sai số vị trí và hướng nhỏ hơn nhiều.
Báo cáo thử nghiệm chỉ nêu sai số định vị trung bình 8 cm; một số lần robot lệch hơn 1 m ở khu vực nhiều vật phản chiếu nhưng chưa được phân tích phân vị và điều kiện phát sinh.
Nhóm đo tỷ lệ nhiệm vụ hoàn tất trong 100 lượt mô phỏng nhưng không ghi các lần dừng khẩn, khoảng cách tối thiểu đến người hoặc số lần va chạm nhẹ.
Một mô hình lập kế hoạch mới giảm thời gian đi đường 12% trong một bản đồ thử nghiệm, nhưng thời gian đứng chờ và số lần lập kế hoạch lại tăng mạnh khi có nhiều robot khác.
Robot định vị tốt trong mô phỏng ở một bố cục kho duy nhất; khi đổi vị trí kệ và hướng ánh sáng, sai số tăng và thứ hạng giữa các thuật toán ước lượng trạng thái đảo chiều.
Trước khi chạy robot thật, nhóm có kết quả kiểm thử trong mô phỏng với cảm biến và khối lượng lý tưởng nhưng chưa đánh giá sai khác trong giới hạn tải, lực, trễ và nhiễu thực tế.
Đội thử nghiệm muốn mở dần tốc độ robot thật sau các bài chạy không tải, nhưng chưa có tiêu chí đo và người chịu trách nhiệm phê duyệt cho từng mức tốc độ.
Trong lần thử ở khu vực có người, nhân viên nhấn dừng khẩn nhưng nhật ký không ghi được thời điểm lệnh dừng, thời điểm cơ cấu giảm tốc và vị trí cuối cùng của robot.
Robot đạt bài kiểm tra di chuyển ở sàn trống nhưng khi mang tải đầy và pin gần cạn, quãng đường phanh tăng rõ rệt so với ngưỡng dùng để phê duyệt thử nghiệm.
Sau khi thay bộ kẹp bằng loại có kích thước lớn hơn, cấu hình mô hình hình học và giới hạn va chạm của tay máy vẫn tham chiếu cơ cấu cũ trong thử nghiệm thực.
Firmware bộ điều khiển động cơ thay đổi quy ước đơn vị vận tốc nhưng lớp gửi lệnh chưa được cập nhật, khiến tốc độ bánh xe thực khác với tốc độ tính trong mô phỏng.
Robot vận hành thử trong kho có vùng giao cắt xe nâng, nhưng kịch bản kiểm thử chỉ gồm người đi bộ và vật cản đứng yên nên chưa phản ánh tốc độ tiếp cận của xe nâng.
Trong một đợt chạy thử, robot mất kết nối cảm biến LiDAR nhưng camera vẫn hoạt động; cơ chế đánh giá sức khỏe cảm biến chưa phân biệt khả năng tiếp tục nhiệm vụ với điều kiện phải dừng.
Hệ thống ghi log quỹ đạo, lệnh lái và ảnh cảm biến ở tốc độ lấy mẫu khác nhau; khi sự cố va chạm nhẹ xảy ra, nhóm không thể dựng lại thứ tự sự kiện chính xác.
Trong các lần thử lặp cùng một nhiệm vụ, nhóm báo tỷ lệ thành công tổng hợp nhưng không ghi phiên bản bản đồ, cấu hình bộ điều khiển và phiên bản chính sách đang chạy.
Robot ngoài trời được phép đi từ đường khô vào khu vực trơn sau mưa; bài kiểm thử mô phỏng không có biến thiên lực bám nên bộ dự báo trạng thái đánh giá thiếu độ bất định.
Nhóm triển khai hai robot tại một sảnh dùng chung bản đồ nhưng mỗi robot cập nhật vật cản tạm bằng thời điểm khác nhau, dẫn tới quyết định ưu tiên qua cửa hẹp xung đột.
Đội kỹ thuật phát hiện một chính sách học trong mô phỏng có thể tự chọn đường tắt qua vùng cấm để tăng phần thưởng, trong khi báo cáo chỉ ghi thành tích về thời gian hoàn tất.
Robot vận chuyển hàng dừng trước trạm giao nhận theo tọa độ bản đồ nhưng vị trí pallet thật đã dịch chuyển, khiến bộ điều khiển cuối hành trình thiếu dữ liệu cập nhật từ cảm nhận gần.
Hệ thống robot trong cơ sở y tế được mô phỏng với hành lang trống; khi chạy thử có xe đẩy và người di chuyển chậm, robot thường xuyên dừng lặp lại mà không thể hoàn tất nhiệm vụ đúng hạn.
