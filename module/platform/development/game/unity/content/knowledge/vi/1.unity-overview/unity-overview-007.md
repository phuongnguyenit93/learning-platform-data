# Xác định thiết bị đích, quy mô dự án và ngân sách hiệu năng

Một trò chơi Unity có thể chạy trên nhiều nền tảng, nhưng một scene, prefab hoặc hiệu ứng chạy mượt trên máy phát triển chưa chắc phù hợp với điện thoại, trình duyệt hay thiết bị thực tế ảo. Trước khi xây dựng gameplay và sản xuất hàng loạt tài nguyên, nhóm phát triển cần trả lời ba câu hỏi: **trò chơi phải chạy trên thiết bị nào, ở quy mô tải nào và đạt mức hiệu năng nào?** Ba câu trả lời này tạo thành cơ sở cho lựa chọn kỹ thuật, phân công sản xuất và kiểm thử.

Trong bài này, *thiết bị đích* là nhóm thiết bị mà trò chơi cam kết hỗ trợ; *quy mô dự án* là phạm vi nội dung và độ phức tạp **đồng thời xuất hiện khi chạy**; *ngân sách hiệu năng* là các giới hạn đo được dành cho thời gian xử lý, bộ nhớ, tải tài nguyên và những yếu tố ảnh hưởng trực tiếp đến trải nghiệm. Các con số trong ví dụ là **giả định lập kế hoạch**, không phải yêu cầu cố định của Unity hay của một loại điện thoại cụ thể.

## 1. Xác định thiết bị đích trước khi chọn giải pháp kỹ thuật

### 1.1. Phân biệt nền tảng, cấu hình và thiết bị kiểm thử

Nói “làm game cho Android” hoặc “làm game PC” mới xác định **nền tảng phát hành**, chưa xác định đầy đủ thiết bị đích. Trong cùng một nền tảng, khả năng xử lý GPU, dung lượng RAM khả dụng, độ phân giải, tốc độ làm tươi và mức tản nhiệt có thể khác nhau rất lớn.

Cần ghi ít nhất ba mức thông tin:

1. **Nền tảng phát hành:** Android, iOS, Windows/macOS/Linux, Web, console hoặc XR; xác định cả phương thức phân phối và các yêu cầu kỹ thuật tương ứng.
2. **Nhóm thiết bị tối thiểu và khuyến nghị:** mô tả cấu hình dự kiến đáp ứng được trải nghiệm tối thiểu và cấu hình có thể bật chất lượng cao hơn. Những mức này chỉ được công bố sau khi thử nghiệm thực tế.
3. **Thiết bị kiểm thử đại diện:** chọn các máy cụ thể để đo, gồm máy ở sát mức tối thiểu, máy phổ biến trong tệp người chơi và máy mạnh hơn để kiểm tra khả năng mở rộng.

| Bối cảnh phát hành | Điều cần chốt sớm | Tác động đến thiết kế Unity |
| --- | --- | --- |
| Mobile (Android/iOS) | Phân khúc CPU/GPU, RAM khả dụng, màn hình, pin, nhiệt độ, cảm ứng | Chất lượng texture, ánh sáng, hiệu ứng trong suốt, giao diện, mức giảm chất lượng khi máy nóng |
| PC | Dải GPU/CPU, độ phân giải, màn hình 60–144 Hz hoặc hơn, bàn phím/chuột/tay cầm | Quality Settings, độ phân giải nội bộ, cấu hình đồ họa, khả năng mở rộng của scene |
| Web | Trình duyệt, bộ nhớ và giới hạn môi trường chạy, thời gian tải qua mạng | Kích thước bản tải, nén tài nguyên, cấp phát bộ nhớ, thời gian khởi động |
| Console | Phần cứng và yêu cầu kỹ thuật của nền tảng đã chọn | Cấu hình render, đầu vào, giới hạn bộ nhớ và quy trình đo trên phần cứng phát hành |
| XR/VR | Thiết bị đeo, tần số hiển thị, độ trễ đầu-cuối, hai mắt, phương thức điều khiển | Ngân sách khung hình nghiêm ngặt, độ ổn định frame time, tối ưu rendering cho XR |

Trong phiếu thiết bị đích, nên ghi rõ: hệ điều hành và phiên bản tối thiểu dự kiến, CPU/GPU hoặc dòng thiết bị đại diện, RAM, dung lượng cài đặt, độ phân giải/chế độ hiển thị, tần số màn hình, phương thức điều khiển, yêu cầu kết nối mạng và API đồ họa tương thích. **Không suy ra máy sẽ chạy tốt chỉ từ dung lượng RAM hoặc tên chip**; phải kiểm chứng bằng build chạy trên phần cứng tương ứng.

### 1.2. Định nghĩa trải nghiệm tối thiểu

Với mỗi phân khúc thiết bị, trả lời cụ thể:

- Mục tiêu là 30, 60, 90 FPS hay mức khác? Mục tiêu đó có phù hợp với màn hình và tính chất trò chơi không?
- Độ phân giải hiển thị và độ phân giải render nội bộ dự kiến là bao nhiêu? Có cho phép thay đổi *render scale* không?
- Điều gì bắt buộc giữ nguyên (ví dụ khả năng đọc UI, phản hồi điều khiển, tốc độ mô phỏng gameplay), điều gì được phép giảm (bóng đổ, hạt, hiệu ứng hậu kỳ, mật độ trang trí)?
- Trò chơi cần hoạt động ổn định trong bao lâu khi chơi liên tục, kể cả khi thiết bị nóng lên?
- Người chơi được phép chờ bao lâu khi khởi động, chuyển scene, tải màn hoặc tải nội dung qua mạng?

Một bộ yêu cầu tốt có thể kiểm thử được. “Chạy mượt trên điện thoại” không đo được; “trên các máy Android đại diện đã chọn, chế độ chất lượng thấp đạt frame time p95 không quá 33,33 ms khi chiến đấu 15 phút” là một tiêu chí có thể xác nhận hoặc bác bỏ.

## 2. Xác định quy mô dự án theo tải xảy ra trong lúc chơi

Quy mô không chỉ là tổng số scene, số dòng C# hay số prefab lưu trong thư mục. Điều trực tiếp ảnh hưởng đến hiệu năng là **số đối tượng đang hoạt động, dữ liệu đang cư trú trong bộ nhớ và lượng công việc phải xử lý trong một thời điểm**.

Để mô tả quy mô, lập bản kiểm kê theo các chiều sau:

| Chiều quy mô | Câu hỏi cần trả lời | Rủi ro hiệu năng thường gặp |
| --- | --- | --- |
| Scene và thế giới | Bao nhiêu scene; kích thước cảnh lớn nhất; có tải cộng dồn/additive hay streaming không? | Đỉnh bộ nhớ khi chuyển scene, thời gian tải và giải phóng tài nguyên |
| GameObject/prefab | Tối đa bao nhiêu đối tượng hoạt động cùng lúc; bao nhiêu đối tượng sinh/hủy mỗi giây? | Quá nhiều lệnh `Update`, chi phí Instantiate/Destroy, giật do GC |
| Render | Bao nhiêu renderer, vật liệu, nguồn sáng, bóng đổ, particle và lớp UI xuất hiện đồng thời? | CPU render thread, GPU fill rate, overdraw, draw call, shader phức tạp |
| Vật lý | Bao nhiêu Rigidbody, Collider, raycast hoặc va chạm trong cảnh đông nhất? | Tăng thời gian cho bước vật lý, phát sinh điểm nghẽn CPU |
| Tài nguyên | Kích thước texture, mesh, animation, âm thanh; loại nào cần giữ cùng lúc? | Vượt ngân sách bộ nhớ, tải chậm, giật khi nạp hoặc giải nén |
| Hệ thống | AI, lưu game, mạng, analytics, UI, âm thanh, nội dung tải thêm | Chi phí CPU nền, I/O, cấp phát và đồng bộ dữ liệu |

Đặc biệt, cần định nghĩa **tình huống tải cao nhất có thể xảy ra hợp lệ** (*worst plausible gameplay*): chẳng hạn cảnh chiến đấu có nhiều kẻ địch, projectile, hiệu ứng và UI cùng xuất hiện; hoặc lúc chuyển scene cần giữ tạm cả nội dung cũ lẫn mới. Tình huống này là cơ sở thiết kế benchmark, thay vì chỉ đo màn hình menu hoặc scene trống.

Có thể mô tả dự án qua ba lớp quy mô để tránh nhầm lẫn:

- **Quy mô nội dung:** tổng số màn chơi, môi trường, prefab, bản địa hóa, âm thanh, video và dung lượng build.
- **Quy mô tức thời:** số đối tượng, hệ thống và tài nguyên cùng hiện diện tại một thời điểm; đây thường là nguồn chi phí mỗi frame và đỉnh bộ nhớ.
- **Quy mô phát triển:** số người cùng làm, số biến thể tài nguyên, tần suất cập nhật, quy trình build và kiểm thử; lớp này ảnh hưởng tới khả năng giữ ngân sách khi dự án tăng nội dung.

Ví dụ: game 2D có 100 màn chơi nhỏ có thể nhẹ hơn game 3D chỉ có một bản đồ rất rộng, nhiều nguồn sáng và hàng trăm NPC. Vì thế, không kết luận dự án “nhẹ” hay “nặng” chỉ dựa vào số màn chơi.

## 3. Chuyển mục tiêu FPS thành ngân sách thời gian khung hình

Trong Unity, mỗi khung hình có giới hạn thời gian để cập nhật logic, vật lý, animation, UI và chuẩn bị/hiển thị hình ảnh. Với mục tiêu (F) FPS, thời gian lý thuyết cho mỗi frame là:

\[
T_{frame}=\frac{1000}{F}\ \text{(ms)}
\]

| Mục tiêu | Thời gian mỗi frame | Bối cảnh thường cân nhắc |
| ---: | ---: | --- |
| 30 FPS | 33,33 ms | Trò chơi mobile ưu tiên tiết kiệm pin hoặc phần cứng hạn chế |
| 60 FPS | 16,67 ms | Nhiều trò chơi hành động, mobile/PC với màn hình 60 Hz |
| 90 FPS | 11,11 ms | Thiết bị/màn hình hỗ trợ 90 Hz, một số trường hợp XR |
| 120 FPS | 8,33 ms | Thiết bị hỗ trợ 120 Hz, gameplay nhạy với độ trễ |

**Frame time** là thời gian thực tế cho một khung hình; FPS là tốc độ tương ứng. Khi đánh giá độ ổn định, phân bố frame time thường hữu ích hơn FPS trung bình. Ví dụ, cùng đạt trung bình gần 60 FPS nhưng một game liên tục có frame 30–50 ms sẽ tạo cảm giác giật hơn game có các frame gần 16,67 ms.

Các chỉ số nên theo dõi:

- **Trung vị (p50):** một nửa số frame có thời gian không vượt mức này.
- **p95:** 95% số frame có thời gian không vượt mức này; giúp nhìn thấy các frame chậm thường xuyên.
- **p99 và frame dài nhất:** phát hiện các đợt giật hiếm hoặc spike lớn; cần đọc cùng thời điểm xảy ra sự kiện trong game.
- **CPU main thread, render thread và GPU frame time:** phân biệt giới hạn nằm ở gameplay/vật lý, chuẩn bị render hay xử lý đồ họa.

CPU và GPU có thể thực hiện công việc theo cơ chế pipeline/chồng lấp. Vì vậy **không cộng máy móc** “CPU 12 ms + GPU 12 ms = frame 24 ms”. Mỗi phần có giới hạn riêng, còn frame time thực đo chịu ảnh hưởng của đồng bộ, giới hạn tần số hiển thị, các luồng và thời gian chờ. Khi CPU và GPU đều dưới ngưỡng mà frame vẫn chậm, cần kiểm tra điểm chờ/đồng bộ và cách công cụ đo báo cáo số liệu.

Không phân bổ toàn bộ 16,67 ms cho một hệ thống. Phải dành **headroom** cho biến động tải, hệ điều hành, render và việc thêm nội dung. Ví dụ, với mục tiêu 60 FPS, có thể tạm đặt mức p95 cho main thread và GPU khoảng **12 ms mỗi phần**, rồi điều chỉnh theo kết quả thực tế. Đây là *mức mục tiêu nội bộ*, không phải bảo đảm rằng toàn frame sẽ đạt 16,67 ms.

Lưu ý: `Application.targetFrameRate` và `QualitySettings.vSyncCount` có thể ảnh hưởng tới tốc độ xuất frame theo nền tảng; chúng **không làm giảm chi phí tính toán** của một scene vốn đang quá tải. Cần đo hiệu năng trong build và cấu hình đồng bộ màn hình thực tế, không coi việc đặt target FPS là thao tác tối ưu hóa.

## 4. Phân rã ngân sách hiệu năng thành các chỉ tiêu có chủ sở hữu

Một ngân sách thực tế nên bao trùm nhiều tài nguyên hơn FPS. Ít nhất cần các nhóm sau:

| Ngân sách | Cách đo | Điều cần quan tâm |
| --- | --- | --- |
| Thời gian CPU | Unity Profiler → CPU Usage/Timeline, marker ở logic trọng yếu | Main thread, render thread, vật lý, script, UI, GC và điểm chờ |
| Thời gian GPU | GPU profiler/công cụ đồ họa phù hợp với thiết bị; Rendering và Frame Debugger để truy nguyên | Shader, bóng, overdraw, fill rate, độ phân giải, post-processing |
| Bộ nhớ khi chạy | Unity Memory Profiler và số liệu bộ nhớ tiến trình/hệ điều hành trên thiết bị | Texture, mesh, âm thanh, managed/native memory, render target, đỉnh khi chuyển scene |
| Cấp phát động/GC | Profiler → GC Alloc và các đợt collection | Cấp phát lặp trong vòng lặp nóng, spike khi gom rác |
| Thời gian nạp | Đo từ thời điểm bắt đầu đến khi có thể chơi/tương tác | Khởi động, chuyển scene, streaming và I/O |
| Dung lượng | Kích thước bản cài/bản tải thực tế | Tốc độ tải, giới hạn phân phối và dung lượng lưu trữ |
| Độ bền hiệu năng | Chơi liên tục trên thiết bị thật, theo dõi frame time và nhiệt | Giảm xung do nhiệt, tiêu thụ pin, biến động sau nhiều phút |

### 4.1. Phân chia bộ nhớ theo nhóm, kèm dự phòng

Không nên đặt ngân sách bộ nhớ bằng toàn bộ RAM ghi trên thông số kỹ thuật của thiết bị: hệ điều hành, ứng dụng khác, driver và GPU cũng tiêu thụ tài nguyên. Cần kiểm tra **bộ nhớ thực tế tiến trình sử dụng, đỉnh khi tải/chuyển scene và hành vi khi áp lực bộ nhớ tăng** trên các máy đại diện.

Một bảng phân bổ sơ bộ có thể gồm texture, mesh/animation, âm thanh, bộ nhớ managed/native của hệ thống gameplay, render target/buffer và phần dự phòng. Bảng này là **mô hình lập kế hoạch**, còn số liệu Profiler có thể phân loại khác nhau: không cộng các chỉ số chồng lặp như “reserved memory” với các thành phần đã nằm trong đó.

Nếu một scene mới làm bộ nhớ tăng đột biến do cả scene cũ và mới cùng tồn tại, hãy đo **đỉnh chuyển cảnh**, không chỉ mức ổn định sau tải. Việc dùng Addressables, AssetBundles hoặc tải bất đồng bộ giúp điều khiển vòng đời tài nguyên nhưng không tự động giải quyết rò rỉ tham chiếu hoặc nội dung chưa được giải phóng.

### 4.2. Dự trù chi phí theo hệ thống

Khi gameplay đã rõ hơn, có thể giao ngân sách CPU cho logic gameplay/AI, vật lý, animation/UI và các hệ thống khác; giao ngân sách GPU cho geometry, lighting, shadow, transparency và post-processing. Người phụ trách mỗi hệ thống theo dõi thay đổi qua từng mốc build.

Ví dụ, khi profiler cho thấy AI chiếm phần lớn main thread, cách tiếp cận phù hợp là xem số NPC được tick mỗi frame, chu kỳ quyết định, truy vấn vật lý và cấp phát C#. Nếu GPU quá tải do hiệu ứng trong suốt, cần xem overdraw, particle và độ phân giải. **Chọn biện pháp theo nút thắt đã đo**, tránh tối ưu một thành phần vốn không quyết định thời gian frame.

## 5. Ví dụ xuyên suốt: lập kế hoạch cho một game Unity 3D trên Android

Giả sử một nhóm phát triển game hành động góc nhìn từ trên xuống, chơi offline trên điện thoại Android. Nhóm chọn **một mẫu máy kiểm thử đại diện thuộc phân khúc RAM 4 GiB, màn hình 1080p/60 Hz** và thêm máy ở sát cấu hình tối thiểu dự kiến. RAM 4 GiB chỉ là thuộc tính mẫu máy; không có nghĩa ứng dụng được phép chiếm 4 GiB.

Phạm vi gameplay của bản phát hành đầu tiên được chốt như sau:

- Luồng scene: Menu → Chọn màn → Trận đấu → Kết quả; có ba màn chơi sử dụng chung hệ thống điều khiển và prefab.
- Tại tình huống chiến đấu đông nhất có tối đa **35 kẻ địch**, **20 projectile**, **4 hệ particle lớn**, một camera chính và UI thông báo/HP cùng hoạt động.
- Điều khiển cảm ứng, một số hiệu ứng bóng/ánh sáng, âm thanh ngắn, lưu tiến trình cục bộ; không cần kết nối mạng trong lúc chơi.
- Chế độ mặc định hướng tới **60 FPS** trên mẫu máy đại diện; cấu hình thấp được phép giảm hiệu ứng hoặc dùng chế độ **30 FPS** sau khi thử nghiệm.

Từ giả định trên, nhóm lập **ngân sách khởi điểm**:

| Hạng mục | Mục tiêu minh họa | Cách nghiệm thu |
| --- | --- | --- |
| Frame time | p95 ≤ 16,67 ms, p99 ≤ 25 ms trong cảnh chiến đấu chuẩn | Ghi chuỗi frame time trong 15 phút chơi liên tục sau khi máy đã ổn định |
| CPU main thread | p95 ≤ 12 ms | Đo bằng Profiler trên build của máy đại diện |
| GPU | p95 ≤ 12 ms, nếu thiết bị/công cụ hỗ trợ phép đo đáng tin cậy | Dùng GPU profiling và đối chiếu frame time thực tế |
| Bộ nhớ ứng dụng | Mục tiêu lập kế hoạch ≤ 480 MiB ở trạng thái chạy; ghi riêng đỉnh chuyển scene | Memory Profiler kết hợp thông tin tiến trình trên thiết bị |
| Chuyển scene | ≤ 4 giây từ thao tác chuyển đến lúc có thể điều khiển, với tài nguyên đã có sẵn trên máy | Đo lặp lại và ghi rõ điều kiện bộ nhớ/cache |
| Chất lượng giảm tải | Gameplay, điều khiển và UI vẫn đọc được khi giảm render scale/bóng/particle | Kiểm thử trên thiết bị cấu hình thấp đã chọn |

Các con số 12 ms, 480 MiB và 4 giây **không phải giá trị chuẩn cho mọi game Android**. Chúng tạo điểm xuất phát để nhóm đo, thương lượng chất lượng hình ảnh và điều chỉnh theo phần cứng, thiết kế thực tế. Mốc p99 ≤ 25 ms cho phép một tỷ lệ nhỏ frame chậm hơn mục tiêu 60 FPS; nếu gameplay cần độ mượt nghiêm ngặt hơn thì phải siết cả p99.

Phân bổ thử cho mục tiêu bộ nhớ **480 MiB**, không tính hai lần cùng một vùng nhớ:

| Nhóm tiêu thụ | Dự kiến (MiB) |
| --- | ---: |
| Texture | 170 |
| Mesh và animation | 65 |
| Âm thanh | 40 |
| Dữ liệu gameplay, managed/native | 120 |
| Render target, buffer và tài nguyên đồ họa khác | 55 |
| Dự phòng cho dao động và nội dung tăng thêm | 30 |
| **Tổng ngân sách** | **480** |

Khi số liệu đo thực tế cho thấy texture đã chiếm 240 MiB, nhóm cần xử lý chênh lệch **70 MiB** so với mức dự kiến: kiểm tra kích thước texture sau import trên Android, mipmap, định dạng nén được thiết bị hỗ trợ, tài nguyên trùng và thời điểm unload. Không kết luận ngay phải hạ chất lượng của toàn bộ game; trước tiên xác định texture nào gây vượt ngân sách và đang được giữ vì lý do gì.

### 5.1. Kịch bản đo gắn với phạm vi thực tế

Chuẩn bị tối thiểu ba kịch bản trên **cùng một build và cấu hình chất lượng**:

1. **Màn hình tĩnh/menu:** thiết lập baseline cho CPU, GPU và bộ nhớ.
2. **Trận đấu tải cao:** tạo đúng số lượng kẻ địch, projectile, particle và UI đã mô tả; ghi frame time, CPU/GPU và GC trong nhiều phút.
3. **Chuyển scene và chơi kéo dài:** lặp lại chuyển cảnh, quan sát đỉnh bộ nhớ, thời gian tải, frame spike, nhiệt và xu hướng tăng bộ nhớ nếu có.

Ghi kèm phiên bản Unity, phiên bản build, chế độ đồ họa, độ phân giải/render scale, loại thiết bị, hệ điều hành, trạng thái pin/nhiệt và thời lượng chạy. Nhờ vậy, khi so sánh hai bản build, nhóm biết sự thay đổi xuất phát từ code/tài nguyên hay từ điều kiện đo.

## 6. Đo đúng chỗ trong Unity và điều chỉnh theo kết quả

### Bước 1 — Tạo build phù hợp với thiết bị

Chọn nền tảng trong **Build Profiles** hoặc **Build Settings** (tùy phiên bản Unity) và thiết lập Player/Quality Settings cho mục tiêu cần đo. Khi tìm nguyên nhân, có thể dùng **Development Build** và kết nối Unity Profiler vào thiết bị. Kết quả cuối cần kiểm lại trên build gần cấu hình phát hành vì công cụ debug và profiling có thể tạo thêm overhead.

### Bước 2 — Đo trên thiết bị thật

Trong **Unity Profiler**, quan sát **CPU Usage/Timeline** để xem phần thời gian thuộc script, vật lý, animation, render và GC. Kết hợp GPU profiling nếu thiết bị và công cụ hỗ trợ; dùng **Frame Debugger** để tìm draw call, hiệu ứng render, số pass và nguyên nhân overdraw khi cần. Dùng **Memory Profiler** để xem snapshot cấp phát/tài nguyên và so sánh trước–sau chuyển scene. Không dùng riêng số FPS trong Unity Editor làm bằng chứng đạt ngân sách trên mobile.

### Bước 3 — Gắn marker vào đoạn logic cần truy nguyên

Unity hỗ trợ `ProfilerMarker` để đặt tên cho vùng code C# cần quan sát. Ví dụ sau có thể gắn vào script quản lý kẻ địch; hãy thay nội dung `UpdateEnemies` bằng logic thực tế của dự án:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class EnemyDirector : MonoBehaviour
{
    private static readonly ProfilerMarker EnemyTickMarker =
        new ProfilerMarker("Gameplay.EnemyDirector.Tick");

    private void Update()
    {
        using (EnemyTickMarker.Auto())
        {
            UpdateEnemies();
        }
    }

    private void UpdateEnemies()
    {
        // Đặt logic cập nhật kẻ địch thực tế ở đây.
    }
}
```

Trong CPU Timeline, marker giúp xác định thời gian CPU dành cho vùng code được bao. Nó **không đo trực tiếp thời gian GPU** và đoạn `UpdateEnemies` trống trong ví dụ chưa tạo tải thật. Khi đo, thay bằng luồng xử lý kẻ địch đang dùng; chỉ thêm marker ở các điểm cần quan sát để tránh làm dữ liệu khó đọc.

### Bước 4 — Tìm nút thắt trước khi tối ưu

| Dấu hiệu đo được | Giả thuyết cần kiểm tra | Hướng thử nghiệm có kiểm chứng |
| --- | --- | --- |
| Main thread tăng khi thêm nhiều NPC | AI, `Update`, truy vấn vật lý hoặc GC | Giảm tần suất tính toán AI phù hợp gameplay, hạn chế cấp phát mỗi frame, dùng object pooling khi có nhiều lần sinh/hủy |
| GPU frame time tăng theo độ phân giải | Fill rate, shader, post-processing, transparency | Thử giảm render scale, overdraw, bóng đổ, particle; đo mức cải thiện từng thay đổi |
| Spike khi bắn nhiều đạn hoặc xuất hiện hiệu ứng | Instantiate/Destroy, nạp tài nguyên, GC, shader mới | Làm ấm/tải tài nguyên cần thiết, kiểm tra pooling và thời điểm phát sinh cấp phát |
| Bộ nhớ tăng sau mỗi lần chuyển scene | Tài nguyên hoặc tham chiếu còn giữ, release không đúng vòng đời | So sánh memory snapshot trước–sau, kiểm tra đối tượng sống lâu và quy trình unload/release |
| Lúc đầu đạt 60 FPS, sau 15 phút còn 40 FPS | Giảm xung do nhiệt, tích lũy tải hoặc bộ nhớ | Theo dõi frame time dài hạn, nhiệt/clock nếu có công cụ, giảm tải bền vững và thử lại |

Mỗi lần điều chỉnh nên có **một giả thuyết rõ ràng và phép đo trước/sau**. Ví dụ: “Giảm hệ particle từ bốn còn hai sẽ hạ GPU p95 ít nhất 2 ms trong cảnh chiến đấu chuẩn”. Nếu kết quả không thay đổi, quay lại profiler để tìm điểm nghẽn khác, thay vì tiếp tục cắt hiệu ứng không liên quan.

### Bước 5 — Kiểm tra tính ổn định và chất lượng trải nghiệm

Đo lặp lại trên thiết bị sát mức tối thiểu, cả lúc mới khởi chạy lẫn sau một phiên chơi đủ dài để quan sát nhiệt. Kiểm tra đồng thời thao tác cảm ứng, âm thanh, độ rõ của UI, phản hồi gameplay và chuyển scene. Nếu hệ thống chủ động dùng chế độ 30 FPS ở máy yếu, hãy lập **ngân sách 33,33 ms riêng** và bảo đảm cơ chế mô phỏng/điều khiển vẫn nhất quán; đừng xem 30 FPS là kết quả tùy tiện của việc không đạt 60 FPS.

## 7. Quản lý thay đổi quy mô mà không phá ngân sách

Ngân sách chỉ có tác dụng khi được theo dõi trong quá trình phát triển. Mỗi tính năng hoặc gói tài nguyên mới nên có ít nhất: mô tả tải đồng thời tối đa, chi phí dự kiến, người phụ trách và kịch bản đo lại. Ví dụ, yêu cầu tăng số NPC từ 35 lên 60 là **thay đổi quy mô**; trước khi chấp nhận, nhóm phải kiểm tra tải CPU, số va chạm và hiệu ứng đi kèm trong scene benchmark.

Một quy trình ngắn gọn:

1. **Chốt thiết bị và chất lượng mục tiêu** cho từng phân khúc máy.
2. **Đặt giới hạn tải đồng thời** cho scene, GameObject, vật lý, đồ họa và dữ liệu.
3. **Đặt ngân sách có số đo** cho frame time, CPU/GPU, bộ nhớ, loading và độ ổn định.
4. **Tạo scene benchmark lặp lại được**, chạy trên thiết bị thật và lưu kết quả cùng cấu hình build.
5. **Theo dõi chênh lệch** khi thêm scene, prefab, shader hoặc tính năng; điều chỉnh thiết kế hoặc ngân sách bằng quyết định có căn cứ.

Các lỗi thường gặp gồm: chỉ chọn nền tảng mà không chọn thiết bị đại diện; dùng FPS trung bình thay cho frame time và spike; đo trong Editor rồi kết luận cho mobile; xem số GameObject tổng cộng như chi phí tức thời; lấy toàn bộ RAM làm ngân sách ứng dụng; cộng CPU và GPU như các bước tuần tự; hoặc tối ưu sớm khi chưa biết nguyên nhân thực sự của frame chậm.

## 8. Thực hành và tự đối chiếu

**Đề bài.** Với game Android ở mục 5, trong cảnh chiến đấu chuẩn trên máy đại diện, phép đo cho thấy: frame time p95 = **18,2 ms**, CPU main thread p95 = **10,8 ms**, GPU p95 = **17,4 ms**, bộ nhớ ứng dụng ở trạng thái ổn định = **510 MiB**. Nhóm muốn tiếp tục giữ mục tiêu 60 FPS và ngân sách bộ nhớ 480 MiB. Hãy trả lời:

1. Những tiêu chí nào đã vượt giới hạn và vượt bao nhiêu?
2. Thành phần nào nên được điều tra đầu tiên để cải thiện frame time? Đề xuất hai thử nghiệm có thể đo lại.
3. Cần thu thập thêm điều gì trước khi khẳng định ứng dụng đáp ứng thiết bị tối thiểu?

**Gợi ý tự đối chiếu.** Frame time p95 vượt **1,53 ms** so với 16,67 ms; GPU p95 vượt **5,4 ms** so với mục tiêu GPU 12 ms; CPU main thread p95 **vẫn thấp hơn** mức 12 ms khoảng 1,2 ms. Bộ nhớ vượt **30 MiB** so với 480 MiB. Vì GPU đang gần thời gian khung hình hơn CPU, ưu tiên đo ảnh hưởng của render scale, bóng đổ, shader và particle; thử giảm riêng từng yếu tố rồi so GPU/frame p95 trong cùng cảnh. Cần xem cả đỉnh bộ nhớ khi tải/chuyển scene, p99, dữ liệu GC, thiết bị sát cấu hình tối thiểu và kết quả sau chơi kéo dài. Một lần đo trên máy đại diện chưa đủ để cam kết hỗ trợ mọi thiết bị Android có RAM tương tự.

**Kết quả cần đạt sau bài học:** người học có thể viết một bản thông số thiết bị đích, xác định tải cao nhất hợp lệ trong scene Unity, chuyển mục tiêu FPS thành giới hạn thời gian khung hình, phân bổ ngân sách CPU/GPU/bộ nhớ/loading và xây dựng phép đo trên thiết bị thật để quyết định cần tối ưu ở đâu.
