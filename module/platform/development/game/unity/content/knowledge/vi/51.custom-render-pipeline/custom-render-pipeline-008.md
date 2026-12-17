# So chi phí CPU và GPU của pipeline thử nghiệm với URP trên cùng cảnh và thiết bị trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, việc phát triển và phát hành trò chơi bằng Unity không chỉ gồm scene, GameObject, prefab, C# và `MonoBehaviour`, mà còn gồm lựa chọn cách dựng hình, chất lượng hình ảnh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Khi tự viết **Scriptable Render Pipeline (SRP)**, câu hỏi quan trọng không phải chỉ là “cảnh đã render được chưa?”, mà là **“pipeline thử nghiệm tiết kiệm hay làm tăng bao nhiêu chi phí CPU và GPU so với Universal Render Pipeline (URP), trong điều kiện so sánh công bằng?”**

Bài thuộc chương **Tự viết render pipeline**, tập trung trực tiếp vào nhiệm vụ: **so chi phí CPU và GPU của pipeline thử nghiệm với URP trên cùng cảnh và thiết bị**. Ta sẽ xây một thí nghiệm có thể lặp: cùng scene, camera, thiết bị, độ phân giải, tập vật thể và ngân sách hình ảnh; thu số liệu main thread, render thread, GPU và thời gian khung hình; phân tích pass/draw calls, rồi quyết định khi nào custom SRP đáng tiếp tục phát triển.

Sau bài, bạn có thể:

1. Phân biệt **chi phí CPU dựng frame**, **render-thread submission**, **thời gian GPU**, **frame time** và **FPS**; không cộng các giá trị này một cách máy móc.
2. Định nghĩa hai thí nghiệm: **same-feature / same-quality** và **common-denominator unlit**.
3. Thiết lập **cùng scene và cùng thiết bị**, kiểm soát camera path, target resolution, dynamic resolution, shadows, post-processing, batching và graphics API.
4. Dùng Unity **Profiler**, **GPU Profiler**, **Profile Analyzer**, **Frame Debugger**, **Rendering Debugger/Frame Debugger** và công cụ hệ thống để thu evidence đúng loại.
5. Gắn **profiling markers** vào các pass của custom SRP mà không nhầm chúng với toàn bộ GPU frame time.
6. Viết một `MonoBehaviour` phát lại camera path cố định và một script tham khảo dùng `FrameTimingManager` để thu thống kê hỗ trợ.
7. Thiết kế phép đo có warm-up, số mẫu đủ, thứ tự **URP–SRP–SRP–URP (ABBA)**, đo lặp và quản lý nhiệt độ thiết bị.
8. Tính phần trăm thay đổi CPU/GPU, p50/p95/p99, ngân sách thời gian cho 60/90 FPS và ước lượng giới hạn do bottleneck.
9. Biết các nguyên nhân khiến **SRP CPU nhanh hơn nhưng frame time vẫn tệ hơn**, chẳng hạn shadow, overdraw, blending hoặc thiếu GPU optimizations.
10. Đưa ra một kết luận kỹ thuật có điều kiện: cải tiến ở đâu, hy sinh tính năng nào, và khi nào số liệu chưa đủ để tuyên bố pipeline tốt hơn URP.

**Giới hạn:** ví dụ nhắm tới Unity hỗ trợ SRP và URP, nhưng tên công cụ, API Profiler, đường đi của menu và mức hỗ trợ GPU profiling thay đổi theo Unity version, Graphics API, hệ điều hành và thiết bị. Những số liệu trong bài là **dữ liệu giả định để luyện phân tích**, không phải phép đo Unity đã được chạy. Cần xác nhận version thực khi triển khai.

## 1. “Pipeline nhanh hơn” là nhận định chưa đủ nghĩa

Một render pipeline có thể giảm công việc trên CPU nhưng làm GPU bận hơn, hoặc giảm số draw calls nhưng tăng số pixel được vẽ lại. Nếu chỉ nói “FPS tăng”, ta chưa biết điều gì đã thay đổi.

| Nhận định nghe được | Cần xác minh thêm |
| --- | --- |
| “Custom SRP có ít draw calls hơn” | Có giảm CPU render time không, hay mất batching/instancing? |
| “GPU chỉ mất 7 ms” | Có phải đo đúng GPU frame, GPU profiling được hỗ trợ không? |
| “URP 120 FPS, SRP 100 FPS” | VSync, targetFrameRate, resolution và feature parity có giống? |
| “Custom SRP nhanh hơn vì bỏ shadows” | **Không phải so cùng chất lượng** nếu URP vẫn dựng shadows |
| “Main Thread giảm 30%” | Render Thread/GPU và p95 frame time có tốt hơn không? |
| “Shader pass tối ưu hơn” | Cảnh có còn cùng vật thể, shader output và material features không? |
| “Editor Stats cho draw calls thấp hơn” | Player build trên target có cùng kết quả không? |
| “GPU Usage có 0 ms” | Có thể **không thu được dữ liệu**, không phải GPU chạy miễn phí |

Một thí nghiệm tốt phải chỉ rõ **đối tượng so sánh, metric, cấu hình và phạm vi kết luận**. Kết luận “pipeline A nhanh hơn B” chỉ có nghĩa khi nêu **nhanh hơn ở CPU/GPU/frame time, trong cảnh và thiết bị nào, với cùng mức tính năng hoặc chất lượng nào**.

## 2. Hai phép so sánh phải được ghi thành hai mục tiêu riêng

### Phép thử P0 — Chi phí nền trên mẫu nội dung chung

So custom SRP tối giản với URP được rút về cùng tập tính năng, chẳng hạn:

- Chỉ render geometry opaque và một số transparent unlit giống nhau.
- Không real-time shadows, post-processing, SSAO, bloom, decals, volumetric và reflection features không tương đương.
- Cùng shader passes được cả hai pipeline hỗ trợ, cùng materials, render queue và sorting.
- Cùng camera background/clear, render target format, MSAA và dynamic resolution được kiểm soát.
- Cùng occlusion/culling policy hoặc ghi rõ khác biệt còn lại.

**Mục tiêu:** ước lượng chi phí nền của orchestration, culling, batching, draw submission, pass setup và xử lý render targets trên một tập việc có thể đối chiếu.

### Phép thử P1 — Chi phí cho chất lượng/tính năng gần tương đương

So pipeline thử nghiệm với URP trong một cảnh game đại diện có shadow/light/transparency/post-processing, **nếu cả hai thực sự hỗ trợ và cho output có thể chấp nhận là tương đương**.

**Mục tiêu:** xác định liệu một pipeline tự viết có **đáng thay URP cho game thực tế** hay không, kể cả chi phí bảo trì renderer features, shader compatibility, XR/multi-camera và thiết bị khác nhau.

| Khía cạnh | P0: mẫu chung tối giản | P1: gần feature parity |
| --- | --- | --- |
| Lighting | Có thể chỉ unlit | Kiểm tra mô hình light/shadow tương đương |
| Shadows | Cùng tắt | Cùng số shadow casters, cascade, bias, resolution |
| Postprocessing | Cùng tắt | Các hiệu ứng/cường độ/phân giải tương đương |
| Draw distance | Giống | Giống |
| GPU workloads | Chủ yếu geometry/overdraw cơ bản | Nhiều passes, light/shadow/post |
| Kết luận hợp lệ | Chi phí nền cho tập việc chung | Hiệu năng trong một cấu hình gameplay thực |
| Kết luận **không** hợp lệ | “Custom SRP nhanh hơn URP cho mọi game” | “Hai pipeline có chất lượng tương đương” nếu hình ảnh khác rõ |

**Không gộp P0 và P1 thành một biểu đồ rồi tuyên bố pipeline thắng chung.** Nếu custom SRP không có shadow, tốt hơn nên ghi **“P1 chưa đủ parity để so công bằng”** thay vì tắt shadow trong URP mà không nói.

## 3. Phạm vi của một custom SRP thử nghiệm

Một SRP tự viết thường được hiện thực bằng một `RenderPipelineAsset` tạo `RenderPipeline`. Render loop có thể:

1. Nhận camera(s) và tham số culling.
2. Cull renderers/lights liên quan.
3. Setup camera/render targets.
4. Clear buffer.
5. Render opaque geometry.
6. Render skybox, transparent geometry.
7. Thực hiện shadow/light passes nếu có.
8. Render post-process/resolve/upscale nếu có.
9. Submit commands và hoàn tất frame theo cơ chế Unity.

```mermaid
flowchart LR
    A["Scene + Camera + Renderers"] --> B["Culling"]
    B --> C["Render target setup"]
    C --> D["Opaque draws"]
    D --> E["Skybox / Transparent"]
    E --> F["Shadows / Post / Resolve nếu có"]
    F --> G["Submit GPU work"]
    G --> H["Present / display"]
```

**URP** là pipeline sản xuất có nhiều lựa chọn cấu hình, renderer features và tối ưu/chi phí tích hợp. **Custom SRP thử nghiệm** có thể bỏ bớt tính năng và đơn giản hơn, nhưng muốn phát hành game cần tự chịu trách nhiệm về culling, sorting, lighting, shader variants, camera stacking, shadows, post, rendering compatibility và debugging tương ứng.

### Đối tượng thử nghiệm phải được định danh

| Thông tin | Ví dụ cần ghi |
| --- | --- |
| Unity Editor | Phiên bản cụ thể, ví dụ một bản Unity LTS được nhóm khóa |
| URP package | Phiên bản package và renderer asset |
| Custom SRP | Source revision/commit riêng |
| Graphics API | Vulkan, Direct3D 11/12, Metal hoặc API của target |
| Build target | Windows x64/Android ARM64/... |
| Pipeline asset | URP asset A hoặc custom SRP asset B |
| Scene | `PipelineBench_01.unity` với revision/hash |
| Shader set | Shared unlit shaders cho P0 hoặc parity shader plan cho P1 |
| Device | Model, GPU, CPU, RAM, OS, driver/thermal state |
| Frame target | Resolution, refresh, VSync, targetFrameRate |
| Data ID | Benchmark run ID, seed, camera path, profile |

Đừng so hai bản khác nhau của project trong khi một bản vô tình đã sửa hàng trăm prefab: một phép thử cần **chỉ thay đúng biến chủ đích**.

## 4. “Cùng scene” chưa đủ nếu vật thể render khác nhau

Một scene Unity có thể dùng chung giữa URP và custom SRP nhưng những thành phần thực sự vẽ ra **không giống nhau**:

- URP Lit material có shader passes mà custom SRP chưa render.
- Shadow map chỉ được URP tạo, custom SRP bỏ qua.
- Camera stacking hoặc UI Overlay chạy ở một pipeline nhưng không pipeline còn lại.
- Một pipeline hỗ trợ depth prepass, một pipeline không.
- URP có renderer features (decal, SSAO, outline), custom không.
- Một pipeline dùng shader variants/lod và batching khác.
- Shader bị pink ở custom SRP nên GPU làm ít việc hơn vì vật liệu không được hỗ trợ.
- Một pipeline bị mất transparent objects do sai RenderQueueRange.
- Đường culling hoặc occlusion khác làm số objects được vẽ không tương đương.

### Bảng kiểm hình ảnh trước khi lấy số

| Điều kiện | URP | Custom SRP | Hợp lệ để so P0? |
| --- | --- | --- | --- |
| Cùng số GameObjects/mesh instances có thể nhìn | Có | Có | Có |
| Cùng mesh LOD và camera clipping planes | Có | Có | Có |
| Cùng culling mask, scene visibility và camera pose | Có | Có | Có |
| Cùng shader output cho unlit benchmark | Có | Có | Có |
| Cùng thứ tự vẽ opaque/transparent hợp lệ | Có | Có | Có |
| Material bị missing/pink ở một pipeline | Không | Có | **Không** |
| URP bật bloom nhưng custom không có | Có | Không | **Không** cho P1 |
| URP bật shadows nhưng custom không | Có | Không | **Không** cho P1 |
| Cùng render target và MSAA | Có | Có | Có |

Dùng **screenshot cùng camera pose** và **Frame Debugger** để đối chiếu các passes và số renderer/draws. Có thể dùng **image-diff** với ngưỡng có lý do, nhưng TAA/dithering/tonemapping có thể tạo khác biệt hợp lệ; **chênh pixel không tự kết luận sai tính năng**, và ảnh gần giống không có nghĩa GPU workload giống.

## 5. Shader và material: bẫy lớn khi so SRP với URP

Một URP Lit shader được viết cho hệ lighting và shader libraries của URP **không mặc nhiên hoạt động đúng** dưới một custom SRP chỉ có draw opaque. Kết quả thiếu material, sai màu hoặc bỏ draw không thể dùng làm benchmark thắng URP.

### Cách chuẩn bị P0

Tạo một shader unlit có **pass tag tương thích với cả đường render URP được cấu hình và custom SRP**. Trong một số phiên bản, pass với `LightMode = "SRPDefaultUnlit"` có thể được cả URP và custom SRP đơn giản chọn khi draw; tuy nhiên phải **xác nhận trong Frame Debugger** với chính package/version của project.

Ví dụ shader khái niệm:

```shaderlab
Shader "Benchmark/SharedUnlit"
{
    Properties
    {
        _MainTex ("Texture", 2D) = "white" {}
        _Tint ("Tint", Color) = (1,1,1,1)
    }

    SubShader
    {
        Tags
        {
            "RenderType" = "Opaque"
        }

        Pass
        {
            Name "BenchmarkUnlit"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag

            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/SpaceTransforms.hlsl"

            TEXTURE2D(_MainTex);
            SAMPLER(sampler_MainTex);

            CBUFFER_START(UnityPerMaterial)
                float4 _Tint;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    TransformObjectToHClip(input.positionOS.xyz);
                output.uv = input.uv;
                return output;
            }

            half4 frag(Varyings input) : SV_Target
            {
                return SAMPLE_TEXTURE2D(
                    _MainTex, sampler_MainTex, input.uv)
                    * _Tint;
            }
            ENDHLSL
        }
    }
}
```

**Quan trọng:** đây là ví dụ **có tính minh họa về pass và dữ liệu**, không phải shader được bảo đảm chạy trên mọi URP/custom SRP. Đoạn mẫu chủ ý **không ràng buộc SubShader với tag `"RenderPipeline" = "UniversalPipeline"`** vì tag đó có thể khiến custom SRP không chọn được SubShader. Với pipeline hoặc phiên bản yêu cầu cách chọn khác, có thể cần **SubShader/Pass riêng cho từng pipeline** nhưng đảm bảo cùng output và cùng lượng công việc. Các đường include, helper transforms và macro có thể đổi theo Unity/Core RP package version. **Không dùng shader đang bị fallback/missing** để lấy số liệu; phải xác minh nó được vẽ với pass mong đợi trong cả hai pipeline.

### Cách làm sạch hơn nếu đang dùng SRP riêng

Giữ một **shader contract riêng cho benchmark**:

- Cùng mesh vertices/UV, textures và sampler state.
- Cùng precision nếu có thể (float/half).
- Cùng phép nhân màu/alpha và cùng Blend/ZWrite/ZTest/Cull.
- Cùng số shader keyword variants được dùng.
- Cùng shader pass đích và render queue.
- Đối chiếu compiled variants hoặc thời gian GPU nếu sự khác biệt do compiler/backend không tránh được.

**Cùng texture file chưa chắc cùng GPU cost** nếu sampler, compression, mip levels hoặc shader instructions khác. Mục tiêu là hiểu **chi phí pipeline** chứ không đo một shader hoàn toàn khác.

## 6. Cảnh benchmark đại diện: static, camera path và độ phức tạp

Đặt một scene `PipelineBench_01` (tên minh họa) với nội dung như sau:

```text
PipelineBench_01
├── CameraBench (Camera, BenchmarkCameraReplay)
├── StaticEnvironment
│   ├── Ground mesh
│   ├── Walls and columns
│   └── Repeating props (meshes/materials)
├── Actors
│   ├── 50 animated/moving objects (nếu P1)
│   └── 200 static objects
├── Transparency
│   └── 20 transparent quads (kiểm soát overdraw)
├── Lighting
│   ├── Directional Light (chỉ P1 khi tương đương)
│   └── Shadow casters (chỉ P1 khi tương đương)
├── UI
│   └── Minimal static benchmark overlay (nếu dùng)
└── BenchmarkRuntime
    └── FrameTimingProbe
```

**Đừng dùng ngay một scene hỗn hợp thật nhiều hiệu ứng làm thí nghiệm đầu tiên.** Nên đo theo tầng:

1. **S0 Empty:** clear/backbuffer, một camera, đo chi phí khởi tạo các passes.
2. **S1 Opaque:** nhiều mesh unlit và vật thể static/instanced, đo culling/draw overhead.
3. **S2 Transparent:** bổ sung transparency, đo sorting/overdraw/blending.
4. **S3 Feature parity:** shadows/lights/postprocessing/AA khi có hai phiên bản tương đương.
5. **S4 Production slice:** một lát cắt gameplay thật với input, animation, VFX/UI và resource loading đã kiểm soát.

Nếu P0 custom nhanh hơn ở S0 nhưng chậm hơn ở S3, đó là kết quả có giá trị: chi phí orchestration thấp không đồng nghĩa renderer cuối cùng hiệu quả hơn URP.

### Ngân hàng cảnh không được thay tùy hứng giữa lượt

| Kịch bản | Biến kiểm soát | Nguyên nhân |
| --- | --- | --- |
| Fixed camera | Camera pose/FOV cố định | So pass/draw overhead ít nhiễu |
| Replay camera | Cùng frame-index camera path | So khi có biến động culling/overdraw |
| High geometry | Tăng meshes/instances cùng số lượng | Phát hiện CPU submission/culling |
| High overdraw | Tăng transparent layers giống nhau | Phát hiện GPU fragment cost |
| Shadow stress | Shadow casters/lights giống nhau | Chỉ hợp lệ khi feature parity |
| Multi-camera | Cùng number/camera stacking behavior | Đo camera overhead nếu hai pipeline hỗ trợ |

Các kịch bản là **nhiều thí nghiệm riêng**. Không thay 2–3 biến cùng lúc rồi tìm nguyên nhân từ một con số.

## 7. Khóa thiết bị và cấu hình trước khi benchmark

Một so sánh **cùng thiết bị** phải đảm bảo bối cảnh chạy giống nhau:

- **Cùng máy vật lý**, cùng CPU/GPU/driver/OS và cách cấp nguồn.
- Cùng độ phân giải **thực tế nội bộ** của render target, không chỉ cùng window size.
- Cùng Graphics API và color space (Linear/Gamma) theo thiết kế.
- Cùng refresh rate, VSyncCount và `Application.targetFrameRate`; ghi rõ điều kiện cap/unlimited.
- Cùng chất lượng texture, anisotropic filtering, MSAA, render scale, dynamic resolution.
- Cùng screen orientation (mobile) và safe area nếu có ảnh hưởng.
- Cùng mức shader variants/Shader Warmup, texture streaming state, AssetBundles loaded.
- Cùng Scripting Backend, IL2CPP/Mono, stripping và quality settings.
- Cùng scene physics/time step, camera clip planes, culling masks, LOD biases và occlusion policies.
- Không chạy một lần với **GPU Profiler/deep profiling** còn lần kia không.

### Tắt/kiểm soát cơ chế che sự khác biệt

VSync hoặc target FPS giới hạn có thể khiến cả hai pipeline đều đứng ở 60 FPS dù công việc cần 5 ms và 10 ms. Khi đó **FPS không cho biết headroom**, nhưng GPU/CPU timings vẫn có ích nếu thu được.

Để đo raw throughput:

- Thiết lập cap/VSync phù hợp hoặc tắt khi được phép trên thiết bị; **ghi lại cấu hình**.
- Tránh test khi máy vừa bật ứng dụng khác nặng hoặc GPU đang dùng cho màn hình ngoài đặc biệt.
- Trên mobile, xác định **thermal state, battery/charging, power mode**, tránh đo lúc throttling quá mức.
- Kiểm tra thiết bị có hỗ trợ GPU frame timing trước khi dùng con số. Không coi 0 ms là thành công.

**Nếu không thể tắt VSync/cap do platform**, hãy đo thêm **GPU frame time, CPU frame time, frame pacing/idle markers** và báo giới hạn thay vì so FPS ở trần.

## 8. CPU, GPU và frame time liên quan nhau thế nào?

Một frame render có các công việc nối tiếp và **chồng lấn**:

- **Main Thread CPU:** xử lý logic, culling setup, render pipeline scheduling và nhiều script/game system tùy engine.
- **Render Thread CPU:** chuẩn bị/gửi lệnh đến Graphics API/driver; công việc có thể chạy song song hoặc pipeline với main.
- **GPU:** chạy shader vertex/fragment/compute, rasterization, bandwidth, resolves, post.
- **Present/Sync:** chờ VSync, đồng bộ, swapchain và queueing.

```mermaid
flowchart LR
    A["CPU Main: frame N"] --> B["Render Thread: submit N"]
    B --> C["GPU executes frame N"]
    A --> D["CPU Main: frame N+1"]
    C --> E["Present N / queue"]
    D --> F["Render Thread: submit N+1"]
```

### Không cộng naïve CPU Main + Render Thread + GPU

Sai:

\[
FrameTime = MainThread + RenderThread + GPU
\]

vì các giai đoạn thường **được pipeline/chồng lấn theo thời gian**; còn có đồng bộ và giới hạn hàng đợi. Trong trạng thái ổn định, throughput có thể bị chi phối bởi **nút thắt cổ chai** trên đường critical path, thường gần với tầng chậm nhất cộng overhead/synchronization tương ứng — chứ không bằng tổng giản đơn.

Ví dụ minh họa:

- Main Thread: 4,2 ms.
- Render Thread: 3,7 ms.
- GPU: 11,6 ms.
- Frame time p50 quan sát: 12,4 ms.

**Không suy 4,2+3,7+11,6 = 19,5 ms/frame**. Thời gian GPU dài hơn nhiều nên **GPU-bound** là một giả thuyết hợp lý, nhưng vẫn cần xem timeline, waits và queue behavior để xác nhận.

### Phân biệt các chỉ số

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| CPU Main Thread time | ms | Thời gian hoạt động/đợi tùy profiler view trên main |
| CPU Render Thread time | ms | Công việc render submission/waits trên render thread |
| GPU Frame Time | ms | Khoảng thực thi GPU được đo cho frame theo công cụ |
| Total Frame Time | ms | Nhịp khung hình đến người dùng, gồm sync/pacing |
| FPS | frames/s | `1000 / frameTime(ms)` nếu dùng frame time đại diện |
| p50/p95/p99 | ms | Phân vị của phân phối frame times |
| Draw Calls/Batches | count/frame | Số lần gửi draw theo cách công cụ đếm |
| SetPass Calls | count/frame | Thay đổi trạng thái shader/pass và render state |
| Triangles/Vertices | count/frame | Geometry workload, không thay metric thời gian |
| GC Allocated | bytes/frame | Phân bổ bộ nhớ managed, dễ gây spike |
| Overdraw/Bandwidth | tùy công cụ | GPU fragment/memory pressure |

Một game ở **60 Hz** có ngân sách khoảng:

\[
Budget_{60} = \frac{1000}{60} \approx 16{,}67 \text{ ms/frame}
\]

Ở **90 Hz**:

\[
Budget_{90} = \frac{1000}{90} \approx 11{,}11 \text{ ms/frame}
\]

Giữ **p95/p99** trong ngân sách quan trọng cho độ mượt, không chỉ mean/FPS.

## 9. Công cụ nào trả lời câu hỏi nào?

| Công cụ | Dùng để xem | Giới hạn |
| --- | --- | --- |
| **Unity Profiler — CPU Usage Timeline** | Main/Render Thread, scripts, rendering markers, waits | Development/attach profiling có overhead |
| **Unity Profiler — GPU Usage** | GPU timings/các marker GPU nếu platform hỗ trợ | Không hỗ trợ đồng nhất mọi Graphics API/thiết bị |
| **Frame Debugger** | Các render events, draw calls, pass/shader/material state | Chủ yếu **cấu trúc** frame; debugging ảnh hưởng thời gian |
| **Profile Analyzer** | So nhiều frame captures, median/mean/markers | Cần dữ liệu đủ và đặt capture đúng |
| **Rendering Debugger/URP Debug Views** | Render passes, material/lighting debug, renderer options | Có thể thay GPU workload khi bật debug views |
| **Unity Frame Timing Manager** | CPU/GPU timing tùy platform và cấu hình | Có thể không hỗ trợ, trả thiếu/0, có latency |
| **Graphics API tools** | RenderDoc/PIX/Xcode GPU Frame Capture/Android GPU Inspector... | Phụ thuộc GPU/API, thường dành phân tích sâu |
| **OS perf/thermal tools** | Thermal throttling, CPU/GPU clocks, power | Không thay được Unity pass timings |
| **Unity Memory Profiler/Profiler Memory** | Allocations, peak memory, texture/buffer residency | Không tự chứng minh frame bottleneck |
| **Build Report** | Asset/shader/bundle/build sizes | Không phải CPU/GPU frame metric |

**Không chụp Frame Debugger khi đang ghi số GPU frame time để báo benchmark chính thức**, vì chế độ debug/attach có thể đổi hoạt động pipeline. Dùng nó để xác nhận **đường đi render**, sau đó đóng debug view và chạy riêng phép đo.

### Hướng dẫn đọc Unity Profiler CPU Timeline

1. Chọn đúng Player instance và build đang đo.
2. Xem `Main Thread`, `Render Thread` và render markers của mỗi pipeline.
3. Đặt marker/thu nhiều frame, không chọn một frame may mắn.
4. Nếu main có `Gfx.WaitForPresentOnGfxThread` hoặc marker wait tương tự, **không mặc định CPU render quá chậm** — nó có thể chờ GPU/VSync.
5. Đọc các markers culling, setup passes, SRP Batcher, render loops theo phiên bản, tránh đoán từ tên một marker cũ.
6. Chuyển sang GPU timeline/profile để xác nhận công việc GPU tương ứng nếu có thể.
7. Tách ảnh hưởng scripts, AI, physics và networking khỏi tác dụng render nếu scene production chứa chúng.

## 10. Thiết kế thí nghiệm ABBA và warm-up

Một phép đo duy nhất **URP trước, custom SRP sau** có thể bị sai bởi shader cache nóng lên hoặc thiết bị tăng nhiệt. Dùng nhiều lượt có kiểm soát.

### Một vòng đề xuất

```text
1. Xác nhận build + scene + quality + device conditions.
2. Run A = URP, warm-up 300 frames.
3. Measure URP 900 frames.
4. Run B = Custom SRP, warm-up 300 frames.
5. Measure SRP 900 frames.
6. Run B lần nữa sau reset/điều kiện tương đương.
7. Run A lần nữa sau reset/điều kiện tương đương.
8. Lặp lại ABBA ở các đợt khác, xen kẽ thứ tự khi cần.
9. Tổng hợp theo run rồi xem phân phối per-frame, không chép lẫn frame IDs.
```

**300 warm-up và 900 measured frames là gợi ý cho bài lab**, không phải chuẩn chung. Nếu có streaming, Shader Variant warm-up, dynamic resolution, bursty effects hoặc thermal drift dài hơn, cần thay thiết kế và ghi chính xác.

### Vì sao ABBA?

Với thứ tự A–B–B–A, ảnh hưởng thời gian/chuyển trạng thái (nếu thay đổi đều và có điều kiện thích hợp) có thể bớt lệch khi so các run trung tâm. Nhưng **ABBA không tự sửa thermal throttling, cache state hay dữ liệu thiếu**. Trên mobile, cân bằng **thứ tự run + thời gian nghỉ + đo nhiệt độ/clock + lặp trên nhiều device**.

### Chống cherry-pick

- Định nghĩa metric và số lượt **trước khi xem kết quả**.
- Không xóa frames chậm vì “có vẻ khác thường” nếu không có nguyên nhân được ghi.
- Nếu build đang tải Addressables/shader compilation, phân loại rõ **cold-start scenario** và **steady-state scenario**, không trộn.
- Không lấy URP frame “đẹp nhất” so custom frame “xấu nhất”.
- Nếu một run bị OS call/notification ảnh hưởng, ghi exclusion rule và lý do, chạy bù trong giới hạn hợp lệ.
- Tách **Editor Play Mode profiling** và **Player measurements** thành hai bảng.
- Giữ output cả số liệu thô và kết luận có thể tái lập.

## 11. C# lab A — Phát lại camera path cố định giữa các pipeline

Để hai pipeline xử lý gần cùng góc nhìn, tránh kéo camera bằng chuột rồi cố nhớ vị trí. Dùng một đường chuyển động camera **theo chỉ số frame**; mỗi run có cùng chuỗi camera pose nếu bắt đầu từ frame 0 và cùng số frame. Với cảnh static, đây là cách giảm khác biệt bố cục nhìn.

Tạo `BenchmarkCameraReplay.cs` trong project Unity **khi thực hành**:

```csharp
using UnityEngine;

[DisallowMultipleComponent]
[RequireComponent(typeof(Camera))]
public sealed class BenchmarkCameraReplay : MonoBehaviour
{
    [SerializeField] private Transform lookAtTarget;

    [Header("Replay")]
    [SerializeField] private bool replayEnabled = true;

    [SerializeField, Min(1)]
    private int framesPerLoop = 600;

    [SerializeField, Min(0.1f)]
    private float radius = 12f;

    [SerializeField, Min(0.1f)]
    private float cameraHeight = 5f;

    [SerializeField]
    private float startAngleDegrees = 0f;

    private int _frameIndex;

    private void OnEnable()
    {
        _frameIndex = 0;
    }

    private void LateUpdate()
    {
        if (!replayEnabled || lookAtTarget == null)
            return;

        float t = (_frameIndex % framesPerLoop) /
            (float)framesPerLoop;

        float radians =
            (startAngleDegrees + t * 360f) *
            Mathf.Deg2Rad;

        Vector3 center = lookAtTarget.position;

        Vector3 position =
            center + new Vector3(
                Mathf.Cos(radians) * radius,
                cameraHeight,
                Mathf.Sin(radians) * radius);

        Vector3 forward = center - position;

        transform.SetPositionAndRotation(
            position,
            Quaternion.LookRotation(
                forward.normalized, Vector3.up));

        _frameIndex++;
    }
}
```

### Cách gắn và chạy

1. Tạo GameObject `CameraBench` có Camera và script.
2. Tạo một Transform `BenchmarkCenter` cố định, gán vào `lookAtTarget`.
3. Đặt `radius`, `cameraHeight`, `startAngleDegrees` và `framesPerLoop` giống ở URP/SRP.
4. **Không có** Cinemachine/animation script khác cùng sửa Transform trong khi benchmark.
5. Với bài test static camera, tắt `replayEnabled` và đặt transform camera cố định.
6. Với replay, chạy các run với cùng số warm-up và sampling frames; lưu metadata.
7. Nếu scene có nhân vật/particle ngẫu nhiên, khóa thêm seed/animation state hoặc báo đây là biến thể không hoàn toàn deterministic.
8. Nếu muốn so **thời gian thực** trên hai pipeline khác FPS, phát lại theo timecode/timeline đã biết thay vì frame-index, nhưng phải thiết kế sampling/so pose theo cách khác. Không giả định hai phương pháp tương đương.

### Giới hạn cần hiểu

- Frame-index replay khiến mỗi **frame render** nhìn cùng góc tương ứng, nhưng **tốc độ quay theo giây thực** khác nhau nếu FPS khác nhau.
- Camera di chuyển một bước mỗi `LateUpdate`; nếu URP/SRP có frame pacing khác, cùng chuỗi camera vẫn có GPU cache/history khác.
- Camera look-at target phải cố định. Nếu nó di chuyển theo gameplay script, path không còn giống tuyệt đối.
- Với TAA, history buffer cần warm-up và định nghĩa jitter; khác biệt history có thể ảnh hưởng hình ảnh/GPU.
- Script chỉ điều khiển camera, **không đo CPU/GPU**. Phải kết hợp Profiler/FrameTimingManager và device capture.
- Một vật thể di chuyển với `Time.deltaTime` có thể đứng ở vị trí khác ở cùng frame index khi FPS khác nhau; dùng scene static cho baseline hoặc replay simulation đã ghi.

## 12. C# lab B — Thu frame timing hỗ trợ bằng FrameTimingManager

`FrameTimingManager` có thể cung cấp `cpuFrameTime`, `cpuMainThreadFrameTime`, `cpuRenderThreadFrameTime` và `gpuFrameTime` qua các `FrameTiming` gần nhất trên **những nền tảng/đường runtime có hỗ trợ**. Đây là công cụ **bổ trợ** cho Unity Profiler và GPU profiler, không phải phương pháp luôn có per-pass metrics.

Mục đích script: thu một số mẫu sau warm-up, tính **median/p95 theo nearest-rank**, thông báo `N/A` nếu dữ liệu không hợp lệ. Không gán **GPU time = 0** khi API không trả về mẫu.

Tạo `PipelineFrameTimingProbe.cs`:

```csharp
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

public sealed class PipelineFrameTimingProbe : MonoBehaviour
{
    [SerializeField] private string runId = "URP-A1";

    [SerializeField, Min(1)]
    private int warmupFrames = 300;

    [SerializeField, Min(1)]
    private int measuredFrames = 900;

    private readonly FrameTiming[] _latest =
        new FrameTiming[1];

    private readonly List<double> _cpu =
        new List<double>();

    private readonly List<double> _main =
        new List<double>();

    private readonly List<double> _render =
        new List<double>();

    private readonly List<double> _gpu =
        new List<double>();

    private int _frames;
    private int _captured;
    private bool _reported;

    private void Update()
    {
        // Phải gọi liên tục qua các frame; dữ liệu
        // trả về có thể thuộc frame đã hoàn tất trước đó.
        FrameTimingManager.CaptureFrameTimings();

        _frames++;

        if (_frames <= warmupFrames || _reported)
            return;

        uint count = FrameTimingManager.GetLatestTimings(
            1, _latest);

        // Không có mẫu != GPU/CPU time bằng 0.
        if (count == 0)
            return;

        FrameTiming frame = _latest[0];

        AddIfValid(_cpu, frame.cpuFrameTime);
        AddIfValid(
            _main, frame.cpuMainThreadFrameTime);
        AddIfValid(
            _render, frame.cpuRenderThreadFrameTime);
        AddIfValid(_gpu, frame.gpuFrameTime);

        _captured++;

        if (_captured >= measuredFrames)
        {
            _reported = true;
            Report();
        }
    }

    private static void AddIfValid(
        List<double> data, double milliseconds)
    {
        if (milliseconds > 0.0 &&
            !double.IsNaN(milliseconds) &&
            !double.IsInfinity(milliseconds))
        {
            data.Add(milliseconds);
        }
    }

    private void Report()
    {
        var output = new StringBuilder();

        output.Append("[PIPELINE-BENCH] Run=");
        output.Append(runId);

        output.Append(" Platform=");
        output.Append(Application.platform);

        output.Append(" Resolution=");
        output.Append(Screen.width);
        output.Append("x");
        output.Append(Screen.height);

        output.Append(" CaptureFrames=");
        output.Append(_captured);

        AppendStats(output, "CPUFrame", _cpu);
        AppendStats(output, "MainThread", _main);
        AppendStats(output, "RenderThread", _render);
        AppendStats(output, "GPUFrame", _gpu);

        Debug.Log(output.ToString(), this);
    }

    private static void AppendStats(
        StringBuilder text,
        string label,
        List<double> values)
    {
        text.Append(" ");
        text.Append(label);

        if (values.Count == 0)
        {
            text.Append("=N/A");
            return;
        }

        double[] sorted = values.ToArray();
        Array.Sort(sorted);

        text.Append(" N=");
        text.Append(sorted.Length);

        text.Append(" p50ms=");
        text.Append(
            PercentileNearestRank(sorted, 0.50)
                .ToString("F3"));

        text.Append(" p95ms=");
        text.Append(
            PercentileNearestRank(sorted, 0.95)
                .ToString("F3"));
    }

    private static double PercentileNearestRank(
        double[] sorted, double quantile)
    {
        int rank = (int)Math.Ceiling(
            quantile * sorted.Length);

        int index = Math.Max(
            0, Math.Min(sorted.Length - 1, rank - 1));

        return sorted[index];
    }
}
```

### Cách chạy và đọc kết quả

1. Gắn `PipelineFrameTimingProbe` vào một GameObject luôn tồn tại trong benchmark scene.
2. Đổi `runId` theo pipeline và thứ tự: `URP-A1`, `SRP-B1`, `SRP-B2`, `URP-A2`.
3. Đặt số warm-up, measured frames giống nhau, dùng cùng camera replay.
4. Bật những **Frame Timing Stats/Player settings** cần thiết trên nền tảng/version thực nếu có.
5. Build và chạy trên target; kiểm tra kết quả `CPUFrame`, `MainThread`, `RenderThread`, `GPUFrame`.
6. Nếu `GPUFrame=N/A` hoặc một loại không có mẫu, **không suy GPU nhanh**; chuyển sang GPU Profiler/platform GPU tool.
7. Ghi thiết bị, build ID, quality/render scale và model GPU cùng kết quả.
8. Lấy **Unity Profiler capture** cho run tương ứng để xem markers/pass costs, không chỉ tin output script.

### Giới hạn quan trọng của code

- **Có thể không có hỗ trợ** cho mọi trường trên mọi platform; các trường 0/invalid được loại và được báo `N/A`.
- `FrameTimingManager` có thể trả thông tin từ frame trước; script không gắn một **frame ID duy nhất**, nên không được dùng để khẳng định mỗi dòng tương ứng chính xác một camera pose ở frame hiện tại.
- Một số implementation có thể trả cùng mẫu gần nhất qua nhiều lượt poll; để lấy số liệu phân phối có kiểm chứng, cần đối chiếu với Unity Profiler/Frame Timing support và thiết kế sampler phù hợp cho runtime đó.
- Script **không thu per-pass GPU timings**. Để biết shadow/opaque/transparents/post nào nặng, dùng GPU Profiling hoặc markers trong SRP.
- `cpuFrameTime`, `cpuMainThreadFrameTime`, `cpuRenderThreadFrameTime` không phải một tổng cần cộng. Cách tính của platform và khả năng ghi markers có thể khác.
- Khi `GetLatestTimings` luôn trả 0, script sẽ **không đủ mẫu để in SUMMARY**; cần dừng thí nghiệm và báo không có dữ liệu thay vì tự đánh PASS.
- Ghi log có overhead; chỉ in summary sau khi đủ mẫu. Nếu benchmark đòi dữ liệu thô, dùng Profiler captures/file export với quy trình riêng và ghi rủi ro overhead.
- Khi cần p99/percentiles chính thức, dùng bộ samples có thể trích xuất đầy đủ và kiểm tra missing/duplicate data.
- Đo Frame Timing ở **Release-like Player** có thể không đầy đủ như Development/Profiler Player; tách phép đo “ít overhead” khỏi “profiling chi tiết”.

**Không coi đoạn code này là benchmark framework hoàn chỉnh**. Nó giúp nhìn thấy ý nghĩa của dữ liệu, đồng thời buộc báo rõ khi GPU timing không khả dụng.

## 13. Gắn marker vào custom SRP để đo pass thật

Một custom SRP nên tự đặt tên các giai đoạn. Khi chỉ có marker chung `RenderPipeline.Render`, bạn không biết CPU/GPU tăng do culling, opaque, transparents hay copy texture.

Trong đường dựng hình dùng `ScriptableRenderContext`, có thể dùng `CommandBuffer.BeginSample`/`EndSample` để đánh dấu đoạn lệnh. **Ví dụ dưới đây là đoạn nằm bên trong một render method đã có culling results, drawing/filtering settings**; không phải pipeline hoàn chỉnh có thể copy trực tiếp:

```csharp
// Pseudocode C# minh họa bên trong custom SRP.
// Giả sử context và các biến drawing/filtering
// đã được thiết lập đúng cho camera hiện tại.

CommandBuffer cmd =
    CommandBufferPool.Get("Benchmark.Opaque");

// Mark bắt đầu khối GPU/Render commands.
cmd.BeginSample("Experimental.Opaque");
context.ExecuteCommandBuffer(cmd);
cmd.Clear();

// Render opaque draw calls.
context.DrawRenderers(
    cullingResults,
    ref drawingSettings,
    ref filteringSettings);

// Mark kết thúc sau draws.
cmd.EndSample("Experimental.Opaque");
context.ExecuteCommandBuffer(cmd);
CommandBufferPool.Release(cmd);
```

Với pipeline hiện đại dùng **RenderGraph**, quy trình marker là API/pass builder khác; cần dùng profiling support phù hợp **phiên bản Unity/Core RP**. Không trộn snippet legacy `DrawRenderers` với RenderGraph execution như thể API và lifecycle tương đương.

### Quy tắc instrument

1. Đặt tên có namespace, ví dụ `Experimental.Cull`, `Experimental.Opaque`, `Experimental.Transparent`, `Experimental.Shadow`, `Experimental.Post`.
2. Đánh dấu trên **đúng đường gửi lệnh**; đặt marker quanh code C# nhưng không bao quanh việc GPU thực thi thì đó chỉ là CPU scope.
3. Đảm bảo `BeginSample/EndSample` có cặp cân bằng khi có exception/early return.
4. Không tạo command buffer mới mỗi object; dùng pool và tránh log mỗi draw.
5. Khi so với URP, map các marker có **chức năng tương đương**; không so `Experimental.Opaque` với **toàn bộ** `URP.Renderer`.
6. Kiểm tra marker hiển thị trên GPU module nếu platform hỗ trợ; nếu không, báo **chỉ có CPU hoặc command timeline**.
7. Frame Debugger chỉ giúp xác định pass order/targets, **không tự chứng minh thời gian pass**.
8. Có thể bật/tắt instrumentation nếu overhead đáng kể; chạy cùng một policy khi so raw performance.

### Nhận định phải thận trọng

Một marker `Experimental.Opaque = 2 ms` không có nghĩa hai pipeline có cùng output; cần xác nhận draw count, shader pass và render targets. Một marker CPU ngắn cũng không bảo đảm GPU short nếu lệnh chỉ được submit bất đồng bộ.

## 14. SRP Batcher, GPU Instancing và số draw calls

**SRP Batcher** được thiết kế để giảm overhead CPU khi dựng nhiều object có shader layout phù hợp; các cơ chế batching/instancing khác còn tùy Unity/pipeline/shader, render path và platform. Với custom SRP, bạn có thể **vô tình bỏ qua cách vẽ phù hợp**, khiến nó chậm hơn URP dù code C# ngắn hơn.

### Ba khái niệm dễ nhầm

| Khái niệm | Tác dụng chính | Không có nghĩa |
| --- | --- | --- |
| **SRP Batcher** | Tối ưu CPU setup/draw state khi shader/material tương thích | Mọi object nhập thành một draw call |
| **GPU Instancing** | Draw nhiều instances cùng mesh/material với dữ liệu per-instance | Tự áp dụng cho mọi shader/object |
| **Static/Dynamic Batching** | Các cơ chế gom draws theo điều kiện | Luôn nhanh hơn trên mọi GPU/scene |

Số `Draw Calls` và `SetPass Calls` hữu ích nhưng không phải câu trả lời cuối. Một custom SRP có **draw calls ít hơn** nhưng GPU chậm hơn nếu tăng overdraw, dùng shader đắt hơn hoặc render target nặng hơn.

### Checklist kiểm tra SRP Batcher

- Shader có constant buffer layout phù hợp và pass hoạt động với SRP Batcher.
- Mỗi material không dùng các property paths phá compatibility theo pipeline/version.
- Cấu hình `GraphicsSettings.useScriptableRenderPipelineBatching` và URP settings (nếu dùng) tương ứng, nhưng kiểm tra đúng API/tên trong Unity đang chạy.
- Render method dùng DrawingSettings/PerObjectData hợp lý.
- Không thay material properties per renderer theo cách vô tình tăng state changes nếu có thể thiết kế khác.
- Kiểm tra **SRP Batcher diagnostics** hoặc frame debugger/profiler markers theo version, không đoán từ việc gọi `DrawRenderers`.
- So với GPU instancing của URP trong trường hợp lặp nhiều mesh, dùng **cùng vật thể và shader**.

### Ví dụ tình huống

URP: **420 draws**, **70 SetPass**; custom SRP: **500 draws**, **130 SetPass**. Nếu main thread custom vẫn nhanh hơn, đó không nhất thiết vô lý: workflow khác có thể giảm chi phí ngoài draw setup. Ngược lại, tăng SetPass có thể là dấu hiệu để xem material/shader grouping và render sorting.

**Không chỉ tối ưu draw count rồi kết luận CPU/GPU tốt hơn.** Luôn đo main/render/GPU time sau mỗi thay đổi.

## 15. GPU chậm vì lý do gì khi CPU custom nhanh?

Các tác nhân phổ biến:

### Pixel/fragment cost và overdraw

- Transparent quads chồng lên nhau làm nhiều pixels bị shade/blend.
- Depth prepass/culling không tương đương khiến GPU shade những pixel không cần thiết.
- Shader có số texture samples/phép tính cao hơn.
- Color grading/bloom/TAA hoặc multisampling resolve không cùng cấu hình.

### Bandwidth và render targets

- Render target format lớn hơn (ví dụ HDR 16-bit floats thay cho LDR 8-bit).
- Số lần clear/copy/resolve tốn bandwidth.
- Render scale hoặc MSAA cao hơn.
- Extra depth/stencil texture, intermediate textures do custom pipeline tạo.
- Memory bandwidth hạn chế trên mobile tile-based GPU.

### Draw/vertex/geometry work

- Culling/LOD sai dẫn đến nhiều mesh không nhìn thấy vẫn được vẽ.
- Shadow casters được render nhiều lần cho cascades/lights.
- Nhiều skinned meshes hoặc GPU skinning paths khác nhau.
- Không tận dụng instancing phù hợp và quá nhiều state changes.

### Synchronization và resource lifetime

- Đọc lại GPU→CPU, `ReadPixels` hoặc sync points làm stall.
- Không reuse render targets/buffers gây allocation/upload.
- Copying textures mỗi camera/frame mà không cần.
- Command buffer ordering hoặc barriers ngoài yêu cầu.
- Chuyển render textures/shaders liên tục.

### Điều tra theo giả thuyết

| GPU triệu chứng | Thử nghiệm kiểm chứng |
| --- | --- |
| Fill-rate/overdraw cao | Giảm transparent layers/cùng scene và so GPU timing |
| Shadow pass tốn | Tắt shadows ở **cả hai** pipeline trong P0, bật parity trong P1 |
| Cost tăng theo resolution | Sweep 720p/1080p/1440p cùng settings |
| Cost tăng theo object count | Sweep 100/500/1000 opaque instances |
| Cost tăng theo pass count | Frame Debugger + GPU markers / render target inspection |
| Cost chỉ cao trên mobile | GPU bandwidth/thermal/tiler/driver profile |
| GPU không có số liệu | Dùng GPU tool phù hợp; không tự gán 0 |

**Không suy ra GPU-bound chỉ từ việc “CPU main rất thấp”**. Cần xem GPU evidence, sync markers và frame pacing.

## 16. Đọc bảng kết quả giả định: URP và custom SRP

Giả sử cả hai đã vượt qua **P0 visual/content parity**, cùng cảnh và thiết bị Windows x64, cùng resolution, VSync/timing conditions, đủ run để có các số liệu minh họa sau. Đây là **bảng giả định**, không phải kết quả đo thực.

| Metric | URP (A) | Custom SRP (B) | So sánh |
| --- | ---: | ---: | --- |
| CPU Main Thread (ms, trung bình) | 6,0 | 4,2 | Custom giảm |
| CPU Render Thread (ms, trung bình) | 4,6 | 3,7 | Custom giảm |
| GPU Frame (ms, trung bình hợp lệ) | 8,4 | 11,6 | Custom tăng |
| Frame time p50 (ms) | 9,2 | 12,4 | Custom xấu hơn |
| Frame time p95 (ms) | 13,5 | 18,0 | Custom xấu hơn |
| Frame time p99 (ms) | 17,4 | 23,5 | Custom xấu hơn |
| Draw Calls/frame (đại diện) | 420 | 500 | Custom nhiều hơn |
| SetPass Calls/frame (đại diện) | 70 | 130 | Custom nhiều hơn |
| Cảnh/thiết bị/quality | Giống | Giống | Đã khóa |

### CPU Main Thread giảm bao nhiêu?

\[
\Delta CPU_{main} =
\frac{6{,}0-4{,}2}{6{,}0}\times100\%
=30\%
\]

### CPU Render Thread giảm bao nhiêu?

\[
\Delta CPU_{render} =
\frac{4{,}6-3{,}7}{4{,}6}\times100\%
\approx19{,}57\%
\]

### GPU tăng bao nhiêu?

\[
\Delta GPU =
\frac{11{,}6-8{,}4}{8{,}4}\times100\%
\approx38{,}10\%
\]

### p50 Frame Time thay đổi ra sao?

\[
12{,}4-9{,}2=3{,}2\text{ ms}
\]

\[
\frac{3{,}2}{9{,}2}\times100\%
\approx34{,}78\%
\]

Custom SRP chậm hơn **3,2 ms ở p50**, tức p50 frame time **tăng 34,78%** trong dữ liệu giả định.

### FPS tương ứng của **p50 frame time**

\[
FPS_{URP,p50} = \frac{1000}{9{,}2}
\approx108{,}70
\]

\[
FPS_{Custom,p50} = \frac{1000}{12{,}4}
\approx80{,}65
\]

Đây là **đảo nghịch của p50 frame time**, không phải FPS trung bình theo thời gian. Đừng ghi “average FPS” từ công thức này nếu không có phân tích trung bình tương ứng.

### Kết luận đúng của bảng

**Custom SRP giảm chi phí CPU, nhưng GPU tăng nên frame time và tail latency xấu hơn**. Không thể tuyên bố custom pipeline tốt hơn URP chỉ vì main thread giảm 30%.

Trong thí nghiệm này, ưu tiên điều tra:

1. Shader và render target parity có thật sự tương đương?
2. Custom có tăng overdraw/transparent cost?
3. Có thêm copy/resolve/depth passes?
4. Culling, LOD, SetPass/Draw Calls tăng vì đâu?
5. GPU Profiler chỉ ra pass nào tốn thêm 3,2 ms hay không?
6. Có throttling, sync hoặc khởi tạo shader còn sót trong mẫu?

**Không cộng 6,0+4,6+8,4 hoặc 4,2+3,7+11,6 rồi giải thích frame time**.

## 17. p50, p95, p99 và ngân sách frame

Khi game chạy có nhiều vật thể hoặc tải tài nguyên, **p95/p99** thường quan trọng hơn p50 cho cảm giác giật.

### Nearest-rank percentile

Với `N` frame times đã sắp tăng dần, phân vị `p` theo nearest-rank:

\[
r=\lceil p\times N\rceil
\]

Giá trị ở vị trí `r` trong danh sách đã sắp là phân vị theo phương pháp này.

Ví dụ `N=200` frames:

\[
r_{95} = \lceil0{,}95\times200\rceil=190
\]

\[
r_{99} = \lceil0{,}99\times200\rceil=198
\]

**Không có một quy ước percentile duy nhất**: một số công cụ sử dụng nội suy, nearest rank hoặc cách gom markers khác. Khi so các bảng từ các nguồn, ghi rõ phương pháp.

### So với ngân sách mục tiêu

Với bảng ví dụ:

| Target | Budget | URP p95 = 13,5 ms | Custom p95 = 18,0 ms |
| --- | ---: | --- | --- |
| 60 FPS | 16,67 ms | Trong budget ở p95 | Vượt budget ở p95 |
| 90 FPS | 11,11 ms | Vượt budget ở p95 | Vượt budget ở p95 |
| 120 FPS | 8,33 ms | Vượt budget ở p95 | Vượt budget ở p95 |

Ngay cả khi URP p95 đáp ứng 60 FPS, **URP p99 = 17,4 ms** vẫn vượt 16,67 ms; vẫn có những frames chậm cần điều tra.

### Cẩn trọng khi báo p95

- Nếu chỉ có 20 frames, p95 gần với frame chậm nhất; rất nhiễu.
- Nếu một run có 900 frame nhưng 30% là loading, kết luận steady-state có thể không đúng.
- Nếu timestamp bị VSync cap, p95 có thể phản ánh frame pacing/sync thay vì chỉ GPU cost.
- Nếu nhiều frame bị mất do Profiler detach, đừng âm thầm thay mẫu số.
- Nếu test mobile đang throttling mạnh ở nửa sau, báo run phase/thermal, không gộp mà quên hiện tượng drift.
- Khi có các runs ABBA, báo phân phối per-run và per-frame; tránh lấy hàng triệu frames cùng một scene như bằng chứng độc lập về nhiều thiết bị.

## 18. Phân tích scaling: tìm đúng nút thắt

Một benchmark chỉ ở một cấu hình có thể gây hiểu nhầm. Thử tăng một biến mỗi lần.

### Sweep độ phân giải — kiểm tra pixel cost

Đo `1280×720`, `1920×1080` và `2560×1440`, giữ scene/camera/quality tương đương. Số pixel:

\[
1280\times720=921\,600
\]

\[
1920\times1080=2\,073\,600
\]

\[
2560\times1440=3\,686\,400
\]

So 1080p với 720p:

\[
\frac{2\,073\,600}{921\,600}=2{,}25
\]

Số pixel tăng **2,25 lần**, nhưng **GPU time không bắt buộc tăng 2,25 lần**, vì còn geometry, shadows, fixed setup, fill-rate, cache và memory bandwidth.

### Sweep số object — kiểm tra CPU draw submission/culling

Ví dụ: cùng meshes/materials nhưng tăng số objects từ **100 → 500 → 1.000**. Quan sát:

- `Cull`/`DrawRenderers` CPU markers.
- Main/Render Thread time.
- Draw Calls, SetPass, instancing/batching.
- GPU vertex/fragment pressure.
- Whether culling actually removes offscreen objects.

Nếu CPU tăng nhanh theo số object dù GPU ổn, có thể **CPU-bound** do sorting, culling hoặc draw submission. Nếu CPU gần như không tăng nhưng GPU tăng theo overdraw, ưu tiên GPU.

### Sweep tính năng — kiểm tra chi phí từng pass

Tạo những biến thể có kiểm soát:

1. Base unlit.
2. Base + transparent materials.
3. Base + same lighting.
4. Base + matched shadows.
5. Base + matched postprocess/AA.
6. Base + secondary camera/UI nếu có.

Chỉ so feature cost **khi hai pipeline thực hiện cùng tác dụng**. Không thể so “shadow của URP” với “không có shadow của custom”.

### Diễn giải khác biệt trên thiết bị

Một custom SRP có thể nhanh trên desktop dGPU nhưng chậm trên mobile tile-based GPU vì intermediate render targets và resolves tốn bandwidth. Khi đánh giá sản phẩm, phải **phân nhóm theo thiết bị mục tiêu**; không lấy kết quả PC làm kết luận cho Android/iOS.

## 19. Các sai lầm làm hỏng phép so sánh

| Sai lầm | Vì sao kết luận không đáng tin | Cách sửa |
| --- | --- | --- |
| URP bật shadow, custom không | Không cùng hình ảnh/việc làm | Tách P0 và P1 |
| Shader URP Lit bị mất trong SRP | Một pipeline không render đúng object | Shared compatible shader/feature parity |
| URP dùng render scale 0,75, custom 1,0 | GPU pixel workload khác | Khóa internal resolution |
| Một bản bật 4x MSAA, một bản tắt | Bandwidth/resolve khác | Cùng AA setting |
| Editor Play Mode so với standalone Player | Profiler/Editor overhead khác | Dùng cùng Player/target |
| Mỗi bản dùng camera pose khác | Culling/overdraw khác | Static camera hoặc replay |
| Chỉ dùng Stats FPS ở trần VSync | Không thấy headroom | Thu frame times và GPU timing |
| Dùng một frame trong GPU Profiler | Không đại diện biến động | Nhiều runs và percentiles |
| Lấy 0 GPU time là 0 chi phí | GPU metric không hỗ trợ | Báo N/A và dùng tool khác |
| Đếm draw calls bằng các nguồn khác nhau | Định nghĩa metrics khác | Cùng công cụ/cùng mode |
| Bật Frame Debugger khi đo throughput | Instrumentation thay hành vi | Debug riêng, measure riêng |
| Cùng device nhưng nhiệt khác | Throttling làm run sau chậm | ABBA, nghỉ và log thermals |
| Không chờ shader/cache warm-up | Đo compile/streaming ngẫu nhiên | Tách cold/warm cases |
| Không đo p95/p99 | Không thấy stutters | Báo percentiles |
| Chỉ so main thread, bỏ GPU | Có thể kết luận trái trải nghiệm | Đo CPU + GPU + frame |
| Cộng CPU main/render/GPU thành frame | Các giai đoạn pipeline chồng lấn | Đọc timeline/critical path |
| Thay cả build settings và pipeline | Không biết biến gây khác | Lock configs và commit |
| Custom SRP bỏ render transparents | Giảm việc một cách không hợp lệ | Content parity checklist |
| Chỉ test trên một PC | Không chứng minh mobile perf | Device matrix |
| Chọn run có FPS đẹp nhất | Selection bias | Predefine run/aggregation protocol |
| Model/gameplay/physics vẫn chạy khác | CPU không chỉ là renderer | Isolate benchmark workloads |
| Compile target/debug flags khác | Scripting/graphics code paths khác | Build parity |
| Bỏ qua SRP Batcher/instancing | Khác CPU overhead lớn | Kiểm tra shader/draw config |

Một thí nghiệm **không hợp lệ** có thể dùng để **phát hiện vấn đề cần sửa**, nhưng không nên được đưa vào bảng quyết định lựa chọn pipeline như evidence performance.

## 20. CI và regression test cho pipeline thử nghiệm

Một pipeline tự viết sẽ thay đổi liên tục. Sau mỗi thay đổi render method/shader/buffer lifecycle, cần biết **CPU/GPU cải thiện hay thoái lui**.

### Pipeline QA tối thiểu

```mermaid
flowchart TD
    A["Commit custom SRP / URP config"] --> B["Compile + Graphics API compatibility"]
    B --> C["Render correctness / screenshot parity"]
    C --> D["Deterministic scene/camera replay"]
    D --> E["Player benchmark, repeated runs"]
    E --> F["CPU Main/Render + GPU + p95"]
    F --> G{"Within agreed regression thresholds?"}
    G -->|"Không"| H["Investigate pass/scene and attach evidence"]
    G -->|"Có"| I["Approve further validation"]
```

### Kiểm tra cần tách theo mục đích

- **Editor unit/validation:** scene references, render asset assignment, shader resources và render target formats.
- **Graphics correctness:** số vật thể được vẽ, shader output, pass order, transparency, shadows/post nếu P1.
- **Performance smoke:** chạy số frame cố định, lưu metric JSON/CSV/Profiler capture.
- **Device validation:** CPU/GPU timings, thermal, frame pacing trên thiết bị thật.
- **Regression triage:** so với baseline cùng device/config/scene, ghi threshold và số mẫu.
- **Release validation:** build artifact cuối, không sửa pipeline asset/shader sau khi QA PASS mà không chạy lại.

### Không đặt ngưỡng quá cứng từ một máy

Ví dụ một ngưỡng `p95 <= 16,67 ms` có nghĩa cho mục tiêu 60 FPS trên một cảnh/thiết bị cụ thể, nhưng **không phù hợp mọi target**, nhất là GPU profiling không khả dụng hoặc các màn 90/120Hz. Có thể dùng ngưỡng tỷ lệ thay đổi trên benchmark device được kiểm soát cùng với điều kiện chất lượng hình ảnh.

**CI cloud runner không phải phép đo GPU sản phẩm nếu nó thiếu GPU/driver/thermal target**, dù Editor build chạy thành công. Cần device farm hoặc máy benchmark cố định phù hợp, quản lý kết quả theo machine ID.

## 21. Ma trận kiểm thử CRP-01 đến CRP-30

Các ca này dành cho một benchmark scene và **hai pipeline assets** được quản lý; có thể cần nhiều build/config riêng nhưng phải giữ nguyên phần còn lại. Mỗi ca có trạng thái `PASS / FAIL / BLOCKED / NOT RUN`, build ID, thiết bị, scene revision, quality/P0/P1 mode và evidence.

| Mã | Kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| **CRP-01** | Ghi Unity/URP/custom SRP versions | Manifest đầy đủ, có source revision |
| **CRP-02** | Chỉ thay Render Pipeline Asset ở hai biến thể | Scene, shaders và settings liên quan được kiểm soát |
| **CRP-03** | Cùng target và Graphics API | Không lẫn Vulkan/D3D/Metal |
| **CRP-04** | Cùng internal resolution/render scale | Pixel workload so được |
| **CRP-05** | Cùng VSync/FPS cap chính sách | Frame metrics không bị cap lệch |
| **CRP-06** | Cùng scene objects, LOD, culling masks | Không thiếu object/mesh |
| **CRP-07** | Shared shader pass P0 hợp lệ cả hai | Không pink/missing renderers |
| **CRP-08** | Matched opaque/transparent sorting | Hình ảnh và render queue đúng |
| **CRP-09** | Matched render targets/AA/color space | Không khác format/MSAA bất ngờ |
| **CRP-10** | Shadow/postprocess parity P1 | Có bằng chứng tương đương hoặc ghi BLOCKED |
| **CRP-11** | Fixed camera pose | Ảnh và culling path như nhau |
| **CRP-12** | BenchmarkCameraReplay trên hai bản | Cùng frame-index camera poses |
| **CRP-13** | Shader/cache warm-up | Warm-up đủ và được ghi rõ |
| **CRP-14** | Chạy ABBA và lặp lại | Không chỉ một run may mắn |
| **CRP-15** | CPU Main Thread capture | Profiler markers và thống kê đầy đủ |
| **CRP-16** | CPU Render Thread capture | Không nhầm waiting với active work |
| **CRP-17** | GPU Frame capture | Metric hợp lệ; nếu unsupported ghi N/A |
| **CRP-18** | p50/p95/p99 Frame Time | Có định nghĩa percentile và sample count |
| **CRP-19** | Draw Calls và SetPass | Cùng nguồn/mode đo; chênh lệch được giải thích |
| **CRP-20** | SRP Batcher/instancing policy | Không so cấu hình batching khác vô tình |
| **CRP-21** | Frame Debugger pass/target inspection | Render contents/clears/resolves đúng |
| **CRP-22** | Custom SRP profiling markers | Pass names và CPU/GPU scopes có kiểm chứng |
| **CRP-23** | Resolution sweep 720p/1080p/1440p | Thấy GPU scaling phù hợp giả thuyết |
| **CRP-24** | Object-count sweep | Có CPU culling/draw scaling evidence |
| **CRP-25** | Transparent overdraw stress | Đo được GPU fragment cost |
| **CRP-26** | Thermal/power/device conditions | Không so run đã throttled với run chưa throttled mà không ghi |
| **CRP-27** | Release-like Player x64 | Không chỉ Editor FPS |
| **CRP-28** | Mobile target nếu sản phẩm hỗ trợ | Có Player data hoặc ghi BLOCKED/NOT RUN |
| **CRP-29** | Feature/regression sanity check | Không kết luận từ việc pipeline bỏ tính năng |
| **CRP-30** | Final comparison report | Nêu CPU/GPU/Frame/time, phạm vi, kết luận, blockers |

### Không ngộ nhận bằng chứng

- Không có GPU profiling support → `CRP-17 = BLOCKED/N/A`, **không PASS**.
- Không có shadow renderer tương đương → `CRP-10 = BLOCKED`, **không tuyên bố P1 parity**.
- Không chạy device target → `CRP-28 = NOT RUN`, không dùng desktop thay thế.
- Không đủ runs hoặc thiếu sample count → `CRP-14/18` chưa đạt.
- Không kiểm tra hình ảnh/pass order → không kết luận “cùng việc render” dù FPS rất cao.
- Một phép đo GPU ở Development Build có thể dùng để chẩn đoán, nhưng khi quyết định release phải xác minh cấu hình **release-like** và giới hạn instrumentation.

## 22. Troubleshooting: CPU giảm nhưng FPS vẫn giảm

| Hiện tượng | Hướng nghi ngờ | Bước xác minh |
| --- | --- | --- |
| Custom Main Thread giảm, GPU tăng | Shader/overdraw/extra passes | GPU Profiler + Frame Debugger |
| GPU tăng theo resolution | Fill-rate, render targets, MSAA | Pixel sweep, format/depth check |
| GPU tăng theo transparent count | Blending/overdraw/sorting | Transparent stress scene |
| CPU Render Thread tăng theo objects | Draw submission, SetPass, batching | Profiler Render Thread + SRP Batcher |
| FPS cả hai đứng ở 60 | VSync/cap | FrameTime/GPUTime và cap config |
| GPU 0 ms mọi frame | Timing unsupported | Dùng GPU tool khác, báo N/A |
| Custom scene đẹp ít hơn URP | Thiếu shadows/post/shader passes | Không hợp lệ P1, sửa parity |
| URP nhanh trong Editor nhưng chậm Player | Build settings/quality/shader variants | So profile và artifact IDs |
| Shader URP pink dưới custom | Pipeline-specific shader | Shared passes/shader implementation |
| Frame Debugger có fewer draws, GPU vẫn tăng | Per-draw work/shader/target cost | GPU pass timings, inspect overdraw |
| Một GPU run tăng dần qua thời gian | Thermal throttling/driver/alloc | Log clocks/thermal và ABBA |
| Spike khi chuyển góc camera | Streaming/occlusion/LOD/shader variant | Trace frame and asset loading |
| p99 cao nhưng p50 tốt | GC, streaming, synchronization, present | CPU Timeline, memory, GPU queue |
| Shadow pass lâu | More casters/cascades/resolution | Parity check shadow settings |
| SRP Batcher không hoạt động | Shader CBUFFER/state compatibility | Shader audit và Profiler |
| Custom nhanh S0, chậm S4 | Feature overhead/gameplay integration | Tách S1/S2/S3 để khoanh vùng |
| Mobile không giống desktop | Tile GPU, bandwidth, thermal, API | Device-target profiling |
| FrameTimingManager trả thiếu | Platform support/FrameTiming Stats | Profiler capture hoặc platform GPU tool |
| Render thread marker đầy waits | Sync/VSync/GPU bottleneck | Timeline và GPU evidence |
| Tăng draw calls sau refactor | Material/variant sorting và instancing | Frame Debugger + compare SetPass |

### Quy trình điều tra có thứ tự

1. Xác nhận **đúng build/scene/config/device**, không lệch GPU API, resolution, quality.
2. Xác nhận **cùng nội dung render**, đúng shader/opaque/transparent/shadows tương đương.
3. Xem **Frame Time p50/p95/p99** để biết vấn đề người chơi thực gặp.
4. Xem **CPU Main/Render Thread timeline và waits**.
5. Xem **GPU time** nếu hỗ trợ; khi thiếu, dùng công cụ platform.
6. So **draw calls/SetPass, pass count, render target formats và shaders**.
7. Tạo sweep resolution/object count/overdraw để cô lập nguyên nhân.
8. Chạy lại ABBA/thiết bị, ghi kết luận điều kiện và uncertainty.
9. Chỉ sau đó đề xuất sửa culling, batching, shader, RT lifetime, post hoặc chuyển pipeline.
10. Nếu có fix, **chạy lại full smoke/perf suite**; không chấp nhận kết quả từ build cũ.

## 23. Bài tập tổng hợp: đưa ra quyết định dựa trên CPU và GPU

### Dữ kiện bài lab

Một đội xây custom SRP cho game 3D và đã dựng scene `PipelineBench_01`. Họ so với URP ở **P0 unlit parity** trên cùng máy Windows, cùng build target, resolution và Graphics API. Cả hai bản đã kiểm tra nội dung render như nhau ở mức P0; chưa có shadow/postprocess parity P1.

Dữ liệu **giả định** đã được thống kê từ nhiều run:

| Metric | URP | Custom SRP |
| --- | ---: | ---: |
| CPU Main mean | 6,0 ms | 4,2 ms |
| CPU Render mean | 4,6 ms | 3,7 ms |
| GPU mean | 8,4 ms | 11,6 ms |
| Frame p50 | 9,2 ms | 12,4 ms |
| Frame p95 | 13,5 ms | 18,0 ms |
| Frame p99 | 17,4 ms | 23,5 ms |
| Draw Calls | 420 | 500 |
| SetPass Calls | 70 | 130 |

Nhóm chuẩn bị game nhắm **60 FPS** trên target chính. Có thêm một cảnh minh họa với 20 transparent quads. Họ sẽ thử P1 khi custom SRP có shadow/post parity tương ứng. Để thực hành tính scaling, nhóm biết 720p có 921.600 pixel, 1080p có 2.073.600 pixel và 1440p có 3.686.400 pixel.

### Câu hỏi

1. Giải thích vì sao P0 và P1 phải được ghi là hai phép thử riêng.
2. Liệt kê ít nhất 10 biến phải khóa để so cùng scene và thiết bị.
3. Chỉ ra năm nguyên nhân khiến scene Unity giống tên nhưng lượng công việc render khác.
4. Vì sao URP Lit shader không thể tự động được dùng đúng trong một SRP tùy chỉnh tối giản?
5. Dùng `BenchmarkCameraReplay` để tạo một camera path có 600 frames/loop; cần kiểm soát thêm điều gì?
6. Dùng `PipelineFrameTimingProbe` thu p50/p95 của hai bản; khi `GPUFrame=N/A` phải làm gì?
7. Tính % cải thiện CPU Main của custom so URP.
8. Tính % cải thiện CPU Render của custom so URP.
9. Tính % tăng GPU time của custom.
10. Tính số ms và % tăng Frame p50 của custom.
11. Tính FPS tương ứng của hai **p50 frame times**, không gọi là average FPS.
12. So p95 và p99 với ngân sách **60 FPS**.
13. Với `N=200` frames và nearest-rank, xác định thứ hạng p95 và p99.
14. Vì sao không được cộng Main + Render + GPU để tìm frame time?
15. Chỉ từ bảng, có thể khẳng định custom **GPU-bound** chắc chắn không? Cần evidence gì?
16. Nếu custom có nhiều draw calls/SetPass hơn, đề xuất một kiểm tra shader/batching.
17. Thiết kế một resolution sweep và giải thích tại sao số pixel tăng 2,25 lần không bắt buộc GPU time tăng 2,25 lần.
18. Thiết kế object-count sweep để phân biệt CPU culling/draw submission với pixel cost.
19. Cần làm gì trước khi tuyên bố custom SRP tốt hơn hoặc tệ hơn URP cho **production**?
20. Chọn 15 ca từ `CRP-01–CRP-30`; ghi điều kiện đầu vào, metric, expected, actual và evidence.

## 24. Đáp án tự đối chiếu

### A. Các đại lượng CPU/GPU

CPU Main giảm:

\[
\frac{6{,}0-4{,}2}{6{,}0}\times100\%
=30\%
\]

CPU Render giảm:

\[
\frac{4{,}6-3{,}7}{4{,}6}\times100\%
\approx19{,}57\%
\]

GPU tăng:

\[
\frac{11{,}6-8{,}4}{8{,}4}\times100\%
\approx38{,}10\%
\]

Kết luận theo metric: **custom tốt hơn về CPU time nhưng tệ hơn về GPU time** trong thí nghiệm đã nêu.

### B. p50 frame time và FPS

`Frame p50` tăng:

\[
12{,}4-9{,}2 = 3{,}2\text{ ms}
\]

\[
\frac{3{,}2}{9{,}2}\times100\%
\approx34{,}78\%
\]

FPS tương ứng với p50:

\[
FPS_{URP}=\frac{1000}{9{,}2}
\approx108{,}70
\]

\[
FPS_{SRP}=\frac{1000}{12{,}4}
\approx80{,}65
\]

**Không báo đây là average FPS**; chúng chỉ là tốc độ tương ứng với frame time p50.

### C. Frame budget 60 FPS

\[
Budget=\frac{1000}{60}\approx16{,}67\text{ ms}
\]

- URP p95 **13,5 ms** trong budget, nhưng p99 **17,4 ms** vượt.
- Custom p95 **18,0 ms** và p99 **23,5 ms** vượt budget.

Trong điều kiện giả định, custom **không đạt ngân sách p95 60 FPS** dù main thread nhanh hơn URP.

### D. Nearest rank cho 200 frames

\[
r_{95}=\lceil0{,}95\times200\rceil=190
\]

\[
r_{99}=\lceil0{,}99\times200\rceil=198
\]

Cần lấy phần tử thứ 190 và 198 của dãy frame times đã sắp tăng dần. **Chưa có dãy 200 số thực tế nên không thể tự bịa giá trị p95/p99 từ rank**.

### E. So GPU chậm hơn

Chỉ số GPU mean 11,6 ms so 8,4 ms gợi ý GPU workload/throughput của custom kém hơn. Để kết luận GPU-bound, cần **CPU/GPU timeline, waits, command queue và GPU profiling support**. Kiểm tra riêng shaders, transparent overdraw, render targets, SetPass/batching và những passes không tương đương.

### F. P0 không đủ quyết định thay URP cho game thật

Custom có thể thắng hoặc thua ở P0, nhưng sản phẩm có lighting, shadows, VFX, UI, multiple cameras hoặc postprocessing. Cần P1 tương đương hình ảnh, scene production, nhiều loại thiết bị, chi phí bảo trì và support của các features. Nếu custom thiếu shadows, **không chấm P1 PASS**.

### G. Resolution sweep

1080p có:

\[
\frac{1920\times1080}{1280\times720}
=\frac{2\,073\,600}{921\,600}
=2{,}25
\]

lần số pixel của 720p. GPU time không nhất thiết tăng cùng tỉ lệ vì có phần chi phí cố định, geometry, cache, shader và bandwidth; phải đo thật.

### H. Quyết định kỹ thuật

Theo dữ liệu giả định, **không nên chọn custom SRP chỉ vì CPU Main giảm 30%**. Với mục tiêu 60 FPS, custom cần giảm GPU và tail frame time, kiểm tra parity và thử trên target. Một phương án hợp lý là tiếp tục tối ưu draw/state, overdraw, shader và render target lifetime của custom rồi chạy lại ABBA/P1; hoặc giữ URP nếu custom không có lợi ích chất lượng–hiệu năng–bảo trì đủ rõ. Quyết định cuối phải dựa trên tiêu chí sản phẩm và evidence.

## 25. Ghi nhớ

- **So CPU và GPU trên cùng cảnh/thiết bị không chỉ là đặt hai FPS cạnh nhau**; phải xác định feature parity và điều kiện benchmark.
- **P0 unlit** đo chi phí nền của tập tính năng chung; **P1 quality matched** mới gần đánh giá thay URP cho game thật.
- **Cùng scene không đồng nghĩa cùng output**: shader pass, shadows, transparency, post, render targets, culling và resolution phải kiểm tra.
- **CPU Main, CPU Render, GPU Frame và Frame Time không được cộng giản đơn**; dựng frame có queueing, waits và chồng lấn.
- **Frame Time p50/p95/p99** quan trọng cho độ mượt; FPS ở trần VSync có thể che overhead.
- **GPU timing 0/không có dữ liệu phải báo N/A**, không suy GPU không tốn chi phí.
- **Frame Debugger** xác minh pass/draw/targets; **GPU Profiler** mới giúp đo GPU time nếu platform hỗ trợ.
- **Thực hiện warm-up, nhiều run và ABBA**, ghi thermal/cache/graphics state; tránh chọn run đẹp nhất.
- **Camera replay và scene revision** giúp giảm nhiễu; gameplay có animation/physics cần kiểm soát thêm.
- **SRP Batcher, instancing, SetPass và render target lifetime** là những yếu tố có thể chi phối chi phí CPU/GPU.
- **Quét resolution/object count/overdraw** để tìm bottleneck thay vì tối ưu dựa trên suy đoán.
- **Custom SRP có thể giảm CPU nhưng làm GPU chậm hơn**, do đó hiệu năng cảm nhận vẫn kém hơn.
- **Profile trong Player và xác minh release-like build trên thiết bị đích**; Editor measurements chỉ để khám phá.
- **Mọi kết luận phải gắn với build ID, scene, device, settings, metric, mẫu và giới hạn**.
- **Khi không có parity hoặc không có công cụ đo**, ghi BLOCKED/NOT RUN, không tự tuyên bố pipeline thắng.

Câu hỏi quyết định của bài **GAME_UNITY** là: **“Trên đúng scene, chất lượng hình ảnh và thiết bị đích, pipeline thử nghiệm đã giảm được chi phí CPU hay GPU nào, có cải thiện frame time p95/p99 thật hay không, và phần lợi ích đó có xứng với việc phải tự duy trì render features thay cho URP?”** Một benchmark đáng tin phải trả lời bằng số liệu có thể lặp lại, bằng chứng GPU/CPU độc lập và phạm vi so sánh rõ ràng — không chỉ bằng một screenshot FPS.
