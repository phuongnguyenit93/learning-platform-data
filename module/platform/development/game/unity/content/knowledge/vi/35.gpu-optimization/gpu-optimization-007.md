# Tối ưu độ phân giải, render scale và chất lượng theo thiết bị trong Unity

Một cảnh game 3D có thể giữ **60 FPS trên PC** nhưng chỉ đạt **35–45 FPS trên điện thoại**, dù số GameObject và logic C# gần như không đổi. Nếu GPU đang tốn nhiều thời gian tô pixel, hậu xử lý, bóng đổ hoặc khử răng cưa, việc giảm **độ phân giải render nội bộ** và thiết lập **chất lượng theo nhóm thiết bị** có thể giúp cải thiện hiệu năng. Nhưng giảm bừa xuống 50% có thể làm chữ khó đọc, đường viền rung và vật thể nhỏ biến mất. Quy trình đúng là **đo nút thắt → chọn ngân sách → điều chỉnh một biến → so sánh cả hiệu năng lẫn hình ảnh**.

Bài thuộc chương **Tối ưu GPU** của module **GAME_UNITY**: phát triển và phát hành game bằng Unity, tổ chức Scene, prefab, lập trình C#/MonoBehaviour, tích hợp hình ảnh/ánh sáng/âm thanh, quản lý tài nguyên và kiểm tra trên thiết bị đích. Nội dung tập trung vào **kích thước màn hình, độ phân giải render, URP Render Scale, lựa chọn Quality Level và các chính sách điều chỉnh theo thiết bị**. Những cơ chế riêng của Built-in Render Pipeline hoặc HDRP được phân biệt rõ; không coi mọi pipeline có chung một API render scale.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **độ phân giải màn hình/output**, **độ phân giải render nội bộ** và **độ phân giải của UI**.
2. Tính số pixel tương đối khi thay `render scale` và giải thích vì sao giảm scale không bảo đảm GPU time giảm cùng tỷ lệ.
3. Dùng **Unity Profiler, Frame Debugger, GPU timings và phép thử trên Player** để xác định bottleneck CPU/GPU trước khi tối ưu.
4. Thiết kế **Quality Levels** và **URP Pipeline Asset** cho nhóm thiết bị thay vì viết nhiều nhánh theo tên máy.
5. Cân đối render scale với **shadow, MSAA, post-processing, HDR, render texture và upscaling**.
6. Tính và kiểm thử ngân sách resolution bằng C#/NUnit.
7. Chọn chính sách scale cố định, profile người dùng hoặc điều chỉnh thích nghi có **hysteresis**, tránh thay đổi mỗi frame.
8. Nghiệm thu cùng một Scene trên thiết bị đích bằng **GPU p95/p99, hình ảnh và độ ổn định sau khi máy nóng lên**.

## 2. Ba loại kích thước không được nhầm lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Display/output resolution** | Kích thước pixel thiết bị xuất hình hoặc cửa sổ game. | Màn điện thoại **2400 × 1080** pixel. |
| **Internal render resolution** | Kích thước buffer mà một hoặc nhiều pass thế giới 3D thực sự được render. | Render Scale `0.8` → xấp xỉ **1920 × 864**. |
| **UI/layout resolution** | Hệ tọa độ/Canvas scaling dùng cho bố cục chữ, nút, HUD. | uGUI `CanvasScaler` reference **1920 × 1080** dù output khác. |

**Render Scale khác `Screen.SetResolution`.** Render Scale thường giảm số pixel của các pass hình ảnh nội bộ rồi **phóng lên** output cuối; `Screen.SetResolution` thay độ phân giải hiển thị/cửa sổ theo nền tảng. Một lệnh đổi `Screen.SetResolution` có thể tác động cả output và UI/window; một thiết lập Render Scale có thể giữ output ở độ phân giải màn hình nhưng giảm chi phí render 3D.

Ví dụ một màn hình 2400 × 1080 với render scale 0,8:

~~~text
Display/output:           2400 × 1080 = 2.592.000 pixel
        |
        v
World rendering ~0,8:     1920 ×  864 = 1.658.880 pixel
        |
        v
Upscaling/compositing:    về 2400 × 1080
        |
        v
UI/HUD + display output:  theo cấu hình Canvas/camera/pipeline
~~~

Không mặc định khẳng định **mọi pass** đều chạy ở 1920 × 864: shadow maps, reflection textures, một số UI overlays, post-processing, camera stacking, renderer features và render texture riêng có thể dùng kích thước khác. Cấu hình **Pixel Perfect Camera**, XR, Dynamic Resolution hoặc custom render pass cũng thay đổi kết quả. Khi cần độ chính xác, xem Frame Debugger/render targets và đo trên phiên bản Unity đang dùng.

### 2.1. Không lấy Canvas Scaler thay cho Render Scale

`CanvasScaler > Scale With Screen Size` chỉ là quy tắc **co giãn bố cục UI**. Nó không giảm kích thước render buffer chính của camera thế giới. Ngược lại, giảm Render Scale không thể tự sửa nút Pause bị notch che, text bị cắt hay anchor sai.

Nếu game muốn cảnh 3D bớt nặng nhưng **chữ và nút vẫn sắc**, tách rõ world rendering và UI. Trong URP có thể dùng camera/UI stack hoặc cơ chế compositing thích hợp tùy renderer, song **không giả định mọi loại Canvas được render ở native resolution** trong tất cả phiên bản và cấu hình. Cần chụp ảnh/soi chữ ở Player build.

### 2.2. Pixel-art và game 2D có ngoại lệ

Với pixel-art, giảm render scale rồi upscale bằng bộ lọc không phù hợp có thể làm pixel không còn sắc hoặc gây rung. Khi đó, **Pixel Perfect Camera**, pixel snapping, integer scaling và kích thước texture có thể quan trọng hơn Render Scale liên tục. Game 2D UI-heavy cũng có thể bị giới hạn bởi **overdraw của sprite/Canvas** hơn là độ phân giải buffer world; phải đo trước khi áp công thức cho game 3D.

## 3. Toán học: giảm scale ảnh hưởng số pixel như thế nào?

Với output rộng `W` và cao `H`, giả sử render scale đẳng hướng là `s` thì:

\[
W_r \approx W s,\qquad H_r \approx H s
\]

Số pixel render tương đối:

\[
\frac{P_r}{P_\mathrm{output}} \approx s^2
\]

Vì **cả chiều rộng lẫn chiều cao** đều nhân với `s`. Một render scale **0,75** không có nghĩa giảm 25% số pixel, mà số pixel lý thuyết còn khoảng:

\[
0.75^2 = 0.5625 = 56.25\%.
\]

| Render Scale `s` | Tỷ lệ pixel nội bộ `s²` | Giảm pixel so với native |
| ---: | ---: | ---: |
| 1,00 | 100,00% | 0,00% |
| 0,90 | 81,00% | 19,00% |
| 0,85 | 72,25% | 27,75% |
| 0,80 | 64,00% | 36,00% |
| 0,75 | 56,25% | 43,75% |
| 0,67 | 44,89% | 55,11% |
| 0,50 | 25,00% | 75,00% |

Ở **1920 × 1080**, render scale 0,75 lý thuyết tạo ảnh khoảng **1440 × 810** (1.166.400 pixel so với 2.073.600 pixel native). Ở **2560 × 1440**, scale 0,75 tương ứng **1920 × 1080**. Kích thước thực tế có thể được làm tròn hoặc căn chỉnh theo pipeline/render target; công thức cho ta **ngân sách xấp xỉ**, không đoán kích thước texture byte chính xác.

### 3.1. Vì sao giảm 44% pixel chưa chắc tăng FPS 44%?

Frame time có các phần không giảm tỉ lệ với `s²`:

- CPU gameplay, C#, Animation và physics có thể giữ nguyên.
- Draw submission, geometry/vertex processing, culling và một số pass phụ vẫn tốn chi phí.
- Shadow maps, compute passes hoặc post effects có độ phân giải riêng.
- Upscaling và các bộ lọc sắc nét có **chi phí bổ sung**.
- VSync, target frame rate và màn hình refresh rate có thể che chênh lệch đo.
- GPU memory bandwidth, texture fetch, fill rate và thermal throttling ảnh hưởng khác nhau theo thiết bị.

Giảm số pixel thường có ích khi **fragment shading, bandwidth hoặc các screen-space effects** chiếm phần đáng kể. Nếu game **CPU-bound**, hạ scale có thể làm hình xấu hơn mà FPS hầu như không thay đổi.

### 3.2. Phân biệt FPS với thời gian mỗi frame

Với mục tiêu 60 FPS:

\[
T_\mathrm{frame}=1000/60\approx16.67\ \mathrm{ms}.
\]

Với 30 FPS:

\[
T_\mathrm{frame}=1000/30\approx33.33\ \mathrm{ms}.
\]

Đây là **ngân sách khung hình tổng thể**, không phải toàn bộ thời gian GPU được phép sử dụng. Cần chừa headroom cho CPU, hệ điều hành, tải đột biến và thermal. Ví dụ đội dự án có thể đặt mục tiêu nội bộ **GPU p95 thấp hơn 14 ms** cho chế độ 60 FPS; đây là **ngưỡng kỹ thuật do sản phẩm chọn**, không phải tiêu chuẩn bắt buộc của Unity.

## 4. Trước khi giảm chất lượng: xác định GPU có phải nút thắt

Thử trong **Player build** với Scene, vị trí camera và tải gameplay có thể lặp lại:

1. **Cố định điều kiện:** cùng thiết bị, nhiệt độ bắt đầu, scene, camera, lượng địch, VSync/target FPS và độ phân giải output.
2. **Unity Profiler > CPU Usage**: xem main thread/render thread bị nghẽn hay chờ GPU; đừng chỉ xem một marker không có ngữ cảnh.
3. **GPU Profiler / Frame Timing**: nếu nền tảng hỗ trợ, xem thời gian GPU từng frame và các pass nặng.
4. **Frame Debugger**: kiểm tra thứ tự draw, render targets, full-screen passes, shadow/post-processing và camera; công cụ chủ yếu giải thích **công việc được vẽ**, không thay thế timing trên thiết bị.
5. **Giảm render scale tạm 1,0 → 0,7** mà không đổi gameplay. Nếu GPU frame time giảm đáng kể trong khi CPU gần như không đổi, bottleneck có thành phần phụ thuộc pixel.
6. **Thử lại khi thiết bị nóng**; 60 giây đầu không đại diện cho chơi liên tục 15–30 phút trên điện thoại.

| Dấu hiệu | Gợi ý điều tra | Không nên kết luận vội |
| --- | --- | --- |
| GPU time cao, giảm scale giúp rõ rệt | Fill rate, shaders screen-space, overdraw, bandwidth. | “Mọi pass đều cần hạ resolution.” |
| CPU main-thread cao, GPU còn rảnh | C#, physics, AI, Canvas rebuild, draw submission. | “Hạ resolution chắc chắn tăng FPS.” |
| GPU time vẫn cao ở scale thấp | Geometry, shadow maps, compute, render passes không phụ thuộc scale. | “Cần giảm scale xuống 0,3 ngay.” |
| FPS khóa đúng 30/60, GPU còn headroom | VSync, targetFrameRate hoặc refresh cap. | “Không có khác biệt GPU giữa hai profile.” |
| FPS giảm sau 10 phút | Thermal throttling, memory pressure hoặc sustained load. | “Lúc đầu PASS nên phát hành được.” |

**GPU frame time** đo chi phí GPU, còn frame time hiển thị có thể bao gồm CPU wait/synchronization, VSync và sự chồng lấp CPU/GPU. Dữ liệu Profiler có thể phụ thuộc Graphics API và thiết bị; nếu GPU timing không được hỗ trợ, dùng công cụ nền tảng (ví dụ Android GPU Inspector, Xcode Instruments/Metal, RenderDoc cho frame capture phù hợp) hoặc phép so sánh có kiểm soát và ghi rõ hạn chế.

## 5. Xây dựng các mức chất lượng theo thiết bị

Thay vì chia nhánh theo `SystemInfo.deviceModel` của từng điện thoại, hãy xây **profiles có ngân sách** và cho người dùng quyền điều chỉnh nếu phù hợp.

| Profile minh họa | Mục tiêu/nhóm thiết bị | Render Scale | Điều chỉnh đồng hành |
| --- | --- | ---: | --- |
| **Mobile Low** | Mobile cấu hình hạn chế, ưu tiên ổn định | 0,70–0,80 | Shadow thấp/ngắn; giảm post effects, HDR nếu không cần; giới hạn VFX. |
| **Mobile Balanced** | Mobile trung bình | 0,85–0,90 | Shadow vừa, FXAA/SMAA hoặc AA phù hợp, bloom vừa phải. |
| **Mobile High** | Mobile mạnh | 0,95–1,00 | Shadow cao hơn và effect được kiểm chứng bằng GPU timing. |
| **Desktop Balanced** | PC trung bình | 1,00 | Shadow/AA theo cấu hình màn hình và GPU. |
| **Desktop High** | PC mạnh | 1,00 hoặc upscale đặc thù | Nâng shadow/AA/reflection nếu GPU còn headroom. |

Các khoảng scale và tính năng là **gợi ý thí nghiệm**, không phải bảo đảm một thiết bị thuộc profile nào. Thiết bị cùng tên thương mại có thể khác Graphics API, RAM, thermal, màn hình và driver.

### 5.1. Một số cài đặt có ảnh hưởng GPU đáng kể

| Tham số | Tác động thường gặp | Cạm bẫy |
| --- | --- | --- |
| **Render Scale** | Giảm pixel của các pass world chịu scaling. | Ảnh mờ, aliasing, UI/shader không cùng scale. |
| **Shadow Resolution/Cascades/Distance** | Giảm chi phí shadow maps và shading. | Ở xa xuất hiện shadow pop/nhấp nháy. |
| **Additional Lights** | Giảm số light ảnh hưởng object/tile. | Mất tương phản, mất tín hiệu gameplay. |
| **MSAA** | Giảm răng cưa biên geometry, có thể tăng bandwidth. | Không chữa mọi loại temporal/shader aliasing. |
| **Post-processing** | Bloom, depth of field, SSAO, motion blur, tonemapping tùy pipeline. | Full-screen pass có thể tốn GPU và giảm rõ chữ/reticle. |
| **HDR / Intermediate textures** | Có thể tăng bandwidth/memory và đổi độ tương phản. | Không tắt nếu làm hỏng thiết kế ánh sáng; phải đo riêng. |
| **Texture resolution/compression** | Ảnh hưởng texture memory, bandwidth và chất lượng. | Không đồng nhất texture Max Size với render scale. |
| **Render texture/Camera stacks** | Pass và buffer bổ sung. | Một camera Overlay có thể render ở chế độ/kích thước khác. |
| **Upscaler/sharpening** | Cải thiện độ rõ khi scale thấp, có chi phí GPU. | Halo, flicker, ghosting và chữ nhỏ khó đọc. |

Chỉnh **ít biến một lúc**. Nếu giảm Render Scale đồng thời tắt shadow, bloom, AA và đổi texture compression, ta không biết tối ưu nào tạo hiệu quả và tối ưu nào gây lỗi hình ảnh.

### 5.2. Profile không được làm sai gameplay

Mọi mức chất lượng vẫn cần:

- Nhìn thấy **đạn, mục tiêu, hiệu ứng telegraph của boss và vật thể tương tác**.
- Có độ tương phản đủ để phân biệt đồng đội/kẻ địch và HUD.
- Không che/đổi vị trí vùng nhấn touch hoặc làm UI mờ đến mức không đọc được.
- Không khiến camera, physics hoặc AI hoạt động khác nhau một cách vô chủ đích.

Nếu một VFX là **dấu hiệu bắt buộc để né đòn**, không được loại bỏ nó khi giảm quality. Thay bằng biến thể rẻ hơn nhưng còn truyền đạt cùng tín hiệu.

## 6. Cấu hình URP Render Scale và Quality Levels

Với dự án sử dụng **Universal Render Pipeline (URP)**, thuộc tính **Render Scale** nằm trong **Universal Render Pipeline Asset** được dùng cho chế độ render hiện tại. Tùy phiên bản, đường dẫn chọn asset nằm trong **Project Settings > Graphics** và các tùy chọn **Quality** hoặc cấu hình Build Profiles tương ứng.

Một cách ít rủi ro là **tạo nhiều URP Pipeline Asset khác nhau** và gán chúng cho những Quality Levels được hỗ trợ:

~~~text
Project Settings / Quality
    ├── MobileLow      -> URP_MobileLow.asset      (Render Scale 0.75)
    ├── MobileBalanced -> URP_MobileBalanced.asset (Render Scale 0.90)
    ├── MobileHigh     -> URP_MobileHigh.asset     (Render Scale 1.00)
    ├── Desktop        -> URP_Desktop.asset        (Render Scale 1.00)
    └── DesktopHigh    -> URP_DesktopHigh.asset    (Render Scale 1.00)
~~~

Tên profile và con số là ví dụ do team tạo. **Cấu hình Pipeline Asset** còn liên quan tới renderer, shadow settings, MSAA, post-processing và feature list; khi nhân bản asset, kiểm tra các tham chiếu **Renderer Data** có phù hợp với profile. Không coi việc copy tên asset là tự làm các tính năng khác nhau.

### 6.1. Tại sao ưu tiên cấu hình asset thay vì sửa shared asset liên tục?

- Mỗi profile có thể **được review và commit** như một cấu hình nội dung.
- Đổi profile bằng `QualitySettings.SetQualityLevel` giúp Unity chuyển sang cấu hình đã thiết kế, thay vì cập nhật một shared ScriptableObject tùy ý mỗi frame.
- Nếu sửa trực tiếp `UniversalRenderPipelineAsset.renderScale` trên asset được tham chiếu, **trong Editor/Play Mode có nguy cơ giá trị asset bị thay đổi ngoài ý muốn**; việc restore sau play không luôn bảo đảm khi crash/recompile.
- Một số tính năng cần pipeline rebuild/reallocation hoặc có thể tạo spike khi đổi profile, nên chỉ đổi ở **menu, loading hoặc điểm chuyển chất lượng có kiểm soát**.

**Đường đi thực tế:** tạo profile Low/Balanced/High trong Editor, build và đo riêng. Sau đó có thể cho người chơi chọn profile trong menu, lưu lựa chọn theo phiên, và chỉ cần viết chính sách tự điều chỉnh nếu bản game thật sự hưởng lợi.

### 6.2. Built-in, URP và HDRP không cùng API

| Pipeline / chế độ | Cách tiếp cận | Không nên làm |
| --- | --- | --- |
| **Built-in Render Pipeline** | Thử output resolution, dynamic resolution nếu Camera/RenderTexture/platform hỗ trợ, và Quality Settings/post effects của dự án. | Giả định có `UniversalRenderPipelineAsset.renderScale`. |
| **URP** | Pipeline Asset Render Scale, AA, renderer/camera settings, các lựa chọn upscaling/dynamic-resolution theo version. | Giả định mọi camera/UI pass luôn dùng chung một scale. |
| **HDRP** | HDRP Asset/Camera và cơ chế dynamic resolution/upscaling phù hợp hardware, ví dụ DLSS chỉ trên nền tảng/hardware hỗ trợ. | Copy mã URP và kỳ vọng HDRP có cùng property. |
| **XR/VR** | Render scale, single-pass/multi-view, foveated rendering và timing theo runtime XR. | Hạ scale chỉ dựa vào FPS desktop thông thường. |

Khi dùng upscaler như FSR hoặc DLSS, kiểm tra **version Unity, pipeline, Graphics API và GPU hardware**. Một lựa chọn hiển thị trong tài liệu của phiên bản khác chưa chắc có trên build target hiện tại. Không bật một tính năng không tương thích rồi coi nó là giải pháp mặc định cho mọi thiết bị.

## 7. C#: tính độ phân giải nội bộ và ngân sách pixel

Ta tách phần toán học ra khỏi Scene để có thể kiểm tra mà không mở GPU Profiler. Ví dụ giới hạn scale của bài tập trong khoảng **0,50–1,00**; đây là **quy định của dự án mẫu**, không phải giới hạn toàn cục của mọi pipeline Unity. Một số pipeline/thiết lập cho phép supersampling lớn hơn 1.

Tạo file **`RenderScaleMath.cs`** trong runtime assembly:

~~~csharp
using System;

public static class RenderScaleMath
{
    public static int ScaledDimension(
        int outputPixels, float scale)
    {
        if (outputPixels <= 0 ||
            float.IsNaN(scale) ||
            float.IsInfinity(scale) ||
            scale < 0.5f || scale > 1f)
        {
            throw new ArgumentOutOfRangeException(
                nameof(scale), "Scale phải thuộc [0.5, 1].");
        }

        double result = Math.Round(
            outputPixels * (double)scale,
            MidpointRounding.AwayFromZero);

        if (result > int.MaxValue)
            throw new OverflowException("Kích thước quá lớn.");

        return Math.Max(1, (int)result);
    }

    public static long PixelCount(
        int outputWidth, int outputHeight, float scale)
    {
        int width = ScaledDimension(outputWidth, scale);
        int height = ScaledDimension(outputHeight, scale);
        return (long)width * height;
    }

    public static double RelativePixelRatio(float scale)
    {
        if (float.IsNaN(scale) ||
            float.IsInfinity(scale) ||
            scale < 0.5f || scale > 1f)
        {
            throw new ArgumentOutOfRangeException(nameof(scale));
        }

        return (double)scale * scale;
    }
}
~~~

Ví dụ:

~~~csharp
long nativePixels = RenderScaleMath.PixelCount(
    2400, 1080, 1f);   // 2 592 000

long scaledPixels = RenderScaleMath.PixelCount(
    2400, 1080, 0.8f); // 1 658 880

double relative = RenderScaleMath.RelativePixelRatio(
    0.8f);              // xấp xỉ 0,64
~~~

**Không dùng PixelCount như phép đo thời gian GPU.** Nó chỉ cho phép so sánh khối lượng pixel *lý thuyết*. Với bộ đệm RGBA16F thường tính **8 byte mỗi pixel**, 1920 × 1080 có khoảng **15,82 MiB dữ liệu màu cho một bề mặt** chưa xét alignment/compression; render scale 0,75 cho bề mặt 1440 × 810 khoảng **8,90 MiB**. GPU có thể dùng nhiều render targets, depth/stencil, MSAA và transient buffers; không nhân một công thức rồi tuyên bố tổng VRAM chính xác.

### 7.1. EditMode NUnit cho phần tính toán

Tạo **`RenderScaleMathTests.cs`** trong Unity Test Framework/EditMode assembly:

~~~csharp
using System;
using NUnit.Framework;

public sealed class RenderScaleMathTests
{
    [Test]
    public void ScalePointEight_ReducesBothDimensions()
    {
        Assert.AreEqual(1920,
            RenderScaleMath.ScaledDimension(2400, 0.8f));
        Assert.AreEqual(864,
            RenderScaleMath.ScaledDimension(1080, 0.8f));
        Assert.AreEqual(1658880L,
            RenderScaleMath.PixelCount(2400, 1080, 0.8f));
    }

    [Test]
    public void ScalePointSeventyFive_UsesFiftySixPercentPixels()
    {
        Assert.AreEqual(1166400L,
            RenderScaleMath.PixelCount(1920, 1080, 0.75f));
        Assert.That(
            RenderScaleMath.RelativePixelRatio(0.75f),
            Is.EqualTo(0.5625).Within(0.000001));
    }

    [Test]
    public void NativeScale_PreservesPixelCount()
    {
        Assert.AreEqual(2073600L,
            RenderScaleMath.PixelCount(1920, 1080, 1f));
    }

    [Test]
    public void InvalidDimensionsOrScale_AreRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            RenderScaleMath.PixelCount(0, 1080, 0.8f));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            RenderScaleMath.PixelCount(1920, 1080, 0.3f));
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            RenderScaleMath.PixelCount(
                1920, 1080, float.NaN));
    }
}
~~~

Các test chỉ xác minh **số học, làm tròn và đầu vào**; chưa chạy một camera hay đọc kích thước RenderTexture thực của URP. Kích thước buffer thực còn tùy renderer và GPU/Graphics API.

## 8. Chọn profile khi khởi động thay vì sửa asset tùy ý

Tạo những Quality Levels có **tên duy nhất** theo quy ước dự án. Ví dụ:

~~~text
Index 0: MobileLow      -> URP_MobileLow.asset
Index 1: MobileBalanced -> URP_MobileBalanced.asset
Index 2: MobileHigh     -> URP_MobileHigh.asset
Index 3: Desktop        -> URP_Desktop.asset
Index 4: DesktopHigh    -> URP_DesktopHigh.asset
~~~

Các level được sắp xếp từ thấp đến cao chỉ là **quy ước team**. Nếu dự án có level khác, sửa chính sách tương ứng; không suy ra index của profile từ tên hệ điều hành. Kiểm tra từng Quality Level có được bật cho **build target** đang dùng trong Unity Project Settings.

### 8.1. Một bootstrap chỉ dựa trên profile được cấu hình

Tạo **`DeviceQualityBootstrap.cs`** gắn trên GameObject khởi động. Kéo tên profile mặc định đã tạo vào Inspector; script **không tự xếp loại điện thoại chỉ bằng tên model hoặc VRAM**:

~~~csharp
using UnityEngine;

public sealed class DeviceQualityBootstrap : MonoBehaviour
{
    [SerializeField] private string mobileDefault =
        "MobileBalanced";
    [SerializeField] private string desktopDefault =
        "Desktop";

    private void Start()
    {
        string desired = Application.isMobilePlatform
            ? mobileDefault : desktopDefault;

        if (!TryApplyQuality(desired))
        {
            Debug.LogWarning(
                "Không có quality profile: " + desired, this);
        }
    }

    public bool TryApplyQuality(string qualityName)
    {
        if (string.IsNullOrWhiteSpace(qualityName))
            return false;

        string[] names = QualitySettings.names;
        for (int i = 0; i < names.Length; i++)
        {
            if (names[i] != qualityName)
                continue;

            if (QualitySettings.GetQualityLevel() != i)
                QualitySettings.SetQualityLevel(
                    i, applyExpensiveChanges: true);

            return true;
        }

        return false;
    }
}
~~~

**Cách sử dụng:**

1. Gán đúng URP Pipeline Asset cho từng Quality Level trong Project Settings.
2. Dùng một bootstrap trong Scene khởi động; UI Settings có thể gọi `TryApplyQuality("MobileLow")` sau khi người chơi chọn.
3. Nếu game lưu lựa chọn quality, kiểm tra tên level còn tồn tại ở bản cập nhật mới trước khi áp dụng; **không** ghi lại số index cũ rồi mặc nhiên áp vào một danh sách đã bị sắp xếp lại.
4. Chuyển profile ở **menu/loading hoặc thời điểm gameplay an toàn**. `applyExpensiveChanges: true` cho phép cập nhật một số thiết lập chi phí lớn; có thể tạo hitch ngắn. Không gọi mỗi `Update`.
5. Xác nhận **Render Scale thực sự đổi** sau khi switch Quality Level trong bản build; một Quality Level trỏ cùng URP Asset với profile khác sẽ không thay đổi scale dù tên khác nhau.

`Application.isMobilePlatform` chỉ cho biết một nhóm **nền tảng**, không xác định năng lực GPU. Mobile Low/High nên được xác lập bằng **thiết bị được đo**, người dùng chọn hoặc một policy dựa trên profiling đáng tin. Những giá trị `SystemInfo.graphicsMemorySize`/tên GPU có thể giúp thu thập thông tin thiết bị nhưng **không đủ để suy ra FPS ổn định** và không thay thế benchmark.

### 8.2. Quality Level không nhất thiết đồng nghĩa thay mọi cài đặt

`QualitySettings.SetQualityLevel` đổi những thiết lập thuộc hệ Quality và Pipeline Asset được gán cho quality đó. Những thứ do code riêng, Graphics API, Addressables content, Renderer Features hoặc ScriptableObject ngoài hệ Quality quản lý **không tự thay theo một tên profile**. Nếu VFX/spawn density khác ở Low và High, cần adapter riêng và phải bảo đảm không phá gameplay.

Đặc biệt, đừng ghi trực tiếp vào asset URP đang được dùng trong Project chỉ để thực hiện một bài demo rồi quên restore. Với thay đổi dynamic thật, chọn một **cơ chế dynamic resolution được pipeline/platform hỗ trợ** hoặc quản lý bản runtime của cấu hình có kiểm soát; việc gán `UniversalRenderPipelineAsset.renderScale` liên tục trên asset dùng chung là rủi ro về cấu hình Editor và ổn định render.

## 9. Dynamic resolution và điều chỉnh thích nghi

**Fixed Render Scale:** ví dụ MobileLow luôn 0,75. Phù hợp khi sản phẩm có vài nhóm thiết bị rõ, muốn hình ảnh ổn định và QA dễ.

**Adaptive/dynamic resolution:** có thể giảm render scale khi GPU quá tải và tăng lại khi còn headroom, nhưng chỉ khi pipeline/render target/thiết bị **thực sự hỗ trợ đường điều chỉnh được chọn**. Trong Unity, các cơ chế như `ScalableBufferManager.ResizeBuffers`, Camera `allowDynamicResolution`, RenderTexture `useDynamicScale` hoặc tính năng dynamic resolution riêng của URP/HDRP **không hoàn toàn tương đương**; không chỉ gọi một API rồi mặc nhiên mọi camera sẽ đổi độ phân giải.

### 9.1. Chống dao động chất lượng bằng hysteresis

Nếu kiểm GPU time từng frame và cứ vượt 16,7 ms là giảm scale, thấp hơn 16,7 ms là tăng scale, chất lượng có thể **nhấp nháy qua lại** trong một trận đấu. Thay vào đó:

1. Thu thập **cửa sổ đủ dài** (ví dụ 120 frame hợp lệ), lấy p95 GPU time.
2. Có **ngưỡng giảm** và **ngưỡng tăng** cách nhau rõ ràng.
3. Yêu cầu **nhiều cửa sổ liên tiếp** mới ra quyết định.
4. Chỉ đổi **một bước nhỏ** (một Quality Level hoặc 0,05 render scale), sau đó chờ cooldown.
5. Không đổi trong loading screen, cutscene quan trọng hoặc frame đang đổi camera.
6. Nếu không có GPU timing đáng tin, **giữ profile hiện tại**, không tự đoán GPU load từ FPS bị khóa bởi VSync.

Ví dụ đội dự án đặt mục tiêu nội bộ GPU p95 **13,5 ms** cho chế độ 60 FPS. Khi p95 vượt **14,85 ms (110% budget)** suốt **3 cửa sổ** thì hạ một quality; chỉ tăng lại khi p95 dưới **8,78 ms (65% budget)** suốt **5 cửa sổ**. Những ngưỡng này là **giả định minh họa**, cần hiệu chỉnh theo thiết bị và thermal.

### 9.2. Hàm policy thuần C# có thể kiểm thử

Tạo file **`GpuQualityPolicy.cs`**. Hàm này chỉ **đề xuất index** dựa trên số đo *đã được lấy hợp lệ ở bên ngoài*, không tự gắn với loại GPU hay tự sửa pipeline:

~~~csharp
using System;

public static class GpuQualityPolicy
{
    // Giả định Quality Levels xếp từ thấp đến cao.
    public static int RecommendLevel(
        int currentLevel,
        int lowestLevel,
        int highestLevel,
        double gpuP95Milliseconds,
        double gpuBudgetMilliseconds,
        int consecutiveSlowWindows,
        int consecutiveFastWindows)
    {
        if (lowestLevel > highestLevel ||
            currentLevel < lowestLevel ||
            currentLevel > highestLevel ||
            double.IsNaN(gpuP95Milliseconds) ||
            double.IsInfinity(gpuP95Milliseconds) ||
            double.IsNaN(gpuBudgetMilliseconds) ||
            double.IsInfinity(gpuBudgetMilliseconds) ||
            gpuP95Milliseconds <= 0d ||
            gpuBudgetMilliseconds <= 0d ||
            consecutiveSlowWindows < 0 ||
            consecutiveFastWindows < 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(gpuP95Milliseconds));
        }

        if (consecutiveSlowWindows >= 3 &&
            gpuP95Milliseconds > gpuBudgetMilliseconds * 1.10d)
        {
            return Math.Max(lowestLevel, currentLevel - 1);
        }

        if (consecutiveFastWindows >= 5 &&
            gpuP95Milliseconds < gpuBudgetMilliseconds * 0.65d)
        {
            return Math.Min(highestLevel, currentLevel + 1);
        }

        return currentLevel;
    }
}
~~~

Lưu ý: `GpuQualityPolicy` giả định caller đã duy trì **counters của các cửa sổ p95 liên tiếp**, xử lý cooldown và biết danh sách Quality Levels hợp lệ cho target. **Không** tăng cả hai counters cùng lúc; reset counter đối diện hoặc reset cả hai khi frame timing nằm trong vùng trung gian. Đây là **hàm ra quyết định**, chưa phải adaptive controller sản xuất.

### 9.3. Kiểm thử policy không cần GPU

Tạo **`GpuQualityPolicyTests.cs`** trong EditMode assembly:

~~~csharp
using System;
using NUnit.Framework;

public sealed class GpuQualityPolicyTests
{
    [Test]
    public void SlowForThreeWindows_LowersOneLevel()
    {
        int next = GpuQualityPolicy.RecommendLevel(
            currentLevel: 2, lowestLevel: 0, highestLevel: 4,
            gpuP95Milliseconds: 17d,
            gpuBudgetMilliseconds: 13.5d,
            consecutiveSlowWindows: 3,
            consecutiveFastWindows: 0);

        Assert.AreEqual(1, next);
    }

    [Test]
    public void OneBadWindow_DoesNotChangeQuality()
    {
        Assert.AreEqual(2,
            GpuQualityPolicy.RecommendLevel(
                2, 0, 4, 17d, 13.5d, 1, 0));
    }

    [Test]
    public void FastForFiveWindows_RaisesOneLevel()
    {
        Assert.AreEqual(3,
            GpuQualityPolicy.RecommendLevel(
                2, 0, 4, 7d, 13.5d, 0, 5));
    }

    [Test]
    public void NeverStepsOutsideQualityRange()
    {
        Assert.AreEqual(0,
            GpuQualityPolicy.RecommendLevel(
                0, 0, 4, 20d, 13.5d, 4, 0));
        Assert.AreEqual(4,
            GpuQualityPolicy.RecommendLevel(
                4, 0, 4, 6d, 13.5d, 0, 7));
    }

    [Test]
    public void UnsupportedTiming_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            GpuQualityPolicy.RecommendLevel(
                2, 0, 4, double.NaN, 13.5d, 3, 0));
    }
}
~~~

Chính sách này quyết định **một bước quality**, không ngụ ý trong một quality mức render scale tăng giảm liên tục. Nếu muốn tinh chỉnh scale theo từng nấc 0,05, hãy có **cơ chế runtime rendering an toàn và đã được QA** cho phiên bản URP/HDRP cụ thể trước khi áp. Unit tests chỉ xác minh logic quyết định; không đảm bảo chất lượng hình hoặc GPU p95 thật sẽ cải thiện sau mỗi lần đổi level.

## 10. Đọc GPU timing mà không suy diễn từ FPS

Unity có `FrameTimingManager` giúp yêu cầu/nhận thông tin CPU/GPU frame timing trên **các nền tảng được hỗ trợ**. Tùy phiên bản, build target và Graphics API, cần bật **Frame Timing Stats** ở Player Settings; `GetLatestTimings` có thể không trả frame nào hoặc trả giá trị GPU bằng 0. Không coi số 0 là “GPU miễn phí” hay tự hạ quality khi data bị thiếu.

Ví dụ **`GpuFrameTimingWindow.cs`** chỉ **thu thập và in GPU p95 sau 120 mẫu hợp lệ**. Nó không tự đổi render scale hay tạo benchmark hoàn chỉnh:

~~~csharp
using System;
using UnityEngine;

public sealed class GpuFrameTimingWindow : MonoBehaviour
{
    [SerializeField, Range(30, 300)]
    private int samplesPerWindow = 120;

    private readonly FrameTiming[] latest = new FrameTiming[1];
    private double[] gpuMilliseconds;
    private int count;

    private void Awake()
    {
        gpuMilliseconds = new double[samplesPerWindow];
    }

    private void Update()
    {
        FrameTimingManager.CaptureFrameTimings();

        uint available = FrameTimingManager.GetLatestTimings(
            1, latest);

        if (available == 0)
            return; // Không có dữ liệu trên target này.

        double gpuMs = latest[0].gpuFrameTime;
        if (gpuMs <= 0d ||
            double.IsNaN(gpuMs) ||
            double.IsInfinity(gpuMs))
        {
            return;
        }

        gpuMilliseconds[count++] = gpuMs;
        if (count < gpuMilliseconds.Length)
            return;

        // Sao chép trước khi sort để giữ buffer nguồn.
        double[] ordered = (double[])gpuMilliseconds.Clone();
        Array.Sort(ordered);

        int percentileIndex = Math.Max(
            0, (int)Math.Ceiling(ordered.Length * 0.95d) - 1);
        double p95 = ordered[percentileIndex];

        Debug.Log(
            $"GPU p95: {p95:F2} ms, samples={ordered.Length}");

        count = 0;
    }
}
~~~

**Giới hạn cần nêu rõ khi dùng số đo:**

- `FrameTimingManager` trả thông tin theo cơ chế capture/history của nền tảng; một lần gọi mỗi Update không bảo đảm đúng **một khung GPU duy nhất** hoặc không trùng mẫu trong mọi configuration. Đây là **bộ đọc minh họa**; benchmark production cần hệ lấy mẫu được xác minh và có warmup, timestamp, workload markers.
- `Debug.Log` có thể tạo CPU allocation/Console overhead. Ví dụ chỉ log **một lần mỗi cửa sổ**; trong benchmark chính thức có thể ghi dữ liệu vào buffer rồi xuất file sau lượt đo.
- Một vài hệ thống không hỗ trợ GPU timing hoặc không bật Frame Timing Stats: **ghi “unsupported/unavailable”**, không tự dùng CPU time thay cho GPU time.
- p95 lấy từ **một cửa sổ 120 mẫu** chưa đại diện cho **15 phút chơi có thermal throttling**, và p99 với 120 mẫu có thể rất nhạy. Cần nhiều cửa sổ và bối cảnh tải riêng.
- Trong XR hoặc pipeline nhiều camera, GPU time phải được hiểu theo work thực của target; một số chi phí không được thể hiện tương tự ở mọi API.

### 10.1. Cách đọc p50, p95 và p99

| Chỉ số | Nghĩa | Ứng dụng |
| --- | --- | --- |
| **p50** | Một nửa frame có thời gian không lớn hơn ngưỡng này. | Mức tải điển hình. |
| **p95** | Khoảng 95% frame không chậm hơn ngưỡng này. | Theo dõi giật hình diễn ra tương đối thường xuyên. |
| **p99** | Khoảng 99% frame không chậm hơn ngưỡng này. | Nhìn các đuôi chậm hiếm nhưng khó chịu. |
| **Peak** | Giá trị lớn nhất trong tập mẫu. | Phát hiện outlier; dễ bị ảnh hưởng một spike ngoài kịch bản. |

Khi lấy percentile, phải nói rõ dữ liệu **GPU milliseconds** hay **total frame milliseconds**. Không được báo “FPS p95” rồi tự đảo thành “frame time p95” theo công thức một-một trên dữ liệu percentile mà không xử lý đúng chiều thứ tự và phép đo.

## 11. Thiết kế phép đo A/B trên thiết bị thật

**Mục tiêu** của một benchmark GPU là trả lời: *“Thay đổi này có giảm chi phí GPU thật mà vẫn giữ chất lượng hình và gameplay chấp nhận được không?”*

### 11.1. Cố định điều kiện trước khi so

Trong Scene `HarborNight` giả định có 6 nguồn sáng, nhân vật, nước biển, hiệu ứng sương, UI máu và reticle. Chạy các profile với:

- Cùng **Player build revision**, Unity version, Graphics API, display resolution và camera path.
- Cùng số NPC, hiệu ứng VFX, lượng đạn, thời điểm trong animation, thời tiết/time of day.
- Cùng giới hạn FPS, VSync và chế độ pin; không đo khi thiết bị cắm sạc ở một lượt nhưng chạy pin ở lượt khác mà không ghi rõ.
- Cùng vị trí bắt đầu và thời gian warmup; ghi **nhiệt độ/thermal state** nếu công cụ thiết bị hỗ trợ.
- Mỗi lượt kéo dài đủ để thấy tải ổn định; chạy lại ít nhất vài lần và so phân phối thay vì chỉ một kết quả tốt nhất.

### 11.2. Thay một yếu tố theo từng lượt

| Lượt | Cấu hình thử | Mục đích |
| --- | --- | --- |
| A | Render Scale 1,00, profile High | Baseline. |
| B | Scale 0,85, giữ shadow/post effects như A | Đo riêng tác động của scale. |
| C | Scale 0,75, giữ những thứ khác như A | Xem hiệu năng và độ nét có chấp nhận không. |
| D | Scale 0,75 và **giảm shadow cost** bằng profile có kiểm soát | Đo thay đổi thứ hai và đánh giá cả thị giác. |
| E | Scale 0,75 với lựa chọn upscaling/sharpening thích hợp | So chất lượng và chi phí bổ sung với C/D. |

Không chuyển đồng thời Camera field of view, gameplay, texture compression và dynamic resolution rồi so với baseline; một benchmark như vậy không giải thích được nguyên nhân thay đổi.

### 11.3. Ví dụ số liệu để luyện phân tích

**Các số sau hoàn toàn giả định**, không phải số đo từ Unity hay điện thoại cụ thể:

| Cấu hình | CPU main p95 | GPU p95 | GPU p99 | Tín hiệu gameplay/UI |
| --- | ---: | ---: | ---: | --- |
| A: 1,00 native | 10,0 ms | 21,8 ms | 27,0 ms | Rõ, nhưng GPU quá ngân sách. |
| B: 0,85 | 10,1 ms | 17,6 ms | 22,1 ms | Rõ, vẫn quá ngân sách GPU. |
| C: 0,75 | 10,1 ms | 14,1 ms | 18,8 ms | Reticle nhỏ bị mờ khi upscale. |
| D: 0,75 + shadow giảm | 10,2 ms | 12,8 ms | 16,3 ms | Shadow có pop; phải kiểm ảnh. |
| E: 0,75 + chỉnh UI/upscaling | 10,2 ms | 13,5 ms | 17,2 ms | Reticle đủ rõ trong bài thử. |

Giả sử team đặt **ngưỡng nội bộ GPU p95 không quá 14 ms** cho một mode 60 FPS. Khi đó **C chưa đạt** (14,1 ms), **D và E đạt p95** nhưng vẫn phải xem p99, visual quality, nhiệt độ máy và điều kiện khác. **D không được tự đánh dấu Go nếu shadow pop làm người chơi khó nhận ra chướng ngại hoặc đòn đánh.**

Việc B giảm GPU p95 nhưng CPU main p95 gần như giữ nguyên cho thấy tối ưu **phần GPU** có tác động trong kịch bản này; nó **không** chứng minh CPU không bao giờ là bottleneck. Khi GPU đã xuống dưới ngân sách, nên tiếp tục tìm bottleneck tiếp theo trước khi hạ scale thêm.

### 11.4. Chi phí bộ nhớ và điện năng

Scale thấp có thể giảm một số render targets, nhưng:

- Đường nâng hình ảnh (upscaler) có thể cần history buffers hoặc intermediate textures.
- Render target alignment, MSAA, HDR và transient render graph allocations khiến memory không giảm đúng `s²`.
- Việc GPU sử dụng ít thời gian hơn **có thể** giảm điện năng/nhiệt nhưng không phải quan hệ trực tiếp; GPU clock, power management và FPS cap cũng ảnh hưởng.
- Thay Quality Level có thể làm texture, shadow maps hoặc effect allocations đổi; xem **Memory Profiler**, graphics memory và tổng RAM theo target.

**Tiêu chí thành công:** GPU time cải thiện **đáng tin**, hình ảnh vẫn phục vụ gameplay, người chơi đọc được UI, không tăng peak memory/load hitch vượt mức cho phép.

## 12. Bài thực hành: tối ưu cảnh cho một điện thoại 2400 × 1080

### Đề bài

Bạn đang tối ưu một cảnh Unity URP có output **2400 × 1080**, target **60 FPS**, gồm địa hình, nước, 8 NPC, shadow, bloom và HUD. Profile **High** render scale 1,0 cho GPU p95 **21,8 ms** trong kịch bản tải. Product team quy ước ngưỡng thử nghiệm **GPU p95 ≤ 14,0 ms**, đồng thời reticle/báo hiệu đòn đánh phải đọc được. Các số liệu ở phần thực hành là **giả định** để tính toán, không phải benchmark phần cứng.

**Yêu cầu:**

1. Tạo ba URP Pipeline Asset `MobileLow`, `MobileBalanced` và `MobileHigh` với Render Scale lần lượt **0,75**, **0,85** và **1,00**; gán vào ba Quality Levels tương ứng.
2. Trên cùng cấu hình output, tính độ phân giải nội bộ lý thuyết và số pixel cho ba mức; xác định mức nào còn **56,25%** số pixel gốc.
3. Gắn `DeviceQualityBootstrap` vào Scene boot, chọn `MobileBalanced` làm mặc định trên mobile; thử đổi profile ở menu.
4. Chạy `RenderScaleMathTests` và `GpuQualityPolicyTests` trong EditMode. Xác nhận phép tính và chính sách không dao động sau chỉ một cửa sổ GPU chậm.
5. Trên Player build, dùng GPU Profiler/Frame Timing Stats nếu hỗ trợ. Giữ camera path, VSync, resolution, workload và thời gian chạy như nhau; đo GPU p50/p95/p99, CPU p95 và RAM.
6. So sánh render scale 1,00 → 0,85 → 0,75 **chỉ với scale thay đổi**, ghi lại reticle, tóc/cỏ mảnh, chữ HUD, bóng của nhân vật và các tín hiệu gameplay.
7. Nếu 0,75 vẫn chưa đạt budget, thử giảm **shadow resolution/distance** riêng, sau đó upscaling theo pipeline đang dùng; lưu screenshot/video làm baseline.
8. Kiểm trên một thiết bị cấu hình thấp và một thiết bị mạnh hơn, thêm lượt chơi dài để phát hiện thermal throttling.
9. Đưa ra quyết định **Go/No-Go** có lý do: không chỉ dựa vào một số FPS.

### Gợi ý tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Output có bao nhiêu pixel? | `2400 × 1080 = 2.592.000` pixel. |
| Scale 1,00 tạo buffer khoảng bao nhiêu? | `2400 × 1080 = 2.592.000` pixel. |
| Scale 0,85 tạo width/height khoảng bao nhiêu? | `2040 × 918`, tổng **1.872.720 pixel** (72,25%). |
| Scale 0,75 tạo width/height khoảng bao nhiêu? | `1800 × 810`, tổng **1.458.000 pixel** (56,25%). |
| Scale 0,75 giảm bao nhiêu pixel? | `2.592.000 − 1.458.000 = 1.134.000` pixel, tức **43,75%**. |
| `CanvasScaler` reference 1920 × 1080 có tự hạ resolution buffer 3D không? | **Không**; đây là hệ scaling bố cục UI. |
| Chỉ nhìn FPS = 60 có kết luận GPU dư tải? | **Không**; VSync/targetFrameRate có thể giới hạn kết quả. |
| Màn 2400 × 1080, scale 0,8 cho internal size bao nhiêu? | Khoảng **1920 × 864**, tức **64%** pixel native. |
| GPU p95 = 14,1 ms, budget ≤ 14,0 ms? | **Chưa đạt** dù gần ngưỡng. |
| GPU p95 đạt nhưng reticle mờ không nhìn rõ? | **Không Go**; phải sửa cơ chế UI/upscale hoặc chọn profile khác. |
| Quality Profile Low có bảo đảm đúng cho mọi máy Android? | **Không**; phải kiểm theo thiết bị/GPU, Graphics API và tải nhiệt. |
| Gọi `QualitySettings.SetQualityLevel` mỗi frame để thử nhanh có nên không? | **Không**; có thể gây hitch/reconfiguration và dao động chất lượng. |

### Bài tập mở rộng

Bạn quan sát ở một tablet 4:3, GPU p95 gần như **không đổi** khi giảm scale từ 1,00 xuống 0,70, nhưng CPU p95 vẫn khoảng 22 ms. Team định hạ scale tiếp xuống 0,50 để đạt 60 FPS.

**Hướng trả lời:** chưa có bằng chứng scale là nút thắt; cần điều tra CPU main/render thread, physics, Animation, Canvas, script allocations, VSync và các pass GPU không phụ thuộc scale. Hạ xuống 0,50 có thể làm hình mờ rõ rệt mà frame time không cải thiện. Xác nhận bottleneck trước khi tối ưu tiếp.

## 13. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Đổi Render Scale mà FPS không tăng | CPU-bound, FPS cap, VSync hoặc GPU pass không phụ thuộc scale. | Xem CPU/GPU timing, thử workload GPU có kiểm soát. |
| Đổi Quality Level nhưng render scale vẫn 1,0 | Nhiều quality cùng dùng một URP Asset hoặc mapping sai. | Xem asset đang active và giá trị Render Scale của từng Quality Level. |
| UI chữ/reticle mờ sau khi giảm scale | UI bị compositing ở buffer thấp, upscaler làm nhòe hoặc Canvas/camera chưa tách đúng. | Kiểm render path, UI overlay, native pass và ảnh chụp bản build. |
| Bóng đổ biến mất khi xuống Low | Shadow Distance/Resolution hoặc Additional Lights quá thấp. | Điều chỉnh shadow riêng, ưu tiên tín hiệu gameplay cần bóng. |
| Cạnh cây/cỏ rung mạnh | Aliasing, alpha textures, TAA/AA/upscaler không phù hợp. | So AA, shader alpha, temporal stability và scale. |
| GPU time không giảm theo `s²` | Geometry/shadow/compute và chi phí cố định khác còn lớn. | Frame Debugger, GPU counters, đo từng render pass. |
| GPU timing luôn bằng 0 | Nền tảng không hỗ trợ hoặc Frame Timing Stats chưa bật. | Kiểm Player Settings/API, dùng profiler nền tảng; ghi unsupported. |
| Profile thay đổi qua lại liên tục | Dùng FPS từng frame, không có hysteresis/cooldown. | Đo p95 cửa sổ, threshold tách biệt, đếm cửa sổ liên tiếp. |
| Sau 15 phút FPS sụt | Thermal throttling, sustained power hoặc memory pressure. | So lượt chơi dài, nhiệt độ/điện năng và logs thiết bị. |
| Tăng quality gây hitch tại menu | Pipeline reconfiguration, shader compilation, reallocating textures. | Đổi ở loading/menu, chuẩn bị shader/asset hợp lý và đo spike. |
| Giảm resolution trên mobile cho kết quả lạ | `Screen.SetResolution` hành xử khác theo platform, native scaling hoặc fullscreen. | Phân biệt output resolution với internal Render Scale, kiểm build thực. |
| Memory không giảm dù scale thấp | Texture/asset, shadow/RT khác, history buffers và GPU alignment. | Xem Memory Profiler và số render targets đang tồn tại. |
| Scene URP làm việc nhưng HDRP không compile script | Dùng API `UnityEngine.Rendering.Universal` trong project không cài URP. | Tách asmdef/compile guard và code theo pipeline. |
| Game 2D pixel-art bị mờ | Non-integer upscale hoặc filter không đúng. | Pixel Perfect/point sampling/integer scaling theo thiết kế. |
| Mobile High chạy tốt trên một mẫu máy nhưng fail trên máy khác | GPU driver, thermal, RAM, resolution hoặc render features khác. | Test representative devices và cho người dùng tùy chọn hạ quality. |

## 14. Quy tắc triển khai trong GAME_UNITY

- **Đo GPU thật trước khi hạ scale:** có CPU-bound thì không hy sinh độ nét vô ích.
- **Phân biệt output, internal render và UI resolution:** `Screen.SetResolution`, URP Render Scale và Canvas Scaler không thay thế nhau.
- **Dùng phép tính `s²` để dự toán, không dùng nó đo FPS:** kích thước buffer chỉ là một phần GPU workload.
- **Quản lý quality thành profile có tên và được kiểm trên target:** ưu tiên URP Pipeline Assets/Quality Levels, không đoán bằng tên model.
- **Tối ưu từng yếu tố:** shadow, post effects, MSAA, HDR, scale và upscaler phải được thay có kiểm soát.
- **Tránh thay đổi cấu hình mỗi frame:** dùng hysteresis, cooldown, nhiều cửa sổ GPU time và fallback khi timing unavailable.
- **Giữ gameplay và UI đọc được:** reticle, telegraph, nút, chữ và vùng tương tác là tiêu chí bắt buộc.
- **Nghiệm thu bằng Player build:** GPU p95/p99, CPU, RAM, startup, chất lượng hình và sustained thermal trên nhiều thiết bị.

## Ghi nhớ

**Tối ưu độ phân giải không phải giảm toàn bộ hình ảnh đến khi FPS đẹp.** Render Scale giảm số pixel của một số pass theo **xấp xỉ bình phương của hệ số scale**; lợi ích GPU phụ thuộc workload và pipeline. Hãy tạo **mức chất lượng phù hợp thiết bị**, đo CPU/GPU bằng Player build, kiểm các thành phần UI/visual quan trọng và điều chỉnh theo profile hoặc adaptive policy có giới hạn. Một cấu hình chỉ đạt yêu cầu khi **hiệu năng ổn định, hình ảnh còn phục vụ gameplay và không vượt ngân sách bộ nhớ/nhiệt độ trên thiết bị đích**.
