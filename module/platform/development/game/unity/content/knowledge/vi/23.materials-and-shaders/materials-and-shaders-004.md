# Làm quen HLSL và cấu trúc shader theo pipeline

> **Chương:** Vật liệu và shader  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab; lập trình hành vi bằng C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **shader**, **material**, **texture**, **mesh** và **render pipeline** trong quá trình Unity vẽ một GameObject.
2. Giải thích vì sao **ShaderLab** là cấu trúc bao ngoài, còn **HLSL** là mã thực thi trong các pass; đọc được `Properties`, `SubShader`, `Pass`, tags và render states.
3. Phân biệt các hướng viết shader trên **Built-in Render Pipeline**, **Universal Render Pipeline (URP)** và **High Definition Render Pipeline (HDRP)**; không sử dụng lẫn include và hàm của chúng.
4. Đọc, sửa và thử một **shader URP Unlit** dùng HLSL để biến đổi vertex, truyền UV và lấy mẫu texture nhân với màu của material.
5. Nhận biết vai trò của semantics, `CBUFFER_START(UnityPerMaterial)`, sampling macro, HLSL types và các thiết lập blend/depth/cull.
6. Sử dụng C# để thay đổi property material có kiểm soát; kiểm tra shader bị hồng, sai ánh sáng, trong suốt và sai batching.
7. Thực hành, đo và tự kiểm tra sự khác biệt giữa shader Unlit, shader được chiếu sáng và lựa chọn tương thích pipeline trên bản build đích.

## 1. Shader nằm ở đâu trong một khung hình Unity?

Khi một `MeshRenderer` vẽ nhân vật, mesh cung cấp các đỉnh, UV và pháp tuyến; **Material** chứa tham chiếu shader cùng giá trị màu/texture; **Shader** quy định cách các đỉnh được biến đổi và pixel được tô; **Render Pipeline** tổ chức những bước vẽ của toàn camera, ánh sáng, shadow và post-processing.

```mermaid
flowchart LR
    M[Mesh: vertex/UV/normal] --> R[MeshRenderer]
    T[Material: màu/texture/tham số] --> R
    S[Shader: ShaderLab + HLSL] --> T
    P[Render Pipeline: Built-in/URP/HDRP] --> D[Render Passes]
    R --> D
    D --> G[GPU: vertex → rasterization → fragment]
    G --> F[Framebuffer: hình ảnh cuối]
```

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Mesh** | Hình học với vị trí đỉnh, UV, normal, tangent. | Quad, cube, mô hình nhân vật. |
| **Texture** | Dữ liệu pixel/texel; có thể là màu, normal, mask hoặc thông tin khác. | `albedo.png`, normal map. |
| **Shader** | Chương trình GPU và trạng thái vẽ được mô tả trong ShaderLab. | `Learning/URP/TextureTint`. |
| **Material** | Instance dữ liệu cấu hình shader: tint, texture, độ nhám, v.v. | `M_Guard`, `M_Wall`. |
| **Renderer** | Component liên kết mesh/material với hệ dựng hình. | `MeshRenderer`, `SkinnedMeshRenderer`. |
| **Render Pipeline** | Chọn và điều phối các pass, lighting, shadows và các bước dựng hình. | Built-in, URP, HDRP. |

Một shader có thể được nhiều material cùng dùng; các material chỉ khác thông số. **Tạo một material riêng không đồng nghĩa viết một shader riêng.** Ngược lại, shader đúng nhưng không thuộc pipeline đang chạy có thể không được Unity chọn để render như kỳ vọng.

## 2. Pipeline quyết định loại shader nào chạy được

Unity có nhiều đường dựng hình. Việc nhìn thấy chữ `HLSL` **không bảo đảm shader sẽ chạy trên mọi pipeline**, vì include, pass tags, dữ liệu ánh sáng, cấu trúc shader và cách pipeline chọn pass có thể khác.

| Pipeline | Cách bắt đầu phù hợp | Đặc điểm cần biết |
| --- | --- | --- |
| **Built-in Render Pipeline** | ShaderLab với `CGPROGRAM ... ENDCG` và include `UnityCG.cginc` trong ví dụ kinh điển. | Dùng nhiều macro/hàm Built-in; **Surface Shader** là cơ chế chủ yếu của Built-in, không phải mẫu có thể mang nguyên sang URP/HDRP. |
| **URP (Universal Render Pipeline)** | Shader Graph hoặc ShaderLab với `HLSLPROGRAM`, include của URP/Core và pass tags phù hợp. | Có `Core.hlsl`, cấu trúc SRP, cách dùng ánh sáng khác Built-in; cân bằng chất lượng và hiệu năng trên nhiều nền tảng. |
| **HDRP (High Definition Render Pipeline)** | Shader Graph hoặc shader/template theo đúng package HDRP và phiên bản. | Lighting, vật liệu, pass và include phức tạp hơn; không thể chỉ đổi một tag URP thành HDRP rồi kỳ vọng shader URP hoạt động đầy đủ. |

**Kiểm tra pipeline dự án:** trong **Project Settings > Graphics** (và các thiết lập Quality có liên quan), xem Render Pipeline Asset đang được dùng. Với các dự án URP/HDRP, kiểm tra package và pipeline asset đã được gán; dự án Built-in không sử dụng URP asset. Giao diện và vị trí menu có thể khác giữa các phiên bản Unity.

**Phân biệt chuyển pipeline với chuyển shader:** khi đưa một scene Built-in sang URP, shader/material cũ có thể hiển thị hồng/magenta do thiếu pass tương thích. Cần sử dụng workflow upgrade material/shader phù hợp hoặc viết lại phần shader liên quan; việc thêm package URP **không tự chuyển** mọi shader tùy biến.

### Chọn lối học theo khả năng

- Người mới cần làm game nhanh: dùng **URP Lit/Unlit** hoặc **Shader Graph** trước để hiểu property và dữ liệu đầu vào.
- Cần hiệu ứng đỉnh/pixel tùy biến, debug hoặc tối ưu: viết **ShaderLab + HLSL** trong đúng pipeline.
- Dự án kế thừa Built-in: hiểu `CGPROGRAM`/`UnityCG.cginc` rồi tách ra khỏi kiến thức URP.
- Dự án HDRP: ưu tiên template/Shader Graph đúng HDRP; không copy mã URP Unlit vào HDRP và coi như tương thích.

## 3. ShaderLab bao ngoài, HLSL nằm trong pass

ShaderLab là ngôn ngữ khai báo **cấu trúc shader Unity**: property cho Inspector, SubShader và Pass, tag để pipeline nhận diện, trạng thái depth/blend/cull. HLSL là ngôn ngữ lập trình **hàm vertex/fragment** và phép toán dùng trong pass.

```text
Shader "Tên/Trong/Menu"
├─ Properties                      ← tham số Material nhìn thấy
├─ SubShader                       ← biến thể thực thi theo mục tiêu
│  ├─ Tags                         ← pipeline, queue, render type
│  └─ Pass                         ← một lượt vẽ
│     ├─ Tags                      ← LightMode (đường dựng hình)
│     ├─ Render states             ← Blend, Cull, ZWrite, ZTest
│     └─ HLSLPROGRAM ... ENDHLSL   ← hàm Vertex/Fragment, include, pragma
└─ Fallback (khi sử dụng và phù hợp)
```

| Từ khóa | Thuộc về | Ý nghĩa |
| --- | --- | --- |
| `Shader "..."` | ShaderLab | Tên shader xuất hiện trong menu chọn của Material. |
| `Properties` | ShaderLab | Khai báo texture, màu, float/range/vector mà Material lưu. |
| `SubShader` | ShaderLab | Nhóm các pass/tags dành cho điều kiện chạy phù hợp. |
| `Pass` | ShaderLab | Mô tả một lượt vẽ cụ thể. |
| `Tags { "RenderPipeline"="UniversalPipeline" }` | ShaderLab / SubShader | Cho biết SubShader này được dành cho URP. |
| `Tags { "LightMode"="SRPDefaultUnlit" }` | ShaderLab / Pass | Nhận diện một pass unlit tương ứng với quá trình render của URP. |
| `Cull`, `ZWrite`, `ZTest`, `Blend` | ShaderLab | Điều khiển loại bỏ mặt, ghi/so độ sâu và pha trộn màu. |
| `HLSLPROGRAM` / `ENDHLSL` | ShaderLab block chứa HLSL | Chỉ định đoạn mã GPU cùng các `#pragma` và include. |
| `#pragma vertex` / `#pragma fragment` | HLSL compiler directives | Chọn entry point của vertex/fragment stage. |

**Không phải SubShader nào cũng dùng cùng Pass:** shader lit URP thường cần những pass phục vụ ánh sáng, bóng hoặc depth; một ví dụ Unlit một pass chỉ giúp hiểu pipeline cơ bản. Nếu yêu cầu đổ/nhận bóng thật, không thể chỉ gắn nhãn `UniversalForward` lên một fragment shader tự viết rồi có đầy đủ lighting và shadow.

## 4. Các bước GPU: từ vertex đến màu màn hình

Ở mức cơ bản, ta quan tâm hai stage:

1. **Vertex shader**: nhận dữ liệu từng đỉnh, biến đổi từ Object Space sang **Homogeneous Clip Space**, rồi gửi những thông tin như UV/normal cho giai đoạn tiếp theo.
2. **Rasterization**: GPU dựng các mảnh (fragments) từ tam giác; những dữ liệu như UV thường được nội suy giữa các đỉnh.
3. **Fragment shader** (thường gọi pixel shader): nhận dữ liệu đã nội suy, tính màu đầu ra của fragment, ví dụ lấy mẫu texture và nhân màu tint.
4. **Depth/blending**: giá trị màu được kiểm tra/pha trộn với framebuffer theo các render states đã cấu hình.

```mermaid
flowchart LR
    A[Mesh attributes: POSITION, UV, NORMAL] --> V[Vertex HLSL]
    V --> C[Clip position: SV_POSITION]
    V --> U[UV/normal: TEXCOORDn]
    C --> R[Rasterization]
    U --> R
    R --> P[Fragment HLSL]
    T[Texture + Material properties] --> P
    P --> O[SV_Target]
    O --> Z[Depth test + Blend]
```

### Ngữ nghĩa (semantics) thường gặp

| Semantic | Ở vị trí nào? | Giải thích |
| --- | --- | --- |
| `POSITION` | Trường input của vertex | Vị trí đỉnh từ mesh, thường ở object space. |
| `NORMAL` | Trường input của vertex | Pháp tuyến đỉnh, hữu ích để tính ánh sáng. |
| `TEXCOORD0`, `TEXCOORD1` | Vertex input hoặc dữ liệu vertex → fragment | UV hoặc những giá trị tùy biến chuyển giữa stages. |
| `SV_POSITION` | Vertex output / fragment input | Vị trí đỉnh ở clip space cho rasterizer. |
| `SV_Target` | Fragment output | Màu trả về để ghi vào render target tương ứng. |

**Quy tắc về tọa độ:** không lấy `positionOS` (object space) so trực tiếp với vị trí camera ở world space; hãy biến đổi về cùng không gian. Với normal, dùng phương pháp biến đổi normal phù hợp, nhất là khi đối tượng scale không đều. HLSL dùng các type như `float`, `float2/3/4`, `half`, `float4x4`, nhưng độ chính xác và chi phí phụ thuộc GPU/pipeline.

## 5. Ví dụ hoàn chỉnh: URP Unlit có texture và màu tint

Ví dụ dành cho **dự án đã cấu hình URP**, không phải Built-in hoặc HDRP. Tạo shader asset (ví dụ **`URPTextureTint.shader`**) rồi thay nội dung bằng mã sau. Shader là **opaque/unlit**: không dùng ánh sáng, shadow hay alpha blending.

```shaderlab
Shader "Learning/URP/TextureTint"
{
    Properties
    {
        _BaseMap ("Base Map", 2D) = "white" {}
        _BaseColor ("Base Color", Color) = (1, 1, 1, 1)
    }

    SubShader
    {
        Tags
        {
            "RenderPipeline" = "UniversalPipeline"
            "RenderType" = "Opaque"
            "Queue" = "Geometry"
        }

        Pass
        {
            Name "ForwardUnlit"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            Cull Back
            ZWrite On
            ZTest LEqual

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            TEXTURE2D(_BaseMap);
            SAMPLER(sampler_BaseMap);

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                half4 _BaseColor;
            CBUFFER_END

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionHCS =
                    TransformObjectToHClip(input.positionOS.xyz);
                output.uv = input.uv * _BaseMap_ST.xy
                            + _BaseMap_ST.zw;
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half4 baseSample = SAMPLE_TEXTURE2D(
                    _BaseMap, sampler_BaseMap, input.uv);
                return baseSample * _BaseColor;
            }
            ENDHLSL
        }
    }
}
```

### Cách chạy trên scene

1. Đảm bảo dự án đang chạy **URP** (có URP asset hợp lệ gắn vào Graphics/Quality theo cấu hình).
2. Tạo Material **`M_URPTintDemo`**, chọn shader **`Learning/URP/TextureTint`**.
3. Chọn một texture màu đơn giản có UV rõ ràng, gán vào **Base Map**; chọn **Base Color** ban đầu là trắng.
4. Tạo Quad hoặc Cube có MeshRenderer và gán Material đó; nhìn trong Game View và Scene View.
5. Đổi Base Color thành xanh/đỏ: texture được nhân tint. Đổi **Tiling** từ `(1, 1)` sang `(2, 2)` để kiểm tra UV.
6. Thử tắt hoặc xoay Directional Light: vật thể vẫn giữ màu **Unlit** (không phụ thuộc intensity của ánh sáng cảnh). Đó là hành vi thiết kế, không phải lỗi thiếu light.

### Vì sao mã hoạt động?

- `Properties` tạo hai property Material. `_BaseMap` dùng texture; `_BaseColor` dùng color. **Tên chuỗi phải khớp** tên trong mã HLSL, kể cả viết hoa/thường.
- `Core.hlsl` cung cấp những hàm URP như `TransformObjectToHClip`. Hàm lấy vị trí ở **object space** và trả vị trí **clip space** cho GPU.
- `TEXTURE2D` và `SAMPLER` khai báo texture/sampler theo cách shader library SRP hỗ trợ; `SAMPLE_TEXTURE2D` lấy màu ở UV được tính.
- `_BaseMap_ST` chứa **Tiling XY** và **Offset ZW** của texture property; công thức `uv * ST.xy + ST.zw` làm Tiling/Offset trong Inspector thật sự có tác dụng.
- `CBUFFER_START(UnityPerMaterial)` chứa những giá trị số **theo Material**; khi phối hợp đúng với các pass khác và yêu cầu của phiên bản pipeline, đây là một yếu tố để shader tương thích **SRP Batcher**.
- `RenderPipeline = UniversalPipeline` và `LightMode = SRPDefaultUnlit` cho URP biết SubShader/pass nào được dùng cho đường Unlit thích hợp.
- `Cull Back` bỏ mặt sau, `ZWrite On` ghi depth và `ZTest LEqual` kiểm tra depth theo chế độ thường dùng cho opaque.

**Lưu ý về alpha:** dù `_BaseColor` có kênh alpha và fragment trả `half4`, shader này vẫn **opaque**, không có `Blend SrcAlpha OneMinusSrcAlpha`. Hạ alpha xuống 0,5 **không tự làm vật thể bán trong suốt**; điều này sẽ được thực hành riêng với trạng thái transparent.

## 6. Đọc HLSL: type, dữ liệu và phép lấy mẫu

Trong shader URP ở mục 5, vertex shader chỉ biến đổi vị trí và truyền UV. Fragment shader chỉ lấy màu texture nhân với màu material, nên đây là một **Unlit shader** độc lập ánh sáng. Để sửa shader an toàn, hãy đọc từng loại dữ liệu đúng vai trò.

| HLSL / macro | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| `float`, `float2`, `float3`, `float4` | Số thực/scalar hoặc vector 2–4 thành phần, thường dùng cho tọa độ và phép tính cần độ chính xác. | Nhân/ghép vector sai số chiều, lẫn các không gian tọa độ. |
| `half`, `half4` | Kiểu độ chính xác thấp hơn về mặt khai báo, có thể hữu ích trên GPU hỗ trợ precision thích hợp. | Giả định `half` luôn nhanh/gọn hơn trên mọi GPU. |
| `struct Attributes` | Các thuộc tính **được mesh đưa vào vertex stage**. | Quên semantic `POSITION` hoặc `TEXCOORD0`. |
| `struct Varyings` | Dữ liệu vertex output/fragment input được nội suy. | Không gán giá trị trước khi trả về. |
| `TransformObjectToHClip` | Chuyển vị trí object space sang clip space theo URP shader library. | Đưa vị trí world space vào hàm yêu cầu object space. |
| `TEXTURE2D`, `SAMPLER` | Khai báo texture/sampler cho SRP HLSL. | Dùng nhầm kiểu `sampler2D`/`tex2D` của shader Built-in cũ. |
| `SAMPLE_TEXTURE2D` | Đọc texel đã lọc theo sampler và UV. | Quên truyền UV sau khi áp Tiling/Offset. |
| `CBUFFER_START(UnityPerMaterial)` | Gộp các tham số material vào constant buffer theo quy ước SRP. | Khai báo property material ngoài buffer hoặc khác kiểu ở những pass khác. |

### Cách kiểm tra UV không khớp

Trong fragment, tạm thay dòng lấy mẫu texture bằng màu biểu diễn UV:

```hlsl
// Thay phần thân Frag trong shader ở mục 5 khi gỡ lỗi:
half4 Frag(Varyings input) : SV_Target
{
    return half4(frac(input.uv.x), frac(input.uv.y), 0, 1);
}
```

Quad có UV chuẩn `(0..1)` sẽ hiện gradient theo U/V; khi Tiling tăng lên, gradient lặp nhờ `frac`. Kỹ thuật này giúp biết **dữ liệu UV có truyền đúng từ vertex sang fragment không** mà không phụ thuộc texture. Đây là đoạn **thay thế tạm thời cho hàm `Frag`**, không đặt thêm một hàm `Frag` cùng tên song song trong pass.

Nếu UV đúng mà texture vẫn không hiển thị, hãy quay lại kiểm tra `_BaseMap`, sampler, cài đặt import texture, vật liệu và thứ tự render. Với texture màu dùng sRGB và project Linear/Gamma, Unity còn có chuyển đổi màu khi sampling tùy thiết lập; đừng cho rằng mọi số màu ghi trong file ảnh đều bằng giá trị tuyến tính đưa vào phép tính ánh sáng.

### Không gian tọa độ của normal

Một normal trong `NORMAL` thường ở **object space**. Nếu muốn tính ánh sáng theo hướng nguồn sáng ở **world space**, cần biến đổi normal bằng hàm phù hợp như `TransformObjectToWorldNormal` rồi chuẩn hóa trước khi dùng dot product. Scale không đều có thể khiến phép biến đổi normal theo ma trận vị trí thông thường cho kết quả sai; đừng chỉ `mul` tùy tiện khi viết shader lit.

## 7. Ví dụ so sánh: shader Unlit cho Built-in Render Pipeline

Nếu **dự án đang dùng Built-in**, ví dụ URP ở mục 5 không phải lựa chọn trực tiếp. Một shader cổ điển có chức năng tương tự được viết bằng ShaderLab với block `CGPROGRAM` và include `UnityCG.cginc`. Unity vẫn biên dịch nội dung shader theo backend đồ họa, nhưng cách viết/macro của Built-in khác SRP.

Tạo file **`BuiltInTextureTint.shader`** khi thực hành trên **một dự án Built-in riêng**:

```shaderlab
Shader "Learning/BuiltIn/TextureTint"
{
    Properties
    {
        _MainTex ("Main Texture", 2D) = "white" {}
        _Color ("Tint", Color) = (1, 1, 1, 1)
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            struct appdata
            {
                float4 vertex : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct v2f
            {
                float4 vertex : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            sampler2D _MainTex;
            float4 _MainTex_ST;
            fixed4 _Color;

            v2f vert(appdata input)
            {
                v2f output;
                output.vertex = UnityObjectToClipPos(input.vertex);
                output.uv = TRANSFORM_TEX(input.uv, _MainTex);
                return output;
            }

            fixed4 frag(v2f input) : SV_Target
            {
                return tex2D(_MainTex, input.uv) * _Color;
            }
            ENDCG
        }
    }
}
```

### Đọc sự khác biệt, không học thuộc kiểu mã

| Mục đích | URP mẫu (mục 5) | Built-in mẫu (mục 7) |
| --- | --- | --- |
| Include | `Packages/.../Universal/.../Core.hlsl` | `UnityCG.cginc` |
| Block chương trình | `HLSLPROGRAM` / `ENDHLSL` | `CGPROGRAM` / `ENDCG` |
| Object → Clip | `TransformObjectToHClip(...)` | `UnityObjectToClipPos(...)` |
| Texture sample | `TEXTURE2D` + `SAMPLER` + `SAMPLE_TEXTURE2D` | `sampler2D` + `tex2D` |
| Tiling/Offset | `_BaseMap_ST` và phép toán UV | `_MainTex_ST` qua `TRANSFORM_TEX` |
| Tham số SRP Batcher | `UnityPerMaterial` CBUFFER, đúng quy ước và điều kiện SRP | Không dùng mô hình SRP Batcher như URP/HDRP |
| Tag nhận pipeline | `"RenderPipeline"="UniversalPipeline"` | Không có tag này trong ví dụ Built-in |

**Không gộp hai ví dụ vào cùng một pass.** Các macro và include phụ thuộc pipeline; việc dùng `UnityCG.cginc` trong shader URP hoặc `Core.hlsl` của URP trong dự án Built-in có thể lỗi biên dịch hoặc không cho hành vi như mong đợi. HDRP có hệ template/pass khác nữa, nên không chỉ đổi chuỗi `UniversalPipeline` thành `HDRenderPipeline` để chuyển đổi.

**Surface Shader** với cú pháp `#pragma surface` thường thuộc workflow **Built-in**. Không nên coi Surface Shader là cú pháp rút gọn sẵn có cho mọi URP/HDRP; trên SRP, chọn Shader Graph hoặc shader/template phù hợp.

## 8. Render states: opaque, transparent, depth và culling

Shader URP Unlit ở mục 5 đang có `Queue = Geometry`, `RenderType = Opaque`, `ZWrite On`, **không bật Blend**, nên phù hợp các vật thể rắn không xuyên thấu.

Nếu mục tiêu là kính hoặc sprite 3D bán trong suốt, phải dùng một **shader variant transparent** có trạng thái phù hợp; không chỉ giảm alpha của `_BaseColor`:

```shaderlab
// Các dòng minh họa cho một BIẾN THỂ shader URP transparent.
// Trong SubShader, đổi tags sang:
Tags
{
    "RenderPipeline" = "UniversalPipeline"
    "RenderType" = "Transparent"
    "Queue" = "Transparent"
}

// Trong Pass, trước HLSLPROGRAM, đổi/thêm:
Blend SrcAlpha OneMinusSrcAlpha
ZWrite Off
ZTest LEqual
Cull Back
```

Đoạn trên **không phải file shader độc lập**. Giữ nguyên `Properties` và mã HLSL ở mục 5, chỉ áp thay các render states/tags theo vị trí được chú thích; fragment tiếp tục trả alpha `_BaseMap.a * _BaseColor.a`.

| Trạng thái | Ảnh hưởng | Lưu ý |
| --- | --- | --- |
| `Blend SrcAlpha OneMinusSrcAlpha` | Pha màu source/destination theo alpha thông dụng. | Không thay thế pipeline alpha premultiply/additive dành cho hiệu ứng khác. |
| `ZWrite Off` | Không ghi depth của bề mặt transparent theo cấu hình mẫu. | Có thể dẫn đến sorting artifact khi nhiều lớp trong suốt chồng nhau. |
| `ZTest LEqual` | Vẫn so độ sâu với phần depth đã có. | Transparent không phải “bỏ qua mọi vật cản”. |
| `Cull Back` | Bỏ mặt sau của tam giác. | Mesh dạng lá/mặt phẳng có thể cần render hai phía, nhưng tăng chi phí overdraw. |
| `Queue = Transparent` | Xếp đối tượng vào nhóm transparent của pipeline. | Thứ tự render theo đối tượng có thể không khớp thứ tự từng tam giác. |

**Không có công thức transparent hoàn hảo cho mọi mesh.** Kính lồi nhiều mặt, tóc hoặc nhiều lớp particle có thể gặp lỗi sorting/overdraw; cần cân nhắc alpha clipping, depth prepass hoặc giải pháp pipeline thích hợp. **Alpha clipping** (`clip(alpha - threshold)`) bỏ các pixel dưới ngưỡng và có thể dùng trong quy trình opaque/cutout, khác với pha alpha liên tục.

## 9. Từ Unlit sang shader có ánh sáng: biết giới hạn

**Unlit** có màu hiển thị từ texture/tint, không lấy cường độ sáng và bóng đổ làm biến đầu vào. Với bề mặt cần nhận ánh sáng, shading phải tính normal, vector hướng ánh sáng, BRDF và nhiều yếu tố khác.

Lambert khuếch tán cơ bản có dạng:

\[
L_\text{diffuse} \propto C_\text{base}\,\max(0, \mathbf{n}\cdot\mathbf{l})
\]

Trong đó \(\mathbf{n}\) là normal đơn vị và \(\mathbf{l}\) là hướng về nguồn sáng ở **cùng hệ tọa độ**. Dấu `max` ngăn mặt quay ngược ánh sáng nhận thành phần khuếch tán âm. Đây chỉ là **mô hình đơn giản**, chưa có PBR, GI, bóng đổ, ánh sáng phụ hoặc normal mapping.

Với **URP**, có thể truy cập dữ liệu main light bằng các helper trong `Lighting.hlsl`. Đoạn sau chỉ minh họa phép tính sau khi **vertex stage đã truyền normalWS**, include đã đúng và màu base đã có; nó **không phải shader hoàn chỉnh**:

```hlsl
// Cần include URP Lighting.hlsl trong pass tương thích,
// cùng Varyings.normalWS đã được tạo từ normalOS.
Light light = GetMainLight();
half3 normalWS = normalize(input.normalWS);
half ndotl = saturate(dot(normalWS, light.direction));
half3 diffuse = baseColor.rgb * ndotl * light.color;
```

Đừng mặc định vài dòng trên tạo một shader Lit của URP đủ chức năng. Để nhận shadow, additional lights, lightmap, reflection, fog và hoạt động đúng trong các renderer/path khác nhau, cần cấu trúc pass, keyword và shader library tương ứng. **Trong dự án game**, URP Lit/Shader Graph thường hợp lý hơn khi chỉ cần vật liệu PBR chuẩn; HLSL tự viết nên được chọn khi cần hiệu ứng hoặc kiểm soát đặc thù.

### Vấn đề màu sắc và ánh sáng

- **Albedo/base map** là màu bề mặt, thường được nhập với quy tắc sRGB phù hợp; dữ liệu như **normal map/roughness/mask** không nên mặc định xử lý màu giống ảnh albedo.
- Một phép `dot` nhận vector normal chưa chuẩn hóa hoặc nhầm object/world space có thể làm bóng sáng quay sai khi mesh xoay.
- Một shader Lit hiệu quả không chỉ có fragment đẹp; cần đúng các pass liên quan tới pipeline, bóng, depth và shader variants.

## 10. Shader Graph và HLSL Custom Function

**Shader Graph** cho phép thiết kế shader bằng node, phù hợp artist hoặc lập trình viên muốn thử hiệu ứng mà không cần quản lý mọi pass/keyword thủ công. Với URP/HDRP, Shader Graph có target và option theo package tương ứng; Graph phù hợp pipeline nào là phụ thuộc **Graph Target** và phiên bản dự án.

Khi cần thuật toán nhỏ bằng HLSL, có thể dùng **Custom Function Node** theo khả năng phiên bản Shader Graph. Ví dụ một hàm điều chỉnh độ bão hòa:

```hlsl
void AdjustSaturation_float(
    float3 InColor, float Strength, out float3 OutColor)
{
    float luminance = dot(
        InColor, float3(0.2126, 0.7152, 0.0722));
    float3 gray = float3(luminance, luminance, luminance);
    OutColor = lerp(gray, InColor, saturate(Strength));
}
```

**Cách hiểu:** `dot` tính độ sáng tham chiếu từ RGB, `lerp` trộn màu xám với màu nguồn theo `Strength` trong đoạn 0–1. Với Shader Graph, tên function và hậu tố precision như `_float`, `_half`, cách dùng **String mode** hoặc **File mode** có quy tắc theo phiên bản; hàm minh họa trên có thể được đặt trong một file `.hlsl` có hàm cùng tên theo cấu hình Custom Function Node. **Đây là ví dụ nội dung mã**, không phải chỉ thị tạo thêm file trong nhiệm vụ hiện tại.

Shader Graph có thể tạo nhiều variant và shader code phức tạp khi graph/phân nhánh lớn. Dù viết HLSL hay dùng node, cần quan sát shader variants, Frame Debugger và GPU performance trên thiết bị thật.

## 11. Đổi thuộc tính Material qua C# và quyền sở hữu instance

Material là **asset dùng chung** hoặc một **instance tạo lúc chạy**. Nếu sửa `renderer.sharedMaterial.SetColor(...)` trên asset dùng chung, nhiều đối tượng có thể đổi màu ngoài ý muốn, và thay đổi trong Editor có thể ảnh hưởng tài nguyên của dự án. Một cách rõ ràng để thử là **clone một Material cho một Renderer**, sau đó dọn clone khi object bị hủy.

Tạo file **`RuntimeShaderTint.cs`**, gắn cùng GameObject có Renderer dùng shader URP của mục 5:

```csharp
using UnityEngine;

[RequireComponent(typeof(MeshRenderer))]
public sealed class RuntimeShaderTint : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;
    [SerializeField] private Color alertColor = Color.red;

    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    private Material originalMaterial;
    private Material runtimeMaterial;

    private void Awake()
    {
        if (targetRenderer == null)
            targetRenderer = GetComponent<Renderer>();

        originalMaterial = targetRenderer.sharedMaterial;
        if (originalMaterial == null ||
            !originalMaterial.HasProperty(BaseColorId))
        {
            Debug.LogWarning(
                "Material thiếu shader/property _BaseColor.", this);
            return;
        }

        runtimeMaterial = new Material(originalMaterial);
        runtimeMaterial.name = originalMaterial.name + " (Runtime)";
        targetRenderer.sharedMaterial = runtimeMaterial;
    }

    public void SetTint(Color tint)
    {
        if (runtimeMaterial != null)
            runtimeMaterial.SetColor(BaseColorId, tint);
    }

    [ContextMenu("Apply Alert Tint (Play Mode)")]
    private void ApplyAlertTint()
    {
        if (Application.isPlaying)
            SetTint(alertColor);
    }

    private void OnDestroy()
    {
        if (runtimeMaterial == null) return;

        if (targetRenderer != null &&
            targetRenderer.sharedMaterial == runtimeMaterial)
            targetRenderer.sharedMaterial = originalMaterial;

        Destroy(runtimeMaterial);
    }
}
```

**Cách kiểm tra:** trong Play Mode, chọn **Apply Alert Tint (Play Mode)**. Chỉ Renderer đang dùng runtime clone đổi màu, không sửa trực tiếp màu của Material asset. Khi GameObject bị hủy, script giải phóng Material được tạo bằng `new Material(...)`.

**Trade-off có chủ ý:** một clone Material cho mỗi object **tốn memory** và có thể ảnh hưởng batching khi số lượng instance lớn. `MaterialPropertyBlock` cho phép gán property theo Renderer không cần clone, nhưng có những trường hợp làm Renderer **không tương thích SRP Batcher**; cần chọn dựa trên số object và kết quả Profiler/Frame Debugger. Không tự đổi tất cả sang PropertyBlock chỉ vì nó “ít dòng hơn”.

Với hàng trăm vật thể chỉ cần cùng màu/material, nên **dùng chung Material asset** và hạn chế thay đổi theo instance. Nếu cần nhiều biến thể, cân nhắc material variants, GPU instancing và chiến lược dữ liệu/renderer phù hợp phiên bản pipeline.

## 12. Debug shader và đo hiệu năng trên thiết bị đích

Shader có thể biên dịch và hiển thị đúng trong Editor nhưng vẫn tốn GPU, xuất hiện sai material ở bản build hoặc không phù hợp GPU mobile. Cần kiểm tra **ba lớp**: lỗi biên dịch/tương thích, lỗi hình ảnh và chi phí render.

### Chẩn đoán theo dấu hiệu

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Vật thể **màu hồng/magenta** | Shader không được hỗ trợ bởi pipeline, lỗi compile, pass/tag/include không phù hợp. | Xem **Console**, Shader Inspector compile errors, Graphics/Quality pipeline asset và material shader. |
| Chạy được Editor nhưng build hồng | Shader/variant bị stripping hoặc không nằm trong dependency của build, khác graphics API/target. | Xem player log, shader references, Shader Variant settings và build target. |
| Texture trắng hoặc sai hình | Chưa gán `_BaseMap`, UV không đúng, texture import/wrap sai hoặc material dùng shader khác. | Tạm xuất UV bằng `frac`, kiểm tra texture và Material Inspector. |
| Đổi Tiling nhưng hình không thay | Quên áp `_BaseMap_ST`, UV mesh thiếu hoặc Wrap Mode không như dự đoán. | Kiểm tra phép `uv * ST.xy + ST.zw` và cấu hình texture. |
| Vật thể không đổi theo đèn | Dùng shader **Unlit**. | Đây là hành vi đúng; muốn phản ứng ánh sáng thì dùng Lit/Shader Graph hoặc lập trình lighting. |
| Giảm alpha vẫn đục | Opaque không có alpha blending. | Tạo transparent variant: Queue, RenderType, Blend, ZWrite phù hợp. |
| Mặt sau của Quad biến mất | `Cull Back` và thứ tự winding/normals của mesh. | Xoay Quad, kiểm tra Cull/mesh, chỉ dùng hai mặt khi cần. |
| Nhiều lớp kính/sprite vẽ sai thứ tự | Sorting transparent, depth write và cấu trúc mesh. | Xem Frame Debugger, Queue, ZWrite, render order. |
| Shader Graph hợp pipeline này nhưng lỗi pipeline khác | Graph target hoặc package không tương thích. | Kiểm tra URP/HDRP target, version và graph dependencies. |
| Nhiều Renderer không batch như kỳ vọng | Material/keyword khác, SRP Batcher không tương thích, property block, pass/renderer khác. | Dùng Frame Debugger và Profiler xác định nguyên nhân tách batch. |

### Công cụ phù hợp với từng vấn đề

- **Console/Shader Inspector:** compiler error, thiếu include, keyword/variant bị thiếu hoặc shader không support GPU target.
- **Frame Debugger:** thứ tự draw, render pass, material/texture/keyword, lý do draw call khác batch và tình trạng shader pass được chọn.
- **Unity Profiler:** CPU rendering, số batch/set pass, chi phí phía CPU khi nhiều Renderer; **không suy ra tổng thời gian GPU chỉ từ số batch**.
- **GPU Profiler / thiết bị hỗ trợ đo GPU:** thời gian shader/pass, overdraw, ảnh hưởng phân giải màn hình và băng thông, tùy nền tảng/graphics API.
- **RenderDoc/Frame capture** khi hạ tầng hỗ trợ: quan sát input/output của draw call và pipeline state ở mức chi tiết.

### Vì sao SRP Batcher không phải GPU Instancing?

**SRP Batcher** giảm overhead CPU khi render nhiều vật thể dùng những shader/material phù hợp cấu trúc SRP, đặc biệt các constant buffer được bố trí chuẩn. **GPU Instancing** nhóm nhiều instance của cùng mesh/material tương thích vào thao tác vẽ theo điều kiện, giúp giảm draw submissions. Chúng là **hai cơ chế khác nhau**, có yêu cầu và tương tác riêng; không mặc định bật đồng thời sẽ nhân đôi lợi ích.

Giảm cost GPU còn phụ thuộc:

| Vấn đề | Điều chỉnh có thể cân nhắc | Phải xác minh |
| --- | --- | --- |
| Fragment shader quá nhiều texture sample/phép toán | Giản lược hiệu ứng, giảm nhánh phức tạp, chọn số sample hợp lý. | GPU thời gian trên thiết bị mục tiêu, đặc biệt khi object phủ toàn màn. |
| Transparent phủ diện tích lớn | Giảm overdraw, dùng alpha clip khi thẩm mỹ phù hợp, quản lý lớp và kích thước particle. | Chất lượng và số fragment bị vẽ chồng. |
| Nhiều shader variants | Kiểm soát `shader_feature_local`, `multi_compile` và keyword theo nhu cầu thật, thiết lập stripping có kiểm thử. | Không vô tình strip biến thể bắt buộc trong player build. |
| Texture quá lớn hoặc nén không hợp | Platform override, mipmaps/sampling và texture format phù hợp. | RAM/GPU memory, bandwidth và độ nét thực. |
| Rất nhiều object dùng material riêng | Dùng chung material nếu có thể; cân nhắc instancing/PropertyBlock sau khi đo. | Batching, SRP Batcher compatibility và số material runtime. |

**Hiệu năng không có một “con số chuẩn” dùng chung.** Một shader có ít dòng mã nhưng nhiều texture sample hoặc được vẽ lặp trên màn hình lớn có thể đắt hơn shader dài chạy trên vùng nhỏ. Nên dùng **bản build** và mức phân giải, ánh sáng, số object tương tự trò chơi thật.

## 13. Thực hành: viết và kiểm thử shader URP đầu tiên

**Bối cảnh:** bạn đang làm một game Unity 3D sử dụng **URP**. Cần tạo một material phát màu texture độc lập ánh sáng cho một vật thể trang trí (ví dụ màn hình máy, bản đồ hologram hoặc biểu tượng trong scene). Người học tạo shader, thử property, chuyển trạng thái transparent theo nhánh phụ rồi giải thích khác biệt với Built-in.

### Chuẩn bị

1. Xác minh pipeline của project là **URP**; nếu project đang Built-in, **không** dán shader URP trực tiếp rồi coi đó là test hợp lệ. Có thể thực hành Built-in bằng shader mục 7 trên project Built-in riêng.
2. Tạo texture kiểm tra có ô màu/ô vuông hoặc dùng ảnh có quyền sử dụng; texture nên có UV dễ nhìn khi lặp.
3. Tạo Quad/Cube, Material mới và shader `Learning/URP/TextureTint` ở mục 5.
4. Giữ trạng thái ban đầu **Opaque, Cull Back, ZWrite On**, đặt Tiling `(1, 1)`, Offset `(0, 0)`, Base Color `(1, 1, 1, 1)`.
5. Chuẩn bị một đèn Directional Light, một Camera nhìn thấy mesh và một background có màu khác để phân biệt alpha ở phần thử transparent.

### Phần A — Chạy shader Unlit và tính UV

1. Gán Material lên Quad/Cube. Xác nhận texture hiển thị và mesh không hồng.
2. Đổi Base Color từ trắng sang màu khác rồi kiểm tra texture bị tint. Đổi Tiling thành `(2, 2)` và kiểm tra texture được lặp khi texture Wrap Mode là **Repeat**.
3. Xoay/tắt Directional Light; vật thể vẫn sáng màu gần như không thay đổi theo light. Giải thích vì sao.
4. Tạm thay hàm `Frag` bằng đoạn debug UV ở mục 6, quan sát gradient UV, rồi **khôi phục hàm gốc**.
5. Với dữ kiện toán học **độc lập**: một texel có giá trị RGB tuyến tính giả định `(0.8, 0.4, 0.2)` và màu tint `(0.5, 1.0, 0.25)`, hãy tính RGB sau phép nhân. Không so các số này trực tiếp với màu nhìn thấy sau display transform/gamma.
6. Nếu Tiling `(2, 2)`, Offset `(0.1, 0)`, UV input `(0.25, 0.75)`, hãy tính UV đưa tới sample và phần tọa độ được lặp trong chế độ Wrap Repeat.

### Phần B — So sánh opaque và transparent

1. **Sao chép shader thành một asset biến thể** (trong quá trình thực hành của dự án; không sửa đè shader đang dùng làm mốc) và đổi tên ShaderLab để material có thể chọn rõ bản transparent.
2. Áp các tags/states minh họa ở mục 8: `Queue = Transparent`, `RenderType = Transparent`, `Blend SrcAlpha OneMinusSrcAlpha`, `ZWrite Off`.
3. Đặt `_BaseColor.a = 0.5`. Dùng một texture có alpha 1 ở vùng thử và đặt vật thể trước background có màu khác.
4. So việc thay alpha trên **shader opaque** và **shader transparent**. Giải thích tác động của blend/depth và vì sao nhiều mặt kính có thể bị lỗi thứ tự.
5. Đưa camera nhìn mặt sau Quad: quan sát `Cull Back` và quyết định có thật sự cần render hai mặt không.

### Phần C — Material, pipeline và hiệu năng

1. Gắn `RuntimeShaderTint` lên một object dùng shader URP, vào Play Mode và gọi **Apply Alert Tint**. Kiểm tra vật thể khác dùng Material asset gốc **không** tự đổi màu.
2. Tạo nhiều object dùng **chung Material** rồi tạo một nhóm object dùng **clone Material riêng**, so số lượng material và batching bằng Frame Debugger/Profiler. Không đặt ra một số draw call bắt buộc khi project có renderer settings khác nhau.
3. Nếu có project Built-in riêng, dùng shader `Learning/BuiltIn/TextureTint` ở mục 7 để so cú pháp; không copy `UnityCG.cginc` vào shader URP.
4. Build lên thiết bị đích nếu có, ghi pipeline/graphics API, độ phân giải, tình trạng shader hỗ trợ và thời gian render/GPU nếu công cụ đo được.

### Bảng tự đối chiếu kết quả

| Trường hợp | Kết quả mong đợi | Điều kiện |
| --- | --- | --- |
| URP Unlit trên project URP | Texture nhân tint, không hồng. | URP asset, shader compile, material và UV hợp lệ. |
| Đổi cường độ Directional Light | Màu của shader Unlit về cơ bản **không đổi theo đèn**. | Không có hệ ngoài/script sửa material. |
| Base Color alpha = 0.5 với shader **opaque** | Không trở nên trong suốt chỉ nhờ alpha. | Blend chưa bật. |
| Base Color alpha = 0.5 với shader **transparent** | Màu pha với background theo alpha, có thể gặp sorting issues. | Texture vùng thử alpha = 1; Blend/Queue/ZWrite phù hợp. |
| Tiling `(2, 2)` với texture Wrap Repeat | Họa tiết lặp theo U và V. | Mesh có UV chuẩn, `_BaseMap_ST` được dùng. |
| `(0.8, 0.4, 0.2)` × `(0.5, 1, 0.25)` | **`(0.4, 0.4, 0.05)`** ở mức phép nhân kênh tuyến tính. | Bỏ qua hiển thị/gamma/tonemapping. |
| UV `(0.25, 0.75)` × `(2, 2)` + `(0.1, 0)` | **`(0.6, 1.5)`**; với Repeat là **`(0.6, 0.5)`**. | Wrap Repeat chuẩn, không có biến đổi UV khác. |
| `RuntimeShaderTint` đặt đỏ cho một object | Chỉ Material clone của object đó đổi. | Script chạy trong Play Mode, property `_BaseColor` có tồn tại. |

**Không cộng dồn các ca thử khác mục tiêu:** test opaque dùng shader gốc; transparent dùng bản sao; test Built-in dùng project/pipeline Built-in riêng. Sau mỗi thử UV debug, khôi phục hàm `Frag` ban đầu để đánh giá đúng nhánh sau.

## 14. Câu hỏi tự kiểm tra

1. Shader khác Material và Render Pipeline ở trách nhiệm nào?
2. `Properties` và `CBUFFER_START(UnityPerMaterial)` giải quyết hai việc gì khác nhau?
3. Tại sao chuyển vị trí đỉnh từ object space sang clip space trước khi rasterization?
4. `POSITION`, `TEXCOORD0`, `SV_POSITION` và `SV_Target` mô tả điều gì?
5. Vì sao shader URP mẫu cần include `Core.hlsl` và pass tag `SRPDefaultUnlit`?
6. Vì sao đưa `UnityCG.cginc` của Built-in vào URP không phải cách chuyển pipeline chuẩn?
7. Vì sao Base Color có alpha nhỏ hơn 1 nhưng vật thể opaque vẫn không trong suốt?
8. Tại sao fragment shader Unlit không thay đổi theo Directional Light?
9. `TransformObjectToWorldNormal` hữu ích khi nào, và tại sao normal với light direction phải cùng space?
10. Vì sao việc bật MaterialPropertyBlock có thể không mang lại lợi ích SRP Batcher?
11. Tại sao một shader chạy đúng trong Editor có thể hiển thị hồng trên build thiết bị?
12. Khi viết shader cho HDRP, vì sao không nên chỉ đổi tag RenderPipeline từ URP?

**Đáp án định hướng:** (1) Shader là chương trình GPU; Material cung cấp tham số; pipeline điều phối render passes. (2) Properties hiển thị/lưu dữ liệu Material, CBUFFER bố trí dữ liệu số theo quy ước HLSL/SRP. (3) GPU cần clip-space position để dựng tam giác và cắt vùng nhìn. (4) Vertex position/UV, clip position và màu fragment. (5) Dùng đúng thư viện biến đổi và pass URP nhận diện. (6) Include/macro và pipeline lighting khác nhau. (7) Cần Blend/Queue/depth state transparent. (8) Không tính lighting từ light. (9) Khi cần tính ánh sáng world space; normal sai space làm ánh sáng sai hướng. (10) PropertyBlock có thể khiến renderer mất điều kiện SRP Batcher; phải profile. (11) Build target, variant stripping, shader reference hoặc graphics API khác. (12) HDRP có hệ pass, material và lighting khác, cần shader/template/Graph theo HDRP.

## Kết luận

Viết shader trong Unity bắt đầu bằng việc **xác định render pipeline**, không phải sao chép một đoạn HLSL bất kỳ. **ShaderLab** mô tả Properties, SubShader, Pass, tags và trạng thái render; **HLSL** thực hiện phép toán trên vertex/fragment với semantic, biến đổi tọa độ, UV và sampling texture. Shader Unlit URP tối giản giúp thấy rõ sự tương tác giữa Mesh–Material–Shader–Renderer; ví dụ Built-in cho thấy vì sao không thể dùng lẫn macro/include giữa pipeline. Khi dự án cần ánh sáng thực, transparency hoặc hiệu ứng đặc thù, hãy chọn Shader Graph/shader template phù hợp, kiểm soát material instances, batching, depth và shader variants. Kết quả chỉ đủ tin cậy sau khi kiểm tra compile, hình ảnh và hiệu năng trên bản build thiết bị đích.


