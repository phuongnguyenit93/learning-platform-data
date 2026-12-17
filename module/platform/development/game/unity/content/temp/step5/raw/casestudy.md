Nhóm phát triển thêm scene màn chơi mới nhưng bản build Android vẫn quay về màn hình chính khi bấm Chơi; trong Editor scene tải được, nên cần kiểm tra danh sách scene được đóng gói và luồng chuyển scene.
Trò chơi tải scene giao diện và scene thế giới theo chế độ cộng thêm, nhưng mỗi scene đều chứa bộ quản lý âm thanh riêng; khi chuyển cấp độ, nhạc nền phát chồng và đối tượng quản lý bị tạo trùng.
Một nhân vật trong scene chiến đấu tham chiếu trực tiếp tới đối tượng UI ở scene menu; khi menu được dỡ khỏi bộ nhớ, thao tác cập nhật thanh máu phát sinh lỗi thiếu tham chiếu cần được xử lý.
Trò chơi có scene khởi động để nạp cấu hình và dịch vụ, nhưng người thiết kế thường chạy thẳng scene màn chơi trong Editor; các đối tượng phụ thuộc chưa có khiến kết quả chạy thử khác với bản phát hành.
Người chơi quay lại menu rồi vào màn chơi lần thứ hai, làm số bộ điều khiển tồn tại liên tục tăng; nhóm cần kiểm tra đối tượng được giữ qua chuyển scene và thời điểm hủy những bản sao không cần thiết.
Scene ngoại cảnh và scene hang động được tải nối tiếp nhưng ánh sáng, âm thanh môi trường và thiết lập hậu xử lý từ scene trước vẫn ảnh hưởng scene sau; nhóm cần xác định ranh giới quản lý trạng thái scene.
Việc chuyển từ menu sang bản đồ lớn gây đứng hình vài giây trên điện thoại, trong khi bản Editor tải nhanh; nhóm cần đo phần thời gian đọc tài nguyên, khởi tạo đối tượng và cách hiển thị màn hình chờ.
Một màn chơi dùng tải scene cộng thêm để chia khu vực rộng, nhưng bộ nhớ vẫn tăng khi người chơi di chuyển qua nhiều vùng; nhóm cần theo dõi việc dỡ scene và các tham chiếu giữ tài nguyên còn sống.
Nhà thiết kế sửa màu và Collider của một đối tượng trong scene nhưng quên áp thay đổi vào prefab gốc, khiến các đối tượng được sinh trong trận dùng cấu hình cũ; nhóm cần rà override và nguồn prefab.
Prefab kẻ địch có nhiều biến thể theo độ khó, nhưng chỉnh sửa tốc độ ở prefab cha làm một số biến thể mất cân bằng; nhóm cần phân tích thứ tự kế thừa thuộc tính và các override đã thiết lập.
Một prefab chứa mô hình nhân vật và vũ khí lồng nhau, người làm nội dung thay prefab vũ khí nhưng các scene cũ vẫn hiển thị mẫu cũ; cần kiểm tra quan hệ prefab lồng và giá trị ghi đè trong instance.
Sau khi thay tên hoặc cấu trúc script C#, một số prefab hiện Missing Script trên máy khác trong nhóm; đội phát triển cần kiểm tra tham chiếu component, tệp metadata và lịch sử thay đổi dự án.
Prefab đạn được tạo hàng trăm lần mỗi giây rồi hủy ngay, tạo đỉnh cấp phát và giật khung hình; nhóm cần so sánh chi phí tạo hủy với phương án tái sử dụng đối tượng khi bắn liên tục.
Nhân vật được sinh từ prefab dưới một đối tượng cha có tỉ lệ co giãn khác 1, làm Collider và mô hình biến dạng; nhóm cần kiểm tra transform cục bộ, transform thế giới và chuỗi cha con.
Đội thiết kế đổi điểm gốc của sprite nhân vật khiến vị trí chân trên nền bị lệch dù transform vẫn như trước; người học cần đối chiếu pivot sprite, Collider và phép tính vị trí xuất hiện.
Một danh sách vật phẩm sử dụng ScriptableObject để chia sẻ dữ liệu cấu hình, nhưng khi chơi thử trong Editor giá trị tài nguyên bị thay đổi giữa các lần chạy; nhóm cần tách dữ liệu cấu hình khỏi trạng thái tạm thời.
Một component cần tham chiếu Camera nhưng trường được gán trong Inspector lại rỗng sau khi chuyển prefab sang dự án khác; nhóm cần thiết kế cơ chế xác nhận phụ thuộc và báo lỗi cấu hình rõ ràng.
Hai MonoBehaviour cùng thiết lập trạng thái nhân vật trong Awake và Start, dẫn tới thứ tự khởi tạo khác nhau giữa scene thử và scene chính; nhóm cần xác định hợp đồng khởi tạo giữa các component.
Component giao diện đăng ký nhận sự kiện khi được bật nhưng không hủy đăng ký lúc ẩn, khiến một lần nhấn nút kích hoạt nhiều lần sau khi mở menu liên tục; nhóm cần rà vòng đời đăng ký sự kiện.
Chương trình cộng vận tốc trực tiếp vào vị trí trong Update mà không xét thời gian khung hình; nhân vật chạy nhanh hơn trên màn hình 120 Hz so với điện thoại 30 Hz cần được đo và sửa.
Nhân vật dùng Rigidbody nhưng lực điều khiển được tính thất thường theo khung hình đồ họa, gây độ nhảy không đều khi FPS giảm; nhóm cần phân biệt bước vật lý cố định với cập nhật hình ảnh.
Game xử lý nút nhảy chỉ trong FixedUpdate nên đôi lúc bỏ qua thao tác chạm rất ngắn, dù màn hình phản hồi bình thường; nhóm cần thiết kế cách ghi nhận input và áp lực nhảy vào chu kỳ vật lý.
Một coroutine tiếp tục cập nhật UI sau khi panel đã bị đóng và tạo lỗi tham chiếu trong lần chuyển scene; nhóm cần quản lý vòng đời công việc bất đồng bộ và điều kiện hủy khi đối tượng ngừng hoạt động.
Kẻ địch bị hủy khi chết nhưng sự kiện gây sát thương từ bộ đếm thời gian vẫn gọi tới component cũ; nhóm cần rà các callback đã đăng ký, tham chiếu tồn tại và thứ tự giải phóng đối tượng.
Trong trận có 200 kẻ địch, hàm Update của mỗi đối tượng tìm người chơi và tính đường đi mọi khung hình; CPU tăng mạnh nên cần xác định phép tính nào thực sự cần cập nhật thường xuyên.
Nhân vật có trạng thái Đi, Tấn công và Choáng, nhưng nhiều component độc lập đều chỉnh tốc độ và animation gây xung đột; nhóm cần thiết kế ranh giới trạng thái để điều kiện chuyển rõ ràng.
Một script tạo chuỗi thông báo và danh sách tạm trong mỗi khung hình; sau vài phút, trò chơi xuất hiện các đỉnh GC rõ rệt trên thiết bị, cần tìm nguồn cấp phát lặp và đo tác động khi tối ưu.
Hệ thống lưu điểm dùng một biến static để chia sẻ giữa scene nhưng giá trị giữ từ lần chơi trước khi người dùng bắt đầu ván mới; nhóm cần xác định thời điểm đặt lại trạng thái và phạm vi dữ liệu phiên.
Nhân vật có Rigidbody 3D nhưng được dịch chuyển bằng cách thay đổi transform mỗi khung hình, khiến va chạm với tường bị xuyên bất thường; nhóm cần chọn cơ chế di chuyển tương thích với vật lý.
Đạn tốc độ cao đôi khi đi xuyên Collider của kẻ địch, đặc biệt khi FPS không ổn định; đội phát triển cần kiểm tra bước mô phỏng và chế độ phát hiện va chạm cho vật thể chuyển động nhanh.
Một vùng kích hoạt được cấu hình Collider dạng Trigger nhưng sự kiện đi vào không được gọi trên bo kiểm thử; nhóm cần rà component vật lý cần thiết và cách các đối tượng tương tác trong scene.
Nhân vật 2D dùng Rigidbody2D nhưng vùng cổng kết thúc lại được tạo bằng Collider 3D nên không phát hiện chạm; nhóm cần xác định hai hệ vật lý riêng và chuẩn hóa component cho màn chơi.
Kẻ địch va chạm với các vật trang trí không có ý nghĩa gameplay làm CPU vật lý tăng; nhóm cần thiết lập lớp tương tác và ma trận va chạm để chỉ giữ những cặp cần kiểm tra.
Nhân vật bị trượt khi đứng trên dốc dù người chơi không nhập lệnh, còn tăng hệ số ma sát lại làm điều khiển kém tự nhiên; nhóm cần thử nghiệm vật liệu vật lý và cách xác định trạng thái đứng đất.
Người chơi di chuyển trên bệ chuyển động nhưng bị bỏ lại khi bệ tăng tốc; nhóm cần phân tích tương tác giữa Rigidbody, chuyển động bệ và cách cập nhật vị trí không phá va chạm.
Camera theo nhân vật rung nhẹ trên thiết bị có FPS thấp dù vị trí vật lý mượt trong Editor; nhóm cần đánh giá thời điểm cập nhật camera và nội suy chuyển động Rigidbody.
Ở màn chơi nhiều vật thể, số bước mô phỏng vật lý tăng mạnh khi khung hình kéo dài; nhóm cần đo chi phí Fixed Timestep và tác động điều chỉnh độ chính xác lên khả năng chơi.
Một raycast dùng để chọn vật phẩm đi xuyên vùng UI che màn hình, khiến người chơi nhấn nút nhưng vẫn chọn vật thể phía sau; nhóm cần phối hợp kiểm tra tương tác UI với truy vấn trong thế giới 3D.
Đối tượng NPC đi theo NavMesh trên máy phát triển nhưng đứng yên sau khi thay đổi bố cục scene; nhóm cần kiểm tra vùng di chuyển được tạo, vật cản và quy trình cập nhật dữ liệu điều hướng.
Trò chơi có bản đồ rất lớn và nhân vật đi xa gốc tọa độ thì các vật thể bắt đầu rung dù FPS ổn định; nhóm cần kiểm tra giới hạn độ chính xác số thực trong biến đổi vị trí thế giới.
Điều khiển nhân vật hoạt động bằng bàn phím nhưng không nhận cảm ứng trên điện thoại, trong khi giao diện vẫn bắt sự kiện chạm; nhóm cần rà ánh xạ hành động giữa thiết bị và đường xử lý input.
Trên điện thoại, nút điều khiển ảo đôi lúc kích hoạt cả hành động bắn vào thế giới vì sự kiện UI và input gameplay cùng xử lý; nhóm cần xác định quyền ưu tiên và vùng bắt sự kiện.
Giao diện dùng kích thước cố định nên nút xác nhận bị cắt trên màn hình có tỉ lệ dài, dù hiển thị đúng trong Game View; nhóm cần kiểm tra hệ thống Canvas, anchor và tỉ lệ tham chiếu.
Trên thiết bị có tai thỏ và thanh điều hướng, nút tạm dừng nằm dưới vùng không thao tác được; nhóm cần xác định vùng an toàn hiển thị và cách kiểm thử trên các tỉ lệ màn hình.
Menu trang bị sinh một nút cho từng vật phẩm trong kho lớn, làm mở menu bị đứng hình và sử dụng nhiều bộ nhớ; nhóm cần phân tích chi phí khởi tạo UI và cách chỉ hiển thị các phần tử cần thiết.
Đồng hồ đếm ngược ngừng khi tạm dừng trò chơi bằng timeScale, nhưng hiệu ứng menu vẫn cần chuyển động; nhóm cần phân biệt thời gian mô phỏng gameplay và thời gian cập nhật giao diện.
Giao diện có nhiều chuỗi tiếng Việt với dấu, nhưng bản build hiển thị ô vuông ở một số thiết bị dù Editor đúng; nhóm cần kiểm tra font asset, phạm vi ký tự và dữ liệu đóng gói.
Animation chuyển từ Chạy sang Tấn công quá chậm khiến đòn đánh phản hồi trễ so với input; nhóm cần đối chiếu điều kiện chuyển trạng thái, transition duration và các mốc hiệu ứng.
Mô hình nhân vật dùng root motion trong animation đồng thời script điều khiển transform nên vị trí bị nhân đôi; nhóm cần chọn nguồn điều khiển chuyển động và đồng bộ với hệ vật lý.
Animator của một prefab nhân vật có nhiều tham số điều kiện chồng nhau, khiến nhân vật kẹt giữa các trạng thái sau khi bị choáng; nhóm cần kiểm tra thứ tự và điều kiện thoát của transition.
Bộ animation lấy từ một mô hình khác bị lệch khớp tay trên nhân vật mới dù các clip chạy đủ thời lượng; đội nội dung cần đối chiếu rig, avatar và cấu hình chuyển động giữa hai mô hình.
Cảnh 2D dùng nhiều sprite trong một atlas nhưng bản build có viền lạ giữa các khung animation khi thu phóng; nhóm cần kiểm tra lọc ảnh, padding và cấu hình nhập sprite.
Vật liệu của nhiều mô hình chuyển hồng sau khi đổi pipeline dựng hình, dù mesh và texture vẫn đầy đủ; nhóm cần rà sự tương thích shader, material và cấu hình pipeline của bản build.
Cảnh đêm có quá nhiều nguồn sáng đổ bóng thời gian thực, khiến GPU trên điện thoại quá tải nhưng CPU còn dư; nhóm cần so các lựa chọn chiếu sáng, bóng đổ và ngân sách hiệu năng.
Mỗi kẻ địch vô tình có một bản sao material riêng dù bề ngoài giống nhau, làm tăng số lượt vẽ trong cảnh; nhóm cần kiểm tra thay đổi thuộc tính vật liệu và khả năng gộp lệnh vẽ.
Màn chơi chứa nhiều mô hình 3D độ chi tiết cao cả ở xa camera nên GPU vẫn nặng ở góc nhìn rộng; nhóm cần phân tích LOD, culling và khoảng cách hữu ích của đối tượng.
Trong một hành lang khuất tầm nhìn, rất nhiều vật thể phía sau tường vẫn tiêu tốn thời gian dựng hình; nhóm cần kiểm tra điều kiện áp dụng occlusion culling và loại vật thể phù hợp.
Texture 4K cho vật thể nhỏ làm bộ nhớ đồ họa tăng mạnh trên máy cấu hình thấp, dù hình ảnh khó phân biệt; nhóm cần so kích thước, mipmap và nén texture theo nền tảng.
Game giật nhẹ ở lần đầu xuất hiện hiệu ứng phép thuật mới nhưng những lần sau chạy mượt; nhóm cần tách chi phí tải tài nguyên, biên dịch shader và khởi tạo hiệu ứng tại runtime.
Một hiệu ứng hạt đẹp trong Editor nhưng che kín màn hình điện thoại và giảm FPS mạnh, dù số hạt không quá lớn; nhóm cần phân tích overdraw và mức độ phủ pixel của hiệu ứng.
Âm thanh bước chân và tiếng vũ khí đều ở mức lớn nên lấn át lời thoại, trong khi mỗi nguồn riêng lẻ không bị méo; nhóm cần thiết kế nhóm Audio Mixer và cân bằng mức âm theo ngữ cảnh.
Âm thanh va chạm phát rất to cả khi nhân vật đứng xa nguồn phát trong thế giới 3D; nhóm cần kiểm tra không gian phát, khoảng cách suy giảm âm lượng và vị trí người nghe.
Khi tải scene mới, nhạc nền bị ngắt đột ngột hoặc phát thành hai bản song song; nhóm cần phối hợp vòng đời bộ phát âm và chuyển tiếp âm thanh qua nhiều scene.
Game phát cùng lúc hàng chục âm ngắn khi nhiều kẻ địch bị trúng đòn, gây méo và tăng tải CPU trên điện thoại; nhóm cần đánh giá số nguồn âm đồng thời và chính sách ưu tiên hiệu ứng.
Âm thanh hiệu ứng quan trọng xuất hiện chậm rõ rệt sau cú chạm trên một thiết bị Android phổ biến; nhóm cần đo độ trễ đầu vào–âm thanh và kiểm tra cấu hình phát lại trên thiết bị đích.
Từng màn chơi tải riêng bản sao của các texture dùng chung nên chuyển scene nhiều lần khiến RAM tăng; nhóm cần kiểm tra phụ thuộc tài nguyên, tái sử dụng và thời điểm giải phóng tham chiếu.
Nhóm sử dụng địa chỉ tài nguyên để tải prefab khi vào màn chơi, nhưng một asset phụ bị thay phiên bản và bản build có texture thiếu; nhóm cần rà gói phụ thuộc, phiên bản và kiểm thử tải thực tế.
Menu cho phép thay trang phục bằng prefab tải động nhưng không giải phóng tài nguyên không còn dùng, khiến bộ nhớ tăng sau nhiều lượt thử; nhóm cần theo dõi instance và tài nguyên tham chiếu.
Một bộ tài nguyên tải đồng bộ ngay lúc người chơi mở kho đồ, làm khung hình đứng trong khi mạng và lưu trữ chậm; nhóm cần đánh giá thao tác tải bất đồng bộ và trạng thái chờ giao diện.
Kho asset tăng dung lượng vì nhiều mô hình có bản sao texture giống nhau ở các thư mục khác, khiến kích thước bản cài tăng; nhóm cần kiểm kê tài nguyên trùng và phụ thuộc lúc đóng gói.
Sau khi chuyển nhánh Git, một số scene và prefab mất liên kết với texture dù file hình vẫn còn, vì tệp metadata bị thiếu; nhóm cần kiểm tra sự nhất quán tham chiếu asset giữa máy thành viên.
Trò chơi lưu dữ liệu tiến trình và cấu hình người chơi trong một tệp, nhưng sau khi cập nhật bản mới cấu trúc dữ liệu thay đổi khiến lượt chơi cũ không tải được; nhóm cần kiểm thử khả năng tương thích lưu trữ.
Khi chơi một giờ trên điện thoại tầm trung, FPS giảm dần dù khi mở game luôn ổn định, còn thiết bị nóng rõ rệt; nhóm cần đo CPU, GPU, bộ nhớ và hiện tượng giảm xung do nhiệt theo thời gian.
Trong Editor, game ổn định ở 120 FPS nhưng trên máy Android chỉ đạt 28 FPS ở khu vực đông NPC; nhóm cần thu profiler và frame timing trực tiếp từ thiết bị để tìm nút nghẽn phù hợp.
Profiler cho thấy CPU mất nhiều thời gian xử lý logic nhưng GPU còn rảnh, trong khi nhóm đang giảm độ phân giải texture; cần xác định vì sao thay đổi đồ họa không giải quyết nguyên nhân chính.
Một phân cảnh có GPU frame time cao khi bật bóng đổ, nhưng báo cáo chỉ dùng FPS tổng thể; nhóm cần đo riêng thời gian CPU/GPU và tác động từng hiệu ứng khi thử cấu hình chất lượng.
Frame time trên thiết bị có đỉnh ngắn 150 ms khi nhiều đạn được bắn cùng lúc, dù FPS bình quân đạt mục tiêu; nhóm cần phân tích phân bố khung hình và nguồn tạo các đỉnh giật.
Ứng dụng vượt hạn mức RAM và bị hệ điều hành đóng khi người chơi liên tục đổi trang phục, nhưng bộ nhớ managed heap không tăng tương ứng; nhóm cần kiểm tra texture, native memory và tham chiếu asset.
Game được thiết kế cho 60 FPS nhưng trên một thiết bị màn hình 120 Hz chạy lúc 60, lúc 30 khung hình và input không đều; nhóm cần rà target frame rate, đồng bộ hiển thị và thời gian mô phỏng.
Trong bản build IL2CPP có tối ưu loại bỏ mã không dùng, tính năng tải dữ liệu phản chiếu kiểu thất bại dù Editor chạy đúng; nhóm cần kiểm tra phụ thuộc được phát hiện tại build và log trên thiết bị.
Bản build iOS chạy cảnh ngang nhưng màn hình khởi động có lúc xoay dọc và UI vỡ trên thiết bị thật; nhóm cần kiểm tra cấu hình hướng màn hình, tỉ lệ và thứ tự khởi tạo giao diện.
Ứng dụng Android chạy bình thường trong Editor nhưng không đọc được tệp cấu hình trên máy khi tên tệp khác chữ hoa/chữ thường; nhóm cần rà đường dẫn tài nguyên và sự khác nhau của hệ tệp nền tảng.
Trò chơi bị từ chối khi thử nghiệm phát hành vì yêu cầu quyền thiết bị không tương ứng với tính năng đang dùng; nhóm cần rà thiết lập bản build, plugin bên thứ ba và khai báo quyền trên nền tảng.
Nhóm phát hành build mới đã kiểm thử logic nhưng quên kiểm tra scene đầu, âm thanh và tải tài nguyên khi cài sạch; người phụ trách cần thiết kế bộ smoke test trên bản cài từ kênh phát hành.
Thiết bị người dùng ghi nhận crash chỉ trên một nhóm GPU, còn đội nội bộ không tái hiện được; nhóm cần thu phiên bản build, mẫu thiết bị, log và điều kiện scene để khoanh vùng lỗi phát hành.
Nhóm đã giảm kích thước asset và thấy gói cài đặt nhỏ hơn 20%, nhưng màn chơi vẫn tải chậm trên thiết bị; nhóm cần phân biệt kích thước file tải về với thời gian giải nén, khởi tạo và đưa tài nguyên vào bộ nhớ.