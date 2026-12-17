# Xác định khả năng phần cứng và giới hạn của từng nền tảng

## 1. Vì sao cùng một game Unity chạy khác nhau trên các thiết bị?

Một Scene Unity chứa 40 NPC, vài trăm Particle System, UI, AudioSource và một Camera dùng hiệu ứng hậu kỳ có thể chạy ổn ở 60 FPS trên PC nhưng giảm còn 25–30 FPS trên điện thoại phổ thông. Trên một điện thoại khác, GPU hỗ trợ compute shader nhưng shader vẫn không chạy vì Graphics API hoặc shader variant không phù hợp. Trên WebGL, game có thể tải được nhưng gặp giới hạn bộ nhớ, quyền truy cập file, âm thanh hoặc chính sách của trình duyệt.

Những sự cố này không thể giải quyết chỉ bằng câu hỏi **“máy có bao nhiêu RAM?”**. Một bản phát hành cần xác định đồng thời **khả năng phần cứng**, **hỗ trợ thực tế của hệ điều hành/graphics API**, **giới hạn chính sách nền tảng** và **hiệu năng bền vững trong điều kiện gameplay**.

Trong module `GAME_UNITY`, bài thuộc chương **Thiết bị và nền tảng**. Nó liên hệ trực tiếp với Scene, GameObject/Prefab, C# và `MonoBehaviour`, vật lý, hình ảnh, âm thanh, tài nguyên, build pipeline và phép đo trên thiết bị đích.

Sau bài, bạn có thể:

1. Phân biệt **hardware capability**, **platform support** và **measured performance**; không suy FPS từ thông số máy.
2. Đọc các tín hiệu runtime từ `SystemInfo`, `Screen`, `Application` và kiểm tra định dạng render/feature trước khi dùng.
3. Lập ma trận Android, iOS, desktop, WebGL, console và XR theo **những khác biệt ảnh hưởng kiến trúc**.
4. Xác định hạn mức CPU, GPU, RAM, lưu trữ, nhiệt, pin, màn hình và input theo nhóm thiết bị.
5. Thiết kế **quality tiers**, fallback và user override mà không mặc định mọi thiết bị trong một platform giống nhau.
6. Dùng Profiler và Player build kiểm chứng ngưỡng phát hành, đo cả trường hợp kéo dài và thay đổi vòng đời ứng dụng.

**Nguyên tắc:** một API trả `true` nghĩa là *có dấu hiệu hỗ trợ tính năng*, không bảo đảm tính năng **hoạt động đúng với shader/driver/project cụ thể**, càng không bảo đảm **đủ nhanh** khi chạy nội dung thật.

## 2. Ba lớp quyết định: hỗ trợ, hiệu năng và chính sách

```mermaid
flowchart TD
    Product[Thiết kế gameplay và mục tiêu chất lượng] --> Need[Feature cần dùng: HDR / compute / 60 FPS / touch]
    Need --> HW{Runtime capability hỗ trợ?}
    HW -->|Không| Fallback[Phương án dự phòng tương đương gameplay]
    HW -->|Có| Platform{API / OS / quyền / build hỗ trợ?}
    Platform -->|Không| Fallback
    Platform -->|Có| Perf{Player build đạt ngân sách?}
    Perf -->|Không| Lower[Giảm quality / đổi chiến lược / giới hạn thiết bị]
    Perf -->|Có| Enable[Bật feature có điều kiện]
    Fallback --> QA[Test gameplay và visual correctness]
    Lower --> QA
    Enable --> QA
```

| Lớp | Câu hỏi | Loại bằng chứng |
| --- | --- | --- |
| **Khả năng (capability)** | GPU/API có hỗ trợ compute, instancing, render texture format, texture size không? | `SystemInfo`, query API, tài liệu backend và thử tạo resource thật. |
| **Hỗ trợ nền tảng (availability/policy)** | OS, Graphics API, quyền riêng tư, SDK, browser hoặc store có cho phép tính năng không? | Build Settings/Player Settings, API nền tảng, test runtime và yêu cầu phát hành hiện hành. |
| **Hiệu năng (performance)** | Có giữ 30/60 FPS, đủ RAM, nhiệt và pin trong thời gian chơi không? | Player Profiler, GPU/OS tools, memory snapshots và bài benchmark thiết bị thật. |
| **Chất lượng gameplay** | Fallback có giữ khả năng đọc đòn đánh, điều khiển, UI và âm thanh đúng không? | QA tương tác, video so sánh, kiểm thử input và accessibility. |

**Ví dụ:** `SystemInfo.supportsComputeShaders == true` là điều kiện cần của một hiệu ứng compute. Nhưng GPU vẫn có thể quá yếu với 200.000 hạt, compute shader có thể không được đóng gói đúng variant, hoặc đường render target của project không phù hợp. Kết luận phải dựa trên **capability gate + thử chạy + profiling**.

## 3. Chốt tập thiết bị và tình huống dùng thực tế

Trước khi chỉnh Quality Settings, hãy viết rõ **thiết bị nào sẽ được hỗ trợ**. Không thể thiết kế ngân sách cho “mọi Android” hoặc “mọi PC”.

### 3.1. Những thông tin tối thiểu của một device profile

| Trường | Mục đích |
| --- | --- |
| Platform, OS version, build target | Xác định API, SDK, chính sách và đường đóng gói. |
| CPU architecture/core count và loại SoC/CPU | Nhận diện đặc điểm đa luồng và thiết bị mục tiêu; không trực tiếp suy ra tốc độ. |
| GPU model, Graphics API, driver | Kiểm chứng shader variant, compute, instancing, định dạng texture/render target. |
| RAM và memory pressure | Định ngân sách peak/steady-state, tránh ứng dụng bị OS đóng. |
| Kích thước/refresh màn hình | Xác định resolution, pixel workload, frame pacing và UI. |
| Kiểu input và thiết bị phụ | Touch, mouse, keyboard, controller, gamepad, XR controllers hoặc accessibility input. |
| Lưu trữ và network | Dung lượng cài đặt/cache, throughput/latency khi tải AssetBundle/Addressables. |
| Điều kiện nhiệt/pin/nguồn điện | Kiểm tra sustained performance, không chỉ benchmark máy nguội. |
| Quyền và vòng đời ứng dụng | Background/pause, microphone/camera, filesystem sandbox, suspend/resume. |

### 3.2. Ba nhóm thiết bị minh họa

| Nhóm sản phẩm | Hướng cấu hình khởi đầu | Điều phải đo |
| --- | --- | --- |
| **Tier L — phổ thông** | Ưu tiên 30 FPS ổn định, render scale vừa phải, bóng/VFX có giới hạn | Combat đông, peak RAM, tải Scene và thermal sau nhiều phút. |
| **Tier M — trung bình** | 60 FPS khi đủ headroom, chất lượng texture/shadow trung bình | P95 frame time, UI/animation, băng thông bộ nhớ và độ ổn định pin. |
| **Tier H — cao cấp** | 60 FPS chất lượng cao hoặc tùy chọn 90/120 trên màn hình phù hợp | GPU work, input latency, refresh mode và performance bền vững. |

Đây là **các tier do dự án đề xuất**, không phải bảng xếp hạng chính thức. Không tự gán tier chỉ bằng dung lượng RAM: điện thoại có RAM lớn nhưng GPU yếu vẫn có thể chạy chậm; một thiết bị có GPU mạnh nhưng quá nóng có thể tụt hiệu năng sau 10 phút.

## 4. Khác biệt quan trọng giữa các nền tảng

| Nền tảng | Điểm cần kiểm chứng | Rủi ro đặc thù |
| --- | --- | --- |
| **Android** | Nhiều GPU/SoC/driver, Vulkan hoặc OpenGL ES theo build và thiết bị, texture compression, RAM, touch, refresh | Phân mảnh thiết bị, driver khác nhau, nhiệt, app background, permission và bộ nhớ dùng chung CPU/GPU. |
| **iOS/iPadOS** | Metal, model/GPU generation, memory budget, touch, Safe Area, lifecycle | OS quản lý memory pressure/suspend nghiêm, shader/resource format, thiết lập quyền và review store. |
| **Windows PC** | Direct3D 11/12 hoặc Graphics API được project chọn; GPU tích hợp/rời, nhiều độ phân giải, input | GPU driver/VRAM biến thiên, VSync/VRR, cửa sổ/fullscreen, đa màn hình, mod và thiết bị ngoại vi. |
| **macOS** | Metal, kiến trúc máy, kích thước hiển thị, input, sandbox/notarization tùy phát hành | Shader/backend differences, Retina scaling, policy quyền và đường phân phối. |
| **Linux desktop** | Graphics API/backend theo phiên bản Unity và hệ thống, driver GPU, windowing | Khác driver/distribution, hỗ trợ graphics API không đồng nhất, packaging. |
| **WebGL** | Browser, WebGL2/graphics capability, memory budget, asset tải qua HTTP(S), input chính sách trình duyệt | Browser memory/threads/audio policy, CORS, kích thước tải, tab background; hỗ trợ phụ thuộc Unity/browser/version. |
| **Console** | Devkit, SDK, graphics/memory budgets và hệ thống chứng nhận của từng nhà sản xuất | Yêu cầu riêng về suspend/resume, controller, save, network, performance và certification. |
| **XR/VR/AR** | Runtime/headset, stereo rendering, tracking, controllers, refresh rate, comfort | Ngân sách render hai mắt, motion-to-photon latency, reprojection, thermal trên headset di động. |

**Không đồng nhất platform với graphics backend.** Hai máy Android có thể chạy bằng Graphics API khác nhau; hai máy Windows có driver/GPU rất khác dù cùng build. Cấu hình Player Settings và shader variants phải tương thích **backend thực sự chạy**.

**Không tự khẳng định WebGL luôn không có thread hoặc console luôn dùng một API:** khả năng này thay đổi theo phiên bản Unity, browser, cấu hình triển khai, isolation headers, SDK và nền tảng. Đánh giá theo **build và runtime cụ thể**, không ghi quy tắc tuyệt đối dựa vào tên platform.

## 5. CPU: số lõi không bằng ngân sách thực tế

`SystemInfo.processorCount` cho biết số logical processor Unity/OS báo, nhưng **không đo tốc độ từng lõi**. Mobile SoC thường có lõi hiệu năng cao và lõi tiết kiệm điện; OS có thể chuyển luồng giữa các lõi khi nóng hoặc dùng battery saver.

### Những câu hỏi cần hỏi khi tối ưu CPU

1. Game có bao nhiêu `MonoBehaviour.Update`, `FixedUpdate`, Animator, Physics bodies và AI agents?
2. Main thread có đang là **đường găng**, hay worker jobs/Job System chờ dependency?
3. Render thread/driver submission có chiếm thời gian đáng kể không?
4. Job System/Burst có phù hợp loại dữ liệu hay bị `JobHandle.Complete` chặn sớm?
5. Có spike do Instantiate/Destroy, GC, deserialization, shader warmup hoặc load Scene?

| Tín hiệu | Kết luận đúng hơn |
| --- | --- |
| `processorCount = 8` | OS báo 8 logical processors; **không** có nghĩa 8 lõi đều nhanh như CPU desktop. |
| Main thread 19 ms ở mục tiêu 60 FPS | Đường CPU chính có nguy cơ vượt ngân sách 16,67 ms, cần điều tra trên Profiler. |
| GPU 22 ms, main thread 9 ms | Nên điều tra GPU trước; giảm `Update` từ 9 xuống 7 ms chưa chắc tăng FPS. |
| CPU 8 ms, frame interval 33,33 ms | Có thể đang cap 30 FPS hoặc chờ VSync; không kết luận CPU chậm. |

**Frame budget tham khảo:** 30 FPS → `1000/30 = 33,33 ms/frame`; 60 FPS → `16,67 ms`; 90 FPS → `11,11 ms`; 120 FPS → `8,33 ms`. CPU và GPU có thể pipeline song song: **không cộng đơn giản CPU time + GPU time** thành tổng frame interval.

### Thermal là một giới hạn động

Một máy Android giữ CPU work 9 ms/GPU work 11 ms khi nguội nhưng sau 15 phút GPU lên 18 ms do giảm xung. Không có một “capability flag” tĩnh nào bảo đảm điều đó không xảy ra. Cần đo **sustained performance** qua nhiều pha, có chính sách hạ chất lượng và kiểm tra gameplay khi tier thay đổi.

## 6. GPU: hỗ trợ Graphics API khác với đủ nhanh để render

GPU có những giới hạn liên quan shader và render target:

| Khả năng | Câu hỏi | Đường dự phòng |
| --- | --- | --- |
| **Compute shader** | `supportsComputeShaders` là true và kernel/resource chạy đúng backend không? | VFX/AI nhẹ chạy CPU, Particle System thường hoặc shader fragment đơn giản. |
| **GPU instancing** | `supportsInstancing` là true, material/shader thật sự có draw instanced không? | SRP Batcher, static batching hoặc MeshRenderer bình thường. |
| **HDR RenderTexture** | Format `ARGBHalf` có được hỗ trợ qua query thực không? | LDR `ARGB32`, đổi pipeline/post-processing phù hợp. |
| **Texture format** | ASTC/ETC/BC hay format import có hoạt động trên thiết bị/build đó không? | Platform-specific import, texture compression fallback, giảm resolution. |
| **Texture size** | Kích thước texture có vượt `maxTextureSize` và ngân sách VRAM/RAM không? | Chia atlas, mipmap/streaming, giảm maxTextureSize, LOD. |
| **Shadow, MSAA, post-process** | Máy chịu được pass/resolution tương ứng không? | Giảm shadow distance/cascades, MSAA hoặc post effects. |
| **Shader precision/variants** | Shader có compile/render đúng API, keyword và pipeline không? | Variant dự phòng, Unlit/less expensive shader, build-time validation. |
| **Stereo XR/multiview** | Runtime/headset và render pipeline hỗ trợ đường stereo nào? | Cấu hình stereo alternative được runtime khuyến nghị; đo hai mắt. |

### Material và shader trong build có thể khác Editor

Shader Graph/URP shader chạy trong Editor không chứng minh mọi variant đều có trong Player. Shader stripping, Graphics API, color space, render pipeline asset và quality level có thể khiến đường render trên Android/WebGL khác PC.

**Ví dụ:** một Shader Graph dùng compute để sinh particles không thể chuyển bằng cách chỉ gọi `SystemInfo.supportsComputeShaders`. Cần có **Prefab/Material fallback** và thử rằng đường fallback **giữ logic, telegraph và visibility** của gameplay.

### Render target HDR không đơn giản “tốn gấp đôi”

Định dạng `ARGB32` thường có dữ liệu màu cơ sở **4 byte/pixel**; `ARGBHalf` là **8 byte/pixel** cho phần màu. Tuy nhiên tổng footprint còn phụ thuộc depth/stencil, MSAA, mipmaps, resolve texture, alignment, RenderGraph/pipeline và driver. Không suy tổng VRAM của frame bằng cách cộng một render target duy nhất.

## 7. RAM, graphics memory và dung lượng file: ba thứ khác nhau

`SystemInfo.systemMemorySize` và `SystemInfo.graphicsMemorySize` cung cấp **thông tin tham khảo** theo những gì OS/driver báo, thường ở đơn vị MiB/MB theo API. Chúng **không phải ngân sách bộ nhớ khả dụng chắc chắn** của ứng dụng.

- Trên nhiều thiết bị mobile, CPU/GPU **chia sẻ bộ nhớ vật lý**; “graphics memory” không nhất thiết là một VRAM chuyên dụng độc lập.
- Hệ điều hành, ứng dụng nền, driver và asset streaming cũng dùng bộ nhớ; **tổng RAM máy không bằng RAM game được phép sử dụng**.
- Trên một số hệ thống, báo cáo graphics memory có thể không chính xác, bằng 0 hoặc không phản ánh memory pressure thực tế.
- Texture nén trên disk không đồng nghĩa runtime memory: ảnh còn có mipmaps, CPU readable copy, texture streaming và GPU residency.
- File AssetBundle/Addressables có kích thước tải riêng; giải nén, parse/deserialize có thể cần **peak memory tạm** lớn hơn steady state.

### Ví dụ tính footprint màu cơ sở

| Render target | Dữ liệu RGBA8 cơ sở | Ghi chú |
| --- | ---: | --- |
| 1280 × 720 | `1280 × 720 × 4 = 3.686.400 byte ≈ 3,52 MiB` | Chỉ một color buffer, chưa depth/MSAA. |
| 1920 × 1080 | `1920 × 1080 × 4 = 8.294.400 byte ≈ 7,91 MiB` | Số pixel gấp **2,25 lần** 720p. |
| Hai RGBA8 buffers 1080p | `≈ 15,82 MiB` | Có thể là color + history/resolve; không mô tả đủ cả pipeline. |
| Một ARGBHalf 1080p | `≈ 15,82 MiB` | 8 byte/pixel cho phần màu, chưa attachments. |

**Sự khác nhau:** memory cho textures/RenderTexture phải đo bằng **Memory Profiler, GPU tooling và OS footprint**. Tính payload giúp **ước lượng trước**; số runtime cần bằng chứng.

### Ba ngân sách RAM thực hành

1. **Steady-state:** mức dùng trong combat/menu ổn định.
2. **Peak during loading:** khi Scene mới đã tải nhưng Scene cũ/tài nguyên trung gian còn giữ.
3. **After unloading:** mức giữ lại khi đã release các handle, RenderTexture, GameObject đúng owner.

Đừng chỉ đo steady state rồi cho phép trò chơi crash ở cửa chuyển Scene. Trên mobile, đo memory pressure/OS termination trên thiết bị RAM thấp nhất có trong phạm vi hỗ trợ.

## 8. Màn hình, FPS, safe area và phương thức nhập liệu

### 8.1. Resolution và refresh

`Screen.width`/`Screen.height` phản ánh kích thước rendering/display context được Unity cung cấp tại thời điểm đó. Chúng có thể thay đổi do orientation, cửa sổ desktop, split-screen, dynamic resolution hoặc thiết lập render scale. Không coi một màn hình 1080p là luôn phải render nội bộ đúng 1920 × 1080.

`Screen.currentResolution` cung cấp thông tin chế độ hiện tại theo platform; API tần số quét như `refreshRateRatio` ở phiên bản Unity mới có thể khác API `refreshRate` ở bản cũ. Một số platform/browser không cung cấp đầy đủ hoặc báo chế độ ước lượng. **Không suy chắc màn hình đạt 120 FPS chỉ vì có 120 Hz.**

### 8.2. Safe Area và orientation

Trên điện thoại có notch/dynamic island, góc bo tròn hoặc vùng hệ thống, `Screen.safeArea` trả về vùng hình chữ nhật an toàn trong không gian tọa độ màn hình. UI HUD phải tránh đặt nút gameplay ngoài vùng này. Với rotation, foldable hoặc thay kích thước cửa sổ, cần **cập nhật anchor/safe area khi kích thước thay đổi**.

Đừng hardcode “notch = 40 px” theo hãng máy. Khi so UI, thử portrait/landscape, thay orientation runtime và độ lớn text/accessibility.

### 8.3. Input không đồng nghĩa platform

| Giả định dễ sai | Cách làm đúng |
| --- | --- |
| “Android luôn dùng touch” | Android có thể gắn gamepad, chuột, bàn phím; điều khiển theo device thực có. |
| “PC không có touch” | Laptop/touchscreen PC vẫn có; dùng Input System để detect thiết bị. |
| “Có controller nghĩa là analog sticks giống nhau” | Layout, button mapping, dead zone và haptics khác; kiểm thử mapping. |
| “Mobile có gyroscope” | Sensor/hỗ trợ/permission có thể khác; có fallback điều khiển không cần cảm biến. |
| “UI 1080p đẹp thì trên mọi máy đẹp” | Safe Area, DPI, aspect ratio, localization và text scaling có thể phá bố cục. |

Nếu project dùng **Input System package**, ưu tiên action maps/control schemes và phản hồi khi thiết bị kết nối/ngắt. Không trộn giả định Legacy Input với New Input System rồi coi cả hai tự hoạt động nếu **Active Input Handling** chưa cấu hình tương thích.

## 9. Nền tảng giới hạn vòng đời, lưu trữ, âm thanh và mạng

Không phải mọi giới hạn đều nằm trong GPU:

| Hệ thống | Mobile | Desktop/WebGL/Console |
| --- | --- | --- |
| **Pause/focus/background** | OS có thể suspend, hạn chế tác vụ nền hoặc hủy app khi thiếu RAM | Desktop có focus/window states; WebGL chịu policy tab background; console có suspend/resume riêng. |
| **Lưu game** | Sandbox, quota, cloud/backup và permission theo OS | `Application.persistentDataPath` thường hữu ích nhưng hành vi và quyền khác theo platform; WebGL dùng storage browser với quota riêng. |
| **Âm thanh** | Audio route đổi giữa loa/tai nghe/Bluetooth, focus/interruption | Desktop đổi output device; browser có quy tắc user gesture để bắt đầu audio. |
| **Network** | Wi-Fi/cellular chuyển mạng, mất kết nối, data cost | NAT/firewall, browser CORS/HTTPS/security context, console platform services. |
| **Camera/microphone** | OS permission và privacy prompt | Browser permission/user gesture, desktop privacy controls, console SDK policy. |
| **Tải nội dung** | Bộ nhớ và storage hạn chế, download qua mạng di động | Desktop SSD/HDD khác nhau, WebGL initial download và browser cache, console packaging rules. |

### Dùng callback đúng thay vì giả định app luôn chạy

Unity cung cấp các callback như `OnApplicationPause(bool)` và `OnApplicationFocus(bool)` trong `MonoBehaviour` để phát hiện một phần thay đổi vòng đời. Nhưng thứ tự, số lần và sự kiện OS cụ thể **khác giữa nền tảng**; không dùng một callback đơn lẻ làm đảm bảo tuyệt đối đã lưu dữ liệu khi ứng dụng bị OS kill.

**Ví dụ chính sách:** khi mất focus, game single-player có thể giảm tốc hoặc pause; multiplayer vẫn phải giữ kết nối/rejoin theo kiến trúc, nhưng khi app bị suspend không được giả định network tick tiếp tục bình thường. Audio có thể cần ngừng phát hoặc khôi phục theo trạng thái người dùng.

**Quyền riêng tư:** không thu thập device identifier, thông tin tài khoản, danh bạ, microphone hoặc crash logs có dữ liệu cá nhân mà không có lý do, permission và chính sách phù hợp. Telemetry phần cứng chỉ nên lưu trường tối thiểu và theo hướng dẫn quyền riêng tư của dự án.

## 10. Ví dụ C#: ghi nhận khả năng runtime một lần

Ta tạo một `MonoBehaviour` nhỏ để biết **build đang chạy trên nền tảng nào**, GPU/API nào và các dấu hiệu hỗ trợ cơ bản. Script này **không đo FPS**, không chọn tier và không đòi quyền truy cập thiết bị.

### `RuntimeCapabilityReport.cs`

```csharp
using UnityEngine;

public sealed class RuntimeCapabilityReport : MonoBehaviour
{
    [SerializeField] private bool logAtStartup = true;

    private void Start()
    {
        if (logAtStartup)
            LogCapabilities();
    }

    [ContextMenu("Log Device Capabilities")]
    public void LogCapabilities()
    {
        // Chỉ báo các trường cần cho QA; tránh device IDs cá nhân.
        Debug.Log(
            $"[DEVICE] platform={Application.platform}; " +
            $"graphicsAPI={SystemInfo.graphicsDeviceType}; " +
            $"GPU={SystemInfo.graphicsDeviceName}; " +
            $"CPUThreads={SystemInfo.processorCount}; " +
            $"reportedRAM={SystemInfo.systemMemorySize} MB; " +
            $"reportedGraphicsMemory={SystemInfo.graphicsMemorySize} MB",
            this);

        Debug.Log(
            $"[DISPLAY] Screen={Screen.width}x{Screen.height}; " +
            $"currentResolution={Screen.currentResolution}; " +
            $"safeArea={Screen.safeArea}; " +
            $"qualityIndex={QualitySettings.GetQualityLevel()}",
            this);

        Debug.Log(
            $"[FEATURE] compute={SystemInfo.supportsComputeShaders}; " +
            $"instancing={SystemInfo.supportsInstancing}; " +
            $"maxTextureSize={SystemInfo.maxTextureSize}; " +
            $"ARGBHalfRenderTarget=" +
            $"{SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.ARGBHalf)}",
            this);
    }
}
```

**Dùng như sau:** tạo một GameObject `DeviceDiagnostics` trong màn hình debug, gắn script rồi chạy **Player build** trên từng thiết bị. Lưu log cùng build ID, Unity version và Graphics API của bản build. `ContextMenu` giúp gọi thủ công trong Editor; trên Player, cung cấp nút debug UI hoặc gọi `LogCapabilities()` qua code nếu cần.

**Đọc kết quả đúng:**

- `SystemInfo.graphicsMemorySize` và `systemMemorySize` chỉ là **reported information**. Không lấy `graphicsMemorySize × 0,8` làm ngân sách VRAM an toàn cho mọi platform.
- `supportsInstancing = true` không xác nhận Material của bạn đã có **instanced draw**; dùng Frame Debugger/Profiler kiểm tra.
- `SupportsRenderTextureFormat(ARGBHalf) = true` không tự xác nhận toàn bộ render pipeline HDR chạy ổn trong ngân sách.
- `Screen.width/height` và safe area là **snapshot tại thời điểm gọi**; nếu orientation/window đổi, cần đọc lại.
- Trên phiên bản Unity khác, một số API và hành vi dữ liệu có thể thay đổi. Hãy đối chiếu API của **phiên bản dự án thực tế** khi biên dịch, thay vì hardcode kết quả lấy từ một máy.

## 11. Ví dụ C#: bật hiệu ứng có fallback khi máy thiếu tính năng

Giả sử game có hai VFX Prefab: một hiệu ứng compute đắt hơn và một Particle System/mesh effect ít đòi hỏi hơn. Cả hai phải truyền đạt **cùng tín hiệu gameplay**.

### `OptionalVfxFeatureGate.cs`

```csharp
using UnityEngine;

public sealed class OptionalVfxFeatureGate : MonoBehaviour
{
    [SerializeField] private GameObject computeVfxRoot;
    [SerializeField] private GameObject fallbackVfxRoot;
    [SerializeField] private bool preferCompute = true;

    private void Awake()
    {
        bool canTryCompute =
            preferCompute && SystemInfo.supportsComputeShaders;

        if (computeVfxRoot != null)
            computeVfxRoot.SetActive(canTryCompute);

        if (fallbackVfxRoot != null)
            fallbackVfxRoot.SetActive(!canTryCompute);
    }
}
```

**Lưu ý:** `supportsComputeShaders` là một **gate tối thiểu**, không phải phép kiểm chứng kernel/variant. Script chỉ bật/ẩn các GameObject đã được **đóng gói sẵn** trong build; shader/material và các resource tương ứng phải được cấu hình độc lập. Với pipeline thực, chỉ chọn đường compute sau khi thêm validation shader/resource và kiểm thử trên thiết bị.

Một phiên bản chất lượng cao có thể hỗ trợ compute nhưng **đang GPU-bound**. Khi đó dùng fallback do chất lượng/performance policy chứ không phải do thiếu capability. **Capability gate và quality tier là hai quyết định khác nhau.**

### Không để fallback làm thay đổi quy tắc gameplay

Nếu VFX là vòng cảnh báo boss trước cú đánh, fallback **vẫn phải biểu thị bán kính, màu/độ tương phản và thời gian cảnh báo**. Một thiết bị không hỗ trợ compute không được chịu bất lợi vì thiếu telegraph quan trọng. Đo **visual correctness** song song với GPU frame time.

## 12. Ví dụ C#: chọn định dạng RenderTexture có kiểm tra

Một hệ camera phụ cần một RenderTexture tạm. Khi format HDR không hỗ trợ, tool nên thử LDR thay thế; nếu LDR cũng không hoạt động, **báo lỗi và vô hiệu hóa feature**, không dùng ngầm một texture invalid.

### `SafeRenderTargetOwner.cs`

```csharp
using UnityEngine;

public sealed class SafeRenderTargetOwner : MonoBehaviour
{
    [SerializeField] private Camera sourceCamera;
    [SerializeField, Min(64)] private int width = 512;
    [SerializeField, Min(64)] private int height = 512;
    [SerializeField] private bool preferHdr = true;

    private RenderTexture ownedTarget;

    private void OnEnable()
    {
        if (sourceCamera == null) return;

        int limit = SystemInfo.maxTextureSize;
        if (limit <= 0 || width > limit || height > limit)
        {
            Debug.LogWarning("Render target vượt kích thước hỗ trợ.", this);
            return;
        }

        RenderTextureFormat format =
            preferHdr &&
            SystemInfo.SupportsRenderTextureFormat(
                RenderTextureFormat.ARGBHalf)
                ? RenderTextureFormat.ARGBHalf
                : RenderTextureFormat.ARGB32;

        if (!SystemInfo.SupportsRenderTextureFormat(format))
        {
            Debug.LogWarning("Không có format RT dự phòng.", this);
            return;
        }

        ownedTarget = new RenderTexture(width, height, 0, format)
        {
            name = "RuntimeCameraTarget"
        };

        if (!ownedTarget.Create())
        {
            Destroy(ownedTarget);
            ownedTarget = null;
            Debug.LogWarning("Không tạo được RenderTexture.", this);
            return;
        }

        sourceCamera.targetTexture = ownedTarget;
    }

    private void OnDisable()
    {
        if (sourceCamera != null &&
            sourceCamera.targetTexture == ownedTarget)
            sourceCamera.targetTexture = null;

        if (ownedTarget != null)
        {
            ownedTarget.Release();
            Destroy(ownedTarget);
            ownedTarget = null;
        }
    }
}
```

**Điểm thiết kế:** Component này **sở hữu** RenderTexture runtime do nó tạo. Nó không Destroy một RenderTexture asset được gán từ Project. Khi Disable/unload Scene, nó gỡ camera binding rồi Release/Destroy resource. Phép thử còn phải xét việc **Camera bị controller khác thay `targetTexture`** giữa lúc chạy; trong một dự án thật, cần ownership coordinator nếu nhiều hệ dùng chung Camera.

**Không tạo RenderTexture mỗi `Update`** và không tự tăng resolution tới `maxTextureSize` chỉ vì thiết bị báo hỗ trợ. Kích thước tối đa là **giới hạn khả năng**, không phải **kích thước nên dùng**. Với camera minimap, 256–512 px có thể đủ dù GPU hỗ trợ texture 8192 px.

## 13. Chính sách chọn FPS/quality không được dựa chỉ vào RAM

Một quality policy thực dụng có:

1. **Mục tiêu khởi đầu bảo thủ** theo nhóm platform.
2. **Capability gates** đối với tính năng thiếu hỗ trợ.
3. **Quyết định chất lượng từ profiling**/device matrix; không suy chỉ từ GPU name hoặc processorCount.
4. **User override** cho người chơi muốn ưu tiên FPS hoặc hình ảnh.
5. **Fallback khi thermal/sustained performance giảm**, có hysteresis và không làm nhấp nháy chất lượng.

### `StartupQualityPolicy.cs`

```csharp
using System;
using UnityEngine;

public sealed class StartupQualityPolicy : MonoBehaviour
{
    [SerializeField, Range(15, 120)] private int mobileTargetFps = 30;
    [SerializeField, Range(15, 240)] private int desktopTargetFps = 60;
    [SerializeField] private string defaultMobileQuality = "MobileLow";

    private void Awake()
    {
        // Đây là default profile đầu game, không override
        // user preference đã được lưu theo logic sản phẩm.
        bool isMobilePlayer = Application.isMobilePlatform;

        if (isMobilePlayer)
        {
            int index = Array.IndexOf(
                QualitySettings.names, defaultMobileQuality);
            if (index >= 0)
                QualitySettings.SetQualityLevel(index, true);

            // Trên mobile, dùng targetFrameRate để yêu cầu FPS;
            // kết quả thật còn phụ thuộc refresh/OS/backend.
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = mobileTargetFps;
        }
        else if (QualitySettings.vSyncCount == 0)
        {
            // Desktop: khi VSync bật, targetFrameRate có thể
            // không điều khiển nhịp trình bày như mong đợi.
            Application.targetFrameRate = desktopTargetFps;
        }
    }
}
```

**Đây là chính sách demo**, không phải công thức tự chọn tier theo model máy. `Application.isMobilePlatform` không mô tả chính xác mọi trường hợp browser chạy trên điện thoại; WebGL phải có chính sách riêng nếu phát hành cho mobile browser. Tên quality `MobileLow` chỉ có tác dụng khi project đã tạo level tương ứng.

**Không liên tục gọi `QualitySettings.SetQualityLevel` khi frame vừa chậm một lần**: thay render scale, shadow/texture có thể gây hitch, tạo/release tài nguyên hoặc thay shader variant. Chính sách tự điều chỉnh cần xét thống kê P95/thermal qua cửa sổ dài, giới hạn tần suất thay đổi và ghi nhớ lựa chọn người dùng.

## 14. Quality fallback theo thứ tự ưu tiên

Một game hành động phải bảo toàn gameplay trước khi giảm chất lượng:

| Mức tác động | Có thể điều chỉnh | Cần giữ nguyên |
| --- | --- | --- |
| **Thứ yếu** | Bloom, ambient particles, distant decoration, hiệu ứng nền | Telegraph đòn đánh, mục tiêu/đối thủ, UI và âm thanh cốt lõi. |
| **Hình ảnh theo khoảng cách** | Shadow distance/cascades, LOD, texture mip, view distance phụ | Collision/gameplay geometry; không để người chơi nhìn xuyên vật cản quan trọng. |
| **Pixel workload** | URP render scale, dynamic resolution khi pipeline hỗ trợ | Text/HUD đủ rõ, target selection và tương phản. |
| **Tần suất update không trọng yếu** | Animation/VFX update rate, AI query cadence theo thiết kế | Quy tắc công bằng multiplayer và simulation tick authoritative. |
| **Mục tiêu FPS** | 60 → 30 nếu sản phẩm cho phép và 30 bền vững tốt hơn | Timing gameplay, Time.deltaTime/FixedUpdate logic, camera feel. |

### Khi nào giảm Render Scale?

Nếu Profiler cho GPU 22 ms trong mục tiêu 60 FPS, CPU 9 ms, giảm render scale có thể hữu ích nếu scene **pixel-bound**. Nếu GPU 8 ms nhưng CPU 24 ms do AI/Physics, giảm render scale có thể gần như không giúp frame pacing. Chọn fallback **sau khi xác định nút thắt**, không dựa vào cảm giác game đang chậm.

### Hysteresis và giới hạn đổi tier

Một thuật toán ở mức thiết kế:

```text
Giữ một cửa sổ mẫu nhiều giây:
  nếu P95 GPU/CPU vượt budget liên tục
     và chưa đổi quality gần đây:
       hạ một nấc chất lượng được phép
  nếu headroom ổn định lâu hơn đáng kể:
       cân nhắc nâng một nấc, nếu user cho phép
  không đổi tier giữa một animation/cảnh quan trọng nếu gây hitch
  không làm thay đổi state gameplay authoritative.
```

Không lấy P95 10 frame rồi ra quyết định: một lần GC hoặc Scene loading có thể đánh lừa thuật toán. Phải tách **đo gameplay ổn định** với **đo transition** và có chính sách riêng cho cả hai.

## 15. Build Settings, Graphics API và kiểm thử shader

### 15.1. Một project, nhiều cấu hình build

| Quyết định build | Rủi ro nếu giả định sai |
| --- | --- |
| Target platform/architecture | Plugin native hoặc scripting backend không tương thích; thiết bị không thể cài/chạy. |
| Graphics API và fallback order | Shader/resource chạy trên backend A nhưng lỗi trên backend B. |
| Quality level/platform quality | Bản Android vô tình dùng shadow/render scale của desktop. |
| Texture compression/import overrides | Asset có format không được hỗ trợ hoặc footprint quá lớn. |
| Shader stripping/variants | Material hồng hoặc một hiệu ứng không có variant khi chạy Player. |
| Managed stripping/linker/AOT | Code dùng reflection/generic/plugin chạy Editor nhưng lỗi ở Player. |
| Permissions/capabilities | Microphone/camera/storage/online services bị từ chối; app thiếu fallback. |
| Package/SDK version | API Input System, AR/XR, console hoặc nền tảng đổi hành vi theo phiên bản. |

Một shader dùng Built-in Render Pipeline không tự tương thích URP/HDRP. Khi chuyển pipeline hoặc thay Graphics API, **kiểm thử visual trên Player build**. Không coi một Scene nhìn đúng ở Game View Editor là xác nhận mọi thiết bị.

### 15.2. Platform-specific code phải có đường dự phòng

Unity dùng các ký hiệu biên dịch như `UNITY_ANDROID`, `UNITY_IOS`, `UNITY_STANDALONE`, `UNITY_WEBGL` theo môi trường phù hợp. Khi code gọi API riêng nền tảng, dùng điều kiện biên dịch để **không đưa namespace/API không tồn tại** vào các build khác.

```csharp
// Mẫu ý tưởng: không gọi native platform API sai target.
public static string GetPlatformGroup()
{
#if UNITY_ANDROID
    return "Android";
#elif UNITY_IOS
    return "iOS";
#elif UNITY_WEBGL
    return "WebGL";
#elif UNITY_STANDALONE
    return "Desktop";
#else
    return "Other";
#endif
}
```

Đoạn mã là **một phương thức minh họa**, đặt bên trong một class C# khi áp dụng thực tế. Macro giúp compiler tách đường code theo build, nhưng **không kiểm tra capability GPU trong cùng một platform**. Hai máy Android vẫn cần runtime checks.

## 16. Quy trình đo trên thiết bị đích

### 16.1. Chuẩn bị các Scene tải đại diện

| Mã | Kịch bản | Cần ghi |
| --- | --- | --- |
| **D0 — Boot/Menu** | Startup, audio init, shader warmup, UI đầu game | Launch time, memory baseline, permission/focus. |
| **D1 — Gameplay bình thường** | Camera di chuyển, 10–20 NPC, HUD | CPU/GPU P50/P95, GC, battery và input. |
| **D2 — Worst combat** | 40 NPC, VFX, lights/shadows, SFX cùng lúc | Frame spikes, GPU overdraw, main-thread work. |
| **D3 — UI/Inventory** | Mở menu dài, nhiều icon/text, portrait/landscape khi áp dụng | UI rebuild, input, Safe Area, text scaling. |
| **D4 — Transition** | Scene unload/load, Addressables streaming, save | Peak RAM, hitch duration, I/O/network. |
| **D5 — Sustained 20 phút** | D1/D2 lặp có kiểm soát | Thermal throttling, pin, RAM growth, frame pacing. |
| **D6 — Lifecycle** | Background/resume, cuộc gọi, đổi audio output, network switch | Khôi phục đúng state, không double-load/crash. |

**Không cộng** CPU/GPU time của D1 và D2, hoặc lấy trung bình D2 với D4 khi các kịch bản độc lập. Với workload thực tế có cả combat và menu, tạo **D7 combined** để đo đúng trường hợp đó.

### 16.2. Công cụ

- **Unity Profiler (Player):** CPU Timeline, Rendering, Memory, Physics, Audio khi liên quan. Development Build phục vụ điều tra nhưng có overhead.
- **Unity Memory Profiler:** chụp snapshot để phân tích retained assets/instances, đối chiếu trước/sau load; snapshot có chi phí và có thể làm peak RAM tăng.
- **Frame Debugger:** hiểu pass, material/shader variant, draw order; không dùng FPS khi đang step để làm benchmark.
- **GPU tools nền tảng:** Android GPU Inspector, Xcode GPU tools, RenderDoc hoặc công cụ tương đương **khi graphics API/thiết bị hỗ trợ**.
- **OS diagnostics:** Android Studio/ADB, Xcode Instruments, Windows Performance Monitor hoặc công cụ phù hợp để đo process footprint, thermal, CPU/GPU utilization.
- **Release/near-release build:** xác nhận trải nghiệm sau khi đã tìm lỗi bằng Development Build.

### 16.3. Bốn điều kiện để một A/B công bằng

1. **Cùng thiết bị và build** hoặc chỉ thay đúng yếu tố đang kiểm nghiệm; ghi Unity, OS, Graphics API, quality preset.
2. **Cùng Scene/seed/camera path/số NPC**, cách nhập liệu và thời điểm chạy.
3. **Cùng trạng thái nhiệt/nguồn điện** hoặc ghi rõ sự khác biệt để không quy kết nhầm.
4. **Cùng nguồn số liệu**: không so FPS Editor với GPU P95 từ Player rồi tuyên bố tối ưu thành công.

## 17. Ma trận QA theo khả năng và nền tảng

| Ca | Thiết bị hoặc điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| P01 | Android tier L, cold start | Vào game được, chọn profile an toàn, RAM/launch trong ngân sách. |
| P02 | Android tier M, Vulkan và backend dự phòng nếu project hỗ trợ | Shader/texture/RenderTexture đúng, không lỗi driver/variant. |
| P03 | iOS/iPadOS model thấp nhất trong scope | Metal shader chạy, permission/lifecycle và peak memory đạt. |
| P04 | Windows PC GPU tích hợp | Feature fallback và FPS mục tiêu hợp lý, không phụ thuộc GPU rời. |
| P05 | Windows PC GPU rời và màn hình 120 Hz | Có thể chọn FPS phù hợp, không nhầm refresh với throughput. |
| P06 | macOS hoặc Linux desktop trong scope | API/shader/plugins tương thích, window resize và input đúng. |
| P07 | WebGL trên browser được hỗ trợ | Tải asset thành công; audio user gesture, memory/storage và tab focus xử lý đúng. |
| P08 | Android/iOS chuyển portrait/landscape khi sản phẩm cho phép | `Screen.safeArea`/UI cập nhật, nút không bị che. |
| P09 | Máy không hỗ trợ compute feature | Đường fallback chạy đúng và giữ telegraph gameplay. |
| P10 | RenderTexture HDR không hỗ trợ/không tạo được | Chọn LDR hoặc vô hiệu tính năng an toàn, không render hồng/đen ngoài ý muốn. |
| P11 | Chất lượng thấp, 40 NPC và VFX đông | P95/frame pacing đạt hoặc giải thích được điều kiện FAIL. |
| P12 | Chạy liên tục 20 phút trên mobile | Không tụt FPS nghiêm trọng do nhiệt ngoài ngân sách, không leak memory. |
| P13 | Tải Scene/Addressables khi gần giới hạn RAM | Không OOM, peak memory/transition time trong budget. |
| P14 | App background/resume hoặc bị OS reclaim | State khôi phục đúng, audio/focus/network không nhân đôi. |
| P15 | Gamepad cắm/rút trên Android/PC | Rebind input thích hợp, không còn tham chiếu device cũ. |
| P16 | Touchscreen PC hoặc tablet gắn chuột | UI và Input System xử lý theo thiết bị thực, không chỉ tên OS. |
| P17 | Microphone/camera permission bị từ chối | Có fallback, không crash hoặc thu thập dữ liệu trái phép. |
| P18 | Release Player build sau khi profile | Shader, memory, FPS và chức năng vẫn phù hợp bản phát hành. |

Một case chưa được chạy vì thiếu thiết bị/SDK phải ghi **N/A kèm lý do**, không ghi PASS. Với console/XR, bổ sung test/certification đặc thù nhà sản xuất hoặc headset; không áp nguyên xi bộ test mobile.

## 18. Bài tập: chọn cấu hình cho ba thiết bị của một game Unity 3D

**Bối cảnh:** game hành động Unity dùng URP, 30 NPC, Particle System, một Camera gameplay, mini-map RenderTexture, âm thanh và HUD. Dự án muốn hỗ trợ ba nhóm thiết bị:

| Thiết bị giả định | CPU main-thread work (D2) | GPU work (D2) | RAM tiến trình peak D4 | Runtime feature |
| --- | ---: | ---: | ---: | --- |
| **A — Mobile phổ thông** | 19 ms | 28 ms | 670 MiB | Compute không hỗ trợ, chỉ có render target LDR. |
| **B — Mobile trung bình** | 12 ms | 21 ms | 840 MiB | Compute/HDR có hỗ trợ, GPU throttles sau 15 phút. |
| **C — Desktop** | 8 ms | 10 ms | 1.400 MiB | Compute/HDR/instancing có hỗ trợ, có màn hình 120 Hz. |

Tất cả là **số liệu giả định để làm bài**, không phải benchmark của Unity hay giới hạn RAM của Android/iOS/Windows. Thông số “compute hỗ trợ” chỉ là capability; chưa nói gì về độ nhanh hoặc đúng của kernel. Giả sử mục tiêu sản phẩm ban đầu là **A: 30 FPS**, **B: 60 FPS**, **C: 60 FPS với tùy chọn 120 khi đủ điều kiện**.

### Yêu cầu

1. Tính ngân sách frame cho 30, 60 và 120 FPS. Đối chiếu CPU/GPU work từng thiết bị với mục tiêu; **không cộng** chúng thành tổng frame time.
2. Với A, đề xuất cấu hình fallback VFX và RenderTexture; giải thích vì sao không thể dùng compute/HDR chỉ bằng cách bật Quality.
3. Với B, vì sao `supportsComputeShaders = true` không đủ để mặc định bật hiệu ứng compute nặng? Thiết kế một bài sustained test 20 phút.
4. Với C, màn hình 120 Hz có đủ chứng minh game đạt 120 FPS không? Tính ngân sách 120 FPS và so GPU work 10 ms.
5. Nếu mini-map dùng RGBA8 RenderTexture 1280 × 720, tính payload màu cơ sở MiB; nếu chuyển sang 1920 × 1080 thì tăng bao nhiêu lần?
6. Chọn ít nhất bốn trường `SystemInfo`/`Screen` cần đưa vào log QA và phân biệt trường nào chỉ là khả năng hoặc thông số tham khảo.
7. Đề xuất một **quality device matrix** gồm feature gates, quality tier, FPS target và fallback, không quyết định chỉ bằng số RAM.
8. Thiết kế sáu ca regression bao phủ Scene load/OS pause/permission denial/Graphics API/fallback/thermal và mô tả cách thu bằng chứng PASS/FAIL.

### Tự đối chiếu

- `1000/30 ≈ 33,33 ms`; `1000/60 ≈ 16,67 ms`; `1000/120 ≈ 8,33 ms`.
- A có CPU 19 ms, GPU 28 ms: xét riêng CPU/GPU work thì cả hai **dưới 33,33 ms**; vẫn cần frame interval/P95, nhiệt và peak RAM để kết luận đạt 30 FPS. Không suy chắc sẽ đạt chỉ từ hai số này.
- B có CPU 12 ms nhưng GPU 21 ms **vượt 16,67 ms khoảng 4,33 ms**: ưu tiên điều tra GPU-bound, thử giảm shadow/post/render scale trước khi làm compute VFX đắt hơn.
- C có GPU 10 ms > 8,33 ms, nên tại workload hiện tại khó đạt **120 FPS bền vững** dù màn hình là 120 Hz. 60 FPS có nhiều headroom hơn, nhưng còn frame pacing và những hệ thống khác.
- RGBA8 1280 × 720 có `3.686.400 byte ≈ 3,52 MiB`, 1920 × 1080 có `8.294.400 byte ≈ 7,91 MiB`; tải pixel và payload tăng **2,25 lần**, chưa kể depth/MSAA/các tài nguyên khác.
- Feature gates chọn **đường kỹ thuật có hỗ trợ**; quality tier chọn **mức phù hợp với hiệu năng**; policy nền tảng quyết định quyền, vòng đời và build. Cả ba phải được QA độc lập.

## 19. Những kết luận sai thường gặp

| Hiểu nhầm | Sửa cách nghĩ |
| --- | --- |
| “GPU hỗ trợ compute nên game chạy VFX compute mượt.” | Capability chỉ là điều kiện cần; còn shader variant, GPU workload, driver và thermal. |
| “SystemInfo báo 8 GB RAM, game dùng 6 GB chắc ổn.” | RAM khả dụng thấp hơn tổng; OS/driver/các app khác dùng chung và có ngưỡng kill riêng. |
| “Màn hình 120 Hz = game 120 FPS.” | Refresh capability khác throughput/frame pacing. |
| “Vulkan luôn nhanh hơn OpenGL ES.” | Backend tốt hơn tùy GPU/driver/scene; so trên device matrix, không tuyên bố tuyệt đối. |
| “Chỉ cần một chất lượng High cho mọi thiết bị cùng OS.” | Cùng Android/Windows có phần cứng rất khác; cần quality tiers. |
| “Giảm render scale sẽ chữa mọi khung hình chậm.” | Nó chủ yếu giảm pixel workload; CPU-bound cần giải pháp khác. |
| “Memory Profiler hiển thị cao tức là leak.” | Phân biệt live assets, cache, reserved allocator, peak khi load và OS footprint. |
| “Device model nổi tiếng là đủ thay benchmark.” | Driver/OS/graphics API/thermal và cảnh gameplay đều ảnh hưởng. |
| “Code chạy trên Editor thì chắc Player build cũng chạy.” | Shader stripping, backend, permissions, AOT và lifecycle khác. |
| “Có touch nghĩa là chỉ dùng touch.” | Device hỗn hợp; Input System cần quản lý thiết bị hiện đang có. |
| “Quality fallback được phép bỏ tín hiệu combat.” | Mức thấp vẫn phải giữ khả năng chơi và tính công bằng. |

## 20. Checklist quyết định phạm vi nền tảng

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Đã xác định minimum/target device chưa? | Có ma trận model/OS/GPU/API, RAM và form factor. |
| Có tách hardware support và measured performance không? | Feature gates khác quality tiers, không suy FPS từ `SystemInfo`. |
| CPU/GPU/memory budgets có số liệu trên Player build không? | P50/P95, peak RAM, frame pacing và sustained test. |
| Các shader/texture formats có fallback chưa? | Player build không hỏng shader/render target khi feature thiếu. |
| Có hỗ trợ màn hình và input đa dạng không? | Safe Area, orientation, window resize, controller/touch/keyboard. |
| Có xử lý pause/background/permission/network không? | Resume đúng state, không crash, user choice được tôn trọng. |
| Device quality policy có tránh đổi cấu hình liên tục không? | Có hysteresis, user override và visual correctness QA. |
| Bản build đã được kiểm thử trên từng Graphics API dự định chưa? | Không dựa vào Editor hay tên platform để kết luận. |
| Có phân biệt Release đo sản phẩm với Development Profile không? | Trace dùng để chẩn đoán, build tương đương phát hành để xác nhận. |
| Những trường hợp chưa kiểm tra có được ghi N/A không? | Không suy PASS khi thiếu thiết bị, SDK hoặc permission test. |

**Ghi nhớ:** phát hành game Unity đa nền tảng không phải chỉ đổi Build Target. Hãy xác minh **khả năng phần cứng**, **đường graphics/API và chính sách nền tảng**, rồi **đo hiệu năng bền vững** trên những thiết bị thật thuộc phạm vi hỗ trợ. Một tính năng chỉ nên bật khi vừa có hỗ trợ, vừa đạt ngân sách và có phương án dự phòng không làm sai gameplay. Đó là nền tảng để tổ chức Scene/Prefab, hình ảnh, âm thanh, tài nguyên và input thành một sản phẩm ổn định trên từng thiết bị đích.
