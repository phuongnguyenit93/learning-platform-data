Bạn cần dùng cùng một loại kẻ địch ở nhiều màn chơi, nhưng mỗi cá thể có trạng thái riêng; thiết kế nào phù hợp nhất?
A. Sao chép node kẻ địch vào tất cả scene màn
B. Dùng một singleton chung cho mọi kẻ địch
C. Giữ một Node2D cho mọi vị trí xuất hiện
D. Tạo scene kẻ địch và instantiate từng cá thể
Đáp án đúng: D

Một PackedScene đã được preload nhưng chưa có trong SceneTree; cần làm gì để nó xuất hiện trong màn chơi?
A. Chỉ gọi preload rồi đổi tên tệp scene
B. Gọi instantiate rồi add_child vào cây scene
C. Gọi get_node để lấy node chưa được thêm
D. Gọi duplicate trên tài nguyên PackedScene
Đáp án đúng: B

Node cha và node con cùng định nghĩa _ready; trong lần vào cây scene thông thường, thứ tự gọi nào đúng?
A. _ready của node cha diễn ra trước node con
B. _ready của node con diễn ra trước node cha
C. Cả hai _ready được gọi đồng thời mỗi frame
D. Thứ tự _ready tuân theo tên của từng node
Đáp án đúng: B

Một script muốn lấy tham chiếu con $Label khi node đã sẵn sàng; khai báo nào phù hợp với Godot 4?
A. Dùng @export var label = $Label trong script
B. Dùng static var label = $Label trong script
C. Dùng const label = $Label trong script
D. Dùng @onready var label = $Label trong script
Đáp án đúng: D

Nhà thiết kế cần chỉnh tốc độ nhân vật từ Inspector ở từng instance; nên khai báo biến GDScript theo cách nào?
A. Dùng @onready var speed: float = 250.0
B. Dùng static var speed: float = 250.0
C. Dùng const speed: float = 250.0
D. Dùng @export var speed: float = 250.0
Đáp án đúng: D

Bạn muốn lớp GDScript tùy chỉnh có tên kiểu được nhận diện ở nhiều script mà không nạp thủ công bằng đường dẫn; nên dùng gì?
A. Dùng class_name để đặt tên lớp
B. Dùng @tool để đặt tên lớp
C. Dùng @export để đặt tên lớp
D. Dùng static để đặt tên lớp
Đáp án đúng: A

Một nhân vật phát sự kiện chết và nhiều hệ thống độc lập cần phản ứng; cơ chế nào giảm phụ thuộc trực tiếp giữa chúng?
A. Gọi trực tiếp hàm của từng hệ thống khác
B. Phát signal cho các bên kết nối xử lý
C. Cho các hệ thống thăm dò biến mỗi frame
D. Chuyển mọi hệ thống thành node con nhân vật
Đáp án đúng: B

Một đoạn GDScript cần chờ timeout của timer rồi mới tiếp tục, nhưng không đóng băng game loop; nên dùng cách nào?
A. Dùng vòng while đồng bộ đủ một giây
B. Dùng sleep chặn luồng chạy trò chơi
C. Dùng _process để dừng các tác vụ khác
D. Dùng await với tín hiệu timeout của timer
Đáp án đúng: D

Một hệ thống AI cần tìm tất cả node kẻ địch có thể nhận lệnh trong cây scene; cách tổ chức nào linh hoạt hơn đường dẫn cứng?
A. Lưu sẵn đường dẫn tuyệt đối của từng địch
B. Gắn group và truy xuất node theo group
C. Chỉ duyệt node con của scene hiện tại
D. Lưu tham chiếu vào biến toàn cục cố định
Đáp án đúng: B

Điểm số cần tồn tại khi người chơi đổi giữa các scene và được nhiều màn truy cập; lựa chọn nào thường phù hợp?
A. Lưu điểm ở scene cũ sau khi scene bị xóa
B. Tạo điểm riêng trong từng scene mới mở
C. Lưu điểm số vào Autoload dùng chung giữa các scene
D. Đặt điểm trong biến cục bộ hàm _ready
Đáp án đúng: C

Hai nhân vật cùng tham chiếu một Resource chứa máu, nhưng mỗi nhân vật cần thay đổi độc lập; nên làm gì?
A. Sửa Resource gốc dùng chung cho mọi nhân vật
B. Đặt Resource ở chế độ local_to_scene
C. Đưa Resource dùng chung vào một Autoload
D. Chỉ đổi tên Resource cho từng nhân vật
Đáp án đúng: B

Bạn muốn lưu một bộ chỉ số vũ khí có thể tái sử dụng và chỉnh từ Inspector; kiểu dữ liệu nào hợp lý?
A. Tạo custom Resource với trường @export
B. Tạo Node2D ẩn để giữ mọi thông số vũ khí
C. Tạo static var trong script dùng chung
D. Tạo AnimationPlayer để giữ dữ liệu vũ khí
Đáp án đúng: A

Một trò chơi cần đổi phím nhảy trong cài đặt mà không sửa mã điều khiển; giải pháp nào phù hợp?
A. Kiểm tra keycode trực tiếp trong mỗi script
B. Sử dụng tên node như mã nhận dạng phím
C. Đọc phím tại _ready khi tải màn chơi
D. Gắn phím qua action trong InputMap
Đáp án đúng: D

Khi người chơi bấm nút UI, nhân vật không được xử lý cùng sự kiện như hành động tấn công; nên bắt sự kiện ở đâu?
A. Xử lý qua _unhandled_input sau UI
B. Xử lý qua _input trước mọi Control
C. Xử lý qua _physics_process bỏ qua GUI
D. Xử lý qua _ready khi đã tải scene
Đáp án đúng: A

Nhân vật cần xử lý va chạm theo nhịp vật lý cố định thay vì theo số frame render; hàm nào phù hợp nhất?
A. Dùng _draw cho bước cập nhật va chạm
B. Dùng _process làm bước vật lý cố định
C. Dùng _ready cho mọi lần kiểm tra va chạm
D. Dùng _physics_process cho bước chuyển động
Đáp án đúng: D

Một đối tượng di chuyển trong _process với vận tốc tính bằng pixel/giây; cách tính bước dịch chuyển nào ít phụ thuộc FPS?
A. Dịch chuyển bằng vận tốc nhân delta
B. Cộng thẳng vận tốc vào vị trí mỗi frame
C. Nhân vận tốc với FPS của màn hình
D. Cộng vận tốc khi xong hai frame liên tục
Đáp án đúng: A

Một CharacterBody2D cần di chuyển có va chạm với tường; quy trình nào phù hợp trong Godot 4?
A. Gán position thẳng và bỏ qua va chạm
B. Gọi apply_central_impulse để di chuyển
C. Gọi move_and_collide bằng node RigidBody2D
D. Gán velocity rồi gọi move_and_slide
Đáp án đúng: D

Một vùng bẫy 2D cần phát hiện khi nhân vật đi vào mà không đẩy nhân vật ra; cấu hình nào phù hợp?
A. StaticBody2D và signal body_entered
B. Area2D và signal body_entered
C. CharacterBody2D và signal body_entered
D. RigidBody2D và signal body_entered
Đáp án đúng: B

Trong va chạm Godot, collision layer và collision mask khác nhau ở điểm nào?
A. Layer chọn lớp dò, mask chỉ lớp của mình
B. Layer chỉ lớp của mình, mask chọn lớp dò
C. Layer dành cho 2D, mask dành cho 3D
D. Layer quản lý đèn, mask quản lý bóng
Đáp án đúng: B

Bạn muốn truyền xung lực tức thời vào một thùng RigidBody2D chịu mô phỏng vật lý; thao tác nào đúng hướng?
A. Gọi apply_central_impulse trên rigid body
B. Gọi move_and_slide trên rigid body
C. Gọi set_anchors_preset trên rigid body
D. Gọi get_next_path_position trên rigid body
Đáp án đúng: A

Nhân vật 3D dùng CharacterBody3D để nhảy và cần biết đang đứng trên sàn sau bước vật lý; nên dùng phép kiểm nào?
A. Dùng is_inside_tree sau move_and_slide
B. Dùng is_visible_in_tree sau move_and_slide
C. Dùng is_on_floor sau move_and_slide
D. Dùng is_class sau move_and_slide
Đáp án đúng: C

Camera súng bắn một tia dò trong không gian 3D và cần biết vật bị tia chạm; thành phần nào phù hợp?
A. Dùng Area3D và lấy danh sách overlaps
B. Dùng Camera3D và lấy vị trí chiếu ray
C. Dùng RayCast3D và lấy get_collider
D. Dùng Marker3D và lấy global_position
Đáp án đúng: C

Một NPC 2D dùng NavigationAgent2D đã gán target_position và cần theo đường dẫn; nên làm gì mỗi bước vật lý?
A. Chỉ đọc target_position để đi thẳng tới
B. Gọi queue_free mỗi khi hết đoạn đường
C. Dùng get_parent lấy hướng của scene gốc
D. Dùng get_next_path_position để định hướng
Đáp án đúng: D

Camera2D là node con của nhân vật và cần theo vị trí nhân vật khi di chuyển; cách bố trí nào đơn giản nhất?
A. Đặt Camera2D trong một Autoload tách khỏi cây
B. Cho Camera2D kế thừa transform từ node cha
C. Lưu Camera2D dưới dạng Resource thay cho node
D. Dùng TextureRect thay thế Camera2D trong thế giới
Đáp án đúng: B

Một trò chơi dùng bản đồ ô 2D và TileSet tái sử dụng, đang ở Godot 4.3 trở lên; node nào phù hợp?
A. TileMapLayer gắn với TileSet
B. Sprite2D gắn với TileSet
C. Control gắn với TileSet
D. Camera2D gắn với TileSet
Đáp án đúng: A

Menu cần đổi kích thước phù hợp các độ phân giải khác nhau; nhóm node và thuộc tính nào nên ưu tiên?
A. Node2D với position giữ nguyên theo pixel
B. Sprite2D với transform cố định trong scene
C. Control kết hợp anchors và size flags
D. RigidBody2D với scale theo mô phỏng vật lý
Đáp án đúng: C

Các nút trong danh sách menu cần tự xếp thành cột dọc khi cửa sổ đổi kích thước; cách làm nào phù hợp?
A. Cho Button làm con của HBoxContainer
B. Cho Button làm con của HFlowContainer
C. Cho Button làm con của VBoxContainer để xếp dọc
D. Cho Button làm con của HSplitContainer
Đáp án đúng: C

HUD cần đứng yên trên màn hình dù camera thế giới 2D di chuyển; tổ chức scene nào phù hợp?
A. Dùng Node2D của nhân vật cho HUD
B. Dùng TileMapLayer thế giới cho HUD
C. Dùng Sprite2D trên bản đồ cho HUD
D. Dùng CanvasLayer cho lớp HUD
Đáp án đúng: D

Khi người dùng chọn Button trong menu, bạn cần chuyển sang scene chơi; cơ chế nào nối sự kiện bấm với hàm xử lý?
A. Đọc thuộc tính visible mỗi frame
B. Dùng vị trí Button trong vòng vật lý
C. Kết nối signal pressed của Button
D. Đổi texture rồi chờ scene tự chuyển
Đáp án đúng: C

Nhân vật có hoạt ảnh chạy đã biên soạn bằng các track thuộc tính trong editor; công cụ nào phù hợp để phát hoạt ảnh đó?
A. Dùng AnimationPlayer phát clip đã tạo
B. Dùng Tween tự tái tạo các track đã lưu
C. Dùng InputMap phát các track thuộc tính
D. Dùng SceneTree tự phát các track đã lưu
Đáp án đúng: A

Nhân vật cần chuyển idle, run và attack với điều kiện và blend giữa hoạt ảnh; công cụ nào thích hợp?
A. Dùng AnimationTree với state machine
B. Dùng Sprite2D đổi texture một lần
C. Dùng AudioStreamPlayer làm state machine
D. Dùng SceneTree tự blend mọi animation
Đáp án đúng: A

Một popup cần mờ dần trong 0,3 giây theo giá trị thay đổi lúc chạy mà không tạo clip trước; giải pháp nào phù hợp?
A. Dùng AnimationPlayer mở clip cố định
B. Dùng shader cố định không truyền tham số
C. Dùng Sprite2D đổi ảnh từng bước
D. Dùng Tween để nội suy alpha
Đáp án đúng: D

Hiệu ứng âm thanh vụ nổ 2D phải giảm theo khoảng cách tới người nghe; node phát âm nào phù hợp?
A. Dùng AudioStreamPlayer không có vị trí
B. Dùng AudioStreamPlayer3D của cảnh khác
C. Dùng AudioStreamPlayer2D có vị trí
D. Dùng AnimationPlayer phát âm thanh tĩnh
Đáp án đúng: C

Cảnh 3D có hàng nghìn cây giống nhau và GPU bị quá tải bởi nhiều đối tượng vẽ; hướng tối ưu nào đáng cân nhắc?
A. Dùng MeshInstance3D riêng cho từng cây
B. Dùng MultiMeshInstance3D cho các bản sao
C. Dùng nhiều đèn động cho từng cây
D. Tách mỗi cây thành nhiều Surface hơn
Đáp án đúng: B

FPS giảm khi 100 đối tượng xuất hiện, nhưng chưa rõ nguyên nhân do script hay render; bước nào nên thực hiện đầu tiên?
A. Đo bằng Profiler và Monitors
B. Tăng tốc độ AnimationPlayer trước
C. Giảm ngẫu nhiên số scene trước
D. Đổi tên node để so FPS trước
Đáp án đúng: A

Một script GDScript cần chạy ngay trong editor để cập nhật hình xem trước của đối tượng; nên gắn chỉ dẫn nào?
A. Gắn @export vào script GDScript
B. Gắn @onready vào script GDScript
C. Gắn @tool vào script GDScript
D. Gắn class_name vào script GDScript
Đáp án đúng: C

Nhà phát triển muốn thêm một dock chuyên dụng vào giao diện editor của Godot; loại phần mở rộng nào phù hợp?
A. Dùng EditorPlugin đăng ký dock
B. Dùng PackedScene đăng ký dock
C. Dùng custom Resource đăng ký dock
D. Dùng AnimationTree đăng ký dock
Đáp án đúng: A

Dự án muốn xuất bản trò chơi trên Windows và Android từ Godot; cần chuẩn bị thành phần nào?
A. Chỉ lưu scene gốc rồi thay đuôi tệp thực thi
B. Chỉ bật @tool cho mọi script của trò chơi
C. Chọn export presets và templates theo nền tảng
D. Chỉ tải lại GDScript trên máy phát triển
Đáp án đúng: C

Bản build chạy tốt trong editor nhưng mất texture khi xuất bản; bước kiểm tra nào tập trung đúng vấn đề?
A. Tăng số physics ticks mỗi giây trong game
B. Thay các signal bằng lời gọi trực tiếp
C. Kiểm tra export preset, asset và log build
D. Thay Camera2D bằng Camera3D trong scene
Đáp án đúng: C

Dự án cần tránh phụ thuộc đường dẫn tuyệt đối trên máy phát triển trước khi xuất bản; lựa chọn nào giảm rủi ro này?
A. Dùng C:/Users cố định trong GDScript
B. Dùng đường dẫn res:// của dự án
C. Dùng ổ đĩa của máy lập trình
D. Dùng thư mục cache của trình biên tập
Đáp án đúng: B
