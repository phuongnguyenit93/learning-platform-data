# Dùng Frame Debugger để phân tích lệnh render

> **Chương:** Đo hiệu năng  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Frame Debugger** cho biết Unity đang thực hiện những bước render nào trong một khung hình và phân biệt nó với **Profiler**, **GPU Profiler** hay trình phân tích GPU chuyên dụng.
2. Mở công cụ, chọn camera/khung render phù hợp, đi qua từng **render event**, quan sát kết quả trung gian và xác định draw call của một vật thể.
3. Đọc các thông tin **Mesh, Material, Shader, Pass, render target, depth, queue, batching và shader keywords** tùy khả năng phiên bản Unity.
4. Phân biệt **draw call**, **SetPass/state changes**, **SRP Batcher**, **GPU Instancing**, static/dynamic batching và số lượng GameObject.
5. Chẩn đoán trường hợp vật thể bị vẽ nhiều lượt vì shadow, depth, camera stack, post-processing, transparent hoặc UI.
6. Tạo scene C# đối chiếu ba kiểu thiết lập Material, ghi số liệu trước/sau mà không suy đoán FPS từ số event.
7. Xây dựng quy trình kiểm tra trên bản build và phần cứng mục tiêu trước khi quyết định tối ưu render.

## 1. Frame Debugger trả lời câu hỏi gì?

Một màn chơi có 80 đối tượng nhưng Profiler báo nhiều lệnh render hơn mong đợi. Có thể cùng một đối tượng được vẽ ở **shadow map** rồi lại ở **camera color pass**; có thể UI và post-processing tạo thêm event; cũng có thể các material, shader variants hoặc camera phụ khiến Unity không dùng được lối batching dự kiến.

**Frame Debugger** giúp nhìn **trình tự các render event trong khung hình**: Unity thiết lập render target nào, dùng shader pass gì, draw mesh nào và kết quả hiển thị thay đổi ra sao khi thực hiện lần lượt các event. Đây là công cụ để **giải thích nguyên nhân và thứ tự vẽ**, không phải một đồng hồ đo trực tiếp thời gian GPU chính xác cho từng event.

```mermaid
flowchart LR
    A[Scene, Camera, Renderers, Lights, UI] --> B[Render Pipeline]
    B --> C[Render Events: clear, target, draw, blit]
    C --> D[Frame Debugger: duyệt và xem trạng thái]
    C --> E[GPU: xử lý công việc]
    E --> F[Hình ảnh cuối]
    G[Profiler CPU/GPU + thiết bị đích] --> H[Chi phí thực tế]
    D --> I[Giả thuyết tối ưu]
    H --> I
```

| Công cụ | Câu hỏi mạnh nhất | Không nên suy ra |
| --- | --- | --- |
| **Frame Debugger** | Những draw/render events nào tạo nên hình ảnh? Vật thể dùng material/pass/target nào? | Một event luôn bằng một draw call; một event nhất thiết tốn nhiều thời gian GPU. |
| **Unity Profiler – Rendering/CPU** | CPU đang chi cho render submission, batching, script và các hệ khác bao nhiêu? | Chỉ nhìn số batch là biết chính xác bottleneck GPU. |
| **GPU Profiler / GPU timing** | GPU mất bao lâu cho những công việc được công cụ và nền tảng hỗ trợ đo? | Thời gian trong Editor tự động bằng thời gian trên điện thoại/console. |
| **Memory Profiler** | RenderTexture, texture, mesh, material và bộ nhớ khác chiếm bao nhiêu? | Ít draw calls đồng nghĩa luôn ít RAM. |
| **RenderDoc / GPU capture chuyên dụng** | Phân tích sâu pipeline state, texture, shader resources, draw/dispatch khi graphics API hỗ trợ. | Công cụ lúc nào cũng khả dụng trên mọi nền tảng. |

**Nguyên tắc:** dùng Frame Debugger để tìm **cái gì được vẽ và vì sao**, rồi dùng Profiler/GPU capture để xác nhận **nó có thật sự đắt không**.

## 2. Chuẩn bị một trường hợp tái hiện được

Trước khi mở Frame Debugger:

1. Chọn một **scene và một camera** cụ thể. Ghi render pipeline: Built-in, URP hay HDRP; nếu URP/HDRP, ghi phiên bản package, renderer asset và quality level đang dùng.
2. Dừng camera chuyển động hoặc đưa game về một tình huống lặp lại được: cùng vị trí Player, số enemy, UI, ánh sáng và độ phân giải.
3. Đảm bảo Game View dùng đúng aspect/resolution cần so. Nếu có **Camera Stack, minimap, reflection camera hoặc nhiều displays**, xác định camera nào đóng góp vào khung hình.
4. Ghi cấu hình liên quan: shadow distance/cascades, post-processing, MSAA, HDR, render scale, SRP Batcher và chế độ batching/instancing.
5. Với đồ họa khó phân tích, tắt tạm hiệu ứng không liên quan để tìm nguyên nhân; **trả cấu hình thật lại trước khi kết luận về hiệu năng**.

### Mở công cụ

Trong các phiên bản Unity phổ biến, mở **Window > Analysis > Frame Debugger**. Nhấn **Enable** để bắt đầu quan sát các render events, chọn nguồn/camera hoặc player target nếu giao diện và phiên bản hỗ trợ, rồi dùng các nút điều hướng hoặc chọn một event trong danh sách.

Giao diện cụ thể và mức chi tiết trong từng event **khác nhau theo Unity/Render Pipeline/graphics API**. Nếu không thấy mục giống ảnh hướng dẫn từ phiên bản khác, hãy tìm phần tương đương như **Event Information**, **Shader Properties**, **Render Target**, **Meshes** hoặc **Draw Call** thay vì cho rằng renderer không thực hiện bước đó.

**Lưu ý:** Frame Debugger có thể can thiệp quá trình hiển thị để cho xem trạng thái trung gian; tác động này khiến hiệu năng khi đang bật công cụ **không đại diện** cho gameplay bình thường. Không dùng FPS đo trong lúc step sự kiện để báo cáo tối ưu.

## 3. Đọc cây render events theo thứ tự

Ví dụ một khung hình URP 3D có shadow, camera, opaque objects, transparent particle và UI có thể gồm các nhóm sự kiện sau. **Đây là sơ đồ minh họa**, không phải danh sách cố định hay đúng từng tên pass cho mọi renderer/version.

```text
Frame
├─ Setup / Camera / Render Target events
├─ Shadow-map rendering (khi bật và có caster liên quan)
│  ├─ Clear depth
│  └─ Draw shadow-casting mesh / pass
├─ Camera depth / depth-normals / prepass (nếu cần)
├─ Opaque geometry
│  ├─ Draw environment
│  ├─ Draw characters
│  └─ Draw props
├─ Skybox / background (tùy pipeline)
├─ Transparent objects / particles
├─ Post-processing, resolve, copy hoặc blit (tùy cấu hình)
└─ UI / final present (tùy Canvas và camera)
```

| Loại event thấy được | Vai trò | Câu hỏi khi chọn |
| --- | --- | --- |
| **Clear** | Xóa/bắt đầu color, depth hoặc stencil target. | Camera nào clear? Target nào? Có clear thừa do camera phụ không? |
| **Set Render Target / attachment** | Chuyển nơi GPU ghi màu/depth. | Đang render ra shadow map, camera color, depth texture hay RT tạm? |
| **Draw Mesh / Draw Renderer** | Yêu cầu GPU vẽ geometry với một shader pass. | Mesh/submesh nào? Shader, material, pass và trạng thái gì? |
| **Shadow pass** | Tạo dữ liệu depth cho shadow từ góc nhìn Light. | Object đang tạo shadow dù rất nhỏ hoặc không cần thiết? |
| **Depth / DepthNormals pass** | Chuẩn bị dữ liệu depth/normal phục vụ rendering/effect. | Camera/post-effect nào yêu cầu prepass? |
| **Blit / Copy / Resolve** | Sao chép, chuyển/resolve hoặc xử lý ảnh/RT. | Kích thước RT? Có thêm copy do post-processing, MSAA, camera stack không? |
| **Full-screen/post-process draw** | Shader xử lý ảnh thay vì một MeshRenderer bình thường. | Effect nào tạo lượt vẽ toàn màn? Có thể tối ưu băng thông? |
| **UI draw** | Render Canvas/Graphic theo đường vẽ UI của dự án. | Có nhiều canvas/material/clip/mask làm tách lệnh? |

Một số SRP/RenderGraph sẽ nhóm các bước khác với bảng trên hoặc chỉ hiện một phần thông tin. **Không coi mọi mục trong danh sách là draw call.** Một render event có thể là clear, copy, dispatch hoặc thao tác tổ chức render target; các batch/instance có thể được hiển thị theo cách tổng hợp.

### Cách tìm đúng vật thể trong hàng trăm event

1. Chọn camera và nhóm **Opaque** hoặc **Transparent** tương ứng vật liệu của vật thể.
2. Chọn từng Draw event và xem thông tin Mesh/Shader/Material, tên GameObject nếu công cụ cung cấp.
3. Quan sát **render target preview** trước/sau event để nhận biết vật thể được thêm vào khung hình ở đâu; khi ở shadow/depth pass, preview thường **không phải màu cuối cùng**.
4. Kiểm tra cùng MeshRenderer có xuất hiện ở **shadow caster** và **camera color** không; ghi rõ mỗi lần vẽ có nhiệm vụ khác nhau.
5. Tạm tắt renderer của object trong scene thử và so **các event liên quan** ở lần capture tiếp theo. Đừng chỉ nhìn tổng event count.

## 4. Phân tích một draw: Mesh, Material, Shader và Pass

Khi chọn một draw event, các dữ kiện quan trọng gồm:

| Dữ kiện | Ý nghĩa khi chẩn đoán |
| --- | --- |
| **Mesh và Submesh** | Một MeshRenderer có mesh nhiều submesh/material có thể cần nhiều draw; số GameObject không phải số draw. |
| **Material và Shader** | Shader có tương thích pipeline không? Nhiều đối tượng dùng chung shader/material hay nhiều variant? |
| **Shader Pass / LightMode** | Pass đang phục vụ forward, depth-only, shadow-caster hay hiệu ứng khác? |
| **Shader Keywords / Variant** | Keyword thay đổi có thể tạo variant khác, ngăn chia sẻ một số trạng thái/batch; tên keyword tùy shader. |
| **Render Queue, Blend, ZWrite, ZTest, Cull** | Opaque hay Transparent? Có depth write? Có thể bị overdraw/sorting không? |
| **GPU instancing / batch info** | Nhiều instance có được nhóm cùng draw theo điều kiện không? |
| **Render Target** | Đang vẽ màu cuối, shadow map, depth texture hay texture trung gian? |
| **Pass Count / Cameras** | Cùng vật thể có thể được vẽ nhiều lần vì shadow, depth, reflection hoặc camera phụ. |

Đối với **MeshRenderer** có nhiều material slots, mỗi slot thường ánh xạ tới một submesh/pass cần xử lý; với **SkinnedMeshRenderer** còn có chi phí skinning mà Frame Debugger không tự đo đầy đủ. Cùng một mesh xuất hiện nhiều lần **không nhất thiết là bug**: cần xem pass, camera và target trước khi kết luận vẽ dư.

### Draw calls và SetPass calls không giống nhau

- **Draw call / render submission:** một lệnh/nhóm lệnh yêu cầu render hình học hoặc ảnh; số cách GPU nhận lệnh còn tùy batching, instancing, API và pipeline.
- **SetPass / state setup:** công việc thiết lập shader pass/render state trước các draw có thể có chi phí CPU. Nhiều material dùng cùng shader vẫn có thể cần những giá trị material khác nhau.
- **Shader variant:** cùng shader asset nhưng keyword khác có thể là chương trình/biến thể khác; việc đổi variant thường ảnh hưởng khả năng tái sử dụng state.

Không suy rằng **hai Material asset = hai SetPass** trong mọi trường hợp, cũng không suy rằng **hai GameObject = hai draw**. Phải quan sát event/Profiler trên đúng pipeline và build.

## 5. Đọc kết quả batching đúng cách

Unity có nhiều cơ chế giảm chi phí gửi lệnh render, nhưng mục tiêu và điều kiện áp dụng **không giống nhau**.

| Cơ chế | Tối ưu chính | Điều kiện/giới hạn cần kiểm tra |
| --- | --- | --- |
| **Static Batching** | Gộp dữ liệu mesh của những vật thể tĩnh theo điều kiện để giảm chi phí draw/state. | Flag/static batching settings, mesh/material/renderer, bộ nhớ tăng do dữ liệu mesh; không áp như nhau cho đối tượng spawn động. |
| **Dynamic Batching** | Có thể nhóm một số mesh nhỏ động trong điều kiện giới hạn. | Ngưỡng/thuật toán, shader, transform và pipeline; có thể tốn CPU hơn lợi ích trên GPU hiện đại. |
| **GPU Instancing** | Vẽ nhiều instance cùng mesh/material tương thích bằng lệnh instanced hoặc cơ chế render tương ứng. | Shader/material hỗ trợ instancing, dữ liệu per-instance và cấu hình renderer/API. |
| **SRP Batcher** | Giảm **CPU render state setup** khi các draw dùng SRP shader tương thích. | Chủ yếu trong URP/HDRP; bố trí constant buffers và shader variant đúng; **không nhất thiết làm giảm draw-call count**. |
| **SRP Batch vs GPU Instance** | Hai con đường giảm overhead khác nhau, có thể tương tác/ưu tiên riêng. | Không cộng số lợi ích giả định; quan sát bằng Profiler và Frame Debugger. |

Ví dụ 48 cube dùng cùng material có thể vẫn hiện nhiều lệnh draw, nhưng được **SRP Batcher** xử lý với overhead thiết lập state thấp. Nếu chỉ nhìn 48 đối tượng và 48 draw rồi kết luận “batching không hoạt động”, bạn có thể bỏ qua lợi ích thực tế của SRP Batcher.

### `MaterialPropertyBlock` và vật liệu riêng

- `renderer.sharedMaterial`: tham chiếu material được chia sẻ. Phù hợp khi nhiều renderer dùng cùng cấu hình; không tự thay đổi asset từ script thử nghiệm.
- `renderer.material`: khi truy cập có thể tạo **material instance** cho riêng renderer; dùng tùy tiện trên hàng trăm object có thể gây thêm memory và cần dọn instance đã tạo.
- `MaterialPropertyBlock`: thay tham số theo renderer mà không phải clone Material asset. Tuy nhiên, trong nhiều cấu hình URP/HDRP, dùng PropertyBlock làm renderer **không đi theo đường SRP Batcher**; có thể phù hợp hướng **GPU Instancing** hoặc yêu cầu riêng, cần đo.
- **Material khác nhau không có nghĩa chắc chắn không batch:** cùng shader variant và layout tương thích, SRP Batcher vẫn có thể giúp nhiều material. Mặt khác, hai material có keyword/pass/render queue khác nhau có thể dẫn tới nhiều lượt đổi trạng thái.

**Không dùng Frame Debugger để đo “bao nhiêu ms tiết kiệm nhờ batching” trực tiếp.** Xem số lượng event, nhóm batch/instancing và thông tin pass, sau đó so thời gian **CPU Rendering** hoặc GPU trên cùng điều kiện trong Profiler/build.

## 6. Built-in, URP và HDRP hiển thị khác nhau thế nào?

| Pipeline | Đặc điểm thường gặp trong Frame Debugger | Cần chú ý |
| --- | --- | --- |
| **Built-in Render Pipeline** | Các lượt forward/deferred, shadow, camera và image effects theo thiết lập. | Draw của cùng object có thể qua nhiều light/pass; static/dynamic batching tùy cấu hình. |
| **URP** | Các nhóm render pass của renderer đang chọn: shadow, depth, opaque, skybox, transparent, copy/post-processing và camera stacking khi dùng. | Forward/Deferred, 2D Renderer, RenderGraph và URP Asset có thể tạo danh sách event khác nhau. |
| **HDRP** | Nhiều pass phục vụ depth, lighting, shadow, transparency, volumetric và post-processing theo chất lượng. | Không so số event thô với Built-in rồi suy HDRP kém tối ưu; đường dựng hình khác nhau. |

Trong **URP 2D Renderer**, SpriteRenderer và 2D Lights có cách render riêng; ví dụ cube/MeshRenderer của bài ở mục 7 nên thực hành trên **camera URP 3D Forward** hoặc một scene Built-in 3D để phân tích theo đúng giả định. Nếu dự án đang dùng HDRP hoặc renderer tùy biến, hãy tìm pass tương ứng thay vì kỳ vọng tên `DrawOpaqueObjects` luôn xuất hiện.

Với các phiên bản có **RenderGraph**, Frame Debugger có thể trình bày nhóm pass, render target và copy khác so với bản Unity cũ. Một số bước được tối ưu, loại bỏ, gộp hoặc không hiển thị theo cách một-một với bản thiết kế. Khi đo before/after, **giữ cùng Unity version và renderer settings**; nâng package pipeline giữa hai lần đo là một biến gây nhiễu lớn.

### Camera và UI cũng có thể tăng số event

Một camera chuyên vẽ minimap vào RenderTexture, camera overlay trong URP Camera Stack hoặc camera phản chiếu có thể tạo **một chuỗi render events mới**. Canvas **Screen Space - Overlay** có thể được vẽ ở giai đoạn khác với Canvas gắn camera. Khi thấy object xuất hiện nhiều lần, xác nhận **camera/target** của từng draw trước khi quy lỗi cho batching.

## 7. Ví dụ C#: tạo 48 cube để kiểm tra lệnh render

Bài thử dùng một script tạo **8 cột × 6 hàng = 48 cube** ở runtime với ba chế độ. Mục đích là tạo dữ liệu so sánh dễ lặp:

1. **Shared**: 48 renderer cùng tham chiếu một Material asset.
2. **Alternating**: các cube xen kẽ giữa hai Material asset; khác biệt quan sát được còn phụ thuộc chúng có cùng shader/keyword/pass hay không.
3. **PropertyBlock**: các cube dùng một Material nhưng có màu riêng qua `MaterialPropertyBlock`.

Tạo file **`FrameDebuggerComparison.cs`** trong một project Unity 3D có Camera thấy toàn bộ bảng cube:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

[DisallowMultipleComponent]
public sealed class FrameDebuggerComparison : MonoBehaviour
{
    public enum TrialMode
    {
        Shared,
        Alternating,
        PropertyBlock
    }

    [Header("Materials")]
    [SerializeField] private Material primaryMaterial;
    [SerializeField] private Material secondaryMaterial;
    [SerializeField] private string tintPropertyName = "_BaseColor";

    [Header("Scene grid")]
    [SerializeField, Range(1, 20)] private int columns = 8;
    [SerializeField, Range(1, 20)] private int rows = 6;
    [SerializeField, Min(1f)] private float spacing = 1.6f;
    [SerializeField] private TrialMode startupMode = TrialMode.Shared;

    private readonly List<GameObject> spawned =
        new List<GameObject>();
    private MaterialPropertyBlock block;

    private void Start()
    {
        block = new MaterialPropertyBlock();
        Rebuild(startupMode);
    }

    // Có thể gán cho UI Buttons, gọi khi đang ở Play Mode.
    public void ShowShared() => Rebuild(TrialMode.Shared);
    public void ShowAlternating() => Rebuild(TrialMode.Alternating);
    public void ShowPropertyBlock() => Rebuild(TrialMode.PropertyBlock);

    private void Rebuild(TrialMode mode)
    {
        ClearSpawned();

        if (primaryMaterial == null)
        {
            Debug.LogError("Thiếu Primary Material.", this);
            return;
        }

        if (mode == TrialMode.Alternating &&
            secondaryMaterial == null)
        {
            Debug.LogError("Thiếu Secondary Material.", this);
            return;
        }

        int tintId = Shader.PropertyToID(tintPropertyName);
        bool hasTint = primaryMaterial.HasProperty(tintId);
        if (mode == TrialMode.PropertyBlock && !hasTint)
            Debug.LogWarning("Shader thiếu thuộc tính màu được chọn.", this);

        for (int y = 0; y < rows; y++)
        {
            for (int x = 0; x < columns; x++)
            {
                GameObject cube = GameObject.CreatePrimitive(
                    PrimitiveType.Cube);
                cube.name = $"TestCube_{x}_{y}";
                cube.transform.SetParent(transform, false);
                cube.transform.localPosition = new Vector3(
                    (x - (columns - 1) * 0.5f) * spacing,
                    (y - (rows - 1) * 0.5f) * spacing, 0f);

                Renderer renderer = cube.GetComponent<Renderer>();
                bool useSecondary = mode == TrialMode.Alternating &&
                    (x + y) % 2 == 1;
                renderer.sharedMaterial = useSecondary
                    ? secondaryMaterial : primaryMaterial;

                // Giữ ca thử không phụ thuộc shadow pass.
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                renderer.receiveShadows = false;

                if (mode == TrialMode.PropertyBlock && hasTint)
                {
                    block.Clear();
                    float t = columns <= 1 ? 0f
                        : x / (float)(columns - 1);
                    block.SetColor(tintId, Color.Lerp(
                        Color.blue, Color.yellow, t));
                    renderer.SetPropertyBlock(block);
                }

                spawned.Add(cube);
            }
        }
    }

    private void ClearSpawned()
    {
        foreach (GameObject obj in spawned)
        {
            if (obj == null) continue;
            obj.SetActive(false);
            Destroy(obj); // Hoàn tất cuối frame; đợi ổn định trước capture.
        }
        spawned.Clear();
    }

    private void OnDestroy()
    {
        ClearSpawned();
    }
}
```

### Chuẩn bị để kết quả có nghĩa

1. Dùng project **Built-in 3D** hoặc **URP 3D** đã cấu hình renderer tương thích MeshRenderer. Tạo một Camera nhìn dọc trục Z tới bảng cube; đặt camera đủ xa hoặc dùng Orthographic để thấy cả 48 cube.
2. Tạo `M_Primary` và `M_Secondary`, ban đầu dùng **shader Lit/Standard tương ứng cùng pipeline**, opaque, không hiệu ứng đặc biệt; có thể chọn màu khác để thấy hai material.
3. Đặt `FrameDebuggerComparison` lên GameObject rỗng tại gốc tọa độ, gán hai Material. Với URP Lit thường dùng property `_BaseColor`, với Built-in Standard thường là `_Color`; chỉnh `tintPropertyName` theo shader thực tế.
4. Play Mode, mở Frame Debugger, chọn camera Game. Trong chế độ Shared, tìm các Draw events tương ứng cube. So với Alternating và PropertyBlock bằng ba phương thức public hoặc UI Buttons.
5. **Tắt Frame Debugger hoặc capture lại sau khi bấm chuyển chế độ**. Vì `Destroy` trì hoãn đến cuối frame, nên cho scene chạy ổn định ít nhất vài frame trước mỗi lần đo, tránh ghi nhận cả cube cũ và cube mới.
6. Trong lượt thử riêng, bật shadow casting cho một số renderer hoặc thêm camera/transparent object để thấy **pass phát sinh**. Không gộp bước đó vào số liệu so ba mode ban đầu.

**Giới hạn của code:** `GameObject.CreatePrimitive` còn tạo Collider; collider không phải nguyên nhân chính của draw calls trong bài nhưng có thể tăng chi phí physics nếu scene dùng chúng. Script chỉ tạo object khi chuyển mode, không cấp phát mỗi `Update`. Việc tạo runtime object không tự chứng minh **static batching** đã chạy; khi cần so static batching, phải chuẩn bị một scene với static geometry được cấu hình và build phù hợp.

### Đọc đúng kết quả của ba chế độ

| Chế độ | Điều chắc chắn từ cách dựng scene | Điều **phải đo**, không tự kết luận |
| --- | --- | --- |
| Shared | 48 renderer, cùng một Material tham chiếu. | Số draw, SetPass, SRP Batch/instancing thực tế. |
| Alternating | 48 renderer, xen kẽ hai Material. | Hai Material có thực sự tăng state changes? Chúng có cùng shader variant không? |
| PropertyBlock | 48 renderer, một Material tham chiếu, mỗi renderer có override màu. | Có mất SRP Batcher eligibility? Có instancing hoặc con đường khác không? |

Một số thay đổi material chỉ khác **màu** sẽ không làm xuất hiện SetPass mới như bạn kỳ vọng. Muốn kiểm tra chi phí **shader variant**, cần một test **riêng** với keyword/pass khác, giữ mọi điều kiện khác không đổi. Không cố tình tạo một so sánh “chắc chắn chậm” rồi khái quát cho mọi shader/pipeline.

## 8. Dùng Frame Debugger để truy nguyên các vấn đề thường gặp

### A. Một vật thể xuất hiện nhiều lần trong event list

Đừng kết luận ngay là **render trùng**. Hãy chọn từng event và đối chiếu **camera**, **render target**, **shader pass** và thời điểm:

- `ShadowCaster`: object đóng góp dữ liệu cho shadow map, chưa phải màu cuối của camera.
- `DepthOnly`/`DepthNormals`: camera hoặc hiệu ứng cần depth/normal; việc vẽ thêm có thể là chủ ý.
- `Forward`/`GBuffer`: lượt render bề mặt phục vụ màu hoặc dữ liệu lighting.
- Camera reflection/minimap/overlay: cùng geometry được vẽ từ góc khác hoặc trên một render target khác.

Sau đó thử tắt shadow casting, depth-dependent effect hoặc camera phụ **từng thứ một** để xem event nào biến mất. Nếu object không cần đổ bóng, có thể tắt `Cast Shadows` trên renderer; nhưng phải đánh giá chất lượng hình ảnh, không tắt đồng loạt để lấy số liệu đẹp.

### B. Sprite/particle trong suốt làm tăng GPU cost

Trong Frame Debugger, tìm nhóm transparent và quan sát **Render Queue**, Blend, Depth State, thứ tự vẽ. Nhiều quad alpha chồng lên cùng pixel có thể gây **overdraw**; Frame Debugger cho thấy chuỗi draw và trạng thái, nhưng **không tự đo chính xác số lần mỗi pixel được tô**.

Để kiểm tra overdraw, phối hợp chế độ quan sát overdraw trong Editor nếu phiên bản/renderer hỗ trợ hoặc công cụ GPU capture. Giảm vùng phủ, lớp alpha chồng, particle ở ngoài màn và cân nhắc alpha clipping khi phù hợp art style; đừng đổi hết sang opaque nếu trò chơi thật sự cần trong suốt.

### C. Bật post-processing đột nhiên có nhiều blit/copy

Ghi danh sách render target và pass trước/sau khi bật bloom, color grading, anti-aliasing hoặc camera stacking. Một hiệu ứng có thể thêm **full-screen render passes**, texture tạm, copy hoặc resolve. Tuy nhiên có phiên bản SRP dùng RenderGraph để tối ưu/ghép các bước, nên **số event tăng không tự chứng minh GPU time tăng tương ứng**.

Đo riêng GPU time, resolution/render scale và memory render target trên cùng thiết bị. Nếu hiệu ứng không cải thiện trải nghiệm tương xứng, cân nhắc giảm chất lượng hoặc tắt trên quality tier thấp.

### D. UI có quá nhiều draw dù chỉ vài nút

Quan sát các UI draw events và nhóm theo Canvas, material, texture/atlas, clipping và mask khi thông tin hiển thị. Nhiều Canvas độc lập hoặc UI dùng texture/material khác có thể làm tách batch. Thử:

- Dùng Sprite Atlas thích hợp để giảm thay đổi texture.
- Bỏ những Image trang trí không cần xuất hiện hoặc phần alpha phủ toàn màn.
- Phân vùng Canvas tĩnh và Canvas thường xuyên đổi nội dung **sau khi đo**, vì tách Canvas cũng có thể làm tăng draw calls.
- Kiểm tra masking, TextMeshPro materials và sorting order; không xóa mask chỉ để giảm số event khi mask cần cho trải nghiệm.

**Lưu ý:** UI performance còn nằm ở **Canvas rebuild, layout, raycast và CPU**, những phần Frame Debugger không thay thế Profiler UI.

### E. Nhân vật có nhiều material slots

Chọn render event của nhân vật, xem **Mesh/Submesh** và material slot. Một SkinnedMeshRenderer với ba submesh có thể cần nhiều draw cho một pass. Nếu các slot thực sự dùng cùng cách shading và atlas texture, có thể cân nhắc hợp nhất material/submesh từ pipeline asset; nhưng **sửa mesh có chi phí authoring và rủi ro mất variation**. Kiểm chứng bằng Frame Debugger và Profiler trước khi thay dữ liệu nguồn.

## 9. Quy trình đo trước/sau có thể tin cậy

Frame Debugger giúp tạo **giả thuyết**. Một kết luận tối ưu cần số liệu từ công cụ đo thời gian và môi trường giống nhau.

```mermaid
flowchart TD
    A[Chọn cảnh / camera / thiết bị đích] --> B[Capture baseline]
    B --> C[Phân loại render events]
    C --> D[Đặt giả thuyết: pass, material, camera hay transparency?]
    D --> E[Thay đúng một biến]
    E --> F[Capture Frame Debugger lần nữa]
    F --> G[Đo CPU Rendering + GPU frame time trên build]
    G --> H{Có cải thiện đủ và hình ảnh đúng?}
    H -->|Có| I[Ghi cấu hình, giữ thay đổi]
    H -->|Không| J[Hoàn nguyên và kiểm tra giả thuyết khác]
```

**Ví dụ một phiếu đo:**

| Thông tin | Baseline | Sau một thay đổi |
| --- | --- | --- |
| Unity version, pipeline, graphics API | Ghi rõ | **Giữ nguyên** |
| Device/OS, quality, resolution, render scale | Ghi rõ | **Giữ nguyên** |
| Camera và vị trí Player | Cố định | **Giữ nguyên** |
| Opaque / shadow / transparent / UI events | Ghi số **thực đo** theo nhóm | Ghi số **thực đo** |
| Draw calls / SetPass calls từ Profiler | Ghi số **thực đo** | Ghi số **thực đo** |
| SRP Batcher/Instancing được dùng? | Ghi bằng chứng | Ghi bằng chứng |
| CPU Rendering time, GPU frame time | Trung vị hoặc thống kê trên nhiều frame | Đo cùng phương pháp |
| Chất lượng ảnh, shadow, sorting | Chụp hình đối chiếu | Kiểm tra không sai khác ngoài ý muốn |

Nếu 60 FPS là mục tiêu, ngân sách trung bình một frame khoảng:

\[
t_\text{frame}=\frac{1000\text{ ms}}{60}\approx16.67\text{ ms}.
\]

Với mục tiêu 30 FPS, khoảng **33.33 ms**. Đây là **ngân sách toàn frame** theo FPS, không phải giới hạn riêng cho Rendering. Một bản build bị chặn bởi VSync hoặc targetFrameRate có thể hiển thị FPS khác với năng lực thô; cần phân tích **CPU/GPU timings**, không chỉ nhìn một con số FPS.

### So sánh có kiểm soát

1. Ghi cảnh **baseline** với mức tải đủ thực tế, không chỉ một cube cô lập nếu game dự kiến có 1000 vật thể.
2. Bật Frame Debugger, tìm **nhóm event bất thường** và chụp thông tin pass/material/render target.
3. Tắt Frame Debugger khi đo **thời gian** để tránh ảnh hưởng đo.
4. Thay **một biến**: ví dụ giảm shadow casters, thay material, bỏ camera minimap hoặc giảm post-process quality.
5. Capture lần nữa trong tình huống tương đương và đo Profiler/GPU time trên cùng target. Dùng nhiều frame và cảnh lặp để tránh một spike nhất thời.
6. Giữ thay đổi chỉ nếu **ảnh vẫn đúng và số đo cải thiện** đáng kể. Một tối ưu giảm SetPass nhưng tăng overdraw hoặc memory có thể là đánh đổi không phù hợp.

## 10. Bài thực hành: tìm lý do scene tạo nhiều render events

**Bối cảnh:** bạn đang phát triển game Unity 3D, cần kiểm tra liệu 48 đạo cụ giống nhau có được render hiệu quả, rồi quan sát shadow/transparent/UI làm tăng sự phức tạp của frame ra sao.

### Chuẩn bị

| Yếu tố | Dữ kiện để làm bài |
| --- | --- |
| Scene | Một Camera nhìn thấy tất cả cube, không có vật che chính. |
| Số cube | **8 cột × 6 hàng = 48 GameObject**, mỗi cube có MeshRenderer. |
| Mesh nguồn | Unity cube primitive, **12 tam giác** cho một mesh trước các lượt/pass. |
| Material ban đầu | Một Material opaque tương thích Built-in 3D hoặc URP 3D đang chạy. |
| Chế độ thử | `Shared`, `Alternating`, `PropertyBlock` theo script mục 7. |
| Shadow ở ba ca so sánh | Renderer của cube **Cast Shadows = Off**, `Receive Shadows = false`. |
| Những thứ giữ cố định | Camera, resolution, lighting, pipeline, quality, vị trí cube. |
| Ca phụ | Bật shadow, thêm transparent overlay, thêm UI/camera phụ **từng ca riêng**. |

**Số liệu có thể tính trước:** 48 cube nhân 12 tam giác/mesh là **576 tam giác nguồn** nếu xét đúng một lượt vẽ của toàn bộ 48 cube. Điều này **không đồng nghĩa GPU xử lý đúng 576 tam giác cho toàn frame**: còn culling, instancing, batching, shadow/depth passes và những đối tượng khác. Bạn cũng **không thể suy chính xác số draw calls** từ 48 GameObject khi chưa xem điều kiện batching/pipeline.

### Phần A — Đọc draw call của một cube

1. Tạo scene 3D, gắn `FrameDebuggerComparison`, chọn `8×6`, mode `Shared`. Gán primary Material hợp lệ và chạy Play Mode.
2. Xác nhận 48 cube nằm trong tầm nhìn, không bị cắt bởi near/far plane hoặc culling mask của Camera.
3. Mở Frame Debugger, chọn camera đang vẽ bảng cube, đi tới nhóm opaque. Chọn một draw của cube và ghi **shader**, **pass**, **material**, **mesh/submesh**, **render target**.
4. Ghi số draw events liên quan tới cube, nhưng **không** coi tổng render events của frame bằng số cube. Kiểm tra còn clear, post-process hoặc UI hay không.
5. Ghi thông tin **Batching/Instancing/SRP** nếu công cụ cung cấp. So với **Profiler Rendering** trong lần đo không bật Frame Debugger.

### Phần B — So ba kiểu sử dụng Material

1. Chuyển sang `Alternating`, đợi các object cũ được Destroy và frame ổn định rồi capture lại. Kiểm tra 24 cube dùng primary và 24 cube dùng secondary khi mọi object đang nhìn thấy.
2. Xem hai material có cùng shader/pass/keyword/queue không. Nếu chỉ khác màu, dự đoán **không chắc** SetPass hay draw count tăng; đo rồi giải thích kết quả.
3. Chuyển sang `PropertyBlock`, đợi ổn định. Tìm dấu hiệu SRP Batcher bị thay đổi trong URP/HDRP và so CPU Rendering/GPU time. Nếu pipeline/shader không hỗ trợ SRP Batcher hoặc property `_BaseColor` không tồn tại, **ghi điều kiện đó** và không kết luận sai.
4. Mỗi lần đổi mode, bảo đảm **camera, resolution và shadow giống nhau**; không bật một cài đặt chất lượng khác trong khi đo.

### Phần C — Xác định các pass phát sinh

1. Bật lại shadow casting cho một nhóm cube trong một **ca test khác**, dùng Light có shadow phù hợp. Tìm Draw events của **shadow map** và so pass với camera color.
2. Thêm một quad/particle transparent phủ một phần camera, quan sát render queue, blend/depth và thứ tự transparent. Thử nhiều lớp chồng nhau rồi kiểm tra overdraw bằng công cụ phù hợp.
3. Bật một post-process hoặc thêm camera minimap riêng, capture và xác định nhóm render events mới. Ghi mục tiêu của từng target/camera.
4. Thêm HUD Canvas với vài icon; quan sát UI draw, thay đổi texture/material hoặc mask theo một ca độc lập để xem batching.
5. Cuối cùng, tắt Frame Debugger và đo CPU/GPU timings trong **build thử nghiệm** trên thiết bị mục tiêu nếu có.

### Bảng tự đối chiếu

| Kết luận cần đạt | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| Bảng có 8×6 cube. | **48 object**. | Phép nhân số lượng, không phải số draw. |
| Một cube primitive có 12 tam giác nguồn. | **Đúng**. | Dữ liệu mesh chuẩn của cube. |
| 48 cube một lượt tương ứng 576 tam giác nguồn. | **Đúng trong giả định**. | Không tính các pass phụ hoặc object khác. |
| 48 cube luôn có đúng 48 draw calls. | **Sai**. | Batching/instancing/submesh/pass/culling tác động. |
| Hai Material asset luôn buộc SetPass tăng. | **Sai**. | Còn phụ thuộc shader/pass/variant và SRP path. |
| SRP Batcher luôn làm draw count giảm. | **Sai**. | Chủ yếu giảm CPU setup overhead. |
| Dùng PropertyBlock luôn tăng FPS. | **Sai**. | Có thể mất SRP Batcher; phải đo. |
| Một event shadow và một event camera color của cùng cube là render dư không cần thiết. | **Không thể kết luận**. | Phục vụ hai pass khác nhau. |
| 60 FPS tương ứng ngân sách trung bình 16.67 ms/frame. | **Đúng**. | Chưa phân bổ riêng CPU/GPU. |
| Frame Debugger một mình chứng minh GPU time đã giảm. | **Sai**. | Cần GPU timing/Profiler. |

**Kết quả chưa thể điền sẵn:** số draw, SetPass và GPU ms của từng ca phụ thuộc pipeline, graphics API, visibility, settings, Unity version và thiết bị. Người học phải lấy **kết quả thực đo**, không sao chép một con số giả làm benchmark.

## 11. Những lỗi thường gặp khi sử dụng Frame Debugger

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Không thấy draw của object. | Object ngoài frustum, layer bị cull, Renderer disabled, scene camera khác hoặc shader không render. | Chọn đúng Camera/target, kiểm tra culling mask, bounds, Renderer và Game View. |
| Thấy nhiều event hơn số mesh. | Shadow/depth, nhiều submesh/material, nhiều camera, post-process và UI. | Phân loại theo Pass và Render Target trước khi đếm. |
| Không thấy mục SRP Batcher. | Built-in pipeline, shader không tương thích hoặc UI thay đổi giữa các Unity version. | Xác định pipeline, shader/layout, Inspector và Profiler. |
| Alternating Material không đổi số event. | Hai Material chung shader variant và đường batch hiệu quả. | So shader/pass/keyword, SetPass và CPU Rendering time. |
| PropertyBlock có màu đúng nhưng chậm hơn. | Mất điều kiện SRP Batcher trong SRP hoặc tăng việc cập nhật per-instance. | Profile CPU Rendering/Batcher và kiểm tra GPU Instancing. |
| Capture cho thấy vật thể hai lần. | Shadow hoặc depth prepass và color pass. | Xem LightMode/pass/target để phân biệt mục đích. |
| Không có sự kiện post-processing. | Effect tắt, renderer không dùng effect đó hoặc pass được tối ưu/nhóm khác. | Kiểm tra camera/Volume/renderer asset và UI phiên bản. |
| FPS tụt mạnh chỉ khi mở Frame Debugger. | Công cụ can thiệp hiển thị và bước render. | Đo thời gian khi công cụ tắt. |
| Capture Editor khác player. | Quality, graphics API, resolution, shader variants hoặc platform renderer khác. | Ghi cấu hình và thử capture player nếu nền tảng hỗ trợ. |
| UI draw phình to sau khi thêm panel. | Mask, Canvas riêng, material/texture khác và vùng alpha chồng. | Frame Debugger kết hợp Profiler UI/overdraw. |
| Lặp phép đo nhưng số draw dao động. | Camera/object chuyển, particle spawning, LOD/occlusion culling, dynamic resolution. | Khóa tình huống, đợi ổn định và ghi nhiều mẫu. |

## 12. Câu hỏi tự kiểm tra

1. Frame Debugger khác GPU Profiler ở câu hỏi nào?
2. Vì sao không thể lấy tổng render events làm tổng draw calls?
3. Khi một nhân vật xuất hiện trong cả `ShadowCaster` và `Forward`, cần kiểm tra điều gì trước khi tối ưu?
4. Vì sao một MeshRenderer nhiều submesh có thể tạo nhiều draw?
5. `SetPass` khác draw call thế nào, và tại sao ít draw không luôn tương ứng ít CPU?
6. SRP Batcher chủ yếu tối ưu chi phí nào? Nó có bắt buộc gộp 48 cube thành một draw không?
7. Vì sao dùng `MaterialPropertyBlock` có thể không phù hợp khi ưu tiên SRP Batcher?
8. Tại sao transparent particle làm chậm GPU dù SetPass có thể thấp?
9. Nếu chỉ bật Bloom và có thêm full-screen passes, cần xác minh gì trước khi kết luận Bloom là bottleneck?
10. Vì sao Frame Debugger của URP và Built-in không nhất thiết có cùng tên/số sự kiện?
11. Tại sao không đo FPS khi công cụ đang bật rồi coi đó là hiệu năng player?
12. Với mục tiêu 60 FPS, ngân sách frame là bao nhiêu ms?

**Gợi ý đáp án:** (1) Thứ tự/nội dung render so với thời gian GPU. (2) Có clear, target, copy, post và batch/instancing. (3) Pass/camera/target, mục đích shadow hay màu. (4) Có nhiều submesh/material/pass. (5) Draw gửi hình học, SetPass đổi/thiết lập state; CPU cost phụ thuộc đường batch và API. (6) CPU state setup; không bắt buộc giảm draw count. (7) Renderer có thể không dùng đường SRP Batcher; cần profile. (8) Nhiều pixel được tô chồng. (9) GPU timings, render scale, ảnh cuối và chất lượng. (10) Kiến trúc pipeline/renderer khác. (11) Công cụ làm thay đổi điều kiện render. (12) Khoảng **16.67 ms**.

## Kết luận

**Frame Debugger** là công cụ để hiểu Unity dựng một frame bằng những **render events** nào, từ clear/render target tới mesh draw, shadow, transparent, UI và hậu xử lý. Khi chọn từng event, hãy đọc **Mesh–Material–Shader–Pass–Target** rồi đối chiếu camera, queue và cơ chế batching; không đánh đồng số GameObject, draw calls, SetPass và thời gian GPU. Với Built-in, URP hay HDRP, danh sách pass có thể khác nhưng cách đặt câu hỏi vẫn giống nhau: **vật thể được vẽ ở đâu, vì sao và có cần lượt vẽ ấy không?** Chỉ sau khi xác định nguyên nhân bằng Frame Debugger, so sánh một thay đổi có kiểm soát và đo Profiler/GPU time trên thiết bị đích, nhóm phát triển mới có cơ sở giữ lại một tối ưu render có lợi thật sự.


