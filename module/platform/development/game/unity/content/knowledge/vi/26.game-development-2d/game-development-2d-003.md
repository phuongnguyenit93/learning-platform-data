# Sử dụng sprite atlas và quản lý pixel density

Trong một trò chơi Unity 2D, hàng trăm nhân vật, vật phẩm, ô đất và icon có thể dùng nhiều texture nhỏ. Nếu mỗi sprite nằm trong một texture riêng, việc thay đổi texture liên tục có thể cản trở batching và làm khâu quản lý tài nguyên phức tạp. **Sprite Atlas** giúp gom những sprite phù hợp vào một hoặc một số texture lớn để thuận lợi cho render, đóng gói và phân phối. Tuy nhiên, atlas **không tự sửa lỗi kích thước nhân vật, pixel art bị nhòe hoặc camera rung theo pixel**. Các vấn đề đó thuộc về **Pixels Per Unit (PPU)**, độ phân giải, sampling và camera.

Bài thuộc chương **Phát triển 2D** của module **GAME_UNITY**. Nội dung đi từ import sprite, xây prefab và scene 2D, tổ chức atlas, đến thiết lập camera orthographic và đo trên bản Player của thiết bị đích. Mục tiêu là tạo hình ảnh **đúng tỷ lệ, rõ nét và tiết kiệm tài nguyên** thay vì chỉ giảm số file texture.

Sau bài học, bạn có thể:

- Phân biệt **texture nguồn**, **sprite**, **Sprite Atlas**, **kích thước world units** và **pixel trên màn hình**.
- Tính kích thước sprite theo PPU; chọn quy ước tỷ lệ chung cho tilemap, nhân vật và vật thể.
- Tạo atlas, kiểm soát padding/packing, kết nối sprite reference và tránh atlas dùng chung quá lớn.
- Cấu hình **Pixel Perfect Camera** hoặc camera orthographic cho pixel art với tỷ lệ phóng đại có chủ đích.
- Nhận biết lỗi texture bleeding, sprite bị mờ, mép rung, UI sai tỷ lệ và batching kém.
- Viết công cụ Editor kiểm tra PPU, viết script runtime báo cáo mật độ pixel và thiết kế một phép đo atlas A/B.

## 1. Atlas và pixel density giải quyết hai bài toán khác nhau

**Sprite** là một vùng hình ảnh 2D có thể được Unity hiển thị qua `SpriteRenderer`, Tilemap, UI Image hoặc một hệ thống khác. **Sprite Atlas** đóng gói nhiều sprite vào các trang texture (*atlas pages*) theo thiết lập. **PPU** là số pixel nguồn tương ứng một đơn vị tọa độ Unity trong cấu hình sprite.

```text
File nguồn: Characters.png, Tiles.png, Items.png
            |
            v
Texture Importer: Sprite, PPU, slicing, filter, compression
            |
            +-- Sprite asset references trong Scene/Prefab/Tilemap/UI
            |
            +-- Sprite Atlas: pack nhiều sprite vào texture page
                                    |
                                    v
                    Renderer + Camera + màn hình/thiết bị
                                    |
                                    v
                       Pixel hiển thị cuối cùng
```

| Câu hỏi | Phần quyết định chính | Điều nó không tự bảo đảm |
| --- | --- | --- |
| Nhiều sprite có thể dùng chung texture khi render không? | Atlas packing, material/shader, render state. | Mọi SpriteRenderer sẽ gộp thành một draw call. |
| Một sprite 32 px rộng chiếm mấy đơn vị Unity? | `Pixels Per Unit` và Transform scale. | Chiếm chính xác 32 pixel màn hình. |
| Pixel art có vuông vắn và không rung không? | Camera, integer scaling, sampling, pixel alignment. | Chỉ cần tạo Sprite Atlas là đủ. |
| Kích thước download và RAM có giảm không? | Packing, compression, atlas pages, loading strategy. | Atlas luôn tiết kiệm hơn mọi texture rời. |
| HUD có đúng tỷ lệ trên mọi máy không? | Canvas Scaler, reference resolution, anchors, sprite settings. | Dùng chung một PPU với sprite thế giới. |

**Kết luận đầu tiên:** atlas chủ yếu giải quyết **tổ chức texture và render**, còn PPU giải quyết **quy đổi kích thước từ pixel nguồn sang thế giới Unity**. Chúng tương tác nhau ở chất lượng sampling và import nhưng là hai phép điều chỉnh khác biệt.

## 2. Pixels Per Unit: từ pixel nguồn sang world units

Trong Texture Importer, thuộc tính **Pixels Per Unit** (*PPU*) mô tả mật độ pixel nguồn. Nếu một sprite rộng `W` pixel, không bị scale Transform, chiều rộng lý thuyết trong thế giới Unity là:

\[
\text{width}_{\text{world}}=\frac{W_{\text{source pixels}}}{\text{PPU}}.
\]

Khi Transform có scale trên trục tương ứng, nhân thêm hệ số scale; nếu có rotation/perspective, diện tích nhìn thấy trên màn hình cần xét thêm phép chiếu.

Ví dụ minh họa:

| Sprite nguồn | PPU | Transform scale | Kích thước gốc trong world | Kích thước sau scale |
| --- | ---: | ---: | --- | --- |
| Nhân vật 32 × 48 px | 16 | (1, 1, 1) | 2 × 3 units | 2 × 3 units |
| Ô đất 16 × 16 px | 16 | (1, 1, 1) | 1 × 1 unit | 1 × 1 unit |
| Thanh gỗ 64 × 16 px | 16 | (1, 1, 1) | 4 × 1 units | 4 × 1 units |
| Nhân vật 32 × 48 px | 32 | (1, 1, 1) | 1 × 1,5 units | 1 × 1,5 units |
| Nhân vật 32 × 48 px | 16 | (0,5, 0,5, 1) | 2 × 3 units | 1 × 1,5 units |

Hai cách cuối đều làm sprite nhỏ hơn nhưng **khác nguyên nhân**. Đổi PPU ở Importer ảnh hưởng mọi nơi dùng sprite đó và ý nghĩa world-unit của texture; đổi Transform scale chỉ thay instance/prefab tương ứng. Không nên tùy tiện trộn PPU khác nhau giữa tile và nhân vật chỉ để sửa cảm giác cao thấp trong một scene.

### Chọn một quy ước tỷ lệ

Với một game pixel art dùng tile nguồn **16 × 16 px**, cách bắt đầu đơn giản là:

1. Chọn **PPU = 16** cho tile và sprite nhân vật được vẽ cùng tỷ lệ mỹ thuật.
2. Quy ước **1 ô tile = 1 Unity unit** theo cả X và Y.
3. Đặt Tilemap Grid Cell Size, SpriteRenderer, Rigidbody2D và Collider2D theo world units tương ứng.
4. Để các GameObject gốc có Transform scale (1,1,1) nếu có thể; muốn sinh vật lớn gấp đôi thì thiết kế sprite/prefab theo quy ước rõ ràng.
5. Kiểm tra pivot sprite (Center, Bottom hoặc điểm tùy chỉnh) để chân nhân vật, animation và collider bám đúng điểm.

**PPU không phải DPI/PPI của màn hình.** Một sprite 16 PPU không nhất thiết rộng 16 pixel màn hình; kích thước hiển thị phụ thuộc **camera orthographic, độ phân giải và viewport**.

## 3. Pixel density trên màn hình phụ thuộc camera

Với camera **orthographic** nhìn trực diện cảnh 2D, `Camera.orthographicSize` là **nửa chiều cao vùng thế giới nhìn thấy**. Nếu chiều cao viewport hiện tại là `H` pixel màn hình:

\[
\text{screen pixels per world unit}=\frac{H}{2S}
\]

trong đó `S = Camera.orthographicSize`. Một sprite có PPU là `P` và Transform scale = 1 khi không bị thêm bước render scale có mật độ xấp xỉ:

\[
\text{screen pixels per source pixel}=\frac{H}{2SP}.
\]

Đây là công thức hình học **đơn giản cho camera orthographic không bị nghiêng và SpriteRenderer cùng mặt phẳng camera**. Pixel Perfect Camera, Render Texture, dynamic resolution, letterboxing/crop, sprite transform scale và Canvas có thể thêm bước thay đổi kích thước. Khi đó cần kiểm tra viewport/output thực tế.

### Ví dụ 16 PPU, reference 320 × 180

Một game pixel art muốn thấy **180 pixel nguồn theo chiều cao** tại tỷ lệ 1:1 trong reference layout:

\[
S=\frac{180}{2\times16}=5{,}625.
\]

Chọn `Camera.orthographicSize = 5.625`. Nếu camera hiển thị trên khung hình 16:9:

| Độ phân giải viewport | Pixel theo chiều cao | Tỷ lệ pixel màn hình / pixel nguồn |
| --- | ---: | ---: |
| 320 × 180 | 180 | 1 |
| 640 × 360 | 360 | 2 |
| 1280 × 720 | 720 | 4 |
| 1920 × 1080 | 1080 | 6 |
| 1366 × 768 | 768 | khoảng 4,267 |

Ở 1280 × 720, sprite 16 × 16 px theo thiết lập trên sẽ hiển thị xấp xỉ **64 × 64 pixel màn hình** khi scale = 1, không phải 16 × 16. Ở 1366 × 768, hệ số không nguyên có thể khiến cột/hàng pixel nguồn được phân bố không đều nếu phóng đại trực tiếp; Pixel Perfect Camera thường giúp chọn **integer zoom/crop/upscale** theo cấu hình.

Một màn hình cao hơn không mặc định cho phép thấy nhiều world units hơn khi `orthographicSize` giữ nguyên; nó có thể đơn giản hiển thị cùng chiều cao thế giới với nhiều pixel hơn. Tỷ lệ khung hình khác nhau làm **chiều ngang nhìn thấy** thay đổi nếu không có chính sách crop.

## 4. Import Sprite đúng từ đầu

Chọn texture trong Project và cấu hình **Texture Import Settings**:

| Thiết lập | Khi dùng | Điều cần kiểm tra |
| --- | --- | --- |
| **Texture Type = Sprite (2D and UI)** | Tạo sprite cho nhân vật, Tilemap, UI. | Không dùng Default Texture khi cần chỉnh sprite/pivot. |
| **Sprite Mode = Single/Multiple** | Single cho một hình; Multiple cho spritesheet. | Với Multiple, chia sprite trong Sprite Editor. |
| **Pixels Per Unit** | Quy đổi pixel nguồn sang world units. | Đồng bộ với quy ước tile/nhân vật. |
| **Mesh Type** | Full Rect hoặc Tight tùy hình. | UI/9-slice/tile và phần trong suốt có thể cần Rect ổn định. |
| **Pivot** | Center, Bottom hoặc Custom. | Animation frames phải giữ vị trí chân/điểm neo thống nhất. |
| **Filter Mode** | Point cho pixel art sắc; Bilinear/Trilinear cho art mềm phù hợp. | Point không sửa được mọi lỗi rung camera. |
| **Generate Mip Maps** | Hữu ích khi sprite co nhỏ mạnh trong không gian 3D/zoom. | Với pixel art 2D cố định, có thể tắt để giữ nét; kiểm tra shimmering khi zoom. |
| **Compression / Max Size** | Chọn theo thiết bị và yêu cầu chất lượng. | Compression có thể làm mép pixel art hoặc alpha bị nhiễu. |
| **sRGB / Alpha Is Transparency** | Bảo toàn ý nghĩa màu và biên alpha. | Kiểm tra màu trong render pipeline và phần viền trong suốt. |

### Spritesheet và slicing

Với sheet 256 × 256 chứa ô 16 × 16 px:

1. Chọn `Sprite Mode = Multiple`.
2. Mở **Sprite Editor** (cần các package/editor tools liên quan theo phiên bản Unity).
3. Dùng Grid By Cell Size **16 × 16**, kiểm tra offset/padding nguồn.
4. Đặt pivot phù hợp: tile thường Center; nhân vật có thể dùng vị trí đáy đồng nhất theo frame.
5. Apply thay đổi và xem animation/Tilemap không bị lệch khung.

Nếu nguồn có **khoảng trống giữa các ô**, đừng slice bằng kích thước ô mà bỏ qua spacing; sai rect làm sprite chứa pixel của ô kế bên. Pivot sai giữa các frame gây cảm giác nhân vật “nhảy vị trí” dù Transform đứng yên.

## 5. Sprite Atlas: tạo, gán và kiểm tra packing

Quy trình thực hành cho Unity 2D có hỗ trợ **Sprite Atlas**:

1. Vào Project, dùng menu **Create → 2D → Sprite Atlas** hoặc vị trí tạo asset tương ứng ở phiên bản Unity đang dùng; đặt tên `GameplaySprites.spriteatlas`. Một số phiên bản/project dùng **Sprite Atlas V2** với quy trình import/packing khác đời cũ.
2. Chọn asset Atlas, thêm **sprite, texture hoặc folder chứa sprite** vào danh sách **Objects for Packing** (*Packables*).
3. Cấu hình **Packing Settings**: padding, rotation, tight packing theo đặc điểm sprite. Với pixel art/tilemap hoặc sprite cần rect ổn định, thường ưu tiên layout dễ dự đoán, kiểm tra **tight/rotation** trên các loại sprite thực tế.
4. Cấu hình **Texture Settings** và **Platform-specific overrides** của atlas theo thiết bị đích: kích thước tối đa, compression, filter và mipmap phù hợp.
5. Bật cơ chế **Include in Build** khi atlas phải được đóng theo luồng build thông thường; nếu atlas được phát hành/tải riêng, cấu hình runtime loading đúng thay vì chỉ bỏ tick tùy ý.
6. Dùng **Pack Preview/Preview** hoặc thao tác pack tương ứng để xem trang texture, kích thước thực, số trang và tình trạng padding; lặp lại theo từng platform.
7. Giữ nguyên các **Sprite references** đã gán trong SpriteRenderer, Tilemap và UI Image. Atlas tổ chức dữ liệu render; không cần gán một Atlas thay cho từng Sprite component.

**Đừng bỏ qua quá trình packing thật:** cùng một atlas asset có thể ra kích thước/nén khác nhau trên Android và PC. Atlas lớn vượt `Max Texture Size` hoặc điều kiện packing có thể cần nhiều **atlas pages**; không được mặc định mọi sprite trong một asset atlas cuối cùng đều nằm trên đúng một texture.

### Có cần tạo một atlas cho toàn game?

Không. Một atlas chứa toàn bộ nhân vật, vật phẩm, HUD, màn chơi và cutscene có thể làm:

- Tăng kích thước texture cần load khi chỉ mở menu.
- Làm cập nhật remote content kém linh hoạt.
- Khiến nhiều atlas pages được đưa vào bộ nhớ dù chỉ dùng ít sprite.
- Tạo các nhóm sử dụng không đồng nhất, khó chia bundle và đo hiệu quả.

Thường nên nhóm theo **tập sprite thường xuất hiện hoặc tải cùng nhau**: `GameplayCommon`, `Dungeon01`, `UIInventory`, `BossPhase1`… nhưng chỉ tách thật sự khi có bằng chứng về workload, kích thước texture và lifecycle. Một sprite xuất hiện trên nhiều scene có thể là tài nguyên dùng chung cần chiến lược đóng gói riêng.

### Atlas master và variant

Một số phiên bản Unity hỗ trợ **Master Sprite Atlas** và **Variant** với scale khác nhau, hữu ích để đưa ra mức texture chất lượng khác theo thiết bị. Atlas variant là một chiến lược phân phối/nén/độ phân giải, **không phải cách thay đổi PPU gốc tùy tiện**. Nếu variant giảm độ phân giải, cần kiểm tra hình ảnh, đường viền, UI và khả năng đọc sprite trên thiết bị thật.

## 6. Padding, extrusion và lỗi texture bleeding

**Texture bleeding** xảy ra khi lấy mẫu gần mép một sprite và vô tình đọc màu của sprite nằm cạnh trong atlas. Nó dễ thấy trên tilemap khi camera di chuyển, khi dùng bilinear sampling, mipmaps hoặc khi texture được nén.

```text
Trang atlas (minh họa):

[ Sprite A ][padding][ Sprite B ]
        ^ biên alpha / sample UV

Nếu sampling vượt sang vùng hàng xóm,
cạnh Sprite A có thể xuất hiện màu của Sprite B.
```

Các biện pháp cần thử theo thứ tự:

1. **Kiểm tra Sprite Editor rect/slicing**: không vô tình lấy cả pixel từ sprite bên cạnh ngay trong source.
2. **Tăng padding/extrusion của atlas** khi cần để các mip/filter samples gần biên có vùng đệm đúng màu.
3. **Chọn Filter Mode phù hợp**: Point cho pixel art sắc; Bilinear cho art mượt nhưng cần padding chuẩn. Point không chữa thiếu padding ở mọi tình huống zoom/texture.
4. **Kiểm tra mipmaps**: mips có thể trộn màu của vùng lân cận nếu cách pack không đủ tách biệt; với pixel art cố định không cần downsample, tắt mips có thể hữu ích.
5. **Kiểm tra compression** trên từng platform; block compression có thể tạo viền alpha/màu khác bản nguồn.
6. **Thử đúng render camera** và các mức zoom thực tế. Không chỉ xem atlas preview ở tỷ lệ 100%.

**Extrusion** là kéo dài màu/biên sprite ra vùng đệm để sampling ít lấy phải màu không liên quan. **Padding** là khoảng cách giữa sprite trong atlas. Cần phân biệt tùy chọn import Sprite Editor với packing settings của Sprite Atlas; cùng tăng một con số ở sai nơi có thể không giải quyết được lỗi.

Nếu game dùng tilemap vuông khít, các “đường kẻ” cũng có thể xuất phát từ **camera subpixel movement**, tile positioning hoặc sprite import, không chỉ atlas bleeding. Dùng phép thử tắt camera movement, tắt filtering hoặc tách một tile riêng để khoanh vùng.

## 7. Pixel Perfect Camera: nét và tỷ lệ phóng nguyên

Với **pixel art**, pixel perfect thường hướng tới việc hiển thị mỗi pixel nguồn thành **một khối pixel màn hình nguyên vẹn**, tránh tỷ lệ 3,7× khiến cạnh pixel không đều. Unity có **2D Pixel Perfect** package/component **Pixel Perfect Camera** cho nhiều phiên bản/workflow 2D; tên cài đặt có thể thay đổi theo phiên bản và render pipeline.

Các khái niệm thường gặp:

| Thiết lập | Ý nghĩa | Quy tắc thực hành |
| --- | --- | --- |
| **Assets Pixels Per Unit** | PPU chuẩn mà camera dùng để tính pixel grid. | Đồng bộ với sprite pixel art chủ đạo, ví dụ 16. |
| **Reference Resolution X/Y** | Độ phân giải logic tham chiếu, ví dụ 320 × 180. | Chọn theo góc nhìn gameplay và tỷ lệ khung hình. |
| **Pixel Snapping / Grid Snapping** | Giảm chuyển động dưới pixel theo quy tắc component/renderer. | Kiểm tra cách theo camera, Transform và interpolation. |
| **Upscale Render Texture** | Có thể render ở độ phân giải pixel-art rồi upscale theo cơ chế component. | Tốn render target, và cần kiểm tra UI/camera stack. |
| **Crop Frame / Stretch Fill** | Xử lý màn hình không cùng aspect ratio/reference. | Quyết định có thanh đen, crop vùng nhìn hay stretch. |

**Lựa chọn màn hình không phải phép toán thuần túy.** 320 × 180 và 1920 × 1080 cùng 16:9, có thể phóng nguyên **6×**. Nhưng ở 1366 × 768, hệ số theo chiều cao khoảng **4,267×**; một cấu hình giữ pixel sắc có thể chọn zoom nguyên **4×**, dùng vùng dư/crop theo quy tắc của camera hoặc một Render Texture phù hợp. Điều này đánh đổi giữa **giữ hình không méo**, **diện tích khung hình** và **mức sử dụng màn hình**.

### Camera follow và rung subpixel

Ngay cả khi PPU đúng và atlas được pack chuẩn, camera đi theo nhân vật với tọa độ X = 1,03125, rồi X = 1,046875 có thể khiến pixel art nhảy giữa các ô màn hình khi không căn đúng pixel grid. Cần xác định một **nguồn cập nhật camera**, thời điểm cập nhật theo motor (Update/FixedUpdate/LateUpdate) và cách Pixel Perfect Camera snap hoặc interpolate.

- **Pixel art cứng nét:** chấp nhận camera/visual snapping theo pixel grid để tránh hình rung.
- **Gameplay platformer cần camera mượt:** cân nhắc camera smooth ở logic và pixel-perfect rendering layer theo cách hỗ trợ trong version; phải thử để cân bằng độ mượt và độ sắc.
- **Rigidbody2D:** interpolation làm mượt vị trí vật lý giữa các fixed steps nhưng không tự đảm bảo integer pixel alignment. Pixel Perfect Camera và interpolation cần được kiểm thử cùng nhau, không coi chúng là tính năng thay thế nhau.

## 8. UI và Canvas Scaler không đồng nhất với PPU của thế giới

Một thanh máu trên **Canvas** sử dụng hệ tọa độ UI, anchors, RectTransform, Canvas Scaler và có thể bị tác động bởi **Reference Pixels Per Unit** của Canvas. Điều đó **khác** với SpriteRenderer trong không gian 2D.

| Thành phần | Yếu tố kích thước chính | Điều thường cần làm |
| --- | --- | --- |
| **SpriteRenderer** | Sprite PPU × Transform scale × camera projection. | Giữ quy ước world units/pixel grid. |
| **Tilemap** | Grid Cell Size, Tile sprite PPU/pivot, tile transform. | Đảm bảo tile 16 px đúng 1 unit khi PPU = 16. |
| **UI Image** | RectTransform, sprite pixels/PPU, Canvas Scaler và layout. | Thiết kế HUD ở reference resolution, anchors đúng. |
| **Screen Space Canvas** | Pixel/kích thước hiển thị và Canvas Scaler. | Chọn Scale With Screen Size hoặc chính sách phù hợp. |
| **World Space Canvas** | World-space scale của Canvas và camera. | Căn kích thước world/PPU riêng; không mặc định giống HUD. |

Ví dụ game 320 × 180 logic có HUD góc trái. Với **Canvas Scaler → Scale With Screen Size**, đặt **Reference Resolution = 320 × 180** nếu workflow UI phù hợp, sau đó kiểm tra trên 1280 × 720 và màn hình dọc/hẹp. Tỷ lệ Canvas có thể khác hệ số zoom của thế giới khi aspect ratio khác nhau; không nên “sửa” HUD bằng cách đổi mọi sprite import sang 320 PPU.

**UI pixel-art icon:** dùng texture/filter và slicing phù hợp; nếu cần ảnh không bị kéo méo, kiểm tra Image Type (`Simple`, `Sliced`, `Tiled`) và tính năng **Set Native Size**. Với 9-slice, border pixel phải đúng và atlas packing/mesh settings cần tương thích. Pixel Perfect Camera không tự bảo đảm mọi text, font, UI Image trong Canvas đều pixel perfect.

## 9. Batching, texture memory và giới hạn lợi ích của atlas

Atlas có thể giúp những sprite dùng **cùng texture và render state** được sắp xếp render hiệu quả hơn, nhưng kết quả phụ thuộc:

- **Material và shader**: khác material, blend state hoặc shader feature có thể ngăn batching theo điều kiện của renderer.
- **Sorting Layer/Order, camera, mask và render queue**: thứ tự vẽ phục vụ hình ảnh có thể tạo các ranh giới batch.
- **SpriteRenderer so với UI Canvas**: hệ thống batching của thế giới và UI không giống hệt nhau.
- **TilemapRenderer**: cách tổ chức tile, chunk/mode và material ảnh hưởng draw calls.
- **Atlas pages**: sprite cùng một atlas asset nhưng nằm ở hai page khác nhau có thể không dùng cùng một texture draw.
- **SRP Batcher/renderer backend**: giảm overhead CPU draw không đồng nghĩa fragment shading giảm.

**Ví dụ:** 30 SpriteRenderer dùng chung một sprite rời `Enemy.png` đã có thể dùng chung texture; đưa riêng sprite đó vào atlas không đảm bảo giảm 30 draw xuống 1 draw. Trái lại, 30 sprite khác nhau từ 30 texture nhỏ nhưng dùng cùng shader/material và sorting phù hợp có thể hưởng lợi rõ hơn từ atlas.

### Atlas cũng có giá bộ nhớ

Một texture RGBA32 chưa nén 1024 × 1024 có dung lượng mức cơ bản xấp xỉ:

\[
1024\times1024\times4=4\,194\,304\text{ bytes}\approx4\text{ MiB}.
\]

Đây là **ước tính dữ liệu pixel mức base**, chưa tính mipmaps, compression, copies, GPU alignment hoặc metadata. Atlas có thể chứa padding/khoảng trống; nếu chỉ dùng một sprite rất nhỏ nhưng cả atlas page bị load, chi phí bộ nhớ có thể lớn hơn cách phân nhóm thông minh.

Atlas **không tự giảm tổng số texel hữu ích**: nó có thể tăng hiệu quả batch/cache và giảm overhead texture binds, nhưng padding và page allocation có thể làm kích thước dữ liệu tăng. Vì vậy cần đo **GPU/CPU rendering**, **texture memory** và **build/download size** riêng.

## 10. Build, Addressables và vòng đời atlas

Sprite reference thường được giữ trong scene/prefab/Tilemap/UI. Khi Sprite Atlas được cấu hình đóng gói bình thường, Unity quản lý cách sprite sử dụng atlas khi runtime theo build pipeline. Nhưng nếu bạn:

- Tắt **Include in Build** để tải atlas riêng,
- Dùng **Addressables/AssetBundles** chứa sprite, prefab và atlas ở các nhóm khác nhau,
- Tách nội dung **local/remote** hoặc cập nhật qua catalog,

thì cần kiểm tra việc **atlas có sẵn đúng lúc renderer cần sprite**, dependency được build/lấy về và các handle được giữ trong suốt thời gian đối tượng sử dụng dữ liệu.

Một số workflow Unity có callback như `SpriteAtlasManager.atlasRequested` để cung cấp atlas khi nó được yêu cầu ở runtime. Đây là cơ chế nâng cao cho trường hợp atlas không được bind sẵn trong Player; **không cần tự cài callback** cho một dự án đơn giản dùng Include in Build chuẩn. Nếu dùng, cần xây cơ chế lookup/tải theo tag đáng tin, xử lý missing atlas, timeout, và quản lý vòng đời asset/handle tương ứng.

### Tránh trùng atlas trong bundles

Nếu cùng sprite texture/atlas là dependency của nhiều nhóm AssetBundle mà packing không được tổ chức phù hợp, nội dung có thể bị **đưa trùng ở cấp bundle**, làm tăng download/cache. Đừng suy luận từ số `.png` trong thư mục source; hãy dùng **Addressables Analyze / Build Layout** (khi package cung cấp) và kiểm tra dữ liệu build thực tế.

Một kế hoạch thực dụng:

1. Chọn nhóm sprite nào **xuất hiện/tải cùng nhau**.
2. Xác định atlas nào **luôn đi cùng Player** và atlas nào thuộc scene/remote content.
3. Build atlas/bundles đúng **target platform**; kiểm tra kích thước trang, định dạng compression, dependency và shader.
4. Khi đổi scene hoặc release Addressables asset, xác nhận không có UI/Renderer còn sử dụng dependency bị release quá sớm.
5. Xem **Profiler/Memory Profiler** để biết atlas pages nào thực sự đang sống trong bộ nhớ.

**Tránh dọn quá tay:** xóa texture hoặc `.meta` vì “đã có atlas” có thể làm Sprite reference trong prefab hỏng. Atlas được tạo từ sprite nguồn; việc pack không biến file nguồn trở thành thứ có thể xóa tùy tiện.

## 11. Ví dụ C# trong Editor: báo cáo PPU không đồng nhất

Khi có hàng trăm sprite, một texture import `PPU = 100` giữa nhóm pixel art `PPU = 16` có thể làm một prefab nhỏ bất thường. Dùng công cụ Editor **chỉ đọc** để ưu tiên kiểm tra trước khi thay đổi hàng loạt.

Tạo file **`SpritePpuAuditEditor.cs`** trong thư mục **`Assets/Editor/`** của dự án thực hành:

```csharp
using UnityEditor;
using UnityEngine;

public static class SpritePpuAuditEditor
{
    // Đổi thành thư mục chứa sprite trong dự án thực hành.
    private const string SpriteFolder = "Assets/Art/2D";
    private const float ExpectedPpu = 16f;

    [MenuItem("Tools/2D/Audit Sprite PPU")]
    private static void Run()
    {
        if (!AssetDatabase.IsValidFolder(SpriteFolder))
        {
            Debug.LogWarning(
                "[PPU_AUDIT] Chưa có folder " + SpriteFolder);
            return;
        }

        string[] guids = AssetDatabase.FindAssets(
            "t:Texture2D", new[] { SpriteFolder });

        int inspected = 0;
        int mismatches = 0;

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            TextureImporter importer =
                AssetImporter.GetAtPath(path) as TextureImporter;

            if (importer == null ||
                importer.textureType != TextureImporterType.Sprite)
                continue;

            inspected++;
            if (Mathf.Abs(importer.spritePixelsPerUnit - ExpectedPpu)
                <= 0.001f)
                continue;

            mismatches++;
            Debug.LogWarning(
                $"[PPU_MISMATCH] {path}: " +
                $"PPU={importer.spritePixelsPerUnit}, " +
                $"expected={ExpectedPpu}");
        }

        Debug.Log(
            $"[PPU_AUDIT] checked={inspected} " +
            $"mismatched={mismatches}");
    }
}
```

**Chạy thử:**

1. Tạo `Assets/Art/2D` và đặt một số texture Sprite vào đó.
2. Chọn hầu hết texture `PPU = 16`, đặt riêng một texture thử thành `PPU = 100`.
3. Mở **Tools → 2D → Audit Sprite PPU** và xem Console.
4. Xác nhận script **chỉ báo** các asset lệch quy ước, **không tự sửa import settings**.

PPU khác 16 không nhất thiết là lỗi: UI riêng, background parallax hoặc icon từ một pipeline mỹ thuật khác có thể có quy ước khác. Công cụ này phải được **giới hạn theo thư mục/nhóm art**; không dùng một PPU duy nhất để áp đặt lên toàn dự án.

## 12. Ví dụ C# runtime: kiểm tra pixel density của camera

Khi sprite nhìn quá lớn, quá nhỏ hoặc bị scaling không nguyên, có thể log quan hệ giữa `Camera.orthographicSize`, chiều cao viewport, PPU và Transform scale. Mã sau hỗ trợ **chẩn đoán camera orthographic thông thường**, không tự thay thế Pixel Perfect Camera.

Tạo file **`SpritePixelDensityProbe.cs`** trên GameObject chứa Camera:

```csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class SpritePixelDensityProbe : MonoBehaviour
{
    [SerializeField, Min(1)] private int referenceVerticalPixels = 180;
    [SerializeField, Min(1)] private int referencePpu = 16;
    [SerializeField] private SpriteRenderer[] samples;

    private Camera targetCamera;

    private void Awake()
    {
        targetCamera = GetComponent<Camera>();
    }

    [ContextMenu("Report Pixel Density")]
    public void Report()
    {
        if (targetCamera == null)
            targetCamera = GetComponent<Camera>();

        if (targetCamera == null || !targetCamera.orthographic ||
            targetCamera.orthographicSize <= 0f)
        {
            Debug.LogWarning(
                "[PIXEL_DENSITY] Cần Camera orthographic.", this);
            return;
        }

        float verticalPixels = targetCamera.pixelHeight;
        float screenPixelsPerWorldUnit =
            verticalPixels / (2f * targetCamera.orthographicSize);
        float referenceScale =
            screenPixelsPerWorldUnit / referencePpu;
        float idealOrthoSize =
            referenceVerticalPixels / (2f * referencePpu);

        Debug.Log(
            $"[PIXEL_DENSITY] viewportHeight={verticalPixels}, " +
            $"cameraSize={targetCamera.orthographicSize:F3}, " +
            $"idealSize={idealOrthoSize:F3}, " +
            $"scaleForReferencePpu={referenceScale:F3}x", this);

        if (Mathf.Abs(referenceScale - Mathf.Round(referenceScale))
            > 0.02f)
        {
            Debug.LogWarning(
                "[PIXEL_DENSITY] Tỷ lệ zoom không nguyên; " +
                "kiểm tra Pixel Perfect Camera/cropping.", this);
        }

        if (samples == null)
            return;

        foreach (SpriteRenderer item in samples)
        {
            if (item == null || item.sprite == null)
                continue;

            Sprite sprite = item.sprite;
            Vector3 scale = item.transform.lossyScale;

            float screenPxPerSourcePxX =
                screenPixelsPerWorldUnit * Mathf.Abs(scale.x)
                / sprite.pixelsPerUnit;
            float widthWorld =
                sprite.rect.width * Mathf.Abs(scale.x)
                / sprite.pixelsPerUnit;

            Debug.Log(
                $"[SPRITE_PPU] object={item.name}, " +
                $"PPU={sprite.pixelsPerUnit}, " +
                $"widthWorld~={widthWorld:F3}, " +
                $"screenPx/sourcePxX~={screenPxPerSourcePxX:F3}",
                item);
        }
    }
}
```

**Cách kiểm tra:** cấu hình camera orthographic `size = 5.625`, tham chiếu `180 px/16 PPU`; gán một SpriteRenderer 32 × 32 px, scale (1,1,1) vào `samples`. Ở viewport cao 720 px, kết quả dự kiến khoảng **4 px màn hình cho 1 pixel nguồn**, chiều rộng sprite khoảng **2 world units**. Chạy **Report Pixel Density** ở Play Mode và kiểm tra số thật.

**Giới hạn của công thức trong script:** kết quả mang tính **xấp xỉ hình học** khi sprite trực diện camera, scale theo trục không bị shear và không có render-to-texture/upscale đặc biệt. Với Pixel Perfect Camera dùng internal Render Texture, camera stack, screen-space Canvas, world camera bị quay hoặc dynamic resolution, kết quả trên màn hình có thể khác log này. Khi đó hãy dùng ảnh capture và thông số chính thức của camera/pipeline để xác định pixel density thật.

## 13. Phép thử Atlas A/B và ngân sách tài nguyên

Một phép đo tốt phải trả lời **atlas có giúp workload này hay không**. Không chỉ so số file trong Project.

### Chuẩn bị

1. Tạo scene `SpriteAtlasLab` với **60 SpriteRenderer** dùng 12 sprite art khác nhau, cùng shader/material tương thích và vị trí không che kín nhau. Chọn camera orthographic cố định.
2. Chuẩn bị cấu hình **A — texture nguồn riêng lẻ** và **B — 12 sprite được pack trong một atlas hợp lệ**. Giữ nguyên sprite rect, pivot, PPU, Transform, sorting và visual quality.
3. Đảm bảo B thật sự dùng atlas đã **pack trong build**, kiểm tra atlas preview/page và không vô tình dùng editor source textures ở Play Mode.
4. Đo cùng thiết bị, độ phân giải, render pipeline, quality và camera; thử **A → B → A** nếu workflow cho phép chuyển cấu hình build đáng tin.

### Các chỉ số nên ghi

| Chỉ số | Cấu hình A | Cấu hình B | Cách xác minh |
| --- | --- | --- | --- |
| Batches/draw calls | Tự đo | Tự đo | Profiler/Frame Debugger trên Player. |
| SetPass/material changes | Tự đo | Tự đo | Profiler/Frame Debugger, kiểm tra shader. |
| CPU render time | Tự đo | Tự đo | Profiler. |
| GPU frame time | Tự đo | Tự đo | GPU Profiler hoặc GPU capture nếu hỗ trợ. |
| Texture memory | Tự đo | Tự đo | Memory Profiler; có xét mip/compression. |
| Build/bundle size | Tự đo | Tự đo | Build Report/Addressables Build Layout. |
| Pixel-art sharpness | Tự chụp | Tự chụp | Cùng camera/zoom và Player đích. |

Không hứa **B luôn có ít draw calls hơn**: nếu A đã dùng chung texture hoặc sorting/material chia batch, lợi ích nhỏ; nếu atlas lớn chứa tài nguyên không sử dụng, bộ nhớ có thể tăng. Nếu A/B dùng compression khác nhau, phải ghi nhận vì đó không còn là phép thử chỉ riêng packing.

### Phép thử PPU và camera độc lập

Trên **cùng scene**, giữ sprite 16 PPU và `orthographicSize = 5.625`:

- Ở 1280 × 720 (16:9), hệ số pixel lý thuyết là **4×**.
- Ở 1920 × 1080 (16:9), hệ số pixel lý thuyết là **6×**.
- Ở viewport cao 768 px, hệ số lý thuyết là **768/180 ≈ 4,267×**; thử Pixel Perfect Camera và ghi phương án integer zoom/crop/letterbox được chọn.

Đây là **ba ca riêng biệt**, không cộng số pixel/FPS giữa các ca. Ghi ảnh cùng một ô tile và biên nhân vật, kiểm tra mép pixel rõ, camera di chuyển không rung quá mức và UI còn đọc được.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Sprite 32 px trông quá nhỏ | PPU 100 thay vì PPU 16 theo tỷ lệ tilemap. | Kiểm tra quy ước PPU và world units, không sửa ngẫu nhiên Transform. |
| Tilemap có kẽ hở/đường màu khi camera chạy | Subpixel camera, texture bleeding hoặc slicing/padding sai. | Thử Pixel Perfect Camera, kiểm tra rect, padding/extrusion và sampling. |
| Atlas preview đúng nhưng Player hiển thị sprite rời | Atlas chưa Include in Build, không pack đúng target hoặc runtime binding chưa sẵn. | Kiểm tra atlas build, log và cơ chế tải runtime. |
| Atlas không giảm batches | Material, sorting, mask, shader, pages hoặc UI batching khác nhau. | Dùng Frame Debugger và cô lập render state; không chỉ đếm atlas. |
| Pixel art bị mờ | Bilinear/trilinear, scaling không nguyên, Render Texture upscale hoặc compression. | Point filter và integer scaling theo mục tiêu, kiểm tra Player. |
| Nhân vật rung dù đứng yên logic | Camera/transform di chuyển fractional pixels, physics interpolation xung đột pixel grid. | Phân tách motor, camera và pixel snapping, thử ở frame rate khác nhau. |
| Sprite bị đổi kích thước khi thay atlas | Import PPU/Rect hoặc Transform scale thay đổi cùng lúc. | Giữ PPU và rect ổn định, chỉ thay cơ chế packing để đo. |
| Mở một UI nhỏ mà RAM tăng mạnh | Atlas chung quá lớn được load cả page, hoặc texture nén/format khác. | Tách atlas theo nhóm sử dụng, đo memory. |
| Icon UI méo ở màn hình khác | Canvas anchors/Scaler/Reference Resolution sai. | Kiểm tra RectTransform, reference resolution và Image Type. |
| Sprite hỏng sau khi dọn atlas | Xóa texture/source `.meta` hoặc đổi GUID. | Khôi phục reference từ version control; atlas không thay source identity. |
| Sprite riêng bị viền màu sau nén mobile | Padding thiếu, block compression và alpha bleed. | Kiểm tra packing/extrusion, format và Player Android/iOS thật. |
| Atlas remote tải chậm hoặc thiếu | Catalog/bundle dependency và handle lifecycle không nhất quán. | Kiểm tra Addressables Build Layout, tải/release đúng. |

## 15. Bài thực hành hoàn chỉnh

**Tình huống:** xây một level platformer 2D pixel art có tilemap 16 × 16 px, nhân vật 32 × 48 px, 12 icon vật phẩm và HUD máu. Hướng đến reference **320 × 180**, màn hình thử **1280 × 720**, PPU **16**.

**Yêu cầu:**

1. Mỗi tile 16 × 16 px chiếm **1 × 1 world unit**; nhân vật 32 × 48 px chiếm **2 × 3 world units** trước khi điều chỉnh scale.
2. Camera orthographic thử tại `size = 5.625`. Trên viewport 720 px cao, mỗi pixel nguồn tương ứng xấp xỉ **4 pixel màn hình**.
3. Tạo `GameplaySprites.spriteatlas` cho tile/nhân vật cùng nhóm sử dụng; cân nhắc atlas riêng `UIItems.spriteatlas` nếu UI được tải trong những scene khác.
4. Kiểm tra pack preview, padding, filter, PPU, SpriteRenderer, Tilemap, UI Image và Pixel Perfect Camera.
5. Chạy báo cáo PPU bằng `SpritePpuAuditEditor` và đo bằng `SpritePixelDensityProbe`.
6. Đối chứng trước–sau atlas bằng batches/draw calls, texture memory và chất lượng pixel art trên Player mục tiêu.

### Tự tính trước khi chạy

| Dữ kiện | Phép tính | Kết quả |
| --- | --- | --- |
| Tile 16 px, PPU 16 | `16 / 16` | 1 unit |
| Nhân vật cao 48 px, PPU 16 | `48 / 16` | 3 units |
| Camera thấy 180 source pixels dọc | `180 / (2 × 16)` | `orthographicSize = 5.625` |
| Viewport cao 720 px, reference cao 180 | `720 / 180` | zoom 4× |
| 1 sprite 32 px rộng ở zoom 4× | `32 × 4` | xấp xỉ 128 px màn hình |

**Điều kiện đạt:** tile và nhân vật đúng tỷ lệ, không có đường kẻ do sampling trong ca camera di chuyển, UI không bị méo ở màn hình thử, atlas đã được pack trong build đúng target và dữ liệu hiệu năng có nguồn đo rõ. Nếu atlas không giảm draw calls, hãy giải thích bằng render state/batching thay vì báo “Unity lỗi”.

**Bài mở rộng:** giả sử một màn boss dùng 200 sprite riêng nhưng không bao giờ xuất hiện cùng màn menu. Hãy so sánh một atlas chung với hai atlas tải theo scene. Đánh giá **texture memory, thời gian tải và bundle dependencies**, không chỉ số draw calls trong scene boss.

## 16. Tự kiểm tra kiến thức

1. Sprite Atlas và Pixels Per Unit giải quyết hai loại vấn đề gì khác nhau?
2. Sprite nguồn 48 px rộng với PPU 16 chiếm bao nhiêu world units nếu scale = 1?
3. Vì sao 16 PPU không đồng nghĩa mỗi pixel nguồn hiển thị đúng một pixel màn hình?
4. Camera orthographic có `size = 5.625` và viewport cao 720 px, PPU 16: tỷ lệ screen/source là bao nhiêu?
5. Atlas có đảm bảo mọi SpriteRenderer dùng sprite trong atlas sẽ thành một draw call không?
6. Ba nguyên nhân thường gặp của texture bleeding ở tilemap là gì?
7. Vì sao một atlas quá lớn có thể làm tăng memory khi chỉ cần một icon?
8. Canvas Scaler và Sprite PPU khác nhau ở vai trò nào?
9. Vì sao không nên xóa `.png` hay `.meta` nguồn sau khi atlas đã pack thành công?
10. Khi muốn atlas riêng được tải qua Addressables, phải kiểm soát những gì ngoài key của sprite?

**Gợi ý đối chiếu:**

1. Atlas tổ chức texture/packing/render; PPU quy đổi pixel nguồn sang world units. Còn pixel trên màn hình phụ thuộc camera và viewport.
2. `48 / 16 = 3 units`.
3. Camera zoom, chiều cao viewport, Transform scale và pixel-perfect/crop có thể thay đổi tỷ lệ hiển thị.
4. `720 / (2 × 5.625 × 16) = 4×`.
5. **Không.** Material, sorting, render state, texture page và renderer backend có thể tách batch.
6. Sprite rect/slicing sai, padding/extrusion chưa phù hợp, filtering/mipmaps/camera subpixel.
7. Load một sprite có thể làm cả atlas page được nạp vào bộ nhớ; còn có padding/packing overhead.
8. Canvas Scaler kiểm soát UI layout trên màn hình; Sprite PPU xác định tỷ lệ pixel sprite với world units, và cách UI Image dùng sprite còn phụ thuộc Canvas.
9. Sprite reference vẫn dựa vào nguồn/GUID; atlas không phải lý do an toàn để xóa identity của sprite.
10. Cần catalog/atlas binding, bundle dependency, thời điểm load, platform compatibility và handle lifetime/release.

**Kết luận:** Sprite Atlas giúp **gom tài nguyên để render và phân phối hiệu quả hơn**, còn quản lý PPU cùng camera giúp **giữ tỷ lệ và độ sắc nét**. Hãy thiết lập một quy ước world units, kiểm soát import/filter/padding và chọn atlas theo nhóm nội dung thật sự tải cùng nhau. Mọi lợi ích về batching, bộ nhớ và pixel density phải được kiểm chứng trên **scene và Player của thiết bị đích**, thay vì chỉ nhìn số sprite hoặc atlas trong Editor.
