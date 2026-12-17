# Lập kế hoạch chuyển pipeline và kiểm tra tương thích shader trong Unity

Một dự án Unity chạy ổn trên **Built-in Render Pipeline** có thể xuất hiện vật liệu **màu hồng**, mất bóng đổ hoặc thay đổi màu sắc sau khi chuyển sang **Universal Render Pipeline (URP)**. Nguyên nhân thường không phải “model bị hỏng”, mà là shader của vật liệu, cách render camera hoặc hiệu ứng hậu kỳ **không còn phù hợp với pipeline mới**. Việc chuyển pipeline vì thế là **một thay đổi kiến trúc đồ họa**, không phải chỉ đổi một lựa chọn trong Project Settings.

Bài thuộc chương **Render pipeline** của **GAME_UNITY**, kết nối Scene, GameObject/prefab, shader và material, ánh sáng, camera, hiệu ứng hình ảnh, C# và việc đo hiệu năng trên thiết bị đích. Trọng tâm là **lập kế hoạch migration, kiểm toán tương thích shader và nghiệm thu có thể lặp lại**. Ví dụ chính giả định dự án 3D đang dùng Built-in và muốn thử URP; khi cân nhắc HDRP, ta áp dụng tư duy tương tự nhưng **không** dùng công cụ chuyển URP như thể nó tương đương HDRP.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích Built-in, URP và HDRP khác nhau về mục tiêu, shader, material và khả năng hỗ trợ nền tảng.
2. Lập **danh mục phụ thuộc** cần kiểm tra trước khi chuyển pipeline: render pipeline asset, quality level, shader, particle, camera, lighting, post-processing, custom renderer code.
3. Phân biệt **shader không tương thích**, **material property bị mất hoặc đổi ý nghĩa**, **shader variant bị stripping** và **GPU không hỗ trợ tính năng**.
4. Lập kế hoạch thử nghiệm theo giai đoạn, có bản dự phòng, tiêu chí chấp nhận và quyền rollback.
5. Sử dụng Editor C# để lập báo cáo vật liệu rủi ro, đồng thời hiểu giới hạn của kiểm tra tĩnh.
6. Chuyển một shader Unlit đơn giản sang dạng URP, hiểu vì sao custom surface shader và render pass phải xử lý riêng.
7. Kiểm tra chất lượng hình, hiệu năng CPU/GPU, bộ nhớ và bản build ở các thiết bị mục tiêu.

## 2. Chọn pipeline dựa trên sản phẩm, không theo tên mới nhất

| Pipeline | Mục tiêu thường gặp | Điều cần cân nhắc |
| --- | --- | --- |
| **Built-in Render Pipeline** | Dự án lâu năm dùng shader/plug-in theo hệ tích hợp truyền thống. | Vẫn có thể phù hợp với dự án cũ, nhưng không sử dụng các khả năng/kiến trúc SRP như URP/HDRP. |
| **URP** | Dự án muốn pipeline đa nền tảng, từ thiết bị mobile tới desktop/console được hỗ trợ. | Đòi hỏi shader tương thích URP; tính năng và renderer path phụ thuộc phiên bản URP/thiết bị. |
| **HDRP** | Dự án nhắm tới hình ảnh chất lượng cao và phần cứng/nền tảng tương thích. | Chi phí/tính năng/hỗ trợ nền tảng khác URP; không chọn cho mobile phổ thông khi chưa xác minh khả năng hỗ trợ. |

URP và HDRP đều dựa trên **Scriptable Render Pipeline (SRP)** nhưng **không phải hai preset có thể hoán đổi tự do**. Chúng có shader, vật liệu, pipeline asset, render features và hành vi ánh sáng khác nhau. Shader Graph được tạo theo target của pipeline cũng cần được đánh giá về tương thích trước khi đổi.

Trước khi quyết định, xác nhận:

- **Nền tảng phát hành:** Android/iOS, Windows/macOS/Linux, console, XR… và Graphics API/GPU tối thiểu.
- **Loại nội dung:** 2D với Sprite Renderer, 3D stylized, đồ họa PBR, nhiều đèn realtime, shader thủ công, VFX.
- **Ràng buộc kỹ thuật:** tính năng bắt buộc (decals, camera stacking, screen-space effects, volumetrics, shadows, renderer features) có trong **phiên bản pipeline cụ thể** hay không.
- **Ngân sách:** thời gian migration, kỹ năng shader, khả năng duy trì plugin bên thứ ba và ngân sách khung hình.

**Không chuyển pipeline chỉ vì một pipeline có tên mới hơn.** Nếu game đã đạt chất lượng/hiệu năng mục tiêu và shader custom khó chuyển, chi phí thay đổi có thể vượt lợi ích.

## 3. Phân biệt năm lớp dễ bị nhầm khi migration

~~~text
Project
  |
  +-- Graphics / Quality Settings
  |      -> Render Pipeline Asset đang dùng
  |
  +-- Renderer / Camera / Volume / Lighting
  |      -> Cách các frame được dựng
  |
  +-- Shaders
  |      -> Mã render và pass hợp lệ trong pipeline
  |
  +-- Materials
  |      -> Tham chiếu shader + giá trị property, keyword, texture
  |
  +-- Mesh / Sprite / VFX / Post FX / Custom Pass
         -> Các hệ sử dụng pipeline để hiển thị
~~~

| Thành phần | Thay đổi có thể xảy ra | Lỗi dễ thấy |
| --- | --- | --- |
| **Render Pipeline Asset** | Graphics hoặc một Quality level chọn asset khác/không chọn asset. | Editor và build render khác nhau; chất lượng bị lệch. |
| **Shader** | Built-in Standard, Surface Shader hoặc custom pass không có triển khai tương thích. | Material màu hồng, hiệu ứng mất hoặc ánh sáng sai. |
| **Material** | Shader thay đổi tên property/keyword hoặc quy tắc transparency. | Albedo/normal/emission sai, vật trong suốt hiển thị lạ. |
| **Camera/renderer** | Đường render, camera stack, depth/opaque texture, MSAA, renderer features khác. | Hình nền/overlay, outline hoặc camera FX không còn hoạt động. |
| **Lighting/post FX** | Hệ Volume, ambient, shadow, tone mapping, bake settings khác. | Màu/độ sáng, tương phản và bóng đổ không khớp bản cũ. |

**Pipeline Asset không phải Shader hay Material.** Gán URP asset trong Graphics chưa tự biến mọi shader Built-in thành URP. Cũng không nên cho rằng chỉ thấy một cảnh không màu hồng là đã chuyển thành công: những tính năng ít dùng có thể hỏng ở một scene, quality level hoặc build target khác.

## 4. Bước đầu tiên: kiểm kê trước khi chuyển

Tạo danh sách **Scene đại diện** và **tài nguyên rủi ro**, không cần mở từng prefab tùy tiện. Chọn ít nhất một scene cho mỗi nhóm hình ảnh chính.

| Nhóm cần kiểm kê | Ví dụ tài nguyên | Câu hỏi phải trả lời |
| --- | --- | --- |
| Material/shader | Built-in Standard, Legacy, shader nước/da/tóc custom, Shader Graph | Shader tương thích URP/HDRP? Có property cần ánh xạ? |
| Đèn/bóng | Directional, point, spot, baked GI, reflection probes | Có giữ được mức sáng và chất lượng shadow mục tiêu? |
| Camera | Camera gameplay, UI, minimap, render texture, split-screen | Camera stacking/depth/clear behavior có khác? |
| Hậu kỳ | Bloom, color grading, tone mapping, vignette, custom blur | Chuyển sang Volume/Renderer Feature hay cần viết lại? |
| VFX/particle | ParticleSystem, VFX Graph, distortion, transparent effects | Shader VFX có hỗ trợ pipeline mới không? |
| UI/2D | Sprite, TextMeshPro, mask, custom UI shader, 2D Lights | Shader mặc định/custom và loại renderer có phù hợp không? |
| Địa hình/nước | Terrain, foliage, water, shader trộn lớp | Có material/lighting/shadow được hỗ trợ không? |
| Code render | `OnRenderImage`, `CommandBuffer`, custom render pass | API nào phụ thuộc Built-in phải được thay? |
| Bên thứ ba | Asset Store shaders, post FX, camera/lighting packages | Nhà cung cấp có phiên bản tương thích đúng Unity/SRP không? |
| Build & quality | Graphics API, Quality levels, URP/HDRP asset theo profile | Máy tối thiểu và build target có được hỗ trợ? |

Với mỗi hạng mục, ghi **owner, mức độ quan trọng, cách chuyển, trạng thái kiểm thử và đường rollback**. Không chỉ đếm số material: **một shader mặt nước quan trọng** có thể rủi ro lớn hơn một trăm material sử dụng shader Standard đơn giản.

### 4.1. Ma trận phân loại rủi ro

| Mức | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Thấp** | Material Built-in Standard dùng thuộc tính phổ biến và nằm trong tập converter hỗ trợ. | Thử converter trên nhánh riêng, kiểm tra texture/properties sau chuyển. |
| **Trung bình** | Shader Graph cần đổi target, particle trong suốt, UI shader đơn giản. | Chạy scene test, chỉnh shader/material, so sánh ảnh. |
| **Cao** | Surface Shader custom, `GrabPass`, `OnRenderImage`, custom deferred passes. | Dự toán viết lại shader/render feature hoặc thay phương pháp. |
| **Rất cao** | Plugin không có phiên bản URP/HDRP, thiết bị đích không được hỗ trợ. | Tạm hoãn migration hoặc thay plugin/yêu cầu sản phẩm. |

## 5. Kế hoạch chuyển theo các cổng kiểm soát

Không đổi pipeline trực tiếp trên nhánh phát hành khi chưa có bản sao phục hồi được.

| Giai đoạn | Thao tác | Điều kiện đi tiếp |
| --- | --- | --- |
| **G0 — Baseline** | Cố định phiên bản Unity và package, lưu commit, đo scene/build cũ. | Có ảnh/video, CPU/GPU frame time, memory và danh sách tính năng quan trọng. |
| **G1 — Compatibility** | Xác nhận URP/HDRP hỗ trợ nền tảng, API, renderer path và plugin bắt buộc. | Không có blocker phần cứng hoặc tính năng cốt lõi. |
| **G2 — Pilot** | Tạo nhánh migration, chọn một scene đại diện, cài/cấu hình pipeline asset. | Camera, lighting, vật liệu và hiệu ứng chính của pilot hoạt động. |
| **G3 — Materials/shaders** | Chuyển material converter hỗ trợ; viết lại shader custom/Shader Graph theo pipeline. | Không còn material quan trọng dùng shader lỗi; property được đối chiếu. |
| **G4 — Features** | Xử lý post-processing, renderer features, decals, shadow/lighting, camera, VFX. | Những tương tác game và hình ảnh bắt buộc đạt checklist. |
| **G5 — Build test** | Kiểm thử trên target và quality level; đo Profiler/bộ nhớ. | Đạt ngân sách và chấp nhận được khác biệt hình ảnh. |
| **G6 — Release/rollback** | Review diff, merge theo quy trình, có đường quay lại branch/tag cũ. | Quyết định dựa trên số liệu và tiêu chí được phê duyệt. |

**Quy tắc làm việc:** tại mỗi cổng chỉ chuyển tiếp khi đã có kết quả. Nếu một shader bắt buộc của gameplay chưa có giải pháp, đánh dấu **BLOCKER** thay vì tự chuyển tất cả material và hy vọng build cuối mới phát hiện.

### 5.1. Chốt phiên bản và hỗ trợ package

Tập API của **URP Renderer Features**, **Render Graph**, HDRP và các công cụ converter thay đổi qua các dòng phiên bản Unity. Trước khi áp tài liệu hướng dẫn hoặc copy code trên mạng, ghi:

~~~text
Unity Editor version : <phiên bản dự án>
URP/HDRP package     : <phiên bản được hỗ trợ bởi Editor>
Build target         : <ví dụ Android + Graphics API dự kiến>
Renderer path        : <ví dụ URP Universal Renderer>
Quality level        : <ví dụ MobileLow / DesktopHigh>
Target GPU           : <thiết bị tối thiểu>
~~~

Thông tin này thuộc **kế hoạch kỹ thuật**, không phải tên file sinh thêm cho bài. Một đoạn mã `ScriptableRendererFeature` ở phiên bản URP cũ có thể cần chuyển sang cơ chế **Render Graph** hoặc compatibility path trong phiên bản mới hơn; không nên hứa “copy nguyên là chạy” nếu chưa đối chiếu API của phiên bản dự án.

## 6. Cấu hình URP pilot đúng chỗ

Ví dụ chuyển từ Built-in sang URP:

1. Tạo **branch/commit baseline** và thử trên một scene sao chép hoặc scene đại diện; đảm bảo source control giữ cả asset và file `.meta`.
2. Cài **Universal RP** đúng phiên bản tương thích qua Package Manager (nếu chưa có).
3. Tạo **URP Pipeline Asset** và **Renderer Asset** phù hợp (Universal Renderer cho 3D; 2D Renderer cho các tính năng 2D tương ứng), theo menu của phiên bản Unity đang dùng.
4. Trong **Project Settings > Graphics**, gán pipeline asset làm giá trị mặc định tương ứng API/UI của phiên bản.
5. Trong **Project Settings > Quality**, kiểm tra *từng* quality level: level có thể dùng pipeline asset riêng và có thể ghi đè default. Đừng chỉ nhìn Graphics rồi kết luận mọi build đang dùng URP asset đó.
6. Chọn scene thử, kiểm tra camera, renderer, antialiasing, depth/opaque texture, lighting/shadow và post-processing/Volume.
7. Chạy công cụ chuyển material được Unity cung cấp (ví dụ **Render Pipeline Converter** trên những phiên bản có hỗ trợ hướng chuyển đó) **trên nhánh migration**, đọc danh sách mục được hỗ trợ trước khi Apply.
8. Rà soát từng shader custom và các hệ plugin. Không có converter nào đảm bảo tự chuyển hoàn chỉnh mọi shader/render pass hoặc mọi pipeline.
9. Build bản thử theo target/quality quan trọng; kiểm tra material trên **player build**, không chỉ Editor Scene/Game view.

**Đổi Graphics Settings chưa phải đủ:** trong dự án có nhiều quality level, một level có thể dùng pipeline asset khác. Dự án dùng nhiều renderer/camera còn cần gán đúng renderer của camera và các tính năng riêng; API/Inspector cụ thể phụ thuộc phiên bản URP.

**Với HDRP:** dùng asset và các công cụ cấu hình/kiểm tra tương thích dành riêng cho HDRP theo phiên bản Unity. Không giả định material đã được chuyển sang URP có thể dùng nguyên cho HDRP. Kiểm tra hệ thống light/volume, hardware targets và tính năng quan trọng trước khi đổi.

## 7. Tương thích shader: xác định lỗi đúng lớp

Không phải mọi trường hợp màu hồng đều cùng nguyên nhân:

| Triệu chứng | Khả năng chính | Bước chẩn đoán đầu tiên |
| --- | --- | --- |
| Material hồng ngay trong Editor sau chuyển | Shader không có SubShader/Pass tương thích, shader compile fail hoặc shader thiếu. | Xem shader được gán, Console/Shader Inspector, trạng thái pipeline hiện hành. |
| Editor đúng nhưng player build hồng | Shader/variant bị stripping, không có trong build, khác Graphics API hoặc lỗi compile target. | Build log, shader variant, keyword, `Shader.Find`/asset reference, GPU tối thiểu. |
| Không hồng nhưng màu/ánh sáng sai | Property map sai, sRGB/normal map, blend mode, lighting hoặc post-processing khác. | So sánh material values, light và screenshot baseline. |
| Custom effect biến mất | Dựa trên Built-in render callback/GrabPass hoặc camera setup đã thay. | Xem cơ chế render pass/renderer feature tương ứng. |
| Material trên Sprite Atlas/VFX bị sai | Shader/renderer của atlas, Sprite hoặc VFX không phù hợp. | Kiểm tra material thực sự được dùng tại runtime và pipeline target. |

Trong ShaderLab, **Tags**, **LightMode pass**, include HLSL, shader keywords và cách đóng gói thuộc tính có thể khác giữa pipeline. Các shader **Built-in Surface Shader** và những include như `UnityCG.cginc` không tự được chuyển thành shader URP/HDRP chỉ vì tên file được giữ nguyên.

### 7.1. Bốn kiểm tra cần có cho mỗi shader quan trọng

1. **Tồn tại và được tham chiếu:** `Material.shader` thực sự trỏ tới shader mong muốn; không bị lỗi đường dẫn, deleted asset hoặc fallback.
2. **Đúng pipeline:** shader có SubShader/Pass/tag tương thích với Built-in/URP/HDRP tương ứng; không dùng API render cũ ngoài phạm vi được hỗ trợ.
3. **Đúng dữ liệu material:** texture maps, màu, alpha clipping, surface type, normals, emission và shader keywords được bảo toàn hoặc ánh xạ có chủ đích.
4. **Đúng bản build:** shader variants cần thiết cho quality level, lighting, instancing và GPU đã được build, không chỉ xuất hiện trong Editor.

**`Shader.isSupported` không phải giấy chứng nhận tương thích đầy đủ.** Nó liên quan đến hỗ trợ shader trên môi trường đồ họa hiện hành; không xác nhận đủ material properties, mọi pass, mọi pipeline khác hoặc mọi thiết bị trong tập target. Cần kết hợp audit tĩnh với render thực.

## 8. Ví dụ shader Unlit đơn giản dành cho URP

Nếu custom shader chỉ tô một màu, việc chuyển có thể đơn giản. Ví dụ ShaderLab/HLSL sau **dành cho URP**, tô màu cơ bản, không nhận ánh sáng và không tạo shadow caster pass:

~~~hlsl
Shader "GAME_UNITY/URP/SimpleUnlit"
{
    Properties
    {
        _BaseColor ("Base Color", Color) = (1, 1, 1, 1)
    }

    SubShader
    {
        Tags
        {
            "RenderType" = "Opaque"
            "Queue" = "Geometry"
            "RenderPipeline" = "UniversalPipeline"
        }

        Pass
        {
            Name "UnlitPass"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseColor;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    TransformObjectToHClip(input.positionOS.xyz);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                return (half4)_BaseColor;
            }
            ENDHLSL
        }
    }
}
~~~

**Ý nghĩa các phần đáng chú ý:**

- `"RenderPipeline" = "UniversalPipeline"` đánh dấu SubShader dành cho URP.
- `"LightMode" = "SRPDefaultUnlit"` xác định pass Unlit theo cơ chế URP.
- `Core.hlsl` và `TransformObjectToHClip` phục vụ biến đổi vị trí object → clip space.
- `CBUFFER_START(UnityPerMaterial)` nhóm thuộc tính theo cách phù hợp để thiết kế shader có khả năng làm việc với SRP Batcher khi đáp ứng toàn bộ yêu cầu.
- Shader này **không có Lit lighting, normal map, shadow pass hay transparent blending**. Không dùng nó để thay thế vô điều kiện shader Standard hoặc shader PBR.

Trong game thật, hãy cân nhắc **URP Shader Graph Unlit/Lit** khi tác vụ phù hợp, vì Shader Graph giảm nhu cầu tự bảo trì nhiều pass và keyword. Nếu chuyển shader có bóng đổ, shadow casting, transparency, normal map hoặc additional lights, cần triển khai/test những phần đó riêng theo tài liệu và **phiên bản URP** đã chọn.

### 8.1. Custom shader không thể “tự động đổi tên” để hoạt động

| Công nghệ/thói quen Built-in | Khi sang URP/HDRP cần xem xét |
| --- | --- |
| `#pragma surface` / Surface Shader | Viết lại bằng HLSL/Shader Graph hoặc công cụ hỗ trợ cụ thể; SRP không trực tiếp dùng pipeline Surface Shader Built-in. |
| `UnityCG.cginc`, biến tích hợp và macro Built-in | Thay include/API phù hợp thư viện shader của pipeline mới. |
| `GrabPass` | Thường cần camera opaque texture, screen-space texture, renderer feature hoặc phương án riêng; không giữ nguyên semantics cũ. |
| `OnRenderImage` / Built-in post effect | Dùng Volume/post-processing hoặc custom full-screen render feature/pass phù hợp version SRP. |
| `Camera.AddCommandBuffer` theo Built-in camera event | Xem API custom pass/Renderer Feature/SRP; trong URP mới còn có khác biệt Render Graph. |
| Custom shader keyword runtime | Kiểm tra shader variants được build và stripping theo feature/quality/device. |

Không phải mọi trường hợp thay `GrabPass` bằng opaque texture đều cho **cùng kết quả**: texture nền có thể chỉ chứa **opaque objects**, độ phân giải/nhịp lấy mẫu và thứ tự render khác. Đối với kính/nước hoặc distortion nhìn qua vật trong suốt, phải thử trực tiếp trên camera/renderer path mục tiêu.

## 9. Audit vật liệu bằng Editor C# trước khi thay hàng loạt

Một công cụ audit đơn giản giúp phát hiện những material **đáng rà soát**, nhưng không tự động sửa. Tạo file ví dụ trong thư mục **`Assets/Editor/MaterialPipelineAudit.cs`** của dự án thử nghiệm:

~~~csharp
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

public static class MaterialPipelineAudit
{
    [MenuItem("Tools/Rendering/Audit Material Shaders")]
    private static void Audit()
    {
        string[] guids = AssetDatabase.FindAssets(
            "t:Material", new[] { "Assets" });

        RenderPipelineAsset activePipeline =
            GraphicsSettings.currentRenderPipeline;

        Debug.Log(
            "Pipeline hiện hành: " +
            (activePipeline != null
                ? activePipeline.GetType().Name
                : "Built-in (hoặc chưa có SRP asset)"));

        int scanned = 0;
        int candidates = 0;

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            Material material =
                AssetDatabase.LoadAssetAtPath<Material>(path);

            if (material == null)
            {
                continue;
            }

            scanned++;
            Shader shader = material.shader;

            string shaderName =
                shader != null ? shader.name : "(missing)";

            bool requiresReview =
                shader == null ||
                !shader.isSupported ||
                ShaderMigrationRules.IsKnownBuiltInCandidate(
                    shaderName);

            if (!requiresReview)
            {
                continue;
            }

            candidates++;
            Debug.LogWarning(
                $"Rà soát shader: {path} -> {shaderName}",
                material);
        }

        Debug.Log(
            $"Đã quét {scanned} material; " +
            $"{candidates} material cần rà soát.");
    }
}

public static class ShaderMigrationRules
{
    // Heuristic: danh sách nguy cơ, KHÔNG là xác nhận shader lỗi.
    public static bool IsKnownBuiltInCandidate(
        string shaderName)
    {
        if (string.IsNullOrWhiteSpace(shaderName))
        {
            return true;
        }

        return shaderName == "Standard" ||
            shaderName.StartsWith("Legacy Shaders/") ||
            shaderName == "Autodesk Interactive";
    }
}
~~~

**Đọc báo cáo đúng cách:**

- Material dùng `Standard` hoặc `Legacy Shaders/…` được gắn cờ **để kiểm tra** khi chuyển sang URP/HDRP; không có nghĩa material đó nhất định đang lỗi trên mọi môi trường.
- Shader custom có tên riêng **có thể không nằm trong heuristic** nhưng vẫn hỏng; cần kiểm kê thêm shader code, pass và plugin theo mục 4.
- `shader.isSupported` được kiểm tra theo môi trường của Editor đang chạy; một build trên GPU khác có thể cho kết quả khác.
- Công cụ **chỉ đọc/ghi log**, không sửa material, shader, pipeline asset hay file `.meta`.
- Trong một số phiên bản Unity, tên API để đọc pipeline asset mặc định/chất lượng đã thay đổi; kiểm tra API tương ứng Editor đang dùng nếu dòng `GraphicsSettings.currentRenderPipeline` không được hỗ trợ. Cách gán pipeline ở Graphics/Quality mới là nguồn cấu hình thực tế.

### 9.1. Unit test cho quy tắc heuristic

Đặt ví dụ sau vào một test assembly EditMode có quyền tham chiếu tới `ShaderMigrationRules`:

~~~csharp
using NUnit.Framework;

public sealed class ShaderMigrationRulesTests
{
    [Test]
    public void StandardAndLegacy_AreFlaggedForReview()
    {
        Assert.IsTrue(
            ShaderMigrationRules.IsKnownBuiltInCandidate(
                "Standard"));
        Assert.IsTrue(
            ShaderMigrationRules.IsKnownBuiltInCandidate(
                "Legacy Shaders/Diffuse"));
    }

    [Test]
    public void UrpNamedShader_IsNotAutomaticallyFlagged()
    {
        Assert.IsFalse(
            ShaderMigrationRules.IsKnownBuiltInCandidate(
                "Universal Render Pipeline/Lit"));
    }
}
~~~

Test này chỉ xác nhận **quy tắc phân loại tên shader**, không chứng minh URP shader compile trên Android/iOS, không xác nhận đầy đủ shader variants và không thay kiểm thử render.

## 10. Kiểm tra material, ánh sáng, camera và shader variants

### 10.1. Không chỉ sửa màu hồng

Sau khi chuyển một material, kiểm tra theo thứ tự:

1. Shader đích có đúng bản chất **Lit/Unlit/Transparent** không?
2. Các texture map: Base Color/Albedo, Normal, Metallic, Smoothness, Occlusion, Emission được ánh xạ đúng property chưa?
3. Blend mode, alpha clipping, double-sided/culling, render queue và sorting có phù hợp với model/sprite không?
4. Lighting: hướng/nhiều nguồn sáng, lightmaps, reflection probes, shadow casting/receiving có đúng không?
5. Trong camera: post FX/Volume, HDR, tone mapping, MSAA, depth/opaque texture, renderer features có hoạt động không?

Một converter có thể chuyển **các material được hỗ trợ** nhưng không tái hiện mọi vẻ ngoài: shader Standard và URP/Lit không phải hai hàm render cho ra pixel giống hệt trong mọi cảnh ánh sáng. Đặt **tolerance có thể chấp nhận** theo thiết kế mỹ thuật; đừng đòi pixel-perfect cho mọi material khi thuật toán chiếu sáng khác nhau.

### 10.2. Shader variant và Player build

Shader keyword tạo ra các biến thể render khác nhau cho tính năng như đèn bổ sung, shadow, lightmap, GPU instancing hoặc chế độ material. Unity và pipeline có thể **strip variants** để giảm build size/thời gian tải.

Nếu shader chỉ lỗi trong build:

- Kiểm tra **Player log và build/Shader compilation log** trên build target.
- Kiểm tra material tham chiếu trực tiếp hay được tải qua `Addressables/AssetBundles`; shader/variant cần tồn tại tương thích với bộ nội dung và Player đang chạy.
- Xem shader variant stripping settings và những tính năng được bật trong Renderer/URP Asset.
- Thử build **Development Build** hoặc công cụ debug shader phù hợp, rồi thu hẹp nguyên nhân trước khi thêm toàn bộ shader vào Always Included.

**Không dùng “Always Included Shaders” như công tắc sửa mọi lỗi màu hồng.** Cách này có thể làm tăng số shader/variant và kích thước build mà không sửa được một shader vốn không tương thích SRP hoặc thiếu render pass phù hợp.

## 11. Kế hoạch đo và nghiệm thu trên thiết bị

Lấy **baseline trước khi đổi pipeline** trên cùng scene, cùng độ phân giải/render scale, cùng camera, cùng content, cùng quality setting và cùng thiết bị. Dùng **Unity Profiler**, GPU profiler/công cụ nền tảng và Memory Profiler để so sánh.

| Chỉ số | Ví dụ tiêu chí | Tại sao |
| --- | --- | --- |
| Visual correctness | Không có material quan trọng hồng; alpha/UI/shadow/post FX đúng yêu cầu | Phòng lỗi chức năng hình ảnh dù FPS cao. |
| Frame time | Mục tiêu 60 FPS tương đương khoảng **16,67 ms/frame** | FPS trung bình che mất các khung giật; xem thêm p95/p99. |
| CPU/GPU | Đo riêng CPU và GPU frame time | Không tối ưu shader khi game đang bị nghẽn CPU. |
| VRAM và RAM | Không vượt memory budget trên thiết bị tối thiểu | URP/HDRP và render targets có chi phí bộ nhớ khác nhau. |
| Loading/stutter | Không có spike lớn khi mở Scene hoặc shader variant xuất hiện lần đầu | Render pipeline có thể thay shader compilation/warmup. |
| Build size | Shader variants, bundle, texture đủ trong ngân sách | Tránh tăng dung lượng vì nhiều biến thể. |

### Ví dụ số có thể tự kiểm tra

Giả sử một máy kiểm thử có ngân sách **16,67 ms/frame** cho 60 FPS. Trước chuyển, CPU frame time **9 ms**, GPU **12 ms**; sau chuyển pilot, CPU **10 ms**, GPU **15 ms**.

- Cả hai vẫn **dưới 16,67 ms** trong phép đo minh họa.
- Mức GPU tăng từ 12 lên 15 ms cho thấy **GPU cost xấu đi 3 ms**, dù FPS hiển thị có thể vẫn gần 60.
- Nếu ở những cảnh nhiều hiệu ứng GPU tăng lên **19 ms**, mục tiêu 60 FPS **không còn đạt** ở cảnh đó.

Những con số chỉ là tình huống học tập, **không phải số đo thực của URP so với Built-in**. Tỷ lệ FPS thực còn chịu giới hạn đồng bộ, thiết bị, nhiệt và thời điểm đo; hãy ghi CPU/GPU frame time và percentiles trên build thay vì kết luận URP luôn nhanh hơn hoặc HDRP luôn chậm hơn.

### Ma trận kiểm thử

| Môi trường | Scene/tính năng | Kiểm tra |
| --- | --- | --- |
| Editor với đúng quality level | Scene pilot, material Lit/Unlit | Shader/texture/lighting, pipeline asset đang active |
| Desktop player build | Scene pilot + hậu kỳ | Shader variants, camera, shadows, render scale |
| Android cấu hình thấp (nếu target) | Scene có nhiều particle/UI | GPU format/feature hỗ trợ, nhiệt, FPS, VRAM |
| Android cao cấp (nếu target) | Scene có đèn/hiệu ứng dày | Quality/renderer path, frame time, shader warmup |
| iOS hoặc thiết bị khác được hỗ trợ | Scene đại diện | Graphics API và shader build target tương ứng |
| Scene hiếm gặp | Water, decal, hair, cutscene, minimap | Shader custom và các camera/feature không có trong scene pilot |

Không tuyên bố test “đạt Android” nếu chỉ thử một máy mạnh trong khi yêu cầu hỗ trợ dải thiết bị rộng.

## 12. Bài thực hành: lập kế hoạch chuyển một màn mẫu

### Dữ liệu tình huống

Bạn có game 3D tên `ForestRunner` đang dùng Built-in, muốn phát hành **desktop và Android**. Scene `ForestLevel` gồm:

| Thành phần | Cấu hình ban đầu | Rủi ro/việc cần xét |
| --- | --- | --- |
| 20 material cây/đá | Shader `Standard` | Có thể chuyển sang URP/Lit bằng converter được hỗ trợ, sau đó kiểm tra. |
| 1 material nước | Shader custom dựa trên `GrabPass` | Cần thay hướng lấy ảnh nền/render pass, rủi ro cao. |
| Camera gameplay | Script hậu kỳ `OnRenderImage` làm mờ | Cần giải pháp phù hợp URP, không chỉ đổi material. |
| Particle lá rơi | Một shader particle custom | Kiểm tra transparency, sorting và shader target. |
| UI minimap | Camera phụ + RenderTexture | Kiểm tra renderer/camera output, layers và quality. |
| Hệ chiếu sáng | Directional Light + shadow + lightmap | So sánh ánh sáng/bóng đổ trước và sau. |
| Mục tiêu hiệu năng | 60 FPS ở thiết bị mục tiêu | Ngân sách khoảng 16,67 ms/frame. |

### Yêu cầu thực hiện

1. Tạo branch migration, cố định phiên bản Unity/URP và các package quan trọng; chụp ảnh baseline **hai góc camera** và thu CPU/GPU/Memory Profiler.
2. Kiểm kê và gán mức rủi ro cho shader nước, 20 Standard materials, hậu kỳ blur, particle và minimap.
3. Tạo URP Pipeline Asset/Renderer Asset. Kiểm tra **Graphics** và toàn bộ **Quality levels** dự định dùng ở desktop/Android.
4. Trên nhánh thử, dùng converter hỗ trợ chuyển nhóm Standard rồi so sánh texture properties và lighting.
5. Với nước/blur, **đề xuất** giải pháp URP có phiên bản API phù hợp: Shader Graph/camera texture và Renderer Feature hoặc giải pháp thay thế; không coi script Built-in là có thể chạy nguyên.
6. Chạy `MaterialPipelineAudit` và ghi lại những material bị gắn cờ. Rà soát thủ công cả shader custom không có trong heuristic.
7. Kiểm tra Sprite/Particle/UI/camera minimap, lightmap, shadow và alpha. Lấy screenshot cặp trước/sau ở cùng điều kiện.
8. Build cho desktop và một Android mục tiêu có khả năng hỗ trợ pipeline/renderer đã chọn; ghi frame time GPU/CPU và bộ nhớ.
9. Quyết định **Go/No-Go** bằng checklist; nếu plugin nước bắt buộc chưa có hướng xử lý, đánh dấu blocker và giữ nhánh Built-in hoạt động.

### Tự đối chiếu

| Câu hỏi | Kết quả hợp lý |
| --- | --- |
| Tất cả 20 Standard material có cần tự viết lại HLSL không? | Không nhất thiết; thử converter cho nhóm được hỗ trợ, nhưng vẫn nghiệm thu từng material đại diện. |
| Shader nước dùng GrabPass có chắc chạy sau khi gán URP Asset? | Không. Phải kiểm tra/viết lại theo khả năng đọc texture camera và thứ tự render của URP. |
| Script `OnRenderImage` Built-in có phải custom post FX chuẩn cho URP? | Không. Cần hệ Volume/custom pass/Renderer Feature phù hợp phiên bản. |
| Có thể chỉ kiểm tra Graphics Settings mà bỏ Quality Settings? | Không; quality level có thể chỉ định pipeline asset khác. |
| Material hết hồng có chứng minh đã migration đúng? | Không; có thể sai normal, alpha, lighting, shadow, UI hoặc hiệu năng. |
| Shader tốt trong Editor có chắc tốt trong Android build? | Không; còn graphics API, shader variants, stripping và hỗ trợ GPU. |
| Một shader URP Unlit đơn giản có thay được shader PBR nước? | Không; ví dụ Unlit không xử lý ánh sáng, khúc xạ hoặc bóng đổ. |
| Nếu GPU tăng từ 12 lên 15 ms có nghĩa migration nhanh hơn? | Không; GPU frame cost **tăng 3 ms**, dù vẫn dưới ngưỡng 16,67 ms trong ví dụ. |
| Không có giải pháp cho plugin shader quan trọng thì nên làm gì? | Chặn merge/migration, thay plugin hoặc quay về branch baseline; không phát hành khi thiếu tính năng bắt buộc. |

### Tiêu chí hoàn thành

- Có bảng kiểm kê và phương án cho shader/material/camera/lighting/VFX quan trọng.
- Có ảnh baseline và kết quả kiểm tra sau chuyển với cùng điều kiện.
- Đã xác nhận pipeline asset theo target và quality level, không chỉ một cảnh trong Editor.
- Không còn blocker tương thích shader quan trọng; mọi khác biệt chấp nhận được đều được ghi.
- Có số liệu trên thiết bị thật và đường rollback đã thử.

## 13. Các lỗi thường gặp và cách khắc phục

| Lỗi | Nguyên nhân | Khắc phục |
| --- | --- | --- |
| Vật liệu hồng hàng loạt | Shader Built-in không phù hợp URP/HDRP. | Chuyển material được hỗ trợ, viết lại shader custom và kiểm tra Console. |
| Material chỉ hồng trong build | Variant stripped hoặc shader không được đóng gói, Graphics API khác. | Kiểm tra build log, shader dependencies/keyword và test theo target. |
| Có URP asset nhưng Game view vẫn dùng pipeline khác | Quality level ghi đè asset trong Graphics. | Rà soát Graphics lẫn Quality Settings đang active. |
| Nước/mặt kính mất khúc xạ | Phụ thuộc GrabPass hoặc texture nguồn không sẵn đúng lúc. | Thiết kế giải pháp screen-space/render feature tương ứng, kiểm tra transparency. |
| Blur hậu kỳ biến mất | Code dùng Built-in `OnRenderImage`. | Chuyển sang Volume/custom full-screen pass theo URP/HDRP version. |
| Scene sáng/tối khác bản cũ | Lighting, exposure, tone mapping, shader property hoặc GI thay đổi. | So sánh ánh sáng/volume/material trong scene baseline. |
| Sprite/UI khác thứ tự lớp | Renderer type, camera sorting, shader blend hoặc camera stack khác. | Xem material, Canvas/Camera và render order trong pipeline mới. |
| FPS giảm dù shader “được chuyển” | Render scale, shadows, extra passes, overdraw, GPU bandwidth. | Đo CPU/GPU/Frame Debugger, xác định bottleneck. |
| Một shader chạy ở PC nhưng không chạy ở mobile | Device/Graphics API/feature không hỗ trợ. | Chọn shader/format phù hợp minimum GPU, thêm fallback khi thiết kế cho phép. |
| Custom Render Feature không compile sau nâng Unity | API URP/Render Graph đổi theo phiên bản. | Nâng code theo package version đã chốt, test riêng. |
| Converter phá asset ngoài dự kiến | Chạy trực tiếp trên branch chính, không rà diff. | Làm trên branch có commit baseline, review `.mat`/`.meta` và rollback khi cần. |

## Ghi nhớ

**Chuyển render pipeline là thay đổi cả cách tạo frame, không chỉ đổi shader trên vật liệu.** Hãy chọn URP/HDRP từ **thiết bị đích và tính năng bắt buộc**, lập baseline và kiểm kê shader trước khi đổi Pipeline Asset. Chuyển material tự động chỉ trong phạm vi được hỗ trợ, kiểm tra riêng custom shader, camera effects và shader variants ở player build. Nghiệm thu dựa trên **chất lượng hình + CPU/GPU frame time + bộ nhớ** cùng một bộ scene đại diện. Luôn có branch rollback và không coi trạng thái “hết màu hồng trong Editor” là bằng chứng đã hoàn thành migration.
