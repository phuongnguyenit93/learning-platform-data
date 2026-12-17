# Tối ưu độ phức tạp shader và số lần lấy mẫu texture

Trong một scene Unity, một material đá có thể cần màu nền, normal, độ nhám, mặt nạ bụi và chi tiết bề mặt. Việc thêm vài node **Sample Texture 2D** vào Shader Graph thường rất nhanh, nhưng mỗi pixel được vẽ có thể phải thực hiện thêm phép tính, đọc texture và xử lý blending. Khi màn hình chứa hàng nghìn pixel cùng material, nhất là trên GPU di động hoặc khi nhiều lớp trong suốt chồng lên nhau, chi phí có thể tăng đáng kể. Ngược lại, **ít texture samples hơn không mặc định đồng nghĩa shader nhanh hơn**: cache, bandwidth, ALU, occupancy, overdraw và kiến trúc GPU đều ảnh hưởng kết quả.

Bài thuộc chương **Tối ưu GPU** của module **GAME_UNITY**. Mục tiêu là tối ưu shader/material dùng trong scene, GameObject, prefab, VFX và UI mà **vẫn giữ chất lượng hình ảnh theo yêu cầu gameplay**, sau đó xác minh trên Player của thiết bị đích. Chúng ta sử dụng tư duy kiểm chứng được: xác định nút nghẽn → đặt giả thuyết → thay đổi có kiểm soát → đo lại GPU frame time và chất lượng.

Sau bài học, bạn có thể:

- Phân biệt **độ phức tạp tính toán (ALU)**, **texture sampling**, **memory bandwidth**, **texture cache** và **overdraw**.
- Hiểu tại sao số texture trong material, số node Sample và số lần GPU truy cập bộ nhớ **không phải cùng một đại lượng**.
- Kiểm tra Shader Graph/HLSL để tìm sample lặp, mặt nạ tách rời, phép tính dư thừa và variant không cần.
- Cân nhắc **channel packing, mipmaps, texture resolution, normal/detail maps, keyword/branching và LOD** theo tình huống.
- Viết một shader URP mẫu có hai variant **1 sample / 2 samples** và dùng MonoBehaviour chuyển material A/B phục vụ benchmark.
- Đo bằng **GPU Profiler, Frame Debugger và công cụ GPU capture**, kết hợp CPU/GPU frame time, p95/p99, overdraw và bộ nhớ.
- Xây bài kiểm tra hồi quy có cùng camera, scene, quality và ngân sách GPU.

## 1. Shader chạy ở giai đoạn nào của GPU?

Trong một đường render rasterization điển hình, **vertex shader** biến đổi vị trí/dữ liệu đỉnh; sau rasterization, **fragment/pixel shader** tính màu và các thuộc tính liên quan cho fragment được xử lý. Render pipeline còn có depth, shadow, lighting, post-processing và các pass khác. Mỗi pass có shader/chức năng riêng; một material có thể tham gia nhiều pass.

```text
Mesh vertices
   │
   ▼
Vertex stage → Rasterization → Fragment/pixel shader
                                      ├─ ALU: dot, normalize, lerp, pow...
                                      ├─ TEX: Sample texture theo UV/LOD
                                      └─ Output: color/depth/other buffers
   │                                               │
   └───────────────────────────────────────────────┘
                          ▼
              Depth / blending / render targets
                          ▼
               Post-processing / presentation
```

**Không suy ra “một GameObject được render đúng một lần”.** Bóng đổ, depth prepass, camera phụ, additional light passes hoặc custom renderer features có thể khiến cùng mesh/material tham gia những công việc khác nhau. Khi tối ưu, cần xác định **pass nào thực sự chiếm GPU time** thay vì chỉ đọc fragment code của một pass.

| Thành phần | Điểm có thể tốn GPU | Cách tiếp cận |
| --- | --- | --- |
| **Vertex work** | Biến đổi đỉnh, skinning, dữ liệu interpolator. | Giảm geometry/skin weights nếu vertex-bound; đo thực. |
| **Fragment ALU** | Nhiều toán vector, phép phi tuyến và ánh sáng phức tạp. | Giảm tính toán lặp, chuẩn hóa biểu thức, chọn lighting phù hợp. |
| **Texture sampling** | Đọc albedo, normal, masks, detail, noise, lookup. | Bỏ sample không cần, reuse kết quả, pack channel khi phù hợp. |
| **Bandwidth** | Texture lớn, render target lớn, ghi/đọc nhiều pass. | Compression, resolution, render scale, pass count. |
| **Overdraw** | Nhiều fragment trên cùng vùng pixel, đặc biệt transparent. | Giảm lớp phủ, kích thước quads, tối ưu sorting/depth. |
| **Render state/pass** | Shadow/depth/lighting/post, blending và đồng bộ. | Chọn pass/features cần thiết, đo theo pipeline. |

**Bắt đầu từ GPU-bound:** nếu scene đang bị giới hạn bởi CPU gameplay, giảm 2 texture samples trên một vật nhỏ có thể **không cải thiện FPS**; dù GPU work giảm, CPU vẫn là nút nghẽn. Tuy vậy có thể tăng headroom GPU cho cảnh nặng, cần đo cả hai chỉ số.

## 2. “Texture sample” là gì và khác số texture ra sao?

Một thao tác shader sample thường lấy dữ liệu từ một texture tại tọa độ UV và mức mip/LOD theo quy tắc filtering. Trong HLSL/URP, bạn có thể gặp các biểu thức dạng `SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, uv)` hoặc một **Sample Texture 2D node** trong Shader Graph.

| Khái niệm | Ví dụ | Điều không nên suy luận |
| --- | --- | --- |
| **Texture asset** | `rock_albedo.png` import thành Texture2D. | Một asset chỉ bị sample đúng một lần. |
| **Texture binding** | Material gán `_BaseMap`, `_NormalMap`. | Hai texture gán nghĩa là chính xác hai GPU memory reads. |
| **Sample expression** | `SAMPLE_TEXTURE2D(..., uv)` trong shader. | Một biểu thức luôn tạo một lần truy cập DRAM. |
| **Sample với UV khác** | Cùng noise texture tại UV và UV × 4. | Có thể tự động dùng lại kết quả của sample đầu. |
| **Filtering/mipmapping** | Bilinear, trilinear, anisotropic. | Một sample instruction luôn chỉ lấy một texel. |
| **Texture cache hit** | Nhiều fragment đọc vùng gần nhau. | Sample không còn chi phí nào khi cache hit. |
| **Fetch bandwidth** | Lượng dữ liệu đi qua cache/VRAM. | Bằng số sample expression nhân 4 bytes. |

Một sample **bilinear** có thể nội suy từ nhiều texel. Trilinear có thể lấy thông tin từ hai mức mip và nội suy; anisotropic filtering có thể tăng số mẫu để cải thiện góc nhìn. Phần cứng, texture format, cache và trình biên dịch sẽ quyết định chi phí thực. Vì vậy **đếm node** giúp nhận ra cơ hội tối ưu, nhưng **GPU timing/counters** mới xác nhận hiệu quả.

### Ba ví dụ cần phân biệt

1. Material chứa **5 texture slots**, shader chỉ dùng 2 slot vì 3 feature đã bị loại khỏi variant: không được báo “5 samples/fragment”.
2. Shader sample **cùng một texture 4 lần ở 4 UV khác nhau** để tạo noise/blur: đây là 4 vị trí lấy mẫu logic, dù chỉ có một texture asset.
3. Shader sample một texture **một lần** rồi đọc lần lượt `r`, `g`, `b` và `a`: các kênh đến từ **cùng giá trị sample**; không cần 4 sample riêng khi dữ liệu đã được lấy.

Compiler có thể loại biểu thức không dùng hoặc gộp một số phép tính/sample giống hệt nhau, nhưng không nên phụ thuộc vào khả năng tối ưu này khi code/graph có thể viết rõ một lần rồi reuse.

## 3. Mô hình ước lượng chi phí theo pixel và số lớp

Với một vùng phủ có tỷ lệ `C` của màn hình, trung bình `L` lớp fragment được xử lý và shader có `S` sample expressions, một ước lượng thô là:

\[
\text{Sample invocations} \approx W \times H \times C \times L \times S.
\]

**Ví dụ minh họa:** màn hình 1920 × 1080, vùng khói trong suốt phủ **25%**, trung bình **3 lớp**, và mỗi fragment thực hiện **4 samples**:

```text
Số pixel vùng khói ≈ 1920 × 1080 × 0,25 = 518.400
Fragment lớp       ≈ 518.400 × 3 = 1.555.200
Samples logic      ≈ 1.555.200 × 4 = 6.220.800

Nếu giảm từ 4 xuống 2 samples:
Samples logic      ≈ 1.555.200 × 2 = 3.110.400
Chênh lệch         ≈ 3.110.400 sample expressions
```

Các con số trên **không phải số lần DRAM read, thời gian GPU hay kết quả đo**. Shader compiler, mip/texture cache, wave scheduling, early depth/stencil rejection, blending, tile-based GPUs và nội dung pass đều có thể làm chi phí thực khác nhiều. Mô hình có ích để hiểu **sample count nhân với diện tích và số lớp**, không được lấy phép tính này làm bằng chứng FPS tăng gấp đôi.

**Với vật thể opaque**, depth testing/early-Z và thứ tự vẽ có thể giảm fragment thực sự shading. Với particle transparent/blended, nhiều lớp thường phải xử lý và blend nên overdraw dễ quan trọng. Khi đo, tách **cắt số sample** khỏi **giảm số lớp/quads**; hai hướng tối ưu có thể tác động khác nhau.

## 4. Nhận diện GPU bottleneck trước khi sửa shader

Một cảnh có nhiều sample expressions nhưng không chắc texture-bound. Hãy bắt đầu bằng **Player trên GPU mục tiêu**, một camera path ổn định, resolution và quality cố định.

| Quan sát | Giả thuyết | Bằng chứng nên tìm |
| --- | --- | --- |
| GPU time tăng mạnh khi tăng resolution/render scale | Fragment/texture/bandwidth/fill-rate có thể là nút nghẽn. | GPU capture, số pass, render targets, overdraw. |
| GPU time tăng khi thêm mesh nhưng không đổi pixel coverage | Vertex/skinning/draw overhead có thể quan trọng. | Vertex counts, draw calls, vertex stage timing. |
| GPU time tăng khi màn khói che camera | Overdraw/blending/texture fetch trên transparent fragment. | GPU fragment counters/overdraw mode, material/pass. |
| GPU time tăng khi bật normal/detail mapping | Sample, ALU decode/lighting hoặc cache/bandwidth. | So variant A/B, shader disassembly nếu có. |
| CPU Main Thread tăng nhưng GPU time ít thay đổi | Scripting, culling, instantiation hoặc render submission. | CPU Timeline/Hierarchy, Main/Render Thread. |
| Frame interval tăng nhưng CPU chủ yếu chờ | VSync/present hoặc nghẽn GPU/queue. | GPU timing và frame pacing trên platform. |
| Chỉ giật lần đầu hiện shader | Shader compilation/variant warm-up, upload resource. | Cold-vs-warm capture, build logs, profiler markers. |

**Unity Profiler GPU Usage** có thể cung cấp thời gian GPU trên những nền tảng/API được hỗ trợ; không phải thiết bị nào cũng có đầy đủ counter. **Frame Debugger** hữu ích để xem draw/pass/material/texture, **không phải đồng hồ chính xác để đo số ms GPU của shader**. Khi cần biết texture operations, ALU, register pressure hoặc cache, dùng **GPU frame capture/profiler của nền tảng** (nếu có) để hỗ trợ kết luận.

### Kiểm tra số ms thay vì chỉ FPS

Với 60 FPS, ngân sách lý thuyết khoảng `16,67 ms/frame`. Một vật liệu mới làm GPU p95 tăng từ 12,0 lên 14,5 ms có thể vẫn hiển thị 60 FPS khi VSync bật, nhưng **headroom giảm 2,5 ms**. Cần xem GPU time chứ không kết luận “không khác vì FPS vẫn 60”.

Ngược lại, A/B đo một vật chiếm 0,5% màn hình có thể không đủ nhạy. Hãy xây **stress scene có đại diện cho tình huống gameplay hợp lệ** thay vì phóng shader lên full screen một cách phi thực tế rồi suy ra tất cả scene đều sẽ chậm.

## 5. Kiểm kê shader và material đang dùng trong Unity

**Shader Graph (URP/HDRP)** cho phép theo dõi đường dữ liệu qua các node, còn **HLSL/ShaderLab** cho phép đọc trực tiếp shader source và các hàm sample. Mục tiêu kiểm kê:

1. **Xác định đúng render pipeline và pass:** URP/HDRP/Built-in, opaque/transparent, lighting, shadow/depth.
2. **Liệt kê texture thực được sample:** Base Color, Normal, Metallic/Smoothness, Occlusion, Emission, Detail, Noise, Mask, LUT.
3. **Đếm các vị trí sample logic**, kể cả một texture được đọc nhiều lần với UV khác nhau.
4. **Theo dõi đường output:** sample nào thực sự đóng góp vào Base Color/Normal/Alpha/Emission hoặc các output khác?
5. **Xác định kênh và UV:** mặt nạ nằm ở channel nào, có dùng UV0/UV1/Triplanar/Screen Position?
6. **Kiểm tra shader keywords/variants:** tính năng nào có mặt trong variant render tại runtime?
7. **Quan sát output của compiler/generation tools** nếu phiên bản Unity/package hỗ trợ, sau đó đo phần cứng.

| Tình huống trong graph | Câu hỏi cần đặt | Hành động hợp lý |
| --- | --- | --- |
| Hai node Sample cùng texture, cùng UV/LOD | Có thể đọc một lần rồi phân nhánh output không? | Reuse kết quả sample. |
| Sample được nhân với 0 hoặc không tới output | Compiler có loại bỏ chưa? | Xóa đường tính vô dụng; xác nhận variant. |
| Mask R/G/B/A đến từ 4 node Sample cùng ảnh | Có thể sample 1 lần và Split kênh không? | Dùng một Sample + Split. |
| Normal map bật cho vật ở xa rất nhỏ | Có cải thiện độ nhìn thấy đáng kể không? | Thử material/LOD không normal, đo và xem ảnh. |
| Transparent Shader Graph có nhiều sample noise | Bao nhiêu quads phủ cùng pixel? | Giảm sample và overdraw song song. |
| Triplanar texture | Mỗi trục có thể cần sample riêng. | Dùng khi thật sự cần chiếu theo 3 trục; thử UV thường. |
| Bật hàng loạt lighting/post features | Đang đo fragment shader hay các pass khác? | Tách phép đo và xác định thời gian từng pass. |

Đừng chỉ nhìn “graph có 6 Sample Texture nodes” mà báo “GPU thực hiện chính xác 6 fetch/pixel”. Branch/keyword, pass, code generation và compiler có thể thay đổi kết quả. Nhưng một graph rõ ràng, ít sample dư thừa sẽ dễ bảo trì và dễ đo hơn.

## 6. Tái sử dụng texture sample và kết quả trung gian

Trong shader, cách đơn giản để giảm tính toán lặp là **tính một lần, sử dụng nhiều lần** khi đúng về mặt ngữ nghĩa.

Ví dụ minh họa fragment code, theo cú pháp sample thường gặp trong URP:

```hlsl
// Kém rõ ý đồ: cùng texture, sampler và UV được gọi lại.
half metallic  = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, uv).r;
half occlusion = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, uv).g;
half smoothness= SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, uv).a;

// Rõ ràng hơn: một sample rồi lấy các channel.
half4 mask = SAMPLE_TEXTURE2D(_MaskMap, sampler_MaskMap, uv);
half metallic   = mask.r;
half occlusion  = mask.g;
half smoothness = mask.a;
```

Đoạn này là **trích đoạn HLSL có sẵn khai báo texture/sampler/UV ở shader bao ngoài**, không phải shader hoàn chỉnh. Compiler có thể gộp các biểu thức giống nhau ở phiên bản kém rõ ý đồ, nên việc sửa **không bảo đảm** tiết kiệm ba texture instructions trong mã máy. Lợi ích trước mắt là giảm rủi ro sample lặp khi graph thay đổi và minh bạch số thao tác mong muốn.

**Khi không được reuse:** hai sample khác **UV, explicit LOD, mip bias, gradients hoặc sampler state** có thể cho kết quả khác nhau dù cùng texture. Ví dụ normal map UV0 và chi tiết tiling UV0 × 8 không thể dùng chung một kết quả sample mà không làm đổi hình ảnh.

### Tránh phép toán lặp trong cùng fragment

- Tính `dot(normal, lightDir)` một lần khi cùng normal/lightDir được dùng nhiều chỗ.
- Tránh `normalize` lặp với vector giống nhau nếu giá trị đã chuẩn hóa đúng.
- Chuyển một hệ số bất biến theo material ra **uniform/material property** hoặc tính trước ở CPU khi hợp lý, thay vì tính cho mỗi fragment.
- Khi có một biến đổi UV lặp, tính UV chung rồi truyền qua những sample thực sự sử dụng nó.
- Đừng thay mọi phép toán bằng lookup texture: **thêm texture fetch có thể đắt hơn vài ALU instructions**, tùy GPU.

**Chú ý chất lượng:** công thức ánh sáng, normal map decode, derivative-dependent operations hoặc interpolation không phải lúc nào cũng được chuyển sang vertex stage mà giữ nguyên hình. Nếu đưa một phép tính phi tuyến từ fragment sang vertex, kết quả sẽ được nội suy qua tam giác và có thể sai ở mesh ít đỉnh.

## 7. Channel packing: giảm texture slots và sample đúng điều kiện

Một material có các mặt nạ grayscale độc lập:

```text
metallic.png     (1 channel cần dùng)
occlusion.png    (1 channel cần dùng)
smoothness.png   (1 channel cần dùng)
detailMask.png   (1 channel cần dùng)
```

Nếu có cùng UV, resolution/sampling phù hợp và vòng đời dùng chung, có thể pack vào một texture RGBA:

| Kênh texture `PackedMask` | Ý nghĩa mẫu | Dùng trong shader |
| --- | --- | --- |
| **R** | Metallic | `mask.r` |
| **G** | Ambient occlusion | `mask.g` |
| **B** | Detail blend mask | `mask.b` |
| **A** | Smoothness | `mask.a` |

Shader sample `PackedMask` một lần rồi đọc các channel. Thay bốn file/mẫu mask bằng một texture có thể **giảm sample expressions và chi phí binding**, nhưng không mặc định giảm VRAM/download: texture RGBA có thể lớn hơn hoặc nén khác các texture grayscale. GPU texture cache, compression format, mipmaps và những trường hợp chỉ sử dụng một trong bốn mask đều ảnh hưởng lợi ích.

**Quan trọng về pipeline:** đây là **quy ước packing do shader của dự án tự định nghĩa**, không phải mọi shader URP/HDRP/Built-in mặc nhiên đọc cùng layout. Chẳng hạn một số shader/pipeline có quy ước kênh riêng và không cho map mọi mask tùy ý; hãy đối chiếu shader/material thật trước khi nhập texture.

### Điều kiện packing phù hợp

- Các mask dùng **cùng UV transform** và nhu cầu độ phân giải gần nhau.
- Các mask có **chế độ nén/color space** phù hợp với dữ liệu tuyến tính; thông thường mask/normal là dữ liệu, không xử lý như sRGB albedo.
- Những kênh được dùng **cùng thời điểm** trong các material/LOD quan trọng.
- Việc giữ alpha channel có lợi hơn chi phí format có alpha trên target platform.
- Nhóm art có thể duy trì pipeline tạo mask map và kiểm tra sai kênh khi import.

### Khi packing có thể bất lợi

- Một AO map muốn 512² còn normal/detail cần 2048²: ép cùng kích thước làm tăng bộ nhớ hoặc giảm chất lượng.
- Metallic và detail mask dùng **UV khác**: vẫn phải sample atlas ở hai UV riêng.
- Một feature chỉ bật ở một số material: pack có thể khiến texture thừa bị load.
- Các channel nén không tương đương, gây banding hoặc sai smoothness.
- Texture thay đổi theo thời gian khác nhau (streaming/Addressables) khiến đóng gói chung khó phân phối.

**Tóm lại:** packing là bài toán **thỏa thuận dữ liệu + shader + build pipeline**, không phải chỉ ghép bốn tệp PNG và đếm số node ít hơn.

## 8. Độ phân giải, mipmaps, filtering và texture bandwidth

Khi sample texture, chi phí có thể đến từ dữ liệu cần lấy và khả năng giữ chúng trong cache. Một texture 2048² có lượng texel gấp **16 lần** 512² ở mức gốc; đó không trực tiếp là 16 lần GPU time, vì phần cứng thường sample mip nhỏ hơn khi vật ở xa và texture có thể được nén.

| Thiết lập | Tác động có thể có | Điều cần kiểm thử |
| --- | --- | --- |
| **Texture Max Size** | Giảm độ phân giải tối đa khi import. | Vật nhìn gần có bị nhòe hoặc mất chi tiết quan trọng không? |
| **Compression Format** | Giảm memory/bandwidth theo target GPU. | Nhiễu block, alpha artifacts, normal map và giá trị mask. |
| **Mipmaps** | Hỗ trợ lọc khi texture thu nhỏ và tăng tính ổn định sampling. | Tốn thêm bộ nhớ mip; giảm shimmering/aliasing. |
| **Filter Mode** | Point/Bilinear/Trilinear thay chất lượng sampling. | Chi phí và kết quả trên GPU đích, không coi mọi filter cùng giá. |
| **Anisotropic Filtering** | Cải thiện bề mặt ở góc nhìn xiên. | Số samples/bandwidth có thể tăng, nhất là với nhiều bề mặt. |
| **Texture Streaming** | Quản lý mip residency theo nhu cầu khi pipeline hỗ trợ. | Pop-in, bộ nhớ, timing tải mip và khả năng stream của platform. |

**Không tắt mipmaps hàng loạt chỉ để “giảm texture samples”.** Với mặt sàn/địa hình nhìn xa, mipmaps thường giảm aliasing và giúp cache/bandwidth hiệu quả hơn. Ngoại lệ như pixel-art 2D hoặc một texture dùng như lookup dữ liệu cần được kiểm thử riêng.

**Không mặc định texture nén nhỏ hơn cũng nhanh hơn:** một format được phần cứng hỗ trợ tốt có thể giảm bandwidth; format không phù hợp hoặc pipeline yêu cầu giải mã/chuyển đổi không như mong muốn có thể cho kết quả khác. Đo **VRAM, GPU time và chất lượng** sau build, không chỉ kích thước file PNG trong Project.

## 9. Normal/detail mapping, phân nhánh và shader variants

Độ phức tạp shader không chỉ là số samples: một normal map còn cần giải mã, đổi basis và tính ánh sáng. Detail normal, parallax, triplanar, procedural noise và các hiệu ứng view-dependent thường thêm ALU lẫn TEX.

| Tính năng | Có thể thêm gì? | Cách tối ưu khi phù hợp |
| --- | --- | --- |
| **Normal map** | 1+ texture samples, decode, tangent basis/light operations. | Giữ trên vật quan trọng ở gần; thử LOD xa ít feature. |
| **Detail albedo/normal** | UV tiling, sample bổ sung, blend/normal combine. | Bỏ ở vật quá xa hoặc khi chi tiết không nhìn thấy. |
| **Parallax** | Nhiều sample lặp theo view direction. | Chỉ dùng nơi tạo chiều sâu có giá trị, cân nhắc geometry/baked normal. |
| **Triplanar** | Có thể sample theo ba trục và blend. | Dùng UV mapping chuẩn khi có thể, tránh vật ít quan trọng. |
| **Procedural noise** | ALU/branch hoặc texture noise sample. | So noise texture với ALU trên GPU mục tiêu. |
| **Transparency / alpha clipping** | Blending/overdraw hoặc discard, có thể giảm early-Z. | Chọn render state phù hợp và đo pixel coverage. |
| **Lighting features** | Thêm loop/light/shadow samples/pass. | Giảm lights/shadows thật sự không cần, dùng quality tiers. |

### Shader keywords vs runtime branching

**Keyword/variant** cho phép trình biên dịch tạo đường code riêng cho một tính năng bật/tắt. Ví dụ material **A** không có detail mapping, material **B** có detail mapping, mỗi variant có thể khác số sample và ALU thực sự. Tuy nhiên quá nhiều keyword tạo **variant explosion**, làm tăng build/compile, thời gian warm-up, kích thước và quản lý content.

**Dynamic branch** chọn đường chạy khi shader thực thi. Nó không tự bảo đảm không sample cả hai nhánh:

- Nếu điều kiện đồng nhất cho draw/warp và compiler/hardware giữ branch thực, có thể bỏ công việc nhánh không chọn.
- Nếu điều kiện khác nhau giữa các pixel trong cùng nhóm thực thi, **divergence** có thể khiến GPU phải xử lý nhiều đường.
- Trong Shader Graph, **Branch node** có thể dẫn tới code tính cả đầu vào hoặc được compiler chuyển đổi theo cách khác; kiểm tra **generated shader/compiled output**, không mặc định branch tiết kiệm sample.
- Shader variants có thể bị **strip trong build** nếu không được tham chiếu; Player có thể khác Editor.

Khi muốn tắt hoàn toàn một feature cho nhóm material LOD thấp, cân nhắc **hai shader/variant được kiểm chứng** thay vì đặt hệ số detail = 0 nhưng vẫn sample texture mỗi fragment. Tuy nhiên phải cân đối số material/variant và thời gian compile; không bật mọi keyword có thể có.

## 10. Ví dụ HLSL hoàn chỉnh: 1 sample so với 2 samples trong URP

Ví dụ dưới đây là **ShaderLab/HLSL cho URP Unlit opaque** sử dụng các macro trong Universal Render Pipeline. Một material **A** chỉ sample Base Map, material **B** sample thêm Mask Map; khi Mask Map là texture trắng, màu hiển thị về lý thuyết tương đương.

Tạo file Shader **`SampleBudgetURP.shader`** trong dự án dùng URP:

```hlsl
Shader "Learning/URP/SampleBudget"
{
    Properties
    {
        _BaseMap ("Base Map", 2D) = "white" {}
        _MaskMap ("Mask Map", 2D) = "white" {}
        [Toggle(_MASK_ON)] _UseMask ("Use Mask", Float) = 0
    }
    SubShader
    {
        Tags
        {
            "RenderPipeline" = "UniversalPipeline"
            "RenderType" = "Opaque"
            "Queue" = "Geometry"
        }
        Pass
        {
            Name "UnlitSampleBudget"
            Tags { "LightMode" = "SRPDefaultUnlit" }

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #pragma shader_feature_local_fragment _MASK_ON
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_BaseMap);
            SAMPLER(sampler_BaseMap);
            TEXTURE2D(_MaskMap);
            SAMPLER(sampler_MaskMap);

            CBUFFER_START(UnityPerMaterial)
                float4 _BaseMap_ST;
                float _UseMask;
            CBUFFER_END

            struct Attributes
            {
                float4 positionOS : POSITION;
                float2 uv : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionHCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionHCS =
                    TransformObjectToHClip(input.positionOS.xyz);
                output.uv = TRANSFORM_TEX(input.uv, _BaseMap);
                return output;
            }

            half4 Frag(Varyings input) : SV_Target
            {
                // Variant A: một sample từ BaseMap.
                half4 color = SAMPLE_TEXTURE2D(
                    _BaseMap, sampler_BaseMap, input.uv);

                #if defined(_MASK_ON)
                    // Variant B: thêm một sample MaskMap.
                    half4 mask = SAMPLE_TEXTURE2D(
                        _MaskMap, sampler_MaskMap, input.uv);
                    color.rgb *= mask.r;
                #endif

                return half4(color.rgb, 1.0h);
            }
            ENDHLSL
        }
    }
}
```

### Tạo hai material A/B

1. Đảm bảo project đang dùng **Universal Render Pipeline** với shader tương thích. Nếu dự án dùng Built-in/HDRP, **không dán shader này và mong nó chạy nguyên trạng**; phải dùng shader/pipeline tương đương.
2. Tạo `SampleA.mat` và `SampleB.mat`, cùng chọn shader `Learning/URP/SampleBudget`.
3. Gán **cùng một Base Map** và UV/tiling/offset cho hai material.
4. Gán **Mask Map trắng** cho B; dùng một texture trắng thực tế, không đổi shader output bằng mặt nạ họa tiết khi đang muốn đo riêng chi phí sample.
5. Trên A, bỏ chọn **Use Mask**; trên B, bật **Use Mask**. Kiểm tra shader variant `_MASK_ON` có thực sự được compile/đưa vào build; nếu build chỉ tham chiếu một material, variant còn lại có thể bị strip.
6. Render trên một mesh opaque cùng UV, camera và lighting (ví dụ quad/plane). Đảm bảo ảnh A/B có màu tương đương trước khi so hiệu năng.

**Giới hạn rõ ràng:** A có một **sample expression** trong fragment path, B có hai khi `_MASK_ON`. Compiler/GPU có quyền tối ưu, và ở GPU nhiều cache, sự chênh lệch có thể rất nhỏ. Material này là **Unlit một pass**, không đại diện đầy đủ cho Lit/PBR, shadow, normal mapping hoặc VFX transparent. Không dùng số liệu A/B của nó để khẳng định mọi shader trong game đều tăng giảm đúng cùng tỷ lệ.

**Không sửa `_UseMask` của một shared material trong code benchmark** rồi nghĩ đó là phép so A/B đáng tin: keyword và shader variant còn cần được cập nhật đúng. Hai material A/B tạo sẵn trong Inspector giúp dễ khóa những khác biệt khác và giữ cả hai variant có cơ hội nằm trong build.

## 11. Ví dụ C#: chuyển material A/B có kiểm soát trong Player

Để so shader trong **cùng một scene và cùng Renderer**, một script runtime có thể chọn hai material được chuẩn bị sẵn. Script chỉ đổi material **ngoài khoảng đo**, không cấp phát/tạo material mỗi frame; sau benchmark cần warm-up riêng cho từng variant để tránh trộn chi phí compile/lazy initialization.

Tạo file **`ShaderMaterialABController.cs`**:

```csharp
using UnityEngine;

public sealed class ShaderMaterialABController : MonoBehaviour
{
    [SerializeField] private Renderer targetRenderer;
    [SerializeField] private Material baselineA;
    [SerializeField] private Material candidateB;

    private Material originalMaterial;
    private bool hasOriginal;

    private void OnEnable()
    {
        if (targetRenderer == null)
        {
            Debug.LogWarning("[SHADER_AB] Missing Renderer.", this);
            return;
        }

        // Bài thử dùng đúng một material trên renderer.
        originalMaterial = targetRenderer.sharedMaterial;
        hasOriginal = true;
    }

    [ContextMenu("Use Baseline Material A")]
    public void UseBaselineA()
    {
        Apply(baselineA, "A");
    }

    [ContextMenu("Use Candidate Material B")]
    public void UseCandidateB()
    {
        Apply(candidateB, "B");
    }

    private void Apply(Material selected, string label)
    {
        if (!Application.isPlaying ||
            targetRenderer == null || selected == null)
        {
            Debug.LogWarning(
                "[SHADER_AB] Enter Play Mode and assign references.",
                this);
            return;
        }

        // Đổi tham chiếu; không chỉnh thuộc tính của material asset.
        targetRenderer.sharedMaterial = selected;
        Debug.Log("[SHADER_AB] Material " + label +
                  " selected. Warm up before capture.", this);
    }

    private void OnDisable()
    {
        if (hasOriginal && targetRenderer != null)
            targetRenderer.sharedMaterial = originalMaterial;
        hasOriginal = false;
    }
}
```

**Cách dùng:** tạo GameObject `ShaderBenchmark`, gắn script, kéo Renderer của mesh thử, `SampleA.mat` và `SampleB.mat` vào các field. Trong Play Mode gọi hai public method từ một panel debug/command trước benchmark. **Không gọi mỗi frame và không ghi log khi đang thu mẫu**. `sharedMaterial` ở đây là cách đổi tham chiếu material của **một Renderer dành riêng cho bài test**; không thay `sharedMaterial.color` hay các thuộc tính dùng chung trên asset.

Script chỉ quản lý **material slot đầu tiên** của renderer; nếu mesh dùng nhiều submeshes/material slots, cần công cụ chọn slot rõ ràng hoặc dùng một mesh thử có một material. Khi object bị disable trong Play Mode, script khôi phục tham chiếu gốc. Nó **không ghi asset lên đĩa**, không đụng Prefab source và không đo GPU time; số liệu phải lấy từ Profiler/GPU capture riêng.

### Vì sao không bật A và B xen kẽ mỗi frame?

Đổi shader variant ngay trong mỗi frame có thể phát sinh chi phí chuyển state, shader warm-up hoặc ảnh hưởng texture residency. Kết quả khi đó đo **cả việc đổi material**, không chỉ shader đang chạy. Nên chạy **mỗi variant theo một cửa sổ đo riêng** với camera path, số vật thể và thời lượng giống nhau, sau đó thử thứ tự `A → B → A` để phát hiện thermal drift.

## 12. Quy trình đo shader cost trên GPU mục tiêu

### Bước 1 — khóa biến ngoài shader

| Yếu tố | Điều kiện cần cố định |
| --- | --- |
| Scene/camera | Cùng mesh, Transform, UV, camera path và vùng pixel bao phủ. |
| Resolution | Cùng viewport, render scale, dynamic resolution policy, MSAA. |
| Lighting/post | Cùng lights, shadows, render features, post-processing. |
| Material | Cùng blend/depth/cull/render queue, khác **chỉ** feature muốn thử. |
| Texture | Cùng Base Map, độ nén/import và texel density; Mask trắng trong ca sample A/B. |
| Build | Cùng Unity/URP version, graphics API, scripting backend và quality. |
| Thiết bị | Cùng GPU, nguồn điện, nhiệt độ hợp lý và chế độ năng lượng. |
| Capture | Cùng warm-up, số frame, profiler flags và định nghĩa GPU time. |

**Lượt kiểm tra nóng (warm):** chạy A cho đến khi shader/material được chuẩn bị, thu GPU times; chạy B tương tự; chạy lại A. **Lượt kiểm tra lạnh (cold):** đo riêng lần đầu xuất hiện B để biết có compilation/upload spike hay không. Không loại mọi frame đầu khỏi báo cáo trải nghiệm chỉ để có kết quả tốt.

### Bước 2 — đo đúng dữ liệu

1. Trên **Player/device đích**, thu **CPU Main/Render Thread** và **GPU frame time** (nếu công cụ hỗ trợ).
2. Mở Frame Debugger/GPU capture để xác nhận hai material sử dụng **cùng pass**, cùng vùng phủ và shader variant khác đúng ý đồ.
3. Ghi **median/p95/p99 GPU time**, không chỉ FPS trung bình; thêm max nếu có hitch.
4. Với GPU profiler có texture-operation counters hoặc shader disassembly, kiểm tra sample instructions và bottleneck cache/bandwidth/ALU.
5. Chụp ảnh A/B cùng camera và đánh giá khác biệt thị giác; nếu chất lượng khác, báo rõ đó là bài toán **performance–quality** chứ không phải phép so tương đương tuyệt đối.
6. Đo memory/texture load time nếu dùng channel packing, đổi resolution, streaming hoặc material LOD.

**Nếu GPU timing unavailable:** ghi rõ “không có dữ liệu GPU hợp lệ”, đừng thay bằng `Time.deltaTime` và đặt nhãn “GPU ms”. Có thể dùng GPU capture/vendor tool hỗ trợ nền tảng hoặc báo cáo giới hạn trước khi đưa kết luận.

### Bước 3 — cô lập nguyên nhân

- **A nhanh hơn B ở GPU**, và có khác biệt sample instruction thực: sample bổ sung **có thể** góp phần tăng chi phí; vẫn kiểm tra ảnh hưởng bandwidth/cache và shader ALU.
- **GPU time như nhau**, nhưng CPU frame time đổi: có thể đang CPU-bound hoặc khác biệt quá nhỏ; không gán nguyên nhân cho shader.
- **GPU time giảm khi bớt sample nhưng FPS không đổi:** có thể bị VSync cap hoặc giới hạn từ CPU; báo GPU headroom cải thiện, không tuyên bố FPS tăng.
- **GPU time giảm khi giảm kích thước particle** nhiều hơn khi giảm samples: overdraw/pixel coverage có thể là nút nghẽn lớn hơn.
- **Sample count giảm mà GPU time tăng:** có thể do shader mới tăng ALU/branch divergence, register pressure, thay compression/format hoặc mất cache locality.

## 13. Ví dụ phân tích hồi quy giữa hai material

Bảng dưới là **số liệu giả định để luyện phân tích**, không phải kết quả Unity Player:

**Điều kiện:** một scene cố định, cùng thiết bị GPU, 1080p, render scale 1, shader/material được warm-up; chạy đủ nhiều frame ở điều kiện không bị FPS cap che hoàn toàn GPU headroom.

| Chỉ số | A — material gọn | B — thêm normal/detail | Chênh lệch |
| --- | ---: | ---: | ---: |
| GPU frame time p50 | 9,8 ms | 11,1 ms | +1,3 ms |
| GPU frame time p95 | 10,8 ms | 13,4 ms | +2,6 ms |
| GPU frame time p99 | 15,3 ms | 19,8 ms | +4,5 ms |
| Đỉnh GPU frame time | 22 ms | 31 ms | +9 ms |
| Texture samples logic trong fragment path đã khảo sát | 2 | 5 | +3 |
| CPU Main Thread p95 | 6,2 ms | 6,3 ms | +0,1 ms |

Với ngân sách 60 FPS `16,67 ms`, p95 của B **vẫn dưới ngưỡng**, nhưng p99 B **vượt ngưỡng**. Tuy nhiên **đừng kết luận ba sample bổ sung là nguyên nhân duy nhất** chỉ dựa vào bảng: B có thể còn decode normal, nhiều ALU, dữ liệu texture khác, thêm shader passes hoặc effects khác. Cần frame capture trong cùng scenario.

### Bài toán chấp nhận hay không?

Giả sử dự án quy định cho đúng scene này:

- GPU p95 không vượt **14,0 ms** để còn dự phòng khoảng 2,67 ms trước 16,67 ms.
- GPU p99 không vượt **18,0 ms**.
- Không được đánh đổi chất lượng phản hồi gameplay quan trọng.

Khi đó B **đạt p95** (13,4 ≤ 14,0) nhưng **không đạt p99** (19,8 > 18,0): cần điều tra spike và cân nhắc LOD/cắt detail cho vật xa. Ngưỡng này là **chính sách ví dụ**, không phải giới hạn bắt buộc của Unity hay mọi GPU.

**Một cải tiến thật** phải được đo lại A/B/A và ghi: shader variant nào, render pipeline nào, texture formats nào, số frame, nhiệt độ thiết bị, chất lượng hình ảnh ra sao, và delta GPU time có ổn định qua nhiều lượt hay không.

## 14. Bài thực hành: tối ưu material tại ShaderSampleLab

**Đề bài:** tạo scene `ShaderSampleLab` trong Unity URP, có camera đứng yên hoặc chạy một tuyến camera cố định, nhiều mesh cùng material `SampleBudget`, một nền đơn giản và một nhóm VFX transparent để so tác động của pixel coverage. Mục tiêu là hiểu chi phí **1 vs 2 texture samples** trong shader mẫu, sau đó thử một cách tối ưu material thực tế bằng **mask packing hoặc giảm detail**.

### Dữ kiện xuất phát

| Mục | Giá trị cho bài tập |
| --- | --- |
| Pipeline | URP, cùng URP/Unity version giữa A và B. |
| Material A/B | `SampleA.mat` bật Mask Off; `SampleB.mat` bật Mask On và mask trắng. |
| Render | 1920 × 1080, render scale 1, same camera/mesh/UV. |
| Số vật thể | 100 mesh opaque giống nhau trong một scene đo; dùng cùng số instance ở mọi ca. |
| Mục tiêu | 60 FPS (budget lý thuyết 16,67 ms). |
| Lượt đo | Warm-up riêng rồi capture ít nhất 3 lượt A/B/A; số frame và thời lượng được ghi. |
| Cấu hình phụ | Ở một phép thử độc lập, thêm 3 lớp khói trong suốt phủ khoảng 25% màn hình. |

### Phần A — kiểm chứng chức năng

1. Tạo `SampleBudgetURP.shader` ở mục 10, hai material A/B và một nhóm 100 mesh. Đảm bảo shader compile trên Player của build target.
2. Gắn `ShaderMaterialABController` vào GameObject độc lập; gán target Renderer để thử chuyển A/B. Với **100 mesh**, cần bảo đảm toàn nhóm dùng cùng material tại mỗi lượt: có thể áp dụng material trong prefab/scene test hoặc mở rộng controller thành công cụ quản lý **mảng Renderer** với kiểm tra số lượng. Code mục 11 chỉ thay **một Renderer**, nên **không được tuyên bố 100 mesh đã đổi** chỉ bằng cách gọi nó một lần.
3. Dùng Mask Map trắng ở B; so screenshot A/B để đảm bảo màu xuất ra tương đương. Kiểm tra keyword `_MASK_ON` và variant trong build.
4. Quan sát trong Frame Debugger hoặc GPU capture: cả A/B có cùng pass/render state, B có đường sample bổ sung về mặt shader source/generation.

### Phần B — benchmark được kiểm soát

5. Chạy Player trên GPU mục tiêu. Ghi Unity/URP version, graphics API, scene, resolution, MSAA, VSync/cap và nhiệt trạng thái.
6. Warm-up A, thu GPU/CPU frame time; warm-up B rồi thu; chạy lại A để đối chiếu nhiệt/scheduler. Ghi median/p95/p99/max và số frame.
7. Nếu không thấy khác biệt đáng kể, **không tăng số samples ngẫu nhiên cho tới khi “phải chậm”**. Kiểm tra diện tích phủ, CPU/GPU bottleneck, texture cache và độ nhạy profiler; nêu kết luận “chưa đủ bằng chứng” khi phù hợp.
8. Chuyển sang phép thử độc lập với **khói transparent phủ 25% màn hình, 3 lớp**, dùng mô hình ở mục 3 để ước lượng sample invocations. Đừng cộng kết quả số ms của phép thử opaque vào phép thử transparent như thể cùng điều kiện.

### Phần C — tối ưu material thực tế

9. Chọn một material trong dự án thử có **metallic, AO, smoothness, detail mask**. Ghi texture slots, UV, resolution, số Sample nodes và các pass thực sự sử dụng.
10. Nếu bốn mask tương thích về UV/độ phân giải, thử pack vào RGBA và sample một lần; kiểm tra sRGB off/linear masks, compression và mapping channel.
11. Kiểm tra screenshot ở camera gần/xa; thay đổi sample count/texture memory/GPU time trên cùng thiết bị. Nếu màu/smoothness bị sai, chưa coi optimization là thành công.
12. Tạo một quality tier không dùng detail normal cho object rất xa; đo riêng LOD switching và hình ảnh pop-in, không làm biến mất thông tin gameplay quan trọng.

### Bảng ghi kết quả

| Ca | Sample logic trong fragment path | GPU p95/p99 | Texture memory | Chất lượng |
| --- | --- | --- | --- | --- |
| A — mask off | 1 trong shader mẫu | Tự đo | Tự đo | So screenshot |
| B — mask on | 2 trong shader mẫu | Tự đo | Tự đo | So screenshot |
| C — packed masks | Ghi sau audit | Tự đo | Tự đo | Kiểm tra kênh |
| D — detail LOD xa | Ghi theo variant/LOD | Tự đo | Tự đo | Kiểm tra pop-in |
| E — transparent stress | Ghi theo shader của effect | Tự đo | Tự đo | Kiểm tra overdraw |

**Tiêu chí đạt:** có mô tả material/pipeline và biến được giữ cố định; A/B cho ảnh tương đương; đo được hoặc báo rõ giới hạn GPU profiling; tối ưu được kiểm chứng bằng **GPU frame time và chất lượng**, không chỉ đếm node; không có regression nghiêm trọng ở material gần/cảnh cần đọc gameplay.

## 15. Chẩn đoán những lỗi tối ưu GPU thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Bớt Sample nodes nhưng FPS không tăng | CPU-bound, VSync cap, coverage nhỏ hoặc compiler đã tối ưu. | GPU ms/counters và diện tích phủ; không dùng FPS một mình. |
| Bỏ một texture mà GPU time tăng | Thay sample bằng ALU nặng, branch divergence hoặc format/cache khác. | Compare shader disassembly, GPU capture, texture format. |
| Mask packing làm smoothness sai | Kênh A/R không đúng, sRGB/linear hoặc compression sai. | Kiểm tra texture import, Shader Graph Split và screenshot. |
| Material A/B trông khác rõ | Mask không trắng, UV khác, alpha/lighting/keyword khác. | Đưa về cùng output trước khi so sample-only. |
| Sample shader hồng ở Player | Shader không tương thích pipeline, thiếu variant hoặc build stripping. | URP asset/shader tags, Player logs, variant references. |
| GPU bị đắt khi nhìn particle | Overdraw và blending nhiều lớp, không chỉ node count. | Giảm pixel coverage/layers, GPU profiler và Frame Debugger. |
| Texture nén làm mask bị bậc | Format/alpha/channels hoặc kích thước không phù hợp. | Test platform override và quality thực. |
| Mipmap off khiến sàn nhấp nháy | Aliasing khi texture minified/nhìn xiên. | Bật mip phù hợp, chọn filtering/anisotropic có kiểm soát. |
| Shader Graph Branch không bỏ samples | Compiler tính hai nhánh hoặc branching không hiệu quả. | Generated shader/compiled code và đo GPU trên target. |
| Nhiều shader variants làm giật lúc đầu | Compilation/warm-up hoặc texture upload. | Đo cold vs warm, quản lý keywords/variants. |
| GPU p95 giảm nhưng loading tăng mạnh | Đẩy công việc sang preload/warm-up. | Báo cả thời gian tải, RAM và frame pacing. |
| Kết quả PC khác mobile | Kiến trúc GPU, tile-based renderer, memory bandwidth và compression. | Benchmark trực tiếp trên thiết bị đích. |
| Shader nhanh nhưng hình ảnh thiếu chi tiết | Cắt feature ở vật quan trọng gần camera. | Kiểm tra art direction, gameplay readability, LOD distances. |

## 16. Tự kiểm tra kiến thức

1. **Texture asset**, **texture binding**, **sample expression** và **memory read** khác nhau thế nào?
2. Tại sao một sample instruction không nhất thiết tương ứng một texel hoặc một lần đọc DRAM?
3. Nếu cùng Mask Map được sample ba lần cùng UV để đọc R/G/A, có thể viết lại ra sao?
4. Với 1920 × 1080, 25% diện tích, 3 lớp transparent và 4 samples/fragment, ước lượng có bao nhiêu sample expressions?
5. Tại sao số samples giảm một nửa không có nghĩa GPU frame time giảm một nửa?
6. **Channel packing** giúp gì và ba điều kiện nào phải kiểm tra trước khi pack?
7. Vì sao không được tắt mipmaps hàng loạt chỉ để giảm chi phí lấy mẫu?
8. Một Shader Graph **Branch** có bảo đảm bỏ qua texture sample của nhánh không chọn không?
9. Shader keywords giúp tắt feature nhưng có rủi ro gì khi số keyword tăng lớn?
10. Ví dụ shader URP trong bài có bao nhiêu sample expressions khi Mask Off và Mask On?
11. Vì sao shader Unlit A/B không đủ kết luận về shader PBR Lit có shadow và normal?
12. Frame Debugger có cho biết chính xác từng shader mất bao nhiêu mili giây GPU không?
13. Nếu cả A và B hiển thị 60 FPS nhưng GPU p95 B cao hơn 2,5 ms, nên diễn giải thế nào?
14. Khi build material A/B, tại sao cần bảo đảm cả hai variant tồn tại trong Player?
15. Trong bài thực hành, nếu controller chỉ thay một Renderer nhưng có 100 mesh, kết luận “đã đổi toàn bộ scene sang B” có hợp lệ không?

**Gợi ý tự đối chiếu:**

1. Asset là dữ liệu, binding là tham chiếu khi render, sample expression là câu lệnh logic và memory read là hoạt động phần cứng/caching thực tế.
2. Filtering/mips/cache/compiler ảnh hưởng số texel và memory operations thực.
3. Sample một lần thành `half4 mask`, sau đó dùng `mask.r`, `mask.g` và `mask.a`.
4. `1920 × 1080 × 0,25 × 3 × 4 = 6.220.800` sample expressions theo mô hình.
5. GPU còn chịu ALU, bandwidth, overdraw, shader passes, cache và CPU/VSync bottleneck.
6. Có thể giảm fetch/binding; kiểm tra cùng UV, resolution, color space/compression và nhu cầu load.
7. Mipmaps giảm aliasing, cải thiện sampling/cache khi texture ở xa; tắt có thể tệ hơn.
8. **Không.** Generated code và GPU branching khác nhau; đo variant thực.
9. **Variant explosion:** build size, compile/warm-up time và quản lý material/stripping phức tạp.
10. Off: **1** Base Map; On: **2** (Base Map + Mask Map), theo fragment path minh họa.
11. Lit có nhiều ALU, shadow/lighting/normal decode, pass và memory traffic khác.
12. **Không.** Dùng GPU Profiler/capture khi nền tảng hỗ trợ.
13. GPU headroom của B thấp hơn; cần đo GPU ms/tail latency và cân đối budget dù FPS bị cap.
14. Variant có thể bị strip khi không được tham chiếu, làm phép thử không chạy đúng code mong muốn.
15. **Không.** Script chỉ đổi slot material đầu của một Renderer, phải đổi và xác minh cả nhóm.

**Kết luận:** tối ưu shader trong Unity không phải cuộc thi đếm ít node nhất. Hãy xác định **GPU bottleneck**, hiểu texture sampling cùng cache/bandwidth/ALU, giảm sample thực sự dư thừa, pack masks khi cùng UV/quy tắc dữ liệu, chọn normal/detail theo LOD và quản lý shader variants hợp lý. Luôn đo **GPU frame time, phân vị chậm và chất lượng hình ảnh** trong cùng scenario trên Player của thiết bị đích; chỉ chấp nhận thay đổi khi lợi ích GPU được kiểm chứng mà không làm mất thông tin gameplay.
