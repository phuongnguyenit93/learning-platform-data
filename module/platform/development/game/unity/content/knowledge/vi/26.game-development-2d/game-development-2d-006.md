# Tích hợp ánh sáng và hiệu ứng 2D theo pipeline

## 1. Từ sprite phẳng đến một Scene 2D có ánh sáng nhất quán

Một game platformer Unity có thể có nhân vật, Tilemap, ngọn đuốc, hạt lửa và HUD. Khi chuyển dự án sang **Universal Render Pipeline (URP)**, artist mong đuốc làm sáng tường và nhân vật, normal map tạo cảm giác bề mặt gồ ghề, còn hạt lửa hòa vào vùng sáng. Nhưng trong Game View, đèn chỉ sáng trên một số sprite; một nhân vật vẫn đen hoặc trắng dù đứng cạnh đuốc; UI bị tối; hiệu ứng hạt chỉ hoạt động trong Editor nhưng khác trên điện thoại.

Đây không chỉ là việc tăng `Light2D.intensity`. Muốn tích hợp ánh sáng và hiệu ứng 2D, cần thống nhất **render pipeline → renderer 2D → material/shader → sorting layer → ánh sáng/bóng → hiệu ứng phụ → Camera/Canvas**.

Trong module `GAME_UNITY`, bài học đặt trọng tâm vào phát triển Scene và Prefab 2D, điều khiển bằng C# và `MonoBehaviour`, phối hợp `Rigidbody2D`/Animator/VFX, quản lý tài nguyên, rồi đo hiệu năng của **Player build trên thiết bị đích**.

Sau bài, bạn có thể:

1. Phân biệt cách chiếu sáng 2D trong **URP 2D Renderer** với ánh sáng 3D Built-in/URP Forward/HDRP.
2. Cấu hình `Light2D`, `Sprite Lit`, Sorting Layer, normal map và `ShadowCaster2D` cho SpriteRenderer/Tilemap.
3. Kết hợp ánh sáng với particles, Shader Graph, VFX, Canvas UI và hậu kỳ theo đúng pipeline.
4. Xây hai ví dụ C#: đổi độ sáng môi trường 2D và tạo xung sáng sự kiện mà không nhân bản Material.
5. Chẩn đoán sprite không nhận sáng, bóng sai, hiệu ứng hồng/đen và các nút thắt CPU/GPU trên mobile.

**Phạm vi phiên bản:** tên menu, tùy chọn Light Blend Style, Sprite Lit Shader Graph, 2D Shadow và hậu kỳ có thể khác giữa các phiên bản Unity/URP. Bài dùng quy trình URP 2D phổ biến; nếu dự án dùng Built-in hoặc HDRP, cần chọn hệ đèn/shader khác phù hợp, không sao chép nguyên thiết lập.

## 2. Tách bốn tầng điều khiển kết quả hình ảnh

```mermaid
flowchart TD
    Pipeline[URP Asset và 2D Renderer Data] --> Render[2D Renderer]
    Camera[Orthographic Camera] --> Render
    Object[Sprite / Tilemap / Sorting Layer] --> Material[Sprite Lit / Unlit Material]
    Material --> Render
    Lamps[Global / Point / Freeform Light2D] --> Render
    Normals[Sprite Secondary Texture: Normal Map] --> Material
    Shadow[ShadowCaster2D Shapes] --> Render
    Effects[Particle / Shader Graph / UI] --> Render
    Render --> Screen[Game View / Build]
```

| Tầng | Quyết định gì? | Ví dụ lỗi khi nhầm tầng |
| --- | --- | --- |
| **Render pipeline / renderer** | Có hệ `Light2D` và những pass/shader nào được hỗ trợ | URP Asset dùng Universal Renderer 3D, nên Scene không nhận Light2D như dự kiến. |
| **Sprite/Material** | Đối tượng có phản ứng với 2D Light và normal map không | Sprite dùng shader Unlit nên ánh sáng không làm đổi màu. |
| **Sorting/Light targets** | Light2D ảnh hưởng Sorting Layer nào và sprite được vẽ theo thứ tự nào | Đèn chỉ sáng nền, không sáng Player vì Player thuộc Sorting Layer khác. |
| **Camera/Composition/VFX** | Những lớp ảnh cuối được phối thế nào | Canvas Overlay không nhận đèn; hạt lửa gây overdraw hoặc shader không tương thích. |

**Quan trọng:** `Light2D` không phải `Light` 3D đổi tên. Một Directional/Point Light 3D và Light2D đi qua các hệ chiếu sáng khác nhau. Với SpriteRenderer dùng **Sprite Lit shader của URP 2D**, đèn 3D mặc định không phải cách chính để chiếu sáng sprite; với mesh 3D Lit thông thường, Light2D không tự tạo chiếu sáng PBR 3D.

## 3. Thiết lập project dùng URP 2D Renderer

Một quy trình dành cho dự án mới hoặc nhánh thử nghiệm riêng:

1. Kiểm tra gói **Universal Render Pipeline** đã được cài và tương thích phiên bản Unity. Với dự án mới, có thể chọn template **2D (URP)** nếu được cung cấp.
2. Tạo hoặc kiểm tra **URP Pipeline Asset** và **2D Renderer Data**. Đảm bảo renderer đang dùng thật sự là loại **2D Renderer** thay vì Universal Renderer 3D.
3. Gán URP Asset cho **Project Settings → Graphics**; rà cả **Project Settings → Quality** vì mỗi quality level có thể chỉ tới một Render Pipeline Asset khác.
4. Chọn Camera orthographic của level; bảo đảm camera dùng renderer 2D trong cấu hình URP hiện hành.
5. Tạo `SpriteRenderer` đơn giản, gán Material có shader **Sprite Lit**; thêm một `Light2D` loại phù hợp. Thử tắt/bật đèn để xác nhận ánh sáng tác động lên sprite trước khi import hàng trăm asset.
6. Chỉ sau phép thử tối thiểu, đưa Tilemap, normal map, shadow caster, particles và post-processing vào Scene.

**Nếu đã có game Built-in chạy ổn:** đổi sang URP có thể khiến một số Material/shader cũ không tương thích (ví dụ trở thành màu hồng). Sao lưu/kiểm thử một Scene mẫu, xác định công cụ chuyển Material phù hợp, rồi chuyển có kiểm soát. Việc chỉ cài package URP **không tự** thay toàn bộ shader UI, Particle System và custom effects sang phiên bản có 2D lighting.

### Hierarchy mẫu của một màn chơi

```text
Level_Forest
├── Main Camera (Orthographic, URP 2D Renderer)
├── World
│   ├── Grid
│   │   ├── Ground Tilemap (Sprite Lit)
│   │   └── Walls Tilemap (Sprite Lit + shadow geometry)
│   ├── Player (SpriteRenderer, Animator, Rigidbody2D, Collider2D)
│   └── Enemies (Prefabs)
├── Lighting2D
│   ├── GlobalLight2D
│   ├── Torch_A (Point Light2D + VFX)
│   └── CaveEntrance (Freeform Light2D)
├── Effects (impact, smoke, trails)
└── Canvas (Screen Space - Overlay)
```

Đây là cấu trúc minh họa; **SpriteRenderer.sortingLayerID/order** và cấu hình **Target Sorting Layers** trên Light2D mới quyết định những sprite nào nhận ánh sáng. Tên parent trong Hierarchy không tự động xác định Sorting Layer.

## 4. Light2D: chọn đúng loại và đúng phạm vi tác động

Các kiểu đèn 2D thường gặp trong URP 2D gồm **Global**, **Point**, **Freeform**, **Sprite** và **Parametric** (tùy phiên bản Unity/URP). Chúng không có cùng chi phí, diện tích ảnh hưởng và đặc tính bóng đổ.

| Loại | Vai trò điển hình | Cách sử dụng hợp lý |
| --- | --- | --- |
| **Global Light 2D** | Nguồn ánh sáng nền cho các Sorting Layer được chọn | Ánh sáng chung buổi ngày/đêm, thiết lập nền màu trước khi thêm đèn cục bộ. |
| **Point Light 2D** | Vùng sáng quanh điểm, có falloff | Đuốc, đạn phát sáng, vụ nổ, biển hiệu neon. |
| **Freeform Light 2D** | Vùng sáng theo đường bao tự tạo | Cửa hang, ánh sáng qua cửa sổ cách điệu, vùng nhiệm vụ. |
| **Sprite Light 2D** | Hình vùng sáng dựa trên một sprite | Đèn biển hiệu có silhouette đặc biệt, vùng sáng tạo hình. |
| **Parametric Light 2D** | Dạng hình tham số theo công cụ cung cấp | Vùng sáng hình học đơn giản trong những phiên bản hỗ trợ. |

### Global Light và những “khoảng tối” có chủ đích

Ví dụ một Scene đêm: đặt **Global Light 2D** màu xanh đậm với intensity thấp, sau đó dùng các Point Light màu ấm gần đuốc. Mọi sprite nhận Global Light phải được thiết kế để vẫn có đủ thông tin hình khối và độ tương phản, không ép tất cả thành đen.

URP 2D có giới hạn về **Global Light theo Light Blend Style và tập Sorting Layer**: tránh tạo nhiều Global Light tranh quyền trong cùng một tổ hợp áp dụng; nếu công cụ cảnh báo trùng, điều chỉnh tập Sorting Layer hoặc thiết kế một nguồn điều phối duy nhất. Thay vì hai Global Light cùng lúc để chuyển ngày–đêm, có thể **nội suy màu/cường độ của một Global Light** bằng C#.

### Target Sorting Layers ≠ Culling Mask

- `Target Sorting Layers` trên Light2D quyết định **những Sorting Layer nào được ánh sáng chiếu tới**.
- `Sorting Layer` và `Order in Layer` trên SpriteRenderer/Tilemap điều khiển **thứ tự vẽ 2D**.
- `GameObject.layer` và `Camera.cullingMask` liên quan tới việc Camera thấy GameObject nào, không thay cho danh sách Target Sorting Layers của Light2D.
- `SortingGroup` có thể giúp giữ nhóm sprite nhiều bộ phận cùng thứ tự, nhưng không tự sửa việc shader không nhận Light2D.

**Bài test nhỏ:** đặt Ground trên Sorting Layer `Ground` và Player trên `Characters`. Tạo một Point Light chỉ target `Ground`: Player sẽ không sáng như Ground dù đứng đúng vị trí. Bổ sung `Characters` vào target rồi kiểm tra lại; không cần đổi GameObject Layer hoặc Camera chỉ để chữa lỗi này.

## 5. Light Blend Styles: chọn phép phối ánh sáng có chủ đích

Trong **2D Renderer Data**, các **Light Blend Styles** điều khiển cách ánh sáng 2D được phối với bề mặt theo cơ chế URP 2D. Những lựa chọn và kênh liên quan tùy phiên bản, nhưng thường có các kiểu như **Multiply**, **Additive** và cơ chế mask/normal influence.

| Cách phối | Tác dụng trực quan | Ví dụ |
| --- | --- | --- |
| **Multiply** | Điều chỉnh/nhân màu của bề mặt theo trường ánh sáng; có thể làm tối vùng ít sáng | Nền ánh sáng chung, đèn môi trường. |
| **Additive** | Cộng ánh sáng/màu với ảnh hoặc phần tín hiệu ánh sáng phù hợp | Ánh sáng ma thuật, glow có phong cách. |
| **Blend Style riêng** | Điều khiển kênh/kiểu phối theo mục đích được renderer hỗ trợ | Phân lớp ánh sáng hoặc hiệu ứng đặc biệt trong cùng Scene. |

Không xem tên blend style là một công thức tuyệt đối cho mọi shader custom: shader phải **đọc và phối dữ liệu Light2D đúng với 2D Renderer**. Một Unlit Shader Graph chỉ output màu texture sẽ không tự trở thành Sprite Lit khi bạn đổi tên blend style.

**Chi phí:** mỗi blend style được dùng có thể làm renderer phải quản lý thêm dữ liệu ánh sáng và các lượt xử lý tùy cấu hình. Hạn chế số kiểu blend thật sự cần; nếu tất cả đèn thường dùng một phong cách, không tạo nhiều styles chỉ để đổi tên màu.

## 6. Sprite Lit, Unlit, normal map và texture phụ

### 6.1. Chọn shader đúng đối tượng

| Thành phần | Material/shader phù hợp | Nếu chọn sai |
| --- | --- | --- |
| Tilemap/SpriteRenderer cần nhận `Light2D` | Sprite Lit shader hoặc **Sprite Lit Shader Graph target** tương thích URP 2D | Dùng Unlit khiến sprite không đổi theo đèn. |
| Icon tự phát sáng không chịu ánh sáng môi trường | Sprite Unlit theo art direction | Dùng Lit có thể khiến biểu tượng nguy hiểm quá tối. |
| Sprite với normal map | Sprite Lit có đường đọc normal map và cấu hình normal lighting | Có normal map trong asset nhưng shader không dùng nên bề mặt vẫn phẳng. |
| Particles/đường đạn | Shader/material phù hợp renderer, alpha blend và hệ lighting đã chọn | Particle shader mặc định có thể không chịu Light2D hoặc khác tone với nhân vật. |
| Canvas HUD | UI shader tương thích Canvas và mask/clip | Sprite Lit shader thường không tự đáp ứng đầy đủ stencil/RectMask2D của uGUI. |

Trong Shader Graph, tạo **Sprite Lit** target/graph đúng phiên bản URP để nhận 2D Lighting. Shader Graph `Unlit` chung hoặc shader Lit 3D không nhất thiết có pass/đầu ra mà 2D Renderer cần.

### 6.2. Chuẩn bị normal map cho sprite

**Normal map 2D** giúp đèn tạo cảm giác vật thể có độ dày khi Point Light di chuyển. Nó không thêm geometry thật, không thay Collider2D và không tự tạo bóng đổ ra sàn.

Quy trình:

1. Chuẩn bị sprite màu `Hero.png` và normal map `Hero_Normal.png` cùng bố cục pixel/UV. Nhập normal texture với kiểu **Normal Map** hoặc tùy chọn tương ứng theo workflow URP.
2. Chọn sprite nguồn trong **Texture Importer** và cấu hình **Secondary Textures** cho sprite đó; gắn normal map với tên nhận diện phù hợp hệ 2D Renderer, thường là `_NormalMap`.
3. Gán Material **Sprite Lit** hỗ trợ normal và kiểm tra độ mạnh/quality của normal map trong hướng dẫn URP đang dùng.
4. Tạo Point Light 2D di chuyển từ trái sang phải; so sprite khi bật/tắt **Use Normal Map** hoặc lựa chọn normal liên quan trong Light2D nếu có.
5. Thử cả sprite **độc lập và Sprite Atlas**, đặc biệt khi texture được pack/xoay. Đảm bảo texture phụ tương thích UV/packing của sprite, không suy rằng đổi Atlas không ảnh hưởng kết quả.

**Lưu ý kỹ thuật:** tên property/reference, UI Secondary Textures và tùy chọn normal trong Light2D có thể khác theo bản Unity. Nếu không thấy hiệu ứng normal, kiểm tra importer, secondary texture, material, renderer và Light2D theo thứ tự; đừng tăng normal strength đến mức bề mặt nhiễu trước khi chắc chắn texture đã được đọc.

### 6.3. Khi nào không nên dùng normal map?

Trong pixel art có số pixel rất ít, normal mềm và ánh sáng liên tục có thể phá ngôn ngữ hình ảnh cố ý. Sprite phải đổi hướng, scale âm hoặc animation flip cũng có thể làm hướng normal nhìn kỳ lạ. Hãy thử các tư thế/`SpriteRenderer.flipX` cùng ánh sáng từ hai phía; nếu không giữ được tính nhất quán, cân nhắc dùng bản normal riêng, shader đúng với flip hoặc art không có normal map.

## 7. ShadowCaster2D và bóng trong Tilemap

Ánh sáng cục bộ muốn có bóng phải có **vật chặn phù hợp**. Trong URP 2D, `ShadowCaster2D` diễn tả hình dạng chắn ánh sáng cho các Light2D hỗ trợ shadows, không nhất thiết phải dựa trên Collider2D.

### Thiết lập bóng đổ cơ bản

1. Tạo một GameObject `Pillar` có SpriteRenderer (hoặc chỉ một shadow shape) nằm giữa Point Light2D và vùng cần bị che.
2. Thêm `ShadowCaster2D`, thiết lập hình dáng bóng theo đường bao vật thể; kiểm tra có cho phép **Self Shadows** hay không theo mục tiêu.
3. Trên Light2D, bật cấu hình shadow tương ứng và điều chỉnh **Shadow Intensity**/độ mềm nếu phiên bản hỗ trợ.
4. Đảm bảo **Target Sorting Layers**, light type và renderer hỗ trợ; bóng không xuất hiện nếu Light2D không tác động đúng lớp nhận sáng.
5. Di chuyển đèn rồi xem bóng có đổi theo, có cắt xuyên nhân vật/Tilemap hoặc làm mất chi tiết nền không.

### Tilemap và bóng đổ

Tilemap dùng nhiều ô sprite không có nghĩa một Collider2D của Tilemap sẽ **tự** trở thành ShadowCaster2D đúng hình. Với nhiều bức tường, có thể phải tạo các shadow shape theo cấu trúc level hoặc dùng quy trình chuyển shape từ geometry/Collider phù hợp; một số phiên bản có **Composite Shadow Caster 2D** hoặc tooling chuyên biệt.

| Lựa chọn | Khi hữu ích | Lưu ý |
| --- | --- | --- |
| ShadowCaster2D trên từng vật | Ít vật chắn, hình dáng cần kiểm soát | Nhiều Component/shape có thể làm chi phí quản lý tăng. |
| Shadow caster gộp cho khối tường | Level Tilemap lớn với nhiều ô liền nhau | Phải tái tạo shape khi level thay đổi nếu hệ thống không tự cập nhật. |
| Không dùng bóng realtime trên vùng xa | Mobile, hiệu ứng nền ít quan trọng | Cần giữ cue gameplay khi bóng thể hiện vùng an toàn/nguy hiểm. |

**Không đánh đồng bóng 2D với Physics2D:** Collider2D phục vụ va chạm, Trigger và Rigidbody2D; ShadowCaster2D phục vụ render. Tường có Collider2D đúng chưa chắc chắn bóng hiển thị đúng. Ngược lại, bóng của một sprite trang trí không nhất thiết cần collider vật lý.

## 8. Tích hợp particles và hiệu ứng đặc biệt vào scene được chiếu sáng

Một hiệu ứng trúng đòn gồm Sprite flash, hạt lửa, Point Light2D và âm thanh. Chúng có **vòng đời khác nhau**:

- **Flash SpriteRenderer:** thay tham số trên material tương thích Sprite Lit/Unlit; nếu muốn flash bất kể môi trường tối, shader cần thêm thành phần màu/emission theo thiết kế.
- **Hạt lửa Particle System:** quyết định shader Lit/Unlit, sorting layer, blending, tốc độ phát và overdraw. Không mặc định hạt sẽ tự nhận Light2D chỉ vì Particle System nằm trong Scene 2D.
- **Point Light2D chớp:** tăng intensity trong thời gian ngắn, target đúng Sorting Layer; cần giới hạn số đèn hoạt động đồng thời.
- **Âm thanh:** phát qua AudioSource/audio manager, không phụ thuộc vào việc VFX bị culling hay giảm chất lượng.
- **Camera shake/post-processing:** quyết định cấp gameplay/cinematic, không được cho nhiều script tranh quyền điều khiển một Camera.

### Những vấn đề dễ xuất hiện

| Hiện tượng | Nguyên nhân ưu tiên kiểm tra |
| --- | --- |
| Hạt lửa sáng trên nền nhưng nhân vật không sáng | Hạt dùng shader Unlit, Light2D target thiếu Sorting Layer của nhân vật, hoặc chưa có xung sáng thật. |
| Hạt lửa bị tường vẽ đè sai | Sorting Layer, Order in Layer, Sorting Group và render queue của material. |
| Đạn rất sáng nhưng màn hình không có bloom | Bloom/Volume/camera post-processing/HDR chưa cấu hình, hoặc shader không tạo đủ tín hiệu sáng theo pipeline. |
| Shader hiệu ứng bị hồng sau chuyển URP | Pass/shader không tương thích URP hoặc variant bị thiếu trong build. |
| Khói nhìn rất tối | Khói dùng Sprite Lit nhưng ở vùng thiếu ambient; art có thể cần Unlit hoặc màu sáng tối thiểu. |
| Một cú đánh kích hoạt hàng chục Light2D và FPS giảm | Quá nhiều đèn cùng ảnh hưởng vùng lớn, shadow/normal/overdraw tăng; cần giới hạn mức đồng thời. |

**VFX Graph** có thể cần renderer, Shader Graph target và graphics API có hỗ trợ. Không mặc định Visual Effect Graph GPU particles tương thích và **nhận Light2D** giống Particle System Sprite Lit trên mọi bản URP 2D; thử một asset mẫu trong build trước khi chọn cho hệ thống VFX chính.

### Overdraw cần đo như một chi phí riêng

Sprite, particles và UI bán trong suốt có thể khiến GPU xử lý nhiều lần cùng pixel. Ví dụ màn hình `1280 × 720`, khói phủ `30%` màn hình với trung bình `5 lớp` transparent:

```text
1280 × 720 × 0,30 × 5 = 1.382.400 lượt pixel phủ (ước lượng)
```

Đây là **mô hình diện tích**, không phải GPU timing thực. Thêm soft particles, distortion, normal map, Light2D, hậu kỳ và độ phân giải render thay đổi chi phí. Giảm số hạt mà tăng kích thước mỗi hạt gấp đôi có thể làm **diện tích phủ tăng bốn lần**.

## 9. UI, Camera và hậu kỳ: những lớp không nhất thiết nhận Light2D

Một HUD có thanh máu, nút, icon kỹ năng thường **không cần chịu ánh sáng 2D của Scene**. Trong uGUI:

- **Screen Space – Overlay** render UI theo cơ chế Canvas overlay, không phải một sprite thế giới chịu Light2D; phù hợp HUD rõ ràng bất kể level sáng hay tối.
- **Screen Space – Camera** phụ thuộc camera/UI shader; không tự biến mọi Image thành Sprite Lit.
- **World Space Canvas** tồn tại trong thế giới nhưng Graphic vẫn cần shader, layer và đường render phù hợp nếu muốn hiệu ứng chiếu sáng đặc biệt.
- **SpriteRenderer làm UI thế giới** (ví dụ biển hiệu) có thể nhận Light2D nếu dùng Sprite Lit và Target Sorting Layers phù hợp.

Không dùng shader Sprite Lit tùy biến để thay toàn bộ `UI.Image` mà không kiểm tra **Mask/RectMask2D, stencil và CanvasGroup alpha**. Shader UI và Sprite Renderer có yêu cầu compositing khác nhau.

### Volume, Bloom và tone mapping

Trong URP, post-processing thường được quản lý bằng **Volume** và cấu hình post-processing trên camera/URP asset tùy phiên bản. Bloom có thể giúp đèn phép thuật rực rỡ, nhưng hiệu quả còn tùy cường độ màu nguồn, ngưỡng Bloom, HDR, màu sắc và render target.

**Không dùng Bloom để chữa việc Sprite Lit không nhận đèn**; Bloom xử lý hình ảnh đã được render, không sửa Target Sorting Layers hoặc normal map. Khi mobile tụt FPS, so Scene có/tắt từng hiệu ứng: Bloom, vignette, color grading, shader distortion, Light2D shadows.

### Pixel Perfect Camera

Với pixel art, dùng `Pixel Perfect Camera` hoặc cấu hình tương đương theo pipeline có thể giữ cạnh pixel sắc nét và độ phân giải tham chiếu. Tuy nhiên, Point Light2D falloff mềm, normal map nội suy, particles có kích thước không nguyên pixel và post-processing blur có thể làm cảnh mất phong cách pixel.

Đặt tiêu chí art direction: ánh sáng có được pha mềm, đổ bóng sắc hay cần snap theo pixel grid? Kiểm tra tại 1×/2×/3×, camera di chuyển và nhiều tỷ lệ màn hình. Pixel Perfect không phải chỉ là một checkbox tự sửa mọi vấn đề texture filtering và shader.

## 10. Ví dụ C#: đổi ánh sáng chung khi vào hang

Giả sử một level dùng **một Global Light2D** làm ánh sáng nền cho các Sorting Layer gameplay. Khi Player bước từ sân vào hang, màu và cường độ ambient thay đổi trong một khoảng ngắn. Thay vì tạo hai Global Light cạnh tranh, script chỉ điều khiển **một Light2D đã có**.

### `GlobalLightingBlend2D.cs`

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering.Universal;

public sealed class GlobalLightingBlend2D : MonoBehaviour
{
    [SerializeField] private Light2D globalLight;
    [SerializeField] private Color outdoorColor = Color.white;
    [SerializeField, Min(0f)] private float outdoorIntensity = 1f;
    [SerializeField] private Color caveColor =
        new Color(0.35f, 0.48f, 0.8f);
    [SerializeField, Min(0f)] private float caveIntensity = 0.35f;
    [SerializeField, Min(0.01f)] private float blendSeconds = 0.8f;

    private Coroutine transition;

    public void SetInsideCave(bool inside)
    {
        if (globalLight == null || !isActiveAndEnabled) return;
        if (transition != null) StopCoroutine(transition);

        Color nextColor = inside ? caveColor : outdoorColor;
        float nextIntensity = inside
            ? caveIntensity : outdoorIntensity;

        transition = StartCoroutine(
            BlendTo(nextColor, nextIntensity));
    }

    private IEnumerator BlendTo(Color next, float intensity)
    {
        Color initialColor = globalLight.color;
        float initialIntensity = globalLight.intensity;
        float elapsed = 0f;

        while (elapsed < blendSeconds)
        {
            elapsed += Time.deltaTime;
            float t = Mathf.Clamp01(elapsed / blendSeconds);
            // Smoothstep giúp giảm giật ở đầu/cuối chuyển tiếp.
            t = t * t * (3f - 2f * t);

            globalLight.color =
                Color.Lerp(initialColor, next, t);
            globalLight.intensity =
                Mathf.Lerp(initialIntensity, intensity, t);

            yield return null;
        }

        globalLight.color = next;
        globalLight.intensity = intensity;
        transition = null;
    }

    private void OnDisable()
    {
        if (transition != null) StopCoroutine(transition);
        transition = null;
    }
}
```

**Cách sử dụng:** đặt script trên một GameObject `LightingCoordinator2D`, kéo **Global Light2D** từ Scene vào Inspector. Một trigger `Collider2D.isTrigger` có thể gọi `SetInsideCave(true)` khi Player vào vùng và `SetInsideCave(false)` khi ra; trigger phải dùng Rigidbody2D/Collider2D theo quy tắc sự kiện Physics2D. Nếu bản đồ có **nhiều lối vào hang hoặc nhiều vùng chồng nhau**, nên có manager đếm vùng/ưu tiên trạng thái thay vì mỗi trigger tự bật/tắt liên tục.

**Giới hạn:** code dùng `Time.deltaTime` nên khi `Time.timeScale = 0`, chuyển tiếp dừng theo thời gian gameplay. Nếu UI/cutscene cần thay ánh sáng khi pause, chọn unscaled time có chủ đích. Một script khác cũng ghi `globalLight.intensity` sẽ gây xung đột; xác định **một owner** cho ánh sáng chung.

Với scene additive, quản lý ánh sáng nền theo scene/level và tái gán tham chiếu khi Scene cũ bị unload; không giữ một `Light2D` đã Destroy trong manager persistent.

## 11. Ví dụ C#: xung Light2D khi trúng đòn hoặc va chạm

Hiệu ứng đánh trúng có thể dùng một Point Light2D cục bộ làm sáng nhân vật và nền trong 0,18 giây. Đoạn sau chỉ điều khiển **cường độ của đèn có sẵn**, không tạo đối tượng mới mỗi lần và không đụng vào Material của các Sprite khác.

### `LightPulse2D.cs`

```csharp
using UnityEngine;
using UnityEngine.Rendering.Universal;

[RequireComponent(typeof(Light2D))]
public sealed class LightPulse2D : MonoBehaviour
{
    [SerializeField, Min(0.01f)] private float duration = 0.18f;
    [SerializeField, Min(0f)] private float extraIntensity = 1.2f;

    private Light2D light2D;
    private float baseIntensity;
    private float remaining;

    private void Awake()
    {
        light2D = GetComponent<Light2D>();
        baseIntensity = light2D.intensity;
    }

    // Hệ combat gọi khi có một sự kiện trúng đòn.
    public void Pulse()
    {
        remaining = duration;
        light2D.intensity = baseIntensity + extraIntensity;
    }

    private void Update()
    {
        if (remaining <= 0f) return;

        remaining = Mathf.Max(0f, remaining - Time.deltaTime);
        float t = remaining / duration;
        light2D.intensity = baseIntensity +
            extraIntensity * t * t;
    }

    private void OnDisable()
    {
        remaining = 0f;
        if (light2D != null) light2D.intensity = baseIntensity;
    }
}
```

**Thử nghiệm:** gắn script lên GameObject có Point Light2D, kiểm tra Target Sorting Layers chứa cả `Characters` và `Ground`, rồi gọi `Pulse()` từ phản hồi trúng đòn. Nếu nhiều đòn đánh đến trong thời gian ngắn, bộ đếm được bắt đầu lại; không tạo thêm Light2D mới. Khi component bị tắt hoặc Prefab trở về pool, intensity trở về baseline.

**Điều kiện:** script này phù hợp cho Light2D chỉ do nó điều khiển. Nếu cùng một đèn vừa chạy flicker đuốc vừa nhận Pulse, hai script có thể ghi đè nhau; hãy kết hợp các nguồn thay đổi trong một controller duy nhất hoặc tách đèn. Nếu prefab dùng pool, cân nhắc thiết lập lại intensity trong `OnEnable` khi nguồn baseline có thể đã đổi trong thời gian prefab tắt.

**Hiệu năng:** light pulse không đồng nghĩa “chi phí bằng không”. Nếu 40 cú đánh phát sinh đồng thời và mỗi Point Light2D có vùng lớn, shadows và normal maps, chi phí render có thể tăng đáng kể. Nên giới hạn số light pulse nhìn thấy, bán kính tác động và bật shadows chỉ khi thật sự tăng khả năng đọc combat.

## 12. Chẩn đoán lỗi theo thứ tự pipeline

| Triệu chứng | Nguyên nhân khả dĩ | Phép thử đầu tiên |
| --- | --- | --- |
| Toàn bộ Sprite Lit không nhận Light2D | Camera đang dùng Universal Renderer 3D/renderer không đúng, URP asset Quality khác | Xem Graphics/Quality, 2D Renderer Data và thử một sprite/đèn tối giản. |
| Đèn chỉ sáng Tilemap, không sáng Player | Target Sorting Layers thiếu `Characters` | Kiểm tra Sorting Layer thực trên SpriteRenderer và đèn. |
| Sprite luôn sáng như ảnh gốc dù tắt mọi đèn | Material là Sprite Unlit hoặc custom shader bỏ qua 2D lighting | Thử Sprite Lit material tương thích URP. |
| Đèn sáng đúng nhưng normal map không tác dụng | Secondary Texture/`_NormalMap`, shader normal hoặc tùy chọn Light2D | Kiểm tra texture import, property và light normal setting. |
| Sprite bị biến dạng ánh sáng khi `flipX` | Hướng normal/tangent không tương thích flip | Thử không flip, so bản normal đối xứng và shader target. |
| ShadowCaster2D có nhưng không ra bóng | Shadow chưa bật trên Light2D, shape sai, sorting layers không trùng | Kiểm tra hình học caster, Light type và ảnh hưởng vùng sáng. |
| Bóng Tilemap có khe hở | Shadow shapes theo từng tile tạo đường nối hoặc chưa gộp hình | So collision geometry và quy trình tạo/gộp shadow caster. |
| UI bị tối trong hang | HUD được thiết kế thành SpriteRenderer Lit hoặc UI shader không đúng | Xem Canvas Render Mode và material của UI. |
| Particle không “ăn” với ánh sáng Scene | Shader particle Unlit, sorting/Material không hỗ trợ 2D light | Thử Material hỗ trợ renderer và light target trước khi tăng intensity. |
| VFX hồng sau chuyển pipeline | Shader/pass không tương thích URP hoặc shader variant thiếu | Console, shader inspector, render pipeline và build log. |
| Bloom không xuất hiện | Volume/camera/URP post-process, HDR/threshold hoặc shader output | Test một đối tượng rất sáng và xác minh cấu hình Bloom. |
| FPS giảm khi mở nhiều ngọn đuốc | Light2D area lớn, normal/shadows và overdraw | Tắt lần lượt shadows, giảm vùng đèn, đo GPU time. |
| Scene reload khiến ánh sáng bị nhân đôi | Global Light/manager persistent trùng với manager mới | Kiểm tra owner theo Scene và số Global Light trùng blend style/Sorting Layer. |
| Pixel art trông mờ trên mobile | Filtering, render scale, Pixel Perfect, light falloff và post-processing | Test các tỷ lệ pixel và độ phân giải trên build. |

Một thứ tự debug đáng tin cậy là: **renderer có phải URP 2D không → Sprite Lit có nhận Global Light không → Target Sorting Layers → Point Light → normal map → shadow caster → particle/UI/post-processing**. Chỉ thêm từng lớp khi lớp trước đã đạt, tránh đổi hàng loạt thiết lập rồi không biết nguyên nhân.

## 13. Tối ưu ánh sáng và hiệu ứng 2D trên thiết bị đích

Trong 2D, ít tam giác không có nghĩa chi phí GPU thấp. Một Scene có 200 sprite bán trong suốt chồng nhau, nhiều normal map và đèn ảnh hưởng cùng pixel có thể nặng hơn một Scene 3D đơn giản.

| Nút thắt | Dấu hiệu | Hướng giảm chi phí |
| --- | --- | --- |
| **Quá nhiều Light2D** | GPU tăng theo số đuốc/đèn và vùng ảnh hưởng | Thu nhỏ bán kính, giảm số đèn đồng thời, dùng Global làm nền hợp lý. |
| **ShadowCaster2D phức tạp** | Bật bóng làm frame time tăng rõ | Chỉ bật bóng ở tường/vật quan trọng, tối giản shadow geometry, kiểm tra Tilemap. |
| **Normal maps dày** | Dữ liệu texture/băng thông và shader sample tăng | Dùng normal ở vùng gần/nghệ thuật cần nổi khối; giảm size/format trên mobile. |
| **Transparent overdraw** | FPS giảm khi particles, fog và UI che gần hết màn | Giảm diện tích quad, lớp chồng, lifetime, shader sample và độ phân giải effect. |
| **Blend styles/renderer passes** | Nhiều kiểu ánh sáng thêm pass/texture trung gian | Giữ ít Light Blend Styles thực sự cần, kiểm tra Renderer Data. |
| **Post-processing** | Bloom/distortion gây spike hoặc tăng memory GPU | So bật/tắt từng Volume effect; giảm chất lượng/cường độ theo thiết bị. |
| **CPU tạo VFX liên tục** | `Instantiate`/`Destroy` spike, GC tăng lúc combat | Pool Prefab có giới hạn; vẫn cần giảm overdraw khi nhiều VFX hoạt động. |
| **Texture Atlas/Materials** | Draw call và SetPass tăng, sprite mất atlas batching | Cân nhắc Sprite Atlas, material dùng chung và shader variants hợp lý. |

**Không suy rằng Atlas luôn giảm GPU time:** batching chịu ảnh hưởng Material, texture, shader, Sorting Layer, Canvas và pipeline. Khi normal maps có secondary textures, cần kiểm tra packing và kết quả batch trên build thực tế.

### Phép đo có thể tái lập

1. **Baseline:** Scene có Sprite Lit và một Global Light2D, tắt local lights/shadows/VFX. Ghi median/P95 **CPU/GPU frame time**, draw calls, memory.
2. **Thêm 10 Point Light2D:** giữ camera path, số sprite và resolution; ghi chênh chi phí.
3. **Bật 2D shadows:** chỉ bật trên vùng cần thiết; xem spike và chất lượng bóng/độ đọc.
4. **Bật normal maps:** so chất lượng với GPU cost, texture memory và bandwidth ở cùng độ phân giải.
5. **Bật particles/Bloom từng bước:** ghi pixel coverage và GPU frame time; thử không có Bloom để tách nguyên nhân.
6. **Lặp lại trên Player build thiết bị mục tiêu:** đo 30/60 FPS theo ngân sách, không lấy Editor Game View làm kết luận cuối.

Unity **Profiler** giúp tách CPU/Rendering/GPU/Memory, **Frame Debugger** giúp xem các pass, và công cụ GPU của Android/iOS giúp kiểm tra render targets/overdraw khi cần. Với VFX, log mỗi hạt hoặc mỗi frame có thể tự tạo CPU overhead, nên thu thập thống kê thưa và dùng snapshot khi cần.

Ví dụ ngân sách **30 FPS = 33,33 ms cho cả frame**, bao gồm Physics2D, AI, animation, UI và render. Nhóm phải tự đặt phần ngân sách dành cho đèn 2D/VFX, không dành toàn bộ 33,33 ms riêng cho Light2D.

## 14. Ma trận kiểm thử tích hợp

| Ca | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| A | Sprite Lit + Global Light2D | Nền và nhân vật có màu môi trường phù hợp, không tối hoàn toàn. |
| B | Tắt Global Light nhưng giữ Point Light | Vùng chỉ có Point Light vẫn sáng có chủ đích; không lẫn Unlit. |
| C | Player và Ground khác Sorting Layer | Light2D target đúng layer; lỗi thiếu target được phát hiện rõ. |
| D | Sprite có normal map, đèn di chuyển vòng quanh | Cảm giác gồ ghề đổi theo hướng sáng, không làm biến dạng silhouette. |
| E | Flip nhân vật và đổi animation | Normal/lighting không đảo bất thường, Sprite Atlas không mất secondary texture. |
| F | Point Light cạnh tường ShadowCaster2D | Bóng đúng hình, không lọt sáng vô lý hoặc cắt nhầm Player. |
| G | Tilemap nhiều ô và shadow shapes | Không có khe hở bóng hoặc chi phí hình học vượt mục tiêu. |
| H | Particle hit + light pulse | Tia lửa và xung sáng đồng bộ, không khiến UI HUD bị tối. |
| I | Canvas Overlay và World Space | HUD và UI thế giới nhận đúng kiểu hiệu ứng theo thiết kế. |
| J | Bloom và Volume bật/tắt | Có thay đổi visual dự kiến; đo rõ chi phí GPU/tài nguyên. |
| K | Camera Pixel Perfect, nhiều aspect ratio | Sprite sắc nét, đèn/fog không gây lỗi dễ thấy ở tỷ lệ mục tiêu. |
| L | 20 nguồn sáng động trong combat | Không vượt ngân sách frame, không có lỗi Global Light trùng. |
| M | Unload/reload additive Scene | Không giữ Light2D/manager của Scene cũ; Prefab vẫn bind đúng. |
| N | Build mobile đồ họa API mục tiêu | Không shader hồng, normal/shadows/postprocess hiển thị đúng, FPS/bộ nhớ ổn. |

Mỗi ca nên có **ảnh/video, thời gian frame và kết quả pass/fail**. Khi kiểm tra performance, dùng cùng camera path và số lượng vật thể; thực hiện nhiều lượt đo vì thermal throttling, shader warm-up và cache có thể làm lượt đầu khác các lượt sau.

## 15. Bài tập: hang tối, đuốc và quái vật trong game 2D

**Tình huống:** một game Unity platformer sử dụng **URP 2D Renderer** có hai Sorting Layer chính: `Ground` cho Tilemap và `Characters` cho Player/Enemy. Một hang tối có **8 ngọn đuốc Point Light2D**, một Global Light2D màu xanh tối, Sprite Lit nhân vật với normal map, Tilemap tường có shadow shapes, và hiệu ứng hạt lửa khi tấn công. UI HUD dùng Screen Space – Overlay. Thiết bị đích cần đạt **30 FPS**.

**Dữ kiện thử hiệu năng (giả định):** bản baseline chỉ Global Light có GPU frame time **12 ms**. Khi bật 8 đuốc, normal maps, shadows và các hạt lửa, GPU frame time lên **24 ms**; khi có nhiều đòn đánh đồng thời, spike đạt **38 ms**. Đây là số liệu giả định của bài tập, không phải benchmark Unity.

### Yêu cầu

1. Phác họa cấu hình URP Pipeline Asset, 2D Renderer Data và Camera; nêu vì sao chỉ gắn Light2D vào một Scene dùng renderer 3D chưa đủ.
2. Thiết lập ánh sáng để **Ground và Characters** đều nhận Global/Point Light2D; giải thích khác biệt giữa Target Sorting Layers và Camera Culling Mask.
3. Đề xuất quy trình import/kiểm tra normal map cho nhân vật và kiểm tra flipX khi nhân vật quay hướng.
4. Chọn nơi cần ShadowCaster2D trong Tilemap, nêu tại sao Collider2D không tự làm bóng đúng.
5. Thiết kế xung sáng khi đánh: Sprite Hit Flash, Point Light2D pulse và Particle System; phân biệt phần hiệu ứng với tính toán sát thương Physics2D.
6. Tính chênh lệch GPU frame time từ baseline tới full scene, mức spike so với ngân sách 30 FPS và đề xuất **ba phép thử A/B**, mỗi lần chỉ thay một thiết lập.
7. Lập sáu ca kiểm thử chức năng và hai ca hiệu năng trên điện thoại, trong đó có HUD Overlay, Scene reload và nhiều ngọn đuốc.

### Tự đối chiếu

- Renderer phải là URP **2D Renderer** và Sprite cần Material **Sprite Lit** nếu muốn nhận Light2D. Target Sorting Layers phải chứa đúng `Ground`/`Characters`.
- Normal map cần texture phụ phù hợp và shader/Light2D có hỗ trợ; phép thử thay hướng đèn và flip nhân vật giúp phát hiện normal sai.
- Tường cần shadow geometry theo workflow ShadowCaster2D/Tilemap; Collider2D phục vụ Physics2D nên không mặc nhiên là hình bóng.
- Phần hit detection và HP chạy trong gameplay độc lập; VFX có thể bị pool giới hạn hoặc culling mà không làm mất sát thương.
- Full scene tăng `24 - 12 = 12 ms` GPU so baseline. Ngân sách 30 FPS khoảng `33,33 ms`; spike 38 ms vượt ngân sách khoảng `4,67 ms`. Tuy nhiên CPU và GPU có thể chạy song song, nên không cộng giản đơn tổng CPU với GPU frame time để dự đoán FPS.
- Có thể so tắt shadows, giảm vùng Point Light2D và tắt Bloom **trong ba lượt riêng**; đối chiếu GPU time và độ đọc chiến đấu để giữ phương án tốt nhất.

## 16. Checklist trước khi đưa vào gameplay thật

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| Project đang dùng đúng URP 2D Renderer chưa? | Camera, URP Asset/Quality và Renderer Data được xác minh. |
| Sprite/Tilemap có dùng đúng shader Lit/Unlit không? | Đối tượng nhận hoặc bỏ qua Light2D theo art direction. |
| Target Sorting Layers có đủ và không trùng Global Light không? | Các sprite cần sáng đều được chiếu, Global có owner rõ. |
| Normal map và bóng có hoạt động thực sự không? | Secondary Texture, normal, ShadowCaster2D và shapes được kiểm tra. |
| VFX và UI có dùng đúng compositing không? | Particles không mất thứ tự; HUD không bị tối ngoài ý muốn. |
| Có chính sách ánh sáng theo vùng và vòng đời Scene không? | Không nhiều script tranh quyền, không giữ Light2D đã bị Destroy. |
| Có đo CPU/GPU, overdraw, memory và shader trên build không? | Có baseline và A/B với thiết bị thấp nhất cần hỗ trợ. |

**Ghi nhớ:** một Scene 2D có ánh sáng đẹp bắt đầu bằng **đúng 2D Renderer**, sau đó mới đến Sprite Lit, Sorting Layer, Light2D, normal maps, ShadowCaster2D và VFX. Hãy tách dữ liệu gameplay khỏi hiệu ứng trình diễn, giữ HUD/Canvas rõ ràng, điều phối ánh sáng có một chủ sở hữu và đo GPU/overdraw trên thiết bị đích. Khi các tầng được tích hợp đúng, level 2D có chiều sâu ánh sáng mà vẫn giữ được khả năng đọc hành động và ngân sách hiệu năng của game.
