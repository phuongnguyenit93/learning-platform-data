# Sử dụng Shader Graph cho hiệu ứng vật liệu trực quan

> **Chương:** Vật liệu và shader  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, viết hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một khiên năng lượng có thể phát sáng mạnh ở mép nhìn, dao động nhẹ theo thời gian và lóe sáng khi nhận sát thương. Nếu chỉ đổi màu của một Material trong Inspector, ta khó mô tả được cả ba hiệu ứng. **Shader Graph** cho phép tạo phép tính trên bề mặt vật thể bằng các **node trực quan**, nối dữ liệu từ texture, UV, hướng nhìn, thời gian và tham số gameplay tới đầu ra màu/độ trong suốt/phát sáng của shader.

Bài học xây dựng một **URP Lit Shader Graph cho khiên năng lượng**, điều khiển một tham số bằng C# và mở rộng thành hiệu ứng **tan biến (dissolve)**. Trọng tâm không chỉ là “kéo node để trông đẹp”, mà là hiểu **dữ liệu đi đâu, render pipeline hỗ trợ gì, cách nhiều vật thể chia sẻ material và khi nào shader gây chi phí GPU đáng kể**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **Shader**, **Shader Graph**, **Material**, **Renderer** và **Material Property**.
2. Chuẩn bị Shader Graph đúng với URP, tránh dùng shader target không tương thích pipeline đang chạy.
3. Tạo các property có tên/reference rõ ràng để artist chỉnh trong Material và C# truy cập khi runtime.
4. Nối node `Fresnel Effect`, `Normal Vector`, `View Direction`, `Time`, `Sine` và các phép toán để tạo hiệu ứng viền sáng dao động.
5. Sử dụng **HDR Color/Emission**, **Alpha** và chế độ **Transparent** có ý thức về giới hạn render.
6. Điều khiển hiệu ứng trúng đòn bằng `MaterialPropertyBlock`, không vô tình tạo material instance cho mỗi lần đổi tham số.
7. Thiết kế biến thể dissolve bằng `Simple Noise` và **Alpha Clipping**, phân biệt cutout với alpha blending.
8. Debug material màu hồng, graph không cập nhật, shader property sai tên, vật thể bị sort sai và hiệu năng GPU kém.
9. Đánh giá kết quả trên scene thật và bản build thiết bị đích bằng Profiler/Frame Debugger.

## 2. Mối quan hệ giữa Shader Graph và Material

### 2.1. Năm khái niệm phải tách biệt

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Shader Graph asset** | Tài liệu node mô tả cách tính shader; Unity biên dịch thành shader tương thích target. | `SG_EnergyShield.shadergraph` |
| **Shader** | Chương trình/lộ trình render xử lý màu, bề mặt và các phép tính trên GPU. | Shader do graph sinh ra cho URP. |
| **Material** | Tài sản tham chiếu shader và lưu các giá trị property của shader. | `MAT_EnergyShield.mat` |
| **Renderer** | Component đưa mesh/sprite và material vào quá trình kết xuất. | `MeshRenderer` của Sphere. |
| **Property override** | Giá trị thay đổi trên material hoặc theo Renderer tại runtime. | `_HitBoost = 1.5` trong lúc trúng đòn. |

Một Material có thể được gán cho nhiều Renderer. Đổi **asset Material dùng chung** sẽ làm nhiều đối tượng thay đổi cùng lúc. Còn một Renderer có thể có giá trị property khác với Renderer khác thông qua cơ chế override phù hợp.

```mermaid
flowchart LR
    G["Shader Graph: node + target URP"] --> S["Shader được biên dịch"]
    S --> M["Material: màu, tốc độ, độ trong suốt"]
    M --> R1["Renderer: Khiên A"]
    M --> R2["Renderer: Khiên B"]
    C["C# MaterialPropertyBlock"] --> R1
    R1 --> O["Hiệu ứng khiên A khác khiên B"]
```

**Đường đi shader không thay thế gameplay:** Shader Graph chủ yếu quyết định dữ liệu được render như thế nào. Nó không tự trừ máu, tạo sát thương vật lý hay kiểm soát collider. C# gameplay phát sự kiện trúng đòn; renderer dùng sự kiện ấy để thay đổi màu/độ sáng.

### 2.2. Node, port và Master Stack

- **Node:** một phép toán/nguồn dữ liệu, như `Multiply`, `Lerp`, `Fresnel Effect`, `Sample Texture 2D`.
- **Port:** điểm nhận hoặc xuất dữ liệu; màu thường là Vector3/Vector4, scalar là Float/Vector1, UV thường là Vector2.
- **Edge:** dây nối từ output port tới input port; kiểu dữ liệu phải tương thích.
- **Blackboard:** nơi tạo các property như màu, texture và số cho artist chỉnh.
- **Graph Inspector:** nơi chỉnh target, Surface Type, Blend Mode, Alpha Clipping và các tùy chọn được phiên bản Shader Graph hỗ trợ.
- **Master Stack / Fragment blocks:** nơi gửi kết quả tính toán vào shader, như Base Color, Emission, Alpha và Alpha Clip Threshold.

Một số tên menu/port thay đổi giữa các bản Unity/Shader Graph. Quan trọng là **vai trò** và luồng dữ liệu; hãy chọn target và block thực sự có trong phiên bản package của dự án.

## 3. Chuẩn bị dự án và render pipeline

### 3.1. Shader Graph chạy ở đâu?

Bài thực hành dùng **URP**:

1. Trong **Window → Package Manager**, kiểm tra **Universal RP** (`com.unity.render-pipelines.universal`) và khả năng sử dụng Shader Graph tương ứng đã có.
2. Trong **Edit → Project Settings → Graphics**, kiểm tra URP Pipeline Asset mặc định. Nếu **Quality Settings** có Render Pipeline Asset override, xác nhận quality level đang chạy cũng dùng URP phù hợp.
3. Tạo một scene 3D nhỏ có Camera, Directional Light và Sphere.
4. Đảm bảo Material đang dùng Shader Graph target **URP Lit**; một graph target HDRP không tự động hoạt động trên URP.
5. Mở **Game view** để kiểm tra shader khi Play, sau đó thử thêm một player build.

**Built-in, URP và HDRP không phải ba quality preset hoán đổi tùy tiện.** Tùy phiên bản, Shader Graph có thể cung cấp nhiều target, nhưng node và khả năng render có thể khác. Hướng dẫn dưới đây sử dụng **URP Lit Graph** và không yêu cầu tự viết HLSL.

### 3.2. Tổ chức asset dễ bảo trì

Bố cục minh họa:

```text
Assets/
└── Game/
    ├── Shaders/
    │   └── SG_EnergyShield.shadergraph
    ├── Materials/
    │   └── MAT_EnergyShield.mat
    ├── Scripts/
    │   └── ShieldHitPulse.cs
    ├── Prefabs/
    │   └── ShieldSphere.prefab
    └── Scenes/
        └── ShaderGraphLab.unity
```

Đây là **đề xuất tổ chức**, không phải cấu trúc mặc định bắt buộc. Cách đặt tên cho biết asset nào là graph, material, script, prefab và scene; hữu ích khi nhiều artist/programmer cùng sửa một hiệu ứng.

## 4. Bản thiết kế hiệu ứng khiên năng lượng

Ta dùng một mesh Sphere làm khiên bao quanh nhân vật. Kết quả mong muốn:

- Phần giữa khiên **trong suốt**, mép nhìn thấy rõ hơn.
- Mép khiên **phát sáng xanh** nhờ Emission.
- Độ sáng dao động theo thời gian, không phụ thuộc vào frame rate của script.
- Khi gọi C# `TriggerHit()`, khiên lóe sáng rồi giảm về độ sáng ban đầu.
- Hai khiên dùng cùng Material nhưng có thể lóe sáng **độc lập**.

### 4.1. Các property cần khai báo

Trong Blackboard của `SG_EnergyShield`, tạo các property theo bảng. Đặt trường **Reference** đúng chuỗi, phân biệt chữ hoa/chữ thường:

| Property | Type | Reference | Giá trị gợi ý |
| --- | --- | --- | --- |
| Base Tint | Color | `_BaseTint` | Xanh dương sẫm, giá trị RGB thường. |
| Glow Color | Color, bật **HDR** | `_GlowColor` | Xanh cyan, cường độ HDR phù hợp, ví dụ 2–4 lần màu cơ sở. |
| Edge Power | Float | `_EdgePower` | `3` |
| Pulse Speed | Float | `_PulseSpeed` | `2` |
| Pulse Strength | Float | `_PulseStrength` | `0.5` |
| Base Alpha | Float | `_BaseAlpha` | `0.08` |
| Edge Alpha | Float | `_EdgeAlpha` | `0.65` |
| Hit Boost | Float | `_HitBoost` | `0` |

Đánh dấu **Exposed** cho những property cần chỉnh từ Inspector của Material. Những giá trị màu nên được preview trong shader và kiểm tra lại trên màn hình thật.

Với các property độ trong suốt, dùng một miền có ý nghĩa **[0, 1]**; nếu UI Shader Graph hỗ trợ **Slider/Range**, đặt Min/Max tương ứng. `_HitBoost` có thể lớn hơn 1 khi trúng đòn; giá trị âm không có ý nghĩa trong ví dụ.

### 4.2. Ý nghĩa của những con số

`_EdgePower` không phải đơn vị ánh sáng vật lý: nó làm đường Fresnel **mỏng hoặc dày**. `_PulseSpeed` là hệ số nhân thời gian của shader; `_PulseStrength` điều chỉnh mức dao động. `_BaseAlpha` quyết định độ rõ của vùng giữa; `_EdgeAlpha` quyết định mức nổi bật ở mép.

Khi phân quyền chỉnh sửa, artist nên chỉnh **các thông số thẩm mỹ** trên Material trước, còn programmer giữ công thức và tên Reference ổn định để gameplay không bị gãy sau khi đổi graph.

## 5. Bước 1 — Tạo URP Lit Shader Graph

1. Trong Project, dùng **Assets → Create → Shader Graph** và chọn **URP Lit Shader Graph** hoặc **Lit Shader Graph với Target = Universal** theo phiên bản Editor.
2. Đặt tên `SG_EnergyShield` và mở Shader Graph Editor.
3. Trong **Graph Inspector**, kiểm tra **Active Targets** có **Universal / Lit** tương thích URP.
4. Chọn **Surface Type = Transparent** để khiên cho phép nhìn xuyên qua.
5. Chọn kiểu blend alpha thông thường (ví dụ **Alpha**) để minh họa; bật tùy chọn hai mặt nếu khiên cần thấy mặt trong. Tên field có thể là **Render Face = Both** hoặc tùy chọn tương đương theo phiên bản.
6. **Tắt Alpha Clipping** trong graph khiên trong suốt của bài thực hành. Dissolve cutout sẽ làm ở phần 10 bằng một graph/biến thể riêng.
7. Tạo các property ở mục 4.1 và kiểm tra tên Reference trước khi nối node.

**Lưu ý:** URP Lit Shader Graph phụ thuộc Graph Inspector/Target để có đúng các **Fragment blocks**. Với Lit target, cần các block như **Base Color**, **Emission** và **Alpha**. Nếu đang dùng Unlit target và không thấy Emission, đừng cố tìm tên port giống Lit: hãy kiểm tra target trước.

### 5.1. Transparent không đồng nghĩa “không tốn GPU”

Vật thể Transparent có thể cần alpha blending và có **overdraw**: cùng một pixel bị tô nhiều lần khi nhiều lớp khiên/sprite chồng lên nhau. Cấu hình ghi depth, nhận bóng, sorting và khả năng render trong pipeline phụ thuộc target và renderer.

Để bắt đầu đo, dùng **một Sphere** duy nhất. Sau khi hiệu ứng đúng mới thử tạo 10–50 instance và quan sát chi phí GPU khi chúng chồng lên nhau.

## 6. Bước 2 — Tạo viền Fresnel theo hướng nhìn

### 6.1. Vì sao Fresnel tạo cảm giác “màng năng lượng”?

Hiệu ứng Fresnel thường mạnh hơn khi bề mặt nhìn **gần như lướt ngang** so với nhìn thẳng vào bề mặt. Với Sphere, những điểm gần mép hình nhìn thấy có góc giữa pháp tuyến bề mặt và hướng nhìn lớn hơn, nên viền sáng hiện rõ.

Sử dụng các node:

1. **`Normal Vector`**, chọn **Space = World**.
2. **`View Direction`**, chọn **Space = World**.
3. **`Fresnel Effect`**, nối hai node trên lần lượt vào Normal và View Dir; nối property `_EdgePower` vào Power.
4. Đặt output của Fresnel Effect là **`F`**, một giá trị gần 0 ở vùng mặt nhìn trực diện và cao hơn gần mép.

Mô hình gần đúng:

\[
F = \left(1 - \operatorname{saturate}(\mathbf{N}\cdot\mathbf{V})\right)^{p}
\]

Trong đó \(\mathbf{N}\) là normal, \(\mathbf{V}\) là hướng nhìn và \(p = \_EdgePower\). Bạn không bắt buộc tự tạo chuỗi Dot Product/One Minus/Power nếu đã dùng node **Fresnel Effect**.

### 6.2. Nối Fresnel vào Alpha

Tạo các node:

- **Multiply:** `F × _EdgeAlpha`.
- **Add:** kết quả + `_BaseAlpha`.
- **Saturate:** giới hạn vào [0, 1].
- Nối kết quả vào **Fragment / Alpha**.

Công thức:

\[
\alpha = \operatorname{saturate}(\_BaseAlpha + F \times \_EdgeAlpha)
\]

Nối property `_BaseTint` vào **Base Color**. Bạn đang tạo một bề mặt xuyên thấu ở trung tâm, đậm hơn ở rìa; nó chưa cần bloom để đọc được hình dạng.

**Nếu không nhìn xuyên qua Sphere**, kiểm tra Surface Type đã là Transparent và Alpha có kết nối đúng. Chỉ dùng Color có kênh A nhỏ nhưng không nối vào Alpha **không bảo đảm** graph tự dùng kênh alpha bạn mong muốn.

## 7. Bước 3 — Dao động độ sáng bằng Time và Sine

Shader có thể tính một giá trị dao động liên tục từ thời gian, thay vì C# gọi `SetFloat` mỗi frame chỉ để tạo sóng đơn giản.

### 7.1. Chuỗi node

Tạo và nối:

```text
Time (cổng Time)
   → Multiply với _PulseSpeed
   → Sine                         // miền -1..1
   → Multiply với 0.5
   → Add 0.5                      // Pulse01, miền 0..1
   → Multiply với _PulseStrength
   → Add 1                        // PulseFactor
```

Công thức:

\[
P(t) = \frac{\sin(t \cdot \_PulseSpeed) + 1}{2}
\]

\[
\operatorname{PulseFactor}(t) = 1 + P(t)\cdot\_PulseStrength
\]

Ví dụ khi `_PulseStrength = 0.5`, hệ số sáng dao động khoảng **1.0 đến 1.5**. Tốc độ cao làm viền nhấp nháy nhanh hơn; đừng chọn tần số quá cao gây mất tập trung hoặc ảnh hưởng accessibility.

### 7.2. Ghép thành Emission

Tạo thêm:

- **Multiply:** `F × PulseFactor`.
- **Add:** `1 + _HitBoost`.
- **Multiply:** nhân kết quả trước với `(1 + _HitBoost)`.
- **Multiply:** nhân toàn bộ với `_GlowColor`.
- Nối output cuối vào **Fragment / Emission**.

Đường tính toán tương đương:

\[
E = \_GlowColor \times F \times
    \operatorname{PulseFactor}(t) \times
    (1 + \_HitBoost)
\]

Khi `_HitBoost = 0`, khiên phát sáng theo Fresnel và Pulse. Khi `_HitBoost` tăng, cường độ viền tăng nhưng **công thức Fresnel và Alpha không đổi**, giúp hiệu ứng khiên giữ hình dáng ổn định khi trúng đòn.

### 7.3. Phát sáng thực sự khác giá trị Emission cao

**Emission** làm giá trị màu shader sáng, nhưng **vầng sáng lan ra ngoài hình vật thể (bloom)** thường cần thêm:

1. Pipeline/Camera hỗ trợ **HDR** theo cấu hình URP đang dùng.
2. Camera có **Post Processing** được bật khi tương ứng.
3. **Volume** có **Bloom override** và cấu hình threshold/intensity phù hợp.
4. Color/Emission đủ sáng so với ngưỡng và tone mapping/exposure của scene.

Nếu graph không có vầng sáng, đừng vội tăng `_GlowColor` vô hạn: kiểm tra Camera, Volume Layer Mask, Bloom và pipeline active. Có thể shader vẫn đúng nhưng **post-processing chưa được áp dụng**.

### 7.4. Kiểm tra tổng sơ đồ node

```mermaid
flowchart LR
    N["Normal Vector (World)"] --> F["Fresnel Effect"]
    V["View Direction (World)"] --> F
    EP["_EdgePower"] --> F
    F --> A["F × EdgeAlpha + BaseAlpha → Saturate"]
    A --> AL["Fragment: Alpha"]
    T["Time"] --> P["× PulseSpeed → Sine → ×0.5 +0.5"]
    P --> PS["× PulseStrength +1"]
    F --> EM["F × PulseFactor × (1+HitBoost) × GlowColor"]
    PS --> EM
    H["_HitBoost"] --> EM
    C["_GlowColor (HDR)"] --> EM
    EM --> E["Fragment: Emission"]
    BC["_BaseTint"] --> B["Fragment: Base Color"]
```

Với một Sphere, đường Fresnel có thể tương đối mềm. Nếu không thấy khác biệt giữa trung tâm/mép, kiểm tra **normal của mesh**, góc camera, `_EdgePower` và alpha blending; thay đổi từng thông số một để biết yếu tố nào tạo ra kết quả.

## 8. Bước 4 — Tạo Material và prefab trong scene

1. **Save Asset** trong cửa sổ Shader Graph để Unity biên dịch/thêm bản shader vào Project.
2. Trong Project, tạo **Material** tên `MAT_EnergyShield` và chọn shader sinh từ `SG_EnergyShield`.
3. Chỉnh những property đã exposed: màu xanh sẫm, HDR Glow cyan, Edge Power = 3, Pulse Speed = 2, Pulse Strength = 0.5, Base Alpha = 0.08, Edge Alpha = 0.65, Hit Boost = 0.
4. Tạo **3D Object → Sphere**; đặt tên `ShieldSphere`, gán material cho `MeshRenderer`.
5. Nếu dùng bao quanh nhân vật, đặt Sphere lớn hơn nhân vật, ví dụ scale `(2.2, 2.2, 2.2)` với nhân vật đứng gần tâm. Kiểm tra normals của Sphere và mặt trong nếu đã bật Two Sided.
6. Tạo prefab `ShieldSphere.prefab` và thử Instantiate hai instance cách nhau vài mét.
7. Mở Game view. Quan sát Alpha ở giữa, viền Fresnel và chuyển động Pulse ngay cả khi không có script C#.
8. Chỉ sau khi graph hoạt động, bổ sung Volume Bloom nếu art direction yêu cầu.

**Nếu material thành màu hồng:** kiểm tra target shader của Shader Graph, pipeline đang active ở **Graphics/Quality**, lỗi biên dịch và build target. Tăng Render Scale hoặc thay light không sửa được shader target không tương thích.

## 9. Bước 5 — Điều khiển phản hồi trúng đòn bằng C#

### 9.1. Vì sao nên tách Hit Boost thành property?

Cùng một graph và material có thể dùng cho **mười khiên**. Khi khiên A bị trúng đòn, chỉ A nên lóe sáng; B không bị ảnh hưởng. Nếu gọi `sharedMaterial.SetFloat("_HitBoost", ...)`, bạn đang sửa material được chia sẻ và có thể làm **mọi Renderer dùng material ấy thay đổi**.

Có hai cách runtime thường gặp:

- **`renderer.material`:** Unity có thể tạo một material instance cho Renderer; dễ dùng nhưng tạo thêm tài nguyên, cần xử lý lifetime, đặc biệt khi gọi vô tội vạ trên nhiều NPC.
- **`MaterialPropertyBlock`:** đặt giá trị shader property cho Renderer cụ thể mà không phải tạo riêng một Material asset/instance cho mỗi cú đánh.

Trong URP, **MaterialPropertyBlock có thể làm Renderer không còn tương thích đường tối ưu SRP Batcher**, nên nó không phải lựa chọn tối ưu mặc định cho mọi crowd. Với hiệu ứng per-renderer cần ít bản khác nhau, thử MPB, sau đó đo và cân nhắc cách quản lý material/instancing theo quy mô.

### 9.2. Script hoàn chỉnh `ShieldHitPulse.cs`

Tạo file **`Assets/Game/Scripts/ShieldHitPulse.cs`**:

```csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class ShieldHitPulse : MonoBehaviour
{
    private static readonly int HitBoostId =
        Shader.PropertyToID("_HitBoost");

    [SerializeField] private Renderer targetRenderer;

    [Header("Hit response")]
    [SerializeField, Min(0.01f)]
    private float fadeDuration = 0.4f;

    [SerializeField, Min(0f)]
    private float peakBoost = 1.5f;

    private MaterialPropertyBlock propertyBlock;
    private float remainingTime;
    private float lastBoost = -1f;

    private void Awake()
    {
        if (targetRenderer == null)
        {
            targetRenderer = GetComponent<Renderer>();
        }

        if (targetRenderer == null)
        {
            Debug.LogError("Thiếu Renderer trên Shield.", this);
            enabled = false;
            return;
        }

        propertyBlock = new MaterialPropertyBlock();
        ApplyBoost(0f);
    }

    // Có thể gọi bằng sự kiện combat hoặc Button.onClick.
    public void TriggerHit()
    {
        if (!isActiveAndEnabled || targetRenderer == null)
        {
            return;
        }

        remainingTime = fadeDuration;
        ApplyBoost(peakBoost);
    }

    private void Update()
    {
        if (remainingTime <= 0f)
        {
            return;
        }

        // Fade theo thời gian gameplay, dừng khi timeScale = 0.
        remainingTime = Mathf.Max(
            0f,
            remainingTime - Time.deltaTime
        );

        float normalized = remainingTime / fadeDuration;
        float boost = peakBoost * normalized;

        if (Mathf.Abs(boost - lastBoost) > 0.0001f)
        {
            ApplyBoost(boost);
        }
    }

    private void ApplyBoost(float value)
    {
        if (propertyBlock == null || targetRenderer == null)
        {
            return;
        }

        // Đọc block hiện có để giữ các property khác
        // do hệ thống khác đặt cho Renderer này.
        targetRenderer.GetPropertyBlock(propertyBlock);

        propertyBlock.SetFloat(HitBoostId, value);

        targetRenderer.SetPropertyBlock(propertyBlock);
        lastBoost = value;
    }

    private void OnDisable()
    {
        remainingTime = 0f;
        ApplyBoost(0f);
    }
}
```

### 9.3. Nối với graph và kiểm thử

1. Xác nhận Shader Graph có property kiểu **Float** và **Reference chính xác `_HitBoost`**, đồng thời property ấy thực sự được nối vào công thức Emission.
2. Gắn `ShieldHitPulse` lên `ShieldSphere`; để field Target Renderer tự lấy `MeshRenderer` trên cùng GameObject, hoặc kéo đúng Renderer vào field.
3. Tạo Canvas có Button **Hit Shield A** và **Hit Shield B**. Trong **On Click()**, gọi `ShieldHitPulse.TriggerHit()` trên từng instance tương ứng.
4. Nhấn Play. Bấm **Hit Shield A**: chỉ viền của A lóe lên rồi giảm dần trong 0,4 s. Bấm của B: hiệu ứng trên B chạy độc lập.
5. Kiểm tra material asset trong Project **không đổi giá trị _HitBoost** sau mỗi lần bấm; script chỉ đặt override trên Renderer.
6. Tắt GameObject khiên trong lúc fade. `OnDisable` dừng thời gian còn lại và đặt boost về 0 để tránh mang hiệu ứng cũ khi bật lại.

**Điều cần nhớ:** nếu Renderer có **nhiều material slots**, `SetPropertyBlock(block)` đặt block ở cấp Renderer. Khi muốn áp một slot cụ thể, kiểm tra overload nhận `materialIndex` và bảo đảm shader của slot đó có property tương ứng. Nếu nhiều script đều gọi SetPropertyBlock trên cùng Renderer, thiết kế ownership để không ghi đè nhầm giá trị của nhau.

### 9.4. Script phản hồi hình ảnh không phải luật sát thương

Trong game thật, health/combat system xử lý hit và quyết định khiên có phản ứng hay không, sau đó mới gọi `TriggerHit()`. Không đưa logic mất HP hay quyết định va chạm vào Shader Graph; graph không biết game state hoặc quyền điều khiển.

`Time.deltaTime` trong script khiến hiệu ứng Hit Boost **dừng khi gameplay pause bằng timeScale = 0**. Nhưng chuyển động `Time` node trong shader không nên được coi là nguồn thời gian gameplay có tính quyết định cho cooldown hoặc save/replay. Nếu hiệu ứng cần đồng bộ chính xác với pause/replay/network, cung cấp một property thời gian từ hệ thống C# có quyền sở hữu và định nghĩa đồng hồ tương ứng.

## 10. Biến thể thực hành: tan biến bằng Noise và Alpha Clipping

Khi khiên bị phá vỡ hoặc kẻ địch biến mất, một hiệu ứng **dissolve** thường làm mesh bị cắt dần theo hình noise. Khác với shader khiên trong suốt, ví dụ này sử dụng **Alpha Clipping** để loại bỏ pixel theo ngưỡng.

### 10.1. Cấu hình graph dissolve

Tạo một **URP Lit Shader Graph** riêng `SG_Dissolve`:

1. Chọn **Surface Type = Opaque** để bắt đầu kiểm thử theo mô hình cutout.
2. **Bật Alpha Clipping** trong Graph Inspector. Khi được bật, Master Stack sẽ có đầu vào **Alpha Clip Threshold** (tên/khả năng tùy phiên bản).
3. Tạo Float property `_Dissolve`, mặc định `0`, miền [0, 1].
4. Tạo Float `_NoiseScale`, mặc định `15`, và Float `_EdgeWidth`, ví dụ `0.05`.
5. Tạo Color `_EdgeColor` bật HDR nếu muốn phần mép phát sáng.
6. Lấy UV0 từ node **UV**, nối vào **Simple Noise**, dùng Scale = `_NoiseScale`.
7. Nối output noise vào **Alpha**, property `_Dissolve` vào **Alpha Clip Threshold**.
8. Đặt Base Color là màu vật thể, và nếu cần viền phát sáng thì xây công thức ở mục 10.2 nối vào Emission.
9. Save graph, tạo Material, gán lên một Cube/Sphere và tăng `_Dissolve` từ 0 đến 1.

Ý nghĩa cơ bản:

\[
\text{Pixel được giữ khi } Noise(UV) \geq \_Dissolve
\]

Tại `_Dissolve = 0`, phần lớn bề mặt hiện đầy đủ. Tại giá trị gần 1, phần lớn pixel bị cắt. Với Simple Noise, giá trị có phân bố không hoàn toàn đồng đều; tốc độ tan theo cảm nhận có thể không tuyến tính.

### 10.2. Làm sáng đường biên dissolve

Mép đang được giữ nằm gần ngưỡng:

\[
Edge = step(D, N) - step(D + W, N)
\]

Trong đó `D = _Dissolve`, `N = Noise(UV)`, `W = _EdgeWidth`. Dùng hai node **Step**, một **Add** và một **Subtract** để tạo dải 1 ở những pixel có noise nằm trong khoảng \([D, D+W)\).

Nối:

```text
UV0 → Simple Noise(scale = _NoiseScale) → N
_Dissolve → D
D + _EdgeWidth → DplusWidth
Step(D, N) - Step(DplusWidth, N) → Edge
Edge × _EdgeColor → Emission
N → Alpha
D → Alpha Clip Threshold
```

Khi D gần 0 hoặc 1, mép có thể nằm gần ngoài miền phân bố của noise; đây là hiện tượng dự đoán được. Nếu cần hiệu ứng kết thúc sạch, phải có logic hiển thị/hủy GameObject đúng lúc, không dựa vào việc tất cả pixel chắc chắn bị cắt tại một ngưỡng cụ thể.

### 10.3. Khác nhau giữa Alpha Blend và Alpha Clip

| Tiêu chí | Transparent/Alpha Blend | Opaque + Alpha Clipping |
| --- | --- | --- |
| Kết quả | Pixel bán trong suốt theo alpha. | Pixel được giữ hoặc bị cắt theo ngưỡng. |
| Dùng cho | Kính, khiên năng lượng, sương mỏng, hologram. | Lá cây cutout, hình dạng rách/tan biến, mesh có lỗ. |
| Rủi ro | Sorting, overdraw, depth handling. | Răng cưa ở mép, pixel bị cắt đột ngột, shadow cutout cần kiểm tra. |
| Hiệu năng | Có thể tốn khi nhiều lớp phủ màn hình. | Có thể tốn do noise/alpha test; không luôn rẻ hơn trong mọi scene. |

Cả hai đều có thể dùng Shader Graph. Đừng đổi một đồ vật Transparent thành Alpha Clip chỉ để “tối ưu” nếu hiệu ứng cần bán trong suốt thực sự.

## 11. Texture, UV và hiệu ứng chuyển động trên bề mặt

Ngoài Fresnel và dissolve, Shader Graph thường dùng **texture** và **UV**:

- **`Texture2D` property:** cho phép artist thay texture trong Material.
- **`Sample Texture 2D`:** đọc màu texture theo UV.
- **`UV`/`Tiling And Offset`:** điều chỉnh độ lặp và dịch UV.
- **`Panner`:** cuộn UV theo tốc độ và thời gian (nếu phiên bản graph cung cấp node phù hợp).
- **`Lerp`:** trộn giữa hai màu/texture dựa trên mask.
- **`Normal From Texture` hoặc normal map workflow:** thay hướng pháp tuyến phục vụ lighting; cần chọn đúng kiểu texture import và không nhầm normal với albedo.

Ví dụ một dòng năng lượng chạy trên bề mặt:

```text
UV0
  → Tiling And Offset
  → Panner(Time, Speed Vector2)
  → Sample Texture 2D (FlowMask)
  → Multiply với _GlowColor
  → Add vào Emission
```

Khi dùng ảnh mask, cần kiểm tra **Wrap Mode = Repeat** nếu muốn texture chạy lặp và **Filter Mode** theo phong cách art. Nếu UV của mesh bị kéo giãn, chuyển động có thể không đều; không phải lỗi node Panner mà có thể là vấn đề UV mapping.

**Quy tắc tiết kiệm:** Không thêm 4–5 texture samples và nhiều phép noise chỉ để tạo hiệu ứng rất nhỏ trên màn hình. Xem chi phí thực trong Profiler và đánh giá mức độ hiển thị của hiệu ứng khi camera ở khoảng cách gameplay.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Material hiển thị màu hồng | Shader Graph target không đúng URP/HDRP đang chạy, shader compile lỗi hoặc variant không có trong build. | Xem Console, target Graph Inspector, Graphics/Quality pipeline asset và player build. |
| Chỉnh property nhưng không thấy hiệu ứng | Property chưa được nối tới Master Stack, material dùng graph khác hoặc không Save Asset. | Kiểm tra dây nối, Material shader và bấm Save Asset. |
| Gọi C# `SetFloat` không có tác dụng | Reference sai chữ hoa/thường, property chưa dùng trong graph hoặc đặt lên Renderer khác. | So sánh `_HitBoost` trong Blackboard và code; kiểm tra instance. |
| Khiên không xuyên thấu | Surface Type còn Opaque, Alpha không nối đúng. | Chọn Transparent, kiểm tra Fragment Alpha. |
| Khiên phát sáng nhưng không có vầng bloom | Camera/Volume/Post Processing/HDR chưa cấu hình hoặc threshold quá cao. | Xác minh URP pipeline, Bloom override, camera và mức Emission. |
| Khiên hiển thị sai phía sau mesh khác | Transparent sorting/depth và nhiều lớp vật thể chồng nhau. | Kiểm tra render order, depth/queue và cấu hình renderer. |
| Không thấy mép Fresnel | Normal/View Direction sai space, Edge Power/Alpha thấp hoặc mesh không có normal đúng. | Dùng World space đồng nhất; thử Sphere đơn giản và đổi từng tham số. |
| Pulse chạy quá nhanh/chậm | Nhầm Time output hoặc hệ số Pulse Speed; nhân Time hai lần. | Theo dõi node preview, công thức \(\sin(t\cdot speed)\). |
| Bấm Hit Shield A nhưng B cũng sáng | Sửa `sharedMaterial` hoặc cả hai trỏ chung một state xử lý. | Dùng override per-Renderer với owner rõ; kiểm tra MaterialPropertyBlock. |
| Lượng draw calls tăng sau khi dùng MPB | Một số Renderer mất tương thích SRP Batcher hoặc thêm material variants. | Đo CPU/GPU/Frame Debugger, thử kiến trúc instancing/material khác. |
| Dissolve không cắt mesh | Alpha Clipping chưa bật hoặc threshold không nối. | Chọn Opaque + Alpha Clipping, nối Noise vào Alpha và _Dissolve vào ngưỡng. |
| Mép dissolve quá răng cưa | Alpha Clip tạo biên nhị phân; noise/edge quá nhỏ. | Điều chỉnh noise, edge width, AA và khoảng cách camera. |
| Shader đẹp trong Editor nhưng lỗi ở thiết bị | Khác pipeline quality, shader variants, tính năng GPU hoặc render target. | Profile player build trên target, xem log và giảm feature không hỗ trợ. |
| FPS giảm khi nhiều khiên chồng nhau | Transparent overdraw, emission/bloom, texture samples, post effects. | Kiểm tra GPU frame time và giảm diện tích/độ phức tạp hoặc số instance. |

## 13. Kiểm thử thực hành và đo hiệu năng

### 13.1. Ma trận hành vi

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Fresnel** | Quay camera quanh Sphere. | Viền sáng thay theo góc nhìn, không phải vòng viền cố định trong world. |
| **T2 — Pulse** | Đặt Pulse Strength = 0 rồi 0.5. | Mức dao động biến mất rồi xuất hiện; màu nền vẫn ổn định. |
| **T3 — Alpha** | Đổi Base Alpha từ 0.08 lên 0.4. | Trung tâm khiên rõ hơn nhưng vẫn có độ trong suốt. |
| **T4 — Hit độc lập** | Tạo hai khiên cùng material, bấm Hit chỉ trên A. | A lóe, B giữ hiệu ứng bình thường. |
| **T5 — Disable** | Tắt khiên trong lúc đang fade, bật lại. | Boost trở về 0, không giữ giá trị hit cũ. |
| **T6 — Bloom** | Bật/tắt Bloom trong Volume. | Viền shader vẫn có Emission; vầng sáng ngoài mép thay theo hậu kỳ. |
| **T7 — Dissolve** | Tăng _Dissolve từ 0 đến 1. | Diện tích mesh hiển thị giảm theo noise; mép sáng nếu đã nối. |
| **T8 — Build** | Build tới PC/mobile mục tiêu. | Shader graph compile/hiển thị đúng pipeline, không material màu hồng. |
| **T9 — Crowd** | Tạo 1, 10 rồi 30 khiên ở vùng nhìn thấy. | Có số đo GPU/CPU để quyết định giới hạn hiệu ứng; không đoán từ Editor FPS. |

### 13.2. Những gì cần đo

- **GPU frame time (ms):** khi nhiều bề mặt Transparent phủ diện tích lớn hoặc bật Bloom.
- **CPU frame time (ms):** Update của các script hit, thao tác đổi material/handle, batching và culling.
- **Frame Debugger:** số pass/draw calls và trạng thái renderer; xem hiệu ứng có vẽ nhiều lần không.
- **Render scale/resolution:** mức overdraw có thể thay đổi theo diện tích pixel thực tế; giữ điều kiện so sánh nhất quán.
- **Shader variants/compile:** thời điểm lần đầu hiệu ứng xuất hiện, build stripping và đường render đang active.
- **Memory Profiler:** material instances hoặc texture được giữ sau khi Destroy prefab/đổi scene.
- **Thiết bị đích:** kiểm tra thermal throttling, GPU khác nhau và giới hạn post-processing.

Đừng kết luận một node **Fresnel** là nguyên nhân duy nhất của FPS thấp khi scene còn bóng đổ, nhiều đèn, nhân vật skinned, UI và particle. Luôn so sánh cảnh có và không có hiệu ứng trong cùng điều kiện, kiểm tra GPU-bound/CPU-bound trước khi cắt node.

## 14. Bài tập tự luyện

### Bài 1 — Dự đoán hiệu ứng Fresnel

Một Sphere có `_EdgePower = 1` và sau đó đổi thành `5`, giữ nguyên các property khác. Mép phát sáng có xu hướng rộng hay hẹp hơn? Nếu đổi Normal Vector sang Tangent space nhưng View Direction vẫn World space thì có rủi ro gì?

### Bài 2 — Tính Pulse

Với `_PulseStrength = 0.6` và `P(t) = 0.25`, tính `PulseFactor`. Nếu Fresnel `F = 0.8`, `_HitBoost = 1` và độ sáng GlowColor theo một kênh là 2, tính giá trị Emission kênh đó theo mô hình bài học.

### Bài 3 — Hai khiên dùng chung material

Một artist có 20 prefab khiên đều tham chiếu `MAT_EnergyShield`. Khi nhân vật A bị đánh, script gọi `sharedMaterial.SetFloat("_HitBoost", 2)`. Điều gì xảy ra? Đề xuất cách để chỉ A thay đổi và nêu điểm cần đo khi có hàng trăm khiên.

### Bài 4 — Dissolve và Alpha Clipping

Bạn muốn bề mặt bị **cắt từng mảng** thay vì trở nên trong suốt đồng đều. Chọn Surface Type và Alpha Clipping ra sao? Output Noise và `_Dissolve` nên nối vào block nào?

### Bài 5 — Hiệu ứng phát sáng trên mobile

Một cảnh có 30 Sphere Transparent phủ gần toàn màn hình, Bloom bật và GPU chậm. Hãy đề xuất ít nhất ba thử nghiệm có kiểm soát để phân biệt chi phí overdraw, post-processing và shader math; nêu chỉ số cần đo.

### Gợi ý tự đối chiếu

**Bài 1:** `EdgePower` lớn hơn thường làm **viền Fresnel hẹp hơn**, tập trung gần mép. Normal và View Direction phải dùng **cùng hệ tọa độ** hoặc được biến đổi chính xác trước khi so sánh.

**Bài 2:** `PulseFactor = 1 + 0.25 × 0.6 = 1.15`. Emission một kênh `= 2 × 0.8 × 1.15 × (1 + 1) = 3.68` trước các phép xử lý màu/hậu kỳ khác.

**Bài 3:** thay `sharedMaterial` khiến mọi Renderer dùng material chung có thể cùng lóe. Dùng MaterialPropertyBlock cho Renderer A hoặc material instance có owner riêng; sau đó đo **SRP Batcher/draw calls** và memory để chọn giải pháp ở quy mô lớn.

**Bài 4:** tạo graph **Opaque với Alpha Clipping**, nối Noise vào **Alpha**, `_Dissolve` vào **Alpha Clip Threshold**. Cutout không giống alpha blending bán trong suốt; mép có thể răng cưa.

**Bài 5:** thử lần lượt tắt Bloom, giảm số khiên/diện tích phủ pixel, rồi đơn giản hóa noise/texture samples, giữ resolution/camera/pipeline như nhau; đo **GPU frame time** và kiểm tra Frame Debugger. Không quy lỗi cho shader math nếu phần lớn chi phí nằm ở Transparent overdraw/Bloom.

## 15. Checklist trước khi tích hợp vào GAME_UNITY

- [ ] Graph có **target tương thích** với URP/HDRP thực sự active trong Graphics/Quality.
- [ ] Property được đặt **Reference nhất quán**, type/range rõ ràng và nối đến Master Stack đúng cổng.
- [ ] Fresnel dùng Normal/View Direction cùng không gian; đã thử ở góc nhìn khác nhau.
- [ ] Pulse dùng Time/Sine có miền và tốc độ được giải thích, không có phép nhân thời gian thừa.
- [ ] Transparent/Alpha/Emission/Bloom được kiểm tra riêng; không mặc định Emission tự tạo vầng bloom.
- [ ] Material asset được dùng chung có chủ đích; hiệu ứng từng Renderer không vô tình sửa `sharedMaterial`.
- [ ] Nếu dùng MaterialPropertyBlock, đã kiểm tra batching và chi phí trên thiết bị đích.
- [ ] Dissolve dùng Alpha Clipping đúng ý nghĩa; đã thử mép, răng cưa và các trạng thái gần 0/1.
- [ ] Đã thử khi GameObject disable/destroy, scene đổi và nhiều instance cùng dùng một shader.
- [ ] Shader Graph/Material được lưu cùng `.meta` và không thiếu dependency/variant khi build.
- [ ] Đã kiểm tra **GPU ms, overdraw, post-processing, draw calls và memory** trên player build.
- [ ] Khi hiệu ứng là gameplay feedback, logic hit/HP vẫn thuộc C# và hoạt động đúng khi không render.

**Kết luận:** Shader Graph biến công thức màu sắc, hướng nhìn, texture và thời gian thành một workflow node trực quan, còn Material lưu thông số cho artist và C# điều khiển những phản hồi theo gameplay. Khi hiểu rõ **target pipeline, luồng node, Alpha/Emission, ownership của material và chi phí render**, bạn có thể tạo hiệu ứng khiên, hologram, tan biến hay phát sáng dễ bảo trì — đồng thời giữ chất lượng hình ảnh và hiệu năng ổn định trên thiết bị đích.
