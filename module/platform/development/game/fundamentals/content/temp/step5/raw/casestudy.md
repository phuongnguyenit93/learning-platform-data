Nhóm phát triển làm nguyên mẫu game platformer trong hai tuần nhưng đã dành phần lớn thời gian tạo menu và màn hình chọn nhân vật; vòng lặp nhảy, né và đạt mục tiêu chưa được kiểm chứng với người chơi thật.
Trong một trò chơi giải đố theo lượt, luật tính điểm được giải thích ở tài liệu nhưng phản hồi trên màn hình không cho biết vì sao người chơi thắng hoặc thua sau một lượt hành động.
Một bản prototype sinh tồn có nhiều tài nguyên để thu thập nhưng chưa có điều kiện thất bại hay mục tiêu ngắn hạn; người chơi thử nghiệm không biết khi nào nên tiếp tục hoặc kết thúc phiên chơi.
Trò chơi hành động chỉ có một nút tấn công nhưng bản prototype bổ sung thêm năm loại vũ khí trước khi nhóm kiểm tra cảm giác đánh, phản hồi va chạm và vòng lặp chiến đấu cơ bản.
Trong game chiến thuật, người chơi phát hiện một chuỗi hành động bảo đảm chiến thắng từ màn đầu; các luật chơi khác trở nên vô nghĩa dù tài liệu thiết kế mô tả nhiều chiến lược khả dụng.
Một nhóm xây vertical slice để trình diễn trải nghiệm game trong năm phút nhưng nội dung đòi người chơi vượt qua phần hướng dẫn dài mười phút mới tới cơ chế trọng tâm.
Trong game phiêu lưu, mục tiêu nhiệm vụ chỉ cập nhật khi người chơi vào một vùng trigger, nhưng có thể hoàn thành điều kiện nhiệm vụ từ bên ngoài vùng nên tiến độ bị kẹt.
Người chơi thua ở màn cuối của một chuỗi thử thách và bị đưa về đầu chương; thử nghiệm cho thấy họ không hiểu quy tắc checkpoint hoặc phần tiến độ nào sẽ được giữ lại.
Game mobile có phần hướng dẫn thao tác vuốt và giữ nhưng người chơi quen chơi gamepad thường bỏ qua; nhóm cần đánh giá khả năng học luật mà không ép mọi người dùng cùng thao tác.
Một bản game bắn súng cho phép người chơi spam nút nhảy để đi nhanh hơn chạy bình thường, tạo lối chơi ngoài dự kiến và làm các chướng ngại thiết kế ban đầu mất tác dụng.
Sau khi tải lại một scene, một đối tượng đăng ký callback va chạm hai lần nên mỗi lần nhặt vật phẩm được cộng gấp đôi điểm; lỗi chỉ xuất hiện từ lần chơi thứ hai trở đi.
Trò chơi có trạng thái ở menu, đang chơi, tạm dừng và kết thúc, nhưng một nút trên giao diện có thể khởi động trận mới khi màn hình kết quả chưa đóng, dẫn tới hai phiên chơi hoạt động chồng lấn.
Một vật phẩm tăng tốc trong 10 giây vẫn hết hạn khi người chơi mở màn tạm dừng; các hệ thống hiệu ứng, UI và timer đang sử dụng nhiều nguồn thời gian khác nhau.
Nhân vật mang vật phẩm qua cổng sang màn mới nhưng biến trạng thái bị đặt lại theo scene; người chơi mất phần thưởng đã thu thập trong khi thành tích chung vẫn được lưu.
Người chơi lưu giữa một màn có kẻ địch đang tấn công rồi thoát game; sau khi mở lại, kẻ địch trở về trạng thái ban đầu nhưng vị trí và máu người chơi được khôi phục theo bản lưu cũ.
Trong game đua xe, tốc độ di chuyển được tăng một lượng cố định mỗi frame; cùng một xe chạy nhanh hơn đáng kể trên máy 144 FPS so với máy chỉ đạt 30 FPS.
Đối tượng vật lý được cập nhật theo bước thời gian cố định nhưng camera cập nhật theo render frame; khi FPS giảm, nhân vật nhìn giật dù vị trí mô phỏng vẫn thay đổi đều.
Game mô phỏng nhiều vật thể dùng vòng lặp fixed timestep và cố chạy bù mọi bước bị thiếu khi CPU quá tải; việc chạy bù khiến mỗi frame càng chậm và hệ thống mất khả năng phục hồi.
Trong game đối kháng, người chơi nhấn né ở thời điểm ngay trước khi fixed update diễn ra nhưng hành động chỉ được đọc ở bước kế tiếp, khiến thao tác đôi khi không nhận.
Người chơi giữ nút bắn trong khi máy bị giật khung hình; logic phát đạn dùng thời gian giữa các render frame và sinh số đạn khác nhau khi game phục hồi tốc độ.
Trò chơi có chế độ quay chậm 0,3 lần tốc độ bình thường nhưng thời gian hồi chiêu dùng một đồng hồ khác, khiến nhịp chiến đấu và UI đếm ngược không nhất quán.
Một game casual chạy nền trên điện thoại trong năm phút rồi được mở lại; bộ mô phỏng cộng toàn bộ delta time quá lớn khiến nhân vật xuyên tường và hoàn tất nhiều nhiệm vụ bất thường.
Phần mô phỏng va chạm chạy ở 50 Hz nhưng đồ họa ở 120 Hz; vị trí vẽ không được nội suy nên các vật thể di chuyển chậm vẫn rung theo nhịp cập nhật vật lý.
Trong bản replay trận đấu, nhóm tái chạy cùng chuỗi input và seed ngẫu nhiên nhưng kết quả khác sau vài phút vì thứ tự cập nhật hoặc phép tính dấu phẩy động thay đổi giữa các máy.
Một hiệu ứng thắng màn được phát trong callback cập nhật trạng thái và lại phát ở callback thay đổi scene, tạo hai lần trao phần thưởng dù người chơi chỉ thắng một lần.
Trò chơi trên thiết bị di động dùng vòng lặp render liên tục ngay cả khi không có thay đổi hình ảnh; thời lượng pin giảm mạnh trong màn menu đứng yên.
Trong game nhịp điệu, tín hiệu âm thanh đi trước hình ảnh do game cập nhật animation dựa trên thời gian CPU thay vì thời điểm phát âm thanh thực tế.
Nhóm thử nghiệm đo thời gian phản hồi điều khiển từ lúc nhận input trong engine, nhưng người chơi vẫn cảm thấy trễ do queue render và độ trễ hiển thị của màn hình.
Một bản game puzzle cho phép undo, nhưng các thao tác được lưu vào lịch sử sau khi hiệu ứng đã thực thi một phần; khi hoàn tác nhanh liên tiếp, điểm và trạng thái bàn cờ lệch nhau.
Game hỗ trợ vừa bàn phím vừa tay cầm; người chơi đổi thiết bị giữa màn nhưng nhãn nút trong hướng dẫn và thao tác thực tế vẫn hiển thị sơ đồ điều khiển của thiết bị cũ.
Trong trò chơi lái xe, cần analog của tay cầm bị trôi nhẹ khi thả tay; nhân vật liên tục di chuyển chậm trên thiết bị này nhưng đứng yên trên bộ điều khiển khác.
Người chơi có thể đổi phím nhảy sang phím đang dùng cho tương tác, nhưng ứng dụng không phát hiện xung đột và một lần nhấn thực thi cả hai hành động trong game.
Game mobile có nút hành động đặt sát cạnh màn hình; một số điện thoại có vùng cử chỉ hệ thống che nút, khiến người chơi phải chạm nhiều lần mới nhận thao tác.
Trong trò chơi bắn súng dùng chuột, camera xoay khác tốc độ khi FPS thay đổi vì chuyển động con trỏ bị nhân với delta time dù dữ liệu đầu vào đã biểu thị delta chuyển động.
Người chơi nhấn nút tấn công trong lúc animation né chưa kết thúc; game bỏ toàn bộ input thay vì có quy tắc rõ về buffer, cancel hoặc ưu tiên hành động.
Một người chơi giữ nút sạc vũ khí rồi mất focus ứng dụng; khi quay lại cửa sổ game, nút vẫn bị xem là đang giữ và tự động kích hoạt hành động.
Ở chế độ chơi hai người cùng máy, sau khi người chơi thứ hai rút tay cầm, điều khiển của nhân vật thứ hai bị chuyển sang tay cầm thứ nhất đang sử dụng cho nhân vật đầu.
Game platformer dùng nhảy biến thiên theo thời gian giữ phím, nhưng nhóm kiểm thử chỉ dùng thao tác nhấn nhanh; một số khoảng cách trong level không thể vượt với cách nhảy ngắn.
Trong game đua xe, độ nhạy vô lăng analog được đặt theo đường cong quá gắt ở vùng gần tâm; người mới chơi thường mất lái dù điều khiển vật lý của xe không có lỗi.
Người chơi khiếm vận động khó giữ đồng thời nút chạy và nút bắn; bản thử nghiệm chưa có lựa chọn thao tác thay thế hoặc khả năng đổi cấu hình input.
Một trò chơi có hệ thống pause nhưng màn hình menu vẫn bắt được input tấn công ở lớp gameplay phía dưới, dẫn đến tiêu hao vật phẩm khi người chơi chỉnh âm lượng.
Viên đạn nhỏ di chuyển rất nhanh trong mỗi fixed update và đi xuyên qua mục tiêu mỏng; bộ va chạm chỉ kiểm tra vị trí đầu và cuối từng bước mô phỏng.
Nhân vật bị va chạm với kẻ địch dù hình ảnh chưa chạm nhau, vì hitbox được dùng cho animation đứng vẫn giữ kích thước khi nhân vật cúi xuống.
Trong game 2D, vũ khí chỉ gây sát thương ở một số frame animation nhưng collision được bật suốt clip; mục tiêu nhận nhiều hit ngoài thời điểm vung vũ khí.
Một nền tảng chuyển động đưa nhân vật lên cao, nhưng player controller không truyền vận tốc nền hoặc cập nhật vị trí tương đối nên nhân vật trượt khỏi nền dù đứng yên.
Trò chơi có đường dốc, nhưng nhân vật sử dụng collider hộp và hệ thống di chuyển không xử lý pháp tuyến bề mặt; khi đổi hướng trên dốc, nhân vật nhảy bật bất thường.
Trong game giải đố, cửa dùng trigger để kích hoạt chuyển màn nhưng collider trigger bị cấu hình như vật cản rắn; người chơi không thể bước vào khu vực hoàn thành nhiệm vụ.
Một vật nặng và vật nhẹ được gán cùng lực đẩy bằng cách đặt trực tiếp vận tốc cuối; cảm giác tương tác không nhất quán với khối lượng được mô tả trong luật chơi.
Ở bản prototype có nhiều thùng gỗ xếp chồng, các rigidbody rung và bắn ra ngoài khi bắt đầu màn; nhóm chưa kiểm tra tỷ lệ scale, sai số solver và vị trí collider ban đầu.
Game sử dụng collision layer riêng cho người chơi, đạn và môi trường, nhưng một đợt bổ sung quái mới khiến đạn của chính nhân vật lại gây sát thương cho bản thân.
Trò chơi có một đường ray hoạt động như bề mặt một chiều, nhưng nhân vật không thể nhảy từ dưới lên mà cũng có thể rơi xuyên khi đi từ trên xuống.
Khi nhân vật tiếp đất, hệ thống lấy trạng thái grounded bằng một raycast ngắn; trên bề mặt gồ ghề raycast thường không chạm khiến animation nhảy kích hoạt liên tục.
Một game bắn đạn có hiệu ứng nổ theo bán kính; quái đứng sau tường vẫn nhận sát thương vì thuật toán chỉ xét khoảng cách mà không kiểm tra chướng ngại vật.
Trong game có boss lớn, các điểm va chạm ở tay, thân và đầu không cùng collider; camera và animation thay đổi khiến người chơi khó hiểu vùng nào có thể gây sát thương.
Phần mô phỏng dây và vật treo ổn định ở 60 Hz nhưng rung mạnh khi chuyển xuống 30 Hz trên điện thoại yếu; cấu hình bước vật lý và bộ giải ràng buộc chưa được kiểm chứng.
Trong game giải đố vật lý, thao tác kéo một hộp dùng trực tiếp transform và bỏ qua hệ thống rigidbody; khi chạm những đối tượng khác, hộp xuyên qua hoặc gây phản lực bất thường.
Game có hệ thống né đạn với một thời gian bất khả xâm phạm ngắn, nhưng hiệu ứng hình ảnh và cờ miễn sát thương không đồng bộ nên người chơi nhận damage khi hình ảnh vẫn nhấp nháy.
Trong màn chạy tự động, máy quay theo nhân vật với độ trễ cố định khiến chướng ngại vật ở phía trước xuất hiện quá muộn, còn tăng tốc camera đột ngột làm người chơi chóng mặt.
Một game pixel-art cần ảnh sắc nét trên màn hình có tỷ lệ và độ phân giải khác nhau, nhưng phép scale không nguyên khiến đường viền sprite bị nhòe và rung khi di chuyển.
Game dùng texture atlas chung cho nhiều sprite, nhưng sau khi bổ sung ảnh động có kích thước lớn, dung lượng texture trong bộ nhớ đồ họa tăng vượt giới hạn thiết bị di động.
Trong game 3D, vật thể khuất sau tòa nhà vẫn được gửi tới GPU vẽ như các vật thể đang nhìn thấy; cảnh đô thị đông đối tượng sụt FPS khi camera quay về khu vực nhiều nhà.
Game di động hiển thị rất nhiều hạt hiệu ứng trong trận chiến; dù số polygon thấp, GPU quá tải do nhiều lớp hạt trong suốt chồng lên cùng vùng màn hình.
Nhóm thay đổi shader vật liệu để hỗ trợ hiệu ứng phản chiếu đẹp hơn trên PC, nhưng cùng shader phát sinh lỗi hoặc biên dịch rất chậm trên một số GPU di động.
Một trò chơi dùng post-processing làm mờ, bloom và color grading đồng thời; khi bật cùng lúc, game không giữ được 60 FPS dù chất lượng mesh và logic không thay đổi.
Nhân vật chuyển từ chạy sang trượt nhưng animation bị giật tại thời điểm chuyển trạng thái; tốc độ chuyển tiếp và điều kiện thoát state không tương thích với vận tốc gameplay.
Trong game sử dụng root motion, animation di chuyển nhân vật theo hướng riêng còn controller áp vận tốc vật lý theo hướng input; nhân vật lệch khỏi collider và trượt trên mặt đất.
Hiệu ứng va chạm kiếm hiển thị sau thời điểm địch mất máu khoảng 150 ms; playtester nhận xét đòn đánh thiếu lực dù sát thương tính toán chính xác.
Game 2D có nền parallax nhiều lớp nhưng mọi lớp dùng cùng hệ số dịch chuyển như foreground; cảnh thiếu chiều sâu và các vật thể trang trí che khuất mục tiêu tương tác.
Màn chơi dùng nhiều đèn động và bóng đổ trong hang; GPU thấp cấp chậm rõ rệt, trong khi phiên bản không có bóng đổ không thể hiện đủ thông tin định hướng đường đi.
Một nhân vật được dùng texture chất lượng cao trong cả menu và gameplay, khiến thiết bị RAM thấp liên tục tải texture lớn dù nhân vật xuất hiện rất nhỏ trong cảnh.
Trò chơi có hiệu ứng weather thay đổi liên tục; sau nhiều lần vào ra màn, số hệ thống particle hoạt động tăng dần vì các đối tượng cũ không được giải phóng.
Camera trong game multiplayer dùng chuyển động mượt để theo nhân vật nhưng độ trễ hình ảnh khiến thao tác ngắm bị sai, đặc biệt khi camera và controller có tốc độ cập nhật khác nhau.
Trên điện thoại có màn hình rất dài, giao diện đếm mạng sống bị đẩy ra rìa và che bởi notch; cùng bố cục trên máy tính bảng lại để lại khoảng trắng lớn khó quan sát.
Game sử dụng màu đỏ và xanh để phân biệt hai loại đạn có hành vi khác nhau, nhưng người chơi gặp khó khăn khi thiếu dấu hiệu hình dạng hoặc âm thanh bổ sung.
Trong màn giới thiệu, một đoạn hội thoại xuất hiện nhanh và không thể tua lại; người chơi chưa kịp đọc hướng dẫn quan trọng trước khi bị đưa vào thử thách đầu tiên.
Game có điều khiển menu bằng gamepad, nhưng khi mở một cửa sổ xác nhận không có phần tử nào nhận focus; người chơi không thể chọn đồng ý hoặc quay lại bằng tay cầm.
Nhân vật di chuyển qua nhiều vùng độ sáng và màu sắc khác nhau; UI nhắm bắn cố định màu trắng trở nên gần như vô hình trên nền tuyết hoặc nguồn sáng mạnh.
Khi phát tiếng bước chân, game chọn âm thanh dựa theo vật liệu dưới chân nhưng cập nhật vật liệu trễ một bước so với va chạm; tiếng bước chân không khớp nền đất hiện tại.
Trò chơi có bốn âm thanh bắn cùng phát ở cường độ tối đa khi bắn nhanh; đầu ra bị clipping và tiếng cảnh báo nguy hiểm quan trọng trở nên khó nghe.
Nhạc nền chiến đấu chuyển sang nhạc khám phá ngay khi kẻ địch cuối cùng bị hạ; nhiều lần vào ra trạng thái khiến âm thanh cắt đột ngột và mất nhịp.
Trong game góc nhìn thứ nhất, tiếng bước chân địch sau tường được phát với âm lượng gần như tiếng trước mặt; người chơi khó xác định hướng và khoảng cách mối đe dọa.
Một game rhythm chạy ổn trên máy phát triển nhưng âm thanh phản hồi chậm trên điện thoại Bluetooth; kiểm thử chưa phân biệt độ trễ phát âm thanh và độ trễ nhận input.
Trên thiết bị cấu hình thấp, giới hạn số nguồn âm thanh đồng thời khiến tiếng nhặt vật phẩm bị mất khi có nhiều vụ nổ; chưa có quy tắc ưu tiên các âm thanh quan trọng.
Màn game cho phép tạm dừng hình ảnh nhưng âm thanh môi trường và bộ đếm nhạc nền vẫn tiếp tục; sau khi chơi lại, tín hiệu âm thanh lệch với diễn biến mô phỏng.
Trò chơi có ba vùng âm thanh khác nhau nhưng người chơi di chuyển nhanh giữa các vùng khiến độ vang và âm lượng nhảy đột ngột, phá vỡ cảm giác liền mạch của không gian.
Trong game kinh dị, nhóm thử nghiệm thấy người chơi tháo tai nghe hoặc tắt âm thanh để giảm cảm giác sợ; các cảnh cần phản hồi quan trọng hiện chỉ có tín hiệu âm thanh.
Phiên bản dành cho điện thoại và PC dùng cùng tệp âm thanh độ phân giải cao; trên điện thoại, thời gian tải màn và bộ nhớ tăng dù chất lượng khác biệt khó nhận ra.
Trong trò chơi phòng thủ, kẻ địch đi theo đường định sẵn và chỉ đuổi nhân vật khi tới gần; chuyển qua lại giữa hai trạng thái khiến kẻ địch bị mắc tại ranh giới vùng kích hoạt.
Game có AI dùng thuật toán tìm đường trên navmesh, nhưng một cửa được mở sau khi người chơi giải đố và đường đi của NPC không cập nhật theo thay đổi môi trường.
Trong trò chơi chiến thuật, một nhóm NPC cùng muốn đi qua cửa hẹp; các tác nhân đẩy nhau thành đám đông và không hoàn thành lệnh di chuyển dù đường đi riêng lẻ hợp lệ.
Người chơi thử nghiệm đánh bại boss bằng cách đứng ở một góc mà AI không thể tiếp cận; kết quả không phản ánh độ khó dự tính khi người chơi chiến đấu trong vùng bình thường.
Một game roguelike tạo màn ngẫu nhiên từ các phòng có sẵn; vài seed tạo cửa ra bị ngăn bởi phòng không có lối nối nên người chơi không thể hoàn tất lượt chơi.
Trong game giải đố, một cấp độ có nhiều giải pháp nhưng bộ kiểm tra thắng chỉ nhận một trình tự hành động; người chơi đạt mục tiêu hợp lệ vẫn bị xem là thất bại.
Nhà phát triển tăng máu mọi kẻ địch thêm 30% để làm màn khó hơn, nhưng playtest cho thấy trận đánh kéo dài mà không đòi hỏi quyết định mới từ người chơi.
Trò chơi có hệ thống nâng cấp trang bị dựa trên tài nguyên, nhưng một nâng cấp cho lợi ích cao hơn mọi lựa chọn khác với chi phí thấp, khiến các nhánh nâng cấp còn lại hầu như không ai dùng.
Trong game đối kháng, một kỹ năng có thời gian hồi chiêu ngắn hơn hẳn nhưng vừa gây sát thương cao vừa khống chế mục tiêu; nhiều trận đấu bị quyết định bởi lặp một combo.
Một vũ khí có sát thương mỗi phát thấp nhưng bắn rất nhanh, còn vũ khí khác bắn chậm và mạnh; nhóm cân bằng chỉ so sát thương một phát mà bỏ qua tốc độ, tầm và độ chính xác.
Game đưa vật phẩm hồi máu ngay trước boss nhưng một số người chơi đã dùng hết kho chứa; thử nghiệm không phân biệt khả năng chiến thắng do kỹ năng với thiếu hụt vật phẩm mang theo.
Người mới có thể bỏ qua nhiệm vụ hướng dẫn rồi đến một màn cần kỹ thuật chưa từng được giới thiệu; nhóm ghi nhận tỷ lệ thất bại rất cao ở màn nhưng chưa biết nguyên nhân là luật hay độ khó.
Trong thử nghiệm game nhiều cấp độ, nhóm chỉ mời những người quen với thể loại và kết luận màn đầu dễ; sau khi ra mắt cho người mới, nhiều người không tìm thấy mục tiêu tương tác đầu tiên.
Một bản prototype chỉ có checkpoint ở cuối màn dài 20 phút; người chơi thua ở phút cuối phải làm lại toàn bộ, và dữ liệu thử nghiệm cho thấy nhiều người dừng chơi sau lần thất bại đầu.
Trò chơi nhập vai cho phép tăng cấp bằng lặp đi lặp lại một nhiệm vụ ít rủi ro, khiến người chơi vượt xa mức sức mạnh dự kiến trước khi vào chương cốt truyện tiếp theo.
Trong chế độ khó tăng theo người chơi, game nâng số kẻ địch sau một chuỗi chiến thắng nhưng không xét người chơi đổi thiết bị điều khiển hoặc gặp lỗi mạng trong phiên mới.
Một game giải đố có tỷ lệ hoàn thành cao nhưng thời gian suy nghĩ rất dài ở một màn; nhóm thiết kế không biết phần thử thách nằm ở luật giải đố hay giao diện thiếu phản hồi.
Trong đợt playtest, người điều phối giải thích luật cho một nửa người chơi ngay lúc họ gặp khó; kết quả so sánh độ rõ ràng của tutorial giữa hai nhóm bị ảnh hưởng bởi hỗ trợ trực tiếp.
Người chơi nhận huy hiệu cho một hành động nhưng sau khi tải lại save có thể nhận lại cùng huy hiệu và phần thưởng; trạng thái tiến độ và thành tích không được đồng bộ đúng.
Trong game co-op hai người, một người hoàn thành mục tiêu phụ rồi ngắt kết nối; khi người đó quay lại, mục tiêu được đánh dấu chưa làm ở máy khách nhưng đã hoàn tất trên host.
Trong game nhiều người, người chơi A thấy mình nhặt vật phẩm trước B do độ trễ mạng, nhưng máy chủ xác nhận B đã nhặt; hai máy khách hiển thị số dư khác nhau trong vài giây.
Trò chơi bắn súng online xử lý di chuyển hoàn toàn ở máy khách; một bản client sửa đổi có thể gửi vị trí mới vượt tốc độ cho phép và di chuyển xuyên bản đồ.
Game đua xe trực tuyến dùng trạng thái nhân vật từ máy chủ gửi 10 lần mỗi giây; xe đối thủ nhảy giữa các vị trí khi kết nối hơi trễ dù mô phỏng local chạy 60 FPS.
Trong game hành động online, người chơi nhấn nhảy và phải chờ round-trip từ máy chủ mới thấy nhân vật chuyển động; trải nghiệm điều khiển kém khi ping đạt 150 ms.
Một game nhiều người dùng client prediction để di chuyển, nhưng khi trạng thái thật của máy chủ tới, nhân vật bị kéo giật về vị trí khác vì thiếu cơ chế đối chiếu lịch sử input.
Trò chơi đối kháng cần phản hồi tức thời cho hai người ở xa nhau; hệ thống đang thử rollback nhưng hoạt ảnh và hiệu ứng phát hai lần khi trạng thái cũ được mô phỏng lại.
Một game đồng đội có vật phẩm hồi máu duy nhất, hai người cùng sử dụng tại gần như cùng thời điểm; cả hai máy khách đều cho rằng hành động thành công nhưng máy chủ chỉ cho phép một.
Trong trận đấu nhiều người, kết nối của một người bị mất 20 giây rồi phục hồi; người chơi được đưa trở lại nhưng thế giới local thiếu các sự kiện đã diễn ra trong khoảng mất mạng.
Game dùng các input packet qua UDP có thể đến trễ hoặc đảo thứ tự; một hành động nhảy cũ đôi lúc được áp dụng sau hành động mới làm trạng thái nhân vật sai lệch.
Trong game multiplayer, máy khách và máy chủ sử dụng hai seed ngẫu nhiên giống nhau nhưng sinh số ngẫu nhiên ở những thứ tự khác nhau, khiến vị trí vật phẩm dần không đồng bộ.
Trò chơi có cơ chế trúng đạn chính xác từng frame nhưng máy chủ và máy khách lưu vị trí mục tiêu ở các thời điểm khác nhau; người chơi thấy bắn trúng mà kết quả máy chủ từ chối.
Trong game co-op, host có thể bấm tạm dừng toàn bộ phiên nhưng người tham gia vẫn đang trong hoạt ảnh chưa hoàn tất; việc dừng và tiếp tục làm mất đồng bộ timer của các nhiệm vụ.
Một nhóm game thủ dùng tay cầm chơi chung với người dùng chuột ở chế độ đối kháng; kết quả thử nghiệm khó tách ảnh hưởng của mức kỹ năng khỏi phương thức điều khiển.
Trong sảnh chờ trực tuyến, người chơi cuối cùng chưa tải xong level nhưng host đã bắt đầu đếm ngược; nhân vật người đó xuất hiện muộn và bỏ lỡ giai đoạn đầu trận.
Game tăng số người chơi tối đa từ bốn lên tám nhưng vẫn gửi toàn bộ trạng thái mỗi người cho mọi máy khách mỗi frame; băng thông và CPU máy chủ tăng mạnh vào giờ cao điểm.
Trong game chơi mạng trên điện thoại, máy khách mất kết nối khi ứng dụng xuống nền rồi quay lại; hệ thống không phân biệt tạm ngừng ứng dụng, rời trận và ngắt mạng bất ngờ.
Khi máy chủ quyết định kết quả và máy khách chỉ hiển thị, độ trễ vẫn làm tương tác của người chơi có cảm giác nặng; nhóm thử nghiệm cần phân tích điểm nào có thể phản hồi ngay tại local.
Trong game chơi cùng màn hình, hai người dùng cùng một camera; khi nhân vật ở xa nhau, camera zoom quá rộng khiến mục tiêu nhỏ khó thấy trên màn hình điện thoại.
Một bản game 3D giữ được 120 FPS trong màn chơi trống nhưng giảm mạnh khi thêm nhiều kẻ địch; nhóm chỉ theo dõi FPS trung bình mà chưa phân biệt chi phí CPU logic và GPU render.
Trò chơi có frame time 16 ms trung bình nhưng cứ vài giây xuất hiện một frame 120 ms; người chơi cảm nhận khựng hình dù chỉ số FPS bình quân cả phút vẫn cao.
Trong bản game mobile, thiết bị chạy tốt hai phút đầu rồi sụt FPS dần khi nóng lên; benchmark ngắn ở phòng mát không phản ánh hành vi thermal throttling khi chơi lâu.
Game tải toàn bộ texture và âm thanh của năm cấp độ ngay khi mở, khiến màn khởi động kéo dài hơn một phút và thiết bị RAM thấp bị hệ điều hành đóng ứng dụng.
Khi người chơi đi sang khu vực mới, hệ thống tải asset đồng bộ trên main thread và gây dừng hình vài trăm mili giây; vùng tải xảy ra ngay lúc người chơi chiến đấu.
Game liên tục tạo và hủy hàng trăm viên đạn mỗi giây; biểu đồ profiling cho thấy các đợt garbage collection trùng với lúc số projectile tăng cao.
Một scene có nhiều NPC dùng cùng model và vật liệu nhưng số draw call vẫn rất lớn; nhóm phát triển chưa kiểm tra khả năng batching, instancing và trường hợp vật liệu phá batching.
Trên một máy có GPU yếu nhưng CPU mạnh, việc giảm số lượng AI không cải thiện FPS; kết quả profiler cho thấy thời gian GPU vẫn chiếm phần lớn thời gian khung hình.
Một trò chơi xuất bản cho PC và điện thoại dùng cùng mức chất lượng bóng đổ, độ phân giải và hiệu ứng; điện thoại thường vượt giới hạn bộ nhớ đồ họa ở cảnh nhiều ánh sáng.
Trong màn chơi có rất nhiều đối tượng nhỏ ngoài khung nhìn, hệ thống vẫn cập nhật animation và vật lý cho mọi đối tượng ở khoảng cách xa, tạo tải CPU không cần thiết.
Trò chơi sử dụng hiệu ứng blur và transparency lớp phủ khi mở inventory; chỉ trên một nhóm điện thoại, mở inventory làm GPU tăng tải gấp đôi và UI bị trễ.
Game có thời gian tải level dài dù tổng asset không quá lớn; nhóm chưa tách chi phí đọc file, giải nén, dựng đối tượng scene và biên dịch shader lần đầu.
Ở bản phát hành PC, một shader hiếm chỉ biên dịch khi người chơi gặp boss cuối, khiến game khựng đúng thời điểm boss xuất hiện; kiểm thử trước đó không đi tới boss.
Nhóm tối ưu bằng cách giảm độ phân giải render nhưng UI văn bản cũng trở nên nhòe; pipeline chưa tách tỷ lệ phân giải thế giới 3D khỏi lớp giao diện cần sắc nét.
Trong game thế giới mở, số đối tượng đã unload khỏi scene vẫn giữ tài nguyên âm thanh và listener; bộ nhớ tăng qua mỗi lần di chuyển nhanh giữa khu vực.
Trò chơi có bản lưu được viết ngay khi nhân vật di chuyển qua checkpoint, nhưng nếu người chơi thoát ứng dụng đúng lúc ghi dữ liệu thì lần khởi động sau không mở được save.
Một bản game cập nhật thay đổi cấu trúc nhiệm vụ đã lưu; những người chơi có save từ phiên bản trước bị kẹt vì mã nhiệm vụ cũ không còn trong bản phát hành mới.
Game hỗ trợ nhiều ngôn ngữ nhưng giao diện chỉ được kiểm tra với tiếng Anh; khi đổi sang tiếng Đức hoặc tiếng Việt, dòng hướng dẫn tràn khỏi hộp thoại và che nút xác nhận.
Trong trò chơi có phụ đề, hiệu ứng tiếng động quan trọng không có mô tả tương ứng nên người chơi không nghe được âm thanh bỏ lỡ cảnh báo về mối nguy tới gần.
Một game cho phép đổi độ tương phản và kích thước chữ trong menu nhưng những thay đổi này không áp dụng cho các thông báo hiện trong lúc chiến đấu.
Trên máy chơi game có hệ thống tài khoản và lưu dữ liệu riêng, bản thử nghiệm vẫn ghi save vào đường dẫn cục bộ cố định; khi đổi người dùng, tiến độ của hai tài khoản bị lẫn.
Nhóm phát hành game trên hai kiến trúc CPU khác nhau; một thư viện native chạy được ở bản desktop x64 nhưng build mobile ARM không khởi động dù tài nguyên art giống nhau.
Một công cụ tự động kiểm thử gameplay chạy ở tốc độ frame không đổi và mọi bài kiểm tra đều đạt, nhưng chơi thật với frame rate biến thiên gây lỗi va chạm và thứ tự sự kiện.
Trong buổi thử nghiệm cân bằng game, hai nhóm chơi phiên bản luật khác nhau nhưng một nhóm có nhiều người đã thử game trước; bảng phản hồi mức độ khó chưa kiểm soát kinh nghiệm đầu vào.
Nhà phát triển đo tỷ lệ qua màn chỉ từ những người đã hoàn thành phần hướng dẫn, trong khi nhiều người thoát ở phần hướng dẫn; kết luận về độ dễ tiếp cận của nguyên mẫu bị thiếu nhóm quan trọng.
Một đợt chỉnh vũ khí làm tỷ lệ thắng của nhân vật A tăng, nhưng đồng thời giao diện ngắm và bản đồ cũng được thay đổi; nhóm chưa phân biệt tác động riêng từng thay đổi đến trải nghiệm.
Trong buổi review game multiplayer, lỗi mất gói làm người chơi báo trận đấu không công bằng; nhóm đang tranh luận điều chỉnh sát thương dù chưa kiểm tra đồng bộ vị trí và thời điểm xác nhận hit.
Nhóm phát triển cần cắt phạm vi bản prototype để kịp thử nghiệm vòng chơi cốt lõi; backlog hiện chứa nhiều vật phẩm trang trí, hiệu ứng giao diện và biến thể màn chưa được gắn mục tiêu kiểm chứng.
Trước bản build cuối, nhóm kiểm thử thấy trò chơi đạt FPS mục tiêu trên máy mạnh nhưng khựng ở thiết bị thấp cấp; tiêu chí nghiệm thu chưa thống nhất mức frame time, thời gian tải và nhiệt độ thiết bị.
Trong game phiêu lưu có chơi đơn và co-op, hệ thống lưu checkpoint theo máy chủ nhưng hiển thị tiến độ theo từng người; khi một người rời nhóm, nhiệm vụ mới mở không khớp quyền truy cập của họ.
