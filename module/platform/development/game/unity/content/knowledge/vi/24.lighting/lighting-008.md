# Chẩn đoán light leak, đường nối và sai khác vật liệu trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết hành vi với C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ở bước hoàn thiện hình ảnh, cùng một căn phòng có thể xuất hiện **vệt sáng xuyên tường**, **đường nối giữa hai mảnh sàn** hoặc **hai vật liệu cùng màu nhưng hiển thị khác nhau**. Các hiện tượng đó nhìn tương tự trong Game view nhưng có nguyên nhân và cách sửa hoàn toàn khác nhau.

Bài thuộc chương **Ánh sáng**, tập trung vào **chẩn đoán trước khi tinh chỉnh**. Sau bài học, bạn có thể:

1. Phân biệt lỗi **realtime shadow**, **baked global illumination (GI)/lightmap**, **Light Probe/Reflection Probe**, **hình học/UV** và **shader/material**.
2. Dựng scene tái hiện lỗi có kiểm soát, so sánh trước–sau bằng cùng camera, exposure và quality level.
3. Kiểm tra tường mỏng, normal, culling, shadow bias, shadow distance, cascade và độ phân giải bóng.
4. Xử lý rò sáng baked do hình học, lightmap texel, UV charts, padding và dữ liệu GI không liên tục.
5. Nhận biết sự khác nhau giữa **lightmap seam**, **UV0 texture seam**, **normal/tangent seam** và đường nối giữa hai Renderer.
6. Tách sai khác Base Color/sRGB, roughness–smoothness, emission, shader, reflection và light-probe sampling.
7. Dùng một script C# **chỉ đọc cấu hình runtime**, kết hợp các công cụ Editor/Profiler, để lập báo cáo điều tra.
8. Thiết kế ma trận kiểm thử và đánh giá cả tính đúng hình ảnh lẫn CPU/GPU, bộ nhớ trên thiết bị đích.

## 1. Gọi đúng tên hiện tượng trước khi tìm nguyên nhân

**Light leak** là ánh sáng xuất hiện tại vùng đáng lẽ bị hình học hoặc hệ chiếu sáng che chắn. **Seam** là ranh giới nhìn thấy giữa các bề mặt, UV island, lightmap chart hoặc phần mesh. **Material mismatch** là hai bề mặt dự định trông giống nhau nhưng phản xạ, màu hoặc độ sáng khác nhau.

| Hiện tượng | Dấu hiệu thường gặp | Nhóm nguyên nhân cần kiểm tra đầu tiên |
| --- | --- | --- |
| Một dải sáng lọt qua tường khi đèn chuyển động | Xuất hiện trong bóng realtime, thay đổi theo vị trí đèn/camera | **Shadow map**, caster, bias, hình học |
| Vùng sáng xuyên tường vẫn tồn tại khi đèn không đổi | Chỉ thấy sau bake hoặc trên vật static | **Baked GI/lightmap**, tường mỏng, độ phân giải, dữ liệu bake |
| Vệt sáng tại mép tiếp xúc sàn–tường | Khe hình học nhỏ, shadow bias hoặc GI sampling | Kiểm tra **geometry** trước, rồi shadow/bake |
| Hai mảnh sàn liền kề có đường tối/sáng cố định | Trùng đường ghép mesh hoặc UV chart | UV lightmap, texel density, filtering, normal |
| Dải khác biệt thấy rõ khi quay camera | Phụ thuộc góc nhìn/phản xạ | Normal/tangent, smoothness, reflection probe |
| Một nhân vật động sáng bất thường trong phòng tối | Light Probe nội suy từ vùng sáng bên cạnh | Probe placement, volume/boundary, cách lấy mẫu |
| Hai material có cùng Base Color nhưng khác độ bóng | Texture mask khác, shader keyword hoặc reflection | Material/shader/normal/color space |

**Không kết luận từ một ảnh tĩnh.** Hãy kiểm tra lỗi có thay đổi khi **di chuyển nguồn sáng**, **xoay camera**, **tắt realtime shadows**, **xem lightmap** hoặc **đổi shader sang material đơn giản**. Tính chất biến đổi của lỗi thường chỉ ra giai đoạn gây ra nó.

```mermaid
flowchart TD
    A["Thấy vệt sáng hoặc đường nối"] --> B{"Tắt lighting/postprocess có còn?"}
    B -->|"Còn"| C["Kiểm tra mesh, UV0, material, alpha và geometry"]
    B -->|"Không"| D{"Chỉ xảy ra sau bake?"}
    D -->|"Có"| E["Kiểm tra lightmap UV, GI, texel, padding và probes"]
    D -->|"Không"| F{"Thay đổi khi dịch light/camera?"}
    F -->|"Theo light"| G["Realtime shadow, bias, caster, cascades"]
    F -->|"Theo camera"| H["Normal/tangent, reflection, screen-space effects"]
    F -->|"Không rõ"| I["Đối chiếu material, probe, volume, pipeline"]
```

Sơ đồ là **phương pháp khoanh vùng**, không thay thế kiểm tra cụ thể. Ví dụ lỗi shadow map cũng có thể phụ thuộc camera vì shadow cascades và screen-space shadows, còn lỗi GI có thể xuất hiện cùng shadow realtime khi đèn ở chế độ Mixed.

## 2. Tạo scene chẩn đoán có thể tái hiện

Tạo scene **LightingSeamLab** với kết cấu tối thiểu:

```text
LightingSeamLab
├── Room_Dark
│   ├── Floor_A            [MeshRenderer + Collider]
│   └── Floor_B            [MeshRenderer + Collider, ghép sát Floor_A]
├── Room_Bright
│   └── TestLight          [Point Light hoặc Spot Light]
├── PartitionWall          [MeshRenderer + Collider]
├── CornerTrim             [Chi tiết che mép để kiểm chứng khe hình học]
├── StaticSphere           [Material kiểm thử, nhận lightmap nếu cần]
├── DynamicSphere          [Nhận Light Probes nếu cấu hình]
├── ReflectionProbe_Test   [Tùy pipeline]
├── Main Camera
└── LightingArtifactAudit  [Script chỉ đọc, xem mục 10]
```

**Giả định về đơn vị:** 1 Unity world unit ≈ 1 mét trong bài; hai phòng có kích thước khoảng **4 × 4 × 3 m** và bị ngăn bởi một bức tường. Tường dày ban đầu **0,05 m** (để dễ lộ lỗi), sau đó thử **0,25 m**. Đây là thông số thí nghiệm, không phải độ dày bắt buộc cho mọi game.

### Bốn biến phải cố định khi so sánh

1. **Camera:** cùng world position, FOV/orthographic size, near/far clip và ảnh chụp.
2. **Ánh sáng:** cùng loại đèn, cường độ, range, màu, hướng và số nguồn đèn active.
3. **Color workflow:** cùng Gamma/Linear, HDR, tonemapping và đặc biệt **exposure cố định**; auto exposure có thể khiến hai ảnh trông khác dù lightmap không đổi.
4. **Build configuration:** cùng Built-in/URP/HDRP, quality level, shadow settings và platform.

Tách các biến chỉ khi muốn kiểm tra **một giả thuyết**. Ví dụ: “Light leak do normal bias cao” → thay duy nhất normal bias, giữ vật liệu và geometry, chụp lại hai ảnh với cùng góc.

### Bộ ảnh/bằng chứng cần lưu

Ghi một bảng cho từng phát hiện: **mã lỗi, vị trí/camera, renderer, đèn liên quan, chế độ realtime/baked, tham số thay đổi, ảnh trước–sau, kết luận**. Dùng Scene view với gizmo cho hình học/bounds/Light Probe, Game view để xem kết quả người chơi thực sự nhận được.

## 3. Trước tiên loại trừ khe hở và lỗi hình học

Ánh sáng lọt qua **một khe hình học có thật** không phải artifact của shadow map. Khi hai mảnh tường trông sát nhau nhưng tọa độ không khép kín, shadow/GI có thể phản ánh đúng cấu trúc đang mở.

Kiểm tra theo thứ tự:

- **World Transform:** hai mesh có lệch vài milimét, parent scale khác hoặc rotation chưa đồng nhất không?
- **Mặt và hướng normal:** tường có thật sự có bề mặt phía trong và phía ngoài, hay chỉ là một mặt phẳng không có độ dày?
- **Winding/culling:** mặt tường có bị backface culling không? Shader two-sided không đồng nghĩa mọi phương pháp shadow/GI sẽ xem nó là vật thể kín.
- **Collider:** Renderer có thể kín nhưng Collider hở, hoặc ngược lại. **Physics collider không tự quyết định hình học ánh sáng** trong mọi render path.
- **Quyền sở hữu geometry:** một cửa đang mở hoặc prefab variant chưa đặt đúng có thể tạo khe thực, không liên quan chất lượng shadow.

### Cách thử nhanh

Thay tường mỏng bằng **Cube có độ dày rõ ràng** và đặt chồng kín các mép nối. Nếu leak biến mất mà không đổi setting shadow/bake, ưu tiên **sửa geometry** thay vì nâng chất lượng bóng trên toàn dự án.

Đối với game có modular level, quy định kích thước grid/snap, pivot và đơn vị đo. Dùng **trim/overlap hợp lý** để tránh khe ở mép nhưng vẫn giữ UV/normal nhất quán. Việc chồng mesh quá nhiều có thể gây z-fighting hoặc overdraw, nên không lạm dụng để che mọi lỗi.

## 4. Light leak trong bóng thời gian thực

Realtime shadow thường dựa trên shadow maps hoặc các kỹ thuật liên quan. Lỗi có thể xuất hiện khi **bóng không được ghi**, **độ chính xác độ sâu kém** hoặc **thuật toán đẩy vị trí kiểm tra bóng quá xa khỏi bề mặt**.

| Nhóm nguyên nhân | Biểu hiện | Cách khoanh vùng |
| --- | --- | --- |
| **Caster không tạo bóng** | Đèn soi xuyên vật thể như không có tường | Kiểm tra Light Shadows, Renderer Cast Shadows, layer/light link |
| **Receiver không nhận bóng** | Sàn/tường được chiếu sáng nhưng thiếu vùng tối | Kiểm tra Receive Shadows, shader, renderer/pipeline |
| **Shadow distance quá ngắn** | Bóng mất sau một khoảng cách theo camera | Kiểm tra shadow distance ở Quality/Pipeline Asset |
| **Shadow bias/normal bias cao** | Bóng bị tách khỏi vật, sáng lọt mép/khe | Giảm bias có kiểm soát, so acne với peter-panning |
| **Độ phân giải shadow map thấp** | Cạnh bóng bậc thang, sai lệch quanh vật mỏng | Thử tăng shadow resolution hoặc tối ưu vùng bao phủ |
| **Cascade/split không phù hợp** | Lỗi đổi theo khoảng cách camera, xuất hiện gần đường phân vùng | Kiểm tra cascade count/splits/blending tùy pipeline |
| **Point/Spot range/shape** | Bóng hoặc vùng chiếu thay đổi đột ngột | Kiểm tra vị trí đèn, range, angle và near-plane |
| **Transparent/alpha-clipped object** | Lá, rèm, kính không tạo bóng đúng như hình hiển thị | Kiểm tra shadow caster pass, alpha clipping và cấu hình vật liệu |

**Caster** là đối tượng tạo bóng; **receiver** là đối tượng nhận bóng. Một renderer có thể nhìn thấy nhưng không ghi shadow phù hợp nếu shader/pass, layer hoặc casting mode không đúng.

### Shadow bias: tránh một lỗi nhưng có thể tạo lỗi khác

Shadow bias giúp giảm **shadow acne** (các vệt tối do precision/self-shadowing). Nhưng bias quá lớn có thể làm bóng bị đẩy khỏi bề mặt (**peter-panning**) và tạo vùng sáng gần tiếp xúc. Với tường mỏng, sai lệch đủ lớn có thể khiến phép thử bóng như xuyên qua vật cản.

Thử nghiệm:

1. Giữ đèn, camera và geometry cố định.
2. Đặt bias ở mức hiện tại, chụp vùng tường–sàn.
3. Giảm **Bias** từng bước; quan sát leak và acne.
4. Thử **Normal Bias** riêng, vì nó thường ảnh hưởng khác ở mép và góc nghiêng.
5. Nếu leak giảm nhưng acne tăng, đừng chỉ kéo bias về 0: tăng độ kín/độ dày geometry, phân bố shadow resolution và kỹ thuật phù hợp.

**Không có một bộ Bias/Normal Bias tối ưu cho mọi scene.** Đèn directional, spot, point và từng render pipeline có cách triển khai và thang tham số khác nhau.

### Shadow distance và cascade

Với directional light, vùng shadow thường được phân chia theo khoảng cách tới camera. Nếu shadow distance thấp hoặc số cascade/phân bố split không phù hợp, một vùng có thể **không còn bóng realtime** dù hình học vẫn được render.

Ví dụ người chơi đứng cách camera 15 m, còn shadow distance được cấu hình 12 m: không nên kết luận “tường bị hở” trước khi kiểm tra vùng bóng được phép render. Cascades giúp phân bổ độ chính xác theo khoảng cách nhưng cũng cần điều chỉnh và có giới hạn trên từng pipeline/platform.

### Đừng trông chờ Contact Shadows chữa mọi loại leak

Screen-space contact shadow hoặc hiệu ứng ambient occlusion có thể làm tiếp xúc sát sàn trông tốt hơn, nhưng thường chỉ bổ sung chi tiết trong **phạm vi màn hình và dữ liệu độ sâu nhìn thấy**. Chúng không thay thế shadow caster, hình học kín hoặc baked GI đúng. Một vật ngoài màn hình vẫn có thể phải tạo bóng/occlusion qua cơ chế khác.

## 5. Light leak trong baked GI và lightmap

**Baked GI** tích lũy thông tin chiếu sáng trên geometry và có thể ghi vào **lightmaps** hoặc các hệ dữ liệu gián tiếp khác. Rò sáng baked thường có đặc điểm: **giữ nguyên khi camera di chuyển** và xuất hiện ổn định trên mặt static, nhưng chỉ thay đổi khi bake lại hoặc thay cấu hình runtime có liên quan.

### Nguyên nhân phổ biến

1. **Tường không kín hoặc quá mỏng:** nguồn GI có thể không biểu diễn đúng vật chắn, nhất là với mặt một chiều, khe nhỏ hoặc sample footprint lớn.
2. **Không được đưa vào bake:** mesh không được cấu hình **Contribute GI** hoặc không được renderer/baking system xem là occluder theo cách dự định.
3. **Lightmap resolution/texel density thấp:** chi tiết sát mép vách bị đại diện bởi quá ít texel, ánh sáng bị nội suy qua vùng khác.
4. **UV charts quá gần nhau:** filtering và mipmaps có thể kéo dữ liệu sáng từ chart này sang chart khác nếu padding không đủ.
5. **Noise/denoising:** số sample thấp hoặc bộ lọc làm mượt có thể tạo đốm, đường mờ hay lan sáng không đúng tại biên.
6. **Mixed Lighting hoặc shadowmask:** phần baked và realtime có thể khác quyền điều khiển bóng/occlusion, làm kết quả khó đọc nếu chưa biết mode.

### Điều tra theo thứ tự có chi phí thấp

- Xác nhận tường thật sự có độ dày, không hở; kiểm tra bên trong và bên ngoài.
- Kiểm tra Renderer/scene có tham gia **GI baking** và khu vực bề mặt cần nhận ánh sáng dùng **Receive GI = Lightmaps** hay Light Probes theo thiết kế; tên setting thay đổi theo Unity version.
- Mở **Lighting** và các chế độ **lightmap visualization** có sẵn để xem đâu là direct/indirect/shadowmask. Cách hiển thị phụ thuộc render pipeline và workflow.
- Xem **UV1** lightmap (Unity Mesh API thường là `mesh.uv2`) và charts trong atlas.
- Chỉ sau đó thử nâng **Lightmap Resolution (texel/unit)**, samples hoặc thay denoiser. Thực hiện mỗi lần một biến và bake lại.

**Không dùng tăng GI samples làm “sửa khe tường”.** Nếu vật chắn có lỗ thật, noise giảm vẫn không làm nó trở thành geometry kín. Ngược lại, một bake quá nhiễu có thể làm ranh giới sáng/tối không ổn định dù mesh hoàn toàn kín.

### Ví dụ texel và tường mỏng

Giả sử giả định ánh sáng baked cho bề mặt sàn ở **10 texel/m**:

- Một đoạn sàn dài 2 m có độ phân giải danh nghĩa khoảng **20 texel** theo một chiều (trước UV scale/atlas packing).
- Một khe hoặc dải tiếp xúc rộng **0,05 m** chỉ tương đương **0,5 texel** ở tỷ lệ đó.

Đó là trực giác về **khả năng phân giải một chi tiết nhỏ**, không phải công thức để khẳng định chắc chắn “bake xuyên tường”: độ dày vật chắn trong không gian 3D, cách lấy mẫu ánh sáng và phân bố UV/lightmap thật còn ảnh hưởng. Nếu tăng lên **20 texel/m**, dải 0,05 m tương đương khoảng **1 texel** — vẫn chưa bảo đảm hết leak. **Sửa khe/độ kín và bố trí charts hợp lý** thường quan trọng hơn việc nhân đôi độ phân giải trên toàn scene.

## 6. Đường nối lightmap: UV charts, padding và texel density

Hãy tưởng tượng `Floor_A` và `Floor_B` là hai mesh đặt sát nhau, cùng material và cùng nhận ánh sáng baked. Trong Game view có một đường tối ở ranh giới dù trong Scene view không thấy khe hở.

### Phân biệt UV0 và lightmap UV

| Dữ liệu | Vai trò thông thường | Lỗi có thể gây ra |
| --- | --- | --- |
| **UV0** — `mesh.uv` | Texture Base Color, Normal, Detail | Texture seam, tiling khác nhau |
| **UV1** — `mesh.uv2` | Lightmap UV do DCC/importer/bake pipeline sử dụng | Lightmap seam, chart overlap, bleed |
| **Vertex normal/tangent** | Shading và normal mapping | Đường sáng/tối đổi theo góc nhìn |
| **Lightmap index/scale-offset** | Xác định atlas và vùng lightmap của Renderer | Renderer lấy sai vùng hoặc nhận dữ liệu không cùng cách bake |

Hai mảnh sàn có thể dùng UV0 liên tục nhưng UV1 nằm ở **hai vùng khác nhau của một atlas** hoặc trong **hai lightmap khác nhau**. Các bề mặt liền kề được bake, denoise và sample không hoàn toàn đồng nhất nên vẫn có thể xuất hiện seam.

### Những điểm cần kiểm tra

1. **UV1 có hợp lệ không?** Các chart nên hạn chế overlap ngoài ý muốn, được mở đúng tỉ lệ và có khoảng cách đủ.
2. **Padding/Pack Margin có đủ không?** Khi mipmap/filtering lấy mẫu gần biên một chart, nếu atlas chứa chart khác quá sát, ánh sáng có thể bị trộn ngoài ý muốn.
3. **Texel density tương đương chưa?** Hai renderer có `Scale in Lightmap` khác nhau có thể tạo độ sắc và số mẫu khác nhau ngay ở mép.
4. **Normals tại đường nối có thống nhất không?** Normal khác gây shading seam dù lightmap tốt.
5. **Tường/sàn có bị chia thành nhiều object không?** Mỗi renderer có chart và dữ liệu riêng; một số kỹ thuật stitching chỉ có hiệu lực trong điều kiện nhất định.

### Stitch Seams và giới hạn

Một số phiên bản/bộ lightmapper của Unity có tùy chọn **Stitch Seams** cho renderer hoặc lightmap workflow. Khi được hỗ trợ, nó có thể cải thiện đường nối giữa các chart thuộc **cùng một mesh**, nhưng **không được mặc định** giải quyết đường nối giữa **hai MeshRenderer độc lập** hoặc các chart không thỏa điều kiện. Kiểm tra hỗ trợ trên phiên bản Unity/project đang dùng và xác nhận bằng bake A/B.

Đối với sàn modular, có thể cân nhắc mesh ghép phù hợp với hệ bake, thiết kế UV1/lightmap density nhất quán, trim ở ranh giới hoặc chọn workflow ánh sáng tương thích. **Không gộp toàn bộ level thành một mesh khổng lồ chỉ để xóa seam**, vì có thể mất culling, tăng chi phí authoring và làm quá trình baking khó quản lý.

### Vì sao cần chú ý mips và atlas padding?

Nếu chart có khoảng đệm 4 texel ở level gốc, sau khi xuống mip kích thước bằng **1/4 cạnh**, phần đệm danh nghĩa còn khoảng **1 texel**. Filter kernel, màu texel biên và quá trình dilation của pipeline còn ảnh hưởng thực tế. Đây là ví dụ cho thấy chỉ nhìn UV1 tại độ phân giải gốc có thể chưa đủ để khẳng định không có **lightmap bleeding ở khoảng cách xa**.

## 7. Normal/tangent seam không phải lightmap seam

Một đường nối giữa hai mặt phẳng có thể chỉ xuất hiện khi bật **normal map** hoặc khi đèn/camera thay góc. Trường hợp đó nên kiểm tra **mesh normal, tangent basis và texture import**, không tập trung vào lightmap.

### Vertex normal và smoothing

Hai mesh ghép sát có thể có cùng vị trí mép nhưng **vertex normals khác nhau**. Khi chiếu sáng, mỗi bên tính góc với nguồn sáng khác, tạo một ranh giới sắc ngay cả khi texture và material giống nhau.

Các nguyên nhân:

- **Hard edge / smoothing group** từ DCC khác nhau giữa hai mesh.
- Mesh importer chọn **Calculate Normals** thay vì **Import Normals**, hoặc ngược lại, làm mất thông tin kỳ vọng.
- UV seam khiến vertex bị tách; dữ liệu normal/tangent hai bên không khớp.
- Non-uniform scale hoặc negative scale trong parent khiến phép biến đổi normal phức tạp hơn.
- Mesh được chia/LOD theo thuật toán không bảo toàn đúng shading data.

### Tangent basis và normal map

Normal map thường chứa normal theo **tangent space**. Shader dùng tangent, normal và dấu orientation (ví dụ `tangent.w` trong nhiều định dạng vertex) để dựng cơ sở **TBN**. Với mirrored UV islands, bỏ qua handedness có thể khiến một nửa model nhận normal map như bị đảo.

Cách thử:

1. Tạm **tắt normal map** trên một material kiểm thử, giữ albedo/roughness tương đương.
2. Nếu seam giảm mạnh, ưu tiên kiểm tra normal texture type, green-channel convention, tangents và UV seams.
3. Nếu seam còn ngay cả với shader unlit đơn sắc, xem **UV0, texture alpha hoặc geometry/z-fighting**.
4. Nếu seam chỉ xuất hiện khi bật lighting, kiểm tra normals/shader lighting; chưa chắc baked GI là nguyên nhân.

**Normal map không thay thế hình học che sáng.** Nó tạo chi tiết phản xạ bề mặt, không tự dày thêm tường, thay shadow caster hoặc bịt khe thật.

## 8. Sai khác material dù cùng mã màu

Hai Renderer cùng có `Base Color = (1,1,1)` không nhất thiết nhìn cùng màu. Màu pixel cuối phụ thuộc shader, texture, bề mặt và chiếu sáng:

\[
C_{\mathrm{pixel}} =
f(\text{BaseColor},\ \text{Normal},\ \text{Metallic},\
\text{Roughness/Smoothness},\ \text{Lighting},\
\text{Reflection},\ \text{GI},\ \text{Exposure},\ldots)
\]

Đây là biểu thức khái niệm, không phải phương trình render chung cho mọi pipeline.

| Nhóm cần đối chiếu | Ví dụ sai khác | Cách thử |
| --- | --- | --- |
| **Shader** | Một vật dùng Lit, vật kia dùng Unlit hoặc custom pass | Gán cùng shader thử nghiệm |
| **Texture sRGB/Linear** | Mask roughness bị import sRGB; Base Color sai miền | Kiểm tra Texture Import Settings và shader slot |
| **Metallic/Smoothness** | Hai vật cùng albedo nhưng phản xạ khác | Đưa các thông số về cùng giá trị |
| **Normal Map** | Một vật nhận normal khác, có seam ở mép | Tắt normal map để đối chứng |
| **Emission** | Một vật tự sáng; bloom làm trông lệch | Tắt emission để so |
| **Surface Type** | Opaque so với Transparent/alpha-clipped | So shader settings, render queue và blending |
| **Double-Sided/Cull** | Mặt sau có normal/culling khác | Kiểm tra culling và normal mode |
| **GI/Lightmap** | Hai Renderer có atlas hoặc scale khác | Kiểm tra Lightmap Index/ScaleOffset |
| **Light Probe** | Dynamic object lấy mẫu từ vùng sáng khác | So probe usage, anchor và vị trí |
| **Reflection Probe** | Specular/metallic phản xạ hai vùng khác nhau | So probes, blend, anchor, box projection |
| **Decal / Volume** | Một bề mặt chịu decal hoặc color grading cục bộ | Tắt riêng từng hệ để xác minh |

### Quy trình kiểm chứng material mismatch

- Tạo **một Material asset chuẩn** và gán cho cả hai Renderer. Nếu khác biệt biến mất, lỗi ở asset/instance override/shader properties.
- Nếu vẫn khác, đặt cả hai vật thể **cạnh nhau, cùng hướng normal**, cùng vị trí ánh sáng và probe.
- Thử shader **Unlit một màu** để tách texture/geometry khỏi lighting.
- Thử shader Lit với **metallic=0, smoothness cố định, normal map tắt** để giảm số biến.
- Khôi phục từng thuộc tính: Base Color Texture → normal → mask → probes → GI, ghi ảnh mỗi bước.

Đừng sửa màu albedo của một material để che sai khác do **reflection probe** hoặc **lightmap**: khi chuyển scene/ánh sáng, lỗi thường xuất hiện trở lại.

## 9. Light Probes, Reflection Probes và dữ liệu ánh sáng của object động

### Light Probe: khác biệt giữa vật tĩnh và vật động

Vật static có thể nhận GI trực tiếp từ **lightmap**. Một nhân vật động không dùng lightmap theo cách tương tự thường nhận dữ liệu chiếu sáng gián tiếp qua **Light Probes** hoặc hệ probe thể tích phù hợp pipeline.

Vấn đề phổ biến: đặt probe ở hai bên tường nhưng vùng nội suy ánh sáng “nối” qua tường. Khi nhân vật đứng sát mép phòng tối, nó có thể nhận một phần dữ liệu từ probe phòng sáng, tạo cảm giác **rò sáng trên vật động** dù sàn baked vẫn tối đúng.

Cách thử:

1. Đặt một sphere **static** và một sphere **dynamic** cạnh nhau, cùng Material.
2. Xác định static sphere nhận lightmap hay probe; dynamic sphere nhận probe nào.
3. Kiểm tra gizmos vị trí các probes, có probe thực sự trong phòng tối và gần cửa không.
4. Thay đổi **Light Probe Anchor** hoặc vị trí lấy mẫu theo cơ chế Renderer/pipeline khi có thể.
5. Với dự án dùng **Light Probe Proxy Volume (LPPV)** hoặc **Adaptive Probe Volumes (APV)**, kiểm tra thiết lập, version và dữ liệu bake tương ứng; không coi chúng tự hoạt động giống hệt Light Probe Group cổ điển.

**Không tăng số probe vô hạn:** cần đặt chúng theo vùng chuyển tiếp ánh sáng thực, tránh các topology hoặc cách nội suy xuyên qua vật chắn, rồi đo bộ nhớ, chất lượng và thời gian bake.

### Reflection Probe: seam phụ thuộc góc nhìn

Một mặt sàn bóng hoặc kim loại có thể đổi sắc rõ khi chuyển từ vùng ảnh hưởng **Reflection Probe A** sang **Reflection Probe B**. Dấu hiệu là seam thay đổi theo **hướng camera**, mạnh hơn ở vật có smoothness cao.

Kiểm tra:

- Reflection Probe **bounds/volume**, importance và blend settings.
- Box projection khi dùng probe dạng hộp trong phòng, nếu pipeline hỗ trợ.
- Probe anchor/Renderer setting và vùng chồng ảnh hưởng.
- Reflection data đã capture/bake sau khi scene thay đổi chưa.
- Skybox/reflection fallback có khác khi ra khỏi vùng probe không.
- SSR/screen-space reflections hoặc ray traced reflection (nếu dùng) có làm đường phản xạ phụ thuộc nội dung trên màn hình không.

**Reflection Probe chỉ giải quyết phản xạ/ánh sáng gián tiếp theo mô hình tương ứng**, không thay cho shadow map của một nguồn sáng realtime.

## 10. Script C# chẩn đoán Renderer, Light và dữ liệu lightmap

Tạo `LightingArtifactAudit.cs`, gắn lên một GameObject debug trong scene. Script **chỉ đọc và log** một số thông tin quan trọng; không tự thay cường độ đèn, material hoặc lightmap. Mục tiêu là có một snapshot để đối chiếu hai Renderer có đường nối.

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class LightingArtifactAudit : MonoBehaviour
{
    [SerializeField] private Renderer[] targetRenderers;
    [SerializeField] private Light[] targetLights;

    [ContextMenu("Log Lighting Configuration")]
    public void LogConfiguration()
    {
        string pipelineName =
            GraphicsSettings.currentRenderPipeline == null
                ? "Built-in"
                : GraphicsSettings.currentRenderPipeline
                    .GetType().Name;

        Debug.Log(
            "PIPELINE=" + pipelineName +
            "; COLOR_SPACE=" + QualitySettings.activeColorSpace +
            "; SHADOW_DISTANCE=" + QualitySettings.shadowDistance +
            "; LIGHTMAP_COUNT=" +
            (LightmapSettings.lightmaps != null
                ? LightmapSettings.lightmaps.Length
                : 0), this);

        if (targetRenderers != null)
        {
            foreach (Renderer r in targetRenderers)
            {
                if (r == null) continue;

                Debug.Log(
                    "RENDERER=" + r.name +
                    "; cast=" + r.shadowCastingMode +
                    "; receive=" + r.receiveShadows +
                    "; lightmapIndex=" + r.lightmapIndex +
                    "; scaleOffset=" + r.lightmapScaleOffset +
                    "; lightProbe=" + r.lightProbeUsage +
                    "; reflectionProbe=" +
                    r.reflectionProbeUsage +
                    "; bounds=" + r.bounds, r);

                Material[] materials = r.sharedMaterials;
                for (int i = 0; i < materials.Length; i++)
                {
                    Material mat = materials[i];

                    if (mat == null)
                    {
                        Debug.LogWarning(
                            r.name + " material slot " + i +
                            " is empty.", r);
                        continue;
                    }

                    Debug.Log(
                        "  slot=" + i +
                        "; material=" + mat.name +
                        "; shader=" +
                        (mat.shader != null
                            ? mat.shader.name : "<missing>") +
                        "; renderQueue=" + mat.renderQueue,
                        r);
                }
            }
        }

        if (targetLights != null)
        {
            foreach (Light light in targetLights)
            {
                if (light == null) continue;

                Debug.Log(
                    "LIGHT=" + light.name +
                    "; type=" + light.type +
                    "; mode=" + light.lightmapBakeType +
                    "; shadows=" + light.shadows +
                    "; shadowBias=" + light.shadowBias +
                    "; normalBias=" + light.shadowNormalBias +
                    "; cullingMask=" + light.cullingMask,
                    light);
            }
        }
    }
}
```

### Thiết lập và cách đọc

1. Kéo `Floor_A`, `Floor_B`, `PartitionWall`, hai sphere vào **Target Renderers**.
2. Kéo `TestLight` và các nguồn light liên quan vào **Target Lights**.
3. Trong Inspector, mở menu context của component và gọi **Log Lighting Configuration**.
4. Chụp lại Console và so sánh trước/sau từng phép thử.

Những trường đáng chú ý:

- `shadowCastingMode` và `receiveShadows`: cho biết vai trò shadow thông thường; **không chứng minh shader có đầy đủ shadow pass**.
- `lightmapIndex` và `lightmapScaleOffset`: giúp xem Renderer đang được gán lightmap/atlas như thế nào; index âm hoặc không hợp lệ không đồng nghĩa “bị lỗi” nếu Renderer dự định dùng probe.
- `lightProbeUsage` và `reflectionProbeUsage`: cho biết mode lấy mẫu; chúng **không liệt kê đầy đủ** mọi probe nào đang tác động tới object tại từng pixel.
- `sharedMaterials`: đọc Material assets/references mà không gọi `renderer.material` để vô tình tạo **instance material mới** trong lúc điều tra.
- `Light.lightmapBakeType`: giúp thấy Realtime/Mixed/Baked theo thiết lập Light; kết quả thực tế còn phụ thuộc hệ baking và pipeline.
- `QualitySettings.shadowDistance` là một phần cấu hình; **SRP Asset hoặc quality override** có thể chứa thêm cài đặt bóng. Log này chưa phải báo cáo toàn bộ shadow pipeline.

**Điều kiện biên dịch:** script dùng `UnityEngine` và `UnityEngine.Rendering`, phù hợp cách dùng các API Renderer/Light được Unity cung cấp trong nhiều phiên bản. Khi một phiên bản SRP không dùng một flag runtime theo cùng ý nghĩa, hãy đối chiếu cài đặt pipeline/Renderer tương ứng; script này không xác nhận được chất lượng hình ảnh bằng log.

**Không chạy log mỗi frame** cho hàng trăm object ở bản phát hành. Gọi thủ công trong Debug/Development Build hoặc thêm điều kiện build để không tạo spam và GC.

## 11. Quy trình A/B: quyết định kiểm tra gì trước

Sử dụng các bước dưới đây theo **thứ tự bằng chứng**; nếu bước nào giải thích được lỗi, chưa cần tăng các setting đắt đỏ hơn.

### A. Light leak ở mép tường

1. Xác nhận **khe geometry, tường một mặt hay độ dày**.
2. Tạm chuyển đèn sang chế độ kiểm thử realtime khi phù hợp, bảo đảm có shadow caster/receiver.
3. Tắt baked GI hoặc dùng scene test chưa bake để tách realtime khỏi baked.
4. Nếu leak chỉ xuất hiện với shadow realtime, thử **Bias/Normal Bias**, shadow distance, resolution, culling mask và cascade theo pipeline.
5. Nếu leak chỉ xuất hiện sau bake, kiểm tra Contribute GI, UV1, texel density, GI sampling, denoiser và độ kín của vật cản.
6. Nếu chỉ **DynamicSphere** nhận sáng sai, kiểm tra Light Probes/APV.
7. Chỉ sau khi nguyên nhân được xác nhận mới chỉnh setting chất lượng chung.

### B. Đường nối giữa Floor_A và Floor_B

1. Gán **cùng material đơn giản**, tắt normal map và hậu xử lý biến đổi màu.
2. Kiểm tra hai mặt có thật sự đồng phẳng/không chồng lên nhau gây z-fighting.
3. Dùng Unlit màu trơn: nếu còn seam, xem geometry, UV0, texture/alpha, depth.
4. Dùng Lit không normal map: nếu xuất hiện, xem normals, light/probes, reflection.
5. Bật lightmap: nếu chỉ bây giờ có seam, kiểm tra UV1, Scale in Lightmap, chart padding và bake.
6. Bật normal map: nếu seam tăng, kiểm tra tangents, green-channel convention và mirrored UV.
7. Dùng vật liệu metallic/smoothness cao: nếu seam phụ thuộc góc, xem Reflection Probes/SSR.

### C. Sai khác material giữa hai prefab

1. So **shader name, Material asset/instance, texture slots, render queue**.
2. So **Base Color sRGB**, packed mask linear, metallic/smoothness, normal/emission.
3. Đặt cả hai vật cạnh nhau, normal cùng hướng và cùng ánh sáng.
4. So dữ liệu lightmap/probe và reflection.
5. Nếu chỉ khác trên build, đối chiếu **quality level, graphics API, shader variant, platform texture compression**.
6. Giữ ảnh/bảng kết quả A/B có thể tái hiện để tránh sửa “bằng cảm giác”.

## 12. Khác biệt cần lưu ý giữa Built-in, URP và HDRP

| Điểm kiểm tra | Built-in Render Pipeline | URP | HDRP |
| --- | --- | --- | --- |
| Shadow distance/quality | Quality Settings và Light settings | URP Asset/Renderer/Light settings cùng quality | HDRP Asset/Frame Settings/Light và shadow settings |
| Main/additional light | Cấu hình đèn/shadow theo Built-in | Main/additional light shadows, renderer configuration | Hệ light/shadow HDRP và frame settings |
| Cascaded shadows | Cấu hình chất lượng directional shadows | Cascades trong URP asset hoặc UI tương ứng | Directional shadow cascade/cấu hình HDRP |
| Contact/screen-space effects | Tùy shader/package/postprocessing | Phụ thuộc renderer feature/version | Các hiệu ứng screen-space/contact phụ thuộc tính năng |
| GI baking | Lightmap, probes, Light settings | Baked GI/Lightmaps/probes theo hỗ trợ | Baked GI/Probe workflows theo phiên bản |
| Reflection | Reflection Probes theo pipeline | Reflection Probes và các kỹ thuật được hỗ trợ | Reflection Probes/SSR hoặc giải pháp cao cấp tùy cấu hình |
| Material shader | Standard/Surface/Custom | URP Lit/Shader Graph/HLSL phù hợp | HDRP Lit/Shader Graph/HLSL phù hợp |

Các **tên mục UI thay đổi theo Unity, SRP package và platform**. Không copy giá trị bias từ một dự án HDRP rồi kết luận nó là cùng thông số/đơn vị trong URP. Kiểm tra **render pipeline asset thực sự active** qua Graphics/Quality, Camera và Renderer của player build.

Với **Mixed Lighting**, cần xác định các phần baked/realtime mà pipeline và chế độ đèn đang hỗ trợ. Ví dụ bóng tĩnh ghi trong shadowmask có thể khác thành phần realtime cho đối tượng động; một lỗi biên giữa static/dynamic cần xem cả **mask channel**, probe và chế độ shadowmix chứ không chỉ tăng resolution.

## 13. Hiệu năng và nguy cơ từ các “cách sửa” ngốn tài nguyên

Một sửa chữa nên nhắm **đúng nguyên nhân**, không tự động tăng mọi cài đặt ánh sáng.

| Biện pháp | Có thể giúp | Chi phí/rủi ro |
| --- | --- | --- |
| Sửa geometry kín, tăng độ dày tường hợp lý | Rò sáng do khe/tường mỏng | Mesh/collider authoring, có thể tăng polygon nhỏ |
| Giảm bias phù hợp | Peter-panning/light leak realtime | Có thể gây shadow acne |
| Tăng shadow resolution/cascades | Chi tiết bóng ở vùng quan trọng | Shadow memory, bandwidth, render cost |
| Tăng lightmap resolution toàn scene | Một số chi tiết baked quá thưa | Bake time, lightmap memory/build size |
| Cải thiện UV1/padding | Baked seam/atlas bleed | Thời gian authoring, UV packing thay đổi |
| Tăng lightmap samples | Bớt noise | Bake time, không sửa geometry sai |
| Đặt thêm Light Probes hợp lý | Dynamic object sáng sai | Công setup, dữ liệu bake/lấy mẫu |
| Bật contact shadows/SSAO | Tăng cảm giác tiếp xúc | GPU pass, giới hạn screen-space |
| Dùng Reflection Probe riêng mỗi phòng | Đường phản xạ khác vùng | Capture/memory, cập nhật/ưu tiên probe |
| Thêm trim mesh che đường ghép | Che một số seam/hở có thật | Overdraw, z-fighting nếu lạm dụng |

**Không kết luận tối ưu thành công chỉ từ FPS trong Editor.** Dùng Unity Profiler/Frame Debugger và công cụ GPU để đo CPU, GPU frame time, shadow passes, render targets, lightmap textures, probe data và memory trên **thiết bị đích**. Với mobile, thay đổi từ hai cascade lên bốn cascade hoặc tăng shadow resolution có thể tốn hơn việc sửa một mesh tường có khe.

### Quy tắc chọn mức sửa

- **Sửa dữ liệu nguồn trước:** geometry, normals, UV, texture import và material.
- **Sửa phạm vi cục bộ tiếp theo:** Scale in Lightmap cho một renderer, một Shadow Bias của đèn hoặc probe placement quanh cửa.
- **Sửa toàn pipeline cuối cùng:** shadow distance/resolution, tổng lightmap density hoặc HDR postprocessing khi có số liệu chứng minh cần thiết.

## 14. Ma trận kiểm thử LightingSeamLab

Các kiểm thử sau dùng cùng camera, exposure và pipeline trong từng lượt. Ghi cả ảnh trước/sau và lý do thay setting.

| Mã | Tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| LT-01 | Tường có khe hình học thật | Leak có thể tồn tại dù tăng shadow quality |
| LT-02 | Thay tường 0,05 m bằng tường kín 0,25 m | So ảnh để xác định vai trò geometry |
| LT-03 | Tắt Cast Shadows của tường | Bóng realtime từ tường biến mất theo cấu hình |
| LT-04 | Giảm Shadow Bias/Normal Bias theo từng bước | Leak/peter-panning và acne thay đổi có quy luật |
| LT-05 | Đặt camera vượt Shadow Distance | Bóng realtime có thể mất theo cấu hình |
| LT-06 | Đổi cascades/shadow resolution | So vùng bóng gần/xa, không thay nhiều biến cùng lúc |
| LT-07 | Tắt baked GI/đổi sang lượt realtime test | Xem leak thuộc baked hay realtime |
| LT-08 | Đổi Contribute GI/Receive GI có chủ đích rồi bake | Lightmap thay đổi theo vai trò renderer |
| LT-09 | UV1 charts chồng/thiếu padding (bản sao test) | Thấy nguy cơ bleed; sửa rồi bake lại |
| LT-10 | Floor_A/B khác Scale in Lightmap | So chất lượng texel ở đường nối |
| LT-11 | Tắt normal map hai mảnh sàn | Nếu seam giảm, kiểm tra tangent/normal |
| LT-12 | Hai Renderer cùng Material chuẩn + Unlit | Tách lỗi material/texture khỏi lighting |
| LT-13 | StaticSphere so DynamicSphere trong hai phòng | Phát hiện sai khác lightmap vs Light Probe |
| LT-14 | Di chuyển Reflection Probe hoặc đổi smoothness | Quan sát đường phản xạ phụ thuộc góc |
| LT-15 | Mở/tắt auto exposure và bloom | Xác nhận postprocess không bị nhầm với light leak |
| LT-16 | Build trên thiết bị đích | Shader/lighting/quality/probe/memory cho kết quả nhất quán |

**Lưu ý về LT-09:** đây là phép thử có chủ đích trên **bản sao asset/scene**, không phá UV1 của mesh dùng trong sản phẩm. Với mỗi test, nếu tính năng không hỗ trợ trên pipeline/thiết bị, đánh dấu **Không áp dụng** cùng lý do; đừng tự ghi PASS.

## 15. Bài tập thực hành và đáp án đối chiếu

**Bối cảnh:** game 3D trong **GAME_UNITY** có hai phòng 4 × 4 × 3 m. Một Point Light nằm trong phòng sáng. Giữa hai phòng là tường dày **0,05 m**, sau đó thay thành **0,25 m**. Phòng tối có hai tấm sàn ghép `Floor_A` và `Floor_B`. Cả hai cùng sử dụng `M_Stone`, nhưng `Floor_A` nhận lightmap rõ hơn `Floor_B`. Một enemy động đứng sát tường trông sáng hơn static floor bên cạnh.

### Dữ liệu điều tra ban đầu

| Thành phần | Dữ kiện |
| --- | --- |
| Floor_A/B | Hai MeshRenderer riêng, mặt sàn XZ, cùng Base Color |
| Tường | Có Cast Shadows, đang thử realtime và baked trong những lượt riêng |
| Lightmap density tham khảo | 10 texel/m trên một vùng bề mặt |
| Khe/chi tiết cần quan sát | 0,05 m |
| Bản sửa geometry thử nghiệm | Tường kín dày 0,25 m |
| Dynamic enemy | Nhận Light Probes hoặc probe volume theo pipeline |
| Camera | Vị trí cố định, fixed exposure cho mọi ảnh A/B |
| Tiêu chí hoàn tất | Xác định đúng **loại artifact**, sửa nguyên nhân và xác minh trên build |

### Yêu cầu thực hành

1. Dựng `LightingSeamLab` và chụp baseline. Kiểm tra khe thật, normals, wall shadow casting và receiver.
2. Thực hiện hai lượt riêng: chỉ realtime shadow và chỉ baked GI/lightmap theo khả năng pipeline. Ghi lại nơi leak xuất hiện.
3. Thay tường từ 0,05 lên 0,25 m mà không đổi đèn. Dùng kết quả để đánh giá giả thuyết geometry.
4. Trong lượt realtime, thử bias/normal bias, shadow distance và cascade theo cách A/B; ghi cả dấu hiệu acne.
5. Trong lượt baked, kiểm tra Contribute GI, lightmap UV1, chart padding và texel density; bake lại sau một thay đổi có chủ đích.
6. Gán cùng Material cho hai tấm sàn, tắt normal map và so đường nối. Bật normal map trở lại để kiểm tra tangent seam.
7. So static sphere và dynamic enemy; kiểm tra Light Probe/Reflection Probe anchor, volume và các giá trị lấy mẫu có liên quan.
8. Gắn `LightingArtifactAudit`, lưu log hai tấm sàn, tường và đèn; đối chiếu `lightmapIndex`, `scaleOffset`, cast/receive shadows, shader và probe usage.
9. Tính số texel danh nghĩa trên một cạnh dài 2 m và mức tương đương của chi tiết 0,05 m ở 10 texel/m.
10. Chạy player build trên thiết bị đích nếu có; ghi nhận hình ảnh, shadow frame time, memory và khác biệt từ quality/pipeline.

### Tự đối chiếu

**A. Cạnh 2 m ở 10 texel/m có khoảng bao nhiêu texel?**

Khoảng **20 texel** danh nghĩa. Đây là mô hình ước lượng; UV scale, atlas packing và lightmap settings thực tế có thể thay đổi mật độ cuối.

**B. Chi tiết 0,05 m tương ứng bao nhiêu texel ở tỷ lệ trên?**

`0,05 × 10 = 0,5 texel`, tức nhỏ hơn một texel. Baked GI có thể khó biểu diễn chi tiết như vậy, nhưng **không thể kết luận chỉ từ phép tính rằng leak chắc chắn xảy ra**.

**C. Nếu leak mất khi thay tường bằng Cube kín 0,25 m, nên ưu tiên kết luận gì?**

Hình học/độ dày vật chắn là nguyên nhân đáng ưu tiên kiểm tra. Cần giữ nguyên các thông số khác để kết luận; không vội tăng shadow map hoặc lightmap resolution toàn dự án.

**D. Vì sao giảm bias có thể vừa sửa light leak vừa sinh vệt tối lạ?**

Bias lớn đẩy phép thử bóng ra khỏi bề mặt gây peter-panning; bias quá nhỏ làm sai lệch precision gây **shadow acne**. Cần tìm giá trị cân bằng và sửa geometry khi nó là nguyên nhân gốc.

**E. Cả Floor_A và Floor_B có Base Color giống nhau, sao vẫn có seam?**

Chúng có thể khác **UV1/lightmap charts, texel density, vertex normals/tangents, reflection probes** hoặc tham số shader. So material đơn giản và tắt từng hệ theo quy trình sẽ chỉ ra nguyên nhân.

**F. Vì sao dynamic enemy gần cửa nhận sáng mạnh hơn static floor?**

Có thể enemy lấy **Light Probe nội suy từ vùng sáng** còn sàn nhận lightmap baked của phòng tối. Cần kiểm tra probe placement/anchor hoặc hệ probe volume, không sửa albedo enemy để che lỗi.

**G. Tăng lightmap samples có sửa được khe geometry thật không?**

Không. Samples giúp giảm noise cho dữ liệu bake, còn khe hoặc tường không kín phải được sửa ở hình học/cấu hình occlusion.

**H. Một vệt phản xạ trên sàn thay đổi theo vị trí camera gợi ý điều gì?**

Ưu tiên xem **reflection probes, screen-space reflections, normal/tangent và smoothness** trước khi kết luận baked light leak. Phản xạ phụ thuộc hướng nhìn, khác với nhiều loại dữ liệu diffuse lightmap cố định.

## 16. Ghi nhớ

- **Light leak realtime:** kiểm tra hình học, shadow caster/receiver, distance, bias/normal bias, resolution và cascades.
- **Light leak baked:** kiểm tra vật chắn có tham gia GI, tính kín, lightmap texel density, UV1, padding, sampling/denoising và Mixed Lighting.
- **Lightmap seam:** xem chart boundary, UV1, Scale in Lightmap, atlas filtering và tính liên tục của các renderer.
- **Normal/material seam:** kiểm tra normals, tangents/TBN, texture sRGB/linear, metallic, smoothness, shader và material overrides.
- **Probe mismatch:** dynamic objects có thể lấy dữ liệu Light Probe khác static lightmap; Reflection Probe gây khác biệt đặc biệt ở vật liệu bóng.
- **Một phép thử — một biến:** dùng cùng camera, fixed exposure và quality level, lưu ảnh trước/sau rồi mới kết luận.
- **Sửa dữ liệu nguồn trước khi tăng chất lượng toàn cục:** geometry/UV/material thường quan trọng hơn một nút tăng resolution.
- **Đo trên thiết bị đích:** chất lượng hình ảnh phải đi cùng shadow/lighting performance, thời gian bake, kích thước lightmap và bộ nhớ.

Câu hỏi quan trọng nhất là: **“Vệt sáng/đường nối này sinh ra ở giai đoạn nào của pipeline, và bằng chứng nào chứng minh nguyên nhân ấy?”** Khi trả lời được bằng thử nghiệm có kiểm soát, bạn sẽ sửa đúng light leak, seam và sai khác vật liệu mà không làm tăng chi phí ánh sáng không cần thiết trong **GAME_UNITY**.
