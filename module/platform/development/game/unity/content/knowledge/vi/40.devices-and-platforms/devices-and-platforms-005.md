# Kiểm tra đồ họa, shader và API theo hệ điều hành trong Unity

Một Scene Unity dùng URP hiển thị đúng trong Editor trên Windows nhưng có vật thể **màu hồng** ở bản Android, hiệu ứng mặt nước bị mất trên iPhone và bóng đổ khác nhau giữa Direct3D với Vulkan. Cùng prefab, material và C# nhưng **hệ điều hành, GPU/driver, Graphics API, Render Pipeline, shader variant và định dạng texture** không nhất thiết giống nhau. Kiểm thử đồ họa đa nền tảng vì thế không chỉ là bấm **Build** rồi thấy ứng dụng mở được.

Bài thuộc chương **Thiết bị và nền tảng** của **GAME_UNITY**, module phát triển và phát hành trò chơi bằng Unity với Scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **xác định đúng cấu hình đồ họa của từng bản Player, phát hiện shader/material không tương thích, kiểm tra các đường render và thiết kế fallback**. Bài dùng một cảnh mẫu và những API Unity phổ biến; tên tùy chọn hoặc mức hỗ trợ có thể thay đổi theo **Unity version, URP/HDRP package, thiết bị và Graphics API**, nên phải kiểm chứng trên target thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **OS**, **Graphics API**, **Render Pipeline**, **shader model/capability**, **texture/render target format** và **GPU driver**.
2. Lập **ma trận thiết bị–API–chất lượng–Scene** đủ để phát hiện các lỗi đồ họa quan trọng mà không thử mọi tổ hợp vô hạn.
3. Thiết lập Graphics API cho từng build target và xác nhận **API thực sự đang chạy** bằng `SystemInfo.graphicsDeviceType`.
4. Kiểm tra khả năng hỗ trợ shader/material, compute, instancing và render texture, biết giới hạn của các phép kiểm tĩnh.
5. Phân biệt **shader không hỗ trợ**, **variant bị strip**, **asset không được đóng gói** và **render feature/pipeline sai**.
6. Đọc **Player log, Frame Debugger, Profiler và công cụ GPU nền tảng** để khoanh vùng lỗi hình ảnh.
7. Viết một diagnostic component C# và bộ quy tắc chọn tier **có thể unit test**.
8. Chạy smoke test trên Player build, nghiệm thu hình ảnh và chọn fallback không làm mất tín hiệu gameplay.

## 2. Một hình ảnh đi qua nhiều tầng tương thích

~~~text
Scene / GameObject / Mesh / Sprite / Material / Light
                       |
                       v
Shader source + keywords + material properties
                       |
               Shader variants/build stripping
                       |
                       v
Render Pipeline: Built-in / URP / HDRP
                       |
             Renderer, passes, render targets
                       |
                       v
Graphics API: Direct3D / Vulkan / Metal / OpenGL ...
                       |
                 GPU + driver + OS
                       |
                       v
              Player output trên màn hình
~~~

**Ba lỗi nhìn giống nhau có thể có nguyên nhân khác nhau:**

- Một material bị hồng vì **shader không được hỗ trợ, compile lỗi hoặc không tồn tại đúng biến thể**.
- Một hiệu ứng hoàn toàn không xuất hiện vì **Renderer Feature không được gắn vào URP Renderer** hoặc một pass bị vô hiệu trên profile chất lượng.
- Một texture có màu sai/đen vì **compression format, sRGB/Linear, HDR render target, precision hoặc shader sampling** không phù hợp.

Chỉ đổi Graphics API có thể làm triệu chứng thay đổi; điều đó **chưa đủ** để kết luận GPU hỏng. Cần ghi đầy đủ **build, chất lượng, API, tài nguyên và đường shader đang chạy**.

### 2.1. OS không quyết định một API duy nhất

| Nhóm thiết bị | Graphics API thường gặp trong Unity | Điều phải xác minh |
| --- | --- | --- |
| **Windows desktop** | Direct3D 11, Direct3D 12, Vulkan; một số cấu hình/version có tùy chọn khác. | GPU/driver, API được chọn, shader target, tính năng pipeline. |
| **Android** | Vulkan hoặc OpenGL ES 3.x tùy phiên bản Unity, driver và cấu hình Player. | Hỗ trợ thực tế trên GPU, fallback được đóng gói, texture compression, thermal. |
| **iOS/iPadOS** | Metal trên thiết bị Apple hiện đại. | Metal feature support, render target/compute, iOS version, device tier. |
| **macOS** | Metal là đường chính trên các bản Unity/macOS hiện đại. | Apple Silicon/Intel, shader và driver, profile quality. |
| **Linux desktop** | Vulkan/OpenGL Core theo bản Unity và cấu hình Player. | Driver, distro, window system và Graphics API được hỗ trợ. |
| **WebGL** | WebGL 2.0 trong các Unity version hiện đại hỗ trợ target này. | Trình duyệt, WebGL capability/extension, memory budget, giới hạn compute. |
| **Console/XR** | API/SDK hoặc XR runtime riêng theo nền tảng được cấp phép. | Tài liệu SDK của nền tảng, thiết bị thật, đường stereo/foveation. |

Bảng này là **định hướng lập kế hoạch**, không phải danh mục cam kết API ở mọi Unity release. Đặc biệt, không ép OpenGL ES cũ hoặc OpenGL Core vào target chỉ vì đã thấy trong một tutorial đời trước. Luôn kiểm **Platform Player Settings** của bản Unity đang dùng.

### 2.2. Render Pipeline khác Graphics API

`URP` và `HDRP` là kiến trúc render của Unity, **không phải** tên API của hệ điều hành. Ví dụ một URP build có thể dùng Direct3D trên Windows, Vulkan trên Android hoặc Metal trên iOS. Shader viết riêng cho Built-in Pipeline không tự trở thành shader URP chỉ bằng việc đổi API; material có thể bị hồng nếu shader không tương thích với Pipeline Asset/Renderer đang active.

| Lớp cần ghi trong báo cáo | Ví dụ |
| --- | --- |
| Build target + OS | Android, Windows x64, iOS hoặc WebGL. |
| Render Pipeline | Built-in, Universal Render Pipeline, High Definition Render Pipeline. |
| Graphics API runtime | `Vulkan`, `Direct3D11`, `Metal`... |
| Quality Level / Pipeline Asset | `MobileLow`, `MobileBalanced`, `DesktopHigh`. |
| GPU + driver | `SystemInfo.graphicsDeviceName` / `graphicsDeviceVersion`. |
| Shaders/materials | Danh sách các material quan trọng và keyword/render feature liên quan. |
| Texture/RT formats | ASTC/ETC2/BC và định dạng render target thực sự dùng. |

## 3. Chuẩn bị một ma trận kiểm tra có kiểm soát

Giả định game **ForestHarbor** có Scene `GraphicsSmoke` với nhân vật, nước, cây cỏ alpha-clipped, giao diện HUD, một VFX phát sáng và một đèn có bóng đổ. Game dùng **URP**, chạy trên Android/iOS và Windows. Mục tiêu là biết **đúng gì, sai gì, ở điều kiện nào**, không thử mọi biến thể ngẫu nhiên.

| Trường hợp | Thiết bị mục tiêu | API / pipeline | Quality | Lý do phải có |
| --- | --- | --- | --- | --- |
| **A1** | Android cấu hình thấp hỗ trợ target | OpenGL ES 3.x **nếu project/platform cho phép**; URP | MobileLow | Tìm giới hạn shader precision, instancing, RT/memory và fallback. |
| **A2** | Android Vulkan đại diện | Vulkan / URP | MobileBalanced | Bắt lỗi shader variant, driver và render pass Vulkan. |
| **A3** | Android mạnh | Vulkan / URP | MobileHigh | Kiểm HDR/AA/post effect và sustained GPU load. |
| **I1** | iPhone được hỗ trợ mức thấp | Metal / URP | MobileLow | Kiểm shader/format Metal, notch/UI và hiệu năng. |
| **I2** | iPad hoặc iPhone mạnh hơn | Metal / URP | MobileHigh | Kiểm shadow, post effects và khác biệt GPU thế hệ. |
| **W1** | Windows GPU tầm trung | Direct3D 11 / URP | Desktop | Baseline graphics và shader compile trên D3D11. |
| **W2** | Windows có hỗ trợ cấu hình thử | Direct3D 12 hoặc Vulkan / URP | Desktop | Phát hiện lỗi chỉ xảy ra trên API/driver khác. |

Đây là **ma trận minh họa**. Chỉ đưa một hàng vào gate release khi sản phẩm **thật sự hỗ trợ** tổ hợp đó. Nếu không hỗ trợ OpenGL ES ở Android target, đừng bắt tester cố chạy nó; thay bằng thiết bị/API hợp lệ. Với game có WebGL hoặc macOS, bổ sung hàng riêng và **build thực** cho từng target.

### 3.1. Mỗi hàng chạy cùng những bài kiểm tra

1. **Cold launch** vào Scene khởi động và `GraphicsSmoke`; không xuất hiện lỗi graphics device/unsupported shader.
2. Đổi **Quality Level** trong nhóm đã hỗ trợ; không bị thiếu Renderer Feature hoặc đổi shader sai.
3. Xoay camera quanh nhân vật/nước, đi vào vùng bóng đổ, nhìn VFX ở nền tối và sáng.
4. So **UI/HUD, alpha-clipping, shadow, transparency, particles, tone mapping và texture** với baseline được chấp thuận.
5. Lưu **screenshot/video, Player log, Graphics API và Quality Level thực tế**; không dùng ảnh Editor làm chân lý duy nhất.
6. Ghi **CPU/GPU p95, GPU frame timing nếu được hỗ trợ**, memory và điều kiện nhiệt, nhất là mobile.
7. Lặp kịch bản khi quay lại app từ background và sau chuyển Scene/loading nếu game thường làm vậy.

Không nhất thiết phải có screenshot pixel-perfect trên hai GPU khác nhau: **precision, color grading, AA, driver và temporal jitter** tạo chênh hợp lệ. Nên kết hợp ảnh để so **vùng quan trọng** và checklist thị giác; pixel-diff với ngưỡng quá chặt dễ tạo false positive.

## 4. Chọn và xác minh Graphics API

Trong **Player Settings > Other Settings > Rendering** của build target tương ứng (đường dẫn giao diện có thể thay đổi theo Unity version/Build Profiles), Unity có tùy chọn **Auto Graphics API** và danh sách API/ưu tiên được phép sử dụng.

### 4.1. Hai cách thử đúng

**Cách 1 — Auto Graphics API:** dùng lựa chọn tự động của Unity, nhưng **ghi lại API thực tế** trên từng thiết bị. Đây là lựa chọn phù hợp cho phần lớn lượt thử hành vi người dùng thực.

**Cách 2 — Chỉ định API để điều tra:** tạo build riêng chỉ chạy API cần test (nếu phiên bản Unity/platform hỗ trợ), giữ nguyên source, graphics settings và scene. So sánh lỗi trên đúng thiết bị/driver. Đây là cách tốt để tìm lỗi “chỉ có trên Vulkan” hay “chỉ có trên Direct3D 12”.

**Không giả định** thứ tự API cấu hình trong Editor đồng nghĩa API thực tế được thiết bị chọn. Nếu một API không hỗ trợ, có thể có fallback tùy cấu hình hoặc Player không mở được; phải đọc runtime log và test trên thiết bị.

### 4.2. Đường kiểm tra API ngay trong Player

Sử dụng `SystemInfo.graphicsDeviceType` (kiểu `UnityEngine.Rendering.GraphicsDeviceType`), `SystemInfo.graphicsDeviceName`, `SystemInfo.graphicsDeviceVersion` và `Application.platform`. Các giá trị là **thông tin runtime**, không phải chính sách bảo đảm feature. Ví dụ:

~~~text
Build       : ForestHarbor / Android / revision abc123
Runtime OS  : Android version ... (do SystemInfo.operatingSystem ghi)
Graphics API: Vulkan
GPU         : GPU model / driver string
Pipeline    : UniversalRenderPipelineAsset
Quality     : MobileBalanced
Scene       : GraphicsSmoke
Material    : WaterSurface -> shader supported?
HDR RT      : supported / not supported
Compute     : supported / not supported
~~~

Không ghi các chuỗi có thể chứa thông tin thiết bị nhạy cảm lên server analytics mà không có cơ sở thu thập và biện pháp bảo vệ phù hợp; dùng log cục bộ trong build chẩn đoán. Với thiết bị sản phẩm thật, tránh để diagnostic chạy nặng hoặc spam log mỗi frame.

## 5. Shader tương thích cần kiểm ở nhiều mức

Một shader có tên hợp lệ trong Project vẫn có thể không hiển thị đúng ở Player. Hãy chia vấn đề theo tầng:

| Tầng | Câu hỏi | Dấu hiệu |
| --- | --- | --- |
| **Nguồn shader** | HLSL/Shader Graph có cú pháp và pass phù hợp pipeline/API? | Compile error, shader fallback, material hồng. |
| **Shader target / precision** | Feature cần compute, geometry/tessellation, derivatives hoặc precision vượt khả năng thiết bị? | Không compile trên target, effect mất hoặc tính toán khác. |
| **Variants và keywords** | Biến thể thực sự dùng bởi material/runtime có được build giữ lại? | Editor đúng, Player mất đúng một kiểu bóng/VFX/material. |
| **Pipeline/Renderer Features** | Render pass tương ứng có chạy trong URP/HDRP và quality active? | Outline/water/SSAO không hiện dù shader có trong build. |
| **Texture/RenderTexture format** | GPU hỗ trợ định dạng sample/render/storage đang dùng? | Texture đen, banding, render target tạo lỗi. |
| **Backend/driver** | Compiler GPU và state API hoạt động đúng? | Lỗi chỉ xuất hiện Vulkan, Metal hoặc trên một GPU family. |

### 5.1. Shader keyword/variant: vì sao Editor đúng còn Player sai?

Unity có thể **strip các shader variant không được xác định là cần thiết** để giảm thời gian compile và kích thước build. Nếu gameplay bật keyword chỉ ở runtime mà pipeline build không thấy đường sử dụng, variant cần thiết có thể không tồn tại trong Player.

- Dùng `shader_feature_local` cho các keyword mà build có thể strip theo usage/material và mục tiêu giảm variant.
- Dùng `multi_compile` có chọn lọc khi cần bảo đảm nhiều biến thể runtime, nhưng nó có thể **làm số lượng variant tăng rất lớn**.
- Với shader sử dụng trong AssetBundle/Addressables remote, kiểm **build pipeline, dependency, material settings và content version** phù hợp với Player.
- Có thể dùng `Shader Variant Collection`, warmup hoặc cấu hình stripping, song **không** coi warmup tự sinh ra variant đã bị loại từ build.
- Shader Graph cũng có biến thể và yêu cầu pipeline/target; không bỏ qua bước kiểm variant chỉ vì người học không viết HLSL.

Ví dụ một shader có 4 nhóm keyword độc lập, mỗi nhóm 2 trạng thái: tối đa `2^4 = 16` tổ hợp logic trước khi xét pass, platform, light/shadow settings và các keyword hệ thống. Tăng thành 10 nhóm có thể tạo `2^10 = 1024` tổ hợp lý thuyết — không phải tất cả sẽ xuất hiện trong build, nhưng **bùng nổ tổ hợp** là lý do cần kiểm soát keyword.

### 5.2. Shader precision và khác biệt GPU

`float` và `half` trong HLSL/Shader Graph không phải lời hứa chính xác tuyệt đối như nhau trên mọi GPU/compiler. Chọn `half` để tiết kiệm register/bandwidth ở đường phù hợp, nhưng không dùng precision thấp cho tính toán world position, phép chia gần 0 hoặc những chỗ dễ gây banding/flicker nếu chưa test.

Với hiệu ứng phụ thuộc `ddx/ddy`, depth/normal buffers, MSAA hoặc screen-space textures, phải kiểm **Render Pipeline, camera settings và graphics API**. Lỗi “một API không vẽ outline” có thể do renderer thiếu depth texture hoặc render target không tương thích, không hẳn do HLSL sai.

## 6. C#: ghi nhận GPU, Graphics API và trạng thái material trên Player

Tạo file **`GraphicsCompatibilityProbe.cs`** trong mã runtime; đặt trên GameObject `GraphicsDiagnostics` của Scene test. Gán **đúng các material bắt buộc** từ Inspector, ví dụ Water, Foliage, Character, DamageTelegraph và UIIndicator. Không dùng `Shader.Find("tên shader")` làm cách duy nhất kiểm tra, vì shader được tìm động có thể không nằm trong Player build khi chưa được tham chiếu hoặc đưa vào cơ chế include phù hợp.

~~~csharp
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;

public sealed class GraphicsCompatibilityProbe : MonoBehaviour
{
    [SerializeField] private Material[] criticalMaterials;

    public bool TryValidateCriticalMaterials(out string report)
    {
        var errors = new List<string>();

        if (criticalMaterials == null ||
            criticalMaterials.Length == 0)
        {
            errors.Add("Chưa cấu hình criticalMaterials.");
        }
        else
        {
            for (int i = 0; i < criticalMaterials.Length; i++)
            {
                Material material = criticalMaterials[i];
                if (material == null)
                {
                    errors.Add("Material slot " + i + " bị null.");
                    continue;
                }

                Shader shader = material.shader;
                if (shader == null || !shader.isSupported)
                {
                    errors.Add(
                        material.name + ": shader không hỗ trợ/missing.");
                }
            }
        }

        report = errors.Count == 0
            ? "Critical materials: basic shader support PASS."
            : string.Join(" | ", errors);

        return errors.Count == 0;
    }

    [ContextMenu("Diagnostics/Log Graphics Capabilities")]
    public void LogReport()
    {
        var sb = new StringBuilder();
        var pipeline = GraphicsSettings.currentRenderPipeline;

        sb.AppendLine("Platform: " + Application.platform);
        sb.AppendLine("OS: " + SystemInfo.operatingSystem);
        sb.AppendLine("Graphics API: " +
            SystemInfo.graphicsDeviceType);
        sb.AppendLine("GPU: " + SystemInfo.graphicsDeviceName);
        sb.AppendLine("Driver/API info: " +
            SystemInfo.graphicsDeviceVersion);
        sb.AppendLine("Pipeline: " +
            (pipeline != null ? pipeline.name : "Built-in/no SRP asset"));
        sb.AppendLine("Quality: " +
            QualitySettings.names[QualitySettings.GetQualityLevel()]);

        sb.AppendLine("Compute shaders: " +
            SystemInfo.supportsComputeShaders);
        sb.AppendLine("GPU instancing: " +
            SystemInfo.supportsInstancing);
        sb.AppendLine("ARGBHalf RenderTexture: " +
            SystemInfo.SupportsRenderTextureFormat(
                RenderTextureFormat.ARGBHalf));

        // Kiểm tra theo FormatUsage, không chỉ nhìn tên GPU.
        bool halfFloatRt = SystemInfo.IsFormatSupported(
            GraphicsFormat.R16G16B16A16_SFloat,
            FormatUsage.Render);
        sb.AppendLine("RGBA16F render target: " + halfFloatRt);

        sb.AppendLine("ASTC 6x6 texture: " +
            SystemInfo.SupportsTextureFormat(
                TextureFormat.ASTC_6x6));

        bool materialsOk =
            TryValidateCriticalMaterials(out string detail);
        sb.AppendLine("Critical material probe: " +
            (materialsOk ? "PASS" : "FAIL"));
        sb.AppendLine(detail);
        Debug.Log(sb.ToString(), this);
    }
}
~~~

**Giới hạn quan trọng của đoạn mã:**

- `SystemInfo.graphicsDeviceType` là **Graphics API đang được Player sử dụng**, không phải danh sách mọi API có thể dùng trên GPU.
- `shader.isSupported` là kiểm tra khả năng hỗ trợ shader ở mức API/thiết bị, **không phải bằng chứng mọi keyword variant, texture, pass và Renderer Feature đều hiển thị chính xác**.
- `SystemInfo.IsFormatSupported(format, usage)` kiểm khả năng dùng format cho **mục đích Render**; không tự chứng minh mọi chuỗi post-processing hay MSAA với format đó hoạt động. Một số API/enum có khác biệt theo Unity version.
- `TextureFormat.ASTC_6x6` được truy vấn để biết hỗ trợ; file texture thực còn phụ thuộc **platform importer overrides, mipmaps, texture data/driver và bundle**.
- Không đưa thông tin hardware strings vào analytics mà không có nhu cầu và biện pháp bảo vệ dữ liệu; log một lần trong build chẩn đoán, không gọi trong `Update`.

### 6.1. Những điều phép probe không tự phát hiện

| Dấu hiệu không phát hiện đầy đủ bằng probe | Phép thử bổ sung |
| --- | --- |
| Variant chỉ thiếu khi keyword được bật trong combat | Kích hoạt đúng hành động/keyword runtime trong Player. |
| Shader được hỗ trợ nhưng nước/outline sai màu | Kiểm render pass/depth/normal/format và screenshot. |
| Shader compile thành công nhưng bóng đổ sai | Kiểm URP asset/renderer, shadow settings và lighting quality. |
| Texture bị giải nén fallback chiếm quá nhiều RAM | Kiểm import/build artifact và Memory Profiler trên thiết bị. |
| GPU driver crash chỉ khi dùng post-processing | Test GPU capture, Player log và API/quality kết hợp. |
| Game chạy trên API đúng nhưng FPS thấp | CPU/GPU profiling, thermal và render scale. |

**Cách triển khai hiệu quả:** probe cho **thông tin và phép chặn sơ bộ**; test vật thể render thật mới xác nhận hành vi. Không báo “đã tương thích mọi Graphics API” chỉ vì `TryValidateCriticalMaterials` trả `true`.

## 7. Ví dụ shader URP tối giản để kiểm đường render

Một shader unlit sử dụng texture màu và tint là **baseline nhỏ** để kiểm shader loading, material binding và pipeline. Nó không dùng compute, geometry shader, tessellation hoặc platform-specific extensions. Tạo shader ví dụ **`PortableUnlitURP.shader`**:

~~~shaderlab
Shader "GAME_UNITY/PortableUnlitURP"
{
    Properties
    {
        [MainTexture] _BaseMap("Base Map", 2D) = "white" {}
        [MainColor] _BaseColor("Color", Color) = (1,1,1,1)
    }

    SubShader
    {
        Tags
        {
            "RenderType" = "Opaque"
            "RenderPipeline" = "UniversalPipeline"
        }

        Pass
        {
            Name "Unlit"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_BaseMap);
            SAMPLER(sampler_BaseMap);

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                float4 _BaseColor;
            CBUFFER_END

            struct Attributes
            {
                float3 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionHCS =
                    TransformObjectToHClip(input.positionOS);
                output.uv = input.uv * _BaseMap_ST.xy +
                    _BaseMap_ST.zw;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half4 sampled = SAMPLE_TEXTURE2D(
                    _BaseMap, sampler_BaseMap, input.uv);
                return sampled * (half4)_BaseColor;
            }
            ENDHLSL
        }
    }
}
~~~

Đây là shader dành cho **URP có package tương ứng**. Không đưa trực tiếp vào Built-in hoặc HDRP rồi kỳ vọng render đúng. Nếu dự án thay URP version, đường include, tag và API/Shader Graph target có thể thay đổi: kiểm biên dịch trên **version thực của project**.

### 7.1. Thử shader mẫu đúng cách

1. Tạo **Material** `M_URPPortable` dùng shader `GAME_UNITY/PortableUnlitURP`.
2. Gán texture có màu/hoa văn dễ phân biệt (không chỉ texture trắng) và tint khác trắng.
3. Gắn material lên một cube/mặt phẳng trong `GraphicsSmoke`; lưu material thành asset để **Player build có tham chiếu tĩnh**.
4. Chạy trong Editor với URP; tiếp theo build **Android Vulkan, Android GLES nếu được hỗ trợ, iOS Metal và Windows D3D** theo ma trận của dự án.
5. So màu, hướng UV, hiện tượng hồng/đen, log compile và API đang chạy.
6. Thử riêng material nước, foliage và hiệu ứng có keyword; shader mẫu PASS không thay cho các shader thật.

**Mục tiêu kỹ thuật:** xác minh đường cơ bản `material → shader → URP renderer → Graphics API`. Nếu mẫu unlit hiển thị nhưng shader nước lỗi trên Vulkan, phạm vi điều tra thu hẹp vào **shader nước/variant/format/feature** thay vì toàn bộ pipeline.

## 8. Capability-based fallback thay vì đoán theo tên hệ điều hành

Một quy tắc yếu là “Android thì tắt compute, iOS thì bật hết, Windows thì High”. Thực tế **cùng OS có nhiều GPU/driver** và không phải mọi điện thoại hỗ trợ tính năng ngang nhau. Tốt hơn là:

1. Dùng **bản build đã chọn Graphics API hợp lệ** cho target.
2. Truy vấn capability phục vụ tính năng **thực sự cần**, chẳng hạn compute hoặc HDR render target.
3. Có **quality/feature profile đã QA** cho trường hợp thiếu tính năng.
4. Cho phép người chơi hạ chất lượng hoặc app chọn mode an toàn khi thiết bị nóng/yếu.
5. Không tắt các yếu tố truyền đạt gameplay quan trọng chỉ để tránh một hiệu ứng nặng.

### 8.1. Quy tắc thuần C# có thể kiểm thử

Tạo **`GraphicsTierRules.cs`** trong mã runtime. Đây là một **policy minh họa** cho dự án mẫu: tier Basic vẫn dùng những tính năng mà Unity Player cần để chạy; tier Standard yêu cầu instancing; tier Enhanced yêu cầu thêm compute và render target half-float. **Nó không phải bộ chứng nhận GPU hoặc bắt buộc cho mọi URP game.**

~~~csharp
public enum GraphicsTier
{
    Basic,
    Standard,
    Enhanced
}

public struct GraphicsCapabilitySnapshot
{
    public bool SupportsInstancing;
    public bool SupportsCompute;
    public bool SupportsHalfFloatRenderTarget;
}

public static class GraphicsTierRules
{
    public static GraphicsTier Recommend(
        GraphicsCapabilitySnapshot capabilities)
    {
        if (!capabilities.SupportsInstancing)
            return GraphicsTier.Basic;

        if (capabilities.SupportsCompute &&
            capabilities.SupportsHalfFloatRenderTarget)
        {
            return GraphicsTier.Enhanced;
        }

        return GraphicsTier.Standard;
    }
}
~~~

Với một game không sử dụng compute cho hiệu ứng nào, việc compute không được hỗ trợ **không làm game tự động hỏng**; nó chỉ khiến rule này **không chọn Enhanced**. Nếu game cần compute để chạy một cơ chế bắt buộc, phải thiết kế **CPU fallback hoặc thông báo thiết bị không được hỗ trợ**, không chỉ đổi một tên quality.

### 8.2. Chọn Quality Level bằng tên được cấu hình

Tạo **`GraphicsTierBootstrap.cs`** trong Scene khởi động. Trong Project Settings, tạo Quality Levels tên `Basic`, `Standard`, `Enhanced` và gán các **URP Pipeline Assets/renderer settings tương ứng**. Các tên trong ví dụ là hợp đồng của dự án, không phải Quality Levels Unity có sẵn.

~~~csharp
using UnityEngine;
using UnityEngine.Experimental.Rendering;

public sealed class GraphicsTierBootstrap : MonoBehaviour
{
    [SerializeField] private string basicQuality = "Basic";
    [SerializeField] private string standardQuality = "Standard";
    [SerializeField] private string enhancedQuality = "Enhanced";

    private void Start()
    {
        var capabilities = new GraphicsCapabilitySnapshot
        {
            SupportsInstancing = SystemInfo.supportsInstancing,
            SupportsCompute = SystemInfo.supportsComputeShaders,
            SupportsHalfFloatRenderTarget =
                SystemInfo.IsFormatSupported(
                    GraphicsFormat.R16G16B16A16_SFloat,
                    FormatUsage.Render)
        };

        GraphicsTier tier =
            GraphicsTierRules.Recommend(capabilities);

        string qualityName = tier == GraphicsTier.Enhanced
            ? enhancedQuality
            : tier == GraphicsTier.Standard
                ? standardQuality
                : basicQuality;

        if (!TrySetQuality(qualityName))
            Debug.LogError(
                "Thiếu Quality Level đã cấu hình: " + qualityName);
    }

    private static bool TrySetQuality(string qualityName)
    {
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

**Cần ghi rõ bốn giới hạn:**

- `TrySetQuality` đổi level trong hệ Quality của Unity. Nó **không tự tạo pipeline assets**, không sửa Renderer Feature thiếu và không thay một tính năng độc lập do code riêng quản lý.
- `applyExpensiveChanges: true` có thể làm render targets/pipeline settings thay đổi và tạo hitch. Áp profile ở **menu/loading** hoặc thời điểm an toàn, **không** gọi mỗi frame.
- Đây là **policy khả năng tính năng**, không phải policy tốc độ. GPU hỗ trợ compute vẫn có thể chạy chậm; cần benchmark và cho phép hạ quality.
- Nếu dùng Built-in/HDRP, mapping chất lượng và tính năng phải điều chỉnh cho pipeline đó; **không** dùng tên `Enhanced` làm cam kết một Shader Graph HDRP hoạt động trên tất cả target.

### 8.3. Kiểm thử EditMode cho policy

Tạo **`GraphicsTierRulesTests.cs`** trong EditMode Test Assembly có reference tới runtime assembly:

~~~csharp
using NUnit.Framework;

public sealed class GraphicsTierRulesTests
{
    [Test]
    public void NoInstancing_ChoosesBasic()
    {
        var caps = new GraphicsCapabilitySnapshot
        {
            SupportsInstancing = false,
            SupportsCompute = true,
            SupportsHalfFloatRenderTarget = true
        };

        Assert.AreEqual(
            GraphicsTier.Basic, GraphicsTierRules.Recommend(caps));
    }

    [Test]
    public void InstancingWithoutCompute_ChoosesStandard()
    {
        var caps = new GraphicsCapabilitySnapshot
        {
            SupportsInstancing = true,
            SupportsCompute = false,
            SupportsHalfFloatRenderTarget = true
        };

        Assert.AreEqual(
            GraphicsTier.Standard, GraphicsTierRules.Recommend(caps));
    }

    [Test]
    public void FullCapability_ChoosesEnhanced()
    {
        var caps = new GraphicsCapabilitySnapshot
        {
            SupportsInstancing = true,
            SupportsCompute = true,
            SupportsHalfFloatRenderTarget = true
        };

        Assert.AreEqual(
            GraphicsTier.Enhanced, GraphicsTierRules.Recommend(caps));
    }

    [Test]
    public void WithoutHalfFloatRT_ChoosesStandard()
    {
        var caps = new GraphicsCapabilitySnapshot
        {
            SupportsInstancing = true,
            SupportsCompute = true,
            SupportsHalfFloatRenderTarget = false
        };

        Assert.AreEqual(
            GraphicsTier.Standard, GraphicsTierRules.Recommend(caps));
    }
}
~~~

NUnit xác minh **quy tắc lựa chọn**, không chứng minh một material, renderer hay post effect cụ thể hoạt động trên Metal/Vulkan. Kể cả tier Basic cũng cần **Player smoke trên các thiết bị tối thiểu**. Các tính năng bắt buộc phải có **test hoặc fallback cụ thể**, không được hợp thức hóa việc thiếu shader quan trọng bằng cách tự chọn tier thấp.

## 9. RenderTexture, texture compression và color space theo thiết bị

Nhìn một shader được hỗ trợ chưa đủ. Có những hệ hiệu ứng dùng **HDR render target**, depth texture, texture array, compute buffer hoặc compressed texture mà target cụ thể không hỗ trợ hoặc hỗ trợ với giới hạn.

### 9.1. Texture import khác độ phân giải màn hình

| Yếu tố | Tác động | Kiểm trên thiết bị |
| --- | --- | --- |
| **Texture compression** | ASTC, ETC2, BC và các định dạng khác có mức hỗ trợ khác nhau. | Import override và file trong build thực; không chỉ nhìn Inspector Editor. |
| **sRGB/Linear** | Quyết định cách sample/ghi dữ liệu màu. | Màu UI, albedo, lighting/tone mapping; normal map không xử lý như color texture. |
| **HDR RenderTexture** | Độ chính xác/biên độ dải sáng và bandwidth. | `IsFormatSupported` với `FormatUsage.Render` và pass thật, fallback LDR. |
| **Depth/Stencil texture** | Cần cho shadow, outline, SSAO hoặc screen-space effects. | Camera/URP renderer có cấp depth và format phù hợp. |
| **MSAA** | Nhiều mẫu mỗi pixel, tăng chi phí/khả năng tương thích buffer. | Chạy đúng renderer/format/AA sample settings trên API. |
| **Texture array / compute buffer** | Cần cho một số shader, instancing hoặc custom VFX. | Capability, shader compilation, buffer operations trong Player. |
| **Read/Write Enabled** | Có thể giữ bản dữ liệu texture/mesh phía CPU và tăng RAM. | Memory Profiler trên target sau load/unload. |

**Ví dụ tình huống:** một hiệu ứng bloom trước đây dùng `RenderTextureFormat.ARGBHalf`. Nếu `SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.ARGBHalf)` trả `false`, đội phát triển không nên cố tạo RenderTexture rồi hy vọng GPU tự xử lý. Có thể chuyển sang profile **LDR** hoặc định dạng khác **được shader, pass và thiết kế hình ảnh kiểm chứng**. Ngay cả khi trả true, vẫn phải thử pipeline thật vì render target có thể liên quan MSAA, UAV hoặc giới hạn API khác.

### 9.2. Vì sao compression format có thể gây lỗi chỉ trên một nền tảng?

Một texture có thể được đóng gói khác nhau cho Android, iOS và desktop. Khi format mong muốn không hỗ trợ trên GPU, Unity/driver có thể sử dụng cơ chế fallback/transcode tùy nền tảng và importer. Hậu quả có thể là **khác màu, mất chi tiết, bộ nhớ tăng hoặc thời gian tải dài**, không nhất thiết hiện material hồng.

Để kiểm:

1. Chụp **platform import settings** của texture đại diện: format, Max Size, mipmaps, sRGB flag.
2. Build **đúng target** và kiểm texture/content thực sự có mặt trong Player/AssetBundle.
3. Dùng `SystemInfo.SupportsTextureFormat` làm **tín hiệu capability**, không coi là xác nhận importer đã chọn format đó.
4. Dùng **Memory Profiler** hoặc GPU tool nếu memory tăng ngoài dự kiến; so khác biệt chính xác ở cùng Scene và level chất lượng.
5. Kiểm normal maps, UI sprites, alpha textures và hiệu ứng transparency riêng; có alpha channel không có nghĩa texture được import theo một đường duy nhất.

### 9.3. Linear/Gamma, HDR và upscaling

Sai khác hình ảnh giữa API có thể bắt nguồn từ **Color Space**, render target formats và post-processing hơn là shader compile. Một cảnh có lighting/tone mapping theo Linear sẽ không tương đương hoàn toàn với Gamma. Không nên đổi Color Space chỉ để “chữa” một material tối trên Android mà chưa tìm được chỗ sai.

Với URP/HDRP, còn kiểm **Render Scale, upscaling, AA, camera stacking, renderer, HDR output** theo mức hỗ trợ. FSR/DLSS và những upscaler khác có yêu cầu pipeline/hardware/version khác nhau; **không dùng một nhánh đồ họa duy nhất cho mọi OS**. Khi giảm render scale, cảnh 3D có thể rẻ hơn nhưng HUD/reticle/telegraph trở nên mờ; tiêu chí thị giác vẫn là một phần của kiểm thử nền tảng.

## 10. Tìm nguyên nhân khi Player khác Editor

Áp dụng trình tự **từ ngoài vào trong** để tránh mất thời gian sửa shader khi lỗi thực tế là asset không có trong build.

~~~text
Player xuất hiện material hồng / effect sai
                |
                v
Có đúng build revision, target, graphics API?
                |
                v
Shader và Material có nằm trong Player/content build?
           /                      \
         Không                     Có
          |                        |
          v                        v
 Kiểm dependency/stripping     Shader.isSupported ?
                                       |
                            +----------+----------+
                            |                     |
                          False                  True
                            |                     |
                            v                     v
                   Kiểm API/target       Đúng keywords/variants?
                                                |
                                                v
                                   Đúng Renderer/RT/depth/pass?
                                                |
                                                v
                                    GPU capture + shader debug
~~~

### 10.1. Đọc Player log trước khi sửa code

Tìm lỗi compile shader, keyword không nhận diện, render texture unsupported, missing asset/reference hoặc render pipeline asset sai. Đối chiếu thời điểm lỗi với Scene và material cụ thể. Nếu log cho thấy shader không compile trên API đang dùng, thử Shader Inspector/compile diagnostics đúng target, không chỉ bấm Reimport toàn Project và kỳ vọng hết lỗi.

**Nếu không có log rõ:** dùng một material URP unlit đơn giản (mục 7) để xác nhận pipeline; sau đó lần lượt bật texture, alpha clipping, normal mapping, additional lights, shadows, post-processing và keywords. Mỗi lần thay **một yếu tố** và lưu ảnh/log để thấy thay đổi gây ra lỗi.

### 10.2. Frame Debugger và GPU Frame Capture

**Unity Frame Debugger** giúp xem danh sách draw calls, thứ tự passes, render targets và thông tin shader/material được Unity submit. Đặc biệt hữu ích để trả lời:

- Renderer có **gửi draw** cho object không? Object có bị culling/layer/camera mask loại?
- Draw call dùng **material/pass nào**?
- Render target/depth texture của pass có đúng kích thước và cấu hình?
- Outline/water/custom renderer feature có xuất hiện trong frame?
- Một object có đang bị pass sau ghi đè hoặc alpha blending khiến vô hình?

Frame Debugger **không phải GPU timing tool duy nhất**. Để điều tra lỗi chỉ xảy ra trên driver/API, dùng công cụ phù hợp:

| Nền tảng | Công cụ có thể hữu ích | Ghi chú |
| --- | --- | --- |
| Android Vulkan/GLES | Android GPU Inspector, RenderDoc nếu API/device/app cho phép, Unity Profiler. | Capture và counters phụ thuộc driver/GPU/API. |
| iOS/macOS Metal | Xcode GPU Frame Capture, Instruments, Unity Profiler. | Cần build và thiết bị/hệ phát triển phù hợp. |
| Windows Direct3D/Vulkan | RenderDoc, PIX cho Direct3D khi phù hợp, vendor profilers. | Không mặc định mọi tool hỗ trợ mọi backend. |
| WebGL | Browser developer tools/WebGL diagnostics và Unity Player logs. | Giới hạn API/trình duyệt có thể khác native Player. |

Không so GPU time đo bằng hai công cụ có cách tính khác nhau rồi gọi một cái “nhanh hơn” nếu chưa đối chiếu phương pháp đo. Với mobile, kiểm thời gian **sustained** sau khi thiết bị nóng lên; một lỗi shader cũng có thể chỉ xuất hiện khi Quality Level thay đổi trong lúc gameplay.

### 10.3. Bảng dấu hiệu và suy luận đúng

| Triệu chứng | Giả thuyết ưu tiên | Kiểm nhanh |
| --- | --- | --- |
| Vật thể hồng **chỉ ở Player** | Shader/variant không included hoặc compile fail, pipeline khác. | Log compile, build shader usage, material và keywords runtime. |
| Chỉ một keyword làm material hồng | Variant thiếu hoặc tổ hợp không được hỗ trợ. | Kiểm `shader_feature`/`multi_compile`, stripping và keyword state. |
| Object vô hình nhưng shader báo supported | Camera mask, culling, alpha/depth, pass thiếu. | Frame Debugger và renderer setup. |
| Texture đen trên một nhóm Android | Compression/render texture format/sampling hoặc driver. | Import override, `SystemInfo`, capture GPU. |
| Outline mất trên Metal | Depth/normal texture, renderer feature, format/precision khác. | URP Renderer/Camera settings, pass và shader diagnostics. |
| Màu lệch toàn Scene | Color Space/HDR/tone mapping/output colorspace. | So graphics settings, color pipeline và ảnh tham chiếu. |
| Mobile Low vẫn quá tải GPU | Shader overdraw, resolution, shadow, post-processing, bandwidth. | GPU Profiler/Frame Timing, render scale A/B. |
| Android Vulkan crash nhưng GLES chạy | Lỗi driver/API-specific hoặc shader/RT feature. | Giữ cùng source/settings, so logs/capture trên thiết bị. |
| Desktop D3D11 đúng nhưng D3D12 lỗi | Shader compiler/state hoặc khác biệt renderer/driver. | Build riêng mỗi API, so pass/resource/driver. |
| WebGL khởi động nhưng shader không hoạt động | WebGL restrictions, unavailable compute/format, build packaging. | Test browser thực và dùng path fallback phù hợp. |

**Không chọn “tắt Vulkan cho tất cả máy Android” chỉ dựa trên một lỗi đơn lẻ.** Khi gặp lỗi cụ thể do driver, có thể cần hạn chế API cho các thiết bị liên quan theo chính sách sản phẩm, nhưng phải cân nhắc tác động tới hiệu năng, shader support, QA matrix và đường fallback đã được thử.

## 11. PlayMode smoke test và giới hạn của automation

Tạo Scene `GraphicsSmoke` có `GraphicsCompatibilityProbe` và đầy đủ material test đã gắn Inspector. Thêm vào danh sách Scene của **Build Settings/Build Profiles** được sử dụng khi chạy test.

Tạo **`GraphicsSmokePlayModeTests.cs`** trong PlayMode Test Assembly:

~~~csharp
using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

public sealed class GraphicsSmokePlayModeTests
{
    [UnityTest]
    public IEnumerator CriticalMaterials_ReportBasicSupport()
    {
        AsyncOperation operation = SceneManager.LoadSceneAsync(
            "GraphicsSmoke", LoadSceneMode.Single);

        Assert.IsNotNull(operation);
        while (!operation.isDone)
            yield return null;

        // Cho các MonoBehaviour Start/renderer khởi tạo.
        yield return null;

        GraphicsCompatibilityProbe probe =
            Object.FindObjectOfType<GraphicsCompatibilityProbe>();
        Assert.IsNotNull(probe, "Thiếu GraphicsCompatibilityProbe.");

        bool ok =
            probe.TryValidateCriticalMaterials(out string report);
        Assert.IsTrue(ok, report);
        probe.LogReport();
    }
}
~~~

Ở những Unity version mới, `Object.FindObjectOfType<T>()` có thể được đánh dấu deprecated và thay bằng `Object.FindFirstObjectByType<T>()`; chọn đúng API của dự án.

### 11.1. Smoke test này thực sự chứng minh điều gì?

- Có thể tải Scene kiểm tra trong môi trường chạy test.
- Diagnostic component tồn tại và danh sách **material quan trọng** không trống.
- Shader gắn với các material đó **báo supported ở API/device đang chạy**.
- Report có Graphics API, GPU, pipeline, quality và khả năng compute/RT cơ bản.

**Nó chưa chứng minh:**

- Player chứa đúng **mọi runtime shader variant** khi vào combat.
- Pixel của shader thật sự đúng trên màn hình ở các góc nhìn/lighting cụ thể.
- Texture format/RenderTexture format có hiệu năng hoặc nội dung đúng trong mọi pass.
- Build Android/iOS/macOS/WebGL đều chạy, nếu test mới chỉ chạy trong Editor.
- GPU ổn định sau 20 phút hoặc không bị driver reset.

Do đó cần **bước manual/device visual smoke**. Nếu dự án có automated screenshot tests, kiểm ảnh theo vùng/mask và ngưỡng phù hợp; đừng coi khác biệt chống răng cưa nhỏ là lỗi chắc chắn trong mọi API.

### 11.2. Không dùng Editor Test Runner thay cho Player smoke

Một PlayMode test chạy trong Editor trên Windows có thể chỉ thử **Direct3D** của Editor. Nó không thể kết luận Metal hoặc Vulkan đã PASS. Nếu pipeline CI có khả năng chạy Player tests trên thiết bị/farm, hãy chạy cùng fixture trên đúng build target. Nếu không, bảo đảm checklist thiết bị được thực hiện và có evidence.

Khi **build** có lỗi compile/shader variant, có thể chưa đến được `GraphicsSmoke` để chạy assertions. Hệ thống CI phải xem **compile/build failure là FAIL**, không đợi test có số lượng failure lớn hơn 0 mới chặn release.

## 12. Chuẩn hóa quy trình build và báo cáo theo nền tảng

### 12.1. Một build không đại diện cho toàn bộ ma trận

Nếu game phát hành trên Windows, Android và iOS, phải có **build riêng cho từng target**. Đổi `Development Build` hay `Graphics API` có thể làm kết quả thay đổi; cần lưu **manifest kiểm thử** để biết ảnh chụp thuộc bản nào.

~~~text
1. Source revision + Unity/URP/Burst/Shader Graph versions
                      |
                      v
2. Import và compile shader/material theo target
                      |
                      v
3. Build Player + Addressables/AssetBundles nếu dùng
                      |
                      v
4. Chạy trên thiết bị/API/Quality đã xác nhận
                      |
                      v
5. Ghi Player log + SystemInfo + screenshots + GPU timings
                      |
                      v
6. So visual/capability với acceptance criteria
                      |
          +-----------+-----------+
          |                       |
       PASS/Go                FAIL/No-Go
          |                       |
          v                       v
  Tiếp tục release      Có rule code/asset/driver để sửa
~~~

Nếu content được build qua Addressables, **Player và remote content phải khớp phiên bản shader/pipeline**. Không kết luận shader bị lỗi chỉ từ việc download một bundle được biên dịch bằng cấu hình pipeline/Unity khác mà không kiểm quy trình content build.

### 12.2. Bảng báo cáo có thể truy xuất nguồn gốc

| Trường cần lưu | Ví dụ minh họa |
| --- | --- |
| Revision, Unity/URP version | `rev-abc123 / Unity <version> / URP <version>` |
| Target, OS | `Android / OS version X` |
| GPU/driver/API | `GPU model / driver / Vulkan` |
| Quality/Pipeline/Renderer | `MobileBalanced / URP_Mobile.asset / Forward Renderer` |
| Scene, camera path | `GraphicsSmoke / Path_WaterGate` |
| Shader/keywords | `WaterSurface / FOAM_ON / REFLECTIONS_OFF` |
| Texture/RT formats | `ASTC 6×6 / RGBA16F nếu được hỗ trợ` |
| Kết quả hình ảnh | `Water: FAIL — hồng; Character: PASS; HUD: PASS` |
| Hiệu năng | `GPU p95, CPU p95, FPS cap, memory, thermal` |
| Evidence | `Player log, screenshot/video, GPU capture, issue ID` |

**Không gán giá trị GPU/driver theo giả định từ tên thiết bị**. Ghi chuỗi mà Player log ra và đánh dấu các mục không được công cụ hỗ trợ là `N/A`; thiếu timing không phải GPU time bằng 0.

### 12.3. Chọn tiêu chí Go/No-Go

| Phát hiện | Ví dụ quyết định |
| --- | --- |
| Shader của nhân vật chính hoặc dấu hiệu tấn công bị hồng/mất | **No-Go** cho target đó, dù FPS ổn. |
| Material trang trí mất hiệu ứng phụ, đã có fallback được duyệt | Có thể **Go** nếu visual QA/thiết kế đồng ý và đã test. |
| Player chỉ chạy trên API khác nhưng API phát hành đã được cấu hình/test | Có thể Go cho **cấu hình hỗ trợ được tuyên bố**, không tuyên bố hỗ trợ cả API lỗi. |
| Format HDR không hỗ trợ mà không có fallback | **No-Go** cho profile đòi HDR; chuyển profile nếu đã QA. |
| Camera/HUD không đọc được vì scale/upscaler | **No-Go** cho thiết bị/quality đó. |
| Không có Player log/capture và không tái hiện được | **Chưa đủ bằng chứng PASS**; cần điều tra hoặc đánh dấu chưa kiểm. |

Trong thực tế, không phải mọi lỗi hình ảnh đều là blocker giống nhau; ưu tiên theo **khả năng chơi, số thiết bị bị ảnh hưởng, tần suất xuất hiện và mức độ sửa có rủi ro**. Nhưng các vấn đề làm mất phản hồi gameplay, mục tiêu, UI quan trọng hoặc crash/driver reset không nên được bỏ qua.

## 13. Bài thực hành: tìm lỗi shader nước theo Graphics API

### Đề bài

Nhóm đang kiểm game **ForestHarbor** dùng **URP** với Scene `GraphicsSmoke`. Cảnh có nhân vật, mặt nước `WaterSurface`, cây cỏ `Foliage`, hiệu ứng boss `DamageTelegraph`, HUD, bóng và một cube dùng `M_URPPortable`. Những dữ liệu bên dưới **chỉ là tình huống giả định để học cách điều tra**, không phải số đo thiết bị thật.

| Mẫu thử | API / quality | Kết quả ghi nhận giả định |
| --- | --- | --- |
| **A**: Windows | Direct3D 11 / Desktop | Tất cả material đúng, không có lỗi shader. |
| **B**: Android máy 1 | Vulkan / MobileBalanced | `WaterSurface` bị hồng, nhân vật/HUD và shader unlit mẫu đúng. |
| **C**: Android máy 1 | OpenGL ES 3.x / MobileBalanced *nếu target hỗ trợ* | Water đúng nhưng GPU p95 cao hơn B trong phép thử. |
| **D**: iPhone | Metal / MobileHigh | Water hiển thị, nhưng custom outline mất khi HDR/post effects bật. |
| **E**: Android máy 2 | Vulkan / MobileLow | Water đúng, alpha-clipped foliage có đường biên rung mạnh. |

Yêu cầu làm đúng **một case lỗi** rồi mới chuyển sang case khác:

1. Tạo `GraphicsSmoke`, gắn `GraphicsCompatibilityProbe` và điền đủ năm material quan trọng trong Inspector.
2. Đọc `Application.platform`, `SystemInfo.graphicsDeviceType`, GPU/driver và `GraphicsSettings.currentRenderPipeline` trên mỗi Player; không suy theo tên máy.
3. Tạo `M_URPPortable` bằng shader mẫu mục 7, đặt cạnh WaterSurface để phân biệt lỗi shader nước với lỗi pipeline chung.
4. Tái hiện **A và B** với cùng revision, camera, material state, keywords và quality. Lưu Player log, hình ảnh và kết quả `shader.isSupported`.
5. Với **B**, kiểm shader nước có được include/compile và variant bật đúng trong Player không; kiểm texture/RT, URP renderer/pass và các lỗi chỉ trên Vulkan.
6. Với **C**, nếu OpenGL ES được game hỗ trợ, đo **GPU p95/thermal** trước khi xem đây là fallback đáng dùng; không đổi API cho tất cả máy chỉ vì Water hết hồng.
7. Với **D**, kiểm custom Renderer Feature, camera depth/normal, HDR RT format, pass injection point và capture Metal; không vội viết lại toàn shader.
8. Với **E**, so alpha clipping, texture import, MSAA/AA và Render Scale trên Player; kiểm hiệu ứng rung/nhấp nháy khi camera di chuyển, không chỉ ảnh tĩnh.
9. Chạy `GraphicsTierRulesTests` và `GraphicsSmokePlayModeTests`. Ghi rõ **EditMode PASS không chứng minh GPU render đúng**; Player testing và visual QA vẫn bắt buộc.
10. Viết bảng quyết định **Go/No-Go** cho từng target/profile với issue owner, bằng chứng và hướng fallback.

### Câu hỏi tự đối chiếu

| Câu hỏi | Đáp án gợi ý |
| --- | --- |
| Android và Windows đều dùng URP; có chắc cùng Graphics API? | **Không**; URP là Render Pipeline, còn D3D/Vulkan/Metal/GLES là Graphics API. |
| Shader unlit mẫu đúng nhưng nước hồng chỉ trên Vulkan; nên tìm đâu? | Shader nước/variant/target compile, texture/RT và renderer/pass đặc thù; pipeline cơ bản có vẻ hoạt động. |
| `shader.isSupported == true` có xác nhận mọi keyword runtime tồn tại? | **Không**, phải kích hoạt biến thể trong Player và kiểm stripping/build. |
| Material thiếu chỉ trong AssetBundle remote, nên xem gì? | Content build, shader dependencies/variants, phiên bản bundle và pipeline của Player. |
| `SystemInfo.supportsComputeShaders == true` có bảo đảm compute pass chạy nhanh? | **Không**; capability không thay thế timing và kiểm pass thực. |
| Format có hỗ trợ sampling có chắc làm render target được không? | **Không**; kiểm đúng `FormatUsage.Render` và việc tạo/dùng trong pass thực. |
| Foliage rung khi camera di chuyển; ảnh tĩnh có đủ kiểm không? | **Không**; cần so temporal aliasing/AA trong video hoặc gameplay. |
| Outline mất trên Metal nhưng shader supported; có thể do đâu? | Depth/normal buffers, camera/Renderer Feature, injection order, RT format hoặc driver/API differences. |
| Có nên đặt MobileHigh mặc định cho mọi iPhone vì dùng Metal? | **Không**; các thế hệ GPU, độ phân giải màn hình và nhiệt khác nhau. |
| GLES trên một máy giúp Water hiện lại; có thể tuyên bố Vulkan không dùng được trên Android? | **Không**; phải xác định phạm vi driver/API và chính sách hỗ trợ. |
| Đã PASS EditMode và Editor PlayMode trên Windows; iOS đã PASS chưa? | **Chưa**; cần Player Metal trên thiết bị iOS mục tiêu. |
| Shader boss telegraph mất nhưng FPS đạt 60; có Go? | **Không**, đây là tín hiệu gameplay quan trọng. |

### Kết luận mẫu của người kiểm thử

Với **B**, xác minh trước **variant/compile shader Water** vì shader unlit và các material khác vẫn hoạt động. Nếu nguyên nhân là shader keyword bị strip, sửa build inclusion/variant policy rồi test lại trên **Vulkan của cùng thiết bị**. Nếu là lỗi driver/API đặc thù, dùng fallback đã kiểm chứng và đánh dấu phạm vi thiết bị. Với **D**, điều tra **Renderer Feature, depth/normal và HDR** trên Metal; với **E**, kiểm chất lượng chuyển động/AA của alpha foliage. **Không gộp cả ba thành một lỗi “đồ họa mobile”** vì cơ chế và chủ sở hữu có thể khác.

## 14. Những sai lầm thường gặp khi kiểm thử đồ họa đa nền tảng

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ thử trên Editor PC | Bỏ sót compile/format/driver issues trong Player. | Build và chạy đúng device/API/quality matrix. |
| Coi OS là Graphics API | Chẩn đoán sai khi một Android chạy Vulkan, máy khác GLES. | Log `SystemInfo.graphicsDeviceType` trên runtime. |
| Coi URP shader chạy được trong HDRP | Material/pass không tương thích pipeline. | Chọn shader/Shader Graph target theo pipeline. |
| Coi `isSupported` là ảnh đúng | Bỏ sót missing variant, renderer feature và resource lỗi. | Test keywords/render path và so screenshot. |
| Dùng `Shader.Find` làm dependency duy nhất | Shader có thể bị loại khỏi Player build. | Tham chiếu material asset hoặc include/variant policy rõ. |
| Thêm mọi keyword vào `multi_compile` để chữa lỗi | Bùng nổ shader variants/build time. | Tổ chức keyword/stripping có kiểm soát. |
| Không phân biệt RenderTexture format usage | Shader compile nhưng pass đọc/ghi RT lỗi. | Check render target capability và thử pass thật. |
| Cho mọi thiết bị mặc định quality High | GPU quá tải hoặc RT/compute không hỗ trợ. | Capability probe + profile đã QA + performance gate. |
| Chỉ so FPS trung bình | Bỏ qua p95/p99, thermal và UI khó đọc. | Benchmark có kiểm soát và visual criteria. |
| Đổi API, shader, AA và lighting cùng lúc | Không xác định nguyên nhân cải thiện/lỗi. | Thay một biến ở mỗi lượt A/B. |
| Thấy Vulkan lỗi liền tắt Vulkan cho tất cả | Mất khả năng/performance ở thiết bị Vulkan tốt. | Khoanh vùng GPU/driver, đánh giá fallback. |
| So hình pixel-perfect trên hai GPU khác nhau | False positive do AA/precision/tonemapping. | So vùng, mức dung sai và tiêu chí gameplay. |
| Quên remote content version | Build mới tải variant/material của build cũ. | Quản lý release Player + Addressables đồng bộ. |
| Dùng diagnostic spam `Debug.Log` mỗi frame | Nhiễu CPU, allocations và log file. | Ghi một lần ở startup/khi đổi profile. |
| PlayMode test pass nhưng không xem màn hình | Mất outline, chữ, shadow hoặc VFX quan trọng. | Manual visual smoke và screenshot/video. |

## 15. Checklist đưa vào pipeline GAME_UNITY

- **Biết đúng phiên bản/đích:** Unity, URP/HDRP, shader package, build revision, OS, GPU/driver và Graphics API thực tế.
- **Kiểm đúng kết hợp:** ít nhất một thiết bị tối thiểu và một thiết bị đại diện cho mỗi nền tảng/Graphics API phát hành.
- **Có material list quan trọng:** nhân vật, nước, alpha foliage, UI, VFX báo hiệu, shader post-processing.
- **Có build/variant kiểm soát:** material dependencies, shader keywords, stripping, Addressables và shader compilation logs.
- **Có capability checks:** compute, instancing, texture và render target formats được hỏi theo **tính năng**.
- **Có fallback đã duyệt:** shader đơn giản, profile Low, LDR/không compute hoặc content thay thế; không bỏ tín hiệu gameplay.
- **Có visual evidence:** baseline, screenshot/video khi di chuyển, log và issue owner.
- **Có timing và memory:** GPU/CPU p95/p99 nếu được hỗ trợ, thermal, texture/RT budget trên thiết bị.
- **Có kiểm thử nhiều lớp:** EditMode cho policy, PlayMode cho material references, Player smoke cho kết quả render/API và build CI chặn lỗi compile.
- **Không suy quá phạm vi PASS:** một thiết bị/driver/quality PASS không chứng minh mọi thiết bị cùng OS đã PASS.

## Ghi nhớ

**Tương thích đồ họa trong Unity phải được xác nhận ở đúng Player, Graphics API và thiết bị đích**, không chỉ bằng hình đẹp trong Editor. Hãy phân biệt **OS – Graphics API – Render Pipeline – shader variants – texture/render target formats**, ghi nhận capability bằng `SystemInfo`, kiểm shader/material quan trọng và **thực sự render Scene mẫu** trên mỗi cấu hình được hỗ trợ. Khi có lỗi, đối chiếu Player log, Frame Debugger, shader stripping, renderer features và GPU capture; chọn fallback **đúng tính năng và đã được kiểm thử**, thay vì tắt hàng loạt hiệu ứng theo tên hệ điều hành. Chỉ phát hành khi **hình ảnh phục vụ gameplay, hiệu năng và bộ nhớ ổn định** trên các nhóm thiết bị mục tiêu.
