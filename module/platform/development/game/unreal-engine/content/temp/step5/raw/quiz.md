1. Trong Unreal Engine, đối tượng nào phù hợp để đặt một chiếc cửa tương tác có vị trí riêng trong màn chơi?
A. ActorComponent chỉ lưu trạng thái của cửa
B. Actor có Transform và đặt được trong Level
C. GameInstance giữ vị trí cho từng chiếc cửa
D. GameMode tạo hình học cửa trên các máy khách
Đáp án đúng: B

2. Muốn bổ sung điểm máu cho nhiều loại Actor mà không kế thừa một lớp nhân vật chung, cách nào phù hợp?
A. Đặt mọi biến máu vào GameMode của bản đồ
B. Dùng Material Instance lưu máu của từng Actor
C. ActorComponent chứa logic máu tái sử dụng
D. Tạo một Level Blueprint quản lý máu mọi Actor
Đáp án đúng: C

3. Một camera phải gắn theo vị trí tay nhân vật và thay đổi khi tay di chuyển, loại component nào đáp ứng quan hệ Transform?
A. DataAsset dùng để gắn camera trong Level
B. SceneComponent gắn vào cây Transform của Actor
C. ActorComponent không có Transform riêng
D. GameState chứa Transform của camera theo lớp
Đáp án đúng: B

4. Khi thay đổi giá trị mặc định trong Blueprint class của một Actor, điều gì cần phân biệt trong quá trình kiểm tra?
A. Giá trị trong GameMode và trong bộ lọc va chạm
B. Giá trị trong vật liệu và shader được biên dịch
C. Giá trị mặc định và override trên từng instance
D. Giá trị trong Niagara emitter và GPU buffer
Đáp án đúng: C

5. Trong lớp C++ của Unreal, một thuộc tính cần xuất hiện trong hệ thống reflection và editor, khai báo nào thường được sử dụng?
A. Hàm static C++ không đăng ký reflection
B. Tên biến có tiền tố Editor mà không dùng macro
C. UPROPERTY và specifier hỗ trợ reflection
D. Biến thành viên C++ thuần không có macro
Đáp án đúng: C

6. Một hàm C++ muốn cho phép gọi trực tiếp từ Blueprint graph, cách đánh dấu nào phù hợp?
A. Biến global không thuộc một UObject
B. UFUNCTION với BlueprintCallable cho hàm
C. UPROPERTY với specifier EditDefaultsOnly
D. UCLASS với specifier NotBlueprintType
Đáp án đúng: B

7. Nhà phát triển muốn Blueprint con tự cài đặt phản ứng khi một sự kiện C++ xảy ra, loại khai báo nào phù hợp?
A. UFUNCTION dạng BlueprintImplementableEvent
B. Khai báo một thuộc tính UPROPERTY chỉ đọc
C. Khai báo constructor C++ chỉ chạy khi đóng gói
D. Khai báo tham số trong file DefaultEngine.ini
Đáp án đúng: A

8. Một tính năng gameplay có phần tính toán chung bằng C++ và tinh chỉnh hành vi theo từng nhân vật bằng Blueprint, cấu trúc nào phù hợp?
A. Mỗi nhân vật dùng một bản GameMode khác nhau
B. Blueprint dẫn xuất từ lớp C++ cơ sở chung
C. Material graph chạy toàn bộ quy tắc tương tác
D. Level Blueprint chứa toàn bộ mã cho mỗi nhân vật
Đáp án đúng: B

9. Một Actor cần bắt đầu đăng ký xử lý sự kiện sau khi vào thế giới chơi, mốc vòng đời nào thường phù hợp?
A. BeginPlay khi gameplay của Actor bắt đầu
B. EndPlay khi Actor đã rời khỏi thế giới
C. Constructor cho mọi tương tác khi đã chơi
D. OnConstruction thay cho mọi sự kiện runtime
Đáp án đúng: A

10. Một nhà thiết kế thay đổi chiều dài cầu thang trong Details panel và muốn xem hình học dựng lại ngay trong editor, cơ chế nào phù hợp?
A. Construction Script cập nhật trong editor
B. Event Tick chỉ chạy trong bản đóng gói Shipping
C. GameMode quản lý vertex của mọi bản đồ khác
D. Animation Montage xây lại hình học tĩnh của Level
Đáp án đúng: A

11. Nhân vật chạy nhanh hơn trên máy 120 FPS so với 30 FPS vì vị trí tăng cùng lượng mỗi Tick, cách tính nào giảm phụ thuộc FPS?
A. Dùng cùng bước vị trí và bỏ qua thời gian khung
B. Dịch chuyển theo tốc độ nhân Delta Seconds
C. Chuyển vị trí sang GameState sau mỗi khung hình
D. Tăng số lần Tick để cân bằng giữa hai máy
Đáp án đúng: B

12. Một cơ chế hồi máu định kỳ mỗi giây không cần cập nhật ở mọi frame, giải pháp nào phù hợp hơn việc luôn Tick?
A. GameInstance đồng bộ mỗi lần render GPU
B. Timer định kỳ để gọi xử lý hồi máu
C. Tick chạy mỗi frame để đếm sự kiện
D. Construction Script chạy mỗi lần cập nhật
Đáp án đúng: B

13. Trong game có máy chủ, thành phần Gameplay Framework nào thường giữ quy tắc trận đấu có tính thẩm quyền trên server?
A. GameState chỉ tồn tại trên một client
B. PlayerController của từng client thay GameMode
C. GameMode giữ các quy tắc trận trên server
D. HUD là lớp xử lý luật cho cả máy chủ
Đáp án đúng: C

14. Một trận nhiều người cần hiển thị đồng hồ trận và điểm số chung cho các client, loại framework nào phù hợp lưu trạng thái chia sẻ?
A. GameState chứa trạng thái trận được replicate
B. Level Blueprint tự động replicate mọi biến
C. GameInstance replicate toàn bộ trạng thái trận
D. GameMode lưu dữ liệu chỉ có trên các client
Đáp án đúng: A

15. Trong trò chơi nhiều người, lớp nào gắn với người chơi để xử lý input và điều khiển Pawn đang được sở hữu?
A. NiagaraSystem xử lý input của người chơi
B. GameState gửi input trực tiếp vào mọi Pawn
C. PlayerController xử lý input và possess Pawn
D. GameMode thay cho controller ở tất cả client
Đáp án đúng: C

16. Khi Pawn bị phá hủy rồi người chơi respawn, điểm số cá nhân cần tiếp tục có mặt trên các máy liên quan; nơi lưu nào phù hợp?
A. CharacterMovementComponent lưu điểm trận
B. AnimInstance chứa điểm như một bone attribute
C. Level Sequence lưu điểm cho từng controller
D. PlayerState giữ điểm sau khi Pawn bị thay thế
Đáp án đúng: D

17. Nhân vật humanoid cần đi bộ, nhảy và xử lý va chạm di chuyển tiêu chuẩn, lựa chọn nào phù hợp hơn Pawn trống?
A. PlayerState điều khiển trực tiếp capsule va chạm
B. Character với CharacterMovementComponent
C. GameInstance tạo vận tốc vật lý cho nhân vật
D. Pawn cơ sở tự có đầy đủ di chuyển đi bộ
Đáp án đúng: B

18. Một người chơi vừa điều khiển xe vừa có thể chuyển sang nhân vật đi bộ, hành vi của PlayerController cần sử dụng gì?
A. Nạp lại toàn bộ GameInstance mỗi lần chuyển
B. Thay DefaultGameMode sau mỗi lượt chuyển
C. Đổi Niagara emitter theo trạng thái bàn phím
D. Possess Pawn tương ứng khi đổi đối tượng
Đáp án đúng: D

19. Một nút điều khiển có thể gán phím khác nhau cho gameplay và menu, thành phần của Enhanced Input giúp kích hoạt bộ ánh xạ theo ngữ cảnh là gì?
A. Level Sequence gắn phím cho từng camera
B. Animation Blueprint thay thế Input Action
C. Input Mapping Context áp vào Local Player
D. Collision Channel chứa phím của từng thiết bị
Đáp án đúng: C

20. Một Input Action chỉ được kích hoạt khi giữ phím đủ khoảng thời gian thay vì nhấn tức thời, nên cấu hình phần nào?
A. Input Trigger quy định điều kiện giữ phím
B. GameMode quy định key binding của mọi client
C. NavMesh giới hạn thời gian người dùng nhấn
D. Input Modifier chỉ chuyển tọa độ thế giới
Đáp án đúng: A

21. Một thanh máu UMG không nên truy vấn máu bằng binding mỗi frame nếu giá trị hiếm khi đổi, phương án cập nhật nào phù hợp?
A. Tính máu bằng Material graph của giao diện
B. Đặt một Blueprint Tick cho từng widget con
C. Đọc lại toàn bộ Actor trong mỗi Paint call
D. Cập nhật widget qua sự kiện thay đổi máu
Đáp án đúng: D

22. Trong game nhiều người, client gửi yêu cầu bắn và máy chủ phải quyết định kết quả gây sát thương, luồng nào phù hợp?
A. Server RPC nhận yêu cầu và xác thực hit
B. Client tự trừ máu mục tiêu rồi gửi kết quả
C. Multicast RPC do client gọi để sửa mọi máu
D. UI widget gửi damage cho tất cả client khác
Đáp án đúng: A

23. Một biến máu được máy chủ cập nhật và cần phản ánh ở client khi replicate, cấu hình nào phù hợp?
A. Biến static C++ không thuộc trạng thái Actor
B. Tham số material thuần không có liên kết
C. Thuộc tính chỉ EditAnywhere tại bản local
D. Biến replicated chỉ được server cập nhật
Đáp án đúng: D

24. Để tránh client gian lận bằng cách gửi điểm sát thương tùy ý, máy chủ cần xác thực điều gì khi xử lý hành động?
A. Chỉ độ phân giải hình ảnh khi gửi yêu cầu
B. Chỉ màu hiệu ứng được chọn trong Niagara
C. Điều kiện hợp lệ của hành động gây sát thương
D. Chỉ FPS báo về trong widget của người chơi
Đáp án đúng: C

25. Một vùng nhặt vật phẩm chỉ cần biết khi nhân vật bước vào mà không cần phản ứng vật lý đẩy ra, cấu hình collision nào phù hợp?
A. Blocking Hit đẩy nhân vật khỏi vùng nhặt
B. No Collision nhưng tự sinh overlap events
C. Overlap events trên vùng trigger phù hợp
D. Physics Constraint buộc hai Actor dính nhau
Đáp án đúng: C

26. Một viên đạn va vào tường và trò chơi cần thông tin điểm chạm cùng normal của bề mặt, cơ chế nào phù hợp?
A. Animation Notify xác định normal của tường
B. GameState phát hiện điểm tiếp xúc trên GPU
C. Overlap event mặc định cho đầy đủ hit impulse
D. Blocking Hit cho thông tin điểm tiếp xúc
Đáp án đúng: D

27. Nhân vật muốn tương tác với vật trước mặt trong phạm vi ba mét mà không cần tạo projectile, công cụ nào thường phù hợp?
A. Animation Blueprint trả điểm giao của ray
B. Line Trace theo hướng nhìn và kênh collision
C. Level Streaming chọn Actor gần camera nhất
D. Niagara GPU particle tự định danh Actor nhìn
Đáp án đúng: B

28. NPC đi tới một vị trí trên mặt đất nhưng AI MoveTo thất bại ở vùng chưa được dựng dữ liệu điều hướng, cần kiểm tra gì?
A. NavMesh có bao phủ vùng đi và điểm đích
B. Material Instance có thiết lập màu đường đi
C. GameInstance đã lưu lại transform của NPC
D. World Partition đã tạo đủ texture streaming
Đáp án đúng: A

29. Behavior Tree cần ghi nhớ mục tiêu hiện tại cho nhiều task lựa chọn hành động, thành phần nào phù hợp?
A. Blackboard lưu mục tiêu và trạng thái AI
B. Niagara Parameter Collection lưu mục tiêu
C. Texture Parameter lưu key phục vụ tìm đường
D. GameMode lưu biến tạm của từng task NPC
Đáp án đúng: A

30. Một thế giới mở cần tải và dỡ cell theo vị trí người chơi để giới hạn bộ nhớ ở Unreal Engine 5, hệ thống nào phù hợp?
A. ActorComponent tự đóng gói từng phần Level
B. GameMode nạp lại bản đồ khi người chơi đi xa
C. World Partition nạp và dỡ cell theo vị trí
D. Anim Montage quản lý vùng địa hình lân cận
Đáp án đúng: C

31. Nhà thiết kế muốn bật nhóm vật thể trang trí theo các tình huống của màn chơi mà không xóa Actor, tính năng nào phù hợp?
A. Data Layers quản lý nhóm Actor trong Level
B. Input Mapping Context bật nội dung Level
C. Animation Sync Group thay lớp cảnh vật
D. Shader permutation quyết định spawn Actor
Đáp án đúng: A

32. Trong màn chơi có hàng nghìn đèn đường dùng cùng một static mesh, cách hiển thị nào giúp giảm số lần gọi vẽ?
A. Gắn Dynamic Material Instance cho mỗi đèn
B. Đổi toàn bộ đèn thành widget giao diện 3D
C. Tạo một Skeletal Mesh cho mỗi cột đèn riêng
D. Instanced Static Mesh cho mesh lặp lại
Đáp án đúng: D

33. Một vật thể xa camera được thay bằng mô hình ít tam giác hơn khi dùng nhiều LOD, mục tiêu chính của LOD là gì?
A. Giảm mức chi tiết hình học theo khoảng cách
B. Tăng số draw call khi vật thể ở gần camera
C. Giữ số tam giác cố định cho mọi khoảng cách
D. Tăng chất lượng collision tự động ở mọi LOD
Đáp án đúng: A

34. Một asset có hình học tĩnh rất chi tiết và pipeline đã bật Nanite, lợi ích nào phù hợp nhất với lựa chọn công nghệ?
A. Tự thay Animation Blueprint cho nhân vật Skeletal
B. Tự chuyển mọi shader trong dự án sang unlit
C. Tự tạo collision chính xác cho mọi Physics Asset
D. Nanite thích ứng chi tiết hình học theo góc nhìn
Đáp án đúng: D

35. Mười Actor cần đổi màu khác nhau nhưng cùng dùng một bộ shader gốc, cách tổ chức material nào phù hợp?
A. Chỉ thay giá trị trong Level Blueprint mỗi Tick
B. Material Instance dùng chung shader và thay màu
C. Tạo riêng Niagara System cho màu của từng Actor
D. Mỗi Actor bắt buộc dùng một material graph khác
Đáp án đúng: B

36. Màn chơi dùng nguồn sáng động và cần ánh sáng gián tiếp thay đổi khi mở cửa, hệ thống Unreal Engine nào phù hợp nếu nền tảng hỗ trợ?
A. Niagara Emitter thay toàn bộ nguồn gián tiếp
B. Lightmap tĩnh tự cập nhật sau mọi thay đổi
C. LOD tự tính ánh sáng phản xạ theo cửa
D. Lumen hỗ trợ global illumination động
Đáp án đúng: D

37. Một hiệu ứng vụ nổ cần phối hợp nhiều bộ phát hạt có thời gian và dạng hạt khác nhau, cấu trúc Niagara nào phù hợp?
A. Niagara Emitter duy nhất thay toàn bộ map
B. Material Instance trực tiếp điều khiển mọi Actor
C. Animation Blueprint gắn vào static mesh cảnh
D. Niagara System gồm các Emitter phối hợp
Đáp án đúng: D

38. Hiệu ứng hàng vạn hạt không cần từng hạt tương tác gameplay phức tạp, cân nhắc nào phù hợp khi chọn Niagara simulation?
A. GPU simulation có thể cập nhật GameMode trực tiếp
B. CPU simulation không có chi phí trên game thread
C. GPU simulation cho hiệu ứng không cần CPU xử lý
D. CPU simulation luôn nhẹ hơn ở mọi thiết bị
Đáp án đúng: C

39. Khi hiệu ứng Niagara bị tăng số hạt vượt dự kiến và giảm tốc độ hiển thị, phép đo nào nên làm trước để xác định nút thắt?
A. Chỉ giảm số widget của menu chính
B. Đo số hạt, overdraw và thời gian GPU
C. Chỉ thay trạng thái GameMode ở mỗi lần bắn
D. Chỉ tăng Tick Rate của toàn bộ hệ thống
Đáp án đúng: B

40. Nhân vật cần chuyển mượt giữa đi, chạy và đứng dựa trên vận tốc trong lúc chơi, cơ chế nào phù hợp?
A. Level Sequence cố định cho mọi lần di chuyển
B. Niagara System dùng timeline chuyển động
C. GameState điều khiển trực tiếp các bone pose
D. Animation Blueprint dùng state machine và blend
Đáp án đúng: D

41. Một đòn đánh có chuỗi chuyển động cần phát đúng thời điểm theo sự kiện gameplay và có đoạn combo, cơ chế nào phù hợp?
A. Animation Montage sử dụng section cho combo
B. Level Streaming nạp thêm animation frame
C. ActorComponent thay thế toàn bộ Skeletal Mesh
D. Material Instance với màu tham số theo thời gian
Đáp án đúng: A

42. Nhân vật bị trượt tại chỗ vì animation có dịch chuyển gốc không được áp dụng đúng, khái niệm nào cần kiểm tra?
A. Niagara Spawn Rate của hiệu ứng bước chân
B. Root Motion và dịch chuyển từ animation
C. Texture Streaming và mipmap của nhân vật
D. World Partition và cỡ cell trong bản đồ
Đáp án đúng: B

43. Đòn đánh cần kích hoạt kiểm tra va chạm đúng tại khung animation lưỡi kiếm tiếp xúc, thành phần nào phù hợp?
A. Input Mapping Context đổi phím giữa combo
B. Animation Notify đánh dấu thời điểm xử lý
C. Lightmass Volume đặt giới hạn va chạm tay
D. Level Sequence quản lý mọi lần đánh theo Tick
Đáp án đúng: B

44. Bộ animation được tạo cho bộ xương A cần dùng trên nhân vật có bộ xương B với tỷ lệ khác, công cụ nào hỗ trợ?
A. IK Retargeter để chuyển động giữa skeleton
B. Niagara Emitter điều chỉnh transform của mesh
C. Collision Channel ánh xạ rig giữa hai Skeleton
D. Material Instance đồng bộ độ dài bone tự động
Đáp án đúng: A

45. Trong lúc blending giữa chạy và đi, chân nhân vật trượt vì hai vòng bước không cùng pha, kỹ thuật nào cần xem xét?
A. Lightmap Streaming theo vị trí chân người
B. GameMode tái tạo animation ở mỗi Tick
C. World Partition đổi cell khi chân chạm đất
D. Sync Groups và marker đồng bộ pha hoạt ảnh
Đáp án đúng: D

46. Khi một cảnh có CPU game thread cao nhưng GPU còn nhiều dư địa, công cụ Unreal nào giúp tìm hàm chiếm thời gian?
A. Niagara System tự kết luận bottleneck game thread
B. Material Editor chỉ thống kê số package cook
C. Unreal Insights trace thời gian CPU theo hàm
D. World Partition tự lập báo cáo mọi lambda
Đáp án đúng: C

47. Nhóm kiểm thử muốn biết frame đang nghẽn Game thread, Render thread hay GPU, thống kê nhanh nào phù hợp?
A. stat unit đo thời gian Game, Draw và GPU
B. stat memory chỉ hiển thị bộ nhớ vật lý
C. stat streaming chỉ hiện trạng thái texture pool
D. stat fps chỉ hiện tổng số khung hình theo giây
Đáp án đúng: A

48. Một trò chơi đặt mục tiêu 60 FPS ổn định, ngân sách thời gian trung bình cho mỗi khung hình xấp xỉ bao nhiêu?
A. Khoảng 25,0 mili giây trên mỗi khung hình
B. Khoảng 16,7 mili giây trên mỗi khung hình
C. Khoảng 33,3 mili giây trên mỗi khung hình
D. Khoảng 8,3 mili giây trên mỗi khung hình
Đáp án đúng: B

49. Một màn chơi bị giật khi mở menu lần đầu vì tải asset đồng bộ ở game thread, giải pháp nào đáng thử?
A. Dùng hard reference cho mọi asset trong menu
B. Gọi tải đồng bộ trước mỗi lần widget vẽ
C. Tăng Tick Frequency của mọi Actor trong Level
D. Tải bất đồng bộ các asset từ soft reference
Đáp án đúng: D

50. C++ Unreal giữ con trỏ UObject nhưng hệ thống gom rác không thấy tham chiếu cần giữ, cách khai báo nào phù hợp?
A. Giữ địa chỉ UObject chỉ trong biến local tạm
B. Đổi tên UObject thành tên asset có tiền tố BP
C. UPROPERTY hoặc reference được engine quản lý
D. Con trỏ thô C++ không có tham chiếu được quản lý
Đáp án đúng: C

51. Một dự án chạy đúng trong PIE nhưng khi cook báo thiếu map phụ và asset được tải theo tên chuỗi, kiểm tra nào phù hợp?
A. Kiểm tra map được cook và asset reference
B. Tăng số lượng Niagara System được đóng gói
C. Chỉ mở lại editor để chạy PIE thêm một lần
D. Đổi DefaultPawnClass của bản đồ khởi đầu
Đáp án đúng: A

52. Nhóm phát triển cần gỡ lỗi chi tiết ở môi trường thử nghiệm nhưng bản phân phối cuối không nên mang cùng mức debug, cấu hình build nào phù hợp?
A. Shipping để có nhiều công cụ debug hơn Development
B. DebugGame dùng như build phát hành cuối cho khách
C. Development khi thử, Shipping khi phát hành
D. Editor build thay mọi dạng package chạy độc lập
Đáp án đúng: C

53. Một gói game chạy trên Windows nhưng thất bại khi đóng gói cho Android, bước nào nên kiểm tra đầu tiên?
A. Chỉ tăng số Actor trong màn chơi thử
B. Chỉ bật thêm logging của widget trên Windows
C. Đổi toàn bộ Blueprint thành Level Sequence
D. Target platform, SDK và công cụ đóng gói
Đáp án đúng: D

54. Một trò chơi có logic hoạt động trong PIE nhưng bị lỗi ở bản packaged chạy trên máy sạch, cách kiểm thử nào có giá trị nhất?
A. Chỉ kiểm tra kích thước file .uproject
B. Chỉ chạy PIE với tài khoản tác giả dự án
C. Test bản packaged trên máy không có editor
D. Chỉ đo FPS của viewport trong editor
Đáp án đúng: C

55. Một lỗi gameplay xuất hiện lại sau khi tích hợp hai Blueprint, quy trình kiểm tra nào giúp ngăn tái phát về sau?
A. Chỉ chụp ảnh Blueprint trước khi sửa node
B. Functional test kiểm tra lỗi được tái hiện
C. Chỉ tăng số câu lệnh Print String trong Tick
D. Chỉ bỏ qua test vì PIE đã chạy được một lần
Đáp án đúng: B

56. Một module C++ Unreal dùng API của module khác nhưng biên dịch chỉ đạt trên máy đã có cache, nơi nào cần rà cấu hình dependency?
A. World Settings lưu toàn bộ thư viện liên kết
B. Niagara System bổ sung dynamic module package
C. GameMode Blueprint chứa tên của module C++
D. File Build.cs và danh sách dependency module
Đáp án đúng: D
