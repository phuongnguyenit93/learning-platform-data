# Thiết kế shader cho sprite, UI và hiệu ứng đặc biệt

## 1. Bài toán: một hiệu ứng hình ảnh, ba ngữ cảnh render

Trong một game Unity, cùng ý tưởng “nhân vật nhấp nháy khi trúng đòn” có thể xuất hiện trên `SpriteRenderer` của nhân vật, biểu tượng máu trong `Canvas` và ảnh chân dung trong một `RenderTexture`. Tuy nhiên, shader chạy đúng trên sprite trong Scene **không đương nhiên** dùng được cho `UI.Image`: cách truyền màu đỉnh, thứ tự vẽ, stencil mask, clip rect và render pipeline có thể khác.

Shader là chương trình quyết định màu sắc, độ trong suốt và một phần cách pixel/vertex được xử lý khi GPU dựng hình. `Material` là tài nguyên chứa shader và những giá trị điều khiển shader; các Component như `SpriteRenderer`, `MeshRenderer`, `Image` hay `RawImage` quyết định **khi nào và ở đâu** vật liệu được vẽ.

Trong phạm vi `GAME_UNITY`, bài tập trung vào quy trình đưa hiệu ứng từ ý tưởng đến **Sprite, UI, Prefab, Scene và bản build trên thiết bị đích**, thay vì chỉ tạo một Shader Graph đẹp trong cửa sổ preview.

Mục tiêu:

1. Chọn đúng kiểu shader cho **sprite 2D, uGUI và hiệu ứng đặc biệt** theo Built-in/URP/HDRP.
2. Hiểu alpha blending, clip, màu đỉnh, UV và những lỗi điển hình khi dùng Sprite Atlas hoặc UI Mask.
3. Tạo một shader sprite đổi màu khi trúng đòn, điều khiển bằng C# mà không clone hàng loạt Material.
4. Thiết kế các hiệu ứng outline, dissolve, gradient, distortion có giới hạn kỹ thuật rõ ràng.
5. Kiểm thử hiển thị và đo overdraw, batching, GPU frame time, bộ nhớ trên thiết bị đích.

## 2. Phân biệt Shader, Material, Renderer và render pipeline

```mermaid
flowchart LR
    T[Texture / Sprite Atlas] --> S[Shader]
    P[Tham số: màu, ngưỡng, UV, thời gian] --> M[Material]
    S --> M
    M --> R[SpriteRenderer / UI Image / MeshRenderer]
    R --> Pipeline[Built-in / URP / HDRP]
    Pipeline --> Camera[Camera / Canvas]
    Camera --> Display[Pixel trên màn hình]
```

| Thành phần | Nhiệm vụ | Sai lầm thường gặp |
| --- | --- | --- |
| `Shader` | Tính màu/alpha, đọc texture, chọn cách render | Dùng shader Sprite Lit nhưng Scene không có hệ 2D Light phù hợp. |
| `Material` | Lưu shader và các property: màu, texture, độ hòa trộn | Sửa `sharedMaterial` để đổi màu **tất cả** nhân vật. |
| `SpriteRenderer` | Vẽ sprite theo Layer/Sorting Layer và material | Cho rằng Sorting Layer thay thế `Camera.cullingMask`. |
| `UI.Image` / `RawImage` | Vẽ graphic trong Canvas, có cơ chế mask và clipping | Gán shader sprite tùy ý rồi mong `Mask`/`RectMask2D` vẫn hoạt động. |
| Render pipeline | Xác định passes, lighting, post-processing, target, batching | Copy ShaderLab của Built-in sang URP mà không kiểm tra pass/light. |

### Chọn đường làm việc phù hợp

| Nhu cầu | Cách khởi đầu thực dụng |
| --- | --- |
| Sprite 2D với **URP 2D Renderer**, cần chịu 2D Light | Shader Graph dùng **Sprite Lit** target/đầu ra thích hợp phiên bản URP. |
| Sprite 2D không cần ánh sáng | Shader Graph **Sprite Unlit** hoặc shader unlit tương thích pipeline. |
| Sprite shader viết tay trên Built-in | ShaderLab/HLSL với pass, blending, tags và shader property rõ ràng. |
| uGUI sử dụng `Mask`/`RectMask2D` | Shader tương thích hệ **UI masking, stencil và clip rect**; không chỉ sao chép shader Sprite. |
| Hiệu ứng toàn màn hình/đọc màu màn hình | Renderer Feature/Full Screen Pass/Custom Pass phù hợp pipeline và phiên bản. |

Trong HDRP, nhu cầu 2D sprite/Canvas và custom effect cần xem những tính năng thật sự được pipeline hỗ trợ. **Shader Graph Unlit thông thường không có nghĩa là shader UI hỗ trợ stencil masking**, và một graph được tạo cho URP Sprite không tự chuyển thành graph HDRP tương đương.

## 3. Những quy tắc hình ảnh bắt buộc hiểu

### 3.1. UV và Atlas

Texture được đọc qua tọa độ **UV**. UV thường được mô tả trong khoảng 0–1, nhưng khi Sprite được đóng vào **Sprite Atlas**, UV có thể chỉ trỏ tới một phần texture atlas, có thể bị xoay/đổi vùng tùy cách pack.

- Shader chỉ cần lấy mẫu `_MainTex` bằng **UV đã được SpriteRenderer cung cấp** thường ít rủi ro hơn shader giả định mọi sprite chiếm toàn bộ một texture.
- Nếu làm hiệu ứng “quét từ trái sang phải” bằng `uv.x`, với sprite nằm trong Atlas, `uv.x` không nhất thiết bắt đầu từ 0 ở cạnh trái của **sprite riêng lẻ**.
- Với dissolve/border dựa trên tọa độ local sprite, hãy chọn một nguồn tọa độ độc lập với vị trí atlas (ví dụ tọa độ object-space được chuẩn hóa theo kích thước sprite do script cấp), hoặc dùng texture/noise đã được map nhất quán.
- Với UI `Image Type = Sliced`, UV và hình học khác ảnh Simple; hiệu ứng gradient theo UV có thể không trải đều trên toàn hình chữ nhật UI.

Một sprite cần hỗ trợ atlas **không nên** dựa vào `_MainTex_TexelSize` như thể texture luôn chỉ có đúng hình sprite đó; trong atlas, kích thước texture là của atlas.

### 3.2. Màu sprite và màu từ Material

Thông thường màu cuối có thể tính như:

```text
baseColor = Sample(Texture, UV) × VertexColor × MaterialTint
final.rgb = lerp(baseColor.rgb, FlashColor.rgb, FlashAmount)
final.a   = baseColor.a
```

`VertexColor` thường chứa màu/tint hoặc alpha của đối tượng do Renderer/UI truyền. Nếu shader bỏ qua nó, đổi `SpriteRenderer.color` hoặc `Image.color` có thể không có tác dụng. Nếu shader biến alpha thành 1 sau khi đổi màu, mọi vùng trong suốt của sprite sẽ thành hình chữ nhật kín.

### 3.3. Alpha blending và thứ tự vẽ

Với alpha thông thường (*straight alpha*):

```text
result.rgb = src.rgb × src.a + dst.rgb × (1 − src.a)
```

Trong ShaderLab, blend state phổ biến là `Blend SrcAlpha OneMinusSrcAlpha`, đi cùng `ZWrite Off` và Queue Transparent khi phù hợp. Với **premultiplied alpha**, màu RGB đã nhân alpha trước khi blend; công thức/blend state phải tương ứng (thường `Blend One OneMinusSrcAlpha`). Trộn hai cách không đúng dễ gây viền đen/trắng quanh sprite hoặc hiệu ứng glow.

Hai hình bán trong suốt vẽ chồng còn phụ thuộc **thứ tự dựng hình**; không thể giải quyết mọi lỗi thứ tự chỉ bằng cách đổi hệ số blending. Với sprite, xem Sorting Layer, Order in Layer, khoảng cách và Camera Sorting; với uGUI, xem thứ tự phần tử trong Canvas và hệ thống canvas sorting.

### 3.4. Color space và texture import

Với một project dùng **Linear** color space, phép nhân/pha màu và quá trình hiển thị có thể khác gamma-space. Texture màu (albedo) thường cần được xử lý như dữ liệu màu sRGB phù hợp, trong khi normal/mask/noise dùng để tính toán có thể là dữ liệu **non-color** tùy ý nghĩa.

Khi shader cho màu khác ảnh gốc, kiểm tra tuần tự: **Texture Import Settings → shader property → màu Vertex/Material → blending → post-processing/tonemapping → color space**. Đừng sửa dữ liệu texture hàng loạt trước khi tìm tầng gây khác biệt.

## 4. Dựng hiệu ứng sprite bằng Shader Graph (URP 2D)

Ví dụ hiệu ứng **nhấp sáng khi trúng đòn** trên nhân vật 2D. Trước hết, project phải thực sự dùng **URP với renderer 2D** và asset Shader Graph tương thích với phiên bản đó.

1. Tạo **Sprite Unlit Shader Graph** theo mẫu và menu của phiên bản URP đang dùng. Nếu cần nhận ánh sáng từ `Light2D`, dùng **Sprite Lit** thay vì Unlit.
2. Tạo các property: màu `FlashColor` (Color, mặc định trắng), `FlashAmount` (Float/Range 0–1), texture chính được hệ Sprite truyền theo quy ước của Graph.
3. Dùng `Sample Texture 2D` lấy RGBA theo UV do sprite cung cấp, nhân với **Vertex Color**. Tên node và cách lấy main texture có thể phụ thuộc target/phiên bản Shader Graph.
4. Dùng `Lerp` giữa **Base RGB** và `FlashColor.rgb` với hệ số `Saturate(FlashAmount)`. Đưa kết quả vào đầu ra RGB/Base Color thích hợp của target.
5. Giữ **Alpha từ texture × Vertex Color alpha**; đừng đổi alpha thành 1. Đặt Surface/Blend/Alpha Clip theo nhu cầu của hiệu ứng và target, thường dùng Transparent cho sprite có trong suốt.
6. Tạo Material từ Graph, gán lên `SpriteRenderer` của Prefab nhân vật. Thử với FlashAmount 0 và 1 rồi kiểm tra cả vùng rìa bán trong suốt.

**Kết quả mong đợi:** 0 giữ hình ban đầu, 1 đưa phần **không trong suốt** về màu flash, giá trị giữa cho phép pha mượt. Đối với một nhân vật được chiếu sáng bằng `Light2D`, hiệu ứng flash của Sprite Lit vẫn chịu sự chi phối của đường tính ánh sáng; nếu muốn flash phát sáng **bất kể điều kiện chiếu sáng**, phải chủ động thiết kế emissive/additive hay xử lý riêng trong graph, không giả định phép Lerp của Lit tự đạt kết quả đó.

### Không dùng Time node để thay thế trạng thái gameplay

Shader Graph có thể dùng **Time → Sine/Ping Pong** để tạo nhấp nháy chu kỳ hoặc UV scrolling. Tuy nhiên, sự kiện “trúng đòn lúc nào” nên được quản lý bởi logic gameplay C#/Animator và cấp một tham số tiến độ cho Material. Thời gian shader có thể liên quan timeScale, phiên bản/pipeline và tất cả đối tượng dùng cùng property; nó không tự hiểu trạng thái riêng từng NPC.

## 5. Ví dụ ShaderLab/HLSL: sprite đổi màu khi trúng đòn

Đoạn dưới minh họa **shader unlit kiểu Built-in Render Pipeline**. Nó giúp hiểu dữ liệu vertex/UV, blending và tham số. **Không coi shader này là một Sprite Lit shader URP 2D**; nếu dùng URP, ưu tiên Graph/ShaderLibrary và pass đúng pipeline theo mục 4.

Tạo file `SpriteHitFlash.shader` trong Unity Project:

```shaderlab
Shader "GAME_UNITY/SpriteHitFlash_BuiltIn"
{
    Properties
    {
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _FlashColor ("Flash Color", Color) = (1,1,1,1)
        _FlashAmount ("Flash Amount", Range(0,1)) = 0
    }

    SubShader
    {
        Tags
        {
            "Queue" = "Transparent"
            "RenderType" = "Transparent"
            "IgnoreProjector" = "True"
            "CanUseSpriteAtlas" = "True"
        }
        Cull Off
        Lighting Off
        ZWrite Off
        Blend SrcAlpha OneMinusSrcAlpha

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            fixed4 _FlashColor;
            float _FlashAmount;

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            struct v2f
            {
                float4 position : SV_POSITION;
                fixed4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            v2f vert(appdata v)
            {
                v2f o;
                o.position = UnityObjectToClipPos(v.vertex);
                o.color = v.color;
                o.uv = v.uv;
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                fixed4 c = tex2D(_MainTex, i.uv) * i.color;
                c.rgb = lerp(c.rgb, _FlashColor.rgb,
                             saturate(_FlashAmount));
                return c; // Giữ alpha từ sprite và vertex tint.
            }
            ENDCG
        }
    }
}
```

**Thử nghiệm:** tạo Material dùng shader này, gán lên SpriteRenderer với một sprite có góc trong suốt, rồi đặt `FlashAmount = 0 / 0.5 / 1`. Quan sát phần trong suốt vẫn biến mất theo alpha; vùng sprite nhận màu flash.

**Giới hạn:** đây là ví dụ tối giản, chưa xử lý đầy đủ các biến thể như **external alpha texture** của một số pipeline atlas/ETC1 cũ, Pixel Snap, shader keywords phức tạp hoặc 2D lighting của URP. Không dùng nguyên mẫu để thay shader UI trong `Canvas` mà không bổ sung xử lý mask/clip phù hợp.

## 6. Điều khiển hiệu ứng theo từng SpriteRenderer mà không clone Material

Nếu 100 kẻ địch dùng cùng Material, việc sửa `sharedMaterial.SetFloat("_FlashAmount", 1)` sẽ ảnh hưởng **mọi kẻ địch dùng chung asset**. Mặt khác, lấy `renderer.material` có thể tạo Material instance; gọi thiếu kiểm soát trên nhiều đối tượng làm tăng tài nguyên và khó dọn.

Với `SpriteRenderer`, `MaterialPropertyBlock` là một cách cấp **property theo từng Renderer**. Ví dụ sau cấp tham số flash và tự đưa về 0 trong vòng đời Object:

### `SpriteHitFlashController.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(SpriteRenderer))]
public sealed class SpriteHitFlashController : MonoBehaviour
{
    [SerializeField, Min(0.01f)] private float duration = 0.18f;

    private static readonly int FlashAmountId =
        Shader.PropertyToID("_FlashAmount");

    private SpriteRenderer sprite;
    private MaterialPropertyBlock properties;
    private float remaining;

    private void Awake()
    {
        sprite = GetComponent<SpriteRenderer>();
        properties = new MaterialPropertyBlock();
    }

    public void PlayHitFlash()
    {
        remaining = Mathf.Max(0.01f, duration);
    }

    private void Update()
    {
        if (remaining <= 0f) return;

        remaining = Mathf.Max(0f, remaining - Time.deltaTime);
        float amount = remaining / Mathf.Max(0.01f, duration);
        ApplyAmount(amount);
    }

    private void ApplyAmount(float amount)
    {
        if (sprite == null) return;

        // Giữ những property do script/hệ thống khác đã ghi.
        sprite.GetPropertyBlock(properties);
        properties.SetFloat(FlashAmountId, Mathf.Clamp01(amount));
        sprite.SetPropertyBlock(properties);
    }

    private void OnDisable()
    {
        remaining = 0f;
        ApplyAmount(0f);
    }
}
```

Trong Prefab kẻ địch, gắn script này lên cùng GameObject với `SpriteRenderer`, gán Material từ mục 5 hoặc Shader Graph có **reference property `_FlashAmount`**, rồi gọi `PlayHitFlash()` khi nhận sát thương. Nếu shader có property tên khác, điều khiển sẽ không làm gì; kiểm tra **Reference name** trong Graph, không chỉ Display name.

**Quy ước đa script:** nếu nhiều component gọi `SetPropertyBlock` cho cùng Renderer, mỗi script phải quản lý property của mình và tránh vô tình `Clear()` các property do thành phần khác cấp. Trong pipeline dựa mạnh vào **SRP Batcher**, `MaterialPropertyBlock` có thể khiến Renderer không đủ điều kiện batching theo cơ chế đó; cần đo trade-off giữa biến thể Material, batching và nhu cầu property riêng thay vì dùng MPB mặc định cho mọi trường hợp.

## 7. Shader cho UI: Mask, RectMask2D và CanvasRenderer

`UI.Image`/`RawImage` trong **uGUI** chịu sự điều phối của Canvas, `Graphic`, `CanvasRenderer` và các thành phần `Mask`/`RectMask2D`. Một shader SpriteRenderer hoạt động tốt vẫn có thể làm UI:

- **Không bị cắt** theo vùng ScrollRect/RectMask2D.
- **Không chịu stencil Mask**, làm icon tràn ra ngoài khung tròn.
- Bỏ qua `Image.color` hoặc alpha của Canvas khi không xử lý vertex color.
- Không phù hợp Sprite Atlas, ảnh chín lát (`Sliced`), `RawImage.uvRect` hay font/TextMeshPro.

### Mức tương thích cần xác minh

| Tính năng uGUI | Điều shader/material phải xét |
| --- | --- |
| `Image.color` / `CanvasGroup.alpha` | Màu/alpha do CanvasRenderer và vertex color đưa tới shader. |
| `Mask` | Các property **stencil** và phép kiểm tra được hệ UI thiết lập. |
| `RectMask2D` / ScrollRect | UI clip rect, từ khóa/biến clipping và code cắt alpha. |
| `Image Type = Sliced/Tiled` | Hình học và UV không còn như một quad đơn giản. |
| `RawImage` | Texture và UV Rect do RawImage cung cấp, không nhất thiết là sprite. |
| `TextMeshPro` | Thường dùng shader SDF và tập property riêng; shader ảnh thông thường không thay thế được. |

**Không gắn cùng một custom shader cho TextMeshPro** nếu nó không triển khai SDF sampling phù hợp: glyph có thể mất độ sắc nét hoặc biến mất.

### Ví dụ shader UI đơn giản có stencil và clip rect

Đoạn ShaderLab dưới đây minh họa một **Image uGUI Built-in-style** có fade theo trục UV dọc, đồng thời giữ các property stencil/clip mà uGUI sử dụng. Tạo `UIVerticalFade.shader`:

```shaderlab
Shader "GAME_UNITY/UIVerticalFade"
{
    Properties
    {
        [PerRendererData] _MainTex ("Sprite Texture", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _Fade ("Fade", Range(0,1)) = 1
        _GradientStrength ("Gradient", Range(0,1)) = 0.5

        _StencilComp ("Stencil Comparison", Float) = 8
        _Stencil ("Stencil ID", Float) = 0
        _StencilOp ("Stencil Operation", Float) = 0
        _StencilWriteMask ("Stencil Write Mask", Float) = 255
        _StencilReadMask ("Stencil Read Mask", Float) = 255
        _ColorMask ("Color Mask", Float) = 15
        [Toggle(UNITY_UI_ALPHACLIP)] _UseUIAlphaClip ("Alpha Clip", Float) = 0
    }

    SubShader
    {
        Tags
        {
            "Queue" = "Transparent"
            "IgnoreProjector" = "True"
            "RenderType" = "Transparent"
            "PreviewType" = "Plane"
            "CanUseSpriteAtlas" = "True"
        }

        Stencil
        {
            Ref [_Stencil]
            Comp [_StencilComp]
            Pass [_StencilOp]
            ReadMask [_StencilReadMask]
            WriteMask [_StencilWriteMask]
        }

        Cull Off
        Lighting Off
        ZWrite Off
        ZTest [unity_GUIZTestMode]
        Blend SrcAlpha OneMinusSrcAlpha
        ColorMask [_ColorMask]

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma multi_compile_local _ UNITY_UI_CLIP_RECT
            #pragma multi_compile_local _ UNITY_UI_ALPHACLIP
            #include "UnityCG.cginc"
            #include "UnityUI.cginc"

            sampler2D _MainTex;
            fixed4 _Color;
            float4 _ClipRect;
            float4 _TextureSampleAdd;
            half _Fade;
            half _GradientStrength;

            struct appdata
            {
                float4 vertex : POSITION;
                fixed4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            struct v2f
            {
                float4 position : SV_POSITION;
                float4 clipPosition : TEXCOORD1;
                fixed4 color : COLOR;
                float2 uv : TEXCOORD0;
            };

            v2f vert(appdata v)
            {
                v2f o;
                o.clipPosition = v.vertex;
                o.position = UnityObjectToClipPos(v.vertex);
                o.color = v.color * _Color;
                o.uv = v.uv;
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                fixed4 c = (tex2D(_MainTex, i.uv) +
                            _TextureSampleAdd) * i.color;
                half gradient = lerp(
                    1.0h, saturate(i.uv.y),
                    saturate(_GradientStrength));
                c.a *= saturate(_Fade) * gradient;

                #ifdef UNITY_UI_CLIP_RECT
                    c.a *= UnityGet2DClipping(
                        i.clipPosition.xy, _ClipRect);
                #endif

                #ifdef UNITY_UI_ALPHACLIP
                    clip(c.a - 0.001);
                #endif
                return c;
            }
            ENDCG
        }
    }
}
```

**Cách thử trong Editor:**

1. Tạo một `Canvas`, một `Image` dùng sprite có alpha, rồi gán Material chứa shader trên.
2. Đặt `Fade = 1`, `GradientStrength = 0.5`; ảnh sẽ đậm ở phần UV cao hơn và mờ hơn ở phần UV thấp (theo UV thực của sprite).
3. Đưa Image vào ScrollRect có `RectMask2D`, cuộn để kiểm tra clipping; thử thêm `Mask` hình tròn ở một tổ hợp UI riêng.
4. Đổi `Image.color.a` và `CanvasGroup.alpha`, xác nhận hiệu ứng trong suốt không bị bỏ qua.

**Giới hạn:** đây là mẫu shader phục vụ uGUI với **include/khai báo kiểu Built-in của Unity UI**, không bảo đảm tương thích mọi phiên bản SRP hay Shader Graph. UV gradient sẽ **không nhất thiết tương ứng chiều cao toàn bộ RectTransform** khi ảnh nằm trong atlas hoặc dùng Image Sliced. Nếu cần gradient theo tọa độ hình chữ nhật UI, phải truyền một tọa độ hoặc dữ liệu vertex phù hợp với hình học UI thực tế. Một số cấu hình pipeline có yêu cầu stencil/pass riêng; nếu Mask chưa đúng, so shader với UI shader chuẩn của phiên bản Unity đang dùng và xác minh bằng Frame Debugger.

## 8. Các hiệu ứng đặc biệt: chọn toán học và công cụ phù hợp

| Hiệu ứng | Ý tưởng shader | Chỗ cần cảnh giác |
| --- | --- | --- |
| **Outline sprite** | So sánh alpha của pixel với các pixel lân cận ở khoảng lệch theo texel | Atlas có padding nhỏ dễ lấy mẫu sang sprite bên cạnh; độ dày theo pixel thay đổi theo scale. |
| **Dissolve** | So noise `n(uv)` với ngưỡng `cutoff` rồi cắt/giảm alpha; thêm viền cháy quanh ngưỡng | `clip()` gây alias ở mép; alpha mềm tăng overdraw; sprite atlas UV cần xử lý. |
| **UV scrolling** | `uv' = uv + direction × speed × time` | Atlas có thể bị sample sang vùng sprite khác; cần wrap/texture riêng khi phù hợp. |
| **Hit flash** | Lerp màu sprite với màu sự kiện theo amount | Giữ alpha, không đổi shared Material cho tất cả NPC. |
| **Hologram** | Dải quét theo tọa độ local/world, pha màu, alpha hoặc emission | Tránh phụ thuộc screen position nếu muốn dải quét gắn với vật thể. |
| **UI radial fill** | So góc tương đối tâm hoặc dùng `Image.fillAmount` khi khả thi | Shader tùy biến không cần thiết nếu UI Image đã cung cấp chức năng tương đương. |
| **Distortion / heat haze** | Lấy mẫu màu cảnh tại UV bị lệch bởi noise/normal | Cần nguồn scene color/render target được pipeline hỗ trợ; thêm pass/băng thông GPU. |
| **Glow/Bloom** | Vùng sáng/emissive và post-processing phù hợp | Không phải chỉ tăng RGB là luôn có Bloom; kiểm tra HDR và threshold/pipeline. |

### Ví dụ công thức dissolve

Giả sử `noise` trong [0,1], `cutoff` trong [0,1]:

```text
visible = step(cutoff, noise)
alphaOut = baseAlpha * visible
edge = step(cutoff, noise) *
       (1 - step(cutoff + edgeWidth, noise))
rgbOut = lerp(baseColor.rgb, edgeColor.rgb, edge)
```

Ở `cutoff = 0` hầu hết vùng noise còn được vẽ; tăng lên 1 sẽ làm phần lớn pixel biến mất. Nếu muốn viền mượt trên màn hình nhỏ, cân nhắc `smoothstep` hoặc lọc theo độ rộng đạo hàm màn hình trong shader target cho phép; đừng xem clip cứng là miễn phí trong mọi GPU/pipeline.

**Thiết kế hiệu ứng cho Sprite Atlas:** với dissolve noise, nên lấy noise từ texture riêng với UV local đã xác định rõ, hoặc dùng noise thủ tục trên tọa độ object/world theo mục tiêu. Dùng UV atlas để sample noise lặp mà không kiểm soát sẽ cho hình khác giữa sprite độc lập và sprite đã pack.

## 9. Chọn cách điều khiển property: asset chung hay từng instance?

| Tình huống | Lựa chọn ban đầu | Rủi ro cần quản lý |
| --- | --- | --- |
| Mọi đèn cảnh cùng đổi màu theo ngày/đêm | Material/pipeline global property theo thiết kế | Global ảnh hưởng phạm vi rộng, cần reset khi đổi Scene. |
| Một sprite flash khi trúng đòn | `MaterialPropertyBlock` hoặc cơ chế renderer chuyên biệt | Kiểm tra SRP Batcher và script khác cùng ghi property. |
| UI popup có fade riêng | Material instance được quản lý hoặc Canvas/Graphic alpha khi đủ | Material clone cần destroy; đổi sharedMaterial tác động UI khác. |
| Vài kiểu giao diện màu cố định | Một số Material asset được share | Tránh nhân bản hàng trăm material chỉ khác một giá trị nhỏ. |
| Particle/VFX đặc biệt | Shader/VFX Graph thích hợp với lượng phần tử | Shader variants, transparent overdraw, GPU instancing. |

Đối với **uGUI**, không giả định `MaterialPropertyBlock` hoạt động tương tự SpriteRenderer: `Graphic`/`CanvasRenderer` có vòng đời và material modification riêng. Khi muốn chỉnh property riêng cho một `Image`, có thể tạo **Material instance** cho Image đó và quản lý hủy/khôi phục khi kết thúc UI, hoặc dùng `Image.color`/`CanvasGroup` nếu chỉ cần tint/fade. Tránh sửa asset Material dùng chung cho hàng trăm UI.

**Quan trọng:** `CanvasGroup.alpha`, `Image.color.a` và shader `_Fade` đều có thể cùng tác động alpha. Nếu nhân cả ba mà không biết, UI có thể mờ hơn dự kiến. Chỉ định tầng nào sở hữu hiệu ứng.

## 10. Hiệu năng: không chỉ là số phép toán trong fragment

Với shader sprite/UI trong game 2D và mobile, một giới hạn hay gặp là **fill rate và overdraw**, nhất là nhiều lớp transparent phủ gần toàn màn hình. Một hiệu ứng có ít phép toán nhưng vẽ một quad 4K bán trong suốt chồng 10 lần vẫn có thể tốn GPU đáng kể.

Các nguồn chi phí cần phân biệt:

| Chi phí | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| **Overdraw** | Nhiều sprite/UI transparent chồng nhau, hiệu ứng full-screen | GPU/Rendering Profiler, overdraw visualization hoặc GPU tooling phù hợp. |
| **Texture bandwidth** | Texture/noise sample nhiều lần, render target độ phân giải cao | Giảm sample/format/độ phân giải, đo GPU trước/sau. |
| **Shader variants** | Nhiều keyword/material/pass, tăng build size và thời gian compile/warm-up | Kiểm tra keyword, shader variant collection/stripping theo pipeline. |
| **Batching / SetPass** | Material hoặc property thay đổi làm tăng draw calls | Frame Debugger, SRP Batcher/Canvas batching diagnostics. |
| **UI Canvas rebuild** | Sửa vật liệu/layout UI khiến Canvas rebuild thường xuyên | CPU Profiler: Canvas/Graphic rebuild; tách Canvas động/tĩnh khi cần. |
| **Alpha clipping** | Mép cứng alias, chi phí khác giữa GPU/overdraw | Thử anti-aliasing/edge smoothing và đo GPU thực. |
| **Post-processing** | Bloom/distortion cần intermediate target hoặc extra pass | So baseline khi tắt/bật hiệu ứng trên thiết bị đích. |

**Thứ tự tối ưu thực dụng:** xác minh đúng hình ảnh trước; đo GPU frame time; giảm vùng pixel bị phủ và số pass; tối ưu texture/sample; chỉ sau đó cân nhắc giảm độ phức tạp biểu thức shader. Việc gộp mọi hiệu ứng vào một mega-shader nhiều keyword có thể tạo quá nhiều variants, khiến build và tải shader tốn hơn.

## 11. Chẩn đoán lỗi hiển thị theo hiện tượng

| Hiện tượng | Nguyên nhân ưu tiên | Phép kiểm tra |
| --- | --- | --- |
| Sprite màu **hồng** | Shader không biên dịch/không hỗ trợ pipeline hoặc variant thiếu | Console, Frame Debugger, Shader Inspector và render pipeline asset. |
| Sprite thành hình chữ nhật kín | Alpha texture/vertex bị mất hoặc `final.a = 1` | Visualize alpha và so texture import. |
| Flash chỉ đổi một NPC nhưng các NPC khác cùng đổi | Sửa shared Material asset | Dùng property per Renderer/instance, kiểm tra quyền sở hữu. |
| Flash không hiện trên URP 2D | Shader không dùng đúng target/pass hoặc property Reference không khớp | Kiểm tra Sprite Lit/Unlit, Material, ánh sáng và giá trị `_FlashAmount`. |
| Sprite Lit không nhận Light2D | Camera không dùng renderer 2D hoặc shader unlit/sai pass | Xem URP Renderer asset, 2D Lights và shader target. |
| Outline xuất hiện viền sprite khác | Sample lân cận vượt vùng UV trong atlas | Thử texture không pack, tăng padding/giới hạn sample theo sprite. |
| UI không chịu Mask | Thiếu stencil properties/pass | So với UI shader của phiên bản engine, thử Mask riêng. |
| ScrollRect không cắt UI | Không triển khai clip rect/keyword tương ứng | Kiểm tra `RectMask2D` và phần tính alpha theo `_ClipRect`. |
| Gradient UI kéo lệch khi 9-slice | Tính theo UV ảnh thay vì tọa độ RectTransform | Dùng tọa độ theo rect hoặc thiết kế phép nội suy khác. |
| TextMeshPro bị lỗi khi gán Material | Shader ảnh không xử lý SDF | Trả shader TMP tương ứng, chỉnh thuộc tính trên material TMP đúng loại. |
| Color trên PC khác mobile | Color space, format texture, precision, post-processing | So Player build và GPU API; kiểm tra Import Settings và tone mapping. |
| FPS giảm mạnh khi mở menu | Canvas rebuild, overdraw nhiều lớp, blur pass | Tắt lần lượt effect, đo CPU/GPU frame time và draw calls. |
| Hiệu ứng đứng yên khi Pause | Dựa hoàn toàn vào shader Time chịu timeScale ở cấu hình cụ thể | Cấp progress từ logic unscaled khi cần, kiểm tra ngay trong build. |

Trước khi sửa shader phức tạp, hãy thử một Material Unlit đơn giản trên cùng Sprite/UI để cô lập lỗi **texture, layer, Canvas, Camera, renderer**. Nếu Unlit cơ bản cũng không hiện, nguyên nhân có thể ở cấu hình Scene chứ không ở công thức fragment.

## 12. Ma trận kiểm thử và thước đo

Tạo Scene thử `ShaderEffectsLab` với một NPC SpriteRenderer, Canvas HUD, ScrollRect + RectMask2D, một UI Mask hình tròn, vài Sprite Atlas và một camera render sang RenderTexture. Mỗi lần chỉ thay **một** yếu tố, ghi phiên bản Unity, pipeline, thiết bị và đồ họa API.

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| A | Sprite Hit Flash amount 0 / 0.5 / 1 | Màu thay đổi đúng, alpha/viền sprite không mất. |
| B | 20 NPC dùng một Material và flash từng NPC | Chỉ NPC nhận sự kiện đổi màu, các NPC còn lại không ảnh hưởng. |
| C | Sprite riêng rồi chuyển vào Sprite Atlas | Sample texture đúng, không lấy màu/UV của sprite lân cận. |
| D | URP 2D Sprite Lit/Unlit + Light2D | Chỉ Lit nhận ánh sáng 2D như thiết kế. |
| E | uGUI Image dưới Mask | Graphic bị cắt bởi stencil theo vùng mask. |
| F | Image trong ScrollRect dùng RectMask2D | Graphic biến mất đúng khi ra ngoài vùng clip. |
| G | UI Image Sliced và RawImage | Gradient/UV có hành vi được thiết kế, không giả định cùng tọa độ. |
| H | CanvasGroup alpha 0 / 0.5 / 1 | Alpha và shader fade không nhân ngoài dự kiến. |
| I | Dissolve cutoff 0 → 1 | Sprite biến mất có chủ đích; viền cắt và overdraw được quan sát. |
| J | Mở/đóng 20 UI popup có Material riêng | Không tăng số Material instance/bộ nhớ không kiểm soát. |
| K | Camera chính và RenderTexture feed | Shader phù hợp target, không sai màu/alpha trong UI preview. |
| L | Build trên thiết bị đích, 30/60 FPS thực tế | GPU/CPU frame time, batching, texture và shader variants trong budget. |

Một tiêu chí minh họa cho game 60 FPS: ngân sách **toàn frame** khoảng `16,67 ms`. Nhóm cần tự phân bổ chi phí cho render/UI/animation/physics; không nên lấy 16,67 ms làm “ngân sách shader” riêng. Đo **GPU frame time, overdraw, SetPass, draw calls, Canvas rebuild và memory** trên Player build, ghi median/P95 nếu đủ lượt đo; Editor Game View không thay thế được thiết bị đích.

### Quy trình đo A/B

1. Ghi baseline với shader Sprite Unlit đơn giản và UI mặc định.
2. Bật **một hiệu ứng** (flash, outline, dissolve, UI gradient); ghi chênh GPU time/draw calls và xác minh hình.
3. Thử thay texture 256² bằng 512² nếu cần đánh giá băng thông; giữ nguyên số sprite và vùng hiển thị để phân biệt ảnh hưởng.
4. Với UI, mở/đóng popup nhiều lần, đo material instance/canvas rebuild và kiểm tra dọn theo lifecycle.
5. Thử trên nền tảng đồ họa thực sự được phát hành (Android Vulkan/GLES, iOS Metal, desktop API phù hợp), kiểm tra shader compilation/variant stripping trong build.

## 13. Bài tập vận dụng

**Bối cảnh:** game 2D URP có 50 NPC cùng dùng một sprite Material. Khi NPC bị đánh, chúng cần flash trắng trong **0,18 giây**. HUD có 5 biểu tượng kỹ năng bị cắt bằng ScrollRect/RectMask2D. Khi một NPC bị tiêu diệt, sprite dissolve trong **0,6 giây**. Thiết bị mục tiêu là điện thoại hỗ trợ 30 FPS.

**Yêu cầu:**

1. Chọn shader target cho Sprite trong URP 2D nếu nhân vật phải nhận `Light2D`. Giải thích vì sao không thể lấy shader Sprite Built-in của mục 5 rồi cho rằng chắc chắn có 2D lighting.
2. Đề xuất công thức flash giữ alpha, quy định cách cập nhật `FlashAmount` cho **từng NPC** mà không làm mọi NPC đổi màu.
3. Giải thích vì sao UI Image dùng shader Sprite thuần có thể không chịu `RectMask2D`; liệt kê những thành phần shader UI cần kiểm tra.
4. Nêu hai cách làm dissolve và ảnh hưởng đến overdraw/aliasing; giải thích lưu ý khi noise lấy mẫu từ UV của Sprite Atlas.
5. Nếu 50 NPC dùng MaterialPropertyBlock, hãy mô tả phép đo cần thực hiện để đánh giá **SRP Batcher** và GPU time thay vì khẳng định cách đó luôn nhanh nhất.
6. Thiết kế sáu ca kiểm thử có sprite atlas, mask/clip, pause, Scene reload và build trên điện thoại, có tiêu chí pass/fail quan sát được.

### Tự đối chiếu

- Với URP 2D có Light2D, chọn **Sprite Lit target** phù hợp; Unlit không tự chịu ánh sáng 2D.
- `baseColor = sample × vertexColor`; `flashRGB = lerp(baseRGB, white, amount)`; **alpha giữ từ sprite**. Chuyển `amount` về 0 sau 0,18 giây theo thời gian thiết kế.
- Mỗi NPC cần trạng thái flash riêng; có thể dùng `MaterialPropertyBlock` trên SpriteRenderer và đo ảnh hưởng tới batching, hoặc dùng cách quản lý Material/instance có chủ đích.
- uGUI có yêu cầu **stencil Mask** và **RectMask2D clipping** khác shader sprite; Sprite Graph không phải luôn là shader UI tương thích.
- Dissolve bằng alpha clip có cạnh cứng/alias; chuyển mềm theo alpha gây nhiều pixel bán trong suốt. Noise UV của Atlas cần quy tắc tọa độ riêng.
- Ca test đạt khi không ảnh hưởng NPC khác, không lộ UI ngoài ScrollRect, không còn effect kẹt sau Pause/Scene unload, không lỗi shader/màu trên build và GPU frame time nằm trong ngân sách nhóm đã đặt.

## 14. Checklist triển khai

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Shader đúng loại Renderer/pipeline chưa? | Sprite Lit/Unlit, UI shader và render pass phù hợp thiết bị. |
| UV/Atlas, vertex color, alpha có đúng không? | Sprite không mất phần trong suốt, tint/gradient không lấy mẫu sai. |
| UI Mask/RectMask/Canvas có được kiểm tra chưa? | ScrollRect, stencil, Image Sliced, RawImage và TMP không bị phá. |
| Ai điều khiển property và dọn instance? | Không sửa shared Material ngoài ý muốn, không leak clone/handle. |
| Hiệu ứng dùng Time/alpha clip/post-process hợp lý chưa? | Pause, blend, cảnh trên mobile và thứ tự render đúng. |
| Có đo GPU/overdraw/batching thực tế không? | Có baseline, phép đo A/B và cấu hình thiết bị đích. |
| Build có đủ shader variants và texture đúng định dạng không? | Không có vật liệu màu hồng, không mất effect chỉ khi phát hành. |

**Ghi nhớ:** shader đẹp chỉ hữu ích khi nó **phù hợp Renderer, Canvas và render pipeline**, giữ đúng alpha/UV, có vòng đời Material rõ ràng và chạy trong ngân sách thiết bị. Với SpriteRenderer, ưu tiên công thức dễ đọc và điều khiển theo từng nhân vật; với UI, bảo đảm stencil/clip/tint; với hiệu ứng đặc biệt, cân đối chất lượng và overdraw. Hãy kiểm chứng trên build thật trước khi nhân rộng hiệu ứng cho toàn bộ Scene và Prefab.
