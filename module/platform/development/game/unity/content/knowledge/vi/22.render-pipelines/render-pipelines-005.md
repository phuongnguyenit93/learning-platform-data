# Đánh giá rendering path và các tính năng theo phiên bản Unity

Một scene Unity có thể hiển thị đẹp trong Editor nhưng mất bóng đổ sau khi đổi Built-in sang URP, chậm đi khi chuyển Forward sang Deferred hoặc hỏng hiệu ứng outline sau khi nâng phiên bản package. Các lỗi này thường xuất phát từ việc nhầm **render pipeline**, **rendering path**, **Renderer** và **khả năng theo phiên bản/nền tảng**.

Bài học thuộc chương **Render pipeline** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity bằng scene, GameObject, prefab, hành vi C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Mục đích không phải tìm path “mạnh nhất”, mà là chọn cách render phù hợp với yêu cầu hình ảnh, phần cứng, phiên bản và số liệu thực tế.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt pipeline, path, renderer asset và renderer feature.
2. Nhận biết phạm vi của Built-in Render Pipeline, **URP** và **HDRP**.
3. So sánh **Forward**, **Forward+** và **Deferred** về lighting, G-buffer, transparency, memory và AA.
4. Hiểu vì sao **URP 2D Renderer** có tập tính năng khác Universal Renderer 3D.
5. Đọc đúng **Unity Editor version**, **SRP package version**, graphics API và device capabilities.
6. Lập bảng xác nhận tính năng như MSAA, SSAO, Decals, Render Graph và custom passes.
7. Dùng Profiler và Frame Debugger để so sánh CPU/GPU mà không thay nhiều biến cùng lúc.
8. Đưa ra quyết định có tiêu chí nghiệm thu và phương án fallback cho thiết bị đích.

## 2. Bốn lớp thông tin cần tách bạch

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Render pipeline** | Engine tổ chức các bước render bằng hệ nào? | Built-in, URP, HDRP |
| **Rendering path** | Tính ánh sáng và shading theo cách nào? | Forward, Forward+, Deferred |
| **Renderer configuration** | Camera dùng renderer nào, bật feature nào? | URP Universal Renderer, 2D Renderer, SSAO |
| **Version/platform** | Path/feature có tồn tại và chạy trên thiết bị này không? | Unity 2022 LTS + URP 14 + Android/Vulkan |

~~~mermaid
flowchart TD
    A[Unity Editor và SRP Package] --> B[Pipeline Asset]
    B --> C[Renderer và Rendering Path]
    D[Graphics API và GPU] --> C
    C --> E[Lights, Shadows, Materials, Render Passes]
    F[Scene và Camera Settings] --> E
    E --> G[CPU/GPU/Memory/Hình ảnh cuối]
~~~

**Ví dụ:** URP là một pipeline; trong một số phiên bản URP, **Forward, Forward+ hoặc Deferred** là lựa chọn rendering path ở Universal Renderer. Một dự án URP sử dụng 2D Renderer không nhất thiết có cùng những lựa chọn đó. Một dự án khác dùng cùng URP nhưng graphics API khác cũng có thể hỗ trợ tính năng khác.

## 3. Đánh giá Built-in, URP và HDRP

| Pipeline | Đặc điểm chính | Tình huống phù hợp | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Built-in** | Pipeline cũ của Unity, Standard/Surface Shader, các rendering paths truyền thống | Bảo trì dự án cũ, asset legacy | Custom pass, shader và post-processing không theo hệ SRP |
| **URP** | Scriptable Render Pipeline hướng tới nhiều nền tảng, renderer có thể cấu hình | Mobile, PC, console, game 2D/3D | Feature khác theo URP version, renderer và platform |
| **HDRP** | SRP cho đồ họa cao cấp, hệ lighting/shading và volumetric nâng cao | Desktop/console mạnh, yêu cầu fidelity cao | Chi phí GPU/memory, platform support và workflow riêng |

**Không đánh đồng pipeline với mức chất lượng:** URP có thể đạt hình ảnh tốt và hiệu năng phù hợp trên PC/console. HDRP không tự bảo đảm game đẹp nếu vật liệu/lighting sai. Built-in không đương nhiên nhanh hơn chỉ vì cũ.

### Chuyển pipeline không phải đổi một checkbox

- Material dùng Built-in Standard/Surface Shader có thể không hiển thị đúng dưới URP/HDRP.
- Custom shaders, Shader Graph, VFX, decals, post-processing hoặc Asset Store packages có thể yêu cầu phiên bản/phiên dịch khác.
- Renderer features thuộc URP không tương đương với HDRP Custom Pass hay callback của Built-in.
- Cần tạo bản sao/nhánh dự án, giữ baseline ảnh và kết quả build trước khi migration; không thay trực tiếp một bản sắp phát hành mà chưa có kế hoạch rollback.

## 4. Forward: tính shading trong luồng vẽ đối tượng

Trong mô hình **Forward**, ánh sáng được tính khi các object được render theo cơ chế cụ thể của pipeline. Ở một số implementation, danh sách light được chọn theo object/pass; nhiều dynamic lights có thể làm tăng chi phí shading hoặc gặp giới hạn additional lights.

~~~text
Camera + Geometry + Light Data
              |
              v
Draw opaque objects + tính ánh sáng
              |
              v
Transparent/VFX + Post-processing + UI
~~~

### Điểm mạnh thường gặp

- Cấu trúc phù hợp cho nhiều scene với **ít light động**.
- Có thể hỗ trợ **MSAA** theo renderer/pipeline và thiết bị.
- Không đòi hỏi đầy đủ G-buffer như Deferred, có thể thuận lợi về memory/bandwidth.
- Transparent rendering vẫn là phần cần xử lý; scene nhiều kính/particle vẫn có thể rất tốn fill-rate.

### Điều cần thận trọng

- Chi phí nhiều additional lights khác giữa **Built-in Forward** và **URP Forward**. Không suy API và giới hạn ánh sáng của cái này sang cái kia.
- Nhiều shadow casters, cascade shadows và post-effects có thể là bottleneck lớn hơn rendering path.
- “Forward luôn nhanh hơn Deferred trên mobile” không phải định luật; phải đo GPU cụ thể.

Trong Built-in còn các thuật ngữ/đường cũ như **Legacy Vertex Lit**. Chúng hữu ích khi đọc dự án legacy, nhưng không nên giả định các lựa chọn ấy là renderer path tương ứng trong URP.

## 5. Forward+: lọc ánh sáng theo cụm trong không gian nhìn

**Forward+** mở rộng cách quản lý additional lights bằng light culling theo **clusters** hoặc các vùng của không gian camera. Shader nhận những ánh sáng liên quan đến vùng đang shading, thay vì phụ thuộc hoàn toàn vào một danh sách per-object của Forward cơ bản.

~~~mermaid
flowchart LR
    A[Camera Frustum] --> B[Phân vùng/clusters]
    C[Additional Lights] --> D[Light culling vào clusters]
    B --> E[Forward shading]
    D --> E
    E --> F[Color Output]
~~~

**Khi đáng cân nhắc:**

- Scene 3D có nhiều point/spot lights ảnh hưởng tới nhiều object.
- Dự án dùng **URP version + Universal Renderer + graphics API** thực sự hỗ trợ Forward+.
- Muốn tiếp tục sử dụng đường Forward nhưng giảm các giới hạn light selection ở cấu hình thông thường.

**Điều không được suy ra:**

- Dấu “+” không chứng minh luôn nhanh hơn: cluster construction/culling có chi phí.
- Một scene chỉ có Directional Light có thể ít được lợi.
- Shadow map cost, shader complexity, transparency và fill-rate vẫn ảnh hưởng hiệu năng.
- Các Renderer Feature hoặc custom shader cần được kiểm tra riêng với path này; một số tính năng có giới hạn tùy package.

Tên path và giao diện chọn path thay đổi theo dòng URP. Khi dự án không có tùy chọn Forward+ trong Inspector, không tự chỉnh file cấu hình bằng tay để ép bật một khả năng chưa được package/platform hỗ trợ.

## 6. Deferred: tính ánh sáng từ G-buffer

**Deferred** thường gồm **geometry pass** ghi các thuộc tính bề mặt của opaque objects vào **G-buffer**, sau đó lighting pass sử dụng G-buffer để tính ánh sáng.

~~~text
Opaque Geometry
       |
       v
G-buffer: Depth / Normals / Material Data / ...
       |
       v
Lighting Pass
       |
       v
Forward Transparent Pass + Post FX + UI
~~~

### Khi Deferred đáng thử

- Scene nhiều **dynamic lights** chiếu lên nhiều vật thể opaque.
- Target PC/console có GPU và memory bandwidth phù hợp.
- Tính năng/decal/shader và anti-aliasing cần dùng có implementation phù hợp với deferred path của pipeline hiện tại.

### Chi phí và bẫy

- **G-buffer** dùng thêm render targets, có thể tăng **memory bandwidth và VRAM/RAM**, đặc biệt với độ phân giải cao.
- **Transparent materials** thông thường không xử lý giống opaque trong G-buffer và thường đi qua Forward path. Nhiều VFX có overdraw vẫn đắt.
- **MSAA** thường bị giới hạn hoặc không hỗ trợ ở một số deferred paths; riêng URP Deferred phải kiểm tra chính xác yêu cầu AA của phiên bản đó.
- Những shader/material/renderer features cần path-specific data có thể không tương thích hoặc dùng fallback.
- Shadow maps, reflection, volumetric và post FX không trở thành miễn phí khi chọn Deferred.

**Không chỉ so FPS:** nếu đổi path làm MSAA bị tắt và quality của bóng/SSAO khác đi, bạn đang so cả **cấu hình hình ảnh**, không riêng rendering path.

## 7. Ma trận chọn path theo bài toán

| Tiêu chí | Forward | Forward+ | Deferred |
| --- | --- | --- | --- |
| Ít dynamic lights | Điểm xuất phát hợp lý | Overhead có thể không đáng | G-buffer có thể thừa |
| Nhiều point/spot lights | Có thể chậm hoặc giới hạn theo implementation | Đáng thử khi hỗ trợ | Đáng thử với nhiều opaque objects |
| Transparent/VFX nhiều | Chịu overdraw | Vẫn chịu overdraw | Transparent thường đi Forward |
| Muốn MSAA | Thường phù hợp khi path hỗ trợ | Cần xác minh | Thường có giới hạn |
| Mobile bandwidth thấp | Có thể có lợi | Đo cluster/culling | Theo dõi chi phí G-buffer |
| Nội thất PC nhiều light | Benchmark | Benchmark | Benchmark |
| Custom renderer passes | Kiểm tra tương thích | Kiểm tra tương thích | Kiểm tra G-buffer/depth/path |

**Bảng này là hướng lập thí nghiệm**, không phải bảo đảm mọi lựa chọn hoạt động trên mọi phiên bản. Một path có thể không khả dụng trên graphics API đích; khi đó ghi **không hỗ trợ**, thay vì ép bật.

### Ví dụ quyết định sơ bộ

- **Game mobile đi cảnh 3D**, ít dynamic light, dùng MSAA: bắt đầu thử URP Forward.
- **Game PC nhiều đèn cục bộ**, đa số opaque: benchmark Forward+, Deferred và Forward trên cùng scene.
- **Game 2D pixel art** với Light2D: thử URP 2D Renderer, không suy kết quả từ benchmark Deferred 3D.
- **Game HDRP fidelity cao**: dùng tập render path/camera/material của HDRP, không áp nguyên menu cấu hình URP.

## 8. URP 2D Renderer là hệ riêng

**URP 2D Renderer** xử lý sprite, Light2D, bóng 2D và sorting khác với Universal Renderer 3D. Vì vậy:

- Kiểm tra Sprite-Lit/Sprite-Unlit, 2D Light types, 2D Shadows và sorting layers.
- Không mặc định các tính năng **Universal Renderer Feature**, Forward+, Deferred hoặc camera stacking của 3D áp dụng nguyên vẹn cho 2D Renderer.
- Nếu game trộn nhiều mesh 3D và sprite, xác định rõ từng camera dùng renderer nào và cách phối hợp.
- Đo overdraw của sprite/particle, số Light2D, render scale và fill-rate trước khi cân nhắc đổi pipeline chỉ vì hiệu năng.

**Kết luận thực dụng:** không so một demo 2D có Light2D với một demo 3D có 20 point lights rồi cho đó là bằng chứng URP rendering path nào tốt hơn.

## 9. Kiểm tra tính năng theo phiên bản Unity và package

**Unity Editor version không phải toàn bộ câu trả lời.** Dự án còn có SRP package version và renderer configuration. Các mốc sau mang tính định hướng về dòng sản phẩm, không thay việc kiểm tra package được cài:

| Dòng dự án minh họa | Dòng SRP thường đi kèm | Điều cần kiểm tra |
| --- | --- | --- |
| **Unity 2021.3 LTS** | URP/HDRP 12.x | Tính năng của thế hệ 12, không giả định có Forward+ ở bản mới |
| **Unity 2022.3 LTS** | URP/HDRP 14.x | Forward+/Deferred theo renderer, feature và graphics API |
| **Unity 6 / 6000.0** | URP/HDRP 17.x theo dòng tương ứng | Render Graph workflow, các API pass và compatibility path |
| **Các bản mới hơn** | Phụ thuộc package tương ứng | Xem Package Manager, changelog và docs đúng version |

**Luôn ghi version chính xác**, ví dụ 2022.3.x và URP 14.x.y, không chỉ ghi “Unity 2022”. Một tính năng có thể thay đổi tên, giới hạn hoặc cách cấu hình sau minor/patch upgrade.

### Bảng checklist tính năng

| Tính năng | Câu hỏi kiểm tra |
| --- | --- |
| **Forward+** | Có trên Universal Renderer của URP version này? Graphics API/device có hỗ trợ yêu cầu không? |
| **Deferred** | Có path ở Renderer Data? G-buffer và shader/AA có tương thích? |
| **MSAA / TAA / FXAA / SMAA** | Path, motion vectors, HDR, camera/render scale và thiết bị hỗ trợ gì? |
| **SSAO** | Có Renderer Feature tương ứng? Có depth/normals và chi phí GPU phù hợp không? |
| **Decals** | Pipeline, rendering path, decal technique và material shader tương thích? |
| **Screen-space reflections/shadows** | Đây là tính năng của phiên bản/pipeline nào, có fallback không? |
| **Render Graph** | URP/HDRP version đang dùng, custom pass có API mới hay compatibility mode? |
| **SRP Batcher** | Shader tương thích, pipeline bật batcher và CPU render thực sự cải thiện? |
| **Camera stacking** | Renderer type, Base/Overlay, post FX và phiên bản hỗ trợ cấu hình này? |
| **Ray/Path tracing** | HDRP và hardware/graphics API đủ khả năng? Không mặc định có trên URP/mọi PC |
| **XR/VR** | Single/multi-pass rendering, renderer features và headset thực có hoạt động? |

**Quy tắc chống thông tin cũ:** một bài viết trên mạng nói “URP không có Deferred” có thể đúng cho một bản cũ nhưng sai cho phiên bản mới. Ngược lại, không được kết luận URP bản cũ tự có mọi tính năng vừa được giới thiệu trong Unity 6.

## 10. Render Graph và custom Renderer Features khi nâng cấp

Ở các dòng URP mới, đặc biệt Unity 6, **Render Graph** giữ vai trò quan trọng khi tổ chức render passes, khai báo tài nguyên và tối ưu render targets. Một `ScriptableRendererFeature`/`ScriptableRenderPass` viết cho API cũ có thể cần đổi workflow để hoạt động đúng.

### Dấu hiệu của một custom feature bị ảnh hưởng

- Code không compile vì API pass/render target thay đổi.
- Code compile nhưng hiệu ứng không xuất hiện trong path/camera hiện tại.
- Pass đọc color, depth hoặc normals **trước khi texture được tạo** hoặc ở sai thời điểm.
- Feature chỉ hoạt động khi chọn **Compatibility Mode** mà chưa có nhánh Render Graph phù hợp.
- Chuyển Forward sang Deferred làm pass không còn nhận đúng G-buffer/depth input.

### Quy trình migration

1. Khóa bản **baseline** và branch project; chụp ảnh scene, lưu version, cấu hình renderer và số đo FPS.
2. Liệt kê custom features, shader, VFX, các Asset Store dependencies.
3. Kiểm tra tài liệu/upgrade guides **của đúng URP version**, xác định API dùng Render Graph hoặc compatibility path.
4. Sửa và build từng feature, kiểm tra thứ tự render passes bằng **Frame Debugger** và công cụ Render Graph khi có.
5. So sánh output color/depth/normals, shadows và transparent objects ở cả Forward/Deferred nếu feature được hỗ trợ.
6. Kiểm thử trên từng graphics API/thiết bị đích, không chỉ Editor trên GPU phát triển.

**Compatibility Mode là lựa chọn tương thích có điều kiện, không phải lời hứa hỗ trợ mã cũ mãi mãi.** Với dự án lâu dài, cân nhắc hướng API được khuyến nghị ở phiên bản đích.

## 11. Shader, AA, ánh sáng và chất lượng hình ảnh

Path không phải biến độc lập duy nhất quyết định hình ảnh. Những hạng mục sau có thể thay đổi khi chuyển pipeline/path:

- **Material/shader:** Built-in Standard và Surface Shader không tự tương thích đầy đủ với URP/HDRP. Cần chuyển material hoặc sửa HLSL/Shader Graph.
- **Opaque/transparent:** opaque có thể đi qua G-buffer ở Deferred; transparent thường vẫn dùng Forward blending và chịu overdraw.
- **Lights:** số additional lights, light layers, shadow resolution, cascades và shadow caster count tác động trực tiếp tới CPU/GPU.
- **Post FX:** SSAO, bloom, tone mapping, TAA, motion blur có thể thay đổi yêu cầu depth/motion vectors và GPU cost.
- **Render scale/dynamic resolution:** ảnh hưởng số pixel shader xử lý, render target size và chất lượng nhìn.
- **Color space/exposure:** Linear/Gamma và HDR post-processing có thể khiến hai path trông khác dù geometry giống nhau.
- **Camera renderer override:** camera khác có thể dùng renderer data khác trong cùng URP Asset tùy cấu hình.

Khi thấy một material tối hơn sau migration, hãy kiểm tra **shader, lighting, color space, normals, depth pass và post-processing** trước khi kết luận rendering path là nguyên nhân duy nhất.

## 12. Xác minh cấu hình thực tế trong dự án

### Danh sách cần ghi

1. **Unity Editor version:** số đầy đủ, không chỉ major version.
2. **SRP package version:** URP/HDRP, Shader Graph, package extension có liên quan.
3. **Render Pipeline Asset:** Graphics Settings và các override ở Quality Settings.
4. **Renderer Data:** Universal/2D Renderer, Rendering Path, Renderer Features.
5. **Camera:** renderer override, HDR, AA, post-processing, culling mask, stacking.
6. **Build target/graphics API:** PC/DX11/Vulkan, Android/Vulkan/OpenGLES, iOS/Metal hoặc mục tiêu khác.
7. **GPU:** model và khả năng, texture/shader support, compute support.
8. **Chất lượng:** render scale, resolution, light/shadow limits, post effects.

### Script chẩn đoán pipeline ở runtime

Script này không dùng API nội bộ của URP, nên chỉ cho biết **pipeline asset**, graphics API, thiết bị và một số camera flags. Với URP, rendering path của camera vẫn cần kiểm tra trong Renderer Data và Frame Debugger.

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class RenderConfigurationProbe : MonoBehaviour
{
    [SerializeField] private Camera targetCamera;

    [ContextMenu("Print Render Configuration")]
    public void PrintConfiguration()
    {
        RenderPipelineAsset pipeline =
            GraphicsSettings.currentRenderPipeline;

        string pipelineName = pipeline == null
            ? "Built-in Render Pipeline"
            : pipeline.GetType().Name + " / " + pipeline.name;

        Debug.Log("Unity: " + Application.unityVersion);
        Debug.Log("Pipeline: " + pipelineName);
        Debug.Log("Graphics API: " +
                  SystemInfo.graphicsDeviceType);
        Debug.Log("GPU: " + SystemInfo.graphicsDeviceName);
        Debug.Log("Compute shaders: " +
                  SystemInfo.supportsComputeShaders);
        Debug.Log("Color space: " +
                  QualitySettings.activeColorSpace);

        Camera cam = targetCamera != null
            ? targetCamera : Camera.main;

        if (cam == null)
        {
            Debug.LogWarning("Chưa có Camera cần kiểm tra.");
            return;
        }

        Debug.Log("Camera HDR: " + cam.allowHDR +
                  ", Camera MSAA: " + cam.allowMSAA);

        if (pipeline == null)
        {
            // Camera.actualRenderingPath áp dụng cho Built-in.
            Debug.Log("Built-in actual path: " +
                      cam.actualRenderingPath);
        }
        else
        {
            Debug.Log(
                "SRP: kiểm tra Renderer Data/Frame Debugger " +
                "để xác nhận Forward/Forward+/Deferred.");
        }
    }
}
~~~

**Giới hạn chẩn đoán:** `GraphicsSettings.currentRenderPipeline` phản ánh asset pipeline đang hoạt động, nhưng không cho biết renderer path thực của **từng camera URP**. Đừng dùng `Camera.actualRenderingPath` để suy ra URP đang Forward hay Deferred; thuộc tính này phù hợp khi kiểm tra Built-in.

## 13. Benchmark rendering path một cách công bằng

Một bảng so sánh chỉ hữu ích nếu cùng **scene, camera pose, resolution, light setup, quality settings và giai đoạn gameplay**. Thay nhiều biến cùng lúc khiến khó kết luận cải thiện đến từ đâu.

### Ma trận thử nghiệm

| Cấu hình | Số light | Những thứ phải giữ nhất quán |
| --- | --- | --- |
| URP Forward | 1 Directional + 2 Point | Geometry, camera, resolution, shadows |
| URP Forward+ nếu hỗ trợ | Cùng 2 Point | Cùng nội dung/quality |
| URP Deferred nếu hỗ trợ | Cùng 2 Point | Ghi khác biệt AA/G-buffer nếu bắt buộc |
| URP Forward | 1 Directional + 16 Point | Cùng camera và light ranges |
| URP Forward+ | Cùng 16 Point | Đo cluster/culling overhead |
| URP Deferred | Cùng 16 Point | Đo GPU shading/G-buffer/bandwidth |

**Lưu ý:** nếu Forward dùng MSAA 4× còn Deferred phải dùng một loại AA khác, phải **ghi rõ**. Không trình bày hai phép đo là “chỉ thay path” rồi kết luận FPS nào hơn.

### Quy trình đo

1. Tạo Player build và cấu hình chất lượng riêng có thể lặp lại; không đo chỉ từ FPS Editor.
2. Làm nóng shader/asset và chạy cảnh một lúc trước khi lấy mẫu ổn định.
3. Đo **frame time (ms)**, CPU main/render thread, GPU frame time và memory.
4. Dùng **Frame Debugger** để xem draw calls, shadow passes, G-buffer và renderer feature.
5. Dùng GPU profiling tool phù hợp để phát hiện fill-rate, bandwidth, overdraw và texture/render targets.
6. Thử cảnh ở cùng camera path; lấy nhiều lần đo và ghi độ dao động.
7. Thử trên **thiết bị yếu nhất cần hỗ trợ** và graphics API thật.

### Ví dụ dữ liệu chỉ để đọc kết quả (giả định)

| Path | GPU time (ms) | CPU render time (ms) | Cách diễn giải |
| --- | ---: | ---: | --- |
| Forward | 8,2 | 3,5 | Mốc baseline |
| Forward+ | 7,6 | 3,7 | GPU giảm nhưng CPU hơi tăng |
| Deferred | 10,4 | 3,4 | G-buffer/bandwidth có thể là chi phí chính |

Đây là **số giả định**, không phải benchmark Unity. Với mục tiêu 60 FPS, một frame có ngân sách khoảng \(1000/60 \approx 16{,}67\) ms. CPU và GPU có thể chạy **chồng lấp**, vì vậy không cộng máy móc GPU time và CPU render time thành tổng frame time.

## 14. Hồ sơ quyết định và chiến lược fallback

~~~mermaid
flowchart TD
    A[Chọn platform + yêu cầu hình ảnh] --> B{Game 2D hay 3D?}
    B -- Light2D/Sprite --> C[Đánh giá URP 2D Renderer]
    B -- 3D --> D[Chọn Built-in/URP/HDRP phù hợp]
    D --> E{Version + Device hỗ trợ Path?}
    E -- Không --> F[Chọn fallback và ghi giới hạn]
    E -- Có --> G[Benchmark Forward/Forward+/Deferred nếu hợp lệ]
    C --> H[Kiểm tra shader/features]
    F --> H
    G --> H
    H --> I[CPU/GPU/Memory/Visual QA]
    I --> J[Chốt cấu hình và lưu evidence]
~~~

Một **decision record** nên chứa: version, device, graphics API, pipeline/renderer/path, những tính năng bắt buộc, những tính năng có thể tắt ở quality thấp, số đo, hình ảnh so sánh, rủi ro và rollback.

**Chọn path bằng tiêu chí có thể bác bỏ:** chẳng hạn “URP Forward+ được giữ nếu giảm GPU time trong cảnh nhiều light mà không làm lỗi SSAO hoặc vượt ngân sách RAM trên mobile”; nếu không đạt, quay về Forward hoặc điều chỉnh light/content.

Với sản phẩm chuẩn bị phát hành, không nâng cấp URP/HDRP chỉ để thử tính năng mới khi chưa có thời gian kiểm tra lại shader, post FX, audio-visual cues, camera và tất cả target devices.

## 15. Bài thực hành: đánh giá path cho một level 3D

**Bối cảnh:** dựng một scene Unity URP 3D với phòng nội thất, hành lang, 10–20 mesh opaque, một số bề mặt kính và ba particle systems. Mục tiêu hỗ trợ PC phổ thông và một thiết bị mobile. Người học phải xác nhận path nào khả dụng **trong chính Unity/package đang cài**.

### Dữ kiện

| Thông số | Giá trị giả định |
| --- | --- |
| Desktop target | 60 FPS ≈ 16,67 ms/frame |
| Mobile target | 30 FPS ≈ 33,33 ms/frame |
| Ánh sáng ít | 1 Directional + 2 Point Lights |
| Ánh sáng nhiều | 1 Directional + 16 Point Lights |
| Transparent | 3 nhóm kính/particle alpha blend |
| Path cần thử | Forward, Forward+, Deferred **nếu được hỗ trợ** |
| Giới hạn nghiệm thu | Không mất geometry, bóng chính, màu/shader và hiệu ứng thiết yếu |

### Các bước

1. Ghi **Unity Editor version, URP package version**, Renderer Data, graphics API, GPU, resolution và quality.
2. Tạo baseline **Forward + 2 point lights**, ghi frame time CPU/GPU, memory, screenshot.
3. Thử **16 point lights** cùng ranges, shadows, camera pose; so với baseline để thấy chi phí light.
4. Nếu dự án hỗ trợ **Forward+**, chuyển path và đo; ghi danh sách giới hạn/khác biệt visual.
5. Nếu dự án hỗ trợ **Deferred**, chuyển path và đo; kiểm tra G-buffer, transparent objects, AA và shader.
6. Bật một Renderer Feature như SSAO/outline (nếu khả dụng). Kiểm tra chức năng trong từng path bằng Frame Debugger.
7. Giảm shadow quality/render scale từng yếu tố một để xác định bottleneck ở shadows, fill-rate hay path.
8. Build cho PC và mobile; thử các Graphics API được sản phẩm hỗ trợ, ghi **không hỗ trợ** khi path/feature không có.
9. Viết báo cáo quyết định path cho từng device tier, kèm hình ảnh, bảng số đo, lý do và fallback.
10. Giữ bản baseline/cấu hình có thể tái lập để lần nâng cấp Unity sau đo lại.

### Bảng ghi kết quả

| Device/build | Path | Lights | GPU ms | CPU ms | Peak RAM | Visual QA |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Desktop … | Forward | 2 | … | … | … | … |
| Desktop … | Forward+ | 16 | … | … | … | … |
| Desktop … | Deferred | 16 | … | … | … | … |
| Mobile … | Forward | 2 | … | … | … | … |
| Mobile … | Forward+ hoặc N/A | 16 | … | … | … | … |
| Mobile … | Deferred hoặc N/A | 16 | … | … | … | … |

**Tự đối chiếu:** Bài đạt khi phân biệt đúng pipeline/path/renderer; kiểm tra version và availability, không tự bịa hỗ trợ; các phép thử giữ biến nhất quán; có số đo GPU/CPU và ảnh so sánh; kết luận nêu rõ **vì sao** chọn path và ảnh hưởng của những tính năng không dùng được.

## 16. Câu hỏi ôn tập

1. Rendering path khác render pipeline và Renderer Data thế nào?
2. Vì sao hai dự án cùng dùng URP vẫn có thể hỗ trợ Forward+ hoặc feature khác nhau?
3. Forward+ giải quyết hạn chế light nào, và tại sao nó có overhead?
4. Deferred dùng G-buffer cho công việc gì? Vì sao có thể tốn memory bandwidth?
5. Transparent VFX có tự hưởng lợi từ Deferred như opaque không?
6. MSAA có hoạt động giống nhau trên Forward và Deferred không? Cần xác minh ở đâu?
7. Tại sao URP 2D Renderer không thể đánh giá hệt Universal Renderer 3D?
8. Render Graph làm thay đổi việc viết custom Renderer Feature như thế nào theo version?
9. Vì sao phải ghi cả Editor version lẫn package version và graphics API?
10. `GraphicsSettings.currentRenderPipeline` có cho biết chính xác path của mọi camera không?
11. Khi đổi Built-in sang URP, tại sao một custom shader hoặc material có thể hiện màu hồng/sai?
12. Một benchmark bật MSAA 4× ở Forward nhưng không ở Deferred có còn là so path công bằng?
13. GPU time giảm nhưng CPU time tăng: cần xét ngân sách và bottleneck gì?
14. Những phép thử nào bắt buộc trước khi nâng cấp URP/HDRP của game đang chuẩn bị phát hành?

**Kết luận:** Rendering path là **quyết định phụ thuộc yêu cầu hình ảnh, phiên bản phần mềm, phần cứng và số đo**, không phải bảng xếp hạng bất biến giữa Forward, Forward+ và Deferred. Hãy chốt pipeline/renderer/version, xác minh tính năng và shader, rồi đo bằng Profiler, Frame Debugger và bản build thiết bị đích. Khi không có một path trên platform, cần thiết kế fallback thay vì để cấu hình Editor che giấu giới hạn khi phát hành.

