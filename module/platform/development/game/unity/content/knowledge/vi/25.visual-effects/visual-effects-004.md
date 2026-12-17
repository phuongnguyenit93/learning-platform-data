# Sử dụng VFX Graph khi pipeline và nền tảng đáp ứng

Một vụ nổ, luồng khói hoặc cơn mưa hạt có thể gồm hàng nghìn phần tử chuyển động và thay đổi màu/kích thước theo thời gian. Trong Unity, **Visual Effect Graph (VFX Graph)** dùng hệ thống node và GPU để mô phỏng, xuất hình ảnh cho những hiệu ứng quy mô lớn. Tuy nhiên, **không phải dự án hay thiết bị nào cũng chạy được VFX Graph**. Một bản build dùng Built-in Render Pipeline, API không hỗ trợ compute shader hoặc một thiết bị mobile không đáp ứng yêu cầu GPU có thể không hiển thị hiệu ứng dù Graph hoạt động trong Editor trên PC.

Bài thuộc chương **Hiệu ứng hình ảnh** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity với Scene, GameObject, Prefab, lập trình C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Bài hướng dẫn **kiểm tra điều kiện sử dụng trước**, sau đó xây hai kiểu hiệu ứng (phát liên tục và phát theo sự kiện gameplay), kết nối C#, đánh giá culling/bounds/hiệu năng, và có nhánh **Particle System dự phòng**.

> **Nguyên tắc xuyên suốt:** thấy menu “Visual Effect Graph” trong Editor **không đồng nghĩa** hiệu ứng được hỗ trợ trên mọi nền tảng mà dự án có thể build. Cần xác minh **render pipeline + package version + graphics API + khả năng GPU + build thực tế**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **VFX Graph**, **Particle System**, **Shader Graph** và **Animation/Timeline** theo trách nhiệm.
- Xác định điều kiện dùng VFX Graph trên URP/HDRP, yêu cầu compute shader/SSBO và những giới hạn phổ biến của Built-in, OpenGL ES, WebGL.
- Hiểu chuỗi **Event → Spawn → Initialize → Update → Output**, hệ thuộc tính particle và các **exposed properties**.
- Tạo một hiệu ứng bụi liên tục bằng **Constant Rate**, lifetime, velocity, size/color over life và Output Particle Quad.
- Tạo một burst theo sự kiện **Impact**, kích hoạt bằng `VisualEffect.SendEvent()` thay vì phát hạt bất chấp tình huống gameplay.
- Điều khiển thuộc tính **SpawnRate** qua `VisualEffect.SetFloat` và kiểm tra `HasFloat` bằng C#.
- Chọn **World/Local Space**, chỉnh **Capacity**, **Bounds**, culling và xử lý hiệu ứng biến mất khi Camera quay.
- Biết vì sao collision/trigger **gameplay phải có nguồn xác nhận riêng** thay vì dùng hạt GPU làm cơ sở trừ HP.
- Thiết lập nhánh dự phòng bằng `ParticleSystem`, đo CPU/GPU, overdraw và số particle trong build trên thiết bị đích.

## 2. Cổng kiểm tra bắt buộc: dự án có thật sự dùng được VFX Graph?

### 2.1. Kiểm tra pipeline và package trước khi tạo Graph

1. Xác định **Unity Editor version** được khóa cho dự án.
2. Mở **Edit > Project Settings > Graphics** và kiểm tra Render Pipeline Asset; xem thêm **Quality Settings** vì một Quality level có thể chọn asset khác.
3. Mở **Window > Package Manager** và kiểm tra **Visual Effect Graph**, **Universal RP** hoặc **High Definition RP** cùng phiên bản package.
4. Nếu đang dùng **Built-in Render Pipeline**, **không** kỳ vọng VFX Graph là hệ particle tương thích trong pipeline này. Chọn `ParticleSystem` hoặc có kế hoạch chuyển sang SRP.
5. Với **URP**, xác minh phiên bản và các tính năng VFX Graph thực sự được hỗ trợ. Với **HDRP**, VFX Graph thường được tích hợp thông qua hệ package HDRP theo phiên bản.
6. Đối chiếu tài liệu **đúng version** của VFX Graph/SRP trước khi nâng riêng một package. Với các graphics package trong nhiều bản Unity, phiên bản phải tương thích và được quản lý theo nhánh Editor.

| Pipeline | Có thể dùng VFX Graph? | Điều kiện/giới hạn chính |
| --- | --- | --- |
| **Built-in** | **Không** theo workflow VFX Graph chính thức. | Dùng Particle System/Shader hoặc migrate sang URP/HDRP nếu thật sự cần. |
| **URP** | **Có, trên phần cứng/API được hỗ trợ.** | Yêu cầu GPU compute và bộ đệm shader phù hợp; không phải mọi platform URP đều chạy VFX Graph. URP VFX Graph không hỗ trợ gamma color space theo tài liệu package. |
| **HDRP** | **Có, trên những platform HDRP và VFX Graph hỗ trợ.** | HDRP có phạm vi platform riêng, phần cứng đồ họa đủ mạnh và cấu hình tương ứng. |
| **Custom SRP** | Không mặc định. | Cần render pipeline đã tích hợp VFX Graph theo tài liệu/hợp đồng kỹ thuật. |

**Không kết luận “cứ có URP là chạy được”.** URP hỗ trợ những nền tảng/API không nhất thiết đáp ứng yêu cầu của VFX Graph.

### 2.2. Kiểm tra GPU và graphics API

Tài liệu VFX Graph yêu cầu GPU/Player hỗ trợ tối thiểu:

- **Compute shaders**: có thể tham khảo `SystemInfo.supportsComputeShaders`.
- **Shader Storage Buffer Objects (SSBO)** hoặc khả năng buffer tương đương mà package yêu cầu: tài liệu hướng dẫn kiểm `SystemInfo.maxComputeBufferInputsVertex > 0`.
- **Graphics API** được VFX Graph và render pipeline hỗ trợ trên chính thiết bị; **OpenGL ES không được hỗ trợ** theo tài liệu Unity VFX Graph.
- **Nền tảng và kiến trúc build** được hỗ trợ; không suy ra chỉ từ desktop Editor chạy tốt.

Ví dụ desktop dùng Direct3D 11/12, Vulkan hoặc Metal theo nền tảng có thể là ứng viên; Android/iOS tùy GPU, API và giới hạn phiên bản. **WebGL truyền thống không phải đích mặc định phù hợp cho VFX Graph**: nhiều cấu hình không có khả năng compute cần thiết. Khi xuất hiện WebGPU hoặc nền tảng mới, phải kiểm tra bảng tương thích **của chính Unity/URP/VFX Graph version**, không suy rằng mọi browser đã hỗ trợ.

**Hai giá trị SystemInfo chỉ là kiểm tra sàng lọc**, không thay thế việc xác minh render pipeline, graphic API và chạy **Player build**. Một GPU báo hỗ trợ compute vẫn có thể thiếu tính năng/output/format của hiệu ứng cụ thể.

### 2.3. Quyết định GO / NO-GO

```mermaid
flowchart TD
    A["Đã xác nhận pipeline/package của dự án?"]
    B{"URP hoặc HDRP phù hợp?"}
    C{"Compute shader + buffer + API<br/>trên thiết bị đích được hỗ trợ?"}
    D{"Build mẫu chạy ổn và<br/>GPU/RAM nằm trong ngân sách?"}
    E["Dùng VFX Graph cho<br/>hiệu ứng đủ lợi ích"]
    F["Dùng Particle System /<br/>sprite / shader đơn giản"]
    A --> B
    B -->|"Có"| C
    B -->|"Không"| F
    C -->|"Có"| D
    C -->|"Không"| F
    D -->|"Có"| E
    D -->|"Không"| F
```

**Không nâng cả render pipeline của dự án chỉ để vẽ một tia lửa nhỏ.** Đổi từ Built-in sang URP/HDRP có thể ảnh hưởng Material, Shader, Camera, ánh sáng, post-processing và hiệu năng thiết bị đích; đây là quyết định kỹ thuật của toàn dự án.

## 3. Khi nào chọn VFX Graph thay vì Particle System?

| Nhu cầu | VFX Graph | Particle System | Nhận xét |
| --- | --- | --- | --- |
| Rất nhiều hạt GPU, chuyển động/phân bố phức tạp | Thường phù hợp nếu GPU/target đủ khả năng. | Có thể xử lý một phần, cần đo CPU và số lượng. | GPU compute không có nghĩa GPU luôn rẻ. |
| Tiếng bụi chân 5–20 hạt, UI nhỏ | Có thể làm nhưng overhead không đáng. | Thường dễ cấu hình, tương thích rộng. | Chọn hệ đơn giản nhất đáp ứng yêu cầu. |
| Hạt tương tác với collision/trigger gameplay của Physics | Không nên là nguồn xác nhận gameplay. | Có những callback/module CPU phù hợp hơn nhưng vẫn cần quy tắc gameplay. | Damage/quest nên được xác nhận bởi controller/hit system. |
| Mưa/tuyết, bụi khối lượng lớn | Có thể tạo lợi ích rõ. | Có thể đủ nếu số hạt không quá lớn. | Đo overdraw và fill rate, không chỉ số hạt. |
| Cần chạy nhiều nền tảng kể cả thiết bị cũ | Cần fallback/kiểm kỹ. | Thường linh hoạt hơn. | Pipeline và graphics API quyết định. |
| 2D pixel art hoặc UI | Có thể dùng trong URP với giới hạn 2D. | Particle System/Sprite/VFX shader thường đơn giản hơn. | VFX Graph không tự biến thành 2D Physics/2D emitter. |

**Shader Graph** chủ yếu mô tả cách bề mặt/particle **được tô màu**, còn VFX Graph mô tả **khi nào tạo hạt, trạng thái hạt biến đổi thế nào và xuất chúng ra sao**. Shader Graph có thể tham gia shading/output trong những workflow tương thích, nhưng hai công cụ không thay thế nhau.

**Timeline/Animator** có thể điều khiển thời điểm gọi hiệu ứng. Chúng không phải giải pháp mô phỏng lượng lớn particle, và không thay thế xác nhận hit của hệ combat.

## 4. Tư duy Graph: luồng xử lý và dữ liệu

Trong VFX Graph, một particle system thường có các Context kết nối thành luồng xử lý:

```mermaid
flowchart LR
    E["Event Context<br/>OnPlay / Impact"]
    S["Spawn<br/>Constant Rate / Single Burst"]
    I["Initialize Particle<br/>position / velocity / lifetime"]
    U["Update Particle<br/>gravity / drag / force"]
    O["Output Particle Quad<br/>size / color / blend"]
    E --> S --> I --> U --> O
```

| Context/khối | Chạy khi nào? | Thuộc tính thường dùng |
| --- | --- | --- |
| **Event** | Khi sự kiện từ component/graph được gửi tới. | Bắt đầu/dừng nguồn phát hoặc khởi tạo burst. |
| **Spawn** | Quyết định **số particle sinh ra** theo thời gian hoặc từng event. | Constant Rate, Single Burst, spawn count. |
| **Initialize Particle** | Chạy tại thời điểm particle được tạo. | `position`, `lifetime`, `velocity`, `size`, `color`. |
| **Update Particle** | Cập nhật particle theo bước mô phỏng. | Lực, drag, vận tốc, collision tùy block. |
| **Output** | Xác định cách particle được render. | Quad/Mesh, alpha/additive blend, shading, texture, color/size over life. |

**Event được gửi từ C# không phải GPU Event.** Sự kiện C# kiểu `VisualEffect.SendEvent("Impact")` dùng để kích hoạt phần Graph phù hợp. **GPU Events** là cơ chế khác: một particle system GPU có thể kích hoạt particle system GPU tiếp theo, ví dụ bụi phát ra khi hạt khác chết hoặc va chạm. Đừng trộn hai đường này rồi mong cùng callback/trật tự như C# event.

### 4.1. Attributes khác Properties

- **Particle Attributes** (như `age`, `lifetime`, `position`, `velocity`, `color`) là trạng thái của **từng hạt**, được xử lý trong Initialize/Update/Output.
- **Graph Properties** trong Blackboard là tham số của **hiệu ứng**, chẳng hạn `SpawnRate`, `BaseSize` hoặc một Texture dùng chung.
- **Exposed Property** có thể được ghi đè trên `VisualEffect` component hoặc từ C# khi type/name khớp.
- **Event Attributes** là payload gửi cùng một event; chỉ dùng khi Graph thực sự đọc payload đó qua Source Attribute thích hợp.

Ví dụ `SpawnRate = 30` là **30 particle/giây theo cơ chế Spawn**, không có nghĩa mỗi hạt có `velocity = 30`.

### 4.2. Capacity là giới hạn mô phỏng, không phải số hạt bắt buộc

Ở Initialize Context, **Capacity** xác định số phần tử tối đa mà hệ cần quản lý; cấu hình thấp có thể khiến lượt spawn vượt giới hạn bị bỏ qua. Cấu hình quá cao có thể tăng bộ nhớ GPU và công việc quản lý.

Ước tính steady-state đơn giản nếu phát đều:

\[
N_{\text{alive}} \approx R_{\text{spawn}} \times T_{\text{lifetime}}.
\]

Ví dụ tốc độ **60 hạt/giây**, lifetime trung bình **2 giây** → khoảng **120 hạt sống đồng thời**, trước khi xét burst, random lifetime, stop, culling và tốc độ mô phỏng. Có thể thử Capacity **256**, không cần đặt 50.000 cho hiệu ứng đó. Với burst 500 hạt đồng thời, capacity cần xét **đỉnh burst**, không chỉ công thức trung bình.

## 5. Thực hành A: tạo hiệu ứng bụi phát liên tục

### 5.1. Chuẩn bị dự án

1. Đảm bảo dự án đã qua **cổng kiểm tra ở mục 2**; không thực hiện demo VFX Graph trong Built-in.
2. Trong **Package Manager**, kiểm Visual Effect Graph đã được cài/được tích hợp với SRP đang dùng.
3. Tạo Scene 3D có Ground, Main Camera, Directional Light và một Empty `DustAnchor`.
4. Trong Project, tạo một **Visual Effect Graph Asset**, ví dụ `DustLoop.vfx`, bằng menu **Assets > Create > Visual Effects > Visual Effect Graph** hoặc menu tương đương của package.
5. Mở Graph bằng double-click; chọn một template tạo **Particle System** hoặc tạo các Context thủ công.
6. Tạo một GameObject `DustVFX`, thêm Component **Visual Effect**, kéo `DustLoop.vfx` vào field **Visual Effect Asset**.
7. Đặt `DustVFX` gần Ground, nằm trong góc nhìn Camera và không nằm sau tường.

Menu tạo Asset và giao diện Graph có thể đổi giữa Unity 2022 LTS/Unity 6. Nếu menu khác, xem **Getting Started của đúng VFX Graph package version**.

### 5.2. Sơ đồ và các tham số gợi ý

```text
OnPlay Event --> Spawn [Constant Rate <- SpawnRate]
                       |
                 Initialize Particle
                 - Set Lifetime: 1.0 .. 2.0 s
                 - Set Position: Sphere/Circle nhỏ quanh gốc
                 - Set Velocity: hướng lên nhẹ + nhiễu
                 - Set Size: 0.08 .. 0.16
                       |
                   Update Particle
                 - Drag hoặc Force nhẹ
                       |
                 Output Particle Quad
                 - Unlit/Transparent
                 - Size/Color over Life
```

**Bước dựng Graph:**

1. Trong Blackboard, tạo **Float Property tên chính xác `SpawnRate`**, đặt giá trị mặc định `30` và bật **Exposed**.
2. Thêm `Spawn` Context, đặt **Constant Rate** block; nối `SpawnRate` vào input **Rate** của block.
3. Đảm bảo Spawn được **OnPlay** kích hoạt theo luồng sự kiện của Graph/template.
4. Trong **Initialize Particle**, đặt **Capacity khoảng 256**, **Set Lifetime** khoảng 1–2 giây và một vùng **Set Position** nhỏ.
5. Thêm **Set Velocity** hướng lên hoặc ngẫu nhiên để nhìn rõ chuyển động. Chọn **World** hoặc **Local Space** có chủ đích như mục 9.
6. Trong **Update Particle**, dùng Drag/Force nhẹ hoặc để hệ tích hợp vị trí theo velocity của particle.
7. Trong **Output Particle Quad**, chọn chế độ Unlit phù hợp; dùng kích thước, màu/alpha theo tuổi để hạt mờ dần. Có thể thêm một texture có quyền sử dụng hợp lệ để tạo khói mềm.
8. Save Graph và quay về Scene. Chỉnh `SpawnRate` của Visual Effect Component, quan sát số lượng hạt.

**Kết quả mong đợi:** có dòng bụi mảnh phát đều, hạt sống khoảng 1–2 giây và biến mất tự nhiên. Nếu không xuất hiện, trước tiên kiểm **Console/Graph Compile**, Component `VisualEffect`, exposed rate, Camera, Material Output và Bounds; chưa nên kết luận GPU không hỗ trợ chỉ từ một Scene chưa cấu hình đúng.

### 5.3. Điều chỉnh không đồng nghĩa tăng chất lượng

| Thay đổi | Tác động dự kiến | Rủi ro |
| --- | --- | --- |
| SpawnRate 30 → 120 | Nhiều hạt trên màn hình hơn. | Capacity/overdraw/GPU simulation tăng. |
| Lifetime 1 s → 4 s | Hạt tồn tại lâu hơn; số alive tăng. | Dễ chạm Capacity; Bounds cần lớn hơn. |
| Size 0.1 → 0.8 | Hạt phủ nhiều pixel hơn. | Fill-rate/overdraw tăng mạnh, dù số hạt không đổi. |
| Additive → Alpha blend | Khói có độ che/đục khác. | Sorting/overdraw và hình ảnh cần kiểm thử. |
| Local → World Space | Hạt có thể giữ vị trí world khi emitter di chuyển. | Sai lựa chọn gây “đuôi hạt” theo emitter hoặc giật khi teleport. |

## 6. Thực hành B: tạo burst theo sự kiện gameplay

Ta tạo **Asset riêng** `ImpactBurst.vfx`, không tái sử dụng graph bụi liên tục, để kiểm hai kiểu phát độc lập.

1. Tạo Graph `ImpactBurst.vfx` và một Particle System gồm **Spawn → Initialize → Update → Output Particle Quad**.
2. Trong Graph, tạo **Event Context tên chính xác `Impact`**; kết nối nó tới đầu vào kích hoạt của Spawn theo UI phiên bản.
3. Trong Spawn, dùng block **Single Burst**, số lượng thử **48 particle**; bảo đảm không có đường OnPlay vô tình kích burst ngay khi tạo đối tượng.
4. Trong Initialize, đặt **Capacity ≥ 48** (ví dụ 128); Lifetime khoảng **0,25–0,6 giây**, Velocity phát tỏa theo nhiều hướng và Size nhỏ.
5. Trong Update, cho các hạt chậm dần bằng Drag/Force nếu cần.
6. Trong Output, chọn Unlit Quad và màu/alpha giảm theo tuổi; dùng hình dạng tia lửa hoặc bụi phù hợp.
7. Tạo GameObject `ImpactVFX` có Component **Visual Effect** trỏ tới `ImpactBurst.vfx`.
8. Từ C#, gửi **`SendEvent("Impact")`** khi **gameplay xác nhận cú chạm**, không gửi mỗi frame.

**Điểm cần phân biệt:** `Single Burst` kiểm số hạt tạo trong một lần kích hoạt phù hợp, còn `Capacity` là giới hạn số hạt sống đồng thời của system. Nếu có ba sự kiện Impact tới nhanh, Capacity 48 có thể không chứa đủ **3 × 48** hạt cùng lúc; hạt mới có thể bị bỏ nếu hết chỗ.

### 6.1. Sự kiện đồ họa không tự xác nhận sát thương

Một hit có thể kích hoạt VFX từ `OnCollisionEnter`, Raycast hoặc hit system. Nhưng **vùng phát VFX** và **quy tắc gây damage** không phải một. Dự án gameplay cần:

- Hit system quyết định mục tiêu hợp lệ, collision layers, cooldown, damage và trạng thái sống/chết.
- Khi hit được xác nhận, hệ combat phát **gameplay event** chứa điểm va chạm và pháp tuyến.
- VFX listener nhận gameplay event, đặt vị trí effect và gọi `SendEvent("Impact")`.
- AudioSource/Camera shake cũng có thể nhận cùng kết quả đã được xác nhận.

**Không dùng “GPU particle đã chạm texture depth” làm bằng chứng trúng đích** cho máu, tiền hoặc network authoritative logic. Depth collision trong VFX Graph thường là **xấp xỉ cho hình ảnh**, phụ thuộc Camera/depth buffer và không cùng hệ với Physics3D/Physics2D.

## 7. Script C# hoàn chỉnh: điều khiển thuộc tính và event

Tạo `VfxGraphLabController.cs`, gắn vào một Empty GameObject, kéo `DustVFX` và `ImpactVFX` vào Inspector. Script dùng **namespace `UnityEngine.VFX`**, chỉ biên dịch khi project có API VFX Graph thích hợp.

```csharp
using UnityEngine;
using UnityEngine.VFX;

public sealed class VfxGraphLabController : MonoBehaviour
{
    [Header("VisualEffect components")]
    [SerializeField] private VisualEffect dustVfx;
    [SerializeField] private VisualEffect impactVfx;
    [SerializeField] private Transform followAnchor;

    [Header("Exposed Float: SpawnRate")]
    [SerializeField, Min(0f)] private float highRate = 60f;
    [SerializeField, Min(0f)] private float lowRate = 12f;
    [SerializeField] private bool startLowQuality;

    private static readonly int SpawnRateId =
        Shader.PropertyToID("SpawnRate");
    private static readonly int ImpactEventId =
        Shader.PropertyToID("Impact");

    private bool lowQuality;
    private bool warnedAboutProperty;

    private void Start()
    {
        lowQuality = startLowQuality;
        ApplySpawnRate();
    }

    private void LateUpdate()
    {
        // Chỉ cập nhật khi demo muốn gắn bụi theo một Transform.
        // World Space: hạt cũ không cần đi theo emitter.
        if (dustVfx != null && followAnchor != null)
            dustVfx.transform.position = followAnchor.position;
    }

    private void ApplySpawnRate()
    {
        if (dustVfx == null || dustVfx.visualEffectAsset == null)
            return;

        if (!dustVfx.HasFloat(SpawnRateId))
        {
            if (!warnedAboutProperty)
            {
                Debug.LogWarning(
                    "Dust Graph thiếu exposed Float 'SpawnRate'.",
                    this);
                warnedAboutProperty = true;
            }
            return;
        }

        dustVfx.SetFloat(
            SpawnRateId, lowQuality ? lowRate : highRate);
    }

    public void SetLowQuality(bool value)
    {
        lowQuality = value;
        ApplySpawnRate();
    }

    public void EmitImpact(Vector3 position, Vector3 normal)
    {
        if (impactVfx == null || impactVfx.visualEffectAsset == null)
            return;

        Vector3 safeNormal =
            normal.sqrMagnitude > 0.0001f ? normal.normalized : Vector3.up;

        impactVfx.transform.SetPositionAndRotation(
            position,
            Quaternion.FromToRotation(Vector3.up, safeNormal));

        // Graph phải có Event Context tên chính xác 'Impact'.
        impactVfx.SendEvent(ImpactEventId);
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12f, 12f, 310f, 155f), GUI.skin.box);

        GUILayout.Label("VFX GRAPH LAB");
        GUILayout.Label("Mode: " + (lowQuality ? "Low" : "High"));

        if (GUILayout.Button("Toggle particle density"))
            SetLowQuality(!lowQuality);

        if (GUILayout.Button("Emit Impact at origin"))
            EmitImpact(Vector3.zero + Vector3.up, Vector3.up);

        GUILayout.EndArea();
    }
}
```

### 7.1. Cách kết nối code với Blackboard

- Trong `DustLoop.vfx`, Property phải là **Float**, tên **`SpawnRate`**, được **Exposed** và thực sự nối vào **Constant Rate/Rate**.
- Trong `ImpactBurst.vfx`, Event Context phải tên **`Impact`**. Đổi tên thành `OnImpact` mà không đổi code sẽ khiến `SendEvent` không kích hoạt đường dự kiến.
- `SetFloat` ghi đè exposed property **cho một VisualEffect component instance**, không thay Asset dùng chung và không thay tất cả instance khác.
- `HasFloat` trả false nếu Property không hợp lệ/khác type hoặc không có khả năng override trên VisualEffect đang dùng. Dựa vào cảnh báo để sửa Graph/Inspector, không tạo thêm Float chỉ trong mã rồi mong Graph tự nhận.
- `Quaternion.FromToRotation` chỉ định trục Up của GameObject tương ứng với normal va chạm; hình dạng/velocity thực tế trong Graph vẫn phải được thiết kế theo hướng đó.
- `LateUpdate` chỉ đồng bộ **vị trí emitter** theo target trong demo, không biến VFX thành đối tượng Physics hay tự tạo collision.

**Lưu ý về nhiều impact đồng thời:** script đặt lại transform của **một** `ImpactVFX` dùng chung. Nếu Graph chạy **Local Space**, các particle còn sống có thể dịch chuyển theo GameObject khi impact mới xảy ra. Với các burst ở vị trí độc lập, thử **World Space** hoặc dùng **pool nhiều VisualEffect component**; nếu cần truyền vị trí riêng theo từng event, dùng `VFXEventAttribute` và Graph đọc payload ở Source Attributes (phần nâng cao).

### 7.2. Khi cần đưa dữ liệu riêng vào event

`VisualEffect.CreateVFXEventAttribute()` tạo payload phù hợp với effect. Các trường có thể đặt bằng `SetFloat`, `SetVector3`… rồi gửi với `SendEvent(nameOrId, payload)`. Tuy nhiên **chỉ gửi dữ liệu từ C# chưa đủ**: Graph phải dùng **Get Attribute (Source)**/cơ chế Source tương ứng trong Initialize để nhận các field đó.

```csharp
// Đoạn minh họa bên trong method có VisualEffect "impactVfx" hợp lệ.
VFXEventAttribute attribute = impactVfx.CreateVFXEventAttribute();
attribute.SetVector3("position", worldHitPosition);
impactVfx.SendEvent("Impact", attribute);
```

Ở ví dụ payload này, `worldHitPosition` là `Vector3` do hit system đưa vào. Graph phải có logic dùng Source `position` và **đồng nhất hệ tọa độ** với World Space. Nếu không, effect vẫn có thể sinh tại vị trí mặc định. Một payload phải được tạo cho đúng VisualEffect component đang nhận event, không tùy tiện tái sử dụng cho một component Graph khác.

## 8. Kết nối một va chạm gameplay với VFX

Ví dụ `VfxCollisionRelay.cs` áp dụng cho **Physics 3D**. Nó gửi sự kiện trình diễn khi Collider hợp lệ chạm đối tượng. Đối với game có luật combat, nên gọi `EmitImpact` **sau khi hit system xác nhận** thay vì gắn logic thẳng vào mọi va chạm.

```csharp
using UnityEngine;

public sealed class VfxCollisionRelay : MonoBehaviour
{
    [SerializeField] private VfxGraphLabController vfx;
    [SerializeField, Min(0f)] private float minRelativeSpeed = 1.5f;
    [SerializeField, Min(0f)] private float minInterval = 0.08f;

    private float nextImpactTime;

    private void OnCollisionEnter(Collision collision)
    {
        if (vfx == null || collision.contactCount == 0)
            return;

        if (collision.relativeVelocity.sqrMagnitude <
            minRelativeSpeed * minRelativeSpeed)
            return;

        if (Time.time < nextImpactTime)
            return;

        ContactPoint contact = collision.GetContact(0);
        nextImpactTime = Time.time + minInterval;

        vfx.EmitImpact(contact.point, contact.normal);
    }
}
```

**Cách thử:** tạo Sphere có **Rigidbody + SphereCollider**, gắn Relay, đặt Cube với BoxCollider phía dưới và thả Sphere. Trên Relay, gán controller `VfxGraphLabController`. Khi Sphere chạm Cube đủ nhanh, event `Impact` được gửi vào VFX.

**Giới hạn:** cùng một vật có thể va chạm nhiều lần và nhiều Collider có thể phát callback khác nhau; `minInterval` chỉ giảm spam cục bộ. Nếu trò chơi có gây damage/thu thập vật phẩm, cần **một nguồn sự kiện có thẩm quyền**, chống trùng theo instance hoặc lượt gameplay. Với Physics 2D dùng `OnCollisionEnter2D` và `Collision2D`, không thay bằng mã 3D này.

## 9. World/Local Space, bounds và culling

### 9.1. Hệ tọa độ mô phỏng

| Space | Hành vi khi emitter di chuyển | Khi phù hợp |
| --- | --- | --- |
| **Local Space** | Vị trí particle phụ thuộc transform của VisualEffect; chuyển GameObject có thể kéo cả đám hạt đang sống. | Hiệu ứng năng lượng bám theo vũ khí, vầng sáng dính lên nhân vật. |
| **World Space** | Particle sau khi sinh thường giữ vị trí trong thế giới dù emitter tiếp tục di chuyển. | Khói để lại phía sau xe, bụi chân, tia lửa va chạm. |

Không có một chế độ đúng cho toàn bộ hệ thống. Một Graph nhiều System có thể có những cấu hình Space khác nhau; phải kiểm ở **Initialize/Update/Output** tương ứng. Khi đổi parent/scale (đặc biệt non-uniform scale), hãy thử lại quỹ đạo hạt.

### 9.2. Bounds quyết định VFX có được render

Unity sử dụng **bounds** của mỗi VFX System để xem Camera có cần xử lý/render hiệu ứng hay không.

- **Bounds quá nhỏ**: Camera cull hiệu ứng dù một số particle vẫn nằm trong frustum → hạt “biến mất” khi quay Camera hoặc rời gốc emitter.
- **Bounds quá lớn**: hiệu ứng vẫn được xét khi hạt thật không còn nhìn thấy → tốn CPU/GPU không cần thiết.
- Chế độ Bounds có thể là **Recorded**, **Automatic** hoặc **Manual** theo phiên bản package/System. Với Manual cần đặt bounding volume bao trùm đường đi dự kiến của hạt.
- **Culling Flags** còn có thể ảnh hưởng việc simulation có tiếp tục khi không thấy; đừng giả định culling chỉ tắt vẽ mà không tác động tới tiến trình hiệu ứng.

Ví dụ hạt bay lên cao **8 m** trong 3 giây, nhưng Manual Bounds chỉ cao 1 m: hạt có thể bị cull dù đang ở trước Camera. Mở **Visual Effect Graph Inspector/Debug/Profiling panel** để xem Bounds/System culling theo UI phiên bản.

### 9.3. Transparent overdraw và camera stacking

Nhiều Quad trong suốt phủ chồng lên cùng một vùng pixel có thể làm GPU nặng dù số draw call rất thấp. Với URP:

- Kiểm **transparent sorting**, Depth Texture, soft particles và các Renderer Features thực sự được bật.
- Nếu có **Camera Stack**, hãy kiểm VFX được render ở Base/Overlay Camera nào và hiện mấy lần.
- Với VR/XR, cần xác nhận khả năng output/sorting, single-pass/multiview và GPU cost của thiết bị cụ thể.

Khi VFX có vẻ tối hoặc biến mất, hãy phân biệt **shader/output blend**, **depth test**, **culling/bounds**, **Camera/Culling Mask** và **pipeline support** trước khi tăng SpawnRate.

## 10. Hiệu năng: GPU simulation không miễn phí

| Nút/thiết lập | Chi phí/rủi ro chính | Cách kiểm |
| --- | --- | --- |
| **SpawnRate × Lifetime** | Số particle sống và khối lượng update. | Ước tính N, xem Statistics/Profiler. |
| **Capacity** | Buffer GPU lớn hơn; quá thấp làm drop spawn. | Xem peak alive và giới hạn overspawn. |
| **Kích thước hạt/alpha** | Nhiều pixel bị tô lại; overdraw/fill-rate. | Giảm size/opacity/number of layers, đo GPU frame. |
| **Collision, turbulence, noise** | Compute/shader work tăng mỗi particle. | Bật/tắt từng block và so GPU time. |
| **Output Lit/Shadows** | Shading/lighting và tương tác pipeline nặng hơn. | So Lit vs Unlit cùng Scene, giữ density cố định. |
| **Bounds quá lớn** | Cull kém hiệu quả. | So visibility/bounds/culling. |
| **Nhiều VisualEffect instances** | Overhead xử lý/cập nhật từng component và trạng thái GPU. | Profile số effect và quản lý vòng đời/pool. |
| **Texture flipbook lớn** | Bộ nhớ texture/bandwidth và lưu trữ. | Xem Memory Profiler/build size, kiểm format nén target. |

### 10.1. Đừng suy FPS chỉ từ số particle

Một hiệu ứng 10.000 hạt nhỏ ít che nhau đôi khi rẻ hơn một hiệu ứng **200 hạt khói rất lớn** phủ gần hết màn hình và có shader phức tạp. Đo:

1. **GPU frame time** nếu công cụ/hardware hỗ trợ.
2. **CPU frame time**, đặc biệt script gửi event/tạo GameObject.
3. **VRAM/RAM** cho particle buffer, texture và RenderTexture.
4. **Độ phân giải/render scale** vì chi phí fill-rate tăng khi số pixel tăng.
5. **Culling** khi Camera quay ra xa, lúc nhiều VFX cùng chạy và lúc tắt hiệu ứng.

**Không đo hiệu năng bình thường khi đang bật Frame Debugger/GPU capture** vì chúng gây overhead. Dùng Profiler trên Development Build khi thích hợp; kết quả cuối nên đối chiếu ở build/thiết bị đích với setting thực tế.

### 10.2. Phép thử A/B có kiểm soát

| Thử nghiệm | Giữ cố định | Chỉ thay đổi | Kết quả cần ghi |
| --- | --- | --- | --- |
| **A: mật độ** | Camera, texture, size, lifetime | SpawnRate 20 ↔ 80 | Alive count, GPU ms, hình ảnh. |
| **B: thời gian sống** | Rate, size, output | Lifetime 1 s ↔ 3 s | Peak alive/capacity, bounds. |
| **C: overdraw** | Particle count, texture | Size 0.1 ↔ 0.5 | GPU ms và vùng phủ màn hình. |
| **D: shading** | Rate/size/lifetime | Lit ↔ Unlit nếu output có hỗ trợ | Shader cost/chất lượng. |
| **E: culling** | Scene và rate | Bounds vừa đủ ↔ quá rộng | GPU cost khi Camera không nhìn thấy VFX. |

Mỗi trường hợp cần **baseline riêng**, không đổi Rate, Texture và shader cùng lúc rồi quy kết nguyên nhân.

## 11. Phương án Particle System dự phòng

Nếu một thiết bị hoặc nền tảng không đáp ứng yêu cầu VFX Graph, người chơi vẫn cần tín hiệu rằng đòn đánh vừa trúng đích. Không nhất thiết hiệu ứng dự phòng phải giống hoàn toàn; nó có thể là **12–30 hạt CPU** hoặc một sprite/quad đơn giản.

### 11.1. Một interface gameplay, hai backend

```mermaid
flowchart LR
    H["Gameplay HitConfirmed<br/>position, normal"]
    R["Visual Feedback Router"]
    V["VFX Graph<br/>VisualEffect.SendEvent"]
    P["Particle System<br/>Emit / Play"]
    H --> R
    R -->|"Dự án/thiết bị đủ điều kiện"| V
    R -->|"Không đủ điều kiện"| P
```

Điểm quan trọng: **gameplay chỉ yêu cầu “EmitImpact”**, không phụ thuộc chi tiết backend. Hệ combat, inventory hoặc quest không được đếm khác đi chỉ vì thiết bị chạy Particle System thay cho VFX Graph.

### 11.2. Script `VfxBackendRouter.cs`

Tạo GameObject `ImpactFeedback`, có hai **child tách biệt**:

- `GpuImpact`: VisualEffect dùng Graph `ImpactBurst.vfx` với Event Context **Impact**.
- `CpuImpact`: ParticleSystem được cấu hình **Emission Rate over Time = 0**, phát hạt qua code. Đặt **Simulation Space = World** để các burst cũ không bị kéo khi phát ở vị trí mới.

```csharp
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.VFX;

public sealed class VfxBackendRouter : MonoBehaviour
{
    [SerializeField] private VisualEffect gpuImpact;
    [SerializeField] private ParticleSystem cpuImpact;
    [SerializeField] private bool forceCpuFallback;
    [SerializeField, Min(1)] private int fallbackCount = 24;

    private static readonly int ImpactEventId =
        Shader.PropertyToID("Impact");

    private bool useGpu;

    private void Awake()
    {
        bool hasGraphicsPrerequisites =
            GraphicsSettings.currentRenderPipeline != null &&
            SystemInfo.supportsComputeShaders &&
            SystemInfo.maxComputeBufferInputsVertex > 0;

        useGpu = !forceCpuFallback &&
                 hasGraphicsPrerequisites &&
                 gpuImpact != null &&
                 gpuImpact.visualEffectAsset != null;

        if (gpuImpact != null)
            gpuImpact.gameObject.SetActive(useGpu);

        if (cpuImpact != null)
            cpuImpact.gameObject.SetActive(!useGpu);

        if (!useGpu && cpuImpact == null)
            Debug.LogWarning(
                "Không có ParticleSystem fallback được gán.", this);
    }

    public void EmitImpact(Vector3 point, Vector3 normal)
    {
        Vector3 direction = normal.sqrMagnitude > 0.0001f
            ? normal.normalized : Vector3.up;

        Quaternion rotation =
            Quaternion.FromToRotation(Vector3.up, direction);

        if (useGpu)
        {
            gpuImpact.transform.SetPositionAndRotation(point, rotation);
            gpuImpact.SendEvent(ImpactEventId);
        }
        else if (cpuImpact != null)
        {
            cpuImpact.transform.SetPositionAndRotation(point, rotation);
            cpuImpact.Emit(fallbackCount);
        }
    }
}
```

**Cảnh báo về cổng kỹ thuật trong script:** `GraphicsSettings.currentRenderPipeline != null` chỉ phân biệt **đang có SRP** so với Built-in, **không chứng minh SRP đó là URP/HDRP hỗ trợ VFX Graph**. `supportsComputeShaders` và `maxComputeBufferInputsVertex` cũng **chưa chứng minh** mọi output/graphics API chạy được. Vì vậy:

1. Chỉ bật nhánh GPU cho **Build Target/pipeline đã được xác minh** trong bảng tương thích và bằng build thử.
2. Trên target không hỗ trợ, dùng **forceCpuFallback**, lựa chọn Prefab/build configuration phù hợp, hoặc loại bỏ asset/backend VFX Graph khỏi target nếu pipeline/package không cho build.
3. Nếu một target **không thể biên dịch hoặc đóng gói VFX Graph**, **runtime if-check không cứu được build**; cần định nghĩa assembly, mã theo platform hoặc phân nhánh nội dung ở cấp build.
4. Chỉ dùng script này khi hai GameObject GPU/CPU là **child riêng**, không phải cùng GameObject với router; nếu không, `SetActive` có thể tự vô hiệu hóa script chủ.
5. Để nhiều burst tồn tại độc lập trong Local Space, cần **pool nhiều VisualEffect/ParticleSystem instances** hoặc truyền event payload riêng; demo sử dụng World Space và một emitter để đơn giản hóa.

**Đừng nhầm “fallback đã kích hoạt” với “mức chất lượng thấp hơn”.** Có thiết bị hỗ trợ VFX Graph nhưng GPU quá yếu để chạy hiệu ứng lớn; nên có cả chính sách **quality tier** (giảm density/size/output) và **compatibility fallback** (thay backend).

## 12. VFX Graph, Physics, Scene và object pooling

### 12.1. Vòng đời Scene

Một VisualEffect Component tham chiếu tới **VFX Asset**, Graph có thể tham chiếu Texture/Mesh/Shader. Khi tải Scene hoặc Prefab qua Addressables, bảo đảm **asset và dependency còn sống** trong khi effect đang dùng. Khi trả VFX instance về pool:

- Dừng/khởi tạo lại trạng thái hiệu ứng theo hợp đồng pool; kiểm tra behavior của `Stop()`, `Play()` hoặc `Reinit()` trong phiên bản đang dùng.
- Không giả định `Stop()` tự hủy mọi particle đang sống ngay tức khắc: việc dừng phát và xử lý particle hiện tại có thể khác với reset toàn bộ hệ.
- Reset position/rotation, exposed properties đã bị override, event callback/trạng thái gameplay của lượt thuê cũ.
- Đảm bảo không có callback đến muộn làm event phát ở vị trí **lượt thuê mới**.
- Giữ asset handle (nếu tải qua Addressables) tới khi không còn active/inactive instance phụ thuộc nó.

### 12.2. Cùng một gameplay event có thể kích hoạt nhiều feedback

```text
Combat / Physics xác nhận HitConfirmed
        |
        +-- Damage / Health (gameplay)
        +-- Impact VFX (VFX Graph hoặc fallback)
        +-- Impact SFX (AudioSource / Mixer)
        +-- Camera impulse (Cinemachine hoặc camera system)
        +-- HUD feedback / Quest event
```

VFX là **consumer của kết quả**, không phải owner của quyết định damage. Cách này cho phép bạn thay VFX Graph bằng CPU Particle System trên thiết bị yếu mà vẫn giữ hành vi gameplay, C# events và tiến độ nhiệm vụ nhất quán.

## 13. Kiểm thử tương thích và kết quả trên thiết bị đích

Trong một Scene thử nghiệm, hãy kiểm:

| Kịch bản | Kết quả mong đợi | Nếu sai, kiểm tra |
| --- | --- | --- |
| Dự án Built-in chỉ có ParticleSystem. | Không cố dùng VFX Graph; fallback có thể trình diễn. | Graphics/Quality pipeline và đường content. |
| URP + GPU hỗ trợ compute + Graph đã compile. | DustLoop xuất hiện khi SpawnRate > 0. | Camera, Component, event OnPlay, Output, Bounds. |
| Graph có Float `SpawnRate` nhưng không Exposed. | `HasFloat` có thể trả false, code cảnh báo; override không hoạt động. | Blackboard property và cờ Exposed. |
| `SendEvent("Impact")` nhưng Event Context tên `OnImpact`. | Không kích hoạt burst theo sự kiện mong muốn. | Tên event **khớp chính xác**. |
| Phát 3 burst nhanh với Capacity thấp. | Có thể drop particle mới khi hết capacity. | Peak alive, Capacity, Lifetime. |
| Di chuyển emitter dùng Local Space. | Các particle sống có thể chuyển động theo emitter. | Simulation Space và parent transform. |
| Camera quay khỏi vùng Bounds nhỏ. | Một phần effect có thể bị cull không đúng. | Bounds Setting Mode/Culling Flags. |
| Đặt khói lớn che kín Camera. | GPU ms có thể tăng mạnh dù draw calls ít. | Overdraw, size, shading, GPU profiler. |
| Chạy trên máy mobile với API không được VFX Graph hỗ trợ. | Không dùng nhánh VFX Graph; fallback được hiển thị nếu build hỗ trợ nó. | Graphics API, feature table, build configuration. |
| Gọi gameplay HitConfirmed, tắt hoàn toàn VFX. | Damage/quest vẫn đúng, chỉ mất feedback hình ảnh. | Ranh giới gameplay và presentation. |

**Ghi số liệu thực tế** từ ít nhất một desktop/thiết bị đích:

| Cấu hình | Target/API | GPU frame (ms) | CPU frame (ms) | Memory | Hình ảnh |
| --- | --- | ---: | ---: | --- | --- |
| Không có effect | … | … | … | … | Baseline |
| VFX Graph high density | … | … | … | … | Có drop/overdraw? |
| VFX Graph low density | … | … | … | … | Chất lượng còn đủ? |
| ParticleSystem fallback | … | … | … | … | Có phù hợp gameplay? |

Các ô **…** phải được thay bằng số đo của dự án, không phải số benchmark mặc định của Unity. Khi module GPU profiler không hỗ trợ API/hardware cụ thể, dùng profiler/capture phù hợp thay vì ước đoán milliseconds từ số hạt.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không có tùy chọn tạo VFX Graph. | Chưa cài package, không tương thích Editor/SRP. | Package Manager, phiên bản VFX Graph và URP/HDRP. |
| Graph chạy Editor nhưng build không xuất hạt. | Graphics API/thiết bị không hỗ trợ compute/SSBO, pipeline target khác. | Bảng tương thích + `SystemInfo` trên thiết bị; build logs. |
| VFX Graph không xuất trong Built-in. | Built-in không hỗ trợ hệ VFX Graph. | Dùng Particle System hoặc migration pipeline có kế hoạch. |
| Graph đỏ/compile error. | Node/context không tương thích, asset/package bị lệch. | Console/Graph Inspector, API theo phiên bản. |
| Không có bụi dù Rate > 0. | Spawn chưa OnPlay, Initialize/Output chưa nối, Camera không thấy, Bounds. | Sơ đồ Event → Spawn → Initialize → Output. |
| `HasFloat("SpawnRate")` false. | Property không exposed, sai tên hoặc sai type. | Blackboard và Inspector; tên có phân biệt chữ hoa/thường. |
| Bấm Impact không thấy burst. | Event Context sai tên hoặc không nối Single Burst, capacity thấp. | Kiểm `Impact`, Spawn và Console. |
| Hạt biến mất khi quay Camera. | Bounds quá nhỏ hoặc culling flags không phù hợp. | Debug Bounds/Culling trong VFX Graph. |
| Hạt di chuyển theo người chơi dù lẽ ra ở lại. | Đang dùng Local Space. | Đổi Space sang World hoặc tách hệ phù hợp. |
| Hạt trông như hình vuông lớn, GPU lag. | Quad size/texture/alpha quá lớn, overdraw. | Giảm kích thước phủ pixel, số hạt, shading. |
| VFX đi xuyên vật thể nhưng Physics hoạt động. | Particle collision hình ảnh không phải Physics gameplay; thiếu depth/collision block. | Thiết kế collision phù hợp VFX, damage vẫn qua hit system. |
| Burst mới làm particle cũ nhảy sang vị trí khác. | Dùng một emitter Local Space rồi đổi transform liên tục. | World Space, event payload hoặc pool emitters. |
| CPU profiler nhẹ nhưng FPS thấp. | GPU compute/overdraw/shader cost cao. | GPU profiling trên target, giảm density/size. |
| Fallback không chạy. | Chưa gán CPU ParticleSystem, GameObject chung bị disable, Emission/Renderer sai. | Hierarchy child riêng, `Emit`, Camera và Collider/Layer. |
| Giảm SpawnRate nhưng RAM GPU không đổi đáng kể. | Capacity/buffer vẫn giữ nguyên. | Kiểm Capacity, effect instances và memory snapshot. |
| Khi trả pool hiệu ứng phát lại sai trạng thái. | Exposed overrides, timers hoặc particle buffer chưa reset. | Play/Stop/Reinit, Prepare/Despawn contract và ownership. |

**Thứ tự debug đề xuất:** **Pipeline/Package → Player GPU/API → Graph compile → Event/Spawn → Initialize/Output → Exposed properties → Bounds/Camera → Profiler → fallback**. Đừng tăng Capacity để sửa một event bị đặt sai tên hoặc đổi Shader chỉ vì hệ chưa được OnPlay.

## 15. Bài tập tự kiểm tra

Hãy giải độc lập từng tình huống trước khi xem đáp án.

### Bài 1 — Tương thích

Một dự án dùng Built-in Render Pipeline cần tia lửa từ một đòn đánh trên nhiều thiết bị cũ. Đội ngũ muốn thêm VFX Graph mà không đổi pipeline. Có hợp lý không? Hãy chọn giải pháp tối thiểu.

### Bài 2 — GPU support

Trong build Android, `SystemInfo.supportsComputeShaders` trả true nhưng VFX Graph không hiển thị. Vì sao vẫn chưa đủ để kết luận “Unity bị lỗi”? Hãy nêu ba thứ khác cần xác nhận.

### Bài 3 — Event và Property

Graph có Property `SpawnRate`, code gọi `SetFloat("SpawnRate", 50)`, nhưng graph đang nối một hằng số `10` vào Constant Rate. Có thay đổi mật độ không? Phải sửa Graph thế nào?

### Bài 4 — Tính capacity

Một effect sinh **80 particle/giây**, lifetime **1,5 giây**, không có burst và trạng thái ổn định. Ước tính số alive. Nếu muốn 3 burst mỗi burst 60 hạt cùng lúc, việc chọn Capacity 128 có luôn đủ không?

### Bài 5 — Local và World Space

Một xe chạy nhanh để lại khói. Hiện tại toàn bộ đám khói cũ kéo theo xe khi xe rẽ. Bạn kiểm tra mục nào trong VFX Graph trước tiên?

### Bài 6 — GPU overdraw

Bạn giảm SpawnRate từ 500 xuống 100 nhưng GPU time chỉ giảm ít. Hạt đều là Quad lớn, phủ gần toàn màn hình. Nêu ít nhất ba yếu tố cần xem ngoài số hạt.

### Bài 7 — Bounds

Một effect bay lên 10 m nhưng Manual Bounds chỉ cao 2 m. Triệu chứng có thể xảy ra là gì? Vì sao đặt Bounds rộng 1000 m không phải giải pháp tối ưu?

### Bài 8 — Gameplay event

Trong game online, client thấy particle đã chạm người chơi khác và gửi yêu cầu trừ HP dựa trên callback đồ họa. Có an toàn không? Hệ nào nên quyết định hit?

### Bài 9 — Fallback

Một target không build được VFX Graph do thiếu hỗ trợ pipeline/API. Thêm `if (!supportsComputeShaders)` ở `Start()` có giải quyết vấn đề build không? Vì sao?

### Bài 10 — Đổi Scene

Một Prefab chứa VisualEffect được tải bằng Addressables và trả về pool, nhưng pool owner release handle Asset sau khi trả clone đầu tiên. Có nguy cơ gì? Việc trả object về pool tương đương giải phóng Asset không?

### Tự đối chiếu

1. **Bài 1:** Không. Built-in không hỗ trợ VFX Graph chính thức; dùng Particle System/Sprite/Shader đơn giản. Chỉ migrate pipeline nếu có lý do và kiểm soát tác động toàn dự án.
2. **Bài 2:** Còn cần SSBO/buffer support, graphics API (OpenGL ES không được hỗ trợ), URP/HDRP package và version, output/format của effect, và xác minh build trên GPU thật.
3. **Bài 3:** Không thay đổi nếu Graph không dùng exposed property đó. Nối Blackboard Float `SpawnRate` đã Exposed vào input Rate của Constant Rate.
4. **Bài 4:** Khoảng **80 × 1,5 = 120 alive**. Ba burst 60 có thể tạo **180 hạt** cùng lúc, chưa kể particle cũ; Capacity 128 có thể làm rơi spawn.
5. **Bài 5:** Kiểm System Simulation Space. Với khói cần nằm lại trong thế giới, thử **World Space**, đồng thời xem parent và velocity.
6. **Bài 6:** Kích thước Quad/vùng phủ pixel, alpha overdraw, Output shader Lit/Unlit, texture sampling, GPU compute/collision, render scale và số hệ khác trong Scene.
7. **Bài 7:** Hạt biến mất/bị cull dù vẫn nhìn thấy một phần. Bounds quá rộng làm hệ ít bị cull, tốn công việc GPU/CPU ngoài frustum.
8. **Bài 8:** Không. Hit system hoặc server có thẩm quyền xác nhận collision, range, cooldown và damage; VFX chỉ trình diễn kết quả.
9. **Bài 9:** Không. Runtime gate chỉ chạy **sau khi build khởi tạo được**; target không biên dịch/đóng gói VFX phải có nhánh content/assembly/build hỗ trợ riêng.
10. **Bài 10:** Clone active/inactive vẫn phụ thuộc texture/material/mesh; release handle quá sớm có thể làm dependency bị unload. `pool.Release` không tự giảm Addressables reference count.

## 16. Checklist triển khai và tài liệu tham khảo

- [ ] Đã xác định **Unity Editor, URP/HDRP, VFX Graph package version** và cấu hình Quality/Graphics.
- [ ] Đã đối chiếu **graphics API**, compute shader/SSBO support và platform table; không dựa vào Editor PC.
- [ ] Built-in/thiết bị không đáp ứng có đường **Particle System hoặc sprite fallback** phù hợp.
- [ ] Chỉ dùng VFX Graph cho hiệu ứng mà GPU simulation mang lại lợi ích rõ ràng.
- [ ] Graph có đường **Event → Spawn → Initialize → Update/Output**, không thiếu Context hoặc event kích hoạt.
- [ ] Exposed properties có **tên/type chính xác** và được nối tới block; `SetFloat` không chỉ thay tham số “trang trí”.
- [ ] Burst/Constant Rate có **Capacity** dựa trên peak alive và test các event dồn.
- [ ] World/Local Space phù hợp chuyển động emitter, đặc biệt khi tái sử dụng emitter/pool.
- [ ] Bounds và culling flags được kiểm chứng khi Camera quay, effect bay xa hoặc ra khỏi frustum.
- [ ] Gameplay xác nhận hit/collision/damage, VFX chỉ nhận sự kiện trình diễn.
- [ ] Có chính sách giới hạn số effect active, particle density, quad size/overdraw và texture memory.
- [ ] VFX asset/dependency chưa bị release khi vẫn còn instance active/inactive trong pool.
- [ ] Test hiệu ứng ở **low/high quality** và **fallback**, kể cả khi Time.timeScale thay đổi nếu game có Pause.
- [ ] Profiler đo CPU/GPU/Memory trên **Player build/thiết bị đích**, không chỉ Game view Editor.
- [ ] Đã thử bật/tắt Scene, chuyển Camera, làm nhiều impact cùng lúc và kiểm lỗi Graph ở build.

### Nguồn chính thức để đối chiếu theo phiên bản

- [Unity Visual Effect Graph 17.6 — Requirements and compatibility](https://docs.unity.cn/Packages/com.unity.visualeffectgraph@17.6/manual/System-Requirements.html).
- [Unity Visual Effect Graph 17.6 — Getting started](https://docs.unity.cn/Packages/com.unity.visualeffectgraph@17.6/manual/GettingStarted.html).
- [Unity Visual Effect Graph 17.6 — Graph logic and contexts](https://docs.unity.cn/Packages/com.unity.visualeffectgraph@17.6/manual/GraphLogicAndPhilosophy.html).
- [Unity Visual Effect Graph 17.6 — Initialize/Capacity](https://docs.unity.cn/Packages/com.unity.visualeffectgraph@17.6/manual/Context-Initialize.html).
- [Unity Visual Effect Graph 17.6 — Bounds and culling](https://docs.unity.cn/Packages/com.unity.visualeffectgraph@17.6/manual/visual-effect-bounds.html).
- [Unity 6 — VisualEffect.SendEvent](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/vfx/visualeffect/sendevent).
- [Unity 6 — VisualEffect.HasFloat](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/vfx/visualeffect/hasfloat).
- [Unity 6 — VisualEffect.SetFloat](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/vfx/visualeffect/setfloat).
- [Unity 6 — Render pipeline feature comparison](https://docs.unity.com/en-us/engine/6000.3/manual/render-pipelines/choose-a-render-pipeline/feature-comparison).

**Ghi nhớ:** VFX Graph là một công cụ mạnh để mô phỏng và render particle trên **GPU**, nhưng chỉ là lựa chọn đúng khi **pipeline, graphics API, phần cứng, tính năng graph và ngân sách thiết bị đích** đều phù hợp. Tổ chức Event/Spawn/Initialize/Update/Output rõ ràng, gắn hiệu ứng vào sự kiện gameplay đã xác nhận, kiểm Bounds/Capacity và đo overdraw thực tế sẽ cho hiệu ứng đẹp mà không phá vỡ tính đúng của trò chơi.

Trong GAME_UNITY, quy trình đáng tin cậy là **xác minh tương thích → tạo hiệu ứng nhỏ → kết nối C# → kiểm tra culling/hiệu năng → thử build target → giữ fallback hợp lý**. Khi một nền tảng không hỗ trợ VFX Graph, trò chơi vẫn có thể giữ phản hồi hình ảnh và gameplay nhất quán bằng một backend đơn giản hơn.
