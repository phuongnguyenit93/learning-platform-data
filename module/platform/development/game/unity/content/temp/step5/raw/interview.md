Khi bắt đầu một trò chơi Unity có menu, gameplay và màn hình kết quả, bạn quyết định ranh giới các scene và cách chuyển giữa chúng dựa trên vòng đời dữ liệu nào?
Một scene có hàng trăm GameObject lồng nhau và việc di chuyển một đối tượng cha khiến các con lệch vị trí; bạn giải thích cách kiểm tra Transform cục bộ và tọa độ thế giới như thế nào?
Khi cần thay một đối tượng trong scene nhưng giữ nguyên các tham chiếu của component khác, bạn tổ chức cấu trúc GameObject và dependency ra sao?
Một nhóm thiết kế kéo cùng asset từ Project vào Hierarchy nhiều lần và sau đó chỉ sửa được từng bản riêng lẻ; bạn phân biệt asset, instance trong scene và prefab như thế nào?
Một level có nhiều đối tượng trang trí nhưng gameplay chỉ tương tác với một số ít, bạn lựa chọn component và layer thế nào để hierarchy dễ quản lý và tránh thao tác nhầm?
Khi một GameObject đang inactive ở scene nhưng vẫn được một script giữ tham chiếu, bạn kiểm tra trạng thái activeSelf, activeInHierarchy và hệ quả đến hành vi ra sao?
Một hệ thống cần tìm đối tượng mục tiêu ngay lúc gameplay bắt đầu, nhưng đối tượng có thể được tạo bất đồng bộ sau đó; bạn thiết kế cơ chế liên kết thay vì phụ thuộc tìm kiếm theo tên như thế nào?
Khi hai scene cùng chứa một đối tượng quản lý âm thanh cần tồn tại xuyên scene, bạn kiểm soát vòng đời đối tượng và tránh tạo bản trùng như thế nào?
Một scene gameplay phải tải thêm khu vực liền kề khi nhân vật đến ranh giới, bạn xác định cách quản lý additive scene và thời điểm unload ra sao?
Khi một nhóm unload scene phụ nhưng các đối tượng toàn cục vẫn giữ tham chiếu đến component trong scene đó, bạn xác định nguồn giữ tham chiếu và cách dọn sạch như thế nào?
Một GameObject bị Destroy cuối frame nhưng một callback khác vẫn cố truy cập, bạn phân tích vòng đời đối tượng và quy tắc kiểm tra tham chiếu trong Unity ra sao?
Một công cụ editor cho phép designer kéo thả đối tượng giữa các scene, nhưng tham chiếu bị mất khi đóng mở dự án; bạn đánh giá phạm vi hợp lệ của serialized reference như thế nào?
Một scene có nhiều đối tượng cùng tag nhưng mã trò chơi đang giả định chỉ có một đối tượng, bạn cải tiến quy ước truy vấn và xác minh tính duy nhất ra sao?
Khi thay đổi tỷ lệ Transform của đối tượng cha làm collider con bị biến dạng ngoài mong đợi, bạn đánh giá cách tổ chức hierarchy và chọn kích thước vật lý như thế nào?
Một scene có đối tượng chỉ dùng trong chế độ debug nhưng lại được đưa vào bản build phát hành, bạn thiết kế quy trình kiểm soát nội dung scene và cấu hình build ra sao?
Khi dự án có nhiều scene được thay đổi đồng thời bởi các thành viên, bạn tổ chức prefab, scene phân khu và cách xử lý xung đột version control như thế nào?
Một GameObject có nhiều component đảm nhiệm các hành vi khác nhau nhưng một script khổng lồ vẫn điều khiển tất cả, bạn đề xuất cách chia component theo trách nhiệm nào?
Một hệ thống sinh nhân vật theo cấu hình có thể thay đổi giữa các level, bạn đặt dữ liệu cấu hình ở đâu để không gắn cứng thông số trong scene?
Khi một đối tượng bị chuyển parent ở runtime nhưng giữ vị trí nhìn thấy trên màn hình, bạn kiểm tra lựa chọn giữ world position và ảnh hưởng đến local transform ra sao?
Một scene bị mất ánh sáng sau khi đổi pipeline render hoặc mở trên máy khác, bạn tìm những thành phần thiết lập scene và project cần đối chiếu như thế nào?
Bạn phân biệt trách nhiệm của prefab asset, prefab instance và prefab variant khi xây nhiều loại kẻ địch chỉ khác hình ảnh hoặc thuộc tính như thế nào?
Một prefab gốc được sửa collider nhưng một số instance trong scene không đổi do override cũ, bạn kiểm tra và áp dụng hoặc hoàn nguyên override ra sao?
Một prefab có nested prefab dùng chung cho nhiều nhân vật, nhưng chỉnh một component con làm hỏng biến thể khác, bạn xây chiến lược tách phần dùng chung như thế nào?
Khi một nghệ sĩ sửa prefab trong Prefab Mode và một lập trình viên sửa instance trong scene, bạn xác định phạm vi thay đổi cần review trước khi merge như thế nào?
Một prefab được tạo runtime hàng nghìn lần nhưng mỗi instance tự tìm asset cấu hình riêng, bạn thiết kế mô hình chia sẻ dữ liệu để hạn chế tải lặp như thế nào?
Bạn lựa chọn ScriptableObject hay MonoBehaviour cho thông số vật phẩm, trạng thái thực tại runtime và dữ liệu cấu hình tái sử dụng theo tiêu chí nào?
Một ScriptableObject asset chứa biến đếm bị thay đổi khi chơi và khiến lần Play tiếp theo bắt đầu từ giá trị không mong muốn trong Editor, bạn thiết kế phân biệt cấu hình và trạng thái phiên ra sao?
Khi một trò chơi có hàng trăm vũ khí cùng bộ thuộc tính nhưng chỉ vài loại logic tấn công, bạn kết hợp prefab, ScriptableObject và component hành vi như thế nào?
Một ScriptableObject được nhiều scene tham chiếu, nhưng cấu hình mới làm level cũ mất cân bằng, bạn xác định cách quản lý phiên bản dữ liệu và kiểm tra tác động như thế nào?
Một prefab chứa tham chiếu đến đối tượng chỉ tồn tại trong scene A, nhưng được instantiate trong scene B, bạn giải quyết quan hệ giữa asset có thể tái sử dụng và dependency scene ra sao?
Khi dùng prefab variant nhiều tầng, một override ở variant giữa làm mọi variant con khác dự kiến, bạn kiểm tra chuỗi kế thừa và giới hạn độ sâu như thế nào?
Một designer muốn thêm hành vi mới bằng cách kéo component vào prefab mà không sửa mã gốc, bạn thiết kế hợp đồng giữa các component để tránh phụ thuộc thứ tự ngẫu nhiên ra sao?
Một prefab nhân vật phải dùng cho cả gameplay và ảnh preview trong cửa hàng, bạn tách phần hiển thị và phần logic tương tác như thế nào?
Một asset vật liệu được chia sẻ bởi nhiều prefab, nhưng thay màu của một instance làm các đối tượng khác đổi theo, bạn xác định đường đi của material shared và instance ra sao?
Khi một prefab có nhiều serialized field chưa được gán khiến lỗi chỉ xuất hiện lúc instantiate ở runtime, bạn xây kiểm tra cấu hình ngay trong Editor như thế nào?
Bạn dùng thuộc tính SerializeField như thế nào để giữ field C# không public vẫn chỉnh được trong Inspector và tránh coi serialization là cơ chế xác thực dữ liệu?
Một dự án đổi tên hoặc loại dữ liệu của serialized field, làm mất giá trị thiết kế cũ khi cập nhật code, bạn lên kế hoạch migration và kiểm chứng asset như thế nào?
Một kiểu dữ liệu thuần C# được lồng trong MonoBehaviour và cần chỉnh trực tiếp ở Inspector, bạn xác định điều kiện serialization và các giới hạn cần thử như thế nào?
Khi danh sách tham chiếu trong Inspector có phần tử null sau khi xóa asset, bạn thiết kế kiểm tra dữ liệu và thông báo lỗi hữu ích cho designer ra sao?
Một prefab đã lưu tham chiếu thẳng đến singleton scene và gây lỗi khi chạy test riêng, bạn đánh giá cách truyền dependency và thay thế trong kiểm thử như thế nào?
Bạn phân biệt Awake, OnEnable và Start khi khởi tạo một MonoBehaviour phụ thuộc dữ liệu từ component khác như thế nào?
Một component đăng ký sự kiện trong OnEnable nhưng không hủy trong OnDisable, khiến callback gọi nhiều lần sau khi bật tắt GameObject; bạn xác định cơ chế lỗi và cách kiểm chứng ra sao?
Hai MonoBehaviour cùng cập nhật một biến trong Start và kết quả phụ thuộc thứ tự khởi tạo giữa scene, bạn loại bỏ phụ thuộc thứ tự hoặc quản lý nó rõ ràng như thế nào?
Khi nhân vật di chuyển bằng cách cộng một khoảng cố định vào Transform trong Update, tốc độ khác nhau theo FPS; bạn giải thích cách dùng deltaTime và các tình huống ngoại lệ ra sao?
Một đối tượng Rigidbody được điều khiển bằng physics nhưng script thay trực tiếp Transform mỗi frame, khiến va chạm kém ổn định; bạn thiết kế lại vòng cập nhật như thế nào?
Bạn phân biệt Update, FixedUpdate và LateUpdate khi triển khai đọc input, di chuyển vật lý và camera theo dõi nhân vật như thế nào?
Một hệ thống dùng Time.timeScale để tạm dừng trò chơi nhưng UI animation và bộ đếm thời gian vẫn cần hoạt động, bạn thiết kế nguồn thời gian cho từng hệ thống như thế nào?
Khi animation của nhân vật vẫn chạy trong lúc game pause còn physics dừng, bạn tìm khác biệt giữa các chế độ cập nhật Animator và đồng hồ thời gian ra sao?
Một coroutine chờ vài giây nhưng không tiếp tục sau khi GameObject chủ bị hủy, bạn xác định vòng đời coroutine và trách nhiệm xử lý công việc dang dở như thế nào?
Bạn đánh giá khi nào nên dùng coroutine, async Task hoặc vòng cập nhật thủ công để điều phối tác vụ bất đồng bộ trong Unity như thế nào?
Một callback bất đồng bộ hoàn thành sau khi scene đã unload và cố sửa UI cũ, bạn thiết kế kiểm soát hủy và kiểm tra vòng đời đối tượng như thế nào?
Khi một hệ thống gameplay dùng event C# để thông báo điểm số, nhưng listener scene cũ vẫn còn trong event của manager toàn cục, bạn truy vết và ngăn leak ra sao?
Một hiệu ứng trúng đòn phải xảy ra duy nhất một lần dù nhiều collider của cùng đối thủ chạm nhau trong một frame, bạn thiết kế sự kiện và khóa chống lặp như thế nào?
Một script lấy GetComponent trong Update ở hàng nghìn đối tượng, bạn đo chi phí và quyết định lưu cache tham chiếu theo vòng đời ra sao?
Một component cần truy cập Rigidbody cùng GameObject và báo lỗi khó hiểu khi thiếu component, bạn biểu đạt và kiểm tra dependency đó thế nào?
Một GameObject có component bị disable nhưng vẫn giữ dữ liệu, bạn giải thích ranh giới giữa disable component, inactive GameObject và Destroy như thế nào?
Một hành động được kích hoạt bởi cả bàn phím và tay cầm, nhưng script kiểm tra phím cứng trong Update, bạn tổ chức Input Actions và ánh xạ thiết bị thế nào?
Khi hai người chơi cục bộ dùng hai tay cầm trên cùng máy, bạn phân biệt đối tượng người chơi, thiết bị input và action map ra sao?
Một menu dùng hệ thống input mới nhưng vẫn nhận click từ hệ thống cũ khiến thao tác kích hoạt hai lần, bạn kiểm tra cấu hình EventSystem và input module như thế nào?
Một trò chơi chuyển giữa gameplay và menu, trong đó cùng nút xác nhận có hai ý nghĩa khác nhau, bạn thiết kế action map và trạng thái focus ra sao?
Khi nhân vật đang giữ nút nhảy tại lúc UI mở, trò chơi vô tình thực hiện lại lệnh nhảy sau khi đóng UI, bạn xử lý trạng thái input qua chuyển context như thế nào?
Một game hỗ trợ remap phím và lưu cấu hình qua phiên chơi, bạn xác định cách ánh xạ action, phát hiện xung đột và khôi phục mặc định như thế nào?
Một thao tác chạm trên màn hình vừa kéo camera vừa chọn nút UI, bạn thiết kế ưu tiên EventSystem và kiểm tra vị trí chạm ra sao?
Một trò chơi cần hỗ trợ chuột, bàn phím và cảm ứng nhưng logic tương tác đang phụ thuộc tọa độ màn hình, bạn tách input trừu tượng khỏi hành vi gameplay ra sao?
Khi camera di chuyển bằng LateUpdate nhưng đối tượng vật lý được nội suy, hình ảnh vẫn rung nhẹ trên màn hình tần số cao, bạn xây phép đo và thử các cấu hình cập nhật như thế nào?
Một camera theo dõi nhân vật bị xuyên qua tường khi di chuyển nhanh, bạn chọn chiến lược kiểm tra vật cản và ưu tiên trải nghiệm người chơi như thế nào?
Một game có nhiều camera để hiển thị minimap và gameplay, nhưng chi phí render tăng mạnh, bạn xác định phần cảnh nào mỗi camera cần vẽ và thử nghiệm tối ưu ra sao?
Một vật thể ở world space được bấm bằng raycast từ camera, nhưng ray trúng UI phủ lên màn hình, bạn thiết kế thứ tự ưu tiên giữa raycast 3D và UI như thế nào?
Một trò chơi sử dụng camera trực giao cho game 2D, nhưng designer thay kích thước màn hình làm đối tượng bị cắt, bạn xử lý framing và tỉ lệ màn hình ra sao?
Khi game chuyển từ 16:9 sang màn hình rất dài, camera hiển thị thêm vùng level ngoài dự kiến, bạn đặt giới hạn khung nhìn và kiểm tra nội dung thế nào?
Một nhân vật di chuyển theo hướng camera nhưng camera quay liên tục, bạn xác định hệ tọa độ input và hướng di chuyển không phụ thuộc FPS như thế nào?
Một trò chơi có chế độ chụp ảnh cần tạm thời ẩn HUD nhưng vẫn giữ hệ thống gameplay hoạt động, bạn phân biệt trách nhiệm của camera, canvas và trạng thái hiển thị ra sao?
Bạn phân biệt Rigidbody, Collider và Trigger trong Unity khi thiết kế một vật thể chịu lực và một vùng phát hiện tương tác như thế nào?
Một Rigidbody được gắn collider quá phức tạp cho vật di chuyển nhanh, khiến hiệu năng physics giảm; bạn xác định cách thay đổi collider mà vẫn giữ hành vi va chạm cần thiết ra sao?
Khi một vật thể đi xuyên qua collider mỏng ở tốc độ cao, bạn đánh giá collision detection mode và giới hạn timestep vật lý như thế nào?
Một nhân vật đi trên dốc thường xuyên bị bật lên do thay đổi force theo hướng world, bạn phân tích tiếp xúc bề mặt và chiến lược di chuyển theo normal ra sao?
Khi dự án trộn Rigidbody2D với Collider 3D, các đối tượng không va chạm, bạn giải thích cách xác định hệ vật lý và chuẩn hóa component như thế nào?
Một vùng nhận vật phẩm dùng trigger, nhưng OnTriggerEnter không chạy sau khi designer chỉnh layer, bạn kiểm tra Collider, Rigidbody và collision matrix như thế nào?
Một viên đạn raycast có tốc độ cao và không dùng Rigidbody, bạn tổ chức phép kiểm hit, layer mask và điểm bắt đầu ray để tránh tự bắn trúng nhân vật ra sao?
Một nhân vật dùng CharacterController nhưng đội khác gắn Rigidbody và kỳ vọng tương tác lực tự nhiên, bạn xác định ranh giới hai mô hình di chuyển và lựa chọn một nguồn trạng thái ra sao?
Một hệ thống có 500 vật thể vật lý ngủ rồi thức đồng thời khi sự kiện nổ xảy ra, khiến frame bị đứng; bạn thiết kế phép đo broadphase, solver và phạm vi đánh thức ra sao?
Một Rigidbody có tâm khối lượng lệch và bị xoay không như mong muốn khi chịu lực, bạn kiểm tra collider, mass và điểm áp lực như thế nào?
Khi một platform di chuyển mang theo nhân vật, script đổi parent nhưng collider nhân vật rung mạnh, bạn đánh giá cách truyền vận tốc và thứ tự cập nhật vật lý như thế nào?
Một trò chơi có hai vật thể cùng tag nhưng chỉ một layer cần va chạm, bạn phân biệt vai trò tag và layer trong truy vấn physics ra sao?
Một nhân vật có nhiều collider cho đầu, thân và chân, nhưng đòn đánh gây ba lần sát thương trong một frame, bạn thiết kế quy tắc ánh xạ collider về một thực thể gameplay như thế nào?
Một vật lý ném bóng cần gần giống nhau trên thiết bị 30 FPS và 120 FPS, bạn kiểm soát input, FixedUpdate và điều kiện mô phỏng để kiểm chứng như thế nào?
Một trò chơi 2D bị mất va chạm sau khi đổi kích thước scale của sprite, bạn xác định mối quan hệ SpriteRenderer, Collider2D và Transform ra sao?
Một raycast từ camera đi qua tấm kính nhưng cần tương tác đối tượng phía sau, bạn tổ chức lớp vật lý và quy tắc chọn hit như thế nào?
Một vùng trigger được bật tắt nhanh trong lúc nhân vật đứng bên trong, khiến OnTriggerExit không phát theo kỳ vọng, bạn quản lý trạng thái tương tác như thế nào?
Một hệ thống kéo vật thể bằng joint thường bị giật khi người chơi di chuyển camera, bạn đo ràng buộc vật lý và giới hạn thay đổi mục tiêu joint ra sao?
Khi cần mô phỏng knockback, bạn so sánh AddForce, thay velocity và animation-driven movement theo yêu cầu cảm giác điều khiển như thế nào?
Một trò chơi có hàng nghìn vật thể trang trí không cần physics nhưng vẫn có Collider, bạn xác định đối tượng nào cần va chạm hoặc trigger và phép đo chi phí ra sao?
Một NPC đi trên NavMesh nhưng bị kẹt khi vật cản động xuất hiện, bạn kiểm tra trạng thái path, avoidance và cập nhật vùng đi được như thế nào?
Một kẻ địch chạy animation tấn công trong lúc NavMeshAgent tiếp tục điều khiển vị trí, làm nhân vật trượt, bạn xác định quyền điều khiển Transform giữa hai hệ thống ra sao?
Khi game tạo địa hình bằng mã lúc chạy, bạn xây chiến lược cập nhật dữ liệu navigation và giới hạn tần suất thay đổi ra sao?
Một quái vật cần giữ khoảng cách với người chơi nhưng agent liên tục đổi đích mỗi frame, bạn tối ưu vòng ra quyết định và tái tính đường đi như thế nào?
Bạn tổ chức Animator Controller với các trạng thái idle, run, jump và attack thế nào để designer kiểm soát điều kiện chuyển và tránh chuyển vòng không mong muốn?
Một animation clip có root motion nhưng script cũng thay đổi Transform để di chuyển, khiến nhân vật đi quá xa, bạn xác định nguồn chuyển động duy nhất như thế nào?
Khi animation chuyển giữa run và idle bị giật ở tốc độ rất thấp, bạn kiểm tra blend tree, tham số Animator và thời gian transition ra sao?
Một NPC đổi vũ khí nhưng animation cầm tay không khớp vị trí mới, bạn thiết kế quy tắc rig, animation layer và gắn đối tượng phụ kiện như thế nào?
Một trò chơi có nhiều nhân vật cùng skeleton nhưng hình thể khác nhau, bạn xác định điều kiện dùng chung clip và giới hạn animation retargeting ra sao?
Một sự kiện animation phát tiếng bước chân bị gọi hai lần khi clip loop, bạn kiểm tra mốc sự kiện và điều kiện phát âm thanh theo trạng thái như thế nào?
Khi người chơi nhận sát thương đúng lúc animator chuyển sang trạng thái khác, hiệu ứng trúng đòn không phát, bạn thiết kế thứ tự ưu tiên trạng thái và trigger ra sao?
Một animation tấn công phải cho phép cancel trong cửa sổ 0,2 giây, bạn mô hình hóa cửa sổ input và trạng thái gameplay tách khỏi thời lượng clip như thế nào?
Một nhân vật quay đầu trong gameplay 2D khiến sprite bị lật nhưng collider và hiệu ứng đòn đánh không đổi hướng, bạn quản lý hướng gameplay và hiển thị như thế nào?
Một trò chơi dùng Timeline cho cutscene nhưng khi người chơi bỏ qua, camera và quyền điều khiển không trở về trạng thái gameplay, bạn thiết kế cơ chế khôi phục state ra sao?
Một particle effect dùng hệ tọa độ world và bị bỏ lại sau nhân vật khi camera di chuyển, bạn kiểm tra simulation space và vòng đời hiệu ứng như thế nào?
Một hiệu ứng bụi sử dụng ParticleSystem với nhiều emitter giống nhau khiến frame rate tụt trên mobile, bạn đo fill rate, số hạt và giới hạn hiệu ứng ra sao?
Một dự án dùng nhiều shader vật liệu tương tự nhưng build tạo quá nhiều biến thể shader, bạn xác định chiến lược tính năng shader và kiểm thử stripping như thế nào?
Khi SpriteRenderer xuất hiện sai thứ tự lớp trên nhiều đối tượng cùng sorting layer, bạn xác định sorting order, trục trong suốt và quan hệ camera ra sao?
Một scene 3D có nhiều đèn thời gian thực và shadow đổ trên thiết bị di động yếu, bạn so sánh thay đổi lighting, baking và shadow settings theo bằng chứng profiler như thế nào?
Khi một object biến mất ở một góc camera dù bounding box chưa ra khỏi màn hình, bạn kiểm tra culling, bounds của renderer và tính động của mesh ra sao?
Một game dùng URP cho thiết bị di động nhưng một shader từ dự án cũ chỉ hiện màu hồng, bạn xác định tình trạng tương thích render pipeline và vật liệu như thế nào?
Một camera post-processing làm hình ảnh đẹp trên PC nhưng gây nóng GPU trên mobile, bạn thiết kế phép đo chi phí theo từng hiệu ứng và chất lượng đầu ra ra sao?
Một trò chơi sử dụng LODGroup nhưng khi camera tiến lại gần, mô hình nhấp nháy giữa hai mức, bạn kiểm tra ngưỡng chuyển LOD và tính nhất quán của các mesh như thế nào?
Một nhóm thay shader nhưng không lưu cấu hình pipeline, khiến hình ảnh khác nhau giữa Editor và build, bạn kiểm chứng tài nguyên, chất lượng đồ họa và platform keyword ra sao?
Một trò chơi cần phát âm thanh súng ngay khi bắn liên tục nhiều lần, bạn chọn cách dùng AudioSource và giới hạn số voice để tránh cắt tiếng ra sao?
Khi âm thanh môi trường cần nhỏ dần theo khoảng cách nhân vật, bạn thiết lập âm thanh không gian, rolloff và vị trí AudioListener như thế nào?
Một trò chơi đổi scene nhưng nhạc nền bị phát chồng hai lần, bạn quản lý AudioSource tồn tại xuyên scene và quy tắc chọn nhạc như thế nào?
Một hiệu ứng âm thanh cần chỉnh âm lượng độc lập với nhạc trong menu cài đặt, bạn tổ chức AudioMixer groups và lưu tùy chọn người chơi ra sao?
Khi một âm thanh phát bị trễ sau sự kiện gameplay trong bản build trên thiết bị yếu, bạn kiểm tra tải clip, giải mã và thời điểm gọi phát như thế nào?
Một trò chơi có rất nhiều âm thanh bước chân ngắn, nhưng memory tăng do mỗi prefab giữ clip riêng, bạn đánh giá cơ chế chia sẻ asset âm thanh như thế nào?
Một màn hình pause dùng Time.timeScale bằng 0 nhưng nhạc nền cần tiếp tục, bạn phân biệt thời gian gameplay và vòng điều khiển AudioSource ra sao?
Một trò chơi yêu cầu âm thanh khi chuyển vùng có hiệu ứng vang theo môi trường, bạn thiết kế mixer snapshot hoặc vùng audio thay đổi liên tục như thế nào?
Khi người chơi chuyển tai nghe Bluetooth gây thay đổi đường phát âm thanh, bạn kiểm thử phản ứng ứng dụng trên thiết bị đích theo những trạng thái nào?
Một hiệu ứng âm thanh 3D từ nhiều nguồn cùng vị trí bị tăng âm lượng bất thường, bạn kiểm tra số AudioSource hoạt động và chính sách phát trùng ra sao?
Một menu HUD được căn đẹp ở 1920×1080 nhưng chồng nút ở màn hình 20:9, bạn chọn anchor, pivot và CanvasScaler như thế nào?
Khi một nút UI có RectTransform nằm đúng vị trí nhưng vùng bấm lệch so với hình ảnh, bạn kiểm tra raycast target và cấu trúc Canvas ra sao?
Một bảng điểm thay đổi liên tục làm toàn bộ Canvas rebuild mỗi frame, bạn đo chi phí và tách các canvas động, tĩnh như thế nào?
Một danh sách hàng nghìn vật phẩm tạo đủ UI row từ đầu khiến mở kho đồ bị giật, bạn thiết kế tái sử dụng item và chỉ vẽ phần đang nhìn thấy như thế nào?
Một màn hình UI có nhiều nested LayoutGroup khiến bố cục tính lại liên tục, bạn xác định thành phần gây dirty layout và cấu trúc thay thế ra sao?
Một cửa sổ xác nhận được mở chồng lên menu nhưng nút phía sau vẫn nhận click, bạn tổ chức modal, CanvasGroup và EventSystem thế nào?
Khi UI hiển thị tiếng Việt có dấu nhưng một số glyph thành ô vuông trong build, bạn kiểm tra atlas font TextMeshPro và fallback như thế nào?
Một nút điều khiển bị che bởi vùng notch và thanh hệ thống điện thoại, bạn thiết kế bố cục theo safe area và kiểm thử xoay màn hình ra sao?
Một thanh máu theo nhân vật trong world space bị hiện quá lớn khi camera zoom, bạn chọn hệ tọa độ UI và chiến lược scale theo khoảng cách như thế nào?
Một trò chơi có nhiều cửa sổ cùng đăng ký sự kiện thay đổi tiền tệ, nhưng tắt cửa sổ vẫn gây cập nhật UI ẩn, bạn kiểm soát vòng đời subscription như thế nào?
Một game hỗ trợ điều khiển UI bằng tay cầm nhưng focus nhảy sai khi mở submenu, bạn thiết kế navigation order và lựa chọn phần tử đầu tiên như thế nào?
Một thanh tiến độ tải scene bị đứng ở một mức rồi chuyển cảnh đột ngột, bạn phân biệt tiến độ tải kỹ thuật với điều kiện kích hoạt scene và phản hồi người dùng ra sao?
Một màn hình kết quả vừa được unload nhưng một task lấy ảnh avatar vẫn hoàn tất và truy cập UI đã Destroy, bạn thiết kế hủy tác vụ theo scene như thế nào?
Một trò chơi cần hỗ trợ cỡ chữ lớn và chế độ tương phản cao, bạn cấu trúc theme UI để thay đổi mà không phải chỉnh từng prefab như thế nào?
Khi SpriteAtlas được cấu hình nhưng bản build vẫn tải nhiều texture rời, bạn kiểm tra cách tham chiếu sprite và đóng gói atlas như thế nào?
Một game di động chứa nhiều ảnh PNG lớn nhưng chỉ hiển thị ở kích thước nhỏ, bạn đánh giá max texture size, compression và mipmaps theo từng loại asset như thế nào?
Khi một texture bị mờ trên thiết bị đích nhưng rõ trong Editor, bạn kiểm tra texture import settings và giới hạn định dạng của nền tảng như thế nào?
Một level có cùng model được instantiate hàng trăm lần và phát sinh nhiều draw call, bạn đo batching, GPU instancing và vật liệu dùng chung như thế nào?
Một trò chơi có 500 prefab viên đạn, mỗi viên Instantiate rồi Destroy trong giây cao điểm gây spike GC, bạn thiết kế object pool và cách reset state khi tái sử dụng như thế nào?
Một pool đối tượng giữ tham chiếu đến scene cũ sau khi tải level mới, bạn xác định vòng đời pool và cách trả object để tránh memory leak ra sao?
Khi nhiều nhân vật dùng chung mesh nhưng khác material instance do đổi màu trong runtime, bạn đánh giá phương án MaterialPropertyBlock và hệ quả batching như thế nào?
Một hệ thống tải tất cả skin nhân vật ở màn hình chính khiến thời gian mở ứng dụng lâu, bạn chọn chiến lược tải theo nhu cầu và chính sách cache ra sao?
Bạn phân biệt asset được tham chiếu trực tiếp trong scene, Resources và Addressables về quản lý phụ thuộc, thời điểm tải và khả năng giải phóng như thế nào?
Một màn chơi dùng Addressables để tải prefab, nhưng scene đã unload mà bộ nhớ không giảm, bạn kiểm tra handle và reference count cần release như thế nào?
Khi một asset bundle bị cập nhật nhưng client vẫn dùng dữ liệu cache cũ, bạn thiết kế phiên bản nội dung, kiểm tra tính tương thích và chiến lược làm mới cache ra sao?
Một prefab được tải từ Addressables nhưng các texture phụ thuộc bị nhân bản giữa nhiều nhóm, bạn đánh giá cách đóng gói bundle và kiểm tra trùng dependency như thế nào?
Một trò chơi hỗ trợ chơi offline sau khi tải tài nguyên lần đầu, bạn xác định nội dung bắt buộc đi theo build và nội dung có thể cache theo phiên như thế nào?
Một bản build có lúc bị crash do vượt bộ nhớ khi tải hai level liên tiếp, bạn thiết kế thứ tự giải phóng asset cũ, tải asset mới và đo peak memory ra sao?
Một trò chơi lưu dữ liệu tiến trình vào PlayerPrefs nhưng có cả thông tin quan trọng và dữ liệu nhạy cảm, bạn phân định dữ liệu tùy chọn đơn giản với dữ liệu cần format, phiên bản hoặc bảo vệ khác như thế nào?
Một bản cập nhật game thay đổi cấu trúc dữ liệu save khiến tiến trình cũ không đọc được, bạn thiết kế migration, thử dữ liệu cũ và phương án phục hồi như thế nào?
Khi người chơi đóng ứng dụng giữa lần ghi save, tệp tiến trình bị hỏng, bạn lựa chọn ghi thay thế an toàn và kiểm chứng khôi phục như thế nào?
Một trò chơi tải nội dung ngôn ngữ mới nhưng vẫn giữ texture và audio của ngôn ngữ trước trong memory, bạn theo dõi vòng đời các asset localization như thế nào?
Một asset bị xóa khỏi project nhưng bản build vẫn chứa vì một dependency gián tiếp, bạn dùng cách nào tìm đường tham chiếu và kiểm tra kích thước build ra sao?
Một trò chơi dùng asset từ gói bên ngoài có thể thay đổi giữa các bản, bạn lưu thông tin phiên bản và kiểm tra license hoặc dependency trước khi phát hành như thế nào?
Một đội muốn giảm dung lượng cài đặt bằng cách tải nội dung sau, nhưng nhóm người chơi có mạng yếu, bạn đánh giá chi phí tải lần đầu và trải nghiệm offline thế nào?
Một bản vá game cần đổi asset mà không đổi mã C#, bạn xác định giới hạn của cập nhật nội dung và lúc nào vẫn phải phát hành bản ứng dụng mới như thế nào?
Một scene đạt 60 FPS trong Editor nhưng chỉ 25 FPS trên điện thoại đời thấp, bạn thiết kế quy trình đo trên thiết bị đích trước khi quy nguyên nhân ra sao?
Khi frame time là 33 ms, bạn diễn giải giới hạn FPS và cách phân tách chi phí CPU, GPU, chờ đồng bộ thay vì chỉ nhìn FPS trung bình như thế nào?
Một game bị giật mỗi vài giây nhưng FPS trung bình vẫn cao, bạn chọn chỉ số p95/p99 frame time và cách ghi lại spike trong Profiler như thế nào?
Unity Profiler cho thấy Main Thread bận nhưng GPU nhàn, bạn quyết định các vùng script, physics, UI và animation cần khoanh trước như thế nào?
Một màn chơi có GPU time cao ở cảnh nhiều hạt bụi nhưng CPU time bình thường, bạn dùng Frame Debugger và thông tin overdraw để xác định nguồn chi phí như thế nào?
Khi giảm độ phân giải render giúp tăng FPS mạnh, bạn dùng kết quả đó để kiểm chứng giả thuyết giới hạn GPU như thế nào?
Một cảnh có nhiều đối tượng nhưng phần lớn nằm sau tường, bạn kiểm chứng lợi ích và chi phí của occlusion culling với cấu trúc level cụ thể ra sao?
Một game có CPU spike đúng lúc sinh 100 kẻ địch, bạn đo Instantiate, Awake, Start và các bước chuẩn bị dữ liệu để quyết định cách tối ưu như thế nào?
Một đoạn mã tạo string mới trong Update của hàng nghìn đối tượng, bạn dùng Profiler hoặc công cụ đo allocation để xác định tác động GC ra sao?
Khi pool đối tượng giảm lượng GC nhưng tăng memory cao nhất, bạn cân đối kích thước pool, khởi tạo sớm và giới hạn số lượng đang hoạt động như thế nào?
Một dự án xử lý AI của nhiều NPC trong mỗi Update nhưng họ không cần quyết định mỗi frame, bạn tổ chức tần suất cập nhật và chia tải theo thời gian ra sao?
Một hệ thống pathfinding có CPU spike khi nhiều NPC cùng đổi mục tiêu, bạn đo tải theo frame và lập lịch phân bổ tác vụ như thế nào?
Một cảnh có nhiều bản sao material và draw calls tăng sau khi thay skin, bạn phân tích batching và cách dùng vật liệu chung như thế nào?
Khi dùng static batching làm tăng bộ nhớ trong scene lớn, bạn đánh giá đánh đổi giữa số draw call, kích thước mesh và dữ liệu bổ sung như thế nào?
Một màn chơi có các texture đủ định dạng trên PC nhưng bản Android dùng định dạng khác làm tăng memory, bạn kiểm tra cấu hình import theo nền tảng như thế nào?
Một game 2D có nhiều sprite trong suốt xếp chồng, khiến GPU nóng dù ít tam giác, bạn đánh giá overdraw và vùng được vẽ lại như thế nào?
Một hiệu ứng toàn màn hình được bật tùy thiết bị nhưng không thấy khác biệt hiệu năng trên PC, bạn thiết lập phép đo thực tế trên GPU di động như thế nào?
Một game có hàng trăm AudioSource, bạn kiểm tra số voice thực sự đang phát, virtualization và chi phí trộn âm theo thiết bị như thế nào?
Một scene vừa mở có memory tăng rồi không giảm sau nhiều lần mở đóng, bạn dùng Memory Profiler so snapshot để xác định đối tượng bị giữ tham chiếu như thế nào?
Khi một object đã Destroy nhưng managed wrapper vẫn được tham chiếu bởi static collection, bạn phân biệt memory của Unity object và managed object trong phân tích như thế nào?
Một trò chơi bị crash vì thiếu bộ nhớ chỉ sau nhiều lần chuyển scene, bạn xây kịch bản soak chuyển scene và theo dõi memory waterfall ra sao?
Một tác vụ nặng được chuyển sang thread khác nhưng lại gọi API Unity từ thread đó và lỗi ngắt quãng, bạn xác định ranh giới tác vụ nền và công việc phải trở về main thread như thế nào?
Một hệ thống dùng C# Job System hoặc Burst cho tính toán số lớn, bạn chọn dữ liệu phù hợp, kiểm tra tính đúng và đo lợi ích so với MonoBehaviour thông thường như thế nào?
Khi một thuật toán chuyển sang Burst cho kết quả số thực hơi khác bản C# trước, bạn thiết kế ngưỡng sai số và kiểm thử tính xác định như thế nào?
Một game cần cùng cảm giác điều khiển ở 30 Hz và 120 Hz nhưng thời điểm nhận input khác nhau, bạn định nghĩa phép đo input-to-photon latency và kiểm thử ra sao?
Một game đạt mục tiêu FPS nhưng pin điện thoại tụt rất nhanh và máy nóng sau 20 phút, bạn bổ sung đo tiêu thụ năng lượng và thermal throttling như thế nào?
Một cảnh chạy mượt lúc mới mở nhưng chậm sau khi thiết bị nóng, bạn tổ chức phép đo cold start, steady state và sau throttling ra sao?
Một nhóm muốn chọn 30 FPS cố định trên mobile nhưng có thiết bị màn hình tần số quét cao, bạn kiểm chứng cách đặt frame pacing và cảm giác điều khiển ra sao?
Một UI canvas tăng CPU time khi bảng nhiệm vụ cập nhật mỗi giây, bạn kiểm tra rebuild, layout và batch trong Unity Profiler như thế nào?
Một hệ thống cho phép người chơi bật quality preset, nhưng thay đổi không phản ánh đúng ở một số nền tảng, bạn kiểm tra cấu hình quality và khả năng phần cứng ra sao?
Một màn chơi chỉ chậm khi bật nhiều shadow caster động, bạn thiết kế phép đo trước sau cho shadow resolution, cascade và khoảng cách bóng như thế nào?
Một game có thời gian tải lần đầu dài nhưng lần sau nhanh do cache hệ điều hành, bạn thu thập kết quả cold launch và warm launch như thế nào?
Một build phát hành có kích thước tăng 40% sau khi thêm plugin, bạn phân tích nội dung build report và dependency để xác định nguồn tăng dung lượng như thế nào?
Một dự án chạy bình thường trong Editor nhưng lỗi khi build IL2CPP, bạn thiết kế cách kiểm chứng reflection, code stripping và khả năng tương thích thư viện như thế nào?
Một bản build chạy trên Windows nhưng thiếu asset hoặc shader khi xuất lên Android, bạn xây ma trận kiểm thử import, render pipeline và khả năng phần cứng như thế nào?
Một plugin native được gọi từ C# hoạt động trên Android nhưng crash trên iOS, bạn kiểm tra ABI, vòng đời bộ nhớ và log crash theo nền tảng như thế nào?
Một trò chơi cần xin quyền hệ điều hành để dùng microphone, nhưng người dùng từ chối quyền ở lần đầu, bạn thiết kế hành vi fallback và kiểm thử lại từ trạng thái cài đặt ra sao?
Một game lưu tiến trình được trên Editor nhưng lỗi quyền ghi trong bản build di động, bạn xác định thư mục lưu phù hợp và kiểm chứng thao tác đọc ghi như thế nào?
Một bản build chạy được nhưng scene khởi đầu sai vì danh sách scene được đóng gói thay đổi, bạn xây kiểm tra cấu hình build và scene khởi chạy ra sao?
Khi một asset chỉ được tham chiếu bằng tên string ở runtime nên bị loại khỏi build, bạn xác định cách quản lý tham chiếu và kiểm tra nội dung build như thế nào?
Một nhóm làm build thủ công từ máy cá nhân khiến hai file phát hành có cùng nhãn phiên bản nhưng hash khác, bạn thiết kế pipeline build có thể truy vết ra sao?
Một pipeline CI xuất nhiều nền tảng nhưng một platform dùng thiết lập chất lượng khác với bản đã thử nghiệm, bạn kiểm soát build profile và ma trận cấu hình ra sao?
Một nhóm kiểm thử chỉ chạy Play Mode test trong Editor, còn lỗi phụ thuộc phần cứng xuất hiện trên máy người chơi, bạn phân biệt vai trò Edit Mode, Play Mode và test trên device như thế nào?
Khi một bài Play Mode test chạy đúng riêng lẻ nhưng sai khi chạy cả bộ do static state còn sót, bạn thiết kế setup, teardown và kiểm soát state giữa các lần chạy như thế nào?
Một hệ thống combat cần kiểm thử combo nhiều bước với input đúng thời điểm, bạn chọn phần logic nào có thể tách khỏi MonoBehaviour để viết unit test ra sao?
Một bài kiểm thử physics thỉnh thoảng thất bại vì timestep và thứ tự frame khác nhau giữa máy CI, bạn kiểm soát bước mô phỏng và điều kiện ban đầu như thế nào?
Một prefab mới có collider sai kích thước nhưng unit test C# vẫn pass, bạn thiết kế test cấu hình prefab và kiểm chứng cảnh gameplay như thế nào?
Khi thử nghiệm một scene lớn, lỗi chỉ xảy ra ở bản build thực mà không có Editor console, bạn thiết kế cơ chế lấy log có kiểm soát và liên kết crash report với phiên bản như thế nào?
Một hệ thống save/load đã vượt qua test dữ liệu mới nhưng lỗi với save của phiên bản trước, bạn lập ma trận tương thích dữ liệu và kịch bản migration ra sao?
Một game trên mobile bị mất trạng thái khi ứng dụng chuyển sang nền và hệ điều hành thu hồi tiến trình, bạn chọn các tình huống vòng đời ứng dụng cần kiểm thử như thế nào?
Một bản cập nhật bị rollback trên cửa hàng ứng dụng nhưng dữ liệu người chơi đã được ghi ở schema mới, bạn thiết kế điều kiện tương thích và khả năng khôi phục ra sao?
Một nhóm phát hành đồng thời bản Android và iOS nhưng chức năng UI cảm ứng có khác biệt hệ điều hành, bạn xây checklist kiểm thử nghiệm thu nền tảng như thế nào?
Một bản cập nhật game có thể tải nội dung mới từ máy chủ nhưng cấu hình cũ trên client làm hỏng scene, bạn quản lý sự tương thích client–content và điều kiện kích hoạt như thế nào?
Một đội phát hiện crash trên một dòng GPU cụ thể nhưng bản desktop không có lỗi, bạn thu thập thông tin thiết bị, driver, quality settings và frame trace ra sao?
Một nhóm đưa ra yêu cầu phải đạt 60 FPS nhưng chỉ thử trên thiết bị cao cấp, bạn xây bộ thiết bị chuẩn, điều kiện chất lượng và tiêu chí nghiệm thu phù hợp như thế nào?
Một scene mới thêm bản địa hóa nhưng text tràn khỏi nút ở một ngôn ngữ có từ dài, bạn xây bộ kiểm tra giao diện đa ngôn ngữ trên các tỷ lệ màn hình ra sao?
Một trò chơi có nhiều tài nguyên tải qua Addressables và cần chạy khi mất mạng sau lần tải đầu, bạn thiết kế các bài kiểm thử cài mới, cache đầy, offline và nội dung lỗi như thế nào?
Một release candidate đạt các bài chức năng nhưng tăng p99 frame time trên thiết bị thấp cấp, bạn định nghĩa ngưỡng regression về hiệu năng trước khi phát hành như thế nào?
Một lỗi âm thanh chỉ xảy ra sau khi chuyển scene nhiều lần và dùng tai nghe Bluetooth, bạn lập bước tái hiện gồm vòng đời scene, AudioListener và trạng thái kết nối như thế nào?
Một chiến dịch cập nhật nội dung từ xa gây lỗi tải asset cho một phần người chơi, bạn xây tín hiệu giám sát, tiêu chí tạm dừng và phương án quay về catalog cũ ra sao?
Một đội phát hành Unity muốn bàn giao dự án cho nhóm vận hành khác, bạn xác định những tài liệu nào về scene, prefab, dependency, build pipeline, profiler và known issues cần được giữ lại?
Một trò chơi đã phát hành có crash rate thấp nhưng người chơi phản ánh input lag ở thiết bị tầm trung, bạn thiết kế quá trình thu thập telemetry phù hợp quyền riêng tư và xác thực trên thiết bị như thế nào?
Một studio muốn dùng một scene làm khuôn cho nhiều cấp độ được phát hành hàng tuần, bạn thiết kế cách tách nội dung level, dữ liệu gameplay và code để hạn chế regression như thế nào?
Một nhóm tính năng thay đổi Prefab Variant gốc và chỉ phát hiện hỏng ở level đã phát hành, bạn chọn cách kiểm tra ảnh hưởng asset và nghiệm thu nội dung trước release ra sao?
Một nhóm cập nhật Unity engine để sửa lỗi bảo mật nhưng phiên bản mới thay đổi kết quả physics trong game cũ, bạn xây kế hoạch so sánh hành vi và khả năng hoàn nguyên dự án như thế nào?
Một dự án có nhiều gói Unity Package từ bên thứ ba và gặp xung đột sau khi nâng cấp, bạn xác định cách khóa phiên bản package, tái dựng môi trường và kiểm tra tương thích như thế nào?
Một build game chạy đúng trên mạng nhưng đứng khi bắt đầu ở chế độ máy bay do service khởi tạo, bạn kiểm tra đường đi ngoại tuyến và deadline khởi động như thế nào?
Một bản phát hành dự kiến cắt nội dung qua Addressables nhưng vùng bộ nhớ cache của thiết bị gần đầy, bạn xác định cơ chế dọn cache và cách thử trường hợp không đủ chỗ như thế nào?
Một đội muốn tái hiện bug chỉ có ở bản release IL2CPP với cấu hình tối ưu, bạn chuẩn bị symbol, crash log, cấu hình build và bộ dữ liệu tái hiện như thế nào?
Một trò chơi có vật lý, animation và audio đều chạy đúng trên PC nhưng FPS giảm ở Switch hoặc thiết bị di động, bạn tổ chức quy trình profiling và thứ tự tối ưu theo platform thế nào?
Một nhóm dùng trực tiếp asset làm dữ liệu runtime và thấy kết quả Play Mode khác khi build, bạn xác định cách tái lập lifecycle của ScriptableObject và state trong phép thử như thế nào?
Một game yêu cầu giảm load time mà không được tăng đỉnh RAM khi chuyển scene, bạn đề xuất phép đo và thứ tự nạp giải phóng tài nguyên có thể đối chứng như thế nào?
Một đội vừa hoàn thành dự án Unity với nhiều scene và hệ thống chung, bạn xây checklist cuối gồm trạng thái prefab, test trên target, hiệu năng, build reproducibility và bàn giao hỗ trợ như thế nào?
