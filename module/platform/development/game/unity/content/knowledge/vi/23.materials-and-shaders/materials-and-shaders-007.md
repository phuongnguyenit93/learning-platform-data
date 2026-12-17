# Khai thác UV, vertex color và dữ liệu hình học trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Shader không chỉ đọc texture từ Material: nó còn có thể sử dụng **tọa độ UV, màu tại đỉnh (vertex color), vị trí, pháp tuyến, tiếp tuyến và nhiều thuộc tính của mesh** để tạo hiệu ứng có thể tái sử dụng.

Bài thuộc chương **Vật liệu và shader**, tập trung vào cách tổ chức và khai thác dữ liệu hình học trong shader, không phụ thuộc duy nhất vào hình ảnh texture. Sau bài, bạn có thể:

1. Giải thích UV0, các kênh UV bổ sung và cách chúng ánh xạ texture lên mesh.
2. Sử dụng vertex color cho tint, blend vật liệu hoặc mask hiệu ứng.
3. Phân biệt position, normal, tangent, vertex ID và triangle index; hiểu dữ liệu nào được nội suy trên bề mặt.
4. Xây một Shader Graph đọc UV, Vertex Color và Position/Normal trong URP hoặc HDRP.
5. Tạo mesh đơn giản bằng C# với UV0, UV2 và Color32, rồi kiểm tra bằng shader.
6. Tránh lỗi seam, normal map sai, lightmap UV bị ghi đè, culling, shader displacement không khớp collider.
7. Tính ước lượng bộ nhớ thuộc tính đỉnh, chẩn đoán artifact và thử nghiệm trên bản build.

## 1. Shader nhận dữ liệu từ đâu?

Một mesh lưu các **đỉnh** (vertices) và thông tin để ghép thành **tam giác**; GPU chạy các giai đoạn shader để biến dữ liệu ấy thành pixel nhìn thấy trên màn hình.

```mermaid
flowchart LR
    A["Mesh: position, normal, tangent, UV, color"] --> B["Vertex shader"]
    B --> C["Rasterizer: nội suy dữ liệu trên tam giác"]
    C --> D["Fragment shader"]
    E["Material: texture, màu, hệ số"] --> D
    D --> F["Color/depth output"]
```

Có hai nhóm dữ liệu cần phân biệt:

| Nguồn | Ví dụ | Thường thay đổi ở đâu? |
| --- | --- | --- |
| **Thuộc tính mỗi đỉnh** | Position, Normal, Tangent, UV, Color | DCC như Blender/Maya, importer hoặc `Mesh` API |
| **Thuộc tính Material/shader** | Texture, màu tint, smoothness, độ mạnh hiệu ứng | Material Inspector, `MaterialPropertyBlock` hoặc shader |
| **Dữ liệu theo đối tượng/khung hình** | Transform, thời gian, camera position, ánh sáng | Renderer và engine mỗi frame |
| **Dữ liệu phát sinh ở fragment** | Tọa độ UV nội suy, world position nội suy, normal biến đổi | Bước rasterization/fragment shader |

Một texture **không tự biết** ảnh của nó cần nằm ở đâu trên model. UV chỉ ra vị trí lấy mẫu texture; vertex color đưa thêm dữ liệu biến đổi theo bề mặt; normals/tangents cho shader cơ sở tính ánh sáng.

### Nội suy trên tam giác

Giả sử ba đỉnh của một tam giác có màu đỏ, xanh lá, xanh dương. Fragment shader thường nhận **màu đã được rasterizer nội suy** từ màu ba đỉnh (trong phối cảnh còn có hiệu chỉnh phối cảnh đối với các thuộc tính được nội suy phù hợp).

Vì vậy, vertex color tạo được **gradient theo mật độ mesh**, chứ không tự tạo chi tiết tùy ý ở độ phân giải pixel. Nếu một mesh chỉ có bốn đỉnh, bạn không thể vẽ chính xác một hoa văn phức tạp ở giữa nó chỉ bằng bốn màu đỉnh mà không bổ sung mesh, texture hoặc quy tắc shader.

## 2. UV: tọa độ trong không gian lấy mẫu texture

UV là các tọa độ thường được biểu diễn bằng hai số `(u,v)`:

- `u` chỉ trục ngang của một ảnh 2D.
- `v` chỉ trục dọc của ảnh.
- Miền `0..1` thường biểu diễn phạm vi cơ sở của texture, **không phải giới hạn bắt buộc** của UV.

Ví dụ với một mặt phẳng hình vuông:

```text
Vị trí trên mesh           Tọa độ UV0
trái-dưới                  (0, 0)
phải-dưới                  (1, 0)
trái-trên                  (0, 1)
phải-trên                  (1, 1)
```

Nếu tăng UV0 ở góc phải-trên từ `(1,1)` thành `(2,2)`, texture có thể lặp nhiều lần khi **Wrap Mode = Repeat**. Nếu Wrap Mode = Clamp, lấy mẫu ngoài miền cơ sở thường giữ màu rìa. Chỉ thay UV không tự thay đổi hình dạng tam giác.

### UV seams và UV islands

Khi trải một model 3D thành bề mặt 2D, công cụ DCC chia thành **UV islands**. Hai mặt kề nhau trong hình học có thể cần tọa độ UV khác tại cùng vị trí world. Vì một phần tử vertex buffer thường mang **một giá trị UV ở mỗi kênh**, mesh có thể phải **nhân đôi vertex tại seam** để lưu các UV khác nhau.

Hậu quả thực tế:

- Số vertex render có thể lớn hơn số “điểm hình học” artist thấy trong DCC.
- Seam có thể làm texture, normal map hoặc vertex color xuất hiện đường nối nếu dữ liệu hai phía không khớp.
- Một thay đổi topological nhỏ ở DCC có thể làm thay đổi vertex indices, kể cả khi model nhìn gần như giống trước.

**Không dùng index của vertex từ file nguồn làm định danh gameplay lâu dài** nếu mesh còn được tối ưu/reimport và có thể sắp xếp lại đỉnh.

### UV âm, UV lớn hơn 1 và UV layout bất thường

Shader có thể dùng `UV = (-0.5, 2.5)` nếu sampler/wrap mode phù hợp. UV còn có thể lưu dữ liệu tự định nghĩa như hướng dòng chảy, tọa độ vùng hay chỉ số pha trộn. Tuy nhiên, phải mô tả rõ ý nghĩa dữ liệu, vì một UV channel dùng cho lightmapping có ràng buộc khác UV tiling lặp.

## 3. UV0, UV1, UV2…: cách Unity đánh số kênh

Unity hỗ trợ nhiều bộ UV trên mesh. Một nguồn nhầm lẫn phổ biến là **tên thuộc tính C# không trùng số thứ tự kênh theo cách gọi trong Shader Graph**.

| Kênh đánh số từ 0 | Thuộc tính `Mesh` thường dùng | Trong Shader Graph | Vertex attribute HLSL thường dùng |
| --- | --- | --- | --- |
| **UV0** | `mesh.uv` | `UV0` | `TEXCOORD0` |
| **UV1** | `mesh.uv2` | `UV1` | `TEXCOORD1` |
| **UV2** | `mesh.uv3` | `UV2` | `TEXCOORD2` |
| **UV3** | `mesh.uv4` | `UV3` | `TEXCOORD3` |
| **UV4–UV7** | `mesh.uv5` đến `mesh.uv8` hoặc `SetUVs` | Tùy graph/pipeline/node và mục đích | `TEXCOORD4` đến `TEXCOORD7` nếu shader khai báo/hardware cho phép |

`Mesh.SetUVs(channel, values)` sử dụng chỉ số channel bắt đầu từ **0**; cũng có thể lưu Vector3/Vector4 trong một UV channel khi API/import pipeline cho phép. Không giả định mọi UV channel trong mọi asset đều có đúng hai thành phần.

### Cẩn trọng với UV1 dành cho lightmap

**UV0** thường dành cho texture vật liệu; **UV1** thường được dùng làm **lightmap UV** (trong Unity C#: `mesh.uv2`). Hệ bake GI và importer có thể sinh hoặc sửa lightmap UV theo cấu hình.

Nếu bạn sử dụng `mesh.uv2` để lưu mask tùy biến rồi bật **Generate Lightmap UVs**, hai hệ có thể **tranh cùng một channel**. Đối với ví dụ tự tạo mesh trong bài này, ta dùng `mesh.uv3` (**UV2**) để lưu mask riêng và giữ UV1 cho pipeline ánh sáng nếu cần.

**Không coi UV2 là “kênh luôn rảnh” trong mọi dự án.** Một pipeline hoặc tool nội bộ có thể đã dùng UV2/UV3 cho dữ liệu khác. Hãy lập sơ đồ chủ sở hữu UV channels cho từng kiểu mesh, và kiểm tra kết quả sau import/bake trên prefab thực tế.

### UV channel ≠ texture slot

Một Material có thể có nhiều texture slots. Mỗi slot có thể cùng lấy mẫu từ UV0 hoặc sử dụng UV khác thông qua Shader Graph/HLSL. Ngược lại, một UV channel có thể được dùng cho nhiều texture.

Chẳng hạn:

- Base Color dùng UV0 để áp hoa văn.
- Lightmap dùng UV1 do hệ ánh sáng cấp.
- Detail Mask dùng UV2 (dữ liệu tùy biến).
- Normal Map cũng dùng UV0 nhưng diễn giải mẫu texture thành vector pháp tuyến.

Số texture trong Material **không quyết định** mesh cần số UV channel tương ứng.

## 4. Vertex color: thêm dữ liệu ngay trên từng đỉnh

Vertex Color thường lưu một bộ **RGBA** cho mỗi đỉnh. Shader đọc giá trị được nội suy giữa các đỉnh để điều khiển tint, mask hoặc blending.

Ví dụ một tảng đá có hai lớp vật liệu:

- **R**: mức pha trộn giữa đá khô và rêu.
- **G**: mức ướt dùng để thay smoothness.
- **B**: mask bụi hoặc biến thiên màu.
- **A**: cường độ hiệu ứng tùy biến, chẳng hạn phát sáng.

Đây chỉ là **giao ước dữ liệu của shader**, không phải quy tắc Unity tự áp. Nếu shader chỉ nhân `VertexColor.rgb` với Base Color, việc bạn sơn R thành 1 sẽ làm tăng thành phần đỏ chứ **không tự trộn rêu**.

### Ví dụ blend hai texture

Giả sử shader có hai màu từ hai texture tại cùng UV:

\[
C=\operatorname{lerp}(C_{\mathrm{stone}},C_{\mathrm{moss}},w)
\]

Với `w = saturate(vertexColor.r)`:

- R = 0 → chỉ thấy đá.
- R = 0,5 → phối hợp cả hai.
- R = 1 → chỉ thấy rêu.

Có thể nhân thêm mask từ texture:

\[
w = \operatorname{saturate}(vertexColor.r \cdot maskTexture.r)
\]

Như vậy artist điều khiển **vùng lớn** bằng màu đỉnh và texture cung cấp **chi tiết nhỏ**. Cách này thường hiệu quả hơn việc tăng quá nhiều đỉnh chỉ để vẽ hoa văn chi tiết.

### Color32 và độ chính xác

Trong C#, hai dạng API quen thuộc là:

- `mesh.colors` — mảng `Color` với giá trị thành phần dạng float.
- `mesh.colors32` — mảng `Color32` với thành phần byte `0..255`.

Một kênh byte có **256 mức**: mỗi bước xấp xỉ `1/255 ≈ 0,00392` sau chuẩn hóa. Gradient rộng có thể bị banding khi shader phóng đại hoặc áp threshold nhạy. `Color32` thường thuận tiện khi muốn dữ liệu 8-bit gọn; nhưng **dạng vertex buffer thực tế và số byte trong build cần được xác nhận** vì importer, Vertex Attribute Format và pipeline có thể có cách đóng gói khác nhau.

**Vertex color không tự là texture màu sRGB.** Nó là dữ liệu vertex attribute; shader nhận và diễn giải theo quy ước graph/HLSL. Nếu artist đã sơn giá trị với ý nghĩa màu hiển thị, cần thống nhất workflow màu; nếu R/G/B là mask số, **không gamma-correct như albedo texture** chỉ vì giá trị nằm trong RGB.

### Vertex color không thay thế alpha blending

Nếu bạn dùng vertex alpha `A` làm mức trong suốt nhưng shader vẫn ở **Opaque Surface**, thay đổi A có thể không làm đối tượng mờ đi. Cần kết nối alpha tới shader phù hợp và cấu hình **Surface Type = Transparent** hoặc **Alpha Clipping** khi thực sự muốn trong suốt/cắt lỗ.

Opacity, culling, thứ tự vẽ và depth-write có các tác động khác nhau. Đừng dùng Transparent cho mọi thứ chỉ để thấy vertex alpha trong debug: vật liệu transparent có thể làm tăng overdraw và gây lỗi thứ tự hiển thị.

## 5. Position, normal, tangent và topology: phần hình học của shader

Ngoài UV/color, shader thường cần các thuộc tính sau:

| Dữ liệu | Dùng để làm gì? | Lỗi điển hình |
| --- | --- | --- |
| **Position** | Xác định vị trí vertex, clip-space; làm hiệu ứng theo world/object position | Dùng nhầm object space và world space |
| **Normal** | Hướng bề mặt để tính chiếu sáng | Normal bị ngược, thiếu normalize hoặc seam |
| **Tangent** | Trục nằm trên bề mặt, thường gắn với UV0 để dựng tangent space | Normal map lệch hoặc sai hướng |
| **Tangent.w** | Dấu định hướng/handedness của trục phụ khi dựng cơ sở TBN | Mirrored UV làm normal map trông sai |
| **Triangle indices** | Xác định tam giác và thứ tự winding | Backface culling, mặt bị biến mất |
| **Vertex Color** | Gradient/mask theo đỉnh | Bề mặt ít đỉnh không đủ chi tiết |
| **Bounds** | Giúp hệ render/culling biết phạm vi mesh | Mesh biến dạng vượt bounds bị cắt mất |

### Object space và world space

Vị trí đỉnh thường được lưu trong **object space**. `transform.localToWorldMatrix` hoặc các matrix mà pipeline cung cấp chuyển nó sang **world space**. Camera projection đưa dữ liệu từ world/view sang clip space.

Một hiệu ứng dựa vào chiều cao:

\[
w=\operatorname{saturate}\left(\frac{y_{\mathrm{world}}-h_0}{h_1-h_0}\right)
\]

có thể tạo gradient “bùn ở chân, tuyết ở đỉnh” trên nhiều mesh. Nhưng nếu bạn dùng **Object Position.y**, gradient sẽ chạy theo tọa độ cục bộ của từng prefab và có thể không khớp độ cao thế giới.

**Đừng trộn space mà không biến đổi:** lấy vector world-space light direction chấm với object-space normal sẽ tạo ánh sáng sai khi GameObject xoay.

### Normal và phép biến đổi non-uniform scale

Normal không phải chỉ là position vector được nhân cùng ma trận transform. Khi object có scale khác nhau theo X/Y/Z, normal cần được biến đổi đúng (về mặt toán học liên quan **inverse-transpose** của ma trận biến đổi thích hợp). Unity có helper, node hoặc API theo pipeline để xử lý.

Nếu một shader custom lấy `mul((float3x3)unity_ObjectToWorld, normal)` và luôn cho là đúng, ánh sáng có thể sai với non-uniform scaling. Dùng helper/transform normal chính thống và chuẩn hóa lại khi phù hợp.

### Tangent space và normal mapping

Một normal map thường lưu normal trong **tangent space**. Để chuyển sang world space cần cơ sở:

- `T` = tangent.
- `N` = normal.
- `B` = bitangent, có xét dấu orientation (trong đó `tangent.w` thường tham gia).

\[
N_{\mathrm{world}} \approx TBN\cdot N_{\mathrm{tangent}}
\]

Công thức trên nêu nguyên tắc; implementation cần xử lý normalize, non-uniform scale, mirrored UV, negative object scale và convention shader. URP/HDRP Shader Graph thường có node **Normal Vector**, **Tangent Vector** và cách lấy mẫu normal đúng cho pipeline — ưu tiên chúng thay vì tự dựng TBN chưa đầy đủ.

### Winding, backface và số đỉnh thực

Với nhiều shader/cấu hình, **Cull Back** loại các tam giác có thứ tự đỉnh hướng ngược mặt trước. Nếu một quad chỉ hiện khi nhìn từ dưới, kiểm tra **triangle winding** trước khi tắt culling. Một mặt “hai chiều” thực sự có thể cần shader two-sided và điều chỉnh normal hướng mặt sau, không chỉ tắt culling cho mọi material.

## 6. Dùng Shader Graph để phối hợp UV, vertex color và position

Trong dự án **URP hoặc HDRP** có Shader Graph tương thích, tạo một graph mẫu `SG_VertexDataBlend`. Dùng một mặt phẳng/mesh có UV0, UV2 và vertex color để quan sát.

### Thiết kế đầu ra

| Dữ liệu đầu vào | Node/nguồn | Cách dùng |
| --- | --- | --- |
| Base Color Texture | `Sample Texture 2D` với UV node **UV0** | Màu chính của bề mặt |
| Vertex Color RGB | `Vertex Color` node, tách RGB | Tint màu vật liệu |
| Vertex Color Alpha | `Vertex Color` node, kênh A | Mức xuất hiện hiệu ứng |
| Custom UV2 | `UV` node đặt **UV2**, lấy Y | Mức effect từ thấp lên cao |
| Normal của mesh | `Normal Vector` ở World space | Debug hướng hoặc shader lighting |
| Position của mesh | `Position` ở World space | Tạo mask theo chiều cao world |

Công thức minh họa cho graph:

\[
C_{\mathrm{base}}=Texture(UV0)_{\mathrm{RGB}}\cdot VertexColor_{\mathrm{RGB}}
\]

\[
m=\operatorname{saturate}(UV2_y\cdot VertexColor_a)
\]

\[
C_{\mathrm{effect}}=\operatorname{lerp}(C_{\mathrm{base}},C_{\mathrm{heat}},m)
\]

Nối `C_effect` vào **Base Color** của Lit Graph; có thể đưa một thành phần từ `m` vào **Emission** nếu muốn điểm hiệu ứng sáng nổi bật, nhưng emission HDR/bloom cần được cấu hình đúng trong render pipeline.

### Cách dựng theo từng bước

1. Tạo **Shader Graph Lit** tương thích pipeline đang sử dụng; tạo Material `M_VertexDataBlend` từ graph.
2. Tạo property **BaseMap** kiểu Texture2D và **HeatColor** kiểu Color, thêm property điều chỉnh cường độ nếu cần.
3. Tạo `UV` node chọn **UV0**, nối với UV input của `Sample Texture 2D` cho BaseMap.
4. Tạo `Vertex Color`, dùng **Split** để lấy RGB và A. Nhân RGB với BaseMap RGB.
5. Tạo `UV` node thứ hai, chọn **UV2**; dùng Split lấy **G (tương ứng Y)**. Nhân giá trị này với Vertex Color A.
6. Dùng `Saturate` và `Lerp` để trộn BaseColor với HeatColor.
7. Nối kết quả vào Base Color/đầu vào phù hợp của Master Stack. Nếu muốn shader phản ánh normal, dùng cấu hình Lit mặc định và texture normal hợp lệ; không đưa normal vector trực tiếp vào Base Color trừ khi đang chủ ý debug.
8. Lưu graph, gán Material lên mesh và thử thay đổi UV2/color.

**Những điểm cần kiểm tra:** tên property/slot và cách gọi Master Stack thay đổi giữa các phiên bản Shader Graph. Nếu một mesh không có **UV2**, node UV2 thường nhận dữ liệu mặc định/không như dự kiến; không kết luận shader lỗi khi nguồn vertex attribute còn trống.

### Dùng world position để tạo thêm mask

Ví dụ hiệu ứng rêu theo chiều cao `0..2` world unit:

\[
h=\operatorname{saturate}(WorldPosition.y/2)
\]

Bạn có thể nhân `h` với vertex color mask trước khi Lerp. Khi ấy cùng Material gắn lên hai GameObject ở độ cao khác nhau sẽ tạo hiệu ứng khác nhau. Nếu muốn hiệu ứng **di chuyển cùng từng prefab** thì nên dùng Position ở **Object space** hoặc trừ object origin trong world space.

### Giới hạn của Shader Graph trong bài

Shader Graph giúp giảm phần code HLSL và hỗ trợ URP/HDRP, nhưng không bảo đảm mọi node hỗ trợ trên mọi pipeline/pass/platform. Nếu thực hiện vertex displacement, chỉ đưa phép dời position vào **Vertex stage** phù hợp; muốn chỉnh pixel color, thực hiện ở **Fragment stage**. Kiểm tra shader variant, alpha clipping, shadow/depth pass và render graph integration nếu hiệu ứng ảnh hưởng hình học.

## 7. C# thực hành: tạo quad có UV0, UV2 và vertex color

Tạo một GameObject trống `VertexDataQuad`, gắn `MeshFilter`, `MeshRenderer` và script `VertexDataQuad.cs` dưới đây. Gán Material `M_VertexDataBlend` vào MeshRenderer; đặt camera nhìn từ trên xuống theo hướng **Y âm** vì mesh nằm trong mặt phẳng XZ.

```csharp
using UnityEngine;

[RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
public sealed class VertexDataQuad : MonoBehaviour
{
    [SerializeField, Range(1f, 4f)]
    private float uvTiles = 2f;

    private Mesh generatedMesh;
    private MeshFilter meshFilter;

    private void Awake()
    {
        meshFilter = GetComponent<MeshFilter>();

        generatedMesh = new Mesh
        {
            name = "Runtime_VertexDataQuad"
        };

        // Bốn đỉnh trên mặt phẳng XZ, Y = 0.
        generatedMesh.vertices = new[]
        {
            new Vector3(-1f, 0f, -1f), // 0: trái dưới
            new Vector3( 1f, 0f, -1f), // 1: phải dưới
            new Vector3(-1f, 0f,  1f), // 2: trái trên
            new Vector3( 1f, 0f,  1f)  // 3: phải trên
        };

        // UV0: lặp texture với Wrap Mode = Repeat.
        generatedMesh.uv = new[]
        {
            new Vector2(0f, 0f),
            new Vector2(uvTiles, 0f),
            new Vector2(0f, uvTiles),
            new Vector2(uvTiles, uvTiles)
        };

        // Mesh.uv3 chính là UV2 trong Shader Graph.
        // Kênh này giữ mask dọc, không phụ thuộc UV0.
        generatedMesh.uv3 = new[]
        {
            new Vector2(0f, 0f),
            new Vector2(1f, 0f),
            new Vector2(0f, 1f),
            new Vector2(1f, 1f)
        };

        // Phần trên hơi xanh; alpha chuyển từ trái qua phải.
        generatedMesh.colors32 = new[]
        {
            new Color32(255, 255, 255,   0),
            new Color32(255, 255, 255, 255),
            new Color32(100, 160, 255,   0),
            new Color32(100, 160, 255, 255)
        };

        // Winding cho normal hướng +Y.
        generatedMesh.triangles = new[]
        {
            0, 2, 1,
            1, 2, 3
        };

        generatedMesh.RecalculateNormals();
        generatedMesh.RecalculateTangents();
        generatedMesh.RecalculateBounds();

        // Mesh được tạo riêng cho instance tại runtime.
        meshFilter.sharedMesh = generatedMesh;
    }

    private void OnDestroy()
    {
        if (meshFilter != null &&
            meshFilter.sharedMesh == generatedMesh)
        {
            meshFilter.sharedMesh = null;
        }

        if (generatedMesh != null)
        {
            Destroy(generatedMesh);
            generatedMesh = null;
        }
    }
}
```

### Đọc dữ liệu của quad

| Đỉnh | UV0 | UV2 (`mesh.uv3`) | Vertex Color (RGBA byte) |
| --- | --- | --- | --- |
| 0 | (0, 0) | (0, 0) | (255, 255, 255, 0) |
| 1 | (2, 0) | (1, 0) | (255, 255, 255, 255) |
| 2 | (0, 2) | (0, 1) | (100, 160, 255, 0) |
| 3 | (2, 2) | (1, 1) | (100, 160, 255, 255) |

Với công thức `m = UV2.y × VertexColor.a`:

- Đỉnh 0: `0×0=0`.
- Đỉnh 1: `0×1=0`.
- Đỉnh 2: `1×0=0`.
- Đỉnh 3: `1×1=1`.

Vì vậy vùng hiệu ứng tập trung quanh **góc trên-phải**, còn UV0 làm texture lặp hai lần trên hai trục. Mức ở giữa tam giác được nội suy theo các thuộc tính đưa qua rasterizer, không nhất thiết đơn giản bằng nội suy bilinear qua bốn góc: quad gồm **hai tam giác**.

### Vì sao không ghi `mesh.uv2`?

Bài giữ **UV1** trống để tránh chiếm chỗ thường dành cho lightmap. UV2 (thuộc tính `uv3`) là dữ liệu tự định nghĩa cho ví dụ. Một dự án thực tế phải xác nhận hệ GI, importer hoặc shader khác không dùng channel này.

### Hạn chế của script mẫu

- `Awake` chỉ tạo **một mesh** cho instance. Thay `uvTiles` trong Inspector lúc đang chạy không tự dựng lại mesh; muốn hỗ trợ runtime editing cần hàm cập nhật có kiểm soát.
- Không gắn `MeshCollider` vì bài demo shader, **mặt nhìn thấy** khác **vật lý**. Nếu cần va chạm, tạo collider phù hợp và đồng bộ với mesh.
- Đừng sửa `sharedMesh` của **asset prefab/imported mesh** dùng chung ở nhiều đối tượng khi định sửa một instance; ở ví dụ này mesh được tạo mới trong runtime nên quyền sở hữu rõ ràng.
- Nếu mesh bị biến dạng trong vertex shader vượt ra ngoài **bounds** do CPU cung cấp, object có thể bị **frustum culling** khi hình học GPU vẫn đang nhìn thấy. Phải tính/điều chỉnh bounds đủ lớn cho displacement.
- Với mesh vượt giới hạn index 16-bit, cần chọn **index format 32-bit** trước khi gán triangles nếu nền tảng hỗ trợ. Quad bốn đỉnh không gặp vấn đề này.

## 8. ShaderLab/Built-in: đọc trực tiếp TEXCOORD và COLOR

Đối với **Built-in Render Pipeline**, đoạn ShaderLab dưới đây minh họa shader rất gọn để nhìn thấy dữ liệu của quad. Nó đọc:

- `TEXCOORD0`: UV0 để lấy BaseMap.
- `TEXCOORD2`: UV2 tùy biến từ `mesh.uv3`.
- `COLOR`: vertex color RGBA.
- `NORMAL`: hướng bề mặt, dùng cho một phép chiếu sáng kiểm thử đơn giản.

Shader này **không phải PBR** và **không dùng nguyên trạng cho URP/HDRP**. Với SRP, hãy dùng Shader Graph ở mục 6 hoặc viết ShaderLab/HLSL theo các thư viện/pass của pipeline đó.

```hlsl
Shader "Learning/VertexDataPreviewBuiltIn"
{
    Properties
    {
        _BaseMap ("Base Color (UV0)", 2D) = "white" {}
        _Tint ("Tint", Color) = (1,1,1,1)
        _HeatColor ("Heat Color", Color) = (1,0.2,0.1,1)
        _HeatStrength ("Heat Strength", Range(0,1)) = 1
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }

        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _BaseMap;
            float4 _BaseMap_ST;
            float4 _Tint;
            float4 _HeatColor;
            float _HeatStrength;

            struct appdata
            {
                float4 vertex : POSITION;
                float3 normal : NORMAL;
                float4 color  : COLOR;
                float2 uv0    : TEXCOORD0;
                float2 uv2    : TEXCOORD2;
            };

            struct v2f
            {
                float4 clipPos : SV_POSITION;
                float2 uv0 : TEXCOORD0;
                float2 customUV : TEXCOORD1;
                float4 color : COLOR0;
                float lightFactor : TEXCOORD2;
            };

            v2f vert(appdata v)
            {
                v2f o;
                o.clipPos = UnityObjectToClipPos(v.vertex);
                o.uv0 = TRANSFORM_TEX(v.uv0, _BaseMap);
                o.customUV = v.uv2;
                o.color = v.color;

                float3 n = normalize(
                    UnityObjectToWorldNormal(v.normal));
                float3 fakeLightDir = normalize(
                    float3(0.3, 1.0, 0.6));

                o.lightFactor =
                    0.3 + 0.7 * saturate(dot(n, fakeLightDir));
                return o;
            }

            fixed4 frag(v2f i) : SV_Target
            {
                float3 baseColor =
                    tex2D(_BaseMap, i.uv0).rgb *
                    _Tint.rgb * i.color.rgb;

                float mask = saturate(
                    i.customUV.y * i.color.a *
                    _HeatStrength);

                float3 resultColor = lerp(
                    baseColor, _HeatColor.rgb, mask);

                return float4(
                    resultColor * i.lightFactor, 1.0);
            }
            ENDCG
        }
    }
}
```

### Những điểm cần nhìn khi chạy

1. Nếu gán BaseMap là ảnh ô vuông và Wrap = Repeat, các ô lặp theo UV0.
2. Phần trên của quad hơi xanh vì `vertexColor.rgb` được nhân với base color.
3. Góc trên-phải có HeatColor mạnh hơn vì cả `UV2.y` và vertex alpha đều lớn.
4. Nếu thay `mesh.uv3` bằng dữ liệu toàn 0, hiệu ứng heat biến mất **mà texture UV0 vẫn không đổi**.
5. Nếu xoay quad, `lightFactor` thay theo world normal; đây chỉ là **fake lighting cho debug**, không được dùng thay shader Lit của game.
6. Vì shader có `Opaque` và xuất alpha 1, vertex alpha **không làm mặt phẳng trong suốt**: nó chỉ là mask dữ liệu trong phép tính màu.

**Quan trọng:** ví dụ chủ ý tách vertex input (`TEXCOORD2`) khỏi interpolator output (`TEXCOORD1`) để bạn thấy **semantic đầu vào và đầu ra là hai cấu trúc riêng**. Nếu lẫn thứ tự trường HLSL hoặc gán TEXCOORD khác giữa vertex/fragment, shader có thể truyền dữ liệu sai. Việc fragment shader dùng `customUV.y` không phụ thuộc vào tên property `mesh.uv3` ở C#; chúng khớp nhau vì kênh/semantic được khai báo nhất quán.

## 9. Phân tích normal map và dữ liệu hình học trong workflow thật

Shader Lit thường kết hợp **normal mesh** và **normal map**. Cần thống nhất:

1. **Normal mesh** chỉ hướng hình học cơ sở.
2. **Tangent** thường gắn với sự biến thiên của UV0.
3. **Normal texture** lưu giá trị được mã hóa theo convention đã xuất từ DCC.
4. **TBN** biến normal từ tangent space sang world/view space.
5. Hệ lighting tính diffuse/specular với normal phù hợp.

Nếu object dùng normal map mà **mesh thiếu tangents** hoặc tangent basis sai (đặc biệt khi UV bị mirror), các vùng UV island có thể đảo hướng ánh sáng. Khi đó không nên “chữa” bằng cách đổi màu Base Color.

### Đọc biểu hiện lỗi để khoanh vùng

| Biểu hiện | Dữ liệu đáng kiểm tra |
| --- | --- |
| Mặt phẳng bị tối ở góc kỳ lạ | Normal mesh, transforms, scale, shader normal space |
| Một nửa model lõm thành lồi | Quy ước green channel normal map, tangent.w/mirrored UV |
| Texture méo trên tay nhân vật | UV unwrap, UV seam, clip/skinned deformation |
| Màu chuyển đột ngột đúng đường tam giác | Vertex color tại đỉnh, topology hoặc normal seam |
| Normal map chỉ đúng với mesh A, sai ở mesh B | Tangent basis, UV0, importer Recalculate Tangents |
| World-height gradient khác khi parent di chuyển | Đang dùng world position thay vì object position |

Normal map **không tạo thêm polygon**. Nó thay hướng normal dùng trong shading, nên silhouette vẫn theo hình học mesh. Nếu cần thay silhouette, phải dùng hình học thật, tessellation/vertex displacement có hỗ trợ, hoặc giải pháp phù hợp khác.

### Vertex displacement và collider

Một shader có thể dùng UV/vertex color làm **biên độ dịch chuyển đỉnh**:

\[
P' = P + N\cdot A\cdot \operatorname{mask}(UV,Color)
\]

Phép dời ở **vertex stage** thay đổi hình ảnh render nhưng **không tự cập nhật MeshCollider hoặc physics shape**. Nếu player cần đứng trên bề mặt đã biến dạng, collider/motor phải được xử lý riêng theo quy tắc gameplay. Cũng kiểm tra shadow caster/depth passes và **bounds** vì phần mesh mới có thể bị clipping/culling.

## 10. Từ asset import đến runtime: bảo toàn dữ liệu mesh

Những nguồn dữ liệu mesh thường gặp:

- **Model nhập từ DCC:** FBX, glTF qua importer/package hoặc định dạng hỗ trợ khác mang UV, normal, tangent, vertex color. Cần kiểm tra thuộc tính có thực sự được xuất và importer không loại bỏ.
- **Mesh procedural:** C# gán `mesh.vertices`, `mesh.triangles`, `mesh.uv`, `mesh.uv3`, `mesh.colors32` như ví dụ.
- **Skinned Mesh:** dữ liệu UV/color vẫn gắn với các đỉnh, nhưng vị trí/normal có thể được biến đổi qua skinning.
- **Mesh bake/optimize:** công cụ gộp/đơn giản hóa mesh, import optimize, LOD generation có thể tạo vertex mới hoặc làm thay đổi mật độ dữ liệu.
- **GPU-instanced/indirect rendering:** có thể dùng cùng mesh/vertex data nhưng material và dữ liệu **theo instance** được cấp qua cơ chế riêng.

### Kiểm tra trong Editor

1. Chọn model trong Project và xem import settings: Normals, Tangents, Optimize Mesh, Read/Write và cấu hình liên quan.
2. Xác nhận artist đã xuất **vertex color** thật, không chỉ đặt màu Material trong DCC. “Model có màu” không nhất thiết mang thuộc tính vertex color.
3. Kiểm tra UV channels trước/sau import; nếu lightmap auto-generated, xác định nguồn UV1 cuối cùng.
4. Kiểm tra mesh dùng đúng Material/shader; một graph không đọc vertex color sẽ không biểu diễn dữ liệu đó.
5. Dùng Frame Debugger hoặc RenderDoc khi phù hợp để điều tra render pass/bindings; không tự suy từ thumbnail.
6. Với prefab/scene trong player build, kiểm tra chất lượng trên thiết bị đích vì shader variant, precision và attribute support có thể khác Editor.

### Read/Write Enabled và cập nhật mesh

Để thay đổi vertices, UV hoặc colors trên CPU, ứng dụng cần quyền truy cập dữ liệu mesh tương ứng. Với imported mesh, **Read/Write Enabled** hoặc quy trình cấp phát/ghi MeshData có thể là điều kiện cần tùy API và loại mesh. Không bật Read/Write trên tất cả model nếu chỉ dùng chúng để render; nó có thể giữ thêm dữ liệu CPU trong bộ nhớ.

Nếu cần cập nhật vertex color mỗi frame cho hàng trăm mesh:

- Cân nhắc liệu hiệu ứng có thể được tính trong shader từ **world position**, time hoặc material parameter thay vì viết lại vertex buffer.
- Nếu mỗi instance chỉ cần một màu tint, `MaterialPropertyBlock` hoặc per-instance property thích hợp thường rẻ và dễ bảo trì hơn bản sao mesh riêng.
- Nếu dữ liệu thực sự thay đổi theo từng đỉnh, dùng API Mesh cập nhật có kiểm soát, hạn chế allocation, xác định rõ bounds và đo CPU/GPU cost.
- Không gọi `RecalculateNormals` / `RecalculateTangents` mỗi frame nếu thuộc tính không thay đổi hoặc shader không cần tính lại.

## 11. Bộ nhớ và hiệu năng: khi nào thêm channel đáng giá?

Mỗi vertex attribute làm tăng dữ liệu cần lưu/đọc trên GPU. Giả sử **50.000 đỉnh** và muốn bổ sung:

- Một kênh UV tùy biến chứa `Vector2` dùng **2 float32 = 8 byte/vertex**.
- Một kênh `Color32` dùng **4 byte/vertex** trong cấu hình đóng gói 8-bit-per-channel.

Chi phí thô tăng:

\[
50\,000\times(8+4)=600\,000\text{ byte}
\approx0.572\text{ MiB}
\]

Đây là **ước lượng phần thuộc tính mới** trên một mesh, chưa tính alignment, format/buffering thực tế, duplicated vertices do seams, bản sao CPU, dynamic buffers hoặc mesh compression. Nếu GPU/mesh pipeline lưu vertex color ở định dạng khác, con số cũng đổi.

### So vertex color và mask texture

| Giải pháp | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| **Vertex color** | Không cần sample texture chỉ để có mask đơn giản; có thể sơn trực tiếp trên mesh | Chất lượng/độ nét phụ thuộc mật độ đỉnh; thêm vertex bytes |
| **Mask texture** | Chi tiết pixel cao hơn, độc lập tương đối với số đỉnh | Tốn texture memory và bandwidth; cần UV/sampler |
| **Procedural world-space mask** | Không cần asset mask riêng, dễ áp cho nhiều mesh | Tính shader, khó art-direct chi tiết và world/object semantics |
| **Material property per instance** | Dữ liệu gọn, phù hợp điều chỉnh toàn vật | Không cho mask biến thiên theo từng vertex/fragment |
| **Custom UV channel** | Có thể đóng gói gradient/toạ độ hiệu ứng mà không thêm texture | Thêm attribute, phải quản lý ownership channel |

Đừng kết luận **vertex color luôn nhanh hơn texture**: ít texture sample có thể lợi, nhưng tăng vertex bandwidth, nhiều đỉnh hoặc shader phức tạp vẫn gây chi phí. Cần đo bottleneck **vertex processing, fragment overdraw, sampling, memory** trên phần cứng mục tiêu.

### Mật độ vertex quyết định độ chi tiết

Một mặt phẳng 4 đỉnh có gradient đơn giản. Nếu muốn một vệt sơn cong phức tạp bằng vertex color, bạn có thể phải tăng số đỉnh đáng kể, làm tăng chi phí geometry. Khi đó một mask texture nhỏ hoặc procedural function có thể hợp lý hơn.

Với **LOD**, giảm polygon có thể làm mất chi tiết vertex color nếu công cụ simplification không giữ thuộc tính tốt. Kiểm tra shader ở LOD gần và xa chứ không chỉ LOD0.

## 12. Debug theo loại lỗi, không sửa shader bằng cảm giác

| Hiện tượng | Nguyên nhân hay gặp | Cách kiểm tra |
| --- | --- | --- |
| Texture không hiện | UV0 thiếu/sai, Sample Texture dùng UV channel khác, material thiếu texture | Vẽ UV gradient hoặc texture checker |
| Texture kéo giãn ở vài mặt | UV unwrap sai, seam/UV islands, mapping không đều | Xem UV layout trong DCC/Editor |
| Texture lặp không đúng số lần | UV ngoài 0..1 nhưng Wrap=Clamp, tiling/offset khác | Kiểm tra importer, sampler và `_BaseMap_ST` |
| Vertex Color node trả màu gần trắng | Asset không có vertex colors hoặc shader/material khác đang được dùng | Kiểm tra mesh.color arrays và graph |
| Mask đổi khi bật lightmap | Custom data ghi đè UV1 dùng cho lightmap | Dành UV1 đúng vai trò, chuyển dữ liệu tùy biến |
| Hiệu ứng heat ở vị trí sai | Shader Graph đọc UV1 thay UV2, hoặc alpha dùng sai | So bảng Mesh.uv3 → Shader Graph UV2 |
| Màu có banding | Color32 8-bit, mesh ít đỉnh, gradient gắt | Thử texture/float data hoặc thêm đỉnh có kiểm soát |
| Normal map “lồi thành lõm” | Tangent basis/green channel/mirrored UV sai | Kiểm tra normal map import và tangents |
| Mesh chỉ hiện mặt dưới | Triangle winding và backface culling | Kiểm tra index order, normals, culling |
| World gradient lệch khi di chuyển prefab | Dùng World Position trong khi muốn Object Position | Chọn đúng coordinate space |
| Shader displacement làm collider lệch | Chỉ GPU vertex chuyển động, physics không đổi | Đồng bộ gameplay collision hoặc tránh dịch chuyển va chạm |
| Mesh biến dạng bị mất khi camera lia | Bounds CPU quá nhỏ so với GPU displacement | Mở rộng/cập nhật bounds |
| Model đúng trong Editor nhưng sai trên mobile | Shader variant/precision/attribute support khác | Build target, Frame Debugger/Profiler |
| Material gắn prefab sai | Prefab/material dependency hoặc override | Kiểm tra Renderer.sharedMaterials và asset GUID |
| Đổi vertex colors mỗi frame gây lag | CPU allocation, upload vertex buffer, quá nhiều instances | Profile, giảm update, cân nhắc shader-driven |

**Thứ tự debug hữu ích:** kiểm tra **mesh có dữ liệu không → channel/semantic khớp không → coordinate space → shader/material graph → texture importer → render pipeline/pass → player build**. Nếu mask shader đọc UV2 nhưng mesh chỉ có UV0, điều chỉnh bloom hoặc ánh sáng không giải quyết được vấn đề.

## 13. Ma trận kiểm thử kiến thức và scene

Tạo scene `VertexDataLab` có một `VertexDataQuad`, một prefab model nhập từ DCC, một đèn và camera. Đặt một texture checker trên Material và thử cả Shader Graph (URP/HDRP) hoặc Built-in shader mẫu tương ứng dự án.

| Mã | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| MS-01 | Mesh có UV0 từ 0..2, texture Wrap=Repeat | Texture lặp theo cả U và V |
| MS-02 | Giữ UV0, đổi UV2 toàn 0 | Hiệu ứng dùng custom UV2 biến mất, texture chính không đổi |
| MS-03 | Vertex alpha 0 trên toàn mesh | Mask dựa alpha bằng 0, bề mặt vẫn opaque nếu shader Opaque |
| MS-04 | Vertex color RGB thay đổi trên bốn góc | Màu nội suy trên mặt phẳng theo tam giác |
| MS-05 | Quad nhìn từ trên xuống (+Y) | Normal hướng +Y, mặt trước hiển thị |
| MS-06 | Đảo triangle winding | Backface culling/normal thay đổi như dự đoán |
| MS-07 | Shader Graph chọn UV1 thay UV2 | Không còn đúng dữ liệu mask custom theo thiết kế |
| MS-08 | Bật generate lightmap UV | Không ghi đè channel đang dùng bởi shader tùy biến |
| MS-09 | Object xoay hoặc non-uniform scale | World normal transformation và shading vẫn phù hợp |
| MS-10 | Model có mirrored UV islands | Normal map không bị đảo hướng do tangent/handedness sai |
| MS-11 | Vật liệu dùng world-height mask, đổi độ cao prefab | Hiệu ứng thay theo world space |
| MS-12 | Vật liệu dùng object-height mask, di chuyển prefab | Hiệu ứng giữ nguyên theo local shape |
| MS-13 | Thêm displacement trong vertex stage | Kiểm tra bounds, shadow pass và collider riêng |
| MS-14 | Tạo 100 instances dùng chung một mesh | Không cấp phát lại 100 mesh nếu gameplay không cần sửa từng instance |
| MS-15 | Thêm UV Vector2 + Color32 cho 50k vertices | Chi phí thô khoảng 0,572 MiB theo giả định |
| MS-16 | Build trên thiết bị đích | Shader variant, texture/vertex data và chi phí đều được xác minh |

Không phải mọi ca đều áp dụng cho một quad bốn đỉnh; các ca UV island, non-uniform transform, LOD và lightmap cần kiểm tra thêm với **model imported**. Dùng ảnh tham chiếu cùng camera/ánh sáng để so sánh, tránh chỉ đánh giá trên material preview ball.

## 14. Bài tập tổng hợp và tự đối chiếu

**Bối cảnh:** nhóm phát triển **GAME_UNITY** cần một bề mặt năng lượng trong arena. Bề mặt dùng checker texture, có màu xanh dần về phía trên và hiệu ứng đỏ sáng tập trung phía trên-phải. Dữ liệu đã cho:

- Một quad nằm trong XZ với bốn đỉnh như script mục 7, normal +Y.
- `UV0` thay đổi từ `(0,0)` đến `(2,2)`; texture Wrap Mode = Repeat.
- `UV2` nằm trong miền `0..1`, lấy `UV2.y` làm mask dọc.
- Vertex Color RGB phía dưới = `(255,255,255)`, phía trên = `(100,160,255)`.
- Vertex Alpha bằng 0 ở cạnh trái và 255 ở cạnh phải.
- Công thức `m = saturate(UV2.y × vertexAlpha)`.
- Trong bài toán bộ nhớ riêng, **50.000 đỉnh** nhận thêm UV Vector2 và Color32, giả định lần lượt **8** và **4 byte/vertex** trước overhead.

### Phần thực hành

1. Tạo `VertexDataQuad` bằng script. Gán Material có checker texture dùng UV0 và bật Wrap Repeat.
2. Dựng Shader Graph `SG_VertexDataBlend` với UV0, UV2, Vertex Color, Lerp giữa Base Color và Heat Color; hoặc dùng shader Built-in mẫu nếu project thực sự chạy Built-in.
3. Thử xóa dữ liệu `mesh.uv3` trên một bản sao script rồi so sánh kết quả. Giải thích vì sao UV0 vẫn hoạt động.
4. Thử đổi `colors32` để mọi alpha bằng 0. Theo công thức, Heat Color phải biến mất; giải thích vì sao bề mặt không trở thành trong suốt.
5. Thử đổi `uvTiles` từ 2 thành 1 rồi chạy lại scene; so sánh số lần lặp texture mà **không đổi geometry**.
6. Dùng một material khác tạo height blend từ world position. Di chuyển GameObject từ Y=0 lên Y=5 và mô tả sự khác biệt so với object-space mask.
7. Import thêm một mesh từ DCC có UV seam và normal map; kiểm tra tangents/normal ở vùng mirrored UV.
8. Nếu bật lightmapping, xác nhận UV1 thuộc hệ bake và UV2 custom không bị tool nào ghi đè.
9. Tính bộ nhớ thô thêm vào cho 50.000 vertices; sau đó dùng Profiler trên build để đánh giá dữ liệu thật, không nhầm với bộ nhớ của texture.
10. Ghi hình trước/sau, kiểm tra mặt trên/dưới, độ mượt gradient và các ca MS-01 đến MS-16 phù hợp.

### Đáp án đối chiếu

**A. Vì sao checker texture lặp hai lần?**

Vì `UV0` đi từ `0` tới `2` theo hai chiều, kết hợp **Wrap Mode = Repeat**; thay UV chỉ đổi tọa độ lấy mẫu, không thêm tam giác.

**B. `mesh.uv3` là kênh gì trong Shader Graph?**

Đó là **UV2**, cũng tương ứng `TEXCOORD2` trong khai báo vertex input HLSL mẫu. `mesh.uv2` là **UV1**, thường dành cho lightmap.

**C. Với góc trên-phải, mask heat là bao nhiêu?**

`UV2.y = 1` và `Color.a = 255/255 = 1` nên `m = 1`. Các góc còn lại có ít nhất một nhân tử bằng 0, nên `m = 0`. Giá trị giữa hai tam giác được nội suy ở fragment.

**D. Vertex alpha bằng 0 có tự làm shader Opaque trong suốt không?**

Không. Trong shader mẫu, alpha chỉ điều khiển `m` rồi màu đầu ra vẫn có `alpha = 1`. Muốn nhìn xuyên cần cấu hình Surface Type và blending/alpha clip phù hợp.

**E. Normal map có đổi silhouette của model không?**

Không. Normal map thay đổi pháp tuyến dùng để chiếu sáng, **không thêm geometry**; silhouette chỉ thay nếu mesh hoặc vertex positions thay đổi.

**F. Bộ nhớ thô của hai thuộc tính mới cho 50.000 vertices là bao nhiêu?**

\[
50\,000\times(8+4)
=600\,000\text{ byte}
\approx0.572\text{ MiB}
\]

Con số chưa gồm alignment, bản sao CPU, vertex duplication vì UV seam hoặc cách GPU lưu vertex format.

**G. Vì sao cần kiểm tra normal/tangent khi UV bị mirror?**

Vì tangent space có thể thay hướng theo UV island. Nếu bỏ qua dấu `tangent.w` hoặc dùng cơ sở TBN sai, cùng một normal texture có thể tạo ánh sáng trái ngược hai bên seam.

## 15. Ghi nhớ

- **UV0** thường cho texture vật liệu; **UV1** thường dùng lightmap; **UV2** có thể mang dữ liệu riêng, nhưng phải xác nhận ownership của channel.
- **Mesh.uv = UV0**, **Mesh.uv2 = UV1**, **Mesh.uv3 = UV2**; các node Shader Graph và semantic HLSL phải đọc đúng channel.
- **Vertex Color RGBA** là thuộc tính đỉnh được nội suy; ý nghĩa của từng kênh do shader quyết định, không tự là màu hoặc opacity.
- **Position, Normal, Tangent** có hệ tọa độ và phép biến đổi riêng; normal mapping cần TBN/handedness đúng.
- **Shader Graph** phù hợp với URP/HDRP; shader Built-in mẫu dùng CGPROGRAM và không được giả định hoạt động nguyên trạng trong SRP.
- **Vertex displacement** thay hình ảnh, không tự cập nhật physics collider; phải kiểm tra bounds và shadow/depth.
- **Chi phí GPU/CPU** phụ thuộc vertex attributes, số đỉnh thực, texture samples, mesh instances và cách cập nhật; cần đo trên player build.

Hãy thiết kế **giao ước dữ liệu giữa mesh và shader** trước khi tạo hiệu ứng: channel nào chứa gì, giá trị nằm trong hệ tọa độ nào, ai tạo/cập nhật chúng, và shader sẽ dùng chúng ra sao. Khi các hợp đồng này rõ ràng, dự án **GAME_UNITY** có thể khai thác UV, vertex color và dữ liệu hình học một cách nhất quán trên prefab, model nhập từ DCC và mesh tạo bằng C#, đồng thời kiểm soát chất lượng hình ảnh và hiệu năng trên thiết bị đích.
