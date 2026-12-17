Một nhóm sáu người bắt đầu dự án phiêu lưu 3D bằng Unreal Engine nhưng Blueprint nhân vật chính đang chứa cả UI, lưu game và điều khiển AI; hãy đề xuất ranh giới trách nhiệm giữa Actor, Component và các lớp Gameplay Framework để dễ mở rộng.
Một nguyên mẫu chiến đấu viết hoàn toàn bằng Blueprint bắt đầu khó bảo trì khi có nhiều kiểu vũ khí và quy tắc sát thương; hãy xác định phần logic nên giữ ở Blueprint và phần có thể chuyển sang C++ kèm tiêu chí quyết định.
Hai cấp nhân vật kế thừa cùng một Blueprint cha nhưng cần bộ kỹ năng khác nhau khiến biểu đồ sự kiện chứa nhiều nhánh điều kiện; hãy thiết kế phương án tái sử dụng Component, Interface hoặc dữ liệu cấu hình.
Một game có menu chính, màn chọn nhân vật và bản đồ chiến đấu; dữ liệu người chơi chọn phải tồn tại qua lần chuyển map nhưng không lưu vào file; hãy chọn lớp quản lý vòng đời phù hợp và giải thích kiểm thử.
Trong game mạng, bộ luật thắng thua được đặt trong GameMode nhưng máy khách không hiển thị trạng thái trận; hãy phân tích trách nhiệm GameMode, GameState và cách gửi dữ liệu cần quan sát cho client.
Một game nhiều người chơi muốn hiển thị tên, điểm và đội của từng người sau khi Pawn bị tiêu diệt và hồi sinh; hãy xác định nơi lưu trạng thái người chơi và cách liên kết với Pawn mới.
Một nhân vật có thể đổi từ điều khiển trực tiếp sang điều khiển bằng AI trong cùng màn; hãy xây dựng luồng sở hữu Pawn và chuyển Controller mà không làm mất trạng thái nhân vật.
Một Actor bẫy có khả năng gây sát thương, phát âm thanh và hiện hiệu ứng khi kích hoạt ở nhiều bản đồ; hãy tách thành các Component hoặc thành phần cấu hình để tái sử dụng và kiểm thử độc lập.
Một Actor tạo Component động ở runtime nhưng sau khi load map lại mất phần thiết lập collision; hãy xác định các bước tạo, đăng ký và khởi tạo Component cần kiểm tra.
Một Blueprint chạy logic khởi tạo trong Construction Script nên khi chỉnh chi tiết Actor ở Editor, hàng trăm vật thể được tạo lại và Editor chậm; hãy đề xuất phân chia công việc thiết kế và khởi tạo runtime.
Một Actor phát sự kiện tại BeginPlay nhưng Component phụ thuộc chưa nhận được cấu hình từ bên ngoài; hãy thiết kế thứ tự gán dữ liệu và khởi tạo để tránh lệ thuộc ngẫu nhiên vào thứ tự Actor.
Một khu vực địch sinh ra liên tục khiến Actor đã Destroy vẫn còn các delegate callback gọi đến đối tượng không hợp lệ; hãy xác định cách quản lý binding, hủy đăng ký và tham chiếu an toàn.
Một trò chơi có hàng nghìn đối tượng trang trí nhưng Blueprint cha tham chiếu trực tiếp tới nhiều Texture và Animation nặng; hãy phân tích phụ thuộc asset và thiết kế tải tài nguyên theo nhu cầu.
Một hệ thống vật phẩm có hai Blueprint tham chiếu vòng nhau dẫn tới thời gian mở Editor và thời gian tải màn tăng; hãy đề xuất cách phá vòng tham chiếu bằng dữ liệu hoặc tham chiếu mềm.
Một nhóm phát triển sửa file C++ nền tảng rồi dựa vào hot reload để cập nhật Blueprint, sau đó thấy thuộc tính phản chiếu bị nhân đôi; hãy thiết kế quy trình build và mở Editor an toàn khi đổi cấu trúc lớp.
Một game có nhiều chế độ chơi cùng dùng một bản đồ nhưng luật respawn và điểm thắng khác nhau; hãy thiết kế cấu trúc lớp luật chơi và cơ chế chọn chế độ bằng cấu hình.
Một dự án cần chia mã gameplay, công cụ Editor và tích hợp thiết bị thành các module độc lập; hãy tổ chức module và dependency để bản Shipping không kéo theo chức năng Editor.
Một tính năng tùy chọn chỉ dùng cho một dòng máy console nhưng hiện được gọi trực tiếp từ gameplay chung; hãy thiết kế lớp trừu tượng và điều kiện build để giữ khả năng đóng gói nhiều nền tảng.
Một nhân vật nhặt vật phẩm khi bấm nút tương tác nhưng người chơi dùng bàn phím, tay cầm và thiết bị cầm tay; hãy thiết kế Input Mapping Context và quy tắc kích hoạt hành động nhất quán.
Một game mở màn hình menu chồng lên lúc điều khiển nhân vật, khiến phím xác nhận vừa kích hoạt nút UI vừa tấn công; hãy xác định cách chuyển ngữ cảnh input, focus và khóa hành động gameplay.
Một trò chơi cho phép người chơi đổi phím điều khiển nhưng tổ hợp mới xung đột với thao tác mở bản đồ; hãy thiết kế quy trình kiểm tra xung đột, lưu cấu hình và phản hồi người dùng.
Một cơ chế lướt có hai kiểu kích hoạt nhấn ngắn và giữ nút, nhưng người chơi liên tục kích hoạt sai; hãy phân tích cách thiết lập trigger, thời gian đệm và tín hiệu phản hồi để giảm lỗi.
Một nhân vật có thể tấn công, né và dùng vật phẩm trong cùng khung hình, gây ghi đè Animation Montage; hãy thiết kế quy tắc ưu tiên hành động, trạng thái và cửa sổ hủy động tác.
Một game hành động cho phép nhảy lần hai chỉ khi nhân vật còn trên không và chưa dùng lượt; hãy đề xuất nơi lưu trạng thái và các kiểm thử cho va chạm, tiếp đất và thay đổi Controller.
Camera đi theo nhân vật qua hành lang hẹp và xuyên vào tường làm mất tầm nhìn; hãy xây dựng giải pháp Spring Arm, collision camera và cách kiểm tra ở các hình học đặc biệt.
Một nhân vật chạy trên bề mặt dốc nhưng thường xuyên bị hất khỏi bậc thang nhỏ; hãy xác định thông số Character Movement, collision capsule và cách cô lập nguyên nhân.
Một game góc nhìn từ trên xuống dùng Actor thường để di chuyển nhân vật nhưng cần gia tốc, lực kéo và va chạm mượt; hãy so sánh phương án tự làm chuyển động với dùng hệ thống Character Movement.
Một hệ thống đạn dùng overlap để phát hiện mục tiêu nhưng đôi khi bỏ qua Actor có mesh phụ và nhiều vùng hitbox; hãy thiết kế cấu hình collision channel, response và kiểm tra sự kiện.
Một đòn đánh cận chiến dùng sweep trace theo chuyển động vũ khí nhưng khi tốc độ cao vẫn xuyên qua kẻ địch; hãy xây dựng phép kiểm tra từ vị trí khung trước và khung hiện tại để giảm bỏ sót.
Một cánh cửa chỉ mở khi người chơi mang thẻ, nhưng nhiều Blueprint kiểm tra trực tiếp loại nhân vật cụ thể; hãy thiết kế hợp đồng tương tác bằng Interface để giảm phụ thuộc.
Một Actor nhấn công tắc gửi tín hiệu cho nhiều đèn và cửa trong màn, nhưng một đèn bị xóa khi đang chơi gây lỗi callback; hãy tổ chức cơ chế đăng ký sự kiện và hủy đăng ký an toàn.
Một game sinh hàng trăm viên đạn và hiệu ứng va chạm trong một giây dẫn đến nhiều lần cấp phát Actor; hãy đánh giá dùng object pooling và các điều kiện reset trạng thái trước khi tái sử dụng.
Một Blueprint vật phẩm thực hiện Event Tick dù chỉ cần cập nhật khi thay trạng thái sở hữu; hãy thiết kế lại thành event hoặc timer và đặt tiêu chí kiểm chứng mức giảm chi phí CPU.
Một hệ thống lưu nhiệm vụ giữ tham chiếu UObject đến các Actor đã biến mất sau khi chuyển map; hãy xây dựng chiến lược lưu định danh và quản lý vòng đời tham chiếu.
Một game cho phép tải lại checkpoint nhưng các Actor đã bị phá hủy không trở về trạng thái ban đầu; hãy xác định dữ liệu snapshot, thứ tự phục hồi và kiểm tra trạng thái sau load.
Một game nhập vai lưu SaveGame nhưng phiên bản mới đổi cấu trúc dữ liệu nhiệm vụ, làm file cũ không đọc đúng; hãy thiết kế versioning, chuyển đổi dữ liệu và trường hợp phục hồi lỗi.
Một đội thiết kế dùng Data Table cho cân bằng vũ khí nhưng giá trị đã được thay khi phát hành khiến bản save cũ gây mất vật phẩm; hãy phân biệt dữ liệu cấu hình, trạng thái runtime và dữ liệu lưu bền.
Một bản đồ thế giới mở có hàng nghìn Actor đặt thủ công khiến thời gian mở Editor và lần đầu tải map quá dài; hãy đánh giá World Partition và nguyên tắc chia vùng stream.
Một nhiệm vụ cốt truyện cần giữ một khu vực đang hoạt động dù người chơi đi xa; hãy thiết kế cách điều khiển streaming và điều kiện giữ cell để tránh tắt Actor giữa nhiệm vụ.
Một màn chơi có nhiều tập cảnh vật theo mùa và cần đổi chúng tại runtime mà không tải lại toàn bộ map; hãy cân nhắc Data Layers và quản lý trạng thái Actor khi chuyển cảnh.
Một thành phố trong game chứa dãy nhà lặp lại nhưng draw call tăng mạnh khi camera nhìn xa; hãy thiết kế sử dụng instancing và HLOD kèm tiêu chí kiểm tra hình ảnh ở từng khoảng cách.
Một môi trường có hàng triệu tam giác tĩnh và GPU quá tải khi xoay camera, dù nhiều mesh hỗ trợ Nanite; hãy xác định cách đo nguyên nhân thực tế và giới hạn của việc chỉ bật Nanite.
Một bản đồ dùng chiếu sáng động tạo không khí ban đêm nhưng một dòng thiết bị có GPU yếu không đạt khung hình mục tiêu; hãy đề xuất các mức chất lượng ánh sáng và cách đánh giá trải nghiệm từng mức.
Một cảnh có ánh sáng toàn cục động bị nhấp nháy khi vật thể chuyển động nhanh; hãy xây dựng kế hoạch chẩn đoán Lumen, vật liệu, thay đổi camera và thiết lập chất lượng.
Một khu rừng rộng cần biến thiên cây cối giữa các bản chơi nhưng vẫn cho phép tái hiện lỗi chính xác; hãy thiết kế quy trình tạo cảnh thủ tục với seed ổn định và cách ghi cấu hình.
Một địa hình Landscape có nhiều lớp vật liệu và cỏ dày gây tụt FPS khi đi vào khu vực mới; hãy xác định các phép đo cho shader, streaming texture, foliage và số lượng đối tượng.
Một đội level design sửa cùng bản đồ lớn dẫn tới xung đột file nhị phân khi merge; hãy đề xuất cấu trúc lưu Actor và quy trình cộng tác phù hợp Unreal Editor.
Một bản đồ có cửa đóng nhưng AI vẫn tìm đường xuyên qua vị trí cũ sau khi cửa đổi trạng thái; hãy thiết kế cơ chế cập nhật NavMesh hoặc vùng chặn đường động.
Một nhân vật AI cần vượt qua khoảng trống bằng động tác nhảy được thiết kế riêng, nhưng NavMesh chỉ mô tả mặt đất; hãy cân nhắc liên kết điều hướng đặc biệt và kiểm tra chuyển động qua rìa.
Một trò chơi sinh địch trong phòng nhỏ nhưng nhiều địch bị kẹt ở lối đi hẹp; hãy phân tích đường đi, bán kính agent, tránh va chạm và bố cục level.
Một map có nhiều vật thể phá hủy khi chiến đấu nhưng collider của vật thể đã hủy vẫn chặn đạn; hãy xây dựng bộ kiểm tra chuyển trạng thái collision và cập nhật điều hướng.
Một NPC tuần tra bị mắc kẹt giữa hai trạng thái truy đuổi và tuần tra khi mất dấu người chơi; hãy tổ chức Blackboard, Behavior Tree và điều kiện chuyển trạng thái để truy vết.
Một AI bắt đầu truy đuổi khi nghe tiếng động qua tường dù khoảng cách hợp lệ, nhưng thiết kế yêu cầu khác biệt giữa nghe và nhìn; hãy kiểm tra cấu hình AI Perception và bộ lọc kích thích.
Một nhân vật AI cần chọn chỗ nấp cân bằng giữa khoảng cách đến kẻ địch, góc che chắn và đường rút; hãy thiết kế tiêu chí chấm điểm vị trí và dữ liệu cần đo trong môi trường.
Một đám đông NPC chạy cùng một Behavior Tree mỗi khung hình gây tăng thời gian Game Thread; hãy đề xuất cập nhật theo sự kiện, phân kỳ xử lý và đo lường chi phí AI.
Một boss có ba giai đoạn và cần đổi hành vi khi lượng máu qua ngưỡng, nhưng sự kiện có thể đến hai lần trong cùng khung; hãy thiết kế máy trạng thái và cơ chế chống chuyển pha trùng.
Một hệ thống đối thoại làm AI dừng di chuyển rồi không trở lại tuần tra khi đoạn thoại kết thúc bất thường; hãy thiết kế hành động khôi phục và kiểm tra việc hủy nhiệm vụ.
Một NPC đồng hành phải tương tác với cánh cửa mà người chơi vừa mở, nhưng đường đi được tính từ trước; hãy xây dựng chiến lược cập nhật mục tiêu và trạng thái điều hướng.
Một bản đồ nhiều tầng khiến NPC chọn điểm đích gần trên trục ngang nhưng khác tầng và không tới được; hãy kiểm tra phép chọn điểm đích theo đường NavMesh và tầng không gian.
Một dự án sử dụng Animation Blueprint chung cho nhiều nhân vật nhưng hai Skeleton có cấu trúc xương khác nhau; hãy xây dựng quy trình retarget và kiểm tra tư thế ở các động tác biên.
Một nhân vật chuyển từ đi bộ sang chạy bị giật khi tốc độ vừa qua ngưỡng; hãy thiết kế Blend Space hoặc chuyển trạng thái có vùng trễ để làm mượt chuyển động.
Một Animation Blueprint đọc giá trị tốc độ từ Pawn chưa được possess và liên tục báo lỗi khi map vừa tải; hãy thiết kế truy cập tham chiếu an toàn theo vòng đời nhân vật.
Một Animation Montage tấn công phát ở nhân vật nhưng đòn thứ hai cắt ngang đòn đầu khiến sự kiện sát thương mất; hãy xác định quy tắc slot, interrupt và cửa sổ combo cần kiểm tra.
Một nhân vật dùng Animation Notify để bật hitbox, nhưng khi animation bị hủy giữa chừng thì hitbox vẫn bật; hãy thiết kế cơ chế dọn trạng thái và thử các trường hợp ngắt hành động.
Một trò chơi bắn súng cần tay nhân vật giữ súng đúng vị trí ở nhiều góc nhìn khác nhau; hãy đề xuất dùng IK và xác định các tình huống cần kiểm thử với vũ khí dài ngắn.
Một nhân vật chạy trên địa hình dốc nhưng bàn chân xuyên vào mặt đất; hãy thiết kế foot placement theo trace và kiểm tra độ ổn định ở bậc thang.
Một game cho phép chuyển vũ khí khi nhân vật đang lăn né bằng root motion, gây lệch vị trí trên mạng; hãy đánh giá nguồn điều khiển dịch chuyển và chiến lược đồng bộ.
Một boss cần quay hướng về người chơi giữa động tác lao tới nhưng animation không hỗ trợ các góc tiếp cận khác nhau; hãy đánh giá Motion Warping và giới hạn vị trí mục tiêu.
Một đội hoạt ảnh thêm nhiều Animation Layer theo loại vũ khí làm Animation Blueprint phình lớn; hãy thiết kế cơ chế tái sử dụng lớp hoạt ảnh và kiểm tra thứ tự blend.
Một nhân vật chuyển từ chạy sang ngã vật lý sau va chạm nhưng khi đứng lên bị dịch chuyển đột ngột; hãy đề xuất đồng bộ transform giữa skeletal mesh và capsule trong pha khôi phục.
Một game yêu cầu tay nhân vật bám vào tay nắm trong cutscene rồi trở về điều khiển bình thường; hãy thiết kế chuyển pha animation, IK và quyền điều khiển của người chơi.
Một cảnh có 50 NPC biểu diễn hoạt ảnh phức tạp ngoài tầm nhìn và tốn nhiều CPU; hãy thiết kế tối ưu cập nhật hoạt ảnh theo khoảng cách và kiểm tra nguy cơ giật khi xuất hiện.
Một trò chơi nhịp điệu cần đồng bộ Animation Notify với âm thanh nhưng phát hiện độ lệch giữa máy yếu và máy mạnh; hãy thiết kế mốc thời gian chuẩn và quy trình đo độ lệch.
Một cổng dịch chuyển dùng Niagara tạo hiệu ứng liên tục nhưng GPU bị quá tải khi cùng lúc xuất hiện 30 cổng; hãy xác định hệ thống emitter gây tốn chi phí và phương án scalability.
Một vụ nổ Niagara sử dụng GPU particle nhưng gameplay cần xác định đối tượng trúng sát thương; hãy thiết kế ranh giới giữa mô phỏng hiệu ứng hình ảnh và truy vấn va chạm gameplay.
Một hiệu ứng Niagara bám theo đầu súng nhưng khi Actor bị Destroy, vệt khói biến mất trước khi hoàn tất; hãy thiết kế vòng đời và cách tách hiệu ứng khỏi Actor nguồn.
Một đám bụi Niagara chỉ xuất hiện khi nhìn từ vài góc camera và biến mất ở góc khác; hãy kiểm tra bounds, culling và điểm đặt emitter để xác định nguyên nhân.
Một hệ thống hiệu ứng phép thuật cần thay màu và cường độ theo cấp kỹ năng mà không nhân bản hàng chục asset; hãy thiết kế tham số runtime và nơi truyền dữ liệu vào Niagara.
Một màn chiến đấu bắn nhiều đạn sinh particle hệ thống mới cho mỗi lần va chạm gây spike CPU; hãy đánh giá pooling và mức giới hạn hiệu ứng hoạt động đồng thời.
Một hệ thống mưa Niagara cần chỉ hiển thị quanh người chơi nhưng không gây hiệu ứng đột ngột khi camera xoay; hãy thiết kế vùng phát, culling và xử lý chuyển cảnh.
Một vệt lửa Niagara có nhiều particle sống lâu nhưng tốc độ phát không giới hạn khi người chơi giữ nút; hãy xác định quy tắc cap, thời gian sống và cách kiểm tra ngân sách GPU.
Một hiệu ứng khói dùng vật liệu trong suốt bao phủ diện tích lớn màn hình khiến GPU chậm; hãy phân biệt chi phí simulation với chi phí overdraw và giải pháp tương ứng.
Một trận boss cần Niagara, ánh sáng động và âm thanh cùng phát đúng lúc nhận sát thương; hãy thiết kế sự kiện kích hoạt đồng bộ và cách tránh kích hoạt hai lần.
Một hiệu ứng va chạm hiển thị khác nhau khi bắn vào kim loại, gỗ và nước nhưng Blueprint đạn chứa quá nhiều nhánh; hãy tổ chức dữ liệu surface type và ánh xạ hiệu ứng phù hợp.
Một build chất lượng thấp giảm số hạt Niagara nhưng người chơi không còn nhận ra đòn nguy hiểm; hãy thiết kế các cấp hiệu ứng giữ tín hiệu gameplay quan trọng.
Một mini-map UMG đọc vị trí của 50 Actor qua binding mỗi frame và khiến Game Thread tăng thời gian; hãy chuyển luồng cập nhật UI sang sự kiện hoặc chu kỳ phù hợp.
Một HUD hiển thị máu tức thời nhưng thanh máu bị cập nhật hai lần từ dự đoán client và trạng thái server; hãy thiết kế mô hình dữ liệu hiển thị và cách xử lý điều chỉnh.
Một menu trên màn hình lớn dùng được chuột nhưng không thể điều hướng bằng tay cầm vì mất focus khi popup mở; hãy thiết kế trạng thái focus và kiểm tra mọi đường điều hướng.
Một trò chơi có nhiều ngôn ngữ, chuỗi UI được ghép trực tiếp từ ký tự trong Blueprint và mất khả năng bản địa hóa; hãy thiết kế cách quản lý nội dung Text và kiểm thử bản dịch dài.
Một giao diện nhiệm vụ cần hỗ trợ phụ đề, hiển thị biểu tượng tương phản cao và tránh báo trạng thái chỉ bằng màu; hãy xác định tiêu chí tiếp cận và cách kiểm chứng trên nhiều màn hình.
Một game có hội thoại kéo dài trong khi người chơi đang chiến đấu và âm thanh hành động che mất tiếng nói; hãy thiết kế ưu tiên âm lượng, phụ đề và ngữ cảnh phát audio.
Một cảnh nhiều tiếng bước chân bị phát lặp khi nhân vật chuyển nhanh giữa animation chạy và trượt; hãy thiết kế sự kiện âm thanh theo trạng thái, bề mặt và điều kiện chống nhân đôi.
Một game mở pause menu nhưng tiếng môi trường vẫn phát và timer nhiệm vụ tiếp tục chạy; hãy phân biệt hệ thống cần dừng, cần tiếp tục và cách kiểm thử khi trở lại gameplay.
Một dự án chơi đơn muốn thêm coop hai người; sát thương và nhặt vật phẩm đang chỉ chạy trên client; hãy xác định ranh giới server authority và các hành động cần xác nhận qua mạng.
Một quả đạn bắn từ client thấy trúng mục tiêu nhưng server không đồng ý vì độ trễ lớn; hãy thiết kế cách kết hợp phản hồi tức thì, kiểm tra va chạm phía server và đồng bộ kết quả.
Một vật phẩm được đặt trong Level chỉ xuất hiện ở máy chủ dù hai client đều tải cùng bản đồ; hãy kiểm tra điều kiện spawn, replication và phạm vi liên quan mạng.
Một nhân vật có biến máu replicated nhưng UI client không nhận ra lần thay đổi đầu tiên lúc possess; hãy thiết kế luồng khởi tạo hiển thị và xử lý sự kiện giá trị thay đổi.
Một trò chơi cần gửi tín hiệu phát Niagara vụ nổ cho client nhưng không muốn replicate toàn bộ particle; hãy xác định dữ liệu gameplay tối thiểu cần truyền và nơi dựng hiệu ứng cục bộ.
Một cửa được mở ở server nhưng client ở xa không nhận trạng thái khi quay lại khu vực; hãy phân tích điều kiện relevancy, dormancy và cách đồng bộ trạng thái bền.
Một trận nhiều người chơi gửi RPC mỗi frame cho vị trí của 200 vật thể trang trí làm nghẽn băng thông; hãy đề xuất phân loại dữ liệu cần đồng bộ và tần suất phù hợp.
Một hệ thống lobby có PlayerState tồn tại qua thay đổi map nhưng thông tin chọn đội đôi lúc mất sau seamless travel; hãy xác định điểm chuyển vòng đời và phép kiểm tra cần thiết.
Một người chơi ngắt kết nối giữa lúc đang giữ vật phẩm nhiệm vụ khiến vật phẩm không thể nhặt lại; hãy thiết kế xử lý quyền sở hữu và khôi phục trạng thái khi client rời trận.
Một trò chơi có thể chạy dedicated server nhưng build server lỗi vì mã gameplay vô tình phụ thuộc Widget và asset chỉ có trên client; hãy thiết kế ranh giới module và quy tắc build.
Một nhóm phát triển triển khai cơ chế di chuyển client prediction nhưng nhiều lần sửa vị trí mạnh khi đổi tốc độ trong vùng nước; hãy thiết kế kiểm thử độ trễ, mất gói và quy tắc đồng bộ chuyển động.
Một phiên multiplayer có hiện tượng người chơi nhìn thấy hai bản sao cùng một AI sau khi người giữ host rời trận; hãy xác định nguyên nhân spawn theo quyền hạn và xử lý kết thúc phiên.
Một map thử nghiệm chạy ổn trong Editor nhưng bỗng crash khi đóng gói vì tham chiếu tới Blueprint chỉ tồn tại trong thư mục Editor; hãy kiểm tra cooking, dependency và asset cần đưa vào build.
Một dự án mở được từ máy lập trình chính nhưng máy build CI không tìm thấy plugin chỉ cài cục bộ; hãy thiết kế kiểm soát plugin, phiên bản engine và phụ thuộc để build tái lập.
Một game có asset chứa đường dẫn cứng tới nội dung đã đổi tên, chạy trong Editor vẫn được nhưng package thiếu tài nguyên; hãy xây dựng quy trình sửa redirector và kiểm tra asset reference.
Một bản đóng gói Shipping không tải được nội dung sinh qua Soft Object Reference vì asset chưa được cook; hãy xác định quy tắc khai báo asset cần đóng gói và thử nghiệm trong build thật.
Một bản release PC lớn hơn giới hạn tải xuống do các texture và audio thử nghiệm chưa được loại; hãy thiết kế báo cáo kích thước package, truy vết asset và ưu tiên tối ưu.
Một game phải phát hành trên PC và thiết bị cầm tay, cùng một hiệu ứng ánh sáng làm máy cầm tay tụt FPS; hãy thiết kế bảng ngân sách và mức scalability theo nền tảng đích.
Một khu vực game bị giật một lần đầu khi xuất hiện hiệu ứng vật liệu mới rồi mượt ở các lần sau; hãy thiết kế chẩn đoán shader hoặc pipeline compilation hitch và kế hoạch đo lại.
Một đội thấy FPS giảm sau bản vá nhưng chưa biết game bị nghẽn Game Thread, Render Thread hay GPU; hãy xây dựng kế hoạch dùng Unreal Insights và công cụ profiling để phân rã thời gian khung.
Một bản đồ có FPS trung bình cao nhưng p99 frame time rất xấu khi người chơi bước qua ranh giới khu vực; hãy thiết kế đo frame-time spike, asset streaming và tải nền.
Một mức giảm FPS chỉ xảy ra sau 40 phút chơi khi người chơi mở menu nhiều lần; hãy thiết kế kiểm tra tăng bộ nhớ, tham chiếu giữ UObject và vòng đời Widget.
Một trận chiến có 120 Actor đều dùng Tick để kiểm tra khoảng cách đến người chơi; hãy đề xuất chuyển sang event, timer hoặc quản lý theo vùng và đặt tiêu chí đo mức giảm chi phí.
Một cảnh đêm có hàng trăm nguồn sáng động và vật liệu đắt khiến GPU quá tải; hãy xác định chiến lược đo draw call, light cost và shader complexity trước khi chỉnh chất lượng.
Một map dùng nhiều Skeletal Mesh cùng loại với animation gần giống nhau nhưng chi phí CPU cao; hãy đánh giá giải pháp chia sẻ cập nhật hoạt ảnh và điều kiện kiểm thử sự khác biệt hình ảnh.
Một game thấy số draw call lớn vì hàng nghìn mesh nhỏ lặp lại dù số tam giác không cao; hãy thiết kế thử nghiệm instancing, culling và xác định ảnh hưởng tới CPU/GPU.
Một cảnh hành động có hiệu ứng Niagara phức tạp, vật liệu trong suốt và âm thanh dày nhưng chỉ tụt hiệu năng khi camera gần vụ nổ; hãy thiết kế phép đo để phân biệt các nguồn nghẽn.
Một đội kiểm thử phát hiện người chơi rơi xuyên sàn khi streaming map, nhưng lỗi không tái hiện trên máy cấu hình cao; hãy xây dựng kịch bản mô phỏng tải chậm và kiểm tra collision readiness.
Một thay đổi Blueprint cửa làm vài bản đồ không còn mở được cửa, dù kiểm thử thủ công trên map mẫu vẫn đạt; hãy thiết kế Functional Test hoặc quy trình kiểm thử hồi quy cho các map phụ thuộc.
Một dự án có 300 asset cần kiểm tra tên, đường dẫn và kích thước texture trước release; hãy đề xuất automation trong Editor và cách tách kiểm tra nội dung với kiểm tra gameplay.
Một game thỉnh thoảng crash khi chuyển map từ menu nhưng stack trace chỉ ra đối tượng đã bị hủy; hãy thiết kế thu thập crash dump, callstack và bước tái hiện có kiểm soát.
Một đội muốn đo hiệu năng trên thiết bị đích nhưng hiện chỉ dùng Play In Editor trên máy mạnh; hãy lập kế hoạch profile bản Development và Shipping thực tế kèm tiêu chí đạt.
Một thay đổi nội dung sau ngày đóng băng release buộc cập nhật asset trong package lớn; hãy xác định cách quản lý phiên bản build, manifest nội dung và thử quy trình vá.
Một game có hai bản build cùng số phiên bản nhưng dữ liệu save sinh ra khác nhau, khiến QA không biết lỗi thuộc build nào; hãy thiết kế metadata release và kiểm tra tính tái lập.
Một dự án sắp phát hành nhưng đội chưa thử trường hợp mất mạng, mất focus, tạm dừng ứng dụng và khởi động lại trên thiết bị đích; hãy lập ma trận kiểm thử tối thiểu và điều kiện chặn phát hành.
Một trò chơi đã đạt 60 FPS trong màn thử nhỏ nhưng bản đồ cuối có mật độ AI, Niagara và vật thể phá hủy cao hơn nhiều; hãy thiết kế bài kiểm thử tải xấu nhất và quyết định giảm phạm vi nội dung.
Một game phát hành bản vá sửa gameplay nhưng client cũ còn có thể kết nối server mới gây lệch trạng thái; hãy đề xuất cách kiểm tra tương thích phiên bản mạng và kế hoạch chuyển đổi phiên chơi.
Một nhóm chuẩn bị bàn giao trò chơi Unreal Engine cho đơn vị phát hành, nhưng quy trình build và cook chỉ tồn tại trên máy một lập trình viên; hãy lập danh sách thông tin dự án, cấu hình CI và bằng chứng đóng gói cần bàn giao.
