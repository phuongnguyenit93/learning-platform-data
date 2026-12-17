# Điều khiển thuộc tính vật liệu lúc chạy và quản lý thể hiện material trong Unity

Một game có 200 kẻ địch dùng chung material. Khi một kẻ địch trúng đòn, bạn muốn **chỉ nó** chớp đỏ; khi nhân vật đổi trang phục, bạn muốn thay texture; khi mở cửa sang màn tiếp theo, những material được tạo tạm phải được thu hồi. Nếu chỉ gọi `renderer.material.color = Color.red` mà không kiểm soát vòng đời, Unity có thể tạo nhiều bản sao material không cần thiết. Ngược lại, nếu đổi `renderer.sharedMaterial` để chớp màu, nhiều đối tượng dùng chung asset có thể đổi màu cùng lúc.

Bài thuộc chương **Vật liệu và shader** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, lập trình C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh và quản lý tài nguyên, sau cùng đo hiệu năng trên thiết bị đích. Trọng tâm là **ai sở hữu material, thuộc tính nào thay đổi, thay đổi có phạm vi đến đâu, và khi nào phải giải phóng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Material asset**, material instance, `Renderer.sharedMaterial`, `Renderer.material` và `MaterialPropertyBlock` (MPB).
2. Dùng `Shader.PropertyToID` và kiểm tra `Material.HasProperty` trước khi thay đổi thuộc tính shader.
3. Tạo hiệu ứng màu/số thực riêng từng Renderer mà không vô tình sửa asset dùng chung.
4. Đổi texture, keyword hoặc render state trên **material instance có owner rõ ràng**.
5. Cập nhật đúng material slot trong Renderer có nhiều submesh.
6. Hiểu sự tương tác giữa **SRP Batcher**, **GPU Instancing**, render pipeline và cách cập nhật thuộc tính.
7. Quản lý material/texture và pooling khi spawn, despawn, load/unload scene.
8. Kiểm tra tính đúng đắn và đo CPU/GPU/GC/memory trên bản build.

## 2. Mô hình: asset, instance và bản ghi đè theo Renderer

Một **Material** chứa tham chiếu Shader, các giá trị thuộc tính và một số trạng thái render. **Shader** định nghĩa thuộc tính nào tồn tại và code render sử dụng chúng ra sao. **Renderer** liên kết mesh/sprite với một hay nhiều material slots. **MaterialPropertyBlock** cho phép cấp một tập giá trị ghi đè trên Renderer (hoặc một material slot), không cần tạo một Material mới chỉ để đổi vài thuộc tính.

~~~mermaid
flowchart TD
    A[Material asset: EnemyBody] --> R1[Renderer A]
    A --> R2[Renderer B]
    A --> R3[Renderer C]
    P1[MPB A: màu đỏ] --> R1
    P2[MPB B: màu xanh] --> R2
    A --> I[Material instance riêng]
    I --> R4[Renderer D: thay texture/keyword]
~~~

| Đối tượng | Phạm vi ảnh hưởng | Cách sử dụng |
| --- | --- | --- |
| **Material asset được share** | Mọi Renderer đang tham chiếu cùng material | Cấu hình chung, không thay riêng tùy tiện |
| **Material instance riêng** | Renderer được gán instance đó | Đổi shader property, texture, keyword, render state của một owner |
| **MaterialPropertyBlock** | Renderer hoặc một material index | Ghi đè một số giá trị property mà không thay asset gốc |
| **Shader global property** | Những shader sử dụng giá trị global phù hợp | Thông số môi trường/toàn cảnh; tránh dùng cho hiệu ứng riêng một object |

**Không có một API tốt nhất cho mọi thay đổi.** MPB phù hợp thay đổi giá trị shader của từng object, nhưng có đánh đổi với **SRP Batcher**. Material instance phù hợp khi cần thay texture/keyword/render state ở phạm vi riêng. Material dùng chung phù hợp khi mọi đối tượng thực sự phải thay như nhau và owner đã xác định quyền sửa.

## 3. `material` và `sharedMaterial`: hiểu đúng trước khi gán

### `Renderer.sharedMaterial`

`sharedMaterial` trả về tham chiếu Material được gán chung, có thể chính là **asset** trong Project. Khi sửa giá trị thông qua tham chiếu này, những object dùng chung material có thể cùng thay đổi; chỉnh asset trong Editor có thể để lại thay đổi không mong muốn. Vì vậy, không dùng nó để “đổi màu riêng một enemy”.

~~~csharp
// Ví dụ rủi ro: tất cả enemy dùng chung asset có thể bị đổi.
Renderer r = GetComponent<Renderer>();
r.sharedMaterial.SetColor("_BaseColor", Color.red);
~~~

Đoạn trên chỉ minh họa **điều cần tránh** khi yêu cầu là thay đổi riêng từng object; không gắn vào component thật mà không cân nhắc phạm vi.

### `Renderer.material`

Truy cập `renderer.material` có thể khiến Unity tạo **bản sao material cho Renderer** khi material đang được share. Bản sao có thể được lưu vào Renderer và tồn tại cho tới khi được dọn. Nếu gọi trong code mà không nắm quyền sở hữu instance, bạn khó theo dõi vì sao memory tăng khi spawn nhiều object.

~~~csharp
// Có thể tạo một instance material khi được truy cập.
Material m = GetComponent<Renderer>().material;
m.SetFloat("_Glossiness", 0.3f);
~~~

Ngoài rủi ro tạo instance, `_Glossiness` còn là tên thuộc tính theo shader cụ thể, **không áp dụng cho mọi shader/URP/HDRP**. Nên xác minh property name và quản lý lifetime rõ ràng.

### `Renderer.sharedMaterials` và `Renderer.materials`

Với Renderer nhiều slot, hai thuộc tính dạng mảng giúp đọc material theo index. `sharedMaterials` trả về mảng chứa các tham chiếu đang gán; thay phần tử mảng **chưa thay Renderer** cho đến khi gán lại mảng. `materials` có thể phát sinh các material instance tương tự `material`; tránh dùng làm truy vấn vô hại lặp đi lặp lại.

**Quy tắc:** chỉ đọc `sharedMaterial/sharedMaterials` để xác định material gốc; không sửa các property của asset dùng chung nếu thay đổi chỉ dành cho một instance.

## 4. Bảng quyết định: dùng kỹ thuật nào?

| Nhu cầu | Bắt đầu với | Vì sao |
| --- | --- | --- |
| Enemy bị trúng đòn chớp đỏ, cùng shader/property | MPB hoặc chiến lược SRP Batcher phù hợp | Không cần đổi shader, texture hay keyword |
| Nhiều thùng có màu riêng theo dữ liệu | MPB hoặc material variations đã chuẩn bị | Chi phí phụ thuộc pipeline và cách batching |
| Người chơi thay skin texture riêng | Material instance, hoặc MPB nếu chỉ property texture và path phù hợp | Cần ownership texture và lựa chọn vật liệu |
| Đổi giữa opaque/transparent | Material instance và cấu hình surface/render-state đúng pipeline | Không chỉ là thay alpha color |
| Bật/tắt shader feature bằng keyword | Material instance hoặc material variant có chuẩn bị | MPB không điều khiển keyword |
| Toàn bộ cảnh đổi thông số thời tiết | Hệ global shader property hoặc material chung theo thiết kế | Một giá trị ảnh hưởng nhiều đối tượng có chủ đích |
| Sprite đổi màu đơn giản | `SpriteRenderer.color` nếu đủ nhu cầu | Không cần quản lý MPB phức tạp |
| Nhiều object cùng mesh/material được instanced | GPU instancing khi shader/path hỗ trợ | Giảm số draw calls trong điều kiện phù hợp |
| Shader SRP Batcher-compatible, nhiều Renderer | Material asset/instance tương thích SRP Batcher | MPB có thể làm object rời nhánh tối ưu SRP Batcher |

Trước khi chọn, hỏi: **thuộc tính đổi có thật là property của shader không, có ảnh hưởng keyword/render-state không, thay đổi cho một Renderer hay nhiều object, và pipeline đang tối ưu kiểu batching nào?**

## 5. Nhận diện tên, kiểu và giá trị property

Một Material chỉ có thể cung cấp các giá trị mà shader định nghĩa. Tên property thường thấy:

| Hệ Shader minh họa | Property | Ghi chú |
| --- | --- | --- |
| Built-in Standard | `_Color` | Main color thường thấy ở Built-in Standard |
| Built-in Standard | `_MainTex` | Main texture theo shader này |
| URP Lit | `_BaseColor` | Base Color của shader URP Lit |
| URP Lit | `_BaseMap` | Base Map của shader URP Lit |
| Nhiều shader | `_EmissionColor` | Có thể cần bật emission feature/keyword phù hợp |
| Shader Graph tự tạo | Tên **Reference** của exposed property | Không nhất thiết trùng nhãn hiển thị trong Inspector |

**Tên trên không phải chuẩn chung cho mọi material.** Với Shader Graph, kiểm tra trường **Reference**; với shader HLSL, xem property khai báo trong shader đang sử dụng. Cần kiểm tra **đúng shader và version** thay vì phỏng đoán từ tên của ví dụ.

### Dùng PropertyToID một lần

~~~csharp
private static readonly int BaseColorId =
    Shader.PropertyToID("_BaseColor");

private static readonly int EmissionId =
    Shader.PropertyToID("_EmissionColor");
~~~

`Shader.PropertyToID` chuyển tên property thành ID để dùng với `SetColor`, `SetFloat`, `SetVector` hoặc `SetTexture`. Nên cache ID tĩnh, không liên tục tạo chuỗi mới mỗi frame. **ID không chứng minh property tồn tại**. Trước khi sửa, kiểm tra:

~~~csharp
Material source = renderer.sharedMaterial;

if (source == null || !source.HasProperty(BaseColorId))
{
    Debug.LogWarning("Shader không có _BaseColor.", renderer);
    return;
}
~~~

Với `MaterialPropertyBlock`, hàm `SetColor` có thể nhận ID dù shader không sử dụng property đó. Khi hiệu ứng không xuất hiện, kiểm tra shader **có đọc property hay không**, chứ không chỉ kiểm tra không có exception.

## 6. MaterialPropertyBlock: đổi màu riêng từng đối tượng

Ví dụ enemy dùng URP Lit/Shader Graph có property `_BaseColor`. Khi bị đánh, enemy đỏ trong 0,15 giây rồi trở về màu gốc. Script dưới đây cập nhật **Renderer-level MPB**, không clone Material asset.

### HitFlashMPB.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(MeshRenderer))]
public sealed class HitFlashMPB : MonoBehaviour
{
    [SerializeField] private Color flashColor = Color.red;
    [SerializeField, Min(0.01f)] private float flashSeconds = 0.15f;

    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    private MeshRenderer targetRenderer;
    private MaterialPropertyBlock block;
    private Color originalColor;
    private float remaining;
    private bool supported;

    private void Awake()
    {
        targetRenderer = GetComponent<MeshRenderer>();
        Material source = targetRenderer.sharedMaterial;

        if (source == null || !source.HasProperty(BaseColorId))
        {
            Debug.LogWarning(
                "Renderer cần shader có _BaseColor.", this);
            enabled = false;
            return;
        }

        originalColor = source.GetColor(BaseColorId);
        block = new MaterialPropertyBlock();
        supported = true;
    }

    public void Flash()
    {
        if (!supported)
            return;

        remaining = flashSeconds;
        ApplyColor(flashColor);
    }

    private void Update()
    {
        if (!supported || remaining <= 0f)
            return;

        remaining = Mathf.Max(
            0f, remaining - Time.deltaTime);

        if (remaining <= 0f)
            ApplyColor(originalColor);
    }

    private void ApplyColor(Color color)
    {
        targetRenderer.GetPropertyBlock(block);
        block.SetColor(BaseColorId, color);
        targetRenderer.SetPropertyBlock(block);
    }

    private void OnDisable()
    {
        remaining = 0f;

        if (supported && targetRenderer != null)
            ApplyColor(originalColor);
    }
}
~~~

### Cách dùng

1. Tạo một Material **URP Lit** có màu nền, gán cùng asset cho nhiều prefab Enemy có `MeshRenderer`.
2. Gắn `HitFlashMPB` cho mỗi enemy. Từ Damage/Health adapter, gọi `Flash()` khi damage hợp lệ.
3. Nhấn Play, kiểm tra enemy A chớp đỏ trong khi enemy B dùng chung Material vẫn giữ màu cũ.
4. Disable/pool enemy rồi enable lại: hiệu ứng không còn kẹt màu đỏ.

### Giới hạn của ví dụ

- Script giả định **một chủ sở hữu property `_BaseColor` trên Renderer**. Nếu hệ skin cũng cập nhật `_BaseColor` bằng MPB, hai script có thể ghi đè nhau. Nên có một **MaterialPropertyController** tổng hợp màu cơ sở và hiệu ứng flash.
- Đọc `GetPropertyBlock` trước khi set giúp giữ **các property khác** trong block. Tuy nhiên, việc ghi lại `originalColor` không xóa hoàn toàn một override cũ của chính property này; khi đổi skin trong lúc flash, cần đồng bộ màu gốc mới từ owner.
- Với Renderer có nhiều material slots, renderer-level MPB có thể không thắng một **per-material-index property block** tương ứng. Dùng API theo index ở phần tiếp theo.
- Nếu shader dùng Built-in `_Color` hoặc Shader Graph reference khác, thay ID và phần kiểm tra.
- MPB **không phải tối ưu miễn phí** trên URP/HDRP vì có thể làm Renderer không đi theo SRP Batcher. Cần đo thay vì mặc nhiên dùng cho hàng nghìn vật thể.

## 7. MaterialPropertyBlock theo material slot/submesh

Một MeshRenderer có thể có nhiều material slots: thân, kính và logo. Nếu chỉ muốn đổi màu kính (slot 1), dùng overload theo index:

~~~csharp
using UnityEngine;

public sealed class GlassSlotTint : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;
    [SerializeField, Min(0)] private int slotIndex = 1;

    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    private MaterialPropertyBlock block;

    private void Awake()
    {
        block = new MaterialPropertyBlock();
    }

    public void SetTint(Color tint)
    {
        if (targetRenderer == null)
            return;

        Material[] materials = targetRenderer.sharedMaterials;

        if (slotIndex < 0 || slotIndex >= materials.Length)
        {
            Debug.LogWarning("Material slot không hợp lệ.", this);
            return;
        }

        Material material = materials[slotIndex];
        if (material == null ||
            !material.HasProperty(BaseColorId))
            return;

        targetRenderer.GetPropertyBlock(block, slotIndex);
        block.SetColor(BaseColorId, tint);
        targetRenderer.SetPropertyBlock(block, slotIndex);
    }
}
~~~

**Ghi nhớ:**

- Index là **material slot/submesh** của Renderer, không phải index đối tượng trong scene.
- `GetPropertyBlock(block, index)` và `SetPropertyBlock(block, index)` thao tác trên block của slot đó; renderer-level và slot-level MPB có quy tắc ưu tiên, không thể coi chúng như một dictionary tự động hợp nhất.
- `Renderer.sharedMaterials` trả **một mảng copy chứa tham chiếu material**; chỉ sửa phần tử trong mảng chưa cập nhật Renderer. Nếu thay một slot, phải gán lại toàn mảng:

~~~csharp
Material[] slots = targetRenderer.sharedMaterials;
slots[slotIndex] = replacementMaterial;
targetRenderer.sharedMaterials = slots;
~~~

Đây là đoạn minh họa, cần kiểm tra index/owner trước khi dùng. **Thay reference** không đồng nghĩa Material cũ được destroy: chủ sở hữu của material instance cũ vẫn phải thu hồi nếu không còn dùng.

## 8. Khi cần Material instance riêng: clone có quản lý

MPB ghi đè **property values** nhưng không phải cách tổng quát để đổi Shader, keyword, render queue hoặc một tập trạng thái render phức tạp. Khi một object thực sự cần cấu hình Material riêng, hãy tạo một instance có chủ sở hữu rõ ràng.

### UniqueMaterialPulse.cs

Ví dụ mỗi máy phát có một material riêng để tăng giảm property `_PulseStrength`, được định nghĩa trong custom shader/Shader Graph. Không tự giả định URP Lit có thuộc tính này.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(MeshRenderer))]
public sealed class UniqueMaterialPulse : MonoBehaviour
{
    [SerializeField, Min(0f)] private float frequency = 1f;
    [SerializeField, Min(0f)] private float amplitude = 1f;

    private static readonly int PulseId =
        Shader.PropertyToID("_PulseStrength");

    private MeshRenderer targetRenderer;
    private Material originalMaterial;
    private Material runtimeMaterial;

    private void Awake()
    {
        targetRenderer = GetComponent<MeshRenderer>();
        originalMaterial = targetRenderer.sharedMaterial;

        if (originalMaterial == null ||
            !originalMaterial.HasProperty(PulseId))
        {
            Debug.LogWarning(
                "Shader phải khai báo _PulseStrength.", this);
            enabled = false;
            return;
        }

        runtimeMaterial = new Material(originalMaterial)
        {
            name = originalMaterial.name + " (Runtime)"
        };

        targetRenderer.sharedMaterial = runtimeMaterial;
    }

    private void Update()
    {
        if (runtimeMaterial == null)
            return;

        float pulse = (Mathf.Sin(
            Time.time * frequency * Mathf.PI * 2f) * 0.5f + 0.5f)
            * amplitude;

        runtimeMaterial.SetFloat(PulseId, pulse);
    }

    private void OnDestroy()
    {
        if (targetRenderer != null &&
            targetRenderer.sharedMaterial == runtimeMaterial)
        {
            targetRenderer.sharedMaterial = originalMaterial;
        }

        if (runtimeMaterial != null)
        {
            Destroy(runtimeMaterial);
            runtimeMaterial = null;
        }
    }
}
~~~

### Ý nghĩa ownership

- `new Material(originalMaterial)` tạo **instance riêng**. Chỉnh instance không làm thay đổi asset gốc.
- Gán instance vào Renderer bằng `sharedMaterial` **là gán tham chiếu**, không tự biến asset gốc thành bản mới. Ở đây instance đã được clone tường minh trước khi gán.
- `OnDestroy` phục hồi tham chiếu gốc nếu Renderer còn dùng instance của script, rồi `Destroy(runtimeMaterial)` để trả tài nguyên runtime.
- `OnDisable` **không destroy** trong ví dụ này, vì script có thể chỉ tạm bị disable rồi enable lại. Vòng đời được chọn là **từ Awake đến Destroy**.
- Nếu prefab có nhiều material slots, phải clone đúng material slot và theo dõi mọi instance đã tạo; đừng chỉ thay slot 0 rồi vô tình ảnh hưởng material của kính.
- Nếu material clone được **chia sẻ có chủ đích** giữa nhiều Renderer, không được để một component riêng tự destroy khi Renderer khác còn sử dụng nó; thay bằng owner trung tâm hoặc cơ chế tham chiếu.

### Vì sao không truy cập `renderer.material` trong mỗi Update?

`renderer.material` có thể đã trả lại cùng instance trong các lần truy cập tiếp theo, nhưng việc gọi liên tục khiến khó kiểm soát **lúc nào instance được tạo** và ai sẽ hủy nó. Clone một lần/cached reference như mẫu dễ kiểm thử và quản lý hơn. Đặc biệt tránh truy cập `renderer.material` trong `OnValidate` hoặc các thao tác Editor không có lifecycle cleanup rõ ràng.

## 9. Đổi texture, keyword, emission và surface type

### Đổi texture tại runtime

Với một instance riêng (hoặc một system có chủ đích điều khiển shared material), bạn có thể gán texture theo property ID:

~~~csharp
private static readonly int BaseMapId =
    Shader.PropertyToID("_BaseMap");

// runtimeMaterial là Material instance đã được tạo và sở hữu.
if (runtimeMaterial != null &&
    runtimeMaterial.HasProperty(BaseMapId))
{
    runtimeMaterial.SetTexture(BaseMapId, selectedTexture);
}
~~~

**Texture ownership khác Material ownership.** `SetTexture` chỉ gán reference, **không tự clone texture** và cũng không tự release một texture Addressables mà bạn đã load. Nếu texture được tải bất đồng bộ, owner phải giữ handle cho đến khi không còn Material/Renderer nào dùng texture đó. Khi thay skin, đừng release texture cũ trước khi đối tượng thôi sử dụng nó.

### Keyword không giống float property

Một số shader có nhánh code chỉ biên dịch/chạy khi **keyword** được bật. Ví dụ emission của một số shader có thể cần cả `_EmissionColor` lẫn keyword `_EMISSION`:

~~~csharp
if (runtimeMaterial.HasProperty(EmissionId))
{
    runtimeMaterial.SetColor(EmissionId, Color.cyan * 2f);
    runtimeMaterial.EnableKeyword("_EMISSION");
}
~~~

Đoạn trên chỉ có ý nghĩa khi **shader thực sự dùng keyword/variant này**. Shader Graph và các phiên bản pipeline có thể dùng Local Shader Keywords, tên keyword hoặc điều kiện khác. Khi dùng một keyword không có trong shader, lời gọi bật keyword không tạo ra một hiệu ứng mới từ hư không.

**Hiệu năng:** keyword có thể chọn **shader variant khác**, gây chi phí warmup, chuyển state hoặc tạo thêm variant trong build. Với hàng nghìn object cần chỉ đổi màu, tránh bật/tắt keyword từng object nếu một float/color property đã đáp ứng được.

### Opaque/transparent không chỉ là alpha

Với nhiều shader lit, `Color.a = 0.3f` khi material đang ở **Opaque** chưa đủ để tạo transparency đúng. Có thể cần đổi **Surface Type, blending, depth write, render queue, shader keyword** và các thiết lập của renderer/pipeline. Chúng khác nhau giữa Built-in/URP/HDRP và theo version. Hãy chuẩn bị **material variants opaque/transparent** hoặc dùng API hỗ trợ đúng shader đang dùng, thay vì tự gán vài magic numbers cho mọi pipeline.

## 10. Shader global properties: chỉ cho giá trị có phạm vi toàn cảnh

Một số thông số như màu sương mù custom, độ ẩm môi trường hoặc hướng gió được dùng bởi nhiều Material có thể được truyền qua `Shader.SetGlobalFloat/SetGlobalVector/SetGlobalColor`:

~~~csharp
private static readonly int WeatherWetnessId =
    Shader.PropertyToID("_GlobalWetness");

Shader.SetGlobalFloat(WeatherWetnessId, 0.6f);
~~~

Cơ chế global property chỉ có ý nghĩa nếu shader tương ứng **đọc** giá trị global theo cách phù hợp. Material có property/override riêng có thể tương tác với giá trị global khác nhau tùy shader. Đừng sử dụng global để thực hiện hiệu ứng riêng một enemy, vì có thể ảnh hưởng tất cả renderer cùng shader và gây lỗi khó xác định khi hai hệ thời tiết/cutscene tranh quyền.

**Quy tắc ownership:** một `WeatherShaderController` hoặc hệ môi trường chịu trách nhiệm đặt giá trị global; khi rời scene hoặc chuyển level, cần reset/chuyển state theo chính sách rõ ràng, không mặc nhiên coi giá trị global tự về mặc định.

## 11. SRP Batcher, GPU Instancing và MPB: không đánh đồng

Cách thay material property ảnh hưởng trực tiếp đến đường tối ưu render. Những cơ chế sau có mục tiêu khác nhau:

| Cơ chế | Ý tưởng chính | Điều cần xác minh |
| --- | --- | --- |
| **SRP Batcher** | Giảm chi phí CPU khi render nhiều object có shader/material tương thích trong SRP | URP/HDRP settings, shader CBUFFER compatibility, Frame Debugger/Profiler |
| **GPU Instancing** | Vẽ nhiều instance của cùng mesh/material trong các draw calls phù hợp | Shader hỗ trợ instancing, material setting, path/device, batching thực tế |
| **Dynamic/Static Batching** | Gộp/giảm chi phí một số draw theo điều kiện | Mesh/material, transform, platform, render pipeline |
| **MaterialPropertyBlock** | Ghi đè property riêng trên Renderer/slot | Shader property, tương thích instancing, chi phí khi dùng cùng SRP Batcher |
| **Unique material instances** | Material state riêng cho từng object | CPU state updates, material count, variants, ownership |

### Trường hợp SRP Batcher

Trên URP/HDRP, **MaterialPropertyBlock thường khiến Renderer không đủ điều kiện đi theo SRP Batcher**. Vì vậy, lời khuyên “luôn dùng MPB sẽ nhanh hơn clone material” là **không chính xác cho mọi pipeline**. Khi game có nhiều Renderer SRP Batcher-compatible, giữ material phù hợp và thay đổi dữ liệu qua cơ chế được pipeline tối ưu có thể tốt hơn.

### Trường hợp GPU Instancing

GPU Instancing giúp khi nhiều object dùng mesh/material/shader path phù hợp. Để có giá trị riêng từng instance, shader phải hỗ trợ **instanced properties** hoặc hệ thống vẽ instancing/BatchRendererGroup/Entities Graphics tương ứng. Chỉ gọi `SetPropertyBlock` chưa bảo đảm GPU sẽ tự instance mọi object.

Tùy project và phiên bản, **SRP Batcher và GPU Instancing có thể là các đường tối ưu cạnh tranh**. Cần xem thực tế Unity chọn cách nào; tăng số instance, đổi Material hoặc dùng MPB có thể làm đường được chọn thay đổi. Đừng dựa trên một thuật ngữ trong Inspector rồi kết luận về draw calls.

### Cách chọn

- Dự án Built-in hoặc renderer dùng GPU instancing đúng cách: MPB có thể phù hợp cho **giá trị per-instance** mà shader hỗ trợ.
- Dự án URP/HDRP dùng SRP Batcher hiệu quả: benchmark cả **material instances/variants phù hợp** và MPB.
- Scene chỉ có vài object thay đổi màu: ưu tiên **đúng và dễ quản lý**, tối ưu sau khi có số đo.
- Scene có hàng nghìn object: cân nhắc cơ chế batch/instancing chuyên dụng và cách truyền instance data phù hợp.

## 12. Render Queue, keywords và shader variants là phần của vòng đời

Một material không chỉ chứa màu và texture. Nó còn có thể giữ:

- `shader` và shader keyword set;
- `renderQueue`, blend mode, ZWrite/ZTest/Cull theo shader/pipeline;
- properties phục vụ metallic, smoothness, normal map, emission, alpha clip;
- trạng thái enabling của các feature và shader variants.

Đổi từ Shader A sang Shader B hoặc từ opaque sang transparent có thể thay **pass count**, draw order, overdraw, batching và kết quả depth/shadow. Khi chỉ cần nhấp nháy màu trong 0,15 giây, đừng đổi cả shader hoặc surface type nếu không cần.

### Lựa chọn material variant có kiểm soát

Với hai trạng thái rõ ràng, ví dụ `Normal` và `Ghost`, có thể chuẩn bị sẵn hai Material assets/variants tương thích pipeline và **đổi tham chiếu giữa chúng**. Cách này tránh nhiều thay đổi runtime khó quản lý. Nhưng nếu mỗi enemy có hàng chục tổ hợp skin/tint/keyword, số variant cũng cần giới hạn; cân nhắc tách các biến hiếm thay đổi khỏi biến được điều khiển liên tục.

## 13. Prefab, pooling, scene loading và Addressables

Một hệ thống material ổn định cần giải quyết cả **vòng đời của object và tài nguyên phụ thuộc**.

### Prefab và object pooling

- Prefab chứa reference đến Material asset. Khi Instantiate một enemy, các instance thường **chia sẻ** Material asset đó cho đến khi code tạo bản sao.
- Nếu prefab lấy lại từ pool, **màu/float override có thể còn** trong MPB của renderer nếu không reset; reset ở lúc trả pool hoặc lấy ra theo một policy thống nhất.
- Một material instance riêng tạo trong `Awake` có thể được giữ suốt lifetime của pooled object; `SetActive(false)` không đồng nghĩa Destroy. Nếu pool muốn giữ để tái sử dụng, đó là một quyết định hợp lệ nhưng phải tính chi phí RAM.
- Khi **Destroy** pooled object thật, owner phải Destroy những runtime Materials mà nó tạo ra; đừng giả định scene unload hoặc asset garbage collection sẽ dọn đủ.
- Đừng Destroy Material asset chia sẻ với prefab khác; chỉ Destroy **instance do owner tạo**.

### Scene transition

Nếu một `GameSessionManager` sống qua scene và giữ material/texture instance của Level01, unload Level01 **không tự giải phóng** references do manager đó còn giữ. Khi chuyển Level02, manager phải reset hoặc release tài nguyên theo vòng đời được thiết kế.

### Material instance với texture Addressables

~~~text
Addressables.LoadAssetAsync<Texture2D>(skinKey)
          |
          v
Texture Handle do SkinOwner giữ
          |
          v
runtimeMaterial.SetTexture(...)
          |
          v
Renderer đang sử dụng texture
          |
          v
Chuyển skin / Despawn / Rời level
          |
          v
Gỡ tham chiếu texture khỏi renderer/material
          |
          v
Release đúng Addressables handle khi không còn owner dùng
~~~

`Addressables.Release(handle)` là trách nhiệm của **owner đã load** texture. Material gán texture không tự giữ một Addressables handle thay owner. Nếu nhiều instance dùng chung texture, không release chỉ vì một instance đổi skin; cần giữ reference/handle theo vòng đời chung.

**Phân biệt hai kiểu Instantiate:**

- `Addressables.InstantiateAsync`: instance được quản lý theo API Addressables, thường release bằng `Addressables.ReleaseInstance` khi không còn dùng.
- `Addressables.LoadAssetAsync<GameObject>` rồi `Object.Instantiate`: phải quản lý prefab handle và hủy các instance theo API Unity; release handle chỉ sau khi không còn dùng asset.

Việc ReleaseInstance/Destroy prefab instance không thay cho việc Destroy runtime Material clone do một manager khác chủ động tạo ra.

## 14. Tối ưu cập nhật property và kiểm tra bằng Profiler

### Tránh những mẫu chi phí cao không cần thiết

1. Không truy cập `Renderer.material` trong mỗi `Update` khi chỉ muốn thay property; cache runtime Material nếu cần hoặc dùng MPB có owner.
2. Không tạo `new MaterialPropertyBlock()` mỗi frame; tạo một block và tái sử dụng.
3. Không gọi `Shader.PropertyToID` bằng string ở đường update nóng nếu ID có thể cache.
4. Không liên tục thay texture/keyword/Shader khi chỉ cần thay một `float` hoặc `Color`.
5. Không rebuild material array mỗi frame chỉ để đổi một slot đã xác định.
6. Không tạo `Texture2D` runtime mà quên Destroy đúng instance/kiểm tra memory.
7. Không mặc định MPB nhanh hơn trong SRP: theo dõi **SRP Batcher compatibility** và số draw.
8. Không cập nhật hàng nghìn renderer nếu giá trị thực sự không thay đổi hoặc renderer đang không cần hiệu ứng.

### Số liệu cần đo

| Công cụ/chỉ số | Nhằm trả lời |
| --- | --- |
| **Profiler — CPU Rendering** | Thay property có tăng CPU render thread/main thread? |
| **Frame Debugger** | Renderer dùng pass/shader/material nào, có SRP Batcher/instancing phù hợp? |
| **Rendering Statistics/Batches** | Draw calls, SetPass calls có đổi đáng kể? |
| **Memory Profiler** | Có tăng số Material instances/Textures khi chơi lặp lại? |
| **GC Allocations** | Có tạo mảng/list/chuỗi mới trong update nóng? |
| **GPU Profiler** | Fill-rate, shader complexity, transparent overdraw có quá ngân sách? |
| **Player build** | Kết quả thực tế trên GPU, quality tier và graphics API đích |

Khi thay một hệ từ Material instance sang MPB, hãy đo cả **chi phí CPU** và **đường batching**. Có thể giảm số Material instances nhưng tăng CPU draw setup trong dự án SRP, hoặc ngược lại. Chỉ đánh giá một thay đổi khi giữ cùng scene, camera, renderer settings và số object.

## 15. Gỡ lỗi: màu không đổi, cả scene đổi hoặc memory tăng

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Đánh một enemy, mọi enemy đỏ theo | Đang sửa `sharedMaterial` dùng chung | Dùng MPB hoặc clone material riêng |
| Material instances tăng sau nhiều lần spawn | Gọi `renderer.material` mà không quản lý cleanup | Cache/clone một lần và Destroy instance |
| MPB SetColor không có tác dụng | Shader không có/không dùng property ID | Kiểm tra `HasProperty`, reference Shader Graph |
| Chỉ một submesh đổi màu ngoài ý muốn | Dùng renderer-level block hoặc sai slot | Dùng `Get/SetPropertyBlock(block, index)` |
| Enemy đổi skin nhưng flash trả về màu cũ | Hai hệ cùng sở hữu `_BaseColor` | Một controller tổng hợp và cập nhật base color |
| Alpha thay đổi nhưng object vẫn opaque | Surface/render state vẫn Opaque | Dùng material state/variant transparent đúng pipeline |
| Bật emission nhưng không phát sáng | Shader keyword/variant hoặc post FX chưa đúng | Kiểm tra property, keyword, bloom/exposure |
| MPB nhiều nhưng CPU draw calls tăng | Renderer rời SRP Batcher path | Benchmark material variants/SRP Batcher |
| Không thấy GPU Instancing | Shader/material/renderer không phù hợp | Kiểm tra instancing support và Frame Debugger |
| Object pool giữ màu từ lượt trước | Không reset MPB/material instance | Reset state ở lifecycle pooling |
| Rời scene nhưng RAM không giảm | Owner persistent giữ material/texture/handle | Theo dõi reference và release đúng vòng đời |
| Bản build khác Editor | Shader variant stripping, quality/pipeline hoặc graphics API | Kiểm tra build log, shader features và thiết bị |

### Quy trình debug sáu bước

1. Xác nhận Renderer nào hiển thị object và **material slot** nào được shader dùng.
2. Kiểm tra material instance hay shared asset; dùng Profiler/Memory Profiler nếu nghi leak.
3. Kiểm tra property ID/type và shader có thật sự đọc property.
4. Kiểm tra material keywords/render queue/texture import nếu không chỉ đổi màu.
5. Kiểm tra MPB renderer-level so với material-index-level, cùng những script có thể ghi đè.
6. Build trên thiết bị đích, kiểm tra Frame Debugger/Profiler/Memory và so sánh khi dùng MPB hoặc material instance.

## 16. Bài thực hành: 100 enemy cùng material, một skin đặc biệt

**Bối cảnh:** dựng scene Unity 3D có 100 enemy cùng prefab/MeshRenderer và **một Material asset chung**. Khi enemy bị đánh, chỉ nó chớp đỏ; một enemy “Elite” được thay skin texture riêng. Scene có pool và có thể unload để vào level khác.

### Dữ kiện

| Hạng mục | Giá trị trong bài tập |
| --- | --- |
| Số enemy | 100 instance cùng prefab |
| Material thường | `EnemyBody`, shader URP Lit có `_BaseColor` |
| Hit flash | Đỏ `0,15 giây` trên đúng enemy |
| Elite skin | Texture riêng gán vào `_BaseMap` |
| Pool | Trả/thuê lại 20 enemy để kiểm tra reset |
| Cấu hình benchmark | So MPB với material instances trên cùng URP/Renderer |
| Tiêu chí nghiệm thu | Không đổi màu hàng loạt; không tăng material count vô hạn; build ổn định |

### Đề bài

1. Tạo `EnemyBody` và gán cho 100 prefab instance; xác nhận mọi enemy thật sự share asset trước khi xử lý.
2. Gắn `HitFlashMPB` và gọi `Flash()` khi một enemy nhận damage; kiểm tra chỉ enemy đó đỏ và tự về màu gốc.
3. Tạo thêm một script quản lý **Elite skin** bằng material clone có owner riêng, chỉ đổi `_BaseMap` và không sửa asset gốc.
4. Dùng prefab có **hai material slots**, thử đổi riêng màu slot 1 bằng `GlassSlotTint`. Xác nhận slot 0 không bị thay.
5. Bật/tắt một hiệu ứng emission phù hợp shader; đối chiếu khác biệt giữa sửa color property và keyword.
6. Cho 20 enemy vào pool rồi lấy lại; xác nhận MPB/flash được reset và skin owner/instance không bị rò.
7. Rời scene, kiểm tra số Material instances và Texture handles còn sống; dọn clone do mình tạo và release texture Addressables đúng owner nếu dùng.
8. Benchmark scene với MPB và với material variants/instances; xem CPU Rendering, SRP Batcher, draw calls, GPU time và peak memory.
9. Chạy build trên thiết bị đích, so sánh cùng GPU/graphics API/quality tier.

### Bảng tự đối chiếu

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Enemy A trúng đòn | Chỉ A chớp đỏ, B không đổi |
| Hết 0,15 giây | A trở lại màu cơ sở đúng |
| Elite đổi skin | Chỉ Elite thay texture; asset chung không đổi |
| Renderer có hai material slots | Slot 1 đổi màu, slot 0 giữ nguyên |
| Shader thiếu `_BaseColor` | Script báo warning hoặc bỏ hiệu ứng, không sửa nhầm property |
| Bật keyword emission | Chỉ hiệu ứng shader có variant hỗ trợ thay đổi |
| Pool nhiều lần | Không giữ flash cũ hoặc nhân đôi clone không cần thiết |
| Unload scene | Clone/texture handle được dọn bởi owner |
| Benchmark MPB | Ghi cả ảnh hưởng SRP Batcher/instancing, không chỉ FPS |
| Bản build | Shader/material/texture đúng, không leak tăng dần |

### Gợi ý phân tích kết quả

Nếu 100 enemy chỉ đổi màu khi bị trúng đòn, **MPB** là giải pháp dễ triển khai nhưng vẫn cần benchmark khi dự án đang hưởng lợi từ SRP Batcher. Nếu mỗi enemy cần một texture và keyword khác hẳn, **material instance** hoặc các material variants có quản lý phù hợp hơn. Nếu phải hiển thị hàng chục nghìn object giống nhau, hãy đánh giá **instancing/batching architecture** và cách shader nhận dữ liệu theo instance trước khi tạo hàng chục nghìn Material riêng.

## 17. Câu hỏi ôn tập

1. Vì sao `Renderer.sharedMaterial` nguy hiểm khi chỉ muốn đổi màu một enemy?
2. `Renderer.material` có thể tạo bản sao lúc nào, và ai cần chịu trách nhiệm dọn instance?
3. MPB khác Material instance ở phạm vi và loại thay đổi như thế nào?
4. Vì sao cần `Shader.PropertyToID` và `Material.HasProperty`?
5. Shader Graph **Reference** khác nhãn hiển thị của property ra sao?
6. Khi Renderer có nhiều submesh, dùng API MPB nào để chỉ thay slot thứ hai?
7. Vì sao chỉ thay `_BaseColor.a` không luôn đủ để làm vật liệu trong suốt?
8. Nếu shader bật emission theo keyword, sửa `_EmissionColor` đơn thuần có luôn tạo đúng kết quả không?
9. Vì sao thay đổi MPB có thể làm giảm lợi ích SRP Batcher dù không tạo Material clone?
10. MPB có tự bật GPU Instancing cho mọi shader/mesh không? Những điều kiện nào cần kiểm tra?
11. Trong prefab pool, reset MPB ở đâu để không có hiệu ứng cũ?
12. Khi texture được load bằng Addressables và gán vào material, ai phải release handle và lúc nào?
13. Tại sao unload scene chưa chắc làm runtime Material instance trong manager persistent biến mất?
14. Cần những số liệu nào để so sánh đúng MPB với Material instances trên URP/HDRP?
15. Làm sao phát hiện một hệ thời tiết sửa shader global property nhưng chưa reset khi chuyển level?

**Kết luận:** Khi điều khiển vật liệu lúc chạy, hãy xác định **phạm vi thay đổi và chủ sở hữu** trước khi chọn API. `sharedMaterial` là tham chiếu dùng chung, `material` có thể tạo instance, MPB ghi đè thuộc tính theo Renderer/slot nhưng có đánh đổi với SRP Batcher, còn Material clone hỗ trợ những thay đổi sâu hơn nhưng phải được dọn. Kết hợp chuẩn tên property của shader, quyền sở hữu texture, lifecycle prefab/scene và phép đo trên thiết bị đích để đạt hình ảnh đúng mà không sinh rò tài nguyên hay chi phí render không kiểm soát.

