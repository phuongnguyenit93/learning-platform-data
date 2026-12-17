Trong game 2D, khi FPS thay đổi từ 30 lên 120, cách cập nhật chuyển động nào giữ tốc độ nhân vật ổn định?
A. Cộng một lượng vị trí cố định ở mọi khung hình
B. Nhân vận tốc với delta time trong bước mô phỏng
C. Nhân vận tốc với số FPS đo ở khung trước
D. Tăng tốc theo số lần gọi hàm vẽ trong mỗi giây
Đáp án đúng: B

Game có vật lý và hình ảnh chạy với nhịp khác nhau; tại sao nên dùng fixed timestep cho mô phỏng va chạm?
A. Giữ số lệnh vẽ không đổi dù cảnh nhiều vật thể
B. Giữ âm thanh phát ở tốc độ cố định trên mọi máy
C. Giữ thiết bị hiển thị chính xác cùng một mức FPS
D. Giữ bước vật lý cố định qua các khung render
Đáp án đúng: D

Một khung hình bị giật dài 300 ms; tác dụng chính của việc giới hạn số bước mô phỏng bù là gì?
A. Ngăn một khung phải xử lý quá nhiều bước vật lý
B. Bảo đảm mô phỏng luôn theo kịp mọi khoảng trễ
C. Loại bỏ hoàn toàn va chạm xuyên ở vật thể nhanh
D. Giữ nguyên FPS trên các GPU có cấu hình khác nhau
Đáp án đúng: A

Khi render 120 FPS còn physics 60 Hz, giải pháp nào giúp hình chuyển động mượt giữa hai trạng thái vật lý?
A. Tăng nhịp mô phỏng vật lý gấp đôi trên màn 120 Hz
B. Giữ nguyên vị trí đã tính cho mọi frame render
C. Dự đoán va chạm mới từ mỗi lần vẽ đối tượng
D. Nội suy vị trí hiển thị giữa hai bước physics
Đáp án đúng: D

Khi game tạm dừng, cách cập nhật nào tránh nhân vật di chuyển nhưng menu vẫn nhận thao tác?
A. Dừng toàn bộ xử lý input và cả khung hình
B. Tiếp tục mô phỏng rồi hoàn nguyên vị trí
C. Tạm dừng đồng hồ mô phỏng, vẫn cập nhật UI
D. Đặt mọi vận tốc bằng không vĩnh viễn sau pause
Đáp án đúng: C

Để hỗ trợ keyboard và gamepad cùng tính năng đổi phím, game nên tổ chức input như thế nào?
A. Liên kết phím cứng trực tiếp trong logic nhảy
B. Ánh xạ nút sang hành động Move và Jump
C. Đọc mã nút thiết bị ở từng phép tính vận tốc
D. Lưu duy nhất trạng thái tay cầm trong nhân vật
Đáp án đúng: B

Người chơi bấm nhảy ngay trước khi chạm đất; cơ chế nào giữ thao tác dễ chịu nhưng không cho nhảy vô hạn?
A. Bỏ lệnh nhảy nếu nhân vật vẫn còn đang trên không
B. Giữ nút nhảy liên tục cho đến khi người chơi thả
C. Cho nhảy lại ngay ở mỗi lần có khung hình render
D. Đệm lệnh nhảy ngắn hạn rồi xét lúc chạm đất
Đáp án đúng: D

Một nút được đọc ở render nhiều lần nhưng logic fixed update ít lần hơn; tránh xử lý một nhấn nút hai lần bằng cách nào?
A. Xử lý cùng một sự kiện ở mọi lần đọc trạng thái nút
B. Chốt cạnh nhấn rồi tiêu thụ một lần trong tick
C. Chỉ cho phép nút bấm khi tốc độ render đúng 60 FPS
D. Tăng độ dài bước vật lý theo số nút bấm trong khung
Đáp án đúng: B

Đội muốn kiểm chứng nguyên mẫu có hấp dẫn không; cách thử vòng lặp chơi cốt lõi nào phù hợp?
A. Cho chơi thử chuỗi mục tiêu, hành động và phản hồi
B. Đầu tư hoàn thiện mọi chi tiết đồ họa trước khi thử
C. Thêm nhiều cấp độ mà không đo vòng chơi cơ bản
D. Chỉ hỏi người chơi đánh giá phong cách nhạc nền
Đáp án đúng: A

Khi game có trạng thái menu, chơi, thắng và thua, cách tổ chức nào hạn chế cập nhật sai ngữ cảnh?
A. Đặt toàn bộ logic menu vào bước xử lý vật lý
B. Cho phép mọi trạng thái chạy cập nhật đồng thời
C. Quản lý chuyển cảnh bằng máy trạng thái
D. Đọc input rồi chỉ so tên màn hình ở mỗi khung
Đáp án đúng: C

Nhiều đối tượng có khả năng nhận sát thương nhưng di chuyển khác nhau; cách tái sử dụng nào linh hoạt?
A. Tạo class con riêng cho mọi tổ hợp hành vi
B. Sao chép logic sát thương sang từng loại đối tượng
C. Ghép component hành vi thay vì cây kế thừa sâu
D. Dồn toàn bộ hành vi vào một class Player duy nhất
Đáp án đúng: C

Game có hàng nghìn đối tượng có thể va chạm; broad phase nên làm gì trước narrow phase?
A. Tính phản lực chính xác cho mọi cặp đối tượng
B. Kiểm tra pixel của mọi sprite trên toàn bản đồ
C. Đặt lại vận tốc mọi đối tượng trước mỗi khung
D. Lọc cặp vùng bao có thể chạm trước kiểm tra chi tiết
Đáp án đúng: D

Đạn đi nhanh xuyên qua tường mỏng giữa hai bước vật lý; phép kiểm tra nào xử lý hiện tượng tunneling?
A. Giảm số bước vật lý để tiết kiệm CPU khi đạn nhanh
B. Chỉ kiểm tra collider ở đầu mỗi bước mô phỏng
C. Tăng vận tốc đạn rồi hạ số lần phát hiện va chạm
D. Kiểm tra đường đạn đi qua giữa hai bước vật lý
Đáp án đúng: D

Vì sao lực, vận tốc và giải va chạm nên chạy ở nhịp physics ổn định thay vì mỗi lần render?
A. Giữ bước thời gian tích phân nhất quán
B. Tăng số lượng tam giác mà GPU vẽ trong mỗi khung
C. Đồng bộ trực tiếp âm thanh theo tần số màn hình
D. Bảo đảm mọi collider luôn là hình chữ nhật trục
Đáp án đúng: A

Nhân vật đôi khi nhảy giữa không trung do kiểm tra chạm đất sai; cần kiểm chứng cách nào?
A. Đọc vị trí sprite trước khi áp texture hoạt ảnh
B. Raycast hoặc tiếp xúc có hướng theo mặt đất
C. Đổi màu chân nhân vật ngay lúc nhấn nút nhảy
D. Dựa vào giá trị trục ngang từ tay cầm điều khiển
Đáp án đúng: B

Nhân vật chạy trên dốc đôi khi lơ lửng do va chạm hộp trục; cách xử lý nào phù hợp?
A. Khóa tọa độ Y của nhân vật trong toàn bộ cảnh
B. Đổi nhịp render cố định lên gấp hai lần hiện tại
C. Xác định pháp tuyến tiếp xúc và xử lý theo dốc
D. Giảm collider thành một điểm để bỏ qua mặt dốc
Đáp án đúng: C

Animation chạy phải đổi sang idle khi nhân vật ngừng thực sự; nguồn tín hiệu nào đáng tin hơn phím đang nhấn?
A. Vị trí màn hình của nút điều khiển hiện tại
B. Tên texture được tải gần nhất của nhân vật
C. Trạng thái vận tốc từ mô phỏng nhân vật
D. Giá trị FPS ở thời điểm khung hình vừa kết thúc
Đáp án đúng: C

Vì sao HUD máu nên bám góc màn hình còn NPC bám tọa độ thế giới khi camera di chuyển?
A. Cả hai đều dùng tọa độ tuyệt đối của cùng camera
B. NPC luôn cần được vẽ trước HUD trong mọi scene
C. HUD chỉ cập nhật khi có thao tác tải lại bản đồ
D. HUD theo tọa độ screen, NPC theo tọa độ world
Đáp án đúng: D

Khi hỗ trợ màn hình 16:9 và 21:9, làm gì để HUD không che nội dung và vẫn bấm được?
A. Thiết kế anchor, safe area và quy tắc co giãn UI
B. Cố định vị trí pixel cho mọi độ phân giải
C. Phóng to toàn bộ cảnh theo trục ngang trên mọi máy
D. Tắt tương tác với HUD ở màn hình rộng hơn
Đáp án đúng: A

Game 2D có nhiều sprite nhỏ dùng chung vật liệu; cách tối ưu draw call nào hợp lý?
A. Tách từng sprite thành một draw call độc lập
B. Đổi shader cho mỗi sprite trong cùng một lớp
C. Tạo texture mới cho từng frame hoạt ảnh
D. Dùng sprite atlas và batching theo vật liệu
Đáp án đúng: D

Trong cảnh có nhiều sprite trong suốt chồng nhau, lỗi hiển thị thường đến từ nguyên nhân nào?
A. Thứ tự vẽ và cấu hình alpha blending
B. Chọn mipmap cho các texture hoàn toàn opaque
C. Tắt batching cho các sprite không trong suốt
D. Đổi thứ tự đọc input trước khi camera cập nhật
Đáp án đúng: A

Hiệu ứng khói chiếm nhiều diện tích màn hình làm GPU chậm dù số hạt không lớn; nguyên nhân nào cần đo?
A. Chi phí cập nhật collider của những hạt không va chạm
B. Thời gian tính đường đi của kẻ địch ngoài màn hình
C. Overdraw và pixel fill-rate của hạt trong suốt
D. Số lần cấp phát đối tượng UI ở màn hình tạm dừng
Đáp án đúng: C

Khi chuyển animation từ chạy sang tấn công, nguyên tắc nào tránh cắt sai hành động quan trọng?
A. Luôn đổi clip ngay khi nhận một nút bấm mới
B. Giữ cùng một frame mở đầu cho mọi animation
C. Chuyển clip theo điều kiện và vùng cho phép ngắt
D. Chờ hết clip kể cả khi nhân vật đã bị hạ gục
Đáp án đúng: C

Âm thanh bắn súng phát liên tục dù người chơi chỉ bấm một lần; cần gắn phát âm thanh vào đâu?
A. Sự kiện bắn được chấp nhận trong logic game
B. Hàm vẽ mỗi frame khi nút còn ở trạng thái nhấn
C. Timer nhạc nền chạy liên tục theo nhịp khung hình
D. Sự kiện tải sprite khi mở màn chơi mới
Đáp án đúng: A

Khi thoại nhân vật bắt đầu, nhạc nền cần giảm âm lượng rồi phục hồi; kỹ thuật mixer nào phù hợp?
A. Nâng âm lượng mọi nguồn âm thanh cùng lúc
B. Đổi pitch nhạc nền theo vận tốc nhân vật
C. Tắt vĩnh viễn toàn bộ SFX khi có lời thoại
D. Audio ducking cho bus nhạc khi bus thoại phát
Đáp án đúng: D

Âm thanh bước chân NPC xa người chơi cần nhỏ hơn NPC gần; thông tin nào tham gia tính âm lượng?
A. Số lượng texture đang dùng trên nhân vật NPC
B. Khoảng cách tới listener và đường cong suy giảm
C. Màu sắc vật liệu trên sàn của toàn cảnh
D. Thứ tự tạo object trong bộ nhớ khi khởi chạy
Đáp án đúng: B

Khi lưu game giữa màn, dữ liệu nào cần giữ để khôi phục tiến trình thay vì lưu tất cả trạng thái khung hình?
A. Tất cả vị trí hạt và bộ đếm render đã qua
B. Chỉ số FPS cao nhất trong màn đang chơi
C. Checkpoint, kho đồ và tiến độ nhiệm vụ
D. Địa chỉ con trỏ runtime của mọi component
Đáp án đúng: C

Muốn replay một trận mô phỏng để tìm lỗi, yếu tố nào phải nhất quán trong logic gameplay?
A. Input, hạt giống RNG và bước mô phỏng
B. Ảnh chụp màn hình sau mỗi lần nhập lệnh
C. Độ sáng màn hình của mọi thiết bị tham gia
D. Tốc độ khung hình render ở mọi máy tính
Đáp án đúng: A

Trong game phòng thủ, tháp A luôn được chọn vì rẻ và mạnh; cách thử cân bằng nào phù hợp?
A. So giá mua, sức mạnh và lựa chọn từng tháp
B. Tăng mọi loại tháp cùng phần trăm sát thương
C. Ẩn giá mua tháp để người chơi tự đoán
D. Chỉ dựa vào ý kiến của một người làm game
Đáp án đúng: A

Khi playtest chơi đơn, dữ liệu nào giúp phát hiện đoạn hướng dẫn làm người chơi mắc kẹt?
A. Số màu UI xuất hiện trong màn hình hướng dẫn
B. Tổng texture game nạp trước vào bộ nhớ
C. Dung lượng bản build của nguyên mẫu
D. Theo dõi mục tiêu hoàn tất và điểm bỏ cuộc
Đáp án đúng: D

Trong multiplayer đối kháng, kiến trúc nào hạn chế client tự sửa vị trí để gian lận?
A. Tin hoàn toàn vị trí client gửi ở mỗi khung hình
B. Server quyết định chuyển động nhân vật hợp lệ
C. Để mỗi client tự chấm điểm thắng thua riêng biệt
D. Gửi camera người chơi tới tất cả máy tham gia
Đáp án đúng: B

Khi vẽ chuyển động người chơi từ xa trong game mạng, cách nào làm mượt giữa snapshot đến chậm?
A. Vẽ ngay mọi vị trí nhận được không qua xử lý
B. Tăng tốc vật lý địa phương theo độ trễ mạng
C. Nội suy qua bộ đệm các snapshot gần nhau
D. Chờ tất cả máy cùng vẽ một khung hình
Đáp án đúng: C

Để người chơi thấy nhân vật phản hồi ngay trước khi server trả kết quả, client nên làm gì?
A. Chờ phản hồi mạng trước từng bước di chuyển
B. Dự đoán input trước rồi đối soát server
C. Chỉ vẽ hiệu ứng nhưng không cập nhật vị trí
D. Bỏ qua hoàn toàn cập nhật trạng thái từ server
Đáp án đúng: B

Khi server hiệu chỉnh vị trí làm nhân vật giật ngược, cần xử lý gì trong client reconciliation?
A. Xóa mọi input đã nhập để tránh phải hiệu chỉnh
B. Đặt lại camera về gốc tọa độ sau mỗi cập nhật
C. Phát lại input chưa ACK từ trạng thái server
D. Tăng ma sát nhân vật tùy theo giá trị ping
Đáp án đúng: C

Trong game đối kháng dùng rollback, yêu cầu nào quan trọng để tái mô phỏng cùng chuỗi input?
A. Lưu state và chạy logic xác định theo input
B. Mỗi client luôn vẽ cùng tần số khung hình
C. Mỗi client sử dụng chính xác cùng card đồ họa
D. Mọi thao tác âm thanh chạy trong thread vật lý
Đáp án đúng: A

Nếu client báo bắn trúng nhưng server có vị trí khác, nguyên tắc nào giúp kiểm chứng công bằng?
A. Luôn tin client có độ trễ mạng nhỏ nhất
B. Server xác thực hit theo trạng thái hợp lệ
C. Lấy trung bình vị trí báo từ tất cả client
D. Bỏ kiểm tra va chạm khi ping vượt ngưỡng
Đáp án đúng: B

Game chạy 60 FPS trung bình nhưng giật định kỳ; thước đo nào tốt hơn FPS trung bình?
A. Trung bình số sprite được đóng gói trong bản build
B. Phân bố frame time và các đỉnh thời gian khung
C. Tổng dung lượng texture trên ổ đĩa cài đặt game
D. Số thiết bị điều khiển được nhận diện khi mở game
Đáp án đúng: B

Khi FPS giảm ở cảnh đông vật thể, bước đầu tiên để phân biệt nút thắt CPU hay GPU là gì?
A. Dùng profiler đo thời gian CPU và GPU theo frame
B. Giảm độ phân giải màn hình trước khi xem số liệu
C. Tăng ngay giới hạn FPS của game lên mức tối đa
D. Chuyển mọi logic gameplay sang phần render đồ họa
Đáp án đúng: A

Game sinh và hủy hàng trăm viên đạn mỗi giây gây nhiều lần cấp phát và GC; nên thử giải pháp nào?
A. Tăng số lần tạo đối tượng để phân tán tải CPU
B. Dùng object pool, reset viên đạn khi tái dùng
C. Giữ tất cả viên đạn hết hạn ở nguyên trong scene
D. Gọi thu gom rác trực tiếp sau mỗi lần bắn đạn
Đáp án đúng: B

Để chạy ổn trên điện thoại cấu hình yếu và PC, kế hoạch kiểm thử nào phù hợp?
A. Chỉ thử trên PC mạnh rồi giới hạn FPS điện thoại
B. Chỉ đo dung lượng file build trước khi phát hành
C. Chỉ bật mức đồ họa cao nhất trên mọi thiết bị
D. Đo frame time và bộ nhớ trên từng cấu hình máy
Đáp án đúng: D
