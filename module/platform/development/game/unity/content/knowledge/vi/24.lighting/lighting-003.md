# Thiết lập lightmap, UV và chất lượng baking

Trong một Scene Unity có căn phòng, cửa sổ, đèn và các vật dụng, ánh sáng có thể thay đổi theo từng frame hoặc được **tính trước (bake)** thành các texture. Nếu chỉ tăng độ phân giải lightmap để làm bóng bớt mờ, bạn có thể làm thời gian bake và bộ nhớ tăng mạnh nhưng vẫn không chữa được **đường nối UV bị sáng**, **mảng đen ở góc tường** hay **nhân vật di chuyển không nhận ánh sáng từ môi trường**.

Bài thuộc chương **Ánh sáng** của **GAME_UNITY**, gắn với quy trình phát triển và phát hành trò chơi Unity: tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là lựa chọn đối tượng tham gia **Baked Global Illumination**, chuẩn bị **lightmap UV** hợp lệ, cân đối các tham số **Progressive Lightmapper**, đọc kết quả bake và kiểm tra chất lượng trên thiết bị đích.

**Phạm vi:** các bước tập trung vào lightmapping cho MeshRenderer trong Scene 3D. Tên menu, Lightmapper, Lighting Settings Asset và chế độ Mixed Lighting có thể khác giữa các phiên bản Unity, Built-in Render Pipeline, URP và HDRP. Hãy đối chiếu **Editor, render pipeline và package của dự án** trước khi áp dụng một lựa chọn chỉ có trên phiên bản khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **baked direct/indirect lighting**, lightmap, Light Probe và khác biệt giữa Baked, Realtime, Mixed Light.
- Xác định GameObject nào nên **Contribute Global Illumination**, nhận **Lightmaps** và đối tượng nào nên nhận **Light Probes**.
- Chuẩn bị **kênh UV thứ hai** không chồng lấn, đủ padding và có tỉ lệ texel hợp lý; biết khi nào dùng **Generate Lightmap UVs**.
- Hiểu vai trò **Lightmap Resolution**, **Scale in Lightmap**, **Max Lightmap Size**, **Lightmap Padding** và chế độ Directional.
- Điều chỉnh có kiểm soát **Direct/Indirect/Environment Samples**, **Max Bounces**, lọc/denoise, compression và Ambient Occlusion.
- Bake Scene mẫu, đọc **Lighting window**, atlas/lightmap preview, **UV Overlap** và kết quả trên Game view.
- Sử dụng một script C# chỉ đọc `LightmapSettings.lightmaps`, `Renderer.lightmapIndex` và `lightmapScaleOffset` để kiểm tra dữ liệu đã bake.
- Phân tích lỗi đen góc tường, đốm nhiễu, seam, light leaking và sự khác nhau giữa Editor với build; tối ưu theo RAM/GPU và chất lượng hình ảnh.

## 2. Lightmapping nằm ở đâu trong pipeline chiếu sáng?

Khi dùng **Baked Global Illumination (Baked GI)**, Unity tính trước ảnh hưởng ánh sáng ở các bề mặt được chọn, bao gồm ánh sáng trực tiếp/gián tiếp theo cấu hình, rồi lưu vào **lightmap texture**. Ở runtime, shader của MeshRenderer lấy dữ liệu từ lightmap để đóng góp vào màu cuối cùng. Điều này giảm việc phải tính một phần ánh sáng và bóng cho hình học tĩnh ở mỗi frame, đổi lại **thời gian bake, dữ liệu texture và giới hạn đối với thế giới thay đổi**.

```mermaid
flowchart LR
    G["Static geometry<br/>Mesh, materials, UV"]
    L["Lights / Sky / Emission<br/>Lighting Settings"]
    B["Progressive Lightmapper<br/>tính ánh sáng trong Editor"]
    A["Lightmap atlas<br/>textures + Lighting Data"]
    M["MeshRenderer<br/>lightmapIndex + scaleOffset"]
    R["Runtime render<br/>shader lấy mẫu lightmap"]
    G --> B
    L --> B --> A
    A --> R
    M --> R
```

| Thành phần | Chứa gì? | Giới hạn |
| --- | --- | --- |
| **Lightmap** | Dữ liệu chiếu sáng đã bake trên các vùng UV của bề mặt. | Không tự thay đổi theo vị trí mới của đồ vật, Light hay cửa động. |
| **Lighting Data Asset** | Dữ liệu liên quan tới kết quả bake và các tham chiếu phục vụ Scene. | Phải đồng bộ với Scene/asset; mất hoặc stale có thể làm ánh sáng không khớp. |
| **Light Probes** | Mẫu ánh sáng trong không gian, thường biểu diễn bằng hệ số spherical harmonics. | Giúp object động nhận môi trường ánh sáng; không thay texture lightmap trên từng điểm bề mặt. |
| **Reflection Probes** | Thông tin phản xạ môi trường cho vật liệu phản chiếu. | Không phải nguồn thay thế lightmap của ánh sáng khuếch tán. |
| **Realtime Light** | Được xét trong quá trình render theo khả năng pipeline. | Có chi phí CPU/GPU mỗi frame; số lượng và shadows cần kiểm soát. |

### 2.1. Baked, Realtime và Mixed Light

| Chế độ Light | Điểm mạnh | Điều cần lưu ý |
| --- | --- | --- |
| **Baked** | Phù hợp với đèn và bóng không thay đổi; có thể có bounce/soft shadow được tính trước. | Khi runtime di chuyển/tắt đèn, phần ánh sáng đã bake **không tự cập nhật**; đối tượng động cần chiếu sáng phù hợp bằng probe/cơ chế khác. |
| **Realtime** | Thích hợp cho đèn pin, bóng thay đổi, ngày/đêm hoặc tương tác liên tục. | Chi phí chiếu sáng/shadow có thể tăng đáng kể. |
| **Mixed** | Kết hợp dữ liệu bake và thành phần realtime theo **Mixed Lighting Mode**. | Baked Indirect, Shadowmask hoặc chế độ khác có hỗ trợ khác nhau; cần kiểm đúng pipeline/version. |

Trong một căn phòng tĩnh, ánh sáng từ cửa sổ và đèn trần có thể được bake. **Đèn pin di chuyển** nên là Realtime hoặc một hệ thống tương đương. Nếu muốn bật/tắt một đèn đã bake khi Play, cần thiết kế biến thể ánh sáng, Lightmap blending hoặc hệ runtime thích hợp; **chỉ tắt Component Light không xóa phần ánh sáng đã được bake**.

### 2.2. Lightmap không tự thay thế Light Probe

Một Player có Animator, Rigidbody hoặc CharacterController thay đổi vị trí cần được chiếu sáng theo **vị trí hiện tại**. Player thường không nên chiếm diện tích trong atlas lightmap tĩnh. Với quy trình GI dùng Light Probes, Player nhận ánh sáng được nội suy từ probe gần đó; cách cấu hình phụ thuộc MeshRenderer/SkinnedMeshRenderer và pipeline. Trong một số dự án Unity mới có **Adaptive Probe Volumes (APV)**, việc bake/đặt probe cũng có workflow khác.

**Nguyên tắc:** Mesh tĩnh quan trọng có thể nhận lightmap; vật thể di chuyển thường nhận probe và ánh sáng realtime phù hợp. Đừng tăng Lightmap Resolution để sửa một nhân vật tối màu khi chính nhân vật **không có lightmapIndex**.

## 3. Đưa đúng Mesh vào bake

### 3.1. Chọn đối tượng Contribute GI

Trong Scene 3D, những đối tượng thường là ứng viên tốt:

- Sàn, tường, trần, cầu thang, mặt đất và công trình không thay đổi.
- Vật dụng lớn không di chuyển và thực sự góp phần tạo bóng hoặc phản xạ khuếch tán.
- Prefab môi trường được đặt cố định trước bake.

Các đối tượng **không nên đưa vào lightmap một cách tự động**:

- Player/NPC có Animator, cửa thường xuyên mở, projectile, vật bị phá hủy.
- Những props nhỏ quá nhiều, ở xa Camera, hoặc không đóng góp đáng kể vào lighting.
- Các hiệu ứng hạt và đối tượng di chuyển có thể giải quyết bằng probe hoặc realtime.

Trong Inspector của một GameObject tĩnh, bật **Contribute Global Illumination** (nằm trong Static flags hoặc vùng tương đương của phiên bản Unity). Trên **Mesh Renderer**, chọn **Receive Global Illumination = Lightmaps** nếu muốn bề mặt nhận lightmap. Với một Mesh cố định nhưng không đáng chiếm atlas, có thể cân nhắc **Receive GI = Light Probes** khi workflow/pipeline hỗ trợ.

**Không đánh đồng toàn bộ Static flags.** `Contribute GI` là lựa chọn liên quan đến bake; `Occluder Static`, `Navigation Static` hoặc Batch Static phục vụ những hệ thống khác. Tránh bật mọi cờ Static chỉ vì muốn có ánh sáng bake. Đối tượng được đánh dấu GI tĩnh **không nên tự di chuyển ở runtime** rồi kỳ vọng lighting vẫn chính xác.

### 3.2. Chuẩn bị Scene trước khi bake

1. Xác nhận **đúng Render Pipeline Asset**, Quality level và Lighting Settings của Scene.
2. Chốt Mesh, Material, hướng normals, vị trí/scale Transform và bố trí Light.
3. Xác định Light nào **Baked/Mixed/Realtime**, có shadows hay không.
4. Đảm bảo Mesh Renderer có dữ liệu **UV lightmap** phù hợp, không chỉ UV dùng cho Base Map.
5. Đặt vật thể động cần nhận ánh sáng vào hệ **Light Probes/APV** thích hợp.
6. Lưu Scene và commit phiên bản dữ liệu trước khi thử bake lớn.

Nếu đổi mesh, normals, material, emission, light transform hoặc GI flags sau bake, kết quả có thể **stale**. Hãy bake lại khi thay đổi có ảnh hưởng tới dữ liệu được tính trước; không dùng hình ảnh cũ làm căn cứ đánh giá thiết lập mới.

## 4. Lightmap UV: khác UV texture vật liệu ở đâu?

Một Mesh có thể có nhiều bộ UV:

- **UV chính** dùng để lấy Base Map/normal map, có thể **tile**, mirror hoặc overlap để tiết kiệm texture.
- **UV dành cho lightmap** cần tổ chức **chart không chồng lấn**, có khoảng cách giữa các đảo UV và phân bố đủ diện tích texel.

Lightmap UV thường nằm ở **kênh UV thứ hai**. Tên gọi có thể gây nhầm: tài liệu Unity hay nói **UV2**; API C# dùng `Mesh.uv2` cho kênh thứ hai, còn khi đếm channel bắt đầu từ 0, đó là **channel index 1**.

### 4.1. Bốn tiêu chí UV hợp lệ

| Tiêu chí | Vì sao quan trọng | Hậu quả nếu sai |
| --- | --- | --- |
| **Không overlap** giữa các chart độc lập | Mỗi vùng bề mặt phải có chỗ nhận ánh sáng của chính nó. | Hai mặt xa nhau cùng nhận dữ liệu, sáng tối sai. |
| **Nằm trong miền UV phù hợp, thường [0,1]** | Hỗ trợ pack chart thành atlas. | Chart ra ngoài vùng dự kiến hoặc bị xử lý bất thường. |
| **Có padding đủ lớn** | Filtering/mipmap/dilation có thể đọc texel lân cận chart. | Light leaking, dải sáng ở góc hoặc biên đảo UV. |
| **Diện tích/tỉ lệ hợp lý** | Mỗi mặt cần số texel tương ứng độ quan trọng; tránh co kéo quá mức. | Mặt rộng bị bệt, góc bị vỡ hoặc atlas lãng phí. |

```text
UV Texture (UV chính):       UV Lightmap (kênh thứ hai):
┌──────────────┐            ┌──────────────┐
│  [A + B]     │            │┌────┐ ┌───┐  │
│  overlap/    │            ││ A  │ │ B │  │
│  mirrored    │            │└────┘ └───┘  │
│  để tiết kiệm│            │  khoảng đệm  │
└──────────────┘            └──────────────┘

UV chính có thể overlap; UV lightmap phải dành riêng vùng cho
các bề mặt độc lập và có padding khi texture được lọc.
```

### 4.2. Tự unwrap hay để Unity Generate Lightmap UVs?

**Tự tạo trong DCC** (Blender, Maya hoặc công cụ tương đương) khi:

- Mesh kiến trúc lớn, mặt quan trọng cần kiểm soát seam và mật độ texel.
- Auto unwrap tạo rất nhiều chart nhỏ, khiến atlas lãng phí và xuất hiện nhiều ranh giới sáng/tối.
- Bạn cần chia Mesh ở các góc khuất tự nhiên hoặc tránh seam lộ rõ ở mặt phẳng lớn.

**Generate Lightmap UVs** trong **Model Import Settings** khi:

- Mesh tương đối đơn giản, chưa có UV lightmap hợp lệ.
- Nhóm muốn tạo UV tự động nhanh để dựng prototype hoặc kiểm tra baseline.
- Sau khi generate, đã **xem lại chart/UV overlap** và chất lượng bake; không xem việc có tick Generate là bằng chứng UV luôn đạt.

Với Model Asset nhập từ FBX/OBJ tương thích: chọn model trong Project → **Model Import Settings** → bật **Generate Lightmap UVs** → chỉnh các tham số UV nếu cần → **Apply/Reimport**. Vị trí tab/nhãn có thể khác theo Editor. Một Mesh được tạo bằng C# tại runtime không tự nhiên có UV lightmap tối ưu chỉ vì Prefab đánh dấu Contribute GI.

### 4.3. Pack Margin, seam và light bleeding

**Pack Margin** trong Model Import Settings điều chỉnh khoảng trống giữa chart khi Unity tạo UV lightmap. **Lightmap Padding** trong Lighting Settings và các bước pack atlas cũng ảnh hưởng khoảng cách cuối cùng. Hai tham số thuộc **hai giai đoạn khác nhau**, không nên gọi chúng là một.

Vì bộ lọc lấy mẫu vùng lân cận, hai chart đặt quá sát nhau có thể “đọc nhầm” màu sáng/tối của chart bên cạnh. Unity có hướng dẫn giữ khoảng cách chart đủ để không có pixel lân cận tràn sang chart khác; trong nhiều workflow cần tối thiểu **khoảng hai texel** hữu dụng giữa các chart, nhưng cần kiểm chứng ở độ phân giải/mipmap thực tế. Tăng margin quá lớn lại làm giảm hiệu quả đóng gói, tăng atlas hoặc làm giảm mật độ texel mặt quan trọng.

**Ưu tiên sửa hình học UV trước khi tăng samples.** Một dải sáng do chart overlap hoặc cạnh tường hở **không tự hết** khi tăng Indirect Samples từ 128 lên 1024.

## 5. Lightmap Resolution, Scale in Lightmap và Max Size

Ba giá trị liên quan nhưng không đồng nghĩa:

| Giá trị | Đơn vị/ý nghĩa | Khi nên đổi |
| --- | --- | --- |
| **Lightmap Resolution** | Texels trên một đơn vị world dùng cho việc bake. | Mức chi tiết ánh sáng chung toàn Scene. |
| **Scale in Lightmap** trên Mesh Renderer | Hệ số phân bổ texel cho Renderer so với cấu hình toàn Scene. | Dành thêm chi tiết cho bề mặt chính; giảm chi tiết props phụ. |
| **Max Lightmap Size** | Kích thước tối đa một texture lightmap atlas, ví dụ 1024 hoặc 2048 pixel mỗi chiều. | Ảnh hưởng cách đóng gói và kích thước texture, không tự tăng mật độ texel của mỗi Mesh. |

### 5.1. Ước tính mật độ texel

Giả sử **Lightmap Resolution = 10 texels/world unit**, `Scale in Lightmap = 1` và một mặt sàn phẳng có kích thước **4 m × 3 m**. Nếu UV chiếm diện tích tương ứng hợp lý và chưa xét padding/packing:

\[
\text{Số texel theo hai chiều} \approx 4 \times 10 = 40,\quad
3 \times 10 = 30.
\]

Vùng ánh sáng cho mặt đó xấp xỉ **40 × 30 = 1.200 texel**. Nếu tăng độ phân giải lên **20 texels/unit**, cùng diện tích cần xấp xỉ **80 × 60 = 4.800 texel**, tức **gấp 4 lần diện tích**.

Đây là **ước tính để suy luận**, không phải kích thước atlas mà Unity chắc chắn cấp: chart seams, scale, padding, UV distortion, packing và thuật toán Lightmapper đều tác động tới kết quả cuối.

### 5.2. Max Lightmap Size không chữa UV thấp

Giữ Lightmap Resolution ở 10 và đổi **Max Lightmap Size** từ 1024 lên 2048 không có nghĩa một vách tường tự nhận gấp đôi texel. Thay đổi chủ yếu cho phép atlas lớn hơn và có thể đổi **số lượng atlas/packing**, trong khi mật độ do Resolution và Scale in Lightmap định hướng.

Giả sử một RGBA32 texture chưa nén:

\[
\text{RAM thô} = \text{width}\times\text{height}\times 4.
\]

| Kích thước | Dữ liệu RGBA32 chưa nén | Ghi chú |
| --- | ---: | --- |
| 512 × 512 | 1 MiB | Chưa kể mipmap. |
| 1024 × 1024 | 4 MiB | Một atlas màu ở giả định 4 bytes/pixel. |
| 2048 × 2048 | 16 MiB | Gấp 4 lần 1024 × 1024. |

**Chú ý:** đây chỉ là phép tính **cho một texture giả định**. Lightmap Unity thực tế có thể dùng nén GPU, HDR format, mipmap, **directional data** và shadowmask texture riêng; RAM/build size khác nhau theo platform. Muốn biết ngân sách thật, xem **Profiler/Memory Profiler và build trên thiết bị đích**.

### 5.3. Chiến lược phân bổ thông minh

- Bề mặt gần Camera và có bóng tiếp xúc quan trọng: thử Scale in Lightmap **1–2**.
- Props nhỏ, ít cần bóng tĩnh: thử **0,2–0,5**, hoặc chuyển sang nhận probes nếu phù hợp.
- Bề mặt trần/sàn lớn: ưu tiên UV tốt, không chia quá nhiều chart, kiểm seam và texel density.
- Vật thể không cần lightmap: cân nhắc Scale in Lightmap **0** khi workflow cho phép, hoặc Receive GI bằng probes.

Các hệ số là **gợi ý thử nghiệm**, không phải preset phổ quát. Chỉ tăng độ phân giải sau khi đã kiểm **UV, light leaks do geometry và ánh sáng đang dùng**.

## 6. Lighting Settings: những nhóm tham số ảnh hưởng chất lượng bake

Mở **Window > Rendering > Lighting** hoặc **Lighting Settings** theo bản Unity. Chọn/tạo **Lighting Settings Asset**, gán cho Scene, bật **Baked Global Illumination** và chọn Lightmapper thích hợp. Với bản dùng **Progressive Lightmapper**, các nhóm thường gặp:

| Nhóm | Ảnh hưởng | Quy tắc ưu tiên |
| --- | --- | --- |
| **Lightmapper** | Thuật toán/hardware tính ánh sáng, ví dụ Progressive CPU/GPU khi phiên bản hỗ trợ. | Kiểm tương thích Editor/driver, giới hạn GPU/VRAM và thời gian bake. |
| **Lightmap Resolution** | Chi tiết texel trên Mesh. | Bắt đầu vừa phải, xem texel density trước khi tăng. |
| **Max Lightmap Size** | Kích thước atlas tối đa. | Cân bằng số atlas, VRAM/RAM, kích thước texture GPU. |
| **Direct Samples** | Mẫu tính ánh sáng trực tiếp trong Progressive Lightmapper. | Tăng khi trực tiếp/shadow mềm còn noise. |
| **Indirect Samples** | Mẫu cho ánh sáng bounce. | Tăng khi vùng gián tiếp bị nhiễu, sau khi UV hợp lệ. |
| **Environment Samples** | Mẫu cho ánh sáng môi trường/sky trong Lightmapper hỗ trợ. | Tăng nếu noise đến từ môi trường. |
| **Max Bounces** | Giới hạn số lần ánh sáng phản xạ gián tiếp. | Nhiều bounce có thể sáng tự nhiên hơn nhưng lâu bake hơn. |
| **Filtering / Denoiser** | Làm mượt noise trong lightmap. | Không thay thế mẫu đủ hoặc UV/geometry đúng; quá mạnh có thể xóa chi tiết. |
| **Ambient Occlusion (AO)** | Tăng cảm giác tiếp xúc/góc khuất bằng độ tối cục bộ. | Dễ gây góc đen quá mức nếu lạm dụng hoặc kết hợp với SSAO realtime. |
| **Lightmap Compression** | Giảm dữ liệu lưu trữ/runtime, tùy target. | Có thể gây block artifacts/banding; nghe/nhìn so sánh trên thiết bị. |
| **Directional Mode** | Lưu thêm thông tin hướng chiếu sáng cho shader/material phù hợp. | Chất lượng normal map có thể tốt hơn nhưng tốn thêm dữ liệu. |

**Tùy phiên bản:** một số trường (như Indirect Resolution) có thể phục vụ **Enlighten Realtime GI** hoặc hệ thống khác, không đồng nghĩa với **Lightmap Resolution** cuối cùng của Progressive Lightmapper. Đừng điều chỉnh tên trường có chữ “Indirect” và mặc nhiên coi đó là tăng texel density của atlas.

### 6.1. Direct, Indirect và Environment Samples

Hình dung mỗi texel cần ước lượng lượng ánh sáng:

- **Direct:** tia tới nguồn sáng trực tiếp; đặc biệt ảnh hưởng vùng bóng mềm và rìa bóng.
- **Indirect:** ánh sáng bật khỏi các mặt khác trước khi tới texel; chi phối color bleeding và độ sáng góc khuất.
- **Environment:** ánh sáng từ môi trường/skybox tham gia quá trình lấy mẫu.

Số mẫu cao thường giảm nhiễu nhưng làm **bake lâu hơn**. Mức phù hợp phụ thuộc độ phức tạp Scene, độ lớn Light, nội dung vật liệu và thuật toán denoise; **không nên tăng tất cả samples lên mức tối đa cùng lúc**.

### 6.2. Progressive CPU và GPU Lightmapper

Khi bản Unity có cả hai lựa chọn:

- **Progressive CPU**: dùng CPU và RAM của máy phát triển; thường tiện cho workflow tương thích rộng hơn.
- **Progressive GPU**: tận dụng GPU/VRAM, có thể nhanh hơn trong một số Scene/phần cứng nhưng có yêu cầu tương thích/hạn chế và tình huống vượt bộ nhớ.

Đừng khẳng định GPU luôn nhanh và đúng hơn CPU. Hãy thử một Scene đại diện, ghi thời gian bake, lỗi output và tài nguyên máy. Một số phiên bản Unity có thay đổi hỗ trợ Lightmapper; lựa chọn phải theo **Editor phiên bản thực tế** của dự án.

### 6.3. Denoiser: dùng sau khi chẩn đoán noise

Lọc/denoise có thể làm giảm đốm sáng do sampling thiếu. Nhưng khi quá mạnh, nó làm nhòe bóng tiếp xúc, đường rìa hoặc màu gián tiếp. Nếu thấy vùng sàn trắng xuất hiện đốm xanh:

1. Kiểm **emissive Material**, nguồn sáng rất nhỏ/cường độ cao và geometry.
2. Kiểm UV seam, chart và padding.
3. Tăng nhóm samples tương ứng, giữ các biến khác cố định.
4. So texture trước/sau filtering khi công cụ/bản Unity cho phép.

Nhiễu do sampling khác **light leaking do UV overlap**; chữa nhầm nguyên nhân có thể tăng nhiều giờ bake mà không nâng chất lượng.

## 7. Chất lượng bóng, light probes và ánh sáng hỗn hợp

### 7.1. Shadow của đồ vật tĩnh

Để bóng của một Cube tĩnh xuất hiện trong bake:

1. Light phải ở chế độ Baked hoặc Mixed phù hợp.
2. Cube có hình học/normals đúng, không nằm ở layer bị lọc khỏi bake.
3. Mesh Renderer **Cast Shadows** phù hợp; mặt nhận ánh sáng có Contribute GI/Receive Lightmaps đúng.
4. Đã Generate Lighting sau khi chỉnh Light và objects.

Nếu tắt Cast Shadows ở Cube trước bake, bóng bake của nó có thể thay đổi. Nếu chỉ tắt Cube sau khi đã bake, **vệt bóng tĩnh có thể còn** vì lightmap đã lưu kết quả cũ; cần làm mới lightmap hoặc thiết kế khác cho vật thể động.

### 7.2. Mixed Lighting và Shadowmask

Trong một số pipeline, Mixed Light có thể kết hợp ánh sáng trực tiếp realtime, bounce baked và shadowmask. **Shadowmask** lưu thông tin che khuất từ nguồn Mixed theo cấu hình, có giới hạn kênh/ánh sáng chồng lấn; vì thế không nên đặt rất nhiều Mixed Lights chồng lên nhau rồi mong tất cả vẫn có shadows chính xác.

Hãy kiểm tra **Mixed Lighting Mode**, **Lighting debug view** và kết quả trong build. Những tính năng cụ thể và tên chế độ có thể khác giữa Built-in, URP và HDRP. Nếu gameplay có một cửa đóng/mở, bóng realtime trên cửa cần được thiết kế chủ động; phần chiếu sáng bake trên nền có thể không tự phản ánh trạng thái mới.

### 7.3. Player di chuyển giữa vùng sáng và tối

Đặt một **Light Probe Group** trong vùng gameplay, phân bố probe ở các không gian mà nhân vật có thể đi tới, đặc biệt tại cửa ra vào, góc hành lang và chỗ đổi độ cao. Bake lại để hệ thống tính dữ liệu probe, cấu hình Renderer động dùng Light Probes theo workflow pipeline.

Kiểm thử Player đi qua ba vị trí:

| Vị trí | Kết quả mong đợi |
| --- | --- |
| Gần cửa sổ sáng | Player nhận ánh sáng môi trường tương ứng; có thể thêm realtime direct light. |
| Trong hành lang tối | Ánh sáng probe đổi theo vị trí; không giữ màu sáng như đứng ngoài cửa. |
| Ở cạnh mép ngoài vùng probes | Không xuất hiện sự chuyển màu gắt bất thường; bổ sung probe/volume nếu cần. |

**Light Probes không tự tạo bóng tiếp xúc realtime cho mọi object động.** Với game cần chân nhân vật bám nền, có thể cần real-time shadow, contact shadow, blob shadow hoặc kỹ thuật phù hợp với render pipeline/budget.

## 8. Thực hành: bake ánh sáng cho phòng nhỏ trong Unity

Mục tiêu: tạo một căn phòng 3D với tường/sàn, hai nguồn sáng và một Player động, từ đó kiểm chứng UV, phân bổ lightmap và chất lượng bake. Không yêu cầu asset ngoài; có thể dùng **Unity Primitive Mesh** cho lần thử đầu, sau đó thử một Mesh nhập từ DCC để xem Generate Lightmap UVs.

### 8.1. Bố trí Scene

| GameObject | Vị trí/Scale gợi ý | Cấu hình chính |
| --- | --- | --- |
| **Floor** (Cube) | Position `(0,-0.2,0)`, Scale `(8,0.4,8)` | MeshRenderer, Contribute GI, Receive Lightmaps. |
| **BackWall** (Cube) | Position `(0,2,4)`, Scale `(8,4,0.3)` | Contribute GI, Receive Lightmaps, Cast Shadows. |
| **LeftWall** (Cube) | Position `(-4,2,0)`, Scale `(0.3,4,8)` | Contribute GI. |
| **RightWall** (Cube) | Position `(4,2,0)`, Scale `(0.3,4,8)` | Contribute GI. |
| **Table** (Cube) | Position `(0,0.5,1)`, Scale `(2,1,1)` | Contribute GI, Cast Shadows. |
| **WindowLight** (Directional Light) | Hướng vào bên trong phòng | Baked hoặc Mixed, shadows bật theo pipeline. |
| **CeilingLamp** (Point Light) | Position `(0,3,0)` | Baked, range/intensity phù hợp. |
| **Player** (Capsule) | Position `(1,1,-1)` | Không Contribute GI; nhận Light Probes khi workflow hỗ trợ. |
| **Light Probe Group** | Một vài điểm ở cao độ nhân vật trong phòng | Bake dữ liệu probe, có thể cần thêm probe ngoài vùng nhìn chính. |

Không cần cấu hình Rigidbody/Collider của Player cho bài chiếu sáng; nếu muốn cho nhân vật đi lại, dùng controller đơn giản và giữ **Renderer của Player không nằm trong atlas baked**.

**Cảnh báo hình học:** các Cube làm tường/sàn cần được sắp xếp **khít**, không để khe nhỏ ngoài ý muốn, và normals phải đúng. Nếu dùng Mesh tự tạo một mặt mỏng không có bề dày, light leaking có thể đến từ **geometry/backface**, không hẳn do UV.

### 8.2. Cấu hình đầu tiên — chất lượng nhanh để kiểm lỗi

1. Mở **Window > Rendering > Lighting** hoặc Lighting Settings tương ứng.
2. Tạo/đặt **Lighting Settings Asset** cho Scene, bật **Baked Global Illumination**.
3. Đặt WindowLight/CeilingLamp thành **Baked** để tạo một baseline tĩnh; nếu pipeline hiển thị Mixed mode thì chưa cần bật ở lần đầu.
4. Kiểm tra từng MeshRenderer của Floor/Wall/Table có **Contribute GI** và **Receive GI = Lightmaps**.
5. Với Mesh nhập từ DCC, nếu chưa có UV lightmap đúng, bật **Generate Lightmap UVs** trong Model Import Settings rồi Apply. Với Unity primitive, kiểm bằng bake/UV visualization trước khi kết luận thiếu UV.
6. Đặt **Lightmap Resolution khoảng 8 texels/unit**, **Max Lightmap Size khoảng 1024** làm điểm bắt đầu thử nghiệm.
7. Đặt **Direct Samples ~32**, **Indirect Samples ~128**, **Environment Samples ~64**, **Max Bounces ~2** nếu phiên bản/Lightmapper cho cấu hình tương ứng.
8. Giữ filtering/denoising ở mức mặc định hợp lý, chưa bật Ambient Occlusion quá mạnh, và bake bằng **Generate Lighting**.
9. Khi bake hoàn tất, xem các lightmap tạo ra, Console warnings và trạng thái mặt nhận ánh sáng.

**Các số trên là preset thực hành để so sánh**, không phải mức mặc định hay giới hạn tối ưu của Unity. Nếu máy/Lightmapper không có một field, dùng trường tương đương và ghi rõ phiên bản. Tùy GPU/CPU và Scene, bake có thể nhanh hoặc chậm; không đặt kỳ vọng thời gian cố định.

### 8.3. Cấu hình thứ hai — ưu tiên độ mịn

Sau khi **đã lưu kết quả baseline** hoặc ghi thống kê vào bảng:

1. Giữ nguyên **Scene geometry, Materials, Lights, Camera và UV**.
2. Tăng **Lightmap Resolution từ 8 lên 16 texels/unit**.
3. Tăng **Direct Samples từ 32 lên 64**, **Indirect Samples từ 128 lên 256**, giữ các mục khác không đổi để quan sát nhóm thay đổi chất lượng.
4. Bake lại; ghi **số atlas, kích thước texture, thời gian bake, số texel, noise/seam/bóng**.
5. So với baseline trên cùng Camera và màn hình.

Vì ở bước này **đổi cả Resolution và Samples**, bạn chỉ kết luận được **tác động tổng hợp**, chưa biết riêng tham số nào gây thay đổi. Sau khi nhìn thấy khác biệt, thực hiện hai phép thử riêng nếu muốn quy nguyên nhân: **chỉ đổi Resolution** và **chỉ đổi Samples**, mỗi phép so với cùng baseline.

### 8.4. Bảng ghi kết quả

Điền số liệu **đo thực tế của dự án**, không xem các ô trống là kết quả Unity:

| Cấu hình | Resolution (texels/unit) | Direct / Indirect Samples | Lightmaps | Bake time | Nhận xét |
| --- | ---: | --- | --- | --- | --- |
| A: Preview | 8 | 32 / 128 | … | … | UV/seam/noise? |
| B: Quality | 16 | 64 / 256 | … | … | Bóng/góc mịn hơn? |
| C: Chỉ tăng Resolution | 16 | 32 / 128 | … | … | Tác động texel density? |
| D: Chỉ tăng Samples | 8 | 64 / 256 | … | … | Tác động sampling noise? |

Khi chụp ảnh so sánh, tắt/giữ cố định hiệu ứng làm thay đổi perception như Auto Exposure, post-processing, Screen Space AO và dynamic resolution. Một góc phòng sáng hơn do thay exposure **không chứng minh** bake GI đã tốt hơn.

## 9. Kiểm tra UV, atlas và texel density sau bake

### 9.1. Dùng Lighting window / Scene debug view

Khi Bake hoàn thành:

1. Mở Lighting window và xem phần **Baked Lightmaps**/preview theo phiên bản.
2. Chọn một lightmap để xem cách các chart của Mesh được đóng gói.
3. Chọn Wall hoặc Table, kiểm **Scale in Lightmap**, vị trí UV chart và lightmap index tương ứng.
4. Trong **Scene view > Draw Mode/Lighting visualization**, thử **UV Overlap** hoặc chế độ kiểm tra GI/lightmap có sẵn.
5. Kiểm **Occupied Texels**, số atlas và warning về UV overlap khi Lightmapper cung cấp.
6. So cạnh tường, đường seam, mặt lớn và vùng nhận bóng ở Game view sau bake.

**UV Overlap visualization** giúp tìm vùng chart quá gần/chồng nhau, nhưng **không thay** kiểm tra hình học Mesh: tường mỏng, hở seam hay normals sai cũng tạo light leak.

### 9.2. Script đọc kết quả runtime — `LightmapRuntimeAudit.cs`

Tạo `Assets/Scripts/LightmapRuntimeAudit.cs` và gắn vào một Empty GameObject. Script **chỉ đọc dữ liệu sau bake**, không thay Lighting Settings, asset hay texture:

```csharp
using UnityEngine;

public sealed class LightmapRuntimeAudit : MonoBehaviour
{
    [SerializeField] private MeshRenderer[] inspectRenderers;
    [SerializeField] private bool reportOnStart = true;

    private void Start()
    {
        if (reportOnStart)
            ReportLightmaps();
    }

    [ContextMenu("Report Baked Lightmaps")]
    public void ReportLightmaps()
    {
        LightmapData[] maps = LightmapSettings.lightmaps;
        int count = maps != null ? maps.Length : 0;

        Debug.Log(
            "Loaded lightmap count: " + count +
            ", LightmapsMode: " + LightmapSettings.lightmapsMode,
            this);

        for (int i = 0; i < count; i++)
        {
            LightmapData data = maps[i];
            Texture2D color = data != null ? data.lightmapColor : null;
            Texture2D direction = data != null ? data.lightmapDir : null;
            Texture2D mask = data != null ? data.shadowMask : null;

            if (color == null)
            {
                Debug.LogWarning(
                    "Lightmap " + i + " has no color texture.",
                    this);
                continue;
            }

            Debug.Log(
                "Lightmap #" + i +
                " color=" + color.width + "x" + color.height +
                " directional=" + (direction != null) +
                " shadowMask=" + (mask != null),
                this);
        }

        if (inspectRenderers == null)
            return;

        foreach (MeshRenderer renderer in inspectRenderers)
        {
            if (renderer == null)
                continue;

            int index = renderer.lightmapIndex;
            bool assigned = index >= 0 && index < count;
            Vector4 st = renderer.lightmapScaleOffset;

            Debug.Log(
                renderer.name +
                ": index=" + index +
                ", validAtlas=" + assigned +
                ", UVScale=(" + st.x + "," + st.y + ")" +
                ", UVOffset=(" + st.z + "," + st.w + ")",
                renderer);
        }
    }
}
```

Trong Inspector, kéo **Floor, BackWall, Table và Player** vào mảng `Inspect Renderers`. Sau khi bake, nhấn Play hoặc dùng menu ngữ cảnh của Component **Report Baked Lightmaps**.

**Diễn giải:**

- `LightmapSettings.lightmaps` cho biết các lightmap texture đang được Scene/runtime giữ.
- `renderer.lightmapIndex` trỏ tới atlas tương ứng khi MeshRenderer được gán lightmap. Nếu index không hợp lệ, có thể Renderer đang nhận ánh sáng theo cơ chế khác, chưa được bake hoặc không có dữ liệu đã load.
- `renderer.lightmapScaleOffset` mô tả cách biến đổi UV lightmap của Mesh vào vùng atlas tương ứng (**scale x/y, offset z/w**).
- `data.lightmapDir` hoặc `data.shadowMask` có thể null nếu Scene không bake chế độ đó.

**Không dùng script này để kết luận UV không overlap**: một renderer có index hợp lệ vẫn có thể có chart bị chồng hoặc bleed. Script chỉ xác nhận **phân bổ atlas và trạng thái tham chiếu**, còn hình ảnh UV phải xem trong Lighting/Scene debug.

### 9.3. Vì sao Player có thể không có lightmap index?

Player di chuyển không được gán vùng lightmap tĩnh nên `validAtlas=false` **không tự động là lỗi**. Hãy kiểm tra Player dùng **Light Probes/APV** hoặc ánh sáng realtime phù hợp. Ngược lại, một Wall cố định được kỳ vọng nhận lightmap mà index không hợp lệ thì cần xem **Contribute GI, Receive GI, UV, bake và Scene Lighting Data**.

## 10. Chẩn đoán lỗi lightmap theo nguyên nhân

| Triệu chứng | Giả thuyết ưu tiên | Cách kiểm tra/sửa |
| --- | --- | --- |
| Dải sáng xuyên qua mép tường. | Khe hở Mesh, tường một mặt mỏng, normals sai hoặc chart quá sát. | Kiểm geometry trước, rồi UV Overlap/Pack Margin và texel density. |
| Hai mặt ở vị trí khác nhau có mảng sáng giống nhau. | UV lightmap bị overlap hoặc dùng UV chính có mirror/tile. | Kiểm kênh UV thứ hai, Generate Lightmap UVs/reunwrap. |
| Góc phòng có đốm nhiễu nhỏ. | Indirect samples thấp, nguồn sáng nhỏ/emission mạnh, denoise chưa phù hợp. | Kiểm UV/geometry, thử tăng đúng nhóm samples, xem filtering. |
| Bóng tiếp xúc bệt/mờ khối. | Texel density thấp hoặc denoiser quá mạnh. | Tăng Scale in Lightmap ở khu vực chính; chỉnh filtering có kiểm soát. |
| Đường seam khác màu giữa hai mặt gần nhau. | UV seams, chart padding, normals khác, filtering hoặc Lightmap stitching. | Kiểm normals/tangents, atlas, seam stitching nếu pipeline hỗ trợ. |
| Tường tối đen dù Light bật. | Light Baked chưa bake, tường không Contribute/Receive GI, normals sai hoặc dữ liệu bake stale. | Xác minh Renderer, Light Mode, Generate Lighting và Console. |
| Đổi hướng Light lúc Play nhưng bóng không đổi. | Light đã bake, dữ liệu ánh sáng là tĩnh. | Dùng Mixed/Realtime cho tính năng cần thay đổi; thiết kế lại nếu cần. |
| Nhân vật di chuyển tối hơn tường. | Không có Light Probes/APV phù hợp, dynamic light thiếu. | Bố trí và bake probes, kiểm Renderer/Blend/normal. |
| Tăng Resolution gấp đôi làm atlas tăng mạnh. | Diện tích texel tăng xấp xỉ 4 lần, pack padding/atlas cũng đổi. | Giảm density trên props phụ; dùng Scale in Lightmap và atlas hợp lý. |
| Bake rất chậm dù Scene đơn giản. | Samples/Resolution quá cao, quá nhiều GI contributors, CPU/GPU memory hạn. | Thử baseline thấp, xem thống kê Occupied Texels và profiler máy dev. |
| Một mặt lớn có ô vuông/banding. | Compression, UV distortion, texel density thấp hoặc filtering. | So compression on/off, lightmap preview và chất lượng target. |
| Bật AO làm góc phòng quá đen. | AO baked quá mạnh, cộng thêm SSAO realtime. | Giảm mức/độ phủ AO, thử tắt một nguồn AO tại một thời điểm. |
| Lightmap tốt trong Editor nhưng mất khi build. | Lighting Data Asset không đồng bộ, Scene khác, asset tham chiếu lỗi hoặc pipeline setting khác. | Lưu Scene, rebuild đúng target, kiểm Lighting Data, console/build log. |
| Vật thể tĩnh đã di chuyển khi Play nhưng bóng cũ còn. | Baked GI không cập nhật theo chuyển động runtime. | Bỏ GI tĩnh ở vật động, dùng probes/realtime hoặc giải pháp dynamic. |

### 10.1. Ba loại lỗi nhìn giống nhau nhưng cách sửa khác nhau

**Light leaking:** ánh sáng xuất hiện ở vị trí đáng lẽ bị tường chắn. Có thể do UV chart bleeding, nhưng cũng do **mesh hở/backfaces/thickness**. Hãy cô lập bằng Scene tối giản.

**Sampling noise:** các chấm sáng/tối không ổn định trên mảng bề mặt; có thể giảm khi tăng samples và filtering đúng loại.

**Texel aliasing:** bóng jagged/khối lớn do mật độ texel thấp. Tăng samples chưa chắc làm bề mặt sắc hơn; cần **Resolution/Scale in Lightmap** phù hợp.

Không sửa cả ba bằng “Max Lightmap Size = 4096, Samples = 4096”; chi phí có thể tăng mạnh nhưng nguyên nhân chính vẫn còn.

## 11. Tối ưu ánh sáng bake theo thiết bị đích

### 11.1. Tính chi phí toàn hệ thống, không chỉ FPS

Lightmapping đưa một phần công việc về **thời điểm phát triển/bake**, nhưng dữ liệu runtime vẫn có chi phí:

| Ngân sách | Tác động thường thấy |
| --- | --- |
| **Bake time trên máy phát triển** | Bị ảnh hưởng bởi resolution, samples, bounces, độ phức tạp Scene/UV. |
| **VRAM/RAM runtime** | Lightmap color/directional/shadowmask textures, mipmaps, compression, residency. |
| **Build size/patch size** | Số lượng và kích thước texture, độ nén, asset content. |
| **GPU bandwidth/sampling** | Shader lấy mẫu lightmap và dữ liệu hướng, kết hợp vật liệu/lighting. |
| **Tính linh hoạt gameplay** | Đối tượng hoặc Light thay đổi không thể đơn giản dùng kết quả bake cũ. |

**Đừng cho rằng lightmap làm GPU cost luôn bằng 0.** Runtime shader vẫn phải lấy mẫu texture; lightmaps lớn có thể tốn bộ nhớ/bandwidth. Lợi ích thực tế phụ thuộc việc thay thế bao nhiêu real-time lights/shadows, độ phân giải target và nội dung Scene.

### 11.2. Workflow đo A/B

1. Lưu **cùng một Scene/Camera** trước mỗi lần bake.
2. Bake cấu hình baseline, ghi thống kê Lighting: atlas count, resolution, occupied texels, bake duration.
3. Chạy **Development Build** hoặc build phù hợp trên target; kiểm GPU/CPU frame, texture memory, load time.
4. Chỉ đổi **một nhóm tham số**: density, samples, compression, Directional Mode hoặc AO.
5. Bake lại; chụp ảnh ở **cùng vị trí Camera và exposure**, đo lại.
6. Giữ thay đổi chỉ khi lợi ích chất lượng/thời gian/texture memory đáng với chi phí.

Nếu target là mobile, kiểm tra format nén Lightmap của **Build Target**. Một atlas không nén có thể rất lớn dù chất lượng trông đẹp trong Editor; ngược lại compression quá mạnh làm lộ block artifacts trên các bề mặt màu trơn.

## 12. Vòng đời Scene, Prefab và dữ liệu lighting

### 12.1. Lightmap thường phụ thuộc Scene đã bake

Lightmap có các chỉ số atlas/scaleOffset gắn với những Renderer thuộc Scene tại thời điểm bake. Nếu bạn:

- Thêm một Prefab mới sau bake,
- Di chuyển bức tường đã Contribute GI,
- Thay Material/emission hoặc Light,
- Thay đổi cách bố trí Scene, nạp Scene additive,

thì có thể phải **bake lại** hoặc có quy trình quản lý Lighting Data tương ứng. **Một Prefab đặt ở Scene A không mặc nhiên giữ đúng lightmap atlas khi instantiate vào Scene B tại runtime.** Nếu gameplay spawn hàng trăm object động, hãy để chúng nhận Light Probes/realtime thay vì sao chép index lightmap tĩnh.

### 12.2. Lưu dữ liệu và Source Control

- Lưu **Scene** và Lighting Settings Asset trước/sau khi bake.
- Giữ GUID/tệp `.meta` của Model, Material, Lighting Settings Asset, Scene và các Lightmap/Lighting Data Assets theo chính sách lưu dữ liệu dự án.
- Kiểm các file lighting được Unity tạo/tham chiếu có thực sự nằm trong trạng thái nguồn được chia sẻ, không phụ thuộc vào cache cá nhân của một máy.
- Không commit `Library`/GI cache như cách thay thế việc lưu tài nguyên ánh sáng cần thiết; hãy dùng hướng dẫn version control phù hợp dự án.
- Khi xung đột merge Scene và dữ liệu Lighting, cần kiểm thực tế rồi bake lại nếu dữ liệu không còn khớp.

**GI Cache** giúp tăng tốc việc tính lại trong Editor, nhưng không thay thế asset tham chiếu bởi Scene và không phải cơ chế để vận hành ánh sáng runtime trên thiết bị đích.

## 13. Bài tập tự kiểm tra

Giải trước khi đọc phần tự đối chiếu. Các tình huống số là **giả định độc lập**.

### Bài 1 — UV chính và UV lightmap

Một bức tường dùng Base Map lát gạch với UV chính lặp 4 lần theo trục X. Khi bake, Unity báo UV overlap. Có cần bỏ hiệu ứng lặp gạch không, hay nên sửa kênh UV nào?

### Bài 2 — Tính texel density

Một mặt sàn phẳng `5 m × 2 m` được bake với `Lightmap Resolution = 12 texels/unit`, `Scale in Lightmap = 1`, giả sử UV không méo và bỏ qua padding. Ước tính kích thước vùng lightmap và số texel. Nếu tăng resolution lên 24, diện tích tăng theo tỉ lệ nào?

### Bài 3 — Max Lightmap Size

Một người đổi Max Lightmap Size từ 1024 lên 2048, giữ Lightmap Resolution và Scale in Lightmap như cũ, rồi nói “mỗi object sẽ nét gấp đôi”. Lập luận đó đúng hay sai? Vì sao?

### Bài 4 — Noise hay UV bleed?

Ở góc phòng có một **dải sáng đi xuyên qua đường nối hai tường**. Sau khi tăng Indirect Samples từ 128 lên 512, dải sáng không đổi. Bạn sẽ kiểm tra tối thiểu bốn yếu tố nào tiếp theo?

### Bài 5 — Chiếu sáng đối tượng động

Player có SkinnedMeshRenderer di chuyển trong phòng lightmap, nhưng không nhận ánh sáng mềm như tường. Có nên đánh dấu Player Contribute GI và bake vào atlas tại vị trí ban đầu không? Đề xuất giải pháp.

### Bài 6 — Chọn Light Mode

Một đèn bàn đặt cố định, không bật/tắt trong gameplay; một đèn pin luôn xoay theo Player. Đâu là ứng viên Baked, đâu là Realtime/Mixed theo mục tiêu gameplay? Điều gì xảy ra nếu tắt một Baked Light trong Play Mode?

### Bài 7 — Ước tính RAM texture

Giả định lightmap là một RGBA32 texture chưa nén, không mipmap: tính dữ liệu thô của **1024 × 1024** và **2048 × 2048**. Có thể coi đây là tổng RAM thực của cả Lighting Data không?

### Bài 8 — Hành động sau thay đổi Scene

Một nhóm chỉnh chiều cao tường, thêm cửa và thay màu Emission của Material sau khi đã bake. Scene view vẫn có ánh sáng cũ. Cần thực hiện bước nào để có kết quả tin cậy trước khi build?

### Bài 9 — Điều chỉnh một biến

Bạn tăng đồng thời Resolution, Direct Samples, AO và Max Bounces. Bake đẹp hơn nhưng lâu gấp năm. Có thể khẳng định tham số nào gây chi phí lớn nhất không? Thiết kế phép thử để phân biệt.

### Bài 10 — Công cụ kiểm tra

Script báo Wall có `lightmapIndex=0` và Player có `lightmapIndex=-1`. Có được kết luận Wall chắc chắn không có light bleeding và Player chắc chắn bị thiếu ánh sáng không? Nêu công cụ/thiết lập cần kiểm thêm.

### Tự đối chiếu

1. **Bài 1:** Không cần bỏ tile của Base Map. Sửa/tạo **kênh UV thứ hai cho lightmap** với chart không overlap và padding đủ.
2. **Bài 2:** Xấp xỉ **60 × 24 = 1.440 texel**. Tăng lên 24 texels/unit cho **120 × 48 = 5.760 texel**, diện tích gấp **4 lần**.
3. **Bài 3:** Sai. Max Size cho phép atlas lớn hơn, không tự tăng texel density; Resolution và Scale in Lightmap mới điều khiển phân bổ chi tiết chính.
4. **Bài 4:** Kiểm UV overlap/Pack Margin, geometry hở hoặc backfaces, normals, Light/Shadow settings, nguồn emissive/mesh thickness và atlas filtering. Nếu cấu trúc sai, tăng samples không chữa được.
5. **Bài 5:** Không nên bake Player di chuyển như hình học tĩnh. Dùng Light Probes/APV phù hợp và Realtime/Mixed Light khi cần chiếu sáng/bóng động.
6. **Bài 6:** Đèn bàn là ứng viên Baked, đèn pin cần realtime/mixed theo yêu cầu; tắt Baked Light không xóa dữ liệu đã bake trên bề mặt.
7. **Bài 7:** **4 MiB** và **16 MiB**. Không; format, mipmap, directional/shadowmask, compression và metadata còn có thêm chi phí.
8. **Bài 8:** Kiểm Geometry/UV/GI flags, cập nhật Lighting Settings, **Generate Lighting/bake lại**, lưu Scene và dữ liệu ánh sáng mới trước khi build.
9. **Bài 9:** Không. Quay về baseline, lần lượt thử chỉ đổi Resolution, chỉ đổi Samples, chỉ đổi AO, chỉ đổi Bounces; giữ những yếu tố còn lại giống nhau và ghi bake time/chất lượng.
10. **Bài 10:** Không. Index chỉ phản ánh tham chiếu atlas; xem UV Overlap, lightmap preview và hình ảnh để kiểm bleed. Player có thể nhận Light Probes/Realtime đúng thiết kế mà không có lightmap index.

## 14. Checklist trước khi chốt ánh sáng bake

- [ ] Đã xác định **Unity version, render pipeline, Build Target và Lighting Settings Asset** đúng Scene.
- [ ] Mesh/Material/Normals/Transform ổn định trước bake, không còn khe hở hình học ngoài ý muốn.
- [ ] Chọn đúng Light **Baked/Mixed/Realtime** theo trạng thái gameplay, không kỳ vọng đèn bake đổi thời gian thực.
- [ ] Bật **Contribute GI** và **Receive GI = Lightmaps** cho Mesh tĩnh thực sự cần chiếm atlas.
- [ ] Vật thể động có **Light Probes/APV và realtime lighting** theo thiết kế, không phụ thuộc lightmap tĩnh.
- [ ] Kênh UV thứ hai hợp lệ: chart không overlap, trong miền phù hợp, padding đủ và tỉ lệ texel hợp lý.
- [ ] Đã kiểm **Generate Lightmap UVs**, UV Overlap visualization và lightmap atlas sau bake.
- [ ] Lightmap Resolution, Scale in Lightmap, Max Lightmap Size và Padding được hiểu riêng, không chỉnh như một tham số duy nhất.
- [ ] Direct/Indirect/Environment Samples và Bounces được chọn theo noise thực tế, không tăng vô hạn.
- [ ] Denoise, Ambient Occlusion và Compression không gây bệt bóng, góc quá tối hoặc block artifacts.
- [ ] Có thống kê bake time, số atlas, occupied texels, dung lượng và hình ảnh baseline.
- [ ] So A/B **mỗi lần một biến** với cùng Camera, exposure, render scale và Scene.
- [ ] Scene, Lighting Data Asset, Lightmap texture và `.meta` cần thiết đã được lưu/chia sẻ đúng cách.
- [ ] Script/đo đạc chỉ đọc kết quả bake khi cần; không sửa trực tiếp runtime lightmap index để che lỗi UV.
- [ ] Đã kiểm ánh sáng trên **build thiết bị đích**, bao gồm RAM/VRAM và tương tác với shadow/post-processing.

## 15. Tài liệu tham khảo và ghi nhớ

Các tài liệu Unity chính thức nên đối chiếu theo **đúng Editor/render pipeline version của dự án**:

- [Unity Manual — Generating lightmap UVs](https://docs.unity3d.com/Manual/LightingGiUvs-GeneratingLightmappingUVs.html): quy tắc UV, chart, pack margin và sinh UV tự động.
- [Unity Manual — Lightmap UV troubleshooting](https://docs.unity3d.com/Manual/LightingGiUVs-Troubleshooting.html): UV overlap, padding, artifact và cách kiểm tra.
- [Unity Manual — Lighting Settings Asset](https://docs.unity3d.com/Manual/class-LightingSettings.html): Lightmap Resolution, Max Size, samples, filtering và compression.
- [Unity Manual — The Progressive Lightmapper](https://docs.unity3d.com/Manual/progressive-lightmapper.html): quá trình bake và điều kiện dữ liệu UV.
- [Unity Scripting API — LightmapSettings](https://docs.unity3d.com/ScriptReference/LightmapSettings.html): truy cập lightmap runtime.
- [Unity Scripting API — Renderer.lightmapIndex](https://docs.unity3d.com/ScriptReference/Renderer-lightmapIndex.html): cách Renderer tham chiếu atlas.
- [Unity Scripting API — ReceiveGI](https://docs.unity3d.com/ScriptReference/ReceiveGI.html): phân biệt Lightmaps và Light Probes.

**Ghi nhớ:** **Lightmap là dữ liệu chiếu sáng được tính trước cho bề mặt tĩnh**; **UV lightmap quyết định vùng nào của Mesh được ánh xạ tới texel nào**; **Resolution/Scale quyết định mức chi tiết**, còn **samples/denoising tác động tới độ nhiễu**. Một kết quả bake tốt cần đúng hình học, UV không overlap, ánh sáng có mục đích, chất lượng mẫu vừa đủ và bộ nhớ phù hợp nền tảng.

Trong GAME_UNITY, cách làm đáng tin cậy là **chuẩn bị Scene và UV → bake baseline nhanh → xem lightmap/UV warning → đổi từng tham số → bake lại → kiểm trên build thiết bị đích**. Khi giữ quy trình này, ánh sáng trong Scene vừa ổn định về hình ảnh, vừa có thời gian bake và chi phí texture phù hợp với quy mô trò chơi.
