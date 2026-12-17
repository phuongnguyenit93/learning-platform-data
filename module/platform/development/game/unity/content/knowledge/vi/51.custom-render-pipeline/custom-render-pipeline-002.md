# Viết lượt xử lý màu trong Render Graph của URP và kiểm tra các texture đầu vào, đầu ra

Một nhóm Unity muốn phủ lớp màu xanh nhẹ lên cảnh game để tạo cảm giác dưới nước. Khi thêm một `ScriptableRendererFeature`, hiệu ứng đôi khi **không hiện**, đôi khi khiến màn hình đen, hoặc chỉ hiển thị trong Game View mà mất trên Android. Nguyên nhân không nhất thiết nằm ở shader: nếu Render Graph không được thông báo **pass đọc texture nào, ghi texture nào**, hoặc hiệu ứng ghi ra một texture tạm nhưng không có bước nào đưa nó vào color target của camera, GPU có thể bỏ pass, đọc dữ liệu không hợp lệ hoặc pipeline tiếp tục sử dụng ảnh chưa xử lý.

Bài thuộc chương **Tự viết render pipeline** của module **GAME_UNITY**, liên hệ tới scene, GameObject/prefab, camera, C#/`MonoBehaviour`, shader, tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ **viết một lượt xử lý màu toàn màn hình bằng Render Graph của Universal Render Pipeline (URP)**, khai báo đầu vào/đầu ra rõ ràng, kiểm tra vòng đời `TextureHandle`, xây ví dụ `ScriptableRendererFeature` + `ScriptableRenderPass.RecordRenderGraph` + ShaderLab/HLSL và đánh giá chất lượng, hiệu năng trên Player build.

**Phạm vi phiên bản:** ví dụ hướng tới **Unity 6 với URP có Render Graph đang bật**, chẳng hạn các dòng URP đi kèm Unity 6. API có thể khác ở các package/Editor version khác nhau; các bản URP cũ dùng `Execute`, `OnCameraSetup` và `CommandBuffer` trong **Compatibility Mode**, không phải cùng pipeline minh họa ở đây. Khi xây project thật, kiểm API và khả năng hỗ trợ của **chính phiên bản Unity/URP**; không ghép các snippet của chế độ cũ và Render Graph vào một pass.

## 1. Vấn đề của bài: một phép biến đổi màu có đầu vào và đầu ra xác định

Giả sử màu ảnh camera tại pixel là `C = (r, g, b, a)`. Ta muốn phối màu gốc với một màu sắc do nhà thiết kế chọn, cường độ từ 0 đến 1:

\[
C_{out,RGB} = (1-s)C_{in,RGB} + s(C_{in,RGB}\cdot T_{RGB}),\qquad C_{out,A}=C_{in,A}
\]

Trong đó:

- `C_in` là **color texture mà URP đã render tới thời điểm injection point**.
- `T` là màu tint RGB; ví dụ `(0.4, 0.8, 1.0)` để giảm đỏ và giữ xanh.
- `s` là strength, giới hạn `0 ≤ s ≤ 1`.
- `C_out` là màu đã xử lý, tiếp tục đi qua những pass còn lại của URP.

Với `s = 0`, kết quả phải **giống màu gốc**; với `T = (1,1,1)`, màu cũng không đổi. Đây là hai **sanity checks** quan trọng khi kiểm shader: nếu màn hình vẫn thay đổi thì lỗi có thể ở sampling, color space, alpha hoặc pipeline binding.

**Không nhầm một pass màu với một scene shader:** fragment shader trong ví dụ chạy **toàn màn hình trên color buffer**, không thay đổi `Material` của từng đối tượng trong scene. Ánh sáng, vật lý, gameplay và âm thanh không cần biết tới phép tint; chúng chỉ quan tâm ảnh cuối và chi phí thêm.

### 1.1. Những gì cần chứng minh bằng Render Graph

Đạt yêu cầu bài không chỉ là “màn hình xanh hơn”. Cần có bằng chứng:

1. **Đầu vào:** xác định `TextureHandle` chứa màu camera, và xác nhận nó **đã sẵn sàng để sample** tại điểm chèn.
2. **Đầu ra:** tạo texture tạm riêng hoặc khai báo tài nguyên đích phù hợp.
3. **Dependency:** khai báo quan hệ **read source**, **write destination**; không giả định gọi blit tự làm Render Graph hiểu mọi dependency.
4. **Consumption:** kết quả được **đọc ở pass kế tiếp hoặc trả về đúng color target**. Texture tạm không được sử dụng có thể bị graph cull.
5. **Kích thước/format:** texture trung gian khớp nhu cầu camera, không tự chuyển HDR thành LDR hoặc ghi vào depth texture.
6. **Không alias nguy hiểm:** tránh dùng cùng handle làm source và render attachment trong **một pass** khi sampling.
7. **Thứ tự:** không tint trước khi cảnh được render hoặc sau khi camera đã ghi thẳng ra back buffer không sampleable.
8. **Đo lường:** kiểm output bằng ảnh và Frame Debugger/Render Graph tools, rồi đo GPU frame time, memory/bandwidth trên thiết bị đích.

## 2. Render Graph thay đổi cách tư duy về tài nguyên

Trong một pipeline dựng hình kiểu thủ công, code có thể tạo `RenderTexture`, set render target rồi blit nối tiếp. Với Render Graph, chúng ta **mô tả đồ thị các lượt đọc/ghi trước khi thực thi**, để hệ thống theo dõi vòng đời tài nguyên, sắp phụ thuộc, cắt bỏ pass không cần thiết và có thể tái sử dụng vùng nhớ khi an toàn.

```text
URP: opaque + skybox + transparent objects
                      │
                      ▼
           Camera Color [TextureHandle A]
                      │  declared READ
                      ▼
             PASS 1: TINT COLOR
                      │  declared WRITE
                      ▼
             Temporary Color [Handle B]
                      │  declared READ
                      ▼
             PASS 2: COPY BACK
                      │  declared WRITE
                      ▼
           Camera Color [TextureHandle A]
                      │
                      ▼
           URP postprocessing / final output
```

Đồ thị trên dành cho **bài lab hai pass**. Một hiệu ứng tối ưu khác có thể đổi hẳn color resource được dùng ở các pass sau, hoặc dùng một tiện ích blit của Render Graph; nhưng phải hiểu rõ **bên nào sở hữu camera color handle** và đường bàn giao output. Hai pass ở đây giúp quan sát mỗi cạnh read/write, tránh phỏng đoán rằng chỉ tạo một tấm ảnh tạm là đã thay ảnh trên màn hình.

### 2.1. Các khái niệm API chính

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| `ScriptableRendererFeature` | Gắn thêm pass vào một URP Renderer | Khởi tạo/giải phóng material, enqueue pass theo camera |
| `ScriptableRenderPass` | Lượt xử lý bổ sung do feature quản lý | Dùng `RecordRenderGraph` trong chế độ Render Graph |
| `RecordRenderGraph(RenderGraph, ContextContainer)` | Mô tả pass và tài nguyên ở lúc dựng graph | Không render trực tiếp bằng `Graphics.Blit` tại đây |
| `UniversalResourceData` | Dữ liệu resource của frame URP | Có `activeColorTexture` và trạng thái active back buffer |
| `TextureHandle` | Tay nắm logic của texture trong graph | **Không** phải `RenderTexture` để lưu xuyên frame |
| `TextureDesc` | Mô tả format, size, samples, depth, tên tạm | Sao mô tả source rồi điều chỉnh đích |
| `AddRasterRenderPass` | Tạo pass raster và nơi khai báo dependency | Dùng `UseTexture` / `SetRenderAttachment` |
| `AccessFlags.Read/Write` | Ý định truy cập resource | Khai báo chính xác để graph lập lịch |
| `RasterGraphContext` | Chứa command buffer khi pass được thực thi | Gọi `Blitter.BlitTexture` trong render function |
| Render Graph Viewer / Frame Debugger | Kiểm các pass, texture và thứ tự | Tùy phiên bản Unity có giao diện khác nhau |

**Quan trọng:** `TextureHandle` chỉ có nghĩa **bên trong graph/lượt ghi hiện hành**. Không lưu nó vào một field của `MonoBehaviour` để dùng frame sau; handle có thể được tái sử dụng hoặc trở nên không hợp lệ. Muốn texture tồn tại qua frame, phải dùng cách import/quản lý external texture đúng API và sở hữu vòng đời rõ ràng.

### 2.2. Sự khác nhau giữa setup và execute

Trong `RecordRenderGraph`, bạn có thể:

- Lấy resource handles từ `ContextContainer`.
- Tạo texture tạm bằng `renderGraph.CreateTexture(desc)`.
- Tạo pass và khai báo `builder.UseTexture(source, AccessFlags.Read)`, `builder.SetRenderAttachment(destination, 0, AccessFlags.Write)`.
- Gán data mà render function cần.

Chỉ trong `builder.SetRenderFunc(...)` mới phát lệnh vẽ/blit qua `RasterGraphContext.cmd`. Nếu cố gọi `context.cmd` ở `RecordRenderGraph` (nơi chưa có context tương ứng), hoặc dùng `CommandBuffer.Blit` trực tiếp ngoài graph, bạn đang phá ý tưởng quản lý tài nguyên của Render Graph.

## 3. Chuẩn bị project để tái hiện và kiểm đầu ra

### 3.1. Thiết lập tối thiểu

1. Tạo hoặc mở project Unity 6 đang dùng **Universal Render Pipeline**. Xác nhận URP Pipeline Asset được gán đúng cho Graphics/Quality của target.
2. Đảm bảo renderer dùng **Render Graph mode**. Nếu project bật **Compatibility Mode / Render Graph Disabled**, cần tắt tùy chọn ấy theo UI của phiên bản đang dùng; bài này **không** triển khai `Execute` legacy.
3. Tạo scene `ColorLab`: camera Game, một cube đỏ, một sphere xanh, nền trời hoặc background màu trung tính, một Canvas nhỏ để so kết quả. Chỉ một **Base camera** cho bản lab đầu.
4. Chọn URP Renderer Data thực sự được camera sử dụng (kiểm asset đang gán trong pipeline/quality và renderer index). Đừng thêm feature vào một Renderer Data khác rồi nghĩ pass đã chạy.
5. Để cấu hình đầu tiên dễ chẩn đoán: **tắt MSAA**, không dùng camera stacking hoặc XR, dùng render scale 1, một color format mặc định của URP.
6. Tạo shader `Hidden/Game/RenderGraphTint` và một `TintRendererFeature`. Kéo shader vào Inspector của Renderer Feature.
7. Chọn injection point **`BeforeRenderingPostProcessing`** để tint sau phần lớn nội dung scene nhưng trước các hiệu ứng hậu xử lý mặc định. Nếu không dùng postprocessing, vẫn cần xác nhận camera color tại mốc đó hợp lệ và không phải back buffer.
8. Kiểm scene trong **Game View** và **Development Player**. Đừng chỉ dựa vào Scene View vì feature minh họa có thể chủ động bỏ qua camera Editor/Scene View.

**Tại sao tắt MSAA khi mới học?** Texture đa mẫu (`MSAA`) có thể chưa là một màu texture đơn mẫu sampleable theo cùng kiểu `TEXTURE2D_X`. Cần resolve hoặc path phù hợp nếu bật MSAA; tắt nó ở lab giúp cô lập quan hệ input/output trước khi thêm trường hợp render phức tạp.

### 3.2. Tổ chức file trong project

```text
Assets/Game/Rendering/
    Shaders/
        RenderGraphTint.shader
    Runtime/
        TintRendererFeature.cs
    Settings/
        (tham chiếu tới URP Renderer Data hiện dùng)
Assets/Game/Scenes/
    ColorLab.unity
Assets/Game/Tests/
    (Edit/Play tests theo chính sách dự án)
```

Đừng đặt `TintRendererFeature.cs` trong thư mục `Editor`: bản Player cần runtime class này để dựng hiệu ứng. Các script **đọc cấu hình Editor/asset validation** mới thuộc Editor assembly. Shader phải được đưa vào Player bằng reference hợp lệ/variant policy phù hợp, không dựa vào `Shader.Find` với một đường tên có thể bị strip.

## 4. Shader HLSL: nhận màu từ Blitter và trả ra RGBA

Shader dưới đây có **hai pass trong cùng Material**:

- Shader pass **0 – Tint**: sample input, đổi RGB theo `_TintColor` và `_TintStrength`, giữ alpha.
- Shader pass **1 – Copy**: sample input và xuất nguyên RGBA để ghi texture tạm trở lại camera color.

`Blitter.BlitTexture` sử dụng cơ chế full-screen blit của URP; shader lấy texture đầu vào từ `_BlitTexture` theo các định nghĩa trong `Blit.hlsl`. Ví dụ hướng tới API URP/Render Graph đi kèm Unity 6; nếu package khác tên include hoặc signature, điều chỉnh theo bản đã pin.

### 4.1. RenderGraphTint.shader

```hlsl
Shader "Hidden/Game/RenderGraphTint"
{
    Properties
    {
        _TintColor ("Tint Color", Color) = (0.4, 0.8, 1.0, 1)
        _TintStrength ("Tint Strength", Range(0,1)) = 0.5
    }

    SubShader
    {
        Tags { "RenderPipeline" = "UniversalPipeline" }
        Cull Off
        ZWrite Off
        ZTest Always

        Pass
        {
            Name "Tint"
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment FragTint
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"

            half4 _TintColor;
            float _TintStrength;

            half4 FragTint(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);

                half4 color = SAMPLE_TEXTURE2D_X(
                    _BlitTexture, sampler_LinearClamp, input.texcoord);

                half strength = saturate(_TintStrength);

                color.rgb = lerp(
                    color.rgb,
                    color.rgb * _TintColor.rgb,
                    strength);

                return color; // Không thay alpha.
            }
            ENDHLSL
        }

        Pass
        {
            Name "Copy"
            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment FragCopy
            #include "Packages/com.unity.render-pipelines.core/Runtime/Utilities/Blit.hlsl"

            half4 FragCopy(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);

                return SAMPLE_TEXTURE2D_X(
                    _BlitTexture, sampler_LinearClamp, input.texcoord);
            }
            ENDHLSL
        }
    }

    Fallback Off
}
```

**Vì sao copy pass không phải “vẽ hình lại”?** Pass thứ hai chỉ sample texture tạm và ghi pixel sang camera color, không dựng lại meshes hay chạy script gameplay. Nó có **chi phí full-screen pass** riêng, nên chỉ là thiết kế dễ kiểm chứng; sau khi đúng mới cân nhắc luồng output tối ưu phù hợp với graph/URP version.

**Color space:** phép nhân tint này làm việc trong giá trị màu mà shader sample được ở injection point. Nếu URP chạy HDR/Linear, color texture có thể chứa giá trị sáng lớn hơn 1 và chưa qua tone mapping. Không làm `saturate(color.rgb)` bừa bãi; thao tác đó có thể cắt HDR highlights. `_TintStrength` được clamp, còn color HDR vẫn được giữ ở mức có thể.

**Alpha:** ví dụ giữ alpha, nhưng không bảo đảm mọi hiệu ứng cuối dùng alpha như nhau. Khi camera xuất vào RenderTexture có alpha cho composition, việc đổi alpha sai có thể làm overlay/scene UI bị trong suốt. Luôn test alpha ở target có yêu cầu.

## 5. C# Render Graph: khai báo read và write tách biệt

Ví dụ dùng `ScriptableRendererFeature` tạo material và một `ScriptableRenderPass` trong đó đăng ký **hai raster passes**. Ở mỗi pass, source là texture được **đọc**, destination là render attachment được **ghi**. Khả năng ghi lại color handle của camera trong pass thứ hai phải được kiểm theo URP version/target; phần nền tảng của bài là **không sample và render vào cùng một handle trong cùng pass**.

### 5.1. TintRendererFeature.cs

```csharp
using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.Universal;

public sealed class TintRendererFeature : ScriptableRendererFeature
{
    [Serializable]
    public sealed class TintSettings
    {
        public Shader shader;
        public Color tintColor =
            new Color(0.4f, 0.8f, 1.0f, 1.0f);

        [Range(0f, 1f)]
        public float strength = 0.5f;
    }

    [SerializeField]
    private TintSettings settings = new TintSettings();

    private static readonly int TintColorId =
        Shader.PropertyToID("_TintColor");

    private static readonly int TintStrengthId =
        Shader.PropertyToID("_TintStrength");

    private Material material;
    private TintPass pass;

    public override void Create()
    {
        CoreUtils.Destroy(material);
        material = settings != null && settings.shader != null
            ? CoreUtils.CreateEngineMaterial(settings.shader)
            : null;

        pass = new TintPass
        {
            // Lab: sau transparent, trước postprocessing.
            renderPassEvent =
                RenderPassEvent.BeforeRenderingPostProcessing
        };

        // Yêu cầu input màu ở điểm chèn.
        // Còn phải kiểm activeColorTexture trong Render Graph.
        pass.ConfigureInput(ScriptableRenderPassInput.Color);
    }

    public override void AddRenderPasses(
        ScriptableRenderer renderer,
        ref RenderingData renderingData)
    {
        if (pass == null || material == null)
            return;

        // Lab cơ bản: chỉ Base Game camera, tránh thêm 2 lần
        // vì SceneView/Preview/Overlay cameras.
        if (renderingData.cameraData.cameraType != CameraType.Game ||
            renderingData.cameraData.renderType !=
                CameraRenderType.Base)
            return;

        material.SetColor(
            TintColorId, settings.tintColor);

        material.SetFloat(
            TintStrengthId, settings.strength);

        pass.Setup(material);
        renderer.EnqueuePass(pass);
    }

    protected override void Dispose(bool disposing)
    {
        CoreUtils.Destroy(material);
        material = null;
        pass = null;
    }

    private sealed class TintPass : ScriptableRenderPass
    {
        private sealed class BlitData
        {
            public TextureHandle source;
            public Material material;
            public int shaderPass;
        }

        private Material material;

        public void Setup(Material sharedMaterial)
        {
            material = sharedMaterial;
        }

        public override void RecordRenderGraph(
            RenderGraph renderGraph,
            ContextContainer frameData)
        {
            if (material == null)
                return;

            UniversalResourceData resources =
                frameData.Get<UniversalResourceData>();

            // Back buffer không bảo đảm là texture để sample.
            if (resources.isActiveTargetBackBuffer)
                return;

            TextureHandle cameraColor =
                resources.activeColorTexture;

            if (!cameraColor.IsValid())
                return;

            // Tạo texture tạm cùng kích thước/format camera.
            TextureDesc description =
                renderGraph.GetTextureDesc(cameraColor);

            description.name = "_TintIntermediateColor";
            description.clearBuffer = false;
            description.depthBufferBits = DepthBits.None;

            // Lab: dùng texture màu đơn mẫu (không MSAA).
            description.msaaSamples = MSAASamples.None;

            TextureHandle intermediate =
                renderGraph.CreateTexture(description);

            // PASS 1:
            // cameraColor (READ) -> intermediate (WRITE)
            using (var builder =
                renderGraph.AddRasterRenderPass<BlitData>(
                    "Tint RG - Camera to Intermediate",
                    out var data))
            {
                data.source = cameraColor;
                data.material = material;
                data.shaderPass = 0;

                builder.UseTexture(
                    data.source, AccessFlags.Read);

                builder.SetRenderAttachment(
                    intermediate, 0, AccessFlags.Write);

                builder.SetRenderFunc(
                    (BlitData passData,
                     RasterGraphContext context) =>
                    {
                        Blitter.BlitTexture(
                            context.cmd,
                            passData.source,
                            new Vector4(1f, 1f, 0f, 0f),
                            passData.material,
                            passData.shaderPass);
                    });
            }

            // PASS 2:
            // intermediate (READ) -> cameraColor (WRITE)
            // Việc xuất kết quả trở lại cameraColor khiến
            // pass tiếp theo của URP sử dụng ảnh đã tint.
            using (var builder =
                renderGraph.AddRasterRenderPass<BlitData>(
                    "Tint RG - Intermediate to Camera",
                    out var data))
            {
                data.source = intermediate;
                data.material = material;
                data.shaderPass = 1;

                builder.UseTexture(
                    data.source, AccessFlags.Read);

                builder.SetRenderAttachment(
                    cameraColor, 0, AccessFlags.Write);

                builder.SetRenderFunc(
                    (BlitData passData,
                     RasterGraphContext context) =>
                    {
                        Blitter.BlitTexture(
                            context.cmd,
                            passData.source,
                            new Vector4(1f, 1f, 0f, 0f),
                            passData.material,
                            passData.shaderPass);
                    });
            }
        }
    }
}
```

### 5.2. Đọc code theo “hợp đồng tài nguyên”

| Đoạn code | Tác dụng | Sai lầm cần tránh |
| --- | --- | --- |
| `resources.activeColorTexture` | Lấy color của camera tại thời điểm pass | Tự giả định handle này luôn là một texture sampleable |
| `resources.isActiveTargetBackBuffer` | Kiểm đang ghi thẳng ra back buffer | Sample back buffer như texture bình thường |
| `renderGraph.GetTextureDesc(source)` | Sao mô tả format/size phục vụ texture tạm | Tạo tạm cố định 1920×1080 bất kể camera |
| `description.depthBufferBits = DepthBits.None` | Đích màu không cần depth | Tạo depth attachment dư hoặc sai định dạng |
| `description.msaaSamples = MSAASamples.None` | Texture trung gian đơn mẫu | Cho rằng source MSAA tự được resolve dù chưa kiểm |
| `CreateTexture(description)` | Tạo tài nguyên tạm được Render Graph quản lý | Lưu handle xuyên frame hay tự Destroy nó |
| `builder.UseTexture(source, Read)` | Khai báo pass sample source | Quên dependency đầu vào |
| `builder.SetRenderAttachment(dest,0,Write)` | Khai báo pass vẽ vào destination | Dùng chính source làm attachment trong cùng pass |
| `builder.SetRenderFunc` | Chạy Blitter ở lúc graph thực thi | Phát lệnh GPU ở lúc graph chỉ đang record |
| Pass 2: `intermediate → cameraColor` | Kết quả được trả về color target đang sử dụng | Chỉ ghi texture tạm rồi không ai đọc |
| `Dispose` của feature | Giải phóng Material do feature tạo | Leak material khi reload Renderer Data |

**Điểm hạn chế của lab:** không nên xem hai-pass copy-back là mẫu tối ưu nhất. Đây là một thiết kế **rõ dependency** cho một camera Game đơn giản. Khi nâng lên render path dùng **RenderGraphUtils.AddBlitPass**, output handoff hoặc custom attachment mapping, phải kiểm contract tài nguyên của URP version đang dùng. Không trộn một phương thức cập nhật `cameraColor` của phiên bản khác vào code mà chưa xác minh setter/hành vi thực tế.

### 5.3. Tại sao không để source == destination trong một pass?

Sai về ý tưởng:

```csharp
// PHẢN VÍ DỤ: cùng một handle vừa sample vừa render vào
// trong một lượt raster thông thường.
builder.UseTexture(
    cameraColor, AccessFlags.Read);

builder.SetRenderAttachment(
    cameraColor, 0, AccessFlags.Write);
```

Việc đọc texture đang được chính pass ghi có thể gây xung đột tài nguyên hoặc feedback không xác định, tùy hardware/API. Một số kỹ thuật **input attachments/framebuffer fetch** có cơ chế đặc biệt và điều kiện rõ riêng, **không tương đương** một full-screen blit đọc camera color như ví dụ. Hãy dùng **ping-pong texture A→B→A** qua **hai passes**, hoặc một đường xuất output khác được Render Graph/URP hỗ trợ.

### 5.4. Khi nào một pass bị graph loại bỏ?

Pass có thể không đóng góp vào output cuối nếu **output của nó không được đọc và không có side effect được khai báo phù hợp**. Ví dụ chỉ tạo `intermediate` và pass tint ghi vào đó, nhưng không có pass copy hoặc không cập nhật tài nguyên color sẽ đi tiếp: graph có thể cull tint pass. Điều này không nhất thiết là bug hệ thống; lỗi là **thiếu đường sử dụng kết quả**.

Trong công cụ Render Graph, cần quan sát được:

```text
CameraColor -> [Tint RG - Camera to Intermediate]
                 output: _TintIntermediateColor
                 |
                 v
              [Tint RG - Intermediate to Camera]
                 output: CameraColor
                 |
                 v
           Postprocess / Final camera output
```

Nếu pass tint bị cull, hỏi “**ai đọc intermediate?**” trước khi thêm một cờ chống cull. Vô hiệu hóa culling chỉ để “ép hiệu ứng xuất hiện” có thể lãng phí GPU và che lỗi dependencies; nếu pass thật có side effects, cần khai báo đúng theo API version.

## 6. Kiểm thử ngay trong Editor: nguồn màu và kết quả màu

### 6.1. Kiểm thử theo trình tự có thể tái hiện

1. Chạy scene `ColorLab` với **feature tắt**, chụp ảnh baseline: cube đỏ, sphere xanh, nền, Canvas. Ghi HDR/Quality/Renderer asset.
2. Bật feature, chọn `TintColor = (1,1,1)`, `Strength = 1`. Kết quả nên gần như **không đổi** (sai khác do đường sampling/color format vẫn cần kiểm).
3. Chọn `TintColor = (0.4,0.8,1.0)` và `Strength = 0`. Màn hình phải gần như baseline.
4. Chọn `Strength = 1`, quan sát đỏ giảm nhiều hơn xanh; alpha của input không bị thay đổi theo công thức.
5. Giảm strength về 0.5; so pixel ở **cùng vị trí** trong capture đầu/cuối. Với HDR/tone mapping, số RGB cuối trên màn không nhất thiết bằng công thức trực tiếp nếu sau đó URP còn xử lý màu.
6. Dùng **Frame Debugger** hoặc Render Graph Viewer/công cụ tương đương của Unity version đang dùng, xác nhận tên **hai pass**, thứ tự và texture đầu vào/đầu ra.
7. Chuyển render scale từ 1 sang mức khác, đổi độ phân giải Game View, xác nhận texture tạm bám theo camera descriptor chứ không bị stretch/crop sai.
8. Tắt/bật postprocessing và camera stacking (chỉ sau khi lab cơ bản đạt); quan sát sự khác nhau của vị trí hiệu ứng.
9. Build Development Player trên thiết bị đại diện, kiểm shader đã đi vào build, log không có lỗi shader/Render Graph và ảnh không bị đen/hồng.
10. Profile CPU/GPU/bandwidth/memory trước và sau trên **cùng scene, camera path, target và quality**.

**Đừng lấy ảnh chụp Game View làm chứng cứ duy nhất.** Shader có thể hoạt động trong Editor nhưng bị strip ở Player, graphics API khác hoặc gặp vấn đề UV/XR trên thiết bị. Muốn kết luận “pass đúng trên target”, phải chạy thật.

### 6.2. Biểu mẫu ghi kết quả của một pass

| Mục | Giá trị cần ghi |
| --- | --- |
| Unity/URP version | Đúng package và Engine revision |
| Graphics API và platform | Ví dụ Vulkan Android hoặc Direct3D Windows |
| Camera | Game/Base; có overlay, HDR, MSAA, XR không |
| Renderer Data | Asset thực có TintRendererFeature |
| Injection point | `BeforeRenderingPostProcessing` |
| Source | `activeColorTexture`, kích thước/format/samples |
| Intermediate | `_TintIntermediateColor`, kích thước/format/samples |
| Pass 1 | Read cameraColor, write intermediate |
| Pass 2 | Read intermediate, write cameraColor |
| Material/shader | `Hidden/Game/RenderGraphTint`, pass indices 0/1 |
| Output sample | Baseline vs tint, alpha/gradient, UI ảnh hưởng |
| Metrics | CPU/GPU frame time, memory, GC, resolution |
| Kết luận | PASS/FAIL, giới hạn đã thử và log/screenshot |

Nếu graph tool chỉ hiện **resource identifier nội bộ** chứ không hiện tên Unity object, dùng tên pass/texture rõ ràng và correlation theo Frame Debugger; không suy từ một ID duy nhất rằng đó luôn là camera color ở mọi frame.

## 7. Camera, back buffer, MSAA, HDR và XR: những chỗ dễ sai

### 7.1. Back buffer không phải camera color texture sampleable

Ở một số thời điểm/cấu hình, `activeColorTexture` có thể trỏ tới **back buffer**. Nếu truy cập back buffer như texture để sample không được URP hỗ trợ, ví dụ có guard `resources.isActiveTargetBackBuffer` và **bỏ pass**.

Cần làm gì khi bị skip?

- Xác nhận injection point: có thể pass được chèn quá muộn, sau khi URP đã chuyển output sang target cuối.
- Chọn vị trí mà color vẫn là **intermediate texture** sampleable theo URP version, hoặc dùng cơ chế camera texture copy phù hợp.
- Kiểm renderer/quality có đang bật intermediate color textures không; tùy URP, việc yêu cầu color input có thể ảnh hưởng cách renderer tạo texture nhưng **không bảo đảm** ở mọi path.
- Không xóa guard để “thử vận may” trên Player. Nếu không sample được, cần thiết kế một đường đi hợp lệ chứ không đọc back buffer.

### 7.2. Camera stacking và UI

Một **Base Camera** và **Overlay Camera** có thể cùng góp vào ảnh cuối. Ví dụ `AddRenderPasses` chủ động chỉ enqueue trên Base Game Camera:

- Tint có thể **chỉ tác động phần scene do Base camera vẽ** trước khi Overlay camera thêm UI/vật thể.
- Nếu muốn tint **toàn bộ stack sau khi compositing**, phải đặt pass ở vị trí và đường camera render target phù hợp với renderer stack đó; điều này cần một thiết kế riêng, không chỉ bỏ kiểm `CameraRenderType.Base`.
- Với **Screen Space - Overlay Canvas**, UI có thể được vẽ **sau** một số pass hậu xử lý; không giả định tint sẽ đổi màu toàn bộ text/nút UI.
- Trên camera dùng **RenderTexture riêng**, hãy kiểm target, alpha, viewport và output của camera; không lấy màn hình Editor làm chuẩn cho capture/export.

**Bài lab cố ý chỉ một camera** để source/output có thể nhận diện. Thêm camera stacking là một ca regression nâng cao.

### 7.3. MSAA và texture resolve

MSAA lưu nhiều sample màu/pixel ở attachment. Nếu source cameraColor **vẫn là MSAA texture**, fragment shader sample `TEXTURE2D_X` kiểu thông thường có thể không hợp lệ. Cần:
- Dùng một điểm chèn sau khi URP đã resolve sample theo path tương ứng.
- Hoặc dùng API/copy/resolve được hỗ trợ bởi Render Graph và graphics API.
- Giữ descriptor đích không MSAA nếu cần sample đơn mẫu, **nhưng** chỉ đổi `description.msaaSamples` của destination **không tự resolve source**.
- Test ở 1× rồi 2×/4× MSAA theo target, kiểm Editor/Android/iOS và device API.

Một lỗi phổ biến là lấy source cameraColor MSAA, tạo intermediate no-MSAA, rồi tin Render Graph tự giải quyết mọi kiểu sampling chỉ vì destination hợp lệ. Graph biết dependency, **không tự sửa nghĩa shader sampling**.

### 7.4. HDR, sRGB và thứ tự postprocessing

Nếu pass chạy **trước tone mapping**, màu chưa nhất thiết nằm trong khoảng 0..1. Shader tint phải coi rõ đang thao tác trong **linear/HDR working space** hay dữ liệu LDR sau hậu xử lý. Màu `_TintColor` do Inspector gửi qua material có thể được chuyển đổi theo color space/pipeline và không nhất thiết là ba giá trị sRGB hiển thị trên màn.

Những lỗi dễ gặp:

- Ghi texture tạm với format LDR 8-bit trong khi source HDR cần giá trị >1 → mất highlight.
- Dùng gamma-correct/hard-coded sRGB trong một shader đang nhận linear input → màu sai.
- Chèn tint trước bloom làm bloom cũng mang màu tint; chèn sau bloom cho cảm giác khác.
- Dùng alpha = 1 ở output khi target cần giữ alpha cho post-composition → mất transparency.
- Lấy screenshot qua một pipeline color management khác rồi so từng RGB như cùng không gian màu.

Đối với lab, **sao descriptor của camera color** giúp tránh phần lớn mismatch kích thước/format. Tuy nhiên phải xác nhận descriptor có thích hợp làm render attachment và sample texture trong từng path; khi có XR/MSAA/resolve, cần thay đổi có chủ đích.

### 7.5. Dynamic resolution, XR, UV và viewport

- Với **dynamic resolution/render scale**, kích thước color buffer có thể khác màn hình thật. Đừng hard-code UV từ `Screen.width` hoặc tự cấp texture tạm kích thước cố định.
- Với **XR single-pass instanced/multiview**, texture dimension/slices và các macros stereo phải phù hợp. `TEXTURE2D_X` và `UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX` hỗ trợ đường shader thích hợp trong các trường hợp được package hỗ trợ, nhưng **không chứng minh** ví dụ đã an toàn với mọi XR mode.
- Lật UV/viewport: một số nguồn ảnh/camera target/graphics API có hướng UV khác. Dùng đường Blitter được URP hỗ trợ và kiểm ảnh bằng mẫu bất đối xứng (góc trái đỏ, góc phải xanh), không chỉ dùng nền đồng màu.
- Với split-screen, picture-in-picture hoặc camera target viewport khác 0, phải kiểm toàn bộ vùng render và scissor; pass full-screen có thể phủ sai nếu cấu hình camera khác lab.

**Không tuyên bố “chạy URP là XR-ready”.** Hãy bật XR từng mode, kiểm mỗi mắt và GPU capture thực tế trước khi thông qua.

## 8. Phân tích chi phí GPU và lựa chọn tối ưu

Pass màu toàn màn hình nghe có vẻ nhẹ, nhưng hai pass liên tiếp **đọc và ghi gần như mọi pixel**. Trên điện thoại, bandwidth/overdraw/tile memory có thể quan trọng hơn số dòng C#.

### 8.1. Ước lượng sơ bộ

Giả định camera buffer `1920 × 1080`, mỗi pixel **RGBA8 = 4 bytes**, không MSAA:

```text
Pixels = 1920 × 1080 = 2.073.600
Một texture RGBA8 = 2.073.600 × 4
                     = 8.294.400 bytes
                     ≈ 7,91 MiB

Pass Tint:
  đọc cameraColor, ghi intermediate
  ≈ 8,29 MB + 8,29 MB = 16,59 MB

Pass Copy:
  đọc intermediate, ghi cameraColor
  ≈ 8,29 MB + 8,29 MB = 16,59 MB

Tổng lưu lượng tối thiểu theo mô hình lý tưởng:
  ≈ 33,18 MB / frame
  60 FPS ⇒ ≈ 1,99 GB/s
```

Đây là **mô hình đếm byte lý tưởng**, không phải bandwidth GPU đo được. Hardware có tile caching, blending/compression, render target layout, shader texture fetch và driver overhead; lưu lượng thực có thể khác. Nếu **RGBA16F** (8 bytes/pixel), dữ liệu logic tăng gấp đôi; HDR/alpha/MSAA/scale là lý do phải **profile trên thiết bị**.

### 8.2. Khi nào tối ưu một pass?

Chỉ sau khi pass đúng về hình ảnh:

1. Xác định GPU-bound hay CPU-bound bằng Profiler và công cụ thiết bị.
2. Kiểm graph có thể **bỏ pass copy-back** khi cập nhật đường sử dụng output chính thức cho các pass sau **theo URP version** hay không.
3. Nếu dùng helper `RenderGraphUtils.AddBlitPass`, xác minh access/culling và output handoff; đừng dùng tool convenience như cách né dependency.
4. Cân nhắc **downsample** cho hiệu ứng thật sự phù hợp (blur/bloom) nhưng tint toàn ảnh ở nửa độ phân giải có thể làm giảm độ sắc nét không đáng.
5. Với một phép nhân màu đơn giản, cân nhắc tích hợp vào một **postprocess pass đã có** nếu kiến trúc cho phép; tránh tự tạo thêm full-screen copy.
6. Kiểm quality tiers: trên máy yếu có thể giảm cường độ/tắt hiệu ứng thị giác nếu game design đồng ý, nhưng **không** thay đổi màu thông tin gameplay quan trọng gây mất khả năng nhận biết.
7. Kiểm **độ tương đương giữa screenshots**, bao gồm alpha, HDR, tone map, UI, XR và độ phân giải trước khi chốt tối ưu.
8. Đo lại p50/p95 GPU frame time, memory, power/thermal state (nếu OS báo), startup và tải scene, không dựa vào con số từ lý thuyết.

**Render Graph không tự làm một phép full-screen tint miễn phí.** Nó giúp quản lý dependency và tài nguyên; shader sampling, số pass và băng thông vẫn là chi phí GPU thực.

## 9. Khi code không xuất hiện: bảng chẩn đoán theo dấu vết

| Triệu chứng | Khả năng cần kiểm tra | Phép thử ưu tiên |
| --- | --- | --- |
| Renderer Feature đã tạo nhưng scene không đổi | Thêm vào sai URP Renderer Data/quality, shader chưa gán | Kiểm asset thực và `AddRenderPasses` có enqueue |
| Pass không xuất hiện trong graph | Camera type bị lọc, Compatibility Mode, graph cull | Kiểm camera Game/Base, mode, output consumed |
| Có pass nhưng màn đen | Source không sampleable/backbuffer/MSAA; shader UV/format sai | Xem resource handles/attachments, tắt MSAA, test Copy shader |
| Texture tạm có màu đúng nhưng màn không đổi | Output không được trả lại camera hoặc không được đọc | Xem pass copy/handoff |
| Material hoạt động trong Editor nhưng Player hồng | Shader compile/strip/variant/graphics API | Player logs, shader reference, target API |
| Tint đổi cả UI khi không mong muốn | Injection point/camera rendering path khác dự kiến | Kiểm Canvas mode và camera stack |
| Base scene có tint, Overlay UI không tint | Pass chạy trước compositing Overlay | Chọn đúng đường camera composite, test stack |
| Kết quả bị lật hoặc lệch khung | Blit UV/viewport/RTHandle/dynamic resolution | Test ảnh bất đối xứng và render scale |
| HDR highlight biến mất | Texture tạm LDR hoặc shader clamp RGB | So source/destination graphics format/tone mapping |
| Alpha bị sai trên RenderTexture | Shader làm mất alpha hoặc blending khác | Kiểm `color.a` và clear/composition |
| Bật MSAA thì mất hiệu ứng | Source chưa resolve/không sampleable | Chọn resolve path hoặc injection point hợp lệ |
| XR chỉ đúng một mắt | Texture dimension/slice/stereo macros/viewport | Test XR mode, per-eye captures |
| Lỗi “resource read/write same pass” | Dùng một handle cho cả sampler/attachment | Tách texture tạm A→B, copy ở pass sau |
| Frame time tăng mạnh trên mobile | Hai full-screen copies, HDR/bandwidth | Profile GPU, thử tối ưu output path hoặc giảm passes |
| Debugger không có pass tên mong đợi | Pass cull, feature không chạy hoặc label thay đổi | Dùng tên pass cố định và kiểm graph viewer |
| Graphics.Blit từ code ngoài Render Graph vẫn chạy | Legacy path, không khai báo dependencies | Dùng `RecordRenderGraph` và builder đúng chế độ |

### 9.1. Checklist tối thiểu trước khi quy shader sai

1. Feature được gắn vào **Renderer Data hiện dùng**.
2. Camera là **Game/Base camera** của lab, không phải Preview/SceneView.
3. Không bật **Render Graph Compatibility Mode**.
4. `resources.isActiveTargetBackBuffer` là false tại injection point (nếu true, thiết kế lại).
5. `cameraColor.IsValid()` và mô tả source hợp lệ.
6. Source color **đã render scene** và phù hợp cho shader sampling (không phải unresolved MSAA path).
7. Destination khác source **trong mỗi pass**; đúng format, size, depth none.
8. Pass 1 thực sự ghi intermediate, pass 2 đọc intermediate và ghi camera color.
9. Material shader có pass 0/1 tương ứng, shader được đưa vào Player.
10. Postprocessing hoặc camera stacking **không ghi đè output** theo cách không mong muốn.

**Một Frame Debugger screenshot không thay thế Player QA:** phải kiểm lại trên graphics API, device class và quality settings được cam kết hỗ trợ.

## 10. Kiểm thử có kế hoạch: Edit Mode, Play Mode và Player

### 10.1. Mức kiểm thử

| Mức | Kiểm được | Không chứng minh |
| --- | --- | --- |
| **Edit Mode** | Shader asset tồn tại, feature settings hợp lệ, cấu hình default, script compile, injection point | Dữ liệu GPU thực hay màu cuối trên điện thoại |
| **Play Mode Editor** | Pass được enqueue với camera Game, scene hiển thị đúng, thay strength | Driver/RT layout/alpha/UV của mọi Player |
| **Development Player** | Shader được build, URP Render Graph path trên target, log/Frame capture | Build Release stripping khác hay toàn bộ GPU hiện có |
| **Release-like Player** | Hình ảnh và frame budget theo cấu hình phát hành | Kết quả trên mọi máy nếu chưa lấy đủ mẫu |
| **Device/graphics API matrix** | HDR, MSAA, dynamic resolution, XR, camera stack trên đúng target | Không suy rộng sang mode chưa kiểm |

Với project có nhiều nền tảng, lập ma trận theo **Windows Direct3D/Vulkan**, **Android Vulkan/OpenGLES (nếu hỗ trợ)**, **iOS Metal**, WebGL (nếu URP version/target có hỗ trợ thực tế) và XR runtime có trong sản phẩm. Không cần test một API/nền tảng dự án không phát hành.

### 10.2. Bảng regression đề xuất

| Case | Cấu hình | Điều cần quan sát |
| --- | --- | --- |
| **C1** | Tint strength 0 | Ảnh giống baseline |
| **C2** | TintColor trắng, strength 1 | Ảnh gần baseline |
| **C3** | Tint xanh, strength 1 | RGB đổi như công thức; alpha giữ |
| **C4** | Game View đổi 16:9 → 4:3 | Không crop/stretch/offset |
| **C5** | HDR bật/tắt | Không mất highlight ngoài thiết kế |
| **C6** | MSAA bật/tắt | Có xử lý resolve phù hợp hoặc feature báo chưa hỗ trợ |
| **C7** | Render scale 1 → 0.75 | Kích thước intermediate đúng theo camera |
| **C8** | Base + Overlay camera | Chỉ màu những layer đã định nghĩa |
| **C9** | Build Player Android/iOS | Shader không bị strip; GPU frame time trong ngân sách |
| **C10** | XR single/multi-pass (nếu hỗ trợ) | Hai mắt đúng, không mất slice/UV |
| **C11** | RenderTexture camera đích có alpha | Alpha không bị ghi sai |
| **C12** | Feature tắt/bật và unload renderer | Không leak Material hoặc texture persistent |
| **C13** | Postprocess bloom/tone mapping đổi | Thứ tự tint nhất quán theo injection point |
| **C14** | Full-screen effect khác cùng graph | Không read/write feedback, output vẫn được consume |

### 10.3. Dữ liệu CI nên ghi

Trong CI/QA ghi **Unity/URP version, build ID, render pipeline asset, renderer data GUID, graphics API, scene, camera mode, quality tier, shader pass index và log lỗi**. Ảnh so sánh có thể làm tự động bằng công cụ snapshot nếu setup cố định, nhưng không dùng so pixel tuyệt đối giữa hai GPU khác nhau khi HDR/tone mapping/precision khác; cần tolerance và **test bằng mắt trên thiết bị thật** cho chất lượng cảm nhận.

## 11. Bài thực hành: bộ lọc màu cho màn dưới nước

### 11.1. Đề bài và dữ kiện

Game Unity `SkyHarbor` có scene `UnderwaterLab`. Người học tạo **URP Renderer Feature** áp màu xanh cho camera khi nhân vật bơi qua cổng dưới nước. Scene có một cube đỏ, một sphere xanh, một vùng màu xám, và một UI text. Dữ liệu và ngưỡng sau là **giả định của bài**, không phải tính năng mặc định hoặc con số benchmark Unity.

- Target ban đầu là **Windows Development Player**, **Game/Base camera**, **URP Render Graph bật**, `MSAA Off`, `renderScale = 1`, không dùng XR/camera stacking.
- Shader tint dùng `T = (0.4, 0.8, 1.0)` và strength `s = 0.5`.
- Input pixel để kiểm phép tính: `C_in = (0.8, 0.5, 0.2, 0.7)` trong **cùng không gian màu shader**.
- Thực hành Render Graph bắt buộc dùng `CameraColor A → Intermediate B → CameraColor A` qua hai passes; mỗi pass **không** đọc và ghi cùng texture.
- Bản baseline P95 GPU frame time trên thiết bị kiểm là **11,0 ms**; sau thêm feature theo giả định là **12,4 ms**. Ngân sách nhóm đặt là **P95 GPU ≤ 13,0 ms** ở cùng scene, resolution và quality.
- Nếu màn hình 1920×1080 RGBA8, giả định đọc/ghi toàn bộ pixel không nén với 4 bytes/pixel để tính **chi phí lý thuyết**, không gọi đó là phép đo hardware.
- Lượt thử mở rộng: **Camera Overlay UI**, **render scale 0.75**, **MSAA 4×** và một bản **Android Player**. Các lượt mở rộng là **test riêng**, không gộp điều kiện cùng lúc.

**Yêu cầu:**

1. Phân biệt vai trò `ScriptableRendererFeature`, `ScriptableRenderPass.RecordRenderGraph`, `TextureHandle` và `RasterGraphContext`.
2. Vẽ graph có tên **hai pass và hai resource**, ghi mỗi cạnh Read/Write, chỉ ra pass nào trả output về camera color.
3. Tính RGB/alpha mới với `C_in=(0.8,0.5,0.2,0.7)`, `T=(0.4,0.8,1.0)`, `s=0.5`.
4. Vì sao **một pass** vừa `UseTexture(cameraColor, Read)` vừa `SetRenderAttachment(cameraColor, Write)` là không hợp lệ theo thiết kế full-screen sampling của bài?
5. Nếu chỉ chạy pass Tint và ghi intermediate nhưng không có pass copy, vì sao ảnh màn hình có thể không đổi và pass bị cull?
6. Vì sao code phải kiểm `isActiveTargetBackBuffer` và `TextureHandle.IsValid()`? Khi guard skip, nên điều tra điều gì?
7. Với 1920×1080 RGBA8, tính byte/MiB của một texture và lưu lượng **hai passes** theo mô hình mỗi pass đọc một lần/ghi một lần. Ước lượng ở 60 FPS.
8. Đánh giá P95 GPU baseline 11,0 ms, candidate 12,4 ms so với ngưỡng 13,0 ms. Có thể coi tất cả thiết bị đã đạt chưa?
9. Nêu rủi ro khi bật **MSAA 4×**, giảm render scale xuống 0.75 và chèn Overlay camera/UI; cần kiểm những bước nào?
10. Đề xuất checklist tối thiểu tám ca Player/Editor regression, gồm shader, HDR/alpha, input/output graph, dynamic resolution, device và Perf.

### 11.2. Tự đối chiếu và lời giải

**Câu 1.** RendererFeature là nơi sở hữu/cấu hình một pass; `RecordRenderGraph` đăng ký graph và tài nguyên; `TextureHandle` là tay nắm logic cho texture trong graph, không được lưu xuyên frame; `RasterGraphContext` cung cấp command buffer khi pass chạy. Code `SetRenderFunc` mới thực sự phát lệnh Blitter.

**Câu 2.** Pass `Tint RG - Camera to Intermediate`: **đọc CameraColor A**, **ghi Intermediate B**. Pass `Tint RG - Intermediate to Camera`: **đọc B**, **ghi A**. Các pass URP sau đó dùng A đã tint. Trong một pass, source và destination phải là **hai handles khác nhau** theo mô hình của bài.

**Câu 3.** `C_in·T = (0.8×0.4, 0.5×0.8, 0.2×1.0) = (0.32, 0.40, 0.20)`. Với `s=0.5`: RGB output `(0.8+0.32)/2=0.56`, `(0.5+0.40)/2=0.45`, `(0.2+0.20)/2=0.20`. Alpha giữ `0.7`. Kết quả **`C_out=(0.56,0.45,0.20,0.70)`**. Không tự apply tone mapping khác vào phép tính shader này.

**Câu 4.** Đó là **feedback read/write cùng resource trong một pass** khi shader đang sample chính attachment đang ghi; nhiều API/hardware không cho hành vi xác định với kiểu blit này. Phải tách A→B và B→A, hoặc dùng cơ chế riêng được Render Graph/hardware hỗ trợ với contract rõ.

**Câu 5.** Nếu B không được pass sau đọc/bàn giao, kết quả không nối tới ảnh camera. Render Graph có thể loại pass không đóng góp output. Hướng sửa là **consume B** hoặc thay đổi luồng color handle một cách đúng API, không chỉ ép `AllowPassCulling(false)` mà để kết quả cô lập.

**Câu 6.** Khi active color đang là back buffer hoặc handle không hợp lệ, không thể mặc nhiên sample nó. Kiểm injection point, renderer asset/quality, camera type, intermediate color path, postprocess/stack và target; không bỏ guard mù quáng.

**Câu 7.** Số pixels `1920×1080=2.073.600`, một RGBA8 texture `8.294.400 bytes ≈ 7,91 MiB`. Hai full-screen passes: `4×8.294.400 = 33.177.600 bytes ≈ 33,18 MB/frame` theo mô hình, tương đương khoảng `1,99 GB/s` ở 60 FPS. Đây là **lý thuyết**, không đo GPU bandwidth thực.

**Câu 8.** P95 tăng `12,4 − 11,0 = 1,4 ms`, còn dưới ngưỡng `13,0 ms` nên **PASS mẫu trên thiết bị kiểm**. Chưa đủ kết luận cho Android, XR, HDR/MSAA hoặc nhiều GPU khác; vẫn cần Player QA và đo riêng trên target.

**Câu 9.** MSAA 4× có thể làm source chưa resolve/sampleable; cần resolve hoặc injection point phù hợp, không chỉ sửa mô tả destination. Render scale 0.75 đòi dimension/UV/viewport theo camera, không hard-code 1920×1080. Overlay UI có thể nằm sau pass tint hoặc áp một đường màu khác; cần xác định màu mong muốn và test camera stack cụ thể.

**Câu 10.** Ví dụ: (a) strength 0; (b) tint trắng; (c) tint xanh cùng pixel test; (d) source/dest read/write distinct, graph pass không cull; (e) HDR/alpha; (f) resize/render scale; (g) MSAA resolve; (h) Base/Overlay camera; (i) Player Windows/Android và graphics API; (j) shader variants/stripping; (k) XR per-eye nếu phát hành; (l) GPU P95/memory/bandwidth trên thiết bị đích.

### 11.3. Tiêu chí hoàn thành

- Nắm được sự khác nhau giữa **Render Graph** và lối ghi command buffer legacy trong URP.
- Cài đúng Renderer Feature trong URP Renderer Data thực sự được camera sử dụng, với Render Graph bật.
- Viết full-screen tint shader đọc `_BlitTexture`, giữ alpha, chấp nhận texture HDR theo định nghĩa.
- Đăng ký hai raster passes với `TextureHandle` đúng lifetime và quan hệ **read → write → read → write**.
- Kiểm được texture source/destination, format/size và output thực sự đi tới camera, không chỉ nằm trong temporary resource.
- Biết chẩn đoán back buffer, MSAA, camera stack, dynamic resolution, XR, shader compile/strip, và culling.
- Đánh giá chi phí GPU/bandwidth, xác nhận bằng Frame Debugger/Render Graph Viewer và Unity Profiler trên Player build.
- Viết được test/QA theo scene, platform, quality, shader và color correctness trước khi tối ưu số pass.

**Kết quả cần đạt:** người học tự triển khai được một lượt xử lý màu bằng URP Render Graph, khai báo chính xác color texture đầu vào và texture đích, hiểu vì sao không được đọc/ghi chồng cùng handle trong một raster pass thông thường, trả kết quả về luồng render của camera, đồng thời kiểm chứng màu, alpha, kích thước/format, thứ tự passes và tác động GPU trên thiết bị đích thay vì chỉ dựa vào việc Game View “trông có vẻ đúng”.
