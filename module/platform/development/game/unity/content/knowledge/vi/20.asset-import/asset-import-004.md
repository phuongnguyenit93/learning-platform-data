# Import texture với loại dữ liệu, color space và mức nén phù hợp trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Texture ảnh hưởng trực tiếp đến chất lượng vật liệu, độ sắc nét của UI, kích thước bản build, thời gian tải và bộ nhớ GPU. Một file PNG hiển thị đúng trong phần mềm đồ họa **chưa chắc đã được Unity import đúng cho shader và nền tảng chạy game**.

Bài thuộc chương **Import tài nguyên**, tập trung vào ba quyết định liên quan nhưng khác nhau:

1. **Loại dữ liệu (texture type và ý nghĩa kênh):** ảnh dùng làm màu, normal map, sprite, mask hay HDR?
2. **Color space:** các kênh RGB cần được giải mã từ sRGB thành linear, hay phải giữ nguyên giá trị số?
3. **Nén và chất lượng trên từng nền tảng:** nên chọn định dạng GPU nào, độ phân giải/mipmap bao nhiêu để cân bằng hình ảnh và bộ nhớ?

Sau bài, bạn có thể cấu hình Texture Import Settings, giải thích sai khác giữa kích thước file và bộ nhớ GPU, tạo bộ preset hợp lý theo mục đích, đọc thông số import bằng C# Editor và kiểm thử trên thiết bị đích thay vì chỉ nhìn bản xem trước trong Editor.

## 1. Hiểu đường đi từ ảnh nguồn đến texture trong game

Một texture thường đi qua các giai đoạn:

```text
Ảnh nguồn (PNG / TGA / JPG / EXR / ...)
         ↓ Unity Texture Importer + .meta
Texture Type, sRGB, Max Size, Mipmaps,
Filter/Wrap và Platform Overrides
         ↓
Dữ liệu texture được import / build theo nền tảng
         ↓
GPU lấy mẫu texture trong shader
         ↓
Vật liệu / Sprite / UI / hậu xử lý trên màn hình
```

Không nên đánh đồng ba con số:

| Đại lượng | Phụ thuộc chính vào | Dùng để đánh giá |
| --- | --- | --- |
| **Kích thước file nguồn** | PNG/JPEG/EXR, nội dung ảnh, cách lưu | Dung lượng source trong repository |
| **Dung lượng asset trong build** | Định dạng nén, mipmaps, cách đóng gói, nền tảng | Kích thước bản phát hành và tải dữ liệu |
| **Bộ nhớ runtime/GPU** | Kích thước texture sau import, GPU format, mipmaps, residency và bản sao CPU nếu có | RAM/VRAM, băng thông và áp lực bộ nhớ |

**PNG và JPEG là các định dạng file nguồn**, không tự có nghĩa GPU sẽ dùng dữ liệu PNG/JPEG nguyên dạng để render. Unity thường chuyển sang định dạng texture runtime phù hợp nền tảng. Một JPG nhỏ trên đĩa vẫn có thể trở thành texture không nén tốn nhiều bộ nhớ khi chạy; một PNG dung lượng lớn có thể được import thành texture GPU nén.

Texture Import Settings và thông tin định danh asset thường nằm trong file `.meta` của asset. Khi làm nhóm, cần commit **cả file ảnh lẫn file .meta** và tránh sửa/xóa GUID tùy ý, vì prefab/material có thể đang tham chiếu đến texture thông qua định danh asset.

## 2. Phân loại theo ý nghĩa dữ liệu, không theo đuôi file

Hai file cùng tên đuôi `.png` nhưng nội dung khác nhau có thể cần **import settings trái ngược**.

| Nội dung | Cách dùng | Texture Type khởi điểm | sRGB (Color Texture) | Ghi chú |
| --- | --- | --- | --- | --- |
| Base Color / Albedo | Màu bề mặt cho shader PBR | **Default** | **Bật** nếu màu được lưu theo sRGB thông dụng | Tránh nhúng ánh sáng/bóng sai vào albedo |
| Sprite / UI icon | Hình minh họa, HUD, nhân vật 2D | **Sprite (2D and UI)** | **Bật** với artwork màu thông thường | Alpha, filter, pixels per unit/sprite slicing |
| Normal Map | Hướng pháp tuyến dùng cho lighting | **Normal map** | **Không xử lý như ảnh màu sRGB** | Dữ liệu vector mã hóa, cần import/giải mã đúng |
| Metallic / Roughness / Smoothness | Các tham số vật liệu | **Default** hoặc loại chuyên biệt của pipeline | **Tắt** | Giá trị số tuyến tính, không phải màu quan sát |
| Ambient Occlusion / Height | Mức che khuất/độ cao | **Default** hoặc pipeline-specific | **Tắt** | Chú ý precision và artifact do nén |
| Packed Mask | Nhiều tham số trong các kênh RGBA | **Default** | **Tắt** nếu các kênh đều là dữ liệu | Phải khớp chính xác shader đang đọc kênh nào |
| Emission Color | Màu phát sáng do họa sĩ vẽ | **Default** | Thường **bật** với ảnh màu sRGB | Cường độ emission có thể do shader/material nhân thêm |
| HDR Environment / Light Probe input | Giá trị ánh sáng biên độ động cao | **Default** hoặc cấu hình HDR phù hợp | **Không coi dữ liệu HDR linear như LDR sRGB** | Kiểm tra format float/HDR, pipeline và độ chính xác |

Các giá trị ở bảng là **điểm bắt đầu**, không phải luật bất biến. Quyết định cuối cùng phải dựa trên **cách shader giải mã các kênh**. Ví dụ một texture RGBA vừa chứa màu sRGB ở RGB, vừa chứa opacity ở A có quy tắc riêng: dữ liệu RGB màu có thể qua sRGB conversion, còn alpha của các định dạng sRGB GPU thông dụng **không được giải mã gamma theo RGB**.

### Ví dụ bộ asset cho một prefab

```text
Robot.prefab
└── Visual / SkinnedMeshRenderer
    └── Material: RobotBody
        ├── T_Robot_BaseColor.png      ← màu sRGB
        ├── T_Robot_Normal.png         ← normal data
        └── T_Robot_Mask.png           ← tham số vật liệu linear
UI/HUD/
└── T_AbilityIcon.png                  ← sprite màu + alpha
```

Cùng là `PNG`, nhưng BaseColor, Normal, Mask và AbilityIcon **không nên** dùng một cấu hình import mặc định giống hệt nhau.

## 3. Color space: khi nào bật sRGB, khi nào tắt?

Hầu hết ảnh màu dùng trong nghệ thuật số được lưu theo đặc tính hiển thị **sRGB**. Shader vật lý lại cần thực hiện nhiều phép tính lighting trong miền **linear**. Trong dự án dùng **Linear Color Space**, GPU/Unity xử lý chuyển đổi màu theo định dạng và cài đặt texture:

```text
Ảnh màu lưu dạng sRGB
          ↓ (sRGB sampling / decoding)
Giá trị RGB tuyến tính dùng cho lighting
          ↓ shader, lighting, tone mapping...
Ảnh cuối được mã hóa phù hợp để hiển thị
```

Ngược lại, **normal vector, roughness, metallic, AO, height** là các con số có ý nghĩa trực tiếp. Giải mã sRGB cho chúng sẽ **làm biến dạng dữ liệu**.

### Ví dụ định lượng: giá trị 0,5 không luôn là 0,5

Với một kênh RGB lưu giá trị chuẩn hóa `0,5` theo sRGB, khi giải mã về linear, giá trị tương ứng xấp xỉ **0,214** (dùng hàm chuyển đổi sRGB chuẩn). Điều này là hợp lý **nếu đó là màu** dùng để tính ánh sáng.

Nhưng nếu kênh đó mã hóa `roughness = 0,5`:

- Đọc đúng dạng dữ liệu linear: shader nhận **0,5**.
- Bị giải mã nhầm như sRGB: shader nhận xấp xỉ **0,214**.
- Kết quả: bề mặt có độ bóng/phản xạ khác đáng kể dự định của artist.

**Quy tắc nhớ nhanh:** hỏi “giá trị này nhằm *trông như màu gì* hay *có giá trị số bao nhiêu*?”. Màu sRGB thông dụng cần thiết lập color texture; dữ liệu số thường cần tắt `sRGB (Color Texture)`.

### Project Color Space và per-texture sRGB khác nhau

Trong Unity, có lựa chọn **Color Space = Gamma hoặc Linear** ở phần Player Settings tùy phiên bản/đường dẫn Editor. Đây là **cấu hình color workflow của project**. Trong khi đó checkbox **sRGB (Color Texture)** trên texture xác định cách dữ liệu của asset được coi là màu hay dữ liệu.

Hai thiết lập này liên quan nhưng **không thay thế nhau**. Không sửa toàn bộ project từ Gamma sang Linear chỉ để chữa một mask map nhập sai; trước tiên kiểm tra ý nghĩa texture và shader sampling. Với các pipeline/render targets hoặc API nền tảng khác nhau, hành vi chuyển đổi còn phụ thuộc định dạng GPU hỗ trợ sRGB và cách shader đọc texture.

### Normal map không phải “ảnh tím dùng làm màu”

Normal map thường có màu tím/xanh khi xem như ảnh, nhưng mỗi pixel thực chất mã hóa **hướng pháp tuyến**. RGB gần `(0.5, 0.5, 1)` thường biểu diễn hướng gần vuông góc với bề mặt, không phải màu sơn tím. Normal map cần:

- Chọn **Texture Type = Normal map** để Unity xử lý phù hợp.
- Shader/material thực sự lấy mẫu **normal** theo đúng giải mã của pipeline.
- Kiểm tra quy ước thành phần Y (green channel) của normal map, vì nội dung xuất từ công cụ đồ họa có thể khác quy ước shader. Một số phiên bản/importer có tùy chọn **Flip Green Channel**.
- Đặt độ nén và kích thước đủ để tránh artifact ở mặt phẳng nghiêng/chi tiết nhỏ.

**Không dùng một normal map trong slot Base Color** rồi chỉnh sRGB để “có vẻ giống”; slot shader và cách giải mã quan trọng như setting importer.

## 4. Texture Type: Default, Sprite và Normal map

Trong Project, chọn file texture để mở **Texture Import Settings** ở Inspector. Các mục hiển thị khác nhau theo **Texture Type** và phiên bản Unity.

### Default

Phù hợp với nhiều texture dùng trong vật liệu 3D: Base Color, Mask, Emission, dữ liệu tự định nghĩa. Tuy nhiên, **Default không tự biết texture là dữ liệu màu hay số**; phải tự chỉnh `sRGB` theo mục đích.

### Sprite (2D and UI)

Phù hợp với UI icon, character sprite, tile và artwork 2D. Các setting liên quan có thể gồm **Sprite Mode (Single/Multiple)**, **Pixels Per Unit**, **Mesh Type**, Sprite Editor slicing và alpha.

- UI nhiều icon kích thước nhỏ thường không cần mipmaps.
- Với pixel art, ưu tiên **Point filtering**, không làm mờ cạnh pixel nếu thiết kế yêu cầu.
- Với spritesheet, vị trí cắt, padding/packing và Sprite Atlas ảnh hưởng chất lượng cạnh/texture sampling.
- Một ảnh màu dùng làm texture vật liệu 3D không cần chọn Sprite chỉ vì “file là PNG”.

### Normal map

Thiết lập này cho biết ảnh mã hóa dữ liệu pháp tuyến, không phải màu. Texture Importer có thể dùng các chiến lược đóng gói/giải mã khác nhau tùy nền tảng và chất lượng, vì vậy cần kiểm tra **shader dùng normal texture**, không chỉ ảnh preview.

### Những dạng khác

Unity có các loại/mục importer khác như Editor GUI, Lightmap hoặc các loại tùy phiên bản và render pipeline. Không đổi sang loại chuyên biệt khi không biết shader/công cụ liên quan cần gì. Đối với **HDR panorama**, texture shape, format và mapping cho environment/skybox còn phải khớp pipeline và asset nguồn.

## 5. Alpha, mask packing và precision

### Alpha không chỉ dùng để “trong suốt”

Kênh A có thể lưu:

- Opacity/transparency cho Sprite hoặc vật liệu.
- Smoothness trong một số shader.
- Cutout mask cho lá cây/hàng rào.
- Một tham số khác do shader tự định nghĩa.

**Không suy từ file có alpha rằng nó luôn là opacity.** Quyết định thuộc về quy ước của **shader/material**.

Ví dụ một shader tùy biến kỳ vọng:

| Kênh | Dữ liệu | Miền giá trị |
| --- | --- | --- |
| R | Metallic | 0 đến 1 |
| G | Ambient Occlusion | 0 đến 1 |
| B | Detail mask | 0 đến 1 |
| A | Smoothness | 0 đến 1 |

Khi đó `T_Robot_Mask.png` là **packed data texture** và cần `sRGB = off`. Nhưng không được lấy mask layout này gán thẳng vào bất kỳ shader nào: URP/HDRP/Built-in có thể yêu cầu kênh khác nhau. Đặc biệt **roughness** và **smoothness** thường có quan hệ ngược (`smoothness = 1 - roughness`) trong các mô hình vật liệu phù hợp, không được dùng thay nhau mà không chuyển đổi.

### Artifact ở viền ảnh có alpha

Khi một sprite có nền trong suốt, RGB của pixel alpha gần 0 vẫn có thể ảnh hưởng đến kết quả **bilinear filtering và mipmaps** ở viền. Nếu cạnh nhân vật xuất hiện viền đen/trắng:

1. Kiểm tra RGB của vùng pixel trong suốt, cách xuất ảnh và tùy chọn xử lý alpha trong importer.
2. Kiểm tra shader dùng **straight alpha** hay **premultiplied alpha** đúng với nội dung.
3. Kiểm tra filter mode, compression và padding/bleeding trong atlas.
4. So sánh hình trên nền sáng và tối, **không** kết luận từ một background duy nhất.

Không tự bật tùy chọn premultiply trong công cụ xuất rồi tiếp tục dùng shader straight-alpha mà không điều chỉnh quy ước trộn màu.

### Khi nào cần giữ precision cao?

Roughness rất nhạy với sai số vì nó ảnh hưởng vùng phản xạ. Height/displacement có thể yêu cầu độ chính xác hơn nếu shader dùng để dịch chuyển hình học. HDR cần dải giá trị vượt 0–1 hoặc precision float phù hợp. Chọn định dạng nén thấp nhất không phải lúc nào cũng tốt: hãy đo artifact trên vật liệu thực ở nhiều góc ánh sáng.

## 6. Kích thước, mipmaps, filter và wrap mode

### Max Size ảnh hưởng số texel runtime

Một ảnh nguồn `2048×2048` không nhất thiết cần chạy ở kích thước đó. **Max Size** trên importer và platform overrides có thể giới hạn kích thước texture được import cho từng mục tiêu build.

Ví dụ cùng một ảnh gốc:

| Nền tảng / vai trò | Kích thước import thử nghiệm | Lý do |
| --- | --- | --- |
| PC, vật thể nhìn cận cảnh | 2048×2048 | Có khả năng nhìn chi tiết |
| Mobile, vật thể tầm trung | 1024×1024 | Giảm áp lực bộ nhớ |
| Vật thể nhỏ ở xa | 512×512 | Không cần nhiều chi tiết |
| UI icon 96×96 hiển thị cố định | Kích thước gốc phù hợp | Tránh tạo quá nhiều texel dư |

Đây là **giả định thiết kế để thử**, không phải quy định mọi PC phải dùng 2048 và mọi mobile 1024. Chọn theo kích thước hiển thị trên màn hình, khoảng cách camera, texture density và kết quả profiling.

### Mipmaps là gì?

Mipmap là chuỗi phiên bản ảnh giảm dần, thường:

```text
1024×1024 → 512×512 → 256×256 → 128×128 → ... → 1×1
```

GPU có thể lấy mẫu level phù hợp khi vật thể ở xa, giảm aliasing, shimmer và cải thiện locality trong nhiều trường hợp.

- Texture vật liệu 3D được quan sát ở nhiều khoảng cách: thường **bật mipmaps**.
- UI icon hiển thị ở kích thước gần cố định: thường **tắt mipmaps** nếu không cần thu nhỏ xa.
- Pixel art cố ý sắc nét: thường tắt mipmaps và dùng Point, nhưng game có camera zoom xa cần thử để tránh rung/nhấp nháy.
- Normal map cũng có thể cần mipmaps để giảm aliasing khi thu nhỏ; điều quan trọng là chất lượng normal và shader, không chỉ checkbox.

Chuỗi mip đầy đủ của texture vuông lớn thường thêm xấp xỉ **1/3 bộ nhớ** so với level gốc, vì:

\[
1+\frac14+\frac1{16}+\ldots\approx\frac43
\]

**Không bật/tắt mipmap chỉ để giảm một con số:** phải so sánh artifact khi camera di chuyển hoặc object nhỏ dần.

### Filter và Wrap

| Setting | Phù hợp | Hạn chế |
| --- | --- | --- |
| **Point** | Pixel art, index/lookup đặc biệt | Răng cưa khi phóng/thu không đúng pixel scale |
| **Bilinear** | Nội suy mượt trong một mip level | Có thể mờ/alias khi nhìn từ xa nếu không có mipmaps phù hợp |
| **Trilinear** | Nội suy giữa các mip levels mượt hơn | Chi phí lấy mẫu cao hơn trong một số trường hợp |
| **Anisotropic Filtering** | Sàn, mặt đường, bề mặt nhìn xiên | Dùng tài nguyên thêm; phải đánh giá trên GPU đích |
| **Wrap Repeat** | Texture lặp trên UV tiling | Cần viền texture khớp để tránh seam |
| **Wrap Clamp** | UI/mask không cần lặp | Có thể kéo màu mép khi UV vượt khoảng |

Đối với UI icon, dùng `Clamp` có thể tránh lấy mẫu lặp ảnh ở rìa. Đối với nền lát gạch, dùng `Repeat` với texture tileable. Kiểm tra cả **Non Power of Two**: tùy nền tảng/setting, texture NPOT và mipmapping/wrap có thể bị giới hạn hoặc rescale; không mặc định mọi GPU/định dạng hỗ trợ toàn bộ kết hợp.

## 7. Compression: chọn định dạng GPU theo nền tảng

GPU texture compression thường nén theo **khối pixel**. Nó giảm kích thước dữ liệu texture được lưu/đọc trong GPU so với RGBA32 không nén, nhưng có thể tạo artifact. Format cụ thể phụ thuộc vào thiết bị, graphics API, Texture Type, có alpha/HDR không và Unity version.

| Nhóm định dạng | Môi trường thường gặp | Dữ liệu phù hợp | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **BC1 / DXT1** | PC/console hỗ trợ BCn | RGB LDR, alpha rất hạn chế | 4 bit/pixel; không thay cho alpha mượt |
| **BC3 / DXT5** | PC/thiết bị hỗ trợ | LDR với alpha | 8 bit/pixel; alpha có artifact riêng |
| **BC5** | PC/thiết bị hỗ trợ | Normal XY hai kênh | Phù hợp normal nhưng cần shader/importer giải mã đúng |
| **BC7** | GPU hỗ trợ BC7 | LDR chất lượng cao, có alpha | 8 bit/pixel; phần cứng/API phải hỗ trợ |
| **BC6H** | GPU hỗ trợ | HDR dữ liệu RGB | HDR, không phải định dạng RGBA LDR đa dụng |
| **ASTC** | Nhiều thiết bị mobile hiện đại | Color, data, normal tùy footprint | Footprint 4×4, 6×6, 8×8... là lựa chọn chất lượng/bộ nhớ |
| **ETC2 / EAC** | Nhiều thiết bị Android phù hợp API | RGB/RGBA LDR và dữ liệu tùy biến thể | Hỗ trợ và fallback tùy graphics API/thiết bị |
| **PVRTC** | Một số thiết bị/hệ iOS cũ | Một số texture LDR | Không coi là lựa chọn phổ quát cho mọi thiết bị hiện nay |
| **RGBA32 / RGB24** | Texture không nén khi cần | UI/data cần tránh artifact hoặc làm mẫu so sánh | Bộ nhớ cao hơn các format GPU nén |

**Không chọn BC7 cho toàn bộ Android chỉ vì nó đẹp trên PC.** Trên mobile, thường đánh giá ASTC hoặc ETC2/EAC theo **thiết bị thực tế được dự án hỗ trợ**. Không mặc định tất cả GPU Android đều có ASTC, cũng không mặc định texture được nén một định dạng sẽ chạy native trên mọi API. Hãy kiểm tra platform import overrides và cảnh báo fallback khi build/chạy.

### Chọn ASTC footprint

Với ASTC LDR thông thường, mỗi block có kích thước dữ liệu cố định trong khi số pixel chứa trong block thay đổi:

- **ASTC 4×4:** nhiều bit/pixel hơn → thường giữ chi tiết tốt hơn, bộ nhớ lớn hơn.
- **ASTC 6×6:** cân bằng thử nghiệm ban đầu cho nhiều texture color.
- **ASTC 8×8:** ít bit/pixel hơn → nhẹ hơn, dễ mất chi tiết ở cạnh/normal.

Không có quy tắc “ASTC 6×6 phù hợp với mọi texture”. Mặt nhân vật nhìn gần, chữ UI, normal map và vách đá ở xa có yêu cầu khác nhau. Luôn so sánh ảnh trong game tại kích thước hiển thị cuối.

### Compression Quality và Crunch

**Compression Quality** điều chỉnh mức đánh đổi thời gian/chất lượng khi nén ở những định dạng/đường import được Unity hỗ trợ; nó không nhất thiết thay đổi số bit/pixel của một GPU format cố định.

**Crunch Compression** là một bước nén dữ liệu phục vụ lưu trữ/đóng gói với một số format tương thích; nó có thể giảm dung lượng phân phối nhưng không nên mặc định **giảm đúng tỉ lệ đó trong bộ nhớ GPU** sau giải nén/upload. Crunch cũng có thể tạo chi phí xử lý khi tải. Không bật Crunch cho mọi texture mà không đo thời gian tải và RAM/VRAM trên target.

## 8. Tính bộ nhớ: ví dụ texture 1024×1024

Giả sử một texture RGBA không nén, mỗi pixel 4 byte, kích thước 1024×1024:

\[
1024 \times 1024 \times 4
=4\,194\,304\ \text{byte}=4\ \text{MiB}
\]

Nếu có chuỗi mipmap đầy đủ:

\[
4\ \text{MiB}\times\frac43 \approx 5.33\ \text{MiB}
\]

Đối chiếu một số format block-compressed phổ biến với giả định kích thước chia hết cho block 4×4:

| Format | Mức bit/pixel lý thuyết | Base level 1024² | Cộng mips xấp xỉ |
| --- | ---: | ---: | ---: |
| **RGBA32** | 32 | 4,00 MiB | 5,33 MiB |
| **BC1** | 4 | 0,50 MiB | 0,67 MiB |
| **BC3/BC7** | 8 | 1,00 MiB | 1,33 MiB |

Các số ở bảng là **ước lượng dữ liệu pixel GPU**, không bao gồm metadata, alignment/padding của một số mức mip nhỏ, CPU readback copy, residency overhead hoặc các bản sao do render/streaming. Không suy từ `BC1 = 0,50 MiB` rằng mọi texture có alpha hoặc normal đều có thể dùng BC1 mà không mất chất lượng.

Ví dụ thêm với **ASTC 6×6**: một block chứa 6×6 pixel dùng 16 byte; texture 1024×1024 cần `ceil(1024/6)=171` block mỗi chiều:

\[
171\times171\times16=467\,856\ \text{byte}
\approx0.446\ \text{MiB}
\]

Đây là kích thước xấp xỉ **base level**; mips làm tăng dung lượng. Block padding và cách tính trên các mức mip nhỏ khiến công thức `×4/3` chỉ là xấp xỉ cho một texture cụ thể.

### Vì sao Read/Write Enabled quan trọng?

Thông thường shader chỉ cần dữ liệu texture ở GPU. Khi bật **Read/Write Enabled**, Unity phải giữ đường truy cập CPU cho texture ở những loại/đường import phù hợp, có thể tạo thêm bản sao dữ liệu và áp lực RAM. Chỉ bật khi game **thật sự cần** API như `Texture2D.GetPixels`/`GetPixel` hoặc xử lý pixel trên CPU.

Ví dụ hệ custom terrain cần đọc height map trên CPU có thể có lý do bật Read/Write; texture base color dùng riêng cho vật liệu thường **không** cần. Đừng đánh đổi bộ nhớ của hàng trăm texture chỉ vì một chức năng debug đọc pixel.

Nếu dùng **mipmap streaming**, residency thực tế có thể thay đổi theo camera và ngân sách texture memory; số tính toán toàn bộ mipchain là một mức tham khảo, không phải khẳng định toàn bộ mips luôn resident trong mọi frame.

## 9. Quy trình import một bộ asset trong Editor

Giả sử tạo prefab `Robot` với ba texture vật liệu và một icon UI. Quy trình nên lặp lại được giữa các thành viên nhóm:

### A. Base Color: `T_Robot_BaseColor.png`

1. Chọn texture trong Project, mở **Inspector > Texture Import Settings**.
2. Chọn **Texture Type = Default**.
3. Chọn **sRGB (Color Texture) = On** nếu ảnh là màu sRGB thông thường.
4. **Alpha Source** theo thực tế file: nếu ảnh không có alpha, không cần giữ một kênh alpha dư trong mọi trường hợp; nếu shader cần alpha, cấu hình theo đúng dữ liệu.
5. Với vật liệu 3D, bật **Generate Mip Maps** khi được nhìn từ nhiều khoảng cách.
6. Bắt đầu với filter phù hợp (Bilinear/Trilinear tùy mipmaps); chọn Wrap Mode theo UV/tiling.
7. Trên các tab **Platform Overrides**, thử kích thước và compression format phù hợp PC/mobile mục tiêu.
8. Nhấn **Apply**, mở material và kiểm tra dưới ánh sáng thực tế.

### B. Normal Map: `T_Robot_Normal.png`

1. Chọn **Texture Type = Normal map**.
2. Đảm bảo được dùng trong **normal slot** của shader; không đọc như màu sRGB.
3. Kiểm tra hướng green channel (nếu normal trông lõm thành lồi hoặc ánh sáng lệch).
4. Giữ mipmaps nếu bề mặt cần nhìn ở nhiều khoảng cách.
5. So sánh format nén thích hợp (ví dụ nhóm hai kênh normal trên nền tảng hỗ trợ) với bản ít nén; xem artifact dưới nguồn sáng xiên.
6. **Apply**, kiểm tra model quay dưới nhiều hướng ánh sáng.

### C. Packed Mask: `T_Robot_Mask.png`

1. Xác định bằng tài liệu shader: **R/G/B/A chứa dữ liệu gì**.
2. Chọn loại phù hợp, thường **Default** nếu shader tự đọc các kênh.
3. **sRGB = Off** vì kênh chứa tham số linear.
4. Chọn compression có thể giữ đủ precision/chi tiết; với mask có các đường ranh giới sắc, xem artifact.
5. Kiểm tra shader có chuyển roughness/smoothness hoặc swizzle kênh cần thiết.
6. Nếu mask quyết định alpha cutout, thử dưới điều kiện camera/ánh sáng thực tế.

### D. UI Icon: `T_AbilityIcon.png`

1. Chọn **Sprite (2D and UI)**, Sprite Mode theo Single/Multiple.
2. **sRGB = On** với artwork màu thông thường; đảm bảo alpha được giữ.
3. Thường dùng **Mip Maps = Off** cho icon hiển thị ở kích thước ổn định.
4. Chọn **Filter = Bilinear** cho UI vector-like/illustration; **Point** nếu là pixel art.
5. **Wrap = Clamp** khi không có nhu cầu tile.
6. So sánh compression với phiên bản không nén tại **kích thước UI hiển thị thật**, trên nền sáng/tối và DPI đích.
7. Kiểm tra atlas, sprite slicing và những lỗi mép trong suốt.

Tên mục trên Inspector và danh sách định dạng cụ thể có thể thay đổi theo Unity Editor, render pipeline, texture shape và platform. Hãy lưu **quy ước import** ở tài liệu dự án; không dựa vào việc mọi thành viên có cùng default settings.

### Platform Overrides cần được kiểm tra từng mục tiêu

Trong Texture Import Settings có cấu hình **Default** và các override nền tảng (tên hiển thị như Standalone, Android, iPhone/iOS tùy phiên bản). Một cấu hình chỉ thử ở Editor PC có thể không phản ánh Android/iOS build.

- Kiểm tra **Override for Android/iOS/Standalone** có đang bật không.
- Kiểm tra **Max Size**, format Auto hay explicit, Compression Quality.
- Với texture có alpha, chắc chắn format chọn hỗ trợ alpha theo nhu cầu.
- Kiểm tra **cảnh báo unsupported format và fallback/transcoding** trên thiết bị/graphics API.
- Sau khi thay cấu hình, chờ reimport hoàn tất rồi build/test; đừng dựa vào số liệu import cũ.

## 10. C# Editor: đọc nhanh thiết lập của texture được chọn

Khi đội ngũ nhập nhiều ảnh, một công cụ kiểm tra giúp tìm lỗi cấu hình trước khi build. Đoạn mã dưới đây **chỉ đọc và log** TextureImporter, không sửa asset; là công cụ Editor, không phải `MonoBehaviour` runtime.

Nếu đưa vào dự án, lưu thành file C# dưới thư mục `Editor` (hoặc assembly Editor-only) và không biên dịch vào player. Trong bài này, mã chỉ dùng để minh họa cách kiểm tra; không cần tạo file ngoài nội dung được giao.

```csharp
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;

public static class TextureImportInspector
{
    [MenuItem("Tools/Textures/Inspect Selected Import")]
    private static void InspectSelected()
    {
        Object selected = Selection.activeObject;

        if (selected == null)
        {
            Debug.LogWarning("Select a source texture asset.");
            return;
        }

        string path = AssetDatabase.GetAssetPath(selected);

        TextureImporter importer =
            AssetImporter.GetAtPath(path) as TextureImporter;

        if (importer == null)
        {
            Debug.LogWarning(
                "Selection has no TextureImporter: " + path);
            return;
        }

        TextureImporterPlatformSettings android =
            importer.GetPlatformTextureSettings("Android");

        Debug.Log(
            "Path=" + path +
            "\nType=" + importer.textureType +
            "\nsRGB=" + importer.sRGBTexture +
            "\nReadable=" + importer.isReadable +
            "\nMipmaps=" + importer.mipmapEnabled +
            "\nMaxSize(Default)=" + importer.maxTextureSize +
            "\nAndroidOverride=" + android.overridden +
            "\nAndroidMaxSize=" + android.maxTextureSize +
            "\nAndroidFormat=" + android.format);
    }

    [MenuItem(
        "Tools/Textures/Inspect Selected Import",
        true)]
    private static bool ValidateSelection()
    {
        return Selection.activeObject != null;
    }
}
#endif
```

**Cách dùng:** chọn `T_Robot_Mask.png` → menu **Tools > Textures > Inspect Selected Import** → kiểm tra Console. Với mask map, `sRGB` nên **false** theo giả định kênh linear của bài. Đối chiếu với BaseColor (`sRGB=true`) và UI Icon (`textureType=Sprite`).

API và tên platform string có thể thay đổi theo phiên bản Unity; kiểm tra tên được hỗ trợ trong Editor hiện dùng nếu `GetPlatformTextureSettings` không trả thông tin dự kiến. Công cụ này không thay thế ảnh so sánh trên thiết bị đích; nó chỉ phát hiện **cấu hình**, không đo độ đẹp hoặc memory thực tế.

### Vì sao không tự sửa toàn bộ asset bằng script ngay?

Một `AssetPostprocessor` có thể áp import settings dựa trên quy ước tên/thư mục, nhưng nếu chạy vô điều kiện sẽ dễ đổi nhầm texture được artist cấu hình đặc biệt hoặc tạo vòng reimport. Nên bắt đầu bằng **báo cáo vi phạm quy ước** và danh sách ngoại lệ, rồi mới triển khai auto-fix có kiểm soát, có review và test.

## 11. Cách xác minh chất lượng và bộ nhớ trên thiết bị đích

Không đánh giá import chỉ từ thumbnails. Cần một scene/prefab kiểm thử:

1. Gắn Robot material vào mesh có cả vùng phẳng và đường cong, đặt các ánh sáng khác nhau.
2. Quay camera tới **góc xiên** để phát hiện normal/compression artifact, quan sát gần và xa để đánh giá mipmaps.
3. Đặt UI icon trước nền sáng và nền tối để phát hiện viền alpha và compression.
4. Chạy bản build trên **thiết bị mục tiêu** (một PC hỗ trợ BCn, một hoặc vài thiết bị Android/iOS thuộc tập hỗ trợ nếu sản phẩm phát hành ở đó).
5. Xem **Unity Profiler**, **Memory Profiler** và các công cụ phân tích texture/build thích hợp để biết loại format runtime, residency, CPU copy và peak memory.
6. Đo frame time, tải scene, kích thước build, thời gian load và ảnh chụp so sánh. Việc giảm texture memory không đảm bảo FPS tăng tương ứng nếu nút cổ chai nằm ở physics hoặc scripts.

### Ma trận kiểm thử

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| TX-01 | BaseColor sRGB bật trong workflow màu phù hợp | Màu và phản xạ trên vật liệu gần kỳ vọng |
| TX-02 | Mask kênh roughness/metallic sRGB tắt | Giá trị shader không bị giải mã gamma sai |
| TX-03 | Normal map dùng Normal Map Type | Ánh sáng phản ứng đúng hướng, không xem như màu |
| TX-04 | Cố ý đảo green channel normal | Quan sát khác biệt độ lồi/lõm để phát hiện sai quy ước |
| TX-05 | Texture 3D ở xa, có mipmaps | Ít shimmer/aliasing hơn trường hợp cấu hình không phù hợp |
| TX-06 | Pixel art dùng Point filtering | Cạnh pixel sắc theo thiết kế |
| TX-07 | UI icon có alpha trên nền sáng/tối | Không có viền bất thường rõ rệt |
| TX-08 | Android override chọn format phù hợp | Build chạy không có fallback bất ngờ trên thiết bị thử |
| TX-09 | Texture được import ở Max Size thấp hơn | GPU texture level giảm kích thước theo dự kiến |
| TX-10 | Tắt Read/Write cho texture chỉ dùng trong shader | Không giữ CPU read copy không cần thiết |
| TX-11 | So sánh nén cao/thấp trên material thật | Biết mức artifact trước khi chọn |
| TX-12 | Asset reference sau đổi tên/reimport | Material/Prefab vẫn trỏ đúng texture nhờ .meta/GUID ổn định |
| TX-13 | So sánh hai bản build theo cùng điều kiện | Có số liệu bộ nhớ, hình ảnh, thời gian load rõ |
| TX-14 | Nhiều asset cùng lúc trong scene | Kiểm tra peak memory và streaming, không chỉ một texture đơn lẻ |

### Chẩn đoán lỗi nhanh

| Dấu hiệu | Khả năng gây lỗi | Hướng xử lý |
| --- | --- | --- |
| Mask làm vật liệu quá bóng | Bật sRGB nhầm cho dữ liệu linear; shader đọc kênh sai | Tắt sRGB, đối chiếu channel packing |
| Normal có vẻ bị “lộn” | Green channel khác quy ước hoặc texture không là Normal map | Kiểm tra import type, shader và hướng Y |
| Texture mờ dù ảnh nguồn nét | Max Size thấp, mips/filter hoặc compression mất chi tiết | So sánh bản import và khoảng nhìn |
| UI icon có viền đen | Alpha edge, padding/atlas, shader blend hoặc compression | Kiểm tra vùng RGB trong suốt, clamp và atlas |
| Texture nhấp nháy khi camera lùi | Mipmap/LOD sampling chưa phù hợp | Kiểm tra Generate Mip Maps và filter |
| Mobile chạy nhưng màu/normal khác PC | GPU format/alpha/linear color handling khác | So sánh platform overrides trên build thực |
| Bộ nhớ tăng mạnh khi vào scene | Texture lớn, mips đầy đủ, Read/Write, tải trùng | Đo Memory Profiler và quản lý lifetime |
| Build size nhỏ nhưng runtime vẫn nặng | Compression file/Crunch khác memory GPU | Kiểm tra GPU format thực và mip residency |
| Texture load chậm | Format/transcoding/crunch/decompression hoặc I/O | Profile loading trên device |
| Chỉnh importer không thấy tác dụng | Chưa Apply/reimport, material đang dùng asset khác, override sai platform | Xem asset reference và import result |

## 12. Bài tập tổng hợp và tự đối chiếu

**Bối cảnh:** dự án **GAME_UNITY** có prefab Robot, một cảnh 3D và UI kỹ năng. Bốn file nguồn đều ở độ phân giải phù hợp do nhóm art bàn giao:

| Asset | Kích thước nguồn | Ý nghĩa |
| --- | --- | --- |
| `T_Robot_BaseColor.png` | 1024×1024 | Màu sơn kim loại, RGB sRGB |
| `T_Robot_Normal.png` | 1024×1024 | Hướng normal |
| `T_Robot_Mask.png` | 1024×1024 | R=metallic, G=AO, A=smoothness |
| `T_AbilityIcon.png` | 128×128 | UI màu và alpha |

Giả định bài toán bộ nhớ: `T_Robot_BaseColor` đang được import **RGBA32 1024×1024**, không có bản sao CPU, và bạn cần so sánh với **BC3** trên một nền tảng **có hỗ trợ BC3**. Những phép tính này không tự suy ra format nào hợp lệ trên Android/iOS; riêng phần mobile cần chọn format theo thiết bị.

### Phần thực hành

1. Import bốn asset và đặt Texture Type, sRGB, mipmaps, filter theo mục đích từng file.
2. Kiểm tra material có đủ slot, mask channel mapping đúng với shader, normal không bị đảo Y.
3. Chọn thiết lập PC và mobile dự kiến: Max Size, GPU format, Compression Quality. Ghi rõ phần cứng/API mục tiêu và khả năng hỗ trợ.
4. Với `BaseColor`, tính kích thước GPU **RGBA32** base level và mipchain. Sau đó tính tương ứng cho **BC3**.
5. Giải thích vì sao mask map không được giải mã sRGB; dùng ví dụ một kênh có giá trị 0,5.
6. Đặt UI icon lên nền sáng và tối, thử Point và Bilinear; mô tả khi nào từng kiểu phù hợp.
7. Tắt Read/Write Enabled cho những texture chỉ được shader sử dụng; xác nhận không có code CPU yêu cầu đọc pixel.
8. Dùng công cụ C# Editor ở mục 10 để log cấu hình `BaseColor` và `Mask`; đối chiếu với Inspector.
9. Build trên thiết bị mục tiêu; so sánh hình ảnh, memory, build size và thời gian load. Không chỉ dựa vào Editor texture preview.

### Đáp án tự đối chiếu

**Câu 1. Cấu hình nào phù hợp cho bốn asset?**

- BaseColor: **Default**, `sRGB On`, thường có mipmaps cho vật liệu 3D.
- Normal: **Normal map**, xử lý linear/normal decoding, thường có mipmaps tùy trường hợp.
- Mask: **Default**, `sRGB Off` vì dữ liệu số.
- AbilityIcon: **Sprite (2D and UI)**, `sRGB On` với artwork thông thường, thường không cần mipmaps; filter tùy phong cách hình.

**Câu 2. RGBA32 1024×1024 tốn bao nhiêu GPU memory?**

Base level:

\[
1024\times1024\times4=4\,194\,304\text{ byte}=4\text{ MiB}
\]

Mipchain đầy đủ xấp xỉ **5,33 MiB**.

**Câu 3. BC3 cùng kích thước thì sao?**

BC3 có mức nén khoảng **8 bit/pixel**: base level xấp xỉ **1 MiB**, mipchain khoảng **1,33 MiB**. Đây là số liệu GPU pixel data gần đúng với điều kiện format được hỗ trợ; không kết luận các pixel trong suốt và chi tiết nhỏ luôn giữ nguyên chất lượng.

**Câu 4. Nếu roughness=0,5 mà bị đánh dấu sRGB thì sao?**

Một phép sRGB decoding trên kênh RGB làm giá trị tuyến tính tương ứng còn khoảng **0,214**. Shader nhận sai tham số, khiến vùng phản xạ khác dự định. Dữ liệu roughness/smoothness/metallic/mask nên được lưu và đọc theo quy ước linear.

**Câu 5. Có nên dùng BC3 trên mọi Android chỉ vì nó tiết kiệm bộ nhớ không?**

Không. Phải chọn GPU format mà thiết bị và graphics API được dự án hỗ trợ, ví dụ các biến thể **ASTC** hoặc **ETC2/EAC** khi phù hợp. Dùng platform overrides và kiểm tra trên thiết bị thật để tránh fallback hoặc chất lượng kém.

**Câu 6. Vì sao tắt Read/Write có thể giúp tiết kiệm bộ nhớ?**

Vì chỉ giữ đường truy cập CPU khi thực sự cần đọc/sửa pixel bằng C#. Texture dùng chỉ trong shader thông thường không cần CPU-readable copy; bật vô ích sẽ tăng áp lực RAM.

**Câu 7. Khi nào cần mipmaps cho UI?**

UI icon ở kích thước hiển thị gần cố định thường không cần. Nếu một phần tử UI hoặc sprite được thu nhỏ theo khoảng cách/camera đáng kể, phải thử bật mipmaps và kiểm tra chất lượng, không dùng quy tắc tuyệt đối.

## 13. Ghi nhớ

Trước khi nhấn **Apply** cho một texture trong Unity, hãy trả lời sáu câu hỏi:

1. **Texture này chứa màu hay dữ liệu số?** → Quyết định Texture Type và `sRGB`.
2. **Shader đọc từng kênh như thế nào?** → Xác nhận Base Color, Normal, Mask, Alpha và roughness/smoothness.
3. **Nó được nhìn ở kích thước và khoảng cách nào?** → Chọn Max Size, mipmaps, filter và anisotropy.
4. **GPU đích hỗ trợ format nào?** → Chọn BCn/ASTC/ETC2 hoặc lựa chọn khác theo platform overrides và hardware thực tế.
5. **Có cần đọc pixel trên CPU không?** → Chỉ bật Read/Write khi có use case cụ thể.
6. **Đã đo trên player build chưa?** → Kiểm tra hình ảnh, VRAM/RAM, thời gian tải, build size và frame time.

Quy tắc cốt lõi: **texture màu sRGB cần được xử lý như màu; texture chứa normal và tham số vật liệu cần giữ đúng ý nghĩa số; định dạng nén phải hợp với GPU đích**. Thiết lập importer đúng từ đầu giúp prefab, material, sprite, ánh sáng và giao diện trong **GAME_UNITY** hiển thị nhất quán, giảm bộ nhớ không cần thiết và tránh tối ưu nhầm chỉ dựa trên kích thước file ảnh nguồn.
