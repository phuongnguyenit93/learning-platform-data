# Đánh giá batching, GPU instancing và tương thích vật liệu

## 1. Vì sao ít draw call hơn chưa chắc game chạy nhanh hơn?

Một level Unity có 1.200 cây, đá và thùng gỗ. Artist thấy tất cả dùng một vài Material nên nghĩ GPU có thể vẽ chúng bằng một lệnh. Lập trình viên bật **GPU Instancing**, sau đó chuyển sang **SRP Batcher**, nhưng Game View vẫn hiển thị nhiều draw calls. Khi thử **Static Batching**, số batch có giảm, còn GPU frame time lại gần như không đổi. Vậy cách nào hiệu quả?

Muốn trả lời cần tách **công việc CPU phát lệnh render**, **số lệnh/pass thực tế**, **tải GPU**, **bộ nhớ hình học** và **điều kiện tương thích shader/material**. Các kỹ thuật batching không thay thế lẫn nhau: có kỹ thuật làm giảm chi phí thiết lập trạng thái nhưng vẫn giữ nhiều draw calls; có kỹ thuật vẽ nhiều instance trong ít lệnh nhưng gây culling thô hơn; có kỹ thuật đổi thêm bộ nhớ lấy ít công việc CPU hơn.

Trong module `GAME_UNITY`, chủ đề thuộc chương **Tối ưu GPU** và liên hệ với Scene, GameObject/Prefab, shader/material, quản lý tài nguyên, C# và MonoBehaviour, chất lượng hình ảnh cùng Profiler trên thiết bị đích.

Sau bài, bạn có thể:

1. Phân biệt **SRP Batcher**, **GPU Instancing**, **Static Batching** và **Dynamic Batching**, kể cả khi nào chúng không áp dụng.
2. Xác định những yếu tố khiến đối tượng không thể chia sẻ batch: mesh, material, shader variant, property overrides, lighting, sorting, render pass.
3. Tránh vô tình tạo Material instance bằng `renderer.material` hoặc phá đường SRP Batcher bởi `MaterialPropertyBlock` không phù hợp.
4. Tạo một phép thử instancing có nhiều vật thể giống nhau bằng C# và biết giới hạn về bounds/culling.
5. Đọc **Frame Debugger**, **Profiler CPU/Rendering/GPU** và thống kê draw calls/SetPass theo cùng camera, pipeline và quality.
6. Kết luận có nên dùng batching hay không dựa trên **đường găng** và chất lượng gameplay, thay vì một chỉ số duy nhất.

**Phạm vi:** các tùy chọn hỗ trợ khác nhau giữa **Built-in Render Pipeline**, **Universal Render Pipeline (URP)**, **High Definition Render Pipeline (HDRP)**, loại shader và phiên bản Unity. Bài nêu cơ chế chung và quy trình kiểm chứng; nơi API/tính năng có khác biệt phải đối chiếu trong chính project, không mặc định mọi checkbox hoạt động đồng thời.

## 2. Một frame render đi từ GameObject đến GPU như thế nào?

```mermaid
flowchart LR
    Scene[GameObject / Renderer / Material] --> Visible[Culling / Sorting]
    Visible --> Gather[Chuẩn bị draw commands trên CPU]
    Gather --> State[Shader variant / Material state]
    State --> Submit[Render thread / Graphics API]
    Submit --> GPU[GPU: vertices / raster / shading]
    GPU --> Present[Render target / Present]
    SRP[SRP Batcher] --> Gather
    Inst[GPU Instancing] --> Submit
    Static[Static Batching] --> Gather
```

Mỗi `MeshRenderer` có thể phát sinh nhiều lần vẽ: mesh có nhiều submesh/material, shadow caster pass, depth pass, forward lighting, outline hoặc các pass hậu kỳ. Cùng một bộ mesh/material trong Scene **không bảo đảm** đúng một draw call cho toàn frame.

### Những con số dễ bị nhầm

| Chỉ số | Nói lên điều gì? | Không tự chứng minh điều gì? |
| --- | --- | --- |
| **Draw calls / draw commands** | Số lần gửi lệnh vẽ hình học theo cách công cụ thống kê | Không phản ánh đầy đủ chi phí CPU mỗi lệnh, fragment overdraw hoặc GPU time. |
| **Batches** | Nhóm lệnh theo quy ước thống kê của Unity/tooling | Không phải lúc nào một batch bằng một đối tượng hoặc một pass. |
| **SetPass calls** | Số lần thay/thiết lập pass hoặc trạng thái shader theo cách công cụ tính | Thấp hơn không có nghĩa ít pixel shader thực thi hơn. |
| **CPU main/render-thread time** | Chi phí chuẩn bị, sắp xếp và phát lệnh vẽ | Không phải thời gian GPU xử lý geometry/shading. |
| **GPU frame time** | Tổng công việc GPU/đồng bộ theo công cụ đo | Không cho biết ngay tác nhân là draw calls, overdraw, shadows hay băng thông. |
| **Triangles/vertices** | Khối lượng geometry theo cách Unity thống kê | Không đại diện cho tổng fragment/pixel work hay shader complexity. |
| **Memory/buffers** | Tài nguyên mesh, instance, material, render target | Giảm CPU có thể làm tăng memory nên cần xem cùng. |

**Ví dụ:** SRP Batcher có thể làm CPU render-thread giảm đáng kể trong khi **draw calls gần như giữ nguyên**. Ngược lại, một nhóm instancing có thể giảm draw calls nhưng GPU time không giảm vì vẫn phải vẽ lượng đỉnh/pixel tương đương.

## 3. Bản đồ chọn kỹ thuật: khi nào dùng cái gì?

| Kỹ thuật | Ý tưởng chính | Đối tượng phù hợp | Đánh đổi quan trọng |
| --- | --- | --- | --- |
| **SRP Batcher** | Giảm chi phí thiết lập dữ liệu shader/material trên CPU trong SRP | Nhiều Renderer dùng shader/variant tương thích URP/HDRP | Không nhất thiết giảm draw calls; property block và shader layout có thể phá tương thích. |
| **GPU Instancing** | Vẽ nhiều instance của cùng mesh/material/shader variant bằng các lệnh instanced | Cây, đá, cột, prop lặp, projectile có mesh đơn giản | Bounds/culling theo nhóm, hỗ trợ shader, instance data và giới hạn batch. |
| **Static Batching** | Chuẩn bị/kết hợp dữ liệu geometry tĩnh để giảm một phần chi phí xử lý CPU | Kiến trúc, nền tĩnh, môi trường không di chuyển | Thêm bộ nhớ mesh, giới hạn di chuyển, không nhất thiết gộp mọi draw call. |
| **Dynamic Batching** | Một số pipeline/shader có thể xử lý mesh nhỏ động để giảm state/draw overhead | Mesh nhỏ với điều kiện giới hạn cụ thể | CPU transform vertices và nhiều hạn chế; thường không phải lựa chọn đầu tiên trên SRP hiện đại. |
| **Manual mesh combine** | Gộp geometry theo chủ đích thành mesh lớn | Mảng trang trí tĩnh rất dày, quản lý chunk | Culling thô hơn, sửa geometry/prefab phức tạp, memory/bake cost. |
| **Sprite Atlas / UI Canvas batching** | Gom texture/material phù hợp cho renderer 2D/UI | Sprite 2D, HUD và menu | Cơ chế khác GPU instancing MeshRenderer; sorting/Canvas rebuild vẫn quan trọng. |

### Bước ra quyết định

1. Nếu **CPU render submission** là nút thắt và project dùng URP/HDRP, kiểm tra **SRP Batcher** trước.
2. Nếu có **rất nhiều mesh giống nhau**, cùng Material và shader hỗ trợ, benchmark **GPU Instancing**.
3. Nếu geometry **không di chuyển**, thử Static Batching và theo dõi memory/culling.
4. Nếu scene bị **GPU fragment/shader-bound**, batching có thể ít giúp: ưu tiên render scale, shader complexity, shadow, transparent overdraw.
5. Không bật nhiều tùy chọn rồi suy kết quả: phải xác nhận Unity đang chọn đường render nào qua **Frame Debugger/Profiler**.

## 4. SRP Batcher: giảm chi phí thiết lập, không phải “gộp tất cả thành một draw”

**Scriptable Render Pipeline (SRP) Batcher** được dùng trong những pipeline hỗ trợ như URP/HDRP. Nó tối ưu cách Unity quản lý dữ liệu shader và thiết lập pass/material khi nhiều Renderer dùng shader variant tương thích.

### Điều kiện chính cần kiểm tra

- Project **thực sự dùng SRP** hỗ trợ SRP Batcher; chỉ cài gói URP mà camera vẫn dùng cấu hình khác không phải bằng chứng.
- Shader có các **constant buffer** đúng convention của SRP Batcher, thường gồm `UnityPerDraw` cho dữ liệu object và **một** `UnityPerMaterial` cho các thuộc tính Material liên quan.
- Các Renderer được vẽ bởi **shader variant phù hợp**. Hai Material cùng tên shader nhưng khác keyword/variant/pass có thể chia thành những lô xử lý khác nhau.
- Renderer không dùng kiểu override làm nó **không tương thích**, ví dụ `MaterialPropertyBlock` trong workflow thường gặp của SRP Batcher.
- Đường render không rơi vào một pass/loại Renderer không có hỗ trợ SRP Batcher của pipeline/version đó.

**Cần phân biệt hai khái niệm:** *shader SRP Batcher compatible* (kiểm tra thông tin Shader/Inspector/Frame Debugger) và *draw thực sự nằm trong SRP Batcher batch*. Đủ điều kiện shader là cần thiết, nhưng quyết định đường vẽ thực còn do pipeline, pass, keyword và cách Renderers được phát lệnh.

### Một số thay đổi phá khả năng gom hiệu quả

| Thay đổi | Có thể ảnh hưởng ra sao? |
| --- | --- |
| Mỗi Renderer dùng một shader custom với CBUFFER sai | Không vào đường SRP Batcher dù hình ảnh trông như nhau. |
| Đổi shader keyword giữa hai Material | Thay variant; nhiều lô/pass hoặc state changes hơn. |
| Gán `MaterialPropertyBlock` riêng cho Renderer | Thường khiến Renderer không theo đường SRP Batcher tương thích. |
| Mỗi object dùng Material khác nhưng **cùng shader variant** | SRP Batcher vẫn có thể có lợi; không yêu cầu mọi Renderer dùng chính xác một Material instance. |
| Tăng shadow/light passes | Một object có thể bị vẽ nhiều lượt; batching không xóa các pass đó. |
| Shader Graph thay target/pass/keywords | Tính tương thích cần kiểm tra lại sau thay đổi hoặc build pipeline. |

### Kết luận quan trọng

Khi bật SRP Batcher, có thể thấy **Batches hoặc SetPass ổn định** nhưng CPU render thread giảm. Đây không phải lỗi thống kê. Hãy kiểm tra **CPU Rendering/Render Thread** trước/sau ở cùng workload. Nếu GPU vốn là nút thắt, việc giảm CPU render submission có thể không làm FPS tăng; tuy vậy nó giúp giữ **CPU headroom** khi AI/Physics nặng lên.

## 5. GPU Instancing: cùng mesh/material, nhiều ma trận transform

GPU instancing cho phép truyền **nhiều instance** có geometry và shader phù hợp để GPU xử lý qua một hoặc ít draw instanced hơn, thay vì phát một draw riêng cho từng GameObject. Mỗi instance có thể có transform và dữ liệu instance riêng nếu **shader khai báo/hỗ trợ**.

### 5.1. Các điều kiện thông dụng

1. Các instance thường cần **cùng Mesh, cùng submesh, cùng Material và shader variant** trong nhóm vẽ. “Hai mesh trông giống nhau” nhưng là hai asset mesh khác nhau chưa chắc được gộp.
2. Shader phải hỗ trợ GPU instancing; Material có thể cần bật **Enable GPU Instancing** hoặc thuộc tính cấu hình tương đương. Dùng `SystemInfo.supportsInstancing` để kiểm tra khả năng thiết bị, nhưng chỉ số này **không chứng minh** một shader bất kỳ đã được instanced.
3. Renderer/đường render và pipeline phải hỗ trợ cách instancing đã chọn. Ví dụ MeshRenderer thông thường khác `SkinnedMeshRenderer` với skeletal animation; không giả định mọi mesh da xương được gộp tự động.
4. Vật thể có thể khác vị trí, rotation và scale, nhưng nếu khác **mesh/material/keywords/lighting data** không tương thích, Unity có thể tách nhóm.
5. Cần đo cả shadow passes và các camera: 200 instances trong main camera có thể phát lệnh thêm trong shadow maps hoặc camera phụ.

### 5.2. “Cùng Material” khác “cùng màu”

Hai `Renderer` trỏ tới đúng **một Material asset** là một trường hợp thuận lợi cho instancing. Nếu mỗi Renderer tạo ra một instance Material mới và chỉnh màu trên đó, chúng không còn chia sẻ chính instance Material, dù tất cả vẫn trông như cùng màu.

Ngược lại, thay màu từng object **không tự động** tương thích instancing. Shader phải khai báo thuộc tính màu là dữ liệu **per-instance**; gán giá trị khác nhau qua `MaterialPropertyBlock` mà shader không hỗ trợ instanced property có thể vẫn tách draw hoặc làm đường SRP Batcher kém hiệu quả.

### 5.3. GPU Instancing không triệt tiêu vertex/fragment workload

Với 500 cây giống nhau, GPU vẫn phải xử lý geometry và pixel của 500 cây được render. Instancing giảm một phần **overhead phát lệnh và truyền dữ liệu per instance**, không biến 500 cây thành một cây. Nếu 500 cây che toàn màn hình, GPU fragment time vẫn có thể cao.

Ngoài ra, **culling thường theo phạm vi nhóm instanced draw** với các API gửi nhóm, nên một batch có bounds quá lớn có thể tiếp tục vẽ một số instance dù phần lớn nằm ngoài góc nhìn. Chia thành các **nhóm không gian vừa phải** thường giúp cân bằng chi phí CPU draw calls và chi phí GPU hình học thừa.

## 6. Static Batching: hợp lý cho địa hình, không phải vật thể di chuyển

**Static Batching** dùng cho geometry không cần di chuyển theo Transform lúc chạy. Trong workflow thông thường, chọn `Batching Static` trên các GameObject đủ điều kiện và bảo đảm **Static Batching** được bật theo cấu hình Player/Render Pipeline tương ứng.

### Những điều cần hiểu đúng

- Static batching có thể giảm chi phí CPU bằng cách chuẩn bị geometry/buffer có lợi cho việc vẽ các đối tượng tĩnh, nhưng **không bảo đảm chỉ còn một draw call cho tất cả**: mesh submesh, material, pass, lightmap và culling vẫn ảnh hưởng.
- Static batching có thể cần **thêm bộ nhớ geometry**: các biến thể/đối tượng có transform khác nhau có thể làm tăng dung lượng buffer so với việc chia sẻ duy nhất một Mesh asset.
- Vật đã static-batch không phù hợp để thường xuyên **di chuyển hoặc đổi transform** theo gameplay; nếu “cây” bị đổ hoặc cửa cần mở, tách phần động khỏi hình học tĩnh.
- Bật Static cho GameObject trong Inspector không đồng nghĩa mọi loại static flag có cùng tác dụng. Chỉ cờ **Batching Static** liên quan trực tiếp tới đường này; Navigation Static, Occluder Static và Lightmap Static có trách nhiệm khác.

### Trường hợp dễ chọn sai

Một level có **1.000 thùng gỗ giống hệt** nhưng có thể bị phá vỡ và văng vì Rigidbody. Đánh dấu tất cả thành Batching Static có thể mâu thuẫn gameplay. Ở đây, cân nhắc instancing cho thùng chưa bị phá, rồi **chuyển** sang Prefab vật lý/hiệu ứng khi nhận đòn, hoặc chấp nhận mỗi thùng cần Renderer riêng tùy chi phí và logic.

Với **tường và sàn không thay đổi**, static batching đáng thử, nhưng phải đo **bộ nhớ + CPU draw cost + culling**, không chỉ xem một con số batch ở Game View.

## 7. Dynamic Batching: có điều kiện, không phải mặc định nhanh

Dynamic batching là một cơ chế dành cho một số mesh nhỏ và shader/pass phù hợp; engine có thể thực hiện công việc **biến đổi/gom geometry trên CPU** để giảm chi phí lệnh vẽ. Vì phải làm thêm công việc CPU, cơ chế này có thể **không có lợi** với mesh lớn, shader phức tạp hoặc thiết bị có graphics API hiện đại với draw overhead thấp.

Điều kiện/giới hạn thay đổi đáng kể theo **Unity version, render pipeline, shader, thuộc tính vertex và platform**. Trong project URP/HDRP mới, nên ưu tiên kiểm tra **SRP Batcher hoặc GPU instancing**, đừng chỉ bật Dynamic Batching rồi kỳ vọng FPS tăng.

### Cách kiểm tra đúng

1. Chọn nhóm mesh nhỏ có Material tương đồng, xác nhận cơ chế dynamic batching được hỗ trợ với pipeline/version hiện tại.
2. Đo **CPU main/render-thread work** trước/sau ở cùng Scene; nếu CPU tăng, việc gom draw calls có thể không đáng.
3. So **GPU frame time** và memory, bảo đảm animation/lighting/sorting không đổi.
4. Nếu SRP Batcher đã rất hiệu quả, dynamic batching có thể không thêm lợi ích thực tế và đôi khi bị bỏ qua ở đường render đang dùng.

## 8. Vật liệu là ranh giới batching: kiểm soát Shader và Material instances

Một cách vô tình làm scene đắt hơn là viết script đổi màu theo cách tạo **Material clone** riêng cho mỗi object.

### 8.1. `renderer.material` và `renderer.sharedMaterial`

```csharp
// Không khuyến nghị làm mỗi frame cho hàng trăm Renderer:
// renderer.material có thể tạo instance Material riêng nếu cần.
renderer.material.color = Color.red;

// Nguy hiểm nếu bạn muốn đổi CHỈ một Renderer:
// sửa sharedMaterial có thể làm thay đổi chính asset/chia sẻ
// tới mọi đối tượng dùng Material đó, nhất là khi làm trong Editor.
renderer.sharedMaterial.color = Color.red;
```

**Phân biệt:**

- `renderer.sharedMaterial` tham chiếu Material chung. Đọc để kiểm tra shader, texture, flag là hợp lý; **không sửa** nếu không chủ ý chỉnh tài nguyên chung.
- `renderer.material` có thể tạo bản Material riêng ở thời điểm truy cập; nếu chạy trên nhiều Renderer, số material instances và bộ nhớ có thể tăng. Đừng gọi và thay màu bừa bãi mỗi `Update`.
- Nếu cần nhiều appearance ổn định, có thể tạo **một số Material assets dùng chung**, ví dụ `RedTeam`/`BlueTeam`. Nhưng nhiều Material vẫn có thể khiến GPU Instancing tách nhóm; SRP Batcher có thể chịu được khác Material tốt hơn khi shader variant tương thích.
- Khi cố ý tạo Material runtime, đặt **một owner** và dọn đúng vòng đời. Không dùng `Destroy(sharedMaterial)` để “giải phóng” asset chia sẻ.

### 8.2. `MaterialPropertyBlock`: linh hoạt nhưng có đánh đổi

`MaterialPropertyBlock` (MPB) cho phép đặt property override trên Renderer mà không phải clone Material. Nó hữu ích với hiệu ứng hit flash, tint per-object hoặc thông số tùy thể hiện. Tuy vậy:

1. Trong workflow SRP Batcher thông thường, **MPB khiến Renderer đi ngoài đường SRP Batcher**; CPU render submission có thể tăng.
2. Với GPU Instancing, property trong MPB chỉ được gom đúng khi shader có **instanced property** tương ứng và điều kiện material/variant giống nhau. Một property override thường không tự trở thành instance data.
3. MPB là bộ property override của Renderer. Hai script cùng gọi `SetPropertyBlock` mà không phối hợp có thể ghi đè dữ liệu của nhau.
4. Không cập nhật MPB mỗi frame nếu màu/giá trị thực tế chỉ thay khi bị trúng đòn.

### `RendererTintPropertyBlock.cs`

```csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class RendererTintPropertyBlock : MonoBehaviour
{
    // URP Lit thường dùng _BaseColor; shader khác có thể
    // dùng _Color hoặc property riêng.
    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    [SerializeField] private Renderer targetRenderer;
    private MaterialPropertyBlock propertyBlock;

    private void Awake()
    {
        if (targetRenderer == null)
            targetRenderer = GetComponent<Renderer>();
        propertyBlock = new MaterialPropertyBlock();
    }

    public void SetTint(Color color)
    {
        if (targetRenderer == null) return;
        Material shared = targetRenderer.sharedMaterial;
        if (shared == null || !shared.HasProperty(BaseColorId))
            return;

        // Đọc override hiện có để không xóa các property khác.
        targetRenderer.GetPropertyBlock(propertyBlock);
        propertyBlock.SetColor(BaseColorId, color);
        targetRenderer.SetPropertyBlock(propertyBlock);
    }
}
```

**Thiết lập:** gắn trên GameObject có MeshRenderer dùng shader với property `_BaseColor`. Gọi `SetTint` khi faction đổi hoặc nhận hit flash, không mỗi frame. `GetPropertyBlock` giữ các giá trị override đã có trong block mà script đọc, nhưng không giải quyết **tranh quyền sở hữu**: nhiều controller có thể cùng sửa một property hoặc thao tác theo material index khác nhau.

**Đánh đổi:** đoạn này minh họa cách tránh clone Material, **không phải lời khuyên bật MPB cho mọi Renderer khi dùng SRP Batcher**. Nếu scene có hàng nghìn prop đang SRP-batch, hãy đo chi phí trước khi thêm MPB; có thể tốt hơn dùng Material chung cho từng nhóm màu hoặc thiết kế shader instanced data phù hợp.

## 9. Ví dụ C#: gửi các mesh giống nhau bằng GPU instancing

Một phép thử rõ ràng không cần tạo hàng nghìn GameObject: gửi nhiều transform của **cùng Mesh + cùng Material** tới renderer bằng một API instanced. Mẫu sau dùng `Graphics.RenderMeshInstanced` (có trên các phiên bản Unity hiện đại hỗ trợ API này); kiểm tra version/overload đúng trước khi dùng. Những phiên bản cũ hơn có thể dùng `Graphics.DrawMeshInstanced` với các giới hạn và cú pháp khác.

### 9.1. Chuẩn bị asset và Scene thử

1. Tạo một Mesh có số đỉnh vừa phải, ví dụ đá/cột, và một Material dùng shader có hỗ trợ GPU instancing.
2. Trên Material, bật **Enable GPU Instancing** nếu shader/Inspector có tùy chọn tương ứng.
3. Đặt Camera quan sát khu vực gồm hàng trăm prop, tắt các hiệu ứng không liên quan ở baseline hoặc giữ chúng cố định trong cả hai lượt.
4. Tạo GameObject `InstancedPropField`, gắn script dưới đây và kéo Mesh/Material vào Inspector.
5. Chạy trên thiết bị mục tiêu và dùng **Frame Debugger** kiểm tra lệnh instanced; không chỉ nhìn số GameObject vì script không tạo GameObject cho từng prop.

### `InstancedPropField.cs`

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class InstancedPropField : MonoBehaviour
{
    [SerializeField] private Mesh mesh;
    [SerializeField] private Material material;
    [SerializeField, Min(1)] private int columns = 20;
    [SerializeField, Min(1)] private int rows = 20;
    [SerializeField, Min(0.1f)] private float spacing = 2.5f;

    // Chia thành nhóm nhỏ để bounds/culling không quá thô.
    private const int MaxInstancesPerChunk = 128;
    private readonly List<Matrix4x4[]> instanceChunks =
        new List<Matrix4x4[]>();
    private readonly List<Bounds> chunkBounds =
        new List<Bounds>();

    private void Start()
    {
        if (mesh == null || material == null ||
            !SystemInfo.supportsInstancing ||
            !material.enableInstancing)
        {
            Debug.LogWarning(
                "Mesh/material/instancing chưa sẵn sàng.", this);
            enabled = false;
            return;
        }

        // Grid tĩnh trong world space. Chỉ tính matrices một lần.
        int total = columns * rows;
        int index = 0;
        while (index < total)
        {
            int count = Mathf.Min(
                MaxInstancesPerChunk, total - index);
            var matrices = new Matrix4x4[count];
            Bounds bounds = new Bounds(
                transform.position, Vector3.zero);

            for (int i = 0; i < count; i++)
            {
                int item = index + i;
                int x = item % columns;
                int z = item / columns;

                Vector3 position = transform.position +
                    new Vector3(x * spacing, 0f, z * spacing);

                matrices[i] = Matrix4x4.TRS(
                    position, Quaternion.identity, Vector3.one);

                // Bounds cần đủ rộng cho cả mesh, không chỉ tâm.
                Bounds instanceBounds = new Bounds(
                    position + mesh.bounds.center,
                    mesh.bounds.size + Vector3.one * 0.25f);
                bounds.Encapsulate(instanceBounds);
            }

            instanceChunks.Add(matrices);
            chunkBounds.Add(bounds);
            index += count;
        }
    }

    private void Update()
    {
        for (int i = 0; i < instanceChunks.Count; i++)
        {
            RenderParams renderParams = new RenderParams(material)
            {
                worldBounds = chunkBounds[i],
                layer = gameObject.layer
            };

            Graphics.RenderMeshInstanced(
                renderParams, mesh, 0, instanceChunks[i],
                instanceChunks[i].Length);
        }
    }
}
```

**Điểm đáng chú ý:**

- `Matrix4x4` được tạo **một lần** khi Start, không allocate mỗi frame. `Update` chỉ gửi các chunk đã tính.
- `RenderMeshInstanced` gửi dữ liệu transform cho một **draw instanced theo nhóm**. Giới hạn instance mỗi draw phụ thuộc API, shader/instance data, backend và nền tảng; chunk 128 là **lựa chọn bảo thủ của ví dụ**, không phải giới hạn cố định của Unity.
- `worldBounds` được đặt theo từng nhóm để Unity cull. **Sai bounds** có thể làm vật thể biến mất hoặc bị vẽ khi không cần thiết. Nếu Mesh có offset/scale/animation hoặc Transform của container di chuyển sau Start, phải **cập nhật matrices và bounds** đúng vòng đời.
- Mã chỉ gửi mesh tĩnh; nó **không tự thêm Collider/Rigidbody/MonoBehaviour** cho từng instance. Nếu từng prop cần bị phá hủy, va chạm hay tương tác riêng, phải kết hợp data gameplay/collision system phù hợp.
- `Graphics.RenderMeshInstanced` có thể dùng cấu hình bổ sung cho shadow, light probes và camera theo version. Những dữ liệu đó ảnh hưởng số pass/compatibility; demo dùng tối thiểu và phải bổ sung khi so với MeshRenderer thường.
- Shader/material/pipeline không hỗ trợ instancing sẽ không tự được “cứu” chỉ vì thiết bị trả `supportsInstancing = true`. Xem log, lệnh GPU và hình ảnh thực tế.

### 9.2. Thiết kế đối chứng công bằng

So hai Scene gần giống nhau:

| Biến thể | Nội dung | Điều kiện bắt buộc |
| --- | --- | --- |
| **A — MeshRenderer instances** | 400 GameObject dùng cùng Mesh/Material, scale và vị trí tương ứng | Không dùng mỗi object một Material clone. |
| **B — RenderMeshInstanced** | 400 matrices từ script, cùng Mesh/Material | Camera path, shadow, culling bounds và pass tương đương. |
| **C — GameObject + SRP Batcher** | A với shader SRP-compatible, SRP Batcher bật | Đo CPU submission; không mặc định sẽ giảm draw calls. |
| **D — Static Batching** | A nhưng chỉ prop thực sự đứng yên, bật Batching Static | Ghi tăng memory và kiểm tra culling. |

Nếu **A** có MeshRenderer shadow casting nhưng **B** không cast shadows, B có thể nhanh hơn chủ yếu vì **thiếu shadow pass**, không phải nhờ instancing. So sánh chỉ có giá trị khi chất lượng render và những pass quan trọng giống nhau.

## 10. Kiểm tra shader/material có thể dùng SRP Batcher hay instancing không

### 10.1. SRP Batcher và shader custom

Với một shader SRP tương thích, các Material properties cần được tổ chức theo constant-buffer convention của pipeline. Trong ShaderLab/HLSL, khối `UnityPerMaterial` là điểm kiểm tra quan trọng. Ví dụ ý tưởng:

```hlsl
// Trích đoạn khái niệm trong shader SRP HLSL:
CBUFFER_START(UnityPerMaterial)
    float4 _BaseColor;
    float _Roughness;
CBUFFER_END
```

**Không phải shader hoàn chỉnh.** Shader cần pass/tag, include files, vertex/fragment và bộ dữ liệu phù hợp renderer cụ thể. Một shader Built-in hoặc shader URP thiếu pass đúng vẫn có thể hiển thị hồng hoặc không render; chỉ chép đoạn CBUFFER không làm nó tương thích ngay.

### 10.2. Instanced property trong shader

Với instancing theo cơ chế macro HLSL/ShaderLab tương ứng, shader phải có variant hỗ trợ instancing và thuộc tính per-instance được khai báo rõ. Ví dụ khái niệm (cú pháp theo các include/macro phiên bản phù hợp):

```hlsl
// Trích đoạn khái niệm, chưa phải shader độc lập:
#pragma multi_compile_instancing

UNITY_INSTANCING_BUFFER_START(Props)
    UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
UNITY_INSTANCING_BUFFER_END(Props)

// Trong shader code phù hợp:
float4 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint);
```

Muốn giá trị khác nhau cho từng instance, đường gửi dữ liệu CPU phải **thực sự cung cấp per-instance property** và shader phải đọc đúng. Đoạn `InstancedPropField` ở mục 9 chỉ gửi transform; nó **không** tự gửi `_Tint` riêng cho từng đá. Một shader có một `_BaseColor` dùng chung Material thì mọi instance có thể mang cùng màu và vẫn instanced được.

### 10.3. Những nguyên nhân tách batch hay gặp

| Yếu tố | Vì sao gây tách hoặc đổi render path? | Cách kiểm chứng |
| --- | --- | --- |
| Mesh/Submesh khác | Instancing thường yêu cầu cùng geometry/submesh trong nhóm | Đối chiếu Mesh asset, submesh index và Frame Debugger. |
| Material instance khác | Không còn cùng Material cho GPU instancing tự động | Dùng `sharedMaterial` để audit; tìm script truy cập `renderer.material`. |
| Shader variant/keyword khác | Các pass/variant đòi trạng thái GPU khác | Xem Shader/Material keywords, Frame Debugger draw details. |
| PropertyBlock trên Renderer | Có thể vô hiệu đường SRP Batcher; instancing tùy instanced props | Thử bật/tắt MPB trên cùng số object và đo. |
| Lightmap/probe setup khác | Thêm dữ liệu lighting theo Renderer/instance hoặc pass khác | Thử cùng lightmap, probe settings và shadow flags. |
| SkinnedMeshRenderer | Cơ chế skinning/animation khác mesh tĩnh | So riêng loại Renderer, không gộp kết quả vào MeshRenderer. |
| LODGroup / mesh biến thể | Những khoảng cách khác nhau dùng Mesh khác | Đo riêng mỗi LOD và culling; điều này có thể **đáng giá hơn batching**. |
| Transparency/sorting | Cần thứ tự vẽ và depth blend đúng | So visual artifacts và overdraw; không cưỡng ép gom làm sai transparency. |
| Multi-pass / shadow caster | Một Renderer tạo nhiều draw ở các pass khác nhau | Frame Debugger theo pass, không chỉ tổng draw. |
| Camera stack / reflection camera | Vật thể được vẽ lại qua nhiều camera/target | Ghi camera nào đang được đo. |

**Với Shader Graph:** thay một keyword hoặc biến thể do graph sinh có thể làm nhiều vật liệu không chung variant. Luôn **kiểm tra shader compatibility và render state của build thật**, bởi shader stripping/quality settings có thể khác Editor.

## 11. Audit vật liệu bằng một lệnh Editor thay vì đoán

Trước khi benchmark, xác định số MeshRenderer đã chọn dùng chung Mesh/Material, số object có PropertyBlock và số được đánh dấu Batching Static. Script sau chỉ **đọc** các đối tượng được chọn; không sửa Renderer hay Material. Đặt file trong **Editor-only assembly** hoặc thư mục `Editor` để không lỗi Player build.

### `RendererBatchAudit.cs`

```csharp
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class RendererBatchAudit
{
    [MenuItem("Tools/GAME_UNITY/Audit Selected Renderers")]
    private static void AuditSelected()
    {
        var seen = new HashSet<Renderer>();
        int total = 0;
        int withPropertyBlock = 0;
        int batchingStatic = 0;
        int instancingEnabled = 0;
        int missingMaterial = 0;

        foreach (GameObject root in Selection.gameObjects)
        {
            foreach (Renderer renderer in
                root.GetComponentsInChildren<Renderer>(true))
            {
                if (!seen.Add(renderer)) continue;
                total++;

                if (renderer.HasPropertyBlock())
                    withPropertyBlock++;

                StaticEditorFlags flags =
                    GameObjectUtility.GetStaticEditorFlags(
                        renderer.gameObject);
                if ((flags & StaticEditorFlags.BatchingStatic) != 0)
                    batchingStatic++;

                foreach (Material material in renderer.sharedMaterials)
                {
                    if (material == null)
                    {
                        missingMaterial++;
                        continue;
                    }

                    if (material.enableInstancing)
                        instancingEnabled++;
                }
            }
        }

        Debug.Log(
            $"Renderer audit: renderers={total}, " +
            $"hasMPB={withPropertyBlock}, " +
            $"batchingStatic={batchingStatic}, " +
            $"materialSlotsInstancingOn={instancingEnabled}, " +
            $"missingMaterialSlots={missingMaterial}. " +
            "Đây là kiểm tra cấu hình, KHÔNG phải số draw calls.");
    }
}
```

**Cách dùng:** chọn một nhóm GameObject trong Hierarchy rồi chạy `Tools → GAME_UNITY → Audit Selected Renderers`. Đối với selection lồng nhau, `HashSet<Renderer>` tránh đếm lặp. Lệnh chỉ báo **số Renderer/material slots theo trạng thái**, không tuyên bố shader tương thích SRP Batcher hay có bao nhiêu draw call thực tế.

**Giới hạn:** nhiều material slots trên một Renderer có thể làm `instancingEnabled` lớn hơn `total`; đây là số **slot**, không phải số GameObject. Component `SkinnedMeshRenderer` cũng kế thừa Renderer, nhưng không có nghĩa được GPU instanced theo cùng lộ trình. Với hàng nghìn object, audit bằng lệnh một lần vẫn chấp nhận được; không chạy đoạn quét này mỗi `Update()` hoặc trong mỗi `OnInspectorGUI` repaint.

## 12. Đọc Frame Debugger để biết cơ chế nào đang thực sự chạy

Thống kê Game View cung cấp định hướng ban đầu nhưng không đủ chứng cứ. **Frame Debugger** cho thấy chuỗi render events và lý do một số lệnh bị tách theo shader/pass/state.

### Quy trình điều tra một nhóm 400 cây

1. Mở Scene benchmark, cố định Camera và ánh sáng. Ghi **Built-in hay URP/HDRP**, phiên bản Unity, Graphics API và mức Quality.
2. Mở **Window → Analysis → Frame Debugger** (menu có thể khác theo phiên bản). Kích hoạt và chọn draw của thân cây/mesh đang xét.
3. Quan sát pass, shader, material, texture, keywords, renderer và thông tin batching/instancing nếu công cụ cung cấp.
4. So hai draw cạnh nhau đang không gom: Mesh có cùng không? Shader variant khác? Một Renderer có MPB? Shadow pass hay depth pass?
5. Lặp với **SRP Batcher bật/tắt**, **GPU Instancing bật/tắt**, và **Static Batching** trong từng lượt có điều kiện. Tránh thay mọi thứ cùng lúc.
6. Ghi số draw theo **pass và camera**, không chỉ số tổng. Nếu Frame Debugger bản Unity dùng ghi chú như “non-instanced” hoặc “batch break”, dùng thông tin đó để lập giả thuyết.

**Cẩn trọng:** bật Frame Debugger có thể thay điều kiện đo thời gian và gây overhead. Dùng nó để **quan sát cấu trúc lệnh**, dùng Profiler/GPU tools trong build phù hợp để **đo hiệu năng**. Không dùng FPS khi Frame Debugger đang step qua draw làm benchmark sản phẩm.

### “SRP Batcher” và “GPU Instancing” có tự cộng dồn lợi ích?

Thông thường, một draw đi theo **một render path được engine chọn**, không vừa là một draw instanced tự động vừa được hiểu đơn giản là một nhóm SRP Batcher. Khi dùng SRP Batcher, **auto GPU instancing cho các Renderer tương thích có thể không được ưu tiên** tùy pipeline/version; các API instanced vẽ trực tiếp là một trường hợp riêng.

Vì vậy:

- Không suy “đã tick Enable Instancing thì chắc chắn có draw instanced”.
- Không suy “đã bật SRP Batcher thì tất cả object đều gom vào một draw”.
- Hãy xác nhận **render path thực**, rồi so CPU render-thread work và GPU time để chọn đường tốt hơn cho Scene.

## 13. Batching không sửa được các nút thắt GPU khác

| Triệu chứng | Vì sao batching có thể ít giúp? | Điều nên thử |
| --- | --- | --- |
| GPU time tăng khi render scale tăng | Chi phí pixel/fill-rate/băng thông | Giảm render scale, tối ưu shader samples và post. |
| Khói/particles che toàn màn | Transparent overdraw, nhiều lớp alpha blending | Giảm diện tích và lớp chồng, dùng LOD VFX. |
| Bật shadow làm FPS tụt | Shadow map passes và lọc bóng | Giảm distance/cascades/resolution hoặc giới hạn caster. |
| Skinning hàng trăm nhân vật | Animation/skinning và nhiều loại mesh/instance | Animation LOD, culling và giải pháp crowd chuyên biệt. |
| Draw calls ít nhưng nhiều tam giác | Geometry nặng, vertex shader/overdraw | LOD, occlusion culling và mesh simplification. |
| Material/texture quá nhiều | Texture sampling, memory bandwidth và GPU cache pressure | Atlas đúng ngữ cảnh, giảm texture size/sampling; đo chất lượng. |
| CPU frame gần cap, GPU nhàn | Frame pacing/VSync hoặc CPU gameplay, không nhất thiết render submission | Tách WaitForTargetFPS với CPU work, xem AI/Physics/GC. |

**Điểm mấu chốt:** batch là một phương án **giảm overhead ở các điều kiện nhất định**, không phải phép loại bỏ số pixels, số triangles hay số material texture fetch của GPU.

## 14. Thiết kế benchmark công bằng theo pipeline và thiết bị

### 14.1. Tạo ba Scene đại diện

| Scene | Nội dung | Câu hỏi cần trả lời |
| --- | --- | --- |
| **ForestStatic** | 800 cây/đá giống nhau, phần lớn tĩnh, một camera | SRP Batcher, GPU instancing hay static batching giúp CPU submission tốt hơn? |
| **WarehouseDynamic** | 400 thùng/prop lặp, một phần di chuyển/bị phá | Instancing có giảm draw calls mà vẫn giữ logic gameplay không? |
| **CityMixed** | Nhiều mesh/material/LOD, lights/shadows, UI và particles | Batch break và GPU frame time thực tế nằm ở đâu? |

Mỗi Scene cần có **cùng camera path, vị trí prop, chất lượng hình, shadow, LOD, culling, texture/material và độ phân giải** giữa các biến thể. Đừng so ForestStatic ít shadow với CityMixed nhiều shadow rồi gán mọi chênh lệch cho batching.

### 14.2. Bốn biến thể thử trong một Scene

| Mã | Thiết lập | Điều phải xác minh |
| --- | --- | --- |
| A0 | Baseline MeshRenderer + Material dùng chung | Số Renderer, Mesh, pass và shader variant trước tối ưu. |
| A1 | SRP Batcher enabled trên đường SRP phù hợp | Shader compatible, có lô SRP, CPU render-thread giảm? |
| A2 | Instancing (auto hoặc API rõ ràng) | Có draw instanced, same Mesh/Material/pass, bounds và shadow tương đương? |
| A3 | Static Batching trên geometry thực sự static | CPU submission, tăng mesh memory, culling và gameplay hợp lệ? |

**Không so A1 với A2 trên hai pipeline khác nhau** mà gọi đó là một phép A/B đơn giản. Nếu dự án vừa chuyển Built-in sang URP, nhiều yếu tố shader/lighting/postprocessing thay đổi; phải coi là **thử nghiệm pipeline migration riêng**.

### 14.3. Những metric bắt buộc

- **CPU main-thread và render-thread time**: tìm overhead submission/SetPass/culling, phân biệt thời gian chờ GPU/VSync.
- **GPU frame time (median/P95)** trên thiết bị mục tiêu: hiểu batching có thật sự tăng throughput.
- **Draw calls, SetPass, batches, instanced draw count** theo camera/pass, ưu tiên bằng chứng Frame Debugger.
- **Mesh/vertex count và memory**: static batching có tạo buffer thêm? Instancing buffer tiêu tốn bao nhiêu?
- **Culling effectiveness**: số đối tượng nhìn thấy/ngoài màn, shadow renderers, chunk bounds lớn có tăng GPU work không?
- **Visual correctness**: shadow, lightmaps, normals, LOD, màu, transparent sorting và object interaction.
- **Frame pacing/P95/P99** trong Scene đại diện, không chỉ FPS trung bình.

### Capped và uncapped

Nếu game bị khóa 30 FPS, CPU giảm từ 11 xuống 8 ms có thể **không làm FPS thay đổi** vì GPU/vsync/pacing hoặc hạn mức target. Hãy báo **CPU work đã giảm** và kiểm tra headroom; dùng một lượt uncapped hoặc điều chỉnh frame limiter **có kiểm soát** nếu cần tìm nút thắt. Phép đo phát hành vẫn phải giữ target FPS/quality thật.

## 15. Ví dụ số liệu giả định và cách diễn giải

Giả sử nhóm chạy `ForestStatic` với 800 prop giống nhau trên **một Player build Android**, cùng shader và thiết lập ánh sáng, lấy kết quả **giả định** sau:

| Biến thể | CPU render-thread work P95 | GPU frame time P95 | Draw calls của nhóm prop (minh họa) | Mesh memory tăng so baseline |
| --- | ---: | ---: | ---: | ---: |
| A0 — Không tối ưu đặc biệt | 8,4 ms | 14,0 ms | 800 | 0 MiB |
| A1 — SRP Batcher | 4,8 ms | 13,9 ms | 800 | ~0 MiB |
| A2 — GPU instancing | 2,5 ms | 13,5 ms | 7 | 0,3 MiB instance data |
| A3 — Static batching | 3,7 ms | 13,9 ms | 95 | +18 MiB geometry data |

**Chú ý:** bảng là **số minh họa để luyện phân tích**, không phải kết quả đo thực, không phải định luật “800 prop luôn còn 7 draw”. Những con số draw và memory thay đổi theo số chunk, pass, mesh/submesh, lightmaps, renderer culling và API.

### Phân tích từng lựa chọn

- **A1:** draw calls không giảm, nhưng CPU render-thread work giảm **8,4 − 4,8 = 3,6 ms** (~42,9%). Đây là lợi ích đúng bản chất SRP Batcher; GPU time gần như giữ nguyên.
- **A2:** CPU giảm **5,9 ms** so baseline (~70,2%) và draw calls nhóm prop giảm mạnh. Nhưng GPU time chỉ giảm **0,5 ms**; nếu GPU đang là đường găng, FPS tăng rất ít. Cần kiểm tra instancing culling/shadows.
- **A3:** CPU giảm **4,7 ms** (~56,0%) nhưng thêm **18 MiB geometry data**. Mobile RAM/graphics memory có thể làm phương án này kém phù hợp dù main thread được lợi.
- **Chọn phương án:** không tuyên bố A2 luôn thắng vì số draw thấp nhất. Nếu prop cần tương tác từng GameObject, A2 manual instancing phải gánh thêm logic riêng; nếu geometry tĩnh và bộ nhớ dư, A3 đáng cân nhắc; nếu Scene hỗn hợp nhiều Material, A1 dễ bảo trì hơn.

**Không cộng CPU render-thread work và GPU frame time** rồi suy ra FPS. Chúng có thể chồng lấp trong pipeline, và còn phần game logic, present/VSync, đồng bộ và driver. Báo frame interval/P95 cuối cùng ở **cùng** phép đo.

## 16. Ma trận kiểm thử hồi quy

| Ca | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| B01 | 200 prop cùng Mesh, cùng Material, instancing on | Frame Debugger có draw instanced hoặc giải thích được vì sao không. |
| B02 | Đổi một nửa prop sang Material instance khác | Phát hiện tách nhóm; không vô tình sửa Material asset. |
| B03 | Bật MPB tint trên toàn bộ prop | Màu đúng; đo lại SRP Batcher path và CPU. |
| B04 | Material chung shader nhưng khác keyword | Shader variants và batch break được nhận diện. |
| B05 | Một Mesh có nhiều submesh/material | Draw per submesh/pass được giải thích, không kỳ vọng một draw duy nhất. |
| B06 | Tắt/bật SRP Batcher trên URP | CPU render thread thay đổi có cơ sở; visual output giữ đúng. |
| B07 | Bật Static Batching cho tường thật sự tĩnh | Memory và geometry ổn, culling không tệ hơn ngoài ngân sách. |
| B08 | Di chuyển thùng đã đánh dấu static | Phát hiện sai quy tắc gameplay, tách khỏi static batch. |
| B09 | Instancing chunk có bounds quá nhỏ | Test culling cho thấy vật biến mất; sửa bounds mới PASS. |
| B10 | Instancing chunk quá lớn, camera chỉ thấy vài prop | Kiểm tra extra GPU work và chọn chunk size phù hợp. |
| B11 | Bật realtime shadows với nhiều cây | Cả shadow pass và main pass được đo; chất lượng tương đương. |
| B12 | Lightmaps/probes khác nhau | Không báo instancing thành công khi lighting biến đổi sai. |
| B13 | MeshRenderer và SkinnedMeshRenderer trong cùng Scene | Không gộp kết luận hai renderer có đường tối ưu khác nhau. |
| B14 | Shader Graph custom được sửa keyword/CBUFFER | SRP compatibility và shader variant được kiểm tra lại. |
| B15 | Scene có alpha particles/UI chồng nhiều lớp | Phân biệt CPU draw overhead với GPU overdraw. |
| B16 | Camera phụ/RenderTexture/Reflection | Đếm draw theo từng camera/pass, không nhầm draw lặp. |
| B17 | Android/PC cấu hình đích, build URP/Built-in tương ứng | Shader không hồng, batching thực tế, CPU/GPU/GC có số liệu. |
| B18 | Chạy 20 phút trên mobile | Cải thiện bền vững khi nhiệt tăng, không chỉ lúc máy nguội. |

Mỗi ca lưu **Unity version, render pipeline/renderer, Graphics API, build ID, chất lượng, thiết bị, camera path, mesh/material/shader variant và CPU/GPU/P95/memory**. Nếu chưa có thiết bị phù hợp, đánh dấu `N/A` có lý do; không tự cho PASS khi mới nhìn Game View.

## 17. Bài tập: khu rừng 1.200 cây và nhiều biến thể vật liệu

**Bối cảnh:** game Unity 3D dùng URP. Một Scene có **1.200 cây**, mỗi cây dùng cùng Mesh và cùng shader, nhưng artist tạo **4 Material màu lá** (mỗi Material được 300 cây dùng chung). Có **150 hòn đá** dùng một Mesh khác, và **80 thùng gỗ** có thể bị đẩy bởi Rigidbody. Cây và đá đứng yên, thùng cần di chuyển. Camera orthographic không được dùng; Level có ánh sáng realtime và shadow caster.

Đội kỹ thuật cần chọn giữa:

- **A:** SRP Batcher, giữ các Material dùng chung, ưu tiên shader compatible.
- **B:** GPU instancing cây theo từng Mesh/Material, có thể cần ít nhất bốn nhóm khác màu.
- **C:** Static Batching cây/đá, không áp dụng cho thùng động.

Tại một lần profiling trên thiết bị mục tiêu, giả định **GPU đang dùng 18 ms/frame**, CPU render thread dùng **9 ms/frame**, game đang cố giữ **60 FPS**. Các số liệu chỉ là dữ kiện học tập; không phải benchmark Unity.

### Yêu cầu

1. Tính ngân sách frame ở 60 FPS. Nếu GPU work là 18 ms, kết luận điều gì và vì sao không được cộng 18 + 9 thành 27 ms để dự báo FPS?
2. Giải thích tại sao **4 Material lá khác nhau** có thể vẫn phù hợp SRP Batcher nếu dùng cùng shader variant, nhưng thường phải tách nhóm khi GPU instancing tự động.
3. Đề xuất cách tổ chức nhóm instanced cho cây, lưu ý shadow pass, bounds/culling và các trường hợp Mesh/Material khác.
4. Vì sao **80 thùng Rigidbody** không phù hợp Static Batching nếu chúng cần di chuyển? Có phương án thay thế nào khi thùng chưa được tương tác?
5. Nêu ba lý do dù draw calls cây giảm, GPU frame time vẫn có thể trên 16,67 ms.
6. Thiết kế một bảng A/B có **CPU render thread, GPU P95, draw calls per pass, SetPass, memory, culling và visual correctness**.
7. Nếu script thêm MPB cho từng cây để đổi màu khi mùa chuyển, cần kiểm tra gì về SRP Batcher, instanced color property và Material ownership?
8. Viết ít nhất sáu ca kiểm thử hồi quy có shadow, camera culling, shader variant, đổi Scene và thiết bị mobile.

### Tự đối chiếu

- 60 FPS tương đương **16,67 ms/frame**. GPU work 18 ms lớn hơn budget khoảng **1,33 ms**, cần điều tra GPU-bound hoặc cách đo/đồng bộ trước kết luận; CPU render-thread 9 ms không đơn giản cộng với GPU 18 ms.
- Bốn Material cây có thể chia sẻ shader variant nên SRP Batcher có thể tối ưu nhiều draw dù Material khác nhau. GPU instancing thông thường cần nhóm cùng **Mesh + Material + shader variant**, nên trước hết xét **4 nhóm cây** (chưa tính giới hạn chunk và pass).
- Static Batching phù hợp cây/đá đứng yên; thùng di chuyển nên dùng MeshRenderer thường, vật lý/renderer động và cân nhắc instancing khi điều kiện hỗ trợ.
- GPU time vẫn cao có thể do **vertex count, shadow pass, overdraw, lighting/postprocessing, render resolution**. Instancing giảm overhead draw submission chứ không giảm tất cả những thứ đó.
- MPB có thể phá đường SRP Batcher cho Renderer; GPU instancing chỉ dùng màu per-instance khi shader thực sự hỗ trợ property đó. Không sửa `sharedMaterial.color` để đổi một cây.
- Cần đo **từng kỹ thuật trong cùng pipeline, cùng Scene và camera/quality**, báo CPU/GPU trên build thiết bị thật và kiểm tra visual correctness.

## 18. Checklist quyết định kỹ thuật

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Có chứng minh CPU render submission là nút thắt không? | CPU render-thread/Timeline và GPU frame time đều được ghi. |
| Đã phân biệt SRP Batcher và GPU instancing chưa? | Biết vì sao draw calls có thể giữ nguyên khi SRP Batcher tốt. |
| Mesh/Material/shader variants có đồng nhất khi instancing không? | Frame Debugger cho thấy nhóm instanced thực tế. |
| Có kiểm tra MPB/material cloning và static flags chưa? | Không vô tình làm mất batching hoặc sửa shared Material asset. |
| Culling/shadow/lightmaps/LOD có giữ đúng không? | Bounds, render passes và hình ảnh qua A/B tương đương. |
| Đã đo chi phí bộ nhớ của Static Batching chưa? | Không đổi RAM/mesh buffers lấy FPS một cách mù quáng. |
| Có xem GPU pixel/vertex work bên cạnh draw overhead không? | Không gọi mọi GPU slowdown là “quá nhiều batches”. |
| Đã profile Player build trên thiết bị đích chưa? | Có P95 CPU/GPU, draw events, memory và test dài hạn. |

**Ghi nhớ:** **SRP Batcher chủ yếu giảm CPU cost khi chuẩn bị lệnh vẽ**, **GPU instancing gom nhiều instance phù hợp**, còn **Static Batching** tối ưu geometry đứng yên và có thể đổi thêm bộ nhớ. Tính tương thích của Mesh, Material, shader variant, property override, shadow và culling quyết định cơ chế nào có hiệu lực. Hãy kiểm chứng bằng Frame Debugger, đo bằng Profiler trên Player build và chỉ chọn kỹ thuật làm **giảm nút thắt thật mà vẫn giữ hình ảnh/gameplay đúng**.
