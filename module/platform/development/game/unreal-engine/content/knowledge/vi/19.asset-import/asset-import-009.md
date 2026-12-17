# Kiểm tra kích thước, chất lượng và phụ thuộc của gói tài nguyên trước tích hợp

Trong chương **Nhập tài nguyên** của mô-đun **GAME_UNREAL_ENGINE**, một gói tài nguyên có thể chứa Static Mesh, Skeletal Mesh, texture, material, animation, âm thanh, Niagara System, Blueprint hoặc plugin. Mục tiêu của quy trình này là quyết định **gói đã đủ điều kiện đi vào dự án Unreal Engine hay cần sửa trước**. Một gói mở được trong Content Browser chưa chắc đúng tỉ lệ, đủ phụ thuộc, đạt chất lượng khi chạy hoặc nằm trong ngân sách tài nguyên của nền tảng phát hành.

Bài học áp dụng cho quy trình làm game bằng **Blueprint và C++**, nơi Actor/Component và Gameplay Framework sử dụng các tài nguyên trong màn chơi, hiệu ứng Niagara và hệ hoạt ảnh. Kết quả kiểm tra là đầu vào cho bước tích hợp, kiểm thử, đo hiệu năng và đóng gói theo nền tảng đích.

## 1. Mục tiêu và điều kiện đầu vào

Sau bài này, người học có thể:

- Phân biệt kích thước tệp nguồn, dung lượng asset trong dự án, dung lượng sau cook và mức tiêu thụ bộ nhớ lúc chạy.
- Đối chiếu mesh, texture, material, animation, VFX và âm thanh với tiêu chí chất lượng phù hợp gameplay và nền tảng đích.
- Lần theo **hard reference**, **soft reference**, phụ thuộc plugin và phụ thuộc bên ngoài bằng công cụ trong Unreal Editor.
- Kiểm thử gói trong môi trường cách ly, ghi bằng chứng và đưa ra quyết định **Đạt / Cần sửa / Chặn tích hợp**.

Trước khi kiểm tra cần biết ít nhất: **phiên bản Unreal Engine**, **nền tảng đích** (ví dụ Windows, Android), **mức chất lượng mục tiêu**, **vai trò sử dụng** (nhân vật chính, đạo cụ, nền, UI, hiệu ứng), **ngân sách kỹ thuật** và **đường dẫn gói được bàn giao**. Không có một giới hạn số polygon, độ phân giải texture hay số MiB đúng cho mọi dự án.

### Ba cổng chấp nhận tối thiểu

| Cổng | Câu hỏi cần trả lời | Ví dụ bằng chứng |
| --- | --- | --- |
| **Kích thước và hiệu năng** | Dữ liệu sau nhập/cook và chi phí runtime có nằm trong ngân sách của nền tảng đích? | Size Map, Asset Audit, chỉ số streaming, profiling trong màn chơi thử |
| **Chất lượng và tính đúng đắn** | Asset có hiển thị, hoạt động và đáp ứng yêu cầu hình ảnh/gameplay không? | Ảnh chụp viewport, bảng lỗi import, thử animation, collision, âm thanh, Niagara |
| **Phụ thuộc và khả năng đóng gói** | Mọi tham chiếu cần thiết có tồn tại, đúng phiên bản và được đưa vào bản build? | Reference Viewer, danh sách plugin, log cook/package, chạy bản build thử |

**Quy tắc:** thiếu một phụ thuộc bắt buộc hoặc lỗi cook nghiêm trọng phải được xử lý trước khi tích hợp vào nhánh dự án chính, dù asset nhìn vẫn ổn trong Editor.

## 2. Hiểu đúng các loại “kích thước”

| Loại kích thước | Đo ở đâu / phản ánh điều gì? | Nguy cơ hiểu nhầm |
| --- | --- | --- |
| **Tệp nguồn / gói tải về** | FBX, glTF, USD, WAV, PNG, TGA, ZIP; phục vụ bàn giao và nhập | ZIP nhỏ không đồng nghĩa asset tiêu thụ ít VRAM |
| **Dung lượng asset trong project** | Các tệp `.uasset`, `.uexp` và dữ liệu liên quan sau khi import | Dữ liệu Editor có thể khác dữ liệu platform đã cook |
| **Dung lượng sau cook / package** | Nội dung đóng gói cho đúng target platform và cấu hình | Phụ thuộc format, nén, shader, loại asset và cấu hình build |
| **Bộ nhớ tại runtime** | RAM, VRAM, texture streaming pool, tài nguyên có resident | Asset được stream hoặc chia sẻ; không thể suy ra trực tiếp từ kích thước `.uasset` |
| **Chi phí khung hình** | CPU/GPU time, draw calls, vật lý, animation, Niagara | Tệp nhỏ vẫn có thể gây tốn GPU do overdraw, shader hoặc số lần vẽ |

Ví dụ, texture nguồn là PNG 4K có thể được import thành texture sử dụng định dạng nén GPU khác nhau trên PC và điện thoại. Ngân sách **download/package** và ngân sách **RAM/VRAM** vì thế cần được đánh giá riêng.

### Ước lượng nhanh bộ nhớ texture

Với texture vuông kích thước `W × H`, không tính overhead, nếu định dạng nén GPU dùng `b` byte cho mỗi pixel thì:

```text
Dung lượng mip gốc ≈ W × H × b
Tổng các mip ≈ dung lượng mip gốc × 4/3
```

Hệ số `4/3` là xấp xỉ khi có đầy đủ chuỗi mipmap cho texture 2D; kích thước block, padding, streaming, virtual texture và format đích có thể làm số thực tế khác đi.

**Ví dụ minh họa trên PC:** 12 texture 4096 × 4096 dùng BC7 (xấp xỉ 1 byte/pixel) sẽ có:

- Một texture: `4096 × 4096 × 1 = 16 MiB` ở mip lớn nhất; khoảng **21,33 MiB** nếu tính cả chuỗi mip.
- Mười hai texture độc lập: khoảng **256 MiB** nếu toàn bộ mip đều resident.
- Nếu cả 12 texture phù hợp để giảm xuống 2048 × 2048, tổng ước lượng còn khoảng **64 MiB** (giảm 4 lần).

Đây là **ước lượng về phần dữ liệu texture** theo giả định nêu trên, không phải kết quả đo mức sử dụng VRAM của dự án. Trên Android, định dạng nén GPU thường khác BC7; phải đo lại theo platform thực tế. Không tự động giảm đồng loạt xuống 2K khi chưa xem texture nào cần độ sắc nét ở khoảng cách nhìn gần.

### Đặt ngân sách có ngữ cảnh

Hãy lập bảng trước khi import, chẳng hạn:

| Hạng mục | Ngân sách mẫu cho một gói đạo cụ | Cách xác minh |
| --- | --- | --- |
| Texture được tải trong cảnh thử | Tối đa **128 MiB** theo giả định thử nghiệm | Quan sát residency/streaming và số liệu trên thiết bị đích |
| Phụ thuộc bị thiếu | **0** đối với asset sẽ sử dụng | Reference Viewer, thông báo lỗi và log cook |
| Lỗi import hoặc compile material | **0 lỗi** chưa xử lý | Message Log, Material Editor |
| Kết quả build thử | **Cook/package thành công** | Log build và chạy bản packaged |
| Hình ảnh / gameplay | Đúng với tiêu chuẩn của dự án | Ảnh đối chiếu, thử collision, animation, VFX |

**128 MiB ở bảng trên chỉ là ngân sách do nhóm giả định cho bài tập**, không phải khuyến nghị chung của Unreal Engine.

## 3. Kiểm tra chất lượng theo loại tài nguyên

Không đánh giá chất lượng bằng số lượng polygon hoặc độ phân giải đơn lẻ. Mỗi loại asset cần được xem trong vai trò sử dụng và khoảng cách quan sát thực tế.

| Nhóm | Kiểm tra trọng tâm | Dấu hiệu phải sửa |
| --- | --- | --- |
| **Static Mesh** | Đơn vị và tỉ lệ (mặc định 1 Unreal Unit = 1 cm), pivot, hướng trục, normal/tangent, UV, LOD hoặc Nanite phù hợp, collision, số material slot | Mesh quá lớn/nhỏ, mặt bị đen/do normal, collision chặn sai, pivot khó đặt, mesh có chi tiết không cần thiết |
| **Skeletal Mesh / Animation** | Skeleton và bone hierarchy, skin weight, root motion, retargeting, chuyển động trong Anim Blueprint, clip looping | Biến dạng chi, nhảy vị trí, thiếu bone/animation, mismatch skeleton |
| **Texture** | Kích thước phù hợp texel density, sRGB đúng loại bản đồ, alpha, mipmap, compression và texture group | Normal map bị xử lý như màu, texture mờ/nhòe quá mức, seam lộ, mất alpha |
| **Material / Material Instance** | Parent material, texture parameter, shader compile, các biến thể cần dùng, chi phí shading | Thiếu parent/texture, material tím/đen/bất thường, shader lỗi, overdraw cao |
| **Niagara / VFX** | Emitter, renderer, mesh/sprite/material liên quan, giới hạn particle, overdraw, vòng đời hiệu ứng | VFX biến mất sau package, hiệu ứng quá dày, particle không dừng, thiếu material |
| **Audio** | Format import, số kênh, sample rate, âm lượng, điểm cắt/loop, Sound Cue/MetaSound liên quan | Rè/clipping, loop có tiếng “tách”, âm lượng lệch lớn, mất cue |
| **Blueprint / Actor** | Component reference, class dependency, asset path, biến exposed, tính đúng đắn khi spawn và khi load level | Compile warning/error, `None` reference, class/plugin không tồn tại |

### Mesh: các vấn đề thường bị bỏ sót

1. **Tỉ lệ, trục và pivot:** thả mesh vào level kiểm tra bằng vật chuẩn (cửa, nhân vật, cube 100 cm). Pivot cần hữu ích cho việc đặt Actor, gắn Component hoặc xoay vật thể.
2. **Normal, tangent và UV:** bật ánh sáng đủ tương phản để phát hiện bề mặt lỗi. Kiểm tra UV texture có bị kéo méo; nếu dự án dùng **static baked lighting**, kiểm tra thêm UV lightmap theo yêu cầu của pipeline. Nếu dùng Lumen/dynamic lighting, không áp đặt lightmap UV như một điều kiện tuyệt đối.
3. **Hình học và collision:** kiểm tra tỷ lệ chi tiết ở khoảng cách camera sử dụng, collision đơn giản/phức tạp theo gameplay, khả năng di chuyển của nhân vật. Bật Nanite không tự loại bỏ chi phí material, collision hay mọi vấn đề với mesh động.
4. **LOD:** với mesh không dùng Nanite, xem chuyển mức LOD có pop rõ hay không; với mesh dùng Nanite, đánh giá hiệu năng và chất lượng thực tế trong cảnh mục tiêu.

### Texture và material: kiểm tra cả cấu hình import

- Texture **Base Color/Albedo** thường dùng sRGB, còn **Normal**, Roughness, Metallic, AO và các kênh dữ liệu phải dùng cấu hình màu/nén phù hợp. Normal map cần được nhận dạng và xử lý theo preset normal.
- Texture mask gộp kênh (ví dụ ORM: Occlusion, Roughness, Metallic) phải khớp với cách parent material đọc từng kênh. Không mặc định mọi gói đều dùng thứ tự kênh giống nhau.
- Xem độ sắc nét ở kích cỡ hiển thị thực và khi camera di chuyển. Kiểm tra mipmap, filtering, anisotropy, texture streaming và các cảnh báo stream pool.
- Đếm **material slot** và xem material nào thật sự cần. Nhiều slot trên một mesh có thể tăng số lần vẽ, kể cả khi texture có kích thước nhỏ.
- Shader phức tạp, translucent particle và vật liệu masked có chi phí phụ thuộc vào lượng pixel bị xử lý/overdraw, không thể chấm đạt chỉ dựa vào số MB.

### Animation, Niagara, âm thanh

- Thử animation ở trạng thái **idle → di chuyển → tương tác** hoặc các trạng thái liên quan; xem root motion và chuyển hướng khớp quy tắc Gameplay Framework.
- Chạy Niagara ở số lượng instance dự kiến trong level. Quan sát hiệu ứng tràn màn hình, giới hạn spawn, pooling/destroy sau khi kết thúc và các dependency vào material/mesh/texture.
- Nghe audio trên thiết bị và mức âm lượng gần môi trường thực; kiểm tra cue, tham số âm thanh, loop và việc asset có bị bỏ khỏi bản package.

## 4. Kiểm tra phụ thuộc: từ một mesh tới toàn bộ chuỗi tham chiếu

Một asset hiếm khi đứng độc lập. Ví dụ:

```mermaid
flowchart LR
    L["Level"] --> A["BP_Pickup Actor"]
    A --> M["SM_Pickup"]
    A --> S["Niagara System"]
    M --> I["MI_Pickup"]
    I --> P["M_Pickup Parent"]
    I --> T["T_Pickup BaseColor / Normal / Mask"]
    S --> V["Niagara Emitter và Material VFX"]
```

Nếu gói chỉ có `SM_Pickup` và `MI_Pickup` nhưng thiếu `M_Pickup`, mesh có thể hiển thị sai hoặc material không hoạt động. Nếu `BP_Pickup` tham chiếu một Niagara System nằm ở plugin chưa được bật, lỗi có thể chỉ lộ ra khi mở level, spawn Actor hoặc cook.

### Nhận diện bốn dạng phụ thuộc

1. **Hard reference:** tham chiếu trực tiếp từ asset/class này sang asset/class khác. Chúng có thể khiến tài nguyên liên quan được load cùng; cần xem các chuỗi hard reference lớn không cần thiết.
2. **Soft reference:** đường dẫn hoặc `TSoftObjectPtr`/`TSoftClassPtr` được resolve khi cần. Giảm tải trực tiếp nhưng cần xác minh **đường dẫn hợp lệ** và **asset có được cook/package** qua map, Asset Manager, Primary Asset Label hoặc cấu hình tương ứng.
3. **Phụ thuộc plugin / engine / mã:** shader, class C++, Blueprint parent, plugin Niagara, MetaSound hoặc plugin từ bên thứ ba. Bản build cần đúng phiên bản, nền tảng và cấu hình plugin.
4. **Phụ thuộc bên ngoài:** FBX nguồn, texture gốc, font, thư viện DCC, quyền sử dụng, tài liệu thông số và bản gốc để có thể reimport về sau. Chúng thường không nằm trong đồ thị Reference Viewer nhưng vẫn quan trọng cho việc bảo trì.

### Công cụ sử dụng trong Unreal Editor

| Công cụ | Cách dùng | Giới hạn cần nhớ |
| --- | --- | --- |
| **Reference Viewer** | Mở trên asset hoặc thư mục để xem referencer/dependency; dùng tùy chọn hiển thị hard/soft và chiều sâu liên kết | Không tự chứng minh asset được cook hoặc load đúng trong mọi đường chạy runtime |
| **Size Map** | Xem ước lượng quy mô asset và nhóm dependency để tìm nhánh bất thường | Số liệu có thể chứa dependency dùng chung; không cộng các nhánh tùy tiện để coi là VRAM duy nhất |
| **Asset Audit / Audit Assets** | Đối chiếu metadata và số liệu kích thước/cook theo dữ liệu platform có sẵn trong phiên bản Editor | Kết quả phụ thuộc trạng thái cook, target platform và cấu hình |
| **Message Log / Output Log** | Đọc lỗi import, missing asset, shader compile, Blueprint và cook | Không thay được kiểm tra hành vi trong bản packaged |
| **Asset validation / Editor Utility** | Kiểm tra quy ước tên, metadata, asset type hoặc luật của nhóm theo lô | Luật tự viết chỉ phát hiện những điều đã được mô tả rõ |

**Cách lần tham chiếu:** chọn asset đầu vào → mở Reference Viewer → kiểm tra các dependency trực tiếp và gián tiếp → mở asset phụ thuộc nghi vấn → đối chiếu với danh mục gói → thử load, cook và chạy. Nếu asset từng đổi tên/di chuyển, kiểm tra redirector trong workspace thử và sửa tham chiếu phù hợp; không giả định redirector sẽ luôn giải quyết được đường dẫn soft reference lưu ngoài Editor.

**Cảnh báo với soft reference:** asset có thể được load thành công trong Editor do nội dung còn sẵn trên đĩa, nhưng biến mất khỏi bản packaged nếu không nằm trong tập tài nguyên cần cook. Vì vậy, **thử bản build đóng gói** là một bước bắt buộc khi xác nhận hoàn chỉnh phụ thuộc runtime.

## 5. Quy trình kiểm tra trước tích hợp

### Bước 1 — Ghi nhận gói bàn giao

Tạo bản ghi tối thiểu cho **từng asset**, không chỉ tên tệp ZIP:

| Trường | Ví dụ |
| --- | --- |
| Package ID / version | `Props_Warehouse_v1.2` |
| Unreal Engine và target | UE 5.x; Windows; mức chất lượng mục tiêu |
| Nguồn và giấy phép sử dụng | Nhà cung cấp, URL/đơn hàng, license, điều kiện ghi công (nếu có) |
| Danh sách nội dung | Mesh, texture, material, Blueprint, Niagara, audio, plugin |
| Phụ thuộc ngoài gói | Parent material, project plugin, skeleton dùng chung |
| Cấu hình và nguồn | File gốc DCC, export settings, scale, tên skeleton, texture channel mapping |
| Ngưỡng chấp nhận | Kích thước package/runtime, chất lượng hình ảnh, hiệu năng, lỗi cho phép |

Nếu nguồn có checksum (ví dụ SHA-256), đối chiếu trước khi import để phát hiện bản bàn giao hỏng hoặc sai phiên bản. Với plugin hoặc script từ bên thứ ba, cần xác minh nguồn và khả năng tương thích trước khi bật trong dự án.

### Bước 2 — Rà soát cấu trúc và ngân sách sơ bộ

- Đếm tệp theo loại, phát hiện bản trùng, file thiếu, tên mơ hồ, độ phân giải texture không hợp lý hoặc tệp quá lớn bất thường.
- Xác định asset nào dùng gần camera, asset nào lặp lại hàng trăm lần và asset nào chỉ chạy ngắn hạn. Một prop lặp lại nhiều instance có rủi ro hiệu năng khác một cinematic hero asset.
- Kiểm tra đuôi file, naming convention, thư mục, source file và bản quyền. Xác nhận các file `.uasset` được tạo cho phiên bản Unreal Engine tương thích; không mặc định asset từ Engine mới có thể mở bằng Engine cũ.
- Ghi một **danh sách nghi vấn** để kiểm tra thực tế, không đánh trượt chỉ vì ZIP lớn.

### Bước 3 — Import thử trong project hoặc nhánh cách ly

Dùng project thử có **đúng phiên bản engine và plugin dự kiến**, hoặc môi trường preview dành riêng cho gói. Nhập vào vùng rõ ràng, ví dụ `/Game/ThirdParty/Preview_Warehouse/`, và lưu lại import settings.

Sau import, mở từng loại đại diện trong Editor, đọc warning/error; kiểm tra scale, trục, normal, UV, skeleton, texture settings, parent material. Không đưa bản import này thẳng vào level sản xuất trước khi đạt cổng kiểm tra.

### Bước 4 — Kiểm tra trực quan và gameplay

Tạo level thử nhỏ có ánh sáng, mặt sàn, camera và vật chuẩn; đặt asset ở khoảng cách nhìn thường gặp. Kiểm tra các trạng thái quan trọng:

- Static Mesh có đúng pivot, tỷ lệ, bóng, va chạm, LOD/Nanite và material không.
- Skeletal Mesh có gắn vào Actor/Anim Blueprint được không, animation có gãy/hụt/không khớp root motion không.
- Niagara có hiển thị đúng khi spawn, loop hoặc kết thúc không; sound có phát đúng cue và không clipping không.
- Blueprint có compile và thực thi được trong tình huống gameplay tối thiểu không.

Ghi ảnh/video trước–sau nếu phải sửa import settings. Một lỗi “có thể sửa sau” vẫn phải có người chịu trách nhiệm và tiêu chí nghiệm thu.

### Bước 5 — Truy phụ thuộc và thử load

- Mở Reference Viewer cho asset trọng tâm và những Blueprint/level có sử dụng chúng.
- Kiểm tra parent material, texture parameter, skeleton, sound, Niagara renderer, soft path và plugin.
- Phân loại phụ thuộc: **nằm trong gói**, **có sẵn ổn định trong project**, **cần bổ sung/phiên bản khác**, **không rõ nguồn**.
- Tạm coi là **chặn tích hợp** nếu bắt buộc mà còn thiếu, bất tương thích hoặc chưa rõ quyền sử dụng.
- Thử trường hợp load động bằng Blueprint/C++ theo đúng cách asset sẽ được tạo ra trong game; chỉ mở asset thủ công trong Editor chưa đủ.

### Bước 6 — Đo kích thước và chi phí trên mục tiêu

Đối chiếu Size Map và Asset Audit với ngân sách, sau đó chạy cảnh thử với số lượng instance đại diện. Các công cụ và lệnh hữu ích (tùy platform và phiên bản Engine) gồm:

- `stat unit`: quan sát thời gian Game/Draw/GPU để nhận biết nút thắt khung hình.
- `stat gpu` hoặc công cụ GPU profiler tương ứng: phân tích chi phí render khi được hỗ trợ.
- `stat streaming`: theo dõi texture streaming và áp lực lên texture pool.
- `memreport -full` / Unreal Insights khi phù hợp: khảo sát bộ nhớ và đối chiếu trước–sau khi thêm gói.
- **Cook/package cho target**, đọc log và chạy bản packaged: xác nhận kích thước thực tế cùng tính đầy đủ asset.

Đo cùng **map, camera, độ phân giải, mức chất lượng, số lượng instance và thiết bị** trước–sau; nếu không, khác biệt có thể đến từ môi trường đo thay vì gói tài nguyên. Phân tích **thời gian khung hình (ms)** song song FPS để phát hiện tác động nhỏ nhưng tích lũy.

### Bước 7 — Quyết định và lưu bằng chứng

Mỗi lỗi có: asset, loại lỗi, mức độ, cách tái hiện, bằng chứng, người xử lý, phiên bản đã thử lại. Chỉ chuyển gói sang tích hợp khi các điều kiện chặn đã được giải quyết.

| Trạng thái | Tiêu chí | Hành động |
| --- | --- | --- |
| **ĐẠT** | Đủ dependency, không có lỗi import/cook quan trọng, chất lượng và ngân sách đạt | Đưa vào dự án theo quy trình tích hợp; lưu bản ghi và cấu hình import |
| **CẦN SỬA** | Chưa đạt tiêu chí có thể xử lý, ví dụ texture quá lớn hoặc LOD pop; dependency vẫn đủ | Tối ưu/reimport trong nhánh thử; đo và nghiệm thu lại |
| **CHẶN TÍCH HỢP** | Thiếu parent/skeleton/plugin bắt buộc, asset không chạy trong packaged build, lỗi nghiêm trọng hoặc không xác định được quyền sử dụng | Yêu cầu bổ sung/sửa từ nguồn; không dùng gói trong nhánh phát hành |

## 6. Tình huống thực hành: gói đạo cụ kho hàng

Nhóm phát triển cần một gói đạo cụ cho level kho hàng. Gói có:

- **3 Static Mesh**, **3 Material Instance**, **12 texture 4K** (trong ví dụ đều giả định BC7 trên PC, có đầy đủ mip và không chia sẻ dữ liệu), **1 Niagara System**, **2 âm thanh**.
- Target thử: **Windows**, chế độ chất lượng do nhóm chọn; ngân sách minh họa cho **phần texture resident của gói là 128 MiB**.
- Danh sách dependency chỉ ra một Material Instance trỏ đến parent material `M_Warehouse_Master`, nhưng asset này **không có trong gói** và cũng **chưa có trong project thử**.
- Trong level thử, mesh đặt đúng tỉ lệ, nhưng một mesh có collision bao cả lối đi khiến nhân vật không thể đi qua.

### Phân tích

**Cổng kích thước:** 12 texture × khoảng 21,33 MiB/texture = **xấp xỉ 256 MiB**, vượt ngân sách 128 MiB theo giả định tất cả mip resident. Đây là tín hiệu cần ưu tiên kiểm tra texture ở xa camera, không phải kết luận ngay rằng VRAM thực tế luôn dùng 256 MiB. Nếu 12 texture đều có thể giảm còn 2K mà vẫn đạt yêu cầu hình ảnh, ước lượng còn **64 MiB**; sau đó phải import lại và đo trên bản build.

**Cổng chất lượng:** mesh có collision sai phải chỉnh collision hoặc dùng cấu hình collision phù hợp và thử lại lối đi; số triangle hay dung lượng mesh không giúp phát hiện lỗi gameplay này.

**Cổng phụ thuộc:** thiếu `M_Warehouse_Master` là lỗi **chặn tích hợp**. Cần lấy đúng parent material và các texture/parameter liên quan, hoặc thay bằng parent đã được nhóm duyệt, rồi xác minh lại bằng Reference Viewer và package thử. Không sửa bằng cách gán material tùy ý chỉ để xóa warning.

**Quyết định:** **CHẶN TÍCH HỢP** ở thời điểm kiểm tra. Khi parent material và collision đã được sửa, thử tiếp cấu hình texture, so sánh chất lượng và đo lại; gói chỉ chuyển sang ĐẠT nếu vượt qua đầy đủ ba cổng.

### Mẫu biên bản rút gọn

```text
Package: Props_Warehouse_v1.2
Engine/target: UE 5.x / Windows (ghi bản patch và cấu hình thực tế)
Người kiểm tra / ngày: ...
Phạm vi: 3 mesh, 3 MI, 12 texture, 1 Niagara System, 2 audio
Kích thước: texture estimate 256 MiB; budget mẫu 128 MiB -> CẦN SỬA
Chất lượng: SM_A collision chặn lối đi -> CẦN SỬA
Phụ thuộc: thiếu M_Warehouse_Master -> CHẶN
Build thử: chưa được chấp nhận đến khi dependency đầy đủ
Bằng chứng: ảnh cảnh thử, Reference Viewer, số liệu Size Map,
           log import/cook, kết quả chạy packaged build sau sửa
Quyết định hiện tại: CHẶN TÍCH HỢP
Điều kiện mở chặn: đủ parent, collision đạt, texture đạt và package PASS
```

## 7. Các sai lầm cần tránh

1. **Dùng kích thước ZIP hoặc `.uasset` làm đại diện cho VRAM.** Hãy đo texture residency và bộ nhớ runtime trên target.
2. **Chỉ kiểm tra asset đơn lẻ trong Content Browser.** Phải thử cả Actor/Component, animation, Niagara và chuỗi dependency khi thực sự load.
3. **Cho rằng Reference Viewer bảo đảm đầy đủ asset cho cook.** Soft reference và Asset Manager/cook rules vẫn cần được xác minh bằng packaged build.
4. **Áp một ngưỡng “mọi texture đều 2K”, “mọi mesh đều N polygon”.** Chất lượng cần gắn với vai trò hình ảnh, khoảng cách camera, số lượng instance và thiết bị.
5. **Bỏ qua plugin, version và nguồn asset.** Asset có thể hoạt động trong Editor của người tạo nhưng thất bại trên máy build hoặc target khác.
6. **Chỉ xét hình ảnh mà quên gameplay.** Collision, socket, pivot, skeleton, root motion, âm lượng và thời gian sống của VFX đều là tiêu chí chất lượng.
7. **Đo trong các cảnh không tương đương.** Đổi đồng thời camera, độ phân giải hoặc số instance làm cho số liệu trước–sau không còn giá trị so sánh.

## 8. Checklist nghiệm thu trước khi tích hợp

- [ ] Đã ghi rõ phiên bản Unreal Engine, platform, role của asset và ngân sách áp dụng.
- [ ] Đã đối chiếu danh mục bàn giao, bản gốc để reimport, nguồn và điều kiện sử dụng.
- [ ] Import thử thành công; không còn warning/error nghiêm trọng chưa xử lý.
- [ ] Mesh, texture, material, animation, Niagara, audio và Blueprint liên quan đã được thử trong cảnh đại diện.
- [ ] Đã đối chiếu quy mô asset/texture, số liệu runtime và ngân sách bằng công cụ phù hợp.
- [ ] Mọi hard/soft reference cần thiết và plugin dependency đã được kiểm tra.
- [ ] Đã thử cook/package và chạy trên nền tảng đích hoặc môi trường tương đương được nhóm chấp nhận.
- [ ] Các lỗi blocking được xử lý; biên bản có kết quả, bằng chứng và phiên bản đã xác minh.

**Nguyên tắc kết thúc:** một gói tài nguyên chỉ sẵn sàng tích hợp khi **đúng nội dung, có đủ phụ thuộc và đáp ứng giới hạn kỹ thuật trong cách sử dụng thực tế**. Việc đạt yêu cầu trong Editor là điều kiện ban đầu; kết quả trên bản build cho nền tảng đích mới khẳng định khả năng triển khai.
