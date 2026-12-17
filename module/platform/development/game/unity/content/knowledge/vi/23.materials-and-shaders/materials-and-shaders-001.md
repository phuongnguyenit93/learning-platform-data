# Mối liên hệ giữa mesh, material, texture và shader

## Mục tiêu học tập

Một mô hình nhân vật trong Unity có thể có hình dạng đúng nhưng bị **màu hồng**, texture kéo giãn, bề mặt không nhận ánh sáng hoặc thay màu trên một NPC làm đổi màu hàng chục NPC khác. Những lỗi này thường xảy ra vì chúng ta đang trộn lẫn vai trò của **mesh, material, texture và shader**.

Bài thuộc chương **Vật liệu và shader** của module **GAME_UNITY**. Nội dung giúp bạn làm chủ tài nguyên hình ảnh được gắn vào scene, GameObject và prefab, kết nối với C# và MonoBehaviour, đồng thời kiểm tra tác động của rendering tới hiệu năng thiết bị đích. Bài tập trung vào **mối quan hệ giữa bốn loại dữ liệu**, không yêu cầu tự xây cả render pipeline.

Sau bài học, bạn có thể:

1. Giải thích vai trò riêng của **mesh**, **renderer**, **material**, **texture** và **shader** trong một lần vẽ.
2. Chỉ ra cách UV, normal, tangent và submesh kết nối hình học với bề mặt hiển thị.
3. Tạo material có Base Map, Normal Map và giá trị PBR đúng với shader và render pipeline hiện hành.
4. Phân biệt material asset dùng chung với material instance được tạo ở runtime.
5. Nhận biết lúc nào thay texture, material hoặc shader mới giải quyết đúng lỗi.
6. Dùng một script C# để kiểm tra mesh, material slots, shader và texture mà không làm thay đổi asset.
7. Kiểm thử hình ảnh và chi phí GPU/CPU trên thiết bị đích, không suy hiệu năng chỉ từ số lượng GameObject.

> **Quy tắc cốt lõi:** **Mesh** quyết định hình dạng và tọa độ lấy mẫu; **Texture** chứa dữ liệu ảnh; **Shader** định nghĩa cách đọc/tính dữ liệu đó; **Material** chọn shader và cung cấp giá trị đầu vào; **Renderer** kết hợp chúng để Unity có thể gửi lệnh vẽ.

---

## 1. Sơ đồ quan hệ từ GameObject tới pixel

Ví dụ một prefab `PF_Goblin.prefab`:

~~~text
PF_Goblin (GameObject)
├── Transform
├── MeshFilter
│   └── Mesh: MSH_Goblin_Body
│       ├── Positions / Triangles
│       ├── Normals / Tangents
│       ├── UV0, UV1...
│       └── Submesh 0, Submesh 1
├── MeshRenderer
│   ├── Material slot 0 → MAT_Goblin_Skin
│   │   ├── Shader: Universal Render Pipeline/Lit
│   │   ├── Base Map → TEX_Goblin_Albedo
│   │   ├── Normal Map → TEX_Goblin_Normal
│   │   └── Base Color / Metallic / Smoothness
│   └── Material slot 1 → MAT_Goblin_Armor
│       └── Shader và texture của phần giáp
└── CapsuleCollider (phục vụ physics, không tạo hình ảnh)
~~~

Một cách nhìn khác:

~~~mermaid
flowchart LR
    Mesh["Mesh<br/>vertices, indices, normals, UV"] --> Renderer["Renderer<br/>submesh ↔ material slots"]
    Texture["Texture asset<br/>pixel/mipmaps"] --> Material["Material<br/>shader + properties"]
    Shader["Shader<br/>vertex/fragment/pass"] --> Material
    Material --> Renderer
    Transform["Transform<br/>model matrix"] --> Renderer
    Camera["Camera + pipeline<br/>culling, lights, passes"] --> GPU["GPU draws"]
    Renderer --> GPU
    GPU --> Output["Pixels / RenderTexture"]
~~~

**Vai trò chính xác:**

| Thành phần | Trả lời câu hỏi | Không tự làm gì? |
| --- | --- | --- |
| **Mesh** | “Đỉnh và tam giác tạo hình dạng gì? UV nằm ở đâu?” | Mesh không tự tô màu hay xuất hiện trên màn hình. |
| **Texture** | “Tại tọa độ UV này có dữ liệu màu/normal/mask gì?” | File PNG không tự quyết định bề mặt nhận ánh sáng thế nào. |
| **Shader** | “Biến đổi đỉnh, lấy mẫu và xử lý pixel ra sao? Có những pass nào?” | Shader không tự chọn texture cụ thể của từng Goblin. |
| **Material** | “Dùng shader nào và cung cấp các texture/giá trị nào?” | Material không tự tạo hình học hay camera. |
| **Renderer** | “Mesh/submesh nào dùng material slot nào, có cast shadow không?” | Renderer không tự biến Collider thành hình vẽ. |
| **Camera + pipeline** | “Vật nào được đưa vào render, theo thứ tự/pass nào, ghi vào đâu?” | Camera không thay thế dữ liệu mesh/material. |

Trong phần lớn ví dụ 3D tĩnh, `MeshFilter` giữ `Mesh` và `MeshRenderer` giữ danh sách `Material`. Với nhân vật có xương, `SkinnedMeshRenderer` thường giữ mesh và thực hiện skinning, không bắt buộc cần MeshFilter. Với sprite 2D, `SpriteRenderer` dùng dữ liệu Sprite/Texture và hệ quy tắc sorting tương ứng.

### Một hình dạng, nhiều vẻ ngoài

Cùng một Mesh `MSH_Goblin_Body` có thể được dùng ở ba prefab:

- Goblin A dùng `MAT_Goblin_Green`.
- Goblin B dùng `MAT_Goblin_Blue`.
- Goblin C dùng `MAT_Goblin_Damaged`.

Các prefab **có thể chia sẻ geometry** nhưng hiển thị khác nhờ material properties. Ngược lại, cùng một material có thể áp lên Cube, Sphere và model Goblin: **hình dạng khác nhưng cách shading có thể giống**.

Đây là lý do không nên xuất một bản mesh mới chỉ để đổi màu áo, hoặc tạo shader mới cho mỗi NPC khi khác biệt chỉ nằm ở texture/giá trị material.

## 2. Mesh: hình học và các kênh dữ liệu đỉnh

Một `Mesh` chứa dữ liệu cho những điểm tạo nên hình dạng. Các thành phần phổ biến:

| Thuộc tính Mesh | Ý nghĩa | Ảnh hưởng tới bề mặt |
| --- | --- | --- |
| **Vertices/positions** | Vị trí các đỉnh trong local space. | Quyết định hình dạng khi kết hợp Transform. |
| **Indices/triangles** | Kết nối đỉnh thành tam giác. | Tạo mặt được rasterize; chiều winding ảnh hưởng back-face culling. |
| **Normals** | Hướng pháp tuyến của bề mặt. | Quan trọng khi tính ánh sáng, đặc biệt với Lit shader. |
| **Tangents** | Hướng tiếp tuyến, thường đi cùng normal. | Hỗ trợ chuyển normal map từ tangent space sang không gian tính sáng. |
| **UV0, UV1...** | Tọa độ để lấy mẫu texture/lightmap và dữ liệu khác. | Quyết định ảnh được trải lên phần nào của mesh. |
| **Vertex colors** | Màu/giá trị trên từng đỉnh. | Chỉ có hiệu lực khi shader thực sự đọc kênh này. |
| **Submeshes** | Nhóm indices/triangles dùng để gắn material khác nhau. | Ảnh hưởng số material slots và lượt vẽ. |
| **Bones/weights** | Dữ liệu skinning của mesh có rig. | Cho SkinnedMeshRenderer biến dạng khi Animator chạy. |

### 2.1. Pháp tuyến không phải texture normal map

- `Mesh normals` là **dữ liệu hướng ở đỉnh**, được nội suy trên bề mặt cho shading.
- **Normal map** là texture chứa biến thiên hướng bề mặt nhỏ hơn, thường trong **tangent space**.
- Normal map không làm mesh có thêm tam giác hoặc thay đổi silhouette. Nó làm thay đổi cách ánh sáng phản ứng trên bề mặt khi shader sử dụng dữ liệu đó.

Một cục đá chỉ có vài tam giác có thể nhìn “gồ ghề” nhờ normal map, nhưng đường viền ngoài vẫn theo mesh gốc. Muốn thay silhouette thực sự, cần geometry/displacement thích hợp, không chỉ thay normal texture.

### 2.2. Submesh và material slot

Giả sử một Mesh gồm:

~~~text
Submesh 0 = da Goblin
Submesh 1 = áo giáp
Submesh 2 = vũ khí
~~~

Khi gán lên Renderer, thông thường:

| Mesh | Renderer |
| --- | --- |
| Submesh 0 | Material slot 0 → Skin |
| Submesh 1 | Material slot 1 → Armor |
| Submesh 2 | Material slot 2 → Metal |

**Một Mesh không đồng nghĩa một draw call.** Mỗi submesh/material và mỗi pass như shadow/depth có thể phát sinh công việc vẽ. Nếu Renderer có **nhiều material slots hơn số submesh**, Unity có thể vẽ submesh đầu bằng những material còn dư theo cơ chế được tài liệu hóa, khiến vẽ chồng và tốn chi phí mà không tạo lợi ích với vật liệu opaque. Nếu số slot ít hơn nhu cầu, cấu hình material cần được kiểm tra theo đúng mesh và pipeline.

**Khi thiết kế asset:** không tách da/áo/vũ khí thành nhiều submesh chỉ vì tên logic khác nhau nếu chúng thực sự có thể chia sẻ một material/texture atlas; nhưng cũng không gộp cưỡng ép những phần cần shader hoặc tính năng rất khác nhau. Đo trên scene thật để chọn.

Nguồn: [Mesh.subMeshCount](https://docs.unity3d.com/ScriptReference/Mesh-subMeshCount.html), [Mesh Renderer](https://docs.unity3d.com/Manual/class-MeshRenderer.html).

## 3. UV: cầu nối giữa mesh và texture

Texture là ảnh hai chiều; mesh thường là hình học ba chiều. **UV coordinates** ánh xạ một điểm trên bề mặt mesh tới vị trí cần đọc trong texture.

- `U` tương ứng hướng ngang của texture.
- `V` tương ứng hướng dọc.
- Một góc UV thông thường là `(0,0)`, góc đối diện là `(1,1)`.
- UV không nhất thiết bị giới hạn trong khoảng `0..1`; khi `Wrap Mode = Repeat`, tọa độ vượt biên có thể làm texture lặp lại.

Ví dụ mặt phẳng với UV0 từ 0 đến 1:

~~~text
Texture (2D)                 Quad (mesh)
V=1 ┌─────────────┐         góc trên: (0,1) ─ (1,1)
    │  vân đá     │                 │        │
V=0 └─────────────┘         góc dưới: (0,0) ─ (1,0)
    U=0          U=1
~~~

Shader lấy UV đã nội suy ở pixel, dùng `Sample Texture 2D` hoặc hàm sampling tương ứng để lấy màu. Nếu mesh **không có UV0**, một shader đòi UV0 không có tọa độ phù hợp để đặt Base Map; bề mặt có thể lấy mẫu sai, co cụm vào một vùng ảnh hoặc không hiển thị như mong muốn.

### 3.1. Tiling và offset không thay mesh

Với texture được lấy mẫu ở UV0, một cách biến đổi phổ biến là:

\[
\mathbf{uv}_{\mathrm{sample}}
  = \mathbf{uv}_{0}\odot \mathbf{tiling} + \mathbf{offset}
\]

Trong đó phép nhân `⊙` thực hiện theo từng thành phần U/V.

Ví dụ:

- `Tiling = (1,1), Offset = (0,0)`: dùng UV nguyên bản.
- `Tiling = (2,2)`: toàn vùng UV 0–1 được trải qua hai chu kỳ texture mỗi chiều, **nếu Wrap Mode và shader cho phép**.
- `Offset = (0.5,0)`: dịch điểm lấy mẫu sang vùng U khác.

Tiling/Offset trên Material **không sửa dữ liệu UV trong Mesh asset**. Shader phải hỗ trợ và thực sự áp dụng hai tham số đó (Shader Graph có node `Tiling And Offset`; shader viết tay thường có `_BaseMap_ST` và phép biến đổi UV). Nếu Shader Graph nối UV thẳng vào Sample Texture 2D mà bỏ qua tham số tiling, thay thanh Tiling trong Material có thể **không thấy tác dụng**.

### 3.2. Khi nào tạo UV mới?

Dùng DCC (Blender, Maya...) để chỉnh UV nếu:

- Texture bị kéo dài trên một mặt dù hình học đúng.
- Một phần model lấy sai vùng trên atlas.
- Cần seam hợp lý cho nhân vật/môi trường.
- Cần kênh UV dành riêng cho lightmapping hoặc dữ liệu shader khác.

Đừng cố khắc phục UV sai trên từng tam giác chỉ bằng thay `material.mainTextureScale`: scale toàn bộ không thay được cách các đảo UV đã được unwrap.

**Chi tiết kỹ thuật:** `Mesh.uv` là kênh UV0; truy cập `mesh.uv` trả về mảng dữ liệu và có thể cấp phát bộ nhớ. Muốn kiểm tra **có UV hay không** mà không cần đọc mọi tọa độ, có thể dùng `mesh.HasVertexAttribute(VertexAttribute.TexCoord0)`. Với mesh rất lớn, tránh đọc `mesh.uv` mỗi frame chỉ để debug.

Nguồn: [Mesh.uv](https://docs.unity3d.com/ScriptReference/Mesh-uv.html).

## 4. Texture là dữ liệu; shader mới quy định cách hiểu dữ liệu

Một material PBR có thể có nhiều texture khác vai trò. Dù đều được lưu dưới dạng ảnh, **giá trị pixel không có cùng ý nghĩa**.

| Loại texture | Nội dung | Shader dùng để làm gì? | Import lưu ý |
| --- | --- | --- | --- |
| **Albedo/Base Map** | Màu nền của bề mặt. | Màu nền, thường kết hợp `Base Color`. | sRGB thường bật cho màu LDR trong Linear project. |
| **Normal Map** | Hướng biến thiên bề mặt. | Phản ứng chiếu sáng cục bộ. | Đặt Texture Type = Normal map; không coi như ảnh màu. |
| **Metallic/Mask** | Mức kim loại hoặc kênh dữ liệu vật liệu. | Mô hình phản xạ; mapping tùy shader. | Dữ liệu kỹ thuật thường không sRGB; kiểm tra packing. |
| **Roughness/Smoothness** | Độ rộng/tập trung vùng phản xạ. | Bề mặt thô hay bóng. | **Roughness không đồng nhất Smoothness**; có thể cần đảo kênh/chuyển đổi. |
| **Ambient Occlusion** | Giá trị che khuất ánh sáng môi trường. | Điều chỉnh một phần đóng góp ánh sáng gián tiếp. | Đọc như dữ liệu, kiểm tra kênh do shader yêu cầu. |
| **Emission** | Màu/cường độ phát sáng. | Vùng sáng tự phát từ bề mặt shader. | Emission không tự thay thế real-time Light; Bloom phụ thuộc hậu kỳ. |
| **Opacity/Alpha** | Mức trong suốt/cắt hình. | Blending hoặc alpha clipping. | Phải bật loại Surface và pass hỗ trợ, không chỉ có alpha trong PNG. |
| **Height/Detail** | Độ cao tương đối/chi tiết bổ sung. | Parallax/detail/displacement nếu shader có hỗ trợ. | Không giả định Shader Lit mặc định luôn dùng mọi map. |

### 4.1. sRGB, Linear và normal map

Trong project dùng **Linear color space**, texture màu LDR (albedo, UI color) thường được gắn cờ **sRGB (Color Texture)** để GPU chuyển dữ liệu khi lấy mẫu cho phép tính ánh sáng. Texture dữ liệu như normal, metallic, AO, roughness thường phải được xử lý ở **linear/data space**, không áp gamma-to-linear như ảnh màu.

**Ví dụ lỗi:** một roughness map được import như sRGB color, shader nhận các giá trị đã chuyển không đúng ý nghĩa, khiến bề mặt bóng/mờ khác thiết kế. Một normal map import dưới Texture Type mặc định có thể được sampling và giải mã không đúng với shader Lit.

Theo tài liệu Unity, sRGB flag chủ yếu liên quan khi project sử dụng Linear color space; normal map và dữ liệu không phải màu thường được đánh dấu linear theo loại texture. **Đừng sửa sRGB theo tên file một cách máy móc**; đối chiếu giá trị được shader mong đợi.

Nguồn: [TextureImporterSettings.sRGBTexture](https://docs.unity3d.com/6000.0/ScriptReference/TextureImporterSettings-sRGBTexture.html).

### 4.2. Import settings và phần cứng

| Cấu hình | Hành vi cần hiểu |
| --- | --- |
| **Max Size** | Giới hạn độ phân giải texture sau import theo cấu hình. |
| **Texture Compression** | Giảm bộ nhớ/bandwidth bằng định dạng phù hợp GPU; có thể giảm chất lượng. |
| **Mipmaps** | Các mức ảnh nhỏ dần để lấy mẫu ở khoảng cách khác nhau, thường giảm aliasing khi texture nhỏ trên màn hình. |
| **Filter Mode** | Point/Bilinear/Trilinear và anisotropic filtering ảnh hưởng cách lấy mẫu giữa texel và mip level. |
| **Wrap Mode** | Repeat/Clamp/Mirror... khi UV ra khỏi `0..1`, tùy loại texture/platform. |
| **Platform Override** | Có thể chọn định dạng và kích thước khác nhau cho Android/iOS/PC trên **cùng asset**. |

Một texture RGBA32 **1024×1024** không nén chiếm khoảng:

\[
1024\times1024\times4 = 4\,194\,304\ \text{bytes} \approx 4\ \text{MiB}
\]

Nếu có đầy đủ mip chain, tổng xấp xỉ **5,33 MiB** cho định dạng uncompressed 32-bit. Đây là **ước lượng chỉ cho texture data**; không tính asset metadata, shader/resource buffer, và không phản ánh bộ nhớ sau compression thực tế. Đừng mặc định cứ PNG nhỏ trên ổ đĩa thì GPU texture cũng nhỏ.

## 5. Material: cấu hình một shader cho một bề mặt cụ thể

Trong Material Inspector, bạn không “vẽ texture trực tiếp lên Mesh”. Bạn **chọn shader** rồi gán texture/giá trị cho các property mà shader cung cấp:

~~~text
Shader định nghĩa:
  _BaseMap    : Texture2D
  _BaseColor  : Color
  _BumpMap    : Normal Map
  _BumpScale  : Float
  ...

Material "MAT_Goblin_Skin" lưu:
  Shader = URP/Lit
  _BaseMap    = TEX_Goblin_Albedo
  _BaseColor  = (0.6, 1.0, 0.6, 1.0)
  _BumpMap    = TEX_Goblin_Normal
  _BumpScale  = 1.0
~~~

Danh sách property ở trên **chỉ minh họa một nhóm property phổ biến của URP/Lit**; các shader custom/Shader Graph/HDRP có thể dùng tên khác và kênh texture khác.

### 5.1. Cùng Shader, nhiều Material

Ví dụ cả `MAT_Rock_Dry` và `MAT_Rock_Wet` đều dùng `URP/Lit`:

| Property | Dry | Wet |
| --- | --- | --- |
| Base Map | Cùng texture đá | Cùng texture đá |
| Base Color | Xám nhạt | Xám đậm |
| Smoothness | `0.20` | `0.80` |
| Normal Map | Normal đá | Normal đá |

**Hình học không thay**; ánh sáng làm mặt ướt có vùng phản xạ sắc/nổi bật hơn tùy môi trường, shader và light setup. Muốn có nước thực sự chảy hoặc phản xạ đặc biệt, phải có shader/hiệu ứng phù hợp; một giá trị Smoothness cao không tự mô phỏng toàn bộ nước.

### 5.2. Lit và Unlit

- **Lit:** đọc normal, lighting và tham số vật liệu tương ứng; kết quả thường đổi khi nguồn sáng hoặc môi trường thay đổi.
- **Unlit:** vẽ màu/texture theo mô hình không nhận chiếu sáng thông thường; hữu ích cho HUD, marker, icon hoặc phong cách nghệ thuật có chủ ý.
- **Custom Shader/Shader Graph:** có thể đọc UV và texture để trộn màu, tạo dissolve, outline hoặc hiệu ứng đặc biệt theo yêu cầu.

Nếu một tượng đá dùng **Unlit**, thêm Point Light cạnh tượng thường không tạo hiệu ứng chiếu sáng như với Lit. Đây không nhất thiết là lỗi Light; là lựa chọn shader.

### 5.3. Tương thích giữa Built-in, URP và HDRP

Shader được viết cho Built-in không mặc định hỗ trợ URP/HDRP. Khi chuyển pipeline, material có thể **magenta/pink** vì shader/pass không tương thích, không phải vì texture PNG bị hỏng.

- **Built-in Standard** thường dùng tên property như `_MainTex`.
- **URP/Lit** thường dùng `_BaseMap` và `_BaseColor`; normal dùng `_BumpMap` trong các shader tương ứng.
- **HDRP/Lit, Shader Graph tự tạo** có property naming, mask packing hoặc surface options riêng.

Trong C#, nên kiểm tra `material.HasProperty(propertyID)` trước `SetTexture`/`GetTexture`; không coi một tên property là chuẩn chung cho mọi shader.

Tài liệu: [URP Lit Shader](https://docs.unity.cn/Packages/com.unity.render-pipelines.universal%4014.0/manual/lit-shader.html), [Shader conversion HDRP to URP](https://docs.unity.cn/Manual/urp/convert-hdrp-shaders-to-urp.html).

## 6. Shader: nơi bề mặt được tính thành màu pixel

Có hai cách làm việc phổ biến:

- **Shader Graph (URP/HDRP):** nối các node tương ứng **Texture2D → Sample Texture 2D → Multiply Color → Base Color**, normal → Normal, và các giá trị Metallic/Smoothness. Phù hợp để quan sát trực quan luồng dữ liệu.
- **ShaderLab/HLSL:** khai báo material properties, shader pass, vertex input/output và các phép sampling/tính màu. Phù hợp khi cần kiểm soát kỹ thuật và tối ưu riêng.

### 6.1. Ví dụ phép tính trong shader

Một mô hình đơn giản:

\[
C_{\text{surface}}(u,v)
= C_{\text{texture}}(u,v)\times C_{\text{tint}}
\]

Trong đó `C_texture` được sample tại UV; `C_tint` đến từ material property. Với **Unlit**, có thể trả màu này trực tiếp; với **Lit**, màu còn đi qua phần tính ánh sáng theo shader và pipeline.

Pseudo-code:

~~~hlsl
float2 sampleUV = uv0 * tiling + offset;
float4 sampled = SampleBaseMap(sampleUV);
float4 surfaceColor = sampled * materialTint;

// Unlit: output = surfaceColor
// Lit: output = Lighting(surfaceColor, normal, roughness, ...)
// Đây là PSEUDO-CODE giải thích luồng, không phải shader biên dịch được.
~~~

**Tiling/Offset ở Material chỉ tác động nếu shader sử dụng chúng.** Trong URP ShaderLab, một Texture2D property như `_BaseMap` có thể đi cùng `_BaseMap_ST` và `TRANSFORM_TEX`; `SAMPLE_TEXTURE2D` thực hiện lấy mẫu ở UV đã biến đổi. Trong Shader Graph, phải nối đúng các node biến đổi UV.

Nguồn hướng dẫn có mã shader URP hoàn chỉnh: [Draw a texture in a shader in URP](https://docs.unity.cn/Manual/urp/writing-shaders-urp-unlit-texture.html).

### 6.2. Thực hành Shader Graph cơ bản

Với project **Unity 6 + URP** (đã có Shader Graph tương thích):

1. Trong `Assets/_Game/Shaders`, tạo **URP Unlit Shader Graph** tên `SG_UVTextureTint`.
2. Tạo property **Texture2D** có Reference `_BaseMap` (cấu hình Exposed tùy công cụ), và property **Color** có Reference `_TintColor`. Giữ tên này nhất quán khi tạo material.
3. Lấy `UV` (UV0) → `Tiling And Offset` → `Sample Texture 2D` (Texture lấy từ property `_BaseMap`).
4. Dùng `Multiply` giữa kết quả sampling và `_TintColor`; nối RGB vào **Base Color** và alpha vào **Alpha** nếu graph/surface setting hỗ trợ.
5. Lưu graph, tạo Material `MAT_UVTextureTint` dùng shader mới, gán một texture thử dạng ô caro lên Quad.
6. Đổi Tiling từ `(1,1)` sang `(2,2)` trong graph/property do bạn tạo, quan sát hai chu kỳ texture trên mỗi chiều.
7. Chuyển một lần sang shader **URP/Lit** cùng Base Map để so sánh ảnh hưởng của Directional Light.

**Lưu ý phiên bản giao diện:** tên node/port và chỗ cấu hình Surface/Alpha có thể khác theo phiên bản Shader Graph; một số property liên quan Tiling/Offset cần được expose và nối riêng. Tránh khẳng định mọi phiên bản tự tạo biến _ST hoặc áp dụng Tiling trong Material khi graph chưa nối chúng.

### 6.3. Transparent và Alpha Clipping

Alpha trong texture **chỉ là dữ liệu**. Muốn nhìn xuyên:

- Cần **Surface Type Transparent** và blend mode phù hợp nếu muốn alpha blending.
- Cần **Alpha Clipping/Cutout** và threshold nếu muốn phần pixel trong hoặc ngoài theo ngưỡng, ví dụ lá cây.
- Vật liệu **Opaque** thường bỏ qua alpha như độ trong suốt trừ khi shader có logic riêng.

Transparent thường có vấn đề sorting/overdraw khác opaque; **MeshRenderer sorting và depth** cùng render queue ảnh hưởng kết quả. Nếu tóc dạng card, tán lá hoặc kính bị hiện sai, hãy kiểm tra loại Surface/Alpha Clip trước khi thay mesh.

## 7. Dùng chung Material asset và thay đổi lúc chạy

Một prefab có thể được instantiate thành 50 NPC cùng trỏ tới **một Material asset**. Điều này tiết kiệm quản lý nội dung và có thể hỗ trợ tối ưu draw theo điều kiện phù hợp. Tuy nhiên, code thay material cần hiểu ba con đường:

| API/thao tác | Điều gì xảy ra? | Dùng khi nào? |
| --- | --- | --- |
| `renderer.sharedMaterial` / `sharedMaterials` | Đọc hoặc thay tham chiếu tới Material **dùng chung**. | Kiểm tra cấu hình hoặc gán material asset khác có chủ đích. |
| `renderer.material` / `materials` | Có thể **tạo bản sao material** cho riêng Renderer khi truy cập. | Muốn chỉnh property riêng của một instance và quản lý vòng đời. |
| `MaterialPropertyBlock` | Cung cấp một số property override theo Renderer/draw mà không sửa Material asset. | Dùng khi hiểu tác động với batching/instancing và pipeline hiện tại. |

### 7.1. Cạm bẫy: thay sharedMaterial làm mọi NPC đổi màu

~~~csharp
// Cảnh báo: nếu nhiều Renderer dùng cùng Material asset,
// lệnh này sửa giá trị SHARED, không chỉ của một Goblin.
renderer.sharedMaterial.SetColor("_BaseColor", Color.red);
~~~

Với `Renderer.sharedMaterials`, getter trả về **một bản sao mảng tham chiếu**, không phải bản sao các Material asset. Gọi `sharedMaterials[0].SetColor(...)` vẫn sửa **đối tượng Material dùng chung** (và có thể làm thay đổi asset trong project khi thao tác qua Editor). Muốn đổi **slot** của một renderer, lấy mảng, thay phần tử rồi gán mảng trở lại.

### 7.2. Ví dụ C#: đổi Material asset cho một slot

Ví dụ này **không sửa thuộc tính** của Material dùng chung: nó chỉ thay **tham chiếu material slot** ở renderer hiện tại, rồi trả lại khi tắt component. Tạo `MaterialVariantSwitcher.cs`:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Renderer))]
public sealed class MaterialVariantSwitcher : MonoBehaviour
{
    [SerializeField] private int slotIndex = 0;
    [SerializeField] private Material[] variants;

    private Renderer targetRenderer;
    private Material[] originalSlots;

    private void Awake()
    {
        targetRenderer = GetComponent<Renderer>();
    }

    private void OnEnable()
    {
        // Lưu slot ban đầu của instance này.
        originalSlots = targetRenderer.sharedMaterials;
    }

    public void UseVariant(int variantIndex)
    {
        if (variants == null ||
            variantIndex < 0 || variantIndex >= variants.Length ||
            variants[variantIndex] == null)
            return;

        Material[] slots = targetRenderer.sharedMaterials;

        if (slotIndex < 0 || slotIndex >= slots.Length)
        {
            Debug.LogWarning("Material slot không hợp lệ.", this);
            return;
        }

        slots[slotIndex] = variants[variantIndex];
        targetRenderer.sharedMaterials = slots;
    }

    private void OnDisable()
    {
        // Hợp lệ khi script này là owner duy nhất của các slot.
        if (targetRenderer != null && originalSlots != null)
            targetRenderer.sharedMaterials = originalSlots;

        originalSlots = null;
    }
}
~~~

**Cách dùng:** chuẩn bị hai Material asset `MAT_Goblin_Normal` và `MAT_Goblin_Damaged` dùng shader tương thích; gán vào `variants` của component trên Goblin prefab; trong gameplay khi HP thấp gọi `UseVariant(1)`. Chỉ Renderer instance này đổi tham chiếu, các NPC khác vẫn dùng asset cũ. `OnDisable` khôi phục slot để dùng cùng object pool.

**Giới hạn:** code giả định một chủ thể sở hữu material slots của Renderer. Nếu hệ VFX/animation cũng thay slot trong cùng lúc, `OnDisable` có thể ghi đè kết quả của hệ khác; phải có phối hợp owner. Nếu prefab dùng nhiều material slots, xác định đúng `slotIndex` trước khi chạy. Khi cần thay **giá trị màu tùy ý** thay vì chọn giữa asset đã có, cân nhắc tạo Material instance **một lần** bằng `new Material(template)` rồi `Destroy` instance khi không dùng; **không tạo material mới mỗi frame**.

### 7.3. MaterialPropertyBlock không phải lúc nào cũng tối ưu nhất

`MaterialPropertyBlock` cho phép override, ví dụ mỗi Goblin có màu khác mà không sửa Material asset. Trong **Built-in** nó có thể giảm chi phí so với tạo nhiều material cho một số kịch bản; tuy nhiên trên **URP/HDRP dùng SRP Batcher**, Renderer có MaterialPropertyBlock **không tương thích đường SRP Batcher**. Vì vậy:

- Nếu dự án sử dụng SRP Batcher, cần so sánh **Material asset khác nhau**, Material instance, MaterialPropertyBlock và **GPU instancing** theo shader và số NPC.
- Nếu tạo rất nhiều Material instance chỉ để đổi một màu, có thể tăng memory và mất lợi thế batching.
- Nếu dùng GPU instancing, khả năng gộp draw phụ thuộc mesh, shader, material và pipeline; không giả định bật một checkbox là tự được mọi tối ưu.
- Đo CPU render thread, draw/batch và GPU frame time bằng Frame Debugger/Profiler trên đúng thiết bị.

Nguồn: [Renderer.material](https://docs.unity3d.com/ScriptReference/Renderer-material.html), [Renderer.sharedMaterials](https://docs.unity3d.com/ScriptReference/Renderer-sharedMaterials.html), [SRP Batcher](https://docs.unity3d.com/Manual/SRPBatcher.html), [MaterialPropertyBlock](https://docs.unity3d.com/ScriptReference/MaterialPropertyBlock.html).

## 8. C# chẩn đoán quan hệ Mesh–Material–Texture–Shader

Khi prefab hiển thị sai, hãy lấy **dữ kiện đầu vào của Renderer** trước khi đổi shader hoặc import lại texture.

Tạo `MeshMaterialAudit.cs`, gắn vào object cần kiểm tra, hoặc một object có field tham chiếu tới renderer:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class MeshMaterialAudit : MonoBehaviour
{
    [SerializeField] private Renderer inspectedRenderer;

    private static readonly int BaseMapId =
        Shader.PropertyToID("_BaseMap");

    private static readonly int MainTexId =
        Shader.PropertyToID("_MainTex");

    [ContextMenu("Audit Mesh and Materials")]
    public void Audit()
    {
        Renderer rendererToCheck = inspectedRenderer != null
            ? inspectedRenderer : GetComponent<Renderer>();

        if (rendererToCheck == null)
        {
            Debug.LogWarning("Không có Renderer để kiểm tra.", this);
            return;
        }

        Mesh mesh = null;
        MeshFilter filter =
            rendererToCheck.GetComponent<MeshFilter>();

        if (filter != null)
            mesh = filter.sharedMesh;

        if (rendererToCheck is SkinnedMeshRenderer skinned)
            mesh = skinned.sharedMesh;

        if (mesh == null)
        {
            Debug.LogWarning(
                "Không tìm thấy MeshFilter.sharedMesh hoặc " +
                "SkinnedMeshRenderer.sharedMesh. SpriteRenderer " +
                "và renderer khác cần đường kiểm tra riêng.",
                rendererToCheck);
            return;
        }

        bool hasUV0 = mesh.HasVertexAttribute(
            VertexAttribute.TexCoord0);

        Debug.Log(
            $"Object={rendererToCheck.name}, Mesh={mesh.name}, " +
            $"Vertices={mesh.vertexCount}, " +
            $"Submeshes={mesh.subMeshCount}, UV0={hasUV0}",
            rendererToCheck);

        // Getter trả bản sao MẢNG, nhưng các Material bên trong
        // vẫn là tham chiếu tới asset/instance dùng chung.
        Material[] materials = rendererToCheck.sharedMaterials;

        if (materials.Length != mesh.subMeshCount)
            Debug.LogWarning(
                $"Có {mesh.subMeshCount} submesh nhưng " +
                $"{materials.Length} material slot. " +
                "Kiểm tra vẽ chồng/thiếu slot.",
                rendererToCheck);

        for (int i = 0; i < materials.Length; i++)
        {
            Material mat = materials[i];

            if (mat == null)
            {
                Debug.LogWarning(
                    $"Slot {i} chưa gán Material.",
                    rendererToCheck);
                continue;
            }

            string shaderName = mat.shader != null
                ? mat.shader.name : "(không có shader)";
            bool shaderSupported =
                mat.shader != null && mat.shader.isSupported;

            int mapId = mat.HasProperty(BaseMapId)
                ? BaseMapId
                : mat.HasProperty(MainTexId) ? MainTexId : -1;

            Texture baseMap = mapId >= 0
                ? mat.GetTexture(mapId) : null;

            string textureInfo = baseMap == null
                ? "(không có Base Map theo key thông dụng)"
                : $"{baseMap.name} {baseMap.width}x{baseMap.height}";

            Debug.Log(
                $"Slot {i}: Material={mat.name}, " +
                $"Shader={shaderName}, Supported={shaderSupported}, " +
                $"BaseTexture={textureInfo}",
                rendererToCheck);
        }
    }
}
~~~

**Phạm vi và cách đọc kết quả:**

1. Gắn script, gán `inspectedRenderer` (hoặc đặt cùng object), rồi chọn **Audit Mesh and Materials** trong menu component ở Inspector.
2. Log cho biết mesh có bao nhiêu vertex/submesh, có UV0 không, số material slots, shader nào và một Base Texture từ tên property thông dụng.
3. `Shader.isSupported == false` là tín hiệu cần kiểm tra compatibility/platform, nhưng `true` **không bảo đảm** shader có mọi pass yêu cầu hoặc không lỗi logic.
4. `BaseMapId/MainTexId` chỉ hỗ trợ một số shader thông dụng. Với Shader Graph/custom/HDRP dùng tên property khác, **không tìm thấy map không có nghĩa material không có texture**; hãy mở Shader Graph/Material Inspector xem Reference chính xác.
5. Script chỉ đọc `sharedMesh/sharedMaterials`; **không gọi `Renderer.material`**, không chỉnh asset và không đọc mảng UV đầy đủ. Đừng gọi `Audit()` mỗi frame để profiler không bị nhiễu.
6. Nếu game dùng SpriteRenderer hoặc Terrain, xây đường audit riêng vì mô hình dữ liệu không hoàn toàn giống `MeshFilter + MeshRenderer`.

## 9. Phân tích lỗi theo từng lớp thay vì thay mọi thứ

| Hiện tượng | Kiểm tra đầu tiên | Lớp dữ liệu có khả năng liên quan |
| --- | --- | --- |
| Mesh không hiện nhưng GameObject tồn tại | Renderer enabled, camera culling, mesh reference, scale. | Renderer/Camera/Mesh, chưa chắc Material. |
| Vật thể màu **hồng/magenta** | Shader có tương thích Built-in/URP/HDRP và phiên bản platform không? | Shader/pipeline/pass. |
| Texture bị kéo giãn trên một mặt | Kiểm tra UV0/unwrap, aspect ratio, tiling/offset, import. | Mesh UV và material sampling. |
| Mọi NPC đổi sang đỏ khi một NPC bị thương | Có sửa `sharedMaterial.SetColor` hoặc asset dùng chung không? | Material sharing/runtime ownership. |
| Normal map không tạo hiệu ứng | Import Type Normal map, shader Lit, normal property/tangent/ánh sáng. | Texture import + Shader + Mesh tangents. |
| Một phần model có màu sai | Kiểm submesh indices và Material slots. | Mesh submeshes / Renderer.sharedMaterials. |
| Material Lit nhìn đen hoặc lạ | Nguồn sáng, reflection/environment, normals, shader, màu/tone mapping. | Shader/lighting/settings, không nhất thiết texture lỗi. |
| Texture ô caro chỉ hiện một góc | Mesh UV0 hoặc shader không áp dụng tiling/offset. | UV và shader graph/passthrough UV. |
| Transparent không trong suốt | Surface Type Opaque, alpha channel hoặc blending/pass. | Material/Shader/render queue. |
| Kính/vạt tóc giao nhau vẽ sai thứ tự | Alpha blending, depth write, sorting theo renderer. | Material transparency/rendering, không phải collider. |
| GPU memory tăng cao | Texture resolution, format, mipmaps, compression, số bản sao. | Texture import và asset lifetime. |
| Draw calls tăng dù chỉ một prefab | Nhiều submeshes/material slots/shader passes/shadows. | Mesh/Renderer/Shader/pipeline. |

### Quy trình 5 phút khi thấy material bị lỗi

1. **Xác định pipeline** active và shader trong Material Inspector.
2. **Kiểm Renderer và Mesh:** object có geometry, UV/tangent, số slot đúng không?
3. **Kiểm texture:** asset đúng, import type, sRGB, alpha, platform override, normal map.
4. **Kiểm property:** shader có đúng tên property/port không, texture có gán vào đúng vị trí không, tiling/offset có được sử dụng không?
5. **Xác nhận bằng Frame Debugger** nếu vẫn chưa rõ: vật thể có được vẽ, shader/pass gì, texture/buffer nào, có bị che hoặc blending sai không?

Không tự coi mọi vật thể hồng đều do thiếu texture. Một object được vẽ magenta với shader không tương thích khác với object hoàn toàn không được vẽ do Camera Culling Mask.

## 10. Hiệu năng: liên kết giữa số asset và công việc GPU

Một nhân vật có thể có **1 mesh + 3 submeshes + 3 materials + nhiều texture**. Chi phí vẽ phụ thuộc cả topology, pass, lights, screen coverage và material/shader complexity, không chỉ số asset được tải.

| Lựa chọn | Lợi ích tiềm năng | Đổi lại |
| --- | --- | --- |
| Gộp phần cùng shader/material vào ít submesh hơn | Giảm material changes/draw trong điều kiện phù hợp. | Khó thay riêng một phần; phải quản lý atlas/UV. |
| Dùng texture atlas | Nhiều phần hình ảnh dùng chung texture/material. | Cần unwrap/packing và tránh bleeding ở mipmaps. |
| Giảm texture size, dùng compression theo platform | Giảm memory/bandwidth/size build. | Có thể giảm chi tiết hoặc xuất hiện artifact. |
| Dùng mipmaps với texture môi trường | Giảm aliasing khi vật thể ở xa. | Thêm bộ nhớ mip chain. |
| Dùng Lit thay Unlit khi cần ánh sáng | Chất lượng vật liệu phản ứng môi trường. | Shader có thể tốn hơn; phụ thuộc pipeline. |
| Dùng Material variants có kiểm soát | Dễ tạo skin/tình trạng damaged mà không duplicate Mesh. | Quá nhiều variants/keywords có thể tăng quản lý và shader variants. |
| MaterialPropertyBlock/instancing | Tùy pipeline có thể giảm quản lý material per object. | Trên URP/HDRP MPB loại renderer khỏi SRP Batcher; cần đo. |

**Không chỉ đếm draw calls.** Một shader phức tạp trên vật thể chiếm gần hết màn hình có thể tốn GPU hơn nhiều draw nhỏ. Với đồ họa thực tế, dùng:

- **Frame Debugger:** xem submesh/material/pass nào phát draw.
- **Unity Profiler:** đo CPU Render Thread và GPU/frame time (khi có hỗ trợ).
- **Memory Profiler:** xem texture/bundle/material/mesh đang chiếm bộ nhớ.
- **Device build:** đo cùng resolution, quality level, Render Scale và Graphics API thực tế.

Mục tiêu **60 FPS** có ngân sách khung hình lý tưởng khoảng `16,67 ms`, nhưng nó bao gồm cả CPU, GPU và các phần hệ thống khác; không có định mức chung bao nhiêu ms chỉ dành cho Mesh/Material.

---

## 11. Bài thực hành: một mesh, ba material và hai shader

### Dữ kiện

Tạo scene `SCN_MeshMaterialLab` trong Unity 6 với URP (nếu project đang dùng Built-in/HDRP, thay bằng shader tương đương của pipeline đó). Scene có camera, Directional Light, mặt nền và ba GameObject dùng **cùng một Cube Mesh**.

**Tài nguyên:**

| Asset/đối tượng | Vai trò |
| --- | --- |
| `MSH_StoneCube` | Mesh dùng chung, có UV0, normal; có thể dùng built-in cube Mesh cho bài thử. |
| `TEX_Stone_Albedo` | Texture ô caro hoặc đá có màu. |
| `TEX_Stone_Normal` | Normal map có hoa văn gồ ghề, import đúng loại. |
| `MAT_Stone_Dry` | URP/Lit, cùng albedo, Smoothness = `0,20`. |
| `MAT_Stone_Wet` | URP/Lit, cùng albedo, Smoothness = `0,80`. |
| `MAT_Stone_Unlit` | URP/Unlit, dùng cùng albedo. |
| `Cube_A` | Dùng MAT_Stone_Dry. |
| `Cube_B` | Dùng MAT_Stone_Wet. |
| `Cube_C` | Dùng MAT_Stone_Unlit. |

Đặt ba Cube ở cùng khoảng cách Camera, cùng kích thước. Bật/tắt Directional Light để quan sát thay đổi. **Chưa có số đo draw calls, GPU memory hoặc FPS**: các số đó phải đo trên project thực.

### Yêu cầu

1. Vẽ sơ đồ liên kết **Mesh → MeshRenderer → Material → Shader/Texture** của Cube_A.
2. Dùng **một Mesh asset** cho cả ba Cube; thay material và giải thích vì sao hình dạng không đổi.
3. Gán albedo, đổi Base Color và thử Tiling `(1,1)`, `(2,2)`. Kiểm tra Wrap Mode của texture và UV0 của mesh.
4. Đặt Normal Map đúng Import Type và gán vào Lit material; so sánh bề mặt có/không normal khi chiếu sáng.
5. So sánh Dry (`Smoothness=0,20`) và Wet (`Smoothness=0,80`). Ghi thay đổi highlight/reflection khi quay Light/Camera.
6. So sánh Lit và Unlit khi tắt Directional Light; giải thích vì sao Unlit vẫn hiển thị màu.
7. Tạo Shader Graph dạng Unlit dùng `UV → Sample Texture 2D → Tint → Base Color`, kiểm tra property Reference đúng tên và Tiling And Offset hoạt động.
8. Gắn `MeshMaterialAudit` và chạy audit. Kiểm tra submesh count, số material slots, UV0 và shader/texture được phát hiện.
9. Thêm một bản mesh có **hai submesh** (tạo qua DCC hoặc mesh mẫu). Gán hai material slots, quan sát phần mesh nhận material nào; thử thêm slot dư rồi kiểm tra draw bằng Frame Debugger.
10. Thêm script `MaterialVariantSwitcher` cho một Cube, đổi từ Dry sang Wet khi Play. Kiểm tra hai Cube còn lại không bị thay, và khi disable script vật liệu ban đầu được trả lại.
11. So sánh hai hướng đổi màu: sửa `sharedMaterial` (chỉ thử trong bản sao scene/asset không quan trọng) và thay reference material slot; giải thích rủi ro của bản dùng chung. **Không lưu thay đổi ngoài ý muốn vào material asset**.
12. Dùng Frame Debugger/Profiler/Memory Profiler thử hai cấu hình: A dùng một vật liệu; B có nhiều material slots và texture lớn. Ghi draw count, GPU memory, frame time và hình ảnh trên build thiết bị đích nếu có.

### Tự đối chiếu

- Mesh xác định geometry, UV và submesh; Material chứa shader/properties, Texture chứa dữ liệu; Shader sử dụng dữ liệu để tạo màu.
- Tiling/offset không thay hình học; nó chỉ thay tọa độ sampling nếu shader có kết nối.
- Normal Map tác động shading, **không tạo thêm tam giác hoặc thay silhouette**.
- SharedMaterial là asset/reference dùng chung; sửa trực tiếp property có thể ảnh hưởng các renderer khác.
- Khi cùng Mesh nhưng Material khác, hình dạng không đổi; shader Lit/Unlit phản ứng ánh sáng khác nhau.
- Submesh/material slots và shader passes có thể tăng số lượt vẽ; không mặc định 1 Cube = 1 draw.
- Không lấy số đo Editor làm bằng chứng cuối cho device; phải ghi điều kiện test và dữ liệu đo thật.

## 12. Checklist khi đưa vật liệu vào prefab/scene

- [ ] Renderer/SkinnedMeshRenderer đang dùng đúng Mesh, đúng số material slots.
- [ ] Mesh có normals/UV/tangents phù hợp; texture không bị kéo giãn hoặc unwrap sai.
- [ ] Material dùng shader tương thích **render pipeline hiện hành**.
- [ ] Base Map, Normal Map, masks và các property đúng **tên/reference** mà shader yêu cầu.
- [ ] Import settings phân biệt color textures sRGB với data textures/normal maps, có platform overrides phù hợp.
- [ ] Tiling/Offset, Wrap Mode, Filter Mode và mipmaps cho kết quả mong đợi.
- [ ] Opaque/Transparent/Alpha Clip được chọn đúng, không dùng alpha một cách mơ hồ.
- [ ] Runtime không sửa nhầm Material asset dùng chung hoặc tạo clone mỗi frame.
- [ ] Có chính sách ownership và cleanup cho Material instance hoặc PropertyBlock được dùng.
- [ ] Frame Debugger và Profiler xác nhận draw/pass và chi phí thật.
- [ ] Prefab vẫn đúng sau khi Instantiate, load scene/asset và đổi chất lượng trên thiết bị đích.

## 13. Kết luận và tài liệu tham khảo

Để hiểu một bề mặt trong Unity, hãy đọc dữ liệu theo **thứ tự liên kết**:

1. **Mesh**: có đỉnh, tam giác, normal và UV gì? Có bao nhiêu submesh?
2. **Renderer**: Mesh đó được vẽ bằng material slot nào?
3. **Material**: đang chọn shader nào, texture và giá trị gì?
4. **Shader**: dùng UV nào để sample texture, kết hợp ánh sáng và các property ra sao?
5. **Pipeline/Camera**: pass có chạy và ảnh cuối có được đưa tới màn hình không?

Tách đúng trách nhiệm sẽ giúp bạn giải quyết lỗi **không hiện geometry**, **sai UV**, **texture import**, **shader không tương thích**, **material bị đổi hàng loạt** và **chi phí rendering cao** mà không phải sửa ngẫu nhiên tất cả các thành phần.

**Tài liệu tham khảo chính thức:**

1. Unity, [Mesh](https://docs.unity3d.com/ScriptReference/Mesh.html) và [Mesh.subMeshCount](https://docs.unity3d.com/ScriptReference/Mesh-subMeshCount.html): dữ liệu đỉnh và submesh.
2. Unity, [Mesh.uv](https://docs.unity3d.com/ScriptReference/Mesh-uv.html): UV0, phạm vi tọa độ và chi phí truy cập mảng.
3. Unity, [Mesh Renderer](https://docs.unity3d.com/Manual/class-MeshRenderer.html): material slots và quan hệ với submeshes.
4. Unity, [Materials and Shaders](https://docs.unity3d.com/Manual/MaterialsAndShaders.html): vai trò shader/material.
5. Unity, [Texture Import Settings](https://docs.unity3d.com/Manual/class-TextureImporter.html): texture type, compression, mipmaps và platform overrides.
6. Unity, [TextureImporterSettings.sRGBTexture](https://docs.unity3d.com/6000.0/ScriptReference/TextureImporterSettings-sRGBTexture.html): phân biệt color và data textures trong Linear space.
7. Unity, [Draw a texture in a shader in URP](https://docs.unity.cn/Manual/urp/writing-shaders-urp-unlit-texture.html): mối liên hệ UV, `_BaseMap`, tiling/offset và sample.
8. Unity, [URP Lit Shader](https://docs.unity.cn/Packages/com.unity.render-pipelines.universal%4014.0/manual/lit-shader.html): các property PBR và bề mặt Lit.
9. Unity, [Renderer.material](https://docs.unity3d.com/ScriptReference/Renderer-material.html) và [Renderer.sharedMaterials](https://docs.unity3d.com/ScriptReference/Renderer-sharedMaterials.html): clone vs shared Material.
10. Unity, [MaterialPropertyBlock](https://docs.unity3d.com/ScriptReference/MaterialPropertyBlock.html) và [SRP Batcher](https://docs.unity3d.com/Manual/SRPBatcher.html): per-object overrides và batching.
11. Unity, [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html) và [Profiler](https://docs.unity3d.com/Manual/Profiler.html): truy vết draw và chi phí CPU/GPU.

> Bài dùng **Unity 6/URP** để minh họa các tên property và Shader Graph; Built-in, HDRP và shader custom có thể có tên/packing/feature khác. Cần kiểm tra phiên bản Editor, compile mã và quan sát kết quả trong scene/build trước khi chốt asset. Vòng kiểm định nội dung chuyên môn sâu thuộc STEP 6.
