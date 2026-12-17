# Thu profile từ development build trên thiết bị đích

> **Chương:** Đo hiệu năng  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, viết C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

Một màn chơi 3D chạy mượt trong **Game view** trên máy phát triển nhưng khi chạy trên điện thoại lại giật lúc xuất hiện nhiều kẻ địch. Nhìn FPS trong Unity Editor không đủ để kết luận nguyên nhân: máy tính và điện thoại có CPU/GPU, bộ nhớ, driver và mức giới hạn nhiệt khác nhau. Editor còn chạy nhiều công cụ và có chi phí riêng. **Unity Profiler** có thể kết nối với một **Development Build** đang chạy trên thiết bị thực để thu mẫu CPU, GPU (khi hỗ trợ), bộ nhớ, rendering, physics và hoạt động của script.

Bài này hướng dẫn quy trình thực hành từ chuẩn bị build đến **đọc, lưu và so sánh profile**. Bạn sẽ tạo một kịch bản thử có thể lặp lại, kết nối Profiler từ Editor với player, đánh dấu một đoạn C# bằng `ProfilerMarker`, phân biệt CPU-bound/GPU-bound, nhận diện `GC.Alloc` và ghi kết quả có cơ sở. **Mục tiêu không phải lấy một ảnh chụp màn hình “60 FPS”, mà là tìm được bằng chứng cho một quyết định tối ưu cụ thể.**

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa đo trong **Editor**, **Development Build**, **release build** và đo trên thiết bị đích.
2. Chuẩn bị build Unity có **Development Build** và khả năng kết nối Unity Profiler, tránh bật Deep Profiling không cần thiết.
3. Kết nối Unity Profiler tới player trên **Android, iOS hoặc desktop** theo phương thức phù hợp từng hệ thống.
4. Xác minh đang ghi dữ liệu của **thiết bị/player đúng**, không vô tình đo Unity Editor.
5. Thiết kế **kịch bản cố định**, kiểm soát độ phân giải, mục tiêu FPS, quality level, trạng thái nhiệt và số lượng đối tượng.
6. Đọc **CPU Usage** ở chế độ Timeline/Hierarchy, so sánh tổng thời gian frame với phần chờ do VSync hoặc GPU.
7. Đánh giá module **GPU Usage, Rendering, Memory, Physics, Audio** và nhận biết khi nào module/counter không được hỗ trợ.
8. Thêm `ProfilerMarker` vào đoạn code cần kiểm tra thay vì bật Deep Profiling cho toàn bộ game.
9. Lưu profile kèm metadata, so sánh nhiều lần chạy và phát hiện tối ưu có lợi thật sự.
10. Áp dụng checklist an toàn trước khi kết luận hoặc chuyển kết quả sang bước build phát hành.

## 2. Vì sao phải đo trên thiết bị đích?

### 2.1. Ba môi trường không tương đương

| Môi trường | Thuận tiện | Hạn chế |
| --- | --- | --- |
| **Play trong Unity Editor** | Lặp nhanh, đặt breakpoint, xem scene, gọi Profiler ngay. | CPU/GPU của máy phát triển, Editor overhead, Game view và cách tải tài nguyên khác player. |
| **Development Build trên thiết bị** | Đo phần lớn hành vi của player trên CPU/GPU/bộ nhớ/OS mục tiêu; có kết nối Profiler. | Có overhead do development instrumentation, profiler connection, logging và tùy chọn debug. |
| **Release/non-development build trên thiết bị** | Gần điều kiện phát hành hơn, phù hợp kiểm chứng FPS/nhiệt/độ trễ thực tế. | Thường ít khả năng profiling trực tiếp bằng Unity Profiler; có thể cần công cụ platform hoặc logging riêng. |

**Kết luận đúng:** dùng **Development Build để tìm điểm nghẽn và kiểm tra giả thuyết**, sau đó xác nhận tác động bằng **release build** cùng cấu hình. Không dùng số mili-giây từ Development Build làm cam kết FPS chính xác cho bản phát hành.

### 2.2. Thiết bị “đích” phải được xác định rõ

Một bản build Android chạy trên máy flagship không đại diện cho điện thoại phổ thông. Trong báo cáo, ít nhất ghi:

- **Tên/mẫu thiết bị, phiên bản hệ điều hành** và nhóm phần cứng mục tiêu;
- **Unity Editor version**, render pipeline (Built-in/URP/HDRP) và Graphics API đang dùng;
- **Scripting Backend** như Mono hoặc IL2CPP, kiến trúc và build options;
- Độ phân giải render, orientation/aspect, render scale, quality level, shadow settings;
- `Application.targetFrameRate`, VSync, refresh rate màn hình và chế độ tiết kiệm pin;
- Scene, checkpoint, số kẻ địch/particle, camera path, thời lượng đo;
- Trạng thái **nhiệt, pin, sạc**, kết nối USB/Wi-Fi và ứng dụng nền khi có ảnh hưởng.

Nếu hai phép đo khác resolution hoặc quality, chênh lệch GPU time có thể đến từ cấu hình chứ không phải đoạn code bạn vừa tối ưu.

## 3. Hiểu ngân sách frame trước khi mở Profiler

### 3.1. FPS và thời gian frame

Với mục tiêu \(F\) khung hình/giây, ngân sách lý thuyết:

\[
\text{Frame budget (ms)} = \frac{1000}{F}
\]

| Mục tiêu | Ngân sách mỗi frame | Ý nghĩa |
| --- | ---: | --- |
| **30 FPS** | **33,33 ms** | Mức tham chiếu cho một số game mobile. |
| **60 FPS** | **16,67 ms** | Đòi hỏi cả CPU/GPU hoàn tất công việc kịp mỗi frame. |
| **90 FPS** | **11,11 ms** | Ví dụ mục tiêu màn hình tần số cao/VR có hỗ trợ. |
| **120 FPS** | **8,33 ms** | Mục tiêu nghiêm ngặt, cần nhiều khoảng dự phòng. |

Số **16,67 ms** là ngân sách toàn frame ở 60 FPS, **không** có nghĩa mọi subsystem đều được phép dùng 16,67 ms riêng biệt. CPU và GPU thường xử lý frame theo pipeline/đè lấp, nên không đơn giản cộng `CPU time + GPU time` để suy FPS.

Ví dụ nếu **CPU main thread = 11 ms** và **GPU frame time = 22 ms**, GPU là **ứng viên nút cổ chai** ở một cảnh không bị giới hạn frame khác. Nhưng cần kiểm tra số liệu GPU đáng tin cậy, thread chờ, frame pacing và VSync trước khi kết luận.

### 3.2. Đừng chỉ đọc FPS trung bình

- **Median/p50 frame time:** frame điển hình.
- **p95 frame time:** 95% frame không vượt giá trị này trong đoạn đo; phản ánh những khựng thường gặp hơn trung bình.
- **Spike/max frame time:** giúp tìm sự kiện bất thường như Instantiate hàng loạt, tải asset hoặc GC.
- **CPU Main Thread / Render Thread / GPU time:** nhận biết đường nào cần điều tra.
- **GC allocations và GC collections:** nhận biết churn bộ nhớ có thể dẫn đến spike.
- **Memory footprint:** phần RAM game sử dụng; cần phân biệt allocated/reserved và memory toàn process khi có nguồn dữ liệu.
- **Thermal trend:** FPS có thể giảm sau vài phút dù frame đầu rất nhanh.

Nếu đo chỉ 5 giây ở màn hình đứng yên thì p95 và kết luận hiệu năng gameplay sẽ không có giá trị đại diện.

## 4. Chuẩn bị scene thử có thể tái lập

### 4.1. Kịch bản minh họa

Dựng hoặc chọn một scene trong dự án GAME_UNITY có:

1. Một camera di chuyển trên **đường cố định** hoặc đi qua checkpoint giống nhau.
2. Một khu có **40 NPC/Enemy** đang hoạt động (hoặc số lượng thực phù hợp dự án).
3. Một đợt **VFX** và **âm thanh** được kích hoạt ở mốc xác định.
4. Một đoạn chuyển từ vùng nhẹ sang vùng **nhiều vật thể/ánh sáng**.
5. Một nút debug để phát **Spawn Wave** tại thời điểm mong muốn, giúp đo spike khi tạo đối tượng.

Đây là **dữ liệu bài tập minh họa**, không phải giả định dự án đã có 40 NPC hoặc cần tự tạo toàn bộ thế giới để theo bài. Nếu project chưa có hệ NPC, dùng một prefab test nhẹ làm mục tiêu và bảo đảm đường di chuyển/số lượng không đổi giữa các lần thử.

### 4.2. Quy tắc cho phép so sánh A/B

| Yếu tố | Cố định trong hai lần đo |
| --- | --- |
| Thiết bị và OS | Cùng một máy và bản OS. |
| Build | Cùng Unity version, backend, platform, Development Build/Profiler flags. |
| Scene | Cùng checkpoint/camera path/NPC/particle count. |
| Render | Cùng resolution, quality, URP/HDRP asset, shadows, VSync và target FPS. |
| Điều kiện đo | Cùng khoảng warm-up, thời lượng capture và điều kiện nhiệt tương đối. |
| Kết nối | Cùng cách attach Profiler và cùng modules/overhead nếu có thể. |
| Thay đổi thử nghiệm | **Chỉ một nhóm thay đổi có chủ đích**, ví dụ thay Instantiate bằng object pool. |

Cần **warm-up** để bỏ giai đoạn tải scene, shader compilation và khởi tạo cache khỏi đoạn đo gameplay ổn định. Nhưng nếu mục tiêu là đo **loading stutter** thì phải thu một capture riêng lúc load, **không** loại bỏ spike đó khỏi phân tích.

### 4.3. Quy trình đo đề xuất

- Chạy scene đến trạng thái ổn định, ví dụ **20 giây warm-up**.
- Thu **60 giây gameplay** theo camera path cố định hoặc vòng lặp hành vi tái lập.
- Lặp **ít nhất ba lượt** cho baseline và ba lượt sau thay đổi.
- Ghi **median/p95** và các spike theo từng lượt, không chọn chỉ lượt đẹp nhất.
- Nếu đo trên mobile, quan sát sau một thời gian tải liên tục để kiểm tra **thermal throttling**.

Các khoảng 20/60 giây và ba lượt là **quy trình thực hành**, không phải tiêu chuẩn cứng. Khi có regression hiếm xảy ra mỗi vài phút, thời lượng capture phải dài hơn.

## 5. Tạo Development Build có hỗ trợ Profiler

### 5.1. Các tùy chọn build cần phân biệt

Mở **File → Build Profiles** ở phiên bản Unity mới hoặc **File → Build Settings** ở phiên bản cũ; chọn platform và target phù hợp. Các tùy chọn thông dụng:

| Tùy chọn | Khuyến nghị trong bài | Ý nghĩa |
| --- | --- | --- |
| **Development Build** | **Bật** | Build có tính năng phục vụ phát triển/gỡ lỗi/profiling. |
| **Autoconnect Profiler** | **Bật nếu Editor/target hỗ trợ** | Player cố kết nối Profiler khi chạy. |
| **Script Debugging** | **Tắt ban đầu** nếu không cần debugger | Có thể tăng overhead và thay đổi hành vi so với build thông thường. |
| **Deep Profiling Support / Deep Profile** | **Không bật mặc định** | Có thể làm execution chậm mạnh và tạo nhiều dữ liệu; chỉ bật khi điều tra trường hợp hẹp. |
| **Wait For Managed Debugger** | **Tắt** khi chỉ đo hiệu năng | Tránh player chờ debugger thay vì chạy bình thường. |
| **Build and Run** | Thuận tiện nếu thiết bị đang kết nối | Build, cài và khởi chạy player theo platform. |

Tên và vị trí một số checkbox thay đổi theo Unity version và nền tảng. Hãy đối chiếu Inspector/Build Profiles của phiên bản cụ thể, không đoán rằng mọi checkbox luôn hiển thị giống nhau.

**Lưu ý:** bật `Development Build` không tự động bảo đảm module **GPU Usage** hoạt động trên mọi thiết bị. GPU profiling phụ thuộc graphics API, backend, quyền truy cập bộ đếm và hỗ trợ của phần cứng/driver.

### 5.2. Trình tự chung

1. Lưu scene và cấu hình build, đưa scene test vào danh sách scenes được build.
2. Chọn platform, kiểm tra **architecture**, render pipeline, scripting backend.
3. Bật **Development Build**; bật **Autoconnect Profiler** nếu khả dụng.
4. Để **Deep Profiling** và Script Debugging tắt trong phép đo baseline.
5. **Build and Run** lên đúng thiết bị hoặc build/cài player theo quy trình của platform.
6. Khởi chạy scene thử và kiểm tra player thật sự hiện trên **thiết bị đích**.
7. Trong Unity Editor, mở **Window → Analysis → Profiler** (menu có thể hơi khác theo phiên bản).
8. Chọn player từ menu **Attach to Player/Active Profiler**; hoặc dùng kết nối Autoconnect đã hoạt động.
9. Bấm nút **Record** nếu profiler chưa bắt đầu; chạy kịch bản, tắt Record sau đoạn đo.
10. **Save profile data** ngay khi còn capture và ghi metadata của lượt đo.

Ở các bản Unity có **Standalone Profiler**, có thể dùng một ứng dụng/cửa sổ profiling riêng để giảm một phần overhead giao diện Editor. Đây không phải yêu cầu bắt buộc: điều cốt yếu là **nguồn dữ liệu đến từ player đang chạy trên thiết bị**.

## 6. Kết nối Android, iOS và desktop

### 6.1. Android trên thiết bị thật

1. Cài Android Build Support/SDK/NDK tương thích với Unity Editor đang sử dụng.
2. Bật chế độ dành cho nhà phát triển và **USB debugging** trên điện thoại Android.
3. Kết nối USB, xác nhận hộp thoại tin cậy/ủy quyền debug nếu được hỏi.
4. Kiểm tra công cụ ADB của Android nhận thiết bị, ví dụ `adb devices`. Nếu hiện `unauthorized`, hoàn tất bước cấp quyền trên điện thoại.
5. Chọn **Android** trong Build Profiles/Build Settings, bật Development Build và Autoconnect Profiler.
6. Build and Run, mở Unity Profiler, chọn đúng **Android Player** từ danh sách mục tiêu.
7. Nếu Autoconnect thất bại, kiểm tra USB/ADB, quyền mạng, firewall, kết nối cùng mạng và cơ chế attach được phiên bản Unity hỗ trợ.

**Không chọn thiết bị Android giả lập để thay số đo điện thoại thật.** Emulator có pipeline GPU/CPU khác. Kết nối USB còn có thể ảnh hưởng sạc/nhiệt; nếu phép đo cần dữ liệu nhiệt lâu dài, ghi rõ điều kiện kết nối.

### 6.2. iOS trên iPhone/iPad thật

1. Chuẩn bị macOS, Xcode, iOS Build Support và tài khoản/chữ ký cần thiết cho build nội bộ.
2. Chọn **iOS** làm target, bật Development Build và tùy chọn profiler tương ứng nếu khả dụng.
3. Export dự án Xcode, mở bằng Xcode, cấu hình signing, cài/chạy trên iPhone/iPad thật.
4. Thiết bị cần được tin cậy và có thể yêu cầu bật **Developer Mode** theo phiên bản iOS.
5. Kết nối Unity Profiler với iOS player theo hướng dẫn của phiên bản Unity/Xcode (qua kết nối được hỗ trợ, thường cần các điều kiện mạng/USB phù hợp).
6. Nếu Unity GPU Profiler không có số liệu, dùng **Xcode Instruments**, Metal/graphics tools hoặc công cụ Apple phù hợp để điều tra GPU.

**Đừng coi iOS Simulator là số đo thiết bị đích.** Simulator và thiết bị thật khác nhau về CPU/GPU/bộ nhớ và render path.

### 6.3. Windows/macOS/Linux desktop

1. Chọn target desktop cần hỗ trợ và tạo Development Build.
2. Chạy executable player, không chỉ dùng Play Mode trong Unity Editor.
3. Trong Profiler, chọn **đúng tiến trình player** thay vì mục `Editor`.
4. Đảm bảo firewall/quyền truy cập mạng cho quá trình attach nếu được yêu cầu.
5. Chạy ở cùng resolution/fullscreen mode, GPU và graphics settings sẽ dùng khi phát hành.
6. Với laptop, ghi rõ đang dùng **GPU tích hợp hay GPU rời** và chế độ điện năng.

Kết nối Profiler có thể tự nhận player cùng máy; trên thiết bị khác, cơ chế network/player discovery khác tùy platform. Hãy ưu tiên đường kết nối do Unity version cung cấp, không dựa vào một cổng TCP cố định không được xác minh.

### 6.4. Dấu hiệu đã attach đúng

- Menu Active Profiler hiển thị **Player trên thiết bị**, không chỉ mục `Editor`.
- Khi tạm dừng gameplay trên device, đồ thị/đối tượng render của player phản ánh hành vi tương ứng.
- Có module/counters thuộc runtime player; profiler không chỉ ghi hoạt động của Editor UI.
- Console/log cho biết player đang chạy Development Build nếu bạn cần xác nhận cấu hình.
- Dữ liệu frame thay đổi khi kích hoạt một sự kiện **chỉ có trong player** (ví dụ Spawn Wave trên màn hình thiết bị).

Nếu không thể phân biệt nguồn mẫu, **không kết luận** về hiệu năng thiết bị từ một capture vô danh.

## 7. Quy trình thu một capture có giá trị

### 7.1. Ba đoạn cần tách

```mermaid
flowchart LR
    A["Cài & mở Development Build"] --> B["Attach đúng Player"]
    B --> C["Warm-up 20 s"]
    C --> D["Capture gameplay ổn định 60 s"]
    D --> E["Save data + metadata"]
    E --> F["Capture sự kiện spike riêng"]
    F --> G["Phân tích CPU/GPU/GC/Memory"]
    G --> H["Tối ưu một nguyên nhân"]
    H --> I["Đo lại cùng kịch bản"]
```

**Capture gameplay ổn định:** dùng để tính median/p95 và xác định bottleneck kéo dài.

**Capture spike:** chủ động bấm Spawn Wave, đổi scene, mở inventory hoặc tải asset vào lúc Profiler đang record. Tìm frame tăng bất thường và stack sample tương ứng. Đừng gộp một capture chứa cả loading và gameplay ổn định rồi chỉ nói “FPS trung bình 45” mà không biết spike xuất phát từ đâu.

### 7.2. Tránh Profiler buffer không đủ

Khi ghi quá lâu, phiên bản Unity có thể giới hạn số frame/capture buffer hoặc phát sinh file dữ liệu rất lớn. Cần:

- Chỉ bật những module cần thiết khi điều tra;
- Không bật Deep Profiling cho toàn bộ một lượt gameplay dài;
- Thu những đoạn đại diện, lưu từng đoạn riêng;
- Khi cần dài hơn, dùng recording/automation hoặc định dạng thu được bản Unity hỗ trợ;
- Kiểm tra file save có dữ liệu và mở lại được trước khi đóng session.

Tên menu **Save/Load Profiler Data** và định dạng file phụ thuộc Unity version; một số workflow dùng file `.data` hoặc dạng profile riêng. Không nhầm **Profiler capture** với screenshot của đồ thị: screenshot không cho phép drill-down CPU Timeline/Hierarchy như dữ liệu gốc.

### 7.3. Cách đặt tên và metadata

Ví dụ:

```text
Profiles/
  android_midrange_scene2_baseline_run01.data
  android_midrange_scene2_baseline_run02.data
  android_midrange_scene2_baseline_run03.data
  android_midrange_scene2_pooling_run01.data
  android_midrange_scene2_pooling_run02.data
  android_midrange_scene2_pooling_run03.data
  android_midrange_scene2_notes.md
```

Đây là **cấu trúc mẫu**, bài học không tạo các tệp này. Ghi chú nên nêu ngày đo, commit, Unity version, thiết bị, render backend, Development Build flags, cấu hình đồ họa, thời lượng warm-up/capture và người thu số liệu.

Nếu file profile chứa thông tin project hoặc dữ liệu nhạy cảm từ logs, hãy áp dụng chính sách nội bộ khi chia sẻ. Không đưa một capture chứa đường dẫn riêng hoặc thông tin người dùng lên public tracker mà không kiểm tra.

## 8. CPU Usage: đọc Timeline và Hierarchy

### 8.1. Nhận diện đường xử lý CPU

Trong **Profiler → CPU Usage**, những chế độ hiển thị thông dụng:

- **Timeline:** các sample theo thời gian trên main thread, render thread, worker threads; hữu ích để nhìn thứ tự và khoảng chờ.
- **Hierarchy:** sample lồng nhau theo call tree, sắp theo **Total Time** hoặc **Self Time**.
- **Raw Hierarchy/Call Stacks:** tùy phiên bản và cấu hình profiling; không phải lúc nào cũng có chi tiết sâu với mọi native function.

Các nhóm thường thấy:

| Nhóm | Có thể đại diện cho | Cần hỏi |
| --- | --- | --- |
| **PlayerLoop** | Phần lớn cập nhật gameplay trong một frame. | Script nào chiếm thời gian? |
| **ScriptRunBehaviourUpdate** | Các `Update()` của MonoBehaviour. | Có polling/loop dư thừa? |
| **Physics.Simulate / Physics2D** | Bước mô phỏng vật lý. | Số Collider, contact, FixedUpdate có tăng? |
| **Camera.Render / RenderPipelineManager** | Chuẩn bị và gửi công việc render. | Camera, culling, render passes, batching có quá nhiều? |
| **GC.Collect / GC.Alloc** | Thu gom hoặc phát sinh managed allocations. | Ai tạo bộ nhớ, có lặp theo frame không? |
| **WaitForTargetFPS / Gfx.WaitForPresent...** | CPU có thể đang chờ nhịp frame, GPU hoặc VSync. | Đây là chờ có chủ đích hay GPU bottleneck? |

Tên sample thay đổi giữa Unity version, backend, pipeline và platform. **Một marker “Wait” lớn không đủ để khẳng định code C# chậm.**

### 8.2. Total Time và Self Time

Nếu một phương thức `SpawnEnemies()` có:

- **Total Time = 8 ms**;
- **Self Time = 1 ms**;
- các child samples Instantiate/Initialize chiếm 7 ms;

thì phần lớn chi phí nằm **bên trong những lời gọi con**, không phải trong thân code tự tính 1 ms. Đọc call tree trước khi tối ưu một phép toán nhỏ.

Ngược lại, nếu Self Time lớn trong một vòng lặp tính path hoặc sort list, có thể mã của chính hàm đó là đối tượng tối ưu phù hợp.

### 8.3. Chờ GPU không giống CPU-bound

Một frame có CPU main thread mất 7 ms thực sự xử lý gameplay nhưng profiler hiển thị thêm 9 ms ở `WaitForTargetFPS`. Điều này có thể là **CPU chờ để đạt FPS cap**; không nên “tối ưu” thời gian chờ đó.

Một frame khác có thời gian render thread/GPU lớn và CPU phải chờ ở `Gfx.WaitForPresent...`. Đây là **tín hiệu điều tra GPU/frame pacing**: mở GPU Usage/Rendering hoặc dùng công cụ vendor. Không suy máy **chắc chắn GPU-bound** chỉ từ tên marker mà không kiểm tra VSync/cap và phần việc GPU thực tế.

## 9. GPU Usage và Rendering: đo đúng nguồn dữ liệu

### 9.1. GPU Usage khi được hỗ trợ

Unity Profiler có thể cung cấp **GPU Usage** hoặc GPU timings trên những Graphics API/hardware/platform được hỗ trợ. Một số thiết bị không hỗ trợ đầy đủ hoặc số liệu có độ trễ/overhead khác nhau.

Nếu nhìn thấy GPU frame time:

1. Xem đoạn gameplay ổn định, không chỉ frame đầu lúc shader được biên dịch.
2. Đối chiếu thời gian GPU với ngân sách FPS và CPU main/render thread.
3. Chọn frame nặng và xem các pass như shadow, opaque, transparent, post-processing khi capture cho phép.
4. Thử tắt **một nhóm tính năng render** (ví dụ shadows) để xác nhận giả thuyết.
5. Nếu Unity GPU module trống/không đáng tin, không điền số giả: dùng công cụ nền tảng.

Công cụ ngoài Unity có thể gồm **Android GPU Inspector**, GPU profiler/vendor tools phù hợp Android, hoặc **Xcode Instruments/Metal tools** trên iOS. Cách capture GPU cũng có thể thay đổi hành vi render và yêu cầu build/permission khác.

### 9.2. Rendering module giúp suy chi phí

Tùy pipeline và phiên bản, bạn có thể theo dõi:

- **Batches/Draw Calls** và **SetPass Calls**;
- Số triangles/vertices, cameras, visible renderers;
- Shadow-related passes, transparent objects và culling;
- Các counters SRP Batcher/batching/instancing khi hỗ trợ.

**Draw calls giảm không bảo đảm GPU time giảm** nếu bạn thay bằng shader đắt hơn hoặc overdraw nhiều hơn. Một scene chỉ có vài quad transparent phủ toàn màn hình có thể nặng hơn một scene có nhiều mesh nhỏ opaque.

Chọn giả thuyết theo profile:

| Dấu hiệu | Thử nghiệm xác nhận |
| --- | --- |
| GPU time tăng mạnh khi bật shadows | Giữ camera/scene, thử giảm shadow distance/resolution hoặc số lights có shadows. |
| GPU tăng khi nhiều particle phủ màn hình | Giảm số/diện tích particle transparent, so sánh GPU time. |
| Render thread tốn thời gian ở setup nhiều objects | Thử batching/instancing/SRP Batcher và giảm số Renderer; đối chiếu cả GPU. |
| GPU tăng khi bật Bloom/post | Tắt một post effect, giữ resolution và toàn bộ scene khác nguyên. |
| GPU time chỉ xấu ở độ phân giải cao | So sánh nhiều render scale/resolution có ghi chú; nghi pixel/bandwidth workload. |

Nếu CPU script dùng 25 ms/frame, giảm shadow quality có thể chưa cải thiện FPS đáng kể. Bạn phải xác định **bottleneck chính trước**, rồi mới tối ưu.

## 10. Memory, GC, Physics và Audio trong capture

### 10.1. Managed allocation không chỉ là số MB

Trong Profiler, `GC.Alloc` giúp nhận biết nơi code tạo managed allocations. Ví dụ:

```csharp
// Ví dụ dễ tạo nhiều chuỗi khi gọi mỗi frame.
private void Update()
{
    string label = "Score: " + score.ToString();
    scoreText.text = label;
}
```

Nếu text được cập nhật mỗi frame dù `score` không đổi, code có thể tạo chuỗi mới thường xuyên. Trong game thật, cập nhật UI khi score thay đổi (event-driven), không cần format mọi frame.

**Đừng tối ưu dựa vào một `GC.Alloc` riêng lẻ** mà không xem tần suất và tổng số byte. Một allocation 100 B xảy ra mỗi 10 giây khác xa 100 B mỗi frame trên hàng nghìn NPC. Quan trọng là **mô hình phát sinh và spike thu gom**, không chỉ từng dòng code.

### 10.2. Memory module khác Memory Profiler snapshot

- **Memory module** trong Unity Profiler cung cấp counters/summary về những nhóm bộ nhớ mà player báo cáo, tùy build/platform.
- **Memory Profiler package** có thể chụp snapshot để phân tích loại object, allocation, asset references và chênh lệch giữa hai trạng thái.
- **OS process memory** là phép đo khác; reserved/unity allocated/native/graphics memory không phải lúc nào cũng có thể cộng trực tiếp thành con số OS report.

Với game 2D/3D có nhiều prefab, texture và AudioClip, memory spike thường cần snapshot trước/sau khi load scene hoặc spawn/despawn nhiều đợt. Không coi việc `Destroy` GameObject xong là bảo đảm mọi asset/reference liên quan đã được giải phóng ngay.

### 10.3. Physics và Audio

Khi CPU module chỉ ra Physics/Audio:

- Physics: xem số Rigidbody/Collider đang active, contacts, fixed timestep, số lượt mô phỏng do frame chậm.
- Audio: xem số AudioSources/voices, mixer và streaming/decode cost; một pool AudioSource không thay thế giới hạn voice nếu vẫn gọi PlayOneShot chồng nhiều lần trên cùng source.
- Animation: chi phí Animator và skinned mesh có thể nằm trong CPU hoặc GPU tùy công việc; cần xem sample thuộc module nào.

Với physics, không vội tăng `Time.fixedDeltaTime` để giảm CPU nếu điều đó làm thay đổi hành vi game và va chạm. Mọi thay đổi tối ưu phải được kiểm thử gameplay sau khi đo.

## 11. Gắn ProfilerMarker vào C# để tìm đúng spike

### 11.1. Vì sao ưu tiên marker trước Deep Profiling?

Deep Profiling có thể instrument rất nhiều lời gọi managed, tạo overhead lớn và biến một frame 12 ms thành frame lâu hơn đáng kể. Nó hữu ích khi cần biết chi tiết trong một vùng hẹp, nhưng **không nên dùng làm baseline thời gian**.

`ProfilerMarker` cho phép đặt **nhãn có ý nghĩa gameplay** quanh đoạn code nghi ngờ:

- Spawn wave;
- Build inventory UI;
- Cập nhật AI;
- Deserialize save data;
- Chuẩn bị một loạt VFX.

Nhờ đó, trong CPU Timeline/Hierarchy bạn thấy một vùng rõ ràng mà không cần profiler ghi mọi method.

### 11.2. Script `ProfiledWaveSpawner.cs`

Tạo file `Assets/Scripts/ProfiledWaveSpawner.cs` trong dự án thử:

```csharp
using UnityEngine;
using Unity.Profiling;

public sealed class ProfiledWaveSpawner : MonoBehaviour
{
    private static readonly ProfilerMarker SpawnMarker =
        new ProfilerMarker("GAME_UNITY.SpawnWave");

    [SerializeField] private GameObject enemyPrefab;

    [SerializeField, Range(1, 100)]
    private int count = 40;

    [SerializeField, Min(0.1f)]
    private float spacing = 1.5f;

    // Có thể nối với Button của UI trong player build.
    public void SpawnWave()
    {
        if (!Application.isPlaying || enemyPrefab == null)
            return;

        using (SpawnMarker.Auto())
        {
            for (int i = 0; i < count; i++)
            {
                Vector3 position =
                    transform.position +
                    Vector3.right * (i * spacing);

                Instantiate(
                    enemyPrefab,
                    position,
                    Quaternion.identity
                );
            }
        }
    }
}
```

**Cách dùng:**

1. Gắn `ProfiledWaveSpawner` lên một GameObject trong scene thử.
2. Gán một prefab Enemy/test object vào `enemyPrefab`.
3. Tạo **UI Button** trong scene và nối callback `ProfiledWaveSpawner.SpawnWave()` để có thể bấm trực tiếp trong **player build**.
4. Trong khi Profiler đang record, bấm nút đúng một lần tại checkpoint cố định.
5. Mở **CPU Usage → Timeline/Hierarchy**, tìm marker `GAME_UNITY.SpawnWave`.
6. Xem Total Time của đoạn spawn và những child samples như Instantiate, Awake/OnEnable, khởi tạo component.
7. Lưu capture và gắn metadata số object được tạo.

**Giới hạn có chủ đích:** ví dụ dùng `Instantiate` để **tạo một spike đo được**, không phải giải pháp spawn tối ưu. Gọi SpawnWave lặp sẽ tiếp tục tạo object; trước mỗi lượt đo hãy **reload scene/reset đối tượng** để số GameObject không tích lũy, hoặc xây cleanup/pool riêng trước khi đưa vào production. Đừng bấm 100 lần trong player build rồi so kết quả với một lần bấm đầu tiên.

**Marker không đo riêng GPU:** `ProfilerMarker` ở đây bao quanh công việc **CPU** bên trong hàm. Những object vừa spawn có thể làm **GPU frame sau đó** nặng hơn, nên kiểm tra cả render workload và các frame kế cận.

### 11.3. Cách so sánh với object pooling

Sau khi xác nhận Instantiate tốn CPU:

1. Giữ nguyên prefab, số 40 object, vị trí và camera path.
2. Tạo sẵn pool 40 object **trong giai đoạn warm-up**; không đưa chi phí prewarm vào capture gameplay ổn định, nhưng phải đo **loading/prewarm** ở một capture riêng nếu nó ảnh hưởng trải nghiệm.
3. Ở sự kiện SpawnWave, kích hoạt 40 instance đã có thay vì Instantiate mới.
4. Đặt marker tương đương quanh bước kích hoạt.
5. So sánh spike CPU/GC, cùng số lượng object thực đang render sau spawn.
6. Kiểm tra side effects: `OnEnable`, Animator, Rigidbody và VFX có thể vẫn gây spike ngay cả khi không Instantiate.

Nếu pooling giảm CPU spike nhưng giữ quá nhiều object/texture trong bộ nhớ, bạn vừa **đánh đổi CPU với memory**. Không báo tối ưu thành công nếu vượt RAM budget trên thiết bị đích.

## 12. Đọc số liệu: một ví dụ minh họa

**Các số sau là giả định để luyện phân tích, không phải profile đã thu từ thiết bị thật.**

Một điện thoại mục tiêu 60 FPS, cùng scene/camera/resolution:

| Chỉ số | Baseline | Sau giảm overdraw | Diễn giải ban đầu |
| --- | ---: | ---: | --- |
| CPU main thread median | 10,8 ms | 11,0 ms | CPU gần như không đổi. |
| GPU frame time median | 22,4 ms | 15,2 ms | GPU giảm đáng kể. |
| p95 frame time tổng | 29,0 ms | 18,1 ms | Khựng ít hơn nhưng vẫn có frame vượt 16,67 ms. |
| GC.Alloc trung bình trong đoạn đo | 0,4 KB/frame | 0,4 KB/frame | Không có cải thiện rõ về managed allocations. |
| FPS quan sát (xấp xỉ) | Phụ thuộc pacing/cap | Phụ thuộc pacing/cap | Không tự suy FPS chính xác chỉ từ một median GPU. |

**Cách kết luận có kiểm soát:**

1. GPU median giảm **7,2 ms**; đây là thay đổi đáng kể về GPU workload trong điều kiện giả định.
2. CPU main tăng 0,2 ms — có thể nằm trong nhiễu phép đo; cần nhiều lượt.
3. p95 tổng còn 18,1 ms, chưa đáp ứng nghiêm ngặt ngưỡng 16,67 ms tại mọi frame.
4. Có thể chuyển sang xem spike và kiểm tra **thực tế FPS/frame pacing**, thay vì tự nhận đã “khóa 60 FPS”.
5. Chạy lại **release build** cùng nội dung để xác minh cải thiện thật sự xuất hiện ngoài Development Build.

Nếu một module GPU không hỗ trợ trên thiết bị, không điền ô GPU time bằng giá trị đo từ Editor PC rồi đặt cùng bảng; hãy ghi **“không khả dụng”** và nêu công cụ thay thế.

### 12.1. Một bảng thu số liệu thực tế

| Lượt | Thiết bị / Build | CPU p50 (ms) | GPU p50 (ms) | Frame p95 (ms) | GC (KB/frame) | Nhận xét |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline 1 | Điền khi đo | — | — | — | — | Ghi nhiệt/scene. |
| Baseline 2 | Điền khi đo | — | — | — | — | So độ ổn định. |
| Baseline 3 | Điền khi đo | — | — | — | — | Xem spike lặp. |
| Candidate 1 | Điền khi đo | — | — | — | — | Đổi đúng một yếu tố. |
| Candidate 2 | Điền khi đo | — | — | — | — | Kiểm tra biến thiên. |
| Candidate 3 | Điền khi đo | — | — | — | — | Không chọn chỉ lượt tốt nhất. |

Cột `Frame p95` cần định nghĩa là tổng thời gian frame theo nguồn đo tương ứng; **không lấy CPU p95 và GPU p95 cộng lại**. Nếu cùng công cụ không đo được GPU, ghi dấu “không có dữ liệu” và giữ một phương pháp thay thế được mô tả.

## 13. Các tình huống kết luận sai thường gặp

| Triệu chứng/nhận định | Vì sao có thể sai | Cách kiểm chứng |
| --- | --- | --- |
| “Editor chạy 120 FPS nên mobile chắc đạt 60.” | Phần cứng và Editor overhead khác player. | Đo Development Build trên điện thoại. |
| “Bật Deep Profile thấy 90 ms/frame, game quá chậm.” | Deep Profiling tự thêm overhead lớn. | Baseline không bật Deep Profile; marker vùng nghi ngờ. |
| “WaitForTargetFPS chiếm 8 ms, phải tối ưu hàm wait.” | CPU có thể chờ frame cap/VSync theo thiết kế. | Xem actual workload, target FPS/VSync và GPU. |
| “Gfx.WaitForPresent lớn, chắc C# gây lag.” | Có thể CPU đợi GPU/pacing, không phải code managed. | So CPU/GPU/Rendering và VSync. |
| “GPU module trống = GPU không bận.” | GPU profiling không được hỗ trợ trong cấu hình hiện tại. | Dùng platform GPU profiler hoặc đổi phương thức đo. |
| “Draw Calls giảm 30% = FPS tăng 30%.” | GPU pixel cost/overdraw/shader có thể vẫn chi phối. | So GPU frame time ở cùng scene. |
| “Không còn GC.Alloc thì hết giật.” | Spike còn có thể do asset load, shader, physics, native allocations. | Xem Timeline và capture sự kiện. |
| “Một frame 100 ms là performance trung bình.” | Đây có thể là scene load/first use spike. | Tách warm-up, gameplay ổn định và spike capture. |
| “Đổi máy rồi so p95” | CPU/GPU/refresh/thermal khác. | So cùng máy trước/sau; ghi model đầy đủ. |
| “Development Build xong, khỏi test release.” | Instrumentation và build flags khác nhau. | Release smoke/performance trên target. |
| “Cứ bật cả CPU/GPU/Memory/Deep là đầy đủ nhất.” | Overhead/buffer lớn có thể bóp méo mẫu. | Bật module theo câu hỏi, lưu capture riêng. |
| “Script Debugging không ảnh hưởng số liệu.” | Tùy chọn debug có thể làm player khác release. | Tắt khi không cần và ghi rõ build options. |
| “Vừa cắm sạc vừa đo không cần ghi chú.” | Nhiệt và hiệu năng/sạc có thể thay đổi. | Ghi điều kiện, đo lặp sau warm-up. |
| “Cải thiện GPU median là đã đảm bảo 60 FPS.” | Spike/p95, VSync, CPU hoặc frame pacing còn có thể quá ngân sách. | Đo frame distribution và release. |

## 14. Gỡ lỗi kết nối Profiler không thành công

### 14.1. Checklist chẩn đoán theo thứ tự

1. **Player có chạy không?** Xác minh game đang hiển thị trên đúng thiết bị.
2. **Đúng build flag chưa?** Kiểm tra Development Build và Autoconnect/attach theo target.
3. **Thiết bị có được máy host nhận diện?** Với Android, thử `adb devices` và trạng thái authorized.
4. **Profiler đang chọn Player hay Editor?** Mở danh sách target, chọn đúng player và phiên kết nối.
5. **Network/firewall có chặn discovery không?** Kiểm tra cùng mạng hoặc USB connection được hỗ trợ, quyền mạng và firewall.
6. **Có nhiều player cùng tên không?** Đóng phiên cũ, gắn vào đúng player đang chạy.
7. **Unity/SDK/backend có tương thích?** Kiểm tra log player/Editor và đúng Editor version đã dùng build.
8. **Có dữ liệu CPU nhưng không có GPU?** Đây có thể là **giới hạn module/platform**, không phải lỗi attach toàn bộ.
9. **Frame không cập nhật?** Xem Record/Pause, connection status, Profiler buffer và trò chơi có thực sự chạy.
10. **Player tự thoát khi bật Profiler?** Xem crash log, memory và thử giảm module/overhead, giữ lại thông tin để tái hiện.

### 14.2. Android và iOS cần quyền hệ điều hành phù hợp

- Android cần USB debugging và chấp thuận thiết bị, hoặc cơ chế kết nối qua mạng mà phiên bản Unity hỗ trợ.
- iOS cần cài đặt bằng Xcode/signing và thiết bị tin cậy; quyền Developer Mode có thể cần trên các đời iOS.
- Desktop có thể cần ngoại lệ firewall hoặc quyền process/network tùy cấu hình.
- Với mọi platform, không vô hiệu hóa an toàn mạng/thiết bị một cách rộng rãi chỉ để profiler kết nối; sử dụng các quyền tối thiểu cần thiết của môi trường phát triển.

Nếu cần thao tác mạng thủ công, tham khảo cách attach của **đúng phiên bản Unity**. Không tự điền một port cố định được nhớ từ tutorial cũ vì cơ chế discovery/forwarding có thể đã thay đổi.

## 15. Bài tập tự luyện

### Bài 1 — Phân biệt nguồn đo

Bạn có hai kết quả: Editor trên laptop đạt 110 FPS; Development Build trên điện thoại đạt khoảng 38 FPS trong một cảnh. Có thể kết luận ngay rằng GPU điện thoại chậm hơn CPU laptop không? Bạn cần thu những chỉ số nào để tìm bottleneck?

### Bài 2 — Ngân sách và nút cổ chai

Game nhắm 60 FPS. Trong một capture đáng tin cậy, CPU main thread median = **11 ms**, GPU frame time median = **21 ms**, không có cap FPS thấp hơn. Nêu ứng viên bottleneck đầu tiên và một phép thử cô lập để xác nhận. Vì sao không cộng 11 + 21 thành 32 ms rồi coi đó là frame time?

### Bài 3 — WaitForTargetFPS

Trong CPU Timeline, `WaitForTargetFPS` chiếm 7 ms, các script gameplay chiếm 5 ms và GPU time khoảng 9 ms. Bạn có nên lập tức tối ưu đoạn `WaitForTargetFPS` không? Nêu hai thông số cấu hình cần kiểm tra trước.

### Bài 4 — Capture spike Spawn Wave

Bạn bấm Spawn Wave để tạo 40 enemy. Frame đó tăng từ khoảng 14 ms lên 65 ms. Sau khi thêm `ProfilerMarker` thấy `GAME_UNITY.SpawnWave` có Total Time 32 ms nhưng Self Time 2 ms. Bạn nên điều tra chỗ nào? Nếu chuyển sang pooling, cần giữ các điều kiện nào không đổi khi đo lại?

### Bài 5 — Development vs release và CI

Một build Development + Deep Profiling báo p95 = **55 ms**; release build cùng scene có p95 = **19 ms**. Có thể dùng 55 ms làm dự báo hiệu năng phát hành không? Bạn sẽ báo cáo hai giá trị và thiết kế lần thu profile tiếp theo thế nào?

### Gợi ý tự đối chiếu

**Bài 1:** Không. FPS Editor và player trên hai phần cứng khác nhau không cho biết riêng CPU hay GPU nào nghẽn. Cần đo CPU Main/Render Thread, GPU nếu hỗ trợ, frame time/p95, GC, rendering và cấu hình resolution/quality trên **điện thoại**.

**Bài 2:** GPU là ứng viên bottleneck vì 21 ms vượt ngân sách 16,67 ms trong khi CPU main 11 ms. Thử giảm render resolution/transparent overdraw hoặc shadows theo giả thuyết, giữ gameplay không đổi rồi xem GPU time. CPU và GPU có thể làm việc đồng thời nên **không cộng trực tiếp median hai đường**.

**Bài 3:** Không; thời gian chờ có thể là pacing đúng thiết kế. Kiểm tra `Application.targetFrameRate` và **VSync/refresh rate**, đối chiếu GPU/CPU thực trước khi tối ưu.

**Bài 4:** Total 32 ms, Self 2 ms nghĩa là phần lớn công việc nằm ở **các child samples**: Instantiate, Awake/OnEnable, tạo component hoặc khởi tạo khác. So bản pooling với cùng 40 enemy/prefab, camera, thiết bị và build flags; tách chi phí prewarm khỏi capture gameplay nhưng đo nó riêng nếu ảnh hưởng trải nghiệm.

**Bài 5:** Không dùng p95 55 ms từ Deep Profile như con số đại diện release. Bỏ Deep Profiling, giữ Development Build/ProfilerMarker khi thu lại trên cùng thiết bị; ghi rõ từng build mode, capture period và overhead. Release 19 ms cần đo lặp, kiểm tra nhiệt và frame pacing trước khi kết luận đáp ứng/không đáp ứng mục tiêu.

## 16. Checklist trước khi kết luận tối ưu

- [ ] Đã xác định **thiết bị đích**, OS, GPU/CPU class, Unity version, graphics API và backend.
- [ ] Player chạy thật trên thiết bị, không phải chỉ Play trong Unity Editor hoặc simulator.
- [ ] Development Build bật và Profiler attach **đúng player**, có bằng chứng từ kịch bản chạy trên thiết bị.
- [ ] Không bật Deep Profiling/Script Debugging mặc định trong baseline; ghi lại build flags.
- [ ] Camera path, scene state, NPC/VFX count, quality, resolution, render scale, target FPS/VSync giữ ổn định.
- [ ] Đã tách capture **warm-up**, **gameplay ổn định** và **spike** theo mục đích đo.
- [ ] Có ít nhất vài lượt đo lặp cho baseline và candidate; lưu cả biến thiên, không chọn chỉ lượt đẹp.
- [ ] Có kết quả CPU Timeline/Hierarchy; phân biệt Total/Self Time và frame waiting.
- [ ] Có GPU số liệu đáng tin hoặc ghi rõ module không hỗ trợ và chọn công cụ thay thế.
- [ ] Không suy bottleneck chỉ từ FPS, số draw calls hoặc một marker chờ GPU/VSync.
- [ ] Với script nghi ngờ, đã thêm `ProfilerMarker` vào đúng đoạn và kiểm tra các child samples.
- [ ] Đã xem GC allocations, memory, rendering/overdraw, physics và audio nếu profile gợi ý.
- [ ] Tối ưu một nhóm nguyên nhân tại một thời điểm; đo lại với cấu hình giống baseline.
- [ ] Đã lưu capture có thể mở lại và metadata: thiết bị, build, commit, scene, thời gian, quality, notes.
- [ ] Đã kiểm tra **release build** trên thiết bị đích để xác nhận cải thiện ngoài Development Build.
- [ ] Nếu kết quả vượt ngân sách, đã ghi cụ thể frame ms/p95 và hành động tiếp theo, không chỉ nói “game lag”.

**Kết luận:** thu profile từ **Development Build trên thiết bị đích** biến nhận định “game giật” thành dữ liệu có thể kiểm chứng. Unity Profiler giúp định vị CPU, GPU, GC, memory và sự kiện spike; `ProfilerMarker` làm rõ đường code quan trọng mà không cần Deep Profiling toàn bộ ứng dụng. Khi đo theo kịch bản lặp lại, giữ cấu hình nhất quán, lưu capture có metadata và xác minh thêm bằng release build, nhóm GAME_UNITY có thể tối ưu đúng nút cổ chai thay vì thay đổi bừa những thứ chỉ trông có vẻ nặng.
