# Tối ưu prototype theo ngân sách frame time và chất lượng hình ảnh

> **Chương:** Thực hành tổng hợp  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đặt **ngân sách thời gian khung hình** phù hợp FPS mục tiêu, phân biệt frame time hiển thị với **CPU Main Thread, Render Thread, GPU time** và nhận diện nút thắt qua phép đo.
2. Thiết kế **một tuyến chơi và cấu hình kiểm thử có thể lặp lại** trên thiết bị đích; thu P50, P95, đỉnh bộ nhớ, biến động khi chạy lâu và bằng chứng hình ảnh theo cùng điều kiện.
3. Xây dựng **cổng chất lượng hình ảnh**: đọc rõ giao diện, giữ chi tiết quan trọng, kiểm soát bóng đổ, LOD popping, hiệu ứng bán trong suốt, nhấp nháy và độ sắc nét.
4. Chọn thay đổi có mục đích dựa trên **Unity Profiler, Frame Debugger, Memory Profiler** và kiểm tra render pipeline/shader/asset; tránh tối ưu theo suy đoán.
5. So sánh **từng thay đổi độc lập** về render scale, bóng đổ, overdraw, batching, LOD và texture memory; không cộng cơ học các mức giảm frame time từ các lần thử khác nhau.
6. Dùng C# thu mẫu frame time và NUnit xác minh **P95 nearest-rank** cùng tiêu chí PASS/FAIL cho hiệu năng, bộ nhớ và chất lượng.
7. Hoàn thành một vòng **baseline → giả thuyết → thay đổi → đo lại → kiểm tra hình ảnh/gameplay → giữ hoặc hoàn nguyên → xác nhận trên thiết bị khác**.

## 1. Tối ưu prototype là bài toán hai phía

Một prototype Unity có thể đạt FPS cao bằng cách tắt mọi hiệu ứng hoặc giảm độ phân giải rất thấp. Nhưng nếu người chơi không đọc được hướng dẫn, không nhìn thấy đối tượng tương tác hoặc cảm thấy hình bị nhòe, đó **không phải bản tối ưu đạt yêu cầu**. Ngược lại, hình đẹp trong Game view Editor chưa nói lên khả năng giữ FPS trên điện thoại/PC mục tiêu.

**Định nghĩa làm việc:** một thay đổi chỉ được chấp nhận khi **đạt ngân sách frame time**, không vượt ngân sách bộ nhớ, **giữ chất lượng hình ảnh tối thiểu và hành vi gameplay đúng** trên tập thiết bị/kịch bản đã quy định.

```mermaid
flowchart TD
    A[Chốt FPS, thiết bị, tuyến chơi và chất lượng bắt buộc] --> B[Đo baseline trên Player]
    B --> C[Xác định GPU/CPU/memory bottleneck]
    C --> D[Viết giả thuyết và chọn MỘT thay đổi]
    D --> E[Build và đo lại cùng tuyến, cùng điều kiện]
    E --> F{P95 + bộ nhớ đạt?}
    F -->|Không| G[Giữ log, hoàn nguyên hoặc thử hướng khác]
    F -->|Có| H{Ảnh, UI, gameplay và độ ổn định đạt?}
    H -->|Không| G
    H -->|Có| I[Soak test + thiết bị/quality tier khác]
    I --> J{Không hồi quy?}
    J -->|Không| G
    J -->|Có| K[Giữ thay đổi, ghi bằng chứng và kiểm tra tiếp]
```

### Một ví dụ xuyên suốt

Prototype giả định **“Vịnh Ánh Sáng”** là game phiêu lưu 3D ngắn làm bằng Unity, có một scene khu rừng ven biển, lối đi, nhân vật, UI nhắc tương tác, ánh sáng ban ngày, bóng đổ, hiệu ứng sương/particle và âm thanh môi trường. Dự án dùng **URP** theo một phiên bản Unity/package đã khóa. Đây là **dữ liệu mô phỏng để luyện quyết định**, không phải số đo đã lấy từ thiết bị thật.

| Ràng buộc | Quy ước cho bài thực hành |
| --- | --- |
| Thiết bị chuẩn | Android M (máy tầm trung giả định), bản release đại diện; thêm PC để đối chứng chứ không thay thế Android. |
| FPS mục tiêu | **60 FPS** trong tuyến chơi đã định. |
| Ngân sách frame | \(1000/60 \approx \mathbf{16{,}67\ \mathrm{ms}}\). |
| Ngân sách bộ nhớ | **Peak resident/physical memory do công cụ đo phù hợp ghi nhận ≤ 800 MiB** trong kịch bản. |
| Ngân sách chất lượng | Điểm rubric **≥ 4/5** và **không có lỗi hình ảnh nghiêm trọng**. |
| Kịch bản | Đi qua khu rừng, mở UI tương tác, nhìn về vùng bóng cây và hiệu ứng sương, chuyển cảnh rồi quay lại. |
| Thời điểm đo | Sau warm-up; đo tuyến ở đầu phiên **và lặp lại quanh phút 20** bằng cùng thao tác. |
| Tiêu chí gameplay | UI đọc được, đối tượng tương tác thấy rõ, va chạm/AI/âm thanh/lưu tiến trình không bị hồi quy. |

**MiB khác MB:** \(1\ \mathrm{MiB}=1\,048\,576\) byte. Dự án phải thống nhất đơn vị trong báo cáo; không so số “800 MB” từ một công cụ với “800 MiB” từ công cụ khác khi chưa quy đổi và hiểu cách công cụ định nghĩa memory.

## 2. Từ FPS sang ngân sách frame time

FPS là số khung hình quan sát theo giây, còn **frame time** là thời gian một khung được xử lý/trình bày trong một chuỗi frame. Với một nhịp hiển thị ổn định, ngân sách lý thuyết:

\[
B_{\mathrm{frame}}=\frac{1000\ \mathrm{ms}}{\mathrm{targetFPS}}.
\]

| Mục tiêu | Ngân sách lý thuyết | Ý nghĩa |
| --- | ---: | --- |
| **30 FPS** | **33,33 ms/frame** | Mốc thường dùng cho một số cấu hình máy yếu, **không được tự chuyển** từ 60 xuống 30 để báo PASS. |
| **60 FPS** | **16,67 ms/frame** | Mục tiêu chính của bài. |
| **90 FPS** | **11,11 ms/frame** | Có thể liên quan màn hình tần số cao/XR khi nền tảng và ứng dụng hỗ trợ. |
| **120 FPS** | **8,33 ms/frame** | Ngân sách chặt; phụ thuộc màn hình và cài đặt frame pacing. |

**Lưu ý thực tế:** màn hình 60 Hz, VSync, `Application.targetFrameRate`, nhiệt độ, lịch CPU/GPU và hệ điều hành có thể làm frame được trình bày theo nhịp 16,67/33,33 ms. Đo frame time của game trên target thực tế, không lấy `1 / Application.targetFrameRate` làm kết quả đã đạt.

### P50, P95 và hitch

Với \(N\) frame samples dương đã sắp tăng dần, cách tính **nearest-rank P95** trong bài:

\[
\mathrm{P95}=x_{\lceil 0{,}95N\rceil}.
\]

P50 là trung vị theo quy tắc phân vị đã chọn; các công cụ phân tích khác có thể dùng **nội suy** nên cần ghi phương pháp. P95 nhấn mạnh phần chậm của phân bố hơn FPS trung bình; **P95 không bắt mọi giật hiếm**. Ví dụ 20 frame: 19 frame 10 ms và một frame 40 ms cho **P95 nearest-rank = 10 ms**, còn **max = 40 ms**. Vì vậy ghi thêm P99/max hoặc số frame vượt ngân sách khi cần.

Trong bài, tiêu chí **P95 frame time ≤ 16,67 ms** phải đạt ở **cả hai lần đo đầu phiên và quanh phút 20**; một lần PASS không thay thế lần còn lại. Thực tế cần nhìn frame pacing và tỷ lệ frame vượt 16,67 ms chứ không chỉ dùng một giá trị duy nhất.

### CPU và GPU có thể làm việc chồng lấp

Không cộng `Main Thread 11 ms + Render Thread 4 ms + GPU 18 ms = 33 ms` để kết luận frame time 33 ms. CPU render preparation và GPU có thể chạy **đồng thời trên những frame khác nhau**, có hàng đợi và đồng bộ. Một phép đo GPU 18 ms và frame P95 21 ms là hợp lý, nhưng **GPU 18 ms + CPU 11 ms không phải phép tính tổng thời gian frame**.

| Số đo | Nó trả lời | Điều không được suy ra |
| --- | --- | --- |
| **Observed frame time** | Người chơi gặp nhịp frame nhanh/chậm ra sao trong tuyến đo. | Tự xác định lỗi thuộc shader hay C# chỉ từ một số. |
| **Main Thread CPU** | Chi phí script, animation, physics, rendering submission trên luồng chính. | Không đại diện toàn bộ CPU pipeline khi có job/render thread. |
| **Render Thread CPU** | Chi phí chuẩn bị/đẩy lệnh render tùy graphics API. | Không được cộng thẳng với Main Thread nếu hai công việc chồng lấp. |
| **GPU frame duration** | GPU mất bao lâu với workload đo được. | Không tự bằng thời gian hiển thị do VSync, queue, async và GPU timestamp. |
| **Peak memory** | Sức ép bộ nhớ theo metric công cụ đã chọn. | Không thể gọi mọi phần reserved/cache là leak. |

Phải so **cùng loại metric, công cụ, thiết bị, build và kịch bản**, chú ý số liệu CPU/GPU có thể lệch frame tương ứng khi GPU pipeline chạy sau CPU. **Công cụ profiler cũng có chi phí đo**, nên dùng số liệu profiler để tìm nguyên nhân, rồi kiểm tra frame pacing trên build đại diện khi bỏ các chế độ đo nặng.

## 3. Cố định môi trường trước khi đo

Một so sánh A/B thiếu kiểm soát có thể cho cảm giác cải thiện sai vì camera quay lệch, chất lượng đồ họa đổi hoặc build khác backend.

### Phiếu cấu hình baseline

| Trường | Cần ghi |
| --- | --- |
| Project/build | Source commit, Unity Editor/package versions, URP asset/Renderer asset, Build Profile, scripting backend, Development/Release flags. |
| Device | Mã máy, OS, GPU/CPU, RAM, display resolution và refresh rate, trạng thái nguồn/pin. |
| Rendering | Orientation, render scale, MSAA, HDR, post-processing, shadow distance/cascades, LOD bias, texture quality/compression. |
| Performance pacing | VSync/targetFrameRate, dynamic resolution, screen refresh policy, background apps khi có thể kiểm soát. |
| Scene/route | Scene version, checkpoint đầu, camera path, input sequence, số enemy/particles, vị trí trigger, network/offline state. |
| Thời điểm | Warm-up, cửa sổ lấy mẫu, thử sau 20 phút, trạng thái nhiệt nếu hệ điều hành cung cấp. |
| Dữ liệu | Frame P50/P95/max, CPU/GPU durations, GC, memory peak, screenshot/video mốc quan trọng, bug list. |

**Không suy nguyên nhân nhiệt độ chỉ vì P95 phút 20 cao hơn phút đầu.** Cần đo/tham chiếu trạng thái nhiệt mà thiết bị cung cấp khi có, clock/frequency nếu công cụ hỗ trợ và kiểm tra tải thực tế. Một texture được tải trễ hoặc GC spike cũng có thể gây frame chậm ở phút 20.

### Quy trình chạy từng lượt

1. Làm sạch điều kiện thử **có chủ đích**: đóng mở app, reset checkpoint theo quy tắc, xóa cache chỉ khi ca đó yêu cầu; không xóa mọi cache ở lượt A nhưng giữ cache ở lượt B.
2. Khởi động Player **đúng thiết bị**, cho ổn định và hoàn tất tải asset/shader cần thiết. Ghi các frame loading riêng nếu chúng nằm trong yêu cầu gameplay.
3. Thực hiện cùng tuyến di chuyển/nhìn camera và tương tác, tốt nhất bằng **recorded input/automated replay** hoặc hướng dẫn bước có timestamp. Đừng dùng hai lượt gameplay khác nhau để so tổng frame time.
4. Thu frame samples đủ lớn trong một cửa sổ được định nghĩa, ví dụ **60 giây** sau warm-up; ghi số mẫu và cách tính P95.
5. Duy trì cùng hoạt động cho tới mốc **phút 20**, chạy lại tuyến và thu thêm một cửa sổ riêng. Đây **không phải** kéo dài cửa sổ đầu phiên rồi lấy một P95 chung.
6. Chụp hình **cùng camera/time/scene** để so shadow, text, AA, LOD; không sửa exposure/post-processing ngoài thay đổi đang thử.
7. Lưu kết quả với **run ID** và git commit, chú thích mọi khác biệt ngoài dự kiến; nếu xuất hiện bất thường, lặp lại thử nghiệm trước khi kết luận.

## 4. Chất lượng hình ảnh phải có tiêu chí kiểm tra cụ thể

Để tránh tranh luận “mờ một chút vẫn ổn”, trước khi tối ưu hãy xác định những hình ảnh nào **không được suy giảm** và ảnh so sánh ở những mốc nào.

### Một rubric minh họa, không phải chuẩn chung

| Điểm | Đặc điểm |
| ---: | --- |
| **5/5** | UI rõ; silhouette nhân vật và đối tượng tương tác dễ đọc; bóng/LOD/hiệu ứng ổn định; không thấy lỗi gây chú ý trong tuyến. |
| **4/5** | Có giảm chi tiết nhỏ ở xa nhưng không ảnh hưởng nhận biết, tương tác hoặc phong cách đã duyệt; không có blocker. |
| **3/5** | Hiệu ứng/màu sắc hoặc bóng bị giản lược rõ rệt, ảnh hưởng cảm nhận; cần duyệt lại yêu cầu nghệ thuật. |
| **2/5** | UI/chi tiết gameplay bị nhòe, popping hoặc mất hình làm khó chơi. |
| **1/5** | Lỗi hình nghiêm trọng: mất vật thể cần thấy, nhấp nháy, hiệu ứng vỡ hoặc hình không thể sử dụng. |

**Điểm ≥ 4/5 vẫn chưa đủ nếu có lỗi nghiêm trọng** như biểu tượng tương tác mờ đến mức đọc sai, nhân vật xuyên camera hoặc mục tiêu biến mất. Ghi thêm cờ `criticalVisualIssue` bắt buộc **false** và checklist từng cảnh.

### Ma trận ảnh trước/sau

| Mốc capture | Cần giữ | Cần soi |
| --- | --- | --- |
| **P1 — Biển tên + UI tương tác** | Chữ/tương phản/vùng chạm rõ ở cùng kích thước màn hình. | Render scale/upscaler, sharpening, aliasing trên chữ. |
| **P2 — Dưới tán cây** | Nhân vật tách khỏi nền, bóng cho biết vị trí/độ sâu. | Shadow distance, cascade transitions, contact shadows. |
| **P3 — Sương/VFX trước nguồn sáng** | Không che mục tiêu hoặc gây dải màu/phân lớp khó nhìn. | Transparent overdraw, particle size/count, blending. |
| **P4 — Nhìn xa dọc lối đi** | Silhouette tương tác và tuyến đi vẫn đọc được. | LOD popping, culling distance, texture mipmaps. |
| **P5 — Chuyển cảnh/đêm hoặc indoor** | Không flicker, exposure jump hoặc thiếu asset sau load. | Shader variants, post-processing, texture streaming. |

Không đánh giá chỉ bằng ảnh thu nhỏ hoặc một screenshot có FPS overlay. Hãy so **ảnh tại độ phân giải hiển thị thật** và video ngắn khi cần phát hiện temporal shimmer/LOD popping; lấy ảnh cùng camera/FOV/lighting và không chỉnh ảnh hậu kỳ để “cân bằng” sai lệch.

## 5. Tìm nút thắt trước khi sửa

Một lời khuyên như “giảm polygon là nhanh hơn” có thể vô ích nếu GPU đang nghẽn ở pixel shading hoặc particle alpha overdraw. Tối ưu có cơ sở bắt đầu bằng **quan sát đúng tài nguyên bận nhất** trong **cảnh gây chậm thực tế**.

### Công cụ Unity và câu hỏi tương ứng

| Công cụ | Tìm gì? | Giới hạn |
| --- | --- | --- |
| **Profiler > CPU Usage / Timeline** | Main Thread, scripts, physics, animation, rendering preparation, waiting, GC allocations/spikes. | Editor thêm overhead; một marker tổng không chứng minh nguyên nhân ở shader. |
| **Profiler > GPU Usage** | GPU workload theo render passes/shading nếu platform/backend hỗ trợ. | GPU profiling không phải cấu hình nào cũng khả dụng/chính xác; kiểm tra trên player/device. |
| **Frame Debugger** | Camera nào, render pass nào, draw event, material, render queue, render target và chuỗi clear/draw. | Chủ yếu phục vụ phân tích lệnh render; **không đo chính xác chi phí GPU của từng draw**. |
| **Rendering Statistics / Profiler Rendering** | Draw calls, batches, SetPass, triangles/vertices theo engine pipeline. | Batching/instancing/multi-pass có thể làm draw count khác số GameObject. |
| **Memory Profiler** | Texture, mesh, AudioClip, managed/native allocations, references khi snapshot. | Allocated/reserved và cache không đồng nghĩa memory leak. |
| **Profiler > Physics / custom markers** | FixedUpdate, collision queries, script loops, sinh/nhả prefab. | Chỉ cần đào sâu khi CPU bottleneck ở các phần này. |
| **Platform profilers** | GPU counters, nhiệt/clock/frame pacing do thiết bị/hệ điều hành cung cấp. | Dữ liệu và quyền truy cập thay đổi tùy Android/iOS/driver. |

### Quy trình phân nhóm

1. **Tìm frame chậm:** xác định đoạn đường/gameplay nào làm frame time tăng. Nếu chỉ chậm lần đầu do shader compilation hoặc load assets, đó là nhánh **warm-up/loading**; nếu chậm mỗi lần nhìn sương, ưu tiên nhánh **rendering**.
2. **So CPU với GPU:** nếu GPU duration thường cao, giả thuyết đầu tiên có thể là render scale, overdraw, shadow, post-processing hoặc shader cost. Nếu Main Thread gần như chiếm nhịp frame, xem C#/UI/physics/animation/submit; không dùng giảm texture resolution để sửa mọi spike CPU.
3. **Xem frame bằng Frame Debugger:** camera nào đang vẽ nhiều? Có shadow caster pass, transparent quads lớn, post-processing full-screen, nhiều vật liệu khác nhau hay cùng object bị vẽ nhiều lượt? Xác minh bằng sự kiện render trước khi thay thiết lập.
4. **Chỉ chọn một thay đổi:** ví dụ giảm kích thước màn sương; ghi “dự kiến giảm overdraw tại P3 mà không làm mất tương phản nhân vật”.
5. **Đo lại và nhìn lại:** nếu thời gian giảm nhưng chất lượng không đạt, thay đổi **FAIL** hoặc cần chỉnh sửa để cân bằng, không tự gọi là tối ưu thành công.

### Dấu hiệu thường gặp và giả thuyết ưu tiên

| Dấu hiệu | Thử điều tra | Bẫy diễn giải |
| --- | --- | --- |
| GPU cao khi hướng về lớp sương/particle | Transparent overdraw, full-screen effects, blend/material complexity. | Thấy ít draw calls không có nghĩa ít pixel bị tô lặp. |
| GPU cao ở khu cây có bóng | Shadow map resolution/distance/cascades, shadow casters và soft shadows. | Chỉ tắt toàn bộ shadow có thể phá depth cues cần cho gameplay. |
| CPU cao khi xuất hiện nhiều enemy | Instantiate/Destroy, Update loops, AI/physics, animation, GC. | Chỉ giảm render scale thường không sửa CPU spike. |
| Rendering CPU/SetPass lớn | Material variants, shader pass switching, batching, số camera. | Bật GPU instancing không bảo đảm tương thích mọi shader/material/SRP Batcher. |
| Peak memory cao, GPU time vừa phải | Texture compression, mipmaps, asset lifetime, AudioClip và mesh duplication. | Giảm draw call không trực tiếp giải phóng texture memory. |
| Giật khi nhìn xa hoặc đổi scene | LOD/mipmap/texture streaming, Addressables loading, shader compilation. | Không quy tất cả vào “địa hình quá nhiều polygon”. |
| UI mờ sau đổi render scale | Resolution/upscaling, font sampling, UI render path. | P95 cải thiện nhưng **chất lượng bắt buộc có thể fail**. |

### Không tự suy nguyên nhân từ một marker

Một marker CPU như **WaitForPresent** hoặc thời gian render thread chờ GPU có thể phản ánh GPU/backpressure, nhưng cách diễn giải còn tùy Unity version/graphics API và profiler mode. Nếu CPU “nhàn” nhưng observed frames vẫn chậm, cần xem VSync, GPU và workload đồng bộ. Ngược lại, khi GPU profiling không có dữ liệu, đừng ghi `GPU=0 ms`; đánh dấu **NOT_MEASURED** rồi dùng phương pháp quan sát/thiết bị phù hợp.

## 6. Các nhóm thay đổi cần cân giữa hiệu năng và hình ảnh

### 6.1. Render scale, upscaling và độ phân giải

Trong nhiều cấu hình URP, **Render Scale** thay kích thước render nội bộ cho camera; giảm scale có thể giảm số pixel phải shading. Nhưng lợi ích phụ thuộc bottleneck, post-processing, MSAA, phần UI được render ở giai đoạn nào và thuật toán upscale.

- **Thử:** giảm một bước có kiểm soát, ví dụ `1,0 → 0,9`, giữ nguyên cảnh/camera/quality khác, đo GPU và frame P95.
- **Soi chất lượng:** P1 chữ UI, P3 sương, chi tiết mỏng/đường dây, shimmering khi camera di chuyển. Nếu upscale làm chữ hoặc dấu tương tác mờ, **không đạt cổng chất lượng**.
- **Đừng kết luận trước:** scale `0,8` không có nghĩa GPU time giảm đúng 36%. Số pixel nội bộ xấp xỉ \(0{,}8^2=0{,}64\) so với scale 1, nhưng nhiều phần frame không tỷ lệ theo pixel count.
- **Dynamic resolution:** nếu dùng tự động, ghi scale thực theo từng frame. Khi so A/B độc lập, thường cố định scale trước; nếu dynamic resolution thay đổi liên tục, cần kèm thông tin scale và chất lượng nhìn thấy.

### 6.2. Bóng đổ và ánh sáng

Trong URP, các lựa chọn như **shadow distance**, số cascades, shadow map resolution, soft shadows, additional-light shadows hoặc loại đèn có thể tăng workload. Các trường/tên chính xác tùy URP version và asset cấu hình.

- Đầu tiên xác định **đèn/pass nào** gây chi phí, thay vì tắt mọi bóng. Kiểm tra shadow events trong Frame Debugger.
- Giảm shadow distance ở nơi người chơi ít nhìn xa, cân nhắc cascade/resolution, giới hạn bóng đèn phụ, cân nhắc baked/mixed lighting cho đối tượng tĩnh khi phù hợp.
- Xem P2: nhân vật, vật thể tương tác và bề mặt đi lại có còn **đủ tín hiệu chiều sâu** không? Bóng có giật hoặc cắt đột ngột khi camera đi qua ngưỡng không?
- **Không suy CPU culling = shadow rendering:** giảm số shadow casters có thể giúp render pass khác nhưng phải đo đúng GPU/CPU.

### 6.3. Alpha overdraw và VFX

Một particle quad lớn phủ phần lớn màn hình có thể tô nhiều lớp pixel dù chỉ là một vài draw calls. Khi vùng P3 gây chậm:

- Thu hẹp diện tích VFX được vẽ, giảm số lớp particle chồng nhau, thay sprite/quads quá lớn, dùng mesh hoặc shader đơn giản hơn nếu giữ được hình ảnh.
- Giữ vùng nhìn quan trọng: silhouette người chơi, tâm điểm tương tác, tín hiệu dẫn đường.
- So hiệu ứng chuyển động bằng **video hoặc cùng đoạn camera replay**, không chỉ ảnh tĩnh; giảm quá mạnh có thể làm bối cảnh trống hoặc lộ các seam.
- Nếu VFX còn tham gia gameplay (khói che tầm nhìn, đạn/trạng thái), phải kiểm tra **logic gameplay** và khả năng nhận biết của người chơi, không chỉ GPU.

### 6.4. LOD, occlusion culling và khoảng nhìn

- Dùng **LODGroup** hoặc hệ LOD của môi trường phù hợp khoảng cách, nhưng xác nhận transitions; vật thể nhiệm vụ, biển chỉ đường, silhouette kẻ địch không được biến mất sớm.
- **Occlusion culling** hữu ích nếu scene thật sự có các bức tường/vùng che lớn và pipeline/platform hỗ trợ. Rừng thưa nhiều vật thể nhỏ có thể không được lợi như khu nhà kín; phải đo.
- Kiểm tra **bounds/culling distances**: culling có thể giảm chi phí nhưng gây popping khi chạy nhanh. Không cắt vật thể quan trọng chỉ để giảm draw count.
- Với **terrain/tree streaming**, số lượng GameObject, foliage shader/alpha overdraw, shadow caster và collider đều cần xem; chỉ giảm triangle count không sửa mọi nút thắt.

### 6.5. Batching, instancing và thay đổi material

- **SRP Batcher** có thể giúp CPU giảm chi phí thiết lập draw cho shader/material tương thích. Xác minh shader pipeline tương thích, không chỉ gạt một checkbox.
- **GPU instancing** hỗ trợ nhiều instance cùng mesh/material trong điều kiện shader và pipeline phù hợp; nó không tự động giảm pixel overdraw hoặc mọi GPU workload.
- **Static batching** có lợi với geometry tĩnh trong một số tình huống nhưng có trade-off bộ nhớ/dữ liệu; không đánh dấu mọi object là static một cách mù quáng.
- **Material variants/dynamic parameters** có thể phá batching hoặc tăng số lần state change. Đo SetPass, batches và runtime memory; giảm SetPass mà P95 không cải thiện đáng kể có thể là dấu hiệu bottleneck vẫn ở GPU pixel cost.

### 6.6. Texture, mipmaps và bộ nhớ

Khi peak memory cao, kiểm tra kích thước texture import, **platform-specific compression**, mipmaps, texture streaming, sprites/atlases, RenderTexture và asset lifetime. Không thay mọi texture về chất lượng thấp nếu người chơi cần đọc UI hoặc nhận biết vật phẩm.

- Texture ở xa có thể dùng mipmaps phù hợp; một số UI texture/chữ cần giữ mức sắc nét cao.
- Với Android/iOS, chọn **định dạng nén phù hợp thiết bị hỗ trợ** và test trên thiết bị thật; định dạng không tương thích có thể gây fallback, biến đổi hình hoặc tăng RAM.
- Giải phóng `RenderTexture`, Addressables handles hoặc instance đã hết owner theo vòng đời; đo snapshots **trước/sau nhiều vòng chơi** trước khi gọi leak.
- **Bộ nhớ giảm không tự động làm frame time đạt**; giữ cả hai cổng riêng.

### 6.7. Script, physics, animation và UI nếu CPU đang nghẽn

Nếu CPU chậm, đưa chi phí về đúng hệ thống: object pooling thay `Instantiate/Destroy` liên tục, hạn chế tìm component mỗi frame, giảm truy vấn vật lý không cần thiết, sắp thời gian làm việc theo frame budget và kiểm tra `FixedUpdate`. Với UI, phân tích Canvas rebuild/layout/overdraw hoặc UI Toolkit scheduling theo công nghệ dự án sử dụng. Với âm thanh, kiểm tra số voice, tải/giải mã clip và asset memory; **không tắt âm thanh quan trọng** chỉ vì đo một frame có spike.

**Quy tắc chọn thay đổi:** hỏi “bottleneck nào sẽ giảm?”, “ảnh hoặc gameplay nào có nguy cơ xấu đi?”, “sẽ đo bằng công cụ và kịch bản nào?”, “điều kiện hoàn nguyên là gì?”. Nếu không trả lời được, chưa có giả thuyết kiểm thử tốt.

## 7. Một vòng thí nghiệm: đọc số liệu trước khi quyết định

Giả sử baseline “Vịnh Ánh Sáng” trên **Android M**, cùng màn hình, đường chạy, độ sáng và build variant. Profiler cho thấy khi nhìn vào vùng sương phủ nửa màn hình, GPU time tăng rõ; Frame Debugger chỉ ra nhiều lớp transparent được vẽ chồng nhau. Các số **dưới đây hoàn toàn giả lập**, dùng để thực hành suy luận; phải thay bằng số liệu thiết bị của dự án.

### Baseline và các thay đổi **độc lập**

Tất cả các lượt A–E đều **bắt đầu từ baseline nguyên gốc**, mỗi lượt chỉ thực hiện thay đổi được mô tả. Không áp các thay đổi A, B rồi C nối tiếp trong bảng này.

| Lượt | Thay đổi so baseline | P95 đầu phiên | P95 phút 20 | Main CPU P95 | GPU P95 | Peak memory | Điểm ảnh / lỗi nghiêm trọng |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Base** | URP mặc định của prototype | **26,4 ms** | **31,0 ms** | 11,3 ms | 22,8 ms | 742 MiB | 4/5; không |
| **A** | Rút ngắn shadow distance, giữ bóng gần | 20,8 ms | 23,5 ms | 11,2 ms | 17,6 ms | 741 MiB | 4/5; không |
| **B** | Giảm render scale từ 1,0 xuống 0,75 | 16,1 ms | 18,0 ms | 11,1 ms | 13,2 ms | 738 MiB | 2/5; **chữ UI bị nhòe** |
| **C** | Thu nhỏ diện tích quad sương và giảm lớp particle chồng | **16,4 ms** | **16,5 ms** | 11,4 ms | 14,1 ms | 740 MiB | 4/5; không |
| **D** | Chỉ điều chỉnh cấu hình batching/SRP Batcher | 25,7 ms | 29,1 ms | 9,1 ms | 22,4 ms | 741 MiB | 4/5; không |
| **E** | Chỉ đổi texture import/compression phù hợp target | 25,8 ms | 30,2 ms | 11,2 ms | 22,0 ms | **592 MiB** | 4/5; không |

Tất cả giá trị thời gian trong bảng dùng **ms**; CPU/GPU P95 là số đo riêng, **không cộng lại**. Điểm chất lượng do rubric và ảnh P1–P5 đánh giá, **không phải kết quả tự suy từ FPS**.

### Đọc đúng dữ liệu

1. **Base:** bộ nhớ và điểm ảnh đạt ngưỡng, nhưng P95 đầu phiên **26,4 > 16,67** và phút 20 **31,0 > 16,67** ⇒ **FAIL mục tiêu 60 FPS**.
2. **A:** cải thiện đáng kể thời gian render so với Base, vẫn **20,8/23,5 > 16,67** ⇒ **chưa đạt** cổng frame. Không tính “còn thiếu 4,1 ms” rồi tùy tiện trừ lợi ích từ một lượt khác.
3. **B:** đầu phiên **16,1 ≤ 16,67** nhưng phút 20 **18,0 > 16,67**; hơn nữa **2/5 < 4/5** và UI mờ ⇒ **FAIL** dù GPU time giảm nhiều.
4. **C:** P95 đầu phiên **16,4 ≤ 16,67**, phút 20 **16,5 ≤ 16,67**; bộ nhớ **740 ≤ 800 MiB**, điểm ảnh **4/5**, không có lỗi nghiêm trọng ⇒ **PASS các cổng minh họa trên Android M trong kịch bản đã đo**. Vì khoảng đệm với 16,67 ms nhỏ, vẫn cần lặp lại và kiểm tra thiết bị/chặng chơi khác trước khi phát hành.
5. **D:** Main CPU giảm từ 11,3 xuống 9,1 ms nhưng GPU gần như vẫn cao; frame P95 không đạt. Đây là ví dụ **tối ưu một nút không chi phối frame** có thể có ích cục bộ nhưng không giải quyết yêu cầu.
6. **E:** bộ nhớ giảm từ 742 xuống **592 MiB**, vẫn thiếu frame budget. Có thể giữ như một cải thiện bộ nhớ **sau khi kiểm tra ảnh và phiên bản build**, nhưng **không gọi bản E đạt yêu cầu 60 FPS**.

**Không tự tuyên bố A + E hoặc A + C sẽ bằng tổng các mức cải thiện.** Nếu muốn kết hợp hai thay đổi, tạo một artifact mới, đo lại đủ các chỉ số và xem ảnh thật; CPU/GPU workload, batching, cache và render pipeline có thể tương tác phi tuyến.

### Ví dụ tính cải thiện, không phải phép cộng thời gian luồng

Ở lượt C, P95 đầu phiên giảm từ **26,4 xuống 16,4 ms**, tức giảm **10,0 ms** hay khoảng:

\[
\frac{26{,}4-16{,}4}{26{,}4}\times100\%\approx37{,}9\%.
\]

Phép tính này so **cùng đại lượng P95** giữa hai run, không nói số frame time giảm theo đúng tỷ lệ trên mọi frame. Lượt D giảm CPU Main P95 **2,2 ms**, nhưng không suy được “tổng frame nhanh hơn 2,2 ms” vì workload đang chịu giới hạn GPU/đồng bộ.

### Trường hợp 30 FPS

Base có P95 **31,0 ms** ở phút 20, dưới ngân sách 30 FPS **33,33 ms** theo số liệu mô phỏng. Điều đó **không** có nghĩa Base đạt yêu cầu ban đầu, vì yêu cầu đã chốt **60 FPS**. Chỉ đề xuất quality tier 30 FPS khi sản phẩm thật chấp nhận thay đổi mục tiêu, có thêm kiểm thử frame pacing, cảm giác điều khiển và UX, và ghi quyết định như một **mốc sản phẩm mới**, không sửa báo cáo cũ.

## 8. C# thu mẫu thời gian khung hình để minh họa P95

Một lớp đo nhẹ giúp người học so **cùng quy tắc tính phân vị** giữa các lượt. Dưới đây là một công cụ thực hành, **không thay thế Unity Profiler hoặc profiler nền tảng**: nó lấy `Time.unscaledDeltaTime` ở `Update`, phản ánh khoảng thời gian frame Unity thông báo, không tách CPU/GPU hay xác minh đúng thời điểm trình bày vật lý.

### `PrototypeFrameMetrics.cs` — hàm phân vị thuần

```csharp
using System;
using System.Collections.Generic;

public static class PrototypeFrameMetrics
{
    // Nearest-rank percentile, 1..100, không sửa dữ liệu gốc.
    public static float PercentileNearestRank(
        IReadOnlyList<float> samplesMs, int percent)
    {
        if (samplesMs == null || samplesMs.Count == 0)
            throw new ArgumentException(
                "Cần ít nhất một frame sample.");
        if (percent < 1 || percent > 100)
            throw new ArgumentOutOfRangeException(
                nameof(percent));

        float[] sorted = new float[samplesMs.Count];
        for (int i = 0; i < samplesMs.Count; i++)
        {
            float sample = samplesMs[i];
            if (float.IsNaN(sample) ||
                float.IsInfinity(sample) || sample <= 0f)
                throw new ArgumentException(
                    "Frame time phải hữu hạn và dương.");

            sorted[i] = sample;
        }

        Array.Sort(sorted);
        int index = (int)Math.Ceiling(
            percent * sorted.Length / 100.0) - 1;
        return sorted[index];
    }
}
```

Đây là cách tính **nearest rank**, dễ kiểm chứng bằng bảng. Khi so với Unity Profiler, một công cụ telemetry hoặc bảng tính có percentile nội suy, giá trị có thể khác vài phần ms; ghi rõ phương pháp và số mẫu thay vì chọn cách tính có kết quả đẹp hơn.

### `PrototypeFrameSampler.cs` — tập mẫu ở Player

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class PrototypeFrameSampler : MonoBehaviour
{
    [SerializeField] private string runId = "run-001";
    [SerializeField, Min(0)] private int warmupFrames = 120;
    [SerializeField, Min(100)] private int captureFrames = 3600;

    private readonly List<float> samples =
        new List<float>(3600);
    private int framesSkipped;
    private bool capturing;

    // Có thể nối hàm này vào nút UI của Development Build
    // khi bắt đầu tuyến đo, kể cả ở thời điểm phút 20.
    public void BeginCapture()
    {
        samples.Clear();
        if (samples.Capacity < captureFrames)
            samples.Capacity = captureFrames;
        framesSkipped = 0;
        capturing = true;
    }

    private void Update()
    {
        if (!capturing)
            return;

        if (framesSkipped < warmupFrames)
        {
            framesSkipped++;
            return;
        }

        float ms = Time.unscaledDeltaTime * 1000f;
        if (float.IsNaN(ms) ||
            float.IsInfinity(ms) || ms <= 0f)
            return;

        samples.Add(ms);
        if (samples.Count >= captureFrames)
            CompleteCapture();
    }

    private void CompleteCapture()
    {
        capturing = false;

        float p50 = PrototypeFrameMetrics.
            PercentileNearestRank(samples, 50);
        float p95 = PrototypeFrameMetrics.
            PercentileNearestRank(samples, 95);
        float p99 = PrototypeFrameMetrics.
            PercentileNearestRank(samples, 99);

        // Log MỘT lần sau khi đã ngừng lấy mẫu.
        Debug.Log(
            $"[FRAME_RUN] id={runId} " +
            $"count={samples.Count} " +
            $"p50Ms={p50:F3} p95Ms={p95:F3} " +
            $"p99Ms={p99:F3}");
    }
}
```

**Cách dùng đúng:** đặt script trên object quản lý ở bootstrap scene, nối `BeginCapture()` vào UI/dev command, chạy cùng replay/camera route. Hai lượt đầu phiên và phút 20 phải có **run IDs riêng** hoặc nhãn cửa sổ đo khác nhau. Công cụ đo **3.600 frames**, không đo “chính xác 60 giây” nếu FPS thay đổi; ở 30 FPS, cùng 3.600 frames kéo dài lâu hơn so với 60 FPS. Khi tiêu chí yêu cầu một **khoảng thời gian cố định**, thay đổi phương án lấy mẫu dựa trên thời gian monotonic/thiết bị và ghi lại chính sách lấy mẫu.

Không gọi `Debug.Log` trong từng frame mẫu; không sort/allocate trong vòng lặp `Update` (đoạn trên chỉ cấp lại capacity khi bắt đầu và sort sau khi kết thúc). Tuy nhiên `Time.unscaledDeltaTime` vẫn bao gồm ảnh hưởng VSync, frame pacing, background/loading và không tương đương GPU timestamps. Dùng Profiler/Frame Debugger để **xác định nút thắt**, và ghi dữ liệu đo độc lập trên player để quyết định.

## 9. C# và NUnit: tiêu chí PASS phải gắn với cả hình ảnh lẫn frame time

Một bảng đo hiệu năng rất dễ gây hiểu lầm nếu chỉ có cột “P95 đạt”. Hãy đưa **các tiêu chí bắt buộc** vào một bộ rule độc lập để người tổng hợp dữ liệu không được tự bỏ qua ảnh mờ, memory peak hoặc P95 sau 20 phút.

### `PrototypeAcceptanceRules.cs`

```csharp
using System;
using System.Collections.Generic;

public struct PrototypeAcceptanceInput
{
    public float firstWindowP95Ms;
    public float minute20WindowP95Ms;
    public float peakMemoryMiB;
    public int imageQualityScore;
    public bool criticalVisualIssue;
    public bool gameplayRegression;
}

public static class PrototypeAcceptanceRules
{
    public const float FrameBudgetMs = 1000f / 60f;
    public const float MemoryBudgetMiB = 800f;
    public const int MinimumImageScore = 4;

    private static bool ValidPositive(float value)
    {
        return !float.IsNaN(value) &&
               !float.IsInfinity(value) &&
               value > 0f;
    }

    public static List<string> GetBlockers(
        PrototypeAcceptanceInput input)
    {
        var blockers = new List<string>();

        if (!ValidPositive(input.firstWindowP95Ms))
            blockers.Add("Thiếu hoặc sai P95 đầu phiên.");
        else if (input.firstWindowP95Ms > FrameBudgetMs)
            blockers.Add("P95 đầu phiên vượt ngân sách.");

        if (!ValidPositive(input.minute20WindowP95Ms))
            blockers.Add("Thiếu hoặc sai P95 phút 20.");
        else if (input.minute20WindowP95Ms > FrameBudgetMs)
            blockers.Add("P95 phút 20 vượt ngân sách.");

        if (!ValidPositive(input.peakMemoryMiB))
            blockers.Add("Thiếu hoặc sai số đo bộ nhớ.");
        else if (input.peakMemoryMiB > MemoryBudgetMiB)
            blockers.Add("Bộ nhớ đỉnh vượt ngân sách.");

        if (input.imageQualityScore < 1 ||
            input.imageQualityScore > 5)
            blockers.Add("Điểm chất lượng hình ảnh không hợp lệ.");
        else if (input.imageQualityScore < MinimumImageScore)
            blockers.Add("Chất lượng hình ảnh dưới mức yêu cầu.");

        if (input.criticalVisualIssue)
            blockers.Add("Có lỗi hình ảnh nghiêm trọng.");

        if (input.gameplayRegression)
            blockers.Add("Có lỗi hồi quy gameplay.");

        return blockers;
    }
}
```

**Không cố biến đánh giá thị giác thành một giá trị do profiler tự tính.** `imageQualityScore` và `criticalVisualIssue` phải do người kiểm thử/thiết kế đánh giá theo rubric, cùng screenshot/video và các bước tái hiện. `peakMemoryMiB` phải đến từ cùng loại phép đo thực trên thiết bị; không tự tạo số bộ nhớ bằng `GC.GetTotalMemory`, vì nó chỉ phản ánh một phần managed memory và không phải peak resident memory của ứng dụng.

### `PrototypeAcceptanceRulesTests.cs` (Edit Mode)

Tạo một Edit Mode test assembly có reference tới assembly chứa hai lớp rule/metrics. Các test **không chạy Unity Profiler hoặc render một scene thật**; chúng chỉ kiểm tra công thức và quyết định trên dữ liệu giả lập.

```csharp
using System;
using NUnit.Framework;

public sealed class PrototypeAcceptanceRulesTests
{
    private static PrototypeAcceptanceInput Candidate(
        float first, float minute20, float memoryMiB,
        int quality = 4, bool critical = false)
    {
        return new PrototypeAcceptanceInput
        {
            firstWindowP95Ms = first,
            minute20WindowP95Ms = minute20,
            peakMemoryMiB = memoryMiB,
            imageQualityScore = quality,
            criticalVisualIssue = critical,
            gameplayRegression = false
        };
    }

    [Test]
    public void NearestRankP95_CanMissARareMaximum()
    {
        // Với 20 frame: P95 nearest rank là phần tử thứ 19,
        // P99 nearest rank là phần tử thứ 20.
        var frames = new float[20];
        for (int i = 0; i < 19; i++)
            frames[i] = 10f;
        frames[19] = 40f;

        Assert.AreEqual(10f,
            PrototypeFrameMetrics.PercentileNearestRank(
                frames, 95));
        Assert.AreEqual(40f,
            PrototypeFrameMetrics.PercentileNearestRank(
                frames, 99));
    }

    [Test]
    public void Percentile_DoesNotModifyItsInput()
    {
        float[] frames = { 30f, 10f, 20f, 40f };
        Assert.AreEqual(40f,
            PrototypeFrameMetrics.PercentileNearestRank(
                frames, 95));
        CollectionAssert.AreEqual(
            new[] { 30f, 10f, 20f, 40f }, frames);
    }

    [Test]
    public void PercentileRejectsInvalidFrameTime()
    {
        Assert.Throws<ArgumentException>(() =>
            PrototypeFrameMetrics.PercentileNearestRank(
                new[] { 10f, 0f, 20f }, 95));
    }

    [Test]
    public void BaselineFailsFrameBudget()
    {
        var blockers = PrototypeAcceptanceRules.GetBlockers(
            Candidate(26.4f, 31.0f, 742f));
        Assert.That(blockers,
            Has.Some.Contains("P95 đầu phiên"));
        Assert.That(blockers,
            Has.Some.Contains("P95 phút 20"));
    }

    [Test]
    public void BlurryUIFailsEvenWhenFirstP95Passes()
    {
        var blockers = PrototypeAcceptanceRules.GetBlockers(
            Candidate(16.1f, 18.0f, 738f, 2, true));

        Assert.That(blockers,
            Has.Some.Contains("Chất lượng hình ảnh"));
        Assert.That(blockers,
            Has.Some.Contains("Có lỗi hình ảnh nghiêm trọng"));
        Assert.That(blockers,
            Has.Some.Contains("P95 phút 20"));
    }

    [Test]
    public void OverdrawCandidatePassesAllExampleGates()
    {
        var blockers = PrototypeAcceptanceRules.GetBlockers(
            Candidate(16.4f, 16.5f, 740f));
        Assert.IsEmpty(blockers);
    }

    [Test]
    public void MemoryOptimizationDoesNotFixFrameP95()
    {
        var blockers = PrototypeAcceptanceRules.GetBlockers(
            Candidate(25.8f, 30.2f, 592f));

        Assert.That(blockers,
            Has.Some.Contains("P95 đầu phiên"));
    }

    [Test]
    public void CriticalGameplayRegressionBlocksEvenFastBuild()
    {
        var input = Candidate(14.0f, 14.5f, 600f, 5);
        input.gameplayRegression = true;

        Assert.That(
            PrototypeAcceptanceRules.GetBlockers(input),
            Has.Some.Contains("hồi quy gameplay"));
    }

    [Test]
    public void MissingMinute20MeasurementIsNotAPass()
    {
        var blockers = PrototypeAcceptanceRules.GetBlockers(
            Candidate(15f, 0f, 700f));
        Assert.That(blockers,
            Has.Some.Contains("Thiếu hoặc sai P95 phút 20"));
    }
}
```

### Điều các test **không** xác nhận

- Không xác định **P95 thực tế trên máy**: số liệu đầu vào là ví dụ, không có render/player run trong NUnit.
- Không bảo đảm `Time.unscaledDeltaTime` tương đương thời gian GPU, thời điểm VSync hoặc kết quả của một platform profiler.
- Không chứng minh ảnh rubric 4/5 đã được duyệt cho tất cả cảnh, ngôn ngữ và độ phân giải.
- Không thay kiểm thử scene, UI, animation, âm thanh, save và input trên thiết bị đích.

Điểm mạnh là quy tắc PASS/FAIL **không thể vô tình bỏ P95 phút 20** hoặc bỏ qua một lỗi hình ảnh nghiêm trọng khi đội tổng hợp dữ liệu thật.

## 10. Bài thực hành: cứu prototype 3D trên Android mà không làm hỏng hình

### Bối cảnh

Nhóm chuẩn bị bản thử game **“Vịnh Ánh Sáng”** với các nội dung: scene rừng ven biển, nhân vật đi theo đường, UI hiện dòng “Nhấn để tương tác”, particle sương trước nguồn sáng, cây đổ bóng và một cánh cửa cần mở để qua màn. Thiết bị mục tiêu là **Android M giả định**, URP, màn hình được giữ cùng độ phân giải. Ngân sách sản phẩm là:

- **60 FPS**, tương ứng **P95 ≤ 16,67 ms** ở đầu phiên **và** lượt quanh phút 20.
- **Peak memory ≤ 800 MiB** theo cùng nguồn đo.
- **Rubric hình ảnh ≥ 4/5**, không có lỗi hình ảnh nghiêm trọng.
- **Gameplay đúng**: UI rõ, thấy cửa tương tác, input và va chạm không lỗi, âm thanh và lưu tiến trình hoạt động sau khi tối ưu.

Đây là một bộ số liệu **giả lập**; không được trình bày như đã profile máy thật. Khi triển khai với dự án riêng, phải thay bằng kết quả thu từ Player/thiết bị.

### Phần A — Xây baseline có thể tái hiện

1. Khóa **source commit, Unity/URP versions, renderer asset, target hardware, orientation, resolution, frame cap/VSync, quality tier**. Nếu gameplay UI chạy trong camera render path chịu ảnh hưởng render scale, ghi rõ điều này; `Screen Space - Overlay` hoặc các đường UI khác có thể phản ứng khác.
2. Chuẩn bị một tuyến cố định: **P1 biển tên/UI → P2 bóng dưới cây → P3 sương trước nguồn sáng → P4 nhìn dọc đường → P5 cửa/chuyển cảnh**. Giữ camera/FOV, thời gian, enemy và trạng thái gameplay giống nhau.
3. Trên Player, warm-up, ghi frame samples/P95, CPU/GPU khi hỗ trợ, peak memory và ảnh/video theo mốc; lặp tuyến quanh phút 20. Nếu GPU profiling không khả dụng, ghi `NOT_MEASURED` thay vì số 0.
4. Từ baseline trong mục 7, giải thích vì sao **GPU 22,8 ms** gợi ý kiểm tra fill-rate/overdraw/shadows trước khi tối ưu AI pathfinding. Xác minh bằng Frame Debugger và GPU counters nếu có; đây là **giả thuyết**, không phải quan hệ nhân quả đã chứng minh.
5. Viết phiếu rủi ro chất lượng: giảm shadow có thể ảnh hưởng P2, giảm render scale có thể ảnh hưởng P1, thay sương có thể ảnh hưởng P3, LOD có thể ảnh hưởng P4.

### Phần B — Thử từng phương án riêng

Mỗi ca **X1–X9 là một thí nghiệm hoặc tình huống độc lập**, cùng khởi đầu từ baseline nếu không nêu khác. **Không lấy kết quả X1 rồi áp tiếp vào X2** khi kết luận.

| Ca | Dữ kiện | Câu hỏi cần trả lời |
| --- | --- | --- |
| **X1 — Baseline** | P95 26,4/31,0 ms; peak 742 MiB; ảnh 4/5. | Đạt ngân sách nào, không đạt ngân sách nào? |
| **X2 — Chỉnh bóng (A)** | P95 20,8/23,5 ms; 741 MiB; ảnh 4/5. | Có thể giữ làm bản 60 FPS chính thức chưa? |
| **X3 — Giảm render scale (B)** | P95 16,1/18,0 ms; 738 MiB; ảnh 2/5 và UI bị nhòe. | Được chấp nhận vì P95 đầu phiên tốt chưa? |
| **X4 — Sửa overdraw (C)** | P95 16,4/16,5 ms; 740 MiB; ảnh 4/5, không blocker. | Các cổng minh họa đạt chưa? Còn thiếu xác minh thực tế nào? |
| **X5 — Batching (D)** | Main CPU P95 11,3 → 9,1 ms; frame P95 25,7/29,1 ms. | Vì sao CPU cải thiện nhưng frame chưa đạt? |
| **X6 — Nén texture (E)** | Peak 742 → 592 MiB; P95 25,8/30,2 ms; ảnh 4/5. | Có được báo “prototype tối ưu đạt 60 FPS” không? |
| **X7 — Cộng kết quả** | Một người đề xuất lấy lợi ích P95 của A và C rồi trừ khỏi Base để công bố bản A+C. | Phép tính/ra quyết định đó hợp lệ không? |
| **X8 — Đổi mục tiêu** | Base có phút-20 P95 31,0 ms, thấp hơn 33,33 ms. | Có được tự đổi nhãn PASS từ 60 FPS thành 30 FPS không? |
| **X9 — Chưa đo dài hạn** | Một build khác có đầu phiên 15,0 ms, 700 MiB, ảnh 5/5, nhưng chưa chạy lượt phút 20. | Có đủ bằng chứng PASS chưa? |

### Phần C — Chụp ảnh và xác nhận gameplay

Với mỗi build candidate, đặt **ảnh/video baseline và candidate cạnh nhau** ở P1–P5, cùng độ phân giải/ánh sáng/vị trí camera. Cho một người kiểm thử độc lập chấm rubric và ghi lý do. Đặt cờ `criticalVisualIssue=true` nếu biển tên, nút tương tác, mục tiêu hoặc silhouette của nhân vật không còn đọc rõ; **không để điểm trung bình cao che lỗi bắt buộc**.

Kiểm thử lại hành vi **chạy/nhảy/va chạm, mở cửa, UI touch, chuyển scene, save/restore, âm thanh**. Một thay đổi tưởng chỉ tác động render vẫn có thể thay logic khi đội vô tình đổi prefab, culling mask, shader có tín hiệu gameplay hoặc timing của animation. Ghi `gameplayRegression` theo test thực, không suy là false vì profiler không có lỗi.

### Phần D — Phê duyệt một thay đổi

Chuẩn bị biên bản cho lượt C gồm:

```text
experimentId=VAST-BAY-C
baselineCommit=<commit thật>
candidateCommit=<commit thật>
change=Giảm diện tích transparent quad và lớp particle sương
targetFPS=60
frameBudgetMs=16.67
firstWindowP95Ms=16.4        # số GIẢ LẬP của bài
minute20WindowP95Ms=16.5     # số GIẢ LẬP của bài
peakMemoryMiB=740            # số GIẢ LẬP của bài
qualityScore=4               # điểm GIẢ LẬP của bài
criticalVisualIssue=false
gameplayRegression=false
device=Android M (giả định)
cameraRoute=P1-P5
evidence=<ảnh, logs, profiler capture thật>
decision=PASS_CAC_CONG_MINH_HOA; CHUA_DU_DIEU_KIEN_PHAT_HANH
```

Các `<...>` là **trường phải điền từ artifact và phép đo thực**, không phải thông tin đã thu được. Quyết định ở bảng chỉ mang nghĩa **đạt một tập tiêu chí trong bài mô phỏng**, không cho phép tuyên bố game đã sẵn sàng phát hành.

### Bảng tự đối chiếu

| Ca | Kết luận đúng |
| --- | --- |
| **X1** | **FAIL frame** ở cả hai mốc 60 FPS; memory/ảnh đạt trong dữ kiện. |
| **X2** | **FAIL frame** 20,8/23,5 > 16,67 dù cải thiện so Base và ảnh đạt. |
| **X3** | **FAIL frame phút 20**, **FAIL chất lượng** và có lỗi UI nghiêm trọng. |
| **X4** | **PASS cổng mô phỏng** về P95, memory và hình ảnh trên Android M; vẫn cần tái đo trên build/device thật, lặp nhiều lần, kiểm tra các thiết bị khác và hồi quy gameplay. |
| **X5** | CPU Main tốt hơn nhưng frame/GPU vẫn chậm; các công đoạn có thể chồng lấp, không được cộng/trừ thời gian CPU vào P95 để tự báo PASS. |
| **X6** | Memory tốt hơn, nhưng **FAIL frame**; thay đổi có giá trị ở nhánh memory, không giải quyết mục tiêu 60 FPS. |
| **X7** | **Không hợp lệ**: hiệu quả thay đổi không cộng tuyến tính; build A+C mới phải đo lại tất cả cổng. |
| **X8** | **Không**: 30 FPS là quyết định thay đổi mục tiêu/quality tier riêng, cần phê duyệt và đo lại frame pacing/UX. |
| **X9** | **NOT_TESTED/BLOCKED** vì thiếu lượt phút 20, không được điền P95 phút 20 bằng 0 hay copy số đầu phiên. |

### Khi nào nên ưu tiên C hơn B?

C và B đều giúp giảm GPU work trong bảng, nhưng **B phá yêu cầu đọc UI** và không giữ P95 ở phút 20, trong khi **C giữ chất lượng tối thiểu và đạt cả hai mốc**. Vì vậy, theo **dữ kiện mô phỏng và các điều kiện đã chốt**, C là phương án **được chọn để tiếp tục kiểm chứng**. Nếu trên một thiết bị thật C không còn đạt, quay lại bước chẩn đoán và thí nghiệm, **không áp kết quả mô phỏng như bảo đảm**.

## 11. Tích hợp tối ưu vào prototype mà không tạo hồi quy

Một thay đổi đạt P95 trong một scene có thể gây lỗi ở scene khác, camera khác hoặc trên thiết bị có GPU/CPU yếu hơn. Chốt tối ưu bằng **bằng chứng build + ảnh + gameplay + thời gian dài**, không bằng việc bật một ô trong URP asset rồi lưu scene.

### Tách ba loại kiểm thử

| Loại | Phải đạt | Ví dụ bằng chứng |
| --- | --- | --- |
| **Đúng hình ảnh** | P1–P5 giữ chất lượng, không biến mất đối tượng quan trọng, không mờ/chói/nhấp nháy khi camera di chuyển. | Screenshot/video trước–sau cùng camera, rubric và người duyệt. |
| **Đúng gameplay** | Tương tác, va chạm/physics, AI, UI input, âm thanh, scene load/save hoạt động như baseline. | Play Mode smoke test trên Player, bug log và dữ liệu save trước–sau khi có nâng cấp. |
| **Đúng hiệu năng** | Hai cửa sổ P95, memory peak và frame pacing theo ngân sách thiết bị; không tăng spike nghiêm trọng. | Profile capture, telemetry và run manifest trên thiết bị. |

**Hình ảnh phải được kiểm tra bằng người xem có bối cảnh gameplay**, không chỉ bằng pixel diff. Temporal anti-aliasing, hạt ngẫu nhiên, wind animation và dynamic lighting có thể làm screenshot lệch pixel dù chất lượng chấp nhận được; ngược lại hai ảnh giống màu tổng thể vẫn có thể khác mức đọc chữ/độ trễ.

### Phiếu một thử nghiệm có thể kiểm toán

Ghi trước và sau từng thay đổi:

| Trường | Nội dung cần lưu |
| --- | --- |
| Mục tiêu | `Android-M / 60FPS / Route-P1-P5 / URP-Quality-X`. |
| Nguyên nhân nghi ngờ | Ví dụ GPU overdraw tại P3, có Frame Debugger/GPU evidence. |
| Biến duy nhất | Prefab/shader/setting cụ thể được đổi; các thay đổi phụ phải được liệt kê. |
| Artifact | Source commit, Unity/URP versions, build hash/ID, target device/OS. |
| Đường kiểm thử | Checkpoint, camera route, thời gian warm-up, số samples, mốc phút 20. |
| Số liệu | Observed frame P50/P95/P99/max, CPU/GPU khi có, peak memory, GC/spikes. |
| Chất lượng | P1–P5 ảnh/video, rubric, critical issue, người duyệt. |
| Gameplay | Input/collider/AI/audio/save/scene tests, PASS/FAIL. |
| Quyết định | `KEEP`, `REVERT`, `RETEST` hoặc `BLOCKED` kèm lý do/owner. |

Không chỉ lưu “FPS +10” vì mất thông tin test scene, VSync và metric. **Run ID phải trỏ tới một artifact cụ thể**; nếu thay code/shader hoặc đổi Quality Settings sau khi đo, kết quả cũ không còn đủ chứng minh artifact mới.

### Nhiều thiết bị và quality tiers

Một tập thiết bị mục tiêu thường gồm **máy trung bình/yếu, máy mạnh và thiết bị có màn hình/tỷ lệ khác**. Nếu Android M đạt nhưng Android L yếu hơn, có thể thiết kế các tiers với shadow distance/render scale/LOD khác nhau **khi sản phẩm cho phép**, nhưng mỗi tier cần:

1. Mục tiêu FPS/độ trễ và ngân sách bộ nhớ được duyệt riêng.
2. Rubric chất lượng tối thiểu và **cùng các tín hiệu gameplay** cần thiết.
3. Kiểm thử cài mới/nâng cấp, UI touch/safe area và âm thanh/input trên target thực.
4. Không bật tier cao chỉ vì máy có RAM nhiều; GPU fill rate, thermal và driver cũng quan trọng.
5. Cách người chơi biết/chọn tier và cơ chế fallback rõ ràng, không tự thay đổi ảnh làm mất đối tượng gameplay.

Một chiếc PC có P95 11 ms không thay thế bài kiểm thử Android M; thậm chí cùng Android M, hai mức độ sáng màn hình, nền nhiệt hoặc cấu hình hệ điều hành khác có thể tạo biến thiên. Khi không đo được, **ghi thiếu bằng chứng** thay vì suy từ thiết bị gần giống.

### Kiểm tra lâu hơn một lần đi màn

Ở phút 20 hoặc sau nhiều lần chuyển scene, xem:

- GPU/CPU frame time, tỷ lệ frame vượt ngân sách, hiện tượng giật sau một sự kiện đặc biệt.
- Memory peak và objects còn sống sau nhiều chu kỳ load/unload; asset/Addressables handles, RenderTextures, pools.
- Camera chuyển hướng nhanh: LOD popping, shadow shimmering, texture mip transition, VFX flicker.
- GC và physics spikes, enemy spawn waves, UI rebuild khi mở menu.
- Trạng thái nhiệt do OS cung cấp nếu có; **không kết luận nguyên nhân nhiệt từ P95 tăng mà không có bằng chứng bổ sung**.

Chỉ khi build giữ cả **hiệu năng và chất lượng** trên các cửa sổ/thiết bị bắt buộc mới mở rộng sang phát hành; không xem một lần giảm frame time trong Profiler như quyết định release.

## 12. Troubleshooting: khi tối ưu một thứ nhưng hỏng thứ khác

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách xử lý |
| --- | --- | --- |
| FPS trung bình cao nhưng người chơi vẫn giật | P95/P99/max cao, GC/shader compile/load hoặc frame pacing không ổn định. | Thu phân bố frame time, đánh dấu thời điểm hitch, xem Timeline theo frame. |
| `Application.targetFrameRate=60` nhưng chỉ thấy ~30 FPS | GPU/CPU miss nhịp, VSync/display refresh, thermal hoặc platform frame pacing. | Đo Player trên thiết bị, kiểm tra frame interval/GPU/CPU và refresh; đừng coi setter là chứng cứ 60 FPS. |
| CPU Main giảm 2 ms nhưng P95 hầu như không đổi | GPU/Render Thread/VSync vẫn giới hạn. | Đối chiếu GPU và observed frame; không cộng các luồng thành một con số. |
| GPU workload giảm nhưng UI mờ | Render scale/upscale và UI cùng đi qua low-resolution target. | Xem P1 ở độ phân giải thật, đổi cấu hình UI/render path hoặc hoàn nguyên. |
| Giảm shadow khiến cây/nhân vật “lơ lửng” | Mất depth cues hoặc shadow cắt quá gần. | Kiểm tra P2, giữ bóng quan trọng, điều chỉnh distance/cascade/quality từng bước. |
| Bóng nhảy khi camera di chuyển | Cascade split, bias, LOD, shadow map resolution hoặc temporal instability. | So video camera path, Frame Debugger và shadow settings, không chỉ ảnh tĩnh. |
| Nhiều draw calls nhưng GPU time thấp | CPU/SetPass có thể quan trọng hơn fill rate; batching khác theo pipeline. | Xem CPU Rendering/SRP Batcher, measure bottleneck trước khi thay shader. |
| Draw calls ít nhưng GPU rất chậm | Transparent overdraw, full-screen effects, shader cost, quá nhiều pixel shaded. | Xem render passes/overdraw; giảm diện tích/lớp VFX thay vì chỉ đếm meshes. |
| Bật GPU instancing nhưng hiệu năng không đổi | Shader/material không tương thích, SRP Batcher hoặc GPU pixel bottleneck. | Kiểm tra rendering statistics, shader compatibility và GPU/CPU trước–sau. |
| Texture compression giảm memory nhưng ảnh xấu | Block artifacts, mips, định dạng không phù hợp thiết bị. | So P1/P4, platform import, mip levels, quyết định riêng về chất lượng. |
| Texture memory vẫn cao sau unload scene | Cache/asset handles/pooling/RenderTexture owners giữ tài nguyên. | Dùng Memory Profiler snapshots, kiểm tra references; không xóa cache hợp lệ tùy tiện. |
| Chỉ chậm phút 20 | Thermal, tích lũy asset/memory, tải trễ, GC hoặc scene state khác. | Thu thermal/status khi có, frame markers, memory snapshots và so cùng route. |
| Unity Editor nhanh nhưng Player chậm | Graphics API/quality/script backend, màn hình và thiết bị khác; Editor overhead cũng có thể đảo chiều. | So artifact thực trên thiết bị, khóa URP quality settings và variant. |
| Hình giống nhưng NPC không đến mục tiêu | LOD/culling layer/visual collider thay đổi, input hay logic không đồng bộ. | Chạy gameplay regression test; không lấy pixel similarity làm bằng chứng hành vi. |
| P95 thấp nhưng một số frame 100 ms | P95 bỏ sót tail hiếm hoặc số mẫu ít. | Ghi P99/max, số frame vượt ngân sách, đánh dấu loading/GC hitches. |
| Bản kết hợp hai tối ưu tệ hơn từng bản | Các thay đổi tương tác về shader state, cache, GPU queue hoặc chất lượng. | Đo **artifact kết hợp** từ đầu trên cùng kịch bản; không cộng hai lợi ích riêng. |

### Checklist khóa phương án tối ưu

1. [ ] Ngân sách **target FPS, frame time, memory và rubric ảnh** đã được đặt trước khi đo.
2. [ ] Có **source commit, build ID, thiết bị, quality profile, route và capture settings** cho baseline/candidate.
3. [ ] Mỗi lượt thử chỉ thay đổi một yếu tố hoặc có ghi đầy đủ những khác biệt ngoài dự kiến.
4. [ ] Có bằng chứng phân biệt nút thắt **CPU/GPU/memory**, không suy từ FPS trung bình hay draw count.
5. [ ] Thu **P50/P95, P99/max hoặc số frame vượt ngân sách** theo phương pháp và số mẫu đã ghi.
6. [ ] Đo **cả đầu phiên và phút 20**, không copy số hoặc trộn cửa sổ lấy mẫu.
7. [ ] Đối chiếu ảnh/video P1–P5 và chấm rubric; **không có lỗi hình ảnh nghiêm trọng**.
8. [ ] Test gameplay: UI, camera, input/touch, collision/AI, animation, audio, scene/save.
9. [ ] Kiểm tra peak memory và asset lifetime sau nhiều chu kỳ; không chỉ FPS.
10. [ ] Chạy lại trên nhóm thiết bị/quality tiers cần hỗ trợ và phát hành đúng artifact được QA.
11. [ ] Còn thiếu dữ liệu thì đánh dấu **NOT_TESTED/BLOCKED**, không tự tuyên bố PASS.

## 13. Câu hỏi tự kiểm tra

1. Vì sao mục tiêu 60 FPS tương ứng ngân sách khoảng 16,67 ms, còn 30 FPS là khoảng 33,33 ms?
2. Vì sao không cộng thẳng P95 Main Thread và P95 GPU để tính P95 frame?
3. Một frame P95 đẹp có bảo đảm không có frame hitch 100 ms không? Cần thêm chỉ số nào?
4. Nếu số GPU time không được công cụ trên thiết bị hỗ trợ, nên ghi `0 ms` hay `NOT_MEASURED`?
5. Thay đổi render scale từ 1 xuống 0,8 có bảo đảm GPU time giảm 36% không? Vì sao?
6. Vì sao render scale thấp có thể làm sai cổng chất lượng dù FPS cao hơn?
7. Một vật thể không hiện vì camera culling/LOD có phải lúc nào cũng là tối ưu an toàn không?
8. Nếu GPU chậm ở vùng nhiều sương với ít draw calls, nên điều tra loại chi phí nào?
9. Nếu Main CPU time giảm nhưng frame P95 vẫn cao, kết luận tối ưu đó vô ích trong mọi trường hợp có đúng không?
10. Vì sao cần đo lại tuyến chơi quanh phút 20? Có thể quy nguyên nhân cho nhiệt chỉ vì P95 tăng không?
11. Base có P95 phút 20 là 31,0 ms, nghĩa là game đạt điều kiện 60 FPS chưa? Nếu một người muốn đổi mục tiêu sang 30 FPS phải làm gì?
12. Trong lượt B, đầu phiên đạt 16,1 ms nhưng phút 20 là 18,0 ms, hình 2/5 và UI mờ. Có được chấp nhận không?
13. Trong lượt C, hai P95 là 16,4 và 16,5 ms, memory 740 MiB, ảnh 4/5. Kết luận chính xác là gì?
14. Lượt E giảm peak memory từ 742 xuống 592 MiB nhưng P95 vẫn cao. Có thể giữ lợi ích memory mà vẫn không báo đạt frame budget không?
15. Có được lấy mức cải thiện của A và C cộng lại để dự báo chính xác kết quả artifact A+C không?
16. Vì sao Edit Mode NUnit cho quy tắc P95/quality gate không thay thế thử nghiệm Player thực?
17. Một ảnh tĩnh đẹp có phát hiện được LOD popping, temporal shimmer hoặc nhòe khi camera quay không?
18. Trước khi giữ một tối ưu, cần gắn kết những bằng chứng nào với **cùng build ID**?

**Gợi ý đối chiếu:** (1) Tính \(1000/\mathrm{FPS}\). (2) CPU/GPU có thể chồng lấp và P95 không nhất thiết thuộc cùng frame. (3) Không, cần P99/max hoặc số frame vượt ngưỡng. (4) `NOT_MEASURED`. (5) Không, pixel count chỉ là một phần workload. (6) Chữ/UI/chi tiết quan trọng có thể nhòe. (7) Không, có thể mất object gameplay hoặc gây popping. (8) Transparent overdraw/pixel shading/full-screen passes. (9) Không; cải thiện CPU có thể hữu ích nhưng không giải quyết nút thắt hiện tại. (10) Để bắt lỗi dài hạn/streaming; không quy nhiệt nếu thiếu bằng chứng. (11) Chưa; mục tiêu 30 FPS là quyết định riêng và cần duyệt/test lại. (12) **Không**, vi phạm cả frame phút 20 lẫn chất lượng. (13) **PASS các cổng mô phỏng trên Android M**, còn cần đo thực/đa thiết bị/hồi quy. (14) Có, nhưng đánh dấu FAIL mục tiêu 60 FPS. (15) Không, phải build và đo kết hợp. (16) NUnit chỉ kiểm tra phép tính trên số liệu đầu vào. (17) Không, cần video/chuyển động. (18) Commit, build/URP/quality, thiết bị/OS, route, frame samples/Profiler, ảnh P1–P5, gameplay test, memory và người duyệt.

## 14. Kết luận

**Tối ưu prototype Unity theo ngân sách frame time và chất lượng hình ảnh** là một vòng đo và ra quyết định, không phải cuộc đua giảm draw calls hoặc hạ thiết lập đồ họa cho tới khi FPS cao. Hãy bắt đầu từ **FPS mục tiêu và chất lượng gameplay phải giữ**, đo **P50/P95 cùng CPU/GPU và bộ nhớ trên thiết bị đích**, rồi dùng Profiler/Frame Debugger để chọn **một giả thuyết tối ưu có kiểm chứng**. Mọi thay đổi về render scale, bóng đổ, overdraw, LOD, batching hay asset memory đều phải được **đo lại trên cùng tuyến và so ảnh/video trước–sau**. Một bản chỉ vượt ngưỡng frame trong vài giây nhưng làm mờ UI hoặc lỗi ở phút 20 **không đạt**; một cải thiện memory không tự biến thành cải thiện GPU. Khi các cổng hiệu năng, hình ảnh và gameplay cùng đạt và đã kiểm tra hồi quy ở thiết bị bắt buộc, nhóm mới có cơ sở giữ thay đổi và đưa prototype tới bước phát hành tiếp theo.






