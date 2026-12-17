# Kiểm tra hình ảnh cùng hiệu năng trên phần cứng đại diện

Một game Unity có thể đạt 60 FPS trên máy phát triển nhưng bị nhòe chữ, sai màu, bóng rung hoặc giảm tốc độ rõ rệt sau khi chơi một lúc trên điện thoại tầm trung. Ngược lại, tắt mọi hiệu ứng để tăng FPS có thể làm đòn đánh của boss khó đọc hoặc khiến môi trường mất chiều sâu. Vì vậy, **một tối ưu GPU chỉ đạt khi hình ảnh vẫn đúng và tốc độ ổn định trên phần cứng mà người chơi thực sự sử dụng**.

Bài thuộc chương **Tối ưu GPU** của module GAME_UNITY. Chúng ta xây dựng ma trận thiết bị đại diện, xác định chuẩn kiểm tra hình ảnh, đo frame time cùng CPU/GPU trên Player build, kiểm thử tác động của nhiệt và trình điều khiển, rồi lập báo cáo PASS/FAIL có thể tái hiện. Các khái niệm áp dụng cho game 2D/3D với scene, GameObject, prefab, shader, material, SpriteRenderer/MeshRenderer, VFX, camera và UI. Tên công cụ hoặc counter có thể thay đổi theo phiên bản Unity, render pipeline và nền tảng.

## 1. Chọn phần cứng đại diện theo rủi ro

**Đại diện** không có nghĩa là chọn ba máy đắt nhất. Thiết bị được lựa chọn để phát hiện những **khác biệt có thể làm game thay đổi hình hoặc hiệu năng**:

- **Kiến trúc GPU, driver và API đồ họa:** ví dụ Vulkan/OpenGLES trên Android, Metal trên iOS hoặc Direct3D trên Windows khi dự án hỗ trợ; cách xử lý shader, depth, blending và render targets có thể khác.
- **Công suất CPU và bộ nhớ:** nhiều draw calls, GC, physics hoặc streaming có thể giới hạn frame ngay cả khi GPU mạnh.
- **Độ phân giải, tỉ lệ khung hình và refresh rate:** ảnh hưởng fragment cost, UI safe area, AA, render scale và frame pacing.
- **Bộ nhớ đồ họa và bandwidth:** texture, mipmap, render target và tải asset; dung lượng bộ nhớ không đồng nghĩa băng thông.
- **Tính năng hiển thị:** color space, HDR nếu có, gamma/tonemapping, độ sáng, định dạng texture và shader precision.
- **Nhiệt và năng lượng:** thiết bị mobile có thể chạy mượt ở phút đầu, sau đó hạ xung và xuất hiện các frame chậm.

Ví dụ ma trận cho game mobile:

| Tier | Thiết bị đại diện | Mục tiêu ban đầu | Rủi ro cần bao phủ |
| --- | --- | --- | --- |
| Low | Một máy thấp nhất dự kiến hỗ trợ | 30 FPS ở preset Low nếu sản phẩm quy định | RAM, texture, shader fallback, readability của UI |
| Mid | Máy phổ biến có GPU/OS khác Low | 60 FPS ở preset Medium nếu sản phẩm quy định | Combat VFX, overdraw, thermal throttling |
| High | GPU mạnh và màn hình độ phân giải cao | 60 FPS hoặc mức cao hơn theo thiết kế | High quality, shadow/post, frame pacing |
| Cross-API | Cùng tier nhưng GPU/graphics API khác | Theo tier tương ứng | Shader variant, alpha, depth, driver |
| Desktop/handheld | iGPU hoặc GPU phổ biến nếu có phát hành | Theo cấu hình công bố | Window resize, tỉ lệ màn hình, dGPU/iGPU |

Không cần một máy cho mỗi tổ hợp có thể có. Hãy ưu tiên **nhóm rủi ro thực sự**: hai thiết bị cùng GPU/driver chưa chắc hữu ích bằng hai thiết bị khác kiến trúc ở cùng phân khúc.

### 1.1. Ghi danh tính cấu hình đo

Một bản ghi tối thiểu nên gồm: mã thiết bị, OS/driver, GPU, phiên bản Unity và pipeline (Built-in/URP/HDRP), graphics API, backend Mono/IL2CPP, mã build, quality tier, resolution, render scale, dynamic resolution có bật không, VSync/targetFrameRate, thời gian warm-up, trạng thái sạc và thời gian chạy.

**Không chỉ ghi tên preset.** Preset Medium có thể được hệ thống thay đổi do adaptive quality; nếu không ghi **render scale thực tế**, việc so FPS giữa hai phiên bản sẽ sai lệch. Các giá trị GPU memory hoặc độ phân giải do API cung cấp cũng có thể là số ước lượng hoặc kích thước màn hình đầu ra, không phải độ phân giải nội bộ đang render.

## 2. Xác định hai điều kiện PASS độc lập

Một phép thử cần đồng thời đáp ứng:

**Hình ảnh đúng:** UI đọc được, vị trí nút hợp lệ, màu sắc và material đúng, shadow không nhấp nháy bất thường, không có shader thiếu, telegraph của boss không bị VFX che, vật thể/đạn không biến mất vì culling và texture không bị nhòe ngoài chính sách chất lượng.

**Hiệu năng đúng:** p50/p95 frame time, spike, bộ nhớ và hành vi khi máy nóng đạt ngân sách của **tier đang thử**. Ví dụ:

```text
30 FPS  -> 1000 / 30 = 33,33 ms/frame
60 FPS  -> 1000 / 60 = 16,67 ms/frame
90 FPS  -> 1000 / 90 = 11,11 ms/frame
```

Tại mục tiêu 60 FPS, p50 = 14 ms nhưng p95 = 22 ms nghĩa là frame thông thường nhanh, song phần đuôi phân bố vẫn chậm. **Không kết luận ổn định chỉ dựa vào FPS trung bình.** Ngược lại, một thiết bị Low có p95 = 31 ms có thể đạt mục tiêu 30 FPS nếu chất lượng hình cũng đạt và không có giới hạn khác.

CPU và GPU làm việc **chồng lấp theo pipeline**; không cộng thẳng CPU time và GPU time để suy frame time. VSync, present, queue, frame cap và việc chờ nhau có thể khiến số đo không khớp phép cộng đơn giản.

| Kết quả | Ý nghĩa |
| --- | --- |
| PASS | Đạt cả tiêu chí hình và hiệu năng cho scenario/tier đã nêu |
| FAIL_VISUAL | FPS tốt nhưng hình ảnh sai hoặc mất khả năng đọc gameplay |
| FAIL_PERFORMANCE | Hình đúng nhưng frame time, thermal hoặc memory vượt ngưỡng |
| INCONCLUSIVE | Thiếu dữ liệu, capture nhiễu hoặc cấu hình thử không so sánh được |
| REGRESSION | Phiên bản mới tệ hơn baseline ở một tiêu chí đã cố định |

Những trạng thái này thuộc **kịch bản đã đo**, không tự động chứng nhận toàn bộ game sẵn sàng phát hành.

## 3. Bộ kịch bản kiểm tra hình ảnh

Dùng camera và trạng thái được xác định trước, thay vì để tester đi ngẫu nhiên rồi so hai ảnh không cùng góc:

1. **Cảnh ngoài trời sáng:** kiểm tra ánh sáng, shadow cascades, LOD, foliage, texture và saturation.
2. **Cảnh tối:** kiểm tra banding, shadow acne, bias, depth precision, emissive và visibility.
3. **Combat nhiều VFX:** kiểm tra particle trong suốt, hit flashes, hiệu ứng camera và khả năng nhìn rõ đối thủ.
4. **UI phức tạp:** health bar, inventory, dialogue, pause menu ở nhiều aspect ratios và safe areas.
5. **Camera chuyển động:** phát hiện aliasing, ghosting, LOD popping, flicker và texture streaming.
6. **Chuyển scene/tải tài nguyên:** xác nhận không thiếu shader variant, material, sprite atlas hoặc mipmap sau load/unload.

Ghi **scene name, camera anchor, vị trí/rotation, trạng thái gameplay, seed ngẫu nhiên, cấu hình ánh sáng và animation time** nếu cần so ảnh. Với hiệu ứng nhiều ngẫu nhiên, có thể cố định seed hoặc dùng test scene chuyên dụng.

### 3.1. Danh sách những lỗi dễ bỏ sót trên GPU khác

| Nhóm | Biểu hiện | Tầng cần kiểm tra |
| --- | --- | --- |
| Shader | Bề mặt hồng hoặc mất hiệu ứng | Package/variant stripping, shader keywords, API support |
| Ánh sáng | Màu khác, tối bất thường | Color space, HDR, exposure, tonemapping |
| Shadow/depth | Bóng giật, acne, vật xuyên nhau | Camera near/far, shadow bias, depth format/precision |
| Texture | Block artifacts, viền alpha, mờ | Nén theo nền tảng, mipmaps, filter, streaming |
| Transparent sprites/VFX | Sai thứ tự lớp hoặc che nhân vật | Sorting, blending, premultiplied alpha, overdraw |
| Anti-aliasing | Răng cưa, smear hoặc ghosting | MSAA/FXAA/TAA/upscaler nếu pipeline hỗ trợ |
| UI/text | Chữ nhỏ, nhòe, nút ngoài vùng bấm | Canvas/UI Toolkit scale, safe area, render scale |
| Pixel art 2D | Pixel rung, atlas bleed | PPU, Point filter, Pixel Perfect Camera nếu dùng |
| LOD/culling | NPC biến mất sớm, pop rõ | Culling distance, occlusion, LOD threshold |
| Thời gian | Lỗi chỉ xuất hiện sau 10 phút | Thermal/adaptive resolution, streaming, memory pressure |

**Một lỗi chỉ xuất hiện trong chuyển động vẫn là lỗi hình ảnh.** Screenshot tĩnh không chứng minh texture streaming hoặc TAA hoạt động đúng khi người chơi quay camera rất nhanh.

### 3.2. So ảnh tham chiếu có kỷ luật

Chụp ảnh trên thiết bị thật ở cùng góc camera, độ phân giải hoặc phương pháp chuẩn hóa và trạng thái logic. Đánh dấu các vùng có ý nghĩa gameplay: telegraph, HP, vật phẩm tương tác, nút điều khiển. Khi cần tự động hóa, có thể dùng ảnh chênh lệch/heatmap nhưng phải xác định ngưỡng và mask cho vùng animation/VFX biến thiên.

Hai GPU/API khác nhau có thể cho khác biệt rất nhỏ do precision, AA, dithering hoặc nén texture. **Yêu cầu pixel giống hệt 100% trên mọi thiết bị thường không thực tế.** Mục tiêu là hình đúng với chuẩn nghệ thuật và người chơi nhận đủ thông tin quan trọng.

**Chụp ảnh/video và benchmark nên tách thành hai lượt.** `ScreenCapture.CaptureScreenshot`, readback hoặc quay màn hình có thể ảnh hưởng render thread, bộ nhớ và frame time; không so kết quả capture với lần chạy không capture như thể cùng điều kiện.

## 4. Quy trình đo trong Player build

1. Build đúng platform, graphics API, architecture và renderer/pipeline dự kiến. Dùng **Development Build** để điều tra; xác minh lại bản Release theo quy trình thiết bị.
2. Kết nối Unity Profiler nếu nền tảng hỗ trợ. Mở **CPU Usage**, **Rendering**, **GPU Usage** và **Memory** khi cần; không bật mọi công cụ nặng mặc định.
3. **Warm-up có ghi rõ:** chạy đến khi shader, asset, scene và VFX ban đầu ổn định. Dành một bài đo riêng cho load/spawn spikes thay vì loại chúng khỏi kế hoạch test.
4. Lấy mẫu một khoảng đủ dài, ví dụ **30–60 giây** gameplay lặp lại. Thu p50/p95, spikes và số frame vượt budget; ghi mức quality và render scale.
5. Với game mobile, chạy thêm **long-session 10–20 phút** để phát hiện thermal throttling, áp lực RAM và dynamic resolution điều chỉnh theo nhiệt.
6. Đối chiếu **CPU làm việc** với **CPU chờ GPU/Present/VSync** trên Timeline. GPU Usage không khả dụng phải được ghi là **missing data**, không phải GPU time = 0.
7. Dùng **Frame Debugger** để hiểu thứ tự pass/draw/material và lý do batches tách; nếu cần thông tin shader/overdraw/bandwidth sâu, dùng GPU profiler/capture của nền tảng tương thích.
8. Thay **một yếu tố**, đo lại trên cùng thiết bị/camera/trạng thái/điều kiện gần nhất, rồi chạy lại bộ test hình ảnh.

| Dấu hiệu | Bước phân tích hợp lý |
| --- | --- |
| CPU render thread bận, nhiều SetPass | Rendering + Frame Debugger, xem material/variants, SRP Batcher/instancing |
| GPU time cao, giảm render scale là nhanh rõ | Xem fragment/fill rate, shader, texture samples, render targets |
| Scene cây lá chậm dù triangles thấp | Xem alpha clipping, transparent overdraw, shadow passes |
| Điện thoại nhanh đầu trận nhưng chậm về cuối | Log p95 theo từng khoảng, nhiệt, tần số/quality adaptive |
| Bản build thiếu shader nhưng Editor vẫn đúng | Kiểm tra variant stripping, graphics API, shader features trong Player |
| Chuyển scene rồi RAM tăng không hạ | Memory Profiler, tham chiếu asset, release handle và cache hợp lệ |

**Frame Debugger không phải GPU timer.** Nó chủ yếu cho biết **đang vẽ gì và theo thứ tự nào**. SRP Batcher có thể giảm CPU render submission mà không làm giảm số draw calls. Số batches ít hơn không bảo đảm GPU nhanh hơn nếu shader/overdraw/bandwidth đang nghẽn.

## 5. Ví dụ C#: lấy mẫu frame time không phụ thuộc Editor

Để chuẩn hóa báo cáo, có thể đặt một `MonoBehaviour` lên GameObject trong **scene test riêng**. Script thu frame time sau một số frame warm-up và log **một lần** ở cuối; không tạo chuỗi log trong mỗi `Update`. Đây là phép đo **khoảng thời gian frame**, không tách được CPU/GPU time; dùng thêm Profiler hoặc FrameTimingManager/công cụ nền tảng theo phiên bản.

```csharp
using System;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class RepresentativeFrameSampler : MonoBehaviour
{
    [SerializeField, Min(0)] private int warmupFrames = 300;
    [SerializeField, Min(60)] private int sampleFrames = 1200;
    [SerializeField, Min(1f)] private float budgetMs = 16.67f;

    private float[] values;
    private int observed;
    private int count;
    private int overBudget;
    private float sum;
    private float worst;

    private void OnEnable()
    {
        values = new float[Mathf.Max(60, sampleFrames)];
        observed = 0;
        count = 0;
        overBudget = 0;
        sum = 0f;
        worst = 0f;
    }

    private void Update()
    {
        if (values == null || count >= values.Length)
            return;

        observed++;
        if (observed <= warmupFrames)
            return;

        float ms = Time.unscaledDeltaTime * 1000f;
        if (ms <= 0f) return;

        values[count++] = ms;
        sum += ms;
        worst = Mathf.Max(worst, ms);
        if (ms > budgetMs) overBudget++;

        if (count == values.Length)
            Finish();
    }

    private void Finish()
    {
        // Sắp xếp/log sau khoảng đo, tránh phát sinh chi phí
        // mỗi frame trong cửa sổ đang quan sát.
        Array.Sort(values, 0, count);

        int i50 = Mathf.Clamp(
            Mathf.CeilToInt(count * 0.50f) - 1, 0, count - 1);
        int i95 = Mathf.Clamp(
            Mathf.CeilToInt(count * 0.95f) - 1, 0, count - 1);

        Debug.LogFormat(
            this,
            "Scene={0}, GPU={1}, API={2}, Res={3}x{4}, " +
            "Quality={5}, VSync={6}, TargetFPS={7}, " +
            "Frames={8}, Mean={9:F2} ms, p50={10:F2} ms, " +
            "p95={11:F2} ms, Worst={12:F2} ms, " +
            "OverBudget={13:F1}%",
            SceneManager.GetActiveScene().name,
            SystemInfo.graphicsDeviceName,
            SystemInfo.graphicsDeviceType,
            Screen.width, Screen.height,
            QualitySettings.GetQualityLevel(),
            QualitySettings.vSyncCount,
            Application.targetFrameRate,
            count, sum / count,
            values[i50], values[i95], worst,
            100f * overBudget / count);
    }
}
```

**Cấu hình:** `budgetMs = 16.67` cho mục tiêu 60 FPS hoặc `33.33` cho 30 FPS. `warmupFrames = 300`, `sampleFrames = 1200` cho khoảng lấy mẫu gần 20 giây khi chạy quanh 60 FPS; **thời gian thực dài hơn nếu FPS thấp**. Nếu cần đo đúng số giây, thay điều kiện kết thúc bằng thời gian unscaled đã trôi qua.

**Giới hạn của script:**

- `Time.unscaledDeltaTime` bao gồm tác động pacing/VSync/hệ thống nhưng không phải thời gian GPU độc lập; không kết luận bottleneck chỉ từ script.
- Mẫu không đo **frame load/khởi tạo** đã nằm trong warm-up. Hãy có bài test load riêng.
- `Screen.width`/`Screen.height` không cho biết đầy đủ độ phân giải nội bộ nếu dynamic resolution hoặc render scale đang hoạt động.
- Thu mẫu theo số frame thay vì cùng độ dài thời gian có thể tạo khác biệt ở máy chậm; cần ghi lại thời gian thực và cân nhắc phương pháp sample đồng nhất.
- Script không đo nhiệt, năng lượng, memory/VRAM, GPU passes; phải ghép với profiler/counter phù hợp.
- Việc log/sắp xếp chỉ xảy ra cuối khoảng đo; cấu trúc không cấp phát list/string mỗi frame. Khi dùng lại component, `OnEnable` sẽ reset phép thử.

Trong bản phát hành, có thể tắt hoặc loại công cụ chẩn đoán theo cấu hình project. **Không đưa thông số thiết bị có thể nhận dạng người dùng vào log telemetry ngoài chính sách bảo mật**; trong bài test nội bộ nên dùng mã máy và cấu hình kỹ thuật cần thiết.

## 6. Thử tối ưu mà không làm hỏng hình ảnh

Cần thay **một nhóm cấu hình** mỗi lần. Mỗi thay đổi phải có hai câu hỏi: số liệu nào dự kiến tốt lên và tín hiệu hình ảnh nào có thể giảm?

| Thay đổi | Kỳ vọng hiệu năng | Kiểm tra hình ảnh |
| --- | --- | --- |
| Giảm render scale/dynamic resolution | Giảm fragment work và một phần traffic render target | UI/chữ, răng cưa, texture cạnh, mục tiêu nhỏ |
| Giảm shadow distance/cascade | Giảm shadow passes/cost | Boss, địa hình và bóng cần thiết có bị sai? |
| Đổi texture compression/mipmap | Giảm memory/cache pressure | Alpha fringe, block artifacts, chi tiết ở xa |
| Bật SRP Batcher/gộp material hợp lệ | Giảm CPU render submission | Shader properties và material vẫn đúng |
| GPU Instancing | Có thể giảm submission của nhiều object cùng mesh/material | Màu riêng và bóng đổ có đúng? |
| LOD hoặc occlusion culling | Giảm geometry/pass công việc | Không popping hoặc ẩn nhầm NPC |
| Giảm transparent particles | Giảm overdraw, fragment/blending | Hit feedback còn rõ, không che telegraph |
| Giảm HDR/MSAA/post-process | Giảm pass, shader hoặc bandwidth theo pipeline | Màu, banding, AA, glow và độ đọc giao diện |
| Giảm reflection/camera update | Giảm số render passes | Reflection/minimap có trễ khó chấp nhận? |

Một sai lầm thường gặp là nhìn **số triangles** rồi cắt mesh khi giới hạn chính nằm ở **fragment shader**. Trên GPU mobile, fullscreen bloom hoặc particle trong suốt phủ nhiều pixel có thể rất tốn dù chỉ vài quad. Ngược lại, nhiều object có material riêng làm CPU tạo lệnh vẽ nặng dù GPU tương đối rảnh.

### 6.1. Một phép tính kiểm tra render scale

Giả sử một render target `RGBA8` dùng 4 byte/pixel, bỏ qua padding, mipmap, depth, MSAA và mọi cơ chế nén:

```text
1920 × 1080 = 2.073.600 pixel
2.073.600 × 4 = 8.294.400 byte ≈ 7,91 MiB

1600 × 900 = 1.440.000 pixel
1.440.000 × 4 = 5.760.000 byte ≈ 5,49 MiB

Mức giảm pixel: (2.073.600 - 1.440.000) / 2.073.600
               ≈ 30,6%
```

Đây là **dung lượng logic một target**; **không phải bandwidth thực đo**. Cache, tile-based renderers, compression, read/write load-store, texture sampling, shader và các pass khác làm traffic bộ nhớ khác xa phép tính. GPU frame time cũng không buộc giảm đúng 30,6% vì phần CPU/vertex/fixed overhead không thay đổi cùng resolution.

## 7. Đọc số liệu trên ba thiết bị đại diện

Số liệu sau là **giả định để học**, không phải benchmark thực tế. Game `HarborRunner` có 40 NPC và sáu lớp khói transparent ở scene `Harbor`, cùng camera và đường di chuyển cố định trong 30 giây sau warm-up.

| Thiết bị | Cấu hình | Mục tiêu | p50 | p95 | GPU time frame đại diện | Visual |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Low-01 | 720p Low | 30 FPS | 27 ms | 35 ms | 26 ms | Bóng nhân vật flicker |
| Mid-02 | 1080p Medium | 60 FPS | 15 ms | 23 ms | 18 ms | Khói che đòn đánh boss |
| High-03 | 1440p High | 60 FPS | 10 ms | 14 ms | 11 ms | Đạt checklist đã kiểm tra |

Kết luận:

- **Low-01:** p95 35 ms vượt budget 33,33 ms; bóng flicker cần kiểm tra shader/depth/shadow → **FAIL_PERFORMANCE + FAIL_VISUAL**.
- **Mid-02:** p50 dưới 16,67 ms nhưng p95 23 ms vượt mục tiêu; khói làm mất tín hiệu gameplay → **FAIL cả hai**.
- **High-03:** p95 dưới 16,67 ms và visual đạt ở kịch bản này → **PASS kịch bản**, chưa chứng minh mọi scene và long-session.
- Cột **GPU time frame đại diện không phải GPU p95**. Không lấy p95 frame trừ GPU time để tính “CPU còn lại”.

### 7.1. Thí nghiệm cho Mid-02

Giữ nguyên material, số NPC, camera, resolution và điều kiện máy; chỉ giảm số lớp khói từ **sáu xuống hai**.

Số liệu giả định mới: `p50 = 13 ms`, `p95 = 16 ms`, `GPU time = 13 ms`, telegraph không còn bị che.

- p95 giảm `(23 - 16) / 23 ≈ 30,4%`.
- GPU time frame đại diện giảm `(18 - 13) / 18 ≈ 27,8%`.
- Hình gameplay **cải thiện** vì người chơi nhìn rõ đòn đánh.

Kết quả ủng hộ giả thuyết overdraw/transparent VFX là nguồn chi phí đáng kể. Tuy nhiên, chưa tách chính xác shader arithmetic và bandwidth; muốn biết sâu hơn cần GPU capture có counter phù hợp. Quan trọng hơn, kết quả **chỉ chứng minh kịch bản đó**, chưa bảo đảm khi camera quay, nổ nhiều VFX hoặc sau 15 phút máy nóng.

### 7.2. Stress và thermal test

Trong mỗi tier quan trọng, hãy chạy:

- **Cold start/first-run:** khởi động mới, scene đầu, shader/texture loading.
- **Steady-state:** combat lặp lại sau warm-up, so p50/p95.
- **Peak load:** nhiều NPC, physics, UI, VFX và âm thanh cùng xuất hiện.
- **Long-session:** chạy đủ dài để GPU/CPU nóng, theo dõi p95 theo từng đoạn, render scale và memory.
- **Suspend/resume và scene reload:** kiểm tra shader/material/texture không biến mất, memory không tăng không kiểm soát.
- **Thay orientation/window size** nếu game hỗ trợ: kiểm tra UI và đồ họa vẫn đúng.

**Đừng so máy nguội của bản mới với máy nóng của bản cũ.** Ghi mức sạc, nhiệt và trạng thái nền; lặp nhiều lần trong giới hạn test để giảm nhiễu. Nếu dynamic resolution cứu FPS bằng cách hạ hình dưới ngưỡng thiết kế, đó có thể là **FAIL_VISUAL**, không phải PASS.

## 8. Báo cáo kiểm thử và tiêu chuẩn phát hành

Mẫu báo cáo có thể lặp lại:

```text
Build: Android-0.8.14 / Unity + URP version / Vulkan / IL2CPP
Device: Mid-02 / OS-GPU-driver lưu trong test inventory
Scenario: Harbor / CombatHeavy / CameraAnchor03
Quality: Medium, 1080p, render scale 1.0, 60 FPS target
Steady-state: p50 14,2 ms; p95 16,1 ms; worst 38 ms
GPU: 12,9 ms (frame đại diện, không phải GPU p95)
Visual: FAIL khi quay camera nhanh vì ghosting
Long-session 15 phút: chưa chạy
Kết luận: FAIL_VISUAL + INCONCLUSIVE long-session
Hành động: kiểm tra TAA/upscaler, đo lại chuyển động và nhiệt
```

Một báo cáo tốt ghi **build/device/scenario/camera/quality**, thời điểm lấy mẫu, số liệu và giới hạn. Đính kèm ảnh/video/reference **từ lượt test hình**, cùng Profiler capture/log **từ lượt đo hiệu năng**; không coi ảnh chụp đơn lẻ là bằng chứng đủ.

Các sai lầm cần tránh:

- Chỉ đo trong Editor Play Mode, không có Player trên GPU/driver thật.
- Quên shader variant stripping/texture compression khác nhau giữa Editor và build.
- Dùng FPS trung bình mà không xét frame pacing, p95 và spike lúc tải scene.
- Tuyên bố GPU rảnh vì module GPU Usage không hỗ trợ thiết bị đang dùng.
- So screenshot khác camera/exposure/render scale rồi kết luận màu sai.
- Gộp nhiều thay đổi material, shader, particle và resolution trong một phép thử.
- Chỉ xem draw calls, bỏ qua overdraw, fragment, memory bandwidth và hình gameplay.
- Đo khi quay video rồi so với baseline không quay.
- Không thử camera chuyển động, chuyển scene và long-session thermal.
- Tối ưu khiến boss warning, UI hoặc item quan trọng khó thấy.

## 9. Bài thực hành: chọn preset được phép phát hành

### 9.1. Dữ kiện

Dự án Unity 3D `HarborRunner` phát hành Android, dùng URP. Team quy định **Low nhắm 30 FPS, Mid/High nhắm 60 FPS**. Tập mẫu đã thu trên ba thiết bị với cùng scene combat, sau warm-up và không bật video capture:

| Thiết bị | p50 | p95 | GPU time frame đại diện | Kiểm tra hình |
| --- | ---: | ---: | ---: | --- |
| Low-01, 720p | 28 ms | 35 ms | 26 ms | Bóng rung khi camera di chuyển |
| Mid-02, 1080p | 15 ms | 23 ms | 18 ms | Khói phủ telegraph boss |
| High-03, 1440p | 11 ms | 14 ms | 10 ms | Đạt hình tham chiếu |

Mid-02 được thử giảm riêng lớp khói: p95 từ **23 xuống 16 ms**, GPU time từ **18 xuống 13 ms**, telegraph nhìn rõ. Một phép thử độc lập giảm render resolution từ **1920×1080** xuống **1600×900** với giả định RGBA8 = 4 byte/pixel.

**Yêu cầu:**

1. Tính ngân sách ms/frame cho Low và Mid/High. Đánh giá từng thiết bị theo **cả** hình ảnh và p95.
2. Tính phần trăm cải thiện p95 và GPU time của Mid sau thay đổi khói. Có thể tuyên bố toàn bộ game đạt 60 FPS chưa?
3. Tính pixel count và kích thước logic một target RGBA8 (byte và MiB) của 1920×1080 và 1600×900; tính phần trăm pixel giảm.
4. Giải thích vì sao byte render target không cho biết bandwidth thực, và vì sao giảm resolution không bảo đảm FPS tăng đúng tỉ lệ pixel.
5. Chọn công cụ cho ba việc: tìm nguyên nhân bóng flicker trên Low, xác minh overdraw trên Mid, và đánh giá p95 sau 15 phút.
6. Viết ít nhất sáu mục checklist regression, bao gồm visual, scene load, VFX, UI, thermal và hiệu năng Player build.

### 9.2. Tự đối chiếu

**Câu 1.** Ngân sách Low 30 FPS là **33,33 ms**, Mid/High 60 FPS là **16,67 ms**. Low p95 = 35 ms vượt budget và bóng rung → FAIL_PERFORMANCE, FAIL_VISUAL. Mid p95 = 23 ms vượt budget và telegraph bị che → FAIL cả hai. High p95 = 14 ms dưới budget, hình đúng → PASS ở kịch bản đã đo; chưa đủ chứng minh mọi scene.

**Câu 2.** Mid p95 giảm `(23 - 16) / 23 ≈ 30,4%`; GPU time giảm `(18 - 13) / 18 ≈ 27,8%`. Kịch bản mới có p95 16 ms thấp hơn 16,67 ms và visual tốt hơn. Còn thiếu stress, tải scene, dynamic resolution và thermal nên **chưa thể kết luận toàn bộ game**.

**Câu 3.** 1920×1080: `2.073.600 pixel`, `8.294.400 byte ≈ 7,91 MiB`. 1600×900: `1.440.000 pixel`, `5.760.000 byte ≈ 5,49 MiB`. Số pixel giảm `633.600 / 2.073.600 ≈ 30,6%`; tỉ lệ diện tích 1080p so với 900p là `1,44`.

**Câu 4.** Cache, framebuffer compression, tile memory, load/store actions, depth/MSAA, texture sampling và nhiều pass thay đổi lượng byte đi qua memory bus. CPU submission và vertex cost cũng không thu nhỏ theo resolution. Phải đo GPU time, frame time và hình ảnh trên Player.

**Câu 5.** Low dùng Frame Debugger/GPU capture cùng video camera chuyển động để xem shader/depth/shadow bias/API. Mid dùng GPU Usage, công cụ overdraw/GPU capture hoặc thử tắt riêng khói; kiểm tra passes trong Frame Debugger. Long-session dùng frame sampler/Profiler và công cụ giám sát nhiệt/hiệu năng trên thiết bị theo nền tảng.

**Câu 6.** Ví dụ: (a) ảnh cùng camera và color settings; (b) camera chuyển động không flicker/ghosting; (c) telegraph rõ trong trận nhiều VFX; (d) UI/menu đủ nét và đúng safe area; (e) load/unload scene không mất material/texture; (f) p50/p95/spikes đạt ngân sách từng tier; (g) long-session không giảm hiệu năng ngoài chính sách; (h) kiểm tra Release build và API khác nếu hỗ trợ.

### 9.3. Tiêu chí hoàn thành

- Chọn phần cứng đại diện theo rủi ro GPU/CPU, driver, API, resolution, memory và thermal.
- Thiết kế được **hai tiêu chí độc lập cho hình ảnh và hiệu năng** ở từng tier.
- Tạo kịch bản/camera cố định, so ảnh có tiêu chí rõ và tách capture khỏi benchmark.
- Đọc đúng CPU/GPU/Rendering/Memory, hiểu giới hạn của số liệu thiếu và các công cụ phụ trợ.
- Thử thay đổi một biến, tính frame budget/p95 và kiểm tra không làm mất thông tin gameplay.
- Lập báo cáo kết luận có bằng chứng, nêu rõ phần chưa đo và những regression cần kiểm.

**Kết quả cần đạt:** người học kiểm tra được chất lượng hình ảnh và hiệu năng GPU của game Unity trên phần cứng đại diện, phát hiện sự cố shader/texture/ánh sáng/transparent/UI, thu và diễn giải frame time/CPU/GPU một cách có kiểm soát, đánh giá tối ưu qua cả hình lẫn tốc độ, và quyết định PASS/FAIL theo tiêu chí của từng thiết bị và kịch bản gameplay.
