# Quản lý dung lượng texture, mesh, animation và audio trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Một trò chơi có thể đạt FPS tốt trong Editor nhưng bị hệ điều hành đóng trên điện thoại khi tải scene mới: nguyên nhân đôi khi không phải thuật toán chậm mà là **quá nhiều dữ liệu cùng tồn tại trong bộ nhớ**.

Bài thuộc chương **Bộ nhớ và tải**, tập trung vào bốn nhóm tài nguyên phổ biến: **texture, mesh, animation và audio**. Mục tiêu không phải chỉ nén file nhỏ nhất trên đĩa mà là quản lý đúng **dung lượng đã giải nén hoặc đang resident**, chi phí tải/giải mã và **vòng đời tham chiếu** của các asset.

Sau bài, bạn có thể:

1. Phân biệt **dung lượng file trên đĩa**, bộ nhớ **managed heap**, **native memory**, **graphics/texture memory** và bộ đệm tải.
2. Đọc số liệu Memory Profiler theo **snapshot, loại object, nguồn tham chiếu và thời điểm tải**.
3. Ước lượng dung lượng texture theo resolution, pixel/compression format và mipmaps; tránh nhầm kích thước PNG/JPEG với dung lượng runtime.
4. Lựa chọn compression, Read/Write, mipmaps và texture streaming theo mục đích, chất lượng và nền tảng.
5. Tính gần đúng bộ nhớ mesh từ **vertex attributes, vertex count, index count và index format**.
6. Quản lý animation clips, rig/bone và dữ liệu chuyển động mà không bỏ qua tác động đến độ chính xác gameplay.
7. Chọn chế độ nạp audio **Decompress On Load, Compressed In Memory, Streaming** theo thời lượng và tần suất sử dụng.
8. Giải thích vì sao **gỡ scene không luôn làm mọi asset biến mất khỏi bộ nhớ**, đặc biệt với Addressables, shared dependencies và reference còn sống.
9. Viết tiện ích C# báo cáo bộ nhớ của các asset được theo dõi và ví dụ quản lý lifetime một asset tải bằng Addressables.
10. Đánh giá peak memory khi chuyển scene, lập ma trận kiểm thử và đưa ra quyết định dựa trên player build.

## 1. Bài toán không chỉ là “file quá lớn”

Giả sử game có hai scene, `Forest` và `Arena`. `Forest` dùng nhiều texture 2K, hàng chục mesh cây, animation của NPC và ambient audio. Khi người chơi qua `Arena`, game tải thêm asset của map mới nhưng một số texture cũ vẫn còn trong bộ nhớ.

Hậu quả có thể là:

- **Peak memory cao trong lúc chuyển scene**, dù từng scene riêng lẻ đều vừa ngân sách.
- **Tải đột ngột gây giật** vì cần giải nén texture/audio hoặc dựng animation/mesh.
- **Tăng native hoặc graphics memory** mà tổng số `GC.Alloc` trong Profiler gần như không thay đổi.
- **Bộ nhớ không giảm sau unload** do còn reference, Addressables handles, shared bundles, pooling hoặc cache.
- **App bị OS kill** trên thiết bị RAM thấp mà không có `OutOfMemoryException` C# rõ ràng.

### Năm câu cần trả lời

1. **Cái gì chiếm bộ nhớ?** Texture, mesh, animation, audio, render textures, engine allocations hay managed data?
2. **Nằm ở đâu?** CPU-side native/managed, GPU/graphics, hoặc vùng chia sẻ tùy thiết bị?
3. **Tồn tại lúc nào?** Menu, gameplay, chuyển scene, sau khi gỡ scene, sau 10 phút chơi?
4. **Ai giữ reference?** Scene object, prefab, static field, cache, Addressables handle, SpriteAtlas, AudioSource?
5. **Giảm bộ nhớ sẽ đánh đổi điều gì?** Độ nét, thời gian giải mã, độ trễ tải, CPU, GPU bandwidth hay popping?

Không có một quy tắc “mọi asset càng nén càng tốt”. Với game thực tế, mục tiêu là đạt **chất lượng và thời gian tải đủ tốt trong ngân sách RAM/GPU của thiết bị đích**.

## 2. Những loại dung lượng phải phân biệt

| Thuật ngữ | Nghĩa | Sai lầm hay gặp |
| --- | --- | --- |
| **Source file size** | Kích thước PNG, FBX, WAV… trong source project | Đồng nhất với RAM của Player |
| **Build/download size** | Dung lượng asset đã được đóng gói/nén vào build, bundle | Tưởng build nhỏ thì runtime cũng ít RAM |
| **Managed heap** | Bộ nhớ đối tượng C# do GC quản lý | Tưởng `GC.Collect` giải phóng được mọi texture GPU |
| **Native Unity memory** | Bộ nhớ engine cấp cho Unity objects và buffers | Chỉ nhìn managed GC rồi kết luận scene nhẹ |
| **Graphics/GPU memory** | Texture, vertex/index buffers, render targets và dữ liệu GPU-related | Cộng tùy tiện tất cả số native+GPU thành một tổng không double-count |
| **Reserved vs allocated** | Vùng engine đã giữ lại so với phần đang dùng; cách phân loại tùy profiler | Thấy reserved không giảm liền kết luận leak |
| **Resident vs committed** | Dữ liệu thực sự đang nằm trong một bộ nhớ/tầng cache so với vùng đã đặt chỗ | Cho rằng mọi platform đếm resident theo một cách |
| **Peak memory** | Đỉnh sử dụng trong một khoảng thời gian | Chỉ đo khi scene đã ổn định mà bỏ qua loading peak |

Unity có nhiều vùng cấp phát native, GPU API và loại thiết bị; mobile có thể dùng **unified memory** còn PC thường có VRAM riêng. Công cụ thống kê có thể báo các tập dữ liệu **chồng lấp** hoặc mức ước lượng, nên không cộng các dòng nếu chưa hiểu phạm vi của chúng.

### File nén nhỏ không chứng minh runtime nhỏ

Một texture PNG có thể chỉ 2 MiB trên đĩa, nhưng sau import và khi GPU dùng định dạng RGBA32 ở 2048×2048, **chỉ level mip 0** đã cần khoảng 16 MiB. Nếu có mipmaps, tổng footprint của chuỗi mip lớn hơn nữa.

Ngược lại, một asset audio streaming có thể có file nhiều chục MiB nhưng không nhất thiết nạp toàn bộ PCM vào bộ nhớ cùng lúc. Nó trả giá bằng I/O, decoder và buffer.

**Kết luận:** khi tối ưu, cần ghi rõ **đơn vị và lớp bộ nhớ** cho mọi con số.

## 3. Lập ngân sách bộ nhớ theo scene và vòng đời

Trước khi đổi import settings, cần chọn **thiết bị thấp nhất mà game thực sự hỗ trợ** và xác định điều kiện nặng nhất.

Một bảng ngân sách kiểm thử có thể gồm:

| Thời điểm | Texture | Mesh | Animation | Audio | Thành phần khác cần quan sát |
| --- | --- | --- | --- | --- | --- |
| Menu | Background, UI sprites, icon | UI geometry | Menu animation | Theme music | Fonts, shader variants |
| Forest active | Terrain, cây, foliage | Cây, đá, NPC | NPC + player clips | Music, ambience, SFX bank | Physics, scene objects, shadows |
| Forest → Arena | **Forest + Arena cùng tồn tại tạm** | Hai scene/chung assets | Player + enemy | Crossfade music, audio banks | Loading buffers, temporary allocations |
| Arena ổn định | Arena textures | Arena props | Combat clips | Combat music, SFX | Render textures, pooled enemies |
| Trở lại Menu | Menu + cache còn sống | Prefab pools còn giữ | Animator refs còn sống | Music/UI | Addressables handles, static managers |

Đây là **bảng truy tìm nguyên nhân**, không phải yêu cầu tất cả asset ở mỗi ô phải resident. Chỉ khi đo snapshot mới biết asset nào thực sự còn được giữ.

### Dự trù peak, không chỉ steady-state

Một kế hoạch memory budget nên có **headroom**, ví dụ dành phần trống cho:

- Hệ điều hành/driver, render targets và resource chưa đếm được đầy đủ.
- Buffer tạm khi tải/giải nén/serialize.
- Scene chuyển tiếp có giai đoạn hai bộ asset cùng tồn tại.
- Asset tải muộn do UI, audio crossfade, texture mip requests hoặc camera mới xuất hiện.
- Thiết bị có RAM/VRAM thấp và hoạt động nhiều ứng dụng nền.

Không đưa ra một tỷ lệ headroom cố định cho mọi thiết bị; dùng **ngưỡng đo được trên phần cứng mục tiêu** và chính sách OS tương ứng.

## 4. Texture: resolution, format và mipmaps

Texture là một nguồn chiếm bộ nhớ lớn, đặc biệt với material PBR, terrain, UI và VFX.

### Ước lượng texture không nén

Với texture `W×H` và `B` byte/pixel:

\[
M_{\text{level 0}}=W\times H\times B
\]

Ví dụ **RGBA32** (4 byte/pixel), 2048×2048:

\[
M_0 = 2048\times2048\times4
=16\,777\,216\text{ byte}=16\text{ MiB}
\]

Đây là **dữ liệu level 0** theo định dạng RGBA32, không bao gồm mipmaps, alignment, API overhead, CPU copies hoặc render targets.

### Chuỗi mipmap tăng bao nhiêu?

Với mip chain đầy đủ, mỗi chiều giảm một nửa:

\[
M_{\text{mips}}\approx M_0
\left(1+\frac14+\frac1{16}+\dots\right)
\approx\frac43 M_0
\]

Vậy texture RGBA32 2048² có đủ mipmaps khoảng:

\[
16\times\frac43 \approx21{,}33\text{ MiB}
\]

Tỷ lệ **4/3 là xấp xỉ** rất tốt cho texture lớn, kích thước dạng lũy thừa của 2. Với các định dạng block-compressed, mip rất nhỏ có overhead do block tối thiểu; memory alignment và runtime implementation cũng có thể làm số liệu khác.

### Compression trên GPU

Một số ví dụ minh họa:

| Format giả định | Mức dữ liệu level 0 cho 2048² | Có đủ mipmaps (ước tính) | Lưu ý |
| --- | ---: | ---: | --- |
| **RGBA32** (32 bpp) | 16 MiB | ~21,33 MiB | Không block-compressed |
| **BC7** (8 bpp) | 4 MiB | ~5,33 MiB | Phổ biến trên một số target desktop; cần hỗ trợ |
| **BC1** (4 bpp) | 2 MiB | ~2,67 MiB | Hạn chế biểu diễn alpha/chất lượng |
| **ASTC 4×4** (8 bpp) | 4 MiB | ~5,33 MiB | Thường dùng cho target mobile hỗ trợ ASTC |
| **ASTC 8×8** (2 bpp) | 1 MiB | ~1,33 MiB | Nhẹ hơn nhưng nhiều texture mất chi tiết |

Các giá trị được tính từ **bit rate lý thuyết của định dạng**, không phải số liệu Unity Profiler thực đo; kích thước block, mip chain, packing và phần cứng có thể làm thực tế khác. Chọn định dạng dựa trên **platform override và GPU hỗ trợ**, không ép BC7 lên một điện thoại không hỗ trợ.

### Tác động lên hình ảnh

Một texture 2K được giảm xuống 1K có diện tích pixel bằng **1/4**. Nếu format/mip policy giữ nguyên, dữ liệu level 0 cũng thường giảm khoảng **4 lần**. Nhưng điều đó không tự bảo đảm người chơi không nhận ra khác biệt:

- Tấm biển có chữ nhỏ cần độ nét cao.
- Normal map nén sai có thể làm vật liệu nổi artifact.
- UI sprite lớn có thể không cần mipmaps theo chính sách.
- Texture dùng cho mask/data không nên tùy tiện đổi sRGB/linear data type.
- Alpha cutout trên foliage ảnh hưởng hình dạng lá và bóng, kể cả khi texture nhìn “khá giống”.

**Cần so ảnh trên target quality/resolution**, không chỉ đổi Max Size rồi xem số MiB.

## 5. Import texture đúng: read/write, mip streaming và nhóm atlas

Với mỗi texture, mở Import Settings và kiểm tra:

| Thiết lập | Khi nào hữu ích | Chi phí/lưu ý |
| --- | --- | --- |
| **Max Size** | Giới hạn resolution runtime theo platform | Giảm chi tiết; cần xem kích thước sử dụng thực |
| **Compression/Format** | Chọn block format phù hợp GPU và loại map | Có artifact, yêu cầu phần cứng và decode support |
| **Mip Maps** | Texture được lấy mẫu ở nhiều kích thước trên màn hình | Tăng tổng dữ liệu, giảm aliasing và sampling không cần độ phân giải cao |
| **Streaming Mip Maps** | Texture ở môi trường 3D thay đổi kích thước theo camera | Yêu cầu cấu hình streaming/quality/budget, không áp dụng cho mọi texture |
| **Read/Write Enabled** | Cần truy cập pixel CPU qua API thích hợp | Có thể giữ thêm CPU-side copy; nên tắt khi không dùng |
| **Texture Type** | Default, Normal Map, Sprite, v.v. | Ảnh hưởng import pipeline, định dạng và cách shader dùng |
| **Platform Override** | Chọn format/Max Size cho Android/iOS/desktop | Không phải mọi platform có cùng codec/VRAM |
| **Filter/Aniso** | Chất lượng sampling xa/góc nghiêng | Có tác động đến chất lượng, bandwidth/texture sampling |

### Khi nào cần Read/Write?

Ví dụ runtime cần gọi `Texture2D.GetPixels`, `GetPixel` hoặc sửa pixel trên CPU. Nếu chỉ gán texture vào `Material` và shader sử dụng trên GPU, thông thường **không cần CPU readability**.

Giữ `Read/Write Enabled` không cần thiết có thể tạo **thêm bản dữ liệu phía CPU** hoặc overhead do engine duy trì khả năng đọc. Tắt Read/Write trên texture và mesh lớn **sau khi xác nhận mọi hệ thật sự không đọc CPU**: ví dụ một công cụ procedural map hoặc plugin giải mã ảnh runtime có thể cần.

**Không kết luận** rằng tắt Read/Write giảm đúng bằng “một bản VRAM” trong mọi dự án. Cần snapshot trên platform vì layout/copy/allocation phụ thuộc Unity version và API.

### Texture mipmap streaming

Texture streaming cho phép engine quản lý **mip levels cần resident** theo nhu cầu hiển thị và ngân sách cấu hình. Nó có thể giảm footprint texture đang resident khi rất nhiều texture không cần mip độ nét tối đa cùng lúc.

Cần phân biệt:

- `Mipmaps Enabled`: asset có các cấp độ chi tiết texture.
- `Streaming Mip Maps`: hệ quản lý mức mip đang dùng/được nạp khi được hỗ trợ và cấu hình.
- **Streaming Budget**: giới hạn ngân sách tương đối hệ thống theo cấu hình, không phải cam kết “mọi scene luôn vừa RAM”.
- **Texture Request**: camera/FOV/renderer và vật thể có thể làm yêu cầu mip cao hơn.
- **Loading hitches**: chuyển camera rất nhanh có thể khiến engine phải nạp mip còn thiếu; đo I/O và texture quality.

Không bật streaming cho tất cả texture mà không kiểm tra UI, camera teleport, sprite atlas, render textures và texture types được hỗ trợ.

### Atlas/arrays không tự giảm tổng pixel

SpriteAtlas có thể giảm texture swaps hoặc số texture binds khi UI/gameplay phù hợp. Tuy nhiên, atlas vẫn có các pixel, padding, mipmap footprint, đôi khi giữ **cả atlas lớn** chỉ vì một sprite nhỏ được sử dụng. Texture arrays cũng cần tầng/format nhất quán; không phải cách nén ma thuật.

Hãy đánh giá:

1. **Tập asset nào cùng xuất hiện** trong một scene?
2. Có đang giữ cả atlas từ menu và atlas từ gameplay do reference không?
3. Asset có được chia nhóm theo lifetime hay các nhóm sử dụng lẫn nhau?
4. Atlas lớn có gây peak khi chuyển scene không?
5. Có cải thiện render submission đủ để chấp nhận memory tradeoff không?

## 6. Mesh: vertex buffer và index buffer mới là dữ liệu chính

Không thể ước lượng mesh memory chỉ bằng số lượng tam giác. Dữ liệu của một vertex có thể gồm:

- Position: thường 3 × float32 = **12 byte**.
- Normal: nếu float32 × 3 = **12 byte**.
- Tangent: nếu float32 × 4 = **16 byte**.
- UV0: nếu float32 × 2 = **8 byte**.
- Vertex Color: nếu RGBA8 = **4 byte**.
- Additional UVs, bone weights, blend shapes và các custom vertex streams.

Tổng vertex bytes phụ thuộc **vertex attribute format và packing thực tế**. Unity/asset pipeline có thể dùng half float, normalized integer hoặc cấu trúc buffer khác; 12+12+16+8 không phải một layout bắt buộc của mọi mesh.

### Ví dụ 100.000 vertices và 150.000 triangles

Giả sử mesh có các stream float32:

\[
B_{\text{vertex}}=12+12+16+8=48\text{ byte/vertex}
\]

\[
M_{\text{vertex}}\approx100\,000\times48
=4\,800\,000\text{ byte}\approx4{,}58\text{ MiB}
\]

Giả sử 150.000 tam giác và mỗi tam giác có 3 index:

\[
N_{\text{indices}}=150\,000\times3=450\,000
\]

Mesh có 100.000 vertices khác nhau vượt phạm vi **16-bit index** thông thường (tối đa 65.535 giá trị index); nếu dùng **UInt32**, index buffer:

\[
M_{\text{index}}\approx450\,000\times4
=1\,800\,000\text{ byte}\approx1{,}72\text{ MiB}
\]

Tổng cơ sở:

\[
M_{\text{mesh}}\approx
4\,800\,000+1\,800\,000=
6\,600\,000\text{ byte}\approx6{,}29\text{ MiB}
\]

Đây là **ước lượng vertex+index buffers**. Chưa tính mesh metadata, submeshes, skinning, blend shapes, CPU copies, staging và engine/driver allocation.

### Tại sao có mesh ít tam giác mà nhiều vertices?

Một vị trí hình học có thể phải tách thành **nhiều vertex entries** ở:

- UV seams.
- Hard normals hoặc smoothing groups.
- Material/submesh boundaries.
- Vertex color discontinuities.
- Tangents khác do normal mapping.

Do đó “giảm 50% triangle count” chưa chắc giảm 50% vertex buffer. Hãy đọc **vertex count sau import**, không chỉ nhìn số mặt polygon trong phần mềm 3D.

## 7. Nhập mesh và quản lý mesh runtime

| Quyết định | Có thể tiết kiệm | Rủi ro cần test |
| --- | --- | --- |
| **Model mesh compression** | Dữ liệu geometry/build và có thể các stream liên quan | Mất độ chính xác vị trí, normal/UV artifact |
| **Read/Write Enabled Off** | Tránh giữ dữ liệu CPU khi chỉ cần GPU rendering | API runtime không thể đọc/sửa mesh theo cách cũ |
| **Giảm vertex attributes** | Giảm buffer/stream không được shader sử dụng | Shader thiếu tangent/UV/Color hoặc skin weights |
| **Mesh LOD** | Giảm vertices/indices của renderer dùng khi xa | Tăng số mesh assets được tải; popping giữa mức |
| **HLOD/merge clusters** | Giảm renderer/draw overhead ở xa | Thêm data/texture đại diện và complexity |
| **Bỏ submeshes không cần** | Có thể giảm draw submission/material setup | Phải giữ material mapping đúng |
| **Shared mesh thay vì clone** | Tránh tạo instance mesh mới cho từng object | Không sửa mesh shared nếu muốn thay đổi từng object |
| **Static batching** | Giảm một số chi phí render submission | Có thể tăng memory do geometry duplication |

### `mesh` và `sharedMesh` khác nhau trong quản lý lifetime

Ví dụ runtime code dùng `meshFilter.mesh` khi muốn sửa một mesh riêng cho object có thể khiến Unity tạo một **instance/copy** của mesh được chia sẻ tùy ngữ cảnh. Trong scene có hàng trăm object, việc tạo các bản clone không cần thiết sẽ làm bộ nhớ tăng.

- Dùng `sharedMesh` khi **chỉ đọc/tham chiếu** asset chung và không định sửa nó.
- Chỉ tạo mesh riêng nếu thực sự cần biến dạng/đổi vertices cho từng instance.
- Mesh runtime do script tạo bằng `new Mesh()` cần **ownership và cleanup** phù hợp; không kỳ vọng tự mất ngay khi scene reload nếu còn reference.
- Với procedural mesh, cân nhắc tái sử dụng buffer thay vì tạo mới mỗi frame; đo `GC.Alloc` và native buffers.

**Cẩn thận:** sửa `sharedMesh.vertices` hoặc các thuộc tính của shared mesh có thể ảnh hưởng **mọi object dùng chung** hoặc asset trong Editor. Khi cần biến dạng riêng, dùng một mesh instance rõ quyền sở hữu.

### Animation/skinning làm mesh phức tạp hơn

`SkinnedMeshRenderer` có bone weights/indices và có thể có blend shape delta data. Số bone influences, mesh LOD và blend shape count có thể tác động đến GPU/CPU skinning và memory. Giảm một stream chỉ vì “không nhìn thấy” có thể phá skinning của animation clip.

## 8. Animation: clip curves, rig, keyframes và bộ nhớ

Animation memory không thể ước lượng đáng tin chỉ từ “10 clip × 5 giây”. Một clip có thể chứa:

- Transform position/rotation/scale curves.
- Humanoid muscle curves hoặc Generic animation transform paths.
- Animation events.
- Blend shape animation curves.
- Custom animated properties.
- Hàng nghìn keyframes theo cách import/resampling/compression.
- Nội dung phụ thuộc skeleton/avatar và các asset animation khác.

### Dữ liệu clip khác trạng thái Animator

| Tầng | Chiếm/tác động bộ nhớ | Cách tối ưu |
| --- | --- | --- |
| **AnimationClip asset** | Curves, keys, events, binding metadata | Key reduction/compression, bỏ curves không cần |
| **Avatar/rig** | Skeleton mapping và avatar data | Chọn rig đúng, tối ưu GameObject hierarchy khi phù hợp |
| **Animator Controller** | State machine, transitions, blend trees | Tránh graph/cấu trúc không dùng; tổ chức reuse |
| **Skinned mesh** | Bone weights, blend shapes, skinning buffers | Chọn mesh LOD/weight count hợp lý |
| **Runtime animation state** | Buffers, evaluated poses, per-instance data | Giảm số Animator active/độ phức tạp khi xa |

### Quy tắc tối ưu có ý nghĩa

1. Kiểm tra **animation import clip settings**: clip có cần resampling và keyframe density cao như hiện tại không?
2. Thử **animation compression/key reduction** theo mức cho phép của phiên bản Unity và asset.
3. Giữ chuyển động quan trọng cho gameplay: attack wind-up, animation events, chân tiếp đất, root motion.
4. Xóa track/curve không dùng chỉ khi chắc chắn hệ animation, IK và gameplay không phụ thuộc.
5. Với NPC xa, cân nhắc **Animator culling mode** hoặc giảm animation update theo hệ thống hỗ trợ — nó tiết kiệm work runtime hơn là tự làm asset clip biến mất khỏi RAM.
6. Khi nhiều NPC dùng cùng `AnimationClip`, tránh tạo asset clip clone riêng nếu không có mục đích.
7. Nếu thay rig từ Humanoid sang Generic, đo cả **tương thích animation, CPU, bộ nhớ và chất lượng retargeting**.

**Tại sao giảm keyframes phải kiểm thử bằng hành vi?** Một cử động tấn công nhanh có thể cần key gần sát nhau để giữ timing hit frame. Giảm key quá mạnh có thể làm tay xuyên vũ khí, lệch root motion hoặc animation event không còn khớp với collider.

### Không có công thức “M MiB/giây animation” chung

Dung lượng clip phụ thuộc số curve, kiểu dữ liệu, compression, import backend và platform. **Đo từng clip bằng Memory Profiler/runtime profiler** và so snapshot trước/sau compression. Đừng suy dung lượng animation bằng thời lượng phát như PCM audio.

## 9. Audio: decoded PCM, compressed data và streaming

Audio có tradeoff rất rõ giữa **RAM, CPU giải mã, I/O và độ trễ phát**.

### Ước lượng PCM

Với PCM 16-bit:

\[
M=T_\text{seconds}\times f_\text{samples/sec}
\times C_\text{channels}\times B_\text{bytes/sample}
\]

Ví dụ một bản nhạc **120 giây, 48 kHz, stereo, 16-bit**:

\[
M=120\times48\,000\times2\times2
=23\,040\,000\text{ byte}
\approx21{,}97\text{ MiB}
\]

Năm bản nhạc như vậy nếu đều **được giữ đầy đủ PCM decoded** có thể cần khoảng:

\[
5\times21{,}97\approx109{,}86\text{ MiB}
\]

Đó là **dữ liệu mẫu âm thanh PCM lý thuyết**, chưa tính clip metadata, audio engine buffers và overhead. Nếu file nguồn nén, kích thước trên đĩa có thể thấp hơn nhiều nhưng không phải công thức RAM runtime.

### Audio Import: ba chế độ Load Type

| Load Type | Cách dùng điển hình | Tradeoff |
| --- | --- | --- |
| **Decompress On Load** | SFX ngắn cần phản hồi nhanh, được phát thường xuyên | Nạp/giải nén dữ liệu PCM, tốn RAM với clip dài |
| **Compressed In Memory** | Clip có thời lượng vừa/phù hợp codec, cân đối RAM/CPU | Có chi phí decode khi phát; tùy codec/platform |
| **Streaming** | Nhạc nền/ambience dài | Ít cần giữ cả clip decoded, nhưng tốn I/O, decoder và buffers |

Tên/khả năng định dạng nén thay đổi theo Unity version và platform. Phải thử `Compression Format`, quality và sample rate trên thiết bị thực; không giả định streaming **luôn** ít CPU hoặc **luôn** nạp kịp khi bạn bấm phát.

### Chọn cách nạp theo loại clip

| Tài nguyên | Ví dụ | Policy thử nghiệm |
| --- | --- | --- |
| UI click | 0,08 giây, phát rất thường | Decompress On Load, ngân sách nhỏ |
| Gunshot SFX | 0,5 giây, nhiều variant | Chuẩn bị các variant cần dùng, hạn chế clone |
| Footsteps | Nhiều clip ngắn | Group theo surface/level, tải khi cần |
| Voice line | 5–20 giây, phát theo cutscene | Cân nhắc nén theo số lượng và độ trễ chấp nhận |
| Music exploration | 2 phút, stereo | Thường cân nhắc Streaming, preload trước transition |
| Ambience dài | 3–5 phút | Streaming hoặc dạng loop tối ưu, đo I/O |

### Preload và load state

Khi tắt **Preload Audio Data** (hoặc load theo cơ chế riêng), có thể cần gọi `AudioClip.LoadAudioData()` ở thời điểm chuẩn bị. Không giả định phương thức trả về nghĩa là **clip chắc chắn đã sẵn sàng phát tức thì** trong mọi tình huống load background; kiểm tra `AudioClip.loadState` và hợp đồng AudioClip/API của phiên bản.

`AudioClip.UnloadAudioData()` có thể dùng để giải phóng audio data cho clip thích hợp khi không còn cần, nhưng **không phải cơ chế destroy mọi reference tới AudioClip**; đừng gọi với clip đang phát hoặc sắp phát mà không có chính sách rõ.

### AudioSource và audio clip là hai thứ khác nhau

Nhiều `AudioSource` cùng dùng một `AudioClip` **không đồng nghĩa mỗi source giữ một bản PCM đầy đủ riêng biệt**; audio engine có voice/mixer buffers riêng, còn asset có cơ chế shared data. Muốn tính chi phí thật, kiểm tra Audio Profiler + Memory Profiler.

Một bản nhạc được crossfade bởi hai AudioSource có thể cần hai audio streams/decode đồng thời trong cửa sổ fade. Đừng kết luận “chỉ hai AudioSource nên bộ nhớ nhỏ” khi hai clip 2 phút đều đang Decompress On Load.

## 10. Bài toán ngân sách giả định của một scene

Giả sử một scene thử nghiệm có:

- **24 texture** RGBA32, kích thước 2048×2048, đủ mipmaps.
- **30 mesh** giống cấu trúc ví dụ: 100.000 vertices × 48 byte và 450.000 indices × 4 byte.
- **5 audio clips** 120 giây, PCM 48 kHz stereo 16-bit, đều nạp decoded.
- **120 animation clips**, nhưng chưa biết import curve/keyframe sizes.

Tính lý thuyết:

| Nhóm | Phép tính | Kết quả xấp xỉ |
| --- | --- | ---: |
| Texture, RGBA32 + mips | `24×21,33 MiB` | **512 MiB** |
| Mesh buffers | `30×6,29 MiB` | **188,83 MiB** |
| Audio PCM | `5×21,97 MiB` | **109,86 MiB** |
| Animation clips | Chưa có dữ liệu curves/compression | **Phải đo**, không tự đoán |

Nếu đưa cả 24 texture trên sang một format 8 bpp tương thích target, mỗi texture có đủ mip khoảng **5,33 MiB**, tổng khoảng **128 MiB** — giảm **384 MiB dữ liệu texture lý thuyết** so với RGBA32 trong giả định.

**Không cộng 512+188,83+109,86 rồi gọi đó là tổng RAM thật của game.** Texture và mesh có thể nằm trong graphics memory, có thêm CPU copies hoặc phụ thuộc cơ chế memory sharing; audio decoder còn có buffers; các asset có thể được nạp ở các thời điểm khác nhau. Bảng chỉ giúp xác định **hạng mục có tiềm năng giảm footprint**, sau đó phải xác minh bằng snapshot thực.

### Cách chọn thứ tự ưu tiên

1. **Bắt đầu từ category lớn nhất trên snapshot**, không tự cho rằng texture luôn thắng.
2. Xem **asset nào dư resolution, sai format hoặc đọc CPU không cần thiết**.
3. Kiểm tra các mesh có Read/Write, copies hoặc thuộc bộ LOD không hợp lý.
4. Với audio dài, xem Load Type và clip nào thực sự cần chơi đồng thời.
5. Với animation, đo clip/rig cụ thể và thử key reduction có regression.
6. Đo sau từng thay đổi, giữ tiêu chí hình ảnh/âm thanh/chuyển động và peak memory.

## 11. Asset lifetime: tại sao unload scene nhưng RAM vẫn cao?

Một asset có thể được nhiều hệ cùng tham chiếu:

```text
Scene Forest
    ├── RockRenderer ─┐
    ├── TreeRenderer ─┼──> Shared Texture / Material
    └── NPC Animator ─┘

Persistent UI / Cache
    └── Preview Image ─────> Shared Texture

Addressables Handle
    └── Asset Dependency ──> Same shared asset
```

Khi `SceneManager.UnloadSceneAsync("Forest")` hoàn tất, các GameObject thuộc scene đó bị hủy theo cơ chế scene unload. Nhưng asset dùng bởi **Persistent UI, static cache, Addressables handle hoặc các scene khác** vẫn có thể còn được giữ.

### Ai có quyền quyết định asset được giải phóng?

| Cách nạp/giữ | Điều thường cần kiểm tra |
| --- | --- |
| **Scene references** | Còn scene/object nào sống giữ material/mesh/clip? |
| **Resources.Load** | Còn code/field/static cache giữ asset? Có chính sách `Resources.UnloadUnusedAssets` ở thời điểm an toàn? |
| **Addressables.LoadAssetAsync** | `AsyncOperationHandle` đã được `Addressables.Release` đúng số lần chưa? |
| **Addressables.InstantiateAsync** | Instance có được dọn bằng cơ chế `ReleaseInstance` tương ứng? |
| **AssetBundle.LoadAsset** | Bundle/dependencies và asset references còn hoạt động không? |
| **ScriptableObject cache** | SO/service/pool giữ reference xuyên scene? |
| **DontDestroyOnLoad** | GameObject persistent còn trỏ tới asset của scene cũ? |
| **Static field/singleton** | Đã xóa/đổi reference khi chuyển account/scene chưa? |

### Gỡ handle không đồng nghĩa asset biến mất tức khắc

Với Addressables, giải phóng một handle làm giảm **reference count** của operation/resource do hệ quản lý. Asset/dependency chỉ có thể được giải phóng theo trạng thái reference của **toàn bộ hệ**; có thể còn reference khác, shared bundles, instance đang dùng hoặc cache.

Tương tự, `Resources.UnloadUnusedAssets()` là một thao tác quét để dỡ tài nguyên không còn được xem là sử dụng theo cơ chế Unity. Nó có thể tốn thời gian/spike và **không thay thế việc quản lý ownership**. Không gọi phương thức này mỗi frame hoặc cứ sau mỗi lần Enemy despawn.

### Vì sao reserved memory không giảm ngay?

Engine và allocator có thể giữ lại các blocks/buffers đã reserve để dùng lần sau. Một snapshot cho thấy **native allocated đang giảm** nhưng **reserved vẫn cao** không tự chứng minh memory leak. Phải so:

- Object/asset counts còn sống.
- Total allocated vs reserved.
- Asset references và dependency graph.
- Trend sau nhiều lần load/unload cùng một scene.
- OS resident/private memory tương ứng trên thiết bị.

**Leak thực tế** thường thể hiện số allocations hoặc asset instances còn sống tăng theo mỗi chu kỳ mà không quay về mức ổn định, sau khi đã kiểm soát cache/warm-up.

## 12. Quy trình đo bằng Unity Memory Profiler

Unity có **Memory Profiler** (và package/workflow snapshot tùy phiên bản) giúp xem native objects, managed objects, asset categories và references. Chức năng và giao diện thay đổi theo Unity release/package, nên dùng bản công cụ tương thích dự án.

### Chụp snapshot A/B có kiểm soát

1. Tạo **player build** ở thiết bị/quality tier thực tế; lưu Unity version và build ID.
2. Chạy tới **Menu** và chờ ổn định → chụp **Snapshot A**.
3. Tải **Forest** và chờ texture/audio/animation load hoàn tất → **Snapshot B**.
4. Chuyển **Forest → Arena**, chụp thêm snapshot tại thời điểm peak nếu công cụ cho phép, hoặc theo dõi counter/timeline để xác định đỉnh.
5. Sau khi **Forest đã unload và các handles đúng policy đã release**, chờ ổn định → **Snapshot C**.
6. Vào lại Forest rồi rời, lặp 3–5 vòng; chụp **Snapshot D** sau một số chu kỳ.
7. So A/B/C/D theo category và object counts, tìm assets tăng không giảm hoặc reference giữ lại không mong muốn.
8. Ghi cả **thời điểm tải, GC activity, audio playback, camera view** vì texture streaming và cache có thể khác khi player quay camera.

### Cách đọc kết quả

| Quan sát | Diễn giải cần xác minh |
| --- | --- |
| `Texture2D` count tăng sau tải Forest | Hợp lý nếu texture cần; hỏi có chia sẻ/đúp asset không |
| Count không giảm sau unload | Có reference từ UI/manager/cache/handle? |
| Managed heap ổn nhưng native tăng | Có thể do textures/meshes/audio/engine buffers |
| Reserved cao, allocated giảm | Có thể allocator giữ vùng; chưa đủ chứng cứ leak |
| Một asset xuất hiện ở hai bundles | Có thể là duplicate dependency do cấu hình đóng gói |
| Sau 5 vòng, instance count tăng đều | Kiểm tra Instantiate/Release, meshes cloned, event/pool giữ object |
| Peak lúc scene transition rất cao | Hai scene resident đồng thời, temp decode/buffers |
| Streaming mips tăng khi camera lại gần | Có thể đúng theo residency policy |
| Snapshot nhỏ hơn Player thực tế | Một số nguồn OS/driver/GPU allocations không được công cụ phản ánh đầy đủ |

**Bản snapshot cũng có chi phí.** Chụp snapshot có thể gây tạm dừng, đổi timing hoặc tăng bộ nhớ chẩn đoán. Vì thế đo **peak memory timeline** và **Memory Profiler snapshots** theo mục đích khác nhau; không giả định snapshot thực hiện giữa frame là quan sát hoàn toàn không xâm lấn.

### Dùng Profiler và công cụ nền tảng cùng nhau

- **Unity Memory Profiler:** asset, native/managed memory, references.
- **Unity Profiler > Memory / Audio:** xu hướng memory và audio clips/voices theo khả năng của bản Unity.
- **OS memory tools:** Android Studio/Memory, Xcode Instruments, Task Manager/Activity Monitor theo platform.
- **GPU tools:** texture residency, VRAM và graphics allocations nếu hỗ trợ.
- **Build Report:** phân tích dung lượng **build**, không dùng thay runtime snapshot.

Khi hai công cụ báo số khác nhau, phải hiểu **scope và đơn vị** chứ không chọn số có vẻ thấp hơn.

## 13. Ví dụ C#: báo cáo dung lượng các asset đang theo dõi

Script sau sử dụng `UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong` để hỏi engine về **kích thước runtime được công cụ này báo cho từng Unity Object**. Nó phục vụ **kiểm tra trong scene QA**; số liệu không đại diện cho **VRAM chính xác, peak transient, kích thước trên đĩa, shared dependencies hoặc mọi native allocation**.

Tạo `TrackedAssetMemoryAudit.cs`:

```csharp
#if UNITY_EDITOR || DEVELOPMENT_BUILD

using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class TrackedAssetMemoryAudit : MonoBehaviour
{
    [Header("Only for a temporary QA/test scene")]
    [SerializeField]
    private UnityEngine.Object[] trackedAssets;

    private readonly HashSet<int> seen =
        new HashSet<int>();

    [ContextMenu("Diagnostics/Print Tracked Asset Memory")]
    public void PrintTrackedMemory()
    {
        seen.Clear();

        long estimatedTotal = 0;
        int uniqueCount = 0;

        if (trackedAssets == null)
        {
            Debug.LogWarning(
                "No asset references assigned.", this);
            return;
        }

        foreach (UnityEngine.Object asset in trackedAssets)
        {
            if (asset == null)
                continue;

            bool supported =
                asset is Texture ||
                asset is Mesh ||
                asset is AnimationClip ||
                asset is AudioClip;

            if (!supported || !seen.Add(asset.GetInstanceID()))
                continue;

            long bytes =
                Profiler.GetRuntimeMemorySizeLong(asset);

            uniqueCount++;
            estimatedTotal += bytes;

            string detail = asset.GetType().Name;

            if (asset is Texture2D tex)
            {
                detail +=
                    " " + tex.width + "x" + tex.height +
                    " mips=" + tex.mipmapCount +
                    " cpuReadable=" + tex.isReadable;
            }
            else if (asset is Mesh mesh)
            {
                detail +=
                    " vertices=" + mesh.vertexCount +
                    " cpuReadable=" + mesh.isReadable;
            }
            else if (asset is AnimationClip clip)
            {
                detail +=
                    " length=" + clip.length.ToString("F2") +
                    "s";
            }
            else if (asset is AudioClip audio)
            {
                detail +=
                    " length=" + audio.length.ToString("F2") +
                    "s loadState=" + audio.loadState;
            }

            Debug.Log(
                "[MEM-AUDIT] " + asset.name +
                " | " + detail +
                " | profilerBytes=" + bytes,
                this);
        }

        Debug.Log(
            "[MEM-AUDIT] unique=" + uniqueCount +
            " sumOfReportedBytes=" + estimatedTotal +
            " (NOT exact total physical RAM/VRAM)",
            this);
    }
}

#endif
```

### Cách sử dụng đúng

1. Gắn script vào một GameObject trong **scene kiểm thử** với Development Build/Editor.
2. Kéo **những asset đã biết** vào mảng `trackedAssets`; có thể gồm texture, mesh, animation clip và audio.
3. Trong Inspector, chọn context menu **Diagnostics/Print Tracked Asset Memory** để in một lần, không chạy trong `Update`.
4. So các con số giữa hai **bản build cùng cấu hình** hoặc cùng asset sau khi thay import settings.
5. Dùng Memory Profiler xác minh category và references thay vì coi tổng báo ra là ngân sách toàn scene.

### Hai cảnh báo rất quan trọng

**(1) Trình kiểm toán đang giữ reference.** Mảng serialized `trackedAssets` **tự giữ các tài nguyên đã kéo vào**, có thể khiến chúng chưa được unload. Vì vậy:

- Chỉ dùng trong scene QA riêng hoặc temporary test setup.
- **Gỡ script và serialized references** khỏi scene dùng để đo leak thật.
- Không dùng nó để chứng minh “không unload được” khi chính nó đang giữ asset.

**(2) Tổng `GetRuntimeMemorySizeLong` không chắc là tổng RAM/VRAM.** Một số tài nguyên có internal/shared allocations không được báo theo từng object một cách có thể cộng chính xác; kích thước actual GPU và platform-driver cần công cụ phù hợp. `HashSet` chỉ tránh **cùng một Object instance bị đếm lặp** trong mảng, không xác định đủ shared dependency.

`Profiler.GetRuntimeMemorySizeLong` là phương pháp chẩn đoán, không phải một cam kết asset chiếm bao nhiêu byte physical resident tại mọi thời điểm.

## 14. Ví dụ C#: tải và nhả asset Addressables đúng vòng đời

Nếu project đã cài và cấu hình **Unity Addressables**, một workflow thường gặp là load một texture khi mở panel xem trước vật phẩm, rồi **release đúng handle** khi panel đóng. Ví dụ dưới dùng uGUI `RawImage` để minh họa ownership; với UI Toolkit, bạn có thể thay view binding nhưng vẫn giữ hợp đồng lifetime.

Tạo `AddressablePreviewImage.cs` trong project **có Addressables package**:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.UI;

public sealed class AddressablePreviewImage : MonoBehaviour
{
    [SerializeField] private string textureAddress;
    [SerializeField] private RawImage preview;

    private AsyncOperationHandle<Texture2D> handle;
    private bool ownsHandle;
    private Coroutine loading;

    private void OnEnable()
    {
        loading = StartCoroutine(LoadPreview());
    }

    private IEnumerator LoadPreview()
    {
        if (preview == null ||
            string.IsNullOrEmpty(textureAddress))
        {
            Debug.LogError(
                "Missing preview or texture address.", this);
            yield break;
        }

        handle = Addressables.LoadAssetAsync<Texture2D>(
            textureAddress);
        ownsHandle = true;

        yield return handle;
        loading = null;

        // Component may have been disabled while loading.
        if (!isActiveAndEnabled || !ownsHandle)
            yield break;

        if (handle.Status == AsyncOperationStatus.Succeeded)
        {
            preview.texture = handle.Result;
        }
        else
        {
            Debug.LogWarning(
                "Could not load preview texture.", this);
        }
    }

    private void OnDisable()
    {
        if (loading != null)
        {
            StopCoroutine(loading);
            loading = null;
        }

        if (preview != null)
            preview.texture = null;

        if (ownsHandle)
        {
            Addressables.Release(handle);
            ownsHandle = false;
        }
    }
}
```

### Vì sao cần giữ handle?

- `LoadAssetAsync` tạo operation/handle mà client phải **release** khi không còn sử dụng.
- `RawImage.texture` cũng là reference tới asset. Khi muốn nhả, bỏ binding khỏi view **trước khi** release handle.
- Khi load lỗi, vẫn phải release handle đã acquire.
- Khi panel bị disable trong lúc load, code dừng coroutine và release handle đang giữ; việc release **không nhất thiết hủy ngay hoạt động I/O đã bắt đầu**, và asset còn có thể được cache/giữ bởi hệ khác.
- Không dùng `Destroy(texture)` lên asset chia sẻ do Addressables quản lý; để Addressables xử lý reference count/dependencies.

**Chỉ một cách quản lý nhất quán cho mỗi operation.** Nếu tạo GameObject bằng `Addressables.InstantiateAsync`, cần sử dụng `Addressables.ReleaseInstance`/cơ chế release tương ứng của instance đó thay vì áp nguyên mẫu `Release` của texture cho mọi trường hợp.

### Hạn chế ví dụ

- Mã này không là bộ quản lý đa request/cancel hoàn chỉnh nếu view có thể thay đổi địa chỉ texture **trong khi component vẫn enabled**. Khi cần đổi nội dung lúc panel đang mở, thêm **request generation ID**, hủy/liquidate handle cũ và tránh callback của request cũ ghi đè view mới.
- Nếu cả scene và manager khác đang dùng cùng texture, release của panel **không bảo đảm asset unload lập tức**.
- UI.`RawImage` thuộc uGUI; không kết luận UI Toolkit cần `RawImage`.
- Không dùng ví dụ như benchmark: muốn đo memory thực, chụp snapshot trước mở panel, sau mở, sau đóng và sau các bước release/cleanup hợp lệ.

## 15. Giao dịch chuyển scene và giảm peak memory

Một lỗi phổ biến là “tải scene mới trước khi gỡ scene cũ”, làm cả hai nhóm asset cùng resident một lúc. Có những cách tổ chức khác nhau, không có cách nào luôn tốt nhất.

### Hai chiến lược điển hình

| Chiến lược | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Load new → activate → unload old** | Chuyển scene mượt, có thể tránh màn hình trống | Peak memory cao khi hai scene/asset cùng tồn tại |
| **Unload old → load new (loading scene trung gian)** | Có thể giảm vùng overlap của asset | Loading screen lâu hơn, có thời gian scene không hoạt động |

Trên thiết bị RAM hạn chế, một **loading scene nhẹ** có thể giúp:

1. Lưu trạng thái gameplay/checkpoint nếu cần.
2. Chuyển sang loading scene có UI tối giản, không kéo toàn bộ asset gameplay.
3. Giải phóng các instance và Addressables handles của scene cũ theo ownership.
4. Dành thời điểm phù hợp để thực hiện cleanup/unload unused assets nếu pipeline đòi hỏi.
5. Bắt đầu tải asset scene mới, theo dõi memory peak.
6. Activate scene khi dependencies sẵn sàng, rồi nhả loading resources.

Không gọi `Resources.UnloadUnusedAssets` ở mọi chặng mà không đo: nó có thể gây spike/hitch và **không giải phóng asset còn references**. Đồng thời phải nhận biết một số asset chung (player rig, UI font, material, audio) nên **được chia sẻ** thay vì unload/reload không cần thiết.

### Chia nhóm asset theo lifetime

Một nguyên tắc quan trọng với Addressables hoặc AssetBundles:

```text
Persistent
  ├── Player shared rig / common UI / common shaders
  └── Global audio & settings

Forest
  ├── Terrain texture set
  ├── Tree meshes & foliage
  ├── Forest-only animation clips
  └── Forest ambience

Arena
  ├── Arena texture set
  ├── Boss mesh & boss clips
  ├── Arena music
  └── Arena-only VFX

Loading
  └── Lightweight UI + minimal dependencies
```

Nếu Forest bundle phụ thuộc lẫn nhau với Arena bundle qua các asset dùng chung bị đóng gói trùng, peak memory có thể tăng ngoài ý muốn. Cần xem **dependency graph/bundle layout** và đo thực tế, không giả định việc đặt tên group tự tránh duplicate.

## 16. Các lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| PNG 2 MiB nhưng texture dùng nhiều RAM | Import runtime RGBA32, 2K và mipmaps | Tính pixel footprint, thử GPU compression |
| Tắt mipmaps khiến texture xa bị răng cưa | Không có cấp độ sampling nhỏ | Bật mip phù hợp, thử streaming |
| Texture đọc CPU không cần thiết | Read/Write Enabled | Tắt nếu API gameplay không đọc |
| Texture trông tệ trên mobile | Format/quality/platform override không hợp | So sánh ASTC/ETC2 theo thiết bị hỗ trợ |
| Texture blur khi camera quay nhanh | Streaming mip chưa resident/chọn budget thấp | Kiểm tra mip requests, I/O và policy |
| Mesh count ít mà memory cao | Vertices bị tách, nhiều streams, skin/blend shapes | Xem vertex attributes và imported mesh |
| Mỗi prefab instance tạo thêm mesh | Gọi `meshFilter.mesh`/clone không cần | Dùng sharedMesh hoặc quản lý runtime clone |
| Mesh runtime vẫn còn sau scene unload | Static cache hoặc clone chưa được Destroy | Kiểm tra object ownership và cleanup |
| Animation clip lớn bất thường | Nhiều curves/keys, resampling dày | Thử compression và regression movement |
| NPC xa gây tốn CPU nhưng clip memory không giảm | Animator culling chỉ giảm work, không unload asset | Phân biệt runtime update và asset lifetime |
| Nhạc nền chiếm nhiều RAM | Decompress On Load cho nhiều bản 2 phút | Thử Streaming/Compressed In Memory |
| Nhạc có tiếng hụt khi chuyển | Stream/chưa preload/decoder hoặc loop asset | Chuẩn bị trước, kiểm tra Audio load state |
| Thay scene RAM không giảm | Persistent refs, Addressables handle, cache, pooled GO | Xem references và releases |
| `Resources.UnloadUnusedAssets` gây khựng | Cleanup quét asset ở thời điểm gameplay | Chạy ở loading screen nếu cần và đo |
| Memory Profiler báo tăng sau audit | Script audit giữ reference tới assets | Gỡ QA serialized refs khi đo unload |
| FPS chậm nhưng memory giảm | Đổi format tăng decode/streaming overhead hoặc GPU-bound khác | Đo CPU/GPU/I/O cùng memory |
| Release OOM, Editor bình thường | Platform import khác, tài nguyên driver khác, peak lớn | Profile player build đúng platform |
| Reserved không giảm sau unload | Allocator giữ memory block | So allocated/object count và xu hướng |
| Đổi import format mà vẫn giữ bản cũ | Cache/loaded asset, build artifact/scene cũ | Xác nhận asset/build revision và snapshot |
| Tải lại scene nhiều lần làm memory tăng | Handle/instance leak hoặc các static refs | Chạy stress loop, so snapshots qua nhiều vòng |

### Trình tự chẩn đoán theo đối tượng

1. **Texture:** xem resolution → format → mipmaps → CPU readability → GPU residency.
2. **Mesh:** xem imported vertex/index counts → attributes → Read/Write → runtime instances.
3. **Animation:** xem clip count/curve/key density → rig/avatar → runtime Animator/culling.
4. **Audio:** xem sample rate/channels/Load Type → đồng thời phát bao nhiêu → streaming buffers.
5. **Lifetime:** tìm references, Addressables handles, persistent services và shared bundle dependencies.
6. **Measurement:** so snapshot trước/sau cùng build, đừng kết luận từ Editor một mình.

## 17. Ma trận kiểm thử dung lượng và tải

Tạo scene `MemoryLoadingLab` có màn Menu, Forest, Arena; một số texture 2K, mesh, animation clips và audio nhạc nền để có dữ liệu so sánh. Không dùng dữ liệu thật của người chơi trong bài test.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **MEM-01** | Texture 2048² RGBA32, không mip | Footprint lý thuyết level 0 = 16 MiB |
| **MEM-02** | Bật mip chain đầy đủ | Xấp xỉ 21,33 MiB trước overhead |
| **MEM-03** | Đổi sang BC7/ASTC format được target hỗ trợ | Dung lượng format giảm; chất lượng chấp nhận |
| **MEM-04** | Giảm Max Size 2K xuống 1K | Pixel count 1/4; so độ nét |
| **MEM-05** | Tắt Read/Write cho texture không dùng CPU | CPU-side memory phù hợp; gameplay không lỗi |
| **MEM-06** | Bật texture mip streaming | Mip residency và chất lượng đổi có kiểm soát |
| **MEM-07** | Mesh 100k vertices + 450k UInt32 indices | Vertex/index base ~6,29 MiB |
| **MEM-08** | Tắt Read/Write cho mesh read-only | Không còn API runtime cần data CPU |
| **MEM-09** | Clone mesh trên hàng trăm instances rồi sửa | Thấy cost/lifetime của runtime mesh clones |
| **MEM-10** | Thử animation compression và key reduction | Clip memory giảm nếu phù hợp, không sai timing/IK |
| **MEM-11** | Thử rig/avatar/Animator culling | Phân biệt asset memory với runtime CPU |
| **MEM-12** | Audio PCM stereo 48k 16-bit 120s | ~21,97 MiB decoded theo lý thuyết |
| **MEM-13** | Thử audio Streaming thay vì Decompress On Load | So RAM, CPU decode, I/O và độ trễ |
| **MEM-14** | Load clip Audio background/preload off | Chỉ phát khi data sẵn sàng theo policy |
| **MEM-15** | Mở/đóng preview Addressables nhiều lần | Handles được release, không tăng reference theo vòng |
| **MEM-16** | Unload Forest, còn UI static giữ texture | Xác định vì sao asset vẫn sống |
| **MEM-17** | Tải Forest→Arena khi cả hai scene overlap | Đo peak memory và load time |
| **MEM-18** | Dùng loading scene trung gian | So peak và trải nghiệm chuyển scene |
| **MEM-19** | Lặp load/unload 5–10 lần | Counts ổn định hoặc giải thích cache; không tăng leak |
| **MEM-20** | Chạy player build trên thiết bị đích | Không OOM/OS kill, hình ảnh/âm thanh/animation ổn |

**Không tự đánh dấu PASS** cho MEM-03/MEM-05/MEM-10/MEM-13/MEM-19/MEM-20 nếu chưa có snapshot và bài kiểm thử chất lượng. Mục tiêu là **định lượng cả footprint và chi phí phụ**.

## 18. Bài tập tổng hợp: tối ưu Forest trước khi chuyển Arena

**Bối cảnh:** game Unity 3D trong **GAME_UNITY** có scene Forest, Arena và một loading scene. Trong Forest đang có:

- **24 texture** RGBA32 kích thước **2048×2048**, full mipmaps.
- **30 mesh** có **100.000 vertices/mesh**, mỗi vertex mang position/normal/tangent/UV0 chiếm **48 byte**, và **150.000 triangles/mesh** dùng index 32-bit.
- **5 clip audio** stereo **48 kHz, 16-bit PCM, dài 120 giây/clip**, đều ở trạng thái decoded.
- **120 AnimationClip**, nhưng chưa có dữ liệu curve/keyframes/import sizes.
- UI tạm giữ một texture từ Forest để làm preview; game còn tải Arena khi chưa hủy hoàn toàn các reference Forest.

### Yêu cầu thực hành

1. Tính dung lượng level 0 và full mip chain của một texture 2048² RGBA32.
2. Tính tổng texture footprint lý thuyết của 24 texture. Nếu platform hỗ trợ GPU format 8 bpp cùng mip policy, tổng mới khoảng bao nhiêu?
3. Tính vertex và index bytes của **một mesh**; kiểm tra vì sao 100.000 vertices cần index format rộng hơn UInt16 nếu không chia mesh.
4. Tính tổng vertex/index base cho 30 mesh. Nêu ít nhất ba hạng mục còn thiếu khỏi ước lượng.
5. Tính PCM bytes/MiB của một clip audio và năm clip.
6. Giải thích vì sao không thể ước tính đáng tin 120 AnimationClip chỉ từ tổng thời lượng clip.
7. Gắn `TrackedAssetMemoryAudit` trong **scene QA**, đưa vào vài texture/mesh/clip, đọc kết quả rồi **gỡ chính component audit** trước bài test unload.
8. Thử giảm Max Size của nhóm foliage textures, đổi compression theo target và tắt Read/Write cho asset không cần CPU; kiểm tra chất lượng trên mobile/desktop target.
9. Thử `Streaming` cho nhạc dài; ghi thời gian đến khi sẵn sàng phát và CPU/RAM/I/O.
10. Chuyển Forest→Arena trực tiếp; chụp snapshot tại menu, Forest, peak transition, Arena ổn định.
11. Đổi sang loading scene trung gian; đo lại peak và thời gian chuyển. Không coi peak giảm là thành công duy nhất nếu loading quá lâu.
12. Giải thích vì sao texture Forest vẫn còn nếu preview UI giữ reference hoặc handle Addressables chưa release.
13. Kiểm tra 5–10 vòng load/unload để phân biệt allocator cache và asset/reference leak.
14. Chạy MEM-01 đến MEM-20, ghi rõ phép nào cần thiết bị/memory snapshot mới đủ bằng chứng.

### Đáp án tự đối chiếu

**A. Một texture RGBA32 2048² cần bao nhiêu?**

\[
2048\times2048\times4 = 16\,777\,216
\text{ byte}=16\text{ MiB}
\]

Có full mip chain xấp xỉ:

\[
16\times\frac43 \approx21{,}33\text{ MiB}
\]

**B. 24 texture với và không có block-compression 8 bpp?**

- RGBA32 full mip: `24×21,33 ≈ 512 MiB`.
- Format 8 bpp full mip: `24×5,33 ≈ 128 MiB`.
- Chênh lệch lý thuyết: khoảng **384 MiB** dữ liệu texture.

Phải chọn format **được GPU nền tảng hỗ trợ**, kiểm tra artifact và xác minh snapshot; không mặc định PC/mobile dùng chung định dạng.

**C. Một mesh có bao nhiêu byte vertex/index?**

\[
100\,000\times48=4\,800\,000\text{ byte}
\]

\[
150\,000\times3\times4=1\,800\,000\text{ byte}
\]

Tổng **6.600.000 byte ≈ 6,29 MiB**. Với 30 mesh là khoảng **188,83 MiB** base buffers; chưa tính metadata, submeshes, skinning/blend shapes, CPU copies, allocator alignment và GPU driver overhead.

**D. Audio nén trên đĩa và PCM decoded khác nhau như thế nào?**

Một clip stereo PCM 120 s, 48 kHz, 16-bit có:

\[
120\times48\,000\times2\times2
=23\,040\,000\text{ byte}
\approx21{,}97\text{ MiB}
\]

Năm clip có khoảng **109,86 MiB** dữ liệu PCM lý thuyết. Nếu dùng Streaming, các buffer/decoder vẫn chiếm bộ nhớ nhưng không nhất thiết giữ cả năm PCM decoded.

**E. Vì sao UI làm Forest không unload hết?**

UI preview hoặc một Addressables handle còn tham chiếu texture Forest; scene unload chỉ xử lý vòng đời object thuộc scene, không bắt buộc xóa asset còn được sử dụng ở nơi khác. Cần bỏ binding, release handle và xem reference chain.

**F. Tại sao không cộng mọi MiB trong đề để kết luận RAM game?**

Vì texture/mesh có thể liên quan graphics memory, có CPU copies, asset reference sharing và allocation không được thống kê đồng nhất; audio decoded/streaming và animation cũng có phạm vi riêng. Các hạng mục chưa chắc resident cùng lúc. Phải đo **peak trên thiết bị đích**.

**G. Vì sao reserved memory vẫn cao sau unload?**

Allocator có thể giữ vùng để tái sử dụng. Xem **allocated memory và số objects sống qua nhiều chu kỳ**, không kết luận leak chỉ từ reserved memory.

**H. Nên chọn “mức nén cao nhất” cho mọi thứ?**

Không. Texture có thể mất chi tiết/sai normal; mesh compression có thể sai UV/normal; animation có thể lệch timing; audio streaming có chi phí I/O/decoder và độ trễ phát. Tối ưu cần **đạt ngân sách mà vẫn giữ chất lượng và hành vi**.

## 19. Ghi nhớ

- **Dung lượng file không phải runtime memory**: kiểm tra cách asset được import, giải nén, streaming và giữ reference.
- **Texture** cần xem resolution, format, mipmaps, Read/Write và mip streaming theo GPU/quality tier.
- **Mesh** cần đếm vertices, vertex attributes, indices và CPU copies; triangle count đơn lẻ không đủ.
- **Animation** cần xem curves, keys, rig/Avatar, skinning và runtime Animator state; phải kiểm thử gameplay timing sau compression.
- **Audio** cần chọn Decompress On Load, Compressed In Memory hoặc Streaming theo độ dài/tần suất, đo RAM/CPU/I/O và preload.
- **Gỡ scene không đồng nghĩa toàn bộ asset được unload**: references, static caches, shared dependencies và Addressables handles quyết định lifetime.
- **Memory Profiler snapshots theo giai đoạn** giúp tìm asset giữ lại, còn timeline giúp theo dõi peak/transient.
- **Bản audit có thể giữ reference**, phải gỡ QA-only tracking trước khi đo unload thật.
- **Đo trên player build thiết bị đích** với cảnh nặng, vài vòng chuyển scene và đủ thời gian warm-up.
- **Không hy sinh chức năng để tiết kiệm MiB**: kiểm thử hình ảnh, chuyển động, âm thanh và thời gian tải sau mỗi thay đổi.

Câu hỏi quan trọng nhất trong **GAME_UNITY** là: **“Asset này đang chiếm bộ nhớ ở lớp nào, có cần ở thời điểm này không, và ai đang giữ nó?”** Từ đó, một quyết định giảm độ phân giải, nén, streaming hay release handle mới có bằng chứng và không biến quá trình tải tài nguyên thành lỗi mới trên thiết bị đích.
