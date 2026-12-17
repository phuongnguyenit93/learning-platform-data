Khi bắt đầu xây dựng trò chơi bằng Godot, bạn sẽ tổ chức scene tree và ranh giới trách nhiệm giữa các node như thế nào để một cấp độ có thể thay đổi mà không ảnh hưởng tới nhân vật?
Bạn sẽ phân biệt vai trò của node, scene và scene instance trong Godot như thế nào khi cần tái sử dụng cùng một đối tượng ở nhiều màn chơi?
Một nhân vật xuất hiện ở mười cấp độ có những hành vi giống nhau nhưng vị trí khởi tạo khác nhau, bạn sẽ tổ chức scene và dữ liệu cấu hình nhân vật như thế nào?
Khi tạo đối tượng đạn trong lúc chơi từ một PackedScene, bạn sẽ xử lý việc khởi tạo thuộc tính, thêm vào scene tree và giải phóng sau khi đối tượng hết hiệu lực ra sao?
Trong một scene có node con được thêm bằng mã lúc chạy, bạn sẽ giải thích sự khác nhau giữa parent và owner khi lưu hoặc đóng gói scene như thế nào?
Bạn sẽ mô tả thứ tự và ý nghĩa của các callback vòng đời _enter_tree, _ready và _exit_tree khi một scene được thêm hoặc gỡ khỏi scene tree ra sao?
Khi node cha cần truy cập thuộc tính mà node con chỉ khởi tạo trong _ready, bạn sẽ tránh giả định sai về thứ tự sẵn sàng của các node như thế nào?
Một script tham chiếu node con bằng @onready nhưng đường dẫn node bị đổi khi chỉnh scene, bạn sẽ phát hiện và giảm sự phụ thuộc đường dẫn cứng như thế nào?
Bạn sẽ dùng thuộc tính @export trong GDScript để cho phép người thiết kế thay đổi tốc độ hoặc sát thương từ Inspector mà không sửa mã nguồn ra sao?
Khi một scene được tạo nhiều instance với giá trị thuộc tính tùy chỉnh, bạn sẽ giữ cấu hình mặc định và các ghi đè theo từng instance như thế nào?
Bạn sẽ lựa chọn scene inheritance hay scene composition khi cần nhiều loại kẻ địch chia sẻ hình ảnh và hành vi nhưng có những thành phần riêng như thế nào?
Một nhóm đối tượng có node con được đặt tên khác nhau giữa các scene, bạn sẽ cân nhắc tên node duy nhất và các đường dẫn truy cập trong Godot ra sao?
Khi cần gửi thông báo đến tất cả đối tượng thuộc nhóm cửa có thể tương tác, bạn sẽ sử dụng node groups và quản lý vòng đời thành viên của nhóm như thế nào?
Bạn sẽ quyết định những dữ liệu nào nên nằm trong Autoload singleton thay vì scene cấp độ để tránh làm trạng thái toàn cục khó kiểm thử ra sao?
Khi đổi từ màn chơi sang màn kết quả, bạn sẽ tổ chức dữ liệu cần giữ lại và việc hủy các node cũ để tránh tham chiếu không hợp lệ như thế nào?
Một cấp độ có hàng nghìn đối tượng giống nhau, bạn sẽ kiểm tra chi phí của cấu trúc nhiều node và cân nhắc giải pháp tổ chức lại ra sao?
Bạn sẽ dùng signal để thông báo nhân vật nhận sát thương cho giao diện mà không để script nhân vật phụ thuộc trực tiếp vào cây node của HUD như thế nào?
Khi khai báo một signal có tham số kiểu dữ liệu trong GDScript, bạn sẽ thiết kế hợp đồng dữ liệu giữa nguồn phát và các bộ nhận như thế nào?
Một nút giao diện bị mở lại nhiều lần và signal được kết nối thêm mỗi lần, bạn sẽ chẩn đoán vì sao hành động được kích hoạt lặp và sửa cách kết nối ra sao?
Khi đối tượng nhận signal bị giải phóng giữa lúc thay scene, bạn sẽ kiểm tra trạng thái kết nối và quản lý vòng đời của callback như thế nào?
Bạn sẽ lựa chọn khai báo kiểu tĩnh hay kiểu linh hoạt trong GDScript đối với dữ liệu nhân vật và tín hiệu tương tác để cân bằng khả năng bảo trì như thế nào?
Một hệ thống vật phẩm lưu nhiều thuộc tính chung, bạn sẽ so sánh việc dùng Dictionary với một Resource có script và kiểu thuộc tính rõ ràng như thế nào?
Khi dự án lớn có nhiều script kế thừa và class_name, bạn sẽ tổ chức lớp cơ sở và tên lớp để tránh phụ thuộc vòng và nhầm loại đối tượng ra sao?
Khi một hàm tìm node có thể không thấy kết quả, bạn sẽ thể hiện và xử lý giá trị rỗng trong GDScript để tránh lỗi truy cập thuộc tính như thế nào?
Bạn sẽ dùng await để chờ signal kết thúc hoạt ảnh hoặc timer mà không chặn vòng lặp trò chơi, đồng thời xử lý trường hợp scene bị đóng sớm như thế nào?
Bạn sẽ phân biệt trách nhiệm của _process và _physics_process khi cập nhật UI, chuyển động và kiểm tra va chạm trong cùng một nhân vật ra sao?
Khi hai script cập nhật trạng thái ở cùng khung hình nhưng thứ tự chạy ảnh hưởng kết quả, bạn sẽ xem xét process priority và kiến trúc luồng dữ liệu thế nào?
Khi một đối tượng va chạm cần biến mất cuối frame vật lý, bạn sẽ sử dụng queue_free và xử lý các tham chiếu còn giữ tới đối tượng đó như thế nào?
Một signal va chạm khiến script muốn thay đổi cấu trúc collider ngay trong callback vật lý, bạn sẽ cân nhắc thao tác trì hoãn bằng call_deferred ra sao?
Khi trò chơi tạm dừng, bạn sẽ cấu hình process mode cho màn chơi, bảng pause và một số hiệu ứng cần tiếp tục chạy như thế nào?
Một Resource mô tả thông số vũ khí được nhiều scene dùng chung, bạn sẽ phát hiện việc sửa giá trị lúc chạy làm ảnh hưởng đồng thời đến mọi instance ra sao?
Nếu mỗi kẻ địch cần một bản dữ liệu Resource có thể thay đổi độc lập, bạn sẽ cân nhắc duplicate hoặc local-to-scene để tách trạng thái như thế nào?
Bạn sẽ so sánh preload và load khi dùng tài nguyên hiệu ứng hiếm gặp so với tài nguyên luôn cần lúc mở màn, đặc biệt về thời điểm tải và bộ nhớ ra sao?
Khi lưu thiết lập người chơi và dữ liệu tiến độ, bạn sẽ phân biệt đường dẫn res:// với user:// và xử lý khả năng ghi trên bản xuất chính thức như thế nào?
Một hình ảnh đã đổi tên hoặc di chuyển trong thư mục dự án làm scene không tải được, bạn sẽ kiểm tra tham chiếu tài nguyên, UID và quá trình import ra sao?
Khi nhiều người cùng chỉnh file scene và Resource, bạn sẽ tổ chức tài nguyên bên ngoài và quy tắc quản lý thay đổi để giảm xung đột như thế nào?
Bạn sẽ thiết lập các hành động chạy, nhảy và tương tác trong InputMap để người chơi dùng bàn phím lẫn tay cầm mà không buộc logic gắn với phím cụ thể ra sao?
Một cửa sổ hội thoại đang mở nhưng nhân vật vẫn nhận lệnh tấn công, bạn sẽ phân biệt xử lý _input và _unhandled_input để phân quyền sự kiện như thế nào?
Khi đọc hai trục điều khiển nhân vật từ tay cầm, bạn sẽ xử lý deadzone và chuẩn hóa hướng để tốc độ di chuyển chéo không bị tăng bất thường ra sao?
Một trò chơi 2D có Camera2D di chuyển và phóng to, bạn sẽ đổi tọa độ chuột từ không gian màn hình sang không gian thế giới khi chọn vật thể như thế nào?
Khi người chơi giữ một phím và hệ điều hành phát lặp sự kiện key repeat, bạn sẽ thiết kế xử lý hành động nhấn một lần khác với hành động giữ liên tục ra sao?
Bạn sẽ tổ chức đầu vào chạm trên điện thoại và đầu vào chuột trên máy tính để cùng kích hoạt hành vi tương tác mà không nhân đôi quy tắc trò chơi như thế nào?
Trong một trò chơi đi cảnh 2D, bạn sẽ chọn CharacterBody2D, RigidBody2D hay StaticBody2D cho nhân vật, thùng đẩy và nền tảng theo tiêu chí gì?
Một nhân vật CharacterBody2D bị chuyển động không ổn định khi tốc độ thay đổi theo FPS, bạn sẽ tổ chức cập nhật velocity và move_and_slide trong bước vật lý ra sao?
Bạn sẽ cấu hình collision layer và collision mask khi nhân vật cần chạm địa hình nhưng đạn chỉ phải trúng kẻ địch và một số vật cản như thế nào?
Khi cần biết người chơi đã vào vùng nhặt vật phẩm mà không muốn chặn chuyển động, bạn sẽ kết hợp Area2D, CollisionShape2D và signal nào để xử lý ra sao?
Bạn sẽ sử dụng RayCast2D để xác định có tường chắn giữa kẻ địch và người chơi, đồng thời tránh tự phát hiện collider của chính kẻ địch, như thế nào?
Một vật thể cần chịu lực và quay theo va chạm, bạn sẽ điều khiển RigidBody2D theo nguyên tắc nào để không phá vỡ việc mô phỏng vật lý?
Khi collider của nhân vật được scale bằng node cha, bạn sẽ đánh giá nguy cơ hình dạng va chạm không như mong muốn và tổ chức kích thước Collider ra sao?
Bạn sẽ dùng TileMapLayer và dữ liệu TileSet để xây dựng bản đồ 2D có hình ảnh, va chạm và vùng đi lại mà vẫn giữ khả năng chỉnh sửa cấp độ như thế nào?
Khi kẻ địch tìm đường quanh vật cản trong bản đồ 2D, bạn sẽ tổ chức NavigationRegion2D, NavigationAgent2D và cập nhật đường đi động ra sao?
Một nhân vật đứng trên nền tảng di chuyển gặp hiện tượng trượt hoặc rung, bạn sẽ kiểm tra thứ tự bước vật lý, vận tốc và thiết lập nền tảng như thế nào?
Vì sao fixed physics timestep quan trọng khi kiểm thử chuyển động và va chạm, và bạn sẽ phân biệt nó với tốc độ khung hình hiển thị ra sao?
Một viên đạn bay nhanh xuyên qua collider nhỏ ở một số thiết bị, bạn sẽ kiểm tra bước vật lý và cân nhắc kiểm tra liên tục hoặc raycast như thế nào?
Khi chuyển một nhân vật từ cảnh 2D sang môi trường 3D, bạn sẽ phân biệt Node2D, Node3D và hệ tọa độ cục bộ so với toàn cục như thế nào?
Một đối tượng 3D quay theo cha và bạn muốn nó hướng về mục tiêu trong thế giới, bạn sẽ sử dụng transform và basis để tránh nhầm giữa các hệ tọa độ ra sao?
Bạn sẽ xây dựng chuyển động nhân vật 3D theo hướng nhìn của Camera3D nhưng giữ chuyển động nằm trên mặt phẳng đất như thế nào?
Khi thiết kế nhân vật dùng CharacterBody3D, bạn sẽ xử lý trọng lực, độ dốc và phân biệt trạng thái đang đứng trên sàn với đang rơi như thế nào?
Một vật thể 3D phải chịu lực ném và tương tác với môi trường, bạn sẽ chọn RigidBody3D hay CharacterBody3D và quyết định cách điều khiển phù hợp ra sao?
Khi người chơi chọn vật thể 3D bằng chuột, bạn sẽ tạo tia từ Camera3D và kiểm tra va chạm trong physics space để xác định đối tượng được chọn như thế nào?
Một mô hình 3D hiển thị đúng nhưng va chạm không tồn tại, bạn sẽ kiểm tra MeshInstance3D, CollisionShape3D và cấu hình physics body theo trình tự nào?
Bạn sẽ tổ chức Material, Texture và Mesh để nhiều đối tượng 3D chia sẻ tài nguyên mà vẫn cho phép một đối tượng đổi màu riêng như thế nào?
Khi đèn và bóng đổ khiến FPS giảm trên thiết bị yếu, bạn sẽ đánh giá số lượng nguồn sáng, vùng bóng và chất lượng ánh sáng trong cảnh 3D ra sao?
Một bản đồ 3D có nhiều mô hình ở xa, bạn sẽ kiểm tra frustum culling, mức chi tiết hiển thị và các vật thể bị che để giảm chi phí kết xuất như thế nào?
Bạn sẽ xây dựng đường đi cho NPC trong không gian 3D bằng navigation mesh và NavigationAgent3D, đồng thời xử lý đường bị chặn tạm thời, ra sao?
Khi va chạm vật lý 3D bất thường sau khi scale node cha không đều theo ba trục, bạn sẽ kiểm tra transform và hình dạng collider thế nào?
Bạn sẽ phân biệt vai trò của Control và Node2D khi xây dựng một giao diện HUD cố định trên màn hình nhưng thế giới trò chơi có camera di chuyển ra sao?
Một bảng cài đặt cần nằm đúng vị trí trên màn hình ở nhiều độ phân giải, bạn sẽ cấu hình anchor và offset cho Control như thế nào?
Khi một menu có danh sách nút tăng giảm theo kích thước bản dịch, bạn sẽ dùng Container để bố trí và tránh chồng lấn như thế nào?
Bạn sẽ cấu hình viewport stretch và cách xử lý tỷ lệ khung hình để giao diện trò chơi 2D không bị méo hoặc cắt thông tin quan trọng như thế nào?
Khi nhiều nút dùng màu sắc và kiểu chữ nhất quán, bạn sẽ xây dựng Theme và style override theo nguyên tắc tái sử dụng nào?
Một menu phải hỗ trợ bàn phím và tay cầm, bạn sẽ thiết lập focus neighbor và trạng thái focus để người dùng điều hướng không cần chuột như thế nào?
Bạn sẽ nối tín hiệu pressed của Button tới controller giao diện rồi chuyển yêu cầu vào logic trò chơi mà không cho UI sửa trực tiếp mọi trạng thái như thế nào?
Khi HUD cần nằm trên màn hình còn nhãn máu cần đi theo đầu nhân vật, bạn sẽ chọn cấu trúc CanvasLayer, Control và node trong thế giới như thế nào?
Một popup chặn thao tác với nút phía sau nhưng vẫn cho phép trò chơi đọc một vài input toàn cục, bạn sẽ kiểm soát mouse_filter và lan truyền input ra sao?
Bạn sẽ chuẩn bị font và hệ thống dịch của Godot để văn bản giao diện dài ra ở ngôn ngữ khác mà vẫn giữ bố cục khả dụng như thế nào?
Khi hiển thị thanh máu thay đổi rất nhanh, bạn sẽ chọn tín hiệu cập nhật và chuyển động hiển thị để UI phản ánh đúng dữ liệu nhưng không giật như thế nào?
Bạn sẽ phân biệt AnimationPlayer, AnimatedSprite2D và Tween trong các tình huống hoạt ảnh có keyframe, sprite frame và chuyển tiếp thuộc tính ngắn như thế nào?
Một nhân vật cần chuyển giữa idle, run và attack với mức pha trộn khác nhau, bạn sẽ tổ chức AnimationTree và các điều kiện trạng thái như thế nào?
Khi hitbox chỉ được phép gây sát thương trong một đoạn của hoạt ảnh tấn công, bạn sẽ dùng signal hoặc dấu mốc hoạt ảnh để đồng bộ thời điểm hiệu lực như thế nào?
Một hiệu ứng UI chạy Tween trong lúc scene bị đóng, bạn sẽ kiểm tra vòng đời Tween và bảo đảm callback không tác động vào node đã giải phóng như thế nào?
Bạn sẽ tổ chức bus âm thanh cho nhạc nền, hiệu ứng và tiếng thoại để người chơi điều chỉnh riêng âm lượng mà không sửa từng AudioStreamPlayer ra sao?
Một âm thanh chỉ nghe rõ khi người chơi đứng gần vật thể 3D, bạn sẽ dùng phát âm thanh không gian và cấu hình attenuation như thế nào?
Bạn sẽ quyết định nên đặt trạng thái chuyển cảnh, hoạt ảnh và khóa input ở node nào khi một đoạn cắt cảnh tạm vô hiệu hóa điều khiển nhân vật ra sao?
Khi người chơi lưu tiến độ giữa một màn, bạn sẽ chọn dữ liệu nào là trạng thái bền vững thay vì cố tuần tự hóa nguyên vẹn mọi node đang chạy như thế nào?
Bạn sẽ thiết kế bài kiểm thử tái lập hành vi kẻ địch với hạt giống ngẫu nhiên cố định và dữ liệu đầu vào ghi nhận được ra sao?
Khi dùng @tool để script chạy trong trình biên tập, bạn sẽ phân biệt môi trường editor với lúc chơi và giảm nguy cơ sửa nhầm scene đang thiết kế như thế nào?
Bạn sẽ xây dựng EditorPlugin để bổ sung công cụ bố trí đối tượng trong Godot Editor mà không đưa logic riêng của trình biên tập vào bản game xuất ra sao?
Một công cụ editor phải hiển thị các thuộc tính riêng của Resource, bạn sẽ cân nhắc Inspector plugin hoặc giao diện chỉnh sửa tùy biến như thế nào?
Khi công cụ editor thay đổi vị trí hàng chục node, bạn sẽ tích hợp undo và redo để người thiết kế có thể hoàn tác an toàn như thế nào?
Bạn sẽ dùng EditorScript hoặc tiện ích chạy một lần để chuyển đổi dữ liệu scene cũ sang cấu trúc mới, và kiểm tra rủi ro ghi đè ra sao?
Khi mở dự án có plugin editor lỗi, bạn sẽ cô lập plugin, ghi log và duy trì khả năng mở lại dự án mà không xóa dữ liệu thiết kế như thế nào?
Một script @tool tạo node phụ trợ khi Inspector đổi giá trị và gây tạo lặp node, bạn sẽ bảo vệ thao tác bằng kiểm tra trạng thái và idempotency như thế nào?
Bạn sẽ dùng công cụ Profiler của Godot để phân tích hiệu năng và xác định một đợt tụt FPS đến từ script, bước vật lý hay render như thế nào?
Khi nhân vật 2D bị giật ở những frame có nhiều đối tượng sinh ra, bạn sẽ đo chi phí instantiate, callback và giải phóng node để tìm nút thắt ra sao?
Một game có hàng trăm collider hoạt động cùng lúc, bạn sẽ dùng các chỉ số physics và công cụ debug để xác định chi phí tính va chạm như thế nào?
Bạn sẽ theo dõi lượng bộ nhớ và vòng đời Resource khi người chơi mở đi mở lại một scene nhằm phát hiện tài nguyên còn bị giữ tham chiếu như thế nào?
Khi bản 3D có quá nhiều draw call, bạn sẽ kiểm tra số mesh, vật liệu, cách gom đối tượng và chi phí tạo bóng để lựa chọn hướng tối ưu ra sao?
Bạn sẽ đánh giá ảnh hưởng của cấu hình import và nén texture lên chất lượng hình ảnh, dung lượng game và bộ nhớ thiết bị đích như thế nào?
Khi tối ưu game cho máy cấu hình yếu, bạn sẽ lập thí nghiệm đo trước và sau với cùng cảnh, độ phân giải và điều kiện chơi để tránh kết luận sai ra sao?
Bạn sẽ chuẩn bị export preset và export templates tương thích phiên bản Godot để tạo bản chạy cho desktop hoặc di động như thế nào?
Khi cần dùng hành vi khác nhau cho Windows, Android và web, bạn sẽ tổ chức mã theo tính năng nền tảng mà không làm rối logic cốt lõi như thế nào?
Một bản xuất chạy trên máy phát triển nhưng lỗi đọc đường dẫn tài nguyên trên hệ điều hành khác, bạn sẽ kiểm tra đường dẫn, phân biệt chữ hoa và các file import như thế nào?
Bạn sẽ bảo đảm đường dẫn lưu game dùng vị trí được phép ghi trên nền tảng đích, đồng thời kiểm tra lỗi quyền truy cập khi chạy bản release, ra sao?
Khi xuất game lên web, bạn sẽ kiểm tra khả năng hỗ trợ đồ họa, input, âm thanh và giới hạn môi trường trình duyệt so với bản desktop như thế nào?
Một bản debug chạy tốt nhưng bản release mất tài nguyên hoặc thiếu tính năng plugin, bạn sẽ kiểm tra thiết lập export, tài nguyên được đóng gói và log khởi động ra sao?
Bạn sẽ tổ chức một vòng kiểm thử cuối trước khi phát hành gồm tạo game mới, tải dữ liệu cũ, đổi độ phân giải, thay thiết bị nhập và chạy qua nhiều màn như thế nào?
Khi phát hiện lỗi chỉ xuất hiện trên thiết bị thật mà không tái hiện trong mô phỏng, bạn sẽ thu thập bản build, cấu hình, log và điều kiện tái hiện để điều tra như thế nào?
