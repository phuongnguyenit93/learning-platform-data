# Quản lý sprite, atlas và texture dành cho giao diện

> **Chương:** Import tài nguyên  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Texture2D**, **Sprite**, **Sprite Atlas** và thành phần hiển thị UI (`Image`, `RawImage`), biết tài nguyên nào cần import theo kiểu nào.
2. Cấu hình texture/sprite dành cho giao diện: alpha, lọc ảnh, độ phân giải tối đa, nén theo nền tảng, đọc/ghi CPU và mipmaps.
3. Cắt sprite sheet bằng **Sprite Editor**, thiết kế **9-slice** cho khung hội thoại, nút và panel co giãn.
4. Tạo, nhóm và kiểm tra **Sprite Atlas** để giảm số lần chuyển texture trong các trường hợp UI phù hợp, mà không đánh đổi quá nhiều bộ nhớ.
5. Kết hợp Sprite với `Image`, `Canvas Scaler`, `RectTransform` và layout để giao diện giữ tỉ lệ trên nhiều màn hình.
6. Tạo danh mục icon bằng **ScriptableObject** và thay sprite qua C# mà không viết đường dẫn/tên tài nguyên rải rác.
7. Kiểm thử chất lượng hình, bộ nhớ, draw call/batching và quy trình build trên thiết bị mục tiêu.

## 1. Nhìn đúng các lớp tài nguyên giao diện

Một icon túi đồ có thể bắt đầu bằng PNG trong thư mục nguồn, được Unity nhập thành **Texture2D**, trích ra một **Sprite**, rồi hiển thị bằng `Image`. Nhiều Sprite có thể được đóng gói vào **Sprite Atlas** để các thành phần UI cùng tham chiếu một số trang texture lớn hơn.

```mermaid
flowchart LR
    A[PNG / PSD / sprite sheet] --> B[Texture Import Settings]
    B --> C[Sprite: Single hoặc Multiple]
    C --> D[Sprite Atlas: packables]
    C --> E[Image trong Canvas]
    D --> E
    F[Canvas Scaler + RectTransform] --> E
    E --> G[UI hiển thị trên thiết bị]
```

| Khái niệm | Chứa điều gì? | Ghi nhớ |
| --- | --- | --- |
| **Texture2D** | Dữ liệu pixel được nhập và lưu theo định dạng/chất lượng của nền tảng. | Một Texture có thể là ảnh giao diện, ảnh 3D, mask hoặc dữ liệu; không phải texture nào cũng là Sprite. |
| **Sprite** | Vùng ảnh, pivot, border, PPU và thông tin hiển thị 2D được Unity tạo từ texture. | Có thể là cả ảnh hoặc một phần của sprite sheet. |
| **Sprite Atlas** | Các Sprite được **pack** vào một hay nhiều trang texture để dùng chung trong render. | Atlas không thay thế Sprite reference trên component. |
| **`UnityEngine.UI.Image`** | Hiển thị **Sprite** trong uGUI, hỗ trợ Simple/Sliced/Tiled/Filled. | Phù hợp icon, nút, panel, thanh tiến trình. |
| **`UnityEngine.UI.RawImage`** | Hiển thị **Texture** hoặc RenderTexture trực tiếp. | Phù hợp ảnh động dạng texture, video preview, render camera; không có các mode Sprite Image giống `Image`. |
| **UI Toolkit** | Hệ UI khác uGUI, có cơ chế hiển thị texture/sprite và dynamic atlas riêng. | Đừng mặc định hướng dẫn Canvas/`Image` hoặc Sprite Atlas uGUI áp dụng nguyên xi cho UI Toolkit. |

**Trường hợp nên tách rành mạch:** ảnh nền lớn cần một texture riêng hoặc nạp theo màn; những icon nhỏ dùng đồng thời thường thích hợp làm Sprite và cân nhắc nhóm vào Atlas; RenderTexture của camera nên hiển thị bằng RawImage hoặc thành phần UI tương ứng, không ép thành Sprite để đóng atlas.

## 2. Đặt quy tắc nguồn trước khi import

Một dự án có nhiều scene, prefab và màn hình sẽ dễ bảo trì hơn nếu quy định nguồn ảnh ngay từ đầu:

| Loại | Ví dụ tên | Quy tắc chuẩn bị |
| --- | --- | --- |
| Icon thao tác | `ui_icon_attack.png` | Kích thước hợp lý, alpha trong suốt, không chứa khoảng trống thừa quá lớn. |
| Icon vật phẩm | `ui_item_potion.png` | Bộ icon cùng phong cách, màu và kích thước hiển thị dự kiến. |
| Sprite sheet | `ui_icons_inventory.png` | Ô ảnh được căn chỉnh để cắt chính xác; tránh padding không nhất quán. |
| Panel/nút 9-slice | `ui_panel_frame.png` | Góc và cạnh đủ pixel; vùng tâm có thể co giãn hoặc lặp. |
| Hình nền menu | `ui_background_menu.png` | Kích thước/độ nén riêng, không mặc định nhét chung atlas icon. |

**Quy ước tổ chức minh họa** (không bắt buộc tạo các thư mục này khi chỉ học lý thuyết):

```text
Assets/
└─ UI/
   ├─ Art/
   │  ├─ Icons/
   │  ├─ Frames/
   │  └─ Backgrounds/
   ├─ Atlases/
   ├─ Prefabs/
   └─ Data/
```

Khi cần thay ảnh nguồn, nên **giữ tên/đường dẫn và `.meta` nhất quán** bằng thao tác bên trong Unity hoặc quy trình VCS phù hợp. Sprite reference trong prefab phụ thuộc GUID/file identifier, không chỉ tên hiển thị. Nếu xóa `.meta`, import lại tệp hoặc thay đổi cách cắt sheet, những tham chiếu đã lưu có thể bị mất.

**Không dùng tên file để suy đoán chất lượng:** ảnh PNG nền trong suốt chưa chắc đã có alpha đúng; một PNG 2048×2048 có thể là sprite sheet chứa nhiều icon, hoặc một background lớn không nên pack cùng icon.

## 3. Cấu hình Texture Import Settings cho UI

Chọn PNG/PSD trong cửa sổ **Project** để mở Inspector của **Texture Importer**. Với icon/panel uGUI, thiết lập khởi đầu thường là:

1. **Texture Type = Sprite (2D and UI)** để Unity tạo Sprite cho `Image`.
2. **Sprite Mode = Single** cho file một icon/panel, hoặc **Multiple** cho sheet cần cắt thành nhiều Sprite.
3. **Alpha Source** phù hợp với ảnh có alpha. Kiểm tra **Alpha Is Transparency** (khi có) để giảm viền màu lạ ở rìa trong suốt; không xem thiết lập này là cách sửa mọi lỗi premultiplied-alpha từ nguồn.
4. **Mesh Type:** thông thường `Full Rect` đơn giản và dễ dự đoán cho phần lớn UI, đặc biệt với 9-slice; `Tight` có lợi trong một số tình huống hình học sprite nhưng cần kiểm chứng với mode hiển thị/masking đang dùng.
5. **Pixels Per Unit (PPU):** thống nhất theo loại asset khi dự án dùng `Set Native Size` hoặc phối hợp Sprite với thế giới 2D. PPU **không thay cho RectTransform anchors và Canvas Scaler**.
6. **Filter Mode:** `Bilinear` cho artwork UI cần thu phóng mượt; `Point (no filter)` cho pixel art cần cạnh pixel sắc. `Trilinear` chủ yếu có ý nghĩa khi texture dùng mipmaps.
7. **Generate Mip Maps:** thường tắt cho HUD 2D có kích thước gần cố định; có thể bật nếu texture thu nhỏ nhiều hoặc xuất hiện trên UI trong thế giới 3D, rồi kiểm tra chất lượng và chi phí.
8. **Read/Write Enabled:** tắt nếu runtime không cần CPU đọc/sửa pixel bằng API như `GetPixels`/`SetPixels`; bật tùy tiện có thể giữ thêm bản pixel trong bộ nhớ CPU.
9. **Max Size / Compression / Format:** không dùng một mức cố định cho mọi nền tảng. Kiểm tra các mục override theo Android, iOS, Desktop hoặc mục tiêu phát hành.

Tên/khả năng của từng trường có thể thay đổi theo phiên bản Unity và texture importer; hãy xem Inspector và bản build đang sử dụng. Sau khi chỉnh import, nhấn **Apply** rồi kiểm tra ngay một prefab UI thực, không chỉ nhìn thumbnail của asset.

### Các lựa chọn có hệ quả rõ ràng

| Tùy chọn | Chọn như thế nào? | Nếu chọn sai |
| --- | --- | --- |
| Sprite Type | `Sprite (2D and UI)` cho icon/panel dùng `Image`; texture thường cho `RawImage`. | Image không nhận Sprite đúng cách, hoặc mất thông tin border. |
| Alpha | File nguồn có alpha đúng và pipeline màu nhất quán. | Viền đen/trắng, nền không thực sự trong suốt. |
| PPU | Theo quy ước asset và cách dùng `Native Size`. | Kích thước tự nhiên khác dự kiến; hình ảnh sprite 2D/world không khớp. |
| Filter Mode | Bilinear cho icon mềm; Point cho pixel art. | Ảnh nhòe khi muốn pixel sắc, hoặc răng cưa khi cần mượt. |
| Mipmaps | Theo mức thu nhỏ và kiểu UI. | Lãng phí memory hoặc răng cưa/nhòe ở mức scale nhỏ. |
| Read/Write | Chỉ bật khi có mã CPU truy cập pixel. | RAM tăng mà không thêm lợi ích. |
| Compression | Cân bằng RAM/GPU, kích thước build và độ nét chữ/icon. | Viền alpha/gradient xấu, icon mất chi tiết hoặc nặng bộ nhớ. |

**Đặc biệt với text:** chữ của TextMeshPro hoặc các hệ UI tương tự thường được kết xuất bằng font atlas do hệ chữ quản lý. Không trộn toàn bộ font atlas vào cùng một Sprite Atlas chỉ vì nó cũng là texture; hai hệ có vòng đời và chất lượng khác nhau.

## 4. Sprite Editor: cắt sheet và tạo 9-slice

### Cắt nhiều Sprite từ một sheet

Nếu ảnh chứa nhiều icon, đặt **Sprite Mode = Multiple**, mở **Sprite Editor** (có thể cần package 2D Sprite tương ứng), sau đó:

1. Dùng **Slice** theo lưới nếu sheet có ô đều; với ô không đều, cắt tay theo rectangle thực.
2. Đặt tên **duy nhất, có ý nghĩa**: `icon_sword`, `icon_potion`, `icon_key` thay vì `sprite_0`, `sprite_1`.
3. Kiểm tra rectangle không cắt mất alpha ở viền và không nhận pixel của icon liền kề.
4. Chọn pivot thích hợp; với icon UI đơn giản, tâm thường dễ quản lý. Với nhân vật 2D, pivot còn ảnh hưởng vị trí đứng/chuyển động trong world.
5. **Apply** và mở rộng texture trong Project để xác nhận từng Sprite con có thể gán vào `Image`.

Không thay thứ tự/cấu trúc sprite sheet thiếu kiểm soát sau khi prefab đã gắn nhiều Sprite con. Khi re-slice hoặc rename, cần kiểm tra reference của các prefab/ScriptableObject đang dùng.

### 9-slice cho panel co giãn

Khi kéo rộng một panel bằng cách scale toàn bộ PNG, **bốn góc** và độ dày viền bị kéo méo. **9-slice** chia hình thành 9 vùng: 4 góc, 4 cạnh và phần tâm.

```text
+---------+----------------+---------+
| Góc TL  | Cạnh trên      | Góc TR  |
+---------+----------------+---------+
| Cạnh    | Tâm            | Cạnh    |
| trái    | co giãn/lặp    | phải    |
+---------+----------------+---------+
| Góc BL  | Cạnh dưới      | Góc BR  |
+---------+----------------+---------+
```

Ví dụ panel PNG **256×128 pixel**, vùng viền trái/phải mỗi bên **16 px**, viền trên/dưới **12 px**:

- Trong Sprite Editor, đặt **Border L = 16, R = 16, T = 12, B = 12** (đơn vị pixel của sprite nguồn).
- Ở component uGUI **Image**, chọn **Type = Sliced**. Đổi `RectTransform` từ 256×128 sang 480×200 đơn vị tham chiếu của Canvas để quan sát: góc giữ tỉ lệ theo slicing; tâm/cạnh được xử lý riêng.
- Khi muốn phần tâm/cạnh lặp họa tiết theo quy tắc thay vì kéo giãn, thử **Type = Tiled**, bảo đảm Sprite và các tùy chọn tương ứng được hỗ trợ.

**Không đồng nhất:** `Image.Type.Sliced` thuộc thành phần hiển thị; các con số **Border** được lưu trên **Sprite asset**. Chỉ chỉnh Image Type mà Sprite không có Border hữu ích thì panel vẫn có thể bị kéo méo. Sprite 9-slice thường dễ dự đoán với `Mesh Type = Full Rect` và cấu hình packing đơn giản, đặc biệt khi phải kiểm tra clipping/mask.

## 5. Hiển thị Sprite trong uGUI và lựa chọn UI Toolkit

Với **uGUI**, trình tự phổ biến là `Canvas → Panel/Button/Icon → Image`:

| Component / chế độ | Nguồn ảnh | Đặc điểm |
| --- | --- | --- |
| `Image.Type.Simple` | Sprite | Icon và hình không cần slicing. |
| `Image.Type.Sliced` | Sprite có border | Nút/panel giữ góc, viền khi đổi kích thước. |
| `Image.Type.Tiled` | Sprite có quy cách thích hợp | Lặp phần hình để phủ vùng thay vì kéo giãn tùy ý. |
| `Image.Type.Filled` | Sprite | Thanh năng lượng hoặc tiến trình theo tỷ lệ fill; không thay cho dữ liệu gameplay. |
| `RawImage` | Texture, RenderTexture | Video/camera preview hoặc texture không cần Sprite. |

**Image và RawImage không có cùng vai trò:** nếu muốn đổi một icon từ atlas, `Image.sprite = someSprite` là đường đi thông dụng; không phải lấy toàn bộ Texture2D của atlas rồi tính UV bằng tay. RawImage không hỗ trợ `Sliced` như Image; nên tránh dùng nó cho tất cả panel chỉ vì có thể gán texture trực tiếp.

Nếu dự án dùng **UI Toolkit**, các thao tác style/background image, hệ layout và dynamic atlas của UI Toolkit **khác** uGUI. Các nguyên tắc về alpha, chất lượng import, kích thước texture và đo memory vẫn áp dụng, nhưng cần sử dụng API/cơ chế atlas của chính hệ UI đó thay vì sao chép thao tác `Canvas`/`Image` một cách máy móc.

### Canvas Scaler, anchors và độ phân giải

Import ảnh chất lượng cao không tự làm giao diện responsive. Với UI Canvas, cần phối hợp:

1. **Canvas Scaler**: lựa chọn như **Scale With Screen Size** và **Reference Resolution** (ví dụ 1920×1080); tùy chọn **Match Width Or Height** theo hướng thiết kế.
2. **RectTransform anchors/pivot**: gắn icon góc trên phải vào anchor gần góc phải; panel giữa màn hình dùng anchor/pivot phù hợp.
3. **Layout Group / Content Size Fitter** có chủ đích: tránh nhiều thành phần cùng tranh quyền kích thước, gây layout rebuild lặp.
4. **Preserve Aspect** cho icon cần giữ tỷ lệ khi ô chứa thay đổi. `SetNativeSize()` điều chỉnh kích thước RectTransform, không nên gọi liên tục nếu layout đang quản lý kích thước.

Thử ít nhất các tỉ lệ màn hình **16:9**, **20:9** và một tỉ lệ gần **4:3**. Một icon sắc trong Project có thể bị biến dạng nếu `RectTransform` kéo ngang, dù import hoàn toàn đúng.

## 6. Sprite Atlas: pack icon theo nhóm sử dụng

**Sprite Atlas** đóng gói nhiều Sprite thành các texture page. Mục tiêu thường là cho những ảnh được hiển thị **cùng lúc** chia sẻ nguồn texture, giảm texture-switch trong các trường hợp batching phù hợp, đồng thời quản lý import theo bộ.

### Quy trình tạo và kiểm tra

1. Xác nhận package/tính năng **2D Sprite/2D Sprite Atlas** tương ứng đã có trong phiên bản Editor.
2. Tạo asset **Sprite Atlas** trong Project, ví dụ `UI_Core.spriteatlas` (menu tạo asset thường nằm trong **Assets > Create > 2D** tùy phiên bản).
3. Trong **Objects for Packing/Packables**, thêm các thư mục hoặc các Sprite cần pack. Ví dụ `UI/Art/Icons/Common` và `UI/Art/Frames/Core`.
4. Kiểm tra các thiết lập **Allow Rotation**, **Tight Packing**, padding, texture settings và platform overrides. Với panel 9-slice/ảnh UI có biên hình chữ nhật, bắt đầu bằng cấu hình dễ đoán: **không tight pack/rotation** nếu thiết lập/phiên bản hỗ trợ, rồi cân nhắc tối ưu sau khi kiểm thử.
5. Dùng **Pack Preview** hoặc công cụ packing tương đương để quan sát atlas page, Sprite bị bỏ sót, kích thước và cách pack.
6. Xác nhận **Include in Build** hoặc cơ chế phân phối atlas phù hợp. Nếu atlas được nạp riêng qua Addressables/AssetBundles, cách build và quản lý dependency phải được cấu hình có chủ đích.
7. Gán Sprite **bình thường** vào `Image.sprite` trên prefab; Unity dùng atlas đã pack theo cơ chế liên kết và tài nguyên được tải hợp lệ. Không cần viết lại toàn bộ UI để trỏ tới từng tọa độ UV thủ công.

**Lưu ý về phiên bản:** Sprite Atlas V1/V2, vị trí menu, khả năng packing lúc Edit Mode/Build và tùy chọn Texture Settings thay đổi theo phiên bản/package. Quy tắc đáng tin là **kiểm tra Pack Preview và kết quả trên bản build đích**, không chỉ dựa vào việc asset `.spriteatlas` đã tồn tại.

### Nhóm theo vòng đời, không chỉ theo tên folder

| Nhóm đề xuất | Sprite tiêu biểu | Vì sao |
| --- | --- | --- |
| `UI_Core` | Nút chung, icon Back/Close, khung menu cơ bản | Xuất hiện ở nhiều scene/màn hình. |
| `UI_Inventory` | Icon vật phẩm, ô túi đồ, nút lọc đồ | Chỉ cần khi giao diện Inventory hiện; có thể tải khi mở màn. |
| `UI_Battle` | Icon kỹ năng, effect HUD trận đánh | Dùng đồng thời khi chiến đấu, không mặc định ở main menu. |
| Backgrounds riêng | Hình nền lớn, tranh giới thiệu | Ít icon tái sử dụng; pack chung có thể lãng phí trang texture. |

Nếu cho **mọi ảnh UI của cả game** vào một atlas khổng lồ, chỉ mở menu đơn giản cũng có thể khiến nhiều pixel không dùng đến được đưa vào bộ nhớ. Nếu chia quá nhỏ, nhiều atlas page và material/texture switch có thể tăng. Cần chọn ranh giới theo **màn hình nào tải cùng nhau**, độ phân giải, shader/material và ngân sách bộ nhớ.

### Variant Atlas và độ phân giải

Một số phiên bản hỗ trợ **Sprite Atlas Variant** với quy mô/scale khác cho thiết bị độ phân giải thấp. Ý tưởng là dùng asset nguồn chung nhưng phân phối chất lượng theo nhu cầu. Đây là **lựa chọn pipeline/build**, không phải đảm bảo Unity tự chọn Variant tối ưu theo mọi màn hình. Xác minh đường phân phối, reference và chất lượng icon trên từng nền tảng.

### Atlas không tự giảm mọi draw call

UI batching còn phụ thuộc **material/shader, clipping/mask, thứ tự vẽ, cấu trúc Canvas và tính chất đồ họa**. Hai Icon dùng cùng atlas vẫn có thể tách batch nếu có khác biệt material hay cấu trúc Canvas phù hợp. Chỉ kết luận sau khi đo **Frame Debugger**, **Profiler** và bản build thực tế.

## 7. Chất lượng, nén và bộ nhớ texture

Các tùy chọn override theo nền tảng quyết định độ sắc/màu, kích thước GPU và đôi khi cả dung lượng build. Ví dụ format nén phổ biến gồm **ASTC/ETC2** trên nhiều thiết bị di động và họ **BCn** trên desktop, nhưng khả năng hỗ trợ thực tế tùy thiết bị, nền tảng và cấu hình Unity. Không bắt buộc cùng một định dạng nén cho Android, iOS và PC.

### Phép tính bộ nhớ cơ bản

Với texture **RGBA32 chưa nén**, một pixel dùng **4 byte**, nên:

| Kích thước | Số pixel | Bộ nhớ một cấp mip gốc |
| --- | ---: | ---: |
| 256×256 | 65.536 | **256 KiB** |
| 512×512 | 262.144 | **1 MiB** |
| 1024×1024 | 1.048.576 | **4 MiB** |
| 2048×2048 | 4.194.304 | **16 MiB** |

Nếu tạo chuỗi mipmaps đầy đủ, tổng pixel lý thuyết tiệm cận **4/3** mức gốc (ví dụ 1024×1024 RGBA32 khoảng **5,33 MiB** thay vì 4 MiB), chưa kể metadata/overhead. Với format nén GPU, các con số sẽ khác; tính theo block/định dạng thực và đo bằng Profiler.

**Atlas không nhất thiết tốn ít memory hơn tổng icon riêng.** Ví dụ 24 icon độc lập **128×128 RGBA32** tốn khoảng **24 × 64 KiB = 1,5 MiB** pixel gốc. Nếu đóng chúng vào một atlas **1024×1024 RGBA32** chiếm **4 MiB** dù nhiều diện tích bỏ trống, bộ nhớ pixel cấp gốc có thể **tăng**, đổi lại có thể giảm texture-switch. Đây là phép so độc lập, không tính padding, mipmaps, compression, sprite gốc còn resident hoặc overhead.

### Chọn đúng trade-off

| Mục tiêu | Phương án cần cân nhắc | Rủi ro |
| --- | --- | --- |
| Icon nhỏ nhiều chi tiết/chữ nhỏ | Format nén giữ alpha/chi tiết tốt hoặc chất lượng cao. | Compression block tạo viền xấu, gradient bệt. |
| Pixel art sắc khi scale nguyên | `Point`, kích thước logic và scale có quy tắc. | Bilinear làm mờ pixel, scale phân số làm cạnh lệch. |
| UI thu nhỏ nhiều trong phối cảnh | Mipmaps và filtering thích hợp. | Tốn memory, mip quá mờ ở một số mức thu nhỏ. |
| Thiết bị thiếu RAM | Max Size/atlas grouping/platform override hợp lý. | Giảm Max Size quá thấp làm HUD bị mờ. |
| Bật Read/Write để xử lý pixel | Chỉ asset thật sự cần CPU readback. | Bản texture CPU có thể làm RAM tăng. |
| Tối ưu draw call | Atlas nhóm Sprite dùng cùng màn hình và material. | Atlas quá lớn hoặc load khi không cần. |

## 8. Ví dụ C#: quản lý icon bằng Sprite và ScriptableObject

Khi cửa hàng có 30 loại vật phẩm, việc viết `Resources.Load<Sprite>("Icons/" + itemName)` trong mỗi ô UI khiến đường dẫn bị rải rác, khó kiểm soát tài nguyên nào đã được đóng gói và có thể nạp lặp. Một **catalog** tham chiếu Sprite trực tiếp giúp prefab/UI tách khỏi cấu trúc file; Unity quản lý reference theo hệ asset.

### Tạo danh mục icon

Tạo file **`UiIconCatalog.cs`**:

```csharp
using System;
using UnityEngine;

[Serializable]
public struct UiIconEntry
{
    public string Id;
    public Sprite Sprite;
}

[CreateAssetMenu(
    fileName = "UiIconCatalog",
    menuName = "Game UI/Icon Catalog")]
public sealed class UiIconCatalog : ScriptableObject
{
    [SerializeField] private UiIconEntry[] icons;

    public bool TryGetIcon(string id, out Sprite sprite)
    {
        sprite = null;
        if (string.IsNullOrEmpty(id) || icons == null)
            return false;

        foreach (UiIconEntry entry in icons)
        {
            if (entry.Id != id || entry.Sprite == null)
                continue;

            sprite = entry.Sprite;
            return true;
        }

        return false;
    }
}
```

Tạo asset qua **Create > Game UI > Icon Catalog**, thêm các entry:

| Id | Sprite gán trong Inspector |
| --- | --- |
| `sword` | Sprite của `ui_icon_sword` |
| `potion` | Sprite của `ui_icon_potion` |
| `key` | Sprite của `ui_icon_key` |

`Id` phải **duy nhất**. Mẫu dùng duyệt mảng đơn giản, đủ cho số icon nhỏ; nếu danh mục có hàng trăm/nghìn entry và lookup rất nhiều, có thể tạo dictionary cache **một lần** và làm mới khi dữ liệu chỉnh sửa, nhưng đừng tự tối ưu bằng cache không được reset giữa các lượt Play Mode khi domain reload bị tắt.

### Presenter nối catalog với uGUI Image

Tạo file **`UiIconPresenter.cs`**, đặt trên prefab ô vật phẩm có `Image`:

```csharp
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Image))]
public sealed class UiIconPresenter : MonoBehaviour
{
    [SerializeField] private UiIconCatalog catalog;
    [SerializeField] private Image iconImage;
    [SerializeField] private string initialIconId = "sword";
    [SerializeField] private bool resizeToNativeSize;

    private void Awake()
    {
        if (iconImage == null)
            iconImage = GetComponent<Image>();
    }

    private void Start()
    {
        SetIcon(initialIconId);
    }

    // Có thể gọi khi inventory đổi item hoặc khi màn hình mở.
    public bool SetIcon(string id)
    {
        if (iconImage == null || catalog == null)
            return false;

        if (!catalog.TryGetIcon(id, out Sprite sprite))
        {
            iconImage.sprite = null;
            iconImage.enabled = false;
            return false;
        }

        iconImage.sprite = sprite;
        iconImage.type = Image.Type.Simple;
        iconImage.preserveAspect = true;
        iconImage.enabled = true;

        if (resizeToNativeSize)
            iconImage.SetNativeSize();

        return true;
    }
}
```

**Cách thử trong Editor:**

1. Tạo `Canvas`, một UI `Image` tên `InventoryIcon` và gắn `UiIconPresenter`.
2. Gán `UiIconCatalog` và `Image` vào Inspector. Cho `Initial Icon Id = sword`; nhấn Play để icon kiếm xuất hiện.
3. Gọi `SetIcon("potion")` từ một button/demo hoặc script inventory; xác nhận chỉ sprite thay đổi, RectTransform/layout giữ nguyên khi `resizeToNativeSize = false`.
4. Thử `SetIcon("missing")`: phương thức trả `false` và ẩn Image thay vì để lại hình cũ gây hiểu nhầm.
5. Gán sprite từ atlas như bình thường vào Catalog. Code **không cần biết atlas được pack vào texture page nào**; điều kiện quan trọng là Sprite và các dependency atlas được đóng gói/tải hợp lệ.

**Vì sao không gọi `SetNativeSize()` mặc định?** Trong giao diện dùng GridLayoutGroup, HorizontalLayoutGroup hoặc kích thước ô được thiết kế theo Canvas Scaler, thay kích thước theo pixel nguồn mỗi lần đổi icon có thể phá layout. Giữ `Preserve Aspect = true`, dùng `RectTransform` do layout quản lý; chỉ dùng Native Size khi đây là yêu cầu thiết kế rõ ràng.

Trong dự án thật, `initialIconId` là dữ liệu demo. Inventory thường truyền **ItemDefinition/Icon Sprite** từ model dữ liệu; đừng ghép icon ID từ text hiển thị đã dịch sang tiếng Việt/Anh, vì thay localization sẽ làm mất reference.

## 9. Runtime loading: tải đúng nhóm và giải phóng đúng lúc

Với một UI nhỏ, gán trực tiếp `Sprite` từ Inspector/ScriptableObject thường đủ đơn giản. Khi trò chơi có hàng trăm icon, nhiều màn hình và tải nội dung theo scene, cần xem **vòng đời nạp tài nguyên**:

1. Khi mở Inventory, đảm bảo Catalog, Sprite và atlas liên quan đã sẵn sàng.
2. Khi tạo các ô icon, gán cùng những Sprite asset đã tải; không đọc file PNG hoặc tạo `Texture2D` mới cho từng ô.
3. Khi đóng Inventory, thu hồi instance UI không còn cần, hủy subscription theo vòng đời và release các **handle** do cơ chế tải tài nguyên đang quản lý khi không ai sử dụng nữa.
4. Nếu Sprite/Atlas còn được những màn hình khác dùng, **không giải phóng quá sớm** khiến icon biến mất.

### Sprite Atlas và Addressables/AssetBundles

**Addressables** có thể quản lý việc tải Sprite/Catalog theo key hoặc reference, nhưng Atlas vẫn phải được đưa vào những nhóm/bundle **có dependency rõ ràng**. Nếu một Sprite nằm ở bundle A trong khi atlas ở bundle B, cần kiểm tra cả hai được tải và giữ reference phù hợp khi render.

Những lỗi điển hình: bản Editor hiện icon vì asset có sẵn nhưng bản build thiếu atlas; nhiều nhóm bundle **đóng gói trùng** cùng ảnh lớn; hoặc release handle khi UI vẫn đang hiển thị. Hãy kiểm tra **Addressables Analyze/build layout**, asset dependencies và bộ nhớ runtime theo pipeline dự án. Đừng tự suy ra Sprite Atlas luôn được tải hoặc giải phóng cùng một UI prefab nếu chưa xác minh cơ chế build thực tế.

Một số workflow dùng hook yêu cầu atlas tại runtime (như cơ chế SpriteAtlasManager của Unity) khi atlas không nằm sẵn trong build; đây là tính năng nâng cao, cần xử lý đăng ký, tải và vòng đời theo phiên bản. Không dùng event atlas loading như một giải pháp bắt buộc cho mọi dự án uGUI thông thường.

## 10. Kiểm tra chất lượng render và hiệu năng

Đánh giá **bốn mặt** thay vì chỉ nhìn icon sắc trong cửa sổ Project:

| Kiểm tra | Công cụ / hành động | Kết quả cần ghi |
| --- | --- | --- |
| **Hình ảnh** | Game View ở 16:9, 20:9, 4:3; thiết bị thật nếu có. | Icon không vỡ/nhòe quá mức, panel 9-slice không méo góc, alpha không có viền lạ. |
| **Atlas packing** | Sprite Atlas Pack Preview/inspector theo phiên bản. | Sprite đúng packables, số page, độ phân giải, không bỏ sót hoặc pack sai nhóm. |
| **Draw call/batching** | Unity **Frame Debugger** và Profiler. | So số batch/set pass và lý do tách batch trước/sau khi pack. |
| **Memory** | Unity Profiler, Memory Profiler nếu có và số liệu build. | Texture memory, mipmaps, texture/atlas resident khi UI mở hoặc đóng. |
| **CPU/UI layout** | Profiler UI, CPU Timeline. | Không tạo layout rebuild hoặc cập nhật Sprite mỗi frame không cần thiết. |
| **Build nền tảng** | Build thật trên thiết bị đích. | Icon có mặt, nén/alpha đúng, bộ nhớ và FPS trong ngân sách. |

### Tình huống cần phân biệt rõ

- **Atlas pack thành công nhưng draw call không giảm:** kiểm tra material, shader, Canvas, masking/clipping, sort order, sprite đã được bind thực tế hay chưa.
- **Đóng Inventory nhưng texture memory chưa giảm ngay:** asset còn reference từ scene khác, handle chưa release hoặc hệ tài nguyên trì hoãn thu hồi; không mặc định đó là memory leak.
- **UI mờ ở một máy nhưng sắc ở máy khác:** kiểm tra platform override Max Size/compression, canvas scale, kích thước nguồn, texture quality level và cách thiết bị lọc ảnh.
- **Icon có viền đen/trắng:** có thể do alpha nguồn, màu RGB tại pixel trong suốt, filtering/bleeding hoặc xử lý premultiplied alpha không khớp shader.
- **Panel co giãn bị bể góc:** kiểm tra Sprite Border và `Image.Type.Sliced`, không chỉ tăng texture resolution.

**Không gán mọi vấn đề UI cho atlas.** Canvas rebuild quá thường xuyên do thay layout, font atlas phát sinh glyph, mask dày đặc và shader riêng cũng có thể là nguyên nhân hiệu năng độc lập.

## 11. Bài thực hành: bộ icon Inventory và panel 9-slice

**Tình huống:** tạo một màn hình Inventory cho game Unity. Bộ tài nguyên minh họa gồm **24 icon 128×128 RGBA32**, một panel PNG **256×128**, và một background menu lớn. Mục tiêu là cấu hình import, đóng gói có chủ đích, tạo prefab UI đổi icon bằng C# và kiểm tra sự đánh đổi bộ nhớ/khả năng hiển thị.

### Phần A — Dự đoán và chuẩn bị

1. Tính bộ nhớ pixel thô nếu **24 icon 128×128** được giữ dưới dạng 24 texture RGBA32 không nén, không mipmaps.
2. Dự đoán bộ nhớ pixel thô của **một atlas 1024×1024 RGBA32**. Giải thích vì sao atlas **không mặc nhiên tiết kiệm RAM hơn**, dù có thể cải thiện texture switching.
3. Chuẩn bị sprite sheet hoặc 24 PNG icon, một file panel 256×128 và background riêng. Nếu tài nguyên khác kích thước ví dụ, ghi rõ thay đổi thay vì sử dụng kết quả tính mẫu như số liệu thực.
4. Nhập icon/panel với **Texture Type = Sprite (2D and UI)**; dùng Single hoặc Multiple đúng dạng nguồn. Đặt tên từng Sprite và kiểm tra alpha.

### Phần B — Cấu hình asset và UI

1. Với panel 256×128, mở Sprite Editor và đặt **Border trái/phải 16 px, trên/dưới 12 px**; Apply.
2. Tạo Canvas có **Canvas Scaler > Scale With Screen Size**, **Reference Resolution = 1920×1080**; đặt một UI Image làm panel và chọn **Type = Sliced**.
3. Đặt kích thước RectTransform panel ban đầu **256×128**, rồi thử **480×200** theo đơn vị tham chiếu. Quan sát góc và viền giữ ổn định hơn so với `Simple`.
4. Tạo Sprite Atlas `UI_Inventory` chỉ chứa icon và những frame dùng cùng Inventory; **không mặc định thêm background lớn**. Cấu hình packing ban đầu dễ dự đoán, Pack Preview và ghi kích thước/page thực.
5. Tạo Catalog với các ID `sword`, `potion`, `key`; làm UI Image có `UiIconPresenter`, thử đổi icon bằng `SetIcon`.
6. Mở Game View với các tỉ lệ **16:9**, **20:9**, **4:3**; chỉnh anchors, pivot, Match Width Or Height và kích thước ô chứa khi cần. Kiểm tra icon giữ aspect và panel không méo.
7. Thử một lượt **Point** (pixel art) và một lượt **Bilinear** (artwork mượt) trên asset mẫu phù hợp; giải thích khác biệt chất lượng, không khẳng định một tùy chọn luôn tốt hơn.
8. Nếu có bản build Android/iOS/Desktop, chỉnh platform override có kiểm soát và so chất lượng alpha/nén. Ghi lại format, kích thước và kết quả Profiler.

### Phần C — Đo và tự đối chiếu

| Dữ kiện | Phép tính / kết quả |
| --- | --- |
| Một icon 128×128 RGBA32 | 128 × 128 × 4 = **65.536 byte = 64 KiB**. |
| 24 icon độc lập | 24 × 64 KiB = **1.536 KiB = 1,5 MiB**. |
| Một trang atlas 1024×1024 RGBA32 | 1024 × 1024 × 4 = **4.194.304 byte = 4 MiB**. |
| Atlas 1024² với đầy đủ mipmaps, chưa nén | Xấp xỉ **5,33 MiB** pixel texture, chưa tính overhead. |
| Panel 256×128 với border L/R = 16, T/B = 12 | Phần tâm nguồn là **224×104 px** trước khi scale/tile. |
| Đổi `Image.Type` từ Simple sang Sliced | Phần góc và cạnh được xử lý theo border, không kéo méo toàn panel như Simple. |
| `UiIconPresenter.SetIcon("missing")` | Trả `false`, ẩn Image thay vì giữ icon cũ. |

**Giới hạn số liệu:** phép tính atlas 1024² là một **giả định để so sánh**, không có nghĩa 24 icon chắc chắn buộc phải pack vào trang 1024², hoặc Sprite Atlas chắc chắn giữ tất cả texture nguồn resident. Kích thước atlas do packing settings/nguồn quyết định; nén GPU, mipmaps, padding, số page và cách quản lý bộ nhớ có thể thay đổi kết quả. Các phép đo runtime phải dựa vào **bản build** thực tế.

### Câu hỏi tự kiểm tra

1. Vì sao `Image.sprite` thường phù hợp hơn `RawImage.texture` cho icon UI cần dùng Sprite Atlas?
2. Khi nào phải đặt Sprite Mode = Multiple, và re-slice có nguy cơ ảnh hưởng gì?
3. Vì sao 9-slice cần **Border** trên Sprite và **Image.Type.Sliced** trên component?
4. `Canvas Scaler` và anchors giải quyết vấn đề nào mà tăng texture resolution không giải quyết được?
5. Tại sao Read/Write Enabled có thể tăng RAM dù UI chỉ hiển thị ảnh?
6. Vì sao một atlas lớn có thể tốn nhiều GPU memory hơn các icon lẻ trong ví dụ?
7. Tại sao Sprite Atlas đã Pack Preview đúng vẫn có thể thiếu hình khi build?
8. Tại sao hai Image cùng dùng một atlas vẫn có thể không batch chung?
9. Nếu một icon mờ trên điện thoại, nên kiểm tra gì ngoài file PNG gốc?
10. Vì sao catalog lưu Sprite reference tốt hơn việc ghép tên file ảnh từ text giao diện đã dịch?

**Gợi ý trả lời:** (1) Image nhận Sprite, có border/fill và Unity quản lý binding atlas. (2) Khi một texture chứa nhiều Sprite; đổi vùng/names có thể làm mất reference prefab. (3) Border mô tả 9 vùng, mode Sliced sử dụng nó. (4) Layout và kích thước theo thiết bị. (5) Có thể giữ dữ liệu CPU bên cạnh GPU. (6) Texture page có vùng trống/padding; bộ nhớ theo kích thước page và format. (7) Include in Build/dependency/loading sai. (8) Khác material/shader, masking, Canvas/order và điều kiện batching. (9) Platform override, Max Size, compression, Canvas scale, filtering. (10) Tách localization khỏi ID tài nguyên và giúp Inspector/VCS kiểm soát reference.

## 12. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra/sửa |
| --- | --- | --- |
| Không kéo PNG vào `Image.sprite` được | Texture Type chưa là Sprite (2D and UI). | Chỉnh Importer và Apply; dùng RawImage nếu muốn Texture. |
| Một sheet chỉ hiện một icon | Sprite Mode = Single hoặc chưa slice. | Chọn Multiple, Sprite Editor, đặt tên và Apply. |
| Panel bị kéo méo góc | Thiếu Border hoặc Image Type = Simple. | Cấu hình 9-slice và dùng Sliced/Tiled phù hợp. |
| Pixel art mờ | Bilinear, scale phân số hoặc Canvas Scale không phù hợp. | Thử Point, scale/layout có quy tắc và kiểm tra nhiều màn. |
| Icon có viền trắng/đen | Alpha nguồn/filtering/bleeding hoặc compression không hợp. | Kiểm tra pixel rìa, alpha import và format nền tảng. |
| Icon bị cắt ở một màn hình | Anchors/pivot/layout không đúng. | Kiểm tra Canvas Scaler, safe area và RectTransform. |
| Pack Atlas rồi nhưng draw call không giảm | Còn material/mask/Canvas khác hoặc Sprite chưa dùng atlas thực. | Frame Debugger, atlas pages, shader và thứ tự vẽ. |
| Bản Editor có icon, build thiếu | Atlas/dependency chưa đóng gói hoặc chưa load. | Kiểm tra Include in Build, Addressables/AssetBundles và build layout. |
| Mở Inventory làm GPU memory tăng mạnh | Atlas chứa cả icon/màn khác hoặc background lớn. | Nhóm theo vòng đời, xem atlas pages, đo Memory Profiler. |
| Đóng Inventory không giải phóng memory | Còn reference sống hoặc handle chưa release. | Kiểm tra đối tượng sử dụng và vòng đời tài nguyên. |
| Runtime đổi icon làm UI layout giật | Gọi `SetNativeSize` trong Grid/Layout hoặc đổi size liên tục. | Giữ kích thước ô, Preserve Aspect và chỉ cập nhật khi dữ liệu đổi. |
| Reimport làm prefab mất Sprite | Đổi `.meta`, re-slice/rename Sprite subasset không kiểm soát. | Dùng VCS, giữ GUID/file ID và xác minh prefab sau import. |

## Kết luận

Quản lý tài nguyên giao diện trong Unity không chỉ là kéo PNG vào `Image`. Một pipeline ổn định cần chọn đúng **Texture2D/Sprite**, đặt alpha, filtering, compression và platform override theo mục tiêu; dùng **Sprite Editor** cho sheet và **9-slice** cho panel; nhóm **Sprite Atlas** theo màn hình/vòng đời sử dụng; đồng thời thiết kế **Canvas Scaler, RectTransform** phù hợp nhiều thiết bị. Với ScriptableObject catalog và UI presenter, prefab có thể đổi icon mà không phụ thuộc đường dẫn asset hay hệ input. Hiệu quả cuối cùng phải được xác nhận qua chất lượng hình, atlas packing, Frame Debugger, Memory Profiler và bản build thiết bị đích — không đánh đồng ít texture với ít bộ nhớ hoặc tốc độ render chắc chắn cao hơn.

