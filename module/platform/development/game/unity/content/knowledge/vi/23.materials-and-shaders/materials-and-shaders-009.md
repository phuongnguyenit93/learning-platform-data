# Quản lý shader variant, thời gian biên dịch và khả năng tương thích trong Unity

Một vật liệu có thể trông đúng trong Unity Editor nhưng chuyển thành **màu hồng trong bản build**, hoặc làm game khựng hình đúng lúc kẻ địch sử dụng hiệu ứng mới. Ngược lại, việc bật thêm nhiều shader keyword để “dễ tùy chỉnh” có thể khiến thời gian build tăng mạnh và tạo hàng loạt biến thể không bao giờ được dùng. Cả ba vấn đề liên quan tới **shader variant**, nhưng không có một công tắc đơn giản giải quyết tất cả.

Bài thuộc chương **Vật liệu và shader** của **GAME_UNITY**. Trong quy trình phát triển và phát hành game Unity, shader phải phối hợp với material, Scene/prefab, render pipeline, asset loading và các giới hạn phần cứng. Bài tập trung vào **kiểm soát số variant, biên dịch trong Editor/build/runtime, shader stripping và kiểm thử tương thích trên thiết bị đích**, với ví dụ C#, ShaderLab/HLSL và bài thực hành tự đối chiếu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Shader**, **Material**, **shader keyword**, **shader variant**, **pass** và **compiled graphics program/pipeline state**.
2. Ước tính sự bùng nổ tổ hợp từ `shader_feature`, `multi_compile`, các nhóm keyword và nhiều pass.
3. Quyết định khi nào dùng `shader_feature_local`, `multi_compile_local`, một thuộc tính runtime hay shader riêng.
4. Hiểu **stripping** loại bỏ variant nào khi build, vì sao một variant có thể tồn tại trong Editor nhưng bị thiếu ở Player.
5. Thiết kế chiến lược **warmup có chọn lọc**, đo thời gian biên dịch và kiểm soát giật khung khi shader xuất hiện lần đầu.
6. Kiểm tra tương thích Built-in/URP/HDRP, Graphics API, GPU và nội dung Addressables/AssetBundles.
7. Viết công cụ Editor **chỉ đọc và báo cáo** material/keyword, cùng unit test tính toán ngân sách variant.

## 2. Sáu khái niệm không nên đánh đồng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Shader asset** | Mã/graph mô tả cách dựng hình, có thể gồm nhiều SubShader và Pass. | `GAME_UNITY/URP/VariantDemo` |
| **Material** | Chọn shader và lưu thuộc tính, texture, keyword được bật. | Material `M_Guard_Rim` |
| **Shader keyword** | Cờ hoặc lựa chọn điều khiển phần code được biên dịch hoặc cách shader hoạt động. | `_USE_RIM` |
| **Shader variant** | Một phiên bản shader/pass ứng với tổ hợp keyword/điều kiện compile. | Rim bật so với Rim tắt |
| **Shader Pass** | Một lượt dựng hình có ý nghĩa riêng: forward, depth, shadow, v.v. | `SRPDefaultUnlit` |
| **Program/PSO trên GPU** | Dạng mã và trạng thái đồ họa phục vụ thực thi trên thiết bị/backend cụ thể. | Một pipeline state được driver chuẩn bị khi vẽ |

Một **material** có thể chỉ bật một vài keyword trong số hàng chục keyword shader khai báo. Một **shader** lại có nhiều pass, mỗi pass có tổ hợp và điều kiện biên dịch khác nhau. Sau đó, các bản build target/Graphics API khác nhau có thể cần những chương trình GPU khác nhau. Vì thế **số material không bằng số variant**, và **số variant lý thuyết không bằng số chương trình GPU cuối cùng**.

~~~text
ShaderLab / Shader Graph
        |
        +-- Pass A: Keywords [RIM on/off] × [FOG modes]
        |
        +-- Pass B: Keywords [SHADOW on/off]
        |
        v
Variant candidates
        |
        v
Stripping / build configuration / target API
        |
        v
Compiled shader data in Player/AssetBundle
        |
        v
Lần đầu được render: GPU driver có thể còn chuẩn bị
graphics program / pipeline state (PSO)
~~~

**Lưu ý:** một “biến thể shader đã được đóng trong build” không bảo đảm **mọi** trạng thái pipeline GPU đã được chuẩn bị trước khi dùng. Phải đo cả **build time** lẫn **runtime frame time**.

## 3. Vì sao số variant tăng nhanh?

Nếu mỗi nhóm keyword có `c_i` lựa chọn độc lập, số tổ hợp tối đa của một pass có thể ước tính:

\[
N_{\mathrm{theoretical}}=\prod_{i=1}^{k} c_i
\]

Với `n` công tắc độc lập bật/tắt, mỗi công tắc có hai trạng thái:

\[
N_{\mathrm{theoretical}}=2^n
\]

| Số công tắc bật/tắt | Tổ hợp lý thuyết cho một pass |
| ---: | ---: |
| 1 | 2 |
| 3 | 8 |
| 6 | 64 |
| 8 | 256 |
| 10 | 1.024 |

Ví dụ shader có các nhóm độc lập:

- Nhóm **Fog**: không sương / sương nhẹ / sương dày → **3** lựa chọn.
- Nhóm **Rim**: tắt / bật → **2** lựa chọn.
- Nhóm **Detail**: tắt / bật → **2** lựa chọn.

Một pass có tối đa `3 × 2 × 2 = 12` tổ hợp. Nếu **bốn pass** đều dùng đúng cả ba nhóm, có thể có tối đa **48 tổ hợp-pass** trước khi xem đến stripping và target. **Không** được mặc định nhân với bốn nếu một số pass không sử dụng các nhóm đó; mỗi pass cần kiểm tra riêng.

### 3.1. Những yếu tố làm chi phí tăng thêm

- Một shader có thể có nhiều pass, mỗi pass sử dụng nhóm keyword khác nhau.
- Unity biên dịch theo **nền tảng/Graphics API**, ví dụ D3D, Vulkan hoặc Metal, với tập khả năng khác nhau.
- Shader Graph, lighting modes, instancing, fog, shadows, render pipeline features có thể thêm keyword/biến thể ngoài các công tắc tự khai báo.
- Một số tổ hợp không hợp lệ hoặc không được dùng sẽ được **strip**; phần còn lại phụ thuộc pipeline asset, material thực được build, chất lượng và cấu hình.
- Thời gian compile không chỉ là số variant: độ phức tạp mã HLSL, pass và backend cũng quan trọng.

**Sai lầm cần tránh:** đếm tất cả keyword thấy trong mã rồi tuyên bố build chắc chắn có `2^n` variant. Đây chỉ là **ước lượng trần đơn giản** cho các lựa chọn độc lập; số thực tế phải thu từ báo cáo/build.

## 4. Chọn đúng chỉ thị keyword

| Chỉ thị/kiểu thiết kế | Đặc điểm chính | Dùng khi |
| --- | --- | --- |
| `#pragma shader_feature` | Có thể loại bỏ biến thể không được material/content trong build sử dụng, tùy stripping pipeline. | Tính năng chọn trên material, ít thay đổi hoặc biết trước các tổ hợp được dùng. |
| `#pragma shader_feature_local` | Tương tự shader_feature nhưng sử dụng **local keywords** trong phạm vi shader. | Ưu tiên cho tùy chọn material cụ thể, tránh tiêu tốn không gian global keyword. |
| `#pragma multi_compile` | Khai báo các lựa chọn để biên dịch theo cơ chế multi-compile; không chỉ dựa vào material để giữ variant. | Khi cần chuyển đổi runtime/global state và không thể dựa vào các material tham chiếu để xác định đủ lựa chọn. |
| `#pragma multi_compile_local` | Multi-compile với phạm vi keyword local. | Khi cần mọi lựa chọn local trong cấu hình, dù material không chứng minh đã dùng chúng. |
| Thuộc tính số + tính toán runtime | Một shader variant có thể xử lý nhiều giá trị property. | Khi biến đổi nhỏ, thường xuyên thay và chi phí shader hợp lý. |
| Shader riêng cho tính năng riêng | Không gộp quá nhiều tổ hợp vào một shader khổng lồ. | Khi hai loại vật liệu có logic render và số pass rất khác nhau. |

Ví dụ khai báo **một tùy chọn rim bật/tắt**:

~~~hlsl
#pragma shader_feature_local _ _USE_RIM
~~~

Dấu `_` đầu tiên biểu thị lựa chọn **không bật keyword**. Hai lựa chọn là *rim tắt* và *rim bật*. Nếu bỏ dấu này hoặc khai báo nhiều keyword trong một nhóm, ý nghĩa tập tổ hợp thay đổi; cần đọc đúng cú pháp pragma của phiên bản Unity.

Ví dụ **ba chế độ sương thay thế nhau**:

~~~hlsl
#pragma multi_compile_local _ FOG_LIGHT FOG_HEAVY
~~~

Đây là **một nhóm ba lựa chọn** (không có sương / nhẹ / dày), **không phải** hai công tắc độc lập tạo bốn tổ hợp. Vì dùng `multi_compile`, cần cân nhắc liệu build có thực sự cần tất cả chế độ; nếu chỉ một vài material có sương cố định, `shader_feature_local` hoặc shader riêng có thể phù hợp hơn.

### 4.1. Local keyword và global keyword

- **Local keyword** thuộc không gian keyword của shader; hữu ích khi nhiều shader có các tùy chọn riêng mang cùng tên.
- **Global keyword** phù hợp cho trạng thái áp dụng rộng hơn khi kiến trúc yêu cầu, nhưng có thể ảnh hưởng việc chọn variant và quản lý trạng thái ngoài một material.
- Các API như `LocalKeyword`, `GlobalKeyword` và cách bật/tắt keyword có thay đổi giữa các phiên bản Unity; cần đối chiếu target/version trước khi xây hệ runtime.

Không gán tên keyword toàn cục cho mọi công tắc nhỏ của vật liệu. Ưu tiên **local keywords** cho tùy chọn thực sự thuộc shader/material; dùng global state có chủ đích và giới hạn số tổ hợp.

### 4.2. Khi nào không nên dùng keyword?

Một property `_RimStrength` có thể là giá trị số từ 0 đến 1. Nếu shader luôn tính rim đơn giản và kết quả chỉ nhân với strength, thay đổi property **không nhất thiết cần thêm shader variant**. Tuy nhiên, nhánh runtime/uniform hoặc luôn tính toán có chi phí GPU riêng. Chọn giữa keyword và tính runtime dựa trên **chi phí compile, memory, số draw calls và GPU time**, không thay `shader_feature` bằng mọi phép `if` một cách máy móc.

**MaterialPropertyBlock** có thể đổi property cho từng Renderer mà không sửa Material asset, nhưng **không tự bật/tắt keyword hoặc tạo variant mới**. Với SRP Batcher, cách dùng MaterialPropertyBlock còn có thể ảnh hưởng batching; cần đo trên pipeline đang dùng.

## 5. Ví dụ ShaderLab/HLSL URP: một tùy chọn, hai variant

Ví dụ sau dành cho **Universal Render Pipeline (URP)**, không áp dụng nguyên cho Built-in hay HDRP. Shader tô một màu Unlit và có hiệu ứng rim đơn giản theo normal trong object space; để ví dụ dễ đọc, nó chỉ minh họa **biên dịch có/không có rim**, chưa có lighting, texture hay shadow pass.

Tạo file shader trong một dự án URP thử nghiệm, tên `URPVariantDemo.shader`:

~~~hlsl
Shader "GAME_UNITY/URP/VariantDemo"
{
    Properties
    {
        _BaseColor ("Base Color", Color) = (1, 1, 1, 1)
        [Toggle(_USE_RIM)] _UseRim ("Use Rim", Float) = 0
        _RimStrength ("Rim Strength", Range(0, 1)) = 0.4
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

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local _ _USE_RIM

            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseColor;
                float _UseRim;
                float _RimStrength;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float3 normalOS : NORMAL;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 normalWS : TEXCOORD0;
                float3 viewWS : TEXCOORD1;
            };

            Varyings Vert(Attributes input)
            {
                Varyings result;
                float3 positionWS =
                    TransformObjectToWorld(input.positionOS.xyz);

                result.positionCS =
                    TransformWorldToHClip(positionWS);
                result.normalWS =
                    TransformObjectToWorldNormal(input.normalOS);
                result.viewWS =
                    GetWorldSpaceViewDir(positionWS);

                return result;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                half3 rgb = (half3)_BaseColor.rgb;

                #if defined(_USE_RIM)
                    half3 n = normalize((half3)input.normalWS);
                    half3 v = normalize((half3)input.viewWS);
                    half rim = 1.0h - saturate(dot(n, v));
                    rgb += (half)_RimStrength * rim;
                #endif

                return half4(rgb, (half)_BaseColor.a);
            }
            ENDHLSL
        }
    }
}
~~~

**Quan sát trong code:**

- `#pragma shader_feature_local _ _USE_RIM` tạo hai lựa chọn **cho pass này** ở bước xét variant, trước stripping; thuộc tính `[Toggle(_USE_RIM)]` cung cấp ô bật/tắt trong Material Inspector.
- `#if defined(_USE_RIM)` khiến code tính rim chỉ nằm trong biến thể bật.
- `UnityPerMaterial` chứa hai property; cách khai báo phù hợp với hướng thiết kế shader tương thích SRP Batcher, nhưng còn cần kiểm tra các yêu cầu khác của pipeline.
- Tag `"RenderPipeline" = "UniversalPipeline"` và `Core.hlsl` xác định ví dụ này thuộc URP; không được coi là shader cross-pipeline.
- Với mẫu đơn giản này, rim chỉ là minh họa nhìn thấy được, chưa phải hiệu ứng rim production hoặc phép chiếu sáng PBR.

### 5.1. Đảm bảo biến thể được build khi cần bật ở runtime

Tạo **hai Material asset** `M_Guard_Normal` và `M_Guard_Rim` đều dùng shader trên:

- `M_Guard_Normal`: keyword `_USE_RIM` **tắt**.
- `M_Guard_Rim`: keyword `_USE_RIM` **bật** và có `_RimStrength` thích hợp.

Đảm bảo hai Material **được tham chiếu bởi nội dung thực trong build**, không chỉ nằm trong Project mà không được đóng gói. Khi đó hệ build có cơ sở để giữ các biến thể tương ứng, tùy quy tắc stripping của pipeline. Nếu chỉ material tắt rim xuất hiện trong build và về sau script mới bật `_USE_RIM`, biến thể bật có thể bị strip.

Ví dụ MonoBehaviour chọn một trong hai material **đã được đóng gói**:

~~~csharp
using UnityEngine;

public sealed class GuardVisualVariant : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;
    [SerializeField] private Material normalMaterial;
    [SerializeField] private Material rimMaterial;

    public void SetHighlighted(bool highlighted)
    {
        if (targetRenderer == null)
        {
            return;
        }

        Material selected =
            highlighted ? rimMaterial : normalMaterial;

        if (selected != null)
        {
            // Đổi material reference, không sửa nội dung asset.
            targetRenderer.sharedMaterial = selected;
        }
    }
}
~~~

Các tham chiếu Material được gán trong prefab/Scene khiến cả hai lựa chọn dễ được kiểm tra và đóng gói hơn. Đây chỉ là **chiến lược mô hình hóa trạng thái**: nếu có hàng nghìn đối tượng, thay material liên tục có thể ảnh hưởng batching và performance. Không dùng `renderer.material` vô tình tạo bản sao mỗi lần gọi để bật hiệu ứng, vì có thể phát sinh material instance và tăng memory.

### 5.2. Nếu cần tạo/bật keyword động?

Một lệnh như `material.EnableKeyword("_USE_RIM")` chọn keyword cho material hiện có, **không bảo đảm variant tương ứng đã được đưa vào bản build**. Khi game có nhiều tổ hợp chỉ xuất hiện qua code, hãy lập danh sách variant/runtime states và kiểm tra cách **giữ đủ biến thể** trong build (material references, Shader Variant Collection hoặc quy tắc stripping có kiểm soát).

Không đưa mọi biến thể vào `multi_compile` chỉ để khỏi gặp lỗi một keyword: điều đó có thể giải quyết rủi ro thiếu biến thể bằng cách chuyển thành **rủi ro thời gian build và kích thước shader**.

## 6. Stripping: biến thể nào còn lại trong Player?

**Shader variant stripping** nhằm loại những biến thể không cần thiết khỏi dữ liệu build. Nó có nhiều nguồn:

1. Cơ chế của `shader_feature` và danh sách material/keyword thực sự được tham chiếu.
2. Cài đặt của render pipeline, renderer asset, lighting/shadow/quality features.
3. Các quy tắc stripping mặc định theo target/Graphics API.
4. Custom build processor như `IPreprocessShaders` nếu dự án tự viết.

| Tình huống | Rủi ro | Cách kiểm tra |
| --- | --- | --- |
| Material trong Scene có keyword bật | Variant thường có cơ sở được giữ, còn tùy stripping khác. | Xem material, build log, bản build. |
| Chỉ bật keyword qua C# sau khi build | Biến thể cần thiết có thể không được xem là đang dùng. | Tạo manifest/material references hoặc collection đúng keyword. |
| Nội dung được tải từ Addressables/AssetBundles remote | Shader/variant trong Player và bundle có thể không khớp target/version. | Build content theo target và kiểm tra load trên Player thật. |
| Quality setting tắt tính năng shadow | Một số shadow variants có thể bị strip. | Test đúng quality level, không chỉ Editor High. |
| Tự viết processor xóa biến thể quá rộng | Shader thiếu lúc runtime, có thể hồng hoặc fallback sai. | Ghi nhận count và xây test cho toàn bộ feature quan trọng. |

**Không nhầm thiếu variant với shader không hỗ trợ:** material màu hồng có thể do shader missing, SubShader/pass không tương thích URP/HDRP, lỗi compile, stripping hoặc Graphics API/GPU không hỗ trợ. Đọc Player log/Console, xem shader và material thực sự dùng trước khi sửa stripping.

### 6.1. Phân biệt `shader_feature` và `multi_compile` khi quyết định strip

Giả sử game có 6 nút hiệu ứng bật/tắt, tất cả độc lập:

- Nếu dùng `multi_compile` cho tất cả: tối đa **64** lựa chọn mỗi pass, trước các quy tắc stripping khác.
- Nếu dùng `shader_feature`: tập giữ lại có thể nhỏ hơn nhiều nếu material được build chỉ dùng một vài tổ hợp; **nhưng** tổ hợp chỉ bật sau này bằng code có nguy cơ bị thiếu.
- Nếu gộp những hiệu ứng có thể điều chỉnh liên tục thành property runtime hợp lý, số nhóm keyword có thể giảm — **đổi lại** cần đo chi phí GPU của code chạy trong fragment.

Không chọn pragma chỉ dựa trên quy tắc “multi_compile luôn xấu, shader_feature luôn tốt”. Quyết định phụ thuộc **cách các biến thể xuất hiện trong game** và khả năng kiểm soát bộ build.

## 7. Thời gian biên dịch: tách ba giai đoạn

| Giai đoạn | Điều xảy ra | Đo ở đâu |
| --- | --- | --- |
| **Import/Editor** | Shader được xử lý, biên dịch các phần phục vụ Editor/preview, cache import. | Console, Editor log, thời gian import và domain/build workflow. |
| **Build content/Player** | Shader variants được thu thập, strip, biên dịch cho target và đóng gói. | Build report, Editor.log/build logs, công cụ shader compilation của phiên bản Unity. |
| **Runtime lần đầu render** | Engine/driver có thể nạp chương trình, chuẩn bị GPU program/PSO, upload resource. | Profiler/Frame Debugger/công cụ GPU; đo trên thiết bị thật. |

Một shader build mất lâu chưa chắc sẽ gây hitch trong game; ngược lại, build nhanh không bảo đảm một chương trình/PSO lần đầu render sẽ không giật. Với các API đồ họa khác nhau, cách cache pipeline state và thời điểm driver hoàn thiện công việc có thể khác.

### 7.1. Warmup có chọn lọc

Unity có cơ chế **Shader Variant Collection** để tập hợp và warm up các variant xác định, ví dụ:

~~~csharp
using UnityEngine;

public sealed class EncounterShaderWarmup : MonoBehaviour
{
    [SerializeField]
    private ShaderVariantCollection encounterVariants;

    // Gọi trong loading/preparation phase, KHÔNG gọi liên tục.
    public void WarmupBeforeEncounter()
    {
        if (encounterVariants == null)
        {
            return;
        }

        encounterVariants.WarmUp();
    }
}
~~~

**Cảnh báo thực tế:** `ShaderVariantCollection.WarmUp()` có thể **tốn thời gian CPU/GPU và gây spike** tại thời điểm gọi. Hãy kích hoạt trong loading screen hoặc giai đoạn chuẩn bị có kiểm soát. Việc warmup không đảm bảo **mọi tổ hợp state và PSO cụ thể** của một GPU/API đã được chuẩn bị; cần đo hiện tượng hitch khi **thật sự vẽ** material và pass cần thiết.

`Shader.WarmupAllShaders()` là cơ chế rộng hơn, nhưng có thể rất tốn chi phí và vẫn không nên được xem là bảo đảm tuyệt đối hết mọi hitch ở mọi nền tảng. Ưu tiên **danh sách có căn cứ** và kiểm chứng trên Player; đừng gọi warmup toàn bộ ngay giữa gameplay.

### 7.2. Quy trình tạo tập warmup hữu ích

1. Chọn các scene/encounter có shader mới xuất hiện bất ngờ (boss, hiệu ứng nổ, chuyển thời tiết).
2. Chạy bản Development Build hoặc công cụ ghi nhận variant theo khả năng của Unity/pipeline version.
3. Đảm bảo tập biến thể cần warmup **được đưa vào build** và Shader Variant Collection đúng shader/pass/keywords; chỉ có collection asset trong Project chưa chắc đã được đóng gói.
4. Warmup trong giai đoạn tải trước, sau đó thử lần render đầu của hiệu ứng.
5. So sánh p95/p99 frame time và các spike; nếu không giảm, điều tra nguyên nhân khác như Instantiate, texture upload, buffer creation hoặc Addressables load.

**Không để shader warmup che lỗi asset management:** một hiệu ứng giật khi xuất hiện còn có thể do load prefab, shader/texture upload, tạo ParticleSystem hoặc kích hoạt audio. Đo cụ thể trên **Unity Profiler** thay vì gọi mọi độ trễ là shader compilation.

## 8. Kiểm tra build bằng Editor C# nhưng không tự xóa variant

Hai mức quan sát có ích:

- **Material audit**: xem material nào đang bật những keyword nào. Đây là **tập được nhìn thấy từ asset**, không phải danh sách mọi biến thể có thể tồn tại.
- **Build callback**: xem bao nhiêu ShaderCompilerData được chuyển vào một callback stripping cho mỗi shader/pass, theo **thời điểm callback đó**. Đây **không nhất thiết là số biến thể cuối của build**.

### 8.1. Audit những keyword xuất hiện trên Material asset

Tạo file **`Assets/Editor/MaterialKeywordAudit.cs`**:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class MaterialKeywordAudit
{
    [MenuItem("Tools/Shaders/Report Material Keywords")]
    private static void Report()
    {
        string[] ids = AssetDatabase.FindAssets(
            "t:Material", new[] { "Assets" });

        var keywordsByShader =
            new Dictionary<Shader, HashSet<string>>();

        int missingShader = 0;

        foreach (string id in ids)
        {
            string path = AssetDatabase.GUIDToAssetPath(id);
            Material mat =
                AssetDatabase.LoadAssetAtPath<Material>(path);

            if (mat == null)
            {
                continue;
            }

            if (mat.shader == null)
            {
                missingShader++;
                Debug.LogWarning("Missing shader: " + path, mat);
                continue;
            }

            if (!keywordsByShader.TryGetValue(
                    mat.shader, out HashSet<string> combinations))
            {
                combinations = new HashSet<string>();
                keywordsByShader.Add(mat.shader, combinations);
            }

            // API legacy, vẫn hữu ích để minh họa audit.
            // Với Unity mới, có thể dùng enabledKeywords/LocalKeyword.
            string[] enabled = (string[])mat.shaderKeywords.Clone();
            Array.Sort(enabled, StringComparer.Ordinal);
            combinations.Add(string.Join("|", enabled));
        }

        foreach (var item in keywordsByShader)
        {
            Debug.Log(
                item.Key.name + ": " + item.Value.Count +
                " bộ keyword được quan sát từ Material.");
        }

        Debug.Log(
            "Material missing shader: " + missingShader);
    }
}
~~~

**Phạm vi của báo cáo:**

- Script **chỉ đọc asset và in log**, không sửa shader, material hoặc `.meta`.
- Nó tìm material lưu dưới `Assets`; có thể **không thấy** material được tạo trong runtime, nằm trong package, nội dung remote, hoặc tổ hợp được tạo bằng script.
- `Material.shaderKeywords` là API theo kiểu mảng tên cũ, có thể phát cảnh báo obsolete trên phiên bản mới; chuyển sang danh sách keyword đang bật tương ứng (`enabledKeywords`/`LocalKeyword`) nếu version yêu cầu.
- Tập keyword được nhìn thấy **không bằng số variant biên dịch**: một material có thể bật keyword không liên quan shader, nhiều pass có keyword khác nhau, và còn stripping/keyword bổ sung từ pipeline.

### 8.2. Build callback để quan sát, không chỉnh kết quả

Tạo file **`Assets/Editor/VariantBuildProbe.cs`**:

~~~csharp
using System.Collections.Generic;
using UnityEditor.Build;
using UnityEditor.Rendering;
using UnityEngine;

public sealed class VariantBuildProbe : IPreprocessShaders
{
    public int callbackOrder => 0;

    public void OnProcessShader(
        Shader shader,
        ShaderSnippetData snippet,
        IList<ShaderCompilerData> data)
    {
        if (shader == null ||
            shader.name != "GAME_UNITY/URP/VariantDemo")
        {
            return;
        }

        Debug.Log(
            $"Build variant probe: {shader.name}, " +
            $"pass={snippet.passName}, " +
            $"candidates at callback={data.Count}");

        // KHÔNG xóa phần tử từ data trong bài học này.
    }
}
~~~

**Quan trọng:** `IPreprocessShaders` có thể tham gia stripping shader nếu code **xóa `ShaderCompilerData`** khỏi danh sách. Ở đây ta **cố ý không chỉnh `data`** để tránh vô tình làm mất biến thể trong bản phát hành. Số `data.Count` được ghi nhận ở **thời điểm callback**, phụ thuộc thứ tự callback và build settings; không tự nhận đây là “chính xác toàn bộ variant cuối cùng được đóng trong build”.

Các Editor API cụ thể thay đổi theo phiên bản Unity. Nếu `ShaderSnippetData.passName` hoặc API audit keyword không khớp phiên bản đang dùng, tra cứu SDK tương ứng và điều chỉnh; không đưa thư mục `Editor` hay namespace `UnityEditor` vào assembly runtime.

## 9. Kiểm thử tương thích pipeline và thiết bị

Một shader variant hợp lệ còn phụ thuộc render pipeline và target:

| Trường hợp | Cần kiểm tra |
| --- | --- |
| Built-in → URP | Shader cần SubShader/Pass tương thích URP; Surface Shader Built-in hoặc `GrabPass` không tự chuyển. |
| URP ↔ HDRP | Khác pipeline/shader library, material và features; không coi hai shader là hoán đổi được. |
| Shader Graph | Target được cấu hình đúng pipeline, keywords/branches phát sinh có kiểm soát. |
| Android cấu hình thấp | Graphics API, GPU support, texture format, shader precision và variant stripping. |
| iOS/Metal | Shader compilation/feature support riêng; test Player trên thiết bị thật. |
| Desktop D3D/Vulkan/Metal | Kết quả driver/backend có thể khác Editor và khác nhau giữa GPU. |
| Addressables/AssetBundles | Nội dung build theo đúng target/catalog; shader và variant có trong dữ liệu được load. |

### 9.1. Triage khi một vật thể màu hồng

1. **Shader/material reference:** material trỏ tới shader đúng, không phải missing/fallback? `Shader.Find` ở runtime không phải cách buộc shader chắc chắn được đóng gói.
2. **SRP compatibility:** shader có tag/pass và include phù hợp pipeline đang hoạt động không? Console báo lỗi compile không?
3. **Platform support:** Graphics API và hardware feature có hợp lệ? Có fallback đúng không?
4. **Stripping:** một keyword/lighting variant chỉ bật trong build/runtime có bị cắt không? Xem build log, materials/collection và settings.
5. **Asset content:** Addressables hoặc bundle có được build cùng target và phiên bản đúng? Có dependency shader cần thiết?

Khi màu không hồng nhưng sai, kiểm tra **normal mapping, alpha, render queue, lighting, fog, shadow pass và màu sRGB/HDR** trước khi đổ lỗi cho thiếu variant. Việc thêm mọi shader vào **Always Included Shaders** có thể làm build phình mà không sửa vấn đề pass hoặc pipeline không tương thích.

`Shader.isSupported` chỉ phản ánh khả năng hỗ trợ shader trong môi trường đồ họa **đang chạy** và không chứng minh mọi variant/pass đều đã được giữ trong các Player build khác. Một kết quả `true` ở Editor không thay thế kiểm tra trên GPU đích.

## 10. Tính ngân sách và unit test thuần C#

Để tránh suy luận sai với hàng trăm keyword, tạo hàm thuần C# tính **trần tổ hợp**. Tạo file `VariantBudgetMath.cs`:

~~~csharp
using System;

public static class VariantBudgetMath
{
    // choices = số lựa chọn của từng nhóm keyword độc lập.
    public static long CountCandidates(params int[] choices)
    {
        if (choices == null)
        {
            throw new ArgumentNullException(nameof(choices));
        }

        long total = 1;
        foreach (int count in choices)
        {
            if (count <= 0)
            {
                throw new ArgumentOutOfRangeException(
                    nameof(choices),
                    "Mỗi nhóm phải có ít nhất một lựa chọn.");
            }

            total = checked(total * count);
        }

        return total;
    }
}
~~~

Tạo test EditMode trong test assembly dùng Unity Test Framework/NUnit:

~~~csharp
using System;
using NUnit.Framework;

public sealed class VariantBudgetMathTests
{
    [Test]
    public void SixIndependentSwitches_GiveSixtyFour()
    {
        long count = VariantBudgetMath.CountCandidates(
            2, 2, 2, 2, 2, 2);

        Assert.AreEqual(64L, count);
    }

    [Test]
    public void ThreeModesAndTwoSwitches_GiveTwelve()
    {
        Assert.AreEqual(
            12L, VariantBudgetMath.CountCandidates(3, 2, 2));
    }

    [Test]
    public void InvalidOrOverflowInput_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            VariantBudgetMath.CountCandidates(2, 0));

        Assert.Throws<OverflowException>(() =>
            VariantBudgetMath.CountCandidates(
                int.MaxValue, int.MaxValue, int.MaxValue));
    }
}
~~~

Đây là **bài toán tổ hợp**, không phải phép đếm build thực. Khi một keyword chỉ xuất hiện trong một pass, một keyword được strip, hoặc hai lựa chọn không thể cùng tồn tại, số compiled variants sẽ khác kết quả tính. Phép tính dùng để **nhận ra nguy cơ sớm**, không dùng thay báo cáo/benchmark.

## 11. Kế hoạch quản lý variant trong dự án lớn

Một quy trình làm việc có hiệu quả:

| Giai đoạn | Việc thực hiện | Tiêu chí đạt |
| --- | --- | --- |
| **Baseline** | Ghi Unity/URP-HDRP version, target/Graphics API, thời gian clean build, build size, shader compile log, frame-time p95/p99. | Có số gốc để so sánh. |
| **Inventory** | Liệt kê shader quan trọng, material keyword combinations, tính năng runtime/remote và pass. | Biết ai sở hữu mỗi shader và nhóm keyword. |
| **Budget** | Tính tổ hợp lý thuyết, tìm nhóm tăng gấp đôi không cần thiết. | Có mục tiêu giảm variant/compile time. |
| **Trim** | Chuyển tùy chọn vật liệu sang local keywords/`shader_feature`, tách shader hoặc dùng property nếu hợp lý. | Không mất tính năng runtime bắt buộc. |
| **Strip safely** | Dựa trên material/content/pipeline settings, điều chỉnh custom stripping có test. | Không thiếu keyword cần dùng trên target. |
| **Warmup selectively** | Thu thập variant của encounter quan trọng, warmup trong loading. | Hitch lần xuất hiện đầu giảm theo đo đạc. |
| **Build & verify** | Build các target/quality level, remote bundle, chạy trên thiết bị tối thiểu. | Visual đúng và performance đạt ngân sách. |

**Mục tiêu không phải “variant càng ít càng tốt”.** Nếu một biến thể giúp shader không phải làm nhiều phép tính nặng ở mọi pixel, bỏ variant có thể làm GPU chậm hơn. Tối ưu phải nhìn **tổng chi phí**: compile time, build size, memory, batching, GPU time và hitch runtime.

### 11.1. Quy tắc cho shader do nhiều team cùng sửa

- Mỗi keyword nên có **ý nghĩa, owner và danh sách trạng thái runtime hợp lệ**.
- Không thêm một keyword bật/tắt vào shader dùng chung nếu chưa xem số tổ hợp hiện tại và các pass bị ảnh hưởng.
- Khi dùng Shader Graph, kiểm tra Keyword Definition/Scope và **variant count** do graph/pipeline tạo, không chỉ số node trong graph.
- Ghi rõ biến thể nào **chỉ dùng trong Editor**, biến thể nào dùng ở runtime, biến thể nào xuất hiện qua bundle hoặc quality setting khác.
- Kiểm tra thay đổi shader cùng **prefab/material references** trong source control để tránh keyword mới chưa được build.
- Đặt cảnh báo CI cho build-time/size tăng bất thường; đừng dựa hoàn toàn vào một con số từ Editor để đánh giá bản mobile.

## 12. Bài thực hành: giảm variant mà không làm hỏng hiệu ứng

### Dữ liệu tình huống

Scene `ForestArena` trong game URP có lính canh, lá cây, vật thể phát sáng và một boss. Shader chung của nhóm hiệu ứng được thiết kế có:

- **6 công tắc độc lập** bật/tắt, đều có thể có trong cùng một shader pass.
- **3 pass** giả định đều sử dụng cả 6 công tắc.
- Một tính năng **rim highlight** chỉ bật khi người chơi chọn mục tiêu; hai material normal/rim được tham chiếu.
- Một hiệu ứng nổ đặc biệt chỉ xuất hiện khi boss vào phase 2, được tải theo nhu cầu qua Addressables.
- Build cho **desktop** và **Android** với mục tiêu 60 FPS trên thiết bị thử (ngân sách khoảng **16,67 ms/frame**).

### Yêu cầu

1. Tính trần tổ hợp của **một pass** với 6 công tắc; sau đó tính tổng tổ hợp-pass giả định nếu **3 pass đều dùng toàn bộ**.
2. Đề xuất chuyển **hai công tắc ít quan trọng** thành property runtime hoặc loại bỏ nếu không còn gameplay sử dụng. Tính lại trần tổ hợp khi chỉ còn 4 công tắc.
3. Tạo `URPVariantDemo.shader` và hai Material: `M_Guard_Normal` tắt `_USE_RIM`, `M_Guard_Rim` bật `_USE_RIM`. Dùng `GuardVisualVariant` đổi material trong Play Mode.
4. Chạy `MaterialKeywordAudit`. Ghi nhận số **bộ keyword nhìn thấy ở material**, đừng gọi đó là số variant build cuối.
5. Build một bản **Development Build** và dùng `VariantBuildProbe` quan sát số `ShaderCompilerData` tại callback cho `GAME_UNITY/URP/VariantDemo`. So sánh với phép tính lý thuyết; ghi rõ những giả định khác nhau.
6. Thử phiên bản chỉ tham chiếu material rim-tắt trong build, sau đó code bật rim động. Kiểm tra build log/hiển thị xem biến thể bị strip hay không; khôi phục việc tham chiếu cả hai material và kiểm tra lại.
7. Preload hiệu ứng boss và warmup các shader variants thực sự cần trong loading phase; so sánh lần xuất hiện đầu với trước khi warmup, ghi CPU/GPU frame time và spike.
8. Chạy trên desktop và Android mục tiêu; xác minh không có material hồng, và các shader/custom features tương thích Graphics API/URP renderer trên từng máy.

### Đáp án tự đối chiếu

| Câu hỏi | Kết quả |
| --- | --- |
| 6 công tắc độc lập → một pass | `2^6 = 64` tổ hợp lý thuyết. |
| 3 pass đều sử dụng cả 6 công tắc | `64 × 3 = 192` tổ hợp-pass lý thuyết. |
| Giảm còn 4 công tắc → một pass | `2^4 = 16` tổ hợp. |
| Còn 4 công tắc, 3 pass cùng dùng | `16 × 3 = 48` tổ hợp-pass. |
| Giảm từ 192 xuống 48 bằng bao nhiêu lần? | **4 lần** số tổ hợp lý thuyết. Không đồng nghĩa build time chắc chắn giảm bốn lần. |
| Hai material on/off có ý nghĩa gì? | Cung cấp hai cấu hình keyword rõ ràng, dễ giữ/test hai variant nếu asset thực sự được đưa vào build. |
| Material audit báo 2 bộ keyword có chứng minh build có đúng 2 variant? | **Không**; còn pass/pipeline stripping/target/graphics states. |
| Warmup có bảo đảm không còn hitch? | **Không**; có thể còn PSO preparation, tải prefab/texture, khởi tạo VFX hoặc công việc CPU khác. |
| Cùng shader URP có mặc nhiên chạy trong HDRP? | **Không**; phải có shader/pass phù hợp pipeline khác. |
| Shader làm Editor đẹp nhưng Android lỗi thì xử lý gì? | Kiểm tra shader variant, GPU/Graphics API, pipeline asset/quality level, Player logs và bản build content theo target. |

### Tiêu chí nghiệm thu

- Có bảng số **lý thuyết** và log/báo cáo **build thực**, không nhầm hai loại.
- Hiệu ứng normal/rim đều hoạt động trên bản build của các target cần hỗ trợ.
- Không cắt mất các biến thể chỉ xuất hiện qua gameplay hoặc content remote.
- Shader warmup được đặt ở thời điểm hợp lý và có phép đo before/after, không chỉ suy luận.
- Thời gian build, kích thước build, bộ nhớ và frame time đạt mục tiêu đã chốt.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Thêm một keyword làm thời gian build tăng mạnh | Variant nhân đôi ở nhiều pass và target. | Tính lại tổ hợp, xem phạm vi keyword và giảm lựa chọn không cần. |
| Material đẹp trong Editor nhưng hồng trong Player | Missing/stripped shader variant, compile error hoặc pipeline/GPU không hỗ trợ. | Đọc Player/build log, kiểm tra variant, pass, SRP và Graphics API. |
| Runtime bật keyword nhưng hiệu ứng không hiện | `shader_feature` variant bật không được giữ trong build. | Giữ variant bằng material references/collection hoặc thiết kế `multi_compile` khi thật cần. |
| Dùng `multi_compile` ở mọi nơi | Build/size tăng do sinh nhiều tổ hợp không dùng. | Chọn `shader_feature_local` cho tùy chọn material có trạng thái biết trước. |
| Bật/tắt keyword của mọi material tạo nhiều phiên bản giống nhau | Dùng `renderer.material` vô tình tạo instance riêng. | Dùng material được quản lý, tránh nhân bản khi không cần. |
| Sửa material property nhưng shader không đổi nhánh keyword | Property và keyword là hai cơ chế khác nhau. | Bật keyword đúng hoặc thiết kế runtime branch thật sự. |
| Shader mới xuất hiện gây khựng ở lần đầu | Driver/PSO prep, shader load hoặc resource initialization. | Profile, preload/warmup có chọn lọc, đo Player build. |
| Warmup ngay lúc gameplay làm game giật | Warmup có chi phí và chạy sai thời điểm. | Đặt vào loading phase, giới hạn collection, đo duration. |
| Một custom stripper xóa sạch biến thể cần thiết | `IPreprocessShaders` loại `ShaderCompilerData` sai điều kiện. | Test các trạng thái runtime, rollback stripper và rà build. |
| Material pass không hiện trên URP nhưng shader có trong build | Shader/LightMode/RenderPipeline tag không phù hợp SRP. | Chuyển shader hoặc pass cho pipeline chính xác. |
| AssetBundle remote render sai trên target khác | Bundle/shader compile cho Graphics API hoặc platform không phù hợp. | Build content per-target, kiểm tra catalog và shader dependencies. |
| Audit thấy ít keyword nhưng build vẫn lâu | Shader Graph/pipeline keywords, các pass và backend khác không được audit tĩnh đếm. | Dùng callback/log/build report để phân tích phạm vi thực tế. |

## Ghi nhớ

**Shader variant là một tổ hợp biên dịch, không phải một material hay một draw call.** Các nhóm keyword có thể nhân số tổ hợp rất nhanh; `shader_feature_local` phù hợp khi biết những trạng thái material sẽ có trong build, còn `multi_compile` dành cho các lựa chọn cần hiện diện theo chính sách runtime nhưng phải cân nhắc chi phí. **Stripping** có ích nếu không xóa biến thể cần thiết; **warmup** có ích nếu được đặt vào loading và đo thực tế, nhưng không bảo đảm mọi PSO đã sẵn sàng. Khi phát hành, phải xác nhận shader/pass tương thích **render pipeline + Graphics API + GPU**, đo thời gian build và frame time trên thiết bị đích, đồng thời kiểm tra các variant chỉ xuất hiện qua Addressables hoặc gameplay.
