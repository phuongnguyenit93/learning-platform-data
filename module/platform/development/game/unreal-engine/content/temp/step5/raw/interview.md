Một nhân vật trong game bắn súng có logic di chuyển, máu, tương tác và hiệu ứng trúng đạn; bạn sẽ chia trách nhiệm giữa Actor, Component và các hệ thống khác như thế nào để tránh một Blueprint quá lớn?
Trong Unreal Engine, khi nào nên tạo lớp kế thừa AActor thay vì chỉ tạo UObject cho một đối tượng dữ liệu không cần vị trí trong World?
Một thiết bị tương tác có StaticMeshComponent và BoxCollisionComponent; bạn sẽ tổ chức hierarchy và root component thế nào để việc dịch chuyển không làm lệch vùng va chạm?
Hai loại vũ khí có phần xử lý sát thương giống nhau nhưng hình ảnh và cách bắn khác nhau; bạn sẽ dùng kế thừa hay thành phần tái sử dụng và dựa vào tiêu chí nào?
Một Actor được spawn khi chạy và một Actor được đặt sẵn trong level có dữ liệu cấu hình khác nhau; bạn sẽ quản lý initialization ở những giai đoạn vòng đời nào?
Một Component bắt đầu Tick ở mọi frame dù chỉ cần kiểm tra trạng thái mỗi nửa giây; bạn sẽ phân tích chi phí và thay thế bằng timer hoặc sự kiện ra sao?
Khi một Actor bị Destroy nhưng widget vẫn tham chiếu đối tượng đó, bạn sẽ kiểm tra vòng đời và tính hợp lệ của tham chiếu theo cách nào?
Một hệ thống inventory lưu vật phẩm không xuất hiện trong World; bạn sẽ cân nhắc UObject, UStruct và Data Asset theo nhu cầu lưu trữ và quản lý thế nào?
Bạn sẽ phân biệt vai trò của ActorComponent, SceneComponent và PrimitiveComponent khi thiết kế một camera tương tác có vị trí và khả năng va chạm như thế nào?
Một nhóm thiết kế cần thêm hiệu ứng và âm thanh cho cùng sự kiện gameplay; bạn sẽ chọn event dispatcher, delegate hay coupling trực tiếp giữa các Actor trên những tiêu chí nào?
Một Actor được attach vào socket của skeletal mesh nhưng hướng hiển thị khác giữa Editor và runtime; bạn sẽ truy vết transform của parent, socket và child như thế nào?
Hai Actor có phụ thuộc chéo khiến thứ tự BeginPlay làm phát sinh lỗi ngẫu nhiên; bạn sẽ tổ chức khởi tạo và thông báo trạng thái sẵn sàng theo cách nào?
Một đối tượng tương tác phải hoạt động trong các level khác nhau mà không hard-code reference tới level; bạn sẽ tìm hoặc truyền dependency giữa các Actor thế nào?
Đối tượng projectile phải được sinh và hủy hàng trăm lần mỗi giây; bạn sẽ cân nhắc spawn/destroy, pooling và quản lý state để giảm chi phí ra sao?
Khi một gameplay component phải dùng được trên cả nhân vật người chơi và AI, bạn sẽ xác định giao diện phụ thuộc tối thiểu và cách truy cập owner như thế nào?
Một thiết kế dùng Tick trong nhiều Blueprint cho sự kiện chỉ phát sinh khi người chơi nhấn nút; bạn sẽ cấu trúc lại theo hướng event-driven như thế nào?
Trong một dự án mới, bạn sẽ giải thích vai trò riêng của GameMode, GameState, PlayerController, PlayerState, Pawn và Character bằng một ví dụ gameplay như thế nào?
Một điểm số cần hiển thị đồng nhất cho mọi người chơi trong trận multiplayer; bạn sẽ quyết định lưu ở GameState, PlayerState hay GameMode theo tiêu chí nào?
Khi người chơi chết và được respawn, những dữ liệu nào nên thuộc PlayerState thay vì Pawn để tránh mất trạng thái qua lần tạo Pawn mới?
Một hệ thống menu xuất hiện trước khi Pawn được spawn; bạn sẽ quyết định xử lý input và UI tại PlayerController, Pawn hay Widget như thế nào?
Một trận đấu có luật thắng khác nhau giữa chế độ solo và co-op; bạn sẽ thay đổi GameMode và các lớp liên quan thế nào mà không nhân bản toàn bộ project?
Khi chuyển từ menu map sang gameplay map, bạn sẽ xác định thông tin nào cần nằm trong GameInstance và thông tin nào phải khởi tạo lại như thế nào?
Một mission có tiến độ cần tồn tại sau khi tắt game; bạn sẽ phân biệt trạng thái runtime và dữ liệu lưu trong SaveGame bằng cách nào?
Hai người chơi có màn hình HUD khác nhau nhưng cùng quan sát GameState chung; bạn sẽ thiết kế nơi lấy dữ liệu và nơi render giao diện thế nào?
Một nhân vật nhận input từ Enhanced Input nhưng Mapping Context không có hiệu lực sau khi đổi Pawn; bạn sẽ kiểm tra local player subsystem và vòng đời gắn mapping như thế nào?
Một trò chơi cần thay cách điều khiển giữa đi bộ và lái xe; bạn sẽ quản lý các Input Mapping Context để tránh xung đột và phím bị kích hoạt trùng ra sao?
Người chơi có thể remap phím và tay cầm ở runtime; bạn sẽ tách Input Action, preset và dữ liệu lưu cấu hình để phục hồi giữa các lần chơi như thế nào?
Một kẻ địch dùng AIController và Behavior Tree nhưng không di chuyển đến mục tiêu; bạn sẽ kiểm tra possession, Blackboard, NavMesh và task theo thứ tự nào?
Khi nhiều AI cùng cập nhật truy đuổi mỗi frame, bạn sẽ chọn tần suất perception, service và hành vi thay cho Tick ở từng Actor như thế nào?
Một hành động tương tác cần dùng trên cửa, rương và máy bán hàng; bạn sẽ áp dụng Blueprint Interface hay class hierarchy theo những điều kiện nào?
Khi một cánh cửa mở qua Timeline trong Blueprint nhưng multiplayer không đồng bộ trạng thái, bạn sẽ tách logic điều khiển và phần hiển thị ra sao?
Một trang HUD tạo widget mới mỗi lần cập nhật máu và gây tăng bộ nhớ; bạn sẽ quản lý vòng đời widget, dữ liệu và event cập nhật như thế nào?
Một Widget Blueprint thực hiện cả logic inventory và cập nhật UI; bạn sẽ tách phần dữ liệu gameplay khỏi trình bày để dễ kiểm thử như thế nào?
Khi một ability tiêu hao năng lượng và có cooldown, bạn sẽ lựa chọn thiết kế component tự quản lý hay Gameplay Ability System tùy quy mô thế nào?
Bạn sẽ dùng Gameplay Tags để biểu diễn các trạng thái như stunned, invulnerable và sprinting mà không tạo quá nhiều cờ boolean ra sao?
Một tính năng có nhiều designer chỉnh Blueprint nhưng phần tính toán cần tối ưu và test bằng C++; bạn sẽ chia API giữa Blueprint và C++ như thế nào?
Khi khai báo một class C++ để designer tạo Blueprint con, bạn sẽ dùng UCLASS, UPROPERTY và UFUNCTION với các specifier phù hợp như thế nào?
Một property C++ cần chỉnh mặc định trong Blueprint nhưng không nên bị sửa tùy tiện tại runtime; bạn sẽ cân nhắc EditDefaultsOnly, EditAnywhere và BlueprintReadOnly thế nào?
Một function cần gọi từ Blueprint nhưng không cần ghi đè, còn function khác designer phải tùy biến hành vi; bạn sẽ lựa chọn BlueprintCallable và các kiểu Blueprint event thế nào?
Khi dùng BlueprintNativeEvent để cung cấp logic mặc định trong C++, bạn sẽ tổ chức phần triển khai và các override Blueprint để tránh hành vi bị mất như thế nào?
Một đối tượng C++ giữ tham chiếu đến UObject qua biến không được hệ thống phản chiếu theo dõi; bạn sẽ đánh giá nguy cơ garbage collection và cách quản lý tham chiếu ra sao?
Bạn sẽ phân biệt TWeakObjectPtr, TSoftObjectPtr và tham chiếu UObject mạnh khi quản lý asset có thể tải muộn và actor có thể bị hủy thế nào?
Một Blueprint giữ tham chiếu cứng tới asset lớn làm thời gian mở map và tải bộ nhớ tăng; bạn sẽ áp dụng soft reference và bất đồng bộ tải tài nguyên như thế nào?
Một Data Asset chứa cấu hình vũ khí bị sửa trực tiếp lúc chơi khiến các lần spawn sau sai dữ liệu; bạn sẽ tách dữ liệu mẫu và trạng thái instance ra sao?
Hai module C++ có phụ thuộc vòng và không thể build; bạn sẽ tổ chức public interface, Build.cs và ranh giới module như thế nào?
Một plugin gameplay dùng lớp từ module engine khác nhưng build báo thiếu symbol; bạn sẽ kiểm tra dependency trong Build.cs và phạm vi Public/Private ra sao?
Khi dự án nâng phiên bản Unreal và Live Coding không phản ánh thay đổi cấu trúc UCLASS, bạn sẽ xác định lúc nào cần đóng Editor và build sạch như thế nào?
Một hàm C++ được gọi từ Blueprint với kiểu dữ liệu không được hỗ trợ phản chiếu; bạn sẽ thiết kế kiểu tham số và wrapper thế nào để vẫn giữ API an toàn?
Một dự án có nhiều hệ thống cần nhận sự kiện nhân vật bị hạ gục; bạn sẽ chọn multicast delegate, Blueprint Event và hệ thống message theo phạm vi kết nối nào?
Một GameplayTag được viết tay khác nhau giữa Blueprint và C++; bạn sẽ thống nhất định danh và kiểm tra sự tồn tại của tag thế nào để tránh lỗi khó phát hiện?
Một struct dùng trong save data thay đổi trường qua ba bản cập nhật; bạn sẽ xác định chính sách versioning và migration để người chơi mở save cũ ra sao?
Một Blueprint có vòng tham chiếu logic và event gọi lặp tạo infinite loop; bạn sẽ sử dụng debugger, breakpoints và trace để xác định nguồn vòng lặp thế nào?
Khi Blueprint không truy cập được một component vừa được thêm bằng C++, bạn sẽ kiểm tra macro phản chiếu, chế độ build và object initialization như thế nào?
Một game co-op có GameMode xử lý điểm số và client không thấy thay đổi; bạn sẽ giải thích vùng tồn tại của GameMode và chọn nơi replicate dữ liệu thế nào?
Khi một người chơi client bắn đạn nhưng server không chấp nhận sát thương, bạn sẽ xác định authority, Server RPC và xác thực hành động như thế nào?
Một Actor được đánh dấu replicated nhưng biến trạng thái vẫn không đồng bộ; bạn sẽ kiểm tra property replication, lifetime và điều kiện RepNotify ra sao?
Một biến máu nhận replication nhưng UI client không cập nhật ngay sau khi thay đổi; bạn sẽ kết hợp OnRep và cơ chế thông báo widget như thế nào?
Bạn sẽ phân biệt Server RPC, Client RPC và NetMulticast RPC bằng các ví dụ giao tiếp gameplay cụ thể và những giới hạn quyền gọi nào?
Khi hiệu ứng nổ chỉ mang tính trình bày mà sát thương phải do server tính, bạn sẽ phân chia replication và multicast thế nào để tránh sai khác trạng thái?
Một client gửi vị trí tấn công không hợp lệ nhằm gây sát thương ngoài tầm; server nên kiểm tra dữ liệu đầu vào và trạng thái game như thế nào?
Một trận 16 người có nhiều projectile replicated gây tăng băng thông; bạn sẽ đánh giá relevancy, update frequency và khả năng mô phỏng cục bộ ra sao?
Khi nhân vật di chuyển mượt ở máy chủ nhưng giật trên client có latency cao, bạn sẽ phân tích prediction, correction và interpolation như thế nào?
Một vật phẩm được nhặt trên client đồng thời bởi hai người; bạn sẽ tổ chức quyền quyết định và xử lý race condition trên server ra sao?
Một PlayerState chứa tên và điểm số nhưng client đến muộn không thấy đủ dữ liệu; bạn sẽ kiểm tra quá trình join, replication và khởi tạo UI như thế nào?
Một Actor đứng yên hầu hết thời gian nhưng vẫn gửi trạng thái mạng liên tục; bạn sẽ cân nhắc dormancy và cơ chế đánh thức cập nhật thế nào?
Khi PIE multiplayer hoạt động nhưng bản dedicated server thiếu asset hoặc lỗi khởi tạo, bạn sẽ tổ chức môi trường kiểm thử và log riêng cho server ra sao?
Bạn sẽ phân biệt ranh giới replicated gameplay state và dữ liệu chỉ có ở local player khi xây minimap, inventory UI và scoreboard thế nào?
Một trận đấu cần lưu kết quả cuối trận sau khi client disconnect; bạn sẽ quản lý trạng thái bền vững và quyền ghi kết quả theo vòng đời session thế nào?
Một open-world map có nhiều khu vực lớn và thời gian tải map chính quá dài; bạn sẽ chọn World Partition hoặc level streaming theo đặc điểm nội dung như thế nào?
Khi bật World Partition, một nhóm Actor cần luôn tồn tại trong khi khu vực xa được stream; bạn sẽ thiết lập thuộc tính loading và tổ chức data layers như thế nào?
Một đội thiết kế muốn tắt một lớp nội dung nhiệm vụ mà không xóa Actor khỏi level; bạn sẽ dùng Data Layers và quy tắc kích hoạt runtime ra sao?
Nhiều người cùng sửa một map và liên tục gặp conflict trong source control; bạn sẽ áp dụng One File Per Actor và quy tắc ownership của asset như thế nào?
Một level có nhiều mesh lặp lại và số draw call lớn; bạn sẽ phân biệt static mesh actor riêng lẻ, instanced mesh và HISM theo nhu cầu tương tác thế nào?
Một khu đô thị xa camera vẫn tốn chi phí render dù đã bật streaming; bạn sẽ đánh giá HLOD, culling và khoảng cách hiển thị như thế nào?
Khi dùng Nanite cho cảnh kiến trúc, bạn sẽ xác định asset phù hợp và kiểm tra các giới hạn tính năng, vật liệu và nền tảng như thế nào?
Một màn chơi bật Lumen trên PC nhưng hiệu năng mục tiêu trên máy cấu hình thấp không đạt; bạn sẽ chuẩn bị các mức chất lượng ánh sáng thay thế ra sao?
Các vật thể trong level có collision đơn giản nhưng player liên tục mắc kẹt ở cầu thang; bạn sẽ phân tích collision preset, geometry và chuyển động của Character như thế nào?
Một cảnh có nhiều trigger volume chồng nhau, khi đi vào khu vực thì sự kiện gameplay được kích hoạt hai lần; bạn sẽ kiểm tra overlap settings và state guard ra sao?
Một nhóm designer dùng Level Blueprint cho logic nhiệm vụ lớn; sau khi tách map, tính năng không chuyển theo; bạn sẽ di dời trách nhiệm sang Actor, Component hoặc subsystem thế nào?
Một bản đồ có lối đi hợp lệ nhưng AI không tìm được đường sau khi stream level mới; bạn sẽ kiểm tra NavMesh Bounds Volume và cập nhật navigation dữ liệu ra sao?
Một level có hàng ngàn vật phẩm trang trí và chiếm nhiều bộ nhớ texture; bạn sẽ xác định chiến lược LOD, texture streaming và asset reuse thế nào?
Khi chuyển gói asset từ Marketplace vào dự án, xuất hiện redirector, dependency thiếu và naming không nhất quán; bạn sẽ lập quy trình kiểm tra tích hợp ra sao?
Một material tạo nhiều phiên bản gần giống chỉ để thay màu và độ nhám; bạn sẽ dùng material instance và parameter collection theo phạm vi cập nhật nào?
Vật liệu của một Actor đổi màu theo sát thương nhưng thay đổi làm mọi instance cùng màu; bạn sẽ kiểm tra cách tạo dynamic material instance và phạm vi đối tượng như thế nào?
Một cảnh dùng decal để đánh dấu vết đạn nhưng độ trễ render tăng theo thời gian chơi; bạn sẽ xác định vòng đời, culling và ngân sách số lượng decal ra sao?
Một cảnh có nhiều reflection và shadow đắt đỏ; bạn sẽ dùng công cụ profiling để tách chi phí ánh sáng, bóng và post-processing thế nào?
Một nhóm muốn tối ưu open world mà vẫn giữ chất lượng cảnh gần; bạn sẽ đánh giá screen size, LOD transition, HLOD và streaming budgets theo cách nào?
Một asset có pivot đặt sai khiến việc đặt trong Editor và dùng animation không ổn định; bạn sẽ quyết định sửa trong DCC hay bù transform trong Actor thế nào?
Một map chạy ổn ở Editor nhưng load asset đột ngột khi người chơi di chuyển nhanh làm khựng hình; bạn sẽ kiểm tra streaming source và chiến lược preload ra sao?
Một hệ thống Niagara có nhiều emitter khói và tia lửa trong cùng sự kiện nổ; bạn sẽ tổ chức Niagara System và các emitter để dễ chỉnh sửa thế nào?
Khi muốn thay đổi màu và độ mạnh hiệu ứng theo độ hiếm của vật phẩm, bạn sẽ truyền tham số gameplay vào Niagara user parameter như thế nào?
Một Niagara effect chạy bằng CPU hoạt động nhưng khi chuyển sang GPU simulation bị mất hành vi; bạn sẽ xác định giới hạn module và data interface tương thích ra sao?
Một vệt đạn Niagara tạo ra đúng trên local client nhưng sai vị trí của người chơi khác; bạn sẽ tách vị trí spawn, tham số effect và trạng thái mạng như thế nào?
Hiệu ứng tuyết phủ toàn map dùng hàng trăm Niagara System độc lập; bạn sẽ đánh giá cách dùng volume, pooling và quy mô mô phỏng để giảm chi phí ra sao?
Niagara effect biến mất khi camera quay dù particle còn trong vùng quan sát; bạn sẽ kiểm tra bounds, culling và cách cập nhật giới hạn hệ thống thế nào?
Một hiệu ứng sương mù tăng số particle theo thời gian và làm tụt FPS sau vài phút; bạn sẽ phân tích lifetime, spawn rate và ngân sách bộ nhớ ra sao?
Bạn sẽ phân biệt fixed bounds và dynamic bounds trong Niagara, đồng thời nêu tình huống nào có thể gây culling sai như thế nào?
Khi hệ thống gameplay gửi một điểm va chạm mới mỗi frame, bạn sẽ đưa dữ liệu vào Niagara qua tham số hoặc data interface với cân nhắc chi phí nào?
Một nhóm tạo particle cho tia điện bám vào xương tay nhân vật; bạn sẽ chọn socket attachment, transform space và cập nhật tham số Niagara thế nào?
Hiệu ứng pháo hoa trên nền tảng di động chạy tốt ở PC nhưng vượt giới hạn GPU; bạn sẽ lập biến thể scalability và LOD hiệu ứng ra sao?
Niagara effect dùng collision để tạo tia lửa tại sàn nhưng particle xuyên qua mesh trong một số điều kiện; bạn sẽ kiểm tra collision mode và dữ liệu cảnh được cung cấp thế nào?
Một hệ thống VFX không được hủy khi Actor nguồn bị Destroy, dẫn đến particle còn mãi; bạn sẽ quản lý auto-destroy, pooling và cleanup như thế nào?
Khi profiling thấy GPU particle simulation gây hitch định kỳ, bạn sẽ tách chi phí mô phỏng và chi phí render thông qua công cụ nào và đo ra sao?
Một hệ thống hiệu ứng cần đồng bộ với Animation Notify của đòn kiếm nhưng bị lệch trên client; bạn sẽ xác định nguồn thời gian và event spawn thế nào?
Một nhân vật có các animation idle, walk và run nhưng chuyển trạng thái giật cục; bạn sẽ xây state machine và blend rules dựa trên biến chuyển động nào?
Khi cần chuyển mượt giữa đi bộ và chạy ở nhiều hướng, bạn sẽ cấu hình Blend Space và các trục đầu vào của nhân vật như thế nào?
Một animation được làm trên skeleton khác và vai nhân vật bị xoắn khi chạy; bạn sẽ dùng IK Rig và IK Retargeter để kiểm tra mapping và pose ra sao?
Nhân vật lên cầu thang làm chân xuyên bậc dù animation chạy đúng trên mặt phẳng; bạn sẽ bổ sung foot IK và trace điểm tiếp xúc thế nào?
Một đòn tấn công cần khóa chuyển động trong vài frame và phát sát thương tại khung hình xác định; bạn sẽ tổ chức montage, section và notify ra sao?
Bạn sẽ phân biệt Animation Notify và Notify State khi cần hiệu ứng tức thời với cửa sổ va chạm kéo dài trong một animation như thế nào?
Một animation montage bị hủy giữa chừng nhưng hitbox vẫn bật; bạn sẽ xử lý interruption, blend out và cleanup của notify state thế nào?
Một nhân vật dùng root motion cho animation lao tới nhưng Capsule không đi theo đúng mong đợi; bạn sẽ kiểm tra chế độ root motion và Movement Component ra sao?
Trong multiplayer, root motion montage phát đúng trên server nhưng client trượt vị trí; bạn sẽ cân nhắc quyền điều khiển chuyển động và đồng bộ animation như thế nào?
Hai animation tấn công nối tiếp bị lệch nhịp đánh; bạn sẽ dùng sync group hoặc marker trong Animation Blueprint để đồng bộ pha ra sao?
Một nhân vật có trạng thái aim, chạy và bị thương, nhiều lớp animation ghi đè lẫn nhau; bạn sẽ tổ chức layered blend per bone và thứ tự pose thế nào?
Khi nhân vật bắn trong lúc chạy, phần thân trên cần ngắm độc lập với chân; bạn sẽ kết hợp montage slot và additive pose ra sao?
Một Animation Blueprint có nhiều phép tính phức tạp trên game thread; bạn sẽ tìm các phần có thể tối ưu hoặc sử dụng thread-safe animation update như thế nào?
Một NPC có hàng chục biến thể hình thể nhưng dùng chung bộ chuyển động; bạn sẽ chọn retarget, animation sharing và mức độ tái dùng skeleton thế nào?
Một animation trạng thái chết phải dừng AI và disable collision phù hợp; bạn sẽ gắn sự kiện gameplay với quá trình blend animation để tránh race condition ra sao?
Khi asset animation chạy tốt trong preview nhưng biến dạng ở packaged build, bạn sẽ xác minh skeleton, compression và phụ thuộc asset như thế nào?
Một bộ animator và gameplay programmer bất đồng về thời điểm có thể cancel skill; bạn sẽ xác lập contract của montage, gameplay window và test case thế nào?
Một bản build bị crash sau vài phút chơi nhưng không tái hiện trong Editor; bạn sẽ cấu hình log, symbol và crash report để lần theo callstack ra sao?
Một đội QA cần kiểm tra vật phẩm spawn trong map sau mỗi commit; bạn sẽ tổ chức automation test ở mức đơn vị, chức năng và thực thi headless như thế nào?
Khi một Blueprint logic hoạt động trên máy của designer nhưng fail trong CI, bạn sẽ kiểm tra asset reference, plugin, compile status và cấu hình project thế nào?
Một bài kiểm thử có kết quả khác nhau do random seed trong spawn logic; bạn sẽ tạo điều kiện tái lập và log giá trị seed phục vụ debug ra sao?
Một thay đổi collision làm nhân vật xuyên tường chỉ ở tốc độ cao; bạn sẽ thiết kế ca kiểm thử vận tốc, frame rate và swept movement như thế nào?
Khi dự án phát hành nhiều build trong một ngày, bạn sẽ gắn test result với commit, build ID, map, device và phiên bản asset ra sao?
Một luồng gameplay phụ thuộc backend không ổn định làm automation test chập chờn; bạn sẽ thiết kế mock hoặc môi trường kiểm thử riêng để xác định lỗi nguồn nào?
Một bug chỉ xuất hiện sau khi tải rồi unload sublevel nhiều lần; bạn sẽ kiểm tra object lifetime, memory usage và các reference còn giữ thế nào?
Một nhóm phát hiện Blueprint compile warning hàng tuần nhưng release vẫn chạy; bạn sẽ thiết lập ngưỡng kiểm tra compile và cảnh báo trong pipeline ra sao?
Một actor bị collision overlap gọi sự kiện hai lần và gây cộng điểm đôi; bạn sẽ tạo regression test và guard logic nào để bảo đảm idempotency?
Trong multiplayer, một lỗi chỉ xảy ra với client có latency 150 ms và packet loss 5%; bạn sẽ mô phỏng điều kiện mạng để tái lập trên dedicated server thế nào?
Một test input cần dùng nhiều cấu hình bàn phím, tay cầm và device profile; bạn sẽ xác định ma trận kiểm thử đủ đại diện theo rủi ro như thế nào?
Khi thay đổi UI scaling và localization làm menu tràn khung trên máy nhỏ, bạn sẽ tổ chức kiểm thử độ phân giải, safe area và ngôn ngữ thế nào?
Một bug hiếm gây game freeze nhưng không crash; bạn sẽ phân tích thread dump, marker và các bước trace tới vùng khóa hoặc tác vụ nặng như thế nào?
Một đội phát hiện regression sau khi nâng Unreal Engine minor version; bạn sẽ xây bộ smoke tests để phân biệt thay đổi engine với lỗi game như thế nào?
Một game có mục tiêu 60 FPS trên PC và 30 FPS trên console; bạn sẽ chuyển yêu cầu này thành frame budget theo millisecond như thế nào?
Khi FPS giảm nhưng stat unit chỉ ra Game Thread tăng, bạn sẽ dùng Unreal Insights để tìm tác vụ gameplay hoặc Blueprint gây nghẽn ra sao?
Một map có Game Thread nhẹ nhưng GPU frame time cao khi bật hiệu ứng; bạn sẽ dùng ProfileGPU hoặc GPU Visualizer để khoanh vùng pass đắt đỏ thế nào?
Một cảnh có tốc độ khung hình không ổn định dù FPS trung bình cao; bạn sẽ xem frametime percentiles và hitch events thay cho trung bình ra sao?
Sau khi bật Lumen, GPU frame time tăng mạnh trên máy cấp thấp; bạn sẽ cân đối GI, reflection, resolution scaling và scalability groups như thế nào?
Một thế giới có hàng ngàn Actor tick mỗi frame; bạn sẽ đo tỷ lệ chi phí Tick và quyết định culling, batching hoặc event-driven update ra sao?
Một màn chơi xuất hiện hitch khi lần đầu dùng hiệu ứng mới; bạn sẽ phân biệt chi phí shader/PSO compilation, streaming và object initialization như thế nào?
Khi texture pool bị vượt ngân sách trên máy có VRAM nhỏ, bạn sẽ đọc các chỉ số texture streaming và chọn asset cần tối ưu như thế nào?
Một vật phẩm có mesh chi tiết quá mức và không cải thiện hình ảnh ở cự ly xa; bạn sẽ đánh giá Nanite hoặc LOD theo screen size ra sao?
Một cảnh có hàng trăm particle trong suốt chồng lớp; bạn sẽ phân tích overdraw và thay đổi shader, vật liệu hoặc số particle thế nào?
Một game multiplayer giảm FPS chỉ khi số người chơi tăng, nhưng GPU không bão hòa; bạn sẽ phân tích replication, animation và gameplay workload trên CPU ra sao?
Một số asset được tải đồng bộ khi mở cửa căn phòng mới gây dừng hình; bạn sẽ thiết kế asynchronous loading và báo trạng thái sẵn sàng thế nào?
Bạn sẽ phân biệt asset size trên đĩa, memory footprint sau load và chi phí render khi ưu tiên tối ưu nội dung cho thiết bị di động ra sao?
Một Material có nhiều static switch permutation làm shader compile rất lâu; bạn sẽ tổ chức master material và các biến thể theo quy mô dự án thế nào?
Trong dự án sử dụng Niagara, Animation và AI, bạn sẽ đo và phân chia ngân sách game thread, render thread và GPU theo hệ thống như thế nào?
Khi profiler của Editor cho kết quả xấu hơn packaged build, bạn sẽ thiết kế phép đo trên build cấu hình và phần cứng mục tiêu ra sao?
Một đội muốn so hiệu năng trước và sau tối ưu nhưng hai lần chạy khác camera path; bạn sẽ chuẩn hóa cảnh, seed, góc nhìn và log để kết luận đúng như thế nào?
Một đợt tối ưu giảm draw calls nhưng tăng memory usage đáng kể; bạn sẽ xác định tiêu chí chấp nhận theo nền tảng và trường hợp chơi như thế nào?
Một ứng dụng game xuất hiện tăng memory liên tục mỗi lần restart level; bạn sẽ dùng công cụ kiểm tra reference và object lifetime để tìm rò rỉ logic ra sao?
Một game phát hành trên Windows nhưng cần thêm Android; bạn sẽ lập ma trận cấu hình thiết bị, renderer, input và scalability phục vụ đóng gói như thế nào?
Trong Unreal Engine, các giai đoạn build code, cook asset, stage và package khác nhau ra sao và nên kiểm tra đầu ra của từng giai đoạn thế nào?
Một bản packaged build thiếu một soft-referenced map vốn mở được trong Editor; bạn sẽ kiểm tra cook rules, asset registry và danh sách map được đóng gói ra sao?
Khi game hoạt động trong Editor nhưng bản Shipping không hiển thị log debug như Development, bạn sẽ thiết kế cơ chế thu thập chẩn đoán an toàn ra sao?
Một dự án C++ đóng gói lỗi do plugin chỉ hỗ trợ Editor, không có binary runtime; bạn sẽ kiểm tra loại module, plugin descriptor và platform compatibility thế nào?
Bản Android chạy ổn trên thiết bị cao cấp nhưng crash ở máy RAM thấp; bạn sẽ xem memory budget, texture format và device profile như thế nào?
Một build cho thiết bị di động thiếu quyền hoặc cấu hình nền tảng cần thiết; bạn sẽ xác minh project settings, manifest và hành vi runtime ra sao?
Khi phát hành iOS, đội build gặp lỗi ký ứng dụng trong CI dù đóng gói trên máy phát triển thành công; bạn sẽ kiểm tra provisioning, certificate và target settings như thế nào?
Một game PC cần phát hành bản vá nhỏ cho map nhưng patch download gần bằng toàn bộ game; bạn sẽ đánh giá cách chia chunk, asset dependency và cook thay đổi như thế nào?
Khi nội dung được phân vào pak hoặc IoStore container, bạn sẽ kiểm tra asset được đưa vào gói nào và có tải đúng ở runtime như thế nào?
Một release có các plugin chỉ cần cho phát triển nhưng vẫn bị đưa vào Shipping build; bạn sẽ kiểm tra điều kiện packaging và phụ thuộc để giảm kích thước ra sao?
Một bản build chạy trên Windows nhưng lỗi khi chuyển sang Linux dedicated server; bạn sẽ kiểm tra target, module platform và khác biệt filesystem thế nào?
Một nhóm muốn tự động build và test trên CI sau mỗi commit; bạn sẽ dùng Unreal AutomationTool, BuildCookRun và automation tests để thiết kế pipeline ra sao?
Khi build Shipping khác kết quả Development trên cùng scene, bạn sẽ truy vết cấu hình compile, cvar và asset cook khác biệt theo cách nào?
Một game phải phát hành ba platform với thời điểm lên store khác nhau; bạn sẽ quản lý versioning, artifact, symbol và test sign-off theo từng platform như thế nào?
Một bản cập nhật đã được upload nhưng có nguy cơ thiếu rollback nếu gặp lỗi sau phát hành; bạn sẽ thiết kế kế hoạch phát hành theo đợt, giám sát và bản khôi phục ra sao?
Khi bàn giao build cho QA, ngoài file chạy bạn sẽ yêu cầu những metadata nào về commit, engine, configuration, platform và danh sách thay đổi để kiểm thử tái lập?
Một asset được đổi tên sau khi chuẩn bị bản patch, redirector còn tồn tại và cook tạo đường dẫn bất ngờ; bạn sẽ xử lý redirector và kiểm tra dependency trước phát hành thế nào?
Một game có chứng chỉ thành tích và save data trên console, nhưng bài kiểm thử chỉ chạy trên PC; bạn sẽ tổ chức bộ test nền tảng đích và các yêu cầu chứng nhận ra sao?
Khi người chơi báo crash trên bản Release nhưng developer không tái tạo được, bạn sẽ ghép crash ID, build symbol, device profile và hành vi trước lỗi để ưu tiên sửa như thế nào?
