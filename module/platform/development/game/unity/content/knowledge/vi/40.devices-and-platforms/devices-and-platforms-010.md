# Lập ma trận thiết bị kiểm thử và tiêu chí hỗ trợ trong Unity

Một game Unity chạy ổn ở máy phát triển chưa có nghĩa là sẵn sàng phát hành. Cùng một scene với prefab, Animator, physics, UI và hiệu ứng có thể gặp **GPU không hỗ trợ tính năng**, **tràn bộ nhớ ở điện thoại cấu hình thấp**, **nút bị che bởi tai thỏ**, **gamepad mất focus trên PC** hoặc **mất dữ liệu khi ứng dụng mobile bị đưa vào nền**. Kiểm thử ngẫu nhiên trên vài máy chỉ phát hiện một số lỗi; nó không trả lời được câu hỏi quan trọng: **thiết bị nào đã được kiểm chứng, điều kiện nào được bảo đảm và điều kiện nào chưa biết?**

Bài thuộc chương **Thiết bị và nền tảng** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ thiết kế **ma trận thiết bị kiểm thử** từ danh sách nền tảng phát hành, chọn thiết bị đại diện theo rủi ro và định nghĩa các **tiêu chí hỗ trợ có thể đo hoặc kiểm chứng**.

> **Nguyên tắc:** tên thiết bị, phiên bản hệ điều hành, GPU/graphics API, chính sách cửa hàng và khả năng hỗ trợ của Unity thay đổi theo thời gian. Ma trận phải được cập nhật theo **phiên bản Unity, các package, thiết bị thực tế và build cụ thể**, không suy ra khả năng tương thích chỉ từ một dòng thông số quảng cáo.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **thiết bị được nhắm đến**, **thiết bị được hỗ trợ chính thức** và **thiết bị đã kiểm thử**.
2. Xây ma trận theo **OS, CPU/GPU, graphics API, RAM, độ phân giải, tỷ lệ khung hình, input và điều kiện mạng**.
3. Chọn thiết bị đại diện bằng **nhóm tương đương, điều kiện biên và mức độ rủi ro**, thay vì thử mọi tổ hợp.
4. Thiết lập tiêu chí **PASS / FAIL / CHƯA KIỂM THỬ / KHÔNG ÁP DỤNG** với bằng chứng cụ thể.
5. Đưa ra ngân sách **FPS/frame time, bộ nhớ, thời gian tải, ổn định và kiểm tra vòng đời ứng dụng** theo nhóm thiết bị.
6. Phân biệt **minimum supported**, **recommended** và **quality preset**.
7. Đo hiệu năng đúng cách bằng **Unity Profiler, Memory Profiler và Player build trên phần cứng đích**.
8. Thu thập cấu hình runtime qua `SystemInfo`, `Application` và `Screen` mà không ghi dữ liệu nhạy cảm.
9. Viết một lớp C# đánh giá **hard gates** của kết quả kiểm thử và unit tests bằng NUnit.
10. Lập báo cáo phát hành có coverage, blocker, owner, build ID và ngày đo.

## 2. Ba khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Target platform** | Hệ mà dự án định phát hành | Android, iOS, Windows |
| **Supported configuration** | Tổ hợp thiết bị/OS/API đáp ứng ngưỡng đã công bố và được nhóm chấp nhận hỗ trợ | Android thuộc tier tối thiểu đã xác minh |
| **Tested configuration** | Tổ hợp cụ thể đã chạy bộ test với một build nhất định | Thiết bị QA-AND-LOW-01, Android version X, graphics API Y |

**Một thiết bị có thể chạy game nhưng vẫn chưa được hỗ trợ chính thức.** Ngược lại, một model nằm trong dải hỗ trợ dự kiến nhưng chưa có bằng chứng trên build mới nhất là **chưa kiểm thử**, không tự động là PASS.

### Ba mức công bố cần rõ

- **Minimum supported:** thiết bị và OS thấp nhất mà nhóm cam kết game có thể chạy với quality preset đã định và tiêu chí chấp nhận tương ứng.
- **Recommended:** cấu hình mang lại trải nghiệm tốt hơn theo mục tiêu gameplay, resolution, hiệu ứng và frame rate.
- **Unsupported/unknown:** ngoài phạm vi công bố, hoặc chưa có phép đo. Không dùng “unknown” để ngầm cam kết trải nghiệm.

**Minimum supported không chỉ là “game mở được menu”.** Nó cần vượt qua luồng chơi chính, input, save/load, scene transitions, âm thanh, mức tải lâu dài và giới hạn bộ nhớ; ít nhất phải có một tiêu chí nghiệm thu định lượng.

## 3. Các trục cần có trong ma trận thiết bị

Một hàng ma trận đại diện cho **một cấu hình được kiểm thử**, không đơn thuần một tên model. Cùng một điện thoại có thể cho kết quả khác khi đổi OS hoặc chuyển graphics API; cùng một PC có thể khác ở GPU driver hay chế độ fullscreen.

| Trục | Trường nên ghi | Rủi ro đặc thù |
| --- | --- | --- |
| **Build** | Build ID, commit, Unity version, package/render pipeline versions | Test cũ không đại diện build mới |
| **Nền tảng** | Android/iOS/Windows/macOS/Linux/WebGL/console | API, lifecycle, đóng gói khác nhau |
| **OS và runtime** | OS version, Mono/IL2CPP nếu liên quan, SDK target | Plugin native, AOT, quyền hệ thống |
| **CPU** | Kiến trúc/core tier, mẫu CPU nếu chính sách cho phép | AI, scripts, Jobs, physics |
| **GPU / API** | GPU family, Vulkan/OpenGLES/Metal/D3D/WebGL theo build thực | Shader/compute, texture, render features |
| **Memory** | RAM tier, giới hạn ứng dụng và memory pressure | Crash, texture fallback, scene peak |
| **Màn hình** | Resolution, aspect ratio, refresh rate, DPI, safe area | Cắt UI, letterbox, pixel density |
| **Input** | Touch, mouse/keyboard, gamepad, keyboard ảo | Gesture, focus, rebinding, điều hướng |
| **Âm thanh** | Speaker/headset/Bluetooth, interruption | Mất audio, trễ, route change |
| **Mạng** | Offline/Wi-Fi/mobile/WAN, mất mạng/reconnect | Login, save, multiplayer, asset tải |
| **Vòng đời** | Suspend/resume, app switching, orientation, low memory | State/save hỏng, tài nguyên mất |
| **Phân phối** | Store, signing, permissions, package size, cập nhật | Không cài được, tải bản cập nhật lỗi |
| **Ngôn ngữ** | Tiếng Việt, tiếng Anh, ngôn ngữ dài, RTL nếu có | Text overflow, font fallback |
| **Accessibility** | Độ tương phản, cỡ chữ, thao tác điều khiển thay thế | Không sử dụng được UI hoặc input |

Không cần điền mọi trục giống nhau cho mọi platform. Ví dụ, **safe area và cử chỉ hệ thống** có ưu tiên cao trên mobile; **gamepad reconnect, resolution và window focus** quan trọng với PC; **WSS/browser restrictions** quan trọng nếu phát hành WebGL.

### Cấu hình là một tổ hợp

~~~text
Build cụ thể
  ├── Platform + OS version
  ├── Graphics API + GPU driver
  ├── CPU/RAM tier
  ├── Screen + orientation + safe area
  ├── Input device
  ├── Network/lifecycle scenario
  └── Quality preset
            ↓
      Kết quả kiểm thử có bằng chứng
~~~

**Không thay nguyên cả ma trận bằng danh sách model.** Có một máy mạnh thuộc nhóm GPU A không chứng minh máy yếu thuộc nhóm GPU B chạy tốt; có một màn 16:9 không chứng minh UI không vỡ ở 19.5:9 hoặc ở tablet.

## 4. Nền tảng khác nhau cần những ca kiểm thử khác nhau

| Platform | Tập trung kiểm tra | Lưu ý |
| --- | --- | --- |
| **Android** | GPU/SoC fragmentation, RAM, Vulkan/OpenGLES3 theo cấu hình, lifecycle, Wi-Fi/di động, ABI | Một cấu hình Editor không thay kết quả trên nhiều GPU/driver |
| **iOS/iPadOS** | Metal, thiết bị/OS nằm trong dải hỗ trợ, safe area, home indicator, suspend/resume, signing | Build/deploy cần toolchain và thiết bị phù hợp |
| **Windows PC** | CPU/GPU tier, D3D11/D3D12 theo build, fullscreen/windowed, nhiều độ phân giải, gamepad | Driver và thiết lập đồ họa có thể khác nhau |
| **macOS** | Metal, architecture/build configuration, màn Retina, input, app lifecycle | Không suy rằng bản Windows là bằng chứng macOS |
| **Linux** | Graphics API/driver, window manager, input/audio stack, package dependencies | Nhiều distribution/driver combinations |
| **WebGL** | WebGL2/browser version theo Unity version, WebAssembly, memory cap, WebSocket/WSS, browser focus/tab suspend | Không thể coi browser giống native desktop |
| **Console** | Devkit, SDK, platform services, suspend/resume, certification và quyền phân phối | Chỉ đánh dấu PASS sau test được phép trên devkit |

Những tên graphics API là **ứng viên cần xác minh**, không phải tuyên bố rằng mọi Unity version và phần cứng đều hỗ trợ chúng. Package URP/HDRP, shader graph, texture format và XR feature cũng phải khớp **target/graphics API được build thực tế**.

### Cross-platform không có nghĩa “cùng cấu hình chất lượng”

Một game có thể hỗ trợ Windows, Android và iOS nhưng dùng:

- **Low/Medium/High** với shadow distance, post-processing và texture resolution khác nhau.
- UI layout khác theo safe area và input.
- Target frame rate khác, nhưng game rules và save format vẫn tương thích.
- Texture compression/import override phù hợp từng GPU/platform.

Điều phải thống nhất là **trải nghiệm gameplay được cam kết**, không nhất thiết chất lượng hình ảnh hoặc FPS giống nhau trên mọi thiết bị.

## 5. Chọn thiết bị đại diện theo nhóm tương đương

Một dự án không thể mua và chạy test trên tất cả model/OS/driver. Ma trận thực tế dùng **equivalence classes** (nhóm có hành vi kỳ vọng tương tự) và **boundary tests** (thiết bị sát ngưỡng).

### Nhóm tối thiểu nên cân nhắc

| Nhóm | Mục tiêu | Loại lỗi thường lộ |
| --- | --- | --- |
| **Low-end gần ngưỡng hỗ trợ** | Chứng minh minimum spec | OOM, nhiệt, GPU fill-rate, tải lâu |
| **Mid-range phổ biến** | Đánh giá trải nghiệm số đông | FPS ổn định, quality preset |
| **High-end** | Xác nhận preset cao, refresh rate, resolution lớn | Shader/VRR/high-FPS behavior |
| **OS cũ nhất còn hỗ trợ** | Kiểm tra API/permissions và runtime compatibility | Plugin crash, quyền/cài đặt |
| **OS mới nhất trong phạm vi test** | Phát hiện thay đổi chính sách hệ thống | Background, file access, fullscreen |
| **GPU/API khác họ** | Phát hiện shader/driver incompatibility | Render đen, fallback, lỗi compute |
| **Màn hình cực đoan** | Kiểm tra UI responsive/safe area | Nút khuất, text tràn, touch zone sai |
| **Input khác loại** | Chứng minh hỗ trợ gamepad/touch/mouse | Không bấm được, mất focus |
| **Network/lifecycle xấu** | Mô phỏng mất kết nối/suspend | Lỗi save, reconnect, resource leaks |

**Nếu chỉ có ngân sách cho ít máy, ưu tiên máy sát ngưỡng và cấu hình khác biệt**, thay vì mua ba máy mạnh có CPU/GPU tương tự nhau.

### Tư duy pairwise và rủi ro

Các trục OS × GPU × màn hình × input × network tạo số tổ hợp rất lớn. **Pairwise coverage** chọn một bộ tổ hợp sao cho những cặp giá trị quan trọng được thử ít nhất một lần, sau đó thêm các ca **high-risk** không thể bỏ.

Ví dụ:

- OS thấp nhất **kết hợp** GPU thấp nhất: phải thử trực tiếp nếu đây là minimum supported.
- Mobile landscape **kết hợp** safe area lớn: phải thử trực tiếp.
- Android **kết hợp** gamepad Bluetooth: thử nếu game công bố hỗ trợ.
- WebGL **kết hợp** tab background/reconnect: thử nếu có multiplayer.
- iOS **kết hợp** OS mới và headset route change: thử nếu audio là gameplay-critical.

**Pairwise không chứng minh các tương tác ba hoặc bốn biến**, nên không dùng nó thay cho hard gates hoặc các đường bug đã từng phát sinh.

## 6. Ma trận thiết bị mẫu: hãy điền phần cứng có thật

Ví dụ một game 3D có phát hành **Android, iOS và Windows**, hỗ trợ **landscape, touch/gamepad/mouse**, có lưu tiến trình cục bộ và chơi offline. Những dòng dưới là **vị trí cần lấp trong phòng QA**, không phải các model thật đã được xác nhận hỗ trợ.

| ID | Platform | Nhóm | GPU/API phải xác minh | Màn hình/input | Mục tiêu |
| --- | --- | --- | --- | --- | --- |
| **AND-L1** | Android | Low, sát minimum | GPU thấp + API mà build chọn | Điện thoại dài, touch | Khả năng chơi và RAM |
| **AND-M1** | Android | Mid | GPU family khác AND-L1 | Landscape, touch | Luồng chơi thông thường |
| **AND-H1** | Android | High | GPU mạnh/refresh cao | Touch + controller tùy game | Preset cao/hiệu năng |
| **AND-OS** | Android | OS cũ nhất hỗ trợ | API và driver thực tế | Touch | Cài đặt, permissions |
| **IOS-MIN** | iOS | Thiết bị thấp nhất được hỗ trợ | Metal theo device/build | Safe area lớn | Minimum spec, suspend |
| **IOS-TAB** | iPadOS | Tablet | Metal | Tỷ lệ màn khác, touch | Layout/keyboard nếu cần |
| **WIN-L1** | Windows | Low-end desktop | GPU/API theo build | Mouse + keyboard | Minimum FPS/memory |
| **WIN-H1** | Windows | High/refresh cao | GPU/API khác WIN-L1 | Gamepad + nhiều resolution | Input và frame pacing |
| **WIN-DRV** | Windows | Driver/config khác biệt | API/driver phải xác minh | Windowed/fullscreen | Shader và ổn định |

Nếu game có **WebGL**, thêm ít nhất một browser/OS combination và một ca tab-background/network; nếu có **console**, tạo nhóm riêng theo devkit và certification profile. Không lặng lẽ dùng các hàng PC để tuyên bố WebGL hoặc console được hỗ trợ.

### Mỗi hàng cần một bản ghi chi tiết

Ví dụ cho `AND-L1`:

~~~yaml
device_slot: AND-L1
build_id: "<commit-or-build-number>"
platform: Android
os_version: "<observed>"
hardware_model: "<actual-QA-hardware>"
cpu_tier: low
gpu_model: "<observed>"
graphics_api: "<observed-in-player>"
ram_class: "<measured-or-declared>"
screen_resolution: "<observed>"
orientation: landscape
input: touch
quality_preset: Low
test_suite: smoke-plus-performance
status: NOT_TESTED
evidence: []
owner: "<QA-assignee>"
last_test_date: null
~~~

**Đây là mẫu dữ liệu báo cáo, không phải YAML cần tạo trong module.** Ở bước học này chỉ ghi nội dung vào Markdown được giao; ma trận có thể được triển khai sau trong hệ quản trị kiểm thử của nhóm.

Không ghi **device unique identifier, IMEI, tài khoản cá nhân hoặc access token** vào báo cáo. Có thể dùng **mã thiết bị QA nội bộ** không định danh người dùng.

## 7. Trạng thái kiểm thử và quản lý bằng chứng

Dùng trạng thái thống nhất thay vì ký hiệu tích xanh mơ hồ:

| Trạng thái | Khi nào dùng | Có đủ để công bố hỗ trợ? |
| --- | --- | --- |
| **PASS** | Ca bắt buộc đã chạy với đúng build và đạt tiêu chí | Có, cho đúng phạm vi đã kiểm chứng |
| **FAIL** | Có bằng chứng test không đạt | Không |
| **NOT_TESTED** | Chưa chạy hoặc bằng chứng đã hết hiệu lực | Không |
| **BLOCKED** | Không thể chạy do thiếu devkit, account, build, network hoặc thiết bị | Không |
| **NOT_APPLICABLE** | Ca không thuộc phạm vi platform/profile này | Không tính trong coverage bắt buộc |

**Một FAIL được sửa bằng commit mới không tự đổi thành PASS.** Phải **retest trên build có bản sửa**. Nếu build thay đổi version render pipeline, graphics API hay input package, cần xác định những test cũ nào phải chạy lại.

### Bằng chứng tối thiểu

- Build ID/commit và cấu hình Development/Release.
- Unity Editor version, render pipeline và package quan trọng.
- Device QA ID, OS, GPU/API quan sát được, screen mode, quality preset.
- Test case ID, bước thực hiện, expected/actual, PASS/FAIL/NOT_TESTED.
- Frame metrics, memory metrics nếu test hiệu năng.
- Crash/log/screenshot/video khi có lỗi; loại bỏ dữ liệu riêng tư.
- Người thực hiện, ngày chạy, issue/bug ID và kết quả retest.

**Coverage** phải tính trên **các ca bắt buộc**, không tính số thiết bị bạn sở hữu. Một ma trận 10 máy nhưng chưa test save/resume vẫn có khoảng trống hỗ trợ lớn.

## 8. Định nghĩa tiêu chí hỗ trợ: chức năng, hiệu năng, độ ổn định

Không nên đặt một điểm “hỗ trợ” từ cảm giác của tester. Dùng **hard gates** trước, rồi quality metrics để phân loại.

### Nhóm hard gates

| Nhóm | Ví dụ tiêu chí PASS |
| --- | --- |
| **Build & install** | Build cài/chạy được, không crash trước menu, đúng architecture/API |
| **Core gameplay** | Vào màn, di chuyển, combat, hoàn thành và tải màn tiếp theo |
| **Input** | Mọi hành động bắt buộc thực hiện được bằng phương thức điều khiển được công bố |
| **Visual correctness** | Shader/text/UI hiển thị đúng, không có vật thể đen/hồng do pipeline |
| **Layout/safe area** | Không có nút bắt buộc bị che; thao tác chạm/nhấn đúng |
| **Save/load** | Tiến trình còn hợp lệ sau quit/restart và scene transition |
| **Lifecycle** | Suspend/resume/alt-tab không mất input hoặc vào trạng thái không thoát được |
| **Stability** | Không có crash, soft lock hay lỗi gây mất tiến trình trong suite bắt buộc |
| **Localization** | Ngôn ngữ đã công bố không tràn text quan trọng |
| **Network**, nếu có | Offline/error/reconnect đúng policy; phiên cross-play không lỗi |

Một điểm yếu ở hard gate không được bù bằng FPS cao. Ví dụ **không lưu được game** là FAIL dù máy chạy 120 FPS.

### Chỉ tiêu đo được

- **Sustained performance:** frame time p50/p95/p99 sau warm-up, không chỉ FPS trung bình.
- **Loading:** cold start, load level, quay về menu, shader/asset warm-up.
- **Memory:** peak resident/process memory, native/graphics memory theo công cụ và target.
- **Thermal/battery:** không tụt chất lượng nghiêm trọng khi chạy dài; so sustained CPU/GPU time.
- **Reliability:** số crash/hang/soft lock trong số lần chạy và số giờ test.
- **Responsiveness:** độ trễ từ input tới hành động trong điều kiện đã xác định.

Đặt **ngưỡng riêng cho mỗi support tier** và **đơn vị rõ ràng**. “Chạy mượt” không phải điều kiện kiểm thử tái lập được.

## 9. Frame budget, p95 và ngưỡng mẫu

Với FPS đích \(f\), một frame có ngân sách thời gian:

\[
T_{\text{frame}}=\frac{1000}{f}\ \text{ms}.
\]

| Mục tiêu | Ngân sách thời gian trung bình của một frame |
| --- | ---: |
| 30 FPS | ~33,33 ms |
| 45 FPS | ~22,22 ms |
| 60 FPS | ~16,67 ms |
| 90 FPS | ~11,11 ms |
| 120 FPS | ~8,33 ms |

Đây là công thức đổi đơn vị, **không phải cam kết game sẽ đạt FPS đó**. Khi VSync, targetFrameRate, refresh rate hoặc dynamic resolution tham gia, cần đọc frame pacing và CPU/GPU timings đúng.

### Ví dụ tiêu chí do một dự án tự chọn

| Support tier | Quality | Target | Ngưỡng mẫu cho test ổn định |
| --- | --- | --- | --- |
| **Mobile Low** | Low | 30 FPS | Frame time p95 ≤ 33,33 ms, không có crash |
| **Mobile Mid** | Medium | 45 FPS nếu sản phẩm hỗ trợ | p95 ≤ 22,22 ms ở chế độ đã chọn |
| **Mobile High** | High | 60 FPS | p95 ≤ 16,67 ms và không thermal degrade vượt ngưỡng nhóm đặt |
| **PC Minimum** | Low/Medium | 30 hoặc 60 FPS theo chính sách | Ngưỡng p95 theo target được công bố |
| **PC Recommended** | High | 60 FPS | p95 ≤ 16,67 ms trong scene chuẩn |

**Toàn bộ tiêu chí trong bảng là ví dụ chính sách sản phẩm, không phải quy định Unity.** Game có pacing/tick/design khác có thể chọn ngưỡng khác. Nếu refresh rate thực không hỗ trợ 45 FPS ổn định, đừng cam kết 45 chỉ vì phép chia toán học cho ra 22,22 ms.

### Không chỉ nhìn median

- **p50/median:** frame thông thường.
- **p95:** 95% frame có thời gian không quá giá trị này, nếu dữ liệu được tính đúng.
- **p99/max:** giật hiếm, đặc biệt khi load/spawn/chuyển scene.
- **CPU vs GPU:** phân biệt bị giới hạn bởi scripts/physics hoặc rendering.
- **GC Alloc/GC pauses:** tìm hitches từ cấp phát.
- **Sustained:** máy mobile có thể giảm hiệu năng do nhiệt sau nhiều phút.

Nếu frame p95 vượt budget nhưng FPS trung bình vẫn đẹp, máy **không đạt tiêu chí p95** đã chọn. Không sửa báo cáo bằng cách thay p95 bằng FPS trung bình.

## 10. Thiết kế kịch bản để ma trận không chỉ là bảng tên thiết bị

Một thiết bị cần chạy **các tình huống quan trọng**, không chỉ khởi động game.

| Test ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| **T01** | Fresh install → launch → Main Menu | Không crash, dữ liệu cấu hình khởi đầu đúng |
| **T02** | Vào scene gameplay và hoàn thành lượt | Luật chơi, animation, physics hoạt động |
| **T03** | Chuyển scene 10 lần | Không mất input, không tăng owner/RT/asset vô hạn |
| **T04** | Save progress → force quit → restart → load | Dữ liệu hợp lệ theo schema, không mất tiến trình |
| **T05** | Stress enemy/VFX/UI ở điểm nặng nhất | Đạt frame budget, memory budget của tier |
| **T06** | Chạy liên tục 30–60 phút | Không crash/thermal collapse vượt chính sách |
| **T07** | Mở/pause/resume, alt-tab hoặc app background | State/audio/input phục hồi đúng |
| **T08** | Đổi resolution/orientation nếu hỗ trợ | Không che HUD/menu, safe area đúng |
| **T09** | Chuyển touch ↔ gamepad/keyboard | Controls, focus, rebinding không sai |
| **T10** | Tắt mạng/khôi phục mạng nếu game dùng mạng | Không treo, retry hoặc offline policy rõ |
| **T11** | Ngôn ngữ dài/thiếu glyph, scaling UI | Text readable, bố cục không vỡ |
| **T12** | Cập nhật app từ bản phát hành cũ | Save/settings tương thích, không crash migration |

**Thời gian và số lượt ở bảng là dữ kiện ví dụ để xây suite**, cần điều chỉnh theo mức độ rủi ro. Ca T03 đo **memory trend** sau cùng trạng thái menu, không đo 10 vòng load rồi coi mọi tăng memory là leak; hãy kiểm tra cache và đường tham chiếu bằng Memory Profiler.

### Gán suite theo nhóm thay vì mọi tổ hợp

- **Smoke suite:** T01/T02 trên mọi hàng bắt buộc của ma trận.
- **Minimum-device suite:** T01–T12 ở thiết bị sát ngưỡng, với những ca áp dụng.
- **Platform-specific suite:** iOS/Android T07/T08/T09; Windows T08/T09; WebGL T10/tab lifecycle.
- **Performance suite:** T05/T06 trên đại diện low/mid/high.
- **Release regression:** kiểm tra save migration, store install, network và crash trên build ứng viên phát hành.

Ma trận tốt ghi rõ **thiết bị nào chịu trách nhiệm cho test nào**. Nếu không có ai chạy T07 trên mobile, hàng T07 là **NOT_TESTED**, không có nghĩa là PASS.

## 11. Mã Unity: ghi cấu hình runtime để gắn với bằng chứng

Một tester có thể ghi nhầm GPU/API của máy. Unity cung cấp `SystemInfo`, `Application` và `Screen` để **chụp cấu hình đang chạy trong Player**. Các số này là **metadata**, không phải phép đo GPU frame time hoặc mức RAM thực đã sử dụng.

### DeviceRuntimeSnapshot.cs

~~~csharp
using System;
using UnityEngine;

[Serializable]
public sealed class DeviceRuntimeSnapshot
{
    public string appVersion;
    public string unityVersion;
    public string platform;
    public string operatingSystem;
    public string graphicsApi;
    public string graphicsDevice;
    public int processorCount;
    public int systemRamReportedMB;
    public int graphicsRamReportedMB;
    public bool supportsComputeShaders;
    public int screenWidth;
    public int screenHeight;
    public float screenDpiReported;
    public float safeAreaX;
    public float safeAreaY;
    public float safeAreaWidth;
    public float safeAreaHeight;

    public static DeviceRuntimeSnapshot Capture()
    {
        Rect safe = Screen.safeArea;

        return new DeviceRuntimeSnapshot
        {
            appVersion = Application.version,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            operatingSystem = SystemInfo.operatingSystem,
            graphicsApi = SystemInfo.graphicsDeviceType.ToString(),
            graphicsDevice = SystemInfo.graphicsDeviceName,
            processorCount = SystemInfo.processorCount,
            systemRamReportedMB = SystemInfo.systemMemorySize,
            graphicsRamReportedMB = SystemInfo.graphicsMemorySize,
            supportsComputeShaders = SystemInfo.supportsComputeShaders,
            screenWidth = Screen.width,
            screenHeight = Screen.height,
            screenDpiReported = Screen.dpi,
            safeAreaX = safe.x,
            safeAreaY = safe.y,
            safeAreaWidth = safe.width,
            safeAreaHeight = safe.height
        };
    }
}

public sealed class DeviceSnapshotReporter : MonoBehaviour
{
    private void Start()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        DeviceRuntimeSnapshot snapshot =
            DeviceRuntimeSnapshot.Capture();

        Debug.Log(
            "QA_DEVICE_SNAPSHOT " +
            JsonUtility.ToJson(snapshot));
#endif
    }
}
~~~

### Cách dùng đúng

1. Gắn `DeviceSnapshotReporter` vào **Bootstrap scene của bản QA**.
2. Chạy trên Player build và lưu dòng log cùng **build ID, QA device slot và ngày test**.
3. So `graphicsApi` được báo cáo với **API thực tế trong cấu hình build**; không suy từ tên GPU.
4. Ghi `Screen.safeArea` theo **đơn vị pixel**, kiểm tra UI thật không nằm ngoài vùng cần thao tác.
5. Nếu `Screen.dpi` bằng 0 hoặc không đáng tin trên một thiết bị, ghi là **unknown**, không suy ra cỡ chữ vật lý từ 0.
6. `SystemInfo.systemMemorySize` và `graphicsMemorySize` là **dung lượng phần cứng do runtime báo cáo/ước lượng**, **không phải bộ nhớ app đang dùng** và không thay `Memory Profiler`.
7. Không dùng `SystemInfo.deviceUniqueIdentifier` hoặc thông tin tài khoản/thiết bị định danh người dùng trong báo cáo QA này.
8. Nếu gửi log về máy chủ nội bộ, áp dụng chính sách bảo mật dữ liệu phù hợp; **không bắt buộc gửi hardware metadata của người chơi production**.

**Giới hạn:** `SystemInfo.supportsComputeShaders == true` không chứng minh **mọi shader, RenderTexture format hoặc compute kernel** của dự án chạy đúng. Phải thử **hiệu ứng thực** trên graphics API và GPU đó. Bản build QA cũng có profiling overhead; performance budget cuối cùng cần so với build gần release.

## 12. Mã C# thuần: đánh giá hard gates và dữ liệu đo

Ma trận dễ bị tô màu PASS khi thiếu bằng chứng. Tạo một evaluator **không phụ thuộc MonoBehaviour** để tự động chặn các kết quả chưa đủ điều kiện. Nó đọc **kết quả do QA cung cấp**, không tự đo FPS hay cài đặt SDK.

### DeviceSupportGate.cs

~~~csharp
using System;

public enum TestGate
{
    NotTested,
    Pass,
    Fail,
    NotApplicable
}

public enum SupportDecision
{
    Pass,
    Fail,
    NeedsEvidence
}

public sealed class DeviceTestEvidence
{
    public TestGate BuildAndLaunch;
    public TestGate CoreGameplay;
    public TestGate Controls;
    public TestGate VisualAndSafeArea;
    public TestGate SaveAndRestore;
    public TestGate Lifecycle;
    public TestGate SustainedPlay;

    public bool NetworkIsRequired;
    public TestGate Network;

    // Các số này đến từ kết quả benchmark QA thực tế.
    public double? FrameP95Milliseconds;
    public double? FrameP95LimitMilliseconds;

    public double? PeakMemoryMB;
    public double? PeakMemoryLimitMB;
}

public static class DeviceSupportGate
{
    public static SupportDecision Evaluate(
        DeviceTestEvidence evidence)
    {
        if (evidence == null)
            throw new ArgumentNullException(nameof(evidence));

        TestGate[] required =
        {
            evidence.BuildAndLaunch,
            evidence.CoreGameplay,
            evidence.Controls,
            evidence.VisualAndSafeArea,
            evidence.SaveAndRestore,
            evidence.Lifecycle,
            evidence.SustainedPlay
        };

        foreach (TestGate gate in required)
        {
            if (gate == TestGate.Fail)
                return SupportDecision.Fail;
        }

        if (evidence.NetworkIsRequired &&
            evidence.Network == TestGate.Fail)
            return SupportDecision.Fail;

        // Phép đo vượt ngưỡng là FAIL, không chờ các test khác.
        if (evidence.FrameP95Milliseconds.HasValue &&
            evidence.FrameP95LimitMilliseconds.HasValue &&
            evidence.FrameP95Milliseconds.Value >
                evidence.FrameP95LimitMilliseconds.Value)
            return SupportDecision.Fail;

        if (evidence.PeakMemoryMB.HasValue &&
            evidence.PeakMemoryLimitMB.HasValue &&
            evidence.PeakMemoryMB.Value >
                evidence.PeakMemoryLimitMB.Value)
            return SupportDecision.Fail;

        foreach (TestGate gate in required)
        {
            if (gate != TestGate.Pass)
                return SupportDecision.NeedsEvidence;
        }

        if (evidence.NetworkIsRequired &&
            evidence.Network != TestGate.Pass)
            return SupportDecision.NeedsEvidence;

        if (!evidence.FrameP95Milliseconds.HasValue ||
            !evidence.FrameP95LimitMilliseconds.HasValue ||
            !evidence.PeakMemoryMB.HasValue ||
            !evidence.PeakMemoryLimitMB.HasValue)
            return SupportDecision.NeedsEvidence;

        if (evidence.FrameP95Milliseconds.Value <= 0 ||
            evidence.FrameP95LimitMilliseconds.Value <= 0 ||
            evidence.PeakMemoryMB.Value <= 0 ||
            evidence.PeakMemoryLimitMB.Value <= 0 ||
            double.IsNaN(evidence.FrameP95Milliseconds.Value) ||
            double.IsNaN(evidence.FrameP95LimitMilliseconds.Value) ||
            double.IsNaN(evidence.PeakMemoryMB.Value) ||
            double.IsNaN(evidence.PeakMemoryLimitMB.Value) ||
            double.IsInfinity(evidence.FrameP95Milliseconds.Value) ||
            double.IsInfinity(evidence.FrameP95LimitMilliseconds.Value) ||
            double.IsInfinity(evidence.PeakMemoryMB.Value) ||
            double.IsInfinity(evidence.PeakMemoryLimitMB.Value))
            return SupportDecision.NeedsEvidence;

        return SupportDecision.Pass;
    }
}
~~~

**Ý nghĩa của chính sách minh họa:**

- Mọi hard gate trong `required` **phải PASS**. `NotTested` hoặc `NotApplicable` ở một hard gate mẫu đều tạo `NeedsEvidence`.
- Nếu game **không cần mạng**, `NetworkIsRequired = false`; không dùng `NotApplicable` để bỏ qua một yêu cầu mạng đã được công bố.
- Nếu frame time/memory vượt ngưỡng, kết luận FAIL kể cả các test còn thiếu.
- Nếu chưa đo đủ p95 hay peak memory, kết luận **NeedsEvidence** thay vì suy từ `SystemInfo`.
- `PeakMemoryMB` cần là đại lượng **được định nghĩa nhất quán** theo công cụ/platform; không lấy số GPU memory phần cứng báo cáo làm peak memory app.
- Các ngưỡng phải được **phê duyệt theo support tier** trước khi nhập kết quả. Không cho tester tự tăng limit để biến một lần FAIL thành PASS.

**Đây là evaluator của chính sách mẫu**, không phải hệ thống phân phối bản build hay chứng nhận console. Một dự án thật cần thêm kiểm tra **build ID, test age, coverage các ca bắt buộc, lỗi chưa đóng và người phê duyệt**.

## 13. NUnit EditMode tests: không để UNKNOWN trở thành PASS

Các tests sau dùng **Unity Test Framework/NUnit** trong EditMode test assembly và kiểm tra logic ra quyết định. Chúng **không thay thế** phép thử trên thiết bị thật.

### DeviceSupportGateTests.cs

~~~csharp
using NUnit.Framework;

public sealed class DeviceSupportGateTests
{
    private static DeviceTestEvidence ValidEvidence()
    {
        return new DeviceTestEvidence
        {
            BuildAndLaunch = TestGate.Pass,
            CoreGameplay = TestGate.Pass,
            Controls = TestGate.Pass,
            VisualAndSafeArea = TestGate.Pass,
            SaveAndRestore = TestGate.Pass,
            Lifecycle = TestGate.Pass,
            SustainedPlay = TestGate.Pass,
            NetworkIsRequired = false,
            Network = TestGate.NotApplicable,
            FrameP95Milliseconds = 29.0,
            FrameP95LimitMilliseconds = 33.33,
            PeakMemoryMB = 440.0,
            PeakMemoryLimitMB = 500.0
        };
    }

    [Test]
    public void AllRequiredGatesPass_Accept()
    {
        Assert.AreEqual(
            SupportDecision.Pass,
            DeviceSupportGate.Evaluate(ValidEvidence()));
    }

    [Test]
    public void MissingInputTest_NeedsEvidence()
    {
        var e = ValidEvidence();
        e.Controls = TestGate.NotTested;

        Assert.AreEqual(
            SupportDecision.NeedsEvidence,
            DeviceSupportGate.Evaluate(e));
    }

    [Test]
    public void SaveFailure_Reject()
    {
        var e = ValidEvidence();
        e.SaveAndRestore = TestGate.Fail;

        Assert.AreEqual(
            SupportDecision.Fail,
            DeviceSupportGate.Evaluate(e));
    }

    [Test]
    public void SlowP95_Reject()
    {
        var e = ValidEvidence();
        e.FrameP95Milliseconds = 40.0;

        Assert.AreEqual(
            SupportDecision.Fail,
            DeviceSupportGate.Evaluate(e));
    }

    [Test]
    public void MissingMemoryMetric_NeedsEvidence()
    {
        var e = ValidEvidence();
        e.PeakMemoryMB = null;

        Assert.AreEqual(
            SupportDecision.NeedsEvidence,
            DeviceSupportGate.Evaluate(e));
    }

    [Test]
    public void RequiredNetworkNotTested_NeedsEvidence()
    {
        var e = ValidEvidence();
        e.NetworkIsRequired = true;
        e.Network = TestGate.NotTested;

        Assert.AreEqual(
            SupportDecision.NeedsEvidence,
            DeviceSupportGate.Evaluate(e));
    }
}
~~~

Các phép thử này chứng minh **evaluator không tự cấp PASS**, chứ không chứng minh hiệu năng thực của Android/iOS/PC. Một bài test tự tạo `ValidEvidence()` chỉ là fixture; bằng chứng PASS phát hành cần có **kết quả đo và log trên Player build**.

## 14. Đo và lưu kết quả như thế nào cho chính xác?

### Quy trình hiệu năng

1. Tạo **scenario gameplay cố định**: cùng scene, camera path, số enemy, VFX và input sequence.
2. Chạy **Player build** trên thiết bị đích; ghi quality preset, resolution, graphics API, frame cap, VSync.
3. Warm-up để bớt ảnh hưởng của asset loading/shader initialization ở ca steady-state.
4. Ghi **đoạn steady-state đủ dài** và một đoạn **stress burst** riêng (spawn, combat, scene load).
5. Lấy frame time p50/p95/p99 và CPU/GPU frame time khi công cụ hỗ trợ; đo memory peak và trend.
6. Chạy lại vài lần, đảo thứ tự cấu hình nếu cần tránh thiên lệch nhiệt độ hoặc cache.
7. Nếu kết quả sát ngưỡng, đừng chốt chỉ bằng một sample; kiểm tra frame pacing, throttling và variability.
8. Sau sửa lỗi, chạy lại trên **build chứa fix**, không dùng ảnh profiler của build cũ.

### Không trộn đơn vị và loại đo

| Số liệu | Cách đọc | Bẫy |
| --- | --- | --- |
| FPS trung bình | Mức frame rate quan sát được | Che các hitches hiếm |
| Frame time p95 (ms) | Mức thời gian mà 95% frames không vượt | Không cộng p95 của nhiều markers |
| CPU Main Thread ms | Mức việc trên main thread | Không luôn quyết định FPS nếu GPU-bound |
| GPU frame ms | Rendering workload | Khả năng profiler khác theo device |
| Process memory peak (MB/MiB) | Dung lượng app theo công cụ đã định nghĩa | Không đồng nghĩa `SystemInfo.systemMemorySize` |
| Graphics/native memory | Storage/allocators của asset, RT, engine | Driver cache và unified memory phức tạp |
| Cold-start seconds | Khởi động sau trạng thái lạnh xác định | Không so với warm restart |
| Crash-free sessions | Tỷ lệ trên sample đã quan sát | Ít lượt test không đủ thống kê |
| Battery drain/thermal | Hiệu quả chạy dài trên thiết bị | Phụ thuộc độ sáng/nhiệt/OS/power mode |

### Dữ liệu đo nên có ngữ cảnh

Không chỉ ghi “p95 = 31 ms”. Phải ghi “**AND-L1 / build B-104 / Low / landscape / 1280×720 / 30 FPS target / 100 enemies / 600 frames sau warm-up**: p95 = 31 ms” để người khác hiểu điều gì đã đạt.

Nếu device bị giới hạn frame rate bằng OS hoặc VSync, cần biết giới hạn này trước khi dùng FPS để suy hiệu năng CPU/GPU. Với mobile, theo dõi **thời gian chạy dài** vì kết quả 60 giây đầu có thể khác sau 30 phút.

## 15. Vòng đời ứng dụng và kiểm thử ngoại lệ

Một số lỗi hỗ trợ thiết bị không xuất hiện trong vòng lặp gameplay bình thường.

### Mobile

- Nhấn Home/chuyển app, **pause rồi resume**, quay lại trong lúc load scene hoặc save.
- Khóa/mở màn hình; thay đổi audio route (loa, Bluetooth, tai nghe) nếu sản phẩm hỗ trợ.
- Bật chế độ tiết kiệm pin hoặc chạy dưới memory pressure theo cách QA cho phép.
- Thay đổi mạng Wi-Fi ↔ mobile hoặc mất mạng khi yêu cầu online đang chạy.
- Kiểm tra notification/permission dialog không làm input stack bị khóa.
- Nếu hỗ trợ xoay màn hình, đổi orientation khi popup mở; kiểm tra safe area.
- Kiểm tra UI không tràn khi đổi **text size/accessibility setting** trong phạm vi OS/runtime mà game cam kết.

### Desktop

- Chuyển fullscreen/windowed/borderless, đổi resolution, alt-tab và quay lại.
- Gamepad kết nối/ngắt kết nối khi đang chơi; bàn phím/mouse focus.
- Nhiều màn hình, DPI/scaling khác nhau; cửa sổ bị kéo sang màn khác.
- Graphics quality change khi đang chạy, tải scene và memory resource lifetime.
- Kiểm tra file save path/permissions với user không có quyền admin.

### WebGL nếu là target

- Trang HTTPS, WebSocket/WSS nếu game dùng networking; browser khác nhau theo danh sách hỗ trợ.
- Tab background/focus/refresh, storage quota, cache update và memory constraints.
- Trình duyệt chặn một số API; không kỳ vọng raw desktop sockets hoạt động.
- Tải lại page giữa khi đang lưu/game scene; yêu cầu dữ liệu còn hay mất phải được mô tả rõ.

**Nguyên tắc:** khi platform có hành vi không thể kiểm soát (OS kill process, browser tab discard), tiêu chí hỗ trợ phải quy định **trạng thái khôi phục chấp nhận được** thay vì giả định mọi tác vụ async chắc chắn hoàn tất.

## 16. Quy trình quản trị ma trận trong chu kỳ phát hành

~~~mermaid
flowchart TD
    A[Chốt platforms và minimum spec dự kiến] --> B[Phân nhóm thiết bị + hard gates]
    B --> C[Chọn QA devices và test scenarios]
    C --> D[Build + ghi metadata runtime]
    D --> E[Smoke / Functional / Performance / Lifecycle]
    E --> F{Có FAIL hoặc UNKNOWN ở hard gate?}
    F -- Có --> G[Issue, owner, fix/retest hoặc đổi phạm vi hỗ trợ]
    G --> D
    F -- Không --> H[Release candidate approval]
    H --> I[Theo dõi crashes/field telemetry sau phát hành]
    I --> B
~~~

### Tần suất chạy

| Thời điểm | Phần ma trận phải cập nhật |
| --- | --- |
| **Mỗi commit/PR** | Unit tests, asset/import checks, build validation theo CI |
| **Mỗi build QA** | Smoke suite trên các target quan trọng |
| **Sau thay đổi render pipeline/shader** | GPU/API tiers, visual correctness, graphics memory |
| **Sau thay đổi Input System/UI** | Touch/gamepad/navigation, safe area và accessibility |
| **Sau thay đổi save/load/Addressables** | Scene loops, suspend/resume, migration và peak memory |
| **Sau cập nhật Unity/package/OS** | Compatibility, AOT/IL2CPP, native plugin, graphics API |
| **Trước release candidate** | Hard gates + hiệu năng lâu dài + bug blocker review |
| **Sau phát hành** | Crash/ANR/hang trends và model/OS phân bố người dùng theo quy định bảo mật |

Khi công bố hỗ trợ phiên bản mới, **ma trận cũ không tự mở rộng**. Thêm OS/GPU family mới có thể tạo hàng mới và phải được kiểm chứng hoặc ghi chưa hỗ trợ.

### Release decision

Bản release không nên được duyệt khi:

- Một **minimum-supported** device vẫn FAIL core gameplay/save.
- Một hard gate còn **NOT_TESTED/BLOCKED** nhưng marketing vẫn công bố đã hỗ trợ.
- Có crash/hang nghiêm trọng chưa có workaround chấp nhận được.
- Frame/memory budget của target bắt buộc bị vượt mà không có chính sách điều chỉnh quality hoặc minimum spec minh bạch.

Nếu team quyết định **thu hẹp danh sách thiết bị hỗ trợ**, phải cập nhật yêu cầu sản phẩm, store metadata và kế hoạch truyền thông; không được chỉ xóa hàng FAIL khỏi bảng để tỷ lệ PASS đẹp hơn.

## 17. Bài thực hành: lập ma trận hỗ trợ cho game Unity 3D

**Bối cảnh:** một game hành động 3D có Main Menu, Level01, BossScene và lưu tiến trình. Nhân vật di chuyển, dùng Animator, va chạm vật lý, VFX khi đánh boss, nhạc/âm thanh, UI hiển thị HP và inventory. Nhóm dự kiến phát hành trên **Android, iOS và Windows** với input touch hoặc mouse/keyboard; gamepad trên PC là một tính năng công bố. **WebGL và console chưa nằm trong cam kết**.

### Giả định được cung cấp

| Dữ kiện | Giá trị thực hành |
| --- | --- |
| Platform bắt buộc | Android, iOS, Windows |
| Mức quality | Mobile Low/Medium/High và PC Low/High |
| Minimum target | Mobile Low: 30 FPS; PC Low: 30 FPS |
| Preferred target | Mobile High và PC High: 60 FPS |
| Scene nặng | BossScene có 100 enemy/VFX và UI đang cập nhật |
| Scene transitions | Menu → Level01 → BossScene → Menu, lặp 10 lần |
| Save test | Save sau BossScene → kill/restart → restore |
| Mobile endurance | Chạy BossScene 30 phút |
| Inputs | Android/iOS touch; Windows mouse/keyboard + gamepad |
| Languages | Tiếng Việt và tiếng Anh |
| Chỉ số | Frame p95, memory peak, crash/soft lock, load time |
| Bằng chứng | Player build log/screenshot/profiler capture |

**Dữ liệu chưa được cung cấp:** model thiết bị thật, OS version, RAM, GPU/API và memory limit. Người học phải **điền từ inventory QA và đo thực tế**, không được bịa một model/giá trị để tự đánh PASS.

### Phần A — Tạo ma trận

1. Chọn ít nhất **hai Android devices** thuộc hai GPU/RAM tiers khác nhau, trong đó có một máy sát minimum dự kiến.
2. Chọn một **iPhone thấp nhất** mà dự án dự kiến hỗ trợ và một iOS/iPadOS configuration có tỷ lệ màn khác.
3. Chọn **PC low** và **PC high** với GPU/driver/graphics API khác nhau nếu có thể.
4. Với mỗi máy, ghi QA device ID, OS, GPU/API, screen, input, quality, build ID.
5. Xác định **minimum supported** và **recommended**, không đặt ngưỡng chung cho mọi tier.
6. Gán suite T01–T12 cho từng nhóm, bổ sung ca riêng cho gamepad và safe area.

### Phần B — Chạy phép thử và ghi dữ liệu

7. Chạy Fresh Install/Launch và chơi qua BossScene; kiểm tra gameplay + audio + graphics correctness.
8. Trên mobile, thử Home/app switch, resume và ngắt mạng khi game đang lưu/đăng nhập nếu có.
9. Trên Windows, thử fullscreen/windowed, gamepad unplug/replug và alt-tab.
10. Chạy 10 vòng scene transitions; sau cùng mốc Menu đo trend memory/owner count, không kết luận leak từ một đỉnh load.
11. Chạy BossScene 30 phút trên máy low-end; ghi frame time đầu/giữa/cuối để phát hiện thermal throttling.
12. Đo p50/p95/p99 frame time, CPU/GPU bottleneck, peak memory và thời gian tải.
13. Kiểm tra UI tiếng Việt/Anh, safe area, text và chạm nút ở nhiều tỷ lệ màn.
14. Ghi các ca FAIL thành issue, sửa lỗi rồi **retest trên build mới**.

### Phần C — Bảng kết quả tự điền

| Device slot | Build | Smoke | Gameplay | Input/UI | Save | Lifecycle | Perf p95 | Memory peak | Final |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AND-L1 | … | … | … | … | … | … | … | … | … |
| AND-M1 | … | … | … | … | … | … | … | … | … |
| IOS-MIN | … | … | … | … | … | … | … | … | … | … |
| IOS-TAB | … | … | … | … | … | … | … | … | … | … |
| WIN-L1 | … | … | … | … | … | … | … | … | … | … |
| WIN-H1 | … | … | … | … | … | … | … | … | … | … |

Các ô “…” **không phải PASS**; chúng là thông tin người học cần thu thập. Nếu thiết bị không khả dụng, ghi **BLOCKED** hoặc chọn một thiết bị đại diện thay thế theo tiêu chí đã phê duyệt.

### Tiêu chí nghiệm thu bài thực hành

- Có ít nhất sáu **cấu hình QA có thật** và giải thích vì sao chọn chúng.
- Các trường **OS/GPU/API/RAM/screen/input** có chứng cứ, không suy đoán từ tên model.
- Hard gates được định nghĩa trước khi chạy và không được bù bằng điểm cảm tính.
- Có một đường kiểm thử **minimum-supported**, không chỉ máy mạnh.
- Có kiểm tra scene load, save/restore, UI safe area, input, audio và suspend/resume.
- Có frame p95 với quality/resolution và build ID; không chỉ ghi FPS trung bình.
- Có memory peak và kiểm tra nhiều lần scene transition để tìm giữ tài nguyên ngoài ý muốn.
- Có trạng thái **NOT_TESTED/BLOCKED** rõ ràng khi thiếu coverage.
- Mọi FAIL đều có issue và bằng chứng retest sau sửa.
- Kết luận nêu được **được hỗ trợ, cần hạn chế, hoặc chưa đủ bằng chứng** cho từng tier.

## 18. Câu hỏi ôn tập

1. Target platform, supported configuration và tested configuration khác nhau ở đâu?
2. Vì sao chạy được Main Menu chưa đủ để đạt minimum supported?
3. Những trục nào làm hai điện thoại cùng Android version vẫn khác nhau về tương thích?
4. Vì sao cần test cả GPU family và graphics API của build thực?
5. Khi nào cần thêm một hàng riêng cho safe area hoặc input?
6. Pairwise giúp tiết kiệm số lượt test nhưng không thay thế những ca nào?
7. Vì sao hai model mạnh có thể kém hữu ích hơn một model mạnh và một model sát minimum?
8. PASS của bản build cũ có tự áp dụng cho bản build nâng cấp render pipeline không?
9. Vì sao UNKNOWN/NOT_TESTED không được xem là PASS?
10. Một tiêu chí p95 ≤ 33,33 ms nói lên điều gì với target 30 FPS?
11. Vì sao FPS trung bình có thể che hiện tượng giật?
12. `SystemInfo.graphicsMemorySize` có phải số MB graphics memory mà game đang dùng không?
13. Vì sao cần chạy Player build thay vì chỉ Play Mode trong Editor?
14. Khi test Android resume trong lúc save đang chạy, cần quan sát các hậu quả nào?
15. Vì sao không nên trộn GPU p95 với CPU frame time như hai con số có thể cộng trực tiếp?
16. Khi một thiết bị FAIL core gameplay nhưng PASS hiệu năng, kết quả hỗ trợ nên là gì?
17. Một test bị BLOCKED vì thiếu devkit có được tính vào coverage PASS không?
18. Nếu nhóm bỏ cấu hình low-end khỏi phạm vi hỗ trợ, cần cập nhật những tài liệu/quyết định nào?
19. Vì sao test 10 scene transitions giúp phát hiện lỗi không xuất hiện trong một lượt chơi?
20. Báo cáo kiểm thử nào đủ để nhóm khác tái lập kết quả trên cùng phần cứng và build?

**Kết luận:** Ma trận thiết bị kiểm thử là **hợp đồng hỗ trợ có bằng chứng**, không phải danh sách máy dùng thử. Hãy xác định platform và minimum spec dự kiến, nhóm thiết bị theo CPU/GPU/OS/graphics API/input/màn hình, chọn ca đại diện theo rủi ro, rồi gắn **hard gates và ngân sách định lượng** cho từng tier. Thu dữ liệu trong **Player build trên thiết bị đích**, ghi rõ PASS/FAIL/NOT_TESTED, quản lý evidence theo build ID và retest sau mỗi thay đổi quan trọng. Chỉ công bố hỗ trợ khi chức năng, hiệu năng, bộ nhớ, lifecycle và trải nghiệm người chơi đều đạt tiêu chí đã thống nhất.

