# Kiểm tra pixel art, co giãn và hình ảnh trên nhiều màn hình

## Mục tiêu học tập

Một sprite 16×16 có thể trông sắc nét ở cửa sổ Game view 1280×720 nhưng bị nhòe trên điện thoại, một đường gạch Tilemap có thể xuất hiện khe trắng khi camera di chuyển, hoặc nút Pause có thể nằm dưới camera trước của máy. Đây không chỉ là vấn đề “độ phân giải cao hay thấp”: chất lượng hình ảnh 2D còn phụ thuộc **Pixels Per Unit (PPU), bộ lọc texture, phép phóng đại, viewport, camera, Sprite Atlas và bố cục UI**.

Bài thuộc chương **Phát triển 2D** của module **GAME_UNITY**. Kiến thức liên kết việc tạo scene, GameObject/prefab, C# và MonoBehaviour, hình ảnh, âm thanh, vật lý 2D, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Thiết lập **đơn vị pixel art**, PPU, texture import và camera orthographic nhất quán.
2. Giải thích vì sao **phóng đại số nguyên** giữ pixel đều, còn phóng đại phân số có thể khiến cạnh/hình chuyển động không ổn định.
3. Cấu hình **Pixel Perfect Camera** trên URP 2D, phân biệt Crop Frame, Grid Snapping và Upscale Render Texture.
4. Phát hiện **blur, shimmering, jitter và khe hở Tilemap** mà không làm sai physics hoặc animation.
5. Tách quy tắc co giãn **thế giới pixel art** khỏi quy tắc co giãn **HUD**, xử lý Safe Area và tỉ lệ màn hình.
6. Ghi log thông tin camera/sprite bằng C#, lập ma trận kiểm thử ở Editor và build nhiều thiết bị.
7. So sánh chất lượng hình ảnh, kích thước vùng nhìn và chi phí GPU/CPU dựa trên dữ liệu đo.

> **Nguyên tắc:** “pixel-perfect” nói về **cách ảnh nguồn được lấy mẫu, sắp vị trí và phóng lên pixel màn hình**. Nó không tự bảo đảm giao diện đọc tốt, vùng chơi hợp lý hay FPS ổn định trên mọi thiết bị.

---

## 1. Năm tầng có thể làm pixel art hiển thị sai

~~~mermaid
flowchart TD
    A["Sprite nguồn<br/>kích thước, pivot, PPU"] --> B["Import<br/>Point, compression, mipmaps"]
    B --> C["Scene<br/>SpriteRenderer, Tilemap, scale"]
    C --> D["Camera<br/>Orthographic, Pixel Perfect, viewport"]
    D --> E["Render/scale<br/>RenderTexture, filter, post-processing"]
    E --> F["Màn hình<br/>aspect ratio, safe area, DPI"]
    F --> G["Người chơi thấy hình cuối"]
~~~

| Triệu chứng | Tầng cần xem đầu tiên | Điều thường bị nhầm |
| --- | --- | --- |
| Sprite nhòe khi phóng lớn | **Filter Mode**, compression, AA, scale cuối | Tăng texture resolution không luôn giải quyết. |
| Một pixel art trông to/nhỏ hơn sprite khác | **Pixels Per Unit**, Rect, Transform scale | Không phải camera phải đổi size riêng cho từng sprite. |
| Cạnh pixel rung khi cuộn màn hình | Camera/Transform ở **tọa độ lẻ**, xử lý pixel snapping | Không nhất thiết là bug Rigidbody2D. |
| Tilemap có đường mảnh giữa hai ô | **Atlas padding**, texture sampling, grid, camera scale | Đổi Cell Gap tùy tiện có thể chỉ che triệu chứng. |
| HUD bị cắt ở màn dài hoặc màn tai thỏ | Canvas Scaler, anchors, **Screen.safeArea** | Pixel Perfect Camera không tự sửa UI. |
| Một phần map mất ngoài màn | **Tỉ lệ màn hình** và chính sách crop/extend | “Full screen” không có nghĩa cùng vùng gameplay. |

Phương pháp đúng là **giữ cố định các tầng khác, thay một thông số và quan sát ảnh**. Đừng cùng lúc sửa PPU, camera size, atlas padding và CanvasScaler rồi không biết thay đổi nào có hiệu lực.

## 2. Chọn một hệ quy chiếu pixel art trước khi làm scene

### 2.1. Pixels Per Unit là gì?

**PPU** cho biết bao nhiêu pixel nguồn tương ứng với một Unity world unit trước khi áp dụng Transform scale.

Ví dụ dùng quy ước:

| Asset | Kích thước nguồn | PPU | Kích thước danh nghĩa trong world |
| --- | --- | ---: | --- |
| Tile cỏ | 16×16 px | 16 | 1×1 unit |
| Nhân vật | 32×32 px | 16 | 2×2 unit |
| Cửa lớn | 48×64 px | 16 | 3×4 unit |
| Một sprite UI độc lập | 24×24 px | Theo quy tắc UI | Không suy kích thước HUD chỉ từ PPU thế giới |

Công thức cho sprite chưa bị Transform scale:

\[
\text{world width}=\frac{\text{sprite width (px)}}{\text{PPU}},\qquad
\text{world height}=\frac{\text{sprite height (px)}}{\text{PPU}}.
\]

Ở ví dụ trên, mọi sprite gameplay cùng **PPU = 16** và Transform scale thường **(1,1,1)**. Nếu Sprite 32×32 có PPU 32 thay vì 16, nó rộng 1 unit và trông nhỏ bằng nửa thiết kế khi đứng cạnh tile 16×16 PPU 16.

**Không có PPU chuẩn bắt buộc là 16/32/100.** Hãy chọn theo kích thước tile, tốc độ nhân vật, vùng nhìn và pipeline asset của dự án; sau đó áp dụng nhất quán. Một số asset đặc biệt vẫn có thể dùng PPU khác khi đó là quyết định có chủ đích.

### 2.2. Import Texture đúng cho pixel art

Trong Inspector của sprite, kiểm tra:

- **Texture Type = Sprite (2D and UI)**; Sprite Mode = Single hoặc Multiple theo spritesheet.
- **Pixels Per Unit = 16** theo ví dụ.
- **Filter Mode = Point (no filter)** để phóng lớn không trộn màu các texel lân cận.
- **Compression = None** cho bài lab so chất lượng gốc; với build mobile có thể phải chọn định dạng nén, nhưng phải so chất lượng pixel art và memory thực tế.
- **Mip Maps**: thường **tắt** cho pixel art 2D hiển thị ở tỉ lệ nguyên, cố định gần Camera; nếu game có zoom xa/thu nhỏ, cần thử một chiến lược sampling khác thay vì cấm mipmaps trong mọi trường hợp.
- **Max Size** đủ lớn để không tự giảm kích thước spritesheet; kiểm tra **Platform Overrides** của Android/iOS/PC.
- **Pivot** đúng vị trí thiết kế. Nếu cần ràng lưới pixel, dùng Pivot theo pixel nguyên; các pivot nửa pixel có thể làm sprite lệch pha trên grid.

Với spritesheet và animation, kiểm tra **Sprite Editor**: mỗi frame cắt đúng mép pixel, pivot thống nhất giữa các frame, không để phần hình rung vì pivot khác nhau. Mã game có thể di chuyển đúng nhưng hình vẫn nhảy vì animation import sai.

Nguồn: [Chuẩn bị sprite cho Pixel Perfect Camera — Unity 6 URP](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/2d-urp/2d-pixelperfect/prep-sprites).

## 3. Camera orthographic và phép đổi từ pixel sang world

Với Camera **Orthographic**, `Camera.orthographicSize` biểu diễn **nửa chiều cao world units** của vùng nhìn. Nếu thiết kế màn tham chiếu cao `H_ref` pixel ở PPU `p`:

\[
\text{Orthographic Size tham khảo}=\frac{H_{\rm ref}}{2p}.
\]

Ví dụ **Reference Resolution = 320×180**, **PPU = 16**:

\[
\text{Orthographic Size}=\frac{180}{2\times16}=5{,}625.
\]

Vùng world lý thuyết tương ứng là:

- **Chiều cao:** \(180/16=11{,}25\) unit.
- **Chiều rộng ở 16:9:** \(320/16=20\) unit.

Nếu dùng **Pixel Perfect Camera**, component có thể **tính và ghi đè kích thước/cách render camera** tùy chế độ và viewport. Công thức 5,625 là **điểm đối chiếu lý thuyết**, không phải yêu cầu vừa ép `Camera.orthographicSize` thủ công mỗi frame vừa để Pixel Perfect Camera điều khiển.

### 3.1. “Nhìn thấy bao nhiêu thế giới?” phụ thuộc aspect ratio

Với một Camera orthographic thông thường giữ nguyên half-height:

\[
\text{world width} = 2\,\text{orthographicSize}
                      \times \frac{\text{viewport width}}{\text{viewport height}}.
\]

Nếu vẫn giữ chiều cao 11,25 unit:

| Aspect ratio | Chiều rộng world xấp xỉ | Hệ quả |
| --- | ---: | --- |
| 16:9 | 20,00 unit | Đúng khung tham chiếu 320×180. |
| 4:3 | 15,00 unit | Bị giảm tầm nhìn ngang nếu không letterbox/đổi policy. |
| 19,5:9 landscape | 24,375 unit | Thấy thêm hai bên nếu không crop. |

**Đừng mặc định mở rộng tầm nhìn luôn tốt.** Trong game platformer, nhìn xa hơn có thể lộ spawn, bí mật hoặc cho người chơi lợi thế so với thiết kế; crop quá nhiều lại có thể khiến chướng ngại xuất hiện muộn. **Phạm vi gameplay cần được kiểm thử**, không chỉ chọn tỉ lệ dựa trên thẩm mỹ.

## 4. Phóng đại số nguyên và bài toán nhiều độ phân giải

Khi ảnh nguồn thấp được hiển thị ở kích thước cao hơn, tỉ lệ **số nguyên** giúp mỗi pixel nguồn có cùng số pixel màn hình trên mỗi chiều, tránh việc pixel rộng 4 và 5 điểm ảnh xen kẽ.

Nếu chọn **giữ trọn khung 320×180 và thêm viền khi cần**, hệ số phóng nguyên lớn nhất cho màn `W×H` là:

\[
s=\left\lfloor\min\left(\frac{W}{320},\frac{H}{180}\right)\right\rfloor.
\]

Khi `s ≥ 1`, vùng ảnh được phóng thành `(320s)×(180s)`; phần dư có thể được letterbox/pillarbox/windowbox **theo chính sách ứng dụng**.

| Màn hình | Hệ số nguyên tối đa | Ảnh gameplay ở tỉ lệ nguyên | Phần dư nếu căn giữa |
| --- | ---: | --- | --- |
| 1280×720 (16:9) | 4× | 1280×720 | 0 px |
| 1920×1080 (16:9) | 6× | 1920×1080 | 0 px |
| 1366×768 (~16:9) | 4× | 1280×720 | Trái/phải 43 px, trên/dưới 24 px |
| 1440×1080 (4:3) | 4× | 1280×720 | Trái/phải 80 px, trên/dưới 180 px |
| 2340×1080 (~19,5:9 landscape) | 6× | 1920×1080 | Trái/phải 210 px |

**Các phép tính trong bảng là mô hình “integer scale + căn giữa + giữ nguyên 320×180”**, không phải cam kết Pixel Perfect Camera sẽ tự tạo chính xác các mép viền đó ở mọi `Crop Frame`. Nếu thiết lập **không crop/cho xem thêm thế giới/Stretch Fill**, vùng nhìn và quy tắc lấy mẫu sẽ khác.

Ở viewport **nhỏ hơn Reference Resolution**, công thức có thể cho `s = 0`; không có phép phóng nguyên dương giữ đủ mọi pixel theo cách này. Cần **chọn reference nhỏ hơn, cho phép downscale có kiểm soát, thay layout hoặc giới hạn độ phân giải hỗ trợ**.

### Ba lựa chọn sản phẩm

| Chính sách | Lợi ích | Đổi lại |
| --- | --- | --- |
| **Giữ khung và viền** | Pixel đều, gameplay FOV nhất quán. | Có vùng đen/viền trên màn hình khác aspect. |
| **Mở rộng khung thấy thêm thế giới** | Dùng thêm diện tích màn, ít viền. | Gameplay FOV thay đổi; cần thiết kế map/AI/camera bounds. |
| **Stretch để phủ hết màn** | Không có viền. | Có thể phóng phân số/làm pixel không đều hoặc xuất hiện filter blur/shimmer. |

Không thể đồng thời bảo đảm **giữ nguyên FOV, phủ kín mọi tỉ lệ màn hình và mỗi pixel nguồn luôn chiếm số nguyên pixel màn hình** nếu kích thước không tương thích. Đó là **ràng buộc hình học**, không phải lỗi Unity.

## 5. Pixel Perfect Camera trên Unity 6 và URP 2D

**Quan trọng về phiên bản:** trong **Unity 6 URP 2D**, Pixel Perfect Camera được tích hợp trong bộ công cụ URP/Universal 2D, dùng component tương ứng với `UnityEngine.Rendering.Universal`. **Không cài thêm bộ Pixel Perfect độc lập dành cho Built-in Render Pipeline** chỉ để dùng với URP; các phiên bản cũ/Built-in có API và tên field khác. Với project đang dùng Built-in, kiểm tra gói `2D Pixel Perfect` và tài liệu đúng phiên bản.

### 5.1. Thiết lập tối thiểu

1. Tạo project bằng **Universal 2D template** hoặc xác nhận pipeline đang chạy **URP với 2D Renderer**.
2. Kiểm tra sprite có **PPU 16**, Filter Point và Compression None cho lab.
3. Gắn **Pixel Perfect Camera** vào **Main Camera**, giữ Camera orthographic.
4. Đặt **Asset Pixels Per Unit = 16**, **Reference Resolution = 320×180**.
5. Chọn **Grid Snapping** và **Crop Frame** theo bảng bên dưới; thử từng lựa chọn riêng trong Game view.
6. Điều chỉnh **Sorting Layer/Order in Layer** của SpriteRenderer và Tilemap; kiểm tra shader tương thích URP 2D.
7. Bật mô phỏng các aspect/resolution trong Game view rồi xác minh trên bản build.

### 5.2. Hai nhóm tùy chọn khác nhau

| Tùy chọn URP Pixel Perfect Camera | Ý nghĩa |
| --- | --- |
| **Grid Snapping = None** | Không dùng cơ chế canh lưới đặc thù cho sprite. |
| **Grid Snapping = Pixel Snapping** | Canh vị trí vẽ SpriteRenderer lên lưới pixel; **không sửa Transform/gameplay physics**. |
| **Grid Snapping = Upscale Render Texture** | Render cảnh lên texture trung gian ở độ phân giải phù hợp, rồi phóng lên viewport. Có thể giúp ổn định pixel khi sprite xoay/dịch, nhưng cần thử bộ lọc và tỉ lệ màn. |
| **Crop Frame = None** | Không áp dụng crop kiểu viền của Pixel Perfect Camera; có thể thấy thêm thế giới. |
| **Pillarbox/Letterbox/Windowbox** | Thêm vùng viền bên cạnh/trên dưới hoặc cả hai để giữ khung tham chiếu theo lựa chọn. |
| **Stretch Fill** | Lấp đầy viewport; có lựa chọn **Point** hoặc **Retro AA** khi phiên bản hỗ trợ. |

**Point** cho cạnh cứng nhưng khi stretch phân số có thể xuất hiện pixel placement không đều/shimmer. **Retro AA** có thể làm mềm cạnh để giảm rung. Với pixel art cạnh vuông tuyệt đối, không nên coi bộ lọc “trông mượt” là tự động đúng phong cách.

**Upscale Render Texture không miễn phí**: có render target/phép upscale bổ sung, và hậu kỳ/render scale/camera stacking có thể tác động đến ảnh cuối. Đừng bật AA, bloom, dynamic resolution hoặc camera post-processing chỉ vì được xem là mặc định đẹp; hãy thử chúng với pixel art gốc.

Tài liệu: [Pixel Perfect Camera — URP Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/2d-urp/2d-pixelperfect/ref), [Configure Pixel Perfect Camera](https://docs.unity.com/en-us/engine/6000.5/manual/unity2d/2d-urp/2d-pixelperfect/configure).

### 5.3. Lưới biên tập và vị trí sprite

Với **PPU = 16**, một pixel nguồn tương ứng `1/16 = 0,0625` world unit. Khi sắp tile, bạn có thể dùng **Grid/Snap** theo bước `1/16` hoặc các bội số phù hợp.

**Không làm tròn vị trí Rigidbody2D để “fix pixel art” trong `FixedUpdate`** nếu điều đó phá tốc độ, raycast, collision hoặc interpolation. Phân biệt:

- **Gameplay Transform:** mô phỏng di chuyển liên tục, va chạm chính xác.
- **Visual sprite/camera:** được căn lưới lúc render theo Pixel Perfect Camera hoặc bộ giải pháp hiển thị có kiểm soát.

Nếu sprite 32×32 được lấy Pivot ở nửa pixel không đồng nhất giữa các frame animation, camera canh pixel vẫn có thể tạo rung nội bộ. Sửa **sprite slicing/pivot** trước khi đổ lỗi cho chuyển động Player.

## 6. Camera đi theo Player: giảm jitter mà không hỏng vật lý

### Vì sao màn hình rung khi theo nhân vật?

Có nhiều chuỗi cập nhật khác nhau:

~~~text
Input → Physics FixedUpdate (Rigidbody2D)
     → Update / Animator / SpriteRenderer
     → Camera follow (thường LateUpdate)
     → Pixel Perfect Camera render snapping / upscale
     → Hình cuối
~~~

Các frame render và physics tick không phải lúc nào cũng trùng. Một camera đọc Transform ở thời điểm không phù hợp hoặc được cập nhật sau/before các hệ thống khác có thể khiến Player lắc 1 pixel dù vận tốc trung bình đúng.

Các bước chẩn đoán:

1. Thử **camera đứng yên** trước. Nếu vẫn rung, xem sprite animation pivot, sampling texture và code điều khiển Transform.
2. Nếu chỉ rung khi camera di chuyển, kiểm tra **camera update phase**, smoothing/damping và thứ tự đọc Player.
3. Nếu Player có `Rigidbody2D` chạy trong `FixedUpdate`, thử `Rigidbody2D.interpolation` khi phù hợp để hình render mượt hơn giữa physics step.
4. Thử **Grid Snapping** và **Upscale Render Texture** của Pixel Perfect Camera ở cùng một vận tốc và cùng độ phân giải; chụp chuỗi frame.
5. Nếu dùng Cinemachine, kiểm tra **integration tương thích Pixel Perfect** của phiên bản Cinemachine/URP; không gắn thêm nhiều script cùng thay Camera.orthographicSize hoặc transform sau khi pipeline đã điều chỉnh.
6. Kiểm thử cả tốc độ rất chậm như **0,5 pixel nguồn/frame tham chiếu** và tốc độ cao. Pixel snapping có thể tạo các bước nhảy có chủ đích; tiêu chí cần xác định là **pixel ổn định** hay **chuyển động mượt**, vì hai mục tiêu có thể xung đột.

**Một pixel nhảy đều trên lưới khác với lỗi hình rung bất thường.** Với phong cách retro, việc di chuyển theo nấc pixel có thể đúng thiết kế. Với game có camera mềm, có thể ưu tiên mượt chuyển động rồi chấp nhận thay đổi pixel placement có kiểm soát.

## 7. Tilemap, Sprite Atlas và các đường khe trắng

Một lỗi phổ biến là **seams**: khi camera pan chậm, giữa các tile 16×16 xuất hiện đường mảnh có màu nền.

### Kiểm tra theo thứ tự

| Nơi kiểm | Dấu hiệu | Giải pháp phù hợp |
| --- | --- | --- |
| **PPU của tile** | Cell 1 unit nhưng tile có PPU khác 16. | Đồng nhất PPU và Grid Cell Size theo thiết kế. |
| **Transform/Grid** | Scale X/Y không nguyên, Tilemap hoặc parent bị scale lẻ. | Trả scale về 1 nếu có thể; di chuyển/snap theo grid khi biên tập. |
| **Texture filtering** | Cạnh tile lấy màu lân cận ngoài vùng cần thiết. | Point, no mipmaps cho lab; kiểm tra atlas Filter Mode. |
| **Sprite Atlas packing** | Khi đóng gói, lấy mẫu nhầm pixel tile bên cạnh. | Dùng **Padding** và **Alpha Dilation/extrusion** thích hợp, kiểm tra Pack Preview. |
| **Sprite slicing** | Rect bị cắt lệch một pixel hoặc dính nền trong suốt. | Sửa Sprite Editor, cell rect, pivot và border. |
| **Camera/viewport** | Seams chỉ xuất hiện lúc di chuyển hoặc scale phân số. | Pixel Perfect Camera và chính sách integer scaling. |
| **Shader/2D Lights** | Chỉ lỗi dưới Light 2D/normal map/texture sampling. | Kiểm vật liệu, normal, secondary textures và atlas sau build. |

**Sprite Atlas** có các tùy chọn **Padding** (khoảng cách giữa sprite) và **Alpha Dilation** (mở rộng màu biên vào pixel trong suốt) để hạn chế màu bị kéo từ sprite kề. Khi đóng gói, cần kiểm tra Filter Mode và Compression của **atlas cuối**; cài đặt trên ảnh nguồn chưa chắc đủ để mô tả toàn bộ atlas build. Unity 6 sử dụng Sprite Atlas V2 cho workflow mới.

**Đừng sửa bằng cách cho các tile đè lên nhau 0,01 world unit hoặc đổi PPU 16 thành 15,99** ngay từ đầu. Cách đó có thể che khe trắng trong một cảnh nhưng tạo lỗi collider/tile alignment và animation về sau.

### Khi shader làm Pixel art mềm đi

- URP 2D Light, Shadow, Normal Map và các shader tùy biến có thể tạo **gradient màu** bên trong pixel vuông. Điều đó là phong cách shading, không nhất thiết do texture bị blur.
- Bloom, post-process antialiasing, camera render scale và thao tác stretch cuối có thể làm **rìa pixel không còn sắc nét**.
- Chụp A/B **tắt hậu kỳ**, giữ sprite import/camera không đổi, rồi bật từng hiệu ứng. Nếu một effect cố ý làm mịn, ghi rõ quy tắc nghệ thuật thay vì coi mọi blur là bug.

Nguồn: [Sprite Atlas Inspector — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/sprite/atlas/sprite-atlas-reference).

## 8. Phân biệt hình ảnh gameplay và giao diện người dùng

**World pixel art** và **HUD** không nhất thiết cần cùng reference resolution.

Ví dụ:

- World game: **320×180**, PPU 16, phóng lên màn bằng Pixel Perfect Camera.
- HUD chứa chữ, nút, máu, bản đồ nhỏ: có thể dùng **Canvas Screen Space – Overlay** và **Canvas Scaler – Scale With Screen Size**, Reference Resolution **1920×1080** để giữ kích thước đọc được trên thiết bị.
- Một HUD retro chỉ dùng sprite pixel art có thể cần cách phóng nguyên riêng, không áp tùy tiện các giá trị fractional scale của CanvasScaler.

### 8.1. Canvas Scaler và anchors

| Cấu hình | Khi dùng |
| --- | --- |
| **Constant Pixel Size** | Giao diện cố định theo pixel màn, ít thích ứng kích thước khác nhau nếu không xử lý riêng. |
| **Scale With Screen Size** | UI co giãn theo Reference Resolution, hữu ích cho HUD responsive. |
| **Match Width Or Height** | Điều chỉnh trọng số width/height; không biến mọi layout thành “tự động an toàn”. |
| **Expand/Shrink** | Điều chỉnh theo quan hệ giữa viewport và reference resolution; kiểm tra ảnh có thể bị chừa khoảng/cắt theo layout. |
| **Anchors/RectTransform** | Giữ nút bám góc/trung tâm/biên; quan trọng ngang với Canvas Scaler. |
| **LayoutGroup/ContentSizeFitter** | Bố trí số lượng phần tử thay đổi, chú ý xung đột điều khiển kích thước. |

**Khác biệt quan trọng:** Canvas Scaler có thể tạo hệ số **phân số**. Đó là bình thường với text/UI vector hoặc UI hiện đại, nhưng có thể làm icon pixel art HUD bị blur dù thế giới game vẫn sắc nét. Có thể tách **pixel-art gameplay** và **UI đọc được ở độ phân giải thực** bằng canvas/texture policy riêng.

### 8.2. Safe Area của màn hình có notch/cutout

`Screen.safeArea` trả về **hình chữ nhật pixel của vùng màn có thể hiển thị an toàn**, gốc tọa độ Unity ở **góc dưới trái**. Nút Pause bám “trên phải màn hình” không nên tự ý nằm sát toàn bộ `Screen.width×Screen.height` nếu máy có camera cutout/bo góc.

Một bố cục phổ biến:

~~~text
FullScreenCanvas (Screen Space Overlay)
└── SafeAreaRoot (RectTransform, stretch theo vùng an toàn)
    ├── TopBar (nút Pause, Score)
    ├── BottomControls (joystick, jump)
    └── HUD prompts
~~~

Script mẫu tạo vùng an toàn cho **một RectTransform con trực tiếp** của canvas fullscreen. Tạo `UiSafeAreaFitter.cs`:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(RectTransform))]
public sealed class UiSafeAreaFitter : MonoBehaviour
{
    private RectTransform panel;
    private Rect lastSafeArea;
    private Vector2Int lastSize;

    private void Awake()
    {
        panel = GetComponent<RectTransform>();
    }

    private void OnEnable()
    {
        lastSize = Vector2Int.zero;
        ApplyIfChanged();
    }

    private void LateUpdate()
    {
        // Chỉ ghi anchors khi độ phân giải/safeArea đã đổi.
        ApplyIfChanged();
    }

    private void ApplyIfChanged()
    {
        int width = Screen.width;
        int height = Screen.height;
        if (width <= 0 || height <= 0)
            return;

        Rect safe = Screen.safeArea;
        var size = new Vector2Int(width, height);

        if (size == lastSize && safe == lastSafeArea)
            return;

        lastSize = size;
        lastSafeArea = safe;

        Vector2 min = new Vector2(
            safe.xMin / width, safe.yMin / height);

        Vector2 max = new Vector2(
            safe.xMax / width, safe.yMax / height);

        panel.anchorMin = min;
        panel.anchorMax = max;
        panel.offsetMin = Vector2.zero;
        panel.offsetMax = Vector2.zero;
    }
}
~~~

**Điều kiện áp dụng:** parent của `SafeAreaRoot` phải là một RectTransform **phủ toàn bộ vùng UI tương ứng với `Screen.width/height`**, ví dụ root Canvas Screen Space – Overlay fullscreen. Nếu parent chỉ chiếm một phần màn, ở canvas camera/RenderTexture, multi-display hoặc UI Toolkit, phép chuẩn hóa phải đổi theo viewport/pixelRect và hệ tọa độ thực tế. Không dùng script này để xử lý **camera crop bars**; nếu gameplay letterbox và HUD muốn nằm **trong vùng game** thay vì toàn màn, cần căn theo **vùng viewport** riêng.

Trên một số cấu hình Android, nếu Player window đã được hệ điều hành giới hạn bên trong safe area thì `Screen.safeArea` có thể bằng toàn bộ window; hãy kiểm tra **giá trị thực trên build**, không suy từ ảnh chụp thiết bị.

Nguồn: [Screen.safeArea](https://docs.unity3d.com/ScriptReference/Screen-safeArea.html), [RectTransform anchors](https://docs.unity3d.com/ScriptReference/RectTransform.html), [Canvas Scaler](https://docs.unity3d.com/Manual/script-CanvasScaler.html).

## 9. C# kiểm tra màn hình, vùng nhìn và Sprite import lúc chạy

Dùng một script **chỉ đọc** để ghi các thông tin trước/sau khi chuyển độ phân giải. Script này **không tự chỉnh Camera** vì Pixel Perfect Camera và camera controller có thể sở hữu cấu hình đó.

Tạo `PixelArtScreenAudit.cs` và gắn lên GameObject riêng:

~~~csharp
using UnityEngine;

public sealed class PixelArtScreenAudit : MonoBehaviour
{
    [SerializeField] private Camera gameCamera;
    [SerializeField] private SpriteRenderer sampleSprite;
    [SerializeField, Min(1)] private int referenceWidth = 320;
    [SerializeField, Min(1)] private int referenceHeight = 180;
    [SerializeField, Min(1)] private int assetsPPU = 16;

    [ContextMenu("Audit Pixel Art Screen")]
    public void Audit()
    {
        int w = Screen.width;
        int h = Screen.height;

        if (w <= 0 || h <= 0)
        {
            Debug.LogWarning("Không có viewport hợp lệ.", this);
            return;
        }

        float exactScale = Mathf.Min(
            (float)w / referenceWidth,
            (float)h / referenceHeight);

        int integerScale = Mathf.FloorToInt(exactScale);
        int imageWidth = integerScale * referenceWidth;
        int imageHeight = integerScale * referenceHeight;

        // Đây là tính toán cho chính sách giữ toàn bộ
        // reference frame và căn giữa, KHÔNG đọc crop mode.
        Debug.Log(
            $"Screen={w}x{h}, Aspect={(float)w / h:F3}; " +
            $"Reference={referenceWidth}x{referenceHeight}, " +
            $"IntegerScale={integerScale}x; " +
            $"IntegerImage={imageWidth}x{imageHeight}, " +
            $"Margins={Mathf.Max(0, w - imageWidth)} px X / " +
            $"{Mathf.Max(0, h - imageHeight)} px Y; " +
            $"SafeArea={Screen.safeArea}",
            this);

        if (integerScale < 1)
            Debug.LogWarning(
                "Màn nhỏ hơn reference: không có scale nguyên >= 1.",
                this);

        if (gameCamera != null)
        {
            float idealOrtho =
                (float)referenceHeight / (2f * assetsPPU);

            Debug.Log(
                $"Camera={gameCamera.name}; " +
                $"Orthographic={gameCamera.orthographic}; " +
                $"OrthoSize={gameCamera.orthographicSize:F3}; " +
                $"IdealRefOrtho={idealOrtho:F3}; " +
                $"PixelRect={gameCamera.pixelRect}",
                gameCamera);
        }

        if (sampleSprite == null || sampleSprite.sprite == null)
            return;

        Sprite sprite = sampleSprite.sprite;
        Texture2D texture = sprite.texture;

        Debug.Log(
            $"Sprite={sprite.name}, Rect={sprite.rect}, " +
            $"PPU={sprite.pixelsPerUnit}, " +
            $"RendererScale={sampleSprite.transform.lossyScale}; " +
            $"Filter={(texture != null ? texture.filterMode.ToString() : "none")}; " +
            $"MipLevels={(texture != null ? texture.mipmapCount : 0)}",
            sampleSprite);

        if (!Mathf.Approximately(sprite.pixelsPerUnit, assetsPPU))
            Debug.LogWarning(
                "PPU sprite khác Asset Pixels Per Unit của camera.",
                sampleSprite);
    }
}
~~~

### Cách diễn giải kết quả

- `IntegerScale` và `Margins` là **bài tính giả định theo khung cố định**, không phải giá trị `Current Pixel Ratio` đang dùng của Pixel Perfect Camera. Hãy đọc **Pixel Perfect Camera Inspector** để biết thực tế.
- `OrthoSize` có thể khác giá trị lý thuyết trong chế độ Pixel Perfect/crop; log là dữ liệu để so sánh, **không tự kết luận lỗi**.
- `Sprite.rect` là vùng sprite trong texture; `texture.filterMode` và `mipmapCount` cho biết dữ liệu runtime, nhưng texture trong **Sprite Atlas** có thể có tình trạng đóng gói riêng. Phải kiểm tra **atlas sau packing/build** khi lỗi chỉ xuất hiện trong bản build.
- `RendererScale` không phải kích thước cuối trên màn hình; nó còn chịu camera và phép upscale.
- Chạy audit khi ở 1280×720, 1366×768, 4:3 và điện thoại landscape; ghi giá trị thực thay vì chỉ chụp thumbnail Game view.

## 10. Ma trận kiểm thử đa màn hình

| ID | Môi trường/thao tác | Tiêu chí PASS |
| --- | --- | --- |
| **R01** | 1280×720, reference 320×180 | Pixel nguyên 4× theo chính sách viền, không blur bất thường. |
| **R02** | 1920×1080 | Pixel nguyên 6×; sprite/tile cùng kích thước tương đối. |
| **R03** | 1366×768 | Kiểm tra viền/Stretch Fill theo cấu hình; không khẳng định 4,27× là pixel-perfect nguyên. |
| **R04** | 1440×1080 (4:3) | Gameplay không mất nút, vùng nhìn/crop đáp ứng thiết kế. |
| **R05** | 2340×1080 (màn dài) | Không thấy ngoài map/địch spawn quá sớm nếu chọn mở rộng FOV; UI ở safe area. |
| **R06** | Window resize liên tiếp trong PC build | Camera/viewport/UI cập nhật, không kẹt kích thước cũ. |
| **P01** | Player di chuyển 0,5 pixel tham chiếu/frame | Nhìn chuyển động camera/sprite và xác nhận policy snapping/mượt. |
| **P02** | Camera pan rất chậm quanh Tilemap | Không có seams/nhòe bất thường; pivot, atlas, scale đúng. |
| **P03** | Animation Idle→Run 8 frame | Chân/vị trí sprite không nhảy vì pivot khác giữa frame. |
| **P04** | Sprite quay 30° hoặc scale 1,5× | Kiểm tra chất lượng theo policy; không áp đặt “pixel-perfect nguyên” cho phép biến đổi không nguyên. |
| **A01** | Bật/tắt Sprite Atlas | Không xuất hiện màu/đường viền từ sprite kề, padding đúng. |
| **A02** | Android vs PC build, platform compression | Cạnh sprite và màu alpha không bị artefact vượt ngưỡng. |
| **U01** | UI ở góc có notch/cutout | Không bị che nút Pause/Jump/joystick; vùng an toàn đúng build. |
| **U02** | Font và icon UI ở các hệ số CanvasScaler | Text đọc được, pixel icon không blur ngoài chính sách nghệ thuật. |
| **U03** | Chuyển landscape/portrait nếu được hỗ trợ | Layout và safe area cập nhật, không sai vị trí input. |
| **F01** | URP 2D Light, post-processing, antialias | Phong cách pixel art đúng, không nhòe không mong muốn. |
| **F02** | Development Build thiết bị đích | CPU/GPU frame time p95 và memory đạt ngân sách sản phẩm. |

**Mỗi ca nên lưu:** độ phân giải **thực**/aspect, Editor vs build, thiết bị/OS/Graphics API, cấu hình pipeline, PPU, Camera Pixel Perfect, UI Canvas Scaler, expected/actual, ảnh hoặc video, trạng thái PASS/FAIL. Cảnh "rung" nên có **video chuyển động**, vì ảnh tĩnh khó chứng minh.

### Cách ghi mức lỗi

- **BLOCKER:** UI điều khiển bị che hoặc camera cắt mất vùng thiết yếu cho gameplay.
- **HIGH:** sprite/tile seam lộ rõ liên tục, đối tượng gameplay nhìn sai gây nhầm thông tin.
- **MEDIUM:** shimmer xuất hiện ở một số màn hình hoặc khi xoay/zoom nhanh, nhưng gameplay vẫn hiểu được.
- **LOW:** khác biệt thẩm mỹ nhỏ và có thể sửa theo kế hoạch.

Đây là **phân loại đề xuất cho bài lab**, không phải chuẩn bắt buộc của Unity hay hệ thống QA của mọi dự án.

## 11. Đo hiệu năng và chất lượng ảnh đúng cách

Trong Editor, dùng **Window > Analysis > Profiler** và **Frame Debugger**; kiểm tra **CPU, GPU, Rendering, UI/Canvas** trên build phù hợp. Những cấu hình phóng hình khác nhau có thể thay đổi render target memory, chi phí upscale, postprocessing và fill-rate.

| Phép đo | Cách thử | Diễn giải |
| --- | --- | --- |
| **Frame time p50/p95 (ms)** | So trong cùng scene, cùng thiết bị, cùng camera path. | Giúp thấy spike; không chỉ nhìn FPS trung bình. |
| **GPU time** | Đo khi thiết bị/Graphics API hỗ trợ. | Phát hiện chi phí hậu kỳ, overdraw, upscale/2D Lights. |
| **RenderTexture memory** | Memory Profiler, so bật/tắt Upscale Render Texture. | Đổi chất lượng lấy thêm buffer/chi phí. |
| **UI rebuild/canvas cost** | Profiler với nhiều nút/text/animation UI. | CanvasScaler/safe area chỉ là một phần UI cost. |
| **Sprite Atlas/texture memory** | Kiểm atlas packed, mipmaps, compression overrides. | Cạnh sắc nét chưa chắc đồng nghĩa asset tối ưu memory. |
| **Visual pass** | Chụp chuỗi frame, screenshot/video build. | Sửa shimmer, seam, crop mà số CPU không thể phát hiện. |

Ví dụ ngân sách ở **60 FPS** là khoảng **16,67 ms/frame**; ở **30 FPS** là khoảng **33,33 ms/frame**. Đây là **ngân sách lý tưởng**, không phải kết quả đo. Một màn hình 2340×1080 có nhiều pixel hơn 1280×720, nhưng nếu game dùng low-res RenderTexture/letterbox thì **chi phí render thực** không chỉ tỷ lệ theo số pixel vật lý; phải đo thật.

**A/B test có kiểm soát:** cùng một scene và đường di chuyển camera, so **A: không Pixel Perfect Camera**, **B: Pixel Snapping**, **C: Upscale Render Texture**; giữ nguyên asset import, post-processing, GPU resolution và UI. Đừng đồng thời đổi Render Scale, texture compression, atlas và PPU giữa A/B/C.

## 12. Bài thực hành: platformer 2D trên ba kiểu màn hình

### Dữ kiện

Game platformer có nhân vật 32×32 px, Tilemap 16×16 px, nền parallax và HUD (HP, nút Pause, Jump):

- **PPU world = 16**, Transform scale danh nghĩa = 1.
- **Reference Resolution của world = 320×180**, tương đương 20×11,25 world units.
- Một scene gồm `Tilemap_Ground`, `Player` có Rigidbody2D/SpriteRenderer/Animator, `Main Camera` có Pixel Perfect Camera và `Canvas_HUD`.
- Các màn thử: **1280×720**, **1366×768**, **1440×1080**, **2340×1080 landscape**.
- Kịch bản A: giữ trọn khung 320×180 và căn giữa với **integer scaling**, cho phép viền.
- Kịch bản B: thử **Crop Frame None/Stretch Fill** hoặc chính sách mở rộng vùng nhìn của game.
- Giả định có một máy có safe area `Rect(100,0,2240,1080)` trong viewport 2340×1080 **chỉ để thực hành tính anchor**; safe area thật phải đọc từ thiết bị.
- Mục tiêu kiểm thử 30 và 60 FPS; chưa có dữ liệu hiệu năng đo.

### Nhiệm vụ

1. Import ba sprite/tile mẫu với **Filter Point, Compression None, PPU 16**; kiểm Sprite Editor Pivot và Sprite Atlas Padding.
2. Tạo Tilemap và Player theo scale 1, kiểm tra một tile đúng 1×1 world unit, Player 2×2 unit.
3. Tính `Camera.orthographicSize` lý thuyết cho 320×180 PPU16; xác nhận bằng phép tính ở mục 3.
4. Đặt Pixel Perfect Camera trên URP 2D, Asset PPU 16 và Reference 320×180. So sánh Grid Snapping = Pixel Snapping và Upscale Render Texture.
5. Tính tỉ lệ nguyên và viền của **bốn màn** theo Kịch bản A, sau đó xem Inspector để xác nhận thiết lập thực tế.
6. Chạy Player chậm qua Tilemap, quay đầu và nhảy; quan sát seams, pivot jitter, camera shimmer và Physics2D interpolation.
7. Mở rộng khung ở 4:3 và màn dài theo Kịch bản B; kiểm tra nền parallax, camera bounds, vị trí spawn và điểm nguy hiểm ngoài tầm nhìn.
8. Tạo Canvas HUD dùng Canvas Scaler và SafeAreaRoot; thử đặt Pause ở góc trên phải, Jump ở dưới phải. Tính anchor an toàn theo safe area giả định, sau đó kiểm tra giá trị `Screen.safeArea` thực.
9. Chạy `PixelArtScreenAudit` ở mọi độ phân giải; ghi `integerScale`, margins, Camera pixelRect, sprite PPU/filter và Screen.safeArea.
10. Đóng gói Sprite Atlas rồi thử bật/tắt packing; kiểm tra Padding/Alpha Dilation/Filter/Compression và artefact của Tilemap.
11. Thử các hiệu ứng URP 2D Light, bloom/AA nếu game có sử dụng; thống nhất phong cách pixel art chấp nhận được.
12. Chạy build trên PC và điện thoại được hỗ trợ, lập bảng PASS/FAIL R01–F02, đo frame time và quay video camera pan.

### Tự đối chiếu số liệu

- Tile 16 px / 16 PPU = **1 unit**; Player 32 px / 16 PPU = **2 units** mỗi chiều.
- Orthographic Size lý thuyết = **5,625**, vùng tham chiếu 20×11,25 world units.
- 1280×720 → **4×**, không dư nếu khung 320×180 phủ đầy.
- 1366×768 → **4×**, giả định khung 1280×720 căn giữa: **43 px mỗi bên**, **24 px trên/dưới**.
- 1440×1080 → **4×**, giả định khung 1280×720 căn giữa: **80 px hai bên**, **180 px trên/dưới**.
- 2340×1080 → **6×**, giả định khung 1920×1080 căn giữa: **210 px hai bên**, không dư theo chiều dọc.
- Với safe area giả định `Rect(100,0,2240,1080)`, normalized anchor X của SafeAreaRoot là `[100/2340, 2340/2340] ≈ [0,0427; 1]`, Y là `[0; 1]`. Đây là phép tính cho **parent fullscreen**, không phải output từ thiết bị thật.
- Không dùng `Screen.safeArea` để thay `Camera.cropFrame` và không dùng pixel-snap Transform của Rigidbody2D như phương án chữa mọi lỗi rung.
- Một bài kiểm thử đạt cần **cả ảnh đúng, vùng nhìn hợp lý, HUD không bị che và hiệu năng đủ**, không chỉ pixel có cạnh vuông.

## 13. Checklist xuất bản pixel art đa màn hình

- [ ] Đã chốt PPU, tile size và Reference Resolution; không thay ngẫu nhiên giữa asset.
- [ ] Sprite import/slicing/pivot/PPU nhất quán, Filter Mode đúng phong cách.
- [ ] Sprite Atlas có padding/alpha dilation, không lộ màu sprite kề trong build.
- [ ] Không lạm dụng Transform scale phân số cho sprite pixel art.
- [ ] Pixel Perfect Camera và render pipeline **đúng phiên bản**; chỉ một hệ thống sở hữu kích thước camera.
- [ ] Crop/letterbox/extend/stretch có policy sản phẩm; không vô tình thay đổi gameplay FOV.
- [ ] Camera follow, physics interpolation và animation pivot không tạo jitter bất thường.
- [ ] Tilemap không có seam khi pan chậm và khi thay độ phân giải.
- [ ] HUD có Canvas Scaler/anchors; safe area được kiểm trên thiết bị có cutout.
- [ ] Pixel art HUD và text có quy tắc scale riêng khi cần.
- [ ] Không có hậu kỳ/AA/Render Scale ngoài ý muốn làm mềm pixel.
- [ ] Đã thử 16:9, 4:3, màn dài, window resize và orientation hợp lệ.
- [ ] Có screenshot/video, log audit, PASS/FAIL và số đo p95 CPU/GPU thiết bị đích.

## 14. Ghi nhớ và tài liệu tham khảo

Một chuỗi cấu hình đáng tin cậy là **asset gốc sắc nét → Sprite import đúng → PPU/Tilemap nhất quán → Camera Pixel Perfect đúng pipeline → viewport/aspect được quyết định rõ → Canvas HUD thích ứng safe area → đo trên bản build**.

Ba đánh đổi cần quyết định trước khi phát hành:

- **Pixel sắc nét** không nhất thiết đồng thời với **chuyển động mượt trên mọi tốc độ subpixel**.
- **Giữ toàn bộ khung gameplay** không nhất thiết đồng thời với **phủ kín mọi tỉ lệ màn**.
- **Hiển thị đẹp trong Editor** không thay thế **ảnh và hiệu năng thực trên thiết bị đích**.

**Tài liệu Unity chính thức:**

1. [Add a pixel perfect camera — URP Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/2d-urp/2d-pixelperfect/prep-sprites): PPU, Point, Compression và Pivot.
2. [Pixel Perfect Camera component reference — URP Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/2d-urp/2d-pixelperfect/ref): Crop Frame, Grid Snapping, Upscale Render Texture, filter.
3. [Configure a pixel perfect camera](https://docs.unity.com/en-us/engine/6000.5/manual/unity2d/2d-urp/2d-pixelperfect/configure): chính sách viewport và cropping.
4. [Camera.orthographicSize](https://docs.unity3d.com/ScriptReference/Camera-orthographicSize.html): nửa chiều cao vùng nhìn theo world unit.
5. [Sprite.pixelsPerUnit](https://docs.unity3d.com/ScriptReference/Sprite-pixelsPerUnit.html): PPU của sprite.
6. [Texture Import Settings](https://docs.unity3d.com/Manual/class-TextureImporter.html): filter, compression, mipmaps và platform overrides.
7. [Sprite Atlas Inspector — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/sprite/atlas/sprite-atlas-reference): padding, alpha dilation, filtering và platform settings.
8. [Sprite Atlas workflow — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/unity2d/sprite/atlas/create-sprite-atlas): pack preview và quản lý atlas.
9. [Canvas Scaler](https://docs.unity3d.com/Manual/script-CanvasScaler.html) và [RectTransform](https://docs.unity3d.com/ScriptReference/RectTransform.html): co giãn/neo HUD.
10. [Screen.safeArea](https://docs.unity3d.com/ScriptReference/Screen-safeArea.html): vùng màn hình an toàn.
11. [Rigidbody2D.interpolation](https://docs.unity3d.com/ScriptReference/Rigidbody2D-interpolation.html): giảm rung hình giữa tick vật lý.
12. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html) và [Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): kiểm tra hình ảnh và frame time.

> Bài minh họa bằng **Unity 6 + URP 2D**. Phiên bản Built-in/URP cũ có tên package, component và tùy chọn Pixel Perfect Camera khác; hãy đối chiếu theo Editor đang dùng. Mọi số liệu màn hình trong ví dụ là phép tính hoặc dữ kiện giả định, không phải kết quả đo từ thiết bị. Content QA chuyên môn chuyên sâu thuộc STEP 6.
