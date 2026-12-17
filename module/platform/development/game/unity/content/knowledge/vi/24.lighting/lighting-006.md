# Thiết kế ánh sáng môi trường, sky và phản xạ

## 1. Ánh sáng môi trường không chỉ là “tăng độ sáng toàn cảnh”

Một Scene Unity 3D có thể có `Directional Light` chiếu mặt trời rất đẹp nhưng các mặt quay lưng về phía sáng lại đen hoàn toàn, vật kim loại phản chiếu một bầu trời không giống cảnh, hoặc nhân vật bước vào nhà vẫn mang màu ánh sáng ngoài trời. Thêm thật nhiều đèn điểm có thể che bớt vấn đề nhưng tăng chi phí render và làm mất định hướng thị giác.

Giải pháp bắt đầu từ việc phân biệt **ba nguồn thông tin ánh sáng**:

- **Ánh sáng trực tiếp (direct lighting):** đèn Directional/Point/Spot/Area tùy pipeline, có hướng và có thể tạo bóng.
- **Ánh sáng môi trường và chiếu sáng gián tiếp (ambient / indirect diffuse):** làm bề mặt nhận ánh sáng từ các hướng chung quanh, không chỉ từ đèn chiếu trực tiếp.
- **Phản xạ môi trường (environment/specular reflections):** biểu diễn những gì bề mặt bóng, kính hoặc kim loại phản chiếu, thông qua sky, cubemap, Reflection Probe hoặc kỹ thuật khác.

**Sky** là hình ảnh môi trường nhìn thấy ở phía xa; nó có thể được dùng làm dữ liệu cho ambient và phản xạ, nhưng ba vai trò này **không đồng nhất**. Một Skybox nhìn rất sáng không bảo đảm mesh trong Scene sáng lên tương ứng nếu Environment Lighting, lightmap/probe hoặc shader đang cấu hình khác.

Trong module `GAME_UNITY`, bài học kết nối Lighting với Scene, GameObject, Prefab, Material/Shader, C# và đánh giá hiệu năng trên thiết bị đích. Mục tiêu là xây một bố cục ánh sáng dễ kiểm soát, không dựa vào thao tác tăng Intensity tùy tiện.

Sau bài, người học có thể:

1. Cấu hình ambient, sky và phản xạ theo ngữ cảnh **Built-in/URP/HDRP**.
2. Phân biệt skybox, Environment Lighting, Light Probes, Reflection Probes và baked GI.
3. Thiết kế khu ngoài trời–trong nhà có màu và phản xạ hợp lý.
4. Chuyển preset môi trường theo sự kiện gameplay bằng C# và biết những dữ liệu không tự cập nhật.
5. Đo chi phí cubemap, realtime Reflection Probe, lightmapping và độ đúng màu trên thiết bị mục tiêu.

## 2. Mô hình dữ liệu ánh sáng cần hiểu

```mermaid
flowchart TD
    Sky[Sky: procedural / panoramic / cubemap] --> Visible[Hình nền camera]
    Sky --> Env[Environment Lighting / ambient probe]
    Sky --> DefaultRef[Default environment reflection]
    Direct[Directional / Local Lights] --> Surface[Material nhận ánh sáng]
    Env --> Surface
    GI[Baked GI / Lightmaps / Light Probes] --> Surface
    DefaultRef --> PBR[PBR specular / metallic surface]
    LocalProbe[Reflection Probe tại từng vùng] --> PBR
    Surface --> Frame[Hình ảnh Scene]
    PBR --> Frame
```

| Thành phần | Dữ liệu tác động | Điều **không** tự làm |
| --- | --- | --- |
| `Skybox Material` / sky system | Vẽ nền xa; có thể là nguồn ambient/reflection tùy cấu hình | Không tự đặt hướng và bóng của Directional Light. |
| **Environment Lighting** | Ánh sáng diffuse nền, qua màu hoặc thông tin hướng môi trường | Không tạo các bóng tiếp xúc sắc nét. |
| **Default Environment Reflections** | Phản xạ nền khi không có probe cục bộ phù hợp | Không biết hình học nội thất ngoài những gì nguồn phản xạ chứa. |
| **Reflection Probe** | Cubemap về môi trường tại vùng/vị trí đặt probe | Không tự sinh phản xạ gương phẳng đúng mọi góc nhìn. |
| **Light Probes** | Mẫu chiếu sáng gián tiếp cho đối tượng động sử dụng cơ chế probe thích hợp | Không thay thế cubemap phản xạ cho kim loại bóng. |
| **Lightmap/baked GI** | Dữ liệu chiếu sáng gián tiếp/bóng được tính trước cho hình học tĩnh | Không tự cập nhật mọi thay đổi vật thể/sky runtime. |
| **Directional Light** | Hướng, màu, cường độ ánh sáng kiểu mặt trời/trăng và bóng theo cấu hình | Không một mình biểu diễn phản xạ của toàn bộ bầu trời. |

Trong shader PBR, **roughness/smoothness, metallic và normal** ảnh hưởng mạnh tới lượng và độ nét của phản xạ. Một vật thể màu xám với Material **Unlit** sẽ không phản ứng giống một vật có shader Lit/Standard, dù cả hai đứng trong cùng Scene.

## 3. Thiết kế Ambient Lighting: chọn nguồn và cường độ

### Ba kiểu nguồn phổ biến

Trong giao diện Lighting/Environment của Unity Built-in hoặc một số cấu hình URP, các tùy chọn Environment Lighting thường gồm:

| Nguồn | Cách hoạt động | Dùng khi |
| --- | --- | --- |
| **Skybox** | Lấy thông tin sáng/màu theo hướng từ môi trường sky để tạo ambient | Ngoài trời, cảnh cần màu môi trường đa hướng phù hợp bầu trời. |
| **Gradient** | Màu từ sky, equator và ground, chuyển tiếp theo hướng | Stylized 3D, môi trường không cần HDRI phức tạp. |
| **Color** | Một màu ambient tương đối đồng nhất | Prototype, scene cần nền sáng ổn định hoặc art direction cụ thể. |

Trong C# Built-in/URP tương ứng, nguồn có thể liên hệ tới `RenderSettings.ambientMode`, `RenderSettings.ambientLight`, `RenderSettings.ambientSkyColor`, `ambientEquatorColor` và `ambientGroundColor`. Các thuộc tính liên quan **không có nghĩa lúc nào cũng được dùng đồng thời**: ví dụ đặt một màu `ambientLight` trong khi chế độ đang lấy từ Skybox có thể không mang lại kết quả dự kiến.

**Bước khởi đầu:** chọn một nguồn ambient, dùng một Material Lit trung tính để đánh giá, điều chỉnh cường độ đến khi mặt không được chiếu trực tiếp **vẫn đọc được hình khối nhưng không bị phẳng**. Sau đó mới dùng đèn phụ và post-processing.

### Không lẫn ambient với exposure

Một cảnh “tối” có thể đến từ nhiều nguyên nhân:

- Ambient quá thấp: mặt khuất sáng bị đen.
- Exposure/tonemapping khiến ảnh tối: cả vùng sáng lẫn tối đổi cảm nhận.
- Material quá tối hoặc sai color space: chỉ một nhóm vật bị tối.
- Lightmap chưa bake hoặc probe chưa bố trí: static/dynamic hiển thị khác nhau.
- Đèn bị culling hoặc layer/renderer không tương thích: ánh sáng trực tiếp không tới đối tượng.

Vì vậy, cần tách phép thử **không post-processing** và **có post-processing**. Tăng exposure để chữa mặt khuất sáng đôi khi làm cháy vùng trời và đèn, trong khi nguyên nhân gốc là thiếu ambient/indirect lighting.

### Ambient sáng nhưng cảnh vẫn cần độ sâu

Ambient thường không tạo bóng tiếp xúc chính xác tại chân bàn, dưới chân nhân vật hoặc giữa hai vật gần nhau. Bóng từ đèn trực tiếp, baked GI và một số hiệu ứng **ambient occlusion (AO)** có thể giúp nhấn mạnh tiếp xúc; mức độ và khả năng hỗ trợ AO phụ thuộc render pipeline.

AO không thay thế giải bài toán ánh sáng: tăng AO quá mạnh có thể khiến các khe nhỏ đen bất thường, nhất là trên điện thoại khi hiệu ứng hậu kỳ có độ phân giải thấp.

## 4. Thiết kế Sky: hình ảnh, ánh sáng và phản xạ phải thống nhất

### 4.1. Chọn loại sky phù hợp

| Loại sky | Đặc điểm | Điểm cần chú ý |
| --- | --- | --- |
| **Procedural Skybox** | Mô phỏng màu trời/khí quyển theo tham số trong pipeline hỗ trợ | Hướng mặt trời trong hình sky phải nhất quán với Directional Light. |
| **Panoramic Skybox (HDRI/equirectangular)** | Texture panorama bao quanh toàn cảnh, có thể chứa dải cường độ HDR | Hướng đường chân trời, rotation, exposure và chất lượng texture ảnh hưởng kết quả. |
| **Cubemap Skybox** | Sáu mặt biểu diễn các hướng môi trường | Cần texture cubemap đúng định hướng, không bị lộ đường nối. |
| **Sky system qua Volume của HDRP** | Ví dụ HDRI Sky/Physically Based Sky/Gradient Sky, tùy phiên bản | Điều khiển qua Volume/Visual Environment; không chỉ thay `RenderSettings.skybox` như Built-in. |

**HDRI không giống ảnh JPG nền thường:** ảnh HDR có thể chứa giá trị độ sáng vượt phạm vi hiển thị LDR, hữu ích để tích hợp nguồn phản xạ và chiếu sáng môi trường. Khi import, kiểm tra texture type/format, độ phân giải, color space và kỹ thuật nén hỗ trợ thiết bị.

Nếu sky quá chi tiết, bầu trời có thể tạo ấn tượng không đúng tỷ lệ level. Ngược lại, sky stylized ít chi tiết nhưng màu sắc thống nhất với đèn và fog thường giúp cảnh game dễ đọc hơn.

### 4.2. Quy trình thiết lập trên Built-in/URP

1. Mở **Lighting** hoặc **Lighting Settings** của Scene (đường dẫn menu thay đổi theo bản Unity; thường ở nhóm Window → Rendering).
2. Trong phần Environment, gán **Skybox Material** phù hợp. Với URP, xác nhận Camera dùng kiểu background/skybox và renderer hỗ trợ.
3. Cấu hình **Environment Lighting Source = Skybox** nếu muốn ambient bắt nguồn từ sky, hoặc chọn Gradient/Color khi thiết kế cần.
4. Điều chỉnh cường độ ambient và nguồn **Environment Reflections**. Kiểm tra vật Lit mờ và vật Metallic bóng cùng một lúc.
5. Đặt Directional Light đúng hướng/giờ giả lập; kiểm tra góc bóng so với vị trí mặt trời trong sky.
6. Nếu có lightmap/baked lighting, cấu hình Lighting Settings asset rồi **Generate Lighting** theo pipeline; không mặc định sửa sky runtime sẽ cập nhật bản bake.
7. Thử Camera có background **Solid Color**: sky có thể không hiện làm nền, nhưng dữ liệu ambient/reflection đã chọn vẫn có vai trò riêng. Đây là phép thử tốt để thấy “nền sky” khác “chiếu sáng môi trường”.

**URP 2D Renderer:** các khái niệm skybox, reflection probe và lighting PBR 3D không hoạt động giống Scene URP 3D; hệ `Light2D` và sprite shader phải được xét riêng. Đừng áp nguyên hướng dẫn HDRI/reflection cubemap lên SpriteRenderer dùng Sprite Unlit.

### 4.3. HDRP sử dụng cơ chế môi trường riêng

Trong HDRP, nhiều thiết lập sky và ambient được điều khiển bởi **Volume components** như Visual Environment và loại sky tương ứng; exposure, fog và các hiệu ứng khí quyển cũng đi qua hệ Volume. Muốn thay ngày/đêm trong HDRP, cần thay giá trị Volume hoặc blend giữa các profile theo API và phiên bản cụ thể.

**Không lấy script đổi `RenderSettings.skybox` của Built-in/URP rồi kỳ vọng HDRP đổi toàn bộ nền, chiếu sáng và phản xạ giống hệt.** Chọn một hệ điều phối cho sky/exposure/reflection, thống nhất với render pipeline dự án.

## 5. Phản xạ môi trường: từ skybox tới Reflection Probe

### 5.1. Vì sao vật kim loại trông “giả” trong nhà?

Một Material Metallic có smoothness cao cần dữ liệu về môi trường quanh nó. Nếu Scene chỉ dùng phản xạ từ skybox ngoài trời, mặt kim loại trong kho hàng có thể phản chiếu mây xanh dù quanh nó là tường bê tông và máy móc.

**Reflection Probe** chụp hoặc lưu biểu diễn môi trường dạng cubemap quanh một vị trí. Renderer phù hợp có thể dùng probe này để có phản xạ gần đúng với nội thất. Đây không phải ray tracing: cubemap phản ánh cảnh **tại vị trí chụp probe**, không tính chính xác mọi độ lệch thị sai của bề mặt và góc nhìn.

### 5.2. Baked, Realtime và Custom

| Chế độ Reflection Probe | Dữ liệu | Nên dùng khi |
| --- | --- | --- |
| **Baked** | Cubemap được chụp ở bước bake trong Editor | Phòng và môi trường ít thay đổi; chi phí runtime thấp hơn. |
| **Realtime** | Probe có thể chụp lại cảnh trong runtime theo lịch/cơ chế được chọn | Cần phản xạ thay đổi theo sự kiện và thiết bị có ngân sách phù hợp. |
| **Custom** | Sử dụng cubemap do dự án cấp, hoặc được tạo theo workflow tương ứng | Có bộ cubemap thiết kế riêng, cần đồng nhất visual giữa nhiều cảnh. |

Realtime Probe có thể render nhiều hướng cubemap (thường **sáu mặt**) khi được refresh. Điều đó có thể rất tốn CPU/GPU nếu Scene nhiều mesh, shadow và hiệu ứng. **Không mặc định đặt mọi probe thành Realtime/Every Frame.**

### 5.3. Vùng ảnh hưởng, blending và box projection

Đặt một Probe ở giữa căn phòng, điều chỉnh:

- **Position:** vị trí ghi nhận môi trường; nên tương ứng khu vực vật phản xạ.
- **Size/Box/Influence Volume:** vùng mà probe ảnh hưởng tới Renderer theo pipeline/cấu hình.
- **Importance/priority và blending:** khi các probe chồng vùng, cần quy tắc chọn/pha để tránh phản xạ đổi đột ngột. Cách sử dụng phụ thuộc render pipeline và thiết lập renderer.
- **Box Projection:** với một số pipeline/renderer được hỗ trợ, giúp giảm sai lệch vị trí phản xạ trong không gian dạng hộp. Nó vẫn là xấp xỉ, không biến cubemap thành gương chính xác.
- **Culling Mask, clipping planes, resolution:** giới hạn những gì probe chụp; loại bỏ đối tượng không cần thiết để giảm chi phí hoặc tránh phản xạ kỳ lạ.

Một phòng có cửa mở nhìn ra sân có thể cần cả probe **nội thất** và **ngoại thất**, với ranh giới/blending hợp lý. Nếu kim loại chuyển qua cửa bị “nhảy màu phản xạ”, hãy xem vùng ảnh hưởng và điểm chọn probe trước khi tăng số lượng Probe không giới hạn.

### 5.4. Reflection Probe không thay Light Probe

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Kim loại phản chiếu kho hàng | Reflection Probe/cubemap với shader Lit phù hợp. |
| Nhân vật động nhận ánh sáng gián tiếp tại nhiều vị trí | Light Probes, probe volume hoặc cơ chế indirect lighting phù hợp pipeline. |
| Tường tĩnh nhận ánh sáng bật từ sàn | Lightmap/baked GI và cấu hình material/lighting. |
| Gương phẳng phản chiếu Player theo góc nhìn | Kỹ thuật planar reflection, camera/render texture hoặc giải pháp pipeline chuyên biệt. |

Không cố sửa nhân vật đứng trong góc phòng bị tối bằng cách thêm hàng loạt Reflection Probe: probe phản xạ chủ yếu đóng góp **specular environment**, còn diffuse indirect của nhân vật cần cơ chế phù hợp khác.

## 6. Thực hành: sân ngoài trời, nhà kho và vật kim loại

Tạo Scene `EnvironmentLightingLab` gồm sân, phòng kho mở một cửa, nhân vật có Rigidbody/Animator hoặc một capsule mẫu, cùng ba vật kiểm tra Material:

- **MatteSphere:** metallic 0, smoothness thấp, để xem ánh sáng diffuse.
- **MetalSphere:** metallic gần 1, smoothness cao, để nhìn rõ reflection cubemap.
- **RoughMetal:** metallic gần 1, smoothness trung bình/thấp, để đánh giá mip/roughness.

### Các bước

1. Dựng sân với Directional Light chiếu nghiêng, tạo Skybox và ambient Skybox; để một mặt tường quay lưng mặt trời nhằm kiểm tra ambient.
2. Dựng kho gồm tường/sàn/trần; đặt một Reflection Probe **Baked** ở vùng trung tâm, giới hạn vùng ảnh hưởng trong phòng; dùng collider riêng nếu gameplay cần.
3. Đặt ít nhất một Light Probe Group ở vị trí nhân vật di chuyển (nếu pipeline/workflow dùng Light Probes) và bake gián tiếp theo cấu hình.
4. Chụp trước/sau khi gán Reflection Probe cho phòng. So **MetalSphere trong kho** với bản chỉ có sky reflection, không đổi Material trong lúc so.
5. Di chuyển một vật Metallic qua ngưỡng cửa, quan sát điểm chuyển giữa reflection ngoài trời và trong kho. Điều chỉnh vùng ảnh hưởng/blending thay vì chỉ tăng Intensity.
6. Thử đổi Skybox Material sang buổi tối khi Play. Quan sát những đối tượng nào đổi nền/ambient/reflection và những gì **giữ nguyên vì đã bake**.

**Phân biệt ba kết quả:** màu nền camera, phản xạ của vật Metallic và ánh sáng trên MatteSphere. Nếu chỉ so một vật có Material Unlit, rất khó biết phần Environment Lighting đã có tác dụng hay chưa.

## 7. C# chuyển preset ngày/đêm cho Built-in hoặc URP 3D

Đây là mẫu **đổi trạng thái theo sự kiện**, không tự tạo hệ thời gian thực giả lập mặt trời. Chuẩn bị hai Skybox Material và một Directional Light; gắn script lên `LightingDirector` trong Scene.

### `SceneEnvironmentPresetSwitcher.cs`

```csharp
using System;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class SceneEnvironmentPresetSwitcher : MonoBehaviour
{
    [Serializable]
    private struct EnvironmentPreset
    {
        public Material skybox;
        [Range(0f, 3f)] public float ambientIntensity;
        [Range(0f, 3f)] public float reflectionIntensity;
        public Color sunColor;
        [Min(0f)] public float sunIntensity;
    }

    [SerializeField] private Light directionalSun;
    [SerializeField] private EnvironmentPreset day;
    [SerializeField] private EnvironmentPreset night;
    [SerializeField] private bool startWithDay = true;
    [SerializeField] private bool updateSkyEnvironment = true;

    private void Start()
    {
        Apply(startWithDay ? day : night);
    }

    [ContextMenu("Demo/Apply Day")]
    public void ApplyDay() => Apply(day);

    [ContextMenu("Demo/Apply Night")]
    public void ApplyNight() => Apply(night);

    private void Apply(EnvironmentPreset preset)
    {
        // Thử trong Play Mode để không vô tình sửa setup Scene khi edit.
        if (!Application.isPlaying) return;
        if (preset.skybox == null)
        {
            Debug.LogWarning("Chưa gán Skybox Material.", this);
            return;
        }

        RenderSettings.skybox = preset.skybox;
        RenderSettings.ambientMode = AmbientMode.Skybox;
        RenderSettings.ambientIntensity = preset.ambientIntensity;
        RenderSettings.reflectionIntensity =
            preset.reflectionIntensity;

        if (directionalSun != null)
        {
            directionalSun.color = preset.sunColor;
            directionalSun.intensity = preset.sunIntensity;
        }

        // Yêu cầu Unity cập nhật dữ liệu môi trường theo khả năng
        // của pipeline. Không cập nhật lightmap/probe đã bake.
        if (updateSkyEnvironment)
            DynamicGI.UpdateEnvironment();
    }
}
```

**Cách chạy:** điền Skybox ban ngày/ban đêm, cường độ ambient/reflection và màu/cường độ Directional Light. Nhấn Play, chọn Component rồi dùng menu `Demo/Apply Day` hoặc `Demo/Apply Night`. Quan sát bầu trời, MatteSphere và MetalSphere riêng biệt.

**Các giới hạn cần hiểu:**

- Mẫu phù hợp với các cấu hình Built-in/URP **có sử dụng RenderSettings cho sky/environment**. Với HDRP, điều khiển sky và exposure qua Volume tương ứng.
- `DynamicGI.UpdateEnvironment()` có thể yêu cầu cập nhật **ambient probe và phản xạ môi trường mặc định** dựa trên sky đang dùng, tùy cấu hình và hỗ trợ. Đây không phải lệnh “bake lại toàn bộ Lightmap và Reflection Probe”. Kết quả cũng không nhất thiết có hiệu lực ngay trong cùng frame.
- Không gọi cập nhật môi trường **mỗi `Update`** khi animate trời liên tục; đây có thể là tác vụ tốn chi phí. Với chu trình ngày/đêm mượt, cân nhắc blend preset có kiểm soát, cubemap được chuẩn bị trước hoặc các hệ thống môi trường của pipeline.
- Các Skybox Material được gán là **asset dùng chung**; đoạn code chuyển reference chứ không sửa property của asset. Nếu muốn điều chỉnh rotation/exposure riêng cho một Scene trong runtime, tạo/giữ một Material instance với quyền sở hữu và dọn đúng vòng đời.
- `RenderSettings` gắn với cấu hình môi trường của Scene đang hoạt động theo hệ Scene của Unity. Khi load additive/đổi Scene, cần quyết định rõ Scene nào làm chủ thiết lập lighting; không đặt hai manager cùng thay sky, ambient và reflection.
- Nếu scene có lightmap/baked probes cho **ban ngày**, đổi sang night bằng script không tự cho ra GI đêm chính xác trên mesh tĩnh. Có thể cần các bộ bake hoặc chiến lược dynamic lighting khác.

## 8. Cập nhật Reflection Probe khi một môi trường thay đổi

Khi một cánh cửa lớn mở, robot kim loại trong nhà có thể cần phản xạ khác trước. Với Realtime Reflection Probe, có thể dùng cập nhật theo sự kiện **thay vì Every Frame** nếu phần cứng và pipeline hỗ trợ.

### `ReflectionProbeRefreshOnDemand.cs`

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[RequireComponent(typeof(ReflectionProbe))]
public sealed class ReflectionProbeRefreshOnDemand : MonoBehaviour
{
    private ReflectionProbe probe;
    private int lastRenderId = -1;

    private void Awake()
    {
        probe = GetComponent<ReflectionProbe>();
    }

    // Gọi khi cửa mở hoàn tất hoặc sau một chuyển đổi ánh sáng lớn.
    public void RequestRefresh()
    {
        if (probe == null ||
            probe.mode != ReflectionProbeMode.Realtime ||
            probe.refreshMode != ReflectionProbeRefreshMode.ViaScripting)
        {
            Debug.LogWarning(
                "Probe cần Realtime + Via Scripting.", this);
            return;
        }

        if (lastRenderId >= 0 &&
            !probe.IsFinishedRendering(lastRenderId))
        {
            return; // Không đẩy nhiều request chồng khi đang render.
        }

        lastRenderId = probe.RenderProbe();
    }
}
```

**Thiết lập:** trong Inspector chọn Probe **Type/Mode = Realtime**, **Refresh Mode = Via Scripting**; gắn script và gọi `RequestRefresh()` từ gameplay khi nội dung phản xạ thực sự thay đổi. Phương thức `RenderProbe()` phát yêu cầu render cubemap và trả ID để kiểm tra tiến độ; không nên hiểu nó luôn hoàn tất đồng bộ ngay lập tức.

**Đánh đổi:** một lần refresh có thể phải render Scene theo sáu hướng. Nếu quá đắt trên mobile, cân nhắc **Baked/Custom cubemap** hoặc cập nhật ít lần, giảm resolution, culling mask, shadows và tần suất. Với cảnh có kính/gương yêu cầu phản xạ đúng vị trí, cập nhật cubemap vẫn không biến nó thành planar reflection chính xác.

## 9. Ước lượng bộ nhớ cubemap và chi phí phản xạ

Cubemap có **sáu mặt**. Nếu mỗi mặt kích thước `N × N` và định dạng không nén có `B` byte/pixel:

```text
baseBytes = 6 × N × N × B
withMipmaps ≈ baseBytes × 4/3
```

Giả định mỗi mặt đầy đủ, mip chain chuẩn và không nén; chưa tính buffer trung gian hoặc overhead GPU:

| Cubemap | RGBA8 (4 B/pixel), chỉ base | RGBAHalf (8 B/pixel), chỉ base | RGBAHalf có mip (xấp xỉ) |
| --- | ---: | ---: | ---: |
| 128² × 6 | 0,375 MiB | 0,75 MiB | ≈ 1,00 MiB |
| 256² × 6 | 1,50 MiB | 3,00 MiB | ≈ 4,00 MiB |
| 512² × 6 | 6,00 MiB | 12,00 MiB | ≈ 16,00 MiB |

Trong ví dụ Reflection Probe 256² RGBAHalf có mip, **hai cubemap riêng** có phần dữ liệu màu xấp xỉ **8 MiB**, chưa tính depth khi chụp, tài nguyên đang được sử dụng để lọc/convolve, compression, cubemap blending và những bản sao tạm thời. Độ phân giải gấp đôi mỗi chiều làm **diện tích mỗi mặt tăng bốn lần**, không phải hai lần.

Ngoài VRAM, một Realtime Probe còn có **chi phí dựng cảnh nhiều lần**. Trên GPU mobile, render shadow, transparencies, post-effect hoặc shader nặng cho mỗi mặt có thể ảnh hưởng lớn hơn kích thước texture thuần túy.

**Tối ưu theo phép đo:** giảm số Probe realtime, kích thước cubemap, số đối tượng được probe render và nhịp refresh; bật các lựa chọn blending/box projection khi thật sự cần và có hỗ trợ. Trước–sau phải so chất lượng phản xạ **và** frame time/VRAM trên build.

## 10. Đảm bảo nhất quán khi Scene, Prefab và Camera thay đổi

### Bối cảnh nhiều Scene

Giả sử dự án nạp `Outdoor` và `Warehouse` dưới dạng additive. Mỗi Scene có thể chứa Directional Light, Reflection Probe và dữ liệu bake. Khi cả hai cùng được load:

- Chọn một **lighting/environment coordinator** điều khiển sky/ambient của **Scene đang hoạt động**; không để hai script đều gọi `RenderSettings.skybox = ...` mỗi frame.
- Quản lý nguồn sáng trùng: hai Directional Light cùng chiếu không có nghĩa một cái là “sun cho Scene A” và cái kia chỉ ảnh hưởng Scene A. Layer, culling mask và light layer/rendering layer (nếu pipeline hỗ trợ) cần cấu hình đúng.
- Đặt Reflection Probe theo **vùng không gian**, không chỉ theo tổ chức tên Scene. Chuyển scene additive có thể khiến probe bị unload trong khi Renderer vẫn cần phản xạ; cần xác định fallback.
- Nếu lightmap được bake theo scene/lighting scenario, xác minh bản bake và probe được nạp/giải phóng đúng vòng đời. Không mặc định dữ liệu GI hai scene có thể trộn hoàn hảo trong mọi cách load.

### Camera và skybox

Camera có thể vẽ nền skybox hoặc solid color, có exposure/post-processing riêng tùy pipeline và Volume. Trong split-screen hoặc camera preview:

- Hai camera dùng cùng môi trường không có nghĩa có cùng exposure, fog, tone mapping hoặc background.
- Một Camera trỏ vào `RenderTexture` có thể dùng culling mask/sky/background khác camera gameplay. Điều đó ảnh hưởng **ảnh hiện trong feed**, không nhất thiết đổi RenderSettings toàn Scene.
- Tránh nhầm **skybox hiển thị cho camera** với **môi trường phản xạ mặc định**. Một camera có Skybox override riêng không tự tạo Reflection Probe tương ứng cho toàn Scene.

### Giới hạn của light và shader

Vật dùng Material **Unlit** sẽ không phản ứng với ambient hoặc reflection PBR như Material Lit. Một số shader stylized có custom lighting bỏ qua probe hoặc dùng cách tính riêng. Khi Debug, luôn dùng **bộ vật kiểm tra có shader Lit đáng tin cậy** trước khi cho rằng dữ liệu Sky/Probe bị lỗi.

## 11. Chẩn đoán nhanh theo hiện tượng

| Triệu chứng | Nguyên nhân đáng kiểm tra | Phép thử phân biệt |
| --- | --- | --- |
| Skybox đúng nhưng vật vẫn quá tối | Ambient source/intensity, GI/bake, exposure, shader | Tắt post-process, thử MatteSphere Lit và kiểm tra Environment Lighting. |
| Mặt khuất sáng đen trên nhân vật nhưng tường vẫn sáng | Tường có lightmap, nhân vật động không có dữ liệu indirect tương đương | Kiểm tra Light Probes/probe volume và chế độ nhận GI của Renderer. |
| Bầu trời xoay nhưng bóng mặt trời vẫn giữ hướng cũ | Skybox rotation và Directional Light là hai hệ khác nhau | So vị trí mặt trời trong hình với góc Directional Light. |
| Kim loại trong kho phản chiếu mây ngoài trời | Chỉ dùng reflection môi trường mặc định | Tạo Probe nội thất, kiểm tra influence và material smoothness. |
| Qua cửa phản xạ đổi đột ngột | Probe influence/blending/priority hoặc Renderer chỉ chọn một probe | Xem volume và chế độ blend của pipeline. |
| Reflection Probe chụp cả UI/vật không cần | Culling mask hoặc khoảng near/far không đúng | Loại các layer, dùng Frame Debugger/kiểm tra cubemap preview. |
| Sky đổi sang đêm nhưng vật tĩnh vẫn có ánh sáng ngày | Lightmap hoặc probe baked không được cập nhật | Xem workflow bake và cơ chế đổi lighting scenario. |
| Realtime probe bị chậm, FPS giảm | Sáu lượt render, resolution/shadow và quá nhiều refresh | Giảm tần suất, kích thước, culling và đo CPU/GPU. |
| Hai vật có cùng Material nhưng phản xạ khác | Một vật nằm trong ảnh hưởng probe, vật kia dùng fallback | Kiểm tra Renderer/Probe usage và vị trí influence volume. |
| Vật kính/gương phản xạ sai góc nhìn | Cubemap không biểu diễn planar reflection chính xác | Cân nhắc reflection theo mặt phẳng hoặc giải pháp pipeline chuyên biệt. |
| Màu sky khác trên Android/iOS | Texture HDR/format, color space, tonemapping, exposure | So build thật, texture import và render pipeline/graphics API. |
| HDRP thay RenderSettings nhưng trời không đổi | Sky được quản lý qua Volume/Visual Environment | Kiểm tra HDRP Volume và kiểu sky đang active. |

Khi không rõ lỗi thuộc tầng nào, hãy kiểm tra theo thứ tự: **Sky hiển thị → ambient trên matte → reflection trên metal → baked GI/probe cho dynamic → exposure/post-process → pipeline/device**. Thay một nhóm thiết lập mỗi lần để có phép so sánh.

## 12. Ma trận kiểm thử và đo hiệu năng

| Ca thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| A — Sky ngày | Chọn sky ngoài trời, ambient Skybox | Nền, ambient và phản xạ trên vật metallic nhất quán về tông màu. |
| B — Sky đêm | Đổi preset bằng C# khi Play | Nền/đèn đổi đúng; phần bake không được lầm tưởng đã cập nhật. |
| C — Solid background | Camera vẽ Solid Color | Phân biệt nền Camera với nguồn Environment Lighting. |
| D — Matte vs Metal | Cùng vị trí, hai Material Lit có roughness/metallic khác | Matte đánh giá diffuse; Metal phản ánh thông tin environment. |
| E — Trong kho | Thêm Baked Reflection Probe | Vật kim loại có phản xạ hợp lý với phòng, không chỉ mây trời. |
| F — Qua cửa | Di chuyển vật metal qua ranh giới probe | Chuyển phản xạ theo ảnh hưởng/probe blend phù hợp thiết kế. |
| G — Nhân vật động | Có Light Probes, di chuyển qua vị trí khác nhau | Độ sáng indirect biến đổi hợp lý theo bố trí probe. |
| H — Realtime refresh | Mở cửa rồi RequestRefresh một lần | Phản xạ cập nhật theo sự kiện và không tạo request mỗi frame. |
| I — Scene additive | Load/unload kho khi sân còn sống | Không còn probe/reference sai; environment owner rõ ràng. |
| J — Hai Camera | Camera gameplay và preview/RT | Sky/background và post-process không bị nhầm với default reflection. |
| K — Chất lượng | Probe 128²/256²/512², giữ cùng Scene | So độ sắc phản xạ, frame time và memory giữa các cấu hình. |
| L — Thiết bị đích | Build desktop và mobile hỗ trợ | Màu/HDR format, GPU frame time và peak memory trong budget. |

### Cách đo có ý nghĩa

1. Lấy baseline với **một sky và probe baked**, ghi cấu hình pipeline, độ phân giải, chất lượng shadow và số vật Lit.
2. Bật **một Realtime Probe**, đo CPU/GPU frame time ở frame refresh và các frame ngay sau (tùy time slicing). Không chỉ xem FPS trung bình của cả phút chơi.
3. So `128² → 256²` khi giữ cùng culling mask, lighting, animation; kiểm tra cả VRAM lẫn độ rõ phản xạ.
4. Chụp **Memory Profiler** hoặc dùng công cụ GPU nền tảng khi cần tìm cubemap/RenderTexture và các bản sao tạm; phân biệt memory reserved với memory thật của tiến trình.
5. Thử trên thiết bị thấp nhất của dự án và bản build đại diện. Môi trường HDR, texture compression, nhiệt/nguồn điện và graphics API có thể khác Editor.

Ví dụ, với mục tiêu **30 FPS**, tổng ngân sách frame xấp xỉ **33,33 ms**. Một Reflection Probe refresh tạo spike 70 ms sẽ dễ nhận thấy dù FPS trung bình vẫn gần 30; cần xem Profiler và đổi chiến lược refresh thay vì tăng ambient vô điều kiện.

## 13. Bài tập vận dụng: sân lúc chiều muộn và nhà kho

**Bối cảnh:** game Unity 3D dùng URP với sân rộng, kho có cửa mở, một robot kim loại và một nhân vật người. Khi Player bước vào vùng nhiệm vụ, game chuyển từ **chiều muộn sang đêm**. Dự án cần chạy trên điện thoại mục tiêu 30 FPS. Nhóm muốn robot trong kho phản chiếu vật thể trong phòng, còn nhân vật động nhận ánh sáng dịu khi chuyển qua cửa.

**Yêu cầu:**

1. Phân loại các vai trò **Skybox, Directional Light, Environment Lighting, Baked Reflection Probe và Light Probes**. Thành phần nào xử lý diffuse gián tiếp cho nhân vật và thành phần nào xử lý phản xạ kim loại?
2. Đề xuất **hai preset sky/ambient/reflection** cho chiều muộn và đêm; giải thích vì sao đổi sky runtime không sửa lightmap đã bake ban ngày.
3. Dựng Reflection Probe trong kho: chọn vùng ảnh hưởng, culling mask, chế độ Baked hoặc Realtime và điều kiện nào khiến bạn phải refresh.
4. Tính bộ nhớ **color cubemap RGBAHalf tối thiểu** khi có hai probe 256², có mipmap; nêu ít nhất ba khoản không nằm trong con số ước lượng.
5. Lập sáu ca kiểm thử: ngoài sân, robot trong kho, qua cửa, đổi giờ, unload/reload Scene và hiệu năng khi refresh realtime.
6. Nếu đổi bầu trời xong mà robot vẫn phản xạ ban ngày trong kho, giải thích cách xác định nguyên nhân là **Probe Baked**, **default reflection** hay **shader Material**, trước khi sửa.

### Tự đối chiếu

- Sky cung cấp nền và có thể cung cấp ambient/default reflections; Directional Light quyết định ánh sáng trực tiếp/bóng; Light Probes/probe volume phục vụ **indirect diffuse trên đối tượng động** tùy pipeline; Reflection Probe cung cấp **specular** cục bộ cho robot.
- Hai preset phải có màu/cường độ mặt trời và ambient khác nhau; lightmap và Baked Reflection Probe không tự đổi theo `RenderSettings.skybox` trong runtime.
- Kho ít đổi nên ưu tiên **Baked Probe** để tiết kiệm; chỉ dùng Realtime/Via Scripting nếu có yêu cầu phản xạ thay đổi đủ quan trọng và đo được ngân sách.
- Hai cubemap `256² × 6` RGBAHalf, mỗi cubemap khoảng **3 MiB base**, khoảng **4 MiB với mipmap**; tổng ≈ **8 MiB** trước depth/buffer trung gian/overhead/compression.
- Nếu robot không cập nhật, kiểm tra probe mode và cubemap trong Inspector; thử tắt/đổi influence của probe để xem fallback sky; thử Material Lit có metallic/smoothness chuẩn trước khi kết luận pipeline lỗi.

## 14. Checklist trước khi phát hành

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Sky có thống nhất với mặt trời và ánh sáng trực tiếp không? | Hướng/màu bầu trời và Directional Light không mâu thuẫn rõ. |
| Ambient source có được chọn đúng chưa? | Matte không quá đen/phẳng, không chữa sai bằng exposure. |
| Phản xạ nội thất và ngoại thất có hợp lý không? | Probe influence, blending, box projection và fallback được kiểm tra. |
| Đã phân biệt specular probe, diffuse probe và lightmap chưa? | Nhân vật động, vật metal và tường tĩnh đều được đánh giá riêng. |
| Mọi thay đổi runtime có chủ sở hữu rõ chưa? | Không nhiều Scene/script đồng thời điều khiển sky/ambient/giờ. |
| Có nhận thức được phần nào đã bake không? | Không kỳ vọng thay sky tự bake lại lightmap/Reflection Probe. |
| Đã đo realtime probe và cubemap trên thiết bị đích chưa? | Có GPU frame time, memory, peak và so chất lượng khi giảm resolution. |
| HDRP/URP/Built-in có dùng đúng API và workflow không? | Không áp đặt RenderSettings như đường duy nhất cho mọi pipeline. |

**Ghi nhớ:** môi trường ánh sáng tốt là kết quả phối hợp **sky nhìn thấy**, **ambient diffuse**, **đèn trực tiếp**, **phản xạ specular** và **dữ liệu GI đã bake**. Hãy phân biệt nguồn ảnh nền với nguồn chiếu sáng, dùng Reflection Probe đúng vùng, quản lý preset ngày/đêm theo pipeline và luôn đo chi phí trên thiết bị đích. Khi ánh sáng và phản xạ nhất quán, người chơi sẽ hiểu chất liệu, không gian và thời điểm của Scene mà không cần quá nhiều đèn hoặc hiệu ứng hậu kỳ.
