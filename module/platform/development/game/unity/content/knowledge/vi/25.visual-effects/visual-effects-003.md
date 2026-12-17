# Kết hợp texture, material, trail và mesh trong hiệu ứng

> **Chương:** Hiệu ứng hình ảnh  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một cú chém năng lượng trong game thường không phải một hình ảnh đơn lẻ. Người chơi thấy **vệt sáng kéo theo đầu vũ khí**, **các hạt tia lửa bùng ra lúc va chạm** và **một vòng xung kích mở rộng**. Ba lớp này có hình dạng, thời gian tồn tại và yêu cầu render khác nhau. Texture tạo chi tiết; material quyết định cách GPU vẽ chúng; trail nối các vị trí chuyển động thành một dải; mesh cung cấp hình học không thể mô tả tốt chỉ bằng billboard.

Bài này xây dựng một prefab **ArcImpactVfx** gồm bốn thành phần có chủ đích: **texture flipbook trên particle billboard**, **material tương thích URP**, **TrailRenderer trên đầu vệt chém**, và **mesh dạng vòng xung kích**. Một nhóm particle phụ tùy chọn sử dụng **Mesh render mode** để thấy sự khác nhau giữa mesh thật và billboard. Code C# điều phối thời điểm phát hiệu ứng, dọn đúng vòng đời và tái sử dụng một instance mà không để lại vệt cũ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Texture**, **Material**, **ParticleSystem**, **TrailRenderer** và **MeshRenderer** khi phối hợp một hiệu ứng.
2. Chọn **billboard**, **mesh particle**, **TrailRenderer** hoặc **Particle System Trails** theo hình dạng và chuyển động.
3. Chuẩn bị texture có kênh alpha, atlas/flipbook, UV và import settings phù hợp với nền tảng đích.
4. Chọn shader/material có hỗ trợ render pipeline hiện hành; giải thích **Alpha Blend**, **Additive**, **Opaque** và **Alpha Clipping**.
5. Thiết lập hệ Particle System với **Emission Burst**, **Color/Size over Lifetime**, **Texture Sheet Animation** và Renderer.
6. Tạo vệt trail có **Time**, **Width**, **Color**, **Minimum Vertex Distance** và texture mapping phù hợp.
7. Dùng mesh cho vòng xung kích và mảnh vỡ; kiểm tra hướng normal, UV, vật liệu và chi phí hình học.
8. Viết script phát hiệu ứng, cập nhật vệt theo thời gian, điều khiển mesh ring bằng **MaterialPropertyBlock**, rồi dọn khi hiệu ứng kết thúc.
9. Phát hiện lỗi **vệt nối xuyên scene**, material màu hồng, texture nền đen, sorting sai, particle không phát và hiệu năng suy giảm.
10. Đo CPU/GPU, số hạt, overdraw, draw calls và bộ nhớ trong player build thay vì chỉ đánh giá bằng mắt ở Editor.

## 2. Bản đồ trách nhiệm của một hiệu ứng

| Thành phần | Dữ liệu chính | Nó giải quyết việc gì? | Nó không tự làm |
| --- | --- | --- | --- |
| **Texture** | Màu, alpha, normal hoặc các kênh mask | Chi tiết trên bề mặt, hình tia sáng, flipbook. | Tự biến thành hiệu ứng nếu chưa được shader lấy mẫu. |
| **Material/Shader** | Shader, màu, blending, depth, texture properties | Quyết định pixel được tính và hòa trộn thế nào. | Tự quyết định lúc gameplay gây sát thương. |
| **ParticleSystem** | Spawn, lifetime, velocity, color, size, shape | Điều phối nhiều phần tử ngắn hạn. | Bảo đảm mọi hạt đều là mesh 3D hoặc tự có physics gameplay. |
| **TrailRenderer** | Các vị trí mẫu theo thời gian, width, màu, material | Tạo dải hình học đi theo một Transform di chuyển. | Tạo vệt có hình đẹp nếu object không di chuyển. |
| **MeshRenderer + MeshFilter** | Hình học, UV, normals, material | Render vòng, mảnh vỡ hoặc hình độc lập theo không gian 3D. | Tự phóng to hoặc tự fade khi không có animation/script. |

Một tổ hợp minh họa:

```mermaid
flowchart LR
    G["Gameplay: cú đánh trúng đích"] --> C["ArcImpactVfx: điều phối thời gian"]
    C --> T["TrailTip + TrailRenderer"]
    C --> P["Sparks: ParticleSystem billboard"]
    C --> S["Shards: ParticleSystem mesh (tùy chọn)"]
    C --> R["ImpactRing: MeshRenderer"]
    X["Texture / flipbook"] --> P
    X --> T
    X --> R
    M["Materials: blending, màu, depth"] --> T
    M --> P
    M --> S
    M --> R
```

**Nguyên tắc:** gameplay quyết định *khi nào có cú chém và nó gây gì*; VFX quyết định *cú chém trông như thế nào*. Không để một particle tự gây sát thương chỉ vì nó bay qua đối tượng nếu cơ chế gameplay không được thiết kế như vậy.

## 3. Chọn kiểu biểu diễn: billboard, trail hay mesh?

| Bài toán | Công cụ thường hợp lý | Điểm đánh đổi |
| --- | --- | --- |
| Tia lửa, khói, đốm sáng nhỏ | Particle System với **Billboard** | Ít hình học, nhưng dễ lộ tính phẳng và gây overdraw. |
| Vệt kiếm/đạn/nhân vật chạy nhanh | **TrailRenderer** hoặc Particle System Trails | Phụ thuộc vị trí mẫu và time; teleports cần Clear. |
| Mảnh đá, mảnh kim loại quay trong không gian | Particle System với **Mesh** render mode | Có độ dày và normal nhưng tăng vertex/lighting cost. |
| Vòng xung kích, mặt chắn, vòng phép thuật có hình cố định | **MeshRenderer** với Quad/ring mesh | Dễ điều khiển hình, UV và độ lớn; cần tự quản lifecycle. |
| Hàng chục nghìn hạt/mô phỏng GPU phức tạp | **Visual Effect Graph** khi pipeline/platform hỗ trợ | Workflow riêng; không thay thế trực tiếp mọi ParticleSystem. |

**Billboard** là hình phẳng quay hướng về camera hoặc theo cấu hình alignment. Nó thường phù hợp tia sáng nhỏ nhưng không có silhouette 3D thật. **Mesh particle** dùng một Mesh làm hình của từng hạt; nó có thể xoay/nhận ánh sáng theo shader, nhưng không tự phù hợp với mọi loại khói.

**TrailRenderer** không phải cùng component với module **Trails** của Particle System. TrailRenderer bám theo Transform; Particle System Trails tạo vệt gắn với lịch sử chuyển động của **hạt**, có thể dùng chế độ **Per Particle** hoặc **Ribbon** theo tính năng/phần mềm. Chọn một hoặc phối hợp có chủ đích; đừng bật cả hai chỉ vì tên giống nhau.

## 4. Chuẩn bị texture và flipbook

### 4.1. Hai texture cần cho prefab

Tạo bằng công cụ vẽ 2D yêu thích:

1. **`T_SlashGradient.png`**: một dải sáng trắng ở giữa, chuyển dần sang alpha bằng 0 ở mép. Có thể dùng texture 256 × 64 pixel. Texture được kéo dọc theo trail.
2. **`T_SparkFlipbook.png`**: atlas **4 cột × 2 hàng**, tám frame 128 × 128 pixel mỗi ô; toàn atlas 512 × 256 pixel. Mỗi frame vẽ một tia sáng đang bùng rồi tan; nền phải có alpha = 0.
3. **`T_ImpactRing.png`**: hình vòng tròn viền sáng trên nền alpha = 0, ví dụ 256 × 256 pixel; dùng trên một Quad/mesh phẳng làm vòng xung kích.

Các kích thước chỉ là **giá trị bài tập**, không phải yêu cầu bắt buộc. Ở camera gần, texture 256 px có thể chưa đủ sắc; ở mobile, texture quá lớn dễ tốn memory/băng thông.

**Alpha khác màu nền đen.** Một file PNG có vùng nền RGB = đen **và alpha = 1** vẫn bị vẽ thành tấm hình đen; shader không tự đoán màu đen nghĩa là trong suốt.

### 4.2. Import Settings cần kiểm tra

| Thuộc tính | Cách chọn cho demo | Vì sao |
| --- | --- | --- |
| **Texture Type** | `Default` cho texture sampling thông thường; Sprite nếu workflow yêu cầu | Không bắt buộc slice Sprite để ParticleSystem lấy từng ô flipbook. |
| **Alpha Source** | Dùng alpha của file | Giữ vùng nền trong suốt. |
| **sRGB (Color Texture)** | Bật cho màu hình ảnh thông thường | Không nhầm dữ liệu mask/normal với màu; tuyến tính hóa theo pipeline. |
| **Wrap Mode** | `Clamp` cho ring/flipbook; `Repeat` khi trail UV cần lặp | Tránh viền atlas bị lấy mẫu từ đầu kia của texture. |
| **Filter Mode** | `Bilinear` làm mượt; `Point` cho pixel-art | Ảnh hưởng viền khi phóng to/thu nhỏ. |
| **Mip Maps** | Tùy kích thước và góc nhìn | Hữu ích khi texture ở xa; cần kiểm tra atlas bị bleeding giữa các ô. |
| **Compression** | Theo target platform và alpha support | Giảm memory, nhưng có thể làm xấu các tia sáng mảnh. |
| **Max Size** | Theo nhu cầu hiển thị thực | Không giữ texture 4K cho một đốm sáng vài pixel. |

**Atlas bleeding:** khi sampling sát ranh giới giữa hai frame, bộ lọc/mipmap có thể lấy màu từ ô lân cận. Có thể thêm padding cho khung, chỉnh thiết kế atlas hoặc dùng công cụ flipbook hỗ trợ ô đúng; kiểm tra trực tiếp ở khoảng cách game.

### 4.3. Flipbook: mỗi hạt không cần một GameObject mới cho từng frame

Trong Particle System, module **Texture Sheet Animation** có thể dùng **Grid**:

- **Tiles X = 4**, **Tiles Y = 2**;
- **Animation = Whole Sheet** để đi qua tám ô;
- **Frame over Time** từ 0 đến 1 theo normalized particle lifetime;
- **Start Frame** theo nhu cầu: cố định 0 để phát từ đầu hoặc random nếu muốn biến thể.

Khi một hạt sống 0,4 giây, Unity dùng thiết lập flipbook để thay UV theo tuổi của hạt. Đừng dùng một `MonoBehaviour.Update` trên từng hạt chỉ để đổi sprite; module Particle System đã giải quyết trường hợp này.

## 5. Material và render pipeline

### 5.1. Một texture có thể trông rất khác dưới các shader

Shader quyết định màu texture được dùng như thế nào, có nhận đèn hay không, cách alpha blending với nền và depth hoạt động.

| Kiểu material | Hành vi | Ví dụ |
| --- | --- | --- |
| **Opaque** | Bề mặt thường có depth writing và che khuất rõ. | Mảnh đá/kim loại dạng mesh. |
| **Alpha Blend** | Pha pixel với nền dựa vào alpha. | Khói, vòng phép thuật bán trong suốt. |
| **Additive** | Thêm sáng vào nền theo công thức blend của shader; thường làm nền sáng hơn. | Tia laser, spark, vệt năng lượng. |
| **Alpha Clip / Cutout** | Loại bỏ pixel dưới ngưỡng, không phải mờ dần. | Mảnh lá hoặc hiệu ứng dissolve cắt rời. |

Với **URP**, dùng shader particle được pipeline hỗ trợ, chẳng hạn biến thể **Particles Unlit** cho spark/trail và **URP Unlit** cho Quad ring, cấu hình Transparent/Additive theo Inspector hoặc Shader Graph tương đương. Tên shader và các tùy chọn blend có thể thay đổi theo phiên bản URP.

**Không dùng shader Built-in Particles làm mẫu cố định cho project URP/HDRP.** Material màu hồng thường báo shader không biên dịch hoặc không tương thích render pipeline đang chạy, không phải lỗi texture import.

### 5.2. Alpha Blend hay Additive cho từng lớp?

- **Spark:** thử **Additive** nếu muốn tia sáng nổi trên nền tối; kiểm tra trên nền trắng vì additive có thể gần như biến mất.
- **Trail:** thử Additive hoặc Alpha Blend tùy art direction; trail càng nhiều lớp càng dễ cháy sáng.
- **Ring:** thử **Alpha Blend** trên Quad để viền rõ và vùng giữa vẫn trong; nếu muốn bloom, cấu hình Emission/HDR và post-processing phù hợp.
- **Shard mesh:** dùng Opaque/Lit hoặc Unlit nếu muốn hình khối rõ, không cần trong suốt.

**Emission không tự tạo bloom.** Nếu cần quầng sáng lan ngoài vật thể, camera/pipeline phải hỗ trợ HDR và post-processing Bloom được cấu hình. Không tăng cường độ màu vô hạn để bù cho một Volume chưa bật.

### 5.3. Depth, sorting và overdraw

Các material transparent có thể dùng depth testing nhưng thường không ghi depth theo cách Opaque. Nhiều mặt trong suốt chồng nhau có thể:

- Render sai thứ tự tương đối với những object khác;
- Tốn GPU vì cùng một pixel bị tô nhiều lần (**overdraw**);
- Trông khác nhau giữa camera, render pipeline và quality level.

Đừng dùng một material Double-Sided/Transparent cho mọi mesh 3D khi không cần. Với VFX, chi phí thường phụ thuộc **diện tích pixel phủ màn hình**, không chỉ số tam giác.

## 6. Particle System: hạt tia sáng theo texture flipbook

### 6.1. Tạo hệ Sparks

Trong prefab sau này, tạo child **`Sparks`** có **Particle System** và **ParticleSystemRenderer**:

| Module | Giá trị khởi đầu minh họa |
| --- | --- |
| **Main / Duration** | `0.5 s` |
| **Main / Looping** | **Off** |
| **Main / Play On Awake** | **Off** |
| **Main / Start Lifetime** | `0.35–0.55 s` |
| **Main / Start Speed** | `1.5–3.0 units/s` |
| **Main / Start Size** | `0.08–0.18 units` |
| **Main / Max Particles** | Khoảng `64` |
| **Emission / Rate over Time** | `0` |
| **Emission / Burst** | 1 burst khoảng `16–24` hạt tại thời điểm 0 |
| **Shape** | Cone hoặc Sphere nhỏ theo hướng va chạm |
| **Color over Lifetime** | Trắng/cyan → alpha về 0 |
| **Size over Lifetime** | Giảm dần về 0 |
| **Texture Sheet Animation** | Grid 4 × 2, Whole Sheet, Frame over Time 0 → 1 |
| **Renderer / Render Mode** | **Billboard** |
| **Renderer / Material** | Material spark dùng `T_SparkFlipbook`, shader URP particle thích hợp |

Với hiệu ứng một lần, dùng **Burst** thay vì Rate over Time cao chạy mãi. Tắt Play On Awake để hệ thống C# quyết định thời điểm phát; nếu không, Prefab có thể bắn tia khi vừa Instantiate trước khi nhân vật thực sự chém.

### 6.2. Local hay World Simulation Space?

- **Local:** hạt còn chịu ảnh hưởng của Transform parent khi parent di chuyển; hữu ích cho khói gắn với thiết bị đang hoạt động.
- **World:** hạt được phát ra rồi tiếp tục tồn tại trong world, dù emitter di chuyển; phù hợp mảnh va chạm đã bay ra.

Trong bài demo, effect root đứng yên tại điểm phát, nên cả hai có thể dễ quan sát. Khi gắn VFX vào projectile di chuyển, phải thử **Simulation Space = World** nếu muốn tia lửa đã phát **không bị kéo theo** projectile.

Cũng cần phân biệt **Shape** (vùng và hướng khởi tạo hạt) với **Renderer** (hạt được vẽ thành billboard hay mesh); hai module giải quyết hai công việc riêng.

### 6.3. Texture Sheet Animation khác Particle System Trails

- **Texture Sheet Animation** đổi vùng UV trên texture theo tuổi của từng hạt.
- **Trails module** vẽ dải hình học theo đường đi của hạt, có thời gian tồn tại và material trail riêng.

Bạn có thể bật cả hai trong một Particle System, nhưng lúc đó vừa có chi phí billboard, vừa có chi phí trail. Bài thực hành dùng **TrailRenderer độc lập** cho nét chém chính để dễ làm chủ hình dáng; Sparks chưa cần bật Trails module.

## 7. TrailRenderer: một dải hình học theo đầu vệt chém

### 7.1. Nguyên lý

`TrailRenderer` ghi lại những vị trí của GameObject theo thời gian, sau đó tạo một **strip mesh** nối chúng. Khi đầu vệt không di chuyển, nó không tự tạo một cung kiếm đẹp. Muốn vệt cong, hãy cho **Transform đầu trail di chuyển theo quỹ đạo cong**.

Các thuộc tính:

| Thuộc tính | Giá trị gợi ý | Tác dụng |
| --- | --- | --- |
| **Time** | `0.28–0.40 s` | Mỗi đoạn trail sống bao lâu. |
| **Min Vertex Distance** | `0.04–0.10 world units` | Khoảng di chuyển để thêm đỉnh mới; quá nhỏ tạo nhiều đỉnh. |
| **Width Curve** | Từ rộng vừa ở đầu, mỏng về cuối | Silhouette của vệt; cần kiểm tra trục normalized time của curve. |
| **Color Gradient** | Cyan sáng → alpha 0 | Fade phần vệt cũ. |
| **Alignment** | `View` cho camera-facing, hoặc `Transform Z` tùy hiệu ứng | Hướng mặt dải trail. |
| **Texture Mode** | `Stretch` hoặc `Tile` | Cách UV đi dọc strip; chọn phù hợp texture và wrap. |
| **Emitting** | **Off lúc prefab chưa phát** | Tránh vệt sinh ra khi instantiate/teleport. |
| **Material** | `MAT_SlashTrail` | Shader/blend của dải trail. |

`Time` là **thời gian tồn tại của đoạn trail**, không phải tổng thời gian chạy animation cú chém. Với cú chém kéo dài 0,25 s, để Time 0,35 s giúp vệt còn lưu lại một chút sau khi đầu vệt dừng.

### 7.2. Stretch khác Tile

- **Stretch:** texture được kéo để phủ dọc cả chiều dài trail; phù hợp gradient/shape tổng thể.
- **Tile:** texture được lặp dọc strip theo cấu hình tương ứng; phù hợp đường vân chạy dọc vệt. Texture import nên có Wrap Mode = Repeat khi dùng lặp.

Một texture có đường nét dài sẽ bị méo khi trail thay đổi chiều dài nếu dùng Stretch. Với Tile, bạn phải kiểm tra tần suất lặp, seam và texture sampling ở các góc.

### 7.3. Vì sao phải Clear khi tái sử dụng?

Giả sử effect chạy ở world position A, tạm ngừng rồi bạn chuyển object sang B. Nếu TrailRenderer còn lưu điểm của lần chạy trước, một vệt dài có thể nối A tới B.

Thứ tự an toàn khi tái sử dụng:

1. Đặt **`trail.emitting = false`**;
2. Chuyển root effect tới vị trí mới, đặt TrailTip về điểm khởi đầu;
3. Gọi **`trail.Clear()`** để bỏ các điểm cũ;
4. Bật **`trail.emitting = true`** khi bắt đầu quỹ đạo mới;
5. Sau khi kết thúc sweep, tắt Emitting nhưng giữ effect active cho tail fade đủ thời gian.

**Đừng chỉ gọi `Destroy` hay `SetActive(false)` để đoán rằng trail luôn được reset đúng theo ý đồ.** Khi pooling hoặc teleport, việc Clear có chủ đích giúp tránh artifact khó tái hiện.

## 8. Mesh trong hiệu ứng: vòng xung kích và mảnh vỡ

### 8.1. MeshRenderer cho vòng xung kích

Một **Quad** mặc định là mesh phẳng có UV phù hợp, có thể kết hợp với texture `T_ImpactRing`. Quad được xem như **mesh có vật liệu**, không phải particle billboard.

Tạo child **`ImpactRing`**:

- **MeshFilter:** Quad mesh (có thể dùng primitive Quad).
- **MeshRenderer:** `MAT_ImpactRing`, shader URP Unlit Transparent, dùng texture ring có alpha.
- **Local Position:** đặt gần điểm kết thúc vệt, ví dụ `(1.2, 0, 0)`.
- **Local Rotation:** hướng mặt Quad về Camera trong cảnh thử. Quad có thể biến mất vì backface culling nếu quay ngược.
- **Local Scale:** `(1, 1, 1)` làm kích thước cơ sở; script sẽ nhân hệ số nở theo thời gian.
- **Renderer.enabled:** sẽ được script bật khi va chạm và tắt khi hiệu ứng kết thúc.

**Texture ring** chứa vùng giữa alpha = 0, chỉ có viền. Nếu dùng material Additive, vùng giữa cần RGB gần 0 để không vô tình làm sáng toàn bộ mặt Quad.

### 8.2. Mesh particle cho mảnh vỡ

Tạo một child Particle System tên `MeshShards` (tùy chọn):

1. Đặt **Looping = Off**, **Play On Awake = Off**, **Emission Rate = 0**;
2. Tạo burst khoảng `6–10` hạt, lifetime `0.4–0.6 s`;
3. Trong **Renderer**, chọn **Render Mode = Mesh**;
4. Chọn một mesh đơn giản (ví dụ mảnh tam giác/low-poly shard) vào field **Mesh**;
5. Gán material phù hợp: Unlit nếu muốn khối sáng ổn định, Lit nếu cần chịu ánh sáng scene;
6. Thử Start Rotation/Rotation over Lifetime để shard xoay;
7. Điều chỉnh gravity/speed nếu cần, nhưng không giả định Mesh particle là Rigidbody vật lý.

Khác với Quad ring, mỗi hạt MeshShards có thể có transform riêng do Particle System điều phối. Một vài chục shard có thể hợp lý; hàng nghìn shard nhiều polygon và có shadow thường không phù hợp cho VFX nhỏ trên mobile.

### 8.3. Mesh ảnh hưởng chi phí và hình ảnh

- **Triangle/vertex count:** tăng geometry processing.
- **UV:** quyết định texture nằm ở đâu trên mesh; thiếu UV có thể làm hình mask không đúng.
- **Normals:** cần đúng nếu dùng Lit shader; với Unlit, ảnh hưởng ánh sáng trực tiếp có thể không cần.
- **Backface culling:** một mặt chỉ vẽ mặt trước trừ khi material hỗ trợ hai mặt.
- **Shadows:** mảnh vụn cực nhỏ thường không cần cast realtime shadows.
- **Bounds/culling:** mesh/bounding box sai có thể làm hiệu ứng mất sớm ở rìa camera.

Đừng chuyển toàn bộ billboard thành mesh để “tăng chất lượng” nếu người chơi chỉ thấy các đốm sáng vài pixel.

## 9. Thực hành tổng hợp: prefab ArcImpactVfx

### 9.1. Chuẩn bị project

Ví dụ dùng **Unity 3D + URP**. Trước khi bắt đầu:

1. Kiểm tra **Universal RP** đã được cài và URP Pipeline Asset đang active ở Graphics/Quality;
2. Dùng Material/shader tương thích URP để tránh hiện màu hồng;
3. Tạo scene `Assets/Scenes/ArcImpactLab.unity` với Camera nhìn thấy vùng gần gốc world, một Ground và một Cube mục tiêu;
4. Tạo ba texture ở mục 4 cùng ba material `MAT_Sparks`, `MAT_SlashTrail` và `MAT_ImpactRing`; tạo thêm `MAT_Shards` nếu bật mesh shards;
5. Tạo Empty GameObject `EffectSpawn` đặt trước Camera và hướng sao cho mặt Quad ring nhìn thấy rõ.

Thí nghiệm này **không cần hệ combat thật**. Một Button UI sẽ gọi hiệu ứng; về sau script vũ khí có thể gọi cùng public method khi hit được xác nhận.

### 9.2. Hierarchy và reference

```text
ArcImpactVfx (root, ArcImpactVfx.cs)
├── TrailTip (Transform + TrailRenderer)
├── Sparks (ParticleSystem + ParticleSystemRenderer Billboard)
├── MeshShards (ParticleSystem + ParticleSystemRenderer Mesh) [tùy chọn]
└── ImpactRing (MeshFilter Quad + MeshRenderer)

VfxDemo (ArcImpactVfxDemo.cs)
└── tham chiếu Prefab ArcImpactVfx + EffectSpawn

Canvas
└── Button "Phát hiệu ứng" → VfxDemo.TriggerEffect()
```

Trong prefab:

- TrailTip localPosition đầu = `(-1.2, 0, 0)`; script di chuyển dọc một cung đến `(1.2, 0, 0)`.
- Sparks/MeshShards được đặt gần **`(1.2, 0, 0)`** để trùng điểm va chạm cuối cú chém.
- ImpactRing cũng ở `(1.2, 0, 0)`; Quad phải hướng mặt về phía camera, không bị nằm ngang ngoài ý đồ.
- Bỏ **Play On Awake** cho các Particle Systems; bỏ **Emitting** trên TrailRenderer trong prefab.
- Gắn script `ArcImpactVfx` trên root, kéo TrailTip, TrailRenderer, ImpactRing transform/renderer và mảng impact Particle Systems vào các field Inspector.

### 9.3. Hợp đồng thời gian

| Pha | Thời lượng ví dụ | Hành vi |
| --- | --- | --- |
| **Sweep** | `0–0.25 s` | TrailTip chạy theo quỹ đạo cong; TrailRenderer đang emitting. |
| **Impact** | Bắt đầu ở `0.25 s` | Dừng phát trail, bắn một burst Sparks/Shards, bật ImpactRing. |
| **Fade** | `0.25–0.80 s` | Trail tự biến mất theo Time; ring phóng to và mờ dần. |
| **Cleanup** | Sau khi mọi phần có đủ thời gian tan | Root tự SetActive(false) để có thể tái sử dụng. |

Chọn lifetime của Sparks/Shards **ngắn hơn khoảng giữ effect sau Impact**. Nếu đặt hạt sống 3 giây nhưng effect tự tắt sau 0,8 giây, hạt sẽ bị cắt đột ngột; đó là lỗi thiết kế thời gian, không phải lỗi material.

## 10. Script hoàn chỉnh ArcImpactVfx.cs

Tạo file `Assets/Scripts/ArcImpactVfx.cs`:

```csharp
using UnityEngine;

public sealed class ArcImpactVfx : MonoBehaviour
{
    private static readonly int BaseColorId =
        Shader.PropertyToID("_BaseColor");

    [Header("Trail")]
    [SerializeField] private Transform trailTip;
    [SerializeField] private TrailRenderer trail;
    [SerializeField] private Vector3 startLocal =
        new Vector3(-1.2f, 0f, 0f);
    [SerializeField] private Vector3 endLocal =
        new Vector3(1.2f, 0f, 0f);
    [SerializeField] private float arcHeight = 0.8f;
    [SerializeField, Min(0.01f)]
    private float sweepDuration = 0.25f;

    [Header("Impact")]
    [SerializeField] private ParticleSystem[] impactSystems;
    [SerializeField] private Transform ringTransform;
    [SerializeField] private Renderer ringRenderer;
    [SerializeField] private Color ringTint =
        new Color(0.2f, 0.9f, 1f, 0.8f);
    [SerializeField, Min(0.01f)]
    private float ringDuration = 0.5f;
    [SerializeField, Min(0.01f)]
    private float lingerAfterImpact = 0.8f;
    [SerializeField, Min(0.01f)]
    private float ringFinalScale = 2.5f;

    private MaterialPropertyBlock ringBlock;
    private Vector3 baseRingScale;
    private float elapsed;
    private bool running;
    private bool impactStarted;

    private void Awake()
    {
        if (trailTip == null || trail == null ||
            ringTransform == null || ringRenderer == null)
        {
            Debug.LogError(
                "ArcImpactVfx: thiếu TrailTip, Trail, "
                + "Ring Transform hoặc Ring Renderer.", this
            );
            enabled = false;
            return;
        }

        baseRingScale = ringTransform.localScale;
        ringBlock = new MaterialPropertyBlock();
        ResetVisuals();
    }

    public void PlayAt(Vector3 worldPosition, Quaternion worldRotation)
    {
        if (!enabled || !gameObject.activeInHierarchy ||
            trail == null || ringRenderer == null)
        {
            return;
        }

        running = false;
        ResetVisuals();

        // Không tạo đoạn nối từ vị trí cũ sang vị trí mới.
        transform.SetPositionAndRotation(
            worldPosition, worldRotation
        );

        trailTip.localPosition = startLocal;
        trail.Clear();
        trail.emitting = true;

        elapsed = 0f;
        impactStarted = false;
        running = true;
    }

    private void Update()
    {
        if (!running)
            return;

        elapsed += Time.deltaTime;

        if (!impactStarted && elapsed < sweepDuration)
        {
            float t = Mathf.Clamp01(elapsed / sweepDuration);
            float inverse = 1f - t;

            Vector3 control =
                (startLocal + endLocal) * 0.5f +
                Vector3.up * arcHeight;

            // Đường cong Bézier bậc hai.
            trailTip.localPosition =
                inverse * inverse * startLocal +
                2f * inverse * t * control +
                t * t * endLocal;
        }
        else if (!impactStarted)
        {
            StartImpact();
        }

        if (impactStarted)
        {
            float age = elapsed - sweepDuration;
            float t = Mathf.Clamp01(age / ringDuration);

            ringTransform.localScale = baseRingScale *
                Mathf.Lerp(0.25f, ringFinalScale, t);

            Color faded = ringTint;
            faded.a *= 1f - t;
            SetRingColor(faded);
        }

        float safeLinger = Mathf.Max(
            lingerAfterImpact,
            ringDuration,
            trail.time
        );

        if (elapsed >= sweepDuration + safeLinger)
        {
            running = false;
            gameObject.SetActive(false);
        }
    }

    private void StartImpact()
    {
        impactStarted = true;
        trailTip.localPosition = endLocal;
        trail.emitting = false;

        if (impactSystems != null)
        {
            foreach (ParticleSystem system in impactSystems)
            {
                if (system != null)
                    system.Play(true);
            }
        }

        ringRenderer.enabled = true;
        ringTransform.localScale = baseRingScale * 0.25f;
        SetRingColor(ringTint);
    }

    private void SetRingColor(Color color)
    {
        ringRenderer.GetPropertyBlock(ringBlock);
        ringBlock.SetColor(BaseColorId, color);
        ringRenderer.SetPropertyBlock(ringBlock);
    }

    private void ResetVisuals()
    {
        if (trail != null)
        {
            trail.emitting = false;
            trail.Clear();
        }

        if (impactSystems != null)
        {
            foreach (ParticleSystem system in impactSystems)
            {
                if (system != null)
                {
                    system.Stop(
                        true,
                        ParticleSystemStopBehavior.StopEmittingAndClear
                    );
                }
            }
        }

        if (ringRenderer != null)
            ringRenderer.enabled = false;

        if (ringTransform != null)
            ringTransform.localScale = baseRingScale;
    }

    private void OnDisable()
    {
        running = false;
        impactStarted = false;
        ResetVisuals();
    }
}
```

### 10.1. Những điểm kỹ thuật cần hiểu

**Quỹ đạo Bézier:** với ba điểm \(A\), \(C\), \(B\), vị trí đầu trail tại \(t \in [0,1]\) là:

\[
P(t)=(1-t)^2 A+2(1-t)tC+t^2B
\]

Đường cong này chỉ điều khiển **vệt hình ảnh**, không áp lực vật lý lên Player hoặc Enemy. Nếu vũ khí có Animation, trong sản phẩm bạn có thể cho TrailTip đi theo bone vũ khí thay vì sử dụng Bézier, nhưng vẫn phải dọn lịch sử trail đúng cách khi teleport/spawn lại.

**Particle Systems:** danh sách `impactSystems` chứa **Sparks** và tùy chọn **MeshShards**, cho phép phát cả billboard và mesh particle tại cùng thời điểm. Không thêm Particle System đang Looping hoặc có lifetime vượt thời gian linger mà không cập nhật script.

**Vòng xung kích:** script dùng `MaterialPropertyBlock` thay đổi property màu **`_BaseColor`** của `MAT_ImpactRing`. Chọn shader URP Unlit có property này hoặc sửa ID cho đúng Reference của shader bạn dùng. Nếu material không dùng `_BaseColor`, scale ring vẫn tăng nhưng alpha fade sẽ không có hiệu lực.

**Thời gian:** script dùng `Time.deltaTime`, nên hiệu ứng dừng khi game pause bằng `Time.timeScale = 0`. Đối với hiệu ứng menu phải chạy khi pause, đổi sang `Time.unscaledDeltaTime` và kiểm tra ParticleSystem có dùng unscaled time phù hợp. Không tự pha trộn hai loại đồng hồ.

**Cleanup:** `SetActive(false)` chỉ ẩn/tạm ngừng instance; script gọi `Clear` và `StopEmittingAndClear` khi disable để không giữ trail/hạt cũ cho lần PlayAt tiếp theo. Đây là cơ chế thuận tiện cho pooling; **không tự hủy asset/prefab**.

### 10.2. Giới hạn thiết kế của script

Code minh họa **một instance đang chạy một lượt hiệu ứng**. Gọi `PlayAt` lần nữa khi effect chưa xong sẽ **restart** và xóa các phần của lượt cũ. Nếu trò chơi cần nhiều cú chém đồng thời, nên dùng **pool nhiều instance** thay vì cho tất cả combat events gọi cùng một component đang phát.

`ringFinalScale` là hệ số so với scale gốc của ImpactRing; nếu prefab có localScale rất lớn, giá trị 2.5 có thể cho vòng quá rộng. Đặt scale trên prefab và quan sát trong Game view.

Trong URP, `MaterialPropertyBlock` có thể làm renderer không phù hợp với SRP Batcher. Với một hiệu ứng ngắn, điều này có thể chấp nhận; với hàng nghìn ring, cần đo và đánh giá cách dùng shared material, GPU instancing hoặc hệ VFX khác.

## 11. Script demo tái sử dụng một instance

Để test mà không liên tục Instantiate rồi bỏ quên object, tạo `Assets/Scripts/ArcImpactVfxDemo.cs`:

```csharp
using UnityEngine;

public sealed class ArcImpactVfxDemo : MonoBehaviour
{
    [SerializeField] private ArcImpactVfx effectPrefab;
    [SerializeField] private Transform spawnPoint;

    private ArcImpactVfx instance;

    public void TriggerEffect()
    {
        if (effectPrefab == null || spawnPoint == null)
        {
            Debug.LogWarning(
                "Chưa gán Effect Prefab hoặc Spawn Point.", this
            );
            return;
        }

        if (instance == null)
            instance = Instantiate(effectPrefab);

        instance.gameObject.SetActive(true);

        instance.PlayAt(
            spawnPoint.position,
            spawnPoint.rotation
        );
    }

    private void OnDestroy()
    {
        if (instance != null)
            Destroy(instance.gameObject);
    }
}
```

Gắn script lên `VfxDemo`, kéo prefab và EffectSpawn vào Inspector. Nối Canvas Button `Phát hiệu ứng` → `ArcImpactVfxDemo.TriggerEffect()`.

Chạy Play:

1. Bấm một lần, vệt chém xuất hiện trước; ở cuối sweep, Sparks bùng và ImpactRing nở.
2. Bấm lại khi hiệu ứng đã tắt: cùng instance được kích hoạt, không tạo vệt nối từ vị trí cũ.
3. Dịch chuyển EffectSpawn sang vị trí xa trước khi bấm lần nữa: không còn đường trail “xuyên màn hình” từ điểm cũ.
4. Bấm liên tục khi hiệu ứng đang phát: lượt trước bị restart, cho thấy lý do cần **pool** nếu phải hiển thị nhiều lượt đồng thời.
5. Mở Hierarchy trong Play: số instance trong demo giữ nguyên **một**, không tăng sau mỗi lần bấm.

**Để tích hợp vào gameplay:** đừng đặt luật trừ HP trong ArcImpactVfx. Combat system có thể phát hiệu ứng sau khi hit đã được xác nhận, đồng thời dùng AudioSource/VFX khác để phản hồi. Với nhiều mục tiêu, tạo pool có số instance giới hạn và xác định chính sách khi pool hết chỗ.

## 12. Nâng chất lượng mà không làm effect phức tạp vô ích

### 12.1. Độ nhịp giữa các lớp

Một hiệu ứng dễ đọc thường có:

- **Anticipation:** một vệt ngắn báo hướng/đòn sắp tung;
- **Action:** trail chạy rõ theo hướng đánh;
- **Impact:** burst + ring xuất hiện đúng thời điểm;
- **Decay:** các phần khác nhau tan biến theo thứ tự.

Nếu burst xuất hiện trước khi vệt đến đích, hình ảnh có thể trông như đánh trượt. Nếu ring quá to, nó che nhân vật và UI. Đặt độ ưu tiên theo gameplay: **vị trí và hướng của cú đánh phải đọc được**, còn số hạt chỉ là trang trí.

### 12.2. Camera và không gian tọa độ

- TrailRenderer **Alignment = View** có thể làm vệt xoay theo camera; phù hợp game 2D/third-person nhưng cần test góc nhìn từ bên hông.
- Ring Quad có mặt phẳng cố định; khi camera di chuyển quanh effect, nên cân nhắc một script billboard hoặc một **mesh vòng 3D** có hướng rõ ràng.
- Particle billboard có thể quay theo camera; Mesh particle giữ hình 3D tùy cấu hình.
- VFX dùng World simulation có thể để lại hạt ở đúng vị trí hit, còn Local simulation có thể làm hạt bị kéo theo root nếu root còn di chuyển.

Không phải hiệu ứng đẹp ở góc camera của Editor sẽ đẹp ở góc camera trong game.

### 12.3. Kết hợp Shader Graph khi cần

Đối với ring/trail có yêu cầu đặc biệt, dùng Shader Graph tương thích URP để tạo:

- Fresnel cho viền nhìn theo góc;
- Noise/panner cho vân năng lượng chuyển động;
- Color/Alpha theo property của gameplay;
- Dissolve/cutout nếu muốn tan biến từng mảng.

**Shader Graph và Visual Effect Graph khác nhau.** Shader Graph xây dựng logic shading/material; Visual Effect Graph là hệ thống tạo/mô phỏng và render VFX quy mô lớn trong những pipeline/platform được hỗ trợ. Bài này dùng ParticleSystem + MeshRenderer + TrailRenderer, không bắt buộc VFX Graph.

### 12.4. Khi nào nên thêm âm thanh?

VFX là một phần feedback gameplay. Có thể phát **AudioClip impact** tại thời điểm `StartImpact()`, nhưng phải bảo đảm âm thanh có owner riêng và không giữ một AudioSource bị Destroy giữa chừng. Nếu âm phát theo vị trí, kiểm tra 3D spatial blend, attenuation và số âm đồng thời. Không dùng một particle count để tự động phát âm trên từng hạt.

## 13. Hiệu năng: xem overdraw trước khi đếm particle

### 13.1. Bốn nhóm chi phí

| Nhóm | Nguồn chi phí | Cách giảm phù hợp |
| --- | --- | --- |
| **CPU Particle/System** | Emit, cập nhật hạt, module phức tạp, tạo/destroy prefab | Burst hợp lý, dùng pooling, ít module không cần. |
| **Geometry** | Trail vertices, mesh particle vertices, renderer count | Tăng Min Vertex Distance có kiểm soát, giảm mesh detail, hạn chế shard. |
| **GPU Pixel/Overdraw** | Billboard transparent phủ màn hình, nhiều ring/trail chồng nhau | Giảm diện tích/hạt, texture alpha hợp lý, chọn shader/blend đơn giản. |
| **Memory/Bandwidth** | Texture atlas, material variants, render targets, shader/postprocessing | Giảm độ phân giải/format phù hợp, chia sẻ asset đúng, hạn chế biến thể dư. |

Một particle Billboard kích thước màn hình 500 × 500 pixel có thể gây nhiều công việc fragment hơn hàng trăm spark nhỏ. Vì vậy **“chỉ có 20 hạt” không đủ để kết luận nhẹ**.

### 13.2. Những gì cần đo

1. **Unity Profiler CPU/GPU frame time (ms)**; so sánh cùng scene, camera, resolution và số lượt phát.
2. **Frame Debugger** để xem các draw calls/pass; kiểm tra hiệu ứng có bị render nhiều lần do camera hoặc pass không.
3. Quan sát **overdraw** bằng công cụ debug render phù hợp với pipeline/version; không coi đây là con số tuyệt đối không cần đo GPU.
4. **Memory Profiler** để xác định instance/material/texture còn sống qua nhiều lần spawn/clear.
5. Đo ở **player build** trên thiết bị mục tiêu, nhất là mobile khi GPU/thermal hạn chế.
6. Thử trường hợp xấu: nhiều hiệu ứng cùng lúc, camera zoom sát, hiệu ứng chồng lên nhân vật và UI.

### 13.3. Bảng thử nghiệm không dùng số đo tưởng tượng

| Lượt | Cấu hình | CPU frame (ms) | GPU frame (ms) | Quan sát |
| --- | --- | --- | --- | --- |
| A | Không có effect | Đo | Đo | Baseline. |
| B | Chỉ Sparks billboard | Đo | Đo | Số hạt và diện tích phủ. |
| C | Sparks + Trail | Đo | Đo | Thêm trail geometry và alpha overdraw. |
| D | Sparks + Trail + Ring | Đo | Đo | Ring có che gameplay không? |
| E | Thêm MeshShards | Đo | Đo | Geometry/shader tăng bao nhiêu? |
| F | 10–20 effect đồng thời | Đo | Đo | Spike, memory và chất lượng khi chồng lấp. |

Nếu tăng số effect nhưng GPU frame time mới là nút cổ chai, giảm Update C# không chắc giúp nhiều. Ngược lại, nếu mỗi cú đánh Instantiate/Destroy hàng loạt khiến GC spike, tối ưu texture chưa xử lý nguồn lag chính.

## 14. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Particle là ô vuông có nền đen | Texture thiếu alpha, shader không dùng alpha hoặc blend là Opaque. | Kiểm tra PNG alpha, import và material Transparent/Additive. |
| Material màu hồng | Shader không phù hợp URP/HDRP hoặc compile lỗi. | Kiểm tra pipeline active, Shader/Graph và Console. |
| Flipbook chạy sai thứ tự | Tiles X/Y, Whole Sheet, Frame over Time hoặc atlas sắp xếp ô sai. | Xem atlas, đổi cấu hình 4 × 2 cho đúng. |
| Frame flipbook có viền màu từ ô bên cạnh | Filtering/mipmap bleeding trong atlas. | Thêm padding, chỉnh mipmaps/format và sampling. |
| Trail tạo đường dài khi spawn lại | Object bị teleport nhưng chưa Clear lịch sử. | Tắt Emitting → đặt vị trí → Clear → bật Emitting. |
| Không thấy trail | TrailTip không di chuyển, Emitting tắt, width/alpha quá thấp. | Dùng quỹ đạo rõ, kiểm tra width curve, material và camera. |
| Trail có quá nhiều đỉnh | Min Vertex Distance quá nhỏ với tốc độ chuyển động. | Tăng ngưỡng, kiểm tra góc cong không bị gãy. |
| Sparks không bắn khi bấm | ImpactSystems chưa kéo vào Inspector, Play On Awake/trạng thái Stop sai hoặc emission burst chưa đặt. | Kiểm tra array, Burst, Renderer và Console. |
| MeshShards chỉ hiện như billboard | ParticleSystemRenderer vẫn ở Render Mode Billboard. | Chọn Mesh mode, gán mesh/material. |
| ImpactRing trông như một tấm vuông | Texture thiếu alpha, material Opaque hoặc UV sai. | Kiểm tra Quad UV, texture ring và shader Alpha Blend. |
| Ring không fade dù scale tăng | Shader không nhận property `_BaseColor` hoặc renderer dùng material khác. | Kiểm tra shader property/reference, MaterialPropertyBlock. |
| Ring mất khi quay camera | Quad bị backface culling hoặc góc nhìn lệch mặt phẳng. | Xoay mặt về camera, dùng material two-sided nếu cần. |
| Hiệu ứng bị cắt giữa chừng | linger ngắn hơn particle lifetime/trail time. | Đồng bộ thời lượng emitter, ring, trail và cleanup. |
| Cú đánh làm tất cả khiên/vệt đổi màu | Thay shared material, dùng chung biến trạng thái trên nhiều instance. | Dùng per-instance owner/property override phù hợp. |
| FPS giảm khi nhiều hiệu ứng | Overdraw, mesh/trail vertices, spawning/GC hoặc bloom. | Profile CPU/GPU, giảm đúng thành phần đang tốn. |
| Test đẹp trong Editor nhưng lệch ở build | Khác URP quality, texture compression, shader variant hoặc GPU. | Build cho target, kiểm tra Frame Debugger/Profiler và quality. |

**Trình tự debug nhanh:** hiển thị **một Quad với material**, rồi **một ParticleSystem billboard**, sau đó **TrailRenderer**, cuối cùng ghép mesh và code. Khi mỗi lớp hoạt động riêng, việc xác định lỗi sẽ nhanh hơn nhiều so với điều chỉnh cả prefab cùng lúc.

## 15. Bài tập tự luyện

### Bài 1 — Chọn công cụ

Một hiệu ứng gồm (A) khói tròn luôn hướng camera, (B) vệt sau viên đạn, (C) mảnh đá xoay 3D, (D) vòng phép thuật mở rộng theo mặt phẳng. Bạn chọn Billboard ParticleSystem, TrailRenderer, Mesh Particle hoặc MeshRenderer cho từng phần thế nào?

### Bài 2 — Flipbook và alpha

Atlas có 5 cột × 3 hàng, mỗi frame 96 × 96 pixel. Tính kích thước atlas và số frame. Vì sao không thể làm nền trong suốt chỉ bằng cách tô nền màu đen?

### Bài 3 — Trail sau teleport

Một hiệu ứng dùng pool, lần đầu tại `(0,0,0)`, lần sau tại `(100,0,0)`. Khi phát lần hai, TrailRenderer vẽ đường dài nối hai chỗ. Hãy viết thứ tự các thao tác cần có trước khi bắt đầu phát lại.

### Bài 4 — Phân tích thời gian

Sweep dài 0,3 giây, các particle bắt đầu ở cuối sweep và có thể sống tối đa 0,7 giây; trail.time = 0,4 giây và ring fade = 0,5 giây. Nếu muốn không cắt đột ngột hiệu ứng, thời gian sớm nhất root có thể tắt (tính từ lúc bắt đầu) là bao nhiêu, giả sử không có vòng hạt khác?

### Bài 5 — Chọn phép tối ưu

Trên điện thoại, 10 vòng phép thuật Transparent phủ gần hết màn hình khiến GPU chậm, trong khi số polygon rất thấp. Nêu ít nhất ba thử nghiệm giúp xác định vấn đề thuộc **pixel overdraw**, **post-processing** hay **script/particle CPU**; chỉ số nào cần đo?

### Gợi ý tự đối chiếu

**Bài 1:** A dùng **Billboard ParticleSystem**; B dùng **TrailRenderer** nếu bám theo viên đạn; C dùng **Particle System Mesh render mode**; D dùng **MeshRenderer** với Quad/ring mesh có script scale/alpha. Một số bài toán có nhiều lời giải, nhưng chọn công cụ theo dữ liệu cần điều khiển.

**Bài 2:** atlas có `5 × 3 = 15` frame, kích thước `480 × 288` pixel. Nền màu đen với alpha = 1 vẫn bị vẽ; cần alpha trong file và shader hỗ trợ transparent/appropriate blending.

**Bài 3:** **Emitting = false → đổi root và TrailTip về điểm bắt đầu → Clear() → Emitting = true**. Cũng phải ngừng và clear hạt của lần phát cũ nếu dùng pool.

**Bài 4:** hạt sống tối đa tới `0,3 + 0,7 = 1,0 giây`. Trail hết khoảng `0,3 + 0,4 = 0,7 giây`; ring hết `0,3 + 0,5 = 0,8 giây`. Vì vậy root không nên tắt trước **1,0 giây** trong giả định này. Nếu đổi Max Lifetime, phải chỉnh linger.

**Bài 5:** so sánh bật/tắt ring/giảm diện tích phủ pixel để kiểm tra overdraw; bật/tắt bloom/post-processing để kiểm tra fullscreen pass; tắt C# điều khiển hoặc giảm số burst để so CPU. Đo **GPU/CPU frame time (ms)** trên player build, cùng camera và resolution; không kết luận chỉ từ số tam giác.

## 16. Checklist tích hợp vào GAME_UNITY

- [ ] Đã chọn billboard, mesh particle, trail và mesh tĩnh theo hình dạng thực sự cần.
- [ ] Texture có alpha/UV/import đúng; flipbook atlas không bị bleeding và dùng đúng Tiles X/Y.
- [ ] Material dùng shader tương thích pipeline (URP/HDRP/Built-in) đang active, blending đúng mục đích.
- [ ] Không nhầm Alpha Blend, Additive, Opaque và Alpha Clipping; đã thử trên nền sáng và tối.
- [ ] TrailRenderer có Time, Width, Color Gradient, Min Vertex Distance và texture mapping phù hợp.
- [ ] Khi pooling/teleport, đã tắt emitting, đặt vị trí, Clear trail/particles rồi phát lại đúng thứ tự.
- [ ] Particle System one-shot dùng Burst, lifetime hợp lý, Play On Awake tắt khi code sở hữu thời điểm phát.
- [ ] Impact ring có mesh, UV, vật liệu, hướng quay và property alpha tương thích.
- [ ] Mesh particle dùng đúng Mesh render mode, có giới hạn vertex/hạt và shadow theo nhu cầu.
- [ ] Gameplay quyết định hit; script VFX chỉ biểu diễn hình ảnh, không tự ghi Health/Score.
- [ ] Linger/cleanup đủ cho cả trail, burst và ring; nhiều effect đồng thời cần pool nhiều instance.
- [ ] Có quy tắc thời gian scaled/unscaled khi pause và scene transition.
- [ ] Đã đo GPU overdraw, CPU, draw calls, texture memory và thử trên thiết bị đích.
- [ ] Đã kiểm tra prefab/scene/material/script references sau khi build và chuyển quality.

**Kết luận:** hiệu ứng hình ảnh tốt là kết quả phối hợp đúng trách nhiệm: **texture** mang chi tiết, **material/shader** quyết định màu và blending, **trail** ghi dấu chuyển động, còn **mesh** tạo hình khối hoặc bề mặt có thể điều khiển. Khi kết nối các thành phần bằng một prefab và script có vòng đời rõ ràng, bạn vừa tạo được cảm giác tác động cho gameplay Unity, vừa tránh lỗi trail sau teleport, texture sai alpha, vật liệu không tương thích và chi phí GPU vượt ngân sách thiết bị.
